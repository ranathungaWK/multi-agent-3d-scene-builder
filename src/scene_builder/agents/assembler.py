"""The assembler: says roughly where each object goes. Code then finds the exact position."""

from __future__ import annotations

import json
from typing import Any

from ..contracts.agent_messages import Layout
from ..model_client.client_interface import ModelClient
from .common import ask_for, wrap_prompt


def propose_layout(
    client: ModelClient, model: str, prompt: str, facts: dict[str, Any], problem: str, reason: str
) -> Layout:
    text = f"{wrap_prompt(prompt)}\n\nObjects and measured sizes:\n{json.dumps(facts, indent=1)}"
    if problem:
        text += f"\n\nProblem with the previous layout:\n{problem}"
    return ask_for(client, Layout, "assembler", model, text, reason, max_output=2500)
