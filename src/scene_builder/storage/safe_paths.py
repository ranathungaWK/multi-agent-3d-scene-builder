"""Keeps every file inside its run folder."""

from __future__ import annotations

import re
from pathlib import Path

_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")


class UnsafeName(ValueError):
    pass


def safe_name(name: str) -> str:
    if not _NAME.match(name):
        raise UnsafeName(f"'{name[:60]}' is not allowed: use small letters, digits, _ and -")
    return name


def inside(folder: Path, *parts: str) -> Path:
    """Joins path parts and refuses the result if it leaves the folder."""
    root = folder.resolve()
    path = root.joinpath(*parts).resolve()
    if path != root and root not in path.parents:
        raise UnsafeName(f"path leaves the run folder: {'/'.join(parts)[:80]}")
    return path


def name_from_prompt(prompt: str, limit: int = 40) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", prompt.lower()).strip("_")[:limit].strip("_")
    return text or "scene"
