"""Runs the prompts in a YAML file, several at a time, and saves each one in the runs folder."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml


def run_one(item: dict, runs: Path, again: bool) -> str:
    folder = runs / item["name"]
    if folder.exists():
        if not again:
            return f"{item['name']}: skipped, it exists already"
        shutil.rmtree(folder)
    command = [sys.executable, "-m", "scene_builder.main", "--runs-dir", str(runs), "run", item["text"]]
    command += ["--name", item["name"]] + (["--edit", item["edit"]] if "edit" in item else [])
    done = subprocess.run(command, capture_output=True, text=True)
    tail = [x for x in (done.stdout + done.stderr).splitlines() if x.strip()]
    keep = [x for x in tail if x.startswith(("Every", "Not every", "  still", "Cost", "Error"))]
    return f"{item['name']}: " + "\n    ".join(keep or tail[-3:])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", type=Path, default=Path("examples/test_prompts.yaml"))
    parser.add_argument("--runs-dir", type=Path, default=Path("runs"))
    parser.add_argument("--only", type=int, nargs="*", help="numbers of the prompts to run")
    parser.add_argument("--again", action="store_true", help="replace existing results")
    parser.add_argument("--workers", type=int, default=4)
    a = parser.parse_args()
    items = [i for i in yaml.safe_load(a.prompts.read_text(encoding="utf-8")) if not a.only or i["id"] in a.only]
    for group in ([i for i in items if "edit" not in i], [i for i in items if "edit" in i]):  # Edits come last.
        with ThreadPoolExecutor(a.workers) as pool:
            for line in pool.map(lambda i: run_one(i, a.runs_dir, a.again), group):
                print(line, flush=True)


if __name__ == "__main__":
    main()
