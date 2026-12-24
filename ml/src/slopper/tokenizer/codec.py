from pathlib import Path

import sentencepiece

from slopper.tokenizer.constants import LANGUAGE_TAG_TEMPLATE, LINE_BREAK, NEWLINE_SYMBOL


class SlopperTokenizer:
    def __init__(self, model_path: Path) -> None:
        self.processor: sentencepiece.SentencePieceProcessor = sentencepiece.SentencePieceProcessor(
            model_file=str(model_path)
        )

    @property
    def vocab_size(self) -> int:
        return self.processor.get_piece_size()

    def language_id(self, lang: str) -> int:
        return self.processor.piece_to_id(LANGUAGE_TAG_TEMPLATE.format(lang=lang))

    def encode(self, text: str, lang: str | None = None) -> list[int]:
        ids: list[int] = self.processor.encode(text.replace(LINE_BREAK, NEWLINE_SYMBOL))
        if lang is None:
            return ids
        return [self.language_id(lang)] + ids

    def decode(self, ids: list[int]) -> str:
        return self.processor.decode(ids).replace(NEWLINE_SYMBOL, LINE_BREAK)

    def pieces(self, text: str) -> list[str]:
        return self.processor.encode(text.replace(LINE_BREAK, NEWLINE_SYMBOL), out_type=str)
