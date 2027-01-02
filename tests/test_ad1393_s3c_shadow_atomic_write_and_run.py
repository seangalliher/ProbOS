"""AD-1393 S3c (#1973): the shadow batch write lands whole per chunk or not at all, and each shadow row carries the run
marker of the shadow that wrote it, which the replay keys on.

A tests write through a real ``CognitiveJournal`` on ``tmp_path``; the storage failure is a trigger that raises ABORT
inside SQLite, created through a second connection. M tests the marker and the table's migration, R the replay of rows
read back through the journal's own read, W the wiring and the startup order, I the inputs. Where a test counts or
refuses calls, ``_Wrapped`` wraps a real aiosqlite connection. No LLM runs, no test waits on time, no live data is
read, and no test reads the clock.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import re
import sqlite3
import textwrap
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import pytest

from probos.cognitive import journal as journal_module
from probos.cognitive.crew_attention_policy import SHADOW_COLUMNS, Decision, ShadowParams, WouldBe, shadow_row
from probos.cognitive.crew_attention_replay import replay_report
from probos.cognitive.crew_attention_shadow import MAX_RUN_ID_CHARS, CrewAttentionShadow
from probos.cognitive.journal import SHADOW_ROWS_PER_STATEMENT, CognitiveJournal
from probos.config import SystemConfig
from probos.runtime import ProbOSRuntime
from probos.startup import communication
from probos.startup.finalize import _wire_crew_attention_shadow
from probos.types import IntentMessage

P = ShadowParams()
INSERT = "INSERT INTO crew_attention_shadow"

# The table as AD-1393 S3a created it (journal.py at 4bc70487, lines 234-249): 14 columns, no run_id.
S3A_TABLE = """
CREATE TABLE crew_attention_shadow (
    at REAL NOT NULL, seam TEXT NOT NULL, agent_id TEXT NOT NULL, cause TEXT NOT NULL,
    sub_kind TEXT NOT NULL DEFAULT '', intent_id TEXT NOT NULL DEFAULT '', thread_id TEXT NOT NULL DEFAULT '',
    trigger_post_id TEXT NOT NULL DEFAULT '', trigger_author_id TEXT NOT NULL DEFAULT '',
    duty_id TEXT NOT NULL DEFAULT '', decision TEXT NOT NULL, reason TEXT NOT NULL,
    cost_tokens INTEGER NOT NULL DEFAULT 0, params TEXT NOT NULL DEFAULT ''
)
"""
# A storage failure inside one statement: SQLite raises ABORT when the row for agent 'boom' is inserted.
BOOM = ("CREATE TRIGGER shadow_boom BEFORE INSERT ON crew_attention_shadow WHEN NEW.agent_id = 'boom' "
        "BEGIN SELECT RAISE(ABORT, 'injected storage failure'); END")


def _path(where: Path) -> str:
    return str(where / "cognitive_journal.db")


@asynccontextmanager
async def _journal(where: Path, factory: Any = None) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=_path(where), connection_factory=factory)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


async def _sql(where: Path, *statements: str) -> None:
    async with aiosqlite.connect(_path(where)) as db:
        for statement in statements:
            await db.execute(statement)
        await db.commit()


async def _count(where: Path, table: str) -> int:
    async with aiosqlite.connect(_path(where)) as db:
        row = await (await db.execute(f"SELECT COUNT(*) FROM {table}")).fetchone()
    return int(row[0])


async def _columns(where: Path) -> tuple[str, ...]:
    async with aiosqlite.connect(_path(where)) as db:
        rows = await (await db.execute("PRAGMA table_info(crew_attention_shadow)")).fetchall()
    return tuple(row[1] for row in rows)


def _notice(agent: str, *, thread: str = "t1") -> IntentMessage:
    return IntentMessage(intent="ward_room_notification", target_agent_id=agent, params={
        "thread_id": thread, "author_id": "a0", "is_captain": False, "was_mentioned": False,
        "is_dm_channel": False, "trigger_post_id": "p1",
    })


def _row(n: int, *, agent: str = "a1", run: str = "r") -> dict[str, Any]:
    return shadow_row(WouldBe(at=float(n), agent_id=agent, cause="duty"), Decision("admit", "duty", "duty", 1),
                      seam="proactive", params_version="p", run_id=run)


def _post(n: int) -> SimpleNamespace:
    return SimpleNamespace(post_id=f"post{n}", kind="post", cycle_id="c", thread_id="t", parent_id="", author_id="a",
                           created_at=1.0)


class _Wrapped:
    """A real aiosqlite connection that counts shadow INSERTs and commits. An execute whose SQL starts with one of
    ``refuse`` raises; one that starts with one of ``hold`` waits on an event nobody sets; the next ``failing_commits``
    commits raise."""

    def __init__(self, db: Any, *, refuse: tuple[str, ...] = (), hold: tuple[str, ...] = (),
                 failing_commits: int = 0) -> None:
        vars(self).update(db=db, refuse=refuse, hold=hold, failing_commits=failing_commits, inserts=0, commits=0)

    def __getattr__(self, name: str) -> Any:
        return getattr(vars(self)["db"], name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(vars(self)["db"], name, value)

    def execute(self, sql: str, *args: Any) -> Any:
        state = vars(self)
        text = sql.lstrip()
        if text.startswith(INSERT):
            state["inserts"] += 1
        if text.startswith(state["refuse"]):
            raise sqlite3.OperationalError("refused by the test")
        if text.startswith(state["hold"]):
            return asyncio.Event().wait()
        return state["db"].execute(sql, *args)

    async def commit(self) -> None:
        state = vars(self)
        state["commits"] += 1
        if state["failing_commits"]:
            state["failing_commits"] -= 1
            raise sqlite3.OperationalError("database is locked")
        await state["db"].commit()


class _Factory:
    def __init__(self, **options: Any) -> None:
        self.options = options
        self.connection: _Wrapped | None = None

    async def connect(self, db_path: str, *, read_only: bool = False) -> Any:
        self.connection = _Wrapped(await aiosqlite.connect(db_path), **self.options)
        return self.connection


# -- A: the write lands per chunk or not at all ----------------------------------------------------------------------


@pytest.mark.parametrize("fail", [False, True])
async def test_a_batch_lands_whole_or_not_at_all_beside_an_interleaved_writer(tmp_path: Path, fail: bool) -> None:
    # Another coroutine's write starts at the shadow write's first await and commits while the write is in flight.
    async with _journal(tmp_path) as journal:
        await _sql(tmp_path, BOOM)
        rows = [_row(1), _row(2, agent="boom" if fail else "a2"), _row(3)]
        other = asyncio.create_task(journal.record_cycle_post(_post(1)))
        returned = await journal.record_crew_attention_shadow(rows)
        await other
        await journal.record_cycle_post(_post(2))  # an unrelated commit after the write
    seen = (returned, await _count(tmp_path, "crew_attention_shadow"), await _count(tmp_path, "cycle_posts"))
    assert seen == ((0, 0, 2) if fail else (3, 3, 2))


async def test_the_shadow_counts_agree_with_the_table_when_a_later_chunk_fails(tmp_path: Path) -> None:
    times = iter(float(n) for n in range(1, 1000))
    agents = [f"a{n}" for n in range(SHADOW_ROWS_PER_STATEMENT)] + ["boom"] + [f"b{n}" for n in range(64)]
    async with _journal(tmp_path) as journal:
        await _sql(tmp_path, BOOM)
        shadow = CrewAttentionShadow(journal=journal, clock=lambda: next(times), run_id="r")
        for agent in agents:  # 129 rows: chunk 1 lands, chunk 2 holds 'boom', chunk 3 is not tried
            shadow.observe(_notice(agent, thread=f"t-{agent}"), seam="ward_room")
        written = await shadow.flush()
        await journal.record_cycle_post(_post(1))
    stats = shadow.stats()
    assert (written, stats["written"], stats["lost"]) == (64, 64, 65)
    assert await _count(tmp_path, "crew_attention_shadow") == stats["written"]


@pytest.mark.parametrize(("rows", "statements"), [(1, 1), (64, 1), (65, 2), (129, 3), (10_000, 157)])
async def test_a_write_makes_one_insert_and_one_commit_per_chunk(tmp_path: Path, rows: int, statements: int) -> None:
    factory = _Factory()
    async with _journal(tmp_path, factory) as journal:
        connection = factory.connection
        vars(connection).update(inserts=0, commits=0)
        written = await journal.record_crew_attention_shadow([_row(n) for n in range(rows)])
        counts = (vars(connection)["inserts"], vars(connection)["commits"])
    assert (written, counts) == (rows, (statements, statements))
    assert await _count(tmp_path, "crew_attention_shadow") == rows


async def test_a_commit_that_raises_ends_the_write_and_is_not_counted(tmp_path: Path) -> None:
    factory = _Factory()
    async with _journal(tmp_path, factory) as journal:
        connection = factory.connection
        vars(connection).update(inserts=0, commits=0, failing_commits=1)
        written = await journal.record_crew_attention_shadow([_row(n) for n in range(SHADOW_ROWS_PER_STATEMENT + 1)])
        counts = (vars(connection)["inserts"], vars(connection)["commits"])
    assert (written, counts) == (0, (1, 1))


async def test_a_cancelled_write_raises_cancelled_error(tmp_path: Path) -> None:
    factory = _Factory(hold=(INSERT,))
    async with _journal(tmp_path, factory) as journal:
        task = asyncio.create_task(journal.record_crew_attention_shadow([_row(1)]))
        for _ in range(3):
            await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


# -- M: the marker and the migration --------------------------------------------------------------------------------


async def test_a_new_table_and_an_s3a_table_both_end_in_run_id(tmp_path: Path) -> None:
    fresh, old = tmp_path / "fresh", tmp_path / "old"
    fresh.mkdir()
    old.mkdir()
    async with _journal(fresh):
        pass
    await _sql(old, S3A_TABLE, "INSERT INTO crew_attention_shadow (at, seam, agent_id, cause, decision, reason) "
                               "VALUES (1.0, 'proactive', 'a1', 'duty', 'admit', 'duty')")
    for _ in range(2):  # the second start finds the column and adds nothing
        async with _journal(old) as journal:
            read = await journal.get_crew_attention_shadow_rows(10.0, limit=10)
    assert await _columns(fresh) == SHADOW_COLUMNS == await _columns(old)
    assert [(r["agent_id"], r["run_id"]) for r in read] == [("a1", "")]
    assert set(read[0]) == set(SHADOW_COLUMNS)


async def test_a_migration_that_raises_is_logged_and_the_journal_starts(tmp_path: Path, caplog: Any) -> None:
    await _sql(tmp_path, S3A_TABLE)
    factory = _Factory(refuse=("ALTER TABLE crew_attention_shadow",))
    with caplog.at_level(logging.WARNING, logger=journal_module.__name__):
        async with _journal(tmp_path, factory) as journal:
            await journal.record(entry_id="e1", timestamp=1.0, agent_id="a1")
            written = await journal.record_crew_attention_shadow([_row(1)])
            read = await journal.get_crew_attention_shadow_rows(10.0, limit=10)
    assert (await _count(tmp_path, "journal"), written, read) == (1, 0, None)
    assert [r.levelno for r in caplog.records if "AD-1393 S3c" in r.getMessage()] == [logging.WARNING]


async def test_each_shadow_writes_its_own_run_id_on_every_row(tmp_path: Path) -> None:
    times = iter([1.0, 2.0, 3.0])
    async with _journal(tmp_path) as journal:
        first = CrewAttentionShadow(journal=journal, clock=lambda: next(times))
        second = CrewAttentionShadow(journal=journal, clock=lambda: next(times))
        first.observe(_notice("a1"), seam="ward_room")
        second.observe(_notice("a2"), seam="ward_room")
        first.observe(_notice("a3", thread="t3"), seam="proactive")
        await first.flush()
        await second.flush()
        read = await journal.get_crew_attention_shadow_rows(10.0, limit=10)
    assert re.fullmatch("[0-9a-f]{32}", first.run_id) and first.run_id != second.run_id
    assert [(r["agent_id"], r["run_id"]) for r in read] == [
        ("a1", first.run_id), ("a3", first.run_id), ("a2", second.run_id),
    ]


# -- I: inputs -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["", "x" * (MAX_RUN_ID_CHARS + 1), 7, 7.5, float("nan"), float("inf"), 10**30, True,
                                 b"r"])
def test_a_shadow_refuses_a_run_id_that_is_not_a_short_str(bad: Any) -> None:
    with pytest.raises(ValueError):
        CrewAttentionShadow(journal=CognitiveJournal(db_path=None), run_id=bad)
    longest = "x" * MAX_RUN_ID_CHARS
    assert CrewAttentionShadow(journal=CognitiveJournal(db_path=None), run_id=longest).run_id == longest


_CHANGES: dict[str, tuple[Callable[[dict[str, Any]], dict[str, Any]], int]] = {
    "nan_at": (lambda r: {**r, "at": float("nan")}, 0),  # bound as NULL: NOT NULL refuses the statement
    "inf_at": (lambda r: {**r, "at": float("inf")}, 2),
    "huge_cost": (lambda r: {**r, "cost_tokens": 10**30}, 0),  # sqlite3 refuses to bind it
    "long_run_id": (lambda r: {**r, "run_id": "r" * 100_000}, 2),
    "empty_run_id": (lambda r: {**r, "run_id": ""}, 2),
    "no_run_id": (lambda r: {k: v for k, v in r.items() if k != "run_id"}, 0),
}


@pytest.mark.parametrize("name", sorted(_CHANGES))
async def test_a_chunk_with_an_unusual_value_lands_whole_or_not_at_all(tmp_path: Path, name: str) -> None:
    change, expected = _CHANGES[name]
    async with _journal(tmp_path) as journal:
        written = await journal.record_crew_attention_shadow([_row(1), change(_row(2))])
        await journal.record_cycle_post(_post(1))
    assert (written, await _count(tmp_path, "crew_attention_shadow")) == (expected, expected)


def test_a_row_whose_run_id_is_not_a_str_replays_as_a_row_without_one() -> None:
    rows = [{**_row(n, agent=f"a{n}"), "run_id": marker} for n, marker in enumerate([None, 7, b"r", "", "r1"])]
    rows.append({k: v for k, v in _row(9, agent="a9").items() if k != "run_id"})
    report = replay_report(rows, P, source="shadow", measured=False, since=0.0)
    assert (report["run_ids"], report["rows_without_run"], report["evaluated"]) == (1, 5, 6)


# -- R: the replay of rows read back --------------------------------------------------------------------------------


async def test_two_shadows_writing_at_once_are_replayed_on_their_own_ledgers(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        first = CrewAttentionShadow(journal=journal, clock=iter([1.0, 3.0]).__next__, run_id="run-a")
        second = CrewAttentionShadow(journal=journal, clock=iter([2.0]).__next__, run_id="run-b")
        first.observe(_notice("a1"), seam="ward_room")
        await first.flush()
        second.observe(_notice("a1"), seam="ward_room")  # its own ledger is empty: admitted
        await second.flush()
        first.observe(_notice("a1"), seam="ward_room")  # a second reply in t1 within 600 s on first's ledger
        await first.flush()
        rows = await journal.get_crew_attention_shadow_rows(10.0, limit=10)
    report = replay_report(rows, P, source="shadow", measured=False, since=0.0)
    assert [(r["run_id"], r["decision"]) for r in rows] == [("run-a", "admit"), ("run-b", "admit"), ("run-a", "defer")]
    assert (report["run_ids"], report["rows_without_run"]) == (2, 0)
    assert report["agreement"] == {"compared": 3, "same": 3, "share": 1.0}


async def test_a_run_whose_clock_steps_back_is_replayed_in_write_order(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        shadow = CrewAttentionShadow(journal=journal, clock=iter([100.0, 50.0]).__next__, run_id="r")
        shadow.observe(_notice("a1"), seam="ward_room")
        shadow.observe(_notice("a1"), seam="ward_room")
        await shadow.flush()
        rows = await journal.get_crew_attention_shadow_rows(1000.0, limit=10)
    report = replay_report(rows, P, source="shadow", measured=False, since=0.0)
    assert [(r["at"], r["decision"]) for r in rows] == [(100.0, "admit"), (50.0, "defer")]
    assert report["agreement"] == {"compared": 2, "same": 2, "share": 1.0}


def test_rows_without_a_marker_restart_at_boots_and_marked_rows_do_not() -> None:
    def row(at: float, word: str, *, agent: str, thread: str, run: str = "") -> dict[str, Any]:
        return shadow_row(WouldBe(at=at, agent_id=agent, cause="reaction", thread_id=thread), Decision(word, "x"),
                          seam="ward_room", params_version="provisional-1", run_id=run)

    unmarked = [row(5.0, "admit", agent="a2", thread="u"), row(15.0, "admit", agent="a2", thread="u"),
                row(16.0, "defer", agent="a2", thread="u")]
    marked = [row(30.0, "admit", agent="a1", thread="t", run="r1"), row(31.0, "defer", agent="a1", thread="t", run="r1")]
    # Boots at 10.0 and 12.0 fall inside the unmarked rows: a new ledger at 15.0. The boot at 30.5 falls between the
    # marked rows and is not a restart of run r1.
    report = replay_report([*unmarked, *marked], P, source="shadow", measured=False, since=10.0,
                           boots=(10.0, 12.0, 30.5))
    assert (report["run_ids"], report["rows_without_run"]) == (1, 3)
    assert (report["restarts"], report["first_restart"]) == (2, 10.0)
    assert report["agreement"] == {"compared": 4, "same": 4, "share": 1.0}
    cycle = {"cycle_id": "c", "agent_id": "a1", "cause": "duty", "sub_kind": "", "intent_id": "",
             "trigger_thread_id": "", "trigger_post_id": "", "trigger_author_id": "", "duty_id": "", "started_at": 1.0,
             "tokens": 0}
    cycles = replay_report([cycle], P, source="cycles", measured=False, since=0.0)
    assert (cycles["run_ids"], cycles["rows_without_run"], cycles["agreement"]) == (0, 1, None)


# -- W: the wiring and the startup order ----------------------------------------------------------------------------


async def test_the_wired_shadow_writes_its_run_id_and_logs_it(tmp_path: Path, caplog: Any) -> None:
    config = SystemConfig()
    config.cognitive_journal.crew_attention_shadow = True
    spawned: list[asyncio.Task[Any]] = []
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        async with _journal(tmp_path) as journal:
            runtime = SimpleNamespace(
                cognitive_journal=journal,
                _spawn_background=lambda coro, name: spawned.append(asyncio.create_task(coro, name=name)),
            )
            shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
            for task in spawned:
                task.cancel()
            await asyncio.gather(*spawned, return_exceptions=True)
            shadow.observe(_notice("a1"), seam="ward_room")
            await shadow.flush()
            read = await journal.get_crew_attention_shadow_rows(float("inf"), limit=10)
    assert re.fullmatch("[0-9a-f]{32}", shadow.run_id)
    assert [r["run_id"] for r in read] == [shadow.run_id]
    assert [r.getMessage().count(shadow.run_id) for r in caplog.records if r.name == "probos.startup.finalize"
            and "AD-1393 S3a" in r.getMessage()] == [1]


def _awaited_lines(function: Any, callee: str) -> list[int]:
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Await) and isinstance(n.value, ast.Call)
            and getattr(n.value.func, "id", None) == callee]


def test_the_journal_starts_before_the_shadow_is_wired() -> None:
    # Rule d: ProbOSRuntime.start starts the journal (whose start() adds run_id) before finalize_startup wires the shadow.
    # AD-1457 (#2325): it starts before the first agent is made, and no longer in init_communication. Read from the
    # syntax trees, as S3a's wiring test does.
    def _journal_starts(function: Any) -> list[int]:
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
        return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Await) and isinstance(n.value, ast.Call)
                and ast.unparse(n.value.func).endswith("cognitive_journal.start")]

    journal_at = _journal_starts(ProbOSRuntime.start)
    fleet_at = _awaited_lines(ProbOSRuntime.start, "create_agent_fleet")
    finalize_at = _awaited_lines(ProbOSRuntime.start, "finalize_startup")
    assert len(journal_at) == len(fleet_at) == len(finalize_at) == 1 and journal_at < fleet_at < finalize_at
    assert _journal_starts(communication.init_communication) == []
