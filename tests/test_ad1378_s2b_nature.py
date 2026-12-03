"""AD-1378 S2b (#1935), L6b1: the skill nature ledger, and ``probos reset --clean-slate`` clearing it (D23, P19; contract section 13).

Real files on ``tmp_path`` throughout: the real ledger over a real data directory, and for the reset the real ``_cmd_reset`` over the real
archive (AD-1341 S6's helpers, imported). Three things are injected because the platform cannot do them on demand: a recorder on ``os.fsync``
(what a reader sees when the sync is asked for, and a gate that holds one worker inside its call), a spy on ``shutil.rmtree`` that reads the
archive at the moment a nature directory goes, and a marker or a deletion that fails. A link at the directory needs a junction (Windows) or
a symlink (POSIX); a host that cannot make one skips that case.

L6b2 (from ``# L6b2`` on): a complete by-ear pass writes a proven-skill row, a successor is commissioned from the ledger at boot and her
first complete pass restores the proven level. Real components again: L6a's skill registry, skill service, qualification store, harness and
bridge (``tests/test_ad1378_s2b_skill.py``'s ``start_parts``), the real chain over the real ledger, ``_wire_lessons``, the real tier-2 reset
and ``--clean-slate``, and, over the lesson service, S2a's ``world`` and the whole vessel of the end-to-end test. A closed lesson is handed to
the chain as a plain dict (the writer's input domain). What stands in: a fault in one part (a ledger that fails at one call, a restore that
raises, a gate that holds a step so that a cancellation can be sent), and the agent registry and ontology that the wiring reads.
"""

from __future__ import annotations

import ast
import asyncio
import io
import json
import logging
import os
import re
import sqlite3
import stat
import sys
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from rich.console import Console

import probos
from probos import __main__ as cli
from probos.config import ArchiveConfig, KnowledgeConfig, SystemConfig
from probos.knowledge import records_snapshot
from probos.knowledge.archive_ledger import ArchiveLedger
from probos.knowledge.nature_description import PROCEDURES_DB
from probos.skill_framework import ProficiencyLevel
from probos.skills import nature
from probos.skills.nature import (
    FORMAT,
    LEDGER_FILE,
    MAX_LINE_BYTES,
    ROW_ID_RE,
    SKILL_NATURE_DIR,
    VERSION,
    NatureRow,
    SkillNatureLedger,
    new_row_id,
)
from probos.skills.violin.lesson import LessonService
from probos.skills.violin.qualification import NAME, ViolinByEarQualification
from probos.skills.violin.skill import VIOLIN_BY_EAR, ViolinSkillChain, commission_from_nature
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.substrate.registry import AgentRegistry
from tests.posix_stat import _posix_stat
from tests.test_ad1341_s6_clean_slate import (  # noqa: F401  (``_no_real_data_directory`` is an autouse fixture)
    _SHIP,
    _an_earlier_entry,
    _archive_db,
    _archive_state,
    _config,
    _data_dir,
    _kept,
    _link_dir,
    _nature,
    _no_real_data_directory,
    _reset,
    _rows,
    _tree,
)
from tests.test_ad1378_s0_synth_tool import workers  # noqa: F401  (``workers`` is a fixture)
from tests.test_ad1378_s1_e2e import _spawns  # noqa: F401  (an autouse fixture)
from tests.test_ad1378_s2_e2e import (  # noqa: F401  (``lesson_vessel`` and ``_every_worker_exits`` are fixtures)
    CAPTAIN,
    TIMING,
    LessonLLM,
    _action,
    _every_worker_exits,
    _lesson,
    lesson_vessel,
    round_steps,
)
from tests.test_ad1378_s2_e2e import TIMELINE as E2E_TIMELINE
from tests.test_ad1378_s2_e2e import _start as _route_start
from tests.test_ad1378_s2_lesson_service import (  # noqa: F401  (``world`` is a fixture)
    AGENT as WORLD_AGENT,
    EARLIER_TIMELINE as WORLD_EARLIER,
    TIMELINE as WORLD_TIMELINE,
    World,
    _a_take,
    _completed,
    _finish,
    _heard,
    _hosted,
    _play_ticket,
    _read_lesson,
    _start,
    _ticket,
    world,
)
from tests.test_ad1378_s2b_skill import (  # noqa: F401  (``wired`` is a fixture)
    ANSWER_KEYS,
    AGENT,
    ENDED_AT,
    OTHER_AGENT,
    SENTINEL,
    SKILL_LOG,
    TIMELINE,
    WIRING,
    Gate,
    Parts,
    RaisingBridge,
    RaisingHarness,
    RaisingTest,
    Rig,
    Spy,
    _runtime_of,
    a_lesson,
    cancelled_while_held,
    level_of,
    lesson_with_rounds,
    skill_record,
    start_parts,
    stop_parts,
    whole_profile,
    wired,
)
from tests.test_reset_integration import _run_reset

_NATURE_SOURCE = Path(probos.__file__).resolve().parent / "skills" / "nature.py"
HANG_GUARD_S = 10.0  # a worker waits at most this long for a gate, so a failed premise fails the test instead of hanging it
SETTLE_S = 0.5  # how long the second call is watched while the first still holds the ledger: only a mutant is ever caught by it

SKILL = "violin_by_ear"
SLOT = "agent-0001"
_ID_1 = "nat-20261201T100000Z-00000001"
_ID_2 = "nat-20261201T110000Z-00000002"
_ID_3 = "nat-20261201T120000Z-00000003"
_ID_4 = "nat-20261201T130000Z-00000004"
_KEPT_STORES = ("cognitive_skills.db", "skill_grants.db", "profile_qualifications.db")  # data-directory files no reset tier lists


def _row(row_id: str = _ID_1, **changes: Any) -> NatureRow:
    """A valid row; each call builds its own containers."""
    fields: dict[str, Any] = {
        "row_id": row_id,
        "kind": "proven",
        "skill_id": SKILL,
        "agent_type": "counselor",
        "slot_id": SLOT,
        "proficiency": 3,
        "proven": {
            "agent_id": SLOT,
            "callsign": "Troi",
            "timeline_id": "timeline-a",
            "qualification": "violin_by_ear_twinkle_1",
            "score": 1.0,
            "lesson_id": "lesson-20261201T093000Z-0123abcd",
            "take_ids": ["rec-20261201T093100Z-00000001", "rec-20261201T093200Z-00000002"],
            "at": "2026-12-01T10:00:00+00:00",
        },
        "model": {"provider": "anthropic", "name": "claude-x"},
        "supersedes": None,
    }
    fields.update(changes)
    return NatureRow(**fields)


