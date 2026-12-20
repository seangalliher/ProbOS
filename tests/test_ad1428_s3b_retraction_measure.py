"""AD-1428 S3b (#2076): the retraction reading of AD-1427's settlement log is measured and stored, and nothing else.

The settle rows are written by the real ``RetractionRule.record`` into a real ``EventLog`` under tmp_path and read by
a real ``DeliberationShadowStore``. The fan-out case (S3b-T11) and the two-writer case (S3b-T15) are in
tests/test_ad1428_s1_deliberation_shadow.py, beside the harnesses they use.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.cognitive.deliberation_shadow_store as shadow_module
from probos.cognitive.deliberation_shadow_store import (
    DELIBERATION_SHADOW_DB,
    DeliberationShadowStore,
    build_deliberation_shadow,
)
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.retraction_measure import RetractionMeasure, measure_retractions
from probos.cognitive.retraction_rule import (
    HOLD_EVENT,
    SETTLEMENT_CATEGORY,
    SETTLEMENT_EVENT,
    Judgement,
    Reason,
    RetractionRule,
    SourceKind,
    SourceVerdict,
    not_judged,
)
from probos.config import BeliefRevisionConfig, GroupChatConfig, SystemConfig
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.substrate.event_log import EventLog

_NOW = 1_000_000.0
_ARMED = GroupChatConfig(deliberation_metrics_enabled=True)
_COUNTED = Judgement((SourceVerdict("episode:e1", SourceKind.EPISODE, Reason.COUNTED),))
_NONE_COUNTED = Judgement((SourceVerdict("hearsay", SourceKind.UNCLASSIFIED, Reason.UNCLASSIFIED),))
_COLUMNS = (
    "thread_id, rule_mode, state, rows_read, rows_capped, oldest_logged, newest_logged, kept_own, retracted, "
    "retracted_without_source, refused_without_source, unrecognised_rows"
)


def _row(kept: str, outcome: str, judgement: str, stamp: str, *, event: str = SETTLEMENT_EVENT) -> dict[str, Any]:
    return {
        "category": SETTLEMENT_CATEGORY, "event": event, "timestamp": stamp,
        "data": {"kept": kept, "outcome": outcome, "judgement": judgement},
    }


def _rule(log: Any, mode: str) -> RetractionRule:
    return RetractionRule(
        mode=mode, captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
    )


async def _log(root: Path) -> EventLog:
    root.mkdir(parents=True, exist_ok=True)
    log = EventLog(db_path=root / "events.db")
    await log.start()
    return log


async def _settle(log: EventLog) -> None:
    """Through the real writers: one settlement that kept the agent's own claim, two retractions that applied (one
    without a source), one retraction without a source that enforce refused, and one hold row."""
    shadow, enforce = _rule(log, "shadow"), _rule(log, "enforce")
    assert await shadow.record(agent_id="a", conflict_id="c1", kept="own", outcome="settled", judgement=not_judged(["x"]))
    assert await shadow.record(agent_id="a", conflict_id="c2", kept="other", outcome="settled", judgement=_COUNTED)
    assert await shadow.record(agent_id="b", conflict_id="c3", kept="other", outcome="settled", judgement=_NONE_COUNTED)
    assert await enforce.record(agent_id="b", conflict_id="c4", kept="other", outcome="refused", judgement=_NONE_COUNTED)
    assert await shadow.record_hold(agent_id="c", conflict_id="c5", outcome="added", own_sources=1, other_sources=1)


async def _readings(root: Path) -> list[tuple[Any, ...]]:
    db = await shadow_module._open(default_factory, str(root / DELIBERATION_SHADOW_DB))
    try:
        cursor = await db.execute(f"SELECT {_COLUMNS} FROM retraction_shadow_event ORDER BY seq")
        return [tuple(row) for row in await cursor.fetchall()]
    finally:
        await shadow_module._release(db)


# --- the measure ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["off", None, "SHADOW", 1])
def test_a_rule_that_does_not_settle_reads_nothing_and_every_figure_is_none(mode: Any) -> None:  # S3b-T1
    rows = [_row("other", "settled", "no_counted_source", "2026-12-20T10:00:00+00:00")]
    expected = RetractionMeasure(rule_mode=mode if type(mode) is str else "", state="rule_off")
    assert measure_retractions(rows, rule_mode=mode) == expected


def test_an_unread_log_and_a_log_without_settle_rows_say_so() -> None:  # S3b-T2
    assert measure_retractions(None, rule_mode="shadow") == RetractionMeasure(rule_mode="shadow", state="unreadable")
    hold = _row("own", "added", "", "2026-12-20T10:00:00+00:00", event=HOLD_EVENT)
    empty = RetractionMeasure(rule_mode="enforce", state="no_settlements", rows_read=0, rows_capped=False)
    for rows in ([], [hold]):
        assert measure_retractions(rows, rule_mode="enforce") == empty


def test_each_settle_row_counts_once_by_its_kept_outcome_and_judgement() -> None:  # S3b-T3
    rows = [
        _row("other", "settled", "no_counted_source", "2026-12-20T10:00:03+00:00"),
        _row("other", "settled", "counted", "2026-12-20T10:00:02+00:00"),
        _row("own", "settled", "not_judged", "2026-12-20T10:00:05+00:00"),
        _row("other", "refused", "no_counted_source", "2026-12-20T10:00:01+00:00"),
        {"category": SETTLEMENT_CATEGORY, "event": SETTLEMENT_EVENT, "timestamp": "2026-12-20T10:00:04+00:00", "data": None},
        _row("own", "added", "", "2026-12-20T09:00:00+00:00", event=HOLD_EVENT),
    ]
    m = measure_retractions(rows, rule_mode="shadow")
    assert (m.state, m.rows_read, m.rows_capped) == ("measured", 5, False)
    figures = (m.kept_own, m.retracted, m.retracted_without_source, m.refused_without_source, m.unrecognised_rows)
    assert figures == (1, 2, 1, 1, 1)
    assert (m.oldest_logged, m.newest_logged) == ("2026-12-20T10:00:01+00:00", "2026-12-20T10:00:05+00:00")
    assert measure_retractions(rows, rule_mode="shadow", limit=len(rows)).rows_capped is True
    assert measure_retractions(rows, rule_mode="shadow", limit=len(rows) + 1).rows_capped is False


# --- the store, over the real settlement rows ----------------------------------------------------------------------


async def test_the_real_settlement_rows_give_the_stored_reading(tmp_path: Path) -> None:  # S3b-T4
    log = await _log(tmp_path)
    try:
        await _settle(log)
        store = await build_deliberation_shadow(_ARMED, data_dir=tmp_path, event_log=log, retraction_rule="shadow")
        assert store is not None and await store.record_retractions(thread_id="t-1")
        await _settle(log)  # the second reading reads the log anew, not the first reading's rows
        assert await store.record_retractions(thread_id="t-2")
        first, second = await _readings(tmp_path)
        assert first[:5] == ("t-1", "shadow", "measured", 4, 0) and list(first[7:]) == [1, 2, 1, 1, 0]
        assert second[:5] == ("t-2", "shadow", "measured", 8, 0) and list(second[7:]) == [2, 4, 2, 2, 0]
        assert isinstance(first[5], str) and first[5] <= first[6]
        assert await store.read() == []  # the deliberation table is untouched
    finally:
        await log.stop()


async def test_with_the_rule_off_the_row_says_so_and_counts_nothing(tmp_path: Path) -> None:  # S3b-T5
    log = await _log(tmp_path)
    try:
        await _settle(log)
        store = await build_deliberation_shadow(_ARMED, data_dir=tmp_path, event_log=log)
        assert store is not None and await store.record_retractions(thread_id="t-1")
        assert await _readings(tmp_path) == [("t-1", "off", "rule_off") + (None,) * 9]
    finally:
        await log.stop()


class _RaisingLog:
    is_open = True

    async def query_structured(self, **kwargs: Any) -> list[dict[str, Any]]:
        raise OSError("disk I/O error")


async def test_a_log_not_wired_not_started_or_raising_gives_an_unreadable_row(tmp_path: Path, caplog: Any) -> None:  # S3b-T6
    unstarted = EventLog(db_path=tmp_path / "events.db")
    for i, log in enumerate((None, unstarted, _RaisingLog())):
        root = tmp_path / f"r{i}"
        root.mkdir()
        store = await build_deliberation_shadow(_ARMED, data_dir=root, event_log=log, retraction_rule="enforce")
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
            assert store is not None and await store.record_retractions(thread_id="t")
        assert await _readings(root) == [("t", "enforce", "unreadable") + (None,) * 9], i
    assert "AD-1428: the settlement log could not be read" in caplog.text


class _Refusing:
    def __init__(self) -> None:
        self.refuse = False

    async def connect(self, db_path: str) -> Any:
        if self.refuse:
            raise OSError("the data directory is not writable")
        return await default_factory.connect(db_path)


async def test_a_write_that_fails_returns_false_and_raises_nothing(tmp_path: Path, caplog: Any) -> None:  # S3b-T7
    factory = _Refusing()
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=90, connection_factory=factory,
        retraction_rule="shadow",
    )
    assert await store.start()
    factory.refuse = True
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
        assert await store.record_retractions(thread_id="t") is False
    assert "AD-1428: the retraction reading at thread t was not recorded" in caplog.text
    factory.refuse = False
    assert await _readings(tmp_path) == []
    unstarted = DeliberationShadowStore(db_path=str(tmp_path / "other.db"), retention_days=90)
    assert await unstarted.record_retractions(thread_id="t") is False
    assert not (tmp_path / "other.db").exists()  # no connection before a start() that returned True


class _StalledLog:
    """A query that returns [] only once ``release`` is set. Cancelled, it also waits for ``release`` before it ends,
    as aiosqlite queues a cancelled cursor's cleanup behind the statement it runs."""

    is_open = True

    def __init__(self) -> None:
        self.calls = 0
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def query_structured(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.calls += 1
        self.entered.set()
        try:
            await self.release.wait()
        except asyncio.CancelledError:
            await self.release.wait()
            raise
        return []


async def test_a_read_that_outlasts_the_deadline_is_not_waited_for_and_runs_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # S3b-T8
    log = _StalledLog()
    store = await build_deliberation_shadow(_ARMED, data_dir=tmp_path, event_log=log, retraction_rule="shadow")
    assert store is not None
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", 0.5)
    try:
        for thread_id in ("t-1", "t-2"):  # each outer wait_for is a guard against a hang only
            assert await asyncio.wait_for(store.record_retractions(thread_id=thread_id), 10) is False
        assert log.entered.is_set() and not log.release.is_set()  # only the deadline ended each reading
        assert log.calls == 1  # the second reading waited for the read still running
        assert await _readings(tmp_path) == []
    finally:
        log.release.set()  # on every path: a read left stalled for teardown would keep a failure from being reported
    held = store._settlement_read  # the stalled read, which no reading awaits any more
    assert held is not None and await held == []
    assert store._settlement_read is None  # the store let go of it as it ended
    assert await asyncio.wait_for(store.record_retractions(thread_id="t-3"), 10)
    assert await _readings(tmp_path) == [("t-3", "shadow", "no_settlements", 0, 0) + (None,) * 7]
    assert store._settlement_read is None  # nor does it keep a read a reading awaited


async def test_each_reading_deletes_the_readings_older_than_the_retention(tmp_path: Path) -> None:  # S3b-T9
    clock = {"now": _NOW}
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=1, wall_fn=lambda: clock["now"],
    )
    assert await store.start()
    assert await store.record_retractions(thread_id="t-1")
    clock["now"] = _NOW + 2 * 86400.0
    assert await store.record_retractions(thread_id="t-2")
    assert [row[0] for row in await _readings(tmp_path)] == ["t-2"]  # t-1 is older than one day at the second write


