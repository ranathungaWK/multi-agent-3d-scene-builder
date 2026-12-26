"""Extra check: everything the auditor read in the original prompt exists in the plan and the scene."""

from __future__ import annotations

import difflib
import re

from ..contracts.agent_messages import AuditList
from ..contracts.scene_plan import BASE, ScenePlan

_SMALL = {"a", "an", "the", "of", "with", "on", "in", "and", "round", "solid", "closed", "hollow", "straight"}
_SAME = {
    "couch": "sofa",
    "bunny": "rabbit",
    "plate": "base",
    "sphere": "ball",
    "stairs": "staircase",
    "stair": "staircase",
    "stairway": "staircase",
    "bookcase": "bookshelf",
    "cup": "mug",
    "crenellation": "battlement",
    "merlon": "battlement",
    "archway": "arch",
    "tread": "step",
    "container": "box",
    "kitten": "cat",
}


def words(text: str) -> list[str]:
    found = []
    for word in re.findall(r"[a-z]+", text.lower()):
        if word.endswith("ves") and len(word) > 4:
            word = word[:-3] + "f"
        elif word.endswith(("ches", "shes", "xes", "sses")):
            word = word[:-2]
        elif word.endswith("s") and not word.endswith(("ss", "us")) and word not in _SAME:
            word = word[:-1]
        if word not in _SMALL:
            found.append(_SAME.get(word, word))
    return found


def _alike(a: list[str], b: list[str]) -> bool:
    if not a or not b:
        return False
    if a[-1] == b[-1] or set(a) <= set(b) or set(b) <= set(a):
        return True
    return difflib.SequenceMatcher(None, " ".join(a), " ".join(b)).ratio() > 0.8


def numbers_in(plan: ScenePlan) -> list[float]:
    values: list[float] = list(plan.edit_numbers)
    for o in plan.objects:
        values += o.size_mm.as_list()
        for f in o.features:
            values += f.numbers()
    if plan.base:
        values += [plan.base.width, plan.base.depth, plan.base.thickness]
    for c in plan.conflicts:
        values += c.original_numbers
    return values


def coverage_problems(audit: AuditList, plan: ScenePlan, in_scene: list[str]) -> list[str]:
    """Plain sentences about what is missing. Empty means everything is covered."""
    problems = []
    texts = " ".join(f"{o.name} {o.description} {' '.join(f.kind for f in o.features)}" for o in plan.objects)
    all_words = set(words(texts.replace("_", " ")))
    for item in audit.items:
        wanted = words(item.item)
        if not wanted or wanted[-1] == BASE:
            if wanted and plan.base is None:
                problems.append("the prompt asks for a base, but the plan has none")
            continue
        same = [
            o for o in plan.objects
            if _alike(wanted, words(o.group.replace("_", " "))) or _alike(wanted, words(re.sub(r"[_\d]+", " ", o.name)))
        ]  # fmt: skip
        if same and not item.is_part_of_another_item:
            built = [o for o in same if o.name in in_scene]
            if len(same) != item.count:
                problems.append(f"the prompt asks for {item.count} x {item.item}, but the plan has {len(same)}")
            elif len(built) != item.count:
                problems.append(f"the prompt asks for {item.count} x {item.item}, but the scene has {len(built)}")
            continue
        if same:
            continue
        if not set(wanted) & all_words:
            problems.append(f"the prompt asks for {item.count} x {item.item}, but the plan never mentions it")
            continue
        for o in plan.objects:
            for f in o.features:
                if f.kind.rstrip("s") == wanted[-1].rstrip("s") and f.count != item.count:
                    problems.append(f"the prompt asks for {item.count} x {item.item}, but {o.name} has {f.count}")
    known = numbers_in(plan)
    for value in audit.sizes_mm:
        if not any(abs(value - k) < 0.01 for k in known):
            problems.append(f"the prompt states {value:g} mm, but no size in the plan uses it")
    return problems
