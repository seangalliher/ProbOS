# AD-1444: ages on Ward Room items, alerts and events in the review prompt, and a line for a source that could not be read

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31, after code-review round 1: an ISO time now passes the same check as a number (S-1, the case `iso-zero`, M3 and M4 restated, M41 new), and T-1's docstring names what is real and what is a stand-in.
**Status:** drafted by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2316 (part of the epic #2310). **This change does not end it:** it is slice A1; section 2.6 says what is left.
**Dependencies:** AD-1442 (#2336) and AD-1443 (#2320), whose merges must be in the base. **Read at:** commit `2576677ff71d2eebeba1674c0581af0a34524800`, tree `579fa5e4013c37754e9bed39697ceb6c08a070c0` (2026-12-31), the review candidate of AD-1443. It lacks AD-1441 slice 1, which `origin/main` has and which touches no path of C1. **The builder records the tree id of the base it finds first.** That base is allowed if every existing path of C1 is the same there as at the commit above and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1444, from `scripts/ad_ceiling.py` (ceiling AD-1443). An enhancement, so an AD.
**Kind:** one slice. One new source module, four changed source files, one hand-edited document, two generated documents, one new test file, two changed test files, one setting (off). **Size:** 17 edit blocks in `src/`, 4 in `docs/`, 2 in existing tests, 2 tracker blocks, 2 new files (one with 10 test functions, 27 cases).

Design: holds: the loop that gathers the items writes each age once from the item's own time, and both renderers print what one helper makes of it, so they cannot word it differently and print today's text when no age is there.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

A crew member's review prompt lists Ward Room items, bridge alerts and system events with no time beside them. A post of 20 seconds ago and one of four minutes ago read the same, and an alert has no limit on its age. The times exist: the gather keeps `created_at` on a Ward Room item and no renderer prints it, and it drops the time of an alert and of an event.

When one of these reads fails, the failure is logged at DEBUG and the prompt has no section for that source. The agent reads that as "nothing happened".

## 2. Decisions

### 2.1 Which prompts

**Both renderers belong to the same proactive think.** The chain's situation blocks (`_sensorium_situation_ward_room_activity`, `_sensorium_situation_recent_alerts`, `_sensorium_situation_recent_events`) go into the prompts of its analysis and its COMPOSE step. The single-call prompt (`_build_user_message`, the branch `proactive_think`) prints the same items when no chain runs. **Neither is the prompt that answers a Ward Room message:** `ward_room_router.py` builds that thread's text itself, from other data. It is not changed here (2.6).

### 2.2 What an age is

**Now minus the item's own time, in wall-clock time, written as `format_duration` writes a memory's age:** ` [4m 12s ago]`. The loop computes it right after the read and stores it on the item under `age`, the key a recalled memory uses. The renderers do not look at a clock.

| Item | Its own time |
|---|---|
| Ward Room thread or reply | `created_at`, seconds since the epoch. A thread shows the age of its opening post, not of its newest reply |
| Bridge alert | `BridgeAlert.timestamp`, seconds since the epoch, set when the alert is made |
| System event | the row's `timestamp`, a text: ISO 8601 with the offset `+00:00`, taken when `EventLog.log` is called |

**A time that cannot be used gives ` [age unknown]`,** never a number: missing, zero or less (as a number, or as an ISO time not later than the start of 1970 in UTC), not a finite number, a text that is no ISO time, a text without an offset (it would be read as this machine's local time), or more than one second later than now (a clock that was set back). `format_duration` alone would turn that last one into "0s".

**`substrate/vessel_clock.py` is not used.** The issue wants the wall-clock age shown and the active time measured for thresholds. A1 has no threshold. So a post from before a stasis shows an age that includes the stasis, which is the age the issue asks for.

**The age is as of the gather.** The think that follows takes time that the age does not include. Saying how long the thinking took belongs to A2 (the issue's item 8).

### 2.3 A source that could not be read

One line under that source's usual heading, in both prompts:

| Source | Line |
|---|---|
| Ward Room | `[The Ward Room could not be read in full just now. Posts may be missing here.]` |
| Bridge alerts | `[The bridge alerts could not be read just now. Alerts may be missing here.]` |
| System events | `[The system events could not be read just now. Events may be missing here.]` |

The Ward Room is up to three reads, and a later one can fail after an earlier one gave items. Those items stay, so its line says "in full". With `ward_room_read_positions: saved` a failure on the way leaves no items, and the line stands alone.

**The lines say only that a read failed.** They do not say up to when the picture is whole, and an empty section without a line does not say so either. That claim needs the read positions of #2312.

### 2.4 The setting

`proactive_cognitive.context_ages_enabled`, default False, strict. **Its place is `ProactiveCognitiveConfig`, in `config.py`,** beside `ward_room_read_positions`: it governs what the proactive loop gathers, of which the Ward Room is one source of three. That model has not moved to `config_models/`, and moving it is not this change.

One setting covers the ages and the lines, because both tell the agent how to read these sections. Startup passes it to the loop with a public setter, as BF-1174 does with its own. When it is off, the loop adds neither key to the context, `age_mark` gives an empty text and `not_read_lines` an empty list, so both renderers print today's text.

### 2.5 Rejected, each heavier than the issue needs

- **An age computed in each renderer:** two clocks and two places to word it; the drift that my consult named as the main risk.
- **A new duration format ("4 min ago"):** the prompt would show memories in one style and posts in another.
- **Active time beside the wall-clock age:** two numbers on every line, with no rule that uses the second.
- **A quality tag for a failed source:** slice B defines the five qualities; a line now would have to be reworded there.
- **An event time parsed by `event_log.py`'s own helper:** it is private and raises; three lines here give "unknown" instead.

### 2.6 What this slice leaves out, and why it is one slice

It fits one gate: 17 source blocks, no store, no route, no new model call. Left on the issue:

- **A2:** "complete up to" per source (after #2312), the check for newer posts before a reply, how long the thinking took, thresholds in active time.
- **B:** tool readings, the quality tags, the sent and seen rule.
- **Not claimed by either yet:** the text of the thread in the prompt that answers a Ward Room message.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-5, D-1, T-1 to T-3 and the two generated documents, subject `AD-1444: ages on Ward Room items, alerts and events in the review prompt (#2316)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2316.`

**Generated documents, after the blocks of C1:** `PY scripts/gen_config_reference.py`, `PY scripts/check_config_facade.py --update-baseline`. Expected: one new row in the reference; in the facade baseline one new field, the digests of `ProactiveCognitiveConfig` and `SystemConfig`, `field_definitions` 1948 to 1949, `canonical_dump_leaves` 1950 to 1951 and `canonical_dump_sha256`. Anything else in those diffs is a stop. The store baseline does not change: no table is added.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than those of T-2 and T-3, that needs a change to pass; an import cycle.

### S-1: new file `src/probos/cognitive/context_ages.py`

```python
"""AD-1444 (#2316): the age of each item in an agent's review context, and a line for a source that could not be read.

``ProactiveCognitiveLoop._gather_context`` puts Ward Room items, bridge alerts and system events into the context, and
two renderers of ``CognitiveAgent`` print them: the chain's situation blocks and the single-call review prompt. The loop
writes each age once, with ``add_ages``, and both renderers print what ``age_mark`` makes of it. An item without an age
and a context without a failed source are printed as they were before.

An age is wall-clock time as of the gather: how long ago the item was made, a stasis included. Neither an age nor the
line for a failed source says anything about how much of a source the agent has seen (#2312).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any, Final, Literal

from probos.utils import format_duration

ContextSource = Literal["ward_room", "alerts", "events"]

#: The key of an item's age; a recalled memory in the same context uses it too.
AGE_KEY: Final = "age"
#: The context key that lists the sources whose read failed.
NOT_READ_KEY: Final = "sources_not_read"
#: What an item says when its own time cannot be used.
AGE_UNKNOWN: Final = "age unknown"
#: How far past now an item's time may be and still count as now.
CLOCK_SLACK_SECONDS: Final = 1.0

#: The Ward Room is several reads, and what an earlier one gave stays when a later one fails.
NOT_READ_LINES: Final[Mapping[ContextSource, str]] = {
    "ward_room": "[The Ward Room could not be read in full just now. Posts may be missing here.]",
    "alerts": "[The bridge alerts could not be read just now. Alerts may be missing here.]",
    "events": "[The system events could not be read just now. Events may be missing here.]",
}


def _wall_seconds(value: object) -> float | None:
    """An item's time as seconds since the epoch, or None when it cannot be used.

    An event's time is ISO 8601 text. Text without an offset is refused, because it would be read as local time.
    A time read from text then passes the same check as a number.
    """
    if isinstance(value, str):
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            return None
        value = moment.timestamp() if moment.tzinfo is not None else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    seconds = float(value)
    return seconds if math.isfinite(seconds) and seconds > 0 else None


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


def age_mark(item: Mapping[str, Any]) -> str:
    """What a renderer prints for an item's age: `` [4m 12s ago]``, or nothing when the item carries none."""
    age = item.get(AGE_KEY)
    return f" [{age}]" if age else ""


def note_not_read(context: dict[str, Any], source: ContextSource) -> None:
    """Record in the context that the read of ``source`` failed."""
    context.setdefault(NOT_READ_KEY, []).append(source)


def not_read_lines(context_parts: Mapping[str, Any], source: ContextSource) -> list[str]:
    """The line a renderer prints under the heading of ``source``: one when its read failed, else none."""
    return [f"  {NOT_READ_LINES[source]}"] if source in context_parts.get(NOT_READ_KEY, ()) else []
```

### S-2: `src/probos/proactive.py` (6 blocks)

S-2.1 (base `:36`).

SEARCH:
```python
from probos.cognitive.ward_room_read_shadow import (  # AD-1438 (#2311)
```
REPLACE:
```python
from probos.cognitive.context_ages import add_ages, note_not_read  # AD-1444 (#2316)
from probos.cognitive.ward_room_read_shadow import (  # AD-1438 (#2311)
```

S-2.2 (base `:873-874`).

SEARCH:
```python
        """BF-1174: turn the read from the saved position on or off. Public setter (LoD)."""
        self._from_saved_position = enabled
```
REPLACE:
```python
        """BF-1174: turn the read from the saved position on or off. Public setter (LoD)."""
        self._from_saved_position = enabled

    #: AD-1444 (#2316): give each gathered item its age and note a source that could not be read; False adds neither.
    _context_ages: bool = False

    def set_context_ages(self, enabled: bool) -> None:
        """AD-1444: turn the ages and the lines for a failed source on or off. Public setter (LoD)."""
        self._context_ages = enabled
```

S-2.3 (base `:2491-2496`).

SEARCH:
```python
                            "source": a.source,
                        }
                        for a in alerts
                    ]
            except Exception:
                logger.debug("Bridge alerts fetch failed", exc_info=True)
```
REPLACE:
```python
                            "source": a.source,
                        }
                        for a in alerts
                    ]
                    if self._context_ages:  # AD-1444: the alerts' ages
                        add_ages(context["recent_alerts"], [a.timestamp for a in alerts], time.time())
            except Exception:
                logger.debug("Bridge alerts fetch failed", exc_info=True)
                if self._context_ages:  # AD-1444: the alerts were not read
                    note_not_read(context, "alerts")
```

S-2.4 (base `:2521-2526`).

SEARCH:
```python
                            "agent_type": e.get("agent_type", ""),
                        }
                        for e in events[:10]
                    ]
            except Exception:
                logger.debug("Event log query failed", exc_info=True)
```
REPLACE:
```python
                            "agent_type": e.get("agent_type", ""),
                        }
                        for e in events[:10]
                    ]
                    if self._context_ages:  # AD-1444: the events' ages
                        add_ages(context["recent_events"], [e.get("timestamp") for e in events[:10]], time.time())
            except Exception:
                logger.debug("Event log query failed", exc_info=True)
                if self._context_ages:  # AD-1444: the events were not read
                    note_not_read(context, "events")
```

S-2.5 (base `:2668`).

SEARCH:
```python
                logger.debug("Ward Room context fetch failed for %s", agent.id, exc_info=True)
```
REPLACE:
```python
                logger.debug("Ward Room context fetch failed for %s", agent.id, exc_info=True)
                if self._context_ages:  # AD-1444: the Ward Room was not read in full
                    note_not_read(context, "ward_room")
```

S-2.6 (base `:2674`): one place for the items of both ways to read the Ward Room.

SEARCH:
```python
                item["sequence_index"] = idx
```
REPLACE:
```python
                item["sequence_index"] = idx
            if self._context_ages:  # AD-1444: the posts' ages
                wr_items = context["ward_room_activity"]
                add_ages(wr_items, [item.get("created_at") for item in wr_items], time.time())
```

### S-3: `src/probos/cognitive/cognitive_agent.py` (9 blocks)

S-3.1 (base `:40`).

SEARCH:
```python
from probos.cognitive.cycle_cause import OUTCOME_ERROR, classify_cause, cycle_outcome, record_cycle_cause  # AD-1393 S1a
```
REPLACE:
```python
from probos.cognitive.context_ages import age_mark, not_read_lines  # AD-1444 (#2316)
from probos.cognitive.cycle_cause import OUTCOME_ERROR, classify_cause, cycle_outcome, record_cycle_cause  # AD-1393 S1a
```

S-3.2 (base `:10250-10253`, the chain).

SEARCH:
```python
        if not wr_activity and not wr_left_out:
            return None
        wr_lines = ["Recent Ward Room discussion:"]
```
REPLACE:
```python
        wr_failed = not_read_lines(context_parts, "ward_room")  # AD-1444 (#2316)
        if not wr_activity and not wr_left_out and not wr_failed:
            return None
        wr_lines = ["Recent Ward Room discussion:", *wr_failed]
```

S-3.3 (base `:10265`, the chain).

SEARCH:
```python
                f"  - {prefix}{ids}{score_str} {a.get('author', '?')}{channel}: "
```
REPLACE:
```python
                f"  - {prefix}{ids}{score_str}{age_mark(a)} {a.get('author', '?')}{channel}: "
```

S-3.4 (base `:10279-10286`, the chain).

SEARCH:
```python
        if not alerts:
            return None
        alert_lines = ["Recent bridge alerts:"]
        for a in alerts:
            alert_lines.append(
                f"  - [{a.get('severity', '?')}] {a.get('title', '?')} "
```
REPLACE:
```python
        alerts_failed = not_read_lines(context_parts, "alerts")  # AD-1444 (#2316)
        if not alerts and not alerts_failed:
            return None
        alert_lines = ["Recent bridge alerts:", *alerts_failed]
        for a in alerts:
            alert_lines.append(
                f"  - [{a.get('severity', '?')}]{age_mark(a)} {a.get('title', '?')} "
```

S-3.5 (base `:10292-10298`, the chain).

SEARCH:
```python
        if not events:
            return None
        event_lines = ["Recent system events:"]
        for e in events:
            event_lines.append(
                f"  - [{e.get('category', '?')}] {e.get('event', '?')}"
            )
```
REPLACE:
```python
        events_failed = not_read_lines(context_parts, "events")  # AD-1444 (#2316)
        if not events and not events_failed:
            return None
        event_lines = ["Recent system events:", *events_failed]
        for e in events:
            event_lines.append(f"  - [{e.get('category', '?')}]{age_mark(e)} {e.get('event', '?')}")
```

S-3.6 (base `:12005-12008`, the single call).

SEARCH:
```python
            if alerts:
                pt_parts.append("Recent bridge alerts:")
                for a in alerts:
                    pt_parts.append(f"  - [{a.get('severity', '?')}] {a.get('title', '?')} (from {a.get('source', '?')})")
```
REPLACE:
```python
            alerts_failed = not_read_lines(context_parts, "alerts")  # AD-1444 (#2316)
            if alerts or alerts_failed:
                pt_parts.append("Recent bridge alerts:")
                pt_parts.extend(alerts_failed)
                for a in alerts:
                    pt_parts.append(
                        f"  - [{a.get('severity', '?')}]{age_mark(a)} {a.get('title', '?')} (from {a.get('source', '?')})"
                    )
```

S-3.7 (base `:12013-12016`, the single call).

SEARCH:
```python
            if events:
                pt_parts.append("Recent system events:")
                for e in events:
                    pt_parts.append(f"  - [{e.get('category', '?')}] {e.get('event', '?')}")
```
REPLACE:
```python
            events_failed = not_read_lines(context_parts, "events")  # AD-1444 (#2316)
            if events or events_failed:
                pt_parts.append("Recent system events:")
                pt_parts.extend(events_failed)
                for e in events:
                    pt_parts.append(f"  - [{e.get('category', '?')}]{age_mark(e)} {e.get('event', '?')}")
```

S-3.8 (base `:12032-12033`, the single call).

SEARCH:
```python
            if wr_activity or wr_left_out:
                pt_parts.append("Recent Ward Room discussion in your department:")
```
REPLACE:
```python
            wr_failed = not_read_lines(context_parts, "ward_room")  # AD-1444 (#2316)
            if wr_activity or wr_left_out or wr_failed:
                pt_parts.append("Recent Ward Room discussion in your department:")
                pt_parts.extend(wr_failed)
```

S-3.9 (base `:12044`, the single call).

SEARCH:
```python
                    pt_parts.append(f"  - {prefix}{ids}{score_str} {a.get('author', '?')}: {a.get('body', '?')}")
```
REPLACE:
```python
                    pt_parts.append(
                        f"  - {prefix}{ids}{score_str}{age_mark(a)} {a.get('author', '?')}: {a.get('body', '?')}"
                    )
```

### S-4: `src/probos/config.py` (1 block)

Base `:3287-3289`, the end of `ward_room_read_positions`.

SEARCH:
```python
            "only after the think has answered."
        ),
    )
```
REPLACE:
```python
            "only after the think has answered."
        ),
    )
    context_ages_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1444: when on, each Ward Room item, bridge alert and system event in a crew member's proactive review "
            "prompt shows how long ago it was made, and a source whose read failed is named under its heading. It adds "
            "one short mark per item and no model call. Off: those sections are unchanged and a failed read leaves no "
            "trace in the prompt."
        ),
    )
```

### S-5: `src/probos/startup/finalize.py` (1 block)

Base `:4918`, before the loop starts.

SEARCH:
```python
        proactive_loop.set_read_from_saved_position(config.proactive_cognitive.ward_room_read_positions == "saved")
```
REPLACE:
```python
        proactive_loop.set_read_from_saved_position(config.proactive_cognitive.ward_room_read_positions == "saved")
        proactive_loop.set_context_ages(config.proactive_cognitive.context_ages_enabled)  # AD-1444 (#2316)
```

### D-1: `docs/development/config-profiles.yaml` (4 blocks, by hand)

D-1.1 (base `:15-17`).

SEARCH:
```yaml
  measured_at_commit: AD-1443 (issue 2320) adds ward_room.reply_source_enabled, off by default and
    armed nowhere, to the counts of AD-1440 (issue 2338); every other count is unchanged (that entry
    measured 469, 249, 220, 85 and 164)
```
REPLACE:
```yaml
  measured_at_commit: AD-1444 (issue 2316) adds proactive_cognitive.context_ages_enabled, off by
    default and armed nowhere, to the counts of AD-1443 (issue 2320); every other count is unchanged
    (that entry measured 470, 250, 220, 85 and 165)
```

D-1.2 (base `:21-22`).

SEARCH:
```yaml
  boolean_fields_reachable: 470
  default_false: 250
```
REPLACE:
```yaml
  boolean_fields_reachable: 471
  default_false: 251
```

D-1.3 (base `:25`).

SEARCH:
```yaml
  default_false_never_armed: 165
```
REPLACE:
```yaml
  default_false_never_armed: 166
```

D-1.4 (base `:176`, after the row of `proactive_cognitive.standing_interests_enabled`).

SEARCH:
```yaml
- path: protected_execution.enabled
```
REPLACE:
```yaml
- path: proactive_cognitive.context_ages_enabled
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it adds an age to each Ward Room item, alert
    and event of a proactive think's prompt, and whether the crew then repeats or misses less is a
    measurement on the running ship, which the Captain reads on issue 2316.
    tests/test_ad1444_context_ages.py shows that the sections are unchanged while it is off and that
    the ages and the line for a failed source reach both prompts while it is on.
  external_dependency: null
  requires:
  - proactive_cognitive.enabled
  conflicts_with: []
- path: protected_execution.enabled
```

### T-1: new file `tests/test_ad1444_context_ages.py`

```python
"""AD-1444 (#2316): the review prompt says how old each item is, and names a source that could not be read.

Real objects: WardRoomService, ProactiveCognitiveLoop, BridgeAlertService, EventLog and a CognitiveAgent. Not real: the
runtime and its ontology (small stand-ins), ``time.time`` (a controlled clock) and the agent's model (it records each
prompt), all from the rig of tests/test_ad1438_ward_room_read_shadow.py. A read that must fail is patched to raise, and
``_prompts`` empties the single call's own time header. Each item's time is written, not waited for, so nothing sleeps.
The loop's switch is set directly, so that on a tree without the change a case goes red on the prompt and not on a
missing method.
"""

from __future__ import annotations

import ast
import inspect
import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from probos.bridge_alerts import AlertSeverity, BridgeAlert, BridgeAlertService
from probos.cognitive.sub_tasks.analyze import _build_situation_review_prompt
from probos.config import ProactiveCognitiveConfig
from probos.proactive import ProactiveCognitiveLoop
from probos.startup.finalize import finalize_startup
from probos.substrate.event_log import EventLog
from tests.test_ad1438_ward_room_read_shadow import DEPARTMENT, Ship, one_slot_agent, open_ship
from tests.test_bf925_event_log_window import _write_at

NOW = 1_800_000_000.0
POST_AGE, ALERT_AGE, EVENT_AGE = 252.0, 65.0, 7200.0
MARKS = (" [4m 12s ago]", " [1m 5s ago]", " [2h 0m ago]")
NO_MARKS = ("", "", "")

# source: (the chain's heading, the single call's heading, the line for a failed read)
SOURCES = {
    "ward-room": (
        "Recent Ward Room discussion:", "Recent Ward Room discussion in your department:",
        "[The Ward Room could not be read in full just now. Posts may be missing here.]",
    ),
    "alerts": (
        "Recent bridge alerts:", "Recent bridge alerts:",
        "[The bridge alerts could not be read just now. Alerts may be missing here.]",
    ),
    "events": (
        "Recent system events:", "Recent system events:",
        "[The system events could not be read just now. Events may be missing here.]",
    ),
}


def _ages() -> ModuleType:
    """The module of this change, imported late so that a tree without it fails case by case."""
    from probos.cognitive import context_ages

    return context_ages


def _utc_text(at: float) -> str:
    return datetime.fromtimestamp(at, tz=timezone.utc).isoformat()


def _alerts(at: float) -> BridgeAlertService:
    """A real alert service that holds one alert made at ``at``."""
    service = BridgeAlertService()
    service._record(BridgeAlert(
        id="alert-1", severity=AlertSeverity.ADVISORY, source="trust_network", alert_type="trust_drop",
        title="Trust drop", detail="detail", department=None, dedup_key="trust:1", timestamp=at,
    ))
    return service


@asynccontextmanager
async def _stocked_ship(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, ages: bool,
) -> AsyncIterator[tuple[Ship, Any]]:
    """A ship with one post, one alert and one event of known ages, a real agent, and the agent's recording model."""
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        async with open_ship(tmp_path, monkeypatch, counting=False) as ship:
            made = await ship.thread(DEPARTMENT, "Relay")
            ship.clock.now = made.created_at + POST_AGE
            await _write_at(log, ship.clock.now - EVENT_AGE)
            ship.runtime.event_log = log
            ship.runtime.bridge_alerts = _alerts(ship.clock.now - ALERT_AGE)
            ship.loop._context_ages = ages
            ship.agent, llm = one_slot_agent()
            yield ship, llm
    finally:
        await log.stop()


async def _gather(ship: Ship) -> dict[str, Any]:
    return await ship.loop._gather_context(ship.agent, 0.9)


async def _prompts(ship: Ship, parts: dict[str, Any]) -> tuple[str, str]:
    """The chain's analysis prompt and the single-call prompt for one gathered context."""
    agent = ship.agent
    agent._build_temporal_context = lambda: ""  # that header reads the real clock
    observation = {
        "context": "", "_agent_type": "engineering_officer", "_agent_rank": None, "_skill_profile": None,
        **agent._build_situation_awareness(parts),
    }
    _system, chain = _build_situation_review_prompt(observation, [], "Scotty", "engineering")
    single = await agent._build_user_message({
        "intent": "proactive_think",
        "params": {"context_parts": parts, "trust_score": 0.7, "agency_level": "suggestive", "duty": None},
    })
    return chain, single


def _blocks(parts: dict[str, Any], marks: tuple[str, str, str]) -> tuple[list[str], list[str]]:
    """The three sections as the chain and as the single call print them; with ``NO_MARKS``, today's text."""
    post, alert, event = marks
    (item,) = parts["ward_room_activity"]
    line = f"  - [thread] thread:{item['thread_id'][:8]} post:{item['post_id'][:8]}{post} peer: {item['body']}"
    shared = [
        f"Recent bridge alerts:\n  - [advisory]{alert} Trust drop (from trust_network)",
        f"Recent system events:\n  - [test]{event} backdated",
    ]
    chain_heading, single_heading, _failed = SOURCES["ward-room"]
    return [f"{chain_heading}\n{line}", *shared], [f"{single_heading}\n{line}", *shared]


def _break(ship: Ship, monkeypatch: pytest.MonkeyPatch, source: str) -> None:
    """Make the read of one source raise."""
    broken = RuntimeError("database is locked")
    if source == "ward-room":
        monkeypatch.setattr(ship.ward_room, "list_channels", AsyncMock(side_effect=broken))
    elif source == "alerts":
        monkeypatch.setattr(ship.runtime.bridge_alerts, "get_recent_alerts", MagicMock(side_effect=broken))
    else:
        monkeypatch.setattr(ship.runtime.event_log, "query", AsyncMock(side_effect=broken))


@pytest.mark.parametrize(("ages", "saved"), [
    pytest.param(False, False, id="off"),
    pytest.param(True, False, id="on"),
    pytest.param(True, True, id="on-from-the-saved-position"),
])
async def test_the_gathered_ages_reach_both_prompts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ages: bool, saved: bool,
) -> None:
    """From the stored rows to the prompt that the model gets. Off, each section is exactly today's."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=ages) as (ship, llm):
        ship.loop._from_saved_position = saved
        parts = await _gather(ship)
        chain_blocks, single_blocks = _blocks(parts, MARKS if ages else NO_MARKS)
        chain, _single = await _prompts(ship, parts)
        for block in chain_blocks:
            assert block in chain
        await ship.think()
        ((asked, _snapshot),) = llm.calls
        for block in single_blocks:
            assert block in asked


async def test_on_adds_the_marks_and_nothing_else(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=False) as (ship, _llm):
        await _gather(ship)  # the first gather may note things in the agent's working memory
        before = await _prompts(ship, await _gather(ship))
        ship.loop._context_ages = True
        after = await _prompts(ship, await _gather(ship))
        assert after != before
        for mark in MARKS:
            after = (after[0].replace(mark, ""), after[1].replace(mark, ""))
        assert after == before


async def test_an_item_whose_time_is_not_known_says_so(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        ship.runtime.bridge_alerts = _alerts(0.0)
        for prompt in await _prompts(ship, await _gather(ship)):
            assert "  - [advisory] [age unknown] Trust drop (from trust_network)" in prompt


@pytest.mark.parametrize(("made_at", "expected"), [
    pytest.param(NOW - 252, "4m 12s ago", id="number"),
    pytest.param(_utc_text(NOW - 252), "4m 12s ago", id="iso-offset"),
    pytest.param(_utc_text(NOW - 252).replace("+00:00", "Z"), "4m 12s ago", id="iso-z"),
    pytest.param(NOW + 0.5, "0s ago", id="within-a-second"),
])
def test_an_age_is_now_minus_the_items_own_time(made_at: object, expected: str) -> None:
    assert _ages().item_age(made_at, NOW) == expected


@pytest.mark.parametrize("made_at", [
    pytest.param(None, id="missing"),
    pytest.param(0.0, id="zero"),
    pytest.param("1970-01-01T00:00:00+00:00", id="iso-zero"),
    pytest.param(math.nan, id="not-finite"),
    pytest.param("yesterday", id="not-a-time"),
    pytest.param(_utc_text(NOW - 864_000).replace("+00:00", ""), id="no-offset"),
    pytest.param(NOW + 2, id="later-than-now"),
    pytest.param(True, id="boolean"),
])
def test_a_time_that_cannot_be_used_gives_no_number(made_at: object) -> None:
    assert _ages().item_age(made_at, NOW) == "age unknown"


@pytest.mark.parametrize("source", list(SOURCES))
async def test_a_source_that_could_not_be_read_is_named_under_its_heading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str,
) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        _break(ship, monkeypatch, source)
        chain, single = await _prompts(ship, await _gather(ship))
        chain_heading, single_heading, line = SOURCES[source]
        assert f"{chain_heading}\n  {line}" in chain
        assert f"{single_heading}\n  {line}" in single
        assert (chain.count("could not be read"), single.count("could not be read")) == (1, 1)


@pytest.mark.parametrize("source", list(SOURCES))
async def test_off_a_failed_read_prints_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=False) as (ship, _llm):
        _break(ship, monkeypatch, source)
        chain, single = await _prompts(ship, await _gather(ship))
        chain_heading, single_heading, _line = SOURCES[source]
        assert chain_heading not in chain and single_heading not in single
        assert "could not be read" not in chain + single


@pytest.mark.parametrize(("saved", "kept"), [
    pytest.param(False, True, id="one-cooldown-back"),
    pytest.param(True, False, id="from-the-saved-position"),
])
async def test_a_ward_room_read_that_fails_half_way_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saved: bool, kept: bool,
) -> None:
    """The department is read and All Hands is not: what was read stays where the gather keeps it, beside the line."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        ship.loop._from_saved_position = saved
        await ship.thread("All Hands", "Notice")
        real = ship.ward_room.get_recent_activity

        async def half(channel_id: str, since: float, limit: int = 10) -> list[dict[str, Any]]:
            if channel_id == ship.channels["All Hands"].id:
                raise RuntimeError("database is locked")
            return await real(channel_id, since=since, limit=limit)

        monkeypatch.setattr(ship.ward_room, "get_recent_activity", half)
        chain_heading, single_heading, line = SOURCES["ward-room"]
        chain, single = await _prompts(ship, await _gather(ship))
        for prompt, heading in ((chain, chain_heading), (single, single_heading)):
            assert f"{heading}\n  {line}" in prompt
            assert (" [4m 13s ago] peer: " in prompt) is kept


def test_the_setting_is_off_and_takes_only_a_boolean() -> None:
    assert ProactiveCognitiveConfig().context_ages_enabled is False
    for value in (1, "yes", None):
        with pytest.raises(ValidationError):
            ProactiveCognitiveConfig(context_ages_enabled=value)


def test_startup_passes_the_setting_to_the_loop_before_it_starts() -> None:
    loop = ProactiveCognitiveLoop()
    assert loop._context_ages is False
    loop.set_context_ages(True)
    assert loop._context_ages is True
    calls = [node for node in ast.walk(ast.parse(inspect.getsource(finalize_startup))) if isinstance(node, ast.Call)]
    switch = [node for node in calls if getattr(node.func, "attr", None) == "set_context_ages"]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    assert len(switch) == 1 and switch[0].lineno < starts[0].lineno
    assert ast.unparse(switch[0].args[0]) == "config.proactive_cognitive.context_ages_enabled"
```

### T-2: `tests/test_ad1270e1_config_facade.py` (1 block)

Base `:1622`.

SEARCH:
```python
    assert counts["field_definitions"] == 1948  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1444 (#2316) adds ProactiveCognitiveConfig.context_ages_enabled (1948 -> 1949).
    assert counts["field_definitions"] == 1949  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1152_agentic_correlation.py` (1 block)

Base `:295`.

SEARCH:
```python
    # AD-1229's inert ward_room flag was added after this capture too.
```
REPLACE:
```python
    # AD-1444 (#2316) adds the switch for ages in the proactive prompt, off, after this capture.
    assert config["proactive_cognitive"].pop("context_ages_enabled") is False
    # AD-1229's inert ward_room flag was added after this capture too.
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

**AD-1444 (YYYY-MM-DD), #2316 -- the review prompt can say how old each item is, and that a source could not be read.** Slice A1; #2316 stays open.
- **Why.** Ward Room items, alerts and events reached a crew member's prompt without a time, and a failed read looked like a quiet ship.
- **Change.** Each item shows its age ("4m 12s ago"), computed by code from the item's own time when the context is gathered. A source whose read failed is named under its heading. Both forms of the proactive prompt use one helper, `cognitive/context_ages.py`.
- **Setting.** `proactive_cognitive.context_ages_enabled`, off by default; off, those sections are unchanged.
- **Limits.** Wall-clock age, as of the gather. It does not say how much of a source was seen. The prompt that answers a Ward Room message is not changed.
- **Left on the issue.** "Complete up to" and the check before a reply (A2); tool readings, qualities, sent and seen (B).
- **Shown by.** `tests/test_ad1444_context_ages.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1444 -- an age is written once, where the item is gathered, and a failed read is said (YYYY-MM-DD, #2316)

**Decision.** The proactive loop writes an item's age when it gathers the item, as now minus the item's own time in wall-clock time. The renderers print it and look at no clock. A time that cannot be used gives "age unknown", never a number.

**A failed read is said, a whole picture is not claimed.** The prompt names a source whose read failed. It does not say up to when a source is complete, because that needs the read positions of #2312.

**Wall-clock time is shown; active time is for thresholds,** and this slice has none, so the vessel clock is not used.

**Rejected.** An age computed in each renderer; a second format for durations; active time beside the age.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1444_context_ages.py -n 0 -q -rf` | 23 failed, 4 passed (section 5) |
| R2 | C1 | the same | 27 passed |
| R3 | C1 | the two files of T-2 and T-3, `tests/test_ad1185_config_profiles.py` and `tests/test_config_reference_current.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false` (section 7).

**What each red case of R1 fails on first** (a reading, to be compared with the run; 12 + 9 + 2 = 23):

- **`ImportError`, no name `context_ages` in `probos.cognitive`, 12 cases:** `test_an_age_is_now_minus_the_items_own_time` (4) and `test_a_time_that_cannot_be_used_gives_no_number` (8). These show that the module is missing; the mutants show that its rules are held.
- **`AssertionError`, 9 cases:** `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_on_adds_the_marks_and_nothing_else`, `test_an_item_whose_time_is_not_known_says_so`, `test_a_source_that_could_not_be_read_is_named_under_its_heading` (3), `test_a_ward_room_read_that_fails_half_way_says_so` (2). The prompt lacks the age or the line.
- **`AttributeError`, 2 cases:** `test_the_setting_is_off_and_takes_only_a_boolean` (no `context_ages_enabled`) and `test_startup_passes_the_setting_to_the_loop_before_it_starts` (no `_context_ages`).

A first failure other than the one named here, or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | Issue line |
|---|---|---|---|
| `test_the_gathered_ages_reach_both_prompts` (`off`) | 1 | green | 6 |
| the same (`on`, `on-from-the-saved-position`) | 2 | **red** | 1 |
| `test_on_adds_the_marks_and_nothing_else` | 1 | **red** | 6 |
| `test_an_item_whose_time_is_not_known_says_so` | 1 | **red** | 1 |
| `test_an_age_is_now_minus_the_items_own_time` (`number`, `iso-offset`, `iso-z`, `within-a-second`) | 4 | **red** | 1 |
| `test_a_time_that_cannot_be_used_gives_no_number` (`missing`, `zero`, `iso-zero`, `not-finite`, `not-a-time`, `no-offset`, `later-than-now`, `boolean`) | 8 | **red** | 1 |
| `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`ward-room`, `alerts`, `events`) | 3 | **red** | the failed read |
| `test_off_a_failed_read_prints_nothing` (the same three) | 3 | green | 6 |
| `test_a_ward_room_read_that_fails_half_way_says_so` (`one-cooldown-back`, `from-the-saved-position`) | 2 | **red** | the failed read |
| `test_the_setting_is_off_and_takes_only_a_boolean` | 1 | **red** | 6 |
| `test_startup_passes_the_setting_to_the_loop_before_it_starts` | 1 | **red** | 6 |

Ten functions, 27 cases: 23 red and 4 green on the base. The four green ones pin the sections as they are today, in both renderers.

**The clock stands still.** `open_ship` replaces `time.time` with a clock that moves only when a test moves it, and it moves by whole seconds. The alert gets its time as an argument and the event's row is inserted with one, because neither of them reads that clock. The single-call prompt's own time header reads the real clock, so `_prompts` empties it where two prompts are compared.

**The chain crosses in one test.** `test_the_gathered_ages_reach_both_prompts` goes from the stored post, the alert service and the event row through the loop's gather to the request that the agent's model receives, and for the chain to the analysis prompt. COMPOSE takes the same rendered text from the same observation keys; no case drives it.

**Startup is held by two halves:** the setter, and a reading of `finalize_startup`'s source for the call, its argument and its place before the start, as BF-1174's test does. No case starts a whole ship.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert: that run proves nothing, and the mutant is not counted as killed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/context_ages.py` | `return f"{format_duration(now - seconds)} ago"` | `return f"{format_duration(seconds)} ago"` | `test_an_age_is_now_minus_the_items_own_time`, `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_on_adds_the_marks_and_nothing_else`, `test_a_ward_room_read_that_fails_half_way_says_so` (`one-cooldown-back`) |
| M2 | `src/probos/cognitive/context_ages.py` | `if seconds is None or seconds - now > CLOCK_SLACK_SECONDS:` | `if seconds is None:` | `test_a_time_that_cannot_be_used_gives_no_number` (`later-than-now`) |
| M3 | `src/probos/cognitive/context_ages.py` | `value = moment.timestamp() if moment.tzinfo is not None else None` | `value = moment.timestamp()` | `test_a_time_that_cannot_be_used_gives_no_number` (`no-offset`) |
| M4 | `src/probos/cognitive/context_ages.py` | `return seconds if math.isfinite(seconds) and seconds > 0 else None` | `return seconds` | `test_a_time_that_cannot_be_used_gives_no_number` (`zero`, `iso-zero`, `not-finite`), `test_an_item_whose_time_is_not_known_says_so` |
| M5 | `src/probos/cognitive/context_ages.py` | `if isinstance(value, bool) or not isinstance(value, (int, float)):` | `if not isinstance(value, (int, float)):` | `test_a_time_that_cannot_be_used_gives_no_number` (`boolean`) |
| M6 | `src/probos/cognitive/context_ages.py` | `return f" [{age}]" if age else ""` | `return ""` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_on_adds_the_marks_and_nothing_else`, `test_an_item_whose_time_is_not_known_says_so`, `test_a_ward_room_read_that_fails_half_way_says_so` (`one-cooldown-back`) |
| M7 | `src/probos/cognitive/context_ages.py` | `return [f"  {NOT_READ_LINES[source]}"] if source in context_parts.get(NOT_READ_KEY, ()) else []` | `return []` | `test_a_source_that_could_not_be_read_is_named_under_its_heading`, `test_a_ward_room_read_that_fails_half_way_says_so` |
| M8 | `src/probos/proactive.py` | `add_ages(context["recent_alerts"], [a.timestamp for a in alerts], time.time())` | `pass` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_an_item_whose_time_is_not_known_says_so` |
| M9 | `src/probos/proactive.py` | `add_ages(context["recent_events"], [e.get("timestamp") for e in events[:10]], time.time())` | `pass` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`) |
| M10 | `src/probos/proactive.py` | `add_ages(wr_items, [item.get("created_at") for item in wr_items], time.time())` | `pass` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_a_ward_room_read_that_fails_half_way_says_so` (`one-cooldown-back`) |
| M11 | `src/probos/proactive.py` | `note_not_read(context, "alerts")` | `pass` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`alerts`) |
| M12 | `src/probos/proactive.py` | `note_not_read(context, "events")` | `pass` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`events`) |
| M13 | `src/probos/proactive.py` | `note_not_read(context, "ward_room")` | `pass` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`ward-room`), `test_a_ward_room_read_that_fails_half_way_says_so` |
| M14 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1444: the alerts' ages` | `if True:` | `test_the_gathered_ages_reach_both_prompts` (`off`), `test_on_adds_the_marks_and_nothing_else` |
| M15 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1444: the events' ages` | `if True:` | `test_the_gathered_ages_reach_both_prompts` (`off`), `test_on_adds_the_marks_and_nothing_else` |
| M16 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1444: the posts' ages` | `if True:` | `test_the_gathered_ages_reach_both_prompts` (`off`), `test_on_adds_the_marks_and_nothing_else` |
| M17 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1444: the alerts were not read` | `if True:` | `test_off_a_failed_read_prints_nothing` (`alerts`) |
| M18 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1444: the events were not read` | `if True:` | `test_off_a_failed_read_prints_nothing` (`events`) |
| M19 | `src/probos/proactive.py` | `if self._context_ages:  # AD-1444: the Ward Room was not read in full` | `if True:` | `test_off_a_failed_read_prints_nothing` (`ward-room`) |
| M20 | `src/probos/cognitive/cognitive_agent.py` | `if not wr_activity and not wr_left_out and not wr_failed:` | `if not wr_activity and not wr_left_out:` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`ward-room`), `test_a_ward_room_read_that_fails_half_way_says_so` (`from-the-saved-position`) |
| M21 | `src/probos/cognitive/cognitive_agent.py` | `if not alerts and not alerts_failed:` | `if not alerts:` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`alerts`) |
| M22 | `src/probos/cognitive/cognitive_agent.py` | `if not events and not events_failed:` | `if not events:` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`events`) |
| M23 | `src/probos/cognitive/cognitive_agent.py` | `if wr_activity or wr_left_out or wr_failed:` | `if wr_activity or wr_left_out:` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`ward-room`), `test_a_ward_room_read_that_fails_half_way_says_so` (`from-the-saved-position`) |
| M24 | `src/probos/cognitive/cognitive_agent.py` | `if alerts or alerts_failed:` | `if alerts:` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`alerts`) |
| M25 | `src/probos/cognitive/cognitive_agent.py` | `if events or events_failed:` | `if events:` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`events`) |
| M26 | `src/probos/cognitive/cognitive_agent.py` | `{score_str}{age_mark(a)} {a.get('author', '?')}{channel}: "` | `{score_str} {a.get('author', '?')}{channel}: "` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_a_ward_room_read_that_fails_half_way_says_so` (`one-cooldown-back`) |
| M27 | `src/probos/cognitive/cognitive_agent.py` | `f"  - [{a.get('severity', '?')}]{age_mark(a)} {a.get('title', '?')} "` | `f"  - [{a.get('severity', '?')}] {a.get('title', '?')} "` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_an_item_whose_time_is_not_known_says_so` |
| M28 | `src/probos/cognitive/cognitive_agent.py` | `event_lines.append(f"  - [{e.get('category', '?')}]{age_mark(e)} {e.get('event', '?')}")` | `event_lines.append(f"  - [{e.get('category', '?')}] {e.get('event', '?')}")` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`) |
| M29 | `src/probos/cognitive/cognitive_agent.py` | `{score_str}{age_mark(a)} {a.get('author', '?')}: {a.get('body', '?')}"` | `{score_str} {a.get('author', '?')}: {a.get('body', '?')}"` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_a_ward_room_read_that_fails_half_way_says_so` (`one-cooldown-back`) |
| M30 | `src/probos/cognitive/cognitive_agent.py` | `f"  - [{a.get('severity', '?')}]{age_mark(a)} {a.get('title', '?')} (from {a.get('source', '?')})"` | `f"  - [{a.get('severity', '?')}] {a.get('title', '?')} (from {a.get('source', '?')})"` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`), `test_an_item_whose_time_is_not_known_says_so` |
| M31 | `src/probos/cognitive/cognitive_agent.py` | `pt_parts.append(f"  - [{e.get('category', '?')}]{age_mark(e)} {e.get('event', '?')}")` | `pt_parts.append(f"  - [{e.get('category', '?')}] {e.get('event', '?')}")` | `test_the_gathered_ages_reach_both_prompts` (`on`, `on-from-the-saved-position`) |
| M32 | `src/probos/cognitive/cognitive_agent.py` | `wr_lines = ["Recent Ward Room discussion:", *wr_failed]` | `wr_lines = ["Recent Ward Room discussion:"]` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`ward-room`), `test_a_ward_room_read_that_fails_half_way_says_so` |
| M33 | `src/probos/cognitive/cognitive_agent.py` | `alert_lines = ["Recent bridge alerts:", *alerts_failed]` | `alert_lines = ["Recent bridge alerts:"]` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`alerts`) |
| M34 | `src/probos/cognitive/cognitive_agent.py` | `event_lines = ["Recent system events:", *events_failed]` | `event_lines = ["Recent system events:"]` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`events`) |
| M35 | `src/probos/cognitive/cognitive_agent.py` | `pt_parts.extend(wr_failed)` | `pass` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`ward-room`), `test_a_ward_room_read_that_fails_half_way_says_so` |
| M36 | `src/probos/cognitive/cognitive_agent.py` | `pt_parts.extend(alerts_failed)` | `pass` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`alerts`) |
| M37 | `src/probos/cognitive/cognitive_agent.py` | `pt_parts.extend(events_failed)` | `pass` | `test_a_source_that_could_not_be_read_is_named_under_its_heading` (`events`) |
| M38 | `src/probos/startup/finalize.py` | `proactive_loop.set_context_ages(config.proactive_cognitive.context_ages_enabled)` | `proactive_loop.set_context_ages(False)` | `test_startup_passes_the_setting_to_the_loop_before_it_starts` |
| M39 | `src/probos/proactive.py` | `self._context_ages = enabled` | `self._context_ages = False` | `test_startup_passes_the_setting_to_the_loop_before_it_starts` |
| M40 | `src/probos/proactive.py` | `_context_ages: bool = False` | `_context_ages: bool = True` | `test_startup_passes_the_setting_to_the_loop_before_it_starts` |
| M41 | `src/probos/cognitive/context_ages.py` | `value = moment.timestamp()` | `return moment.timestamp()` | `test_a_time_that_cannot_be_used_gives_no_number` (`iso-zero`) |
| control | `src/probos/cognitive/context_ages.py` | `#: What an item says when its own time cannot be used.` | `#: What an item says when its time cannot be used.` | `none` |

