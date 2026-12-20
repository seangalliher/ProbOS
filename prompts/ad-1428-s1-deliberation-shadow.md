# AD-1428 S1 (#2076): each group chat fan-out is measured in a shadow store (round-0 spread against the final spread, the first converged round, dissent at the end) and nothing a chat does changes

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (amendment round 1: review findings F1 to F9 and the stale part 3 row)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (amendment round 2: the measure on a worker thread, the store's writer lock, a participant bound in place of the reply cap, outcome-only deadline tests)
**Status:** ready to apply after the executed-oracle call (section 19). The first candidate's tests ran once (part 3 table); the cases the two amendments add or change and the mutation campaign are not executed. **Owning issue:** #2076 (AD-1428), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2076`; S2 is built in the same batch, and S3, S3b, S4 and the Captain's three decisions remain, so the issue stays in progress after this PR.
**Base:** main `862ea38d3ff45b04cdefdc14083d59ccb76a97f5` (2026-12-19, the merge of PR #2204). Every line anchor below is from that tree; the anchors of the design comment (7841348940, at `59093b6a`) were re-read here and hold (section 16). The batch is built after #1929, so the orchestrator re-verifies every SEARCH at the real base (section 13 names the files #1929 also changes).
**Number:** AD-1428, assigned in the title of #2076. No BF. (`scripts/ad_ceiling.py` on this tree: ceiling AD-1433, next AD-1434; nothing is allocated here.)
**Kind:** new capability, shadow-only. With the flag off (the default) no file is created and the fan-out adds no await; armed, it writes at most one row per fan-out (the store module docstring says when none) and changes no reply, message, trust value, weight, turn or ending.
**License posture:** no new dependency; SQLite through the existing `ConnectionFactory`.
**Estimated size:** about 420 production lines (two new modules about 375; edits about 45, in 18 SEARCH and REPLACE blocks) and about 640 test lines in one new file, plus two regenerated documents. Above the design comment's 500 lines; section 3 says why it is not split.
**Estimated tests:** 30 collected in one new file (none existed only for a release alias); one census row and two counts in the AD-1346 store census; three pinned config observations updated; none removed.
**Text:** all new text is ASCII. No added prose line (comment, docstring, log text, tracker, commit or PR text, this contract) holds the reviewers' three banned stems; a code line that calls an existing API by its own name may (section 4).

## 1. Interface

| Item | Value |
|---|---|
| Settings | `GroupChatConfig.deliberation_metrics_enabled: bool = False`, `deliberation_metrics_retention_days: int = Field(default=90, ge=1)` (`config_models/experience.py`, after `force_facilitation_min` at `:594`) |
| Pure measure | `probos.cognitive.deliberation_metrics`: `DeliberationMeasure` (frozen), `reply_spread(texts) -> float \| None`, `measure_deliberation(replies, round_ends, *, facilitator, convergence_window, max_participants=MAX_SPREAD_PARTICIPANTS) -> DeliberationMeasure`; constant `MAX_SPREAD_PARTICIPANTS` |
| Store | `probos.cognitive.deliberation_shadow_store.DeliberationShadowStore(*, db_path, retention_days, connection_factory=None, wall_fn=time.time)`: `ready`, `start() -> bool`, `append(row) -> bool` (under the store's writer lock), `record(config, *, thread_id, replies, round_ends, convergence_window) -> bool` (measures on a worker thread; raises no `Exception`), `read() -> list[DeliberationShadowRow]`; constants `RECORD_TIMEOUT_SECONDS`, `BUSY_TIMEOUT_MS`; `build_deliberation_shadow(config, *, data_dir) -> DeliberationShadowStore \| None`; file `deliberation_shadow.db`, declared as `cognitive.deliberation-shadow` |
| Facilitator | `ChatFacilitator.convergence_threshold` (new read-only property: the value `is_converged` compares with) |
| Release helper | the store's own module-level `_release(db)` (section 3); AD-1426's module is not edited |
| Built at | `ProbOSRuntime.start`, right after `self.belief_shadow` (`runtime.py:3149-3152`), as `self.deliberation_shadow` |
| Read at | `group_chat_fanout` (`routers/thread_fanout.py:1558`), after `_observe_conversation_corrections` (`:1852`) |
| Stopped by | nothing: no connection is held between calls, so `shutdown()` gains no step |
| Reset | tier 2 removes `deliberation_shadow.db`; tier 1 keeps it |
| Receipt label | `ad-1428-s1` (the batch gate covers S1 and S2: section 10) |

**The row** (`deliberation_shadow_event`, one per measured fan-out): `recorded_wall`, `thread_id`, `reply_count`, `participant_count`, `round_count`, `round0_spread`, `final_spread`, `first_converged_round`, `converged_final`, `dissent_count`, `spreads_measured`, `convergence_threshold`, `convergence_window`. No reply text, callsign or agent id.

## 2. Problem

| Item | Evidence (main `862ea38d3`) | Consequence |
|---|---|---|
| Nothing measures deliberation | section 17, A1 (no `dissent`, spread or time-to-agreement measure in `src/probos`) | #2076's acceptance "baseline measurements are recorded before any change is enabled" cannot be met |
| Round 0 is already blind | `thread_fanout.py:575-578` (docstring: round 0's window ends before the Captain's message; cascade rounds read the full transcript), `:1695-1710` | The baseline can show whether spread collapses after round 0 before a blind-round mode is built |
| Convergence has one definition | `cognitive/chat_facilitator.py:333-352` `is_converged` (mean pairwise Jaccard of word sets over at least `min_messages` turns from at least `min_agents` agents, against the threshold); AD-958 reads it over the fan-out's semantic replies, last `_CONVERGENCE_WINDOW` (`thread_fanout.py:76`, `cognitive/conversation_trust.py:77-79`) | S1 reads the same predicate over the same window, so the shadow and the credit cannot disagree |
| Round boundaries are not kept | `semantic_replies` is one flat list extended by each round (`thread_fanout.py:1101-1106`) | S1 records where each round ends (two lines in `group_chat_fanout`) |

## 3. Solution

- **Flag.** `group_chat.deliberation_metrics_enabled`, default False. Off: `build_deliberation_shadow` returns None before it builds anything, `runtime.deliberation_shadow` is None, and the call site skips the await. No file is created.
- **Measure (pure, no LLM, no I/O).** The unit of an opinion is one reply's convergence text read as a word set (`text_to_words`), the text and reading AD-915 and AD-958 use; the spread of a set of replies is 1 minus their mean pairwise Jaccard; convergence is `ChatFacilitator.is_converged`, built by `ChatFacilitator.from_config` as AD-958 builds it, over the last 12 replies, as AD-958 reads them. **What the numbers mean and what they do not: the module docstring of Section 2 is their one home.**
  - `round0_spread`: each participant's last round-0 reply. `final_spread`: each participant's latest reply. `first_converged_round`: the first round k (from 0) whose replies through round k converge. `converged_final`: the reading AD-958 makes. `dissent_count`: when the chat ends converged, the participants whose latest reply's mean Jaccard to the other participants' latest replies is below the facilitator's threshold; None otherwise. No function in `src/probos` defines a converged cluster (section 17, A2); this is the per-participant reading on the facilitator's own primitives and threshold, made only when the facilitator's predicate holds.
- **Hook.** After AD-958's two hooks, `group_chat_fanout` reads `runtime.deliberation_shadow`; when it is set and the thread is not a task room, it awaits `record(...)` with the fan-out's `semantic_replies`, the round ends and `_CONVERGENCE_WINDOW`. `record` measures on a worker thread (`asyncio.to_thread`) and appends under the store's writer lock, all inside one `RECORD_TIMEOUT_SECONDS` deadline, and raises no `Exception`. Every fan-out it measures keeps its counts and convergence readings; above `MAX_SPREAD_PARTICIPANTS` distinct participants the quadratic figures are omitted and the row says so (`spreads_measured`; the measure module states the rule). Each connection the store opens sets `BUSY_TIMEOUT_MS`, for a lock held outside the writer lock. What the deadline cannot interrupt is stated once, in the store module docstring. A cancellation propagates as at every other await of the fan-out. Awaits added: none off; one armed, inside which the store awaits the measure's thread, the writer lock and at most six calls on aiosqlite's own thread (connect, busy timeout, insert, prune, commit, release).
- **Store.** As AD-1426's store: a connection per call through the `ConnectionFactory`, released before return; `start()` reads `PRAGMA user_version` first and refuses another version, a version-0 file holding schema objects, or a version-1 file it cannot write (a write transaction that deletes no row, rolled back, proves it); `append()`, holding the store's writer lock, inserts and prunes rows older than the retention in one transaction. **Growth** is one small row per measured non-task fan-out while armed, including agent-initiated kickoffs (`proactive.py:4861` awaits the same `group_chat_fanout`; `config/system.yaml:2525` arms them), bounded by the retention. **Unwritable file:** `start()` returns False (logged) and the runtime holds None; a later failure makes `append()` return False (logged); the chat is unaffected either way.
- **Release helper.** The store releases each connection in its own helper `_release`, whose warning names AD-1428's store and the exception type; no edit to AD-1426's module (section 20, Q1).
- **Edge cases, each with a test (section 7):** one reply (counts, no spread, no convergence, no dissent); no reply (counts 0); a chat that never converges (`first_converged_round` and `dissent_count` None); a Captain message during the cascade (not measured: `semantic_replies` holds agent replies only, and that Captain turn's own fan-out writes its own row); a cascade round that raises (the rounds before it are recorded; `thread_fanout.py:1838-1843` already ends the loop); a fan-out cancelled during its rounds (no row; the cancellation propagates; AD-958's hooks are not reached either, C17); a fan-out cancelled at the shadow's await (the cancellation propagates; AD-958's hooks have already run and their effects stand; a row may or may not exist, as the append had or had not committed, C22); an agent listed twice in one round (its last round-0 reply is its one opinion, C20); a fan-out of more distinct participants than `MAX_SPREAD_PARTICIPANTS` (its row is written with the counts and readings, the spreads and the dissent count None and `spreads_measured` false, C21); a measure that outlasts the deadline (abandoned, no row, the event loop free meanwhile, the caller's later changes unseen, C23); a deadline while a statement runs (`record()` returns after the release, C24); two fan-outs appending at once (both written, C25); a version-1 file that cannot be written (`start()` refuses, C19); a task room (not measured, as AD-958 skips it at `:1234-1235`).
- **Trust.** Nothing in S1 calls a trust or Hebbian method; S2's census proves it for every module.

Why S1 is not split (18 SEARCH and REPLACE blocks plus 3 new files, section 9): a store merged without its producer would declare a file nothing writes, and the seam tests (real fan-out to stored row; off emits what armed emits) need both halves in one candidate. The overage over the design comment's estimate is the bookkeeping the store registry, the SQL-write census, the config facade and the profile contract require (nine one-line or near-one-line blocks), and tests. If the orchestrator still wants two candidates, the cut is between milestone M1 and M2 (section 9); M1 alone would leave a declared store whose notes name a builder that does not exist yet.

Heavier designs rejected:
- **A table in `belief_shadow.db`:** its trigger-kind CHECK (`belief_shadow_store.py:45-61`) would widen, and another owner's lifecycle would carry this one (the design comment's decision).
- **Replaying the facilitator's in-round gate:** it needs `_fan_one_round` to return its `FacilitationResult`, a change to the function both rounds call; the gate also reads earlier turns, which a measure of one fan-out should not.
- **An LLM or embedding stance reading:** the LLM-independence rule; a cost per chat.
- **A writer task or queue:** one row per measured fan-out; a bounded inline write leaves nothing to stop at shutdown.
- **Rows per participant:** a list of who dissented is a list someone could later score (Watchman rule 5); the count answers the baseline.
- **An event-log category:** seven-day default retention and a shared row cap (AD-1426 section 3).

## 4. Operation order and commits

Stage explicit paths only (the census table module is under `tests/` and its path holds a banned stem, so it is staged with the glob below). Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2076.`. Commit subjects carry no `AD-` or `BF-` token. No added prose line (comment, docstring, log text, tracker, commit or PR text, this contract) holds the stems f-i-x, c-l-o-s or r-e-s-o-l-v in any case; a Python code line that calls an existing API by its own name may (the orchestrator's Q1 decision: nothing in `scripts/`, `.github/` or `tests/` parses code for them, and `scripts/gen_ad_ledger.py:127-131` reads tracker and commit text only). Tracker and commit text also holds none of the status words `gen_ad_ledger.py:127-131` matches.

1. **Contract.** Subject: `Build prompt for the deliberation shadow (#2076)`. Path: `prompts/ad-1428-s1-deliberation-shadow.md`.
2. **Apply** sections 6 and 7 (M1 then M2, section 9), then run section 8.
3. **One Diff Reviewer round** for the S1 and S2 batch (section 11).
4. **Commits.**
   - **Code.** Subject: `Each group chat fan-out is measured in a shadow store and nothing a chat does changes`. Paths:
     - `src/probos/cognitive/deliberation_metrics.py` (new)
     - `src/probos/cognitive/deliberation_shadow_store.py` (new)
     - `src/probos/cognitive/chat_facilitator.py`
     - `src/probos/cognitive/storage_declarations.py`
     - `src/probos/config_models/experience.py`
     - `src/probos/routers/thread_fanout.py`
     - `src/probos/runtime.py`
     - `src/probos/__main__.py`
     - `tests/test_ad1428_s1_deliberation_shadow.py` (new)
     - the census table: `git add -- ":(glob)tests/*/ad1346_store_census.py"`
     - `tests/test_ad1346_admission_store_census.py`
     - `tests/test_ad1270e2c_experience_models.py`
     - `tests/test_ad1270e1_config_facade.py`
     - `tests/test_ad1152_agentic_correlation.py`
     - `docs/development/config-profiles.yaml`
     - `docs/development/config-reference.md` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py`)
     - `docs/development/config-facade-baseline.yaml` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline`)
   - **Trackers.** Subject: `Trackers: the deliberation shadow (#2076)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 10, once for the batch), then the PR (section 12).

## 5. Application: may and may not

- **May:** apply the blocks of section 6 and the tests of section 7; run the focused commands, the checks and regenerations of section 8, the mutation campaign, `gen_ad_ledger.py`, `git diff --check`.
- **May not:** edit `config/system.yaml` (arming the flag is the Captain's decision 2; AD-958's arming is his decision 1); edit `cognitive/conversation_trust.py`, `_fan_one_round` or any trust or Hebbian code; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising line endings;
  - a focused test red outside the new file;
  - a red check of section 8 that its regeneration command does not clear;
  - `DeliberationShadowStore` with more than 6 direct methods (the property counts);
  - the seam premise red (C13: the cascade does not give four replies in two rounds): report the replies and rounds; do not change the texts or the config to force it;
  - C17 red because some layer swallows the cancellation: report the layer; do not loosen the assertion;
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: settings (P-C1), `src/probos/config_models/experience.py` (`:592-597`)

SEARCH:
```python
    scale_aware_facilitation_enabled: bool = False
    facilitation_gate_threshold: int = Field(default=5, ge=2)
    force_facilitation_min: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _validate_conversation_trust(self) -> "GroupChatConfig":
```
REPLACE:
```python
    scale_aware_facilitation_enabled: bool = False
    facilitation_gate_threshold: int = Field(default=5, ge=2)
    force_facilitation_min: int = Field(default=0, ge=0)
    # AD-1428 S1 (#2076): the deliberation shadow. While on, each group chat fan-out that is not a task room writes
    # at most one row to deliberation_shadow.db (cognitive/deliberation_metrics.py states what it measures and what
    # it does not). A measurement no agent sees: no reply, trust value, weight, turn or ending changes. Default off;
    # the Captain arms it to start the baseline. Rows older than the retention are deleted at each write.
    deliberation_metrics_enabled: bool = False
    deliberation_metrics_retention_days: int = Field(default=90, ge=1)

    @model_validator(mode="after")
    def _validate_conversation_trust(self) -> "GroupChatConfig":
```

### Section 2: the measure (new file, full text), `src/probos/cognitive/deliberation_metrics.py`

```python
"""AD-1428 S1 (#2076): how one group chat fan-out's replies spread and converge, measured without an LLM.

The unit of an opinion is one reply's convergence text, read as a set of lowercase words (``text_to_words``): the
text and the reading the AD-915 facilitator and the AD-958 credit use. The spread of a set of replies is 1 minus
their mean pairwise Jaccard similarity (``jaccard_similarity``): 0.0 when every reply uses the same words, 1.0 when
no two share a word, None for fewer than two replies. Convergence is the facilitator's own
``ChatFacilitator.is_converged`` over the last ``convergence_window`` replies, the window AD-958 reads, so this
measure and that credit cannot disagree about whether a fan-out converged.

- ``round0_spread``: each participant's last reply of round 0. A roster that lists an agent twice dispatches it
  twice in one round; its replies count as one opinion, the later one, as in the final spread.
- ``final_spread``: each participant's latest reply. A reply without an agent id is no participant's and is counted
  in neither spread.
- ``first_converged_round``: the first round k, counted from 0, whose replies through round k converge; None if none.
- ``converged_final``: the reading over all the replies.
- ``dissent_count``: when ``converged_final`` holds, the participants whose latest reply's mean Jaccard to the other
  participants' latest replies is below the facilitator's threshold; None otherwise.
- ``spreads_measured``: False when more than ``max_participants`` participants spoke; the two spreads and the dissent
  count are then None because they were not computed, while the counts and the convergence readings stand. True
  otherwise, including when one of those figures is None for its own reason above.

Limits, stated once here: the measure reads wording, not stance. Two replies that agree in other words read as
spread, and two that disagree in shared words read as converged; one model behind every crew member makes wording
alike whatever the evidence. A member who declines ([NO_RESPONSE]) gives no reply, so silent dissent is not seen.
The fan-out's own gate reads the persisted thread, earlier turns included; this measure reads one fan-out's replies,
so it does not replay the gate. The figures compare fan-outs over time; they are no verdict on a chat or on a crew
member, and the dissent figure is a count, never a name.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from probos.cognitive.similarity import jaccard_similarity, text_to_words

if TYPE_CHECKING:
    from probos.cognitive.chat_facilitator import ChatFacilitator

MAX_SPREAD_PARTICIPANTS = 32
"""The default ``max_participants``: the most distinct participants whose two spreads and dissent count are computed.
Their cost grows with the square of the participants (each spread reads p(p-1)/2 pairs, the dissent count p(p-1)),
while each convergence reading reads at most the window, whatever the reply count. 32 is above the 18 crew posts of
``config/ontology/organization.yaml``, so a chat of the whole crew is measured in full."""


@dataclass(frozen=True)
class DeliberationMeasure:
    """One fan-out's figures (module docstring). ``convergence_threshold`` and ``convergence_window`` are the values
    they were read with, so rows read under another setting stay interpretable."""

    reply_count: int
    participant_count: int
    round_count: int
    round0_spread: float | None
    final_spread: float | None
    first_converged_round: int | None
    converged_final: bool
    dissent_count: int | None
    spreads_measured: bool
    convergence_threshold: float
    convergence_window: int


def reply_spread(texts: Sequence[str]) -> float | None:
    """1 minus the mean pairwise Jaccard similarity of the word sets of ``texts``; None for fewer than two."""
    words = [text_to_words(text) for text in texts]
    pairs = [jaccard_similarity(words[i], words[j]) for i in range(len(words)) for j in range(i + 1, len(words))]
    return 1.0 - sum(pairs) / len(pairs) if pairs else None


def _latest_by_participant(pairs: Sequence[tuple[str, str]]) -> dict[str, str]:
    """Each participant's last text among ``pairs`` of (agent id, text); a pair without an agent id is skipped."""
    latest: dict[str, str] = {}
    for agent_id, text in pairs:
        if agent_id:
            latest[agent_id] = text
    return latest


def measure_deliberation(
    replies: Sequence[Mapping[str, str]],
    round_ends: Sequence[int],
    *,
    facilitator: ChatFacilitator,
    convergence_window: int,
    max_participants: int = MAX_SPREAD_PARTICIPANTS,
) -> DeliberationMeasure:
    """Measure one fan-out.

    ``replies`` are its ``{"agent_id", "callsign", "text"}`` replies in order, the text being the convergence text.
    ``round_ends[k]`` is how many replies rounds 0 to k hold together; a value outside 0..len(replies) is clamped.
    ``max_participants`` bounds the quadratic figures (``spreads_measured``, module docstring).
    """
    pairs = [(reply.get("agent_id", ""), reply.get("text", "")) for reply in replies]
    ends = [min(max(int(end), 0), len(pairs)) for end in round_ends]

    def _converged(upto: int) -> bool:
        seen = pairs[:upto]
        return facilitator.is_converged(seen[-convergence_window:] if convergence_window > 0 else seen)

    latest = _latest_by_participant(pairs)
    threshold = facilitator.convergence_threshold
    converged_final = _converged(len(pairs))
    spreads_measured = len(latest) <= max_participants
    dissent: int | None = None
    if spreads_measured and converged_final and len(latest) > 1:
        words = {agent_id: text_to_words(text) for agent_id, text in latest.items()}
        dissent = sum(
            1
            for agent_id, own in words.items()
            if sum(jaccard_similarity(own, other) for peer, other in words.items() if peer != agent_id)
            / (len(words) - 1)
            < threshold
        )
    return DeliberationMeasure(
        reply_count=len(pairs),
        participant_count=len(latest),
        round_count=len(ends),
        round0_spread=(
            reply_spread(list(_latest_by_participant(pairs[: ends[0]]).values())) if ends and spreads_measured else None
        ),
        final_spread=reply_spread(list(latest.values())) if spreads_measured else None,
        first_converged_round=next((k for k, end in enumerate(ends) if _converged(end)), None),
        converged_final=converged_final,
        dissent_count=dissent,
        spreads_measured=spreads_measured,
        convergence_threshold=threshold,
        convergence_window=convergence_window,
    )
```

### Section 3: the store (new file, full text), `src/probos/cognitive/deliberation_shadow_store.py`

```python
"""AD-1428 S1 (#2076): the deliberation shadow store, one row per measured group chat fan-out.

While ``group_chat.deliberation_metrics_enabled`` is on, each group chat fan-out that is not a task room writes at
most one ``deliberation_shadow_event`` row: when, the thread id, the counts, the two spreads, the first converged
round, the final reading, the dissent count, whether the spreads were computed, and the threshold and window they
were read with (``deliberation_metrics`` states what the figures mean and what they do not). It writes none when its
write fails, and none when the deadline of ``record()`` passes unless its commit was already running (the limits
below). No column holds reply text, a callsign or an agent id. No agent reads this file, and nothing in it changes a
reply, a trust value, a weight, a turn or when a chat ends.

The store holds no connection between calls: ``start()``, ``append()`` and ``read()`` each open one through the
``ConnectionFactory`` with ``PRAGMA busy_timeout`` set to ``BUSY_TIMEOUT_MS`` (``_open``) and release it before
returning, through ``_release``. ``start()`` reads ``PRAGMA user_version`` before it writes and refuses (False,
logged) a file of another version, a version-0 file that already holds a schema object, or a version-1 file it
cannot write (``_WRITE_PROBE``). ``append()`` holds the store's writer lock from its connection to its release, so
the appends of one store run one after another; it inserts its row and deletes the rows older than the retention in
one transaction; nothing updates a row. ``record()`` measures on a worker thread and appends, the wait for the lock
included, inside one ``RECORD_TIMEOUT_SECONDS`` deadline and raises no ``Exception``, so the fan-out that awaits it
behaves as before whatever the store does.

Limits of the deadline, stated once here. A measure that outlasts it is abandoned: ``record()`` returns, and the
worker thread ends when the measure does, sharing the interpreter lock with the event loop meanwhile. A SQLite call
already running on aiosqlite's thread cannot be cancelled: when the deadline cancels an append, its release waits
behind that call, and ``record()`` waits for the release. A lock held outside the writer lock fails the call within
``BUSY_TIMEOUT_MS``; a call slow for another reason (a stalled disk) holds ``record()`` past the deadline by that
call's own duration.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.chat_facilitator import ChatFacilitator
from probos.cognitive.deliberation_metrics import DeliberationMeasure, measure_deliberation

if TYPE_CHECKING:
    from probos.config_models.experience import GroupChatConfig
    from probos.protocols import ConnectionFactory, DatabaseConnection

logger = logging.getLogger(__name__)

DELIBERATION_SHADOW_DB = "deliberation_shadow.db"
"""The store file under the data directory. Reset tier 2 removes it; a soft reset keeps it."""

SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of a file this code writes. ``start()`` takes 0 (a new, empty file) to it and refuses any other."""

RECORD_TIMEOUT_SECONDS = 2.0
"""The deadline of ``record()``'s measure and write; past it, ``record()`` logs and returns False (limits: module
docstring)."""

BUSY_TIMEOUT_MS = 250
"""``PRAGMA busy_timeout`` of each connection the store opens. The writer lock keeps one store's appends from waiting
on each other, so a lock met here is held outside it: another process, another store object on the same file, or a
``read()``, which does not take the writer lock (its callers are the tests and the baseline report). An eighth of the
deadline lets one statement that meets such a lock fail, and the release that follows it, inside
``RECORD_TIMEOUT_SECONDS`` instead of waiting out the driver's default."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS deliberation_shadow_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_wall REAL NOT NULL,
    thread_id TEXT NOT NULL,
    reply_count INTEGER NOT NULL,
    participant_count INTEGER NOT NULL,
    round_count INTEGER NOT NULL,
    round0_spread REAL,
    final_spread REAL,
    first_converged_round INTEGER,
    converged_final INTEGER NOT NULL,
    dissent_count INTEGER,
    spreads_measured INTEGER NOT NULL,
    convergence_threshold REAL NOT NULL,
    convergence_window INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS deliberation_shadow_event_wall ON deliberation_shadow_event (recorded_wall);
"""

_INSERT = (
    "INSERT INTO deliberation_shadow_event (recorded_wall, thread_id, reply_count, participant_count, round_count, "
    "round0_spread, final_spread, first_converged_round, converged_final, dissent_count, spreads_measured, "
    "convergence_threshold, convergence_window) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_PRUNE = "DELETE FROM deliberation_shadow_event WHERE recorded_wall < ?"
_WRITE_PROBE = "BEGIN IMMEDIATE;\nDELETE FROM deliberation_shadow_event WHERE 0;\nROLLBACK;\n"
"""Proves a version-1 file can be written and changes nothing: a write transaction that deletes no row, rolled back."""
_SELECT = (
    "SELECT recorded_wall, thread_id, reply_count, participant_count, round_count, round0_spread, final_spread, "
    "first_converged_round, converged_final, dissent_count, spreads_measured, convergence_threshold, "
    "convergence_window FROM deliberation_shadow_event ORDER BY seq"
)


@dataclass(frozen=True)
class DeliberationShadowRow:
    """One stored row: when, which thread, and the fan-out's measure."""

    recorded_wall: float
    thread_id: str
    measure: DeliberationMeasure

    def params(self) -> tuple[Any, ...]:
        """The row as ``_INSERT`` parameters (``converged_final`` and ``spreads_measured`` as 0 or 1)."""
        m = self.measure
        return (
            self.recorded_wall, self.thread_id, m.reply_count, m.participant_count, m.round_count,
            m.round0_spread, m.final_spread, m.first_converged_round, int(m.converged_final), m.dissent_count,
            int(m.spreads_measured), m.convergence_threshold, m.convergence_window,
        )


def _row(values: Sequence[Any]) -> DeliberationShadowRow:
    return DeliberationShadowRow(
        values[0], values[1],
        DeliberationMeasure(
            reply_count=values[2], participant_count=values[3], round_count=values[4], round0_spread=values[5],
            final_spread=values[6], first_converged_round=values[7], converged_final=bool(values[8]),
            dissent_count=values[9], spreads_measured=bool(values[10]), convergence_threshold=values[11],
            convergence_window=values[12],
        ),
    )


async def _scalar(db: DatabaseConnection, sql: str) -> Any:
    cursor = await db.execute(sql)
    row = await cursor.fetchone()
    return row[0] if row else None


async def _release(db: DatabaseConnection) -> None:
    """Release one connection; a failure is logged with its exception type and not raised (log-and-degrade)."""
    try:
        await db.close()
    except Exception as exc:
        logger.warning(
            "AD-1428: a deliberation shadow store connection was not released cleanly (%s)", type(exc).__name__,
        )


async def _open(factory: ConnectionFactory, db_path: str) -> DatabaseConnection:
    """One connection with ``BUSY_TIMEOUT_MS`` set. When the setting raises or is cancelled, the connection is
    released and the error propagates."""
    db = await factory.connect(db_path)
    try:
        await db.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    except BaseException:
        await _release(db)
        raise
    return db


class DeliberationShadowStore:
    """The deliberation shadow's file (module docstring). Log-and-degrade: only ``read()`` may raise an ``Exception``."""

    def __init__(
        self,
        *,
        db_path: str,
        retention_days: int,
        connection_factory: ConnectionFactory | None = None,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._retention_seconds = float(retention_days) * 86400.0
        self._factory = connection_factory
        self._wall_fn = wall_fn
        self._ready = False
        self._write_lock = asyncio.Lock()  # held by append() from its connection to its release (module docstring)

    @property
    def ready(self) -> bool:
        """True after a ``start()`` that returned True."""
        return self._ready

    async def start(self) -> bool:
        """Create the schema in a new file, or accept a file of ``SCHEMA_VERSION``.

        Returns False, logged as a warning and with nothing written, when the file cannot be opened, holds another
        ``PRAGMA user_version``, is at version 0 but already holds a schema object, or is at version 1 but cannot
        be written (``_WRITE_PROBE`` raises). The schema and the version are written in one transaction.
        """
        try:
            db = await _open(self._factory, self._db_path)
        except Exception:
            logger.warning(
                "AD-1428: the deliberation shadow store %s could not be opened; nothing is recorded", self._db_path,
                exc_info=True,
            )
            return False
        try:
            version = await _scalar(db, "PRAGMA user_version")
            if version not in (0, SCHEMA_VERSION):
                logger.warning(
                    "AD-1428: %s has schema version %r and this code writes %d; it is left unwritten and nothing is "
                    "recorded",
                    self._db_path, version, SCHEMA_VERSION,
                )
                return False
            if version == 0:
                if await _scalar(db, "SELECT count(*) FROM sqlite_master"):
                    logger.warning(
                        "AD-1428: %s holds schema objects but no schema version; it is left unwritten and nothing "
                        "is recorded",
                        self._db_path,
                    )
                    return False
                await db.executescript(f"BEGIN;\n{_SCHEMA}\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;\n")
            else:
                await db.executescript(_WRITE_PROBE)
        except Exception:
            logger.warning(
                "AD-1428: the deliberation shadow store %s could not be prepared; nothing is recorded", self._db_path,
                exc_info=True,
            )
            return False
        finally:
            await _release(db)
        self._ready = True
        return True

    async def append(self, row: DeliberationShadowRow) -> bool:
        """Insert ``row`` and delete the rows older than the retention, in one transaction, holding the writer lock
        from the connection to its release.

        True when written. False before a ``start()`` that returned True, or when the write raises (logged as a
        warning; nothing of the call is committed). A cancellation propagates.
        """
        if not self._ready:
            return False
        async with self._write_lock:
            try:
                db = await _open(self._factory, self._db_path)
            except Exception:
                logger.warning(
                    "AD-1428: the deliberation row of thread %s was not recorded: the store could not be opened",
                    row.thread_id, exc_info=True,
                )
                return False
            try:
                await db.execute(_INSERT, row.params())
                await db.execute(_PRUNE, (self._wall_fn() - self._retention_seconds,))
                await db.commit()
            except Exception:
                logger.warning(
                    "AD-1428: the deliberation row of thread %s was not recorded", row.thread_id, exc_info=True,
                )
                return False
            finally:
                await _release(db)
        return True

    async def record(
        self,
        config: object | None,
        *,
        thread_id: str,
        replies: Sequence[Mapping[str, str]],
        round_ends: Sequence[int],
        convergence_window: int,
    ) -> bool:
        """Measure one fan-out on a worker thread with the facilitator ``config`` builds and append its row, both
        inside one ``RECORD_TIMEOUT_SECONDS`` deadline (its limits: module docstring); True when written.

        Raises no ``Exception``. A measure failure, a store failure or a passed deadline: logged as a warning, False.
        A cancellation propagates; the row may or may not have been committed by then.
        """
        try:
            # The worker thread reads its own copy of each reply (whose values are strings) and of the round ends, so
            # nothing the caller does after an abandoned measure reaches it.
            measured_replies = tuple(dict(reply) for reply in replies)
            measured_ends = tuple(round_ends)

            async def _measure_and_append() -> bool:
                measure = await asyncio.to_thread(
                    measure_deliberation, measured_replies, measured_ends,
                    facilitator=ChatFacilitator.from_config(config), convergence_window=convergence_window,
                )
                return await self.append(DeliberationShadowRow(self._wall_fn(), thread_id, measure))

            return await asyncio.wait_for(_measure_and_append(), RECORD_TIMEOUT_SECONDS)
        except Exception:
            logger.warning(
                "AD-1428: the deliberation of thread %s was not recorded; the chat is unaffected", thread_id,
                exc_info=True,
            )
            return False

    async def read(self) -> list[DeliberationShadowRow]:
        """Every stored row, oldest first; [] before a ``start()`` that returned True. Raises when the file cannot be
        read. Callers: the tests and the baseline report."""
        if not self._ready:
            return []
        db = await _open(self._factory, self._db_path)
        try:
            cursor = await db.execute(_SELECT)
            rows = await cursor.fetchall()
        finally:
            await _release(db)
        return [_row(values) for values in rows]


async def build_deliberation_shadow(config: GroupChatConfig, *, data_dir: Path) -> DeliberationShadowStore | None:
    """AD-1428 S1: the runtime's store, or None.

    None, building nothing and creating no file, unless ``config.deliberation_metrics_enabled is True``; None also
    when the store refuses to start (``start()`` returns False and logs why).
    """
    if config.deliberation_metrics_enabled is not True:
        return None
    path = data_dir / DELIBERATION_SHADOW_DB
    store = DeliberationShadowStore(db_path=str(path), retention_days=config.deliberation_metrics_retention_days)
    if not await store.start():
        return None
    logger.info(
        "AD-1428: the deliberation shadow records at %s; no agent sees it and no reply, trust value or turn changes",
        path,
    )
    return store
```

### Section 4: the facilitator's threshold (P-F1)

**P-F1** `src/probos/cognitive/chat_facilitator.py` (`:222-227`).

SEARCH:
```python
        # AD-958a: exploration / anti-rich-get-richer (default 0.0 == off).
        self._w_exploration = max(0.0, float(weight_exploration))

    @classmethod
    def from_config(
```
REPLACE:
```python
        # AD-958a: exploration / anti-rich-get-richer (default 0.0 == off).
        self._w_exploration = max(0.0, float(weight_exploration))

    @property
    def convergence_threshold(self) -> float:
        """AD-1428 S1: the mean pairwise Jaccard ``is_converged`` compares with (read-only)."""
        return self._conv_threshold

    @classmethod
    def from_config(
```

### Section 5: the hook (P-W1 to P-W3), `src/probos/routers/thread_fanout.py`

**P-W1** (`:1708-1713`, round 0's end).

SEARCH:
```python
        current_input_hashes=current_input_hashes,
        captain_turn=opener_id is None,
    )
    all_replies.extend(round0)

    # AD-935: bounded synchronous agent-to-agent cascade. Each extra round fans
```
REPLACE:
```python
        current_input_hashes=current_input_hashes,
        captain_turn=opener_id is None,
    )
    all_replies.extend(round0)
    # AD-1428 S1 (#2076): where each round's replies end in semantic_replies, for the deliberation shadow.
    round_ends = [len(semantic_replies)]

    # AD-935: bounded synchronous agent-to-agent cascade. Each extra round fans
```

**P-W2** (`:1844-1847`, each cascade round that gave replies).

SEARCH:
```python
            if not nxt:
                break  # facilitator converged / suppressed everyone / all declined
            all_replies.extend(nxt)
            last = nxt
```
REPLACE:
```python
            if not nxt:
                break  # facilitator converged / suppressed everyone / all declined
            all_replies.extend(nxt)
            round_ends.append(len(semantic_replies))
            last = nxt
```

**P-W3** (`:1850-1853`, after AD-958's hooks).

SEARCH:
```python
            rounds_done += 1
    _record_conversation_trust(runtime, thread, semantic_replies, agent_ids)
    _observe_conversation_corrections(runtime, thread, all_replies, agent_ids)
    return all_replies
```
REPLACE:
```python
            rounds_done += 1
    _record_conversation_trust(runtime, thread, semantic_replies, agent_ids)
    _observe_conversation_corrections(runtime, thread, all_replies, agent_ids)
    # AD-1428 S1 (#2076): the deliberation shadow, a measurement no agent sees. None while
    # group_chat.deliberation_metrics_enabled is off (the default), so off adds no await. A task room is not
    # measured, as AD-958 skips it. record() raises no Exception and is bounded by its own deadline (the store
    # module docstring states what the deadline cannot interrupt).
    _shadow = getattr(runtime, "deliberation_shadow", None)
    if _shadow is not None and getattr(thread, "task_id", None) is None:
        await _shadow.record(
            getattr(runtime, "config", None), thread_id=thread_id, replies=semantic_replies,
            round_ends=round_ends, convergence_window=_CONVERGENCE_WINDOW,
        )
    return all_replies
```

### Section 6: wiring, declaration, reset, census, pins (P-R1, P-S1 to P-S5, P-P1, P-P2, P-X1 to P-X3)

**P-R1** `src/probos/runtime.py` (`:3149-3153`).

SEARCH:
```python
        from probos.cognitive.belief_shadow import build_belief_shadow
        self.belief_shadow = await build_belief_shadow(
            self.config.belief_revision, data_dir=self._data_dir, records_store=self._records_store,
        )
        self._orientation_service = cog.orientation_service  # AD-567g
```
REPLACE:
```python
        from probos.cognitive.belief_shadow import build_belief_shadow
        self.belief_shadow = await build_belief_shadow(
            self.config.belief_revision, data_dir=self._data_dir, records_store=self._records_store,
        )
        # AD-1428 S1 (#2076): the deliberation shadow store. group_chat.deliberation_metrics_enabled off (the default)
        # builds nothing and creates no file; group_chat_fanout reads this value after its rounds.
        from probos.cognitive.deliberation_shadow_store import build_deliberation_shadow
        self.deliberation_shadow = await build_deliberation_shadow(self.config.group_chat, data_dir=self._data_dir)
        self._orientation_service = cog.orientation_service  # AD-567g
```

**P-S1** `src/probos/cognitive/storage_declarations.py` (end of the tuple, `:362-367`).

SEARCH:
```python
            "version-0 file holding schema objects, is never written. Reset tier 2 removes it; a soft reset "
            "keeps it."
        ),
    ),
)
```
REPLACE:
```python
            "version-0 file holding schema objects, is never written. Reset tier 2 removes it; a soft reset "
            "keeps it."
        ),
    ),
    StoreDeclaration(
        id="cognitive.deliberation-shadow",
        title="Deliberation shadow: how each group chat fan-out spread and converged (AD-1428)",
        owner_module="probos.cognitive.deliberation_shadow_store",
        owner_symbol="DeliberationShadowStore",
        canonical_path="deliberation_shadow.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Append-only: one deliberation_shadow_event row per measured group chat fan-out, and no UPDATE. Each "
            "append deletes the rows older than group_chat.deliberation_metrics_retention_days (default 90) in the "
            "same transaction. No reply text, callsign or agent id is stored."
        ),
        notes=(
            "Built only while group_chat.deliberation_metrics_enabled is true, by build_deliberation_shadow in "
            "ProbOSRuntime.start; group_chat_fanout writes it after its rounds. Opened through the ConnectionFactory "
            "for each call and released before it returns, so shutdown has no step for it. Schema version in PRAGMA "
            "user_version; a file of another version, or a version-0 file holding schema objects, is never written. "
            "Reset tier 2 removes it; a soft reset keeps it."
        ),
    ),
)
```

**P-S2** `src/probos/__main__.py`, tier 2 (`:2894-2896`).

SEARCH:
```python
            # AD-1426: the belief shadow ledger names the old crew's notebooks and holders
            "belief_shadow.db",
            # AD-1340: archived episodes are nurture; a new crew must not inherit them
