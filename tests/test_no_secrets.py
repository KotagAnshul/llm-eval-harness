"""Guard rail: fail if anything that looks like an API key is in the repo."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),          # Anthropic
    re.compile(r"sk-(?:proj-)?[A-Za-z0-9]{32,}"),       # OpenAI
    re.compile(r"AKIA[0-9A-Z]{16}"),                    # AWS access key id
    re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"),          # GitHub token
]


def _repo_files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
        return [ROOT / p for p in out.stdout.splitlines()]
    except (OSError, subprocess.CalledProcessError):
        return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]


def test_patterns_catch_examples():
    fake = "sk-ant-" + "a" * 30
    assert any(p.search(fake) for p in SECRET_PATTERNS)


def test_no_secrets_committed():
    hits = []
    for path in _repo_files():
        if not path.is_file():
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        hits += [f"{path.relative_to(ROOT)}" for p in SECRET_PATTERNS if p.search(text)]
    assert not hits, f"possible secrets in: {hits}"


def test_env_files_are_ignored():
    ignore = (ROOT / ".gitignore").read_text().splitlines()
    assert ".env" in ignore
