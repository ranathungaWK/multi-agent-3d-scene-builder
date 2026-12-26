"""Safe reading and writing of STL files. Files from the sandbox are treated as hostile."""

from __future__ import annotations

import hashlib
import os
import stat
import struct
from pathlib import Path

import numpy as np
import trimesh

MAX_TRIANGLES = 400_000
_RECORD = np.dtype([("normal", "<f4", 3), ("corners", "<f4", (3, 3)), ("extra", "<u2")])


class UnsafeFile(ValueError):
    """The file is not a plain, reasonable, binary STL."""


def read_stl(path: Path, max_triangles: int = MAX_TRIANGLES) -> trimesh.Trimesh:
    """Reads only regular binary STL files of a limited size. Links are refused."""
    try:
        handle = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except OSError as error:
        raise UnsafeFile(f"cannot open {path.name}: {error.strerror}") from error
    with os.fdopen(handle, "rb") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise UnsafeFile("not a regular file")
        if info.st_size < 84 or info.st_size > 84 + 50 * max_triangles:
            raise UnsafeFile(f"file size {info.st_size} is outside the allowed range")
        data = file.read(info.st_size)
    count = struct.unpack("<I", data[80:84])[0]
    if count == 0 or len(data) != 84 + 50 * count:
        raise UnsafeFile("not a valid binary STL")
    corners = np.frombuffer(data, dtype=_RECORD, offset=84)["corners"].astype(np.float64)
    if not np.isfinite(corners).all() or np.abs(corners).max() > 1e5:
        raise UnsafeFile("coordinates are not finite or far too large")
    mesh = trimesh.Trimesh(corners.reshape(-1, 3), np.arange(3 * count).reshape(-1, 3), process=False)
    mesh.merge_vertices(digits_vertex=5)
    mesh.update_faces(mesh.nondegenerate_faces())
    mesh.remove_unreferenced_vertices()
    return mesh


def stl_bytes(mesh: trimesh.Trimesh) -> bytes:
    records = np.zeros(len(mesh.faces), dtype=_RECORD)
    records["corners"] = mesh.triangles
    records["normal"] = np.nan_to_num(mesh.face_normals) if len(mesh.face_normals) == len(mesh.faces) else 0
    header = b"scene-builder, units are millimetres".ljust(80, b" ")
    return header + struct.pack("<I", len(mesh.faces)) + records.tobytes()


def write_bytes_safely(path: Path, data: bytes) -> str:
    """Writes to a temporary name, then renames, so a half-written file is never used."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    with open(temporary, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
    return hashlib.sha256(data).hexdigest()


def write_stl(path: Path, mesh: trimesh.Trimesh) -> str:
    return write_bytes_safely(path, stl_bytes(mesh))