```
REPLACE:
```python
            # AD-1426: the belief shadow ledger names the old crew's notebooks and holders
            "belief_shadow.db",
            # AD-1428: the deliberation shadow measures the old crew's chats
            "deliberation_shadow.db",
            # AD-1340: archived episodes are nurture; a new crew must not inherit them
```

**P-S3** same file, `_file_purpose` (`:2997-2998`).

SEARCH:
```python
        "drill_calendar.db": "Drill calendar change record",
        "belief_shadow.db": "Belief revision shadow ledger",
        "scheduled_tasks.db": "Scheduled tasks",
```
REPLACE:
```python
        "drill_calendar.db": "Drill calendar change record",
        "belief_shadow.db": "Belief revision shadow ledger",
        "deliberation_shadow.db": "Deliberation shadow measures",
        "scheduled_tasks.db": "Scheduled tasks",
```

**P-S4** the census table module (`git ls-files "*ad1346_store_census.py"`; `:117-118`).

SEARCH:
```python
    "src/probos/cognitive/counselor.py": System(SHIP, "cognitive profiles and assessments, keyed by the agent assessed (D239)"),
    "src/probos/cognitive/drill_calendar_store.py": System(SHIP, "the drill calendar's change record: each drill scheduled, executed or marked missed (AD-628i)"),
