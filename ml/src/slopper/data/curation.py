import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from slopper.data.constants import (
    CURATION_KEY_BOOKSHELVES,
    CURATION_KEY_EXCLUSION_ID,
    CURATION_KEY_EXCLUSION_NOTE,
    CURATION_KEY_EXCLUSIONS,
    CURATION_KEY_LANGUAGES_TAKEN_WHOLE,
    CURATION_KEY_SUBJECT_PATTERNS,
)


@dataclass(frozen=True, slots=True)
class Curation:
    languages_taken_whole: tuple[str, ...]
    bookshelves: tuple[str, ...]
    subject_patterns: tuple[str, ...]

    def is_empty(self) -> bool:
        return not (self.languages_taken_whole or self.bookshelves or self.subject_patterns)


def read_string_list(table: dict[str, Any], key: str, path: Path) -> tuple[str, ...]:
    value: Any = table.get(key, [])
    if not isinstance(value, list):
        raise ValueError(f"{path}: '{key}' must be a list of strings")
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"{path}: '{key}' must contain only strings")
    return tuple(value)


def load_exclusions(path: Path) -> dict[int, str]:
    if not path.is_file():
        return {}
    table: dict[str, Any]
    with path.open("rb") as stream:
        table = tomllib.load(stream)
    entries: Any = table.get(CURATION_KEY_EXCLUSIONS, [])
    if not isinstance(entries, list):
        raise ValueError(f"{path}: '{CURATION_KEY_EXCLUSIONS}' must be an array of tables")
    exclusions: dict[int, str] = {}
    entry: Any
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get(CURATION_KEY_EXCLUSION_ID), int):
            raise ValueError(f"{path}: every exclusion needs an integer '{CURATION_KEY_EXCLUSION_ID}'")
        exclusions[entry[CURATION_KEY_EXCLUSION_ID]] = str(entry.get(CURATION_KEY_EXCLUSION_NOTE, ""))
    return exclusions


def load_curation(path: Path) -> Curation | None:
    if not path.is_file():
        return None
    table: dict[str, Any]
    with path.open("rb") as stream:
        table = tomllib.load(stream)
    return Curation(
        languages_taken_whole=read_string_list(table, CURATION_KEY_LANGUAGES_TAKEN_WHOLE, path),
        bookshelves=read_string_list(table, CURATION_KEY_BOOKSHELVES, path),
        subject_patterns=read_string_list(table, CURATION_KEY_SUBJECT_PATTERNS, path),
    )
