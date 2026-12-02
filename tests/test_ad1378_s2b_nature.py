"""AD-1378 S2b (#1935), L6b1: the skill nature ledger, and ``probos reset --clean-slate`` clearing it (D23, P19; contract section 13).

Real files on ``tmp_path`` throughout: the real ledger over a real data directory, and for the reset the real ``_cmd_reset`` over the real
archive (AD-1341 S6's helpers, imported). Three things are injected because the platform cannot do them on demand: a recorder on ``os.fsync``
(what a reader sees when the sync is asked for, and a gate that holds one worker inside its call), a spy on ``shutil.rmtree`` that reads the
archive at the moment a nature directory goes, and a marker or a deletion that fails. A link at the directory needs a junction (Windows) or
a symlink (POSIX); a host that cannot make one skips that case.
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
