from typing import Final

DEVICE: Final[str] = "cuda"
EVENTS_FILE_NAME: Final[str] = "events.jsonl"
RUN_NAME_TEMPLATE: Final[str] = "{model}-{purpose}-{stamp}"
RUN_STAMP_FORMAT: Final[str] = "%Y%m%d-%H%M%S"

EVENT_RUN: Final[str] = "run"
EVENT_STEP: Final[str] = "step"
EVENT_VALIDATION: Final[str] = "validation"
EVENT_SAMPLE: Final[str] = "sample"
EVENT_GUESS: Final[str] = "guess"
EVENT_WEIGHTS: Final[str] = "weights"
EVENT_END: Final[str] = "end"

OVERFIT_SEED: Final[int] = 1234
OVERFIT_BATCH_ROWS: Final[int] = 8
OVERFIT_SEQUENCE_TOKENS: Final[int] = 128
OVERFIT_STEPS: Final[int] = 400
OVERFIT_LEARNING_RATE: Final[float] = 3e-3
OVERFIT_WARMUP_STEPS: Final[int] = 20
OVERFIT_WEIGHT_DECAY: Final[float] = 0.0
OVERFIT_PROBE_EVERY: Final[int] = 25
OVERFIT_PASS_LOSS: Final[float] = 0.1
OVERFIT_PROMPT_TOKENS: Final[int] = 6
OVERFIT_SAMPLE_TOKENS: Final[int] = 24

ADAM_BETAS: Final[tuple[float, float]] = (0.9, 0.95)
GRADIENT_CLIP: Final[float] = 1.0
PROBE_TEMPERATURE: Final[float] = 0.0
GUESS_TOP_K: Final[int] = 5
LOSS_DECIMALS: Final[int] = 4
RATIO_DECIMALS: Final[int] = 6
BYTES_PER_MEGABYTE: Final[int] = 1 << 20

SHARD_TEXT_SUBDIR: Final[str] = "text"
SHARD_FILE_TEMPLATE: Final[str] = "{lang}_{split}.bin"
SHARD_INFO_FILE: Final[str] = "shards.json"
SPLIT_TRAIN: Final[str] = "train"
SPLIT_VALIDATION: Final[str] = "val"
VALIDATION_PER_MILLE: Final[int] = 5
PER_MILLE: Final[int] = 1000
SPLIT_HASH_HEX_DIGITS: Final[int] = 8
HEX_BASE: Final[int] = 16
TOKEN_DTYPE_MAX: Final[int] = 65_535
PRETOKENIZE_WORKERS: Final[int] = 6
PRETOKENIZE_CHUNKSIZE: Final[int] = 16
PRETOKENIZE_PROGRESS_EVERY: Final[int] = 5_000
