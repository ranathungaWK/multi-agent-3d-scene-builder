"""Check: the scene is exactly one connected body. A sealed cavity belongs to its outer solid."""

import trimesh

from ..contracts.check_results import CheckResult
from ..geometry.meshes import signed_volume


def solid_bodies(mesh: trimesh.Trimesh) -> tuple[int, int]:
    """Returns (solid bodies, separate surfaces). Cavities are surfaces with a negative volume."""
    surfaces = mesh.split(only_watertight=False)
    return sum(signed_volume(s) > 0 for s in surfaces), len(surfaces)


def check_one_piece(mesh: trimesh.Trimesh, name: str = "scene") -> CheckResult:
    bodies, surfaces = solid_bodies(mesh)
    advice = "Place the objects so that each one rests on its support."
    if name != "scene" and bodies > 1:
        solids = sorted((s for s in mesh.split(only_watertight=False) if signed_volume(s) > 0), key=lambda s: -s.area)
        where = [_box(s) for s in solids[:4]]
        advice = f"These parts do not touch: {'; '.join(where)}. Move or lengthen them so that they overlap by 0.5 mm."
    return CheckResult(
        check="one_piece",
        applied_to=name,
        passed=bodies == 1,
        measured=f"{bodies} solid bodies ({surfaces} separate surfaces)",
        limit="exactly 1 solid body",
        advice=advice,
    )


def _box(part: trimesh.Trimesh) -> str:
    low, high = part.bounds
    return ", ".join(f"{a} {low[i]:.1f} to {high[i]:.1f}" for i, a in enumerate("xyz"))
