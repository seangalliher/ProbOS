# #2116 G1 and #1523 F-457: the full dream's engine gets the runtime's emitter behind `dreaming.dream_events_enabled` (default off); a convergence event's `agents` holds callsigns; the retrieval-concern handler keys the live agent's profile

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-12 -- read-only consult, to be saved by the orchestrator as `prompts/issue2116-g1-dream-engine-events.md`
**Revised by:** orchestrator (main lane), 2026-12-12 -- the Number line records the allocated number (BF-1051), the Status line records that this lane's BF-1006 residuals (PR #2128) and `prompts/bf932-residuals-c-d-doc.md` (PR #2130) are merged (main `295bac14`), and section 14 states the tracker entries with that number and without a roadmap row; no block, claim or count changed. Revised again after the first build: section 12 and its block P-T1270-1 are added, because `tests/test_ad1270e2b_cognition_models.py` pins the whole default dump of `DreamingConfig` and the first build's third focused command measured 2 failed and 330 passed without the new field in it; the consumers bullet of section 4, the estimate and the line-endings list name that file; no other block changed. Revised a third time after review round 1 of the first build and the Architect's round-1 consult (findings R1 to R4): sections 14 to 18 and block P-T1270E1-1 of section 13 are added, because two more consumers of the new field were missed (`tests/test_ad1270e1_config_facade.py` asserts the field count, 1912 to 1913, and `tests/test_ad1152_agentic_correlation.py` hashes the whole default `SystemConfig` dump), because the handler's slot resolver was wired only with the reminiscence engine (the resolver gets its own setter, `CounselorAgent.set_slot_resolver`, bound in `startup/finalize.py` before `initialize()` and outside the reminiscence block, with a new test file), and because two texts said every converging agent gets a direct message where the Counselor sends one only below an independence score of 0.1; the Number line names the prompts ceiling BF-1048; sections 4, 5, 7, 9 and 11, the estimate and the line-endings list follow; sections 13 to 18 are applied as commits appended after the review.
**Status:** Ready to build from main `295bac14`: this lane's BF-1006 residuals (PR #2128) and `prompts/bf932-residuals-c-d-doc.md` (PR #2130) are merged (section 12).
**Number:** BF-1051, allocated by the orchestrator on 2026-12-12 from the four sources the standing order names (highest found: `git log --all` subjects BF-1048, GitHub issue titles of every state BF-1050 (#2129, filed 2026-12-12 10:52Z), `prompts/bf-*.md` first numbers BF-1048, the roadmap BF-927). No block carries it; comments cite `#2116 G1` and `#1523 F-457`.
**Dependencies:** none.
**Estimated tests:** 9 new test functions in 3 new files; 1 hand-built Counselor edit in an existing test (`test_ad541c`) and 3 pinned-dump or pinned-count edits in others (`test_ad1270e2b`, `test_ad1270e1`, `test_ad1152`).
**Scope:** one PR, two code commits (D4), plus the commit of this prompt and a tracker commit, one review, one canonical full gate.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for every edited file: `src/probos/cognitive/dreaming.py`, `src/probos/startup/dreaming.py`, `src/probos/config_models/cognition.py`, `src/probos/events.py`, `src/probos/cognitive/counselor.py`, `config/system.yaml`, `docs/development/config-profiles.yaml`, `docs/development/config-facade-baseline.yaml`, `docs/development/config-reference.md`, `tests/test_ad541c_retrieval_practice.py`, `tests/test_ad1270e2b_cognition_models.py`, `src/probos/startup/finalize.py`, `tests/test_ad1270e1_config_facade.py` and `tests/test_ad1152_agentic_correlation.py`. Blocks are LF; match after normalising. New files are LF. All new text is ASCII. The generated artifacts (GEN-1, GEN-2) are whatever their scripts write.

## 1. Problem

- `startup/dreaming.py:178-205` builds `DreamingEngine(...)` without an emitter. Only the scheduler gets one (`:213`), and `:176` goes to `build_procedure_challenger`. The engine's three emits, guarded by `hasattr` (`cognitive/dreaming.py:1250`, `:1285`, `:2890`), therefore never fire.
- `WrongConvergenceDetectedEvent.agents` (`events.py:987`) and `ConvergenceDetectedEvent.agents` (`:975`) do not say what they hold.
- `CounselorAgent._on_retrieval_practice_concern` (`counselor.py:2053-2082`) writes the profile under the event's `agent_id`. That is the episode's memory key (BF-989, `:2506-2508`), but the sweep reads profiles by slot id (`:999`, `:1021-1029`).

## 2. Solution

1. `DreamingEngine.__init__` takes `emit_event_fn: Callable[..., Any] | None = None` and stores it in `self._emit_event_fn`.
2. Startup passes `emit_event_fn if dream_cfg.dream_events_enabled else None`.
3. New field `DreamingConfig.dream_events_enabled`, default False. `config/system.yaml` sets it to false.
4. Docstrings declare that `agents` holds callsigns.
5. The retrieval handler resolves the slot the way `_initiate_reminiscence_session` does (`:2514-2519`), keeps no profile for a key with no live agent, and hands the session the memory key.

Rejected: the scheduler handing its emitter to the engine (a private cross-object write); a setter (the emitter exists at construction); a per-event list setting (`convergence_detected` has no in-process subscriber); fixing the repeated events (G1-a) here (a design of its own).

## 3. Decisions

- **D1.** One bool covers all three events. Off, the default, preserves today's behaviour. Turning it on is the Captain's decision.
- **D2.** The `hasattr` guards stay: `test_ad541c:418-448` builds engines with `object.__new__`. No Step 7g or Step 11 line changes.
- **D3.** `agents` holds callsigns. No producer changes.
- **D4.** Commit 1 is G1 + F-457; commit 2 is the retrieval handler.

## 4. Consumers

- **`DreamingEngine(`:** `startup/dreaming.py:178`, the only `src` site (A2). In tests, `_make_engine` (`test_ad551:48-84`) forwards `**overrides`; tests that set `engine._emit_event_fn` after construction still work.
- **`dream_events_enabled`:** read by `startup/dreaming.py` only. Checked by `check_config_profiles.py`, `check_config_facade.py`, `gen_config_reference.py`, `test_ad1185:864-866` and `test_ad1270e2b:317`; and pinned by `test_ad1270e2b`'s `EXPECTED_DUMPS` (`:77`, the `DreamingConfig` entry at `:92-`), which `test_system_config_dump_is_unchanged_for_the_moved_field[dreaming]` (`:363-367`) and `test_constructing_with_no_arguments_matches_the_pre_move_dump[DreamingConfig]` (`:392-`) compare with the model's dump (section 12); by the field count of `test_ad1270e1_config_facade.py:1596` (`field_definitions`, 1912 to 1913, section 13); and by the digest of the whole default `SystemConfig` dump in `test_ad1152_agentic_correlation.py:598-612`, whose rule is that an added field gets a pop line (section 14).
- **`CounselorAgent.set_slot_resolver`:** new (section 15); called by `startup/finalize.py` before `initialize()` and outside the reminiscence block (section 16). The AD-541d source scan (`test_ad541d:556-569`) and the `initialize` argument scan (`test_counselor_therapeutic:560-578`) keep passing; the two tests that set `_reminiscence_resolve_slot` directly (`test_ad541c:603`, `test_ad541d:96`) write the attribute the setter writes.
- **`_on_retrieval_practice_concern`:** `counselor.py:1092`; tests `test_ad541d:394`, `:418`, `:433` and `test_ad541c:604`.

## 5. Tests

| # | Name | File | Asserts | Boundary |
|---|---|---|---|---|
| T1 | `test_a_dream_wrong_convergence_reaches_the_counselor_and_dms_each_converging_agent_by_callsign` | `tests/test_issue2116_g1_dream_events.py` | Events in order (convergence, wrong); `agents == ["alpha","beta","gamma"]`; independence 0.0; 3 DMs to `agent-<callsign>` with the topic and `0%` | Real `dream_cycle`, `RecordsStore`, runtime emission methods, `CounselorAgent.initialize`, `AgentRegistry`; Ward Room is a recorder |
| T2 | `test_startup_gives_the_engine_no_emitter_while_the_flag_is_off` | same | Engine `None`; scheduler not `None` | Real `init_dreaming` (`_booted`) |
| T3 | `test_startup_gives_the_engine_the_schedulers_emitter_when_the_flag_is_on` | same | Engine's emitter `is` the scheduler's | same |
| T4 | `test_the_flag_defaults_off_and_the_tracked_config_leaves_it_off` | same | Model default False; `load_config(system.yaml)` False | Real loader |
| T5 | `test_a_dream_retrieval_concern_updates_the_live_agents_profile_and_hands_the_session_the_memory_key` | `tests/test_issue2116_g1_retrieval_concern_slot.py` | Profile under slot, none under memory key; `run_session("sovereign-a")` | Real Step 11, `RetrievalPracticeEngine`, emission methods, Counselor subscription |
| T6 | `test_a_concern_for_a_key_with_no_live_agent_writes_no_profile_and_runs_no_session` | same | No profile; no session | Real Counselor dispatch |
| T7 | `test_with_reminiscence_off_a_dream_retrieval_concern_updates_the_live_agents_profile` | `tests/test_issue2116_g1_slot_resolver.py` | With no reminiscence engine and the resolver wired: profile under the slot, none under the memory key | Real Step 11, `RetrievalPracticeEngine`, emission methods, Counselor subscription |
| T8 | `test_without_the_resolver_a_memory_keyed_concern_keeps_no_profile` | same | No profile (fails closed) | Real Counselor dispatch |
| T9 | `test_startup_wires_the_counselor_resolver_before_initialize_and_outside_the_reminiscence_block` | same | One `set_slot_resolver` call in `finalize.py`, before `initialize()`, under the same guards, outside the `reminiscence_enabled` branch, with the one binding of `reminiscence_resolve_slot` | AST of `startup/finalize.py` |

**Focused check** (`-n 0`):
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_issue2116_g1_dream_events.py tests/test_ad551_notebook_consolidation.py tests/test_bf1007_convergence_report_names.py tests/test_bf932_d1_dream_yields.py tests/test_ad583_wrong_convergence.py tests/test_ad1326_startup_wiring.py tests/test_bf941_cold_start_detector.py tests/test_ad1375_s1b_recall_and_practice.py tests/test_dreaming.py tests/test_episode_clustering.py tests/test_procedure_store.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_issue2116_g1_retrieval_concern_slot.py tests/test_ad541c_retrieval_practice.py tests/test_ad541d_guided_reminiscence.py tests/test_bf989_guided_reminiscence_recall.py tests/test_counselor_activation.py tests/test_bf921_counselor_event_delivery.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_issue2116_g1_slot_resolver.py tests/test_issue2116_g1_retrieval_concern_slot.py tests/test_ad541d_guided_reminiscence.py tests/test_bf989_guided_reminiscence_recall.py tests/test_ad541c_retrieval_practice.py tests/test_counselor_therapeutic.py tests/test_bf106_dreaming_di.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1270e1_config_facade.py tests/test_ad1152_agentic_correlation.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1185_config_profiles.py tests/test_ad1270e2b_cognition_models.py tests/test_config_reference_current.py tests/test_ad1195_event_persistence_contract.py tests/test_ad1270_boot_camp_lifecycle.py tests/test_ad593_pruning_acceleration.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1340_s1_eviction.py tests/test_layer_boundaries.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_profiles.py --check
d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_facade.py --check
d:/ProbOS/.venv/Scripts/python.exe scripts/gen_config_reference.py --check
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```

**Diff Reviewer properties:**
1. With the flag off (model default and `system.yaml`), startup passes `emit_event_fn=None`, so the engine emits none of the three events; the scheduler's `dream_complete` is unchanged.
2. With the flag on, the engine's emitter is the scheduler's callable.
3. No line of Step 7g, Step 11 or the `hasattr` guards changes.
4. `events.py` changes docstrings and comments only.
5. The retrieval handler keys the profile by the resolved slot, skips a key with no live agent when a registry is present, and passes the memory key to the session; no other handler changes.
6. GEN-1 and GEN-2 diffs are limited as stated.
7. The census matches the checker.

## 6. Implementation

### Section 1 (commit 1): `src/probos/cognitive/dreaming.py`

**P-DR-1** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```python
        intent_skill_map: dict[str, str] | None = None,  # AD-428b v1: intent->skill map
        procedure_challenger: ProcedureChallenger | None = None,  # AD-1326: FIX evolution as a challenger
    ) -> None:
```
REPLACE:
```python
        intent_skill_map: dict[str, str] | None = None,  # AD-428b v1: intent->skill map
        procedure_challenger: ProcedureChallenger | None = None,  # AD-1326: FIX evolution as a challenger
        emit_event_fn: Callable[..., Any] | None = None,  # #2116 G1: the bus, for the three dream events
    ) -> None:
