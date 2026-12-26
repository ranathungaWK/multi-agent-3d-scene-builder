"""Keeps finished objects under their content hash, so good objects are reused and never rebuilt."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import trimesh

from ..geometry.stl_files import read_stl, stl_bytes, write_bytes_safely
from .safe_paths import inside


class ObjectStore:
    """Files named by hash, plus an index from build key (what was asked) to file (what was made)."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.index_file = folder / "index.json"
        self.index: dict[str, dict[str, str]] = {}
        if self.index_file.exists():
            self.index = json.loads(self.index_file.read_text())

    def put(self, mesh: trimesh.Trimesh) -> str:
        data = stl_bytes(mesh)
        digest = hashlib.sha256(data).hexdigest()
        path = self.path(digest)
        if not path.exists():
            write_bytes_safely(path, data)
        return digest

    def path(self, digest: str) -> Path:
        return inside(self.folder, f"{digest}.stl")

    def get(self, digest: str) -> trimesh.Trimesh:
        path = self.path(digest)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("a stored object was changed on disk")
        return read_stl(path)

    def remember(self, build_key: str, digest: str, source: str) -> None:
        self.index[build_key] = {"file": digest, "source": source}
        self._save()

    def forget(self, build_key: str) -> None:
        """Marks an object as bad, so it is never reused."""
        if self.index.pop(build_key, None) is not None:
            self._save()

    def find(self, build_key: str) -> tuple[str, str] | None:
        found = self.index.get(build_key)
        return (found["file"], found["source"]) if found and self.path(found["file"]).exists() else None

    def _save(self) -> None:
        write_bytes_safely(self.index_file, json.dumps(self.index, indent=1).encode())
