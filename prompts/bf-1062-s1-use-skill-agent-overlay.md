# BF-1062 slice 1: `use_skill` follows the Captain's per-agent skill switch (#2150)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Owning issue:** #2150 (`gh issue view 2150`: OPEN, title "BF-1062: the runtime skill loaders ignore the Captain's per-agent skill switches: ..."). Severity **Medium**, inside the Delegated AD Execution envelope (decision: #2150 comment 7689239189, Option D, three slices).
**Base read:** `f25a608f` = main `aa64f7df` plus BF-1061's three commits (#2146). `git diff --stat aa64f7df f25a608f` touches `src/probos/routers/agents.py` and docs, not `skill_catalog.py` or `use_skill_tool.py`, so every `src/` anchor below is also main's. P-DOC-1's anchor is BF-1061 text (section 12).
**Number:** BF-1062 is already the issue's title; this slice allocates nothing. `prompts/bf-1062*` did not exist before this file.
**Status:** ready to build after BF-1061 merges. **Dependencies:** BF-1061 (#2146): T2 and T9 need its supersession (an On after an Off leaves one grant row).
**Estimated tests:** 9 new functions (9 collected) in `tests/test_bf1062_s1_use_skill_agent_overlay.py`. No existing test edited.

## 1. Problem

The Captain's skill switch (`POST /api/agent/{id}/capabilities/set`, `routers/agents.py:1881-1898`) writes per-agent grant and restriction rows to `SkillGrantStore`. `CognitiveSkillCatalog.effective_entries_for_agent` (`skill_catalog.py:362-407`) applies them, but only Personnel (`routers/agents.py:1294`) and onboarding (`agent_onboarding.py:235`) read it. `UseSkillTool.invoke` reads `catalog.list_entries(department, min_rank)` only (`use_skill_tool.py:114`), so:

- a skill switched **Off** for a crew member still loads through `use_skill` when its department or rank admits it;
- a skill switched **On** outside the crew member's department is refused (`use_skill_tool.py:126-130`) and not listed;
- with an empty department/rank set the AD-1068 fallback serves any catalog entry (`:126-133`, `:174`), restricted or not.

**Reach (precondition stated):** `use_skill` is registered and offered by the agentic dispatch whenever `runtime.cognitive_skill_catalog` and the tool registry exist (`agentic_dispatch.py:3259-3273`); startup builds the catalog and wires the grant store on every boot (`startup/communication.py:757-771`). Whether a given live turn runs the agentic dispatch path depends on the vessel's configuration, which this draft did not read. Claim: on any turn that offers `use_skill`, the switch is ignored today.

## 2. Solution

1. **Catalog:** extract the overlay body of `effective_entries_for_agent` into one private helper `_admit_for_agent(entries, agent_id)`: add the agent's granted skills (from the whole catalog), then drop its restricted ones. `effective_entries_for_agent` becomes `self._admit_for_agent(self.list_entries(...), agent_id)`; its output is unchanged. S2 and S3 call the helper on their own filters.
2. **Tool:** `use_skill` reads `agent_id` from its context (the registry sets it, `tools/registry.py:493-494`) and computes the admitted names through the public `effective_entries_for_agent`: on the department/rank set when that set is non-empty, on the whole catalog when it is empty (AD-1068's fallback, decided **before** the overlay). The admitted names decide both the refusal and `available`. With no agent id, the AD-1068 rule runs exactly as today.

**Heavier designs rejected (one line each):**
- A public `admit_for_agent(entries, agent_id)` on the catalog: a new public surface; `effective_entries_for_agent` with or without the department/rank filter already gives both pools.
- An `agent_id` keyword on `list_entries`: changes the signature S3's `get_descriptions` and other readers call, and S1 must leave those untouched.
- Moving the AD-1068 fallback into the catalog: the fallback is a `use_skill` rule (AD-1068), not catalog policy.

## 3. Decisions

**D1. The helper: private `CognitiveSkillCatalog._admit_for_agent(self, entries: list[CognitiveSkillEntry], agent_id: str) -> list[CognitiveSkillEntry]`.** Private because only catalog loaders call it (S2: augmentation, trigger, intent; S3: `get_descriptions`). `use_skill` lives in `tools/` and reaches it only through the public `effective_entries_for_agent` (no private access across modules). Body moved verbatim from `skill_catalog.py:382-407`.

**D2. No rows for the agent, or no grant store: the output is `entries`, same names, same order** (`by_name` is built from `entries` in order and nothing is added or removed). A grant-store read failure returns `entries` (Tier 2, logged at debug: AD-983b's existing behaviour, moved, not changed). The helper takes `str`; S2/S3 pass a real id or skip the call (a `None` id reads no rows: `get_active_grants_sync` compares `g.agent_id != agent_id`, `skill_grants.py:205`).

**D3. A restriction wins over a grant and over a default.** Grants are added first, restrictions dropped last (`skill_catalog.py:398-406`, kept). Live rows can hold both: rows stored before BF-1061 are read as before until the next switch (BF-1061 D4). T9 pins it.

**D4. The fallback is decided on the department/rank set, the overlay is applied after it.** `fallback = not visible_names` (pre-overlay). Then:
- non-empty set: admitted = `effective_entries_for_agent(agent_id, department=, min_rank=)`;
- empty set: admitted = `effective_entries_for_agent(agent_id)` = whole catalog minus restrictions (grants are already in it).

The alternative (overlay first, fall back when the overlaid set is empty) is wrong both ways: a crew member whose every default is switched Off would get the whole catalog (T7), and one grant to a crew member with an empty default set would take away every other skill (T8).

**D5. No agent id: today's code path, unchanged.** `_admitted_names` returns `None` and `invoke` applies the AD-1068 clauses as written. On the loop path the registry always sets `agent_id` (`registry.py:494`), so `None` occurs only on a direct `invoke` without one.

**D6. A refused skill gets the discovery answer:** `found: false`, `available` = the admitted names only (sorted, capped at 50 as today), the existing message "No skill named %r is available to you...". Reasons: it is the shape the agent already handles for an out-of-department skill (`use_skill_tool.py:134-146`); output keys do not change, so no reader changes; an error `ToolResult` would present a governance answer as a failed call. A message that names the Captain's restriction was considered and rejected: Personnel already shows the Off state to the Captain, and a distinct message adds a second refusal contract for one meaning ("not loadable by you").

**D7. A catalog failure while computing the admitted names falls back to the AD-1068 rule** (`_admitted_names` returns `None`, logged at warning). Same tier as the catalog's own grant-read failure (D2). Not exercised by a test (a real catalog's `list_entries` is an in-memory filter); recorded as SV1.

**D8. Severity Medium, in the envelope.** The change makes an existing control (the Captain's switch) take effect on one more reader; it weakens nothing.

## 4. Consumers

| Reader | What it reads | Effect |
|---|---|---|
| `routers/agents.py:1294` (GET capabilities) | `effective_entries_for_agent` | unchanged output (D1 moves the body) |
| `agent_onboarding.py:235` | `effective_entries_for_agent` | unchanged output |
| `tests/test_ad983b_capability_enablement.py:135-186`, `tests/test_bf1061_capability_switch_effect.py:210` | `effective_entries_for_agent` | unchanged; they guard the move |
| `tests/test_cognitive_skill_596b.py:44` | a MagicMock of `effective_entries_for_agent` | untouched (onboarding) |
| The agentic loop (`agentic_dispatch.py:3259-3273`) | `use_skill` output | same keys; membership of `available` and `found` follow the switch |
| `tests/test_ad1068_use_skill_tool.py` | `use_skill` with a catalog without a grant store, `agent_id="ezri"` | unchanged: no store, so admitted names equal today's (D2) |
| `tests/test_ad1179_tool_schema_golden.py:121-156` | `UseSkillTool` schema | `description`/`input_schema` not touched |
| `docs/development/capability-affordance-layer.md:179-181` | prose | P-DOC-1 |

**Not touched (S2, S3, out of scope):** `find_by_intent` (`:438`), `find_augmentation_skills` (`:449`), `find_triggered_skills` (`:476`), `get_eligible_triggers` (`:516`), `get_descriptions` (`:409`), the SkillBridge profile, `skill_bridge.py:237`, `commands_skill.py:82`. None is in section 6.

## 5. Tests

New file `tests/test_bf1062_s1_use_skill_agent_overlay.py`. Rig: AD-983b's `_api_runtime` (real DB-less `SkillGrantStore` and `ToolPermissionStore`, real `CognitiveSkillCatalog` over on-disk `SKILL.md`, the real app via `TestClient`), extra skills written with AD-1068's `_write_skill`; `use_skill` is called through a real `ToolExecutor` over a real `ToolRegistry` holding `UseSkillTool` (so `agent_id` arrives from `registry.py:494`, as on the loop path). Each test asserts the `use_skill` outcome first, then the rows.

| # | Test | Red at base? Fails with |
|---|---|---|
| T1 | `test_off_refuses_a_department_default_and_drops_it_from_available` | red: `assert out["found"] is False` gets `True` |
| T2 | `test_on_after_off_serves_a_skill_outside_the_department_again` | red: final `found is True` gets `False` (base: not in the science set) |
| T3 | `test_an_agent_without_rows_is_answered_as_before_while_its_peer_is_switched_off` | red: the equality loop passes, then `sci-1 ... found is False` gets `True` |
| T4 | `test_an_empty_default_set_still_falls_back_to_the_catalog_minus_the_restriction` | red: `found is False` gets `True` (base fallback serves any entry) |
| T5 | `test_a_rank_default_switched_off_is_refused` | red: post-switch `found is False` gets `True` |
| T6 | `test_a_skill_granted_outside_the_department_is_served_to_that_agent_only` | red: `sci-1 found is True` gets `False` |
| T7 | `test_switching_off_every_default_does_not_open_the_whole_catalog` | red: `own["found"] is False` gets `True` |
| T8 | `test_a_grant_does_not_narrow_the_fallback_of_an_empty_default_set` | **green** by construction (base fallback serves all); guard for D4, kills M7, M10 |
| T9 | `test_a_restriction_wins_over_a_grant_held_at_the_same_time` | red: `found is False` gets `True` |

**Red-first expectation against `f25a608f` (or the merged BF-1061 head):** 8 red (T1-T7, T9), 1 green (T8), every red an `AssertionError` on the first `found` assertion named above (no `KeyError`: `found` is asserted before `available`). A different count is a finding to report, not to adjust.

**Focused command** (Builder, after the slice):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1062_s1_use_skill_agent_overlay.py tests/test_ad1068_use_skill_tool.py tests/test_ad983b_capability_enablement.py tests/test_bf1061_capability_switch_effect.py tests/test_cognitive_skill_catalog.py tests/test_cognitive_skill_596b.py tests/test_ad1179_tool_schema_golden.py -q -n 0
```

## 6. Implementation

Each SEARCH occurs exactly once in the base file.

### Section 1: `src/probos/cognitive/skill_catalog.py`

**P-CAT-1** (`:381-407`, the body of `effective_entries_for_agent`; the helper follows it)

SEARCH:
```python
        entries = self.list_entries(department=department, min_rank=min_rank)
        store = self._grant_store
        if store is None:
            return entries
        try:
            grants = store.get_active_grants_sync(agent_id)
        except Exception:
            logger.debug(
                "AD-983b: skill grant read failed for %s; using dept/rank defaults",
                agent_id, exc_info=True,
            )
            return entries

        by_name: dict[str, CognitiveSkillEntry] = {e.name: e for e in entries}
        granted = {g.skill_name for g in grants if not g.is_restriction}
        restricted = {g.skill_name for g in grants if g.is_restriction}

        # Add explicitly granted skills not already present (look up the entry).
        for name in granted:
            if name not in by_name:
                entry = self._cache.get(name)
                if entry is not None:
                    by_name[name] = entry
        # Remove explicitly restricted skills (a restriction wins over a default).
        for name in restricted:
            by_name.pop(name, None)
        return list(by_name.values())
```

REPLACE:
```python
        entries = self.list_entries(department=department, min_rank=min_rank)
        return self._admit_for_agent(entries, agent_id)

    def _admit_for_agent(
        self, entries: list[CognitiveSkillEntry], agent_id: str,
    ) -> list[CognitiveSkillEntry]:
        """AD-983b, BF-1062 (#2150): the per-agent overlay on a loader's own filter.

        ``entries`` is what the loader admits by department and rank. The
        result adds every skill explicitly granted to *agent_id* (looked up in
        the whole catalog, so a grant reaches outside the filter), then drops
        every skill restricted for it: a restriction wins over a grant and over
        a default. With no grant store, or no rows for the agent, the result
        holds exactly ``entries`` in their order. Tier 2: a grant-store read
        failure returns ``entries``.
        """
        store = self._grant_store
        if store is None:
            return entries
        try:
            grants = store.get_active_grants_sync(agent_id)
        except Exception:
            logger.debug(
                "AD-983b: skill grant read failed for %s; using dept/rank defaults",
                agent_id, exc_info=True,
            )
            return entries

        by_name: dict[str, CognitiveSkillEntry] = {e.name: e for e in entries}
        granted = {g.skill_name for g in grants if not g.is_restriction}
        restricted = {g.skill_name for g in grants if g.is_restriction}

        # Add explicitly granted skills not already present (look up the entry).
        for name in granted:
            if name not in by_name:
                entry = self._cache.get(name)
                if entry is not None:
                    by_name[name] = entry
        # Remove explicitly restricted skills (a restriction wins over a default).
        for name in restricted:
            by_name.pop(name, None)
        return list(by_name.values())
```

### Section 2: `src/probos/tools/use_skill_tool.py`

**P-TOOL-1** (`:14-17`, module docstring; the SEARCH holds the file's em dashes)

SEARCH:
```python
*running* the returned scripts does, via ``run_python``). Department/rank
visibility is honored (the same filter the progressive-disclosure descriptions
use). The tool never raises out of ``invoke`` — every miss is an honest-degrade
```

REPLACE:
```python
*running* the returned scripts does, via ``run_python``). Department/rank
visibility is honored (the same filter the progressive-disclosure descriptions
use), and BF-1062 applies the Captain's per-agent skill switch on top of it
(``CognitiveSkillCatalog.effective_entries_for_agent``): a skill switched Off is
refused and not listed, a skill switched On loads outside the department. The
tool never raises out of ``invoke`` — every miss is an honest-degrade
```

**P-TOOL-2** (`:109-113`)

SEARCH:
```python
        ctx = context or {}
        department = (str(ctx.get("department") or "").strip()) or None
        rank = (str(ctx.get("rank") or "").strip()) or None

        try:
```

REPLACE:
```python
        ctx = context or {}
        department = (str(ctx.get("department") or "").strip()) or None
        rank = (str(ctx.get("rank") or "").strip()) or None
        # BF-1062 (#2150): ToolRegistry.check_and_invoke sets agent_id from its
        # caller, so on the loop path the Captain's switch always applies. None
        # only on a direct invoke without one: then the AD-1068 rule, unchanged.
        agent_id = (str(ctx.get("agent_id") or "").strip()) or None

        try:
```

**P-TOOL-3** (`:121-133`)

SEARCH:
```python
        visible_names = sorted({e.name for e in visible})

        name = str((params or {}).get("name") or "").strip()
        entry = catalog.get_entry(name) if name else None
        # Not provided / unknown / outside the agent's visibility → discovery.
        if (
            not name
            or entry is None
            or (visible_names and name not in visible_names)
        ):
            available = visible_names or sorted(
                e.name for e in self._all_entries(catalog)
            )
```

REPLACE:
```python
        visible_names = sorted({e.name for e in visible})
        # BF-1062: the AD-1068 fallback is decided on the department/rank set
        # (empty -> the whole catalog); the per-agent overlay applies after it.
        admitted = self._admitted_names(
            catalog, agent_id, department, rank, fallback=not visible_names,
        )

        name = str((params or {}).get("name") or "").strip()
        entry = catalog.get_entry(name) if name else None
        # Not provided / unknown / outside the agent's visibility → discovery.
        if (
            not name
            or entry is None
            or (admitted is None and visible_names and name not in visible_names)
            or (admitted is not None and name not in admitted)
        ):
            if admitted is not None:
                available = admitted
            else:
                available = visible_names or sorted(
                    e.name for e in self._all_entries(catalog)
                )
```

**P-TOOL-4** (`:171-176`, the new helper follows `_all_entries`)

SEARCH:
```python
    @staticmethod
    def _all_entries(catalog: Any) -> list[Any]:
        try:
            return catalog.list_entries()
        except Exception:
            return []
```

REPLACE:
```python
    @staticmethod
    def _all_entries(catalog: Any) -> list[Any]:
        try:
            return catalog.list_entries()
        except Exception:
            return []

    @staticmethod
    def _admitted_names(
        catalog: Any,
        agent_id: str | None,
        department: str | None,
        rank: str | None,
        *,
        fallback: bool,
    ) -> list[str] | None:
        """BF-1062 (#2150): the skill names this agent may load, sorted.

        ``fallback`` is True when the department/rank set is empty (AD-1068:
        the pool is then the whole catalog). The Captain's per-agent overlay
        (grants added, restrictions dropped, a restriction winning) applies to
        that pool, so a grant never narrows the fallback and switching off
        every default does not open the whole catalog. ``None`` (no agent id,
        or a catalog read failure) tells the caller to apply the AD-1068 rule
        unchanged (Tier 2, as the catalog's own grant-read failure does).
        """
        if agent_id is None:
            return None
        try:
            if fallback:
                entries = catalog.effective_entries_for_agent(agent_id)
            else:
                entries = catalog.effective_entries_for_agent(
                    agent_id, department=department, min_rank=rank,
                )
        except Exception:
            logger.warning(
                "BF-1062: effective_entries_for_agent failed for agent=%s; "
                "answering by department and rank only", agent_id, exc_info=True,
            )
            return None
        return sorted({e.name for e in entries})
```

### Section 3: `docs/development/capability-affordance-layer.md`

**P-DOC-1** (`:179-181`, BF-1061's text)

SEARCH:
```
  it; a tool grant above `read` is kept. For a skill the switch sets the
  per-agent effective set (`effective_entries_for_agent`), which the runtime
  skill loaders do not read yet (tracked separately).
```

REPLACE:
```
  it; a tool grant above `read` is kept. For a skill the switch sets the
  per-agent effective set (`effective_entries_for_agent`). BF-1062 slice 1:
  `use_skill` applies it (a skill switched Off is refused and not listed; a
  skill switched On loads outside the department). The triggered,
  augmentation and intent loaders do not read it yet (#2150).
```

### Section 4: `tests/test_bf1062_s1_use_skill_agent_overlay.py` (new file, full) (P-NEW-1)

```python
"""BF-1062 slice 1 (#2150): ``use_skill`` follows the Captain's per-agent skill switch.

The switch runs through the real route (``POST /api/agent/{id}/capabilities/set``,
the AD-983b rig) over a real ``SkillGrantStore``. The skill is then asked for
through a real ``ToolExecutor`` over a real ``ToolRegistry`` holding
``UseSkillTool`` and a real on-disk ``CognitiveSkillCatalog`` (the AD-1068
skill writer), so ``agent_id`` reaches the tool from the registry as on the loop
path. Each test asserts what ``use_skill`` returns first, then the stored rows.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from probos.tools.executor import ToolExecutor
from probos.tools.protocol import ToolResult
from probos.tools.registry import ToolRegistry
from probos.tools.use_skill_tool import UseSkillTool
from tests.test_ad983b_capability_enablement import _api_runtime
from tests.test_ad1068_use_skill_tool import _write_skill

_SCIENCE = {"department": "science", "rank": "ensign"}
_MEDICAL = {"department": "medical", "rank": "ensign"}


def _rig(
    tmp_path: Path, *extra: tuple[str, str | None, str | None],
) -> tuple[Any, TestClient, ToolExecutor]:
    """AD-983b's runtime (science-skill, eng-skill, real stores) plus extra skills.

    Extra skills are written first into the same skills folder; AD-983b's writer
    then adds its two skills and the catalog scans all of them.
    """
    from probos.api import create_app

    for name, department, min_rank in extra:
        _write_skill(tmp_path / "skills", name, department=department, min_rank=min_rank)
    runtime, _agent = _api_runtime(tmp_path)
    registry = ToolRegistry()
    registry.register(
        UseSkillTool(runtime=runtime), provider="AD-1068", tags=["use_skill", "skills"],
    )
    return runtime, TestClient(create_app(runtime)), ToolExecutor(registry=registry)


def _switch(client: TestClient, agent: str, skill: str, enabled: bool, reason: str) -> None:
    resp = client.post(
        f"/api/agent/{agent}/capabilities/set",
        json={"kind": "skill", "id": skill, "enabled": enabled, "reason": reason},
    )
    assert resp.status_code == 200, resp.text


def _use(executor: ToolExecutor, agent: str, name: str, ctx: dict[str, str]) -> dict[str, Any]:
    result: ToolResult = asyncio.run(
        executor.invoke(agent, "use_skill", {"name": name}, context=dict(ctx)),
    )
    assert result.error is None, result.error
    return result.output


def _rows(runtime: Any, agent: str) -> list[tuple[str, bool, str]]:
    return sorted(
        (g.skill_name, g.is_restriction, g.reason)
        for g in runtime.skill_grant_store.get_active_grants_sync(agent)
    )


def test_off_refuses_a_department_default_and_drops_it_from_available(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path, ("ship-wide", None, None))
    _switch(client, "sci-1", "science-skill", False, "off for this agent")

    out = _use(executor, "sci-1", "science-skill", _SCIENCE)
    assert out["found"] is False
    assert out["available"] == ["ship-wide"]
    assert _use(executor, "sci-1", "ship-wide", _SCIENCE)["found"] is True
    assert _rows(runtime, "sci-1") == [("science-skill", True, "off for this agent")]


def test_on_after_off_serves_a_skill_outside_the_department_again(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "sci-1", "eng-skill", True, "first on")
    _switch(client, "sci-1", "eng-skill", False, "off")
    assert _use(executor, "sci-1", "eng-skill", _SCIENCE)["found"] is False
    _switch(client, "sci-1", "eng-skill", True, "on again")

    out = _use(executor, "sci-1", "eng-skill", _SCIENCE)
    assert out["found"] is True
    assert out["name"] == "eng-skill"
    assert "Eng Skill" in out["instructions"]
    assert _use(executor, "sci-1", "nope", _SCIENCE)["available"] == ["eng-skill", "science-skill"]
    assert _rows(runtime, "sci-1") == [("eng-skill", False, "on again")]


def test_an_agent_without_rows_is_answered_as_before_while_its_peer_is_switched_off(
    tmp_path: Path,
) -> None:
    runtime, client, executor = _rig(tmp_path, ("ship-wide", None, None))
    _switch(client, "sci-1", "science-skill", False, "peer off")
    direct = UseSkillTool(runtime=runtime)

    # sci-2 holds no rows: its answer equals the unattributed (AD-1068) answer.
    for name in ("science-skill", "eng-skill", "nope", ""):
        unattributed = asyncio.run(direct.invoke({"name": name}, dict(_SCIENCE))).output
        assert _use(executor, "sci-2", name, _SCIENCE) == unattributed
    assert _use(executor, "sci-2", "science-skill", _SCIENCE)["found"] is True
    assert _use(executor, "sci-1", "science-skill", _SCIENCE)["found"] is False
    assert _rows(runtime, "sci-2") == []
    assert _rows(runtime, "sci-1") == [("science-skill", True, "peer off")]


def test_an_empty_default_set_still_falls_back_to_the_catalog_minus_the_restriction(
    tmp_path: Path,
) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "med-1", "eng-skill", False, "not for medical")

    out = _use(executor, "med-1", "eng-skill", _MEDICAL)
    assert out["found"] is False
    assert out["available"] == ["science-skill"]
    assert _use(executor, "med-1", "science-skill", _MEDICAL)["found"] is True
    assert _rows(runtime, "med-1") == [("eng-skill", True, "not for medical")]


def test_a_rank_default_switched_off_is_refused(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path, ("lt-skill", "science", "lieutenant"))
    lieutenant = {"department": "science", "rank": "lieutenant"}
    assert _use(executor, "sci-1", "lt-skill", lieutenant)["found"] is True
    _switch(client, "sci-1", "lt-skill", False, "rank skill off")

    out = _use(executor, "sci-1", "lt-skill", lieutenant)
    assert out["found"] is False
    assert out["available"] == ["science-skill"]
    assert _rows(runtime, "sci-1") == [("lt-skill", True, "rank skill off")]


def test_a_skill_granted_outside_the_department_is_served_to_that_agent_only(
    tmp_path: Path,
) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "sci-1", "eng-skill", True, "cross-train")

    assert _use(executor, "sci-1", "eng-skill", _SCIENCE)["found"] is True
    peer = _use(executor, "sci-2", "eng-skill", _SCIENCE)
    assert peer["found"] is False
    assert peer["available"] == ["science-skill"]
    assert _rows(runtime, "sci-1") == [("eng-skill", False, "cross-train")]
    assert _rows(runtime, "sci-2") == []


def test_switching_off_every_default_does_not_open_the_whole_catalog(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "all off")

    own = _use(executor, "sci-1", "science-skill", _SCIENCE)
    assert own["found"] is False
    assert own["available"] == []
    other = _use(executor, "sci-1", "eng-skill", _SCIENCE)
    assert other["found"] is False
    assert other["available"] == []
    assert _rows(runtime, "sci-1") == [("science-skill", True, "all off")]


def test_a_grant_does_not_narrow_the_fallback_of_an_empty_default_set(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "med-1", "eng-skill", True, "medical cross-train")

    assert _use(executor, "med-1", "science-skill", _MEDICAL)["found"] is True
    assert _use(executor, "med-1", "eng-skill", _MEDICAL)["found"] is True
    assert _use(executor, "med-1", "nope", _MEDICAL)["available"] == ["eng-skill", "science-skill"]
    assert _rows(runtime, "med-1") == [("eng-skill", False, "medical cross-train")]


def test_a_restriction_wins_over_a_grant_held_at_the_same_time(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path)
    # Rows stored before BF-1061 can hold a grant and a restriction at once
    # (BF-1061 D4: read as before until the next switch); written directly.
    store = runtime.skill_grant_store
    asyncio.run(store.issue_grant("sci-1", "science-skill", reason="old on"))
    asyncio.run(store.issue_grant("sci-1", "science-skill", is_restriction=True, reason="old off"))

    out = _use(executor, "sci-1", "science-skill", _SCIENCE)
    assert out["found"] is False
    assert out["available"] == []
    assert _rows(runtime, "sci-1") == [
        ("science-skill", False, "old on"), ("science-skill", True, "old off"),
    ]

    # The next switch through the route supersedes both (BF-1061) and serves it.
    _switch(client, "sci-1", "science-skill", True, "on now")
    assert _use(executor, "sci-1", "science-skill", _SCIENCE)["found"] is True
    assert _rows(runtime, "sci-1") == [("science-skill", False, "on now")]
```

## 7. Mutation table (to execute; not run)

| # | Mutant (applied to the overlay of section 6) | Killers |
|---|---|---|
| M1 | `_admitted_names`: first line `return None` (overlay never applied) | T1-T7, T9 |
| M2 | `invoke`: delete the clause `or (admitted is not None and name not in admitted)` | T1, T3, T4, T5, T6, T7, T9 |
| M3 | `invoke`: drop `admitted is None and` from the visible-set clause | T2, T6 |
| M4 | `_admit_for_agent`: run the restriction loop before the grant loop | T9 |
| M5 | `_admit_for_agent`: delete the restriction loop | T1, T3, T4, T5, T7, T9 |
| M6 | `_admit_for_agent`: delete the grant loop | T2, T6 |
| M7 | `_admitted_names`: decide the fallback on the overlaid set (`entries = effective(agent_id, department=, min_rank=)`; `if not entries: entries = effective(agent_id)`) | T7, T8 |
| M8 | `_admitted_names`: fallback pool not overlaid (`entries = catalog.list_entries()` when `fallback`) | T4 |
| M9 | `invoke`: `available` always `visible_names or sorted(all)` | T1, T4, T5, T7 |
| M10 | `_admitted_names`: ignore `fallback` (always pass department and rank) | T4, T8 |
| M11 | `effective_entries_for_agent`: `return entries` instead of the helper call | T1-T7, T9; `test_ad983b...::test_grant_gives_one_agent_a_skill_not_its_dept_peer` |

**Equivalent:** E1, delete `if store is None: return entries` in `_admit_for_agent` (`None.get_active_grants_sync` raises inside the `try`, which returns `entries`).
**Survivors by design:** SV1, delete the `except` in `_admitted_names` (a real catalog's `list_entries` does not raise; D7). SV2, the grant-store read-failure branch of `_admit_for_agent` (moved verbatim; pinning its fail-open as a contract was declined).
**Totals:** 11 to kill, 1 equivalent, 2 survivors by design. One campaign of record: run it against the overlay of section 6 on the base named in the build-time block, recording each file's sha256; a Builder whose files match does not repeat it.

## 8. What This Does NOT Change

- S2 loaders (`find_by_intent`, `find_augmentation_skills`, `find_triggered_skills`, `get_eligible_triggers`) and S3 (`get_descriptions`, the SkillBridge profile): not in section 6. Until S3, a crew member's skill descriptions in its prompt can still list a skill `use_skill` refuses, and omit one it would serve.
- `skill_bridge.py:237`, `commands_skill.py:82`: out of scope for every slice.
- The route, the stores, BF-1061's row semantics, the output keys of `use_skill`, its description and input schema.
- No event, no schema change, no config field, no new import in either file.

## 9. Acceptance Criteria

1. Section 6 applies to the base: every SEARCH once; `git status` after the build shows the three changed files and the new test file only.
2. Red-first: 8 red, 1 green (T8), as in section 5.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M11.
5. `uvx ruff check` on the three changed Python files (two `src/`, one test) is clean; `scripts/check_architecture_principles.py --check` reports nothing new.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-14, `f25a608f`)

Searches with the Grep tool (shown as `grep -n`), reads with the Read tool:

```
read src/probos/tools/use_skill_tool.py (whole, 204 lines)
  105: catalog = getattr(self._runtime, "cognitive_skill_catalog", None)
  109-111: ctx / department / rank;  114: visible = catalog.list_entries(department=department, min_rank=rank)
  121: visible_names = sorted({e.name for e in visible})
  126-133: refusal clauses and fallback `visible_names or sorted(... self._all_entries(catalog))`
  134-146: discovery answer {"found": False, "available": available[:50], "message": ...}
  171-176: _all_entries -> catalog.list_entries()
grep -n "def \|class \|_grant_store" src/probos/cognitive/skill_catalog.py
  224: class CognitiveSkillCatalog;  252: self._grant_store: Any = None;  254: def set_grant_store
  339: def list_entries;  362: def effective_entries_for_agent;  409: def get_descriptions
  438: find_by_intent;  449: find_augmentation_skills;  476: find_triggered_skills;  516: get_eligible_triggers
read skill_catalog.py:362-407 (overlay body: grants added from self._cache, restrictions popped last)
read skill_catalog.py:152-161 (department default "*", min_rank default "ensign"); :31-35 _RANK_ORDER
read src/probos/cognitive/agentic_dispatch.py:3252-3280 (use_skill registered when catalog and registry exist)
read agentic_dispatch.py:4270-4283 (_context.update agent_id/department/rank)
read src/probos/tools/registry.py:362-499
  493-498: ctx = dict(context or {}); ctx["agent_id"] = agent_id; ... return await tool.invoke(params, ctx)
read registry.py:293-326 (no default_permissions -> READ for all ranks)
read src/probos/tools/executor.py:492-520, 616-745, 810-826 (invoke -> _invoke_once -> check_and_invoke(**kwargs incl. context))
read src/probos/routers/agents.py:1825-1946 (BF-1061 skill branch :1881-1898, one row then _revoke_superseded)
read routers/agents.py:1280-1307 (GET capabilities reads effective_entries_for_agent)
read src/probos/agent_onboarding.py:225-247 (onboarding reads effective_entries_for_agent)
read src/probos/cognitive/skill_grants.py:132-215 (issue_grant, revoke_grant, get_active_grants_sync; DB-less works from cache)
read src/probos/startup/communication.py:753-772 (catalog started; set_grant_store(skill_grant_store))
read tests/test_ad983b_capability_enablement.py (whole): _api_runtime(tmp_path, *, seed_skill_grant=None) -> (runtime, agent), :193-236; _write_skills :56-62 (mkdir(parents=True) per skill)
read tests/test_ad1068_use_skill_tool.py:1-160: _write_skill(skills_root, name, *, department=None, min_rank=None, writes=...) :22-55
grep -n "effective_entries_for_agent" (src, tests): agent_onboarding.py:235, routers/agents.py:1294, test_ad983b :135-182, test_bf1061 :210, test_cognitive_skill_596b.py:44
grep -n "UseSkillTool|\"use_skill\"" (src, tests): agentic_dispatch.py:3265-3273, test_ad1068, test_ad1179_tool_schema_golden.py:121,156, agent_mode.py:74, effect_tiers.py:34, crew_verifier.py:1213,1290
grep -n "use_skill|loader" docs/development/capability-affordance-layer.md: 180-181 "which the runtime skill loaders do not read yet (tracked separately)."
git diff --stat aa64f7df f25a608f: no change to skill_catalog.py or use_skill_tool.py
gh issue view 2150 --json title,state: OPEN, "BF-1062: the runtime skill loaders ignore ..."
```

## 11. Absence Verified (2026-12-14)

```
CLAIM: the route is the only writer of skill grant rows
RUN:   grep -n "skill_grant_store|SkillGrantStore" src/probos ; grep -n "\.issue_grant\(" src/probos
FOUND: skill-store holders: runtime.py, routers/agents.py:1282,1882, routers/tools.py:69 (read), startup/*;
       issue_grant on the skill store: routers/agents.py:1893 only (the other 12 hits are tool, intent, dept stores)
HOLDS: yes

CLAIM: no src reader parses use_skill's "available"
RUN:   grep -n '\["available"\]|get\("available"\)' src/probos
FOUND: commands_status.py:213 (a credential dict, unrelated)
HOLDS: yes

CLAIM: the new names are free
RUN:   grep -n "_admit_for_agent|_admitted_names" (whole worktree)
FOUND: nothing
HOLDS: yes

CLAIM: no source-scan test reads use_skill_tool.py or the changed lines of skill_catalog.py
RUN:   grep -n "use_skill_tool\.py|skill_catalog\.py|capability-affordance-layer" tests
FOUND: file_durations.json, the two ad1346 census files under tests/, test_ad1344 (all name the file for import_skill/remove_skill/_rewrite_frontmatter writes, not the changed lines)
HOLDS: yes

CLAIM: S2/S3 loaders untouched
RUN:   the SEARCH blocks of section 6 (P-CAT-1 covers :381-407 only)
FOUND: no SEARCH spans :409-547
HOLDS: yes
```

**Not verified:** no Python ran for this draft (the oracle, red-first and campaign are the orchestrator's). No live data was read; whether live turns take the agentic dispatch path was not checked. That `get_skill_body` keeps the `# Eng Skill` heading is assumed from the file text; T2 asserts only the substring `Eng Skill`.

## 12. Check again at build time

- BF-1061's merged head: if review changes the skill branch (`routers/agents.py:1881-1898`) or the doc text at `capability-affordance-layer.md:179-181`, T2/T9's rows and P-DOC-1's SEARCH move with it. Name the head the oracle used.
- `_api_runtime` and `_write_skill` signatures unchanged (section 10).

## 13. Prior Art and Blind Spots

**Internal:** AD-983b's `effective_entries_for_agent` is the rule this slice reuses (grant adds, restriction wins); BF-1061 makes the rows one live decision per skill. **External prior art:** skipped: ProbOS-specific grant plumbing with no outside analogue; `docs/research/reference-projects.md` not consulted (a BF, not a design AD).

**Blind spots:**
- Prompt/loader mismatch until S3 (section 8): the agent may be told of a skill it cannot load. Interim, honest: the refusal is the discovery answer it already handles.
- The ordering of fallback and overlay (D4): both wrong orders are pinned (T7, T8).
- Rows stored before BF-1061 holding a grant and a restriction (T9).
- Grant expiry is handled by the store's lazy filter (`skill_grants.py:209-211`), not here.
- A grant for a skill no longer in the catalog is skipped (`self._cache.get` returns `None`).

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2150: the build prompt of BF-1062 slice 1: use_skill follows the Captain's per-agent skill switch (Refs #2150)` — this file.
2. `#2150: use_skill follows the Captain's per-agent skill switch: a skill switched Off is refused and not listed, a skill switched On loads outside the department (Refs #2150)` — the three changed files and the new test.
3. `#2150: the tracker entries of BF-1062 slice 1 (Refs #2150)` — PROGRESS, DECISIONS (and the regenerated ledger pair if the repository's tooling asks).

PROGRESS.md entry:
```
**BF-1062 slice 1 (2026-12-14), #2150 -- `use_skill` now follows the Captain's per-agent skill switch.**
- **Cause.** `use_skill` admitted skills by department and rank only, so a skill switched Off still loaded, a skill switched On outside the department was refused, and the empty-set fallback served any skill.
- **Change.** D1-D8 of `prompts/bf-1062-s1-use-skill-agent-overlay.md`: the catalog's overlay becomes one private helper that `effective_entries_for_agent` calls; `use_skill` computes the names the agent may load through it, the AD-1068 fallback decided on the department and rank set first. A refused skill gets the existing "not available to you" answer and is not listed. Without an agent id, or with no rows for the agent, the answer is as before.
- **The Captain sees.** On a turn that offers `use_skill`, a skill switched Off in Personnel is refused to that crew member and missing from its list; a skill switched On loads even outside its department. Its prompt's skill descriptions do not follow the switch yet (slice 3), nor do triggered, augmentation and intent skills (slice 2).
- Tests `tests/test_bf1062_s1_use_skill_agent_overlay.py` (9; 9 collected).
```

DECISIONS.md entry:
```
### BF-1062 slice 1 -- `use_skill` applies the per-agent skill overlay after its fallback (2026-12-14, #2150)
- **The rule.** The per-agent overlay (grants added from the whole catalog, restrictions dropped last, so a restriction wins) is one private catalog helper applied on top of each loader's own filter. For `use_skill` the AD-1068 fallback is decided on the department and rank set, then the overlay applies: a grant never narrows the fallback, and switching off every default does not open the catalog. A refused skill gets the discovery answer with only the loadable names. No agent id or no rows: as before.
- **Rejected.** A public overlay method (the existing `effective_entries_for_agent` covers both pools); an agent keyword on `list_entries` (touches the readers of later slices); the overlay before the fallback (wrong in both directions); an error result or a message naming the restriction for a refused skill (a second refusal contract for one meaning).
```

**The PR:** title, for example, `BF-1062 slice 1 (#2150): use_skill follows the Captain's per-agent skill switch`. Body: `Refs #2150` (slices 2 and 3 remain), what the PR proves, the focused result, the red-first count, the campaign record, the gate receipt.

**What the PR proves:** through the real route, store, registry and executor, `use_skill`'s answer follows the switch for Off, On after Off, a grant outside the department, a rank default, the empty-set fallback, and stacked rows; an agent without rows answers as an unattributed call does.
**What it does not prove:** that live turns offer `use_skill` (configuration not read); anything about rows on the vessel; anything about the other loaders or the prompt's skill descriptions.

## 15. Follow-ups (recorded, not filed)

- S2 (augmentation, trigger, intent paths): `[e for e in self._admit_for_agent(<department/rank filtered>, agent_id) if <activation/intent/trigger predicate>]`: the predicate is re-applied after the helper so a grant only adds a skill that matches the path.
- S3 (`get_descriptions`, the SkillBridge profile): `self._admit_for_agent(self.list_entries(...), agent_id)` with an optional agent id.

## Revision (2026-12-14, build time, by the orchestrator: measured results; no design change)

Measured by the orchestrator on 2026-12-14 on scratch checkouts whose `src/` tree, BF-1061 test file and docs file are byte for byte those of the head of pull request #2155 (`62628427`), one process at a time at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked.

1. **The oracle.** Section 6 applies as 6 edits and one new file (`tests/test_bf1062_s1_use_skill_agent_overlay.py`, 196 lines); every SEARCH block occurs exactly once. `src/probos/cognitive/skill_catalog.py` +15; `src/probos/tools/use_skill_tool.py` +57 -5; `docs/development/capability-affordance-layer.md` +4 -2.
2. **Lint and architecture.** ruff reports 6 diagnostics on `skill_catalog.py` at the parent and at the head, 2 on `use_skill_tool.py` at both, and 0 on the new test file; pyflakes reports 0 on each; `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
3. **Red-first, run.** The new file against the parent's `src/`: 8 failed and 1 passed of 9. The one that passes is T8 (`test_a_grant_does_not_narrow_the_fallback_of_an_empty_default_set`): at the parent an empty default set already serves the whole catalog, so it holds by construction and guards D4.
4. **The mutation campaign, run** on a scratch checkout holding the emit, with the new file and `tests/test_ad983b_capability_enablement.py` for each mutant (control: 21 passed). M1-M11 are all killed, every named kill test failing. E1 changes nothing observable (0 failed) and SV1 and SV2 survive, as section 7 says.
5. **The focused command (section 5)**, run as `d:/ProbOS/.venv/Scripts/python.exe -m pytest <its 7 files> -q -n 0`: **128 passed, 37 warnings in 22 s**.
6. **Form.** The two tracker entries of section 14 are laid as plain fenced blocks after the lines `PROGRESS.md entry:` and `DECISIONS.md entry:`, the form the tracker tooling reads; their words are unchanged.

**Unchanged:** D1-D8, every `src/` and docs block, the test file, the mutation table, the focused command's file list and the acceptance criteria apart from the numbers above.
