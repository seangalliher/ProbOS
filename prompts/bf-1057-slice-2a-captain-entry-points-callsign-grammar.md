# BF-1057 slice 2a: the Captain's @O'Brien and @Number One reach that member from the HXI, the CLI and the channels (#2142)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Number:** no new number. This is slice 2a of BF-1057 (#2142); slice 1 merged as pull request #2145 (main `b5cfc9a7`). `scripts/ad_ceiling.py` on this worktree: ceiling AD-1431 (GitHub issue titles), next AD-1432; not used.
**Status:** ready to build on main `b5cfc9a7b5f90545039500c6a2be6a2e44bcf270`. Every line number below is of that head.
**Decision source:** the Architect's decision on #2142, comment 7679411062 (slice 2a, P2, one grammar), and the orchestrator's first-hand probe in it (`G:\tmp\probe_hxi_mention.py`).
**Dependencies:** slice 1 (merged). Slice 2b (the hand-off parsers, `routers/thread_fanout.py`, `cognitive/conversation_trust.py`, `cognitive/source_governance.py`, vocatives) imports the module this slice creates and is not in it.
**Estimated tests:** 16 new test functions, 61 collected, in one new file. No existing test is edited, deleted or skipped.
**Scope:** one commit plus the trackers. Files: new `src/probos/callsign_grammar.py`; `src/probos/ward_room/models.py`, `crew_profile.py`, `routers/chat.py`, `experience/shell.py`, `experience/commands/session.py`, `channels/base.py`; new `tests/test_bf1057_s2a_captain_entry_points.py`; `PROGRESS.md`, `DECISIONS.md` and the ledger pair the generator writes. No config, event type, route, schema or `ui/` change.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for the six edited source files, `PROGRESS.md` and `DECISIONS.md`. The blocks are LF and ASCII; match after normalising line endings.
**Design verdict:** `Design: holds: every consumer of the three parsers' callsign hands it to CallsignRegistry.resolve, which lower-cases and looks up the whole name (crew_profile.py:753; chat.py:208, :487; session.py:46; base.py:377, :424), so a parser that returns "O'Brien" instead of "O" is the whole change; slice 1's matcher already reads that grammar and is moved, not rewritten.`

---

## 1. Problem

The Captain's three entry points read an @mention with `@(\w+)`, which stops at an apostrophe or a space:

| Parser (`crew_profile.py`) | Today's pattern | `@O'Brien hi` | `@Number One hi` |
|---|---|---|---|
| `extract_callsign_mention` `:889-901` | `re.search(r'@(\w+)', text)` `:895` | `("O", "'Brien hi")` | `("Number", "One hi")` |
| `is_directed_mention` `:904-918` | `re.match(r'@\w+', stripped)` `:918` | `True` | `True` |
| `extract_all_leading_callsign_mentions` `:921-942` | `re.match(r'@(\w+)\s*', remaining)` `:937` | `(["o"], "'Brien hi")` | `(["number"], "One hi")` |

`CallsignRegistry.resolve("O")` and `resolve("Number")` are `None` (`:753` looks up the lower-cased whole name; no profile is called `O` or `Number`).

**Probe** (the orchestrator's, first-hand, recorded on #2142; not re-run here): `POST /api/chat` through `create_app` over `MagicMock(spec=ProbOSRuntime)` with a real `CallsignRegistry` over the default crew. `@Tucker ...` takes the DM path (`intent_bus.send` once, no natural-language call). `@O'Brien ...` and `@Number One ...` make no send and one natural-language call with the whole text.

**The consult's "by reading" claims, re-read for this draft:**

| Claim | Holds? | Evidence |
|---|---|---|
| The CLI prints "Unknown crew member: @O" | **holds** | `shell.py:247-252` passes `extract_callsign_mention(line)[0]` (`"O"`) to `handle_at_parsed`; `session.py:46-51` prints `Unknown crew member: @{callsign}` when `resolve` is `None`. The in-session branch (`shell.py:234-240`) does the same. `SessionManager.handle_at` (`session.py:29-36`) reads the same way but has no caller (A1) |
| `@Tucker @O'Brien hi` fans out with a "(callsign not recognized)" stub for O'Brien and sends Tucker `'Brien hi` | **holds** | `:937` gives `["tucker", "o"]`, remaining `'Brien hi`; `chat.py:165` (two or more) takes the fan-out; `:206-208` resolve `"o"` to `None`; `:223-229` stub `callsign="o"`, `"(callsign not recognized)"`; `:261-269` Tucker's intent carries `text=remaining_message`. `@O'Brien @Tucker hi` gives `["o"]` (the walk stops at `'Brien`), so `:484-487` reads `"O"`, `resolve` is `None`, and the whole text goes to the natural-language path: Tucker is dropped |
| A paired visiting officer's `@O'Brien` is refused with `_PAIRED_NO_CONVERSATION` although it holds `dm.send` | **holds** | `base.py:423-430`: `resolve("O")` is `None`, so it returns before `require_session_capability` (`:431-437`) is reached |
| `base.py:373-379` takes a mention anywhere in the text, with no `is_directed_mention` check | **holds** | No `is_directed_mention` in `channels/base.py` (A3). `Hello @Tucker are you free?` through a channel is a DM to Tucker today, with `Hello are you free?`; `tests/test_callsign_routing.py:169-194` pins that for `Hello @wesley`. This slice keeps that rule and applies it to multi-word names too |

## 2. Solution

One grammar, in one stdlib-only leaf module, read by every Captain entry point and by the Ward Room:

- New `src/probos/callsign_grammar.py` holds slice 1's matcher unchanged in behaviour: `mention_pattern(known_callsigns, *, suffix="")` builds `@(?:(<callsigns, longest first, escaped>)(?!\w)|(\w+))` ignoring case, or `@(\w+)` when there is no non-empty callsign; `mention_name(match)` gives the name as written; `find_mentions(text, known_callsigns)` gives every mention in order.
- `ward_room/models.py`: `extract_mentions` delegates to `find_mentions`; `_MENTION_PATTERN` becomes the module's `WORD_MENTION_PATTERN` (same pattern, same public name). Its signature and output stay.
- `crew_profile.py`: the three parsers gain an optional `known_callsigns` and build their pattern with `mention_pattern` once per call.
- The callers pass `<runtime>.callsign_registry.all_callsigns().values()`, read for each message, only when the text holds an `@` (D5).

**Heavier designs rejected (one line each):**
- A second matcher in `crew_profile.py`: two copies of the grammar drift; slice 2b would need a third.
- The matcher as a `CallsignRegistry` method: `ward_room/models.py` would import `crew_profile` for a pure function, and slice 2b's parsers that run without a registry would have to construct one.
- Normalising the text (curly apostrophes, double spaces) before matching: no evidence a writer produces them; slice 1 blind spot 3, deferred.
- An id token written by the HXI at compose time: a protocol change for every writer; not needed for the grammar.
- Caching compiled patterns in the module: `re.compile` already caches by pattern text (D6).

## 3. Decisions

- **D1 (where the grammar lives).** `src/probos/callsign_grammar.py`, a top-level module that imports only `re` and `collections.abc` (and `__future__`). `crew_profile.py` (a foundation module, `tests/test_layer_boundaries.py:35-37`) and `ward_room/models.py` both import it; neither imports the other, so no cycle is added. `crew_profile.py` still imports nothing from `ward_room` (A6). The architecture checker ranks only five packages (`scripts/check_architecture_principles.py:80-85`); a top-level module is unranked and is neither a source nor a target of the layer rule (`:544-547`, `:588`, `:601`). `tests/test_layer_boundaries.py:145-150` maps a top-level module to `"core"` and `:169` allows any import of one. No row is needed in `architecture-baseline.yaml`: the module defines no class (the SRP rule counts `ClassDef`s, `:558-583`), opens no database and starts no task. It reads no config, so the config-facade and config-reader checks have nothing to see. `scripts/check_dormant_classes.py` and `scripts/check_store_registry.py` were not read; by their names they census classes and stores, of which the module has none. The orchestrator's architecture check (acceptance 6) is the evidence.
- **D2 (the grammar is slice 1's, moved).** `mention_pattern` is slice 1's `extract_mentions` body (`models.py:204-208`) with two additions that change nothing for slice 1: `suffix` (a regex with no group, appended after the mention; default `""`) and the no-vocabulary branch returning `re.compile(r"@(\w+)" + suffix)` instead of using `_MENTION_PATTERN`. `mention_name` returns the first non-empty group, which is the word for `@(\w+)` and the callsign-or-word for the grammar. `find_mentions` is `[mention_name(m) for m in mention_pattern(known).finditer(text)]`, which equals `findall` for both patterns (neither can match empty: both start with a literal `@` and a non-empty group). Slice 1's file `tests/test_bf1057_registry_aware_mentions.py` must pass unchanged.
- **D3 (`known_callsigns` for each parser).** `None`, an empty iterable, or one holding only empty strings gives exactly today's pattern text: `@(\w+)` for `extract_callsign_mention` and `is_directed_mention` (`@(\w+)` matches exactly where `@\w+` does), `@(\w+)\s*` for the leading run. The vocabulary is traversed once, by `mention_pattern`'s set comprehension, which is the copy; each parser calls `mention_pattern` once per call (the leading run builds it before its loop), so a one-shot iterator is read whole. With a vocabulary:
  - `extract_callsign_mention` returns the first mention **as written** (`@o'brien hi` gives `("o'brien", "hi")`); `resolve` lower-cases it. The remaining text is `text[:start] + text[end:]`, runs of two or more spaces collapsed to one, stripped, as today; the match ends at the name (the lookahead consumes nothing), so `Hello @O'Brien how are you?` gives `("O'Brien", "Hello how are you?")` and `@O'Brien's report` gives `("O'Brien", "'s report")`, the shape `@Tucker's report` already has.
  - `is_directed_mention` matches the grammar at the start of the left-stripped text. Every callsign the naming ceremony accepts starts with a letter (`agent_onboarding.py:711`), which `@\w+` already matches, so for those the answer is the same with or without the vocabulary; it differs only for a callsign that starts with a non-word character, which a profile YAML can carry (`load_from_profiles` checks no characters, `crew_profile.py:728-733`). The argument keeps the three parsers on one grammar.
  - `extract_all_leading_callsign_mentions` walks with the grammar plus `\s*`, so a known multi-word name is one token, and keeps returning lower-case: `@Tucker @O'Brien hi` gives `(["tucker", "o'brien"], "hi")`.
- **D4 (the vocabulary source).** Each caller reads `all_callsigns().values()` from the same `callsign_registry` object it then passes the name to:

  | Caller | Vocabulary read from | Name looked up at |
  |---|---|---|
  | `routers/chat.py` `chat` | `runtime.callsign_registry` | `:208`, `:487` (same `runtime`) |
  | `experience/shell.py` `execute_command` (both branches) | `self.runtime.callsign_registry` | `session.py:46` via `handle_at_parsed(..., self.runtime, ...)` (`shell.py:238-239`, `:250-251`) |
  | `experience/commands/session.py` `handle_at` | `runtime.callsign_registry` | `:46`, the same `runtime` argument |
  | `channels/base.py` `handle_message` | `self.runtime.callsign_registry` | `:377` |
  | `channels/base.py` `_handle_paired` | `self.runtime.callsign_registry` | `:424` |

  `all_callsigns()` returns a copy of `{agent_type: display callsign}` (`:776-778`), whose values are the names `_callsign_to_type` holds lower-cased (`load_from_profiles` `:732-733` and `set_callsign` `:796-797` write both maps together). A `dict_values` view is re-iterable, so `chat` reads it once and passes it to all three parsers.
