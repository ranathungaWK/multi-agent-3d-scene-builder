"""Breaks a run on purpose, to prove that faults are caught and fixed. Used by --inject-fault."""

from __future__ import annotations

from collections import Counter

import numpy as np
import trimesh

from ..contracts.run_state import RunState
from ..contracts.scene_plan import BASE, Placement, ScenePlan

FAULTS = ("float", "tear", "missing", "api")


def tear(state: RunState, mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Deletes 20 triangles from the first object that is built."""
    if state.fault != "tear" or state.fault_done:
        return mesh
    state.fault_done = True
    torn = mesh.copy()
    torn.update_faces(np.arange(len(torn.faces)) >= 20)
    return torn


def lift(state: RunState, plan: ScenePlan, placements: list[Placement]) -> str:
    """Lifts an object that stands on another object (the mug) by 5 mm."""
    if state.fault != "float" or state.fault_done or not placements:
        return ""
    state.fault_done = True
    standing = [p for p in placements if plan.parent(p.object) not in (None, BASE)] or placements
    standing[0].z += 5.0
    return f"injected fault: {standing[0].object} lifted by 5 mm"


def remove_one(state: RunState) -> str:
    """Removes one object of the largest group from the plan, the builds and the layout."""
    if state.fault != "missing" or state.fault_done or state.plan is None or len(state.plan.objects) < 2:
        return ""
    state.fault_done = True
    group = Counter(o.group for o in state.plan.objects).most_common(1)[0][0]
    victim = [o.name for o in state.plan.objects if o.group == group][-1]
    data = state.plan.model_dump()
    data["objects"] = [o for o in data["objects"] if o["name"] != victim]
    data["relations"] = [r for r in data["relations"] if victim not in (r["subject"], r["target"])]
    data["assumptions"] = [a for a in data["assumptions"] if victim not in a]
    state.plan = ScenePlan.model_validate(data)
    state.builds.pop(victim, None)
    state.hints = [h for h in state.hints if h.object != victim]
    return f"injected fault: {victim} removed from the plan and the scene"
