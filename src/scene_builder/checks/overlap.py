"""Check: no two objects overlap deeper than 0.3 mm."""

import numpy as np
import trimesh

from ..contracts.check_results import CheckResult
from ..geometry.meshes import to_manifold, to_trimesh

MAX_DEPTH = 0.3


def overlap_depth(a: trimesh.Trimesh, b: trimesh.Trimesh) -> float:
    """Thickness of the shared volume in its thinnest direction. The largest shared piece counts."""
    if (a.bounds[0] > b.bounds[1]).any() or (b.bounds[0] > a.bounds[1]).any():
        return 0.0
    shared = to_manifold(a) ^ to_manifold(b)
    deepest = 0.0
    for piece in shared.decompose():
        if piece.volume() < 1e-4:
            continue
        mesh = to_trimesh(piece)
        depth = float(mesh.extents.min())
        if depth > MAX_DEPTH:
            try:
                depth = min(depth, float(np.min(mesh.bounding_box_oriented.primitive.extents)))
            except Exception:  # noqa: BLE001, S110 - very thin pieces have no oriented box
                pass
        deepest = max(deepest, depth)
    return deepest


def check_overlap(a: trimesh.Trimesh, b: trimesh.Trimesh, name_a: str, name_b: str) -> CheckResult:
    depth = overlap_depth(a, b)
    return CheckResult(
        check="overlap",
        applied_to=f"{name_a} and {name_b}",
        passed=depth <= MAX_DEPTH,
        measured=f"depth {depth:.3f} mm",
        limit=f"at most {MAX_DEPTH} mm",
        advice=f"Move {name_a} and {name_b} apart.",
    )
