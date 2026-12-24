from dataclasses import dataclass
from typing import Final

from slopper.tokenizer.constants import SELECTED_VOCAB_SIZE

ROPE_THETA: Final[float] = 10_000.0
NORM_EPS: Final[float] = 1e-5
INIT_STD: Final[float] = 0.02
FFN_EXPANSION_NUMERATOR: Final[int] = 8
FFN_EXPANSION_DENOMINATOR: Final[int] = 3
FFN_ROUND_TO: Final[int] = 64
RESIDUAL_SCALE_FACTOR: Final[float] = 2.0


@dataclass(frozen=True, slots=True)
class PoetConfig:
    name: str
    dim: int
    layers: int
    heads: int
    max_seq_len: int
    vocab_size: int = SELECTED_VOCAB_SIZE
    rope_theta: float = ROPE_THETA
    norm_eps: float = NORM_EPS

    @property
    def head_dim(self) -> int:
        return self.dim // self.heads

    @property
    def ffn_dim(self) -> int:
        raw: int = self.dim * FFN_EXPANSION_NUMERATOR // FFN_EXPANSION_DENOMINATOR
        return ((raw + FFN_ROUND_TO - 1) // FFN_ROUND_TO) * FFN_ROUND_TO


CYANIDE: Final[PoetConfig] = PoetConfig(name="cyanide", dim=128, layers=4, heads=4, max_seq_len=256)
OPIUM: Final[PoetConfig] = PoetConfig(name="opium", dim=288, layers=10, heads=6, max_seq_len=512)
POET_PRESETS: Final[dict[str, PoetConfig]] = {preset.name: preset for preset in (CYANIDE, OPIUM)}