Forty-one mutants and the control. M3 and M41 change the same line of the helper: M41's Old text is the start of that line, stands once too, and its rest stays. The setting's default and its strictness have no mutant, because `default=False,` and `strict=True,` do not stand once in `config.py`; `test_the_setting_is_off_and_takes_only_a_boolean` holds both. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the five source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command. **`PROBOS_NATS_ENABLED` is unset or `false` for every command of sections 4 and 7:** `tests/conftest.py` keeps a value that it finds, and some files of these groups start a whole ship.

| Group | Files |
|---|---|
| G1 the change and the gather | `test_ad1444_context_ages`, `test_proactive`, `test_bf1174_saved_read_position`, `test_ad1438_ward_room_read_shadow`, `test_ad577_temporal_sequence`, `test_ad576_llm_unavailability`, `test_ad630_leadership_feedback`, `test_ad635f_clinical_proactive_context`, `test_bf1020_s1_cut_notices`, `test_bf1020_s2_whole_post_lookup`, `test_bf198_router_proactive_dedup`, `test_bf034_cold_start`, `test_ad1195_durable_event_seam`, `test_ad1228_standing_interest_e2e` |
| G2 the setting | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers`, `test_ad1228_standing_interest_store` |
| G3 the two renderers | `test_ad644_phase3_situation_awareness`, `test_ad645_composition_briefs`, `test_ad645_phase3_metacognitive`, `test_ad666_sensorium`, `test_ad723_sensorium_dispatch`, `test_ad723a_1_consumer_migration`, `test_cognitive_agent`, `test_temporal_context`, `test_provenance_boundary`, `test_ad1357_context_manifest`, `test_ad657_trace_exemplars`, `test_cognitive_skill_596b`, `test_bf1020_s3_episode_sources`, `test_bf922_output_grounding` |
| G4 the tests that read the changed files as text or as a tree | `test_bf925_event_log_window`, `test_ad1302_s1_claim_currency`, `test_ad1427_s2b3_episode_citations`, `test_ad1427_s2a_divergence_conflicts`, `test_ad1346_admission_service`, `test_bf791_bf792_bypass_egress`, `test_ad1343_stop_seam_inventory`, `test_ad1270_boot_camp_orientation`, `test_ad590_composite_score_floor`, `test_ad591_quality_aware_budget`, `test_ad614_dm_conversation_termination`, `test_bf164_stale_unread_dm`, `test_bf257_dm_receive_rate_limiter` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1346_admission_file_write_census`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad680_public_runtime_api`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_store_family_census` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/`.** (1) By name: `_gather_context`, `ward_room_activity`, `recent_alerts`, `recent_events`, `_build_situation_awareness`, `_build_user_message`, `_sensorium_situation`, `SENSORIUM_REGISTRY`, the three headings, `ProactiveCognitiveConfig`, `ward_room_read_positions`, `standing_interests_enabled`. (2) By path: `proactive.py`, `cognitive_agent.py`, `finalize.py`, and `getsource(` of their classes. The search ran in the drafting worktree, which is older than the tip; the tests that differ between the two were listed with `git diff --stat`.

**What it does not cover.** The groups are a choice, not the full set: 87 files name one of the renderers or an event or alert list, and many use `_build_user_message` for another intent. The broad gate runs them all.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_config_reference.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`; `gen_ad_ledger.py --check` (C2). If another generated document is out of date, stop and report which. The settings snapshot of the UI's end-to-end tests is left alone, as in AD-1440.

**Reviewer's checklist (properties to verify).** (a) Off, the loop adds neither `age` nor `sources_not_read`, and both renderers then print today's text. (b) Each age is computed from the item's own time, in the same order as the items. (c) A time that cannot be used gives "age unknown" and never a number. (d) A failed read leaves its line in both prompts, and no line when it did not fail. (e) No text, on or off, says that a source is complete or that the agent is up to date. (f) Nothing in either renderer reads a clock for these items. (g) No text says that the prompt that answers a Ward Room message has ages.

## 8. Pull request paragraph

> **The review prompt can say how old each item is, and that a source could not be read.** Ward Room items, bridge alerts and system events in a crew member's proactive think each show an age, such as `[4m 12s ago]`, computed by code from the item's own time. An item whose time cannot be used says `[age unknown]`. When the read of one of the three sources fails, a line under its heading says so; until now that looked like a quiet ship.
>
> The loop writes the age once, and both forms of the prompt (the chain's and the single call's) print it through one helper. `proactive_cognitive.context_ages_enabled` turns it on. It is off by default, and those sections are then byte-identical.
>
> The ages are wall-clock time as of the gather. Nothing here says how much of a source an agent has seen: that waits for #2312. "Complete up to", the check before a reply, tool readings and the quality tags are not in this change, so the issue stays open.
>
> Two existing tests gain the new setting.
>
> AD-1444. Refs #2316.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **Slice A1 is in. This issue stays open for A2 and B.**
>
> - **"Every item in the review prompt carries an age": met for Ward Room items, bridge alerts and system events, when the setting is on.** Recalled memories had ages before. An item whose time cannot be used says "age unknown". Tool readings are left.
> - **"Each change is behind a flag and byte-identical when off": met for this slice.** Off, the three sections are the same text as before in both forms of the prompt.
> - **Added, not among the acceptance lines:** a source whose read failed is named under its heading.
> - **Not met, and not claimed:** "complete up to" per source, the read time of a tool reading and its second read before an action, the five qualities, and the measured fall in replies that repeat or miss a newer post.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Limits.** The age is wall-clock time, a stasis included, and it is as of the moment the context was gathered, not of the reply. A line appears only when a read raised an error: an event log or Ward Room store that is not open answers with an empty list and still looks quiet, and so does an agent without a department, for which the Ward Room is not read. The prompt that answers a Ward Room message shows no ages. The failed read itself is still logged at DEBUG.
>
> **Next, A2:** "complete up to" after #2312, and the check for newer posts before a reply. **Then B:** tool readings, qualities, sent and seen.
>
> **For the Captain: one setting, not urgent.** `proactive_cognitive.context_ages_enabled: true` in `config/system.yaml`, then a restart, turns the ages and the lines on. It adds one short mark to each item, and its cost and its effect on the crew are not measured yet.

The orchestrator then writes the remaining slices (A2, B) at the top of #2316 and leaves the issue open.

## 10. Acceptance criteria

- [ ] **Issue line 1, for three kinds of item:** each Ward Room item, alert and event in the review prompt carries an age (T-1: `test_the_gathered_ages_reach_both_prompts`, `test_an_item_whose_time_is_not_known_says_so`, `test_an_age_is_now_minus_the_items_own_time`, `test_a_time_that_cannot_be_used_gives_no_number`).
- [ ] **Issue line 6, for this slice:** behind a setting, and unchanged when off (T-1: `test_the_gathered_ages_reach_both_prompts` (`off`), `test_off_a_failed_read_prints_nothing`, `test_on_adds_the_marks_and_nothing_else`, `test_the_setting_is_off_and_takes_only_a_boolean`, `test_startup_passes_the_setting_to_the_loop_before_it_starts`).
- [ ] A failed read is said in both prompts (T-1: `test_a_source_that_could_not_be_read_is_named_under_its_heading`, `test_a_ward_room_read_that_fails_half_way_says_so`).
- [ ] **Issue lines 2, 3, 4 and 5 are not met by this slice** ("complete up to"; tool readings; the qualities; the measured fall), and no text says they are.
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows twelve paths: this contract, five under `src/`, three under `docs/`, three under `tests/`. `config/system.yaml` is not among them.
- [ ] The two generated documents changed as section 3 says and in nothing else.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2316 stays open, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 25 SEARCH/REPLACE blocks: 17 in `src/` (S-2 six, S-3 nine, S-4 one, S-5 one), 4 in `docs/` (D-1), 2 in `tests/` (T-2, T-3, one each) and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-1, T-1). Paths: twelve in C1, four in C2, sixteen in all. Generated files in C1: two (`docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`). Date placeholders 2 in the tracker blocks. T-1 10 functions, 27 cases (23 red, 4 green on the base); mutants 41 (M1 to M41; every anchor is one line), control 1, slow 0. Focused groups 6 (G1 to G6).

