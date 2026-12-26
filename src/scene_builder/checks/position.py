"""Extra check: beside, in front of, left, right, behind, other side and enclosed."""

from __future__ import annotations

import numpy as np
import trimesh

from ..contracts.check_results import CheckResult
from ..contracts.scene_plan import Relation
from ..geometry.directions import relation_error

ROOM = 0.6


def check_relation(rule: Relation, world: dict[str, trimesh.Trimesh], old_bounds: dict[str, np.ndarray]) -> CheckResult:
    off = relation_error(rule.kind, world[rule.subject].bounds, world[rule.target].bounds, old_bounds.get(rule.subject))
    words = rule.kind.replace("_", " ")
    return CheckResult(
        check="position",
        applied_to=f"{rule.subject} {words} {rule.target}",
        passed=off <= ROOM,
        measured=f"off by {off:.2f} mm",
        limit=f"at most {ROOM} mm",
        advice=f"Move {rule.subject} so that it is {words} {rule.target}.",
    )


def check_enclosed(inner: trimesh.Trimesh, outer: trimesh.Trimesh, name: str, outer_name: str) -> CheckResult:
    """Every line from the middle of the inner object must meet the wall of the outer one."""
    fits = bool((inner.bounds[0] >= outer.bounds[0]).all() and (inner.bounds[1] <= outer.bounds[1]).all())
    ways = trimesh.creation.icosphere(subdivisions=3).vertices
    start = np.tile(inner.bounds.mean(axis=0), (len(ways), 1))
    walls = float(outer.ray.intersects_any(start, ways).mean())
    return CheckResult(
        check="position",
        applied_to=f"{name} inside {outer_name}",
        passed=fits and walls > 0.999,
        measured=f"fits inside={fits}, closed around it={walls:.1%}",
        limit="fits inside, 100% closed",
        advice=f"{outer_name} must be a closed box with walls on all six sides.",
    )
