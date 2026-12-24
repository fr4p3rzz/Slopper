from pathlib import Path
from typing import Final

from slopper.data.constants import LANG_EN, LANG_IT
from slopper.paths import CURATION_DIR, RAW_DIR

SOURCE_NAME: Final[str] = "gutenberg"
USER_AGENT: Final[str] = "slopper-corpus-builder"
REQUEST_TIMEOUT_SECONDS: Final[float] = 60.0

CATALOG_URL: Final[str] = "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv"
ARCHIVE_URL: Final[str] = "https://www.gutenberg.org/cache/epub/feeds/txt-files.tar.zip"
BOOK_PAGE_URL_TEMPLATE: Final[str] = "https://www.gutenberg.org/ebooks/{book_id}"
LICENSE_URL: Final[str] = "https://www.gutenberg.org/policy/license.html"

GUTENBERG_RAW_DIR: Final[Path] = RAW_DIR / SOURCE_NAME
CATALOG_PATH: Final[Path] = GUTENBERG_RAW_DIR / "pg_catalog.csv"
CURATION_PATH: Final[Path] = CURATION_DIR / f"{SOURCE_NAME}.toml"
ARCHIVE_PATH: Final[Path] = GUTENBERG_RAW_DIR / "archive" / "txt-files.tar.zip"
ARCHIVE_INNER_TAR_NAME: Final[str] = "txt-files.tar"
ARCHIVE_MEMBER_PATTERN: Final[str] = r"^cache/epub/(\d+)/pg\1\.txt$"
TAR_STREAM_MODE: Final[str] = "r|"
PROGRESS_EVERY_MEMBERS: Final[int] = 5_000
TEXT_FILE_NAME_TEMPLATE: Final[str] = "pg{book_id}.txt"

RSYNC_EXECUTABLE: Final[str] = "rsync"
RSYNC_MODULE: Final[str] = "rsync.ibiblio.org::gutenberg"
RSYNC_TIMEOUT_SECONDS: Final[int] = 600
RSYNC_SUCCESS_CODES: Final[frozenset[int]] = frozenset({0, 23})
RSYNC_STAGING_DIR: Final[Path] = GUTENBERG_RAW_DIR / "rsync_staging"
RSYNC_FILE_LIST_NAME: Final[str] = "files.txt"
RSYNC_CANDIDATE_TEMPLATES: Final[tuple[str, ...]] = (
    "{tree}/{book_id}/{book_id}-0.txt",
    "{tree}/{book_id}/{book_id}.txt",
)
SINGLE_DIGIT_TREE: Final[str] = "0"
TREE_SEPARATOR: Final[str] = "/"
LINE_SEPARATOR: Final[str] = "\n"

COLUMN_ID: Final[str] = "Text#"
COLUMN_TYPE: Final[str] = "Type"
COLUMN_TITLE: Final[str] = "Title"
COLUMN_LANGUAGE: Final[str] = "Language"
COLUMN_AUTHORS: Final[str] = "Authors"
COLUMN_SUBJECTS: Final[str] = "Subjects"
COLUMN_BOOKSHELVES: Final[str] = "Bookshelves"
COLUMN_DEATH_YEAR: Final[str] = "death_year"

CATALOG_TYPE_TEXT: Final[str] = "Text"
ALLOWED_CATALOG_LANGUAGES: Final[tuple[str, ...]] = (LANG_EN, LANG_IT)
CASE_INSENSITIVE_FLAG: Final[str] = "(?i)"
REGEX_ALTERNATION: Final[str] = "|"

PERSON_SEPARATOR: Final[str] = "; "
ROLE_PATTERN: Final[str] = r"\s*\[([^\]]*)\]\s*$"
DEATH_YEAR_PATTERN: Final[str] = r"-\s*(\d{1,4})\??\s*(BCE)?\s*$"
NON_TEXT_ROLES: Final[frozenset[str]] = frozenset({"Illustrator", "Photographer", "Engraver"})
