"""Saves the proof of a run: scene, objects, checks, a readable report and the results page."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..checks.round_trip import check_round_trip
from ..contracts.check_results import CheckResult, failed
from ..contracts.run_state import RunState
from ..contracts.scene_plan import BASE
from ..geometry.meshes import base_plate
from ..geometry.stl_files import stl_bytes, write_bytes_safely
from ..storage.object_store import ObjectStore
from .results_page import write_page
from .trace import read_trace


def _json(path: Path, data: Any) -> None:
    write_bytes_safely(path, json.dumps(data, indent=2).encode())


def save_results(folder: Path, state: RunState, store: ObjectStore) -> dict[str, Any]:
    """Writes everything that is submitted for one run. Returns a short summary."""
    checks: list[CheckResult] = []
    files: dict[str, str] = {}
    for old in (folder / "objects").glob("*.stl"):
        old.unlink()
    if state.plan:
        _json(folder / "scene_plan.json", state.plan.model_dump())
        if state.plan.base:
            b = state.plan.base
            plate = stl_bytes(base_plate(b.width, b.depth, b.thickness))
            files[BASE] = write_bytes_safely(folder / "objects" / "base.stl", plate)
        for name, build in state.builds.items():
            if build.status == "built":
                data = store.path(build.file_hash).read_bytes()
                files[name] = write_bytes_safely(folder / "objects" / f"{name}.stl", data)
    if state.best:
        write_bytes_safely(folder / "scene.stl", store.path(state.best.file_hash).read_bytes())
        final = check_round_trip(folder / "scene.stl")
        checks = [c for c in state.best.checks if c.check != "round_trip"] + [final]
        if not final.passed:
            state.still_failing.append(final.line())
    trace = read_trace(folder / "trace.jsonl")
    summary = {
        "prompt": state.prompt,
        "edit": state.edit_text,
        "edit_of": state.edit_of,
        "setup": state.setup,
        "injected_fault": state.fault,
        "all_checks_passed": bool(checks) and not failed(checks) and not state.still_failing,
        "checks_passed": sum(c.passed for c in checks),
        "checks_total": len(checks),
        "stop_reason": state.stop_reason,
        "still_failing": state.still_failing,
        "visual_remarks": [f"{f.object}: {f.problem}" for f in state.reported_faults if f.severity == "major"],
        "steps": len(state.steps),
        "revision_rounds": state.revision_rounds,
        "model_calls": len(trace),
        "tokens": state.tokens,
        "cost_usd": round(state.cost_usd, 6),
        "seconds": round(state.seconds, 1),
    }
    same = {n: files[n] == h for n, h in _old_hashes(state).items() if n in files}
    _json(
        folder / "checks.json",
        {
            **summary,
            "checks": [c.model_dump() for c in checks],
            "object_sha256": files,
            "unchanged_since_edited_run": same if state.edit_of else None,
        },
    )
    text = _markdown(state, summary, checks, files, same)
    write_bytes_safely(folder / "report.md", text.encode())
    write_page(folder, state, summary, checks, trace)
    return summary


def _old_hashes(state: RunState) -> dict[str, str]:
    return dict(state.old_files)


def _markdown(
    state: RunState, summary: dict[str, Any], checks: list[CheckResult], files: dict[str, str], same: dict[str, bool]
) -> str:
    lines = [f"# {state.prompt}", ""]
    if state.edit_text:
        lines += [f"**Edit:** {state.edit_text}", ""]
    verdict = "every check passed" if summary["all_checks_passed"] else "some things still fail"
    lines += [
        f"**Result:** {verdict} ({summary['checks_passed']} of {summary['checks_total']} checks). "
        f"Stopped because: {state.stop_reason}.",
        "",
        f"**Cost:** {summary['model_calls']} model calls, {state.tokens} tokens, ${state.cost_usd:.4f}, "
        f"{state.seconds:.0f} seconds, {state.revision_rounds} revision rounds.",
        "",
    ]
    if state.still_failing:
        lines += ["## What still fails", "", *(f"- {x}" for x in state.still_failing), ""]
    if state.plan and state.plan.conflicts:
        lines += ["## Contradictions in the prompt", ""]
        for c in state.plan.conflicts:
            lines += [f"- **Problem:** {c.problem}", f"  **Changed:** {c.change}"]
            lines += [f"  **Rejected option:** {c.rejected_option}"] if c.rejected_option else []
        lines.append("")
    if state.plan and state.plan.assumptions:
        lines += ["## Assumptions", "", *(f"- {a}" for a in state.plan.assumptions), ""]
    if state.reported_faults:
        lines += ["## Visual remarks that were not corrected", ""]
        lines += [f"- {f.object}: {f.problem} ({f.severity})" for f in state.reported_faults] + [""]
    if state.edit_of:
        lines += ["## Files compared with the edited run", ""]
        lines += [f"- {n}: {'identical (same SHA-256)' if ok else 'changed'}" for n, ok in same.items()] + [""]
    lines += ["## Checks", "", "| Result | Check | Applied to | Measured | Needs |", "|---|---|---|---|---|"]
    lines += [
        f"| {'pass' if c.passed else '**FAIL**'} | {c.check} | {c.applied_to} | {c.measured} | {c.limit} |"
        for c in checks
    ]
    lines += ["", "## Steps", "", "| Step | Agent | Target | Reason | Outcome |", "|---|---|---|---|---|"]
    for s in state.steps:
        cells = [str(s.step), s.agent, s.target or "", s.reason, s.outcome]
        lines.append("| " + " | ".join(x.replace("|", "/").replace("\n", " ")[:220] for x in cells) + " |")
    lines += ["", "## Object files", "", *(f"- objects/{n}.stl, SHA-256 {h}" for n, h in files.items()), ""]
    return "\n".join(lines)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
