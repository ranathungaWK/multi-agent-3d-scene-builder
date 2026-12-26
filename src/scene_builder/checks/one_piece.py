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
    return CheckResult(
        check="one_piece",
        applied_to=name,
        passed=bodies == 1,
        measured=f"{bodies} solid bodies ({surfaces} separate surfaces)",
        limit="exactly 1 solid body",
        advice="Place the objects so that each one rests on its support.",
    )
