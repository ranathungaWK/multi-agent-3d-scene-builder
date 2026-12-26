"""Compares three setups: the full system, the same without vision, and one model with all tools.

Prompts 1 to 6 are run three times in each setup (54 runs). Finished runs are kept, so it can be stopped and started
again. Every setup has the same tools, checks and limits, and every result is scored in the same way:
the program's own checks, plus a hand-written list of what each prompt asks for (examples/expected_items.yaml).
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import statistics as st
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from scene_builder.agents.common import BadReply
from scene_builder.agents.visual_critic import inspect
from scene_builder.checks.prompt_coverage import coverage_problems
from scene_builder.contracts.agent_messages import AuditList
from scene_builder.contracts.scene_plan import ScenePlan
from scene_builder.geometry.renderer import legend
from scene_builder.model_client.client_interface import ModelError
from scene_builder.model_client.openrouter import OpenRouterClient
from scene_builder.model_client.spending import Spending
from scene_builder.settings import Models, load_env_file

SETUPS = {"full": "Full system", "no_vision": "No vision model", "single": "One model, no supervisor"}
NOTE = "Measured by code: nothing floats, and objects that must not touch have a clear gap."
OUT = Path("comparison")
WORK = OUT / "work"
KEPT = OUT / "runs"


def name_of(prompt: int, setup: str, repeat: int) -> str:
    return f"prompt{prompt}_{setup}_{repeat}"


def run_one(prompt: int, text: str, setup: str, repeat: int) -> str:
    name = name_of(prompt, setup, repeat)
    if (KEPT / name / "score.json").exists():
        return f"{name}: kept"
    command = [sys.executable, "-m", "scene_builder.main", "--runs-dir", str(WORK)]
    resume = (WORK / name / "journal.sqlite").exists() and not (WORK / name / "checks.json").exists()
    if not (WORK / name / "checks.json").exists():
        more = ["resume", name] if resume else ["run", text, "--name", name, "--setup", setup]
        subprocess.run([*command, *more], capture_output=True, text=True)
    if not (WORK / name / "checks.json").exists():
        return f"{name}: did not finish, start this script again"
    score = score_run(WORK / name, prompt, text)
    (KEPT / name).mkdir(parents=True, exist_ok=True)
    for file in ("checks.json", "trace.jsonl", "scene_plan.json"):
        if (WORK / name / file).exists():
            shutil.copy(WORK / name / file, KEPT / name / file)
    row = {"prompt": prompt, "setup": setup, "repeat": repeat, **score}
    (KEPT / name / "score.json").write_text(json.dumps(row, indent=2))
    return f"{name}: {score['passed']} of {score['total']}, ${score['cost_usd']:.4f}, {score['seconds']:.0f} s"


def score_run(folder: Path, prompt: int, text: str) -> dict:
    """The run's own checks plus one point for each thing the prompt asks for."""
    result = json.loads((folder / "checks.json").read_text())
    want = yaml.safe_load(Path("examples/expected_items.yaml").read_text())[prompt]
    items = [{"item": k, "count": v} for k, v in want["items"].items()]
    items += [{"item": p, "count": 1, "is_part_of_another_item": True} for p in want["parts"]]
    items += [{"item": "base", "count": 1}] if want["base"] else []
    points = len(items) + len(want["sizes_mm"])
    passed, total = result["checks_passed"], result["checks_total"]
    problems = ["no scene"]
    if total and (folder / "scene_plan.json").exists():
        plan = ScenePlan.model_validate_json((folder / "scene_plan.json").read_text())
        built = [n for n in plan.names() if (folder / "objects" / f"{n}.stl").exists()]
        parts = [i for i in items if i.get("is_part_of_another_item") and i["item"] in ("step", "shelf")]
        kept = [i for i in items if i not in parts]  # Counted by the checks themselves.
        audit = AuditList.model_validate({"items": kept, "sizes_mm": want["sizes_mm"]})
        problems = coverage_problems(audit, plan, built, text)
        passed += max(0, points - len(problems))
    total = total + points if total else points
    return {
        "passed": passed, "total": total, "share": round(passed / total, 4),
        "correct": passed == total and not problems and result["checks_passed"] == result["checks_total"],
        "problems": problems, "visual_faults": judge(folder, text),
        "revision_rounds": result["revision_rounds"], "cost_usd": result["cost_usd"], "seconds": result["seconds"],
        "model_calls": result["model_calls"], "stop_reason": result["stop_reason"],
    }  # fmt: skip


def judge(folder: Path, text: str) -> int | None:
    """The same visual inspection for every setup, after the run. Its cost is not added to the run."""
    pictures = sorted((folder / "images").glob("scene_*.png"))
    if not pictures:
        return None
    last = [p for p in pictures if p.name[:9] == pictures[-1].name[:9]]
    plan = ScenePlan.model_validate_json((folder / "scene_plan.json").read_text())
    client = OpenRouterClient(Spending(0.02, 100_000), lambda _: None)
    images = {p.stem[9:]: p.read_bytes() for p in last}
    labels = legend((["base"] if plan.base else []) + plan.names())
    try:
        report = inspect(client, Models().making, text, images, labels, NOTE, "score the finished scene")
    except (ModelError, BadReply):
        return None
    return sum(f.severity == "major" for f in report.faults)


def table() -> str:
    rows = [json.loads(p.read_text()) for p in sorted(KEPT.glob("*/score.json"))]
    with open(OUT / "raw_results.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "| Setup | Runs | Checks passed | Fully correct runs | Runs with a visible major fault | Revision rounds "
        "| Cost per run | Time per run |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, title in SETUPS.items():
        r = [x for x in rows if x["setup"] == key]
        if r:
            seen = [x for x in r if x["visual_faults"] is not None]
            lines.append(
                f"| {title} | {len(r)} | {sum(x['passed'] for x in r) / sum(x['total'] for x in r):.1%} "
                f"| {sum(x['correct'] for x in r)} of {len(r)} "
                f"| {sum(x['visual_faults'] > 0 for x in seen)} of {len(seen)} "
                f"| {st.mean(x['revision_rounds'] for x in r):.1f} "
                f"| ${st.mean(x['cost_usd'] for x in r):.4f} | {st.mean(x['seconds'] for x in r):.0f} s |"
            )
    lines += ["", "Fully correct runs per prompt (of three):", "", "| Prompt | " + " | ".join(SETUPS.values()) + " |"]
    lines.append("|---|" + "---|" * len(SETUPS))
    for p in sorted({x["prompt"] for x in rows}):
        cells = [
            f"{sum(x['correct'] for x in rows if x['prompt'] == p and x['setup'] == k)}, "
            f"${st.mean([x['cost_usd'] for x in rows if x['prompt'] == p and x['setup'] == k] or [0]):.4f}"
            for k in SETUPS
        ]
        lines.append(f"| {p} | " + " | ".join(cells) + " |")
    text = "\n".join(lines) + "\n"
    (OUT / "results_table.md").write_text(text)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--only-table", action="store_true", help="use saved results, no model calls")
    a = parser.parse_args()
    if not a.only_table:
        load_env_file()
        prompts = [p for p in yaml.safe_load(Path("examples/test_prompts.yaml").read_text("utf-8")) if p["id"] <= 6]
        jobs = [(p["id"], p["text"], s, r) for r in range(1, a.repeats + 1) for p in prompts for s in SETUPS]
        with ThreadPoolExecutor(a.workers) as pool:
            for line in pool.map(lambda j: run_one(*j), jobs):
                print(line, flush=True)
    print(table())


if __name__ == "__main__":
    main()
