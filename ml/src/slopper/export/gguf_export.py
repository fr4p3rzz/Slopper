import argparse
from pathlib import Path
from typing import Any

import gguf
import numpy as np
import sentencepiece
import torch

from slopper.export.gguf_constants import (
    BLOCK_PREFIX,
    BLOCK_TENSOR_NAMES,
    GGUF_ARCHITECTURE,
    GGUF_BLOCK_TEMPLATE,
    GGUF_FILE_TEMPLATE,
    GGUF_NAME_PREFIX,
    GGUF_TOKENIZER_MODEL,
    GLOBAL_TENSOR_NAMES,
    METADATA_MANIFEST_HASH,
    METADATA_RUN,
    METADATA_STEP,
    METADATA_TOKENIZER_HASH,
    NEWLINE_TOKEN_TEXT,
)
from slopper.models.poet_constants import PoetConfig
from slopper.paths import CHECKPOINTS_DIR, GGUF_DIR
from slopper.tokenizer.constants import (
    BOS_ID,
    EOS_ID,
    FORM_TAG_SYMBOLS,
    FORM_TAG_TEMPLATE,
    NEWLINE_SYMBOL,
    PAD_ID,
    SELECTED_MODEL_PATH,
    UNK_ID,
)
from slopper.train.pretrain_constants import CHECKPOINT_LATEST

DEVICE_CPU: str = "cpu"


def gguf_tensor_name(name: str) -> str:
    if name in GLOBAL_TENSOR_NAMES:
        return GLOBAL_TENSOR_NAMES[name]
    index: str
    rest: str
    index, rest = name.removeprefix(BLOCK_PREFIX).split(".", 1)
    return GGUF_BLOCK_TEMPLATE.format(index=index, name=BLOCK_TENSOR_NAMES[rest])


def token_type(processor: sentencepiece.SentencePieceProcessor, token_id: int) -> gguf.TokenType:
    if processor.is_unknown(token_id):
        return gguf.TokenType.UNKNOWN
    if processor.is_control(token_id):
        return gguf.TokenType.CONTROL
    if processor.is_byte(token_id):
        return gguf.TokenType.BYTE
    if processor.is_unused(token_id):
        return gguf.TokenType.UNUSED
    if processor.id_to_piece(token_id) == NEWLINE_SYMBOL:
        return gguf.TokenType.USER_DEFINED
    return gguf.TokenType.NORMAL


def gguf_piece_text(piece: str, display_names: dict[str, str]) -> str:
    if piece == NEWLINE_SYMBOL:
        return NEWLINE_TOKEN_TEXT
    return display_names.get(piece, piece)


def write_vocabulary(writer: gguf.GGUFWriter, model_path: Path) -> None:
    processor: sentencepiece.SentencePieceProcessor = sentencepiece.SentencePieceProcessor(model_file=str(model_path))
    ids: range = range(processor.get_piece_size())
    pieces: list[str] = [processor.id_to_piece(token_id) for token_id in ids]
    writer.add_tokenizer_model(GGUF_TOKENIZER_MODEL)
    display_names: dict[str, str] = {symbol: FORM_TAG_TEMPLATE.format(form=form) for form, symbol in FORM_TAG_SYMBOLS.items()}
    writer.add_token_list([gguf_piece_text(piece, display_names) for piece in pieces])
    writer.add_token_scores([processor.get_score(token_id) for token_id in ids])
    writer.add_token_types([token_type(processor, token_id) for token_id in ids])
    writer.add_bos_token_id(BOS_ID)
    writer.add_eos_token_id(EOS_ID)
    writer.add_unk_token_id(UNK_ID)
    writer.add_pad_token_id(PAD_ID)
    writer.add_add_bos_token(False)
    writer.add_add_eos_token(False)


def write_architecture(writer: gguf.GGUFWriter, config: PoetConfig) -> None:
    writer.add_name(GGUF_NAME_PREFIX + config.name)
    writer.add_context_length(config.max_seq_len)
    writer.add_embedding_length(config.dim)
    writer.add_block_count(config.layers)
    writer.add_feed_forward_length(config.ffn_dim)
    writer.add_head_count(config.heads)
    writer.add_head_count_kv(config.heads)
    writer.add_rope_dimension_count(config.head_dim)
    writer.add_rope_freq_base(config.rope_theta)
    writer.add_layer_norm_rms_eps(config.norm_eps)
    writer.add_vocab_size(config.vocab_size)
    writer.add_file_type(gguf.LlamaFileType.ALL_F32)


def export(checkpoint_path: Path, output_dir: Path) -> Path:
    state: dict[str, Any] = torch.load(checkpoint_path, map_location=DEVICE_CPU, weights_only=False)
    run: dict[str, Any] = state["run"]
    config: PoetConfig = PoetConfig(**run["model_config"])
    output_dir.mkdir(parents=True, exist_ok=True)
    output: Path = output_dir / GGUF_FILE_TEMPLATE.format(name=config.name, step=state["step"])
    writer: gguf.GGUFWriter = gguf.GGUFWriter(output, GGUF_ARCHITECTURE)
    write_architecture(writer, config)
    write_vocabulary(writer, SELECTED_MODEL_PATH)
    writer.add_string(METADATA_MANIFEST_HASH, run["manifest_hash"])
    writer.add_string(METADATA_TOKENIZER_HASH, run["tokenizer_sha256"])
    writer.add_string(METADATA_RUN, run["name"])
    writer.add_uint32(METADATA_STEP, state["step"])
    name: str
    tensor: torch.Tensor
    for name, tensor in state["model"].items():
        writer.add_tensor(gguf_tensor_name(name), tensor.float().numpy().astype(np.float32))
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    return output


def latest_checkpoint() -> Path:
    candidates: list[Path] = sorted(CHECKPOINTS_DIR.glob(f"*/{CHECKPOINT_LATEST}"), key=lambda path: path.stat().st_mtime)
    if not candidates:
        raise FileNotFoundError(f"no checkpoint in {CHECKPOINTS_DIR}")
    return candidates[-1]


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Export a poet checkpoint to GGUF for llama.cpp.")
    parser.add_argument("--checkpoint", type=Path, help="checkpoint file; the most recent latest.pt by default")
    parser.add_argument("--out", type=Path, default=GGUF_DIR)
    arguments: argparse.Namespace = parser.parse_args()
    output: Path = export(arguments.checkpoint or latest_checkpoint(), arguments.out)
    print(f"written {output} ({output.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
