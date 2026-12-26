"""Stops a run before it can spend more than its limit."""

from __future__ import annotations

from typing import Protocol

from .allowed_models import require_allowed

IMAGE_TOKENS = 700


class LimitReached(RuntimeError):
    """A step, token or cost limit was reached. The run must finish with its best scene."""


def worst_case_usd(model: str, text_chars: int, images: int, max_output: int) -> float:
    """Highest possible cost of one call. Three characters per token is a cautious guess."""
    info = require_allowed(model)
    tokens_in = text_chars / 3 + images * IMAGE_TOKENS
    return (tokens_in * info.max_input_usd + max_output * info.max_output_usd) / 1e6


class CallLog(Protocol):
    """Saves each call before it is sent, so a crash cannot hide its cost."""

    def call_started(self, worst_usd: float) -> int: ...

    def call_finished(self, call: int, usd: float, tokens: int) -> None: ...


class Spending:
    """Counts tokens and money. Money for a running call is reserved before it is sent."""

    def __init__(
        self, max_usd: float, max_tokens: int, spent_usd: float = 0.0, tokens: int = 0, log: CallLog | None = None
    ) -> None:
        self.max_usd, self.max_tokens = max_usd, max_tokens
        self.spent_usd, self.tokens = spent_usd, tokens
        self.log, self.call = log, 0

    def reserve(self, amount: float) -> None:
        if self.tokens >= self.max_tokens:
            raise LimitReached(f"token limit reached ({self.tokens} of {self.max_tokens})")
        if self.spent_usd + amount > self.max_usd:
            raise LimitReached(
                f"cost limit reached (spent ${self.spent_usd:.4f}, next call could cost ${amount:.4f}, "
                f"limit ${self.max_usd:.2f})"
            )
        if self.log:
            self.call = self.log.call_started(amount)

    def settle(self, cost: float, tokens: int) -> None:
        """Records the real cost. Calling it again for the same call changes nothing but the totals."""
        self.spent_usd += cost
        self.tokens += tokens
        if self.log and self.call:
            self.log.call_finished(self.call, cost, tokens)
            self.call = 0
