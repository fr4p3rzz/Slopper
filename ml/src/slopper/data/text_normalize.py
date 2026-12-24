import re
import unicodedata

from slopper.data.constants import (
    EXCESS_BLANK_LINES_PATTERN,
    NEWLINE,
    OLD_MAC_NEWLINE,
    PARAGRAPH_SEPARATOR,
    SPACE,
    UNICODE_NORMAL_FORM,
    WINDOWS_NEWLINE,
    WRAP_FULL_LINE_SHARE,
    WRAP_MAX_WIDTH,
    WRAP_MIN_LINES,
    WRAP_MIN_WIDTH,
    WRAP_TWO_LINE_MIN_FIRST,
    WRAP_WIDTH_TOLERANCE,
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


def is_hard_wrapped(paragraph: str) -> bool:
    lines: list[str] = paragraph.split(NEWLINE)
    if len(lines) == 1:
        return False
    if len(lines) < WRAP_MIN_LINES:
        return len(lines[0]) >= WRAP_TWO_LINE_MIN_FIRST and not lines[0].startswith(SPACE)
    width: int = max(len(line) for line in lines)
    if width < WRAP_MIN_WIDTH or width > WRAP_MAX_WIDTH:
        return False
    body: list[str] = lines[:-1]
    full: int = sum(1 for line in body if len(line) >= width - WRAP_WIDTH_TOLERANCE)
    return full / len(body) >= WRAP_FULL_LINE_SHARE


def unwrap_paragraph(paragraph: str) -> str:
    if not is_hard_wrapped(paragraph):
        return paragraph
    return SPACE.join(line.strip() for line in paragraph.split(NEWLINE))
