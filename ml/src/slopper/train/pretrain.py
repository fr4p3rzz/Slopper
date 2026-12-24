import argparse
import json
import math
import time
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn.functional as functional

from slopper.models.poet import Poet
from slopper.models.poet_constants import POET_PRESETS, PoetConfig
from slopper.paths import CHECKPOINTS_DIR, RUNS_DIR, SHARDS_DIR
from slopper.tokenizer.codec import SlopperTokenizer
from slopper.tokenizer.constants import SELECTED_MODEL_PATH
from slopper.train.dashboard import LiveDashboard
from slopper.train.events import EventLog
from slopper.train.pretrain_constants import (
    CHECKPOINT_LATEST,
    CHECKPOINT_STEP_TEMPLATE,
    LANGUAGE_WEIGHTS,
    NO_DECAY_MAX_DIMENSIONS,
    PURPOSE,
    SAMPLE_TEMPERATURE,
    SAMPLE_TOKENS,
    TRAINING_PRESETS,
    VALIDATION_SEED,
    TrainConfig,
)
from slopper.train.probe_prompts import ProbePrompts, load_probe_prompts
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
    EVENT_VALIDATION,
    EVENT_WEIGHTS,
    GRADIENT_CLIP,
    GUESS_TOP_K,
    LOSS_DECIMALS,
    RUN_NAME_TEMPLATE,
    RUN_STAMP_FORMAT,
    SHARD_FILE_TEMPLATE,
    SHARD_INFO_FILE,
    SHARD_TEXT_SUBDIR,
    SPLIT_TRAIN,
    SPLIT_VALIDATION,
)

TEXT_SHARDS_DIR: Path = SHARDS_DIR / SHARD_TEXT_SUBDIR


class ShardSampler:
    def __init__(self, split: str, sequence_tokens: int) -> None:
        self.window: int = sequence_tokens + 1
        self.languages: list[str] = list(LANGUAGE_WEIGHTS)
        self.weights: np.ndarray = np.array([LANGUAGE_WEIGHTS[lang] for lang in self.languages])
        self.shards: dict[str, np.memmap] = {
            lang: np.memmap(TEXT_SHARDS_DIR / SHARD_FILE_TEMPLATE.format(lang=lang, split=split), dtype=np.uint16, mode="r")
            for lang in self.languages
        }

    def rows(self, lang: str, count: int, generator: np.random.Generator) -> torch.Tensor:
        shard: np.memmap = self.shards[lang]
        starts: np.ndarray = generator.integers(0, len(shard) - self.window, size=count)
        stacked: np.ndarray = np.stack([shard[start : start + self.window] for start in starts]).astype(np.int64)
        return torch.from_numpy(stacked).to(DEVICE, non_blocking=True)

    def mixed(self, count: int, generator: np.random.Generator) -> torch.Tensor:
        choices: np.ndarray = generator.choice(len(self.languages), size=count, p=self.weights)
        parts: list[torch.Tensor] = []
        index: int
        lang: str
        for index, lang in enumerate(self.languages):
            wanted: int = int((choices == index).sum())
            if wanted:
                parts.append(self.rows(lang, wanted, generator))
        return torch.cat(parts)


def learning_rate(config: TrainConfig, step: int) -> float:
    if step < config.warmup_steps:
        return config.peak_learning_rate * (step + 1) / config.warmup_steps
    progress: float = (step - config.warmup_steps) / max(config.steps - config.warmup_steps, 1)
    cosine: float = 0.5 * (1.0 + math.cos(math.pi * min(progress, 1.0)))
    return config.final_learning_rate + (config.peak_learning_rate - config.final_learning_rate) * cosine


def build_optimizer(model: Poet, config: TrainConfig) -> torch.optim.AdamW:
    decay: list[torch.nn.Parameter] = [p for p in model.parameters() if p.dim() > NO_DECAY_MAX_DIMENSIONS]
    no_decay: list[torch.nn.Parameter] = [p for p in model.parameters() if p.dim() <= NO_DECAY_MAX_DIMENSIONS]
    groups: list[dict[str, Any]] = [
        {"params": decay, "weight_decay": config.weight_decay},
        {"params": no_decay, "weight_decay": 0.0},
    ]
    return torch.optim.AdamW(groups, lr=config.peak_learning_rate, betas=ADAM_BETAS, fused=True)


