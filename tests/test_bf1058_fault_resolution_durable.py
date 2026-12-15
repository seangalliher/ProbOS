"""BF-1058 (#2116 R1): a fault resolution the Captain orders is written before it takes effect.

``FaultReportStore.resolve(..., durable=True)`` writes the row first and moves the cached record
only after the write commits; a failed write raises ``FaultResolutionNotWritten`` and leaves the
record, the observer's candidate and the events as they were. The order route passes
``durable=True`` and answers 503 ``fault_resolution_not_written``. A cancelled caller's order is
settled to what its write did before the cancellation is raised.

BF-1067 (#2143 D1, D4): the fault store's start pass also dismisses with ``durable=True``, and an
order cancelled twice raises the first cancellation.

BF-1080 (#2143 D2, D5, K8, K9): ``on_moved`` and the route's audit of a cancelled order, a COMMIT
SQLite itself refuses, a write task cancelled after its COMMIT, a start cancelled during its pass,
and the store's refusal line, which names no order.

Every test runs the real ``FaultReportStore`` over a SQLite file in ``tmp_path`` (or the
cache-only store). A real SQLite trigger refuses the status UPDATE. ``_CommitGate`` holds a write
in flight at its COMMIT on an ``asyncio.Event`` (no second connection holds a SQLite lock, so no
verdict waits on SQLite's busy timeout). The route tests run the real router through
``create_app`` and ``httpx.ASGITransport`` with a real ``AuditLog``. No test sleeps or calls a
model.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import httpx
import pytest
from fastapi import Response

from probos import fault_report as fault_report_module
from probos.api import create_app
from probos.config import SystemConfig
from probos.events import EventType
from probos.fault_detection import ToolFaultObserver
from probos.fault_issue_filings import FilingUnavailable
from probos.fault_report import FaultReport, FaultReportStore, FaultResolutionNotWritten
from probos.routers.faults import FaultResolutionRequest, record_fault_resolution
from probos.security.audit import AuditLog

TOKEN = "correct"
CAPTAIN = {"Authorization": f"Bearer {TOKEN}"}
REAL = {"tool_id": "browser", "error_text": "Opening the page failed: unknown action"}
OPEN = ("open", "", None)
#: BF-1067: an error ``is_caller_input_error`` marks, so a store start dismisses its fault.
CALLER_INPUT = {"tool_id": "event_log_query", "error_text": "event_log_query_invalid:window"}


def _rows(db: Path) -> dict[str, tuple[str, str, float | None]]:
    """Every stored record as ``id -> (status, resolution, resolved_at)``, read with a plain sqlite3 connection."""
    with closing(sqlite3.connect(db)) as conn:
        return {
            row[0]: (row[1], row[2], row[3])
            for row in conn.execute("SELECT id, status, resolution, resolved_at FROM fault_reports")
        }


def _refuse_status_updates(db: Path) -> None:
    """A real SQLite refusal of every UPDATE that sets ``status``; the occurrence UPDATE sets none."""
    with closing(sqlite3.connect(db)) as conn:
        conn.execute(
            "CREATE TRIGGER bf1058_refuse BEFORE UPDATE OF status ON fault_reports "
            "BEGIN SELECT RAISE(ABORT, 'BF1058_REFUSED'); END"
        )
        conn.commit()


def _accept_status_updates(db: Path) -> None:
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DROP TRIGGER bf1058_refuse")
        conn.commit()


class _Events:
    """The store's ``emit_event``: records every ``(event_type, data)`` it is called with."""

    def __init__(self) -> None:
        self.seen: list[tuple[Any, dict[str, Any]]] = []

    def __call__(self, event_type: Any, data: dict[str, Any]) -> None:
        self.seen.append((event_type, data))

    def resolved(self) -> list[dict[str, Any]]:
        return [data for event_type, data in self.seen if event_type is EventType.FAULT_RESOLVED]


async def _filed(db: Path, *, refuse: bool = False) -> tuple[FaultReportStore, FaultReport, _Events]:
    """A store restarted over one open fault; the status UPDATE is refused when ``refuse``."""
    first = FaultReportStore(str(db))
    await first.start()
    try:
        fault_id = (await first.file_fault(**REAL)).id
    finally:
        await first.stop()
    if refuse:
        _refuse_status_updates(db)
    events = _Events()
    store = FaultReportStore(str(db), emit_event=events)
    await store.start()
    fault = store.get(fault_id)
    assert fault is not None and (fault.status, fault.resolution, fault.resolved_at) == OPEN
    return store, fault, events


