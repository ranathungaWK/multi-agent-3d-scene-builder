"""Check: sizes stated in the prompt, measured from the mesh. Steps are measured one by one."""

from __future__ import annotations

import numpy as np
import trimesh

from ..contracts.check_results import CheckResult
from ..contracts.scene_plan import Feature, SceneObject

HARD_MM = 0.5
ORGANIC_SHARE = 0.05
LOOSE_SHARE = 0.35


def _result(name: str, what: str, value: float, want: float, room: float, advice: str = "") -> CheckResult:
    return CheckResult(
        check="size",
        applied_to=name,
        passed=abs(value - want) <= room + 1e-6,
        measured=f"{what} {value:.2f} mm",
        limit=f"{want:g} mm, within {room:.2f} mm",
        advice=advice or f"The {what} must be {want:g} mm, but it is {value:.2f} mm.",
    )


def check_size(mesh: trimesh.Trimesh, item: SceneObject) -> list[CheckResult]:
    results = []
    for i, axis in enumerate("xyz"):
        value, want = float(mesh.extents[i]), getattr(item.size_mm, axis)
        if axis in item.stated_axes:
            room = ORGANIC_SHARE * want if item.method == "organic" else HARD_MM
            results.append(_result(item.name, f"{axis} size", value, want, room))
    for f in item.features:
        if f.kind == "steps":
            results += check_steps(mesh, item.name, f)
    return results


def check_planned_size(mesh: trimesh.Trimesh, item: SceneObject) -> CheckResult:
    """Sizes we chose ourselves may vary, but not so much that the scene no longer fits."""
    want = np.array(item.size_mm.as_list())
    extra = 8.0 if any(f.kind == "steps" for f in item.features) else 3.0
    over = mesh.extents - want
    passed = bool((np.abs(over) <= np.maximum(LOOSE_SHARE * want, extra)).all())
    if item.method == "organic":
        passed = bool((over <= np.maximum(LOOSE_SHARE * want, extra)).all())
    text = " x ".join(f"{v:.1f}" for v in mesh.extents)
    return CheckResult(
        check="planned_size",
        applied_to=item.name,
        passed=passed,
        measured=f"{text} mm",
        limit=" x ".join(f"{v:g}" for v in want) + " mm, within 35%",
        advice="Keep the outer size close to the planned size.",
    )


def step_levels(mesh: trimesh.Trimesh) -> list[tuple[float, float, float]]:
    """Finds level treads. Returns (height, depth, width) for each, lowest first."""
    low, high = mesh.bounds
    middle = (low + high)[:2] / 2
    best: list[tuple[float, float, float]] = []
    for across in (0.0, 0.25, -0.25):
        for along, side in ((1, 0), (0, 1)):
            fixed = middle[side] + across * (high[side] - low[side])
            t = np.arange(low[along] + 0.05, high[along], 0.1)
            xy = np.zeros((len(t), 2))
            xy[:, along], xy[:, side] = t, fixed
            z = _top(mesh, xy, high[2] + 1)
            levels = []
            for h in np.unique(np.round(z[np.isfinite(z)], 1)):
                on = np.abs(z - h) < 0.06
                depth = on.sum() * 0.1
                if depth < 1.0:
                    continue
                s = np.arange(low[side] + 0.05, high[side], 0.1)
                line = np.zeros((len(s), 2))
                line[:, side], line[:, along] = s, np.median(t[on])
                row = np.abs(_top(mesh, line, high[2] + 1) - h) < 0.06
                width = (s[row].max() - s[row].min() + 0.1) if row.any() else 0.0
                levels.append((float(np.median(z[on])), float(depth), float(width)))
            if len(levels) > len(best):
                best = levels
    return best


def _top(mesh: trimesh.Trimesh, xy: np.ndarray, start: float) -> np.ndarray:
    origins = np.column_stack([xy, np.full(len(xy), start)])
    points, rays, _ = mesh.ray.intersects_location(origins, np.tile([0, 0, -1.0], (len(xy), 1)), multiple_hits=False)
    z = np.full(len(xy), np.nan)
    z[rays] = points[:, 2]
    return z


def check_steps(mesh: trimesh.Trimesh, name: str, f: Feature) -> list[CheckResult]:
    levels = step_levels(mesh)
    results = [
        CheckResult(
            check="count",
            applied_to=name,
            passed=len(levels) == f.count,
            measured=f"{len(levels)} steps",
            limit=f"{f.count} steps",
            advice="Every tread must be a flat level that is visible from above.",
        )
    ]
    if not levels:
        return results
    heights = np.array([0.0, *(v[0] for v in levels)])
    for what, values, want in (
        ("step height", np.diff(heights), f.height),
        ("step depth", np.array([v[1] for v in levels]), f.depth),
        ("step width", np.array([v[2] for v in levels]), f.width),
    ):
        if want is not None:
            worst = float(values[np.argmax(np.abs(values - want))])
            results.append(_result(name, what, worst, want, HARD_MM, _step_advice(what, want, values, heights)))
    return results


def _step_advice(what: str, want: float, values: np.ndarray, heights: np.ndarray) -> str:
    """Says why the steps are wrong, not only that they are."""
    if what == "step height" and np.abs(values[1:] - want).max(initial=0) <= HARD_MM and values[0] > want:
        return (
            f"The steps are {want:g} mm apart, but the first one is {values[0]:.1f} mm above the lowest point of the "
            f"object. Some part, probably the handrail, reaches {values[0] - want:.1f} mm below the floor. Cut it off."
        )
    if what == "step width" and values.min() < want - HARD_MM:
        return (
            f"Something stands on the treads and leaves only {values.min():.1f} mm of {want:g} mm free. The handrail "
            "must stand completely beside the steps, not on them."
        )
    tops = ", ".join(f"{h:.1f}" for h in heights[1:])
    return f"Every {what} must be {want:g} mm. Measured heights of the treads: {tops}."