def batch_loss(model: Poet, batch: torch.Tensor) -> torch.Tensor:
    with torch.autocast(device_type=DEVICE, dtype=torch.bfloat16):
        logits: torch.Tensor = model(batch[:, :-1])
    return functional.cross_entropy(logits.float().reshape(-1, logits.shape[-1]), batch[:, 1:].reshape(-1))


@torch.no_grad()
def validate(model: Poet, sampler: ShardSampler, config: TrainConfig) -> dict[str, float]:
    model.eval()
    generator: np.random.Generator = np.random.default_rng(VALIDATION_SEED)
    losses: dict[str, float] = {}
    lang: str
    for lang in sampler.languages:
        total: float = 0.0
        _: int
        for _ in range(config.validation_batches):
            total += batch_loss(model, sampler.rows(lang, config.batch_rows, generator)).item()
        losses[lang] = round(total / config.validation_batches, LOSS_DECIMALS)
    model.train()
    return losses


def emit_probes(
    log: EventLog, model: Poet, tokenizer: SlopperTokenizer, probes: ProbePrompts, step: int, seed: int
) -> None:
    lang: str
    text: str
    for lang, text in probes.prompts:
        prompt: list[int] = tokenizer.encode(text, lang)
        log.emit(EVENT_SAMPLE, step=step, **sample_event(model, tokenizer, prompt, SAMPLE_TOKENS, SAMPLE_TEMPERATURE, seed))
    context: list[int] = tokenizer.encode(probes.guess[1], probes.guess[0])
    log.emit(EVENT_GUESS, step=step, **guess_event(model, tokenizer, context, GUESS_TOP_K))


