# AD-1375 (#1932), slice S1: memory-age readers leave out a recorded stasis; the stasis census

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- read-only consult (consult-nextq), saved by the orchestrator
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-10 -- amendment for AD-1375 review round 1: D7 and the DECISIONS block limited to the sweep's page (F1; AD-873's fixed page recorded on #2116 Part AH), A5 and blind spot 2 corrected (F2); read-only consult b1375r1
**Status:** Ready to build from main `9730e673` (BF-1048, PR #2122). The trackers' SEARCH lines are the files' anchors; apply them on the merged base after AD-1373 / BF-1039 S1 land (same anchors).
**Number:** AD-1375 (#1932), already allocated; nothing allocated here (ceiling AD-1431 per `scripts/ad_ceiling.py`). Built from #2116 Part B (B1-B9). #1932 stays open (S2 service-state census, Ship Trial).
**Dependencies:** BF-1018 (merged: `substrate/vessel_clock.py`).
**Estimated tests:** 3 new files, 16 functions, 18 cases. No existing test file changes.

---

## 1. Problem

BF-1018 made activation decay, Step 12 tiers, access-log retention and the AD-573 keep-or-drop test read vessel-active time (`DECISIONS.md:239-247`). These readers still age memory on wall time, so a stasis ages memory the crew never used:

- **B1** `cognitive/agent_working_memory.py:676-679`: the 30-minute sibling-conclusion window. `from_dict` builds `cls()` (`:1010`) and drops the clock it was given (`:999`), so a conclusion kept by the restore is hidden at `render_context` `:809` and `cognitive_agent.py:7805`.
- **B3** `cognitive/episodic.py:3926`, `:5044`: recency on wall time. With the AD-590 floor (`config/system.yaml:178`; `episodic.py:5104-5105`), a stasis can drop a marginal pre-stasis episode from `recall_weighted`. `:3454` (AD-873 rerank) is the same, behind `recall_rerank_enabled` (default False, `config.py:983`).
- **B4** `episodic.py:2687`: AD-873 strength age, written by every full dream (`dreaming.py:935`).
- **B6** `cognitive/retrieval_practice.py:229`: `next_due <= now` on persisted wall due times; live (`system.yaml:238`).
- **B2** `cognitive/memory_metabolism.py:75`: AD-670 decay. With `working_memory.cognition_enabled` on (default off), restored entries are forgotten at the first cycle.

B5, B7 and B8 need no code (section 3, D5-D6). B9 is the Captain's (D11).

## 2. Solution

One helper, `active_age(clock, since_wall, now_wall)`, in `substrate/vessel_clock.py`. Each reader above takes the runtime's clock through its constructor or a setter and computes its age through the helper. Stored timestamps never change.

A census document classifies every line three recorded patterns find under `src/probos`. A test fails when a file's matching lines and its rows differ.

Rejected:
- A stored vessel-active time per row (schema change on three stores).
- A per-agent stasis offset (a second copy of the ledger).
- A settings flag (BF-1018 settled the meaning; revert is the rollback).
- Converting display labels (BF-1018 keeps display on wall time).

## 3. Decisions

- **D1 One conversion.**
  - `active_age(None, s, n) == n - s`.
  - With a clock: `clock.to_active(n) - clock.to_active(s)`. With an empty ledger this is exactly `n - s`.
  - Not clamped: `:2687` and `:3454` keep their own `max(0.0, ...)`.
- **D2 Delivery.**
  - `AgentWorkingMemory(clock=)`, set by `from_dict`; only the restore crosses a stasis.
  - `EpisodicMemory.set_vessel_clock`, called in `init_cognitive_services` under the same `if episodic_memory:` reach as `wire_erasure_sidecar_paths`. The memory is constructed at `__main__.py:686`, before the clock exists (`runtime.py:3079`). Precedent: `set_activation_tracker` `:1507`. A class default of `None` serves the `__new__`-built doubles (A5).
  - `MockEpisodicMemory.set_vessel_clock` (it reaches Phase 4: A4).
  - `RetrievalPracticeEngine(clock=)` through `init_dreaming(vessel_clock=)`.
  - `MemoryMetabolism(clock=)` through `build_working_memory_cognition(clock=)`.
  - `finalize._start_working_memory_cognition` reads `getattr(runtime, "vessel_clock", None)`. Reasons: the same function reads `getattr(runtime, "ontology", None)` (`finalize.py:1227`); three startup doubles in two test files lack the attribute (A12); a double without it ages on wall time, which is today's behaviour, not a skipped step.
- **D3 Labels stay wall time.** Entry labels (`agent_working_memory.py:51`, `:260`, `:777-803`), the conclusion label (`:703`), recalled-memory labels (`cognitive_agent.py:12347`, `proactive.py:2219`, `:2268`), provenance and transparency labels. A conclusion shown after a stasis carries its calendar age, so the crew can weigh it.
- **D4 B6 rule.** Due when `active_age(clock, last_practiced, now) >= next_due - last_practiced`. With `last_practiced <= 0`, or no clock, use `now >= next_due`. Stored values are unchanged.
- **D5 B7 and the other birth ages stay wall time.** A calendar age read beside the stasis record, one definition for the three birth readers. Reach: a stop within 600 s of commissioning. Reconsider only if the Captain wants newcomer windows on active time.
- **D6 B5: no code.** The schedule is in memory only and filled in this run (A3); class R.
- **D7 B4: no migration.** The sweep recomputes strength from the baseline (`episodic.py:2622-2628`) for the page it visits: the first `limit` (500) episodes in collection order (`:2630-2631`; `offset=0` at `:2648`; `dreaming.py:935` passes no limit). A visited episode's stored strength is rewritten at the next sweep; an episode outside the page keeps what it holds. Its one reader is the rerank (`:3449-3451`, off by default, `config.py:983`; A6). The fixed page is AD-873's bound, unchanged here; recorded on #2116 Part AH.
- **D8 Census scope.** Memory ages only. Non-memory lines are listed as class S2 for AD-1375 S2.
- **D9 Shape.** One PR, three commits; one broad gate.
- **D10 Envelope.** Reversible, no schema, no control changed, identical output without a ledger; within delegation.
- **D11 B9.** No archive notice. It waits on the Captain's reader/restore decision (#1927 comment 7475962767).

## 4. What reads the change

| Consumer | Where | Effect |
|---|---|---|
| Sibling-conclusion injection | `cognitive_agent.py:7805`; `agent_working_memory.py:809` | After a stasis, restored conclusions under 30 active minutes are shown, with their wall label. |
| Conclusion-to-thought store | `cognitive_agent.py:8032` | Unchanged (just recorded, age ~ 0). |
| Crew recall | `recall_weighted` and its callers; `recall_by_anchor_scored` | Pre-stasis recency is the value at the stop. |
| Dream Step 7f2 | `dreaming.py:935` | Strength is written on active age. |
| Dream Step 11 | `select_episodes_for_practice` | Practices due only by wall time wait. |
| AD-1270 cognition tick | `working_memory_cognition.py` | Restored entries decay on active age. |

## 5. Builder

None. Section 6 is complete: apply every block in order; each SEARCH occurs exactly once at the base.

## 6. Implementation

### Section 1 (commit 1, S1a): the helper, B1, the census

**P-VC-1** (`src/probos/substrate/vessel_clock.py`): the helper, at the end of the module.

SEARCH:
```
            self._mark_failing = True
            return
        self._mark_failing = False
```
REPLACE:
```
            self._mark_failing = True
            return
        self._mark_failing = False


def active_age(clock: VesselClock | None, since_wall: float, now_wall: float) -> float:
    """AD-1375 (#1932): seconds from ``since_wall`` to ``now_wall``, vessel-active with a clock.

    Without a clock it is the wall difference, as every converted reader computed before. With
    one it leaves out each recorded stasis between the two, and with an empty ledger it equals
    the wall difference exactly. Not clamped: a reader that clamped still clamps. Stored
    timestamps stay wall-clock (BF-1018); this converts when an age is computed.
    """
    if clock is None:
        return now_wall - since_wall
    return clock.to_active(now_wall) - clock.to_active(since_wall)
```

**P-AWM-1** (`src/probos/cognitive/agent_working_memory.py`): import.

SEARCH:
```
from probos.cognitive.salience_filter import BackgroundStream, SalienceFilter

if TYPE_CHECKING:
    from probos.cognitive.memory_metabolism import MemoryMetabolism, MetabolismReport
```
REPLACE:
```
from probos.cognitive.salience_filter import BackgroundStream, SalienceFilter
from probos.substrate.vessel_clock import active_age

if TYPE_CHECKING:
    from probos.cognitive.memory_metabolism import MemoryMetabolism, MetabolismReport
```

**P-AWM-2**: constructor.

SEARCH:
```
        max_conclusions: int = 20,
        pinned_config: PinnedKnowledgeConfig | None = None,
    ) -> None:
        self._token_budget = token_budget
```
REPLACE:
```
        max_conclusions: int = 20,
        pinned_config: PinnedKnowledgeConfig | None = None,
        clock: VesselClock | None = None,
    ) -> None:
        self._token_budget = token_budget
        self._clock = clock  # AD-1375: the runtime's vessel clock; None reads wall time
```

**P-AWM-3**: B1.

SEARCH:
```
        """AD-669: Get conclusions from sibling threads, excluding the caller's own."""
        now = time.time()
        return [
            conclusion for conclusion in self._conclusions
            if (now - conclusion.timestamp) < max_age_seconds
            and (exclude_thread is None or conclusion.thread_id != exclude_thread)
        ]
```
REPLACE:
```
        """AD-669: Get conclusions from sibling threads, excluding the caller's own.

        AD-1375: the age is vessel-active time when this memory holds the clock (the AD-573
        restore gives it one), so a stasis does not hide a conclusion; wall time otherwise.
        """
        now = time.time()
        return [
            conclusion for conclusion in self._conclusions
            if active_age(self._clock, conclusion.timestamp, now) < max_age_seconds
            and (exclude_thread is None or conclusion.thread_id != exclude_thread)
        ]
```

**P-AWM-4**: the restore keeps the clock.

SEARCH:
```
        now = time.time()
        wm = cls()

        def _age(timestamp: float) -> float:
```
REPLACE:
```
        now = time.time()
        wm = cls(clock=clock)  # AD-1375: the restored memory keeps the clock for its later age reads

        def _age(timestamp: float) -> float:
```

**P-DOC-1**: CREATE: `docs/development/stasis-census.md`
````markdown
# Stasis census: the readers that age a memory, and whether a stasis may age it

**Owner:** AD-1375 (#1932), slice S1, built from #2116 Part B. **Base:** main `9730e673`, 2026-12-10. Line numbers drift: search by the expression.

AD-1375's decision item 1 asks for a census of every service whose correctness depends on state held only in memory or on wall-clock elapsed time; item 2 asks whether one vessel-active clock serves every stasis-aware consumer. This document answers item 2, and the elapsed-time half of item 1 for memory ages: the age of an episode, a working-memory entry, a conclusion, a memory schedule or a crew member's own life. The in-memory half of item 1 (dictionaries, monotonic timestamps, schedules and counters: must persist or may reset) is AD-1375's next slice, S2. Rows outside the memory theme carry class S2 here and are listed only so the search below stays complete.

## Classes

- **A**: on the vessel clock. The age leaves out each recorded stasis (`VesselClock.to_active`); a wall form left on the line is its fallback without a clock.
- **W**: wall time is correct: a label of when something happened, a calendar age, or freshness against a world that changes while the vessel is stopped. BF-1018 keeps display on wall time.
- **R**: in-run only: every timestamp it compares is taken in the current run, so no stasis lies between them.
- **F**: must be stasis-aware and is not yet; the note names the slice or the follow-up.
- **S2**: outside the memory theme; AD-1375 S2 classifies it.

## The search

Three patterns, run over every `*.py` file under `src/probos`, one line at a time; a line counts once when any of them matches. `tests/test_ad1375_s1a_conclusions_and_census.py` runs them and fails when, in any file, the number of matching lines differs from the number of rows in the next table.

    (?:time\.time\(\)|\b_?now\b)\s*-\s*(?:float\()?[\w.]*?(?:timestamp|_ts|birth\w*|created_at)\b
    \.age_seconds\(\)
    \b(?:next_due|next_review_at)\s*<=?\s*_?now\b

Limit: the first pattern sees a subtraction from `time.time()`, `now` or `_now` of a name ending in `timestamp`, `_ts`, `birth...` or `created_at`. An age taken another way (`when - ts`, a cutoff comparison, two stored times against each other) is outside it; the readers other searches found are in the last table but one. A new reader of that kind is caught only by review.

## Wall-time readers (the tripwire table)

| File | Expression | Reader | Class | Note |
|---|---|---|---|---|
| `src/probos/cognitive/agent_working_memory.py` | `time.time() - self.timestamp` | `WorkingMemoryEntry.age_seconds` (#2116 B8) | W | The "(N ago)" label of an entry. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `NamedBuffer.render`, the entry label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `render_context`, the recent actions label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `render_context`, the recent reasoning label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `render_context`, the recent conversations label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `render_context`, the recent observations label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `time.time() - conclusion.timestamp` | `render_conclusions`, the conclusion label (#2116 B1) | W | Display; which conclusions are shown is decided on the clock (next table). |
| `src/probos/cognitive/agent_working_memory.py` | `now - timestamp if clock is None` | `from_dict`, the AD-573 keep-or-drop age | A | BF-1018; wall time only without a clock. |
| `src/probos/cognitive/attention.py` | `now - created_ts` | not classified here | S2 | |
| `src/probos/cognitive/cognitive_agent.py` | `now - created_at` | an observation's TTL | S2 | |
| `src/probos/cognitive/cognitive_agent.py` | `now - birth_dt` | the temporal context's birth age and BF-102's newcomer note (#2116 B7) | W | A calendar age, read beside the stasis record. |
| `src/probos/cognitive/cognitive_agent.py` | `_now - _ts` | AD-1030 `_salience_rank_memories`, recency of recalled memories | F | Default off (`attention.salience_scoring`); #2116 B10. |
| `src/probos/cognitive/cognitive_agent.py` | `_e.age_seconds()` | AD-1030 `_salience_score_wm_bid`, working-memory recency | F | Default off; #2116 B10. |
| `src/probos/cognitive/cognitive_agent.py` | `time.time() - ep.timestamp` | the age label of a recalled memory | W | Display. |
| `src/probos/cognitive/crew_executor.py` | `time.time() - float(timestamp)` | `_format_consult_age` | W | Display. |
| `src/probos/cognitive/dm/pacing_scheduler.py` | `now - last_ts` | not classified here (first of two) | S2 | |
| `src/probos/cognitive/dm/pacing_scheduler.py` | `now - last_ts` | not classified here (second of two) | S2 | |
| `src/probos/cognitive/emergent_detector.py` | `now - agent_duty_ts` | not classified here (first of three) | S2 | |
| `src/probos/cognitive/emergent_detector.py` | `now - agent_duty_ts` | not classified here (second of three) | S2 | |
| `src/probos/cognitive/emergent_detector.py` | `now - agent_duty_ts` | not classified here (third of three) | S2 | |
| `src/probos/cognitive/episodic.py` | `now - float(ep.timestamp or now)` | AD-873 `sweep_episode_decay`, the strength age (#2116 B4) | F | Converted in S1b. |
| `src/probos/cognitive/episodic.py` | `now - float(episode.timestamp or now)` | AD-873 `_composite_recall_score`, recency (#2116 B3) | F | Converted in S1b. |
| `src/probos/cognitive/episodic.py` | `now - ep.timestamp` | `recall_by_anchor_scored`, recency (#2116 B3) | F | Converted in S1b. |
| `src/probos/cognitive/episodic.py` | `now - ep.timestamp` | `recall_weighted`, recency (#2116 B3) | F | Converted in S1b. |
| `src/probos/cognitive/insights.py` | `now - req.created_at` | a pending capability request's age | S2 | |
| `src/probos/cognitive/insights.py` | `now - req.created_at` | a pending skill request's age | S2 | |
| `src/probos/cognitive/introspective_telemetry.py` | `now - birth` | the telemetry "Age" line | W | A calendar age. |
| `src/probos/cognitive/memory_metabolism.py` | `now - entry.timestamp` | AD-670 `decay` (#2116 B2) | F | Converted in S1c. |
| `src/probos/cognitive/memory_metabolism.py` | `entry.age_seconds()` | AD-670 `forget`, a debug log line | W | Display. |
| `src/probos/cognitive/memory_transparency.py` | `time.time() - timestamp` | AD-678 provenance age and its one-hour STALE tag | W | Display. |
| `src/probos/cognitive/oracle_service.py` | `time.time() - timestamp` | `_format_age` | W | Display. |
| `src/probos/cognitive/orientation.py` | `time.time() - birth_ts` | `build_orientation`, the agent's age (#2116 B7) | W | `proactive.py` overwrites it for the only reader, `render_proactive_orientation`. |
| `src/probos/cognitive/peer_observation_monitor.py` | `now - o.timestamp` | not classified here | S2 | |
| `src/probos/cognitive/peer_observation_monitor.py` | `now - obs.timestamp` | not classified here | S2 | |
| `src/probos/cognitive/provenance.py` | `time.time() - self.content_timestamp` | BF-950 content age and its STALE marker | W | Freshness against a world that changes during a stasis. |
| `src/probos/cognitive/reconsolidation.py` | `next_review_at <= now` | AD-574 `get_due_reviews` (#2116 B5) | R | The schedule is in memory only, filled by stores of this run (`schedule_review`'s one caller is in `episodic.py`). |
| `src/probos/cognitive/retrieval_practice.py` | `next_due <= now` | AD-541c `select_episodes_for_practice` (#2116 B6) | F | Converted in S1b. |
| `src/probos/cognitive/salience_filter.py` | `entry.age_seconds()` | AD-668 recency, scored when an entry is recorded | R | The background stream is not frozen (`to_dict` keeps its count only). |
| `src/probos/cognitive/self_improvement/evolution_store.py` | `(now - timestamp)` | the docstring of AD-482d lesson recall | F | Low; the code reads `when - ts` (last table but one); #2116 B11. |
| `src/probos/cognitive/self_telemetry_domains.py` | `(now - timestamp)` | the wellness assessment's age | W | Display. |
| `src/probos/consensus/trust.py` | `now - state.first_timestamp` | not classified here | S2 | |
| `src/probos/governance/decision_queue.py` | `time.time() - self.created_at` | not classified here | S2 | |
| `src/probos/governance/decision_queue.py` | `time.time() - self._pause_timestamp` | not classified here | S2 | |
| `src/probos/mesh/signal.py` | `now - intent.created_at` | not classified here | S2 | |
| `src/probos/proactive.py` | `time.time() - _birth` | the AD-567g orientation window (#2116 B7) | W | A calendar age. |
| `src/probos/proactive.py` | `time.time() - ep.timestamp` | the age label of a recalled memory | W | Display. |
| `src/probos/proactive.py` | `now - ep.timestamp` | the age of a recalled memory in its context entry | W | Display. |
| `src/probos/proactive.py` | `time.time() - _created_ts` | the notebook repetition window | S2 | A Ship's Records age. |
| `src/probos/tools/browser/session.py` | `time.time() - self._created_at` | not classified here | S2 | |
| `src/probos/watch_rotation.py` | `time.time() - self._orders.created_at` | not classified here | S2 | |

## On the vessel clock

| File | Reader | Since |
|---|---|---|
| `src/probos/substrate/vessel_clock.py` | `active_age`, the conversion the AD-1375 readers use | AD-1375 S1a |
| `src/probos/cognitive/agent_working_memory.py` | `get_active_conclusions`, the 30-minute window (#2116 B1) | AD-1375 S1a |
| `src/probos/cognitive/activation_tracker.py` | activation age, access-log age and the Step 12 cutoff | BF-1018 |
| `src/probos/cognitive/drift_detector.py` | the crew-wide drift check's age | BF-1019 |
| `src/probos/cognitive/drill_calendar.py` | a drill's due time | AD-628i S1 |
| `src/probos/cognitive/drill_due_checker.py` | `due_active_time` and the miss rule | AD-628i S2 |
| `src/probos/tools/drill_query_tool.py` | `_miss_lines` | AD-628i S3 |

## Found by other searches (not in the tripwire)

Searches: `half_life|recency_weight\s*=|exp\(-.*age|decay.*time\.time|time\.time\(\).*decay` and `agent_age_seconds|_birth_timestamp` over `src/probos`; `now = time\.time\(\)|time\.time\(\) -` over `src/probos/cognitive/episodic.py`.

| File | Expression | Reader | Class | Note |
|---|---|---|---|---|
| `src/probos/cognitive/memory_metabolism.py` | `abs(first.timestamp - second.timestamp) > 300` | AD-670 `audit`, entries written within 300 s of each other | W | Two entries either side of a stasis describe different moments. |
| `src/probos/cognitive/self_improvement/evolution_store.py` | `when - ts`, `when - lesson.timestamp` | AD-482d lesson ranking, 30-day half-life | F | Low; #2116 B11. |
| `src/probos/cognitive/episodic.py` | `time.time() - 3600`, `SIMILARITY_WINDOW_MINUTES` | BF-039 rate limit and duplicate window of `store` | W | Flood controls over real time. |

## One clock (decision item 2)

Every A reader converts through `VesselClock.to_active` on the runtime's one instance (`runtime.vessel_clock`); every F reader can use `active_age`. No reader needs a second definition. The clock's recorded limits are BF-1018's: stases before its ledger are not in it, and a host suspend counts as active time.

## Follow-ups (text on #2116 Part B; no new issue)

- B10: AD-1030 salience recency reads wall time (two readers, default off); convert before AD-1030 is turned on.
- B11: AD-482d lesson recall decays on wall time (low).
- B12: `reconsolidation.py`'s module docstring says the schedule is rebuilt on restart; nothing rebuilds it.
- AD-1375 S2 (on #1932): the service-state half of decision item 1, for every S2 row and the in-memory state the search above cannot see.
````

**P-T-1**: CREATE: `tests/test_ad1375_s1a_conclusions_and_census.py`
```python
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
```

### Section 2 (commit 2, S1b): recall recency, strength age, due practice

**P-EP-1** (`src/probos/cognitive/episodic.py`): import.

SEARCH:
```
from probos.types import EBBINGHAUS_DEFAULT_STABILITY_SECONDS
from probos.utils.loop_yield import LoopYield  # BF-932

logger = logging.getLogger(__name__)
```
REPLACE:
```
from probos.types import EBBINGHAUS_DEFAULT_STABILITY_SECONDS
from probos.substrate.vessel_clock import VesselClock, active_age
from probos.utils.loop_yield import LoopYield  # BF-932

logger = logging.getLogger(__name__)
```

**P-EP-2**: class default.

SEARCH:
```
    _admission: object = None  # AD-1346 M3e4b (D233, set_admission): None checks nothing

    def __init__(
```
REPLACE:
```
    _admission: object = None  # AD-1346 M3e4b (D233, set_admission): None checks nothing
    # AD-1375: the runtime's vessel clock (set_vessel_clock); None reads wall time. A class
    # default, so a double built with __new__ reads None.
    _vessel_clock: VesselClock | None = None

    def __init__(
```

**P-EP-3**: setter.

SEARCH:
```
    def set_activation_tracker(self, tracker: Any) -> None:
        """AD-567d: Wire the activation tracker after construction."""
        self._activation_tracker = tracker
```
REPLACE:
```
    def set_activation_tracker(self, tracker: Any) -> None:
        """AD-567d: Wire the activation tracker after construction."""
        self._activation_tracker = tracker

    def set_vessel_clock(self, clock: VesselClock | None) -> None:
        """AD-1375 (#1932): recall recency and AD-873 strength age leave out each recorded stasis."""
        self._vessel_clock = clock
```

**P-EP-4**: B4.

SEARCH:
```
                    EBBINGHAUS_DEFAULT_STABILITY_SECONDS, activation
                )
                age = max(0.0, now - float(ep.timestamp or now))
```
REPLACE:
```
                    EBBINGHAUS_DEFAULT_STABILITY_SECONDS, activation
                )
                age = max(0.0, active_age(self._vessel_clock, float(ep.timestamp or now), now))  # AD-1375
```

**P-EP-5**: composite signature.

SEARCH:
```
    def _composite_recall_score(
        similarity: float,
        episode: Episode,
        weights: dict[str, float],
        now: float,
    ) -> float:
```
REPLACE:
```
    def _composite_recall_score(
        similarity: float,
        episode: Episode,
        weights: dict[str, float],
        now: float,
        *,
        clock: VesselClock | None = None,
    ) -> float:
```

**P-EP-6**: composite recency.

SEARCH:
```
        if w_r:
            age_hours = max(0.0, (now - float(episode.timestamp or now)) / 3600.0)
            score *= _clamp01(math.exp(-age_hours / 168.0)) ** w_r
```
REPLACE:
```
        if w_r:
            # AD-1375: vessel-active age with a clock, so a recorded stasis does not lower recency.
            age_hours = max(0.0, active_age(clock, float(episode.timestamp or now), now) / 3600.0)
            score *= _clamp01(math.exp(-age_hours / 168.0)) ** w_r
```

**P-EP-7**: composite call site.

SEARCH:
```
                composite = self._composite_recall_score(
                    similarity, ep, self._recall_rerank_weights, now
                )
```
REPLACE:
```
                composite = self._composite_recall_score(
                    similarity, ep, self._recall_rerank_weights, now, clock=self._vessel_clock,
                )
```

**P-EP-8**: `recall_by_anchor_scored`.

SEARCH:
```
            age_hours = (now - ep.timestamp) / 3600.0 if ep.timestamp > 0 else 168.0 * 4
            recency_weight = math.exp(-age_hours / 168.0)
            keyword_hits = keyword_map.get(ep.id, 0)
```
REPLACE:
```
            age_hours = (  # AD-1375: vessel-active age
                active_age(self._vessel_clock, ep.timestamp, now) / 3600.0 if ep.timestamp > 0 else 168.0 * 4
            )
            recency_weight = math.exp(-age_hours / 168.0)
            keyword_hits = keyword_map.get(ep.id, 0)
```

**P-EP-9**: `recall_weighted`.

SEARCH:
```
            # Recency weight: exp(-age_hours / 168)
            age_hours = (now - ep.timestamp) / 3600.0 if ep.timestamp > 0 else 168.0 * 4
            rw = math.exp(-age_hours / 168.0)
```
REPLACE:
```
            # Recency weight: exp(-age_hours / 168); AD-1375: the age is vessel-active time
            age_hours = (
                active_age(self._vessel_clock, ep.timestamp, now) / 3600.0 if ep.timestamp > 0 else 168.0 * 4
            )
            rw = math.exp(-age_hours / 168.0)
```

**P-MOCK-1** (`src/probos/cognitive/episodic_mock.py`):

SEARCH:
```
    def set_activation_tracker(self, tracker: Any) -> None:
        """Wire the activation tracker through the real public contract."""
        self._activation_tracker = tracker
```
REPLACE:
```
    def set_activation_tracker(self, tracker: Any) -> None:
        """Wire the activation tracker through the real public contract."""
        self._activation_tracker = tracker

    def set_vessel_clock(self, clock: Any) -> None:
        """AD-1375: stored and never read; startup hands every episodic memory the runtime's clock."""
        self._vessel_clock = clock
```

**P-CS-1** (`src/probos/startup/cognitive_services.py`):

SEARCH:
```
    if vessel_clock is None:
        vessel_clock = VesselClock()

    # AD-567d: Create and wire activation tracker
```
REPLACE:
```
    if vessel_clock is None:
        vessel_clock = VesselClock()
    if episodic_memory:
        episodic_memory.set_vessel_clock(vessel_clock)  # AD-1375: recall recency and AD-873 strength age

    # AD-567d: Create and wire activation tracker
```

**P-RP-1** (`src/probos/cognitive/retrieval_practice.py`): import.

SEARCH:
```
from probos.cognitive.similarity import jaccard_similarity, text_to_words
from probos.types import Episode

logger = logging.getLogger(__name__)
```
REPLACE:
```
from probos.cognitive.similarity import jaccard_similarity, text_to_words
from probos.substrate.vessel_clock import VesselClock, active_age
from probos.types import Episode

logger = logging.getLogger(__name__)
```

**P-RP-2**: the due rule.

SEARCH:
```
# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
```
REPLACE:
```
def _schedule_due(schedule: RetrievalSchedule, now: float, clock: VesselClock | None) -> bool:
    """AD-1375 (#1932): whether a practice is due at wall time ``now``.

    Stored times stay wall-clock (BF-1018). With a clock the interval is measured in vessel-active
    time from the last practice, so a stasis does not bring a practice forward. Without one, or for
    a schedule with no recorded practice, the stored wall due time decides, as before.
    """
    if clock is None or schedule.last_practiced <= 0.0:
        return now >= schedule.next_due
    interval = schedule.next_due - schedule.last_practiced
    return active_age(clock, schedule.last_practiced, now) >= interval


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
```

**P-RP-3**: constructor.

SEARCH:
```
        connection_factory: Any = None,
        data_dir: str | Path = "",
    ) -> None:
        self._schedules: dict[str, RetrievalSchedule] = {}
```
REPLACE:
```
        connection_factory: Any = None,
        data_dir: str | Path = "",
        clock: VesselClock | None = None,
    ) -> None:
        self._schedules: dict[str, RetrievalSchedule] = {}
        self._clock = clock  # AD-1375: the runtime's vessel clock; None reads wall time
```

**P-RP-4**: selection.

SEARCH:
```
                if sched.retired:
                    continue
                if sched.next_due <= now:
                    due.append(ep)
```
REPLACE:
```
                if sched.retired:
                    continue
                if _schedule_due(sched, now, self._clock):
                    due.append(ep)
```

**P-DR-1** (`src/probos/startup/dreaming.py`): signature.

SEARCH:
```
    expertise_directory: Any = None,  # AD-600: transactive memory
    lifecycle_state: str = "",  # BF-941: AD-502's state, the new-crew predicate's first half
) -> tuple[DreamingResult, bool]:
```
REPLACE:
```
    expertise_directory: Any = None,  # AD-600: transactive memory
    lifecycle_state: str = "",  # BF-941: AD-502's state, the new-crew predicate's first half
    vessel_clock: Any = None,  # AD-1375: the runtime's VesselClock, for AD-541c due practice
) -> tuple[DreamingResult, bool]:
```

**P-DR-2**:

SEARCH:
```
            counselor_failure_streak=config.dreaming.retrieval_counselor_failure_streak,
            data_dir=data_dir,
        )
```
REPLACE:
```
            counselor_failure_streak=config.dreaming.retrieval_counselor_failure_streak,
            data_dir=data_dir,
            clock=vessel_clock,
        )
```

**P-RT-1** (`src/probos/runtime.py`):

SEARCH:
```
            expertise_directory=self._expertise_directory,  # AD-600
            lifecycle_state=self._lifecycle_state,  # BF-941: set at Phase 4 from the session record
        )
```
REPLACE:
```
            expertise_directory=self._expertise_directory,  # AD-600
            lifecycle_state=self._lifecycle_state,  # BF-941: set at Phase 4 from the session record
            vessel_clock=self.vessel_clock,  # AD-1375: AD-541c due practice on vessel-active time
        )
```

**P-DOC-2** (`docs/development/stasis-census.md`): the four episodic rows leave the tripwire table.

SEARCH:
```
| `src/probos/cognitive/episodic.py` | `now - float(ep.timestamp or now)` | AD-873 `sweep_episode_decay`, the strength age (#2116 B4) | F | Converted in S1b. |
| `src/probos/cognitive/episodic.py` | `now - float(episode.timestamp or now)` | AD-873 `_composite_recall_score`, recency (#2116 B3) | F | Converted in S1b. |
| `src/probos/cognitive/episodic.py` | `now - ep.timestamp` | `recall_by_anchor_scored`, recency (#2116 B3) | F | Converted in S1b. |
| `src/probos/cognitive/episodic.py` | `now - ep.timestamp` | `recall_weighted`, recency (#2116 B3) | F | Converted in S1b. |
| `src/probos/cognitive/insights.py` | `now - req.created_at` | a pending capability request's age | S2 | |
```
REPLACE:
```
| `src/probos/cognitive/insights.py` | `now - req.created_at` | a pending capability request's age | S2 | |
```

**P-DOC-3**:

SEARCH:
```
| `src/probos/cognitive/reconsolidation.py` | `next_review_at <= now` | AD-574 `get_due_reviews` (#2116 B5) | R | The schedule is in memory only, filled by stores of this run (`schedule_review`'s one caller is in `episodic.py`). |
| `src/probos/cognitive/retrieval_practice.py` | `next_due <= now` | AD-541c `select_episodes_for_practice` (#2116 B6) | F | Converted in S1b. |
```
REPLACE:
```
| `src/probos/cognitive/reconsolidation.py` | `next_review_at <= now` | AD-574 `get_due_reviews` (#2116 B5) | R | The schedule is in memory only, filled by stores of this run (`schedule_review`'s one caller is in `episodic.py`). |
```

**P-DOC-4**:

SEARCH:
```
| `src/probos/tools/drill_query_tool.py` | `_miss_lines` | AD-628i S3 |
```
REPLACE:
```
| `src/probos/tools/drill_query_tool.py` | `_miss_lines` | AD-628i S3 |
| `src/probos/cognitive/episodic.py` | recency of `recall_weighted`, `recall_by_anchor_scored` and AD-873 `_composite_recall_score`; AD-873 `sweep_episode_decay` strength age (#2116 B3, B4) | AD-1375 S1b |
| `src/probos/cognitive/retrieval_practice.py` | `_schedule_due`, the AD-541c interval from the last practice (#2116 B6) | AD-1375 S1b |
```

**P-T-2**: CREATE: `tests/test_ad1375_s1b_recall_and_practice.py`
```python
"""AD-1375 (#1932) slice S1b: recall recency, AD-873 strength age and AD-541c due practice leave out a recorded stasis.

#2116 Part B items B3, B4 and B6. Each reader converts the stored wall timestamps when it computes an age, with the
runtime's ``VesselClock`` (BF-1018); without a clock each computes what it computed before. Recall reads the wall
clock itself, so the episodic cases record a 3-day stasis that ended four hours before the test.
"""

from __future__ import annotations

import ast
import asyncio
import json
import math
import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.cognitive.procedure_store import ProcedureStore
from probos.cognitive.retrieval_practice import RetrievalPracticeEngine
from probos.config import SystemConfig
from probos.startup.cognitive_services import init_cognitive_services
from probos.startup.dreaming import init_dreaming
from probos.startup.results import DreamingResult
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, VesselClock
from probos.types import Episode

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a fixed wall epoch for the practice cases, so every expected value is exact
_AGENT = "agent-ad1375"
_TEXT = "the quarterly coolant audit found the valve seals within limits"
_REPO_ROOT = Path(__file__).resolve().parent.parent


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class _Trust:
    """A boot with no trust records (``init_dreaming``'s cold-start detector reads none)."""

    def raw_scores(self) -> dict[str, dict[str, float]]:
        return {}


async def _idle() -> None:
    await asyncio.sleep(3600)


async def _process(_text: str, **_kwargs: Any) -> None:
    return None


async def _clock_four_hours_after_a_stasis(now0: float) -> VesselClock:
    """An unpersisted clock that booted four hours before ``now0`` after a 3-day stasis."""
    clock = VesselClock(wall_fn=_Wall(now0 - 4 * HOUR))
    interval = await clock.start(previous_shutdown_wall=now0 - 4 * HOUR - 3 * DAY)
    assert interval is not None and interval.seconds == pytest.approx(3 * DAY)  # premise
    return clock


def _episode(episode_id: str, timestamp: float, *, strength: float = 1.0) -> Episode:
    return Episode(id=episode_id, timestamp=timestamp, user_input=_TEXT, agent_ids=[_AGENT], strength=strength)


def _memory(tmp_path: Path, **kwargs: Any) -> EpisodicMemory:
    return EpisodicMemory(db_path=str(tmp_path / "episodic.db"), relevance_threshold=0.0, **kwargs)


# --- B3 and B4: episodic memory -------------------------------------------------------------------


async def test_startup_hands_episodic_memory_the_runtime_clock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The crossing: the session record -> Phase 4 starts the clock -> the episodic memory recalls on it."""
    monkeypatch.setenv("PROBOS_SKIP_EPISODIC_MIGRATIONS", "1")
    now0 = time.time()
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": now0 - 4 * HOUR - 3 * DAY}))
    clock = VesselClock(db_path=str(tmp_path / VESSEL_CLOCK_DB), wall_fn=_Wall(now0 - 4 * HOUR))
    em = _memory(tmp_path)
    config = SystemConfig()
    for section in (
        config.self_mod, config.knowledge, config.records, config.orientation,
        config.social_verification, config.consultation, config.expertise, config.archive,
    ):
        section.enabled = False
    config.dreaming.activation_enabled = False
    try:
        result = await init_cognitive_services(
            config=config, data_dir=tmp_path, registry=object(), pools={}, llm_client=object(),
            trust_network=object(), hebbian_router=object(), episodic_memory=em, intent_bus=object(),
            working_memory=object(), event_log=object(), workflow_cache=object(), qa_reports={},
            submit_intent_with_consensus_fn=lambda *args, **kwargs: None,
            register_designed_agent_fn=lambda *args, **kwargs: None,
            unregister_designed_agent_fn=lambda *args, **kwargs: None,
            create_designed_pool_fn=lambda *args, **kwargs: None,
            set_probationary_trust_fn=lambda *args, **kwargs: None,
            add_skill_to_agents_fn=lambda *args, **kwargs: None,
            create_pool_fn=lambda *args, **kwargs: None,
            vessel_clock=clock,
        )
        assert result.lifecycle_state == "stasis_recovery"  # premise: the boot recorded the stop
        assert await em.seed([_episode("ad1375-boot", now0 - 5 * HOUR - 3 * DAY)]) == 1
        (score,) = [s for s in await em.recall_weighted(_AGENT, _TEXT, k=5) if s.episode.id == "ad1375-boot"]
        assert score.recency_weight > 0.96  # five active hours: exp(-5/168) = 0.971; wall: exp(-77/168) = 0.632
    finally:
        await clock.stop()
        await em.stop()


@pytest.mark.parametrize("path", ["recall_weighted", "recall_by_anchor_scored"])
async def test_recall_recency_leaves_out_a_recorded_stasis(tmp_path: Path, path: str) -> None:
    now0 = time.time()
    clock = await _clock_four_hours_after_a_stasis(now0)
    em = _memory(tmp_path)
    await em.start()
    try:
        assert await em.seed([_episode("ad1375-pre", now0 - 5 * HOUR - 3 * DAY)]) == 1

        async def recency() -> float:
            if path == "recall_weighted":
                scores = await em.recall_weighted(_AGENT, _TEXT, k=5)
            else:
                scores = await em.recall_by_anchor_scored(agent_id=_AGENT, time_range=(0.0, now0))
            (score,) = [s for s in scores if s.episode.id == "ad1375-pre"]
            return score.recency_weight

        assert await recency() < 0.64  # premise, wall time: exp(-77/168) = 0.632
        em.set_vessel_clock(clock)
        assert await recency() > 0.96  # five active hours: exp(-5/168) = 0.971
    finally:
        await em.stop()
        await clock.stop()


async def test_the_composite_rerank_measures_recency_in_vessel_active_time(tmp_path: Path) -> None:
    now0 = time.time()
    clock = await _clock_four_hours_after_a_stasis(now0)
    em = _memory(tmp_path, recall_rerank_enabled=True, recall_rerank_weights={"recency": 1.0, "strength": 1.0})
    await em.start()
    try:
        before = _episode("ad1375-before-stop", now0 - 5 * HOUR - 3 * DAY, strength=1.0)
        after = _episode("ad1375-after-resume", now0 - 3 * HOUR, strength=0.9)
        assert await em.seed([before, after]) == 2
        # Premise, wall time: 0.9 * exp(-3/168) = 0.884 beats exp(-77/168) = 0.632.
        assert [ep.id for ep in await em.recall(_TEXT, k=2)] == [after.id, before.id]
        em.set_vessel_clock(clock)
        # Active time: exp(-5/168) = 0.971 beats 0.884.
        assert [ep.id for ep in await em.recall(_TEXT, k=2)] == [before.id, after.id]
    finally:
        await em.stop()
        await clock.stop()


async def test_the_strength_sweep_ages_an_episode_in_vessel_active_time(tmp_path: Path) -> None:
    now0 = time.time()
    clock = await _clock_four_hours_after_a_stasis(now0)
    em = _memory(tmp_path)
    await em.start()
    try:
        episode = _episode("ad1375-swept", now0 - 5 * HOUR - 3 * DAY)
        assert await em.seed([episode]) == 1

        async def swept_strength() -> float:
            assert (await em.sweep_episode_decay(None))["swept"] == 1
            metadata = await em.get_episode_metadata(episode.id)
            assert metadata is not None
            return float(metadata["strength"])

        assert await swept_strength() < 0.86  # premise, wall time: exp(-77 h / 20 d) = 0.852
        em.set_vessel_clock(clock)
        assert await swept_strength() > 0.98  # the next sweep rewrites it: exp(-5 h / 20 d) = 0.990
    finally:
        await em.stop()
        await clock.stop()


async def test_a_hand_built_episodic_memory_reads_wall_time() -> None:
    em = EpisodicMemory.__new__(EpisodicMemory)  # the AD-590 tests' double: no __init__, so no clock
    em._query_reformulation_enabled = False
    em._activation_tracker = None
    episode = _episode("ad1375-hand-built", time.time() - 3 * DAY)
    em.recall_for_agent_scored = AsyncMock(return_value=[(episode, 0.8)])
    em.keyword_search = AsyncMock(return_value=[])
    (score,) = await em.recall_weighted(_AGENT, _TEXT)
    assert score.recency_weight == pytest.approx(math.exp(-72.0 / 168.0), abs=1e-3)


def test_the_mock_episodic_memory_takes_the_clock_startup_hands_it() -> None:
    assert MockEpisodicMemory().set_vessel_clock(VesselClock()) is None


# --- B6: retrieval practice -----------------------------------------------------------------------


@asynccontextmanager
async def _dreaming(tmp_path: Path, config: SystemConfig, clock: VesselClock) -> AsyncIterator[DreamingResult]:
    """``init_dreaming`` over a started real ``ProcedureStore``; its background tasks are stopped afterwards."""
    store = ProcedureStore(data_dir=tmp_path / "procedures")
    await store.start()
    result: DreamingResult | None = None
    try:
        result, _cold_start = await init_dreaming(
            config=config,
            trust_network=_Trust(),  # type: ignore[arg-type]
            hebbian_router=MagicMock(),
            episodic_memory=MagicMock(),
            pool_scaler=None,
            knowledge_store=None,
            registry=None,
            on_gap_predictions_fn=lambda _predictions: None,
            on_contradictions_fn=lambda _contradictions: None,
            on_post_dream_fn=lambda _report: None,
            on_pre_dream_fn=lambda: None,
            on_post_micro_dream_fn=lambda _report: None,
            process_natural_language_fn=_process,
            periodic_flush_loop_fn=_idle,
            refresh_emergent_detector_roster_fn=lambda: None,
            emit_event_fn=lambda _event_type, _payload: None,
            llm_client=MagicMock(),
            procedure_store=store,
            vessel_clock=clock,
        )
        yield result
    finally:
        if result is not None:
            await result.dream_scheduler.stop()
            await result.task_scheduler.stop()
            result.flush_task.cancel()
            with suppress(asyncio.CancelledError):
                await result.flush_task
            if result.retrieval_practice_engine is not None:
                await result.retrieval_practice_engine.stop()
        await store.stop()


async def test_a_practice_scheduled_before_a_stasis_comes_due_after_its_interval_of_active_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0 - 3 * DAY - HOUR)  # practised one hour before the stop
    monkeypatch.setattr("probos.cognitive.retrieval_practice.time", SimpleNamespace(time=lambda: wall.t))
    clock = VesselClock(wall_fn=wall)
    config = SystemConfig()
    config.dreaming.active_retrieval_enabled = True
    episode = Episode(id="ad1375-practised", user_input=_TEXT, agent_ids=[_AGENT], source="direct")
    on_wall = RetrievalPracticeEngine()
    try:
        async with _dreaming(tmp_path, config, clock) as result:
            engine = result.retrieval_practice_engine
            assert isinstance(engine, RetrievalPracticeEngine)
            for practice in (engine, on_wall):
                assert practice.update_schedule(_AGENT, episode.id, accuracy=1.0).interval_hours == 48.0  # premise
            wall.t = B0
            await clock.start(previous_shutdown_wall=B0 - 3 * DAY)  # the boot records the 3-day stop
            assert on_wall.select_episodes_for_practice([episode], _AGENT) == [episode]  # premise: due on wall time
            assert engine.select_episodes_for_practice([episode], _AGENT) == []  # one active hour of 48
            wall.t = B0 + 47 * HOUR - 1.0
            assert engine.select_episodes_for_practice([episode], _AGENT) == []
            wall.t = B0 + 47 * HOUR  # 48 active hours
            assert engine.select_episodes_for_practice([episode], _AGENT) == [episode]
    finally:
        await clock.stop()


async def test_a_schedule_with_no_recorded_practice_keeps_its_wall_due_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    monkeypatch.setattr("probos.cognitive.retrieval_practice.time", SimpleNamespace(time=lambda: wall.t))
    clock = VesselClock(wall_fn=wall)
    await clock.start(previous_shutdown_wall=B0 - 3 * DAY)
    first = RetrievalPracticeEngine(data_dir=tmp_path)
    await first.start()  # creates the schema
    await first.stop()
    connection = sqlite3.connect(str(tmp_path / "retrieval_practice.db"))
    try:
        connection.execute(
            "INSERT INTO retrieval_schedules (agent_id, episode_id, interval_hours, last_practiced, next_due) "
            "VALUES (?, ?, ?, ?, ?)",
            (_AGENT, "ad1375-legacy", 24.0, 0.0, B0 - HOUR),
        )
        connection.commit()
    finally:
        connection.close()
    engine = RetrievalPracticeEngine(data_dir=tmp_path, clock=clock)
    await engine.start()
    try:
        episode = Episode(id="ad1375-legacy", user_input=_TEXT, agent_ids=[_AGENT], source="direct")
        assert engine.select_episodes_for_practice([episode], _AGENT) == [episode]
    finally:
        await engine.stop()
        await clock.stop()


def test_the_runtime_hands_its_clock_to_the_dreaming_phase() -> None:
    tree = ast.parse((_REPO_ROOT / "src" / "probos" / "runtime.py").read_text(encoding="utf-8"))
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "init_dreaming"
    ]
    assert len(calls) == 1
    (keyword,) = [kw for kw in calls[0].keywords if kw.arg == "vessel_clock"]
    assert ast.unparse(keyword.value) == "self.vessel_clock"
```

### Section 3 (commit 3, S1c): AD-670 decay; trackers

**P-MM-1** (`src/probos/cognitive/memory_metabolism.py`):

SEARCH:
```
from probos.cognitive.agent_working_memory import WorkingMemoryEntry

logger = logging.getLogger(__name__)
```
REPLACE:
```
from probos.cognitive.agent_working_memory import WorkingMemoryEntry
from probos.substrate.vessel_clock import VesselClock, active_age

logger = logging.getLogger(__name__)
```

**P-MM-2**:

SEARCH:
```
        triage_fullness_threshold: float = 0.8,
        triage_base_score: float = 0.3,
    ) -> None:
        if decay_half_life_seconds <= 0:
```
REPLACE:
```
        triage_fullness_threshold: float = 0.8,
        triage_base_score: float = 0.3,
        clock: VesselClock | None = None,
    ) -> None:
        if decay_half_life_seconds <= 0:
```

**P-MM-3**:

SEARCH:
```
        self._triage_fullness_threshold = triage_fullness_threshold
        self._triage_base_score = triage_base_score

    def decay(self, buffer: deque[WorkingMemoryEntry], now: float | None = None) -> int:
        """Apply exponential decay to all entries in a buffer."""
        now = now or time.time()
        count = 0
        for entry in buffer:
            age = now - entry.timestamp
```
REPLACE:
```
        self._triage_fullness_threshold = triage_fullness_threshold
        self._triage_base_score = triage_base_score
        self._clock = clock  # AD-1375: the runtime's vessel clock; None reads wall time

    def decay(self, buffer: deque[WorkingMemoryEntry], now: float | None = None) -> int:
        """Apply exponential decay to all entries in a buffer.

        AD-1375: the age is vessel-active time with a clock, so a stasis does not decay an entry
        the AD-573 restore kept.
        """
        now = now or time.time()
        count = 0
        for entry in buffer:
            age = active_age(self._clock, entry.timestamp, now)
```

**P-WMC-1** (`src/probos/cognitive/working_memory_cognition.py`):

SEARCH:
```
if TYPE_CHECKING:
    from probos.cognitive.agent_working_memory import AgentWorkingMemory
    from probos.config import MetabolismConfig, SalienceConfig, WorkingMemoryConfig
```
REPLACE:
```
if TYPE_CHECKING:
    from probos.cognitive.agent_working_memory import AgentWorkingMemory
    from probos.config import MetabolismConfig, SalienceConfig, WorkingMemoryConfig
    from probos.substrate.vessel_clock import VesselClock
```

**P-WMC-2**:

SEARCH:
```
    metabolism: MetabolismConfig,
    working_memories: WorkingMemories,
) -> WorkingMemoryCognition | None:
```
REPLACE:
```
    metabolism: MetabolismConfig,
    working_memories: WorkingMemories,
    clock: VesselClock | None = None,  # AD-1375: the decay's age in vessel-active time
) -> WorkingMemoryCognition | None:
```

**P-WMC-3**:

SEARCH:
```
    salience_filter = _build_salience_filter(salience) if salience.enabled else None
    engine = _build_metabolism(metabolism) if metabolism.enabled else None
    if salience_filter is None and engine is None:
```
REPLACE:
```
    salience_filter = _build_salience_filter(salience) if salience.enabled else None
    engine = _build_metabolism(metabolism, clock) if metabolism.enabled else None
    if salience_filter is None and engine is None:
```

**P-WMC-4**:

SEARCH:
```
def _build_metabolism(config: MetabolismConfig) -> MemoryMetabolism:
```
REPLACE:
```
def _build_metabolism(config: MetabolismConfig, clock: VesselClock | None = None) -> MemoryMetabolism:
```

**P-WMC-5**:

SEARCH:
```
        triage_fullness_threshold=config.triage_fullness_threshold,
        triage_base_score=config.triage_base_score,
    )
```
REPLACE:
```
        triage_fullness_threshold=config.triage_fullness_threshold,
        triage_base_score=config.triage_base_score,
        clock=clock,
    )
```

**P-FIN-1** (`src/probos/startup/finalize.py`):

SEARCH:
```
        cognition = build_working_memory_cognition(
            working_memory=config.working_memory,
            salience=config.salience,
            metabolism=config.metabolism,
            working_memories=_crew_working_memories,
        )
```
REPLACE:
```
        cognition = build_working_memory_cognition(
            working_memory=config.working_memory,
            salience=config.salience,
            metabolism=config.metabolism,
            working_memories=_crew_working_memories,
            # AD-1375: the decay ages a restored entry in vessel-active time. A startup double
            # without the attribute ages on wall time, as before.
            clock=getattr(runtime, "vessel_clock", None),
        )
```

**P-DOC-5** (`docs/development/stasis-census.md`):

SEARCH:
```
| `src/probos/cognitive/memory_metabolism.py` | `now - entry.timestamp` | AD-670 `decay` (#2116 B2) | F | Converted in S1c. |
| `src/probos/cognitive/memory_metabolism.py` | `entry.age_seconds()` | AD-670 `forget`, a debug log line | W | Display. |
```
REPLACE:
```
| `src/probos/cognitive/memory_metabolism.py` | `entry.age_seconds()` | AD-670 `forget`, a debug log line | W | Display. |
```

**P-DOC-6**:

SEARCH:
```
| `src/probos/cognitive/retrieval_practice.py` | `_schedule_due`, the AD-541c interval from the last practice (#2116 B6) | AD-1375 S1b |
```
REPLACE:
```
| `src/probos/cognitive/retrieval_practice.py` | `_schedule_due`, the AD-541c interval from the last practice (#2116 B6) | AD-1375 S1b |
| `src/probos/cognitive/memory_metabolism.py` | AD-670 `decay` (#2116 B2) | AD-1375 S1c |
```

**P-T-3**: CREATE: `tests/test_ad1375_s1c_metabolism.py`
```python
"""AD-1375 (#1932) slice S1c: AD-670's decay ages a restored working-memory entry in vessel-active time.

#2116 Part B item B2. With ``working_memory.cognition_enabled`` on (default off), the first metabolism cycle after a
stasis forgot the entries the AD-573 restore had kept, because the decay read wall time. Startup now hands the
runtime's clock to the engine. The first case crosses the startup seam: the restore, ``_start_working_memory_cognition``,
the real driver and the real engine.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections import deque
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.agent_working_memory import AgentWorkingMemory, WorkingMemoryEntry
from probos.cognitive.memory_metabolism import MemoryMetabolism
from probos.config import SystemConfig
from probos.startup import finalize as finalize_module
from probos.substrate.vessel_clock import VesselClock

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0
_ACTIONS = [f"logged the deck {n} pressure check" for n in range(1, 6)]


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _on() -> SystemConfig:
    return SystemConfig.model_validate({"working_memory": {"cognition_enabled": True}})


def _frozen(stop: float) -> dict[str, Any]:
    """Five actions recorded one to five minutes before the stop, as AD-573 freezes them."""
    return {
        "recent_actions": [
            {
                "content": content, "category": "action", "source_pathway": "proactive",
                "timestamp": stop - 60.0 * (n + 1), "metadata": {}, "knowledge_source": "unknown",
            }
            for n, content in enumerate(_ACTIONS)
        ],
    }


@pytest.mark.parametrize(("with_clock", "forgotten"), [(True, 0), (False, 3)], ids=["vessel-clock", "wall-premise"])
async def test_a_restored_memory_keeps_its_entries_through_the_first_cycle_after_a_stasis(
    with_clock: bool, forgotten: int,
) -> None:
    now0 = time.time()
    stop = now0 - 3 * DAY
    clock = VesselClock(wall_fn=_Wall(now0))
    await clock.start(previous_shutdown_wall=stop)
    try:
        restored = AgentWorkingMemory.from_dict(_frozen(stop), stale_threshold_seconds=24 * HOUR, clock=clock)
        assert [e["content"] for e in restored.to_dict()["recent_actions"]] == _ACTIONS  # premise: all five kept
        agent = SimpleNamespace(id="crew-1", agent_type="counselor", working_memory=restored)
        runtime = SimpleNamespace(
            registry=SimpleNamespace(all=lambda: [agent]), ontology=None,
            vessel_clock=clock if with_clock else None,
        )
        await finalize_module._start_working_memory_cognition(runtime=runtime, config=_on())
        cognition = runtime.working_memory_cognition
        assert cognition is not None
        try:
            tick = cognition.tick_once()
        finally:
            await asyncio.wait_for(cognition.stop(), timeout=2)
        assert tick.forgotten == forgotten
        assert len(restored.to_dict()["recent_actions"]) == len(_ACTIONS) - forgotten
    finally:
        await clock.stop()


def test_the_decay_score_is_unchanged_without_a_clock_and_with_an_empty_ledger() -> None:
    def entry() -> WorkingMemoryEntry:
        return WorkingMemoryEntry(content="a", category="action", source_pathway="dm", timestamp=B0 - 1800.0)

    on_wall, on_empty_ledger = entry(), entry()
    MemoryMetabolism().decay(deque([on_wall]), now=B0)
    MemoryMetabolism(clock=VesselClock(wall_fn=_Wall(B0))).decay(deque([on_empty_ledger]), now=B0)
    expected = round(math.exp(-1800.0 * math.log(2) / 3600.0), 6)
    assert on_wall.metadata["_decay_score"] == on_empty_ledger.metadata["_decay_score"] == expected


async def test_a_startup_double_without_a_clock_starts_cognition_on_wall_time() -> None:
    runtime = SimpleNamespace(registry=SimpleNamespace(all=lambda: []), ontology=None)  # no vessel_clock attribute
    await finalize_module._start_working_memory_cognition(runtime=runtime, config=_on())
    cognition = runtime.working_memory_cognition
    assert cognition is not None
    await asyncio.wait_for(cognition.stop(), timeout=2)
```

**P-TR-1** (`PROGRESS.md`): directly under the title line (once).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**AD-1375 S1 (2026-12-10), #1932, built from #2116 Part B -- after a stasis a restored conclusion stays visible, recall recency and AD-873 strength do not count the stop, AD-541c practice is not brought forward, and AD-670 keeps restored entries.**
- **Readers.** `vessel_clock.active_age` converts a stored wall timestamp to vessel-active age when an age is computed; nothing stored changes. Converted: the 30-minute sibling-conclusion window (B1; the restored working memory keeps its clock), the recency of `recall_weighted`, `recall_by_anchor_scored` and the AD-873 rerank (B3), the AD-873 strength age (B4), AD-541c due practice (B6: the interval from the last practice) and AD-670 decay (B2, opt-in). With the AD-590 floor a stasis could drop a marginal pre-stasis episode from recall; it no longer can.
- **Kept on wall time.** Every age label, the crew member's birth age and its orientation windows (B7, B8), and AD-574's in-run review schedule (B5).
- **Census.** `docs/development/stasis-census.md` classifies every line three recorded patterns find under `src/probos`; a test fails when a file's lines and rows differ. Follow-ups recorded on #2116 (B10 AD-1030 recency, B11 AD-482d lesson decay, B12 a reconsolidation docstring); the service-state census is AD-1375 S2. B9 (an archive notice) waits on the Captain's #1927 decision.
- **Guard.** `tests/test_ad1375_s1a_conclusions_and_census.py`, `tests/test_ad1375_s1b_recall_and_practice.py`, `tests/test_ad1375_s1c_metabolism.py` (16 tests, 18 cases; startup, the dreaming phase and the restore-to-cycle seam with a real clock). Contract `prompts/ad-1375-s1-memory-age-readers.md`. #1932 stays open for S2 and the Ship Trial.
```

**P-TR-2** (`DECISIONS.md`): directly under the Era V heading (once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### AD-1375 S1 -- memory ages leave out a recorded stasis at every reader the census marks; labels and calendar ages stay wall time (2026-12-10, #1932)

- **One conversion.** `substrate/vessel_clock.active_age(clock, since_wall, now_wall)`: the wall difference without a clock, `to_active(now) - to_active(since)` with one, equal to the wall difference with an empty ledger, not clamped. Stored timestamps are unchanged. Rejected: a stored vessel-active time per row (a schema change on three stores), a per-agent stasis offset (a second record of the ledger), a setting (BF-1018 settled the meaning; revert is the rollback).
- **Delivery.** `AgentWorkingMemory(clock=)`, given by `from_dict` (only the restore crosses a stasis); `EpisodicMemory.set_vessel_clock` at Phase 4 (the memory exists before the clock), with a class default of None for `__new__`-built doubles; `RetrievalPracticeEngine(clock=)` through `init_dreaming`; `MemoryMetabolism(clock=)` through `build_working_memory_cognition`, which `finalize` gives `getattr(runtime, "vessel_clock", None)` as it reads the ontology.
- **Due practice.** Due when the vessel-active time since `last_practiced` reaches `next_due - last_practiced`; a row with no practice time keeps its wall due time.
- **Wall time kept.** Age labels (a conclusion shown after a stasis carries its calendar age), birth ages and the orientation and newcomer windows (one calendar definition, read beside the stasis record), AD-574's in-run schedule.
- **No migration.** AD-873's sweep recomputes strength from the baseline, so its next pass rewrites the strength of each episode it visits: the first 500 in collection order (`sweep_episode_decay`, `offset=0`, AD-873's bound, unchanged here). An episode outside that page keeps its stored strength; the one reader of a stored strength is the AD-873 rerank, off by default (`memory.recall_rerank_enabled`). Recorded on #2116 Part AH.
- **Census.** `docs/development/stasis-census.md`, memory ages only; the service-state half of decision item 1 is S2. B9 (a per-agent archive notice) is not decided here.
- **Reversal.** Revert the three commits; nothing stored changed.
```

## 7. Tests

| # | Test | On the base |
|---|---|---|
| T1 | `test_active_age_is_the_wall_difference_without_a_clock_or_a_stasis_and_leaves_out_a_recorded_stasis` | Fails: ImportError (`active_age`). |
| T2 | `test_a_conclusion_restored_after_a_stasis_is_shown_until_thirty_active_minutes_pass` | Fails: ImportError. Measured logic: conclusion hidden (#2116 B1 run). |
| T3 | `test_the_census_records_its_search_verbatim` | Fails: no document. |
| T4 | `test_every_wall_age_line_under_src_probos_has_a_census_row_and_every_row_a_line` | Fails: no document. |
| T5 | `test_startup_hands_episodic_memory_the_runtime_clock` (startup seam) | Fails: recency 0.632. |
| T6 | `test_recall_recency_leaves_out_a_recorded_stasis[recall_weighted]`, `[recall_by_anchor_scored]` | Fails: no `set_vessel_clock`. |
| T7 | `test_the_composite_rerank_measures_recency_in_vessel_active_time` | Fails: no setter. |
| T8 | `test_the_strength_sweep_ages_an_episode_in_vessel_active_time` | Fails: no setter. |
| T9 | `test_a_hand_built_episodic_memory_reads_wall_time` | Passes (guards the class default). |
| T10 | `test_the_mock_episodic_memory_takes_the_clock_startup_hands_it` | Fails: AttributeError. |
| T11 | `test_a_practice_scheduled_before_a_stasis_comes_due_after_its_interval_of_active_time` (dreaming seam) | Fails: TypeError (`vessel_clock`). |
| T12 | `test_a_schedule_with_no_recorded_practice_keeps_its_wall_due_time` | Fails: TypeError (`clock`). |
| T13 | `test_the_runtime_hands_its_clock_to_the_dreaming_phase` | Fails: no keyword. |
| T14 | `test_a_restored_memory_keeps_its_entries_through_the_first_cycle_after_a_stasis[vessel-clock]`, `[wall-premise]` (restore->cycle seam) | `[vessel-clock]` fails (forgotten 3); `[wall-premise]` passes. |
| T15 | `test_the_decay_score_is_unchanged_without_a_clock_and_with_an_empty_ledger` | Fails: TypeError (`clock`). |
| T16 | `test_a_startup_double_without_a_clock_starts_cognition_on_wall_time` | Passes (guards D2's getattr). |

The "On the base" column is a reading, not a run: the orchestrator measures it.

## 8. Mutation table

| M | Mutant | Killed by |
|---|---|---|
| M1 | `active_age` ignores the clock | T1, T2, T6, T11, T14 |
| M2 | `active_age` clamps at 0 | T1 |
| M3 | `AgentWorkingMemory.__init__` stores `None` | T2 |
| M4 | `from_dict` builds `cls()` | T2 |
| M5 | `get_active_conclusions` reads wall time | T2, T4 |
| M6 | `<` -> `<=` there | T2 |
| M7 | conclusion label on `active_age` | T2 (`72.1h`), T4 |
| M8 | a tripwire row deleted | T4 |
| M9 | a pattern edited in the doc only | T3 |
| M10 | `set_vessel_clock` call removed from `cognitive_services` | T5 |
| M11 | class default `_vessel_clock` removed | T9 |
| M12 | `recall_weighted` back on wall | T5, T6[recall_weighted] |
| M13 | `recall_by_anchor_scored` back on wall | T6[recall_by_anchor_scored] |
| M14 | composite ignores `clock` | T7 |
| M15 | call site omits `clock=` | T7 |
| M16 | sweep back on wall | T8 |
| M17 | `MockEpisodicMemory.set_vessel_clock` removed | T10 |
| M18 | `_schedule_due` ignores clock | T11 |
| M19 | `last_practiced <= 0` guard removed | T12 |
| M20 | `>=` -> `>` in `_schedule_due` | T11 |
| M21 | `init_dreaming` omits `clock=` | T11 |
| M22 | runtime omits `vessel_clock=` | T13 |
| M23 | `decay` back on wall | T14[vessel-clock] |
| M24 | `_build_metabolism` omits `clock` | T14[vessel-clock] |
| M25 | `build_working_memory_cognition` passes no clock | T14[vessel-clock] |
| M26 | `finalize` passes no clock | T14[vessel-clock] |
| M27 | `finalize` reads `runtime.vessel_clock` directly | T16; `test_ad1270a_startup_receipts.py:192` |

## 9. Focused check and process facts

Run at the repo default workers; rerun any failing file at `-n 0` (triage rule):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest -q tests/test_ad1375_s1a_conclusions_and_census.py tests/test_ad1375_s1b_recall_and_practice.py tests/test_ad1375_s1c_metabolism.py tests/test_agent_working_memory.py tests/test_ad669_conclusion_sharing.py tests/test_ad645_phase3_metacognitive.py tests/test_ad568d_cognitive_proprioception.py tests/test_bf125_working_memory_desync.py tests/test_bf127_crew_only_wm_persistence.py tests/test_bf1018_vessel_clock.py tests/test_bf1041_unclean_stop.py tests/test_bf1033_stasis_record_one_instant.py tests/test_ad670_memory_metabolism.py tests/test_ad1270_working_memory_cognition.py tests/test_ad1270a_startup_receipts.py tests/test_bf926_config_readers.py tests/test_ad541c_retrieval_practice.py tests/test_ad1326_startup_wiring.py tests/test_ad1326_dreaming_challenger.py tests/test_bf941_cold_start_detector.py tests/test_bf932_d1_dream_yields.py tests/test_ad873_episode_decay.py tests/test_ad979f_remember_know_affect.py tests/test_ad1037_affect_capture.py tests/test_ad590_composite_score_floor.py tests/test_ad591_quality_aware_budget.py tests/test_ad584c_scoring_rebalance.py tests/test_ad584_recall_qa_fix.py tests/test_ad598_importance_scoring.py tests/test_ad603_anchor_recall_composite_scoring.py tests/test_ad604_spreading_activation.py tests/test_ad605_enhanced_embedding.py tests/test_ad606_think_in_memory.py tests/test_ad600_transactive_memory.py tests/test_ad608_retroactive_evolution.py tests/test_ad579b_temporal_validity.py tests/test_ad567b_anchor_recall.py tests/test_ad567c_anchor_quality.py tests/test_ad567d_dream_provenance.py tests/test_ad541b_reconsolidation.py tests/test_ad988_retrieval_reason.py tests/test_bf155_temporal_merge.py tests/test_bf630_keyword_search_nl.py tests/test_bf902_fts_reconciliation.py tests/test_bf938_ad607_binding.py tests/test_bf938_ad607_recall_gate.py tests/test_bf984_recall_gate_coverage.py tests/test_bf989_guided_reminiscence_recall.py tests/test_ad1293_turn_record_reaches_episode.py tests/test_ad1340_s1_eviction.py tests/test_ad1340_s1_erasure.py tests/test_ad1340_s2a_lookup_route.py tests/test_combo_a_ad655_contrastive.py tests/test_episodic.py tests/test_episode_clustering.py tests/test_procedure_store.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1256_store_registry.py
```

58 files. They were built from a grep of `tests/` for every changed symbol (A15), the `__new__` doubles (A5), the `init_cognitive_services` callers, and the architecture and store checks. `tests/test_ad1270f_shutdown_grace.py` is not needed: no new module imports the `runtime` fixture.

Stage with explicit paths only, never `git add -A`. Pre-commit deletion check applies.

## 10. Review properties (for the Diff Reviewer)

1. Without a clock, every converted reader computes the base expression's value. The clamps at `episodic.py:2687` and `:3454` and the `168.0 * 4` fallback are unchanged.
2. With a clock and an empty ledger, the values are identical (`active_age` is exact).
3. No timestamp writer, schema, config field or event changes.
4. Every label in D3 still reads wall time.
5. At each commit, the census rows equal the pattern matches, file by file (T4).
6. Every object reaching `cognitive_services`' `if episodic_memory:` implements `set_vessel_clock` (A4).
7. `__new__`-built `EpisodicMemory` doubles read `None` (class default).
8. New imports point to `substrate` only (downward).
9. The clock reaches each reader by constructor or setter; the one `getattr` is D2's.
10. The `_schedule_due` rule is D4's.

## 11. What This Does NOT Change

- Display labels, birth ages and the orientation windows (B7, B8).
- AD-574 (B5).
- AD-1030 and AD-482d (B10, B11).
- Any archive notice or restore (B9).
- The S2 service-state census.
- `config/system.yaml`.
- The AD-573 freeze and restore rules.
- `VesselClock` itself, apart from the new module function.
- Stasis history in orientation (the #1932 comment).

## 12. Tracking

- PROGRESS.md and DECISIONS.md: P-TR-1 and P-TR-2.
- #2116 Part B: tick B1, B2, B3, B4, B6; tick B5, B7, B8 as census-only (no code); keep B9 open (Captain); add B10, B11, B12 as text.
- #1932: S1 shipped; item 2 answered; S2 and the Ship Trial remain open.

## 13. Acceptance Criteria

- All 18 cases pass; every mutant in section 8 is killed as named.
- The focused set passes.
- T4 is green at each of the three commits.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-09, main `9730e673`)

```
vessel_clock.py:105 class VesselClock; :150-156 to_active; :163-165 active_now; :167-170 active_elapsed; :323-332 _write_mark tail
agent_working_memory.py:26 salience import; :31 VesselClock (TYPE_CHECKING); :50-51 age_seconds; :260; :314-317 ctor tail; :669-681; :703; :777 :786 :794 :803; :809; :977 background count; :994-1013 from_dict; :1010 wm = cls()
cognitive_agent.py:1501 AgentWorkingMemory(); :7805 render_conclusions; :8032 get_active_conclusions; :939; :9295; :10838; :10894; :12347
episodic.py:63-66; :1396-1398; :1507-1509; :2313-2315 schedule_review; :2613-2703 sweep (:2687); :3424-3455 composite; :3559 rerank; :3613-3615; :3926-3927; :4861/:4883 0.15 recency; :5043-5045; :5104-5105 floor; :5262-5263 enumeration needs a filter
episodic_mock.py:72-74; :80 set_erasure_sidecar_paths
cognitive_services.py:45-54 wire_erasure; :240 vessel_clock param; :341-351; :352-365
runtime.py:1610; :3077-3083; :3298-3322 init_dreaming call
startup/dreaming.py:37-63 signature; :124-141 RetrievalPracticeEngine(...)
retrieval_practice.py:22-25; :32-46 RetrievalSchedule; :86-114; :207-246 select; :292-336 update_schedule
reconsolidation.py:7-8; :46; :48-88
memory_metabolism.py:18-20; :46-68; :70-79; :102; :139; :195-201
working_memory_cognition.py:35-40; :195-226; :235-249
finalize.py:1215-1253 (:1227 getattr ontology; :1238-1243 build call); :6758-6801
orientation.py:280-285; :546-562 | proactive.py:1992-2011, :2219, :2268, :3433
config.py:983 recall_rerank_enabled False | config_models/cognition.py:36 salience_scoring False; :117; :338
config/system.yaml:178-180 floors; :238; :1953-1955; :2372-2373
DECISIONS.md:11 Era V heading; :239-247 BF-1018 | PROGRESS.md:1 title
scripts/check_architecture_principles.py:187-188 (500 lines / 15 methods); architecture-baseline.yaml:356-361 AgentWorkingMemory, :553-558 EpisodicMemory (lines+methods)
tests: test_ad590_composite_score_floor.py:67-74; test_ad1270_working_memory_cognition.py:111-113, :611-641; test_ad1270a_startup_receipts.py:192, :207; test_bf1018_vessel_clock.py:446-481, :484-531; test_ad1326_startup_wiring.py:24-74; pyproject.toml:181 asyncio_mode auto
Census pattern hits at base: 41 + 8 + 2 lines = 51 (per-file counts as the S1a table plus awm:679)
```

## 15. Absence Verified (2026-12-09)

- **A1.** CLAIM: conclusions are read only at `awm:691`, `:809` and `cognitive_agent.py:7805`, `:8032`. RUN: Grep `render_conclusions|get_active_conclusions` over `src`. FOUND: exactly those plus the two definitions. HOLDS.
- **A2.** CLAIM: `agent_age_seconds` has one reader. RUN: Grep `agent_age_seconds|_birth_timestamp` over `src/probos`. FOUND: `orientation.py:47`, `:305`, `:551`; `proactive.py:2006`; the birth readers. HOLDS.
- **A3.** CLAIM: the reconsolidation schedule is filled in-run. RUN: Grep `schedule_review\(`. FOUND: `episodic.py:2315` and the definition. HOLDS.
- **A4.** CLAIM: no test fake reaches Phase 4 without the setter. RUN: Grep `def set_erasure_sidecar_paths|set_erasure_sidecar_paths\s*=` over `tests` -> none; over `src` -> `episodic.py:1656`, `episodic_mock.py:80`. HOLDS. (MagicMock accepts the call.)
- **A5.** CLAIM: hand-built doubles exist, and each needs only the class default. RUN: Grep `(AgentWorkingMemory|RetrievalPracticeEngine|MemoryMetabolism|EpisodicMemory)\.__new__` over `tests`. FOUND at the base: 12 files; 11 build `EpisodicMemory.__new__(EpisodicMemory)` (section 9) and 1 builds `MockEpisodicMemory.__new__(MockEpisodicMemory)` (`test_episodic.py:262`, matched by the unanchored suffix); none of the other three classes. After S1b: 13 files, the twelfth real one T9 (`test_ad1375_s1b_recall_and_practice.py`). HOLDS: the real doubles read the class default `_vessel_clock = None`; `MockEpisodicMemory` stores a clock and never reads it (its `set_vessel_clock`, section 6).
- **A6.** CLAIM: stored strength has one reader. RUN: Grep `\.strength\b|"strength"` over `src/probos`. FOUND: `episodic.py:2691`, `:3449-3451`, `:4498`, `:4657`; `config.py:986`; `procedure_challenger.py:653` (a different field). HOLDS.
- **A7.** CLAIM: nothing monkeypatches `init_dreaming`. RUN: Grep for its patch forms over `tests`. FOUND: comments only (`test_ad1324_srp_layout.py:22`, `test_bf941_cold_start_detector.py:200`). HOLDS.
- **A8.** CLAIM: three startup doubles lack `vessel_clock`. RUN: Grep `_start_working_memory_cognition` over `tests`. FOUND: `test_ad1270_working_memory_cognition.py` (`_runtime` :113), `test_ad1270a_startup_receipts.py:192`, `:207`. HOLDS (reason for D2's `getattr`).
- **A9.** CLAIM: production builds working memory one way. RUN: Grep `AgentWorkingMemory\(` over `src/probos`. FOUND: `cognitive_agent.py:1501`. HOLDS.
- **A10.** CLAIM: `vessel_clock` consumers are the A rows. RUN: Grep `vessel_clock|VesselClock|active_elapsed|wall_cutoff|active_now|to_active\(` over `src/probos`. FOUND: the files listed in the census's clock table plus wiring. HOLDS.
- **A11.** CLAIM: the rerank and AD-1030 readers are off by default. RUN: Grep `recall_rerank|salience_scoring|cognition_enabled` over `config/system.yaml`. FOUND: `cognition_enabled` only in comments; no rerank or salience key. HOLDS.
- **A12.** CLAIM: `init_cognitive_services` test callers pass a real memory or None. RUN: Grep `init_cognitive_services\(` then `episodic_memory=` in those 6 files. HOLDS.
- **A13.** CLAIM: no test scans `docs/development` generically. RUN: Grep `rglob\("\*\.md"\)|Path\("docs"\)` over `tests`. FOUND: fixed-path readers only. HOLDS.
- **A14.** CLAIM: composite callers are positional, one in src. RUN: Grep `_composite_recall_score`. FOUND: `episodic.py:3613`; tests in 3 files, 4 positional arguments. HOLDS.
- **A15.** The focused set: Grep over `tests` for `get_active_conclusions|render_conclusions|MemoryMetabolism\(|_build_metabolism|build_working_memory_cognition|select_episodes_for_practice|RetrievalPracticeEngine\(|sweep_episode_decay|_composite_recall_score|recall_weighted\(|recall_by_anchor_scored\(|set_activation_tracker|init_dreaming\(|AgentWorkingMemory\.from_dict|_start_working_memory_cognition` gave 44 files, plus A5 and the `init_cognitive_services` callers.

## 16. Check again at build time

- Before commit 1, run the three patterns with Grep over `src/probos` (`*.py`). Per-file counts must equal the S1a table: 50 lines, `agent_working_memory.py` 8.
- After commit 2: 45 lines, with no `episodic.py` or `retrieval_practice.py` rows.
- After commit 3: 44 lines, `memory_metabolism.py` 1.
- A mismatch is a contract defect: report it rather than editing rows freely.
- The trackers' anchors must each occur once on the merged base.

## 17. Live check (the Captain's, after deploy and restart)

- **S1a.**
  1. Stop for 45-60 minutes.
  2. On resume, check the log for `BF-1018: vessel-active clock recorded a stasis of` and `AD-573: Restored working memory for N agents`.
  3. In the next direct-message turn's request (thread API, `tool_trace_ref` attachment) for an agent that concluded a thread within 30 active minutes before the stop, look for the `--- Sibling Thread Conclusions ---` block with its "(N.Nh ago)" label. Before this change it was absent.
- **S1b.**
  1. Before the stop, count rows in `retrieval_practice.db` whose `next_due` falls inside the planned stop.
  2. After resume, the first full dream's `AD-541c Step 11` line does not practise them. Their `last_practiced` is unchanged.
  - Recall recency has no log line; the Ship Trial covers it.
- **S1c.** Not live: `cognition_enabled` is off.
- **Crew-facing text:** none changes, and the crew is told nothing.

## 18. Prior Art and Blind Spots

- **Prior art:** BF-1018's decision (option (c), `DECISIONS.md:241`) and its ledger. This slice applies a settled design with no new mechanism, so no external search was spent. The design analogue is a monotonic clock that excludes suspend.
- **Blind spot 1:** the AD-590 floor makes B3 a recall-removal reader.
- **Blind spot 2:** 11 test files at the base build `EpisodicMemory` with `__new__` (class default added; A5).
- **Blind spot 3:** `MockEpisodicMemory` reaches Phase 4 (setter added).
- **Blind spot 4:** a conclusion shown after a stasis is calendar-old; its label says so.
- **Blind spot 5:** existing retrieval rows convert at read. Stases before the ledger count as active (BF-1018 limit), and a host suspend counts as active.
- **Blind spot 6:** the census patterns cannot see ages under other names (recorded limit).
- **Considered, deferred:** the AD-1030 and AD-482d readers (B10, B11), the reconsolidation docstring (B12), and B9 (the Captain's).
