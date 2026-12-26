"""The prompt auditor: rereads only the original prompt and lists what must exist. Code compares the list."""

from __future__ import annotations

from ..contracts.agent_messages import AuditList
from ..model_client.client_interface import ModelClient
from .common import ask_for, wrap_prompt


def list_requirements(client: ModelClient, model: str, prompt: str, edit: str | None, reason: str) -> AuditList:
    text = wrap_prompt(prompt)
    if edit:
        text += f"\n\nLater the user asked for this change. List the scene after the change:\n{wrap_prompt(edit)}"
    return ask_for(client, AuditList, "prompt_auditor", model, text, reason, max_output=1500)
