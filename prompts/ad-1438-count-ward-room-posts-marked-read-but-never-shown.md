# AD-1438: count Ward Room posts marked read but never shown

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30, after round 1 of the review (Q-6, Q-7, Q-8, Q-9, Q-11, T-1 and the mutation table) and again after round 2 and BF-1174's round 1 (Q-3, Q-5, Q-6's comment, Q-8, Q-11's docstring, the new Q-12, T-1, three mutants; what the table holds while the setting is off), and after round 3, in prose only (Q-11's docstring, sections 2.2, 2.3, 6, 8, 9 and 13: the bound of 500 items, what the report still holds, and one more limit; the route that marks a channel read is a `PUT`, not a `POST`), and after round 4, in prose only
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2311 (epic #2310). It stays open after this change: section 9.
**Dependencies:** none. BF-1174 (#2312) stacks on this one; both ship in one batch, this one first. **Base:** commit `e3e552d15b348ad47a812b3df0c978f81b282bcb`, tree `6c7b7e8eeb56fdf23318ea27a6725b6eb4351634`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1438, given by the orchestrator (`scripts/ad_ceiling.py`, run again for this draft: ceiling AD-1437, next AD-1438).
**Kind:** one setting (off), two small new modules, ten source files edited, one table in the cognitive journal, one read-only route. **Size:** 30 edit blocks in `src/` (10 files), 2 new source files, 5 edit blocks in three test files, 2 tracker blocks, 1 new test file of 25 functions (35 cases).

Design: holds: the count is taken from the marker itself. The loop reads the agent's saved positions before it gathers and again when the think has ended, and asks the Ward Room which posts lie between. It does not depend on the arithmetic of the code that moves the marker, so the same counter can judge the repair of #2312.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

An agent's Ward Room read marker moves past posts that the agent was never shown (#2312). The reproduction shows that the code does this. Nobody knows how often it happens on the vessel, because live push delivers many posts by another way. #2311 asks for that number first, with no change of behaviour.

## 2. Decisions

### 2.1 Is the premise true, and how far does it reach

Yes. The marker is moved by `update_last_seen` (`ward_room/messages.py:824-833`), which stores the current time and gets only an agent and a channel. It cannot know what was shown.

| Question | Answer on the Base |
|---|---|
| Who moves a marker | three calls in `_gather_context` (`proactive.py:2426`, `:2464`, `:2498`) and the `PUT` route (`routers/wardroom.py:459-464`). Nothing else in `src/` |
| When, against the think | before it: `_think_for_agent` gathers at `:1423` and returns for idleness at `:1440` or for a missing qualification at `:1444` |
| Who reads a marker | `get_unread_counts` (`messages.py:860-875`): the route at `routers/wardroom.py:419` and the chain's query step (`cognitive/sub_tasks/query.py:126`) |
| What the agent is shown | `context["ward_room_activity"]`, each item with a `post_id` (`proactive.py:2409-2495`) |
| What the filters leave out on purpose | the agent's own posts, and threads the router recorded as answered (`:2421-2422`, `:2456-2457`, `:2476-2477`) |
| How else a post reaches an agent | the router's `ward_room_notification` (`ward_room_router.py:788-857`): the thread's opening and its last five replies |

**Four things that reading adds to the issue.**

1. **A post counted at a failed or skipped think can still be shown later.** Today's read looks back one cooldown, not to the marker, so a second think within that cooldown shows it again. A plain sum would be too high. The counter takes such a miss back (`recovered`).
2. **The router forgets that an agent answered after 600 seconds** (`ward_room_router.py:193-198`). The Ward Room does not: an answer is a post by the agent in that thread, later than the item. The counter uses both.
3. **A channel's row in the department read is marked only `if activity`** (`:2408`), so an empty department read moves nothing. The counter sees only markers that moved, so this needs no special case.
4. **A think that the agent sheds looks like an answer.** When no slot is free and the queue is full, `handle_intent` returns `success` with `[NO_RESPONSE]` and never enters the cognitive cycle (AD-672, `cognitive/cognitive_agent.py:8731-8744`). The same `except ValueError` takes a ValueError from inside the cycle. In both cases no answer was made. Counted as an answer, a shed think would credit posts that no model saw, and most of all when the ship is busy.

### 2.2 The change

**Where it is counted** (settled in the consult; the code agrees): in `_think_for_agent`. A counter inside `update_last_seen` cannot know what was shown, and it cannot see that the think was skipped.

**How the two ends are found.** Ranked by correctness, independence and size:

1. **Chosen: read the saved positions before and after, and list the posts between.** Two small reads. `_gather_context` is not touched, so its behaviour cannot move. The same counter then judges #2312's repair without trusting it.
2. Have `_gather_context` report what it marked. Three more edits in code that must stay as it is, and the measurement would repeat the reasoning it is meant to check.
3. Wrap `update_last_seen`. It cannot tell shown from not shown.

**Where the counts go.** The week's numbers must be readable from the live vessel afterwards:

1. **Chosen: a table in the cognitive journal, `ward_room_reads`, with a read-only route.** The precedent is AD-1393 S3a (`crew_attention_shadow`). The store is already declared (`cognitive/storage_declarations.py:69-91`), pruned (by default after 14 days, more than the week) and backed up; a restart loses nothing that was written. The epic also puts perception receipts in the journal (#2325). Ids, counts and a time; no text.
2. A periodic log summary. Smaller, but a restart loses the open period, and the week would have to be put together from text.
3. A table in `ward_room.db`. A measurement inside the store it measures, and one with no row limit for it.
4. A file written at shutdown. A hard stop loses the week.

**How a miss is taken back.** A report covers a window, so a miss and its correction must fall in the same window. Otherwise the correction of an old miss hides a new one. Ranked:

1. **Chosen: a row of its own, with the time of the row that recorded the miss** (`outcome` is `recovery`, the other counts are 0), in the same INSERT as the think's rows. The table stays append-only, as the journal's class says of itself. Every read and the prune act on `at` alone, so they treat both rows alike without knowing of it. A correction whose miss is already pruned is old too, and the next prune takes it.
2. An UPDATE of the row that recorded the miss. One row fewer, but it is the first UPDATE of a measurement here, it needs a second journal method and an index on agent, channel and time, and a write of two statements can be kept by half.
3. The correction at the time it happens (the first draft). Wrong: see above.

What the counter remembers follows the journal: a miss is remembered only after its row was kept, and a correction waits until its row was kept. Corrections of all agents are written with the next think of any agent, whatever channels that agent belongs to, at most 64 posts with each think. They are bounded in memory as the misses are.

**The setting.** One value for both items: `proactive_cognitive.ward_room_read_positions`, `off` or `count` here; BF-1174 adds `saved`, which repairs and counts. Ranked: (1) one field with a mode, as `group_chat.independent_convergence` is: the repair cannot be turned on without the measurement that must read zero, and no new true/false flag is added to the flag manifest; (2) two flags: four combinations, one of which (repair without count) nobody wants; (3) the counter's flag beside `crew_attention_shadow`: right for the table, wrong for the repair.

**How a shed think is told from an answer.** The shed path sets one key in `IntentResult.metadata`, which is there for facts about how a result was made (`types.py:88-104`). One helper of the loop, `_was_answered`, reads it; the counter uses it here and BF-1174 uses it for its save. The outcome is `failed` (no answer), not `skipped`: the loop did ask, and a cycle that broke with a ValueError may have reached the model. Not taken: reading the missing cycle id of a shed result as the sign (it says nothing by itself, and a cycle without an id would be taken for a shed one); `success=False` (every caller of a shed intent would see a failure).

**How much is listed.** At most the newest 500 items of a channel's window (`MAX_WINDOW_ITEMS`), so one think holds a bounded amount in memory whatever the window. The limit is in the one method that both items use. In `count` mode only the counter lists. With BF-1174 the read lists too, at an earlier moment, and the two lists can differ; BF-1174 hands the counter what its read found.

Heavier designs not taken: a buffer with a flush loop (at most a few rows for each think; one write is enough); a row for each post (counts answer the question); an event type (nobody would listen).

**What is counted.** Per think, agent and channel, over the items that still waited for the agent (not deleted, not its own, not answered):

| Column | Meaning |
|---|---|
| `items` | all of them between the two positions |
| `shown` | in the context of a think that ended with an answer, `[NO_RESPONSE]` included |
| `left_out` | not shown, and the agent was told so. Always 0 until BF-1174 |
| `pushed` | not shown, but the router's notice to this agent was admitted and its context held the text of the post |
| `missed` | none of these |
| `recovered` | only in a `recovery` row: how many of the misses recorded at this row's time were shown or pushed since |

**What the report means.** `never_shown` = `missed` minus `recovered`: the posts passed within the window that the agent has not been shown or pushed up to now. It is about the time of the miss, so the figure of a window that has ended can still fall when such a post is shown later. It cannot fall because of a miss outside the window. `missed_no_think` is the part of `missed` from skipped or failed thinks (case D), before any correction: a post counted there may be in `recovered` too.

**What `pushed` does not say.** It says that the notice was admitted for dispatch, not that the agent read it. A notice holds the thread's opening and its last five replies. The post that set it off can stand before those, because the router waits and then routes one author's post after another; it is then not in the notice and not counted as pushed.

### 2.3 Out of scope, recorded

- The consistency test and the two baseline runs of #2311. They are a later item (Ship Trials).
- A marker that somebody moves through the `PUT` route while a think runs is counted as if the loop moved it. Rare; not told apart.
- If `_gather_context` raises after it moved a marker, that think is not settled. Its Ward Room part contains its own errors (`proactive.py:2501`), so this needs an error in a later part.
- **Where the number can be too high.** The memory of misses, pushes and corrections not yet written is in the process. After a restart, a miss from before it cannot be taken back. The same holds for a write that is cancelled.
- **Another way to be too high: the router forgets during the think.** Today's read leaves out a thread that the router remembers as answered. An event-triggered eviction pass, run at most once per minute, removes answers at least 600 seconds old (`ward_room_router.py:193-204`, `:469`). When this happens between the read and the settle, a post made after the agent's last post in that thread counts as missed, although the router had counted the thread as answered. In `count` mode the post was in fact passed and never shown, so it stays in the number. BF-1174 hands the counter what its read left out for this reason.
- **Where it can be too low.** A think that is interrupted after its marker moved and before it is settled leaves no row (a stop of the vessel, a cancellation). Neither does a think whose rows the journal did not keep; that one is logged.
- **Also too low: more than 500 items in one window.** Count mode counts only the newest 500 items per channel and window and undercounts larger windows. The rest is in no column. With `count` a window is the time since the agent's last gather, so this needs a long absence.
- A shed think still counts as silence in two older places: the trust credit for restraint (`trust_no_response_weight`, `proactive.py:1554-1563`) and the silent cap of standing interests (`_settle_standing_interest_notices`, whose docstring says that the two look the same). Both are older than this item and stay as they are; the new key would let a later item tell them apart.
- An INSERT that ran and whose commit raised returns 0, and a later commit by another writer may still publish its rows. A correction would then be written twice. The shadow table of AD-1393 has the same limit (`cognitive/journal.py:689-721`); it needs a commit that raises.
- The row cap drops the oldest rows. A cut that falls between a miss and its correction, which have one time, can leave the correction alone. The age limit cannot do this.
- A database that is locked for the whole of start-up can still stop it at the older tables of the journal, which this change leaves as they are. The new table does not add to that.

### 2.4 Consumers and tests

| Who | What happens |
|---|---|
| `tests/test_proactive.py:861-940`, `:1728-1821`; `tests/test_ward_room.py` | nothing: they pin today's marking, which stays |
| `tests/test_bf903_ward_room_scope.py` | **grows**: two new guarded reads (T-4) |
| `tests/test_ad1270e1_config_facade.py:1618` | **changes**: one more field, 1944 to 1945 (T-2) |
| `tests/test_ad1152_agentic_correlation.py:291` | **changes**: the new field is taken off before its digest (T-3) |
| `tests/fixtures/ad1346_store_census.py` | nothing: the journal is one row for the whole file (`:121`), and no new write scope appears in `messages.py` or `threads.py` |
| `tests/test_ad1228_standing_interest_e2e.py:289` | nothing: it pins `success` and `[NO_RESPONSE]` of a shed result, which stay |
| other readers of `IntentResult.metadata` | nothing: each reads its own keys (`cognitive/action_accounting.py:137`, `routers/agents.py:2933`, `:3963-3968`) |
| `ui/` | nothing: no reader of the new table or route |

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, Q-1 to Q-12, T-1 to T-4, and the two generated files below, subject `AD-1438: count Ward Room posts marked read but never shown (#2311)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #2311.`

**Generated files (C1), after Q-1:**

| File | Generator | What it must write |
|---|---|---|
| `docs/development/config-reference.md` | `PY scripts/gen_config_reference.py` | one row in the `proactive_cognitive` table |
| `docs/development/config-facade-baseline.yaml` | `PY scripts/check_config_facade.py --update-baseline` | one line under `ProactiveCognitiveConfig`, the counts that follow from it, and the `schema_sha256` rows of `ProactiveCognitiveConfig` and `SystemConfig` |

`docs/development/config-profiles.yaml` does not change: it lists true/false flags only.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test outside T-2 to T-4 that needs a change to pass; a generated file with any other difference.

### Q-1: `src/probos/config.py` (one block, base `:3276-3279`)

SEARCH:
```python
            "AD-1228: the shortest time between two notices from one standing interest."
        ),
    )
```
REPLACE:
```python
            "AD-1228: the shortest time between two notices from one standing interest."
        ),
    )
    ward_room_read_positions: Literal["off", "count"] = Field(
        default="off",
        description=(
            "AD-1438: off counts nothing. count records, per think, how many Ward Room posts an agent's read marker "
            "passed without the agent being shown them, in the cognitive journal's ward_room_reads table (read it at "
            "/api/journal/ward-room-reads). It changes no marker and no prompt."
        ),
    )
```

### Q-2: `src/probos/ward_room/messages.py` (one block, base `:835`)

SEARCH:
```python
    async def get_channel_subscriber_ids(self, channel_id: str) -> set[str]:
        """AD-621: Return agent IDs subscribed to a channel."""
```
REPLACE:
```python
    async def get_last_seen(self, agent_id: str) -> dict[str, float]:
        """AD-1438 (#2311): the agent's saved read position in each channel it belongs to (channel id -> time)."""
        if not self._db:
            return {}
        async with self._db.execute(
            "SELECT channel_id, last_seen FROM memberships WHERE agent_id = ?", (agent_id,),
        ) as cursor:
            return {row[0]: row[1] async for row in cursor}

    async def get_channel_subscriber_ids(self, channel_id: str) -> set[str]:
        """AD-621: Return agent IDs subscribed to a channel."""
```

### Q-3: `src/probos/ward_room/threads.py` (two blocks, base `:15`, `:501-502`)

SEARCH:
```python
from probos.ward_room.models import WardRoomThread, extract_mentions
```
REPLACE:
```python
from probos.ward_room.models import WardRoomThread, extract_mentions
from probos.ward_room.unread import MAX_WINDOW_ITEMS  # AD-1438 (#2311)
```

SEARCH:
```python
        items.sort(key=lambda x: x["created_at"], reverse=True)
        return items[:limit]
```
REPLACE:
```python
        items.sort(key=lambda x: x["created_at"], reverse=True)
        return items[:limit]

    async def list_items_between(
        self, agent_id: str, channel_id: str, after: float, up_to: float,
    ) -> list[dict[str, Any]]:
        """AD-1438 (#2311): each thread and post of a channel made after ``after`` and at or before ``up_to``, oldest first.

        At most the newest ``MAX_WINDOW_ITEMS`` of them: a list of that length may leave older ones out. ``answered`` is
        True when ``agent_id`` posted in the item's thread after the item was made. A deleted post is listed with
        ``deleted`` True, because it moved its thread's ``last_activity`` too. Ids, authors and times; no text.
        """
        if not self._db:
            return []
        window = (channel_id, after, up_to)
        async with self._db.execute(
            "WITH newest AS ("
            "  SELECT t.id AS post_id, t.id AS thread_id, t.author_id AS author_id, t.author_callsign AS author, "
            "         t.created_at AS made, 0 AS deleted "
            "  FROM threads t WHERE t.channel_id = ? AND t.created_at > ? AND t.created_at <= ? "
            "  UNION ALL "
            "  SELECT p.id, p.thread_id, p.author_id, p.author_callsign, p.created_at, p.deleted "
            "  FROM posts p JOIN threads t ON t.id = p.thread_id "
            "  WHERE t.channel_id = ? AND p.created_at > ? AND p.created_at <= ? "
            "  ORDER BY 5 DESC, 1 DESC LIMIT ?) "
            "SELECT n.post_id, n.thread_id, n.author_id, n.author, n.made, n.deleted, "
            "       EXISTS(SELECT 1 FROM posts o WHERE o.thread_id = n.thread_id AND o.author_id = ? "
            "              AND o.deleted = 0 AND o.created_at > n.made) "
            "FROM newest n ORDER BY n.made, n.post_id",
            (*window, *window, MAX_WINDOW_ITEMS, agent_id),
        ) as cursor:
            return [
                {
                    "post_id": row[0], "thread_id": row[1], "author_id": row[2], "author": row[3],
                    "created_at": row[4], "deleted": bool(row[5]), "answered": bool(row[6]),
                }
                async for row in cursor
            ]
```

### Q-4: `src/probos/ward_room/service.py` (one block, base `:544-545`)

SEARCH:
```python
    async def get_channel_subscriber_ids(self, channel_id: str) -> set[str]:
        """AD-621: Agent IDs subscribed to a channel."""
```
REPLACE:
```python
    async def get_last_seen(self, agent_id: str) -> dict[str, float]:
        """AD-1438 (#2311): the agent's saved read position in each channel it belongs to."""
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "get_last_seen")  # BF-903
        return await self._messages.get_last_seen(agent_id)

    async def list_items_between(
        self, agent_id: str, channel_id: str, after: float, up_to: float,
    ) -> list[dict[str, Any]]:
        """AD-1438 (#2311): the threads and posts of a channel in a window, as ids, authors and times."""
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "list_items_between")  # BF-903
        return await self._threads.list_items_between(agent_id, channel_id, after, up_to)

    async def get_channel_subscriber_ids(self, channel_id: str) -> set[str]:
        """AD-621: Agent IDs subscribed to a channel."""
```

### Q-5: new file `src/probos/ward_room/unread.py`

```python
"""AD-1438 (#2311): which items of a channel still wait for an agent."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from typing import Any, Final, Protocol

#: The most items ``WardRoomService.list_items_between`` lists for one channel: the newest of its window.
MAX_WINDOW_ITEMS: Final = 500


class ResponseLog(Protocol):
    """What the Ward Room router remembers of the threads an agent answered (BF-198; it forgets after 600 s)."""

    def has_agent_responded(self, agent_id: str, thread_id: str) -> bool: ...


def awaiting_items(
    items: Iterable[dict[str, Any]], *, agent_id: str, own: Collection[str], router: ResponseLog | None,
) -> list[dict[str, Any]]:
    """The items of ``WardRoomService.list_items_between`` the agent has neither written nor answered, in their order.

    ``own`` holds the names the agent posts under (BF-032). An item is answered when the agent posted in its thread
    after it, or when ``router`` remembers a response of the agent in that thread.
    """
    waiting: list[dict[str, Any]] = []
    for item in items:
        if item["deleted"] or item["answered"]:
            continue
        if item["author_id"] in own or item["author"] in own:
            continue
        if router is not None and router.has_agent_responded(agent_id, item["thread_id"]):
            continue
        waiting.append(item)
    return waiting
```

### Q-6: new file `src/probos/cognitive/ward_room_read_shadow.py`

```python
"""AD-1438 (#2311): how many Ward Room posts an agent's read marker passed without the agent being shown them.

``ProactiveCognitiveLoop._think_for_agent`` takes the agent's saved positions with ``positions`` before it gathers its
context and hands them to ``settle`` when the think has ended or was skipped. ``settle`` reads the positions again,
lists the items each marker passed, and writes one journal row per channel with something to say (``ward_room_reads``).
The Ward Room router tells it which posts it pushed to whom (``note_pushed``).

A post missed once and shown or pushed later is taken back by a row of its own, which carries the time of the row that
recorded the miss. A report over a window of time thus holds both or neither.

It changes no marker and no prompt. ``positions`` and ``settle`` contain every ``Exception``: the first is logged at
WARNING and later ones at DEBUG. What it remembers is in this process and bounded, and it follows the journal: a miss is
remembered, and a correction forgotten, only once the journal has kept the row.
"""

from __future__ import annotations

import logging
import time
from collections import Counter, OrderedDict
from collections.abc import Callable, Collection, Iterable
from typing import TYPE_CHECKING, Any, Final

from probos.ward_room.unread import ResponseLog, awaiting_items

if TYPE_CHECKING:
    from probos.cognitive.journal import CognitiveJournal
    from probos.ward_room import WardRoomService

logger = logging.getLogger(__name__)

#: How a think ended: with an answer ([NO_RESPONSE] is one), before the loop asked the agent, or without an answer (a
#: think that the agent shed, AD-672, is one of these).
READ_THOUGHT: Final = "thought"
READ_SKIPPED: Final = "skipped"
READ_FAILED: Final = "failed"
#: The outcome of a row that takes misses back. Its time is that of the row that recorded them; its other counts are 0.
READ_RECOVERY: Final = "recovery"
#: Pushes, misses and corrections not yet written, kept in memory; past this the oldest of each is forgotten.
MAX_REMEMBERED: Final = 50_000
#: Corrected posts written with one think, so that its INSERT stays small after a time when the journal kept nothing.
MAX_CORRECTIONS: Final = 64

_COUNTS: Final = ("items", "shown", "left_out", "pushed", "missed", "recovered")


def _row(at: float, agent_id: str, channel_id: str, outcome: str, **counts: int) -> dict[str, Any]:
    """One row for ``CognitiveJournal.record_ward_room_reads``; a count that is not given is 0."""
    ids = {"at": at, "agent_id": agent_id, "channel_id": channel_id, "outcome": outcome}
    return {**ids, **dict.fromkeys(_COUNTS, 0), **counts}


class WardRoomReadShadow:
    """Counts, per agent and channel, what the read marker passed and what became of it."""

    def __init__(
        self, *, journal: CognitiveJournal, ward_room: WardRoomService, clock: Callable[[], float] = time.time,
    ) -> None:
        self._journal = journal
        self._ward_room = ward_room
        self._clock = clock
        # Each key is (agent, post). A miss is (channel, the time of the row that recorded it).
        self._pushed: OrderedDict[tuple[str, str], None] = OrderedDict()
        self._missed: OrderedDict[tuple[str, str], tuple[str, float]] = OrderedDict()
        self._recovered: OrderedDict[tuple[str, str], tuple[str, float]] = OrderedDict()  # taken back, not yet written
        self._failed = False

    def note_pushed(self, agent_id: str, post_ids: Iterable[str]) -> None:
        """The router's notice to ``agent_id`` was admitted and carried these posts."""
        for post_id in post_ids:
            if not post_id:
                continue
            key = (agent_id, post_id)
            self._recover(key)
            self._remember(self._pushed, key, None)

    async def positions(self, agent_id: str) -> dict[str, float] | None:
        """The agent's saved positions, or None when they could not be read (that think is then not counted)."""
        try:
            return await self._ward_room.get_last_seen(agent_id)
        except Exception:
            self._warn("the read positions of %s could not be taken", agent_id)
            return None

    async def settle(
        self,
        agent_id: str,
        before: dict[str, float],
        *,
        outcome: str,
        own: Callable[[], Collection[str]],
        shown: Collection[str],
        router: ResponseLog | None,
        left_out: Collection[str] = frozenset(),
    ) -> None:
        """Count what each marker passed since ``before``, and write the corrections that wait, of any agent.

        ``own`` gives the names the agent posts under. It is called in here, so that a lookup that raises costs the
        count and not the think. ``left_out`` holds the posts the agent was told it was not shown (BF-1174, #2312).
        """
        try:
            for post_id in shown:
                self._recover((agent_id, post_id))
            names = own()
            now = self._clock()
            after = await self._ward_room.get_last_seen(agent_id)
            rows: list[dict[str, Any]] = []
            missed: dict[tuple[str, str], tuple[str, float]] = {}
            for channel_id, old in before.items():
                new = after.get(channel_id, old)
                if new <= old:
                    continue
                items = await self._ward_room.list_items_between(agent_id, channel_id, old, new)
                waiting = awaiting_items(items, agent_id=agent_id, own=names, router=router)
                if not waiting:
                    continue
                counts, unseen = self._tally(agent_id, waiting, shown, left_out)
                rows.append(_row(now, agent_id, channel_id, outcome, **counts))
                missed.update({(agent_id, post_id): (channel_id, now) for post_id in unseen})
            await self._write(rows)
            for post, miss in missed.items():
                self._remember(self._missed, post, miss)
                if post in self._pushed:  # its notice went out while the rows were written
                    self._recover(post)
        except Exception:
            self._warn("the read counts of %s could not be settled", agent_id)

    async def _write(self, rows: list[dict[str, Any]]) -> None:
        """Write ``rows`` and the oldest corrections that wait, in one call. Raises unless the journal says that it kept
        every row; the corrections then wait again. After a cancellation they do not, because the rows may be there."""
        taken = [self._recovered.popitem(last=False) for _ in range(min(len(self._recovered), MAX_CORRECTIONS))]
        sums = Counter((agent_id, channel_id, at) for (agent_id, _post_id), (channel_id, at) in taken)
        rows = rows + [
            _row(at, agent_id, channel_id, READ_RECOVERY, recovered=count)
            for (agent_id, channel_id, at), count in sums.items()
        ]
        if not rows:
            return
        try:
            if await self._journal.record_ward_room_reads(rows) != len(rows):
                raise RuntimeError("the journal did not keep the rows")
        except Exception:
            for held in taken:
                self._remember(self._recovered, *held)
            raise

    def _tally(
        self, agent_id: str, waiting: list[dict[str, Any]], shown: Collection[str], left_out: Collection[str],
    ) -> tuple[dict[str, int], list[str]]:
        """The counts of one channel's waiting items, and the ids of the missed ones."""
        counts = {"items": len(waiting), "shown": 0, "left_out": 0, "pushed": 0, "missed": 0}
        unseen: list[str] = []
        for item in waiting:
            post_id = item["post_id"]
            if post_id in shown:
                counts["shown"] += 1
            elif post_id in left_out:
                counts["left_out"] += 1
            elif (agent_id, post_id) in self._pushed:
                counts["pushed"] += 1
            else:
                counts["missed"] += 1
                unseen.append(post_id)
        return counts, unseen

    def _recover(self, key: tuple[str, str]) -> None:
        miss = self._missed.pop(key, None)
        if miss is not None:
            self._remember(self._recovered, key, miss)

    @staticmethod
    def _remember(memory: OrderedDict[tuple[str, str], Any], key: tuple[str, str], value: Any) -> None:
        memory[key] = value
        if len(memory) > MAX_REMEMBERED:
            memory.popitem(last=False)

    def _warn(self, message: str, agent_id: str) -> None:
        log = logger.debug if self._failed else logger.warning
        self._failed = True
        log("AD-1438: " + message + "; the think goes on uncounted", agent_id, exc_info=True)
```

### Q-7: `src/probos/cognitive/journal.py` (four blocks, base `:270`, `:349-350`, `:524`, `:723`)

SEARCH:
```python
class CognitiveJournal:
    """Append-only SQLite journal for LLM reasoning traces."""
```
REPLACE:
```python
# AD-1438 (#2311): per think, agent and channel, what the agent's Ward Room read marker passed (net-new table). Ids,
# counts and a time only; no text of a post. A row whose outcome is 'recovery' takes misses back: it holds only
# ``recovered``, under the time of the row that recorded them.
_SCHEMA_WARD_ROOM_READS = """
CREATE TABLE IF NOT EXISTS ward_room_reads (
    at          REAL NOT NULL,
    agent_id    TEXT NOT NULL,
    channel_id  TEXT NOT NULL,
    outcome     TEXT NOT NULL,
    items       INTEGER NOT NULL,
    shown       INTEGER NOT NULL,
    left_out    INTEGER NOT NULL,
    pushed      INTEGER NOT NULL,
    missed      INTEGER NOT NULL,
    recovered   INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ward_room_reads_at ON ward_room_reads(at);
"""
_WARD_ROOM_READ_COLUMNS = (
    "at", "agent_id", "channel_id", "outcome", "items", "shown", "left_out", "pushed", "missed", "recovered",
)


class CognitiveJournal:
    """Append-only SQLite journal for LLM reasoning traces."""

    #: AD-1438 (#2311): True once start() has made the ward_room_reads table; without it nothing is written or pruned there.
    _has_ward_room_reads = False
```

SEARCH:
```python
            logger.warning("AD-1393 S3c: adding run_id to crew_attention_shadow failed", exc_info=True)
```
REPLACE:
```python
            logger.warning("AD-1393 S3c: adding run_id to crew_attention_shadow failed", exc_info=True)
        # AD-1438: the Ward Room read counts (idempotent CREATE; a journal from before it gains the table).
        # Log-and-degrade: on a failure the journal goes on starting, and writes and prunes no read counts.
        self._has_ward_room_reads = False
        try:
            await self._db.executescript(_SCHEMA_WARD_ROOM_READS)
            self._has_ward_room_reads = True
        except Exception:
            logger.warning("AD-1438: the ward_room_reads table could not be made; no read is counted", exc_info=True)
```

SEARCH:
```python
        if deleted > 0:
            await self._db.commit()
```
REPLACE:
```python
        # AD-1438: the same retention and row cap for ward_room_reads, oldest first
        if retention_days > 0 and self._has_ward_room_reads:
            cursor = await self._db.execute("DELETE FROM ward_room_reads WHERE at < ?", (cutoff,))
            deleted += cursor.rowcount
        if max_rows > 0 and self._has_ward_room_reads:
            cursor = await self._db.execute("SELECT COUNT(*) FROM ward_room_reads")
            row = await cursor.fetchone()
            excess = (row[0] if row else 0) - max_rows
            if excess > 0:
                cursor = await self._db.execute(
                    "DELETE FROM ward_room_reads WHERE rowid IN "
                    "(SELECT rowid FROM ward_room_reads ORDER BY at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        if deleted > 0:
            await self._db.commit()
```

SEARCH:
```python
    async def get_recent_chain_traces(
```
REPLACE:
```python
    async def record_ward_room_reads(self, rows: list[dict[str, Any]]) -> int:
        """AD-1438 (#2311): append one think's read counts in one statement; returns how many rows were written (0
        without a started journal or its table, without rows, or when the write raised, which is logged at DEBUG)."""
        if not self._db or not self._has_ward_room_reads or not rows:
            return 0
        one_row = "(" + ", ".join("?" * len(_WARD_ROOM_READ_COLUMNS)) + ")"
        head = "INSERT INTO ward_room_reads (" + ", ".join(_WARD_ROOM_READ_COLUMNS) + ") VALUES "
        try:
            values = [row[column] for row in rows for column in _WARD_ROOM_READ_COLUMNS]
            await self._db.execute(head + ", ".join([one_row] * len(rows)), values)
            await self._db.commit()
        except Exception:
            logger.debug("AD-1438: the Ward Room read counts were not recorded", exc_info=True)
            return 0
        return len(rows)

    async def get_ward_room_read_totals(self, since: float, until: float) -> list[dict[str, Any]] | None:
        """AD-1438 (#2311): the read counts of ``since`` to ``until`` summed per agent and channel.

        ``recovered`` counts misses of this window only, because a correction has the time of its miss.
        ``missed_no_think`` is the part of ``missed`` from thinks that were skipped or failed, before any correction.
        None without a started journal or when the SELECT raises (logged at DEBUG)."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT agent_id, channel_id, SUM(items) AS items, SUM(shown) AS shown, SUM(left_out) AS left_out,
                          SUM(pushed) AS pushed, SUM(missed) AS missed, SUM(recovered) AS recovered,
                          SUM(CASE WHEN outcome = 'thought' THEN 0 ELSE missed END) AS missed_no_think
                   FROM ward_room_reads
                   WHERE at >= ? AND at < ?
                   GROUP BY agent_id, channel_id
                   ORDER BY agent_id, channel_id""",
                (since, until),
            )
            return [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1438: the Ward Room read totals query failed", exc_info=True)
            return None

    async def get_recent_chain_traces(
```

### Q-8: `src/probos/proactive.py` (eight blocks, base `:39`, `:34`, `:845`, `:1423`, `:1439-1440`, `:1443-1444`, `:1461`, `:1508`)

SEARCH:
```python
from probos.cognitive.cognitive_agent import CognitiveAgent
```
REPLACE:
```python
from probos.cognitive.cognitive_agent import SHED_METADATA_KEY, CognitiveAgent
```

SEARCH:
```python
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_PROACTIVE, observe_attention  # AD-1393 S3a
```
REPLACE:
```python
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_PROACTIVE, observe_attention  # AD-1393 S3a
from probos.cognitive.ward_room_read_shadow import (  # AD-1438 (#2311)
    READ_FAILED,
    READ_SKIPPED,
    READ_THOUGHT,
    WardRoomReadShadow,
)
```

SEARCH:
```python
    def set_qualification_config(self, config: Any) -> None:
```
REPLACE:
```python
    #: AD-1438 (#2311): the counter of posts marked read but never shown; None (the default) counts nothing.
    _ward_room_read_shadow: WardRoomReadShadow | None = None

    def set_ward_room_read_shadow(self, shadow: WardRoomReadShadow | None) -> None:
        """AD-1438: attach the read counter (None detaches). Public setter (LoD)."""
        self._ward_room_read_shadow = shadow

    def _own_names(self, agent: Any) -> set[str]:
        """The names ``agent`` posts under, as ``_gather_context`` builds them (BF-032)."""
        names = {agent.id, agent.agent_type}
        registry = getattr(self._runtime, "callsign_registry", None)
        callsign = registry.get_callsign(agent.agent_type) if registry else ""
        return names | {callsign} if callsign else names

    @staticmethod
    def _was_answered(result: Any) -> bool:
        """AD-1438 (#2311): the agent answered this think; [NO_RESPONSE] is an answer, a think it shed (AD-672) is not."""
        shed = (getattr(result, "metadata", None) or {}).get(SHED_METADATA_KEY) is True
        return bool(result and result.success and result.result) and not shed

    async def _settle_ward_room_reads(
        self, agent: Any, marks: dict[str, float], outcome: str, context_parts: dict[str, Any],
        *, left_out: frozenset[str] = frozenset(),
    ) -> None:
        """AD-1438: hand the counter what this think showed: the context's posts, or none when no answer came."""
        activity = context_parts.get("ward_room_activity", []) if outcome == READ_THOUGHT else []
        await self._ward_room_read_shadow.settle(
            agent.id, marks, outcome=outcome, own=lambda: self._own_names(agent),
            shown={item["post_id"] for item in activity if item.get("post_id")},
            router=getattr(self._runtime, "ward_room_router", None), left_out=left_out,
        )

    def set_qualification_config(self, config: Any) -> None:
```

SEARCH:
```python
        context_parts = await self._gather_context(agent, trust_score)
```
REPLACE:
```python
        # AD-1438 (#2311): the saved read positions before the gather moves them; None (the counter is off) settles nothing.
        _shadow = self._ward_room_read_shadow
        _marks = await _shadow.positions(agent.id) if _shadow is not None else None
        context_parts = await self._gather_context(agent, trust_score)
```

SEARCH:
```python
                if last > 0 and time.monotonic() - last < idle_cooldown:
                    return
```
REPLACE:
```python
                if last > 0 and time.monotonic() - last < idle_cooldown:
                    if _marks is not None:  # AD-1438
                        await self._settle_ward_room_reads(agent, _marks, READ_SKIPPED, context_parts)
                    return
```

SEARCH:
```python
        if duty and not await self._check_duty_qualification(agent, duty):
            return
```
REPLACE:
```python
        if duty and not await self._check_duty_qualification(agent, duty):
            if _marks is not None:  # AD-1438
                await self._settle_ward_room_reads(agent, _marks, READ_SKIPPED, context_parts)
            return
```

SEARCH:
```python
        standing_settled = not standing_taken
```
REPLACE:
```python
        standing_settled = not standing_taken
        result = None  # AD-1438: read in the finally below, also when the think raised
```

SEARCH:
```python
                self._standing_interests.restore_notices(agent.id, standing_taken)
```
REPLACE:
```python
                self._standing_interests.restore_notices(agent.id, standing_taken)
            if _marks is not None:  # AD-1438: a think without an answer showed nothing
                await self._settle_ward_room_reads(
                    agent, _marks, READ_THOUGHT if self._was_answered(result) else READ_FAILED, context_parts,
                )
```

### Q-9: `src/probos/ward_room_router.py` (six blocks, base `:25`, `:71`, `:80`, `:99`, `:115`, `:857`)

SEARCH:
```python
    from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
```
REPLACE:
```python
    from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
    from probos.cognitive.ward_room_read_shadow import WardRoomReadShadow
```

SEARCH:
```python
class WardRoomRouter:
    """Routes Ward Room events to crew agents via intents."""
```
REPLACE:
```python
def _notice_post_ids(thread_id: str, thread_detail: Any) -> list[str]:
    """AD-1438 (#2311): the ids of what a notice's context holds: the thread's opening and the last replies.

    The post that set the notice off is there only when it is one of them: when later replies push it out of the
    context, the agent is not given its text. Without the thread's detail the context holds no post.
    """
    if not thread_detail:
        return []
    shown = _replies_in_order(thread_detail.get("posts", []))[-_CONTEXT_REPLIES:]
    replies = [post.get("id", "") if isinstance(post, dict) else getattr(post, "id", "") for post in shown]
    return [thread_id, *replies]


class WardRoomRouter:
    """Routes Ward Room events to crew agents via intents."""
```

SEARCH:
```python
    _attention_shadow: "CrewAttentionShadow | None" = None
```
REPLACE:
```python
    _attention_shadow: "CrewAttentionShadow | None" = None
    # AD-1438 (#2311): the counter of posts marked read but never shown; None (the class default) is told nothing.
    _read_shadow: "WardRoomReadShadow | None" = None
```

SEARCH:
```python
        attention_shadow: "CrewAttentionShadow | None" = None,
```
REPLACE:
```python
        attention_shadow: "CrewAttentionShadow | None" = None,
        read_shadow: "WardRoomReadShadow | None" = None,
```

SEARCH:
```python
        self._attention_shadow = attention_shadow
```
REPLACE:
```python
        self._attention_shadow = attention_shadow
        self._read_shadow = read_shadow
```

SEARCH:
```python
                    dispatched += 1
```
REPLACE:
```python
                    dispatched += 1
                    if self._read_shadow is not None:  # AD-1438 (#2311)
                        self._read_shadow.note_pushed(agent_id, _notice_post_ids(thread_id, thread_detail))
```

### Q-10: `src/probos/startup/finalize.py` (four blocks, base `:4555`, `:4762`, `:4848-4849`, `:6043`)

SEARCH:
```python
def _wire_crew_attention_shadow(*, runtime: Any, config: "SystemConfig") -> Any:
```
REPLACE:
```python
def _wire_ward_room_read_shadow(*, runtime: Any, config: "SystemConfig") -> Any:
    """AD-1438 (#2311): the read counter, when ``proactive_cognitive.ward_room_read_positions`` asks for it.

    Needs a real ``CognitiveJournal`` (a mock is not one) and a Ward Room. Returns it for the proactive loop and the
    router, or None, which counts nothing.
    """
    from probos.cognitive.journal import CognitiveJournal
    from probos.cognitive.ward_room_read_shadow import WardRoomReadShadow

    if config.proactive_cognitive.ward_room_read_positions != "count":
        return None
    journal = getattr(runtime, "cognitive_journal", None)
    if not runtime.ward_room or not issubclass(type(journal), CognitiveJournal):
        logger.warning("AD-1438: Ward Room reads are to be counted, but there is no Ward Room or no journal; none are")
        return None
    logger.info("AD-1438: counting Ward Room posts marked read but never shown (/api/journal/ward-room-reads)")
    return WardRoomReadShadow(journal=journal, ward_room=runtime.ward_room)


def _wire_crew_attention_shadow(*, runtime: Any, config: "SystemConfig") -> Any:
```

SEARCH:
```python
    _attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
```
REPLACE:
```python
    _attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
    # AD-1438 (#2311): built here for the same reason; the loop and the router below take the same instance.
    _ward_room_reads = _wire_ward_room_read_shadow(runtime=runtime, config=config)
```

SEARCH:
```python
            build_divergence_conflicts(config.belief_revision, registry=runtime.registry)
        )
```
REPLACE:
```python
            build_divergence_conflicts(config.belief_revision, registry=runtime.registry)
        )
        proactive_loop.set_ward_room_read_shadow(_ward_room_reads)  # AD-1438: None (the default setting) counts nothing
```

SEARCH:
```python
            attention_shadow=_attention_shadow,  # AD-1393 S3a: None (the default setting) observes nothing
```
REPLACE:
```python
            attention_shadow=_attention_shadow,  # AD-1393 S3a: None (the default setting) observes nothing
            read_shadow=_ward_room_reads,  # AD-1438: None (the default setting) is told nothing
```

### Q-11: `src/probos/routers/journal.py` (one block, base `:86`)

SEARCH:
```python
@router.get("/crew-attention")
```
REPLACE:
```python
@router.get("/ward-room-reads")
async def journal_ward_room_reads(
    hours: int = Query(MAX_WINDOW_HOURS, ge=1, le=MAX_WINDOW_HOURS),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1438 (#2311): Ward Room posts marked read over the last ``hours`` (1 to 168, default 168), per agent and channel.

    ``never_shown`` is ``missed`` minus ``recovered``: passed in this window and not shown or pushed up to now. A
    correction counts in the window of its miss. ``missed_no_think`` is the part of ``missed`` from thinks that were
    skipped or failed, before any correction. A think counts at most the newest 500 items of a channel, so a marker that
    passed more of them is undercounted. ``mode`` is the setting now: ``off`` adds no count, so zeros under it mean
    nothing. Rows made before it was turned off stay in the journal until it prunes them as usual, but only the rows it
    still holds from the last ``hours`` are reported. ``available`` is False without a started journal or when its read
    raises an Exception.
    """
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    rows = await journal.get_ward_room_read_totals(since, until) if journal else None
    base = {
        "hours": hours, "window": {"since": since, "until": until},
        "mode": runtime.config.proactive_cognitive.ward_room_read_positions,
    }
    if rows is None:
        return {**base, "available": False}
    ward_room = runtime.ward_room
    names = {channel.id: channel.name for channel in await ward_room.list_channels()} if ward_room else {}
    for row in rows:
        row["channel"] = names.get(row["channel_id"], "")
        row["never_shown"] = max(0, row["missed"] - row["recovered"])
    return {
        **base, "available": True, "items": sum(row["items"] for row in rows),
        "never_shown": sum(row["never_shown"] for row in rows), "channels": rows,
    }


@router.get("/crew-attention")
```

### Q-12: `src/probos/cognitive/cognitive_agent.py` (two blocks, base `:887`, `:8734-8744`)

SEARCH:
```python
def _classify_concurrency_priority(intent: IntentMessage) -> int:
```
REPLACE:
```python
# AD-1438 (#2311): True under this key in an ``IntentResult``'s metadata says that AD-672 shed the intent: the queue for
# a slot was full, or the cycle raised a ValueError, which the same ``except`` takes. No answer was made, although the
# result reads as a success with [NO_RESPONSE].
SHED_METADATA_KEY: str = "shed"


def _classify_concurrency_priority(intent: IntentMessage) -> int:
```

SEARCH:
```python
                    "returning [NO_RESPONSE] to shed load",
                    getattr(self, 'callsign', '') or self.agent_type,
                    intent.intent,
                )
                return IntentResult(
                    intent_id=intent.id,
                    agent_id=self.id,
                    success=True,
                    result="[NO_RESPONSE]",
                    confidence=self.confidence,
                )
```
REPLACE:
```python
                    "returning [NO_RESPONSE] to shed load",
                    getattr(self, 'callsign', '') or self.agent_type,
                    intent.intent,
                )
                return IntentResult(
                    intent_id=intent.id,
                    agent_id=self.id,
                    success=True,
                    result="[NO_RESPONSE]",
                    confidence=self.confidence,
                    metadata={SHED_METADATA_KEY: True},  # AD-1438 (#2311)
                )
```

### T-1: new file `tests/test_ad1438_ward_room_read_shadow.py`

```python
"""AD-1438 (#2311): the counter of Ward Room posts an agent's read marker passed without the agent being shown them.

Real objects: WardRoomService, CognitiveJournal and ProactiveCognitiveLoop on temporary databases, with a controlled
clock. The runtime is the minimal stand-in of #2312's reproduction, and the agent records what it is given and answers
[NO_RESPONSE]; where the agent sheds a think, it is a real CognitiveAgent with a real ConcurrencyManager, and only its
model is a double. The report is read through the real route over httpx's ASGI transport. No model runs and nothing
sleeps. ``open_ship`` and ``one_slot_agent`` are also used by tests/test_bf1174_saved_read_position.py.
"""

from __future__ import annotations

import ast
import inspect
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from probos.cognitive import journal as journal_module
from probos.cognitive import ward_room_read_shadow as shadow_module
from probos.cognitive.concurrency_manager import ConcurrencyManager
from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.ward_room_read_shadow import READ_SKIPPED, READ_THOUGHT, WardRoomReadShadow
from probos.config import SystemConfig
from probos.crew_profile import Rank
from probos.duty_schedule import DutyScheduleTracker
from probos.proactive import ProactiveCognitiveLoop
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.startup.finalize import _wire_ward_room_read_shadow, finalize_startup
from probos.ward_room.service import WardRoomService
from probos.ward_room.unread import MAX_WINDOW_ITEMS
from probos.ward_room_router import WardRoomRouter, _notice_post_ids
from tests.test_ad1228_standing_interest_e2e import _agent_class, _RecordingLLM
from tests.test_ad1393_s3a_shadow_attention_policy import _router

START = 1_800_000_000.0
AGENT = "a1"
DEPARTMENT = "Engineering"


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> float:
        return self.now


def answer(text: str = "[NO_RESPONSE]", *, success: bool = True) -> SimpleNamespace:
    return SimpleNamespace(success=success, result=text, error="", metadata={})


class Agent:
    """Records the context of each think; answers from ``answers`` first, then [NO_RESPONSE]."""

    id = AGENT
    agent_type = "engineering_officer"

    def __init__(self) -> None:
        self.contexts: list[dict[str, Any]] = []
        self.answers: list[Any] = []
        self.during: Callable[[], Awaitable[None]] | None = None

    async def handle_intent(self, intent: Any) -> Any:
        self.contexts.append(intent.params["context_parts"])
        if self.during is not None:
            await self.during()
        reply = self.answers.pop(0) if self.answers else answer()
        if isinstance(reply, Exception):
            raise reply
        return reply


def one_slot_agent() -> tuple[Any, _RecordingLLM]:
    """A real CognitiveAgent with one slot and no queue (AD-672), and its model, which records each prompt."""
    llm = _RecordingLLM()
    agent = _agent_class(Agent.agent_type)(llm_client=llm, agent_id=AGENT)
    llm.manager = ConcurrencyManager(AGENT, max_concurrent=1, queue_max_size=0)
    agent.set_concurrency_manager(llm.manager)
    return agent, llm


class Ship:
    def __init__(self, clock: Clock, ward_room: WardRoomService, journal: CognitiveJournal, channels: dict[str, Any]) -> None:
        self.clock, self.ward_room, self.journal, self.channels = clock, ward_room, journal, channels
        self.agent: Any = Agent()
        self.shadow = WardRoomReadShadow(journal=journal, ward_room=ward_room, clock=clock)
        self.loop = ProactiveCognitiveLoop(interval=120, cooldown=300)
        self.runtime = SimpleNamespace(
            ward_room=ward_room, ontology=SimpleNamespace(get_agent_department=lambda _type: "engineering"),
        )
        self.loop._runtime = self.runtime

    async def thread(self, channel: str, title: str, *, author: str = "peer", mode: str = "discuss") -> Any:
        made = await self.ward_room.create_thread(
            self.channels[channel].id, author, title, "body", author_callsign=author, thread_mode=mode,
        )
        self.clock.now += 1
        return made

    async def fill(self, channel: str, count: int, *, author: str = "peer") -> list[str]:
        """Make ``count`` threads a millisecond apart, in one statement; returns their ids, oldest first."""
        made = [(f"fill-{number}", self.clock.now + number / 1000) for number in range(count)]
        await self.ward_room._db.executemany(
            "INSERT INTO threads (id, channel_id, author_id, title, body, created_at, last_activity, author_callsign) "
            "VALUES (?, ?, ?, 'T', 'body', ?, ?, ?)",
            [(post_id, self.channels[channel].id, author, at, at, author) for post_id, at in made],
        )
        await self.ward_room._db.commit()
        self.clock.now += 10
        return [post_id for post_id, _at in made]

    async def think(self) -> None:
        """One think, then one tick, so that a later post is not made at the very time the marker holds."""
        await self.loop._think_for_agent(self.agent, Rank.COMMANDER, 0.9)
        self.clock.now += 1

    def make_idle(self) -> None:
        """No duty is due and the last thought is recent, so the loop returns before it asks the agent."""
        self.loop._duty_tracker = DutyScheduleTracker({})
        self.loop._last_proactive[AGENT] = time.monotonic()

    def shown(self) -> set[str]:
        return {item["post_id"] for item in self.agent.contexts[-1].get("ward_room_activity", [])}

    async def unread(self, channel: str) -> int:
        return (await self.ward_room.get_unread_counts(AGENT))[self.channels[channel].id]

    async def rows(self) -> list[dict[str, Any]]:
        cursor = await self.journal._db.execute("SELECT * FROM ward_room_reads ORDER BY rowid")
        names = {channel.id: name for name, channel in self.channels.items()}
        return [{**dict(row), "channel": names[row["channel_id"]]} for row in await cursor.fetchall()]


@asynccontextmanager
async def open_ship(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, counting: bool = True) -> AsyncIterator[Ship]:
    clock = Clock()
    monkeypatch.setattr(time, "time", clock)
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await ward_room.start()
    await journal.start()
    try:
        by_name = {channel.name: channel for channel in await ward_room.list_channels()}
        channels = {name: by_name[name] for name in (DEPARTMENT, "All Hands", "Recreation")}
        for channel in channels.values():
            await ward_room.subscribe(AGENT, channel.id)
        clock.now += 10
        ship = Ship(clock, ward_room, journal, channels)
        if counting:
            ship.loop.set_ward_room_read_shadow(ship.shadow)
        yield ship
    finally:
        await journal.stop()
        await ward_room.stop()


def _summary(rows: list[dict[str, Any]]) -> list[tuple[Any, ...]]:
    return [(r["channel"], r["outcome"], r["items"], r["shown"], r["pushed"], r["missed"], r["recovered"]) for r in rows]


def _taken_back(channel: str) -> tuple[Any, ...]:
    """The summary of a row that takes one miss back."""
    return (channel, "recovery", 0, 0, 0, 0, 1)


def _journal_row(at: float) -> dict[str, Any]:
    counts = dict.fromkeys(("items", "shown", "left_out", "pushed", "missed", "recovered"), 0)
    return {"at": at, "agent_id": AGENT, "channel_id": "c", "outcome": READ_THOUGHT, **counts}


async def _settle_nothing(ship: Ship) -> None:
    """Another agent's skipped think, which belongs to no channel: only the corrections that wait are written."""
    await ship.shadow.settle("a2", {}, outcome=READ_SKIPPED, own=set, shown=set(), router=None)


def _vessel(ship: Ship, **changes: Any) -> SimpleNamespace:
    config = SystemConfig()
    config.proactive_cognitive.ward_room_read_positions = "count"
    return SimpleNamespace(**{"cognitive_journal": ship.journal, "ward_room": ship.ward_room, "config": config, **changes})


async def _get(vessel: SimpleNamespace, query: str = "") -> Response:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: vessel
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get("/api/journal/ward-room-reads" + query)


@pytest.mark.parametrize(("case", "expected"), [
    ("busy", (DEPARTMENT, "thought", 12, 5, 0, 7, 0)),
    ("older-than-the-window", (DEPARTMENT, "thought", 2, 1, 0, 1, 0)),
    ("all-hands-notice", ("All Hands", "thought", 1, 0, 0, 1, 0)),
    ("idle", (DEPARTMENT, "skipped", 1, 0, 0, 1, 0)),
    ("not-qualified", (DEPARTMENT, "skipped", 1, 0, 0, 1, 0)),
])
async def test_a_think_counts_what_the_marker_passed_unshown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, expected: tuple[Any, ...],
) -> None:
    """#2312's cases A to D, and the other early return: the marker reads 0 unread, and the counter says what was lost."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        if case == "busy":
            for number in range(12):
                await ship.thread(DEPARTMENT, f"T{number}")
        elif case == "older-than-the-window":
            await ship.thread(DEPARTMENT, "OLD")
            ship.clock.now += 400
            await ship.thread(DEPARTMENT, "NEW")
        elif case == "all-hands-notice":
            await ship.thread("All Hands", "NOTICE", author="captain", mode="inform")
        else:
            await ship.thread(DEPARTMENT, "WAITING")
            if case == "idle":
                ship.make_idle()
            else:
                duty = SimpleNamespace(duty_id="d1", description="d")
                ship.loop._duty_tracker = SimpleNamespace(get_due_duties=lambda _type: [duty])
                ship.loop._check_duty_qualification = AsyncMock(return_value=False)
        await ship.think()
        assert await ship.unread(expected[0]) == 0, "premise: today's marker passed everything"
        assert len(ship.agent.contexts) == (0 if expected[1] == "skipped" else 1)
        assert _summary(await ship.rows()) == [expected]


async def test_a_post_that_lands_while_the_channel_is_read_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        await ship.thread(DEPARTMENT, "FIRST")
        read = ship.ward_room.get_recent_activity

        async def _with_a_late_post(channel_id: str, since: float, limit: int = 10) -> list[dict[str, Any]]:
            found = await read(channel_id, since, limit)
            if channel_id == ship.channels[DEPARTMENT].id:
                await ship.thread(DEPARTMENT, "LATE")
            return found

        monkeypatch.setattr(ship.ward_room, "get_recent_activity", _with_a_late_post)
        await ship.think()
        assert _summary(await ship.rows()) == [(DEPARTMENT, "thought", 2, 1, 0, 1, 0)]


async def test_a_failed_think_counts_the_post_and_a_later_think_that_shows_it_takes_it_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        made = await ship.thread(DEPARTMENT, "ONCE")
        ship.agent.answers = [answer("", success=False)]
        await ship.think()
        ship.clock.now += 10
        await ship.think()
        assert ship.shown() == {made.id}, "premise: today's window shows it again"
        assert _summary(await ship.rows()) == [(DEPARTMENT, "failed", 1, 0, 0, 1, 0), _taken_back(DEPARTMENT)]


async def test_a_think_the_agent_sheds_showed_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The real agent's only slot is taken: it answers [NO_RESPONSE] for the model, which never saw the post (AD-672)."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        ship.agent, llm = one_slot_agent()
        await ship.thread(DEPARTMENT, "SHED-POST")
        held = await llm.manager.acquire("direct_message", 8)
        await ship.think()
        await llm.manager.release(held)
        assert llm.calls == [], "premise: no model was asked"
        assert _summary(await ship.rows()) == [(DEPARTMENT, "failed", 1, 0, 0, 1, 0)]
        await ship.think()
        assert len(llm.calls) == 1 and "SHED-POST" in llm.calls[0][0], "premise: the next think shows it"
        assert _summary(await ship.rows()) == [(DEPARTMENT, "failed", 1, 0, 0, 1, 0), _taken_back(DEPARTMENT)]


async def test_a_long_window_is_counted_for_its_newest_items(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        channel_id = ship.channels[DEPARTMENT].id
        after = (await ship.ward_room.get_last_seen(AGENT))[channel_id]
        made = await ship.fill(DEPARTMENT, MAX_WINDOW_ITEMS + 3)
        listed = await ship.ward_room.list_items_between(AGENT, channel_id, after, ship.clock.now)
        assert [item["post_id"] for item in listed] == made[3:]
        await ship.think()
        assert _summary(await ship.rows()) == [
            (DEPARTMENT, "thought", MAX_WINDOW_ITEMS, 5, 0, MAX_WINDOW_ITEMS - 5, 0),
        ]


async def test_own_posts_and_answered_threads_are_not_counted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        await ship.thread(DEPARTMENT, "MINE", author=AGENT)
        answered = await ship.thread(DEPARTMENT, "ANSWERED")
        await ship.ward_room.create_post(answered.id, AGENT, "my reply")
        ship.clock.now += 1
        remembered = await ship.thread(DEPARTMENT, "REMEMBERED")
        ship.clock.now += 400  # outside today's window: were these counted, they would be misses
        await ship.thread(DEPARTMENT, "NEW")
        ship.runtime.ward_room_router = SimpleNamespace(
            has_agent_responded=lambda agent_id, thread_id: (agent_id, thread_id) == (AGENT, remembered.id),
        )
        await ship.think()
        assert _summary(await ship.rows()) == [(DEPARTMENT, "thought", 1, 1, 0, 0, 0)]


async def test_a_pushed_post_is_counted_apart_and_a_late_push_takes_a_miss_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        for pushed_first in (True, False):
            old = await ship.thread(DEPARTMENT, "OLD")
            if pushed_first:
                ship.shadow.note_pushed(AGENT, ["", old.id])
            ship.clock.now += 400
            await ship.thread(DEPARTMENT, "NEW")
            await ship.think()
        ship.shadow.note_pushed(AGENT, [old.id])
        ship.clock.now += 400
        await ship.thread(DEPARTMENT, "LAST")
        await ship.think()
        assert _summary(await ship.rows()) == [
            (DEPARTMENT, "thought", 2, 1, 1, 0, 0),
            (DEPARTMENT, "thought", 2, 1, 0, 1, 0),
            (DEPARTMENT, "thought", 1, 1, 0, 0, 0),
            _taken_back(DEPARTMENT),
        ]


async def test_a_push_that_lands_while_the_counts_are_written_takes_the_miss_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        notice = await ship.thread("All Hands", "NOTICE", mode="inform")
        write = ship.journal.record_ward_room_reads

        async def _pushed_meanwhile(rows: list[dict[str, Any]]) -> int:
            ship.shadow.note_pushed(AGENT, [notice.id])
            return await write(rows)

        monkeypatch.setattr(ship.journal, "record_ward_room_reads", _pushed_meanwhile)
        await ship.think()
        await _settle_nothing(ship)
        assert _summary(await ship.rows()) == [("All Hands", "thought", 1, 0, 0, 1, 0), _taken_back("All Hands")]


async def test_a_correction_waits_until_the_journal_keeps_it_whoever_thinks_next(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        notice = await ship.thread("All Hands", "NOTICE", mode="inform")
        await ship.think()
        ship.shadow.note_pushed(AGENT, [notice.id])
        with monkeypatch.context() as patched:
            patched.setattr(ship.journal, "record_ward_room_reads", AsyncMock(return_value=0))
            await _settle_nothing(ship)
        assert len(await ship.rows()) == 1
        for _ in range(2):
            await _settle_nothing(ship)
        rows = await ship.rows()
        assert _summary(rows) == [("All Hands", "thought", 1, 0, 0, 1, 0), _taken_back("All Hands")]
        assert rows[1]["at"] == rows[0]["at"] < ship.clock.now
        assert rows[1]["agent_id"] == AGENT


async def test_a_miss_the_journal_did_not_keep_is_never_taken_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        notice = await ship.thread("All Hands", "NOTICE", mode="inform")
        with monkeypatch.context() as patched:
            patched.setattr(ship.journal, "record_ward_room_reads", AsyncMock(return_value=0))
            await ship.think()
        ship.shadow.note_pushed(AGENT, [notice.id])
        await _settle_nothing(ship)
        assert await ship.rows() == []


async def test_the_corrections_that_wait_are_bounded_and_written_in_parts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        made = [await ship.thread("All Hands", f"T{number}", mode="inform") for number in range(3)]
        await ship.think()
        monkeypatch.setattr(shadow_module, "MAX_REMEMBERED", 2)
        monkeypatch.setattr(shadow_module, "MAX_CORRECTIONS", 1)
        ship.shadow.note_pushed(AGENT, [thread.id for thread in made])
        for _ in range(3):
            await _settle_nothing(ship)
        assert _summary(await ship.rows()) == [
            ("All Hands", "thought", 3, 0, 0, 3, 0), _taken_back("All Hands"), _taken_back("All Hands"),
        ]


async def test_the_think_and_the_markers_are_the_same_with_the_counter_on_or_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[Any, ...]] = []
    for counting in (False, True):
        folder = tmp_path / str(counting)
        folder.mkdir()
        async with open_ship(folder, monkeypatch, counting=counting) as ship:
            for number in range(7):
                await ship.thread(DEPARTMENT, f"T{number}")
            await ship.thread("All Hands", "NOTICE", mode="inform")
            await ship.think()
            context = ship.agent.contexts[-1]
            positions = await ship.ward_room.get_last_seen(AGENT)
            seen.append((
                sorted(context), [(item["type"], item["author"], item["created_at"]) for item in context["ward_room_activity"]],
                {name: positions[channel.id] for name, channel in ship.channels.items()}, len(ship.agent.contexts),
            ))
            assert bool(await ship.rows()) is counting
    assert seen[0] == seen[1]


@pytest.mark.parametrize("broken", ["positions", "journal", "names"])
async def test_a_counter_that_raises_changes_no_think_and_warns_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, broken: str,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        target, name = {
            "positions": (ship.ward_room, "get_last_seen"),
            "journal": (ship.journal, "record_ward_room_reads"),
            "names": (ship.loop, "_own_names"),
        }[broken]
        monkeypatch.setattr(target, name, MagicMock(side_effect=RuntimeError("no store")))
        with caplog.at_level(logging.DEBUG, logger=shadow_module.__name__):
            for title in ("ONE", "TWO"):
                await ship.thread("All Hands", title, mode="inform")
                await ship.think()
        assert len(ship.agent.contexts) == 2
        assert [r.levelno for r in caplog.records if r.name == shadow_module.__name__] == [logging.WARNING, logging.DEBUG]


async def test_left_out_posts_are_counted_apart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The column BF-1174 fills: a post the agent was told it was not shown is not a miss."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        before = await ship.ward_room.get_last_seen(AGENT)
        told = await ship.thread(DEPARTMENT, "TOLD")
        await ship.thread(DEPARTMENT, "LOST")
        await ship.ward_room.update_last_seen(AGENT, ship.channels[DEPARTMENT].id)
        await ship.shadow.settle(
            AGENT, before, outcome=READ_THOUGHT, own=lambda: {AGENT}, shown=set(), router=None, left_out={told.id},
        )
        (row,) = await ship.rows()
        assert (row["items"], row["left_out"], row["missed"]) == (2, 1, 1)


async def test_the_router_notes_only_admitted_notices_with_the_posts_their_context_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Captain's post is routed after six later replies, as the coalescing window allows: no notice holds its text."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        thread = await ship.thread(DEPARTMENT, "TALK")
        made: list[str] = []
        for author in ["captain"] + ["peer"] * 6:
            made.append((await ship.ward_room.create_post(thread.id, author, "a reply", author_callsign=author)).id)
            ship.clock.now += 1
        router = _router(None)
        router._ward_room = ship.ward_room
        router.find_targets = MagicMock(return_value=["a1", "a2", "a3"])
        noted: list[tuple[str, list[str]]] = []
        router._read_shadow = SimpleNamespace(note_pushed=lambda agent_id, post_ids: noted.append((agent_id, post_ids)))
        refused = SimpleNamespace(admitted=False, reason="busy")
        router._intent_bus.dispatch_async = AsyncMock(side_effect=[None, refused, None])
        await router.route_event(
            "ward_room_post_created", {"thread_id": thread.id, "post_id": made[0], "author_id": "captain"},
        )
        context = router._intent_bus.dispatch_async.call_args_list[0].args[0].context
    assert [post_id for post_id in made if f"[{post_id[:8]}]" in context] == made[-5:], "premise: the trigger is not there"
    assert noted == [("a1", [thread.id, *made[-5:]]), ("a3", [thread.id, *made[-5:]])]


def test_a_notice_names_the_thread_and_the_last_five_replies() -> None:
    posts = [{"id": f"r{number}", "created_at": float(number), "children": []} for number in range(6)]
    posts[0]["children"] = [{"id": "r6", "created_at": 6.0, "children": []}]
    assert _notice_post_ids("t", {"posts": posts}) == ["t", "r2", "r3", "r4", "r5", "r6"]
    assert _notice_post_ids("t", None) == []


def test_the_router_keeps_the_counter_it_is_given() -> None:
    names = (
        "ward_room", "registry", "intent_bus", "trust_network", "ontology", "callsign_registry", "episodic_memory",
        "event_emitter", "event_log", "config",
    )
    counter = MagicMock()
    given = WardRoomRouter(**{name: MagicMock() for name in names}, read_shadow=counter)
    assert given._read_shadow is counter
    assert WardRoomRouter(**{name: MagicMock() for name in names})._read_shadow is None


@pytest.mark.parametrize("case", ["off", "count", "count-without-a-journal"])
async def test_the_wiring_builds_the_counter_only_for_count_with_a_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    assert SystemConfig().proactive_cognitive.ward_room_read_positions == "off"
    config = SystemConfig()
    if case != "off":
        config.proactive_cognitive.ward_room_read_positions = "count"
    async with open_ship(tmp_path, monkeypatch) as ship:
        runtime = SimpleNamespace(
            ward_room=ship.ward_room, cognitive_journal=None if case == "count-without-a-journal" else ship.journal,
        )
        built = _wire_ward_room_read_shadow(runtime=runtime, config=config)
    assert (type(built) is WardRoomReadShadow) is (case == "count")
    assert built is None or case == "count"


def test_startup_builds_the_counter_before_the_loop_starts_and_hands_it_to_both() -> None:
    tree = ast.parse(inspect.getsource(finalize_startup))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    built = [node for node in calls if getattr(node.func, "id", None) == "_wire_ward_room_read_shadow"]
    given = [node for node in calls if getattr(node.func, "attr", None) == "set_ward_room_read_shadow"]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    routers = [node for node in calls if getattr(node.func, "id", None) == "WardRoomRouter"]
    assert (len(built), len(given), len(starts), len(routers)) == (1, 1, 1, 1)
    assert built[0].lineno < given[0].lineno < starts[0].lineno
    assert [argument.id for argument in given[0].args] == ["_ward_room_reads"]
    assert [keyword.value.id for keyword in routers[0].keywords if keyword.arg == "read_shadow"] == ["_ward_room_reads"]


async def test_an_older_journal_gains_the_table_and_prune_bounds_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        journal, now = ship.journal, ship.clock.now
        await journal._db.execute("DROP TABLE ward_room_reads")
        await journal._db.commit()
        assert await journal.record_ward_room_reads([_journal_row(now)]) == 0
        await journal.stop()
        await journal.start()
        times = [now - 20 * 86400.0, now - 3.0, now - 2.0, now - 1.0]
        assert await journal.record_ward_room_reads([_journal_row(at) for at in times]) == 4

        async def _kept() -> list[float]:
            cursor = await journal._db.execute("SELECT at FROM ward_room_reads ORDER BY at")
            return [row["at"] for row in await cursor.fetchall()]

        await journal.prune(retention_days=14, max_rows=0)
        assert await _kept() == times[1:]
        await journal.prune(retention_days=0, max_rows=2)
        assert await _kept() == times[2:]


async def test_a_journal_that_cannot_make_the_table_starts_and_prunes_without_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(journal_module, "_SCHEMA_WARD_ROOM_READS", "NOT A STATEMENT;")
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    try:
        with caplog.at_level(logging.WARNING, logger=journal_module.__name__):
            await journal.start()
        assert [r.levelno for r in caplog.records if r.getMessage().startswith("AD-1438")] == [logging.WARNING]
        assert await journal.record_ward_room_reads([_journal_row(START)]) == 0
        assert await journal.get_ward_room_read_totals(0.0, START) is None
        await journal.record(entry_id="old", timestamp=1.0, agent_id=AGENT)
        assert await journal.prune(retention_days=14, max_rows=1) == 1
    finally:
        await journal.stop()


async def test_the_report_sums_a_window_by_agent_and_channel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        await ship.thread("All Hands", "NOTICE", mode="inform")
        await ship.thread(DEPARTMENT, "AGAIN")
        ship.agent.answers = [answer("", success=False)]
        await ship.think()
        ship.clock.now += 10
        await ship.think()
        answered = await _get(_vessel(ship))
    report = answered.json()
    assert (answered.status_code, report["available"], report["mode"], report["hours"]) == (200, True, "count", 168)
    assert (report["items"], report["never_shown"]) == (2, 1)
    assert {row["channel"]: (row["missed"], row["recovered"], row["missed_no_think"], row["never_shown"])
            for row in report["channels"]} == {DEPARTMENT: (1, 1, 1, 0), "All Hands": (1, 0, 1, 1)}


async def test_a_correction_counts_in_the_window_of_its_miss(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The early post is missed two hours before the later one and pushed after it: the last hour still has its miss."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        early = await ship.thread("All Hands", "EARLY", mode="inform")
        await ship.think()
        ship.clock.now += 7200
        await ship.thread("All Hands", "LATER", mode="inform")
        ship.shadow.note_pushed(AGENT, [early.id])
        await ship.think()
        found = []
        for query in ("?hours=1", "?hours=168"):
            (row,) = (await _get(_vessel(ship), query)).json()["channels"]
            found.append((row["missed"], row["recovered"], row["never_shown"]))
    assert found == [(1, 0, 1), (2, 1, 1)]


@pytest.mark.parametrize("case", ["no-journal", "the-read-raises"])
async def test_the_report_says_when_it_has_no_counts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        await ship.journal._db.execute("DROP TABLE ward_room_reads")
        answered = await _get(_vessel(ship, **({"cognitive_journal": None} if case == "no-journal" else {})))
    assert answered.status_code == 200
    assert answered.json()["available"] is False and "never_shown" not in answered.json()


@pytest.mark.parametrize("hours", [0, 169])
async def test_the_report_refuses_a_window_outside_one_hour_to_seven_days(hours: int) -> None:
    assert (await _get(SimpleNamespace(), f"?hours={hours}")).status_code == 422
```

### T-2: `tests/test_ad1270e1_config_facade.py` (one block, base `:1617-1618`)

SEARCH:
```python
    assert counts["field_definitions"] == 1944  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1438 (#2311) adds ProactiveCognitiveConfig.ward_room_read_positions (1944 -> 1945).
    assert counts["field_definitions"] == 1945  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1152_agentic_correlation.py` (one block, base `:291`)

SEARCH:
```python
    assert config["proactive_cognitive"].pop("standing_interest_min_fire_interval_seconds") == 3600
```
REPLACE:
```python
    assert config["proactive_cognitive"].pop("standing_interest_min_fire_interval_seconds") == 3600
    # AD-1438 (#2311) adds the Ward Room read mode to the same section after this capture. It is off by default, and
    # this observation does not call the startup wiring that reads it.
    assert config["proactive_cognitive"].pop("ward_room_read_positions") == "off"
```

### T-4: `tests/test_bf903_ward_room_scope.py` (three blocks, base `:57`, `:146-147`, `:259`)

SEARCH:
```python
    "get_unread_counts": (CAP_WARD_ROOM_READ, "ward_room.get_unread_counts"),
```
REPLACE:
```python
    "get_unread_counts": (CAP_WARD_ROOM_READ, "ward_room.get_unread_counts"),
    "get_last_seen": (CAP_WARD_ROOM_READ, "ward_room.get_last_seen"),
    "list_items_between": (CAP_WARD_ROOM_READ, "ward_room.list_items_between"),
```

SEARCH:
```python
    elif entry == "get_unread_counts":
        await wr.get_unread_counts(actor)
```
REPLACE:
```python
    elif entry == "get_unread_counts":
        await wr.get_unread_counts(actor)
    elif entry == "get_last_seen":
        await wr.get_last_seen(actor)
    elif entry == "list_items_between":
        await wr.list_items_between(actor, rig.all_hands, 0.0, 1.0)
```

SEARCH:
```python
            await wr.get_unread_counts(actor)
            await wr.get_unread_dms(actor)
```
REPLACE:
```python
            await wr.get_unread_counts(actor)
            await wr.get_last_seen(actor)
            await wr.list_items_between(actor, rig.all_hands, 0.0, 1.0)
            await wr.get_unread_dms(actor)
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1438 (YYYY-MM-DD), #2311 -- count Ward Room posts marked read but never shown.** OPEN: the week of counts, the consistency test and the two baselines remain.
- **Why.** An agent's read marker moves past posts it was never shown (#2312). Nobody knew how often on the live vessel.
- **Change.** `proactive_cognitive.ward_room_read_positions: count` (default `off`) compares each marker before and after a think and writes, per agent and channel, how many posts were shown, pushed or missed. The counts are in the cognitive journal and at `/api/journal/ward-room-reads`.
- **Reach.** No marker and no prompt changes, on or off. Startup creates the table if absent. Off appends no observations; existing counts remain until normally pruned. A result that an agent sheds for want of a slot now says so in its metadata, in every mode.
- **Shown by.** `tests/test_ad1438_ward_room_read_shadow.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1438 -- what a read marker passed is counted from the marker itself (YYYY-MM-DD, #2311)

**Decision.** The counter reads an agent's saved Ward Room positions before a think gathers its context and again when the think has ended, and lists the posts between. It does not ask the code that moves the marker what it did, so the same counter can judge the repair of #2312. A post the router pushed is counted apart. A post missed at one think and shown or pushed later is taken back by a row of its own under the time of the miss, so a report over any window holds both or neither, and the table stays append-only. A think that the agent shed (AD-672) is one without an answer, although its result reads as silence: the shed result says so in its metadata.

**Where.** A table in the cognitive journal (`ward_room_reads`), as the shadow attention policy has: declared, pruned and backed up already. One setting, `proactive_cognitive.ward_room_read_positions`, holds the mode of both the counter and the repair, so the repair cannot run without the count that must read zero.

**Rejected.** Counting inside `update_last_seen` (it cannot know what was shown); a log summary (a restart loses the open period); a table in `ward_room.db`; a row for each post; an UPDATE of the row that recorded a miss.

**Open.** The week of live counts, the consistency test, and both baseline runs (#2311).

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1438_ward_room_read_shadow.py -n 0 -q` | a collection error: `probos.cognitive.ward_room_read_shadow` does not exist. This is a feature, so F0 shows no defect here; #2312's cases are shown red by BF-1174's R1 |
| R2 | C1 | the same | 35 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 to G3 of section 7 | all pass |

In R2, the premise line of the first test (`unread == 0`) is the defect of #2312, seen on real objects. If a case fails on that line, the defect is not there: stop.

## 5. Tests

| T-1 function | Cases |
|---|---|
| `test_a_think_counts_what_the_marker_passed_unshown` | 5 |
| `test_a_post_that_lands_while_the_channel_is_read_is_counted` | 1 |
| `test_a_failed_think_counts_the_post_and_a_later_think_that_shows_it_takes_it_back` | 1 |
| `test_a_think_the_agent_sheds_showed_nothing` | 1 |
| `test_a_long_window_is_counted_for_its_newest_items` | 1 |
| `test_own_posts_and_answered_threads_are_not_counted` | 1 |
| `test_a_pushed_post_is_counted_apart_and_a_late_push_takes_a_miss_back` | 1 |
| `test_a_push_that_lands_while_the_counts_are_written_takes_the_miss_back` | 1 |
| `test_a_correction_waits_until_the_journal_keeps_it_whoever_thinks_next` | 1 |
| `test_a_miss_the_journal_did_not_keep_is_never_taken_back` | 1 |
| `test_the_corrections_that_wait_are_bounded_and_written_in_parts` | 1 |
| `test_the_think_and_the_markers_are_the_same_with_the_counter_on_or_off` | 1 |
| `test_a_counter_that_raises_changes_no_think_and_warns_once` | 3 |
| `test_left_out_posts_are_counted_apart` | 1 |
| `test_the_router_notes_only_admitted_notices_with_the_posts_their_context_holds` | 1 |
| `test_a_notice_names_the_thread_and_the_last_five_replies` | 1 |
| `test_the_router_keeps_the_counter_it_is_given` | 1 |
| `test_the_wiring_builds_the_counter_only_for_count_with_a_journal` | 3 |
| `test_startup_builds_the_counter_before_the_loop_starts_and_hands_it_to_both` | 1 |
| `test_an_older_journal_gains_the_table_and_prune_bounds_it` | 1 |
| `test_a_journal_that_cannot_make_the_table_starts_and_prunes_without_it` | 1 |
| `test_the_report_sums_a_window_by_agent_and_channel` | 1 |
| `test_a_correction_counts_in_the_window_of_its_miss` | 1 |
| `test_the_report_says_when_it_has_no_counts` | 2 |
| `test_the_report_refuses_a_window_outside_one_hour_to_seven_days` | 2 |

Twenty-five functions, 35 cases. The last four functions read the report over HTTP: the happy path, the error case and the input check that the Engineering Principles ask of a new endpoint, and the window. T-4 adds four cases to `test_bf903_ward_room_scope` (two entries, two parametrized tests). T-2 and T-3 add none.

**Traced by reading.** The stand-in runtime is the one #2312's reproduction ran with. The rest of a think with `[NO_RESPONSE]` needs only what the loop builds itself: without a config there is no trust write (`proactive.py:1554`), without `episodic_memory` no episode (`:1574`), and an empty metadata dict accounts for no action (`cognitive/action_accounting.py:137-139`). An answer without success and without an error text is not retried (`:1494-1500`), so no test sleeps. In the router's test the author is the Captain, so the round limits, which the borrowed router holds as mocks, are not compared. The agent of the shed test is the one of AD-1228's end-to-end test (`tests/test_ad1228_standing_interest_e2e.py:47-86`), which drives both a shed and an accepted think through the same loop without a runtime on the agent.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks; leading spaces belong to it. M1 to M11, M13 to M24 and the control run T-1's file; M12 runs `tests/test_bf903_ward_room_scope.py`. A Red cell names test functions; the case ids, where only some cases of a function go red, stand in parentheses after it. In M7 the Old text is the line of the idle return (24 spaces).

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/ward_room_read_shadow.py` | `elif (agent_id, post_id) in self._pushed:` | `elif False:` | `test_a_pushed_post_is_counted_apart_and_a_late_push_takes_a_miss_back` |
| M2 | `src/probos/cognitive/ward_room_read_shadow.py` | `                self._recover((agent_id, post_id))` | `                pass` | `test_a_failed_think_counts_the_post_and_a_later_think_that_shows_it_takes_it_back`, `test_a_think_the_agent_sheds_showed_nothing`, `test_the_report_sums_a_window_by_agent_and_channel` |
| M3 | `src/probos/cognitive/ward_room_read_shadow.py` | `            self._recover(key)` | `            pass` | `test_a_pushed_post_is_counted_apart_and_a_late_push_takes_a_miss_back`, `test_a_correction_waits_until_the_journal_keeps_it_whoever_thinks_next`, `test_the_corrections_that_wait_are_bounded_and_written_in_parts`, `test_a_correction_counts_in_the_window_of_its_miss` |
| M4 | `src/probos/cognitive/ward_room_read_shadow.py` | `elif post_id in left_out:` | `elif False:` | `test_left_out_posts_are_counted_apart` |
| M5 | `src/probos/ward_room/unread.py` | `if item["deleted"] or item["answered"]:` | `if item["deleted"]:` | `test_own_posts_and_answered_threads_are_not_counted` |
| M6 | `src/probos/ward_room/unread.py` | `if router is not None and router.has_agent_responded(agent_id, item["thread_id"]):` | `if False:` | `test_own_posts_and_answered_threads_are_not_counted` |
| M7 | `src/probos/proactive.py` | `                        await self._settle_ward_room_reads(agent, _marks, READ_SKIPPED, context_parts)` | `                        pass` | `test_a_think_counts_what_the_marker_passed_unshown` (`idle`) |
| M8 | `src/probos/proactive.py` | `READ_THOUGHT if self._was_answered(result) else READ_FAILED,` | `READ_THOUGHT,` | `test_a_failed_think_counts_the_post_and_a_later_think_that_shows_it_takes_it_back`, `test_a_think_the_agent_sheds_showed_nothing`, `test_the_report_sums_a_window_by_agent_and_channel` |
| M9 | `src/probos/ward_room_router.py` | `_replies_in_order(thread_detail.get("posts", []))[-_CONTEXT_REPLIES:]` | `_replies_in_order(thread_detail.get("posts", []))` | `test_the_router_notes_only_admitted_notices_with_the_posts_their_context_holds`, `test_a_notice_names_the_thread_and_the_last_five_replies` |
| M10 | `src/probos/startup/finalize.py` | `if config.proactive_cognitive.ward_room_read_positions != "count":` | `if False:` | `test_the_wiring_builds_the_counter_only_for_count_with_a_journal` (`off`) |
| M11 | `src/probos/cognitive/journal.py` | `"DELETE FROM ward_room_reads WHERE at < ?"` | `"DELETE FROM ward_room_reads WHERE at < 0 * ?"` | `test_an_older_journal_gains_the_table_and_prune_bounds_it` |
| M12 | `src/probos/ward_room/service.py` | `        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "get_last_seen")  # BF-903` | `        pass` | `test_a_visitor_without_the_capability_is_refused_at_each_entry` (`get_last_seen`) |
| M13 | `src/probos/ward_room_router.py` | `self._read_shadow.note_pushed(agent_id, _notice_post_ids(thread_id, thread_detail))` | `self._read_shadow.note_pushed(agent_id, [trigger_post_id, *_notice_post_ids(thread_id, thread_detail)])` | `test_the_router_notes_only_admitted_notices_with_the_posts_their_context_holds` |
| M14 | `src/probos/cognitive/ward_room_read_shadow.py` | `_row(at, agent_id, channel_id, READ_RECOVERY, recovered=count)` | `_row(self._clock(), agent_id, channel_id, READ_RECOVERY, recovered=count)` | `test_a_correction_waits_until_the_journal_keeps_it_whoever_thinks_next`, `test_a_correction_counts_in_the_window_of_its_miss` |
| M15 | `src/probos/cognitive/ward_room_read_shadow.py` | `raise RuntimeError("the journal did not keep the rows")` | `pass` | `test_a_correction_waits_until_the_journal_keeps_it_whoever_thinks_next`, `test_a_miss_the_journal_did_not_keep_is_never_taken_back` |
| M16 | `src/probos/cognitive/ward_room_read_shadow.py` | `if post in self._pushed:` | `if False:` | `test_a_push_that_lands_while_the_counts_are_written_takes_the_miss_back` |
| M17 | `src/probos/cognitive/ward_room_read_shadow.py` | `self._remember(self._recovered, key, miss)` | `self._recovered[key] = miss` | `test_the_corrections_that_wait_are_bounded_and_written_in_parts` |
| M18 | `src/probos/cognitive/journal.py` | `if max_rows > 0 and self._has_ward_room_reads:` | `if max_rows > 0:` | `test_a_journal_that_cannot_make_the_table_starts_and_prunes_without_it` |
| M19 | `src/probos/cognitive/journal.py` | `logger.warning("AD-1438: the ward_room_reads table could not be made; no read is counted", exc_info=True)` | `raise` | `test_a_journal_that_cannot_make_the_table_starts_and_prunes_without_it` |
| M20 | `src/probos/proactive.py` | `own=lambda: self._own_names(agent),` | `own=(lambda names: lambda: names)(self._own_names(agent)),` | `test_a_counter_that_raises_changes_no_think_and_warns_once` (`names`) |
| M21 | `src/probos/routers/journal.py` | `hours: int = Query(MAX_WINDOW_HOURS, ge=1, le=MAX_WINDOW_HOURS),` | `hours: int = Query(MAX_WINDOW_HOURS),` | `test_the_report_refuses_a_window_outside_one_hour_to_seven_days` |
| M22 | `src/probos/cognitive/cognitive_agent.py` | `metadata={SHED_METADATA_KEY: True},` | `metadata={},` | `test_a_think_the_agent_sheds_showed_nothing` |
| M23 | `src/probos/proactive.py` | `return bool(result and result.success and result.result) and not shed` | `return bool(result and result.success and result.result)` | `test_a_think_the_agent_sheds_showed_nothing` |
| M24 | `src/probos/ward_room/threads.py` | `(*window, *window, MAX_WINDOW_ITEMS, agent_id),` | `(*window, *window, -1, agent_id),` | `test_a_long_window_is_counted_for_its_newest_items` |
| control | `src/probos/cognitive/ward_room_read_shadow.py` | `#: Pushes, misses and corrections not yet written, kept in memory;` | `#: Pushes, misses and corrections not yet written, in memory;` | none |

Twenty-four mutants and the control; none is slow. In M24, SQLite reads a limit of -1 as no limit.

**Campaign of record:** one run, with C1's tree id and the sha256 of the changed files. The change after round 3 touches one source file, `src/probos/routers/journal.py`, and only its docstring: rerun M21 and the control, and keep the other results while the files they mutate and T-1's file are byte-identical.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the change and its seams | `test_ad1438_ward_room_read_shadow`, `test_bf903_ward_room_scope`, `test_ward_room`, `test_proactive`, `test_ad1393_s3a_shadow_attention_policy`, `test_ad1393_s3b_attention_replay_report`, `test_ad1393_s3c_shadow_atomic_write_and_run`, `test_ad1393_s2a_crew_attention_metrics` |
| G2 readers of the changed files | `test_combo_a_ad576b_retry`, `test_bf198_router_proactive_dedup`, `test_bf1020_s1_cut_notices`, `test_bf976_withdrawal_ledger`, `test_ad1228_standing_interest_store`, `test_duty_schedule`, `test_bf236_dispatch_dedup_gate`, `test_ad1346_admission_store_census`, `test_ad1346_admission_service`, `test_ad1428_s2_credit_census`, `test_ad672_concurrency_manager`, `test_ad1228_standing_interest_e2e`, `test_bf989_guided_reminiscence_recall`, `test_ad1323_continue_extension_seam` |
| G3 settings | `test_config`, `test_ad1270e1_config_facade`, `test_ad1152_agentic_correlation`, `test_ad1185_config_profiles`, `test_bf926_config_readers` |
| G4 ledger (C2) | `test_ad1184_ad_ledger` |

**Repository checks:** with `--check`: `check_config_facade.py`, `check_config_profiles.py`, `gen_config_reference.py`, `gen_capability_truth.py`; `gen_ad_ledger.py --check` (C2).

**Reviewer's checklist (properties to verify).** (a) With the setting `off`, a think and a notice run no new read, write or await: each hook is behind `_marks is not None`, `_shadow is not None` or `_read_shadow is not None`. Two things happen in every mode. The journal's prune visits the table, as it does the others: Startup creates the table if absent. Off appends no observations; existing counts remain until normally pruned. And a shed result carries one metadata key, which nothing but this change reads. (b) `_gather_context` is unchanged. (c) No Exception of the counter reaches the think, and none of its table reaches start-up. (d) The table and the route hold ids, counts and times, and no text. (e) No text claims that the counter shows what an agent read; it shows what was put before it. (f) A miss and its correction have one time, and neither is remembered as written before the journal said so. (g) A think that the agent shed credits no post as shown. (h) One settle holds at most 500 items for each channel.

## 8. Pull request paragraph

> **Count Ward Room posts marked read but never shown (#2311).**
>
> An agent's read marker can move past posts that the agent was never shown. A new counter, off by default, measures how often: it compares each marker before and after a think and records, per agent and channel, how many posts were shown, pushed by the router, or missed (AD-1438). It changes no marker and no prompt. The counts are kept in a new table of the cognitive journal and can be read at `/api/journal/ward-room-reads`, for the last 1 to 168 hours. Count mode counts only the newest 500 items per channel and window and undercounts larger windows. Startup creates the table if absent. Off appends no observations; existing counts remain until normally pruned. A think that an agent sheds for want of a slot is counted as one without an answer; its result now says so in its metadata. Turning it on needs `proactive_cognitive.ward_room_read_positions: count` and a restart. Not covered: the week of live counts, the consistency test and the two baseline runs. Refs #2311.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

**#2311 stays open.** One of its four "Done when" lines is met by this change; the other three need the vessel or a later item.

> The counter is on main (pull request [number], merge commit [commit]), and it is off.
>
> **Built (AD-1438):** with the setting on, each think records how many posts the read marker passed, per agent and channel: shown to the agent, pushed to it by the router, or missed. A post missed once and shown later is taken back. Nothing the crew sees or does changes.
>
> **To start the week:** in the vessel's `config/system.yaml`, under `proactive_cognitive:`, add `ward_room_read_positions: count`, and restart. To stop it, remove the line and restart: nothing more is counted. The rows already made stay in the journal until it prunes them as usual, but the report shows only those from the hours you ask for (1 to 168).
>
> **To read it:** `GET /api/journal/ward-room-reads` covers the last 7 days. `never_shown` is the number to report: posts passed in those days and not shown or pushed up to now, so it can still fall a little. Count mode counts only the newest 500 items per channel and window and undercounts larger windows.
>
> **Save the report when the week ends.** From then on its first rows leave the 7-day report.
>
> **Still open here:** the week of live counts; the consistency test; both baseline runs.

## 10. Acceptance criteria

- [ ] **Issue line 1 ("The counter runs off by default, is byte-identical when off, and has a test"): met** by the default `off`, by T-1's on-or-off test and by the unchanged tests of section 2.4. "Byte-identical" is read as: the think, the notice, the markers and the prompt. Outside it are the metadata key of a shed result and the journal, whose prune visits the table in every mode: Startup creates the table if absent. Off appends no observations; existing counts remain until normally pruned.
- [ ] **Issue line 2 (a week of live counts): not met by this change.** It needs the vessel.
- [ ] **Issue lines 3 and 4 (the consistency test, both baselines): not met by this change.** A later item.
- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] The two generated files hold the one new field, and the counts and hashes that follow from it, and nothing else new.
- [ ] The repository checks of section 7 and G4 pass.
- [ ] No text from section 8, no comment of section 9 and no tracker block of 3.1 holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request, without a keyword that ends an issue.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 37 SEARCH/REPLACE blocks: 30 in `src/` (Q-1 one, Q-2 one, Q-3 two, Q-4 one, Q-7 four, Q-8 eight, Q-9 six, Q-10 four, Q-11 one, Q-12 two), 5 in the tests (T-2 one, T-3 one, T-4 three), 2 trackers (Q-GK1, Q-GK2). Three new files beside this contract (Q-5, Q-6, T-1). Generated files 2 in C1. Date placeholders 2 in the tracker blocks. T-1 25 functions, 35 cases; mutants 24 (M1 to M24), control 1, slow 0.

**What the Captain would notice:** nothing in how the crew behave, on or off. With the setting on, a report shows for each crew member and channel how many posts went by unseen.

## 11. What this does not change

`_gather_context`, `update_last_seen`, the `PUT` route that marks a channel read, `get_unread_counts`, the router's choice of whom to notify, the crew attention shadow, direct messages, any prompt, and any schema of `ward_room.db`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `6c7b7e8eeb56fdf23318ea27a6725b6eb4351634`)

| Claim | Evidence |
|---|---|
| The marker stores the current time and gets no list of posts | `ward_room/messages.py:824-833` |
| The gather runs before the two early returns | `proactive.py:1423`, `:1439-1440`, `:1443-1444` |
| Three marking calls, three filters | `proactive.py:2408-2428`, `:2435-2466`, `:2474-2500` |
| An answer is a success with a result; `[NO_RESPONSE]` is one | `proactive.py:1512`, `:1548-1549` |
| The router's memory of answers lasts 600 seconds, and is cleared when it handles an event, at most once a minute | `ward_room_router.py:193-204`, `:469` |
| The report takes 1 to 168 hours, and its query reads only rows inside them | `cognitive/crew_attention_metrics.py:39`; Q-7's `WHERE at >= ? AND at < ?`; Q-11's `since` |
| A notice carries the thread's opening and its last five replies | `ward_room_router.py:40`, `:610-634` |
| The post that set a notice off is an id in it, not text; it can stand before the last five replies, because each author's waiting post is routed in turn against a thread read afresh | `ward_room_router.py:369-420`, `:512`, `:616`, `:628`, `:801` |
| A denied or refused notice is not counted as dispatched | `ward_room_router.py:834-857` |
| The journal's older tables are made at start-up without containment; only the added column of S3c is contained | `cognitive/journal.py:341-350` |
| A new endpoint needs a happy path, an error case and an input check; the sibling routes are tested over httpx | `docs/development/engineering-principles.md:57`; `tests/test_ad1393_s2a_crew_attention_metrics.py:51-57` |
| A row whose commit raised may still be published by a later writer | the docstring of `record_crew_attention_shadow`, `cognitive/journal.py:689-721` |
| The Ward Room records the agent's own posts under `agent.id` | `proactive.py:3235`, `:4348`; `ward_room_pipeline.py:389` |
| The journal's shadow table is the precedent, with prune, record and read | `cognitive/journal.py:233-254`, `:505-522`, `:689-721`, `:1344-1366` |
| The journal is a declared store with bounded retention, 14 days by default | `cognitive/storage_declarations.py:69-91`; `config_models/emergence.py:381-383` |
| The shadow is wired before the loop starts and given to the router | `startup/finalize.py:4759-4762`, `:4850`, `:6028-6044` |
| The largest window of the journal's routes is 168 hours | `routers/journal.py:88` |
| The facade test counts 1944 fields | `tests/test_ad1270e1_config_facade.py:1618` |
| A mode setting is an existing shape | `docs/development/config-reference.md:971`, `:1144` |
| A shed think returns a success with `[NO_RESPONSE]` outside the cycle, and the same `except` takes a ValueError of the cycle | `cognitive/cognitive_agent.py:8723-8744`; `cognitive/concurrency_manager.py:129-133` |
| `metadata` holds facts about how a result was made, and defaults to an empty dict | `types.py:88-104` |
| The loop already imports from the agent's module | `proactive.py:39` |
| Today's read of a channel walks the same rows, with a limit | `ward_room/threads.py:451-502` |
| `lookup.py` has a `MAX_LISTED` of 4 for another purpose, hence another name | `ward_room/lookup.py:57` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing else moves a marker | Grep `update_last_seen\|last_seen` in `src/probos` | the three calls, the route, the store and its service; `subscribe` writes it for a new member only (`messages.py:799-804`) | yes |
| None of the new names exists | Grep `get_last_seen\|list_items_between\|ward_room_reads\|awaiting_items\|ward-room-reads\|ward_room_read_positions` in `src` | no file | yes |
| Nor do the three added after round 2 | Grep `MAX_WINDOW_ITEMS\|SHED_METADATA_KEY\|_was_answered` and a `"shed"` key in `src` of the round-2 candidate | no file | yes |
| Only one path gives a proactive think a `[NO_RESPONSE]` that no model saw | Grep `result="\[NO_RESPONSE\]"` in `src`; Grep `"llm_output": "\[NO_RESPONSE\]"` in `cognitive_agent.py` | two results: `:8646`, for `ward_room_notification` only, and `:8742`, the shed path. Three decisions (`:5064`, `:6608`, `:6884`), each after a model call on the context | yes |
| No test lists the journal's tables | Grep `sqlite_master` in `tests/*journal*.py` | nothing | yes, for files of that name; the broad gate covers the rest |
| No test names all journal routes | Grep `/api/journal` in `tests` | three files (`test_ad1393_s2a_crew_attention_metrics.py`, `test_ad1393_s2b_crew_attention_conversation.py`, `test_ad1393_s3b_attention_replay_report.py`), each its own route | yes |

## 15. Prior Art and Blind Spots

- **AD-1393 S3a to S3c (internal).** The shadow, its table and its wiring are the pattern. Not taken: its buffer and flush loop, because a settle writes at most a few rows for each think.
- **Consumer offsets (external).** Message brokers name this defect: an offset saved before the work is done loses a message when the work fails (see the [Conduktor guide](https://docs.conduktor.io/learn/advanced/consumers/delivery-semantics)). The counter measures that loss; BF-1174 moves the save.
- **Reference projects.** None on the list bears on read positions; no row changes.
- **Blind spot: a zero that means nothing.** The report names the mode, so a week that was never turned on cannot be read as a week without misses.
- **Blind spot: the count is about what was put in the context.** What a prompt builder may still cut from it later is not seen here.
- **Considered, deferred:** time to notice and ages (#2316), and perception receipts (#2325), which can use the same table's store.
