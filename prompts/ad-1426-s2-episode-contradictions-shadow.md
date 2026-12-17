# AD-1426 S2 (#2074): armed, each AD-403 contradiction a dream finds links the older episode to the newer one and is written to the belief shadow ledger

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 2: review round 1, findings 1 and 2)
**Status:** Revision 2, ready to apply; a candidate built from Revision 1 takes the Delta for the Builder at the end. **Owning issue:** #2074 (AD-1426), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2074`; S3 and S4 remain, so the issue stays open after this PR (section 12).
**Base:** origin/main `ccf2eafed2f1571c6c5ce28c1b35b33cd9ca9752` (2026-12-17). Every line anchor below is from that tree. The orchestrator re-verifies every SEARCH at the real base before applying (the HXI lane may move `src/probos/event_registry/` and `ui/`; this slice touches neither).
**Number:** AD-1426, the Captain's allocation in the title of #2074. No new number; `scripts/ad_ceiling.py` was not run (nothing is allocated).
**Kind and severity:** new capability, shadow-first. With `belief_revision.enabled` off (the default) the dream runs no new step. Armed, it writes one metadata key on episodes (`contradicted_by_json`) and ledger rows; it changes no confidence, recall score or trust value (section 3 states the conditions once).
**License posture:** no new dependency; all code is ProbOS's own.
**Dependencies:** S1 (merged, PR #2179, merge commit `81febddf`).
**Measured size** (oracle, Revision 2): 155 lines added and 23 removed in 8 source files and 2 data files; 1 line changed in the regenerated `docs/development/config-reference.md`; 2 lines changed in the regenerated `docs/development/config-facade-baseline.yaml`; 529 lines in the one new test file; 11 tracker lines, plus the ledger pair. 687 lines added before the trackers, 698 with them: 87 over the 600-line guide. The excess is the review round 1 repair: 17 source lines (the loop's turn, the true startup line and three docstrings) and 70 test lines (C17, C18, C14's log assertion and their stand-ins). Revision 1 was 600 and 611.
**Estimated tests:** 18 functions, 26 collected cases, in one new file; none removed; no other file's count changes.
**Line endings:** every edited tracked file is `i/lf w/crlf` (`git ls-files --eol`, 13 files listed in section 16). Match after normalising. All new text is ASCII.
**Scope:** S2 only: the AD-403 trigger and the episode link. One Builder milestone, one review round per the orchestrator's rules, one gate.

## 0. What S1 decided, cited and not re-decided

From `prompts/ad-1426-s1-belief-shadow-ledger.md`, section 1 ("S2 to S4, named so S1 carries their inputs"), and the merged code:

| S1 decision | Where it lives now |
|---|---|
| S2 uses `TRIGGER_AD403_CONTRADICTION`, `BeliefShadowRow`, `BeliefShadowStore.append`, `runtime.belief_shadow` | `belief_shadow_store.py:39`, `:75-103`, `:196-221`; `runtime.py:3149` |
| The schema already admits `ad403_episode_contradiction`, so no migration | `belief_shadow_store.py:47-49` |
| Pair identity is `Contradiction.id` = `contradiction:{older}:{newer}`; one pair may yield one `Contradiction` per shared `(intent, agent)`; one row and one link per distinct id | `contradiction_detector.py:32-34`, `:100-123` |
| The older episode is the contradicted one | `contradiction_detector.py:1-6` |
| The link is metadata-only through `update_episode_metadata`; `contradicted_by` is not in `compute_episode_hash` | `episodic.py:2494-2523`, `:1094-1105` |
| Recall does not read `contradicted_by`; the confidence weight reads `episode.confidence`, which S2 never writes; S2 pins recall order and scores before and after a link | `episodic.py:3470-3472`; section 17 A1, A2 |
| The link is written under the same flag, because it is a link, not a weight | S1 section 1, S2 bullet |
| The recorder raises no `Exception`; a failure is a warning | `belief_shadow.py:79-84` |
| Holder of an episode row is an agent id | `belief_shadow_store.py:79-82` |

**One S1 plan is changed here, with the reason.** S1's slice row put the hook in `DreamAdapter.on_contradictions` (returning the recorder's coroutine, awaited by the engine). That leaves a window: the dream scheduler starts inside `init_dreaming` (`startup/dreaming.py:211-217`, called at `runtime.py:3307`), while the adapter is built only in `finalize_startup` (`finalize.py:6587`, called at `runtime.py:3786`, assigned at `runtime.py:3793`), and the runtime's callback returns None until then (`runtime.py:3316`). A dream in that window would record nothing. The recorder is built earlier (`runtime.py:3149`), so S2 hands it to the `DreamingEngine` constructor through `init_dreaming`: the engine holds it before its scheduler starts, by construction, and case C13 proves it on the real startup function. `DreamAdapter` is not edited, so its AD-403 log line is unchanged. S1's Review finding 3 (`belief_shadow.py:65` before the `try`) is unaffected: S2 adds no caller of `record_divergence`.

## 1. Interface (named first)

