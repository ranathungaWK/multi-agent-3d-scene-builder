"""One fixed meaning for left, right, front, behind and beside.

The scene is seen from the front: right is +X, behind is +Y, up is +Z.
"""

from __future__ import annotations

import numpy as np

GUIDE = (
    "Directions: +X is right, -X is left, -Y is the front (towards the viewer), +Y is the back, +Z is up. "
    "Units are millimetres. Objects face the front (-Y). A staircase climbs towards +Y, so its left side is -X."
)
MIN_GAP = 2.0
BESIDE_MAX_GAP = 25.0


def gap_xy(a: np.ndarray, b: np.ndarray) -> float:
    """Horizontal distance between two bounding boxes given as [[min], [max]]. Zero if they overlap."""
    dx = max(b[0][0] - a[1][0], a[0][0] - b[1][0], 0.0)
    dy = max(b[0][1] - a[1][1], a[0][1] - b[1][1], 0.0)
    return float(np.hypot(dx, dy))


def relation_error(kind: str, subject: np.ndarray, target: np.ndarray, old_subject: np.ndarray | None = None) -> float:
    """How far (mm) a relation is from being true. Zero means it holds."""
    s, t = subject.mean(axis=0), target.mean(axis=0)
    if kind == "left_of":
        return max(0.0, float(subject[1][0] - target[0][0]))
    if kind == "right_of":
        return max(0.0, float(target[1][0] - subject[0][0]))
    if kind == "in_front_of":
        return max(0.0, float(subject[1][1] - target[0][1]))
    if kind == "behind":
        return max(0.0, float(target[1][1] - subject[0][1]))
    if kind == "beside":
        sideways = max(target[0][0] - subject[1][0], subject[0][0] - target[1][0])
        too_close = max(0.0, 0.0 - sideways)
        too_far = max(0.0, sideways - BESIDE_MAX_GAP)
        half = max((target[1][1] - target[0][1]) / 2, (subject[1][1] - subject[0][1]) / 2)
        off_line = max(0.0, abs(s[1] - t[1]) - half)
        return float(too_close + too_far + off_line)
    if kind == "opposite_side_of":
        if old_subject is None:
            return 0.0
        old = old_subject.mean(axis=0) - t
        axis = side_axis(old_subject, target)
        now = (s - t)[axis] * -np.sign(old[axis] or 1.0)
        clear = (target[1][axis] - target[0][axis]) / 2
        return float(max(0.0, min(clear, abs(old[axis])) - now))
    if kind == "not_touching":
        return max(0.0, 1.0 - gap_xy(subject, target))
    raise ValueError(f"unknown relation {kind}")


def side_axis(subject: np.ndarray, target: np.ndarray) -> int:
    """Which way "the other side" goes: 0 is left to right, 1 is front to back.

    People mean left and right, unless the thing stands straight in front of the target or behind it.
    """
    middle = subject.mean(axis=0)[0]
    return 1 if target[0][0] <= middle <= target[1][0] else 0
