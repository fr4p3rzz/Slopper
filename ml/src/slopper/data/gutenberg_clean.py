import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import polars as pl

from slopper.data.body_scrub import scrub_paragraphs
from slopper.data.constants import NEWLINE, TEXT_ENCODING
from slopper.data.curation import load_exclusions
from slopper.data.gutenberg_clean_constants import (
    BOILERPLATE_PARAGRAPH_PATTERN,
    CLEAN_GUTENBERG_DIR,
    CREDIT_PARAGRAPH_PATTERN,
    CREDIT_SEARCH_PARAGRAPHS,
    CREDIT_SEPARATOR,
    END_OF_EBOOK_LINE_PATTERN,
    END_OF_EBOOK_TAIL_CHARACTERS,
    EXCLUSIONS_PATH,
    MAX_BOILERPLATE_PARAGRAPH_CHARACTERS,
    MIN_CLEAN_CHARACTERS,
    PROCESSOR_NAME,
    PROCESSOR_VERSION,
    PROGRESS_EVERY_FILES,
    REASON_DUPLICATE_CONTENT,
    REASON_MISSING_MARKERS,
    REASON_NOT_IN_CATALOG,
    REASON_SEPARATOR,
    REASON_SUPERSEDED_EDITION,
    REASON_TOO_SHORT,
    SINGLE_SPACE,
    TRANSCRIBER_NOTE_PATTERN,
    WHITESPACE_RUN_PATTERN,
)
from slopper.data.gutenberg_constants import (
    BOOK_PAGE_URL_TEMPLATE,
    CATALOG_PATH,
    COLUMN_ID,
    SOURCE_NAME,
    TEXT_FILE_NAME_TEMPLATE,
)
from slopper.data.gutenberg_screening import (
    screen_catalog,
    screen_text,
    split_gutenberg,
    superseded_by,
    with_detail,
)
from slopper.data.manifest import (
    DerivedRecord,
    insert_derived,
    mark_excluded,
    open_manifest,
    sha256_of_bytes,
    source_url_of_derived,
    utc_now_iso,
)
from slopper.data.text_normalize import (
    join_paragraphs,
    normalize_newlines,
    normalize_text,
    split_paragraphs,
    unwrap_paragraph,
)
from slopper.paths import ARTIFACTS_DIR

CREDIT_PARAGRAPH_REGEX: re.Pattern[str] = re.compile(CREDIT_PARAGRAPH_PATTERN)
BOILERPLATE_PARAGRAPH_REGEX: re.Pattern[str] = re.compile(BOILERPLATE_PARAGRAPH_PATTERN)
TRANSCRIBER_NOTE_REGEX: re.Pattern[str] = re.compile(TRANSCRIBER_NOTE_PATTERN)
END_OF_EBOOK_LINE_REGEX: re.Pattern[str] = re.compile(END_OF_EBOOK_LINE_PATTERN)
WHITESPACE_RUN_REGEX: re.Pattern[str] = re.compile(WHITESPACE_RUN_PATTERN)

SOURCE_ROWS_SQL: str = (
    "SELECT sha256, local_path, source_url FROM files "
    "WHERE source = ? AND excluded_reason IS NULL ORDER BY local_path"
)
DONE_PARENTS_SQL: str = "SELECT parent_sha256 FROM derived_files WHERE processor = ? AND processor_version = ?"


@dataclass(frozen=True, slots=True)
class CleanedText:
    text: str
    credit_note: str | None


def book_id_of_url(source_url: str) -> int:
    return int(source_url.rsplit("/", 1)[1])


def load_catalog_by_id(book_ids: set[int]) -> dict[int, dict[str, Any]]:
    catalog: pl.DataFrame = (
        pl.read_csv(CATALOG_PATH, infer_schema=False)
        .with_columns(pl.col(COLUMN_ID).cast(pl.Int64))
        .filter(pl.col(COLUMN_ID).is_in(list(book_ids)))
    )
    return {row[COLUMN_ID]: row for row in catalog.iter_rows(named=True)}


def cut_end_of_ebook_line(text: str) -> str:
    tail_start: int = max(0, len(text) - END_OF_EBOOK_TAIL_CHARACTERS)
    matches: list[re.Match[str]] = list(END_OF_EBOOK_LINE_REGEX.finditer(text, tail_start))
    if not matches:
        return text
    return text[: matches[-1].start()]


def collapse_whitespace(text: str) -> str:
    return WHITESPACE_RUN_REGEX.sub(SINGLE_SPACE, text).strip()


def extract_credits(paragraphs: list[str]) -> tuple[list[str], str | None]:
    credits: list[str] = []
    kept: list[str] = []
    index: int
    paragraph: str
    for index, paragraph in enumerate(paragraphs):
        if index < CREDIT_SEARCH_PARAGRAPHS and CREDIT_PARAGRAPH_REGEX.match(paragraph):
            credits.append(collapse_whitespace(paragraph))
            continue
        kept.append(paragraph)
    if not credits:
        return kept, None
    return kept, CREDIT_SEPARATOR.join(credits)


def drop_boilerplate(paragraph: str) -> str | None:
    if TRANSCRIBER_NOTE_REGEX.match(paragraph):
        return None
    if BOILERPLATE_PARAGRAPH_REGEX.search(paragraph) is None:
        return paragraph
    if len(paragraph) <= MAX_BOILERPLATE_PARAGRAPH_CHARACTERS:
        return None
    lines: list[str] = [line for line in paragraph.split(NEWLINE) if BOILERPLATE_PARAGRAPH_REGEX.search(line) is None]
    return NEWLINE.join(lines)