```

**P-DR-2** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```python
        # AD-1326: None keeps the legacy FIX handling (dreaming.procedure_challenger_enabled=false).
        self._procedure_challenger = procedure_challenger
        # AD-428b v1: dream consolidation reinforces skills via record_exercise().
```
REPLACE:
```python
        # AD-1326: None keeps the legacy FIX handling (dreaming.procedure_challenger_enabled=false).
        self._procedure_challenger = procedure_challenger
        # #2116 G1: convergence_detected, wrong_convergence_detected (Step 7g) and retrieval_practice_concern (Step 11)
        # go out through this; None, the default, sends none of them. Startup passes the runtime's emitter only when
        # dreaming.dream_events_enabled is on. Tests may still set it after construction.
        self._emit_event_fn: Callable[..., Any] | None = emit_event_fn
        # AD-428b v1: dream consolidation reinforces skills via record_exercise().
```

### Section 2 (commit 1): `src/probos/startup/dreaming.py`

**P-SD-1** (`src/probos/startup/dreaming.py`)

SEARCH:
```python
            failure_distiller=failure_distiller,
            procedure_challenger=procedure_challenger,
        )
```
REPLACE:
```python
            failure_distiller=failure_distiller,
            procedure_challenger=procedure_challenger,
            # #2116 G1: the engine's convergence_detected, wrong_convergence_detected and retrieval_practice_concern
            # reach the bus only when dreaming.dream_events_enabled is on; off (the default) keeps the vessel as before.
            emit_event_fn=emit_event_fn if dream_cfg.dream_events_enabled else None,
        )
```

### Section 3 (commit 1): `src/probos/config_models/cognition.py`

**P-CF-1** (`src/probos/config_models/cognition.py`)

SEARCH:
```python
    # prerequisite for AD-980c dream interpretation). Default OFF -> byte-
    # identical (reflections stay ownerless) until the Captain enables the loop.
    per_agent_dream_attribution_enabled: bool = False
```
REPLACE:
```python
    # prerequisite for AD-980c dream interpretation). Default OFF -> byte-
    # identical (reflections stay ownerless) until the Captain enables the loop.
    per_agent_dream_attribution_enabled: bool = False
    # #2116 G1: hand the full dream's engine the runtime's emitter. Default OFF keeps the vessel as before.
    dream_events_enabled: bool = Field(
        default=False,
        description=(
            "#2116 G1: hand the full dream's engine the runtime's event emitter, so dream Step 7g's "
            "convergence_detected and wrong_convergence_detected and Step 11's retrieval_practice_concern "
            "reach their subscribers. The Counselor answers the second with AD-583 direct messages and the "
            "third with an AD-541d reminiscence session. False, the default, emits none of them."
        ),
    )
