"""A run killed at any moment continues without repeating finished work."""

import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from scene_builder.storage.run_journal import RunJournal

TESTS = Path(__file__).parents[1]
SCRIPT = """
import os, signal, sys
sys.path[:0] = [{tests!r}, {tests!r} + "/full_runs"]
from pathlib import Path
from fakes import FakeSandbox
from test_full_runs import CUBE_PROMPT, cube_team
from scene_builder.main import execute, start_state
from scene_builder.settings import Settings
from scene_builder.storage.run_journal import RunJournal
folder, kill_at = Path(sys.argv[1]), int(sys.argv[2])
settings = Settings(runs_dir=folder.parent)
team = cube_team()
calls = 0
ask = team.ask
def counted(request):
    global calls
    calls += 1
    if calls == kill_at:
        os.kill(os.getpid(), signal.SIGKILL)
    return ask(request)
team.ask = counted
state = RunJournal(folder / "journal.sqlite").load() if folder.exists() else None
state = state or start_state(settings, CUBE_PROMPT, "full", None, None)
summary = execute(folder, state, settings, FakeSandbox(), team, say=lambda _: None)
print(summary["all_checks_passed"], team.count("planner"), team.count("cad_modeller"), summary["steps"])
"""


def start(folder, kill_at):
    code = SCRIPT.format(tests=str(TESTS))
    env = {**os.environ, "PYTHONPATH": str(TESTS)}
    return subprocess.run(
        [sys.executable, "-c", code, str(folder), str(kill_at)], capture_output=True, text=True, env=env
    )


@pytest.mark.parametrize("kill_at", [1, 2, 4, 6, 8, 10])
def test_killed_run_continues(tmp_path, kill_at):
    folder = tmp_path / "run"
    first = start(folder, kill_at)
    assert first.returncode == -signal.SIGKILL, first.stderr[-800:]
    done = len(RunJournal(folder / "journal.sqlite").load().steps)
    second = start(folder, 0)
    assert second.returncode == 0, second.stderr[-800:]
    passed, planner, modeller, steps = second.stdout.split()
    assert passed == "True" and int(steps) == 6
    assert int(planner) == (done < 1) and int(modeller) == (done < 2), "finished work must not be repeated"
