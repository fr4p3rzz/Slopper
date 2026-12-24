import os
from pathlib import Path
from typing import Final

DATA_DIR_ENV_VAR: Final[str] = "SLOPPER_DATA_DIR"

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[3]
DEFAULT_ARTIFACTS_DIR: Final[Path] = REPO_ROOT / "artifacts"


def resolve_artifacts_dir() -> Path:
    configured: str | None = os.environ.get(DATA_DIR_ENV_VAR)
    if not configured:
        return DEFAULT_ARTIFACTS_DIR
    return Path(configured).expanduser().resolve()


ARTIFACTS_DIR: Final[Path] = resolve_artifacts_dir()
RAW_DIR: Final[Path] = ARTIFACTS_DIR / "raw"
CLEAN_DIR: Final[Path] = ARTIFACTS_DIR / "clean"
MANIFEST_DIR: Final[Path] = ARTIFACTS_DIR / "manifest"
CURATION_DIR: Final[Path] = ARTIFACTS_DIR / "curation"
RUNS_DIR: Final[Path] = ARTIFACTS_DIR / "runs"
CHECKPOINTS_DIR: Final[Path] = ARTIFACTS_DIR / "checkpoints"
SHARDS_DIR: Final[Path] = ARTIFACTS_DIR / "shards"
GGUF_DIR: Final[Path] = ARTIFACTS_DIR / "gguf"