```

### Section 4 (commit 1): `config/system.yaml`

**P-SY-1** (`config/system.yaml`)

SEARCH:
```yaml
  reflection_min_importance: 8
  per_agent_dream_attribution_enabled: true   # AD-980b: give a dream a dreamer (prereq for AD-980c)
  aggressive_prune_enabled: true
```
REPLACE:
```yaml
  reflection_min_importance: 8
  per_agent_dream_attribution_enabled: true   # AD-980b: give a dream a dreamer (prereq for AD-980c)
  # #2116 G1: the dream engine's convergence_detected, wrong_convergence_detected and
  # retrieval_practice_concern events. Off keeps the vessel as before; the Captain decides when to turn it on.
  dream_events_enabled: false
  aggressive_prune_enabled: true
```

### Section 5 (commit 1): `src/probos/events.py`

**P-EV-1** (`src/probos/events.py`)

SEARCH:
```python
@dataclass
class ConvergenceDetectedEvent(BaseEvent):
    """AD-554: Emitted when cross-agent convergence is detected."""
    event_type: EventType = field(default=EventType.CONVERGENCE_DETECTED, init=False)
    agents: list[str] = field(default_factory=list)
```
REPLACE:
```python
@dataclass
class ConvergenceDetectedEvent(BaseEvent):
    """AD-554: Emitted when cross-agent convergence is detected.

    #1523 F-457: ``agents`` holds callsigns. Both producers take each member's notebook directory name,
    ``notebooks/<callsign>/``: dream Step 7g (AD-551, ``cognitive/dreaming.py``) and the real-time check (AD-554,
    ``RecordsStore.check_cross_agent_convergence``). One writer names its directory by agent id instead (the avatar
    telemetry notes, ``avatars/records_writer.py``), so a consumer that needs an agent id resolves each value as a
    callsign or an id, as ``CounselorAgent._resolve_agent_id_from_callsign`` does.
    """
    event_type: EventType = field(default=EventType.CONVERGENCE_DETECTED, init=False)
    agents: list[str] = field(default_factory=list)  # callsigns (#1523 F-457; see the docstring)
```

**P-EV-2** (`src/probos/events.py`)

SEARCH:
```python
    """AD-583: Convergence with insufficient independent evidence."""
    event_type: EventType = field(default=EventType.WRONG_CONVERGENCE_DETECTED, init=False)
    agents: list[str] = field(default_factory=list)
```
REPLACE:
```python
    """AD-583: Convergence with insufficient independent evidence.

    #1523 F-457: ``agents`` holds callsigns, as ``ConvergenceDetectedEvent.agents`` does, from the same two producers.
    """
    event_type: EventType = field(default=EventType.WRONG_CONVERGENCE_DETECTED, init=False)
    agents: list[str] = field(default_factory=list)  # callsigns (#1523 F-457)
```

### Section 6 (commit 1): `docs/development/config-profiles.yaml`

**P-CP-1** (`docs/development/config-profiles.yaml`)

SEARCH:
```yaml
  measured_at_commit: BF-1019 (issue 1930) adds qualification.drift_check_auto_run, default-False and not armed by config/system.yaml, to the counts of BF-1008 C3 (issue 1905) on feat/bf-1008-c3-pinned-installs-20261204 at c2e73ac7
    (on main e54b2a6c), every count re-measured with this instrument (C3 makes
    perception.identity_resolver_enabled default-False, and config/system.yaml arms it; the base
    measured 450, 229, 221, 85 and 144)
```
REPLACE:
```yaml
  measured_at_commit: Issue 2116 item G1 adds dreaming.dream_events_enabled, default-False and not armed by
    config/system.yaml, to the counts of BF-1019 (issue 1930); every other count is unchanged (the base measured 451,
    231, 220, 86 and 145)
```

**P-CP-2** (`docs/development/config-profiles.yaml`)

SEARCH:
```yaml
  boolean_fields_reachable: 451
  default_false: 231
```
REPLACE:
```yaml
  boolean_fields_reachable: 452
  default_false: 232
```

**P-CP-3** (`docs/development/config-profiles.yaml`)

SEARCH:
```yaml
  default_false_never_armed: 145
```
REPLACE:
```yaml
  default_false_never_armed: 146
```

**P-CP-4** (`docs/development/config-profiles.yaml`)

SEARCH:
```yaml
    Captain decides, after a live cold start shows graduation and timeout events (AD-1270 slice 4b).
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```
REPLACE:
```yaml
    Captain decides, after a live cold start shows graduation and timeout events (AD-1270 slice 4b).
  external_dependency: null
  requires: []
  conflicts_with: []
- path: dreaming.dream_events_enabled
  kind: product-feature
  profiles: []
  evidence_to_promote: tests/test_issue2116_g1_dream_events.py::test_a_dream_wrong_convergence_reaches_the_counselor_and_dms_each_converging_agent_by_callsign
    -- armed, a real dream engine's wrong_convergence_detected reaches the real Counselor through the unmodified
    runtime emission methods and each converging agent gets one AD-583 DM;
    tests/test_issue2116_g1_dream_events.py::test_startup_gives_the_engine_no_emitter_while_the_flag_is_off
    -- OFF, startup hands the engine no emitter and the vessel behaves as before. Arming it turns on the Counselor's
    AD-583 DMs and AD-541d sessions for dream findings, so no profile arms it until the Captain enables it (issue 2116 G1).
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

### Section 7 (commit 1): generated artifacts

**GEN-1:** run `d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_facade.py --update-baseline`. Expected diff in `docs/development/config-facade-baseline.yaml`:
- under `DreamingConfig.fields`, one added line `    - {default: 'False', name: dream_events_enabled}` directly after the `per_agent_dream_attribution_enabled` line (base `:1647`);
- `DreamingConfig`'s `schema_sha256` (base `:1608`);
- the `schema_sha256` of any model whose digest covers it (expected: `SystemConfig`).

Any other changed line is a stop; report it. Then run `--check`.