**Batching:** it stands alone, one gate and one pull request, after the merges of AD-1442 and AD-1443.

## 11. What this does not change

What the gather reads, how many items it takes and in which order; the read positions (BF-1174) and their counter (AD-1438); the prompt that answers a Ward Room message and the direct-message prompt; the ages of memories; the log level of a failed read; the vessel clock; tools; trust; the screens; `config/system.yaml`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `2576677ff71d2eebeba1674c0581af0a34524800`, tree `579fa5e4013c37754e9bed39697ceb6c08a070c0`)

The changed files and the tests of T-2 and T-3 were read with `git show` at the tip. A search over all of `src/probos` or `tests` ran in the older worktree; `git diff --stat` between the two commits listed what differs.

| Claim | Evidence (file: search string) |
|---|---|
| The gather drops the time of an alert and of an event | `proactive.py`: `context["recent_alerts"] = [` (severity, title, source), `context["recent_events"] = [` (category, event, agent_type) |
| It keeps a Ward Room item's time on each of its ways to read | `proactive.py`: `"created_at": a.get("created_at", 0.0)`, `"created_at": item.get("created_at", 0.0)` twice, `"created_at": item["created_at"]` in `_gather_unread_ward_room` |
| All Ward Room items pass one place after the reads | `proactive.py`: `item["sequence_index"] = idx` |
| A failed read is logged at DEBUG and leaves no trace in the context | `proactive.py`: `Bridge alerts fetch failed`, `Event log query failed`, `Ward Room context fetch failed for %s` |
| A saved-position read gives its items only at its end | `proactive.py`: `if activity:` after the loop over `channels` in `_gather_unread_ward_room` |
| An alert's time is wall-clock time | `bridge_alerts.py`: `timestamp: float = field(default_factory=time.time)`; no producer passes one (`grep -n "timestamp="`) |
| An event's time is ISO text with an offset | `substrate/event_log.py`: `now = datetime.now(timezone.utc).isoformat()`, `"timestamp": now,`; the column `timestamp       TEXT    NOT NULL` |
| `query` returns that text, the newest row first | `substrate/event_log.py`: `ORDER BY id DESC LIMIT ?`, `"timestamp": row[1],` |
| A Ward Room item's `created_at` is the row's own time | `ward_room/threads.py`: `async def get_recent_activity`, `"created_at": row[4],`, `"created_at": row[3],` |
| The chain's renderer, and that it reads only the context | `cognitive/cognitive_agent.py`: `def _build_situation_awareness`, `obs = {"_context_parts": context_parts}` |
| The single-call renderer is the proactive think's | `cognitive/cognitive_agent.py`: `if intent_name == "proactive_think":`, `Recent Ward Room discussion in your department:` |
| The chain's blocks reach the analysis and COMPOSE | `cognitive/sub_tasks/analyze.py`: `_wr_activity = context.get("_ward_room_activity", "")`; `cognitive/sub_tasks/compose.py`: `_ward_room = context.get("_ward_room_activity", "")` |
| The prompt that answers a Ward Room message has its own text | `ward_room_router.py`: `thread_context = f"Thread: {title}\n{body}"` |
| A memory's age: the helper, the key, the wording | `utils/__init__.py`: `def format_duration`; `proactive.py`: `mem["age"] = format_duration(`; `cognitive/cognitive_agent.py`: `if mem.get("age"):` |
| The vessel clock maps wall time to active time | `substrate/vessel_clock.py`: `to_active(t) = t - (recorded stasis before t)` |
| The setting's model and BF-1174's way to pass one | `config.py`: `class ProactiveCognitiveConfig(BaseModel):`; `startup/finalize.py`: `proactive_loop.set_read_from_saved_position(` |
| The counts of the facade and the profiles | `config-facade-baseline.yaml:50-51` (1950, 1948); `config-profiles.yaml:21-25` (470, 250, 220, 85, 165) |
| The loop's class is over the size limits already and is recorded as such | `architecture-baseline.yaml`: `key: probos.proactive::ProactiveCognitiveLoop` |
| The test ship: its stand-in runtime and ontology, its clock, and a real agent with a recording model | `tests/test_ad1438_ward_room_read_shadow.py`: `self.runtime = SimpleNamespace(`, `ontology=SimpleNamespace(`, `monkeypatch.setattr(time, "time", clock)`, `async def open_ship`, `def one_slot_agent`; `tests/test_bf925_event_log_window.py`: `async def _write_at` |
| Each SEARCH stands once at the tip | `git show` of each file, with `grep -n -F` for its telling line |
| What overlaps with AD-1443 | `git diff --stat 0371e38c3b420b9159c355b501cd9d1cb71eeb43` to the tip: `proactive.py` (other places: the import of `origins` and the reply extractor), `config-profiles.yaml`, the two generated documents, the tests of T-2 and T-3, the trackers and the ledger pair |
| What overlaps with AD-1442 | `git diff --stat d18492278 0371e38c3b420b9159c355b501cd9d1cb71eeb43`: `startup/finalize.py` (another place), the same documents and tests, the trackers and the ledger pair |

