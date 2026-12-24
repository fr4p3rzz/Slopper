from pathlib import Path
from typing import Final

from slopper.data.wikisource_constants import SOURCE_NAME
from slopper.paths import CLEAN_DIR

PROCESSOR_NAME: Final[str] = "wikisource_clean"
PROCESSOR_VERSION: Final[str] = "3"
CLEAN_WIKISOURCE_DIR: Final[Path] = CLEAN_DIR / "text" / SOURCE_NAME
CLEAN_FILE_TEMPLATE: Final[str] = "{stem}.txt"
PROGRESS_EVERY_FILES: Final[int] = 10_000
MIN_CLEAN_CHARACTERS: Final[int] = 80

CREDIT_NOTE_TEMPLATE: Final[str] = (
    "Wikisource contributors, \"{title}\", it.wikisource.org, {url}, CC BY-SA 4.0. "
    "Changes: page scans reassembled, wiki markup and editorial notes removed, converted to plain text."
)
PAGE_URL_PREFIX: Final[str] = "https://it.wikisource.org/wiki/"

FIRST: Final[tuple[str, ...]] = ("1",)
SECOND: Final[tuple[str, ...]] = ("2",)
SECOND_OR_FIRST: Final[tuple[str, ...]] = ("2", "1")
TEMPLATE_DISPLAY_PARAMS: Final[dict[str, tuple[str, ...]]] = {
    "Sc": FIRST,
    "Centrato": FIRST,
    "Center": FIRST,
    "Larger": FIRST,
    "Smaller": FIRST,
    "X-smaller": FIRST,
    "Xx-smaller": FIRST,
    "Xxx-larger": FIRST,
    "No rientro": FIRST,
    "Span": FIRST,
    "X-larger": FIRST,
    "Xx-larger": FIRST,
    "Sans-serif": FIRST,
    "Blocco centrato": FIRST,
    "Blocco a destra": FIRST,
    "A destra": FIRST,
    "Spaziato": FIRST,
    "Smaller block": FIRST,
    "Dotted": FIRST,
    "Capolettera": FIRST,
    "Ct": FIRST,
    "Type": FIRST,
    "V2p": FIRST,
    "Nop": FIRST,
    "Ms": FIRST,
    "Vc": FIRST,
    "Verso centrato": FIRST,
    "AutoreIgnoto": FIRST,
    "Indent": SECOND,
    "Pt": SECOND,
    "Ec": SECOND,
    "§": SECOND,
    "Wl": SECOND,
    "AutoreCitato": SECOND_OR_FIRST,
    "Ac": SECOND_OR_FIRST,
    "Testo": SECOND_OR_FIRST,
    "TestoCitato": SECOND_OR_FIRST,
    "TestoAssente": SECOND_OR_FIRST,
    "W": SECOND_OR_FIRST,
}

BLOCK_TEMPLATES: Final[frozenset[str]] = frozenset(
    {
        "Centrato",
        "Center",
        "Blocco centrato",
        "Blocco a destra",
        "A destra",
        "Ct",
        "Smaller block",
        "Indent",
        "Ms",
        "Vc",
        "Verso centrato",
        "No rientro",
    }
)

DROPPED_TAGS: Final[frozenset[str]] = frozenset(
    {"ref", "references", "math", "score", "section", "noinclude", "includeonly", "templatestyles", "gallery", "timeline"}
)
LIST_MARKER_TAGS: Final[frozenset[str]] = frozenset({"li", "dd", "dt"})
LINE_BREAK_TAGS: Final[frozenset[str]] = frozenset({"br", "hr"})
CELL_TAGS: Final[frozenset[str]] = frozenset({"td", "th"})
ROW_TAG: Final[str] = "tr"
DROPPED_LINK_NAMESPACES: Final[frozenset[str]] = frozenset(
    {"file", "immagine", "image", "categoria", "category", "media"}
)
LINK_NAMESPACE_SEPARATOR: Final[str] = ":"
CELL_SEPARATOR: Final[str] = " "
LINE_BREAK: Final[str] = "\n"
HARD_BREAK: Final[str] = "\u2028"
POEM_TAG: Final[str] = "poem"
SOURCE_PARAGRAPH_BREAK_PATTERN: Final[str] = r"\n[ \t]*\n\s*"
PARAGRAPH_BREAK: Final[str] = "\n\n"
NO_BREAK_SPACE: Final[str] = "\u00a0"
SPACE: Final[str] = " "
MAGIC_WORD_PATTERN: Final[str] = r"__[A-Z]+__"
INLINE_SPACE_RUN_PATTERN: Final[str] = r"[ \t]{2,}"
BLOCK_TAG_PATTERN: Final[str] = r"(?i)</?(?:div|center|p|blockquote)\b[^>]*>"
INLINE_TAG_PATTERN: Final[str] = r"(?i)</?(?:span|font|big|u|s)\b[^>]*>"
LEFTOVER_TAG_PATTERN: Final[str] = r"</?[A-Za-z][^>]*>"
LINE_INDENT_MARKER_PATTERN: Final[str] = r"^[:;*#]+[ \t]*"
WIKI_QUOTE_PATTERN: Final[str] = r"'{2,}"
PARSER_FUNCTION_PREFIX: Final[str] = "#"
TEMPLATE_OPEN: Final[str] = "{{"
MAX_RENDER_PASSES: Final[int] = 3
LINK_PARAM_SEPARATOR: Final[str] = "|"
MAX_INITIAL_LETTERS: Final[int] = 1
DETACHED_INITIAL_PATTERN: Final[str] = r"(?m)^([^\W\d_])\n(?=[^\W\d_])"

REASON_TOO_SHORT: Final[str] = "too_short_after_cleaning"
REASON_DUPLICATE_CONTENT: Final[str] = "duplicate_content"
REASON_SEPARATOR: Final[str] = ":"
DUPLICATE_REASON_LIKE: Final[str] = REASON_DUPLICATE_CONTENT + REASON_SEPARATOR + "%"
