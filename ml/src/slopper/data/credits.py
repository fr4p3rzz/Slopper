import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from slopper.data.credits_constants import (
    EMAIL_PATTERN,
    GUTENBERG_ENTRY_TEMPLATE,
    GUTENBERG_LICENSE_LABEL,
    GUTENBERG_MARKDOWN_HEADER,
    GUTENBERG_MARKDOWN_PATH,
    GUTENBERG_TABLE_HEADER,
    GUTENBERG_TABLE_PATH,
    GUTENBERG_VOLUNTEERS_TEMPLATE,
    NEWLINE,
    PERSON_SEPARATOR,
    SOURCE_GUTENBERG,
    SOURCE_WIKISOURCE,
    SUMMARY_PATH,
    SUMMARY_TEMPLATE,
    TITLE_SEPARATOR,
    TSV_FORBIDDEN_PATTERN,
    TSV_SEPARATOR,
    UNKNOWN_AUTHOR,
    WIKISOURCE_CHANGES,
    WIKISOURCE_ENTRY_TEMPLATE,
    WIKISOURCE_LICENSE_LABEL,
    WIKISOURCE_MARKDOWN_HEADER,
    WIKISOURCE_MARKDOWN_PATH,
    WIKISOURCE_TABLE_HEADER,
    WIKISOURCE_TABLE_PATH,
)
from slopper.data.gutenberg_clean import book_id_of_url, load_catalog_by_id
from slopper.data.gutenberg_constants import COLUMN_TITLE
from slopper.data.manifest import compute_manifest_hash, open_manifest, utc_now_iso
from slopper.data.wikisource_clean import title_of_url
from slopper.data.wikisource_constants import INDEX_PATH
from slopper.data.wikisource_extract import page_url
from slopper.paths import CREDITS_DIR

EMAIL_REGEX: re.Pattern[str] = re.compile(EMAIL_PATTERN, re.IGNORECASE)
TSV_FORBIDDEN_REGEX: re.Pattern[str] = re.compile(TSV_FORBIDDEN_PATTERN)

USED_SOURCES_SQL: str = (
    "SELECT files.source_url, files.author, derived_files.credit_note FROM files "
    "JOIN derived_files ON derived_files.parent_sha256 = files.sha256 "
    "WHERE files.source = ? AND files.excluded_reason IS NULL ORDER BY files.source_url"
)
VERIFIED_PEOPLE_SQL: str = "SELECT COUNT(*) FROM authors WHERE death_year IS NOT NULL"


def without_emails(text: str) -> str:
    return EMAIL_REGEX.sub("", text).strip()


def tsv_cell(value: str) -> str:
    return TSV_FORBIDDEN_REGEX.sub(" ", value).strip()


def write_table(path: Path, header: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
    lines: list[str] = [TSV_SEPARATOR.join(header)]
    lines += [TSV_SEPARATOR.join(tsv_cell(cell) for cell in row) for row in rows]
    path.write_text(NEWLINE.join(lines) + NEWLINE)


def gutenberg_credits(connection: sqlite3.Connection) -> int:
    used: list[tuple[str, str | None, str | None]] = connection.execute(USED_SOURCES_SQL, (SOURCE_GUTENBERG,)).fetchall()
    catalog: dict[int, dict[str, Any]] = load_catalog_by_id({book_id_of_url(url) for url, _, _ in used})
    entries: list[str] = [GUTENBERG_MARKDOWN_HEADER]
    rows: list[tuple[str, ...]] = []
    url: str
    author: str | None
    note: str | None
    for url, author, note in used:
        book_id: int = book_id_of_url(url)
        title: str = tsv_cell(catalog.get(book_id, {}).get(COLUMN_TITLE) or str(book_id))
        authors: str = author or UNKNOWN_AUTHOR
        volunteers: str = without_emails(note or "")
        entry: str = GUTENBERG_ENTRY_TEMPLATE.format(title=title, authors=authors, url=url)
        if volunteers:
            entry += GUTENBERG_VOLUNTEERS_TEMPLATE.format(credits=tsv_cell(volunteers))
        entries.append(entry)
        rows.append((str(book_id), title, authors, url, GUTENBERG_LICENSE_LABEL, volunteers))
    GUTENBERG_MARKDOWN_PATH.write_text(NEWLINE.join(entries) + NEWLINE)
    write_table(GUTENBERG_TABLE_PATH, GUTENBERG_TABLE_HEADER, rows)
    return len(rows)


def wikisource_credits(connection: sqlite3.Connection) -> tuple[int, int]:
    used: list[tuple[str, str | None, str | None]] = connection.execute(USED_SOURCES_SQL, (SOURCE_WIKISOURCE,)).fetchall()
    pages_by_work: dict[str, int] = defaultdict(int)
    people_by_work: dict[str, dict[str, None]] = defaultdict(dict)
    rows: list[tuple[str, ...]] = []
    url: str
    people: str | None
    for url, people, _ in used:
        title: str = title_of_url(url)
        work: str = title.split(TITLE_SEPARATOR, 1)[0]
        pages_by_work[work] += 1
        person: str
        for person in (people or "").split(PERSON_SEPARATOR):
            if person:
                people_by_work[work][person] = None
        rows.append((title, people or UNKNOWN_AUTHOR, url, WIKISOURCE_LICENSE_LABEL, WIKISOURCE_CHANGES))
    entries: list[str] = [WIKISOURCE_MARKDOWN_HEADER]
    work: str
    for work in sorted(pages_by_work):
        credited: str = PERSON_SEPARATOR.join(people_by_work[work]) or UNKNOWN_AUTHOR
        entries.append(
            WIKISOURCE_ENTRY_TEMPLATE.format(title=work, people=credited, url=page_url(work), pages=pages_by_work[work])
        )
    WIKISOURCE_MARKDOWN_PATH.write_text(NEWLINE.join(entries) + NEWLINE)
    write_table(WIKISOURCE_TABLE_PATH, WIKISOURCE_TABLE_HEADER, rows)
    return len(rows), len(pages_by_work)


def verified_people() -> int:
    if not INDEX_PATH.exists():
        return 0
    index: sqlite3.Connection = sqlite3.connect(INDEX_PATH)
    count: int = index.execute(VERIFIED_PEOPLE_SQL).fetchone()[0]
    index.close()
    return count


def run() -> None:
    CREDITS_DIR.mkdir(parents=True, exist_ok=True)
    connection: sqlite3.Connection = open_manifest()
    gutenberg_count: int = gutenberg_credits(connection)
    wikisource_count: int
    wikisource_works: int
    wikisource_count, wikisource_works = wikisource_credits(connection)
    summary: str = SUMMARY_TEMPLATE.format(
        gutenberg_count=gutenberg_count,
        wikisource_count=wikisource_count,
        wikisource_works=wikisource_works,
        wikidata_count=verified_people(),
        wikisource_changes=WIKISOURCE_CHANGES,
        generated_on=utc_now_iso(),
        manifest_hash=compute_manifest_hash(connection),
    )
    connection.close()
    SUMMARY_PATH.write_text(summary)
    print(f"credits written to {CREDITS_DIR}")
    print(f"gutenberg: {gutenberg_count} books | wikisource: {wikisource_count} pages, {wikisource_works} works")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
