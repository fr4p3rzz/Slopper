import hashlib
import sqlite3
from dataclasses import astuple, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path

from slopper.data.constants import (
    ALLOWED_CAPTION_ORIGINS,
    ALLOWED_KINDS,
    ALLOWED_LANGS,
    ALLOWED_LICENSES,
    EU_COPYRIGHT_TERM_YEARS,
    HASH_CHUNK_BYTES,
    MANIFEST_HASH_FIELD_SEPARATOR,
    MANIFEST_HASH_ROW_SEPARATOR,
    MANIFEST_PATH,
    TEXT_ENCODING,
)


def sql_values(values: tuple[str, ...]) -> str:
    quoted: list[str] = [f"'{value}'" for value in values]
    return ", ".join(quoted)


SCHEMA_SQL: str = f"""
CREATE TABLE IF NOT EXISTS files (
    sha256            TEXT PRIMARY KEY,
    kind              TEXT NOT NULL CHECK (kind IN ({sql_values(ALLOWED_KINDS)})),
    local_path        TEXT NOT NULL UNIQUE,
    phash             TEXT,
    source            TEXT NOT NULL,
    source_url        TEXT NOT NULL,
    author            TEXT,
    author_death_year INTEGER,
    license           TEXT NOT NULL CHECK (license IN ({sql_values(ALLOWED_LICENSES)})),
    license_url       TEXT NOT NULL,
    retrieved_at      TEXT NOT NULL,
    caption           TEXT,
    caption_origin    TEXT CHECK (caption_origin IS NULL OR caption_origin IN ({sql_values(ALLOWED_CAPTION_ORIGINS)})),
    tags              TEXT,
    lang              TEXT CHECK (lang IS NULL OR lang IN ({sql_values(ALLOWED_LANGS)})),
    excluded_reason   TEXT
) STRICT;

CREATE TABLE IF NOT EXISTS derived_files (
    sha256            TEXT PRIMARY KEY,
    parent_sha256     TEXT NOT NULL REFERENCES files (sha256),
    local_path        TEXT NOT NULL UNIQUE,
    processor         TEXT NOT NULL,
    processor_version TEXT NOT NULL,
    created_at        TEXT NOT NULL,
    credit_note       TEXT
) STRICT;

CREATE INDEX IF NOT EXISTS derived_files_parent ON derived_files (parent_sha256);
"""


@dataclass(frozen=True, slots=True)
class ManifestRecord:
    sha256: str
    kind: str
    local_path: str
    source: str
    source_url: str
    license: str
    license_url: str
    retrieved_at: str
    author: str | None = None
    author_death_year: int | None = None
    phash: str | None = None
    caption: str | None = None
    caption_origin: str | None = None
    tags: str | None = None
    lang: str | None = None
    excluded_reason: str | None = None


@dataclass(frozen=True, slots=True)
class DerivedRecord:
    sha256: str
    parent_sha256: str
    local_path: str
    processor: str
    processor_version: str
    created_at: str
    credit_note: str | None = None


RECORD_COLUMNS: tuple[str, ...] = tuple(field.name for field in fields(ManifestRecord))
INSERT_SQL: str = (
    f"INSERT INTO files ({', '.join(RECORD_COLUMNS)}) "
    f"VALUES ({', '.join('?' for _ in RECORD_COLUMNS)})"
)
DERIVED_COLUMNS: tuple[str, ...] = tuple(field.name for field in fields(DerivedRecord))
INSERT_DERIVED_SQL: str = (
    f"INSERT INTO derived_files ({', '.join(DERIVED_COLUMNS)}) "
    f"VALUES ({', '.join('?' for _ in DERIVED_COLUMNS)})"
)
EXCLUDE_SQL: str = "UPDATE files SET excluded_reason = ? WHERE sha256 = ?"
DELETE_DERIVED_OF_PARENT_SQL: str = "DELETE FROM derived_files WHERE parent_sha256 = ?"
CLEAR_EXCLUSION_SQL: str = "UPDATE files SET excluded_reason = NULL WHERE sha256 = ?"
DERIVED_PARENT_SQL: str = (
    "SELECT files.source_url FROM derived_files JOIN files ON files.sha256 = derived_files.parent_sha256 "
    "WHERE derived_files.sha256 = ?"
)
HASH_QUERY_SQL: str = (
    "SELECT sha256, license, source FROM files "
    "WHERE excluded_reason IS NULL ORDER BY sha256"
)
DERIVED_HASH_QUERY_SQL: str = (
    "SELECT derived_files.sha256, derived_files.parent_sha256, derived_files.processor_version "
    "FROM derived_files JOIN files ON files.sha256 = derived_files.parent_sha256 "
    "WHERE files.excluded_reason IS NULL ORDER BY derived_files.sha256"
)


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def is_public_domain_in_eu(death_year: int | None, current_year: int) -> bool:
    if death_year is None:
        return False
    return death_year + EU_COPYRIGHT_TERM_YEARS < current_year


def sha256_of_file(path: Path) -> str:
    digest: hashlib._Hash = hashlib.sha256()
    chunk: bytes
    with path.open("rb") as stream:
        while chunk := stream.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA_SQL)


def open_manifest(path: Path = MANIFEST_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection: sqlite3.Connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")
    create_schema(connection)
    return connection


def insert_record(connection: sqlite3.Connection, record: ManifestRecord) -> None:
    with connection:
        connection.execute(INSERT_SQL, astuple(record))


def sha256_of_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def insert_derived(connection: sqlite3.Connection, record: DerivedRecord) -> None:
    with connection:
        connection.execute(DELETE_DERIVED_OF_PARENT_SQL, (record.parent_sha256,))
        connection.execute(INSERT_DERIVED_SQL, astuple(record))


def source_url_of_derived(connection: sqlite3.Connection, sha256: str) -> str | None:
    row: tuple[str] | None = connection.execute(DERIVED_PARENT_SQL, (sha256,)).fetchone()
    if row is None:
        return None
    return row[0]


def mark_excluded(connection: sqlite3.Connection, sha256: str, reason: str) -> None:
    with connection:
        connection.execute(EXCLUDE_SQL, (reason, sha256))
        connection.execute(DELETE_DERIVED_OF_PARENT_SQL, (sha256,))


def clear_exclusion(connection: sqlite3.Connection, sha256: str) -> None:
    with connection:
        connection.execute(CLEAR_EXCLUSION_SQL, (sha256,))


def compute_manifest_hash(connection: sqlite3.Connection) -> str:
    source_rows: list[tuple[str, str, str]] = connection.execute(HASH_QUERY_SQL).fetchall()
    derived_rows: list[tuple[str, str, str]] = connection.execute(DERIVED_HASH_QUERY_SQL).fetchall()
    lines: list[str] = [MANIFEST_HASH_FIELD_SEPARATOR.join(row) for row in source_rows + derived_rows]
    canonical: bytes = MANIFEST_HASH_ROW_SEPARATOR.join(lines).encode(TEXT_ENCODING)
    return hashlib.sha256(canonical).hexdigest()


def main() -> None:
    connection: sqlite3.Connection = open_manifest()
    with connection:
        count: int = connection.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        excluded: int = connection.execute(
            "SELECT COUNT(*) FROM files WHERE excluded_reason IS NOT NULL"
        ).fetchone()[0]
        derived: int = connection.execute("SELECT COUNT(*) FROM derived_files").fetchone()[0]
        print(f"manifest: {MANIFEST_PATH}")
        print(f"source rows: {count} | excluded: {excluded} | derived files: {derived}")
        print(f"hash: {compute_manifest_hash(connection)}")
    connection.close()


if __name__ == "__main__":
    main()
