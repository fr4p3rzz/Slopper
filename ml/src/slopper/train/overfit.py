import argparse
import time
from datetime import datetime
from pathlib import Path

import torch
import torch.nn.functional as functional

from slopper.data.constants import TEXT_ENCODING
from slopper.models.poet import Poet
from slopper.models.poet_constants import POET_PRESETS, PoetConfig
from slopper.paths import RUNS_DIR
from slopper.tokenizer.codec import SlopperTokenizer
from slopper.tokenizer.constants import (
    LINE_BREAK,
    NEWLINE_SYMBOL,
    SAMPLE_DIR,
    SAMPLE_LANGUAGES,
    SAMPLE_TEXT_TEMPLATE,
    SELECTED_MODEL_PATH,
)
from slopper.train.dashboard import LiveDashboard
from slopper.train.events import EventLog
from slopper.train.probes import guess_event, sample_event, snapshot, weights_event
from slopper.train.train_constants import (
    ADAM_BETAS,
    BYTES_PER_MEGABYTE,
    DEVICE,
    EVENT_END,
    EVENT_GUESS,
    EVENT_RUN,
    EVENT_SAMPLE,
    EVENT_STEP,
    EVENT_WEIGHTS,
    GRADIENT_CLIP,
    GUESS_TOP_K,
    LOSS_DECIMALS,
    OVERFIT_BATCH_ROWS,
    OVERFIT_LEARNING_RATE,
    OVERFIT_PASS_LOSS,
    OVERFIT_PROBE_EVERY,
    OVERFIT_PROMPT_TOKENS,
    OVERFIT_SAMPLE_TOKENS,
    OVERFIT_SEED,
    OVERFIT_SEQUENCE_TOKENS,
    OVERFIT_STEPS,
    OVERFIT_WARMUP_STEPS,
    OVERFIT_WEIGHT_DECAY,
    PROBE_TEMPERATURE,
    RUN_NAME_TEMPLATE,
    RUN_STAMP_FORMAT,
)

PURPOSE: str = "overfit"


def language_rows(tokenizer: SlopperTokenizer, lang: str, rows: int, length: int) -> list[list[int]]:
    path: Path = SAMPLE_DIR / SAMPLE_TEXT_TEMPLATE.format(lang=lang)
    result: list[list[int]] = []
    line: str
    with path.open(encoding=TEXT_ENCODING) as handle:
        for line in handle:
            tokens: list[int] = tokenizer.encode(line.rstrip(LINE_BREAK).replace(NEWLINE_SYMBOL, LINE_BREAK), lang)
            if len(tokens) < length:
                continue
            result.append(tokens[:length])
            if len(result) == rows:
                return result
    return result


def build_batch(tokenizer: SlopperTokenizer) -> torch.Tensor:
    per_language: int = OVERFIT_BATCH_ROWS // len(SAMPLE_LANGUAGES)
    rows: list[list[int]] = []
    lang: str
    for lang in SAMPLE_LANGUAGES:
        rows += language_rows(tokenizer, lang, per_language, OVERFIT_SEQUENCE_TOKENS + 1)
    return torch.tensor(rows, device=DEVICE)


def learning_rate(step: int) -> float:
    if step < OVERFIT_WARMUP_STEPS:
        return OVERFIT_LEARNING_RATE * (step + 1) / OVERFIT_WARMUP_STEPS
    return OVERFIT_LEARNING_RATE


def probe_rows(batch: torch.Tensor) -> list[int]:
    per_language: int = batch.shape[0] // len(SAMPLE_LANGUAGES)
    return [index * per_language for index in range(len(SAMPLE_LANGUAGES))]


def emit_probes(log: EventLog, model: Poet, tokenizer: SlopperTokenizer, batch: torch.Tensor, step: int) -> None:
    row: int
    for row in probe_rows(batch):
        prompt: list[int] = batch[row, :OVERFIT_PROMPT_TOKENS].tolist()
        log.emit(
            EVENT_SAMPLE,
            step=step,
            **sample_event(model, tokenizer, prompt, OVERFIT_SAMPLE_TOKENS, PROBE_TEMPERATURE, OVERFIT_SEED),
        )
    context: list[int] = batch[0, :OVERFIT_PROMPT_TOKENS].tolist()
    log.emit(EVENT_GUESS, step=step, **guess_event(model, tokenizer, context, GUESS_TOP_K))


