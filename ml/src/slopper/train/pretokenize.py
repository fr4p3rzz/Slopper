import hashlib
import json
import os
import sqlite3
import time
from multiprocessing import Pool
from pathlib import Path
from typing import BinaryIO

import numpy as np

from slopper.data.constants import TEXT_ENCODING
from slopper.data.manifest import compute_manifest_hash, open_manifest, utc_now_iso
from slopper.paths import ARTIFACTS_DIR, SHARDS_DIR
from slopper.tokenizer.codec import SlopperTokenizer
from slopper.tokenizer.constants import EOS_ID, SAMPLE_LANGUAGES, SELECTED_MODEL_PATH
from slopper.train.train_constants import (
    HEX_BASE,
    PER_MILLE,
    PRETOKENIZE_CHUNKSIZE,
    PRETOKENIZE_PROGRESS_EVERY,
    PRETOKENIZE_WORKERS,
    SHARD_FILE_TEMPLATE,
    SHARD_INFO_FILE,
    SHARD_TEXT_SUBDIR,
    SPLIT_HASH_HEX_DIGITS,
    SPLIT_TRAIN,
    SPLIT_VALIDATION,
    TOKEN_DTYPE_MAX,
    VALIDATION_PER_MILLE,
)

TEXT_SHARDS_DIR: Path = SHARDS_DIR / SHARD_TEXT_SUBDIR
DOCUMENTS_SQL: str = (
    "SELECT derived_files.sha256, derived_files.local_path, files.lang FROM derived_files "
    "JOIN files ON files.sha256 = derived_files.parent_sha256 "
    "WHERE files.excluded_reason IS NULL ORDER BY derived_files.local_path"
)
LOW_PRIORITY: int = 19

worker_tokenizer: SlopperTokenizer | None = None


def split_of(sha256: str) -> str:
    bucket: int = int(sha256[:SPLIT_HASH_HEX_DIGITS], HEX_BASE) % PER_MILLE
    if bucket < VALIDATION_PER_MILLE:
        return SPLIT_VALIDATION
    return SPLIT_TRAIN


def start_worker() -> None:
    global worker_tokenizer
    os.nice(LOW_PRIORITY)
    worker_tokenizer = SlopperTokenizer(SELECTED_MODEL_PATH)


def encode_document(row: tuple[str, str, str]) -> tuple[str, str, bytes]:
    sha256: str
    local_path: str
    lang: str
    sha256, local_path, lang = row
    text: str = (ARTIFACTS_DIR / local_path).read_text(encoding=TEXT_ENCODING)
    tokens: list[int] = worker_tokenizer.encode(text, lang) + [EOS_ID]
    return lang, split_of(sha256), np.asarray(tokens, dtype=np.uint16).tobytes()


def tokenizer_hash() -> str:
    return hashlib.sha256(SELECTED_MODEL_PATH.read_bytes()).hexdigest()


def run() -> None:
    if SlopperTokenizer(SELECTED_MODEL_PATH).vocab_size > TOKEN_DTYPE_MAX:
        raise ValueError("vocabulary too large for uint16 shards")
    TEXT_SHARDS_DIR.mkdir(parents=True, exist_ok=True)
    connection: sqlite3.Connection = open_manifest()
    rows: list[tuple[str, str, str]] = connection.execute(DOCUMENTS_SQL).fetchall()
    manifest_hash: str = compute_manifest_hash(connection)
    connection.close()
    keys: list[tuple[str, str]] = [(lang, split) for lang in SAMPLE_LANGUAGES for split in (SPLIT_TRAIN, SPLIT_VALIDATION)]
    handles: dict[tuple[str, str], BinaryIO] = {
        key: (TEXT_SHARDS_DIR / SHARD_FILE_TEMPLATE.format(lang=key[0], split=key[1])).open("wb") for key in keys
    }
    tokens: dict[tuple[str, str], int] = {key: 0 for key in keys}
    documents: dict[tuple[str, str], int] = {key: 0 for key in keys}
    started: float = time.perf_counter()
    print(f"documents: {len(rows)} | workers: {PRETOKENIZE_WORKERS}", flush=True)
    with Pool(PRETOKENIZE_WORKERS, initializer=start_worker) as pool:
        index: int
        lang: str
        split: str
        payload: bytes
        for index, (lang, split, payload) in enumerate(
            pool.imap(encode_document, rows, chunksize=PRETOKENIZE_CHUNKSIZE), start=1
        ):
            handles[(lang, split)].write(payload)
            tokens[(lang, split)] += len(payload) // np.dtype(np.uint16).itemsize
            documents[(lang, split)] += 1
            if index % PRETOKENIZE_PROGRESS_EVERY == 0:
                print(f"documents: {index}/{len(rows)} | tokens: {sum(tokens.values()):,} | {time.perf_counter() - started:.0f} s", flush=True)
    handle: BinaryIO
    for handle in handles.values():
        handle.close()
    info: dict[str, object] = {
        "created_at": utc_now_iso(),
        "manifest_hash": manifest_hash,
        "tokenizer": SELECTED_MODEL_PATH.name,
        "tokenizer_sha256": tokenizer_hash(),
        "dtype": "uint16",
        "validation_per_mille": VALIDATION_PER_MILLE,
        "shards": {
            SHARD_FILE_TEMPLATE.format(lang=key[0], split=key[1]): {"documents": documents[key], "tokens": tokens[key]}
            for key in keys
        },
    }
    (TEXT_SHARDS_DIR / SHARD_INFO_FILE).write_text(json.dumps(info, indent=2))
    print(json.dumps(info["shards"], indent=2))
    print(f"total tokens: {sum(tokens.values()):,} | {time.perf_counter() - started:.0f} s")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
