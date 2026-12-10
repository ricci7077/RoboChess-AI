"""I link relativi della documentazione Markdown puntano a file esistenti."""
from __future__ import annotations

from pathlib import Path
import re
from urllib.parse import unquote

import pytest


pytestmark = pytest.mark.core

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^\]\n]*\]\((<[^>\n]+>|[^)\s]+)(?:\s+\"[^\"\n]*\")?\)")
FENCE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)
CODE = re.compile(r"`[^`\n]+`")
SKIPPED_PARTS = {"build", "dist", "node_modules"}
ROOT_FILES = {"README.md", "AGENTS.md", "CLAUDE.md", "CHANGELOG.md"}


def markdown_files() -> list[Path]:
    files = []
    for file in ROOT.rglob("*.md"):
        parts = file.relative_to(ROOT).parts
        if any(part.startswith(".") or part in SKIPPED_PARTS or part.endswith(".egg-info") for part in parts):
            continue
        files.append(file)
    return sorted(files)


def relative_targets(file: Path) -> list[str]:
    text = CODE.sub("", FENCE.sub("", file.read_text(encoding="utf-8")))
    targets = []
    for match in LINK.finditer(text):
        target = match.group(1).strip("<>")
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE) or target.startswith("#"):
            continue
        path = unquote(target.split("#", 1)[0].split("?", 1)[0])
        if path:
            targets.append(path)
    return targets


def test_relative_markdown_links_resolve() -> None:
    broken = [f"{file.relative_to(ROOT).as_posix()} -> {target}"
              for file in markdown_files() for target in relative_targets(file)
              if not (file.parent / target).exists()]
    assert not broken, "Link rotti:\n" + "\n".join(broken)


def test_root_keeps_only_entry_documents() -> None:
    assert {file.name for file in ROOT.glob("*.md")} == ROOT_FILES
