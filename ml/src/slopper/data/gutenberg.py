import argparse
import re
import shutil
import sqlite3
import subprocess
import tarfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

import httpx
import polars as pl

from slopper.data.constants import KIND_TEXT, LICENSE_PD
from slopper.data.gutenberg_constants import (
    ALLOWED_CATALOG_LANGUAGES,
    ARCHIVE_INNER_TAR_NAME,
    ARCHIVE_MEMBER_PATTERN,
    ARCHIVE_PATH,
    BOOK_PAGE_URL_TEMPLATE,
    CASE_INSENSITIVE_FLAG,
    CATALOG_PATH,
    CATALOG_TYPE_TEXT,
    CATALOG_URL,
    COLUMN_AUTHORS,
    COLUMN_BOOKSHELVES,
    COLUMN_DEATH_YEAR,
    COLUMN_ID,
    COLUMN_LANGUAGE,
    COLUMN_SUBJECTS,
    COLUMN_TYPE,
    CURATION_PATH,
    DEATH_YEAR_PATTERN,
    GUTENBERG_RAW_DIR,
    LICENSE_URL,
    NON_TEXT_ROLES,
    PERSON_SEPARATOR,
    PROGRESS_EVERY_MEMBERS,
    REGEX_ALTERNATION,
    LINE_SEPARATOR,
    REQUEST_TIMEOUT_SECONDS,
    ROLE_PATTERN,
    RSYNC_CANDIDATE_TEMPLATES,
    RSYNC_EXECUTABLE,
    RSYNC_FILE_LIST_NAME,
    RSYNC_MODULE,
    RSYNC_STAGING_DIR,
    RSYNC_SUCCESS_CODES,
    RSYNC_TIMEOUT_SECONDS,
    SINGLE_DIGIT_TREE,
    SOURCE_NAME,
    TAR_STREAM_MODE,
    TEXT_FILE_NAME_TEMPLATE,
    TREE_SEPARATOR,
    USER_AGENT,
)
from slopper.data.curation import Curation, load_curation
from slopper.data.manifest import (
    ManifestRecord,
    insert_record,
    is_public_domain_in_eu,
    open_manifest,
    sha256_of_file,
    utc_now_iso,
)
from slopper.paths import ARTIFACTS_DIR

ROLE_REGEX: re.Pattern[str] = re.compile(ROLE_PATTERN)
DEATH_YEAR_REGEX: re.Pattern[str] = re.compile(DEATH_YEAR_PATTERN)
ARCHIVE_MEMBER_REGEX: re.Pattern[str] = re.compile(ARCHIVE_MEMBER_PATTERN)


def death_year_of_person(person: str) -> int | None:
    match: re.Match[str] | None = DEATH_YEAR_REGEX.search(person)
    if match is None:
        return None
    year: int = int(match.group(1))
    if match.group(2) is None:
        return year
    return -year


def role_of_person(person: str) -> str | None:
    match: re.Match[str] | None = ROLE_REGEX.search(person)
    if match is None:
        return None
    return match.group(1)


def latest_death_year(authors: str) -> int | None:
    years: list[int] = []
    person: str
    for person in authors.split(PERSON_SEPARATOR):
        if role_of_person(person) in NON_TEXT_ROLES:
            continue
        year: int | None = death_year_of_person(ROLE_REGEX.sub("", person))
        if year is None:
            return None
        years.append(year)
    if not years:
        return None
    return max(years)


def ensure_catalog() -> None:
    if CATALOG_PATH.exists():
        return
    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    headers: dict[str, str] = {"User-Agent": USER_AGENT}
    with httpx.Client(headers=headers, timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=True) as client:
        response: httpx.Response = client.get(CATALOG_URL)
        response.raise_for_status()
        CATALOG_PATH.write_bytes(response.content)


def curation_filter(curation: Curation) -> pl.Expr:
    conditions: list[pl.Expr] = []
    if curation.languages_taken_whole:
        conditions.append(pl.col(COLUMN_LANGUAGE).is_in(curation.languages_taken_whole))
    if curation.bookshelves:
        conditions.append(pl.col(COLUMN_BOOKSHELVES).fill_null("").str.contains_any(list(curation.bookshelves)))
    if curation.subject_patterns:
        subject_regex: str = CASE_INSENSITIVE_FLAG + REGEX_ALTERNATION.join(curation.subject_patterns)
        conditions.append(pl.col(COLUMN_SUBJECTS).fill_null("").str.contains(subject_regex))
    return pl.any_horizontal(conditions)


