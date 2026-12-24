from pathlib import Path
from typing import Final

from slopper.data.gutenberg_constants import SOURCE_NAME
from slopper.paths import CLEAN_DIR, CURATION_DIR

PROCESSOR_NAME: Final[str] = "gutenberg_clean"
PROCESSOR_VERSION: Final[str] = "3"

CLEAN_GUTENBERG_DIR: Final[Path] = CLEAN_DIR / "text" / SOURCE_NAME
EXCLUSIONS_PATH: Final[Path] = CURATION_DIR / f"{SOURCE_NAME}_exclusions.toml"
PROGRESS_EVERY_FILES: Final[int] = 1_000

START_MARKER_PATTERN: Final[str] = r"^\*\*\* *START OF[^\n]*\n"
END_MARKER_PATTERN: Final[str] = r"^\*\*\* *END OF"
END_OF_EBOOK_LINE_PATTERN: Final[str] = r"(?im)^end of (the )?project gutenberg"

HEADER_COPYRIGHTED_MARKER: Final[str] = "COPYRIGHTED Project Gutenberg"
NON_COMMERCIAL_EDITION_PATTERN: Final[str] = r"(?i)world library,? inc"
MODERN_COPYRIGHT_PATTERN: Final[str] = r"(?i)copyright,? (?:\(c\) |by |)(?:19[3-9]\d|20\d\d)"
MODERN_COPYRIGHT_FALSE_POSITIVE_PATTERN: Final[str] = r"(?i)michael (?:s\. )?hart"
PERMISSION_NOTICE_PATTERN: Final[str] = (
    r"(?i)(?:used|reproduced|published|printed|posted|included|reprinted) (?:here |)"
    r"(?:by|with|through) (?:the )?(?:kind |courteous )?permission"
)
ANTHOLOGY_SUBJECT_PATTERN: Final[str] = r"(?i)anthologies|collections|readers \(|selections"
SUPERSEDED_EDITION_PATTERN: Final[str] = r"IMPROVED EDITION OF THIS TITLE WHICH MAY BE VIEWED AT EBOOK \(#(\d+)\)"

COMPILER_ROLE_PATTERN: Final[str] = r"\[(?:Editor|Compiler|Contributor)\]"
ROLE_MARKER: Final[str] = "["
BYLINE_PATTERN: Final[str] = r"(?m)^\s*(?:by|BY|By)\s+([A-Z][A-Za-z.\-'’ ]{2,40}?)\s*[.,]?\s*$"
BYLINE_STOPWORD_PATTERN: Final[str] = r"(?i)^(?:the|a|an|his|her|their|way|means|order|which|this|that)\b"
ANTHOLOGY_MIN_BYLINES: Final[int] = 3
ANTHOLOGY_RISK_DEATH_YEAR: Final[int] = 1890
TRADITIONAL_CONTENT_PATTERN: Final[str] = (
    r"(?i)early works to 1800|folklore|fairy tales|legends|mythology|middle english|old english|"
    r"anglo-saxon|medieval|middle ages|sagas|ballads, (?:english|scottish)|to 1500|16th century|"
    r"17th century|18th century|ancient|classical literature|latin|greek|mediaeval|elizabethan|renaissance"
)

CREDIT_SEARCH_PARAGRAPHS: Final[int] = 8
CREDIT_PARAGRAPH_PATTERN: Final[str] = (
    r"(?i)^(?:produced by|e-?text prepared by|transcribed (?:by|from)|"
    r"this e-?(?:text|book) was (?:produced|prepared)|scanned by|prepared by)"
)
BOILERPLATE_PARAGRAPH_PATTERN: Final[str] = r"(?i)gutenberg|michael (?:s\. )?hart|\*END\*|\betext\b|\be-text\b|\bebook\b"
TRANSCRIBER_NOTE_PATTERN: Final[str] = r"(?i)^\W*transcriber'?s'? notes?\b"
MIN_CLEAN_CHARACTERS: Final[int] = 1_000

REASON_PG_COPYRIGHTED: Final[str] = "copyrighted_pg_ebook"
REASON_NON_COMMERCIAL_EDITION: Final[str] = "non_commercial_edition"
REASON_MODERN_COPYRIGHT: Final[str] = "modern_copyright_notice"
REASON_PERMISSION_NOTICE: Final[str] = "permission_notice"
REASON_ANTHOLOGY_SUBJECT: Final[str] = "anthology_subject"
REASON_POSSIBLE_ANTHOLOGY: Final[str] = "possible_anthology_unverified_contributors"
REASON_MANUAL_EXCLUSION: Final[str] = "manual_exclusion"
REASON_SUPERSEDED_EDITION: Final[str] = "superseded_edition"
REASON_TOO_SHORT: Final[str] = "too_short_after_cleaning"
REASON_DUPLICATE_CONTENT: Final[str] = "duplicate_content"
REASON_MISSING_MARKERS: Final[str] = "missing_gutenberg_markers"
REASON_NOT_IN_CATALOG: Final[str] = "not_in_catalog"
REASON_SEPARATOR: Final[str] = ":"
MAX_BOILERPLATE_PARAGRAPH_CHARACTERS: Final[int] = 1_500
END_OF_EBOOK_TAIL_CHARACTERS: Final[int] = 3_000
WHITESPACE_RUN_PATTERN: Final[str] = r"\s+"
SINGLE_SPACE: Final[str] = " "
CREDIT_SEPARATOR: Final[str] = " | "
