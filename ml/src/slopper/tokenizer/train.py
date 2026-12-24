import argparse
import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import sentencepiece

from slopper.data.constants import TEXT_ENCODING
from slopper.data.manifest import utc_now_iso
from slopper.paths import TOKENIZER_DIR
from slopper.tokenizer.codec import SlopperTokenizer
from slopper.tokenizer.constants import (
    BOS_ID,
    BYTE_PIECE_PREFIX,
    CANDIDATE_VOCAB_SIZES,
    CHARACTER_COVERAGE,
    EOS_ID,
    HELDOUT_TEXT_TEMPLATE,
    INPUT_SENTENCE_LIMIT,
    LANGUAGE_TAG_TEMPLATE,
    LINE_BREAK,
    MAX_SENTENCE_BYTES,
    MODEL_INFO_TEMPLATE,
    MODEL_PREFIX_TEMPLATE,
    MODEL_TYPE,
    NEWLINE_SYMBOL,
    NORMALIZATION_RULE,
    REMOVE_EXTRA_WHITESPACES,
    PAD_ID,
    REPORT_PATH,
    RESERVED_SYMBOL_COUNT,
    RESERVED_SYMBOL_TEMPLATE,
    SAMPLE_DIR,
    SAMPLE_INFO_PATH,
    SAMPLE_LANGUAGES,
    SAMPLE_TEXT_TEMPLATE,
    TRAINING_THREADS,
    UNK_ID,
    WORD_PATTERN,
)

WORD_REGEX: re.Pattern[str] = re.compile(WORD_PATTERN)
NFKC: str = "NFKC"


@dataclass(frozen=True, slots=True)
class LanguageMetrics:
    paragraphs: int
    words: int
    tokens: int
    tokens_per_word: float
    characters_per_token: float
    byte_fallback_share: float
    exact_round_trip_share: float


def control_symbols() -> list[str]:
    tags: list[str] = [LANGUAGE_TAG_TEMPLATE.format(lang=lang) for lang in SAMPLE_LANGUAGES]
    reserved: list[str] = [RESERVED_SYMBOL_TEMPLATE.format(index=index) for index in range(RESERVED_SYMBOL_COUNT)]
    return tags + reserved


def train_model(vocab_size: int) -> Path:
    prefix: Path = TOKENIZER_DIR / MODEL_PREFIX_TEMPLATE.format(vocab_size=vocab_size)
    inputs: list[str] = [str(SAMPLE_DIR / SAMPLE_TEXT_TEMPLATE.format(lang=lang)) for lang in SAMPLE_LANGUAGES]
    sentencepiece.SentencePieceTrainer.train(
        input=inputs,
        model_prefix=str(prefix),
        model_type=MODEL_TYPE,
        vocab_size=vocab_size,
        character_coverage=CHARACTER_COVERAGE,
        normalization_rule_name=NORMALIZATION_RULE,
        remove_extra_whitespaces=REMOVE_EXTRA_WHITESPACES,
        byte_fallback=True,
        split_digits=True,
        user_defined_symbols=[NEWLINE_SYMBOL],
        control_symbols=control_symbols(),
        pad_id=PAD_ID,
        unk_id=UNK_ID,
        bos_id=BOS_ID,
        eos_id=EOS_ID,
        max_sentence_length=MAX_SENTENCE_BYTES,
        input_sentence_size=INPUT_SENTENCE_LIMIT,
        shuffle_input_sentence=False,
        num_threads=TRAINING_THREADS,
        minloglevel=1,
    )
    return prefix.with_suffix(".model")


def heldout_paragraphs(lang: str) -> list[str]:
    path: Path = SAMPLE_DIR / HELDOUT_TEXT_TEMPLATE.format(lang=lang)
    lines: list[str] = path.read_text(encoding=TEXT_ENCODING).split(LINE_BREAK)
    return [line.replace(NEWLINE_SYMBOL, LINE_BREAK) for line in lines if line]


def measure(tokenizer: SlopperTokenizer, paragraphs: list[str]) -> LanguageMetrics:
    words: int = 0
    tokens: int = 0
    characters: int = 0
    byte_tokens: int = 0
    exact: int = 0
    paragraph: str
    for paragraph in paragraphs:
        pieces: list[str] = tokenizer.pieces(paragraph)
        words += len(WORD_REGEX.findall(paragraph))
        tokens += len(pieces)
        characters += len(paragraph)
        byte_tokens += sum(1 for piece in pieces if piece.startswith(BYTE_PIECE_PREFIX))
        if tokenizer.decode(tokenizer.encode(paragraph)) == unicodedata.normalize(NFKC, paragraph):
            exact += 1
    return LanguageMetrics(
        paragraphs=len(paragraphs),
        words=words,
        tokens=tokens,
        tokens_per_word=round(tokens / max(words, 1), 4),
        characters_per_token=round(characters / max(tokens, 1), 4),
        byte_fallback_share=round(byte_tokens / max(tokens, 1), 6),
        exact_round_trip_share=round(exact / max(len(paragraphs), 1), 4),
    )


def evaluate(model_path: Path, heldout: dict[str, list[str]]) -> dict[str, Any]:
    tokenizer: SlopperTokenizer = SlopperTokenizer(model_path)
    metrics: dict[str, LanguageMetrics] = {lang: measure(tokenizer, paragraphs) for lang, paragraphs in heldout.items()}
    ratio: float = metrics["it"].tokens_per_word / metrics["en"].tokens_per_word
    return {
        "vocab_size": tokenizer.vocab_size,
        "it_to_en_tokens_per_word_ratio": round(ratio, 4),
        "languages": {lang: asdict(values) for lang, values in metrics.items()},
    }


def run(vocab_sizes: list[int]) -> None:
    sample_info: dict[str, Any] = json.loads(SAMPLE_INFO_PATH.read_text())
    heldout: dict[str, list[str]] = {lang: heldout_paragraphs(lang) for lang in SAMPLE_LANGUAGES}
    report: list[dict[str, Any]] = []
    vocab_size: int
    for vocab_size in vocab_sizes:
        print(f"training vocab {vocab_size}...", flush=True)
        model_path: Path = train_model(vocab_size)
        result: dict[str, Any] = evaluate(model_path, heldout)
        info: dict[str, Any] = {
            "created_at": utc_now_iso(),
            "manifest_hash": sample_info["manifest_hash"],
            "sample": sample_info,
            "model_type": MODEL_TYPE,
            "normalization": NORMALIZATION_RULE,
            "special_symbols": {"newline": NEWLINE_SYMBOL, "control": control_symbols()},
            "evaluation": result,
        }
        (TOKENIZER_DIR / MODEL_INFO_TEMPLATE.format(vocab_size=vocab_size)).write_text(json.dumps(info, indent=2))
        report.append(result)
        print(json.dumps(result), flush=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2))


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Train and compare Slopper tokenizers.")
    parser.add_argument("--vocab", type=int, nargs="*", default=list(CANDIDATE_VOCAB_SIZES))
    arguments: argparse.Namespace = parser.parse_args()
    run(arguments.vocab)


if __name__ == "__main__":
    main()
