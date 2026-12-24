from pathlib import Path
from typing import Final

from slopper.paths import MANIFEST_DIR

MANIFEST_PATH: Final[Path] = MANIFEST_DIR / "manifest.db"

KIND_TEXT: Final[str] = "text"
KIND_IMAGE: Final[str] = "image"
ALLOWED_KINDS: Final[tuple[str, ...]] = (KIND_TEXT, KIND_IMAGE)

LICENSE_PD: Final[str] = "PD"
LICENSE_CC0: Final[str] = "CC0"
LICENSE_CC_BY: Final[str] = "CC-BY"
LICENSE_CC_BY_SA: Final[str] = "CC-BY-SA"
ALLOWED_LICENSES: Final[tuple[str, ...]] = (
    LICENSE_PD,
    LICENSE_CC0,
    LICENSE_CC_BY,
    LICENSE_CC_BY_SA,
)

CAPTION_ORIGIN_METADATA: Final[str] = "metadata"
CAPTION_ORIGIN_MANUAL: Final[str] = "manual"
CAPTION_ORIGIN_SELF_CAPTIONER: Final[str] = "self_captioner"
ALLOWED_CAPTION_ORIGINS: Final[tuple[str, ...]] = (
    CAPTION_ORIGIN_METADATA,
    CAPTION_ORIGIN_MANUAL,
    CAPTION_ORIGIN_SELF_CAPTIONER,
)

LANG_IT: Final[str] = "it"
LANG_EN: Final[str] = "en"
LANG_MIXED: Final[str] = "mixed"
ALLOWED_LANGS: Final[tuple[str, ...]] = (LANG_IT, LANG_EN, LANG_MIXED)

EU_COPYRIGHT_TERM_YEARS: Final[int] = 70

HASH_CHUNK_BYTES: Final[int] = 1 << 20
MANIFEST_HASH_FIELD_SEPARATOR: Final[str] = "|"
MANIFEST_HASH_ROW_SEPARATOR: Final[str] = "\n"
TEXT_ENCODING: Final[str] = "utf-8"

CURATION_KEY_LANGUAGES_TAKEN_WHOLE: Final[str] = "languages_taken_whole"
CURATION_KEY_BOOKSHELVES: Final[str] = "bookshelves"
CURATION_KEY_SUBJECT_PATTERNS: Final[str] = "subject_patterns"

CURATION_KEY_EXCLUSIONS: Final[str] = "exclusions"
CURATION_KEY_EXCLUSION_ID: Final[str] = "id"
CURATION_KEY_EXCLUSION_NOTE: Final[str] = "note"

UNICODE_NORMAL_FORM: Final[str] = "NFC"
WINDOWS_NEWLINE: Final[str] = "\r\n"
OLD_MAC_NEWLINE: Final[str] = "\r"
NEWLINE: Final[str] = "\n"
PARAGRAPH_SEPARATOR: Final[str] = "\n\n"
EXCESS_BLANK_LINES_PATTERN: Final[str] = r"\n{3,}"

WRAP_MIN_LINES: Final[int] = 3
WRAP_MIN_WIDTH: Final[int] = 60
WRAP_MAX_WIDTH: Final[int] = 80
WRAP_WIDTH_TOLERANCE: Final[int] = 15
WRAP_FULL_LINE_SHARE: Final[float] = 0.8
WRAP_TWO_LINE_MIN_FIRST: Final[int] = 60
SPACE: Final[str] = " "
