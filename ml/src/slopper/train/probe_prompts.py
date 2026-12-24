import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from slopper.paths import CURATION_DIR
from slopper.train.pretrain_constants import (
    DEFAULT_GUESS_PROMPT,
    DEFAULT_PROBE_PROMPTS,
    PROBES_FILE_NAME,
    PROBES_KEY_GUESS,
    PROBES_KEY_LANG,
    PROBES_KEY_PROMPTS,
    PROBES_KEY_TEXT,
)

PROBES_PATH: Path = CURATION_DIR / PROBES_FILE_NAME


@dataclass(frozen=True, slots=True)
class ProbePrompts:
    prompts: tuple[tuple[str, str], ...]
    guess: tuple[str, str]


def as_pair(entry: dict[str, Any]) -> tuple[str, str]:
    return str(entry[PROBES_KEY_LANG]), str(entry[PROBES_KEY_TEXT])


def load_probe_prompts(path: Path = PROBES_PATH) -> ProbePrompts:
    if not path.exists():
        return ProbePrompts(prompts=DEFAULT_PROBE_PROMPTS, guess=DEFAULT_GUESS_PROMPT)
    data: dict[str, Any] = tomllib.loads(path.read_text())
    prompts: tuple[tuple[str, str], ...] = tuple(as_pair(entry) for entry in data.get(PROBES_KEY_PROMPTS, []))
    guess: tuple[str, str] = DEFAULT_GUESS_PROMPT
    if PROBES_KEY_GUESS in data:
        guess = as_pair(data[PROBES_KEY_GUESS])
    return ProbePrompts(prompts=prompts or DEFAULT_PROBE_PROMPTS, guess=guess)