def _line(row: NatureRow) -> bytes:
    """The bytes a row is written as, built here and not by the module: compact JSON, then a newline."""
    return json.dumps(row.as_dict(), ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8") + b"\n"


def _row_of_length(total: int, row_id: str, callsign: str = "Troi") -> NatureRow:
    """A valid row whose line, newline included, is ``total`` bytes: its callsign is padded with ASCII."""
    proven = _row(row_id).proven
    pad = total - len(_line(_row(row_id, proven={**proven, "callsign": callsign})))
    row = _row(row_id, proven={**proven, "callsign": callsign + "x" * pad})
    assert len(_line(row)) == total
    return row


def _seed_ledger(data_dir: Path) -> Path:
    """Two rows written by the real ledger into ``{data_dir}/skill-nature/ledger.jsonl``."""
    path = data_dir / SKILL_NATURE_DIR / LEDGER_FILE

    async def _write() -> None:
        ledger = SkillNatureLedger(path)
        await ledger.append(_row(_ID_1))
        await ledger.append(_row(_ID_2, kind="requalified", proficiency=4, supersedes=_ID_1))

    asyncio.run(_write())
    return path


def _warnings(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == nature.logger.name and record.levelno >= logging.WARNING]


def _entries(root: Path) -> list[str]:
    """Every file and directory under ``root``, by relative path: a directory that was made shows here, which a tree of files does not."""
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*"))


def _report(record: logging.LogRecord) -> tuple[int, int, list[int]]:
    """(malformed lines, torn last lines, the line numbers listed) that the one WARNING of a read gives."""
    message = record.getMessage()
    found = re.search(r"holds (\d+) malformed line\(s\) and (\d+) torn last line\(s\);.*\(line numbers, at most 10: ([0-9, ]+)\)$", message)
    assert found, message
    return int(found[1]), int(found[2]), [int(number) for number in found[3].split(", ")]


# --------------------------------------------------------------------------- #
# the ledger
# --------------------------------------------------------------------------- #
async def test_ledger_append_only_with_supersedes(tmp_path: Path) -> None:
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    first = _row(_ID_1)
    other_slot = _row(_ID_2, slot_id="agent-0002", proficiency=2)
    other_skill = _row(_ID_3, skill_id="piano_by_ear", proficiency=5)
    second = _row(_ID_4, kind="requalified", proficiency=4, supersedes=_ID_1)  # the same slot and skill as ``first``, at another level
    written = [first, other_slot, other_skill, second]

    previous = b""
    for row in written:
        await ledger.append(row)
        content = path.read_bytes()
        assert content == previous + _line(row)  # every earlier byte unchanged: one whole line added at the end
        previous = content

    assert await ledger.rows() == written
    assert await ledger.rows(skill_id=SKILL) == [first, other_slot, second]
    assert await ledger.rows(skill_id="piano_by_ear") == [other_skill]
    assert await ledger.rows(skill_id="no_such_skill") == []
    assert await ledger.latest(slot_id=SLOT, skill_id=SKILL) == second  # two rows for the slot: the last in file order, not the first
    assert await ledger.latest(slot_id="agent-0002", skill_id=SKILL) == other_slot
    assert await ledger.latest(slot_id=SLOT, skill_id="piano_by_ear") == other_skill
    assert await ledger.latest(slot_id="agent-0009", skill_id=SKILL) is None
    assert await ledger.latest(slot_id=SLOT, skill_id="no_such_skill") is None


def test_a_row_round_trips_with_its_header_first_and_its_id_matches() -> None:
    row = _row(_ID_2, kind="requalified", supersedes=_ID_1, model=None)
    as_dict = row.as_dict()
    assert list(as_dict)[:2] == ["format", "v"] and as_dict["format"] == FORMAT and as_dict["v"] == VERSION
    assert NatureRow.from_dict(json.loads(json.dumps(as_dict))) == row
    assert as_dict["proven"] is not row.proven and as_dict["proven"]["take_ids"] is not row.proven["take_ids"]  # no container of the row is lent out
    made = new_row_id(datetime(2026, 12, 1, 10, 0, 0, tzinfo=UTC).timestamp())
    assert made.startswith("nat-20261201T100000Z-") and ROW_ID_RE.fullmatch(made)


async def test_torn_last_line_reported_not_rewritten(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    first, second = _row(_ID_1), _row(_ID_2, slot_id="agent-0002")
    await ledger.append(first)
    whole = path.read_bytes()
    fragment = b'{"format":"probos.skill.nature","v":1,"callsign":"TORN-SENTINEL","row_id":"nat-2026'  # a crash mid-append: no newline
    path.write_bytes(whole + fragment)

    with caplog.at_level(logging.WARNING):
        assert await ledger.rows() == [first]
    (record,) = _warnings(caplog)
    assert _report(record) == (0, 1, [2])
    assert "TORN-SENTINEL" not in caplog.text  # counts and line numbers, never content
    assert path.read_bytes() == whole + fragment  # a read rewrites nothing

    await ledger.append(second)
    assert path.read_bytes() == whole + fragment + b"\n" + _line(second)  # the fragment's bytes unchanged, ended, then one whole row
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        assert await ledger.rows() == [first, second]
    (record,) = _warnings(caplog)
    assert _report(record) == (1, 0, [2])  # the ended fragment is now a line of its own: malformed, still skipped, still reported
    assert await ledger.latest(slot_id="agent-0002", skill_id=SKILL) == second


async def test_a_whole_last_line_without_newline_is_accepted_and_ended(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    first, second = _row(_ID_1), _row(_ID_2, kind="requalified", proficiency=4, supersedes=_ID_1)
    path.parent.mkdir()
    body = _line(first)[:-1]  # the whole row, its newline missing
    path.write_bytes(body)

    with caplog.at_level(logging.WARNING):
        assert await ledger.rows() == [first]  # a row that parses is accepted, torn or not
        await ledger.append(second)
        assert await ledger.rows() == [first, second]
        assert await ledger.latest(slot_id=SLOT, skill_id=SKILL) == second
    assert path.read_bytes() == body + b"\n" + _line(second)  # ended, not rewritten
    assert _warnings(caplog) == []


async def test_malformed_rows_are_reported_and_skipped(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    good_a = _row(_ID_1)
    good_b = _row(_ID_2, kind="requalified", proficiency=4, supersedes=_ID_1)

    def bad(number: int, **top: Any) -> bytes:
        """A line of valid JSON that is not a row (``top`` changes its top level); the line's content has a sentinel."""
        obj = _row(_ID_1).as_dict()
        obj["proven"]["callsign"] = f"SENTINEL-{number:02d}"
        obj.update(top)
        return json.dumps(obj).encode("utf-8") + b"\n"

    without_proven = _row(_ID_1).as_dict()
    del without_proven["proven"]
    without_proven["skill_id"] = "SENTINEL-08"
    score_beyond_float = _row(_ID_1).as_dict()
    score_beyond_float["proven"]["score"] = 10**400  # a finite int that no float holds: ``math.isfinite`` raises on it
    score_beyond_float["proven"]["callsign"] = "SENTINEL-14"
    lines = [
        _line(good_a),  # 1
        b'{"format": "probos.skill.nature", "v": 1, "skill_id": "SENTINEL-02"\n',  # 2 JSON that stops short
        bad(3, format="probos.other"),
        bad(4, v=2),
        bad(5, proficiency=True),
        bad(6, proficiency=0),
        bad(7, proficiency=8),
        json.dumps(without_proven).encode("utf-8") + b"\n",  # 8 no proven
        bad(9, kind="mystery"),
        b"\n",  # 10 a blank line
        b"SENTINEL-11 \xff\xfe not UTF-8\n",
        _line(_row_of_length(MAX_LINE_BYTES + 1, _ID_1, "SENTINEL-12")),  # 12 a valid row, one byte over the cap
        b"[" * 5000 + b'"SENTINEL-13"' + b"]" * 5000 + b"\n",  # 13 valid JSON, nested past the interpreter's reading
        json.dumps(score_beyond_float).encode("utf-8") + b"\n",
        # 15 valid in every other way, with one key more than the format: between valid rows, of the same slot and skill at another level
        bad(15, row_id=_ID_4, proficiency=5, notes="never kept"),
        _line(_row_of_length(MAX_LINE_BYTES, _ID_3, "at-the-cap")),  # 16 the longest line there is: a row
        _line(good_b),  # 17
        # 18 valid in every other way, with a model that has one key more: after the last valid row, so it would be the latest if it were taken
        bad(18, row_id=_ID_4, proficiency=6, model={"provider": "anthropic", "name": "claude-x", "effort": "high"}),
        bad(19, proficiency=0),  # 19 the last line, for the slot and skill good_b is for: malformed
    ]
    path.parent.mkdir()
    path.write_bytes(b"".join(lines))
    before = path.read_bytes()

    with caplog.at_level(logging.WARNING):
        rows = await ledger.rows()
        latest = await ledger.latest(slot_id=SLOT, skill_id=SKILL)
    assert [row.row_id for row in rows] == [_ID_1, _ID_3, _ID_2]  # the three valid lines, in file order; nothing raised
    assert rows[1] == _row_of_length(MAX_LINE_BYTES, _ID_3, "at-the-cap")
    assert latest == good_b  # the last VALID row in file order: the later malformed lines do not win
    records = _warnings(caplog)
    assert [_report(record) for record in records] == [(16, 0, list(range(2, 12)))] * 2  # one WARNING per read; at most ten line numbers
    assert "SENTINEL" not in caplog.text and all("SENTINEL" not in str(record.args) for record in records)
    assert path.read_bytes() == before  # nothing rewritten


class _RowWithAKeyTooMany(NatureRow):
    """A row whose line holds one top-level key more than the format: ``as_dict`` is the one place a line's keys come from, and a
    ``NatureRow`` always emits exactly its fields, so only a row type that adds one reaches the writer's check."""

    def as_dict(self) -> dict[str, Any]:
        return {**super().as_dict(), "notes": "never kept"}


_INVALID: dict[str, Callable[[], NatureRow]] = {
    "top-level-extra-key": lambda: _RowWithAKeyTooMany(**vars(_row())),
    "proficiency-bool": lambda: _row(proficiency=True),
    "proficiency-zero": lambda: _row(proficiency=0),
    "proficiency-eight": lambda: _row(proficiency=8),
    "proficiency-float": lambda: _row(proficiency=3.0),
    "kind": lambda: _row(kind="mystery"),
    "row-id": lambda: _row("nat-1"),
    "supersedes": lambda: _row(supersedes="nat-1"),
    "skill-id-blank": lambda: _row(skill_id=""),
    "agent-type-blank": lambda: _row(agent_type=""),
    "slot-blank": lambda: _row(slot_id=""),
    "slot-number": lambda: _row(slot_id=1),
    "proven-none": lambda: _row(proven=None),
    "proven-missing-key": lambda: _row(proven={key: value for key, value in _row().proven.items() if key != "lesson_id"}),
    "proven-extra-key": lambda: _row(proven={**_row().proven, "notes": "never kept"}),
    "callsign-blank": lambda: _row(proven={**_row().proven, "callsign": ""}),
    "score-nan": lambda: _row(proven={**_row().proven, "score": float("nan")}),
    "score-inf": lambda: _row(proven={**_row().proven, "score": float("inf")}),
    "score-bool": lambda: _row(proven={**_row().proven, "score": True}),
    "score-text": lambda: _row(proven={**_row().proven, "score": "1"}),
    "score-beyond-float": lambda: _row(proven={**_row().proven, "score": 10**400}),
    "take-ids-blank-item": lambda: _row(proven={**_row().proven, "take_ids": [""]}),
    "take-ids-text": lambda: _row(proven={**_row().proven, "take_ids": "abc"}),
    "take-ids-number": lambda: _row(proven={**_row().proven, "take_ids": [1]}),
    "model-text": lambda: _row(model="claude-x"),
    "model-missing-key": lambda: _row(model={"provider": "anthropic"}),
    "model-extra-key": lambda: _row(model={"provider": "anthropic", "name": "claude-x", "effort": "high"}),
    "model-blank": lambda: _row(model={"provider": "", "name": "claude-x"}),
    "not-json": lambda: _row(proven={**_row().proven, "take_ids": [object()]}),
    "over-the-cap": lambda: _row_of_length(MAX_LINE_BYTES + 1, _ID_1),
}


@pytest.mark.parametrize("case", list(_INVALID))
async def test_append_refuses_an_invalid_row_and_writes_nothing(case: str, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    row = _INVALID[case]()

    with caplog.at_level(logging.WARNING):
        with pytest.raises(ValueError):
            await ledger.append(row)
        assert not path.parent.exists()  # not even the directory
        await ledger.append(_row(_ID_4))  # premise: the ledger takes a valid row
        before = path.read_bytes()
        assert before == _line(_row(_ID_4))
        with pytest.raises(ValueError):
            await ledger.append(row)
    assert path.read_bytes() == before
    assert caplog.records == []


async def test_the_line_cap_is_the_same_for_append_and_read(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    at_cap, over = _row_of_length(MAX_LINE_BYTES, _ID_1), _row_of_length(MAX_LINE_BYTES + 1, _ID_2)

    await ledger.append(at_cap)
    assert len(path.read_bytes()) == MAX_LINE_BYTES  # the newline counts
    with pytest.raises(ValueError):
        await ledger.append(over)
    path.write_bytes(path.read_bytes() + _line(over))  # the same row, put in the file by hand
    with caplog.at_level(logging.WARNING):
        assert await ledger.rows() == [at_cap]
    (record,) = _warnings(caplog)
    assert _report(record) == (1, 0, [2])


async def test_missing_ledger_reads_empty_and_creates_nothing(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    directory = tmp_path / SKILL_NATURE_DIR
    ledger = SkillNatureLedger(directory / LEDGER_FILE)
    assert not directory.exists()  # constructing it touched nothing

    with caplog.at_level(logging.WARNING):
        assert await ledger.rows() == [] and await ledger.rows(skill_id=SKILL) == []
        assert await ledger.latest(slot_id=SLOT, skill_id=SKILL) is None
        assert not directory.exists()
        directory.mkdir()
        assert await ledger.rows() == [] and await ledger.latest(slot_id=SLOT, skill_id=SKILL) is None
        assert list(directory.iterdir()) == []  # the directory is there; no file was made in it
    assert caplog.records == []


async def test_append_does_not_create_the_data_directory(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """The data directory is the vessel's, never invented: the ledger makes its own directory (``skill-nature``) and nothing above it."""
    data_dir = tmp_path / "no-such-data"
    ledger = SkillNatureLedger(data_dir / SKILL_NATURE_DIR / LEDGER_FILE)
    assert _entries(tmp_path) == []  # premise: nothing is there, and the listing shows a directory that is made

    with caplog.at_level(logging.WARNING):
        with pytest.raises(FileNotFoundError):
            await ledger.append(_row(_ID_1))
        assert _entries(tmp_path) == []  # no directory, at either level, and no file
        assert await ledger.rows() == [] and await ledger.rows(skill_id=SKILL) == []
        assert await ledger.latest(slot_id=SLOT, skill_id=SKILL) is None
        assert _entries(tmp_path) == []  # a read creates nothing either

        data_dir.mkdir()  # the vessel makes its data directory: the same ledger then appends, and makes its own directory only
        await ledger.append(_row(_ID_1))
        assert _entries(tmp_path) == ["no-such-data", f"no-such-data/{SKILL_NATURE_DIR}", f"no-such-data/{SKILL_NATURE_DIR}/{LEDGER_FILE}"]
        assert await ledger.rows() == [_row(_ID_1)]
    assert caplog.records == []


def _odd_ledger(shape: str, tmp_path: Path) -> tuple[Path, Path]:
    """The ledger's path, where its directory or file is a link or the wrong kind of node, and what must survive."""
    directory, other = tmp_path / SKILL_NATURE_DIR, tmp_path / "elsewhere"
    other.mkdir()
    (other / LEDGER_FILE).write_bytes(_line(_row(_ID_1)))  # a real ledger a followed link would reach
    if shape == "directory-link":
        _link_dir(directory, other)
        return directory / LEDGER_FILE, other
    if shape == "directory-file":
        directory.write_bytes(b"not a directory")
        return directory / LEDGER_FILE, directory
    directory.mkdir()
    if shape == "file-link":
        try:
            os.symlink(other / LEDGER_FILE, directory / LEDGER_FILE)
        except (OSError, NotImplementedError) as exc:
            pytest.skip(f"this host cannot create a file link: {exc}")
        return directory / LEDGER_FILE, other
    (directory / LEDGER_FILE).mkdir()  # a directory where the file belongs
    return directory / LEDGER_FILE, directory


@pytest.mark.parametrize("shape", ["directory-link", "directory-file", "file-link", "file-directory"])
async def test_ledger_refuses_a_link_or_file_at_its_directory_or_file(shape: str, tmp_path: Path) -> None:
    path, target = _odd_ledger(shape, tmp_path)
    before = _kept(target)
    ledger = SkillNatureLedger(path)

    for call in (
        lambda: ledger.append(_row(_ID_2)),
        ledger.rows,
        lambda: ledger.rows(skill_id=SKILL),
        lambda: ledger.latest(slot_id=SLOT, skill_id=SKILL),
    ):
        with pytest.raises(OSError):
            await call()
        assert _kept(target) == before  # nothing followed, written or created


@pytest.mark.parametrize("node", ["directory", "file"])
async def test_a_node_the_filesystem_reports_as_a_symlink_is_refused(node: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The same rule where this host cannot make the link (a file symlink needs a privilege Windows may not grant): ``lstat`` says so."""
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    await ledger.append(_row(_ID_1))  # a real ledger
    before = _tree(tmp_path)
    reported = path.parent if node == "directory" else path
    real = nature._lstat_or_none

    def _says_symlink(candidate: Path) -> Any:
        return SimpleNamespace(st_mode=stat.S_IFLNK) if candidate == reported else real(candidate)

    monkeypatch.setattr(nature, "_lstat_or_none", _says_symlink)

    for call in (lambda: ledger.append(_row(_ID_2)), ledger.rows, lambda: ledger.latest(slot_id=SLOT, skill_id=SKILL)):
        with pytest.raises(OSError, match="is a link or junction"):
            await call()
        assert _tree(tmp_path) == before


#: Windows reparse tags other than a junction's (MS-FSCC 2.1.2.1; Python's ``stat`` has the symlink and AppExecLink values). The rule judges a
#: symlink by its mode, so a status that has one of these and no link mode is not a link; the last is no tag that Windows assigns.
_JUNCTION_TAG = 0xA0000003
_OTHER_REPARSE_TAGS = {
    "symlink": 0xA000000C,
    "cloud": 0x9000001A,
    "appexeclink": 0x8000001B,
    "af-unix": 0x80000023,
    "dedup": 0x80000013,
    "wci": 0x80000018,
    "lx-symlink": 0xA000001D,
    "unknown": 0x12345678,
}


def _link_statuses() -> list[tuple[str, Any, bool]]:
    """(a name, a status, whether the rule calls it a link). Each answer is written out here, row by row: two copies that agree on a wrong
    one must still fail."""
    status = SimpleNamespace
    file_mode, directory_mode, symlink_mode = stat.S_IFREG | 0o644, stat.S_IFDIR | 0o755, stat.S_IFLNK | 0o777
    table = [
        ("a regular file", status(st_mode=file_mode), False),
        ("a directory", status(st_mode=directory_mode), False),
        ("a symlink mode", status(st_mode=symlink_mode), True),
        ("the junction tag on a directory mode", status(st_mode=directory_mode, st_reparse_tag=_JUNCTION_TAG), True),
        ("the junction tag on a regular-file mode", status(st_mode=file_mode, st_reparse_tag=_JUNCTION_TAG), True),  # the tag clause stands alone
        ("a symlink mode with the symlink tag", status(st_mode=symlink_mode, st_reparse_tag=0xA000000C), True),  # a Windows symlink's own status
    ]
    for name, tag in _OTHER_REPARSE_TAGS.items():
        table.append((f"the {name} tag on a directory mode", status(st_mode=directory_mode, st_reparse_tag=tag), False))
        table.append((f"the {name} tag on a regular-file mode", status(st_mode=file_mode, st_reparse_tag=tag), False))
    return table


@pytest.mark.parametrize("platform_stat", ["this host's stat", "a POSIX build's stat"])
def test_ledger_link_rule_matches_the_resets(platform_stat: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The ledger carries the reset's two-clause link rule as its own copy (S6's census keeps it from importing ``records_snapshot``), so the
    copy is held to the original on every status that matters: the same answer, and the answer written out. The table runs twice, the second
    time with both modules seeing a POSIX build's ``stat``, so a ``stat`` name that only a Windows build defines fails on any host."""
    if platform_stat.startswith("a POSIX"):
        monkeypatch.setattr(nature, "stat", _posix_stat())
        monkeypatch.setattr(records_snapshot, "stat", _posix_stat())
        assert not hasattr(nature.stat, "IO_REPARSE_TAG_MOUNT_POINT")  # premise: the swap took, in both modules
        assert not hasattr(records_snapshot.stat, "IO_REPARSE_TAG_MOUNT_POINT")
    table = _link_statuses()
    assert {expected for _name, _status, expected in table} == {True, False}  # premise: the table holds links and things that are not

    for name, status, expected in table:
        assert nature._is_a_link(status) is expected, name
        assert nature._is_a_link(status) == records_snapshot.is_link_status(status), name


def test_ledger_lstat_reports_a_link_as_itself(tmp_path: Path) -> None:
    """Nothing is resolved or followed: the status of a junction or symlink is its own, and the directory it points at is not a link."""
    target, link = tmp_path / "target", tmp_path / "link"
    target.mkdir()
    _link_dir(link, target)

    assert nature._is_a_link(nature._lstat_or_none(link)) is True
    assert nature._is_a_link(nature._lstat_or_none(target)) is False


async def test_ledger_lstat_none_only_for_absence(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """AD-1341 S6 A-F1, carried: only absence is ``None``. A path that cannot be inspected is never taken for a missing one, so a ledger whose
    directory or file cannot be inspected is neither read as empty nor written through, and its directory is not made."""
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    written = [_row(_ID_1), _row(_ID_2, kind="requalified", proficiency=4, supersedes=_ID_1)]
    for row in written:
        await ledger.append(row)
    assert nature._lstat_or_none(tmp_path / "missing") is None  # absence is None
    assert nature._lstat_or_none(path) is not None  # premise: a path that is there is reported
    before = _tree(tmp_path)
    real_lstat = os.lstat

    def _denying(denied: Path) -> Callable[..., Any]:
        """``os.lstat``, but ``PermissionError`` for ``denied`` alone: every other path gets the real answer, a missing one included."""
        def _lstat(candidate: Any, *args: Any, **kwargs: Any) -> Any:
            if os.fspath(candidate) == os.fspath(denied):
                raise PermissionError(13, "Access is denied")
            return real_lstat(candidate, *args, **kwargs)

        return _lstat

    with caplog.at_level(logging.WARNING):
        for denied in (path.parent, path):
            with pytest.MonkeyPatch.context() as patch:
                patch.setattr(os, "lstat", _denying(denied))
                with pytest.raises(PermissionError):
                    nature._lstat_or_none(denied)
                assert nature._lstat_or_none(tmp_path / "missing") is None  # while a path that is absent is still None
                for call in (lambda: ledger.append(_row(_ID_3)), ledger.rows, lambda: ledger.latest(slot_id=SLOT, skill_id=SKILL)):
                    with pytest.raises(PermissionError):
                        await call()
                    assert _tree(tmp_path) == before  # nothing created or changed
        assert await ledger.rows() == written  # the rows already in the file are intact

        fresh = tmp_path / "fresh" / SKILL_NATURE_DIR  # nothing is there at all, and the directory cannot be inspected
        fresh.parent.mkdir()
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(os, "lstat", _denying(fresh))
            for call in (lambda: SkillNatureLedger(fresh / LEDGER_FILE).append(_row(_ID_1)), SkillNatureLedger(fresh / LEDGER_FILE).rows):
                with pytest.raises(PermissionError):
                    await call()
        assert not fresh.exists()  # not taken for a missing directory, so not made
    assert _warnings(caplog) == []


async def test_append_flushes_and_fsyncs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    real_fsync = os.fsync
    synced: list[bytes] = []

    def _recording(fd: int) -> None:
        if os.path.samestat(os.fstat(fd), os.stat(path)):
            synced.append(path.read_bytes())  # what a reader sees when the sync is asked for: the row is already flushed
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", _recording)
    first, second = _row(_ID_1), _row(_ID_2, slot_id="agent-0002")

    await ledger.append(first)
    assert synced == [_line(first)]
    await ledger.append(second)
    assert synced == [_line(first), _line(first) + _line(second)]  # one sync per append, after its flush


@pytest.mark.parametrize("failing", ["once", "always"])
async def test_a_failed_sync_is_raised_and_leaves_whole_rows_for_the_next_append(
    failing: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """The row is written and flushed before the sync is asked for, so a sync that fails is raised to the caller and leaves the row in the
    file, whole; the next append lands after it, with no torn tail to end, whether the sync fails once or every time."""
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    real_fsync = os.fsync
    asked: list[int] = []

    def _fails(fd: int) -> None:
        if os.path.samestat(os.fstat(fd), os.stat(path)):
            asked.append(fd)
            if failing == "always" or len(asked) == 1:
                raise OSError(5, "Input/output error")
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", _fails)
    first, second = _row(_ID_1), _row(_ID_2, kind="requalified", proficiency=4, supersedes=_ID_1)

    with caplog.at_level(logging.WARNING):
        with pytest.raises(OSError):
            await ledger.append(first)
        assert path.read_bytes() == _line(first)  # raised to the caller, and the row is in the file
        if failing == "always":
            with pytest.raises(OSError):
                await ledger.append(second)
        else:
            await ledger.append(second)
        assert path.read_bytes() == _line(first) + _line(second)  # whole lines either way
        assert await ledger.rows() == [first, second]
    assert len(asked) == 2 and _warnings(caplog) == []


def test_ledger_module_has_no_rewrite_path() -> None:
    tree = ast.parse(_NATURE_SOURCE.read_text(encoding="utf-8-sig"), filename=str(_NATURE_SOURCE))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    names = {node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else "" for node in calls}
    opens = [node for node in calls if isinstance(node.func, ast.Name) and node.func.id == "open"]
    modes = {
        value.value
        for node in opens
        for value in (*node.args[1:2], *(keyword.value for keyword in node.keywords if keyword.arg == "mode"))
        if isinstance(value, ast.Constant) and isinstance(value.value, str)
    }
    assert len(opens) == 2 and modes == {"rb", "ab"}  # premise: the scan found both opens; a read and an append, never "w", "r+", "x" or "a+"
    assert not [node for node in calls if isinstance(node.func, ast.Attribute) and node.func.attr in {"open"}]  # no Path.open, no os.open
    assert names.isdisjoint({
        "replace", "rename", "renames", "unlink", "remove", "removedirs", "rmdir", "rmtree", "truncate", "ftruncate",
        "write_text", "write_bytes", "copy", "copy2", "copyfile", "copytree", "move", "link", "symlink", "chmod", "utime", "fdopen",
    }), names
    imported = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {(node.module or "").split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert not {"shutil", "tempfile"} & imported
    assert imported <= sys.stdlib_module_names, imported - sys.stdlib_module_names  # stdlib only: the link rule is carried, not imported
    assert {name for name in vars(SkillNatureLedger) if not name.startswith("_")} == {"append", "rows", "latest"}  # no delete, update or replace


async def test_a_cancelled_append_is_finished_whole_and_the_next_call_waits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Contract A141 (e): each call takes the ledger's lock inside its worker thread, so a caller cancelled while its worker runs leaves
    the call to finish whole, and the next call does not run until it has."""
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    first, second = _row(_ID_1), _row(_ID_2, kind="requalified", proficiency=4, supersedes=_ID_1)
    entered, release = threading.Event(), threading.Event()
    real_fsync = os.fsync
    synced: list[int] = []  # the thread of each sync of the ledger's file

    def _gated(fd: int) -> None:
        if os.path.samestat(os.fstat(fd), os.stat(path)):
            synced.append(threading.get_ident())
            if len(synced) == 1:  # the first append's worker: held here, inside the call, with the row written and the lock taken
                entered.set()
                assert release.wait(HANG_GUARD_S), "the gate was never released"
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", _gated)
    tasks: list[asyncio.Task[None]] = []
    try:
        cancelled = asyncio.create_task(ledger.append(first))
        tasks.append(cancelled)
        assert await asyncio.to_thread(entered.wait, HANG_GUARD_S), "premise: the first append's worker reached its sync"
        cancelled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await cancelled  # its caller is gone; its worker is not

        waiting = asyncio.create_task(ledger.append(second))
        tasks.append(waiting)
        done, _pending = await asyncio.wait({waiting}, timeout=SETTLE_S)
        assert not done, "the second append finished while the first still held the ledger"
        assert len(synced) == 1  # and it has not reached its own sync
        release.set()
        await waiting
    finally:
        release.set()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    assert cancelled.cancelled()
    assert path.read_bytes() == _line(first) + _line(second)  # both rows whole, in call order
    assert len(set(synced)) == 2  # two workers, one after the other


@pytest.mark.parametrize("gate_at", ["parse", "report"])
async def test_a_cancelled_read_is_finished_whole_and_the_next_call_waits(
    gate_at: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The read's side of contract A141 (e): a read holds the ledger's lock to its end, its parse and its one WARNING included, so a caller
    cancelled while the read's worker is in its parse (or in its report) leaves the read to run to its end, and the next call, an append,
    does not run until it has."""
    path = tmp_path / SKILL_NATURE_DIR / LEDGER_FILE
    ledger = SkillNatureLedger(path)
    first, second = _row(_ID_1), _row(_ID_2, kind="requalified", proficiency=4, supersedes=_ID_1)
    await ledger.append(first)  # the row the read parses: written before the gate is set, so this call's own check is not held
    entered, release = threading.Event(), threading.Event()
    held: list[int] = []  # the thread of each pass through the gate
    real_parse = nature._parse_line

    def _gate() -> None:
        held.append(threading.get_ident())
        if len(held) == 1:  # the read's worker: held here, inside the read, with the lock taken
            entered.set()
            assert release.wait(HANG_GUARD_S), "the gate was never released"

    def _gated_parse(segment: bytes) -> NatureRow:
        _gate()
        return real_parse(segment)

    if gate_at == "parse":
        monkeypatch.setattr(nature, "_parse_line", _gated_parse)
    else:  # a line that is not a row: the read ends in its one WARNING, and the stub holds the worker there
        path.write_bytes(path.read_bytes() + b"not a row\n")
        monkeypatch.setattr(nature, "logger", SimpleNamespace(warning=lambda *args, **kwargs: _gate()))
    before = path.read_bytes()
    loop_thread = threading.get_ident()
    tasks: list[asyncio.Task[Any]] = []
    try:
        reading = asyncio.create_task(ledger.rows())
        tasks.append(reading)
        assert await asyncio.to_thread(entered.wait, HANG_GUARD_S), "premise: the read's worker reached the gate"
        assert held and held[0] != loop_thread  # premise: the held pass is the read worker's, not the loop's
        reading.cancel()
        with pytest.raises(asyncio.CancelledError):
            await reading  # its caller is gone; its worker is not

        waiting = asyncio.create_task(ledger.append(second))
        tasks.append(waiting)
        done, _pending = await asyncio.wait({waiting}, timeout=SETTLE_S)
        assert not done, "the append finished while the read still held the ledger"
        assert path.read_bytes() == before  # and it has written nothing
        # premise: the append's own re-check of its row ran in the loop and passed the gate; it is the lock it waits at, not the gate
        assert held[1:] == ([loop_thread] if gate_at == "parse" else [])
        release.set()
        await waiting
    finally:
        release.set()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    assert reading.cancelled()
    assert path.read_bytes() == before + _line(second)  # the read ran to its end, then the append wrote its row whole after what was there
    assert await ledger.rows() == [first, second]


# --------------------------------------------------------------------------- #
# the reset
# --------------------------------------------------------------------------- #
def test_no_reset_tier_names_skill_nature(tmp_path: Path) -> None:
    named = {name for tier in cli.RESET_TIERS.values() for key in ("files", "dirs", "archive_first") for name in tier.get(key, [])}
    named |= {item.rstrip("/") for item in cli._ALWAYS_PRESERVED} | set(cli._RESET_SUBDIRS)
    assert {"events.db", "trust.db", "ward_room.db", "checkpoints", "ship-records", "archives", "skills"} <= named  # premise: the reset's own names
    assert SKILL_NATURE_DIR not in named

    for tier, flags, cleared in (("tier-1", {"soft": True}, "events.db"), ("tier-2", {}, "trust.db"), ("tier-3", {"full": True}, "ward_room.db")):
        data_dir = tmp_path / tier / "data"
        data_dir.mkdir(parents=True)
        (data_dir / cleared).write_bytes(b"a file of this tier")
        ledger = _seed_ledger(data_dir)
        before = _tree(data_dir / SKILL_NATURE_DIR)
        assert len(before) == 1 and ledger.read_bytes()  # premise: there is a ledger to lose

        _run_reset(data_dir, tmp_path / tier, **flags)  # no --clean-slate

        assert not (data_dir / cleared).exists(), tier  # premise: the reset ran, and cleared what its tier names
        assert _tree(data_dir / SKILL_NATURE_DIR) == before, tier


@pytest.mark.parametrize("full", [False, True], ids=["tier2", "tier3"])
def test_clean_slate_clears_skill_nature_after_marker(
    full: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = _data_dir(tmp_path)
    _nature(data_dir)
    _seed_ledger(data_dir)
    real_rmtree = cli.shutil.rmtree
    deleted: list[tuple[str, int]] = []  # (the nature directory, the marker rows in the archive at the moment it was deleted)

    def _watched(path: Any, *args: Any, **kwargs: Any) -> None:
        if Path(path).name in cli._NATURE_DIRS:
            deleted.append((Path(path).name, _rows(_archive_db(tmp_path), "SELECT COUNT(*) FROM nature_clearances")[0][0]))
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(cli.shutil, "rmtree", _watched)

    assert _reset(monkeypatch, _config(tmp_path), data_dir, full=full, clean_slate=True) == 0

    assert deleted == [("procedures", 1), (SKILL_NATURE_DIR, 1)]  # the marker first, then the procedure store, then the proven-skill ledger
    assert not (data_dir / "procedures").exists() and not (data_dir / SKILL_NATURE_DIR).exists()
    assert _rows(_archive_db(tmp_path), "SELECT reset_tier, cleared, procedure_count FROM nature_clearances") == [
        (3 if full else 2, '["procedures/", "skill-nature/"]', 4),
    ]
    out = capsys.readouterr().out
    assert "Nature cleared (--clean-slate): procedures/ held 4 procedure(s); skill-nature/ cleared; recorded in the Ship's Archive." in out
    assert "Nature cleared (--clean-slate): procedures/ (Cognitive JIT procedures), skill-nature/ (proven skills)" in out

    refused = tmp_path / "refused"  # a marker that cannot be written: neither directory is deleted
    refused.mkdir()
    other = _data_dir(refused)
    _nature(other)
    _seed_ledger(other)
    before = (_tree(other / "procedures"), _tree(other / SKILL_NATURE_DIR))
    deleted.clear()

    async def _cannot_record(self: ArchiveLedger, clearance: Any) -> int:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(ArchiveLedger, "record_nature_clearance", _cannot_record)

    assert _reset(monkeypatch, _config(refused), other, full=full, clean_slate=True) == 1

    assert "could not be recorded" in capsys.readouterr().out and deleted == []
    assert (_tree(other / "procedures"), _tree(other / SKILL_NATURE_DIR)) == before and before[1]
    assert (other / "trust.db").is_file()


def test_clean_slate_with_only_skill_nature(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    data_dir = _data_dir(tmp_path)
    _seed_ledger(data_dir)  # no procedure store

    assert _reset(monkeypatch, _config(tmp_path), data_dir, clean_slate=True) == 0

    assert not (data_dir / SKILL_NATURE_DIR).exists() and not (data_dir / "trust.db").exists()
    assert _rows(_archive_db(tmp_path), "SELECT cleared, procedure_count FROM nature_clearances") == [('["skill-nature/"]', 0)]
    assert "Nature cleared (--clean-slate): procedures/ held 0 procedure(s); skill-nature/ cleared; recorded in the Ship's Archive." in (
        capsys.readouterr().out
    )

    only_procedures = tmp_path / "procedures-only"  # and the other way round: the line names the ledger only when there was one
    only_procedures.mkdir()
    other = _data_dir(only_procedures)
    _nature(other)
    assert _reset(monkeypatch, _config(only_procedures), other, clean_slate=True) == 0
    out = capsys.readouterr().out
    assert "Nature cleared (--clean-slate): procedures/ held 4 procedure(s); recorded in the Ship's Archive." in out
    assert "skill-nature/ cleared" not in out
    assert _rows(_archive_db(only_procedures), "SELECT cleared FROM nature_clearances") == [('["procedures/"]',)]


@pytest.mark.parametrize("full", [False, True], ids=["tier2", "tier3"])
def test_a_clean_slate_touches_nothing_but_nature(full: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = _data_dir(tmp_path)
    _nature(data_dir)
    _seed_ledger(data_dir)
    for name in _KEPT_STORES:
        (data_dir / name).write_bytes(name.encode("utf-8"))
    (data_dir / "archives").mkdir()
    (data_dir / "archives" / "ward_room_2026-01-01_000000.db").write_bytes(b"an older backup")
    captain = tmp_path / "captain" / "system.yaml"
    captain.parent.mkdir()
    captain.write_text("archive:\n  enabled: true\n", encoding="utf-8")
    config = _config(tmp_path)
    asyncio.run(_an_earlier_entry(tmp_path))
    before = _tree(data_dir)
    assert any(path.startswith("skill-nature/") for path in before)  # premise: the ledger is in what is compared

    assert _reset(monkeypatch, config, data_dir, full=full, clean_slate=True) == 0

    deleted = {"events.db", "trust.db", "ontology/instance_id"} | ({"ward_room.db"} if full else set())
    after = {
        path: content for path, content in _tree(data_dir).items()
        if path != "probos.pid.lock" and not (path.startswith("archives/ward_room_") and path not in before)
    }
    assert after == {
        path: content for path, content in before.items()
        if path not in deleted and not path.startswith(("procedures/", "skill-nature/"))
    }
    assert captain.read_text(encoding="utf-8") == "archive:\n  enabled: true\n"
    assert _tree(tmp_path / "knowledge") == {}


def test_an_interrupted_skill_nature_clear_is_finished_by_running_it_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = _data_dir(tmp_path)
    _nature(data_dir)
    ledger = _seed_ledger(data_dir)
    config = _config(tmp_path)
    real_rmtree = cli.shutil.rmtree
    calls: list[str] = []

    def _fails_the_second(path: Any, *args: Any, **kwargs: Any) -> None:
        calls.append(Path(path).name)
        if len(calls) == 2:  # the proven-skill ledger: part of it went before the failure
            ledger.unlink()
            raise PermissionError(13, "The process cannot access the file because it is being used by another process")
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(cli.shutil, "rmtree", _fails_the_second)

    assert _reset(monkeypatch, config, data_dir, clean_slate=True) == 1
    out = capsys.readouterr().out
    assert "did not finish" in out and "Run the same command again" in out
    assert calls == ["procedures", SKILL_NATURE_DIR]
    assert not (data_dir / "procedures").exists() and (data_dir / SKILL_NATURE_DIR).is_dir()  # the first finished; the second did not
    assert (data_dir / "trust.db").is_file() and (data_dir / "ontology" / "instance_id").is_file()  # the tier loop never ran
    assert _rows(_archive_db(tmp_path), "SELECT cleared, procedure_count FROM nature_clearances") == [('["procedures/", "skill-nature/"]', 4)]
    assert _rows(_archive_db(tmp_path), "SELECT COUNT(*) FROM generations") == [(0,)]  # recorded first, and not closed yet

    assert _reset(monkeypatch, config, data_dir, clean_slate=True) == 0  # the same command finishes it
    assert not (data_dir / SKILL_NATURE_DIR).exists() and not (data_dir / "trust.db").exists()
    assert _rows(_archive_db(tmp_path), "SELECT cleared, procedure_count FROM nature_clearances ORDER BY id") == [
        ('["procedures/", "skill-nature/"]', 4), ('["skill-nature/"]', 0),
    ]
    assert _rows(_archive_db(tmp_path), "SELECT timeline_id, reset_tier, outcome FROM generations") == [(_SHIP, 2, "promoted")]


def _odd_skill_nature(shape: str, data_dir: Path, tmp_path: Path) -> Path:
    """At ``{data_dir}/skill-nature``: a junction to a sibling's real ledger directory, or a file. Returns what must survive."""
    if shape == "junction":
        sibling = tmp_path / "sibling"
        sibling.mkdir()
        _seed_ledger(sibling)
        _link_dir(data_dir / SKILL_NATURE_DIR, sibling / SKILL_NATURE_DIR)
        return sibling
    (data_dir / SKILL_NATURE_DIR).write_bytes(b"not the proven-skill ledger")
    return data_dir / SKILL_NATURE_DIR


@pytest.mark.parametrize("shape", ["junction", "file"])
def test_clean_slate_refuses_link_or_file_at_skill_nature(
    shape: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = _data_dir(tmp_path)
    _nature(data_dir)  # a real procedure store beside it, first in line: it is refused with it and left whole
    config = _config(tmp_path)
    asyncio.run(_an_earlier_entry(tmp_path))
    archive_before = _archive_state(tmp_path)
    target = _odd_skill_nature(shape, data_dir, tmp_path)
    before, procedures_before = _kept(target), _tree(data_dir / "procedures")
    refusal = (
        "is a link; --clean-slate clears only the data directory's own." if shape == "junction"
        else "is not the proven-skill ledger's directory; nothing was cleared."
    )

    assert _reset(monkeypatch, config, data_dir, clean_slate=True) == 1  # the preflight: nothing archived, described, recorded or closed
    assert refusal in " ".join(capsys.readouterr().out.split())
    assert _archive_state(tmp_path) == archive_before
    assert _kept(target) == before and _tree(data_dir / "procedures") == procedures_before
    assert (data_dir / "trust.db").is_file() and (data_dir / "ontology" / "instance_id").is_file()

    # asked again where it deletes: a change between the two is refused before the marker, and nothing is deleted
    assert cli._clear_nature(config, 2, data_dir, Console(file=io.StringIO(), width=200)) is False
    assert _archive_state(tmp_path) == archive_before
    assert _kept(target) == before and _tree(data_dir / "procedures") == procedures_before

    sized: list[Path] = []
    real_size = cli._get_file_size

    def _measured(path: Path) -> str:
        sized.append(path)
        return real_size(path)

    monkeypatch.setattr(cli, "_get_file_size", _measured)
    assert _reset(monkeypatch, config, data_dir, dry_run=True, clean_slate=True) == 0  # the dry run says it would refuse
    out = " ".join(capsys.readouterr().out.split())
    assert "This reset would refuse" in out and refusal in out
    assert sized == []  # and sizes nothing: no tier table is built over a refused node
    assert _kept(target) == before and _archive_state(tmp_path) == archive_before


def test_the_nature_directories_are_the_two_in_clearing_order() -> None:
    assert cli._NATURE_DIRS == ("procedures", SKILL_NATURE_DIR)  # the procedure store first: it is deleted first and its problem is named first
    assert set(cli._NATURE_NOUNS) == set(cli._NATURE_DIRS)  # each has the words its refusal uses


@pytest.mark.parametrize("shape", ["file", "junction"])
def test_the_first_nature_problem_is_the_one_named(shape: str, tmp_path: Path) -> None:
    """Both directories refused at once, with different problems: the procedure store's is the answer, in AD-1341 S6's own words; the
    proven-skill ledger's is the answer when it alone is refused."""
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    texts = {
        "file": "is not {noun} directory; nothing was cleared.",
        "junction": "is a link; --clean-slate clears only the data directory's own.",
    }

    def make(path: Path, kind: str) -> None:
        if kind == "file":
            path.write_bytes(b"not a directory")
        else:
            _link_dir(path, elsewhere)

    def refusal(path: Path, kind: str, noun: str) -> str:
        return f"{path} " + texts[kind].format(noun=noun)

    other = "junction" if shape == "file" else "file"
    both = tmp_path / "both"
    both.mkdir()
    make(both / "procedures", shape)
    make(both / SKILL_NATURE_DIR, other)
    assert cli._nature_dir_problem(both) == refusal(both / "procedures", shape, "the procedure store's")  # two problems: the first, not the last

    only = tmp_path / "only"
    only.mkdir()
    make(only / SKILL_NATURE_DIR, shape)
    assert cli._nature_dir_problem(only) == refusal(only / SKILL_NATURE_DIR, shape, "the proven-skill ledger's")
    assert cli._nature_dir_problem(tmp_path / "nowhere") == ""  # nothing there: nothing to refuse


@pytest.mark.parametrize(
    "flags", [{"clean_slate": True}, {"clean_slate": True, "full": True}, {}], ids=["tier2", "tier3", "flag-off"],
)
def test_an_archive_inside_skill_nature_refuses_a_clean_slate(
    flags: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """``--clean-slate`` deletes ``skill-nature/``, so an archive there is inside what the reset deletes, at either tier and in the dry
    run; without the flag ``skill-nature/`` is kept, and the archive in it."""
    data_dir = _data_dir(tmp_path)
    _nature(data_dir)
    archive = data_dir / SKILL_NATURE_DIR / "archive" / "archive.db"
    archive.parent.mkdir(parents=True)
    (tmp_path / "knowledge").mkdir()
    config = SystemConfig(
        knowledge=KnowledgeConfig(repo_path=str(tmp_path / "knowledge")),
        archive=ArchiveConfig(enabled=True, db_path=str(archive)),
    )
    asyncio.run(_an_earlier_entry(tmp_path, archive))

    if flags:
        assert _reset(monkeypatch, config, data_dir, dry_run=True, **flags) == 1  # the dry run refuses too
        before = _tree(data_dir / SKILL_NATURE_DIR)
        assert _reset(monkeypatch, config, data_dir, **flags) == 1
        assert "the Ship's Archive is inside what this reset deletes" in capsys.readouterr().out
        assert _tree(data_dir / SKILL_NATURE_DIR) == before and (data_dir / "trust.db").is_file()
        assert (data_dir / PROCEDURES_DB).is_file()  # nothing was cleared: not the procedure store either
    else:
        assert _reset(monkeypatch, config, data_dir) == 0
    assert ("ship-did-earlier-0000",) in _rows(archive, "SELECT timeline_id FROM archive")


def test_the_confirmation_and_dry_run_state_the_proven_skill_loss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = _data_dir(tmp_path)
    _nature(data_dir)
    ledger = _seed_ledger(data_dir)
    config = _config(tmp_path)
    loss = "Proven skills (the nature ledger): a successor will not inherit them"
    kept = "Proven skills: nature, kept by design; a successor re-learns her proven level on her first pass"
    sized: list[Path] = []
    real_size = cli._get_file_size

    def _measured(path: Path) -> str:
        sized.append(path)
        return real_size(path)

    monkeypatch.setattr(cli, "_get_file_size", _measured)

    assert _reset(monkeypatch, config, data_dir, dry_run=True, clean_slate=True) == 0
    out = capsys.readouterr().out
    assert "Nature (--clean-slate)" in out and loss in out and kept not in out
    assert data_dir / SKILL_NATURE_DIR in sized  # premise: the dry run sizes the directory it says it would clear

    assert _reset(monkeypatch, config, data_dir, dry_run=True) == 0
    out = capsys.readouterr().out
    assert kept in out and loss not in out and "Nature (--clean-slate)" not in out

    monkeypatch.setattr("builtins.input", lambda _prompt: "n")  # the confirmation, declined
    assert _reset(monkeypatch, config, data_dir, yes=False, clean_slate=True) == 0
    out = capsys.readouterr().out
    assert "Nature (--clean-slate)" in out and loss in out and kept not in out
    assert _reset(monkeypatch, config, data_dir, yes=False) == 0
    out = capsys.readouterr().out
    assert kept in out and loss not in out
    assert ledger.is_file() and (data_dir / PROCEDURES_DB).is_file() and not _archive_db(tmp_path).exists()  # nothing deleted or recorded

    before = ledger.read_bytes()
    assert _reset(monkeypatch, config, data_dir) == 0  # a reset without the flag keeps it, and its summary says so
    assert "Nature kept: procedures/ (Cognitive JIT procedures), skill-nature/ (proven skills)" in capsys.readouterr().out
    assert ledger.read_bytes() == before


def test_the_clean_slate_help_names_the_proven_skill_ledger(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """The flag's own help is the operator's first statement of what ``--clean-slate`` clears: it names both of nature's stores."""
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)  # no repository .env into the worker
    monkeypatch.setenv("COLUMNS", "500")  # argparse wraps to the terminal's width, and a break inside "proven-skill" would split the phrase
    monkeypatch.setenv("NO_COLOR", "1")  # a newer argparse colours its help when colour is forced, and an escape code would split a phrase too
    monkeypatch.setattr("sys.argv", ["probos", "reset", "--help"])

    with pytest.raises(SystemExit) as exited:
        cli.main()

    assert exited.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    anchor = "--clean-slate AD-1341 S6:"  # the flag's line in the options list; the usage line only has "[--clean-slate]"
    assert anchor in out, out
    flag_help = out.split(anchor, 1)[1]
    assert "the Cognitive JIT procedure store" in flag_help
    assert "the proven-skill ledger" in flag_help


# --------------------------------------------------------------------------- #
# L6b2: a complete by-ear pass writes nature; a successor is commissioned from it and her first pass restores it (D23, P19)
# --------------------------------------------------------------------------- #
# Real components on ``tmp_path``: the skill registry, skill service, qualification store, harness and bridge (L6a's ``start_parts``), the
# real ledger, the real chain, ``_wire_lessons``, the real tier-2 and ``--clean-slate`` resets and, over the lesson service, the S2a ``world``.
# A closed lesson is handed to the chain as a plain dict (``a_lesson``): the input domain of the writer.
SUCCESSOR_TIMELINE = "vessel-instance-successor"


def _lesson_id(number: int) -> str:
    return f"lesson-20261202T12{number:02d}00Z-{number:08x}"


def _record(number: int, *, timeline: str = TIMELINE, agent: str = AGENT, specs: tuple[str, ...] = ("ok", "ok", "ok"), **fields: Any) -> dict[str, Any]:
    """A closed lesson as the lesson service hands it over, with the callsign and agent type a nature row is built from."""
    return a_lesson(
        list(specs), lesson_id=_lesson_id(number), timeline_id=timeline, agent_id=agent, agent_type="counselor", callsign="Ezri", **fields
    )


async def _parts_with(path: Path, **parts: Any) -> Parts:
    """The registrations ``_wire_lessons`` makes, over a fresh ``skills.db`` and qualification store in ``path``; ``harness_cls``,
    ``bridge_cls`` and ``test`` replace a part."""
    test = parts.pop("test", None)
    path.mkdir(parents=True, exist_ok=True)
    made = await start_parts(path, **parts)
    await made.registry.register_skill(VIOLIN_BY_EAR)
    made.harness.register_test(ViolinByEarQualification() if test is None else test)
    made.bridge.register_mapping(NAME, SKILL)
    return made


class _Started:
    def __init__(self, root: Path) -> None:
        self.root, self.running = root, []

    async def __call__(self, name: str = "parts", **parts: Any) -> Parts:
        made = await _parts_with(self.root / name, **parts)
        self.running.append(made)
        return made

    async def stop(self, made: Parts) -> None:
        self.running.remove(made)
        await stop_parts(made)


@pytest.fixture
async def started(tmp_path: Path) -> Any:
    """``await started("name")``: parts over a fresh ``skills.db`` in ``tmp_path / name``, stopped at the end (``started.stop`` earlier)."""
    holder = _Started(tmp_path)
    yield holder
    for made in list(holder.running):
        await stop_parts(made)


def _ledger(data_dir: Path) -> SkillNatureLedger:
    data_dir.mkdir(parents=True, exist_ok=True)
    return SkillNatureLedger(data_dir / SKILL_NATURE_DIR / LEDGER_FILE)


def _chain(made: Parts, ledger: SkillNatureLedger | None, timeline: str = TIMELINE) -> ViolinSkillChain:
    return made.chain(nature=ledger, timeline=lambda: timeline)


async def _closing(chain: ViolinSkillChain, number: int, **record: Any) -> dict[str, Any]:
    """The lesson opens (a no-op once she holds the skill) and closes passed: the answer the lesson record keeps."""
    lesson = _record(number, **record)
    await chain.opened(lesson)
    answer = await chain.closed(lesson)
    assert answer is not None
    return answer


def _slot_row(
    row_id: str,
    slot: str,
    *,
    level: int = 4,
    timeline: str = "timeline-a",
    agent_type: str = "counselor",
    model: Any = None,
    proven: dict[str, Any] | None = None,
    **changes: Any,
) -> NatureRow:
    """A valid row for ``slot`` proven at ``level`` in ``timeline``; ``proven`` replaces keys of its ``proven`` mapping (the defaults are
    ``_row``'s, which a lesson of ``_record`` happens to share in part)."""
    held = {**_row(row_id).proven, "agent_id": slot, "timeline_id": timeline, **(proven or {})}
    return _row(row_id, slot_id=slot, agent_type=agent_type, proficiency=level, model=model, proven=held, **changes)


def _loud(caplog: pytest.LogCaptureFixture, logger: str = SKILL_LOG) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == logger and r.levelno >= logging.WARNING]


async def _history(made: Parts, agent: str = AGENT) -> list[tuple[Any, ...]]:
    held = await skill_record(made.skills, agent)
    assert held is not None
    return [(entry["level"], entry["source"], entry["notes"]) for entry in held.assessment_history]


async def _booted(made: Parts, tmp_path: Path, *, timeline: Any = SUCCESSOR_TIMELINE, agents: dict[str, str] | None = None) -> SimpleNamespace:
    """The runtime ``_wire_lessons`` reads (L6a's ``_runtime_of``, data directory ``tmp_path / "data"``) with a vessel on ``timeline`` (its
    instance id read raises when ``timeline`` is an exception) and, when ``agents`` is given, an agent registry that holds those agents
    (slot to agent type)."""
    runtime = _runtime_of(made, tmp_path)

    def identity() -> SimpleNamespace:
        if isinstance(timeline, Exception):
            raise timeline
        return SimpleNamespace(instance_id=timeline)

    runtime.ontology = SimpleNamespace(get_vessel_identity=identity)
    if agents is not None:
        runtime.registry = AgentRegistry()
        for slot, agent_type in agents.items():
            await runtime.registry.register(SimpleNamespace(id=slot, agent_type=agent_type, pool=agent_type, capabilities=[]))
    return runtime


async def _predecessor(made: Parts, ledger: SkillNatureLedger, *, passes: int = 3, timeline: str = TIMELINE, agent: str = AGENT) -> NatureRow:
    """``passes`` passed lessons in ``timeline`` (each is one level, from FOLLOW): the last row, proven at ``passes + 1``."""
    chain = _chain(made, ledger, timeline)
    for number in range(1, passes + 1):
        await _closing(chain, number, timeline=timeline, agent=agent)
    return (await ledger.rows())[-1]


# --- the writer ------------------------------------------------------------------------------------------------------------------ #
@pytest.mark.parametrize("case", ["failed", "inconclusive", "not_run", "bridge_raised", "no_record", "passed"])
async def test_row_written_only_on_a_complete_pass(case: str, tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture) -> None:
    faults = {"inconclusive": {"test": RaisingTest()}, "not_run": {"harness_cls": RaisingHarness}, "bridge_raised": {"bridge_cls": RaisingBridge}}
    made = await started(**faults.get(case, {}))
    ledger = _ledger(tmp_path / "data")
    chain, record = _chain(made, ledger), _record(1, specs=("ok", "ok", "bad") if case == "failed" else ("ok", "ok", "ok"))
    if case != "no_record":
        await chain.opened(record)
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        answer = await chain.closed(record)

    assert answer is not None and set(answer) == ANSWER_KEYS  # the answer gains no key
    expected = {  # (passed, error, level_after): the case is what it says
        "failed": (False, None, 1), "inconclusive": (False, "not_graded", 1), "not_run": (False, "not_run", 1),
        "bridge_raised": (True, "skill_not_updated", 1), "no_record": (True, None, None), "passed": (True, None, 2),
    }
    assert (answer["passed"], answer["error"], answer["level_after"]) == expected[case]
    path = tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE
    loud = [r.getMessage() for r in _loud(caplog)]
    if case != "passed":
        assert not path.parent.exists()  # no row, and not even the directory
        assert len(loud) == (1 if case in ("inconclusive", "not_run", "bridge_raised") else 0)  # the fault's own ERROR; nothing of the ledger
        return
    assert loud == []
    [row] = await ledger.rows()
    written = path.read_bytes()
    assert written.count(b"\n") == 1 and set(json.loads(written)) == {
        "format", "v", "row_id", "kind", "skill_id", "agent_type", "slot_id", "proficiency", "proven", "model", "supersedes",
    }
    assert ROW_ID_RE.fullmatch(row.row_id)
    assert (row.kind, row.skill_id, row.agent_type, row.slot_id, row.proficiency, row.model, row.supersedes) == (
        "proven", SKILL, "counselor", AGENT, 2, None, None,
    )
    assert row.proven == {
        "agent_id": AGENT, "callsign": "Ezri", "timeline_id": TIMELINE, "qualification": NAME, "score": 1.0, "lesson_id": _lesson_id(1),
        "take_ids": ["take-1", "take-2", "take-3"], "at": ENDED_AT,
    }
    assert row.proven["take_ids"] == answer["take_ids"] and row.proven["lesson_id"] == answer["lesson_id"]


async def test_second_pass_in_the_same_timeline_writes_proven_superseding_the_first(tmp_path: Path, started: Any) -> None:
    made = await started()
    ledger = _ledger(tmp_path / "data")
    chain = _chain(made, ledger)

    answers = [await _closing(chain, 1), await _closing(chain, 2, agent=OTHER_AGENT), await _closing(chain, 3), await _closing(chain, 4)]

    assert [(a["level_before"], a["level_after"]) for a in answers] == [(1, 2), (1, 2), (2, 3), (3, 4)]
    first, other, second, third = await ledger.rows()
    assert [(r.slot_id, r.kind, r.proficiency) for r in (first, other, second, third)] == [
        (AGENT, "proven", 2), (OTHER_AGENT, "proven", 2), (AGENT, "proven", 3), (AGENT, "proven", 4),
    ]
    assert (first.supersedes, other.supersedes) == (None, None)  # the other slot's first pass is its own lineage's first
    assert (second.supersedes, third.supersedes) == (first.row_id, second.row_id)  # this slot's latest row, not the file's last
    assert {first.row_id, other.row_id, second.row_id, third.row_id} == {r.row_id for r in await ledger.rows()} and len({first.row_id, other.row_id, second.row_id, third.row_id}) == 4
    assert await _history(made) == [(2, "qualification", f"Qualification test '{NAME}' score=1.00"), (3, "qualification", f"Qualification test '{NAME}' score=1.00"), (4, "qualification", f"Qualification test '{NAME}' score=1.00")]


# --- the reader, the successor and her first pass ------------------------------------------------------------------------------- #
async def test_successor_is_commissioned_at_follow(tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture, wired: Any) -> None:
    data = tmp_path / "data"
    first = await started("data")  # her skills.db is in the data directory the reset clears
    ledger = _ledger(data)
    proven = await _predecessor(first, ledger)  # three passes: proven at ENABLE
    await started.stop(first)
    assert proven.proficiency == 4
    written = (data / SKILL_NATURE_DIR / LEDGER_FILE).read_bytes()
    assert (data / "skills.db").is_file()  # premise: there is a skills.db for the reset to clear

    _run_reset(data, tmp_path)  # the real tier-2 reset: a new ship, a new crew

    assert not (data / "skills.db").exists() and (data / "qualification_results.db").is_file()  # premise: it cleared what its tier names
    assert (data / SKILL_NATURE_DIR / LEDGER_FILE).read_bytes() == written  # and nature is kept
    second = await started("data")
    assert await level_of(second.skills) is None  # premise: she holds nothing at this boot
    runtime = await _booted(second, tmp_path, agents={AGENT: "counselor"})
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
    shutdown_module._close_lessons(runtime)

    held = await skill_record(second.skills)
    assert held is not None and (held.proficiency, held.acquisition_source, held.exercise_count, held.assessment_history) == (
        ProficiencyLevel.FOLLOW, "commissioning", 0, [],
    )  # at FOLLOW, never at the row's level, and the source names nothing
    [said] = [r.getMessage() for r in caplog.records if r.name == SKILL_LOG and r.levelno == logging.INFO]
    for part in ("Ezri", AGENT, "FOLLOW", proven.row_id, "level 4", "restored by her first passed by-ear qualification"):
        assert part in said, said
    assert _loud(caplog) == []

    await second.skills.record_exercise(AGENT, SKILL)  # her record has moved on; a restart on the timeline she is in commissions nothing more
    moved = await whole_profile(second.skills)
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
    wired(runtime)
    assert await whole_profile(second.skills) == moved and [r for r in caplog.records if r.name == SKILL_LOG and r.levelno >= logging.INFO] == []


async def test_successor_first_pass_restores_proven_level_and_supersedes(tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture) -> None:
    ledger = _ledger(tmp_path / "data")
    pred, succ = await started("pred"), await started("succ")
    last = await _predecessor(pred, ledger)  # rows at 2, 3 and 4: the restore is to the last, not the first
    assert last.proficiency == 4 and last.proven["timeline_id"] == TIMELINE
    assert await commission_from_nature(
        nature=ledger, skills=succ.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "counselor"
    ) == (AGENT,)
    assert await level_of(succ.skills) == 1  # premise: FOLLOW
    chain = _chain(succ, ledger, SUCCESSOR_TIMELINE)

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        answer = await chain.closed(_record(10, timeline=SUCCESSOR_TIMELINE))

    assert answer is not None and set(answer) == ANSWER_KEYS
    assert (answer["passed"], answer["level_before"], answer["level_after"], answer["error"]) == (True, 1, 4, None)  # the restored level
    held = await skill_record(succ.skills)
    assert held is not None and held.proficiency is ProficiencyLevel.ENABLE and held.acquisition_source == "commissioning"
    assert await _history(succ) == [  # the bridge's one level, then the restore: each as a qualification, naming no inheritance
        (2, "qualification", f"Qualification test '{NAME}' score=1.00"), (4, "qualification", f"Qualification test '{NAME}' passed"),
    ]
    *_, before, restored = await ledger.rows()
    assert before == last
    assert (restored.kind, restored.proficiency, restored.supersedes, restored.model) == ("requalified", 4, last.row_id, None)
    assert (restored.slot_id, restored.agent_type, restored.proven["timeline_id"], restored.proven["lesson_id"]) == (
        AGENT, "counselor", SUCCESSOR_TIMELINE, _lesson_id(10),
    )
    assert _loud(caplog) == []

    second = await chain.closed(_record(11, timeline=SUCCESSOR_TIMELINE))  # her second pass is an ordinary one
    assert second is not None and (second["level_before"], second["level_after"]) == (4, 5)
    final = (await ledger.rows())[-1]
    assert (final.kind, final.proficiency, final.supersedes) == ("proven", 5, restored.row_id)
    assert len(await _history(succ)) == 3  # one more entry: the bridge's; nothing was restored


@pytest.mark.parametrize("follows", ["other_timeline", "same_timeline"])
async def test_the_row_is_written_from_her_own_pass_and_none_of_it_from_the_row_it_follows(
    follows: str, tmp_path: Path, started: Any
) -> None:
    """The row she follows is seeded to differ from her own pass in every field her row is built from (the other tests' predecessor and
    successor lessons share their take ids, their time and their score, so a field copied from the wrong row would not show there).
    Another timeline is an inherited level: a ``requalified`` row and her level restored. The same timeline is an ordinary pass: a
    ``proven`` row."""
    inherited = follows == "other_timeline"
    ledger, succ = _ledger(tmp_path / "data"), await started("succ")
    seeded = _slot_row(
        _ID_1,
        AGENT,
        level=5,
        timeline="timeline-old" if inherited else SUCCESSOR_TIMELINE,
        agent_type="security_officer",
        model={"provider": "anthropic", "name": "claude-x"},
        kind="proven" if inherited else "requalified",
        proven={
            "callsign": "Worf",
            "qualification": "violin_by_ear_twinkle_0",
            "score": 0.9,
            "lesson_id": "lesson-20250101T000000Z-0badc0de",
            "take_ids": ["old-1", "old-2", "old-3"],
            "at": "2025-01-01T00:00:00+00:00",
        },
    )
    await ledger.append(seeded)
    record, chain = _record(10, timeline=SUCCESSOR_TIMELINE), _chain(succ, ledger, SUCCESSOR_TIMELINE)
    assert await commission_from_nature(
        nature=ledger, skills=succ.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "security_officer"
    ) == ((AGENT,) if inherited else ())
    await chain.opened(record)  # by mentoring when the same timeline commissioned no one: she is at FOLLOW either way

    answer = await chain.closed(record)

    assert answer is not None and (answer["passed"], answer["level_before"], answer["level_after"], answer["error"]) == (
        True, 1, 5 if inherited else 2, None,
    )
    kind = "requalified" if inherited else "proven"
    expected = {  # everything her row's ``proven`` holds, from her own lesson and answer
        "agent_id": AGENT, "callsign": record["callsign"], "timeline_id": answer["timeline_id"], "qualification": NAME,
        "score": answer["score"], "lesson_id": answer["lesson_id"], "take_ids": answer["take_ids"], "at": answer["at"],
    }
    # premise: the seeded row differs from her pass in every field, bar the slot and, for the same timeline, the timeline
    assert {key for key, value in expected.items() if seeded.proven[key] == value} == {"agent_id"} | (set() if inherited else {"timeline_id"})
    assert seeded.agent_type != record["agent_type"] and seeded.kind != kind and seeded.model is not None
    assert (seeded.proficiency != answer["level_after"]) == (not inherited)  # her level is the restored one, or the bridge's own

    first, written = await ledger.rows()
    assert first == seeded  # the ledger only grew
    assert ROW_ID_RE.fullmatch(written.row_id) and written.row_id != seeded.row_id
    assert (written.kind, written.skill_id, written.agent_type, written.slot_id, written.proficiency, written.model, written.supersedes) == (
        kind, SKILL, record["agent_type"], AGENT, answer["level_after"], None, seeded.row_id,
    )
    assert written.proven == expected


@pytest.mark.parametrize("seen, level_after", [(1, 3), (2, 3), (3, 4), (4, 5)], ids=["below", "equal", "above", "far_above"])
async def test_successor_who_outgrew_keeps_her_level(seen: int, level_after: int, tmp_path: Path, started: Any) -> None:
    """The row proved level 3. A successor at ``seen`` is moved one level by the bridge: restored to 3 only when that leaves her below it."""
    ledger = _ledger(tmp_path / "data")
    pred, succ = await started("pred"), await started("succ")
    last = await _predecessor(pred, ledger, passes=2)
    assert last.proficiency == 3
    await commission_from_nature(nature=ledger, skills=succ.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "counselor")
    if seen > 1:
        await succ.skills.update_proficiency(AGENT, SKILL, ProficiencyLevel(seen), source="mentoring", notes="seeded")
    answer = await _closing(_chain(succ, ledger, SUCCESSOR_TIMELINE), 10, timeline=SUCCESSOR_TIMELINE)

    assert (answer["level_before"], answer["level_after"], answer["error"]) == (seen, level_after, None)
    assert await level_of(succ.skills) == level_after
    restores = [entry for entry in await _history(succ) if entry[2].endswith(" passed")]
    assert len(restores) == (1 if seen == 1 else 0)  # equal and above: no update beyond the bridge's own
    row = (await ledger.rows())[-1]
    assert (row.kind, row.proficiency, row.supersedes) == ("requalified", level_after, last.row_id)  # inherited either way: it supersedes the row


async def test_null_model_requalifies(tmp_path: Path, started: Any) -> None:
    ledger = _ledger(tmp_path / "data")
    made = await started()
    model = {"provider": "anthropic", "name": "claude-x"}
    await ledger.append(_slot_row(_ID_1, AGENT, level=5, model=model))  # a row that names the model she ran on

    assert await commission_from_nature(
        nature=ledger, skills=made.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "counselor"
    ) == (AGENT,)

    assert await level_of(made.skills) == 1  # no model is read, so a model is no reason to keep the level: FOLLOW
    answer = await _closing(_chain(made, ledger, SUCCESSOR_TIMELINE), 10, timeline=SUCCESSOR_TIMELINE)
    assert (answer["level_before"], answer["level_after"]) == (1, 5)  # and her first pass restores it
    seeded, written = await ledger.rows()
    assert seeded.model == model and (written.kind, written.proficiency, written.supersedes, written.model) == ("requalified", 5, seeded.row_id, None)


async def test_same_timeline_never_inherits(tmp_path: Path, started: Any) -> None:
    ledger = _ledger(tmp_path / "data")
    pred, fresh, control = await started("pred"), await started("fresh"), await started("control")
    last = await _predecessor(pred, ledger, passes=2)  # proven at 3 in TIMELINE
    assert last.proficiency == 3

    # her skills.db is cleared but the vessel is the same one: nothing is commissioned
    assert await commission_from_nature(nature=ledger, skills=fresh.skills, timeline_id=TIMELINE, agent_type_of=lambda slot: "counselor") == ()
    assert await level_of(fresh.skills) is None
    # premise: it is the timeline alone that keeps her out: on another one the same call commissions a fresh set of parts
    assert await commission_from_nature(
        nature=ledger, skills=control.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "counselor"
    ) == (AGENT,)

    answer = await _closing(_chain(fresh, ledger), 10)  # her lesson on that timeline: the skill by mentoring, then a pass
    assert (answer["level_before"], answer["level_after"], answer["error"]) == (1, 2, None)  # no restore to 3
    assert await _history(fresh) == [(2, "qualification", f"Qualification test '{NAME}' score=1.00")]
    row = (await ledger.rows())[-1]
    assert (row.kind, row.proficiency, row.supersedes) == ("proven", 2, last.row_id)  # a proven row that supersedes the row of its own timeline


async def test_existing_record_never_overwritten(
    tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = _ledger(tmp_path / "data")
    await ledger.append(_slot_row(_ID_1, AGENT, level=5))
    kept, empty = await started("kept"), await started("empty")
    await kept.skills.acquire_skill(AGENT, SKILL, source="mentoring", proficiency=ProficiencyLevel.ASSIST)
    for _ in range(3):
        await kept.skills.record_exercise(AGENT, SKILL)
    await kept.skills.update_proficiency(AGENT, SKILL, ProficiencyLevel.APPLY, source="qualification", notes="an earlier pass")
    before = await whole_profile(kept.skills)
    held = await skill_record(kept.skills)
    assert held is not None and (held.proficiency, held.exercise_count, held.acquisition_source) == (ProficiencyLevel.APPLY, 3, "mentoring")  # premise

    assert await commission_from_nature(nature=ledger, skills=kept.skills, timeline_id="timeline-b", agent_type_of=lambda slot: "counselor") == ()

    assert await whole_profile(kept.skills) == before  # level, count, source and history, all kept: ``acquire_skill`` would have reset them
    await kept.skills.suspend_skill(AGENT, SKILL, True)  # a suspended record is a record too
    suspended = await whole_profile(kept.skills)
    assert await commission_from_nature(nature=ledger, skills=kept.skills, timeline_id="timeline-b", agent_type_of=lambda slot: "counselor") == ()
    assert await whole_profile(kept.skills) == suspended

    asked: list[Any] = []

    async def unreadable(agent_id: str) -> Any:
        asked.append(("get_profile", agent_id))
        raise RuntimeError(SENTINEL)

    real_acquire = empty.skills.acquire_skill

    async def noting_acquire(*args: Any, **kwargs: Any) -> Any:
        asked.append(("acquire_skill", args))
        return await real_acquire(*args, **kwargs)

    monkeypatch.setattr(empty.skills, "get_profile", unreadable)
    monkeypatch.setattr(empty.skills, "acquire_skill", noting_acquire)
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        assert await commission_from_nature(nature=ledger, skills=empty.skills, timeline_id="timeline-b", agent_type_of=lambda slot: "counselor") == ()

    assert asked == [("get_profile", AGENT)]  # her profile was asked for, and with it unread nothing was acquired blind
    [warning] = _loud(caplog)
    assert warning.levelno == logging.WARNING and AGENT in warning.getMessage() and SENTINEL not in warning.getMessage()
    monkeypatch.undo()
    assert await whole_profile(empty.skills) == []  # and she holds nothing


@pytest.mark.parametrize("registry", ["none", "unknown_slot", "other_type", "right_type"])
async def test_commission_needs_the_live_agent_of_the_rows_type(registry: str, tmp_path: Path, started: Any, wired: Any) -> None:
    ledger = _ledger(tmp_path / "data")
    await ledger.append(_slot_row(_ID_1, AGENT))  # a counselor's row
    made = await started()
    agents = {"none": None, "unknown_slot": {OTHER_AGENT: "counselor"}, "other_type": {AGENT: "security_officer"}, "right_type": {AGENT: "counselor"}}
    runtime = await _booted(made, tmp_path, agents=agents[registry])
    assert (getattr(runtime, "registry", None) is None) == (registry == "none")  # premise: the runtime has the registry it should

    assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
    wired(runtime)

    held = await skill_record(made.skills)
    if registry == "right_type":
        assert held is not None and held.proficiency is ProficiencyLevel.FOLLOW and held.acquisition_source == "commissioning"
    else:
        assert held is None  # nothing is commissioned for a slot with no live agent of the row's type


@pytest.mark.parametrize("fails", ["agent_type_of", "get_profile", "acquire_skill"])
async def test_one_slots_failure_does_not_keep_the_next_slot_from_being_commissioned(
    fails: str, tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = "agent-a-0001", "agent-b-0002"
    ledger = _ledger(tmp_path / "data")
    await ledger.append(_slot_row(_ID_2, second))  # the file's order is not the slot order
    await ledger.append(_slot_row(_ID_1, first))
    made = await started()
    types = lambda slot: "counselor"  # noqa: E731
    if fails == "agent_type_of":
        def types(slot: str) -> str:
            if slot == first:
                raise RuntimeError(SENTINEL)
            return "counselor"
    else:
        real = getattr(made.skills, fails)

        async def failing(slot: str, *args: Any, **kwargs: Any) -> Any:
            if slot == first:
                raise RuntimeError(SENTINEL)
            return await real(slot, *args, **kwargs)

        monkeypatch.setattr(made.skills, fails, failing)

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        done = await commission_from_nature(nature=ledger, skills=made.skills, timeline_id="timeline-b", agent_type_of=types)

    assert done == (second,)  # the first slot failed; the second is commissioned all the same
    monkeypatch.undo()
    assert await level_of(made.skills, second) == 1 and await skill_record(made.skills, first) is None
    [warning] = _loud(caplog)
    assert warning.levelno == logging.WARNING and first in warning.getMessage() and second not in warning.getMessage()
    assert SENTINEL not in warning.getMessage()
    assert [r.getMessage() for r in caplog.records if r.name == SKILL_LOG and r.levelno == logging.INFO and second in r.getMessage()]  # and says so


async def test_slots_are_commissioned_in_slot_order_whatever_the_files_order(tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture) -> None:
    slots = ["agent-b-0002", "agent-c-0003", "agent-a-0001"]  # appended in this order: the file's order is not the slot order
    ledger = _ledger(tmp_path / "data")
    for number, slot in enumerate(slots, start=1):
        await ledger.append(_slot_row(f"nat-20261201T10000{number}Z-0000000{number}", slot, level=number + 1))
    made = await started()

    with caplog.at_level(logging.INFO, logger=SKILL_LOG):
        done = await commission_from_nature(nature=ledger, skills=made.skills, timeline_id="timeline-b", agent_type_of=lambda slot: "counselor")

    assert done == tuple(sorted(slots))
    said = [r.getMessage() for r in caplog.records if r.name == SKILL_LOG and r.levelno == logging.INFO]
    assert [next(slot for slot in sorted(slots) if slot in line) for line in said] == sorted(slots)  # and one line each, in that order
    assert [await level_of(made.skills, slot) for slot in sorted(slots)] == [1, 1, 1]


async def test_a_wiring_cancelled_in_the_commissioning_has_built_no_store(
    tmp_path: Path, started: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from probos.audio import recordings as recordings_module
    from probos.skills.violin import skill as skill_module

    built: list[Any] = []

    class _Counting(recordings_module.FilesystemRecordingStore):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            built.append(args)
            super().__init__(*args, **kwargs)

    async def cancelled(**kwargs: Any) -> Any:
        raise asyncio.CancelledError

    monkeypatch.setattr(recordings_module, "FilesystemRecordingStore", _Counting)
    monkeypatch.setattr(skill_module, "commission_from_nature", cancelled)
    runtime = await _booted(await started(), tmp_path)

    with pytest.raises(asyncio.CancelledError):
        await finalize_module._wire_lessons(runtime=runtime, config=runtime.config)

    assert built == [] and runtime.lessons is None and runtime.lesson_recordings is None  # the commissioning comes before the store, so none is left to close


# --- what she can read ------------------------------------------------------------------------------------------------------------ #
def _readable(*things: Any) -> str:
    return "\n".join(json.dumps(thing, default=repr, sort_keys=True) for thing in things).lower()


async def _noted_round(world: World, notes: list[Any]) -> None:
    """One whole round as ``played_round`` plays it, keeping what each of its four moves told the tool that made it."""
    for _ in range(2):
        ticket = await _ticket(world.service)
        notes.append(await _completed(world.service, ticket, _heard(ticket, "slurred")))
        ticket = await _play_ticket(world.service)
        made = await _a_take(world, "A4", "B4")
        notes.append((await _finish(world.service, ticket, made, _hosted(ticket)))[1])


def _with_nature(world: World, made: Parts, ledger: SkillNatureLedger) -> Rig:
    """The world's service rebuilt over the real chain with the ledger (``rigged`` takes no chain keywords), as the wiring gives it."""
    spy = Spy(made.chain(timeline=world.timeline, nature=ledger), world.order)
    world.parts["skills"] = spy
    world.service = LessonService(**world.parts)
    return Rig(world, made, spy, [])


async def _passed(rig: Rig, *, seed: int | None = None) -> str:
    """Three right attempts in three rounds, her level set to ``seed`` first when given, then the Captain's End: the lesson's id."""
    lesson_id = await lesson_with_rounds(rig.world, "ok", "ok", "ok")
    if seed is not None:
        await rig.parts.skills.update_proficiency(WORLD_AGENT, SKILL, ProficiencyLevel(seed), source="mentoring", notes="seeded")
    ended = await rig.world.service.end(lesson_id)
    assert isinstance(ended, dict) and ended["status"] == "closed"
    return lesson_id


async def test_inherited_level_not_announced_to_agent(world: World, tmp_path: Path, started: Any) -> None:
    ledger = _ledger(tmp_path / "data")
    pred, succ = await started("pred"), await started("succ")
    last = await _predecessor(pred, ledger, timeline=WORLD_EARLIER, agent=WORLD_AGENT)
    assert last.proficiency == 4
    assert await commission_from_nature(
        nature=ledger, skills=succ.skills, timeline_id=WORLD_TIMELINE, agent_type_of=lambda slot: "counselor"
    ) == (WORLD_AGENT,)
    world.timeline.value = WORLD_TIMELINE
    rig = _with_nature(world, succ, ledger)
    notes: list[Any] = []

    answer = await _start(world, retention_check=False)
    lesson_id = answer["lesson_id"]
    for _ in range(3):
        await _noted_round(world, notes)
    ended = await world.service.end(lesson_id)

    record = _read_lesson(world, lesson_id)
    assert record["summary"]["qualification"]["level_after"] == 4 and await level_of(succ.skills, WORLD_AGENT) == 4  # premise: it was restored
    *_, restored = await ledger.rows()
    assert (restored.kind, restored.supersedes) == ("requalified", last.row_id)
    held = await skill_record(succ.skills, WORLD_AGENT)
    assert held is not None and held.acquisition_source == "commissioning"
    assert {entry["source"] for entry in held.assessment_history} == {"qualification"}  # her record says qualification and commissioning only
    entries = list(world.records.entries.values())
    seen = _readable(answer, ended, record, entries, notes, await whole_profile(succ.skills, WORLD_AGENT))
    assert WORLD_TIMELINE.lower() in seen and "commissioning" in seen and len(notes) == 12 and entries  # premise: the places were read
    ids = [row.row_id for row in await ledger.rows()]
    for word in ("nature", "inherit", "requalif", "predecessor", WORLD_EARLIER, *ids):
        assert word.lower() not in seen, word


async def test_after_a_clean_slate_nothing_is_inherited(
    world: World, tmp_path: Path, started: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``tmp_path`` is the data directory: ``world``'s recording store is in it as ``lessons.recordings_dir`` puts it, and so are
    ``skills.db``, the qualification store and the ledger."""
    ledger = _ledger(tmp_path)
    pred = await started(".")
    world.timeline.value = WORLD_EARLIER
    earlier = await _passed(_with_nature(world, pred, ledger), seed=3)  # through the real service: proven at 4
    [proven] = await ledger.rows()
    assert proven.proficiency == 4 and (tmp_path / SKILL_NATURE_DIR / LEDGER_FILE).is_file()
    await started.stop(pred)
    (tmp_path / "ontology").mkdir()
    (tmp_path / "ontology" / "instance_id").write_text(f"{_SHIP}\n", encoding="utf-8")

    assert await asyncio.to_thread(_reset, monkeypatch, _config(tmp_path), tmp_path, clean_slate=True) == 0  # the real clean slate (it runs its own loop)

    assert not (tmp_path / SKILL_NATURE_DIR).exists() and not (tmp_path / "skills.db").exists()  # premise: it cleared nature and skills.db
    assert _read_lesson(world, earlier)["summary"]["qualification"]["passed"] is True  # lesson.json still holds the pass
    succ = await started(".")  # a new skills.db over the qualification store that survived
    stored = await succ.store.get_latest(WORLD_AGENT, NAME)
    assert stored is not None and stored.passed and stored.details["lesson_id"] == earlier  # which still holds it too
    world.timeline.value = WORLD_TIMELINE

    assert await commission_from_nature(
        nature=_ledger(tmp_path), skills=succ.skills, timeline_id=WORLD_TIMELINE, agent_type_of=lambda slot: "counselor"
    ) == ()
    assert await level_of(succ.skills, WORLD_AGENT) is None
    later = await _passed(_with_nature(world, succ, _ledger(tmp_path)))

    qualification = _read_lesson(world, later)["summary"]["qualification"]
    assert (qualification["level_before"], qualification["level_after"], qualification["error"]) == (1, 2, None)  # FOLLOW to ASSIST: no restore
    assert await level_of(succ.skills, WORLD_AGENT) == 2
    [fresh] = await _ledger(tmp_path).rows()
    assert (fresh.kind, fresh.proficiency, fresh.supersedes, fresh.proven["lesson_id"]) == ("proven", 2, None, later)


# --- degrading, and each step on its own --------------------------------------------------------------------------------------- #
async def test_an_unreadable_ledger_degrades(
    tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture, wired: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    # at wiring: the ledger's directory is a file, so the ledger cannot be read
    booting = await started("booting")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / SKILL_NATURE_DIR).write_bytes(b"not a directory")
    with pytest.raises(OSError):  # premise
        await SkillNatureLedger(tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE).rows()
    runtime = await _booted(booting, tmp_path, agents={AGENT: "counselor"})
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True  # lessons still wire
    wired(runtime)
    [warning] = _loud(caplog)
    assert warning.levelno == logging.WARNING and "could not be read" in warning.getMessage() and warning.exc_info is not None
    assert isinstance(runtime.lessons._beats._skills, ViolinSkillChain) and await whole_profile(booting.skills) == []  # nothing commissioned
    assert [r for r in caplog.records if r.name == WIRING and r.levelno >= logging.WARNING] == []

    # at ``latest``: one read fails and the next ones succeed (a flaky ledger is not an absent one)
    ledger = _ledger(tmp_path / "latest")
    pred, succ = await started("pred"), await started("succ")
    last = await _predecessor(pred, ledger)
    rows_before = await ledger.rows()

    class _Flaky(SkillNatureLedger):
        fails = 1

        async def latest(self, *, slot_id: str, skill_id: str) -> NatureRow | None:
            if self.fails:
                self.fails -= 1
                raise OSError(SENTINEL)
            return await super().latest(slot_id=slot_id, skill_id=skill_id)

    await commission_from_nature(nature=ledger, skills=succ.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "counselor")
    chain = _chain(succ, _Flaky(tmp_path / "latest" / SKILL_NATURE_DIR / LEDGER_FILE), SUCCESSOR_TIMELINE)
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        answer = await chain.closed(_record(10, timeline=SUCCESSOR_TIMELINE))
    assert answer is not None and (answer["passed"], answer["level_after"], answer["error"]) == (True, 2, None)  # her summary stands: the bridge's level
    [warning] = _loud(caplog)
    assert warning.levelno == logging.WARNING and _lesson_id(10) in warning.getMessage() and SENTINEL not in warning.getMessage()
    assert await ledger.rows() == rows_before and await level_of(succ.skills) == 2  # no row and no restore
    caplog.clear()
    again = await chain.closed(_record(11, timeline=SUCCESSOR_TIMELINE))  # the next pass reads the ledger and restores
    assert again is not None and (again["level_before"], again["level_after"], again["error"]) == (2, 4, None) and _loud(caplog) == []
    *_, restored = await ledger.rows()
    assert (restored.kind, restored.proficiency, restored.supersedes) == ("requalified", 4, last.row_id)

    # at ``append``: the sync that follows the write fails
    def _no_sync(descriptor: int) -> None:
        raise OSError(SENTINEL)

    monkeypatch.setattr(nature.os, "fsync", _no_sync)
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        third = await chain.closed(_record(12, timeline=SUCCESSOR_TIMELINE))
    monkeypatch.undo()
    assert third is not None and (third["level_before"], third["level_after"], third["error"]) == (4, 5, None) and await level_of(succ.skills) == 5
    [error] = _loud(caplog)
    assert error.levelno == logging.ERROR and _lesson_id(12) in error.getMessage() and AGENT in error.getMessage()
    assert SENTINEL not in error.getMessage()


@pytest.mark.parametrize("how", ["raises", "none"])
async def test_a_failed_restore_writes_no_row_and_says_so(
    how: str, tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = _ledger(tmp_path / "data")
    pred, succ = await started("pred"), await started("succ")
    await _predecessor(pred, ledger)
    await commission_from_nature(nature=ledger, skills=succ.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "counselor")
    restores: list[Any] = []
    real = succ.skills.update_proficiency

    async def update(*args: Any, **kwargs: Any) -> Any:
        if str(kwargs.get("notes", "")).endswith(" passed"):  # the restore's call; the bridge's own is the real one
            restores.append(args)
            if how == "raises":
                raise RuntimeError(SENTINEL)
            return None
        return await real(*args, **kwargs)

    monkeypatch.setattr(succ.skills, "update_proficiency", update)
    written = (tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE).read_bytes()

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        answer = await _chain(succ, ledger, SUCCESSOR_TIMELINE).closed(_record(10, timeline=SUCCESSOR_TIMELINE))  # never raises

    assert len(restores) == 1 and restores[0][:2] == (AGENT, SKILL)  # premise: the restore was tried, once, for her
    assert answer is not None and (answer["passed"], answer["level_before"], answer["level_after"], answer["error"]) == (
        True, 1, 2, "skill_not_updated",
    )  # the bridge's advancement stands, and the answer says her level was not updated
    assert (tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE).read_bytes() == written  # no row
    assert await level_of(succ.skills) == 2
    [error] = _loud(caplog)
    assert error.levelno == logging.ERROR and _lesson_id(10) in error.getMessage() and "skill_not_updated" in error.getMessage()
    assert SENTINEL not in error.getMessage()


@pytest.mark.parametrize("how", ["os_error", "refused_row", "missing_keys"])
async def test_a_ledger_that_cannot_append_still_returns_the_summary_and_the_advancement(
    how: str, tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture
) -> None:
    class _CannotAppend(SkillNatureLedger):
        async def append(self, row: NatureRow) -> None:
            raise OSError(SENTINEL)

    ledger = _ledger(tmp_path / "data")
    pred, succ = await started("pred"), await started("succ")
    last = await _predecessor(pred, ledger)
    await commission_from_nature(nature=ledger, skills=succ.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "counselor")
    record = _record(10, timeline=SUCCESSOR_TIMELINE)
    if how == "refused_row":
        record["callsign"] = ""  # a row the ledger will not accept: the real ledger's ValueError, with nothing written
    if how == "missing_keys":
        del record["callsign"], record["agent_type"]  # a record that never held what the row is built from
    chain = _chain(succ, _CannotAppend(tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE) if how == "os_error" else ledger, SUCCESSOR_TIMELINE)
    written = (tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE).read_bytes()

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        answer = await chain.closed(record)

    assert answer is not None and set(answer) == ANSWER_KEYS
    assert (answer["passed"], answer["level_before"], answer["level_after"], answer["error"]) == (True, 1, 4, None)  # the bridge's level and the restore
    assert await level_of(succ.skills) == 4  # and she holds it
    assert (tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE).read_bytes() == written and (await ledger.rows())[-1] == last  # no row
    [error] = _loud(caplog)
    assert error.levelno == logging.ERROR and _lesson_id(10) in error.getMessage() and AGENT in error.getMessage()
    assert SENTINEL not in error.getMessage()


async def test_the_writer_reads_the_snapshot_closed_made(tmp_path: Path, started: Any) -> None:
    class _TwoFaced(dict):
        """The first ``items()`` (the one read a snapshot makes of a ``dict``) is the record; every read after it says another callsign and type."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self.reads: list[str] = []

        def _face(self, key: str, value: Any) -> Any:
            return "SECOND-READ" if key in ("callsign", "agent_type") else value

        def items(self) -> Any:
            self.reads.append("items")
            return list(super().items()) if self.reads.count("items") == 1 else [(k, self._face(k, v)) for k, v in super().items()]

        def get(self, key: str, default: Any = None) -> Any:
            self.reads.append(f"get:{key}")
            return self._face(key, super().get(key, default))

        def __getitem__(self, key: str) -> Any:
            self.reads.append(f"item:{key}")
            return self._face(key, super().__getitem__(key))

    made = await started()
    ledger = _ledger(tmp_path / "data")
    chain, record = _chain(made, ledger), _TwoFaced(_record(1))
    await chain.opened(_record(1))

    answer = await chain.closed(record)

    assert answer is not None and answer["passed"] is True
    assert record.reads == ["items"]  # one read of the record, and the snapshot is all that was read after it
    [row] = await ledger.rows()
    assert (row.agent_type, row.proven["callsign"]) == ("counselor", "Ezri")  # what ``closed`` snapshotted, not what a later read says
    assert b"SECOND-READ" not in (tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE).read_bytes()


@pytest.mark.parametrize("at", ["latest", "restore", "append"])
async def test_a_cancelled_close_passes_the_cancellation_through_each_ledger_step(
    at: str, tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = _ledger(tmp_path / "data")
    pred, succ = await started("pred"), await started("succ")
    await _predecessor(pred, ledger)
    await commission_from_nature(nature=ledger, skills=succ.skills, timeline_id=SUCCESSOR_TIMELINE, agent_type_of=lambda slot: "counselor")
    gate, real = Gate(), succ.skills.update_proficiency
    if at == "restore":
        held = gate.holding(real)

        async def update(*args: Any, **kwargs: Any) -> Any:
            return await (held if str(kwargs.get("notes", "")).endswith(" passed") else real)(*args, **kwargs)

        monkeypatch.setattr(succ.skills, "update_proficiency", update)
    else:
        monkeypatch.setattr(ledger, at, gate.holding(getattr(ledger, at)))
    before = await SkillNatureLedger(tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE).rows()

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        await cancelled_while_held(gate, _chain(succ, ledger, SUCCESSOR_TIMELINE).closed(_record(10, timeline=SUCCESSOR_TIMELINE)))

    assert _loud(caplog) == []  # a cancellation is no fault
    assert await SkillNatureLedger(tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE).rows() == before  # and no row
    assert await level_of(succ.skills) == (4 if at == "append" else 2)  # what each step had done when it was cancelled


@pytest.mark.parametrize("at", ["rows", "get_profile", "acquire_skill"])
async def test_a_cancelled_commissioning_passes_the_cancellation_through_each_step(
    at: str, tmp_path: Path, started: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = _ledger(tmp_path / "data")
    await ledger.append(_slot_row(_ID_1, AGENT))
    made = await started()
    gate, target = Gate(), ledger if at == "rows" else made.skills
    monkeypatch.setattr(target, at, gate.holding(getattr(target, at)))

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        await cancelled_while_held(
            gate, commission_from_nature(nature=ledger, skills=made.skills, timeline_id="timeline-b", agent_type_of=lambda slot: "counselor")
        )

    assert _loud(caplog) == []
    monkeypatch.undo()
    assert await whole_profile(made.skills) == []  # and nothing was acquired


# --- the wiring ------------------------------------------------------------------------------------------------------------------- #
@pytest.mark.parametrize("how", ["all_parts", "service_only", "no_service"])
async def test_wiring_gives_the_chain_the_ledger_only_with_the_skill_service(
    how: str, tmp_path: Path, started: Any, wired: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[Path] = []
    reads: list[str] = []

    class _Watched(SkillNatureLedger):
        """The real ledger, which notes each construction and each read (a construction touches no file and says nothing)."""

        def __init__(self, path: Path) -> None:
            built.append(path)
            super().__init__(path)

        async def rows(self, *, skill_id: str | None = None) -> list[NatureRow]:
            reads.append("rows")
            return await super().rows(skill_id=skill_id)

        async def latest(self, *, slot_id: str, skill_id: str) -> NatureRow | None:
            reads.append("latest")
            return await super().latest(slot_id=slot_id, skill_id=skill_id)

    monkeypatch.setattr(nature, "SkillNatureLedger", _Watched)  # ``_wire_lessons`` imports the class when it runs
    made = await started()
    runtime = await _booted(made, tmp_path)  # a vessel with a timeline: the commissioning reads the ledger when there is a ledger
    if how == "service_only":
        del runtime.skill_registry, runtime.qualification_harness, runtime.qual_skill_bridge
    if how == "no_service":
        del runtime.skill_service

    with caplog.at_level(logging.DEBUG):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
    wired(runtime)

    chain = runtime.lessons._beats._skills
    ledger_path = tmp_path / "data" / SKILL_NATURE_DIR / LEDGER_FILE
    assert not ledger_path.parent.exists()  # the wiring writes nothing of the ledger's, and a read creates nothing
    if how == "no_service":
        assert chain is None and built == [] and reads == []  # no ledger is built and none is read
        assert [r for r in caplog.records if r.name in (SKILL_LOG, nature.logger.name)] == []  # and nothing is said of one
        loud = [r.getMessage() for r in caplog.records if r.name == WIRING and r.levelno >= logging.INFO]
        assert len(loud) == 2 and "registered for the violin skill" in loud[0] and "allowlisted for lessons" in loud[1]  # L6a's and S2a's lines only
    else:
        assert built == [ledger_path] and reads == ["rows"]  # one ledger, read once at the boot: the commissioning
        assert isinstance(chain, ViolinSkillChain) and isinstance(chain._nature, _Watched) and chain._nature._path == ledger_path


@pytest.mark.parametrize("timeline", [RuntimeError(SENTINEL), "unknown", ""], ids=["raises", "unknown", "empty"])
async def test_a_vessel_with_no_readable_timeline_commissions_nobody(
    timeline: Any, tmp_path: Path, started: Any, wired: Any, caplog: pytest.LogCaptureFixture
) -> None:
    ledger = _ledger(tmp_path / "data")
    await ledger.append(_slot_row(_ID_1, AGENT))
    made = await started()
    runtime = await _booted(made, tmp_path, timeline=timeline, agents={AGENT: "counselor"})

    with caplog.at_level(logging.DEBUG):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True  # lessons wire all the same
    wired(runtime)

    assert await level_of(made.skills) is None and isinstance(runtime.lessons._beats._skills, ViolinSkillChain)
    warnings = [r for r in caplog.records if r.name == WIRING and r.levelno == logging.WARNING]
    if isinstance(timeline, Exception):
        [warning] = warnings
        assert "instance id could not be read" in warning.getMessage() and warning.exc_info is not None and SENTINEL not in warning.getMessage()
    else:
        assert warnings == []
        assert [r for r in caplog.records if r.name == SKILL_LOG and r.levelno == logging.DEBUG and "no timeline" in r.getMessage()]  # the reader's say


# --- the whole vessel ------------------------------------------------------------------------------------------------------------- #
@TIMING
async def test_e2e_restart_across_timelines(lesson_vessel: Any, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    vessel = await lesson_vessel()
    data = vessel.data_dir
    data.mkdir(exist_ok=True)
    first, second = await _parts_with(data), None  # her skills.db is in the data directory, which the reset clears
    try:
        runtime = vessel.runtime
        runtime.skill_registry, runtime.skill_service = first.registry, first.skills
        runtime.qualification_harness, runtime.qual_skill_bridge = first.harness, first.bridge
        await vessel.restart()  # the boot on the first timeline: the chain is given the ledger
        assert isinstance(vessel.runtime.lessons._beats._skills, ViolinSkillChain) and vessel.runtime.lessons._beats._skills._nature is not None

        lesson_id = (await _route_start(vessel))["lesson_id"]
        agent = _lesson(vessel, lesson_id)["agent_id"]
        await first.skills.update_proficiency(agent, SKILL, ProficiencyLevel.APPLY, source="mentoring", notes="seeded")  # the pass is to ENABLE
        llm = LessonLLM(*round_steps(0), *round_steps(0), *round_steps(0))
        for _ in range(3):
            for words in CAPTAIN:
                await vessel.chat(llm, words)
        assert (await _action(vessel, lesson_id, "end"))["status"] == "closed"
        [proven] = await _ledger(data).rows()
        assert (proven.kind, proven.proficiency, proven.slot_id, proven.agent_type) == ("proven", 4, agent, "counselor")
        assert (proven.proven["timeline_id"], proven.proven["lesson_id"]) == (E2E_TIMELINE, lesson_id)

        # a new ship, a new crew: the real tier-2 reset clears skills.db and the vessel is on another timeline at its next boot
        await stop_parts(first)
        first = None
        _run_reset(data, tmp_path)
        assert not (data / "skills.db").exists() and (data / SKILL_NATURE_DIR / LEDGER_FILE).is_file()  # premise
        vessel.ontology.instance_id = "5c1d7e90-0000-4000-8000-0000000000b2"
        second = await _parts_with(data)
        runtime = vessel.runtime
        runtime.skill_registry, runtime.skill_service = second.registry, second.skills
        runtime.qualification_harness, runtime.qual_skill_bridge = second.harness, second.bridge
        with caplog.at_level(logging.INFO, logger=SKILL_LOG):
            await vessel.restart()

        held = await skill_record(second.skills, agent)
        assert held is not None and (held.proficiency, held.acquisition_source, held.exercise_count) == (ProficiencyLevel.FOLLOW, "commissioning", 0)
        assert [r for r in caplog.records if r.name == SKILL_LOG and r.levelno == logging.INFO and proven.row_id in r.getMessage()]  # the Captain's line

        answer = await _route_start(vessel)  # her first lesson on the new timeline
        later = answer["lesson_id"]
        llm = LessonLLM(*round_steps(0), *round_steps(0), *round_steps(0))
        for _ in range(3):
            for words in CAPTAIN:
                await vessel.chat(llm, words)
        assert (await _action(vessel, later, "end"))["status"] == "closed"

        held = await skill_record(second.skills, agent)
        assert held is not None and held.proficiency is ProficiencyLevel.ENABLE  # restored by her first pass
        record = _lesson(vessel, later)
        assert record["summary"]["qualification"]["level_after"] == 4 and record["summary"]["qualification"]["error"] is None
        *_, restored = await _ledger(data).rows()
        assert (restored.kind, restored.proficiency, restored.supersedes) == ("requalified", 4, proven.row_id)
        assert restored.proven["timeline_id"] == "5c1d7e90-0000-4000-8000-0000000000b2"
        entry = next(path for path in (vessel.records_root / "creative" / "Ezri").glob("music-lesson-*.md") if later[len("lesson-"):] in path.name)
        tools = [(call.result.output, call.result.error) for call in vessel.registry.calls]
        seen = _readable(answer, record, entry.read_text(encoding="utf-8"), tools, await whole_profile(second.skills, agent))
        assert tools and "commissioning" in seen  # premise: the places were read
        for word in ("nature", "inherit", "requalif", "predecessor", proven.row_id):
            assert word.lower() not in seen, word
    finally:
        for made in (first, second):
            if made is not None:
                await stop_parts(made)

