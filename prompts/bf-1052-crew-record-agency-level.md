# BF-1052: the crew record carries the agency level the live trust score earns; the consolidated profile read an agent rank that no agent has (BF-263) (#2135)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5, bridge), 2026-12-12
**Number:** BF-1052
**Status:** Ready to build from main `531ab699fb9c2cc549805bf7f4c9f5f6b2bc2724` after #2116 N2 (BF-1053) merges. The merged head will differ: the build re-runs the oracle of section 12 on it before applying the block.
**Number source:** allocated by the orchestrator (issue #2135 title; the BF ceiling at 20:02Z was BF-1051 over git subjects, issue titles of every state and prompt names). `scripts/ad_ceiling.py` was not run for it, by instruction. Code comments cite `BF-1052 (#2135)`.
**Dependencies:** none for the code and the test. N2 (BF-1053) touches `src/probos/substrate/agent.py`, `spawner.py`, `agent_onboarding.py`, `cognitive/orientation.py` and the four tracker files; this change shares only the tracker files with it, so the tracker commit is built on N2's merged head.
**Estimated tests:** 7 new test functions (16 collected cases) in one new file; no existing test changes.
**Scope:** one PR, three commits: this prompt; the code and test (section 6); the trackers (section 14). One production block in one file (`src/probos/acm.py`), one new test file. No config field, route, response model, event, UI file or dependency.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `src/probos/acm.py`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`. The block below is LF; match after normalising line endings. The new test file is LF. Every line of the SEARCH text is ASCII (the non-ASCII lines of the method, `acm.py:441` and `:446`, are outside it). This contract is ASCII and LF.
**Design verdict:** `Design: holds`. One block replaces blocks 3 and 4 of `get_consolidated_profile`; the score block 3 reads is kept and block 4 derives the level from it with the two helpers four other sites already use.

## 1. Problem

`AgentCapitalService.get_consolidated_profile` (`src/probos/acm.py:443`) builds the profile that two routes send: `GET /api/crew/{agent_id}/record` (`src/probos/routers/crew.py:235`, `:265`) and `GET /api/acm/agents/{agent_id}/profile` (`src/probos/routers/acm.py:37-42`). Its block 4 (`acm.py:486-490`):

```python
        # 4. Earned Agency (AD-357)
        agent = runtime.registry.get(agent_id) if hasattr(runtime, 'registry') else None
        if agent and hasattr(agent, 'rank'):
            from probos.earned_agency import agency_from_rank
            profile["agency_level"] = agency_from_rank(agent.rank).value
```

No agent has a `rank` attribute: `BaseAgent` (`src/probos/substrate/agent.py`) defines none and has no `__getattr__` (section 11), nothing in `src` assigns one (section 11), and `src/probos/cognitive/cognitive_agent.py:3509` says so ("BF-263: ``self.rank`` is never set on agents"). So the key is never sent, and the Service Record's "Earned agency" row (`ui/src/components/personnel/ServiceRecord.tsx:569`, `rec.agency_level || '\u2014'`) shows a dash for every crew member. The issue's reproduction (main `2f95c8ab`, real `AgentCapitalService`, `AgentRegistry` and `BaseAgent` subclass) found the key absent and, as positive control, present when `rank` was set by hand.

No test sees it: the tests that call `get_consolidated_profile` (`tests/test_acm.py`, `test_ad885_acm_unified_lens.py`, `test_ad891_duty_lens.py`, `test_bf1050_acm_skill_summary.py`, `test_bf992_slot_id_readers.py`) never name `agency_level` (section 11). A `MagicMock` agent has every attribute, `rank` included, which is how a test built on a double would pass.

Severity P3 (the issue's): every crew-record request, not a regression, and nothing wrong is displayed (an unknown is shown as unknown).

## 2. Solution

Derive the rank from the live trust score, the BF-263 pattern the Captain chose (issue body, "Repair direction"), with the two helpers the other sites use: `Rank.from_trust` (`src/probos/crew_profile.py:40-49`) and `agency_from_rank` (`src/probos/earned_agency.py:263-270`). The same expression is at `src/probos/routers/agents.py:263` (`agency_from_rank(Rank.from_trust(trust_score)).value`), `src/probos/runtime.py:2386`, `src/probos/cognitive/cognitive_agent.py:9572`, and in the proactive loop (`src/probos/proactive.py:1194-1195` derives the rank from `rt.trust_network.get_score(agent.id)`, `:1453` turns it into `agency_level`).

Block 3 (`acm.py:482-484`) already reads the score; the change keeps that read in a local and block 4 uses it, so the score is read once. Block 4 keeps the registry read: the key is sent only for an agent the registry holds and only when a trust network gave a score.

Rejected, one line each:
- Read `crew_profile.rank` (block 2, `acm.py:473`): a second source of truth, and the Captain ruled it out.
- A shared helper `agency_for(trust_network, agent_id)` across the five sites: a refactor of four files the issue does not need; the expression is one line and already the convention.
- Send the key for every id with a score, registered or not: agency is a property of a live agent (D1).
- Derive from the displayed score (`profile["trust"]`, rounded to 4 places by `format_trust`, `src/probos/config.py:231`, `:311-313`): the level that gates behaviour (`proactive.py:1194-1196`) uses the raw score (D3).

## 3. Decisions

- **D1. Registry presence stays.** `agency_level` is sent only when `runtime.registry.get(agent_id)` returns an agent. An id the registry does not hold (a decommissioned or never-spawned crew member that still has an ACM row and a trust record) gets `trust` but no `agency_level`. The crew-record route already 404s for such an id (`crew.py:258-261`), so this affects only the ACM route.
- **D2. One score read.** Block 3 stores `runtime.trust_network.get_score(agent_id)` in `trust_score` (initially `None`), formats it for `profile["trust"]` as before, and block 4 uses the same value. With no `trust_network` attribute, `trust_score` stays `None`, and neither `trust` nor `agency_level` is sent (as at the base for `trust`). A runtime whose `trust_network` is `None` still raises in block 3, as at the base: unchanged, not in scope.
- **D3. The raw score, not the displayed one.** A score of 0.49996 is shown as trust 0.5 and earns `reactive` (ensign). That matches the roster (`agents.py:260-263`) and the proactive gate (`proactive.py:1194-1196`), which also read the raw score. T1 pins it (`0.49996-shown-as-0.5`).
- **D4. The comment where the field is built** says that `rank` (block 2, from the profile store) and `agency_level` (from the live trust score) can disagree. The issue asks for it; T5 pins the disagreement.
- **D5. `agent is not None`, not `agent`.** `BaseAgent` defines neither `__bool__` nor `__len__` (section 11), so the two are equivalent for every real agent; the explicit form says what is tested.

## 4. Consumers

Every reader of `get_consolidated_profile` and of the key, enumerated (section 11):

| Reader | What it does with `agency_level` | Can it now behave differently? |
|---|---|---|
| `routers/crew.py:265` (`/api/crew/{id}/record`) | passes the profile through, adds `active_assignments`, `billet`, `vision_capable` (`:290-333`); reads no `agency_level` | sends one more key; no logic reads it |
| `routers/acm.py:42` (`/api/acm/agents/{id}/profile`) | returns the profile as is | sends one more key; no UI caller in `ui/src` (section 11) |
| `ServiceRecord.tsx:569` | `labelRow('Earned agency', rec.agency_level \|\| '\u2014')`; `isCrewRecord` accepts a string (`:184-185`, `isOptionalText` `:149-150`); the type is `agency_level?: string \| null` (`:87`) | yes: shows the raw value in place of the dash (below) |
| `ProfileServiceTab.tsx:126` | reads `/record`; names no agency field | no |
| `routers/agents.py:258-263`, `:382` (`agencyLevel` on `/api/agent/{id}/profile`) | derives its own from the same score | no; it now agrees with the record |
| `proactive.py:1194-1195`, `:1453`; `cognitive_agent.py:11515` (reads `params["agency_level"]` from the proactive loop) | derive or receive their own; do not read the profile | no |
| `predictive_branching/executor.py:62-133`, `budget.py:68-79` | take an `agency_level` argument; no caller passes the profile's | no |

**What the Service Record shows.** There are four agency levels, not five (`AgencyLevel`, `earned_agency.py:14-19`): by score, `< 0.5` shows `reactive`, `0.5` to `< 0.7` `suggestive`, `0.7` to `< 0.85` `autonomous`, `>= 0.85` `unrestricted` (thresholds `config.py:219-221`, all inclusive at the lower bound, `crew_profile.py:43-49`). The row prints the value as sent, lower case, with no label map (the profile tab maps `agencyLevel` through `AGENCY_LABELS`, `ui/src/components/profile/ProfileInfoTab.tsx:257`; the Service Record does not). A registered crew member with no trust record shows `suggestive`: `TrustNetwork.get_score` returns the prior mean, 0.5 with the default 2/2 prior (`src/probos/consensus/trust.py:250-253`, `:1020-1021`).

**UI tests.** None pins the absent case: `Earned agency` occurs only at `ServiceRecord.tsx:569` in `ui/src` (section 11). The fixtures already send a value (`ServiceRecord.test.tsx:23` `'autonomous'`, `ServiceRecord.truth.ad1312s1b.test.tsx:40` `'suggestive'`; `:579-590` treats an object as a failed read, which a string is not). The HXI lane's slice 1b (`ff193214d`, AD-1312 s1b M1) is the last commit on the component; it did not change the row.

**`ui/` is not touched.** This change edits no file under `ui/`. Tell the HXI lane: after the restart the "Earned agency" row of every live crew member shows one of `reactive`, `suggestive`, `autonomous`, `unrestricted` in place of the dash; if the lane wants the profile tab's labels there, that is its own change.

**Response shape.** Neither route has a response model: both are typed `-> dict[str, Any]` (`crew.py:236-238`, `acm.py:38`), and neither router file has a `response_model` (section 11). No OpenAPI snapshot covers them (the one OpenAPI read in `tests`, `tests/test_ad1207_fault_visibility.py:219`, builds the document in the test; no `*openapi*` file exists in the repo). The TypeScript type already has the optional key (`ServiceRecord.tsx:87`). No golden file: `scripts/gen_config_reference.py` and `scripts/check_config_facade.py` read config models, which do not change.

**Existing tests that call the profile** (all `tests` callers, section 11). None can fail:

| File | Runtime | Why the key stays absent or harmless |
|---|---|---|
| `tests/test_acm.py:160-257`, `:337-347` | `MagicMock(spec=ProbOSRuntime)` with a float `get_score` and an empty real `AgentRegistry`; `:252` `MagicMock(spec=[])` | no agent is registered (no `register` call in the file), so `agent is None`; `spec=[]` has neither attribute |
| `tests/test_ad885_acm_unified_lens.py:105-120` | `_LensRuntime` with no `registry` and no `trust_network` | both `hasattr` reads are false |
| `tests/test_ad891_duty_lens.py:45-61` | registry with `_StubAgent`, no `trust_network` | `trust_score is None` |
| `tests/test_bf1050_acm_skill_summary.py:55-58`, `:202`, `:212` | `_Runtime(acm, registry, skill_service)` or a `SimpleNamespace` without `trust_network` | `trust_score is None` |
| `tests/test_bf992_slot_id_readers.py:91-94` | `SimpleNamespace(registry, episodic_memory)` | `trust_score is None` |
| `tests/test_ad892_crew_record_api.py:117` | a stub ACM with its own `get_consolidated_profile` | the real method is not called |

**Architecture check.** `AgentCapitalService` spans `acm.py:139-610` (472 lines, 15 methods; limits 500 and 15, `scripts/check_architecture_principles.py:187-188`, `:559-569`). The block adds 7 lines (9 out, 16 in): 479 lines, no new method. No new row.

## 5. Tests

One new file, `tests/test_bf1052_crew_record_agency_level.py` (P-T-1). Real: `AgentCapitalService` on a temporary SQLite directory, `AgentRegistry`, `TrustNetwork` (scores set with `create_with_prior`, `trust.py:358-370`; score `alpha / (alpha + beta)`, `:97-99`), a `BaseAgent` subclass (the pattern of `tests/test_ad1273_agent_rehydration.py:48-67`), `ProfileStore` in memory (`crew_profile.py:604-656`), the crew and ACM routers through `httpx.ASGITransport` (the pattern of `tests/test_bf1050_acm_skill_summary.py:86-90`). Faked: only the runtime, a `SimpleNamespace` carrying the services named. The expected levels are written out.

| # | Name | Asserts | Cases |
|---|---|---|---|
| T1 | `test_the_profile_carries_the_agency_level_the_live_trust_score_earns` | for nine scores (0.25, 0.49, 0.49996, 0.5, 0.69, 0.7, 0.84, 0.85, 0.9): the premise that the real network gives that score exactly, `trust` equals the score rounded to 4 places, `agency_level` equals the written-out level and equals `agency_from_rank(Rank.from_trust(score)).value` (acceptance 1) | 9 |
| T2 | `test_each_crew_member_gets_the_agency_level_of_its_own_score` | two members of one network, 0.25 and 0.9: `reactive` and `unrestricted` | 1 |
| T3 | `test_a_crew_member_the_registry_does_not_hold_gets_no_agency_level` | onboarded, score 0.9, not registered: `trust == 0.9` (premise) and no `agency_level` | 1 |
| T4 | `test_without_a_trust_network_the_profile_has_no_trust_and_no_agency_level` | registered, runtime without `trust_network`: lifecycle state present, neither key, no raise | 1 |
| T5 | `test_the_agency_level_follows_the_trust_score_and_not_the_stored_rank` | profile store says `ensign`, score 0.9: `rank == "ensign"`, `agency_level == "unrestricted"` (D4) | 1 |
| T6 | `test_both_routes_that_send_the_profile_carry_the_agency_level` | `/api/crew/crew-1/record` and `/api/acm/agents/crew-1/profile`, score 0.75: 200, `trust == 0.75`, `agency_level == "autonomous"` | 2 |
| T7 | `test_a_rank_attribute_on_an_agent_is_not_read` | an agent given `rank = Rank.ENSIGN` by hand (the base's positive control), score 0.9: `unrestricted`, not `reactive` (acceptance 3) | 1 |

Expected: **7 test functions, 16 collected cases** (9 + 1 + 1 + 1 + 1 + 2 + 1).

**Red on the base** (only P-T-1 applied): T1 (all nine), T2, T5 and T6 (both) fail on `KeyError: 'agency_level'`; T7 fails on `'reactive' == 'unrestricted'` (the base reads the hand-set rank). T3 and T4 pass: they guard D1 and D2. The module imports nothing new.

**Why a test that stops at a boundary would not do.** The defect sat between the registry (which returns a real agent) and block 4 (which asked that agent for an attribute only a double has). Every test here builds the profile from a registered real agent and a real network, and T6 carries it through both routes to the JSON the Service Record reads.

**Focused check** (`-n 0`):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1052_crew_record_agency_level.py tests/test_acm.py tests/test_bf1050_acm_skill_summary.py tests/test_ad885_acm_unified_lens.py tests/test_ad891_duty_lens.py tests/test_bf992_slot_id_readers.py tests/test_ad892_crew_record_api.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```
After the tracker commit: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`. **None of these commands was run by this draft**; no output is claimed.

**Diff Reviewer properties:**
1. `get_consolidated_profile` sends `agency_level` only when the registry holds the agent and a trust network gave a score; its value is `agency_from_rank(Rank.from_trust(score)).value` for the raw score of that `agent_id`.
2. The trust score is read once (block 3) and used by both `trust` and `agency_level`; `trust` keeps its value and its absence rule.
3. No `rank` attribute of the agent and no `crew_profile.rank` is read for the level; nothing else in the method changes.
4. The comment at the field says the stored `rank` and the trust-derived level can disagree, and cites `BF-1052 (#2135)`.
5. No file under `ui/`, no route, response model, config field or event changes.
6. The test builds its profiles from a registered `BaseAgent` subclass and a real `TrustNetwork`, not a `MagicMock` agent, and its expected levels are written out.

## 6. Implementation

Commit plan: commit 1 is this prompt; commit 2 is P-ACM-1 and P-T-1; commit 3 is the trackers (section 14).

### Section 1 (commit 2): `src/probos/acm.py`

**P-ACM-1** (`src/probos/acm.py`)

SEARCH:
```python
        # 3. Trust (Phase 17)
        if hasattr(runtime, 'trust_network'):
            profile["trust"] = format_trust(runtime.trust_network.get_score(agent_id))

        # 4. Earned Agency (AD-357)
        agent = runtime.registry.get(agent_id) if hasattr(runtime, 'registry') else None
        if agent and hasattr(agent, 'rank'):
            from probos.earned_agency import agency_from_rank
            profile["agency_level"] = agency_from_rank(agent.rank).value
```
REPLACE:
```python
        # 3. Trust (Phase 17). The raw score is kept for block 4, so it is read once.
        trust_score: float | None = None
        if hasattr(runtime, 'trust_network'):
            trust_score = runtime.trust_network.get_score(agent_id)
            profile["trust"] = format_trust(trust_score)

        # 4. Earned Agency (AD-357), from the live trust score of block 3: BF-1052 (#2135). No agent has a
        #    rank attribute (BF-263), so the level is derived as the agent profile route and the proactive
        #    loop derive it, from the raw score. Agency belongs to a live agent: an id the registry does not
        #    hold, or a runtime with no trust network, gets no key. The record's "rank" (block 2) comes from
        #    the profile store, so it can disagree with this trust-derived level.
        agent = runtime.registry.get(agent_id) if hasattr(runtime, 'registry') else None
        if agent is not None and trust_score is not None:
            from probos.crew_profile import Rank
            from probos.earned_agency import agency_from_rank
            profile["agency_level"] = agency_from_rank(Rank.from_trust(trust_score)).value
```

### Section 2 (commit 2): `tests/test_bf1052_crew_record_agency_level.py`

**P-T-1**: CREATE: `tests/test_bf1052_crew_record_agency_level.py`
```python
"""BF-1052 (#2135): the crew record carries the agency level the agent's live trust score earns.

``AgentCapitalService.get_consolidated_profile`` added ``agency_level`` only ``if agent and hasattr(agent, 'rank')``.
No agent has a ``rank`` attribute (BF-263: ``cognitive_agent.py`` says ``self.rank`` is never set on agents), so the
key was never sent: the crew record (``GET /api/crew/{id}/record``) and the ACM profile route never carried it, and
the Service Record's "Earned agency" row showed a dash for every crew member. The level is now derived from the live
trust score, as the agent profile route (``routers/agents.py``) and the proactive loop derive it.

Why a double could not find this: a ``MagicMock`` agent has every attribute, ``rank`` included, so a test built on one
takes the ``hasattr`` branch and passes while no real agent ever does. Here the agents are real ``BaseAgent``
subclasses in a real ``AgentRegistry``, the scores come from a real ``TrustNetwork``, the profile from a real
``AgentCapitalService`` on a temporary SQLite directory, and the routes are driven in process through
``httpx.ASGITransport``. Faked: only the runtime, a plain container holding the services the code under test reads.
The expected levels are written out, not computed by the code under test.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.acm import AgentCapitalService
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import ProfileStore, Rank
from probos.earned_agency import agency_from_rank
from probos.routers import acm as acm_router
from probos.routers import crew as crew_router
from probos.routers.deps import get_runtime
from probos.substrate.agent import BaseAgent
from probos.substrate.registry import AgentRegistry


class _Crew(BaseAgent):
    """A real agent. ``BaseAgent`` sets no ``rank`` attribute, and neither does this subclass."""

    agent_type = "scout"

    async def perceive(self, intent: dict[str, Any]) -> Any:
        return {}

    async def decide(self, observation: Any) -> Any:
        return {}

    async def act(self, plan: Any) -> Any:
        return {"success": True}

    async def report(self, result: Any) -> dict[str, Any]:
        return result


class _Ship:
    """The real services. ``runtime`` hands the profile only the attributes a test names."""

    def __init__(self, acm: AgentCapitalService) -> None:
        self.acm = acm
        self.registry = AgentRegistry()
        self.trust = TrustNetwork()

    async def crew_member(
        self, agent_id: str, *, alpha: float | None = None, beta: float | None = None, registered: bool = True,
    ) -> _Crew:
        agent = _Crew(agent_id=agent_id, pool="crew")
        assert not hasattr(agent, "rank"), "premise: a real agent has no rank attribute (BF-263)"
        await self.acm.onboard(agent_id, agent.agent_type, "crew", "science")
        if alpha is not None and beta is not None:
            self.trust.create_with_prior(agent_id, alpha, beta)
        if registered:
            await self.registry.register(agent)
        return agent

    def runtime(self, **extra: Any) -> SimpleNamespace:
        return SimpleNamespace(acm=self.acm, registry=self.registry, trust_network=self.trust, **extra)


@pytest_asyncio.fixture
async def ship(tmp_path: Any):
    acm = AgentCapitalService(data_dir=str(tmp_path))
    await acm.start()
    try:
        yield _Ship(acm)
    finally:
        await acm.stop()


# (alpha, beta) of the Beta prior, the score it gives, and the level that score earns. The thresholds are 0.5
# (lieutenant), 0.7 (commander) and 0.85 (senior), each inclusive (crew_profile.py, Rank.from_trust). 0.49996 is
# shown as trust 0.5 (4 places) and still earns the ensign's level: the level is read from the raw score.
_LEVELS = [
    pytest.param(1, 3, 0.25, "reactive", id="0.25-ensign"),
    pytest.param(49, 51, 0.49, "reactive", id="0.49-below-lieutenant"),
    pytest.param(49996, 50004, 0.49996, "reactive", id="0.49996-shown-as-0.5"),
    pytest.param(1, 1, 0.5, "suggestive", id="0.5-lieutenant"),
    pytest.param(69, 31, 0.69, "suggestive", id="0.69-below-commander"),
    pytest.param(7, 3, 0.7, "autonomous", id="0.7-commander"),
    pytest.param(84, 16, 0.84, "autonomous", id="0.84-below-senior"),
    pytest.param(17, 3, 0.85, "unrestricted", id="0.85-senior"),
    pytest.param(9, 1, 0.9, "unrestricted", id="0.9-senior"),
]


@pytest.mark.parametrize(("alpha", "beta", "score", "level"), _LEVELS)
async def test_the_profile_carries_the_agency_level_the_live_trust_score_earns(
    ship: _Ship, alpha: int, beta: int, score: float, level: str,
) -> None:
    await ship.crew_member("crew-1", alpha=alpha, beta=beta)
    assert ship.trust.get_score("crew-1") == score, "premise: the real network gives exactly this score"

    profile = await ship.acm.get_consolidated_profile("crew-1", ship.runtime())

    assert profile["trust"] == round(score, 4)
    assert profile["agency_level"] == level
    assert profile["agency_level"] == agency_from_rank(Rank.from_trust(score)).value  # the issue's acceptance 1


async def test_each_crew_member_gets_the_agency_level_of_its_own_score(ship: _Ship) -> None:
    await ship.crew_member("crew-low", alpha=1, beta=3)
    await ship.crew_member("crew-high", alpha=9, beta=1)
    runtime = ship.runtime()

    low = await ship.acm.get_consolidated_profile("crew-low", runtime)
    high = await ship.acm.get_consolidated_profile("crew-high", runtime)

    assert (low["trust"], low["agency_level"]) == (0.25, "reactive")
    assert (high["trust"], high["agency_level"]) == (0.9, "unrestricted")


async def test_a_crew_member_the_registry_does_not_hold_gets_no_agency_level(ship: _Ship) -> None:
    await ship.crew_member("crew-gone", alpha=9, beta=1, registered=False)

    profile = await ship.acm.get_consolidated_profile("crew-gone", ship.runtime())

    assert profile["trust"] == 0.9, "premise: the score is still read and shown"
    assert "agency_level" not in profile


async def test_without_a_trust_network_the_profile_has_no_trust_and_no_agency_level(ship: _Ship) -> None:
    await ship.crew_member("crew-1")

    profile = await ship.acm.get_consolidated_profile("crew-1", SimpleNamespace(acm=ship.acm, registry=ship.registry))

    assert profile["lifecycle_state"] == "probationary"
    assert "trust" not in profile
    assert "agency_level" not in profile


async def test_the_agency_level_follows_the_trust_score_and_not_the_stored_rank(ship: _Ship) -> None:
    await ship.crew_member("crew-1", alpha=9, beta=1)
    store = ProfileStore()  # in memory
    try:
        store.get_or_create("crew-1", "scout", "crew", callsign="Wesley", department="science", rank=Rank.ENSIGN)
        profile = await ship.acm.get_consolidated_profile("crew-1", ship.runtime(profile_store=store))
    finally:
        store.close()

    assert profile["rank"] == "ensign"  # the profile store's rank, block 2
    assert profile["agency_level"] == "unrestricted"  # the live score's level: the two can disagree


@pytest.mark.parametrize(
    "route", ["/api/crew/crew-1/record", "/api/acm/agents/crew-1/profile"], ids=["crew-record", "acm-profile"],
)
async def test_both_routes_that_send_the_profile_carry_the_agency_level(ship: _Ship, route: str) -> None:
    await ship.crew_member("crew-1", alpha=3, beta=1)
    runtime = ship.runtime()
    app = FastAPI()
    app.include_router(crew_router.router)
    app.include_router(acm_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(route)

    assert response.status_code == 200
    body = response.json()
    assert body["agent_id"] == "crew-1"
    assert (body["trust"], body["agency_level"]) == (0.75, "autonomous")


async def test_a_rank_attribute_on_an_agent_is_not_read(ship: _Ship) -> None:
    agent = await ship.crew_member("crew-1", alpha=9, beta=1)
    setattr(agent, "rank", Rank.ENSIGN)  # the base read this: an ensign's level would be "reactive"

    profile = await ship.acm.get_consolidated_profile("crew-1", ship.runtime())

    assert profile["agency_level"] == "unrestricted"
```

**Core and scaffolding.** Core: every assertion on `agency_level`, `trust` and `rank`, the nine scores and their levels, the registered-real-agent premise, and T3/T4's absence assertions. Scaffolding a Builder may adapt without a contract change: the `_Ship` helper, the agent's department and pool, the `ProfileStore` construction, and how the app is built in T6. The test runs under `asyncio_mode = "auto"` (`pyproject.toml:181`), as `tests/test_bf1050_acm_skill_summary.py` does.

## 7. Mutation table (to execute; not run)

Standards (`docs/development/engineering-principles.md:41-47`): run the unmutated baseline first and abort if it is red; mutate in place with a `.mutbak` sibling and restore in `finally`; each anchor is one line (a CRLF tree); an anchor not found is INERT, not killed; a timeout is INVALID. **Campaign of record:** none yet. Whoever runs this table first records the base tree and the sha256 of `src/probos/acm.py`, `src/probos/crew_profile.py` and the new test file; a Builder whose files match does not repeat it. The "killed by" column is a reading of the assertions, to be confirmed by the run.

Mutants M1 to M4 and M8 to M15 are in P-ACM-1's REPLACE text; M5 to M7 are in `src/probos/crew_profile.py` (unchanged by this contract; they show the boundaries are pinned).

| # | Mutant | Killed by |
|---|---|---|
| M1 | the whole block reverted to the base (`if agent and hasattr(agent, 'rank'):` ... `agency_from_rank(agent.rank)`) | T1, T2, T5, T6, T7 |
| M2 | the `hasattr` read restored as an override: `Rank.from_trust(trust_score)` -> `getattr(agent, "rank", None) or Rank.from_trust(trust_score)` | T7 |
| M3 | the score read from the wrong agent: `Rank.from_trust(trust_score)` -> `Rank.from_trust(runtime.trust_network.get_score(agent.agent_type))` (the prior, 0.5) | T1 (all but `0.5-lieutenant` and `0.69-below-commander`), T2, T5, T6, T7 |
| M4 | off by one at the lieutenant boundary through the displayed score: `Rank.from_trust(trust_score)` -> `Rank.from_trust(profile["trust"])` | T1 `0.49996-shown-as-0.5` |
| M5 | `crew_profile.py:47`: `>= TRUST_LIEUTENANT` -> `> TRUST_LIEUTENANT` | T1 `0.5-lieutenant` |
| M6 | `crew_profile.py:45`: `>= TRUST_COMMANDER` -> `> TRUST_COMMANDER` | T1 `0.7-commander` |
| M7 | `crew_profile.py:43`: `>= TRUST_SENIOR` -> `> TRUST_SENIOR` | T1 `0.85-senior` |
| M8 | the key sent when the agent is absent from the registry: `agent is not None and trust_score is not None` -> `trust_score is not None` | T3 |
| M9 | the key sent with no trust network: `agent is not None and trust_score is not None` -> `agent is not None` | T4 (`Rank.from_trust(None)` raises `TypeError`) |
| M10 | the key never sent: the `profile["agency_level"] = ...` line -> `pass` | T1, T2, T5, T6, T7 |
| M11 | the level from the stored rank: `Rank.from_trust(trust_score)` -> `Rank(profile.get("rank", "ensign"))` | T5; T1, T2, T6, T7 (no store: `ensign`, `reactive`) |
| M12 | the rank sent in place of the agency: `agency_from_rank(Rank.from_trust(trust_score)).value` -> `Rank.from_trust(trust_score).value` | T1, T2, T5, T6, T7 |
| M13 | block 4 reads the score again: `Rank.from_trust(trust_score)` -> `Rank.from_trust(runtime.trust_network.get_score(agent_id))` | **survivor by design**: equivalent (`get_score` is a pure read); D2 is held by Diff Reviewer property 2 |
| M14 | `agent is not None` -> `agent` | **survivor by design**: `BaseAgent` defines neither `__bool__` nor `__len__` (D5) |
| M15 | block 3: `format_trust(trust_score)` -> `format_trust(runtime.trust_network.get_score(agent_id))` | **survivor by design**: equivalent |

Also survivors by design: the wording of the comments.

## 8. What This Does NOT Change

- Blocks 1, 2 and 5 to 9 of `get_consolidated_profile`; the absence rule and value of `trust`; `crew_profile.rank` and its staleness (the issue's "Not in this issue").
- `routers/crew.py`, `routers/acm.py`, `routers/agents.py` (its `agency_level = "ensign"` default at `:258`, a rank value used as an agency value when there is no trust network, is not touched), `proactive.py`, `runtime.py`, `cognitive_agent.py`, `Rank.from_trust`, `agency_from_rank`, the thresholds, the meaning of the agency levels.
- Everything under `ui/` (HXI lane), every config model and config reference, every route signature and event type, `pyproject.toml`, `uv.lock`, `THIRD_PARTY_LICENSES.md`; every existing test. The live data directory is not read or written.

## 9. Acceptance Criteria

- Red first: with only P-T-1 applied, T1 (9 cases), T2, T5, T6 (2 cases) and T7 fail and T3 and T4 pass. Then P-ACM-1 is applied and all 16 cases pass.
- The issue's acceptance: (1) for a registered crew member with a trust score, the consolidated profile and the crew record carry `agency_level == agency_from_rank(Rank.from_trust(score)).value` (T1, T6); (2) the test builds the profile from a real agent and a real trust network and fails on the base (section 5, red first); (3) the `hasattr(agent, 'rank')` read is gone and a hand-set `rank` is not read (P-ACM-1, T7).
- The focused check of section 5 is green; M1 to M12 are killed; M13 to M15 survive by design.
- `scripts/check_architecture_principles.py --check` passes with no new or changed row (`AgentCapitalService` 479 lines, 15 methods).
- The tracker commit leaves `scripts/gen_ad_ledger.py --check` green.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
- **License posture:** no new dependency; the test imports the standard library, `pytest`, `pytest_asyncio`, `fastapi`, `httpx` and `probos` modules that `tests/test_bf1050_acm_skill_summary.py` and `tests/test_ad1273_agent_rehydration.py` already import.

## 10. Verified Against Codebase (2026-12-12, base `531ab699fb9c2cc549805bf7f4c9f5f6b2bc2724`)

`git rev-parse HEAD` = `531ab699fb9c2cc549805bf7f4c9f5f6b2bc2724`. Line numbers are this base's.

```
Read src/probos/acm.py:443-490
  443: async def get_consolidated_profile(
  473: profile["rank"] = crew_profile.rank.value
  482: # 3. Trust (Phase 17)
  483: if hasattr(runtime, 'trust_network'):
  484: profile["trust"] = format_trust(runtime.trust_network.get_score(agent_id))
  486: # 4. Earned Agency (AD-357)
  487: agent = runtime.registry.get(agent_id) if hasattr(runtime, 'registry') else None
  488: if agent and hasattr(agent, 'rank'):
  490: profile["agency_level"] = agency_from_rank(agent.rank).value
grep "agent\b|registry" src/probos/acm.py -> 576: block 9 re-reads the registry as agent_obj; `agent` unused after 490
grep "Rank|earned_agency" src/probos/acm.py -> 489 only (Rank not imported in acm.py)
grep "^class |def " src/probos/acm.py -> 139 class AgentCapitalService; 15 methods (146..596); wc -l = 610
Read src/probos/crew_profile.py:32-49 -> Rank ENSIGN/LIEUTENANT/COMMANDER/SENIOR;
  40 from_trust: >= SENIOR, >= COMMANDER, >= LIEUTENANT, else ENSIGN
grep "^TRUST_" src/probos/config.py -> 219 TRUST_SENIOR = 0.85; 220 TRUST_COMMANDER = 0.7; 221 TRUST_LIEUTENANT = 0.5;
  222 TRUST_DEFAULT = 0.5; 231 TRUST_DISPLAY_PRECISION = 4; 311-313 format_trust = round(value, precision)
Read src/probos/earned_agency.py:14-19 -> AgencyLevel REACTIVE/SUGGESTIVE/AUTONOMOUS/UNRESTRICTED (four)
Read src/probos/earned_agency.py:263-270 -> agency_from_rank: ENSIGN->REACTIVE ... SENIOR->UNRESTRICTED
Read src/probos/routers/agents.py:254-264 -> 258 agency_level = "ensign"; 260 get_score(agent.id);
  263 agency_level = agency_from_rank(Rank.from_trust(trust_score)).value; 382 "agencyLevel": agency_level
grep "Rank\.from_trust" src/probos -> runtime.py:2386, cognitive_agent.py:9571-9572, proactive.py:1195,
  agents.py:261/263 (and others)
Read src/probos/proactive.py:1194-1196 -> trust_score = rt.trust_network.get_score(agent.id);
  rank = Rank.from_trust(trust_score)
grep "agency_level" src/probos -> acm.py:490; cognitive_agent.py:11515/11523/11530 (params); proactive.py:1453;
  agents.py:258/263/382; predictive_branching executor.py:62/80/129/133, budget.py:68/79
grep "get_consolidated_profile" src/probos -> acm.py:443; routers/acm.py:42; routers/crew.py:241/265
Read src/probos/routers/crew.py:235-333 -> 258-261 404 when registry lacks the id; 265 profile; returns dict[str, Any]
Read src/probos/routers/acm.py:1-42 -> prefix /api/acm; 37 @router.get("/agents/{agent_id}/profile"); 42 returns profile
grep "APIRouter\(" routers/{agents,crew,acm}.py -> /api/agent, /api/crew, /api/acm
grep "response_model" routers/{crew,acm}.py -> no match
Glob "**/*openapi*" -> no files; grep "openapi" tests -> test_ad1207_fault_visibility.py:20/219 (built in test)
Read src/probos/consensus/trust.py -> 97-99 score = alpha/(alpha+beta); 250-253 prior 2.0/2.0;
  358-370 create_with_prior; 1017-1022 get_score (record or prior mean)
Read src/probos/crew_profile.py:427-456, 604-695 -> CrewProfile rank default ENSIGN; ProfileStore(db_path="") in memory;
  get_or_create(agent_id, agent_type, pool, **defaults); close()
grep "__getattr__|rank" src/probos/substrate/agent.py -> no match; 41-42 __init__(pool, **kwargs), id from agent_id
grep "abstractmethod" src/probos/substrate/agent.py -> 61 perceive, 65 decide, 69 act, 73 report
grep "def __bool__|def __len__" src/probos/substrate/agent.py -> no match
Read src/probos/substrate/registry.py -> 29 async register(agent); 58 get(agent_id)
Read ui/src/components/personnel/ServiceRecord.tsx -> 87 agency_level?: string | null; 149-150 isOptionalText;
  184-185 agency_level checked by isOptionalText; 569 labelRow('Earned agency', rec.agency_level || '\u2014')
grep "agency_level|agencyLevel" ui/src -> ServiceRecord.tsx:87/185/569; ServiceRecord.test.tsx:23 'autonomous';
  ServiceRecord.truth.ad1312s1b.test.tsx:40 'suggestive', :579-590 object case; ProfileInfoTab.tsx:257 AGENCY_LABELS
grep "Earned agency" ui/src -> ServiceRecord.tsx:569 only
grep "agency|Agency" ui/src/components/profile/ProfileServiceTab.tsx -> no match (reads /record at :126)
git log --oneline -3 -- ui/src/components/personnel/ServiceRecord.tsx -> ff193214d AD-1312 s1b M1 (latest)
Read tests/test_acm.py:158-257 -> MagicMock(spec=ProbOSRuntime), float get_score, AgentRegistry() empty; 252 spec=[]
grep "\.register\(|register_agent" tests/test_acm.py -> no match
Read tests/test_ad885_acm_unified_lens.py:78-120 -> _LensRuntime: tool_registry, catalog, profile_store only
Read tests/test_ad891_duty_lens.py:28-61 -> registry of _StubAgent, no trust_network
Read tests/test_bf1050_acm_skill_summary.py:46-136 -> _Runtime(acm, registry, skill_service); _client_for ASGITransport
Read tests/test_bf992_slot_id_readers.py:88-99 -> SimpleNamespace(registry, episodic_memory)
Read tests/test_ad1273_agent_rehydration.py:48-67 -> BaseAgent subclass pattern; :620 _CrewAgent(agent_id="crew-1")
Read scripts/check_architecture_principles.py:187-188, 555-569 -> SRP_MAX_BODY_LINES 500, SRP_MAX_DIRECT_METHODS 15
grep "asyncio_mode|addopts" pyproject.toml -> 181 asyncio_mode = "auto"; 196 addopts -n 16 --dist=loadfile
git ls-files --eol src/probos/acm.py PROGRESS.md DECISIONS.md docs/development/ad-ledger-snapshot.json
  docs/development/open-ads-report.md -> i/lf w/crlf for all five
grep "^# ProbOS Progress|^## Era V" PROGRESS.md DECISIONS.md -> PROGRESS.md:1; DECISIONS.md:11 (heading holds an em dash)
git show --stat 87b6e05c6 -> tracker precedent: DECISIONS.md, PROGRESS.md, ad-ledger-snapshot.json, open-ads-report.md
Glob tests/test_bf1052* -> no files
```

## 11. Absence Verified (2026-12-12)

```
CLAIM: nothing in src assigns a rank attribute
RUN:   Grep "\.rank\s*=[^=]" src/probos
FOUND: no match
HOLDS: yes

CLAIM: no agent class declares or sets rank
RUN:   Grep "setattr\([^)]*['\"]rank['\"]|def rank\b|    rank:" src/probos
FOUND: chat_facilitator.py:290 (ChatFacilitator.rank, a method on no agent); dataclass fields on agent_work.py:164,
       protocols.py:167 (EventLogQueryAudit), orientation.py:40, crew_profile.py:450 (CrewProfile) and parameters
       elsewhere; none on BaseAgent or CognitiveAgent
HOLDS: yes; and Grep "__getattr__|rank" src/probos/substrate/agent.py finds nothing

CLAIM: no Python code reads the profile's agency_level
RUN:   Grep "agency_level=|\[\"agency_level\"\]|get\(\"agency_level\"" src/probos
FOUND: acm.py:490 (the write); cognitive_agent.py:11515 (proactive params); executor.py:80, :133 (its own argument)
HOLDS: yes

CLAIM: only two routes send the profile
RUN:   Grep "get_consolidated_profile" src/probos
FOUND: acm.py:443 (definition), routers/acm.py:42, routers/crew.py:241 (docstring), :265
HOLDS: yes

CLAIM: no test of the profile names agency_level
RUN:   Grep "agency_level" tests (whole tree)
FOUND: proactive/cognitive param fixtures only (bf934_world.py, test_ad576, test_ad630, test_ad633, test_ad644,
       test_bf034, test_bf037, test_bf1020_s1, test_bf950, test_counselor_therapeutic, test_proactive, test_provenance_boundary,
       test_self_monitoring, test_temporal_context); none in the six files that call get_consolidated_profile
HOLDS: yes

CLAIM: no UI test pins the dash of the Earned agency row; no UI code calls the ACM profile route
RUN:   Grep "Earned agency" ui/src; Grep "acm/agents|/record`|crew/\$\{" ui/src (excluding __tests__)
FOUND: ServiceRecord.tsx:569 only; /record read by ServiceRecord.tsx:263 and ProfileServiceTab.tsx:126; no acm/agents
HOLDS: yes

CLAIM: no route response model or OpenAPI golden covers the two routes
RUN:   Grep "response_model" routers/{crew,acm}.py; Glob "**/*openapi*"; Grep "openapi" tests
FOUND: none; none; test_ad1207_fault_visibility.py builds its document in the test
HOLDS: yes
```

## 12. Check again at build time

On the merged head after N2: re-run `git ls-files --eol src/probos/acm.py` and confirm the SEARCH text of P-ACM-1 occurs exactly once (N2 does not touch `acm.py`, so it should be unchanged at `:482-490`); re-run the class line count (`acm.py` class span must stay under 500 with the block); re-run `Grep "get_consolidated_profile" tests` and `Grep "agency_level" tests` for a caller added since this base.

## 13. Prior Art and Blind Spots

- **Internal prior art.** BF-263 (the live-trust derivation, `cognitive_agent.py:3509`, `:9571-9572`) is the pattern adopted. BF-1050 (#2129, `tests/test_bf1050_acm_skill_summary.py`) is the precedent for the test: a real service in place of a `MagicMock` that held the attributes the code wanted. Absorbed both.
- **External prior art.** Skipped: this is ProbOS-specific plumbing (which existing value feeds one dictionary key) with no outside analogue; `docs/research/reference-projects.md` was not consulted for it (date used: 2026-12-12).
- **Blind spot 1, a displayed boundary.** A score just under a threshold is shown rounded up (0.49996 as 0.5) beside the lower level. D3 keeps the raw score because that is what gates behaviour; T1 pins it; the live check names it.
- **Blind spot 2, two "rank"s on one page.** The record's `rank` (profile store) and the new level (live trust) can disagree, for example `ensign` beside `unrestricted`. D4's comment and T5 record it; resolving the stored rank's staleness is the issue's "Not in this issue".
- **Blind spot 3, the prior.** A registered member with no trust record shows `suggestive` (prior mean 0.5 sits on the lieutenant threshold), as the roster's `agencyLevel` already does. Recorded, not changed.
- **Blind spot 4, a fifth level.** The request named five agency levels; `AgencyLevel` has four (`earned_agency.py:14-19`). The contract uses four.
- **Considered, deferred.** `routers/agents.py:258` defaults `agency_level` to `"ensign"`, a rank value, when there is no trust network: another reader, out of scope by the issue; not filed here.

## 14. Rollout

**Tracking**, in a separate tracker commit built on N2's merged head (the precedent is `87b6e05c6`: `PROGRESS.md`, `DECISIONS.md` and the generated ledger pair; no roadmap row). Put each entry at the top of its log (PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under the `## Era V` heading at `DECISIONS.md:11`), then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`; commit whatever the generator writes.

PROGRESS.md entry:
```
**BF-1052 (2026-12-12), #2135 -- the crew record carries the agency level the live trust score earns; the consolidated profile read an agent rank that no agent has.**
- **Cause.** `AgentCapitalService.get_consolidated_profile` added `agency_level` only when the registry's agent had a `rank` attribute. No agent has one (BF-263), so the crew record (`GET /api/crew/{id}/record`) and the ACM profile route never carried the key, and the Service Record's "Earned agency" row showed a dash for every crew member. No test named the key; a `MagicMock` agent has every attribute, which is how a double would have passed.
- **Change.** The block derives the level from the live trust score, as the agent profile route and the proactive loop do: `agency_from_rank(Rank.from_trust(score))`, from the raw score block 3 already reads, read once. The key is sent only for an agent the registry holds and only when a trust network gave a score. The agent's `rank` attribute is no longer read. A comment where the field is built says the record's `rank` (from the profile store) can disagree with the trust-derived level. No route, config, UI file or event changes.
- **The Captain sees.** After the next restart, the "Earned agency" row of each live crew member shows `reactive`, `suggestive`, `autonomous` or `unrestricted`, equal to the agent profile's `agencyLevel` for the same member.
- **Recorded, not done.** The staleness of the stored `rank`; a score just under a threshold is shown rounded up beside the lower level (the level is read from the raw score, as the proactive gate reads it); `routers/agents.py` defaults its `agency_level` to the rank value `"ensign"` when there is no trust network.
- Tests `tests/test_bf1052_crew_record_agency_level.py` (7 functions, 16 cases). Contract `prompts/bf-1052-crew-record-agency-level.md`.
```

DECISIONS.md entry:
```
### BF-1052 -- the crew record's agency level comes from the live trust score, not from an agent rank (2026-12-12, #2135)

- **The source.** `get_consolidated_profile` derives `agency_level` as `agency_from_rank(Rank.from_trust(score))` from the live trust score, the BF-263 pattern of the agent profile route, the runtime and the proactive loop. No agent carries a `rank` attribute. Rejected: the profile store's `rank` (a second source of truth that can be stale; the Captain's direction); a shared helper across the five sites (a refactor the bug does not need).
- **One read.** Block 3 keeps the raw score it reads for `trust`, and block 4 uses it; the displayed `trust` is rounded to 4 places, the level is not derived from it, because the proactive gate reads the raw score.
- **A live agent only.** The key is sent only when the registry holds the agent and a trust network gave a score; otherwise it is absent, as `trust` is absent without a network.
- **Two ranks can disagree.** The record's `rank` comes from the profile store and its `agency_level` from the live score; the comment at the field says so, and the test pins it.
```

**The PR:** title `#2135 BF-1052: the crew record carries agency_level, derived from the live trust score`; body `Refs #2135` (no closing keyword: the orchestrator closes the issue with a note), the "proves" and "does not prove" paragraphs below, and the focused and gate receipts.

**After the merge** (the orchestrator): close #2135 as completed with a note naming the PR, the merge commit, the tests (7 functions, 16 cases) and the live check below as the Captain's after the restart. No parent issue and no checklist to tick. Tell the HXI lane what the Service Record row now shows (section 4).

**What the PR proves:** that, with a real `AgentCapitalService`, `AgentRegistry`, `TrustNetwork` and a registered `BaseAgent` subclass, the consolidated profile carries `agency_level` equal to `agency_from_rank(Rank.from_trust(score)).value` at nine scores including each threshold and a score shown rounded up across one; that each member gets its own score's level; that the crew-record and ACM profile routes send it in their JSON; that a hand-set `rank` attribute is not read; that the stored `rank` and the level can differ; and that an id the registry does not hold, or a runtime with no trust network, gets no key. **What it does not prove:** that any running vessel shows it (nothing is deployed before the Captain's restart; no live data was read); what the Service Record renders (no UI test runs here; the component is unchanged); that the stored `rank` is right; that the agency levels mean what they should.

**Live check (Q4), after the Captain's next restart.** Read-only, not verified here. For one live crew member `<id>`: `GET /api/crew/<id>/record` and `GET /api/agent/<id>/profile`. Expected: the record's `agency_level` equals the profile's `agencyLevel`, and equals the derivation of the record's `trust` by the thresholds (`< 0.5` reactive, `< 0.7` suggestive, `< 0.85` autonomous, else unrestricted), except within 0.00005 below a threshold, where the displayed `trust` is rounded up and the level is the lower one (D3). The Service Record's "Earned agency" row shows the same value. An absent `agency_level` for a live member means the block did not run (a runtime with no trust network) or the vessel runs an older build.

**What could go wrong.** (1) A registered member whose trust network raises in `get_score`: block 3 raised before, it still does (unchanged). (2) The level and the stored `rank` disagree on the page: by design (D4). (3) A new member shows `suggestive` at the prior: as the roster already does.

**What this contract must not claim about the vessel:** that any crew member's record shows a level today; what level any member has; anything about the live data directory, which was not read.
