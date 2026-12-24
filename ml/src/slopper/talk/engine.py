from dataclasses import dataclass
from pathlib import Path
from typing import Any

import torch

from slopper.models.poet import Poet
from slopper.models.poet_constants import PoetConfig
from slopper.paths import CHECKPOINTS_DIR
from slopper.talk.talk_constants import (
    DEFAULT_LENGTH,
    DEFAULT_REPETITION_PENALTY,
    DEFAULT_TEMPERATURE,
    DEFAULT_TOP_K,
    DEFAULT_TOP_P,
    DEFAULT_VARIANTS,
    REPETITION_WINDOW,
)
from slopper.tokenizer.codec import SlopperTokenizer
from slopper.tokenizer.constants import EOS_ID
from slopper.train.pretrain_constants import CHECKPOINT_LATEST

DEVICE_CUDA: str = "cuda"
DEVICE_CPU: str = "cpu"
RUN_NAME_SEPARATOR: str = "-"


@dataclass(slots=True)
class Settings:
    temperature: float = DEFAULT_TEMPERATURE
    top_k: int = DEFAULT_TOP_K
    top_p: float = DEFAULT_TOP_P
    repetition_penalty: float = DEFAULT_REPETITION_PENALTY
    length: int = DEFAULT_LENGTH
    variants: int = DEFAULT_VARIANTS
    seed: int | None = None


@dataclass(frozen=True, slots=True)
class LoadedPoet:
    name: str
    run: str
    step: int
    model: Poet
    device: str


def latest_checkpoint_of(name: str) -> Path | None:
    candidates: list[Path] = sorted(
        CHECKPOINTS_DIR.glob(f"{name}{RUN_NAME_SEPARATOR}*/{CHECKPOINT_LATEST}"),
        key=lambda path: path.stat().st_mtime,
    )
    if not candidates:
        return None
    return candidates[-1]


def load_poet(checkpoint: Path) -> LoadedPoet:
    device: str = DEVICE_CUDA if torch.cuda.is_available() else DEVICE_CPU
    state: dict[str, Any] = torch.load(checkpoint, map_location=device, weights_only=False)
    config: PoetConfig = PoetConfig(**state["run"]["model_config"])
    model: Poet = Poet(config).to(device)
    model.load_state_dict(state["model"])
    model.eval()
    return LoadedPoet(name=config.name, run=state["run"]["name"], step=state["step"], model=model, device=device)


def penalize_repetitions(logits: torch.Tensor, sequence: torch.Tensor, penalty: float) -> torch.Tensor:
    if penalty <= 1.0:
        return logits
    recent: torch.Tensor = sequence[:, -REPETITION_WINDOW:]
    scores: torch.Tensor = logits.gather(1, recent)
    scores = torch.where(scores > 0, scores / penalty, scores * penalty)
    return logits.scatter(1, recent, scores)


def keep_top_k(logits: torch.Tensor, top_k: int) -> torch.Tensor:
    if top_k <= 0 or top_k >= logits.size(-1):
        return logits
    threshold: torch.Tensor = torch.topk(logits, top_k, dim=-1).values[:, -1:]
    return logits.masked_fill(logits < threshold, float("-inf"))


def keep_top_p(logits: torch.Tensor, top_p: float) -> torch.Tensor:
    if top_p >= 1.0:
        return logits
    sorted_logits: torch.Tensor
    order: torch.Tensor
    sorted_logits, order = torch.sort(logits, descending=True, dim=-1)
    probabilities: torch.Tensor = torch.softmax(sorted_logits, dim=-1)
    before: torch.Tensor = torch.cumsum(probabilities, dim=-1) - probabilities
    sorted_logits = sorted_logits.masked_fill(before > top_p, float("-inf"))
    return torch.full_like(logits, float("-inf")).scatter(1, order, sorted_logits)


def next_tokens(logits: torch.Tensor, settings: Settings, generator: torch.Generator) -> torch.Tensor:
    if settings.temperature <= 0.0:
        return logits.argmax(dim=-1, keepdim=True)
    filtered: torch.Tensor = keep_top_p(keep_top_k(logits / settings.temperature, settings.top_k), settings.top_p)
    return torch.multinomial(torch.softmax(filtered, dim=-1), 1, generator=generator)


@torch.no_grad()
def write(
    poet: LoadedPoet, tokenizer: SlopperTokenizer, prompt: str, lang: str, form: str, settings: Settings, seed: int
) -> list[str]:
    generator: torch.Generator = torch.Generator(device=poet.device).manual_seed(seed)
    context: list[int] = tokenizer.encode(prompt, lang, form)
    sequence: torch.Tensor = torch.tensor([context] * settings.variants, device=poet.device)
    finished: torch.Tensor = torch.zeros(settings.variants, 1, dtype=torch.bool, device=poet.device)
    window: int = poet.model.config.max_seq_len
    _: int
    for _ in range(settings.length):
        logits: torch.Tensor = poet.model(sequence[:, -window:])[:, -1, :].float()
        logits = penalize_repetitions(logits, sequence, settings.repetition_penalty)
        chosen: torch.Tensor = next_tokens(logits, settings, generator)
        chosen = torch.where(finished, torch.full_like(chosen, EOS_ID), chosen)
        finished = finished | (chosen == EOS_ID)
        sequence = torch.cat([sequence, chosen], dim=1)
        if bool(finished.all()):
            break
    prompt_text: str = tokenizer.decode(context)
    return [continuation(tokenizer, row, len(context), prompt_text) for row in sequence.tolist()]


def continuation(tokenizer: SlopperTokenizer, row: list[int], prompt_length: int, prompt_text: str) -> str:
    written: list[int] = row[prompt_length:]
    if EOS_ID in written:
        written = written[: written.index(EOS_ID)]
    return tokenizer.decode(row[:prompt_length] + written)[len(prompt_text) :]
