"""AD-1375 (#1932) slice S1a: a restored conclusion keeps its vessel-active age, and the census of memory-age readers.

#2116 Part B, item B1: ``get_active_conclusions`` measured its 30-minute window on wall time, so a conclusion the
AD-573 restore kept after a stasis was left out of the sibling-conclusion block. The restored working memory now
keeps the clock the restore was given. ``docs/development/stasis-census.md`` classifies every line its search finds
under ``src/probos``; the last test fails when a file's matching lines and its rows differ.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.substrate.vessel_clock import VesselClock, active_age

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a fixed wall epoch, so every expected value is exact
_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC = _REPO_ROOT / "src" / "probos"
_CENSUS = _REPO_ROOT / "docs" / "development" / "stasis-census.md"
_TABLE_HEADING = "## Wall-time readers (the tripwire table)"
_PATTERNS = (
    r"(?:time\.time\(\)|\b_?now\b)\s*-\s*(?:float\()?[\w.]*?(?:timestamp|_ts|birth\w*|created_at)\b",
    r"\.age_seconds\(\)",
    r"\b(?:next_due|next_review_at)\s*<=?\s*_?now\b",
)
_SUMMARY = "the coolant valve stays shut until the Chief signs off"


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


async def _clock_after_stasis(wall: _Wall, stop: float) -> VesselClock:
    """An unpersisted clock whose boot, at ``wall.t``, recorded one stasis from ``stop``."""
    clock = VesselClock(wall_fn=wall)
    interval = await clock.start(previous_shutdown_wall=stop)
    assert interval is not None and (interval.start_wall, interval.end_wall) == (stop, wall.t)  # premise
    return clock


async def test_active_age_is_the_wall_difference_without_a_clock_or_a_stasis_and_leaves_out_a_recorded_stasis() -> None:
    assert active_age(None, B0 - HOUR, B0) == HOUR
    assert active_age(None, B0 + 5.0, B0) == -5.0  # not clamped
    empty = VesselClock(wall_fn=_Wall(B0))  # never started: an empty ledger
    assert active_age(empty, B0 - HOUR, B0) == HOUR
    wall = _Wall(B0)
    clock = await _clock_after_stasis(wall, B0 - 3 * DAY)
    try:
        assert active_age(clock, B0 - 3 * DAY - 300.0, B0) == 300.0
        assert active_age(clock, B0 - 3 * DAY - 300.0, B0 + 60.0) == 360.0
        assert active_age(clock, B0 + 5.0, B0) == -5.0
    finally:
        await clock.stop()
        await empty.stop()


async def test_a_conclusion_restored_after_a_stasis_is_shown_until_thirty_active_minutes_pass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    monkeypatch.setattr("probos.cognitive.agent_working_memory.time", SimpleNamespace(time=lambda: wall.t))
    stop = B0 - 3 * DAY
    clock = await _clock_after_stasis(wall, stop)
    frozen = {
        "conclusions": [{
            "thread_id": "t-before-stop",
            "conclusion_type": "decision",
            "summary": _SUMMARY,
            "timestamp": stop - 300.0,  # five active minutes before the stop
        }],
    }
    try:
        restored = AgentWorkingMemory.from_dict(frozen, stale_threshold_seconds=24 * HOUR, clock=clock)
        assert [c.summary for c in restored.get_active_conclusions()] == [_SUMMARY]
        shown = restored.render_context()
        assert "--- Sibling Thread Conclusions ---" in shown and _SUMMARY in shown
        assert "(72.1h ago)" in shown  # the label stays wall time: when it was written
        wall.t = B0 + 1499.0  # 1799 active seconds
        assert _SUMMARY in restored.render_conclusions()
        wall.t = B0 + 1500.0  # 1800: the window is strict
        assert restored.get_active_conclusions() == [] and restored.render_conclusions() == ""
        # Premise: on wall time the same conclusion, restored, is left out (3 days are past the window).
        wall.t = B0
        on_wall = AgentWorkingMemory.from_dict(frozen, stale_threshold_seconds=4 * DAY)
        assert len(on_wall.to_dict()["conclusions"]) == 1 and on_wall.get_active_conclusions() == []
    finally:
        await clock.stop()


def _census_rows() -> Counter[str]:
    lines = _CENSUS.read_text(encoding="utf-8").splitlines()
    rows: Counter[str] = Counter()
    for line in lines[lines.index(_TABLE_HEADING) + 1:]:
        if line.startswith("## "):
            break
        if line.startswith("| `src/probos/"):
            rows[line.split("`")[1]] += 1
    return rows


def _search() -> Counter[str]:
    compiled = [re.compile(pattern) for pattern in _PATTERNS]
    found: Counter[str] = Counter()
    for path in sorted(_SRC.rglob("*.py")):
        relative = path.relative_to(_REPO_ROOT).as_posix()
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if any(pattern.search(line) for pattern in compiled):
                found[relative] += 1
    return found


def test_the_census_records_its_search_verbatim() -> None:
    text = _CENSUS.read_text(encoding="utf-8")
    for pattern in _PATTERNS:
        assert pattern in text


def test_every_wall_age_line_under_src_probos_has_a_census_row_and_every_row_a_line() -> None:
    found, rows = _search(), _census_rows()
    assert found["src/probos/cognitive/agent_working_memory.py"] > 0  # premise: the search is not vacuous
    missing = {path: count - rows[path] for path, count in found.items() if count > rows[path]}
    stale = {path: count - found[path] for path, count in rows.items() if count > found[path]}
    assert (missing, stale) == ({}, {}), (
        "classify each new line in docs/development/stasis-census.md, or remove the row of a line that is "
        f"gone: lines with no row {missing}, rows with no line {stale}"
    )
