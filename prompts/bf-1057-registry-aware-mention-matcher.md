# BF-1057 slice 1: an @mention of a callsign with an apostrophe, a space or a hyphen names that callsign in the Ward Room (#2142)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Number:** BF-1057, allocated in the issue title (#2142). Re-checked here: `git log --all -i --grep=BF-1057` returns nothing. A Grep for `BF-1057` over this worktree (main `bbaf0ef0`) finds, besides this prompt, one line: `docs/development/open-ads-report.md:32` (`| BF | **BF-1056** | **BF-1057** | ...`), the generated report's next-free BF number, which is not a use. No commit, other prompt file or tracker entry used BF-1057 before this prompt; #2142's title is its only allocation, so there is no numbering collision. (Round 1, F3: this line used to say the Grep found no file.)
**Status:** BF-1055 and BF-1056 are merged (pull request #2144, merge commit `bbaf0ef0`, whose tree equals the F1+F2 head's tree `64427d91`); built on that main. Its own branch and pull request (the Architect's decision recorded on #2142).
**Base read:** the F1+F2 head `f576a881dd6b8b74745e14e9f56e99fb8fb64fdf` (main `bdc031d8` plus BF-1055 and BF-1056), read with `git show f576a881:<path>`. Every line number below is of that head. The build runs on main after the merge, where the oracle re-verifies each anchor; F1+F2 change none of the lines this prompt cites except as stated (BF-1056's `max_responders` line is context in P-TH-3).
**Dependencies:** BF-1055 (removed `ThreadManager._callsign_registry`; added `WardRoomService.attach_callsign_registry`) and BF-1056 (P-TH-3's context line).
**Estimated tests:** 12 new test functions, 45 collected (`tests/test_bf1057_registry_aware_mentions.py`). No existing test is edited, deleted or skipped.
**Scope:** slice 1 of #2142, one commit. Files: `src/probos/ward_room/models.py`, `threads.py`, `messages.py`, `service.py` (about 25 production lines), the new test file, `PROGRESS.md`, `DECISIONS.md` and the ledger the generator writes. No router, `crew_profile.py`, config, event type, route or `ui/` change.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for the four source files, `PROGRESS.md` and `DECISIONS.md`. The blocks are LF and ASCII; match after normalising line endings.
**Design verdict:** `Design: holds: every reader of the mentions payload resolves each entry through CallsignRegistry.resolve, which lowercases and looks up the whole callsign (crew_profile.py:753; router :635-636, :980-981, :1068-1069), so a producer that returns "O'Brien" instead of "O" is all the consumers need; the producer is the only half that is wrong.`

---

## 1. Problem

`extract_mentions` (`ward_room/models.py:191-196`) reads an @mention with `_MENTION_PATTERN = re.compile(r'@(\w+)')`. `\w` does not match an apostrophe, a space or a hyphen, so `@O'Brien` gives `O` and `@Number One` gives `Number`. Neither resolves (`CallsignRegistry.resolve`, `crew_profile.py:747-771`, looks up `callsign.lower()` whole at `:753`).

Two Ward Room producers put that list in their event: the thread-created event (`threads.py:536`) and the post-created event (`messages.py:283`). The post path reads it a second time for the AD-453 mention links (`messages.py:290-296`, linked at `:466-480`). No other `src/` code calls `extract_mentions` (A1).

The readers resolve each entry: the router's targets (`ward_room_router.py:521`, `:528` into `find_targets` `:978-987` and `find_targets_for_agent` `:1066-1071`), the router's `was_mentioned` set (`:631-638`, sent at `:761`) and the NATS priority header (`startup/communication.py:489-493`, which looks for `"captain"`).

**Reproduced** (the issue, executed 2026-12-13 by the orchestrator through the real stack, not re-run here): a Captain thread `@O'Brien status of your last task?` notifies all four agents in the channel with `was_mentioned=False`; `@Tucker ...` notifies Tucker alone with `True` (BF-016a, `:985-987`).

**Default crew** (`config/standing_orders/crew_profiles/*.yaml` line 2, A8): fifteen callsigns. Two have a character `\w` does not match: `O'Brien` (`operations_officer.yaml`) and `Number One` (`architect.yaml`). None has a digit, a trailing period or a trailing hyphen. None is a prefix of another (`Forge` is a suffix of `LaForge`). The naming ceremony accepts `^[A-Za-z][A-Za-z' -]{0,18}[A-Za-z]$` (`agent_onboarding.py:711`), so a chosen name starts and ends with a letter and may hold apostrophes, spaces and hyphens.

**Issue premises checked** (#2142, read 2026-12-13):
- (a) Line numbers at this head: `threads.py:536` (issue: `:542`, `:547` before BF-1055), `messages.py:283` and `:291` (issue: `:285`, `:294`). The router readers are still `:521`, `:528`, `:633`; `communication.py:489` holds.
- (b) "The matcher lives on `CallsignRegistry`". Disagreed, D3: the matcher is `extract_mentions` itself and the registry supplies the callsigns through its existing `all_callsigns()` (`crew_profile.py:776-778`). No `crew_profile.py` change.
- (c) `CallsignRegistry` keeps no longest-first list (A9). `all_callsigns()` returns `{agent_type: display callsign}` in insertion order: profile files in name order (`:719`), and `set_callsign` (`:790-797`) replaces a type's value in place.

## 2. Solution

`extract_mentions(text, known_callsigns=None)` gains an optional vocabulary. With one, each `@` first tries those callsigns, longest first and ignoring case, and takes one only when a non-word character or the end of the text follows. Otherwise it reads `@word` as before. The Ward Room passes the bound registry's callsigns. `ThreadManager` gets the registry back through the one call `startup/finalize.py` already makes (`:6047-6050`).

The router, `communication.py` and `crew_profile.py` are not changed. The payload stays a `list[str]`.

| Writer | What it gives after the change |
|---|---|
| Captain thread or reply naming `@O'Brien` / `@Number One` | `["O'Brien"]` / `["Number One"]`: BF-016a notifies the named member alone, marked mentioned (S1). Before: every subscribed agent, unmarked |
| Agent post naming `@O'Brien` | `["O'Brien"]`: he is a direct target marked mentioned, and the AD-453 link names him (S4). Before: no mark, no link |
| AD-1347 `_announce` (`agent_work_runner.py:780`) naming `@O'Brien @Tucker` | both named and marked; with BF-1056's cap of 2, the two named take the two slots (S7). Before: O'Brien's slot went to the first subscribed peer in registry order, unmarked (BF-1056 blind spot 1) |
| AD-1347's other notices that write `@<callsign>` lists (`agent_work_runner.py:524-525`, `:564-566`, posted through `_post` -> `create_post`, `:800-806`) | the same whole callsigns; by reading, not tested |
| Any writer naming a single-word callsign, `@captain`, or a name the registry does not know | the same list as before (U1, U2, S3) |

**Heavier designs rejected (one line each):**
- Widening the regex to `[\w' -]+`: `@Tucker's report` would give `Tucker's` and `@O'Brien check` would give `O'Brien check`; any fixed class guesses where a name ends, which only the roster knows.
- A matcher method on `CallsignRegistry` (the issue's wording): `crew_profile.py` would import `probos.ward_room.models`, whose package `__init__` imports `WardRoomService` (`ward_room/__init__.py:3-14`), or keep a second copy of the grammar. `all_callsigns()` already gives the vocabulary.
- Encoding the member's id in the text at compose time (an autocomplete token): a new protocol for the HXI and every agent writer; slice 1 needs none.
- Normalising curly apostrophes and repeated spaces: no test shows a writer produces them; considered, deferred (blind spot 3).

## 3. Decisions

- **D1 (the grammar).** At each `@`, the vocabulary's callsigns are tried longest first (ties by case-folded text), ignoring case, each literally (regex-escaped), and one is taken only when the next character is not a word character or the text ends. A longer callsign that fails that check gives way to a shorter one that passes, and only then to `@word`. Each mention is returned as written in the text, in text order, repeats kept (the `@word` reading already keeps both). Empty callsigns are dropped. A multi-word callsign matches its own spacing only.
- **D2 (compatibility).** With no vocabulary, or an empty one, `extract_mentions` is exactly `_MENTION_PATTERN.findall(text)`. Its existing callers and the public-API pin (`tests/test_public_apis.py:584-585`) see no change. The event payloads stay `list[str]`.
- **D3 (the vocabulary).** The Ward Room passes `callsign_registry.all_callsigns().values()`: every callsign the registry maps, whether or not its agent is alive, read at each creation. A name chosen at the naming ceremony after boot (`set_callsign`) is read whole at once. A named member who is not alive is still named in the payload, and the router finds no live id for him, exactly as for a single-word callsign today (S6). The matcher is `extract_mentions` (rejected design 2).
- **D4 (the wiring).** `ThreadManager` gets `attach_callsign_registry`, and `WardRoomService.attach_callsign_registry` forwards to it and to `MessageStore`. This re-adds `ThreadManager._callsign_registry`, which BF-1055 D2 removed because the mention TaskEvent was its only use. The new use is reading mentions; the manager still holds no dispatcher, and BF-1055's S1 test (`not hasattr(cls, "attach_dispatcher")`) still holds. `MessageStore._after_post_commit` reads the mentions once, for the event and the links. Unbound (tests that bind nothing; boot before `finalize.py:6050`), both read `@word` as before (S5).

The commit message, the PR text and both tracker entries point to D1-D4; they do not restate them.

## 4. Consumers

| Consumer | What it must accept | Evidence |
|---|---|---|
| Router targets, Captain path | a whole callsign; resolved case-insensitively | `ward_room_router.py:519-523` -> `find_targets` `:978-987` |
| Router targets, agent path | the same | `:524-529` -> `find_targets_for_agent` `:1066-1071` |
| Router `was_mentioned` | the same | `:631-638`, sent `:761` |
| NATS priority header | `"captain"` among the entries, lowercased | `startup/communication.py:489-493`; `@captain` still reads `captain` (U2) |
| AD-453 mention links | the post's mentions, read once | `messages.py:290-296`, `:466-480` |
| HXI store, `cycle_posts.py`, events.db | the payload unchanged in shape | BF-1056 section 4 (same keys, same types) |
| Tests that call `extract_mentions` without a vocabulary | identical output | `tests/test_ward_room_agents.py:35`, `:40`; `tests/test_bf212_game_move_notification.py:12`, `:18`, `:27`, `:35` (D2) |
| Tests that bind a registry into the Ward Room | identical output for their bodies | A3: they mention single-word callsigns only, or bind a `MagicMock` whose `all_callsigns()` iterates empty, or `None` |

## 5. Tests

**New file `tests/test_bf1057_registry_aware_mentions.py`** (full code in section 6, P-T1). The pure cases call `extract_mentions`. The seam cases follow BF-1056's fixture (`tests/test_bf1056_thread_creation_responder_cap.py`): the real `WardRoomService` on `tmp_path`, the real `WardRoomRouter`, the real `CallsignRegistry` over the default profiles, bound into the Ward Room as `finalize.py` binds it. Five stand-ins sit in Tucker's department channel: O'Brien, Number One, Tucker, Worf and Rahda. Earned agency is off in `SystemConfig()`. A `MagicMock` Hebbian router records the AD-453 links.

| Id | Test | Holds |
|---|---|---|
| U1 | `test_without_known_callsigns_the_word_reading_is_unchanged` (6 texts) | D2: no vocabulary, `None`, `[]`, an empty iterator or an empty generator give exactly `_MENTION_PATTERN.findall` |
| U2 | `test_the_crews_callsigns_are_read_whole` (19 texts, default crew) | D1: apostrophe, space, case, possessive, end of text, punctuation, hyphen after, word character after, double space, a callsign that begins a longer word, unknown names, text order, repeats, adjacency, an address |
| U3 | `test_a_callsign_that_is_a_prefix_of_another_is_read_longest_first` (6 texts) | D1: longest first; a longer callsign that fails its boundary gives way to the shorter callsign, not to `@word`; hyphen; the vocabulary is given shortest first, so the order is the matcher's own |
| U4 | `test_the_vocabulary_is_read_literally_and_empty_names_are_dropped` (3 cases) | D1: an empty callsign is not matched at every `@`; `.` in a callsign is literal. P-MO-2's `Iterable[str]`: each case is also read from a one-shot iterator and a generator, which give the list's reading (the vocabulary is traversed once, M27); case 3 names the vocabulary's first callsign |
| S1 | `test_a_captain_thread_naming_one_member_notifies_that_member_alone` (O'Brien, Number One, Tucker's) | **The issue's acceptance across the seam**: the real `create_thread` emits the whole callsign; the real router notifies that member alone, `was_mentioned=True` |
| S2 | `test_a_callsign_that_is_a_prefix_of_another_names_the_one_written` (2 bodies) | Rahda renamed `Number`: `@Number One, ...` notifies Number One alone; `@Number, ...` notifies Rahda alone |
| S3 | `test_an_unknown_name_falls_back_to_the_word_and_names_no_one` | `@Picard's` gives `["Picard"]`; the Captain thread names no one, so all five are notified unmarked |
| S4 | `test_an_agent_post_naming_obrien_marks_him_mentioned_and_links_him` | The post path: Worf's reply `@O'Brien ...` gives `["O'Brien"]` in the event, an AD-453 link to O'Brien, and a notice to O'Brien marked mentioned (the peers unmarked) |
| S5 | `test_a_ward_room_with_no_callsign_registry_reads_words_as_before` | D4 unbound: the thread and the post read `["O"]` and `["Number"]` |
| S6 | `test_a_named_member_who_is_not_alive_is_named_but_not_notified` | D3: the payload names O'Brien; he resolves to no live id, so the thread routes as one naming no one, to the four others. Then a Captain post `@O'Brien ...` in the thread: its event's mentions are `["O'Brien"]` (the post path's vocabulary is every mapped callsign too, M26) |
| S7 | `test_a_work_notice_naming_obrien_gives_him_his_named_slot` | AD-1347's shape (Ship's Computer, `@O'Brien @Tucker`, cap 2): exactly those two, both marked |
| S8 | `test_a_callsign_chosen_after_the_registry_is_bound_is_read_whole` | D3: `set_callsign("security_officer", "Mister Worf")` after binding; `@Mister Worf, report.` notifies Worf alone, marked. Then a Captain post `@Mister Worf, ...` in the thread: its event's mentions are `["Mister Worf"]` (the post path reads the vocabulary at each creation too, M25) |

**Focused command** (Builder, after the slice):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1057_registry_aware_mentions.py tests/test_ward_room_agents.py tests/test_bf212_game_move_notification.py tests/test_public_apis.py tests/test_bf1055_mention_task_event.py tests/test_bf1056_thread_creation_responder_cap.py tests/test_ad654d_internal_emitters.py tests/test_bf925_silent_guards.py tests/test_bf1020_s4_notification_replies.py tests/test_ad628i_drill_due_checker.py tests/test_ward_room.py tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_store_census.py -q -n 0
```

After the new file: the `extract_mentions` callers without a vocabulary (`test_ward_room_agents.py`, `test_bf212_...`), the public-API pin, the five files that bind a registry into the Ward Room (A3), the thread and post events (`test_ward_room.py`), and the two AST censuses over `service.py`, `threads.py` and `messages.py` (A7).

## 6. Implementation

### Section 1: `src/probos/ward_room/models.py`

**P-MO-1** (`:5-6`)

SEARCH:
```python
import re
from dataclasses import dataclass, field
```
REPLACE:
```python
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
```

**P-MO-2** (`:191-196`)

SEARCH:
```python
_MENTION_PATTERN = re.compile(r'@(\w+)')


def extract_mentions(text: str) -> list[str]:
    """Extract @callsign mentions from text."""
    return _MENTION_PATTERN.findall(text)
```
REPLACE:
```python
_MENTION_PATTERN = re.compile(r'@(\w+)')


def extract_mentions(text: str, known_callsigns: Iterable[str] | None = None) -> list[str]:
    """Extract @callsign mentions from text, in the order they appear, each as written.

    BF-1057 (#2142, D1-D2): with ``known_callsigns`` (the callsign registry's callsigns), each ``@`` first tries those
    callsigns, longest first and ignoring case, and takes one only when a non-word character or the end of the text
    follows it: ``@O'Brien`` and ``@Number One`` name those callsigns, ``@Tucker's`` names Tucker, and ``@Tuckerman``
    does not. Where none matches, and with no ``known_callsigns``, ``@word`` is read (``@captain``, a name the registry
    does not know).
    """
    names = sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))
    if not names:
        return _MENTION_PATTERN.findall(text)
    alternatives = "|".join(re.escape(name) for name in names)
    pattern = re.compile(rf"@(?:({alternatives})(?!\w)|(\w+))", re.IGNORECASE)
    return [known or word for known, word in pattern.findall(text)]
```

Builder notes for P-MO-1/2:
- Keep `_MENTION_PATTERN` and its name: `ward_room/__init__.py:10`, `:25` re-export it and `tests/test_public_apis.py:584` imports it.
- The lookahead sits after the group, so when it fails, the regex engine backtracks into the next (shorter) alternative before trying `(\w+)`. U3's `@O'Brien Juniors` case depends on that; do not make the group atomic (`(?>...)`, M13).
- `re.compile` is called for each text; `re` caches compiled patterns, and the pattern text is the same while the roster is. Do not add a cache of your own.

### Section 2: `src/probos/ward_room/threads.py`

**P-TH-1** (`:165-173`)

SEARCH:
```python
        self._identity_registry = identity_registry
        self._social_verification: Any = None  # AD-567f: late-bound
        self._content_firewall: Any = None  # AD-529: late-bound

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f: Late-bind social verification service."""
        self._social_verification = svc

    def set_content_firewall(self, firewall: Any) -> None:
```
REPLACE:
```python
        self._identity_registry = identity_registry
        self._social_verification: Any = None  # AD-567f: late-bound
        self._content_firewall: Any = None  # AD-529: late-bound
        self._callsign_registry: Any | None = None  # BF-1057 (#2142, D4): late-bound; the callsigns @mentions are read with

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f: Late-bind social verification service."""
        self._social_verification = svc

    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-1057 (#2142, D4): late-bind the callsign registry whose callsigns the thread-created event's @mentions are
        read with; unbound, they are read as ``@word``."""
        self._callsign_registry = callsign_registry

    def set_content_firewall(self, firewall: Any) -> None:
```

**P-TH-2** (`:526-528`)

SEARCH:
```python
        author_callsign, thread_mode, channel_name = thread.author_callsign, thread.thread_mode, thread.channel_name
        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_THREAD_CREATED, {
```
REPLACE:
```python
        author_callsign, thread_mode, channel_name = thread.author_callsign, thread.thread_mode, thread.channel_name
        known = self._callsign_registry.all_callsigns().values() if self._callsign_registry else None  # BF-1057 (D3)
        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_THREAD_CREATED, {
```

**P-TH-3** (`:535-537`)

SEARCH:
```python
            "max_responders": thread.max_responders,  # BF-1056 (#2116 F2): the creation's notices are capped (D1)
            "mentions": extract_mentions(body),
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the thread is made; "" outside one
```
REPLACE:
```python
            "max_responders": thread.max_responders,  # BF-1056 (#2116 F2): the creation's notices are capped (D1)
            "mentions": extract_mentions(body, known_callsigns=known),  # BF-1057 (#2142, D1)
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the thread is made; "" outside one
```

Builder note: P-TH-3's first line is BF-1056's. If the build head lacks it, stop: BF-1056 has not merged.

### Section 3: `src/probos/ward_room/messages.py`

**P-MS-1** (`:274-277`)

SEARCH:
```python
        thread_id, author_id, parent_id = post.thread_id, post.author_id, post.parent_id
        author_callsign, body = post.author_callsign, post.body
        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_POST_CREATED, {
```
REPLACE:
```python
        thread_id, author_id, parent_id = post.thread_id, post.author_id, post.parent_id
        author_callsign, body = post.author_callsign, post.body
        # BF-1057 (#2142, D4): one reading of the @mentions, with the registry's callsigns, for the event and the links
        known = self._callsign_registry.all_callsigns().values() if self._callsign_registry else None
        mentions = extract_mentions(body, known_callsigns=known)
        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_POST_CREATED, {
```

**P-MS-2** (`:282-284`)

SEARCH:
```python
            "author_callsign": author_callsign,
            "mentions": extract_mentions(body),
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the post is made; "" outside one
```
REPLACE:
```python
            "author_callsign": author_callsign,
            "mentions": list(mentions),  # a copy: the event's list is not the one the links below read
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the post is made; "" outside one
```

**P-MS-3** (`:290-292`)

SEARCH:
```python
        mention_targets: list[str] = []
        mentions = extract_mentions(body)
        if mentions and self._callsign_registry:
```
REPLACE:
```python
        mention_targets: list[str] = []
        if mentions and self._callsign_registry:
```

### Section 4: `src/probos/ward_room/service.py`

**P-SV-1** (`:187-191`)

SEARCH:
```python
    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-1055 (#2116 F1, D2): late-bind the callsign registry into the message store, for the AD-453
        mention links. The Ward Room sends no TaskEvent, so it holds no dispatcher."""
        if self._messages:
            self._messages.attach_callsign_registry(callsign_registry)
```
REPLACE:
```python
    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-1055 (#2116 F1, D2): late-bind the callsign registry into the message store, for the AD-453
        mention links. The Ward Room sends no TaskEvent, so it holds no dispatcher. BF-1057 (#2142, D4): and into the
        thread manager; both read the @mentions of the events they emit with the registry's callsigns."""
        if self._threads:
            self._threads.attach_callsign_registry(callsign_registry)
        if self._messages:
            self._messages.attach_callsign_registry(callsign_registry)
```

### Section 5: `tests/test_bf1057_registry_aware_mentions.py` (new file, full) (P-T1)

```python
"""BF-1057 (#2142) slice 1: an @mention of a callsign with an apostrophe, a space or a hyphen names that callsign.

Contract: prompts/bf-1057-registry-aware-mention-matcher.md (D1-D4). The extract_mentions cases are pure. The seam
cases run the real WardRoomService on tmp_path, the real WardRoomRouter and the real CallsignRegistry over the default
crew profiles, built as tests/test_bf1056_thread_creation_responder_cap.py builds them, with the registry bound into
the Ward Room as startup/finalize.py binds it. Five stand-ins (O'Brien, Number One, Tucker, Worf, Rahda) are subscribed
to Tucker's department channel. The intent bus stands in for IntentBus's queue arm and puts each intent in a real
AgentCognitiveQueue; the queues are not started. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.queue import AgentCognitiveQueue
from probos.config import SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.types import DispatchAdmission, Priority
from probos.ward_room.models import _MENTION_PATTERN, extract_mentions
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter

_THREAD_EVENT = "ward_room_thread_created"
_POST_EVENT = "ward_room_post_created"
# The default crew's callsigns (config/standing_orders/crew_profiles/*.yaml, line 2), written out so that the pure
# cases do not read the profiles on disk.
_CREW = (
    "Rahda", "Number One", "LaForge", "Forge", "Bones", "O'Brien", "Selar", "Troi", "Wesley", "Brahms", "Ogawa",
    "Worf", "Pulaski", "Tucker", "Dax",
)
# Callsigns that are prefixes of others, listed shortest first on purpose: the matcher orders them itself.
_NESTED = ("Jean", "Number", "O'Brien", "Jean-Luc", "Number One", "O'Brien Junior")
# The shape of AgentWorkRunner._announce's body (agent_work_runner.py): the named members first, then the request.
_WORK_NOTICE = (
    "@O'Brien @Tucker Worf asks operations for work with event_log_query: \"Relay log\". Reason: audit. "
    "Work item wi-1. To take it, reply in this thread with [CLAIM_WORK wi-1]."
)
_STARTED: list[Any] = []


@pytest.mark.parametrize(("text", "expected"), [
    ("@O'Brien check the relays", ["O"]),
    ("@Number One status?", ["Number"]),
    ("@Forge and @LaForge", ["Forge", "LaForge"]),
    ("@Tucker's report", ["Tucker"]),
    ("No mentions here", []),
    ("x @ y", []),
])
def test_without_known_callsigns_the_word_reading_is_unchanged(text: str, expected: list[str]) -> None:
    """D2: no vocabulary, or an empty one of any form (a list, an iterator, a generator), reads @word exactly as before
    BF-1057."""
    assert _MENTION_PATTERN.findall(text) == expected  # premise: the reading before BF-1057
    assert extract_mentions(text) == expected
    assert extract_mentions(text, known_callsigns=None) == expected
    assert extract_mentions(text, known_callsigns=[]) == expected
    assert extract_mentions(text, known_callsigns=iter([])) == expected
    assert extract_mentions(text, known_callsigns=(name for name in ())) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("@O'Brien check the relays", ["O'Brien"]),  # an apostrophe
    ("@Number One status?", ["Number One"]),  # a space
    ("@o'brien and @NUMBER ONE", ["o'brien", "NUMBER ONE"]),  # any case, returned as written
    ("@Tucker's report", ["Tucker"]),  # a possessive after a one-word callsign
    ("@O'Brien's report", ["O'Brien"]),  # a possessive after an apostrophe callsign
    ("ask @O'Brien", ["O'Brien"]),  # the end of the text
    ("@Number One.", ["Number One"]),  # punctuation
    ("@O'Brien-style relays", ["O'Brien"]),  # a hyphen after it
    ("@Number Ones are rare", ["Number"]),  # a word character after it: not the callsign
    ("@Number  One", ["Number"]),  # the callsign's own spacing only
    ("@Tuckerman ready?", ["Tuckerman"]),  # a callsign that begins a longer word
    ("@captain please", ["captain"]),  # a name the registry does not know
    ("@Picard's orders", ["Picard"]),
    ("@Forge and @LaForge", ["Forge", "LaForge"]),
    ("@Tucker and @Number One", ["Tucker", "Number One"]),  # text order
    ("@Worf @Worf", ["Worf", "Worf"]),  # repeats kept
    ("@Number One@Worf", ["Number One", "Worf"]),
    ("user@forge.example", ["forge"]),
    ("x @ y", []),
])
def test_the_crews_callsigns_are_read_whole(text: str, expected: list[str]) -> None:
    """D1 over the default crew: a callsign is read whole when a non-word character or the end follows it; else @word."""
    assert extract_mentions(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("@Number One status?", ["Number One"]),
    ("@Number, status?", ["Number"]),
    ("@O'Brien Junior here", ["O'Brien Junior"]),
    ("@O'Brien Juniors here", ["O'Brien"]),  # the longer one fails its boundary: the shorter callsign, not @word
    ("@Jean-Luc here", ["Jean-Luc"]),
    ("@Jean-Paul here", ["Jean"]),
])
def test_a_callsign_that_is_a_prefix_of_another_is_read_longest_first(text: str, expected: list[str]) -> None:
    """D1: longest first, whatever order the vocabulary comes in (here shortest first)."""
    assert extract_mentions(text, known_callsigns=_NESTED) == expected


@pytest.mark.parametrize(("known", "text", "expected"), [
    (["", "Worf"], "@ nobody, @Worf", ["Worf"]),  # an empty callsign is dropped, not matched at every @
    (["Dr. Crusher"], "@DrX Crusher and @Dr. Crusher", ["DrX", "Dr. Crusher"]),  # a callsign is matched literally
    (["O'Brien", "Number One"], "@O'Brien and @Number One", ["O'Brien", "Number One"]),  # the first callsign named
])
def test_the_vocabulary_is_read_literally_and_empty_names_are_dropped(
    known: list[str], text: str, expected: list[str],
) -> None:
    """D1: the vocabulary is cleaned and escaped before it is matched. It may be any iterable and is traversed once, so
    a one-shot iterator or generator over the same callsigns gives the list's reading."""
    assert extract_mentions(text, known_callsigns=known) == expected
    assert extract_mentions(text, known_callsigns=iter(known)) == expected
    assert extract_mentions(text, known_callsigns=(name for name in known)) == expected


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


async def _crew(tmp_path: Path, *, bind: bool = True, obrien_alive: bool = True) -> SimpleNamespace:
    """The real Ward Room, router and callsign registry; five stand-ins subscribed to Tucker's department channel."""
    events: list[tuple[str, dict[str, Any]]] = []
    hebbian = MagicMock()
    hebbian.get_weight.return_value = 0.5  # format_trust rounds it
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
        hebbian_router=hebbian,
    )
    await ward_room.start()
    _STARTED.append(ward_room)

    def stand_in(agent_id: str, agent_type: str, alive: bool = True) -> SimpleNamespace:
        return SimpleNamespace(id=agent_id, agent_type=agent_type, is_alive=alive, handle_intent=AsyncMock())

    obrien = stand_in("obrien-0000000000000", "operations_officer", obrien_alive)
    number_one = stand_in("numberone-0000000000", "architect")
    tucker = stand_in("tucker-0000000000000", "training_officer")
    worf = stand_in("worf-000000000000000", "security_officer")
    rahda = stand_in("rahda-00000000000000", "data_analyst")
    agents = [obrien, number_one, tucker, worf, rahda]  # registry order
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    if bind:
        ward_room.attach_callsign_registry(callsigns)  # as startup/finalize.py does (D4)
    queues = {a.id: AgentCognitiveQueue(agent_id=a.id, handler=a.handle_intent) for a in agents}
    sent: list[Any] = []

    async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
        sent.append(intent)
        priority = Priority.classify(
            intent=intent.intent,
            is_captain=intent.params.get("is_captain", False),
            was_mentioned=intent.params.get("was_mentioned", False),
        )
        return DispatchAdmission(queues[intent.target_agent_id].enqueue(intent, priority), route="queue")

    bus = MagicMock()
    bus.dispatch_async = dispatch_async
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(), notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    assert channel is not None  # made by WardRoomService.start
    for agent in agents:
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, events=events, sent=sent, callsigns=callsigns, hebbian=hebbian,
        agents=agents, obrien=obrien, number_one=number_one, tucker=tucker, worf=worf, rahda=rahda, channel=channel,
    )


async def _create(
    crew: SimpleNamespace, author_id: str, author_callsign: str, body: str, **kwargs: Any,
) -> dict[str, Any]:
    """Create one thread through the real service and return the thread-created event it emitted."""
    await crew.ward_room.create_thread(
        crew.channel.id, author_id, "Relay status", body, author_callsign=author_callsign, **kwargs,
    )
    [created] = [data for name, data in crew.events if name == _THREAD_EVENT]
    crew.events.clear()
    return created


def _notices(crew: SimpleNamespace) -> set[tuple[str, bool]]:
    assert {i.intent for i in crew.sent} <= {"ward_room_notification"}
    return {(i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent}


@pytest.mark.parametrize(("body", "name", "member"), [
    ("@O'Brien status of your last task?", "O'Brien", "obrien"),
    ("@Number One status of your last task?", "Number One", "number_one"),
    ("@Tucker's report, please.", "Tucker", "tucker"),
])
async def test_a_captain_thread_naming_one_member_notifies_that_member_alone(
    tmp_path: Path, body: str, name: str, member: str,
) -> None:
    """The issue's acceptance across the seam: the real create_thread reads the callsign whole, and the real router's
    BF-016a rule notifies the named member alone, marked as mentioned."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "captain", "Captain", body)
    assert created["mentions"] == [name]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)  # the production entry; a creation routes at once
    assert len(crew.sent) == 1
    assert _notices(crew) == {(getattr(crew, member).id, True)}


@pytest.mark.parametrize(("body", "name", "member"), [
    ("@Number One, status of the relays?", "Number One", "number_one"),
    ("@Number, status of the relays?", "Number", "rahda"),
])
async def test_a_callsign_that_is_a_prefix_of_another_names_the_one_written(
    tmp_path: Path, body: str, name: str, member: str,
) -> None:
    """D1 across the seam: with Rahda renamed Number, a prefix of Number One, each name notifies its own member."""
    crew = await _crew(tmp_path)
    crew.callsigns.set_callsign("data_analyst", "Number")
    created = await _create(crew, "captain", "Captain", body)
    assert created["mentions"] == [name]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 1
    assert _notices(crew) == {(getattr(crew, member).id, True)}


async def test_an_unknown_name_falls_back_to_the_word_and_names_no_one(tmp_path: Path) -> None:
    """D1: a name the registry does not know is read as @word, resolves to no one, and the Captain thread routes as
    one that names no one: every subscribed member, unmarked."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "captain", "Captain", "@Picard's orders: all hands report status.")
    assert created["mentions"] == ["Picard"]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 5
    assert _notices(crew) == {(a.id, False) for a in crew.agents}


async def test_an_agent_post_naming_obrien_marks_him_mentioned_and_links_him(tmp_path: Path) -> None:
    """D4, the post path: one reading of the @mentions feeds the post-created event and the AD-453 link, and the real
    router marks O'Brien mentioned; the subscribed peers are notified unmarked (agent path, find_targets_for_agent)."""
    crew = await _crew(tmp_path)
    thread = await crew.ward_room.create_thread(
        crew.channel.id, "captain", "Relay count", "Report the relay count below.", author_callsign="Captain",
    )
    crew.events.clear()  # the opening names nobody; only the post is routed
    crew.hebbian.record_interaction.reset_mock()
    await crew.ward_room.create_post(
        thread.id, crew.worf.id, "@O'Brien can you confirm the count?", author_callsign="Worf",
    )
    [posted] = [data for name, data in crew.events if name == _POST_EVENT]
    assert posted["mentions"] == ["O'Brien"]
    linked = {c.kwargs["target"] for c in crew.hebbian.record_interaction.call_args_list}
    assert linked == {"captain", crew.obrien.id}  # the reply link to the thread author, and the mention link
    await crew.router.route_event(_POST_EVENT, posted)  # route_event: the coalesced entry delays posts on a timer
    assert len(crew.sent) == 4
    assert _notices(crew) == {
        (crew.obrien.id, True), (crew.number_one.id, False), (crew.tucker.id, False), (crew.rahda.id, False),
    }


async def test_a_ward_room_with_no_callsign_registry_reads_words_as_before(tmp_path: Path) -> None:
    """D4: with no registry bound (as before startup/finalize.py binds it), both events read @word."""
    crew = await _crew(tmp_path, bind=False)
    created = await _create(crew, "captain", "Captain", "@O'Brien status of your last task?")
    await crew.ward_room.create_post(
        created["thread_id"], "captain", "@Number One as well, please.", author_callsign="Captain",
    )
    [posted] = [data for name, data in crew.events if name == _POST_EVENT]
    assert (created["mentions"], posted["mentions"]) == (["O"], ["Number"])


async def test_a_named_member_who_is_not_alive_is_named_but_not_notified(tmp_path: Path) -> None:
    """D3: the vocabulary is every callsign the registry maps, so the payload names O'Brien; he resolves to no live
    id, and the Captain thread routes as one that names no one, to the four others. The post path reads the same
    vocabulary: a Captain post naming him names him in its event."""
    crew = await _crew(tmp_path, obrien_alive=False)
    assert crew.callsigns.resolve("O'Brien")["agent_id"] is None  # premise
    created = await _create(crew, "captain", "Captain", "@O'Brien status of your last task?")
    assert created["mentions"] == ["O'Brien"]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 4
    assert _notices(crew) == {(a.id, False) for a in crew.agents if a is not crew.obrien}
    crew.events.clear()
    await crew.ward_room.create_post(
        created["thread_id"], "captain", "@O'Brien are you receiving?", author_callsign="Captain",
    )
    [posted] = [data for name, data in crew.events if name == _POST_EVENT]
    assert posted["mentions"] == ["O'Brien"]


async def test_a_work_notice_naming_obrien_gives_him_his_named_slot(tmp_path: Path) -> None:
    """AD-1347's shape (Ship's Computer author, the named members first, cap = the number named, BF-1056): both named
    members are notified and marked, and no peer takes O'Brien's slot."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE, max_responders=2)
    assert (created["mentions"], created["max_responders"]) == (["O'Brien", "Tucker"], 2)
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 2
    assert _notices(crew) == {(crew.obrien.id, True), (crew.tucker.id, True)}


async def test_a_callsign_chosen_after_the_registry_is_bound_is_read_whole(tmp_path: Path) -> None:
    """D3: the vocabulary is read at each creation, so a name the naming ceremony sets after boot (set_callsign,
    AD-442) is read whole at once, by the thread path and by the post path."""
    crew = await _crew(tmp_path)
    crew.callsigns.set_callsign("security_officer", "Mister Worf")
    created = await _create(crew, "captain", "Captain", "@Mister Worf, report.")
    assert created["mentions"] == ["Mister Worf"]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 1
    assert _notices(crew) == {(crew.worf.id, True)}
    crew.events.clear()
    await crew.ward_room.create_post(
        created["thread_id"], "captain", "@Mister Worf, and the relay log.", author_callsign="Captain",
    )
    [posted] = [data for name, data in crew.events if name == _POST_EVENT]
    assert posted["mentions"] == ["Mister Worf"]
```

Builder notes for P-T1:
- If S4's notices differ only in the unmarked peers, stop and report; do not loosen the assertion. By reading, `find_targets_for_agent` lists the resolved mentions first (`:1066-1071`), then every subscribed peer of a department channel (BF-1056 section 1, `:1088-1110`). At this point no peer has posted, so no per-agent cooldown applies (`:728-732`); the round gate's set has no writer (BF-1056 A11); BF-236 records only after a post.
- If S4's `linked` holds more than the two targets, stop and report: `ThreadManager.create_thread` may record Hebbian links of its own, which is why the mock is reset after the opening thread.
- S2, S8 and S6 change the registry or the stand-ins only inside their own test (`set_callsign` on a fresh `CallsignRegistry`; `obrien_alive`); keep them per test.
- Keep `_NESTED` shortest first (M5 depends on it) and U4's empty callsign (M6) and `"Dr. Crusher"` (M9).
- Keep U4's `iter(known)` and generator legs after the list leg, and its case 3, whose first callsign is the one named (M27: a second traversal finds the first name already consumed). Keep S6's and S8's post legs (M26, M25) after their thread legs, with `crew.events.clear()` before `create_post`, so that the unpacking sees the post's event alone.

## 7. Mutation table (to execute; not run)

Anchors are on the post-change files. The campaign runs the focused command's files. Each mutant is applied alone. Ids are tests in `tests/test_bf1057_registry_aware_mentions.py`.

| # | Mutant (anchor -> replacement) | Killed by |
|---|---|---|
| M1 | `models.py`: `re.IGNORECASE)` -> `0)` (case-sensitive) | U2 `@o'brien and @NUMBER ONE` (`["o", "NUMBER"]`) |
| M2 | `models.py`: `({alternatives})(?!\w)` -> `({alternatives})` (no boundary) | U2 `@Tuckerman ready?` (`["Tucker"]`), `@Number Ones are rare` (`["Number One"]`) |
| M3 | `models.py`: `(?!\w)` -> `(?=\s\|$)` (whitespace or end only) | U2 `@O'Brien's report` (`["O"]`), `@Number One.` (`["Number"]`), `@O'Brien-style relays` |
| M4 | `models.py`: `key=lambda name: (-len(name), name.casefold())` -> `key=lambda name: (len(name), name.casefold())` (shortest first) | U3 `@Number One status?` (`["Number"]`), `@O'Brien Junior here`, `@Jean-Luc here`; S2 `Number One` case |
| M5 | `models.py`: the `names = sorted(...)` line -> `    names = [name for name in known_callsigns or () if name]` (the caller's order) | U3 (as M4: `_NESTED` is shortest first) |
| M6 | `models.py`: `{name for name in known_callsigns or () if name}` -> `{name for name in known_callsigns or ()}` (empty kept) | U4 case 1 (`["", "Worf"]`) |
| M7 | `models.py`: `return [known or word for known, word in pattern.findall(text)]` -> `return [known for known, word in pattern.findall(text) if known]` (no `@word` fallback) | U2 `@captain please`, `@Picard's orders`, `@Tuckerman ready?`, `@Number Ones are rare`; S3 (premise) |
| M8 | `models.py`: M7's anchor -> `return [next(n for n in names if n.casefold() == known.casefold()) if known else word for known, word in pattern.findall(text)]` (the registry's case) | U2 `@o'brien and @NUMBER ONE`, `user@forge.example` |
| M9 | `models.py`: `re.escape(name)` -> `name` | U4 case 2 (`["DrX Crusher", "Dr. Crusher"]`) |
| M10 | `models.py`: delete `    if not names:` and the `return _MENTION_PATTERN.findall(text)` under it | U1 `x @ y` with `known_callsigns=[]` (`[""]`) |
| M11 | `models.py`: M7's anchor -> `return list(dict.fromkeys(known or word for known, word in pattern.findall(text)))` (repeats dropped) | U2 `@Worf @Worf` |
| M12 | `models.py`: M7's anchor -> `return [n for n in names if re.search("@" + re.escape(n) + r"(?!\w)", text, re.IGNORECASE)] or _MENTION_PATTERN.findall(text)` (vocabulary order) | U2 `@Tucker and @Number One`, `@Forge and @LaForge` |
| M13 | `models.py`: `({alternatives})(?!\w)` -> `(?>({alternatives}))(?!\w)` (atomic: no fall-back to a shorter callsign) | U3 `@O'Brien Juniors here` (`["O"]`) |
| M14 | `threads.py`: `known_callsigns=known),` -> `),` (P-TH-3 unwired) | S1 O'Brien and Number One, S2 `Number One`, S6, S7, S8 (premise) |
| M15 | `threads.py`: in `ThreadManager.attach_callsign_registry`, `        self._callsign_registry = callsign_registry` -> `        pass` | as M14 |
| M16 | `service.py`: delete `        if self._threads:` and the `self._threads.attach_callsign_registry(...)` line under it | as M14 |
| M17 | `threads.py`: P-TH-2's `known = ...` line -> `        known = [c for c in self._callsign_registry.all_callsigns().values() if (self._callsign_registry.resolve(c) or {}).get("agent_id")] if self._callsign_registry else None` (live agents only) | S6 (premise `["O"]`) |
| M18 | `messages.py`: `"mentions": list(mentions),` -> `"mentions": extract_mentions(body),` (event unwired) | S4 (premise); S6 post leg (`["O"]`); S8 post leg (`["Mister"]`) |
| M19 | `messages.py`: P-MS-3's `if mentions and self._callsign_registry:` -> `if (mentions := extract_mentions(body)) and self._callsign_registry:` (links read the old way) | S4 (`linked` lacks O'Brien) |
| M20 | `messages.py`: P-MS-1's `known = ...` line -> `        known = None` | S4 (premise); S6 and S8 post legs |
| M21 | `ward_room_router.py` (unchanged code; BF-016a off): `        if mentions and target_ids:` -> `        if False:` | S1, S2, S8 (five notices, not one) |
| M22 | `ward_room_router.py` (unchanged code; BF-157 off): `                    mentioned_agent_ids.add(resolved["agent_id"])` -> `                    pass` | S1, S2, S4, S7, S8 (marked `False`) |
| M23 | `threads.py`: P-TH-2's line, `else None` -> `else ("O'Brien", "Number One")` (a fixed vocabulary when unbound) | S5 (thread premise `["O'Brien"]`); the same at P-MS-1's anchor fails S5's post premise |
| M24 | `threads.py`: the vocabulary frozen at bind time: in `attach_callsign_registry` add `        self._frozen = dict(callsign_registry.all_callsigns()) if callsign_registry else {}`, and P-TH-2's `self._callsign_registry.all_callsigns().values()` -> `self._frozen.values()` | S8 (premise `["Mister"]`) |
| M25 | `messages.py` (M24's post-path twin): the vocabulary frozen at bind time: in `MessageStore.attach_callsign_registry` add `        self._frozen = dict(callsign_registry.all_callsigns()) if callsign_registry else {}` after `        self._callsign_registry = callsign_registry`, and P-MS-1's `self._callsign_registry.all_callsigns().values()` -> `self._frozen.values()` | S8 post leg (`["Mister"]`) |
| M26 | `messages.py` (M17's post-path twin): P-MS-1's `known = ...` line -> `        known = [c for c in self._callsign_registry.all_callsigns().values() if (self._callsign_registry.resolve(c) or {}).get("agent_id")] if self._callsign_registry else None` (live agents only) | S6 post leg (`["O"]`) |
| M27 | `models.py`: above the `names = sorted(...)` line insert `    if known_callsigns is not None and not any(known_callsigns):` and `        return _MENTION_PATTERN.findall(text)` (the vocabulary traversed twice: `any` consumes a one-shot iterable up to its first non-empty callsign) | U4 case 2 (`iter` leg: `["DrX", "Dr"]`), case 3 (`iter` leg: `["O", "Number One"]`) |

M21's anchor occurs once in `ward_room_router.py` (`:986`), M22's once (`:638`). M1-M3 and M13 share the `pattern = ...` line; M7, M8, M11, M12 share the `return` line. M25's anchors are `MessageStore.attach_callsign_registry`'s assignment (once in `messages.py`) and P-MS-1's `known = ...` line, which M20 and M26 also replace. M27 adds two lines and replaces none; the reviewer's X4 variant that exhausts the iterable (`["O", "Number"]` on its probe) fails the same `iter` legs. M25, M26 and M27 are the round-1 reviewer's X2, X3 and X4; on the round-1 build head, before the amended tests, all three survived the 44 cases (the orchestrator's harness, `b14mut-x-survival.out.txt`: `SUMMARY M25=SURVIVED M26=SURVIVED M27=SURVIVED`). Their killers above are by reading, not run.

**Survivors by design:**
- SV1: `(?!\w)` -> `\b` after the group. It is equivalent for every callsign that ends in a word character, which includes every name the ceremony accepts (`agent_onboarding.py:711` ends in `[A-Za-z]`) and the fifteen defaults. It differs only for a callsign that ends in a non-word character (G5).
- SV2: the sort's tie-break (`name.casefold()`): two callsigns of the same length cannot both match at one `@` unless they are equal ignoring case.
- SV3: `"mentions": list(mentions)` -> `"mentions": mentions`. No test can tell a copy from the same list: nothing in `src/` mutates either one (A2).
- SV4: comments and docstrings.

**Input matrix** (the request's dimensions; the cell, the test, the wrong implementations it pins):

| Dimension | Cells and tests |
|---|---|
| Callsign shape | single word: U2, S1 Tucker; apostrophe: U2, S1, S4, S6, S7; space: U2, S1, S8; hyphen: U3 `Jean-Luc`; prefix of another: U3, S2 (M4, M5, M13); a callsign that begins a longer word: U2 `@Tuckerman` (M2); case: U2 (M1, M8) |
| What follows | end: U2 `ask @O'Brien`; punctuation: U2 `@Number One.` (M3); possessive: U2 `@Tucker's`, `@O'Brien's` (M3), S1; another word char: U2 `@Number Ones` (M2); another `@`: U2 `@Number One@Worf`; a space then a word: U2 `@Number One status?` |
| Author | Captain: S1, S2, S3, S5, S6, S8 (threads; posts in S5, S6, S8); agent: S4; Ship's Computer: S7 |
| Producer | thread: S1, S2, S3, S5, S6, S7, S8; post: S4, S5, S6 and S8's post legs |
| Vocabulary form | list or tuple: U1-U4; the registry's `dict_values` view: every bound seam case; empty iterator and generator: U1 (D2); non-empty iterator and generator: U4 (M27) |
| Channel | department: every seam case. Ship and DM: G1 |
| Registry knows it | known: S1; unknown: U2, S3 (M7); a known name that is an ordinary word: U3 and S2 `Number` |
| Repeats | U2 `@Worf @Worf` (M11) |
| Registry state | empty vocabulary: U1 (M10); not bound: S5 (M23); an agent not alive: S6 (M17 thread, M26 post); renamed after binding: S8 (M24 thread, M25 post) |

**Cells not covered, each with its reason:**
- G1, ship and DM channels. The matcher reads no channel, and both target builders resolve mentions before they branch on the channel type (`:978-983`; `:1066-1071`). A wrong implementation would have to branch on the channel inside `_after_thread_commit` or `_after_post_commit`; judged not plausible.
- G2, a Captain post (not a thread) naming a multi-word callsign, routed. The producer's payload is covered (S6's and S8's post legs, S5 unbound); routing such a post is not run here. The producer reads no author; the router's Captain branch is S1's, and a post differs only in the channel lookup (`:476-482`), which BF-1055's Captain-post test runs.
- G3, a curly apostrophe (`O’Brien`, U+2019) or other look-alike in the text. D1 matches literally, so it is read as `@word` (`O`), as before. Not a regression; blind spot 3.
- G4, the NATS priority header (`communication.py:489-493`). No test runs NATS. Its input is pinned: `@captain` still reads `captain` with the crew's vocabulary bound (U2).
- G5, a callsign that ends in a non-word character (`Jr.`). The ceremony cannot produce one (`:711`); a profile YAML could. SV1 is the only implementation difference; not plausible.
- G6, the boot window before `finalize.py:6050` binds the registry: a thread or post made then reads `@word` (S5's state, by design, D4).
- G7, the cost of building the pattern on each creation. Not measured; no claim is made about it.

## 8. What This Does NOT Change

- `ward_room_router.py`: targets, BF-016a, BF-157, the cap, the gates. `startup/communication.py`. `crew_profile.py` (D3).
- The `crew_profile.py` parsers (`:895`, `:918`, `:937`, `:970`, `:1029`, `:1034`, `:1046`), `routers/thread_fanout.py:244`, `cognitive/source_governance.py:709` and their callers (`routers/chat.py`, `experience/shell.py`, `experience/commands/session.py`, `channels/base.py`, `cognitive/conversation_trust.py`): **slice 2** of #2142, probed before it is drafted.
- AD-1347's slot-id fallback (`finalize.py:3851-3854`): a member with no callsign is still written `@<slot id>`, which names no one (blind spot 2).
- BF-874's `[DM @callsign]` tag (`proactive.py:114-121`), the HXI, `events.py`, event persistence, the payload's shape.

## 9. Acceptance Criteria

1. `git diff` of the commit touches under `src/` only the blocks P-MO-1/2, P-TH-1/2/3, P-MS-1/2/3 and P-SV-1.
2. The focused command (section 5) passes at `-n 0`, with the 12 new test functions (45 collected) present and none skipped.
3. Red-first: the new file against the build head with the production blocks reverted (main's `src/`): **41 failed, 4 passed** of 45. U1 (6), U2 (19), U3 (6) and U4 (3) fail with `TypeError` (unexpected keyword `known_callsigns`; U1 reaches it at its third assertion, after the two that pass no keyword). S1's O'Brien and Number One cases, S2's `Number One`, S4, S6, S7 and S8 fail at their thread or post `mentions` premise (`["O"]`, `["Number"]`, `["Mister"]`). S1's Tucker case, S2's `Number` case, S3 and S5 pass (they read the same either way). Quote S1's O'Brien failure. (Expected, not run here: the orchestrator measured 40 failed and 4 passed on the 44-case file, 2026-12-13; the one added case, U4 case 3, fails with the same `TypeError`, and the added legs sit in cases that already fail.)
4. Lint is a delta against main: `uvx ruff check --no-cache` on the four source files reports no diagnostic that main `bbaf0ef0` does not report (compare by rule and message, not line number: P-MO-1 and P-TH-1 shift lines), and on the new test file reports none. Main's 16 are pre-existing and not this slice's: rules I001, UP035, S110, BLE001, F401 (the unused `Awaitable` in `threads.py` and `EventType` in `service.py`, already follow-up B3 on #2143) and FURB122 (measured by the orchestrator 2026-12-13: the same 16 at main and at the round-1 head; not run here).
5. The mutation table is executed: M1-M27 killed by the named tests, SV1-SV4 the only survivors.
6. PROGRESS.md and DECISIONS.md carry the entries in section 14, and `scripts/gen_ad_ledger.py --check` passes.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-13, head `f576a881dd6b8b74745e14e9f56e99fb8fb64fdf`)

```
git show f576a881:src/probos/ward_room/models.py
  5-6: import re / from dataclasses import dataclass, field
  191: _MENTION_PATTERN = re.compile(r'@(\w+)')
  194-196: def extract_mentions(text: str) -> list[str]: ... return _MENTION_PATTERN.findall(text)
git show f576a881:src/probos/ward_room/__init__.py
  3-14: from probos.ward_room.models import (... _MENTION_PATTERN, ... extract_mentions) / from probos.ward_room.service import WardRoomService
git show f576a881:src/probos/ward_room/threads.py
  15: from probos.ward_room.models import WardRoomThread, extract_mentions
  145-167: ThreadManager.__init__; 165 self._identity_registry; 166 _social_verification; 167 _content_firewall (no _callsign_registry)
  169-171: set_social_verification; 173: set_content_firewall
  521: async def _after_thread_commit(self, thread, peer_matches)
  525-526: channel_id, author_id, title, body = ... / author_callsign, thread_mode, channel_name = ...
  527-528: from probos.events import EventType / self._emit(EventType.WARD_ROOM_THREAD_CREATED, {
  535: "max_responders": thread.max_responders,  # BF-1056 ...
  536: "mentions": extract_mentions(body),
  537: "cycle_id": current_cycle_id(),  # AD-1393 S1b ... the thread is made ...
git show f576a881:src/probos/ward_room/messages.py
  13-17: from probos.ward_room.models import (WardRoomCredibility, WardRoomPost, extract_mentions)
  42: self._callsign_registry: Any | None = None  # AD-453 mention links (BF-1055 D2: bound alone)
  48-50: def attach_callsign_registry(...): self._callsign_registry = callsign_registry
  274-277: thread_id, author_id, parent_id = ... / author_callsign, body = ... / from probos.events import EventType / self._emit(EventType.WARD_ROOM_POST_CREATED, {
  282-284: "author_callsign": ... / "mentions": extract_mentions(body), / "cycle_id": ... the post is made ...
  290-296: mention_targets: list[str] = [] / mentions = extract_mentions(body) / if mentions and self._callsign_registry: ... resolve(callsign) ...
  438-439: # AD-453: Record Hebbian social connections for replies / if self._hebbian_router and author_id:
  466-480: if mention_targets: ... self._hebbian_router.record_interaction(source=author_id, target=mid, ...)
git show f576a881:src/probos/ward_room/service.py
  14: from probos.config import format_trust     (config.py:311-313: round(value, precision))
  139-160: MessageStore(...) and ThreadManager(...) built in start(), both with format_trust_fn=format_trust
  187-191: def attach_callsign_registry(...): if self._messages: self._messages.attach_callsign_registry(...)
git show f576a881:src/probos/crew_profile.py
  698: class CallsignRegistry
  702-703: _callsign_to_type (lowercased keys) / _type_to_callsign (original case)
  719: for yaml_file in sorted(profiles_path.glob("*.yaml"))
  732-733: self._callsign_to_type[callsign.lower()] = agent_type / self._type_to_callsign[agent_type] = callsign
  747, 753: def resolve(...) / agent_type = self._callsign_to_type.get(callsign.lower())
  776-778: def all_callsigns(self) -> dict[str, str]: return dict(self._type_to_callsign)
  790-797: def set_callsign(...): pops the old lowercased key; sets both maps
git show f576a881:src/probos/ward_room_router.py
  457-458: is_captain = (author_id == "captain") / is_agent_post = not is_captain and author_id != ""
  519-529: find_targets(..., mentions=data.get("mentions", [])) / find_targets_for_agent(..., mentions=data.get("mentions", []))
  631-638: mentioned_agent_ids ... mentions = data.get("mentions", []) ... resolve(callsign) ... .add(resolved["agent_id"])
  978-987: for callsign in mentions: resolved = self._callsign_registry.resolve(callsign) ... if mentions and target_ids: return target_ids
  1066-1071: the same resolution in find_targets_for_agent
git show f576a881:src/probos/startup/communication.py
  489-493: _mentions = data.get("mentions", []) / _was_mentioned = "captain" in [m.lower() for m in _mentions if isinstance(m, str)]
git show f576a881:src/probos/startup/finalize.py
  3851-3854: def callsign_of(slot_id): ... return callsign or slot_id
  6047-6050: # BF-1055 ... / if runtime.ward_room: runtime.ward_room.attach_callsign_registry(runtime.callsign_registry)
git show f576a881:src/probos/startup/communication.py
  518: await ward_room.start()   (before finalize binds the registry)
git show f576a881:src/probos/agent_work_runner.py
  765-798: _announce; 780: " ".join(f"@{self._callsign_of(slot)}" for slot in fresh); 791-794: create_thread(..., max_responders=len(fresh))
git show f576a881:src/probos/agent_onboarding.py
  711: if not re.match(r"^[A-Za-z][A-Za-z' -]{0,18}[A-Za-z]$", name):
src/probos/crew_utils.py:58-65 (_WARD_ROOM_CREW): architect, security_officer, operations_officer, training_officer, data_analyst among them
Grep '^callsign:' config/standing_orders/crew_profiles (b13-r7 checkout of f576a881)
  data_analyst "Rahda", architect "Number One", engineering_officer "LaForge", builder "Forge", diagnostician "Bones",
  operations_officer "O'Brien", pathologist "Selar", counselor "Troi", scout "Wesley", research_specialist "Brahms",
  pharmacist "Ogawa", security_officer "Worf", surgeon "Pulaski", _default "" (skipped by load_from_profiles), training_officer "Tucker", systems_analyst "Dax"
git show f576a881:tests/test_public_apis.py
  584-585: _MENTION_PATTERN, extract_mentions (import only; no signature check)
git show f576a881:tests/test_bf1055_mention_task_event.py
  139-141: for cls in (WardRoomService, MessageStore, ThreadManager): assert not hasattr(cls, "attach_dispatcher") / callable(...attach_callsign_registry) for the service and the store
pyproject.toml:9: requires-python = ">=3.12" (atomic groups, M13, exist since 3.11)
git ls-files --eol: i/lf w/crlf for models.py, threads.py, messages.py, service.py, PROGRESS.md, DECISIONS.md
```

## 11. Absence Verified (2026-12-13)

```
A1 CLAIM: extract_mentions is called in src/ only by the two Ward Room producers
   RUN:   Grep 'attach_callsign_registry|extract_mentions|_MENTION_PATTERN' src/ (f576a881 checkout)
   FOUND: threads.py:15, :536; messages.py:16, :283, :291; ward_room/__init__.py:10, :12, :25, :26 (re-export);
          models.py:191, :194, :196
   HOLDS: yes

A2 CLAIM: the mentions payload has two producers and four readers in src/, none of which mutates it
   RUN:   Grep '["\']mentions["\']' src/
   FOUND: producers threads.py:536, messages.py:283; readers ward_room_router.py:521, :528, :633,
          startup/communication.py:489; routers/chat.py:194, :479 (a chat thread's metadata, not the Ward Room payload)
   HOLDS: yes. Each reader iterates; none assigns into the list (read at the lines in section 10)

A3 CLAIM: the tests that bind a registry into the Ward Room mention single-word callsigns, bind a MagicMock, or bind None
   RUN:   Grep '_threads\._callsign_registry|ThreadManager.*callsign|attach_callsign_registry' tests/
   FOUND: test_ad628i_drill_due_checker.py:206 (real registry; bodies sanitise @ to (at)); test_ad654d_internal_emitters.py
          :701, :712, :723, :733, :743, :896, :915, :933 (_make_callsign_registry, :51-61: a MagicMock with resolve only;
          all_callsigns() returns a MagicMock that iterates empty); test_bf1020_s4_notification_replies.py:256 (real);
          test_bf1055_mention_task_event.py:83 (real; @Tucker only), :140-141; test_bf925_silent_guards.py:187 (real,
          set_callsign), :251 (None)
   HOLDS: yes. With the default crew, a multi-word or apostrophe callsign changes the output only when the text names it

A4 CLAIM: the tests whose texts name @O'Brien or @Number One do not bind a registry into the Ward Room
   RUN:   Grep "@O'Brien|@O\\'Brien|@Number One|@o'brien|@number one" tests/
   FOUND: test_ad1229_receipt_facts.py, test_ad1229_message_receipts.py, test_ad845_yeo_chat_task_creation.py,
          test_bf874_dm_callsign_and_fail_closed.py, test_bf874_dm_e2e.py (DM tags and titles)
   RUN:   Grep 'callsign_registry|mentions' in those five files
   FOUND: the registry handed to loops, routers and tools (callsign_registry=...), never attach_callsign_registry
   HOLDS: yes; none is in A3

A5 CLAIM: no test builds a ThreadManager without __init__ or calls _after_thread_commit directly
   RUN:   Grep '__new__\((ThreadManager|MessageStore)|_after_thread_commit' tests/
   FOUND: nothing
   RUN:   Grep 'ThreadManager\(|MessageStore\(' src/ tests/
   FOUND: service.py:139, :152; tests ad529, ad630, bf1021, bf103, bf164, bf920, orientation, self_monitoring (through
          __init__, so _callsign_registry is None)
   HOLDS: yes

A6 CLAIM: no test pins that ThreadManager lacks a callsign registry
   RUN:   the A3 grep
   FOUND: only test_bf1055_mention_task_event.py:139 (not hasattr(cls, "attach_dispatcher"))
   HOLDS: yes

A7 CLAIM: the AD-1346 store census does not see the new service call
   RUN:   Read test_ad1346_admission_store_writes.py:276-370 (f576a881)
   FOUND: _holder (:295) flags self._messages / self._threads passed as an argument or assigned; chains are flagged
          only when (holder, method) is a write route (:352-353); the test is :339-367
   HOLDS: yes. self._threads.attach_callsign_registry(callsign_registry) passes no holder and is not a write route

A8 CLAIM: no default callsign has a digit, a trailing period or a trailing hyphen, and none is a prefix of another
   RUN:   Grep '^callsign:' config/standing_orders/crew_profiles
   FOUND: the fifteen in section 10 (plus _default "")
   HOLDS: yes; only O'Brien and Number One have a character \w does not match

A9 CLAIM: CallsignRegistry has no longest-first list
   RUN:   git show f576a881:src/probos/crew_profile.py | grep -n "    def \|_callsign_to\|lower()"
   FOUND: methods __init__, load_from_profiles, bind_registry, resolve, get_callsign, all_callsigns,
          live_callsign_map, set_callsign, get_profile, set_vision_capable, set_vision_capable_by_type (:701-844)
   HOLDS: yes
```

## 12. Check again at build time

On the build head (main after the F1+F2 merge): every SEARCH block occurs exactly once in its file; P-TH-3's first line is BF-1056's. Re-run A1 (a new `extract_mentions` caller needs the vocabulary decision), A2 (a new payload reader must resolve case-insensitively) and A3 (a new test that binds a registry into the Ward Room and names a multi-word callsign).

## 13. Prior Art and Blind Spots

**Internal prior work:**
- BF-874 (#1429; `proactive.py:114-121`): the `[DM @Number One]` tag reads a multi-word callsign because the bracket ends it. Free text has no such delimiter, so the roster must decide; **not reusable**, cited as the sibling defect.
- AD-485 (`agent_onboarding.py:711`): the ceremony's character set. **Adopted** as the reason D1 needs no class: every chosen name starts and ends with a letter, so `(?!\w)` is the right boundary (SV1).
- BF-016a (`:985-987`), BF-157 (`:631-638`), AD-453 (`messages.py:466-480`): **unchanged consumers**, which now receive whole callsigns.
- BF-1056 blind spot 1: **closed** for members whose callsigns the registry knows (S7).

**External prior art:** skipped. This is a Ward Room grammar fix with its roster at hand. `docs/research/reference-projects.md` was not consulted, because the review is for design ADs, not bug fixes.

**Blind spots:**
1. **What the change does to notices (and only that).** A Captain thread or reply naming a member whose callsign has an apostrophe, a space or a hyphen now notifies that member alone (BF-016a) instead of every subscribed agent. An agent post naming him now marks him mentioned, which makes him a direct target that the cooldown, round and BF-236 gates do not filter (`:693-697`, `:729-749`), as a single-word callsign already does. This contract claims nothing about turns or cost.
2. **`_announce`'s slot-id fallback** (`finalize.py:3854`): a member with no callsign is written `@<slot id>`, which names no one, so under BF-1056's cap his slot goes to a peer. Not slice 1's; recommend recording it with slice 2.
3. **Look-alike characters.** A writer that types `O’Brien` (U+2019) or `Number  One` still names no one (G3, U2's double-space case). Whether LLM-written posts use curly apostrophes was not measured. Considered, deferred: a probe of the live Ward Room's post bodies for `@O’` would settle it. The other way round, measured by the round-1 reviewer (2026-12-13): under `re.IGNORECASE` in Unicode mode, `@O'Brıen` (U+0131) and `@O'Brİen` (U+0130) match `O'Brien` and are returned as written; `CallsignRegistry.resolve` lowercases them, finds no key, and the router treats them as any unresolved name (the five unmarked notices, as before). No change to D1.
4. **A name the roster gains or loses mid-text.** The vocabulary is read once per creation (D3), so one post is read against one roster.
5. **Visiting officers (AD-701)** are not in `CallsignRegistry`; `@<their name>` stays `@word`. Considered, deferred.
6. **Duplicate mentions** (`@Worf @Worf`) still give two entries and so two slots (BF-1056 blind spot 4); D1 keeps the `@word` behaviour.
7. **Slice 2 is next:** the `crew_profile.py` parsers and their callers, P3, probe the HXI `@O'Brien` path before drafting (#2142).

## 14. Rollout

**Commits:** one commit with the source blocks and the new file, then the trackers (or both in one). Put each entry at the top of its log (PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under `## Era V — Civilization (Phases 31-36)`). Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`, and commit what the generator writes. Stage explicit paths only.

PROGRESS.md entry:
```
**BF-1057 (2026-12-13), #2142 slice 1 -- an @mention of a callsign with an apostrophe, a space or a hyphen now names that callsign in the Ward Room.**
- **Cause.** `extract_mentions` read `@(\w+)`, so `@O'Brien` gave `O` and `@Number One` gave `Number`, and neither resolved: a Captain thread addressed to either notified every subscribed agent, unmarked, and an agent post naming either marked no one and linked no one.
- **Change.** D1-D4 of `prompts/bf-1057-registry-aware-mention-matcher.md`: `extract_mentions` takes the callsign registry's callsigns (longest first, ignoring case, a non-word character or the end after the match; else `@word`), and the thread manager and message store read with them. No router change; the payload stays a list of strings.
- **The Captain sees.** After the next restart, a thread or reply addressed `@O'Brien` or `@Number One` notifies that member alone, marked as mentioned; single-word callsigns and `@captain` read as before.
- **Recorded, not done.** Slice 2 of #2142 (the `crew_profile.py` parsers); `_announce` writing a slot id for a member with no callsign; look-alike apostrophes.
- Tests `tests/test_bf1057_registry_aware_mentions.py` (12; 45 collected). Contract `prompts/bf-1057-registry-aware-mention-matcher.md`.
```

DECISIONS.md entry:
```
### BF-1057 -- the Ward Room reads an @mention against the callsign registry (2026-12-13, #2142 slice 1)

- **The rule.** D1 of `prompts/bf-1057-registry-aware-mention-matcher.md` (the registry's callsigns first, longest first, ignoring case, bounded by a non-word character or the end; else `@word`); no vocabulary reads as before (D2); the vocabulary is every callsign the registry maps, read at each creation (D3); the Ward Room's one registry binding reaches the thread manager and the message store (D4).
- **Why.** Only the roster knows where a name such as `O'Brien` or `Number One` ends; every reader of the payload already resolves whole callsigns case-insensitively, so the producer was the gap.
- **Rejected.** A wider character class (`@Tucker's` would name `Tucker's`; a space cannot be bounded); a matcher method on `CallsignRegistry` (`crew_profile.py` would import the Ward Room package, or copy the grammar); an id token written at compose time (a new protocol).
```

**The PR:** its own, after BF-1055 and BF-1056 merge. Title, for example, `BF-1057 (#2142 slice 1): an @mention of O'Brien or Number One names that member in the Ward Room`. Body: `Refs #2142` (slice 2 stays open), "What the PR proves", the focused result, the mutation campaign record and the gate receipt.

**What the PR proves:** with the real Ward Room, router and registry, a Captain thread naming `@O'Brien`, `@Number One` or `@Tucker's` notifies that member alone, marked mentioned (S1); a callsign that is a prefix of another names the one written (S2); an unknown name is read as the word and names no one (S3); an agent post naming O'Brien marks him mentioned and links him (S4); a Ward Room with no registry reads as before (S5); a named member who is not alive is named but not notified, and a post naming him names him (S6); an AD-1347-shaped notice naming O'Brien and Tucker with cap 2 notifies exactly those two, marked (S7); a callsign set after binding is read whole by a thread and by a post (S8); a one-shot vocabulary is read whole (U4); and the grammar's cells in section 7. **What it does not prove:** anything on the running vessel; the NATS priority header (G4); ship and DM channels (G1); look-alike characters (G3); any count of turns.

**Live check (optional; not verified here):** in the HXI, post a Captain thread `@O'Brien status of your last task?` in O'Brien's department channel. On a copy of the vessel's `cognitive_journal.db`: `SELECT DISTINCT agent_id FROM cycle_causes WHERE trigger_thread_id = '<id>' AND trigger_post_id = '' AND intent = 'ward_room_notification';`. Oracle: **one row, O'Brien's slot id, is the positive**. **Any other agent's id fails**: record it on #2142 with the thread id. **Zero rows is inconclusive**, not a pass: it also happens when O'Brien is stopped, when the vessel records no cycle cause for the notice, or when the thread never routed, so it shows nothing about the notification; repeat the check or record nothing. What a row shows: that a `ward_room_notification` for this thread started a cycle for that agent. What it cannot show: that no other agent was notified without starting a cycle (a notice dropped, coalesced or still queued leaves no row), so even the positive is evidence about started cycles, not about every notice delivered.

**What this contract must not claim about the vessel:** any count of turns or notices saved; anything about the live data directory (`%LOCALAPPDATA%\ProbOS\data`), which was not read.

## Revision (2026-12-13, build time, by the orchestrator: three stale or mistaken lines; no design change)

- **Status line.** The header said "Ready to build after BF-1055 and BF-1056 merge (their pull request is under review)". They merged as pull request #2144 (merge commit `bbaf0ef0`, 14:26:54Z), and its tree `64427d91` equals the F1+F2 head's tree `f576a881` that this contract was written against, so every cited line number holds on main. The header now says so.
- **Section 6, the Builder notes of `models.py`.** The warning against an atomic group pointed at "M25", which did not exist in the first draft (round 1 now uses M25 for the post-path mutant); the atomic-group mutant is M13. The reference is corrected.
- **The pull request.** Section 14's "The PR" and "Title" lines describe a later step ("after BF-1055 and BF-1056 merge"; a title that begins `BF-1057`). The repository practice for titles and commit subjects is `#<issue>: ...` with no AD- or BF- token, so the title of the pull request is `#2142 slice 1: ...`; the body keeps `Refs #2142` and the issue stays open for slice 2.
- **Oracle.** The oracle applies section 6 to main `bbaf0ef0` as 9 edits and one new file, and its emit equals, byte for byte, the emit made against the F1+F2 head `f576a881` (5 files). The 44 cases of the first draft's new file passed on that emit (the round-1 amendment below makes it 45), and the mutation table's anchors (M1-M24, and the post-path variant of M23 that M23's row names) each matched once.
- **Round-1 note on the header's `BF-1057` Grep line (F3).** The amendment's sentence also named a sibling prompt that exists only as an untracked file of the Architect's scratch worktree; it now says only what a checkout of main shows (this prompt and `docs/development/open-ads-report.md:32`).

## Revision (2026-12-13, review round 1: NOT READY, F1 to F4; by `claude-architect`)

`Design: holds: the review found no defect in the src/ blocks (P1 48,056 generated cases with zero differences, P2-P5 held); all four findings are in the tests or the prose, and no decision D1-D4 changes.`

- **F1 (P2): the post path's contracts and a one-shot vocabulary were unprotected.** The reviewer's X2, X3 and X4 are now M25 (post vocabulary frozen at binding), M26 (post vocabulary of live members only) and M27 (vocabulary traversed twice); the orchestrator's harness showed all three surviving the 44 cases. Change, in P-T1 only, with the 12 function names kept: S8 gains a post leg (a Captain post `@Mister Worf, ...` after the rename; event mentions `["Mister Worf"]`, kills M25); S6 gains a post leg (a Captain post `@O'Brien ...` with O'Brien not alive; `["O'Brien"]`, kills M26); U1 gains an empty `iter([])` leg and an empty generator leg (D2, compatibility; kill nothing new); U4 gains `iter(known)` and generator legs and a case 3 whose first callsign is the one named (kills M27 with case 2). Counts: 12 functions, 45 collected (U4 2 -> 3). M18 and M20 gain the S6 and S8 post legs as killers; every other row is unchanged (the new legs follow their tests' existing assertions, so a mutant that failed those still fails there first). Input matrix: two rows added (producer, vocabulary form), registry state and author updated; G2 narrowed to the routing of a Captain post. Note: the orchestrator's block above says "M25 does not exist"; that was true of v1, and M25 is now the post-path frozen-vocabulary mutant, unrelated to the atomic group (M13).
- **F2 (P3): two acceptance lines were false.** Acceptance 3 now expects 41 failed and 4 passed of 45, with U1 failing at its third assertion, and says it is derived from the orchestrator's measured 40/4, not run. Acceptance 4 is now a delta against main's 16 Ruff diagnostics (listed), with the new test file clean.
- **F3 (P3): the header's absence claim was false.** Line 4 now records `docs/development/open-ads-report.md:32` (the generated report's next-free BF number) and limits the claim to commits, other prompt files and tracker entries; it is not a collision.
- **F4 (P3): the live check accepted zero rows.** Zero rows is now inconclusive, one row of O'Brien's slot is the positive, any other agent fails, and the text says what a recorded cycle shows and what it cannot.
- **Unicode note** (not a finding): recorded under blind spot 3 as measured by the reviewer; D1 unchanged.
- **Unchanged:** every `src/` block (P-MO-1/2, P-TH-1/2/3, P-MS-1/2/3, P-SV-1), D1-D4, and the section 14 tracker texts except the count `(12; 45 collected)`.
- **Sweep for the same classes of claim**, over the whole prompt:
  - *A "found nothing" that does not hold:* section 11's absences re-run on this worktree (main `bbaf0ef0`, tree equal to `f576a881`): A1 (`extract_mentions|_MENTION_PATTERN` in `src/`: the same twelve lines), A5 (`__new__\((ThreadManager|MessageStore)|_after_thread_commit|_after_post_commit` in `tests/`: no matches) hold. A2-A4 and A6-A9 list what they found rather than claiming nothing; not re-run in this call.
  - *A stated outcome of a run not made:* acceptance 3 and 4 now say whose run they rest on; section 7's new killers are marked "by reading, not run"; section 1's reproduction and the Builder notes were already marked as the orchestrator's run or by reading.
  - *An acceptance line that cannot be met:* acceptance 1, 2, 5, 6 checked against the blocks and the new counts; 4 was the one (unchanged code's diagnostics), now a delta.