```
REPLACE:
```python
    "src/probos/cognitive/counselor.py": System(SHIP, "cognitive profiles and assessments, keyed by the agent assessed (D239)"),
    "src/probos/cognitive/deliberation_shadow_store.py": System(SHIP, "the deliberation shadow: how each group chat fan-out spread and converged (AD-1428)"),
    "src/probos/cognitive/drill_calendar_store.py": System(SHIP, "the drill calendar's change record: each drill scheduled, executed or marked missed (AD-628i)"),
```

**P-S5** `tests/test_ad1346_admission_store_census.py` (`:112-113`).

SEARCH:
```python
    assert kinds == {"System": 69, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py; AD-628i: cognitive/drill_calendar_store.py; AD-1426: cognitive/belief_shadow_store.py
    assert len(found) == 82 and len(scoped) == 12, (len(found), sorted(scoped))
```
REPLACE:
```python
    assert kinds == {"System": 70, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py; AD-628i: cognitive/drill_calendar_store.py; AD-1426: cognitive/belief_shadow_store.py; AD-1428: cognitive/deliberation_shadow_store.py
    assert len(found) == 83 and len(scoped) == 12, (len(found), sorted(scoped))
```

**P-P1** `docs/development/config-profiles.yaml`, the census (`:15-25`).

SEARCH:
```yaml
  measured_at_commit: AD-1427 S2b1 (issue 2075) adds belief_revision.captain_counts_as_source, default-False and not
    armed by config/system.yaml, to the counts of AD-1427 S2a (issue 2075); every other count is unchanged (S2a
    measured 455, 235, 220, 86 and 149)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 456
  default_false: 236
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 150
```
REPLACE:
```yaml
  measured_at_commit: AD-1428 S1 (issue 2076) adds group_chat.deliberation_metrics_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1427 S2b1 (issue 2075); every other count is unchanged (S2b1
    measured 456, 236, 220, 86 and 150)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 457
  default_false: 237
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 151
```

**P-P2** same file, a flag row after the last one (`:773-778`, before `ci_divergences:`).

SEARCH:
```yaml
    source), so no profile arms it.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```
REPLACE:
```yaml
    source), so no profile arms it.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: group_chat.deliberation_metrics_enabled
  kind: research-treatment
  profiles: []
  evidence_to_promote: tests/test_ad1428_s1_deliberation_shadow.py::test_armed_a_real_cascade_writes_one_row_and_moves_no_trust
    -- armed, a real group chat fan-out of two rounds writes one deliberation_shadow.db row with the round-0 and
    final spreads, the first converged round and the dissent count, and no trust value moves;
    tests/test_ad1428_s1_deliberation_shadow.py::test_off_the_same_fanout_emits_what_armed_emits_and_creates_no_file
    -- OFF, nothing is built, no file is created, and the fan-out returns, persists and credits what it does armed.
    Arming it starts the baseline period of issue 2076, a measurement no agent sees, so no profile arms it;
    supported cannot (research-treatment). The Captain decides when the baseline starts.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

