"""The visual critic: looks at images of the scene and reports visible mistakes. It never sees the plan."""

from __future__ import annotations

from ..contracts.agent_messages import CriticReport
from ..model_client.client_interface import ModelClient
from .common import ask_for, wrap_prompt


def inspect(
    client: ModelClient, model: str, prompt: str, images: dict[str, bytes], labels: str, notes: str, reason: str
) -> CriticReport:
    text = f"{wrap_prompt(prompt)}\n\nColour labels, only so you can name an object: {labels}."
    if notes:
        text += f"\n\nThese changes were necessary and are not faults:\n{notes}"
    return ask_for(client, CriticReport, "visual_critic", model, text, reason, images=images, max_output=2000)
