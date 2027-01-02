# AD-1459: a receipt names what the agent added, and equal views have equal labels

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02 (repair round 2, after the whole review of the first candidate)
**What round 2 changed:** F1: the label of a proactive source is made only while receipts are on (S-3.2 to S-3.4, S-7.9, S-7.11 to S-7.13), so the ages of AD-1444 alone note the readings that they noted before. F2: a receipt column that another start added first counts as added (S-5.7). T-1 has a test for each, and section 6 has M5 and M38 to M40. Section 2.5 now says what is still done while receipts are off.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02 (repair round 3, after the delta review of round 2)
**What round 3 changed:** F3: a failed reading has no label, also when ids come with it (section 2.2, point 4; S-3.2 to S-3.4; the case `failed-read` of T-1; M5 and M41). F4: 500,000 rows is what a prune aims at and no limit on the table; section 2.5 has the full statement.
**Status:** drafted by reading. I ran no test and imported nothing: expected results, line numbers and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2325 (part of the epic #2310). **This change ends it:** it is slice S3, the last (section 2.1).
**Dependencies:** AD-1454 and AD-1457 must be under it. AD-1458 may be under it: no block needs it, and each SEARCH text stands once with it and without it (section 13 names both trees). **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid, a line of AD-1457's tree.
**Number:** AD-1459, from `scripts/ad_ceiling.py` (ceiling AD-1458, run by the orchestrator at 00:35Z). No other `prompts/ad-1459-*.md` exists in this worktree.
**Kind:** one slice. One new source module, eleven changed ones, two generated documents, one new test file, two changed test files. One new column. No new setting, table, route, read or model call. **Size:** 70 edit blocks, 2 tracker blocks, 2 new files (the test file has 19 test functions, 34 cases).

Design: holds: what the two open lines of #2325 need is in hand where the receipt is made. The ids of the shown items are known at each cut, and the agent's own additions pass two points of one method (`_run_cognitive_lifecycle`), so the slice adds no read and no second write.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

With AD-1454 and AD-1457 a think leaves a receipt: each source that it was given, when that was read, how much was shown and left out. Three things are missing.

- **Nobody can tell whether two agents saw the same thing.** A receipt says "5 posts shown". Two receipts that say so can be about the same five posts or about ten different ones. The issue asks for equal marks on equal views.
- **What an agent adds itself is not named.** Recalled memories, its orders, notices of its standing interests, look-ups in the records, and what some agents read for themselves go into the same prompt. The receipt is silent about them, so it cannot explain an answer that came from a memory.
- **Some texts say that a write that failed left no row.** That is not always so (R3 of AD-1457's section 9a).

## 2. Decisions

### 2.1 What S3 is, and why it ends the issue

"Done when" lines: (1) every think writes a receipt, off by default and unchanged when off; (2) a receipt names each source, its position and what was left out; (3) the #2311 count from receipts alone; (4) equal views have equal fingerprints, and a new post changes one; (5) erasing an item leaves nothing of it in a receipt.

| Slice | Meets |
|---|---|
| S1 (AD-1454) and S2 (AD-1457), before this | 1, with the edges that AD-1457 names; 3; 2 and 5 for the sources that come with a think |
| **S3, this one** | **4; 2 for what the agent adds (section 2.3); 5 for the new rows and the new column.** 1 and 3 stay as they are. It also follows one cycle from its receipt to its cause, its model call and its post, which is the timeline that the issue asks for |

It is one review and one gate: one column, one small module, and one test file.

**What it leaves, and why that is not this issue.** A label is no proof that nothing was altered: that needs the chained log of AD-1365, which the epic #2310 owns, and no line of #2325 asks for it. A receipt says what was handed to the agent and not what it used. The screens are #2318.

### 2.2 The label (this is the full statement; other texts refer to it)

1. **What it is.** For one source of one think: 16 hex digits of a SHA-256 over the sorted ids of the items that were shown. Same items, same label, for each agent and at each time. It is made by `items_label` in `src/probos/cognitive/view_note.py` and stored in the new column `label`.
2. **The fingerprint of a view is the set of labels in its receipt, source by source.** That is design line 6 of the issue. One number over all sources is rejected: nearly each think finds other newest events in the log, so that number would differ nearly always and would not say where.
3. **Where there is one:** the Ward Room, the alerts and the events of a proactive think; the thread of a notice (its opening and the replies that are shown); the history of a group chat. It is made only while receipts are on.
4. **Where there is none (null):** a think without an answer, which was shown nothing; a source whose read failed, also when a caller gives ids with it; an item without an id; a list whose sender gives no ids, which is the chat on an agent's page and in the shell, because the browser sends words and roles alone; a `request`; the rows of section 2.3; the rows of single channels.
5. **What it does not say.** An item that is edited in place keeps its id, so the label stays. An empty list has the label of an empty list. It is a label and no proof. Someone who holds the ids can test them against it; nobody can read an id out of it.

**A correction to the plan.** AD-1457 planned "the newest item of each source". That is not enough: a view that lost its older post has the same newest item and is another view. The ids of all shown items are in the same place, so the label takes them all.

### 2.3 What the agent adds (this is the full statement; other texts refer to it)

A receipt gets one more row for each of these sources that gave something. A source that gave nothing has no row.

| `source` | `items` counts | Think |
|---|---|---|
| `memories` | recalled memories, those of peers included | each kind |
| `lookups` | the answer from the ship's records or graph, and the excerpt of another chat: 0 to 2 | each kind but a proactive one |
| `own` | 1 when the agent's own `perceive` put in a text, a list or a table, or changed the context | each kind |
| `orders` | active orders for the agent | proactive |
| `notices` | notices of its standing interests | proactive |

- `shown` is the same number, or 0 without an answer. `left_out` is 0 and `at_limit` is null: nobody counted what was not recalled.
- `read_up_to` is the time just before the agent began: these sources were read then or later.
- `channel_id` is empty, so the report of #2311 does not take these rows.
- The count is taken where the lists are handed to the model call. It does not say that the model used them, nor that a prompt printed each in full.

**Not named, on purpose:** what is the same kind of text in each prompt (standing orders, character, skills, the state of the ship and of the agent), a procedure that is replayed, what other agents answered to a question for memories, and what a tool returns while the think runs, which the tool trace has.

**How the count gets to the receipt.** A context variable (`src/probos/cognitive/added_sources.py`) holds one small record for the think that runs. The proactive loop opens it around its gather and around the agent's turn; each other cycle opens its own where it binds its id. With receipts off there is no record and no count is kept (section 2.5). A cycle inside another cycle opens its own, or none.

### 2.4 What a failed write is (this is the full statement; other texts refer to it)

The writers of the cognitive journal do an INSERT and then a commit on one shared connection, and none of them rolls back (search in section 14). So a write that fails **was not confirmed**: it is logged, the think goes on, and its rows may be there all the same, because the commit of another writer can keep them. In the code the full statement is the docstring of `src/probos/cognitive/perception_receipts.py`. The places that R3 names now say "not confirmed" or refer to it (S-4.3, S-4.8, S-4.10, S-4.13, S-4.14, S-5.4, S-6.2, S-10.2, S-11.2); one error text of the same words in `ward_room_read_shadow.py` goes with them.

### 2.5 What it costs

No read, no model call and no second statement: the added rows go into the one INSERT of the receipt. A proactive receipt had 3 rows and can have 7; another had 1 and can have 4. There is no row for each key of the context, which would be 12 and more, because of what follows.

**How many rows stay (this is the full statement; other texts refer to it).** With the default settings the journal is pruned about once an hour. For this table a prune removes the rows that are older than 14 days of the ship's running time, then counts the rows, then removes the oldest ones beyond 500,000. That number is a target of the prune and no limit on the table: the prune works with the count that it took, so rows that are written after the count come on top, while the prune still runs as well as between two prunes. The counts of #2311 and the reply checks of AD-1458 are in the same table and under the same target. As an example, not a measurement: 15 agents with 288 proactive thinks a day and 7 rows each make about 423,000 rows in 14 days, before the rows of channels and of other thinks. A fleet that writes more than the target in that time loses its oldest rows first, those counts and checks among them, and sooner than before.

**Off is not zero work.** With receipts off the scopes are still entered, the helpers are called and return at once, a few `len(...)` run, and the group chat builds its slice. But no record is opened, no count is kept, no label is made and nothing is written, also while the ages of AD-1444 are on.

### 2.6 Rejected, each heavier than the issue needs

- A stored digest of the whole view: 2.2, point 2.
- A head hash read from a chained log: no such read is there for the Ward Room, and a time of reading is no head.
- A hash of the texts: an erase would leave something of the text behind.
- A parameter of `_run_cognitive_lifecycle` for the record: tests replace that method by one with three parameters.
- Counts read out of the finished prompt.
- A second setting.

## 3. Implementation

In the commands, `PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-12, T-1 to T-3 and the two generated documents, subject `AD-1459: a receipt names what the agent added, and equal views have equal labels (#2325)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2325.`

**Generated documents of C1, each once, in this order, after the blocks are applied and the new files are staged; then stage both:**

1. `PY scripts/gen_config_reference.py`. Expected: the changed text of `perception_receipts_enabled`, and no new row.
2. `PY scripts/check_config_facade.py --update-baseline`. Expected: digests only.

**No store document changes:** the new ALTER statement is one more entry of a tuple that is already run, and `scripts/check_store_traces.py` does not look at ALTER TABLE. `PY scripts/check_store_traces.py --check` must pass without a new report.

**Text that AD-1458 and this contract both touch.** Same files, other lines; the blocks do not overlap.

| File | AD-1458 | Here |
|---|---|---|
| `src/probos/cognitive/journal.py` | a constant after `_RECEIPT_DEFAULTS`, the WHERE line and a docstring of `get_perception_rows`, new methods | the comment and the tuple above it, the loop that adds the columns, the SELECT list, two docstrings and a log line |
| `src/probos/cognitive/cognitive_agent.py` | an import, `_self_post_ward_room_response` | an import, the next method, two lines of the lifecycle |
| `src/probos/proactive.py` | an import, the two lines directly above the gather, the reply block | S-7 |
| `src/probos/ward_room_router.py` | an import two lines below ours, the constructor, the call and a signature | the import and the note |
| `src/probos/routers/journal.py` | another docstring, the last lines of this one, a new route | the two middle paragraphs |
| `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`, both trackers, the ledger pair | each | each: generate again on the final base |

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; an import cycle; a change in a generated document that this section does not name.

### S-1: new file `src/probos/cognitive/added_sources.py`

```python
"""AD-1459 (#2325): how much an agent added itself to what came with its think, for the receipt of that think.

Memories, look-ups, orders, notices of standing interests and what an agent's own ``perceive`` read go into the same
prompt as the posts and the thread, and only the code that adds them knows how many there are. ``AddedSources`` is the
record of one think. It is held in a context variable, because the lifecycle that adds them has no parameter for it. The
proactive loop opens it (``noting_added``) around its gather and the agent's turn, and each other cycle opens its own.
While receipts are off there is no record, and no count is kept.

It holds counts and one time. ``perception_receipts`` makes a row of each count that is not 0.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Final, Literal

AddedSource = Literal["memories", "lookups", "own", "orders", "notices"]

#: What ``CognitiveAgent.perceive`` makes of an intent. Another key comes from the agent's own ``perceive``.
BASE_KEYS: Final = frozenset({
    "intent", "params", "context", "intent_id", "correlation_id", "thread_id", "ttl_seconds", "created_at",
})
#: Where the recall puts what it found in the ship's records or its graph, and in another chat.
LOOKUP_KEYS: Final = ("_oracle_context", "_transcript_grounding")


@dataclass(frozen=True, slots=True)
class AddedSources:
    """What was added to one think. ``began_at`` is a time before the first of these sources was read."""

    began_at: float
    counts: dict[AddedSource, int] = field(default_factory=dict)


_ADDED: ContextVar[AddedSources | None] = ContextVar("probos_added_sources", default=None)


def current_added() -> AddedSources | None:
    """The record of the think that runs here, or None."""
    return _ADDED.get()


@contextmanager
def noting_added(added: AddedSources | None) -> Iterator[None]:
    """Count into ``added`` inside this block; with None, count nothing. The record from before is put back after it."""
    token = _ADDED.set(added)
    try:
        yield
    finally:
        _ADDED.reset(token)


def note_added(source: AddedSource, count: int) -> None:
    """Note how many items ``source`` gave. A think that is asked again notes them again, and the last count stands."""
    added = _ADDED.get()
    if added is not None:
        added.counts[source] = count


def note_perceived(observation: Mapping[str, Any], given_context: object) -> None:
    """Note whether the agent's own ``perceive`` put in a text, a list or a table, or changed the context."""
    if _ADDED.get() is None:
        return
    read = any(
        name not in BASE_KEYS and isinstance(value, (str, list, dict)) and bool(value)
        for name, value in observation.items()
    )
    note_added("own", int(read or observation.get("context") != given_context))


def note_recalled(observation: Mapping[str, Any]) -> None:
    """Note the memories and the look-ups that are handed to the decision."""
    if _ADDED.get() is None:
        return
    note_added("memories", len(observation.get("recent_memories") or ()))
    note_added("lookups", sum(1 for name in LOOKUP_KEYS if observation.get(name)))
```

### S-2: `src/probos/cognitive/view_note.py` (6 blocks)

S-2.1, `:1`.

SEARCH:
```python
"""AD-1457 (#2325): what the sender of a turn says about the view that it hands on: two counts, a time and a flag.
```
REPLACE:
```python
"""AD-1457 (#2325): what the sender of a turn says about the view that it hands on: counts, a time, a flag and a label.
```

S-2.2, `:5-7`.

SEARCH:
```python
note goes from the one to the other in the intent's parameters. It is there only while receipts are on, and it holds no
text and no id. ``CognitiveAgent.perceive`` takes it out of what the turn thinks about (``without_note``), so that no
```
REPLACE:
```python
note goes from the one to the other in the intent's parameters. It is there only while receipts are on, and it holds no
text and no id. AD-1459: where the sender has the ids of what it shows, their label goes along (``items_label``).
``CognitiveAgent.perceive`` takes the note out of what the turn thinks about (``without_note``), so that no
```

S-2.3, `:12-14`.

SEARCH:
```python
import math
from dataclasses import asdict, dataclass
from typing import Any, Final
```
REPLACE:
```python
import hashlib
import math
import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Any, Final
```

S-2.4, `:17`.

SEARCH:
```python
VIEW_NOTE_PARAM: Final = "_view_note"
```
REPLACE:
```python
VIEW_NOTE_PARAM: Final = "_view_note"
#: AD-1459: what a label looks like. A note with another value for it is not taken, so no text enters a receipt that way.
_LABEL: Final = re.compile(r"[0-9a-f]{16}")


def items_label(ids: Iterable[object]) -> str | None:
    """AD-1459 (#2325): a label for the items that were shown of one source: the same items have the same label.

    It is made of the ids alone, in any order, and holds none of them. An item that is edited in place keeps its id, so
    the label stays. None when an item has no id. It is a label and no proof.
    """
    names = sorted("" if item is None else str(item) for item in ids)
    if "" in names:
        return None
    return hashlib.sha256("\n".join(names).encode("utf-8", "surrogatepass")).hexdigest()[:16]
```

S-2.5, `:27-29`.

SEARCH:
```python
    at_limit: bool | None

    def as_param(self) -> dict[str, Any]:
```
REPLACE:
```python
    at_limit: bool | None
    label: str | None = None  # AD-1459: of the items that are shown; None when the sender has no ids

    def as_param(self) -> dict[str, Any]:
```

S-2.6, `:47`.

SEARCH:
```python
        return cls(shown, left_out, read_at, at_limit)
```
REPLACE:
```python
        label = raw.get("label")
        if label is not None and (type(label) is not str or _LABEL.fullmatch(label) is None):
            return None
        return cls(shown, left_out, read_at, at_limit, label)
```

### S-3: `src/probos/cognitive/context_ages.py` (4 blocks)

S-3.1, `:25`.

SEARCH:
```python
from probos.substrate.vessel_clock import VesselClock, active_age
```
REPLACE:
```python
from probos.cognitive.view_note import items_label
from probos.substrate.vessel_clock import VesselClock, active_age
```

S-3.2, `:122-124`.

SEARCH:
```python
    read_at: float
    failed: bool
    read_up_to: float | None
```
REPLACE:
```python
    read_at: float
    failed: bool
    read_up_to: float | None
    label: str | None = None  # AD-1459: of the items that the gather took (``items_label``); None if failed or no ids
```

S-3.3, `:137-139`.

SEARCH:
```python
        self, context: dict[str, Any], agent_id: str, source: ContextSource, read_at: float, *, failed: bool,
    ) -> None:
        """Put one reading into the context and, when it failed, how old the agent's last one is."""
```
REPLACE:
```python
        self, context: dict[str, Any], agent_id: str, source: ContextSource, read_at: float, *, failed: bool,
        ids: Iterable[object] | None = None,
    ) -> None:
        """Put one reading into the context and, when it failed, how old the agent's last one is.

        AD-1459: ``ids`` are those of the items that the gather took of the source, or None while receipts are off.
        Without ids there is no label. A reading that failed has none either, whatever ``ids`` holds.
        """
```

S-3.4, `:141`.

SEARCH:
```python
        context.setdefault(READINGS_KEY, {})[source] = SourceReading(read_at, failed, up_to)
```
REPLACE:
```python
        label = None if failed or ids is None else items_label(ids)
        context.setdefault(READINGS_KEY, {})[source] = SourceReading(read_at, failed, up_to, label)
```

### S-4: `src/probos/cognitive/perception_receipts.py` (17 blocks)

S-4.1, `:8`.

SEARCH:
```python
A receipt holds ids, times, counts and flags, and no title, text or author, so that an erase has nothing to take from it.
```
REPLACE:
```python
A receipt holds ids (of the agent, a channel, the cycle), times, counts, flags and labels, and no title, text or author,
so that an erase has nothing to take from it.
```

S-4.2, `:12-14`.

SEARCH:
```python
AD-1457: each other think (the answer to a Ward Room notice, a direct message, a game's move) has one row, which
``record_turn`` writes where the agent's cycle ends. Its source is the ``thread`` or the ``history`` that came with it, or
``request`` when nothing did. What the agent adds itself (memories, orders, its own reads) is not named.
```
REPLACE:
```python
AD-1457: each other think (the answer to a Ward Room notice, a direct message, a game's move) has a row for what came with
it, which ``record_turn`` writes where the agent's cycle ends. Its source is the ``thread`` or the ``history``, or
``request`` when nothing came.

AD-1459: a receipt has one more row for each source that the agent added itself and that gave something: ``memories``,
``lookups``, ``own``, ``orders`` and ``notices`` (``added_sources``). They say how many and not which. ``label`` is equal
for two receipts that were shown the same items of a source (``items_label``), so the labels of a receipt, source by
source, are the fingerprint of the view.
```

S-4.3, `:18-19`. This is the full statement of section 2.4 in the code.

SEARCH:
```python
under way (``drain``) and then stops the journal. A write that fails leaves no receipt and is logged. The cause of the
think is a row of its own, written before and without regard to the writer: a missing receipt says nothing about it.
```
REPLACE:
```python
under way (``drain``) and then stops the journal. The cause of the think is a row of its own, written before and without
regard to the writer: a missing receipt says nothing about it.

A write that fails is a write that was not confirmed. It is logged and the think goes on. Its rows may be there all the
same: the writers of the journal share one connection and none of them rolls back, so the commit of another writer can
keep what this one could not commit.
```

S-4.4, `:30`.

SEARCH:
```python
from probos.cognitive.context_ages import ContextSource, SourceReading
```
REPLACE:
```python
from probos.cognitive.added_sources import AddedSources
from probos.cognitive.context_ages import ContextSource, SourceReading
```

S-4.5, `:74-76`.

SEARCH:
```python
        "left_out": waiting if answered else 0,
        "at_limit": at_limit,
    }
```
REPLACE:
```python
        "left_out": waiting if answered else 0,
        "at_limit": at_limit,
        "label": reading.label if answered else None,
    }
```

S-4.6, `:85`.

SEARCH:
```python
    """AD-1457: the columns of the one row of a think outside the proactive loop.
```
REPLACE:
```python
    """AD-1457: the columns of the row for what came with a think outside the proactive loop.
```

S-4.7, `:108-109`.

SEARCH:
```python
        "at_limit": None if note is None or note.at_limit is None else int(note.at_limit),
    }
```
REPLACE:
```python
        "at_limit": None if note is None or note.at_limit is None else int(note.at_limit),
        "label": note.label if note is not None and answered else None,
    }


def _added_values(added: AddedSources | None, *, answered: bool) -> list[dict[str, Any]]:
    """AD-1459: the columns of one row for each source that the agent added itself and that gave something."""
    if added is None:
        return []
    return [
        {"source": source, "read_up_to": added.began_at, "items": count, "shown": count if answered else 0}
        for source, count in added.counts.items() if count
    ]
```

S-4.8, `:116`.

SEARCH:
```python
        """Append the rows; returns how many were kept."""
```
REPLACE:
```python
        """Append the rows; returns how many were confirmed."""
```

S-4.9, `:136-139`.

SEARCH:
```python
        outcome: str,
        cycle_id: str,
    ) -> dict[str, Any]:
        """Write one row for each of ``readings`` (at least one); returns the columns that the think's rows share.
```
REPLACE:
```python
        outcome: str,
        cycle_id: str,
        added: AddedSources | None = None,
    ) -> dict[str, Any]:
        """Write one row for each of ``readings`` (at least one) and, in the same statement, for each source in ``added``
        (AD-1459); returns the columns that the think's rows share.
```

S-4.10, `:148-156`.

SEARCH:
```python
            rows = [
                read_row(
                    now, agent_id, "", outcome, **shared,
                    **_source_values(source, reading, context_parts, read, answered=answered),
                )
                for source, reading in readings.items()
            ]
            if await self._journal.record_perception_receipts(rows) != len(rows):
                raise RuntimeError("the journal did not keep the rows")
```
REPLACE:
```python
            values = [
                _source_values(source, reading, context_parts, read, answered=answered)
                for source, reading in readings.items()
            ]
            values += _added_values(added, answered=answered)
            rows = [read_row(now, agent_id, "", outcome, **shared, **columns) for columns in values]
            if await self._journal.record_perception_receipts(rows) != len(rows):
                raise RuntimeError("the journal did not confirm the rows")
```

S-4.11, `:168-171`.

SEARCH:
```python
        started_at: float,
        result: IntentResult | None,
    ) -> None:
        """AD-1457 (#2325): write the one row of a cycle that ended; a proactive think is left to ``record``.
```
REPLACE:
```python
        started_at: float,
        result: IntentResult | None,
        added: AddedSources | None = None,
    ) -> None:
        """AD-1457 (#2325): write the receipt of a cycle that ended: what came with it and what it ``added`` (AD-1459).
        A proactive think is left to ``record``.
```

S-4.12, `:179`.

SEARCH:
```python
        write = self._write_turn(agent_id, cause, params, cycle_id, started_at, answered)
```
REPLACE:
```python
        write = self._write_turn(agent_id, cause, params, cycle_id, started_at, answered, added)
```

S-4.13, `:197-205`.

SEARCH:
```python
        self, agent_id: str, cause: CycleCause, params: object, cycle_id: str, started_at: float, answered: bool,
    ) -> None:
        try:
            row = read_row(
                self._clock(), agent_id, "", READ_THOUGHT if answered else READ_FAILED, cycle_id=cycle_id,
                read_at=started_at, **_turn_values(cause, params, answered=answered),
            )
            if await self._journal.record_perception_receipts([row]) != 1:
                raise RuntimeError("the journal did not keep the row")
```
REPLACE:
```python
        self, agent_id: str, cause: CycleCause, params: object, cycle_id: str, started_at: float, answered: bool,
        added: AddedSources | None,
    ) -> None:
        try:
            now, outcome = self._clock(), READ_THOUGHT if answered else READ_FAILED
            rows = [
                read_row(now, agent_id, "", outcome, cycle_id=cycle_id, read_at=started_at, **columns)
                for columns in (
                    _turn_values(cause, params, answered=answered),
                    *_added_values(added, answered=answered),
                )
            ]
            if await self._journal.record_perception_receipts(rows) != len(rows):
                raise RuntimeError("the journal did not confirm the rows of this turn")
```

S-4.14, `:213`.

SEARCH:
```python
        log("AD-1454: the perception receipt of %s was not written; the think goes on", agent_id, exc_info=True)
```
REPLACE:
```python
        log("AD-1454: the perception receipt of %s was not confirmed; the think goes on", agent_id, exc_info=True)
```

S-4.15, `:222-226`.

SEARCH:
```python
def history_note(runtime: object, *, shown: int, left_out: int, at_limit: bool | None = None) -> dict[str, Any]:
    """AD-1457: the parameter that says how a history was cut just now, or nothing while receipts are off."""
    if perception_receipts_of(runtime) is None:
        return {}
    return ViewNote(shown=shown, left_out=left_out, read_at=time.time(), at_limit=at_limit).as_param()
```
REPLACE:
```python
def history_note(
    runtime: object, *, shown: int, left_out: int, at_limit: bool | None = None, ids: Iterable[object] | None = None,
) -> dict[str, Any]:
    """AD-1457: the parameter that says how a history was cut just now, or nothing while receipts are off.

    AD-1459: ``ids`` are those of the entries that are shown, or None when the sender has none.
    """
    if perception_receipts_of(runtime) is None:
        return {}
    label = None if ids is None else items_label(ids)
    return ViewNote(shown=shown, left_out=left_out, read_at=time.time(), at_limit=at_limit, label=label).as_param()
```

S-4.16, `:31`.

SEARCH:
```python
from probos.cognitive.view_note import ViewNote
```
REPLACE:
```python
from probos.cognitive.view_note import ViewNote, items_label
```

S-4.17, `:27`.

SEARCH:
```python
from collections.abc import Callable, Mapping
```
REPLACE:
```python
from collections.abc import Callable, Iterable, Mapping
```

### S-5: `src/probos/cognitive/journal.py` (7 blocks)

S-5.1, `:294-295`.

SEARCH:
```python
# Room too: the column, the statement that adds it, and its value in a row that belongs to no receipt. Ids, times, flags
# and one of six words (AD-1457); no text of anything that was read. ``start`` adds them to a new table and an older one.
```
REPLACE:
```python
# Room too: the column, the statement that adds it, and its value in a row that belongs to no receipt. Ids, times, flags,
# one word for the source and a label made of ids (AD-1459); no text of anything that was read. ``start`` adds them to a
# new table and an older one.
```

S-5.2, `:302`.

SEARCH:
```python
    ("at_limit", "ALTER TABLE ward_room_reads ADD COLUMN at_limit INTEGER", None),
```
REPLACE:
```python
    ("at_limit", "ALTER TABLE ward_room_reads ADD COLUMN at_limit INTEGER", None),
    ("label", "ALTER TABLE ward_room_reads ADD COLUMN label TEXT", None),
```

S-5.3, `:816-817`.

SEARCH:
```python
        """AD-1438 (#2311): append one think's read counts in one statement; returns how many rows were written (0
        without a started journal or its table, without rows, or when the write raised, which is logged at DEBUG)."""
```
REPLACE:
```python
        """AD-1438 (#2311): append one think's read counts in one statement; returns how many rows were confirmed (0
        without a started journal or its table, without rows, or when the write raised, which is logged at DEBUG).
        What a write that raised can still leave: ``perception_receipts``."""
```

S-5.4, `:831`.

SEARCH:
```python
            logger.debug("AD-1438: the Ward Room read counts were not recorded", exc_info=True)
```
REPLACE:
```python
            logger.debug("AD-1438: the write of the Ward Room read counts was not confirmed", exc_info=True)
```

S-5.5, `:836-837`.

SEARCH:
```python
        """AD-1454 (#2325): append one think's receipt, a row for each source, in one statement; returns how many rows
        were written. As ``record_ward_room_reads``, and 0 when the table does not have the columns of a receipt."""
```
REPLACE:
```python
        """AD-1454 (#2325): append one think's receipt, a row for each source, in one statement; returns how many rows
        were confirmed. As ``record_ward_room_reads``, and 0 when the table does not have the columns of a receipt."""
```

S-5.6, `:856`.

SEARCH:
```python
                          shown, left_out, at_limit, pushed, missed, recovered
```
REPLACE:
```python
                          shown, left_out, at_limit, label, pushed, missed, recovered
```

S-5.7, `:416-417`, in `_add_receipt_columns`. Two starts can share one file, and the other one can add a column after this one has looked. One handler in the loop serves each column of the tuple, the six from before too. Any other error still means that no receipt is written.

SEARCH:
```python
                if name not in present:
                    await self._db.execute(statement)
```
REPLACE:
```python
                if name not in present:
                    try:
                        await self._db.execute(statement)
                    except sqlite3.OperationalError as exc:
                        # AD-1459: another start on this file added it after the look above, so it is there.
                        if str(exc) != f"duplicate column name: {name}":
                            raise
```

### S-6: `src/probos/cognitive/cognitive_agent.py` (7 blocks)

S-6.1, `:42`.

SEARCH:
```python
from probos.cognitive.view_note import without_note  # AD-1457
```
REPLACE:
```python
from probos.cognitive.view_note import without_note  # AD-1457
from probos.cognitive.added_sources import (  # AD-1459 (#2325)
    AddedSources,
    current_added,
    note_perceived,
    note_recalled,
    noting_added,
)
```

S-6.2, `:8039-8042`, the docstring of `_run_cycle_bound_lifecycle`.

SEARCH:
```python
        AD-1457 (#2325): while ``runtime.perception_receipts`` is there, the cycle then leaves the receipt of what came
        with it, also after a raise or a cancellation, which goes on once that write is done. The journal and the writer
```
REPLACE:
```python
        AD-1457 (#2325): while ``runtime.perception_receipts`` is there, the cycle then writes the receipt of what came
        with it and of what it added (AD-1459), also after a raise or a cancellation, which goes on once that write has
        ended. What a write that fails can leave is said in ``perception_receipts``. The journal and the writer
```

S-6.3, `:8051-8052`.

SEARCH:
```python
        started_at = time.time()
        token = bind_cycle(cycle_id)
```
REPLACE:
```python
        started_at = time.time()
        # AD-1459 (#2325): what the agent adds itself. A proactive think counts into the record that its loop opened.
        added = current_added()
        if cause.intent != "proactive_think":
            on = perception_receipts_of(getattr(self, "_runtime", None)) is not None
            added = AddedSources(started_at) if on else None
        token = bind_cycle(cycle_id)
```

S-6.4, `:8055`.

SEARCH:
```python
                with own_stages():  # AD-1390 (#1966): not the stages of a turn this cycle may run inside
```
REPLACE:
```python
                # AD-1390 (#1966), AD-1459: not the stages, nor the record, of a turn that this cycle may run inside
                with own_stages(), noting_added(added):
```

S-6.5, `:8075`.

SEARCH:
```python
                    started_at=started_at, result=result,
```
REPLACE:
```python
                    started_at=started_at, result=result, added=added,
```

S-6.6, `:8103-8104`.

SEARCH:
```python
        observation = await self.perceive(intent)
        _t_recall = time.perf_counter()
```
REPLACE:
```python
        observation = await self.perceive(intent)
        note_perceived(observation, getattr(intent, "context", ""))  # AD-1459: nothing while receipts are off
        _t_recall = time.perf_counter()
```

S-6.7, `:8148-8149`.

SEARCH:
```python
        decision = await self.decide(observation)
        decision["intent"] = intent.intent  # AD-398: propagate intent name to act()
```
REPLACE:
```python
        note_recalled(observation)  # AD-1459: nothing while receipts are off
        decision = await self.decide(observation)
        decision["intent"] = intent.intent  # AD-398: propagate intent name to act()
```

### S-7: `src/probos/proactive.py` (13 blocks)

S-7.1, `:36`.

SEARCH:
```python
from probos.cognitive.context_ages import (  # AD-1444, AD-1453 (#2316); AD-1454 (#2325)
```
REPLACE:
```python
from probos.cognitive.added_sources import AddedSources, note_added, noting_added  # AD-1459 (#2325)
from probos.cognitive.context_ages import (  # AD-1444, AD-1453 (#2316); AD-1454 (#2325)
```

S-7.2, `:1002-1003`.

SEARCH:
```python
        self, agent_id: str, readings: dict[Any, Any], context_parts: dict[str, Any], read: ReadUpTo | None, result: Any,
    ) -> dict[str, Any] | None:
```
REPLACE:
```python
        self, agent_id: str, readings: dict[Any, Any], context_parts: dict[str, Any], read: ReadUpTo | None, result: Any,
        added: AddedSources | None,
    ) -> dict[str, Any] | None:
```

S-7.3, `:1012-1013`.

SEARCH:
```python
            outcome=READ_THOUGHT if self._was_answered(result) else READ_FAILED,
            cycle_id=result_cycle_id(result),
```
REPLACE:
```python
            outcome=READ_THOUGHT if self._was_answered(result) else READ_FAILED,
            cycle_id=result_cycle_id(result), added=added,
```

S-7.4, `:1018-1021`.

SEARCH:
```python
        read: ReadUpTo | None, result: Any,
    ) -> None:
        """AD-1454 (#2325): the records of a think that has ended: its receipt, then the counter's rows (AD-1438)."""
        receipt = await self._write_receipt(agent.id, readings, context_parts, read, result)
```
REPLACE:
```python
        read: ReadUpTo | None, result: Any, added: AddedSources | None,
    ) -> None:
        """AD-1454 (#2325): the records of a think that has ended: its receipt, then the counter's rows (AD-1438)."""
        receipt = await self._write_receipt(agent.id, readings, context_parts, read, result, added)
```

S-7.5, `:1628-1629`. AD-1458 puts two lines directly above it, and they stay there.

SEARCH:
```python
        context_parts = await self._gather_context(agent, trust_score)
        # BF-1174 (#2312): how far that read reached; saved below, once the think has answered.
```
REPLACE:
```python
        # AD-1459 (#2325): what is added to the three sources, for the receipt; None while receipts are off.
        _added = AddedSources(time.time()) if self._perception_receipts is not None else None
        with noting_added(_added):  # the orders
            context_parts = await self._gather_context(agent, trust_score)
        # BF-1174 (#2312): how far that read reached; saved below, once the think has answered.
```

S-7.6, `:1706-1707`.

SEARCH:
```python
            result = await agent.handle_intent(intent)
            for _backoff in _BACKOFFS_SECONDS:
```
REPLACE:
```python
            with noting_added(_added):  # the notices, and what the agent adds itself
                note_added("notices", len(standing_taken))
                result = await agent.handle_intent(intent)
            for _backoff in _BACKOFFS_SECONDS:
```

S-7.7, `:1717-1718`.

SEARCH:
```python
                await asyncio.sleep(_backoff)
                result = await agent.handle_intent(intent)
```
REPLACE:
```python
                await asyncio.sleep(_backoff)
                with noting_added(_added):  # the same think, asked again
                    result = await agent.handle_intent(intent)
```

S-7.8, `:1730`.

SEARCH:
```python
            _records = self._record_think(agent, _marks, _readings, context_parts, _read, result)
```
REPLACE:
```python
            _records = self._record_think(agent, _marks, _readings, context_parts, _read, result, _added)
```

S-7.9, `:2575`.

SEARCH:
```python
                    self._source_readings.note(context, agent.id, "alerts", _read_at, failed=False)
```
REPLACE:
```python
                    self._source_readings.note(
                        context, agent.id, "alerts", _read_at, failed=False,
                        ids=[a.id for a in alerts] if _labelled else None,  # AD-1459
                    )
```

S-7.10, `:2590`.

SEARCH:
```python
                    context["active_orders"] = "\n".join(lines)
```
REPLACE:
```python
                    context["active_orders"] = "\n".join(lines)
                    note_added("orders", len(pending))  # AD-1459: nothing while receipts are off
```

S-7.11, `:2617`.

SEARCH:
```python
                    self._source_readings.note(context, agent.id, "events", _read_at, failed=False)
```
REPLACE:
```python
                    self._source_readings.note(
                        context, agent.id, "events", _read_at, failed=False,
                        ids=[e.get("id") for e in events[:10]] if _labelled else None,  # AD-1459
                    )
```

S-7.12, `:2764`.

SEARCH:
```python
                        self._source_readings.note(context, agent.id, "ward_room", _read_at, failed=False)
```
REPLACE:
```python
                        self._source_readings.note(
                            context, agent.id, "ward_room", _read_at, failed=False,
                            ids=[item["post_id"] for item in context.get("ward_room_activity", ())]
                            if _labelled else None,  # AD-1459
                        )
```

S-7.13, `:2554`, above the three reads. The readings are noted for AD-1444's ages too, which have no use for a label.

SEARCH:
```python
        _read_at = time.time() if self._notes_readings else 0.0
```
REPLACE:
```python
        _read_at = time.time() if self._notes_readings else 0.0
        _labelled = self._perception_receipts is not None  # AD-1459 (#2325): a label is for a receipt only
```

### S-8: `src/probos/ward_room_router.py` (2 blocks)

S-8.1, `:19`.

SEARCH:
```python
from probos.cognitive.view_note import ViewNote
```
REPLACE:
```python
from probos.cognitive.view_note import ViewNote, items_label
```

S-8.2, `:649-650`.

SEARCH:
```python
                        at_limit=False if type(stored) is int else None,
                    )
```
REPLACE:
```python
                        at_limit=False if type(stored) is int else None,
                        label=items_label([thread_id, *(  # AD-1459: the opening and the replies that are shown
                            post.get("id") if isinstance(post, dict) else getattr(post, "id", None)
                            for post in recent_posts
                        )]),
                    )
```

### S-9: `src/probos/routers/thread_fanout.py` (1 block)

S-9.1, `:617-618`. The ids are a generator, so no id is read and no label is made while receipts are off; the slice is built.

SEARCH:
```python
        at_limit=len(prior) >= _FANOUT_PRIOR_LIMIT,
    )
```
REPLACE:
```python
        at_limit=len(prior) >= _FANOUT_PRIOR_LIMIT,
        ids=(message.id for message in prior[-_FANOUT_HISTORY_LIMIT:]),  # AD-1459: as _build_session_history cuts
    )
```

### S-10: `src/probos/config.py` (2 blocks)

S-10.1, `:3308`.

SEARCH:
```python
            "proactive loop (the answer to a Ward Room notice, a direct message, a game's move) has one row, for the "
```
REPLACE:
```python
            "proactive loop (the answer to a Ward Room notice, a direct message, a game's move) has a row for the "
```

S-10.2, `:3311-3312`.

SEARCH:
```python
            "stop of the ship takes it away just before it stops the journal. A write that fails is logged and leaves "
            "none. Ids, times and counts, never text. "
```
REPLACE:
```python
            "stop of the ship takes it away just before it stops the journal. AD-1459: a receipt also has a row for each "
            "source that the agent added itself (memories, look-ups, orders, notices, its own reads), and a label that "
            "is equal for equal items. A write that fails is logged: it was not confirmed, and its rows may be there all "
            "the same. Ids, times, counts and labels, never text. "
```

### S-11: `src/probos/routers/journal.py` (2 blocks)

S-11.1, `:138-141`.

SEARCH:
```python
    AD-1457: a think outside the proactive loop has one row. Its ``source`` is ``thread`` (a Ward Room notice: the opening
    and the last replies), ``history`` (a direct message or a chat) or ``request`` (nothing came with it). ``read_up_to``
    is then when that was read, or when the request was made, and ``read_at`` when the think began. ``left_out`` is 0 with
    a null ``at_limit`` when nobody counted what was left out. Memories and orders are not named.
```
REPLACE:
```python
    AD-1457: a think outside the proactive loop has a row for what came with it. Its ``source`` is ``thread`` (a Ward Room
    notice: the opening and the last replies), ``history`` (a direct message or a chat) or ``request`` (nothing came).
    ``read_up_to`` is then when that was read, or when the request was made, and ``read_at`` when the think began.
    ``left_out`` is 0 with a null ``at_limit`` when nobody counted what was left out.

    AD-1459: what the agent added itself has a row for each source that gave something: ``memories``, ``lookups`` (the
    ship's records, another chat), ``own`` (its own reads, counted as 1), ``orders`` and ``notices``. ``read_up_to`` is
    there the time at which the agent began; it read them then or later. ``label`` is equal in two rows of one ``source``
    that were shown the same items, by id; the labels of a receipt, source by source, are the fingerprint of the view. It
    is null where nothing was shown or no ids are known, as for a chat on an agent's page and for added sources.
```

S-11.2, `:143-148`.

SEARCH:
```python
    is there before the first agent is made, and the stop of the ship takes it away just before it stops the journal. A
    write that fails leaves no receipt and is logged. What set a think off is a row of its own in ``cycle_causes`` under
    the same ``cycle_id``, written before and without regard to the writer. There is none when the think was cancelled
    while it ran, when it ended after the journal stopped, or when that write failed. So a missing receipt says nothing
    about the cause.
```
REPLACE:
```python
    is there before the first agent is made, and the stop of the ship takes it away just before it stops the journal. A
    write that fails is logged: it was not confirmed, and its rows may be there all the same. What set a think off is a
    row of its own in ``cycle_causes`` under the same ``cycle_id``, written before and without regard to the writer. There
    is none when the think was cancelled while it ran or ended after the journal stopped, and there may be none when that
    write failed or a cancellation landed in it. So a missing receipt says nothing about the cause.
```

### S-12: `src/probos/cognitive/ward_room_read_shadow.py` (1 block)

S-12.1, `:165`.

SEARCH:
```python
                raise RuntimeError("the journal did not keep the rows")
```
REPLACE:
```python
                raise RuntimeError("the journal did not confirm the rows")
```

### T-1: new file `tests/test_ad1459_labels_and_added_sources.py`

```python
"""AD-1459 (#2325): equal views have equal labels, a receipt names what the agent added, and one cycle can be followed.

Real objects: the Ward Room, its router, the group chat, the proactive loop, the cognitive journal and its route, and the
whole lifecycle of a CognitiveAgent with a model double. ``_Member`` replaces what it perceives, recalls and answers, so
that a case can say what an agent added. The ship is that of tests/test_ad1454_perception_receipts.py.
"""

from __future__ import annotations

import functools
import hashlib
import logging
import re
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import aiosqlite
import pytest

from probos.cognitive import journal as journal_module
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.context_ages import READINGS_KEY, SourceReadings
from probos.cognitive.cycle_posts import cycle_post_listener
from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.llm_client import MockLLMClient
from probos.config import CognitiveConfig, SystemConfig
from probos.cycle_trace import CycleIdRegistry
from probos.routers import thread_fanout
from probos.storage.sqlite_factory import default_factory
from probos.types import IntentMessage, IntentResult
from probos.ward_room_pipeline import WardRoomPostPipeline
from probos.ward_room_router import WardRoomRouter
from tests import test_bf1020_s4_notification_replies as notice_rig
from tests import test_ad1457_turn_receipts as turn_rig
from tests.test_ad914_group_chat_fanout import _build_env
from tests.test_ad1393_s1a_cycle_causes import _agent, _intent
from tests.test_ad1438_ward_room_read_shadow import AGENT, DEPARTMENT, START, _journal_row, answer
from tests.test_ad1444_context_ages import POST_AGE, _break, _gather
from tests.test_ad1454_perception_receipts import _committed, _receipts, _rows, _ship, _sources, _turn_on
from tests.test_bf1020_s4_notification_replies import _crew, _notice_to_tucker, _stop_started_services  # noqa: F401

WRITER = "probos.cognitive.perception_receipts"
LABEL = "0123456789abcdef"
REPLY = "Loop 1 reads 41 C."
MEMORIES = [{"input": "Heliotrope was dark", "reflection": "x"}, {"input": "Heliotrope again", "reflection": "y"}]
ORDERS = [SimpleNamespace(id=f"order-{n}", from_post_id="captain", directive="Heliotrope first") for n in (1, 2)]


def _label(*ids: str) -> str:
    """The label of these ids, made here without the code under test."""
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()[:16]


class _Member(CognitiveAgent):
    """A crew member with the real lifecycle. ``brings`` is what its own perceive adds, ``recalls`` what its recall adds;
    ``inner`` is another member whose cycle runs inside this one's recall."""

    agent_type = "engineering_officer"
    _handled_intents = {"ad1459_probe", "design_feature"}
    instructions = "You are a deterministic test double."
    intent_descriptors = []

    def prepare(self, **more: Any) -> None:
        self.brings: dict[str, Any] = more.get("brings", {})
        self.recalls: dict[str, Any] = more.get("recalls", {})
        self.reply: dict[str, Any] = more.get("reply", {"success": True, "result": REPLY})
        self.inner: _Member | None = more.get("inner")

    async def perceive(self, intent: Any) -> dict[str, Any]:
        return {**await super().perceive(intent), **self.brings}

    async def _recall_relevant_memories(self, intent: Any, observation: dict[str, Any]) -> dict[str, Any]:
        if self.inner is not None:
            await self.inner._run_cycle_bound_lifecycle(_intent("design_feature", feature="an inner gauge"))
        return {**observation, **self.recalls}

    async def decide(self, observation: dict[str, Any]) -> dict[str, Any]:
        return await super().decide({**observation, "intent": "ad1459_probe"})  # the plain way to the model

    async def act(self, decision: dict[str, Any]) -> dict[str, Any]:
        return self.reply

    async def report(self, result: dict[str, Any]) -> dict[str, Any]:
        return result


def _member(journal: CognitiveJournal, agent_id: str = AGENT, *, on: bool = True, **more: Any) -> _Member:
    runtime = SimpleNamespace(
        config=SimpleNamespace(cognitive=CognitiveConfig()), cognitive_journal=journal, cycle_registry=CycleIdRegistry(),
        ward_room=None, episodic_memory=None, ontology=None,
    )
    if on:
        turn_rig._turn_on(runtime, journal, clock=lambda: time.time() - 1)
    member = _Member(llm_client=MockLLMClient(), agent_id=agent_id, runtime=runtime)
    member.prepare(**more)
    return member


async def _added(journal: CognitiveJournal, agent_id: str = AGENT) -> dict[str, int]:
    """``items`` of each source but ``request``, in the receipts of one agent."""
    rows = await turn_rig._rows(journal)
    return {row["source"]: row["items"] for row in rows if row["agent_id"] == agent_id and row["source"] != "request"}


async def _labels(ship: Any) -> dict[str, str | None]:
    """One think of the ship's agent: the label of each of its three sources."""
    before = len(await _rows(ship))
    await ship.think()
    return {source: row["label"] for source, row in _sources((await _rows(ship))[before:]).items()}


async def test_equal_views_have_equal_labels_and_one_new_post_changes_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue line 4, for a proactive think: two thinks of one state, then one after a new post."""
    async with _ship(tmp_path, monkeypatch) as ship:
        first, second = await _labels(ship), await _labels(ship)
        await ship.thread(DEPARTMENT, "Second")
        third = await _labels(ship)
        assert set(first) == {"alerts", "events", "ward_room"}
        assert all(re.fullmatch(r"[0-9a-f]{16}", str(label)) for label in first.values())
        assert _label("") not in first.values(), "a source with an item has the label of an empty list"
        assert first == second
        assert {source for source in first if first[source] != third[source]} == {"ward_room"}


async def test_a_view_that_lost_its_older_post_has_another_label(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The newest post is the same in both views, so a mark of the newest item alone would call them equal."""
    async with _ship(tmp_path, monkeypatch) as ship:
        newest = await ship.thread(DEPARTMENT, "Newer")
        first = await _labels(ship)
        assert len(ship.shown()) == 2, "premise: both posts are in the window"
        ship.clock.now += 300 - POST_AGE
        second = await _labels(ship)
        assert ship.shown() == {newest.id}, "premise: the older one left the window"
        assert first["ward_room"] != second["ward_room"] == _label(newest.id)


@pytest.mark.parametrize(("case", "without"), [
    pytest.param("no-answer", {"alerts", "events", "ward_room"}, id="no-answer"),
    pytest.param("failed-read", {"alerts"}, id="failed-read"),
])
async def test_a_label_stands_only_for_what_was_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, without: set[str],
) -> None:
    async with _ship(tmp_path, monkeypatch) as ship:
        if case == "no-answer":
            ship.agent.answers = [answer("", success=False)]
        else:
            _break(ship, monkeypatch, "alerts")
        labels = await _labels(ship)
        assert {source for source, label in labels.items() if label is None} == without
    if case == "failed-read":  # the gather gives no ids with a failed read; another caller may
        noted: list[str | None] = []
        for failed, ids in ((False, ["alert-1"]), (False, []), (True, ["alert-1"])):
            context: dict[str, Any] = {}
            SourceReadings().note(context, AGENT, "alerts", 1.0, failed=failed, ids=ids)
            noted.append(context[READINGS_KEY]["alerts"].label)
        assert noted[0] == _label("alert-1"), "premise: these ids make a label when the read did not fail"
        assert noted[1:] == [_label(""), None]


async def test_ages_alone_make_no_label(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The gather notes its readings for AD-1444's ages too. A label is for a receipt, so it is made with receipts on."""
    async with _ship(tmp_path, monkeypatch, on=False, ages=True) as ship:
        ages_alone = (await _gather(ship))[READINGS_KEY]
        _turn_on(ship)
        with_receipts = (await _gather(ship))[READINGS_KEY]
        sources = ("alerts", "events", "ward_room")
        assert {source: reading.label for source, reading in ages_alone.items()} == dict.fromkeys(sources)
        assert {source for source, reading in with_receipts.items() if reading.label is not None} == set(sources)


@pytest.mark.parametrize(("success", "expected"), [
    pytest.param(True, LABEL, id="answered"), pytest.param(False, None, id="not-answered"),
])
async def test_a_turn_keeps_its_senders_label_when_it_was_answered(
    tmp_path: Path, success: bool, expected: str | None,
) -> None:
    async with turn_rig._journal(tmp_path) as journal:
        agent = _agent(journal)
        turn_rig._turn_on(agent._runtime, journal)
        await turn_rig._turn(agent, turn_rig._dm(turn_rig.HISTORY, shown=4, label=LABEL), (success, "Reported."))
        (row,) = await turn_rig._rows(journal)
        assert (row["source"], row["label"]) == ("history", expected)


async def test_two_notices_of_one_thread_have_one_label_until_a_new_post(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue line 4, for a Ward Room notice. The label is that of the opening and the shown replies, read here from the
    Ward Room's own table."""
    monkeypatch.setattr(notice_rig, "WardRoomRouter", functools.partial(WardRoomRouter, note_views=True))
    crew = await _crew(tmp_path, monkeypatch)
    thread_id = (await turn_rig._noticed(crew, 1)).params["thread_id"]

    async def _stored() -> str:
        cursor = await crew.ward_room._db.execute("SELECT id FROM posts WHERE thread_id = ?", (thread_id,))
        return _label(thread_id, *[row[0] for row in await cursor.fetchall()])

    first = {notice.target_agent_id: notice.params["_view_note"]["label"] for notice in crew.sent}
    assert first == dict.fromkeys((crew.tucker.id, crew.obrien.id), await _stored())
    await crew.ward_room.create_post(thread_id, "captain", "And loop 2?", author_callsign="Captain")
    second = (await _notice_to_tucker(crew)).params["_view_note"]["label"]
    assert second == await _stored() and second != first[crew.tucker.id]


async def test_two_rounds_of_one_room_have_one_label_until_a_new_message(tmp_path: Path) -> None:
    """Issue line 4, for a group chat: the last 20 of 25 messages, asked twice, and again after one more message."""
    members = {"scout1": "scout", "counselor1": "counselor"}
    store, runtime, _received = _build_env(tmp_path, agents=members, subscribe=[])
    turn_rig._turn_on(runtime, CognitiveJournal(db_path=None))
    seen: list[dict[str, Any]] = []

    async def _declines(intent: IntentMessage) -> IntentResult:
        seen.append(intent.params)
        return IntentResult(
            intent_id=intent.id, agent_id=intent.target_agent_id or "", success=True, result="[NO_RESPONSE]",
        )

    for agent_id in members:
        runtime.intent_bus.subscribe(agent_id, _declines, intent_names=["direct_message"])
    room = store.create_thread(title="room", participants=list(members))

    def _says(body: str) -> Any:
        return store.append_message(room.id, author_id="captain", role="captain", body=body)

    async def _round(asked: Any) -> set[str]:
        seen.clear()
        await thread_fanout.group_chat_fanout(runtime, room.id, captain_body="status?", captain_msg=asked)
        assert seen, "premise: the members were asked"
        return {params["_view_note"]["label"] for params in seen}

    made = [_says(f"turn {number}") for number in range(25)]
    asked = _says("status?")
    expected = {_label(*[message.id for message in made[-20:]])}
    assert await _round(asked) == expected
    assert await _round(asked) == expected
    assert await _round(_says("status, please?")) not in (expected, set())


def test_a_label_is_made_of_ids_alone() -> None:
    from probos.cognitive.view_note import items_label

    assert items_label(["b", "a"]) == items_label(iter(("a", "b"))) == _label("a", "b")
    assert items_label([12]) == _label("12")
    assert items_label([]) == _label("")
    assert items_label(["a"]) != items_label(["a", "a"])
    assert items_label(["a", None]) is None and items_label(["a", ""]) is None


@pytest.mark.parametrize("value", [
    pytest.param("Heliotrope was dark", id="text"),
    pytest.param(LABEL.upper(), id="upper-case"),
    pytest.param(LABEL[:15], id="short"),
    pytest.param(LABEL + "\n", id="newline"),
    pytest.param(1234567890123456, id="number"),
])
def test_a_note_with_a_label_that_is_not_one_is_not_taken(value: Any) -> None:
    """The label comes from a sender and goes into a receipt, so no text may come in with it."""
    from probos.cognitive.view_note import ViewNote

    whole = ViewNote.from_params({"_view_note": {**turn_rig.NOTE, "label": LABEL}})
    assert whole is not None and whole.label == LABEL, "premise: a whole one is taken"
    assert ViewNote.from_params({"_view_note": {**turn_rig.NOTE, "label": value}}) is None


@pytest.mark.parametrize("success", [pytest.param(True, id="answered"), pytest.param(False, id="failed")])
async def test_a_turn_names_what_its_agent_added(tmp_path: Path, success: bool) -> None:
    """Issue lines 2 and 5: each added source with its count and time, and nothing of its content."""
    async with turn_rig._journal(tmp_path) as journal:
        member = _member(
            journal, brings={"fetched_content": "Heliotrope notes"}, reply={"success": success, "result": REPLY},
            recalls={
                "recent_memories": MEMORIES, "_oracle_context": "Heliotrope log", "_transcript_grounding": "Heliotrope chat",
            },
        )
        await member._run_cycle_bound_lifecycle(_intent("design_feature", feature="a gauge"))
        rows = await turn_rig._rows(journal)
        assert {row["source"]: (row["items"], row["shown"]) for row in rows} == {
            source: (count, count if success else 0)
            for source, count in {"request": 1, "own": 1, "memories": 2, "lookups": 2}.items()
        }
        for row in rows[1:]:
            assert row["read_up_to"] == row["read_at"] == rows[0]["read_at"]
            assert (row["left_out"], row["at_limit"], row["label"], row["channel_id"]) == (0, None, None, "")
        assert len({row["cycle_id"] for row in rows}) == 1
        assert "Heliotrope" not in repr(rows)


@pytest.mark.parametrize(("brings", "expected"), [
    pytest.param({"fetched_content": "a note"}, {"own": 1}, id="text"),
    pytest.param({"context": "a report"}, {"own": 1}, id="context"),
    pytest.param({"hits": ["a", "b"]}, {"own": 1}, id="list"),
    pytest.param({"handled": True}, {}, id="flag"),
    pytest.param({"fetched_content": ""}, {}, id="empty"),
    pytest.param({}, {}, id="nothing"),
])
async def test_what_an_agents_own_perceive_put_in_is_one_entry(
    tmp_path: Path, brings: dict[str, Any], expected: dict[str, int],
) -> None:
    async with turn_rig._journal(tmp_path) as journal:
        await _member(journal, brings=brings)._run_cycle_bound_lifecycle(_intent("design_feature", feature="a gauge"))
        assert await _added(journal) == expected


@pytest.mark.parametrize("success", [pytest.param(True, id="answered"), pytest.param(False, id="failed")])
async def test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, success: bool,
) -> None:
    """The real loop and a real agent: orders, notices, memories and its own read, beside the three sources. Then the
    Captain's own erase of the thread that was shown."""
    async with _ship(tmp_path, monkeypatch) as ship:
        made = await ship.thread(DEPARTMENT, "Heliotrope", author="zenobia")
        ship.runtime.order_manager = SimpleNamespace(list_active_for_agent=lambda _agent_id: ORDERS)
        monkeypatch.setattr(ship.loop, "_inject_standing_interest_notices", AsyncMock(return_value=("a", "b", "c")))
        monkeypatch.setattr(ship.loop, "_settle_standing_interest_notices", AsyncMock(return_value=True))
        ship.agent = _member(
            ship.journal, brings={"fetched_content": "Heliotrope notes"}, recalls={"recent_memories": MEMORIES},
            reply={"success": success, "result": "[NO_RESPONSE]"},
        )
        began = ship.clock.now
        await ship.think()
        found = _sources(await _rows(ship))
        assert {source: (row["items"], row["shown"]) for source, row in found.items()} == {
            source: (count, count if success else 0)
            for source, count in {
                "alerts": 1, "events": 1, "ward_room": 2, "orders": 2, "notices": 3, "own": 1, "memories": 2,
            }.items()
        }
        assert {found[source]["read_up_to"] for source in ("orders", "notices", "own", "memories")} == {began}
        ship.ward_room._threads._archive_dir = tmp_path / "archive"
        report = await ship.ward_room.erase_record("thread", made.id)
        assert report is not None and report.threads == 1, "premise: it was erased"
        kept = repr(await _rows(ship))
        for word in (made.id, "Heliotrope", "zenobia", "order-1"):
            assert word not in kept


@pytest.mark.parametrize("inner_on", [pytest.param(True, id="receipts-on"), pytest.param(False, id="receipts-off")])
async def test_an_inner_cycle_keeps_its_count_to_itself(tmp_path: Path, inner_on: bool) -> None:
    """Another member's cycle runs inside this one's recall. Its own read is in its receipt, if it has one, and not here."""
    async with turn_rig._journal(tmp_path) as journal:
        inner = _member(journal, "inner", on=inner_on, brings={"fetched_content": "a note"})
        outer = _member(journal, "outer", inner=inner, recalls={"recent_memories": MEMORIES})
        await outer._run_cycle_bound_lifecycle(_intent("design_feature", feature="a gauge"))
        assert await _added(journal, "outer") == {"memories": 2}
        assert await _added(journal, "inner") == ({"own": 1} if inner_on else {})


async def test_added_sources_cost_no_second_write_and_nothing_when_off(tmp_path: Path) -> None:
    async with turn_rig._journal(tmp_path) as journal:
        sent: list[str] = []
        await journal._db.set_trace_callback(sent.append)
        written: list[int] = []
        for on in (False, True):
            sent.clear()
            member = _member(journal, on=on, brings={"fetched_content": "a note"}, recalls={"recent_memories": MEMORIES})
            await member._run_cycle_bound_lifecycle(_intent("design_feature", feature="a gauge"))
            written.append(sum("ward_room_reads" in text for text in sent))
        assert written == [0, 1]
        assert await _added(journal) == {"own": 1, "memories": 2}


async def test_off_nothing_is_counted_and_on_the_agent_is_given_the_same(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from probos.cognitive.added_sources import current_added

    async with _ship(tmp_path, monkeypatch, on=False) as ship:
        ship.runtime.order_manager = SimpleNamespace(list_active_for_agent=lambda _agent_id: ORDERS)
        seen: list[Any] = []

        async def _look() -> None:
            seen.append(current_added())

        ship.agent.during = _look
        await ship.think()
        _turn_on(ship)
        await ship.think()
        off, on = ship.agent.contexts
        assert set(off) == set(on) and off["active_orders"] == on["active_orders"]
        assert seen[0] is None and seen[1].counts == {"orders": 2, "notices": 0}
        assert current_added() is None, "the record outlived its think"


async def test_the_base_perceive_gives_exactly_the_keys_that_are_taken_as_given() -> None:
    """A key that the base one gains later would count as the agent's own read."""
    from probos.cognitive.added_sources import BASE_KEYS

    assert set(await _agent(None).perceive(_intent("design_feature", feature="a gauge"))) == BASE_KEYS


async def test_a_write_that_was_not_confirmed_may_be_there_all_the_same(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """Section 2.4. The commit of the first receipt fails (the second commit of the first turn; the first is its cause's),
    and the next writer's commit keeps its row."""
    async with turn_rig._journal(tmp_path) as journal:
        agent = _agent(journal)
        turn_rig._turn_on(agent._runtime, journal)
        commit = journal._db.commit
        commits: list[int] = []

        async def _second_fails() -> None:
            commits.append(1)
            if len(commits) == 2:
                raise OSError("disk")
            await commit()

        monkeypatch.setattr(journal._db, "commit", _second_fails)
        with caplog.at_level(logging.WARNING, logger=WRITER):
            await turn_rig._turn(agent, turn_rig._dm(turn_rig.HISTORY))
            assert await _committed(tmp_path) == [], "premise: the write failed"
            await turn_rig._turn(agent, turn_rig._dm(turn_rig.HISTORY))
        assert len(await _committed(tmp_path)) == 2
        (record,) = [found for found in caplog.records if found.name == WRITER]
        assert "was not confirmed" in record.getMessage()


@pytest.mark.parametrize(("locked", "kept"), [
    pytest.param(False, 1, id="added-by-another-start"), pytest.param(True, 0, id="another-error"),
])
async def test_a_column_that_another_start_added_first_is_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, locked: bool, kept: int,
) -> None:
    """Two starts share one file with the table of AD-1438. A second connection adds each column after this start has
    looked and just before it adds the column itself. An error of another kind still means that no receipt is written."""
    with monkeypatch.context() as patched:
        patched.setattr(journal_module, "_RECEIPT_COLUMNS", ())
        async with turn_rig._journal(tmp_path):
            pass
    added_first: list[str] = []

    class _Raced:
        async def connect(self, db_path: str) -> Any:
            connection = await default_factory.connect(db_path)
            execute = connection.execute

            async def _second(sql: str) -> Any:
                if locked:
                    raise sqlite3.OperationalError("database is locked")
                async with aiosqlite.connect(db_path) as other:
                    await other.execute(sql)
                    await other.commit()
                added_first.append(sql)
                return await execute(sql)

            def _execute(sql: str, *values: Any) -> Any:
                return _second(sql) if sql.startswith("ALTER TABLE ward_room_reads") else execute(sql, *values)

            connection.execute = _execute
            return connection

    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"), connection_factory=_Raced())
    try:
        with caplog.at_level(logging.WARNING, logger=journal_module.__name__):
            await journal.start()
        row = {**_journal_row(START), "source": "thread", "label": LABEL}
        assert await journal.record_perception_receipts([row]) == kept
        assert [found["label"] for found in await turn_rig._rows(journal)] == [LABEL] * kept
        told = [found.getMessage()[:7] for found in caplog.records if found.name == journal_module.__name__]
        assert told == (["AD-1454"] if locked else [])
        assert len(added_first) == (0 if locked else len(journal_module._RECEIPT_COLUMNS))
    finally:
        await journal.stop()


async def test_one_cycle_is_followed_from_its_receipt_to_its_post(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Shown this, thought this, did this: the router's notice, the agent's whole turn and its own post, and then only the
    cycle id of the receipt is used to find the cause, the model call and the post."""
    monkeypatch.setattr(notice_rig, "WardRoomRouter", functools.partial(WardRoomRouter, note_views=True))
    crew = await _crew(tmp_path, monkeypatch)
    notice = await turn_rig._noticed(crew, 1)
    async with turn_rig._journal(tmp_path) as journal:
        member = _member(journal, crew.tucker.id, recalls={"recent_memories": MEMORIES})
        runtime = member._runtime
        runtime.ward_room = crew.ward_room
        runtime.ward_room_post_pipeline = WardRoomPostPipeline(
            ward_room=crew.ward_room, ward_room_router=None, proactive_loop=None, trust_network=None,
            callsign_registry=None, config=None, runtime=runtime,
        )
        before = len(crew.events)
        await member._run_cycle_bound_lifecycle(notice)
        record = cycle_post_listener(journal)
        for event_type, data in crew.events[before:]:
            await record({"type": event_type, "data": data, "timestamp": time.time()})

        vessel = SimpleNamespace(cognitive_journal=journal, config=SystemConfig())
        receipt = (await _receipts(vessel)).json()["receipts"]
        assert {row["source"]: (row["shown"], row["label"] is not None) for row in receipt} == {
            "thread": (3, True), "memories": (2, False),
        }
        (cycle,) = {row["cycle_id"] for row in receipt}

        async def _under(store: Any, statement: str, key: str) -> list[tuple[Any, ...]]:
            return [tuple(row) for row in await (await store._db.execute(statement, (key,))).fetchall()]

        cause = await _under(journal, "SELECT intent, trigger_thread_id FROM cycle_causes WHERE cycle_id = ?", cycle)
        assert cause == [("ward_room_notification", notice.params["thread_id"])]
        calls = await _under(journal, "SELECT agent_id FROM journal WHERE correlation_id = ?", cycle)
        assert calls and set(calls) == {(crew.tucker.id,)}
        ((post_id,),) = await _under(journal, "SELECT post_id FROM cycle_posts WHERE cycle_id = ?", cycle)
        posted = await _under(crew.ward_room, "SELECT author_id, body FROM posts WHERE id = ?", post_id)
        assert posted == [(crew.tucker.id, REPLY)]
```

### T-2: `tests/test_ad1454_perception_receipts.py` (3 blocks)

T-2.1, `:21`.

SEARCH:
```python
from unittest.mock import AsyncMock
```
REPLACE:
```python
from unittest.mock import ANY, AsyncMock
```

T-2.2, `:56`.

SEARCH:
```python
    "source": "ward_room", "cycle_id": "", "read_at": None, "read_up_to": None, "read_failed": 0, "at_limit": None,
```
REPLACE:
```python
    "source": "ward_room", "cycle_id": "", "read_at": None, "read_up_to": None, "read_failed": 0, "at_limit": None,
    "label": None,
```

T-2.3, `:157`.

SEARCH:
```python
                "read_at": read_at, "read_up_to": read_up_to, "read_failed": 0, "at_limit": limit,
```
REPLACE:
```python
                "read_at": read_at, "read_up_to": read_up_to, "read_failed": 0, "at_limit": limit,
                "label": None if channel_id else ANY,  # AD-1459: tests/test_ad1459_labels_and_added_sources.py
```

### T-3: `tests/test_ad1457_turn_receipts.py` (5 blocks)

T-3.1, `:67`.

SEARCH:
```python
NOTE: dict[str, Any] = {"shown": 6, "left_out": 3, "read_at": 1_797_999_000.5, "at_limit": False}
```
REPLACE:
```python
NOTE: dict[str, Any] = {
    "shown": 6, "left_out": 3, "read_at": 1_797_999_000.5, "at_limit": False, "label": "00112233aabbccdd",
}
```

T-3.2, `:199`.

SEARCH:
```python
            "at_limit": at_limit,
        }
        assert row["cycle_id"] == cause["cycle_id"] and row["cycle_id"]
```
REPLACE:
```python
            "at_limit": at_limit, "label": NOTE["label"] if noted else None,
        }
        assert row["cycle_id"] == cause["cycle_id"] and row["cycle_id"]
```

T-3.3, `:592`.

SEARCH:
```python
    assert note == {"shown": shown, "left_out": left_out, "at_limit": False}
```
REPLACE:
```python
    assert re.fullmatch(r"[0-9a-f]{16}", note.pop("label"))  # AD-1459
    assert note == {"shown": shown, "left_out": left_out, "at_limit": False}
```

T-3.4, `:659`. The browser sends no ids.

SEARCH:
```python
    assert note == {"shown": shown, "left_out": left_out, "at_limit": None}
```
REPLACE:
```python
    assert note == {"shown": shown, "left_out": left_out, "at_limit": None, "label": None}
```

T-3.5, `:700`.

SEARCH:
```python
        assert note == {"shown": 20, "left_out": 5, "at_limit": at_limit}
```
REPLACE:
```python
        assert re.fullmatch(r"[0-9a-f]{16}", note.pop("label"))  # AD-1459
        assert note == {"shown": 20, "left_out": 5, "at_limit": at_limit}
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

**AD-1459 (YYYY-MM-DD), #2325 -- a receipt names what the agent added itself, and equal views have equal labels.** Slice S3 of three, the last; it ends #2325.
- **Why.** A receipt said how many posts a think was shown and not whether two thinks were shown the same ones. It was silent about memories, orders and what an agent reads for itself.
- **Label.** One new column, `label`: equal for two receipts that were shown the same items of a source, by id. The labels of a receipt, source by source, are the fingerprint of the view. It is made of ids, never of text, and is no proof.
- **Added sources.** One more row for each that gave something: `memories`, `lookups`, `own`, `orders`, `notices`. They say how many, and not which.
- **Setting.** The same: `proactive_cognitive.perception_receipts_enabled`, off by default. It changes no prompt.
- **Cost.** No read, no model call and no second write. The rows share the table with the counts of #2311, and with them the 500,000 rows that a prune aims at.
- **Words.** Texts that said a failed write of the journal leaves no row now say that it was not confirmed.
- **Limits.** No label for a chat on an agent's page, whose entries have no ids, and none for added sources. An item that is edited in place keeps its label. What is handed to the model is counted, not what it used.
- **Shown by.** `tests/test_ad1459_labels_and_added_sources.py`, which also follows one cycle from its receipt to its cause, its model call and its post.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1459 -- the fingerprint of a view is the set of labels in its receipt (YYYY-MM-DD, #2325)

**Decision.** Each source in a receipt has a label made of the ids of the items that were shown. Two views are equal where their labels are equal, source by source. There is no number for the whole view: the newest events differ between nearly all thinks, so one number would differ too and would not say where.

**All ids and not the newest.** A view that lost its older post has the same newest item and is another view. The ids are in hand where the cut is made, so this costs no read.

**What an agent adds itself is named by count.** Memories, look-ups, orders, notices and its own reads have a row each when they gave something. The count is taken in the lifecycle, just before the decision, and goes to the receipt in a context variable, because that method is replaced by many tests and has no parameter for it. A cycle inside another one has its own record.

**No content.** A label comes from ids and a row holds counts, so an erase has nothing to take. A label that comes with a request is taken only if it is 16 hex digits.

**A failed write was not confirmed.** The writers of the cognitive journal share one connection and none rolls back, so another commit can keep what a failed one left. The texts say that now.

**Rejected.** A hash of the texts; the head of a chained log, which the Ward Room has no read for; a row for each key of the context, which would make many more rows; a second setting.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | the base plus T-1's file | `PY -m pytest tests/test_ad1459_labels_and_added_sources.py -n 0 -q -rf` | 30 failed, 4 passed (section 5) |
| R2 | C1 | the same; then `PY scripts/check_store_traces.py --check` and `PY scripts/check_config_profiles.py --check` | 34 passed; exit 0 twice, with no new report |
| R3 | C1 | `tests/test_ad1454_perception_receipts.py`, `tests/test_ad1457_turn_receipts.py`, `tests/test_ad1453_source_readings.py`, `tests/test_ad1444_context_ages.py`, `tests/test_ad1438_ward_room_read_shadow.py`, and `tests/test_ad1458_reply_check.py` where it is there, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false`.

**What each red case of R1 fails on first** (a reading; 9 + 1 + 6 + 2 + 12 = 30):

- **`KeyError`, 9 cases:** no `label`, in the two tests of a proactive view (2), what was shown (2), the sender's label (2), the notices (1), the rooms (1) and the cycle that is followed (1).
- **`ImportError`, 1 case:** no `items_label`, in `test_a_label_is_made_of_ids_alone`.
- **`AttributeError`, 6 cases:** the base takes the note and has no `label` on it, in `test_a_note_with_a_label_that_is_not_one_is_not_taken` (5), and has none on a reading, in `test_ages_alone_make_no_label` (1).
- **`ModuleNotFoundError`, 2 cases:** `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same` and `test_the_base_perceive_gives_exactly_the_keys_that_are_taken_as_given`.
- **`AssertionError`, 12 cases:** the added sources are not there (the turn 2, the own read 3, the proactive think 2, the inner cycle 2, the cost 1), the words of the log line (1), and no row is written in `added-by-another-start` (1), because the base takes a column that is there already for a failure.

The four that pass are `flag`, `empty` and `nothing` of `test_what_an_agents_own_perceive_put_in_is_one_entry`, where nothing is counted before and after, and `another-error` of `test_a_column_that_another_start_added_first_is_there`, where no receipt is written before and after. A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_equal_views_have_equal_labels_and_one_new_post_changes_one` | 1 | **red** | issue line 4, a proactive think |
| `test_a_view_that_lost_its_older_post_has_another_label` | 1 | **red** | 2.2: all ids and not the newest |
| `test_a_label_stands_only_for_what_was_shown` (`no-answer`, `failed-read`) | 2 | **red** | 2.2, point 4; `failed-read` also gives ids with a failed read, and an empty list with one that did not fail |
| `test_ages_alone_make_no_label` | 1 | **red** | 2.2, point 3: no label without receipts |
| `test_a_turn_keeps_its_senders_label_when_it_was_answered` (`answered`, `not-answered`) | 2 | **red** | from the note to the row |
| `test_two_notices_of_one_thread_have_one_label_until_a_new_post` | 1 | **red** | issue line 4, a notice |
| `test_two_rounds_of_one_room_have_one_label_until_a_new_message` | 1 | **red** | issue line 4, a group chat |
| `test_a_label_is_made_of_ids_alone` | 1 | **red** | 2.2, points 1, 4 and 5 |
| `test_a_note_with_a_label_that_is_not_one_is_not_taken` (`text`, `upper-case`, `short`, `newline`, `number`) | 5 | **red** | issue line 5: no text comes in with a label |
| `test_a_turn_names_what_its_agent_added` (`answered`, `failed`) | 2 | **red** | issue lines 2 and 5, a turn |
| `test_what_an_agents_own_perceive_put_in_is_one_entry` (`text`, `context`, `list`, `flag`, `empty`, `nothing`) | 6 | 3 **red**; `flag`, `empty`, `nothing` green | 2.3, the row `own` |
| `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take` (`answered`, `failed`) | 2 | **red** | issue lines 2 and 5, the real loop |
| `test_an_inner_cycle_keeps_its_count_to_itself` (`receipts-on`, `receipts-off`) | 2 | **red** | 2.3, the record |
| `test_added_sources_cost_no_second_write_and_nothing_when_off` | 1 | **red** | 2.5; issue line 1, off |
| `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same` | 1 | **red** | issue line 1, off, in the loop |
| `test_the_base_perceive_gives_exactly_the_keys_that_are_taken_as_given` | 1 | **red** | a later key of the base is not taken for an own read |
| `test_a_write_that_was_not_confirmed_may_be_there_all_the_same` | 1 | **red** | 2.4, shown and not only said |
| `test_a_column_that_another_start_added_first_is_there` (`added-by-another-start`, `another-error`) | 2 | 1 **red**; `another-error` green | S-5.7, for each of the seven columns |
| `test_one_cycle_is_followed_from_its_receipt_to_its_post` | 1 | **red** | the issue's timeline, on real parts |

Nineteen functions, 34 cases: 30 red and 4 green on the base.

**Existing tests that change:** T-2 and T-3, because they compare whole rows or whole notes. No case of theirs goes.

**Existing tests that were checked and stay:** `tests/test_ad1438_ward_room_read_shadow.py` (its rows are read by name); `tests/test_ad1453_source_readings.py` (it calls `note` without ids, and it compares whole readings of a ship with ages on and receipts off, which have no label: section 14); `tests/test_ad1448_store_trace_report.py` and `tests/test_ad1456_a_change_of_a_history_needs_an_answer.py` (the table's name only); `tests/test_ad1458_reply_check.py` (rows of its own source, which get a null label); the cases of `tests/test_ad1454_perception_receipts.py` and `tests/test_ad1457_turn_receipts.py` on a failed write (they pin the level of the log and not its text). Most tests of AD-1457 replace the lifecycle, so no row is added there.

**What is not tested:** the second asking of a think after a passing error of the model (S-7.7 is the same line as S-7.6, and the waits are real time); real recalls, look-ups, orders and notices, whose results are set by the test at the place where the code leaves them; what single agents read in their own `perceive`.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/view_note.py` | `names = sorted(` | `names = list(` | `test_a_label_is_made_of_ids_alone`, `test_two_rounds_of_one_room_have_one_label_until_a_new_message` |
| M2 | `src/probos/cognitive/view_note.py` | `if "" in names:` | `if False:` | `test_a_label_is_made_of_ids_alone` |
| M3 | `src/probos/cognitive/view_note.py` | `_LABEL.fullmatch(label) is None` | `False` | `test_a_note_with_a_label_that_is_not_one_is_not_taken` (`text`, `upper-case`, `short`, `newline`) |
| M4 | `src/probos/cognitive/view_note.py` | `type(label) is not str` | `False` | `test_a_note_with_a_label_that_is_not_one_is_not_taken` (`number`) |
| M5 | `src/probos/cognitive/context_ages.py` | `label = None if failed or ids is None else items_label(ids)` | `label = None if ids is None else items_label(ids)` | `test_a_label_stands_only_for_what_was_shown` (`failed-read`) |
| M6 | `src/probos/cognitive/perception_receipts.py` | `"label": reading.label if answered else None,` | `"label": reading.label,` | `test_a_label_stands_only_for_what_was_shown` (`no-answer`) |
| M7 | `src/probos/cognitive/perception_receipts.py` | `note.label if note is not None and answered else None` | `note.label if note is not None else None` | `test_a_turn_keeps_its_senders_label_when_it_was_answered` (`not-answered`) |
| M8 | `src/probos/cognitive/perception_receipts.py` | `"shown": count if answered else 0}` | `"shown": count}` | `test_a_turn_names_what_its_agent_added` (`failed`), `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take` (`failed`) |
| M9 | `src/probos/cognitive/perception_receipts.py` | `values += _added_values(added, answered=answered)` | `pass` | `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take` |
| M10 | `src/probos/cognitive/perception_receipts.py` | `*_added_values(added, answered=answered),` | `*(),` | `test_a_turn_names_what_its_agent_added`, `test_what_an_agents_own_perceive_put_in_is_one_entry` (`text`, `context`, `list`), `test_an_inner_cycle_keeps_its_count_to_itself`, `test_added_sources_cost_no_second_write_and_nothing_when_off`, `test_one_cycle_is_followed_from_its_receipt_to_its_post` |
| M11 | `src/probos/cognitive/perception_receipts.py` | `in added.counts.items() if count` | `in added.counts.items()` | `test_what_an_agents_own_perceive_put_in_is_one_entry`, `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take`, `test_an_inner_cycle_keeps_its_count_to_itself`, `test_added_sources_cost_no_second_write_and_nothing_when_off`, `test_one_cycle_is_followed_from_its_receipt_to_its_post` |
| M12 | `src/probos/cognitive/perception_receipts.py` | `"read_up_to": added.began_at,` | `"read_up_to": None,` | `test_a_turn_names_what_its_agent_added`, `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take` |
| M13 | `src/probos/cognitive/cognitive_agent.py` | `added = AddedSources(started_at) if on else None` | `added = None` | `test_a_turn_names_what_its_agent_added`, `test_what_an_agents_own_perceive_put_in_is_one_entry` (`text`, `context`, `list`), `test_an_inner_cycle_keeps_its_count_to_itself`, `test_added_sources_cost_no_second_write_and_nothing_when_off`, `test_one_cycle_is_followed_from_its_receipt_to_its_post` |
| M14 | `src/probos/cognitive/cognitive_agent.py` | `if cause.intent != "proactive_think":` | `if True:` | `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take` |
| M15 | `src/probos/cognitive/cognitive_agent.py` | `with own_stages(), noting_added(added):` | `with own_stages():` | `test_a_turn_names_what_its_agent_added`, `test_what_an_agents_own_perceive_put_in_is_one_entry` (`text`, `context`, `list`), `test_an_inner_cycle_keeps_its_count_to_itself`, `test_added_sources_cost_no_second_write_and_nothing_when_off`, `test_one_cycle_is_followed_from_its_receipt_to_its_post` |
| M16 | `src/probos/cognitive/cognitive_agent.py` | `note_perceived(observation, getattr(intent, "context", ""))` | `pass` | `test_a_turn_names_what_its_agent_added`, `test_what_an_agents_own_perceive_put_in_is_one_entry` (`text`, `context`, `list`), `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take`, `test_an_inner_cycle_keeps_its_count_to_itself` (`receipts-on`), `test_added_sources_cost_no_second_write_and_nothing_when_off` |
| M17 | `src/probos/cognitive/cognitive_agent.py` | `note_recalled(observation)` | `pass` | `test_a_turn_names_what_its_agent_added`, `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take`, `test_an_inner_cycle_keeps_its_count_to_itself`, `test_added_sources_cost_no_second_write_and_nothing_when_off`, `test_one_cycle_is_followed_from_its_receipt_to_its_post` |
| M18 | `src/probos/cognitive/cognitive_agent.py` | `result=result, added=added,` | `result=result,` | `test_a_turn_names_what_its_agent_added`, `test_what_an_agents_own_perceive_put_in_is_one_entry` (`text`, `context`, `list`), `test_an_inner_cycle_keeps_its_count_to_itself`, `test_added_sources_cost_no_second_write_and_nothing_when_off`, `test_one_cycle_is_followed_from_its_receipt_to_its_post` |
| M19 | `src/probos/cognitive/added_sources.py` | `_ADDED.reset(token)` | `pass` | `test_an_inner_cycle_keeps_its_count_to_itself`, `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same` |
| M20 | `src/probos/cognitive/added_sources.py` | `("_oracle_context", "_transcript_grounding")` | `("_oracle_context",)` | `test_a_turn_names_what_its_agent_added` |
| M21 | `src/probos/cognitive/added_sources.py` | `name not in BASE_KEYS and` | `True and` | `test_what_an_agents_own_perceive_put_in_is_one_entry` (`flag`, `empty`, `nothing`), `test_an_inner_cycle_keeps_its_count_to_itself`, `test_one_cycle_is_followed_from_its_receipt_to_its_post` |
| M22 | `src/probos/cognitive/added_sources.py` | `observation.get("context") != given_context` | `False` | `test_what_an_agents_own_perceive_put_in_is_one_entry` (`context`) |
| M23 | `src/probos/cognitive/added_sources.py` | `isinstance(value, (str, list, dict)) and bool(value)` | `bool(value)` | `test_what_an_agents_own_perceive_put_in_is_one_entry` (`flag`) |
| M24 | `src/probos/cognitive/added_sources.py` | `"thread_id", "ttl_seconds", "created_at",` | `"thread_id", "ttl_seconds",` | `test_the_base_perceive_gives_exactly_the_keys_that_are_taken_as_given` |
| M25 | `src/probos/proactive.py` | `note_added("orders", len(pending))` | `pass` | `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take`, `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same` |
| M26 | `src/probos/proactive.py` | `note_added("notices", len(standing_taken))` | `pass` | `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take`, `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same` |
| M27 | `src/probos/proactive.py` | `with noting_added(_added):  # the orders` | `with noting_added(None):` | `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take`, `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same` |
| M28 | `src/probos/proactive.py` | `with noting_added(_added):  # the notices, and what the agent adds itself` | `with noting_added(None):` | `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take`, `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same` |
| M29 | `src/probos/proactive.py` | `_added = AddedSources(time.time()) if self._perception_receipts is not None else None` | `_added = AddedSources(time.time())` | `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same` |
| M30 | `src/probos/proactive.py` | `context_parts, _read, result, _added)` | `context_parts, _read, result, None)` | `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take` |
| M31 | `src/probos/proactive.py` | `ids=[a.id for a in alerts] if _labelled` | `ids=[] if _labelled` | `test_equal_views_have_equal_labels_and_one_new_post_changes_one` |
| M32 | `src/probos/proactive.py` | `ids=[e.get("id") for e in events[:10]] if _labelled` | `ids=[] if _labelled` | `test_equal_views_have_equal_labels_and_one_new_post_changes_one` |
| M33 | `src/probos/proactive.py` | `ids=[item["post_id"] for item in context.get("ward_room_activity", ())]` | `ids=[]` | `test_equal_views_have_equal_labels_and_one_new_post_changes_one`, `test_a_view_that_lost_its_older_post_has_another_label` |
| M34 | `src/probos/ward_room_router.py` | `label=items_label([thread_id, *(` | `label=items_label([*(` | `test_two_notices_of_one_thread_have_one_label_until_a_new_post` |
| M35 | `src/probos/routers/thread_fanout.py` | `ids=(message.id for message in prior[-_FANOUT_HISTORY_LIMIT:]),` | `ids=(message.id for message in prior),` | `test_two_rounds_of_one_room_have_one_label_until_a_new_message` |
| M36 | `src/probos/cognitive/journal.py` | `shown, left_out, at_limit, label, pushed, missed, recovered` | `shown, left_out, at_limit, pushed, missed, recovered` | `test_one_cycle_is_followed_from_its_receipt_to_its_post` |
| M37 | `src/probos/cognitive/perception_receipts.py` | `was not confirmed; the think goes on` | `was not written; the think goes on` | `test_a_write_that_was_not_confirmed_may_be_there_all_the_same` |
| M38 | `src/probos/proactive.py` | `_labelled = self._perception_receipts is not None` | `_labelled = True` | `test_ages_alone_make_no_label` |
| M39 | `src/probos/cognitive/journal.py` | `if str(exc) != f"duplicate column name: {name}":` | `if True:` | `test_a_column_that_another_start_added_first_is_there` (`added-by-another-start`) |
| M40 | `src/probos/cognitive/journal.py` | `str(exc) != f"duplicate column name: {name}"` | `False` | `test_a_column_that_another_start_added_first_is_there` (`another-error`) |
| M41 | `src/probos/cognitive/context_ages.py` | `failed or ids is None else items_label(ids)` | `failed else items_label(ids or ())` | `test_ages_alone_make_no_label` |
| control | `src/probos/cognitive/added_sources.py` | `#: Where the recall puts what it found in the ship's records or its graph, and in another chat.` | `#: The keys of the look-ups.` | `none` |

Forty-one mutants and the control; no two have the same Old text. M3 and M4 share a line, as do M5 and M41, M21 and M23, and M39 and M40, which is why each is applied alone. M1 reddens the test of two notices too, except when the random ids of its three items happen to be in order, so that test is not in its row. The Red column is a reading, and names what was found, not all that could go red: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the twelve source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the cycle | `test_ad1459_labels_and_added_sources`, `test_ad1454_perception_receipts`, `test_ad1457_turn_receipts`, `test_ad1438_ward_room_read_shadow`, `test_ad1444_context_ages`, `test_ad1453_source_readings`, `test_ad1393_s1a_cycle_causes`, `test_ad1393_s1b_cycle_posts`, `test_ad1360_s1_cycle_trace`, `test_bf239_ward_room_engagement_tracking`, `test_cognitive_agent`, `test_cognitive_agent_dm_game`, `test_cognitive_agent_skills`, `test_temporal_context`, `test_ad1357_context_manifest`, `test_cognitive_journal`, `test_bf864_decision_cache_key`, `test_ad492_cognitive_correlation_ids`, `test_bf698_thread_provenance` |
| G2 the loop and the router | `test_bf1174_saved_read_position`, `test_ad1228_standing_interest_e2e`, `test_ad1393_s3a_shadow_attention_policy`, `test_bf1016_one_decision_per_think`, `test_bf1020_s4_notification_replies`, `test_ad616_router_hot_path`, `test_bf190_bf191_route_evaluate`, `test_ad629_reply_gate`, `test_bf1072_ward_room_cap_mentions_mode`, `test_ward_room_agents` |
| G3 the chats | `test_api_profile`, `test_ad914_group_chat_fanout`, `test_ad915_turn_taking_facilitator`, `test_ad961_cascade_extend`, `test_bf1093_captain_turn_converged_chat`, `test_bf1096_broadcast_cascade_every_member`, `test_ad1230_deferred_turns`, `test_ad1192_owned_steps_dm` |
| G4 the setting and the startup | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers`, `test_bf1180_retention_counts_the_time_the_ship_ran` |
| G5 scans of the whole tree, and tests that read a changed file by path | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1343_stop_seam_inventory`, `test_ad1360_s2b_direct_producer_guard`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad1337_secret_masking`, `test_ad1448_store_trace_report`, `test_ad1256_store_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_bf868_erasure_declared_fields`, `test_bf798_cache_replays_no_provenance`, `test_bf932_reply_path_timing`, `test_bf632_dm_recall_query`, `test_ad1204_approval_resumes_the_turn`, `test_ad1203_turn_provenance`, `test_ad1375_s1b_recall_and_practice` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the choice covers.** The names come from AD-1457's groups, which were searched by path, by source text and by name of the seam, and are cut to the files that this slice touches. Where AD-1458 is under it, G1 also takes `test_ad1458_reply_check`. The broad gate runs the rest.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the two of section 3 is out of date, or one of the two after its own command ran, stop and say which.

**Reviewer's checklist (properties to verify).** (a) With the setting off no record is opened, no count is kept, no label is made (also while AD-1444's ages are on), and each context, intent and prompt is what it was. (b) Each record belongs to one think: a cycle inside another has its own or none, and the one from before is put back after a return, a raise and a cancellation. (c) The added rows are in the receipt's one INSERT. (d) No column holds a text, a title, a name, or the id of a thread, a post, an order or a memory; a label that comes with an intent is 16 hex digits or the note is not taken. (e) A label is there only for what was shown, never for a read that failed, and is made of the ids of just those items. (f) The added rows have no channel, so the report of #2311 is unchanged. (g) Each text on a label agrees with section 2.2, each on an added source with section 2.3, and each on a failed write with section 2.4. (h) A receipt column that another start added first counts as added, and any other error of that step still means that no receipt is written.

## 8. Pull request paragraph

> **Receipts can now be compared, and they name what a crew member added itself.** With `proactive_cognitive.perception_receipts_enabled` on, each source in a receipt has a label that is equal when the same items were shown. Two agents that read the same thread have the same label; after one new post the next reader has another. So one can see where two views differ, without storing a word of them.
>
> A receipt also has a row for each source that the agent added: recalled memories, look-ups in the records, its own reads, orders, and notices of its standing interests. They say how many, not which.
>
> Off by default. On, it adds no read, no model call and no second write, and it changes no prompt. The journal's table gets one column, at the next start, with the setting on or off.
>
> **Limits.** A label is made of ids: an item that is edited in place keeps it, and it is no proof. A chat on an agent's page has no label, because the browser sends no ids. What was handed to the model is counted, not what it used.
>
> Texts that said a failed write of the journal leaves no row now say that it was not confirmed, because another writer's commit can still keep it. A test shows the case.
>
> AD-1459, the last slice of #2325. Refs #2325.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Done: slice S3, the last, is merged** by pull request [number], merge commit [commit] (AD-1459).
>
> - **"Every think writes a receipt, off by default and byte-identical when off":** met by AD-1454 and AD-1457, with the edges named in the comment on AD-1457. This slice changes none of them.
> - **"A receipt names each source, its position and what was left out": met.** Added now: memories, look-ups, the agent's own reads, orders and notices, by count. Their position is the time at which the agent began, and how much was not recalled is not known. Not named: what is the same kind of text in each prompt (standing orders, character, skills, state), a replayed procedure, what other agents answered to a question for memories, and what a tool returned during the think, which the tool trace has.
> - **"The #2311 count can be computed from receipts alone": stays met.** The new rows have no channel.
> - **"Two views built from the same state carry the same fingerprint, and a view built after one new post does not": met, with tests** for a proactive think, a Ward Room notice and a group chat. The fingerprint is the set of labels in a receipt, source by source. A chat on an agent's page has none, because its entries have no ids.
> - **"Erasing an item leaves no content from it in any receipt": met,** tested with the Captain's own erase of a thread, and for the texts of memories, orders and reads.
> - **One timeline for each agent:** a test takes the cycle id of a receipt and finds the cause, the model call and the post under it.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Corrected on the way:** the plan took the newest item of each source for the fingerprint. A view that lost its older post has the same newest item, so the label takes all shown ids.
>
> **What this issue does not give:** a proof that nothing was altered (the epic #2310), and a screen (#2318).
>
> **For the Captain: one setting, not urgent, and the same as before.** `proactive_cognitive.perception_receipts_enabled: true` in `config/system.yaml`, then a restart. It changes no prompt and no reply. To see it, post in the Ward Room and open `GET /api/journal/perception-receipts`: the agents that got the notice have the same `label` in the row `thread`, and a row `memories` says how many memories each recalled.

The orchestrator then ends #2325, with its "Done when" boxes ticked from this comment, and marks R3 on #2333 as done by this pull request.

## 9a. For #2333

No new finding. R3 of AD-1457's block is done here. R1 (a room with more than 1,000 messages shows old ones) and R2 (a count beyond 64 bits) stay there: this slice changes neither read nor count.

## 10. Acceptance criteria

- [ ] **Issue line 4** (T-1: `test_equal_views_have_equal_labels_and_one_new_post_changes_one`, `test_two_notices_of_one_thread_have_one_label_until_a_new_post`, `test_two_rounds_of_one_room_have_one_label_until_a_new_message`).
- [ ] **Issue line 2, for what the agent adds** (T-1: `test_a_turn_names_what_its_agent_added`, `test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take`).
- [ ] **Issue line 5, for the new rows and the label** (the same two, and `test_a_note_with_a_label_that_is_not_one_is_not_taken`).
- [ ] **Issue line 1, off** (T-1: `test_added_sources_cost_no_second_write_and_nothing_when_off`, `test_off_nothing_is_counted_and_on_the_agent_is_given_the_same`).
- [ ] One cycle is followed from its receipt to its post (T-1: `test_one_cycle_is_followed_from_its_receipt_to_its_post`).
- [ ] No text in `src/` says that a failed write of these tables leaves no row (the searches of section 14, run again on C1).
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows 18 paths: this contract, twelve under `src/`, two under `docs/`, three under `tests/`. `config/system.yaml` is not among them.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 72 SEARCH/REPLACE blocks: 70 edit blocks and 2 trackers (Q-GK1, Q-GK2). The edit blocks: 62 in `src/` (S-2 six, S-3 four, S-4 seventeen, S-5 seven, S-6 seven, S-7 thirteen, S-8 two, S-9 one, S-10 two, S-11 two, S-12 one), 8 in `tests/` (T-2 three, T-3 five). Two new files beside this contract (S-1, T-1), which are not counted as edit blocks.

- **Paths:** 18 in C1, four in C2, 22 in all. C1 is this contract; `src/probos/cognitive/added_sources.py`, `src/probos/cognitive/view_note.py`, `src/probos/cognitive/context_ages.py`, `src/probos/cognitive/perception_receipts.py`, `src/probos/cognitive/journal.py`, `src/probos/cognitive/cognitive_agent.py`, `src/probos/proactive.py`, `src/probos/ward_room_router.py`, `src/probos/routers/thread_fanout.py`, `src/probos/config.py`, `src/probos/routers/journal.py`, `src/probos/cognitive/ward_room_read_shadow.py`; `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`; `tests/test_ad1459_labels_and_added_sources.py`, `tests/test_ad1454_perception_receipts.py`, `tests/test_ad1457_turn_receipts.py`.
- **Generated:** 2 in C1, each by its command of section 3 in this order: `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders: 2, one in each tracker block.
- **Tests:** T-1 19 functions, 34 cases (30 red, 4 green on the base); two existing test files change, by 3 and 5 blocks; slow 0.
- **Mutants:** 41 (M1 to M41), control 1.
- **Focused groups:** 6 (G1 to G6), with 19, 10, 8, 8, 22 and 1 files.
- **Items for #2333:** 0 new; R3 is done.

**Batching:** it goes on top of gate D's head (AD-1457, then AD-1458 if it is ready) and can share that gate. What both edit is in the table of section 3.

## 11. What this does not change

What a think is shown, and each prompt; who answers, and when; the three sources of a proactive receipt and their counts; the counter of #2311 and its report; the cause of a cycle; the order of the start and the stop; retention and how the journal is pruned; the erase; recall, orders and standing interests; the key of a kept decision; the chat route and the shell; tools; trust; the screens; `config/system.yaml`. A proactive think that could read none of its three sources still has no receipt (AD-1454), so what it added is not named either.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01)

Read with Read and Grep in two trees. **AD-1457:** `G:\tmp\bld-ad1457g`, tree `832af94610e3e22187a6c4fca32ee54de2fd3e4b`, commit `8549f98b8bf81b040ead50a528f45df6e120e5ed`. **AD-1458:** `G:\tmp\bld-ad1458c`, tree `48ed4122649fb9ec8d63b1039cc068e3edda5273`, commit `93f02670271eea4b3a5924a5acacdbae5c68b8bd`. Lines are those of the first.

| Claim | Evidence (file: search string) |
|---|---|
| the gather has the ids | `bridge_alerts.py:131` `id: str`; `proactive.py` `"post_id": item.get("post_id", item.get("id", "")),` in each of its Ward Room lists; an event is a row of the log with `id` |
| one place notes a reading, and one class is built | `context_ages.py:141` `SourceReading(read_at, failed, up_to)`; one test builds it, by an alias (section 14) |
| readings are noted for the ages too | `proactive.py` `return self._context_ages or self._perception_receipts is not None` |
| a duplicate column has its own text, and the exception of SQLite reaches the caller | `sqlite3AddColumn` in SQLite's `src/build.c`: `"duplicate column name: %s"`; `aiosqlite/core.py:75` passes the exception on. The error code is the general one, so the text is what tells |
| the gather has one caller | `proactive.py:1628` `await self._gather_context(` |
| the agent is asked in two places of the loop | `proactive.py:1706`, `:1718` `await agent.handle_intent(intent)` |
| a proactive think's memories are put on the observation | `cognitive_agent.py:12285` `for key in ("recent_memories", "_source_framing"):` |
| look-ups land in two keys | `cognitive_agent.py` `observation["_oracle_context"] = oracle_text`, `= graph_text`, `observation["_transcript_grounding"] = _excerpt` |
| a tool's look-up during the think writes the first key too, after the count | `cognitive_agent.py:6237` `observation["_oracle_context"] = formatted` |
| what the base perceive gives | `cognitive_agent.py:3286-3305` |
| agents with reads of their own | `await super().perceive(intent)`: 14 lines in `src/probos`, two of them in `agent_designer.py`; among them `scout.py:439`, `diagnostician.py:83`, `architect.py:241`, `builder.py:2341`, `organizer_agents.py:166`, `web_agents.py:617` |
| a flag is no read | `counselor.py:2923` `obs["handled"] = True` |
| the group chat shows the last messages of `prior` | `thread_fanout.py:209` `recent = prior[-_FANOUT_HISTORY_LIMIT:]` |
| a history from the page has no ids | `_build_session_history` gives `{"role": label, "text": m.body}`; `AgentChatRequest.history` is `list[dict[str, str]]` |
| the columns are added at the start, one by one | `journal.py` `for name, statement, _default in _RECEIPT_COLUMNS:` |
| a missing column in a row gets its default | `journal.py:823` `rows = [{**_RECEIPT_DEFAULTS, **row} for row in rows]` |
| a prune removes by a count that it took before | `journal.py`, `prune`: `excess = (row[0] if row else 0) - max_rows`, then `DELETE FROM ward_room_reads WHERE rowid IN`; `runtime.py` `_journal_prune_loop`; `emergence.py` `class CognitiveJournalConfig` (14 days, 500,000 rows, 3600 seconds), and the same in `config/system.yaml` |
| the gather gives no ids with a failed read | `proactive.py` `_read_at, failed=True)`: three calls |
| ALTER TABLE is not in the trace report | `scripts/check_store_traces.py:573` `"ALTER TABLE is not looked at. ` |

## 14. Absence Verified (2027-01-01, in AD-1458's tree unless said)

| Claim | Search | Found | Holds |
|---|---|---|---|
| no writer of the journal rolls back | `(?i)rollback` in `src/probos/cognitive/journal.py` | 1: `:790`, a docstring that says that it issues none | yes |
| no test pins a text that R3 changes | `did not keep the row`, `read counts were not recorded`, `receipt of .* was not written` in `tests/*.py` | 0 | yes |
| the error text stands in three places | `did not keep the row` in `src/probos` | `perception_receipts.py:156`, `:205`, `ward_room_read_shadow.py:165` | yes, S-4.10, S-4.13, S-12.1 |
| `recent_memories` is set on the observation in three places | `recent_memories` in `cognitive_agent.py` | writes at `:12285-12287`, `:12859`, `:12893`; the others read | yes, all before the count |
| no `prompts/ad-1459-*.md` before this | `ls` | 0 | yes |
| outside T-1 one test builds or compares a whole reading | `SourceReading`, `_ages\(\)`, `READINGS`, `_source_readings`, `read_up_to`, `context_ages`, `\.label\b` in `tests/`, in the first candidate's tree `33ab4fd75437306217c3194583ea011b46dbc0ad` | `test_ad1453_source_readings.py:182` (the alias) and `:190-194` (three readings, with ages on and receipts off); its other uses are `note` without ids and `keep`; the tests of AD-1454 and AD-1457 read rows | yes, and it stays as it is (S-7.13) |

## 15. Prior Art and Blind Spots

**Internal.** The label goes back to the issue's own design line 6 and to AD-1365's chained log, which this slice does not touch. The record in a context variable follows `cycle_trace.bind_cycle` (AD-1360) and `own_stages` (AD-1390), at the same seam.

**External.** One look-up, for the text of an error in SQLite's source (section 13); otherwise this is plumbing of ProbOS's own journal. A short hash over sorted ids is a common form of a set fingerprint and needs no library. No entry of `docs/research/reference-projects.md` was examined.

**Blind spots, considered.**

- **A filtered post.** An agent's own posts and threads that it answered are not shown to it, so a new one of these leaves its view and its label as they were. That is right: the view did not change.
- **Two agents and one thread.** They have the same label for the notice and not for their Ward Room source if one of them had answered a thread.
- **A look, then an act.** The columns: S-5.7. The record of added sources is put back by the token of its own scope. Each label is made from the same local list that is shown. One think looks for the writer more than once; the startup sets it, and if it came or went in between, the receipt would lack labels or added rows, or not be there, and no row would be wrong.
- **The order of items** is not in the label. No source is shown in two orders today.
- **Size.** Section 2.5. If rows go sooner than wanted, `cognitive_journal.max_rows` is the lever, and it is there already.
- **Considered, deferred:** ids for the chat on an agent's page, which needs a change of what the browser sends; labels for memories, which change with each recall and would say little.