**P-X1** `tests/test_ad1270e2c_experience_models.py` (`:165-167`).

SEARCH:
```python
                           'facilitation_gate_threshold': 5,
                           'force_facilitation_min': 0},
    'KnowledgeBrowserConfig': {   'enabled': False,
```
REPLACE:
```python
                           'facilitation_gate_threshold': 5,
                           'force_facilitation_min': 0,
                           # AD-1428 S1 (#2076) appended the deliberation shadow's two fields after the move.
                           'deliberation_metrics_enabled': False,
                           'deliberation_metrics_retention_days': 90},
    'KnowledgeBrowserConfig': {   'enabled': False,
```

**P-X2** `tests/test_ad1270e1_config_facade.py` (`:1602-1603`). At the base the count is 1920; if #1929's S1 has merged it is 1921 (its contract sets 1920 -> 1921), and this block sets that value plus 2 with the same comment.

SEARCH:
```python
    # AD-1427 S2b1 (#2075) adds BeliefRevisionConfig.retraction_rule and captain_counts_as_source (1918 -> 1920).
    assert counts["field_definitions"] == 1920  # AD-1427 S2b1 (#2075): 1918 -> 1920; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1427 S2b1 (#2075) adds BeliefRevisionConfig.retraction_rule and captain_counts_as_source (1918 -> 1920).
    # AD-1428 S1 (#2076) adds GroupChatConfig's deliberation_metrics_enabled and deliberation_metrics_retention_days (1920 -> 1922).
    assert counts["field_definitions"] == 1922  # AD-1428 S1 (#2076): 1920 -> 1922; AD-1206 intentionally adds github_repository.
```

**P-X3** `tests/test_ad1152_agentic_correlation.py` (`:402-404`).

SEARCH:
```python
    # AD-1393 S3a (#1973) adds the shadow attention policy's switch to the cognitive journal section after this capture.
    # It is off by default, and this observation does not call the startup wiring that reads it.
    assert config["cognitive_journal"].pop("crew_attention_shadow") is False
```
REPLACE:
```python
    # AD-1393 S3a (#1973) adds the shadow attention policy's switch to the cognitive journal section after this capture.
    # It is off by default, and this observation does not call the startup wiring that reads it.
    assert config["cognitive_journal"].pop("crew_attention_shadow") is False
    # AD-1428 S1 (#2076) adds the deliberation shadow's switch and its retention to the group chat section after this
    # capture. It is off by default, and this observation runs no group chat fan-out.
    assert config["group_chat"].pop("deliberation_metrics_enabled") is False
    assert config["group_chat"].pop("deliberation_metrics_retention_days") == 90
```

### Section 7: trackers (P-T1, P-T2)

**P-T1** `PROGRESS.md`: insert after line 2 (the blank line under `# ProbOS Progress`), above whatever entry is first at the real base:

```markdown
**AD-1428 S1 (YYYY-MM-DD), #2076 -- each group chat fan-out can be measured in a shadow store (round-0 spread against the final spread, the first converged round, dissent at the end), and nothing a chat does changes.**
- **Cause.** #2076 asks for a baseline before any anti-groupthink change is enabled, and nothing in `src/probos` measured how a chat's replies spread or converge (`docs/research/crew-belief-consistency.md` section 8, mitigation g).
- **Change.** New `group_chat.deliberation_metrics_enabled` (default false) and `deliberation_metrics_retention_days` (default 90). Armed, `ProbOSRuntime.start` builds `DeliberationShadowStore` (`deliberation_shadow.db`, declared as `cognitive.deliberation-shadow`), and `group_chat_fanout` writes at most one row per fan-out that is not a task room, after AD-958's hooks: counts, the spread of round 0 and of the participants' latest replies (1 minus the mean pairwise Jaccard of word sets), the first round whose replies the AD-915 facilitator reads as converged, the final reading (the one AD-958 makes), the dissent count, whether the spreads were computed (a participant bound) and the threshold and window. The store measures on a worker thread and writes under its own lock, inside one deadline. The new pure module `cognitive/deliberation_metrics.py` computes them with no LLM and states their limits; no reply text, callsign or agent id is stored. Reset tier 2 removes the file. Contract `prompts/ad-1428-s1-deliberation-shadow.md`.
- **The Captain sees.** Nothing while the flag is off (the default). Arming it (his decision 2 on #2076) starts the baseline; the boot log names the file and each measured group chat fan-out (agent-initiated kickoffs included) adds a row. No reply, trust value, turn or ending changes.
- **Remaining on #2076.** S3 (independent convergence), S3b (retraction without a source), S4 (the hidden-profile probe), and the Captain's decisions 1 to 3.
- Tests `tests/test_ad1428_s1_deliberation_shadow.py` (30, new); one census row and two counts in the AD-1346 store census; three pinned config observations updated.

```

**P-T2** `DECISIONS.md`: insert after the `## Era V` heading line (`:11`) and its blank line, above the first `###` entry at the real base:

```markdown
### AD-1428 S1 -- deliberation is measured on the facilitator's own convergence reading, as a shadow nothing reads (YYYY-MM-DD, #2076)
- **The rule.** While `group_chat.deliberation_metrics_enabled` is on, each group chat fan-out writes at most one row of figures to `deliberation_shadow.db`; no agent reads it and no reply, trust value, weight, turn or ending changes. Convergence is `ChatFacilitator.is_converged` over the window AD-958 reads, so the shadow and the credit cannot disagree. Off builds nothing, creates no file and adds no await.
- **Why.** A baseline must exist before any enforce arming (#2076). The figures are lexical by the LLM-independence rule, and their limits (wording is not stance; one model makes wording alike) are stated once, in the measure module.
- **Rejected.** A table in the belief shadow store (its CHECK would widen); replaying the in-round gate (changes the function every round calls); an LLM or embedding stance reading; a writer task (at most one row per fan-out); rows per participant (a dissent list could later be scored); an event-log category (short retention).

```

