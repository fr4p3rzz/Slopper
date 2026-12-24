from typing import Final

FORM_PROSE: Final[str] = "prose"
FORM_DRAMA: Final[str] = "drama"
FORM_VERSE: Final[str] = "verse"
FORMS: Final[tuple[str, ...]] = (FORM_PROSE, FORM_DRAMA, FORM_VERSE)

VERSE_MIN_LINES: Final[int] = 2
VERSE_MAX_MEDIAN_CHARACTERS: Final[int] = 55

OWN_LINE_LABEL_PATTERN: Final[str] = r"^[A-ZÀ-Ý][\w’'.\- ]{0,29}[.:]?$"
OWN_LINE_LABEL_MAX_WORDS: Final[int] = 4
PREFIX_LABEL_PATTERN: Final[str] = r"^_?([A-ZÀ-Ý][\w’'\-]{0,14}\.?(?: [A-ZÀ-Ý][\w’'\-]{0,14}\.?){0,2})[.:]_?\s+\S"
LOWERCASE_START_WORD_PATTERN: Final[str] = r"(?:^|\s)[a-zà-ÿ]"
NON_SPEAKER_LABELS: Final[frozenset[str]] = frozenset(
    {"Mr", "Mrs", "Dr", "St", "Mme", "Mlle", "Messrs", "Sig", "Sigg", "Dott", "Prof", "Ill", "Rev", "Ven", "S"}
)
SPEAKER_MIN_REPEATS: Final[int] = 3
SPEAKER_MIN_DISTINCT: Final[int] = 2
DRAMA_MIN_PARAGRAPH_SHARE: Final[float] = 0.25

MIN_SEGMENT_PARAGRAPHS: Final[int] = 3
MIN_SEGMENT_CHARACTERS: Final[int] = 400