async def test_an_s1_file_without_the_retraction_table_gains_it_and_s1_still_reads_it(tmp_path: Path) -> None:  # S3b-T10
    path = tmp_path / DELIBERATION_SHADOW_DB
    assert await DeliberationShadowStore(db_path=str(path), retention_days=90).start()
    db = await shadow_module._open(default_factory, str(path))
    try:  # the file as S1 alone writes it: S1's table with one row, and no retraction table
        await db.execute(shadow_module._INSERT, (_NOW, "s1", 1, 1, 1, None, None, None, 0, None, 0, 0.6, 12))
        await db.commit()
        await db.executescript("DROP TABLE retraction_shadow_event;")
    finally:
        await shadow_module._release(db)
    store = DeliberationShadowStore(db_path=str(path), retention_days=90)
    assert await store.start()
    assert await store.record_retractions(thread_id="t")
    assert [row[:3] for row in await _readings(tmp_path)] == [("t", "off", "rule_off")]
    assert [row.thread_id for row in await store.read()] == ["s1"]  # S1's reader still reads S1's row


async def test_a_version_one_file_without_s1_columns_is_refused_and_left_unwritten(tmp_path: Path) -> None:  # S3b-T14
    path = tmp_path / DELIBERATION_SHADOW_DB
    db = await shadow_module._open(default_factory, str(path))
    try:
        await db.executescript(
            "CREATE TABLE deliberation_shadow_event (seq INTEGER PRIMARY KEY, recorded_wall REAL NOT NULL);\n"
            "PRAGMA user_version = 1;\n"
        )
    finally:
        await shadow_module._release(db)
    store = DeliberationShadowStore(db_path=str(path), retention_days=90)
    assert await store.start() is False and await store.record_retractions(thread_id="t") is False
    db = await shadow_module._open(default_factory, str(path))
    try:
        cursor = await db.execute("SELECT name FROM sqlite_master ORDER BY name")
        assert [row[0] for row in await cursor.fetchall()] == ["deliberation_shadow_event"]  # nothing was added
    finally:
        await shadow_module._release(db)


