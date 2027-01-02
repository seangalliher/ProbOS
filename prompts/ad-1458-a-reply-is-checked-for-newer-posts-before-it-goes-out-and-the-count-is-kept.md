# AD-1458: a reply is checked for newer posts before it goes out, and the count is kept

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01 (repair round 2)
**What round 2 changed:** F1, the count leaves out both ids of the agent, its slot's and its own (S-1, S-2, S-3, S-7, S-8, T-1, M10, M32 to M34); F2, each text names the two paths that are checked and says that other posts are not (2.3, 2.8, S-10, S-11); F3, the row cap is shared by all rows of the table, and the three routes say so (2.5, S-4.2, S-11.1 to S-11.3); F4, the rows are checked attempts to post, not delivered replies (2.3, 2.8, S-11.1); F5, after a failed write the row is not confirmed, which is not the same as absent (2.7, S-1.9); F6, the limit about a new thread was false and is gone (2.8); F7, the cause of a cycle names the thread of a notice only (2.5); F8, the start asks whether the Ward Room is there, not whether it is open (2.7). Found in the same pass: the notice of a due drill is not made by the router, so its answer is `unknown` (2.7).
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01 (repair round 3)
**What round 3 changed:** F9, the notice case `own-by-the-other-id` asserts that the post under the agent's other id is in the thread before it reads the row (T-1); the same assertion covers the other cases of that test that have a post. Found in the same pass, each a premise that its test set up and did not assert (T-1): the newer post and the outer context's time in `test_a_reply_whose_context_nobody_noted_is_unknown`, the newer post in `test_off_nothing_is_read_noted_or_written`, and the first reading time in `test_the_oldest_reading_time_goes_first`. No count and no Red cell moves.
**Status:** drafted by reading. I ran no test and imported nothing: expected results, line numbers and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2316 (part of the epic #2310). **This change does not end it:** it is the first half of slice A2b (section 2.1).
**Dependencies:** AD-1302 S1, AD-1360, AD-1438, AD-1453 and AD-1454, all in main. It needs nothing of AD-1455, AD-1456 or AD-1457, and it applies on top of any of them. **Read at:** two trees, and each SEARCH text stands once in both: commit `c03d994a98356762b06441008c125ad13f2ea015`, tree `ac37b54555436c2e9354291c7f33fb778da431a5`, in `G:\tmp\bld-ad1456g`; and commit `7338dca054e2e1a6bd81e90f7d95a24afdfafbfb`, tree `cb1c66d1b2c64993ddc7daa7057bc542594da065`, in `G:\tmp\bld-ad1457c`. Round 2 was read in the round-1 candidate (commit `53c7933ed9704575133031c9b1f6862d86a70929`, in `G:\tmp\bld-ad1458a`); the two SEARCH texts that it adds (S-11.2, S-11.3) stand once in its parent `11a6e6ddd0caa5a2651ee5bff3492261e8712a9d` and in the two trees. **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid, a line of the first tree.
**Number:** AD-1458, from `scripts/ad_ceiling.py` (ceiling AD-1457, from commit subjects and the file names in `prompts/`).
**Kind:** one slice. Twelve changed source modules, no new one, two generated documents, one new test file, three changed test files. One new setting, one new route. No new table, no new column. **Size:** 44 edit blocks, 2 tracker blocks, 1 new file (19 test functions, 27 cases).

Design: holds: the call stands where the author is known, so the one SELECT takes both of its ids (S-2.1), and the row cap was shared by the counts and the receipts before this change, so true sentences are enough and no code of retention changes (section 2.5); the two checked paths, the time outside the intent and the shadow stay as they were (section 2.3, section 2.4).

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

A crew member reads a thread, thinks, and posts its answer. The thread can get new posts while it thinks. Nothing asks, before the answer is posted, whether newer posts arrived, and nothing records that they did:

- a notice carries its thread as the router read it (`get_thread` in `route_event`, `src/probos/ward_room_router.py`), and the answer is posted at the end of the agent's cycle (`_self_post_ward_room_response`, then Step 7 of `src/probos/ward_room_pipeline.py`);
- a proactive think reads the Ward Room in `_gather_context`, and its `[REPLY id]` block is posted in `_extract_and_execute_replies` (`src/probos/proactive.py`).

#2316 asks for two things here. Point 5: "One check before replying: has anything newer arrived in this room since the context was gathered?", built on the AD-1302 checker, and no second checker. Point 8: "How long the thinking took", said together with it. Its "Done when" wants the fall measured "before and after". There is no "before" today: the ship does not know how often a reply is late, or by how much.

## 2. Decisions

### 2.1 The slice: count first, tell later

A2b is too big for one contract, and its second half needs a number from its first.

- **This slice (AD-1458):** the check, in shadow. It finds out how many posts of others the thread got since the reply's context was read, and how many seconds that was. It writes one row for each reply that it checks, unless the check or the write fails (2.7). It changes no reply and holds none back.
- **A2c, next:** the words to the agent ("you took 40 seconds, and three posts arrived"). They can only help if the agent may then change its answer, which means a second model call for each late reply, a bound on how often, and care for actions that the first answer has already carried out. Its price is the share of late replies times one think, and this slice reads that share.

The setting grows a word in A2c (2.6). Telling the agent in its next think, without a second call, was considered: the reply is out by then, so nothing of "Done when" can fall.

### 2.2 The same checker, a second kind of claim

AD-1302's `ClaimCurrencyMonitor` in `src/probos/knowledge/claim_currency.py` asks at an effect whether what a context was shown is still current. It knows one kind of claim today, a Ship's Records revision. What a context showed of a thread is a claim of the same form: its identity is the thread, its revision is the time of the read, and the effect is the reply.

So the monitor takes the second kind. It uses its own dispositions (`fresh`, `stale`, `missing`, `unknown`), its tally, its way to contain a failure and its rule for the log (the type of an exception, never a text). What it did not have is a source for threads, a time for the read, and a place to keep the finding; those are the new parts. There is one monitor on the runtime. When both settings are on, the one that was built for the records also checks replies.

The two kinds have a setting each, because they cost different things. A monitor that checks replies alone holds no ledger of records (`claim_ledger_scope` yields None), so turning this on does not turn AD-1302's shadow on.

### 2.3 Where the check sits, and what it does not see

Directly before `create_post`, in two places. These two paths are checked, and no other:

| Path | The read that it is compared with | The check |
|---|---|---|
| The answer to a notice (also in a direct message channel of the Ward Room) | the router's, noted before its `get_thread` | Step 7 of `WardRoomPostPipeline.process_and_post` |
| A `[REPLY id]` block, of a proactive think or inside the answer to a notice | the gather of the think, noted before it starts; or the router's, of the notice's own thread, also when the block names another | `_extract_and_execute_replies` |

It comes after the gates of the pipeline and of the loop, so a reply that they drop is not counted. Behind it `create_post` has gates of its own (a locked or removed thread, an author who may not post). So a row says that a reply was checked and was about to be posted, and not that it was posted. The check is before the post and not after it, because A2c has to act there.

**Not checked, and why.** Every other call of `create_post` (section 14 lists them). Three of them put a crew member's words into a thread that is there already:

- **An answer on the Captain's direct message page of the Ward Room.** The page asks `/api/agent/<id>/chat` and then posts the answer itself (`WardRoomThreadDetail.tsx`, `POST /api/wardroom/threads/<id>/posts`). The think and the post are two requests of a browser. The second names no cycle and no time of a read, and A2c could not act there, because the think is over. A check of it is another mechanism, with a time that the page would have to send.
- **The answer to a memory query** (`cognitive/social_memory.py`). It is a recalled episode, posted inside the gather, with no model call between its read and its post.
- **An argument in a deliberation** (`cognitive/deliberation/protocol.py`). It states a position (for, against or neutral) in a session of its own, and not an answer to the last post.

New threads, `[DM]` sends (each opens a thread) and the board after a game's move answer no thread. The Captain's chat on an agent's page and the group chat are in another store and are answered in turn, one request at a time; a check there needs its own source of messages. All of this is considered and deferred: the issue's examples are posts in the Ward Room that follow a think.

### 2.4 What "newer" is compared with

The time of the read has to go from the router to the end of the agent's cycle. It does not go in the intent: `intent.params` reach what `perceive` returns, and with it the prompt and the key of a kept decision, which a fresh time would defeat. The intent's own `created_at` is too late: it is set after the thread was read, and after a wait of up to 120 s behind the Captain's delivery (BF-188).

So the monitor remembers it beside the intent, by the intent's id, for the last 1,024 notices (`MAX_CONTEXT_READS`). The router and the agent are in one process, and the id survives the queue (`src/probos/mesh/intent.py`, search `id=data.get("id", "")`). When the reply is posted, the time stands in a context variable, `CURRENT_CONTEXT_READ`, next to the one that AD-1302 uses. Both checked paths set it, also to None, so a time that an outer context left behind is not taken.

**Newer** is a post in the same thread with a later `created_at`, by somebody else, that is not deleted. One SELECT counts them; it reads no text.

**Somebody else** is an author that is neither of the agent's two ids nor `system`. An onboarded agent has two: its slot's (`agent.id`), under which both checked paths post, and its own (`agent.sovereign_id`, another value, set by `agent_onboarding.py`), under which the gather of the same think answers a memory query. The callers pass both, with the expression that the gather uses (`sovereign_id`, or the slot's id when there is none). Both are required arguments, so a later caller cannot leave one out without an error. The author `system` covers system notices and the Ship's Computer (`SHIP_COMPUTER_ID`); BF-1048 leaves it out in the same way.

**The seconds** run from before the read to the check. They hold the wait in the queue, the model and the steps after it. That is what the world saw.

### 2.5 What is kept, and where it is read

One row a check in the journal's `ward_room_reads`, with the source `reply`: the time, the agent, the cycle, the disposition, the number of newer posts and the time of the read. No text and no id of a thread. What the other tables of the journal say about the thread has a limit: the cycle's cause (`cycle_causes`, AD-1393) names the thread of a notice, and leaves it empty for a proactive think; `cycle_posts` has the thread of a reply that was posted, under the same cycle id. So an attempt of a proactive think that was then refused cannot be traced to its thread, and a `[REPLY id]` inside the answer to a notice has the notice's thread in its cause, which can be another one. The numbers need no thread, so the row gets none.

**Who reads the table.** The two reports that were there select no reply row: the counter of #2311 takes rows with a channel, and the list of receipts now says `source != 'reply'`.

**Retention and the row cap are the table's, and all its rows share them.** The pass deletes the rows that are older than the journal's retention (by default 14 days that the ship ran). When more than `max_rows` are left (by default 500,000), it then deletes the oldest, whatever their source (`CognitiveJournal.prune`). So at the cap a reply row can push out an older receipt or count, and the other way round: what the two other reports select is the same, but at the cap they can reach less far back. Receipts and counts shared the cap in this way before. The cap is not split by source: the table would need about 35,000 rows a day to reach it in 14 days, a split would change the retention of two other features, and a true sentence is enough. No rate was measured. The three routes say it where the numbers are read (S-11).

The route `GET /api/journal/reply-checks?hours=` sums the reply rows: how many, how many were late, the share of late ones, and for each disposition the newer posts, the mean seconds and the longest. This is where the two counts of "Done when" are read.

An event in the ship's log was rejected: the proactive gather reads the newest events into its prompt, so each row would change prompts. A new table was rejected: it would be a fourth table with the same columns and the same retention.

### 2.6 The setting

One setting, `ward_room.reply_check`: `off` (the default) or `count`. It has the form of `proactive_cognitive.ward_room_read_positions`, which went from `count` to `saved` in the same way. It is read when the ship starts. The profiles manifest lists booleans, and has no row for that one either, so none is added here.

### 2.7 Lifecycle

| Moment | What happens |
|---|---|
| Start | `finalize_startup` wires the monitor before the proactive loop starts and before the router is built. The pipeline of the notices is built after it. So no reply of section 2.3 can come before the check |
| The step finds no Ward Room on the runtime, or no real journal | a warning, and no check. It asks whether the Ward Room is there, not whether it is open. In today's order of the start it is open: the communication phase opens it before it hands it over |
| A think that began before the check existed | there is none in the same run, as said above. A notice that was queued before a restart has no time in the new process: `unknown` |
| A notice that the router did not make (that of a due drill, `cognitive/drill_due_checker.py`), or one that 1,024 later ones pushed out | nobody noted a time: `unknown` |
| A reply while it runs | at most one SELECT (none for `unknown`), then one INSERT and its COMMIT, each awaited, then the attempt to post |
| The check raises an Exception | contained, logged by its type: at WARNING the first time, at DEBUG after. The check does not hold the reply back. When the read raised, no row was written. When the write raised, the row is not confirmed: the journal does INSERT and then COMMIT and has no ROLLBACK, so a row whose COMMIT failed can be kept by the journal's next write |
| The Ward Room refuses the reply after the check | the row is there, and no post |
| The think is cancelled | the cancellation goes on through the check, and the reply is not posted, as with a cancellation inside `create_post` today. If it comes during the write, the row can be there without a reply |
| The think raises, or answers nothing | no reply, so no check |
| Stop | nothing to stop: no task, no timer, no open file. A reply that still comes after the Ward Room stopped cannot be posted; its check says `missing`, or fails and is logged |
| `off` | no monitor is built for replies, `time.time()` is not called, nothing is noted, read or written. What stays is a context variable that is set to None and put back |

### 2.8 Limits, to be said where the numbers are read

- A row is a checked attempt to post. An attempt that is then refused or cancelled is counted, and one whose check or write failed may be missing.
- Only the two paths of section 2.3 are checked. An answer on the Captain's direct message page, the answer to a memory query and an argument in a deliberation are not.
- The unit is the thread, not the whole channel.
- A post that lands while the context is being read counts as newer, although the read may have caught it. What the agent looked up by a tool while it thought is not known. Both make the count too high, not too low.
- A post from before the read that the context did not show is not newer, so it is not counted: a notice shows the last replies, and the gather has limits of its own.
- A `[REPLY id]` inside the answer to a notice is compared with the time at which the notice's thread was read, also when it names another thread.
- "Late" does not mean wrong. Two crew members who answer the same post of the Captain are late for each other.
- It counts replies that missed a newer post. It does not count replies that repeat one.
- At the journal's row cap the oldest rows of any source go first, so an old window can hold fewer rows than were written.

## 3. Implementation

In the commands, `PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-12, T-1 to T-4 and the two generated documents, subject `AD-1458: a reply is checked for newer posts before it goes out, and the count is kept (#2316)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2316.`

**Generated documents of C1, each once, in this order, after the blocks are applied and the new files are staged; then stage both:**

1. `PY scripts/gen_config_reference.py`. Expected: one new row, `ward_room.reply_check`, and the counts that follow from it.
2. `PY scripts/check_config_facade.py --update-baseline`. Expected: one more field (1950 to 1951) and the digests that follow.

The manifest `docs/development/config-profiles.yaml` does not change (2.6). `PY scripts/check_config_profiles.py --check` must pass. **No store document changes:** the new SQL is two SELECT statements, and the INSERT is the one that AD-1454 uses. `PY scripts/check_store_traces.py --check` must pass without a new report. Anything else in one of the two diffs is a stop.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test outside T-2 to T-4 that needs a change to pass; an import cycle; a change in a generated document that this section does not name.

### S-1: `src/probos/knowledge/claim_currency.py` (11 blocks)

S-1.1, the module's words (base `:17-19`).

SEARCH:
```python
A path holds words its author chose, and an exception's text can hold a record's content, so no log line carries either:
a record is named by a digest of its path, an exception by its type.
"""
```
REPLACE:
```python
A path holds words its author chose, and an exception's text can hold a record's content, so no log line carries either:
a record is named by a digest of its path, an exception by its type.

AD-1458 (#2316): the same monitor checks a second kind of claim: what a context showed of a Ward Room thread, held as the
time at which it was read. Two kinds of reply are checked, directly before the attempt to post them: the answer to a
notice, and a reply block. The check asks the Ward Room how many newer posts of others the thread has, and writes a row to
the cognitive journal. It changes no reply and holds none back. ``ward_room.reply_check`` decides it, apart from the
setting above; with both off there is no monitor.
"""
```

S-1.2, imports (base `:23-26`).

SEARCH:
```python
import hashlib
import logging
import threading
from collections.abc import Iterable, Iterator, Mapping, Sequence
```
REPLACE:
```python
import hashlib
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Iterable, Iterator, Mapping, Sequence
```

S-1.3, imports (base `:30-32`).

SEARCH:
```python
from typing import Any, Final

from probos.knowledge.records_store import (
```
REPLACE:
```python
from typing import Any, Final, Protocol

from probos.cycle_trace import current_cycle_id
from probos.knowledge.records_store import (
```

S-1.4, two constants (base `:51`).

SEARCH:
```python
VIA_ORACLE_QUERY_TOOL: Final = "oracle_query_tool"
```
REPLACE:
```python
VIA_ORACLE_QUERY_TOOL: Final = "oracle_query_tool"

#: AD-1458 (#2316): the effect under which a reply in the Ward Room is counted.
EFFECT_REPLY: Final = "ward_room_reply"
#: For how many notices the monitor remembers when their thread was read; the oldest goes first.
MAX_CONTEXT_READS: Final = 1024
```

S-1.5, the context variable and what the check needs of others (base `:159`).

SEARCH:
```python
CURRENT_CLAIM_LEDGER: Final[ContextVar[ContextClaimLedger | None]] = ContextVar("probos_claim_ledger", default=None)
```
REPLACE:
```python
CURRENT_CLAIM_LEDGER: Final[ContextVar[ContextClaimLedger | None]] = ContextVar("probos_claim_ledger", default=None)
#: AD-1458 (#2316): when the context of the reply under way was read; None outside a reply and where nobody noted it.
CURRENT_CONTEXT_READ: Final[ContextVar[float | None]] = ContextVar("probos_context_read", default=None)


class ReplyThreads(Protocol):
    """What the reply check asks of the Ward Room."""

    async def count_newer_posts(self, thread_id: str, after: float, *, not_by: tuple[str, str]) -> int | None: ...


class ReplyCheckLog(Protocol):
    """Where the reply check keeps what it found."""

    async def record_reply_check(
        self, *, at: float, agent_id: str, cycle_id: str, outcome: str, newer: int, read_at: float | None,
    ) -> bool: ...
```

S-1.6, the constructor (base `:249-255`).

SEARCH:
```python
    """Ship's Computer observer: at an effect point, the currency of the claims the caller's context holds."""

    def __init__(self, records: RecordsStore) -> None:
        self._records = records
```
REPLACE:
```python
    """Ship's Computer observer: at an effect point, the currency of the claims the caller's context holds.

    With ``records`` it checks Ship's Records claims (AD-1302); after ``watch_replies`` it checks replies (AD-1458).
    """

    def __init__(self, records: RecordsStore | None = None) -> None:
        self._records = records
        self._replies: tuple[ReplyThreads, ReplyCheckLog] | None = None
        self._context_reads: OrderedDict[str, float] = OrderedDict()
        self._warned: set[str] = set()
```

S-1.7, no check of records without their store (base `:266-268`).

SEARCH:
```python
            if ledger is None:
                self._count(effect, NO_LEDGER)
```
REPLACE:
```python
            if ledger is None or self._records is None:
                self._count(effect, NO_LEDGER)
```

S-1.8, one way to contain a failure (base `:292-300`). The message and the levels of AD-1302 stay as they are; each message has its first WARNING.

SEARCH:
```python
        except Exception as exc:  # the tool call goes on
            with self._lock:
                self._failures += 1
                first = self._failures == 1
            logger.log(
                logging.WARNING if first else logging.DEBUG,
                "AD-1302 S1: a claim currency check raised %s; the tool call goes on and this check is not counted",
                _error_name(exc),
            )
```
REPLACE:
```python
        except Exception as exc:  # the tool call goes on
            self._contain(
                exc, "AD-1302 S1: a claim currency check raised %s; the tool call goes on and this check is not counted",
            )

    def _contain(self, exc: Exception, message: str) -> None:
        """Count a failed check and log it by type: each ``message`` at WARNING the first time and at DEBUG after."""
        with self._lock:
            self._failures += 1
            first = message not in self._warned
            self._warned.add(message)
        logger.log(logging.WARNING if first else logging.DEBUG, message, _error_name(exc))
```

S-1.9, the check of a reply (base `:312-315`).

SEARCH:
```python
    @property
    def failures(self) -> int:
        """How many checks raised."""
        return self._failures
```
REPLACE:
```python
    @property
    def failures(self) -> int:
        """How many checks raised."""
        return self._failures

    @property
    def watches_records(self) -> bool:
        """True when it was built with the records store; only then is a claim ledger held."""
        return self._records is not None

    @property
    def watches_replies(self) -> bool:
        """AD-1458: True after ``watch_replies``."""
        return self._replies is not None

    def watch_replies(self, *, ward_room: ReplyThreads, journal: ReplyCheckLog) -> None:
        """AD-1458 (#2316): from now on ``check_reply`` asks ``ward_room`` and writes what it found to ``journal``."""
        self._replies = (ward_room, journal)

    def note_context_read(self, intent_id: str, at: float) -> None:
        """AD-1458: the thread of the notice ``intent_id`` was read at ``at``. The last ``MAX_CONTEXT_READS`` are kept."""
        with self._lock:
            self._context_reads[intent_id] = at
            while len(self._context_reads) > MAX_CONTEXT_READS:
                self._context_reads.popitem(last=False)

    def context_read_at(self, intent_id: str) -> float | None:
        """AD-1458: the time noted for ``intent_id``, or None."""
        with self._lock:
            return self._context_reads.get(intent_id)

    async def check_reply(self, *, thread_id: str, agent_id: str, sovereign_id: str) -> None:
        """AD-1458 (#2316): did the thread get newer posts of others since this reply's context was read?

        ``agent_id`` (the slot's) and ``sovereign_id`` are one agent: a post under either is its own. It reads
        ``CURRENT_CONTEXT_READ`` in the caller's context. ``fresh`` is none and ``stale`` one or more; ``missing`` is a
        thread that is not there, or a Ward Room that is not open; ``unknown`` a reply for whose context nobody noted a
        time. One row goes to the journal, and a stale reply logs one line. That is before the attempt to post, so a row
        does not say that the reply was posted. No ``Exception`` leaves this method, so the check holds no reply back. A
        cancellation does leave it.
        """
        if self._replies is None:
            return
        ward_room, journal = self._replies
        try:
            read_at = CURRENT_CONTEXT_READ.get()
            newer: int | None = 0
            disposition = UNKNOWN
            if read_at is not None:
                newer = await ward_room.count_newer_posts(thread_id, read_at, not_by=(agent_id, sovereign_id))
                disposition = MISSING if newer is None else STALE if newer else FRESH
            now = time.time()
            self._count(EFFECT_REPLY, disposition)
            if newer and read_at is not None:
                logger.info(
                    "AD-1458 reply currency (shadow; the reply is as it was): agent=%s thread=%s took=%.1fs newer_posts=%d",
                    agent_id, thread_id[:8], now - read_at, newer,
                )
            kept = await journal.record_reply_check(
                at=now, agent_id=agent_id, cycle_id=current_cycle_id(), outcome=disposition,
                newer=newer or 0, read_at=read_at,
            )
            if not kept:
                raise RuntimeError("the journal did not confirm the row")
        except Exception as exc:  # the check holds no reply back
            self._contain(
                exc, "AD-1458: a reply check raised %s; the reply is not held back, and no row of this check is confirmed",
            )
```

S-1.10, no ledger for a monitor of replies alone (base `:325-326`).

SEARCH:
```python
    if type(monitor) is not ClaimCurrencyMonitor:
        yield None
```
REPLACE:
```python
    if type(monitor) is not ClaimCurrencyMonitor or not monitor.watches_records:
        yield None
```

S-1.11, what the router, the agent, the pipeline and the loop call (base `:343-344`, the end of the file).

SEARCH:
```python
    if type(monitor) is ClaimCurrencyMonitor:
        monitor.check(effect=effect, tool_id=tool_id, agent_id=agent_id if type(agent_id) is str else "")
```
REPLACE:
```python
    if type(monitor) is ClaimCurrencyMonitor:
        monitor.check(effect=effect, tool_id=tool_id, agent_id=agent_id if type(agent_id) is str else "")


def _reply_monitor(monitor: object) -> ClaimCurrencyMonitor | None:
    """AD-1458 (#2316): the runtime's monitor while it checks replies, else None; a stand-in for it is not one."""
    return monitor if type(monitor) is ClaimCurrencyMonitor and monitor.watches_replies else None


def context_read_now(monitor: object) -> float | None:
    """AD-1458: the time, to be taken before a context is read; None while replies are not checked."""
    return None if _reply_monitor(monitor) is None else time.time()


def note_context_read(monitor: object, intent_id: str, at: float | None) -> None:
    """AD-1458: keep ``at`` for the notice ``intent_id`` while replies are checked. The intent itself is not touched."""
    watching = _reply_monitor(monitor)
    if watching is not None and at is not None:
        watching.note_context_read(intent_id, at)


def context_read_of(monitor: object, intent_id: str) -> float | None:
    """AD-1458: when the thread of the notice ``intent_id`` was read; None when that is not known."""
    watching = _reply_monitor(monitor)
    return None if watching is None else watching.context_read_at(intent_id)


@contextmanager
def context_read_scope(read_at: float | None) -> Iterator[None]:
    """AD-1458: the replies in this block answer a context that was read at ``read_at``; None says that it is not known,
    and hides what an outer context holds. On every exit the value before it is put back."""
    token = CURRENT_CONTEXT_READ.set(read_at)
    try:
        yield
    finally:
        CURRENT_CONTEXT_READ.reset(token)


async def reply_currency_at(monitor: object, *, thread_id: str, agent_id: str, sovereign_id: str) -> None:
    """AD-1458: the check directly before the attempt to post a reply, in shadow; nothing while replies are not checked.

    ``sovereign_id`` is the agent's other id, or its slot's again when it has none."""
    watching = _reply_monitor(monitor)
    if watching is not None:
        await watching.check_reply(thread_id=thread_id, agent_id=agent_id, sovereign_id=sovereign_id)
```

### S-2: `src/probos/ward_room/threads.py` (1 block)

S-2.1, the count (base `:373`).

SEARCH:
```python
    async def count_all_posts_by_author(
```
REPLACE:
```python
    async def count_newer_posts(self, thread_id: str, after: float, *, not_by: tuple[str, str]) -> int | None:
        """AD-1458 (#2316): how many posts of others the thread got later than ``after``. No text is read.

        ``not_by`` is the two ids of one agent: its slot's and its ``sovereign_id``, or the first twice. Posts under either,
        posts by ``system`` (notices, the Ship's Computer) and deleted posts do not count. None when there is no such
        thread, or when the Ward Room is not open.
        """
        if not self._db:
            return None
        async with self._db.execute(
            """SELECT (SELECT COUNT(*) FROM posts p
                       WHERE p.thread_id = t.id AND p.created_at > ?
                         AND p.author_id NOT IN (?, ?)
                         AND p.author_id != 'system'
                         AND p.deleted = 0)
               FROM threads t WHERE t.id = ?""",
            (after, *not_by, thread_id),
        ) as cursor:
            row = await cursor.fetchone()
        return int(row[0]) if row else None

    async def count_all_posts_by_author(
```

### S-3: `src/probos/ward_room/service.py` (1 block)

S-3.1, the service's own method (base `:396`).

SEARCH:
```python
        return await self._threads.count_posts_by_author(thread_id, author_id)
```
REPLACE:
```python
        return await self._threads.count_posts_by_author(thread_id, author_id)

    async def count_newer_posts(self, thread_id: str, after: float, *, not_by: tuple[str, str]) -> int | None:
        """AD-1458 (#2316): ``ThreadManager.count_newer_posts``: the posts later than ``after`` by others than ``not_by``,
        the two ids of one agent."""
        return await self._threads.count_newer_posts(thread_id, after, not_by=not_by)
```

### S-4: `src/probos/cognitive/journal.py` (4 blocks)

S-4.1, the source of these rows (base `:304`).

SEARCH:
```python
_RECEIPT_DEFAULTS: dict[str, Any] = {name: default for name, _statement, default in _RECEIPT_COLUMNS}
```
REPLACE:
```python
_RECEIPT_DEFAULTS: dict[str, Any] = {name: default for name, _statement, default in _RECEIPT_COLUMNS}
#: AD-1458 (#2316): the ``source`` of a row that is a reply check, and no receipt.
_REPLY_CHECK = "reply"
```

S-4.2, the list of receipts says what it leaves out (base `:843`).

SEARCH:
```python
        """AD-1454 (#2325): the rows of ward_room_reads of ``since`` to ``until``, the newest first.
```
REPLACE:
```python
        """AD-1454 (#2325): the rows of ward_room_reads of ``since`` to ``until``, the newest first.

        A reply check (AD-1458) is no receipt and is left out here; it shares the table's retention and row cap.
```

S-4.3, and leaves it out (base `:858`).

SEARCH:
```python
                   WHERE at >= ? AND at < ? AND (? = '' OR agent_id = ?)
```
REPLACE:
```python
                   WHERE at >= ? AND at < ? AND (? = '' OR agent_id = ?) AND source != 'reply'
```

S-4.4, write and read the checks (base `:892`).

SEARCH:
```python
    async def get_recent_chain_traces(
```
REPLACE:
```python
    async def record_reply_check(
        self, *, at: float, agent_id: str, cycle_id: str, outcome: str, newer: int, read_at: float | None,
    ) -> bool:
        """AD-1458 (#2316): keep one reply check as a row of ward_room_reads; True when its commit returned.

        False says that the row is not confirmed: after a failed commit a later write can still keep it. ``items`` is the
        number of newer posts and ``read_at`` when the reply's context was read. The row holds no text and no id of a
        thread. It shares the table's retention and row cap with the other rows, the oldest first (AD-1438).
        """
        return await self.record_perception_receipts([{
            "at": at, "agent_id": agent_id, "channel_id": "", "outcome": outcome, "items": newer, "shown": 0,
            "left_out": 0, "pushed": 0, "missed": 0, "recovered": 0,
            "source": _REPLY_CHECK, "cycle_id": cycle_id, "read_at": read_at,
        }]) == 1

    async def get_reply_check_totals(self, since: float, until: float) -> list[dict[str, Any]] | None:
        """AD-1458 (#2316): the reply checks of ``since`` to ``until`` that are still held, a row for each outcome.

        ``replies`` (checked before the attempt to post, so a refused one is in it), ``newer_posts``, and the mean and the
        longest time from the read of the context to the check, in seconds (None where no time was noted). None without a
        started journal, without the columns of a receipt, or when the SELECT raises (logged at DEBUG).
        """
        if not self._db or not self._has_receipt_columns:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT outcome, COUNT(*) AS replies, SUM(items) AS newer_posts,
                          AVG(at - read_at) AS mean_seconds, MAX(at - read_at) AS longest_seconds
                   FROM ward_room_reads
                   WHERE at >= ? AND at < ? AND source = 'reply'
                   GROUP BY outcome
                   ORDER BY outcome""",
                (since, until),
            )
            return [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1458: the reply checks query failed; they are given as unavailable", exc_info=True)
            return None

    async def get_recent_chain_traces(
```

### S-5: `src/probos/ward_room_router.py` (8 blocks)

S-5.1, an import (base `:19-20`).

SEARCH:
```python
from probos.crew_utils import is_crew_agent
from probos.mesh.intent import IntentAuthorizationDenied
```
REPLACE:
```python
from probos.crew_utils import is_crew_agent
from probos.knowledge.claim_currency import ClaimCurrencyMonitor, context_read_now, note_context_read  # AD-1458
from probos.mesh.intent import IntentAuthorizationDenied
```

S-5.2, the class default, for a router that a test makes without its constructor (base `:94`).

SEARCH:
```python
    _attention_shadow: "CrewAttentionShadow | None" = None
```
REPLACE:
```python
    _attention_shadow: "CrewAttentionShadow | None" = None
    # AD-1458 (#2316): None, the default setting, notes nothing.
    _claim_currency: ClaimCurrencyMonitor | None = None
```

S-5.3, the constructor's parameter (base `:115`).

SEARCH:
```python
        attention_shadow: "CrewAttentionShadow | None" = None,
```
REPLACE:
```python
        attention_shadow: "CrewAttentionShadow | None" = None,
        claim_currency: ClaimCurrencyMonitor | None = None,
```

S-5.4, its field (base `:132`).

SEARCH:
```python
        self._attention_shadow = attention_shadow
```
REPLACE:
```python
        self._attention_shadow = attention_shadow
        self._claim_currency = claim_currency
```

S-5.5, the time, before the thread is read (base `:524`).

SEARCH:
```python
        # --- Get channel info ---
```
REPLACE:
```python
        # AD-1458 (#2316): before the thread is read, so that a post which lands meanwhile counts as newer.
        context_read_at = context_read_now(self._claim_currency)

        # --- Get channel info ---
```

S-5.6, handed on (base `:699`).

SEARCH:
```python
                cooldown, current_round, round_participants, thread_detail,
```
REPLACE:
```python
                cooldown, current_round, round_participants, thread_detail,
                context_read_at=context_read_at,
```

S-5.7, taken (base `:712`).

SEARCH:
```python
        cooldown, current_round, round_participants, thread_detail=None,
```
REPLACE:
```python
        cooldown, current_round, round_participants, thread_detail=None,
        context_read_at: float | None = None,
```

S-5.8, kept beside the notice (base `:830`).

SEARCH:
```python
            eligible.append((agent_id, intent))
```
REPLACE:
```python
            # AD-1458 (#2316): kept beside the notice and not in it, so no prompt and no kept decision can see it.
            note_context_read(self._claim_currency, intent.id, context_read_at)
            eligible.append((agent_id, intent))
```

### S-6: `src/probos/cognitive/cognitive_agent.py` (2 blocks)

S-6.1, the import (base `:25`).

SEARCH:
```python
from probos.knowledge.claim_currency import claim_ledger_scope  # AD-1302 S1
```
REPLACE:
```python
from probos.knowledge.claim_currency import claim_ledger_scope, context_read_of, context_read_scope  # AD-1302 S1, AD-1458
```

S-6.2, the answer to a notice (base `:8001-8012`).

SEARCH:
```python
        try:
            await pipeline.process_and_post(
                agent=self,
                response_text=response_text,
                thread_id=thread_id,
                event_type=intent.params.get("event_type", ""),
                post_id=intent.params.get("post_id"),
            )
        except Exception:
            logger.warning(
                "AD-654a: Self-post failed for %s in thread %s",
```
REPLACE:
```python
        # AD-1458 (#2316): when the router read the thread of this notice; None while replies are not checked, or not known.
        _read_at = context_read_of(getattr(_rt, "claim_currency", None), intent.id)
        try:
            with context_read_scope(_read_at):
                await pipeline.process_and_post(
                    agent=self,
                    response_text=response_text,
                    thread_id=thread_id,
                    event_type=intent.params.get("event_type", ""),
                    post_id=intent.params.get("post_id"),
                )
        except Exception:
            logger.warning(
                "AD-654a: Self-post failed for %s in thread %s",
```

### S-7: `src/probos/ward_room_pipeline.py` (2 blocks)

S-7.1, the import (base `:15-18`).

SEARCH:
```python
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from probos.cognitive.novelty_gate import NoveltyGate
```
REPLACE:
```python
from typing import TYPE_CHECKING, Any

from probos.knowledge.claim_currency import reply_currency_at

if TYPE_CHECKING:
    from probos.cognitive.novelty_gate import NoveltyGate
```

S-7.2, the check (base `:386`).

SEARCH:
```python
            parent_id = post_id if event_type == "ward_room_post_created" else None
```
REPLACE:
```python
            parent_id = post_id if event_type == "ward_room_post_created" else None
            # AD-1458 (#2316): did the thread get newer posts since this reply's context was read? Counted, in shadow.
            await reply_currency_at(
                getattr(self._runtime, "claim_currency", None), thread_id=thread_id, agent_id=agent.id,
                sovereign_id=getattr(agent, "sovereign_id", None) or agent.id,
            )
```

### S-8: `src/probos/proactive.py` (4 blocks)

S-8.1, the import (base `:75`).

SEARCH:
```python
from probos.knowledge.records_store import CONTENT_CHARS_KEY  # BF-1015 S2 (#1904)
```
REPLACE:
```python
from probos.knowledge.claim_currency import context_read_now, context_read_scope, reply_currency_at  # AD-1458 (#2316)
from probos.knowledge.records_store import CONTENT_CHARS_KEY  # BF-1015 S2 (#1904)
```

S-8.2, the time, before the gather (base `:1628`).

SEARCH:
```python
        context_parts = await self._gather_context(agent, trust_score)
```
REPLACE:
```python
        # AD-1458 (#2316): before the gather, so that a post which lands meanwhile counts as newer. None: not checked.
        _context_read_at = context_read_now(getattr(rt, "claim_currency", None))
        context_parts = await self._gather_context(agent, trust_score)
```

S-8.3, the reply's block (base `:1873`).

SEARCH:
```python
        with cycle_scope(_cycle_id):  # AD-1360: a reply, thread or DM a block posts is the cycle's
```
REPLACE:
```python
        # AD-1360: a reply, thread or DM a block posts is the cycle's. AD-1458: a reply answers what the gather read.
        with cycle_scope(_cycle_id), context_read_scope(_context_read_at):
```

S-8.4, the check (base `:4623-4624`).

SEARCH:
```python
                if source and origin is None:  # AD-1443: the reply is worth more than its tag, so it is posted
                    logger.info(unsourced, agent.id, thread_id[:8])
```
REPLACE:
```python
                if source and origin is None:  # AD-1443: the reply is worth more than its tag, so it is posted
                    logger.info(unsourced, agent.id, thread_id[:8])
                # AD-1458 (#2316): did the thread get newer posts since the context was read? Counted, in shadow.
                await reply_currency_at(
                    getattr(rt, "claim_currency", None), thread_id=thread_id, agent_id=agent.id,
                    sovereign_id=getattr(agent, "sovereign_id", None) or agent.id,
                )
```

### S-9: `src/probos/startup/finalize.py` (3 blocks)

S-9.1, the wiring (base `:4619`).

SEARCH:
```python
#: AD-1442 (#2336): the audit category of the must-know list.
```
REPLACE:
```python
def _wire_reply_check(*, runtime: Any, config: "SystemConfig") -> Any:
    """AD-1458 (#2316): the claim currency monitor checks replies when ``ward_room.reply_check`` is ``count``.

    It takes the monitor that AD-1302 put on the runtime, or sets one there that checks replies alone. It needs a Ward
    Room on the runtime (whether that is open is not asked) and a real ``CognitiveJournal`` (a mock is not one). Returns
    the monitor for the router, or None, and then no reply is checked. The proactive loop, the agents and the post
    pipeline read it from the runtime.
    """
    from probos.cognitive.journal import CognitiveJournal
    from probos.knowledge.claim_currency import ClaimCurrencyMonitor

    if config.ward_room.reply_check != "count":
        return None
    journal = getattr(runtime, "cognitive_journal", None)
    if runtime.ward_room is None or not issubclass(type(journal), CognitiveJournal):
        logger.warning("AD-1458: ward_room.reply_check is on, but the Ward Room or the journal is not; no reply is checked")
        return None
    monitor = runtime.claim_currency
    if type(monitor) is not ClaimCurrencyMonitor:
        monitor = ClaimCurrencyMonitor()
        runtime.claim_currency = monitor
    monitor.watch_replies(ward_room=runtime.ward_room, journal=journal)
    logger.info("AD-1458: answers to notices and reply blocks are checked for newer posts (/api/journal/reply-checks)")
    return monitor


#: AD-1442 (#2336): the audit category of the must-know list.
```

S-9.2, before the loop starts and before the router is built (base `:4846`).

SEARCH:
```python
    _attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
```
REPLACE:
```python
    _attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
    # AD-1458 (#2316): here for the same reason: the loop's first cycle can already post a reply.
    _reply_currency = _wire_reply_check(runtime=runtime, config=config)
```

S-9.3, the router (base `:6138`).

SEARCH:
```python
            attention_shadow=_attention_shadow,  # AD-1393 S3a: None (the default setting) observes nothing
```
REPLACE:
```python
            attention_shadow=_attention_shadow,  # AD-1393 S3a: None (the default setting) observes nothing
            claim_currency=_reply_currency,  # AD-1458: None (the default setting) notes nothing
```

### S-10: `src/probos/config_models/crew.py` (1 block)

S-10.1, the setting (base `:361`).

SEARCH:
```python
    must_know_kinds: tuple[MustKnowKind, ...] = Field(
```
REPLACE:
```python
    reply_check: Literal["off", "count"] = Field(
        default="off",
        description=(
            "AD-1458: with count, two kinds of Ward Room reply are checked just before the attempt to post them, a crew "
            "member's answer to a notice and a reply block: how many posts of others the thread got since the reply's "
            "context was read, and how long that was. Other posts are not checked, an answer on the Captain's direct "
            "message page among them. A check writes one row to the cognitive journal's ward_room_reads table, unless it "
            "fails, which is logged; /api/journal/reply-checks sums the rows. They share the table's row cap with the "
            "read counts and the receipts. A reply that the Ward Room then refuses is counted. The replies and the "
            "prompts stay as they are. Off: nothing is checked. It takes effect at the next start."
        ),
    )
    must_know_kinds: tuple[MustKnowKind, ...] = Field(
```

### S-11: `src/probos/routers/journal.py` (3 blocks)

S-11.1, the route (base `:163`).

SEARCH:
```python
@router.get("/crew-attention")
```
REPLACE:
```python
@router.get("/reply-checks")
async def journal_reply_checks(
    hours: int = Query(MAX_WINDOW_HOURS, ge=1, le=MAX_WINDOW_HOURS),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1458 (#2316): the Ward Room replies that were checked in the last ``hours`` (1 to 168, default 168), and for how
    many of them the thread had got a newer post.

    Checked are a crew member's answers to notices and its reply blocks, each just before the attempt to post it. An
    attempt that the Ward Room then refused, or that was cancelled, is counted. Other posts are not checked: among them
    an answer on the Captain's direct message page, the answer to a memory query and an argument in a deliberation.

    ``stale_share`` is ``stale`` over the replies that could be judged (``fresh`` and ``stale``), or null without one.
    ``outcomes`` has a row for each outcome with ``newer_posts``, ``mean_seconds`` and ``longest_seconds``, the time from
    the read of the context to the check. ``unknown`` is a reply for whose context nobody noted a time, and ``missing``
    one whose thread was gone or for which the Ward Room was not open. A newer post is one of somebody else (neither id
    of the agent, nor ``system``), in the same thread; that a reply came after it does not say that the reply is wrong.

    ``mode`` is the setting now: rows made before it was turned off stay until the journal prunes them. The rows share a
    table and its row cap with the read counts and the receipts: at the cap the oldest go first, whichever they are.
    ``available`` is False without a started journal, without the columns, or when the read raises.
    """
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    rows = await journal.get_reply_check_totals(since, until) if journal else None
    found = {row["outcome"]: row["replies"] for row in rows or []}
    stale = found.get("stale", 0)
    judged = stale + found.get("fresh", 0)
    replies = sum(found.values())
    return {
        "hours": hours,
        "window": {"since": since, "until": until},
        "mode": runtime.config.ward_room.reply_check,
        "available": rows is not None,
        "replies": replies,
        "stale": stale,
        "stale_share": round(stale / judged, 4) if judged else None,
        "outcomes": rows or [],
    }


@router.get("/crew-attention")
```

S-11.2, the receipts say what shares their table (base `:144-145`).

SEARCH:
```python
    ``enabled`` is the setting now. ``available`` is False without a started journal, without the columns of a receipt,
    or when the read raises.
```
REPLACE:
```python
    ``enabled`` is the setting now. ``available`` is False without a started journal, without the columns of a receipt,
    or when the read raises. The receipts share a table and its row cap with the read counts and, since AD-1458, the reply
    checks (/reply-checks, not listed here): at the cap the oldest rows go first, whichever they are.
```

S-11.3, and so do the read counts (base `:99-100`).

SEARCH:
```python
    still holds from the last ``hours`` are reported. ``available`` is False without a started journal or when its read
    raises an Exception.
```
REPLACE:
```python
    still holds from the last ``hours`` are reported. The counts share a table and its row cap with the receipts and,
    since AD-1458, the reply checks: at the cap the oldest rows go first, whichever they are. ``available`` is False
    without a started journal or when its read raises an Exception.
```

### S-12: `src/probos/runtime.py` (1 block)

S-12.1, a comment that would otherwise be half true (base `:563`).

SEARCH:
```python
    claim_currency: ClaimCurrencyMonitor | None  # AD-1302 S1: set in start() while records.claim_currency_shadow_enabled is on
```
REPLACE:
```python
    # AD-1302 S1: set in start() while records.claim_currency_shadow_enabled is on. AD-1458: or by finalize_startup while
    # ward_room.reply_check is count.
    claim_currency: ClaimCurrencyMonitor | None
```

### T-1: new file `tests/test_ad1458_reply_check.py`

```python
"""AD-1458 (#2316): an answer to a notice and a reply block are checked for newer posts before they are posted, unchanged.

Real objects: WardRoomService, WardRoomRouter, WardRoomPostPipeline, CognitiveJournal, ClaimCurrencyMonitor, the journal's
route, an agent's cycle with its model steps replaced, and for the proactive path the loop of ``bf934_world``. The clock is
set by the test.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.journal import CognitiveJournal
from probos.config import SystemConfig, WardRoomConfig
from probos.crew_profile import CallsignRegistry, Rank
from probos.cycle_trace import CycleIdRegistry, result_cycle_id
from probos.knowledge import claim_currency
from probos.knowledge.records_store import RecordsStore
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.startup import finalize
from probos.types import DispatchAdmission, IntentMessage, IntentResult
from probos.ward_room.service import WardRoomService
from probos.ward_room_pipeline import WardRoomPostPipeline
from probos.ward_room_router import WardRoomRouter
from tests import bf934_world

START = 1_800_000_000.0
TUCKER = "tucker-0000000000000"
OBRIEN = "obrien-0000000000000"
OWN_ID = "3f0c6a1e-5b7d-4d2a-9c41-8e2f7a60b915"  # the agent's sovereign_id, which onboarding sets beside the slot's id
REPLY = "Coolant pressure on deck four held steady through the evening watch handover."
RECALLED = "I recall: the pipes on deck four ran warm. Source: direct, 2h ago."


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> float:
        return self.now


class _Tucker(CognitiveAgent):
    """A real cycle whose model steps are replaced; ``meanwhile`` is what happens aboard while it thinks."""

    agent_type = "training_officer"
    instructions = "AD-1458 test agent."
    meanwhile: Any = None

    async def _recall_relevant_memories(self, intent: Any, observation: dict) -> dict:
        return observation

    async def decide(self, observation: dict) -> dict:
        return {"llm_output": ""}

    async def act(self, decision: dict) -> dict:
        if self.meanwhile is not None:
            await self.meanwhile()
        return {"success": True, "result": REPLY}

    async def report(self, result: dict) -> dict:
        return {"success": True, "result": REPLY}


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await journal.start()
    try:
        yield journal
    finally:
        await journal.stop()


def _registry(agents: list[Any]) -> Any:
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    registry.get.side_effect = lambda agent_id: next((a for a in agents if a.id == agent_id), None)
    return registry


@asynccontextmanager
async def _deck(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, mode: str = "count") -> AsyncIterator[SimpleNamespace]:
    """A Ward Room with a thread of the Captain's and one post of his in it, the router, and Tucker's real cycle."""
    wire = finalize._wire_reply_check
    clock = Clock()
    monkeypatch.setattr(time, "time", clock)
    events: list[tuple[str, dict[str, Any]]] = []
    sent: list[IntentMessage] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    try:
        async with _journal(tmp_path) as journal:
            config = SystemConfig(ward_room=WardRoomConfig(reply_check=mode))
            vessel = SimpleNamespace(ward_room=ward_room, cognitive_journal=journal, config=config, claim_currency=None)
            monitor = wire(runtime=vessel, config=config)
            crew = [
                SimpleNamespace(id=TUCKER, agent_type="training_officer", is_alive=True, handle_intent=AsyncMock()),
                SimpleNamespace(id=OBRIEN, agent_type="operations_officer", is_alive=True, handle_intent=AsyncMock()),
            ]
            registry = _registry(crew)
            callsigns = CallsignRegistry()
            callsigns.load_from_profiles()
            callsigns.bind_registry(registry)

            async def dispatch_async(intent: Any, **_kwargs: Any) -> DispatchAdmission:
                sent.append(intent)
                return DispatchAdmission(True, route="queue")

            bus = MagicMock()
            bus.dispatch_async = dispatch_async
            trust = MagicMock()
            trust.get_score.return_value = 0.95
            router = WardRoomRouter(
                ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
                callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
                config=config, notify_fn=None, claim_currency=monitor,
            )
            channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
            assert channel is not None  # made by WardRoomService.start
            for member in crew:
                await ward_room.subscribe(member.id, channel.id)
            await router.populate_membership_cache()
            # The agent's own runtime: what the cycle and the pipeline read, and no journal, so nothing else is written.
            runtime = SimpleNamespace(
                ward_room=ward_room, episodic_memory=None, ontology=None, cycle_registry=CycleIdRegistry(),
                claim_currency=vessel.claim_currency,
            )
            runtime.ward_room_post_pipeline = WardRoomPostPipeline(
                ward_room=ward_room, ward_room_router=None, proactive_loop=None, trust_network=None,
                callsign_registry=None, config=None, runtime=runtime,
            )
            agent = _Tucker(agent_id=TUCKER, runtime=runtime)
            agent._runtime = runtime
            agent.sovereign_id = OWN_ID
            thread = await ward_room.create_thread(
                channel.id, "captain", "Deck four", "What is on deck four today?", author_callsign="Captain",
            )
            await ward_room.create_post(thread.id, "captain", "And the coolant?", author_callsign="Captain")
            yield SimpleNamespace(
                clock=clock, events=events, sent=sent, ward_room=ward_room, journal=journal, vessel=vessel,
                monitor=monitor, router=router, agent=agent, thread=thread,
            )
    finally:
        await ward_room.stop()


async def _notice(deck: SimpleNamespace) -> IntentMessage:
    """The notice that the router makes for Tucker of the last post."""
    data = [data for name, data in deck.events if name == "ward_room_post_created"][-1]
    deck.sent.clear()
    await deck.router.route_event("ward_room_post_created", data)
    return next(intent for intent in deck.sent if intent.target_agent_id == TUCKER)


async def _answer(deck: SimpleNamespace, intent: IntentMessage, *authors: str, seconds: float = 40.0) -> Any:
    """Tucker's real cycle on ``intent``: it takes ``seconds``, and each of ``authors`` posts meanwhile."""

    async def meanwhile() -> None:
        deck.clock.now += seconds
        for n, author in enumerate(authors):
            post = await deck.ward_room.create_post(
                deck.thread.id, author.replace("-deleted", ""), f"Reading {n} from deck four.", author_callsign="Somebody",
            )
            if author.endswith("-deleted"):
                await deck.ward_room._threads._db.execute("UPDATE posts SET deleted = 1 WHERE id = ?", (post.id,))

    deck.agent.meanwhile = meanwhile
    return await deck.agent._run_cycle_bound_lifecycle(intent)


async def _bodies(ward_room: Any, thread_id: str, author_id: str, body: str = REPLY) -> list[str]:
    """The posts of ``author_id`` in the thread that say ``body``."""
    found = await ward_room.get_thread(thread_id)
    return [post["body"] for post in found["posts"] if post["author_id"] == author_id and post["body"] == body]


async def _rows(journal: CognitiveJournal) -> list[dict[str, Any]]:
    cursor = await journal._db.execute("SELECT * FROM ward_room_reads WHERE source = 'reply' ORDER BY rowid")
    return [dict(row) for row in await cursor.fetchall()]


async def _get(vessel: SimpleNamespace, path: str) -> dict[str, Any]:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: vessel
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/journal" + path)
    assert response.status_code == 200, response.text
    return response.json()


# -- the answer to a notice ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("authors", "outcome", "newer"), [
    pytest.param((), "fresh", 0, id="quiet"),
    pytest.param((OBRIEN, OBRIEN, OBRIEN), "stale", 3, id="three-arrived"),
    pytest.param((TUCKER, "system"), "fresh", 0, id="own-and-system"),
    pytest.param((OWN_ID,), "fresh", 0, id="own-by-the-other-id"),
    pytest.param((OBRIEN + "-deleted",), "fresh", 0, id="taken-back"),
])
async def test_a_reply_to_a_notice_is_checked_against_its_thread(
    authors: tuple[str, ...], outcome: str, newer: int,
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    caplog.set_level(logging.INFO, logger=claim_currency.__name__)
    async with _deck(tmp_path, monkeypatch) as deck:
        result = await _answer(deck, await _notice(deck), *authors)
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == [REPLY]
        for n, author in enumerate(authors):  # premise: each post of the case is in the thread, under its author's id
            reading = f"Reading {n} from deck four."
            assert await _bodies(deck.ward_room, deck.thread.id, author.replace("-deleted", ""), reading) == [reading]
        (row,) = await _rows(deck.journal)
        assert (row["outcome"], row["items"], row["read_at"], row["at"]) == (outcome, newer, START, START + 40.0)
        assert (row["agent_id"], row["channel_id"], row["cycle_id"]) == (TUCKER, "", result_cycle_id(result))
        assert deck.monitor.tally() == {(claim_currency.EFFECT_REPLY, outcome): 1}
        deck.clock.now += 1
        body = await _get(deck.vessel, "/reply-checks")
    assert (body["mode"], body["replies"], body["stale"]) == ("count", 1, int(newer > 0))
    assert [(r["outcome"], r["newer_posts"], r["mean_seconds"]) for r in body["outcomes"]] == [(outcome, newer, 40.0)]
    said = [r.getMessage() for r in caplog.records if r.name == claim_currency.__name__]
    assert len(said) == int(newer > 0) and all("took=40.0s newer_posts=3" in line for line in said)


async def test_a_post_that_lands_while_the_router_reads_is_newer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        get_thread, landed = deck.ward_room.get_thread, []

        async def slow(*args: Any, **kwargs: Any) -> Any:
            found = await get_thread(*args, **kwargs)
            if not landed:
                landed.append(True)
                deck.clock.now += 5
                await deck.ward_room.create_post(deck.thread.id, OBRIEN, "It is warm.", author_callsign="O'Brien")
            return found

        deck.ward_room.get_thread = slow
        await _answer(deck, await _notice(deck), seconds=35.0)
        (row,) = await _rows(deck.journal)
    assert landed and (row["outcome"], row["items"], row["at"] - row["read_at"]) == ("stale", 1, 40.0)


async def test_a_reply_whose_context_nobody_noted_is_unknown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A notice from before a restart. What an outer context holds is not this reply's."""
    async with _deck(tmp_path, monkeypatch) as deck:
        intent = IntentMessage(
            intent="ward_room_notification", target_agent_id=TUCKER,
            params={"thread_id": deck.thread.id, "event_type": "ward_room_post_created", "was_mentioned": True},
        )
        with claim_currency.context_read_scope(START - 500):
            assert claim_currency.CURRENT_CONTEXT_READ.get() == START - 500  # premise: an outer context holds a time
            await _answer(deck, intent, OBRIEN)
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == [REPLY]
        assert await _bodies(deck.ward_room, deck.thread.id, OBRIEN, "Reading 0 from deck four.")  # premise
        (row,) = await _rows(deck.journal)
    assert (row["outcome"], row["items"], row["read_at"]) == ("unknown", 0, None)


# -- a reply block of a proactive think --------------------------------------------------------------------------------


@pytest.mark.parametrize(("arrived", "own_answer", "outcome"), [
    pytest.param(0, False, "fresh", id="quiet"),
    pytest.param(3, False, "stale", id="three-arrived"),
    pytest.param(0, True, "fresh", id="own-memory-answer"),
])
async def test_a_reply_block_of_a_proactive_think_is_checked(
    arrived: int, own_answer: bool, outcome: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wire = finalize._wire_reply_check
    clock = Clock()
    monkeypatch.setattr(time, "time", clock)
    async with _journal(tmp_path) as journal, bf934_world.world(tmp_path) as w:
        w.rt.config.ward_room.reply_check = "count"
        vessel = SimpleNamespace(ward_room=w.ws, cognitive_journal=journal, claim_currency=None)
        w.rt.claim_currency = wire(runtime=vessel, config=w.rt.config)
        channel = next(c for c in await w.ws.list_channels() if c.channel_type == "ship")
        thread = await w.ws.create_thread(
            channel.id, "captain", "Deck four", "What is on deck four today?", author_callsign="Captain",
        )
        agent = bf934_world.thinker(w, "")
        agent.sovereign_id = OWN_ID
        gather = w.loop._gather_context

        async def answers(*, agent_id: str, agent_callsign: str, **_limits: Any) -> list[dict[str, Any]]:
            """A memory query is answered in the gather, under the id that the loop itself gives."""
            await w.ws.create_post(thread.id, agent_id, RECALLED, author_callsign=agent_callsign)
            return []

        if own_answer:
            w.rt._social_memory_service = SimpleNamespace(check_and_respond_to_queries=answers)

        async def slow_gather(*args: Any, **kwargs: Any) -> Any:
            clock.now += 5
            return await gather(*args, **kwargs)

        async def handle_intent(intent: IntentMessage) -> IntentResult:
            clock.now += 40
            for n in range(arrived):
                await w.ws.create_post(
                    thread.id, w.ids["security_officer"], f"Reading {n} from deck four.", author_callsign="Worf",
                )
            return IntentResult(
                intent_id=intent.id, agent_id=agent.id, success=True,
                result=f"[REPLY {thread.id}]\n{REPLY}\n[/REPLY]", metadata={},
            )

        monkeypatch.setattr(w.loop, "_gather_context", slow_gather)
        agent.handle_intent = handle_intent
        for _ in range(5):
            w.rt.trust_network.record_outcome(agent.id, success=True)
        assert Rank.from_trust(w.rt.trust_network.get_score(agent.id)) is not Rank.ENSIGN  # premise: replies allowed
        await bf934_world.think(w, agent)
        assert await _bodies(w.ws, thread.id, agent.id) == [REPLY]
        assert await _bodies(w.ws, thread.id, OWN_ID, RECALLED) == [RECALLED] * own_answer  # premise: the other id posted
        (row,) = await _rows(journal)
    assert (row["agent_id"], row["outcome"], row["items"]) == (agent.id, outcome, arrived)
    assert row["at"] - row["read_at"] == 45.0  # the gather's five seconds are part of it


# -- what the check may not do -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("broken", ["reader-raises", "journal-keeps-nothing"])
async def test_a_failure_of_the_check_leaves_the_reply_alone(
    broken: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    caplog.set_level(logging.DEBUG, logger=claim_currency.__name__)
    async with _deck(tmp_path, monkeypatch) as deck:
        if broken == "reader-raises":
            deck.ward_room.count_newer_posts = AsyncMock(side_effect=RuntimeError("a private word"))
        else:
            deck.journal.record_reply_check = AsyncMock(return_value=False)
        await _answer(deck, await _notice(deck))
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == [REPLY]
        with claim_currency.context_read_scope(START):
            await deck.monitor.check_reply(thread_id=deck.thread.id, agent_id=TUCKER, sovereign_id=OWN_ID)
        assert await _rows(deck.journal) == [] and deck.monitor.failures == 2
    said = [r for r in caplog.records if r.name == claim_currency.__name__]
    assert [r.levelno for r in said] == [logging.WARNING, logging.DEBUG]
    assert "a reply check raised RuntimeError" in said[0].getMessage() and "a private word" not in caplog.text


async def test_a_cancelled_reply_is_not_posted_and_not_counted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        reached = asyncio.Event()

        async def hangs(*_args: Any, **_kwargs: Any) -> int:
            reached.set()
            await asyncio.Event().wait()
            return 0

        deck.ward_room.count_newer_posts = hangs
        intent = await _notice(deck)
        turn = asyncio.create_task(_answer(deck, intent))
        try:
            await asyncio.wait_for(reached.wait(), 10)
        finally:
            turn.cancel()
        with pytest.raises(asyncio.CancelledError):
            await turn
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == []
        assert await _rows(deck.journal) == [] and deck.monitor.tally() == {} and deck.monitor.failures == 0


async def test_off_nothing_is_read_noted_or_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch, mode="off") as deck:
        assert deck.monitor is None and deck.vessel.claim_currency is None
        count = AsyncMock(return_value=0)
        deck.ward_room.count_newer_posts = count
        await _answer(deck, await _notice(deck), OBRIEN)
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == [REPLY]
        assert await _bodies(deck.ward_room, deck.thread.id, OBRIEN, "Reading 0 from deck four.")  # premise
        count.assert_not_awaited()
        assert await _rows(deck.journal) == [] and claim_currency.context_read_now(deck.monitor) is None


async def test_the_notice_is_the_same_with_the_check_on_and_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        on = await _notice(deck)
        assert deck.monitor.context_read_at(on.id) == START
        deck.router._claim_currency = None
        off = await _notice(deck)
        assert deck.monitor.context_read_at(off.id) is None
    assert (on.params, on.context, on.ttl_seconds) == (off.params, off.context, off.ttl_seconds)


# -- one monitor, two kinds of claim -----------------------------------------------------------------------------------


async def test_a_monitor_of_replies_alone_holds_no_record_claims(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        assert deck.monitor is deck.vessel.claim_currency and deck.monitor.watches_records is False
        with claim_currency.claim_ledger_scope(deck.monitor) as ledger:
            assert ledger is None


def test_the_monitor_of_the_records_is_the_one_that_checks_replies(tmp_path: Path) -> None:
    wire = finalize._wire_reply_check
    records = claim_currency.ClaimCurrencyMonitor(MagicMock(spec=RecordsStore))
    assert claim_currency.context_read_now(records) is None  # AD-1302's setting alone checks no reply
    vessel = SimpleNamespace(
        ward_room=MagicMock(), cognitive_journal=CognitiveJournal(db_path=str(tmp_path / "j.db")), claim_currency=records,
    )
    assert wire(runtime=vessel, config=SystemConfig(ward_room=WardRoomConfig(reply_check="count"))) is records
    assert vessel.claim_currency is records and records.watches_replies and records.watches_records
    with claim_currency.claim_ledger_scope(records) as ledger:
        assert ledger is not None


@pytest.mark.parametrize("without", ["journal", "ward-room"])
def test_without_a_journal_or_a_ward_room_it_stays_off(
    without: str, tmp_path: Path, caplog: Any,
) -> None:
    wire = finalize._wire_reply_check
    journal = CognitiveJournal(db_path=str(tmp_path / "j.db"))
    vessel = SimpleNamespace(
        ward_room=None if without == "ward-room" else MagicMock(),
        cognitive_journal=MagicMock(spec=CognitiveJournal) if without == "journal" else journal, claim_currency=None,
    )
    assert wire(runtime=vessel, config=SystemConfig(ward_room=WardRoomConfig(reply_check="count"))) is None
    assert vessel.claim_currency is None
    assert [r.levelno for r in caplog.records if "AD-1458" in r.getMessage()] == [logging.WARNING]


async def test_a_thread_that_is_gone_is_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        with claim_currency.context_read_scope(START):
            await claim_currency.reply_currency_at(
                deck.monitor, thread_id="no-such-thread", agent_id=TUCKER, sovereign_id=OWN_ID,
            )
        (row,) = await _rows(deck.journal)
    assert (row["outcome"], row["items"], row["read_at"]) == ("missing", 0, START)


def test_the_oldest_reading_time_goes_first() -> None:
    monitor = claim_currency.ClaimCurrencyMonitor()
    for n in range(claim_currency.MAX_CONTEXT_READS + 1):
        monitor.note_context_read(f"notice-{n}", START + n)
        assert monitor.context_read_at(f"notice-{n}") == START + n  # premise: each was held, the first too
    assert monitor.context_read_at("notice-0") is None
    assert monitor.context_read_at("notice-1") == START + 1
    last = claim_currency.MAX_CONTEXT_READS
    assert monitor.context_read_at(f"notice-{last}") == START + last


def test_the_scope_puts_back_what_was_there() -> None:
    scope = claim_currency.context_read_scope
    current = claim_currency.CURRENT_CONTEXT_READ
    with scope(1.0):
        with scope(None):
            assert current.get() is None
        assert current.get() == 1.0
        with pytest.raises(RuntimeError), scope(2.0):
            raise RuntimeError("the reply failed")
        assert current.get() == 1.0
    assert current.get() is None


# -- the numbers -------------------------------------------------------------------------------------------------------


def _vessel(journal: Any) -> SimpleNamespace:
    return SimpleNamespace(
        cognitive_journal=journal, ward_room=None, config=SystemConfig(ward_room=WardRoomConfig(reply_check="count")),
    )


async def _keep(journal: CognitiveJournal, outcome: str, newer: int, seconds: float | None, *, ago: float = 60.0) -> None:
    at = time.time() - ago
    assert await journal.record_reply_check(
        at=at, agent_id=TUCKER, cycle_id="", outcome=outcome, newer=newer,
        read_at=None if seconds is None else at - seconds,
    )


async def test_the_route_says_the_share_and_the_seconds(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _keep(journal, "fresh", 0, 10.0)
        await _keep(journal, "stale", 3, 40.0)
        await _keep(journal, "stale", 1, 60.0)
        await _keep(journal, "unknown", 0, None)
        await _keep(journal, "stale", 9, 90.0, ago=3 * 3600.0)  # before the window
        body = await _get(_vessel(journal), "/reply-checks?hours=2")
    assert (body["available"], body["mode"], body["hours"]) == (True, "count", 2)
    assert (body["replies"], body["stale"], body["stale_share"]) == (4, 2, 0.6667)
    by_outcome = {row["outcome"]: row for row in body["outcomes"]}
    assert set(by_outcome) == {"fresh", "stale", "unknown"}
    assert (by_outcome["stale"]["replies"], by_outcome["stale"]["newer_posts"]) == (2, 4)
    assert by_outcome["stale"]["mean_seconds"] == pytest.approx(50.0, abs=0.01)
    assert by_outcome["stale"]["longest_seconds"] == pytest.approx(60.0, abs=0.01)
    assert by_outcome["unknown"]["mean_seconds"] is None


async def test_the_check_is_in_no_other_report(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _keep(journal, "stale", 3, 40.0)
        await _keep(journal, "unknown", 0, None)
        receipts = await _get(_vessel(journal), "/perception-receipts")
        reads = await _get(_vessel(journal), "/ward-room-reads")
        assert len(await _rows(journal)) == 2
    assert receipts["available"] and (receipts["receipts"], receipts["without_receipt"]) == ([], [])
    assert reads["available"] and (reads["items"], reads["channels"]) == (0, [])


async def test_the_route_says_when_it_has_nothing_to_read() -> None:
    body = await _get(_vessel(None), "/reply-checks")
    assert (body["available"], body["replies"], body["stale_share"], body["outcomes"]) == (False, 0, None, [])


# -- the start and the setting -----------------------------------------------------------------------------------------


def test_the_start_wires_the_check_before_the_loop_and_hands_it_to_the_router() -> None:
    source = inspect.getsource(finalize.finalize_startup)
    wired = source.index("_reply_currency = _wire_reply_check(runtime=runtime, config=config)")
    assert wired < source.index("await proactive_loop.start()") < source.index("claim_currency=_reply_currency,")


def test_the_setting_is_off_by_default_and_takes_two_words() -> None:
    assert WardRoomConfig().reply_check == "off"
    assert WardRoomConfig(reply_check="count").reply_check == "count"
    with pytest.raises(ValidationError):
        WardRoomConfig(reply_check="on")
```

### T-2: `tests/test_ad1270e1_config_facade.py` (1 block)

Base `:1623-1624`. One more field.

SEARCH:
```python
    # AD-1454 (#2325) adds ProactiveCognitiveConfig.perception_receipts_enabled (1949 -> 1950).
    assert counts["field_definitions"] == 1950  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1454 (#2325) adds ProactiveCognitiveConfig.perception_receipts_enabled (1949 -> 1950).
    # AD-1458 (#2316) adds WardRoomConfig.reply_check (1950 -> 1951).
    assert counts["field_definitions"] == 1951  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1152_agentic_correlation.py` (1 block)

Base `:304`. The capture is older than the setting.

SEARCH:
```python
    assert config["ward_room"].pop("reply_source_enabled") is False
```
REPLACE:
```python
    assert config["ward_room"].pop("reply_source_enabled") is False
    # AD-1458 (#2316) adds the check of a reply for newer posts, off, after this capture.
    assert config["ward_room"].pop("reply_check") == "off"
```

### T-4: `tests/test_ad1270e2g_crew_models.py` (1 block)

Base `:245`. The whole serialization of `WardRoomConfig`.

SEARCH:
```python
                          'reply_source_enabled': False,
```
REPLACE:
```python
                          'reply_source_enabled': False,
                          'reply_check': 'off',
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1458 (YYYY-MM-DD), #2316 -- a reply is checked for newer posts before it goes out, and the count is kept.** The first half of slice A2b; #2316 stays open.
- **Why.** A thread can get new posts while a crew member thinks. Nothing asked about them before the answer was posted, and nobody knew how often that happens.
- **Change.** The AD-1302 claim currency monitor takes a second kind of claim: what a context showed of a thread, as of the time it was read. Directly before the attempt to post a reply it counts the newer posts of others in that thread; a post under either id of the agent is its own. A check writes one row to the cognitive journal, unless it fails, which is logged: the outcome, the count, the time of the read, the cycle. Never a text.
- **Checked:** the answer to a notice, and a reply block. **Not checked:** other posts, among them an answer on the Captain's direct message page, the answer to a memory query and an argument in a deliberation.
- **Setting.** `ward_room.reply_check`: `off` (the default) or `count`. In shadow: the reply, the prompts and the key of a kept decision are the same.
- **Read it at** `GET /api/journal/reply-checks`: checked replies, how many were late, the share, and the seconds.
- **Cost.** At most one read and one write for each checked reply, before the attempt to post it. No model call.
- **Limits.** One thread at a time. A reply that the Ward Room then refuses is counted. A late reply is not always a wrong one. Repeats are not counted. A notice from before a restart, or one that the router did not make, is `unknown`. The rows share the journal's row cap with the read counts and the receipts: at the cap the oldest of any kind go first.
- **Left on the issue.** A2c (tell the agent, and let it look at its draft once), B1, B2.
- **Shown by.** `tests/test_ad1458_reply_check.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1458 -- a reply is a use of what was read, so the claim currency monitor checks it (YYYY-MM-DD, #2316)

**Decision.** What a context showed of a thread is a claim with a time. `ClaimCurrencyMonitor` checks it directly before the attempt to post the reply, with its own dispositions, tally and way to contain a failure. There is no second checker and no second monitor on the runtime. Each kind of claim has its own setting.

**Two paths, and no other.** The answer to a notice and a reply block are checked: each follows a think on a context that was read before it. An answer on the Captain's direct message page is posted by the page in a request of its own, the answer to a memory query follows no think, and an argument in a deliberation states a position in its session. Those are not checked.

**An agent has two ids, and a post under either is its own:** its slot's, under which it answers, and its sovereign id, under which a memory query is answered for it.

**Count first.** The check changes no reply. Telling the agent that newer posts arrived only helps if it may then change its answer, and that is a second model call for each late reply. The share of late replies says what that costs and what it could gain, so it is read first.

**The time of the read stays out of the intent.** What is in an intent's parameters reaches the prompt and the key of a kept decision, and a fresh time there would defeat the cache. The monitor keeps it beside the notice, by the intent's id, for the last 1,024 notices; the reply reads it from a context variable. A reply without one is `unknown`, and is not counted as on time.

**The row goes into `ward_room_reads`,** with the source `reply`, before the attempt to post, so it counts attempts and not delivered replies. The receipts and the #2311 counter do not select it. All rows of the table share its retention and its row cap, and at the cap the oldest of any source go first; the cap is not split.

**Rejected.** A new module for the check. A parameter of the intent. The intent's creation time, which is later than the read. An event in the ship's log, which the proactive prompt reads back. A new table. Holding a late reply back.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1458_reply_check.py -n 0 -q -rf` | 27 failed, 0 passed |
| R2 | C1 | the same; then `PY scripts/check_store_traces.py --check` and `PY scripts/check_config_profiles.py --check` | 27 passed; exit 0 twice, with no new report |
| R3 | C1 | `PY -m pytest tests/test_ad1270e1_config_facade.py tests/test_ad1152_agentic_correlation.py tests/test_ad1270e2g_crew_models.py tests/test_ad1302_s1_claim_currency.py -n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false`.

**What each red case of R1 fails on first** (a reading, to be compared with the run; 24 + 1 + 1 + 1 = 27):

- **`AttributeError`, 24 cases:** `finalize` has no `_wire_reply_check` (20 cases: each test that opens the deck, the proactive one, and the three of the wiring); `claim_currency` has no `context_read_scope` (`test_the_scope_puts_back_what_was_there`); the journal has no `record_reply_check` (`test_the_route_says_the_share_and_the_seconds`, `test_the_check_is_in_no_other_report`); the setting is not there (`test_the_setting_is_off_by_default_and_takes_two_words`).
- **`TypeError`, 1 case:** the monitor wants its records store (`test_the_oldest_reading_time_goes_first`).
- **`AssertionError`, 1 case:** the route answers 404 (`test_the_route_says_when_it_has_nothing_to_read`).
- **`ValueError`, 1 case:** the start has no such step (`test_the_start_wires_the_check_before_the_loop_and_hands_it_to_the_router`).

## 5. Tests

| Test | Cases | What it holds |
|---|---|---|
| `test_a_reply_to_a_notice_is_checked_against_its_thread` | 5 | the whole chain: the router, the cycle, the post, the row, the route; what counts as newer, and that a post under either id of the agent does not; the log line |
| `test_a_post_that_lands_while_the_router_reads_is_newer` | 1 | the time is taken before the thread is read |
| `test_a_reply_whose_context_nobody_noted_is_unknown` | 1 | a notice from before a restart; an outer context's time is not taken |
| `test_a_reply_block_of_a_proactive_think_is_checked` | 3 | the other path, with the real loop; the time is taken before the gather; a memory answer that the gather posts under the agent's other id is not newer |
| `test_a_failure_of_the_check_leaves_the_reply_alone` | 2 | the reply is posted; one WARNING, then DEBUG; no text in the log |
| `test_a_cancelled_reply_is_not_posted_and_not_counted` | 1 | a cancellation goes through |
| `test_off_nothing_is_read_noted_or_written` | 1 | the default |
| `test_the_notice_is_the_same_with_the_check_on_and_off` | 1 | nothing in the intent, so nothing in the prompt or the cache key |
| `test_a_monitor_of_replies_alone_holds_no_record_claims` | 1 | the two settings are apart |
| `test_the_monitor_of_the_records_is_the_one_that_checks_replies` | 1 | one monitor |
| `test_without_a_journal_or_a_ward_room_it_stays_off` | 2 | a warning, and no check |
| `test_a_thread_that_is_gone_is_missing` | 1 | not `fresh` |
| `test_the_oldest_reading_time_goes_first` | 1 | the bound |
| `test_the_scope_puts_back_what_was_there` | 1 | on a return and on a raise |
| `test_the_route_says_the_share_and_the_seconds` | 1 | the numbers of "Done when" |
| `test_the_check_is_in_no_other_report` | 1 | the receipts and the #2311 counter select no reply row; it does not prune, so it says nothing about the shared row cap |
| `test_the_route_says_when_it_has_nothing_to_read` | 1 | without a journal |
| `test_the_start_wires_the_check_before_the_loop_and_hands_it_to_the_router` | 1 | the order of the start |
| `test_the_setting_is_off_by_default_and_takes_two_words` | 1 | the setting |

Nineteen functions, 27 cases.

**Existing tests that change:** T-2 (the number of fields), T-3 and T-4 (two serializations of `WardRoomConfig`). Found by a search of `tests/` for `reply_source_enabled` and `ward_room_read_positions`, the two settings that this one resembles most.

**Checked and left:**

| Test | Why it stands |
|---|---|
| `tests/test_ad1302_s1_claim_currency.py` | it pins the imports of the module (nothing of `probos.cognitive`; the new one is `probos.cycle_trace`), the place of the two statements, the message of a failure and its levels; all stay. Its monitor is built with a store |
| `tests/test_ad1454_perception_receipts.py`, `tests/test_ad1438_ward_room_read_shadow.py` | they write no row with the source `reply` |
| `tests/test_ad654a_async_dispatch.py` | its runtime is a mock, which is no monitor, and its intents have an id |
| `tests/test_ad1393_s3a_shadow_attention_policy.py` | it calls `_route_to_agents` by name; the new parameter has a default |
| `tests/test_ad1343_seam_registry.py` and its table | the order that it pins in `_route_to_agents` is of other calls |
| `tests/test_ad1185_config_profiles.py` | the manifest lists booleans; this setting is none |
| `tests/test_ad1443_reply_source_and_edit_history.py` | the check is before its `try`, and raises no Exception |

**What is not tested:** a whole ship's start and stop (the order is read from the source); a notice that goes through JetStream (the id is carried by the serialization, read in the source); a `[REPLY id]` block inside the answer to a notice, which takes the same two calls; the time of the read and the write; the prune at the row cap, which this change does not touch; a COMMIT that fails, and a reply that `create_post` refuses after the check (both read in the source).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/knowledge/claim_currency.py` | `disposition = MISSING if newer is None` | `disposition = FRESH if newer is None` | `test_a_thread_that_is_gone_is_missing` |
| M2 | `src/probos/knowledge/claim_currency.py` | `STALE if newer else FRESH` | `FRESH` | `test_a_reply_to_a_notice_is_checked_against_its_thread` (`three-arrived`), `test_a_post_that_lands_while_the_router_reads_is_newer`, `test_a_reply_block_of_a_proactive_think_is_checked` (`three-arrived`) |
| M3 | `src/probos/knowledge/claim_currency.py` | `if not kept:` | `if False:` | `test_a_failure_of_the_check_leaves_the_reply_alone` (`journal-keeps-nothing`) |
| M4 | `src/probos/knowledge/claim_currency.py` | `CURRENT_CONTEXT_READ.reset(token)` | `pass` | `test_the_scope_puts_back_what_was_there` |
| M5 | `src/probos/knowledge/claim_currency.py` | `CURRENT_CONTEXT_READ.set(read_at)` | `CURRENT_CONTEXT_READ.set(read_at or CURRENT_CONTEXT_READ.get())` | `test_a_reply_whose_context_nobody_noted_is_unknown`, `test_the_scope_puts_back_what_was_there` |
| M6 | `src/probos/knowledge/claim_currency.py` | `popitem(last=False)` | `popitem(last=True)` | `test_the_oldest_reading_time_goes_first` |
| M7 | `src/probos/knowledge/claim_currency.py` | `or not monitor.watches_records:` | `or False:` | `test_a_monitor_of_replies_alone_holds_no_record_claims` |
| M8 | `src/probos/knowledge/claim_currency.py` | `if watching is not None and at is not None:` | `if False:` | `test_a_reply_to_a_notice_is_checked_against_its_thread`, `test_a_post_that_lands_while_the_router_reads_is_newer`, `test_a_failure_of_the_check_leaves_the_reply_alone` (`reader-raises`), `test_a_cancelled_reply_is_not_posted_and_not_counted`, `test_the_notice_is_the_same_with_the_check_on_and_off` |
| M9 | `src/probos/knowledge/claim_currency.py` | `first = message not in self._warned` | `first = True` | `test_a_failure_of_the_check_leaves_the_reply_alone` |
| M10 | `src/probos/knowledge/claim_currency.py` | `not_by=(agent_id, sovereign_id))` | `not_by=("", sovereign_id))` | `test_a_reply_to_a_notice_is_checked_against_its_thread` (`own-and-system`) |
| M11 | `src/probos/knowledge/claim_currency.py` | `newer=newer or 0,` | `newer=0,` | `test_a_reply_to_a_notice_is_checked_against_its_thread` (`three-arrived`), `test_a_post_that_lands_while_the_router_reads_is_newer`, `test_a_reply_block_of_a_proactive_think_is_checked` (`three-arrived`) |
| M12 | `src/probos/knowledge/claim_currency.py` | `cycle_id=current_cycle_id(),` | `cycle_id="",` | `test_a_reply_to_a_notice_is_checked_against_its_thread` |
| M13 | `src/probos/knowledge/claim_currency.py` | `and monitor.watches_replies else None` | `else None` | `test_the_monitor_of_the_records_is_the_one_that_checks_replies` |
| M14 | `src/probos/knowledge/claim_currency.py` | `if newer and read_at is not None:` | `if False:` | `test_a_reply_to_a_notice_is_checked_against_its_thread` (`three-arrived`) |
| M15 | `src/probos/ward_room/threads.py` | `WHERE p.thread_id = t.id AND p.created_at > ?` | `WHERE p.thread_id = t.id AND p.created_at >= ?` | `test_a_reply_to_a_notice_is_checked_against_its_thread`, `test_a_post_that_lands_while_the_router_reads_is_newer` |
| M16 | `src/probos/ward_room/threads.py` | `AND p.author_id != 'system'` | `AND 1 = 1` | `test_a_reply_to_a_notice_is_checked_against_its_thread` (`own-and-system`) |
| M17 | `src/probos/ward_room/threads.py` | `AND p.deleted = 0)` | `AND 1 = 1)` | `test_a_reply_to_a_notice_is_checked_against_its_thread` (`taken-back`) |
| M18 | `src/probos/cognitive/journal.py` | `(? = '' OR agent_id = ?) AND source != 'reply'` | `(? = '' OR agent_id = ?)` | `test_the_check_is_in_no_other_report` |
| M19 | `src/probos/cognitive/journal.py` | `AVG(at - read_at) AS mean_seconds` | `AVG(at) AS mean_seconds` | `test_a_reply_to_a_notice_is_checked_against_its_thread`, `test_the_route_says_the_share_and_the_seconds` |
| M20 | `src/probos/cognitive/journal.py` | `"source": _REPLY_CHECK,` | `"source": "ward_room",` | `test_a_reply_to_a_notice_is_checked_against_its_thread`, `test_a_post_that_lands_while_the_router_reads_is_newer`, `test_a_reply_whose_context_nobody_noted_is_unknown`, `test_a_reply_block_of_a_proactive_think_is_checked`, `test_a_thread_that_is_gone_is_missing`, `test_the_route_says_the_share_and_the_seconds`, `test_the_check_is_in_no_other_report` |
| M21 | `src/probos/ward_room_router.py` | `note_context_read(self._claim_currency, intent.id, context_read_at)` | `note_context_read(self._claim_currency, intent.id, time.time())` | `test_a_post_that_lands_while_the_router_reads_is_newer` |
| M22 | `src/probos/ward_room_router.py` | `self._claim_currency = claim_currency` | `self._claim_currency = None` | `test_a_reply_to_a_notice_is_checked_against_its_thread`, `test_a_post_that_lands_while_the_router_reads_is_newer`, `test_a_failure_of_the_check_leaves_the_reply_alone` (`reader-raises`), `test_a_cancelled_reply_is_not_posted_and_not_counted`, `test_the_notice_is_the_same_with_the_check_on_and_off` |
| M23 | `src/probos/cognitive/cognitive_agent.py` | `with context_read_scope(_read_at):` | `with context_read_scope(None):` | `test_a_reply_to_a_notice_is_checked_against_its_thread`, `test_a_post_that_lands_while_the_router_reads_is_newer`, `test_a_failure_of_the_check_leaves_the_reply_alone` (`reader-raises`), `test_a_cancelled_reply_is_not_posted_and_not_counted` |
| M24 | `src/probos/ward_room_pipeline.py` | `getattr(self._runtime, "claim_currency", None), thread_id` | `None, thread_id` | `test_a_reply_to_a_notice_is_checked_against_its_thread`, `test_a_post_that_lands_while_the_router_reads_is_newer`, `test_a_reply_whose_context_nobody_noted_is_unknown`, `test_a_failure_of_the_check_leaves_the_reply_alone`, `test_a_cancelled_reply_is_not_posted_and_not_counted` |
| M25 | `src/probos/proactive.py` | `getattr(rt, "claim_currency", None), thread_id` | `None, thread_id` | `test_a_reply_block_of_a_proactive_think_is_checked` |
| M26 | `src/probos/proactive.py` | `context_read_scope(_context_read_at):` | `context_read_scope(None):` | `test_a_reply_block_of_a_proactive_think_is_checked` |
| M27 | `src/probos/startup/finalize.py` | `claim_currency=_reply_currency,` | `claim_currency=None,` | `test_the_start_wires_the_check_before_the_loop_and_hands_it_to_the_router` |
| M28 | `src/probos/startup/finalize.py` | `if type(monitor) is not ClaimCurrencyMonitor:` | `if True:` | `test_the_monitor_of_the_records_is_the_one_that_checks_replies` |
| M29 | `src/probos/startup/finalize.py` | `if runtime.ward_room is None or not issubclass(type(journal), CognitiveJournal):` | `if False:` | `test_without_a_journal_or_a_ward_room_it_stays_off` |
| M30 | `src/probos/config_models/crew.py` | `reply_check: Literal["off", "count"] = Field(` | `reply_check: str = Field(` | `test_the_setting_is_off_by_default_and_takes_two_words` |
| M31 | `src/probos/routers/journal.py` | `round(stale / judged, 4) if judged else None` | `round(stale / replies, 4) if replies else None` | `test_the_route_says_the_share_and_the_seconds` |
| M32 | `src/probos/ward_room/threads.py` | `(after, *not_by, thread_id),` | `(after, not_by[0], not_by[0], thread_id),` | `test_a_reply_to_a_notice_is_checked_against_its_thread` (`own-by-the-other-id`), `test_a_reply_block_of_a_proactive_think_is_checked` (`own-memory-answer`) |
| M33 | `src/probos/ward_room_pipeline.py` | `sovereign_id=getattr(agent, "sovereign_id", None) or agent.id,` | `sovereign_id=agent.id,` | `test_a_reply_to_a_notice_is_checked_against_its_thread` (`own-by-the-other-id`) |
| M34 | `src/probos/proactive.py` | `sovereign_id=getattr(agent, "sovereign_id", None) or agent.id,` | `sovereign_id=agent.id,` | `test_a_reply_block_of_a_proactive_think_is_checked` (`own-memory-answer`) |
| control | `src/probos/knowledge/claim_currency.py` | `#: AD-1458 (#2316): the effect under which a reply in the Ward Room is counted.` | `#: AD-1458 (#2316): the name under which a reply is counted.` | `none` |

Thirty-four mutants and the control; no two have the same Old text in the same file (M33 and M34 have one text, each in its own file). Some share a line (M1 and M2), which is why each is applied alone. The Red column is a reading, and names what was found, not all that could go red: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the ten source files of the table and of T-1's file. The place of `context_read_now` before the gather has no mutant of one line; `test_a_reply_block_of_a_proactive_think_is_checked` holds it by its 45 seconds. S-4.2, S-11.2, S-11.3 and S-12.1 are words only, and S-3 is a delegation that each case of the chain runs through.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the reply paths | `test_ad1458_reply_check`, `test_ad1302_s1_claim_currency`, `test_ad654a_async_dispatch`, `test_bf237_pipeline_post_budget`, `test_bf238_post_budget_telemetry`, `test_ad493_novelty_gate`, `test_ad492_cognitive_correlation_ids`, `test_bf934_s2_secondary_gates`, `test_ad1347_s2_chain_tags`, `test_ad1347_s3_execution`, `test_ad1443_reply_source_and_edit_history`, `test_ad1360_s1_cycle_trace`, `test_ad1360_s2a_producers`, `test_ad1360_s2b_entry_chains`, `test_cognitive_agent`, `test_bf1020_s2_whole_post_lookup`, `test_ad1379_s1_a_skill_says_whether_it_was_exercised`, `test_stream_merge` |
| G2 the router and the Ward Room | `test_bf1020_s4_notification_replies`, `test_ad616_router_hot_path`, `test_bf190_bf191_route_evaluate`, `test_bf193_parallel_captain_dispatch`, `test_ad629_reply_gate`, `test_bf156_dm_delivery`, `test_bf157_mention_response`, `test_ad1393_s3a_shadow_attention_policy`, `test_ad1346_admission_shadow_routing`, `test_ad1343_agent_stop`, `test_ad1374_s3_ward_room_probes_carry_the_notice`, `test_bf1072_ward_room_cap_mentions_mode`, `test_bf234_ward_room_dispatch_dedup`, `test_bf198_router_proactive_dedup`, `test_ward_room_dms`, `test_ward_room_agents`, `test_ad614_dm_conversation_termination` |
| G3 the proactive loop and the journal | `test_ad1444_context_ages`, `test_ad1453_source_readings`, `test_bf1174_saved_read_position`, `test_ad1438_ward_room_read_shadow`, `test_ad1454_perception_receipts`, `test_cognitive_journal`, `test_ad1393_s1a_cycle_causes`, `test_ad1393_s1b_cycle_posts`, `test_ad1393_s2a_crew_attention_metrics`, `test_ad1393_s2b_crew_attention_conversation`, `test_ad1393_s3b_attention_replay_report`, `test_ad1393_s3c_shadow_atomic_write_and_run`, `test_bf1180_retention_counts_the_time_the_ship_ran` |
| G4 the setting and the startup | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1270e2g_crew_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers`, `test_ad1273_agent_rehydration`, `test_ad1270a_startup_receipts`, `test_ad1427_s2a_divergence_conflicts`, `test_ad1442_must_know_list` |
| G5 scans of the whole tree, and tests that read a changed file by path | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_egress_census`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1360_s2b_direct_producer_guard`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad680_public_runtime_api`, `test_ad1337_secret_masking`, `test_ad1448_store_trace_report`, `test_ad1256_store_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_ad1428_s2_credit_census`, `test_ad1427_s2b3_episode_citations` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

When AD-1457 is in the base, its own test file (`test_ad1457_turn_receipts`) is run with G2, by hand; it is not in the table because one of the two trees does not have it.

**What the search for the groups covers.** Grep over `tests/`, listing files. (1) By name: `claim_currency` (4 files: one in G1, two in G4, and the knowledge models' test, which holds AD-1302's setting alone); `ward_room_pipeline|WardRoomPostPipeline` (16 files: 15 in G1 to G3; the sender identity test of BF-874 is left to the broad gate because its file name has a letter group that this contract does not use); `_self_post_ward_room_response\(` (1 file, G1). (2) By path or source text, for the changed modules: 76 files, most of which name one of them in a docstring or a patch target. G2 to G5 are a choice of those that read the source of a changed function, not the full set, and the broad gate runs the rest. (3) By the two settings that the new one resembles: 7 files, all in G1, G3 or G4.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the two of section 3 is out of date, or one of the two after its own command ran, stop and say which.

**Reviewer's checklist (properties to verify).** (a) With the setting off, no monitor is made for replies, nothing is read, noted or written, and an intent, a prompt, a reply and the key of a kept decision are what they were. (b) With it on, an intent, a prompt and a reply are still the same; the one thing added to the path of a checked reply is at most one read and one write before the attempt to post it. (c) No Exception of the check reaches the code that posts; a cancellation does. (d) The time is taken before the thread or the context is read, in both paths. (e) A reply without a known time is `unknown`, and not on time. (f) A time that belongs to another reply is not taken: both paths set the variable, also to None. (g) The list of remembered notices is bounded. (h) AD-1302's own check has the same dispositions, messages and levels as before, and its ledger is held only with its own setting. (i) The row holds no text, no name and no id of a thread. (j) The receipts and the report of #2311 do not select the row; the table's retention and its one row cap are shared, and the three routes say so. (k) The monitor is on the runtime before the loop starts and before the router is made. (l) No text says that the crew is told anything, or that a late reply is wrong. (m) A post under either id of the agent is not newer, in both paths. (n) No text says that every reply is checked, that a counted reply was posted, or that no row exists after a failed write.

## 8. Pull request paragraph

> **Two kinds of Ward Room reply can now be checked for newer posts just before they are posted, and the count is kept.** A thread can get new posts while a crew member thinks, and the ship did not know how often that happens. With the new setting `ward_room.reply_check: count`, the claim currency monitor of AD-1302 counts, directly before the attempt to post a reply, how many posts of others the thread got since the reply's context was read, and how long that was. `GET /api/journal/reply-checks` sums it: checked replies, late ones, their share, and the seconds.
>
> It is a shadow: no reply, no prompt and no kept decision changes, with the setting on or off. It is off by default. The cost is at most one read and one write for each checked reply. Checked are the answer to a notice, and a reply block (of a proactive think, or inside such an answer).
>
> **Not checked:** other posts in a thread, among them an answer on the Captain's direct message page, the answer to a memory query and an argument in a deliberation; and the Captain's chat with an agent and the group chat. **Counted although it may not be posted:** a reply that the Ward Room refuses after the check. **Not counted:** replies that repeat an earlier post. A late reply is not always a wrong one.
>
> The rows are in the journal's `ward_room_reads` table and share its row cap with the read counts and the receipts: at the cap the oldest of any kind go first. The three routes that read the table say so.
>
> AD-1458, the first half of slice A2b of #2316, which stays open: telling the agent is the next slice, and this count says what it would cost. Refs #2316.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Progress: the first half of slice A2b is merged** by pull request [number], merge commit [commit] (AD-1458). This issue stays open.
>
> - **Point 5, "one check before replying": built, in shadow.** It is AD-1302's monitor with a second kind of claim, and no second checker. It checks two kinds of reply, the answer to a notice and a reply block. Directly before the attempt to post one, it counts the posts of others that came into the thread since the reply's context was read. It changes no reply and holds none back.
> - **Point 8, "how long the thinking took": measured, not yet said.** The time from the read of the context to the check is kept with the count. The sentence to the agent ("you took 40 seconds, and three posts arrived") is the next slice.
> - **"Replies that repeat or miss a newer post fall, measured before and after": the first count can now be taken.** It counts checked replies that missed a newer post. Replies that repeat one are not counted. Nothing can fall before the next slice is on.
> - **"Each change is behind a flag and byte-identical when off": met for this slice.** A test compares the notices with the check on and off.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Why it is split.** To tell the agent helps only if it may then change its answer. That is a second model call for each late reply, and care for what the first answer has already done. The share of late replies says what that costs, so it is read first.
>
> **Limits.** Only the two kinds named above are checked. Other posts are not, among them an answer on the Captain's direct message page, the answer to a memory query and an argument in a deliberation. The unit is one thread. The count is of attempts to post: a reply that the Ward Room then refuses is in it. A post that lands while the context is read counts as newer. What an agent looked up itself while it thought is not known. Two crew members who answer the same post are late for each other, and that is not always wrong. A notice from before a restart, or one that the router did not make (a due drill), is `unknown`. The rows share the journal's row cap with the read counts and the receipts, and at the cap the oldest of any kind go first.
>
> **What is left:** A2c (tell the agent, and let it look at its draft once), B1 (tool readings with their time, and a second read before an action), B2 (the five qualities; sent apart from seen), and the live check.
>
> **For the Captain: one setting, and it is worth turning on soon, because the count needs days.** `ward_room.reply_check: count` in `config/system.yaml`, then a restart. Nothing changes in how the crew behave or what they are told. After some days open `GET /api/journal/reply-checks?hours=168`: `replies` (checked just before the attempt to post; a few may then have been refused), `stale` (a newer post was there), `stale_share`, and for each outcome the mean and the longest seconds. Your own direct message page in the Ward Room is not in it: its answers are posted by the page and not checked. Please note `stale_share` and `replies`: that is the count "before". The count "after" is the same request, over as many hours, once A2c is on. The journal keeps the rows for its usual retention and under its row cap, so note the numbers and do not rely on finding them later.

The orchestrator then writes the remaining slices (A2c, B1, B2) at the top of #2316. There is no section 9a: I recorded no findings for #2333.

## 10. Acceptance criteria

- [ ] **Point 5, in shadow:** the two paths of section 2.3 are checked directly before the attempt to post, and a post under either id of the agent is not newer (T-1: `test_a_reply_to_a_notice_is_checked_against_its_thread`, `test_a_reply_block_of_a_proactive_think_is_checked`), by the one monitor (T-1: `test_the_monitor_of_the_records_is_the_one_that_checks_replies`).
- [ ] **Point 8, the measure:** the seconds are kept and summed (T-1: `test_the_route_says_the_share_and_the_seconds`). The sentence to the agent is not built, and no text says otherwise.
- [ ] **Off by default, and nothing changes when off** (T-1: `test_the_setting_is_off_by_default_and_takes_two_words`, `test_off_nothing_is_read_noted_or_written`, `test_the_notice_is_the_same_with_the_check_on_and_off`).
- [ ] The check can neither stop nor change a reply, and a cancellation goes through (T-1: `test_a_failure_of_the_check_leaves_the_reply_alone`, `test_a_cancelled_reply_is_not_posted_and_not_counted`).
- [ ] AD-1302's own shadow is unchanged (`tests/test_ad1302_s1_claim_currency.py`, unedited; T-1: `test_a_monitor_of_replies_alone_holds_no_record_claims`).
- [ ] The receipts and the #2311 counter select no reply row (T-1: `test_the_check_is_in_no_other_report`). They share the table's row cap with the reply rows, and the docstrings of the three routes say that the oldest rows of any kind go first at the cap.
- [ ] No text of this change says that each reply is checked, that a counted reply was posted, or that there is no row after a failed write.
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows 19 paths: this contract, twelve under `src/`, two under `docs/`, four under `tests/`. `config/system.yaml` is not among them.
- [ ] The two generated documents hold what section 3 names and nothing else new, and the trace report is unchanged.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2316 stays open, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 46 SEARCH/REPLACE blocks: 44 edit blocks and 2 trackers (Q-GK1, Q-GK2). The edit blocks: 41 in `src/` (S-1 eleven, S-2 one, S-3 one, S-4 four, S-5 eight, S-6 two, S-7 two, S-8 four, S-9 three, S-10 one, S-11 three, S-12 one), none in `docs/`, 3 in `tests/` (T-2, T-3, T-4). One new file beside this contract (T-1), which the script's verdict does not count as an edit block.

- **Paths:** 19 in C1, four in C2, 23 in all. C1 is this contract; `src/probos/knowledge/claim_currency.py`, `src/probos/ward_room/threads.py`, `src/probos/ward_room/service.py`, `src/probos/cognitive/journal.py`, `src/probos/ward_room_router.py`, `src/probos/cognitive/cognitive_agent.py`, `src/probos/ward_room_pipeline.py`, `src/probos/proactive.py`, `src/probos/startup/finalize.py`, `src/probos/config_models/crew.py`, `src/probos/routers/journal.py`, `src/probos/runtime.py`; `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`; `tests/test_ad1458_reply_check.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_ad1270e2g_crew_models.py`.
- **Generated:** 2 in C1, each by its command of section 3 in this order: `docs/development/config-reference.md` (`PY scripts/gen_config_reference.py`), `docs/development/config-facade-baseline.yaml` (`PY scripts/check_config_facade.py --update-baseline`). The profiles manifest, the store baseline and `docs/development/store-trace-report.md` do not change. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders: 2, one in each tracker block.
- **Tests:** T-1 19 functions, 27 cases (27 red, 0 green on the base); three existing test files change, by one block each; slow 0.
- **Mutants:** 34 (M1 to M34; each Old text is one line or a part of one, and stands once in its file), control 1.
- **Focused groups:** 6 (G1 to G6), with 18, 17, 13, 12, 22 and 1 files.
- **Items for #2333:** 0.

**Batching:** it goes on top of the last of AD-1455, AD-1456 and AD-1457 that is ready, and can share a gate with the next slice of #2325 or have its own. It shares with that stack `cognitive_agent.py`, `journal.py`, `ward_room_router.py`, `finalize.py`, `routers/journal.py`, `runtime.py`, the trackers and the ledger pair; its blocks stand on text that is the same in both trees. If another item adds a setting first, T-2's two numbers need the next one.

## 11. What this does not change

What a reply says, and whether it is posted; what a notice or a proactive think is shown; each prompt; the key of a kept decision; the gates before a post; who answers, and when; AD-1302's check of records and its setting; the readings and ages of AD-1444 and AD-1453; what the receipts of AD-1454 and AD-1457 and the counter of #2311 hold, and which rows their reports select; the schema of the journal and of the Ward Room; the rules of retention (the reply rows come under them and share the row cap, section 2.5); the erase; the event log; trust; the screens; `config/system.yaml`; the order of the stop; the Captain's chat, the group chat, new threads and `[DM]` sends; the posts that section 2.3 names as not checked.

## 12. License posture

No new dependency, no copied code. The papers and projects in section 15 are design references. Nothing here belongs to the commercial repository.

## 13. Verified Against Codebase (2027-01-01)

Two trees, read with Read and Grep: **A** = commit `c03d994a98356762b06441008c125ad13f2ea015`, tree `ac37b54555436c2e9354291c7f33fb778da431a5` (`G:\tmp\bld-ad1456g`); **B** = commit `7338dca054e2e1a6bd81e90f7d95a24afdfafbfb`, tree `cb1c66d1b2c64993ddc7daa7057bc542594da065` (`G:\tmp\bld-ad1457c`). Main under both is `a175c1725f198ac4d2a39538e5cbf38419ba8d86`, tree `4fad2e0fd06218b7b0f421ac6499281cd92b3d41`. Lines are of A.

| Claim | File | Search | Found |
|---|---|---|---|
| The monitor, its scope and its one tool check | `src/probos/knowledge/claim_currency.py` | read whole | 345 lines, the same in A and B |
| Four files that this slice changes do not differ between A and B: the pipeline, the loop, `knowledge/` and `ward_room/` | (git) | `git diff --stat` of the two commits over the four paths | empty |
| A notice's reply has one way out | `src/probos/cognitive/cognitive_agent.py` | `_self_post_ward_room_response\(` in `src/` and `tests/` | the method, one call at the end of the lifecycle, two calls in tests |
| The pipeline posts once | `src/probos/ward_room_pipeline.py` | `_ward_room\.create_post\(` | `:387` |
| The proactive reply posts in one `try`, with a second call for a refused source | `src/probos/proactive.py` | `if source and origin is None` | `:4623`, the calls at `:4626` and `:4639` |
| The gather has one call | the same | `self\._gather_context\(agent, trust_score\)` | `:1628` |
| The block that carries out replies is in the cycle's scope | the same | `with cycle_scope\(_cycle_id\)` | `:1873` (the other, `:1934`, posts a new thread) |
| The router reads the thread, then may wait, then makes the intents | `src/probos/ward_room_router.py` | `# --- Get channel info ---`, `eligible\.append\(` | `:524`, `:830` |
| The router's class default, parameter and field of the attention shadow | the same | `_attention_shadow` | `:94`, `:115`, `:132`, `:829` |
| The monitor is set to None and built in the start, for records alone | `src/probos/runtime.py` | `claim_currency` | `:563`, `:1289`, `:3563-3569` |
| The pipeline is given the runtime | the same | `WardRoomPostPipeline\(` | `:4054`, `runtime=self` |
| The shadow before the loop, and the loop's start | `src/probos/startup/finalize.py` | `_attention_shadow`, `await proactive_loop\.start\(\)` | `:4846`, `:4943`, `:6138` |
| The journal writes a receipt's row with its defaults, and says 0 when it could not | `src/probos/cognitive/journal.py` | `_RECEIPT_DEFAULTS`, `record_perception_receipts` | `:304`, `:815-838` |
| `source` is never NULL, so `source != 'reply'` keeps the older rows | the same | `ADD COLUMN source` | `:297`, `NOT NULL DEFAULT 'ward_room'` |
| The #2311 counter takes rows with a channel | the same | `channel_id != ''` | `:882` |
| The thread's index by time | `src/probos/ward_room/models.py` | `idx_posts_thread_created` | on `posts(thread_id, created_at)` |
| The pattern of the count | `src/probos/ward_room/threads.py` | `async def count_posts_by_author` | `:362`, and the service's `:394` |
| A mode setting of the same form | `src/probos/cognitive` and `config_models` | `ward_room_read_positions` | `Literal["off", "count", "saved"]` |
| 1950 fields today | `tests/test_ad1270e1_config_facade.py` | `1950` | `:1623-1624` |
| The module may import `probos.cycle_trace` | `src/probos/cycle_trace.py` | `^(from\|import) ` | the standard library alone; 23 files of `src/` import it, `ward_room/threads.py` among them |
| The layers allow it | `tests/test_layer_boundaries.py` | `LAYER_MAP` | `cycle_trace` is in no layer, and the router, the pipeline and the loop are in none that forbids `knowledge` |
| No test reads the text `cycle_scope(_cycle_id)` | `tests/` in B | `cycle_scope\(_cycle_id\)` | none |

**Round 2, read in the round-1 candidate (`G:\tmp\bld-ad1458a`); lines are of that tree:**

| Claim | File | Search | Found |
|---|---|---|---|
| An onboarded agent has a second id | `src/probos/agent_onboarding.py`, `src/probos/substrate/agent.py` | `sovereign_id` | `:471` (a crew member), `:490` (another agent); the default `""` at `:49` |
| The gather answers a memory query under it | `src/probos/proactive.py`, `src/probos/cognitive/social_memory.py` | `check_and_respond_to_queries`, `create_post\(` | `:2546-2547`; `:153-155`. No early return stands before it in `_gather_context` |
| Both checked paths post under the slot's id | `src/probos/proactive.py`, `src/probos/ward_room_pipeline.py` | `author_id=agent\.id` | `:4636`, `:4649`; `:395` |
| The Captain's page posts the answer itself | `ui/src/components/wardroom/WardRoomThreadDetail.tsx`, `src/probos/routers/wardroom.py` | `/posts` | `:158`, `:194-197`; `:331-361` |
| `create_post` can refuse after the check | `src/probos/ward_room/messages.py` | `raise ValueError` | `:177`, `:185`, `:187`, `:199` |
| The row cap counts all rows of the table | `src/probos/cognitive/journal.py` | `ward_room_reads` in `prune` | `:603-616` |
| The defaults of the retention | `src/probos/config_models/emergence.py` | `retention_days`, `max_rows` | `:381-382`: 14 days that the ship ran, 500,000 rows |
| A failed COMMIT is not undone | `src/probos/cognitive/journal.py` | `record_ward_room_reads`; `rollback` | `:828-834`; none |
| A notice of a new thread shows the replies that are there | `src/probos/ward_room_router.py` | `thread_detail = await` | `:637`, `:648-674` |
| The cause has a thread for a notice and a game's move, and none for a proactive think | `src/probos/cognitive/cycle_cause.py` | `thread = ` | `:111`, `:113`, `:131` |
| A post that was made has its thread beside its cycle | `src/probos/cognitive/cycle_posts.py` | `thread_id=` | `:104` |
| The Ward Room is opened before the runtime has it | `src/probos/startup/communication.py`, `src/probos/runtime.py` | `ward_room\.start\(`, `self\.ward_room = ` | `:601`; `:3503`, before `finalize_startup` at `:3927` |
| The router is one of two that make a real notice | `src/probos/` | `intent="ward_room_notification"` | the router `:831`; the due drill, `drill_due_checker.py:340`; and a benchmark's probe |

**A name that is kept although the contract's word rule would exclude it:** the method of `CallsignRegistry` that T-1 calls once to find Tucker's department.

**Not verified:** nothing was run or imported. That no import cycle comes from the pipeline's new import rests on reading: `cognitive_agent.py` imports the same module at its top.

## 14. Absence Verified (2027-01-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No check for newer posts exists, under these names | Grep `reply_check\|count_newer_posts\|CURRENT_CONTEXT_READ\|context_read\|reply-checks` over `src/`, `tests/`, `scripts/`, `docs/`, `config/` of B | 3 test files, each with `context_read` once inside a longer name | yes |
| No other path posts a reply that follows a think on a context read before it, in the same cycle | Grep `\bcreate_post\(` over `src/probos` of the round-1 candidate, each caller read for its author | **Checked:** `ward_room_pipeline.py:393`, `proactive.py:4634` and `:4647`. **A crew member's words, not checked:** `routers/wardroom.py:356` (the Captain's page), `social_memory.py:153` (a memory query), `deliberation/protocol.py:175` (an argument). **A game's board:** `proactive.py:4181`, `ward_room_router.py:1041`, `dm/reply_pipeline.py:848`, `routers/recreation.py:121`. **The system or the Captain:** `agent_work_runner.py:814`, `deliberation/protocol.py:231`, `ward_room_router.py:341`, `:361`, `:1468`, and by intent `commands_alert.py:203`, whose arguments are not those of `create_post`, so it posts nothing | yes; that other posts carry a crew member's words is said in section 2.3 |
| No user of the contract's number | `git log --all --oneline --grep=AD-1458`; Glob `prompts/ad-1458*`; `scripts/ad_ceiling.py` | none; none; ceiling AD-1457 | yes |
| No issue asks for the same | `gh issue list --state all --search` with `newer post before reply check` and with `claim currency reply` | #2316 and its epic #2310; #1355 is AD-1302 itself. The others found are about other things, by their titles | yes |
| No module is new, so no store registry entry is needed | the blocks of section 3 | one new file, a test | yes |
| No other reader of `ward_room_reads` | Grep `ward_room_reads\b` over `src/probos` of the round-1 candidate | the two SELECTs of S-4.3 and of the counter, the new one, the prune and its count, all in `cognitive/journal.py`; elsewhere docstrings, settings, the store declaration and callers of the writer | yes |

## 15. Prior Art and Blind Spots

**In this repository.** AD-1302 (`classify`, the shadow first) is the base. AD-1438 is the model for a count that stays apart from the prompts. AD-1453 notes when each source was read, and only with ages on; the check needs one time for the whole gather, with its own setting, so it takes its own.

**Outside.** Two searches on 2027-01-01, read as summaries of their results and not in full:

- [Stale Does Not Mean Unsafe](https://arxiv.org/pdf/2609.29522) asks what a guard should check before an agent's action goes out, and keeps apart changes that spoil the plan and changes that do not. **Adopted:** count first, and do not call a late reply wrong.
- [CoAgent](https://arxiv.org/pdf/2606.15376) lets the model decide whether a conflict breaks its plan and repairs the part that it touches, because to start over is dear for an agent. **For A2c:** show the draft and the newer posts once, and do not think again from the start.
- [Proactive AI: From Turns to Replannable Dialogue Timelines](https://arxiv.org/pdf/2610.05159) looks at a planned message again before it goes out. **For A2c.**
- [An adaptive pair for text chat](https://arxiv.org/pdf/2502.18201) empties its queue and writes anew when something arrives. **Rejected:** in a busy thread nobody would finish an answer.
- Ambion, which the issue names, hands a stale post back to its author. **For A2c.**

The list in `docs/research/reference-projects.md` was not gone through: considered, deferred.

**Blind spots that the issue does not name.** (1) Crew members who answer the same post at the same time are late for each other; the share will hold that, and A2c has to decide if it is a reason to look again. (2) An action inside the first answer (a move, a message) is carried out before the check; to think again could do it twice. (3) A time in the prompt defeats the cache of decisions; A2c may put one there only after a late reply was found. (4) A notice waits in a queue, so the seconds are not the model's alone.
