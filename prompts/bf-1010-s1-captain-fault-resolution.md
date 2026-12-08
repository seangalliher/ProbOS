# BF-1010 (#1896) slice 1: the Captain dismisses a fault or marks it repaired through the API, and a fault store start dismisses faults that only record a caller's input error

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (bf1010)
**Status:** Ready to build from main `c0c0be83`.
**Number:** BF-1010 (#1896), already allocated. This item allocates none.
**Dependencies:** none. The in-flight batch (BF-1043, BF-1020, BF-1040) touches `cognitive/cognitive_agent.py`, `proactive.py`, `ward_room/threads.py`, `ward_room/cut_notice.py`, `earned_agency.py` and `config_models/emergence.py`; this slice touches none of them.
**Estimated tests:** 1 new file, `tests/test_bf1010_fault_resolution.py`: 31 test cases (18 functions, five of them parametrized with 4, 2, 3, 7 and 2 cases). No existing test changes.

## 1. Problem

- The Bridge lists every `open` or `diagnosing` fault (`routers/faults.py:173-192` over `FaultReportStore.list_open`, `fault_report.py:950-956`) and the Captain has no action on one. The faults router has two GET routes and no mutation (`routers/faults.py:173`, `:195`); `BridgeFaults.tsx` offers refresh, expand and paging.
- `FaultReportStore.resolve` (`fault_report.py:916-948`) moves a record to `repaired` or `dismissed`, keeps it, stamps `resolved_at` and emits `FAULT_RESOLVED`. Its one caller in `src/` is AD-1173's `verify_and_close` (`cognitive/repair_verification.py:266`), which marks a verified repair.
- The live store holds three `open` records, all `tool_id=event_log_query`, filed on 2026-10-31 and 2026-11-01 before AD-1356 S1.2 and BF-948 taught both detectors to skip an error that carries the tool's own caller-input or policy-refusal mark (`tools/protocol.py:94-115`; `fault_report.py:401`, `fault_detection.py:296`):

  | error_text | occurrences | recorded agent |
  |---|---|---|
  | `event_log_query_invalid:filter_required` | 9 | `data_analyst_science_data_analyst_0_...` |
  | `event_log_query_invalid:aggregate_filters` | 4 | `builder_builder_0_...` |
  | `event_log_query_invalid:window` | 6 | `security_officer_security_officer_0_...` |

  The detectors file no such record today, and nothing moves these three, so the Bridge shows a Faults section of three records that are caller errors.
- `file_fault` coalesces a new occurrence only onto an `open` or `diagnosing` record (`fault_report.py:760`); an occurrence of a `dismissed` signature takes the new-record branch (`:787-806`). No test pins that for `dismissed`; `tests/test_ad1169_fault_reports.py:171-180` pins it for `repaired`.

## 2. Solution

- **Start pass.** A module function `dismiss_caller_input_faults(store)` in `fault_report.py` lists `store.list_open()` and keeps the records `is_caller_input_error(tool_id, error_text)` marks. It moves each through `store.resolve(id, status="dismissed", resolution=CALLER_INPUT_RECLASSIFIED, expect_open=True)`, logs the count at INFO when it is at least 1, and returns it. A failure to list, or on one record, is logged at WARNING; the other records are still tried and nothing raises. `FaultReportStore.start()` awaits it after the persistence lock is released. A second start finds no such record.
- **Guard in `resolve`.** A keyword `expect_open: bool = False`. With it, `resolve` moves the record only while its status is `open` or `diagnosing` and returns None otherwise. The check and the change run under the observer lock `resolve` already holds. Without it, behaviour is the base's.
- **Route.** `POST /api/faults/{fault_id}/resolution`, body `{"status": "dismissed" | "repaired", "reason": "<text>"}`. After the router's `require_crew_scope`, a route dependency answers 403 while no crew-scope token is configured and 403 unless the request carries an `Authorization` header that starts with `Bearer `. The route moves the fault with `expect_open=True` and the resolution `Captain: <reason>`, appends one `fault_resolution` entry to the audit log, logs one INFO line, and answers 200 with `{id, status, resolution, resolved_at}`.
- **Recurrence** is unchanged and now pinned by a test, across a restart.

Rejected heavier designs, one line each:
- A per-fault actions table or an `actor` column: the audit log already holds the who and the why, and the stored resolution names the Captain.
- A single-use CSRF token as in `routers/config.py:50-71`: the bearer header is not ambient, so a second secret adds a read before every order and protects nothing more (D2).
- A reopen route: the issue does not ask for one, and a recurrence already opens a new record.

## 3. Decisions

- **D1. Authority.** The route is a Captain order like `routers/agent_stop.py:52-59` and `routers/identity.py:161-166`:
  - `require_crew_scope` answers 401 for a missing or wrong token once one is configured.
  - The route answers 403 `fault_resolution_requires_crew_scope_token` while none is configured, because `require_crew_scope` lets every caller through then (`routers/auth.py:55-56`).
  - A locked keyring answers 403 `crew_scope_token_unavailable` (`routers/auth.py:52-53`).
  - Crew agents hold no token, and their tools are refused loopback (`security/url_guard.py:193`).
- **D2. CSRF.** The route answers 403 `fault_resolution_requires_bearer_header` unless the request's `Authorization` header starts with `Bearer `.
  - When that header is present, `require_crew_scope` compared the header's token (`routers/auth.py:59-60`).
  - The query-string token AD-706a accepts for `<img>` reads (`routers/auth.py:61-69`) is refused for an order, because a link or a form can carry a URL and cannot set a header.
  - A page on another origin cannot set the header without a CORS preflight that the origin list refuses (`api.py:258-265`), and the token is not a cookie, so no browser attaches it.
- **D3. Shape.** One route with a body. The id is the 12-hex `fault_id` of the GET routes.
  - The reason is 1-500 characters as sent (the bound of `AgentStopRequest`, `routers/agent_stop.py:49`) and must hold text after its outer whitespace is stripped. The stripped text is what is stored and audited.
  - Unknown id: 404 `fault_not_found`.
  - A fault no longer `open` or `diagnosing`: 409 `fault_not_open`, record unchanged. A repeat would overwrite the first reason and time.
  - Absent or raising store: 503 `fault_store_unavailable`.
  - Response: 200 `{id, status, resolution, resolved_at}`, `Cache-Control: no-store`.
- **D4. Audit.** One `fault_resolution` audit entry, `{"v":1,"by":"captain","fault_id","signature","tool_id","status","reason"}`, through `runtime.audit_log.append`. It is log-and-degrade (AD-1196's `_audit`, `routers/identity.py:186-212`): an absent or failing log leaves the order standing with a WARNING. The INFO line carries the id and the status, not the reason. The store emits `FAULT_RESOLVED`; the route emits nothing.
- **D5. Start pass placement.** A module function, not a method: `FaultReportStore` has 15 direct methods, the `srp-size` limit (`scripts/check_architecture_principles.py:188`).
  - It runs after the `async with self._persistence_lock` block, because `resolve` writes through `fault_transaction`, which takes that lock (`fault_issue_filings.py:115`).
  - It runs on every start with a `db_path`; a cache-only store starts empty.
  - The repair path is wired later (`startup/finalize.py:3541`), and `expect_open` leaves any record that is no longer open.
- **D6. What a reclassified record holds:** status `dismissed`, resolution `caller input, reclassified under AD-1356 S1.2 / BF-948`, `resolved_at` the start's `time.time()`. Every other field is unchanged.
- **D7. No configuration setting.** The predicate is AD-1356's rule and the bounds are constants.

## 4. What reads the change

| Consumer | Where | Effect |
|---|---|---|
| AD-1173 verification | `cognitive/repair_verification.py:266` | Calls `resolve` without `expect_open`; unchanged. |
| Repair dispatcher | `cognitive/repair_dispatch.py:124-130` | Returns on `fault_resolved`; sees three more at the first live start. |
| Event persistence | `event_persistence.py:258` | Lists `FAULT_RESOLVED` as grandfathered, with no declared class, so `DurableEventRouter` does not admit it (`substrate/durable_events.py:59`); unchanged. |
| Issue filings | `fault_issue_filings.py:142`, `:194`, `:257` | `_read_fault` selects a fault by id, signature and tool with no status test, so `claim` and `decline` still accept a dismissed record; unchanged. |
| Fault reads | `routers/faults.py:173-232` | A dismissed or repaired record leaves the list; the detail shows its status. Code unchanged. |
| Bridge | `ui/src/components/BridgePanel.tsx:268-269`, `:532-542` | Hides the Faults section at a confirmed total of 0. Code unchanged. |
| AD-1207 replay tests | `tests/test_ad1207_fault_visibility.py` | No record they file carries a caller-input mark (A3); unchanged. |

## 5. Builder

None. Section 6 is emit-complete: the oracle applies every block in order. Each SEARCH occurs exactly once at the base.

## 6. Implementation

### Section 1: `src/probos/fault_report.py`

**P-FR-1** (`src/probos/fault_report.py`): the start pass, before the store class.

SEARCH:
```
        resolution=row[14] or "",
        observed_as=row[15] or "",
    )


class FaultReportStore:
```
REPLACE:
```
        resolution=row[14] or "",
        observed_as=row[15] or "",
    )


#: BF-1010 (#1896): the resolution a fault store start records on a caller-input fault it dismisses.
CALLER_INPUT_RECLASSIFIED = "caller input, reclassified under AD-1356 S1.2 / BF-948"


async def dismiss_caller_input_faults(store: "FaultReportStore") -> int:
    """BF-1010 (#1896): dismiss every ``open`` or ``diagnosing`` fault whose error ``is_caller_input_error`` marks.

    Such a fault was filed before AD-1356 S1.2 and BF-948 taught both detectors to skip a caller's
    input error and a policy's refusal; the detectors file none today, so nothing else moves it out
    of the Bridge list. Each record goes through ``FaultReportStore.resolve`` with ``expect_open``,
    so it keeps its data, gains ``CALLER_INPUT_RECLASSIFIED`` and the time, and emits
    ``FAULT_RESOLVED``; a record no longer open is left as it is. Returns the number moved.

    Log-and-degrade: a failure to list the faults, or on one record, is logged at WARNING and the
    other records are still tried. Nothing raises to the caller, so the store's start stands.
    """
    try:
        candidates = [
            report for report in store.list_open()
            if is_caller_input_error(report.tool_id, report.error_text)
        ]
    except Exception:
        logger.warning(
            "BF-1010: could not list the open faults to dismiss caller-input ones; "
            "they stay open until the next start", exc_info=True,
        )
        return 0
    moved = 0
    for report in candidates:
        try:
            done = await store.resolve(
                report.id, status="dismissed", resolution=CALLER_INPUT_RECLASSIFIED,
                expect_open=True,
            )
        except Exception:
            logger.warning(
                "BF-1010: could not dismiss caller-input fault %s; it stays open "
                "until the next start", report.id, exc_info=True,
            )
            continue
        if done is not None:
            moved += 1
    if moved:
        logger.info(
            "BF-1010: dismissed %d open fault(s) whose error marks the caller's input "
            "or a policy's refusal; each record is kept with its resolution", moved,
        )
    return moved


class FaultReportStore:
```

**P-FR-2** (`src/probos/fault_report.py`): `start()` runs the pass after the lock block.

SEARCH:
```
            raise

    async def _migrate_observed_as_column(self) -> None:
```
REPLACE:
```
            raise
        # BF-1010 (#1896): after the lock block, because ``resolve`` takes the persistence lock to write.
        await dismiss_caller_input_faults(self)

    async def _migrate_observed_as_column(self) -> None:
```

**P-FR-3** (`src/probos/fault_report.py`): `resolve` gains `expect_open`.

SEARCH:
```
    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
    ) -> FaultReport | None:
        """Move a fault out of ``open``. Returns None when nothing matched."""
        async with self._fault_observer.transition():
            report = self._cache.get(signature_or_id)
            if report is None:
                report = next(
                    (r for r in self._cache.values() if r.id == signature_or_id),
                    None,
                )
            if report is None:
                return None
            report.status = status
```
REPLACE:
```
    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
        expect_open: bool = False,
    ) -> FaultReport | None:
        """Move a fault out of ``open``. Returns None when nothing matched.

        BF-1010: with ``expect_open`` the fault moves only while its status is ``open`` or
        ``diagnosing``; otherwise it is left as it is and None is returned. The check and the
        change run under the same lock, so two such callers cannot both move one open fault.
        """
        async with self._fault_observer.transition():
            report = self._cache.get(signature_or_id)
            if report is None:
                report = next(
                    (r for r in self._cache.values() if r.id == signature_or_id),
                    None,
                )
            if report is None:
                return None
            if expect_open and report.status not in ("open", "diagnosing"):
                return None
            report.status = status
```

### Section 2: `src/probos/routers/faults.py`

**P-RF-1** (`src/probos/routers/faults.py`): the module docstring and imports.

SEARCH:
```
"""AD-1207: authenticated, read-only fault observations for the Bridge."""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from probos.cognitive.trace_analysis import analyse_trace, load_trace
from probos.diagnostic_safety import SanitisedTraceReader, sanitise_diagnostic_value
```
REPLACE:
```
"""AD-1207: authenticated fault observations for the Bridge.

BF-1010 (#1896): ``POST /api/faults/{fault_id}/resolution`` is the Captain's order to dismiss one
open fault or mark it repaired, with a reason; the record stays in the store.
"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from typing import Annotated, Any, Literal, Protocol, cast

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from probos.cognitive.trace_analysis import analyse_trace, load_trace
from probos.credential_store import crew_scope_token
from probos.diagnostic_safety import SanitisedTraceReader, sanitise_diagnostic_value
```

**P-RF-2** (`src/probos/routers/faults.py`): the order's request and response models.

SEARCH:
```
class FaultDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fault: FaultDetail
```
REPLACE:
```
class FaultDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fault: FaultDetail


class FaultResolutionRequest(BaseModel):
    """BF-1010: the Captain's order on one fault: the status it moves to and why."""

    model_config = ConfigDict(extra="forbid")
    status: Literal["dismissed", "repaired"]
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def reason_has_text(cls, value: str) -> str:
        """The reason without its outer whitespace; a reason of whitespace only is refused."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("reason_required")
        return stripped


class FaultResolution(BaseModel):
    """BF-1010: the fault after the Captain's order."""

    model_config = ConfigDict(extra="forbid")
    id: FaultID
    status: Literal["dismissed", "repaired"]
    resolution: str = Field(max_length=2000)
    resolved_at: float = Field(allow_inf_nan=False)
```

**P-RF-3** (`src/probos/routers/faults.py`): the store surface the order uses.

SEARCH:
```
    def get(self, signature_or_id: str) -> FaultReport | None: ...


def _warn_trace_unavailable() -> None:
```
REPLACE:
```
    def get(self, signature_or_id: str) -> FaultReport | None: ...


class FaultWriter(FaultReader, Protocol):
    """BF-1010: a fault store the Captain's order can move a fault in."""

    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
        expect_open: bool = False,
    ) -> FaultReport | None: ...


def _warn_trace_unavailable() -> None:
```

**P-RF-4** (`src/probos/routers/faults.py`): the Captain check and the audit entry.

SEARCH:
```
def _store(runtime: Any) -> FaultReader:
    store = getattr(runtime, "fault_report_store", None)
    if store is None:
        raise _unavailable()
    return store
```
REPLACE:
```
def _store(runtime: Any) -> FaultReader:
    store = getattr(runtime, "fault_report_store", None)
    if store is None:
        raise _unavailable()
    return store


# BF-1010 (#1896): the Captain's order on one fault.
_TOKEN_REQUIRED = "fault_resolution_requires_crew_scope_token"
_BEARER_REQUIRED = "fault_resolution_requires_bearer_header"
_AUDIT_CATEGORY = "fault_resolution"


async def _captain_order(request: Request, runtime: Any = Depends(get_runtime)) -> None:
    """BF-1010: admit a Captain order on a fault; runs after the router's ``require_crew_scope``.

    403 ``fault_resolution_requires_crew_scope_token`` while no crew-scope token is configured,
    because ``require_crew_scope`` lets every caller through then (AD-1343's rule). Then 403
    ``fault_resolution_requires_bearer_header`` unless the request carries an ``Authorization``
    header that starts with ``Bearer ``: the token AD-706a accepts in the query string is refused
    here, because a link or a form can carry a URL and cannot set that header.
    """
    if not crew_scope_token(runtime):  # AD-1343: no Captain order through an open gate
        raise HTTPException(status_code=403, detail=_TOKEN_REQUIRED)
    if not (request.headers.get("authorization") or "").startswith("Bearer "):
        raise HTTPException(status_code=403, detail=_BEARER_REQUIRED)


def _audit_resolution(runtime: Any, fault: FaultReport, *, status: str, reason: str) -> None:
    """Append the Captain's order to the audit log; log-and-degrade, never refuse (AD-1196's pattern)."""
    audit_log = getattr(runtime, "audit_log", None)
    if audit_log is None:
        logger.warning(
            "BF-1010: the Captain's order on fault %s took effect but is not audited: "
            "no audit log is wired", fault.id,
        )
        return
    detail = {
        "v": 1, "by": "captain", "fault_id": fault.id, "signature": fault.signature,
        "tool_id": fault.tool_id, "status": status, "reason": reason,
    }
    try:
        audit_log.append(
            category=_AUDIT_CATEGORY,
            detail=json.dumps(detail, sort_keys=True, separators=(",", ":")),
        )
    except Exception:
        logger.warning(
            "BF-1010: auditing the Captain's order on fault %s failed; the order itself stands",
            fault.id, exc_info=True,
        )
```

**P-RF-5** (`src/probos/routers/faults.py`): the route, after `get_fault`.

SEARCH:
```
    except Exception:
        raise _unavailable() from None
    response.headers["Cache-Control"] = "no-store"
    return FaultDetailResponse(fault=detail)
```
REPLACE:
```
    except Exception:
        raise _unavailable() from None
    response.headers["Cache-Control"] = "no-store"
    return FaultDetailResponse(fault=detail)


@router.post("/{fault_id}/resolution", response_model=FaultResolution)
async def record_fault_resolution(
    body: FaultResolutionRequest,
    response: Response,
    fault_id: str = Path(pattern=r"^[0-9a-f]{12}$"),
    runtime: Any = Depends(get_runtime),
    _captain: None = Depends(_captain_order),
) -> FaultResolution:
    """BF-1010: the Captain dismisses one open fault or marks it repaired, with a reason.

    The record stays in the store with ``Captain: <reason>`` as its resolution and leaves the
    Bridge list. 404 for an unknown id; 409 ``fault_not_open`` for a fault that is no longer
    ``open`` or ``diagnosing`` (its record is not changed); 503 while the store is absent or
    raises. The store emits ``FAULT_RESOLVED``; this route emits nothing.
    """
    store = cast(FaultWriter, _store(runtime))
    try:
        found = store.get(fault_id)
    except Exception:
        raise _unavailable() from None
    if found is None:
        raise HTTPException(404, "fault_not_found", headers={"Cache-Control": "no-store"})
    try:
        moved = await store.resolve(
            found.id, status=body.status, resolution=f"Captain: {body.reason}", expect_open=True,
        )
    except Exception:
        raise _unavailable() from None
    if moved is None:
        raise HTTPException(409, "fault_not_open", headers={"Cache-Control": "no-store"})
    result = FaultResolution(
        id=moved.id, status=body.status, resolution=moved.resolution,
        resolved_at=moved.resolved_at,
    )
    logger.info("BF-1010: the Captain moved fault %s to %s", moved.id, body.status)
    _audit_resolution(runtime, moved, status=body.status, reason=body.reason)
    response.headers["Cache-Control"] = "no-store"
    return result
```

### Section 3: tests

**P-T1010** CREATE: `tests/test_bf1010_fault_resolution.py`

```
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
    moved = await dismiss_caller_input_faults(_Snapshot(store, store.list_open(), failing=(first.id,)))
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
```

### Section 4: documentation

**P-DOC-1** (`docs/development/fault-visibility.md`): the order, before the privacy section.

SEARCH:
```
## Shared privacy boundary
```
REPLACE:
```
## The Captain's order on one fault (BF-1010)

`POST /api/faults/{fault_id}/resolution` takes `{"status": "dismissed" | "repaired", "reason": "..."}`.
The reason is 1 to 500 characters as sent and must hold text once its outer whitespace is
stripped. After the router's `require_crew_scope` (401 for a missing or wrong token), the route
answers 403 `fault_resolution_requires_crew_scope_token` while no crew-scope token is configured
and 403 `fault_resolution_requires_bearer_header` unless the token came in the
`Authorization: Bearer` header; the query-string token the reads accept is refused for an order.
It moves an `open` or `diagnosing` fault through `FaultReportStore.resolve` with `expect_open`,
stores `Captain: <reason>` as the resolution, appends one `fault_resolution` entry to the audit
log and answers 200 with `{id, status, resolution, resolved_at}`. An unknown id answers 404
`fault_not_found`; a fault no longer open answers 409 `fault_not_open` and is not changed; an
absent store answers 503. The record stays in the store and leaves the list. A later occurrence
of its signature opens a new record.

Each fault store start dismisses every `open` or `diagnosing` record whose error carries its own
tool's caller-input or policy-refusal mark (`is_caller_input_error`), with the resolution
`caller input, reclassified under AD-1356 S1.2 / BF-948`.

## Shared privacy boundary
```

### Section 5: trackers

**P-TR-1** (`PROGRESS.md`): directly under the title line (`PROGRESS.md:1`, once).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1010 (2026-12-08), #1896, slice 1 -- the Captain can dismiss a fault or mark it repaired through the API, and a fault store start dismisses faults that only record a caller's input error.**
- **Order.** New `POST /api/faults/{fault_id}/resolution` with `{"status": "dismissed" | "repaired", "reason": "<1-500 characters>"}`. It needs the crew-scope token in the `Authorization: Bearer` header: 401 for a missing or wrong token, 403 while no token is configured, 403 for a token in the query string. It moves an `open` or `diagnosing` fault through `FaultReportStore.resolve(..., expect_open=True)` with the resolution `Captain: <reason>`, appends a `fault_resolution` audit entry and answers 200; 404 for an unknown id, 409 for a fault no longer open, 503 without a store. The record stays in the store and leaves the Bridge list.
- **Start.** `FaultReportStore.start()` awaits `dismiss_caller_input_faults`: every `open` or `diagnosing` record whose error `is_caller_input_error` marks moves to `dismissed` with the resolution `caller input, reclassified under AD-1356 S1.2 / BF-948`, and the count is logged at INFO. A second start finds none. A failure is logged at WARNING and the start stands. The live store's three `event_log_query_invalid:*` records (filed 2026-10-31 and 2026-11-01) move at the next start.
- **Guard.** `resolve` takes `expect_open`: the record moves only while `open` or `diagnosing`, checked under the lock that makes the change. A new occurrence of a dismissed signature opens a new record, across a restart.
- **Not in this change.** The Bridge's two actions in `BridgeFaults.tsx` are slice 2. No record is deleted. Guard: `tests/test_bf1010_fault_resolution.py` (31 cases). Contract `prompts/bf-1010-s1-captain-fault-resolution.md`.
```

**P-TR-2** (`DECISIONS.md`): directly under the Era V heading. The SEARCH is the ASCII part of the heading (`DECISIONS.md:11`, once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1010 -- the Captain's order on one fault, and a store start that dismisses caller-input faults (2026-12-08, #1896)

- **Authority.** The order is a Captain order as the stop and identity-key routes are: the router's `require_crew_scope` (401 for a missing or wrong token), then 403 while no crew-scope token is configured (AD-1343's rule: no order through an open gate).
- **CSRF.** The route answers 403 unless the token came in the `Authorization: Bearer` header. The token is not a cookie, so no browser attaches it; another origin cannot set the header without a CORS preflight the origin list refuses; the query-string token AD-706a accepts for reads is refused because a link or a form can carry a URL. Rejected: `routers/config.py`'s single-use `X-Probos-CSRF` token (a second secret beside a credential that is already not ambient, module state, a read before every order); an Origin allowlist (it repeats CORS, and non-browser callers send none).
- **Shape.** One route with a body, not two verbs: one code path. A fault no longer `open` or `diagnosing` answers 409 and is not changed, because a repeat would overwrite the first reason and time. The reason is required (1-500 characters) because the record has no actor column; the stored resolution reads `Captain: <reason>`.
- **Audit.** One `fault_resolution` entry in the audit log (fault id, signature, tool, status, reason, `by: captain`), log-and-degrade as AD-1196's key actions. The store's `FAULT_RESOLVED` stays the one event; the route emits none.
- **Start pass.** A module function, `dismiss_caller_input_faults`, awaited at the end of `FaultReportStore.start()` after the persistence lock is released. Not a method: the class has 15 direct methods, the srp-size limit. Through `resolve(..., expect_open=True)`, not a raw UPDATE, so the event, the cache and the observer's candidate move with the row. Rejected: a startup step in `startup/communication.py` (a second owner the store tests do not reach).
- **Check and change.** `resolve`'s `expect_open` checks the status under the lock that makes the change, so two such callers cannot both move one open fault, and a record moved after the start pass listed it is left as it is.
- **Recurrence.** Unchanged: `file_fault` coalesces only onto an `open` or `diagnosing` record, so a dismissed signature's next occurrence opens a new record.
- **Reversal.** Revert the commit. Records already dismissed stay `dismissed` with their resolution; no record is deleted.
```

## 7. Tests

On the base source the new file fails at import (`CALLER_INPUT_RECLASSIFIED` and `dismiss_caller_input_faults` do not exist), so every case below fails on the base.

| # | Test | Cases | What it runs |
|---|---|---|---|
| T1 | `test_start_dismisses_only_the_caller_input_faults` | 1 | Real store over a file. A caller-input fault, a policy refusal and a `diagnosing` caller-input fault are dismissed with the text and a time at or after the start; the real fault stays open; one INFO line with the count 3; the rows on disk agree. |
| T2 | `test_a_second_start_changes_nothing` | 1 | Third start: rows identical, no BF-1010 log record. |
| T3 | `test_an_error_without_its_own_tools_mark_stays_open` | 4 | Another tool's mark, an empty `tool_id`, an empty error, the mark with nothing after it: each stays open across a start. |
| T4 | `test_a_failure_on_one_fault_leaves_it_open_and_the_pass_goes_on` | 1 | `resolve` raises for one id: count 1, that fault open, the other dismissed, a WARNING naming the id. |
| T5 | `test_start_completes_when_the_faults_cannot_be_listed` | 1 | `list_open` raises during start: start returns, the store loads and coalesces, a WARNING. |
| T6 | `test_the_pass_leaves_a_fault_moved_after_it_was_listed` | 1 | A listed fault repaired before the pass reaches it keeps `repaired`, `verified` and its time. |
| T7 | `test_a_new_occurrence_of_a_dismissed_signature_opens_a_fresh_record` | 1 | New id, occurrences 1, old record kept on disk; after a restart the list holds the new one. |
| T8 | `test_expect_open_moves_only_an_open_or_diagnosing_fault` | 1 | `expect_open` returns None for a `repaired` and for a `dismissed` fault and changes neither; it moves `diagnosing`. |
| T9 | `test_the_captain_moves_a_real_fault_with_a_reason_and_it_leaves_the_bridge_list` | 2 | `dismissed` and `repaired`: 200 body, stored `Captain: <stripped reason>`, list total 0, detail status, one audit entry with its exact detail. |
| T10 | `test_a_caller_without_the_crew_scope_token_is_refused` | 3 | No header, a wrong bearer, a Basic header: 401, fault open, no audit entry. |
| T11 | `test_a_token_in_the_query_string_is_not_a_captain_order` | 1 | `?token=` with no header: 403 `fault_resolution_requires_bearer_header`; the list read with `?token=` still answers 200. |
| T12 | `test_no_order_is_taken_while_no_crew_scope_token_is_configured` | 1 | No token configured, with and without a header: 403 `fault_resolution_requires_crew_scope_token`. |
| T13 | `test_an_order_without_a_valid_status_and_reason_is_refused` | 7 | Missing, empty, whitespace-only, 501-character reason; status `open`, `diagnosing`; an extra field: 422, fault open. |
| T14 | `test_a_reason_of_500_characters_is_stored_whole` | 1 | 200; resolution is `Captain: ` and 500 characters. |
| T15 | `test_an_unknown_fault_is_404_and_a_fault_no_longer_open_is_409` | 1 | 404 `fault_not_found`; 409 `fault_not_open` for a `repaired` and for a `dismissed` fault, each unchanged; 422 for `BAD`. |
| T16 | `test_an_absent_fault_store_answers_503` | 1 | 503 `fault_store_unavailable`. |
| T17 | `test_the_live_records_leave_the_list_at_start_and_the_captain_dismisses_the_real_one` | 1 | The three live-shaped records and a real one, a restart, then the real API: list total 1, detail `dismissed` for the three, the Captain's dismissal brings the total to 0, rows on disk agree. |
| T18 | `test_an_order_stands_when_it_cannot_be_audited` | 2 | No audit log, a raising audit log: 200, fault dismissed, a WARNING naming the fault. |

Total: 18 functions, 31 cases. No existing test changes.

## 8. Mutation table

Each mutant is applied to the post-build source alone, and the focused check is run.

| # | File | Mutant | Killed by |
|---|---|---|---|
| M1 | `fault_report.py` | `is_caller_input_error(report.tool_id, report.error_text)` in the pass -> `True` | T1, T3 |
| M2 | `fault_report.py` | the same -> `False` | T1, T17 |
| M3 | `fault_report.py` | `if expect_open and report.status not in ("open", "diagnosing"):` -> `if False:` | T6, T8, T15 |
| M4 | `fault_report.py` | `("open", "diagnosing")` in that guard -> `("open",)` | T1, T8 |
| M5 | `fault_report.py` | `expect_open=True,` in the pass -> `expect_open=False,` | T6 |
| M6 | `fault_report.py` | `if moved:` -> `if True:` | T2 |
| M7 | `fault_report.py` | delete `await dismiss_caller_input_faults(self)` | T1, T17 |
| M8 | `routers/faults.py` | `if not crew_scope_token(runtime):` -> `if False:` | T12 |
| M9 | `routers/faults.py` | `if not (request.headers.get("authorization") or "").startswith("Bearer "):` -> `if False:` | T11 |
| M10 | `routers/faults.py` | `if not stripped:` -> `if False:` | T13 (whitespace case) |
| M11 | `routers/faults.py` | `max_length=500` -> `max_length=5000` | T13 (501 case) |
| M12 | `routers/faults.py` | `max_length=500` -> `max_length=499` | T14 |
| M13 | `routers/faults.py` | `status: Literal["dismissed", "repaired"]` in `FaultResolutionRequest` -> `status: FaultStatus` | T13 (`open`, `diagnosing` cases) |
| M14 | `routers/faults.py` | delete the `_audit_resolution(...)` call | T9 |
| M15 | `routers/faults.py` | `resolution=f"Captain: {body.reason}"` -> `resolution=body.reason` | T9, T14, T17 |
| M16 | `routers/faults.py` | `status=body.status,` in the `resolve` call -> `status="dismissed",` | T9 (`repaired` case) |
| M17 | `routers/faults.py` | delete `if moved is None:` and its raise | T15 |
| M18 | `routers/faults.py` | delete `if found is None:` and its raise | T15 |
| M19 | `fault_report.py` | `report.status not in ("open", "diagnosing")` in that guard -> `report.status == "repaired"` | T8, T15 |

The start pass's second-start idempotence holds through two guards: `list_open`'s status filter and `expect_open`. Removing either alone leaves T2 green; M6 and M3 with M5 are the observable mutants.

## 9. Focused check and process facts

**Focused check:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1010_fault_resolution.py tests/test_ad1169_fault_reports.py tests/test_ad1205_fault_observer.py tests/test_ad1205_fault_paths.py tests/test_ad1206_issue_filing_store.py tests/test_ad1206_repair_issue.py tests/test_ad1207_fault_visibility.py tests/test_ad1172_repair_dispatch.py tests/test_ad1173_repair_verification.py tests/test_ad1164_continue_or_ask.py tests/test_ad1212_1216_approval_ui.py tests/test_ad1257_defect_follows_failure.py tests/test_ad1267_one_pending_approval_per_fault.py tests/test_ad1267_payload_fits_the_contract.py tests/test_ad1267_recurrence_is_emitted.py tests/test_ad1268_a_decision_is_a_standing_answer.py tests/test_ad1279_fault_finds_its_trace.py tests/test_ad1356_s1_input_errors.py tests/test_ad1356_s1_unknown_tools.py tests/test_bf965_unoffered_tool_refusal.py tests/test_distribution.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1256_store_registry.py tests/test_ad1270_dormant_classes.py -q -n 0`

**How the set was built:**
- Grep over `tests/` for `FaultReportStore|/api/faults|routers\.faults|fault_report_store\.resolve` gives the 20 test files above, plus `tests/fixtures/approval_ui_bridge.py`, which is a helper module that `test_ad1207_fault_visibility.py` drives.
- The new file is added.
- The checkers' own tests are added: `test_ad1270b_architecture_fitness.py`, `test_ad1256_store_registry.py` and `test_ad1270_dormant_classes.py`.
- **Limit:** a test that reaches the store or the router through a fully wired runtime without naming either is not in the set. The broad gate covers it.

**Expected counts after the change:**
- **Registry:** unchanged at `declarations=29, store modules=75, undeclared=46, baselined=46`. No store module is added; `fault_report.py` is already one.
- **Architecture:** unchanged at `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`.
  - `FaultReportStore` keeps 15 direct methods. Its body grows from 416 to about 426 lines, under the 500-line trigger.
  - The start pass is a module function.
  - `routers/faults.py` adds Pydantic models and a Protocol, none with more than 15 methods.
  - `routers/agent_stop.py:31` already imports `crew_scope_token` from the same router package, so the new import adds no layer finding.
  - No `src/` connection or task is added; the test's `sqlite3.connect` is outside `src/`.
- **Dormant classes:** unchanged. Pydantic models and Protocols are exempt (`scripts/check_dormant_classes.py:27`, `:59`).

**Configuration:** no setting added (D7). `config-profiles.yaml`, `config-facade-baseline.yaml`, `tests/test_ad1270e1_config_facade.py` and `tests/test_ad1152_agentic_correlation.py` are untouched.

**The ledger pair:** `scripts/gen_ad_ledger.py` regenerates it after the tracker blocks; it is not a block.

## 10. Review properties

- `dismiss_caller_input_faults` moves a record if and only if it is in `list_open()` and `is_caller_input_error(tool_id, error_text)` is True, and the record is still `open` or `diagnosing` when `resolve` holds the observer lock. It never raises `Exception`, and it logs INFO only for a count of at least 1.
- `FaultReportStore.start()` awaits the pass only after the `async with self._persistence_lock` block has completed without error. A pass failure cannot make `start()` raise.
- `resolve(..., expect_open=False)` behaves byte-for-byte as on the base. With `expect_open=True`, a record whose status is `repaired` or `dismissed` is returned as None with no field changed, no event emitted and no write.
- The route admits a request only when all of the following hold:
  - the router's `require_crew_scope` passed;
  - `crew_scope_token(runtime)` is non-empty;
  - the request's `Authorization` header starts with `Bearer `.
  
  Every refusal happens before any store read.
- The route stores exactly `Captain: ` followed by the stripped reason. It changes the fault only through `resolve` with `expect_open=True`, appends exactly one audit entry after a successful change and none otherwise, and emits no event.
- An audit failure or an absent audit log leaves the 200 answer and the stored change in place.
- The GET routes, their models and their auth are unchanged. A query-string token still admits a read.
- Only `fault_report.py`, `routers/faults.py`, the new test file, `docs/development/fault-visibility.md`, `PROGRESS.md`, `DECISIONS.md` and this contract change.

## 11. PR body

```
BF-1010 (#1896) slice 1: the Captain can dismiss a fault or mark it repaired through the API, and a fault store start dismisses faults that only record a caller's input error

What is true after this change:
- POST /api/faults/{fault_id}/resolution takes {"status": "dismissed" | "repaired", "reason": "<1-500 characters>"}. It needs the crew-scope token in the Authorization: Bearer header (401 missing or wrong token, 403 while no token is configured, 403 for a token in the query string). It moves an open or diagnosing fault through FaultReportStore.resolve with expect_open, stores "Captain: <reason>", appends a fault_resolution audit entry and answers 200; 404 unknown id, 409 a fault no longer open, 503 no store. The record stays in the store and leaves the Bridge list.
- Each fault store start dismisses every open or diagnosing record whose error carries its own tool's caller-input or policy-refusal mark, with the resolution "caller input, reclassified under AD-1356 S1.2 / BF-948", and logs the count at INFO. A second start changes nothing.
- A new occurrence of a dismissed signature opens a new record, across a restart.
- The Bridge's two actions (BridgeFaults.tsx) are slice 2.

Tests: tests/test_bf1010_fault_resolution.py (31 cases over a real store and the real router).

Live check after the Captain's restart: section 12 of prompts/bf-1010-s1-captain-fault-resolution.md.

Refs #1896 (slice 2 and the live check remain; the orchestrator ends the issue by hand).
```

## 12. Live check (after the merge and the Captain's restart)

1. **Restart.** The Captain restarts the vessel.
2. **Log.** The start log holds one INFO line: `BF-1010: dismissed 3 open fault(s) whose error marks the caller's input or a policy's refusal; each record is kept with its resolution`.
   - If the store gained records after 2026-11-01 03:27Z, the count may differ. The line names it.
3. **Bridge.** The Bridge shows no Faults section, because the list's total is 0 (`BridgePanel.tsx:269`, `:532`).
4. **The three records.** Each keeps its id, `tool_id=event_log_query`, error text, occurrences (9, 4, 6), recorded agent and first and last seen times. Each now holds:
   - `status=dismissed`;
   - `resolution=caller input, reclassified under AD-1356 S1.2 / BF-948`;
   - `resolved_at` equal to the restart's time.
   
   With the crew-scope token, `GET /api/faults/<id>` answers `"status": "dismissed"` for each.
5. **Second restart.** A later restart logs no BF-1010 line.
6. Record the result on #1896. The Captain's order from the Bridge is checked in slice 2. Without a configured crew-scope token, the route answers 403 `fault_resolution_requires_crew_scope_token`, which is expected.

## 13. What This Does NOT Change

- **The HXI:** `BridgeFaults.tsx`, `useFaultReports.ts`, `BridgePanel.tsx` and every other UI file (slice 2 owns `BridgeFaults.tsx`).
- **The fault reads:** `GET /api/faults`, `GET /api/faults/{fault_id}`, their models and their auth, including the AD-706a query-string token.
- **The detectors:** `detect_tool_defect`, `collect_tool_fault_batch` and `is_caller_input_error`.
- **The repair path:** `repair_verification.verify_and_close` (no `expect_open`), `repair_dispatch` and the AD-1172 approvals. A pending repair approval for a dismissed fault stays pending.
- **`resolve`'s persistence:** a failed write is still logged and swallowed by `resolve`. The cache moves and the row does not until a later start; for a caller-input record, the start pass repeats the move.
- **Records:** none is deleted.
- **Out of scope:** how a crew agent learns a tool's valid arguments, and why the AD-1172 repair approval did not appear for these faults.
- **Other systems:** the content firewall, the drift check, the stasis record, the Ward Room and episode tagging.
- **The in-flight batch's files:** `cognitive/cognitive_agent.py`, `proactive.py`, `ward_room/threads.py`, `ward_room/cut_notice.py`, `earned_agency.py`, `config_models/emergence.py`.
- **Configuration:** no setting.

## 14. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2).
- The AD/BF ledger pair is regenerated by `scripts/gen_ad_ledger.py` after them.
- No roadmap row: recent BF contracts (BF-1019, BF-1021) carry these two entries only.

## 15. Acceptance Criteria

1. Section 6 is applied as written; the oracle's files match it byte for byte.
2. The focused check (section 9) passes, and the new file fails at import on the base source.
3. M1-M19 are each killed by the tests named in section 8.
4. Registry and architecture counts equal those in section 9.
5. One broad gate with a receipt (the orchestrator's).
6. The live check (section 12) is recorded on #1896.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-08, main `c0c0be83`)

- `src/probos/fault_report.py`:
  - :49 `from probos.tools.protocol import is_caller_input_error`;
  - :61 `FaultStatus`;
  - :75-97 schema: `id` primary key, `signature` not unique, :94 signature index;
  - :508-531 `FaultReport`;
  - :554-572 `_row_to_report` (:570-572 the SEARCH of P-FR-1);
  - :575 `class FaultReportStore`;
  - :617-659 `start` (:635 the persistence lock, :641-659 the except branch ending in `raise`);
  - :661 `_migrate_observed_as_column`;
  - :700-711 `_load_cache` keys the cache by signature;
  - :713-814 `file_fault` (:760 the open/diagnosing branch, :787-806 the new-record branch, no caller-input check);
  - :916-948 `resolve` (:920 the observer lock, :931 `resolved_at`, :933 `forget`, :936 `fault_transaction`, :942-946 the swallowed write failure, :947 the event);
  - :950-956 `list_open`; :961-967 `get`.
- `FaultReportStore`'s 15 direct methods: `__init__`, `observe_tool_run`, `start`, `_migrate_observed_as_column`, `stop`, `_load_cache`, `file_fault`, `_resolve_identity`, `_persist_new`, `_persist_occurrence`, `resolve`, `list_open`, `get_by_tool`, `get`, `_emit_fault`.
- `src/probos/fault_detection.py:510-519`: `transition` (an `asyncio.Lock`) and `forget`.
- `src/probos/fault_issue_filings.py:111-130`: `fault_transaction` takes the lock it is given.
- `src/probos/tools/protocol.py`: :97 `CALLER_INPUT_ERROR_MARK = "_invalid:"`; :103 `POLICY_REFUSAL_MARK = " refused: "`; :106-115 `is_caller_input_error`.
- `src/probos/routers/faults.py`:
  - :1 docstring; :5-13 imports; :21-23 the router with `require_crew_scope`; :25 `FaultID`;
  - :71-73 `FaultDetailResponse`; :80-85 `FaultReader`; :95-107 `_unavailable` and `_store`;
  - :173-192 list; :195-232 detail (:229-232 the SEARCH of P-RF-5).
- `src/probos/routers/auth.py`: :31-72 `require_crew_scope`; :52-53 locked keyring, 403; :55-56 empty token passes; :59-60 header token; :61-69 query-string token; :71-72 401 `invalid_token`.
- `src/probos/routers/agent_stop.py`: :7-12 authority text; :31 `crew_scope_token` import; :44-49 `AgentStopRequest.reason` 1-500; :52-59 403 while no token.
- `src/probos/routers/identity.py`: :161-166 `_key_action_binding`; :186-212 `_audit` (log-and-degrade, `audit_log.append`).
- `src/probos/routers/config.py`: :50-71 the single-use CSRF store; :263-265 `X-Probos-CSRF`.
- `src/probos/api.py`: :258-265 CORS origins (localhost 5173 and 18900); :354, :403 the faults router registration.
- `src/probos/credential_store.py`: :501-512 `crew_scope_token` (config only without a `CredentialStore`); :515-521 `crew_scope_locked`.
- `src/probos/security/audit.py`: :88-89 `AuditLog` dataclass with defaults; :168 `append(self, *, category, detail)`; :182-190 `AuditEntry` with `category` and `detail`.
- `src/probos/security/url_guard.py:193`: loopback refused.
- `src/probos/cognitive/repair_verification.py:251-284`: `verify_and_close`, the one `src/` caller of `resolve` (:266).
- `src/probos/cognitive/repair_dispatch.py:124-130`: `fault_resolved` returns.
- `src/probos/events.py:245`: `FAULT_RESOLVED`. `src/probos/event_persistence.py:258`: the name is in the grandfathered set, with no declared class.
- `src/probos/fault_issue_filings.py:142`: `_read_fault`, called by `claim` (:194) and `decline` (:257); no status test.
- `src/probos/startup/communication.py:676-681`: the store is built and started. `src/probos/startup/finalize.py:3541`: the repair wiring.
- `ui/src/components/BridgePanel.tsx`: :268-269 `faultsKnown`, `faultsEmpty`; :532-542 the Faults section.
- `scripts/check_architecture_principles.py`: :155 source root `src`; :187-188 `SRP_MAX_BODY_LINES = 500`, `SRP_MAX_DIRECT_METHODS = 15`; :557-569 direct-method count.
- `scripts/check_dormant_classes.py`: :27, :59 Pydantic models and Protocols exempt.
- `tests/test_ad1207_fault_visibility.py`: :83-106 the test rig (`create_app`, `httpx.ASGITransport`); :198 `config.auth.crew_scope_token = "correct"`.
- `tests/test_ad1169_fault_reports.py:171-180`: repaired recurrence.
- `pyproject.toml:181`: `asyncio_mode = "auto"`.
- `docs/development/fault-visibility.md`: :41-42 the GETs never move a fault; :49 `## Shared privacy boundary` (once).
- `PROGRESS.md:1` `# ProbOS Progress` (once); `DECISIONS.md:11` Era V heading (`Civilization (Phases 31-36)` once).

## 17. Absence Verified (2026-12-08)

- **A1. CLAIM:** no `src/` code sets a fault to `diagnosing`.
  - RUN: Grep `"diagnosing"` over `src/probos`.
  - FOUND: `fault_report.py:61`, `:760`, `:953` only.
  - HOLDS: yes.
- **A2. CLAIM:** one `src/` caller of `FaultReportStore.resolve`.
  - RUN: Grep `fault_report_store\.resolve|faults\.resolve|store\.resolve\(|"diagnosing"` over `src/probos`.
  - FOUND: `cognitive/repair_verification.py:266`.
  - HOLDS: yes. The issue's "nothing in src/ calls it" is wrong; this caller passes no `expect_open`.
- **A3. CLAIM:** no existing test files a caller-input error text, so the start pass moves no existing test's record.
  - RUN: Grep `error_text=.*(_invalid:| refused: )` and `file_fault[^\n]*(_invalid|refused)` over `tests/`.
  - FOUND: none.
  - HOLDS: yes, for literal arguments. A text passed through a variable is covered by the focused check.
- **A4. CLAIM:** no route inventory pins the API's mutating routes.
  - RUN: Grep `/api/stops/\{agent_id\}/lift|/api/identity/keys/rotate` over the repository (not `prompts/`).
  - FOUND: `tests/test_ad1196_identity_keys_api.py`, `routers/agent_stop.py`, `DECISIONS.md`.
  - HOLDS: yes.
- **A5. CLAIM:** `FaultReportStore` has no architecture-baseline row.
  - RUN: Grep `FaultReportStore|fault_report|faults` in `docs/development/architecture-baseline.yaml`.
  - FOUND: none.
  - HOLDS: yes.
- **A6. CLAIM:** the Captain's other orders carry no CSRF token.
  - RUN: Grep `csrf|CSRF|X-Requested|Origin` over `src/probos/routers`.
  - FOUND: `config.py` (its own POST), `cloud_pickers.py` and `mcp_servers.py` (OAuth state), and `procedures.py:81` (text).
  - HOLDS: yes.
- **A7. CLAIM:** `FAULT_RESOLVED` has no declared persistence class, so `DurableEventRouter` does not admit it.
  - RUN: Grep `FAULT_RESOLVED` over `src/probos/event_persistence.py`.
  - FOUND: `:258` only, inside `GRANDFATHERED` (:119). It is in neither `DECLARATIONS` (:47) nor `OWNER_RECORDS` (:106). `is_routed` (:477) needs a declared `DURABLE` class, and `ROUTED_VALUES` (`substrate/durable_events.py:59`) holds the members for which it is true.
  - HOLDS: yes.

## 18. Check again at build time

- Each SEARCH of section 6 occurs exactly once at the build base.
- `FaultReportStore` still has 15 direct methods. If another change has added a method, the start pass stays a module function and nothing else changes.
- None of the in-flight batch's files is in this slice's footprint.

## 19. Prior Art and Blind Spots

- **Internal:**
  - AD-1343's stop routes and AD-1196's key routes define the Captain order on the API (token required, 403 at an open gate, an audit entry). Absorbed.
  - AD-1356 S1.2 and BF-948 define the caller-input mark. Absorbed as the start pass's only predicate.
  - AD-1267's dispatcher leaves `fault_resolved` alone (`repair_dispatch.py:124-130`). Kept.
- **External:**
  - The OWASP CSRF cheat sheet ([link](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)) counts a custom request header as a CSRF defence because only same-origin script can set it, with the caveat that CORS must not admit other origins. Adapted: the bearer header is that header, and `api.py:258-265` admits only local origins.
  - GitHub's code-scanning alerts record a dismissal with a reason and an optional comment ([link](https://docs.github.com/en/enterprise-server@3.17/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts)). Adapted: the status is the category and the reason text is required, because the fault record has no actor column.
  - `docs/research/reference-projects.md` (date used 2026-12-08) lists no project on fault triage or operator orders. The overdue rows are not relevant: considered, deferred.
- **Blind spots:**
  - A pending AD-1172 repair approval for a fault the Captain dismisses stays pending. If it is later approved and verified, `verify_and_close` moves the record to `repaired`. Considered, deferred.
  - `resolve` swallows a failed write. The route then answers 200 while the row stays open until a later start. A durable result from `resolve` (as `agent_stop` answers 503 for a stop not written) is a follow-up.
  - `_load_cache` keys the cache by signature with no `ORDER BY`. A restart keeps the later row in SQLite's rowid scan order, which T7 pins. An explicit order is a follow-up.
  - A record displaced from the cache by a recurrence is reachable on disk only, so the GET and the order answer 404 for its id. Considered, deferred.
  - The detail read shows no resolution text. Slice 2 may add it with the Bridge actions.

## 20. Later slices

- **Slice 2 (HXI lane): the Bridge's two actions.**
  - What it adds: on an expanded fault in `ui/src/components/bridge/BridgeFaults.tsx`, two actions ("Dismiss" and "Mark repaired") with a required reason field (1-500 characters).
  - How they call the API: a `crewScopeFetch` POST to `/api/faults/{id}/resolution`.
  - What each answer does in the UI:
    - 200 refreshes the list;
    - 409 refreshes and says the fault is no longer open;
    - 401 or 403 shows the token message the lessons panel uses;
    - 422 keeps the form with its message.
  - Tests: vitest cases in `ui/src/components/bridge/__tests__/BridgeFaults.test.tsx` over the transport the existing suite uses.
  - Live check: the Captain dismisses one real fault from the Bridge, and it leaves the list.
  - After that check, the orchestrator ends #1896 by hand.
