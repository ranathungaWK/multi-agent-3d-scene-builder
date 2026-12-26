"""Check: an object that rests on another has no gap larger than 0.1 mm."""

import trimesh

from ..contracts.check_results import CheckResult
from ..geometry.meshes import to_manifold

MAX_GAP = 0.1


def gap(a: trimesh.Trimesh, b: trimesh.Trimesh, search: float = 50.0) -> float:
    """Smallest distance between two solids. Zero if they touch or overlap."""
    return float(to_manifold(a).min_gap(to_manifold(b), search))


def check_contact(item: trimesh.Trimesh, support: trimesh.Trimesh, name: str, support_name: str) -> CheckResult:
    value = gap(item, support)
    return CheckResult(
        check="contact",
        applied_to=f"{name} on {support_name}",
        passed=value <= MAX_GAP,
        measured=f"gap {value:.3f} mm",
        limit=f"at most {MAX_GAP} mm",
        advice=f"Place {name} again so that it rests on {support_name}.",
    )
