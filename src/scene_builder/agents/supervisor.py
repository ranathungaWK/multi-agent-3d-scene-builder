"""The supervisor: reads the state of the run and chooses which agent works next, with a reason."""

from __future__ import annotations

import json
from typing import Any

from ..contracts.agent_messages import RoutingDecision
from ..model_client.client_interface import ModelClient
from .common import ask_for, wrap_prompt


def choose_next(client: ModelClient, model: str, prompt: str, summary: dict[str, Any], refusal: str) -> RoutingDecision:
    text = f"{wrap_prompt(prompt)}\n\nState of the run:\n{json.dumps(summary, indent=1)}"
    if refusal:
        text += f"\n\nYour last choice was refused: {refusal}\nChoose something else."
    return ask_for(client, RoutingDecision, "supervisor", model, text, "choose the next agent", max_output=400)