## 14. Absence Verified (2026-12-31)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Neither renderer prints an item's time | both functions read whole at the tip (`:10246-10299`, `:12003-12045`) | no `created_at`, `timestamp` or `age` in them | yes |
| No alert or event in the context carries a time or an age | `git show` of `proactive.py`, `grep -n -E "format_duration\|recent_alerts\|recent_events"` | `format_duration` on memories, on the agent's own posts and on the left-out notice only | yes |
| Nothing says "complete up to", and no failed-source line exists | search in `src/probos` for `complete up to`, `complete_up_to`, `could not be read just now`, `sources_not_read` | three tool texts about their own store, none in a prompt section | yes |
| No other code reads these three context keys to render them | search in `src/probos` for `ward_room_activity`, `recent_alerts`, `recent_events` | the two renderers, the loop itself (the counter, an episode's source time), and names that belong to working memory and the trust network | yes |
| No test makes a loop double that startup would call | search in `tests` for `set_read_from_saved_position` | `test_bf1174_saved_read_position.py` only | yes; such a double would lack BF-1174's setter too |
| No test pins the whole `proactive_cognitive` section, beside T-3's | search in `tests` for `yeoman_digest_window_seconds` and `proactive_cognitive.model_dump` | no hit | yes |
| The module and the number are free | `git show <tip>:src/probos/cognitive/context_ages.py`; `git log --all --oneline --grep=AD-1444` | no such path; no hit | yes |

**Not verified:** I ran nothing, so every result above is a reading. That `one_slot_agent`'s think takes the single-call path is read from BF-1174's test, which finds a post's title in its one model call. I read no live data: how often these reads fail, and what the marks cost in tokens, is not known.

**Existing names that hold one of the letter groups this contract avoids:** the local variable `prefix` of both renderers (S-3.3, S-3.9).

## 15. Prior Art and Blind Spots

Two outside searches. TicToc ([arXiv 2510.23853](https://arxiv.org/abs/2510.23853v2)) gives agents timestamps and finds that no model matches people's sense of when to look again more than 65 percent of the time, and that models seldom reason about time at all. **Adopted:** code does the subtraction. **Not taken from it:** that ages do better than timestamps; the paper tests timestamps, and our effect is to be measured. A proposal for a [validity layer over context](https://towardsdatascience.com/context-windows-dont-know-whats-still-true-i-built-a-validity-layer-that-does/) keeps "unknown" as a state of its own (read from the search result only). **Adopted:** "age unknown" is not a number and not left out. From inside: AD-502 (ages on memories), BF-1018 (active time), BF-1174 (the left-out notice, which already gives an age). `docs/research/reference-projects.md` was not examined; considered, deferred.

- **An empty list is not a failed read.** `EventLog.query` and `get_recent_activity` answer `[]` when their database is not open. The prompt then has no section and no line. Telling "not open" from "nothing" is a change to those stores; considered, deferred.
- **Alerts live in memory.** After a restart the list is empty, and nothing says that it was cut.
- **A retry reuses the context.** After an error of the model link the loop asks again with the same ages, up to two seconds plus the failed calls later.
- **A thread's age is that of its opening post.** A long thread that is busy now shows as old on its own line; its replies carry their own ages.
- **A post could contain the text of a mark.** The code's mark stands before the author, and a post's text after it.
- **The operator still sees a failed read only at DEBUG.** Raising that level would change the log with the setting off; considered, deferred.
- **Cost:** the gather takes at most 10 Ward Room items, 5 alerts and 10 events, so one rendering gains at most 25 marks. The chain renders the text once and puts it into two prompts.
