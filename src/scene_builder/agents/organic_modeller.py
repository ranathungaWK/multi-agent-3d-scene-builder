"""The organic modeller: describes an animal or natural shape as blended ellipsoids and capsules."""

from __future__ import annotations

from ..contracts.agent_messages import OrganicShape
from ..contracts.scene_plan import SceneObject
from ..model_client.client_interface import ModelClient
from .cad_modeller import describe
from .common import ask_for


def describe_shape(
    client: ModelClient, model: str, item: SceneObject, last: str, problem: str, reason: str, thinking: bool
) -> OrganicShape:
    text = describe(item)
    if last:
        text += f"\n\nPrevious shape:\n{last}"
    if problem:
        text += f"\n\nProblem with the previous version:\n{problem}\nFix exactly this and keep everything else."
    return ask_for(client, OrganicShape, "organic_modeller", model, text, reason, thinking=thinking, max_output=4500)
