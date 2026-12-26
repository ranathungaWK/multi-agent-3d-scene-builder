"""Check: the mesh is watertight, its faces point outwards, and its volume is above zero."""

import numpy as np
import trimesh

from ..contracts.check_results import CheckResult
from ..geometry.meshes import signed_volume


def check_closed_mesh(mesh: trimesh.Trimesh, name: str) -> CheckResult:
    tight, oriented, volume = bool(mesh.is_watertight), bool(mesh.is_winding_consistent), signed_volume(mesh)
    return CheckResult(
        check="closed_mesh",
        applied_to=name,
        passed=tight and oriented and volume > 0,
        measured=f"watertight={tight}, consistent faces={oriented}, volume={volume:.1f} mm3",
        limit="watertight, consistent faces, volume above 0",
        advice="Rebuild this object as one closed solid. Usually two parts only touch along an edge or a face: "
        f"make them overlap by 0.5 mm.{_where(mesh)}",
    )


def _where(mesh: trimesh.Trimesh) -> str:
    """Names up to three places where an edge does not have exactly two faces."""
    edges, count = np.unique(mesh.edges_sorted, axis=0, return_counts=True)
    bad = edges[count != 2]
    if not len(bad):
        return ""
    middles = np.unique(mesh.vertices[bad].mean(axis=1).round(1), axis=0)
    some = middles[np.linspace(0, len(middles) - 1, min(3, len(middles))).astype(int)]
    return " Bad edges are near " + "; ".join(f"x {x:.1f}, y {y:.1f}, z {z:.1f}" for x, y, z in some) + "."