def train(log: EventLog, model: Poet, tokenizer: SlopperTokenizer, batch: torch.Tensor, steps: int) -> float:
    optimizer: torch.optim.AdamW = torch.optim.AdamW(
        model.parameters(), lr=OVERFIT_LEARNING_RATE, betas=ADAM_BETAS, weight_decay=OVERFIT_WEIGHT_DECAY
    )
    inputs: torch.Tensor = batch[:, :-1]
    targets: torch.Tensor = batch[:, 1:]
    tokens_per_step: int = inputs.numel()
    loss_value: float = float("inf")
    step: int
    for step in range(1, steps + 1):
        started: float = time.perf_counter()
        current_rate: float = learning_rate(step - 1)
        group: dict[str, object]
        for group in optimizer.param_groups:
            group["lr"] = current_rate
        with torch.autocast(device_type=DEVICE, dtype=torch.bfloat16):
            logits: torch.Tensor = model(inputs)
        loss: torch.Tensor = functional.cross_entropy(logits.float().reshape(-1, logits.shape[-1]), targets.reshape(-1))
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        gradient_norm: float = float(torch.nn.utils.clip_grad_norm_(model.parameters(), GRADIENT_CLIP))
        probing: bool = step % OVERFIT_PROBE_EVERY == 0 or step == 1
        before: list[torch.Tensor] = snapshot(model) if probing else []
        optimizer.step()
        torch.cuda.synchronize()
        loss_value = round(loss.item(), LOSS_DECIMALS)
        elapsed: float = time.perf_counter() - started
        log.emit(
            EVENT_STEP,
            step=step,
            total=steps,
            loss=loss_value,
            lr=current_rate,
            tokens_per_second=round(tokens_per_step / max(elapsed, 1e-9)),
            vram_mb=round(torch.cuda.max_memory_allocated() / BYTES_PER_MEGABYTE),
        )
        if not probing:
            continue
        log.emit(EVENT_WEIGHTS, step=step, **weights_event(model, before, gradient_norm))
        emit_probes(log, model, tokenizer, batch, step)
    return loss_value


def run(config: PoetConfig, steps: int, show_dashboard: bool) -> None:
    torch.manual_seed(OVERFIT_SEED)
    tokenizer: SlopperTokenizer = SlopperTokenizer(SELECTED_MODEL_PATH)
    batch: torch.Tensor = build_batch(tokenizer)
    model: Poet = Poet(config).to(DEVICE)
    stamp: str = datetime.now().strftime(RUN_STAMP_FORMAT)
    run_dir: Path = RUNS_DIR / RUN_NAME_TEMPLATE.format(model=config.name, purpose=PURPOSE, stamp=stamp)
    log: EventLog = EventLog(run_dir)
    dashboard: LiveDashboard | None = None
    if show_dashboard:
        dashboard = LiveDashboard()
        log.subscribe(dashboard.consume)
        dashboard.start()
    targets: list[str] = [tokenizer.decode(batch[row, OVERFIT_PROMPT_TOKENS:].tolist()) for row in probe_rows(batch)]
    log.emit(
        EVENT_RUN,
        name=run_dir.name,
        purpose=PURPOSE,
        model=config.name,
        parameters=model.parameter_count(),
        batch_shape=list(batch.shape),
        targets=targets,
    )
    final_loss: float = train(log, model, tokenizer, batch, steps)
    passed: bool = final_loss < OVERFIT_PASS_LOSS
    log.emit(EVENT_END, final_loss=final_loss, passed=passed, pass_threshold=OVERFIT_PASS_LOSS)
    log.close()
    if dashboard is not None:
        dashboard.stop()
    print(f"run: {run_dir}")
    print(f"final loss {final_loss} | memorization test {'PASSED' if passed else 'FAILED'} (threshold {OVERFIT_PASS_LOSS})")


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Check that the poet can memorize one batch.")
    parser.add_argument("--model", choices=sorted(POET_PRESETS), default=next(iter(POET_PRESETS)))
    parser.add_argument("--steps", type=int, default=OVERFIT_STEPS)
    parser.add_argument("--dashboard", action="store_true")
    arguments: argparse.Namespace = parser.parse_args()
    run(POET_PRESETS[arguments.model], arguments.steps, arguments.dashboard)


if __name__ == "__main__":
    main()