| Item | Value |
|---|---|
| Episode link | `EpisodicMemory.link_contradiction(older_id: str, newer_id: str) -> bool` (new, `cognitive/episodic.py`, after `update_episode_metadata`) |
| Recorder | `BeliefShadowRecorder.record_episode_contradictions(contradictions: Sequence[Contradiction], *, episodic_memory: EpisodicMemory) -> int` (new); `_episode_row` (private); module function `_finite(value) -> float \| None` |
| Constants | `HOOK_MARK_CONTRADICTED = "episode.mark_contradicted"`, `TARGET_EPISODE = "episode"`, `_LINKS_PER_YIELD = 4` (`cognitive/belief_shadow.py`; the last is the recorder's BF-932 `LoopYield` budget, Revision 2) |
| Engine | `DreamingEngine(..., belief_shadow: BeliefShadowRecorder \| None = None)`; class default `_belief_shadow = None`; Step 3.5 awaits the recorder when `contradictions` is non-empty and the recorder is not None |
| Startup | `init_dreaming(..., belief_shadow: BeliefShadowRecorder \| None = None)` passes it to `DreamingEngine(...)`; `ProbOSRuntime.start` passes `belief_shadow=self.belief_shadow` |
| Settings | none new. The description of `belief_revision.enabled` now names the S2 effect; the config reference is regenerated |
| Store | none new. The `cognitive.belief-shadow` declaration's title and retention note name the AD-403 row |

**The AD-403 row** (one per link written):

| Column | Value |
|---|---|
| `recorded_wall` | the recorder's wall time |
| `trigger_kind` | `ad403_episode_contradiction` |
| `hook` | `episode.mark_contradicted` |
| `target_kind`, `target_id` | `episode`, the older episode id |
| `holder` | the smallest agent id among the pair's `Contradiction`s |
| `confidence_before`, `confidence_would_be`, `would_auto_supersede` | NULL (no tracker computes a figure for an episode link) |
| `evidence_ids` | JSON list: the newer episode id |
| `detail` | JSON object: `keys` (each distinct `[intent, agent_id, older_outcome, newer_outcome]`, sorted) and `similarity` (a finite float, or null). No episode text |

## 2. Problem

| Item | Evidence (main `ccf2eafe`) | Defect |
|---|---|---|
| The AD-403 result reaches a log line only | `dreaming.py:523-530` calls the callback; `dream_adapter.py:301-311` logs each contradiction | A detected contradiction leaves no record on the episode and none in the ledger |
| `contradicted_by` is persisted and never written by a producer | `types.py:721`, `:806-816`; `episodic.py:4499`, `:4637-4643`, `:4713`; section 17 A1 | The AD-871 field exists with no writer in `src` |
| The one AD-403 producer | `dreaming.py:524` is the only call of `detect_contradictions(` in `src` (section 17 A3) | One call site to instrument |

## 3. Solution (the decision; the conditions are stated here and in the docstrings only)

- **Link.** `link_contradiction(older_id, newer_id)` returns False, writing nothing, when either id is not a non-empty `str`, the ids are equal, `get_by_ids([older_id])` returns no episode, or `mark_contradicted` returns the same episode (the id is already present). Otherwise it writes the one key `contradicted_by_json` through `update_episode_metadata` and returns what that returns. It never passes a document, so nothing is re-embedded. Writing a link twice writes it once (the second call reads it back and returns False).
- **Recorder.** `record_episode_contradictions` skips a `Contradiction` whose two ids are not two different non-empty strings, groups the rest by `Contradiction.id` in the given order, calls `link_contradiction` once per group, and appends one row per call that returned True, all in one `append`. A pair already linked or not found gives no row. It raises no `Exception`: a failure is a warning and gives 0. After every `_LINKS_PER_YIELD`-th link (4) it awaits `asyncio.sleep(0)` (BF-932's `LoopYield`), between two links and never inside one, so each link's read and write stay together and the event loop gets a turn (section 16, "Event-loop gap"). A link written before a failure, before an `append` that fails (it logs and returns 0), or before a cancellation at that `await` (`CancelledError` is not an `Exception`, so it propagates) stays without its row, and a later dream does not record it again because the link is then present.
- **Engine.** Step 3.5 keeps the callback exactly as it is and then, when `contradictions` is non-empty and `self._belief_shadow is not None`, awaits the recorder. `_belief_shadow` is None by default and when startup passes None: `belief_revision.enabled` off, or the ledger refused to start (`build_belief_shadow`, `belief_shadow.py:114-119`).
- **Wiring.** `ProbOSRuntime.start` builds the recorder (`runtime.py:3149`) before it calls `init_dreaming` (`:3307`); `init_dreaming` passes it to the `DreamingEngine` constructor (`startup/dreaming.py:178-208`) before the scheduler starts (`:217`).
- **Trust.** No new code calls a trust method. The engine's own trust writes are the consolidation's (`dreaming.py:2759`, `:2780`), unchanged. Case C10 runs a real dream with a real `TrustNetwork` and asserts the raw scores and the event count do not move; mutant D2 adds a trust write beside the recorder call and C10 must kill it.
- **Inputs (rule e).** A NaN, an infinity, an integer too large for a float, a non-number or None as `similarity` is stored as null (`_finite`). An empty list writes nothing and links nothing. An empty, equal or non-`str` id is skipped by the recorder and refused by the link. A 100,000-character id reaches one read and is not found. A 10,000-character intent is stored whole in `detail`.

Heavier designs rejected:
- **S1's hook in `DreamAdapter`**: section 0.
- **A separate flag for the link**: the link changes no weight, and one flag keeps one trial; S1 decided it.
- **One row per detection**: a pair stays in the dream's 50-episode window (`config_models/cognition.py:102`) for many dreams, and a repeat changes nothing; one row per link written is one row per change.
- **One batched read for all pairs**: S1 set the per-pair API, and the cost is linear (case C3 counts it at 6 and 24 pairs). A default 50-episode window can give 625 pairs (about 6 s of synchronous ChromaDB work, section 16); the loop's turn every 4 links keeps that from holding the event loop, at no measured cost in time.
- **A thread for the ChromaDB calls** (`asyncio.to_thread`, which `episodic.py` uses for its paged migration reads and writes, `:404`, `:575`, `:965`, `:2652`): it would free the loop for the whole call, but each link's read and write would then run on worker threads beside the loop's own calls on the same collection, a change to `get_by_ids` and `update_episode_metadata` that S2 does not need. BF-932's count-based turn (`episodic.py:2684`, `dreaming.py:974-975`) keeps every call on the loop.
- **A recorder read of the older episode's confidence for `confidence_before`**: no hook computes a figure for a link; the trial can read the episode by id.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2074.`. Subjects follow `#2074: <text> (Refs #2074)` (S1 Revision 2, finding 4) and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for the AD-403 episode link in the belief shadow ledger`. Path: `prompts/ad-1426-s2-episode-contradictions-shadow.md`.
2. **Apply** sections 6 and 7, then run section 8.
3. **Review** (section 11).
4. **Commits.**
   - **Code.** Text: `Armed, each contradiction a dream finds links the older episode to the newer and is written to the belief shadow ledger`. Paths (13):
     - `src/probos/cognitive/episodic.py`
     - `src/probos/cognitive/belief_shadow.py`
     - `src/probos/cognitive/belief_shadow_store.py`
     - `src/probos/cognitive/dreaming.py`
     - `src/probos/startup/dreaming.py`
     - `src/probos/runtime.py`
     - `src/probos/config_models/knowledge.py`
     - `src/probos/cognitive/storage_declarations.py`
     - `tests/test_ad1426_s2_episode_contradictions.py` (new)
     - `tests/fixtures/ad1346_store_census.py`
     - `docs/development/config-profiles.yaml`
     - `docs/development/config-reference.md` (regenerated: `python -P scripts/gen_config_reference.py`)
     - `docs/development/config-facade-baseline.yaml` (regenerated: `python -P scripts/check_config_facade.py --update-baseline`; Revision 1)
   - **Trackers.** Text: `Trackers: the AD-403 episode link in the belief shadow ledger`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any status word `scripts/gen_ad_ledger.py:126-132` matches, in any case. New source and test text avoids the three substrings too: the new test file uses no pytest decorator whose name holds them, no `caplog` annotation that does, and does not name the engine's existing callback attribute.

## 5. Application: may and may not

- **May:** apply the blocks of sections 6 and 7; run the focused command, the preflight, the config-reference regeneration, `check_config_facade.py --update-baseline` then `--check`, the mutation campaign, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `config/system.yaml`, `dream_adapter.py`, `contradiction_detector.py`, `types.py`, `proactive.py`, `startup/finalize.py`, `ward_room/`, `social_verification.py`, `tools/`, `ui/`, `src/probos/event_registry/`, or any file not in section 4; arm the flag in any tracked config; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising;
  - a focused test red outside the new file;
  - a red preflight check; a config facade `--check` that fails after `--update-baseline`; or an `--update-baseline` diff other than exactly two `schema_sha256` lines: `config-facade-baseline.yaml:827` (`BeliefRevisionConfig`, `3299d9497caa9069ee1bee1473e4950ff7c5dbf2892510c1d747c9b7dc2419e3` -> `4ff2e74577bd65372b947e3834c1ee035cea669d7e529fbf3efaa0d09c4817ec`) and `:3489` (`SystemConfig`, `76f0e4b41b866df580482bdc1f4d49767e989b5cf620afdb6550e7adb4aa1818` -> `f9a38f623314026bbbdc55570cd9075dd9565bc90b8fb17ea9ad743ec6b868c8`). The digest is of `model_json_schema` (`scripts/check_config_facade.py:976-981`), which holds each field's description, so P-C1 moves it (Revision 1);
  - `BeliefShadowRecorder` with more than 5 methods;
  - C10, C11, C12 or C14 red for a reason outside Step 3.5 and the wiring (for example a dream step or a runtime boot failing on a real `EpisodicMemory` or on `SystemConfig()`): report the line, do not loosen the assertion;
  - C4's two recall snapshots differing before the link is written (a time source the frozen clock does not cover);
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: the episode link (`src/probos/cognitive/episodic.py`)

**P-E1, the import.** SEARCH:

```python
    RecallScore,
    episode_is_self_contradicted,
```

REPLACE:

```python
    RecallScore,
    episode_is_self_contradicted,
    mark_contradicted,
```

**P-E2, the method** (inserted between `update_episode_metadata` and `record_recall_access_path`). SEARCH:

```python
            logger.debug(
                "AD-608: Failed to update metadata for episode %s",
                episode_id,
                exc_info=True,
            )
            return False

    async def record_recall_access_path(
```

REPLACE:

```python
            logger.debug(
                "AD-608: Failed to update metadata for episode %s",
                episode_id,
                exc_info=True,
            )
            return False

    async def link_contradiction(self, older_id: str, newer_id: str) -> bool:
        """AD-1426 S2 (#2074): append ``newer_id`` to the older episode's ``contradicted_by`` (AD-871).

        Reads the older episode with the unfiltered ``get_by_ids``, applies ``mark_contradicted`` and writes back the
        one key ``contradicted_by_json`` through ``update_episode_metadata``: no document is passed, so nothing is
        re-embedded. Returns True when this call wrote the link. Returns False, writing nothing, when either id is
        not a non-empty ``str``, the two ids are equal, ``get_by_ids`` returns no episode for ``older_id``, or the
        link is already present; otherwise returns what ``update_episode_metadata`` returns. ``get_by_ids`` returns
        [] when its ChromaDB read fails and ``update_episode_metadata`` returns False on any failure.
        """
        if not isinstance(older_id, str) or not isinstance(newer_id, str) or not older_id or not newer_id or older_id == newer_id:
            return False
        contradicted = await self.get_by_ids([older_id])
        if not contradicted:
            return False
        linked = mark_contradicted(contradicted[0], newer_id)
        if linked is contradicted[0]:
            return False
        return await self.update_episode_metadata(
            older_id, {"contradicted_by_json": json.dumps(linked.contradicted_by)},
        )

    async def record_recall_access_path(
```

`json` is imported at `episodic.py:14`.

### Section 2: the recorder (`src/probos/cognitive/belief_shadow.py`)

**P-R1, the module docstring.** SEARCH:

```python
When a check detects a contradiction, the recorder writes to the shadow ledger (``BeliefShadowStore``) the change
each existing revision hook would make, and applies nothing: no confidence, recall weight or trust value moves.
S1 records the AD-554 notebook divergence; AD-1426 S2 adds the AD-403 episode contradiction and S3 the AD-583f
observable-state mismatch, each as its own ``record_*`` method.
```

REPLACE:

```python
When a check detects a contradiction, the recorder writes to the shadow ledger (``BeliefShadowStore``) the change
an existing revision hook would make; no confidence, recall weight or trust value moves. ``record_divergence`` (S1)
records the AD-554 notebook divergence and applies nothing. ``record_episode_contradictions`` (S2) takes the AD-403
contradictions a dream finds: it writes the AD-871 ``contradicted_by`` link on the older episode
(``EpisodicMemory.link_contradiction``, a metadata key no recall score reads) and one row for each link it wrote.
S3 adds the AD-583f observable-state mismatch as its own ``record_*`` method.
```

**P-R2, the imports.** SEARCH:

```python
import logging
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.belief_shadow_store import (
    BELIEF_SHADOW_DB,
    TRIGGER_AD554_DIVERGENCE,
    BeliefShadowRow,
    BeliefShadowStore,
)

if TYPE_CHECKING:
    from probos.config import BeliefRevisionConfig
    from probos.knowledge.records_store import RecordsStore
```

REPLACE:

```python
import asyncio
import logging
import math
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.belief_shadow_store import (
    BELIEF_SHADOW_DB,
    TRIGGER_AD403_CONTRADICTION,
    TRIGGER_AD554_DIVERGENCE,
    BeliefShadowRow,
    BeliefShadowStore,
)
from probos.utils.loop_yield import LoopYield  # BF-932

if TYPE_CHECKING:
    from probos.cognitive.contradiction_detector import Contradiction
    from probos.cognitive.episodic import EpisodicMemory
    from probos.config import BeliefRevisionConfig
    from probos.knowledge.records_store import RecordsStore
```

**P-R3, the constants and `_finite`.** SEARCH:

```python
TARGET_RECORD = "record"
"""``target_kind`` of a Ship's Records path."""
```

REPLACE:

```python
TARGET_RECORD = "record"
"""``target_kind`` of a Ship's Records path."""

HOOK_MARK_CONTRADICTED = "episode.mark_contradicted"
"""The AD-871 hook an AD-403 row records (``probos.types.mark_contradicted``, written by ``link_contradiction``)."""

TARGET_EPISODE = "episode"
"""``target_kind`` of an episode id."""

# AD-1426 S2: each link is synchronous ChromaDB work (two reads and one write), so ``record_episode_contradictions``
# gives the event loop a turn after every this many links (a count, not a time; BF-932's LoopYield).
_LINKS_PER_YIELD = 4


def _finite(value: Any) -> float | None:
    """``value`` as a float when it is a finite number; None for a NaN, an infinity, an integer too large for a
    float, or a value ``float()`` refuses."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None
```

**P-R4, the two methods** (inside the class, after `_contradict_row`). SEARCH:

```python
            evidence_ids=(evidence,),
            detail=dict(detail),
        )


async def build_belief_shadow(
```

REPLACE:

```python
            evidence_ids=(evidence,),
            detail=dict(detail),
        )

    async def record_episode_contradictions(
        self, contradictions: Sequence[Contradiction], *, episodic_memory: EpisodicMemory,
    ) -> int:
        """Link and record the AD-403 contradictions of one dream (``detect_contradictions``'s result).

        A ``Contradiction`` whose two episode ids are not two different non-empty ``str`` is skipped. The rest are
        grouped by ``Contradiction.id`` in the order given (one pair of episodes gives one per shared intent and
        agent). For each group ``episodic_memory.link_contradiction(older, newer)`` is called once, and one row is
        written for each call that returned True, all in one ``append``. Returns the rows written. Raises no
        ``Exception``: a failure is logged as a warning and gives 0. After every ``_LINKS_PER_YIELD``-th link the
        loop awaits ``asyncio.sleep(0)``: between two links, never inside one. A link written before a failure,
        before an ``append`` that fails (it logs and returns 0), or before a cancellation at that ``await``
        (``CancelledError`` is not an ``Exception``, so it propagates) stays without its row.
        """
        try:
            now = self._wall_fn()
            pairs: dict[str, list[Contradiction]] = {}
            for item in contradictions:
                older, newer = item.older_episode_id, item.newer_episode_id
                if not isinstance(older, str) or not isinstance(newer, str) or not older or not newer or older == newer:
                    continue
                pairs.setdefault(item.id, []).append(item)
            rows: list[BeliefShadowRow] = []
            pacer = LoopYield(_LINKS_PER_YIELD)
            for group in pairs.values():
                first = group[0]
                if await episodic_memory.link_contradiction(first.older_episode_id, first.newer_episode_id):
                    rows.append(self._episode_row(now, group))
                if pacer.due():
                    await asyncio.sleep(0)  # between two links, never inside one
            return await self._store.append(rows)
        except Exception:
            logger.warning(
                "AD-1426: the AD-403 contradictions of this dream were not recorded in the belief shadow ledger",
                exc_info=True,
            )
            return 0

    def _episode_row(self, now: float, group: Sequence[Contradiction]) -> BeliefShadowRow:
        """One row for one pair: the older episode is the target, the newer the evidence; the holder is the smallest
        agent id of the group; ``detail`` holds each distinct (intent, agent id, older outcome, newer outcome),
        sorted, and the pair's similarity when it is a finite number. No episode text."""
        first = group[0]
        keys = sorted({(str(c.intent), str(c.agent_id), str(c.older_outcome), str(c.newer_outcome)) for c in group})
        return BeliefShadowRow(
            recorded_wall=now,
            trigger_kind=TRIGGER_AD403_CONTRADICTION,
            hook=HOOK_MARK_CONTRADICTED,
            target_kind=TARGET_EPISODE,
            target_id=first.older_episode_id,
            holder=min(str(c.agent_id) for c in group),
            confidence_before=None,
            confidence_would_be=None,
            would_auto_supersede=None,
            evidence_ids=(first.newer_episode_id,),
            detail={"keys": [list(key) for key in keys], "similarity": _finite(first.similarity)},
        )


async def build_belief_shadow(
```

`BeliefShadowRecorder` then has 5 methods (`__init__`, `record_divergence`, `_contradict_row`, `record_episode_contradictions`, `_episode_row`).

**P-R5, the startup line** (Revision 2, review finding 2: armed, a dream now writes links, so "nothing it records is applied" is untrue). SEARCH:

```python
    if not await store.start():
        return None
    logger.info("AD-1426: the belief shadow ledger records at %s; nothing it records is applied", path)
    return BeliefShadowRecorder(store=store, records_store=records_store)
```

REPLACE:

```python
    if not await store.start():
        return None
    logger.info(
        "AD-1426: the belief shadow ledger records at %s; no confidence, recall weight or trust value is changed", path,
    )
    return BeliefShadowRecorder(store=store, records_store=records_store)
```

**P-R6, the class docstring** (Revision 2, the same claim family: an AD-403 row records a link that was written, not a would-be change). SEARCH:

```python
class BeliefShadowRecorder:
    """Writes would-be changes to the shadow ledger (module docstring). Holds no trust network; changes no confidence."""

    def __init__(
```

REPLACE:

```python
class BeliefShadowRecorder:
    """Writes ledger rows and AD-403 episode links (module docstring). Holds no trust network; changes no confidence."""

    def __init__(
```

### Section 3: the ledger's docstring (`src/probos/cognitive/belief_shadow_store.py`)

**P-L1.** SEARCH:

```python
In shadow mode a detected contradiction is not applied. This store keeps, for each one, the change an existing
revision hook would have made (AD-444 ``RecordsStore.contradict_entry`` / ``confirm_entry``; AD-871
``mark_contradicted``), so a trial can show whether applying it would lower a correct minority view before
anything is applied (#2074, design point 4). One ``belief_shadow_event`` row per would-be change: when, the
```

REPLACE:

```python
In shadow mode a detected contradiction changes no confidence, recall weight or trust value. This store keeps, for
each one, the change an existing revision hook would make (AD-444 ``RecordsStore.contradict_entry`` /
``confirm_entry``) or, for an AD-403 episode pair, the AD-871 ``mark_contradicted`` link AD-1426 S2 writes (a
metadata key no recall score reads), so a trial can show whether a weight would lower a correct minority view
before any weight is applied (#2074, design point 4). One ``belief_shadow_event`` row per change: when, the
```

**P-L2, the row's docstring** (Revision 2, the claim family of review finding 2). SEARCH:

```python
@dataclass(frozen=True)
class BeliefShadowRow:
    """One would-be change, in ``_INSERT``'s column order.
```

REPLACE:

```python
@dataclass(frozen=True)
class BeliefShadowRow:
    """One recorded change (one a hook would make, or the AD-403 link S2 wrote), in ``_INSERT``'s column order.
```

### Section 4: the engine (`src/probos/cognitive/dreaming.py`)

**P-D1, the type import.** SEARCH:

```python
if TYPE_CHECKING:
    from probos.cognitive.procedure_challenger import ProcedureChallenger
```

REPLACE:

```python
if TYPE_CHECKING:
    from probos.cognitive.belief_shadow import BeliefShadowRecorder
    from probos.cognitive.procedure_challenger import ProcedureChallenger
```

**P-D2, the class default** (engines built with `__new__` in four test files reach Step 3.5; section 17 A10). SEARCH:

```python
    _continuous_promotion: Any = None  # AD-1341 S5: the Ship's Archive dream step; None, the default, runs none

    def __init__(
```

REPLACE:

```python
    _continuous_promotion: Any = None  # AD-1341 S5: the Ship's Archive dream step; None, the default, runs none
    _belief_shadow: BeliefShadowRecorder | None = None  # AD-1426 S2: an engine built with __new__ (tests) has it too

    def __init__(
```

**P-D3, the parameter.** SEARCH:

```python
        emit_event_fn: Callable[..., Any] | None = None,  # #2116 G1: the bus, for the three dream events
    ) -> None:
        self.router = router
```

REPLACE:

```python
        emit_event_fn: Callable[..., Any] | None = None,  # #2116 G1: the bus, for the three dream events
        belief_shadow: BeliefShadowRecorder | None = None,  # AD-1426 S2 (#2074): None runs no AD-403 link or row
    ) -> None:
        self.router = router
```

**P-D4, the assignment.** SEARCH:

```python
        self._emit_event_fn: Callable[..., Any] | None = emit_event_fn
        # AD-428b v1: dream consolidation reinforces skills via record_exercise().
```

REPLACE:

```python
        self._emit_event_fn: Callable[..., Any] | None = emit_event_fn
        self._belief_shadow = belief_shadow  # AD-1426 S2: Step 3.5's recorder; None, the default, runs none
        # AD-428b v1: dream consolidation reinforces skills via record_exercise().
```

**P-D5, Step 3.5's new block** (after the existing callback block, which is unchanged). SEARCH:

```python
        # Step 4: Pre-warm
        pre_warm = self._compute_pre_warm(episodes)
```

REPLACE:

```python
        # AD-1426 S2 (#2074): armed, each distinct pair is linked on its older episode and recorded in the belief shadow
        # ledger (BeliefShadowRecorder.record_episode_contradictions raises no Exception). None, the default and what
        # startup passes when belief_revision.enabled is off or the ledger did not start, runs nothing here.
        if contradictions and self._belief_shadow is not None:
            await self._belief_shadow.record_episode_contradictions(contradictions, episodic_memory=self.episodic_memory)

        # Step 4: Pre-warm
        pre_warm = self._compute_pre_warm(episodes)
```

### Section 5: wiring (`src/probos/startup/dreaming.py`, `src/probos/runtime.py`)

**P-W1, the type import.** SEARCH:

```python
if TYPE_CHECKING:
    from probos.config import SystemConfig
```

REPLACE:

```python
if TYPE_CHECKING:
    from probos.cognitive.belief_shadow import BeliefShadowRecorder
    from probos.config import SystemConfig
```

**P-W2, the parameter.** SEARCH:

```python
    vessel_clock: Any = None,  # AD-1375: the runtime's VesselClock, for AD-541c due practice
) -> tuple[DreamingResult, bool]:
```

REPLACE:

```python
    vessel_clock: Any = None,  # AD-1375: the runtime's VesselClock, for AD-541c due practice
    belief_shadow: BeliefShadowRecorder | None = None,  # AD-1426 S2 (#2074): the runtime's recorder, or None
) -> tuple[DreamingResult, bool]:
```

**P-W3, the engine argument.** SEARCH:

```python
            emit_event_fn=emit_event_fn if dream_cfg.dream_events_enabled else None,
        )
        if reconsolidation_scheduler and hasattr(episodic_memory, "set_reconsolidation_scheduler"):
```

REPLACE:

```python
            emit_event_fn=emit_event_fn if dream_cfg.dream_events_enabled else None,
            belief_shadow=belief_shadow,  # AD-1426 S2: given at construction, before dream_scheduler.start() below
        )
        if reconsolidation_scheduler and hasattr(episodic_memory, "set_reconsolidation_scheduler"):
```

**P-W4, the runtime's argument.** SEARCH (`runtime.py:3330-3333`):

```python
            lifecycle_state=self._lifecycle_state,  # BF-941: set at Phase 4 from the session record
            vessel_clock=self.vessel_clock,  # AD-1375: AD-541c due practice on vessel-active time
        )
        self.dream_scheduler = dream_result.dream_scheduler
```

REPLACE:

```python
            lifecycle_state=self._lifecycle_state,  # BF-941: set at Phase 4 from the session record
            vessel_clock=self.vessel_clock,  # AD-1375: AD-541c due practice on vessel-active time
            belief_shadow=self.belief_shadow,  # AD-1426 S2 (#2074): built above by build_belief_shadow
        )
        self.dream_scheduler = dream_result.dream_scheduler
```

**P-W5, the runtime's comment.** SEARCH (`runtime.py:3146-3147`):

```python
        # AD-1426 (#2074): the belief-revision shadow ledger. belief_revision.enabled off (the default) builds
        # nothing and creates no file; finalize_startup hands this value to the proactive loop.
```

REPLACE:

```python
        # AD-1426 (#2074): the belief-revision shadow ledger. belief_revision.enabled off (the default) builds
        # nothing and creates no file; finalize_startup hands this value to the proactive loop (S1), and
        # init_dreaming, below, to the dreaming engine (S2).
```

### Section 6: the setting's description, declaration, census text, profile row

**P-C1** (`config_models/knowledge.py:430-433`). SEARCH:

```python
            "AD-1426: record in belief_shadow.db the confidence change each existing revision hook would make "
            "when a contradiction is detected (S1: an AD-554 notebook divergence), without applying it. Off (the "
            "default) builds nothing, creates no file and leaves every path as before. Nothing recorded changes "
            "a confidence, a recall weight or any agent's trust."
```

REPLACE:

```python
            "AD-1426: record in belief_shadow.db the change an existing revision hook would make when a "
            "contradiction is detected. An AD-554 notebook divergence (S1) is recorded and not applied. For an "
            "AD-403 episode contradiction a dream finds (S2), the older episode's contradicted_by link is written "
            "and one row is recorded for each new link. Off (the default) builds nothing, creates no file, writes "
            "no link and leaves every path as before. No confidence, recall weight or agent's trust value moves."
```

Then run `python -P scripts/gen_config_reference.py` (it rewrites the row at `config-reference.md:733`), then `--check`; then `python -P scripts/check_config_facade.py --update-baseline` and `--check`. Expected: the reference row's text is P-C1's REPLACE joined into one line, and the baseline diff is exactly the two `schema_sha256` lines named in section 5 (Revision 1).

**P-S1** (`cognitive/storage_declarations.py:342`). SEARCH:

```python
        title="Belief revision shadow ledger: the change each revision hook would make, never applied (AD-1426)",
```

REPLACE:

```python
        title="Belief revision shadow ledger: the change each revision hook would make (AD-1426)",
```

**P-S2** (`:352-354`; Revision 2 adds line 352, whose "would-be change" an AD-403 row is not). SEARCH:

```python
            "Append-only: one belief_shadow_event row per would-be change, and no UPDATE. Each append deletes "
            "the rows older than belief_revision.shadow_retention_days (default 90) in the same transaction. "
            "A divergent notebook pair gives two rows each time AD-554 reports it."
```

REPLACE:

```python
            "Append-only: one belief_shadow_event row per recorded change, and no UPDATE. Each append deletes "
            "the rows older than belief_revision.shadow_retention_days (default 90) in the same transaction. "
            "A divergent notebook pair gives two rows each time AD-554 reports it; an AD-403 episode pair gives "
            "one row when a dream first links it."
```

**P-S3** (`tests/fixtures/ad1346_store_census.py:115`, description text only; the row's key and coverage are unchanged). SEARCH:

```python
    "src/probos/cognitive/belief_shadow_store.py": System(SHIP, "the belief revision shadow ledger: each change a revision hook would make, never applied (AD-1426)"),
```

REPLACE:

```python
    "src/probos/cognitive/belief_shadow_store.py": System(SHIP, "the belief revision shadow ledger: each change a revision hook would make (AD-1426)"),
```

**P-S4** (`docs/development/config-profiles.yaml:725-728`; the row stays `research-treatment`, no profile). SEARCH:

```yaml
    tests/test_ad1426_s1_belief_shadow.py::test_off_the_same_seam_writes_no_file_and_emits_what_armed_emits
    -- OFF, nothing is built, no file is created and the path emits what it emits armed. Arming it starts the shadow
    trial of issue 2074, so no profile arms it; supported cannot (research-treatment). The Captain decides when the
    trial starts.
```

REPLACE:

```yaml
    tests/test_ad1426_s1_belief_shadow.py::test_off_the_same_seam_writes_no_file_and_emits_what_armed_emits
    -- OFF, nothing is built, no file is created and the path emits what it emits armed;
    tests/test_ad1426_s2_episode_contradictions.py::test_an_armed_dream_links_the_older_episode_writes_one_row_and_moves_no_trust
    -- armed, a real dream over two contradicting episodes writes the older episode's contradicted_by link and one
    row, and no trust value moves. Arming it starts the shadow trial of issue 2074 and, from S2, writes
    contradicted_by links on the vessel's episodes, so no profile arms it; supported cannot (research-treatment).
    The Captain decides when the trial starts.
```

### Section 7: trackers (P-T1, P-T2)

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1426 S2 (YYYY-MM-DD), #2074 -- armed, each AD-403 contradiction a dream finds links the older episode to the newer one and is written to the belief shadow ledger; S3 and S4 remain.**
- **Change.** New `EpisodicMemory.link_contradiction` appends an episode id to another episode's `contradicted_by` (AD-871's `mark_contradicted`, written as one metadata key through `update_episode_metadata`; no document is passed, so nothing is re-embedded). New `BeliefShadowRecorder.record_episode_contradictions` links each distinct pair of one dream's AD-403 result and writes one ledger row per link it wrote: trigger `ad403_episode_contradiction`, hook `episode.mark_contradicted`, target the older episode, holder an agent id, evidence the newer episode, and the intents, agents, outcomes and similarity; no episode text. It gives the event loop a turn every 4 links. `ProbOSRuntime.start` passes the recorder to `init_dreaming`, which gives it to the dreaming engine at construction, before the dream scheduler starts. The setting's description names the link. Conditions: the contract's section 3 and the two methods' docstrings. Contract `prompts/ad-1426-s2-episode-contradictions-shadow.md`.
- **The Captain sees.** Nothing while `belief_revision.enabled` is off (the default). Armed, after a dream that logs `Memory contradiction:`, the ledger holds one `ad403_episode_contradiction` row per newly linked pair and the older episode's `contradicted_by` holds the newer episode's id; no recall score reads the link (contract section 17, A2).
- **Remaining on #2074.** S3 (the AD-583f observable-state mismatch) and S4 (the corroboration tool). Applying any weight is a separate, flagged step after a trial.
- Tests `tests/test_ad1426_s2_episode_contradictions.py` (18 functions, 26 cases, new).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1426 S2 -- an AD-403 episode contradiction is written as a link that nothing weighs yet (YYYY-MM-DD, #2074)
- **The rule.** Armed, each distinct pair a dream's AD-403 check finds is linked (the older episode's `contradicted_by` gains the newer episode's id) and one ledger row is written per link written. The link moves no confidence, recall score or trust value. Conditions: the contract's section 3, and the docstrings of `EpisodicMemory.link_contradiction` and `BeliefShadowRecorder.record_episode_contradictions`.
- **Why.** Design point 3 of #2074 asks for the links instead of a log line, and S1 decided the link is written under the same flag because it is a link, not a weight. One row per link written, not per detection: a pair stays in the dream's window for many dreams, and a repeat changes nothing.
- **Rejected.** S1's planned hook in `DreamAdapter.on_contradictions` (the adapter is built in `finalize_startup`, after the dream scheduler has started, so a dream in between would record nothing); a separate flag for the link (it writes no weight; one trial, one flag); one batched read for all pairs (S1's per-pair API; the cost is linear, counted by the slice's tests, and the recorder gives the event loop a turn every 4 links, so a 50-episode window's 625 pairs do not hold it for seconds).

```

## 7. Tests (new file, full text)

`tests/test_ad1426_s2_episode_contradictions.py`. Case numbers C1 to C18 in comments are the mutation table's. C17 and C18, `_LoggedStore`, `_Turns`, `_Links`'s `log` and C14's log assertion are Revision 2.

```python
"""AD-1426 S2 (#2074): an AD-403 contradiction a dream finds links the older episode and is written to the ledger.

Armed, a dream whose AD-403 check finds contradicting episodes appends the newer episode's id to the older one's
``contradicted_by`` (metadata only) and writes one ledger row for each link it wrote. Off (the default) the dream runs
no new step. Where a step crosses a store, the real one is used: a ChromaDB-backed EpisodicMemory under tmp_path (the
setup of tests/test_ad871_provenance_envelope.py) and the SQLite ledger.
"""

from __future__ import annotations

import ast
import asyncio
import json
import logging
import time
from contextlib import suppress
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.cognitive.belief_shadow as belief_shadow_module
import probos.cognitive.episodic as episodic_module
from probos.cognitive.belief_shadow import BeliefShadowRecorder
from probos.cognitive.belief_shadow_store import BELIEF_SHADOW_DB, BeliefShadowStore
from probos.cognitive.contradiction_detector import Contradiction
from probos.cognitive.dreaming import DreamingEngine, DreamScheduler
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.procedure_store import ProcedureStore
from probos.config import BeliefRevisionConfig, DreamingConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.routing import HebbianRouter
from probos.runtime import ProbOSRuntime
from probos.startup.dreaming import init_dreaming
from probos.types import Episode

_COGNITIVE = Path(__file__).absolute().parents[1] / "src" / "probos" / "cognitive"
_AGENT = "agent-a"
_TEXT = "read the warp core alignment report from engineering"
_NOW = 1_000.0
_WRITERS = frozenset({"record_outcome", "record_outcome_once", "confirm_entry", "contradict_entry", "confirm", "contradict", "update_episode_metadata"})


class _Memory:
    """A started ChromaDB-backed EpisodicMemory under ``root``, stopped on exit."""

    def __init__(self, root: Path) -> None:
        self.memory = EpisodicMemory(db_path=root / "episodes.db", max_episodes=200, relevance_threshold=0.3)

    async def __aenter__(self) -> EpisodicMemory:
        await self.memory.start()
        return self.memory

    async def __aexit__(self, *_exc: object) -> None:
        await self.memory.stop()


def _episode(episode_id: str, *, success: bool, timestamp: float, text: str = _TEXT, **extra: Any) -> Episode:
    return Episode(
        id=episode_id, timestamp=timestamp, user_input=text, outcomes=[{"intent": "read_file", "success": success}],
        agent_ids=[_AGENT], reflection="SECRET-REFLECTION", **extra,
    )


def _pair() -> list[Episode]:
    now = time.time()
    return [_episode("ep-old", success=True, timestamp=now - 200.0), _episode("ep-new", success=False, timestamp=now - 100.0)]


def _c(older: Any, newer: Any, *, intent: str = "read_file", agent: str = _AGENT, similarity: Any = 0.9) -> Contradiction:
    return Contradiction(older, newer, intent, agent, "success", "failure", similarity, description="SECRET-DESCRIPTION")


async def _recorder(root: Path, factory: Any = None) -> tuple[BeliefShadowRecorder, BeliefShadowStore]:
    store = BeliefShadowStore(db_path=str(root / BELIEF_SHADOW_DB), retention_days=90, connection_factory=factory, wall_fn=lambda: _NOW)
    assert await store.start() is True
    return BeliefShadowRecorder(store=store, records_store=None, wall_fn=lambda: _NOW), store


async def _links_of(memory: EpisodicMemory, episode_id: str) -> list[str]:
    meta = await memory.get_episode_metadata(episode_id)
    assert meta is not None
    return json.loads(meta["contradicted_by_json"])


def _trust() -> TrustNetwork:
    trust = TrustNetwork(prior_alpha=2.0, prior_beta=2.0, decay_rate=0.999)
    trust.create_with_prior(_AGENT, 3.0, 2.0)
    return trust


def _engine(memory: EpisodicMemory, trust: TrustNetwork, recorder: BeliefShadowRecorder | None = None) -> DreamingEngine:
    return DreamingEngine(HebbianRouter(decay_rate=0.995, reward=0.05), trust, memory, DreamingConfig(), belief_shadow=recorder)


class _Links:
    """Stands in for ``EpisodicMemory.link_contradiction``: records each call (and logs it in ``log`` when given), then
    answers ``answer`` or raises ``error``."""

    def __init__(self, answer: bool = True, error: Exception | None = None, log: list[tuple[str, Any]] | None = None) -> None:
        self.calls: list[tuple[Any, Any]] = []
        self._answer = answer
        self._error = error
        self._log = log

    async def link_contradiction(self, older_id: Any, newer_id: Any) -> bool:
        self.calls.append((older_id, newer_id))
        if self._log is not None:
            self._log.append(("link", older_id))
        if self._error is not None:
            raise self._error
        return self._answer


class _LoggedStore:
    """Stands in for ``BeliefShadowStore``: logs each ``append`` with its number of rows."""

    def __init__(self, log: list[tuple[str, Any]]) -> None:
        self._log = log

    async def append(self, rows: Any) -> int:
        self._log.append(("append", len(rows)))
        return len(rows)


class _Turns:
    """Stands in for ``belief_shadow``'s ``asyncio`` (as tests/test_bf932_d1_dream_yields.py does for dreaming's): logs
    each ``sleep`` as a turn, and raises ``CancelledError`` at turn ``cancel_at`` when it is set."""

    def __init__(self, log: list[tuple[str, Any]], cancel_at: int | None = None) -> None:
        self._log = log
        self._cancel_at = cancel_at
        self.turns = 0

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)

    async def sleep(self, delay: float, result: Any = None) -> Any:
        self.turns += 1
        self._log.append(("turn", delay))
        if self.turns == self._cancel_at:
            raise asyncio.CancelledError
        return await asyncio.sleep(delay, result)


class _Counting:
    """Wraps the ChromaDB collection and counts its reads (``get``) and metadata writes (``update``)."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.reads = 0
        self.writes = 0

    def get(self, *args: Any, **kwargs: Any) -> Any:
        self.reads += 1
        return self.inner.get(*args, **kwargs)

    def update(self, *args: Any, **kwargs: Any) -> Any:
        self.writes += 1
        return self.inner.update(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


class _SwitchFactory:
    """A ConnectionFactory that refuses to connect once ``refuse`` is set (tests/test_ad1426_s1_belief_shadow.py)."""

    def __init__(self) -> None:
        self.refuse = False

    async def connect(self, db_path: str) -> Any:
        if self.refuse:
            raise OSError("AD-1426 S2 test: the disk is gone")
        from probos.storage.sqlite_factory import default_factory

        return await default_factory.connect(db_path)


class _FrozenTime:
    """The ``time`` module with ``time()`` held still, so recall's recency weight is the same in two snapshots."""

    def __init__(self, now: float) -> None:
        self._now = now

    def time(self) -> float:
        return self._now

    def __getattr__(self, name: str) -> Any:
        return getattr(time, name)


# --- the episode link ---------------------------------------------------------------------------------------------


async def test_a_link_appends_the_newer_id_once_and_changes_only_that_key(tmp_path: Path) -> None:  # C1
    async with _Memory(tmp_path) as memory:
        older = _episode("ep-old", success=True, timestamp=1_000.0, contradicted_by=["ep-prior"])
        await memory.seed([older, _episode("ep-new", success=False, timestamp=2_000.0)])
        include = ["metadatas", "documents", "embeddings"]
        before = memory._collection.get(ids=["ep-old"], include=include)
        assert await memory.link_contradiction("ep-old", "ep-new") is True
        assert await memory.link_contradiction("ep-old", "ep-new") is False  # present: nothing written
        after = memory._collection.get(ids=["ep-old"], include=include)
        old_meta, new_meta = before["metadatas"][0], after["metadatas"][0]
        assert set(new_meta) == set(old_meta)
        assert {key for key in new_meta if new_meta[key] != old_meta[key]} == {"contradicted_by_json"}
        assert json.loads(new_meta["contradicted_by_json"]) == ["ep-prior", "ep-new"]
        assert after["documents"] == before["documents"]
        assert [[float(x) for x in v] for v in after["embeddings"]] == [[float(x) for x in v] for v in before["embeddings"]]
        assert await _links_of(memory, "ep-new") == []


async def test_a_link_refuses_unusable_ids_and_a_missing_episode_and_writes_nothing(tmp_path: Path) -> None:  # C2
    async with _Memory(tmp_path) as memory:
        await memory.seed([_episode("ep-old", success=True, timestamp=1_000.0)])
        counting = _Counting(memory._collection)
        memory._collection = counting
        try:
            unusable = [("ep-old", "ep-old"), ("", "ep-new"), ("ep-old", ""), (5, "ep-new"), ("ep-old", None)]
            for older, newer in [*unusable, ("x" * 100_000, "ep-new"), ("ep-missing", "ep-new")]:
                assert await memory.link_contradiction(older, newer) is False, (str(older)[:20], newer)
        finally:
            memory._collection = counting.inner
        assert counting.writes == 0
        assert counting.reads == 2  # only the long id and the missing id reach the read; neither is found
        assert await _links_of(memory, "ep-old") == []


@pytest.mark.parametrize("pairs", [6, 24])
async def test_a_new_link_costs_two_reads_and_one_write_and_a_repeat_one_read(tmp_path: Path, pairs: int) -> None:  # C3
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed([_episode(f"ep-{i}", success=i % 2 == 0, timestamp=1_000.0 + i, text=f"pair{i // 2} probe") for i in range(2 * pairs)])
        recorder, store = await _recorder(tmp_path)
        found = [_c(f"ep-{2 * k}", f"ep-{2 * k + 1}") for k in range(pairs)]
        counting = _Counting(memory._collection)
        memory._collection = counting
        try:
            assert await recorder.record_episode_contradictions(found, episodic_memory=memory) == pairs
            assert (counting.reads, counting.writes) == (2 * pairs, pairs)
            assert await recorder.record_episode_contradictions(found, episodic_memory=memory) == 0
            assert (counting.reads, counting.writes) == (3 * pairs, pairs)
        finally:
            memory._collection = counting.inner
        assert len(await store.read()) == pairs


async def test_recall_order_and_scores_are_the_same_before_and_after_a_link(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C4
    monkeypatch.setattr(episodic_module, "time", _FrozenTime(10_000.0))
    async with _Memory(tmp_path) as memory:
        await memory.seed([
            _episode("ep-old", success=True, timestamp=1_000.0),
            _episode("ep-new", success=False, timestamp=2_000.0),
            _episode("ep-other", success=True, timestamp=3_000.0, text="hull plating survey of deck four"),
        ])

        async def snapshot() -> tuple[list[tuple[str, float]], list[tuple[str, float]], dict[str, list[str]]]:
            scored = await memory.recall_for_agent_scored(_AGENT, _TEXT, k=5)
            weighted = await memory.recall_weighted(_AGENT, _TEXT, k=5)
            links = {ep.id: list(ep.contradicted_by) for ep, _sim in scored}
            return [(ep.id, sim) for ep, sim in scored], [(r.episode.id, r.composite_score) for r in weighted], links

        before_scored, before_weighted, _ = await snapshot()
        assert {"ep-old", "ep-new"} <= {episode_id for episode_id, _sim in before_scored}  # the premise
        assert (before_scored, before_weighted) == (await snapshot())[:2]  # the clock is held: a repeat is identical
        assert await memory.link_contradiction("ep-old", "ep-new") is True
        after_scored, after_weighted, links = await snapshot()
        assert after_scored == before_scored
        assert after_weighted == before_weighted
        assert links["ep-old"] == ["ep-new"]  # recall reads the link back; no score reads it


# --- the recorder -------------------------------------------------------------------------------------------------


async def test_one_link_and_one_row_per_pair_with_trigger_hook_target_holder_and_evidence(tmp_path: Path) -> None:  # C5
    recorder, store = await _recorder(tmp_path)
    links = _Links()
    found = [
        _c("ep-1", "ep-2", intent="read_file", agent="agent-z"),
        _c("ep-1", "ep-2", intent="write_file", agent="agent-b"),
        _c("ep-3", "ep-4", similarity=0.875),
    ]
    assert await recorder.record_episode_contradictions(found, episodic_memory=links) == 2  # type: ignore[arg-type]
    assert links.calls == [("ep-1", "ep-2"), ("ep-3", "ep-4")]
    rows = await store.read()
    assert [(r.trigger_kind, r.hook, r.target_kind, r.target_id, r.holder, r.evidence_ids) for r in rows] == [
        ("ad403_episode_contradiction", "episode.mark_contradicted", "episode", "ep-1", "agent-b", ("ep-2",)),
        ("ad403_episode_contradiction", "episode.mark_contradicted", "episode", "ep-3", _AGENT, ("ep-4",)),
    ]
    assert rows[0].detail == {
        "keys": [["read_file", "agent-z", "success", "failure"], ["write_file", "agent-b", "success", "failure"]],
        "similarity": 0.9,
    }
    assert rows[1].detail["similarity"] == 0.875
    assert {(r.recorded_wall, r.confidence_before, r.confidence_would_be, r.would_auto_supersede) for r in rows} == {(_NOW, None, None, None)}
    assert "SECRET" not in repr(rows)  # what was stored holds no description or episode text


async def test_a_pair_already_linked_or_not_found_gives_no_row(tmp_path: Path) -> None:  # C6
    recorder, store = await _recorder(tmp_path)
    links = _Links(answer=False)
    assert await recorder.record_episode_contradictions([_c("ep-1", "ep-2")], episodic_memory=links) == 0  # type: ignore[arg-type]
    assert links.calls == [("ep-1", "ep-2")]
    assert await store.read() == []


async def test_unusable_pairs_and_an_empty_list_reach_no_link_and_no_row(tmp_path: Path) -> None:  # C7
    recorder, store = await _recorder(tmp_path)
    links = _Links()
    unusable = [_c("ep-1", "ep-1"), _c("", "ep-2"), _c("ep-1", ""), _c(5, "ep-2"), _c("ep-1", None)]
    assert await recorder.record_episode_contradictions(unusable, episodic_memory=links) == 0  # type: ignore[arg-type]
    assert await recorder.record_episode_contradictions([], episodic_memory=links) == 0  # type: ignore[arg-type]
    assert links.calls == []
    assert await store.read() == []


@pytest.mark.parametrize(
    ("similarity", "stored"),
    [(float("nan"), None), (float("inf"), None), (-float("inf"), None), (10**400, None), ("high", None), (None, None), (0.875, 0.875), (1, 1.0)],
)
async def test_a_similarity_that_is_not_a_finite_number_is_stored_as_null(tmp_path: Path, similarity: Any, stored: float | None) -> None:  # C8
    recorder, store = await _recorder(tmp_path)
    long_intent = "i" * 10_000
    found = [_c("ep-1", "ep-2", intent=long_intent, similarity=similarity)]
    assert await recorder.record_episode_contradictions(found, episodic_memory=_Links()) == 1  # type: ignore[arg-type]
    [row] = await store.read()
    if stored is None:
        assert row.detail["similarity"] is None
    else:
        assert row.detail["similarity"] == stored
    assert row.detail["keys"][0][0] == long_intent  # a long intent name is stored whole


async def test_a_failure_is_logged_and_gives_zero_and_is_not_raised(tmp_path: Path, caplog: Any) -> None:  # C9
    recorder, store = await _recorder(tmp_path)
    links = _Links()
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow"):
        failing = _Links(error=RuntimeError("AD-1426 S2 test: the vector store is down"))
        assert await recorder.record_episode_contradictions([_c("ep-1", "ep-2")], episodic_memory=failing) == 0  # type: ignore[arg-type]
        malformed = [_c("ep-1", "ep-2"), object()]
        assert await recorder.record_episode_contradictions(malformed, episodic_memory=links) == 0  # type: ignore[arg-type, list-item]
    assert links.calls == []  # the malformed item fails the grouping, before any link
    assert await store.read() == []
    assert caplog.text.count("the AD-403 contradictions of this dream were not recorded") == 2


async def test_the_recorder_gives_the_loop_a_turn_after_every_fourth_link_and_appends_once(monkeypatch: pytest.MonkeyPatch) -> None:  # C17
    log: list[tuple[str, Any]] = []
    monkeypatch.setattr(belief_shadow_module, "asyncio", _Turns(log))
    recorder = BeliefShadowRecorder(store=_LoggedStore(log), records_store=None, wall_fn=lambda: _NOW)  # type: ignore[arg-type]
    found = [_c(f"ep-{k}a", f"ep-{k}b") for k in range(1, 11)]
    assert await recorder.record_episode_contradictions(found, episodic_memory=_Links(log=log)) == 10  # type: ignore[arg-type]
    links = [("link", f"ep-{k}a") for k in range(1, 11)]
    # a turn only between two links (each link's read and write stay together); one append after the last link
    assert log == [*links[:4], ("turn", 0), *links[4:8], ("turn", 0), *links[8:], ("append", 10)]


async def test_a_cancellation_at_a_turn_propagates_and_leaves_the_links_written_before_it_without_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:  # C18
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed([_episode(f"ep-{i}", success=i % 2 == 0, timestamp=1_000.0 + i, text=f"pair{i // 2} probe") for i in range(10)])
        recorder, store = await _recorder(tmp_path)
        found = [_c(f"ep-{2 * k}", f"ep-{2 * k + 1}") for k in range(5)]
        log: list[tuple[str, Any]] = []
        monkeypatch.setattr(belief_shadow_module, "asyncio", _Turns(log, cancel_at=1))
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow"), pytest.raises(asyncio.CancelledError):
            await recorder.record_episode_contradictions(found, episodic_memory=memory)
        assert log == [("turn", 0)]  # the first turn, after the fourth link
        assert [await _links_of(memory, f"ep-{2 * k}") for k in range(5)] == [*[[f"ep-{2 * k + 1}"] for k in range(4)], []]
        assert await store.read() == []  # the four links stay without their rows (contract section 3)
        assert "the AD-403 contradictions of this dream were not recorded" not in caplog.text  # not an Exception
        monkeypatch.undo()
        assert await recorder.record_episode_contradictions(found, episodic_memory=memory) == 1  # only the fifth is new
        assert [row.target_id for row in await store.read()] == ["ep-8"]


# --- the dream (the seam: detector -> engine -> recorder -> link and ledger) --------------------------------------


async def test_an_armed_dream_links_the_older_episode_writes_one_row_and_moves_no_trust(tmp_path: Path) -> None:  # C10
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed(_pair())
        trust = _trust()
        raw_before, events_before = trust.raw_scores(), len(trust.get_recent_events())
        recorder, store = await _recorder(tmp_path)
        engine = _engine(memory, trust, recorder)
        first = await engine.dream_cycle()
        second = await engine.dream_cycle()  # the same window again: the link is present, so no second row
        assert (first.contradictions_found, second.contradictions_found) == (1, 1)
        rows = await store.read()
        assert [(r.trigger_kind, r.target_id, r.holder, r.evidence_ids) for r in rows] == [
            ("ad403_episode_contradiction", "ep-old", _AGENT, ("ep-new",)),
        ]
        assert await _links_of(memory, "ep-old") == ["ep-new"]
        assert await _links_of(memory, "ep-new") == []
        assert trust.raw_scores() == raw_before  # Watchman rule 5: nobody gains or loses trust for the contradiction
        assert len(trust.get_recent_events()) == events_before


async def test_off_a_dream_finds_the_same_contradiction_and_writes_no_link_and_no_file(tmp_path: Path) -> None:  # C11
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed(_pair())
        trust = _trust()
        raw_before = trust.raw_scores()
        engine = DreamingEngine(HebbianRouter(decay_rate=0.995, reward=0.05), trust, memory, DreamingConfig())
        assert engine._belief_shadow is None  # the default
        report = await engine.dream_cycle()
        assert report.contradictions_found == 1
        assert (await _links_of(memory, "ep-old"), await _links_of(memory, "ep-new")) == ([], [])
        assert trust.raw_scores() == raw_before  # the control for C10: this dream moves no trust by itself
    assert not (tmp_path / BELIEF_SHADOW_DB).exists()


async def test_an_unavailable_ledger_leaves_the_dream_running_and_the_link_written(tmp_path: Path, caplog: Any) -> None:  # C12
    factory = _SwitchFactory()
    recorder, store = await _recorder(tmp_path, factory)
    factory.refuse = True
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed(_pair())
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow_store"):
            report = await _engine(memory, _trust(), recorder).dream_cycle()
        assert report.contradictions_found == 1
        assert await _links_of(memory, "ep-old") == ["ep-new"]  # the link stays without its row (contract section 3)
    assert "rows were not recorded: the store could not be opened" in caplog.text
    factory.refuse = False
    assert await store.read() == []


# --- wiring: the engine holds the recorder before its scheduler starts --------------------------------------------


async def _idle() -> None:
    await asyncio.sleep(3600)


async def _process(_text: str, **_kwargs: Any) -> None:
    return None


async def test_init_dreaming_gives_the_engine_the_recorder_before_its_scheduler_starts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C13
    seen: list[Any] = []
    original = DreamScheduler.start

    def start(self: DreamScheduler) -> None:
        seen.append(self.engine._belief_shadow)
        original(self)

    monkeypatch.setattr(DreamScheduler, "start", start)
    recorder, _store = await _recorder(tmp_path)
    procedures = ProcedureStore(data_dir=tmp_path / "procedures")
    await procedures.start()
    try:
        for extra in ({"belief_shadow": recorder}, {}):
            result, _cold_start = await init_dreaming(
                config=SystemConfig(),
                trust_network=_trust(),
                hebbian_router=MagicMock(),
                episodic_memory=MagicMock(get_stats=AsyncMock(return_value={"total": 0})),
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
                procedure_store=procedures,
                **extra,
            )
            try:
                assert result.dreaming_engine._belief_shadow is extra.get("belief_shadow")
            finally:
                await result.dream_scheduler.stop()
                await result.task_scheduler.stop()
                result.flush_task.cancel()
                with suppress(asyncio.CancelledError):
                    await result.flush_task
    finally:
        await procedures.stop()
    assert seen == [recorder, None]


async def test_an_armed_boot_hands_the_dream_engine_the_runtime_recorder(tmp_path: Path, caplog: Any) -> None:  # C14
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(belief_revision=BeliefRevisionConfig(enabled=True))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    with caplog.at_level(logging.INFO, logger="probos.cognitive.belief_shadow"):
        await rt.start()
    try:
        assert isinstance(rt.belief_shadow, BeliefShadowRecorder)
        assert rt.dream_scheduler is not None
        assert rt.dream_scheduler.engine._belief_shadow is rt.belief_shadow
        # the startup line says what holds once a dream writes links: no confidence, recall weight or trust value moves
        assert "no confidence, recall weight or trust value is changed" in caplog.text
    finally:
        await rt.stop()


# --- static: trust neutrality, and engines built without the constructor ------------------------------------------


def test_the_link_and_the_recorder_reach_no_trust_or_confidence_writer() -> None:  # C15
    tree = ast.parse((_COGNITIVE / "episodic.py").read_text(encoding="utf-8"))
    [link] = [n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "link_contradiction"]
    calls = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "") for n in ast.walk(link) if isinstance(n, ast.Call)}
    assert calls == {"isinstance", "get_by_ids", "mark_contradicted", "update_episode_metadata", "dumps"}
    tree = ast.parse((_COGNITIVE / "belief_shadow.py").read_text(encoding="utf-8"))
    [method] = [n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "record_episode_contradictions"]
    called = {n.func.attr for n in ast.walk(method) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "link_contradiction" in called
    assert not called & _WRITERS, called & _WRITERS


def test_an_engine_built_without_its_constructor_runs_no_recorder() -> None:  # C16
    assert DreamingEngine.__new__(DreamingEngine)._belief_shadow is None  # four test files build engines this way
```

Why C15 cannot drift silently: it parses two named functions, not a module count; a new call in `link_contradiction` fails its exact set and must be reviewed, and the recorder check is a disjointness test against the S1 writer list plus `update_episode_metadata`.

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1426_s2_episode_contradictions.py tests/test_ad1426_s1_belief_shadow.py tests/test_ad871_provenance_envelope.py tests/test_ad608_retroactive_evolution.py tests/test_dreaming.py tests/test_ad1156_plan_mode_learning.py tests/test_ad541c_retrieval_practice.py tests/test_dream_step_7e.py tests/test_dream_step_7f.py tests/test_fallback_learning.py tests/test_ad1326_startup_wiring.py tests/test_bf941_cold_start_detector.py tests/test_issue2116_g1_dream_events.py tests/test_episode_clustering.py tests/test_ad551_notebook_consolidation.py tests/test_ad593_pruning_acceleration.py tests/test_ad1326_config.py tests/test_ad1340_s1_eviction.py tests/test_bf165_stasis_cluster.py tests/test_ad1270_boot_camp_lifecycle.py tests/test_ad1324_srp_layout.py tests/test_bf984_recall_gate_coverage.py tests/test_bf938_episode_source_guard.py tests/test_ad1360_s2b_direct_producer_guard.py tests/test_self_monitoring.py tests/test_ad1346_admission_store_family_census.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1256_store_registry.py tests/test_config_reference_current.py tests/test_ad1185_config_profiles.py tests/test_ad1270e1_config_facade.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built** (section 17): the new file and S1's (the recorder module changed); the `contradicted_by` and `update_episode_metadata` tests (A1); the AD-403 dream tests and every test that builds an engine with `__new__` (A10); the three files that call `init_dreaming` and the one that pins `DreamingEngine.__init__`'s parameters (A5); the files that read `dreaming.py`, `startup/dreaming.py` or `episodic.py` as text or AST (A6, A7, A11); the store and vector-write censuses; the config, ledger and layer gates. Durations from `tests/fixtures/file_durations.json`: `test_ad1256_store_registry.py` 112.8 s and `test_dreaming.py` 105.6 s dominate; record the measured total in the build report.

**Limit of this command.** `ProbOSRuntime.start` now passes one more argument on every boot; C14 boots one armed runtime. No text search lists every test that boots a real runtime; the broad gate is the complete check.

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1426-s2` (the nine checks: import origin, config reference, config profiles, config facade, AD ledger, seam contracts, architecture fitness, store registry, compile). Expected: config reference green after the regeneration; config facade green after `--update-baseline`, whose diff is the two digest lines of section 5 (Revision 1); architecture fitness no new row (`EpisodicMemory`, `DreamingEngine`, `ProbOSRuntime.start` and `init_dreaming` rows carry no magnitudes, `architecture-baseline.yaml:1-6`; no `create_task`, no `aiosqlite.connect`); store registry unchanged (no new store).

**Collected cases:** new file 26 (18 functions; C3 has 2 cases, C8 has 8); every other file unchanged.

**B1, red on base** (the new test file applied to the base source): collection succeeds; every case that calls `link_contradiction`, `record_episode_contradictions`, `belief_shadow=` or `_belief_shadow` fails (AttributeError or TypeError). C11 fails at `engine._belief_shadow`. All 26 are expected red (C17 and C18 call `record_episode_contradictions`). Measured (Revision 1, the oracle's test file run against the base `src`): 23 red, and C15 green only because that harness parsed the oracle's source through `__file__`; on a base tree C15's unpacking finds no `link_contradiction` and fails.

**Mutation table.** This is the campaign of record. Each mutant replaces a single line in place (after normalising CRLF) with a `.mutbak` sibling, restored in `finally`. K1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1426_s2_episode_contradictions.py -q -n 0 -p no:randomly`. Run the unmutated baseline first. An anchor not found is INERT.

| # | File | Anchor | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| E1 | episodic.py | `        if not isinstance(older_id, str) or not isinstance(newer_id, str) or not older_id or not newer_id or older_id == newer_id:` | `        if False:` | unusable ids refused | C2 |
| E2 | episodic.py | `        if not contradicted:` | `        if False:` | a missing episode is not linked | C2 (IndexError) |
| E3 | episodic.py | `        if linked is contradicted[0]:` | `        if False:` | a present link is not written again | C1, C3 |
| E4 | episodic.py | `            older_id, {"contradicted_by_json": json.dumps(linked.contradicted_by)},` | `            older_id, {"contradicted_by_json": json.dumps([newer_id])},` | the link appends | C1 |
| R1 | belief_shadow.py | `                if not isinstance(older, str) or not isinstance(newer, str) or not older or not newer or older == newer:` | `                if False:` | unusable pairs skipped | C7 |
| R2 | belief_shadow.py | `                pairs.setdefault(item.id, []).append(item)` | `                pairs.setdefault(str(id(item)), []).append(item)` | one link per distinct id | C5 |
| R3 | belief_shadow.py | `                if await episodic_memory.link_contradiction(first.older_episode_id, first.newer_episode_id):` | `                if True:` | a row only for a link written | C5, C6 |
| R4 | belief_shadow.py | `                    rows.append(self._episode_row(now, group))` | `                    pass` | rows written | C5, C10 |
| R5 | belief_shadow.py | `            target_id=first.older_episode_id,` | `            target_id=first.newer_episode_id,` | the older is the target | C5 |
| R6 | belief_shadow.py | `            evidence_ids=(first.newer_episode_id,),` | `            evidence_ids=(first.older_episode_id,),` | the newer is the evidence | C5 |
| R7 | belief_shadow.py | `            holder=min(str(c.agent_id) for c in group),` | `            holder=str(first.agent_id),` | the holder is set the same way for any order | C5 |
| R8 | belief_shadow.py | `    return number if math.isfinite(number) else None` | `    return number` | NaN and infinity stored as null | C8 |
| R9 | belief_shadow.py | `    except (TypeError, ValueError, OverflowError):` | `    except (TypeError, ValueError):` | a huge integer stored as null | C8 |
| R10 | belief_shadow.py | `            return 0` (3rd occurrence: the new method's `except`; the 1st and 2nd are `record_divergence`'s) | `            raise` | the recorder raises no `Exception` | C9 |
| R11 | belief_shadow.py | `HOOK_MARK_CONTRADICTED = "episode.mark_contradicted"` | `HOOK_MARK_CONTRADICTED = "records.contradict_entry"` | the hook named | C5 |
| R12 | belief_shadow.py | `            trigger_kind=TRIGGER_AD403_CONTRADICTION,` | `            trigger_kind=TRIGGER_AD554_DIVERGENCE,` | the trigger named | C5 |
| R13 | belief_shadow.py | `        "AD-1426: the belief shadow ledger records at %s; no confidence, recall weight or trust value is changed", path,` | `        "AD-1426: the belief shadow ledger records at %s; nothing it records is applied", path,` | the startup line is true (Revision 2) | C14 |
| Y1 | belief_shadow.py | `                if pacer.due():` | `                if False:` | **the event loop gets a turn between links** (Revision 2) | C17, C18 |
| Y2 | belief_shadow.py | `_LINKS_PER_YIELD = 4` | `_LINKS_PER_YIELD = 10**9` | the turn comes every 4 links, not once per call (Revision 2) | C17, C18 |
| D1 | dreaming.py | `        if contradictions and self._belief_shadow is not None:` | `        if False:` | the dream records | C10 |
| D2 | dreaming.py | `            await self._belief_shadow.record_episode_contradictions(contradictions, episodic_memory=self.episodic_memory)` | the same line followed by `; self.trust_network.record_outcome(contradictions[0].agent_id, success=False, source="ad1426_mutant")` | **A4: no trust moves** | C10 |
| D3 | dreaming.py | `        self._belief_shadow = belief_shadow  # AD-1426 S2: Step 3.5's recorder; None, the default, runs none` | `        self._belief_shadow = None` | the constructor keeps it | C10, C13 |
| D4 | dreaming.py | `    _belief_shadow: BeliefShadowRecorder \| None = None  # AD-1426 S2: an engine built with __new__ (tests) has it too` | `    _belief_shadow_unused: Any = None` | `__new__` engines | C16 |
| D5 | dreaming.py | `        if contradictions and self._belief_shadow is not None:` | `        if contradictions:` | **A1: off runs nothing** | C11 |
| W1 | startup/dreaming.py | `            belief_shadow=belief_shadow,  # AD-1426 S2: given at construction, before dream_scheduler.start() below` | `            belief_shadow=None,` | startup passes it | C13 |
| W2 | runtime.py | `            belief_shadow=self.belief_shadow,  # AD-1426 S2 (#2074): built above by build_belief_shadow` | `            belief_shadow=None,` | the runtime passes it | C14 |

In the D4 row the `\|` is a table escape; the anchor has a plain `|`. Record each mutant as KILLED, SURVIVED, INERT or INVALID, with the killing case.

**Under D3, W2 and R13 the pytest process may not exit** (Revision 1, measured twice; R13 in Revision 2): the summary line printed (D3: 3 failed in 21.65 s; W2: 1 failed in 20.24 s; R13: 1 failed in 16.22 s) and the process was still alive 300 s and 200 s later (R13: still alive at the 300 s timeout). Unmutated, C14 alone exits (1 passed, 21.23 s), and so does the whole file. Give each mutant run a timeout and classify it from the summary line; a run that prints its failures and then stays alive is KILLED, not a timeout.

**Operation counts and growth (rules f and g).** The counts are asserted, not estimated: C3 runs at 6 pairs and at 24 (4x), and asserts reads `2n` and writes `n` for new links, then reads `n` and writes 0 for the repeat, through a counting wrapper on the real collection; the ledger gets one `append` per call (C17). The growth is linear in distinct pairs. A default 50-episode window can give 625 distinct pairs (the review's probe, section 16: about 6 s of synchronous ChromaDB work); C17 pins one turn of the event loop after every 4th link and none inside a link, and section 16 gives the measured gaps. The detector's own pair loop (`contradiction_detector.py:84-123`, quadratic in the window of `replay_episode_count` = 50) is unchanged.

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract. Each SEARCH of sections 6 and 7 matches exactly once. A Glob for `tests/test_ad1426_s2*` returns nothing; a Grep for `link_contradiction|record_episode_contradictions` in `src` returns nothing.
2. **Apply.** Checkpoints: `BeliefShadowRecorder` has 5 methods; `pytest --collect-only -q tests/test_ad1426_s2_episode_contradictions.py` lists 26; `gen_config_reference.py` then `--check` passes; `check_config_facade.py --update-baseline` changes exactly the two digest lines of section 5, then `--check` passes.
3. **Focused command and preflight** (section 8).
4. **Mutation campaign** E1 to E4, R1 to R13, Y1, Y2, D1 to D5, W1, W2 (26 rows). Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2; run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 17 files (13 code, data and generated; 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`) and, if main moved `config.py` or `config_models/`, rerun `gen_config_reference.py`, `check_config_facade.py --update-baseline` and `--check` (the `SystemConfig` digest then differs from section 5's figure; the `BeliefRevisionConfig` digest does not unless main edited that model).
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1426-s2` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1426-s2 --receipt logs/gates/ad-1426-s2.receipt.json` without `--workers`.
5. Before the merge into main, `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 11. Review (`git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- With the recorder None (the default, and what startup passes when `belief_revision.enabled` is off or the ledger did not start), Step 3.5 runs exactly what it ran at the base: the callback block is byte-identical and the new block is skipped after one comparison.
- `link_contradiction` writes only the key `contradicted_by_json`, passes no document, and returns False with no write for each case its docstring names; a second call with the same ids writes nothing.
- `record_episode_contradictions` raises no `Exception`, calls `link_contradiction` once per distinct `Contradiction.id`, writes one row per call that returned True, in one `append`, and reads no episode text (`user_input`, `reflection`, `description` are never read).
- The row's columns are those of section 1; `detail` holds names and numbers only, and a non-finite or non-numeric similarity is null.
- Responsiveness (Revision 2): `record_episode_contradictions` awaits `asyncio.sleep(0)` after every 4th link and nowhere else; the turn falls between two `link_contradiction` calls, never inside one (`link_contradiction` makes no call but those C15 lists), and the rows are still written in one `append` after the last link. A cancellation at the turn propagates and leaves the links already written without rows (section 3). C17 and C18 pin it; section 16 gives the measured gaps.
- The startup line of `build_belief_shadow` and every docstring, comment and description S2 touches claim no more than the code does: an armed dream writes `contradicted_by` links and changes no confidence, recall weight or trust value (Revision 2, list of places).
- The engine receives the recorder at construction: `ProbOSRuntime.start` builds it (`runtime.py:3149`) before `init_dreaming` (`:3307`), which passes it to `DreamingEngine(...)` before `dream_scheduler.start()`.
- No new code calls a trust method or a confidence writer; the recorder's only episodic call is `link_contradiction`.
- No recall score reads `contradicted_by` (section 17, A2); C4 pins recall order and scores.
- The new code passes no `ids=` keyword to any call named `add`, `upsert`, `update` or `delete` (the AD-1346 vector-write scan, A6) and holds no SQL text (the AD-1346 store census).
- Every condition stated in a docstring, comment, the setting's description, the store declaration and the trackers is the check the code makes (section 16, "Conditions").
- The consumers that must accept the change: `DreamingEngine.dream_cycle` and the tests that build engines with `__new__` (A10); `init_dreaming` and its three test callers; `ProbOSRuntime.start`; `EpisodicMemory`'s readers of `contradicted_by_json` (`_metadata_to_episode`); the config reference, profile and facade checks; the store registry and the AD-1346 censuses; S3 and S4 through the unchanged recorder API.

## 12. PR body

> AD-1426 S2 (`Refs #2074`; S3 and S4 of #2074 follow). Armed (`belief_revision.enabled`, default false), each AD-403 contradiction a dream finds is linked on its older episode (`EpisodicMemory.link_contradiction`: AD-871's `contradicted_by` gains the newer episode's id, one metadata key, no re-embedding) and written to the belief shadow ledger as one `ad403_episode_contradiction` row per link written (target the older episode, holder an agent id, evidence the newer episode; no episode text). The recorder gives the event loop a turn every 4 links, so a 50-episode window's hundreds of pairs do not hold it for seconds. The recorder reaches the dreaming engine at construction, before the dream scheduler starts. The conditions are in the contract's section 3 (`prompts/ad-1426-s2-episode-contradictions-shadow.md`) and the two methods' docstrings. Off, the dream runs no new step. No confidence, recall score or trust value moves; a test runs a real dream with a real trust network and checks it, and another pins recall order and scores before and after a link. Tests: `tests/test_ad1426_s2_episode_contradictions.py` (18 functions, 26 cases). Review: <rounds and outcome>. Gate: `ad-1426-s2`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/ad-1426-s2.receipt.json`. **The flag stays off after the merge. Arming it on the vessel starts the shadow trial and, from this slice, also writes `contradicted_by` links on the vessel's episodes; that remains the Captain's decision.** Live checks once armed and restarted: L3, after a dream whose log shows `Memory contradiction:`, `SELECT trigger_kind, target_id, holder, evidence_ids FROM belief_shadow_event WHERE trigger_kind = 'ad403_episode_contradiction'` (read-only) shows one row per newly linked pair. Remaining on #2074: S3 (AD-583f), S4 (the corroboration tool).

## 13. What this does not change

- `dream_adapter.py` and its AD-403 log line; `contradiction_detector.py` and its heuristic; `types.py`.
- Recall, its weights, `Episode.confidence`; trust and the dream's trust consolidation; S1's AD-554 path and `record_divergence`.
- The ledger's schema, file, retention and reset tier.
- `config/system.yaml` and every profile: nothing arms the flag.
- No apply step (design point 4 of #2074). Nothing reads `contradicted_by` to weigh an episode.

## 14. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row (no BF).
- Epic #2073: its checklist line for #2074 is ticked only when S4 merges.

## 15. Acceptance criteria

- The 26 new cases pass and every focused file stays green.
- **Responsiveness (Revision 2):** the recorder gives the event loop a turn after every 4th link and never inside one, with one `append` (C17, Y1 and Y2 killed); a cancellation at the turn propagates and leaves the written links without rows (C18); the startup line claims only what holds (C14, R13 killed).
- **A1 (S2's surface):** off, a dream finds the contradiction and writes no link and no file (C11, D5); `init_dreaming` without the argument gives the engine None (C13).
- **A2 (AD-403):** armed, each new link is recorded with trigger, hook, target, holder, evidence id and time, through a real dream (C5, C10); a repeat dream adds no row (C10).
- **A4 (AD-403):** a real dream over a real `TrustNetwork` moves no raw score and adds no trust event (C10, D2 killed), and the new functions call no trust or confidence writer (C15).
- **Design point 3:** the link is written once, as one metadata key, with no re-embedding (C1), and recall order and scores are unchanged by it (C4).
- The preflight is green; the facade baseline changes in the two digest lines of section 5 and nowhere else.
- E1 to E4, R1 to R13, Y1, Y2, D1 to D5, W1 and W2 KILLED.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-17, origin/main `ccf2eafe`)

| Claim | Location |
|---|---|
| Base commit; issue state | `git rev-parse HEAD` = `ccf2eafed2f1571c6c5ce28c1b35b33cd9ca9752`; `gh issue view 2074`: OPEN, title "AD-1426: wire the contradiction and verification hooks that have no caller ..." |
| AD-403 detector: docstring, dataclass, id, one per shared key, sort | `cognitive/contradiction_detector.py:1-6`, `:19-34`, `:37`, `:84-123`, `:126` |
| Step 3.5 and its neighbours | `cognitive/dreaming.py:504` (`recent`), `:518-521` (trust consolidation, skills), `:523-530` (detect, count, callback), `:532-534` (Step 4) |
| Engine: type imports, class defaults, constructor, assignments | `dreaming.py:61-62`, `:104-111`, `:113-146` (`:121` callback, `:145` `emit_event_fn`), `:147-149`, `:155`, `:164-165`, `:186-189` |
| The engine's trust writes | `dreaming.py:2733-2790` (`:2759`, `:2780` `record_outcome`), `:1495` (passes the network to the emergence engine) |
| Scheduler | `dreaming.py:3246`, `:3256` (`self.engine`), `:3309` (`start`, sync), `:3317` (`stop`, async) |
| Plan-mode filter before the detector | `dreaming.py:89-101` |
| The adapter's callback | `dream_adapter.py:301-311` |
| Startup: `init_dreaming` | `startup/dreaming.py:28-32` (TYPE_CHECKING), `:37-64` (signature, `:63` `vessel_clock`), `:168` (`if episodic_memory`), `:178-208` (`DreamingEngine(...)`, `:189` callback, `:207` emitter), `:211-217` (scheduler built and started) |
| Runtime order | `runtime.py:663-668` (constructor), `:1106` (`episodic_memory`), `:3146-3151` (`build_belief_shadow`), `:3305-3332` (`init_dreaming`, `:3316` the adapter lambda), `:3333` (`dream_scheduler`), `:3786` (`finalize_startup`), `:3793` (`dream_adapter`) |
| Finalize | `startup/finalize.py:4510` (`finalize_startup`), `:4772` (`set_belief_shadow`), `:6587-6611` (`DreamAdapter`), `:6615-6619` (callback re-wiring) |
| Episodic | `cognitive/episodic.py:14` (`json`), `:52-62` (types import), `:1081-1107` (hash), `:1905-1949` (`seed`), `:2346-2365` (`get_episode_metadata`), `:2440-2492` (`get_by_ids`, `:2467-2469` read failure), `:2494-2523` (`update_episode_metadata`), `:2525` (next method), `:3432-3477` (composite score), `:4318` (`recent`), `:4442`, `:4499` (encode), `:4619`, `:4637-4643`, `:4713` (decode), `:4761-4764` (`recall_for_agent_scored`), `:4941-4962` (`recall_weighted`), `:5037` (`now = time.time()`), `:5056-5060` (recency) |
| Episode fields and helpers | `types.py:691-721`, `:806-816` (`mark_contradicted`), `:819-829` (a different field) |
| S1 recorder and store | `cognitive/belief_shadow.py:1-11`, `:15-30`, `:34-38`, `:41-53`, `:55-84`, `:86-103`, `:106-121`; `cognitive/belief_shadow_store.py:3-8`, `:37-40`, `:47-49`, `:75-103`, `:196-221` |
| Setting, declaration, census text, profile row, reference | `config_models/knowledge.py:424-440`; `cognitive/storage_declarations.py:340-363`; `tests/fixtures/ad1346_store_census.py:115`; `docs/development/config-profiles.yaml:719-731`; `docs/development/config-reference.md:727-734`; `docs/development/config-facade-baseline.yaml:3520` |
| Dream window size | `config_models/cognition.py:100-102` |
| Facade digest (Revision 1) | `scripts/check_config_facade.py:840-843` (inserts the tree's own `src`), `:976-981` (`model_json_schema`, then `digest`); `docs/development/config-facade-baseline.yaml:827`, `:3489` (the two digests) |
| Dream trust consolidation threshold (Revision 1) | `dreaming.py:2757`, `:2778` (`if count > 1:` before each `record_outcome`): C10's one pair gives one success and one failure, below both |
| Trust API | `consensus/trust.py:358`, `:372-380`, `:1037-1040`, `:1107-1120` |
| Test precedents | `tests/test_ad1326_startup_wiring.py:39-74`; `tests/test_bf941_cold_start_detector.py:83-110`, `:234-239`; `tests/test_escalation.py:681-690`; `tests/test_trust_reconcile.py:58-66`; `tests/test_ad871_provenance_envelope.py:33-42`, `:191-203`; `tests/test_dreaming.py:33-65`, `:861-872`; `tests/test_ad1426_s1_belief_shadow.py:213-224`, `:376-384` |
| Architecture baseline holds no magnitudes; the rows | `docs/development/architecture-baseline.yaml:1-6`, `:535-561` |
| Line endings | `git ls-files --eol`: `DECISIONS.md`, `PROGRESS.md`, `docs/development/config-profiles.yaml`, `docs/development/config-reference.md`, `src/probos/cognitive/belief_shadow.py`, `src/probos/cognitive/belief_shadow_store.py`, `src/probos/cognitive/dreaming.py`, `src/probos/cognitive/episodic.py`, `src/probos/cognitive/storage_declarations.py`, `src/probos/config_models/knowledge.py`, `src/probos/runtime.py`, `src/probos/startup/dreaming.py`, `tests/fixtures/ad1346_store_census.py`: all `i/lf w/crlf` (13) |
| Reference projects | `docs/research/reference-projects.md:20`, `:48`, `:50`, `:58-63` |
| BF-932's turn (Revision 2) | `utils/loop_yield.py:12-29` (`LoopYield(every).due()`); its uses `episodic.py:65`, `:70` (`_DECAY_EPISODES_PER_YIELD = 8`), `:2684-2687`; `dreaming.py:59`, `:68-69`, `:974-975`; `knowledge/records_store.py:307`, `:1629`; the module-`asyncio` stand-in precedent `tests/test_bf932_d1_dream_yields.py:285-296` |
| `to_thread` in `episodic.py` (Revision 2, section 3) | `:404`, `:575`, `:965`, `:2652` (paged migration reads and writes) |
| The startup line and the docstrings of finding 2 (base) | `belief_shadow.py:42` (class), `:120` (`logger.info`); `belief_shadow_store.py:77` (row); `storage_declarations.py:352` |

**Event-loop gap (Revision 2, review finding 1).** `G:\tmp\arch-probe-2074\test_probe_loop_gap.py`, a pytest port of the reviewer's `stored_window_probe.py` (python.exe is outside the bridge): 50 episodes stored through the public `store()`, 625 AD-403 pairs, a 2 ms heartbeat; "dream gap" is the largest gap over the whole dream, "recorder gap" the largest gap clipped to the recorder's call. One session, the oracle's `src`, `every` set by monkeypatching `_LINKS_PER_YIELD`:

| `every` | dream s | dream gap s | recorder s | recorder gap s |
|---|---|---|---|---|
| off (no recorder) | 2.59 | 0.765 (the session's first dream: model warm-up) | - | - |
| 1 | 7.00 | 0.157 | 6.35 | 0.044 |
| **4 (chosen)** | 6.29 | 0.155 | 5.66 | **0.095** |
| 8 | 6.27 | 0.189 | 5.67 | 0.167 |
| 16 | 6.14 | 0.333 | 5.57 | 0.333 |
| 32 | 6.50 | 0.791 | 5.88 | 0.791 |
| 10**9 (Revision 1's behaviour) | 6.75 | 6.098 | 6.08 | 6.070 |

The reviewer's and the orchestrator's runs of the Revision 1 candidate: off 0.640 s and 0.646 s with largest gaps 0.195 s and 0.206 s; on 6.350 s and 6.406 s with 5.814 s and 5.822 s. **Choice:** 4. The dream's own steps already give gaps of 0.155 to 0.206 s; at 4 the recorder's gap (0.095 s) stays below them, and at 8 (0.167 s) it is level with them, with no margin for a slower host (the second dream of each session ran about 5x slower: 31 to 41 s for the recorder). The cost: 156 turns for 625 links; the recorder's time did not rise measurably (5.66 s at 4, 5.67 s at 8, 6.08 s with none). What a turn can let in: another coroutine runs between two links; each link's read and write stay together, so a concurrent link to the same episode is not lost by the turn (section 18). The second dream of each session (41.2 s on the candidate, 31.3 s at 8) is a warm-up outlier, recorded and not used.

**Conditions, as the code checks them:**

| Statement | Check |
|---|---|
| the link refuses unusable ids | `not isinstance(older_id, str) or not isinstance(newer_id, str) or not older_id or not newer_id or older_id == newer_id` |
| the link refuses a missing episode | `not contradicted` (the result of `get_by_ids([older_id])`) |
| the link is already present | `linked is contradicted[0]` (`mark_contradicted` returns its input for a duplicate or empty id) |
| the link's result | what `update_episode_metadata` returns |
| the recorder skips a pair | `not isinstance(older, str) or not isinstance(newer, str) or not older or not newer or older == newer` |
| the recorder writes a row | `await episodic_memory.link_contradiction(...)` is truthy |
| the recorder gives the loop a turn | `pacer.due()` after a link: every `_LINKS_PER_YIELD` (4) links; `await asyncio.sleep(0)` (Revision 2) |
| the startup line | logged after `store.start()` returned True, the recorder about to be built |
| a similarity is null | `float(value)` raises `TypeError`, `ValueError` or `OverflowError`, or the float is not finite |
| the engine records | `contradictions` is non-empty and `self._belief_shadow is not None` |
| the engine's recorder is None | the constructor's default, or `init_dreaming`'s default, or `runtime.belief_shadow` None (`build_belief_shadow`: `config.enabled is not True` or `not await store.start()`) |

## 17. Absence Verified (2026-12-17 at `ccf2eafe`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | Nothing reads `contradicted_by` but the encoder, the decoder and `mark_contradicted` | Grep `contradicted_by` in `src`, `tests`, `scripts`, `ui/src`, `config` | `src`: `types.py:721`, `:724` (comment), `:808` (docstring), `:812`, `:815`; `episodic.py:2219` (comment), `:4499`, `:4502` (comment), `:4637-4643`, `:4713`. `tests`: `test_ad871_provenance_envelope.py` (20 lines), `test_ad1293_turn_record_reaches_episode.py:13`, `:425` (docstrings). None in `scripts`, `ui/src`, `config` | yes, by name |
| A2 | No recall score reads it | Read `_composite_recall_score` (`episodic.py:3432-3477`: similarity, strength, recency, importance, confidence, affect) and `recall_weighted`'s scoring loop (`:5036-5099`: timestamp, anchors, `tcm_vector_json`); A1's list has no hit in either range | none | yes; C4 pins it |
| A3 | One AD-403 producer | Grep `detect_contradictions\(` in `src` | `contradiction_detector.py:37` (definition), `dreaming.py:524` (the call) | yes |
| A4 | Names are free | Grep `link_contradiction\|record_episode_contradictions\|_belief_shadow\b` in `src`; Glob `tests/test_ad1426_s2*`, `prompts/ad-1426*` | `src`: `proactive.py:807`, `:835`, `:837`, `:3608-3609` (the loop's own `_belief_shadow`, another class); no test file; only S1's prompt | yes |
| A5 | No test pins a parameter list S2 breaks | Grep `signature\(DreamingEngine\|signature\(init_dreaming\|init_dreaming\(` in `tests` | `test_episode_clustering.py:664-665` (asserts one name absent), `test_bf941_cold_start_detector.py:235-238` (one name absent, one default); `init_dreaming(` callers `test_ad1326_startup_wiring.py:46`, `test_ad1375_s1b_recall_and_practice.py:217`, `test_bf941_cold_start_detector.py:90` (all keyword calls; a new defaulted keyword does not affect them) | yes |
| A6 | The AD-1346 vector-write scan does not count S2's calls | Read `tests/fixtures/ad1346_store_family_census.py:29-31`, `:46-56`: a record write needs an `ids=` keyword and a name in `add`, `upsert`, `update`, `delete` | S2's new `src` code passes no `ids=` keyword (its calls: `get_by_ids([older_id])`, `update_episode_metadata(older_id, {...})`, `json.dumps`, `setdefault`, `append`, `values`, `link_contradiction`, `min`, `sorted`, `float`, `math.isfinite`) | yes; the census test is in the focused command |
| A7 | BF-984's classification does not take the new method | Read `tests/test_bf984_recall_gate_coverage.py:7-9`, `:38-39`: public methods whose return annotation names `Episode`, `RecallScore` or `ArchiveLookupResult` | `link_contradiction` returns `bool` | yes |
| A8 | No caller of `on_contradictions` but the runtime's lambda | Grep `on_contradictions` in `src` | `dream_adapter.py:301` (definition), `runtime.py:3316`, `startup/dreaming.py:48`, `:189` (the parameter) | yes; S2 does not edit it |
| A9 | Trust is not written by the dream except consolidation | Grep `trust_network\.` in `dreaming.py` | `:2759`, `:2780`; `:1495` passes the network to `compute_emergence_metrics` (runs only with an emergence engine and a Ward Room, neither in C10) | yes |
| A10 | Engines built without the constructor reach Step 3.5 | Grep `contradiction_resolve_fn\|contradictions_found` in `tests` | `test_ad541c_retrieval_practice.py:425`, `test_dream_step_7e.py:89`, `test_dream_step_7f.py:49`, `test_fallback_learning.py:132` set the attribute on such engines; hence P-D2's class default (C16) | yes |
| A11 | Text and AST readers of the edited modules | Grep `dreaming\.py\|getsource\(DreamingEngine\|getsource\(dreaming\|episodic\.py"` in `tests` | the files of the focused command (section 8) | in the command |
| A12 | No other text pins the store's old title | Grep `would make, never applied\|each revision hook would make` outside `prompts/` | `storage_declarations.py:342`, `tests/fixtures/ad1346_store_census.py:115` | yes; both edited |

**Not established:** whether `maintenance/rebuild_episodic.py` or a warm-boot reseed from Knowledge Store files keeps `contradicted_by_json` (a Grep of `contradicted` in `src` shows no hit in `maintenance/` or `knowledge/`, so a rebuild from files would carry what the files hold, and the link is written to ChromaDB only); whether two dream cycles can run at once (a second one could interleave the read and write of one older episode and keep one of two new ids). Neither changes S2's code; both are blind spots below.

## 18. Prior Art and Blind Spots (date used: 2026-12-17)

- **Internal.** `docs/research/crew-belief-consistency.md` sections 3 and 11 (shadow-first, wire what exists): S1 adopted them; S2 follows. DECISIONS "Memory: optimize, never delete" (AD-1340): the link appends and removes nothing. `docs/research/reference-projects.md`: memory-system rows (interval 180 days) are not overdue on 2026-12-17 (Letta 2026-10-17, Memvid 2026-10-22, RAGFlow 2026-11-20, MeMo 2026-11-26, the two memory papers 2026-10-24 and 2026-10-25); no row was examined, none is edited. Considered, deferred: Hermes Agent (2026-06-06, overdue; not relevant to belief revision).
- **External** (one search; S1's sources reused). Graphiti (Zep) keeps a contradicted fact and marks it no longer current instead of deleting it, setting an event-time end (`invalid_at`) and a processing-time end (`expired_at`); one review warns against treating automatic invalidation as epistemic authority ([temporal model](https://mintlify.com/getzep/graphiti/concepts/temporal-model), [review](https://zby.github.io/commonplace/agent-memory-systems/reviews/graphiti/)). **Adapted:** the link is non-destructive and nothing weighs it; the row's `recorded_wall` is the processing time and the evidence id leads to the newer episode's own timestamp (the event time), so no new column. From a mirror and reviews, not the repository source.
- **Blind spots.**
  - **The heuristic.** AD-403 calls two episodes contradictory when their inputs overlap by word Jaccard and an outcome disagrees for the same intent and agent; a flaky tool or a changed environment gives a "contradiction" in which the older memory was right at its time. The link says "contradicted by", not "wrong", and nothing weighs it; the trial must read the rows with that in mind.
  - **Repeats.** A pair stays in the 50-episode window across dreams; the link makes repeats free (one read each, no row). A row lost to a failed `append` is not recorded again (section 3).
  - **Concurrent dreams** (not established): an interleaved read and write on one older episode could keep one of two new ids. A later dream re-links the missing one while the pair is in the window. Revision 2's turn adds points where another coroutine runs between two links, and none inside a link's read and write, so it does not open that window. The review's overlap probe (two cycles of one engine; a dream beside recall) kept both links and two rows on the Revision 1 candidate; it was not re-run on Revision 2.
  - **Rebuilds** (not established): the link lives in ChromaDB metadata; a rebuild of the vector store from files that predate the link would drop it.
  - **Dangling ids.** The newer episode may later be evicted; the older keeps its id. Nothing looks these ids up today.
  - **Plan-mode episodes** never reach the detector (`dreaming.py:89-101`), so they are never linked.
  - **Holder.** An agent id (S1's note: a callsign for a record row). An episode shared by several agents gives one row with the smallest id as holder and every agent in `detail.keys`.
  - **Arming now writes crew memory metadata.** Before S2, arming wrote only the ledger. The PR and the setting's description say so; arming stays the Captain's decision.
- **Recorded, left for later:** `belief_shadow.py:75` (S1) stores `float(match.get("similarity") or 0.0)`, which can be NaN or raise for a huge integer; S2's `_finite` is the remedy when S1's path is next touched.

## 19. Oracle (executed results, 2026-12-17)

**Tree.** `G:\tmp\arch-oracle-2074`, detached at `ccf2eafed2f1571c6c5ce28c1b35b33cd9ca9752`, prepared by the orchestrator. Every run used `d:/ProbOS/.venv/Scripts/pytest.exe <files> -o pythonpath=G:/tmp/arch-oracle-2074/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2074 -p no:randomly`. A probe asserted that `probos` imported from the oracle's `src`.

| Step | What ran | Result |
|---|---|---|
| Apply | The 22 blocks of sections 1 to 6 applied with Edit, each matching once; the new file written with Write. P-T1 and P-T2 not applied (their `YYYY-MM-DD` is the build's). | Probe `test_probe_contract_audit.py` (`G:\tmp\arch-probe-2074`) parses this contract and applies all 24 blocks (P-T1 and P-T2 included) to the base text of this worktree. Each SEARCH occurs once in the base and once at its turn, and each applied file equals the oracle's file after CRLF normalisation (the trackers are compared on the base only). The new file equals its block (459 lines). No added line holds the three substrings or a non-ASCII character: 4 passed, 0.13 s, re-run green after the campaign. |
| New file | `tests/test_ad1426_s2_episode_contradictions.py` | 24 passed, 30.43 s (C14 15.90 s, C1 9.42 s, the rest under 0.5 s). After the campaign: 24 passed, 25.80 s. |
| B1 | The oracle's new file against the base `src` (`pythonpath` = this worktree's `src`) | 23 failed, 1 passed, 23.28 s. Failures: `AttributeError` on `link_contradiction`, `record_episode_contradictions` and `_belief_shadow`, and `TypeError` on `belief_shadow=`. C15 passed only because it parses the oracle's source through `__file__` (section 8). |
| Focused command | The 34 files of section 8 | 1056 passed, 1 failed, 328.49 s. The failure is `test_ad1270e1_config_facade.py::test_check_is_green_on_the_committed_baseline`: `facade-schema-digest` for `BeliefRevisionConfig` and `SystemConfig`. Revision 1, item 1. Slowest: `test_ad1256_store_registry.py` two cases of 20.5 s and 20.0 s, `test_ad1185_config_profiles.py` 14.2 s. |
| Config | Reference row: written by hand as P-C1's REPLACE joined into one line. Facade: the two digests the failing check printed, written into `config-facade-baseline.yaml:827` and `:3489`. Then `test_ad1270e1_config_facade.py` and `test_config_reference_current.py`. | 145 passed, 7.37 s. `test_the_reference_matches_the_models` confirms the hand-written row equals the generator's output. The facade check's real subprocess `--check` is green with those two lines changed and no other. |
| Probes (rules e to h) | `test_probe_real_dream.py`: real `EpisodicMemory`, real ledger, real `DreamingEngine`, two dreams each | (1) 24 contradicting pairs in one window: 24 and 24 found, 24 rows, every older episode linked to its own newer one only; dreams 0.924 s and 0.843 s. The dream's own consolidation moves trust here (alpha 3.0 -> 3.2, beta 2.0 -> 2.2), the same armed as off: S2 adds no movement. (2) A pair shared by two agents: 2 contradictions, 1 row, holder `agent-b`, both keys in `detail`, similarity 1.0. (3) A 128,889-character input pair: linked, 1 row, the text not in the row, dream 0.061 s. 3 passed, 12.73 s. |
| Counts and boundaries | C3 at 6 and 24 pairs; C2; C8 | As asserted: a new link costs 2 reads and 1 write; a repeat costs 1 read and no write. The 100,000-character id and the missing id give 2 reads and no write. NaN, both infinities, `10**400`, `"high"` and None are stored as null; a 10,000-character intent is stored whole. |

**Mutants (all 23 run; all KILLED).** Each mutant was an exact-line Edit in the oracle tree. Only the named killers ran (with `-k`; K1 is a superset of each selection), then an Edit restored the line. The audit probe proved the restoration: every edited file equals base plus blocks. This is not the campaign of record (no sha256 was taken); the orchestrator's campaign is.

| # | Failed | # | Failed |
|---|---|---|---|
| E1 | C2 (`('ep-old', 'ep-old')` linked) | R8 | C8 (nan, inf, -inf) |
| E2 | C2 (`IndexError`) | R9 | C8 (`10**400`) |
| E3 | C1, C3[6], C3[24], C10 | R10 | C9 (C12 stays green: the store's `append` logs and returns 0 itself) |
| E4 | C1 | R11 | C5 |
| R1 | C7 | R12 | C5 |
| R2 | C5 | D1 | C10, C12 |
| R3 | C5, C6, C9, C15 | D2 | C10 (beta 2.0 -> 3.75) |
| R4 | C5, C8 (all 8), C10 | D3 | C10, C13, C14 (the process stayed alive; section 8) |
| R5 | C5 | D4 | C16 only (with 139 cases of the new file and the `__new__` engine files green) |
| R6 | C5 | D5 | C11 (`AttributeError` on None) |
| R7 | C5 | W1 | C13 |
| | | W2 | C14 (the process stayed alive; section 8) |

**Not run, and why.** These were outside the bridge's allowlist (`python.exe` runs only `ad_ceiling.py`; `git add` is not allowed):
- `scripts/run_test_gate.py --preflight-only` and the staging it needs;
- the scripts `gen_config_reference.py`, `check_config_facade.py --update-baseline` and `gen_ad_ledger.py`. Their outputs were checked through the tests above; the ledger pair and P-T1/P-T2 were not exercised beyond the single match;
- `git diff --check`.

The whole focused command was not re-run after the baseline change; the one file that failed passed in full afterwards.

## Revision 1, 2026-12-17 (after the oracle run of section 19; the decisions are the Architect's)

1. **The facade baseline moves; the contract said it would not.** `check_config_facade.py` digests `model_json_schema`, which holds each field's description (`scripts/check_config_facade.py:976-981`), so P-C1 changes the `BeliefRevisionConfig` and `SystemConfig` digests. Read back: the focused command's one failure, then 145 passed with the two lines replaced. Changed:
   - section 4: the code commit has 13 paths, adding `docs/development/config-facade-baseline.yaml`;
   - section 5: May gains `--update-baseline`, and the hard stop names the exact two-line diff;
   - section 6: the P-C1 note;
   - section 8: the preflight expectation;
   - section 9: step 2, and step 6 now expects 17 files;
   - section 10: step 1;
   - section 15;
   - section 16: one row.

   P-C1 stays: without it the setting's description would still say arming applies nothing, which S2's link makes untrue.
2. **The new test file held `resolv`** (`Path(__file__).resolve()`), which section 4's last paragraph rejects. Section 7 now uses `Path(__file__).absolute()`. Read back: the audit probe's "new file equals its block" and the 24 cases are green after the change.
3. **Size measured** (the header): 600 lines added before the trackers, 611 with them.
4. **B1 measured** (section 8): 23 red; C15's pass in the harness is explained.
5. **Mutant runs that stay alive** (section 8): under D3 and W2 the process printed its failures and did not exit. The campaign needs a timeout, and the summary line decides KILLED.
6. **C10's trust premise named** (section 16): one pair stays below the consolidation threshold (`dreaming.py:2757`, `:2778`), so C10 can require no movement at all. The probe at 24 pairs shows armed equals off when consolidation does act.
7. **Two prose words** of this contract are reworded to avoid the three substrings (section 3, "S1 set the per-pair API"; section 18, "Nothing looks these ids up today").

Unchanged: the code of sections 1 to 6, every other line of the test file, the 24 cases, the mutation table's rows and killers (each named killer failed), and the design (`Design: holds`).

## Revision 2, 2026-12-17 (review round 1, `gpt-6.1-sol`: findings 1 and 2 repaired, 3 and 4 recorded; the decisions are the Architect's)

1. **Finding 1 (P2, ordinary reach): the recorder held the event loop for seconds.** At a default 50-episode window of 625 pairs every link is synchronous ChromaDB work, so the loop got no turn for about 6 s. Repair: BF-932's `LoopYield` in `record_episode_contradictions`, a turn (`await asyncio.sleep(0)`) after every 4th link, never inside a link; the one `append` after the last link is kept. `every` = 4 is chosen from the measured gap (section 16, "Event-loop gap": the recorder's gap is 6.070 s without the turn, 0.095 s at 4 and 0.167 s at 8, against the dream's own 0.155 to 0.206 s). The cancellation consequence is stated once, in the docstring and section 3. Changed: P-R2 (`import asyncio`, the `LoopYield` import), P-R3 (`_LINKS_PER_YIELD = 4`), P-R4 (the docstring's last sentences and the loop); section 1 (the constant); section 3 (the recorder bullet; the batched-read rejection no longer says "a dream finds few pairs"; a `to_thread` rejection added); section 8 (the counts paragraph no longer says 6 pairs is above a window's yield; rows Y1, Y2); section 11; section 12; section 15; section 16; section 18 (concurrent dreams); P-T1 (one sentence); P-T2 (the batched-read rejection). Tests: C17 pins the order link x4, turn, link x4, turn, link x2, one append (stand-ins for the links, the store and the module's `asyncio`, as `tests/test_bf932_d1_dream_yields.py:285-296` does); C18 cancels at the first turn with a real `EpisodicMemory` and the real ledger: `CancelledError` propagates, no warning is logged, the four links written stay without rows, and a second call writes one row, for the fifth pair only. "Never inside one" is pinned by C17's order for the recorder and by C15's exact call set for `link_contradiction` (no `sleep`).
2. **Finding 2 (P3, ordinary reach): the startup line said "nothing it records is applied".** P-R5 replaces it with "no confidence, recall weight or trust value is changed"; C14 now asserts the line (R13 kills the old text). The claim-family sweep, a closed list:
   - **Patterns:** `applied`, `[Nn]othing`, `[Nn]ever`, `\b[Oo]nly\b`, plus `would-be` (the same claim: a row describes a change not made). Case-sensitive Grep, as written.
   - **Places searched:** this contract (all sections, P-T1, P-T2, section 12); the candidate's `belief_shadow.py` and `belief_shadow_store.py` (whole); `config_models/knowledge.py:424-441` (the setting); `storage_declarations.py:340-364` (the declaration); `tests/fixtures/ad1346_store_census.py:115`; `docs/development/config-profiles.yaml:719-731`; `PROGRESS.md`, `DECISIONS.md` and `config-reference.md` for `AD-1426.*(applied|[Nn]othing|[Nn]ever)`.
   - **Changed (5):** `belief_shadow.py:120` (base) the startup line (P-R5); `belief_shadow.py:42` (base) the class docstring "Writes would-be changes" (P-R6); `belief_shadow_store.py:77` (base) the row docstring "One would-be change" (P-L2); `storage_declarations.py:352` "one ... row per would-be change" (P-S2, now three lines); this contract's R10 property "the recorder raises nothing" (now "no `Exception`": a `CancelledError` can now propagate).
   - **Kept, each true at its line:** `belief_shadow.py` P-R1 ("`record_divergence` (S1) ... applies nothing": S1's path writes rows only), `:12` ("never sums rows"), `build_belief_shadow`'s docstring ("building nothing", "nothing is recorded": the recorder is None); `belief_shadow_store.py:3-9` (P-L1: "no confidence, recall weight or trust value", "before any weight is applied"), `:12`, `:15`, `:82` ("never content": S2's `detail` holds intents, agent ids, outcomes and a similarity), `:156`, `:164`, `:173`, `:181`, `:188` ("nothing is recorded": a store that does not start gives no recorder, so no link either), `:201`; the setting's description (P-C1: S1 "recorded and not applied"; off "writes no link"); `storage_declarations.py:358` ("Built only while"), `:361` ("never written": S1's version check); `config-profiles.yaml:726` (S1's notebook-seam case: "OFF, nothing is built ... the path emits what it emits armed", true of that path); P-D5's and P-W5's comments; P-T1 ("nothing is re-embedded", "Nothing while ... off"); P-T2 ("a link that nothing weighs yet", "a repeat changes nothing"); section 12 (no hit stronger than the code); S1's dated entries `PROGRESS.md:43`, `DECISIONS.md:61` and the base `config-reference.md:733` (S1's record; the reference row is regenerated from P-C1). The contract's other hits are base facts (sections 0, 2, 17) or process text.
3. **Recorded, not repaired (for S3, the next slice that touches the recorder):**
   - **Finding 3 (P3, injected only):** the docstring's "a failure is logged as a warning and gives 0" does not cover the real `EpisodicMemory`, which turns a storage exception into False with a DEBUG line (`episodic.py:2467-2469` for `get_by_ids`; `update_episode_metadata` likewise): that pair gives no row and no warning. Reach: an injected collection failure; the docstring sentence is unchanged (P-R4 keeps it word for word).
   - **Finding 4 (P3, injected only):** `_finite` stores a numeric string or numeric bytes (`"0.875"`) as its number, so "a non-number ... is stored as null" (section 3, Inputs) is stronger than "a value `float()` refuses". Reach: the production detector passes floats (`contradiction_detector.py:100-123`). No sentence changed.
4. **Size** (the header): 687 lines added before the trackers, 698 with them, 87 over the 600-line guide; the repair's own lines are the excess (17 source, 70 test).
5. **PR text** (section 12, rewritten here for the counts): its first line held the status word `open`, which section 4 rejects in PR text; it now reads "S3 and S4 of #2074 follow". Found by a Grep of section 4's status words over this contract, not by the review.
6. **Counts:** 18 functions, 26 cases (C17, C18 new); 26 mutation rows (R13, Y1, Y2 new); 27 labelled blocks (P-R5, P-R6, P-L2 new); the focused command is unchanged (34 files); the code commit's 13 paths and the staging checkpoint's 17 files are unchanged.

**Executed read-back (oracle `G:\tmp\arch-oracle-2074`, the Revision 1 candidate plus this delta; the invocation of section 19):**

| Step | Result |
|---|---|
| Audit probe `test_probe_contract_audit.py` (its block count raised from 24 to 27) | 4 passed, 0.14 s: each of the 27 SEARCH blocks occurs once in the base and once at its turn; each applied file equals the oracle's; the new file equals section 7's block (529 lines); no added line holds the three substrings or a non-ASCII character. Numstat: +166 -23 with the trackers. |
| New file | 26 passed, 18.86 s (C14 9.79 s, C1 5.80 s). |
| Focused command (34 files) plus `tests/test_bf932_d1_dream_yields.py` (the `LoopYield` tests) | 1081 passed, 0 failed, 284.43 s. Revision 1's 34 files gave 1057 at the build; +2 new cases; the added file gives the rest. It includes `test_ad1426_s1_belief_shadow.py`, `test_dreaming.py`, the store registry and the AD-1346 censuses (the declaration's text changed) and `test_layer_boundaries.py` (the new `probos.utils` import). |
| Loop-gap probe `test_probe_loop_gap.py` | Before, on the Revision 1 candidate: recorder gap 41.23 s (the session's second dream, slowed about 5x by warm-up; off 1.103 s), so Revision 1's warm figure is taken at `every` = 10**9 in the after-session: 6.070 s, which matches the review's 5.814 s and 5.822 s. After: 0.095 s at 4 (chosen), 0.167 s at 8; the full table is in section 16. 8 passed, 101.21 s. |
| Y1 `if False:` | KILLED: C17 (order differs at index 4), C18 (`DID NOT RAISE CancelledError`); 2 failed, 6.87 s |
| Y2 `_LINKS_PER_YIELD = 10**9` | KILLED: C17, C18; 2 failed, 6.74 s |
| R13 the old startup text | KILLED: C14 (`assert 'no confidence, recall weight or trust value is changed' in ...`); 1 failed, 16.22 s; the process stayed alive after the summary (section 8) |

Each mutant was an exact-line Edit restored by an Edit; the audit probe, run after the three, proves the restoration. Not run (bridge): `run_test_gate.py --preflight-only`, the generators, `git diff --check`, `git diff --numstat` on the oracle; the review's other probes (`consumer_probes.py`, `concurrency_probe.py`, `startup_probe.py`) were not re-run.

**Delta for the Builder** (to the Revision 1 candidate; CRLF working tree, match after normalising):

- `src/probos/cognitive/belief_shadow.py`, five edits:
  1. SEARCH
     ```python
     from __future__ import annotations

     import logging
     ```
     REPLACE
     ```python
     from __future__ import annotations

     import asyncio
     import logging
     ```
  2. SEARCH
     ```python
         BeliefShadowRow,
         BeliefShadowStore,
     )

     if TYPE_CHECKING:
     ```
     REPLACE
     ```python
         BeliefShadowRow,
         BeliefShadowStore,
     )
     from probos.utils.loop_yield import LoopYield  # BF-932

     if TYPE_CHECKING:
     ```
  3. SEARCH
     ```python
     TARGET_EPISODE = "episode"
     """``target_kind`` of an episode id."""
     ```
     REPLACE: the same two lines, then a blank line and the three lines `# AD-1426 S2: each link ...`, `# gives the event loop ...`, `_LINKS_PER_YIELD = 4` exactly as in P-R3's REPLACE.
  4. In `record_episode_contradictions`: the docstring's last three lines and the loop, Revision 1's text (the SEARCH) to P-R4's REPLACE text for the same lines: SEARCH
     ```python
             ``Exception``: a failure is logged as a warning and gives 0. A link written before a failure, or before an
             ``append`` that fails (it logs and returns 0), stays without its row.
             """
     ```
     REPLACE
     ```python
             ``Exception``: a failure is logged as a warning and gives 0. After every ``_LINKS_PER_YIELD``-th link the
             loop awaits ``asyncio.sleep(0)``: between two links, never inside one. A link written before a failure,
             before an ``append`` that fails (it logs and returns 0), or before a cancellation at that ``await``
             (``CancelledError`` is not an ``Exception``, so it propagates) stays without its row.
             """
     ```
     and SEARCH
     ```python
                 rows: list[BeliefShadowRow] = []
                 for group in pairs.values():
                     first = group[0]
                     if await episodic_memory.link_contradiction(first.older_episode_id, first.newer_episode_id):
                         rows.append(self._episode_row(now, group))
                 return await self._store.append(rows)
     ```
     REPLACE
     ```python
                 rows: list[BeliefShadowRow] = []
                 pacer = LoopYield(_LINKS_PER_YIELD)
                 for group in pairs.values():
                     first = group[0]
                     if await episodic_memory.link_contradiction(first.older_episode_id, first.newer_episode_id):
                         rows.append(self._episode_row(now, group))
                     if pacer.due():
                         await asyncio.sleep(0)  # between two links, never inside one
                 return await self._store.append(rows)
     ```
  5. P-R5 and P-R6 as written in section 6 (their SEARCH text is unchanged by Revision 1).
- `src/probos/cognitive/belief_shadow_store.py`: P-L2 as written.
- `src/probos/cognitive/storage_declarations.py`: SEARCH `            "Append-only: one belief_shadow_event row per would-be change, and no UPDATE. Each append deletes "` REPLACE `            "Append-only: one belief_shadow_event row per recorded change, and no UPDATE. Each append deletes "` (one line; Revision 1's two lines of P-S2 are already in place).
- `tests/test_ad1426_s2_episode_contradictions.py`: **replaced whole** by section 7's block (529 lines).
- Trackers: P-T1 and P-T2 as now written (if already applied: P-T1's Change bullet gains `It gives the event loop a turn every 4 links.` after `no episode text.`, and its Tests line reads `18 functions, 26 cases`; P-T2's Rejected bullet's batched-read clause reads as now written); then `gen_ad_ledger.py` and `--check`.
- No other file changes: the setting's description, the config reference and the facade baseline are unchanged from Revision 1 (no `schema_sha256` moves).

Then: `pytest --collect-only` lists 26; run the focused command; run the whole 26-row campaign (R13, Y1 and Y2 are new; the 23 Revision 1 rows' anchors are unchanged, but the test file that killed them is replaced and `belief_shadow.py` differs, so the earlier campaign does not carry over).

Design: holds. The repair adds a turn inside the recorder's loop and changes no interface, trigger, row, wiring or flag; S1's API and the 5-method count stand.