- **D5 (read only when the text holds an `@`).** Each caller computes `... .all_callsigns().values() if "@" in <text> else ()`. Every mention begins with a literal `@`, so for a text without one every parser returns `None`, `False` or `([], text)` under any vocabulary, and `()` is exactly the no-vocabulary reading. The gate keeps today's property that a plain message never touches the registry: `tests/test_ad720d_vision_pipethrough.py:75` posts plain text to `/api/chat` over a `SimpleNamespace` runtime with no `callsign_registry` (A2), and an unconditional read would raise `AttributeError` there. In `chat`, the gate reads `text` before the attachment augmentation (`:148-150`); when the original text held no `@`, the augmented text is read with `()`, which is today's reading.
- **D6 (cost).** Each parser call builds the pattern: a set and a sort of at most the roster (15 default callsigns), a join of escaped names, and `re.compile`, which in CPython 3.12 returns the cached object for the same pattern text and flags (`re/__init__.py:274-277`, `_compile` `:280`; LRU of 512). The pattern text is identical while the roster is. The entry points run once per Captain message, a human rate. Not measured here; no own cache (as slice 1, whose Builder note says the same). If the orchestrator wants a number, run the command in section 9's "Wanted" list.
- **D7 (the channel rule).** `handle_message` keeps reading a mention anywhere in the text (BF-009), with no `is_directed_mention` check; a multi-word name now follows that same rule. `_handle_paired` keeps its order: a mention that names a registry callsign, then `require_session_capability(did, CAP_DM_SEND, ...)`, then the DM. The only new behaviour there is that a granted `dm.send` reaches a multi-word name; a refused or missing capability is still refused.

The commit message, the PR text and both tracker entries point to D1-D7; they do not restate them.

## 4. Consumers

| Consumer | Must accept | Evidence |
|---|---|---|
| `CallsignRegistry.resolve` | a name in any case | `:753` `callsign.lower()` |
| `chat` fan-out stub and reply callsign | a lower-case name for an unresolved stub; the registry's display name for a resolved one | `:224-229`, `:233`, `:240` |
| `chat` single-DM replies | the name as written in `"... Send a message: @{callsign} <message>"` | `:497` |
| `chat` response `mentions` and the main-chat thread metadata | lower-case names | `:194`, `:479` |
| `session.handle_at_parsed` | the name as written; it prints `@{callsign}` only when unresolved | `:46-51` |
| `channels/base.py` `_handle_callsign_resolved` | the name as written in `"... Send a message: @{callsign} <message>"` | `:450` |
| Callers that pass no vocabulary: `routers/thread_fanout.py:242` (slice 2b), every existing test | identical output | D3; G1 pins it against copies of main's bodies |
| `ward_room` `extract_mentions` callers (`threads.py:543`, `messages.py:278`) | identical output | D2; slice 1's 45 cases unchanged |

## 5. Tests

**New file `tests/test_bf1057_s2a_captain_entry_points.py`** (full code in section 6, P-NEW-2). Pure cases call the parsers. HXI cases post through `create_app` over `MagicMock(spec=ProbOSRuntime)` as `tests/test_callsign_routing.py:57-91` and the probe build it, with a real `CallsignRegistry` over the default crew bound to a stub whose every pool holds one live agent `<agent_type>-0`. Channel cases run the base class's `handle_message` over a `SimpleNamespace` runtime with that registry. Paired cases reuse BF-903's rig (`tests/test_bf903_channel_and_mcp.py:159-193`: real `AgentIdentityRegistry`, `VisitingOfficerRegistry`, `PairingService`, `IntentBus`) with the Counselor renamed `O'Brien` through `set_callsign`, the naming ceremony's path. CLI cases reuse `tests/test_session_mode.py:15-64` (`_make_shell`, a real registry over the default crew).