async def test_off_builds_nothing_whatever_the_log_and_the_rule(tmp_path: Path) -> None:  # S3b-T12
    log = await _log(tmp_path / "log")
    try:
        await _settle(log)
        store = await build_deliberation_shadow(
            GroupChatConfig(), data_dir=tmp_path, event_log=log, retraction_rule="shadow",
        )
        assert store is None
        assert not (tmp_path / DELIBERATION_SHADOW_DB).exists()
    finally:
        await log.stop()


@pytest.mark.parametrize("armed", [True, False])
async def test_a_boot_wires_the_log_and_rule_mode_and_off_evaluates_neither(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, armed: bool,
) -> None:  # S3b-T13
    built: list[dict[str, Any]] = []
    real_builder = shadow_module.build_deliberation_shadow

    async def _builder(*args: Any, **kwargs: Any) -> Any:
        built.append(kwargs)
        return await real_builder(*args, **kwargs)

    monkeypatch.setattr(shadow_module, "build_deliberation_shadow", _builder)  # runtime.start imports it at the call
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(
        group_chat=GroupChatConfig(deliberation_metrics_enabled=armed),
        belief_revision=BeliefRevisionConfig(retraction_rule="shadow"),
    )
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        if not armed:  # the builder is not called, so its arguments (the event log, the rule mode) are not evaluated
            assert built == [] and rt.deliberation_shadow is None
            return
        assert [kwargs["event_log"] is rt.event_log for kwargs in built] == [True]
        assert await rt.deliberation_shadow.record_retractions(thread_id="t")
        assert await _readings(tmp_path / "data") == [("t", "shadow", "no_settlements", 0, 0) + (None,) * 7]
    finally:
        await rt.stop()
