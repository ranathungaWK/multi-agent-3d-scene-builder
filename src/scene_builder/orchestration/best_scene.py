"""Remembers the best scene so far, so a stopped run still returns something useful."""

from __future__ import annotations

from ..contracts.check_results import share_passed
from ..contracts.run_state import RunState, SceneResult


def quality(result: SceneResult) -> tuple[int, float]:
    """More objects first, then a higher share of passed checks."""
    return len(result.placements), share_passed(result.checks)


def keep_best(state: RunState, result: SceneResult) -> None:
    if state.best is None or quality(result) >= quality(state.best):
        state.best = result
