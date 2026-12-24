import re
from collections import Counter

from slopper.data.body_scrub_constants import (
    CAPS_LINE_PATTERN,
    DROPPED_LINE_KINDS,
    FOOTNOTE_HEADING_PATTERN,
    FOOTNOTE_START_PATTERN,
    FRONT_BODY_MIN_LINE_CHARACTERS,
    FRONT_BODY_MIN_LOWERCASE_SHARE,
    FRONT_BODY_MIN_VERSE_LINES,
    FRONT_MATTER_MAX_PARAGRAPHS,
    FRONT_MATTER_MAX_SHARE,
    HEADING_PATTERN,
    ILLUSTRATION_START_PATTERN,
    INDEX_ENTRY_PATTERN,
    INDEX_PARAGRAPH_MIN_LINES,
    INLINE_FOOTNOTE_MARKER_PATTERN,
    INLINE_ILLUSTRATION_PATTERN,
    INLINE_PAGE_MARKER_PATTERN,
    KIND_CAPS,
    KIND_FOOTNOTE,
    KIND_FRONT_MATTER,
    KIND_HEADING,
    KIND_ILLUSTRATION,
    KIND_INDEX,
    KIND_NOISY_PARAGRAPH,
    KIND_NUMBERED,
    KIND_PAGE_NUMBER,
    KIND_SEPARATOR,
    LETTER_PATTERN,
    LOWERCASE_LETTER_PATTERN,
    NOISY_PARAGRAPH_MIN_LINES,
    NOISY_PARAGRAPH_SHARE,
    PADDED_NUMBER_TAIL_PATTERN,
    PAGE_NUMBER_PATTERN,
    ROMAN_TITLE_PATTERN,
    SECTION_LABEL_PATTERN,
    SEPARATOR_PATTERN,
    SPEAKER_MIN_DISTINCT,
    SPEAKER_MIN_REPEATS,
    SPEAKER_PATTERN,
)
from slopper.data.constants import NEWLINE
from slopper.data.text_normalize import join_paragraphs, split_paragraphs

HEADING_REGEX: re.Pattern[str] = re.compile(HEADING_PATTERN)
ROMAN_TITLE_REGEX: re.Pattern[str] = re.compile(ROMAN_TITLE_PATTERN)
SECTION_LABEL_REGEX: re.Pattern[str] = re.compile(SECTION_LABEL_PATTERN)
PAGE_NUMBER_REGEX: re.Pattern[str] = re.compile(PAGE_NUMBER_PATTERN)
SEPARATOR_REGEX: re.Pattern[str] = re.compile(SEPARATOR_PATTERN)
CAPS_LINE_REGEX: re.Pattern[str] = re.compile(CAPS_LINE_PATTERN)
SPEAKER_REGEX: re.Pattern[str] = re.compile(SPEAKER_PATTERN)
PADDED_NUMBER_TAIL_REGEX: re.Pattern[str] = re.compile(PADDED_NUMBER_TAIL_PATTERN)
INDEX_ENTRY_REGEX: re.Pattern[str] = re.compile(INDEX_ENTRY_PATTERN)
ILLUSTRATION_START_REGEX: re.Pattern[str] = re.compile(ILLUSTRATION_START_PATTERN)
INLINE_ILLUSTRATION_REGEX: re.Pattern[str] = re.compile(INLINE_ILLUSTRATION_PATTERN)
FOOTNOTE_START_REGEX: re.Pattern[str] = re.compile(FOOTNOTE_START_PATTERN)
FOOTNOTE_HEADING_REGEX: re.Pattern[str] = re.compile(FOOTNOTE_HEADING_PATTERN)
INLINE_FOOTNOTE_MARKER_REGEX: re.Pattern[str] = re.compile(INLINE_FOOTNOTE_MARKER_PATTERN)
INLINE_PAGE_MARKER_REGEX: re.Pattern[str] = re.compile(INLINE_PAGE_MARKER_PATTERN)
LOWERCASE_LETTER_REGEX: re.Pattern[str] = re.compile(LOWERCASE_LETTER_PATTERN)
LETTER_REGEX: re.Pattern[str] = re.compile(LETTER_PATTERN)


def recurring_speakers(paragraphs: list[str]) -> frozenset[str]:
    counts: Counter[str] = Counter(
        stripped
        for paragraph in paragraphs
        for stripped in (line.strip() for line in paragraph.split(NEWLINE))
        if SPEAKER_REGEX.match(stripped) and CAPS_LINE_REGEX.match(stripped)
    )
    names: frozenset[str] = frozenset(
        name for name, count in counts.items() if count >= SPEAKER_MIN_REPEATS and not SECTION_LABEL_REGEX.match(name)
    )
    if len(names) < SPEAKER_MIN_DISTINCT:
        return frozenset()
    return names