def select_eligible_books(
    author_filter: str | None,
    current_year: int,
    curation: Curation | None,
) -> pl.DataFrame:
    catalog: pl.DataFrame = pl.read_csv(CATALOG_PATH, infer_schema=False)
    candidates: pl.DataFrame = catalog.filter(
        (pl.col(COLUMN_TYPE) == CATALOG_TYPE_TEXT)
        & pl.col(COLUMN_LANGUAGE).is_in(ALLOWED_CATALOG_LANGUAGES)
        & pl.col(COLUMN_AUTHORS).is_not_null()
    )
    if curation is not None and not curation.is_empty():
        candidates = candidates.filter(curation_filter(curation))
    if author_filter is not None:
        candidates = candidates.filter(pl.col(COLUMN_AUTHORS).str.contains(author_filter, literal=True))
    return (
        candidates.with_columns(
            pl.col(COLUMN_ID).cast(pl.Int64),
            pl.col(COLUMN_AUTHORS).map_elements(latest_death_year, return_dtype=pl.Int64).alias(COLUMN_DEATH_YEAR),
        )
        .filter(
            pl.col(COLUMN_DEATH_YEAR).map_elements(
                lambda year: is_public_domain_in_eu(year, current_year),
                return_dtype=pl.Boolean,
            )
        )
        .sort(COLUMN_ID)
    )


def known_source_urls(connection: sqlite3.Connection) -> set[str]:
    rows: list[tuple[str]] = connection.execute(
        "SELECT source_url FROM files WHERE source = ?", (SOURCE_NAME,)
    ).fetchall()
    return {row[0] for row in rows}


def pending_books_by_id(eligible: pl.DataFrame, known: set[str]) -> dict[int, dict[str, Any]]:
    return {
        book[COLUMN_ID]: book
        for book in eligible.iter_rows(named=True)
        if BOOK_PAGE_URL_TEMPLATE.format(book_id=book[COLUMN_ID]) not in known
    }


def archive_retrieved_at() -> str:
    modified: datetime = datetime.fromtimestamp(ARCHIVE_PATH.stat().st_mtime, UTC)
    return modified.isoformat(timespec="seconds")


def book_id_of_member(member: tarfile.TarInfo) -> int | None:
    if not member.isfile():
        return None
    match: re.Match[str] | None = ARCHIVE_MEMBER_REGEX.match(member.name)
    if match is None:
        return None
    return int(match.group(1))


def store_book(connection: sqlite3.Connection, book: dict[str, Any], content: bytes, retrieved_at: str) -> None:
    book_id: int = book[COLUMN_ID]
    destination: Path = GUTENBERG_RAW_DIR / TEXT_FILE_NAME_TEMPLATE.format(book_id=book_id)
    destination.write_bytes(content)
    record: ManifestRecord = ManifestRecord(
        sha256=sha256_of_file(destination),
        kind=KIND_TEXT,
        local_path=destination.relative_to(ARTIFACTS_DIR).as_posix(),
        source=SOURCE_NAME,
        source_url=BOOK_PAGE_URL_TEMPLATE.format(book_id=book_id),
        license=LICENSE_PD,
        license_url=LICENSE_URL,
        retrieved_at=retrieved_at,
        author=book[COLUMN_AUTHORS],
        author_death_year=book[COLUMN_DEATH_YEAR],
        lang=book[COLUMN_LANGUAGE],
    )
    insert_record(connection, record)


