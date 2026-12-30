# BF-1174: a read marker passes only what was shown or counted

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30 (the second generated file, and the form of the mutation table), and again after round 1 of the review: a shed think is no answer, and a long backlog is read in part (Q-4, Q-5, Q-6, T-1, five mutants), and after round 2: the gather hands the counter what it found, because the Ward Room and the router can change during the think (Q-4, Q-5, the new Q-8, T-1, seven mutants), and after AD-1438's round 4, in prose only
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2312 (epic #2310). It stays open after this change: section 9.
**Dependencies:** AD-1438 (#2311), whose commit C1 comes first in the same batch. **Base:** commit `e3e552d15b348ad47a812b3df0c978f81b282bcb`, tree `6c7b7e8eeb56fdf23318ea27a6725b6eb4351634`, with AD-1438's C1 on top ("the stacked base"). `:N` is a line of the Base before AD-1438. Each SEARCH stands once in the stacked base; section 3 names the ones that need AD-1438's text.
**Number:** BF-1174, given by the orchestrator.
**Kind:** one more value of a setting (off by default), eight source files edited, no schema change. **Size:** 20 edit blocks in `src/`, 2 tracker blocks, 1 new test file of 19 functions (25 cases).

Design: holds: the three reads of `_gather_context` stay as they are for `off` and `count`. With `saved`, one new method reads each channel from the agent's saved position, and the position is saved after the think has answered, at the newest item that read reached. Everything passed was either shown or named in a line that says how many were left out. The counter lists the same windows later, so the gather hands it the left-out ids and two bounds on what may count; section 2.2 goes through what else can change in between.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

An agent's Ward Room read marker moves past posts that it was never shown. Afterwards `get_unread_counts` says 0, so the agent, and whoever reads the marker, believes that it is up to date. #2312 reproduces four cases.

## 2. Decisions

### 2.1 Is it a defect, and how far does it reach

Yes, all four cases, on reading; run R1 of section 4 is the probe.

| Case (#2312) | Why, on the Base |
|---|---|
| **A. Busy channel:** 12 new, 5 shown, unread 0 | limits of 5, 3 and 2 (`proactive.py:2405-2407`, `:2432-2434`, `:2471-2473`), then the marker is set to now (`:2426`, `:2464`, `:2498`) |
| **B. Older than the window:** 2 unread, 1 shown, unread 0 | `since` is one cooldown ago (`:2401-2402`), not the marker |
| **C. All Hands notice:** nothing shown, unread 0 | the filter at `:2436-2439` drops `inform` threads. The comment says that they were "already consumed", but the router never pushes them (`ward_room_router.py:524-526`), so nobody consumed them |
| **D. Idle agent:** no think, unread 0 | the gather (`:1423`) comes before the return for idleness (`:1439-1440`) |

`update_last_seen` stores the current time (`ward_room/messages.py:828-832`), so a post that lands during the read is passed too.

**What reading adds to the issue.**

1. **Case C is about All Hands only.** The department and Recreation reads show `inform` threads today, without saying that no reply is needed.
2. **A failed think loses posts as an idle one does.** The gather has marked them.
3. **Longer windows need a longer memory of answers.** The router forgets after 600 seconds that an agent answered a thread (`ward_room_router.py:193-198`). Today's window is one cooldown (300 seconds by default), so that was usually enough. From a saved position the window can be hours, and a thread the agent answered long ago would come back and invite a second answer. The Ward Room itself knows: the agent has a later post in that thread. AD-1438's `awaiting_items` uses both.
4. **Today an agent that stays silent is shown the same posts again**, because `[NO_RESPONSE]` does not set `_last_proactive` (`:1549-1627`) and the window still holds them. With the saved position each post is shown once.
5. **An empty department read never moves the marker today** (`if activity:`, `:2408`). A channel whose only new item is the agent's own post, or a deleted reply, older than one cooldown, keeps an unread count of 1.

**Reach:** every crew member that thinks proactively, in three channels. Direct messages have their own path (`_check_unread_dms`) and are not touched.

### 2.2 The repair

The four choices of the consult hold against the code. One detail is decided again here (choice 4).

| Choice | Decided | Other options, and why not |
|---|---|---|
| **1. When the position is saved** | after a think that ended with an answer, `[NO_RESPONSE]` included; at the newest item the read reached. A think that the agent shed for want of a slot (AD-672) reads as `[NO_RESPONSE]` too, but no model saw the context: AD-1438's `_was_answered` tells the two apart, and a shed think saves nothing | only after a post: a quiet agent would see the same posts for ever. Before the call: a failed think loses them |
| **2. More than fits** | show the newest, say how many were left out and how old the oldest is, and pass them all | oldest first, by pages: a busy channel can fall behind for ever. Wait for AD-1396's digests: leaves the defect until then |
| **3. `inform` notices** | shown once while unread, in all three channels, with "no reply needed" | shown without the mark: invites replies. Kept out but counted: the agent would know that it missed a notice and not what it said |
| **4. One call for all users** | `update_last_seen(..., up_to=...)`, which moves a position forward only | the consult wanted the call to carry the shown and left-out counts. The store would ignore them, and the counter must not take them from the code it checks. They travel to the agent as a line and to the counter as ids; what else the counter is handed stands under "What the counter is handed" |

**No schema change:** `memberships.last_seen` exists.

**Where the new path stands.** Ranked by safety of the `off` state, size and clarity:

1. **Chosen: one new method, called before today's three reads, which then find no channel.** No line of today's reads changes, so `off` is the same code.
2. Change the three reads in place, each with an `if`. Six branches in code that the repair will one day replace.
3. A new module that owns the whole read. More to wire, and the loop's state (router, cooldowns, names) would be handed over piece by piece.

**The end of the window.** Items are read up to, and not including, the current clock reading. Every item with an earlier time has its insert queued on the connection before this read (`create_thread` and `create_post` take the time and queue the insert without giving way in between: `threads.py:572-579`, `messages.py:241-247`). So nothing can appear later behind the saved position, and an item made in the same clock tick waits for the next think. These two are the only inserts of threads and posts, and no UPDATE changes `created_at` (section 14).

**How much is read.** A gather runs before the idle guard and is repeated by each think that ends without an answer, so its size must not follow the backlog. Two bounds, for each channel:

1. The ids: at most the newest 500 of the window (`MAX_WINDOW_ITEMS`, in AD-1438's `list_items_between`). `left_out` therefore holds at most 500 ids for each channel.
2. The texts: only the items from the oldest chosen one on, at most 500. The chosen items are among the newest 500, so this misses one only in the case of the next paragraph.

When the list is full, older items may stand behind it. The position passes them too, and the agent is told so: "at least" so many more posts, and that only the newest 500 items were counted, back to a given age. The line is then written even when none of the 500 waits, so the prompt builders show it without any item. Ranked against it: (2) a count and an oldest time of the rest from the store: exact, but own and answered posts must then be told apart in SQL, for a figure that no reader acts on; (3) reading on from the oldest page: a busy channel can fall behind for ever (choice 2); (4) leaving the backlog without a bound until `saved` is turned on: the bound is small, and a precondition in prose is easily missed.

**What the counter is handed.** The counter lists each passed window again when the think has ended. Its list can differ from the gather's, because the model call lies between them:

| What changes during the think | What the counter would then say |
|---|---|
| Retention deletes a listed thread, and the gather's list was full | an older item takes the free place in the newest 500. The agent's notice covered it ("only the newest 500 items were counted"), and it would count as missed |
| The router forgets an answer older than 600 seconds (`ward_room_router.py:193-204`, `:469`) | a later post in that thread, which the gather left out as answered, would wait again and count as missed |
| The agent's own answering post is deleted | the same |

So `ReadUpTo` also carries the ids of the listed items that did not wait (`not_waiting`) and, for each channel whose list was full, the time and id of its oldest item (`floors`). `settle` drops the waiting items in that set or below that floor, before it counts. The floor has the id as well as the time, because the list is ordered by both. Everything else still counts: an item newer than the list, or one that waited and was neither shown nor left out, is a miss. That happens when somebody marks the channel read during a think (`routers/wardroom.py:459-464`).

The counter takes these hints only from a think that answered. Without an answer the agent was told nothing, so if its marker moved all the same, each post counts as missed. The first version handed the left-out ids over in that case too, which would have hidden misses.

Ranked: (1) chosen, the two bounds above; (2) counting only the items of the gather's list: also hides a post that nobody accounted for; (3) an upper and lower bound in the SQL: a wider shared method, and it does not cover the router's memory; (4) letting the gather count: the measurement would repeat the reasoning it is meant to check. What (1) costs: the counter now believes the gather on which items did not wait. Both already use the same rule for that (`awaiting_items`), so no independent check is lost.

What else `settle` takes from the live state, and why it needs no hint:

| It takes | Can it differ from the gather's |
|---|---|
| the start of the window (`before`, read just before the gather) | only when somebody marks the channel read between the two reads. What lies between was passed unseen: a miss |
| the end (the saved position, read again) | it is the gather's newest item, or later when somebody marked the channel read: see above |
| `own` | the same three names; a callsign that changes during the think is covered by `not_waiting` |
| `answered` and `deleted` | towards answered or deleted: the item is no longer counted, and no miss comes of it. Back again: covered by `not_waiting` |
| an item inside the window that the gather did not list | none: see "The end of the window". With a clock that was set back there can be one, and it is a miss |
| another think of the same agent | none: the loop awaits one think after the other (`proactive.py:1126`, `:1260`) |

**If the newest items cannot be fetched.** The ids are listed first and the texts fetched second. When every chosen item is gone from the second read (deleted in between, or pushed out by more than 500 new posts), that channel is skipped for this think: nothing shown, nothing passed.

**How BF-226 stays true.** BF-226 marks All Hands and Recreation even when nothing is shown, so that an unread count does not grow without bound. With `saved`, the position passes every item the read saw: shown, left out, own, answered or deleted. After a think that answered, the count holds only what arrived since. When there is no item, there is no unread count to lower.

**Coordination.** AD-1396 (#1976) can demote a post to a digest and pass it with the same `up_to` call, with its own ids in the left-out set. A crew member in stasis (AD-1423, #2070) does not think, so its position does not move. For AD-1392 (#1972), posts caused per post must be compared before and after on the vessel (section 9); per think the read shows at most today's 5, 3 and 2 items.

### 2.3 Out of scope, recorded

- Digests, ranking and admission (AD-1396), ages on items (#2316), read positions for direct messages.
- Removing today's path. When the vessel has run `saved` and the numbers hold, a later item makes it the default and drops the old reads.
- The unread counts that a chain may query while a think runs (`cognitive/sub_tasks/query.py:126`) are then the true ones and not 0. That is the purpose; whether it changes behaviour is part of the vessel's reading.
- **A miss that is one only by three coincidences.** A think fails or is skipped, the router forgets an answer during it, and somebody marks the channel read during it. The later post in that thread then counts as missed. It was in fact marked read and never shown, so the number is not wrong, only strict.
- **Counts that can be low, never a miss too many.** A post that was shown or left out and is deleted, or whose thread the agent answers, before the counter lists again is in no column. If the marker was moved past the list by hand, newer posts can push listed ones out of the counter's 500.

### 2.4 Consumers and tests

| Who | What happens |
|---|---|
| `tests/test_proactive.py:861-940`, `:1728-1821`; `tests/test_ward_room.py` | nothing: they pin `off` and stay green |
| `tests/test_bf903_ward_room_scope.py` | nothing: `update_last_seen` keeps its guard and its two-argument form |
| `tests/fixtures/ad1346_store_census.py:253` | nothing: the write stays in the same function |
| the `PUT` route at `routers/wardroom.py:459-464` | nothing: "mark as read" passes no `up_to` and still means now |
| the counter's mode name in `routers/journal.py` | reports `saved` by itself |
| `tests/test_ad1438_ward_room_read_shadow.py`, which calls `settle` itself | nothing: the two new arguments are optional, and empty they change nothing |

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1, on top of AD-1438's C1: this contract, Q-1 to Q-8, T-1, and the two generated files below, subject `BF-1174: a read marker passes only what was shown or counted (#2312)`. C2: the trackers and the ledger pair, shared with the batch. Bodies end `Refs #2312.`

**These blocks need AD-1438's C1 (their SEARCH is not on the Base):** Q-1; Q-4; in Q-5 the first, the second and the last two; both of Q-7; all of Q-8. **One path is new to C1's list after round 2:** `src/probos/cognitive/ward_room_read_shadow.py` (Q-8). The other blocks' SEARCH texts stand once in the Base and in the stacked base. AD-1438's text was revised after its first and its second review, and after its third only in a docstring of `routers/journal.py`; each of these SEARCH texts was compared with the revised text and stands there once. AD-1438 now edits `cognitive_agent.py` too (its Q-12, at `:887` and `:8734`), away from both blocks of Q-6. Q-5 also calls AD-1438's `_was_answered`.

**Generated files (C1), after Q-1:**

- `docs/development/config-reference.md` by `PY scripts/gen_config_reference.py`: the one row of `ward_room_read_positions` changes its type and its text.
- `docs/development/config-facade-baseline.yaml` by `PY scripts/check_config_facade.py --update-baseline`: two lines, the `schema_sha256` rows of `ProactiveCognitiveConfig` and `SystemConfig`. The digest covers the allowed values of a field, and Q-1 adds one. The first draft expected no change here; the build showed that this was wrong.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; any existing test that needs a change to pass.

### Q-1: `src/probos/config.py` (one block)

SEARCH:
```python
    ward_room_read_positions: Literal["off", "count"] = Field(
        default="off",
        description=(
            "AD-1438: off counts nothing. count records, per think, how many Ward Room posts an agent's read marker "
            "passed without the agent being shown them, in the cognitive journal's ward_room_reads table (read it at "
            "/api/journal/ward-room-reads). It changes no marker and no prompt."
        ),
    )
```
REPLACE:
```python
    ward_room_read_positions: Literal["off", "count", "saved"] = Field(
        default="off",
        description=(
            "AD-1438: off counts nothing. count records, per think, how many Ward Room posts an agent's read marker "
            "passed without the agent being shown them, in the cognitive journal's ward_room_reads table (read it at "
            "/api/journal/ward-room-reads). It changes no marker and no prompt. BF-1174: saved counts too, and reads "
            "each channel from the agent's saved position, says how many posts were left out, and saves the position "
            "only after the think has answered."
        ),
    )
```

### Q-2: `src/probos/ward_room/messages.py` (one block, base `:824-833`)

SEARCH:
```python
    async def update_last_seen(self, agent_id: str, channel_id: str) -> None:
        """Set last_seen to now (marks all as read)."""
        if not self._db:
            return
```
REPLACE:
```python
    async def update_last_seen(self, agent_id: str, channel_id: str, *, up_to: float | None = None) -> None:
        """Set last_seen to now (marks all as read), or move it forward to ``up_to`` (BF-1174, #2312).

        A position at or past ``up_to`` stays, so an agent's parallel thinks cannot move it back.
        """
        if not self._db:
            return
        if up_to is not None:
            await self._db.execute(
                "UPDATE memberships SET last_seen = ? WHERE agent_id = ? AND channel_id = ? AND last_seen < ?",
                (up_to, agent_id, channel_id, up_to),
            )
            await self._db.commit()
            return
```

### Q-3: `src/probos/ward_room/service.py` (one block, base `:536-538`)

SEARCH:
```python
    async def update_last_seen(self, agent_id: str, channel_id: str) -> None:
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "update_last_seen")  # BF-903
        await self._messages.update_last_seen(agent_id, channel_id)
```
REPLACE:
```python
    async def update_last_seen(self, agent_id: str, channel_id: str, *, up_to: float | None = None) -> None:
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "update_last_seen")  # BF-903
        await self._messages.update_last_seen(agent_id, channel_id, up_to=up_to)
```

### Q-4: `src/probos/ward_room/unread.py` (two blocks)

SEARCH:
```python
from collections.abc import Collection, Iterable
```
REPLACE:
```python
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
```

SEARCH:
```python
        waiting.append(item)
    return waiting
```
REPLACE:
```python
        waiting.append(item)
    return waiting


#: BF-1174 (#2312): the line under an ``inform`` notice in an agent's context.
NO_REPLY_NEEDED = "[notice: no reply needed]"


def left_out_notice(count: int, channel_name: str, oldest_age: str, *, in_part: bool = False) -> str:
    """BF-1174 (#2312): what an agent is told of the unread posts its context does not show.

    ``in_part``: the list was full (``MAX_WINDOW_ITEMS``), so ``count`` is a lower bound and ``oldest_age`` is the age of
    the oldest item in the list.
    """
    noun = "post is" if count == 1 else "posts are"
    if in_part:
        return (
            f"[not shown: at least {count:,} more unread {noun} in {channel_name}; only the newest {MAX_WINDOW_ITEMS:,} "
            f"items were counted, back to {oldest_age} ago.]"
        )
    return f"[not shown: {count:,} more unread {noun} in {channel_name}; the oldest was made {oldest_age} ago.]"


@dataclass(frozen=True)
class ReadUpTo:
    """BF-1174 (#2312): what one gather read. The think saves ``positions``; the rest is for the counter (AD-1438), which
    lists the channels again after the think, when the Ward Room and the router may have changed.

    ``positions``: channel id -> the newest item's time. ``left_out``: the posts the agent was told it was not shown.
    ``not_waiting``: the listed items that were the agent's own, answered or deleted. ``floors``: channel id -> the
    oldest item's time and id, only where the list was full; the agent was told that nothing older was counted.
    """

    positions: dict[str, float] = field(default_factory=dict)
    left_out: frozenset[str] = frozenset()
    not_waiting: frozenset[str] = frozenset()
    floors: dict[str, tuple[float, str]] = field(default_factory=dict)
```

### Q-5: `src/probos/proactive.py` (eight blocks, base `:7`, `:34`, `:845` twice, `:1423`, `:1504`, `:1508`, `:2402`)

SEARCH:
```python
    READ_THOUGHT,
    WardRoomReadShadow,
)
```
REPLACE:
```python
    READ_THOUGHT,
    WardRoomReadShadow,
)
from probos.ward_room.unread import (  # BF-1174 (#2312)
    MAX_WINDOW_ITEMS,
    NO_REPLY_NEEDED,
    ReadUpTo,
    awaiting_items,
    left_out_notice,
)
```

SEARCH:
```python
    def _own_names(self, agent: Any) -> set[str]:
```
REPLACE:
```python
    #: BF-1174 (#2312): read each channel from the saved position; False (the default) keeps the reads of one cooldown.
    _from_saved_position: bool = False
    #: BF-1174: the context key that carries a ReadUpTo from the gather to the think; it never reaches the agent.
    _READ_UP_TO = "_ward_room_read_up_to"

    def set_read_from_saved_position(self, enabled: bool) -> None:
        """BF-1174: turn the read from the saved position on or off. Public setter (LoD)."""
        self._from_saved_position = enabled

    async def _gather_unread_ward_room(
        self, context: dict[str, Any], agent: Any, channels: tuple[tuple[Any, str, int], ...], own: set[str], router: Any,
    ) -> None:
        """BF-1174 (#2312): show each channel's newest unread items and say how many more there are.

        ``channels`` holds (channel or None, the label an item carries, the most items shown). Nothing is saved here:
        the context gets a ``ReadUpTo``, which the think saves once it has answered. An item made in this very clock
        tick is not read, so none can appear later behind the position. A channel the agent does not belong to is read
        one cooldown back. At most the newest ``MAX_WINDOW_ITEMS`` of a channel are read; past that the notice says so.
        """
        ward_room = self._runtime.ward_room
        saved = await ward_room.get_last_seen(agent.id)
        now = time.time()
        window = self._agent_cooldowns.get(agent.id, self._default_cooldown)
        activity: list[dict[str, Any]] = []
        notices: list[str] = []
        positions: dict[str, float] = {}
        left_out: set[str] = set()
        not_waiting: set[str] = set()
        floors: dict[str, tuple[float, str]] = {}
        for channel, label, limit in channels:
            if channel is None:
                continue
            after = saved.get(channel.id, now - window)
            items = await ward_room.list_items_between(agent.id, channel.id, after, math.nextafter(now, 0.0))
            if not items:
                continue
            waiting = awaiting_items(items, agent_id=agent.id, own=own, router=router)
            not_waiting.update({item["post_id"] for item in items} - {item["post_id"] for item in waiting})
            chosen = waiting[-limit:]
            wanted = {item["post_id"] for item in chosen}
            shown: set[str] = set()
            if chosen:
                since = math.nextafter(chosen[0]["created_at"], 0.0)  # that read starts after ``since``: keep the oldest
                for item in await ward_room.get_recent_activity(channel.id, since=since, limit=MAX_WINDOW_ITEMS):
                    if item["post_id"] not in wanted:
                        continue
                    text = activity_text(item)
                    if item.get("thread_mode") == "inform":
                        text = f"{text}\n{NO_REPLY_NEEDED}"
                    activity.append({
                        "type": item["type"], "author": item["author"], "body": text,
                        **({"channel": label} if label else {}), "net_score": item["net_score"],
                        "post_id": item["post_id"], "thread_id": item["thread_id"], "created_at": item["created_at"],
                    })
                    shown.add(item["post_id"])
                if not shown:
                    continue  # every chosen post is gone from the second read: pass nothing this time
            rest = [item for item in waiting if item["post_id"] not in shown]
            in_part = len(items) >= MAX_WINDOW_ITEMS  # older items may stand behind a full list; the agent is told so
            if in_part:
                floors[channel.id] = (items[0]["created_at"], items[0]["post_id"])
            if rest or in_part:
                left_out.update(item["post_id"] for item in rest)
                oldest = items[0] if in_part else rest[0]
                age = format_duration(now - oldest["created_at"])
                notices.append(left_out_notice(len(rest), channel.name, age, in_part=in_part))
            positions[channel.id] = items[-1]["created_at"]
        if activity:
            context["ward_room_activity"] = activity
        if notices:
            context["ward_room_left_out"] = notices
        context[self._READ_UP_TO] = ReadUpTo(positions, frozenset(left_out), frozenset(not_waiting), floors)

    async def _save_read_positions(self, agent_id: str, read: ReadUpTo) -> None:
        """BF-1174 (#2312): move the agent's positions to what this think accounted for. A failure is logged, and the
        channel's posts are then shown again."""
        for channel_id, up_to in read.positions.items():
            try:
                await self._runtime.ward_room.update_last_seen(agent_id, channel_id, up_to=up_to)
            except Exception:
                logger.warning(
                    "BF-1174: the read position of %s in channel %s was not saved; its posts are shown again",
                    agent_id, channel_id, exc_info=True,
                )

    def _own_names(self, agent: Any) -> set[str]:
```

SEARCH:
```python
import json
import hashlib
import logging
import re
```
REPLACE:
```python
import json
import hashlib
import logging
import math
import re
```

SEARCH:
```python
        context_parts = await self._gather_context(agent, trust_score)
```
REPLACE:
```python
        context_parts = await self._gather_context(agent, trust_score)
        # BF-1174 (#2312): how far that read reached; saved below, once the think has answered.
        _read = context_parts.pop(self._READ_UP_TO, None) if self._from_saved_position else None
```

SEARCH:
```python
            standing_settled = await self._settle_standing_interest_notices(agent.id, standing_taken, result)
```
REPLACE:
```python
            standing_settled = await self._settle_standing_interest_notices(agent.id, standing_taken, result)
            if _read is not None and self._was_answered(result):  # BF-1174: [NO_RESPONSE] is an answer, a shed think is not
                await self._save_read_positions(agent.id, _read)
```

SEARCH:
```python
                    since = time.time() - cooldown
```
REPLACE:
```python
                    since = time.time() - cooldown

                    if self._from_saved_position:  # BF-1174 (#2312): instead of the three reads below, which find no channel
                        recreation = next((c for c in channels if c.name == "Recreation"), None)
                        await self._gather_unread_ward_room(
                            context, agent,
                            ((dept_channel, "", 5), (all_hands_ch, "All Hands", 3), (recreation, "Recreation", 2)),
                            self_ids, wr_router,
                        )
                        dept_channel, all_hands_ch, channels = None, None, []
```

SEARCH:
```python
                    agent, _marks, READ_THOUGHT if self._was_answered(result) else READ_FAILED, context_parts,
                )
```
REPLACE:
```python
                    agent, _marks, READ_THOUGHT if self._was_answered(result) else READ_FAILED, context_parts,
                    read=_read,
                )
```

SEARCH:
```python
        *, left_out: frozenset[str] = frozenset(),
    ) -> None:
        """AD-1438: hand the counter what this think showed: the context's posts, or none when no answer came."""
        activity = context_parts.get("ward_room_activity", []) if outcome == READ_THOUGHT else []
        await self._ward_room_read_shadow.settle(
            agent.id, marks, outcome=outcome, own=lambda: self._own_names(agent),
            shown={item["post_id"] for item in activity if item.get("post_id")},
            router=getattr(self._runtime, "ward_room_router", None), left_out=left_out,
        )
```
REPLACE:
```python
        *, read: ReadUpTo | None = None,
    ) -> None:
        """AD-1438: hand the counter what this think showed: the context's posts, or none when no answer came.

        ``read`` is what the gather read (BF-1174, #2312). It counts for nothing without an answer: the agent was then
        told of no post that was left out.
        """
        activity = context_parts.get("ward_room_activity", []) if outcome == READ_THOUGHT else []
        told = read if read is not None and outcome == READ_THOUGHT else ReadUpTo()
        await self._ward_room_read_shadow.settle(
            agent.id, marks, outcome=outcome, own=lambda: self._own_names(agent),
            shown={item["post_id"] for item in activity if item.get("post_id")},
            router=getattr(self._runtime, "ward_room_router", None),
            left_out=told.left_out, not_waiting=told.not_waiting, floors=told.floors,
        )
```

### Q-6: `src/probos/cognitive/cognitive_agent.py` (two blocks, base `:10238-10240`, `:12018-12019`)

SEARCH:
```python
        if not wr_activity:
            return None
        wr_lines = ["Recent Ward Room discussion:"]
```
REPLACE:
```python
        wr_left_out = context_parts.get("ward_room_left_out", [])  # BF-1174 (#2312)
        if not wr_activity and not wr_left_out:
            return None
        wr_lines = ["Recent Ward Room discussion:"]
        wr_lines.extend(f"  {notice}" for notice in wr_left_out)
```

SEARCH:
```python
            if wr_activity:
                pt_parts.append("Recent Ward Room discussion in your department:")
```
REPLACE:
```python
            wr_left_out = context_parts.get("ward_room_left_out", [])  # BF-1174 (#2312)
            if wr_activity or wr_left_out:
                pt_parts.append("Recent Ward Room discussion in your department:")
                pt_parts.extend(f"  {notice}" for notice in wr_left_out)
```

### Q-7: `src/probos/startup/finalize.py` (two blocks)

SEARCH:
```python
    if config.proactive_cognitive.ward_room_read_positions != "count":
```
REPLACE:
```python
    if config.proactive_cognitive.ward_room_read_positions not in ("count", "saved"):
```

SEARCH:
```python
        proactive_loop.set_ward_room_read_shadow(_ward_room_reads)  # AD-1438: None (the default setting) counts nothing
```
REPLACE:
```python
        proactive_loop.set_ward_room_read_shadow(_ward_room_reads)  # AD-1438: None (the default setting) counts nothing
        # BF-1174 (#2312): only "saved" reads from the saved position; it does not need the counter to be there.
        proactive_loop.set_read_from_saved_position(config.proactive_cognitive.ward_room_read_positions == "saved")
```

### Q-8: `src/probos/cognitive/ward_room_read_shadow.py` (three blocks; the file is new in AD-1438's Q-6)

SEARCH:
```python
from collections.abc import Callable, Collection, Iterable
```
REPLACE:
```python
from collections.abc import Callable, Collection, Iterable, Mapping
```

SEARCH:
```python
        left_out: Collection[str] = frozenset(),
    ) -> None:
        """Count what each marker passed since ``before``, and write the corrections that wait, of any agent.

        ``own`` gives the names the agent posts under. It is called in here, so that a lookup that raises costs the
        count and not the think. ``left_out`` holds the posts the agent was told it was not shown (BF-1174, #2312).
        """
```
REPLACE:
```python
        left_out: Collection[str] = frozenset(),
        not_waiting: Collection[str] = frozenset(),
        floors: Mapping[str, tuple[float, str]] | None = None,
    ) -> None:
        """Count what each marker passed since ``before``, and write the corrections that wait, of any agent.

        ``own`` gives the names the agent posts under. It is called in here, so that a lookup that raises costs the
        count and not the think. ``left_out`` holds the posts the agent was told it was not shown (BF-1174, #2312).

        The windows are listed here again, after the think, and by then retention may have deleted posts and the router
        forgotten answers. So BF-1174 also hands over what its own list held: ``not_waiting``, the posts that did not
        wait for the agent then, and ``floors``, channel id -> the time and id of the oldest item of a full list; the
        agent was told that nothing older was counted. Neither kind is counted. Any other post still is.
        """
```

SEARCH:
```python
                waiting = awaiting_items(items, agent_id=agent_id, own=names, router=router)
```
REPLACE:
```python
                floor = (floors or {}).get(channel_id)
                waiting = [
                    item for item in awaiting_items(items, agent_id=agent_id, own=names, router=router)
                    if item["post_id"] not in not_waiting
                    and (floor is None or (item["created_at"], item["post_id"]) >= floor)
                ]
```

### T-1: new file `tests/test_bf1174_saved_read_position.py`

```python
"""BF-1174 (#2312): with ``saved``, an agent's read marker passes only posts it was shown or was told were left out.

Cases A to D are #2312's, driven through ``_think_for_agent``, because the position now moves after the think. The ship
is AD-1438's: real WardRoomService, CognitiveJournal and ProactiveCognitiveLoop, a controlled clock, an agent that
records its context. ``_saved`` sets the loop's switch directly, so that on a tree without the repair each case goes
red on the marker or on what was shown, and not on a missing method.
"""

from __future__ import annotations

import ast
import inspect
import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.config import SystemConfig
from probos.proactive import ProactiveCognitiveLoop
from probos.startup.finalize import _wire_ward_room_read_shadow, finalize_startup
from probos.ward_room.unread import MAX_WINDOW_ITEMS
from tests.test_ad1438_ward_room_read_shadow import AGENT, DEPARTMENT, Ship, answer, one_slot_agent, open_ship
from tests.test_ad1393_s3a_shadow_attention_policy import _router


def _saved(ship: Ship) -> None:
    ship.loop._from_saved_position = True


def _notices(ship: Ship) -> list[str]:
    return ship.agent.contexts[-1].get("ward_room_left_out", [])


async def _counts(ship: Ship) -> list[tuple[int, ...]]:
    """The counter's rows as (items, shown, left out, missed)."""
    return [(row["items"], row["shown"], row["left_out"], row["missed"]) for row in await ship.rows()]


@pytest.mark.parametrize("case", ["A-busy", "B-older-than-the-window", "C-all-hands-notice", "D-idle"])
async def test_the_marker_passes_only_what_was_shown_or_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        if case == "A-busy":
            made = [await ship.thread(DEPARTMENT, f"T{number}") for number in range(12)]
            await ship.think()
            assert ship.shown() == {thread.id for thread in made[-5:]}
            assert _notices(ship) == ["[not shown: 7 more unread posts are in Engineering; the oldest was made 12s ago.]"]
            assert await ship.unread(DEPARTMENT) == 0
        elif case == "B-older-than-the-window":
            old = await ship.thread(DEPARTMENT, "OLD")
            ship.clock.now += 400
            new = await ship.thread(DEPARTMENT, "NEW")
            await ship.think()
            assert ship.shown() == {old.id, new.id} and _notices(ship) == []
            assert await ship.unread(DEPARTMENT) == 0
        elif case == "C-all-hands-notice":
            notice = await ship.thread("All Hands", "NOTICE", author="captain", mode="inform")
            await ship.think()
            assert ship.shown() == {notice.id}
            (item,) = ship.agent.contexts[-1]["ward_room_activity"]
            assert item["body"].endswith("\n[notice: no reply needed]") and item["channel"] == "All Hands"
            assert await ship.unread("All Hands") == 0
        else:
            waiting = await ship.thread(DEPARTMENT, "IDLE")
            ship.make_idle()
            await ship.think()
            assert ship.agent.contexts == [] and await ship.unread(DEPARTMENT) == 1
            ship.loop._duty_tracker = None
            ship.clock.now += 1000
            await ship.think()
            assert ship.shown() == {waiting.id} and await ship.unread(DEPARTMENT) == 0


@pytest.mark.parametrize("ending", ["no-answer", "raises"])
async def test_a_think_without_an_answer_moves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ending: str,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.thread(DEPARTMENT, "KEPT")
        if ending == "raises":
            ship.agent.answers = [ValueError("the think broke")]
            with pytest.raises(ValueError):
                await ship.think()
        else:
            ship.agent.answers = [answer("", success=False)]
            await ship.think()
        assert await ship.unread(DEPARTMENT) == 1
        ship.clock.now += 1000
        await ship.think()
        assert ship.shown() == {made.id} and await ship.unread(DEPARTMENT) == 0


async def test_a_think_the_agent_sheds_moves_nothing_and_the_next_one_shows_the_post(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real agent's only slot is taken: its result reads [NO_RESPONSE], and no model saw the post (AD-672)."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        ship.agent, llm = one_slot_agent()
        await ship.thread(DEPARTMENT, "SHED-POST")
        held = await llm.manager.acquire("direct_message", 8)
        await ship.think()
        await llm.manager.release(held)
        assert llm.calls == [], "premise: no model was asked"
        assert await ship.unread(DEPARTMENT) == 1
        ship.clock.now += 1000
        await ship.think()
        assert len(llm.calls) == 1 and "SHED-POST" in llm.calls[0][0]
        assert await ship.unread(DEPARTMENT) == 0


@pytest.mark.parametrize("case", ["waiting", "own"])
async def test_a_long_backlog_is_read_in_part_and_the_agent_is_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """The list is full, so older posts may stand behind it: the line says so, even when none of the listed ones waits."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.fill(DEPARTMENT, MAX_WINDOW_ITEMS + 3, author="peer" if case == "waiting" else AGENT)
        await ship.think()
        left = MAX_WINDOW_ITEMS - 5 if case == "waiting" else 0
        assert ship.shown() == (set(made[-5:]) if case == "waiting" else set())
        assert _notices(ship) == [
            f"[not shown: at least {left} more unread posts are in Engineering; only the newest 500 items were counted, "
            "back to 9s ago.]",
        ]
        assert await ship.unread(DEPARTMENT) == 0
        assert await _counts(ship) == ([(MAX_WINDOW_ITEMS, 5, left, 0)] if case == "waiting" else [])


async def test_a_thread_that_retention_deletes_during_the_think_makes_no_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The list was full. The older post that takes the deleted one's place has the same time as the oldest listed one,
    so only its id tells them apart; the agent's line covered it."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.fill(DEPARTMENT, MAX_WINDOW_ITEMS + 1)
        store = ship.ward_room._db
        await store.execute(
            "UPDATE threads SET created_at = (SELECT created_at FROM threads WHERE id = ?) WHERE id = ?",
            (made[1], made[0]),
        )
        await store.execute("UPDATE threads SET pinned = 1 WHERE id != ?", (made[1],))
        await store.commit()

        async def _retention() -> None:
            pruned = await ship.ward_room.prune_old_threads(retention_days=0)
            assert pruned["pruned_thread_ids"] == [made[1]], "premise: one listed thread is deleted"

        ship.agent.during = _retention
        await ship.think()
        assert await _counts(ship) == [(MAX_WINDOW_ITEMS - 1, 5, MAX_WINDOW_ITEMS - 6, 0)]


async def test_an_answer_the_router_forgets_during_the_think_makes_no_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real router: an answer older than 600 seconds is removed by its eviction pass during the think."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        router = _router(None)
        ship.runtime.ward_room_router = router
        talk = await ship.thread(DEPARTMENT, "TALK")
        await ship.ward_room.create_post(talk.id, AGENT, "my reply")
        router.record_agent_response(AGENT, talk.id)
        ship.clock.now += 1
        await ship.ward_room.create_post(talk.id, "peer", "a reply to it")
        ship.clock.now += 590
        new = await ship.thread(DEPARTMENT, "NEW")

        async def _next_event() -> None:
            assert router.has_agent_responded(AGENT, talk.id), "premise: remembered while the context was gathered"
            ship.clock.now += 20
            await router.route_event("ward_room_post_created", {"thread_id": talk.id, "wakes_crew": False})
            assert not router.has_agent_responded(AGENT, talk.id), "premise: forgotten before the count"

        ship.agent.during = _next_event
        await ship.think()
        assert ship.shown() == {new.id}
        assert await _counts(ship) == [(1, 1, 0, 0)]


@pytest.mark.parametrize(("case", "expected"), [("answered", (8, 5, 2, 1)), ("no-answer", (8, 0, 0, 8))])
async def test_a_marker_moved_past_the_list_during_the_think_still_counts_the_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, expected: tuple[int, ...],
) -> None:
    """Somebody marks the channel read, as the PUT route does, after one more post: nobody accounted for that post. When
    the think has no answer, the agent was not told of the others either."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        for number in range(7):
            await ship.thread(DEPARTMENT, f"T{number}")

        async def _mark_as_read() -> None:
            await ship.thread(DEPARTMENT, "LATE")
            await ship.ward_room.update_last_seen(AGENT, ship.channels[DEPARTMENT].id)

        ship.agent.during = _mark_as_read
        if case == "no-answer":
            ship.agent.answers = [answer("", success=False)]
        await ship.think()
        assert await _counts(ship) == [expected]


async def test_an_agent_that_stays_silent_is_shown_a_post_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.thread(DEPARTMENT, "ONCE")
        await ship.think()
        assert ship.shown() == {made.id}
        await ship.think()
        assert ship.shown() == set()


async def test_a_post_that_lands_during_the_read_stays_unread(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        first = await ship.thread(DEPARTMENT, "FIRST")
        read = ship.ward_room.get_recent_activity
        late: list[str] = []

        async def _with_a_late_post(channel_id: str, since: float, limit: int = 10) -> list[dict[str, Any]]:
            found = await read(channel_id, since, limit)
            if channel_id == ship.channels[DEPARTMENT].id and not late:
                late.append((await ship.thread(DEPARTMENT, "LATE")).id)
            return found

        monkeypatch.setattr(ship.ward_room, "get_recent_activity", _with_a_late_post)
        await ship.think()
        assert ship.shown() == {first.id} and await ship.unread(DEPARTMENT) == 1
        await ship.think()
        assert ship.shown() == set(late) and await ship.unread(DEPARTMENT) == 0


async def test_a_post_of_the_same_clock_tick_waits_for_the_next_think(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        first = await ship.thread(DEPARTMENT, "FIRST")
        same_tick = await ship.thread(DEPARTMENT, "SAME-TICK")
        ship.clock.now -= 1
        await ship.think()
        assert ship.shown() == {first.id} and await ship.unread(DEPARTMENT) == 1
        await ship.think()
        assert ship.shown() == {same_tick.id}


async def test_a_channel_whose_chosen_posts_cannot_be_fetched_is_not_passed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        await ship.thread(DEPARTMENT, "WAITING")
        monkeypatch.setattr(ship.ward_room, "get_recent_activity", AsyncMock(return_value=[]))
        await ship.think()
        assert ship.shown() == set() and _notices(ship) == []
        assert await ship.unread(DEPARTMENT) == 1


async def test_own_answered_and_deleted_items_are_passed_without_being_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-226's reason holds: no unread count stays behind for items that are not shown. The answer is older than the
    router remembers; the Ward Room still has it."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        answered = await ship.thread(DEPARTMENT, "ANSWERED")
        await ship.ward_room.create_post(answered.id, AGENT, "my reply")
        await ship.thread("All Hands", "MINE", author=AGENT)
        mine = await ship.thread("Recreation", "MINE TOO", author=AGENT)
        gone = await ship.ward_room.create_post(mine.id, "peer", "a reply that is deleted")
        await ship.ward_room._db.execute("UPDATE posts SET deleted = 1 WHERE id = ?", (gone.id,))
        await ship.ward_room._db.commit()
        ship.clock.now += 1000
        assert await ship.unread(DEPARTMENT) == 1, "premise: something is unread"
        await ship.think()
        assert ship.shown() == set() and _notices(ship) == []
        assert [await ship.unread(name) for name in ship.channels] == [0, 0, 0]


async def test_a_position_moves_forward_only_and_mark_as_read_still_means_now(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        channel_id = ship.channels[DEPARTMENT].id

        async def _position() -> float:
            return (await ship.ward_room.get_last_seen(AGENT))[channel_id]

        start = await _position()
        await ship.ward_room.update_last_seen(AGENT, channel_id, up_to=start + 5)
        await ship.ward_room.update_last_seen(AGENT, channel_id, up_to=start + 2)
        assert await _position() == start + 5
        await ship.ward_room.update_last_seen(AGENT, channel_id)
        assert await _position() == ship.clock.now


async def test_the_counter_reads_no_miss_and_counts_what_was_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        for number in range(12):
            await ship.thread(DEPARTMENT, f"T{number}")
        await ship.thread("All Hands", "NOTICE", mode="inform")
        await ship.think()
        rows = {row["channel"]: (row["items"], row["shown"], row["left_out"], row["missed"]) for row in await ship.rows()}
        assert rows == {DEPARTMENT: (12, 5, 7, 0), "All Hands": (1, 1, 0, 0)}


async def test_the_read_position_never_reaches_the_agent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        await ship.thread(DEPARTMENT, "ONE")
        await ship.think()
        assert not [key for key in ship.agent.contexts[-1] if key.startswith("_")]


async def test_a_position_that_cannot_be_saved_is_logged_and_the_post_is_shown_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.thread(DEPARTMENT, "AGAIN")
        with monkeypatch.context() as patched, caplog.at_level(logging.WARNING, logger="probos.proactive"):
            patched.setattr(ship.ward_room, "update_last_seen", AsyncMock(side_effect=RuntimeError("locked")))
            await ship.think()
        assert len([r for r in caplog.records if r.getMessage().startswith("BF-1174: the read position")]) == 1
        ship.clock.now += 1000
        await ship.think()
        assert ship.shown() == {made.id}


async def test_both_prompts_say_what_was_left_out() -> None:
    notice = "[not shown: 2 more unread posts are in Engineering; the oldest was made 5m 0s ago.]"
    item = {"type": "thread", "author": "peer", "body": "T", "post_id": "p", "thread_id": "p"}
    agent = CognitiveAgent.__new__(CognitiveAgent)
    agent._agent_type, agent._id = "scout", "scout-1"
    for items, notices in (([item], []), ([item], [notice]), ([], [notice])):
        shown = {"ward_room_activity": items} if items else {}
        parts: dict[str, Any] = {**shown, **({"ward_room_left_out": notices} if notices else {})}
        chain = agent._sensorium_situation_ward_room_activity({"_context_parts": parts})
        single = await agent._build_user_message({
            "intent": "proactive_think",
            "params": {"context_parts": parts, "trust_score": 0.7, "agency_level": "Lieutenant", "duty": None},
        })
        assert (chain.count(notice), single.count(notice)) == (len(notices), len(notices))


async def test_off_keeps_the_reads_and_the_marking_of_today(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        made = [await ship.thread(DEPARTMENT, f"T{number}") for number in range(7)]
        await ship.thread("All Hands", "NOTICE", mode="inform")
        await ship.think()
        assert ship.shown() == {thread.id for thread in made[-5:]} and _notices(ship) == []
        assert [await ship.unread(name) for name in ship.channels] == [0, 0, 0]


async def test_saved_builds_the_counter_too_and_startup_sets_the_switch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = SystemConfig.model_validate({"proactive_cognitive": {"ward_room_read_positions": "saved"}})
    async with open_ship(tmp_path, monkeypatch) as ship:
        ship.runtime.cognitive_journal = ship.journal
        assert _wire_ward_room_read_shadow(runtime=ship.runtime, config=config) is not None
    loop = ProactiveCognitiveLoop()
    assert loop._from_saved_position is False
    loop.set_read_from_saved_position(True)
    assert loop._from_saved_position is True
    calls = [node for node in ast.walk(ast.parse(inspect.getsource(finalize_startup))) if isinstance(node, ast.Call)]
    switch = [node for node in calls if getattr(node.func, "attr", None) == "set_read_from_saved_position"]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    assert len(switch) == 1 and switch[0].lineno < starts[0].lineno
    assert ast.unparse(switch[0].args[0]) == "config.proactive_cognitive.ward_room_read_positions == 'saved'"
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

**BF-1174 (YYYY-MM-DD), #2312 -- a read marker passes only what was shown or counted.** OPEN: built and off; it waits for the week of counts of #2311 before it is turned on.
- **Why.** An agent's Ward Room marker moved past posts it was never shown: in a busy channel, older than one cooldown, All Hands notices, and when the agent was idle.
- **Change.** With `proactive_cognitive.ward_room_read_positions: saved`, a think reads each channel from the saved position, shows the newest posts, says how many were left out and how old the oldest is, and saves the position only after it has answered. All Hands notices are shown once, marked as needing no reply. At most the newest 500 items of a channel are read for one think, and the line says so when there may be more. A think that the agent shed for want of a slot moves nothing.
- **Reach.** Proactive thinks, three channels. With `off` or `count` the reads and the marking are as before.
- **Shown by.** `tests/test_bf1174_saved_read_position.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1174 -- a read position is saved after the answer, at what the read reached (YYYY-MM-DD, #2312)

**Decision.** With the setting on, an agent's Ward Room position moves only after a think that answered; staying silent is an answer, and a think that the agent shed (AD-672) is not. It moves to the newest item the read saw, never to the current time, and never back. When more is unread than fits, the newest are shown, and one line says how many were left out and how old the oldest is. Notices that need no reply are shown once and say so.

**Why pass what was left out.** Oldest first would let a busy channel fall behind for ever. The agent knows what it did not see, which is what the epic asks for (#2310). One think reads at most the newest 500 items of a channel; when that list is full, the line gives the number as "at least" and says how far back it counted.

**The counter.** It lists the passed posts again after the think, when retention may have deleted some and the router forgotten an answer. So the read hands it which listed posts did not wait for the agent, and where a full list ended. Every other post that the marker passed, and that was neither shown nor left out, still counts as missed.

**Shared.** `update_last_seen(..., up_to=...)` is the one call for later users: admission and digests (AD-1396) pass a demoted post with it, as left out and not as seen.

**Rejected.** Saving only after a post (a quiet agent sees the same posts for ever); handing the counts to the store (it would ignore them, and the counter must not take them from the code it checks).

**Open.** The week of counts, then turning it on; whether posts caused per post rises (#1972); making it the default and removing the old reads.

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: AD-1438's C1 plus T-1's file | `PY -m pytest tests/test_bf1174_saved_read_position.py -n 0 -q -rf` | 21 failed, 4 passed (section 5) |
| R2 | C1 | the same | 25 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

In R1, cases A to D must fail on the assertions about what was shown, the notice or the unread count, not on an error. If one of them passes on F0, that case is not a defect here: stop.

## 5. Tests

| T-1 function | Cases | On F0 |
|---|---|---|
| `test_the_marker_passes_only_what_was_shown_or_counted` | 4 | **red**: A no notice; B one of two shown; C nothing shown; D unread 0 |
| `test_a_think_without_an_answer_moves_nothing` | 2 | **red**: unread 0 |
| `test_a_think_the_agent_sheds_moves_nothing_and_the_next_one_shows_the_post` | 1 | **red**: unread 0 |
| `test_a_long_backlog_is_read_in_part_and_the_agent_is_told` | 2 | **red**: no notice |
| `test_a_thread_that_retention_deletes_during_the_think_makes_no_miss` | 1 | **red**: (500, 5, 0, 495) |
| `test_an_answer_the_router_forgets_during_the_think_makes_no_miss` | 1 | **red**: (2, 1, 0, 1) |
| `test_a_marker_moved_past_the_list_during_the_think_still_counts_the_miss` | 2 | `answered` **red**: (8, 5, 0, 3); `no-answer` green: today's failed think counts all eight too. It guards the hand-over (M23) |
| `test_an_agent_that_stays_silent_is_shown_a_post_once` | 1 | **red**: shown twice |
| `test_a_post_that_lands_during_the_read_stays_unread` | 1 | **red**: unread 0 |
| `test_a_post_of_the_same_clock_tick_waits_for_the_next_think` | 1 | **red**: both shown at once |
| `test_a_channel_whose_chosen_posts_cannot_be_fetched_is_not_passed` | 1 | green: an empty department read marks nothing today. It guards the new read (M5) |
| `test_own_answered_and_deleted_items_are_passed_without_being_shown` | 1 | **red**: the department keeps 1 unread |
| `test_a_position_moves_forward_only_and_mark_as_read_still_means_now` | 1 | **red**: no `up_to` |
| `test_the_counter_reads_no_miss_and_counts_what_was_left_out` | 1 | **red**: 7 and 1 missed |
| `test_the_read_position_never_reaches_the_agent` | 1 | green: there is no such key yet. It guards the new key (M9) |
| `test_a_position_that_cannot_be_saved_is_logged_and_the_post_is_shown_again` | 1 | **red**: no such warning |
| `test_both_prompts_say_what_was_left_out` | 1 | **red**: no notice |
| `test_off_keeps_the_reads_and_the_marking_of_today` | 1 | green |
| `test_saved_builds_the_counter_too_and_startup_sets_the_switch` | 1 | **red**: `saved` is not a value |

Nineteen functions, 25 cases: 21 red and 4 green on F0. No existing test changes. The figures in brackets are (items, shown, left out, missed).

**How the three changes during a think are made.** All three run while the recording agent answers (`ship.agent.during`), so after the gather and before the save and the settle.

- *The deletion:* `WardRoomService.prune_old_threads(retention_days=0)`, the store's own retention. Every thread but one listed, unshown one is pinned by an UPDATE beforehand, so exactly that one goes. Of 501 threads the two oldest get one time, so the bound between listed and unlisted lies between two ids.
- *The forgotten answer:* a real `WardRoomRouter`, from the helper of `tests/test_ad1393_s3a_shadow_attention_policy.py:310`. The answer is recorded with `record_agent_response`. The clock stands 592 seconds later at the think and 20 more during it, and `route_event` with a post that wakes nobody runs the router's own eviction and returns.
- *The marker:* `WardRoomService.update_last_seen(agent, channel)` without `up_to`, the one call that the `PUT` route makes.

**Traced by reading.** In case A the posts are made at seconds 10 to 21 and read at 22, so the oldest left out is 12 seconds old. In the long backlog the threads are a millisecond apart and read 10 seconds after the first, so the oldest of the 500 is 9.997 seconds old. The stand-in runtime and the rest of the think are traced in AD-1438's section 5.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks; leading spaces belong to it. Each mutant runs T-1's file. A Red cell names test functions; the case ids, where only some cases of a function go red, stand in parentheses after it.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/proactive.py` | `if _read is not None and self._was_answered(result):` | `if _read is not None:` | `test_a_think_without_an_answer_moves_nothing` (`no-answer`), `test_a_think_the_agent_sheds_moves_nothing_and_the_next_one_shows_the_post` |
| M2 | `src/probos/proactive.py` | `after = saved.get(channel.id, now - window)` | `after = now - window` | `test_the_marker_passes_only_what_was_shown_or_counted` (`B-older-than-the-window`, `D-idle`), `test_a_think_without_an_answer_moves_nothing`, `test_a_think_the_agent_sheds_moves_nothing_and_the_next_one_shows_the_post`, `test_an_agent_that_stays_silent_is_shown_a_post_once`, `test_a_post_that_lands_during_the_read_stays_unread`, `test_a_post_of_the_same_clock_tick_waits_for_the_next_think`, `test_own_answered_and_deleted_items_are_passed_without_being_shown`, `test_a_position_that_cannot_be_saved_is_logged_and_the_post_is_shown_again`, `test_an_answer_the_router_forgets_during_the_think_makes_no_miss` |
| M3 | `src/probos/proactive.py` | `list_items_between(agent.id, channel.id, after, math.nextafter(now, 0.0))` | `list_items_between(agent.id, channel.id, after, now)` | `test_a_post_of_the_same_clock_tick_waits_for_the_next_think` |
| M4 | `src/probos/proactive.py` | `positions[channel.id] = items[-1]["created_at"]` | `positions[channel.id] = time.time()` | `test_a_post_that_lands_during_the_read_stays_unread`, `test_a_post_of_the_same_clock_tick_waits_for_the_next_think` |
| M5 | `src/probos/proactive.py` | `if not shown:` | `if False:` | `test_a_channel_whose_chosen_posts_cannot_be_fetched_is_not_passed` |
| M6 | `src/probos/proactive.py` | `chosen = waiting[-limit:]` | `chosen = waiting[:limit]` | `test_the_marker_passes_only_what_was_shown_or_counted` (`A-busy`), `test_a_long_backlog_is_read_in_part_and_the_agent_is_told` (`waiting`), `test_a_thread_that_retention_deletes_during_the_think_makes_no_miss` |
| M7 | `src/probos/proactive.py` | `if item.get("thread_mode") == "inform":` | `if False:` | `test_the_marker_passes_only_what_was_shown_or_counted` (`C-all-hands-notice`) |
| M8 | `src/probos/proactive.py` | `left_out=told.left_out,` | `left_out=frozenset(),` | `test_the_counter_reads_no_miss_and_counts_what_was_left_out`, `test_a_long_backlog_is_read_in_part_and_the_agent_is_told` (`waiting`), `test_a_thread_that_retention_deletes_during_the_think_makes_no_miss`, `test_a_marker_moved_past_the_list_during_the_think_still_counts_the_miss` (`answered`) |
| M9 | `src/probos/proactive.py` | `context_parts.pop(self._READ_UP_TO, None)` | `context_parts.get(self._READ_UP_TO, None)` | `test_the_read_position_never_reaches_the_agent` |
| M10 | `src/probos/ward_room/messages.py` | `AND channel_id = ? AND last_seen < ?",` | `AND channel_id = ? AND 0 < ?",` | `test_a_position_moves_forward_only_and_mark_as_read_still_means_now`, `test_a_marker_moved_past_the_list_during_the_think_still_counts_the_miss` (`answered`) |
| M11 | `src/probos/cognitive/cognitive_agent.py` | `        wr_lines.extend(f"  {notice}" for notice in wr_left_out)` | `        wr_lines.extend([])` | `test_both_prompts_say_what_was_left_out` |
| M12 | `src/probos/cognitive/cognitive_agent.py` | `                pt_parts.extend(f"  {notice}" for notice in wr_left_out)` | `                pt_parts.extend([])` | `test_both_prompts_say_what_was_left_out` |
| M13 | `src/probos/startup/finalize.py` | `not in ("count", "saved"):` | `not in ("count",):` | `test_saved_builds_the_counter_too_and_startup_sets_the_switch` |
| M14 | `src/probos/proactive.py` | `if _read is not None and self._was_answered(result):` | `if _read is not None and result and result.success and result.result:` | `test_a_think_the_agent_sheds_moves_nothing_and_the_next_one_shows_the_post` |
| M15 | `src/probos/proactive.py` | `in_part = len(items) >= MAX_WINDOW_ITEMS` | `in_part = False` | `test_a_long_backlog_is_read_in_part_and_the_agent_is_told`, `test_a_thread_that_retention_deletes_during_the_think_makes_no_miss` |
| M16 | `src/probos/proactive.py` | `if rest or in_part:` | `if rest:` | `test_a_long_backlog_is_read_in_part_and_the_agent_is_told` (`own`) |
| M17 | `src/probos/cognitive/cognitive_agent.py` | `if not wr_activity and not wr_left_out:` | `if not wr_activity:` | `test_both_prompts_say_what_was_left_out` |
| M18 | `src/probos/cognitive/cognitive_agent.py` | `if wr_activity or wr_left_out:` | `if wr_activity:` | `test_both_prompts_say_what_was_left_out` |
| M19 | `src/probos/cognitive/ward_room_read_shadow.py` | `if item["post_id"] not in not_waiting` | `if True` | `test_an_answer_the_router_forgets_during_the_think_makes_no_miss` |
| M20 | `src/probos/cognitive/ward_room_read_shadow.py` | `and (floor is None or (item["created_at"], item["post_id"]) >= floor)` | `and True` | `test_a_thread_that_retention_deletes_during_the_think_makes_no_miss` |
| M21 | `src/probos/cognitive/ward_room_read_shadow.py` | `(item["created_at"], item["post_id"]) >= floor` | `item["created_at"] >= floor[0]` | `test_a_thread_that_retention_deletes_during_the_think_makes_no_miss` |
| M22 | `src/probos/cognitive/ward_room_read_shadow.py` | `if item["post_id"] not in not_waiting` | `if (item["post_id"] in shown or item["post_id"] in left_out)` | `test_a_marker_moved_past_the_list_during_the_think_still_counts_the_miss` |
| M23 | `src/probos/proactive.py` | `told = read if read is not None and outcome == READ_THOUGHT else ReadUpTo()` | `told = read or ReadUpTo()` | `test_a_marker_moved_past_the_list_during_the_think_still_counts_the_miss` (`no-answer`) |
| M24 | `src/probos/proactive.py` | `floors[channel.id] = (items[0]["created_at"], items[0]["post_id"])` | `pass` | `test_a_thread_that_retention_deletes_during_the_think_makes_no_miss` |
| M25 | `src/probos/proactive.py` | `not_waiting.update({item["post_id"] for item in items} - {item["post_id"] for item in waiting})` | `not_waiting.update(())` | `test_an_answer_the_router_forgets_during_the_think_makes_no_miss` |
| control | `src/probos/ward_room/unread.py` | `#: BF-1174 (#2312): the line under an` | `#: BF-1174: the line under an` | none |

Twenty-five mutants and the control; none is slow. M1 and M14 share an Old text, and so do M19 and M22. M22 is the wider repair that section 2.2 ranks second: it counts only what the gather accounted for.

**Campaign of record:** one run, with C1's tree id and the sha256 of the changed files.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the change and its seams | `test_bf1174_saved_read_position`, `test_ad1438_ward_room_read_shadow`, `test_proactive`, `test_ward_room`, `test_bf903_ward_room_scope`, `test_bf198_router_proactive_dedup`, `test_bf1020_s1_cut_notices`, `test_bf1020_s2_whole_post_lookup`, `test_ad577_temporal_sequence`, `test_temporal_context` |
| G2 readers of the changed files | `test_combo_a_ad576b_retry`, `test_bf976_withdrawal_ledger`, `test_duty_schedule`, `test_ad1228_standing_interest_store`, `test_ad1346_admission_store_census`, `test_config`, `test_ad1270e1_config_facade`, `test_ad1152_agentic_correlation`, `test_ad1185_config_profiles`, `test_bf926_config_readers`, `test_ad1228_standing_interest_e2e` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

**Repository checks:** with `--check`: `check_config_facade.py`, `check_config_profiles.py`, `gen_config_reference.py`, `gen_capability_truth.py`; `gen_ad_ledger.py --check` (C2).

**Reviewer's checklist (properties to verify).** (a) With `off` and with `count`, the three reads and the three marking calls of `_gather_context` run as on the Base. (b) With `saved`, no path moves a position before the think has answered, and a think that the agent shed has not. (c) Each unread item that a position passes is shown, in the left-out line, the agent's own, answered or deleted; or it is older than the newest 500 of its channel, and the line says that the count stops there. (d) A position never moves back. (e) An Exception in the new read leaves the think without Ward Room items and without a position to save, as today's error path does. (f) One gather holds at most 500 ids for each channel, and asks for texts only from the oldest chosen item on, with a limit of 500, whatever the backlog. (g) The counter drops a waiting item only when the gather had listed it as own, answered or deleted, or when it stands below the oldest item of a full list; it takes both only from a think that answered. An item newer than the list counts as missed.

## 8. Pull request paragraph

> **A read marker passes only what was shown or counted (#2312).**
>
> An agent's Ward Room marker moved past posts it was never shown: in a busy channel, for posts older than one cooldown, for All Hands notices, and when the agent was idle. A new mode, off by default, reads each channel from the agent's saved position, shows the newest posts, says how many were left out and how old the oldest is, and saves the position only after the think has answered (BF-1174). A think that the agent shed for want of a slot moves nothing. One think reads at most the newest 500 items of a channel, and tells the agent when there may be more. Notices are shown once and marked as needing no reply. With the mode off, reads and marking are as before. It is not to be turned on before the week of counts of #2311. Not covered: the live reading, and whether posts caused per post rises. Refs #2312.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

**#2312 stays open.** Its first two "Done when" lines are met with the mode on; the last two need the vessel.

> The repair is on main (pull request [number], merge commit [commit]), and it is off.
>
> **Built (BF-1174):** with `saved`, a think reads each channel from where the agent left off. It shows the newest posts, says how many more were left out and how old the oldest is, shows All Hands notices once with "no reply needed", and saves the position only after the agent has answered (staying silent counts). A failed, skipped or shed think moves nothing. One think reads at most the newest 500 items of a channel and says so when there may be more. Cases A to D are regression tests and pass with the mode on.
>
> **Do not turn it on yet:** the week of counts of #2311 comes first.
>
> **After that week:** note posts caused per post (`GET /api/journal/crew-attention?hours=168`), then in the vessel's `config/system.yaml`, under `proactive_cognitive:`, change `ward_room_read_positions: count` to `ward_room_read_positions: saved` and restart. It goes on counting. To go back, set `count` again and restart.
>
> **Still open here:** the counter at 0 on the live vessel, and posts caused per post not above the earlier figure.

## 10. Acceptance criteria

- [ ] **Issue line 1 (cases A to D as regression tests, passing): met,** with the mode `saved` (T-1's first test).
- [ ] **Issue line 2 (nothing is marked seen unless shown or counted; a failed or skipped think moves nothing): met** with `saved`; not with `off` or `count`, which keep today's marking on purpose.
- [ ] **Issue lines 3 and 4 (the counter reads 0 live; posts caused per post does not rise): not met by this change.** They need the vessel, after #2311's week.
- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] No existing test changed. The default is `off`, and no file under `config/` changed.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from section 8, no comment of section 9 and no tracker block of 3.1 holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request, without a keyword that ends an issue.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 22 SEARCH/REPLACE blocks: 20 in `src/` (Q-1 one, Q-2 one, Q-3 one, Q-4 two, Q-5 eight, Q-6 two, Q-7 two, Q-8 three) and 2 trackers (Q-GK1, Q-GK2). One new file beside this contract (T-1). Generated files 2 in C1. Date placeholders 2 in the tracker blocks. T-1 19 functions, 25 cases (21 red, 4 green); mutants 25 (M1 to M25), control 1, slow 0.

**What the Captain would notice:** nothing until he turns it on. Then crew stop missing All Hands notices and older posts, and now and then a crew member mentions that it did not see everything in a busy channel.

## 11. What this does not change

The reads, limits and marking of `off` and `count`; the `PUT` route that marks a channel read; what the counter does with `count`; `get_unread_counts`; the router and what it pushes; direct messages; the schema of `ward_room.db`; `config/system.yaml`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `6c7b7e8eeb56fdf23318ea27a6725b6eb4351634`)

| Claim | Evidence |
|---|---|
| The four causes | `proactive.py:1423`, `:1439-1440`, `:2401-2407`, `:2426`, `:2432-2439`, `:2464`, `:2471-2473`, `:2498`; `ward_room/messages.py:828-832` |
| `inform` threads are never pushed | `ward_room_router.py:524-526` |
| Only All Hands filters `inform` | `proactive.py:2436-2439`; no such filter at `:2409-2423` or `:2474-2478` |
| A silent answer does not set `_last_proactive` | `proactive.py:1549-1627`; it is set only at `:1712` |
| An answer is `success` with a `result` | `proactive.py:1512` |
| A shed think has both, and never enters the cycle | `cognitive/cognitive_agent.py:8723-8744` |
| Both prompt builders skip the section when there is no item | `cognitive/cognitive_agent.py:10238-10239`, `:12018` |
| `get_recent_activity` reads strictly after `since` | `ward_room/threads.py:462`, `:485` |
| A new member's position starts at the time it joins, not at 0 | `ward_room/messages.py:799-804` |
| Time and insert are not separated by an await | `ward_room/threads.py:572-579`; `ward_room/messages.py:241-247` |
| A deleted post still raised its thread's `last_activity` | `messages.py:255-258`; `get_unread_counts` compares only that (`:868`) |
| `get_recent_activity` returns the newest items, threads and posts merged | `ward_room/threads.py:460-502` |
| A thread item has `thread_mode`; a reply has none | `threads.py:467-480`, `:490-499` |
| Two places render the items | `cognitive/cognitive_agent.py:10235-10261`, `:12006-12030` |
| `last_seen` exists | `ward_room/models.py:154-162` |
| The facade baseline holds a digest of each model's schema, not the names and defaults only | `docs/development/config-facade-baseline.yaml:12`, and its `schema_sha256` rows |
| Durations are formatted by an existing helper | `utils/__init__.py:4-21`; imported at `proactive.py:55` |
| The router forgets an answer after 600 seconds, at most once a minute, when it handles an event, also one that wakes nobody | `ward_room_router.py:193-204`, `:469`, `:485` |
| Retention deletes unpinned threads by their last activity, while the vessel runs | `ward_room/threads.py:934`, `:955`, `:1048`, `:1099` |
| One agent has one think at a time: the loop awaits each think in turn | `proactive.py:1126`, `:1260` |
| "Mark as read" is a `PUT` and stores the current time | `routers/wardroom.py:459-464` |
| The gather and the counter use the same names for the agent's own posts | `proactive.py:2379-2385`; `_own_names` in AD-1438's Q-8 |
| The class default matters: tests build the loop without `__init__` | `tests/test_proactive.py:863` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing else renders `ward_room_activity` | Grep `ward_room_activity` in `src` | the two places above, their registry entry, two readers of the rendered text (`sub_tasks/analyze.py:285`, `compose.py:549`), and `proactive.py` | yes |
| No other caller of the gather | Grep `self\._gather_context\(` in `proactive.py` | `:1423` | yes |
| No other caller of `update_last_seen` needs the new argument | Grep `update_last_seen` in `src/probos` | the three calls of today's path and the `PUT` route | yes |
| Threads and posts have one insert each, and no UPDATE changes `created_at` | Grep `INSERT INTO (posts\|threads)\|UPDATE (posts\|threads) SET` in `src/probos` of the round-2 candidate | two inserts (`messages.py:248`, `threads.py:617` there) and four UPDATEs: a thread's reply count and last activity, a post's body, a thread's `archived`, and `update_thread`, which allows only `locked`, `thread_mode`, `max_responders` and `pinned` (`threads.py:753` on the Base) | yes |
| No second path starts a proactive think | Grep `_think_for_agent\(` in `src` of the round-2 candidate | the definition and one awaited call | yes |
| None of the new names is taken | Grep `not_waiting\|floors\|told` in the four files the change after round 2 touches, round-2 candidate | `floors` once and `told` in four sentences, all in prose | yes |

## 15. Prior Art and Blind Spots

- **Consumer offsets (external).** Brokers call the two orders by name: saving an offset before the work can lose messages, saving it after can repeat them ([Conduktor guide](https://docs.conduktor.io/learn/advanced/consumers/delivery-semantics)). Adopted: save after the work. A repeat is harmless here, a loss is the defect.
- **Matrix read markers (external).** The protocol keeps "fully read" apart from "seen" ([read markers module](https://git.sudo.is/matrix/matrix-doc/src/branch/old_master/content/client-server-api/modules/read_markers.md)). Rejected here: a second position for each channel needs a schema change, and the left-out line says the same with one.
- **Internal.** AD-425 and BF-226 (today's marking), BF-198 (answered threads), BF-1020 (the wording of cut notices, whose bracketed form the new lines follow).
- **Reference projects.** None on the list bears on read positions; no row changes.
- **Blind spot: the first think after turning it on.** Positions are recent, because today's marking kept them so. After a long stop of the vessel, or for a member just added, the window starts at that member's own position: no flood, since at most 10 items are shown and at most 500 of a channel are read.
- **Blind spot: a clock that goes back.** An item made after the clock was set back can carry a time before the position and is then passed unseen. Today's marker has the same weakness.
- **Blind spot: what a prompt builder may cut later.** "Shown" means put in the context. I did not trace every budget that a chain step may apply to the rendered text.
- **Blind spot: more to react to.** Notices and older posts are new material for a think. The comment of section 9 asks for the figure before and after.
- **Considered, deferred:** ages on each item (#2316); a digest of what was left out (AD-1396).
