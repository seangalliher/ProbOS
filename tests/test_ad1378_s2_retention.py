"""AD-1378 S2 (#1935), L5b: the retention guards (contract section 12: G1 to G6; D8, D16, D21; A56).

What can remove a lesson's recordings or its record is named in section 12's table, and each row that S2 guards has a test here. G1
runs the real reset command (over a mocked config, as ``test_reset_integration.py`` does) and G5 the real browser recording reaper,
over files the real recording store wrote; G2, G4 and G6 run the composed vessel of ``test_ad1378_s2_e2e.py`` (the real routes,
tools, lesson service and stores, with the stand-in workers). G3 waits for BF-1018.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import time
from pathlib import Path
from typing import Any

import pytest

from probos.attachments.store import _resolve_attachments_dir
from probos.audio.recordings import FilesystemRecordingStore
from probos.config import LessonsConfig, SystemConfig
from probos.skills.violin.lesson_state import NEXT_SENTENCES
from probos.tools.browser.recording_reaper import RecordingReaper
from tests.test_ad1378_s0_synth_tool import HANG_GUARD_S, workers  # noqa: F401  (``workers`` is a fixture)
from tests.test_ad1378_s1_e2e import _spawns  # noqa: F401  (an autouse fixture)
from tests.test_ad1378_s2_e2e import (  # noqa: F401  (``lesson_vessel`` and ``_every_worker_exits`` are fixtures)
    CAPTAIN,
    LABEL,
    TIMING,
    LessonLLM,
    _action,
    _changes,
    _every_worker_exits,
    _get,
    _lesson,
    _local_date,
    _past_the_second_of,
    _practise,
    _progress,
    _root,
    _start,
    lesson_vessel,
    round_steps,
)
from tests.test_ad1378_s2_recordings import _io_threads, _record
from tests.test_reset_integration import _create_sqlite_db, _run_reset

LESSON = "lesson-20261129T180000Z-0123abcd"
NEW_TIMELINE = "9a8b7c6d-0000-4000-8000-0000000000b2"
DEFAULT_ROOT = "lesson-recordings"
CONFIGURED_ROOT = "lesson-alt"  # a ``lessons.recordings_dir`` the config accepts (A56)


def _tree(root: Path) -> dict[str, tuple[int, int, str]]:
    """Every file under ``root``: its size, its ``mtime_ns`` and its sha256, by relative path."""
    found: dict[str, tuple[int, int, str]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            found[path.relative_to(root).as_posix()] = (path.stat().st_size, path.stat().st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest())
    return found


def _refs(node: Any) -> list[dict[str, Any]]:
    """Each recording ref in a lesson record, in the order the record holds them."""
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if isinstance(node.get("recording_id"), str) and "status" in node:
            return [node]
        for value in node.values():
            found += _refs(value)
    elif isinstance(node, list):
        for item in node:
            found += _refs(item)
    return found


async def _keep(root: Path) -> None:
    """A committed recording (its WAV and sidecar) and a ``lesson.json``, both of lesson ``LESSON``, under ``root``, written by the real
    store."""
    store = FilesystemRecordingStore(root)
    try:
        await _record(store, LESSON)
        await store.write_lesson(LESSON, {"format": "probos.music.lesson", "v": 1, "lesson_id": LESSON})
    finally:
        store.close()
        for thread in _io_threads():
            thread.join(timeout=HANG_GUARD_S)


# --------------------------------------------------------------------------- #
# G1: no reset tier touches a lesson's recordings
# --------------------------------------------------------------------------- #
async def test_no_reset_tier_touches_lesson_recordings(tmp_path: Path) -> None:
    assert LessonsConfig(recordings_dir=CONFIGURED_ROOT).recordings_dir == CONFIGURED_ROOT  # premise: the second root is a legal setting
    for tier, flags, cleared in (("tier-1", {"soft": True}, "events.db"), ("tier-2", {}, "trust.db"), ("tier-3", {"full": True}, "ward_room.db")):
        data = tmp_path / tier / "data"
        data.mkdir(parents=True)
        _create_sqlite_db(data / cleared)
        roots = [data / DEFAULT_ROOT, data / CONFIGURED_ROOT]
        for root in roots:
            await _keep(root)
        before = [_tree(root) for root in roots]
        assert all(len(tree) == 3 for tree in before)  # premise: each root holds a WAV, its sidecar and lesson.json

        _run_reset(data, tmp_path / tier, **flags)

        assert not (data / cleared).exists(), tier  # premise: the reset ran, and cleared what its tier names
        assert [_tree(root) for root in roots] == before, tier


# --------------------------------------------------------------------------- #
# G2: records and recordings survive a restart
# --------------------------------------------------------------------------- #
@TIMING
async def test_lesson_records_and_recordings_survive_a_restart(lesson_vessel: Any) -> None:
    vessel = await lesson_vessel()
    done = await _practise(vessel, 2)  # a lesson that is over: its figures are in the progress
    await _past_the_second_of(done)
    open_id = (await _start(vessel))["lesson_id"]
    await vessel.chat(LessonLLM(("listen", {}), "I measured the phrase."), CAPTAIN[0])  # the phrase is listened to: a recording is kept
    refs_before = {lesson_id: _refs(_lesson(vessel, lesson_id)) for lesson_id in (done, open_id)}
    assert [len(refs_before[done]), len(refs_before[open_id])] == [2, 1]  # premise: the refs there are to keep
    files_before = {lesson_id: _tree(_root(vessel) / lesson_id) for lesson_id in (done, open_id)}
    listed_before = await _get(vessel, "/api/lessons", agent_id=vessel.agent_id)
    progress_before = await _progress(vessel)
    assert [row["status"] for row in listed_before["lessons"]] == ["open", "closed"] and len(progress_before["rows"]) == 2  # premise

    await vessel.restart()  # the stop, then a second runtime over the same data directory, wired with the shipped functions

    listed = await _get(vessel, "/api/lessons", agent_id=vessel.agent_id)
    before_rows = {row["lesson_id"]: row for row in listed_before["lessons"]}
    rows = {row["lesson_id"]: row for row in listed["lessons"]}
    assert [row["lesson_id"] for row in listed["lessons"]] == [row["lesson_id"] for row in listed_before["lessons"]]
    assert rows[done] == before_rows[done]
    assert rows[open_id] == {**before_rows[open_id], "status": "closed"}  # the one change: the open lesson is closed (and ended_at stays null)
    assert listed["unreadable"] == listed_before["unreadable"] == []
    assert await _progress(vessel) == progress_before
    assert {lesson_id: _refs(_lesson(vessel, lesson_id)) for lesson_id in (done, open_id)} == refs_before
    assert _tree(_root(vessel) / done) == files_before[done]  # nothing of the closed lesson was written
    now = _tree(_root(vessel) / open_id)
    assert {name: seen for name, seen in now.items() if name != "lesson.json"} == {name: seen for name, seen in files_before[open_id].items() if name != "lesson.json"}

    record = _lesson(vessel, open_id)  # A60: closed as a restart, and no time is made up
    assert (record["status"], record["state"], record["ended_by"], record["ended_at"]) == ("closed", "closed", "restart", None)
    [round_one] = record["rounds"]
    assert (round_one["closed_by"], round_one["completed"], round_one["ended_at"]) == ("lesson_end", False, None)
    assert [(change["lesson_id"], change["status"], change["ended_by"]) for change in _changes(vessel)] == [(open_id, "closed", "restart")]


# --------------------------------------------------------------------------- #
# G3: episodes keep their activation across a stasis (BF-1018)
# --------------------------------------------------------------------------- #
@pytest.mark.skip(reason="waiting on BF-1018 (#1927): decay counts stasis; S2 never works around it")
async def test_lesson_episodes_keep_activation_across_a_stasis() -> None:
    """WAITS-BF1018. Episodes made from a lesson's thread before a simulated 4-day stasis keep the same activation and the same Step 12
    eligibility after the vessel resumes: the stasis does not age them.

    BF-1018 (#1927) is open: episode decay counts the stasis as elapsed time. S2 does not work around that, so this test patches
    nothing and waits. When BF-1018 has merged, the body is written against its clock.
    """
    raise NotImplementedError("written against BF-1018's clock when it has merged")


# --------------------------------------------------------------------------- #
# G4: a lesson writes nothing under notebooks/
# --------------------------------------------------------------------------- #
@TIMING
async def test_lesson_writes_nothing_under_notebooks(lesson_vessel: Any) -> None:
    vessel = await lesson_vessel()
    notebooks = vessel.records_root / "notebooks"
    seeds = ["notebooks/Ezri/on-the-open-string.md", "notebooks/Worf/patrol-notes.md"]
    for seed in seeds:
        path = vessel.records_root / seed
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {path.stem}\n", encoding="utf-8")
    before = _tree(notebooks)
    assert len(before) == 2  # premise: there are notebook entries to leave alone

    lesson_id = (await _start(vessel))["lesson_id"]
    llm = LessonLLM(*round_steps(1))
    for words in CAPTAIN:  # a full round: the phrase, her attempt, the correction and her retry
        await vessel.chat(llm, words)
    await _action(vessel, lesson_id, "end")

    written = sorted(path.relative_to(vessel.records_root).as_posix() for path in vessel.records_root.rglob("*.md"))
    creative = [name for name in written if name.startswith("creative/Ezri/")]
    assert len([name for name in creative if "/music-lesson-" in name]) == 1 and len([name for name in creative if "/music-take-" in name]) == 2  # premise
    assert [name for name in written if not name.startswith("creative/")] == sorted(seeds)  # no entry outside creative/ but the seeds
    assert _tree(notebooks) == before


# --------------------------------------------------------------------------- #
# G5: recordings are outside every reaper's root
# --------------------------------------------------------------------------- #
async def test_recordings_are_outside_every_reaper_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = tmp_path / "data"
    monkeypatch.setenv("PROBOS_DATA_DIR", str(data))  # where the attachment store's root is resolved from
    # The browser recorder's directory is relative to the current directory: with PROBOS_DATA_DIR at <cwd>/data, a ``data/...`` recording_dir
    # is in the lesson roots' own tree.
    monkeypatch.chdir(tmp_path)
    config = SystemConfig()
    attachments = _resolve_attachments_dir(config.attachments.attachments_dir)  # the one resolver the attachment store is built with
    browser = Path(config.browser_tool.recording_dir).resolve()
    assert attachments.parent == browser.parent == data.resolve()  # premise: both reapers' directories are in the data directory of the lesson roots
    for name in (config.lessons.recordings_dir, LessonsConfig(recordings_dir=CONFIGURED_ROOT).recordings_dir):
        root = (data / name).resolve()
        for reaper, reaped in (("the attachment store", attachments), ("the browser recorder", browser)):
            assert not root.is_relative_to(reaped) and not reaped.is_relative_to(root), (name, reaper)

    root = data / DEFAULT_ROOT
    await _keep(root)
    files = [path for path in root.rglob("*") if path.is_file()]
    assert sorted({path.suffix for path in files}) == [".json", ".wav"] and list(root.rglob("*.webm")) == []  # audio is a WAV, never a webm

    # Pointed at the lesson root itself, with every file a month old, the browser reaper removes only the ``.webm``.
    decoy = root / LESSON / "session.webm"
    decoy.write_bytes(b"webm")
    old = time.time() - 30 * 86400
    for path in [decoy, *files]:
        os.utime(path, (old, old))
    before = _tree(root)
    cfg = config.browser_tool.model_copy(update={"recording_dir": str(root), "recording_retention_days": 1})
    assert await RecordingReaper(cfg=cfg).reap_once() == 1 and not decoy.exists()  # premise: it ran over these files and found the old one
    del before[f"{LESSON}/{decoy.name}"]
    assert _tree(root) == before


# --------------------------------------------------------------------------- #
# G6: lesson history survives a full reset, as culture
# --------------------------------------------------------------------------- #
@TIMING
async def test_lesson_history_survives_a_full_reset_as_culture(lesson_vessel: Any) -> None:
    vessel = await lesson_vessel()
    lesson_id = await _practise(vessel, 1)
    before = await _progress(vessel)
    listed_before = (await _get(vessel, "/api/lessons", agent_id=vessel.agent_id))["lessons"]
    on_disk = _tree(_root(vessel))
    assert (before["crew"], len(before["rows"]), [row["crew"] for row in listed_before]) == ("current", 1, ["current"])  # premise
    assert before["rows"][0]["first_attempt"]["note_errors"] == 1 and len([name for name in on_disk if name.endswith(".wav")]) == 2  # premise
    assert list(vessel.records_root.rglob("*.md"))  # premise: Ship's Records holds the lesson's entries, which a full reset clears

    shutil.rmtree(vessel.records_root)  # a simulated ``--full``: Ship's Records are cleared...
    vessel.ontology.instance_id = NEW_TIMELINE  # ...and the new crew has a new instance id
    await vessel.restart()

    assert list(vessel.records_root.rglob("*.md")) == []
    assert _tree(_root(vessel)) == on_disk  # lesson.json and the WAVs remain, byte for byte
    listed = (await _get(vessel, "/api/lessons", agent_id=vessel.agent_id))["lessons"]
    assert listed == [{**row, "crew": "earlier"} for row in listed_before]  # the list labels them earlier
    current = await _progress(vessel)
    assert (current["timeline_id"], current["crew"], current["rows"]) == (NEW_TIMELINE, "current", [])
    assert set(current["direction"].values()) == {"insufficient"}
    assert (await _progress(vessel, timeline="all"))["series"] == [{**before, "crew": "earlier"}]  # the earlier crew's series, unchanged
    groups = (await _get(vessel, "/api/lessons/recordings"))["lessons"]
    assert [(group["lesson_id"], group["crew"], [entry["status"] for entry in group["recordings"]]) for group in groups] == [
        (lesson_id, "earlier", ["kept", "kept"])
    ]

    # A successor lesson on the phrase, with retention requested: this crew has had no lesson on it and an earlier crew has (D21). The
    # retention check does not use the earlier crew's lesson, and her first ``lesson.next`` tells her whose lessons those were.
    started = await _start(vessel, retention=True)
    successor = started["lesson_id"]
    assert (started["state"], started["round"]) == ("awaiting_phrase", 1)
    assert _lesson(vessel, successor)["retention"] == {"status": "not_applicable", "reason": "first lesson of this crew"}
    await vessel.chat(LessonLLM(("listen", {}), "I measured the phrase."), CAPTAIN[0])
    assert vessel.registry.calls[-1].result.output["lesson"]["next"] == (
        f"An earlier crew's Ezri had 1 lesson on '{LABEL}', the last on {_local_date(_lesson(vessel, lesson_id)['started_at'])}. "
        "Those are records of an earlier crew, not your memories; this is your first lesson on it. " + NEXT_SENTENCES["awaiting_attempt"]
    )
    await _action(vessel, successor, "end")