def save_checkpoint(
    directory: Path, model: Poet, optimizer: torch.optim.AdamW, step: int, run: dict[str, Any], keep_step: bool
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    state: dict[str, Any] = {
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "step": step,
        "run": run,
        "generator": torch.get_rng_state(),
    }
    torch.save(state, directory / CHECKPOINT_LATEST)
    if keep_step:
        torch.save(state, directory / CHECKPOINT_STEP_TEMPLATE.format(step=step))


def train(
    log: EventLog,
    model: Poet,
    optimizer: torch.optim.AdamW,
    tokenizer: SlopperTokenizer,
    config: TrainConfig,
    first_step: int,
    checkpoint_dir: Path,
    run: dict[str, Any],
) -> float:
    train_sampler: ShardSampler = ShardSampler(SPLIT_TRAIN, model.config.max_seq_len)
    validation_sampler: ShardSampler = ShardSampler(SPLIT_VALIDATION, model.config.max_seq_len)
    generator: np.random.Generator = np.random.default_rng(config.seed + first_step)
    tokens_per_step: int = config.batch_rows * config.accumulation * model.config.max_seq_len
    probes: ProbePrompts = load_probe_prompts()
    loss_value: float = float("inf")
    step: int
    for step in range(first_step + 1, config.steps + 1):
        started: float = time.perf_counter()
        current_rate: float = learning_rate(config, step - 1)
        group: dict[str, Any]
        for group in optimizer.param_groups:
            group["lr"] = current_rate
        optimizer.zero_grad(set_to_none=True)
        accumulated: float = 0.0
        _: int
        for _ in range(config.accumulation):
            loss: torch.Tensor = batch_loss(model, train_sampler.mixed(config.batch_rows, generator)) / config.accumulation
            loss.backward()
            accumulated += loss.item()
        gradient_norm: float = float(torch.nn.utils.clip_grad_norm_(model.parameters(), GRADIENT_CLIP))
        probing: bool = step % config.probe_every == 0 or step == first_step + 1
        before: list[torch.Tensor] = snapshot(model) if probing else []
        optimizer.step()
        torch.cuda.synchronize()
        elapsed: float = time.perf_counter() - started
        loss_value = round(accumulated, LOSS_DECIMALS)
        speed: float = tokens_per_step / max(elapsed, 1e-9)
        log.emit(
            EVENT_STEP,
            step=step,
            total=config.steps,
            loss=loss_value,
            lr=current_rate,
            tokens_per_second=round(speed),
            tokens_seen=step * tokens_per_step,
            eta_seconds=round((config.steps - step) * tokens_per_step / speed),
            vram_mb=round(torch.cuda.max_memory_allocated() / BYTES_PER_MEGABYTE),
        )
        if probing:
            log.emit(EVENT_WEIGHTS, step=step, **weights_event(model, before, gradient_norm))
            emit_probes(log, model, tokenizer, probes, step, config.seed)
        if step % config.validate_every == 0 or step == config.steps:
            log.emit(EVENT_VALIDATION, step=step, losses=validate(model, validation_sampler, config))
        if step % config.checkpoint_every == 0 or step == config.steps:
            save_checkpoint(checkpoint_dir, model, optimizer, step, run, keep_step=True)
    return loss_value


def start_run(config: TrainConfig, resume: Path | None) -> tuple[Path, Poet, torch.optim.AdamW, int]:
    model_config: PoetConfig = POET_PRESETS[config.model]
    model: Poet = Poet(model_config).to(DEVICE)
    optimizer: torch.optim.AdamW = build_optimizer(model, config)
    if resume is None:
        stamp: str = datetime.now().strftime(RUN_STAMP_FORMAT)
        return RUNS_DIR / RUN_NAME_TEMPLATE.format(model=config.model, purpose=PURPOSE, stamp=stamp), model, optimizer, 0
    state: dict[str, Any] = torch.load(CHECKPOINTS_DIR / resume.name / CHECKPOINT_LATEST, map_location=DEVICE, weights_only=False)
    model.load_state_dict(state["model"])
    optimizer.load_state_dict(state["optimizer"])
    torch.set_rng_state(state["generator"])
    return resume, model, optimizer, state["step"]


def run(config: TrainConfig, resume: Path | None, show_dashboard: bool) -> None:
    torch.manual_seed(config.seed)
    tokenizer: SlopperTokenizer = SlopperTokenizer(SELECTED_MODEL_PATH)
    run_dir: Path
    model: Poet
    optimizer: torch.optim.AdamW
    first_step: int
    run_dir, model, optimizer, first_step = start_run(config, resume)
    shards: dict[str, Any] = json.loads((TEXT_SHARDS_DIR / SHARD_INFO_FILE).read_text())
    log: EventLog = EventLog(run_dir)
    dashboard: LiveDashboard | None = None
    if show_dashboard:
        dashboard = LiveDashboard()
        log.subscribe(dashboard.consume)
        dashboard.start()
    run_info: dict[str, Any] = {
        "name": run_dir.name,
        "purpose": PURPOSE,
        "model": config.model,
        "parameters": model.parameter_count(),
        "model_config": asdict(model.config),
        "train_config": asdict(config),
        "manifest_hash": shards["manifest_hash"],
        "tokenizer_sha256": shards["tokenizer_sha256"],
        "resumed_from_step": first_step,
    }
    log.emit(EVENT_RUN, **run_info)
    try:
        final_loss: float = train(log, model, optimizer, tokenizer, config, first_step, CHECKPOINTS_DIR / run_dir.name, run_info)
        log.emit(EVENT_END, final_loss=final_loss)
    finally:
        log.close()
        if dashboard is not None:
            dashboard.stop()
    print(f"run: {run_dir}")
    print(f"checkpoints: {CHECKPOINTS_DIR / run_dir.name}")


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Pretrain the poet on the tokenized corpus.")
    parser.add_argument("--preset", choices=sorted(TRAINING_PRESETS), default=next(iter(TRAINING_PRESETS)))
    parser.add_argument("--resume", type=Path, help="run directory to resume from its latest checkpoint")
    parser.add_argument("--steps", type=int, help="override the preset's number of steps")
    parser.add_argument("--dashboard", action="store_true")
    arguments: argparse.Namespace = parser.parse_args()
    config: TrainConfig = TRAINING_PRESETS[arguments.preset]
    if arguments.steps is not None:
        config = replace(config, steps=arguments.steps, warmup_steps=min(config.warmup_steps, arguments.steps // 10))
    run(config, arguments.resume, arguments.dashboard)


if __name__ == "__main__":
    main()