async def _open_after_restart(db: Path) -> list[str]:
    store = FaultReportStore(str(db))
    await store.start()
    try:
        return [r.id for r in store.list_open()]
    finally:
        await store.stop()


def _state(fault: FaultReport) -> tuple[str, str, float | None]:
    return (fault.status, fault.resolution, fault.resolved_at)


@pytest.fixture
def forgotten(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every signature ``ToolFaultObserver.forget`` is called with; the real method still runs."""
    calls: list[str] = []
    original = ToolFaultObserver.forget

    def _recording(self: ToolFaultObserver, signature: str) -> None:
        calls.append(signature)
        original(self, signature)

    monkeypatch.setattr(ToolFaultObserver, "forget", _recording)
    return calls


@pytest.fixture
def writes(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Every ``(fault_id, status)`` the module-level ``_write_resolution`` is called with; the real write still runs."""
    calls: list[tuple[str, str]] = []
    original = fault_report_module._write_resolution

    async def _recording(
        db: Any, lock: asyncio.Lock, fault_id: str, status: str, resolution: str, resolved_at: float | None,
    ) -> None:
        calls.append((fault_id, status))
        await original(db, lock, fault_id, status, resolution, resolved_at)

    monkeypatch.setattr(fault_report_module, "_write_resolution", _recording)
    return calls


class _CommitGate:
    """Holds the first aiosqlite COMMIT until ``release`` is set; later COMMITs pass straight through.

    ``after``: the real COMMIT runs first, so the write is held once its row is durable. Otherwise
    the write is held with its UPDATE run and not committed, and with ``refuse`` the gate then
    raises in place of the COMMIT (an injected COMMIT failure; the ROLLBACK ``fault_transaction``
    runs next is real). The store's connection is an unwrapped ``aiosqlite.Connection``.

    BF-1080 (#2143 K8): with ``write_only`` a COMMIT made by any task but the store's resolution
    write passes straight through, so the gate holds the start pass's write, not the start's own
    schema COMMIT.
    """

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, *, after: bool, refuse: bool = False, write_only: bool = False,
    ) -> None:
        self.reached = asyncio.Event()
        self.release = asyncio.Event()
        original = aiosqlite.Connection.commit

        async def _commit(conn: aiosqlite.Connection) -> None:
            task = asyncio.current_task()
            other = write_only and (task is None or task.get_name() != _HeldCancellations.WRITE)
            if self.reached.is_set() or other:
                await original(conn)
                return
            if after:
                await original(conn)
            self.reached.set()
            await self.release.wait()
            if refuse:
                raise sqlite3.OperationalError("BF1058_COMMIT_REFUSED")
            if not after:
                await original(conn)

        monkeypatch.setattr(aiosqlite.Connection, "commit", _commit)

    async def holding(self, order: asyncio.Task[Any]) -> None:
        """Return once the write is held at the gate; fail, not hang, if the order ends first."""
        reached = asyncio.create_task(self.reached.wait())
        try:
            await asyncio.wait({order, reached}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            reached.cancel()
        assert self.reached.is_set() and not order.done(), "premise: the write is held at its COMMIT"


class _HeldCancellations:
    """BF-1067 (#2143 D4): the args of each ``CancelledError`` the write hold takes while it waits on the write.

    Wraps ``asyncio.wait`` through ``monkeypatch``: the real wait runs and every exception is
    re-raised, so the hold behaves as without it; only a cancellation raised while waiting on the
    task named ``WRITE`` is recorded. ``cancel`` returns once the hold has taken that cancellation
    and waits on the write again, so a second one is delivered on its own, not merged into the first.
    """

    WRITE = "bf1058-fault-resolution-write"

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.taken: list[tuple[Any, ...]] = []
        self._took = asyncio.Event()
        original = asyncio.wait
        self._wait = original

        async def _wait(fs: Any, *args: Any, **kwargs: Any) -> Any:
            try:
                return await original(fs, *args, **kwargs)
            except asyncio.CancelledError as exc:
                if any(isinstance(f, asyncio.Task) and f.get_name() == self.WRITE for f in fs):
                    self.taken.append(exc.args)
                    self._took.set()
                raise

        monkeypatch.setattr(asyncio, "wait", _wait)

    async def cancel(self, order: asyncio.Task[Any], message: str) -> None:
        """Cancel ``order`` with ``message``; fail, not hang, if the order ends instead of waiting again."""
        self._took.clear()
        order.cancel(message)
        took = asyncio.create_task(self._took.wait())
        try:
            await self._wait({order, took}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            took.cancel()
        assert self._took.is_set() and not order.done(), (
            f"premise: the hold took {message!r} and waits on the write again"
        )


# -- the store ------------------------------------------------------------------------------------


@pytest.mark.parametrize("key", ["id", "signature"])
@pytest.mark.parametrize("expect_open", [True, False])
@pytest.mark.parametrize("status", ["dismissed", "repaired", "diagnosing"])
@pytest.mark.parametrize("failure", ["refused", "stopped"])
async def test_a_durable_resolution_that_is_not_written_leaves_the_fault_as_it_was(
    tmp_path: Path, caplog: Any, forgotten: list[str],
    failure: str, status: str, expect_open: bool, key: str,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db, refuse=failure == "refused")
    if failure == "stopped":
        await store.stop()
    caplog.set_level(logging.ERROR, logger="probos.fault_report")
    try:
        with pytest.raises(FaultResolutionNotWritten):
            await store.resolve(
                getattr(fault, key), status=status, resolution="Captain: r",
                expect_open=expect_open, durable=True,
            )
        assert _state(fault) == OPEN
        assert [r.id for r in store.list_open()] == [fault.id]
        assert store.get(fault.signature) is fault
        assert events.seen == [] and forgotten == []
    finally:
        await store.stop()
    assert any(
        r.levelno == logging.ERROR and "BF-1058" in r.getMessage() and fault.id in r.getMessage()
        for r in caplog.records
    )
    assert _rows(db) == {fault.id: OPEN}
    assert await _open_after_restart(db) == [fault.id]


@pytest.mark.parametrize("key", ["id", "signature"])
@pytest.mark.parametrize("status", ["dismissed", "repaired", "diagnosing"])
async def test_a_written_durable_resolution_moves_the_record_and_the_row_together(
    tmp_path: Path, forgotten: list[str], writes: list[tuple[str, str]], status: str, key: str,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    settled = status != "diagnosing"
    try:
        moved = await store.resolve(
            getattr(fault, key), status=status, resolution="x" * 2500, expect_open=True, durable=True,
        )
        assert moved is fault
        assert (fault.status, fault.resolution) == (status, "x" * 2000)
        assert (fault.resolved_at is not None) is settled
        assert events.seen == [(EventType.FAULT_RESOLVED, {
            "fault_id": fault.id, "tool_id": "browser", "signature": fault.signature,
            "occurrences": 1, "status": status,
        })]
        assert forgotten == ([fault.signature] if settled else [])
        assert writes == [(fault.id, status)]  # one write per durable order, not a second default one
    finally:
        await store.stop()
    assert _rows(db) == {fault.id: (status, "x" * 2000, fault.resolved_at)}
    assert await _open_after_restart(db) == ([] if settled else [fault.id])


@pytest.mark.parametrize("refuse", [False, True])
async def test_a_reader_sees_the_fault_open_while_its_durable_write_waits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, refuse: bool,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    gate = _CommitGate(monkeypatch, after=False, refuse=refuse)
    order = asyncio.create_task(store.resolve(
        fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
    ))
    try:
        await gate.holding(order)  # the UPDATE has run; its COMMIT is held
        assert _state(fault) == OPEN
        assert [r.id for r in store.list_open()] == [fault.id]
        assert store.get(fault.id) is fault
        assert events.seen == []
        gate.release.set()
        if refuse:
            with pytest.raises(FaultResolutionNotWritten):
                await order
            assert _state(fault) == OPEN
        else:
            assert await order is fault
            assert fault.status == "dismissed"
            assert [d["status"] for d in events.resolved()] == ["dismissed"]
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db)[fault.id][0] == ("open" if refuse else "dismissed")


async def test_a_durable_resolution_of_a_fault_no_longer_open_writes_nothing(
    tmp_path: Path, forgotten: list[str],
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    try:
        assert await store.resolve(fault.id, status="repaired", resolution="verified", durable=True) is fault
        stamped = fault.resolved_at
        events.seen.clear()
        forgotten.clear()
        assert await store.resolve(
            fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
        ) is None
        assert _state(fault) == ("repaired", "verified", stamped)
        assert events.seen == [] and forgotten == []
    finally:
        await store.stop()
    assert _rows(db) == {fault.id: ("repaired", "verified", stamped)}


async def test_a_cache_only_store_takes_a_durable_resolution(forgotten: list[str]) -> None:
    events = _Events()
    store = FaultReportStore(emit_event=events)
    await store.start()
    fault = await store.file_fault(**REAL)
    events.seen.clear()
    assert await store.resolve(
        fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
    ) is fault
    assert fault.status == "dismissed" and store.list_open() == []
    assert [d["status"] for d in events.resolved()] == ["dismissed"]
    assert forgotten == [fault.signature]


async def test_a_durable_resolution_of_a_fault_with_no_row_stands(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DELETE FROM fault_reports WHERE id = ?", (fault.id,))
        conn.commit()
    try:
        # The UPDATE matches no row and raises nothing; there is no row a restart could bring back (D4).
        assert await store.resolve(
            fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
        ) is fault
        assert fault.status == "dismissed"
        assert [d["status"] for d in events.resolved()] == ["dismissed"]
    finally:
        await store.stop()
    assert _rows(db) == {}


@pytest.mark.parametrize("failure", ["refused", "stopped"])
async def test_without_durable_a_failed_write_still_moves_the_fault_for_the_session(
    tmp_path: Path, caplog: Any, forgotten: list[str], writes: list[tuple[str, str]], failure: str,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db, refuse=failure == "refused")
    if failure == "stopped":
        await store.stop()
    caplog.set_level(logging.WARNING, logger="probos.fault_report")
    try:
        assert await store.resolve(fault.id, status="dismissed", resolution="r") is fault
        assert (fault.status, fault.resolution) == ("dismissed", "r") and fault.resolved_at is not None
        assert [d["status"] for d in events.resolved()] == ["dismissed"]
        assert forgotten == [fault.signature]
        # One write per default order while the store has a connection; none once it has stopped.
        assert writes == ([(fault.id, "dismissed")] if failure == "refused" else [])
    finally:
        await store.stop()
    assert _rows(db) == {fault.id: OPEN}
    warned = [r for r in caplog.records if "AD-1169: could not persist resolution" in r.getMessage()]
    assert len(warned) == (1 if failure == "refused" else 0)
    assert not any("BF-1058" in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize(
    ("after", "refuse"), [(True, False), (False, False), (False, True)],
    ids=["after-the-commit", "before-the-commit", "before-a-refused-commit"],
)
async def test_a_cancelled_order_settles_the_fault_as_its_write_ended(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, forgotten: list[str],
    after: bool, refuse: bool,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    gate = _CommitGate(monkeypatch, after=after, refuse=refuse)
    held = _HeldCancellations(monkeypatch)
    caplog.set_level(logging.ERROR, logger="probos.fault_report")
    raised: list[asyncio.CancelledError] = []

    async def _ordered() -> FaultReport | None:
        try:
            return await store.resolve(
                fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
            )
        except asyncio.CancelledError as exc:
            raised.append(exc)
            raise

    order = asyncio.create_task(_ordered())
    try:
        await gate.holding(order)
        if after:
            assert _rows(db)[fault.id][0] == "dismissed"  # premise: the row is durable before the cancel
        # BF-1067 (#2143 D4): two cancellations, each taken by the hold on its own; the first is raised.
        await held.cancel(order, "first")
        await held.cancel(order, "second")
        assert held.taken == [("first",), ("second",)]  # premise: both reached the hold separately
        gate.release.set()
        with pytest.raises(asyncio.CancelledError):
            await order
        assert [exc.args for exc in raised] == [("first",)]
        if refuse:
            assert _state(fault) == OPEN
            assert [r.id for r in store.list_open()] == [fault.id]
            assert events.seen == [] and forgotten == []
            assert any(
                r.levelno == logging.ERROR and "BF-1058" in r.getMessage() and fault.id in r.getMessage()
                for r in caplog.records
            )
        else:
            assert (fault.status, fault.resolution) == ("dismissed", "Captain: r")
            assert fault.resolved_at is not None and store.list_open() == []
            assert [d["status"] for d in events.resolved()] == ["dismissed"]
            assert forgotten == [fault.signature]
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db) == {fault.id: OPEN if refuse else ("dismissed", "Captain: r", fault.resolved_at)}
    assert await _open_after_restart(db) == ([fault.id] if refuse else [])


async def test_the_start_pass_leaves_a_caller_input_fault_open_when_its_write_is_refused(
    tmp_path: Path, caplog: Any, forgotten: list[str], writes: list[tuple[str, str]],
) -> None:
    """BF-1067 (#2143 D1): the start pass dismisses with ``durable=True``, so a refused write moves nothing."""
    db = tmp_path / "faults.db"
    first = FaultReportStore(str(db))
    await first.start()
    try:
        fault_id = (await first.file_fault(**CALLER_INPUT)).id
    finally:
        await first.stop()
    _refuse_status_updates(db)
    events = _Events()
    store = FaultReportStore(str(db), emit_event=events)
    caplog.set_level(logging.WARNING, logger="probos.fault_report")
    await store.start()  # the start pass runs at its end
    try:
        assert writes == [(fault_id, "dismissed")]  # premise: the pass tried the write the trigger refuses
        fault = store.get(fault_id)
        assert fault is not None and _state(fault) == OPEN
        assert [r.id for r in store.list_open()] == [fault_id]
        assert events.seen == [] and forgotten == []
    finally:
        await store.stop()
    warned = [
        r.getMessage() for r in caplog.records
        if r.levelno == logging.WARNING and r.getMessage().startswith("BF-1010:") and fault_id in r.getMessage()
    ]
    assert len(warned) == 1 and "its write was refused" in warned[0]
    refused = [
        r.getMessage() for r in caplog.records
        if r.levelno == logging.ERROR and "BF-1058" in r.getMessage() and fault_id in r.getMessage()
    ]
    # BF-1080 (#2143 K9): the store's line names no order; the start pass is the caller here.
    assert len(refused) == 1 and "order" not in refused[0]
    assert _rows(db) == {fault_id: OPEN}
    _accept_status_updates(db)
    assert await _open_after_restart(db) == []  # the next start, its write accepted, moves it
    assert _rows(db)[fault_id][:2] == ("dismissed", fault_report_module.CALLER_INPUT_RECLASSIFIED)


# -- the Captain's order --------------------------------------------------------------------------


def _runtime(store: Any) -> SimpleNamespace:
    runtime = SimpleNamespace(
        config=SystemConfig(), fault_report_store=store, attachment_store=None,
        credential_store=None, audit_log=AuditLog(),
    )
    runtime.config.auth.crew_scope_token = TOKEN
    return runtime


@asynccontextmanager
async def _rig(db: Path, *, refuse: bool) -> AsyncIterator[SimpleNamespace]:
    store, fault, events = await _filed(db, refuse=refuse)
    runtime = _runtime(store)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(runtime)), base_url="http://test",
        ) as client:
            yield SimpleNamespace(client=client, runtime=runtime, store=store, fault=fault, events=events)
    finally:
        await store.stop()


async def _order(rig: SimpleNamespace, status: str = "dismissed") -> httpx.Response:
    return await rig.client.post(
        f"/api/faults/{rig.fault.id}/resolution",
        json={"status": status, "reason": "seen once"}, headers=CAPTAIN,
    )


def _audited(rig: SimpleNamespace) -> list[Any]:
    return [entry for entry in rig.runtime.audit_log.entries if entry.category == "fault_resolution"]


@pytest.mark.parametrize("status", ["dismissed", "repaired"])
async def test_a_refused_order_answers_503_and_takes_no_effect(tmp_path: Path, status: str) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=True) as rig:
        response = await _order(rig, status)
        assert (response.status_code, response.json()) == (503, {"detail": "fault_resolution_not_written"})
        assert response.headers["cache-control"] == "no-store"
        assert _state(rig.fault) == OPEN
        listing = (await rig.client.get("/api/faults", headers=CAPTAIN)).json()
        assert [row["id"] for row in listing["faults"]] == [rig.fault.id]
        detail = (await rig.client.get(f"/api/faults/{rig.fault.id}", headers=CAPTAIN)).json()["fault"]
        assert detail["status"] == "open"
        assert _audited(rig) == [] and rig.events.seen == []
        fault_id = rig.fault.id
    assert _rows(db) == {fault_id: OPEN}


async def test_the_order_is_taken_once_the_write_is_accepted_again(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=True) as rig:
        assert (await _order(rig)).status_code == 503
        _accept_status_updates(db)
        response = await _order(rig)
        assert response.status_code == 200
        assert response.json() == {
            "id": rig.fault.id, "status": "dismissed",
            "resolution": "Captain: seen once", "resolved_at": rig.fault.resolved_at,
        }
        entries = _audited(rig)
        assert len(entries) == 1 and json.loads(entries[0].detail)["status"] == "dismissed"
        assert [d["status"] for d in rig.events.resolved()] == ["dismissed"]
        fault_id, stamped = rig.fault.id, rig.fault.resolved_at
    assert _rows(db) == {fault_id: ("dismissed", "Captain: seen once", stamped)}


async def test_an_order_on_a_stopped_store_answers_503(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=False) as rig:
        await rig.store.stop()
        response = await _order(rig)
        assert (response.status_code, response.json()) == (503, {"detail": "fault_resolution_not_written"})
        assert _state(rig.fault) == OPEN
        assert _audited(rig) == [] and rig.events.seen == []
        fault_id = rig.fault.id
    assert _rows(db) == {fault_id: OPEN}


@pytest.mark.parametrize("refuse", [False, True])
async def test_two_concurrent_orders_take_effect_at_most_once(tmp_path: Path, refuse: bool) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=refuse) as rig:
        first, second = await asyncio.gather(_order(rig, "dismissed"), _order(rig, "repaired"))
        codes = sorted([first.status_code, second.status_code])
        fault_id = rig.fault.id
        if refuse:
            assert codes == [503, 503]
            assert _state(rig.fault) == OPEN
            assert _audited(rig) == [] and rig.events.seen == []
            expected = OPEN
        else:
            assert codes == [200, 409]
            winner = (first if first.status_code == 200 else second).json()["status"]
            assert rig.fault.status == winner
            assert len(_audited(rig)) == 1 and len(rig.events.resolved()) == 1
            expected = (winner, "Captain: seen once", rig.fault.resolved_at)
    assert _rows(db) == {fault_id: expected}


class _ResolveRaises:
    """The real store, except that ``resolve`` raises an error that is not ``FaultResolutionNotWritten``."""

    def __init__(self, store: FaultReportStore) -> None:
        self.store = store
        self.issue_filings = store.issue_filings

    def list_open(self) -> list[FaultReport]:
        return self.store.list_open()

    def get(self, signature_or_id: str) -> FaultReport | None:
        return self.store.get(signature_or_id)

    async def resolve(self, signature_or_id: str, **kwargs: Any) -> FaultReport | None:
        raise RuntimeError("BF1058_RESOLVE_SENTINEL")


async def test_another_store_error_still_answers_fault_store_unavailable(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=False) as rig:
        rig.runtime.fault_report_store = _ResolveRaises(rig.store)
        response = await _order(rig)
        assert (response.status_code, response.json()) == (503, {"detail": "fault_store_unavailable"})
        assert _state(rig.fault) == OPEN and _audited(rig) == []


# -- BF-1080 (#2143 D2, D5, K8) -------------------------------------------------------------------


class _ForeignKeysOn:
    """BF-1080 (#2143 D5, G1): a ``ConnectionFactory`` whose connection enforces foreign keys.

    The store's own factory keeps SQLite's default (no enforcement), so a deferred foreign key can
    make SQLite refuse a COMMIT only on a connection opened this way.
    """

    async def connect(self, db_path: str, *, read_only: bool = False) -> Any:
        conn = await aiosqlite.connect(db_path)
        await conn.execute("PRAGMA foreign_keys = ON")
        return conn


def _defer_a_violation_to_the_commit(db: Path) -> None:
    """Each status UPDATE inserts a child row whose deferred foreign key has no parent."""
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(
            "CREATE TABLE bf1080_parent (id INTEGER PRIMARY KEY);"
            "CREATE TABLE bf1080_child (parent INTEGER REFERENCES bf1080_parent(id) "
            "DEFERRABLE INITIALLY DEFERRED);"
            "CREATE TRIGGER bf1080_defer AFTER UPDATE OF status ON fault_reports "
            "BEGIN INSERT INTO bf1080_child (parent) VALUES (1); END;"
        )


def _stop_deferring(db: Path) -> None:
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DROP TRIGGER bf1080_defer")
        conn.commit()


@pytest.mark.parametrize("durable", [True, False])
async def test_on_moved_sees_the_moved_record_once_after_its_event(tmp_path: Path, durable: bool) -> None:
    """BF-1080 (#2143 D2): ``on_moved`` runs once, with the record moved and its event emitted."""
    store, fault, events = await _filed(tmp_path / "faults.db")
    seen: list[tuple[bool, tuple[str, str, float | None], int]] = []

    def _moved(report: FaultReport) -> None:
        seen.append((report is fault, _state(report), len(events.resolved())))

    try:
        moved = await store.resolve(
            fault.id, status="dismissed", resolution="Captain: r", expect_open=True,
            durable=durable, on_moved=_moved,
        )
        assert moved is fault
        assert seen == [(True, ("dismissed", "Captain: r", fault.resolved_at), 1)]
        again = await store.resolve(
            fault.id, status="repaired", resolution="Captain: again", expect_open=True,
            durable=durable, on_moved=_moved,
        )
        assert again is None and len(seen) == 1  # nothing moved, so nothing is reported
    finally:
        await store.stop()


async def test_on_moved_is_not_called_when_the_write_is_refused(tmp_path: Path) -> None:
    """BF-1080 (#2143 D2): a refused write moves nothing, so ``on_moved`` is not called."""
    store, fault, events = await _filed(tmp_path / "faults.db", refuse=True)
    seen: list[FaultReport] = []
    try:
        with pytest.raises(FaultResolutionNotWritten):
            await store.resolve(
                fault.id, status="dismissed", resolution="Captain: r", expect_open=True,
                durable=True, on_moved=seen.append,
            )
        assert seen == [] and _state(fault) == OPEN and events.seen == []
    finally:
        await store.stop()


async def test_a_raising_on_moved_leaves_the_move_standing(tmp_path: Path, caplog: Any) -> None:
    """BF-1080 (#2143 D2): an error from ``on_moved`` is logged; the record, the row and the event stand."""
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    caplog.set_level(logging.WARNING, logger="probos.fault_report")

    def _raises(report: FaultReport) -> None:
        raise RuntimeError("BF1080_ON_MOVED_SENTINEL")

    try:
        moved = await store.resolve(
            fault.id, status="dismissed", resolution="Captain: r", expect_open=True,
            durable=True, on_moved=_raises,
        )
        assert moved is fault and (fault.status, fault.resolution) == ("dismissed", "Captain: r")
        assert [d["status"] for d in events.resolved()] == ["dismissed"]
    finally:
        await store.stop()
    assert _rows(db) == {fault.id: ("dismissed", "Captain: r", fault.resolved_at)}
    assert any(
        r.levelno == logging.WARNING and "BF-1080" in r.getMessage() and fault.id in r.getMessage()
        for r in caplog.records
    )


@pytest.mark.parametrize(
    ("after", "refuse"), [(True, False), (False, True)],
    ids=["after-the-commit", "before-a-refused-commit"],
)
async def test_an_order_cancelled_after_its_write_ended_is_audited_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, after: bool, refuse: bool,
) -> None:
    """BF-1080 (#2143 D2): the route audits through ``on_moved``, so a cancelled route still audits what took effect.

    The route is awaited as a coroutine with its dependencies passed, as FastAPI calls it once they
    are met, so the cancellation reaches the route itself. How a client's disconnect reaches it
    through the ASGI stack is not what this test drives.
    """
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    runtime = _runtime(store)
    gate = _CommitGate(monkeypatch, after=after, refuse=refuse)
    order = asyncio.create_task(record_fault_resolution(
        body=FaultResolutionRequest(status="dismissed", reason="seen once"), response=Response(),
        fault_id=fault.id, runtime=runtime, _captain=None,
    ))
    try:
        await gate.holding(order)
        order.cancel()
        gate.release.set()
        with pytest.raises(asyncio.CancelledError):
            await order
        entries = [e for e in runtime.audit_log.entries if e.category == "fault_resolution"]
        if refuse:
            assert _state(fault) == OPEN and entries == [] and events.seen == []
        else:
            assert (fault.status, fault.resolution) == ("dismissed", "Captain: seen once")
            assert len(entries) == 1
            assert json.loads(entries[0].detail) == {
                "v": 1, "by": "captain", "fault_id": fault.id, "signature": fault.signature,
                "tool_id": "browser", "status": "dismissed", "reason": "seen once",
            }
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db)[fault.id][0] == ("open" if refuse else "dismissed")


