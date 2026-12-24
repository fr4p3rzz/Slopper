import re
import statistics
from collections import Counter
from dataclasses import dataclass, field

from slopper.data.constants import NEWLINE
from slopper.data.text_form_constants import (
    DRAMA_MIN_PARAGRAPH_SHARE,
    FORM_DRAMA,
    FORM_PROSE,
    FORM_VERSE,
    LOWERCASE_START_WORD_PATTERN,
    MIN_SEGMENT_CHARACTERS,
    MIN_SEGMENT_PARAGRAPHS,
    NON_SPEAKER_LABELS,
    OWN_LINE_LABEL_MAX_WORDS,
    OWN_LINE_LABEL_PATTERN,
    PREFIX_LABEL_PATTERN,
    SPEAKER_MIN_DISTINCT,
    SPEAKER_MIN_REPEATS,
    VERSE_MAX_MEDIAN_CHARACTERS,
    VERSE_MIN_LINES,
)
from slopper.data.text_normalize import join_paragraphs, split_paragraphs

OWN_LINE_LABEL_REGEX: re.Pattern[str] = re.compile(OWN_LINE_LABEL_PATTERN)
PREFIX_LABEL_REGEX: re.Pattern[str] = re.compile(PREFIX_LABEL_PATTERN)
LOWERCASE_START_WORD_REGEX: re.Pattern[str] = re.compile(LOWERCASE_START_WORD_PATTERN)
LABEL_TRAILING_PUNCTUATION: str = ".:"


@dataclass(slots=True)
class FormRun:
    form: str
    paragraphs: list[str] = field(default_factory=list)

    @property
    def characters(self) -> int:
        return sum(len(paragraph) for paragraph in self.paragraphs)

    def is_small(self) -> bool:
        return len(self.paragraphs) < MIN_SEGMENT_PARAGRAPHS and self.characters < MIN_SEGMENT_CHARACTERS


@dataclass(frozen=True, slots=True)
class FormSegment:
    form: str
    text: str


def own_line_label(paragraph: str) -> str | None:
    if NEWLINE not in paragraph:
        return None
    first: str = paragraph.split(NEWLINE, 1)[0].strip()
    if not OWN_LINE_LABEL_REGEX.match(first):
        return None
    if len(first.split()) > OWN_LINE_LABEL_MAX_WORDS or LOWERCASE_START_WORD_REGEX.search(first):
        return None
    return first.rstrip(LABEL_TRAILING_PUNCTUATION)


def prefix_label(paragraph: str) -> str | None:
    match: re.Match[str] | None = PREFIX_LABEL_REGEX.match(paragraph.lstrip())
    if match is None:
        return None
    label: str = match.group(1).rstrip(LABEL_TRAILING_PUNCTUATION)
    if label in NON_SPEAKER_LABELS:
        return None
    return label


def paragraph_label(paragraph: str) -> str | None:
    label: str | None = own_line_label(paragraph)
    if label is not None:
        return label
    return prefix_label(paragraph)


def drama_speakers(labels: list[str | None]) -> frozenset[str]:
    counts: Counter[str] = Counter(label for label in labels if label is not None)
    speakers: dict[str, int] = {label: count for label, count in counts.items() if count >= SPEAKER_MIN_REPEATS}
    if len(speakers) < SPEAKER_MIN_DISTINCT:
        return frozenset()
    if sum(speakers.values()) / len(labels) < DRAMA_MIN_PARAGRAPH_SHARE:
        return frozenset()
    return frozenset(speakers)


def is_verse(paragraph: str) -> bool:
    lengths: list[int] = [len(line.strip()) for line in paragraph.split(NEWLINE) if line.strip()]
    if len(lengths) < VERSE_MIN_LINES:
        return False
    return statistics.median(lengths) <= VERSE_MAX_MEDIAN_CHARACTERS


def paragraph_form(paragraph: str, label: str | None, speakers: frozenset[str]) -> str:
    if label is not None and label in speakers:
        return FORM_DRAMA
    if is_verse(paragraph):
        return FORM_VERSE
    return FORM_PROSE


def raw_runs(paragraphs: list[str], forms: list[str]) -> list[FormRun]:
    runs: list[FormRun] = []
    paragraph: str
    form: str
    for paragraph, form in zip(paragraphs, forms):
        if runs and runs[-1].form == form:
            runs[-1].paragraphs.append(paragraph)
            continue
        runs.append(FormRun(form=form, paragraphs=[paragraph]))
    return runs


def dominant_form(runs: list[FormRun]) -> str:
    weights: Counter[str] = Counter()
    run: FormRun
    for run in runs:
        weights[run.form] += run.characters
    return weights.most_common(1)[0][0]


def smooth_runs(runs: list[FormRun]) -> list[FormRun]:
    merged: list[FormRun] = []
    pending: list[str] = []
    run: FormRun
    for run in runs:
        if run.is_small():
            if merged:
                merged[-1].paragraphs.extend(run.paragraphs)
                continue
            pending.extend(run.paragraphs)
            continue
        if merged and merged[-1].form == run.form:
            merged[-1].paragraphs.extend(run.paragraphs)
            continue
        merged.append(FormRun(form=run.form, paragraphs=pending + run.paragraphs))
        pending = []
    if merged:
        return merged
    return [FormRun(form=dominant_form(runs), paragraphs=pending)]


def segment_forms(text: str) -> list[FormSegment]:
    paragraphs: list[str] = [paragraph for paragraph in split_paragraphs(text.strip()) if paragraph.strip()]
    if not paragraphs:
        return []
    labels: list[str | None] = [paragraph_label(paragraph) for paragraph in paragraphs]
    speakers: frozenset[str] = drama_speakers(labels)
    forms: list[str] = [
        paragraph_form(paragraph, label, speakers) for paragraph, label in zip(paragraphs, labels)
    ]
    return [FormSegment(form=run.form, text=join_paragraphs(run.paragraphs)) for run in smooth_runs(raw_runs(paragraphs, forms))]
