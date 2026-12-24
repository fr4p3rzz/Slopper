from pathlib import Path
from typing import Final

from slopper.data.text_form_constants import FORM_DRAMA, FORM_PROSE, FORM_VERSE
from slopper.paths import TOKENIZER_DIR

SAMPLE_DIR: Final[Path] = TOKENIZER_DIR / "sample"
SAMPLE_TEXT_TEMPLATE: Final[str] = "train_{lang}.txt"
HELDOUT_TEXT_TEMPLATE: Final[str] = "heldout_{lang}.txt"
SAMPLE_INFO_PATH: Final[Path] = SAMPLE_DIR / "sample.json"
MODEL_PREFIX_TEMPLATE: Final[str] = "slopper_bpe_{vocab_size}"
MODEL_INFO_TEMPLATE: Final[str] = "slopper_bpe_{vocab_size}.json"
MODEL_FILE_SUFFIX: Final[str] = ".model"
REPORT_PATH: Final[Path] = TOKENIZER_DIR / "comparison.json"

SAMPLE_LANGUAGES: Final[tuple[str, ...]] = ("it", "en")
SAMPLE_SEED: Final[int] = 20261224
TRAIN_CHARACTERS_PER_LANGUAGE: Final[int] = 120_000_000
HELDOUT_CHARACTERS_PER_LANGUAGE: Final[int] = 4_000_000
MAX_CHARACTERS_PER_DOCUMENT: Final[int] = 40_000
HELDOUT_DOCUMENT_SHARE: Final[float] = 0.05
MIN_PARAGRAPH_CHARACTERS: Final[int] = 20
MAX_PARAGRAPH_CHARACTERS: Final[int] = 6_000

PARAGRAPH_SEPARATOR: Final[str] = "\n\n"
LINE_BREAK: Final[str] = "\n"
NEWLINE_SYMBOL: Final[str] = "<nl>"
LANGUAGE_TAG_TEMPLATE: Final[str] = "<{lang}>"
RESERVED_SYMBOL_TEMPLATE: Final[str] = "<reserved_{index:02d}>"
RESERVED_SYMBOL_COUNT: Final[int] = 16
FORM_TAG_SYMBOLS: Final[dict[str, str]] = {
    FORM_PROSE: RESERVED_SYMBOL_TEMPLATE.format(index=0),
    FORM_DRAMA: RESERVED_SYMBOL_TEMPLATE.format(index=1),
    FORM_VERSE: RESERVED_SYMBOL_TEMPLATE.format(index=2),
}
FORM_TAG_TEMPLATE: Final[str] = "<{form}>"

CANDIDATE_VOCAB_SIZES: Final[tuple[int, ...]] = (16_000, 24_000, 28_000, 32_000)
SELECTED_VOCAB_SIZE: Final[int] = 28_000
MODEL_TYPE: Final[str] = "bpe"
CHARACTER_COVERAGE: Final[float] = 0.9999
NORMALIZATION_RULE: Final[str] = "nmt_nfkc"
MAX_SENTENCE_BYTES: Final[int] = 16_384
INPUT_SENTENCE_LIMIT: Final[int] = 3_000_000
TRAINING_THREADS: Final[int] = 8
PAD_ID: Final[int] = 0
UNK_ID: Final[int] = 1
BOS_ID: Final[int] = 2
EOS_ID: Final[int] = 3
BYTE_PIECE_PREFIX: Final[str] = "<0x"
WORD_PATTERN: Final[str] = r"\w+"
REMOVE_EXTRA_WHITESPACES: Final[bool] = False
SELECTED_MODEL_PATH: Final[Path] = TOKENIZER_DIR / (MODEL_PREFIX_TEMPLATE.format(vocab_size=SELECTED_VOCAB_SIZE) + MODEL_FILE_SUFFIX)
