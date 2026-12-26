"""Extra checks: number of shelves, handrail side, and objects that must not touch each other."""

from __future__ import annotations

import numpy as np
import trimesh

from ..contracts.check_results import CheckResult
from ..contracts.scene_plan import Feature
from .contact import gap


def shelf_spaces(mesh: trimesh.Trimesh) -> int:
    """Storage levels: spaces between boards, counted along upright lines through the middle."""
    low, high = mesh.bounds
    best = 0
    for fx in (0.5, 0.35, 0.65, 0.25, 0.75):
        for fy in (0.5, 0.3, 0.2):
            origin = np.array([[low[0] + fx * (high[0] - low[0]), low[1] + fy * (high[1] - low[1]), high[2] + 1]])
            z = np.sort(mesh.ray.intersects_location(origin, [[0, 0, -1.0]])[0][:, 2])
            z = z[np.concatenate([[True], np.diff(z) > 1e-4])] if len(z) else z
            if len(z) % 2 == 0 and len(z):
                spaces = z[2::2] - z[1:-1:2]
                best = max(best, int((spaces > 2.0).sum()))
    return best


def check_shelves(mesh: trimesh.Trimesh, name: str, f: Feature) -> CheckResult:
    count = shelf_spaces(mesh)
    return CheckResult(
        check="count",
        applied_to=name,
        passed=count == f.count,
        measured=f"{count} shelf levels",
        limit=f"{f.count} shelf levels",
        advice=f"Use exactly {f.count + 1} horizontal boards (bottom, dividers, top) to make {f.count} open levels.",
    )


def check_handrail(mesh: trimesh.Trimesh, name: str, side: str) -> CheckResult:
    """The stairs climb towards +Y, so the left hand is on the -X side."""
    from .size import step_levels

    levels = step_levels(mesh)
    low, high = mesh.bounds
    top = levels[-1][0] if levels else low[2] + 0.8 * (high[2] - low[2])
    points = trimesh.sample.sample_surface(mesh, 4000, seed=1)[0]
    above = points[points[:, 2] > top + 1.0]
    middle = (low[0] + high[0]) / 2
    found = "none" if len(above) < 5 else ("left" if above[:, 0].mean() < middle else "right")
    return CheckResult(
        check="position",
        applied_to=name,
        passed=found == side,
        measured=f"handrail: {found}",
        limit=f"handrail on the {side}",
        advice=f"The handrail must rise above the steps on the {'-X' if side == 'left' else '+X'} side only, "
        "with the stairs climbing towards +Y.",
    )


def check_apart(a: trimesh.Trimesh, b: trimesh.Trimesh, name_a: str, name_b: str) -> CheckResult:
    value = gap(a, b, 300.0)
    return CheckResult(
        check="spacing",
        applied_to=f"{name_a} and {name_b}",
        passed=value > 0.5,
        measured=f"{value:.2f} mm apart",
        limit="not touching",
        advice=f"Move {name_a} and {name_b} apart.",
    )