async def test_a_start_cancelled_during_its_start_pass_shuts_its_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-1080 (#2143 K8): the start pass runs inside the start's guard, so a cancellation there shuts the connection."""
    db = tmp_path / "faults.db"
    first = FaultReportStore(str(db))
    await first.start()
    try:
        fault_id = (await first.file_fault(**CALLER_INPUT)).id
    finally:
        await first.stop()
    shut: list[aiosqlite.Connection] = []
    original_close = aiosqlite.Connection.close

    async def _close(conn: aiosqlite.Connection) -> None:
        shut.append(conn)
        await original_close(conn)

    monkeypatch.setattr(aiosqlite.Connection, "close", _close)
    gate = _CommitGate(monkeypatch, after=True, write_only=True)
    store = FaultReportStore(str(db))
    start = asyncio.create_task(store.start())
    try:
        await gate.holding(start)  # the pass's write is held after its real COMMIT
        start.cancel()
        gate.release.set()
        with pytest.raises(asyncio.CancelledError):
            await start
        assert len(shut) == 1  # the start shut the connection it opened
        with pytest.raises(FilingUnavailable):
            await store.issue_filings.get("a" * 64)
    finally:
        gate.release.set()
        await asyncio.wait({start})
        await store.stop()
    assert len(shut) == 1  # stop after the cancelled start shuts nothing twice
    assert _rows(db)[fault_id][:2] == ("dismissed", fault_report_module.CALLER_INPUT_RECLASSIFIED)


async def test_a_commit_sqlite_refuses_leaves_the_fault_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-1080 (#2143 D5, G1): SQLite itself refuses the COMMIT after the UPDATE ran; nothing is injected at the COMMIT."""
    db = tmp_path / "faults.db"
    first = FaultReportStore(str(db))
    await first.start()
    try:
        fault_id = (await first.file_fault(**REAL)).id
    finally:
        await first.stop()
    _defer_a_violation_to_the_commit(db)
    events = _Events()
    store = FaultReportStore(str(db), connection_factory=_ForeignKeysOn(), emit_event=events)
    await store.start()
    refusals: list[str] = []
    original = aiosqlite.Connection.commit

    async def _recording(conn: aiosqlite.Connection) -> None:
        try:
            await original(conn)
        except sqlite3.IntegrityError as exc:
            refusals.append(str(exc))
            raise

    monkeypatch.setattr(aiosqlite.Connection, "commit", _recording)
    try:
        fault = store.get(fault_id)
        assert fault is not None and _state(fault) == OPEN
        with pytest.raises(FaultResolutionNotWritten):
            await store.resolve(
                fault_id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
            )
        assert refusals == ["FOREIGN KEY constraint failed"]  # premise: SQLite refused the COMMIT, not the UPDATE
        assert _state(fault) == OPEN and store.list_open() == [fault] and events.seen == []
        assert _rows(db) == {fault_id: OPEN}
        _stop_deferring(db)  # takes the write lock, so the refused transaction was rolled back
        moved = await store.resolve(
            fault_id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
        )
        assert moved is fault and [d["status"] for d in events.resolved()] == ["dismissed"]
    finally:
        await store.stop()
    assert _rows(db) == {fault_id: ("dismissed", "Captain: r", fault.resolved_at)}


async def test_a_write_cancelled_after_its_commit_raises_the_cancellation_and_the_row_stands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """BF-1080 (#2143 D5, G2): the write task itself is cancelled once its COMMIT has completed.

    A recorded limit, not a guarantee: the record in memory stays as it was (``open``) while the
    row reads ``dismissed`` until the next start, and this test asserts neither the record nor the
    events. It pins what holds: the caller gets the cancellation, not ``FaultResolutionNotWritten``
    (the row is written, so "not written" would be false), and the next start reads the row.
    """
    db = tmp_path / "faults.db"
    store, fault, _ = await _filed(db)
    gate = _CommitGate(monkeypatch, after=True)
    caplog.set_level(logging.ERROR, logger="probos.fault_report")
    order = asyncio.create_task(store.resolve(
        fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
    ))
    try:
        await gate.holding(order)
        assert _rows(db)[fault.id][0] == "dismissed"  # premise: the COMMIT has completed
        writes = [t for t in asyncio.all_tasks() if t.get_name() == _HeldCancellations.WRITE]
        assert len(writes) == 1  # premise: the store's write task, held at the gate
        writes[0].cancel()
        with pytest.raises(asyncio.CancelledError):
            await order
        assert not any("BF-1058" in r.getMessage() for r in caplog.records)
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db)[fault.id][:2] == ("dismissed", "Captain: r")
    assert await _open_after_restart(db) == []