(P-T2's anchor line carries an em dash; insert by position if the oracle cannot match it.)

## 7. Tests

New file `tests/test_ad1428_s1_deliberation_shadow.py` (full text):

```python
"""AD-1428 S1 (#2076): the deliberation shadow measures each group chat fan-out and changes nothing.

Where a step crosses a store or a service, the real one is used: a real ``ChatThreadStore`` and ``IntentBus`` behind
the real ``group_chat_fanout`` (the harness of tests/test_ad958_conversation_trust.py:180-251, copied and given a
per-call answer list), a real ``TrustNetwork``, and a real ``DeliberationShadowStore`` under tmp_path.
"""

from __future__ import annotations

import ast
import asyncio
import logging
import os
import stat
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.cognitive.deliberation_shadow_store as shadow_module
import probos.routers.thread_fanout as thread_fanout
from probos.cognitive.chat_facilitator import ChatFacilitator
from probos.cognitive.conversation_trust import extract_conversation_trust_outcomes
from probos.cognitive.deliberation_metrics import MAX_SPREAD_PARTICIPANTS, measure_deliberation, reply_spread
from probos.cognitive.deliberation_shadow_store import (
    DELIBERATION_SHADOW_DB,
    SCHEMA_VERSION,
    DeliberationShadowRow,
    DeliberationShadowStore,
    build_deliberation_shadow,
)
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.config import CommunicationsConfig, GroupChatConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.threads import ChatThreadStore
from probos.types import IntentMessage, IntentResult

_COGNITIVE = Path(__file__).absolute().parents[1] / "src" / "probos" / "cognitive"
_NOW = 1_000_000.0
_CONV = "we should ship the release this sprint"  # seven distinct words
_NEAR_A = _CONV + " alpha"  # Jaccard 7/8 with _CONV, 7/9 with _NEAR_B
_NEAR_B = _CONV + " bravo"
_APART = ["alpha bravo charlie delta", "echo foxtrot golf hotel", "india juliet kilo lima", "mike november oscar papa"]
_CASCADE = [_NEAR_A, _NEAR_B, _CONV, _CONV]  # round 0: two near replies; round 1: two agreeing ones
_FINAL_SPREAD = 1 - (7 / 9 + 4 * 7 / 8 + 1) / 6  # the four replies of _CASCADE, one per participant


def _r(agent_id: str, text: str) -> dict[str, str]:
    return {"agent_id": agent_id, "callsign": "", "text": text}


# --- the measure ---------------------------------------------------------------------------------------------------


def test_spread_is_one_minus_the_mean_pairwise_jaccard_and_none_below_two_replies() -> None:  # C1
    assert reply_spread([]) is None and reply_spread([_CONV]) is None
    assert reply_spread([_CONV, _CONV]) == 0.0
    assert reply_spread(_APART[:2]) == 1.0
    assert reply_spread([_NEAR_A, _NEAR_B, _CONV]) == pytest.approx(1 - (7 / 9 + 7 / 8 + 7 / 8) / 3)


def test_one_reply_and_no_reply_give_counts_and_nothing_else() -> None:  # C2
    one = measure_deliberation([_r("a", _CONV)], [1], facilitator=ChatFacilitator(), convergence_window=12)
    assert (one.reply_count, one.participant_count, one.round_count) == (1, 1, 1)
    assert (one.round0_spread, one.final_spread, one.first_converged_round, one.converged_final, one.dissent_count) == (
        None, None, None, False, None,
    )
    none = measure_deliberation([], [0], facilitator=ChatFacilitator(), convergence_window=12)
    assert (none.reply_count, none.participant_count, none.round_count, none.converged_final) == (0, 0, 1, False)


def test_a_chat_that_never_converges_has_no_first_round_and_no_dissent() -> None:  # C3
    replies = [_r(f"a{i}", text) for i, text in enumerate(_APART)]
    m = measure_deliberation(replies, [2, 4], facilitator=ChatFacilitator(), convergence_window=12)
    assert (m.round0_spread, m.final_spread) == (1.0, 1.0)
    assert (m.first_converged_round, m.converged_final, m.dissent_count) == (None, False, None)


@pytest.mark.parametrize(
    "texts",
    [[_CONV] * 4, _APART, _CASCADE, _APART * 2 + [_CONV] * 12, [_CONV] * 12 + _APART * 2],
    ids=["agree", "apart", "cascade", "window-reads-the-last-12", "window-drops-the-first-12"],
)
def test_the_final_reading_is_the_reading_ad958_makes_of_the_same_replies(texts: list[str]) -> None:  # C4
    replies = [_r(f"a{i % 4}", text) for i, text in enumerate(texts)]
    facilitator = ChatFacilitator()
    m = measure_deliberation(replies, [len(replies)], facilitator=facilitator, convergence_window=12)
    credited = extract_conversation_trust_outcomes(
        replies, facilitator=facilitator, intent_type="t", positive_weight=0.05, max_outcomes=4, convergence_window=12,
    )
    assert m.converged_final is bool(credited)


def test_the_first_converged_round_counts_from_zero_and_dissent_counts_latest_replies_outside() -> None:  # C5
    agreeing = [_r("a", _NEAR_A), _r("b", _NEAR_B), _r("c", _CONV), _r("d", _CONV), _r("f", _CONV), _r("g", _CONV)]
    replies = agreeing[:4] + [_r("e", _APART[0])] + agreeing[4:]
    m = measure_deliberation(replies, [2, 4, 7], facilitator=ChatFacilitator(), convergence_window=12)
    assert (m.round0_spread, m.first_converged_round, m.converged_final) == (pytest.approx(2 / 9), 1, True)
    assert (m.participant_count, m.dissent_count, m.convergence_threshold) == (7, 1, 0.6)
    later = measure_deliberation(replies + [_r("e", _CONV)], [2, 4, 7, 8], facilitator=ChatFacilitator(), convergence_window=12)
    assert (later.converged_final, later.dissent_count) == (True, 0)  # e's latest reply now agrees
    strict = ChatFacilitator(convergence_similarity_threshold=0.9)
    assert strict.convergence_threshold == 0.9
    assert measure_deliberation(replies, [2, 4, 7], facilitator=strict, convergence_window=12).dissent_count is None


def test_a_repeated_speaker_counts_once_by_its_last_reply_in_both_spreads() -> None:  # C20
    # Two replies from one speaker and one from another, all in round 0 (a duplicate roster dispatches an agent twice).
    unchanged = [_r("a", _APART[0]), _r("a", _APART[0]), _r("b", _APART[1])]
    m = measure_deliberation(unchanged, [3], facilitator=ChatFacilitator(), convergence_window=12)
    assert (m.participant_count, m.round0_spread, m.final_spread) == (2, 1.0, 1.0)  # one pair sharing no word
    moved = [_r("a", _NEAR_A), _r("b", _CONV), _r("a", _CONV)]
    m = measure_deliberation(moved, [3], facilitator=ChatFacilitator(), convergence_window=12)
    # a's last reply is b's text, so both spreads are 0.0; every reply would give 1 - (7/8 + 7/8 + 1) / 3, and a's
    # first reply 1 - 7/8.
    assert (m.round0_spread, m.final_spread) == (0.0, 0.0)


def test_the_measure_module_imports_no_llm_and_no_io() -> None:  # C6
    tree = ast.parse((_COGNITIVE / "deliberation_metrics.py").read_text(encoding="utf-8"))
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    assert imported == {
        "__future__", "collections.abc", "dataclasses", "typing",
        "probos.cognitive.similarity", "probos.cognitive.chat_facilitator",
    }


# --- the store -----------------------------------------------------------------------------------------------------


class _BlockedConnection:
    """A connection whose INSERT never returns, as a SQLite call that waits; it records each statement it is given
    and whether it was released."""

    def __init__(self) -> None:
        self.statements: list[str] = []
        self.released = False

    async def execute(self, sql: str, params: Any = ()) -> None:
        self.statements.append(sql)
        if sql.startswith("INSERT"):
            await asyncio.Event().wait()

    async def close(self) -> None:
        self.released = True


class _Factory:
    """A ConnectionFactory over the default one: ``mode`` "refuse" raises at connect, "block" hands out
    ``self.blocked``."""

    def __init__(self) -> None:
        self.mode = "ok"
        self.blocked: Any = _BlockedConnection()

    async def connect(self, db_path: str) -> Any:
        if self.mode == "refuse":
            raise OSError("the data directory is not writable")
        if self.mode == "block":
            return self.blocked
        return await default_factory.connect(db_path)


async def _store(root: Path, *, factory: Any = default_factory, wall: Callable[[], float] = lambda: _NOW,
                 retention_days: int = 90) -> DeliberationShadowStore:
    store = DeliberationShadowStore(
        db_path=str(root / DELIBERATION_SHADOW_DB), retention_days=retention_days, connection_factory=factory,
        wall_fn=wall,
    )
    assert await store.start()
    return store


async def test_a_record_writes_its_measure_and_an_append_prunes_rows_past_retention(tmp_path: Path) -> None:  # C7
    clock = {"now": _NOW}
    store = await _store(tmp_path, wall=lambda: clock["now"], retention_days=1)
    replies = [_r(f"a{i}", text) for i, text in enumerate(_CASCADE)]
    assert await store.record(None, thread_id="t-1", replies=replies, round_ends=[2, 4], convergence_window=12)
    (first,) = await store.read()
    assert (first.recorded_wall, first.thread_id) == (_NOW, "t-1")
    assert first.measure == measure_deliberation(replies, [2, 4], facilitator=ChatFacilitator(), convergence_window=12)
    clock["now"] = _NOW + 2 * 86400.0
    assert await store.record(None, thread_id="t-2", replies=replies[:1], round_ends=[1], convergence_window=12)
    assert [row.thread_id for row in await store.read()] == ["t-2"]  # t-1 is older than one day at the second write


async def test_start_refuses_another_schema_version_and_a_file_it_did_not_create(tmp_path: Path) -> None:  # C8
    for name, script in (("newer", f"PRAGMA user_version = {SCHEMA_VERSION + 1};"), ("foreign", "CREATE TABLE unrelated (x INTEGER);")):
        root = tmp_path / name
        root.mkdir()
        db = await default_factory.connect(str(root / DELIBERATION_SHADOW_DB))
        await db.executescript(script)
        await db.close()
        store = DeliberationShadowStore(db_path=str(root / DELIBERATION_SHADOW_DB), retention_days=90)
        assert await store.start() is False and store.ready is False, name
        assert await store.record(None, thread_id="t", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12) is False


async def test_an_unwritable_store_records_nothing_and_raises_nothing(tmp_path: Path, caplog: Any) -> None:  # C9
    factory = _Factory()
    factory.mode = "refuse"
    refused = DeliberationShadowStore(db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=90, connection_factory=factory)
    assert await refused.start() is False
    factory.mode = "ok"
    store = await _store(tmp_path, factory=factory)
    factory.mode = "refuse"
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
        assert await store.record(None, thread_id="t-1", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12) is False
    assert "AD-1428" in caplog.text
    factory.mode = "ok"
    assert await store.read() == []


# The deadline the store tests patch in: far above one worker-thread hop (the measure runs before the write), so each
# verdict below is an outcome, never a duration.
_DEADLINE = 0.5


async def test_a_write_that_outlasts_the_deadline_returns_false_and_is_released(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:  # C10
    factory = _Factory()
    store = await _store(tmp_path, factory=factory)
    factory.mode = "block"
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", _DEADLINE)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
        written = await asyncio.wait_for(
            store.record(None, thread_id="t-1", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12), 10,
        )  # the outer wait_for is a guard against a hang only
    assert written is False and "AD-1428" in caplog.text  # only the deadline can end the blocked INSERT
    pragma = f"PRAGMA busy_timeout = {shadow_module.BUSY_TIMEOUT_MS}"
    assert factory.blocked.statements == [pragma, shadow_module._INSERT]
    assert factory.blocked.released is True  # the cancelled append reached its release
    factory.mode = "ok"
    assert await store.read() == []
    db = await shadow_module._open(default_factory, str(tmp_path / DELIBERATION_SHADOW_DB))
    try:
        cursor = await db.execute("PRAGMA busy_timeout")
        assert (await cursor.fetchone())[0] == shadow_module.BUSY_TIMEOUT_MS  # the setting takes on a real file
    finally:
        await db.close()


async def test_start_refuses_a_version_one_file_it_cannot_write(tmp_path: Path) -> None:  # C19
    first = await _store(tmp_path)
    assert await first.record(None, thread_id="t-1", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12)
    path = tmp_path / DELIBERATION_SHADOW_DB
    path.chmod(stat.S_IREAD)
    try:
        if os.access(path, os.W_OK):
            pytest.skip("this user can write a read-only file")
        again = DeliberationShadowStore(db_path=str(path), retention_days=90)
        assert await again.start() is False and again.ready is False
    finally:
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
    assert [row.thread_id for row in await first.read()] == ["t-1"]  # the refused start changed nothing


def _long_chat() -> tuple[list[dict[str, str]], list[int]]:
    """65 replies from 44 participants in three rounds. Round 0: p0 to p43, no two sharing a word. Round 1: p0 to p8
    say _CONV; its window (the last three round-0 replies and those nine) reads 36 of 66 pairs as alike, below 0.6.
    Round 2: p9 to p20 say _CONV, so the last 12 replies converge."""
    round0 = [_r(f"p{i}", f"w{i}a w{i}b w{i}c") for i in range(44)]
    round1 = [_r(f"p{i}", _CONV) for i in range(9)]
    round2 = [_r(f"p{i}", _CONV) for i in range(9, 21)]
    return round0 + round1 + round2, [44, 53, 65]


async def test_a_fanout_above_the_participant_bound_writes_its_row_with_the_spreads_omitted(tmp_path: Path) -> None:  # C21
    replies, ends = _long_chat()
    assert MAX_SPREAD_PARTICIPANTS < 44  # premise: the default bound omits this chat's spreads
    store = await _store(tmp_path)
    assert await store.record(None, thread_id="long", replies=replies, round_ends=ends, convergence_window=12)
    (row,) = await store.read()
    m = row.measure
    assert (m.reply_count, m.participant_count, m.round_count) == (65, 44, 3)
    assert (m.first_converged_round, m.converged_final) == (2, True)  # the readings stand
    assert (m.round0_spread, m.final_spread, m.dissent_count, m.spreads_measured) == (None, None, None, False)
    # At the bound the same chat is measured in full; one below it, it is not.
    at = measure_deliberation(replies, ends, facilitator=ChatFacilitator(), convergence_window=12, max_participants=44)
    assert (at.spreads_measured, at.round0_spread, at.dissent_count) == (True, 1.0, 44)
    assert at.final_spread == pytest.approx(1 - 210 / 946)  # 21 latest replies alike: 210 of 946 pairs
    below = measure_deliberation(replies, ends, facilitator=ChatFacilitator(), convergence_window=12, max_participants=43)
    assert (below.spreads_measured, below.final_spread) == (False, None)


async def test_a_slow_measure_leaves_the_loop_free_and_is_abandoned_at_the_deadline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # C23
    store = await _store(tmp_path)
    entered, loop_ran, finish, left = (threading.Event() for _ in range(4))
    seen: dict[str, object] = {}
    reply = _r("a", _CONV)

    def _slow(*args: Any, **kwargs: Any) -> None:
        entered.set()
        seen["loop_ran"] = loop_ran.wait(5)  # a guard against a hang only
        finish.wait(5)  # a guard against a hang only
        seen["text"] = args[0][0]["text"]  # read after the caller's change below
        left.set()

    monkeypatch.setattr(shadow_module, "measure_deliberation", _slow)
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", _DEADLINE)
    task = asyncio.create_task(
        store.record(None, thread_id="t-1", replies=[reply], round_ends=[1], convergence_window=12),
    )
    try:
        assert await asyncio.to_thread(entered.wait, 5)  # the measure is inside its worker thread
        loop_ran.set()  # runs on the event loop while the measure waits for it
        assert await task is False  # only the deadline can end record() while the measure waits on `finish`
        assert not left.is_set()  # record() returned with the measure still inside: abandoned
        reply["text"] = "changed after record returned"  # the caller's change, before the worker reads
    finally:
        finish.set()
        await asyncio.to_thread(left.wait, 5)
    # On the loop, the measure would have waited for itself; the worker read its own copy of the reply.
    assert seen == {"loop_ran": True, "text": _CONV}
    assert await store.read() == []


class _QueuedConnection:
    """A connection modelled on aiosqlite's one thread per connection: its INSERT runs until ``finish`` is set, and its
    release, queued behind that statement, waits for it too. The await of the INSERT can be cancelled; the statement
    cannot."""

    def __init__(self) -> None:
        self.releasing = asyncio.Event()
        self.finish = asyncio.Event()
        self.released = False

    async def execute(self, sql: str, params: Any = ()) -> None:
        if sql.startswith("INSERT"):
            await self.finish.wait()

    async def close(self) -> None:
        self.releasing.set()
        await self.finish.wait()
        self.released = True


async def test_a_deadline_during_a_running_statement_returns_only_after_the_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # C24
    factory = _Factory()
    store = await _store(tmp_path, factory=factory)
    queued = _QueuedConnection()
    factory.blocked = queued
    factory.mode = "block"
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", _DEADLINE)
    task = asyncio.create_task(
        store.record(None, thread_id="t-1", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12),
    )
    await asyncio.wait_for(queued.releasing.wait(), 10)  # a guard against a hang only
    assert not task.done()  # the deadline cancelled the INSERT's await; the release waits behind the statement
    queued.finish.set()
    assert await task is False and queued.released is True


class _Watched:
    """A real connection that reports to its factory, a handshake with no clock. The second one's INSERT waits for the
    first one's INSERT to return; the first one's commit, when the second connection opened before it, waits for the
    second one's INSERT to return. Without the writer lock the second INSERT therefore meets the first one's open
    write; with it, the second connection opens after the first is released and neither wait holds."""

    def __init__(self, real: Any, factory: _PairFactory, index: int) -> None:
        self._real, self._factory, self._index = real, factory, index

    async def execute(self, sql: str, params: Any = ()) -> Any:
        insert = sql.startswith("INSERT")
        if insert and self._index == 1:
            await self._factory.inserted[0].wait()
        try:
            return await self._real.execute(sql, params)
        finally:
            if insert and self._index < 2:
                self._factory.inserted[self._index].set()

    async def commit(self) -> None:
        if self._index == 0 and self._factory.second_connecting:
            await self._factory.inserted[1].wait()
        await self._real.commit()

    async def close(self) -> None:
        await self._real.close()


class _PairFactory:
    """Real connections; once ``armed``, each is handed out as a ``_Watched`` numbered from 0."""

    def __init__(self) -> None:
        self.armed = False
        self.opened = 0
        self.second_connecting = False
        self.inserted = (asyncio.Event(), asyncio.Event())  # the INSERT of connection 0, of connection 1, returned

    async def connect(self, db_path: str) -> Any:
        if not self.armed:
            return await default_factory.connect(db_path)
        index = self.opened
        self.opened += 1
        self.second_connecting = self.second_connecting or index == 1
        return _Watched(await default_factory.connect(db_path), self, index)


async def test_two_appends_started_together_both_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C25
    factory = _PairFactory()
    store = await _store(tmp_path, factory=factory)
    factory.armed = True
    monkeypatch.setattr(shadow_module, "BUSY_TIMEOUT_MS", 0)  # a second writer on the file fails at once
    measure = measure_deliberation([_r("a", _CONV)], [1], facilitator=ChatFacilitator(), convergence_window=12)
    first = asyncio.create_task(store.append(DeliberationShadowRow(_NOW, "t-1", measure)))
    second = asyncio.create_task(store.append(DeliberationShadowRow(_NOW, "t-2", measure)))
    assert await asyncio.wait_for(asyncio.gather(first, second), 10) == [True, True]  # the wait_for is a hang guard
    assert [row.thread_id for row in await store.read()] == ["t-1", "t-2"]


async def test_off_builds_nothing_and_creates_no_file(tmp_path: Path) -> None:  # C11
    assert await build_deliberation_shadow(GroupChatConfig(), data_dir=tmp_path) is None
    assert list(tmp_path.iterdir()) == []
    armed = await build_deliberation_shadow(GroupChatConfig(deliberation_metrics_enabled=True), data_dir=tmp_path)
    assert isinstance(armed, DeliberationShadowStore) and armed.ready
    assert (tmp_path / DELIBERATION_SHADOW_DB).exists()


@pytest.mark.parametrize("armed", [True, False])
async def test_a_boot_builds_the_runtime_store_only_when_armed(tmp_path: Path, armed: bool) -> None:  # C12
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(group_chat=GroupChatConfig(deliberation_metrics_enabled=armed))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        assert isinstance(rt.deliberation_shadow, DeliberationShadowStore) is armed
        assert (tmp_path / "data" / DELIBERATION_SHADOW_DB).exists() is armed
    finally:
        await rt.stop()


# --- the real fan-out (the seam) -----------------------------------------------------------------------------------

_CREW_TYPES = ["scout", "diagnostician", "architect", "operations_officer"]


class _FakeAgent:
    def __init__(self, agent_type: str) -> None:
        self.agent_type = agent_type


class _FakeRegistry:
    def __init__(self, agents: dict[str, _FakeAgent]) -> None:
        self._a = agents

    def get(self, agent_id: str) -> _FakeAgent | None:
        return self._a.get(agent_id)


class _FakeCallsigns:
    def __init__(self, mapping: dict[str, str]) -> None:
        self._m = mapping

    def get_callsign(self, agent_type: str) -> str:
        return self._m.get(agent_type, "")


def _seq_clock() -> Callable[[], float]:
    n = {"t": 0}

    def _c() -> float:
        n["t"] += 1
        return float(n["t"])

    return _c


def _cascade_gc(**extra: Any) -> GroupChatConfig:
    """Two speakers per round and up to two cascade rounds: round 0 gives two replies, round 1 the other two, and
    the AD-915 gate stops round 2 once the four persisted replies converge."""
    return GroupChatConfig(agent_reactivity_enabled=True, max_agent_rounds=2, max_speakers_per_turn=2, **extra)


def _env(
    root: Path, *, gc: GroupChatConfig, shadow: Any,
    on_call: Callable[[int], Awaitable[None]] | None = None,
) -> tuple[ChatThreadStore, SimpleNamespace, TrustNetwork, list[str]]:
    """Four crew agents; the n-th direct_message across all of them is answered with _CASCADE[n] (the last repeats).
    ``on_call(n)`` is awaited before the n-th answer."""
    store = ChatThreadStore(root / "threads.db", clock=_seq_clock())
    bus = IntentBus(SignalManager(reap_interval=1.0))
    agents = {f"{t}_{i}": _FakeAgent(t) for i, t in enumerate(_CREW_TYPES)}
    tn = TrustNetwork()
    runtime = SimpleNamespace(
        chat_thread_store=store,
        intent_bus=bus,
        registry=_FakeRegistry(agents),
        ontology=None,
        callsign_registry=_FakeCallsigns({t: t.title() for t in _CREW_TYPES}),
        project_store=None,
        trust_network=tn,
        config=SimpleNamespace(group_chat=gc, communications=CommunicationsConfig(), attachments=None),
        deliberation_shadow=shadow,
    )
    calls = {"n": 0}

    def _handler(agent_id: str) -> Callable[[IntentMessage], Awaitable[IntentResult]]:
        async def _h(intent: IntentMessage) -> IntentResult:
            n = calls["n"]
            calls["n"] += 1
            if on_call is not None:
                await on_call(n)
            text = _CASCADE[min(n, len(_CASCADE) - 1)]
            return IntentResult(intent_id=intent.id, agent_id=agent_id, success=True, result=text)

        return _h

    for aid in agents:
        bus.subscribe(aid, _handler(aid), intent_names=["direct_message"])
    return store, runtime, tn, list(agents)


async def _run(store: ChatThreadStore, runtime: SimpleNamespace, ids: list[str], *, task_id: str | None = None) -> tuple[Any, list[dict[str, Any]]]:
    thread = store.create_thread(title="release planning", participants=ids, task_id=task_id)
    cap = store.append_message(thread.id, author_id="captain", role="captain", body="status team?")
    replies = await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body="status team?", captain_msg=cap)
    return thread, replies


async def test_armed_a_real_cascade_writes_one_row_and_moves_no_trust(tmp_path: Path) -> None:  # C13
    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
    thread, replies = await _run(store, runtime, ids)
    assert sorted(r["text"] for r in replies) == sorted(_CASCADE)  # premise: four replies
    (row,) = await shadow.read()
    m = row.measure
    assert row.thread_id == thread.id
    assert (m.reply_count, m.participant_count, m.round_count) == (4, 4, 2)
    assert (m.round0_spread, m.final_spread) == (pytest.approx(2 / 9), pytest.approx(_FINAL_SPREAD))
    assert (m.first_converged_round, m.converged_final, m.dissent_count) == (1, True, 0)
    assert (m.convergence_threshold, m.convergence_window) == (0.6, 12)
    assert tn.get_recent_events() == []  # AD-958 is off by default here, and the shadow writes no trust


async def test_off_the_same_fanout_emits_what_armed_emits_and_creates_no_file(tmp_path: Path) -> None:  # C14
    seen: dict[str, Any] = {}
    for label in ("armed", "off"):
        root = tmp_path / label
        root.mkdir()
        gc = _cascade_gc(deliberation_metrics_enabled=(label == "armed"), conversation_trust_enabled=True)
        shadow = await build_deliberation_shadow(gc, data_dir=root)
        assert (shadow is None) is (label == "off")
        store, runtime, tn, ids = _env(root, gc=gc, shadow=shadow)
        thread, replies = await _run(store, runtime, ids)
        seen[label] = (
            [(r["agent_id"], r["callsign"], r["text"]) for r in replies],
            [(m.author_id, m.role, m.body) for m in store.list_messages(thread.id, limit=1000)],
            [(e.agent_id, e.success, e.weight, e.intent_type, e.verifier_id) for e in tn.get_recent_events()],
        )
    assert seen["off"] == seen["armed"]
    assert seen["armed"][2]  # premise: AD-958's credit ran in both, so its output is compared too
    assert not (tmp_path / "off" / DELIBERATION_SHADOW_DB).exists()
    assert (tmp_path / "armed" / DELIBERATION_SHADOW_DB).exists()


async def test_a_captain_message_during_the_cascade_is_not_measured(tmp_path: Path) -> None:  # C15
    holder: dict[str, Any] = {}

    async def _captain_speaks(n: int) -> None:
        if n == 2:  # the first answer of round 1
            holder["store"].append_message(holder["thread_id"], author_id="captain", role="captain", body="hold on, new figures")

    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, _tn, ids = _env(tmp_path, gc=gc, shadow=shadow, on_call=_captain_speaks)
    thread = store.create_thread(title="release planning", participants=ids)
    holder.update(store=store, thread_id=thread.id)
    cap = store.append_message(thread.id, author_id="captain", role="captain", body="status team?")
    replies = await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body="status team?", captain_msg=cap)
    assert any(m.body == "hold on, new figures" for m in store.list_messages(thread.id, limit=1000))  # premise
    (row,) = await shadow.read()
    assert (row.measure.reply_count, row.measure.round_count) == (len(replies), 2)
    assert row.measure.round0_spread == pytest.approx(2 / 9)


async def test_a_failed_cascade_round_records_the_rounds_before_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C16
    real = thread_fanout._fan_one_round
    seen = {"n": 0}

    async def _second_round_fails(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        seen["n"] += 1
        if seen["n"] == 2:
            raise RuntimeError("the round was lost")
        return await real(*args, **kwargs)

    monkeypatch.setattr(thread_fanout, "_fan_one_round", _second_round_fails)
    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, _tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
    _thread, replies = await _run(store, runtime, ids)
    assert len(replies) == 2  # premise: round 0 only
    (row,) = await shadow.read()
    assert (row.measure.reply_count, row.measure.round_count, row.measure.first_converged_round) == (2, 1, None)


async def test_a_cancelled_fanout_records_nothing_and_the_cancel_propagates(tmp_path: Path) -> None:  # C17
    entered = asyncio.Event()

    async def _round_one_waits(n: int) -> None:
        if n >= 2:
            entered.set()
            await asyncio.Event().wait()

    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, _tn, ids = _env(tmp_path, gc=gc, shadow=shadow, on_call=_round_one_waits)
    task = asyncio.create_task(_run(store, runtime, ids))
    await asyncio.wait_for(entered.wait(), 10)  # a guard against a hang only
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await shadow.read() == []


class _WaitingShadow:
    """Stands in for the store: ``record`` signals it was reached, then waits until cancelled."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()

    async def record(self, *args: Any, **kwargs: Any) -> bool:
        self.entered.set()
        await asyncio.Event().wait()
        return True


async def test_a_cancel_at_the_shadow_await_propagates_after_ad958_has_run(tmp_path: Path) -> None:  # C22
    shadow = _WaitingShadow()
    gc = _cascade_gc(deliberation_metrics_enabled=True, conversation_trust_enabled=True)
    store, runtime, tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
    task = asyncio.create_task(_run(store, runtime, ids))
    await asyncio.wait_for(shadow.entered.wait(), 10)  # a guard against a hang only
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert tn.get_recent_events()  # AD-958's credit ran before the shadow's await, and it stands


async def test_a_task_room_is_not_measured(tmp_path: Path) -> None:  # C18
    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, _tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
    _thread, replies = await _run(store, runtime, ids, task_id="task-1")
    assert replies  # premise: the room answered
    assert await shadow.read() == []
```

**Part 3 test table.** "First execution" is the orchestrator's one run on a scratch checkout of the first candidate (main `862ea38d3` plus the 2026-12-20 drafts, tree `386c1876117fe1bceb498e2a3ba9af7b8bf3baa9`; one pytest process, `-n 0`); every other figure is an estimate.

| Command | Cases | First execution, and what this amendment expects |
|---|---|---|
| `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad1428_s1_deliberation_shadow.py` | C1 to C25, 30 collected | first execution: C1 to C18, 23 passed in 33.8 s of test time. Amendment round 1 changed C10 and added C19 to C22; round 2 changes C10 and C21 and adds C23 to C25 (none executed); expected 30 passed, or 29 and C19 skipped where the user can write a read-only file |
| `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad958_conversation_trust.py tests/test_ad958c_peer_correction.py tests/test_ad1426_s1_belief_shadow.py` | the neighbours: AD-958's and AD-958c's tests of the fan-out S1 hooks, and AD-1426's store, whose module S1 does not edit | first execution: 36, 17 and 16 passed; they still prove the neighbours pass unchanged |
| `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad1346_admission_store_census.py tests/test_ad1270e2c_experience_models.py tests/test_ad1270e1_config_facade.py tests/test_ad1152_agentic_correlation.py tests/test_ad1185_config_profiles.py` | the pins this slice updates | first execution: 5, 138, 133, 41 and 119 passed |
| `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad1256_store_registry.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1270b_seam_contracts.py tests/test_reset_integration.py` | registry, fitness, seams, reset | not run at the first execution; expected to pass unchanged; #1929's contract recorded 112.8 s and 93.8 s for the first two |
| `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad1428_s2_credit_census.py` | S2's census over the S1 tree (no credit call added) | first execution: 5 passed and 1 failed in 10.8 s; C4 failed on the strategy_advisor row, whose reason held 39 characters against the minimum of 40. S2's amendment gives that row a true sentence above the minimum and keeps the minimum, so S2's six tests pass once the row is repaired (not re-executed) |

## 8. Checks and mutation table

Checks (after section 6 and 7):
- `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py` and `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline` (regenerate; commit both documents);
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_profiles.py --check`;
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_store_registry.py --check`;
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (no new `srp-size`, `layer-import`, `db-connect` or `unowned-task` row);
- `git diff --check`.

Mutants (all **not executed**; the executed-oracle call runs them):

| Label | Block | Mutation | Killed by |
|---|---|---|---|
| M1-1 | Section 2 | `_converged` reads all replies (no window) | C4 `window-reads-the-last-12` |
| M1-2 | Section 2 | `reply_spread` returns the mean Jaccard (no `1.0 -`) | C1, C3 |
| M1-3 | Section 2 | `first_converged_round` counts from 1 | C5, C13 |
| M1-4 | Section 2 | dissent uses `>=` the threshold | C5 |
| M1-5 | Section 2 | `round0_spread` reads all replies | C5, C13 |
| M1-6 | Section 2 | `final_spread` reads all replies, not each participant's latest | C20 (`moved`: 1 - (7/8 + 7/8 + 1) / 3, not 0.0); review round 1 found C5 and C15 never read `final_spread` |
| M1-7 | Section 3 | `append` skips the prune | C7 |
| M1-8 | Section 3 | `start` accepts any version | C8 |
| M1-9 | Section 3 | `record` re-raises | C9, C10 |
| M1-10 | Section 3 | `record` awaits `append` without `wait_for` | C10 (the outer guard times out) |
| M1-11 | Section 3 | `build_deliberation_shadow` ignores the flag | C11, C14 |
| M1-12 | Section 4 P-F1 | the property returns 0.6 always | C5 (`strict`) |
| M1-13 | Section 5 P-W1 | `round_ends` starts empty | C13 (`round_count`), C16 |
| M1-14 | Section 5 P-W2 | the append moves above `if not nxt` (counts an empty round) | C13 (`round_count` 3) |
| M1-15 | Section 5 P-W3 | the task-room guard is dropped | C18 |
| M1-16 | Section 5 P-W3 | `record` is awaited before AD-958's hooks and raises into the fan-out | C14, C22 (no credit before the cancel) |
| M1-17 | Section 6 P-R1 | the runtime line is removed | C12 |
| M1-18 | Section 6 P-S1 | the declaration is removed | `tests/test_ad1256_store_registry.py` (undeclared store) |
| M1-19 | Section 6 P-S4 | the census row is removed | `tests/test_ad1346_admission_store_census.py` |
| M1-20 | Section 2 | `round0_spread` reads every round-0 reply (the first candidate's expression) | C20 (`unchanged`: 2/3, not 1.0) |
| M1-21 | Section 2 | `round0_spread` reads each participant's first round-0 reply | C20 (`moved`: 1 - 7/8, not 0.0) |
| M1-22 | Section 3 | `_open` does not set the busy timeout | C10 (the statement list) |
| M1-23 | Section 3 | `start` skips `_WRITE_PROBE` | C19 (survives where C19 is skipped) |
| M1-24 | Section 2 | the participant bound is dropped (`spreads_measured` always True) | C21 (the stored spreads are not None) |
| M1-25 | Section 3 | `append` releases after its `try` instead of in `finally` | C10 (`released` stays False) |
| M1-26 | Section 3 | `append` does not take the writer lock | C25 (`[True, False]`) |
| M1-27 | Section 3 | `record` calls `measure_deliberation` on the event loop (no `asyncio.to_thread`) | C23 (`loop_ran` False, `left` set) |
| M1-28 | Section 3 | `params` writes `spreads_measured` as 1 always | C21 (the stored marker reads True) |
| M1-29 | Section 2 | the bound compares with `<` instead of `<=` | C21 (`at`: 44 participants at a bound of 44 omitted) |
| M1-30 | Section 3 | `record` passes `tuple(replies)` to the worker (the caller's reply dictionaries, not copies) | C23 (`text` reads the caller's change) |

## 9. Phases (the orchestrator; checkpoint after each)

- **M1, the measure and the store** (6 blocks and 2 new modules): Sections 2, 3 and 4 (P-F1), P-S1 to P-S5, and C1 to C11, C19 to C21 and C23 to C25 of the test file. Focused: those cases plus `tests/test_ad1256_store_registry.py` and `tests/test_ad1346_admission_store_census.py`.
- **M2, the flag and the hook** (10 blocks): Section 1 (P-C1), Section 5 (P-W1 to P-W3), P-R1, P-P1, P-P2, P-X1 to P-X3, the two regenerations, and C12 to C18 and C22. Focused: the part 3 table.
- **Trackers** (2 blocks): Section 7, then `gen_ad_ledger.py`.

Block count: 18 SEARCH and REPLACE blocks plus 3 new files (the measure, the store, the test file), above the guide of 12; section 3 says why one candidate.

## 10. Gate (main session only)

One broad gate for the S1 and S2 batch, after both are committed and the base (with #1929) is merged in: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1428-s1-s2 --receipt logs/gates/ad-1428-s1-s2.receipt.json`. The slice receipt labels are `ad-1428-s1` and `ad-1428-s2`; the batch gate's label joins them because one run covers both.

## 11. Review (one round, `git diff --cached`, with S2)

Brief: "Adds a default-off shadow measurement of group chat deliberation and its store. Verify: off, the fan-out is unchanged (no await, no file); armed, `record` cannot raise into the fan-out and is bounded; the measure uses `is_converged` over AD-958's window; no reply text, callsign or agent id is stored; the store is declared, in the SQL-write census and in reset tier 2; no trust or Hebbian call is added." Consumers: `group_chat_fanout` (must behave as before) and the baseline reader (must be able to read the rows and their stated limits).

## 12. PR body paragraph

> **AD-1428 S1 (#2076): the deliberation shadow.** New `group_chat.deliberation_metrics_enabled` (default off) and `deliberation_metrics_retention_days` (90). Armed, each group chat fan-out that is not a task room writes at most one row to `deliberation_shadow.db` after AD-958's hooks: counts, the spread of round 0 and of each participant's latest reply (1 minus the mean pairwise Jaccard of word sets), the first round whose replies the AD-915 facilitator reads as converged, the final reading (the one AD-958 makes, by construction), the dissent count, whether the spreads were computed (above a participant bound they are omitted, and the row says so) and the threshold and window. The measure runs on a worker thread and the write under the store's own lock, both inside one deadline. A new pure module computes them with no LLM and states their limits once: wording is not stance, and one model behind every crew member makes wording alike. No reply text, callsign or agent id is stored; no reply, trust value, turn or ending changes; off creates no file and adds no await. Arming it to start the baseline is the Captain's decision 2 on #2076. Refs #2076.

## 13. What this does not change

- `config/system.yaml` (the flag stays off; AD-958 stays armed: decisions 2 and 1 are the Captain's). `_fan_one_round`, the AD-915 gate, AD-958's credit and AD-958c's detector. No event type, API model, websocket shape or `ui/` file (section 17, A3, A4). No new `thread_mode`.
- **Shared files with #1929 (built first):** `src/probos/cognitive/storage_declarations.py` (#1929 S1 and S2b edit the qualification store's notes at `:337-338`; this slice appends a declaration after `:366`: separate hunks, so a merge forward applies both); `tests/test_ad1270e1_config_facade.py:1603` (the same line: take #1929's count and add 2; keep both comment lines); `tests/test_ad1152_agentic_correlation.py` after `:404` (both append pop lines: keep both); `docs/development/config-profiles.yaml` (both change the census at `:15-25` and append a flag row before `ci_divergences:`: keep both rows and set each count to #1929's value plus this slice's delta, then `check_config_profiles.py --check`); `docs/development/config-reference.md` and `config-facade-baseline.yaml` (regenerate after the merge, never hand-merge); `PROGRESS.md` and `DECISIONS.md` (top insertions; keep both, newest first); `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` (both batches regenerate them: regenerate with `gen_ad_ledger.py` after the merge, never hand-merge).
- **Old and new installs.** An old install running this code: no file until the flag is armed; armed, `start()` creates schema version 1. The new file under old code: nothing opens it, and an old tier-2 reset does not list it, so it stays in place, unread.

## 14. Tracking

PROGRESS.md and DECISIONS.md (P-T1, P-T2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (no BF).

## 15. Acceptance criteria

- [ ] C1 to C25 pass at `-n 0` (C19 may skip where the user can write a read-only file); the part 3 neighbours pass; the mutants marked killed are killed.
- [ ] Off: no file, no await added, and C14's two runs emit the same replies, messages and trust events (#2076 acceptance line 1 for S1).
- [ ] The store is declared, in the SQL-write census, in reset tier 2, and the section 8 checks are green.
- [ ] No added prose line holds the three banned stems (code lines calling an existing API by its own name excepted, section 4); tracker and commit text hold none of `gen_ad_ledger.py`'s status words.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-20, main `862ea38d3`)

```
git log -1 --format=%H HEAD          862ea38d3ff45b04cdefdc14083d59ccb76a97f5
routers/thread_fanout.py:76          _CONVERGENCE_WINDOW = 12
routers/thread_fanout.py:545-584     async def _fan_one_round(... _semantic_replies ..., captain_turn ...); docstring :575-578 (round 0 window ends before the Captain message)
routers/thread_fanout.py:591, :609-613  prior = store.list_messages(...); recent_agent_msgs = last _CONVERGENCE_WINDOW persisted, role agent; facilitator.facilitate(...)
routers/thread_fanout.py:658         semantic_texts: list[str] = [""] * len(speaking_order)
routers/thread_fanout.py:1093-1106   asyncio.gather(...); replies = non-declined; _semantic_replies.extend({"agent_id", "callsign", "text": semantic_text})
routers/thread_fanout.py:1217-1277   _record_conversation_trust; :1234-1235 task_id guard; :1243 ChatFacilitator.from_config(runtime.config); :1251 convergence_window=_CONVERGENCE_WINDOW
routers/thread_fanout.py:1558-1565   async def group_chat_fanout(runtime, thread_id, *, captain_body, captain_msg, opener_id=None)
routers/thread_fanout.py:1577-1580   docstring: SYNCHRONOUS, awaited in the POST
routers/thread_fanout.py:1642-1643   all_replies, semantic_replies initialised
routers/thread_fanout.py:1695-1711   round0 = await _fan_one_round(... before=captain_msg.created_at ...); all_replies.extend(round0)
routers/thread_fanout.py:1824-1847   cascade round; except Exception -> break (:1838-1843); if not nxt: break; all_replies.extend(nxt); last = nxt
routers/thread_fanout.py:1851-1853   _record_conversation_trust(...); _observe_conversation_corrections(...); return all_replies
cognitive/chat_facilitator.py:196-226  ChatFacilitator.__init__ (self._conv_threshold :215; :222-223 AD-958a)
cognitive/chat_facilitator.py:225-281  from_config (convergence params do not depend on broadcast or the override)
cognitive/chat_facilitator.py:333-352  is_converged
cognitive/conversation_trust.py:57-99  extract_conversation_trust_outcomes; :77-79 window and is_converged
cognitive/similarity.py:4-19         jaccard_similarity (0.0 for two empty sets); text_to_words
cognitive/belief_shadow_store.py:115-125  _scalar; _release (the release call is at :123): the form the new store's own _scalar and _release copy (not imported; the module is not edited)
cognitive/belief_shadow_store.py:128     class BeliefShadowStore (S1 adds nothing to the module)
scripts/check_architecture_principles.py:192  db-connect matches sqlite3.connect and aiosqlite.connect only; the new store connects through the factory
cognitive/belief_shadow.py:287-304   build_belief_shadow (the pattern build_deliberation_shadow follows)
cognitive/storage_declarations.py:340-367  cognitive.belief-shadow, the last declaration; :367 ")"
runtime.py:3145-3153                 _social_verification; AD-1426 build_belief_shadow block; _orientation_service
config_models/experience.py:445      class GroupChatConfig; :485 conversation_trust_enabled; :592-594 the last three fields; :596-612 the validator
config.py:3985                       group_chat: GroupChatConfig = GroupChatConfig()
config/system.yaml:2552              conversation_trust_enabled: true
__main__.py:2894-2895, :2997         belief_shadow.db in tier 2 and in _file_purpose
census table module :113-118         STORE_WRITE_FILES, belief_shadow_store row :115, counselor :117, drill_calendar_store :118
tests/test_ad1346_admission_store_census.py:112-113   69 System, 82 found
tests/test_ad1346_admission_store_census.py:51-85     the census scans SQL write string literals; the store's writers are _INSERT, _PRUNE and the schema script, unchanged by _release (it adds none), so P-S4's row and the two counts (69 to 70) stand
tests/test_ad1270e2c_experience_models.py:131-166    GroupChatConfig dump ends 'force_facilitation_min': 0}
tests/test_ad1270e1_config_facade.py:1602-1603       field_definitions == 1920
tests/test_ad1152_agentic_correlation.py:402-404     the last pop before the deleted-fields block
docs/development/config-profiles.yaml:15-25, :766-778  census counts 456/236/220/86/150; the last flag row and ci_divergences
scripts/check_architecture_principles.py:187-188, :48-55  SRP_MAX_BODY_LINES = 500, SRP_MAX_DIRECT_METHODS = 15; gated categories srp-size, layer-import, db-connect, unowned-task
protocols.py:325-371                 DatabaseConnection (release method at :356); ConnectionFactory.connect
storage/sqlite_factory.py:18-38      connect returns an aiosqlite connection
threads/__init__.py:301-311, :1395-1404, :1586-1593  create_thread(..., task_id=None, ...), append_message, list_messages
consensus/trust.py:116-129           TrustEvent fields agent_id, success, weight, intent_type, verifier_id
tests/test_ad958_conversation_trust.py:180-251       the fan-out harness copied in section 7
tests/test_ad1426_s3_observable_mismatch.py:343-361  the boot pattern copied in C12
pyproject.toml:9, :181, :190         requires-python >=3.12; asyncio_mode auto; timeout 180
git ls-files src/probos | grep -c "\.py$"            1168
Re-read in amendment round 1 (2026-12-20, same base):
routers/thread_fanout.py:701         "An agent listed twice in one round (a duplicate roster, not deduplicated upstream) is dispatched twice"
routers/thread_fanout.py:1240, :1250 hasattr(tn, "record_outcome"); max_outcomes=getattr(cfg, "conversation_trust_max_outcomes", 4)
proactive.py:4860-4861               from probos.routers.thread_fanout import group_chat_fanout; await group_chat_fanout(
config/system.yaml:2525              agent_initiated_kickoff_enabled: true
config_models/experience.py:488      conversation_trust_max_outcomes: int = 4; :544 agent_initiated_kickoff_enabled: bool = False
storage/sqlite_factory.py:36-37      aiosqlite.connect(target, uri=read_only); no busy_timeout is set by the factory
cognitive/conversation_trust.py:81-90  distinct contributors, sorted, distinct[:max_outcomes]
Re-read in amendment round 2 (2026-12-20, same base):
cognitive/similarity.py:17-19        text_to_words: set(text.lower().split()); words split on whitespace only (C21's tokens)
cognitive/chat_facilitator.py:341-352  is_converged: min_messages, then min_agents distinct, then the mean pairwise Jaccard >= threshold
config_models/experience.py:456-457  convergence_min_messages 4, convergence_min_agents 2 (C21's windows hold 12 replies from 12 agents)
config/ontology/organization.yaml    19 "tier:" lines: 18 "tier: crew" and one "tier: external" (the Captain, :29); the reason for MAX_SPREAD_PARTICIPANTS = 32
crew_utils.py:58-66                  _WARD_ROOM_CREW, the legacy fallback roster: 15 types
docs/development/engineering-principles.md:56  Scheduler-dependent tests: a handshake, a held clock or a margin far from the property, else process_timing(reason=...)
```

## 17. Absence Verified (2026-12-20 at `862ea38d3`)

```
A1 CLAIM: nothing in src/probos measures dissent, spread or time to agreement
   RUN:   (design comment, at 59093b6a) grep "dissent|time_to_first_agreement|opinion_spread|hidden.profile" src/probos
   FOUND: consultation/templates.py:61-69 (decision-record text) only
   HOLDS: yes at 59093b6a; the executed-oracle call reruns it at the base (section 19)
A2 CLAIM: no function defines a converged cluster of replies
   RUN:   Grep "def " cognitive/chat_facilitator.py; Grep "def |is_converged" cognitive/conversation_trust.py
   FOUND: is_converged returns one boolean for a window (:333-352); conversation_trust credits every distinct contributor (:81-99)
   HOLDS: yes for both modules; a repo-wide grep for "cluster" is in section 19
A3 CLAIM: no event type, API model or websocket shape is touched
   RUN:   the blocks of section 6 (files listed in section 4)
   FOUND: no events.py, event_registry, api_models.py, routers other than thread_fanout.py, or ui/ path
   HOLDS: yes
A4 CLAIM: no HXI lane overlap on the hooked files
   RUN:   git log --since=2026-12-01 --format="%h %ad %s" -- src/probos/routers/thread_fanout.py src/probos/cognitive/chat_facilitator.py
   FOUND: 1c8707871 (#2171), e116438ca (#1876), d22909825 and 76d46e252 (#2143), 3db5690a4 (#2142): all merged; gh pr list --state open -> []
   HOLDS: yes: no open PR touches them
A5 CLAIM: nothing else releases a protocol connection through a public helper S1 could reuse
   RUN:   Grep "^async def [a-z]\w*\(\s*(db|conn|connection): [\"]?DatabaseConnection" src/probos; Grep "def |class " storage/sqlite_factory.py; Grep "def " storage/
   FOUND: admission/report.py:78 run_query, cognitive/journal_token_report.py:136 (readers); no release helper
   HOLDS: yes (hence the store's own `_release`; the Q1 decision rules out adding a public alias to AD-1426's module)
A6 CLAIM: no test pins a count of reset-tier files
   RUN:   Grep "RESET_TIERS|== \d+|len\(" tests/test_reset_integration.py
   FOUND: membership checks only (:227-229)
   HOLDS: yes
```

## 18. Prior Art and Blind Spots (date used: 2026-12-20)

- **Internal.** `docs/research/crew-belief-consistency.md` section 8, mitigation g (dissent rate, time to first agreement, first-round against last-round spread) and the warning against enforced disagreement (line 357): S1 measures and enforces nothing. The store form is AD-1426's (`prompts/ad-1426-s1-belief-shadow-ledger.md` sections 3 and 6).
- **External** (two searches, from search summaries; full texts not read):
  - Delphi methods separate consensus, agreement and stability between rounds, with no agreed criterion (von der Gracht's line of work; [BMC Med Res Methodol 2007, 7:52](https://bmcmedresmethodol.biomedcentral.com/track/pdf/10.1186/1471-2288-7-52)). **Absorbed:** S1 records dispersion (the spreads) and agreement (the facilitator's reading) as separate figures, and the threshold with each row. Per-agent stability between rounds is **considered, deferred** to S3b, which owns retraction.
  - Multi-agent LLM debate work measures collapse with stance entropy ([arXiv 2606.03032](https://arxiv.org/html/2606.03032)) and a per-round collapse and correction ledger ([Measuring Collapse and Correction in Homogeneous-Panel LLM Debate](https://arxiv.org/pdf/2609.35279)); [Redundancy Is Not Independence](https://arxiv.org/pdf/2611.37216) measures homogenisation. **Rejected for S1:** stance labels need an LLM (the LLM-independence rule). **Adapted:** `first_converged_round` and the two spreads are the lexical, per-round analogue. Independence weighting is S3's.
- **Reference projects.** No relevant row of `docs/research/reference-projects.md` is overdue on 2026-12-20 (AutoGen and CrewAI were checked 2026-11-02, interval 180 days). Hermes Agent (2026-06-06) is overdue and not relevant: considered, deferred. No row changes.
- **Blind spots named.** The in-round gate reads the persisted thread (earlier turns included) while S1 reads one fan-out, so a chat can end on the gate with S1 reading it unconverged; a declined member is invisible; a mid-thread Captain turn starts its own fan-out and its own row, as an agent-initiated kickoff does, so rows are per measured fan-out and `thread_id` groups them; the dissent count can be non-zero while the facilitator reads the window as converged (that is the point of the figure).

## 19. Executed-oracle plan (the later call)

In `G:\tmp\arch-oracle-2076` at the base: apply sections 1 to 7 (M1, then M2); run the part 3 table at `-n 0`, recording each duration; run the section 8 checks; rerun A1 at the base and `Grep -i "cluster" src/probos`; run M1-1 to M1-30 one at a time (M1-27 costs about ten seconds of guard waits) (record whether C19 ran or skipped, since M1-23 depends on it) against the overlay (each restored before the next) and record killed or survived; record the base tree and the sha256 of each changed file as the campaign of record, and which mutants to rerun if a file differs. If C13's premise is red, report the replies per round and stop for the Architect.

## 20. Questions for the orchestrator or the Captain

- **Q1, decided by the orchestrator (in the envelope, reversible), 2026-12-20: a local helper.** The three stems are banned from prose that reaches GitHub or the tracker generators, not from a Python code line that calls an existing API by its own name: nothing parses code for them (no hit in `scripts/`, `.github/` or `tests/` for GitHub's issue-linking keyword phrases or an alternation of the three stems; `scripts/gen_ad_ledger.py:127-131` reads tracker and commit text only). So the store calls the connection's release method in its own `_release`, and AD-1426's module is not edited.
- **Captain (not this lane's):** decision 1 (AD-958 disarm or exception: S2 records it); decision 2 (arm `deliberation_metrics_enabled` to start the baseline, after this merges); decision 3 (S3 enforce, later).

## Sweep: every sentence that describes behaviour

| Where | Sentence class | Checked against |
|---|---|---|
| `deliberation_metrics` module docstring | meaning of each figure (one opinion per participant in both spreads; `spreads_measured` and the participant bound); the limits (their one home) | `measure_deliberation`, `_latest_by_participant`; C1 to C5, C20, C21 |
| `MAX_SPREAD_PARTICIPANTS` docstring | what it bounds, the cost it bounds, why 32 | `measure_deliberation`; `config/ontology/organization.yaml`; C21 |
| `DeliberationMeasure`, `reply_spread`, `measure_deliberation` docstrings | units, clamping | the code beside them |
| store module docstring | at most one row and when none; per-call connection with the busy timeout, refusal (the write probe included), the writer lock, prune, no content, `record` measures on a worker thread and raises nothing, the deadline's limits (their one home: the abandoned measure, the release behind a running call, the busy timeout) | `_open`, `start`, `append`, `record`, `read`; C7 to C10, C19, C23 to C25 |
| `RECORD_TIMEOUT_SECONDS`, `BUSY_TIMEOUT_MS`, `_WRITE_PROBE` docstrings | what each bounds or proves; the busy timeout covers locks held outside the writer lock | `record`, `_open`, `start`, `read`; C10, C19, C25 |
| section 3 edge cases and Growth | cancellation at each await; repeated speaker; participant bound; slow measure; running statement; two appends; kickoffs | C17, C20 to C25; `proactive.py:4861` |
| `start`, `append`, `record`, `read`, `build_deliberation_shadow` docstrings | return values, logging, cancellation, the lock, the worker thread | the code; C8 to C11, C23, C25 |
| config comment (P-C1) | what arming does; off by default; retention | `build_deliberation_shadow`; `append` |
| facilitator property docstring (P-F1) | the value returned | `is_converged` `:352` |
| store `_release` docstring and warning | logs the exception type, raises nothing; names AD-1428's store | the helper's body; the form of `belief_shadow_store.py:121-125` |
| P-W1 to P-W3 comments | round ends; no await off; task room; raises nothing | the call site; C11, C14, C18 |
| P-R1 comment | off builds nothing | `build_deliberation_shadow` |
| declaration notes (P-S1) | built when, released, version rule, reset | the store; P-S2 |
| profile row (P-P2) | what the two evidence tests prove | C13, C14 |
| P-X1 to P-X3 comments | why each pin moves | P-C1 |
| P-T1, P-T2, PR paragraph | the change, what the Captain sees, the decisions | sections 1, 3, 13 |
