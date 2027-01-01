# AD-1453: a source that could not be read says how old the agent's last reading is, and an age shows a stop of the ship

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect`, 2027-01-01, after review rounds 1 and 2
**Status:** drafted by reading. I ran no test and imported nothing: expected results, line numbers and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2316 (part of the epic #2310). **This change does not end it:** it is slice A2a (section 2.1).
**Dependencies:** AD-1444 (slice A1), in the base. AD-1451 and AD-1452 may be under it or not (section 3). **Read at:** commit `85899ddd860862553e97f62d426b3ca4b2dc986c`, tree `2a4a0777b02c0b5da2ac5a930f2c9f649de0df16`. **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1453, from `scripts/ad_ceiling.py` (ceiling AD-1452). The later slices take no number here.
**Kind:** one slice. Three changed source files, one hand-edited document, one new test file. No setting, table, dependency, route or model call. **Size:** 20 edit blocks, 2 tracker blocks, 1 new file (16 test functions, 31 cases).

Design: holds: the gather notes each reading once where AD-1444 already notes a failure, an answered think moves the record as BF-1174 moves a read position, and both renderers print it through the helper that they share today, so neither renderer changes.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

Since AD-1444 a crew member's review prompt says that a source could not be read. It does not say how old her picture of that source is. After a failure of one minute and after one of three hours the line is the same.

One failure has no line at all. `EventLog` takes its connection out of service when a rollback fails, and from then on `query` answers with an empty list. The prompt then looks like a quiet ship.

And an age counts the time that the ship was off. After a night in stasis an event of the evening reads `[9h 12m ago]`, and nothing says that the ship ran for twelve minutes of it. That reads as neglect.

## 2. Decisions

### 2.1 The slices of what is left of #2316

"Done when" lines: (1) each item has an age; (2) a failed source and its last good read; (3) a tool reading; (4) the five qualities; (5) the measured fall; (6) a flag, and unchanged when off.

| Slice | Scope | "Done when" lines | Shown by |
|---|---|---|---|
| **A2a, this one (AD-1453)** | "Complete up to" per source, as the time of the last reading without an error; wall time and active time on an age | **2, whole;** 6 for the slice | T-1 |
| A2b | The one check before a reply, built into AD-1302's checker as a second kind of claim; how long the thinking took; first in shadow, where it counts the replies that were posted although a newer post was there | 5, in part: it makes the "before" count; 6 | a post that lands during a think; both reply paths; the count |
| B1 | A tool reading shows when it was read, and is read again before an action that depends on it | 3, and 1 for tool readings; 6 | a changed value between the reading and the action |
| B2 | One of five qualities on an item, printed when it is not "good"; sent is not seen | 4; 6 | one case for each quality, set by code |
| live check | The setting on, on the Captain's vessel, and the count of A2b before and after | **5. It ends the issue** | two readings of the same length, posted on the issue |

**No slice that is built can end the issue.** Line 5 asks for a fall that is measured before and after, and a count needs a running vessel. Building makes the counter; the Captain runs it. B2's ending comment asks for that: the shadow on for a span of operating hours, then the check on for a span of the same length, and both counts on the issue.

**Why this order.** A2a comes first because the later slices need it: the check of A2b asks what came after `read_at`, which this slice records, and "failed" and "stale" of B2 need the last good reading. #2325 is next in the queue and stores the same record (section 10a). A2b comes before B because its shadow gives the "before" count, and that count needs the most time. B1 is a change of the tool executor, which nothing here touches.

**Three parts in one gate? No, two and then one.** "Complete up to" and the active time are 20 blocks in one place. The check before a reply is in two other places (the reply extractor of the proactive loop and the Ward Room router), changes a third (`claim_currency.py` knows only Ship's Records today), and has an open question of cost: what to do with a reply that is out of date may need a second model call. It gets its own review.

**What #2320 gives B2.** A reply in the Ward Room can name its source (a post, a record or an event). So "uncertain, because told and not seen" can be set for a reply that names one. A thread's opening post cannot name a source, so B2 cannot tell for it.

### 2.2 What #2312 gives, and what "complete up to" can therefore say

| Mode of `ward_room_read_positions` | What is read | When the position moves |
|---|---|---|
| `off` (default), `count` | one cooldown back, at most 5, 3 and 2 items | in the gather, to the present time, also when the think is skipped |
| `saved` (BF-1174, merged, off) | from the saved position, at most 500 items, with a count of what was left out | after an answered think, to the newest item that was read |

The live lines of #2312 (its counter at 0, no more posts for each post) are not met and wait for the Captain's counts.

So for the Ward Room a position exists that is honest, in a mode that is off. **No text and no name of this slice says that the agent has seen everything, in any mode and for any source.** The bridge alerts are the newest 5 and the events the newest 10, so "complete" would be false for them too. The record holds **when** a source was read without an error, and that is what the issue's own definition asks for ("the time up to which that source was read without error").

**The reframing check.** #2312 protects one claim: "you have seen everything up to here". It protects it from the agent, who would act on it, and from the readers of the marker (`get_unread_counts`, and the receipts of #2325). The controls that exist are BF-1174's line for what was left out and AD-1438's counter. The time of a reading makes no such claim, so it does not wait. **Trade-off:** a position per channel in the record waits for the `saved` mode to be in use; until then the Ward Room has one time for the whole read, like the other two. No control is weakened.

### 2.3 The last reading is the last one that an answered think had

A gather can end in no think (an idle agent is asked at a third of the pace), in a failed think, or in one that was shed. A reading that she never got is not her picture. So the record moves after an answered think, by `_was_answered`, the same test that moves BF-1174's position. It is then never later than the last good read, which is the second "Done when" line, and often earlier.

- **Per agent and per source,** in memory, in the loop. Two agents have different pictures of the same alerts.
- **The time is taken before the first of the three reads.** What lands during the reads is not counted as covered.
- **It is kept at once.** The record moves straight after the retry loop, before the think awaits anything else. Active shedding pauses this loop by cancelling its task, and a reading that she had answered on would otherwise be lost there.
- **It does not outlive a restart.** After one, the line says "none since the ship started". A store for it would be a second one beside the receipts of #2325, which will hold it.

**What a cancellation or an error can still skip after the answer,** read from the retry loop to the end of `_think_for_agent`. Between the return of `handle_intent` and `keep` nothing is awaited.

| Statement | What is then missing | Why that is right |
|---|---|---|
| The end of `handle_intent` itself, after the model answered | the result, and with it the reading | the loop has no answer. The older reading stays, which is never later than the last good read |
| `_settle_standing_interest_notices` | the settling of the notices | the `finally` gives them back (AD-1228, A-6), and she gets them again |
| `_save_read_positions` | the positions of some channels | their posts are shown again (BF-1174). The reading says when the Ward Room was read, which stays true |
| The `finally`: `restore_notices`, `_settle_ward_room_reads` | a cancellation before it skips nothing of it. `restore_notices` awaits nothing and raises nothing. With AD-1438's counter on, a cancellation or an error inside `settle` can lose this think's counts, and a cancellation of its write can also lose corrections that wait from other thinks and other agents, up to 64 | the kept reading is not touched. The counts are AD-1438's, with the limits that it accepted (below the table) |
| All below the `finally`: the model link's status, the duty's record, trust and episode of a silence, the actions, the gates for repeats, the post, `settle_intended_actions`, `_last_proactive`, the circuit breaker | what comes of the answer | as today; a duty that was not recorded stays due. The reading is kept and the answer may never be posted: the record says what she was given when she answered, not what became of her answer |

**What the counter can lose in that `finally`.** `WardRoomReadShadow._write` takes up to `MAX_CORRECTIONS` (64) waiting corrections out of memory, one for each agent and post, and writes them in one statement with the rows of this think. A correction takes back a miss that an earlier think recorded, of this agent or of another. After an error the corrections wait again. After a cancellation they do not, because the rows may be there: **whether a cancelled write was kept is not known.** If it was not, this think is not counted and the corrected posts stay counted as missed. If it was, the misses of this think are in the table but not in memory, and a later showing does not take them back. AD-1438 accepted these limits (its contract, "Where the number can be too high" and "Where it can be too low"), and this slice does not change them. T-1's cancellation case says nothing about them: its ship has no counter, and its cancellation lands before the `finally`.

The line, in both prompts, is AD-1444's with a second bracket:

`[The system events could not be read just now. Events may be missing here.] [Your last reading here without an error: 10m 0s ago.]`

In place of the age it can say `none since the ship started`, or `age unknown` when the clock now stands before that reading, by however little. AD-1444 lets an item's time be a second ahead, because others stamp the items. Here one clock makes both times, so that second does not apply.

**A source that was read prints no line.** Each think would pay for a sentence that the missing failure line already carries, and the issue's third comment asks for the same economy. The time of a good reading is in the record, for #2325.

### 2.4 A store that is not open is a failed read

`EventLog.query` gives an empty list when it has no connection. Counted as a good reading, it would put the last good read at the present time while nothing was read. With the setting on, the gather asks `is_open` first and treats "no" as a failure. **The Ward Room needs no such question:** a service that was stopped keeps the ended connection in its parts, and a read through it raises. T-1 holds both cases. The bridge alerts are a list in memory.

### 2.5 Wall time and active time

An age that overlaps a recorded stop of the ship by a second or more gets both: `[9h 12m ago; the ship ran 12m 3s of that]`. That is an item from before the stop, or one made during it. The second number is `active_age` (AD-1375) on the runtime's one vessel clock. An item from after the last stop prints what it prints today.

AD-1444 rejected active time beside each age, because two numbers on every line had no rule that used the second. That holds for lines where the two are the same. Here the second number appears only where they differ by a second or more, and then it is the one that answers the issue's "a stasis is not counted as neglect".

**When both would read the same, both are told to the second.** `format_duration` leaves out the seconds from an hour on and the minutes from a day on, so a short stop could vanish: `1h 0m` beside `1h 0m`. Such a pair gets the part that was left out: `[1h 0m 30s ago; the ship ran 1h 0m 29s of that]`, or `2d 4h 46m 40s` beside `2d 4h 46m 39s`. Two ages that are a second or more apart differ in whole seconds, so the two then differ. Below an hour the seconds always show. Rejected: saying how long the stop was (a second form of the same line), and minutes only for days (a stop of a second would still vanish).

**No string of AD-1444 changes.** The new lines stand behind the return for an age without a stop, and no case of `tests/test_ad1444_context_ages.py` has a clock, so both ages are equal there. Its strings are `4m 12s ago`, `1m 5s ago` and `2h 0m ago` (`test_the_gathered_ages_reach_both_prompts`, `test_on_adds_the_marks_and_nothing_else`), `4m 12s ago` and `0s ago` (`test_an_age_is_now_minus_the_items_own_time`), `4m 13s ago` (`test_a_ward_room_read_that_fails_half_way_says_so`) and `age unknown` (`test_an_item_whose_time_is_not_known_says_so`, `test_a_time_that_cannot_be_used_gives_no_number`).

**The last reading needs no active time:** it lives in memory for one run of the ship, so no stop lies between its two times. **Thresholds in active time** wait for B2, where "stale" is the first threshold.

### 2.6 The setting stays one

`proactive_cognitive.context_ages_enabled` (AD-1444, off by default) turns this on too. It tells how to read the same three sections, no vessel is known to have it on, and its description stays true as it stands ("a source whose read failed is named under its heading"). So no setting, no generated document and no test of the settings changes. Off, the gather writes no key and asks no store whether it is open. Off since the ship started, the loop also keeps nothing. Startup is the one place that sets it, and a change of the file needs a restart; what a switch in a running ship would leave behind is recorded in section 9a.

### 2.7 What it costs

| | On | Off since the ship started |
|---|---|---|
| Prompt, a failed source | about 55 characters more in its line | none |
| Prompt, an item whose age overlaps a stop | about 29 characters more, and at most 16 on top where both are told to the second; the gather takes at most 25 items | none |
| Prompt, any other item or source | none | none |
| Reads and database work | none more (T-1: `test_on_sends_no_statement_more_than_off`); one look at a property of the event log | none |
| Memory | three numbers for each agent at most | an empty dictionary |

The chain puts the text into two prompts. Tokens are not measured.

### 2.8 The finding of AD-1444 is repaired here

An integer that no float can hold raised `OverflowError` in the helper. It gives `age unknown` now, with its test in T-1. This slice touches that helper, so the repair belongs to it.

### 2.9 Rejected, each heavier than the issue needs

- A line for each good reading: tokens in each think for what the missing failure line says.
- The last reading in a table: #2325 stores it, and a second store for the same fact is what its design forbids.
- One record for the whole ship: it would tell an agent of a reading that somebody else had.
- A position per channel in the record: section 2.2.
- A second setting: section 2.6.
- The active time in the loop's own line for posts that were left out (BF-1174): that text has its own contract and is off. Considered, deferred.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-3, D-1 and T-1, subject `AD-1453: a failed source says how old the last reading is, and an age shows a stop of the ship (#2316)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2316.`

**Generated documents of C1: none.** No setting, table, statement or declaration is added, so the configuration reference, the facade baseline, the store baseline and `docs/development/store-trace-report.md` stay as they are. One of them that is out of date after C1 is a stop.

**What AD-1451 and AD-1452 can also touch:** none of the files of C1. AD-1451 adds its own modules and changes two declaration texts; AD-1452 changes two scripts, five declaration modules and the trace report. The trackers and the ledger pair are rebuilt on the base that is found.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test that needs a change to pass; an import cycle.

### S-1: `src/probos/cognitive/context_ages.py` (6 blocks)

S-1.1, the module's words (base `:8-10`).

SEARCH:
```python
An age is wall-clock time as of the gather: how long ago the item was made, a stasis included. Neither an age nor the
line for a failed source says anything about how much of a source the agent has seen (#2312).
"""
```
REPLACE:
```python
An age is wall-clock time as of the gather: how long ago the item was made, a stasis included. When a recorded stop of
the ship overlaps it by a second or more, the age also says how long the ship ran since then (AD-1453), so that a stop
does not read as neglect.

``SourceReadings`` keeps, for each agent and source, when the last reading was taken that an answered think had. The line
for a failed source says how old that reading is. Neither an age nor a reading says anything about how much of a source
the agent has seen (#2312).
"""
```

S-1.2, the imports (base `:14-19`).

SEARCH:
```python
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any, Final, Literal

from probos.utils import format_duration
```
REPLACE:
```python
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Literal

from probos.substrate.vessel_clock import VesselClock, active_age
from probos.utils import format_duration
```

S-1.3, the keys and the limits (base `:25-30`).

SEARCH:
```python
#: The context key that lists the sources whose read failed.
NOT_READ_KEY: Final = "sources_not_read"
#: What an item says when its own time cannot be used.
AGE_UNKNOWN: Final = "age unknown"
#: How far past now an item's time may be and still count as now.
CLOCK_SLACK_SECONDS: Final = 1.0
```
REPLACE:
```python
#: The context key that holds, for each source whose read failed, how old the agent's last reading of it is.
NOT_READ_KEY: Final = "sources_not_read"
#: AD-1453: the context key that carries the readings from the gather to the think, which takes it out again.
READINGS_KEY: Final = "_source_readings"
#: What an item says when its own time cannot be used.
AGE_UNKNOWN: Final = "age unknown"
#: AD-1453: what the line of a failed source says when no answered think of the agent had a reading.
NO_READING: Final = "none since the ship started"
#: How far past now an item's time may be and still count as now.
CLOCK_SLACK_SECONDS: Final = 1.0
#: Less stopped time than this inside an age is not told.
SHORTEST_STOP_SECONDS: Final = 1.0
```

S-1.4, a number that no float can hold (base `:54-55`).

SEARCH:
```python
    seconds = float(value)
    return seconds if math.isfinite(seconds) and seconds > 0 else None
```
REPLACE:
```python
    try:
        seconds = float(value)
    except OverflowError:  # AD-1453: an integer that no float can hold
        return None
    return seconds if math.isfinite(seconds) and seconds > 0 else None
```

S-1.5, the age with a clock (base `:58-69`).

SEARCH:
```python
def item_age(made_at: object, now: float) -> str:
    """How long before ``now`` an item was made, such as ``4m 12s ago``; ``AGE_UNKNOWN`` when that cannot be said."""
    seconds = _wall_seconds(made_at)
    if seconds is None or seconds - now > CLOCK_SLACK_SECONDS:
        return AGE_UNKNOWN
    return f"{format_duration(now - seconds)} ago"


def add_ages(items: list[dict[str, Any]], made_at: Iterable[object], now: float) -> None:
    """Write each item's age into it. ``made_at`` holds the items' own times, in the same order."""
    for item, made in zip(items, made_at, strict=True):
        item[AGE_KEY] = item_age(made, now)
```
REPLACE:
```python
def _to_the_second(seconds: float) -> str:
    """An hour or more with the part that ``format_duration`` leaves out, such as ``1h 0m 30s``."""
    return f"{format_duration(seconds)} {format_duration(seconds % (60 if seconds < 86400 else 3600))}"


def item_age(made_at: object, now: float, clock: VesselClock | None = None) -> str:
    """How long before ``now`` an item was made, such as ``4m 12s ago``; ``AGE_UNKNOWN`` when that cannot be said.

    AD-1453: when the stops that ``clock`` recorded overlap that time by ``SHORTEST_STOP_SECONDS`` or more, it also says
    how long the ship ran since then. Two numbers that would read the same are told to the second.
    """
    seconds = _wall_seconds(made_at)
    if seconds is None or seconds - now > CLOCK_SLACK_SECONDS:
        return AGE_UNKNOWN
    age = now - seconds
    ran = active_age(clock, seconds, now)
    if age - ran < SHORTEST_STOP_SECONDS:
        return f"{format_duration(age)} ago"
    shown, ran_shown = format_duration(age), format_duration(ran)
    if shown == ran_shown:  # an hour or more, and the stop is in the part that both leave out
        shown, ran_shown = _to_the_second(age), _to_the_second(ran)
    return f"{shown} ago; the ship ran {ran_shown} of that"


def add_ages(
    items: list[dict[str, Any]], made_at: Iterable[object], now: float, clock: VesselClock | None = None,
) -> None:
    """Write each item's age into it. ``made_at`` holds the items' own times, in the same order."""
    for item, made in zip(items, made_at, strict=True):
        item[AGE_KEY] = item_age(made, now, clock)
```

S-1.6, the readings and the line (base `:78-85`).

SEARCH:
```python
def note_not_read(context: dict[str, Any], source: ContextSource) -> None:
    """Record in the context that the read of ``source`` failed."""
    context.setdefault(NOT_READ_KEY, []).append(source)


def not_read_lines(context_parts: Mapping[str, Any], source: ContextSource) -> list[str]:
    """The line a renderer prints under the heading of ``source``: one when its read failed, else none."""
    return [f"  {NOT_READ_LINES[source]}"] if source in context_parts.get(NOT_READ_KEY, ()) else []
```
REPLACE:
```python
@dataclass(frozen=True, slots=True)
class SourceReading:
    """AD-1453 (#2316): one reading of one source, for one agent's think.

    ``read_at`` is wall-clock time, taken before the gather read its first source. ``read_up_to`` is when the newest
    reading without an error was taken: this one or, when this one ``failed``, the last one that an answered think of
    this agent had; None when there is none since the ship started. It says when the source was read. It does not say
    that the agent was shown all that was in it.
    """

    read_at: float
    failed: bool
    read_up_to: float | None


class SourceReadings:
    """AD-1453: for each agent and source, when the last reading was taken that an answered think had.

    Kept in memory for one run of the ship, so no stop of the ship lies between two of its times.
    """

    def __init__(self) -> None:
        self._had: dict[tuple[str, ContextSource], float] = {}

    def note(
        self, context: dict[str, Any], agent_id: str, source: ContextSource, read_at: float, *, failed: bool,
    ) -> None:
        """Put one reading into the context and, when it failed, how old the agent's last one is."""
        up_to = self._had.get((agent_id, source)) if failed else read_at
        context.setdefault(READINGS_KEY, {})[source] = SourceReading(read_at, failed, up_to)
        if failed:
            last = NO_READING if up_to is None else item_age(up_to, read_at)
            if up_to is not None and up_to > read_at:  # one clock made both, so it was set back; no slack here
                last = AGE_UNKNOWN
            context.setdefault(NOT_READ_KEY, {})[source] = last

    def keep(self, agent_id: str, readings: Mapping[ContextSource, SourceReading]) -> None:
        """An answered think had ``readings``: remember when each of them was taken that did not fail."""
        for source, reading in readings.items():
            if not reading.failed:
                self._had[agent_id, source] = reading.read_at


def not_read_lines(context_parts: Mapping[str, Any], source: ContextSource) -> list[str]:
    """The line a renderer prints under the heading of ``source``: one when its read failed, else none.

    AD-1453: it also says how old the agent's last reading of that source is.
    """
    not_read = context_parts.get(NOT_READ_KEY, {})
    if source not in not_read:
        return []
    return [f"  {NOT_READ_LINES[source]} [Your last reading here without an error: {not_read[source]}.]"]
```

### S-2: `src/probos/proactive.py` (12 blocks)

S-2.1, the import (base `:36`).

SEARCH:
```python
from probos.cognitive.context_ages import add_ages, note_not_read  # AD-1444 (#2316)
```
REPLACE:
```python
from probos.cognitive.context_ages import READINGS_KEY, SourceReadings, add_ages  # AD-1444, AD-1453 (#2316)
```

S-2.2, the clock's type (base `:88-89`).

SEARCH:
```python
    from probos.runtime import ProbOSRuntime
    from probos.ward_room_pipeline import PostBudget
```
REPLACE:
```python
    from probos.runtime import ProbOSRuntime
    from probos.substrate.vessel_clock import VesselClock
    from probos.ward_room_pipeline import PostBudget
```

S-2.3, the record (base `:823`).

SEARCH:
```python
        self._standing_interests = None  # AD-1228: set_standing_interests()
```
REPLACE:
```python
        self._standing_interests = None  # AD-1228: set_standing_interests()
        self._source_readings = SourceReadings()  # AD-1453 (#2316): empty until a think answers with the ages on
```

S-2.4, the setter of the clock (base `:880-882`).

SEARCH:
```python
        """AD-1444: turn the ages and the lines for a failed source on or off. Public setter (LoD)."""
        self._context_ages = enabled
```
REPLACE:
```python
        """AD-1444: turn the ages and the lines for a failed source on or off. Public setter (LoD)."""
        self._context_ages = enabled

    #: AD-1453 (#2316): tells how long the ship ran since an item was made; None (the default) leaves that out.
    _vessel_clock: VesselClock | None = None

    def set_vessel_clock(self, clock: VesselClock | None) -> None:
        """AD-1453: attach the ship's vessel clock (None detaches). Public setter (LoD)."""
        self._vessel_clock = clock
```

S-2.5, the think takes the readings (base `:1573-1574`).

SEARCH:
```python
        _read = context_parts.pop(self._READ_UP_TO, None) if self._from_saved_position else None
```
REPLACE:
```python
        _read = context_parts.pop(self._READ_UP_TO, None) if self._from_saved_position else None
        # AD-1453 (#2316): when each source was read; kept below, once the think has answered.
        _readings = context_parts.pop(READINGS_KEY, {}) if self._context_ages else {}
```

S-2.6, an answered think keeps them, straight after the retry loop (base `:1660`).

SEARCH:
```python
            standing_settled = await self._settle_standing_interest_notices(agent.id, standing_taken, result)
```
REPLACE:
```python
            # AD-1453 (#2316): kept before the next await, so that a think that is cancelled there keeps what it had.
            if _readings and self._was_answered(result):  # a think without an answer had no reading
                self._source_readings.keep(agent.id, _readings)
            standing_settled = await self._settle_standing_interest_notices(agent.id, standing_taken, result)
```

S-2.7, the time of the readings (base `:2490-2491`).

SEARCH:
```python
        # 2. Recent bridge alerts
        if hasattr(rt, 'bridge_alerts') and rt.bridge_alerts:
```
REPLACE:
```python
        # AD-1453 (#2316): one time for the three sources below, taken before the first of them is read.
        _read_at = time.time() if self._context_ages else 0.0

        # 2. Recent bridge alerts
        if hasattr(rt, 'bridge_alerts') and rt.bridge_alerts:
```

S-2.8, the alerts (base `:2504-2508`).

SEARCH:
```python
                        add_ages(context["recent_alerts"], [a.timestamp for a in alerts], time.time())
            except Exception:
                logger.debug("Bridge alerts fetch failed", exc_info=True)
                if self._context_ages:  # AD-1444: the alerts were not read
                    note_not_read(context, "alerts")
```
REPLACE:
```python
                        add_ages(
                            context["recent_alerts"], [a.timestamp for a in alerts], time.time(),
                            clock=self._vessel_clock,  # AD-1453: for the alerts
                        )
                if self._context_ages:  # AD-1453: the alerts were read
                    self._source_readings.note(context, agent.id, "alerts", _read_at, failed=False)
            except Exception:
                logger.debug("Bridge alerts fetch failed", exc_info=True)
                if self._context_ages:  # AD-1444: the alerts were not read
                    self._source_readings.note(context, agent.id, "alerts", _read_at, failed=True)
```

S-2.9, an event log that is not open (base `:2526-2527`).

SEARCH:
```python
                # AD-1195: durable routed rows are forensic records, not recent system activity.
                events = await rt.event_log.query(limit=10, exclude_category=ROUTED_CATEGORY)
```
REPLACE:
```python
                # AD-1453: a log that is not open answers with no events, which would count as a good reading.
                if self._context_ages and not rt.event_log.is_open:
                    raise RuntimeError("the event log is not open")
                # AD-1195: durable routed rows are forensic records, not recent system activity.
                events = await rt.event_log.query(limit=10, exclude_category=ROUTED_CATEGORY)
```

S-2.10, the events (base `:2538-2542`).

SEARCH:
```python
                        add_ages(context["recent_events"], [e.get("timestamp") for e in events[:10]], time.time())
            except Exception:
                logger.debug("Event log query failed", exc_info=True)
                if self._context_ages:  # AD-1444: the events were not read
                    note_not_read(context, "events")
```
REPLACE:
```python
                        add_ages(
                            context["recent_events"], [e.get("timestamp") for e in events[:10]], time.time(),
                            clock=self._vessel_clock,  # AD-1453: for the events
                        )
                if self._context_ages:  # AD-1453: the events were read
                    self._source_readings.note(context, agent.id, "events", _read_at, failed=False)
            except Exception:
                logger.debug("Event log query failed", exc_info=True)
                if self._context_ages:  # AD-1444: the events were not read
                    self._source_readings.note(context, agent.id, "events", _read_at, failed=True)
```

S-2.11, the Ward Room (base `:2680-2686`). The new lines at the top stand inside `if dept:`, so an agent without a department has no reading.

SEARCH:
```python
                            await rt.ward_room.update_last_seen(agent.id, rec_ch.id)
                        except Exception:
                            logger.debug("update_last_seen failed", exc_info=True)
            except Exception:
                logger.debug("Ward Room context fetch failed for %s", agent.id, exc_info=True)
                if self._context_ages:  # AD-1444: the Ward Room was not read in full
                    note_not_read(context, "ward_room")
```
REPLACE:
```python
                            await rt.ward_room.update_last_seen(agent.id, rec_ch.id)
                        except Exception:
                            logger.debug("update_last_seen failed", exc_info=True)

                    if self._context_ages:  # AD-1453: the Ward Room was read; an agent without a department reads none
                        self._source_readings.note(context, agent.id, "ward_room", _read_at, failed=False)
            except Exception:
                logger.debug("Ward Room context fetch failed for %s", agent.id, exc_info=True)
                if self._context_ages:  # AD-1444: the Ward Room was not read in full
                    self._source_readings.note(context, agent.id, "ward_room", _read_at, failed=True)
```

S-2.12, the posts' ages (base `:2695`).

SEARCH:
```python
                add_ages(wr_items, [item.get("created_at") for item in wr_items], time.time())
```
REPLACE:
```python
                add_ages(
                    wr_items, [item.get("created_at") for item in wr_items], time.time(),
                    clock=self._vessel_clock,  # AD-1453: for the posts
                )
```

### S-3: `src/probos/startup/finalize.py` (1 block)

Base `:4919`. The default of `getattr` is for the test runtimes that this function also runs against, as at the belief shadow a few lines above.

SEARCH:
```python
        proactive_loop.set_context_ages(config.proactive_cognitive.context_ages_enabled)  # AD-1444 (#2316)
```
REPLACE:
```python
        proactive_loop.set_context_ages(config.proactive_cognitive.context_ages_enabled)  # AD-1444 (#2316)
        proactive_loop.set_vessel_clock(getattr(runtime, "vessel_clock", None))  # AD-1453 (#2316)
```

### D-1: `docs/development/stasis-census.md` (1 block, by hand)

Base `:93`, the last row of "On the vessel clock".

SEARCH:
```markdown
| `src/probos/ward_room/threads.py` | `_select_pruneable`, the age limit of threads; the interval between passes stays calendar time | BF-1180 |
```
REPLACE:
```markdown
| `src/probos/ward_room/threads.py` | `_select_pruneable`, the age limit of threads; the interval between passes stays calendar time | BF-1180 |
| `src/probos/cognitive/context_ages.py` | `item_age`, how long the ship ran since an item of the review prompt was made, said beside its wall-clock age when recorded stops overlap that age by a second or more | AD-1453 |
```

### T-1: new file `tests/test_ad1453_source_readings.py`

```python
"""AD-1453 (#2316): a source that could not be read says how old the agent's last reading is, and an age shows a stop.

Real objects, the clock and the stand-ins are those of tests/test_ad1444_context_ages.py, whose stocked ship and prompt
helpers are used here. The vessel clock is a real one without a database: its one stop is given to ``start``. Where a
case is about a think that fails or never asks, the agent is the stand-in of tests/test_ad1438_ward_room_read_shadow.py,
which has the same id. Nothing sleeps. The loop's switch and its clock are set directly, so that on a tree without the
change a case goes red on the prompt and not on a missing method.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
from pathlib import Path
from typing import Any

import pytest

from probos.proactive import ProactiveCognitiveLoop
from probos.startup.finalize import finalize_startup
from probos.substrate.vessel_clock import VesselClock
from tests.test_ad1438_ward_room_read_shadow import Agent, answer
from tests.test_ad1444_context_ages import NOW, SOURCES, _ages, _blocks, _break, _gather, _prompts, _stocked_ship

READINGS = "_source_readings"
NONE_YET = "none since the ship started"
#: The marks of the stocked ship's post, alert and event (252, 65 and 7200 s old) after a stop of 30 s.
MARKS_AFTER_A_STOP = (
    " [4m 12s ago; the ship ran 3m 42s of that]",
    " [1m 5s ago; the ship ran 35s of that]",
    " [2h 0m ago; the ship ran 1h 59m of that]",
)


def _line(source: str, last: str) -> str:
    """What both prompts say under the heading of a source that could not be read."""
    return f"{SOURCES[source][2]} [Your last reading here without an error: {last}.]"


async def _clock_with_a_stop(start: float, end: float) -> VesselClock:
    """A vessel clock that recorded one stop of the ship."""
    clock = VesselClock(wall_fn=lambda: end)
    interval = await clock.start(previous_shutdown_wall=start)
    assert interval is not None and interval.seconds == end - start, "premise: the stop was recorded"
    return clock


@pytest.mark.parametrize(("source", "saved"), [
    pytest.param("ward-room", False, id="ward-room"),
    pytest.param("ward-room", True, id="ward-room-from-the-saved-position"),
    pytest.param("alerts", False, id="alerts"),
    pytest.param("events", False, id="events"),
])
async def test_a_failed_source_says_how_old_the_last_reading_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, saved: bool,
) -> None:
    """From an answered think, over a read that fails ten minutes later, to the prompt that the model gets."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, llm):
        ship.loop._from_saved_position = saved
        read_at = ship.clock.now
        await ship.think()
        ship.clock.now = read_at + 600
        _break(ship, monkeypatch, source)
        chain, _single = await _prompts(ship, await _gather(ship))
        await ship.think()
        asked, _snapshot = llm.calls[-1]
        chain_heading, single_heading, _first = SOURCES[source]
        assert f"{chain_heading}\n  {_line(source, '10m 0s ago')}" in chain
        assert f"{single_heading}\n  {_line(source, '10m 0s ago')}" in asked


@pytest.mark.parametrize("between", ["failed-think", "idle", "answered-with-a-failed-read"])
async def test_a_reading_that_no_answered_think_had_is_not_the_last_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, between: str,
) -> None:
    """Five minutes after an answered think comes one that gives the agent no reading of the events."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        reader, ship.agent = ship.agent, Agent()
        read_at = ship.clock.now
        await ship.think()
        ship.clock.now = read_at + 300
        if between == "failed-think":
            ship.agent.answers.append(answer("", success=False))
        elif between == "idle":
            ship.make_idle()
        else:
            _break(ship, monkeypatch, "events")
        await ship.think()
        assert len(ship.agent.contexts) == (1 if between == "idle" else 2), "premise: who was asked"
        ship.clock.now = read_at + 600
        _break(ship, monkeypatch, "events")
        ship.agent = reader
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("events", "10m 0s ago") in prompt


@pytest.mark.parametrize("step", ["standing-notices", "read-positions"])
async def test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str,
) -> None:
    """The loop is stopped, as active shedding pauses it, while the answered think waits in one of its next steps.

    This ship has no read counter (AD-1438), so the case says nothing about what a cancellation does to its counts.
    """
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, llm):
        ship.loop._from_saved_position = True
        reached = asyncio.Event()

        async def held(*_args: Any, **_wanted: Any) -> None:
            reached.set()
            await asyncio.Event().wait()

        read_at = ship.clock.now
        with monkeypatch.context() as patched:
            if step == "standing-notices":
                patched.setattr(ship.loop, "_settle_standing_interest_notices", held)
            else:
                patched.setattr(ship.ward_room, "update_last_seen", held)
            try:
                task = ship.loop._task = asyncio.create_task(ship.think())
                await asyncio.wait_for(reached.wait(), 30)
            finally:  # also when the step is not reached: the think ends before the patches and the stores go
                await ship.loop.stop()
        assert task.cancelled() and len(llm.calls) == 1, "premise: cancelled after the one answer"
        ship.clock.now = read_at + 600
        _break(ship, monkeypatch, "events")
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("events", "10m 0s ago") in prompt


async def test_without_an_earlier_reading_the_line_says_so(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        _break(ship, monkeypatch, "alerts")
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("alerts", NONE_YET) in prompt


@pytest.mark.parametrize("source", ["events", "ward-room"])
async def test_a_store_that_is_not_open_is_not_a_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str,
) -> None:
    """Nothing is patched to raise: the store itself was stopped after the last answered think."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        read_at = ship.clock.now
        await ship.think()
        ship.clock.now = read_at + 600
        await (ship.runtime.event_log if source == "events" else ship.ward_room).stop()
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line(source, "10m 0s ago") in prompt


async def test_a_reading_is_as_old_as_the_moment_before_it_began(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The read of the events takes 30 s, and the Ward Room is read after it."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        log = ship.runtime.event_log
        query = log.query

        async def slow(**wanted: Any) -> list[dict[str, Any]]:
            ship.clock.now += 30
            return await query(**wanted)

        read_at = ship.clock.now
        with monkeypatch.context() as patched:
            patched.setattr(log, "query", slow)
            await ship.think()
        assert ship.clock.now > read_at + 30, "premise: the read took its time"
        ship.clock.now = read_at + 600
        _break(ship, monkeypatch, "events")
        _break(ship, monkeypatch, "ward-room")
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("events", "10m 0s ago") in prompt
            assert _line("ward-room", "10m 0s ago") in prompt


async def test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What a receipt of a think can store (#2325), and that it stays out of what the agent is handed."""
    reading = _ages().SourceReading
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        ship.agent = Agent()
        read_at = ship.clock.now
        await ship.think()
        now = ship.clock.now = read_at + 600
        _break(ship, monkeypatch, "alerts")
        parts = await _gather(ship)
        assert parts[READINGS] == {
            "alerts": reading(read_at=now, failed=True, read_up_to=read_at),
            "events": reading(read_at=now, failed=False, read_up_to=now),
            "ward_room": reading(read_at=now, failed=False, read_up_to=now),
        }
        assert len(ship.agent.contexts) == 1 and READINGS not in ship.agent.contexts[0]


async def test_a_source_that_is_not_read_has_no_reading(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A ship without alerts and events, and an agent without a department, for whom the Ward Room is not read."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        ship.runtime.bridge_alerts = ship.runtime.event_log = None
        ship.runtime.ontology.get_agent_department = lambda _type: None
        monkeypatch.setattr("probos.cognitive.standing_orders.get_department", lambda _type: None)
        parts = await _gather(ship)
        assert READINGS not in parts and "sources_not_read" not in parts


async def test_the_ages_after_a_stop_say_how_long_the_ship_ran(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """All three kinds of item, in both prompts, through the loop's own clock."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, llm):
        ship.loop._vessel_clock = await _clock_with_a_stop(ship.clock.now - 50, ship.clock.now - 20)
        parts = await _gather(ship)
        chain_blocks, single_blocks = _blocks(parts, MARKS_AFTER_A_STOP)
        chain, _single = await _prompts(ship, parts)
        await ship.think()
        asked, _snapshot = llm.calls[-1]
        for block in chain_blocks:
            assert block in chain
        for block in single_blocks:
            assert block in asked


@pytest.mark.parametrize(("made_at", "stop", "expected"), [
    pytest.param(NOW - 3600, (NOW - 3000, NOW - 600), "1h 0m ago; the ship ran 20m 0s of that", id="before-the-stop"),
    pytest.param(NOW - 1800, (NOW - 3000, NOW - 600), "30m 0s ago; the ship ran 10m 0s of that", id="during-the-stop"),
    pytest.param(NOW - 300, (NOW - 3000, NOW - 600), "5m 0s ago", id="after-the-stop"),
    pytest.param(NOW - 300, (NOW - 101, NOW - 100), "5m 0s ago; the ship ran 4m 59s of that", id="a-second-long"),
    pytest.param(NOW - 300, (NOW - 100.5, NOW - 100), "5m 0s ago", id="shorter-than-a-second"),
    pytest.param(
        NOW - 3630, (NOW - 101, NOW - 100), "1h 0m 30s ago; the ship ran 1h 0m 29s of that", id="hours-that-look-alike",
    ),
    pytest.param(
        NOW - 190_000, (NOW - 101, NOW - 100), "2d 4h 46m 40s ago; the ship ran 2d 4h 46m 39s of that",
        id="days-that-look-alike",
    ),
    pytest.param(NOW - 3630, (NOW - 9000, NOW - 8000), "1h 0m ago", id="hours-after-the-stop"),
])
async def test_an_age_over_a_stop_gives_both_times(made_at: float, stop: tuple[float, float], expected: str) -> None:
    """Two numbers that ``format_duration`` prints alike are told to the second; without a stop nothing is added."""
    assert _ages().item_age(made_at, NOW, await _clock_with_a_stop(*stop)) == expected


def test_a_number_that_no_float_can_hold_gives_no_number() -> None:
    """AD-1444's finding: it raised OverflowError."""
    assert _ages().item_age(10**400, NOW) == "age unknown"


def test_a_reading_belongs_to_the_agent_that_had_it() -> None:
    readings = _ages().SourceReadings()
    had: dict[str, Any] = {}
    readings.note(had, "a1", "alerts", NOW, failed=False)
    readings.keep("a1", had[READINGS])
    told = {}
    for agent_id in ("a1", "a2"):
        context: dict[str, Any] = {}
        readings.note(context, agent_id, "alerts", NOW + 60, failed=True)
        told[agent_id] = context["sources_not_read"]["alerts"]
    assert told == {"a1": "1m 0s ago", "a2": NONE_YET}


@pytest.mark.parametrize("back", [pytest.param(3600.0, id="an-hour"), pytest.param(0.5, id="half-a-second")])
def test_a_clock_that_was_set_back_gives_no_number(back: float) -> None:
    """One clock makes both times, so the second that an item's time may be ahead (AD-1444) does not apply."""
    readings = _ages().SourceReadings()
    had: dict[str, Any] = {}
    readings.note(had, "a1", "events", NOW, failed=False)
    readings.keep("a1", had[READINGS])
    context: dict[str, Any] = {}
    readings.note(context, "a1", "events", NOW - back, failed=True)
    assert context["sources_not_read"]["events"] == "age unknown"


async def test_off_nothing_is_kept_or_said(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Off since the start: a clock with a stop changes no byte of either prompt, and a think keeps nothing."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=False) as (ship, _llm):
        await _gather(ship)  # the first gather may note things in the agent's working memory
        before = await _prompts(ship, await _gather(ship))
        ship.loop._vessel_clock = await _clock_with_a_stop(ship.clock.now - 50, ship.clock.now - 20)
        parts = await _gather(ship)
        assert await _prompts(ship, parts) == before
        assert READINGS not in parts and "sources_not_read" not in parts
        await ship.think()
        ship.loop._context_ages = True
        _break(ship, monkeypatch, "events")
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("events", NONE_YET) in prompt


async def test_on_sends_no_statement_more_than_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The SQL that one gather sends to the Ward Room and to the event log, with the values in it."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=False) as (ship, _llm):
        ship.loop._vessel_clock = await _clock_with_a_stop(ship.clock.now - 50, ship.clock.now - 20)
        sent: list[str] = []
        for database in (ship.ward_room._db, ship.runtime.event_log._db):
            await database.set_trace_callback(sent.append)
        await _gather(ship)
        off = list(sent)
        sent.clear()
        ship.loop._context_ages = True
        await _gather(ship)
        assert off and sent == off


def test_startup_hands_the_vessel_clock_to_the_loop_before_it_starts() -> None:
    loop = ProactiveCognitiveLoop()
    clock = VesselClock()
    assert loop._vessel_clock is None
    loop.set_vessel_clock(clock)
    assert loop._vessel_clock is clock
    calls = [node for node in ast.walk(ast.parse(inspect.getsource(finalize_startup))) if isinstance(node, ast.Call)]
    given = [
        node for node in calls
        if getattr(node.func, "attr", None) == "set_vessel_clock" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    assert len(given) == 1 and given[0].lineno < starts[0].lineno
    assert ast.unparse(given[0].args[0]) == "getattr(runtime, 'vessel_clock', None)"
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

**AD-1453 (YYYY-MM-DD), #2316 -- a source that could not be read says how old the agent's last reading is, and an age shows a stop of the ship.** Slice A2a; #2316 stays open.
- **Why.** After AD-1444 a failed source had the same line after one minute and after three hours, an event log that was not open looked like a quiet ship, and an age after a stasis read as neglect.
- **Change.** The line of a failed source gives the age of the last reading that an answered think of that agent had, or says that there is none since the ship started. An event log that is not open counts as a failed read. An age that overlaps a recorded stop by a second or more also says how long the ship ran since then.
- **Setting.** `proactive_cognitive.context_ages_enabled`, as before, off by default; off at the start of the ship, the prompts are unchanged.
- **Limits.** It says when a source was read, and not that the agent saw all of it. The record is in memory and starts again with the ship.
- **Also.** An integer time that no float can hold gives "age unknown" and no error (found in AD-1444).
- **Left on the issue.** The check before a reply and the time the thinking took (A2b); tool readings (B1); the five qualities, sent and seen (B2); the live count.
- **Shown by.** `tests/test_ad1453_source_readings.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1453 -- "complete up to" is the time of a reading, and a reading counts once a think has answered (YYYY-MM-DD, #2316)

**Decision.** For each agent and source the proactive loop keeps when the last reading without an error was taken that an answered think had. A source that fails says how old that reading is. The time is taken before the first read, and a reading that ended in no answer does not count, as a read position does not move (BF-1174). It is kept before the think awaits anything else, so that a pause of the loop does not lose it.

**It is no claim of completeness.** The record says when a source was read. What was left out of it, and how far a Ward Room channel was read, stays with the read positions of #2312.

**A store that is not open was not read.** The event log answers with an empty list when it has no connection, and the gather counts that as a failure.

**Active time appears where it differs.** An age stays wall-clock time. An age that overlaps a recorded stop of the ship by a second or more also says how long the ship ran since then. Where the two would read the same, both are told to the second.

**Rejected.** A line for each good reading; the record in a table, because the receipts of #2325 will hold it; one record for the whole ship; a second setting.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1453_source_readings.py -n 0 -q -rf` | 29 failed, 2 passed (section 5) |
| R2 | C1 | the same | 31 passed |
| R3 | C1 | `tests/test_ad1444_context_ages.py`, `tests/test_ad1375_s1a_conclusions_and_census.py`, `tests/test_bf1174_saved_read_position.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false`.

**What each red case of R1 fails on first** (a reading, to be compared with the run; 15 + 5 + 8 + 1 = 29):

- **`AssertionError` on a prompt, 15 cases:** the failed source (4), the reading that no answered think had (3), the think that is cancelled after its answer (2), no earlier reading (1), the store that is not open (2), the moment before the read (1), the ages after a stop (1), and the last loop of the off case (1).
- **`AttributeError`, 5 cases:** `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none`, `test_a_reading_belongs_to_the_agent_that_had_it`, `test_a_clock_that_was_set_back_gives_no_number` (2) (no such class in the module), and the startup case (no `_vessel_clock`).
- **`TypeError`, 8 cases:** `test_an_age_over_a_stop_gives_both_times` (the helper takes two arguments).
- **`OverflowError`, 1 case:** `test_a_number_that_no_float_can_hold_gives_no_number`.

A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect. In the cancellation case that includes a `TimeoutError` (the think did not reach the step) and an error of the think itself, which `stop()` then raises.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_a_failed_source_says_how_old_the_last_reading_is` (`ward-room`, `ward-room-from-the-saved-position`, `alerts`, `events`) | 4 | **red** | issue line 2, from the answered think to both prompts |
| `test_a_reading_that_no_answered_think_had_is_not_the_last_one` (`failed-think`, `idle`, `answered-with-a-failed-read`) | 3 | **red** | issue line 2: never later than the last good read |
| `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading` (`standing-notices`, `read-positions`) | 2 | **red** | the reading is kept before either of the next two awaits |
| `test_without_an_earlier_reading_the_line_says_so` | 1 | **red** | no number is made up |
| `test_a_store_that_is_not_open_is_not_a_reading` (`events`, `ward-room`) | 2 | **red** | 2.4, with the real stores stopped |
| `test_a_reading_is_as_old_as_the_moment_before_it_began` | 1 | **red** | what lands during a read is not counted as covered |
| `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none` | 1 | **red** | the record of section 10a |
| `test_a_source_that_is_not_read_has_no_reading` | 1 | green | no claim about a source that nobody read |
| `test_the_ages_after_a_stop_say_how_long_the_ship_ran` | 1 | **red** | both times, three kinds of item, both prompts |
| `test_an_age_over_a_stop_gives_both_times` (`before-the-stop`, `during-the-stop`, `after-the-stop`, `a-second-long`, `shorter-than-a-second`, `hours-that-look-alike`, `days-that-look-alike`, `hours-after-the-stop`) | 8 | **red** | where the second time appears, and that the two never read the same |
| `test_a_number_that_no_float_can_hold_gives_no_number` | 1 | **red** | AD-1444's finding |
| `test_a_reading_belongs_to_the_agent_that_had_it` | 1 | **red** | per agent |
| `test_a_clock_that_was_set_back_gives_no_number` (`an-hour`, `half-a-second`) | 2 | **red** | the clock |
| `test_off_nothing_is_kept_or_said` | 1 | **red** | issue line 6; red on the base only by its last loop, which turns the setting on |
| `test_on_sends_no_statement_more_than_off` | 1 | green | the cost claim of 2.7 |
| `test_startup_hands_the_vessel_clock_to_the_loop_before_it_starts` | 1 | **red** | the wiring |

Sixteen functions, 31 cases: 29 red and 2 green on the base.

**Existing tests:** none changes. AD-1444's cases look for the first bracket of a failed source's line, which stands as it was.

**Tasks that T-1 owns: one,** the think of `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading`. It is made and waited for inside a `try` whose `finally` is `loop.stop()`, which cancels and joins it while the patches and the stores are still there, also when the step is not reached. The other fifteen functions make no task: they await each think and each gather in the test itself, none starts the loop or holds a model call, and a vessel clock without a database starts no heartbeat.

**What is not tested:** a whole ship at startup (two halves hold it, as in AD-1444); the COMPOSE step, which takes the same rendered text as the analysis; what a cancellation does to the counts of AD-1438 (section 2.3).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/context_ages.py` | `if age - ran < SHORTEST_STOP_SECONDS:` | `if True:` | `test_the_ages_after_a_stop_say_how_long_the_ship_ran`, `test_an_age_over_a_stop_gives_both_times` (`before-the-stop`, `during-the-stop`, `a-second-long`, `hours-that-look-alike`, `days-that-look-alike`) |
| M2 | `src/probos/cognitive/context_ages.py` | `SHORTEST_STOP_SECONDS: Final = 1.0` | `SHORTEST_STOP_SECONDS: Final = 0.1` | `test_an_age_over_a_stop_gives_both_times` (`shorter-than-a-second`) |
| M3 | `src/probos/cognitive/context_ages.py` | `ran = active_age(clock, seconds, now)` | `ran = active_age(None, seconds, now)` | `test_the_ages_after_a_stop_say_how_long_the_ship_ran`, `test_an_age_over_a_stop_gives_both_times` (`before-the-stop`, `during-the-stop`, `a-second-long`, `hours-that-look-alike`, `days-that-look-alike`) |
| M4 | `src/probos/cognitive/context_ages.py` | `up_to = self._had.get((agent_id, source)) if failed else read_at` | `up_to = read_at` | `test_a_failed_source_says_how_old_the_last_reading_is`, `test_a_reading_that_no_answered_think_had_is_not_the_last_one`, `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading`, `test_without_an_earlier_reading_the_line_says_so`, `test_a_store_that_is_not_open_is_not_a_reading`, `test_a_reading_is_as_old_as_the_moment_before_it_began`, `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none`, `test_a_reading_belongs_to_the_agent_that_had_it`, `test_a_clock_that_was_set_back_gives_no_number`, `test_off_nothing_is_kept_or_said` |
| M5 | `src/probos/cognitive/context_ages.py` | `if not reading.failed:` | `if True:` | `test_a_reading_that_no_answered_think_had_is_not_the_last_one` (`answered-with-a-failed-read`) |
| M6 | `src/probos/cognitive/context_ages.py` | `self._had[agent_id, source] = reading.read_at` | `pass` | `test_a_failed_source_says_how_old_the_last_reading_is`, `test_a_reading_that_no_answered_think_had_is_not_the_last_one`, `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading`, `test_a_store_that_is_not_open_is_not_a_reading`, `test_a_reading_is_as_old_as_the_moment_before_it_began`, `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none`, `test_a_reading_belongs_to_the_agent_that_had_it`, `test_a_clock_that_was_set_back_gives_no_number` |
| M7 | `src/probos/cognitive/context_ages.py` | `NO_READING if up_to is None else item_age(up_to, read_at)` | `item_age(up_to, read_at)` | `test_without_an_earlier_reading_the_line_says_so`, `test_a_reading_belongs_to_the_agent_that_had_it`, `test_off_nothing_is_kept_or_said` |
| M8 | `src/probos/cognitive/context_ages.py` | `except OverflowError:` | `except ZeroDivisionError:` | `test_a_number_that_no_float_can_hold_gives_no_number` |
| M9 | `src/probos/cognitive/context_ages.py` | `[Your last reading here without an error: {not_read[source]}.]` | `[No reading.]` | `test_a_failed_source_says_how_old_the_last_reading_is`, `test_a_reading_that_no_answered_think_had_is_not_the_last_one`, `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading`, `test_without_an_earlier_reading_the_line_says_so`, `test_a_store_that_is_not_open_is_not_a_reading`, `test_a_reading_is_as_old_as_the_moment_before_it_began`, `test_off_nothing_is_kept_or_said` |
| M10 | `src/probos/proactive.py` | `if _readings and self._was_answered(result):` | `if _readings:` | `test_a_reading_that_no_answered_think_had_is_not_the_last_one` (`failed-think`) |
| M11 | `src/probos/proactive.py` | `self._source_readings.keep(agent.id, _readings)` | `pass` | `test_a_failed_source_says_how_old_the_last_reading_is`, `test_a_reading_that_no_answered_think_had_is_not_the_last_one`, `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading`, `test_a_store_that_is_not_open_is_not_a_reading`, `test_a_reading_is_as_old_as_the_moment_before_it_began`, `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none` |
| M12 | `src/probos/proactive.py` | `if self._context_ages and not rt.event_log.is_open:` | `if False:` | `test_a_store_that_is_not_open_is_not_a_reading` (`events`) |
| M13 | `src/probos/proactive.py` | `self._source_readings.note(context, agent.id, "alerts", _read_at, failed=False)` | `pass` | `test_a_failed_source_says_how_old_the_last_reading_is` (`alerts`), `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none` |
| M14 | `src/probos/proactive.py` | `self._source_readings.note(context, agent.id, "events", _read_at, failed=False)` | `self._source_readings.note(context, agent.id, "events", time.time(), failed=False)` | `test_a_reading_is_as_old_as_the_moment_before_it_began` |
| M15 | `src/probos/proactive.py` | `self._source_readings.note(context, agent.id, "ward_room", _read_at, failed=False)` | `pass` | `test_a_failed_source_says_how_old_the_last_reading_is` (`ward-room`, `ward-room-from-the-saved-position`), `test_a_store_that_is_not_open_is_not_a_reading` (`ward-room`), `test_a_reading_is_as_old_as_the_moment_before_it_began`, `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none` |
| M16 | `src/probos/proactive.py` | `self._source_readings.note(context, agent.id, "alerts", _read_at, failed=True)` | `self._source_readings.note(context, agent.id, "alerts", _read_at, failed=False)` | `test_a_failed_source_says_how_old_the_last_reading_is` (`alerts`), `test_without_an_earlier_reading_the_line_says_so`, `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none` |
| M17 | `src/probos/proactive.py` | `self._source_readings.note(context, agent.id, "events", _read_at, failed=True)` | `pass` | `test_a_failed_source_says_how_old_the_last_reading_is` (`events`), `test_a_reading_that_no_answered_think_had_is_not_the_last_one`, `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading`, `test_a_store_that_is_not_open_is_not_a_reading` (`events`), `test_a_reading_is_as_old_as_the_moment_before_it_began`, `test_off_nothing_is_kept_or_said` |
| M18 | `src/probos/proactive.py` | `self._source_readings.note(context, agent.id, "ward_room", _read_at, failed=True)` | `pass` | `test_a_failed_source_says_how_old_the_last_reading_is` (`ward-room`, `ward-room-from-the-saved-position`), `test_a_store_that_is_not_open_is_not_a_reading` (`ward-room`), `test_a_reading_is_as_old_as_the_moment_before_it_began` |
| M19 | `src/probos/proactive.py` | `clock=self._vessel_clock,  # AD-1453: for the alerts` | `clock=None,` | `test_the_ages_after_a_stop_say_how_long_the_ship_ran` |
| M20 | `src/probos/proactive.py` | `clock=self._vessel_clock,  # AD-1453: for the events` | `clock=None,` | `test_the_ages_after_a_stop_say_how_long_the_ship_ran` |
| M21 | `src/probos/proactive.py` | `clock=self._vessel_clock,  # AD-1453: for the posts` | `clock=None,` | `test_the_ages_after_a_stop_say_how_long_the_ship_ran` |
| M22 | `src/probos/proactive.py` | `self._vessel_clock = clock` | `self._vessel_clock = None` | `test_startup_hands_the_vessel_clock_to_the_loop_before_it_starts` |
| M23 | `src/probos/proactive.py` | `_readings = context_parts.pop(READINGS_KEY, {})` | `_readings = context_parts.get(READINGS_KEY, {})` | `test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none` |
| M24 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1453: the alerts were read` | `if True:` | `test_off_nothing_is_kept_or_said` |
| M25 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1453: the events were read` | `if True:` | `test_off_nothing_is_kept_or_said` |
| M26 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1453: the Ward Room was read; an agent without a department reads none` | `if True:` | `test_off_nothing_is_kept_or_said` |
| M27 | `src/probos/startup/finalize.py` | `proactive_loop.set_vessel_clock(getattr(runtime, "vessel_clock", None))` | `proactive_loop.set_vessel_clock(None)` | `test_startup_hands_the_vessel_clock_to_the_loop_before_it_starts` |
| M28 | `src/probos/proactive.py` | `# AD-1453 (#2316): kept before the next await, so that a think that is cancelled there keeps what it had.` | `await self._settle_standing_interest_notices(agent.id, (), None); await self._save_read_positions(agent.id, _read or ReadUpTo())` | `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading` |
| M29 | `src/probos/cognitive/context_ages.py` | `if shown == ran_shown:` | `if False:` | `test_an_age_over_a_stop_gives_both_times` (`hours-that-look-alike`, `days-that-look-alike`) |
| M30 | `src/probos/cognitive/context_ages.py` | `(60 if seconds < 86400 else 3600)` | `60` | `test_an_age_over_a_stop_gives_both_times` (`days-that-look-alike`) |
| M31 | `src/probos/cognitive/context_ages.py` | `if up_to is not None and up_to > read_at:` | `if False:` | `test_a_clock_that_was_set_back_gives_no_number` (`half-a-second`) |
| control | `src/probos/cognitive/context_ages.py` | `#: Less stopped time than this inside an age is not told.` | `#: Less stopped time than this inside an age is left out.` | `none` |

M28 puts both bookkeeping steps in front of `keep`, which is the order of candidate r1.

Thirty-one mutants and the control; no two share an anchor. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the three source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the gather | `test_ad1453_source_readings`, `test_ad1444_context_ages`, `test_proactive`, `test_bf1174_saved_read_position`, `test_ad1438_ward_room_read_shadow`, `test_ad577_temporal_sequence`, `test_ad576_llm_unavailability`, `test_ad630_leadership_feedback`, `test_ad635f_clinical_proactive_context`, `test_bf1020_s1_cut_notices`, `test_bf1020_s2_whole_post_lookup`, `test_bf198_router_proactive_dedup`, `test_bf034_cold_start`, `test_ad1195_durable_event_seam`, `test_ad1228_standing_interest_e2e` |
| G2 the clock, its census and the startup | `test_ad1375_s1a_conclusions_and_census`, `test_bf1018_vessel_clock`, `test_bf1041_unclean_stop`, `test_bf1180_retention_counts_the_time_the_ship_ran`, `test_ad1427_s2a_divergence_conflicts`, `test_ad1228_standing_interest_store`, `test_ad1273_agent_rehydration`, `test_ad1270a_startup_receipts` |
| G3 the two renderers, which print through the helper | `test_ad644_phase3_situation_awareness`, `test_ad645_composition_briefs`, `test_ad645_phase3_metacognitive`, `test_ad666_sensorium`, `test_ad723_sensorium_dispatch`, `test_ad723a_1_consumer_migration`, `test_temporal_context`, `test_ad657_trace_exemplars` |
| G4 the tests that read the loop's file by path | `test_combo_a_ad576b_retry`, `test_bf949_notebook_reader_identity`, `test_bf925_event_log_window`, `test_bf791_bf792_bypass_egress`, `test_bf257_dm_receive_rate_limiter`, `test_bf156_dm_delivery`, `test_bf163_dm_send_flood`, `test_bf164_stale_unread_dm`, `test_ad631_skill_effectiveness`, `test_ad617b_per_agent_token_budget`, `test_ad614_dm_conversation_termination`, `test_ad590_composite_score_floor`, `test_ad591_quality_aware_budget`, `test_ad1428_s2_credit_census`, `test_ad1427_s2b3_episode_citations`, `test_ad1379_s1_a_skill_says_whether_it_was_exercised`, `test_ad1355_birth_chamber_removed`, `test_ad1346_admission_service`, `test_ad1270e1_config_facade`, `test_ad1152_agentic_correlation`, `test_ad1025b_path_anchoring` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad680_public_runtime_api`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers.** Searches over `tests/`, listing files. (1) By path and by source text: `proactive.py` after a quote or a slash, `getsource(` of the loop, `context_ages`, `stasis-census`: 26 files, of which 24 are tests and two are data modules that G5's tests read. All are in G1, G2 or G4 but one, BF-874's file on direct-message callsigns, which the broad gate runs; its name holds a letter group that this contract avoids. (2) By name, `git grep -l -E -e '_gather_context|_think_for_agent|ward_room_activity|recent_alerts|recent_events|finalize_startup|finalize[.]py' <ref> -- tests`: 180 files at the commit of the header and at the batch head `2e2e8f2fe` (counted by review round 1), and 181 in candidate r1, where T-1's file is the one more. **G1, G2 and G3 are a choice from (2), not the full set.** The broad gate runs them all.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_config_reference.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_store_traces.py`; `gen_ad_ledger.py --check` (C2). If a generated document is out of date, stop and say which.

**Reviewer's checklist (properties to verify).** (a) Off since the ship started, the gather writes neither `_source_readings` nor `sources_not_read`, the loop keeps nothing, and both prompts are today's (a switch in a running ship is section 9a). (b) The record moves only after an answered think, and only for a source whose read did not fail; nothing is awaited between the answer and `keep`. (c) The time of a reading is taken before the first read of the gather. (d) No read, query or model call is added. (e) No text and no docstring says that a source is complete or that the agent is up to date, for any source or mode. (f) The readings are taken out of the context before the agent gets it. (g) The second number of an age appears only where recorded stops overlap that age by a second or more, and the first is the wall-clock age of AD-1444. (h) `cognitive_agent.py` is not in the diff, and neither renderer reads a clock for these items. (i) A think that is cancelled in either step after its answer has kept its readings. (j) The two numbers of one age never read the same, at the scale of hours and of days too, and an age without a stop reads as AD-1444 wrote it. (k) A last reading that is ahead of this gather by any amount gives "age unknown", and the second that AD-1444 allows an item's time is unchanged. (l) The one task that T-1 makes is cancelled and joined through `loop.stop()` in a `finally`, before the patches and the stores go. (m) No text limits what a cancellation can take from AD-1438's counts to one think.

## 8. Pull request paragraph

> **A source that could not be read says how old the agent's last reading is, and an age shows a stop of the ship.** When the Ward Room, the bridge alerts or the system events cannot be read for a crew member's proactive think, the line under the heading now ends with the age of her last reading, such as `[Your last reading here without an error: 10m 0s ago.]`, or says that there is none since the ship started.
>
> A reading counts once the think that had it has answered, so a skipped or failed think never makes her picture look newer than it is. An event log that is not open counts as a failed read; until now it looked like a quiet ship.
>
> An age that overlaps a recorded stop of the ship by a second or more also says how long the ship ran since then: `[9h 12m ago; the ship ran 12m 3s of that]`. An integer time that no float can hold gives "age unknown" and no error.
>
> All of it is behind `proactive_cognitive.context_ages_enabled`, which is off by default and is read when the ship starts; started with it off, the prompts are byte-identical. On, no read, query or model call is added. Nothing here says that an agent has seen all of a source.
>
> AD-1453, slice A2a of #2316. Refs #2316.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Progress: slice A2a is merged** by pull request [number], merge commit [commit] (AD-1453). This issue stays open.
>
> - **"A failed source never shows a 'complete up to' later than its last good read": met,** for the Ward Room, the bridge alerts and the system events, with the setting on. The line of a failed source says how old the agent's last reading is. A reading counts once the think that had it has answered.
> - **Wall time and active time: both are shown where they differ by a second or more.** An age that overlaps a recorded stop of the ship says how long ago the item was made and how long the ship ran since then. Thresholds in active time come with the quality "stale".
> - **"Each change is behind a flag and byte-identical when off": met for this slice,** for a ship that starts with the setting off. Nothing in the ship switches it while it runs; what such a switch would leave behind is recorded in #2333, under "From AD-1453".
> - **The finding recorded with slice A1 is repaired:** an integer time that no float can hold gives "age unknown".
> - **Not claimed:** that an agent has seen all of a source. The record says when it was read. For the Ward Room a position per channel waits for the saved read positions of #2312 to be in use.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Limits.** The record is in memory, so after a restart the line says "none since the ship started" until the first answered think. A suspended computer counts as time that the ship ran. A source that was read prints no line of its own.
>
> **What is left, in order:** A2b, the one check for newer posts before a reply, with how long the thinking took, first in shadow so that it counts; B1, tool readings with their read time and a second read before an action; B2, the five qualities, and sent apart from seen. Then the last line of "Done when", the measured fall, needs two counts on the running vessel. #2325 can store what this slice records.
>
> **For the Captain: one setting, not urgent, the same as before.** `proactive_cognitive.context_ages_enabled: true` in `config/system.yaml`, then a restart. You then see an age on each Ward Room item, alert and event in a review prompt, a second number where an age overlaps a recorded stop, and a line with the age of the last reading where a read failed. Until then nothing changes.

The orchestrator then writes the remaining slices (A2b, B1, B2, the live check) at the top of #2316, and appends section 9a to #2333.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why it is recorded and not repaired here.** It is not a regression, and no code of the ship reaches it: `set_context_ages` has one caller, at startup.

```markdown
## From AD-1453 (#2316, a failed source says how old the last reading is)

- [ ] **R1, P3, injected-only, not a regression, by reading only: turning the ages off in a running ship keeps the readings that were had.** `set_context_ages` (`proactive.py`, search `def set_context_ages`) changes one boolean. The record of the last readings (`cognitive/context_ages.py`, search `self._had: dict`) stays, and a think that was under way at the switch still adds its readings (`proactive.py`, search `self._source_readings.keep(`). If the ages are then turned on again in the same run, the line of a failed source tells an age from before the switch. Each such reading was a true one, so the age is right; what is not true is that nothing is kept while the setting is off. Reach: the one caller is startup (`startup/finalize.py`, search `set_context_ages(`), and a change of the setting needs a restart. Smallest repair: a fresh `SourceReadings` when the setter gets False, and the setting asked again in the condition beside `keep`; once the receipts of #2325 use the readings too, ask for either switch. Case: one answered think with the ages on, then off, then on, then a read of the events that fails; assert "none since the ship started". A second case turns the ages off while the agent is thinking.
```

## 10. Acceptance criteria

- [ ] **Issue line 2, whole:** a failed source never shows a time later than its last good read (T-1: `test_a_failed_source_says_how_old_the_last_reading_is`, `test_a_reading_that_no_answered_think_had_is_not_the_last_one`, `test_a_store_that_is_not_open_is_not_a_reading`, `test_a_reading_is_as_old_as_the_moment_before_it_began`). A pause of the loop after the answer loses no reading (T-1: `test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading`).
- [ ] **Issue line 6, for this slice,** for a ship that starts with the setting off (T-1: `test_off_nothing_is_kept_or_said`; AD-1444's own off cases).
- [ ] A recorded stop that overlaps an age by a second or more is visible in it (T-1: `test_the_ages_after_a_stop_say_how_long_the_ship_ran`, `test_an_age_over_a_stop_gives_both_times`).
- [ ] No read is added (T-1: `test_on_sends_no_statement_more_than_off`).
- [ ] **Issue lines 3, 4 and 5 are not met by this slice,** and line 1 stays as AD-1444 left it; no text says otherwise.
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows six paths: this contract, three under `src/`, one under `docs/`, one under `tests/`. `config/system.yaml` is not among them.
- [ ] The repository checks of section 7 and G6 pass, and no generated document of C1 changed.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2316 stays open, with the comment of section 9, and #2333 holds the section "From AD-1453" with R1 (section 9a).
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 22 SEARCH/REPLACE blocks: 20 edit blocks and 2 trackers (Q-GK1, Q-GK2). The edit blocks: 19 in `src/` (S-1 six, S-2 twelve, S-3 one), 1 in `docs/` (D-1), 0 in `tests/`. One new file beside this contract (T-1), which the script's verdict does not count as an edit block.

- **Paths:** six in C1, four in C2, ten in all. C1 is this contract; `src/probos/cognitive/context_ages.py`, `src/probos/proactive.py`, `src/probos/startup/finalize.py`; `docs/development/stasis-census.md`; `tests/test_ad1453_source_readings.py`.
- **Generated:** none in C1; `docs/development/store-trace-report.md` does not change, because no table, statement or declaration is added. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders: 2, one in each tracker block.
- **Tests:** T-1 16 functions, 31 cases (29 red, 2 green on the base); no existing test file changes; slow 0.
- **Mutants:** 31 (M1 to M31; each anchor is one line or a part of one, and no two share one), control 1. Against candidate r1: M28 to M31 and the control's text are new, M10 and M11 keep their text at a new place, and M1, M3, M4, M6, M9, M11 and M17 have more red cases.
- **Focused groups:** 6 (G1 to G6), with 15, 8, 8, 21, 15 and 1 files.

**Batching:** it can share a gate with AD-1451 and AD-1452, whose files it does not touch, and goes on top of them. Slice S1 of #2325 edits `proactive.py` at the same places and comes after it.

## 10a. What slice S1 of #2325 needs

S1 stores, per think and source, how far the source was read and what was left out. This slice gives it the first half without a second reading.

| Data | Type | Where it is built | Where S1 takes it |
|---|---|---|---|
| The readings of a think | `dict[ContextSource, SourceReading]`; the sources are `ward_room`, `alerts`, `events` | `_gather_context`, one `SourceReadings.note` after each source | the local `_readings` of `_think_for_agent`, which is there until the method ends |
| `read_at` | `float`, wall seconds, before the first read | the same | one value for all sources of a think |
| `failed` | `bool` | the same | |
| `read_up_to` | `float` or `None`: `read_at`, or for a failed source the last reading that an answered think had | the same | the receipt's "read up to" for alerts and events |

- **The record moves before the think awaits anything else.** `SourceReadings.keep` runs straight after the retry loop. A receipt that S1 writes in the `finally` comes later; a cancellation in one of the two steps between them skips neither.
- **`read_up_to` can be later than `read_at`** for a failed source, after the clock was set back. The data stays as it was noted; only the line for the agent then says "age unknown".
- **A source that was not read has no entry** (no department, no event log). S1 writes no row for it, or one that says so, and does not write a good one.
- **The position inside a Ward Room channel is not in it.** It is in BF-1174's `ReadUpTo` (the local `_read`, with `positions`, `left_out`, `not_waiting` and `floors`), and only in the mode `saved`. In the other modes S1 has the marker before the gather (`_marks`) and the counts of AD-1438, and must not call the result complete.
- **What was left out of alerts and events** is not counted by any read. That the list was full can be told from the context without a second read: 5 alerts, 10 events.
- **When the setting is off since the ship started, the readings do not exist.** S1 has its own switch. It then lets the loop note readings when either switch is on: the six conditions on `_context_ages` beside a `note`, the `_read_at` line, the `is_open` line and the `pop` line become one property of the loop, and the two lines that print (the ages and `sources_not_read`) stay on `_context_ages`. `note` then needs to know whether it may write `sources_not_read`.
- **The stop conditions, from this side.** *A second table:* not needed. `ward_room_reads` has a row per think, agent and channel; it can take the kind of source and the two times as added columns, with an empty channel id for alerts and events. The migration is S1's to design, and its name then says less than it holds. *Byte-identical when off:* held by T-1, for off since the ship started. *A claim of completeness for the Ward Room:* none is made.
- **The cycle.** A row of `ward_room_reads` has no cycle id today. `_think_for_agent` has it after the think (`result_cycle_id(result)`), later than the place where the counter is settled.

## 11. What this does not change

What the gather reads, how many items it takes and in which order; the read positions and their counter; the two renderers; the prompt that answers a Ward Room message and the direct-message prompt; the ages of memories; the line for posts that were left out; the log level of a failed read; the vessel clock and its ledger; the claim-currency checker; tools; trust; the setting and its description; `config/system.yaml`; the screens.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `85899ddd860862553e97f62d426b3ca4b2dc986c`, tree `2a4a0777b02c0b5da2ac5a930f2c9f649de0df16`)

Read in the work tree of that commit. `git log -1 --format="%H %T"` of the commit gave the tree above.

| Claim | Evidence (file: search string) |
|---|---|
| A failed read leaves a name in the context and one line in each prompt | `src/probos/cognitive/context_ages.py`: `def note_not_read`, `def not_read_lines`; `src/probos/cognitive/cognitive_agent.py`: `not_read_lines(context_parts,`, six calls |
| The helper raises on an integer that no float can hold | `src/probos/cognitive/context_ages.py`: `seconds = float(value)`, outside any `try` |
| The three sources are gathered in one place, in the order alerts, events, Ward Room | `src/probos/proactive.py`: `# 2. Recent bridge alerts`, `# 3. Recent system events`, `# 4. Recent Ward Room activity` |
| An event log without a connection answers with an empty list, and can lose its connection while the ship runs | `src/probos/substrate/event_log.py`: `async def query` then `if not self._db:`; `EventLog ROLLBACK failed` then `self._db = None` |
| It says whether it is open | the same file: `def is_open(self) -> bool:`, a property |
| A stopped Ward Room keeps the ended connection in its parts, and a read through it raises | `src/probos/ward_room/service.py`: `async def stop`, which ends `self._db` and sets only its own; `src/probos/ward_room/channels.py`: `async def list_channels` with its own `self._db`; aiosqlite's `core.py`: `raise ValueError(` in `_execute` |
| Alerts are a list in memory | `src/probos/bridge_alerts.py`: `return self._alert_log[-limit:]` |
| A think can end before the agent is asked, after the gather | `src/probos/proactive.py`: `if last > 0 and time.monotonic() - last < idle_cooldown:`, `if duty and not await self._check_duty_qualification(agent, duty):` |
| What an answered think is, and that BF-1174 saves only after one | the same file: `def _was_answered`, `if _read is not None and self._was_answered(result):` |
| Two steps after the answer await, and a cancellation passes through both (round 1) | the same file, batch head `2e2e8f2fe`: `await self._standing_interests.settle(agent_id, taken,` and `await self._runtime.ward_room.update_last_seen(agent_id, channel_id, up_to=up_to)`, each under `except Exception`, which does not catch a cancellation |
| Active shedding stops and starts this loop (round 1) | `src/probos/startup/finalize.py`: `on_pause=proactive_loop.stop,`; `src/probos/proactive.py`: `self._task.cancel()` |
| The counter's write takes waiting corrections of any agent with it, and does not put them back after a cancellation (round 2) | `src/probos/cognitive/ward_room_read_shadow.py`: `MAX_CORRECTIONS: Final = 64`, `self._recovered.popitem(last=False)`, `except Exception:` before `self._remember(self._recovered, *held)`, and `After a cancellation they do not, because the rows may be there`; `src/probos/ward_room_router.py`: `self._read_shadow.note_pushed(` |
| `restore_notices` awaits nothing and raises nothing (round 2) | `src/probos/cognitive/standing_interests.py`: `def restore_notices`, `Synchronous; never raises.` |
| T-1's ship has no counter, and its clock no heartbeat (round 2) | `tests/test_ad1444_context_ages.py`: `open_ship(tmp_path, monkeypatch, counting=False)`; `src/probos/substrate/vessel_clock.py`: `self._heartbeat_task = asyncio.create_task(` under `if self._db is not None:` |
| The seconds go at an hour, the minutes at a day (round 1) | `src/probos/utils/__init__.py`: `return f"{hours}h {mins}m"`, `return f"{days}d {hours}h"` |
| The setting is set at one place (round 1) | Grep over `src/probos` for `set_context_ages\(`: the definition and `src/probos/startup/finalize.py` |
| A key that goes from the gather to the think and not to the agent has an example | the same file: `_READ_UP_TO = "_ward_room_read_up_to"` |
| The marker moves in the gather unless the mode is `saved` | the same file: `await rt.ward_room.update_last_seen(agent.id, dept_channel.id)`, and `dept_channel, all_hands_ch, channels = None, None, []` in the saved branch |
| A position can be saved forward only | `src/probos/ward_room/messages.py`: `AND last_seen < ?` |
| `active_age` and what it does without a clock | `src/probos/substrate/vessel_clock.py`: `def active_age(` |
| The runtime holds one clock, started before the loop | `src/probos/runtime.py`: `self.vessel_clock = VesselClock(` |
| A host that is suspended counts as active time | `docs/development/stasis-census.md`: `a host suspend counts as active time` |
| The census's search does not match a line of S-1 or S-2 | `tests/test_ad1375_s1a_conclusions_and_census.py`: `_PATTERNS`; no new line subtracts a name that ends in `timestamp`, `_ts` or `created_at` from `now` or `time.time()` |
| The setting, its place at startup, and what the test runtimes need | `src/probos/config.py`: `context_ages_enabled: bool = Field(`; `src/probos/startup/finalize.py`: `proactive_loop.set_context_ages(`, `proactive_loop.set_belief_shadow(getattr(runtime, "belief_shadow", None))` |
| AD-1444's cases look for the line's first bracket | `tests/test_ad1444_context_ages.py`: `assert f"{chain_heading}\n  {line}" in chain` |
| The stand-ins of T-1 | `tests/test_ad1438_ward_room_read_shadow.py`: `class Agent:`, `def answer(`, `def make_idle`; `tests/test_ad1444_context_ages.py`: `async def _stocked_ship`, `def _blocks`, `def _break` |
| A connection can report each statement | aiosqlite's `core.py`: `async def set_trace_callback`; `src/probos/storage/sqlite_factory.py`: `conn = await aiosqlite.connect(` |
| AD-1302's checker knows Ship's Records only | `src/probos/knowledge/claim_currency.py`: `class ClaimRef:` (path, revision), `if tier != "records"` |
| The table that #2325 extends | `src/probos/cognitive/journal.py`: `CREATE TABLE IF NOT EXISTS ward_room_reads`, no cycle id among its columns |
| What #2320 gives | its ending comment: a reply can name a post, a record or an event; "A thread's opening post cannot name a source" |

## 14. Absence Verified (2027-01-01)

Each search is over the tree of the header.

```
CLAIM: nothing says or records "complete up to" today
RUN:   Grep, src/probos, case ignored, pattern: complete up to|complete_up_to|newer post|posts arrived|arrived since|
       read_up_to|last reading
FOUND: three lines of proactive.py with _READ_UP_TO (BF-1174, the Ward Room's saved mode), one comment of
       attention_faculty.py
HOLDS: yes; the one record is the Ward Room's, and it is not kept after the think

CLAIM: no record of readings and no setter of a clock in the loop exists, and the new names are free there
RUN:   Grep, src/probos, pattern: source_readings|last_good|SourceReading|READINGS|set_vessel_clock
       Grep, src/probos/proactive.py, pattern: _read_at\b|\b_readings\b|_source_readings|_vessel_clock\b
FOUND: set_vessel_clock of the episodic memory and its double, and its one call; nothing in proactive.py
HOLDS: yes

CLAIM: no other code uses what S-1.6 takes away, or reads the key whose form it changes
RUN:   Grep, src/probos, pattern: context_ages|read_failed|_ages_on|_read_failures|item_age|age_label
       Grep, tests docs config scripts, pattern: context_ages|set_context_ages|sources_not_read|AD-1444
FOUND: in src: the imports in cognitive_agent.py (age_mark, not_read_lines) and proactive.py, the setting and its
       call; names of other things (read_failed of the records history, item age of the quartermaster). In tests: the
       setting's tests and AD-1444's file, none with note_not_read or the key
HOLDS: yes

CLAIM: a tool result carries no read time (slice B1)
RUN:   Grep, src/probos/tools/executor.py, pattern: retrieved_at|observed_at|as_of|fetched_at|read_at
FOUND: nothing
HOLDS: yes, for that file and these names

CLAIM: AD-1451 touches no file of C1
RUN:   grep over its contract, case ignored: proactive|finalize|context_ages|stasis-census|cognitive_agent.py
FOUND: a setting in its test, evidence rows and an absence row; no block for one of these files
HOLDS: yes; AD-1452's header and sections name two scripts, five declaration modules and the report

CLAIM: the number is free
RUN:   scripts/ad_ceiling.py; git log --all --oneline --grep=AD-1453
FOUND: CEILING AD-1452, NEXT AD-1453; no commit
HOLDS: yes
```

**Not verified:** I ran nothing, so each result above is a reading. That the real agent of `one_slot_agent` answers a second think with a second model call is read from its model double, and no existing case does it with ages on; if R2 fails there, look first at `llm.calls`. How often these reads fail on the vessel, and what the lines do to the crew, is not known, and no live data was read. That no vessel has the setting on is from the issue's comment.

**Existing names that hold one of the letter groups this contract avoids:** none is used.

## 15. Prior Art and Blind Spots

**Inside.** BF-1174 (a position moves after an answer), AD-1375 and BF-1018 (active time), AD-1438 (the counter and its rig), AD-1302 (the checker that A2b extends). `docs/research/agent-situation-awareness-architecture.md` was found by search and not read whole. `docs/research/reference-projects.md`: considered, deferred.

**Outside,** two searches. In OPC UA a value carries its own source time apart from the server's ([Part 4, 7.11.3](https://reference.opcfoundation.org/specs/OPC-10000-4/7.11.3)), and a failed poll must not leave a value that looks like a reading. **Adopted:** the failure is said, beside the time of the last good reading. Writing about agents and caches says that staleness is lost where the result is handed over ([tianpan.co](https://tianpan.co/blog/2026-04-28-tool-result-cache-stale-data-contract)). **Adopted:** the time is kept where the source is read. **Not taken:** a field on each good reading in the prompt; it is in the record. Both were read from search results only.

**Blind spots, and what was decided:**

- **A failure that the gather does not see.** A read that answers with too little and raises nothing counts as good. The event log's case is covered; considered, deferred for others, because none was found.
- **A partial read of the Ward Room.** What an earlier part gave stays in the prompt, with its ages, beside the line. The last reading without an error is then the last whole one.
- **A retry after an error of the model link** uses the context again, up to a few seconds later. Its ages are as of the gather, as in AD-1444.
- **A stop that no clock recorded** shows as time that the ship ran. `probos record-stasis` adds one.
- **An agent whose id is used again in one run** would inherit a last reading. The line would then name a reading of the same post; accepted.
- **A clock that was set back by less than the time since the last reading** gives an age that is too small, and nothing shows it: both times are wall-clock times. Accepted, as for the ages of items.
- **Two numbers on one line may confuse a weaker model.** They appear only where an age overlaps a recorded stop. Considered, for the live check.