**GEN-2:** run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_config_reference.py`. Expected diff in `docs/development/config-reference.md`: one added row for `dream_events_enabled` after the `per_agent_dream_attribution_enabled` row (base `:303`), carrying the Field description. Then run `--check`.

### Section 8 (commit 1): `tests/test_issue2116_g1_dream_events.py`

**P-T-1**: CREATE: `tests/test_issue2116_g1_dream_events.py`
```python
"""#2116 G1 and #1523 F-457: a full dream's engine gets the runtime's emitter only when dreaming.dream_events_enabled
is on, and then its wrong_convergence_detected reaches the Counselor's AD-583 handler.

Before G1, startup/dreaming.py gave the emitter to the DreamScheduler alone, so the engine's convergence_detected,
wrong_convergence_detected and retrieval_practice_concern never left it. The flag defaults off and config/system.yaml
leaves it off, so the vessel behaves as before until the Captain turns it on.

The seam test runs a real DreamingEngine (the AD-551 test engine) over a real RecordsStore, the unmodified runtime
emission methods on a minimal host (the BF-708 shape, local dispatch, no NATS) and a real CounselorAgent subscribed
through its own initialize(); only the Ward Room is a recorder. The three notes are written within one second and carry
no anchors, so no pair is independent and the independence score is 0.0: the AD-583 extreme case, one DM per member.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.llm_client import BaseLLMClient
from probos.config import DreamingConfig, SystemConfig, load_config
from probos.knowledge.records_store import RecordsStore
from probos.runtime import ProbOSRuntime
from probos.substrate.registry import AgentRegistry
from tests.test_ad1326_startup_wiring import _booted
from tests.test_ad551_notebook_consolidation import _make_engine

_REPO_ROOT = Path(__file__).resolve().parent.parent
_AGENTS = (("alpha", "medical"), ("beta", "medical"), ("gamma", "science"))
# The three notes share every word but each agent's own callsign, well over Step 7g's convergence threshold.
_NOTE = "coolant pressure drifts above nominal during sustained warp burns today"


class _EmitHost:
    """BF-708 shape: the unmodified runtime emission methods on a minimal object (no NATS, no durable router)."""

    add_event_listener = ProbOSRuntime.add_event_listener
    _emit_event = ProbOSRuntime._emit_event
    _emit_event_local = ProbOSRuntime._emit_event_local
    _check_night_order_escalation = ProbOSRuntime._check_night_order_escalation

    def __init__(self) -> None:
        self._event_listeners: list[Any] = []
        self._live_event_listeners: list[Any] = []
        self._event_listener_tasks: set[asyncio.Task[Any]] = set()
        self._nats_publish_tasks: set[asyncio.Task[Any]] = set()
        self._nats_events_wired = False
        self.nats_bus = None


async def _drain(host: _EmitHost) -> None:
    """Await every coroutine-listener task the host started (never a sleep)."""
    while host._event_listener_tasks:
        pending = tuple(host._event_listener_tasks)
        try:
            await asyncio.gather(*pending)
        finally:
            host._event_listener_tasks.difference_update(task for task in pending if task.done())


class _WardRoom:
    """Records each DM thread the Counselor opens; a DM channel is named after its recipient's id."""

    def __init__(self) -> None:
        self.threads: list[dict[str, Any]] = []

    async def get_or_create_dm_channel(self, **kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(id=f"dm-{kwargs['agent_b_id']}")

    async def create_thread(self, **kwargs: Any) -> None:
        self.threads.append(kwargs)


async def _registry() -> AgentRegistry:
    """The three crew, each registered under the id agent-<callsign>."""
    registry = AgentRegistry()
    for callsign, department in _AGENTS:
        agent = MagicMock()
        agent.id = f"agent-{callsign}"
        agent.agent_type = f"{department}_officer"
        agent.pool = department
        agent.callsign = callsign
        await registry.register(agent)
    return registry


async def _seed(root: Path) -> RecordsStore:
    """One note per agent at notebooks/<callsign>/coolant.md, with the agent's department."""
    store = RecordsStore(SimpleNamespace(repo_path=str(root), auto_commit=False))
    for callsign, department in _AGENTS:
        await store.write_entry(
            author=callsign, path=f"notebooks/{callsign}/coolant.md", content=f"{_NOTE} {callsign}",
            message="#2116 G1 seed", department=department,
        )
    return store


async def test_a_dream_wrong_convergence_reaches_the_counselor_and_dms_each_converging_agent_by_callsign(
    tmp_path: Path,
) -> None:
    host = _EmitHost()
    seen: list[tuple[str, dict[str, Any]]] = []
    host.add_event_listener(
        lambda event: seen.append((event["type"], event["data"])),
        event_types=["convergence_detected", "wrong_convergence_detected"],
    )
    ward_room = _WardRoom()
    counselor = CounselorAgent(llm_client=AsyncMock(spec=BaseLLMClient))
    await counselor.initialize(
        registry=await _registry(), add_event_listener_fn=host.add_event_listener, ward_room=ward_room,
    )
    engine = _make_engine(records_store=await _seed(tmp_path), emit_event_fn=host._emit_event)

    report = await engine.dream_cycle()
    await _drain(host)

    assert report.convergence_reports_generated == 1  # premise: one component, three agents, two departments
    assert [event_type for event_type, _ in seen] == ["convergence_detected", "wrong_convergence_detected"]
    wrong = seen[1][1]
    assert wrong["agents"] == ["alpha", "beta", "gamma"]  # #1523 F-457: callsigns, the notebook directory names
    assert wrong["independence_score"] == 0.0 and wrong["source"] == "dream_consolidation"
    assert [thread["channel_id"] for thread in ward_room.threads] == [
        "dm-agent-alpha", "dm-agent-beta", "dm-agent-gamma",
    ]
    assert [thread["title"] for thread in ward_room.threads] == [
        "[Counselor check-in with @alpha]", "[Counselor check-in with @beta]", "[Counselor check-in with @gamma]",
    ]
    for thread in ward_room.threads:
        assert f"'{wrong['topic']}'" in thread["body"] and "(independence score: 0%)" in thread["body"]


async def test_startup_gives_the_engine_no_emitter_while_the_flag_is_off(tmp_path: Path) -> None:
    async with _booted(tmp_path, SystemConfig()) as result:
        assert result.dream_scheduler._emit_event_fn is not None  # premise: the scheduler's dream_complete is wired
        assert result.dreaming_engine._emit_event_fn is None


async def test_startup_gives_the_engine_the_schedulers_emitter_when_the_flag_is_on(tmp_path: Path) -> None:
    config = SystemConfig(dreaming=DreamingConfig(dream_events_enabled=True))
    async with _booted(tmp_path, config) as result:
        assert result.dreaming_engine._emit_event_fn is not None
        assert result.dreaming_engine._emit_event_fn is result.dream_scheduler._emit_event_fn


def test_the_flag_defaults_off_and_the_tracked_config_leaves_it_off() -> None:
    assert DreamingConfig().dream_events_enabled is False
    assert load_config(_REPO_ROOT / "config" / "system.yaml").dreaming.dream_events_enabled is False
```

### Section 9 (commit 2): `src/probos/cognitive/counselor.py`

**P-CO-1** (`src/probos/cognitive/counselor.py`)

SEARCH:
```python
        """
        agent_id = data.get("agent_id", "")
        episodes_at_risk = data.get("episodes_at_risk", 0)
        avg_accuracy = data.get("avg_recall_accuracy", 0.0)
        if not agent_id:
            return
```
REPLACE:
```python
        """
        agent_id = data.get("agent_id", "")
        episodes_at_risk = data.get("episodes_at_risk", 0)
        avg_accuracy = data.get("avg_recall_accuracy", 0.0)
        if not agent_id:
            return
        # #2116 G1: dream Step 11 keys a concern by the episode's agent id, the memory key (the sovereign id, BF-989);
        # profiles, the wellness sweep and the reminiscence cooldown key by the live agent's slot id (BF-907). Resolve it
        # as _initiate_reminiscence_session does, and keep no profile for a key with no live agent.
        memory_key = agent_id
        resolve_slot = self._reminiscence_resolve_slot
        agent_id = (resolve_slot(memory_key) if resolve_slot is not None else None) or memory_key
        if self._registry is not None and self._registry.get(agent_id) is None:
            logger.info("#2116 G1: no retrieval concern profile for %s: no live agent", memory_key[:8])
            return
```

**P-CO-2** (`src/probos/cognitive/counselor.py`)

SEARCH:
```python
        if episodes_at_risk >= self._reminiscence_concern_threshold:
            await self._initiate_reminiscence_session(
                agent_id, trigger="retrieval_concern",
            )
```
REPLACE:
```python
        if episodes_at_risk >= self._reminiscence_concern_threshold:
            await self._initiate_reminiscence_session(
                memory_key, trigger="retrieval_concern",  # #2116 G1: the session reads episodes by the memory key
            )
```

### Section 10 (commit 2): `tests/test_ad541c_retrieval_practice.py`

**P-T41C-1** (`tests/test_ad541c_retrieval_practice.py`)

SEARCH:
```python
        counselor._profile_store = None  # AD-541d: handler now checks this
        counselor._reminiscence_engine = None  # AD-541d: handler conditionally triggers
        counselor._reminiscence_concern_threshold = 3
```
REPLACE:
```python
        counselor._profile_store = None  # AD-541d: handler now checks this
        counselor._reminiscence_engine = None  # AD-541d: handler conditionally triggers
        counselor._reminiscence_concern_threshold = 3
        counselor._registry = None  # #2116 G1: the handler checks for a live agent (None: no registry, no check)
        counselor._reminiscence_resolve_slot = None  # #2116 G1: the handler resolves the slot (None: the key is it)
```

### Section 11 (commit 2): `tests/test_issue2116_g1_retrieval_concern_slot.py`

**P-T-2**: CREATE: `tests/test_issue2116_g1_retrieval_concern_slot.py`
```python
"""#2116 G1: a dream's retrieval_practice_concern updates the profile of the live agent it names.

Step 11 keys a concern by the episode's agent id, the memory key (the sovereign id, BF-989); the Counselor's profiles,
its wellness sweep and the reminiscence cooldown key by the live agent's slot id (BF-907). Before this change the
handler wrote the profile under the memory key, where the sweep never reads it. It now resolves the slot as the
reminiscence trigger does, writes nothing for a key with no live agent, and still hands the session the memory key.

The seam test runs a real DreamingEngine's Step 11 with a real RetrievalPracticeEngine, the unmodified runtime emission
methods on a minimal host and a real CounselorAgent subscribed through initialize(); the recall LLM and the
reminiscence engine are doubles.
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.guided_reminiscence import ReminiscenceResult
from probos.cognitive.llm_client import BaseLLMClient
from probos.cognitive.retrieval_practice import RetrievalPracticeEngine
from probos.config import DreamingConfig
from probos.substrate.registry import AgentRegistry
from probos.types import Episode
from tests.test_issue2116_g1_dream_events import _drain, _EmitHost

_MEMORY_KEY = "sovereign-a"
_SLOT = "slot-a"


async def _counselor(host: _EmitHost, reminiscence: Any) -> CounselorAgent:
    """A real Counselor subscribed through initialize(); one live agent, slot-a, whose memory key is sovereign-a."""
    registry = AgentRegistry()
    agent = MagicMock()
    agent.id = _SLOT
    agent.agent_type = "science_officer"
    agent.pool = "science"
    agent.callsign = "alpha"
    await registry.register(agent)
    counselor = CounselorAgent(llm_client=AsyncMock(spec=BaseLLMClient))
    await counselor.initialize(registry=registry, add_event_listener_fn=host.add_event_listener)
    counselor.set_reminiscence_engine(reminiscence, resolve_slot={_MEMORY_KEY: _SLOT}.get)
    counselor.configure_reminiscence(concern_threshold=1)
    return counselor


def _episode() -> Episode:
    return Episode(
        id="ep-1",
        timestamp=time.time(),
        user_input="What is the ship status?",
        agent_ids=[_MEMORY_KEY],
        source="direct",
        reflection="Warp drive recalibrated successfully",
        outcomes=[{"intent": "recalibrate_warp", "status": "completed"}],
    )


async def test_a_dream_retrieval_concern_updates_the_live_agents_profile_and_hands_the_session_the_memory_key() -> None:
    host = _EmitHost()
    reminiscence = MagicMock()
    reminiscence.run_session = AsyncMock(return_value=ReminiscenceResult(agent_id=_MEMORY_KEY, episodes_tested=0))
    counselor = await _counselor(host, reminiscence)
    llm = MagicMock()
    llm.complete = AsyncMock(return_value=SimpleNamespace(content="completely unrelated banana smoothie"))
    engine = DreamingEngine(
        router=MagicMock(),
        trust_network=MagicMock(),
        episodic_memory=MagicMock(),
        config=DreamingConfig(active_retrieval_enabled=True),
        retrieval_practice_engine=RetrievalPracticeEngine(counselor_failure_streak=1),
        retrieval_llm_client=llm,
        emit_event_fn=host._emit_event,
    )

    result = await engine._step_11_retrieval_practice([_episode()])
    await _drain(host)

    assert result["concerns"] == 1  # premise: one failed recall, a streak of one
    profile = counselor.get_profile(_SLOT)
    assert profile is not None and profile.retrieval_concerns == 1
    assert counselor.get_profile(_MEMORY_KEY) is None
    reminiscence.run_session.assert_awaited_once_with(_MEMORY_KEY)


async def test_a_concern_for_a_key_with_no_live_agent_writes_no_profile_and_runs_no_session() -> None:
    host = _EmitHost()
    reminiscence = MagicMock()
    reminiscence.run_session = AsyncMock()
    counselor = await _counselor(host, reminiscence)

    await counselor._on_event_async({
        "type": "retrieval_practice_concern",
        "data": {"agent_id": "sovereign-gone", "episodes_at_risk": 3, "avg_recall_accuracy": 0.1},
    })

    assert counselor.get_profile("sovereign-gone") is None
    assert counselor.all_profiles() == []
    reminiscence.run_session.assert_not_awaited()
```

### Section 12 (commit 1): `tests/test_ad1270e2b_cognition_models.py`

Added after the first build, which could run what the read-only consult could not: this file pins the whole default dump of `DreamingConfig` in `EXPECTED_DUMPS`, so the new field has to be in it. Without this block `test_system_config_dump_is_unchanged_for_the_moved_field[dreaming]` and `test_constructing_with_no_arguments_matches_the_pre_move_dump[DreamingConfig]` fail (2 failed, 330 passed in the third focused command, measured at the first build).

**P-T1270-1** (`tests/test_ad1270e2b_cognition_models.py`)

SEARCH:
```python
                              'per_agent_dream_attribution_enabled': False,
                              'aggressive_prune_enabled': True,
```
REPLACE:
```python
                              'per_agent_dream_attribution_enabled': False,
                              'dream_events_enabled': False,
                              'aggressive_prune_enabled': True,
```

### Section 13 (repair, review round 1): `tests/test_ad1270e1_config_facade.py`

Added after review round 1 of the first build (the read-only consult could not run it): this file asserts the exact number of field definitions of the committed facade baseline, which GEN-1 raises from 1912 to 1913. `test_committed_baseline_records_the_measured_surface` fails with `assert 1913 == 1912` (the other 132 tests of the file pass), while `scripts/check_config_facade.py --check` passes, so the generator's check does not cover this pin.

**P-T1270E1-1** (`tests/test_ad1270e1_config_facade.py`)

SEARCH:
```python
    # BF-1040 (#2064) adds EarnedAgencyConfig.initiative_calibration (1911 -> 1912).
    assert counts["field_definitions"] == 1912  # BF-1040 (#2064): 1911 -> 1912; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # BF-1040 (#2064) adds EarnedAgencyConfig.initiative_calibration (1911 -> 1912).
    # #2116 G1 (BF-1051) adds DreamingConfig.dream_events_enabled (1912 -> 1913).
    assert counts["field_definitions"] == 1913  # #2116 G1 (BF-1051): 1912 -> 1913; AD-1206 intentionally adds github_repository.
```

### Section 14 (repair, review round 1): `tests/test_ad1152_agentic_correlation.py`

Found by the Architect's round-1 consult (read, not run) and reproduced on the first build: `test_default_off_matches_pinned_base` hashes the whole default `SystemConfig` dump (`default_config_sha256`), and its rule says an added field gets a pop line with its default asserted while the golden stays; without the line 3 tests fail (3 failed, 38 passed).

**P-T1152-1** (`tests/test_ad1152_agentic_correlation.py`)

SEARCH:
```python
    assert config["qualification"].pop("drift_check_settle_seconds") == 900.0
    assert config["qualification"].pop("drift_check_auto_run") is False
    # Deleted fields and changed defaults (BF-983, #1676). Each one moved the digest, which was refreshed by measurement
```
REPLACE:
```python
    assert config["qualification"].pop("drift_check_settle_seconds") == 900.0
    assert config["qualification"].pop("drift_check_auto_run") is False
    # #2116 G1 (BF-1051) adds the dream engine's event flag after this capture. Off, startup hands the dream engine no
    # emitter; this observation builds no dream engine.
    assert config["dreaming"].pop("dream_events_enabled") is False
    # Deleted fields and changed defaults (BF-983, #1676). Each one moved the digest, which was refreshed by measurement
```

### Section 15 (repair, review round 1): `src/probos/cognitive/counselor.py`, the resolver's own setter

Round 1 (R2): the handler's slot lookup depends on `_reminiscence_resolve_slot`, which only `set_reminiscence_engine` set and startup calls only when `dreaming.reminiscence_enabled` is true, so with the flag on and reminiscence off every concern was dropped as "no live agent". The resolver gets its own setter (option A of the consult).

**P-CO-3** (`src/probos/cognitive/counselor.py`)

SEARCH:
```python
        # BF-989 round 1: a memory key (the sovereign UUID episodes carry) -> the slot id the registry, profiles and
        # DMs key by; None for a key that is already a slot or is unknown (BF-907). Set with the engine.
        self._reminiscence_resolve_slot: Callable[[str], str | None] | None = None
```
REPLACE:
```python
        # BF-989 round 1: a memory key (the sovereign UUID episodes carry) -> the slot id the registry, profiles and
        # DMs key by; None for a key that is already a slot or is unknown (BF-907). Set by set_slot_resolver()
        # (startup, whether or not reminiscence is on; #2116 G1) and by set_reminiscence_engine().
        self._reminiscence_resolve_slot: Callable[[str], str | None] | None = None
```

**P-CO-4** (`src/probos/cognitive/counselor.py`)

SEARCH:
```python
        self._reminiscence_engine = engine
        self._reminiscence_resolve_slot = resolve_slot

    def configure_reminiscence(
```
REPLACE:
```python
        self._reminiscence_engine = engine
        self._reminiscence_resolve_slot = resolve_slot

    def set_slot_resolver(self, resolve_slot: Callable[[str], str | None] | None) -> None:
        """Wire the memory-key -> slot-id resolver on its own (#2116 G1).

        The retrieval-concern handler resolves a dream's memory key to the live agent's slot whether or not guided
        reminiscence is enabled; startup binds ``AgentIdentityRegistry.resolve_slot_id`` (BF-907) here before
        ``initialize()``. ``set_reminiscence_engine(..., resolve_slot=...)`` sets the same resolver.
        """
        self._reminiscence_resolve_slot = resolve_slot

    def configure_reminiscence(
```

### Section 16 (repair, review round 1): `src/probos/startup/finalize.py`

The identity registry's resolver is bound before `initialize()` and outside the reminiscence block, and passed to `set_slot_resolver`; the reminiscence block reuses the same variable.

**P-FIN-1** (`src/probos/startup/finalize.py`)

SEARCH:
```python
        agents = runtime.registry.get_by_pool("counselor")
        if agents:
            counselor_agent = agents[0]
            await counselor_agent.initialize(
```
REPLACE:
```python
        agents = runtime.registry.get_by_pool("counselor")
        if agents:
            counselor_agent = agents[0]
            # BF-989 round 1: episodes carry the sovereign UUID; the registry, callsigns, profiles and DMs key by
            # slot id (BF-907). The identity registry is set at Phase 2 entry, before finalize. #2116 G1: the
            # Counselor's retrieval-concern handler needs the resolver whether or not reminiscence is enabled, so it
            # is wired here, before initialize() subscribes the Counselor; the reminiscence block below reuses it.
            reminiscence_identities = getattr(runtime, "identity_registry", None)
            reminiscence_resolve_slot = (
                reminiscence_identities.resolve_slot_id if reminiscence_identities is not None else None
            )
            counselor_agent.set_slot_resolver(reminiscence_resolve_slot)
            await counselor_agent.initialize(
```

**P-FIN-2** (`src/probos/startup/finalize.py`)

SEARCH:
```python
                    from probos.cognitive.qualification_tests import agent_recall_fn  # BF-989

                    # BF-989 round 1: episodes carry the sovereign UUID; the registry, callsigns, profiles and DMs key by
                    # slot id (BF-907). The identity registry is set at Phase 2 entry, before finalize.
                    reminiscence_identities = getattr(runtime, "identity_registry", None)
                    reminiscence_resolve_slot = (
                        reminiscence_identities.resolve_slot_id if reminiscence_identities is not None else None
                    )
                    reminiscence_engine = GuidedReminiscenceEngine(
```
REPLACE:
```python
                    from probos.cognitive.qualification_tests import agent_recall_fn  # BF-989

                    # BF-989 round 1: reminiscence_resolve_slot is bound above, with the Counselor's (#2116 G1).
                    reminiscence_engine = GuidedReminiscenceEngine(
```

### Section 17 (repair, review round 1): `tests/test_issue2116_g1_slot_resolver.py`

T7: with reminiscence off and the resolver wired, a dream's concern updates the live agent's profile. T8: without a resolver a memory-keyed concern keeps no profile. T9: an AST check that startup binds the resolver once, passes it to `set_slot_resolver` before `initialize()` and outside the reminiscence block.

**P-T-SR-1**: CREATE: `tests/test_issue2116_g1_slot_resolver.py`
```python
"""#2116 G1 round 1 (R2): the Counselor's memory-key -> slot resolver is wired whether or not reminiscence is on.

The retrieval-concern handler resolves a dream's memory key (the sovereign id, BF-989) to the live agent's slot id
(BF-907) through the resolver. Before this repair only the AD-541d reminiscence wiring set it, so with
dreaming.reminiscence_enabled false every concern was dropped as "no live agent". CounselorAgent.set_slot_resolver
wires it on its own, and startup calls it before initialize() and outside the reminiscence block.
"""

from __future__ import annotations

import ast
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.llm_client import BaseLLMClient
from probos.cognitive.retrieval_practice import RetrievalPracticeEngine
from probos.config import DreamingConfig
from probos.substrate.registry import AgentRegistry
from probos.types import Episode
from tests.test_issue2116_g1_dream_events import _drain, _EmitHost

_MEMORY_KEY = "sovereign-a"
_SLOT = "slot-a"
_FINALIZE = Path(__file__).resolve().parents[1] / "src" / "probos" / "startup" / "finalize.py"


async def _counselor_without_reminiscence(host: _EmitHost, *, wire_resolver: bool) -> CounselorAgent:
    """A real Counselor wired as startup wires it with reminiscence off: no engine, the resolver before initialize()."""
    registry = AgentRegistry()
    agent = MagicMock()
    agent.id = _SLOT
    agent.agent_type = "science_officer"
    agent.pool = "science"
    agent.callsign = "alpha"
    await registry.register(agent)
    counselor = CounselorAgent(llm_client=AsyncMock(spec=BaseLLMClient))
    if wire_resolver:
        counselor.set_slot_resolver({_MEMORY_KEY: _SLOT}.get)
    await counselor.initialize(registry=registry, add_event_listener_fn=host.add_event_listener)
    return counselor


async def test_with_reminiscence_off_a_dream_retrieval_concern_updates_the_live_agents_profile() -> None:
    host = _EmitHost()
    counselor = await _counselor_without_reminiscence(host, wire_resolver=True)
    llm = MagicMock()
    llm.complete = AsyncMock(return_value=SimpleNamespace(content="completely unrelated banana smoothie"))
    engine = DreamingEngine(
        router=MagicMock(),
        trust_network=MagicMock(),
        episodic_memory=MagicMock(),
        config=DreamingConfig(active_retrieval_enabled=True),
        retrieval_practice_engine=RetrievalPracticeEngine(counselor_failure_streak=1),
        retrieval_llm_client=llm,
        emit_event_fn=host._emit_event,
    )
    episode = Episode(
        id="ep-1",
        timestamp=time.time(),
        user_input="What is the ship status?",
        agent_ids=[_MEMORY_KEY],
        source="direct",
        reflection="Warp drive recalibrated successfully",
        outcomes=[{"intent": "recalibrate_warp", "status": "completed"}],
    )

    result = await engine._step_11_retrieval_practice([episode])
    await _drain(host)

    assert result["concerns"] == 1  # premise: one failed recall, a streak of one
    profile = counselor.get_profile(_SLOT)
    assert profile is not None and profile.retrieval_concerns == 1
    assert counselor.get_profile(_MEMORY_KEY) is None


async def test_without_the_resolver_a_memory_keyed_concern_keeps_no_profile() -> None:
    """Fail closed: an unresolvable key is not a live agent; the profile is not parked under the memory key."""
    host = _EmitHost()
    counselor = await _counselor_without_reminiscence(host, wire_resolver=False)

    await counselor._on_event_async({
        "type": "retrieval_practice_concern",
        "data": {"agent_id": _MEMORY_KEY, "episodes_at_risk": 1, "avg_recall_accuracy": 0.1},
    })

    assert counselor.all_profiles() == []


def _ancestors(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> Iterator[ast.AST]:
    while node in parents:
        node = parents[node]
        yield node


def test_startup_wires_the_counselor_resolver_before_initialize_and_outside_the_reminiscence_block() -> None:
    tree = ast.parse(_FINALIZE.read_text(encoding="utf-8"))
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

    def guards(node: ast.AST) -> list[str]:
        return [ast.unparse(a.test) for a in _ancestors(node, parents) if isinstance(a, ast.If)]

    calls = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and isinstance(n.func.value, ast.Name) and n.func.value.id == "counselor_agent"
    ]
    resolver_calls = [c for c in calls if c.func.attr == "set_slot_resolver"]
    initialize_calls = [c for c in calls if c.func.attr == "initialize"]
    assert len(resolver_calls) == 1 and len(initialize_calls) == 1
    (resolver_call,), (initialize_call,) = resolver_calls, initialize_calls

    assert [ast.unparse(a) for a in resolver_call.args] == ["reminiscence_resolve_slot"] and not resolver_call.keywords
    assert resolver_call.lineno < initialize_call.lineno  # wired before the Counselor subscribes
    assert not any("reminiscence_enabled" in g for g in guards(resolver_call))
    assert guards(resolver_call) == guards(initialize_call)

    binds = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "reminiscence_resolve_slot" for t in n.targets)
    ]
    assert len(binds) == 1  # one resolver, shared by the Counselor and the reminiscence recall (BF-989 R1)
    (bind,) = binds
    assert "resolve_slot_id" in ast.unparse(bind.value)
    assert bind.lineno < resolver_call.lineno and guards(bind) == guards(resolver_call)
```

### Section 18 (repair, review round 1): prose that said every converging agent gets a direct message

`_on_wrong_convergence_detected` sends the AD-583 direct message only when the independence score is below 0.1 (the engine emits below 0.3), within the one-per-agent-per-hour limit. Two texts of this prompt's blocks said otherwise; the second block is written against the file as `P-CP-1` to `P-CP-4` leave it, the first against the file as `P-CF-1` leaves it. GEN-1 and GEN-2 are rerun after them (they change only the schema digests of `DreamingConfig` and `SystemConfig` and the text of the `config-reference.md` row).

**P-CF-2** (`src/probos/config_models/cognition.py`)

SEARCH:
```python
            "reach their subscribers. The Counselor answers the second with AD-583 direct messages and the "
            "third with an AD-541d reminiscence session. False, the default, emits none of them."
```
REPLACE:
```python
            "reach their subscribers. The Counselor logs the second and, when its independence score is below "
            "0.1, sends each converging agent an AD-583 direct message (at most one an hour per agent); the "
            "third updates the agent's profile and may start an AD-541d reminiscence session. False, the "
            "default, emits none of them."
```

**P-CP-5** (`docs/development/config-profiles.yaml`)

SEARCH:
```yaml
    -- armed, a real dream engine's wrong_convergence_detected reaches the real Counselor through the unmodified
    runtime emission methods and each converging agent gets one AD-583 DM;
```
REPLACE:
```yaml
    -- armed, a real dream engine's wrong_convergence_detected (independence 0.0, below the Counselor's 0.1 DM floor)
    reaches the real Counselor through the unmodified runtime emission methods and each converging agent gets one
    AD-583 DM;
```

## 7. Mutation table (to execute; not run, because this consult was read-only)

| # | Mutant | Killed by |
|---|---|---|
| M1 | P-SD-1 passes `emit_event_fn` unconditionally | T2 |
| M2 | P-SD-1 always passes `None` | T3 |
| M3 | P-DR-2 stores `None` | T1, T3 |
| M4 | `dream_events_enabled` default `True` | T4 |
| M5 | `system.yaml` sets `true` | T4 |
| M6 | P-CO-1 keeps the profile under `memory_key` (drop the resolve) | T5 |
| M7 | P-CO-2 passes `agent_id` (the slot) | T5 |
| M8 | P-CO-1 without the live-agent check | T6 |
| M9 | P-CO-4: the body of `set_slot_resolver` is `pass` | T7 |
| M10 | P-CO-1 skips the live-agent check when there is no resolver (the rejected option B) | T8 |
| M11 | P-FIN-1: the `set_slot_resolver` call moved inside `if config.dreaming.reminiscence_enabled:` | T9 |
| M12 | P-FIN-1: the `set_slot_resolver` call deleted | T9 |
| M13 | P-FIN-1: the call passes `None` | T9 |
| M14 | P-FIN-1: the call made after `initialize()` | T9 |
| M15 | P-FIN-2: the binding of `reminiscence_resolve_slot` left only inside the reminiscence block | T9 |
| M16 | P-FIN-1: the binding changed to `= None` | T9 |

Survivors by design (the consult's reading): if `runtime.identity_registry` were unset at that point in boot, T9 cannot see it (it checks structure only, the limit BF-989 accepted); a later `set_reminiscence_engine(engine)` without `resolve_slot` would clear the resolver (no such call exists); T7 takes the setter's call order from its own fixture, and T9 covers finalize.

P-EV-1 and P-EV-2 are docstrings and comments only, so they have no mutant. Their claim is pinned by T1 (dream producer) and by `test_ad554_realtime_convergence.py:126-127` and `test_bf959_records_readers_containment.py:206` (real-time producer).

## 8. What This Does NOT Change

Step 7g and Step 11 bodies; the `hasattr` guards; the scheduler's `dream_complete`; the real-time AD-554/AD-583 path; event persistence (all three stay grandfathered); Counselor subscriptions; any handler other than the retrieval one; the repeated events (G1-a), the post-dream trigger (G1-b), the payload changed after the emit (G1-c) and the independence threshold (G1-d), which are recorded on #2116.

## 9. Acceptance Criteria

- T1-T9 pass; the focused check is green; M1-M16 are killed.
- GEN-1 and GEN-2 diffs are exactly as section 7 states.
- `check_config_profiles`, `check_config_facade`, `gen_config_reference` and `check_architecture_principles` pass with `--check`.
- With the flag off, `init_dreaming` gives the engine no emitter.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-12, base `1b72c856`)

```
src/probos/cognitive/dreaming.py
  113-145: DreamingEngine.__init__ params; 144: procedure_challenger param; 158-159: AD-1326 comment and store
  14-15: Callable, Any imported
  957-963: entries grouped by notebooks/<callsign>; 1119: "agent": agent_cs; 1176: cluster_agents
  1234-1240, 1250-1254: conv_data, convergence_detected emit; 1281-1282: keys added after the emit
  1283-1300: wrong_convergence emit; 1297: "AD-583: Wrong convergence in dream" WARNING
  1277-1280: convergence_independence_threshold read in try/except
  1616-1622: Step 11 INFO line; 2849-2899: per-agent concern emit
  3223-3230: dream_complete payload; 3262: DreamScheduler._emit_event_fn
src/probos/startup/dreaming.py
  171-177: build_procedure_challenger(emit_event_fn=); 178-205: DreamingEngine(...); 213: scheduler emitter
src/probos/runtime.py
  274-287: _event_type_filter; 1750-1769: add_event_listener; 1969-2014: _emit_event; 2016-2037: local dispatch
  2176-2198: night-order check; 3314: emit_event_fn=self._emit_event
src/probos/cognitive/counselor.py
  666-695: initialize; 710-741: subscription (726, 729); 977-1029: wellness sweep reads profiles by registry id
  1064-1115: dispatch; 1149-1162: post-dream trigger; 1587-1605: resolver
  1845-1873: AD-583 handler; 2053-2082: retrieval handler
  2312, 2316-2382: DM cap and send; 2476-2497: set/configure reminiscence; 2503-2532: slot resolve and cooldown
src/probos/events.py: 207, 211, 226; 971-992
src/probos/proactive.py: 3525-3530, 3548-3597
src/probos/knowledge/records_store.py: 827-833, 1297-1310, 1349-1350, 1423-1444
src/probos/event_persistence.py: 119 (GRANDFATHERED), 209, 377, 465; 477-479 (is_routed)
src/probos/api.py: 173-184 (live listener, no type filter)
src/probos/cognitive/social_verification.py: 149-151, 154-167, 206-251
src/probos/cognitive/cycle_cause.py: 3, 74-75
src/probos/dream_adapter.py: 262
src/probos/config_models/cognition.py: 90, 110-129, 146-148, 168-177
config/system.yaml: 219-220, 228-233, 238, 244-249, 258-260, 798, 805
docs/development/config-profiles.yaml: 15-26, 696-707
docs/development/config-facade-baseline.yaml: 1603-1608, 1647
docs/development/config-reference.md: 303
docs/development/architecture-baseline.yaml: 441-445, 536-540
scripts/check_architecture_principles.py: 187-188, 558-569
tests: test_ad551:48-84; test_ad1326:39-74; test_ad1228:109-135; test_bf1007:51-88, 179-194
       test_ad541c:418-448, 590-612; test_ad541d:79-103, 388-434; test_ad583:497-529
       test_ad1185:864-866; test_ad1270e2b:317; pyproject.toml:181 asyncio_mode = "auto"
```

## 11. Absence Verified (2026-12-12)

| # | Claim | Search | Found | Holds |
|---|---|---|---|---|
| A1 | No `src` code assigns `_emit_event_fn` on an engine | `_emit_event_fn` over `src` | dreaming.py:3262 (scheduler `__init__`), startup/dreaming.py:213 (scheduler) | yes |
| A2 | One `src` construction site | `DreamingEngine\(` over `src` | startup/dreaming.py:178 | yes |
| A3 | No in-process subscriber of `convergence_detected` | `CONVERGENCE_DETECTED\|RETRIEVAL_PRACTICE_CONCERN` and `convergence_detected\|retrieval_practice_concern` over `src`; every `add_event_listener(` and `register_live_event_listener(` site | subscriptions only at counselor.py:726, :729 (and :732, a different event); the unfiltered live listener at api.py:182 | yes |
| A4 | The three events are not persisted | event_persistence.py: names only at 209, 377, 465 (GRANDFATHERED); `is_routed` :479 | as stated | yes |
| A5 | No UI handler | the two names in `ui/` (excluding node_modules) | none | yes |
| A6 | No enforced reaction limit | `reaction_budget\|max_reactions\|reaction_limit\|reactions_cap\|attention_budget` over `src`; `reaction` in config_models; `AD-139[2-8]` over `src` | attention_budget hits are AD-1257 token budgets only; cycle_cause.py:3 | yes |
| A7 | Nothing subscribes to `reminiscence_session_complete` | the name over `src` | events.py:212, event_persistence.py:374, counselor.py:2569 (the emit) | yes |
| A8 | `dream_complete` carries no `retrieval_results` | dreaming.py:3223-3230; `retrieval_results` over `src` | counselor.py:1150-1155 only | yes |
| A9 | `dream_events_enabled` is new | the name over the repository | none | yes |
| A10 | `DreamingConfig` has no `convergence_independence_threshold` | the name over `src` | config_models/knowledge.py:347, records_store.py:1463, dreaming.py:1278 | yes |
| A11 | Callers of the retrieval handler | `_on_retrieval_practice_concern` over `tests` | test_ad541c:604 (`object.__new__`, lacks both attributes, fixed by P-T41C-1); test_ad541d:394, 418, 433 (`_make_counselor` sets both, :86, :96) | yes |
| A12 | No test drives the engine's wrong-convergence emit | `wrong_convergence_detected` over `tests` | test_ad583:258, 273, 296 (enum, `to_dict`, bridge alert), :577 (docstring) | yes |
| A13 | No signature pin breaks | `signature\(DreamingEngine\|signature\(init_dreaming` | test_episode_clustering:664 (absence of `strategy_store_fn`), test_bf941:235 (`init_dreaming`, unchanged) | yes |
| A14 | `set_slot_resolver` does not exist before section 15 | the name over `src/probos` (round-1 consult) | none | yes |
| A15 | The pins of a whole config dump or of the field count (round-1 consult) | `default_config_sha256`, `field_definitions`, `\b(1911\|1912\|1913)\b`, `SystemConfig\(\)\.model_dump`, `schema_sha256`, the neighbour fields of `DreamingConfig`, over `tests scripts docs .github ui src` | test_ad1270e1:1596, test_ad1152:598-612 and test_ad1270e2b:127-130 (sections 13, 14 and 12); every other hit measures and does not pin | yes |

## 12. Check again at build time

- **The batch5 contract** (`bf932-residuals-c-d-doc.md`) edits dreaming.py at imports `:12-14` (P-DR-1) and in Step 7g around `:988-1261`. My dreaming.py anchors are `:143-145` and `:158-160`, about 130 lines from the nearest of its blocks. **No anchor of mine lies within 30 lines of a batch5 block.** None of its other files are mine.
- **The BF-1006 residuals** touch none of these files.
- **Census and generated artifacts:** if any merge before this one adds a config field, re-measure P-CP-1 to P-CP-3 and rerun GEN-1 and GEN-2. I could not check the HXI lane's branches.
- **Phantom-API pre-check (Q0):** it will flag `dream_events_enabled` and `emit_event_fn` (both added here), the test-local helpers `_EmitHost`, `_WardRoom`, `_drain`, `_seed`, `_registry`, `_counselor` and `_episode`, and the standard library's `SimpleNamespace`. All are expected.

## 13. Prior Art and Blind Spots

- **External prior art:** skipped. This is ProbOS plumbing; a default-off flag is the standard dark-launch pattern.
- **Internal sources applied:**
  - #1523 F-456: the wrong-convergence detector's false-positive rate is unmeasured. This supports default off.
  - `docs/research/crew-attention-budget-research.md:82`: a priority lane needs its own cap. The Counselor's DM hour is that cap.
  - BF-989 and BF-907: memory key versus slot id. This drives commit 2.
  - BF-920: the independence rule.
- **Blind spots, recorded and deferred:** G1-a to G1-d (Q3).

## 14. Rollout

**Tracking**, with the number BF-1051:
- PROGRESS.md entry: "BF-1051 (#2116 G1, #1523 F-457): the full dream's engine gets the runtime's emitter behind `dreaming.dream_events_enabled` (default off; nothing on the vessel changes until the Captain turns it on); a convergence event's `agents` holds callsigns; the retrieval-concern handler keys the live agent's profile. Guard `tests/test_issue2116_g1_*.py`."
- No roadmap row: the Bug Tracker of `docs/development/roadmap.md` lists only open bugs that were deliberately not fixed, and no BF after BF-927 has a row (the precedent is the tracker commit of BF-1048, `87b6e05c6`: PROGRESS.md, DECISIONS.md and the AD/BF ledger pair).
- DECISIONS.md entry per D1 and D3.

**After the merge:**
- Tick #2116 G1 and #1523 F-457, with the qualifications in Q3.
- Record G1-a to G1-d on #2116.
- Record the Captain decision to turn the flag on, with Q4's measurement first.

**Live check:** Q4. Nothing changes on restart until the flag is set to true. Turn it off again by setting it to false and restarting.
