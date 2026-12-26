"""Check: the mesh is watertight, its faces point outwards, and its volume is above zero."""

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
        "make them overlap by 0.5 mm.",
    )
