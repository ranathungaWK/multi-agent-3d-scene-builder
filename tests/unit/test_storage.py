"""Saving, resuming, object reuse and safe file names (S8)."""

import pytest

import shapes as s
from scene_builder.contracts.run_state import RunState, StepRecord
from scene_builder.model_client.spending import LimitReached, Spending
from scene_builder.storage.object_store import ObjectStore
from scene_builder.storage.run_journal import RunJournal
from scene_builder.storage.safe_paths import UnsafeName, inside, name_from_prompt, safe_name


def test_journal_returns_the_latest_state(tmp_path):
    journal = RunJournal(tmp_path / "j.sqlite")
    state = RunState(prompt="a cube")
    journal.save(state)
    state.steps.append(StepRecord(step=1, agent="planner", target=None, reason="start"))
    journal.save(state)
    journal.close()
    assert len(RunJournal(tmp_path / "j.sqlite").load().steps) == 1


def test_a_call_cut_off_by_a_crash_counts_at_full_price(tmp_path):
    journal = RunJournal(tmp_path / "j.sqlite")
    spending = Spending(0.05, 10_000, log=journal)
    spending.reserve(0.02)
    spending.settle(0.001, 50)
    spending.reserve(0.04)  # The program is killed here.
    journal.close()
    usd, tokens = RunJournal(tmp_path / "j.sqlite").spent()
    assert usd == pytest.approx(0.041) and tokens == 50
    with pytest.raises(LimitReached):
        Spending(0.05, 10_000, usd, tokens).reserve(0.02)


def test_store_reuses_good_objects_and_forgets_bad_ones(tmp_path):
    store = ObjectStore(tmp_path)
    digest = store.put(s.cube_with_hole())
    store.remember("key", digest, "code")
    assert ObjectStore(tmp_path).find("key") == (digest, "code")
    assert store.put(s.cube_with_hole()) == digest
    assert store.get(digest).is_watertight
    store.forget("key")
    assert ObjectStore(tmp_path).find("key") is None


def test_changed_files_are_noticed(tmp_path):
    store = ObjectStore(tmp_path)
    digest = store.put(s.ball(5))
    store.path(digest).write_bytes(b"x" * 200)
    with pytest.raises(ValueError, match="changed on disk"):
        store.get(digest)


@pytest.mark.parametrize("name", ["../x", "/etc/passwd", "a/b", "", ".env", "A", "a" * 200, "a\0b"])
def test_unsafe_names_are_refused(name):
    with pytest.raises(UnsafeName):
        safe_name(name)


def test_paths_cannot_leave_the_folder(tmp_path):
    assert inside(tmp_path, "a", "b.stl")
    for parts in (("..", "x"), ("/etc/passwd",), ("a", "../../x")):
        with pytest.raises(UnsafeName):
            inside(tmp_path, *parts)
    (tmp_path / "link").symlink_to("/etc")
    with pytest.raises(UnsafeName):
        inside(tmp_path, "link", "passwd")


def test_prompt_names():
    assert name_from_prompt("../../A 20 mm cube!") == "a_20_mm_cube"
    assert name_from_prompt("???") == "scene"
