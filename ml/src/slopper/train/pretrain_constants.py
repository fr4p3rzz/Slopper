from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class TrainConfig:
    model: str
    batch_rows: int
    accumulation: int
    steps: int
    peak_learning_rate: float
    final_learning_rate: float
    warmup_steps: int
    weight_decay: float
    validate_every: int
    validation_batches: int
    probe_every: int
    checkpoint_every: int
    seed: int


CYANIDE_TRAINING: Final[TrainConfig] = TrainConfig(
    model="cyanide",
    batch_rows=32,
    accumulation=1,
    steps=12_000,
    peak_learning_rate=2e-3,
    final_learning_rate=2e-4,
    warmup_steps=300,
    weight_decay=0.1,
    validate_every=250,
    validation_batches=20,
    probe_every=250,
    checkpoint_every=2_000,
    seed=1234,
)
OPIUM_TRAINING: Final[TrainConfig] = TrainConfig(
    model="opium",
    batch_rows=16,
    accumulation=2,
    steps=30_000,
    peak_learning_rate=1e-3,
    final_learning_rate=1e-4,
    warmup_steps=1_000,
    weight_decay=0.1,
    validate_every=500,
    validation_batches=20,
    probe_every=500,
    checkpoint_every=5_000,
    seed=1234,
)
TRAINING_PRESETS: Final[dict[str, TrainConfig]] = {preset.model: preset for preset in (CYANIDE_TRAINING, OPIUM_TRAINING)}

PURPOSE: Final[str] = "pretrain"
LANGUAGE_WEIGHTS: Final[dict[str, float]] = {"it": 0.5, "en": 0.5}
DEFAULT_PROBE_PROMPTS: Final[tuple[tuple[str, str], ...]] = (
    ("it", "C'era una volta"),
    ("en", "Once upon a time"),
)
DEFAULT_GUESS_PROMPT: Final[tuple[str, str]] = ("en", "The")
PROBES_FILE_NAME: Final[str] = "probes.toml"
PROBES_KEY_PROMPTS: Final[str] = "prompts"
PROBES_KEY_GUESS: Final[str] = "guess"
PROBES_KEY_LANG: Final[str] = "lang"
PROBES_KEY_TEXT: Final[str] = "text"
SAMPLE_TOKENS: Final[int] = 32
SAMPLE_TEMPERATURE: Final[float] = 0.8
VALIDATION_SEED: Final[int] = 42
CHECKPOINT_LATEST: Final[str] = "latest.pt"
CHECKPOINT_STEP_TEMPLATE: Final[str] = "step_{step:06d}.pt"
NO_DECAY_MAX_DIMENSIONS: Final[int] = 1