| Id | Test | Holds |
|---|---|---|
| G1 | `test_without_known_callsigns_each_parser_reads_as_before` (12 texts) | D3: no vocabulary, `None`, `[]`, an empty iterator, an empty generator and `["", ""]` give exactly what copies of main's three bodies give |
| G2 | `test_the_first_mention_is_read_whole_with_the_name_as_written` (12) | D3: apostrophe, space, case as written, prose before, no message, single word, a callsign that begins a longer word, unknown name, a word character after a multi-word name, possessive, none, bare `@` |
| G3 | `test_a_directed_mention_is_read_by_the_same_grammar` (7) | D3: leading only; a callsign that starts with a non-word character is read only with the vocabulary |
| G4 | `test_the_leading_run_takes_a_known_multi_word_name_as_one_token` (10) | D3: both orders, a multi-word name then another, alone, upper case and extra spaces, possessive, unknown second, prose first, a word character after, adjacency |
| G5 | `test_a_one_shot_vocabulary_is_read_once_by_each_parser` (3) | D3: an iterator and a generator, whose first callsign is the one named, read as the tuple does |
| G6 | `test_the_ward_room_and_the_entry_points_read_by_one_grammar` (1) | D1, D2: `extract_mentions` gives `find_mentions`'s reading; the module imports only the standard library |
| H1 | `test_the_captain_dms_a_member_whose_callsign_has_an_apostrophe_or_a_space` (2) | **The issue's acceptance at the HXI**: `@O'Brien ...` and `@Number One ...` send one DM to that member's agent, with the message only; no natural-language call |
| H2 | `test_two_leading_names_fan_out_to_both_members` (2: both orders) | Both members get `hi`; mentions in text order; no "(callsign not recognized)" stub |
| H3 | `test_a_name_after_prose_is_not_a_dm` (1) | BF #467 at the HXI: `Hello @O'Brien, status?` takes the natural-language path with the whole text |
| H4 | `test_a_single_word_name_and_an_unknown_name_route_as_before` (2) | `@Tucker status?` is a DM to Tucker; `@picard hello` takes the natural-language path |
| C1 | `test_a_channel_message_naming_a_member_reaches_that_member` (4) | D7: `@O'Brien`, `Hello @O'Brien` (the channel's anywhere rule), `@Number One`, and the control `@Tucker` |
| C2 | `test_a_channel_message_naming_no_member_takes_the_natural_language_path` (1) | `@picard hello`: no DM, one natural-language call |
| C3 | `test_a_paired_officer_holding_dm_send_reaches_a_multi_word_name` (1) | D7: a visiting officer with `dm.send` reaches O'Brien over the real bus |
| C4 | `test_a_paired_officer_without_dm_send_is_still_refused` (1) | D7: the capability is still checked for that name: refused with the code, a refusal event on `channel.<name>.dm`, nothing delivered |
| L1 | `test_the_shell_enters_and_switches_sessions_by_multi_word_names` (1) | Both shell branches: `@O'Brien report` enters O'Brien's session and sends `report`; in session, `@Number One status` switches and sends `status`; no "Unknown crew member" |
| L2 | `test_handle_at_reads_a_multi_word_name` (1) | `SessionManager.handle_at("@Number One", ...)` enters Number One's session |

16 functions, 61 collected (12+12+7+10+3+1+2+2+1+2+4+1+1+1+1+1).

**Focused command** (Builder, after the slice):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1057_s2a_captain_entry_points.py tests/test_bf1057_registry_aware_mentions.py tests/test_public_apis.py tests/test_ward_room_agents.py tests/test_bf212_game_move_notification.py tests/test_callsign_routing.py tests/test_bf467_directed_mention.py tests/test_ad719_chat_fanout.py tests/test_ad719_episodic_writes.py tests/test_session_mode.py tests/test_session_manager.py tests/test_bf903_channel_and_mcp.py tests/test_channel_base.py tests/test_ad1378_s0_entry_points.py tests/test_ad720d_vision_pipethrough.py tests/test_bf790_denial_is_not_silence.py tests/test_hxi_chat_integration.py tests/test_layer_boundaries.py -q -n 0
```

Why each: the new file; slice 1's file and the other `extract_mentions`/`_MENTION_PATTERN` importers (`test_public_apis.py:584-585`, `test_ward_room_agents.py:10`, `test_bf212_game_move_notification.py:3`); every test file that imports a changed parser (`test_callsign_routing.py:10`, `test_bf467_directed_mention.py`, `test_ad719_chat_fanout.py:20`); the files that drive the changed callers (`/api/chat`: `test_ad719_*`, `test_ad1378_s0_entry_points.py:77-126`, `test_bf790_*:238`, `test_hxi_chat_integration.py`; shell and session: `test_session_mode.py`, `test_session_manager.py`; channels: `test_bf903_channel_and_mcp.py`, `test_channel_base.py:402-440`); `test_ad720d_vision_pipethrough.py`, which pins D5's gate (M28); and the layer census for the new module (D1). `test_ad951_next_speaker_selection.py` names `is_directed_mention` only in a comment (`:144`) and is not listed.

## 6. Implementation

### Section 1: `src/probos/callsign_grammar.py` (new file, full) (P-NEW-1)

```python
"""BF-1057 (#2142): the one grammar of an @callsign mention.

A mention is ``@`` followed by a name. With the callsign registry's callsigns (``known_callsigns``), each ``@`` first
tries those callsigns, longest first and ignoring case, and takes one only when a non-word character or the end of the
text follows it: ``@O'Brien`` and ``@Number One`` name those callsigns, ``@Tucker's`` names Tucker, and ``@Tuckerman``
does not. Where none matches, and with no callsigns, ``@word`` is read (``@captain``, a name the registry does not
know). Each name is returned as written in the text.

The Ward Room's ``extract_mentions`` (slice 1) and the Captain's entry-point parsers in ``crew_profile`` (slice 2a)
read mentions here. Standard library only, so that ``crew_profile`` and ``ward_room`` both import it and neither
imports the other.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

#: ``@word``: the reading with no callsigns. ``probos.ward_room.models._MENTION_PATTERN`` is this pattern.
WORD_MENTION_PATTERN: re.Pattern[str] = re.compile(r"@(\w+)")


def mention_pattern(known_callsigns: Iterable[str] | None = None, *, suffix: str = "") -> re.Pattern[str]:
    """The pattern of one @mention, followed by ``suffix`` (a regular expression with no group; default nothing).

    With no non-empty callsign in ``known_callsigns`` (None, empty, or only empty strings) it is the ``@word`` pattern
    plus the suffix, with one group. Otherwise the callsigns are tried first, as the module docstring says, ignoring
    case, with two groups (the callsign, the word). ``known_callsigns`` is traversed exactly once, so a one-shot
    iterator is read whole; build the pattern once per text and reuse it.
    """
    names = sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))
    if not names:
        return re.compile(r"@(\w+)" + suffix)
    alternatives = "|".join(re.escape(name) for name in names)
    return re.compile(rf"@(?:({alternatives})(?!\w)|(\w+)){suffix}", re.IGNORECASE)


def mention_name(match: re.Match[str]) -> str:
    """The name a :func:`mention_pattern` match read, as written in the text: the callsign, or else the word."""
    return next(group for group in match.groups() if group)


def find_mentions(text: str, known_callsigns: Iterable[str] | None = None) -> list[str]:
    """Every @mention in ``text``, in the order they appear, each as written, repeats kept."""
    return [mention_name(match) for match in mention_pattern(known_callsigns).finditer(text)]
```

Builder notes for P-NEW-1:
- Keep the lookahead after the group and the group non-atomic (slice 1's M13): when a longer callsign fails its boundary, the engine backtracks into a shorter one before `(\w+)`.
- `mention_name` never exhausts the generator: `(\w+)` is non-empty and empty callsigns are dropped (M6, M8 depend on that).
- Do not add a cache (D6).

### Section 2: `src/probos/ward_room/models.py`

**P-MOD-1** (`:3-7`)

SEARCH:
```python
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
```
REPLACE:
```python
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from probos.callsign_grammar import WORD_MENTION_PATTERN, find_mentions
```

**P-MOD-2** (`:192-209`)

SEARCH:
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
REPLACE:
```python
_MENTION_PATTERN = WORD_MENTION_PATTERN  # BF-1057 slice 2a (D2): the one grammar's @word pattern, under its public name


def extract_mentions(text: str, known_callsigns: Iterable[str] | None = None) -> list[str]:
    """Extract @callsign mentions from text, in the order they appear, each as written.

    BF-1057 (#2142, D1-D2): with ``known_callsigns`` (the callsign registry's callsigns), each ``@`` first tries those
    callsigns, longest first and ignoring case, and takes one only when a non-word character or the end of the text
    follows it: ``@O'Brien`` and ``@Number One`` name those callsigns, ``@Tucker's`` names Tucker, and ``@Tuckerman``
    does not. Where none matches, and with no ``known_callsigns``, ``@word`` is read (``@captain``, a name the registry
    does not know). Slice 2a: read by the one grammar, ``probos.callsign_grammar``.
    """
    return find_mentions(text, known_callsigns)
```

Builder notes for P-MOD-1/2: `import re` is deleted because nothing else in `models.py` uses it (A5). `Iterable` stays (the signature). `_MENTION_PATTERN` keeps its name: `ward_room/__init__.py:10`, `:25` re-export it and `tests/test_public_apis.py:584` imports it.

### Section 3: `src/probos/crew_profile.py`

**P-CRW-1** (`:18-24`)

SEARCH:
```python
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Any, ClassVar, TYPE_CHECKING

if TYPE_CHECKING:
```
REPLACE:
```python
import time
from collections.abc import Iterable
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Any, ClassVar, TYPE_CHECKING

from probos.callsign_grammar import mention_name, mention_pattern

if TYPE_CHECKING:
```

**P-CRW-2** (`:889-942`)

SEARCH:
```python
def extract_callsign_mention(text: str) -> tuple[str, str] | None:
    """Extract the first @callsign mention from text (BF-009).

    Returns (callsign, remaining_text) or None if no @mention found.
    The remaining_text has the @callsign removed and is stripped.
    """
    match = re.search(r'@(\w+)', text)
    if match:
        callsign = match.group(1)
        remaining = text[:match.start()] + text[match.end():]
        remaining = re.sub(r'  +', ' ', remaining).strip()
        return (callsign, remaining)
    return None


def is_directed_mention(text: str) -> bool:
    """BF #467: distinguish 'message TO someone' from 'message ABOUT someone'.

    A directed mention starts the message (after optional whitespace) with
    ``@callsign``. Any earlier prose before the @ — even a single word —
    means the @mention is referential (broadcast about the agent), not a
    routing directive.

    Returns True when the message should be DM-routed; False when it
    should be broadcast even though it contains an @callsign.
    """
    if not text:
        return False
    stripped = text.lstrip()
    return bool(re.match(r'@\w+', stripped))


def extract_all_leading_callsign_mentions(text: str) -> tuple[list[str], str]:
    """AD-719: extract leading run of @callsign tokens.

    Walks tokens from the start of the (left-stripped) text, peeling off
    @callsign tokens until the first non-mention token is encountered.
    Returns (callsigns, remaining_message). callsigns are returned in the
    order they appeared and lower-cased to match CallsignRegistry.resolve.
    Returns ([], text) if the message does not start with @.

    Reuses the same word-character primitive as extract_callsign_mention.
    """
    if not text:
        return ([], text)
    callsigns: list[str] = []
    remaining = text.lstrip()
    while True:
        m = re.match(r'@(\w+)\s*', remaining)
        if not m:
            break
        callsigns.append(m.group(1).lower())
        remaining = remaining[m.end():]
    return (callsigns, remaining.strip())
```
REPLACE:
```python
def extract_callsign_mention(
    text: str, known_callsigns: Iterable[str] | None = None,
) -> tuple[str, str] | None:
    """Extract the first @callsign mention from text (BF-009).

    Returns (callsign, remaining_text) or None if no @mention found.
    The remaining_text has the @callsign removed and is stripped.

    BF-1057 (#2142) slice 2a (D3): with ``known_callsigns`` (the callsign registry's callsigns) the mention is read by
    the one grammar, ``probos.callsign_grammar``: ``@O'Brien hi`` gives ``("O'Brien", "hi")`` and ``@Number One hi``
    gives ``("Number One", "hi")``, the name as written. Without them (None or empty) it reads ``@word``, as before.
    """
    match = mention_pattern(known_callsigns).search(text)
    if match:
        callsign = mention_name(match)
        remaining = text[:match.start()] + text[match.end():]
        remaining = re.sub(r'  +', ' ', remaining).strip()
        return (callsign, remaining)
    return None


def is_directed_mention(text: str, known_callsigns: Iterable[str] | None = None) -> bool:
    """BF #467: distinguish 'message TO someone' from 'message ABOUT someone'.

    A directed mention starts the message (after optional whitespace) with
    ``@callsign``. Any earlier prose before the @ — even a single word —
    means the @mention is referential (broadcast about the agent), not a
    routing directive.

    Returns True when the message should be DM-routed; False when it
    should be broadcast even though it contains an @callsign.

    BF-1057 (#2142) slice 2a (D3): ``known_callsigns`` reads the leading mention by the one grammar, as the other two
    parsers do. A callsign the naming ceremony accepts starts with a letter, so for those the answer is the same with
    or without it.
    """
    if not text:
        return False
    stripped = text.lstrip()
    return bool(mention_pattern(known_callsigns).match(stripped))


def extract_all_leading_callsign_mentions(
    text: str, known_callsigns: Iterable[str] | None = None,
) -> tuple[list[str], str]:
    """AD-719: extract leading run of @callsign tokens.

    Walks tokens from the start of the (left-stripped) text, peeling off
    @callsign tokens until the first non-mention token is encountered.
    Returns (callsigns, remaining_message). callsigns are returned in the
    order they appeared and lower-cased to match CallsignRegistry.resolve.
    Returns ([], text) if the message does not start with @.

    Reuses the same word-character primitive as extract_callsign_mention.

    BF-1057 (#2142) slice 2a (D3): with ``known_callsigns`` each token is read by the one grammar, so a known
    multi-word callsign is one token: ``@Tucker @O'Brien hi`` gives ``(["tucker", "o'brien"], "hi")``. The
    vocabulary is read once, before the walk.
    """
    if not text:
        return ([], text)
    leading = mention_pattern(known_callsigns, suffix=r"\s*")
    callsigns: list[str] = []
    remaining = text.lstrip()
    while True:
        m = leading.match(remaining)
        if not m:
            break
        callsigns.append(mention_name(m).lower())
        remaining = remaining[m.end():]
    return (callsigns, remaining.strip())
```

Builder notes for P-CRW-1/2:
- The SEARCH holds main's em dash in `is_directed_mention`'s docstring (`:908`); it is kept in the REPLACE. Every other added character is ASCII.
- `re` stays imported: `:99`, `:191` and `extract_directed_callsign` and later parsers use it.
- Keep `if not text: return ([], text)` before `mention_pattern` in the leading run, and the pattern built before the loop (M23).

### Section 4: `src/probos/routers/chat.py`

**P-CHT-1** (`:115-121`)

SEARCH:
```python
    from probos.crew_profile import (
        extract_all_leading_callsign_mentions,
        extract_callsign_mention,
        is_directed_mention,
    )

    # BF (2026-05-11): Attachment augmentation for callsign-DM paths.
```
REPLACE:
```python
    from probos.crew_profile import (
        extract_all_leading_callsign_mentions,
        extract_callsign_mention,
        is_directed_mention,
    )

    # BF-1057 (#2142) slice 2a (D4-D5): the registry's callsigns, read for this message, so that every parser below
    # reads @O'Brien and @Number One whole; each name is then looked up in this same registry. Read only when the text
    # holds an "@" (every mention begins with one), so a plain message leaves the registry unread, as before.
    known_callsigns = runtime.callsign_registry.all_callsigns().values() if "@" in text else ()

    # BF (2026-05-11): Attachment augmentation for callsign-DM paths.
```

**P-CHT-2** (`:128-130`)

SEARCH:
```python
    # Tier-2 log-and-degrade: failures fall back to original text.
    if req.attachment_ids and is_directed_mention(text):
        _cfg_attach = getattr(runtime.config, "attachments", None)
```
REPLACE:
```python
    # Tier-2 log-and-degrade: failures fall back to original text.
    if req.attachment_ids and is_directed_mention(text, known_callsigns=known_callsigns):
        _cfg_attach = getattr(runtime.config, "attachments", None)
```

**P-CHT-3** (`:155-157`)

SEARCH:
```python
    # callsign edge cases (parse misses).
    if is_directed_mention(text):
        all_callsigns, remaining_message = extract_all_leading_callsign_mentions(text)
```
REPLACE:
```python
    # callsign edge cases (parse misses).
    if is_directed_mention(text, known_callsigns=known_callsigns):
        all_callsigns, remaining_message = extract_all_leading_callsign_mentions(text, known_callsigns=known_callsigns)
```

**P-CHT-4** (`:484-487`)

SEARCH:
```python
    mention = extract_callsign_mention(text)
    if mention and is_directed_mention(text):
        callsign, message_text = mention
        resolved = runtime.callsign_registry.resolve(callsign)
```
REPLACE:
```python
    mention = extract_callsign_mention(text, known_callsigns=known_callsigns)
    if mention and is_directed_mention(text, known_callsigns=known_callsigns):
        callsign, message_text = mention
        resolved = runtime.callsign_registry.resolve(callsign)
```

### Section 5: `src/probos/experience/shell.py`

**P-SHL-1** (`:234-236`)

SEARCH:
```python
            from probos.crew_profile import extract_callsign_mention, is_directed_mention
            mention = extract_callsign_mention(line)
            if mention and is_directed_mention(line):
```
REPLACE:
```python
            from probos.crew_profile import extract_callsign_mention, is_directed_mention
            # BF-1057 (#2142) slice 2a (D4-D5): the callsigns of the registry handle_at_parsed looks the name up in
            known_callsigns = self.runtime.callsign_registry.all_callsigns().values() if "@" in line else ()
            mention = extract_callsign_mention(line, known_callsigns=known_callsigns)
            if mention and is_directed_mention(line, known_callsigns=known_callsigns):
```

**P-SHL-2** (`:247-249`)

SEARCH:
```python
        from probos.crew_profile import extract_callsign_mention as _ecm, is_directed_mention as _idm
        mention = _ecm(line)
        if mention and _idm(line):
```
REPLACE:
```python
        from probos.crew_profile import extract_callsign_mention as _ecm, is_directed_mention as _idm
        # BF-1057 (#2142) slice 2a (D4-D5): as in the session branch above
        known_callsigns = self.runtime.callsign_registry.all_callsigns().values() if "@" in line else ()
        mention = _ecm(line, known_callsigns=known_callsigns)
        if mention and _idm(line, known_callsigns=known_callsigns):
```

### Section 6: `src/probos/experience/commands/session.py`

**P-SES-1** (`:31-33`)

SEARCH:
```python
        from probos.crew_profile import extract_callsign_mention
        mention = extract_callsign_mention(line)
        if not mention:
```
REPLACE:
```python
        from probos.crew_profile import extract_callsign_mention
        # BF-1057 (#2142) slice 2a (D4-D5): the callsigns of the registry handle_at_parsed looks the name up in
        known_callsigns = runtime.callsign_registry.all_callsigns().values() if "@" in line else ()
        mention = extract_callsign_mention(line, known_callsigns=known_callsigns)
        if not mention:
```

### Section 7: `src/probos/channels/base.py`

**P-CHN-1** (`:373-376`)

SEARCH:
```python
        from probos.crew_profile import extract_callsign_mention
        mention = extract_callsign_mention(text)
        if mention:
            callsign, message_text = mention
```
REPLACE:
```python
        from probos.crew_profile import extract_callsign_mention
        # BF-1057 (#2142) slice 2a (D4, D5, D7): read with the callsigns of the registry the name is looked up in below;
        # a mention anywhere in the text, as before
        known_callsigns = self.runtime.callsign_registry.all_callsigns().values() if "@" in text else ()
        mention = extract_callsign_mention(text, known_callsigns=known_callsigns)
        if mention:
            callsign, message_text = mention
```

**P-CHN-2** (`:423-425`)

SEARCH:
```python
        mention = extract_callsign_mention(text)
        resolved = None if mention is None else self.runtime.callsign_registry.resolve(mention[0])
        if mention is None or resolved is None:
```
REPLACE:
```python
        # BF-1057 (#2142) slice 2a (D4, D5, D7): read with the callsigns of the registry the next line looks the name up
        # in; dm.send is still required below
        known_callsigns = self.runtime.callsign_registry.all_callsigns().values() if "@" in text else ()
        mention = extract_callsign_mention(text, known_callsigns=known_callsigns)
        resolved = None if mention is None else self.runtime.callsign_registry.resolve(mention[0])
        if mention is None or resolved is None:
```

### Section 8: `tests/test_bf1057_s2a_captain_entry_points.py` (new file, full) (P-NEW-2)

```python
"""BF-1057 (#2142) slice 2a: the Captain's @O'Brien and @Number One reach that member from the HXI, CLI and channels.

Contract: prompts/bf-1057-slice-2a-captain-entry-points-callsign-grammar.md (D1-D7). The parser cases are pure; G1
compares them with copies of main b5cfc9a7's bodies. The HXI cases post through create_app over
MagicMock(spec=ProbOSRuntime), as tests/test_callsign_routing.py builds it, with a real CallsignRegistry over the
default crew bound to a stand-in whose every pool holds one live agent "<agent_type>-0". The channel cases run the base
class's handle_message. The paired cases reuse BF-903's rig (real identity, visiting-officer and pairing registries and
a real IntentBus) with the Counselor renamed O'Brien through set_callsign. The CLI cases reuse test_session_mode's
shell. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import ast
import re
import sys
from collections.abc import AsyncIterator, Callable
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from rich.console import Console

from probos.api import create_app
from probos.channels.base import (
    _PAIRED_DM_REFUSED,
    ChannelAdapter,
    ChannelConfig,
    ChannelMessage,
)
from probos.crew_profile import (
    CallsignRegistry,
    extract_all_leading_callsign_mentions,
    extract_callsign_mention,
    is_directed_mention,
)
from probos.experience.commands.session import SessionManager
from probos.identity import AgentIdentityRegistry
from probos.runtime import ProbOSRuntime
from probos.types import IntentResult
from probos.visiting_officers import CAP_DM_RECEIVE, REFUSED_CAPABILITY
from probos.ward_room.models import extract_mentions
from tests.test_bf903_channel_and_mcp import CHANNEL, _message, _Rig
from tests.test_bf903_visitor_scope import (
    CREW_SLOT,
    INSTANCE_ID,
    VESSEL_NAME,
    _refusals,
)
from tests.test_session_mode import _make_shell

# The default crew's callsigns (config/standing_orders/crew_profiles/*.yaml), written out so the pure cases do not
# read the profiles on disk (as tests/test_bf1057_registry_aware_mentions.py does).
_CREW = (
    "Rahda", "Number One", "LaForge", "Forge", "Bones", "O'Brien", "Selar", "Troi", "Wesley", "Brahms", "Ogawa",
    "Worf", "Pulaski", "Tucker", "Dax",
)
# The callsigns a one-shot vocabulary names come first, so that a parser reading it twice loses one of them (G5).
_NAMED_FIRST = ("Number One", "O'Brien", "Tucker", "Worf")
# The empty vocabularies D3 reads as none.
_EMPTY: tuple[Callable[[], Any], ...] = (
    lambda: None, list, lambda: iter([]), lambda: (name for name in ()), lambda: ["", ""],
)


def _old_extract(text: str) -> tuple[str, str] | None:
    """extract_callsign_mention at main b5cfc9a7 (crew_profile.py:889-901): the no-vocabulary oracle."""
    match = re.search(r'@(\w+)', text)
    if match:
        callsign = match.group(1)
        remaining = text[:match.start()] + text[match.end():]
        remaining = re.sub(r'  +', ' ', remaining).strip()
        return (callsign, remaining)
    return None


def _old_directed(text: str) -> bool:
    """is_directed_mention at main b5cfc9a7 (crew_profile.py:904-918)."""
    if not text:
        return False
    stripped = text.lstrip()
    return bool(re.match(r'@\w+', stripped))


def _old_leading(text: str) -> tuple[list[str], str]:
    """extract_all_leading_callsign_mentions at main b5cfc9a7 (crew_profile.py:921-942)."""
    if not text:
        return ([], text)
    callsigns: list[str] = []
    remaining = text.lstrip()
    while True:
        m = re.match(r'@(\w+)\s*', remaining)
        if not m:
            break
        callsigns.append(m.group(1).lower())
        remaining = remaining[m.end():]
    return (callsigns, remaining.strip())


@pytest.mark.parametrize("text", [
    "@wesley hello",
    "Hello @wesley how are you?",
    "@O'Brien status of your last task?",
    "@Number One status?",
    "@Tucker @O'Brien hi",
    "@O'Brien @Tucker hi",
    "",
    "@ hello",
    "  @a @b",
    "mail a@b.example",
    "@Tucker's report",
    "no mention here",
])
def test_without_known_callsigns_each_parser_reads_as_before(text: str) -> None:
    """D3: no vocabulary, or an empty one of any form, gives exactly what main's three bodies give."""
    expected = (_old_extract(text), _old_directed(text), _old_leading(text))
    assert (extract_callsign_mention(text), is_directed_mention(text), extract_all_leading_callsign_mentions(text)) == (
        expected
    )
    for vocabulary in _EMPTY:
        got = (
            extract_callsign_mention(text, known_callsigns=vocabulary()),
            is_directed_mention(text, known_callsigns=vocabulary()),
            extract_all_leading_callsign_mentions(text, known_callsigns=vocabulary()),
        )
        assert got == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("@O'Brien status of your last task?", ("O'Brien", "status of your last task?")),  # an apostrophe
    ("@o'brien hi", ("o'brien", "hi")),  # any case, returned as written
    ("@Number One status?", ("Number One", "status?")),  # a space
    ("Hello @O'Brien how are you?", ("O'Brien", "Hello how are you?")),  # prose before; the double space collapsed
    ("@O'Brien", ("O'Brien", "")),  # no message
    ("@Tucker hello", ("Tucker", "hello")),  # a single word
    ("@Tuckerman hi", ("Tuckerman", "hi")),  # a callsign that begins a longer word: @word
    ("@picard hello", ("picard", "hello")),  # a name the registry does not know
    ("@Number Ones are rare", ("Number", "Ones are rare")),  # a word character after the multi-word name
    ("@O'Brien's report", ("O'Brien", "'s report")),  # a possessive
    ("no mention", None),
    ("@ hello", None),
])
def test_the_first_mention_is_read_whole_with_the_name_as_written(
    text: str, expected: tuple[str, str] | None,
) -> None:
    """D3: extract_callsign_mention with the crew's callsigns."""
    assert extract_callsign_mention(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("known", "text", "expected"), [
    (_CREW, "@O'Brien hi", True),
    (_CREW, "   @Number One hi", True),
    (_CREW, "Hello @O'Brien", False),  # BF #467: prose first is not directed
    (_CREW, "", False),
    (_CREW, "@ hi", False),
    ((".Q",), "@.Q report", True),  # a callsign that starts with a non-word character: read only with the vocabulary
    ((), "@.Q report", False),  # premise: without it, not a mention
])
def test_a_directed_mention_is_read_by_the_same_grammar(known: tuple[str, ...], text: str, expected: bool) -> None:
    """D3: is_directed_mention matches the grammar at the start of the left-stripped text."""
    assert is_directed_mention(text, known_callsigns=known) is expected


@pytest.mark.parametrize(("text", "expected"), [
    ("@Tucker @O'Brien hi", (["tucker", "o'brien"], "hi")),
    ("@O'Brien @Tucker hi", (["o'brien", "tucker"], "hi")),
    ("@Number One @Worf status", (["number one", "worf"], "status")),
    ("@Number One", (["number one"], "")),
    ("  @NUMBER ONE   go", (["number one"], "go")),
    ("@O'Brien's report", (["o'brien"], "'s report")),
    ("@Tucker @picard hi", (["tucker", "picard"], "hi")),
    ("Hello @O'Brien", ([], "Hello @O'Brien")),
    ("@Number Ones hi", (["number"], "Ones hi")),
    ("@O'Brien@Tucker hi", (["o'brien", "tucker"], "hi")),
])
def test_the_leading_run_takes_a_known_multi_word_name_as_one_token(
    text: str, expected: tuple[list[str], str],
) -> None:
    """D3: extract_all_leading_callsign_mentions with the crew's callsigns, lower-cased."""
    assert extract_all_leading_callsign_mentions(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("parse", "text", "expected"), [
    (extract_callsign_mention, "@Number One status?", ("Number One", "status?")),
    (is_directed_mention, "   @O'Brien hi", True),
    (
        extract_all_leading_callsign_mentions,
        "@Number One @O'Brien @Tucker hi",
        (["number one", "o'brien", "tucker"], "hi"),
    ),
], ids=["first-mention", "directed", "leading-run"])
def test_a_one_shot_vocabulary_is_read_once_by_each_parser(
    parse: Callable[..., Any], text: str, expected: Any,
) -> None:
    """D3: the vocabulary may be any iterable and is traversed once, so an iterator or a generator reads as the tuple."""
    assert parse(text, known_callsigns=_NAMED_FIRST) == expected
    assert parse(text, known_callsigns=iter(_NAMED_FIRST)) == expected
    assert parse(text, known_callsigns=(name for name in _NAMED_FIRST)) == expected


def test_the_ward_room_and_the_entry_points_read_by_one_grammar() -> None:
    """D1, D2: extract_mentions reads by find_mentions, and the grammar module imports only the standard library."""
    from probos import callsign_grammar

    for text in ("@O'Brien and @Number One", "@Tucker's report", "@captain please", "x @ y"):
        assert extract_mentions(text, known_callsigns=_CREW) == callsign_grammar.find_mentions(text, _CREW)
    tree = ast.parse(Path(callsign_grammar.__file__).read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert imported <= set(sys.stdlib_module_names) | {"__future__"}, imported


class _OnDuty:
    """The one method CallsignRegistry.resolve calls on the agent registry: every pool holds one live agent."""

    def get_by_pool(self, agent_type: str) -> list[SimpleNamespace]:
        return [SimpleNamespace(is_alive=True, id=f"{agent_type}-0")]


def _registry() -> CallsignRegistry:
    registry = CallsignRegistry()
    registry.load_from_profiles()
    registry.bind_registry(_OnDuty())
    for name in ("Tucker", "O'Brien", "Number One"):
        assert registry.resolve(name) is not None, name  # premise: the default crew holds them
    assert registry.resolve("O") is None and registry.resolve("Number") is None  # premise: today's fragments name no one
    return registry


def _aye(*_args: Any, **_kwargs: Any) -> IntentResult:
    return IntentResult(intent_id="bf1057-s2a", agent_id="crew", success=True, result="aye", confidence=0.9)


async def _post(text: str) -> SimpleNamespace:
    """POST /api/chat through the real app and route; what was sent, what went to natural language, the body."""
    rt = MagicMock(spec=ProbOSRuntime)
    rt.callsign_registry = _registry()
    rt.intent_bus = MagicMock()
    rt.intent_bus.send = AsyncMock(side_effect=_aye)
    rt.process_natural_language = AsyncMock(return_value={"final_response": "NL handled"})
    rt.chat_thread_store = None  # read through getattr: no thread seeding or appends
    rt.episodic_memory = None  # read through getattr: no episode writes
    app = create_app(rt)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/chat", json={"message": text})
    assert response.status_code == 200, response.text
    return SimpleNamespace(
        body=response.json(),
        sent=[c.args[0] for c in rt.intent_bus.send.await_args_list],
        nl=[c.args[0] for c in rt.process_natural_language.await_args_list],
    )


@pytest.mark.parametrize(("text", "callsign", "agent_id"), [
    ("@O'Brien status of your last task?", "O'Brien", "operations_officer-0"),
    ("@Number One status of your last task?", "Number One", "architect-0"),
])
async def test_the_captain_dms_a_member_whose_callsign_has_an_apostrophe_or_a_space(
    text: str, callsign: str, agent_id: str,
) -> None:
    """The issue's acceptance at the HXI: one DM to that member's agent, carrying the message only."""
    got = await _post(text)
    assert [(i.intent, i.target_agent_id, i.params["text"]) for i in got.sent] == [
        ("direct_message", agent_id, "status of your last task?"),
    ]
    assert got.nl == []
    assert got.body["response"] == f"{callsign}: aye"


@pytest.mark.parametrize(("text", "mentions"), [
    ("@Tucker @O'Brien hi", ["tucker", "o'brien"]),
    ("@O'Brien @Tucker hi", ["o'brien", "tucker"]),
])
async def test_two_leading_names_fan_out_to_both_members(text: str, mentions: list[str]) -> None:
    """The fan-out reaches both members with "hi"; today the first order stubs O'Brien and the second drops Tucker."""
    got = await _post(text)
    assert got.body["mentions"] == mentions
    assert sorted((i.target_agent_id, i.params["text"]) for i in got.sent) == [
        ("operations_officer-0", "hi"), ("training_officer-0", "hi"),
    ]
    replies = got.body["per_agent_replies"]
    assert sorted((r["callsign"], r["status"], r["text"]) for r in replies) == [
        ("O'Brien", "", "aye"), ("Tucker", "", "aye"),
    ]
    assert got.nl == []


async def test_a_name_after_prose_is_not_a_dm() -> None:
    """BF #467 at the HXI: a mention after prose is about the member, not to them."""
    got = await _post("Hello @O'Brien, status?")
    assert got.sent == []
    assert got.nl == ["Hello @O'Brien, status?"]


@pytest.mark.parametrize(("text", "sent", "nl"), [
    ("@Tucker status?", [("training_officer-0", "status?")], []),
    ("@picard hello", [], ["@picard hello"]),
])
async def test_a_single_word_name_and_an_unknown_name_route_as_before(
    text: str, sent: list[tuple[str, str]], nl: list[str],
) -> None:
    """The control: a single-word callsign is a DM; a name the registry does not know goes to natural language."""
    got = await _post(text)
    assert [(i.target_agent_id, i.params["text"]) for i in got.sent] == sent
    assert got.nl == nl


class _Adapter(ChannelAdapter):
    """No channel_name, so the pairing gate passes (ChannelAdapter._check_pairing); handle_message is the base class's."""

    async def start(self) -> None:
        self._started = True

    async def stop(self) -> None:
        self._started = False

    async def send_response(self, channel_id: str, response: str, **kwargs: Any) -> None:
        return None


def _channel() -> tuple[_Adapter, SimpleNamespace]:
    runtime = SimpleNamespace(
        callsign_registry=_registry(),
        intent_bus=SimpleNamespace(send=AsyncMock(side_effect=_aye)),
        process_natural_language=AsyncMock(return_value={"response": "all systems nominal"}),
    )
    return _Adapter(runtime, ChannelConfig()), runtime


@pytest.mark.parametrize(("text", "callsign", "agent_id", "message"), [
    ("@O'Brien are you free?", "O'Brien", "operations_officer-0", "are you free?"),
    ("Hello @O'Brien are you free?", "O'Brien", "operations_officer-0", "Hello are you free?"),  # anywhere (D7)
    ("@Number One are you free?", "Number One", "architect-0", "are you free?"),
    ("@Tucker are you free?", "Tucker", "training_officer-0", "are you free?"),  # the control
])
async def test_a_channel_message_naming_a_member_reaches_that_member(
    text: str, callsign: str, agent_id: str, message: str,
) -> None:
    """D7: a channel reads a mention anywhere, as for a single-word callsign today, and now reads a multi-word name."""
    adapter, runtime = _channel()
    reply = await adapter.handle_message(ChannelMessage(text=text, channel_id="ch1", user_id="u1"))
    assert reply == f"{callsign}: aye"
    sent = [c.args[0] for c in runtime.intent_bus.send.await_args_list]
    assert [(i.intent, i.target_agent_id, i.params["text"]) for i in sent] == [("direct_message", agent_id, message)]
    runtime.process_natural_language.assert_not_awaited()


async def test_a_channel_message_naming_no_member_takes_the_natural_language_path() -> None:
    adapter, runtime = _channel()
    await adapter.handle_message(ChannelMessage(text="@picard hello", channel_id="ch1", user_id="u1"))
    runtime.intent_bus.send.assert_not_awaited()
    assert [c.args[0] for c in runtime.process_natural_language.await_args_list] == ["@picard hello"]


@pytest.fixture
async def paired(tmp_path: Path) -> AsyncIterator[_Rig]:
    """BF-903's rig, with the on-duty Counselor renamed O'Brien through the naming ceremony's path."""
    identities = AgentIdentityRegistry(data_dir=tmp_path / "identity")
    try:
        await identities.start()
        await identities.start(instance_id=INSTANCE_ID, vessel_name=VESSEL_NAME, version="1")
        rig = _Rig(identities, tmp_path)
        rig.runtime.callsign_registry.set_callsign("counselor", "O'Brien")
        assert rig.runtime.callsign_registry.resolve("O'Brien")["agent_id"] == CREW_SLOT  # premise
        yield rig
    finally:
        await identities.stop()


async def test_a_paired_officer_holding_dm_send_reaches_a_multi_word_name(paired: _Rig) -> None:
    """D7: with dm.send, @O'Brien is delivered once, over the real bus, with the message only."""
    await paired.pair("u-2")
    assert await paired.adapter.handle_message(_message("u-2", "@O'Brien are you free?")) == "O'Brien: aye"
    assert [(i.intent, i.target_agent_id, i.params["text"]) for i in paired.delivered] == [
        ("direct_message", CREW_SLOT, "are you free?"),
    ]
    assert paired.processed == []
    assert _refusals(paired.events) == []


async def test_a_paired_officer_without_dm_send_is_still_refused(paired: _Rig) -> None:
    """D7: the capability is checked for the multi-word name too: refused with the code, nothing delivered."""
    await paired.pair("u-3", [CAP_DM_RECEIVE])
    reply = await paired.adapter.handle_message(_message("u-3", "@O'Brien are you free?"))
    assert reply == _PAIRED_DM_REFUSED.format(reason=REFUSED_CAPABILITY)
    assert paired.delivered == []
    assert [p["surface"] for p in _refusals(paired.events)] == [f"channel.{CHANNEL}.dm"]


async def test_the_shell_enters_and_switches_sessions_by_multi_word_names() -> None:
    """Both shell branches read the registry's callsigns: outside a session and inside one."""
    shell, runtime = _make_shell()
    assert isinstance(runtime.callsign_registry, CallsignRegistry)  # premise: the real registry over the default crew
    out = StringIO()
    shell.console = Console(file=out, width=200)
    await shell.execute_command("@O'Brien report")
    assert shell._session_callsign == "O'Brien"
    assert runtime.intent_bus.send.await_args.args[0].params["text"] == "report"
    await shell.execute_command("@Number One status")
    assert shell._session_callsign == "Number One"
    assert runtime.intent_bus.send.await_args.args[0].params["text"] == "status"
    assert "Unknown crew member" not in out.getvalue()


async def test_handle_at_reads_a_multi_word_name() -> None:
    """SessionManager.handle_at reads the registry's callsigns (it has no caller today; A1)."""
    _shell, runtime = _make_shell()
    out = StringIO()
    session = SessionManager()
    await session.handle_at("@Number One", runtime, Console(file=out, width=200))
    assert session.callsign == "Number One"
    assert "1:1 with Number One" in out.getvalue()
    assert "Unknown crew member" not in out.getvalue()
```

Builder notes for P-NEW-2:
- Keep `from probos import callsign_grammar` inside G6, not at the top: on main the module does not exist, and a top-level import would turn the red-first run into one collection error instead of the counts in acceptance 3.
- If H2 raises on a runtime attribute the probe did not need (the fan-out reads more of the runtime than the single DM), set it on the `_post` runtime to what `tests/test_ad1378_s0_entry_points.py:79-86` sets, and report it; do not loosen an assertion.
- If C3's reply is not `O'Brien: aye`, stop and report: by reading, `_handle_callsign_resolved` (`base.py:471-474`) renders the result as BF-903's P2 sees it (`tests/test_bf903_channel_and_mcp.py:232`, `Counselor: aye`).
- `_EMPTY`'s `["", ""]` leg and G5's `_NAMED_FIRST` order are mutation killers (M6, M8, M14); keep them.

## 7. Mutation table (to execute; not run)

Anchors are on the post-change files. The campaign runs the focused command's files. Each mutant is applied alone. Ids without a file are tests in `tests/test_bf1057_s2a_captain_entry_points.py`; "slice 1 Un" is `tests/test_bf1057_registry_aware_mentions.py`.

| # | Mutant (anchor -> replacement) | Killed by |
|---|---|---|
| M1 | `callsign_grammar.py`: `re.IGNORECASE)` -> `0)` | G2 `@o'brien hi` (`("o", "'brien hi")`); G4 `  @NUMBER ONE   go`; slice 1 U2 |
| M2 | `callsign_grammar.py`: `({alternatives})(?!\w)` -> `({alternatives})` | G2 `@Tuckerman hi` (`("Tucker", "man hi")`), `@Number Ones are rare`; G4 `@Number Ones hi` |
| M3 | `callsign_grammar.py`: `(?!\w)` -> `(?=\s\|$)` | G2 `@O'Brien's report` (`"O"`); G4 `@O'Brien's report`, `@O'Brien@Tucker hi` |
| M4 | `callsign_grammar.py`: `key=lambda name: (-len(name), name.casefold())` -> `key=lambda name: (len(name), name.casefold())` | slice 1 U3 (`_NESTED`); `_CREW` holds no callsign that is a prefix of another (slice 1 A8), so this file cannot |
| M5 | `callsign_grammar.py`: the `names = sorted(...)` line -> `    names = [name for name in known_callsigns or () if name]` | slice 1 U3 |
| M6 | `callsign_grammar.py`: `{name for name in known_callsigns or () if name}` -> `{name for name in known_callsigns or ()}` | G1 `@ hello` with `["", ""]` (the empty alternative matches; `mention_name` raises `StopIteration`); slice 1 U4 case 1 |
| M7 | `callsign_grammar.py`: `re.escape(name)` -> `name` | slice 1 U4 case 2 (`Dr. Crusher`) |
| M8 | `callsign_grammar.py`: delete `    if not names:` and the `return re.compile(r"@(\w+)" + suffix)` under it | G1 `@ hello` with `None` (empty alternation matches) |
| M9 | `callsign_grammar.py`: `return next(group for group in match.groups() if group)` -> `return match.group(1)` | G2 `@Tuckerman hi`, `@picard hello` (`None`); G4 `@Tucker @picard hi` (`AttributeError`); slice 1 U2 `@captain please` |
| M10 | `callsign_grammar.py`: `return re.compile(r"@(\w+)" + suffix)` -> `return WORD_MENTION_PATTERN` | G1 `@Tucker @O'Brien hi`, `  @a @b` (leading run without `\s*`: `(["tucker"], "@O'Brien hi")`); `tests/test_ad719_chat_fanout.py::test_extract_all_leading_callsigns_n_mentions` |
| M11 | `callsign_grammar.py`: `\|(\w+)){suffix}"` -> `\|(\w+))"` | G4 `@Tucker @O'Brien hi` (`(["tucker"], "@O'Brien hi")`); H2 |
| M12 | `callsign_grammar.py`: in `find_mentions`, `.finditer(text)]` -> `.finditer(text)][:1]` | slice 1 U1, U2, U4 and S7 (9 cases); not G6: it compares `extract_mentions` with `find_mentions`, and the mutant cuts both |
| M13 | `callsign_grammar.py`: `({alternatives})(?!\w)` -> `(?>({alternatives}))(?!\w)` | slice 1 U3 `@O'Brien Juniors here` |
| M14 | `callsign_grammar.py`: above `    names = sorted(` insert `    if known_callsigns is not None and not any(known_callsigns):` and `        return re.compile(r"@(\w+)" + suffix)` (the vocabulary traversed twice) | G5 first-mention and leading-run `iter`/generator legs (`any` consumes `Number One`); slice 1 U4 case 3 |
| M15 | `models.py`: `return find_mentions(text, known_callsigns)` -> `return find_mentions(text)` | G6; slice 1 U2-U4, S1, S2, S4, S6-S8 |
| M16 | `crew_profile.py`: `match = mention_pattern(known_callsigns).search(text)` -> `match = mention_pattern().search(text)` | G2 (cases 1-5, 10); H1; C1 O'Brien and Number One; C3; L1; L2 |
| M17 | `crew_profile.py`: `        callsign = mention_name(match)` -> `        callsign = mention_name(match).lower()` | G2 `@O'Brien status...` (`"o'brien"`), `@Number One status?` |
| M18 | `crew_profile.py`: `remaining = re.sub(r'  +', ' ', remaining).strip()` -> `remaining = remaining.strip()` | G2 `Hello @O'Brien how are you?`; G1 `Hello @wesley how are you?`; C1 `Hello @O'Brien`; `tests/test_callsign_routing.py::test_embedded_middle` |
| M19 | `crew_profile.py`: `return bool(mention_pattern(known_callsigns).match(stripped))` -> `return bool(mention_pattern().match(stripped))` | G3 `@.Q report` (`False`) |
| M20 | `crew_profile.py`: M19's anchor -> `return bool(mention_pattern(known_callsigns).search(stripped))` | G3 `Hello @O'Brien`; G1 `Hello @wesley how are you?`; H3; `tests/test_bf467_directed_mention.py` |
| M21 | `crew_profile.py`: `leading = mention_pattern(known_callsigns, suffix=r"\s*")` -> `leading = mention_pattern(suffix=r"\s*")` | G4 (cases 1-6, 10); G5 leading-run; H2 |
| M22 | `crew_profile.py`: `callsigns.append(mention_name(m).lower())` -> `callsigns.append(mention_name(m))` | G4 `@Tucker @O'Brien hi`; G1 `@Tucker @O'Brien hi`; `tests/test_ad719_chat_fanout.py::test_extract_all_leading_callsigns_lowercased` |
| M23 | `crew_profile.py`: move `    leading = mention_pattern(known_callsigns, suffix=r"\s*")` to the first line inside `while True:` (indented) | G5 leading-run `iter` leg (second build reads no vocabulary: `(["number one", "o"], ...)`) |
| M24 | (number unused: the probe "`suffix=r"\s*"` -> `""` plus `.lstrip(" ")`" survives by design, SV6) | -- |
| M25 | `chat.py`: `known_callsigns = runtime.callsign_registry.all_callsigns().values() if "@" in text else ()` -> `known_callsigns = ()` | H1, H2 |
| M26 | `chat.py`: `extract_all_leading_callsign_mentions(text, known_callsigns=known_callsigns)` -> `extract_all_leading_callsign_mentions(text)` | H2 (first order: a stub for `o`; second order: one DM to O'Brien only) |
| M27 | `chat.py`: `    mention = extract_callsign_mention(text, known_callsigns=known_callsigns)` -> `    mention = extract_callsign_mention(text)` | H1 (one leading mention, so the legacy branch reads `"O"`) |
| M28 | `chat.py`: M25's anchor -> `known_callsigns = runtime.callsign_registry.all_callsigns().values()` (no gate) | `tests/test_ad720d_vision_pipethrough.py` (a `SimpleNamespace` runtime with no `callsign_registry` posts plain text: `AttributeError`, HTTP 500); by reading, A2 |
| M29 | `shell.py`: the session-branch `known_callsigns = ...` line -> `            known_callsigns = ()` | L1 second leg (`@Number One status` reads `"Number"`: stays in O'Brien's session, prints "Unknown crew member") |
| M30 | `shell.py`: the outside-session `known_callsigns = ...` line -> `        known_callsigns = ()` | L1 first leg |
| M31 | `session.py`: the `known_callsigns = ...` line -> `        known_callsigns = ()` | L2 |
| M32 | `base.py`: P-CHN-1's `known_callsigns = ...` line -> `        known_callsigns = ()` | C1 O'Brien, `Hello @O'Brien`, Number One |
| M33 | `base.py`: P-CHN-2's `known_callsigns = ...` line -> `        known_callsigns = ()` | C3 (`_PAIRED_NO_CONVERSATION`); C4 |
| M34 | `base.py` (unchanged code; the capability check off): delete the `try:` / `require_session_capability(` ... `return _PAIRED_DM_REFUSED.format(reason=refused.reason)` block in `_handle_paired` | C4 (delivered instead of refused); `tests/test_bf903_channel_and_mcp.py` P3 |
| M35 | `base.py`: P-CHN-1's `        if mention:` -> `        if mention and is_directed_mention(text, known_callsigns=known_callsigns):` with `is_directed_mention` added to the import | C1 `Hello @O'Brien`; `tests/test_callsign_routing.py::test_channel_embedded_callsign` |

**Counts:** 34 mutants to execute (M1-M23, M25-M35); 6 survivors by design (SV1-SV6).

**Survivors by design:**
- SV1: `(?!\w)` -> `\b` after the group: equivalent for every callsign that ends in a word character (all ceremony names, `agent_onboarding.py:711`; all fifteen defaults). Slice 1's SV1.
- SV2: the sort's tie-break: two callsigns of one length both match at one `@` only when equal ignoring case.
- SV3: dropping `known_callsigns` from any caller's `is_directed_mention(...)` (`chat.py` P-CHT-2/3/4, `shell.py` P-SHL-1/2): equivalent for every callsign that starts with a word character (D3). The parser-level difference is pinned by G3 (M19).
- SV4: `_MENTION_PATTERN = WORD_MENTION_PATTERN` -> any equal compiled pattern (`re.compile` may even return the same cached object).
- SV5: comments and docstrings.
- SV6: M24, `\s*` replaced by stripping spaces only: differs only for a tab, newline or other Unicode whitespace between leading names; the HXI input is one line. Not pinned.

**Input matrix:**

| Dimension | Cells and tests |
|---|---|
| Callsign shape | single word: G2, G4, H4, C1 control; apostrophe: G2-G5, H1-H3, C1, C3, C4, L1; space: G2-G5, H1, C1, L1, L2; starts with a non-word character: G3 (M19); prefix of another: slice 1 U3 only (M4, M5, M13) |
| Position | leading: G2-G4, H1, H2, C1, L1; after prose: G2, G3, G4, H3, C1 `Hello @O'Brien` |
| What follows | message, none, possessive, word character, another `@`, extra spaces: G2, G4 |
| Count | one: H1, C1; two, both orders: G4, H2; three: G5 |
| Registry knows it | known: H1, H2, C1; unknown: G2, G4, H4, C2 |
| Vocabulary form | none and every empty form: G1; tuple: G2-G5; one-shot: G5 (M14, M23); the registry's `dict_values`: every seam case |
| Entry point | HXI single DM, fan-out, BF #467, NL: H1-H4; channel unpaired: C1, C2; paired, granted and refused: C3, C4; CLI outside and inside a session: L1; `handle_at`: L2 |

**Cells not covered, each with its reason:**
- N1, the HXI attachment branch (`chat.py:129`) with a multi-word name: needs `config.attachments.enabled`; same vocabulary and parser as `:156`, by reading.
- N2, a multi-word member who is not on duty (`"O'Brien is not currently on duty."`, `:489-494`; fan-out `:230-236`): unchanged code after the lookup.
- N3, `@O'Brien` with no message at the HXI (`:495-500`, `"... Send a message: @O'Brien <message>"`): unchanged code; G2 `@O'Brien` pins the parser's `("O'Brien", "")`.
- N4, the channel adapters' own entry points (`SlackAdapter.receive` and peers) into `handle_message`: unchanged; BF-903's file runs Slack's.
- N5, look-alike characters (U+2019 apostrophe, double spaces): read as before (`@O`), slice 1 blind spot 3.
- N6, the live vessel: not exercised (section 14's live check is optional).

## 8. What This Does NOT Change

- Slice 2b: `extract_directed_callsign` and the other hand-off parsers in `crew_profile.py` (`:945` on), `routers/thread_fanout.py:242` (it keeps calling `extract_all_leading_callsign_mentions` with no vocabulary, so its reading is unchanged, G1), `cognitive/conversation_trust.py`, `cognitive/source_governance.py`, vocatives (`O'Brien, ...` without `@`).
- The channel's anywhere rule (D7) and the HXI and CLI's leading rule (BF #467): each kept as it is.
- `CallsignRegistry` (no method added or changed), `_handle_callsign_resolved`, `handle_at_parsed`, the fan-out's stub texts and statuses, every response shape.
- The Ward Room's behaviour (slice 1); `ward_room/threads.py`, `messages.py`, `service.py` are not touched.
- `SessionManager.handle_at`'s missing caller (A1): named, not deleted; follow-up F3.

## 9. Acceptance Criteria

1. `git diff` of the commit touches under `src/` only the new `callsign_grammar.py` and the blocks P-MOD-1/2, P-CRW-1/2, P-CHT-1-4, P-SHL-1/2, P-SES-1, P-CHN-1/2.
2. The focused command (section 5) passes at `-n 0`, with the 16 new functions (61 collected) present and none skipped, and slice 1's file unchanged and passing (45).
3. Red-first: the new file against the build head with `src/` reverted to main: **56 failed, 5 passed** of 61. G1-G5 (44) fail with `TypeError` (unexpected keyword `known_callsigns`; G1 reaches it after its first, keyword-free assertion). G6 fails with `ImportError` (`probos.callsign_grammar`). H1 (2) fail (no send; one natural-language call). H2 (2) fail (one send and a stub; one natural-language call). C1's O'Brien, `Hello @O'Brien` and Number One cases (3) fail (natural language). C3 and C4 fail (`_PAIRED_NO_CONVERSATION`). L1 and L2 fail (`Unknown crew member: @O` / `@Number`). H3, H4 (2), C1's Tucker case and C2 pass (the same either way). Quote H1's O'Brien failure. Derived by reading, not run.
4. Lint is a delta against main `b5cfc9a7`: `uvx ruff check --no-cache --output-format concise` on the six edited source files reports no diagnostic main does not (compare by rule and message, not line number), and on the two new files reports none. Main's counts by rule on those six files were **not measured here** (the bridge cannot run `uvx`); the orchestrator records them in the PR. Do not add any `# noqa`.
5. Leftovers: `uvx pyflakes` on the six edited files at the base and at the head reports no new unused name; the change makes exactly one name unused, `import re` in `ward_room/models.py` (A5), and P-MOD-1 deletes it. Dead code this change did not create and does not delete: `SessionManager.handle_at` has no caller (A1).
6. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`. Classes touched: `ChannelAdapter` (`base.py:109-474`, 366 lines, 10 direct methods; +6 lines, no method), `SessionManager` (`session.py:15-214`, 200 lines, 6 methods; +2 lines), `ProbOSShell` (`shell.py:51-625`, 575 lines, already a baseline row with triggers `lines, methods`, `architecture-baseline.yaml:707-710`; +4 lines, no method, triggers unchanged). The new module has no class.
7. The mutation table is executed: M1-M23 and M25-M35 killed by the named tests; SV1-SV6 the only survivors.
8. PROGRESS.md and DECISIONS.md carry the entries in section 14, and `scripts/gen_ad_ledger.py --check` passes.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Wanted from the orchestrator (could not run under the bridge):** the ruff counts of acceptance 4 on main; the pyflakes runs of acceptance 5; the red-first of acceptance 3; the architecture check; optionally, D6's cost: `d:/ProbOS/.venv/Scripts/python.exe -m timeit -s "from probos.crew_profile import extract_all_leading_callsign_mentions as f; from probos.crew_profile import CallsignRegistry as R; r=R(); r.load_from_profiles(); k=r.all_callsigns().values()" "f('@Tucker @Number One hi', known_callsigns=k)"` (record the number; no threshold is set).

## 10. Verified Against Codebase (2026-12-13, main `b5cfc9a7`)

```
git log --oneline -3
  b5cfc9a7b Merge pull request #2145 ... bf-1057-registry-aware-mention-matcher
Grep extract_callsign_mention|is_directed_mention|extract_all_leading_callsign_mentions src/probos
  channels/base.py:373-374, :414, :423; crew_profile.py:889, :904, :921; experience/shell.py:234-236, :247;
  experience/commands/session.py:31-32; routers/thread_fanout.py:57, :242; routers/chat.py:116-118, :129, :156-157, :484-485
src/probos/crew_profile.py
  11-22: from __future__ ... import re ... import time / from dataclasses ... / from typing import Any, ClassVar, TYPE_CHECKING
  24-25: if TYPE_CHECKING: from probos.substrate.registry import AgentRegistry
  698-705: class CallsignRegistry; _callsign_to_type (lower-cased keys), _type_to_callsign (display)
  728-733: callsign = data.get("callsign", ""); _callsign_to_type[callsign.lower()]; _type_to_callsign[agent_type] = callsign
  747-770: resolve: agent_type = self._callsign_to_type.get(callsign.lower()) (753); agent_id from get_by_pool live agent
  776-778: all_callsigns() -> dict(self._type_to_callsign)
  790-797: set_callsign pops old.lower(), writes both maps
  889-901 extract_callsign_mention; 895 re.search(r'@(\w+)', text); 899 re.sub(r'  +', ' ', remaining).strip()
  904-918 is_directed_mention; 908 the em dash; 918 re.match(r'@\w+', stripped)
  921-942 extract_all_leading_callsign_mentions; 937 re.match(r'@(\w+)\s*', remaining); 940 .lower()
src/probos/ward_room/models.py
  3-7: from __future__ / import re / from collections.abc import Iterable / from dataclasses import dataclass, field
  192: _MENTION_PATTERN = re.compile(r'@(\w+)'); 195-209 extract_mentions (slice 1 body)
src/probos/routers/chat.py
  44 async def chat; 51 text = req.message.strip(); 115-119 the crew_profile import; 128-130 the attachment gate;
  148-150 text = augmented; 155-157 the fan-out gate; 165 len(all_callsigns) >= 2; 177 getattr chat_thread_store;
  206-208 resolve per callsign; 222-236 stubs; 261-277 intent text=remaining_message, send(raise_on_denial=True);
  399-400 getattr episodic_memory; 475-482 return mentions/per_agent_replies; 484-487 legacy mention; 497 "Send a message";
  614-638 legacy intent text=message_text, response f"{resolved['callsign']}: {_inline_body}"
src/probos/cognitive/agent_mode.py:159-168 agent_modes_enabled / dm_agentic_loop_enabled read config through getattr
src/probos/experience/shell.py
  51 class ProbOSShell; 138-139 self.runtime / self.console; 222-256 execute_command; 234-240 session branch; 247-252 bridge branch;
  424-429 _session_callsign property
src/probos/experience/commands/session.py
  15 class SessionManager; 29-36 handle_at; 38-99 handle_at_parsed; 46-51 "Unknown crew member: @{callsign}"; 92-99 "[1:1 with ..."
src/probos/channels/base.py
  109 class ChannelAdapter; 122 channel_name = ""; 270-272 no pairing_service or no channel_name -> True;
  335-402 handle_message; 364-365 paired -> _handle_paired; 372-379 mention anywhere; 404-439 _handle_paired;
  423-430 refusal before the capability; 431-437 require_session_capability(did, CAP_DM_SEND, surface=f"channel.{...}.dm");
  441-474 _handle_callsign_resolved; 450 "Send a message: @{callsign}"; 474 f"{resolved['callsign']}: {rendered}"
src/probos/runtime.py:496 callsign_registry: CallsignRegistry (class annotation); 765-767 the real registry built and bound
src/probos/types.py:77-86 IntentResult(intent_id, agent_id, success, result, error, confidence, ...)
scripts/check_architecture_principles.py
  80-85 only five packages ranked; 187-188 SRP limits 500 / 15; 542-547 ranked only when parts[1] in layers;
  558-583 srp counts ClassDef direct methods; 588 layer rule skipped for an unranked source
docs/development/architecture-baseline.yaml:707-710 probos.experience.shell::ProbOSShell triggers lines, methods
tests/test_layer_boundaries.py:35-37 FOUNDATION_MODULES includes crew_profile; 145-150 a top-level module is "core"; 169 a top-level target is allowed
C:\Users\seang\AppData\Roaming\uv\python\cpython-3.12-windows-x86_64-none\Lib\re\__init__.py:274-280 _cache LRU, _MAXCACHE 512, _compile
d:/ProbOS/.venv/pyvenv.cfg: version_info = 3.12.13
tests/test_callsign_routing.py:57-91 the HXI harness; 169-194 "Hello @wesley" through a channel is a DM
tests/test_session_mode.py:15-64 _make_shell (real CallsignRegistry over the default crew; one mock agent for every pool)
tests/test_bf903_channel_and_mcp.py:25-35, 63-76 imports and constants (CHANNEL, DM_TEXT); 84-92 identities; 98-193 _Runtime, _Adapter, _Rig, pair; 201 _message; 225-257 P2, P3
tests/test_bf903_visitor_scope.py:42-44 INSTANCE_ID, VESSEL_NAME, CREW_SLOT; 88-89 _refusals
tests/test_ad1378_s0_entry_points.py:77-98 _chat_client (MagicMock runtime; all_callsigns iterates empty); 255-268 handle_at_parsed only
tests/test_ad719_chat_fanout.py:115-117 _single_word_callsigns filters names with a space (O'Brien is kept; picks [0], [1])
tests/conftest.py:488-490 the shared mock runtime: callsign_registry MagicMock(spec=CallsignRegistry), all_callsigns() -> {}
git ls-files --eol: i/lf w/crlf for the six source files, PROGRESS.md, DECISIONS.md
scripts/ad_ceiling.py: CEILING AD-1431, NEXT AD-1432 (not used)
```

## 11. Absence Verified (2026-12-13)

```
A1 CLAIM: SessionManager.handle_at has no caller in src/ or tests/
   RUN:   Grep '\.handle_at\(|handle_at\b[^_]' --glob *.py (whole worktree)
   FOUND: experience/commands/session.py:29 (the definition) only
   HOLDS: yes (handle_at_parsed is what the shell calls)

A2 CLAIM: tests/test_ad720d_vision_pipethrough.py builds a runtime with no callsign_registry and posts plain text
   RUN:   Grep 'callsign_registry|"message":' over that file
   FOUND: ten "message" lines (:118-:275), all without "@"; no callsign_registry; the runtime is SimpleNamespace(...) at :75
   HOLDS: yes; D5's gate keeps them unchanged, and M28 (no gate) breaks them

A3 CLAIM: channels/base.py has no is_directed_mention check
   RUN:   Grep 'is_directed_mention' src/probos (the parser enumeration in section 10)
   FOUND: crew_profile.py, experience/shell.py, routers/chat.py only
   HOLDS: yes

A4 CLAIM: no module named callsign_grammar exists yet
   RUN:   Grep 'callsign_grammar' (whole worktree)
   FOUND: no files
   HOLDS: yes; P-NEW-1 creates it

A5 CLAIM: nothing in ward_room/models.py but slice 1's lines uses re
   RUN:   Grep '\bre\.|Iterable' src/probos/ward_room/models.py
   FOUND: :6 (Iterable import), :192, :207, :208 (all inside P-MOD-2's SEARCH), :195 (Iterable in the signature)
   HOLDS: yes; after P-MOD-2 re is unused and P-MOD-1 deletes the import; Iterable stays

A6 CLAIM: crew_profile.py imports nothing from probos.ward_room
   RUN:   Read crew_profile.py:11-25 (module imports); the parsers and CallsignRegistry add only probos.callsign_grammar
   FOUND: stdlib imports and a TYPE_CHECKING import of probos.substrate.registry
   HOLDS: yes for module scope; function-level imports elsewhere in the file were not enumerated (not needed: the
          new import is module-level and stdlib-only)

A7 CLAIM: docs/ names one of the three parsers in one place only
   RUN:   Grep 'extract_callsign_mention|is_directed_mention|extract_all_leading_callsign_mentions|callsign_grammar' docs/
   FOUND: docs/development/roadmap.md:688 (is_directed_mention, a history row)
   HOLDS: yes; no doc describes the parsers' contract, so none is edited (no roadmap row: tracker rule)

A8 CLAIM: no test file but the four listed imports a changed parser
   RUN:   Grep (count) the three parser names over tests/
   FOUND: test_ad719_chat_fanout.py 9, test_ad951_next_speaker_selection.py 1 (a comment, :144), test_bf467_directed_mention.py 15,
          test_callsign_routing.py 10
   HOLDS: yes
```

## 12. Check again at build time

On main at build time: every SEARCH block occurs exactly once in its file. Re-run A1 (a new `handle_at` caller), A4 (`callsign_grammar` still absent), A8 (a new test importing a parser), and the section 10 parser enumeration (a new caller of the three parsers needs D4's vocabulary decision; `thread_fanout.py:242` stays slice 2b's).

## 13. Prior Art and Blind Spots

**Internal prior work:**
- Slice 1 (`prompts/bf-1057-registry-aware-mention-matcher.md`, D1-D3): **adopted whole** as the grammar; this slice moves it, adds `suffix`, and points more readers at it.
- BF #467 (`is_directed_mention`): **kept**, leading rule unchanged at the HXI and CLI (H3).
- BF-009 (`channels/base.py:372`): **kept**, the channel reads a mention anywhere (D7).
- AD-719 (`extract_all_leading_callsign_mentions`, fan-out): **extended**, multi-word names are tokens; lower-case output kept.
- BF-903 (`_handle_paired`): **kept**, capability order unchanged (C4, M34).

**External prior art:** skipped. This is ProbOS plumbing with its roster at hand; slice 1 recorded the same. `docs/research/reference-projects.md` not consulted (a BF slice, not a design AD).

**Blind spots:**
1. **The channel rule and the HXI rule differ** (D7): `Hello @O'Brien` is a DM through a channel and a broadcast at the HXI. Pre-existing for single-word names; this slice extends it, not creates it. Follow-up F1.
2. **A visiting officer's `dm.send` now reaches every multi-word crew member.** Before, it reached only single-word ones by accident of the regex. The capability is unchanged and still checked (C4); no new authority, the old gap was a parse failure, not a control.
3. **`is_directed_mention`'s vocabulary is inert for real names** (D3, SV3). Kept for one grammar; a reader who removes it changes nothing observable.
4. **Mentions in the HXI fan-out response are lower-case** (`"o'brien"`), as AD-719 returns them for every name; the UI already receives `"tucker"`. Not changed.
5. **Look-alike apostrophes** (U+2019): `@O'Brien` typed with a curly apostrophe still reads `O`. A phone keyboard may produce it in a channel message. Considered, deferred (slice 1 blind spot 3; F2).
6. **`SessionManager.handle_at` has no caller** (A1): changed for consistency and tested directly; deleting it is not this slice's (F3).

## 14. Rollout

**Commits:** one commit with the source blocks and the two new files, then the trackers (or both in one). PROGRESS.md entry directly under `# ProbOS Progress`; DECISIONS.md entry directly under `## Era V — Civilization (Phases 31-36)`, above slice 1's. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check` and commit what the generator writes. Stage explicit paths only. Commit subject form: `#2142 slice 2a: ...` (no AD- or BF- token in the subject).

PROGRESS.md entry:
```
**BF-1057 (2026-12-13), #2142 slice 2a -- the Captain's @O'Brien and @Number One now reach that member from the HXI, the CLI and the channels.**
- **Cause.** The three entry-point parsers in `crew_profile.py` read `@(\w+)`, so `@O'Brien` gave `O` and `@Number One` gave `Number`: the HXI sent such a message to the natural-language path, `@Tucker @O'Brien hi` stubbed O'Brien and sent Tucker `'Brien hi`, the CLI printed "Unknown crew member: @O", and a paired visiting officer holding `dm.send` was refused.
- **Change.** D1-D7 of `prompts/bf-1057-slice-2a-captain-entry-points-callsign-grammar.md`: slice 1's matcher moves to the stdlib-only module `probos/callsign_grammar.py`; the Ward Room's `extract_mentions` and the three parsers read by it; the HXI, CLI and channel callers pass the registry's callsigns for each message that holds an `@`. Without callsigns every parser reads as before.
- **Recorded, not done.** Slice 2b (the hand-off parsers, the group-chat fan-out, vocatives); the channel's mention-anywhere rule against the HXI's leading rule; look-alike apostrophes; `SessionManager.handle_at` has no caller.
- Tests `tests/test_bf1057_s2a_captain_entry_points.py` (16; 61 collected). Contract `prompts/bf-1057-slice-2a-captain-entry-points-callsign-grammar.md`.
- **The Captain sees.** After the next restart, `@O'Brien ...` or `@Number One ...` in the HXI, the CLI or a channel goes to that member; `@Tucker @O'Brien hi` reaches both; `Hello @O'Brien` in the HXI is still a broadcast; single-word names and unknown names route as before.
```

DECISIONS.md entry:
```
### BF-1057 slice 2a -- one @mention grammar for the Ward Room and the Captain's entry points (2026-12-13, #2142)

- **The rule.** D1-D3 of `prompts/bf-1057-slice-2a-captain-entry-points-callsign-grammar.md`: the grammar (the registry's callsigns first, longest first, ignoring case, bounded by a non-word character or the end; else `@word`) lives in the stdlib-only module `probos/callsign_grammar.py`, which `ward_room` and `crew_profile` both import and neither imports the other; the three entry-point parsers take an optional vocabulary and read as before without one.
- **The callers.** D4-D7: each passes the callsigns of the registry it then looks the name up in, read for each message that holds an `@`; the channel keeps reading a mention anywhere, the HXI and CLI keep the leading rule, and a paired visiting officer still needs `dm.send`.
- **Rejected.** A second matcher in `crew_profile.py` (two grammars drift); the matcher as a `CallsignRegistry` method (the Ward Room would import the registry's module for a pure function); a compose-time id token (a protocol change); an own pattern cache (`re` caches by pattern text).
```

**The PR:** its own. Title: `#2142 slice 2a: the Captain's @O'Brien and @Number One reach that member from the HXI, the CLI and the channels`. Body: `Refs #2142` (slice 2b remains), "What the PR proves", the focused result, the red-first counts, the ruff and pyflakes deltas, the mutation campaign record and the gate receipt. The body and commit text avoid the words the public-text scan rejects.

**What the PR proves:** through the real app and route with the real registry over the default crew, `@O'Brien ...` and `@Number One ...` are one DM to that member's agent with the message only (H1); two leading names fan out to both, in either order, with no stub (H2); a name after prose is not a DM (H3); a single-word name and an unknown name route as before (H4); through the base channel adapter, a mention of a multi-word name reaches that member, before or after prose, and an unknown name takes the natural-language path (C1, C2); a paired visiting officer with `dm.send` reaches O'Brien over the real bus, and one without it is refused with a refusal event (C3, C4); the CLI enters and switches sessions by multi-word names (L1, L2); without a vocabulary every parser equals main's body on twelve texts and five empty forms (G1); the grammar cells in section 7. **What it does not prove:** anything on the running vessel; the attachment branch (N1); not-on-duty and no-message replies for a multi-word name (N2, N3); the platform adapters' own receive paths (N4); look-alike characters (N5); slice 2b's paths.

**Live check (optional; not verified here):** after a restart, in the HXI type `@O'Brien status of your last task?`. Oracle: the reply is headed `O'Brien:` and the Ward Room is silent. A natural-language answer from the Ship's Computer fails; record it on #2142 with the time. No reply at all is inconclusive (O'Brien off duty reads `O'Brien is not currently on duty.`, which is itself a pass of the parsing).

**What this contract must not claim about the vessel:** any count of messages routed; anything about `%LOCALAPPDATA%\ProbOS\data`, which was not read.

## 15. Follow-ups (not filed)

- F1: decide whether the channel adapter adopts BF #467's leading rule, so `Hello @Name` means the same at every entry point.
- F2: normalise look-alike apostrophes (U+2019) at the grammar, after a probe of real channel text shows them.
- F3: delete `SessionManager.handle_at` or give it its caller.
- F4: slice 2b imports `probos.callsign_grammar` for the hand-off parsers, `thread_fanout.py:242`, `conversation_trust.py`, `source_governance.py` and vocatives.

## Revision (2026-12-13, build time, by the orchestrator: corrections before the build; no design change)

Measured by the orchestrator on 2026-12-13 against main `b5cfc9a7` (the draft's base). Slice 2b of the same issue is built on top of this slice and gated with it as one batch; it touches no file of this slice that its own blocks do not name.

1. **Ruff (Acceptance 4; P-NEW-2).** `uvx ruff check --no-cache --output-format concise` on the six edited source files reports 61 diagnostics at main and 61 at the draft's head, the same rules at the same counts (B008 10, B023 1, BLE001 12, F401 2, G201 3, I001 14, RUF012 1, SIM102 2, TRY004 4, UP035 1, UP037 10, UP041 1); `callsign_grammar.py` reports 0. The draft's new test file reported 2, which Acceptance 4 forbids: I001 (the `probos.channels.base` and `tests.test_bf903_visitor_scope` imports are longer than the line limit) and PIE807 (`lambda: []`). P-NEW-2 is corrected: both imports are wrapped one name to a line, and `list` stands for `lambda: []` (the same empty vocabulary, a factory that returns `[]`). The oracle's emit differs from the draft's in this one file only (417 lines); with the change the new test file reports 0 under ruff and under pyflakes.
2. **Pyflakes (Acceptance 5).** 3 findings at main and 3 at the head, the same three unused names (`dataclasses.field` in `channels/base.py`, `typing.Any` in `experience/commands/session.py`, `extract_text` in `routers/chat.py`); `ward_room/models.py` loses `import re`, as the contract says, and reports none.
3. **Architecture (Acceptance 6).** `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` on the head, and the store registry check passes.
4. **Red-first (Acceptance 3).** The new file against main's `src/` (a scratch checkout): 56 failed, 5 passed, as the contract derived.
5. **D6's cost.** `extract_all_leading_callsign_mentions('@Tucker @Number One hi', known_callsigns=<the 15 default callsigns>)` takes 10.2 microseconds a call, against 2.07 microseconds with no vocabulary (`timeit`, 20,000 loops, best of 5).
6. **The wire-shape contract test.** The repository's pre-commit hook runs `tests/test_ad734_wire_shape_contract.py` when `routers/chat.py` is staged; against the head's `src/` it passes (3 passed).
7. **Red-first (Acceptance 3), run.** The new file against main's `src/` (a scratch checkout of main with the file copied in): 56 failed, 5 passed of 61, the counts the contract derived. H1's O'Brien case fails with `assert [] == [('direct_message', 'operations_officer-0', 'status of your last task?')]`: through the real route and the real registry main sends nothing for `@O'Brien status of your last task?`.
8. **The focused command (section 5)**, 18 files, `-n 0`, on a scratch checkout holding the emit: 498 passed in 279.6 s.
9. **The mutation campaign (Acceptance 7), run** on a scratch checkout holding the emit, with the files that hold each mutant's named killers (the new file, slice 1's file, `tests/test_ad719_chat_fanout.py`, `tests/test_callsign_routing.py`, `tests/test_bf467_directed_mention.py`, `tests/test_ad720d_vision_pipethrough.py`, `tests/test_bf903_channel_and_mcp.py`); the unmutated control of the seven files: 179 passed. M1-M23 and M25-M35 (34 mutants) are all killed. One table row is corrected: M12 (`find_mentions` cut to its first mention) names G6 as a second killer, and G6 does not fail, because it compares `extract_mentions` with `find_mentions` and the mutant cuts both; M12 is killed by slice 1's U1, U2, U4 and S7 (9 cases), which the row now names.

**Unchanged:** D1-D7, every `src/` block, the other blocks of section 6, the tests' cases and counts (16 functions, 61 collected), the focused command, the mutation table apart from M12's row and the acceptance criteria apart from the numbers above.
