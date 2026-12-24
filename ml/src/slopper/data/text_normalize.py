import re
import unicodedata

from slopper.data.constants import (
    EXCESS_BLANK_LINES_PATTERN,
    NEWLINE,
    OLD_MAC_NEWLINE,
    PARAGRAPH_SEPARATOR,
    UNICODE_NORMAL_FORM,
    WINDOWS_NEWLINE,
)

EXCESS_BLANK_LINES_REGEX: re.Pattern[str] = re.compile(EXCESS_BLANK_LINES_PATTERN)


def normalize_newlines(text: str) -> str:
    return text.replace(WINDOWS_NEWLINE, NEWLINE).replace(OLD_MAC_NEWLINE, NEWLINE)


def strip_trailing_spaces(text: str) -> str:
    return NEWLINE.join(line.rstrip() for line in text.split(NEWLINE))


def normalize_text(text: str) -> str:
    normalized: str = unicodedata.normalize(UNICODE_NORMAL_FORM, normalize_newlines(text))
    normalized = strip_trailing_spaces(normalized)
    normalized = EXCESS_BLANK_LINES_REGEX.sub(PARAGRAPH_SEPARATOR, normalized)
    return normalized.strip() + NEWLINE


def split_paragraphs(text: str) -> list[str]:
    return text.split(PARAGRAPH_SEPARATOR)


def join_paragraphs(paragraphs: list[str]) -> str:
    return PARAGRAPH_SEPARATOR.join(paragraphs)