def clean_body(body: str, scrub_stats: Counter[str]) -> CleanedText:
    normalized: str = normalize_text(cut_end_of_ebook_line(body))
    paragraphs: list[str]
    credit_note: str | None
    paragraphs, credit_note = extract_credits(split_paragraphs(normalized))
    unscrubbed: list[str] = [cleaned for cleaned in map(drop_boilerplate, paragraphs) if cleaned]
    kept: list[str] = [unwrap_paragraph(paragraph) for paragraph in scrub_paragraphs(unscrubbed, True, scrub_stats)]
    return CleanedText(text=normalize_text(join_paragraphs(kept)), credit_note=credit_note)


def exclude(connection: sqlite3.Connection, sha256: str, destination: Path, reason: str, stats: Counter[str]) -> None:
    mark_excluded(connection, sha256, reason)
    destination.unlink(missing_ok=True)
    stats[reason.split(REASON_SEPARATOR, 1)[0]] += 1


def process_book(
    connection: sqlite3.Connection,
    row: tuple[str, str, str],
    catalog: dict[int, dict[str, Any]],
    manual_exclusions: dict[int, str],
    included_ids: set[int],
    stats: Counter[str],
    scrub_stats: Counter[str],
) -> None:
    sha256: str
    local_path: str
    source_url: str
    sha256, local_path, source_url = row
    book_id: int = book_id_of_url(source_url)
    destination: Path = CLEAN_GUTENBERG_DIR / TEXT_FILE_NAME_TEMPLATE.format(book_id=book_id)
    book: dict[str, Any] | None = catalog.get(book_id)
    if book is None:
        exclude(connection, sha256, destination, REASON_NOT_IN_CATALOG, stats)
        return
    catalog_reason: str | None = screen_catalog(book_id, book, manual_exclusions)
    if catalog_reason is not None:
        exclude(connection, sha256, destination, catalog_reason, stats)
        return
    raw: str = normalize_newlines((ARTIFACTS_DIR / local_path).read_text(encoding=TEXT_ENCODING))
    parts: tuple[str, str] | None = split_gutenberg(raw)
    if parts is None:
        exclude(connection, sha256, destination, REASON_MISSING_MARKERS, stats)
        return
    header: str
    body: str
    header, body = parts
    text_reason: str | None = screen_text(header, body, book)
    if text_reason is not None:
        exclude(connection, sha256, destination, text_reason, stats)
        return
    replacement: int | None = superseded_by(body)
    if replacement is not None and replacement != book_id and replacement in included_ids:
        exclude(connection, sha256, destination, with_detail(REASON_SUPERSEDED_EDITION, str(replacement)), stats)
        return
    cleaned: CleanedText = clean_body(body, scrub_stats)
    if len(cleaned.text) < MIN_CLEAN_CHARACTERS:
        exclude(connection, sha256, destination, REASON_TOO_SHORT, stats)
        return
    content: bytes = cleaned.text.encode(TEXT_ENCODING)
    content_sha256: str = sha256_of_bytes(content)
    twin_url: str | None = source_url_of_derived(connection, content_sha256)
    if twin_url is not None and twin_url != source_url:
        exclude(connection, sha256, destination, with_detail(REASON_DUPLICATE_CONTENT, str(book_id_of_url(twin_url))), stats)
        return
    destination.write_bytes(content)
    record: DerivedRecord = DerivedRecord(
        sha256=content_sha256,
        parent_sha256=sha256,
        local_path=destination.relative_to(ARTIFACTS_DIR).as_posix(),
        processor=PROCESSOR_NAME,
        processor_version=PROCESSOR_VERSION,
        created_at=utc_now_iso(),
        credit_note=cleaned.credit_note,
    )
    insert_derived(connection, record)
    stats["cleaned"] += 1


def run() -> None:
    CLEAN_GUTENBERG_DIR.mkdir(parents=True, exist_ok=True)
    connection: sqlite3.Connection = open_manifest()
    rows: list[tuple[str, str, str]] = connection.execute(SOURCE_ROWS_SQL, (SOURCE_NAME,)).fetchall()
    done: set[str] = {
        parent for (parent,) in connection.execute(DONE_PARENTS_SQL, (PROCESSOR_NAME, PROCESSOR_VERSION)).fetchall()
    }
    included_ids: set[int] = {book_id_of_url(row[2]) for row in rows}
    pending: list[tuple[str, str, str]] = [row for row in rows if row[0] not in done]
    catalog: dict[int, dict[str, Any]] = load_catalog_by_id(included_ids)
    manual_exclusions: dict[int, str] = load_exclusions(EXCLUSIONS_PATH)
    print(f"sources: {len(rows)} | already cleaned: {len(done)} | to process: {len(pending)}", flush=True)
    stats: Counter[str] = Counter()
    scrub_stats: Counter[str] = Counter()
    index: int
    row: tuple[str, str, str]
    for index, row in enumerate(pending, start=1):
        process_book(connection, row, catalog, manual_exclusions, included_ids, stats, scrub_stats)
        if index % PROGRESS_EVERY_FILES == 0:
            print(f"processed: {index} | {dict(stats)}", flush=True)
    connection.close()
    print(f"done: {dict(stats)}")
    print(f"scrubbed: {dict(scrub_stats.most_common())}")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
