# BF-1066: the Captain layer applies active tool grant rows in issue order (#2143, G1 and G4)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Owning issue:** #2143 (OPEN), items **G1** (P2) and **G4** (P4). Wave 1, slice 2 of three under one gate (the Architect's consult, #2143 comment 7718068487: design holds; BF-1065, BF-1066, BF-1067 allocated; no AD number).
**Number:** BF-1066, allocated in that consult. `prompts/bf-1066*` and `tests/test_bf1066*` did not exist before this file (section 11, A8).
**Base read:** main `f2c01b63c` (BF-1062 complete; BF-1061's repair, #2146, included). Every anchor below is against that tree. The sibling slices change `cognitive_agent.py`, `config/skills/leadership-feedback/SKILL.md` (BF-1065) and `fault_report.py` (BF-1067); this slice touches none of them, so the three build in any order.
**Status:** ready to build. **Estimated tests:** 6 new functions, 11 collected cases, in `tests/test_bf1066_captain_layer_grant_order.py`. No existing test changes.
**Files changed:** `src/probos/tools/permissions.py`, `src/probos/tools/registry.py` (a comment), `src/probos/routers/agents.py` (a docstring and a comment: G4), the new test file. Nothing persisted changes (section 3, D4).

## 1. Problem

`ToolRegistry.resolve_permission`, layer 4 (`src/probos/tools/registry.py:328-339`), folds the agent's active rows for the tool in the order `ToolPermissionStore.get_active_grants_sync` returns them: a restriction lowers the level to `min(level, row)`, a grant raises it to `max(level, row)`. The fold is order-dependent: over a READ-for-all tool, `[WRITE grant, NONE restriction]` gives `none`, `[NONE restriction, WRITE grant]` gives `write`.

The store returns its cache in cache order (`permissions.py:190-201`). The cache order differs by path:

| Path | Order at the base | Anchor |
|---|---|---|
| running process, rows written since start | write order (`issue_grant` appends) | `permissions.py:151` |
| after a restart (`start()` -> `_load_cache`) | whatever order SQLite's plan visits rows: the query has no `ORDER BY`, and `idx_tag_active (revoked, expires_at)` can serve its `WHERE` | `permissions.py:35, 88-93` |

So the running process and a restart can apply the same rows in different orders. The measured case (BF-1061 review round 2, recorded as G1 (a)): a tool Off whose revoke fails, over an earlier timed WRITE grant, reads `none` in the running process and `write` after a store reopen. The route writes the Off before it revokes (`routers/agents.py:1856-1865`), so a revoke that raises leaves both rows active (`:1879`, Tier 3 propagate, `:1809`).

G4: two statements in `routers/agents.py` hold only on some paths. The `_revoke_superseded` docstring says each store "keeps the revoked row for audit" (`:1805-1806`): true for an on-disk store, false for a DB-less one, whose `revoke_grant` only drops the id from its cache (`permissions.py:165-174`; the same shape in `skill_grants.py:183` and `intent_grants.py:204`). The comment on the failed revoke says Off "leaves the tool off" (`:1859-1860`): true in the running process only, at the base.

## 2. Solution

One rule, applied on both read paths of the one store that feeds the fold: **active rows come back in issue order, `issued_at` ascending, ties in write order.**

1. `get_active_grants_sync` sorts the rows it returns by `issued_at` with Python's stable sort, so ties keep cache order, which is write order (D2).
2. `_load_cache` reads `ORDER BY issued_at, rowid`. `rowid` is the write order: rows are soft-revoked, never deleted (section 11, A1). After a reload the cache is already in issue order, and rows appended later go to its end.
3. A two-line comment at layer 4 states the order and what it means (Revision 1: the class is at 498 of the architecture check's 500-line limit, so the comment may add two lines); the two G4 statements are scoped.

The latest act decides, in the running process and after a restart alike. That is what the running process already did whenever stamps follow write order, so normal use sees no change.

Rejected, heavier or different:
- **A restriction wins** (the skills rule, `skill_catalog.py:404-406`): a later triage approval or console grant could no longer lift a Personnel Off. That changes an approval rule and is the Captain's call (decided in the consult; not reopened).
- **A triage approval supersedes a Personnel Off explicitly** (`capability_triage.py:872-878`, G1's third direction): it adds a writer-side rule the order rule makes unnecessary.
- **Sorting in the registry instead of the store:** every other reader of the rows (the Personnel GET, the route's own `tool_rows`, the crew verifier's projection) would still see two orders.
- **An index on `issued_at`:** the load reads every active row once at start, and the sync read sorts a handful of rows per call.

## 3. Decisions

- **D1 (decided, not reopened): issue order, the latest act wins.** The consult's G1 decision.
- **D2 (refines the consult's tie-break): ties keep write order, not row id.** The consult named `(issued_at, id)`. `id` is `uuid4` (`permissions.py:123`): two rows stamped in one clock tick would be applied in a random order. The vessel runs CPython 3.12.13 on Windows (`d:/ProbOS/.venv/pyvenv.cfg:4`), where `time.time()` follows the system tick rather than a microsecond clock, so same-tick stamps are reachable, and in tests common: `test_bf1061_capability_switch_effect.py:346-355` (T21) writes two rows back to back and asserts their order. With a stable sort and `ORDER BY issued_at, rowid`, a tie applies in write order on every path, and the issue order D1 decided is kept. This changes no approval rule; it is the tie-break of the rule already decided. (Probe P2 records the clock's resolution.)
- **D3: the scope of the order claim.** In issue order: the sync read (`get_active_grants_sync`, both forms: per tool and agent-wide) and the cache after a reload. Unchanged: `list_grants` with a database lists newest first (`permissions.py:210, 216`); its callers display rows or test for any peer grant (`capability_triage.py:751` -> `_peer_precedent`, `commands_tool_access.py:168, 216`), and none applies them in order (section 11, A9). `list_grants` without a database returns the cache (`:205-206`) as it stands: write order for rows written since the start, issue order for a cache that `_load_cache` built (a reloaded store). The sync read sorts the rows it returns (`active`), not the cache, so the two differ for rows written out of stamp order (follow-up F-2).
- **D4: nothing persisted changes.** No schema change, no index, no migration: the `ORDER BY` only reads. A store written by the old code has the same schema and `issued_at REAL NOT NULL` (`:28`) stamped by `time.time()` (`:130`), so the new read orders its rows by stamp and rowid. The old code reads a file written by the new code unchanged (it writes nothing new). On a live vessel whose store holds a failed-revoke pair (G1 (a)), the next restart reads the Off, as the running process did before it stopped.
- **D5: G4's two edits are text only.** The docstring scopes "keeps the revoked row" to on-disk stores. The comment now holds on both paths, with the one exception the clock allows: if the wall clock stepped back between the earlier grant and the Off, the Off carries the older stamp and the grant wins, in the running process and after a restart alike.

## 4. Consumers

`get_active_grants_sync` of `ToolPermissionStore` has 17 call sites in `src` (section 10; the method name is shared by five grant stores, 27 executable calls in all). The change alters the order it returns only where stamps do not follow write order. With the real clock, rows written by `issue_grant` have nondecreasing stamps (the clock stepping back mid-test aside), and the stable sort returns the same list as the base. So the consumers whose observed order can change are those that (a) replace the store module's clock, (b) reload a store from disk, (c) depend on how a fold treats a mixed order, or (d) scan the changed source text. Each file below is in the focused command.

| Test file | Exercises | Why it is listed |
|---|---|---|
| `tests/test_bf1066_captain_layer_grant_order.py` | all of it | new |
| `tests/test_ad423b_tool_permissions.py` | the store (DB-less and on disk, reload at `:459-499`), the registry's layer 4 with a stand-in store (`:222-243`) | the store's own suite; `_load_cache` round trip |
| `tests/test_bf1061_capability_switch_effect.py` | the route, the registry fold, on-disk reloads (T19 `:546`, T20 `:571`), row-order assertions (T21 `:342-355`), the failed revoke (T16 `:502-514`) | the switch this slice scopes the text of; T21 is the tie case D2 protects |
| `tests/test_ad854_capability_triage.py` | triage's `_agent_has_permission` (`capability_triage.py:139`) over on-disk stores (`:315`, `:365`) | named in the consult |
| `tests/test_ad1194_unified_capability_triage.py` | triage approval writes grants over on-disk stores (`:163`, `:1554`) | named in the consult; the "later grant lifts an Off" writer |
| `tests/test_ad983b_capability_enablement.py` | the Personnel route and GET over a DB-less store (`:203-214`) | named in the consult |
| `tests/test_ad1007_capability_gate.py` | a DB-less `ToolPermissionStore` beside the intent store (`:313`); its `_cache` appends (`:95-117`) are on `IntentGrantStore`, untouched | named in the consult |
| `tests/test_ad720b_chat_tool_grant.py` | the chat grant route (`routers/chat.py:1392`) issuing grants and reading them back | named in the consult |
| `tests/test_ad1241_mcp_offer_budget.py` | replaces `permissions_module.time` (`:22`, `:1660`), so its stamps come from a test clock | (a): the only other test that controls the stamps |
| `tests/test_ad1347_s1_agent_work.py` | an on-disk `tool_permissions.db` reopened on later calls (`:123`, `:137`) | (b) |
| `tests/test_ad894_tool_cert_api.py` | each client's lifespan starts the on-disk store, so `_load_cache` runs per client (`:79-98`); certification writes WRITE grants | (b), and the WRITE grants an Off is ordered against |
| `tests/test_ad889_commission_chain.py` | commissioning reads `get_active_grants_sync` before issuing (`commissioning.py:139`) over an on-disk store started and stopped more than once (`:124`, `:178-313`) | (b) |
| `tests/test_bf906_acm_commissioning.py` | the same commissioning read over an on-disk store (`:186`) | (b) |
| `tests/test_ad1346_admission_store_census.py` | AST-scans every string constant of `permissions.py` for SQL writes (`tests/fixtures/ad1346_store_census.py:44, 61-89, 182`) | (d): the `_load_cache` SQL literal changes (a `SELECT`, not a write) |

Checked and not listed: `tests/test_bf915_yeoman_and_training_templates.py` and `tests/test_bf917_template_skills_and_recommission.py` reload a store through `tests/fixtures/crew_template_world.py:65` but read only `list_grants` of an empty store (`:127`, `:344`, `:371`). `tests/test_ad1048_ard_access.py` and `tests/test_ad1049_ard_adoption.py` read agent-wide rows into `resolve_ard_access`, a restriction-first ladder that does not depend on order (`federation/ard/access.py:65-110`). The crew verifier's projection (`crew_verifier.py:305-331, 705-759`) passes its source's rows through in order, so it inherits the new order. No test pins the edited text or the files' line numbers (section 11, A5 and A6). The remaining files that build a real store write through `issue_grant` with the real clock and do not reload with mixed rows; the broad gate covers them.

## 5. Tests

New file `tests/test_bf1066_captain_layer_grant_order.py`. Async tests run under `asyncio_mode = "auto"` (`pyproject.toml:181`). T2 to T6 replace the store module's `time` (and, for ties, its `uuid`) the way `test_ad1241_mcp_offer_budget.py:1660` replaces the clock. The fixture `clock` sets `permissions_module.time` to an object whose `time()` returns `clock.now`; `permissions.py` reads `time.time()` only (`:87, 130, 164, 187`).

| Test | Premise (read in the code it drives) | Base | Head |
|---|---|---|---|
| **T1** `test_off_with_a_failed_revoke_over_an_earlier_timed_write_grant_reads_none_after_a_reopen` | On-disk store; a timed WRITE grant (`expires_at` an hour ahead); the route's tool Off (`set_agent_capability`, called as T19 calls it) with `revoke_grant` raising. The route writes the Off first (`agents.py:1861-1865`), then the revoke raises out of the route (`:1879`, `:1809`). Both rows stay active. In process the cache is `[WRITE, Off]` (write order; a same-tick stamp keeps it under the stable sort): `none`. Reopen: the base load has no `ORDER BY`. | **red** at the reopen: `assert <ToolPermission.WRITE: 'write'> == <ToolPermission.NONE: 'none'>` (G1 (a) as measured in round 2; the in-process asserts pass) | green: `ORDER BY issued_at, rowid` reloads `[WRITE, Off]` |
| **T2** `test_every_write_order_of_the_same_rows_reads_the_same_level[abc..cba]` (6 cases) | DB-less store, test clock. Rows a = WRITE grant at 1000, b = NONE restriction (Off) at 2000, c = READ grant at 3000, written in each of the 6 orders. Issue order a, b, c over READ-for-all: WRITE, NONE, READ = `read`. Asserts the level, then the ids per tool and agent-wide. | **5 red, 1 green.** The base applies write order: acb `none`, bac `write`, bca `write`, cab `none`, cba `write`, each `assert <ToolPermission.X> == <ToolPermission.READ: 'read'>`. `abc` (write order = issue order) is the green control. | all 6 `read`, ids `[a, b, c]` |
| **T3** `test_rows_stamped_in_one_tick_reload_in_write_order` | On disk, clock fixed (both stamps equal), ids replaced: the WRITE grant (timed) gets `"b-certified"`, the Off gets `"a-off"`, so id order is the reverse of write order. In process: `none`. Reopen. | **red** at the reopen: `write` (the base plan reads the standing Off before the timed grant, as in T1) | green: rowid breaks the tie: `[b-certified, a-off]`, `none` |
| **T4** `test_rows_stamped_in_one_tick_keep_write_order_in_process` | DB-less, same clock and ids as T3. | green (cache in write order) | green. Guard for D2: kills an `(issued_at, id)` sort key (M3) |
| **T5** `test_a_clock_step_back_reads_by_stamp_in_process_and_after_a_reopen` | On disk. The Off is written at 2000, then the clock steps back and an untimed WRITE grant is written at 1000. Issue order = stamp order: grant, Off = `none`. Asserts in process, after reopen, and the reloaded cache order through `list_grants` after `stop()` (no database: it returns the cache, `permissions.py:205-206`). | **red** in process: cache `[Off, WRITE]` gives `write` | green on all three |
| **T6** `test_a_later_grant_lifts_an_earlier_off` | DB-less. Off at 1000, READ grant at 2000 (a later triage approval or console grant). | green | green. Guard for D1: kills "a restriction wins" (M9) |

**Red-first** (the new file on the base `src`): **8 red** (T1, T2 x5, T3, T5) and **3 green** (T2[abc], T4, T6), each as above. T1 and T3 are red through the base's scan order. If the probe P1 finds them green at the base, SQLite took a rowid scan on that machine: T2 and T5 remain red-first and prove the in-process half, and the count becomes 6 red and 5 green. Report it; it is not a test defect.

**Why each red is red for the right reason:** T1 and T3 differ from their green form only in the reload order (their in-process asserts pass at the base). T2 and T5 differ only in the in-process order (no database in T2; T5's first assert precedes any reload).

### What the tests prove and do not prove

Proves: the sync read returns issue order for every write order (T2), per tool and agent-wide; a tie keeps write order in process (T4) and after a reload (T3); a reload and the running process apply the same order, including after a clock step back (T5); the regression case through the real route and a real reopen (T1); a later grant still lifts an earlier Off (T6).

Does not prove: which plan SQLite picks at the base (P1); the live vessel's rows (not read; D4 says what a restart does with them); the order of `list_grants` with a database (unchanged, D3); the skills, MCP, ARD and intent rules (different stores and rules, F-1); concurrent switches (G5); a store stand-in's own order (the crew verifier passes its source's order through, not tested here).

## 6. Implementation

Each SEARCH occurs exactly once in its base file. Files are `i/lf w/crlf`; keep LF.

### Section 1: `src/probos/tools/permissions.py`

**P-PERM-1** (`:82-91`, `_load_cache`)

SEARCH:
```python
    async def _load_cache(self) -> None:
        """Load all active grants into cache."""
        self._cache.clear()
        if not self._db:
            return
        now = time.time()
        async with self._db.execute(
            "SELECT * FROM tool_access_grants WHERE revoked = 0 AND (expires_at IS NULL OR expires_at > ?)",
            (now,),
        ) as cur:
```

REPLACE:
```python
    async def _load_cache(self) -> None:
        """Load all active grants into cache, in issue order.

        BF-1066 (#2143): ``ORDER BY issued_at, rowid``. ``rowid`` is the write
        order (rows are soft-revoked, never deleted), so a tie keeps write
        order. Without an ORDER BY, SQLite returns rows in whatever order its
        plan visits them, and a restart could apply them in a different order
        from the running process (see ``get_active_grants_sync``).
        """
        self._cache.clear()
        if not self._db:
            return
        now = time.time()
        async with self._db.execute(
            "SELECT * FROM tool_access_grants WHERE revoked = 0 AND (expires_at IS NULL OR expires_at > ?) "
            "ORDER BY issued_at, rowid",
            (now,),
        ) as cur:
```

**P-PERM-2** (`:178-201`, `get_active_grants_sync`)

SEARCH:
```python
    def get_active_grants_sync(
        self,
        agent_id: str,
        tool_id: str | None = None,
    ) -> list[ToolAccessGrant]:
        """Sync read from cache — zero I/O.

        Filters expired grants lazily (removes from cache on access).
        """
        now = time.time()
        active: list[ToolAccessGrant] = []
        expired_ids: list[str] = []
        for g in self._cache:
            if g.agent_id != agent_id:
                continue
            if tool_id is not None and g.tool_id != tool_id:
                continue
            if g.expires_at is not None and g.expires_at <= now:
                expired_ids.append(g.id)
                continue
            active.append(g)
        if expired_ids:
            self._cache = [g for g in self._cache if g.id not in expired_ids]
        return active
```

REPLACE:
```python
    def get_active_grants_sync(
        self,
        agent_id: str,
        tool_id: str | None = None,
    ) -> list[ToolAccessGrant]:
        """Sync read from cache — zero I/O.

        Filters expired grants lazily (removes from cache on access).

        BF-1066 (#2143): returns the rows in issue order, ``issued_at``
        ascending, ties in write order. The sort is stable and the cache keeps
        write order for equal stamps (``issue_grant`` appends; ``_load_cache``
        reads ``ORDER BY issued_at, rowid``). The registry's Captain layer
        applies the rows in this order, so the running process and a restart
        reach the same level.
        """
        now = time.time()
        active: list[ToolAccessGrant] = []
        expired_ids: list[str] = []
        for g in self._cache:
            if g.agent_id != agent_id:
                continue
            if tool_id is not None and g.tool_id != tool_id:
                continue
            if g.expires_at is not None and g.expires_at <= now:
                expired_ids.append(g.id)
                continue
            active.append(g)
        if expired_ids:
            self._cache = [g for g in self._cache if g.id not in expired_ids]
        active.sort(key=lambda g: g.issued_at)
        return active
```

(The SEARCH keeps the base's em dash in `Sync read from cache — zero I/O.`; the oracle matches it byte for byte. The new text is ASCII.)

### Section 2: `src/probos/tools/registry.py`

**P-REG-1** (`:328-331`, layer 4; comment only)

SEARCH:
```python
        # Layer 4: Captain override (grant up / restrict down)
        if self._permission_store:
            grants = self._permission_store.get_active_grants_sync(agent_id, tool_id)
            for grant in grants:
```

REPLACE:
```python
        # Layer 4: Captain override (grant up / restrict down)
        # BF-1066 (#2143): rows apply in the store's issue order (issued_at, ties in write
        # order), so a later grant lifts an earlier Off and a later Off lowers an earlier grant.
        if self._permission_store:
            grants = self._permission_store.get_active_grants_sync(agent_id, tool_id)
            for grant in grants:
```

### Section 3: `src/probos/routers/agents.py` (G4, text only)

**P-AGT-1** (`:1804-1808`, `_revoke_superseded` docstring)

SEARCH:
```python
    ``store`` is a ``ToolPermissionStore``, ``SkillGrantStore`` or
    ``IntentGrantStore``; each has ``revoke_grant(grant_id) -> bool`` and keeps
    the revoked row for audit. With an on-disk store, a row another writer
    revoked first returns ``False`` and is not reported. A DB-less store
```

REPLACE:
```python
    ``store`` is a ``ToolPermissionStore``, ``SkillGrantStore`` or
    ``IntentGrantStore``; each has ``revoke_grant(grant_id) -> bool``. An
    on-disk store (the kind production opens) keeps the revoked row for audit;
    a DB-less store keeps no row, it only drops the id from its cache (BF-1066,
    #2143 G4). With an on-disk store, a row another writer
    revoked first returns ``False`` and is not reported. A DB-less store
```

**P-AGT-2** (`:1856-1860`, the comment on the write order)

SEARCH:
```python
        # BF-1061: each switch writes one new row that carries the reason (the
        # store row is the durable record; the event is not persisted). Off is
        # a restriction at NONE (one at READ left a READ-for-all tool usable);
        # On is a standing grant at READ. Written first, so a failed revoke on
        # Off leaves the tool off.
```

REPLACE:
```python
        # BF-1061: each switch writes one new row that carries the reason (the
        # store row is the durable record; the event is not persisted). Off is
        # a restriction at NONE (one at READ left a READ-for-all tool usable);
        # On is a standing grant at READ. Written first, so a failed revoke on
        # Off leaves the tool off, in this process and after a restart: the
        # Captain layer applies rows in issue order and the Off is the newest
        # row (BF-1066, #2143 G4), unless the wall clock stepped back between
        # the writes.
```

### Section 4: `tests/test_bf1066_captain_layer_grant_order.py` (new file, full) (P-NEW-1)

```python
"""BF-1066 (#2143, G1): the Captain layer applies active tool grant rows in issue order.

Contract: prompts/bf-1066-captain-layer-grant-order.md. ``ToolPermissionStore``
returns active rows by ``issued_at``, ties in write order, in the running
process (``get_active_grants_sync``) and after a reopen (``_load_cache``), and
``ToolRegistry.resolve_permission`` applies them in that order, so the latest
Captain act decides the same way before and after a restart.

T1 drives the Personnel route over an on-disk store whose revoke fails. T2-T6
drive the store and the registry directly, with the store module's clock (and,
for ties, its id source) replaced, as ``tests/test_ad1241_mcp_offer_budget.py``
replaces the clock.
"""

from __future__ import annotations

import itertools
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos.tools.permissions as permissions_module
from probos.api_models import SetCapability
from probos.routers.agents import set_agent_capability
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, ToolResult, ToolType
from probos.tools.registry import ToolRegistry

_AGENT = "sci-1"
_TOOL = "open_tool"


class _StubTool:
    """A minimal ``Tool``: the route and the registry read only its metadata."""

    def __init__(self, tool_id: str) -> None:
        self._tool_id = tool_id

    @property
    def tool_id(self) -> str:
        return self._tool_id

    @property
    def name(self) -> str:
        return self._tool_id

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        return "BF-1066 probe tool"

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "string"}

    async def invoke(
        self, params: dict[str, Any], context: dict[str, Any] | None = None,
    ) -> ToolResult:
        return ToolResult(output="unused")


def _registry(store: ToolPermissionStore) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(_StubTool(_TOOL))  # no matrix: READ for every rank
    registry.set_permission_store(store)
    return registry


def _level(store: ToolPermissionStore) -> ToolPermission:
    return _registry(store).resolve_permission(_AGENT, _TOOL)


def _ids(rows: list[Any]) -> list[str]:
    return [r.id for r in rows]


class _Clock:
    """Stands in for the ``time`` module inside ``probos.tools.permissions``."""

    def __init__(self, now: float) -> None:
        self.now = now

    def time(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    fake = _Clock(1_000.0)
    monkeypatch.setattr(permissions_module, "time", fake)
    return fake


def _fixed_ids(monkeypatch: pytest.MonkeyPatch, *values: str) -> None:
    supply: Iterator[str] = iter(values)
    monkeypatch.setattr(
        permissions_module, "uuid", SimpleNamespace(uuid4=lambda: next(supply)),
    )


def _route_runtime(store: ToolPermissionStore) -> Any:
    """Only the attributes ``set_agent_capability`` reads for a tool switch."""
    agent = SimpleNamespace(id=_AGENT, agent_type="scientist")
    return SimpleNamespace(
        registry=SimpleNamespace(get=lambda agent_id: agent if agent_id == _AGENT else None),
        emit_event=lambda *args, **kwargs: None,
        tool_permission_store=store,
        tool_registry=_registry(store),
    )


# ===================== G1 (a): the regression case =========================

async def test_off_with_a_failed_revoke_over_an_earlier_timed_write_grant_reads_none_after_a_reopen(
    tmp_path: Path,
) -> None:
    """T1: #2143 G1's regression case, through the route and a real reopen."""
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    try:
        certified = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.WRITE,
            reason="certified", issued_by="captain", expires_at=time.time() + 3600.0,
        )
        assert _level(store) == ToolPermission.WRITE

        async def _failing_revoke(grant_id: str) -> bool:
            raise RuntimeError("BF-1066 probe: revoke failed")

        store.revoke_grant = _failing_revoke  # type: ignore[method-assign]
        with pytest.raises(RuntimeError, match="revoke failed"):
            await set_agent_capability(
                _AGENT, SetCapability(kind="tool", id=_TOOL, enabled=False),
                _route_runtime(store),
            )
        assert _level(store) == ToolPermission.NONE
        rows = store.get_active_grants_sync(_AGENT, _TOOL)
        assert [(r.id == certified.id, r.is_restriction, r.permission) for r in rows] == [
            (True, False, ToolPermission.WRITE),
            (False, True, ToolPermission.NONE),
        ]
        off_id = rows[1].id
    finally:
        await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        assert _level(reopened) == ToolPermission.NONE
        assert _ids(reopened.get_active_grants_sync(_AGENT, _TOOL)) == [certified.id, off_id]
    finally:
        await reopened.stop()


# ===================== issue order in the running process ==================

_ROWS: dict[str, tuple[float, ToolPermission, bool]] = {
    "a": (1_000.0, ToolPermission.WRITE, False),  # a certification grant
    "b": (2_000.0, ToolPermission.NONE, True),    # a Personnel Off
    "c": (3_000.0, ToolPermission.READ, False),   # a later grant (a triage approval)
}


@pytest.mark.parametrize(
    "write_order", ["".join(p) for p in itertools.permutations("abc")],
)
async def test_every_write_order_of_the_same_rows_reads_the_same_level(
    clock: _Clock, write_order: str,
) -> None:
    """T2: issue order a, b, c gives WRITE, then NONE, then READ, whatever the write order."""
    store = ToolPermissionStore(db_path="")
    await store.start()
    try:
        issued: dict[str, Any] = {}
        for key in write_order:
            stamp, permission, restriction = _ROWS[key]
            clock.now = stamp
            issued[key] = await store.issue_grant(
                _AGENT, _TOOL, permission, is_restriction=restriction, reason=key,
            )
        clock.now = 4_000.0
        assert _level(store) == ToolPermission.READ
        expected = [issued[key].id for key in "abc"]
        assert _ids(store.get_active_grants_sync(_AGENT, _TOOL)) == expected
        assert _ids(store.get_active_grants_sync(_AGENT)) == expected
    finally:
        await store.stop()


# ===================== ties: write order, not id order =====================

async def test_rows_stamped_in_one_tick_reload_in_write_order(
    tmp_path: Path, clock: _Clock, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T3: equal stamps reload in write order (rowid), not in id order or plan order."""
    _fixed_ids(monkeypatch, "b-certified", "a-off")
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    try:
        certified = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.WRITE,
            reason="certified", expires_at=clock.now + 3600.0,
        )
        off = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.NONE, is_restriction=True, reason="off",
        )
        assert certified.issued_at == off.issued_at
        assert _level(store) == ToolPermission.NONE
    finally:
        await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        assert _level(reopened) == ToolPermission.NONE
        assert _ids(reopened.get_active_grants_sync(_AGENT, _TOOL)) == ["b-certified", "a-off"]
    finally:
        await reopened.stop()


async def test_rows_stamped_in_one_tick_keep_write_order_in_process(
    clock: _Clock, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T4: equal stamps keep write order in the running process (a stable sort)."""
    _fixed_ids(monkeypatch, "b-certified", "a-off")
    store = ToolPermissionStore(db_path="")
    await store.start()
    try:
        await store.issue_grant(_AGENT, _TOOL, ToolPermission.WRITE, reason="certified")
        await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.NONE, is_restriction=True, reason="off",
        )
        assert _level(store) == ToolPermission.NONE
        assert _ids(store.get_active_grants_sync(_AGENT, _TOOL)) == ["b-certified", "a-off"]
    finally:
        await store.stop()


# ===================== the two paths agree =================================

async def test_a_clock_step_back_reads_by_stamp_in_process_and_after_a_reopen(
    tmp_path: Path, clock: _Clock,
) -> None:
    """T5: a row written later with an older stamp is applied first, on both paths."""
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    try:
        clock.now = 2_000.0
        off = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.NONE, is_restriction=True, reason="off",
        )
        clock.now = 1_000.0  # the wall clock stepped back
        certified = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.WRITE, reason="certified",
        )
        assert _level(store) == ToolPermission.NONE
        assert _ids(store.get_active_grants_sync(_AGENT, _TOOL)) == [certified.id, off.id]
    finally:
        await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        assert _level(reopened) == ToolPermission.NONE
        assert _ids(reopened.get_active_grants_sync(_AGENT, _TOOL)) == [certified.id, off.id]
    finally:
        await reopened.stop()
    # With no database, list_grants returns the cache as _load_cache built it.
    assert _ids(await reopened.list_grants()) == [certified.id, off.id]


# ===================== D1: the latest act decides ==========================

async def test_a_later_grant_lifts_an_earlier_off(clock: _Clock) -> None:
    """T6: a grant written after an Off lifts it (issue order, not 'a restriction wins')."""
    store = ToolPermissionStore(db_path="")
    await store.start()
    try:
        clock.now = 1_000.0
        await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.NONE, is_restriction=True, reason="personnel off",
        )
        clock.now = 2_000.0
        await store.issue_grant(_AGENT, _TOOL, ToolPermission.READ, reason="triage approval")
        assert _level(store) == ToolPermission.READ
    finally:
        await store.stop()
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-PERM-2: drop the sort | T2 (5 cases), T5 (in process) |
| M2 | P-PERM-2: `reverse=True` | T1 (in process), T2 (all 6), T5, T6; `test_bf1061_capability_switch_effect.py::test_tool_on_lifts_a_write_cap_and_keeps_a_full_grant` (row order). T4 passes under it: a stable sort keeps equal stamps in write order even with `reverse=True` |
| M3 | P-PERM-2: key `(g.issued_at, g.id)` (the consult's form) | T4 (`a-off` sorts first: `write`), T3 (the reloaded cache re-sorted by id) |
| M4 | P-PERM-2: sort only when `tool_id is not None` | T2 (the agent-wide assert, 5 cases) |
| M5 | P-PERM-1: drop the `ORDER BY` | T3 (plan order on equal stamps survives the stable sort: `write`), T5 (`list_grants` after `stop()`: `[off, certified]`) |
| M6 | P-PERM-1: `ORDER BY issued_at` (no `rowid`) | T3, provided SQLite's sorter keeps input order for ties (P3) |
| M7 | P-PERM-1: `ORDER BY issued_at DESC, rowid` | T5 alone (`list_grants` after `stop()` reads the cache as the load built it). T1 does not kill it: `get_active_grants_sync` sorts the rows again, so the load order never reaches the registry |
| M8 | P-PERM-1: `ORDER BY issued_at, id` | T3 (`a-off` < `b-certified`) |
| M9 | `registry.py` layer 4: apply grants first, then restrictions ("a restriction wins", the rejected rule) | T6, T2 (all 6: `none`) |

**Equivalent for the tests, not for the API:** sorting `self._cache` in place instead of `active`. `get_active_grants_sync` then returns the same list and every test here passes, but the DB-less `list_grants` would also be reordered for rows written out of stamp order, which no test pins (D3, F-2). **Totals:** 9 to kill. M9 mutates a line this contract does not change; it guards D1. One campaign of record against the overlay of section 6 on `f2c01b63c`, with each changed file's sha256; a Builder whose files match does not repeat it. The campaign's test set: the new file plus `tests/test_bf1061_capability_switch_effect.py`.

## 8. What This Does NOT Change

- `list_grants` with a database (newest first, `permissions.py:210, 216`) and its callers (D3).
- The skill, intent, department and clearance stores and their `_load_cache`s; `effective_entries_for_agent`'s "a restriction wins" (`skill_catalog.py:404-406`); the MCP and ARD ladders (`federation/ard/access.py:65-110`); the AD-1007 intent resolver (F-1, F-3).
- The Personnel route's behaviour, its event, and BF-1061's supersede rules (`agents.py:1866-1879`). The triage writer (`capability_triage.py:872-878`, not edited).
- The schema, the indexes, any migration (D4). No new event, config field or import across layers.
- G2, G3, G5, G6 of #2143 (other items; G3 is the HXI lane's).

## 9. Acceptance Criteria

1. Section 6 applies to `f2c01b63c`: every SEARCH once. After the build, `git status` shows only the four files of the header.
2. Red-first (the new file on the base `src`): 8 red, 3 green, each as section 5 names it; or 6 red and 5 green if P1 shows a rowid scan at the base (report which).
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M9 (M6 per P3).
5. `uvx ruff check` on the changed Python files is clean. `scripts/check_architecture_principles.py --check` reports nothing new: no function or method is added to `src`.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command** (the worktree's `src` first on the path):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1066_captain_layer_grant_order.py tests/test_ad423b_tool_permissions.py tests/test_bf1061_capability_switch_effect.py tests/test_ad854_capability_triage.py tests/test_ad1194_unified_capability_triage.py tests/test_ad983b_capability_enablement.py tests/test_ad1007_capability_gate.py tests/test_ad720b_chat_tool_grant.py tests/test_ad1241_mcp_offer_budget.py tests/test_ad1347_s1_agent_work.py tests/test_ad894_tool_cert_api.py tests/test_ad889_commission_chain.py tests/test_bf906_acm_commissioning.py tests/test_ad1346_admission_store_census.py -q -n 0
```

(14 files: the consult's 7, the new file, and 6 added in section 4.)

## 10. Verified Against Codebase (2026-12-14, `f2c01b63c`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git log --oneline -3
  f2c01b63c Merge pull request #2157 ... (BF-1062 complete)
git ls-files --eol src/probos/tools/permissions.py src/probos/tools/registry.py src/probos/routers/agents.py
  i/lf w/crlf for all three
Read src/probos/tools/permissions.py (whole file, 219 lines)
  28: issued_at REAL NOT NULL,
  33-35: idx_tag_agent, idx_tag_tool, idx_tag_active ON tool_access_grants(revoked, expires_at)
  75: await self._load_cache()                      (start)
  82-93: _load_cache: SELECT ... WHERE revoked = 0 AND (...) with no ORDER BY; appends per row
  123: id=str(uuid.uuid4()),
  130: issued_at=time.time(),
  151: self._cache.append(grant)
  165-174: revoke_grant: DB UPDATE only if self._db; then drops the id from the cache
  178-201: get_active_grants_sync: cache order, lazy expiry
  205-206: list_grants: if not self._db: return list(self._cache)
  210, 216: ORDER BY issued_at DESC
Read src/probos/tools/registry.py:280-341
  328: # Layer 4: Captain override (grant up / restrict down)
  330: grants = self._permission_store.get_active_grants_sync(agent_id, tool_id)
  332-339: restriction -> min, grant -> max
grep -n "_PERMISSION_ORDER" src/probos/tools/protocol.py
  44-50: NONE 0, OBSERVE 1, READ 2, WRITE 3, FULL 4
grep -n "class ToolAccessGrant|frozen|issued_at" src/probos/tools/protocol.py
  317: @dataclass(frozen=True)   318: class ToolAccessGrant:   333: issued_at: float = 0.0
grep -n "def register(" src/probos/tools/registry.py     158
grep -n "set_permission_store" src/probos/tools/registry.py   126-128
Read src/probos/routers/agents.py:1801-1917
  1801: async def _revoke_superseded(store: Any, rows: list[Any]) -> list[str]:
  1805-1806: "... and keeps the revoked row for audit."
  1809: A store exception propagates (Tier 3).
  1855: tool_rows = perms.get_active_grants_sync(agent_id, req.id)
  1859-1860: "Written first, so a failed revoke on Off leaves the tool off."
  1861-1865: issue_grant(... NONE ..., is_restriction=not req.enabled ...)
  1879: revoked_ids = await _revoke_superseded(perms, tool_superseded)
grep -n "class SetCapability" src/probos/api_models.py    472
grep -n "if self._db|if not self._db|async def revoke_grant|async def list_grants" src/probos/cognitive/{intent_grants,skill_grants}.py
  skill_grants.py:180, 183, 217, 219   intent_grants.py:201, 204, 285, 287
Read src/probos/cognitive/crew_verifier.py:305-331, 705-759, 1029-1049
  311-331: _SessionPermissionStore.get_active_grants_sync returns the source's rows, detached, in order
  716-759: for grant in value: ... detached.append(replace(grant, tool_id=tool_id))
grep -n "\.get_active_grants_sync\(|ToolPermissionStore\(|_permission_store" src/
  17 call sites of ToolPermissionStore.get_active_grants_sync (27 executable calls of the method name across the tool, skill,
  intent, department and clearance stores, enumerated by AST at the head): registry.py:330, capability_triage.py:139,
  commissioning.py:139, agentic_dispatch.py:3162, ard/access.py:139, crew_verifier.py:325,1035, mcp_workbench.py:366,
  routers/agents.py:1264,1855, routers/crew.py:138,387, routers/tools.py:78, routers/ard.py:429,450,
  routers/mcp_servers.py:1002,1087
Read src/probos/cognitive/capability_triage.py:131-142, 749-754
  139: grants = permission_store.get_active_grants_sync(agent_id, tool_id); 140: any(...)
  751: grants = await permission_store.list_grants(active_only=True) -> _peer_precedent
Read src/probos/federation/ard/access.py:65-110, 139: restriction-first ladder; order-independent
Read tests/test_bf1061_capability_switch_effect.py:1-280, 320-650
  101-107 _tool_registry; 152-159 _route_runtime; 342-355 T21 row order; 502-514 T16; 546-568 T19; 571-607 T20
Read tests/test_ad423b_tool_permissions.py:200-499   222-243 stand-in store; 459-499 reload round trip
Read tests/test_ad1241_mcp_offer_budget.py:1640-1690
  1660: monkeypatch.setattr(permissions_module, "time", SimpleNamespace(time=lambda: permission_clock[0]))
Read tests/test_ad894_tool_cert_api.py:60-104      79-94 lifespan start/stop; 97-98 on-disk store
grep -n "ToolPermissionStore\(" tests/   133 hits in 70 files (section 4 sorts them)
grep -n "asyncio_mode" pyproject.toml   181: asyncio_mode = "auto"
Read d:/ProbOS/.venv/pyvenv.cfg   4: version_info = 3.12.13
gh issue view 2143 --json body   section G: G1 and G4 text as quoted in section 1
```

## 11. Absence Verified (2026-12-14)

```
A1 CLAIM: nothing but permissions.py writes tool_access_grants, and nothing deletes from it (rowid = write order)
   RUN:   grep -n "tool_access_grants" src/
   FOUND: permissions.py:20, 33, 34, 35, 89 (SELECT), 135 (INSERT), 167 (UPDATE), 210, 216 (SELECT)
   HOLDS: yes: one INSERT, one UPDATE, no DELETE

A2 CLAIM: nothing VACUUMs a store (VACUUM may renumber rowids of a table without INTEGER PRIMARY KEY)
   RUN:   grep -n "VACUUM|vacuum" src/
   FOUND: none
   HOLDS: yes

A3 CLAIM: ToolPermissionStore._load_cache runs only from start()
   RUN:   Read permissions.py (whole file)
   FOUND: :75 (call in start), :82 (definition)
   HOLDS: yes

A4 CLAIM: no test writes into a ToolPermissionStore's _cache directly
   RUN:   grep -n "_cache\b.*(append|=|extend|insert)|_cache\[" tests/ --glob "*.py"
   FOUND: test_ad1007_capability_gate.py:95-117 (IntentAccessGrant into IntentGrantStore); the rest are other caches
   HOLDS: yes

A5 CLAIM: no test pins the text this contract edits
   RUN:   grep -n "leaves the tool off|grant up / restrict down|Captain override \(grant|the revoked row for audit|keeps\s+the revoked|SELECT \* FROM tool_access_grants|issue order" tests/
   FOUND: test_bf1061_capability_switch_effect.py:503 (T16's own docstring)
   HOLDS: yes

A6 CLAIM: no test anchors a line number in these files
   RUN:   grep -n "(registry|permissions)\.py:\d|agents\.py:1[78]\d\d" tests/
   FOUND: none
   HOLDS: yes

A7 CLAIM: no doc states the Captain layer's order
   RUN:   grep -n "restrict down|grant up|Captain override" docs/
   FOUND: general mentions only (crew-capability-architecture.md:425, 813; tool-taxonomy.md:361, 412, 496)
   HOLDS: yes: no doc edit

A8 CLAIM: the prompt and test names are new
   RUN:   Glob prompts/bf-106[5-9]*
   FOUND: none on this base
   HOLDS: yes

A9 CLAIM: no caller of list_grants applies its rows in order
   RUN:   grep -n "\.list_grants\(" src/
   FOUND: capability_triage.py:751 (_peer_precedent: any), commands_tool_access.py:168 (id match), :216 (display),
          commands_clearance.py:136, 183 and mcp_departments.py:101 (other stores)
   HOLDS: yes

A10 CLAIM: only one other test controls the permission store's clock
   RUN:   grep -n "permissions_module|issued_at" tests/ --glob "*.py"
   FOUND: test_ad1241_mcp_offer_budget.py:22, 1660; issued_at in other files is on other stores or stand-in grants
          (test_ad1048_ard_access.py:49 builds ToolAccessGrant for the ARD ladder; test_ad423b:235 for a MagicMock store)
   HOLDS: yes
```

## 12. Check again at build time (probes for the orchestrator)

- **P1 (first):** run T1 and T3 on the base `src` (the new file only). Expected red at the reopen with `write`. If green, SQLite took a rowid scan: record it and use the 6 red / 5 green count (section 5). The design does not depend on it.
- **P2:** `d:/ProbOS/.venv/Scripts/python.exe -c "import time; print(time.get_clock_info('time'))"`: record the resolution behind D2.
- **P3:** M6 is killed only if SQLite's sorter keeps input order for equal keys. If M6 survives, record it as equivalent on this SQLite build, not as a test gap.
- **P4:** after the build, `git diff --stat` lists the four files only.

## 13. Prior Art and Blind Spots

- **Internal.** BF-1061's contract (`prompts/bf-1061-capability-switch-tool-off-skill-on.md`, follow-ups and gap G3) recorded the order question; the consult decided it. The skills rule (`skill_catalog.py:404-406`) and the ARD/MCP ladder (`access.py:65-91`) are restriction-first; this slice leaves them as they are (F-1).
- **External, not searched.** The rule is decided, and the remaining question (a total order that both paths reproduce) is ProbOS store plumbing. Two textbook analogues informed D2: last-writer-wins registers break timestamp ties with a second key, and for one writer process the write sequence (here `rowid`) is the key that keeps the writer's own order; deny-overrides policy engines are the "restriction wins" alternative the consult rejected. `docs/research/reference-projects.md` was not consulted for overdue rows (no external search spent).
- **Blind spots.** (1) Same-tick stamps on Windows CPython 3.12 (D2). (2) A clock stepped back between writes: both paths now apply the older-stamped row first and agree (T5); the Off of a switch can then lose to the grant it was meant to supersede (scoped in P-AGT-2). (3) A row with a non-numeric `issued_at` would make the sync sort raise `TypeError`. No writer produces one (A1: one INSERT, from `time.time()`), but SQLite's REAL affinity would accept text from a hand edit (F-4). (4) Rows in a live store: not read; a restart now reads them in issue order (D4).

## 14. Rollout

Commits (no `AD-` or `BF-` token in any subject):

1. `#2143: the build prompt of wave 1 slice 2: the Captain layer applies tool grant rows in issue order (Refs #2143)` (this file).
2. `#2143: the tool permission store returns active rows in issue order, so a restart reads the same Captain decision as the running process (Refs #2143)` (`permissions.py`, `registry.py`, `agents.py`, the new test file).
3. `#2143: the tracker entries of wave 1 slice 2 (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1066 (2026-12-14), #2143 G1 and G4 -- the Captain layer applies tool grant rows in issue order.**
- **Cause.** The registry's Captain layer applies each active tool grant or restriction in the order the permission store returns it. The store returned its cache in write order while running, but in the database's scan order after a restart. A tool Off whose revoke failed, over an earlier timed WRITE grant, read `none` while running and `write` after a restart.
- **Change.** `ToolPermissionStore.get_active_grants_sync` returns the active rows by `issued_at`, ties in write order, and the load at start reads `ORDER BY issued_at, rowid`. The running process and a restart now apply the same rows in the same order: the latest act decides. Two statements in the Personnel route now say where each holds (G4).
- **The Captain sees.** No change in normal use: the running process already applied rows in write order. After a restart, a Personnel Off whose revoke failed still reads Off. A grant written after an Off (a triage approval, a console grant) still lifts it, as it did while running; whether a restriction should win instead stays the Captain's call.
- Tests `tests/test_bf1066_captain_layer_grant_order.py` (6; 11 collected).
```

DECISIONS.md entry:
```
### BF-1066 -- tool grant rows apply in issue order, the latest act decides (2026-12-14, #2143)
- **The rule.** The registry's Captain layer applies an agent's active tool grants and restrictions in issue order: `issued_at` ascending, ties in write order. The permission store returns that order on both paths that feed the layer: the sync read in the running process and the cache it loads at start. Each row moves the level from where the earlier rows left it, so a later grant lifts an earlier Off and a later Off lowers an earlier grant. The listing with a database (`list_grants`) still shows newest first, and no caller applies it in order.
- **Rejected.** A restriction wins (the skills rule): a later triage approval could no longer lift a Personnel Off, which changes an approval rule (the Captain's call). Ties broken by row id: ids are random, so two rows stamped in one clock tick would apply in a random order. An index on `issued_at`: the load reads every active row once at start, and the sync read sorts a handful of rows.
```

**The PR:** for example `#2143 wave 1: the Captain layer applies tool grant rows in issue order` (with the sibling slices' titles if one PR carries the wave). Body: `Refs #2143`, what it proves (section 5), the focused result, the red-first count and P1's outcome, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed)

- **F-1:** four precedence rules coexist for Captain rows: the tool registry (issue order, this slice), skills (a restriction wins, `skill_catalog.py:404-406`), MCP and ARD (restriction first within scope and origin, `access.py:65-91`), and the intent gate (`intent_grants.py:246, 276`, not read here). One documented table would let the Captain see which rule a switch meets.
- **F-2:** `list_grants` lists newest first with a database and returns the cache as it stands without one: write order for rows written since the start, issue order for a cache that `_load_cache` built (`permissions.py:205-216`). Cosmetic.
- **F-3:** the other grant stores' `_load_cache`s have no `ORDER BY` either. Harmless where the rule ignores order (skills); whether the intent resolver depends on order was not read.
- **F-4:** a hand-edited row with a non-numeric `issued_at` would make the sync sort raise. Only relevant if a tool ever writes the table outside `issue_grant`.
- **G1 premise drift:** the issue cites `registry.py:331-339`; the layer starts at `:328` (comment) and the loop is `:331-339`, as cited. `permissions.py:88-90` and G4's `:205-206`, `skill_grants.py:219-220` hold on this base.

## Revision 1 (2026-12-15, build time, by the orchestrator: one text amendment and the measured results; no design change)

Measured by the orchestrator on 2026-12-15 on scratch checkouts of main `f2c01b63c5fe` (the red base) and of main plus the emits of this wave's three slices (the green lab; the oracle applied to each prompt alone and to the three together gives identical files), one process at a time per checkout at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked. The three slices were measured in parallel, each in its own pair of checkouts, after another lane's gate had ended.

1. **The architecture check (a premise of section 9, criterion 5, that did not hold; amended).** P-REG-1 as first drafted added a seven-line comment inside `class ToolRegistry`. The class spans 498 lines at the parent, and `scripts/check_architecture_principles.py` triggers `srp-size` for a class body over 500 lines: at the first head the check failed with `TRIGGER DRIFT [srp-size] probos.tools.registry::ToolRegistry: baseline records ['methods'], tree now shows ['lines', 'methods']` (span 505). A comment cannot be allowed to add a violation to a baselined class, and updating the baseline row would record new debt for a change that adds no code, so the REPLACE of P-REG-1 is now two comment lines (span 500, which is not over the limit): "rows apply in the store's issue order (issued_at, ties in write order), so a later grant lifts an earlier Off and a later Off lowers an earlier grant." Solution item 3 says so. The dropped sentence (a store stand-in passes its source's order through) stays in section 4. At this head the check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`. Nothing else in section 6 changed; the focused results below are from the amended head.
2. **The oracle, as laid:** 5 edits and one new file in 4 files (the oracle prints "6 edits (1 new files)"): `src/probos/tools/permissions.py` +18 -2; `src/probos/tools/registry.py` +2 (was +7); `src/probos/routers/agents.py` +8 -3; the new test file 301 lines.
3. **Lint.** ruff and pyflakes report the same counts at the parent and at the head on every changed Python file (`permissions.py` 0 and 0, `registry.py` 14 and 1, `agents.py` 61 and 1) and 0 and 0 on the new test file; the store registry check and the three config checks pass.
4. **Red-first, run (P1).** The new file against the parent's `src`: **8 failed and 3 passed** of 11, each red with the failure the table names (T1 and T3 at the reopen: `WRITE == NONE`; T2 acb `none`, bac `write`, bca `write`, cab `none`, cba `write`, each against `READ`; T5 in process: `WRITE == NONE`); T2[abc], T4 and T6 pass. So on this machine (SQLite 3.50.4) the base query reads the rows through `idx_tag_active` (its plan is `SEARCH tool_access_grants USING INDEX idx_tag_active (revoked=?)`, which visits standing rows with no expiry before timed ones), and the count stays 8 red and 3 green.
5. **Probes P2 and P3.** P2: `time.get_clock_info('time')` is `GetSystemTimeAsFileTime()` with resolution 0.015625 s on Python 3.12.13, so same-tick stamps are reachable (D2). P3: SQLite's sorter keeps the input order for equal keys (`ORDER BY issued_at` over two equal stamps returned the plan order, `a-off` before `b-certified`), so M6 is killed by T3.
6. **The mutation campaign, run** with the new file and `tests/test_bf1061_capability_switch_effect.py` for each mutant (control: 34 passed). All nine mutants are killed. Seven have every named kill test failing. Two name a kill test that passes: **M2** (`reverse=True`) is killed by 13 cases, among them five of the six named killers, but T4 passes under it, because Python's sort keeps the original order of equal elements even with `reverse=True`; **M7** (`ORDER BY issued_at DESC, rowid`) is killed by T5 alone, and T1 passes under it whatever its stamps, because `get_active_grants_sync` sorts the rows again, so the load order is visible only through the cache, which `list_grants` after `stop()` reads (T5; review round 1, R3, probed it with distinct stamps). The table's killers for M2 and M7 are corrected accordingly (round 1, R3).
7. **The focused command (section 9)**, at `-n 0`: **529 passed, 40 warnings in 227 s** (its 14 test files).

**Unchanged:** every decision, every `src` block other than P-REG-1, every test function, and the acceptance criteria apart from the numbers above.

## Revision 2 (2026-12-15, by the orchestrator, after review round 1: three text corrections; no design change)

Round 1 (a Diff Reviewer on `gpt-6.1-sol`, 14.5 min) found no runtime finding and three P3 findings, ordinary reach, all in this contract's text; each was reproduced before it was corrected (R1 by an AST enumeration of every executable `get_active_grants_sync` call in `src`).

1. **R1, the consumer census.** The method name is shared by five grant stores: 27 executable calls in `src` (17 on `ToolPermissionStore`, 4 skill, 3 intent, 2 department, 1 clearance). Sections 4 and 10 said 30 and listed `skill_catalog.py:512`, which reads the skill store; they now say 17 and drop it. The focused command (14 files) is unchanged.
2. **R2, cache order against returned order.** `get_active_grants_sync` sorts the rows it returns, not the cache; the DB-less `list_grants` returns the cache as it stands (write order for rows written since the start, issue order for a cache that `_load_cache` built), so the two differ for rows written out of stamp order (a probe: stamps 2000 then 1000 give `[1000, 2000]` and `[2000, 1000]`). D3, section 7's "Equivalent" line and F-2 said or implied one order for both; they now say what holds, and the in-place cache sort is "equivalent for the tests, not for the API".
3. **R3, the mutation table.** M2's killers no longer name T4 (it passes under `reverse=True`) and M7's no longer name T1 (the sync read sorts again, so the load order never reaches the registry whatever the stamps; only T5 reads the cache); Revision 1's explanation of M7 is corrected. No campaign is rerun: the results of Revision 1 already show both tests passing.

**Unchanged:** section 6, every `src` block, every test function, the acceptance criteria and the numbers of Revision 1.
