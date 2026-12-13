"""BF-1010 (#1896): the Captain moves one fault out of the Bridge list, and a fault store start
dismisses the faults whose error only marks a caller's input or a policy's refusal.

Every test runs the real ``FaultReportStore``; the restart tests run it over a SQLite file in
``tmp_path``. The route tests run the real router through ``create_app`` and
``httpx.ASGITransport`` with a real ``AuditLog``. No test sleeps or calls a model.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from probos.api import create_app
from probos.config import SystemConfig
from probos.fault_report import (
    CALLER_INPUT_RECLASSIFIED,
    FaultReport,
    FaultReportStore,
    dismiss_caller_input_faults,
)
from probos.security.audit import AuditLog

TOKEN = "correct"
CAPTAIN = {"Authorization": f"Bearer {TOKEN}"}
REAL = {"tool_id": "browser", "error_text": "Opening the page failed: unknown action"}
OTHER = {"tool_id": "shell", "error_text": "the command was not found"}
#: The error texts and recorded agents of the three records in the live store (a copy read on 2026-12-08).
LIVE = (
    ("event_log_query_invalid:filter_required", "data_analyst_science_data_analyst_0"),
    ("event_log_query_invalid:aggregate_filters", "builder_builder_0"),
    ("event_log_query_invalid:window", "security_officer_security_officer_0"),
)


async def _started(db: Path) -> FaultReportStore:
    store = FaultReportStore(str(db))
    await store.start()
    return store


def _rows(db: Path) -> dict[str, tuple[str, str, float | None]]:
    """Every stored record as ``id -> (status, resolution, resolved_at)``, read with a plain sqlite3 connection."""
    with closing(sqlite3.connect(db)) as conn:
        return {
            row[0]: (row[1], row[2], row[3])
            for row in conn.execute("SELECT id, status, resolution, resolved_at FROM fault_reports")
        }


async def _seed(db: Path) -> dict[str, str]:
    """One caller-input fault, one policy refusal, one caller-input fault in ``diagnosing`` and one real fault."""
    store = await _started(db)
    try:
        ids = {
            "input": (await store.file_fault(
                tool_id="event_log_query", error_text="event_log_query_invalid:window",
            )).id,
            "refusal": (await store.file_fault(
                tool_id="list_files", error_text="list_files refused: path is outside every readable root",
            )).id,
            "diagnosing": (await store.file_fault(
                tool_id="read_record", error_text="read_record_invalid:path",
            )).id,
            "real": (await store.file_fault(**REAL)).id,
        }
        await store.resolve(ids["diagnosing"], status="diagnosing")
    finally:
        await store.stop()
    return ids


class _Snapshot:
    """A store whose ``list_open`` returns a list taken earlier and whose ``resolve`` raises for chosen ids."""

    def __init__(self, store: FaultReportStore, listed: list[FaultReport], failing: tuple[str, ...] = ()) -> None:
        self.store, self.listed, self.failing = store, listed, failing

    def list_open(self) -> list[FaultReport]:
        return list(self.listed)

    async def resolve(self, signature_or_id: str, **kwargs: Any) -> FaultReport | None:
        if signature_or_id in self.failing:
            raise RuntimeError("BF1010_RESOLVE_SENTINEL")
        return await self.store.resolve(signature_or_id, **kwargs)


class _FailingAudit:
    def append(self, *, category: str, detail: str) -> Any:
        raise RuntimeError("BF1010_AUDIT_SENTINEL")


def _runtime(store: Any) -> SimpleNamespace:
    runtime = SimpleNamespace(
        config=SystemConfig(), fault_report_store=store, attachment_store=None,
        credential_store=None, audit_log=AuditLog(),
    )
    runtime.config.auth.crew_scope_token = TOKEN
    return runtime


@pytest.fixture
async def rig(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    store = await _started(tmp_path / "faults.db")
    runtime = _runtime(store)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(runtime)), base_url="http://test",
        ) as client:
            yield SimpleNamespace(client=client, runtime=runtime, store=store)
    finally:
        await store.stop()


async def _order(
    rig: SimpleNamespace, fault_id: str, body: dict[str, Any] | None = None, *,
    headers: dict[str, str] | None = None, query: str = "",
) -> httpx.Response:
    return await rig.client.post(
        f"/api/faults/{fault_id}/resolution{query}",
        json={"status": "dismissed", "reason": "seen once"} if body is None else body,
        headers=CAPTAIN if headers is None else headers,
    )


def _audited(rig: SimpleNamespace) -> list[Any]:
    return [entry for entry in rig.runtime.audit_log.entries if entry.category == "fault_resolution"]


# -- the start pass ---------------------------------------------------------------------------


async def test_start_dismisses_only_the_caller_input_faults(tmp_path: Path, caplog: Any) -> None:
    db = tmp_path / "faults.db"
    ids = await _seed(db)
    before = time.time()
    caplog.set_level(logging.INFO, logger="probos.fault_report")
    store = await _started(db)
    try:
        for name in ("input", "refusal", "diagnosing"):
            record = store.get(ids[name])
            assert record is not None and record.status == "dismissed", name
            assert record.resolution == CALLER_INPUT_RECLASSIFIED
            assert record.resolved_at is not None and record.resolved_at >= before
            assert record.occurrences == 1
        real = store.get(ids["real"])
        assert real is not None
        assert (real.status, real.resolution, real.resolved_at) == ("open", "", None)
        assert [r.id for r in store.list_open()] == [ids["real"]]
    finally:
        await store.stop()
    rows = _rows(db)
    assert len(rows) == 4
    assert {rows[ids[name]][:2] for name in ("input", "refusal", "diagnosing")} == {
        ("dismissed", CALLER_INPUT_RECLASSIFIED),
    }
    assert rows[ids["real"]] == ("open", "", None)
    infos = [
        r.getMessage() for r in caplog.records
        if r.levelno == logging.INFO and r.getMessage().startswith("BF-1010: dismissed 3 ")
    ]
    assert len(infos) == 1


async def test_a_second_start_changes_nothing(tmp_path: Path, caplog: Any) -> None:
    db = tmp_path / "faults.db"
    await _seed(db)
    await (await _started(db)).stop()
    first = _rows(db)
    assert sorted(status for status, _, _ in first.values()) == ["dismissed", "dismissed", "dismissed", "open"]
    caplog.set_level(logging.INFO, logger="probos.fault_report")
    caplog.clear()
    await (await _started(db)).stop()
    assert _rows(db) == first
    assert not [r for r in caplog.records if "BF-1010" in r.getMessage()]


@pytest.mark.parametrize(("tool_id", "error_text"), [
    ("browser", "event_log_query_invalid:window"),
    ("", "_invalid:window"),
    ("event_log_query", ""),
    ("event_log_query", "event_log_query_invalid:"),
])
async def test_an_error_without_its_own_tools_mark_stays_open(
    tmp_path: Path, tool_id: str, error_text: str,
) -> None:
    db = tmp_path / "faults.db"
    store = await _started(db)
    filed = await store.file_fault(tool_id=tool_id, error_text=error_text)
    await store.stop()
    store = await _started(db)
    try:
        record = store.get(filed.id)
        assert record is not None and record.status == "open"
    finally:
        await store.stop()


async def test_a_failure_on_one_fault_leaves_it_open_and_the_pass_goes_on(caplog: Any) -> None:
    store = FaultReportStore()
    first = await store.file_fault(tool_id="event_log_query", error_text="event_log_query_invalid:window")
    second = await store.file_fault(tool_id="event_log_query", error_text="event_log_query_invalid:filter_required")
    caplog.set_level(logging.WARNING, logger="probos.fault_report")
    # BF-1058 (#2116 R3): the failing record is visited first, so a pass that stopped at the
    # first failure fails here; ``list_open`` would order the two by their timestamps.
    moved = await dismiss_caller_input_faults(_Snapshot(store, [first, second], failing=(first.id,)))
    assert moved == 1
    assert (first.status, second.status) == ("open", "dismissed")
    assert any(
        r.levelno == logging.WARNING and "BF-1010" in r.getMessage() and first.id in r.getMessage()
        for r in caplog.records
    )


async def test_start_completes_when_the_faults_cannot_be_listed(tmp_path: Path, caplog: Any) -> None:
    db = tmp_path / "faults.db"
    ids = await _seed(db)
    store = FaultReportStore(str(db))

    def _raise() -> list[FaultReport]:
        raise RuntimeError("BF1010_LIST_SENTINEL")

    store.list_open = _raise  # type: ignore[method-assign]
    caplog.set_level(logging.WARNING, logger="probos.fault_report")
    await store.start()
    try:
        del store.list_open
        assert {r.id for r in store.list_open()} == set(ids.values())
        again = await store.file_fault(**REAL)
        assert again.id == ids["real"] and again.occurrences == 2
    finally:
        await store.stop()
    assert any("BF-1010: could not list" in r.getMessage() for r in caplog.records)


async def test_the_pass_leaves_a_fault_moved_after_it_was_listed() -> None:
    store = FaultReportStore()
    fault = await store.file_fault(tool_id="event_log_query", error_text="event_log_query_invalid:window")
    listed = store.list_open()
    await store.resolve(fault.id, status="repaired", resolution="verified")
    stamped = fault.resolved_at
    assert await dismiss_caller_input_faults(_Snapshot(store, listed)) == 0
    assert (fault.status, fault.resolution, fault.resolved_at) == ("repaired", "verified", stamped)


# -- the store -----------------------------------------------------------------------------------


async def test_a_new_occurrence_of_a_dismissed_signature_opens_a_fresh_record(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    store = await _started(db)
    try:
        first = await store.file_fault(**REAL)
        assert await store.resolve(
            first.id, status="dismissed", resolution="Captain: seen", expect_open=True,
        ) is first
        second = await store.file_fault(**REAL)
        assert second.id != first.id and second.signature == first.signature
        assert (second.status, second.occurrences) == ("open", 1)
        assert (first.status, first.occurrences) == ("dismissed", 1)
    finally:
        await store.stop()
    rows = _rows(db)
    assert rows[first.id][:2] == ("dismissed", "Captain: seen")
    assert rows[second.id][:2] == ("open", "")
    store = await _started(db)
    try:
        assert [r.id for r in store.list_open()] == [second.id]
    finally:
        await store.stop()


async def test_expect_open_moves_only_an_open_or_diagnosing_fault() -> None:
    store = FaultReportStore()
    for settled, other, fields in (("repaired", "dismissed", REAL), ("dismissed", "repaired", OTHER)):
        fault = await store.file_fault(**fields)
        await store.resolve(fault.id, status=settled, resolution="first")
        stamped = fault.resolved_at
        assert await store.resolve(fault.id, status=other, resolution="again", expect_open=True) is None
        assert (fault.status, fault.resolution, fault.resolved_at) == (settled, "first", stamped)
    diagnosing = await store.file_fault(tool_id="shell", error_text="exit status was not zero")
    await store.resolve(diagnosing.id, status="diagnosing")
    assert await store.resolve(
        diagnosing.id, status="dismissed", resolution="r", expect_open=True,
    ) is diagnosing
    assert diagnosing.status == "dismissed"


# -- the Captain's order -----------------------------------------------------------------------


@pytest.mark.parametrize("status", ["dismissed", "repaired"])
async def test_the_captain_moves_a_real_fault_with_a_reason_and_it_leaves_the_bridge_list(
    rig: SimpleNamespace, status: str,
) -> None:
    fault = await rig.store.file_fault(**REAL)
    response = await _order(rig, fault.id, {"status": status, "reason": "  seen in the test browser only  "})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "id": fault.id, "status": status,
        "resolution": "Captain: seen in the test browser only", "resolved_at": fault.resolved_at,
    }
    assert (fault.status, fault.resolution) == (status, "Captain: seen in the test browser only")
    assert (await rig.client.get("/api/faults", headers=CAPTAIN)).json()["total"] == 0
    detail = (await rig.client.get(f"/api/faults/{fault.id}", headers=CAPTAIN)).json()["fault"]
    assert detail["status"] == status
    entries = _audited(rig)
    assert len(entries) == 1
    assert json.loads(entries[0].detail) == {
        "v": 1, "by": "captain", "fault_id": fault.id, "signature": fault.signature,
        "tool_id": "browser", "status": status, "reason": "seen in the test browser only",
    }


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "Basic correct"}])
async def test_a_caller_without_the_crew_scope_token_is_refused(
    rig: SimpleNamespace, headers: dict[str, str],
) -> None:
    fault = await rig.store.file_fault(**REAL)
    response = await _order(rig, fault.id, headers=headers)
    assert response.status_code == 401
    assert response.json()["detail"] in ("missing_or_malformed_authorization", "invalid_token")
    assert fault.status == "open" and _audited(rig) == []


async def test_a_token_in_the_query_string_is_not_a_captain_order(rig: SimpleNamespace) -> None:
    fault = await rig.store.file_fault(**REAL)
    response = await _order(rig, fault.id, headers={}, query=f"?token={TOKEN}")
    assert response.status_code == 403
    assert response.json() == {"detail": "fault_resolution_requires_bearer_header"}
    assert fault.status == "open" and _audited(rig) == []
    assert (await rig.client.get(f"/api/faults?token={TOKEN}")).status_code == 200


async def test_no_order_is_taken_while_no_crew_scope_token_is_configured(rig: SimpleNamespace) -> None:
    rig.runtime.config.auth.crew_scope_token = ""
    fault = await rig.store.file_fault(**REAL)
    for headers in ({}, CAPTAIN):
        response = await _order(rig, fault.id, headers=headers)
        assert response.status_code == 403
        assert response.json() == {"detail": "fault_resolution_requires_crew_scope_token"}
    assert fault.status == "open" and _audited(rig) == []


@pytest.mark.parametrize("body", [
    {"status": "dismissed"},
    {"status": "dismissed", "reason": ""},
    {"status": "dismissed", "reason": " \n\t "},
    {"status": "dismissed", "reason": "x" * 501},
    {"status": "open", "reason": "r"},
    {"status": "diagnosing", "reason": "r"},
    {"status": "dismissed", "reason": "r", "by": "captain"},
])
async def test_an_order_without_a_valid_status_and_reason_is_refused(
    rig: SimpleNamespace, body: dict[str, Any],
) -> None:
    fault = await rig.store.file_fault(**REAL)
    response = await _order(rig, fault.id, body)
    assert response.status_code == 422
    assert fault.status == "open" and _audited(rig) == []


async def test_a_reason_of_500_characters_is_stored_whole(rig: SimpleNamespace) -> None:
    fault = await rig.store.file_fault(**REAL)
    response = await _order(rig, fault.id, {"status": "dismissed", "reason": "x" * 500})
    assert response.status_code == 200
    assert fault.resolution == "Captain: " + "x" * 500


async def test_an_unknown_fault_is_404_and_a_fault_no_longer_open_is_409(rig: SimpleNamespace) -> None:
    response = await _order(rig, "abcdefabcdef")
    assert (response.status_code, response.json()) == (404, {"detail": "fault_not_found"})
    for settled, fields in (("repaired", REAL), ("dismissed", OTHER)):
        fault = await rig.store.file_fault(**fields)
        await rig.store.resolve(fault.id, status=settled, resolution="first")
        stamped = fault.resolved_at
        response = await _order(rig, fault.id)
        assert (response.status_code, response.json()) == (409, {"detail": "fault_not_open"})
        assert (fault.status, fault.resolution, fault.resolved_at) == (settled, "first", stamped)
    assert (await _order(rig, "BAD")).status_code == 422
    assert _audited(rig) == []


async def test_an_absent_fault_store_answers_503(rig: SimpleNamespace) -> None:
    rig.runtime.fault_report_store = None
    response = await _order(rig, "abcdefabcdef")
    assert (response.status_code, response.json()) == (503, {"detail": "fault_store_unavailable"})


async def test_the_live_records_leave_the_list_at_start_and_the_captain_dismisses_the_real_one(
    tmp_path: Path,
) -> None:
    db = tmp_path / "faults.db"
    store = await _started(db)
    live = [
        (await store.file_fault(tool_id="event_log_query", error_text=text, agent_id=agent)).id
        for text, agent in LIVE
    ]
    real = (await store.file_fault(**REAL)).id
    await store.stop()
    store = await _started(db)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(_runtime(store))), base_url="http://test",
        ) as client:
            listing = (await client.get("/api/faults", headers=CAPTAIN)).json()
            assert listing["total"] == 1 and [row["id"] for row in listing["faults"]] == [real]
            for fault_id in live:
                detail = (await client.get(f"/api/faults/{fault_id}", headers=CAPTAIN)).json()["fault"]
                assert detail["status"] == "dismissed"
            response = await client.post(
                f"/api/faults/{real}/resolution", headers=CAPTAIN,
                json={"status": "dismissed", "reason": "seen once"},
            )
            assert response.status_code == 200
            assert (await client.get("/api/faults", headers=CAPTAIN)).json()["total"] == 0
    finally:
        await store.stop()
    rows = _rows(db)
    assert {rows[fault_id][:2] for fault_id in live} == {("dismissed", CALLER_INPUT_RECLASSIFIED)}
    assert rows[real][:2] == ("dismissed", "Captain: seen once")


@pytest.mark.parametrize("audit_log", [None, _FailingAudit()])
async def test_an_order_stands_when_it_cannot_be_audited(
    rig: SimpleNamespace, caplog: Any, audit_log: Any,
) -> None:
    rig.runtime.audit_log = audit_log
    fault = await rig.store.file_fault(**REAL)
    caplog.set_level(logging.WARNING, logger="probos.routers.faults")
    response = await _order(rig, fault.id)
    assert response.status_code == 200 and fault.status == "dismissed"
    assert any(
        r.levelno == logging.WARNING and "BF-1010" in r.getMessage() and fault.id in r.getMessage()
        for r in caplog.records
    )