def line_kind(line: str, speakers: frozenset[str]) -> str | None:
    stripped: str = line.strip()
    if not stripped:
        return None
    if PAGE_NUMBER_REGEX.match(stripped):
        return KIND_PAGE_NUMBER
    if SEPARATOR_REGEX.match(stripped):
        return KIND_SEPARATOR
    if PADDED_NUMBER_TAIL_REGEX.search(line):
        return KIND_NUMBERED
    if HEADING_REGEX.match(stripped) or ROMAN_TITLE_REGEX.match(stripped) or FOOTNOTE_HEADING_REGEX.match(stripped):
        return KIND_HEADING
    if SECTION_LABEL_REGEX.match(stripped):
        return KIND_HEADING
    if stripped in speakers:
        return None
    if CAPS_LINE_REGEX.match(stripped):
        return KIND_CAPS
    return None


def clean_inline(line: str) -> str:
    cleaned: str = PADDED_NUMBER_TAIL_REGEX.sub("", line)
    cleaned = INLINE_ILLUSTRATION_REGEX.sub("", cleaned)
    cleaned = INLINE_PAGE_MARKER_REGEX.sub("", cleaned)
    return INLINE_FOOTNOTE_MARKER_REGEX.sub("", cleaned).rstrip()


def is_index_paragraph(lines: list[str]) -> bool:
    if len(lines) < INDEX_PARAGRAPH_MIN_LINES:
        return False
    entries: int = sum(1 for line in lines if INDEX_ENTRY_REGEX.search(line.rstrip()))
    return entries / len(lines) >= NOISY_PARAGRAPH_SHARE


def is_noisy(lines: list[str], kinds: list[str | None]) -> bool:
    noisy: int = sum(1 for kind in kinds if kind is not None)
    if noisy == len(lines):
        return True
    if len(lines) < NOISY_PARAGRAPH_MIN_LINES:
        return False
    return noisy / len(lines) >= NOISY_PARAGRAPH_SHARE


def scrub_paragraph(paragraph: str, speakers: frozenset[str], stats: Counter[str]) -> str | None:
    stripped: str = paragraph.strip()
    if ILLUSTRATION_START_REGEX.match(stripped):
        stats[KIND_ILLUSTRATION] += 1
        return None
    if FOOTNOTE_START_REGEX.match(stripped):
        stats[KIND_FOOTNOTE] += 1
        return None
    lines: list[str] = [line for line in paragraph.split(NEWLINE) if line.strip()]
    if not lines:
        return None
    kinds: list[str | None] = [line_kind(line, speakers) for line in lines]
    if is_noisy(lines, kinds):
        stats[KIND_NOISY_PARAGRAPH if len(lines) > 1 else kinds[0] or KIND_NOISY_PARAGRAPH] += 1
        return None
    if is_index_paragraph(lines):
        stats[KIND_INDEX] += 1
        return None
    kept: list[str] = []
    leading: bool = True
    line: str
    kind: str | None
    for line, kind in zip(lines, kinds):
        if kind in DROPPED_LINE_KINDS or (leading and kind == KIND_CAPS):
            stats[kind] += 1
            continue
        leading = False
        cleaned: str = clean_inline(line)
        if cleaned.strip():
            kept.append(cleaned)
    if not kept:
        return None
    return NEWLINE.join(kept)


def lowercase_share(line: str) -> float:
    letters: int = len(LETTER_REGEX.findall(line))
    if letters == 0:
        return 0.0
    return len(LOWERCASE_LETTER_REGEX.findall(line)) / letters


def is_body_paragraph(paragraph: str) -> bool:
    lines: list[str] = paragraph.split(NEWLINE)
    long_prose: bool = any(
        len(line.strip()) >= FRONT_BODY_MIN_LINE_CHARACTERS and lowercase_share(line) >= FRONT_BODY_MIN_LOWERCASE_SHARE
        for line in lines
    )
    if long_prose:
        return True
    verse_lines: int = sum(1 for line in lines if lowercase_share(line) >= FRONT_BODY_MIN_LOWERCASE_SHARE)
    return verse_lines >= FRONT_BODY_MIN_VERSE_LINES


def drop_front_matter(paragraphs: list[str], stats: Counter[str]) -> list[str]:
    total: int = sum(len(paragraph) for paragraph in paragraphs)
    budget: float = total * FRONT_MATTER_MAX_SHARE
    dropped: int = 0
    index: int
    paragraph: str
    for index, paragraph in enumerate(paragraphs[:FRONT_MATTER_MAX_PARAGRAPHS]):
        if is_body_paragraph(paragraph):
            stats[KIND_FRONT_MATTER] += index
            return paragraphs[index:]
        dropped += len(paragraph)
        if dropped > budget:
            return paragraphs
    return paragraphs


def scrub_paragraphs(paragraphs: list[str], has_front_matter: bool, stats: Counter[str]) -> list[str]:
    speakers: frozenset[str] = recurring_speakers(paragraphs)
    kept: list[str] = [
        scrubbed for scrubbed in (scrub_paragraph(paragraph, speakers, stats) for paragraph in paragraphs) if scrubbed
    ]
    if not has_front_matter:
        return kept
    return drop_front_matter(kept, stats)


def scrub_text(text: str, has_front_matter: bool, stats: Counter[str]) -> str:
    return join_paragraphs(scrub_paragraphs(split_paragraphs(text), has_front_matter, stats))
