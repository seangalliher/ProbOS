# BF-1073: the agent-written CHALLENGE tag and the backlink scan read a multi-word or apostrophe callsign, and the two mention patterns share one name order (#2143 F12, F8)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15

**Number:** BF-1073 (allocated on #2143, comment 7722303623, wave 3 slice B; BF-1072 = slice A, BF-1074 = slice C). `prompts/bf-107*` on this tree holds only bf-1070 and bf-1071, and `git log --all -i --grep=BF-1073` is empty (section 11).

**Base:** `27469815374b` (main `20005080a7e6` plus wave 1, BF-1065 to BF-1067, and wave 2, BF-1069 to BF-1071). All line numbers below are of this tree. Siblings drafted in parallel on the same base: BF-1072 edits `ward_room_router.py` in `_route_to_agents` and `find_targets` (from `:968`); this slice's only router hunk is `:872-874` inside `_extract_recreation_commands` and it touches no import line of that file. BF-1074 touches none of this slice's files.

**Status:** ready to build. **Dependencies:** waves 1 and 2 merged (`proactive.py` changed in wave 2). **Estimated tests:** new file `tests/test_bf1073_challenge_tag_and_backlinks.py` 12 functions / 26 cases; `tests/test_ad562_backlinks.py` 13 functions / 13 cases -> 14 / 15 (one new parametrized function); `tests/test_recreation_channels.py` 26 functions unchanged in number, 11 functions edited to read the shared pattern instead of a copy.

**Design decided** in the Architect's wave 3 consult (2026-12-15 03:13Z, #2143 comment 7722303623): one public `CHALLENGE_TAG_PATTERN` replacing all six copies, no registry; a `lead=` keyword on `mention_pattern` for the backlink scan, which is passed the `valid_callsigns` it already receives; one private `_ordered_names()`. Inside the delegated envelope; nothing needs the Captain.

## 1. Problem

**F12, the CHALLENGE tag.** Agents are taught `[CHALLENGE @callsign tictactoe]` (`config/standing_orders/ship.md:144` and `:217`, `config/manuals/recreation.md:25`, `cognitive_agent.py:4355`). Six regexes read it, each with a one-word name `@(\w+)`:

| Site | Line | Reached from |
|---|---|---|
| `ward_room_router.py` `_extract_recreation_commands` | `:873` (read and strip, `:874`, `:924`) | `extract_recreation_commands` `:247-251` <- `ward_room_pipeline.py:333` |
| `proactive.py` `_extract_and_execute_actions` | `:3751` (read and strip, `:3752`, `:3813`) | `:1629`, `:3077` |
| `proactive.py` `_extract_commands_from_reply` | `:4360` (read and strip, `:4361`, `:4422`) | `:4256` |
| `cognitive/dm_sanity_gate.py` `_CHALLENGE_RE` | `:37` (read in `extract_challenge` `:228`) | `dm/reply_pipeline.py:265` (`_withhold_challenge`) and `:748` (step 2) |
| `cognitive/dm_sanity_gate.py` `_CHALLENGE_STRIP_RE` | `:38` (strip in `strip_challenge` `:241`) | `reply_pipeline.py:267`, `:805` |
| `cognitive/dm/reply_pipeline.py` step 2 fallback strip | `:807` | dead: the `else` runs only when `sanity_gate is None`, and then `challenge_parsed` is `None` (`:747-752`), so the branch is never entered |

Run as written, `[CHALLENGE @Number One tictactoe]` and `[CHALLENGE @O'Brien tictactoe]` match nothing (`@(\w+)` stops at the space or the apostrophe and the next token is not `]`). No game starts and the raw tag stays in the text the router posts, the proactive loop posts and the DM reply shows. Of the 15 shipped callsigns (`config/standing_orders/crew_profiles/*.yaml:2`, `_default.yaml` empty) only `"Number One"` (`architect.yaml:2`) and `"O'Brien"` (`operations_officer.yaml:2`) hold a space or an apostrophe. A self-chosen name cannot (`naming.enabled: true`, `config/system.yaml:875`; the rule `^[A-Z][a-zA-Z0-9_-]{1,31}$`, `naming.py:31`), though it may hold a hyphen, which `@(\w+)` also stops at.

**F12, the backlink scan.** `knowledge/backlinks.py:20` `_CALLSIGN_RE = (?<![A-Za-z0-9_])@([A-Za-z][A-Za-z0-9_-]{1,31})`, read at `:63`, takes `@Number One` as `number` and `@O'Brien` as nothing (the second character `'` is outside the class), so the Knowledge Browser draws no backlink for either name. `extract_references` already receives `valid_callsigns` (`:50`); `KnowledgeBrowserService.get_index` builds it from the notes' authors, lower-cased (`:297-303`), and a notebook's author is the callsign it was written under (`records_store.py:1056`, `author=callsign`).

**F8.** `callsign_grammar.py:31` and `:61` are the same line: `sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))`.

## 2. Solution

1. `callsign_grammar.py` gains `CHALLENGE_TAG_PATTERN = re.compile(r"\[CHALLENGE\s+@([^\[\]\r\n]{1,64}?)\s+(\w+)\]")`: group 1, the name, is the bracket text before the last word, 1 to 64 characters with no bracket and no line break (the character rule of the DM tag, `proactive.py:120` `_DM_OPEN_TAG`); group 2 is the game. The name is lazy so it never keeps a trailing space. Case-sensitive and `@` required, as the tag is taught. The six sites read it: four by name (`challenge_pattern = ...` stays the local name in the router and the proactive loop, so their `re.finditer`/`re.sub` calls are untouched; `re` accepts a compiled pattern with no flags), the DM gate's two by the constant.
2. `mention_pattern` gains `lead: str = ""`, placed before the `@` in both branches (as `address_pattern` already has). With `lead=""` the pattern text is byte-identical to today's.
3. `extract_references` builds `mention_pattern(valid_callsigns, lead=_CALLSIGN_LEAD)` inside its `try` and reads each name with `mention_name(...).lower()`. `_CALLSIGN_LEAD = r"(?<!(?-i:[A-Za-z0-9_]))"` keeps AD-562's rule (no ASCII letter, digit or underscore before the `@`); the scoped `(?-i:)` is needed because the grammar compiles with `re.IGNORECASE`, under which `[A-Za-z]` also matches four non-ASCII letters (U+0130, U+0131, U+017F, U+212A; Python `re` documentation, IGNORECASE).
4. `_ordered_names(known_callsigns)` returns the ordered list; `mention_pattern` and `address_pattern` each call it once, so each still traverses its input once.

**Rejected (one line each):** passing the registry's callsigns to every tag reader (the DM sanity gate has no runtime, and the bracket rule needs none); restricting the tag syntax (it would change the instructions agents are taught); stripping a leading space after `@` in the tag (a parser change at four sites beyond the decided pattern; follow-up F3); deleting the dead branch at `reply_pipeline.py:807` (the decision replaces all six copies; deletion is follow-up F6).

## 3. Decisions (this contract's own)

- **D1. A name that ends in the tag's last word.** `[CHALLENGE @Number One]` (no game word) reads `("Number", "One")`; the registry knows no `Number`, so every reader skips the challenge and strips the tag, as it strips any tag whose name the registry does not know today. Pinned (N1 `no-game-word`).
- **D2. A name with extra words.** `[CHALLENGE @Worf to a game of chess]` reads name `"Worf to a game of"`; the registry does not know it, so it is skipped and stripped. Today that text matches nothing and stays as raw text. Accepted: it agrees with how an unknown one-word name is already handled; stated in the PROGRESS entry.
- **D3. A bracket or a line break** ends no name: such a tag matches nothing (N3). No callsign can hold either (`naming.py:31`; the 15 shipped ones do not).
- **D4. Backlinks and the hyphen.** Under the grammar, `@forge-notes` with `forge` a valid callsign reads `forge`, as `@Tucker's` reads Tucker; when `forge-notes` is itself a callsign, the longer name wins. Today the first reads nothing. Pinned in `test_ad562_backlinks.py`.
- **D5. The `[ASSIGN]` and `[HANDOFF]` tags are out of this slice** (`proactive.py:3880` and `:3972` on this tree): no instruction teaches them (section 11), and widening their parse would send an event B1 shows is dropped. They go with B1.

## 4. Consumers (by enumeration; section 11 has the commands)

**Changed symbols:** `CHALLENGE_TAG_PATTERN` (new public), `mention_pattern` (new keyword, a shared internal signature), `_ordered_names` (new private), `backlinks._CALLSIGN_RE` (removed, replaced by `_CALLSIGN_LEAD`), `dm_sanity_gate._CHALLENGE_RE` and `_CHALLENGE_STRIP_RE` (removed), the four `challenge_pattern` locals.

| Consumer | Why it is a consumer | Effect |
|---|---|---|
| `tests/test_recreation_channels.py` | re-declares the old regex 11 times (`:26,34,41,77,86,100,119,190,222,229,258`; the plan said 13, the enumeration finds 11) and tests the copy; class `TestBF123WardRoomRouterExtraction` (`:270-388`) runs the real router reader | edited to read the constant (section 6); single-word cases read the same groups under the new pattern |
| `tests/test_ad724_dm_sanity_gate.py` | `extract_challenge` `:48-54`, orphan check `:109-114`, `process` `:129-130` | unchanged; `("ezri", "tictactoe")` reads the same |
| `tests/test_ad562_backlinks.py` | `extract_references` / `build_backlink_index` cases; email skip `:53-61` | one new function (D4); the email case still skipped (`o` before `@`) |
| `tests/test_ad562_records_graph_endpoint.py`, `tests/test_ad562_records_timeline_endpoint.py`, `tests/test_bf940_s3_route_serialisation.py` | build `KnowledgeBrowserService.get_index`, so `extract_references` runs (`"ping @data"` at graph `:45`) | unchanged behaviour for one-word names |
| `tests/test_bf1057_registry_aware_mentions.py`, `tests/test_bf1057_s2a_captain_entry_points.py` (one-shot vocabulary `:196-202`, stdlib-only AST check of `callsign_grammar.py` `:205-214`), `tests/test_bf1057_s2b_handoff_parsers.py` (pattern-text pins `:171-173`, one-shot `:159-163`) | the grammar's own tests; F8 must keep the order, the single traversal, the empty-name filter and the pattern text | unchanged; the module still imports only `re` and `collections.abc` |
| `tests/test_bf467_directed_mention.py`, `test_bf619_handoff_callsign.py`, `test_bf635_handoff_window.py`, `test_callsign_routing.py`, `test_ad951_next_speaker_selection.py`, `test_ad719_chat_fanout.py`, `test_ward_room_agents.py`, `test_bf212_game_move_notification.py` | call `extract_callsign_mention`, `is_directed_mention`, `extract_all_leading_callsign_mentions`, `extract_directed_callsign`, `extract_handoff_callsign` or `extract_mentions`, which build `mention_pattern`/`address_pattern` (`crew_profile.py:904,931,953,997,1001,1061,1068`; `ward_room/models.py:205`) | unchanged (F8 is order-preserving; no caller passes `lead`) |
| `tests/test_ad1156_plan_mode_containment.py:272,421`, `test_ad1156_plan_mode_reply_tags.py:86`, `test_ad1156_plan_mode_side_effects.py:776` | feed `[CHALLENGE @Worf chess]` to step 2 and `_withhold_challenge` | unchanged; `test_ad1156_plan_mode_reply_tags.py:436-462` walks `reply_pipeline`'s AST for the attributes `plan_mode_gate` and `plan_mode_shown` only; `.sub` on the constant adds neither |
| `tests/test_bf934_s2_secondary_gates.py:359-374` | `[CHALLENGE @Worf tictactoe]` inside a `[REPLY]`, through `_think_for_agent` (-> `_extract_commands_from_reply`) and the pipeline (-> the router reader) | unchanged |
| `tests/test_ad869_mesh_read_inline.py:465-472` | reads `reply_pipeline.py` and `dm_sanity_gate.py` as text for `import httpx`/`import requests` | unaffected |
| `tests/test_bf874_dm_callsign_and_fail_closed.py:568-582` | AST census of `_strip_bracket_markers` / `withhold_dm_blocks` calls in `proactive.py` | unaffected (no such call added) |
| `tests/test_ad631_skill_effectiveness.py:274-280`, `test_bf164_stale_unread_dm.py:72,86`, `test_bf925_event_log_window.py:24`, `test_combo_a_ad576b_retry.py:19`, `test_ad1025b_path_anchoring.py:65` | read `proactive.py` as text for other markers | unaffected (searched strings untouched) |
| `tests/fixtures/ad1152_agentic_off_golden.json:760` | a golden prompt that holds the taught tag text | unaffected (no instruction changes) |
| `src`: `crew_profile.py` (4 calls of `mention_pattern`), `cognitive/source_governance.py:713`, `callsign_grammar.find_mentions` `:45` | callers of `mention_pattern` | none passes `lead`; with `lead=""` the pattern text is identical |
| `src`: `routers/thread_fanout.py:255` (`find_mentions`) | grammar consumer | unchanged |

**Shared contracts:** `mention_pattern`'s signature gains a keyword with a default (every caller above unaffected). The Knowledge Browser's `/api/records/backlinks/{path}` and `/api/records/graph` payloads keep their shape; their `references[].target` can now hold a multi-word or apostrophe callsign, lower-cased (`"number one"`, `"o'brien"`). No event, persisted schema, config field or store changes.

## 5. Tests

**New file** `tests/test_bf1073_challenge_tag_and_backlinks.py` (12 functions, 26 cases). Premises, each checked by reading the code it drives:

- P1. `CallsignRegistry().load_from_profiles()` with no argument reads `config/standing_orders/crew_profiles` of the checkout (`crew_profile.py:712-716`), skips `_default.yaml` (`:723`), and `resolve` looks up `callsign.lower()` with no stripping (`:756`); `resolve` returns a dict (truthy) even with no agent registry bound (`:760-773`), so the readers proceed.
- P2. The router reader needs from the runtime only `recreation_service`, and from itself `_trust_network.get_score`, `_config.communications.recreation_min_rank`, `_callsign_registry`, `_ward_room.get_channel_by_name` and `create_thread` (`ward_room_router.py:848-924`); a trust of 0.5 passes the ensign gate (`test_recreation_channels.py:317` builds it the same way).
- P3. `ProactiveCognitiveLoop(interval=60)` constructs with no runtime (`proactive.py:769-775`; `test_ad1077_group_chat_coaching.py:30`); `_extract_commands_from_reply` reads `rt.recreation_service`, `rt.callsign_registry`, `rt.ward_room.list_channels`/`create_thread` and `agent.working_memory` (`:4352-4447`).
- P4. `KnowledgeBrowserService` reads only `list_entries()` and `read_entry(path, reader_id="captain")` of its store (`backlinks.py:260-286`); `get_backlinks` returns references in extraction order (wikilinks, then callsigns in text order, deduplicated by `(kind, target)`, `:79-88`).

| ID | Function (cases) | Base red, and what it fails with | Head |
|---|---|---|---|
| N1 | `test_the_tag_reads_the_name_before_the_last_word` (7: space, apostrophe, one-word, hyphen, two-spaces, 64-characters, no-game-word) | 7 red: `AttributeError: module 'probos.callsign_grammar' has no attribute 'CHALLENGE_TAG_PATTERN'` | green |
| N2 | `test_the_shipped_callsigns_with_a_space_or_an_apostrophe_are_these_two` (1) | green (premise control) | green |
| N3 | `test_a_bracket_a_line_break_or_a_long_name_reads_no_tag` (6: bracket, line-break, 65-characters, game-not-a-word, no-at-sign, lower-case-tag) | 6 red: the same `AttributeError` | green |
| N4 | `test_the_tag_pattern_is_written_once_in_src` (1) | red: `assert ['cognitive/dm/reply_pipeline.py', 'cognitive/dm_sanity_gate.py', 'proactive.py', 'ward_room_router.py'] == ['callsign_grammar.py']` | green |
| N5 | `test_the_ward_room_router_starts_the_game_for_a_shipped_name` (2: architect, operations_officer) | 2 red: `AssertionError: Expected 'mock' to be awaited once. Awaited 0 times.` | green |
| N6 | `test_a_reply_body_challenge_starts_the_game_for_a_shipped_name` (2) | 2 red: `assert [] == [{'action': 'challenge', ...}]` | green |
| N7 | `test_the_dm_gate_reads_and_withholds_a_challenge_to_a_shipped_name` (2) | 2 red: `assert None == ('Number One', 'tictactoe')` (and `("O'Brien", ...)`) | green |
| N8 | `test_the_knowledge_browser_links_a_note_to_number_one_and_obrien` (1) | red: `assert [] == [('callsign', 'number one', '@Number One'), ('callsign', "o'brien", "@O'Brien")]` | green |
| N9 | `test_a_mention_inside_a_word_is_none_and_a_name_in_another_case_reads_whole` (1) | red: `assert [] == [('number one', '@number one')]` | green |
| N10 | `test_both_patterns_try_the_longer_of_two_overlapping_names_first` (1) | green (F8 control: order and one-shot input) | green |
| N11 | `test_mention_pattern_puts_the_lead_before_the_at_sign` (1) | red: `TypeError: mention_pattern() got an unexpected keyword argument 'lead'` | green |
| N12 | `test_the_backlink_lead_stays_ascii_under_the_grammars_ignorecase` (1) | red: `assert [] == ["o'brien"]` (the old name class stops at `'`) | green |

**Edited existing tests.** `tests/test_ad562_backlinks.py`: new `test_extract_references_reads_a_known_callsign_before_a_hyphen` (2 cases): base `callsign-then-hyphen` red (`assert [] == ['forge']`: the old scan reads `forge-notes`, not valid), `longer-name-first` green. `tests/test_recreation_channels.py`: 11 functions read `CHALLENGE_TAG_PATTERN`; on the base `src` the file fails to collect (`ImportError: cannot import name 'CHALLENGE_TAG_PATTERN' from 'probos.callsign_grammar'`); at the head all 26 pass (every case there is a one-word name, which reads the same groups).

**Red-first count** (section 6's test edits on the base `src`): new file 26 cases, 24 red, 2 green (N2, N10); `test_ad562_backlinks.py` 15 cases, 1 red, 14 green; `test_recreation_channels.py` 1 collection error (26 cases not run).

**Proves:** the shared pattern reads the two shipped names, a hyphen name and the edge cases of section 3; the router reader, the proactive reply reader and the DM gate start the game (or read and withhold the tag) for both shipped names through a real registry; the tag regex exists in `src` only in `callsign_grammar.py`; the Knowledge Browser links notes for both names; the backlink lead keeps its ASCII rule; F8 keeps the order and the single traversal. **Does not prove:** the proactive top-level reader at `proactive.py:3751` by execution (only the N4 census covers it; it sits in a 500-line function whose other sections need a full world, and its parse and strip lines are the same two calls as the reply reader's, which N6 runs); the dead branch at `reply_pipeline.py:807` (census only); how often an agent writes the tag for these two names; a typographic apostrophe (F2).

## 6. Implementation

Six source files, two edited test files, one new test file. Each SEARCH occurs exactly once in its file on base `27469815374b`.

### Section 1: `src/probos/callsign_grammar.py`

**P-CG-1** (`:9-11`, module docstring)

SEARCH:
```
The Ward Room's ``extract_mentions`` (slice 1) and the Captain's entry-point parsers in ``crew_profile`` (slice 2a)
read mentions here. Standard library only, so that ``crew_profile`` and ``ward_room`` both import it and neither
imports the other.
```
REPLACE:
```
The Ward Room's ``extract_mentions`` (slice 1), the Captain's entry-point parsers in ``crew_profile`` (slice 2a) and
the Knowledge Browser's backlink scan (BF-1073) read mentions here, and every reader of the agent-written
``[CHALLENGE @name game]`` tag reads it by :data:`CHALLENGE_TAG_PATTERN`. Standard library only, so that
``crew_profile`` and ``ward_room`` both import it and neither imports the other.
```

**P-CG-2** (`:19-35`, the tag pattern, the shared order, `mention_pattern`'s `lead`)

SEARCH:
```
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
```
REPLACE:
```
#: ``@word``: the reading with no callsigns. ``probos.ward_room.models._MENTION_PATTERN`` is this pattern.
WORD_MENTION_PATTERN: re.Pattern[str] = re.compile(r"@(\w+)")

#: BF-1073 (#2143 F12): the agent-written ``[CHALLENGE @name game]`` tag. The name (group 1) is the bracket text
#: before the last word, 1 to 64 characters with no bracket and no line break (the character rule of the DM tag,
#: ``probos.proactive._DM_OPEN_TAG``); the game (group 2) is that last word. ``[CHALLENGE @Number One tictactoe]``
#: gives ``("Number One", "tictactoe")`` with no callsign list; each reader looks the name up itself. The Ward Room
#: router, the proactive loop's two readers, the DM sanity gate (read and strip) and the DM pipeline's fallback strip
#: use this pattern.
CHALLENGE_TAG_PATTERN: re.Pattern[str] = re.compile(r"\[CHALLENGE\s+@([^\[\]\r\n]{1,64}?)\s+(\w+)\]")


def _ordered_names(known_callsigns: Iterable[str] | None) -> list[str]:
    """The non-empty callsigns, each once, longest first, then by case-folded name (BF-1073, #2143 F8).

    :func:`mention_pattern` and :func:`address_pattern` both try callsigns in this order, so a longer name is tried
    before a name it starts with. ``known_callsigns`` is traversed exactly once.
    """
    return sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))


def mention_pattern(
    known_callsigns: Iterable[str] | None = None, *, lead: str = "", suffix: str = "",
) -> re.Pattern[str]:
    """The pattern of one @mention, after ``lead`` and followed by ``suffix`` (regular expressions with no group;
    default nothing; ``lead`` is BF-1073's).

    With no non-empty callsign in ``known_callsigns`` (None, empty, or only empty strings) it is the lead, the
    ``@word`` pattern and the suffix, with one group. Otherwise the callsigns are tried first, as the module docstring
    says, ignoring case (the flag covers ``lead`` and ``suffix`` too), with two groups (the callsign, the word).
    ``known_callsigns`` is traversed exactly once, so a one-shot iterator is read whole; build the pattern once per
    text and reuse it.
    """
    names = _ordered_names(known_callsigns)
    if not names:
        return re.compile(lead + r"@(\w+)" + suffix)
    alternatives = "|".join(re.escape(name) for name in names)
    return re.compile(rf"{lead}@(?:({alternatives})(?!\w)|(\w+)){suffix}", re.IGNORECASE)
```

**P-CG-3** (`:61-62`, `address_pattern` reads the shared order)

SEARCH:
```
    names = sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))
    word = r"@?(\w+)" if at else r"(\w+)"
```
REPLACE:
```
    names = _ordered_names(known_callsigns)
    word = r"@?(\w+)" if at else r"(\w+)"
```

### Section 2: `src/probos/knowledge/backlinks.py`

**P-BL-1** (`:14-20`, the import and the lead)

SEARCH:
```
from typing import Any

logger = logging.getLogger(__name__)

_WIKILINK_RE = re.compile(r"\[\[([^\]\n]+)\]\]")
# Callsign: @name preceded by start-of-string OR non-word char (avoids email-like @x suffix in foo@example).
_CALLSIGN_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z][A-Za-z0-9_-]{1,31})")
```
REPLACE:
```
from typing import Any

from probos.callsign_grammar import mention_name, mention_pattern

logger = logging.getLogger(__name__)

_WIKILINK_RE = re.compile(r"\[\[([^\]\n]+)\]\]")
# Callsign: @name preceded by start-of-string OR non-word char (avoids email-like @x suffix in foo@example).
# BF-1073 (#2143 F12): the name reads by the one mention grammar over the valid callsigns, so "@Number One" and
# "@O'Brien" read whole. This lead keeps the rule above; (?-i:) keeps it ASCII under the grammar's IGNORECASE, under
# which [A-Za-z] would also match four non-ASCII letters.
_CALLSIGN_LEAD = r"(?<!(?-i:[A-Za-z0-9_]))"
```

**P-BL-2** (`:57-66`, `extract_references` reads by the grammar)

SEARCH:
```
    refs: list[Reference] = []
    try:
        for m in _WIKILINK_RE.finditer(content or ""):
            target = m.group(1).strip()
            if target:
                refs.append(Reference(kind="wikilink", target=target, raw_match=m.group(0)))
        for m in _CALLSIGN_RE.finditer(content or ""):
            cs = m.group(1).lower()
            if cs in valid_callsigns:
```
REPLACE:
```
    refs: list[Reference] = []
    try:
        callsign_re = mention_pattern(valid_callsigns, lead=_CALLSIGN_LEAD)
        for m in _WIKILINK_RE.finditer(content or ""):
            target = m.group(1).strip()
            if target:
                refs.append(Reference(kind="wikilink", target=target, raw_match=m.group(0)))
        for m in callsign_re.finditer(content or ""):
            cs = mention_name(m).lower()
            if cs in valid_callsigns:
```

### Section 3: `src/probos/ward_room_router.py`

**P-WR-1** (`:872-874`, inside `_extract_recreation_commands`; a local import, as the same function imports `Rank` at `:857`, so no import line of the file changes)

SEARCH:
```
        # --- CHALLENGE ---
        challenge_pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
        for match in re.finditer(challenge_pattern, text):
```
REPLACE:
```
        # --- CHALLENGE ---
        from probos.callsign_grammar import CHALLENGE_TAG_PATTERN as challenge_pattern  # BF-1073 (#2143 F12)
        for match in re.finditer(challenge_pattern, text):
```

### Section 4: `src/probos/proactive.py`

**P-PR-1** (`:33-35`, the import)

SEARCH:
```
from probos.agent_stop import SEAM_PROACTIVE, active_stop
from probos.crew_profile import Rank
from probos.crew_utils import is_crew_agent
```
REPLACE:
```
from probos.agent_stop import SEAM_PROACTIVE, active_stop
from probos.crew_profile import Rank
from probos.callsign_grammar import CHALLENGE_TAG_PATTERN  # BF-1073 (#2143 F12): the one CHALLENGE tag grammar
from probos.crew_utils import is_crew_agent
```

**P-PR-2** (`:3750-3752`, the top-level reader; the comment line holds an em dash, copied as it is in the file)

SEARCH:
```
            # AD-526a: [CHALLENGE @callsign game_type] — challenge another crew member to a game
            challenge_pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
            for match in re.finditer(challenge_pattern, text):
```
REPLACE:
```
            # AD-526a: [CHALLENGE @callsign game_type] — challenge another crew member to a game
            challenge_pattern = CHALLENGE_TAG_PATTERN  # BF-1073: a multi-word or apostrophe name too
            for match in re.finditer(challenge_pattern, text):
```

**P-PR-3** (`:4359-4361`, the reply-body reader)

SEARCH:
```
        # --- CHALLENGE ---
        challenge_pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
        for match in re.finditer(challenge_pattern, reply_body):
```
REPLACE:
```
        # --- CHALLENGE ---
        challenge_pattern = CHALLENGE_TAG_PATTERN  # BF-1073: a multi-word or apostrophe name too
        for match in re.finditer(challenge_pattern, reply_body):
```

### Section 5: `src/probos/cognitive/dm_sanity_gate.py`

**P-DG-1** (`:21-23`, the import)

SEARCH:
```
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field
```
REPLACE:
```
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

from probos.callsign_grammar import CHALLENGE_TAG_PATTERN
```

**P-DG-2** (`:36-38`, the two copies go)

SEARCH:
```
# BF-119: well-formed challenge tag.
_CHALLENGE_RE = re.compile(r"\[CHALLENGE\s+@(\w+)\s+(\w+)\]")
_CHALLENGE_STRIP_RE = re.compile(r"\[CHALLENGE\s+@\w+\s+\w+\]")
```
REPLACE:
```
# BF-119: well-formed challenge tag. BF-1073 (#2143 F12): read and stripped by ``CHALLENGE_TAG_PATTERN``, the one tag
# grammar, which reads a multi-word or apostrophe callsign.
```

**P-DG-3** (`:226-231`, `extract_challenge`)

SEARCH:
```
        if not text:
            return None
        m = _CHALLENGE_RE.search(text)
        if not m:
            return None
        return m.group(1), m.group(2)
```
REPLACE:
```
        if not text:
            return None
        m = CHALLENGE_TAG_PATTERN.search(text)
        if not m:
            return None
        return m.group(1), m.group(2)
```

**P-DG-4** (`:239-241`, `strip_challenge`)

SEARCH:
```
        if not text:
            return text
        return _CHALLENGE_STRIP_RE.sub("", text).strip()
```
REPLACE:
```
        if not text:
            return text
        return CHALLENGE_TAG_PATTERN.sub("", text).strip()
```

### Section 6: `src/probos/cognitive/dm/reply_pipeline.py`

**P-RP-1** (`:29-31`, the import)

SEARCH:
```
from probos import work_item_steps as owned_steps
from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.cognitive.dm.earlier_lookup import (  # BF-1013 S2 (#1900)
```
REPLACE:
```
from probos import work_item_steps as owned_steps
from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.callsign_grammar import CHALLENGE_TAG_PATTERN  # BF-1073 (#2143 F12)
from probos.cognitive.dm.earlier_lookup import (  # BF-1013 S2 (#1900)
```

**P-RP-2** (`:804-807`, the fallback strip; `re` stays imported, used at `:853`, `:898`, `:1404`)

SEARCH:
```
                if self.ctx.sanity_gate is not None:
                    self.ctx.response_text = self.ctx.sanity_gate.strip_challenge(self.ctx.response_text)
                else:
                    self.ctx.response_text = re.sub(r'\[CHALLENGE\s+@\w+\s+\w+\]', '', self.ctx.response_text).strip()
```
REPLACE:
```
                if self.ctx.sanity_gate is not None:
                    self.ctx.response_text = self.ctx.sanity_gate.strip_challenge(self.ctx.response_text)
                else:  # BF-1073: unreachable today (step 2 parses only with a gate); the shared pattern all the same
                    self.ctx.response_text = CHALLENGE_TAG_PATTERN.sub('', self.ctx.response_text).strip()
```

### Section 7: `tests/test_recreation_channels.py` (the copies become the constant)

**P-TR-1** (`:8-11`, the import)

SEARCH:
```
import pytest

from probos.events import EventType
from probos.recreation.service import RecreationService
```
REPLACE:
```
import pytest

from probos.callsign_grammar import CHALLENGE_TAG_PATTERN
from probos.events import EventType
from probos.recreation.service import RecreationService
```

**P-TR-2** (`:22-41`, class `TestChallengePattern`)

SEARCH:
```
class TestChallengePattern:
    """Verify CHALLENGE regex extraction."""

    def test_challenge_pattern_match(self):
        pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
        text = "I challenge you! [CHALLENGE @bones tictactoe]"
        match = re.search(pattern, text)
        assert match
        assert match.group(1) == "bones"
        assert match.group(2) == "tictactoe"

    def test_challenge_pattern_strip(self):
        pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
        text = "I challenge you! [CHALLENGE @bones tictactoe] Let's go!"
        cleaned = re.sub(pattern, '', text).strip()
        assert "[CHALLENGE" not in cleaned
        assert "I challenge you!" in cleaned

    def test_multiple_challenges(self):
        pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
```
REPLACE:
```
class TestChallengePattern:
    """Verify CHALLENGE regex extraction, on the pattern the readers use (BF-1073), not a copy of it."""

    def test_challenge_pattern_match(self):
        pattern = CHALLENGE_TAG_PATTERN
        text = "I challenge you! [CHALLENGE @bones tictactoe]"
        match = re.search(pattern, text)
        assert match
        assert match.group(1) == "bones"
        assert match.group(2) == "tictactoe"

    def test_challenge_pattern_strip(self):
        pattern = CHALLENGE_TAG_PATTERN
        text = "I challenge you! [CHALLENGE @bones tictactoe] Let's go!"
        cleaned = re.sub(pattern, '', text).strip()
        assert "[CHALLENGE" not in cleaned
        assert "I challenge you!" in cleaned

    def test_multiple_challenges(self):
        pattern = CHALLENGE_TAG_PATTERN
```

**P-TR-3** (`:76-78`)

SEARCH:
```
        cleaned = self._strip_markdown(text)
        pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
        match = re.search(pattern, cleaned)
```
REPLACE:
```
        cleaned = self._strip_markdown(text)
        pattern = CHALLENGE_TAG_PATTERN
        match = re.search(pattern, cleaned)
```

**P-TR-4** (`:84-86`)

SEARCH:
```
        text = "Issuing: `[CHALLENGE @Echo tictactoe]`"
        cleaned = self._strip_markdown(text)
        match = re.search(r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]', cleaned)
```
REPLACE:
```
        text = "Issuing: `[CHALLENGE @Echo tictactoe]`"
        cleaned = self._strip_markdown(text)
        match = CHALLENGE_TAG_PATTERN.search(cleaned)
```

**P-TR-5** (`:98-100`)

SEARCH:
```
        text = "***[CHALLENGE @Forge tictactoe]***"
        cleaned = self._strip_markdown(text)
        match = re.search(r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]', cleaned)
```
REPLACE:
```
        text = "***[CHALLENGE @Forge tictactoe]***"
        cleaned = self._strip_markdown(text)
        match = CHALLENGE_TAG_PATTERN.search(cleaned)
```

**P-TR-6** (`:118-119`)

SEARCH:
```
        cleaned = self._strip_markdown(text)
        assert re.search(r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]', cleaned)
```
REPLACE:
```
        cleaned = self._strip_markdown(text)
        assert CHALLENGE_TAG_PATTERN.search(cleaned)
```

**P-TR-7** (`:189-190`)

SEARCH:
```
        # The regex pattern from proactive.py
        pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
```
REPLACE:
```
        # The pattern proactive.py reads (BF-1073: the shared one)
        pattern = CHALLENGE_TAG_PATTERN
```

**P-TR-8** (`:221-223`)

SEARCH:
```
        cleaned = reply_pattern.sub('', text).strip()
        challenge_pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
        assert not re.search(challenge_pattern, cleaned), \
```
REPLACE:
```
        cleaned = reply_pattern.sub('', text).strip()
        challenge_pattern = CHALLENGE_TAG_PATTERN
        assert not re.search(challenge_pattern, cleaned), \
```

**P-TR-9** (`:228-229`)

SEARCH:
```
        reply_body = "Challenge accepted! [CHALLENGE @Horizon tictactoe] Fair warning!"
        pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
```
REPLACE:
```
        reply_body = "Challenge accepted! [CHALLENGE @Horizon tictactoe] Fair warning!"
        pattern = CHALLENGE_TAG_PATTERN
```

**P-TR-10** (`:258-259`)

SEARCH:
```
        challenge_pattern = r'\[CHALLENGE\s+@(\w+)\s+(\w+)\]'
        ch_match = re.search(challenge_pattern, reply_body)
```
REPLACE:
```
        challenge_pattern = CHALLENGE_TAG_PATTERN
        ch_match = re.search(challenge_pattern, reply_body)
```

After this section `grep -c "CHALLENGE\\\\s" tests/test_recreation_channels.py` is 0 and `re` is still used (the MOVE, REPLY and markdown patterns).

### Section 8: `tests/test_ad562_backlinks.py`

**P-TB-1** (`:2-6`, the import)

SEARCH:
```
from __future__ import annotations

import time

from probos.knowledge.backlinks import (
```
REPLACE:
```
from __future__ import annotations

import time

import pytest

from probos.knowledge.backlinks import (
```

**P-TB-2** (`:64-72`, the new function after the unknown-callsign case)

SEARCH:
```
def test_extract_references_unknown_callsign_filtered_out() -> None:
    out = extract_references(
        "@xyz @chapel",
        {},
        valid_callsigns={"chapel"}, valid_topic_slugs=set(),
    )
    targets = {r.target for r in out if r.kind == "callsign"}
    assert targets == {"chapel"}
```
REPLACE:
```
def test_extract_references_unknown_callsign_filtered_out() -> None:
    out = extract_references(
        "@xyz @chapel",
        {},
        valid_callsigns={"chapel"}, valid_topic_slugs=set(),
    )
    targets = {r.target for r in out if r.kind == "callsign"}
    assert targets == {"chapel"}


@pytest.mark.parametrize(("valid", "expected"), [
    pytest.param({"forge"}, "forge", id="callsign-then-hyphen"),
    pytest.param({"forge", "forge-notes"}, "forge-notes", id="longer-name-first"),
])
def test_extract_references_reads_a_known_callsign_before_a_hyphen(valid: set[str], expected: str) -> None:
    """BF-1073: mentions read by the one grammar, so @forge-notes names Forge unless forge-notes is itself a callsign."""
    out = extract_references("see @forge-notes", {}, valid_callsigns=valid, valid_topic_slugs=set())
    assert [r.target for r in out if r.kind == "callsign"] == [expected]
```

### Section 9: `tests/test_bf1073_challenge_tag_and_backlinks.py` (new file, full)

```python
"""BF-1073 (#2143 F12, F8): the agent-written [CHALLENGE] tag and the backlink scan read a multi-word or apostrophe callsign.

Contract: prompts/bf-1073-challenge-tag-and-backlinks-read-whole-callsigns.md (section 5 names each case). The shipped
names come from the crew profiles through a real CallsignRegistry: "Number One" (architect.yaml) and "O'Brien"
(operations_officer.yaml) are the only shipped callsigns with a space or an apostrophe (N2). The Ward Room router and
the proactive loop run their real readers over a runtime stand-in whose recreation service and Ward Room record calls;
the DM sanity gate, the backlink scan and the Knowledge Browser service are real. No LLM runs and no test waits on the
clock. The tag pattern is read inside each test, so each test fails on its own where the pattern is missing.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos import callsign_grammar
from probos.callsign_grammar import address_pattern, find_mentions, mention_name, mention_pattern
from probos.cognitive.dm_sanity_gate import DmSanityGate
from probos.crew_profile import CallsignRegistry
from probos.knowledge.backlinks import KnowledgeBrowserService, extract_references
from probos.proactive import ProactiveCognitiveLoop
from probos.ward_room_router import WardRoomRouter

_SHIPPED = ("architect", "operations_officer")  # the agent types whose shipped callsign holds a space or an apostrophe
_WORF = SimpleNamespace(id="agent-worf-001", agent_type="security_officer", working_memory=None)


@pytest.fixture
def registry() -> CallsignRegistry:
    """The shipped crew's callsigns, read from config/standing_orders/crew_profiles."""
    reg = CallsignRegistry()
    reg.load_from_profiles()
    return reg


def _tag() -> re.Pattern[str]:
    return callsign_grammar.CHALLENGE_TAG_PATTERN


def _runtime(registry: CallsignRegistry) -> SimpleNamespace:
    """What the readers use of the runtime: a recreation service and a Ward Room that record calls, and the registry."""
    channel = SimpleNamespace(id="rec-ch-001", name="Recreation")
    return SimpleNamespace(
        recreation_service=SimpleNamespace(
            create_game=AsyncMock(return_value={"game_id": "game-001"}),
            get_game_by_player=MagicMock(return_value=None),
        ),
        callsign_registry=registry,
        ward_room=SimpleNamespace(
            list_channels=AsyncMock(return_value=[channel]),
            get_channel_by_name=AsyncMock(return_value=channel),
            create_thread=AsyncMock(return_value=SimpleNamespace(id="th-new-001")),
        ),
    )


def _router(rt: SimpleNamespace) -> WardRoomRouter:
    """A router built as tests/test_recreation_channels.py builds one: an Ensign's trust, recreation from ensign."""
    config = MagicMock()
    config.communications.recreation_min_rank = "ensign"
    trust_network = MagicMock()
    trust_network.get_score = MagicMock(return_value=0.5)
    proactive = MagicMock()
    proactive._runtime = rt
    return WardRoomRouter(
        ward_room=rt.ward_room, registry=MagicMock(), intent_bus=MagicMock(), trust_network=trust_network,
        ontology=None, callsign_registry=rt.callsign_registry, episodic_memory=None, event_emitter=MagicMock(),
        event_log=MagicMock(), config=config, proactive_loop=proactive,
    )


class _Records:
    """The two reads KnowledgeBrowserService makes of the records store."""

    def __init__(self, docs: dict[str, dict[str, Any]]) -> None:
        self._docs = docs

    async def list_entries(self) -> list[dict[str, Any]]:
        return [{"path": path, "frontmatter": doc["frontmatter"]} for path, doc in self._docs.items()]

    async def read_entry(self, path: str, reader_id: str = "") -> dict[str, Any]:
        return self._docs[path]


# --- the tag pattern ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("tag", "expected"), [
    pytest.param("[CHALLENGE @Number One tictactoe]", ("Number One", "tictactoe"), id="space"),
    pytest.param("[CHALLENGE @O'Brien tictactoe]", ("O'Brien", "tictactoe"), id="apostrophe"),
    pytest.param("[CHALLENGE @Worf chess]", ("Worf", "chess"), id="one-word"),
    pytest.param("[CHALLENGE @Ka-Ri chess]", ("Ka-Ri", "chess"), id="hyphen"),
    pytest.param("[CHALLENGE @O'Brien  chess]", ("O'Brien", "chess"), id="two-spaces"),
    pytest.param("[CHALLENGE @" + "x" * 64 + " chess]", ("x" * 64, "chess"), id="64-characters"),
    pytest.param("[CHALLENGE @Number One]", ("Number", "One"), id="no-game-word"),
])
def test_the_tag_reads_the_name_before_the_last_word(tag: str, expected: tuple[str, str]) -> None:
    """N1: the name is the bracket text before the last word, with no trailing space; the last word is the game."""
    match = _tag().search(f"Fair warning. {tag} Your move.")
    assert match is not None and match.groups() == expected


def test_the_shipped_callsigns_with_a_space_or_an_apostrophe_are_these_two(registry: CallsignRegistry) -> None:
    """N2 (premise): of the shipped crew, only these two callsigns can be cut by a one-word reading."""
    held = {agent_type: name for agent_type, name in registry.all_callsigns().items() if " " in name or "'" in name}
    assert held == {"architect": "Number One", "operations_officer": "O'Brien"}


@pytest.mark.parametrize("text", [
    pytest.param("[CHALLENGE @A]B chess]", id="bracket"),
    pytest.param("[CHALLENGE @Number\nOne chess]", id="line-break"),
    pytest.param("[CHALLENGE @" + "x" * 65 + " chess]", id="65-characters"),
    pytest.param("[CHALLENGE @Worf tic-tac-toe]", id="game-not-a-word"),
    pytest.param("[CHALLENGE Worf chess]", id="no-at-sign"),
    pytest.param("[challenge @Worf chess]", id="lower-case-tag"),
])
def test_a_bracket_a_line_break_or_a_long_name_reads_no_tag(text: str) -> None:
    """N3: a bracket or a line break ends no name, a name runs to 64 characters, and the tag stays as it is taught."""
    assert _tag().search(text) is None


def test_the_tag_pattern_is_written_once_in_src() -> None:
    """N4: every reader takes the pattern from callsign_grammar; no other module under src/probos writes the regex."""
    root = Path(callsign_grammar.__file__).resolve().parent
    needle = b"CHALLENGE" + b"\\s"
    found = sorted(path.relative_to(root).as_posix() for path in root.rglob("*.py") if needle in path.read_bytes())
    assert found == ["callsign_grammar.py"]


# --- the readers, with the shipped names ---------------------------------------------------------------------------

@pytest.mark.parametrize("agent_type", _SHIPPED)
async def test_the_ward_room_router_starts_the_game_for_a_shipped_name(registry: CallsignRegistry, agent_type: str) -> None:
    """N5: the Ward Room reader starts the game, titles the thread with the whole name and strips the tag."""
    name = registry.get_callsign(agent_type)
    rt = _runtime(registry)
    text = f"Fancy a game? [CHALLENGE @{name} tictactoe] Your move."
    result = await _router(rt).extract_recreation_commands(_WORF, text, "Worf")
    rt.recreation_service.create_game.assert_awaited_once_with(
        game_type="tictactoe", challenger="Worf", opponent=name, thread_id="th-new-001",
    )
    assert rt.ward_room.create_thread.await_args.kwargs["title"] == f"[Challenge] Worf challenges {name} to tictactoe!"
    assert result == "Fancy a game?  Your move."


@pytest.mark.parametrize("agent_type", _SHIPPED)
async def test_a_reply_body_challenge_starts_the_game_for_a_shipped_name(registry: CallsignRegistry, agent_type: str) -> None:
    """N6: the proactive loop's reply-body reader records the challenge and strips the tag."""
    name = registry.get_callsign(agent_type)
    rt = _runtime(registry)
    loop = ProactiveCognitiveLoop(interval=60)
    loop.set_runtime(rt)
    body, actions = await loop._extract_commands_from_reply(_WORF, f"Fair warning! [CHALLENGE @{name} tictactoe]", "Worf")
    assert actions == [{"action": "challenge", "target": name, "game_type": "tictactoe", "game_id": "game-001"}]
    assert body == "Fair warning!"
    rt.recreation_service.create_game.assert_awaited_once_with(
        game_type="tictactoe", challenger="Worf", opponent=name, thread_id="th-new-001",
    )


@pytest.mark.parametrize("agent_type", _SHIPPED)
def test_the_dm_gate_reads_and_withholds_a_challenge_to_a_shipped_name(registry: CallsignRegistry, agent_type: str) -> None:
    """N7: the DM sanity gate reads the whole name and strips the tag from the text the Captain sees."""
    name = registry.get_callsign(agent_type)
    text = f"Fancy a game? [CHALLENGE @{name} tictactoe] Your move."
    gate = DmSanityGate()
    assert gate.extract_challenge(text) == (name, "tictactoe")
    assert gate.strip_challenge(text) == "Fancy a game?  Your move."


# --- the backlink scan -----------------------------------------------------------------------------------------------

async def test_the_knowledge_browser_links_a_note_to_number_one_and_obrien(registry: CallsignRegistry) -> None:
    """N8: a note that mentions both names references both, and each of their notes is referenced by it."""
    number_one, obrien = (registry.get_callsign(agent_type) for agent_type in _SHIPPED)
    docs = {
        "notebooks/architect/plan.md": {"frontmatter": {"author": number_one}, "content": "Route plan."},
        "notebooks/operations_officer/coolant.md": {"frontmatter": {"author": obrien}, "content": "Coolant loop B."},
        "notebooks/security_officer/audit.md": {
            "frontmatter": {"author": "Worf"}, "content": f"Checked with @{number_one} and @{obrien} first.",
        },
    }
    service = KnowledgeBrowserService(_Records(docs))
    audit = await service.get_backlinks("notebooks/security_officer/audit.md", include_suggested=False)
    assert [(r["kind"], r["target"], r["raw_match"]) for r in audit["references"]] == [
        ("callsign", "number one", "@Number One"), ("callsign", "o'brien", "@O'Brien"),
    ]
    for path in ("notebooks/architect/plan.md", "notebooks/operations_officer/coolant.md"):
        backlinks = await service.get_backlinks(path, include_suggested=False)
        assert backlinks["referenced_by"] == ["notebooks/security_officer/audit.md"]


def test_a_mention_inside_a_word_is_none_and_a_name_in_another_case_reads_whole() -> None:
    """N9: AD-562's lead rule holds (x@O'Brien is no mention), and a known name reads whole in any case, once."""
    out = extract_references(
        "Mail x@O'Brien; ask @number one, then @NUMBER ONE.", {},
        valid_callsigns={"number one", "o'brien"}, valid_topic_slugs=set(),
    )
    assert [(r.target, r.raw_match) for r in out if r.kind == "callsign"] == [("number one", "@number one")]


def test_the_backlink_lead_stays_ascii_under_the_grammars_ignorecase() -> None:
    """N12: U+212A (KELVIN SIGN) is no ASCII letter, so a mention right after it reads."""
    out = extract_references("\u212a@O'Brien", {}, valid_callsigns={"o'brien"}, valid_topic_slugs=set())
    assert [r.target for r in out if r.kind == "callsign"] == ["o'brien"]


# --- the grammar: one name order (F8) and the lead ------------------------------------------------------------------

def test_both_patterns_try_the_longer_of_two_overlapping_names_first() -> None:
    """N10 (F8 control): both patterns read the longer name first, each from a one-shot vocabulary."""
    known = ("Number", "Number One")
    assert find_mentions("@Number One, then @Number.", iter(known)) == ["Number One", "Number"]
    match = address_pattern(iter(known)).match("Number One is on the bridge")
    assert match is not None and mention_name(match) == "Number One"


def test_mention_pattern_puts_the_lead_before_the_at_sign() -> None:
    """N11: the lead stands before the @ in both readings, and no lead leaves the pattern as it was."""
    assert mention_pattern(lead=r"(?<!x)").pattern == r"(?<!x)@(\w+)"
    assert mention_pattern(["", ""], lead=r"(?<!x)", suffix=r"\s*").pattern == r"(?<!x)@(\w+)\s*"
    assert [m.start() for m in mention_pattern(["Worf"], lead=r"(?<!x)").finditer("x@Worf y@Worf")] == [8]
    assert mention_pattern(["Worf"]).pattern == r"@(?:(Worf)(?!\w)|(\w+))"
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | `CHALLENGE_TAG_PATTERN` name group -> `(\w+)` | N1 (space, apostrophe, hyphen, two-spaces), N5, N6, N7 |
| M2 | drop `\r\n` from the name class | N3 `line-break` (name `Number\nOne` reads) |
| M3 | drop `\[\]` from the name class | N3 `bracket` (name `A]B` reads) |
| M4 | name quantifier greedy `{1,64}` | N1 `two-spaces` (name `"O'Brien "` with its trailing space) |
| M5 | `{1,64}?` -> `{1,}?` | N3 `65-characters` |
| M6 | `@` -> `@?` | N3 `no-at-sign` |
| M7 | compile the tag with `re.IGNORECASE` | N3 `lower-case-tag` |
| M8 | P-WR-1 back to the old literal | N4, N5 |
| M9 | P-PR-2 back to the old literal | N4 only (section 5, does not prove) |
| M10 | P-PR-3 back to the old literal | N4, N6 |
| M11 | P-DG-3: `extract_challenge` on the old one-word regex | N4, N7 |
| M12 | P-DG-4: `strip_challenge` on the old strip regex | N4, N7 (strip assertion) |
| M13 | P-RP-2 back to the old literal | N4 only (dead branch) |
| M14 | `extract_references` passes `lead=""` | N9 (`x@O'Brien` reads `o'brien`) |
| M15 | `_CALLSIGN_LEAD` without `(?-i:)`, i.e. `(?<![A-Za-z0-9_])` | N12 (U+212A blocks the mention under IGNORECASE) |
| M16 | `extract_references` passes `None` for the callsigns | N8, N9, `test_ad562` `longer-name-first` (`\w+` reads `forge`) |
| M17 | `cs = mention_name(m)` without `.lower()` | N8 (`"Number One"` not in the lower-cased set) |
| M18 | `_ordered_names` key `(len(name), ...)` (shortest first) | N10 |
| M19 | `_ordered_names` keeps empty names | `test_bf1057_s2b_handoff_parsers.py::test_the_address_pattern_reads_as_the_rule_says` (`:173`), N11 second assertion |
| M20 | `mention_pattern` drops `lead` in the callsign branch | N11 (`[1, 8]`), N9 |
| M21 | `mention_pattern` drops `lead` in the no-callsign branch | N11 first assertion |

**Equivalent:** none known. **Totals:** 21 to kill. Killers are predictions from the code read. One campaign of record on the overlay of section 6 against base `27469815374b`, with the sha256 of each of the nine files of section 6; a Builder whose files match does not repeat it. Test set: the focused command.

## 8. What This Does NOT Change

- The `[ASSIGN]` and `[HANDOFF]` readers (`proactive.py:3880`, `:3972`): with B1 (D5).
- The `[DM @name]` tag (`proactive.py:120-129`), `[MOVE]`, `[CREATE_TASK]`, the orphan check `_ORPHANED_CHALLENGE_RE` (`dm_sanity_gate.py:113`) and `_TAG_NOISE_RE` (`:122`).
- Any instruction text (`ship.md`, `recreation.md`, `cognitive_agent.py:4355`).
- `CallsignRegistry.resolve`, `RecreationService`, the rank gate, the thread titles.
- `address_pattern`'s behaviour and every `crew_profile` parser; `find_mentions` and `extract_mentions`.
- The wikilink, topic-slug and tag references of the backlink scan; `build_backlink_index`, `suggest_cross_references`, `KnowledgeBrowserService`.
- No event type, schema, config field, store or API shape is added.

## 9. Acceptance Criteria

1. Section 6 applies to base `27469815374b`: every SEARCH once. After the build `git status` shows only the nine files of section 6 (plus this prompt and the trackers in their own commits).
2. Red-first (section 6's test edits on the base `src`): new file 26 cases, 24 red as section 5 lists, 2 green (N2, N10); `test_ad562_backlinks.py` 15 cases, 1 red (`callsign-then-hyphen`); `test_recreation_channels.py` one collection error.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M21 (section 7).
5. `uvx ruff check` on the nine files is clean.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. Spans (from line numbers, `end_lineno - lineno + 1`, direct methods by `^    (async )?def `), base -> head: `WardRoomRouter` `:69-1404`, 1336 lines / 31 methods -> 1336 / 31 (one line replaced by one; baselined `lines`, `methods`, `architecture-baseline.yaml:1037`); `ProactiveCognitiveLoop` `:748-5343`, 4596 lines -> 4596 (two lines replaced one for one; the import is outside the class; baselined `:870`); `DmSanityGate` `:193-575`, 383 lines / 23 methods -> 383 / 23 (two lines replaced; baselined `methods` only, `:528`, and stays under 500 lines, so no new `lines` trigger); `DmReplyPipeline` `:458-2777`, 2320 lines -> 2320 (one line replaced; baselined `:519`). `KnowledgeBrowserService` (`:231-488`) is not touched; `callsign_grammar.py` has no class. No store is touched.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command:**

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1073_challenge_tag_and_backlinks.py tests/test_recreation_channels.py tests/test_ad724_dm_sanity_gate.py tests/test_ad562_backlinks.py tests/test_ad562_records_graph_endpoint.py tests/test_ad562_records_timeline_endpoint.py tests/test_bf940_s3_route_serialisation.py tests/test_bf1057_registry_aware_mentions.py tests/test_bf1057_s2a_captain_entry_points.py tests/test_bf1057_s2b_handoff_parsers.py tests/test_bf467_directed_mention.py tests/test_bf619_handoff_callsign.py tests/test_bf635_handoff_window.py tests/test_callsign_routing.py tests/test_ad951_next_speaker_selection.py tests/test_ad719_chat_fanout.py tests/test_ward_room_agents.py tests/test_bf212_game_move_notification.py tests/test_ad1156_plan_mode_containment.py tests/test_ad1156_plan_mode_reply_tags.py tests/test_ad1156_plan_mode_side_effects.py tests/test_bf934_s2_secondary_gates.py tests/test_ad869_mesh_read_inline.py tests/test_bf874_dm_callsign_and_fail_closed.py -q -n 0
```

Expected: the new file 26 passed; `test_ad562_backlinks.py` 15; `test_recreation_channels.py` 26; every other file its base count, all green.

## 10. Verified Against Codebase (2026-12-15, `27469815374b`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git rev-parse HEAD                                   27469815374bbe059c36ec9166709e3537b17f7b
git status --short                                   (clean before drafting)
gh issue view 2143 --json body   F8 (line 49 of the body), F12 (line 53); --comments: 7722303623 (wave 3 plan, numbers)
Read src/probos/callsign_grammar.py:1-67
  20: WORD_MENTION_PATTERN = re.compile(r"@(\w+)")   23: def mention_pattern(known_callsigns=None, *, suffix="")
  31 and 61: names = sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))
  35: rf"@(?:({alternatives})(?!\w)|(\w+)){suffix}", re.IGNORECASE   48-50: address_pattern(..., *, lead="", suffix="", at=False)
grep -n "CHALLENGE\\s" src/      ward_room_router.py:873; proactive.py:3751, 4360; dm_sanity_gate.py:37, 38; dm/reply_pipeline.py:807
Read ward_room_router.py:836-966  848 rt from _proactive_loop._runtime; 857 local import of Rank; 872-874 the reader; 880 resolve;
  890-897 create_thread(title=f"[Challenge] {callsign} challenges {target_callsign} to {game_type}!"); 898-903 create_game; 924 strip
Read ward_room_router.py:69-108  78-95 __init__ keyword-only (ward_room ... proactive_loop, agent_stops, admission)
grep -n "extract_recreation_commands" src/  ward_room_router.py:247, 251, 836; ward_room_pipeline.py:333
grep -n "^import |^from " ward_room_router.py   9-19 (no callsign_grammar import)
Read proactive.py:3740-3819, 4340-4449   3750-3752, 3813 strip; 4359-4361, 4422 strip; 4395-4400 the action dict; 4449 return
grep -n "^from probos" proactive.py   33 agent_stop, 34 crew_profile Rank, 35 crew_utils;  120: _DM_OPEN_TAG = r'\[DM\s+@?([^\[\]\r\n]{1,64})\]'
grep -n "assign_pattern|handoff_pattern" proactive.py   3880, 3972
Read proactive.py:769-775 (__init__(*, interval, cooldown, on_event)), 924-926 (set_runtime)
Read cognitive/dm_sanity_gate.py:1-60, 200-247   21-23 imports; 36-38 the two copies; 221-231 extract_challenge; 233-241 strip_challenge
grep -n "^class |^def " dm_sanity_gate.py   193 class DmSanityGate, 578 def apply_dm_sanity (575 last line of the class)
grep -nE "^    (async )?def " dm_sanity_gate.py   23 hits, 202-531, all in DmSanityGate
Read cognitive/dm/reply_pipeline.py:255-275, 740-812   260-268 _withhold_challenge; 742-807 step 2; 804-807 the fallback
grep -n "\bre\.|^import re|^from probos" reply_pipeline.py   22 import re; 29-31 imports; re used at 807, 853, 898, 1404
grep -n "^class |^def " reply_pipeline.py   458 class DmReplyPipeline, 2780 project_plan_mode_reply (2777 last line of the class)
Read knowledge/backlinks.py:1-489   20 _CALLSIGN_RE; 46-52 extract_references(..., valid_callsigns: set[str], ...); 63-66 the loop;
  76-78 except -> WARNING, return (); 260-286 _load_entries; 297-303 callsigns = lower-cased authors
grep -n "write_notebook\(|author=" records_store.py, proactive.py   records_store 1014, 1056 author=callsign; proactive 3482, 4550
Read crew_profile.py:700-786   712-716 default profiles dir; 735 callsign.lower(); 750-773 resolve (no strip); 779-781 all_callsigns
grep -n "^callsign:" config/standing_orders/crew_profiles/   16 files; "Number One" architect.yaml:2; "O'Brien" operations_officer.yaml:2; _default ""
grep -n "CHALLENGE" config/   ship.md:144, 217; manuals/recreation.md:25        Read cognitive_agent.py:4352-4357 (4355 the taught tag)
grep -n "^naming:|enabled" config/system.yaml   874-875 naming: enabled: true      naming.py:31 _CALLSIGN_RE = r"^[A-Z][a-zA-Z0-9_-]{1,31}$"
Read tests/test_recreation_channels.py:1-125, 165-389   11 re-declarations (grep -n "CHALLENGE\\s+@" -> 26,34,41,77,86,100,119,190,222,229,258)
grep -cE "def test_" tests/test_recreation_channels.py tests/test_ad562_backlinks.py tests/test_ad724_dm_sanity_gate.py   26, 13, 14; parametrize 0 in the first two
Read tests/test_ad562_backlinks.py:1-112;  tests/test_bf1057_s2a_captain_entry_points.py:1-40, 196-215;  s2b: 159-178 (grep)
Read tests/test_ad1156_plan_mode_reply_tags.py:425-462; test_bf874_dm_callsign_and_fail_closed.py:566-582; test_ad869_mesh_read_inline.py:465-472;
  test_ad631_skill_effectiveness.py:274-280; test_bf934_s2_secondary_gates.py:358-374; tests/bf934_world.py:131-232
grep -n "asyncio_mode|addopts" pyproject.toml   181 asyncio_mode = "auto"; 196 addopts -n 16; no [tool.ruff] section (ruff defaults)
grep -n "WardRoomRouter|ProactiveCognitiveLoop|DmSanityGate|DmReplyPipeline" docs/development/architecture-baseline.yaml   519, 528 (methods only), 870, 1037
wc -l   ward_room_router.py 1404, proactive.py 5343, dm_sanity_gate.py 592, reply_pipeline.py 2818, backlinks.py 488, callsign_grammar.py 67
```

## 11. Absence Verified (2026-12-15)

```
CLAIM: the CHALLENGE regex is written at six src sites and re-declared only in test_recreation_channels.py
RUN:   Grep "CHALLENGE\\s" src/;  Grep "CHALLENGE\\s" tests/ (files);  Grep "CHALLENGE\\s|_CALLSIGN_RE|mention_pattern\(|address_pattern\(" docs/ config/ scripts/ ui/
FOUND: src: the six of section 1; tests: test_recreation_channels.py only (11 lines); docs/config/scripts/ui: nothing
HOLDS: yes

CLAIM: _CHALLENGE_RE and _CHALLENGE_STRIP_RE are read only inside dm_sanity_gate.py
RUN:   Grep "CHALLENGE" src/;  Grep "_CHALLENGE_RE|_CHALLENGE_STRIP_RE|extract_challenge|strip_challenge|challenge_pattern" tests/
FOUND: src: dm_sanity_gate.py:37, 38, 228, 241 (113 is _ORPHANED_CHALLENGE_RE, another name); tests: no import of either name
       (hits are extract_challenge in test_ad724 and challenge_pattern locals in test_recreation_channels)
HOLDS: yes

CLAIM: backlinks._CALLSIGN_RE is read only at backlinks.py:63
RUN:   Grep "mention_pattern|address_pattern|_CALLSIGN_RE|find_mentions|mention_name|WORD_MENTION_PATTERN|callsign_grammar" (repo, prompts excluded)
FOUND: backlinks.py:20, 63; the other _CALLSIGN_RE are distinct constants (publish_finding_tool.py:131 imported by test_ad1140:57; naming.py:31)
HOLDS: yes

CLAIM: no caller of mention_pattern passes lead (so lead="" keeps every existing pattern)
RUN:   same Grep
FOUND: crew_profile.py:904, 931, 953 (suffix only), 997; source_governance.py:713; callsign_grammar.py:45; no test calls mention_pattern
HOLDS: yes

CLAIM: only "Number One" and "O'Brien" of the shipped callsigns hold a space or an apostrophe
RUN:   Grep "^callsign:" config/standing_orders/crew_profiles/ (16 files, each line read)
FOUND: Troi, Bones, Rahda, LaForge, O'Brien, Ogawa, Wesley, Worf, Selar, Forge, Brahms, Number One, Pulaski, Dax, Tucker, "" (_default)
HOLDS: yes (N2 pins it at run time)

CLAIM: no instruction teaches [ASSIGN] or [HANDOFF]
RUN:   Grep "\[ASSIGN|\[HANDOFF" src/ config/
FOUND: proactive.py:3880, 3972 (the readers) only
HOLDS: yes

CLAIM: reply_pipeline.py:807 is unreachable
RUN:   Read reply_pipeline.py:746-807
FOUND: challenge_parsed is None unless sanity_gate is not None (747-751); the strip at 803-807 is inside "if challenge_parsed is not None"
HOLDS: yes

CLAIM: BF-1073 is unused
RUN:   Glob prompts/bf-107*;  git log --all --oneline -i --grep=BF-1073
FOUND: bf-1070, bf-1071 only; nothing
HOLDS: yes
```

**Not verified:** no test was run (by instruction), and no Python was run, so every red message, the red-first counts and every killer in section 7 are predictions from the code read. The scoped flag inside the lookbehind (`(?<!(?-i:[A-Za-z0-9_]))` under `re.IGNORECASE`) is believed valid on Python 3.12 from the `re` grammar but was not compiled here (probe 2). `check_architecture_principles.py --check` and `check_store_registry.py --check` could not be run (the bridge refuses them); the spans are from line numbers. The vessel's live notebooks were not read, so how many notes mention either name today is unknown.

## 12. Check again at build time (probes for the orchestrator)

1. `d:/ProbOS/.venv/Scripts/python.exe -c "import sys, probos; print(sys.version, probos.__file__)"` from the build worktree: 3.12 and the worktree's own `src`. Otherwise N2, N4 and N8 read another checkout.
2. `d:/ProbOS/.venv/Scripts/python.exe -c "import re; p = re.compile(r'(?<!(?-i:[A-Za-z0-9_]))@(?:(o\'brien)(?!\w)|(\w+))', re.I); print(bool(p.search('\u212a@O\'Brien')), p.search('x@O\'Brien'), bool(re.compile(r'(?<![A-Za-z0-9_])@x', re.I).search('\u212a@x')))"`: expect `True None False`. If the first compile raises, the lead is wrong: use `(?<![0-9A-Z_a-z])` and drop N12 and M15, and say so in the build report; if the last value is `True`, IGNORECASE does not widen `[A-Za-z]` here and N12 does not kill M15 (record M15 as equivalent).
3. `d:/ProbOS/.venv/Scripts/python.exe -c "import re; p = re.compile(r'\[CHALLENGE\s+@([^\[\]\r\n]{1,64}?)\s+(\w+)\]'); print(p.search('[CHALLENGE @Number One tictactoe]').groups(), p.search('[CHALLENGE @O\'Brien  chess]').groups(), p.search('[CHALLENGE @Number One]').groups())"`: expect `('Number One', 'tictactoe') ("O'Brien", 'chess') ('Number', 'One')`. Anything else means section 3's reading is wrong.
4. Red-first as acceptance 2. N5 failing at the title or the strip line instead of `create_game` means the router reached the game (a premise of section 5 is wrong): report it.
5. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` on the head: clean. A new `srp-size` `lines` trigger on `DmSanityGate` would contradict acceptance 6.
6. `git grep -n "CHALLENGE\\\\s" -- src tests` on the head: one hit, `src/probos/callsign_grammar.py`.

## 13. Prior Art and Blind Spots

**Prior art.** None sought outside the repository: this is ProbOS's own agent tag grammar, with no outside analogue worth a search; `docs/research/reference-projects.md` not consulted for the same reason (date used 2026-12-15). Internal precedent applied: BF-874's DM tag character rule (`proactive.py:114-122`), which this pattern reuses; BF-1057 slices 1, 2a and 2b (`callsign_grammar.py`, the `lead` keyword of `address_pattern`), which this slice extends to the last two readers the #2142 sweep found.

**Blind spots:**
- A typographic apostrophe (`O'Brien` written with U+2019) reads in the tag as a name the registry does not know (skipped and stripped) and in the backlink scan as no mention; the whole BF-1057 grammar shares this. F2.
- `[CHALLENGE @ Number One chess]` (a space after the `@`) reads name `" Number One"`, which `resolve` does not strip (`crew_profile.py:756`); the DM tag strips its name (`proactive.py:5039`). F3.
- The game is stored with the opponent as written (`"number one"` if so written), and `get_game_by_player` compares exact strings (`recreation/service.py:316-317`), so that opponent's moves find no game. The same holds today for a one-word name written in another case. F4.
- D2: a tag with extra words is now stripped with no game where it used to stay as raw text.
- The backlink scan compiles one pattern per entry from the full callsign set; `re`'s cache holds the compiled pattern, the sort runs per entry. Bounded by the number of authors; not a follow-up.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 3 slice B: challenge tags and backlinks read whole callsigns (Refs #2143)` (this file).
2. `#2143: one challenge tag pattern for every reader, backlinks read by the mention grammar, one name order (Refs #2143)` (the six source files and the three test files of section 6).
3. `#2143: the tracker entries of wave 3 slice B (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1073 (2026-12-15), #2143 F12 and F8 -- the agent-written challenge tag and the backlink scan read a multi-word or apostrophe callsign.**
- **Cause.** Every reader of the agent-written `[CHALLENGE @name game]` tag (the Ward Room router, the proactive loop's two readers, the DM sanity gate's read and strip, the DM pipeline's fallback strip) read the name as one word, so a challenge to Number One or O'Brien matched nothing: no game started and the raw tag stayed in the text. The Knowledge Browser's backlink scan read `@Number One` as `Number` and `@O'Brien` as nothing. The two mention patterns each wrote the same name order.
- **Change.** `probos/callsign_grammar.py` holds one `CHALLENGE_TAG_PATTERN`: the name is the bracket text before the last word (1 to 64 characters, no bracket, no line break, the DM tag's character rule) and the game is that last word; all six copies read it, and the test that re-declared the pattern 11 times reads the constant. `mention_pattern` takes a `lead` keyword; the backlink scan reads mentions by it over the callsigns it already receives and keeps its rule that a letter, digit or underscore before the `@` is no mention. One private `_ordered_names` gives both mention patterns their order. Contract `prompts/bf-1073-challenge-tag-and-backlinks-read-whole-callsigns.md`.
- **The Captain sees.** A challenge to O'Brien or Number One starts a game and the raw tag no longer shows; notes that mention either name get Knowledge Browser backlinks. The backlink scan reads `@forge-notes` as a mention of Forge, as the mention grammar reads `@Tucker's`. A tag whose name the registry does not know is removed with no game, as before; that now includes a tag with extra words before the game, which used to stay as raw text.
- **Recorded, not done.** The `[ASSIGN]` and `[HANDOFF]` tags (with B1); a typographic apostrophe; a space after the `@`; the opponent stored as written.
- Tests `tests/test_bf1073_challenge_tag_and_backlinks.py` (12 functions, 26 cases), `tests/test_ad562_backlinks.py` (one new function, 2 cases), `tests/test_recreation_channels.py` (11 functions read the shared pattern).
```

DECISIONS.md entry:
```
### BF-1073 -- one grammar for the agent-written challenge tag; the backlink scan reads by the mention grammar (2026-12-15, #2143 F12, F8)
- **The rule.** `[CHALLENGE @name game]` reads by `CHALLENGE_TAG_PATTERN` in `probos/callsign_grammar.py`: the name is the text after the `@` up to the last word, 1 to 64 characters with no bracket and no line break; the game is the last word; the tag word is upper case and the `@` is required, as agents are taught. Every reader takes the pattern from there and needs no callsign list; each looks the name up in the registry as before. The backlink scan reads a mention by `mention_pattern` over its valid callsigns, with a `lead` that keeps its earlier rule (no ASCII letter, digit or underscore before the `@`). Both mention patterns take their name order from one helper.
- **Why.** The DM tag already reads a name by this character rule, so a multi-word or apostrophe callsign reaches every agent-written tag the same way, including the DM sanity gate, which has no runtime. The backlink scan already receives the callsign list.
- **Rejected.** Passing the registry's callsigns to every tag reader (the DM sanity gate has no runtime); restricting the tag syntax (it would change the instructions agents are taught); widening the `[ASSIGN]` and `[HANDOFF]` readers here (no instruction teaches them, and the event they send is dropped today; they go with B1).
```

Public text check: the two entries and the three subjects are ASCII, hold none of the barred words in any form, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 3 slice B: challenge tags and backlinks read whole callsigns` (no `BF-` token). Body: `Refs #2143`, what it proves (section 5), the focused result, the red-first count, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed)

- F1. The `[ASSIGN]` and `[HANDOFF]` readers (`proactive.py:3880`, `:3972`) with B1 (D5).
- F2. A typographic apostrophe in any callsign reader, the BF-1057 grammar included.
- F3. A space after the `@` in the CHALLENGE tag (strip the name, as the DM tag does at `proactive.py:5039`).
- F4. Store the game's opponent as the registry's display callsign (`resolve(...)["callsign"]`) rather than as written.
- F5. The proactive top-level CHALLENGE reader (`proactive.py:3751`) has no behavioural test; one through `tests/bf934_world.py` with a bare tag would cover it.
- F6. Delete the unreachable fallback at `reply_pipeline.py:806-807`.

## Revision 1 (2026-12-15, build time, by the orchestrator: the measured results; no design change)

- The oracle applies section 6 to the head of wave 2 (`197162cbee41`, the same source as the stacked head) as 28 edits in 9 files; every SEARCH occurs once. Applied together with slice A, the router file takes both slices' edits (they lie in different functions).
- Red-first (the test edits on the base `src`): 24 failed, 2 passed of 26 in the new file; the two green cases are N2 and N10, as section 5 says. `tests/test_ad562_backlinks.py` with its new function: 1 failed (`callsign-then-hyphen`), 14 passed. `tests/test_recreation_channels.py` cannot be collected on the base `src` (`ImportError: cannot import name 'CHALLENGE_TAG_PATTERN'`). All pass at the head: 26, 15 and the 26 cases of the recreation file.
- The campaign: control 154 cases over five files (the new file, `test_ad562_backlinks.py`, `test_bf1057_s2b_handoff_parsers.py`, `test_recreation_channels.py`, `test_ad724_dm_sanity_gate.py`); M1 to M21 are all killed, and every named killer failed.
- The focused command (24 files) passes: 812 passed.
- Static checks (the bridge refused them during drafting), on the cumulative tree of the three wave 3 slices: the architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`, as at the parent; the unused-name check reports no new finding.
