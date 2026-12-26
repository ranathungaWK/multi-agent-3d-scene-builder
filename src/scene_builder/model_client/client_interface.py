"""What a model client looks like. The real one and the offline one are interchangeable."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ModelRequest:
    agent: str
    model: str
    system: str
    text: str
    reason: str = ""
    images: dict[str, bytes] = field(default_factory=dict)
    schema: dict[str, Any] | None = None
    max_output: int = 4000
    thinking: bool = False
    temperature: float = 0.3
    history: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ModelReply:
    text: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0


class ModelError(RuntimeError):
    """The model could not be reached after all retries. The run can be resumed later."""


class FatalModelError(ModelError):
    """Retrying cannot help: wrong key, no credit or a forbidden request."""


class ModelClient(Protocol):
    def ask(self, request: ModelRequest) -> ModelReply: ...
