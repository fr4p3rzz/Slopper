from typing import Final

ORDINAL_WORDS: Final[tuple[str, ...]] = (
    "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth",
    "eleventh", "twelfth", "last", "final",
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "primo", "secondo", "terzo", "quarto", "quinto", "sesto", "settimo", "ottavo", "nono", "decimo",
    "undecimo", "undicesimo", "duodecimo", "dodicesimo", "ultimo", "unico",
    "prima", "seconda", "terza", "quarta", "quinta", "sesta", "settima", "ottava", "nona", "decima",
    "undecima", "undicesima", "duodecima", "dodicesima", "ultima", "unica",
)
HEADING_WORDS: Final[tuple[str, ...]] = (
    "chapter", "chap", "book", "part", "act", "scene", "canto", "section", "stave", "volume", "vol",
    "capitolo", "cap", "libro", "parte", "atto", "scena", "sezione", "tomo", "episodio", "giornata",
)
ROMAN_NUMERAL_PATTERN: Final[str] = r"[ivxlcdm]{1,8}"
HEADING_PATTERN: Final[str] = (
    r"^(?i:(?:" + "|".join(HEADING_WORDS) + r")\.?\s+(?:" + ROMAN_NUMERAL_PATTERN + r"|\d{1,3}|"
    + "|".join(ORDINAL_WORDS) + r"))\b(?:\s*[.:—–\-]+.{0,60}|\s+[^a-zà-ÿ\s].{0,60})?$"
)
SECTION_LABELS: Final[tuple[str, ...]] = (
    "contents", "table of contents", "index", "preface", "introduction", "appendix", "argument", "summary",
    "dedication", "dramatis personae", "persons represented", "the end", "finis", "errata", "glossary",
    "sommario", "indice", "prefazione", "introduzione", "appendice", "argomento", "dedica", "personaggi",
    "interlocutori", "fine", "errata corrige", "glossario", "avvertenza", "proemio", "note",
)
SECTION_LABEL_PATTERN: Final[str] = r"^(?i:(?:" + "|".join(SECTION_LABELS) + r"))\b[^a-zà-ÿ]{0,40}$"
ROMAN_TITLE_PATTERN: Final[str] = r"^[IVXLCDM]{1,8}\.?(?:\s+[^a-zà-ÿ]{0,60})?$"
PAGE_NUMBER_PATTERN: Final[str] = r"(?i)^[\[({]?\s*(?:(?:pg|page|pag|p)\.?\s*)?[-–—]?\s*\d{1,4}\s*[-–—]?\s*[\])}]?\.?$"
SEPARATOR_PATTERN: Final[str] = r"^(?:[*·.•=_~#+\-–—]\s*){3,}$"
CAPS_LINE_PATTERN: Final[str] = r"^(?=(?:[^A-ZÀ-Ý]*[A-ZÀ-Ý]){3})[^a-zà-ÿß]+$"
SPEAKER_PATTERN: Final[str] = r"^[A-ZÀ-Ý][A-ZÀ-Ý .'’\-]{0,30}[.:]?$"
PADDED_NUMBER_TAIL_PATTERN: Final[str] = r"(?:\s{4,}|\s*(?:\.\s?){3,}\s*|\s+»\s*)\d{1,4}\.?\s*$"
INDEX_ENTRY_PATTERN: Final[str] = r",\s*\d{1,4}(?:\s*[-–,]\s*\d{1,4})*\.?$"
ILLUSTRATION_START_PATTERN: Final[str] = r"(?i)^\[(?:illustration|illustrazione|figure|figura|plate|tavola)\b"
INLINE_ILLUSTRATION_PATTERN: Final[str] = r"(?i)\[(?:illustration|illustrazione|figure|figura|plate|tavola)\b[^\]]{0,500}\]"
FOOTNOTE_START_PATTERN: Final[str] = r"(?i)^\[(?:\d{1,3}|[a-z]|footnote[^\]]{0,20}|nota[^\]]{0,20})\]"
FOOTNOTE_HEADING_PATTERN: Final[str] = r"(?i)^(?:footnotes?|notes?|nota)\s*[:.]?$"
INLINE_FOOTNOTE_MARKER_PATTERN: Final[str] = r"\[(?:\d{1,4}|[A-Z])\](?![\w])"
INLINE_PAGE_MARKER_PATTERN: Final[str] = r"(?i)\[(?:pg|page|pag)\.?\s*\d{1,4}\]|\{\d{1,4}\}"
LOWERCASE_LETTER_PATTERN: Final[str] = r"[a-zà-ÿß]"
LETTER_PATTERN: Final[str] = r"[^\W\d_]"

SPEAKER_MIN_REPEATS: Final[int] = 3
SPEAKER_MIN_DISTINCT: Final[int] = 2
NOISY_PARAGRAPH_MIN_LINES: Final[int] = 2
NOISY_PARAGRAPH_SHARE: Final[float] = 0.6
INDEX_PARAGRAPH_MIN_LINES: Final[int] = 3
FRONT_MATTER_MAX_PARAGRAPHS: Final[int] = 60
FRONT_MATTER_MAX_SHARE: Final[float] = 0.2
FRONT_BODY_MIN_LINE_CHARACTERS: Final[int] = 60
FRONT_BODY_MIN_LOWERCASE_SHARE: Final[float] = 0.5
FRONT_BODY_MIN_VERSE_LINES: Final[int] = 3

KIND_PAGE_NUMBER: Final[str] = "page_number"
KIND_SEPARATOR: Final[str] = "separator"
KIND_HEADING: Final[str] = "heading"
KIND_CAPS: Final[str] = "caps_line"
KIND_NUMBERED: Final[str] = "numbered_line"
KIND_INDEX: Final[str] = "index_entry"
KIND_ILLUSTRATION: Final[str] = "illustration"
KIND_FOOTNOTE: Final[str] = "footnote"
KIND_NOISY_PARAGRAPH: Final[str] = "noisy_paragraph"
KIND_FRONT_MATTER: Final[str] = "front_matter"
DROPPED_LINE_KINDS: Final[frozenset[str]] = frozenset({KIND_PAGE_NUMBER, KIND_SEPARATOR, KIND_HEADING})
