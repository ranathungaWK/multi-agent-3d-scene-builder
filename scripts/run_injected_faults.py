"""Runs the four faults of the assignment and saves the proof that each was caught and fixed."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

FAULTS = {"float": 2, "tear": 1, "missing": 5, "api": 1}  # Fault and the number of the prompt it is used on.


def run_one(fault: str, text: str, runs: Path, again: bool) -> str:
    name = f"fault_{fault}"
    if (runs / name).exists():
        if not again:
            return f"{name}: skipped, it exists already"
        shutil.rmtree(runs / name)
    command = [sys.executable, "-m", "scene_builder.main", "--runs-dir", str(runs), "run", text]
    done = subprocess.run([*command, "--name", name, "--inject-fault", fault], capture_output=True, text=True)
    lines = [x for x in (done.stdout + done.stderr).splitlines() if x.strip()]
    keep = [x for x in lines if x.startswith(("Every", "Not every", "  still", "Cost", "Error"))]
    return f"{name}: " + "\n    ".join(keep or lines[-3:])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-dir", type=Path, default=Path("runs"))
    parser.add_argument("--only", choices=list(FAULTS), nargs="*")
    parser.add_argument("--again", action="store_true", help="replace existing results")
    a = parser.parse_args()
    prompts = {i["id"]: i["text"] for i in yaml.safe_load(Path("examples/test_prompts.yaml").read_text("utf-8"))}
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(lambda f: run_one(f, prompts[FAULTS[f]], a.runs_dir, a.again), a.only or list(FAULTS)):
            print(line, flush=True)


if __name__ == "__main__":
    main()
