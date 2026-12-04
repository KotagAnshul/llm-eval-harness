"""Evaluation harness for a small LLM support assistant."""

from pathlib import Path

__version__ = "0.1.0"

#: Repository root (two levels above this package when installed from source).
REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
KB_DIR = DATA_DIR / "kb"