def extract_from_archive(
    connection: sqlite3.Connection,
    pending: dict[int, dict[str, Any]],
    limit: int | None,
) -> int:
    retrieved_at: str = archive_retrieved_at()
    extracted: int = 0
    scanned: int = 0
    member: tarfile.TarInfo
    with (
        zipfile.ZipFile(ARCHIVE_PATH) as archive,
        archive.open(ARCHIVE_INNER_TAR_NAME) as tar_stream,
        tarfile.open(fileobj=tar_stream, mode=TAR_STREAM_MODE) as tar,
    ):
        for member in tar:
            scanned += 1
            if scanned % PROGRESS_EVERY_MEMBERS == 0:
                print(f"scanned: {scanned} | extracted: {extracted}", flush=True)
            if limit is not None and extracted >= limit:
                break
            book_id: int | None = book_id_of_member(member)
            if book_id not in pending:
                continue
            stream: IO[bytes] | None = tar.extractfile(member)
            if stream is None:
                continue
            store_book(connection, pending.pop(book_id), stream.read(), retrieved_at)
            extracted += 1
    return extracted


def mirror_tree(book_id: int) -> str:
    leading_digits: str = str(book_id)[:-1]
    if not leading_digits:
        return SINGLE_DIGIT_TREE
    return TREE_SEPARATOR.join(leading_digits)


def rsync_candidates(book_id: int) -> list[str]:
    tree: str = mirror_tree(book_id)
    return [template.format(tree=tree, book_id=book_id) for template in RSYNC_CANDIDATE_TEMPLATES]


def first_existing_candidate(book_id: int) -> Path | None:
    candidate: str
    for candidate in rsync_candidates(book_id):
        path: Path = RSYNC_STAGING_DIR / candidate
        if path.is_file():
            return path
    return None


def fetch_missing_with_rsync(connection: sqlite3.Connection, pending: dict[int, dict[str, Any]]) -> int:
    if not pending:
        return 0
    RSYNC_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    file_list: Path = RSYNC_STAGING_DIR / RSYNC_FILE_LIST_NAME
    candidates: list[str] = [candidate for book_id in pending for candidate in rsync_candidates(book_id)]
    file_list.write_text(LINE_SEPARATOR.join(candidates))
    command: list[str] = [
        RSYNC_EXECUTABLE,
        "--archive",
        "--no-motd",
        f"--timeout={RSYNC_TIMEOUT_SECONDS}",
        f"--files-from={file_list}",
        RSYNC_MODULE,
        str(RSYNC_STAGING_DIR),
    ]
    completed: subprocess.CompletedProcess[bytes] = subprocess.run(command, capture_output=True)
    if completed.returncode not in RSYNC_SUCCESS_CODES:
        raise RuntimeError(f"rsync failed with code {completed.returncode}: {completed.stderr.decode()}")
    retrieved_at: str = utc_now_iso()
    fetched: int = 0
    book_id: int
    for book_id in sorted(pending):
        source: Path | None = first_existing_candidate(book_id)
        if source is None:
            continue
        store_book(connection, pending.pop(book_id), source.read_bytes(), retrieved_at)
        fetched += 1
    shutil.rmtree(RSYNC_STAGING_DIR)
    return fetched


def run(limit: int | None, author_filter: str | None) -> None:
    current_year: int = datetime.now(UTC).year
    ensure_catalog()
    curation: Curation | None = load_curation(CURATION_PATH)
    if curation is None:
        print(f"no curation file at {CURATION_PATH}: selecting every eligible book", flush=True)
    else:
        print(f"curation: {CURATION_PATH}", flush=True)
    connection: sqlite3.Connection = open_manifest()
    eligible: pl.DataFrame = select_eligible_books(author_filter, current_year, curation)
    known: set[str] = known_source_urls(connection)
    pending: dict[int, dict[str, Any]] = pending_books_by_id(eligible, known)
    print(f"eligible: {eligible.height} | already in manifest: {len(known)} | to extract: {len(pending)}", flush=True)
    extracted: int = extract_from_archive(connection, pending, limit)
    print(f"extracted from archive: {extracted} | not found in archive: {len(pending)}", flush=True)
    if limit is not None:
        connection.close()
        return
    fetched: int = fetch_missing_with_rsync(connection, pending)
    connection.close()
    print(f"fetched with rsync: {fetched} | still missing: {sorted(pending)}")


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="Extract EU public domain texts from the Project Gutenberg weekly archive."
    )
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of books to extract.")
    parser.add_argument("--author", type=str, default=None, help="Substring filter on the Authors column.")
    arguments: argparse.Namespace = parser.parse_args()
    run(arguments.limit, arguments.author)


if __name__ == "__main__":
    main()
