"""Makes sure every run ends: steps, tokens and cost."""

from __future__ import annotations

from ..contracts.run_state import RunState
from ..settings import RunLimits


def limit_reached(state: RunState, limits: RunLimits) -> str:
    """A sentence if a limit is reached, otherwise an empty text."""
    if len(state.steps) >= limits.steps:
        return f"step limit reached ({limits.steps})"
    if state.tokens >= limits.tokens:
        return f"token limit reached ({state.tokens} of {limits.tokens})"
    if state.cost_usd >= limits.cost_usd:
        return f"cost limit reached (${state.cost_usd:.4f} of ${limits.cost_usd:.2f})"
    return ""
