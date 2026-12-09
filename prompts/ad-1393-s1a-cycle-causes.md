# AD-1393 S1a (#1973, slice 1a of AD-1393 S1): each cognitive cycle records why it ran, under the id its journal rows carry

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09
**Revised by:** orchestrator (Copilot), 2026-12-09: the case count 41 corrected to 42 (the sum of section 5's table, confirmed by running the new file) and non-ASCII punctuation made ASCII; no design change.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09: amendment A1, test I1 only: the three recorded times come from a step clock (`_StepClock`) and the order check is strict, so M24 and M25 are killed on a host whose `time.time()` ticks coarser than a cycle; production code and counts unchanged.
**Revised by:** orchestrator (Copilot), 2026-12-09: the build base moved from `5180b85e` to `4bf3d151` (BF-1036 slice 1 and BF-1030 S3b merged, as section 12 expected). Since `5180b85e` the four files this change edits (`cognitive_agent.py`, `journal.py`, `PROGRESS.md`, `DECISIONS.md`) changed in two commits only, both tracker entries (`git log 5180b85e..4bf3d151` over them); the two code files are identical, and the oracle applies every block of section 6 once at the tree of `4bf3d151`. No design change.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09: amendment A2, review round 1 repair. F1: the write is kept and the claim corrected (a cancellation that lands in the write may leave the row, which is true of the cycle; D4, P2), pinned by I6. F2: `classify_cause` raises no Exception (exact `datetime` only, a time that does not convert is 0.0, an unreadable intent is `other`; A3 below states the exact guard), and the cause, journal and start time are read before `bind_cycle` so the `try` follows it at once (D10), pinned by U5. Mutants M26-M29; 18 functions, 47 cases. The orchestrator, 2026-12-09, after the mutation campaign of amendment A2 (M20 and M22 gave no verdict: I6's holding journal waits for a cancellation that the mutant never lets arrive, and pytest-timeout's thread method then kills the whole pytest process on Windows instead of failing the test): I6's journal holds on its first write only and every wait for the code under test is bounded (`asyncio.wait_for(..., timeout=10)` in I3 and I6), so a regression fails the test and the run keeps its verdict. No function or case is added. `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment A3, review round 2 repair (R2-1 to R2-3, each a claim of A2): `classify_cause` is described as it behaves (raises no Exception; a field that is missing, or whose getter raises AttributeError, reads as absent; any other Exception gives `other`), pinned by a fifth U5 case (M30); D10, the lifecycle docstring and P1 state the binding guarantee (a read before `bind_cycle` raises only under an injected getter or clock, and then nothing is bound), not an unconditional lifecycle entry; the claim that a cancellation inside aiosqlite's await cannot be landed is withdrawn: I7 lands one on aiosqlite's worker thread through its public `set_trace_callback` and kills M31 (the journal's own `except BaseException`). Production code changes in docstrings only. 19 functions, 49 cases. The orchestrator, 2026-12-09: A3 applied as the Architect wrote it; the A2 sentence above on F2 now says "raises no Exception" (the same narrowing); no other change.
**Status:** ready to build. **Base:** main `4bf3d151`. **Dependencies:** AD-1360 (merged: `cycle_trace`, `_run_cycle_bound_lifecycle`); BF-901 (merged: `token_source`). Batch partner: AD-1393 S1b (one gate, one merge). **Estimated tests:** 19 new functions, 49 cases, in `tests/test_ad1393_s1a_cycle_causes.py`; no existing test changes.
**Allocates:** no AD or BF number (AD-1393 is #1973).

## 1. Problem

AD-1392 (#1972) cannot be measured. Nothing records why a cognitive cycle ran: whether it was a reaction to a post, a duty, free time, a Captain priority, a crew DM or a game move. The 88% reaction share in the epic was counted by hand from one day of logs.
- Every cycle's model calls are already journal rows with its AD-492 id (`cognitive_agent.py:4786-4809`, `correlation_id=observation.get("correlation_id")`).
- The id is issued and bound in one place (`_run_cycle_bound_lifecycle`, `cognitive_agent.py:7708-7728`).
- The cause can be read from the intent at that point: Ward Room params at `ward_room_router.py:747-760`, the proactive `duty` at `proactive.py:1436-1448`, the game payload at `recreation/turns.py:234-253`.
- Nothing joins the cause to the id.

## 2. Solution

- New `src/probos/cognitive/cycle_cause.py`:
  - `classify_cause(intent) -> CycleCause`: counts exact types only (no subclass, no mock); raises no Exception (a field that is missing, or whose getter raises `AttributeError`, reads as absent; any other `Exception` gives `other`).
  - `cycle_outcome(result) -> str`.
  - `record_cycle_cause(journal, ...)`: raises no Exception (a cancellation goes on); passes over anything that is not a real `CognitiveJournal`.
- `cognitive/journal.py`:
  - A new table `cycle_causes`, created if missing, with three indexes.
  - `CognitiveJournal.record_cycle_cause` (`INSERT OR IGNORE`, the first row kept).
  - `prune` gives the table the journal's retention and row cap.
- `cognitive_agent.py`, `_run_cycle_bound_lifecycle`:
  - Classifies before the lifecycle runs.
  - After the lifecycle returns, writes one row with the outcome.
  - When it raises `Exception`, writes one `error` row and re-raises.
  - A cycle cancelled while its lifecycle runs writes nothing. A cancellation that lands in the write itself goes on and may leave the row (D4).
- The research report is committed (section 0).

Heavier designs not taken:
- **A cause column on every journal row.** It would repeat the cause per model call and change the hot `record` signature. One row per cycle is the join.
- **A buffered writer task.** It adds a lifecycle owner and a flush. One awaited INSERT per cycle costs the same as the journal's own per-call rows.
- **The OpenTelemetry SDK.** A new dependency and a collector; the journal is already the store.
- **A cause on Ward Room posts.** That is S1b. Posts are deleted after 7 days; the journal keeps 14.

## 3. Decisions

- **D1 Order.** S1 ships before AD-1394 because the baseline clock starts at its merge (#1972, the research note of 2026-11-29). S1a and S1b are one batch.
- **D2 One call site.** `_issue_cycle_id` is called at `:3114` (a perceive outside any bound cycle) and `:7721` only. Every other `bind_cycle`/`cycle_scope` call binds an id that already exists again (AV2). So the cause is taken where `:7721` issues the id. `move_required` reaches `_run_recreation_turn` inside the bound cycle (`:7750-7753`, `:8246`), so a game move writes one row.
- **D3 Classes** (the 11-30 decision on #1973; `call` reserved for AD-1390):

| Intent | Condition (exact types) | cause / sub_kind |
|---|---|---|
| `ward_room_notification` | `is_captain is True` | priority / captain |
| | else `was_mentioned is True` | priority / mention |
| | else `is_dm_channel is True` | priority / crew_dm |
| | else | reaction / "" |
| `proactive_think` | `params["duty"]` is a non-empty dict | duty / "" (duty_id kept) |
| | else | free / "" |
| `move_required` | - | free / game (thread kept) |
| `direct_message` | - | priority / dm |
| anything else | - | other / "" (the intent column names it) |

  The precedence follows `_classify_concurrency_priority` (`:816-830`). The thread, author and `trigger_post_id` are kept for Ward Room intents; S1b sets `trigger_post_id`.
- **D4 When the row is written.** One row, after the lifecycle: `answered`, `no_response` (a bare `[NO_RESPONSE]`), `failed`, `none`, or `error` (raised, then re-raised). A cycle cancelled while its lifecycle runs writes no row, and nothing is awaited after the cancellation; S2 counts such cycles as `untagged`. Once the lifecycle has returned or raised, its row is being written (an INSERT and a commit, about a millisecond). A cancellation that lands in that write still propagates, and may leave the row, because aiosqlite has already queued the INSERT on its thread and the next commit keeps it. The row is then true of the cycle: the lifecycle ran and its tokens were spent. Rejected (round 1 F1): shielding the write (an unowned inner task that can outlive the AD-824 shutdown sweep; `check_architecture_principles.py:199` would not count it) and undoing it on cancellation (it awaits while cancelled, on a shared connection). `started_at` is taken inside the AD-672 slot; `intent_created_at` (`IntentMessage.created_at`) gives the queue wait.
- **D5 Storage.**
  - The table lives in `cognitive_journal.db`, already declared `cognitive.journal` and bounded (`cognitive/storage_declarations.py:68-91`), so there is no declaration change.
  - Same prune loop (`runtime.py:4219-4229`), same `retention_days` and `max_rows`. No Ward Room schema change.
  - Holds ids, classes, times and one outcome word; no text from posts, prompts or replies.
  - `wipe()` is unchanged, the same as `chain_traces`.
- **D6 Cost and responsiveness.** One INSERT and commit per cycle, awaited inside the cycle like the journal's per-call rows (`:4786`). The write raises no Exception (a cancellation goes on, D4). A journal that is not real (None, or a test runtime's mock, spec'd or not: `issubclass(type(j), CognitiveJournal)`) is skipped without a call.
- **D7 No setting.** It is measurement and changes nothing the crew sees, and the baseline depends on it being on. It is gated already by `cognitive_journal.enabled`: no journal, no row.
- **D8 Layers.** `cycle_cause` imports `journal`; `journal` imports nothing from `cycle_cause` (it reads the cause's fields, as `record_chain_trace` reads a trace's).
- **D9 Architecture.**
  - `CognitiveJournal` gains one method. It is already baselined srp-size debt with triggers lines and methods (`architecture-baseline.yaml:578-586`); the checker gates no magnitude (`check_architecture_principles.py:42`).
  - `CognitiveAgent` gains no method.
  - No new database connection and no task. The store-writes census lists `journal.py` as one file row (`fixtures/ad1346_store_census.py:119`), and `cycle_cause.py` holds no SQL.
- **D10 Nothing between the bind and the `try`** (round 1 F2; narrowed in round 2). `classify_cause` raises no `Exception`:
  - Only an exact `datetime` is converted; a subclass or a mock of one gives 0.0 with no call.
  - A time that does not convert gives 0.0 (a naive `datetime.min` raises OSError on Windows; a zone's `utcoffset` may raise).
  - A field that is missing, or whose getter raises `AttributeError`, reads as absent, as `getattr`'s default makes it (Python's meaning of `AttributeError`: `hasattr` is False): an empty name (so `other`), params `{}`, an empty id, time 0.0. A real `IntentMessage` has all four as plain dataclass fields (`types.py:61-67`). Any other `Exception` while classifying gives `other`, logged at DEBUG. A `BaseException` that is not an `Exception` goes on.
  - The cause, the journal and `started_at` are read before `bind_cycle` (still inside the AD-672 slot, `:8443-8444`), and `try:` is the statement after it, so once `bind_cycle` has returned the `finally` resets the binding on return, raise and cancellation. With the real runtime and clock those reads do not raise. Under injection they can: an intent getter raising a `BaseException` that is not an `Exception`, a runtime getter raising other than `AttributeError`, or a clock that raises; as at base, `_issue_cycle_id` and `bind_cycle` (which raises before it sets, `cycle_trace.py:64-66`) can too. Such a raise comes before anything is bound: the caller's binding is kept, no lifecycle runs, no row is written, and the exception goes on to the caller. This is a guarantee about the binding, not that the lifecycle is entered.

## 4. Consumers

| Consumer | Effect |
|---|---|
| `handle_intent`, both call sites (`:8424`, `:8448`) | Same result, same exceptions; one row written |
| Tests that patch `_run_cognitive_lifecycle` with a `None` or mock runtime (8 files) | No call: the journal is not real |
| Journal readers (`get_token_usage*`, doctor `token_accounting_check`, AD-617b) | Read `journal` only, so unchanged |
| `prune` callers | Count also includes deleted cause rows |
| AD-1393 S2 (next) | Joins `cycle_causes.cycle_id = journal.correlation_id` (I4 holds the join) |

## 5. Tests

`tests/test_ad1393_s1a_cycle_causes.py`: 19 functions, 49 cases.

| Id | Test | Cases |
|---|---|---|
| U1 | `test_each_intent_is_classified_by_its_cause` | 12 |
| U2 | `test_only_exact_values_make_a_priority_or_a_duty` | 6 |
| U3 | `test_the_cause_carries_the_trigger_ids_and_the_intent_time` | 1 |
| U4 | `test_the_outcome_names_what_the_cycle_returned` | 6 |
| U5 | `test_the_classifier_raises_no_exception_and_reads_only_an_exact_datetime` | 5 |
| J1 | `test_the_journal_keeps_the_first_row_for_a_cycle` | 1 |
| J2 | `test_a_journal_from_before_this_change_gains_the_table_and_keeps_its_rows` | 1 |
| J3 | `test_prune_drops_cause_rows_past_the_retention` | 1 |
| J4 | `test_prune_caps_cause_rows_oldest_first` | 1 |
| J5 | `test_a_blank_cycle_id_or_an_unstarted_journal_records_nothing` | 1 |
| W1 | `test_anything_but_a_real_journal_is_passed_over` | 4 |
| W2 | `test_a_journal_that_raises_is_logged_and_passed_over` | 1 |
| I1 | `test_each_cycle_through_handle_intent_writes_one_row_under_its_own_id` | 2 (with and without a concurrency slot) |
| I2 | `test_a_lifecycle_that_raises_writes_an_error_row_and_raises` | 1 |
| I3 | `test_a_cycle_cancelled_while_its_lifecycle_runs_writes_no_row` | 1 |
| I4 | `test_the_cause_row_joins_its_cycles_journal_rows_by_id` | 1 |
| I5 | `test_without_a_real_journal_the_cycle_returns_its_result_unchanged` | 2 |
| I6 | `test_a_cancel_that_lands_in_the_write_goes_on_and_leaves_the_cycles_answered_row` | 1 |
| I7 | `test_a_cancel_inside_the_journals_insert_goes_on_through_its_handler` | 1 |

Real `CognitiveJournal` on `tmp_path`, real `handle_intent`. No LLM runs, nothing sleeps (I7 holds aiosqlite's worker thread on an event the test sets, bounded at 10 s), no live data is read.

## 6. Implementation

### Section 0: the research report (not a block)

Stage `docs/research/crew-attention-budget-research.md` byte-for-byte, as the main checkout holds it untracked: 42,858 bytes, 101 lines. Record its sha256 in the PR body. Do not edit it; the corrections are in the DECISIONS entry.

### Section 1: new module

CREATE: `src/probos/cognitive/cycle_cause.py`
```python
"""AD-1393 S1a (#1973): why each cognitive cycle ran, classified from its intent and kept in the cognitive journal.

The crew attention budget (AD-1392, #1972) is measured before anything changes. A cycle's id is issued and bound by
``CognitiveAgent._run_cycle_bound_lifecycle`` (AD-1360), and every journal row of the cycle carries it as
``correlation_id``, so a cycle's token cost is a join on that id (BF-901's ``total_tokens`` and ``token_source``), not
a column here. This module holds three parts:

* ``classify_cause`` maps an intent to a ``CycleCause``: the cause class, a sub-kind and the ids of what set it off.
  It counts exact types only (a subclass or a mock of one does not count), so a test runtime's MagicMock classifies
  as ``other``. It raises no ``Exception``: a field that is missing, or whose getter raises ``AttributeError``, reads
  as absent (``getattr``'s default); any other ``Exception`` while classifying gives ``other``; a time it cannot
  convert is 0.0.
* ``cycle_outcome`` names what the cycle returned in one word.
* ``record_cycle_cause`` writes the cycle's row through ``CognitiveJournal.record_cycle_cause``. It raises no Exception;
  a cancellation goes on.

Measurement only: nothing here admits, refuses or changes a cycle or what it returns; its one write is awaited inside
the cycle, as the journal's per-call rows are. ``call`` is reserved for AD-1390's call marker
(#1966); nothing classifies as it yet.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Final, cast

from probos.cognitive.journal import CognitiveJournal

logger = logging.getLogger(__name__)

CAUSE_REACTION: Final = "reaction"
CAUSE_DUTY: Final = "duty"
CAUSE_FREE: Final = "free"
CAUSE_PRIORITY: Final = "priority"
CAUSE_CALL: Final = "call"
CAUSE_OTHER: Final = "other"
#: Every cause a row may hold.
CAUSES: Final = (CAUSE_REACTION, CAUSE_DUTY, CAUSE_FREE, CAUSE_PRIORITY, CAUSE_CALL, CAUSE_OTHER)

OUTCOME_ANSWERED: Final = "answered"
OUTCOME_NO_RESPONSE: Final = "no_response"
OUTCOME_FAILED: Final = "failed"
OUTCOME_ERROR: Final = "error"
OUTCOME_NONE: Final = "none"

#: Ids, intent names and duty ids are cut to this many characters (ids are 12 to 36; the bound is a guard).
MAX_ID_CHARS: Final = 128


@dataclass(frozen=True)
class CycleCause:
    """Why one cognitive cycle ran: its cause class, a sub-kind, the intent and the ids of what set it off."""

    cause: str
    sub_kind: str = ""
    intent: str = ""
    intent_id: str = ""
    trigger_thread_id: str = ""
    trigger_post_id: str = ""
    trigger_author_id: str = ""
    duty_id: str = ""
    intent_created_at: float = 0.0


def _text(value: object) -> str:
    return value[:MAX_ID_CHARS] if type(value) is str else ""


def classify_cause(intent: object) -> CycleCause:
    """The cause of the cycle ``intent`` starts (the Architect's decision of 2026-11-30 on #1973).

    * ``ward_room_notification``: ``priority``/``captain`` when ``is_captain`` is True, else ``priority``/``mention``
      when ``was_mentioned`` is True, else ``priority``/``crew_dm`` when ``is_dm_channel`` is True, else ``reaction``.
      The thread, the author and ``trigger_post_id`` (AD-1393 S1b sets it) are kept.
    * ``proactive_think``: ``duty`` when ``params["duty"]`` is a non-empty dict (its ``duty_id`` kept), else ``free``.
    * ``move_required``: ``free``/``game``, with the game's thread.
    * ``direct_message``: ``priority``/``dm``.
    * anything else: ``other``; the intent column names it.

    Only exact types count: ``True`` (not a truthy value), a ``dict`` of params, a ``str`` id, a ``datetime`` (not a
    subclass or a mock of one). Raises no ``Exception``. A field that is missing, or whose getter raises
    ``AttributeError``, reads as absent, as ``getattr``'s default makes it (an empty name, so ``other``; empty params;
    an empty id; time 0.0). Any other ``Exception`` while classifying gives ``other`` (logged at DEBUG), and a time
    that does not convert is 0.0. A ``BaseException`` that is not an ``Exception`` goes on.
    """
    try:
        return _classify(intent)
    except Exception:
        logger.debug("AD-1393 S1a: an intent could not be classified; counted as other", exc_info=True)
        return CycleCause(cause=CAUSE_OTHER)


def _epoch(value: object) -> float:
    """``value`` as POSIX time when it is exactly a ``datetime``, else 0.0 with no call. 0.0 also when it does not
    convert: a naive ``datetime.min`` raises OSError on Windows, and a zone's ``utcoffset`` may raise."""
    if type(value) is datetime:
        try:
            return value.timestamp()
        except Exception:
            return 0.0
    return 0.0


def _classify(intent: object) -> CycleCause:
    name = _text(getattr(intent, "intent", None))
    raw = getattr(intent, "params", None)
    params = raw if type(raw) is dict else {}
    created_at = _epoch(getattr(intent, "created_at", None))
    thread = post = author = duty_id = ""
    if name == "ward_room_notification":
        thread = _text(params.get("thread_id"))
        post = _text(params.get("trigger_post_id"))
        author = _text(params.get("author_id"))
        if params.get("is_captain") is True:
            cause, sub_kind = CAUSE_PRIORITY, "captain"
        elif params.get("was_mentioned") is True:
            cause, sub_kind = CAUSE_PRIORITY, "mention"
        elif params.get("is_dm_channel") is True:
            cause, sub_kind = CAUSE_PRIORITY, "crew_dm"
        else:
            cause, sub_kind = CAUSE_REACTION, ""
    elif name == "proactive_think":
        duty = params.get("duty")
        if type(duty) is dict and duty:
            cause, sub_kind, duty_id = CAUSE_DUTY, "", _text(duty.get("duty_id"))
        else:
            cause, sub_kind = CAUSE_FREE, ""
    elif name == "move_required":
        cause, sub_kind, thread = CAUSE_FREE, "game", _text(params.get("thread_id"))
    elif name == "direct_message":
        cause, sub_kind = CAUSE_PRIORITY, "dm"
    else:
        cause, sub_kind = CAUSE_OTHER, ""
    return CycleCause(
        cause=cause,
        sub_kind=sub_kind,
        intent=name,
        intent_id=_text(getattr(intent, "id", None)),
        trigger_thread_id=thread,
        trigger_post_id=post,
        trigger_author_id=author,
        duty_id=duty_id,
        intent_created_at=created_at,
    )


def cycle_outcome(result: object) -> str:
    """``none`` for no result, ``failed`` unless ``success`` is True, ``no_response`` for a bare ``[NO_RESPONSE]``,
    else ``answered`` (whatever else the cycle returned: a reply, a post, an action or a report)."""
    if result is None:
        return OUTCOME_NONE
    if getattr(result, "success", None) is not True:
        return OUTCOME_FAILED
    body = getattr(result, "result", None)
    if type(body) is str and body.strip() == "[NO_RESPONSE]":
        return OUTCOME_NO_RESPONSE
    return OUTCOME_ANSWERED


async def record_cycle_cause(
    journal: object,
    *,
    cycle_id: str,
    agent_id: str,
    agent_type: str,
    cause: CycleCause,
    started_at: float,
    ended_at: float,
    outcome: str,
) -> None:
    """Write the finished cycle's row through ``journal``.

    Passed over, with no call, when ``journal`` is not a real ``CognitiveJournal`` (None, or a test runtime's mock,
    spec'd or not: the type is checked, not ``isinstance``) or ``cycle_id`` is blank. Raises no Exception: a failure is
    logged at DEBUG, as the journal's own rows are, and AD-1393 S2's count of untagged cycles shows it. A cancellation
    goes on.
    """
    if not issubclass(type(journal), CognitiveJournal) or type(cycle_id) is not str or not cycle_id:
        return
    try:
        await cast(CognitiveJournal, journal).record_cycle_cause(
            cycle_id=cycle_id,
            agent_id=agent_id,
            agent_type=agent_type,
            cause=cause,
            started_at=started_at,
            ended_at=ended_at,
            outcome=outcome,
        )
    except Exception:
        logger.debug("AD-1393 S1a: the cause of cycle %s was not recorded", cycle_id, exc_info=True)
```

### Section 2: `src/probos/cognitive/journal.py`

**J1**

SEARCH:
```
CREATE INDEX IF NOT EXISTS idx_optimization_decisions_decided_at
    ON optimization_decisions(decided_at);
"""


class CognitiveJournal:
```
REPLACE:
```
CREATE INDEX IF NOT EXISTS idx_optimization_decisions_decided_at
    ON optimization_decisions(decided_at);
"""

# AD-1393 S1a (#1973): why each cognitive cycle ran (net-new table). Ids, classes, times and an outcome word only; no
# text of a post, a prompt or a reply. Joined to the journal's rows on cycle_id = correlation_id.
_SCHEMA_CYCLE_CAUSES = """
CREATE TABLE IF NOT EXISTS cycle_causes (
    cycle_id           TEXT PRIMARY KEY,
    agent_id           TEXT NOT NULL,
    agent_type         TEXT NOT NULL DEFAULT '',
    cause              TEXT NOT NULL,
    sub_kind           TEXT NOT NULL DEFAULT '',
    intent             TEXT NOT NULL DEFAULT '',
    intent_id          TEXT NOT NULL DEFAULT '',
    trigger_thread_id  TEXT NOT NULL DEFAULT '',
    trigger_post_id    TEXT NOT NULL DEFAULT '',
    trigger_author_id  TEXT NOT NULL DEFAULT '',
    duty_id            TEXT NOT NULL DEFAULT '',
    intent_created_at  REAL NOT NULL DEFAULT 0.0,
    started_at         REAL NOT NULL,
    ended_at           REAL NOT NULL,
    outcome            TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_cycle_causes_started_at ON cycle_causes(started_at);
CREATE INDEX IF NOT EXISTS idx_cycle_causes_agent ON cycle_causes(agent_id);
CREATE INDEX IF NOT EXISTS idx_cycle_causes_trigger_post ON cycle_causes(trigger_post_id);
"""


class CognitiveJournal:
```

**J2**

SEARCH:
```
        # AD-659c: OptimizationCounselor watchdog decisions (idempotent CREATE).
        await self._db.executescript(_SCHEMA_OPTIMIZATION_DECISIONS)
        await self._db.commit()
```
REPLACE:
```
        # AD-659c: OptimizationCounselor watchdog decisions (idempotent CREATE).
        await self._db.executescript(_SCHEMA_OPTIMIZATION_DECISIONS)
        # AD-1393 S1a: the cause of each cognitive cycle (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CYCLE_CAUSES)
        await self._db.commit()
```

**J3**

SEARCH:
```
        if deleted > 0:
            await self._db.commit()
            logger.info("CognitiveJournal pruned: %d entries removed", deleted)
```
REPLACE:
```
        # AD-1393 S1a: the same retention and row cap for cycle_causes, oldest started first
        if retention_days > 0:
            cursor = await self._db.execute(
                "DELETE FROM cycle_causes WHERE started_at < ?", (cutoff,)
            )
            deleted += cursor.rowcount
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM cycle_causes")
            row = await cursor.fetchone()
            total_causes = row[0] if row else 0
            if total_causes > max_rows:
                excess = total_causes - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM cycle_causes WHERE rowid IN "
                    "(SELECT rowid FROM cycle_causes ORDER BY started_at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        if deleted > 0:
            await self._db.commit()
            logger.info("CognitiveJournal pruned: %d entries removed", deleted)
```

**J4**

SEARCH:
```
            await self._db.commit()
        except Exception:
            logger.debug("Chain trace record failed", exc_info=True)
```
REPLACE:
```
            await self._db.commit()
        except Exception:
            logger.debug("Chain trace record failed", exc_info=True)

    async def record_cycle_cause(
        self,
        *,
        cycle_id: str,
        agent_id: str,
        agent_type: str,
        cause: Any,
        started_at: float,
        ended_at: float,
        outcome: str,
    ) -> None:
        """AD-1393 S1a (#1973): the row of one finished cognitive cycle: why it ran, when, and what it returned.

        ``cause`` is a ``cycle_cause.CycleCause`` or any object with its fields (this module imports nothing from
        that one). ``cycle_id`` is the AD-492 id the cycle's journal rows carry as ``correlation_id``, so its token cost
        is a join. A second row for the same cycle is ignored; the first is kept. Raises no Exception (logged at DEBUG).
        A cancellation goes on; one that lands after the INSERT is queued on aiosqlite's thread may still leave the row.
        """
        if not self._db:
            return
        try:
            await self._db.execute(
                """INSERT OR IGNORE INTO cycle_causes
                   (cycle_id, agent_id, agent_type, cause, sub_kind, intent, intent_id,
                    trigger_thread_id, trigger_post_id, trigger_author_id, duty_id,
                    intent_created_at, started_at, ended_at, outcome)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    cycle_id, agent_id, agent_type, cause.cause, cause.sub_kind, cause.intent, cause.intent_id,
                    cause.trigger_thread_id, cause.trigger_post_id, cause.trigger_author_id, cause.duty_id,
                    cause.intent_created_at, started_at, ended_at, outcome,
                ),
            )
            await self._db.commit()
        except Exception:
            logger.debug("AD-1393 S1a: cycle cause record failed", exc_info=True)
```

### Section 3: `src/probos/cognitive/cognitive_agent.py`

**C1**

SEARCH:
```
from probos.cognitive.proposal_block import parse_proposal_block  # BF-934
from probos.cognitive.tiered_knowledge import TieredKnowledgeLoader
```
REPLACE:
```
from probos.cognitive.proposal_block import parse_proposal_block  # BF-934
from probos.cognitive.cycle_cause import OUTCOME_ERROR, classify_cause, cycle_outcome, record_cycle_cause  # AD-1393 S1a
from probos.cognitive.tiered_knowledge import TieredKnowledgeLoader
```

**C2**

SEARCH:
```
        reset gives this one's back. The reset is in the ``finally``, so it runs on return, raise and cancellation.
        """
        cycle_id = self._issue_cycle_id()
        token = bind_cycle(cycle_id)
        try:
            result = await self._run_cognitive_lifecycle(intent, cognitive_skill_instructions, skill_entries)
            _carry_cycle_id(result, cycle_id)
            return result
        finally:
            unbind_cycle(token)
```
REPLACE:
```
        reset gives this one's back. The reset is in the ``finally``, so it runs on return, raise and cancellation.

        AD-1393 S1a (#1973): the cycle's cause (``cycle_cause.classify_cause``, taken before the lifecycle runs) is
        written to the journal's ``cycle_causes`` under the same id when the lifecycle returns (with what it returned)
        or raises an Exception (``error``; the exception goes on). A cycle cancelled while its lifecycle runs writes no
        row, and nothing is awaited after the cancellation. A cancellation that lands while the row is being written
        still goes on and may leave that row, which is true of the cycle (the lifecycle had returned or raised). The
        cause, the journal and the start time are read before the bind, so ``try`` is the statement after
        ``bind_cycle`` and, once it has returned, the ``finally`` resets it. A read before the bind raises only under an
        injected getter or clock; nothing is bound then, no lifecycle runs, and the exception goes on.
        """
        cycle_id = self._issue_cycle_id()
        cause = classify_cause(intent)
        journal = getattr(getattr(self, "_runtime", None), "cognitive_journal", None)
        started_at = time.time()
        token = bind_cycle(cycle_id)
        try:
            try:
                result = await self._run_cognitive_lifecycle(intent, cognitive_skill_instructions, skill_entries)
            except Exception:
                await record_cycle_cause(
                    journal, cycle_id=cycle_id, agent_id=self.id, agent_type=self.agent_type, cause=cause,
                    started_at=started_at, ended_at=time.time(), outcome=OUTCOME_ERROR,
                )
                raise
            _carry_cycle_id(result, cycle_id)
            await record_cycle_cause(
                journal, cycle_id=cycle_id, agent_id=self.id, agent_type=self.agent_type, cause=cause,
                started_at=started_at, ended_at=time.time(), outcome=cycle_outcome(result),
            )
            return result
        finally:
            unbind_cycle(token)
```

### Section 4: new tests

CREATE: `tests/test_ad1393_s1a_cycle_causes.py`
```python
"""AD-1393 S1a (#1973): each cognitive cycle records why it ran, under the id its journal rows carry."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
import threading
import time
from datetime import datetime, timezone, tzinfo
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.cycle_cause import CAUSE_CALL, CAUSES, MAX_ID_CHARS, classify_cause, cycle_outcome, record_cycle_cause
from probos.cognitive.journal import CognitiveJournal
from probos.cycle_trace import CycleIdRegistry, current_cycle_id
from probos.types import IntentMessage, IntentResult
from tests.test_bf239_ward_room_engagement_tracking import _make_agent

_AGENT = "agent-test-1"  # _make_agent's id
_CREATED = datetime(2026, 12, 9, 8, 0, 0, tzinfo=timezone.utc)


def _intent(name: str, **params: Any) -> IntentMessage:
    return IntentMessage(intent=name, params=params, target_agent_id=_AGENT)


def _wr(**params: Any) -> IntentMessage:
    return _intent(
        "ward_room_notification", thread_id="thread-ad1393", author_id="agent-other",
        event_type="ward_room_post_created", **params,
    )


def _rows(path: str) -> list[dict[str, Any]]:
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("SELECT * FROM cycle_causes ORDER BY started_at, cycle_id")]


@pytest.fixture
async def journal(tmp_path: Path) -> Any:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    yield store
    await store.stop()


class _Slots:
    """A concurrency manager that admits every intent: handle_intent's first lifecycle call site."""

    @contextlib.asynccontextmanager
    async def slot(self, intent: str, priority: Any) -> Any:
        yield


def _agent(journal_like: Any, *, slots: bool = False) -> Any:
    agent = _make_agent()
    agent._runtime = SimpleNamespace(cognitive_journal=journal_like, cycle_registry=CycleIdRegistry())
    if slots:
        agent._concurrency_manager = _Slots()
    return agent


# -- U: the classifier and the outcome ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        (_wr(is_captain=True, was_mentioned=False, is_dm_channel=False), ("priority", "captain")),
        (_wr(is_captain=True, was_mentioned=True), ("priority", "captain")),
        (_wr(is_captain=False, was_mentioned=True), ("priority", "mention")),
        (_wr(was_mentioned=True, is_dm_channel=True), ("priority", "mention")),
        (_wr(is_captain=False, was_mentioned=False, is_dm_channel=True), ("priority", "crew_dm")),
        (_wr(is_captain=False, was_mentioned=False, is_dm_channel=False), ("reaction", "")),
        (_intent("proactive_think", duty={"duty_id": "scan-7", "description": "scan"}), ("duty", "")),
        (_intent("proactive_think", duty=None), ("free", "")),
        (_intent("proactive_think", duty={}), ("free", "")),
        (_intent("move_required", game_id="g1", thread_id="thread-game"), ("free", "game")),
        (_intent("direct_message", text="status?"), ("priority", "dm")),
        (_intent("compound_step_replay"), ("other", "")),
    ],
    ids=[
        "captain", "captain-over-mention", "mention", "mention-over-crew-dm", "crew-dm", "reaction",
        "duty", "free", "empty-duty-is-free", "game", "dm", "other",
    ],
)
def test_each_intent_is_classified_by_its_cause(intent: IntentMessage, expected: tuple[str, str]) -> None:
    cause = classify_cause(intent)
    assert (cause.cause, cause.sub_kind) == expected
    assert cause.intent == intent.intent and cause.intent_id == intent.id
    assert cause.cause in CAUSES and cause.cause != CAUSE_CALL  # call is reserved for AD-1390


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        (_wr(is_captain="yes"), ("reaction", "")),
        (_wr(was_mentioned=1), ("reaction", "")),
        (_wr(is_dm_channel=MagicMock()), ("reaction", "")),
        (IntentMessage(intent="ward_room_notification", params=["not", "a", "dict"]), ("reaction", "")),  # type: ignore[arg-type]
        (_intent("proactive_think", duty="scan-7"), ("free", "")),
        (MagicMock(), ("other", "")),
    ],
    ids=["truthy-str", "truthy-int", "mock-flag", "params-not-a-dict", "duty-not-a-dict", "mock-intent"],
)
def test_only_exact_values_make_a_priority_or_a_duty(intent: Any, expected: tuple[str, str]) -> None:
    cause = classify_cause(intent)
    assert (cause.cause, cause.sub_kind) == expected
    assert cause.trigger_post_id == "" and cause.duty_id == ""


def test_the_cause_carries_the_trigger_ids_and_the_intent_time() -> None:
    wr = IntentMessage(
        intent="ward_room_notification",
        params={"thread_id": "thread-ad1393", "author_id": "agent-other", "trigger_post_id": "p" * 300},
        created_at=_CREATED,
    )
    cause = classify_cause(wr)
    assert (cause.trigger_thread_id, cause.trigger_author_id) == ("thread-ad1393", "agent-other")
    assert cause.trigger_post_id == "p" * MAX_ID_CHARS
    assert cause.intent_created_at == _CREATED.timestamp()
    duty = classify_cause(_intent("proactive_think", duty={"duty_id": "scan-7"}))
    assert duty.duty_id == "scan-7" and duty.trigger_thread_id == ""
    assert classify_cause(_intent("move_required", thread_id="thread-game")).trigger_thread_id == "thread-game"
    assert classify_cause(SimpleNamespace(intent="direct_message", params={}, id="x", created_at="2026")).intent_created_at == 0.0


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (None, "none"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=False, result="x"), "failed"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=MagicMock(), result="x"), "failed"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=True, result="[NO_RESPONSE]"), "no_response"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=True, result=" [NO_RESPONSE]\n"), "no_response"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=True, result="The coolant loop is within limits."), "answered"),
    ],
    ids=["none", "failed", "mock-success", "no-response", "no-response-padded", "answered"],
)
def test_the_outcome_names_what_the_cycle_returned(result: Any, expected: str) -> None:
    assert cycle_outcome(result) == expected


class _NoOffset(tzinfo):
    """A zone whose offset cannot be read, so ``timestamp()`` of an exact ``datetime`` in it raises on any host (a naive
    ``datetime.min`` raises OSError on Windows the same way)."""

    def utcoffset(self, dt: datetime | None) -> Any:
        raise ValueError("ad1393: no offset")

    def dst(self, dt: datetime | None) -> Any:
        return None

    def tzname(self, dt: datetime | None) -> Any:
        return None


class _OwnTime(datetime):
    """A ``datetime`` subclass: not counted, so its ``timestamp`` is never read."""

    def timestamp(self) -> float:
        return 1.0


class _Unreadable:
    """An intent whose name's getter raises RuntimeError (not AttributeError): ``classify_cause``'s guard makes it
    ``other``."""

    @property
    def intent(self) -> str:
        raise RuntimeError("ad1393: unreadable")


class _AbsentFields:
    """A Ward Room notice whose params, id and time getters raise AttributeError. They read as absent, as a missing
    field does (``getattr``'s default), so it is a ``reaction`` with time 0.0, not ``other``."""

    intent = "ward_room_notification"

    @property
    def params(self) -> dict[str, Any]:
        raise AttributeError("ad1393: params")

    @property
    def id(self) -> str:
        raise AttributeError("ad1393: id")

    @property
    def created_at(self) -> datetime:
        raise AttributeError("ad1393: created_at")


def _dm_at(created: Any) -> SimpleNamespace:
    return SimpleNamespace(intent="direct_message", params={}, id="x", created_at=created)


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        (_dm_at(datetime(2026, 12, 9, tzinfo=_NoOffset())), ("priority", "dm", 0.0)),
        (_dm_at(_OwnTime(2026, 12, 9, tzinfo=timezone.utc)), ("priority", "dm", 0.0)),
        (_dm_at(MagicMock(spec=datetime)), ("priority", "dm", 0.0)),
        (_Unreadable(), ("other", "", 0.0)),
        (_AbsentFields(), ("reaction", "", 0.0)),
    ],
    ids=["offset-raises", "datetime-subclass", "spec-mock-datetime", "unreadable-intent", "attribute-error-reads-as-absent"],
)
def test_the_classifier_raises_no_exception_and_reads_only_an_exact_datetime(
    intent: Any, expected: tuple[str, str, float],
) -> None:
    cause = classify_cause(intent)
    assert (cause.cause, cause.sub_kind, cause.intent_created_at) == expected


# -- J: the journal table ----------------------------------------------------------------------------------------------


async def test_the_journal_keeps_the_first_row_for_a_cycle(journal: CognitiveJournal) -> None:
    first = classify_cause(IntentMessage(
        intent="ward_room_notification",
        params={"thread_id": "thread-ad1393", "author_id": "agent-other", "is_captain": True, "trigger_post_id": "post-1"},
        created_at=_CREATED,
    ))
    await journal.record_cycle_cause(
        cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="test_agent", cause=first,
        started_at=10.0, ended_at=12.5, outcome="answered",
    )
    await journal.record_cycle_cause(
        cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="test_agent", cause=classify_cause(_intent("direct_message")),
        started_at=20.0, ended_at=21.0, outcome="error",
    )
    assert _rows(journal.db_path) == [{
        "cycle_id": "aaaaaaaaaaaa", "agent_id": _AGENT, "agent_type": "test_agent", "cause": "priority",
        "sub_kind": "captain", "intent": "ward_room_notification", "intent_id": first.intent_id,
        "trigger_thread_id": "thread-ad1393", "trigger_post_id": "post-1", "trigger_author_id": "agent-other",
        "duty_id": "", "intent_created_at": _CREATED.timestamp(), "started_at": 10.0, "ended_at": 12.5,
        "outcome": "answered",
    }]


async def test_a_journal_from_before_this_change_gains_the_table_and_keeps_its_rows(tmp_path: Path) -> None:
    path = str(tmp_path / "cognitive_journal.db")
    first = CognitiveJournal(db_path=path)
    await first.start()
    await first.record(entry_id="row-1", timestamp=100.0, agent_id=_AGENT, total_tokens=321, correlation_id="bbbbbbbbbbbb")
    await first.stop()
    with contextlib.closing(sqlite3.connect(path)) as db:  # the database as the code before AD-1393 left it
        db.execute("DROP TABLE cycle_causes")
        db.commit()
    second = CognitiveJournal(db_path=path)
    await second.start()
    await second.record_cycle_cause(
        cycle_id="bbbbbbbbbbbb", agent_id=_AGENT, agent_type="test_agent",
        cause=classify_cause(_intent("proactive_think", duty=None)), started_at=100.0, ended_at=101.0, outcome="answered",
    )
    await second.stop()
    third = CognitiveJournal(db_path=path)
    await third.start()
    await third.stop()
    with contextlib.closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT id, total_tokens, correlation_id FROM journal").fetchall() == [("row-1", 321, "bbbbbbbbbbbb")]
        assert db.execute("SELECT cycle_id, cause, outcome FROM cycle_causes").fetchall() == [("bbbbbbbbbbbb", "free", "answered")]
        indexes = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'cycle_causes'")}
    assert {"idx_cycle_causes_started_at", "idx_cycle_causes_agent", "idx_cycle_causes_trigger_post"} <= indexes


async def _cause_row(journal: CognitiveJournal, cycle_id: str, started: float) -> None:
    await journal.record_cycle_cause(
        cycle_id=cycle_id, agent_id=_AGENT, agent_type="test_agent",
        cause=classify_cause(_intent("proactive_think", duty=None)), started_at=started, ended_at=started + 1.0,
        outcome="no_response",
    )


async def test_prune_drops_cause_rows_past_the_retention(journal: CognitiveJournal) -> None:
    now = time.time()
    await _cause_row(journal, "cccccccccccc", now - 15 * 86_400)
    await _cause_row(journal, "dddddddddddd", now - 60)
    assert await journal.prune(retention_days=14, max_rows=0) == 1
    assert [row["cycle_id"] for row in _rows(journal.db_path)] == ["dddddddddddd"]


async def test_prune_caps_cause_rows_oldest_first(journal: CognitiveJournal) -> None:
    now = time.time()
    await _cause_row(journal, "eeeeeeeeeeee", now - 60)   # newest, written first
    await _cause_row(journal, "ffffffffffff", now - 600)  # oldest
    await _cause_row(journal, "000000000000", now - 300)
    assert await journal.prune(retention_days=0, max_rows=2) == 1
    assert {row["cycle_id"] for row in _rows(journal.db_path)} == {"eeeeeeeeeeee", "000000000000"}


async def test_a_blank_cycle_id_or_an_unstarted_journal_records_nothing(journal: CognitiveJournal) -> None:
    cause = classify_cause(_intent("direct_message"))
    await record_cycle_cause(
        journal, cycle_id="", agent_id=_AGENT, agent_type="", cause=cause, started_at=1.0, ended_at=2.0, outcome="answered",
    )
    assert _rows(journal.db_path) == []
    await CognitiveJournal(db_path=None).record_cycle_cause(
        cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="", cause=cause, started_at=1.0, ended_at=2.0, outcome="answered",
    )


# -- W: the writer's guard ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "journal_like",
    [None, MagicMock(), MagicMock(spec=CognitiveJournal), AsyncMock(spec=CognitiveJournal)],
    ids=["none", "mock", "spec-mock", "spec-async-mock"],
)
async def test_anything_but_a_real_journal_is_passed_over(journal_like: Any) -> None:
    await record_cycle_cause(
        journal_like, cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="test_agent",
        cause=classify_cause(_intent("direct_message")), started_at=1.0, ended_at=2.0, outcome="answered",
    )
    if journal_like is not None:
        assert journal_like.record_cycle_cause.call_count == 0


class _FailingJournal(CognitiveJournal):
    async def record_cycle_cause(self, **fields: Any) -> None:  # type: ignore[override]
        raise RuntimeError("ad1393: the journal failed")


async def test_a_journal_that_raises_is_logged_and_passed_over(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="probos.cognitive.cycle_cause")
    await record_cycle_cause(
        _FailingJournal(db_path=None), cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="test_agent",
        cause=classify_cause(_intent("direct_message")), started_at=1.0, ended_at=2.0, outcome="answered",
    )
    assert "AD-1393 S1a: the cause of cycle aaaaaaaaaaaa was not recorded" in caplog.text


# -- I: crossing handle_intent, the bound cycle and the journal ------------------------------------------------------------


class _StepClock:
    """``cognitive_agent``'s ``time`` in I1: ``time()`` moves 10 ms at every call; every other name is the real module's.

    The order of a cycle's recorded times is then decided by the order of the calls, never by the host clock's tick
    (about 1 ms on Windows, 15.6 ms nominal) or by the microsecond rounding of ``IntentMessage.created_at``.
    """

    def __init__(self, start: float) -> None:
        self.now = start

    def time(self) -> float:
        self.now += 0.01
        return self.now

    def __getattr__(self, name: str) -> Any:
        return getattr(time, name)


@pytest.mark.parametrize("slots", [False, True], ids=["no-slot", "slot"])
async def test_each_cycle_through_handle_intent_writes_one_row_under_its_own_id(
    journal: CognitiveJournal, slots: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = [
        (_wr(is_captain=True, was_mentioned=False, is_dm_channel=False), ("priority", "captain"), "answered"),
        (_wr(is_captain=False, was_mentioned=False, is_dm_channel=False), ("reaction", ""), "no_response"),
        (_intent("proactive_think", duty=None), ("free", ""), "no_response"),
        (_intent("proactive_think", duty={"duty_id": "scan-7", "description": "scan"}), ("duty", ""), "answered"),
        (_intent("move_required", game_id="g1", thread_id="thread-game"), ("free", "game"), "answered"),
        (_intent("direct_message", text="status?"), ("priority", "dm"), "answered"),
    ]
    bodies = {intent.id: ("[NO_RESPONSE]" if outcome == "no_response" else "Reported.") for intent, _, outcome in run}
    seen: dict[str, tuple[str, float]] = {}
    clock = _StepClock(start=max(intent.created_at.timestamp() for intent, _, _ in run) + 1.0)

    async def _lifecycle(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        seen[intent.id] = (current_cycle_id(), clock.time())
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=bodies[intent.id])

    agent = _agent(journal, slots=slots)
    monkeypatch.setattr("probos.cognitive.cognitive_agent.time", clock)  # after the agent is built: the cycle's reads only
    results: dict[str, Any] = {}
    with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
        for intent, _, _ in run:
            results[intent.id] = await agent.handle_intent(intent)
    rows = {row["intent_id"]: row for row in _rows(journal.db_path)}
    assert len(rows) == len(run)
    for intent, (cause, sub_kind), outcome in run:
        row = rows[intent.id]
        cycle_id, inside = seen[intent.id]
        assert row["cycle_id"] == cycle_id == results[intent.id].metadata["correlation_id"]
        assert (row["cause"], row["sub_kind"], row["outcome"]) == (cause, sub_kind, outcome)
        assert (row["agent_id"], row["agent_type"], row["intent"]) == (_AGENT, "test_agent", intent.intent)
        assert row["intent_created_at"] < row["started_at"] < inside < row["ended_at"]
    assert len({row["cycle_id"] for row in rows.values()}) == len(run)
    assert current_cycle_id() == ""


async def test_a_lifecycle_that_raises_writes_an_error_row_and_raises(journal: CognitiveJournal) -> None:
    async def _raises(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        raise RuntimeError("ad1393: the lifecycle failed")

    agent = _agent(journal)
    intent = _intent("proactive_think", duty=None)
    with patch.object(type(agent), "_run_cognitive_lifecycle", _raises):
        with pytest.raises(RuntimeError, match="ad1393"):
            await agent.handle_intent(intent)
    [row] = _rows(journal.db_path)
    assert (row["intent_id"], row["cause"], row["outcome"]) == (intent.id, "free", "error")
    assert current_cycle_id() == ""


async def test_a_cycle_cancelled_while_its_lifecycle_runs_writes_no_row(journal: CognitiveJournal) -> None:
    entered = asyncio.Event()

    async def _waits(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        entered.set()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    agent = _agent(journal)
    with patch.object(type(agent), "_run_cognitive_lifecycle", _waits):
        task = asyncio.create_task(agent.handle_intent(_intent("direct_message", text="status?")))
        await asyncio.wait_for(entered.wait(), timeout=10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert _rows(journal.db_path) == []


async def test_the_cause_row_joins_its_cycles_journal_rows_by_id(journal: CognitiveJournal) -> None:
    spend = {"ward_room_notification": (1200, 300), "proactive_think": (400,)}

    async def _spends(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        for n, tokens in enumerate(spend[intent.intent]):  # model calls recorded as decide() records them (AD-492 id)
            await journal.record(
                entry_id=f"{intent.id}-{n}", timestamp=time.time(), agent_id=self.id, total_tokens=tokens,
                intent=intent.intent, correlation_id=current_cycle_id(),
            )
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    agent = _agent(journal)
    with patch.object(type(agent), "_run_cognitive_lifecycle", _spends):
        await agent.handle_intent(_wr(is_captain=False, was_mentioned=False, is_dm_channel=False))
        await agent.handle_intent(_intent("proactive_think", duty=None))
    with contextlib.closing(sqlite3.connect(journal.db_path)) as db:
        by_cause = dict(db.execute(
            "SELECT c.cause, SUM(j.total_tokens) FROM cycle_causes c "
            "JOIN journal j ON j.correlation_id = c.cycle_id GROUP BY c.cause"
        ).fetchall())
    assert by_cause == {"reaction": 1500, "free": 400}


@pytest.mark.parametrize("journal_like", [None, MagicMock()], ids=["no-journal", "mock-runtime-journal"])
async def test_without_a_real_journal_the_cycle_returns_its_result_unchanged(journal_like: Any) -> None:
    expected = IntentResult(intent_id="x", agent_id=_AGENT, success=True, result="Reported.")

    async def _lifecycle(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        return expected

    agent = _agent(journal_like)
    with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
        got = await agent.handle_intent(_intent("direct_message", text="status?"))
    assert got is expected and got.result == "Reported."
    if journal_like is not None:
        assert journal_like.record_cycle_cause.call_count == 0


class _HoldsAfterTheWrite(CognitiveJournal):
    """A real journal whose first cause write commits its row and then holds, so the cancellation lands in the cycle's
    await of the write after ``CognitiveJournal.record_cycle_cause`` has returned (I7 lands one inside that method).
    A later write, which only a mutant makes, returns at once, so a write in a cancelled cycle's cleanup cannot hold
    the test."""

    def __init__(self, db_path: str) -> None:
        super().__init__(db_path=db_path)
        self.written = asyncio.Event()

    async def record_cycle_cause(self, **fields: Any) -> None:
        await super().record_cycle_cause(**fields)
        if self.written.is_set():
            return
        self.written.set()
        await asyncio.Event().wait()


async def test_a_cancel_that_lands_in_the_write_goes_on_and_leaves_the_cycles_answered_row(tmp_path: Path) -> None:
    store = _HoldsAfterTheWrite(str(tmp_path / "cognitive_journal.db"))
    await store.start()

    async def _answers(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    agent = _agent(store)
    intent = _intent("direct_message", text="status?")
    try:
        with patch.object(type(agent), "_run_cognitive_lifecycle", _answers):
            task = asyncio.create_task(agent.handle_intent(intent))
            await asyncio.wait_for(store.written.wait(), timeout=10)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
    finally:
        await store.stop()
    [row] = _rows(store.db_path)
    assert (row["intent_id"], row["cause"], row["outcome"]) == (intent.id, "priority", "answered")


class _BlocksInTheInsert(CognitiveJournal):
    """A real journal whose first INSERT into ``table`` stops on aiosqlite's worker thread until ``release`` is set.

    A SQLite trace callback (aiosqlite's public ``set_trace_callback``) runs on that thread as each statement starts.
    On the first INSERT into ``table`` it signals ``inside`` to the loop and waits for ``release``, 10 s at most, so a
    failed test cannot hold the thread. A cancellation then lands while the journal's own ``try`` awaits the INSERT.
    Shared with S1b's L5.
    """

    def __init__(self, db_path: str, table: str) -> None:
        super().__init__(db_path=db_path)
        self.statement = f"INTO {table}"
        self.inside = asyncio.Event()
        self.release = threading.Event()
        self.held = False
        self.loop: asyncio.AbstractEventLoop | None = None

    async def start(self) -> None:
        await super().start()
        self.loop = asyncio.get_running_loop()
        db: Any = self._db
        await db.set_trace_callback(self._trace)

    def _trace(self, statement: str) -> None:  # on aiosqlite's worker thread
        if self.held or self.loop is None or self.statement not in statement:
            return
        self.held = True
        self.loop.call_soon_threadsafe(self.inside.set)
        self.release.wait(timeout=10)


async def test_a_cancel_inside_the_journals_insert_goes_on_through_its_handler(tmp_path: Path) -> None:
    """The cancellation lands while the INSERT runs on aiosqlite's thread, inside ``CognitiveJournal.record_cycle_cause``'s
    own ``try`` (I6's lands after that method returned). It goes on; released, the INSERT finishes, and the next commit
    (another cycle's row) keeps the cancelled cycle's ``answered`` row."""
    store = _BlocksInTheInsert(str(tmp_path / "cognitive_journal.db"), "cycle_causes")
    await store.start()

    async def _answers(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    agent = _agent(store)
    intent = _intent("direct_message", text="status?")
    try:
        with patch.object(type(agent), "_run_cognitive_lifecycle", _answers):
            task = asyncio.create_task(agent.handle_intent(intent))
            await asyncio.wait_for(store.inside.wait(), timeout=10)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        store.release.set()
        await store.record_cycle_cause(
            cycle_id="cccccccccccc", agent_id=_AGENT, agent_type="test_agent",
            cause=classify_cause(_intent("proactive_think", duty=None)), started_at=1.0, ended_at=2.0, outcome="none",
        )
    finally:
        store.release.set()
        await store.stop()
    rows = _rows(store.db_path)
    [cycle] = [row for row in rows if row["intent_id"] == intent.id]
    assert (cycle["cause"], cycle["outcome"]) == ("priority", "answered")
    assert {row["cycle_id"] for row in rows} == {cycle["cycle_id"], "cccccccccccc"}
```

### Section 5: trackers

**P-T1** (`PROGRESS.md`; the new entry goes directly under the title, above any entry the queue items ahead add)

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**AD-1393 S1a (2026-12-09), #1973 -- each cognitive cycle records why it ran (reaction, duty, free, priority, other) under the id its journal rows carry, so the crew attention budget is measured before anything changes.**
- **The change.** New `cognitive/cycle_cause.py`: `classify_cause` (Ward Room notification: priority/captain, priority/mention, priority/crew_dm or reaction; proactive think: duty or free; game move: free/game; direct message: priority/dm; else other; `call` reserved for AD-1390), `cycle_outcome`, and `record_cycle_cause`, which raises no Exception and passes over anything that is not a real journal; `classify_cause` raises no Exception (a missing field, or one whose getter raises AttributeError, reads as absent; any other Exception gives other). `cognitive/journal.py`: table `cycle_causes` (created if missing; ids, classes, times and an outcome word, no text) with the journal's retention and row cap. `cognitive_agent._run_cycle_bound_lifecycle` writes one row per cycle after the lifecycle returns, or an `error` row when it raises; a cycle cancelled while its lifecycle runs writes none (a cancellation that lands in the write itself may leave the row, which is true of the cycle). A cycle's token cost is the join `cycle_causes.cycle_id = journal.correlation_id`. Commits the research report `docs/research/crew-attention-budget-research.md`.
- **Not in this change.** The trigger post id (S1b sets `trigger_post_id`; the column is empty until then), posts per cycle (S1b), metrics and API (S2), the shadow scheduler (S3), the free-time prompt (AD-1394). No setting; nothing the crew sees changes. Guard `tests/test_ad1393_s1a_cycle_causes.py`. Contract `prompts/ad-1393-s1a-cycle-causes.md`.
```

**P-T2** (`DECISIONS.md`; the new entry goes directly under the Era V heading)

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### AD-1393 S1a -- each cognitive cycle records why it ran (2026-12-09, #1973)

- *Scope.* New `src/probos/cognitive/cycle_cause.py`; `cognitive/journal.py` (`_SCHEMA_CYCLE_CAUSES`, `record_cycle_cause`, `prune`); `cognitive_agent.py` (`_run_cycle_bound_lifecycle`); new `tests/test_ad1393_s1a_cycle_causes.py`; the research report committed. Contract `prompts/ad-1393-s1a-cycle-causes.md`.
- *Order.* AD-1393 S1 ships before AD-1394 (reversing the 2026-11-30 queue order, an Architect decision): the baseline week counts from S1's merge, and the Ezri trial needs it. AD-1394's per-type override defaults to `{}`; the Captain turns Ezri on after the baseline week.
- *One call site.* The cause is taken where the cycle id is issued and bound (`_run_cycle_bound_lifecycle`); every other bind uses an id that already exists again. Consultations (AD-594), work-item runs (AD-1347, paused) and a perceive outside a bound cycle write no cause; S2 counts them as untagged.
- *One row, no setting.* One INSERT per cycle after the lifecycle, the same cost class as the journal's per-call rows; no row when the cycle is cancelled during its lifecycle, and a cancellation that lands in the write may leave the row, which is true (shielding and undoing the write were rejected: an unowned task, and awaits while cancelled). No setting: it is measurement, gated by `cognitive_journal.enabled`. Rejected: a cause column per journal row, a buffered writer task, the OpenTelemetry SDK, and a Ward Room schema change.
- *Report errata* (the report is committed unaltered as the Captain's text): line 9's "30 s per-agent cooldown" is the Captain-triggered cooldown, and agent-triggered posts get 45 s (`ward_room_router.py:41`, `:561`). Line 11's "a third of the proactive rate" is 3x the cooldown measured from the last post, not the last cycle (`proactive.py:1371`, `:1642`; #1974).
```

The ledger pair is regenerated afterwards by `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

| # | Mutation | Killed by |
|---|---|---|
| M1 | captain branch removed | U1 captain; I1 |
| M2 | mention checked before captain | U1 captain-over-mention |
| M3 | crew_dm checked before mention | U1 mention-over-crew-dm |
| M4 | `is True` -> truthiness | U2 truthy-str, truthy-int, mock-flag |
| M5 | `type(duty) is dict and duty` -> `duty is not None` | U1 empty-duty-is-free; U2 duty-not-a-dict |
| M6 | `move_required` falls to other | U1 game; I1 |
| M7 | `direct_message` falls to other | U1 dm; I1 |
| M8 | `_text` does not cut | U3 |
| M9 | `intent_created_at` always 0.0 | U3; J1 |
| M10 | `.strip()` removed | U4 no-response-padded |
| M11 | `success is not True` -> `not success` | U4 mock-success |
| M12 | writer type guard removed or `isinstance` | W1 (mock, spec-mock, spec-async-mock) |
| M13 | writer `except` removed | W2 |
| M14 | blank cycle id check removed | J5 |
| M15 | `INSERT OR IGNORE` -> `OR REPLACE` | J1 |
| M16 | table not created in `start` | J1; J2 |
| M17 | an index dropped from the schema | J2 |
| M18 | age prune block removed | J3 |
| M19 | cap block removed, or `DESC` | J4 |
| M20 | success-path record removed | I1; I4 |
| M21 | error-path record removed, or no re-raise | I2 |
| M22 | record moved into `finally` (runs on cancel) | I3 |
| M23 | row id `new_cycle_id()` instead of the bound id | I1; I4 |
| M24 | `started_at` taken after the lifecycle | I1 (`started_at < inside`: under `_StepClock` a reading after the lifecycle is 10 ms or more after `inside`) |
| M25 | `ended_at` reuses `started_at` | I1 (`inside < ended_at`: under `_StepClock` the reused reading is 10 ms before `inside`) |
| M26 | `record_cycle_cause`'s `except Exception` -> `except BaseException` (the cancellation swallowed) | I6 |
| M27 | `_epoch`'s `type(value) is datetime` -> `isinstance(value, datetime)` | U5 datetime-subclass, spec-mock-datetime |
| M28 | `_epoch`'s `try`/`except` removed | U5 offset-raises (the cause falls to `other`) |
| M29 | `classify_cause`'s guard removed (`_classify` called bare) | U5 unreadable-intent |
| M30 | a field read without `getattr`'s default (`intent.params`, `intent.id` or `intent.created_at`) | U5 attribute-error-reads-as-absent |
| M31 | `CognitiveJournal.record_cycle_cause`'s `except Exception` -> `except BaseException` (the cancellation swallowed) | I7 |

U1 to U5, J1 to J5, W1 to W2 and I1 to I7 are the tests in section 5's order.

Not killed, and recorded:
- `getattr(getattr(self, "_runtime", None), ...)` narrowed to `self._runtime.cognitive_journal`. Every agent this file builds sets `_runtime` (`_agent`).
- The cause, journal or `started_at` read moved back between `bind_cycle` and the `try`. With the real runtime and clock none of the three raises (`classify_cause` raises no Exception for a real `IntentMessage`; `cognitive_journal` is a plain attribute, `runtime.py:1197`; `time.time`), and no test in this file gives `handle_intent` a getter or clock that raises, so no test tells the two orders apart; D10 and review hold it.

## 8. Focused command and gate

How the set was built:
- The new file.
- Every test file that constructs `CognitiveJournal` (18).
- Every test file that drives `_run_cycle_bound_lifecycle` or patches `_run_cognitive_lifecycle`, plus the AD-1360 producer guard and the helper module (11).
- The architecture and seam scans (7).

37 files.

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1393_s1a_cycle_causes.py tests/test_cognitive_journal.py tests/test_database_retention.py tests/test_ad492_cognitive_correlation_ids.py tests/test_ad1357_context_manifest.py tests/test_ad572d_i_573e_i_forcing_infra.py tests/test_ad617b_per_agent_token_budget.py tests/test_ad658_chain_harness_metrics.py tests/test_ad658a_chain_trace_token_split.py tests/test_ad659c_optimization_counselor.py tests/test_ad660_causal_reasoning.py tests/test_ad660b_causal_auto_emergence.py tests/test_ad700b_journal_level_tag.py tests/test_bf873_event_log_chain_concurrency.py tests/test_bf901_s2_journal_token_provenance.py tests/test_bf901_s3_token_accounting_view.py tests/test_bf942_eventlog_truncation_anchor.py tests/test_bf980_eventlog_anchor_restart.py tests/test_replay_dispatch.py tests/test_ad1360_s1_cycle_trace.py tests/test_ad1360_s2a_producers.py tests/test_ad1360_s2b_entry_chains.py tests/test_ad1360_s2b_direct_producer_guard.py tests/test_bf239_ward_room_engagement_tracking.py tests/test_ad1034_cognitive_spine.py tests/test_ad1248_slice_a_crossing.py tests/test_ad628i_drill_due_checker.py tests/test_bf1020_s4_notification_replies.py tests/test_bf984_recall_gate_coverage.py tests/test_multi_agent_replay_dispatch.py tests/test_ad1324_srp_layout.py tests/test_layer_boundaries.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_store_writes.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py -q -n 0
```

Then:
1. Regenerate the ledger pair with `scripts/gen_ad_ledger.py`.
2. Once S1a and S1b are each reviewed and committed, run one broad gate for the batch: `scripts/run_test_gate.py --label ad1393-s1 --receipt logs/gates/ad1393-s1.receipt.json`.

## 9. What This Does NOT Change

- Dispatch, admission, cooldowns, the AD-672 queue and its priorities, intent params, prompts, episodes, trust, and every journal reader.
- The Ward Room store and its events (S1b), `wipe()`, the storage declaration, and config. No new setting; `config/system.yaml` is not touched.
- The research report's text.

## 10. Acceptance Criteria

- Every block in section 6 applies, and each SEARCH occurs exactly once on the build base (`4bf3d151`; the oracle also applied them at `5180b85e`).
- The focused command passes. The architecture counts are unchanged except `CognitiveJournal`'s method count, which is not gated (D9).
- Diff Reviewer properties:
  - **P1:** for any lifecycle outcome and any intent whose field getters raise nothing but `Exception`s, with the runtime's `cognitive_journal` and the clock read without a raise (a plain attribute, `runtime.py:1197`, and `time.time`), `handle_intent` returns the same object and raises the same exception as at base, including an intent whose fields raise an `Exception` when read or whose time does not convert. Cancellation still propagates, from the lifecycle and from the write (I3, I6, I7). `try:` is the statement after `bind_cycle` (D10); a statement before the bind raises only under an injected getter or clock, and then nothing is bound.
  - **P2:** at most one `cycle_causes` row per cycle id. None when the cycle is cancelled while its lifecycle runs; a cancellation that lands while the row is written propagates and may leave that one row, with the outcome the lifecycle produced. The row's `cycle_id` equals the id bound during the lifecycle and the `correlation_id` on the result's metadata.
  - **P3:** `record_cycle_cause` makes no call on None or on any mock (spec'd or not). It and `CognitiveJournal.record_cycle_cause` raise no Exception; a cancellation goes on through both (I6, I7). `classify_cause` raises no Exception: a field that is missing, or whose getter raises `AttributeError`, reads as absent; any other `Exception` gives `other`.
  - **P4:** the table holds no free text from a post, a prompt or a reply. `intent` is the intent name; the ids are cut to 128 characters.
  - **P5:** start on a journal from before this change keeps every existing row and adds the table and its three indexes. A second start changes nothing. Prune uses the same `retention_days` and `max_rows` as the journal.
  - **P6:** no existing test file changes. No test calls an LLM, reads live data or sleeps; I7's barrier on aiosqlite's worker thread waits on an event the test sets, bounded at 10 s.
- PR body:

```
AD-1393 S1a (#1973): each cognitive cycle records why it ran

- New cognitive/cycle_cause.py: classify_cause (Ward Room notification -> priority/captain, priority/mention, priority/crew_dm or reaction; proactive think -> duty or free; game move -> free/game; DM -> priority/dm; else other; call reserved; raises no Exception), cycle_outcome, and record_cycle_cause (raises no Exception; passes over a missing or mock journal).
- cognitive/journal.py: table cycle_causes (created if missing; ids, classes, times, an outcome word; no text), pruned with the journal's retention and row cap.
- cognitive_agent._run_cycle_bound_lifecycle writes one row per cycle under the id its journal rows carry; an error row when the lifecycle raises; none when cancelled while the lifecycle runs (a cancellation that lands in the write may leave the row, which is true of the cycle). Token cost per cause is the join cycle_causes.cycle_id = journal.correlation_id.
- Commits docs/research/crew-attention-budget-research.md unaltered (sha256: <recorded by the Builder>).
- No setting and nothing the crew sees changes. S1b (parent post ids, posts per cycle) completes the batch; the baseline week counts from the batch's merge.
- Tests: tests/test_ad1393_s1a_cycle_causes.py (19 functions, 49 cases; real journal on tmp_path, real handle_intent; no LLM).

Refs #1973
```

- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 11. Verified Against Codebase (2026-12-09, `5180b85e`)

```
Read cognitive_agent.py:1-40        imports; :25-27 cycle_trace; :35-36 C1 anchor
Read cognitive_agent.py:344-359     _carry_cycle_id sets metadata["correlation_id"] when absent
Grep cognitive_agent.py:816-830     _classify_concurrency_priority: is_captain/was_mentioned -> 10, is_dm -> 8
Read cognitive_agent.py:1843-1863   _cognitive_journal (runtime.cognitive_journal); _cycle_registry; _issue_cycle_id
Read cognitive_agent.py:4771-4812   journal.record per model call, awaited inline, correlation_id from observation
Read cognitive_agent.py:7708-7728   _run_cycle_bound_lifecycle (C2 anchor :7719-7728)
Read cognitive_agent.py:7748-7755   move_required -> _run_recreation_turn; :8235-8248 calls _run_cognitive_lifecycle inside the bound cycle
Read cognitive_agent.py:8280-8302   handle_intent: getattr runtime for agent_stops/admission_service
Read cognitive_agent.py:8306-8317   is_direct includes proactive_think; move_required is_direct
Read cognitive_agent.py:8419-8450   the two _run_cycle_bound_lifecycle call sites (slot / no slot)
Read cognitive_agent.py:9042-9069   consultation: no cognitive cycle
Read cycle_trace.py:57-134          current_cycle_id, bind/unbind, cycle_scope, entry_scope
Read journal.py:21-58               journal schema, correlation_id, token_source
Read journal.py:160-186             J1 anchor; :197-252 start (J2 anchor :250-252)
Read journal.py:296-373             prune (J3 anchor :369-371); :375-428 record; :430-474 record_chain_trace (J4 anchor :472-474)
Read runtime.py:4219-4229           prune loop: retention_days, max_rows from config.cognitive_journal
Read cognitive/storage_declarations.py:68-91   cognitive.journal, BOUNDED, cognitive_journal.db
Read ward_room_router.py:425-460, :747-760     route_event; intent params is_captain, was_mentioned, is_dm_channel, thread_id, author_id
Read proactive.py:1436-1450         proactive_think params duty dict or None
Read recreation/turns.py:234-256    move_required payload incl thread_id; activation/dispatcher.py:241-248 params = payload
Read drill_due_checker.py:339-352   notice_intent was_mentioned True (-> priority/mention)
Read types.py:58-74, :78-104        IntentMessage id, created_at, target_agent_id; IntentResult.metadata default dict
Read docs/development/architecture-baseline.yaml:578-586   CognitiveJournal srp-size debt (lines, methods)
Read tests/test_bf239_ward_room_engagement_tracking.py:25-67   _make_agent (_runtime None), id agent-test-1, agent_type test_agent
Read tests/test_ad1360_s1_cycle_trace.py:100-105, :500-531      _Slots; patch.object lifecycle pattern; raise propagates
Grep pyproject.toml:181             asyncio_mode = "auto"
Grep PROGRESS.md:1 "# ProbOS Progress" (1 occurrence); DECISIONS.md:11 "Civilization (Phases 31-36)" (1)
Read ward_room/messages.py:279-286  post-created payload carries post_id (S1b)
Read config_models/knowledge.py:191 step-instruction router disabled (ship.md reaches every cycle; Q5)
A3 (2026-12-09, at 840a95f0):
Read types.py:57-67                 IntentMessage intent, params, id, created_at: plain dataclass fields with defaults
Read cycle_trace.py:62-66           bind_cycle raises ValueError before it sets (nothing bound)
Read cognitive_agent.py:1861-1864   _issue_cycle_id: registry.issue or new_cycle_id (before the bind at base too)
Grep runtime.py:1197                self.cognitive_journal: CognitiveJournal | None = None (a plain attribute)
Grep journal.py:189                 cycle_causes.cycle_id TEXT PRIMARY KEY
Read journal.py:309-312             stop: close only (I7 commits through a second write)
Read .venv aiosqlite/core.py:327-328   Connection.set_trace_callback (public; runs on the worker thread)
Read .venv aiosqlite/core.py:32-35, :59-66, :150-160   _execute awaits a plain future; a cancelled future's result is dropped
```

## 12. Absence Verified (2026-12-09)

```
AV1 CLAIM: no new name exists at base
    RUN:   Grep "cycle_cause|CycleCause|classify_cause|cycle_outcome|record_cycle_cause|test_ad1393" src tests scripts config docs
    FOUND: none
    HOLDS: yes
AV2 CLAIM: _run_cycle_bound_lifecycle is the only place a cognitive cycle id is issued and bound
    RUN:   Grep "self\._issue_cycle_id\(\)" cognitive_agent.py -> :3114 (perceive outside a bound cycle), :7721
    RUN:   Grep "bind_cycle\(|cycle_scope\(" src/probos -> cycle_trace.py:133 (entry_scope); cognitive_agent.py:2397 (work item chain, AD-1347), :7722;
           proactive.py:1616, :1677 (a finished cycle's id bound again for its posts); dm/reply_pipeline.py:589 (the same)
    HOLDS: yes; the others are untagged by design (B2)
AV3 CLAIM: no test pins _run_cycle_bound_lifecycle's source
    RUN:   Grep tests "_run_cycle_bound_lifecycle|inspect\.getsource\(.*_run_cycle_bound" -> calls only (test_ad1360_s1:564, test_ad1360_s2a:103, :336)
    HOLDS: yes
AV4 CLAIM: no test counts the journal's tables or schema scripts
    RUN:   Grep tests (journal files) "sqlite_master|executescript|\._db = " -> none; test_cognitive_journal.py:271,:296 count a mock journal's record (skipped by P3)
    RUN:   Grep tests/scripts/src "optimization_decisions.*causal_templates|causal_templates.*chain_traces" -> none
    HOLDS: yes
AV5 CLAIM: the router's notification params are pinned by no test dict
    RUN:   Grep tests '"is_dm_channel": getattr' -> none; Grep tests "params ==" in *ward_room* -> none
    HOLDS: yes (relevant to S1b, recorded here)
```

## 13. Check again at build time (and the live check, the Captain's)

At build time:
- BF-1036 S1 (#2010) and BF-1030 S3b land first. Re-run `git log 5180b85e..HEAD -- src/probos/cognitive/cognitive_agent.py src/probos/cognitive/journal.py PROGRESS.md DECISIONS.md` and re-anchor any block whose lines are listed. P-T1 and P-T2 anchor on lines that those slices' tracker blocks keep.
- Confirm `docs/research/crew-attention-budget-research.md` is still 42,858 bytes before staging. Stage by explicit path; never `git add -A`.

Live check (Captain, after deploy and restart; read-only on `%LOCALAPPDATA%\ProbOS\data\cognitive_journal.db`):
1. `SELECT cause, sub_kind, COUNT(*) FROM cycle_causes WHERE started_at > strftime('%s','now','-1 hour') GROUP BY 1, 2;`
   Expect rows, and `reaction` to lead (88% of model calls on reactions on 2026-11-29).
2. `SELECT COUNT(DISTINCT correlation_id) FROM journal WHERE correlation_id != '' AND timestamp > strftime('%s','now','-1 hour') AND correlation_id NOT IN (SELECT cycle_id FROM cycle_causes);`
   These are untagged cycles: expect only consultations, cancellations and perceive-issued ids (B1, B2).

## 14. Prior Art and Blind Spots

Internal:
- AD-1360 (cycle ids, `cycle_trace`) and AD-492 (`correlation_id`): the join key. Adopted.
- BF-901 `token_source`: cost per cause is measured and estimated apart. Adopted, through S2.
- AD-658 `chain_traces` has `from_captain` and `is_dm`, but per chain step and for chain-path cycles only (the one-shot path writes none). It is not the cause store.
- AD-1346 M3c shadow admission (`proactive.py:1130`, `ward_room_router.py:652`): S3 hosts its policy there (#1973 decision 6), not here.
- `docs/research/crew-attention-budget-research.md` (committed here). The epic's research note of 2026-11-29 asks for a clean baseline and one change at a time.

External:
- OpenTelemetry span links mark a causal relationship that is not parent-child, across traces ([Datadog: span links](https://docs.datadoghq.com/tracing/trace_collection/span_links/), [SigNoz: span links](https://signoz.io/docs/traces-management/guides/span-links/), [OpenTelemetry .NET: links](https://opentelemetry.io/uk/docs/languages/dotnet/traces/links-creation/)). The shape is adopted: the cause row holds attributes, and `trigger_post_id` is a link to the post that set the cycle off (made in another cycle), not a parent. The SDK is rejected: a new dependency and a collector, while the journal is the store. The OpenTelemetry specification's own wording on links was not read; vendor and SDK docs only.
- Reference projects, judged 2026-12-09: none examined. No listed project covers per-cycle cause attribution. AutoGen (2026-11-02) bears on later slices (termination conditions), not this one. No row updates.

Blind spots:
- **B1:** a cycle cancelled during its lifecycle (shutdown, TTL) writes no row and shows as untagged in S2. One cancelled while its row is being written may keep that row (`answered`, `error` and so on), which is true of the cycle.
- **B2:** consultations (AD-594, `:9042`), work-item runs (AD-1347, paused) and a perceive outside a bound cycle (`:3114`) write no cause. S2 reports them by intent.
- **B3:** AD-672 queue-full sheds (`:8427-8440`) and BF-239 skips make no cycle and no row. A dropped reaction is invisible here; S3's shadow log sees cycles that would have run.
- **B4:** `priority/dm` covers Captain HXI DMs and system-sent DMs alike (work-item acknowledgement `:2368`, federation bridge, stand-down, after-action). Splitting it by origin is deferred to S2.
- **B5:** wall-clock times. A clock step can make `ended_at < started_at`, and S2 must tolerate that.
- **B6:** `wipe()` keeps cause rows, as it keeps `chain_traces`. After a reset, S2 windows by time and agent.
