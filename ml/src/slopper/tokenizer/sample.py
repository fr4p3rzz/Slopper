import json
import random
import sqlite3
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TextIO

from slopper.data.constants import TEXT_ENCODING
from slopper.data.manifest import compute_manifest_hash, open_manifest, utc_now_iso
from slopper.paths import ARTIFACTS_DIR
from slopper.tokenizer.constants import (
    HELDOUT_CHARACTERS_PER_LANGUAGE,
    HELDOUT_DOCUMENT_SHARE,
    HELDOUT_TEXT_TEMPLATE,
    LINE_BREAK,
    MAX_CHARACTERS_PER_DOCUMENT,
    MAX_PARAGRAPH_CHARACTERS,
    MIN_PARAGRAPH_CHARACTERS,
    NEWLINE_SYMBOL,
    PARAGRAPH_SEPARATOR,
    SAMPLE_DIR,
    SAMPLE_INFO_PATH,
    SAMPLE_LANGUAGES,
    SAMPLE_SEED,
    SAMPLE_TEXT_TEMPLATE,
    TRAIN_CHARACTERS_PER_LANGUAGE,
)

DOCUMENTS_SQL: str = (
    "SELECT derived_files.local_path FROM derived_files "
    "JOIN files ON files.sha256 = derived_files.parent_sha256 "
    "WHERE files.excluded_reason IS NULL AND files.lang = ? ORDER BY derived_files.local_path"
)


@dataclass(slots=True)
class SplitStats:
    documents: int = 0
    paragraphs: int = 0
    characters: int = 0


@dataclass(slots=True)
class LanguageStats:
    available_documents: int = 0
    train: SplitStats = field(default_factory=SplitStats)
    heldout: SplitStats = field(default_factory=SplitStats)


def usable_paragraphs(text: str) -> list[str]:
    return [
        paragraph.replace(LINE_BREAK, NEWLINE_SYMBOL)
        for paragraph in text.split(PARAGRAPH_SEPARATOR)
        if MIN_PARAGRAPH_CHARACTERS <= len(paragraph) <= MAX_PARAGRAPH_CHARACTERS
    ]


def excerpt(paragraphs: list[str], rng: random.Random) -> list[str]:
    if not paragraphs:
        return []
    start: int = rng.randrange(len(paragraphs))
    rotated: list[str] = paragraphs[start:] + paragraphs[:start]
    taken: list[str] = []
    total: int = 0
    paragraph: str
    for paragraph in rotated:
        if total + len(paragraph) > MAX_CHARACTERS_PER_DOCUMENT and taken:
            break
        taken.append(paragraph)
        total += len(paragraph)
    return taken


def write_split(documents: list[str], budget: int, destination: Path, rng: random.Random, stats: SplitStats) -> None:
    output: TextIO
    with destination.open("w", encoding=TEXT_ENCODING) as output:
        local_path: str
        for local_path in documents:
            if stats.characters >= budget:
                return
            text: str = (ARTIFACTS_DIR / local_path).read_text(encoding=TEXT_ENCODING)
            chosen: list[str] = excerpt(usable_paragraphs(text), rng)
            if not chosen:
                continue
            output.write(LINE_BREAK.join(chosen) + LINE_BREAK)
            stats.documents += 1
            stats.paragraphs += len(chosen)
            stats.characters += sum(len(paragraph) for paragraph in chosen)


def sample_language(connection: sqlite3.Connection, lang: str, rng: random.Random) -> LanguageStats:
    documents: list[str] = [path for (path,) in connection.execute(DOCUMENTS_SQL, (lang,)).fetchall()]
    rng.shuffle(documents)
    heldout_count: int = max(1, int(len(documents) * HELDOUT_DOCUMENT_SHARE))
    stats: LanguageStats = LanguageStats(available_documents=len(documents))
    write_split(
        documents[:heldout_count],
        HELDOUT_CHARACTERS_PER_LANGUAGE,
        SAMPLE_DIR / HELDOUT_TEXT_TEMPLATE.format(lang=lang),
        rng,
        stats.heldout,
    )
    write_split(
        documents[heldout_count:],
        TRAIN_CHARACTERS_PER_LANGUAGE,
        SAMPLE_DIR / SAMPLE_TEXT_TEMPLATE.format(lang=lang),
        rng,
        stats.train,
    )
    return stats


def run() -> None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    connection: sqlite3.Connection = open_manifest()
    rng: random.Random = random.Random(SAMPLE_SEED)
    languages: dict[str, LanguageStats] = {}
    lang: str
    for lang in SAMPLE_LANGUAGES:
        languages[lang] = sample_language(connection, lang, rng)
        print(f"{lang}: {asdict(languages[lang])}", flush=True)
    info: dict[str, object] = {
        "created_at": utc_now_iso(),
        "manifest_hash": compute_manifest_hash(connection),
        "seed": SAMPLE_SEED,
        "languages": {name: asdict(stats) for name, stats in languages.items()},
    }
    connection.close()
    SAMPLE_INFO_PATH.write_text(json.dumps(info, indent=2))
    print(f"sample written to {SAMPLE_DIR}")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
