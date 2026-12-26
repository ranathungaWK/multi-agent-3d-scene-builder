"""Writes every model call to trace.jsonl, with its reason, tokens, cost and time."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any


def trace_writer(path: Path, clean: Callable[[Any], Any]) -> Callable[[dict[str, Any]], None]:
    """Each line is saved at once, so nothing is lost if the program is killed."""
    path.parent.mkdir(parents=True, exist_ok=True)

    def write(entry: dict[str, Any]) -> None:
        line = json.dumps(clean({"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **entry}))
        with open(path, "a", encoding="utf-8") as file:
            file.write(line + "\n")

    return write


def read_trace(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
