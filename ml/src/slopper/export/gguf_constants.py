from typing import Final

GGUF_ARCHITECTURE: Final[str] = "llama"
GGUF_TOKENIZER_MODEL: Final[str] = "llama"
GGUF_FILE_TEMPLATE: Final[str] = "{name}-step{step}.gguf"
GGUF_NAME_PREFIX: Final[str] = "slopper-"
METADATA_MANIFEST_HASH: Final[str] = "slopper.manifest_hash"
METADATA_TOKENIZER_HASH: Final[str] = "slopper.tokenizer_sha256"
METADATA_RUN: Final[str] = "slopper.run"
METADATA_STEP: Final[str] = "slopper.step"
NEWLINE_TOKEN_TEXT: Final[str] = "\n"

GLOBAL_TENSOR_NAMES: Final[dict[str, str]] = {
    "embedding.weight": "token_embd.weight",
    "norm.weight": "output_norm.weight",
}
BLOCK_PREFIX: Final[str] = "blocks."
BLOCK_TENSOR_NAMES: Final[dict[str, str]] = {
    "attention_norm.weight": "attn_norm.weight",
    "attention.wq.weight": "attn_q.weight",
    "attention.wk.weight": "attn_k.weight",
    "attention.wv.weight": "attn_v.weight",
    "attention.wo.weight": "attn_output.weight",
    "ffn_norm.weight": "ffn_norm.weight",
    "feed_forward.w1.weight": "ffn_gate.weight",
    "feed_forward.w3.weight": "ffn_up.weight",
    "feed_forward.w2.weight": "ffn_down.weight",
}
GGUF_BLOCK_TEMPLATE: Final[str] = "blk.{index}.{name}"
