import re
from typing import Any

from slopper.data.constants import NEWLINE
from slopper.data.gutenberg import latest_death_year
from slopper.data.gutenberg_clean_constants import (
    ANTHOLOGY_MIN_BYLINES,
    ANTHOLOGY_RISK_DEATH_YEAR,
    ANTHOLOGY_SUBJECT_PATTERN,
    BYLINE_PATTERN,
    BYLINE_STOPWORD_PATTERN,
    COMPILER_ROLE_PATTERN,
    END_MARKER_PATTERN,
    HEADER_COPYRIGHTED_MARKER,
    MODERN_COPYRIGHT_FALSE_POSITIVE_PATTERN,
    MODERN_COPYRIGHT_PATTERN,
    NON_COMMERCIAL_EDITION_PATTERN,
    PERMISSION_NOTICE_PATTERN,
    REASON_ANTHOLOGY_SUBJECT,
    REASON_MANUAL_EXCLUSION,
    REASON_MODERN_COPYRIGHT,
    REASON_NON_COMMERCIAL_EDITION,
    REASON_PERMISSION_NOTICE,
    REASON_PG_COPYRIGHTED,
    REASON_POSSIBLE_ANTHOLOGY,
    REASON_SEPARATOR,
    ROLE_MARKER,
    START_MARKER_PATTERN,
    SUPERSEDED_EDITION_PATTERN,
    TRADITIONAL_CONTENT_PATTERN,
)
from slopper.data.gutenberg_constants import (
    COLUMN_AUTHORS,
    COLUMN_SUBJECTS,
    COLUMN_TITLE,
    PERSON_SEPARATOR,
)

START_MARKER_REGEX: re.Pattern[str] = re.compile(START_MARKER_PATTERN, re.MULTILINE)
END_MARKER_REGEX: re.Pattern[str] = re.compile(END_MARKER_PATTERN, re.MULTILINE)
NON_COMMERCIAL_EDITION_REGEX: re.Pattern[str] = re.compile(NON_COMMERCIAL_EDITION_PATTERN)
MODERN_COPYRIGHT_REGEX: re.Pattern[str] = re.compile(MODERN_COPYRIGHT_PATTERN)
MODERN_COPYRIGHT_FALSE_POSITIVE_REGEX: re.Pattern[str] = re.compile(MODERN_COPYRIGHT_FALSE_POSITIVE_PATTERN)
PERMISSION_NOTICE_REGEX: re.Pattern[str] = re.compile(PERMISSION_NOTICE_PATTERN)
ANTHOLOGY_SUBJECT_REGEX: re.Pattern[str] = re.compile(ANTHOLOGY_SUBJECT_PATTERN)
SUPERSEDED_EDITION_REGEX: re.Pattern[str] = re.compile(SUPERSEDED_EDITION_PATTERN)
COMPILER_ROLE_REGEX: re.Pattern[str] = re.compile(COMPILER_ROLE_PATTERN)
BYLINE_REGEX: re.Pattern[str] = re.compile(BYLINE_PATTERN)
BYLINE_STOPWORD_REGEX: re.Pattern[str] = re.compile(BYLINE_STOPWORD_PATTERN)
TRADITIONAL_CONTENT_REGEX: re.Pattern[str] = re.compile(TRADITIONAL_CONTENT_PATTERN)


def split_gutenberg(text: str) -> tuple[str, str] | None:
    start: re.Match[str] | None = START_MARKER_REGEX.search(text)
    if start is None:
        return None
    end: re.Match[str] | None = END_MARKER_REGEX.search(text, start.end())
    if end is None:
        return None
    return text[: start.start()], text[start.end() : end.start()]


def with_detail(reason: str, detail: str) -> str:
    return f"{reason}{REASON_SEPARATOR}{detail}"


def screen_catalog(book_id: int, book: dict[str, Any], manual_exclusions: dict[int, str]) -> str | None:
    if book_id in manual_exclusions:
        return with_detail(REASON_MANUAL_EXCLUSION, manual_exclusions[book_id])
    subjects: str = book[COLUMN_SUBJECTS] or ""
    if ANTHOLOGY_SUBJECT_REGEX.search(subjects):
        return REASON_ANTHOLOGY_SUBJECT
    return None


def line_at(text: str, position: int) -> str:
    line_start: int = text.rfind(NEWLINE, 0, position) + 1
    line_end: int = text.find(NEWLINE, position)
    if line_end == -1:
        return text[line_start:]
    return text[line_start:line_end]


def has_modern_copyright(body: str) -> bool:
    match: re.Match[str]
    for match in MODERN_COPYRIGHT_REGEX.finditer(body):
        if not MODERN_COPYRIGHT_FALSE_POSITIVE_REGEX.search(line_at(body, match.start())):
            return True
    return False


def count_distinct_bylines(body: str) -> int:
    names: set[str] = {
        name.strip().upper()
        for name in BYLINE_REGEX.findall(body)
        if not BYLINE_STOPWORD_REGEX.match(name.strip())
    }
    return len(names)


def is_possible_anthology(book: dict[str, Any], body: str) -> bool:
    authors: str = book[COLUMN_AUTHORS] or ""
    persons: list[str] = authors.split(PERSON_SEPARATOR)
    if not all(ROLE_MARKER in person for person in persons):
        return False
    if COMPILER_ROLE_REGEX.search(authors) is None:
        return False
    death_year: int | None = latest_death_year(authors)
    if death_year is None or death_year < ANTHOLOGY_RISK_DEATH_YEAR:
        return False
    if count_distinct_bylines(body) >= ANTHOLOGY_MIN_BYLINES:
        return True
    description: str = f"{book[COLUMN_SUBJECTS] or ''} {book[COLUMN_TITLE] or ''}"
    return TRADITIONAL_CONTENT_REGEX.search(description) is None


def screen_text(header: str, body: str, book: dict[str, Any]) -> str | None:
    if HEADER_COPYRIGHTED_MARKER in header:
        return REASON_PG_COPYRIGHTED
    if NON_COMMERCIAL_EDITION_REGEX.search(body):
        return REASON_NON_COMMERCIAL_EDITION
    if has_modern_copyright(body):
        return REASON_MODERN_COPYRIGHT
    if PERMISSION_NOTICE_REGEX.search(body):
        return REASON_PERMISSION_NOTICE
    if is_possible_anthology(book, body):
        return REASON_POSSIBLE_ANTHOLOGY
    return None


def superseded_by(body: str) -> int | None:
    match: re.Match[str] | None = SUPERSEDED_EDITION_REGEX.search(body)
    if match is None:
        return None
    return int(match.group(1))
