# AD-1442: the Captain's must-know list is a declared setting, and code says which Ward Room threads are on it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31. The pre-build review (7 findings) changed the kinds and rooms in the table of posters, kept T-1's whole start away from NATS, added one case, settled how the issue's third line is read (2.4), and stated the audit entry as best effort. Code-review round 1 (2 findings, 2026-12-31) gave the settings cases of T-1 a data directory under `tmp_path` and gave M16 and M20 one-line anchors.
**Status:** drafted by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2336 (part of the epic #2310). **This change ends it (section 9).**
**Dependencies:** AD-1440 (#2338), whose merge must be in the base. **Base:** commit `a77721e4294f39cfc54ee37e839e665352a0c803`, tree `b244b704979182f4f8382e627d075d3ae817f63d` (2026-12-31), which is AD-1440's change on `4b16f7bc7de7b78649f10d2b84d9019646b1eeaf`. **The builder verifies first that the base it builds on has that tree id.** A later base is allowed if every path of C1 is the same there and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1442, from `scripts/ad_ceiling.py` (ceiling AD-1441, from the prompt files). An enhancement, so an AD.
**Kind:** one slice. One new source module, three changed source files, two generated documents, one new test file, three changed test files, one setting that only the config file sets. **Size:** 7 edit blocks in `src/`, 3 in existing tests, 2 tracker blocks, 2 new files (one with 22 test functions, 56 cases).

Design: holds: the list is one field of `WardRoomConfig` over one declared vocabulary, and one module without I/O says what a thread is. Each consumer asks that module, so no two of them can disagree.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

Two later issues need one answer to "must everyone aboard know this item?": #2318 shows such items in its whole-ship section, and #2323 never prunes them. Today nothing in the ship says which kinds of item those are, and nothing says who chose them.

## 2. Decisions

### 2.1 Is the premise true

| Kind of the issue | A record that code can tell? | How |
|---|---|---|
| Alerts | yes | a Ward Room thread that the ship posts, with the severity in a tag at the start of its title |
| All Hands posts | yes, by the channel's name only | the type `ship` is shared with Improvement Proposals, Recreation and Creative |
| The Captain's announcements | yes, with care | the author id `captain` alone is not enough (2.3) |
| Arrivals | yes | two threads of the ship, in All Hands |
| Departures | **no** | `AGENT_REMOVED` is live only and fires for any agent; `acm.decommission` posts nothing (section 14) |
| Major decisions | **no** | section 14 |

The issue's sentence "no record kind for a decision in `src/`" is too broad: narrow approvals and work queues have records. None is a decision of the ship.

### 2.2 The setting

`ward_room.must_know_kinds`: a tuple over six declared values, with all six as the default. Ranked:

1. **Chosen: a field that only the config file sets,** as AD-1351 did for `crew_model_profiles`. The Captain edits the file; the change applies at the next start.
2. A store with a route for the Captain. No restart, but a table, a route and a store declaration for a list that rarely changes. The right step if #2340 is to edit the list on a screen.
3. The settings route. It admits everyone when no token is set, and it leaves no trace.
4. A constant in code. The Builder would then change the list, and not the Captain.

**Where the vocabulary lives.** `config_models/crew.py`, beside the model that uses it, as BF-903's capabilities are. That module may import nothing from `probos` (`test_crew_module_does_not_import_the_facade`), so the vocabulary cannot live in `ward_room/`. `ward_room/must_know.py` imports it from there, as `visiting_officers.py` and `cognitive/dreaming.py` import theirs. `tests/test_layer_boundaries.py` has neither `ward_room` nor `config_models` in its `LAYER_MAP`, so it does not judge this import; I read its map, its lists and its walk.

**Why the default is the full list.** It is the recommended start of the issue. An empty default would leave #2318's shadow comparison with nothing to show. Nothing acts on the list yet, so the default changes one thing only: the entry of 2.5. The Builder adds **no** line to `config/system.yaml`: a line there would record an approval that the Captain has not given.

An empty list is allowed (nothing is must-know). An unknown value, a repeated value, a bare string and an empty key are refused when the file loads, so the ship does not start on a bad edit.

### 2.3 The classifier

**An item is a Ward Room thread; a post has the kinds of its thread.** `must_know_kinds_of(item)` returns a set, because most alerts and every arrival are also All Hands threads, and a yes or no would hide a broken rule. `is_whole_ship(item, listed)` compares that set with the list. The item is a small frozen dataclass of six fields, so a caller with raw rows (#2323) and a caller with objects (#2318) both can build one. Rejected: a method of `WardRoomService` (I/O for a question that needs none), and a kind given by the caller (each caller would then classify for itself).

| Kind | Exact rule | Written by |
|---|---|---|
| `all_hands` | the channel's name is `All Hands` | `ward_room/channels.py`: `# Ship-wide channel` |
| `alert` | author `captain`, callsign `Ship's Computer`, title starts with `[ALERT] ` or `[ADVISORY] ` | `ward_room_router.py`: `# Post as Ship's Computer`, `alert.severity.value.upper()` |
| `captain_announcement` | author `captain`, callsign exactly `Captain`, not in a direct message, and in All Hands or in the mode `announce` | `ui/src/components/wardroom/WardRoomThreadList.tsx`: `author_callsign: 'Captain'` |
| `arrival` | author `system`, and the title starts with `Welcome Aboard`, a dash and a name, or is `New Crew Aboard` | `agent_onboarding.py`: `# AD-442: Announce new crew member`; `startup/finalize.py`: `title="New Crew Aboard"` |
| `departure`, `major_decision` | none: declared, never returned | nothing |

**Every place of the base that opens a thread as `captain`,** from the 38 calls of `.create_thread(` in `src/probos`:

| Poster | Callsign | Where | Kinds |
|---|---|---|---|
| The Captain, on the Ward Room screen | `Captain` | any room | announcement in All Hands; `all_hands` there too |
| A bridge alert of severity ALERT or ADVISORY, `ward_room_router.py` | `Ship's Computer` | the first `ship` room (below) | `alert`; and `all_hands` when that room is All Hands |
| A bridge alert of severity INFO with a department | `Ship's Computer` | that department's room | nothing |
| A bridge alert of severity INFO without one (`bridge_alerts.py`: `agent_quality_low`) | `Ship's Computer` | the first `ship` room | `all_hands` when that room is All Hands; else nothing |
| A challenge to a game, `recreation/service.py` | `Captain` | Recreation, `discuss` | nothing |
| "Promotion Approved", `commands_procedure.py` | `captain` | All Hands | `all_hands` only |
| "Promotion Rejected" and "TEACHING", `commands_procedure.py`, `routers/procedures.py` | `captain` | a direct message | nothing |
| A Ready Room session, `cognitive/ready_room/sessions.py` | `captain` (its default convener) | the room whose id `ready_room.wardroom_channel_id` names; no thread when no room has it | `all_hands` when that room is All Hands; else nothing |
| Any caller of `POST /api/wardroom/channels/{id}/threads` | what the request says | any room | by the rules |

**The first `ship` room.** `get_channel_by_type("ship")` returns one room of that type that is not archived, and its query states no order. By reading, a new data directory gives All Hands, which is inserted first; nothing promises it. The rules do not depend on it: they read the name of the room that the thread is in. The router cases of T-1 assert the room as a premise.

**The letter case of `Captain` is what separates the Captain's own post in All Hands from the promotion notice that code writes there.** Ranked: (1) **chosen: exact case.** Every thread that code writes as `captain` in small letters is left out by one condition. (2) Any case, with the notice's title as an exception: one more rule for each new notice. (3) Any case: a notice that code wrote would count as the Captain's word.

An INFO alert is no `alert`, whatever room it is in: the Captain is not notified of it (`bridge_alerts.py`: `class AlertSeverity`). "Fresh Start", the thread of a whole new crew, is `all_hands` only: it announces a start and names no member.

### 2.4 Who can change the list

| Path | What holds |
|---|---|
| `POST /api/config` | answers 400 `file_only_field` with `ward_room.must_know_kinds` in `blocked`, to everyone, before the file is read. The whole patch is refused, other fields of it too |
| `/config set` | refuses an unknown field; the command knows four (`runtime_config_service.py`: `OVERRIDABLE_FIELDS`) |
| An agent's file tools | `protected_write_refusal` (BF-911) refuses the loaded config file: `file_writer.py`, the three write tools of `swe_harness/tools.py`, `skill_framework.py` |
| The Captain | edits the file and restarts |

The two refusals of the settings route become one table of fields and one check. The answer for AD-1351's field alone is unchanged.

**How the issue's third line is read ("a change by anyone but the Captain is refused").** The line protects the list from the crew and from callers of the API: those are the parties that act on the ship. Ranked:

1. **Chosen: nobody but whoever controls the config file can change the list, and that file is on the Captain's machine.** The three paths above that need no control of the file refuse everyone. The ship does not verify who edited the file. #2336 ends at the merge, and the reading is stated in its last comment. Given up: a proof of the editor's identity. The issue leaves that out itself: its "Not in this issue" keeps "the verified Captain mode" in #2322.
2. Build the slice and leave #2336 open until #2322 gives that mode. It would hold an issue open for work that the issue assigns to another one, and #2318 and #2323 would wait on it for no added safety.
3. Check the file's owner or a signature at the load. I assume, and did not check, that the ship runs under the account that edits the file. Then an owner check tells nothing apart, and a signature needs a key that this account could use as well.

**The envelope.** Choice 1 is inside it. No control is weakened: there is no list today, and each path that existed refuses the new field. The objective is not changed: the issue sets the identity apart. The Architect decides it, the orchestrator records it on #2336 and reports it, and the Captain can overrule it. What would change it: a path on which a crew member writes the config file without the Captain's approval, or the Captain's word that the line means a verified identity.

### 2.5 The trace

At each start, after the earlier audit entries are loaded, the list is compared with the newest `must_know_list` entry that the audit log holds. If it differs, one entry is appended, as best effort within the cases below: the kinds in the vocabulary's order, and `default` or `file` as the source (`model_fields_set`). **The source counts as a difference:** writing the recommended six into the file is how the Captain approves them, and that must leave a trace although the kinds are the same. The order in which the file names the kinds does not count.

| Case | What happens |
|---|---|
| The first start with this change | one entry: the six kinds, source `default` |
| An unchanged list | no entry, while the last one is among those the start loaded. With a positive `security_infra.audit_max_entries` (10,000 by default) the start loads that many of the newest entries, so after that many later ones the next start writes the same list again. At 0 or below it loads them all |
| `audit_enabled` off | a warning, no entry, the start goes on |
| No store behind the log (`audit_persistence_enabled` off, or it failed to open) | a warning, and an entry in memory that is lost at the stop; so at each start |
| The store takes the entry and does not commit it before the stop | no warning from this code (the audit log reports its own losses); the next start finds the older entry and appends again |
| The comparison or the append raises | a warning with the traceback, the start goes on |

`durable_stream_open()` says that the store would admit an entry now, not that the entry is on disk. The load limit is not a bound on memory: with a store that lags, the log keeps the entries that are not yet confirmed.

Rejected: a query for the newest entry of a category in `AuditLogPersistence`. It would remove the repeat after 10,000 entries, and it costs a method and a second read path for an entry that is harmless.

**Limits.** The entry says that the list changed between two starts, not who edited the file. Whether an approved shell command could write the config file is not checked here. "Posted by the Captain" is a claim until #2322: the route takes the author's id from the request.

### 2.6 What the later issues call

- **#2318:** `is_whole_ship(item, config.ward_room.must_know_kinds)` for each thread, from a `WardRoomThread` and its `WardRoomChannel`.
- **#2323:** the same for each candidate of the prune. Its SELECT needs the other columns of `threads`, and the channel's type.
- **#2311:** `must_know_kinds_of` for the thread of an item. Its rows have no title or mode, so it reads the thread.

Each of them that names the setting adds its file to `test_only_these_files_name_the_setting`.

**Heavier designs left out:** a class for posts, a builder from a thread and a channel, a flag column on `channels`, an event for a change of the list. No line of the issue needs one.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-4, T-1 to T-4 and the two generated documents, subject `AD-1442: the Captain's must-know list is a declared setting (#2336)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2336.`

**Generated documents, after the blocks of C1:** `PY scripts/gen_config_reference.py`, then `PY scripts/check_config_facade.py --update-baseline`. Expected: one new row in the reference; in the baseline one new field, the digests of `WardRoomConfig` and `SystemConfig`, `field_definitions` 1946 to 1947, `canonical_dump_leaves` 1943 to 1949 (six values in the tuple) and `canonical_dump_sha256`. Anything else in that diff is a stop.

**`docs/development/config-profiles.yaml` does not change.** AD-1440 needed rows there because its field is a boolean. `scripts/check_config_profiles.py` walks fields whose annotation is `bool`, and this one is a tuple. If its check reports a change, stop.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than those of T-2 to T-4, that needs a change to pass; an import cycle.

### S-1: `src/probos/config_models/crew.py` (3 blocks)

S-1.1, the import (base `:11-12`).

SEARCH:
```python
from collections.abc import Iterable
from datetime import datetime
```
REPLACE:
```python
from collections.abc import Iterable
from datetime import datetime
from typing import Literal, get_args
```

S-1.2, the vocabulary (base `:310`).

SEARCH:
```python
class WardRoomConfig(BaseModel):
    """Ward Room communication fabric configuration (AD-407)."""
```
REPLACE:
```python
# AD-1442 (#2336): the kinds of Ward Room thread that the Captain's must-know list may name, declared once. They are
# declared in this module, which imports nothing from ``probos``, as BF-903's capabilities below are;
# ``probos.ward_room.must_know`` classes a thread by them. ``departure`` and ``major_decision`` have no record that code
# can tell yet, so no thread is classed as either.
MustKnowKind = Literal["alert", "all_hands", "captain_announcement", "arrival", "departure", "major_decision"]
MUST_KNOW_KINDS: tuple[MustKnowKind, ...] = get_args(MustKnowKind)


class WardRoomConfig(BaseModel):
    """Ward Room communication fabric configuration (AD-407)."""
```

S-1.3, the field, the last of `WardRoomConfig` (base `:339-341`).

SEARCH:
```python
            "prompt offers it, and a channel name is answered as a malformed id."
        ),
    )
```
REPLACE:
```python
            "prompt offers it, and a channel name is answered as a malformed id."
        ),
    )
    must_know_kinds: tuple[MustKnowKind, ...] = Field(
        default=MUST_KNOW_KINDS,
        description=(
            "AD-1442: the Captain's must-know list: the kinds of Ward Room thread that everyone aboard must know. Set in "
            "the config file only; the settings API refuses it. An unknown or repeated kind is refused when the file "
            "loads. The default is the recommended start, which the Captain has not approved. No code acts on the list "
            "yet; the audit log notes a changed list at the next start."
        ),
    )

    @field_validator("must_know_kinds")
    @classmethod
    def _each_kind_once(cls, value: tuple[MustKnowKind, ...]) -> tuple[MustKnowKind, ...]:
        """AD-1442 (#2336): a kind named twice is a slip in the file, so it is refused when the file loads."""
        if len(set(value)) != len(value):
            raise ValueError(f"must_know_kinds names a kind more than once: {list(value)!r}")
        return value
```

### S-2: new file `src/probos/ward_room/must_know.py`

```python
"""AD-1442 (#2336): which Ward Room threads everyone aboard must know, decided by code and never by a model.

The Captain's list is ``ward_room.must_know_kinds``. An item is a thread, and a post has the kinds of its thread. This
module reads no store and no setting: the caller hands it the thread's own columns and the list.

Each rule states what the poster of that kind writes. ``author_id == "captain"`` alone does not mean the Captain: code
posts bridge alerts, promotion notices, teaching messages and game challenges under it. The author is what the post
says it is; the Ward Room does not verify it (#2322).
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from probos.config_models.crew import MustKnowKind

#: The ship-wide channel, by name: its type, ``ship``, is shared with three other channels.
ALL_HANDS_CHANNEL = "All Hands"

_CAPTAIN_ID = "captain"
_SYSTEM_ID = "system"
_SHIP_CALLSIGN = "Ship's Computer"
#: As the Ward Room screen writes it. Code that posts for the Captain writes "captain", so letter case counts.
_CAPTAIN_CALLSIGN = "Captain"
_DM_CHANNEL_TYPE = "dm"
_ANNOUNCE_MODE = "announce"
#: The tags of ``WardRoomRouter.post_bridge_alert``. ``[INFO]`` does not notify the Captain and is not one of them.
_ALERT_TAGS = ("[ALERT] ", "[ADVISORY] ")
#: The start of AD-442's announcement of one member, and BF-102's thread for those who joined at a start.
_ONE_WELCOME = "Welcome Aboard \u2014 "
_START_WELCOME = "New Crew Aboard"


@dataclass(frozen=True)
class MustKnowItem:
    """The columns of one Ward Room thread, with its channel's name and type, that the rules read."""

    author_id: str
    author_callsign: str
    title: str
    thread_mode: str
    channel_name: str
    channel_type: str


def must_know_kinds_of(item: MustKnowItem) -> frozenset[MustKnowKind]:
    """Every kind that ``item`` is, listed or not; empty for a thread that is none.

    A thread can be several: an alert is as a rule in All Hands too. ``departure`` and ``major_decision`` are never
    returned, because no record says that a thread is one.
    """
    kinds: set[MustKnowKind] = set()
    if item.channel_name == ALL_HANDS_CHANNEL:
        kinds.add("all_hands")
    if _is_alert(item):
        kinds.add("alert")
    if _is_captain_announcement(item):
        kinds.add("captain_announcement")
    if _is_arrival(item):
        kinds.add("arrival")
    return frozenset(kinds)


def is_whole_ship(item: MustKnowItem, listed: Collection[MustKnowKind]) -> bool:
    """Whether everyone aboard must know ``item``: one of its kinds is in ``listed``, the Captain's list."""
    return not must_know_kinds_of(item).isdisjoint(listed)


def _is_alert(item: MustKnowItem) -> bool:
    """A bridge alert of severity ALERT or ADVISORY."""
    return (
        item.author_id == _CAPTAIN_ID
        and item.author_callsign == _SHIP_CALLSIGN
        and item.title.startswith(_ALERT_TAGS)
    )


def _is_captain_announcement(item: MustKnowItem) -> bool:
    """A thread the Captain opened for everyone: in All Hands, or marked ``announce`` outside a direct message."""
    return (
        item.author_id == _CAPTAIN_ID
        and item.author_callsign == _CAPTAIN_CALLSIGN
        and item.channel_type != _DM_CHANNEL_TYPE
        and (item.channel_name == ALL_HANDS_CHANNEL or item.thread_mode == _ANNOUNCE_MODE)
    )


def _is_arrival(item: MustKnowItem) -> bool:
    """The ship's word that a member joined: alone, or with others at a start."""
    return item.author_id == _SYSTEM_ID and (
        item.title.startswith(_ONE_WELCOME) or item.title == _START_WELCOME
    )
```

### S-3: `src/probos/routers/config.py` (2 blocks)

S-3.1, the table (base `:52`).

SEARCH:
```python
_CSRF_TTL_SECONDS = 300
```
REPLACE:
```python
_CSRF_TTL_SECONDS = 300

# Set in the config file only, which no agent tool may write (BF-911): a patch that names one is refused, whoever sends
# it. AD-1351: which model a crew member runs on. AD-1442 (#2336): the Captain's must-know list.
_FILE_ONLY_FIELDS: tuple[tuple[str, str], ...] = (
    ("model_routing", "crew_model_profiles"),
    ("ward_room", "must_know_kinds"),
)
```

S-3.2, the check (base `:275-281`).

SEARCH:
```python
    # AD-1351: which model a crew member runs on is set in the config file, which no agent tool may write (BF-911).
    routing = patch.get("model_routing")
    if isinstance(routing, dict) and "crew_model_profiles" in routing:
        logger.warning("AD-1351 rejected a patch of model_routing.crew_model_profiles; it is set in the config file only.")
        return JSONResponse(
            status_code=400, content={"error": "file_only_field", "blocked": ["model_routing.crew_model_profiles"]},
        )
```
REPLACE:
```python
    # AD-1351, AD-1442: refused before the config file is read or written.
    file_only = [
        f"{section}.{name}" for section, name in _FILE_ONLY_FIELDS
        if isinstance(patch.get(section), dict) and name in patch[section]
    ]
    if file_only:
        logger.warning("AD-1351/AD-1442 rejected a patch of %s; set in the config file only.", ", ".join(file_only))
        return JSONResponse(status_code=400, content={"error": "file_only_field", "blocked": file_only})
```

### S-4: `src/probos/startup/finalize.py` (2 blocks)

S-4.1, the trace (base `:4599`).

SEARCH:
```python
async def finalize_startup(
    *,
```
REPLACE:
```python
#: AD-1442 (#2336): the audit category of the must-know list.
MUST_KNOW_AUDIT_CATEGORY = "must_know_list"


def _record_must_know_list(*, runtime: Any, config: "SystemConfig") -> None:
    """AD-1442 (#2336): append an audit entry when the Captain's must-know list differs from the newest one noted.

    The entry holds the kinds, in the vocabulary's order, and whether the list is the default or comes from the config
    file; a change of either is a difference. The newest entry is looked for among those the log holds in memory. The
    entry says that the list changed between two starts, not who edited the file. Without an audit log, or when this
    raises, the list applies all the same: a warning is logged and the start goes on.
    """
    import json

    from probos.config_models.crew import MUST_KNOW_KINDS

    try:
        audit_log = runtime.audit_log
        if audit_log is None:
            logger.warning(
                "AD-1442: the audit log is off, so the must-know list leaves no trace; the list itself applies"
            )
            return
        ward_room = config.ward_room
        listed = ward_room.must_know_kinds
        source = "file" if "must_know_kinds" in ward_room.model_fields_set else "default"
        detail = json.dumps({"kinds": [kind for kind in MUST_KNOW_KINDS if kind in listed], "source": source})
        newest = next(
            (entry for entry in reversed(audit_log.entries) if entry.category == MUST_KNOW_AUDIT_CATEGORY), None,
        )
        if newest is not None and newest.detail == detail:
            return
        if not audit_log.durable_stream_open():
            logger.warning(
                "AD-1442: no store takes audit entries, so the must-know list is noted in memory only until the ship stops"
            )
        noted = audit_log.append(category=MUST_KNOW_AUDIT_CATEGORY, detail=detail)
        logger.info("AD-1442: the must-know list is %s (audit entry %d)", detail, noted.sequence)
    except Exception:  # AD-1442: log and degrade; the trace must not stop a start
        logger.warning(
            "AD-1442: the must-know list could not be noted in the audit log; the list applies and the start goes on",
            exc_info=True,
        )


async def finalize_startup(
    *,
```

S-4.2, the call (base `:5253`, right after the block that loads the earlier entries).

SEARCH:
```python
    # AD-456b: Runtime Sandboxing
    if config.security_infra.sandbox_enabled:
```
REPLACE:
```python
    _record_must_know_list(runtime=runtime, config=config)  # AD-1442 (#2336): after the earlier entries are loaded

    # AD-456b: Runtime Sandboxing
    if config.security_infra.sandbox_enabled:
```

### T-1: new file `tests/test_ad1442_must_know_list.py`

```python
"""AD-1442 (#2336): the Captain's must-know list is a declared setting, and code says which threads are on it.

The rules are asked about plain items, and about threads that the ship's own posters write into a real
``WardRoomService`` over SQLite in ``tmp_path``. The trace is run on a real audit store, and once through two whole
starts of a ship with the mock model. Does not prove: that a post under the Captain's name is the Captain's (#2322), or
anything about what later work does with the list.
"""

from __future__ import annotations

import ast
import importlib
import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

import probos
import tests.test_new_crew_auto_welcome as welcome
from probos.agent_onboarding import AgentOnboardingService
from probos.bridge_alerts import AlertSeverity, BridgeAlert
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.ready_room.sessions import ReadyRoomSessionManager
from probos.config import NatsConfig, SystemConfig, load_config
from probos.config_models import crew
from probos.experience.commands.commands_procedure import _announce_approval, _announce_rejection
from probos.runtime import ProbOSRuntime
from probos.runtime_config_service import RuntimeConfigService
from probos.security.audit import AuditLog, AuditLogPersistence
from probos.security.file_access import protected_write_refusal
from probos.startup import finalize
from probos.storage.sqlite_factory import SQLiteConnectionFactory
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter
from tests.test_ad741_config_api import _build_runtime, _client

_SRC = Path(probos.__file__).parent
DECLARED = ("alert", "all_hands", "captain_announcement", "arrival", "departure", "major_decision")
FORGE = "forge-1"

ALL_HANDS = {"channel_name": "All Hands", "channel_type": "ship"}
ALERT = {
    "author_id": "captain", "author_callsign": "Ship's Computer", "title": "[ALERT] Pool down", "thread_mode": "inform",
}
ORDER = {"author_id": "captain", "author_callsign": "Captain", "title": "Drill at noon"}
JOINED = {
    "author_id": "system", "author_callsign": "Ship's Computer", "title": "Welcome Aboard \u2014 Kira",
    "thread_mode": "announce",
}

DEFAULT_ENTRY = {"kinds": list(DECLARED), "source": "default"}
ALERTS_ENTRY = {"kinds": ["alert", "arrival"], "source": "file"}
ALERTS_FILE = "ward_room:\n  must_know_kinds: [alert, arrival]\n"


def _must_know() -> Any:
    """The classifier's module, looked up when a test runs, so that on the base each case fails by itself."""
    return importlib.import_module("probos.ward_room.must_know")


def _item(**changes: str) -> Any:
    """A crew member's thread in a department, with ``changes``."""
    fields = {
        "author_id": FORGE, "author_callsign": "Forge", "title": "Coolant loop", "thread_mode": "discuss",
        "channel_name": "Engineering", "channel_type": "department",
    }
    return _must_know().MustKnowItem(**{**fields, **changes})


def _grid() -> list[Any]:
    """Every mix of the values that the posters write, and of some that they do not."""
    channels = (
        ("All Hands", "ship"), ("Recreation", "ship"), ("Engineering", "department"), ("dm-captain-forge-1", "dm"),
    )
    titles = (
        "[ALERT] Pool down", "[ADVISORY] Trust drop", "Welcome Aboard \u2014 Kira", "New Crew Aboard",
        "[DECISION] We sail at noon", "Kira has left the ship", "Farewell, Kira", "",
    )
    return [
        _item(
            author_id=author, author_callsign=callsign, title=title, thread_mode=mode, channel_name=name,
            channel_type=kind,
        )
        for author, callsign, title, mode, (name, kind) in product(
            ("captain", "system", FORGE, ""), ("Captain", "captain", "Ship's Computer", ""), titles,
            ("inform", "discuss", "action", "announce", "multi_agent", "memory_query"), channels,
        )
    ]


def _loaded(tmp_path: Path, text: str) -> SystemConfig:
    """What the ship loads from a config file with this text."""
    path = tmp_path / "system.yaml"
    path.write_text(text, encoding="utf-8")
    return load_config(path)


@asynccontextmanager
async def _ward_room(tmp_path: Path) -> AsyncIterator[WardRoomService]:
    ward_room = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=lambda *args, **kwargs: None)
    await ward_room.start()
    try:
        yield ward_room
    finally:
        await ward_room.stop()


async def _stored_kinds(ward_room: WardRoomService) -> dict[str, frozenset[str]]:
    """The kinds of every stored thread, by its title, read from its own columns and its channel's."""
    must_know = _must_know()
    found: dict[str, frozenset[str]] = {}
    for channel in await ward_room.list_channels():
        for thread in await ward_room.list_threads(channel.id):
            found[thread.title] = must_know.must_know_kinds_of(must_know.MustKnowItem(
                author_id=thread.author_id, author_callsign=thread.author_callsign, title=thread.title,
                thread_mode=thread.thread_mode, channel_name=channel.name, channel_type=channel.channel_type,
            ))
    return found


async def _noted(data_dir: Path) -> list[dict[str, Any]]:
    """The must-know entries in the audit store of ``data_dir``, oldest first."""
    store = AuditLogPersistence(
        db_path=str(data_dir / "audit_log.db"), connection_factory=SQLiteConnectionFactory(),
    )
    await store.start()
    try:
        return [json.loads(entry.detail) for entry in await store.load_entries() if entry.category == "must_know_list"]
    finally:
        await store.stop()


async def _start(tmp_path: Path, text: str) -> list[dict[str, Any]]:
    """Load the file, run one life of the audit log around the trace, and return the entries on disk after it."""
    config = _loaded(tmp_path, text)
    store = AuditLogPersistence(
        db_path=str(tmp_path / "audit_log.db"), connection_factory=SQLiteConnectionFactory(),
    )
    await store.start()
    try:
        log = AuditLog()
        earlier = await store.load_entries()
        if earlier:
            log.entries.extend(earlier)
            log.mark_persisted_through(earlier[-1].sequence)
        log.attach_persistence(store)
        finalize._record_must_know_list(runtime=SimpleNamespace(audit_log=log), config=config)
        log.append(category="another_record", detail="{}")
        assert await log.drain() == 0, "premise: every entry reached the store"
    finally:
        await store.stop()
    return await _noted(tmp_path)


# ---------------------------------------------------------------------------
# The setting
# ---------------------------------------------------------------------------


def test_the_default_is_the_declared_vocabulary() -> None:
    assert crew.MUST_KNOW_KINDS == DECLARED
    ward_room = SystemConfig().ward_room
    assert ward_room.must_know_kinds == DECLARED
    assert "must_know_kinds" not in ward_room.model_fields_set


@pytest.mark.parametrize(
    "value", ["[alert, weather]", "[alert, alert]", "alert", ""], ids=["unknown", "repeated", "bare-string", "no-value"],
)
def test_a_list_the_vocabulary_does_not_allow_stops_the_load(tmp_path: Path, value: str) -> None:
    with pytest.raises(ValidationError, match="must_know_kinds"):
        _loaded(tmp_path, f"ward_room:\n  must_know_kinds: {value}\n")


@pytest.mark.parametrize(
    ("value", "expected"), [("[arrival, alert]", ("arrival", "alert")), ("[]", ())], ids=["two", "empty"],
)
def test_the_file_sets_the_list_and_it_may_be_empty(tmp_path: Path, value: str, expected: tuple[str, ...]) -> None:
    ward_room = _loaded(tmp_path, f"ward_room:\n  must_know_kinds: {value}\n").ward_room
    assert ward_room.must_know_kinds == expected
    assert "must_know_kinds" in ward_room.model_fields_set


# ---------------------------------------------------------------------------
# The rules
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("changes", "kinds"), [
    pytest.param(ALERT, {"alert"}, id="alert"),
    pytest.param({**ALERT, "title": "[ADVISORY] Trust drop"}, {"alert"}, id="advisory"),
    pytest.param({**ALERT, "title": "[INFO] Pool grew"}, set(), id="info"),
    pytest.param({**ALERT, "title": "Re: [ALERT] Pool down"}, set(), id="alert-tag-later"),
    pytest.param({**ALERT, "author_id": "system"}, set(), id="alert-by-another-author"),
    pytest.param({**ALERT, "author_callsign": "Captain"}, set(), id="alert-tag-by-the-captain"),
    pytest.param({**ALERT, **ALL_HANDS}, {"alert", "all_hands"}, id="alert-in-all-hands"),
    pytest.param({**ORDER, **ALL_HANDS}, {"captain_announcement", "all_hands"}, id="captain-in-all-hands"),
    pytest.param({**ORDER, "thread_mode": "announce"}, {"captain_announcement"}, id="captain-announces-in-a-department"),
    pytest.param(ORDER, set(), id="captain-in-a-department"),
    pytest.param(
        {**ORDER, "thread_mode": "announce", "channel_name": "dm-captain-forge-1", "channel_type": "dm"}, set(),
        id="captain-announces-in-a-dm",
    ),
    pytest.param({**ORDER, **ALL_HANDS, "author_callsign": "captain"}, {"all_hands"}, id="code-as-the-captain"),
    pytest.param({**ORDER, **ALL_HANDS, "author_id": FORGE}, {"all_hands"}, id="crew-called-captain"),
    pytest.param(
        {
            **ORDER, "title": "[Challenge] Captain challenges Forge to chess!", "channel_name": "Recreation",
            "channel_type": "ship",
        },
        set(), id="challenge",
    ),
    pytest.param({"channel_name": "Improvement Proposals", "channel_type": "ship"}, set(), id="improvement-proposals"),
    pytest.param({"channel_name": "Creative", "channel_type": "ship"}, set(), id="creative"),
    pytest.param({**JOINED, **ALL_HANDS}, {"arrival", "all_hands"}, id="joined"),
    pytest.param(
        {**JOINED, **ALL_HANDS, "title": "New Crew Aboard", "thread_mode": "discuss"}, {"arrival", "all_hands"},
        id="joined-at-a-start",
    ),
    pytest.param({**JOINED, **ALL_HANDS, "author_id": FORGE}, {"all_hands"}, id="joined-by-a-crew-author"),
    pytest.param({**JOINED, **ALL_HANDS, "title": "New Crew Aboard soon"}, {"all_hands"}, id="longer-title"),
    pytest.param({**JOINED, **ALL_HANDS, "title": "Welcome Aboard"}, {"all_hands"}, id="welcome-without-a-name"),
    pytest.param({**JOINED, **ALL_HANDS, "title": "Fresh Start \u2014 New Crew"}, {"all_hands"}, id="fresh-start"),
    pytest.param(ALL_HANDS, {"all_hands"}, id="crew-in-all-hands"),
    pytest.param({}, set(), id="crew-in-a-department"),
])
def test_each_rule_reads_what_its_poster_writes(changes: dict[str, str], kinds: set[str]) -> None:
    assert _must_know().must_know_kinds_of(_item(**changes)) == kinds


def test_departure_and_major_decision_are_declared_and_never_returned() -> None:
    """No record says that a thread is one. A source for either changes this test, and the Captain names it first."""
    must_know = _must_know()
    returned = frozenset().union(*(must_know.must_know_kinds_of(item) for item in _grid()))
    assert returned == {"alert", "all_hands", "captain_announcement", "arrival"}
    assert set(crew.MUST_KNOW_KINDS) - returned == {"departure", "major_decision"}


def test_an_item_on_the_list_is_whole_ship_and_one_off_it_is_not() -> None:
    must_know = _must_know()
    both = _item(**ALERT, **ALL_HANDS)
    lists = ((), ("arrival",), ("alert",), ("all_hands",), DECLARED)
    assert [must_know.is_whole_ship(both, listed) for listed in lists] == [False, False, True, True, True]
    for item in _grid():
        kinds = must_know.must_know_kinds_of(item)
        assert must_know.is_whole_ship(item, DECLARED) is bool(kinds)
        for kind in DECLARED:  # leaving a kind out changes only the items that are nothing else
            rest = tuple(other for other in DECLARED if other != kind)
            assert must_know.is_whole_ship(item, rest) is bool(kinds - {kind})


def test_the_classifier_imports_no_service_and_no_model() -> None:
    tree = ast.parse((_SRC / "ward_room" / "must_know.py").read_text(encoding="utf-8"))
    assert not any(isinstance(node, ast.Import) for node in ast.walk(tree))
    assert {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)} == {
        "__future__", "collections.abc", "dataclasses", "probos.config_models.crew",
    }


# ---------------------------------------------------------------------------
# The rules, on what the posters store
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("severity", "department", "room", "kinds"), [
    pytest.param("alert", "engineering", "All Hands", {"alert", "all_hands"}, id="alert"),
    pytest.param("advisory", "engineering", "All Hands", {"alert", "all_hands"}, id="advisory"),
    pytest.param("info", "engineering", "Engineering", set(), id="info"),
    pytest.param("info", None, "All Hands", {"all_hands"}, id="info-without-department"),
])
async def test_a_bridge_alert_is_classed_as_the_router_stores_it(
    tmp_path: Path, severity: str, department: str | None, room: str, kinds: set[str],
) -> None:
    alert = BridgeAlert(
        id="a1", severity=AlertSeverity(severity), source="vitals", alert_type="pool_health", title="Pool down",
        detail="One pool is down.", department=department, dedup_key="pool-down",
    )
    async with _ward_room(tmp_path) as ward_room:
        router = SimpleNamespace(_ward_room=ward_room, _notify_fn=None, _event_log=SimpleNamespace(log=AsyncMock()))
        posted = await WardRoomRouter.post_bridge_alert(router, alert)
        channel = await ward_room.get_channel_by_name(room)
        threads = await ward_room.list_threads(channel.id)
        assert [thread.id for thread in threads] == [posted], f"premise: the router posted the alert in {room}"
        stored = await _stored_kinds(ward_room)
    assert stored == {f"[{severity.upper()}] Pool down": kinds}


async def test_a_notice_that_code_writes_as_the_captain_is_no_announcement(tmp_path: Path) -> None:
    procedure = SimpleNamespace(name="Purge the loop", origin_agent_ids=[FORGE])
    async with _ward_room(tmp_path) as ward_room:
        store = SimpleNamespace(get=AsyncMock(return_value=procedure))
        runtime = SimpleNamespace(ward_room=ward_room, procedure_store=store)
        await _announce_approval(runtime, procedure, "directive-1")
        await _announce_rejection(runtime, "proc-0001", "Purge the loop", "No trial run")
        all_hands = await ward_room.get_channel_by_name("All Hands")
        sessions = ReadyRoomSessionManager(runtime=runtime, wardroom_channel_id=all_hands.id)
        await sessions.start_session(topic="Coolant loop", participants=["Forge"])
        stored = await _stored_kinds(ward_room)
    assert stored == {
        "[Promotion Approved] Purge the loop": {"all_hands"}, "Promotion Rejected: Purge the loop": frozenset(),
        "Ready Room: Coolant loop": {"all_hands"},
    }


async def test_a_new_crew_member_is_an_arrival_as_onboarding_announces_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("probos.agent_onboarding.is_crew_agent", lambda *args, **kwargs: True)
    identity, callsigns = MagicMock(), MagicMock()
    identity.get_by_slot.return_value = None  # no birth certificate: a new individual
    callsigns.get_callsign.return_value = "Rahda"
    async with _ward_room(tmp_path) as ward_room:
        service = AgentOnboardingService(
            config=welcome._make_config(), identity_registry=identity, callsign_registry=callsigns,
            capability_registry=MagicMock(), gossip=MagicMock(), intent_bus=MagicMock(), trust_network=MagicMock(),
            event_log=AsyncMock(), ontology=None, event_emitter=MagicMock(), llm_client=None, registry=MagicMock(),
            ward_room=ward_room, acm=None,
        )
        service.run_naming_ceremony = AsyncMock(return_value="Kira")
        await service.wire_agent(welcome._make_fake_agent())
        stored = await _stored_kinds(ward_room)
    assert stored == {"Welcome Aboard \u2014 Kira": {"arrival", "all_hands"}}


async def test_the_captains_threads_are_classed_from_their_stored_columns(tmp_path: Path) -> None:
    async with _ward_room(tmp_path) as ward_room:
        engineering = await ward_room.get_channel_by_department("engineering")
        all_hands = await ward_room.get_channel_by_name("All Hands")
        recreation = await ward_room.get_channel_by_name("Recreation")
        direct = await ward_room.get_or_create_dm_channel("captain", FORGE, "Captain", "Forge")
        for channel, title, mode in (
            (all_hands, "Drill at noon", "discuss"), (engineering, "New watch bill", "announce"),
            (recreation, "Chess tonight", "discuss"), (direct, "A word with you", "announce"),
        ):
            await ward_room.create_thread(
                channel.id, "captain", title, f"About: {title}.", author_callsign="Captain", thread_mode=mode,
            )
        stored = await _stored_kinds(ward_room)
    assert stored == {
        "Drill at noon": {"captain_announcement", "all_hands"}, "New watch bill": {"captain_announcement"},
        "Chess tonight": frozenset(), "A word with you": frozenset(),
    }


# ---------------------------------------------------------------------------
# Who can change the list
# ---------------------------------------------------------------------------


def _post_patch(runtime: Any, patch: dict[str, Any]) -> Any:
    # The app makes its model directories under the runtime's data directory, and a bare mock would put them in the repo.
    runtime._data_dir = Path(runtime.config_path).parent / "data"
    client = _client(runtime)
    csrf = client.get("/api/config").json()["csrf_token"]
    return client.post("/api/config", json={"patch": patch}, headers={"X-Probos-CSRF": csrf})


@pytest.mark.parametrize("section", [
    {"must_know_kinds": ["alert"]}, {"must_know_kinds": list(DECLARED)}, {"must_know_kinds": None},
    {"must_know_kinds": []}, {"must_know_kinds": ["alert"], "max_thread_posts": 60},
], ids=["shorter", "same-list", "null", "empty", "with-another-field"])
def test_the_settings_route_refuses_the_list_and_leaves_the_file(tmp_path: Path, section: dict[str, Any]) -> None:
    runtime = _build_runtime(tmp_path)
    before = Path(runtime.config_path).read_bytes()
    answer = _post_patch(runtime, {"ward_room": section})
    assert (answer.status_code, answer.json()) == (
        400, {"error": "file_only_field", "blocked": ["ward_room.must_know_kinds"]},
    )
    assert Path(runtime.config_path).read_bytes() == before
    assert runtime.config == SystemConfig()


def test_a_patch_of_both_file_only_fields_names_both(tmp_path: Path) -> None:
    answer = _post_patch(_build_runtime(tmp_path), {
        "ward_room": {"must_know_kinds": ["alert"]}, "model_routing": {"crew_model_profiles": {}},
    })
    assert (answer.status_code, answer.json()["blocked"]) == (
        400, ["model_routing.crew_model_profiles", "ward_room.must_know_kinds"],
    )


def test_a_null_ward_room_section_is_refused_and_leaves_the_file(tmp_path: Path) -> None:
    runtime = _build_runtime(tmp_path)
    before = Path(runtime.config_path).read_bytes()
    assert _post_patch(runtime, {"ward_room": None}).status_code == 422
    assert Path(runtime.config_path).read_bytes() == before


def test_an_agents_file_tools_and_the_config_command_cannot_set_the_list(tmp_path: Path) -> None:
    config_file = tmp_path / "system.yaml"
    config_file.write_text("{}\n", encoding="utf-8")
    refusal = protected_write_refusal(str(config_file), runtime=SimpleNamespace(config_path=str(config_file)))
    assert refusal is not None and "BF-911" in refusal
    command = RuntimeConfigService(store_path=tmp_path / "overrides.json")
    assert command.set("ward_room.must_know_kinds", "alert") == (False, "unknown field: ward_room.must_know_kinds")


def test_only_these_files_name_the_setting() -> None:
    """A new name here is a new reader or writer: say in the change why it does not let an agent change the list."""
    named = {
        path.relative_to(_SRC).as_posix() for path in _SRC.rglob("*.py")
        if re.search(r"\bmust_know_kinds\b", path.read_text(encoding="utf-8"))
    }
    assert named == {"config_models/crew.py", "routers/config.py", "startup/finalize.py", "ward_room/must_know.py"}


# ---------------------------------------------------------------------------
# The trace
# ---------------------------------------------------------------------------


async def test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more(tmp_path: Path) -> None:
    assert await _start(tmp_path, "{}\n") == [DEFAULT_ENTRY]
    assert await _start(tmp_path, "{}\n") == [DEFAULT_ENTRY]
    assert await _start(tmp_path, ALERTS_FILE) == [DEFAULT_ENTRY, ALERTS_ENTRY]
    turned = "ward_room:\n  must_know_kinds: [arrival, alert]\n"  # the same kinds in another order
    assert await _start(tmp_path, turned) == [DEFAULT_ENTRY, ALERTS_ENTRY]
    assert await _start(tmp_path, "{}\n") == [DEFAULT_ENTRY, ALERTS_ENTRY, DEFAULT_ENTRY]


async def test_writing_the_recommended_list_into_the_file_is_noted(tmp_path: Path) -> None:
    await _start(tmp_path, "{}\n")
    written = f"ward_room:\n  must_know_kinds: [{', '.join(DECLARED)}]\n"
    assert await _start(tmp_path, written) == [DEFAULT_ENTRY, {**DEFAULT_ENTRY, "source": "file"}]


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [(r.levelname, r.getMessage()) for r in caplog.records if "AD-1442" in r.getMessage()]


def test_without_an_audit_log_the_start_goes_on_and_says_so(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        finalize._record_must_know_list(runtime=SimpleNamespace(audit_log=None), config=SystemConfig())
    [(level, text)] = _said(caplog)
    assert level == "WARNING" and "the audit log is off" in text


def test_a_failing_audit_log_does_not_stop_the_start(caplog: pytest.LogCaptureFixture) -> None:
    broken = MagicMock(entries=[])
    broken.append.side_effect = RuntimeError("disk gone")
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        finalize._record_must_know_list(runtime=SimpleNamespace(audit_log=broken), config=SystemConfig())
    [(level, text)] = _said(caplog)
    assert level == "WARNING" and "could not be noted" in text


def test_without_a_store_the_entry_is_in_memory_and_the_start_says_so(caplog: pytest.LogCaptureFixture) -> None:
    log = AuditLog()
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        finalize._record_must_know_list(runtime=SimpleNamespace(audit_log=log), config=SystemConfig())
    assert [json.loads(entry.detail) for entry in log.entries] == [DEFAULT_ENTRY]
    said = _said(caplog)
    assert [level for level, _ in said] == ["WARNING", "INFO"] and "in memory only" in said[0][1]


async def test_a_started_ship_notes_its_list_and_a_change_at_the_next_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole path twice over one data directory: the file, the start, the audit store, the stop."""
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    data_dir = tmp_path / "data"
    noted: list[list[dict[str, Any]]] = []
    for text in ("{}\n", ALERTS_FILE):
        config = _loaded(tmp_path, text)
        config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
        config.onboarding.naming_ceremony = False
        config.proactive_cognitive.enabled = False
        config.qa.enabled = False
        assert config.nats.enabled is False, "premise: this start contacts no broker"
        runtime = ProbOSRuntime(config=config, data_dir=data_dir, llm_client=MockLLMClient())
        try:
            await runtime.start()
        finally:
            await runtime.stop()
        noted.append(await _noted(data_dir))
    assert noted == [[DEFAULT_ENTRY], [DEFAULT_ENTRY, ALERTS_ENTRY]]
```

### T-2: `tests/test_ad1270e1_config_facade.py` (1 block)

Base `:1620`.

SEARCH:
```python
    assert counts["field_definitions"] == 1946  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1442 (#2336) adds WardRoomConfig.must_know_kinds (1946 -> 1947).
    assert counts["field_definitions"] == 1947  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1152_agentic_correlation.py` (1 block)

Base `:298`.

SEARCH:
```python
    assert config["ward_room"].pop("room_listing_enabled") is False
```
REPLACE:
```python
    assert config["ward_room"].pop("room_listing_enabled") is False
    # AD-1442 (#2336) adds the Captain's must-know list after this capture. Nothing acts on it.
    assert config["ward_room"].pop("must_know_kinds") == [
        "alert", "all_hands", "captain_announcement", "arrival", "departure", "major_decision",
    ]
```

### T-4: `tests/test_ad1270e2g_crew_models.py` (1 block)

Base `:244`.

SEARCH:
```python
                          'room_listing_enabled': False},
```
REPLACE:
```python
                          'room_listing_enabled': False,
                          'must_know_kinds': [   'alert', 'all_hands', 'captain_announcement', 'arrival',
                                                 'departure', 'major_decision']},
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

**AD-1442 (YYYY-MM-DD), #2336 -- the Captain's must-know list is a declared setting.** Ends #2336. Nothing acts on the list yet.
- **Why.** #2318 (the whole-ship section) and #2323 (never prune) need one answer to "must everyone aboard know this?", and nothing in the ship gave one.
- **Change.** `ward_room.must_know_kinds` names kinds of Ward Room thread out of six: alert, all_hands, captain_announcement, arrival, departure, major_decision. All six are the default, a recommended start that the Captain has not approved. An unknown or repeated kind stops the load. `ward_room/must_know.py` says from a thread's own columns which kinds it is, with no model and no I/O.
- **Who changes it.** The config file only: the settings route, `/config set` and the agents' file tools refuse it. The next start appends one entry to the audit log, as best effort, if the kinds or their source (default or file) changed.
- **Limits.** The ship does not verify who edited the file, and the entry does not say it (#2322 has the verified Captain mode). No thread is classed as a departure or a major decision, because no record says so. A post under the Captain's name is taken at its word until #2322.
- **Open, for the Captain.** Approve the list before #2318 is turned on and before must-know items stop being pruned (#2323), and say what marks a major decision.
- **Shown by.** `tests/test_ad1442_must_know_list.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1442 -- what everyone aboard must know is a list of kinds, and code says what a thread is (YYYY-MM-DD, #2336)

**Decision.** The Captain's must-know list is `ward_room.must_know_kinds`, a tuple over one declared vocabulary. Only the config file sets it, so whoever controls that file on the Captain's machine can change it; who edited it is not verified (#2322). `ward_room/must_know.py` classes a Ward Room thread from its own columns, and a post has the kinds of its thread. Whoever needs to know whether an item is whole-ship asks `is_whole_ship` and does not state the rules again.

**The author id is not enough.** Code posts alerts, promotion notices, teaching messages and game challenges as `captain`. An announcement is a thread with the callsign `Captain`, in that letter case, in All Hands or marked `announce` outside a direct message.

**Two kinds without a source.** `departure` and `major_decision` are declared and never returned. Nothing is inferred from conversation. The Captain names what marks a major decision before a source is built.

**The trace.** Each start compares the list, and whether it is the default or the file's, with the newest entry that the audit log loaded, and appends one if it differs. Writing the recommended list into the file is how the Captain approves it, and that is noted too. The append is best effort: an audit log that is off, has no store or fails costs the trace and not the start.

**Rejected.** A store with a route (a table for a list that rarely changes; the step to take if a screen is to edit it); the settings route (no verified identity behind it, and no trace); a kind given by each caller; a guess at decisions from what is said.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1442_must_know_list.py -n 0 -q -rf` | 54 failed, 2 passed (section 5) |
| R2 | C1 | the same | 56 passed |
| R3 | C1 | the three files of T-2 to T-4, `tests/test_ad1185_config_profiles.py` and `tests/test_ad1351_crew_model_profile.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false` (section 7).

**What the red cases of R1 fail on.** The rules and the stored threads: `ModuleNotFoundError` for `probos.ward_room.must_know` (`FileNotFoundError` in the test of its imports). The setting: `AttributeError`, and no error at all from the four loads that must stop, because a config with an unknown key loads. The route: 200 in place of 400, and one name in place of two. The trace: `AttributeError` for `_record_must_know_list`, and an empty list after the first start of the ship. An error while the file is imported, or a failure on a line marked "premise", says nothing: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | Issue line |
|---|---|---|---|
| `test_the_default_is_the_declared_vocabulary` | 1 | **red** | 1 |
| `test_a_list_the_vocabulary_does_not_allow_stops_the_load` (`unknown`, `repeated`, `bare-string`, `no-value`) | 4 | **red** | 1 |
| `test_the_file_sets_the_list_and_it_may_be_empty` (`two`, `empty`) | 2 | **red** | scope 1 |
| `test_each_rule_reads_what_its_poster_writes` | 24 | **red** | 2 |
| `test_departure_and_major_decision_are_declared_and_never_returned` | 1 | **red** | scope 4 |
| `test_an_item_on_the_list_is_whole_ship_and_one_off_it_is_not` | 1 | **red** | 2 |
| `test_the_classifier_imports_no_service_and_no_model` | 1 | **red** | scope 2 |
| `test_a_bridge_alert_is_classed_as_the_router_stores_it` (`alert`, `advisory`, `info`, `info-without-department`) | 4 | **red** | 2 |
| `test_a_notice_that_code_writes_as_the_captain_is_no_announcement` | 1 | **red** | 2 |
| `test_a_new_crew_member_is_an_arrival_as_onboarding_announces_it` | 1 | **red** | 2 |
| `test_the_captains_threads_are_classed_from_their_stored_columns` | 1 | **red** | 2 |
| `test_the_settings_route_refuses_the_list_and_leaves_the_file` (`shorter`, `same-list`, `null`, `empty`, `with-another-field`) | 5 | **red** | 3 |
| `test_a_patch_of_both_file_only_fields_names_both` | 1 | **red** | 3 |
| `test_a_null_ward_room_section_is_refused_and_leaves_the_file` | 1 | green | 3 |
| `test_an_agents_file_tools_and_the_config_command_cannot_set_the_list` | 1 | green | 3 |
| `test_only_these_files_name_the_setting` | 1 | **red** | 3 |
| `test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more` | 1 | **red** | scope 3 |
| `test_writing_the_recommended_list_into_the_file_is_noted` | 1 | **red** | scope 3 |
| `test_without_an_audit_log_the_start_goes_on_and_says_so` | 1 | **red** | scope 3 |
| `test_a_failing_audit_log_does_not_stop_the_start` | 1 | **red** | scope 3 |
| `test_without_a_store_the_entry_is_in_memory_and_the_start_says_so` | 1 | **red** | scope 3 |
| `test_a_started_ship_notes_its_list_and_a_change_at_the_next_start` | 1 | **red** | scope 3 |

Twenty-two functions, 56 cases: 54 red and 2 green on the base. The two green ones pin refusals that this change relies on and does not make. The settings cases borrow the runtime and the client of `tests/test_ad741_config_api.py`, and `_post_patch` gives that runtime a data directory beside the test's config file, so they leave no directory outside `tmp_path`; no case's result on the base depends on that directory.

**The chain crosses in one test.** `test_a_started_ship_notes_its_list_and_a_change_at_the_next_start` goes from the file through `load_config`, a whole start, the audit store and the stop, twice over one data directory. It is the slowest case: two starts. The repository's limit for a test is 180 seconds, and `tests/test_bf906_crew_enrollment_boot.py` starts a ship twice in one test today. It is also the only test of T-1 that starts a ship, so it is the only one that could reach a NATS broker. `monkeypatch.setenv` alone would come too late: `SystemConfig` holds a `NatsConfig` that was built when `probos.config` was imported (`tests/test_ad1185_config_profiles.py`: `test_the_nats_dependence_is_import_time_not_construction_time`). So the test sets the variable, builds a new `NatsConfig` under it, and asserts `config.nats.enabled is False` before each start.

**What the tests of the posters cross.** Five posters write into a real Ward Room, and the stored columns are read back: the router's alert (four cases, each asserting its room), two notices of the procedure commands, a Ready Room session that is configured to All Hands, and onboarding's announcement. The thread `New Crew Aboard` is asked about as a plain item; `tests/test_new_crew_auto_welcome.py` (G1) holds the title that `finalize_startup` gives it. The game challenge is a plain item with the text of `recreation/service.py`.

**Not covered here:** a change of a thread's mode after it was opened (`PATCH` can do it, and the kinds follow the stored column); a log that holds more entries than its limit (2.5).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks. In the Red column a test without a case list means all its cases. All red names are in T-1's file.

Every anchor is one line. The check that M16 and M20 take away, `item.author_id == _CAPTAIN_ID`, stands twice in the file, so each of the two replaces the one call of its rule in `must_know_kinds_of` with that rule's other conditions. The runner requires that the Old text occurs once. A mutant that was not applied is reported as inert: that run proves nothing, and the mutant is not counted as killed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/config_models/crew.py` | `if len(set(value)) != len(value):` | `if False:` | `test_a_list_the_vocabulary_does_not_allow_stops_the_load` (`repeated`) |
| M2 | `src/probos/config_models/crew.py` | `must_know_kinds: tuple[MustKnowKind, ...] = Field(` | `must_know_kinds: tuple[str, ...] = Field(` | `test_a_list_the_vocabulary_does_not_allow_stops_the_load` (`unknown`) |
| M3 | `src/probos/config_models/crew.py` | `default=MUST_KNOW_KINDS,` | `default=(),` | `test_the_default_is_the_declared_vocabulary`, `test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more`, `test_writing_the_recommended_list_into_the_file_is_noted`, `test_without_a_store_the_entry_is_in_memory_and_the_start_says_so`, `test_a_started_ship_notes_its_list_and_a_change_at_the_next_start` |
| M4 | `src/probos/routers/config.py` | `("ward_room", "must_know_kinds"),` | `# no row` | `test_the_settings_route_refuses_the_list_and_leaves_the_file`, `test_a_patch_of_both_file_only_fields_names_both`, `test_only_these_files_name_the_setting` |
| M5 | `src/probos/routers/config.py` | `("model_routing", "crew_model_profiles"),` | `# no row` | `test_a_patch_of_both_file_only_fields_names_both` |
| M6 | `src/probos/startup/finalize.py` | `_record_must_know_list(runtime=runtime, config=config)  # AD-1442` | `pass  # AD-1442` | `test_a_started_ship_notes_its_list_and_a_change_at_the_next_start` |
| M7 | `src/probos/startup/finalize.py` | `if newest is not None and newest.detail == detail:` | `if False:` | `test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more` |
| M8 | `src/probos/startup/finalize.py` | `for entry in reversed(audit_log.entries) if entry.category == MUST_KNOW_AUDIT_CATEGORY` | `for entry in audit_log.entries if entry.category == MUST_KNOW_AUDIT_CATEGORY` | `test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more` |
| M9 | `src/probos/startup/finalize.py` | `for entry in reversed(audit_log.entries) if entry.category == MUST_KNOW_AUDIT_CATEGORY` | `for entry in reversed(audit_log.entries)` | `test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more` |
| M10 | `src/probos/startup/finalize.py` | `source = "file" if "must_know_kinds" in ward_room.model_fields_set else "default"` | `source = "default"` | `test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more`, `test_writing_the_recommended_list_into_the_file_is_noted`, `test_a_started_ship_notes_its_list_and_a_change_at_the_next_start` |
| M11 | `src/probos/startup/finalize.py` | `[kind for kind in MUST_KNOW_KINDS if kind in listed]` | `list(listed)` | `test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more` |
| M12 | `src/probos/startup/finalize.py` | `if audit_log is None:` | `if False:` | `test_without_an_audit_log_the_start_goes_on_and_says_so` |
| M13 | `src/probos/startup/finalize.py` | `except Exception:  # AD-1442` | `except ValueError:  # AD-1442` | `test_a_failing_audit_log_does_not_stop_the_start` |
| M14 | `src/probos/startup/finalize.py` | `if not audit_log.durable_stream_open():` | `if False:` | `test_without_a_store_the_entry_is_in_memory_and_the_start_says_so` |
| M15 | `src/probos/ward_room/must_know.py` | `if item.channel_name == ALL_HANDS_CHANNEL:` | `if item.channel_type == "ship":` | `test_each_rule_reads_what_its_poster_writes` (`challenge`, `improvement-proposals`, `creative`), `test_the_captains_threads_are_classed_from_their_stored_columns` |
| M16 | `src/probos/ward_room/must_know.py` | `if _is_alert(item):` | `if item.author_callsign == _SHIP_CALLSIGN and item.title.startswith(_ALERT_TAGS):` | `test_each_rule_reads_what_its_poster_writes` (`alert-by-another-author`) |
| M17 | `src/probos/ward_room/must_know.py` | `and item.author_callsign == _SHIP_CALLSIGN` | `and True` | `test_each_rule_reads_what_its_poster_writes` (`alert-tag-by-the-captain`) |
| M18 | `src/probos/ward_room/must_know.py` | `and item.title.startswith(_ALERT_TAGS)` | `and True` | `test_each_rule_reads_what_its_poster_writes` (`info`, `alert-tag-later`), `test_a_bridge_alert_is_classed_as_the_router_stores_it` (`info`, `info-without-department`) |
| M19 | `src/probos/ward_room/must_know.py` | `("[ALERT] ", "[ADVISORY] ")` | `("[ALERT] ",)` | `test_each_rule_reads_what_its_poster_writes` (`advisory`), `test_a_bridge_alert_is_classed_as_the_router_stores_it` (`advisory`) |
| M20 | `src/probos/ward_room/must_know.py` | `if _is_captain_announcement(item):` | `if item.author_callsign == _CAPTAIN_CALLSIGN and item.channel_type != _DM_CHANNEL_TYPE and (item.channel_name == ALL_HANDS_CHANNEL or item.thread_mode == _ANNOUNCE_MODE):` | `test_each_rule_reads_what_its_poster_writes` (`crew-called-captain`) |
| M21 | `src/probos/ward_room/must_know.py` | `and item.author_callsign == _CAPTAIN_CALLSIGN` | `and True` | `test_each_rule_reads_what_its_poster_writes` (`alert-in-all-hands`, `code-as-the-captain`), `test_a_bridge_alert_is_classed_as_the_router_stores_it` (`alert`, `advisory`, `info-without-department`), `test_a_notice_that_code_writes_as_the_captain_is_no_announcement` |
| M22 | `src/probos/ward_room/must_know.py` | `and item.channel_type != _DM_CHANNEL_TYPE` | `and True` | `test_each_rule_reads_what_its_poster_writes` (`captain-announces-in-a-dm`), `test_the_captains_threads_are_classed_from_their_stored_columns` |
| M23 | `src/probos/ward_room/must_know.py` | `(item.channel_name == ALL_HANDS_CHANNEL or item.thread_mode == _ANNOUNCE_MODE)` | `item.channel_name == ALL_HANDS_CHANNEL` | `test_each_rule_reads_what_its_poster_writes` (`captain-announces-in-a-department`), `test_the_captains_threads_are_classed_from_their_stored_columns` |
| M24 | `src/probos/ward_room/must_know.py` | `(item.channel_name == ALL_HANDS_CHANNEL or item.thread_mode == _ANNOUNCE_MODE)` | `item.thread_mode == _ANNOUNCE_MODE` | `test_each_rule_reads_what_its_poster_writes` (`captain-in-all-hands`), `test_the_captains_threads_are_classed_from_their_stored_columns` |
| M25 | `src/probos/ward_room/must_know.py` | `(item.channel_name == ALL_HANDS_CHANNEL or item.thread_mode == _ANNOUNCE_MODE)` | `True` | `test_each_rule_reads_what_its_poster_writes` (`alert-tag-by-the-captain`, `captain-in-a-department`, `challenge`), `test_the_captains_threads_are_classed_from_their_stored_columns` |
| M26 | `src/probos/ward_room/must_know.py` | `item.author_id == _SYSTEM_ID and (` | `True and (` | `test_each_rule_reads_what_its_poster_writes` (`joined-by-a-crew-author`) |
| M27 | `src/probos/ward_room/must_know.py` | `item.title.startswith(_ONE_WELCOME) or item.title == _START_WELCOME` | `item.title == _START_WELCOME` | `test_each_rule_reads_what_its_poster_writes` (`joined`), `test_a_new_crew_member_is_an_arrival_as_onboarding_announces_it` |
| M28 | `src/probos/ward_room/must_know.py` | `item.title.startswith(_ONE_WELCOME) or item.title == _START_WELCOME` | `item.title.startswith(_ONE_WELCOME)` | `test_each_rule_reads_what_its_poster_writes` (`joined-at-a-start`) |
| M29 | `src/probos/ward_room/must_know.py` | `return frozenset(kinds)` | `return frozenset([*kinds, "departure", "major_decision"])` | `test_each_rule_reads_what_its_poster_writes`, `test_departure_and_major_decision_are_declared_and_never_returned`, `test_a_bridge_alert_is_classed_as_the_router_stores_it`, `test_a_notice_that_code_writes_as_the_captain_is_no_announcement`, `test_a_new_crew_member_is_an_arrival_as_onboarding_announces_it`, `test_the_captains_threads_are_classed_from_their_stored_columns` |
| M30 | `src/probos/ward_room/must_know.py` | `return not must_know_kinds_of(item).isdisjoint(listed)` | `return bool(must_know_kinds_of(item))` | `test_an_item_on_the_list_is_whole_ship_and_one_off_it_is_not` |
| control | `src/probos/routers/config.py` | `# AD-1351, AD-1442: refused before the config file is read or written.` | `# AD-1351, AD-1442: refused before the config file is read.` | `none` |

Thirty mutants and the control; none is slow beyond the two starts that T-1's file has. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the four source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command. **`PROBOS_NATS_ENABLED` is unset or `false` for every command of sections 4 and 7:** `tests/conftest.py` keeps a value that it finds, and several files of these groups start a whole ship, which with `true` and a broker on the host would delete and recreate the broker's named streams.

| Group | Files |
|---|---|
| G1 the change and its neighbors | `test_ad1442_must_know_list`, `test_ad741_config_api`, `test_ad741_integration`, `test_ad1351_crew_model_profile`, `test_ad1351_s2_judges_crew_set`, `test_ad468_runtime_configuration`, `test_bf911_protected_config_write_refusal`, `test_new_crew_auto_welcome` |
| G2 the setting | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1270e2g_crew_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers`, `test_bf_codebase_index_config_models`, `test_codebase_index`, `test_ad1355_birth_chamber_removed` |
| G3 the audit log and a start | `test_ad1278_audit_durability`, `test_ad456d_audit_log_persistence`, `test_ad456_security_infrastructure`, `test_ad1270a_startup_receipts`, `test_ad641d_deliberation`, `test_bf235_stale_identity_cache`, `test_bf906_crew_enrollment_boot`, `test_issue1419_failed_start_rollback`, `test_ad1195_durable_event_seam`, `test_bf927_boot_claims` |
| G4 the tests that read `finalize.py` by path or by `inspect.getsource` | `test_ad1130_outcome_only_room_trust`, `test_ad1156_plan_mode_scope`, `test_ad1198_a2a_peer_identity`, `test_ad1248_slice_a_gaps`, `test_ad1270_boot_camp_lifecycle`, `test_ad1270_boot_camp_orientation`, `test_ad1270_boot_camp_tracker_retired`, `test_ad1270_working_memory_cognition`, `test_ad1273_agent_rehydration`, `test_ad1296_working_dir_ownership`, `test_ad1337_executor_seam`, `test_ad1337_reflect_route`, `test_ad1337_render_seam`, `test_ad1341_s5_continuous_promotion`, `test_ad1343_stop_seam_inventory`, `test_ad1346_admission_egress_census`, `test_ad1346_admission_service`, `test_ad1346_admission_store_writes`, `test_ad1378_s0_turn_provenance`, `test_ad1379_s2_idleness_is_reported_in_shadow`, `test_ad1393_s1b_cycle_posts`, `test_ad1393_s3a_shadow_attention_policy`, `test_ad1427_s2a_divergence_conflicts`, `test_ad1438_ward_room_read_shadow`, `test_ad541d_guided_reminiscence`, `test_ad637z_nats_cleanup`, `test_ad654d_internal_emitters`, `test_bf106_dreaming_di`, `test_bf1174_saved_read_position`, `test_bf745_mcp_credentials_survive_restart`, `test_bf753_browser_wiring_keeps_the_workbench`, `test_bf789_dispatcher_authorization`, `test_bf791_bf792_bypass_egress`, `test_bf811_dispatcher_delegate_identity`, `test_bf875_mcp_inbound_auth`, `test_bf876_a2a_inbound_auth`, `test_bf941_fresh_start_window`, `test_counselor_therapeutic`, `test_issue2116_g1_slot_resolver`, `test_phantom_api_precheck_method_calls` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1433_eventtype_declarations`, `test_ad1195_eventlog_pair_freeze`, `test_bf781_isolation_claims`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad1234_captain_card_contract`, `test_ad680_public_runtime_api`, `test_bf908_crew_scope_token`, `test_bf941_cold_start_detector`, `test_ad1270e2e_operations_models`, `test_ad1337_per_run`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_ad685d_phantom_field_name`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_egress_sinks`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_build_test_sink`, `test_ad1346_admission_subprocess_plumbing`, `test_ad1346_admission_ticket_issue`, `test_ad1346_admission_ticket_sinks` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/`.** (1) `finalize.py` by name in quotes or after a slash, and `getsource(` of the module or the function; the matching lines were read. A test that only names the file in a comment or a docstring (for example `test_ad1286_wiring`, `test_bf1055_mention_task_event`) is left out. (2) `routers/config.py`, `"config.py"` after a path, `crew.py"`, `"ward_room"` in a path, and `glob("*.py")` over `config_models`. `routers/config.py` is read by path in `test_ad741_config_api` and named in `test_ad1351_crew_model_profile` and in the file-write census. (3) The test files that call `src_sources` of `ad1346_effect_census.py`, that walk or count the whole package through `ad1343_seam_census.py`, or that run the phantom helper over the real source: they are in G4 and G5.

**What it does not cover.** The groups are a choice, not the full set of readers of the changed files. About a hundred `rglob("*.py")` lines in `tests/` walk a source tree; G5 holds the ones I judged able to see a new module, name or audit entry, and I did not read each of the others for what it asserts. A test that asks `ad1343_seam_census.py` for one named function only (`test_ad1302_s1_claim_currency`, `test_ad1346_admission_shadow_recorder`, `test_ad1346_admission_ticket_offers`) is left out as well. A reader that builds its path in another way is not found by these searches. The broad gate runs them all.

**Rigs that run the whole `finalize_startup` with a stand-in runtime and config.** By reading, the new call notes an empty list there and raises nothing. No test asserts that, and a green group does not show it:

| File | What it shows |
|---|---|
| `test_new_crew_auto_welcome` (four tests) | the function returns, and the welcome thread, which is posted after the new call, is asserted |
| `test_ad1270a_startup_receipts` (`test_a_finalization_publishes_its_receipts_on_the_runtime`) | the function returns, with a real `SecurityInfraConfig` |
| `test_bf235_stale_identity_cache` (`test_stasis_resume_clears_standing_orders_cache`) | nothing about the new call: the test swallows every `Exception` and checks a call that comes earlier |
| `test_ad641d_deliberation` (`test_runtime_deliberation_protocol_is_none_when_disabled`) | nothing: the test is skipped (BF-657) |

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_config_reference.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`; `gen_ad_ledger.py --check` (C2). If another generated document is out of date, stop and report which. The settings snapshot of the UI's end-to-end tests is left alone, as in AD-1440.

**Reviewer's checklist (properties to verify).** (a) No path but the config file changes the list, and the refused patch reaches neither the file nor the running config. (b) AD-1351's field gets the same answer as before when it is patched alone. (c) `must_know.py` reads no store, no setting and no clock, and imports the vocabulary only. (d) For each poster in the table of 2.3 the rule gives the kinds the table says, for each room it names. (e) No input gives `departure` or `major_decision`. (f) The trace runs after the earlier entries are loaded and before anything else that depends on it (nothing does), and no failure of it stops a start. (g) Nothing in `src/` reads the list to act on it. (h) `config/system.yaml` is unchanged. (i) No text claims that the ship verifies who edited the file, that an entry is certain to reach the disk, or that the default is approved.

## 8. Pull request paragraph

> **The Captain's must-know list is a declared setting, and code says which Ward Room threads are on it. Nothing acts on the list yet.** `ward_room.must_know_kinds` names kinds out of six: alert, all_hands, captain_announcement, arrival, departure, major_decision. All six are the default: the recommended start, not yet approved by the Captain. An unknown or repeated kind stops the load. `ward_room/must_know.py` classes a thread from its author, callsign, title, mode and channel, with no model and no I/O. The author id `captain` is not enough, because code posts alerts, promotion notices, teaching messages and game challenges under it. No thread is classed as a departure or a major decision, because no record says that it is one.
>
> Only the config file sets the list. The settings route answers 400 `file_only_field` to everyone, `/config set` does not know the field, and the agents' file tools refuse the file (BF-911). The ship does not verify who edits the file (#2322). At a start, one entry is appended to the audit log if the kinds or their source changed: the first start notes the default. That is best effort: with the audit log off there is no entry, without a store the entry is lost at the stop, and either way a warning is logged and the start goes on. The entry says that the list changed between two starts, not who edited the file.
>
> Three existing test files change in one place each, to name the new setting.
>
> AD-1442. Refs #2336.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **The three acceptance lines are met, the third as it is read below, and this issue ends here. The list is a recommended start that the Captain has not approved, and nothing acts on it yet.**
>
> - **The list has a default, and an unknown kind is refused.** `ward_room.must_know_kinds`, six kinds. The ship does not start on a file that names an unknown kind or one kind twice.
> - **An item on the list is whole-ship, and one that is not is not.** `ward_room/must_know.py` decides from the thread's own columns, never by a model. #2318, #2323 and #2311 call it.
> - **"A change by anyone but the Captain is refused" is read as: nobody but whoever controls the config file can change the list, and that file is on the Captain's machine.** This is the Architect's reading, and you can overrule it. Nobody can change the list through the settings route, by `/config set` or with an agent's file tool. The Captain edits the config file. The ship does not verify who edited it: whoever can write that file can change the list, and whether an approved shell command could was not checked. A verified Captain mode is the work of #2322, as this issue says.
> - **The trace is best effort.** At the next start a changed list is appended to the audit log, with the kinds and whether they are the default or the file's. With the audit log off there is no entry; without a store behind it, or if the store fails before the stop, the entry is lost, and the next start with a working log notes the list again if it differs from the last entry it finds.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Limits.** A post under the Captain's name is taken at its word until #2322. Departures and major decisions are on the list without a source, so no thread counts as either.
>
> **For the Captain: two decisions, neither urgent.**
>
> 1. **Approve the list** before #2318 is turned on, and before the slice of #2323 that never prunes must-know items is merged. Recommended: all six. One point to weigh: `all_hands` covers every thread in that channel, those of the crew and their replies too, so #2323 would never prune them. The narrower choice leaves `all_hands` out and keeps alerts, your announcements and arrivals wherever they are posted; the weekly volume of All Hands is worth measuring first. To approve, write the list under `ward_room:` in `config/system.yaml` and restart, for example `must_know_kinds: [alert, all_hands, captain_announcement, arrival, departure, major_decision]`. The audit log then notes the source as `file`.
> 2. **Say what marks a major decision.** Recommended: nothing until you name a mark. It is not guessed from what is said.

The orchestrator then ends #2336, ticks its line on #2310, writes decision 1 as a condition on #2318 and #2323, and leaves this note on #2322:

> From #2336 (AD-1442): the must-know list is set in the config file only, and the ship does not verify who edited that file. When the verified Captain mode exists, decide whether a change of the list should go through it. Until then every other path refuses a change.

## 10. Acceptance criteria

- [ ] **Issue line 1:** the list has a default, and an unknown kind is refused (T-1: `test_the_default_is_the_declared_vocabulary`, `test_a_list_the_vocabulary_does_not_allow_stops_the_load`).
- [ ] **Issue line 2:** an item on the list is whole-ship, and one off it is not (T-1: `test_an_item_on_the_list_is_whole_ship_and_one_off_it_is_not`, `test_each_rule_reads_what_its_poster_writes`).
- [ ] **Issue line 3, as 2.4 reads it:** nobody but whoever controls the config file can change the list; every other path that 2.4 names refuses it (T-1: `test_the_settings_route_refuses_the_list_and_leaves_the_file`, `test_an_agents_file_tools_and_the_config_command_cannot_set_the_list`). The editor's identity is not verified. The orchestrator has recorded this reading on #2336 before the merge.
- [ ] **Scope 3:** with the audit log on and its store working, a changed list leaves an entry at the next start (T-1: `test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more`, `test_a_started_ship_notes_its_list_and_a_change_at_the_next_start`); without them the start says so and goes on (T-1: `test_without_an_audit_log_the_start_goes_on_and_says_so`, `test_without_a_store_the_entry_is_in_memory_and_the_start_says_so`).
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eleven paths: this contract, four under `src/`, two under `docs/`, four under `tests/`. `config/system.yaml` and `config-profiles.yaml` are not among them.
- [ ] The two generated documents changed as section 3 says and in nothing else.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2336 is ended by the orchestrator after the merge, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 12 SEARCH/REPLACE blocks: 7 in `src/` (S-1 three, S-3 two, S-4 two), 3 in `tests/` (T-2 one, T-3 one, T-4 one) and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-2, T-1). Paths: eleven in C1, four in C2, fifteen in all. Generated files in C1: two (`docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`). Date placeholders 2 in the tracker blocks. T-1 22 functions, 56 cases (54 red, 2 green on the base); mutants 30 (M1 to M30; every anchor is one line), control 1, slow 0. Focused groups 6 (G1 to G6).

**Batching:** it stands alone, one gate and one pull request, after AD-1440's merge.

## 11. What this does not change

What the crew or the Captain is shown; retention and the prune; who may read what; how alerts, notices and arrivals are posted; the other settings and their routes; the audit log's own code; `config/system.yaml`. The one effect at a start is the entry of 2.5.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `a77721e4294f39cfc54ee37e839e665352a0c803`, tree `b244b704979182f4f8382e627d075d3ae817f63d`)

Files that differ between the worktree (`106281711`) and the tip were read with `git show` at the tip. For the others the worktree file was read, after `git diff --stat` between the two commits showed no change to it.

| Claim | Evidence (file: search string) |
|---|---|
| The last field of `WardRoomConfig`; its module imports nothing from `probos` | `config_models/crew.py`: `room_listing_enabled: bool = Field(`; the import lines `:8-14` |
| A vocabulary declared in that module and imported from it elsewhere | `config_models/crew.py`: `VISITOR_CAPABILITIES`; `visiting_officers.py`: `from probos.config_models.crew import` |
| Neither package is in the layer map | `tests/test_layer_boundaries.py`: `LAYER_MAP = {`; `_get_layer` returns `LAYER_MAP.get(package)` |
| The refusal of a file-only field, and where it stands | `routers/config.py`: `file_only_field`, above `current = runtime.config.model_dump` |
| A null section reaches validation, not the file | `routers/config.py`: `new_cfg = SystemConfig(**merged)`, status 422 |
| The app makes two directories under the runtime's data directory | `api.py`: `getattr(runtime, "_data_dir", None)`, `_model_path.mkdir(parents=True, exist_ok=True)` |
| A bad file stops the start | `__main__.py`: `def _load_config_with_fallback`; `config.py`: `return SystemConfig.model_validate(drop_null_sections(raw))` |
| A missing `ward_room` section leaves the field unset | `config.py`: `ward_room: WardRoomConfig = WardRoomConfig()` |
| `/config set` knows four fields | `runtime_config_service.py`: `return False, f"unknown field: {field_id}"`, four `field_id=` lines |
| The agents' writers ask BF-911 | `agents/file_writer.py`, `cognitive/swe_harness/tools.py`, `skill_framework.py`: `protected_write_refusal(` |
| Where the audit log is built and its entries loaded | `startup/finalize.py`: `runtime.audit_log.entries.extend(loaded)`, `runtime.audit_log.attach_persistence(persistence)`; `runtime.audit_log = None` when off |
| The load is bounded | `startup/finalize.py`: `limit=config.security_infra.audit_max_entries`; `config.py`: `audit_max_entries: int = 10_000` |
| An entry reaches the store by the writer, and a stop drains it | `security/audit.py`: `def _schedule_persist`, `async def drain`; `startup/shutdown.py`: `_drain_audit_log` |
| Whether a store takes entries, which is not whether it commits them | `security/audit.py`: `def durable_stream_open` ("silent about commitment") |
| The limit bounds the load and not always the memory | `security/audit.py`: `_enforce_cap` (`if cap <= 0:`, `memory keeps growing`); `load_entries` (`if limit and limit > 0:`, else every row) |
| The issue leaves the verified Captain mode to #2322 | `gh issue view 2336`: "Not in this issue" |
| Mutation anchors are single lines by the standing rule | `docs/development/engineering-principles.md:44`: `Single-line anchors only` |
| `if audit_log is None:` is new in `finalize.py` | `git show` of the file at the base, `grep -c`: 0 |
| An alert's author, callsign, tag and channel | `ward_room_router.py`: `# Post as Ship's Computer`, `get_channel_by_type("ship")`; `bridge_alerts.py`: `class AlertSeverity` |
| The names and types of the default channels | `ward_room/channels.py`: `# Ship-wide channel`, `# AD-412`, `# AD-526a` |
| The first `ship` channel is All Hands | `ward_room/channels.py`: `WHERE channel_type = ?`, `archived = 0 OR archived IS NULL`, `LIMIT 1` without an order; All Hands is inserted first; `ward_room/models.py` declares no index on `channels`. A reading: the router cases of T-1 and M21's alert cases need it, and assert it |
| An INFO alert can have no department | `bridge_alerts.py`: `alert_type="agent_quality_low"`, `department=None`; `ward_room_router.py`: `alert.severity == AlertSeverity.INFO and alert.department` |
| A Ready Room session goes to a configured room, or to none | `config_models/crew.py`: `wardroom_channel_id: str = "ready_room"`; `sessions.py`: `channel_id=self._channel_id`, and a warning when `create_thread` raises; `ward_room/threads.py`: `not found` |
| NATS: the default is read at import, a new `NatsConfig` reads the variable | `config.py`: `validate_default=True`, `os.environ.get("PROBOS_NATS_ENABLED")`, `nats: NatsConfig = NatsConfig()`; `tests/conftest.py`: `setdefault("PROBOS_NATS_ENABLED", "false")`; `startup/nats.py`: `if not config.nats.enabled:`, `recreate_stream` |
| The Captain's post from the screen | `ui/src/components/wardroom/WardRoomThreadList.tsx`: `author_id: 'captain'`, `author_callsign: 'Captain'` |
| The notices that code writes as `captain` | `experience/commands/commands_procedure.py`: `author_callsign="captain"` (three); `routers/procedures.py`: the same (one) |
| The game challenge | `recreation/service.py`: `[Challenge] Captain challenges` |
| The two arrivals | `agent_onboarding.py`: `title=f"Welcome Aboard`; `startup/finalize.py`: `title="New Crew Aboard"`, mode `discuss` |
| Why there are two | the Ward Room is attached after the first agents are wired, so those who join at a start are named by the second thread: `startup/finalize.py`: `Batched auto-welcome for newly commissioned crew` |
| "Fresh Start" names no member | `startup/crew_start.py`: `FRESH_START_TITLE` |
| The author comes from the request | `routers/wardroom.py`: `author_id=req.author_id` |
| The profiles document is about booleans | `scripts/check_config_profiles.py`: `elif annotation is bool:` |
| A tuple adds one leaf for each value | `scripts/check_config_facade.py`: `def flatten_dump`, `isinstance(value, list)` |
| A tuple is a list in the two dump tests | `tests/test_ad1270e2g_crew_models.py`: `model_dump(mode="json") == EXPECTED_DUMPS[name]`; `tests/test_ad1152_agentic_correlation.py`: `def _captured_path_representation` |
| The counts of the facade | `config-facade-baseline.yaml:50-51` (1943 and 1946); `tests/test_ad1270e1_config_facade.py:1620` |
| Two starts over one data directory in one test | `tests/test_bf906_crew_enrollment_boot.py`: `second = await _boot(data_dir)` |

## 14. Absence Verified (2026-12-31)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing reads or names the list yet; the names are new | `grep -rn` for `must_know`, `MustKnow`, `MUST_KNOW`, `is_whole_ship` and `_FILE_ONLY` in `src`, `tests`, `scripts`, `config`, `ui/src` and `docs/development` (`.py`, `.yaml`, `.ts`, `.tsx`, `.md`); then the same over the added lines of `git diff 106281711` to the tip | no hit; 0 lines | yes |
| Nothing marks a major decision | `grep -rniE "major.decision"` in `src/probos`, `ui/src` and `config` | no hit. My consult of the same day searched wider and found narrow approvals, queues and one agent's working memory; that search was cut at 120 hits | yes for the words; for a record under another name, as far as that search went |
| No record says that a crew member left | `grep` for `AGENT_REMOVED`: emitted in `substrate/registry.py` for any agent, in the live-only list of `event_persistence.py`, heard by the quartermaster. `grep -rliE "departure` or `decommission"` in `acm.py`, `ward_room`, `startup`, `agent_onboarding.py` and `event_registry` | `acm.py` only | yes: no poster writes a thread for it (next row) |
| No other thread is opened as `captain` | `grep -rnE "\.create_thread\("` in `src/probos` (38 calls), each author read; the added lines of the diff to the tip | the posters of 2.3. `create_multi_agent_thread` would be one and has no caller; the rest post as `system` or as a crew member | yes |
| No other writer of the config file in the running ship | `grep` for `safe_dump(`, `_write_yaml_atomic` and `config_path` in `src/probos` | `routers/config.py` writes it. `__main__.py` and `provider_setup.py` write config files for commands that a person runs in a terminal | yes for the running ship; an approved shell command was not checked |
| No other place reads `PROBOS_NATS_ENABLED` in `src` | `grep` for the name in the `.py` files of the worktree | `config.py` only (the validator and its description) | yes; `git diff --stat` from the worktree to the base lists no change to `config.py` |
| No later test file of the base is a missed reader | `git show` at the base of the five test files that the worktree lacks (`test_ad1439_trust_history`, `test_ad1440_look_into_an_open_room`, `test_bf1175_oracle_results_are_masked`, `test_bf1179_each_episode_counts_toward_trust_once`, `test_bf1180_retention_counts_the_time_the_ship_ran`), `grep` for `glob(`, `finalize`, `getsource`, `src_sources` | two hits of `glob(` over an archive directory; one file imports `finalize` and replaces `finalize_startup` | yes: none scans the source |
| No architecture baseline row for the changed files | `grep` for the three paths in `docs/development/architecture-baseline.yaml` | no hit | yes |

**Not verified:** I ran nothing, so every result above is a reading. I read no live data: how many All Hands threads a week there are is not known. That `wire_agent` gets as far as its announcement with a real Ward Room, and that two whole starts with this config stay within the test's time limit, are readings from the tests that do nearly the same.

**Existing names that hold one of the letter groups this contract avoids:** `pytest.LogCaptureFixture` in T-1, a name of the library, and the test file `test_issue2116_g1_slot_resolver` in G4.

## 15. Prior Art and Blind Spots

Two outside searches. Mattermost can keep pinned posts out of its retention, and sets retention for a team or a channel ([data retention policy](https://docs.mattermost.com/administration-guide/comply/data-retention-policy.html)). **Adopted:** the exception is declared by an administrator and is not guessed. **Rejected:** a mark on each post (`pinned`), because the issue asks for kinds, and in the Ward Room any caller may pin. Work on what each agent should know shows that teams of agents fail when what matters to all is held by a few ([arXiv 2505.11556](https://arxiv.org/pdf/2505.11556v3), read from the search result only). **Adopted from it:** nothing beyond the aim; the list says what is for everyone, and #2318 shows it. From inside: AD-1351 (a file-only field), BF-903 (a vocabulary in the model's module), AD-1278 (the audit log), BF-911 (the file guard), AD-442 and BF-102 (the arrivals); `docs/research/crew-belief-consistency.md` on common ground. `docs/research/reference-projects.md`: judged at 2026-12-31, no listed project was examined, because none is about a declared list of notices; considered, deferred.

- **All Hands is broad.** A crew member's reply there is whole-ship. That is what the issue names, and the reason the Captain weighs it before the prune follows the list.
- **The rules read text that posters write.** A new title or callsign in a poster changes a kind without an error here. Five posters are held by tests that run them; the screen's callsign and the title of `New Crew Aboard` are held by their own tests.
- **A post by the API without a callsign** is no announcement, because the field is empty by default. In All Hands it is `all_hands` all the same.
- **An alert's update that cannot go into its thread** opens a new thread with the same tag, so it is an alert too.
- **A thread's mode can change.** A Captain's thread that is set to `announce` later becomes an announcement, and the other way round.
- **A fresh data directory** has no earlier entry, so its first start notes the list again.
- **A list that the ship noted and the Captain then took out of the file** is noted as `default`, so leaving the approval is visible as well.
- **A tampered audit store:** the start warns that the chain does not verify (AD-456d) and the comparison still uses the newest entry it loaded.
