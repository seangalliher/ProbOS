# BF-1020 S2 (#1931 slice 2 of 4): ward_room_lookup reads a post whole by id, in sections, and the chain's activity section names that read

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08
**Revised by:** the orchestrator, 2026-12-08 -- the integration test `test_an_offset_named_in_analyze_reaches_compose_as_that_section` reads the sections from the looked-up record's own block of the COMPOSE prompt, because the QUERY step's `thread_metadata` Prior Data already holds the whole post (section 7; the file was run at the build base)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- the ids a found lookup returned to its reader ground the content firewall's context for that reader's posts (D9; sections 1a to 1c)
**Revised by:** the orchestrator, 2026-12-08 -- the D9 integration tests pick replies whose 8-character mark is an id to BF-922 (an all-digit mark is not one), so they do not depend on a random id; D8 states the lookup module's imports as they are; the build-time check names the files D9 changes
**Revised by:** the orchestrator, 2026-12-08 (build) -- `scripts/check_architecture_principles.py --check` fails on `WardRoomService`: its body is 500 lines at the base and 507 with D9's wiring, and the check's limit is more than 500, so the class's baseline row gains the `lines` trigger (block B1; D8, section 10, the trackers and the PR body say so)
**Revised by:** the orchestrator, 2026-12-09 -- the first broad gate failed on `tests/test_ad1324_srp_layout.py::test_architecture_baseline_is_byte_identical_to_the_reviewed_base`: that file pins the baseline's sha256 and requires a baseline edit to move the pin in the same commit, so block H1 moves it with block B1 (D8, sections 6, 8, 10, 11, 12 and 13, the trackers and the PR body say so; the test was missed because it builds the baseline's path from parts, so a search by the slash-joined path does not find it)
**Status:** ready to build. **Base:** main `29328ad3`. **Dependencies:** BF-1020 S1 (merged, `c87236d0`: `ward_room/cut_notice.py`); BF-1015 S2 (merged: `read_record_tool.SECTION_CHARS`, `_parse_offset`). **Estimated tests:** 22 new functions, 46 cases, in `tests/test_bf1020_s2_whole_post_lookup.py`; 5 existing test functions change their ANALYZE key-count asserts (`tests/test_ad645_composition_briefs.py` 2, `tests/test_ad643a_intent_routing.py` 2, `tests/test_ad1347_s4_chain_lookup.py` 1, which also gains one assert); one pinned constant moves, `ARCHITECTURE_BASELINE_SHA256` in `tests/test_ad1324_srp_layout.py` (block H1).
**Allocates:** no AD or BF number (BF-1020 is #1931).

## 1. Problem

`ward_room_lookup` (AD-1347 S4), the one path meant to read a Ward Room record by id, cannot show a long post:

- Each body is cut to `MAX_BODY_CHARS` (400) by `_clip`, which also collapses whitespace (`ward_room/lookup.py:47`, `:442`, `:449-451`).
- The whole answer is cut to `MAX_RENDER_CHARS` (2,000) with no notice when the search was complete (`lookup.py:48`, `:398-399`).
- A thread answer lists the last 12 replies with no reply id (`lookup.py:417-428`, `:437-442`), so a reply cut in that list cannot be looked up on its own.
- ANALYZE can name only the id (`cognitive/sub_tasks/analyze.py:224-226`, `:449-451`), so there is no way to ask for the rest.
- The content firewall grounds a post on the destination thread's last 5 bodies (`messages.py:197-215`), or a new thread's title (`threads.py:472-480`). A record the author looked up is in neither. So an author below `scan_trust_threshold`, other than the Captain (`content_firewall.py:136-141`), who cites two ids the lookup showed gets the `ungrounded_hex_ids` label. BF-922 grounds the same ids on the lookup's text (`compose.py:577-595`, `evaluate.py:476-478`).

Slice 1 gave the proactive context a cut notice that names no reader, because the lookup showed less than the context (`cut_notice.py:13-16`).

## 2. Solution

- **`ward_room/lookup.py`.**
  - A found record's own text (a post's body; for a thread id, the opening post) is shown as stored, in sections of `SECTION_CHARS` (4,000, read_record's size) from an offset.
  - Each section opens with a line giving its characters, the total, and the next offset or the end.
  - An offset past the end, an offset that is not a whole number, an empty body and a deleted post each give one line that says so.
  - A thread's replies are listed only from the start: 400-character previews, each marked `[id8]`, under one line saying how to read a reply whole.
  - Text over `MAX_RENDER_CHARS` (now 12,000) ends with a line saying it stops there.
  - New `parse_offset` mirrors `read_record_tool._parse_offset`; a test holds the two equal.
- **ANALYZE.** Both prompts that offer the lookup gain the optional key `ward_room_lookup_offset`. `_maybe_dispatch_ward_room_lookup` copies it together with the ref.
- **QUERY.** `_query_ward_room_lookup` reads the offset from the context only, never from `params`. It passes the offset to `render_lookup`, and logs any read from an offset other than 0.
- **`ward_room/cut_notice.py`.** `READER_LINE` and `reader_line(bodies)`. The chain's activity renderer (`_sensorium_situation_ward_room_activity`) ends with `READER_LINE` when an item holds a cut notice line. The S1 notice text does not change.
- **Lookup grounding.** `WardRoomService.lookup_record` notes the record ids of a found answer for the reader who asked (`lookup.LookupGrounding`). `WardRoomService.create_post` and `create_thread` hand that author's noted ids to `MessageStore.create_post` and `ThreadManager.create_thread`, which add them to the firewall's thread context. `content_firewall.py` does not change.

Heavier designs not taken:
- A section number: the model must know the total first.
- An opaque cursor: model-written JSON would have to copy it exactly, and an offset can be range-checked.
- No sections, only a larger limit: issue items 2 and 5 require read_page-style sections and BF-1015's size.
- A reader clause inside the S1 notice: the notice also reaches the one-shot proactive think, which offers no lookup.
- Carrying the chain's grounding text through the public create calls: they are called from many modules (`ward_room_pipeline.py`, `proactive.py`, `dm/reply_pipeline.py`, the router), and any caller could pass any text.
- Grounding any stored id in the firewall: the existence of a hidden record would show in the label, and BF-1021 rejected store lookups there.
- No reply ids: a reply cut in the list could not be read whole.

## 3. Decisions

- **D1 The section is chosen by a character offset.** `ward_room_lookup_offset` is optional in both ANALYZE prompts. It is parsed by `parse_offset`, whose rules are read_record's:
  - None or a blank str is 0.
  - An int (not a bool) from 0 to 999,999,999 is itself; a float with no fraction in that range is that int; a str of 1 to 9 ASCII digits after stripping is that number.
  - Anything else is None, which reads from the start under `_BAD_OFFSET`.
  - Non-found outcomes ignore the offset.
- **D2 Size.**
  - `SECTION_CHARS = 4000`, equal to `read_record_tool.SECTION_CHARS` (a test holds them equal).
  - ANALYZE never sees the lookup's text; it runs before the lookup (`cognitive_agent.py:6640-6641`). COMPOSE has no input cap.
  - A found thread renders a section, its header lines and up to 12 reply previews: about 10,400 characters with 15-character callsigns. `MAX_RENDER_CHARS = 12000`.
  - Text over the limit ends with `_RENDER_STOP`. An incomplete search still ends with `_INCOMPLETE`, after that line.
- **D3 What is sectioned.**
  - A post id sections the post's body; a thread id sections the opening post. Both are raw, with whitespace kept, so sections joined in order are the body.
  - Titles keep the 400-character `_clip` with `...`.
  - Replies are not sectioned. From the start they are listed as before, each marked `[<first 8 characters of its id>]`, under `_REPLY_PREVIEWS`. From any other offset a thread shows `_REPLIES_LATER` instead.
- **D4 Header numbers are plain digits.** This is read_record's convention, so the next offset copies exactly. The S1 notice keeps `{:,}`. The two totals differ on purpose: the notice counts a thread's title, a newline and its body; the lookup counts the opening post.
- **D5 The reader is named once, on the chain renderer.**
  - `READER_LINE` reads `(An item that ends with [cut: ...] can be read whole with ward_room_lookup: give its post: id as ward_room_lookup_ref.)`.
  - `_sensorium_situation_ward_room_activity` appends it when `reader_line` finds `"\n[cut: "` in an item's body. A body that quotes a notice also counts; the line describes what the lookup does, so it stays true wherever it appears.
  - The line holds no id. S1's D7 conditions therefore hold without a handle. The `post:<id8>` it points to is already printed by the renderer (`:9938-9939`) and grounded for BF-922 (`_ward_room_activity` is in `composer_world_text`, `tests/test_bf922_output_grounding.py:229`).
  - The one-shot think (`:11626-11637`) is unchanged.
- **D6 Visibility is unchanged.** `_find` and `_visible` (`lookup.py:512-536`) do not change. The offset only selects characters of a match `_visible` returned, so a hidden record reads byte for byte as a missing one at any offset.
- **D7 Live evidence.** `_query_ward_room_lookup` logs `BF-1020 S2: ward_room_lookup by <agent> for <ref> read from offset <n>: <outcome>` when the parsed offset is not 0.
- **D8 Registry and architecture.**
  - One class is added: `LookupGrounding` in `ward_room/lookup.py`, with two public methods, in-memory state, no database access and no task.
  - No method is added to an existing class. `MessageStore.create_post` and `ThreadManager.create_thread` each gain a keyword-only parameter.
  - `MessageStore` and `ThreadManager` are already baselined for size on `lines` and `methods`, and `LookupGrounding` is far below both triggers. `WardRoomService` is baselined on `methods` only (`docs/development/architecture-baseline.yaml:1018-1025`): its body is 500 lines at the base, the check's limit is more than 500 (`scripts/check_architecture_principles.py:187`, `:566`), and D9's wiring adds 7 lines, so it is 507 and its row gains the `lines` trigger (block B1). The row is the reviewed record of a class that crosses the SRP trigger; D9 adds no method to it.
  - `tests/test_ad1324_srp_layout.py` pins the baseline file's LF-normalised sha256 (`ARCHITECTURE_BASELINE_SHA256`), and its header requires a reviewed baseline edit to move the pin in the same commit. Block H1 moves it from `200a0198ed35...` (the base's baseline) to `a315e2f411ea...` (the baseline with block B1 applied) and records why beside it, as that file's earlier entries do. The only other test that reads the baseline file, `tests/test_ad1270b_architecture_fitness.py`, parses it and pins no content (Absence AV9).
  - Declarations 29, store modules 75, undeclared 46 and baselined 46 stay +0 (no table, no file). srp-size 93 (the row already exists), layer-import 0 (`lookup.py` adds only standard-library imports; `service.py` already imports `lookup`), db-connect 30 and unowned-task 13 stay +0.
  - `cognitive_agent.py` imports `ward_room.cut_notice` at use, as `sub_tasks/query.py` imports the lookup. `ward_room` is not in `LAYER_MAP` (`tests/test_layer_boundaries.py:16-27`).
- **D9 The firewall grounds what a reader's lookup returned.**
  - `lookup_grounding(result)` gives, for a found answer only: `thread <thread id>` (so a `thread <hex>` citation passes the phantom check), the looked-up post's id, and the ids of the replies listed with it, each once.
    - It gives them at any offset. A section past the first lists no replies, but each is a record of the same thread that the visibility check returned.
    - Every other outcome gives nothing, including ambiguous.
  - `WardRoomService` holds them per reader in a `LookupGrounding`: in memory, for `GROUNDING_TTL_SECONDS` (3,600), at most `MAX_GROUNDED_PER_READER` (64) per reader, oldest dropped first. A found thread gives at most 13 (`1 + MAX_POSTS_SHOWN`), a found post 2.
  - The service passes the author's held ids as `grounding` to the store's create call. The store joins them to the firewall's context; with `""` the context is the base context, byte for byte.
  - The chain looks up under `_agent_id` (the agent's `id`: `cognitive_agent.py:6273`, `:6440`; read by QUERY at `query.py:434`), and its posting paths pass `author_id=agent.id` (`ward_room_pipeline.py:389`, `proactive.py:3774`, `:3857`). So reader and author are the same key.
  - What stays as it was:
    - An id the reader did not get from a found lookup is scanned as before.
    - Another author gains nothing.
    - The firewall's gating, patterns, threshold and label are unchanged.
    - A restart, or more than an hour, makes a citation be scanned as it was before D9.

## 4. Consumers

| Consumer | Effect |
|---|---|
| COMPOSE `## Ward Room Record` (`compose.py:505-513`) | Prints the new text unchanged |
| BF-922 `composer_world_text` (`compose.py:577-595`) | Grounds a found lookup's text, now including the section and reply marks |
| `test_ad1347_s4_ward_room_lookup.py` (`render_lookup(result)`, default offset 0) | Non-found texts are byte-identical. Found texts: the opening post moves to the line after `Opened by ...:`, and replies gain marks. Its asserts use `in` and line-length checks (`:126`, `:147`, `:428-430`, `:450-451`) that hold. Checked line by line in Verified |
| ANALYZE prompts and their tests | Key count +1 in each prompt |
| S1 test `test_long_posts_reach_the_proactive_context_and_its_renderer_with_their_cut_notice` | `captain_notice in rendered.splitlines()` still holds; the reader line comes after it |
| `MessageStore.create_post`, `ThreadManager.create_thread` (one src caller each: `service.py:483`, `:429`) | Take `grounding` (keyword-only, default `""`). With `""` the firewall's context is byte-identical to base |
| Content firewall (`content_firewall.py`, unchanged) | For a post by an author who looked a record up within the hour, its context also holds that record's ids |
| `test_bf921_counselor_event_delivery.py:746` (`create_autospec(MessageStore)`) | The spec gains the keyword; the test calls no create method |
| `test_ad630_leadership_feedback.py:302` (`WardRoomService.__new__`) | Calls only `get_agent_comm_stats`, which never reads `_lookup_grounding` |

## 5. Tests

22 functions, 46 cases, in `tests/test_bf1020_s2_whole_post_lookup.py`:

| Test | Cases | What it runs |
|---|---|---|
| `test_parse_offset_reads_a_whole_number_as_read_record_does` | 9 | `parse_offset` and `read_record_tool._parse_offset` agree |
| `test_parse_offset_refuses_anything_else_as_read_record_does` | 9 | -1, True, False, 4000.5, "abc", "-4", "1e3", 1e9, [4000] |
| `test_the_section_size_is_read_records` | 1 | `SECTION_CHARS == read_record_tool.SECTION_CHARS == 4000` |
| `test_a_post_within_one_section_is_shown_whole_as_stored` | 1 | Newlines and indentation kept |
| `test_a_long_post_reads_in_sections_that_name_the_next_offset` | 1 | 10,000 characters: three sections joined equal the body; offset 5 |
| `test_an_offset_at_or_past_the_end_shows_no_text_and_says_so` | 2 | 10000, 10001 |
| `test_an_offset_that_is_not_a_whole_number_reads_from_the_start_and_says_so` | 1 | None |
| `test_an_empty_body_says_it_has_no_text` | 2 | Offsets 0 and 4000 |
| `test_a_deleted_post_shows_its_flag_and_no_section` | 1 | |
| `test_a_thread_lists_marked_reply_previews_from_the_start_only` | 1 | Offset 0 vs 4000 |
| `test_text_over_the_render_cap_ends_with_the_stop_line` | 2 | Complete and incomplete |
| `test_the_reader_line_shows_only_when_an_item_is_cut` | 1 | Bodies built by `activity_text` |
| `test_the_reader_line_cites_no_id` | 1 | BF-922's `cited_ids` and `shown_hex_runs` are empty; no `thread` |
| `test_a_found_answer_grounds_its_ids_for_its_reader_only` | 1 | Thread and post answers give their ids once; another reader is given `""` |
| `test_an_answer_that_found_no_single_record_grounds_nothing` | 5 | ambiguous (with two matches), not_found, invalid_ref, refused, unavailable |
| `test_lookup_grounding_forgets_after_its_window_and_holds_at_most_its_bound` | 1 | Injected clock: held at the window's edge, gone after it; 70 ids keep the last 64 |
| `test_a_long_post_is_read_whole_in_sections_by_a_member_and_not_found_for_anyone_else` | 1 | Real store and real QUERY operation: sections join to the body; a `params` offset is ignored; a non-member sees exactly the missing-id answer; the log line |
| `test_a_pruned_long_post_reads_in_the_same_sections` | 1 | Real prune, then archive scan, then sections |
| `test_an_offset_named_in_analyze_reaches_compose_as_that_section` | 1 | Real agent, executor, QUERY and store: ANALYZE's offset reaches COMPOSE's prompt as that section |
| `test_a_cut_item_in_the_proactive_context_names_the_reader_and_its_post_id_reads_it_whole` | 1 | Real store, then `_gather_context`, then the chain renderer (reader line and `post:<id8>`), then the QUERY lookup of that id: the whole body |
| `test_ids_a_lookup_returned_are_grounded_when_its_reader_cites_them_elsewhere` | 2 | Real store and real firewall; reply and new thread: the reader's citation is unlabelled; the same text by an author who did not look it up is labelled (premise); one looked-up id plus two invented ids is labelled |
| `test_a_reply_that_cites_ids_its_chain_looked_up_is_stored_with_no_label` | 1 | Real agent, executor, QUERY and store: the chain's lookup is noted under the agent's id, and the post by `agent.id` citing two reply marks is stored as written |

The unit tests render hand-built `LookupResult`s. The integration tests use `WardRoomService` on `tmp_path`. No LLM runs and no test sleeps.

## 6. Implementation

### Section 1: `src/probos/ward_room/lookup.py`

**L1**

SEARCH:
```
matches are listed. The newest ``MAX_ARCHIVE_FILES`` files, ``MAX_ARCHIVE_BYTES`` read in
all and ``MAX_LINE_BYTES`` per record, its newline included; ``MAX_RENDER_CHARS`` of text.
A search that stops at a bound says so. Read-only: it writes nothing and emits no event.
"""
```
REPLACE:
```
matches are listed. The newest ``MAX_ARCHIVE_FILES`` files, ``MAX_ARCHIVE_BYTES`` read in
all and ``MAX_LINE_BYTES`` per record, its newline included; ``MAX_RENDER_CHARS`` of text.
A search that stops at a bound says so. Read-only: it writes nothing and emits no event.

BF-1020 S2 (#1931): a found record's own text (a post's body, or a thread's opening post) is
shown as stored, in sections of ``SECTION_CHARS`` characters from an offset, each opened by a
line that gives its characters, the total and the offset of the next section. A thread's
replies are listed from the start only, each cut to ``MAX_BODY_CHARS`` and marked with the
first 8 characters of its id, so any one of them can be looked up whole. Text over
``MAX_RENDER_CHARS`` ends with a line that says it stops there. The offset only picks
characters of a record the visibility check already returned.
``lookup_grounding`` and ``LookupGrounding`` keep, in memory only, the ids a found answer gave
its reader, which ``WardRoomService`` adds to the content firewall's context for that reader's posts.
"""
```

**L2**

SEARCH:
```
MAX_POSTS_SHOWN = 12
MAX_BODY_CHARS = 400
MAX_RENDER_CHARS = 2000
```
REPLACE:
```
MAX_POSTS_SHOWN = 12
MAX_BODY_CHARS = 400
#: BF-1020 S2: a section, a thread's header lines and 12 reply previews come to about 10,400 characters.
MAX_RENDER_CHARS = 12000
#: BF-1020 S2: characters of a record's own text per lookup; read_record's section size (a test holds the two equal).
SECTION_CHARS = 4000
#: BF-1020 S2: the largest offset taken, as read_record takes it.
MAX_OFFSET = 999_999_999
#: BF-1020 S2: seconds the ids of a found record stay grounded for its reader's posts (LookupGrounding).
GROUNDING_TTL_SECONDS = 3600.0
#: BF-1020 S2: the most ids LookupGrounding holds per reader; a found thread gives at most 1 + MAX_POSTS_SHOWN.
MAX_GROUNDED_PER_READER = 64
```

**L3**

SEARCH:
```
_INCOMPLETE = (
    "The search stopped at a size limit or an unreadable record, so another matching record may exist."
)
```
REPLACE:
```
_INCOMPLETE = (
    "The search stopped at a size limit or an unreadable record, so another matching record may exist."
)
# BF-1020 S2 (#1931): the lines around a record's own text. {what} is "post" or "thread's opening post".
_SECTION_WHOLE = "[All {total} characters of this {what} follow.]"
_SECTION_MORE = (
    "[Characters {start} to {end} of {total} of this {what}. More follows: to read the next section, look it "
    "up again with ward_room_lookup_offset {end}.]"
)
_SECTION_END = "[Characters {start} to {end} of {total} of this {what}; this section reaches its end.]"
_SECTION_EMPTY = "[This {what} has no text.]"
_SECTION_PAST_END = (
    "[ward_room_lookup_offset {offset} is at or past the end of this {what} ({total} characters), so no text "
    "is shown. Leave ward_room_lookup_offset out to read from the start.]"
)
_BAD_OFFSET = "[ward_room_lookup_offset must be a whole number of 0 or more, so this reads from the start.]"
_REPLY_PREVIEWS = (
    f"Each reply shows up to {MAX_BODY_CHARS} characters, and one that ends with ... is cut. Look up the id in "
    "its brackets to read it whole."
)
_REPLIES_LATER = "{count} replies; they are listed when this thread is looked up from the start."
_RENDER_STOP = "[The lookup's text stops here at its size limit; the rest is not shown.]"
_OFFSET_RE = re.compile(r"[0-9]{1,9}")
```

**L4**

SEARCH:
```
    text = ref.strip().lower().removeprefix("#")
    return text if _REF_RE.fullmatch(text) is not None else None
```
REPLACE:
```
    text = ref.strip().lower().removeprefix("#")
    return text if _REF_RE.fullmatch(text) is not None else None


def parse_offset(raw: object) -> int | None:
    """BF-1020 S2: the section offset ANALYZE asked for, in characters, or None when it is not a whole number.

    None or a blank str is 0. An int (not a bool) of 0 to ``MAX_OFFSET``, a float with no fraction in that range, or
    a str of 1 to 9 digits after stripping is that number. Anything else is None. The rules are
    ``tools/read_record_tool._parse_offset``'s; a test holds the two equal.
    """
    if raw is None:
        return 0
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if 0 <= raw <= MAX_OFFSET else None
    if isinstance(raw, float):
        return int(raw) if raw.is_integer() and 0 <= raw <= MAX_OFFSET else None
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return 0
        if _OFFSET_RE.fullmatch(stripped):
            return int(stripped)
    return None
```

**L5**

SEARCH:
```
def render_lookup(result: LookupResult) -> str:
    """The chain's text for ``result``: the record, or one line saying why there is none.

    "Not found" reads the same whether the record is absent or not visible to the asker.
    """
    if result.outcome == LOOKUP_FOUND:
        text = "\n".join([_FRAME, *_match_lines(result.matches[0])])
    elif result.outcome == LOOKUP_AMBIGUOUS:
        more = len(result.matches) - MAX_LISTED
        text = "\n".join([
            f"More than one Ward Room thread or post you can see starts with {result.ref}; "
            "look it up again with more of its id:",
            *(_summary_line(match) for match in result.matches[:MAX_LISTED]),
            *([f"- and {more} more you can see"] if more > 0 else []),
        ])
    elif result.outcome == LOOKUP_NOT_FOUND:
        text = f"No Ward Room thread or post with id {result.ref} that you can see is in the Ward Room or its archive."
    elif result.outcome == LOOKUP_INVALID_REF:
        text = f"'{result.ref}' is not a Ward Room id: give 8 to 36 characters of a thread or post id, such as 51d91a7d."
    elif result.outcome == LOOKUP_REFUSED:
        text = "The Ward Room lookup could not confirm who is asking, so it returned nothing."
    else:
        text = "The Ward Room is not available, so the lookup returned nothing."
    if result.complete:
        return text[:MAX_RENDER_CHARS]
    return text[: MAX_RENDER_CHARS - len(_INCOMPLETE) - 1] + "\n" + _INCOMPLETE
```
REPLACE:
```
def render_lookup(result: LookupResult, offset: int | None = 0) -> str:
    """The chain's text for ``result``: the record, or one line saying why there is none.

    "Not found" reads the same whether the record is absent or not visible to the asker. BF-1020 S2: ``offset``, an
    int of 0 or more, picks the section of a found record's own text (see ``_section_lines``); None stands for an
    asked offset that ``parse_offset`` refused, and the section then reads from the start under a line that says so.
    Other outcomes show no section. Text longer than ``MAX_RENDER_CHARS`` ends with ``_RENDER_STOP`` in place of its
    rest, and an incomplete search still ends with ``_INCOMPLETE``.
    """
    if result.outcome == LOOKUP_FOUND:
        text = "\n".join([_FRAME, *_match_lines(result.matches[0], offset)])
    elif result.outcome == LOOKUP_AMBIGUOUS:
        more = len(result.matches) - MAX_LISTED
        text = "\n".join([
            f"More than one Ward Room thread or post you can see starts with {result.ref}; "
            "look it up again with more of its id:",
            *(_summary_line(match) for match in result.matches[:MAX_LISTED]),
            *([f"- and {more} more you can see"] if more > 0 else []),
        ])
    elif result.outcome == LOOKUP_NOT_FOUND:
        text = f"No Ward Room thread or post with id {result.ref} that you can see is in the Ward Room or its archive."
    elif result.outcome == LOOKUP_INVALID_REF:
        text = f"'{result.ref}' is not a Ward Room id: give 8 to 36 characters of a thread or post id, such as 51d91a7d."
    elif result.outcome == LOOKUP_REFUSED:
        text = "The Ward Room lookup could not confirm who is asking, so it returned nothing."
    else:
        text = "The Ward Room is not available, so the lookup returned nothing."
    tail = "" if result.complete else "\n" + _INCOMPLETE
    room = MAX_RENDER_CHARS - len(tail)
    if len(text) > room:
        text = text[: room - len(_RENDER_STOP) - 1] + "\n" + _RENDER_STOP
    return text + tail
```

**L6**

SEARCH:
```
def _match_lines(match: LookupMatch) -> list[str]:
    found = match.candidate
    if found.source == SOURCE_LIVE:
        where = "the live Ward Room"
    elif found.pruned_at is not None:
        where = f"the Ward Room archive (pruned {_utc(found.pruned_at)})"
    else:
        where = "the Ward Room archive"
    if found.kind == KIND_POST:
        return [
            f"Post {found.matched_post_id} in thread {found.thread_id}, #{match.channel_name}, from {where}.",
            f"Thread title: {_clip(found.title, MAX_BODY_CHARS)}",
            *(_post_line(post) for post in found.posts),
        ]
    if found.post_count > len(found.posts):
        replies = f"{found.post_count} replies; the last {len(found.posts)}:"
    else:
        replies = f"{found.post_count} replies:"
    return [
        f"Thread {found.thread_id}, #{match.channel_name}, from {where}.",
        f"Title: {_clip(found.title, MAX_BODY_CHARS)}",
        f"Opened by {_who(found.author_callsign, found.author_id)} at {_utc(found.created_at)}: "
        f"{_clip(found.body, MAX_BODY_CHARS)}",
        replies,
        *(_post_line(post) for post in found.posts),
    ]
```
REPLACE:
```
def _match_lines(match: LookupMatch, offset: int | None) -> list[str]:
    found = match.candidate
    if found.source == SOURCE_LIVE:
        where = "the live Ward Room"
    elif found.pruned_at is not None:
        where = f"the Ward Room archive (pruned {_utc(found.pruned_at)})"
    else:
        where = "the Ward Room archive"
    if found.kind == KIND_POST:
        lines = [
            f"Post {found.matched_post_id} in thread {found.thread_id}, #{match.channel_name}, from {where}.",
            f"Thread title: {_clip(found.title, MAX_BODY_CHARS)}",
        ]
        for post in found.posts:
            lines.extend(_whole_post_lines(post, offset))
        return lines
    lines = [
        f"Thread {found.thread_id}, #{match.channel_name}, from {where}.",
        f"Title: {_clip(found.title, MAX_BODY_CHARS)}",
        f"Opened by {_who(found.author_callsign, found.author_id)} at {_utc(found.created_at)}:",
        *_section_lines(found.body, offset, "thread's opening post"),
    ]
    if offset:  # BF-1020 S2: a later section of the opening post; the replies are listed with the first one
        return [*lines, _REPLIES_LATER.format(count=found.post_count)]
    if found.post_count > len(found.posts):
        lines.append(f"{found.post_count} replies; the last {len(found.posts)}:")
    else:
        lines.append(f"{found.post_count} replies:")
    if found.posts:
        lines.append(_REPLY_PREVIEWS)
    return [*lines, *(_post_line(post) for post in found.posts)]
```

**L7**

SEARCH:
```
def _post_line(post: LookupPost) -> str:
    who = _who(post.author_callsign, post.author_id)
    if post.deleted:
        reason = f": {_clip(post.delete_reason, 120)}" if post.delete_reason else ""
        return f"- {who} at {_utc(post.created_at)}: [deleted{reason}]"
    return f"- {who} at {_utc(post.created_at)}: {_clip(post.body, MAX_BODY_CHARS)}"
```
REPLACE:
```
def _post_line(post: LookupPost) -> str:
    """One reply in a list: the first 8 characters of its id in brackets (BF-1020 S2), who, when, and its body cut."""
    who = _who(post.author_callsign, post.author_id)
    mark = f"[{post.post_id[:8]}] " if post.post_id else ""
    if post.deleted:
        reason = f": {_clip(post.delete_reason, 120)}" if post.delete_reason else ""
        return f"- {mark}{who} at {_utc(post.created_at)}: [deleted{reason}]"
    return f"- {mark}{who} at {_utc(post.created_at)}: {_clip(post.body, MAX_BODY_CHARS)}"


def _whole_post_lines(post: LookupPost, offset: int | None) -> list[str]:
    """BF-1020 S2: the looked-up post: who wrote it and when, then one section of its body.

    A deleted post shows its flag line (``_post_line``) and no section.
    """
    if post.deleted:
        return [_post_line(post)]
    return [
        f"From {_who(post.author_callsign, post.author_id)} at {_utc(post.created_at)}:",
        *_section_lines(post.body, offset, "post"),
    ]


def _section_lines(text: str, offset: int | None, what: str) -> list[str]:
    """BF-1020 S2: the line that places one section of ``text``, then the section as stored (whitespace kept).

    The section is ``SECTION_CHARS`` characters from ``offset``, or fewer at the end. None reads from 0 after
    ``_BAD_OFFSET``. An empty ``text``, or an offset at or past its end, gives one line and no text. ``what`` names
    the text in the lines: "post" or "thread's opening post".
    """
    lead = [] if offset is not None else [_BAD_OFFSET]
    start = offset or 0
    total = len(text)
    if total == 0:
        return [*lead, _SECTION_EMPTY.format(what=what)]
    if start >= total:
        return [*lead, _SECTION_PAST_END.format(offset=start, what=what, total=total)]
    end = min(start + SECTION_CHARS, total)
    if start == 0 and end == total:
        place = _SECTION_WHOLE.format(total=total, what=what)
    elif end < total:
        place = _SECTION_MORE.format(start=start, end=end, total=total, what=what)
    else:
        place = _SECTION_END.format(start=start, end=end, total=total, what=what)
    return [*lead, place, text[start:end]]
```

**L8**

SEARCH:
```
import math
import re
from dataclasses import dataclass
```
REPLACE:
```
import math
import re
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
```

**L9**

SEARCH:
```
class WardRoomRecordLookup:
```
REPLACE:
```
def lookup_grounding(result: LookupResult) -> tuple[str, ...]:
    """BF-1020 S2 (#1931): what a found answer gave its reader to cite, for the content firewall's context.

    ``thread <thread id>`` (so a ``thread <hex>`` citation is grounded as well as the id), the looked-up post's id
    and the ids of the replies listed with the record, each once. They are given at any offset, though a section past
    the first lists no replies: each is a record of the same thread that the visibility check returned. Every other
    outcome gives nothing, the ambiguous one included.
    """
    if result.outcome != LOOKUP_FOUND or not result.matches:
        return ()
    found = result.matches[0].candidate
    ids = (f"thread {found.thread_id}", found.matched_post_id, *(post.post_id for post in found.posts))
    return tuple(dict.fromkeys(record_id for record_id in ids if record_id))


class LookupGrounding:
    """BF-1020 S2 (#1931): the record ids each reader's found lookups returned, held in memory for the firewall.

    BF-922 grounds an id the chain cites on the text the lookup returned. The content firewall (AD-529) grounds a
    post on the destination thread's last 5 bodies, or a new thread's title, which hold no Ward Room ids.
    ``WardRoomService`` notes each found answer for the reader who asked and adds that reader's ids to the firewall's
    context when the same id posts. An id is held for ``GROUNDING_TTL_SECONDS``, at most ``MAX_GROUNDED_PER_READER``
    per reader, oldest dropped first; a restart forgets them, and a post that cites them after that is scanned as it
    was before this class.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._held: dict[str, deque[tuple[float, str]]] = {}

    def note(self, reader_id: str, ids: tuple[str, ...]) -> None:
        """Hold ``ids`` for ``reader_id``."""
        if not ids:  # every outcome but found (a refused blank asker included): nothing to hold, no entry made
            return
        now = self._clock()
        held = self._held.setdefault(reader_id, deque(maxlen=MAX_GROUNDED_PER_READER))
        held.extend((now, record_id) for record_id in ids)

    def grounding_text(self, reader_id: str) -> str:
        """The ids held for ``reader_id`` that were noted within ``GROUNDING_TTL_SECONDS``, space-separated, or ""."""
        held = self._held.get(reader_id)
        if not held:  # an author who has looked nothing up: every ordinary post
            return ""
        cutoff = self._clock() - GROUNDING_TTL_SECONDS
        while held and held[0][0] < cutoff:  # a post made more than the window after the lookup
            held.popleft()
        return " ".join(dict.fromkeys(record_id for _, record_id in held))


class WardRoomRecordLookup:
```

### Section 1a: `src/probos/ward_room/service.py`

**V1**

SEARCH:
```
from probos.ward_room.lookup import LookupResult, WardRoomRecordLookup
```
REPLACE:
```
from probos.ward_room.lookup import LookupGrounding, LookupResult, WardRoomRecordLookup, lookup_grounding
```

**V2**

SEARCH:
```
        self._archive_dir: Any = None  # AD-1347 S4: where the prune writes its archive; set by start_prune_loop
```
REPLACE:
```
        self._archive_dir: Any = None  # AD-1347 S4: where the prune writes its archive; set by start_prune_loop
        self._lookup_grounding = LookupGrounding()  # BF-1020 S2: the ids each reader's found lookups returned
```

**V3**

SEARCH:
```
        return await self._threads.create_thread(
            channel_id, author_id, title, body, author_callsign, thread_mode, max_responders,
        )
```
REPLACE:
```
        return await self._threads.create_thread(
            channel_id, author_id, title, body, author_callsign, thread_mode, max_responders,
            grounding=self._lookup_grounding.grounding_text(author_id),
        )
```

**V4**

SEARCH:
```
        return await lookup.lookup(requester_id, ref, archive_dir=self._archive_dir)
```
REPLACE:
```
        result = await lookup.lookup(requester_id, ref, archive_dir=self._archive_dir)
        self._lookup_grounding.note(requester_id, lookup_grounding(result))  # BF-1020 S2: for this reader's posts
        return result
```

**V5**

SEARCH:
```
        return await self._messages.create_post(thread_id, author_id, body, parent_id, author_callsign)
```
REPLACE:
```
        return await self._messages.create_post(
            thread_id, author_id, body, parent_id, author_callsign,
            grounding=self._lookup_grounding.grounding_text(author_id),
        )
```

### Section 1b: `src/probos/ward_room/messages.py`

**X1**

SEARCH:
```
    async def create_post(
        self, thread_id: str, author_id: str, body: str,
        parent_id: str | None = None, author_callsign: str = "",
    ) -> WardRoomPost:
```
REPLACE:
```
    async def create_post(
        self, thread_id: str, author_id: str, body: str,
        parent_id: str | None = None, author_callsign: str = "",
        *, grounding: str = "",
    ) -> WardRoomPost:
```

**X2**

SEARCH:
```
            _scan = self._content_firewall.scan_post(
                author_id=author_id, body=body, thread_context=_thread_ctx,
            )
```
REPLACE:
```
            # BF-1020 S2: ``grounding`` holds the ids the author's own found lookups returned (``LookupGrounding``);
            # it is "" for an author who looked nothing up, and the context is then the bodies alone.
            _scan = self._content_firewall.scan_post(
                author_id=author_id, body=body,
                thread_context=" ".join(part for part in (_thread_ctx, grounding) if part),
            )
```

### Section 1c: `src/probos/ward_room/threads.py`

**Y1**

SEARCH:
```
        author_callsign: str = "",
        thread_mode: str = "discuss",
        max_responders: int = 0,
    ) -> WardRoomThread:
        """Create thread in channel and return it once its commit completed.
```
REPLACE:
```
        author_callsign: str = "",
        thread_mode: str = "discuss",
        max_responders: int = 0,
        *,
        grounding: str = "",
    ) -> WardRoomThread:
        """Create thread in channel and return it once its commit completed.
```

**Y2**

SEARCH:
```
            # Thread context for new threads = title only
            _thread_ctx = title or ""
            _scan = self._content_firewall.scan_post(
                author_id=author_id, body=body, thread_context=_thread_ctx,
            )
```
REPLACE:
```
            # Thread context for new threads = the title and the ids the author's own found lookups returned
            # (BF-1020 S2, ``LookupGrounding``); "" leaves the title alone.
            _thread_ctx = title or ""
            _scan = self._content_firewall.scan_post(
                author_id=author_id, body=body,
                thread_context=" ".join(part for part in (_thread_ctx, grounding) if part),
            )
```

### Section 1d: `docs/development/architecture-baseline.yaml`

**B1**

SEARCH:
```
  key: probos.ward_room.service::WardRoomService
  triggers:
  - methods
```
REPLACE:
```
  key: probos.ward_room.service::WardRoomService
  triggers:
  - lines
  - methods
```

### Section 1e: `tests/test_ad1324_srp_layout.py`

**H1**

SEARCH:
```
# 02ec8781458e100a185f9fc86f13ec4c3f61c8c92ba19d7745053ead2e6379c3.
ARCHITECTURE_BASELINE_SHA256 = "200a0198ed357a207c5ad3161cb6b67f01d760a464c1886110cb6e84aec0c7e9"
```
REPLACE:
```
# 02ec8781458e100a185f9fc86f13ec4c3f61c8c92ba19d7745053ead2e6379c3.
# BF-1020 S2 (#1931) added the lines trigger to the WardRoomService srp-size row: its class body is 500 lines and
# the lookup grounding wiring takes it to 507 (the trigger is more than 500); the architecture checker requires the
# row and its pin to follow in the same commit. The pin before BF-1020 S2 was
# 200a0198ed357a207c5ad3161cb6b67f01d760a464c1886110cb6e84aec0c7e9.
ARCHITECTURE_BASELINE_SHA256 = "a315e2f411ea4f03b978bb1d651292df2e945db9fbb498616cec9a0891ee69ef"
```

### Section 2: `src/probos/ward_room/cut_notice.py`

**N1**

SEARCH:
```
notebook read-back notice ends with (``proactive._READ_BACK_REST``). The notice names no reader: ``ward_room_lookup``
(``ward_room/lookup.py``) shows a post up to ``MAX_BODY_CHARS`` (400) characters, fewer than this context shows.
"""
```
REPLACE:
```
notebook read-back notice ends with (``proactive._READ_BACK_REST``). The notice names no reader, because it also
reaches the one-shot proactive think, which offers none. BF-1020 S2: ``ward_room_lookup`` (``ward_room/lookup.py``)
reads a post whole in sections, and the chain's activity section, whose ANALYZE step offers that lookup, ends with
:data:`READER_LINE` when an item in it is cut (:func:`reader_line`).
"""
```

**N2**

SEARCH:
```
from collections.abc import Mapping
from typing import Any
```
REPLACE:
```
from collections.abc import Iterable, Mapping
from typing import Any
```

**N3**

SEARCH:
```
_ACTIVITY_CUT = "[cut: {counts} of this {kind}; the rest is not shown here.]"
_PREVIEW_CUT = "[preview: {counts} of your post; the rest is not shown here.]"
```
REPLACE:
```
_ACTIVITY_CUT = "[cut: {counts} of this {kind}; the rest is not shown here.]"
_PREVIEW_CUT = "[preview: {counts} of your post; the rest is not shown here.]"
#: BF-1020 S2: how an activity item's notice line starts inside the item's text (it always follows a newline).
_NOTICE_LINE_START = "\n[cut: "
#: BF-1020 S2: the chain's activity section ends with this line when an item in it is cut. It names no id.
READER_LINE = (
    "(An item that ends with [cut: ...] can be read whole with ward_room_lookup: give its post: id as "
    "ward_room_lookup_ref.)"
)
```

**N4**

SEARCH:
```
    kind = "thread" if item.get("type") == "thread" else "post"
    return f"{head}{shown}\n" + _ACTIVITY_CUT.format(counts=counts, kind=kind)
```
REPLACE:
```
    kind = "thread" if item.get("type") == "thread" else "post"
    return f"{head}{shown}\n" + _ACTIVITY_CUT.format(counts=counts, kind=kind)


def reader_line(bodies: Iterable[object]) -> str:
    """BF-1020 S2 (#1931): :data:`READER_LINE` when one of ``bodies`` holds a cut notice line, else "".

    A body is an activity item's text as :func:`activity_text` builds it, where a notice is always its own line. A
    body that is not a str holds none. A body that quotes a notice line also counts: the line says only what the
    lookup does for an item that ends with a notice, so it holds wherever it is shown.
    """
    return READER_LINE if any(type(body) is str and _NOTICE_LINE_START in body for body in bodies) else ""
```

### Section 3: `src/probos/cognitive/sub_tasks/query.py`

**Q1**

SEARCH:
```
    Reads ``ward_room_lookup_ref`` (ANALYZE names it; ``_maybe_dispatch_ward_room_lookup``
    copies it here) and the asking agent from ``_agent_id`` only: a ``params`` agent id is
    never the asker. The Ward Room decides what the agent may see. Returns
```
REPLACE:
```
    Reads ``ward_room_lookup_ref`` (ANALYZE names it; ``_maybe_dispatch_ward_room_lookup``
    copies it here) and the asking agent from ``_agent_id`` only: a ``params`` agent id is
    never the asker. BF-1020 S2: ``ward_room_lookup_offset``, copied with the ref, picks the
    section of the record's own text; it too is read from the context only. The Ward Room
    decides what the agent may see. Returns
```

**Q2**

SEARCH:
```
    ref = _ctx(context, "ward_room_lookup_ref")
    if not isinstance(ref, str) or not ref.strip():
        return {"ward_room_lookup": ""}
    from probos.ward_room.lookup import LOOKUP_UNAVAILABLE, LookupResult, render_lookup
```
REPLACE:
```
    ref = _ctx(context, "ward_room_lookup_ref")
    if not isinstance(ref, str) or not ref.strip():
        return {"ward_room_lookup": ""}
    from probos.ward_room.lookup import LOOKUP_UNAVAILABLE, LookupResult, parse_offset, render_lookup

    # BF-1020 S2 (#1931): the section ANALYZE asked for, from the context only (never ``params``).
    offset = parse_offset(context.get("ward_room_lookup_offset"))
```

**Q3**

SEARCH:
```
            logger.warning("AD-1347: ward_room_lookup failed for agent %s", requester, exc_info=True)
            result = LookupResult(LOOKUP_UNAVAILABLE, "")
    return {"ward_room_lookup": render_lookup(result), "ward_room_lookup_outcome": result.outcome}
```
REPLACE:
```
            logger.warning("AD-1347: ward_room_lookup failed for agent %s", requester, exc_info=True)
            result = LookupResult(LOOKUP_UNAVAILABLE, "")
    rendered = render_lookup(result, offset)
    if offset != 0:  # BF-1020 S2: a later section, or an offset parse_offset refused (None), for the live check
        logger.info(
            "BF-1020 S2: ward_room_lookup by %s for %r read from offset %s: %s", requester, ref, offset, result.outcome,
        )
    return {"ward_room_lookup": rendered, "ward_room_lookup_outcome": result.outcome}
```

### Section 4: `src/probos/cognitive/sub_tasks/analyze.py`

**A1** (thread analysis)

SEARCH:
```
        f"9. **ward_room_lookup_ref** (optional): If intended_actions contains\n"
        f"   \"ward_room_lookup\", the thread or post id. Omit or set to null\n"
        f"   when ward_room_lookup is not in intended_actions. (AD-1347)\n"
        f"{_format_trigger_awareness(context)}\n"
        f"Return a JSON object with these 9 keys (oracle_query_text and ward_room_lookup_ref optional). No other text."
```
REPLACE:
```
        f"9. **ward_room_lookup_ref** (optional): If intended_actions contains\n"
        f"   \"ward_room_lookup\", the thread or post id. Omit or set to null\n"
        f"   when ward_room_lookup is not in intended_actions. (AD-1347)\n"
        f"10. **ward_room_lookup_offset** (optional): With ward_room_lookup_ref,\n"
        f"   the offset a looked-up section's header names, to read the next\n"
        f"   section of a long post. Omit it to read from the start. (BF-1020)\n"
        f"{_format_trigger_awareness(context)}\n"
        f"Return a JSON object with these 10 keys (oracle_query_text, ward_room_lookup_ref and "
        f"ward_room_lookup_offset optional). No other text."
```

**A2** (situation review)

SEARCH:
```
        "8. **ward_room_lookup_ref** (optional): If intended_actions contains\n"
        "   \"ward_room_lookup\", the thread or post id. Omit or set to null\n"
        "   when ward_room_lookup is not in intended_actions. (AD-1347)\n"
        f"{_format_trigger_awareness(context)}\n"
        "Return a JSON object with these 8 keys (oracle_query_text and ward_room_lookup_ref optional). No other text."
```
REPLACE:
```
        "8. **ward_room_lookup_ref** (optional): If intended_actions contains\n"
        "   \"ward_room_lookup\", the thread or post id. Omit or set to null\n"
        "   when ward_room_lookup is not in intended_actions. (AD-1347)\n"
        "9. **ward_room_lookup_offset** (optional): With ward_room_lookup_ref,\n"
        "   the offset a looked-up section's header names, to read the next\n"
        "   section of a long post. Omit it to read from the start. (BF-1020)\n"
        f"{_format_trigger_awareness(context)}\n"
        "Return a JSON object with these 9 keys (oracle_query_text, ward_room_lookup_ref and "
        "ward_room_lookup_offset optional). No other text."
```

### Section 5: `src/probos/cognitive/cognitive_agent.py`

**C1**

SEARCH:
```
        ref = ""
        for r in reversed(triage_results):
            if r.sub_task_type == SubTaskType.ANALYZE and r.success and r.result:
                raw_ref = r.result.get("ward_room_lookup_ref")
                ref = raw_ref.strip() if isinstance(raw_ref, str) else ""
                break
        if not ref:
            return
        observation["ward_room_lookup_ref"] = ref
        observation["_ward_room_lookup_fired"] = True
```
REPLACE:
```
        ref = ""
        offset: object = None
        for r in reversed(triage_results):
            if r.sub_task_type == SubTaskType.ANALYZE and r.success and r.result:
                raw_ref = r.result.get("ward_room_lookup_ref")
                ref = raw_ref.strip() if isinstance(raw_ref, str) else ""
                # BF-1020 S2 (#1931): the section asked for, from the same ANALYZE result; the lookup parses it.
                offset = r.result.get("ward_room_lookup_offset")
                break
        if not ref:
            return
        observation["ward_room_lookup_ref"] = ref
        observation["ward_room_lookup_offset"] = offset
        observation["_ward_room_lookup_fired"] = True
```

**C2**

SEARCH:
```
            wr_lines.append(
                f"  - {prefix}{ids}{score_str} {a.get('author', '?')}{channel}: "
                f"{a.get('body', '?')}"
            )
        return "\n".join(wr_lines)
```
REPLACE:
```
            wr_lines.append(
                f"  - {prefix}{ids}{score_str} {a.get('author', '?')}{channel}: "
                f"{a.get('body', '?')}"
            )
        # BF-1020 S2 (#1931): when an item here is cut, one line names the read that shows it whole.
        from probos.ward_room.cut_notice import reader_line  # at use, as sub_tasks/query.py imports the lookup

        line = reader_line(item.get("body") for item in wr_activity)
        if line:
            wr_lines.append(line)
        return "\n".join(wr_lines)
```

### Section 6: existing tests (ANALYZE key counts)

**T1** `tests/test_ad645_composition_briefs.py`

SEARCH:
```
        assert "tone" in user
        assert "sources_to_draw_on" in user
        assert "8 keys" in user  # AD-1347 S4: was 7; the optional ward_room_lookup_ref joined
```
REPLACE:
```
        assert "tone" in user
        assert "sources_to_draw_on" in user
        assert "9 keys" in user  # AD-1347 S4: was 7, then 8; BF-1020 S2: the optional ward_room_lookup_offset joined
```

**T2** `tests/test_ad645_composition_briefs.py`

SEARCH:
```
        assert "tone" in user
        assert "sources_to_draw_on" in user
        assert "9 keys" in user  # AD-1347 S4: was 8; the optional ward_room_lookup_ref joined
```
REPLACE:
```
        assert "tone" in user
        assert "sources_to_draw_on" in user
        assert "10 keys" in user  # AD-1347 S4: was 8, then 9; BF-1020 S2: the optional ward_room_lookup_offset joined
```

**T3** `tests/test_ad643a_intent_routing.py`

SEARCH:
```
    def test_situation_review_says_6_keys(self):
        """Situation review prompt says '8 keys' (AD-696 oracle_query_text; AD-1347 S4 ward_room_lookup_ref, both optional)."""
        from probos.cognitive.sub_tasks.analyze import _build_situation_review_prompt
        _, user = _build_situation_review_prompt(
            {"context": "test"}, [], "TestAgent", "Science",
        )
        assert "8 keys" in user  # AD-1347 S4: was 7; the optional ward_room_lookup_ref joined

    def test_thread_analysis_says_7_keys(self):
        """Thread analysis prompt says '9 keys' (AD-696 oracle_query_text; AD-1347 S4 ward_room_lookup_ref, both optional)."""
        from probos.cognitive.sub_tasks.analyze import _build_thread_analysis_prompt
        _, user = _build_thread_analysis_prompt(
            {"context": "test", "params": {}}, [], "TestAgent", "Science",
        )
        assert "9 keys" in user  # AD-1347 S4: was 8; the optional ward_room_lookup_ref joined
```
REPLACE:
```
    def test_situation_review_says_6_keys(self):
        """Situation review prompt says '9 keys' (AD-696 oracle_query_text; AD-1347 S4 ward_room_lookup_ref; BF-1020 S2 ward_room_lookup_offset; all optional)."""
        from probos.cognitive.sub_tasks.analyze import _build_situation_review_prompt
        _, user = _build_situation_review_prompt(
            {"context": "test"}, [], "TestAgent", "Science",
        )
        assert "9 keys" in user  # AD-1347 S4: was 7, then 8; BF-1020 S2: the optional ward_room_lookup_offset joined

    def test_thread_analysis_says_7_keys(self):
        """Thread analysis prompt says '10 keys' (AD-696 oracle_query_text; AD-1347 S4 ward_room_lookup_ref; BF-1020 S2 ward_room_lookup_offset; all optional)."""
        from probos.cognitive.sub_tasks.analyze import _build_thread_analysis_prompt
        _, user = _build_thread_analysis_prompt(
            {"context": "test", "params": {}}, [], "TestAgent", "Science",
        )
        assert "10 keys" in user  # AD-1347 S4: was 8, then 9; BF-1020 S2: the optional ward_room_lookup_offset joined
```

**T4** `tests/test_ad1347_s4_chain_lookup.py`

SEARCH:
```
    for user in (thread_user, situation_user):
        assert '"ward_room_lookup"' in user and "ward_room_lookup_ref" in user
    assert "9 keys" in thread_user and "8 keys" in situation_user
```
REPLACE:
```
    for user in (thread_user, situation_user):
        assert '"ward_room_lookup"' in user and "ward_room_lookup_ref" in user
        assert "ward_room_lookup_offset" in user  # BF-1020 S2 (#1931): the section to read
    assert "10 keys" in thread_user and "9 keys" in situation_user  # BF-1020 S2: the optional offset joined
```

### Section 7: new tests

CREATE: `tests/test_bf1020_s2_whole_post_lookup.py`

```python
"""BF-1020 S2 (#1931): a Ward Room post read whole by id, in sections, through ward_room_lookup.

The unit tests render hand-built lookup results. The integration tests use a real WardRoomService on tmp_path, the
real QUERY operation, a real CognitiveAgent with a real SubTaskExecutor (ANALYZE and COMPOSE are stand-ins with no
model call, as in tests/test_ad1347_s4_chain_lookup.py) and the real proactive context. No LLM runs and no test waits
on the clock.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive.circuit_breaker import CognitiveCircuitBreaker
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.output_grounding import cited_ids, shown_hex_runs
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_user_prompt
from probos.cognitive.sub_tasks.query import QueryHandler, _query_ward_room_lookup
from probos.config_models.crew import WardRoomConfig
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.substrate.agent import BaseAgent
from probos.tools import read_record_tool
from probos.ward_room.content_firewall import ContentFirewall
from probos.ward_room.cut_notice import READER_LINE, activity_text, reader_line
from probos.ward_room.lookup import (
    GROUNDING_TTL_SECONDS,
    KIND_POST,
    KIND_THREAD,
    LOOKUP_AMBIGUOUS,
    LOOKUP_FOUND,
    LOOKUP_INVALID_REF,
    LOOKUP_NOT_FOUND,
    LOOKUP_REFUSED,
    LOOKUP_UNAVAILABLE,
    MAX_BODY_CHARS,
    MAX_GROUNDED_PER_READER,
    MAX_RENDER_CHARS,
    SECTION_CHARS,
    SOURCE_ARCHIVE,
    SOURCE_LIVE,
    LookupCandidate,
    LookupGrounding,
    LookupMatch,
    LookupPost,
    LookupResult,
    lookup_grounding,
    parse_offset,
    render_lookup,
)
from probos.ward_room.service import WardRoomService

FORGE = "forge-1"  # Engineering member
LAFORGE = "laforge-1"  # Engineering member
CHAPEL = "chapel-1"  # Medical member only
ENGINEER = "eng-1"  # the proactive agent; the test that uses it subscribes it to Engineering
POST_ID = "abcdef01-0000-4000-8000-000000000001"
THREAD_ID = "abcdef02-0000-4000-8000-000000000002"
STOP = "[The lookup's text stops here at its size limit; the rest is not shown.]"
INCOMPLETE = "The search stopped at a size limit or an unreadable record, so another matching record may exist."
PREVIEWS = (
    f"Each reply shows up to {MAX_BODY_CHARS} characters, and one that ends with ... is cut. Look up the id in its "
    "brackets to read it whole."
)
_SPEC = SubTaskSpec(sub_task_type=SubTaskType.QUERY, name="lookup", context_keys=("ward_room_lookup",))


def _more(start: int, end: int, total: int, what: str = "post") -> str:
    return (
        f"[Characters {start} to {end} of {total} of this {what}. More follows: to read the next section, look it "
        f"up again with ward_room_lookup_offset {end}.]"
    )


def _end(start: int, end: int, total: int, what: str = "post") -> str:
    return f"[Characters {start} to {end} of {total} of this {what}; this section reaches its end.]"


def _marked(count: int) -> str:
    """``count`` characters in which each 7-character run names its own position, so sections are told apart."""
    return "".join(f"({i:05d})" for i in range(count // 7 + 1))[:count]


def _post(
    body: str, *, post_id: str = POST_ID, callsign: str = "LaForge", deleted: bool = False, reason: str = "",
) -> LookupPost:
    return LookupPost(
        post_id=post_id, author_id=LAFORGE, author_callsign=callsign, body=body, created_at=1765000000.0,
        deleted=deleted, delete_reason=reason,
    )


def _found(candidate: LookupCandidate, *, complete: bool = True) -> LookupResult:
    ref = candidate.matched_post_id[:8] or candidate.thread_id[:8]
    return LookupResult(LOOKUP_FOUND, ref, (LookupMatch(candidate=candidate, channel_name="Engineering"),), complete)


def _post_result(post: LookupPost) -> LookupResult:
    return _found(LookupCandidate(
        kind=KIND_POST, source=SOURCE_LIVE, thread_id=THREAD_ID, channel_id="eng", title="Coolant",
        author_id=FORGE, author_callsign="Forge", body="opening", created_at=1765000000.0, posts=(post,),
        participants=frozenset({FORGE, LAFORGE}), post_count=1, matched_post_id=post.post_id,
    ))


def _thread_result(
    body: str, posts: tuple[LookupPost, ...], post_count: int, *, complete: bool = True,
) -> LookupResult:
    return _found(LookupCandidate(
        kind=KIND_THREAD, source=SOURCE_LIVE, thread_id=THREAD_ID, channel_id="eng", title="Coolant",
        author_id=FORGE, author_callsign="Forge", body=body, created_at=1765000000.0, posts=posts,
        participants=frozenset({FORGE, LAFORGE}), post_count=post_count,
    ), complete=complete)


class _Runtime:
    """The one runtime attribute ``QueryHandler`` reads for this operation."""

    def __init__(self, ward_room: Any) -> None:
        self.ward_room = ward_room


class _Analysis:
    """ANALYZE's JSON answer, with no model call."""

    def __init__(self, result: dict) -> None:
        self._result = result

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(sub_task_type=SubTaskType.ANALYZE, name=spec.name, result=dict(self._result), success=True)


class _Compose:
    """Records the COMPOSE user prompt the real builder makes from the context it is given; answers ``output``."""

    def __init__(self, output: str = "Acknowledged.") -> None:
        self.prompts: list[str] = []
        self._output = output

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.prompts.append(_build_user_prompt(context, prior_results))
        return SubTaskResult(
            sub_task_type=SubTaskType.COMPOSE, name=spec.name, result={"output": self._output}, success=True,
        )


def _context_loop(rt: Any) -> ProactiveCognitiveLoop:
    """The loop as tests/test_proactive.py builds it to call _gather_context."""
    loop = ProactiveCognitiveLoop.__new__(ProactiveCognitiveLoop)
    loop._cooldown = 300
    loop._agent_cooldowns = {}
    loop._circuit_breaker = CognitiveCircuitBreaker()
    loop._llm_status = "operational"
    loop._llm_failure_count = 0
    loop._runtime = rt
    return loop


def _proactive_runtime(svc: Any) -> Any:
    rt = MagicMock(spec=ProbOSRuntime)
    rt.episodic_memory = None
    rt.bridge_alerts = None
    rt.event_log = None
    rt.ontology = None
    rt.ward_room = svc
    rt.ward_room_router = None
    return rt


def _engineer() -> Any:
    agent = MagicMock(spec=BaseAgent)
    agent.id = ENGINEER
    agent.agent_type = "builder"
    return agent


_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


async def _ward_room(tmp_path: Path) -> Any:
    """A started service: FORGE and LAFORGE in Engineering, CHAPEL in Medical (AD-621 memberships)."""
    started = WardRoomService(db_path=str(tmp_path / "wr.db"))
    await started.start()
    _STARTED.append(started)
    engineering = await started.get_channel_by_department("engineering")
    medical = await started.get_channel_by_department("medical")
    for agent_id in (FORGE, LAFORGE):
        await started.subscribe(agent_id, engineering.id)
    await started.subscribe(CHAPEL, medical.id)
    return started


LABEL = "[UNVERIFIED \u2014 "  # the firewall's label at the start of a flagged body (content_firewall._UNVERIFIED_LABEL)
LOCAL = "Compare with aa11bb22 and cc33dd44."  # two ids the destination's own context holds


class _Trust:
    """The one trust call the firewall makes: every author at 0.5, below scan_trust_threshold (0.65), so posts are scanned."""

    def get_score(self, agent_id: str) -> float:
        return 0.5


async def _firewalled(tmp_path: Path) -> Any:
    """``_ward_room`` with the content firewall wired as startup/finalize.py wires it."""
    wr = await _ward_room(tmp_path)
    firewall = ContentFirewall(trust_network=_Trust())
    wr._messages.set_content_firewall(firewall)
    wr._threads.set_content_firewall(firewall)
    return wr


async def _source_with_replies(wr: Any) -> tuple[Any, list[Any]]:
    """A thread in Engineering and two replies by LaForge whose 8-character marks are ids to BF-922.

    An all-digit mark is not an id (``cited_ids``), so a reply with one is not among the two returned.
    """
    engineering = await wr.get_channel_by_department("engineering")
    source = await wr.create_thread(
        engineering.id, LAFORGE, "Coolant audit", "Loop readings follow.", author_callsign="LaForge",
    )
    readings: list[Any] = []
    for n in range(1, 13):
        post = await wr.create_post(source.id, LAFORGE, f"Loop {n} reads {40 + n} C.", author_callsign="LaForge")
        if cited_ids(post.id[:8]) == (post.id[:8],):
            readings.append(post)
        if len(readings) == 2:
            break
    assert len(readings) == 2, "premise: two replies whose marks are ids"
    return source, readings


_VALID = [
    (None, 0), ("", 0), ("  ", 0), (0, 0), (4000, 4000), ("4000", 4000), (" 8000 ", 8000), (4000.0, 4000),
    (999_999_999, 999_999_999),
]
_REFUSED = [-1, True, False, 4000.5, "abc", "-4", "1e3", 1_000_000_000, [4000]]


@pytest.mark.parametrize(("raw", "expected"), _VALID)
def test_parse_offset_reads_a_whole_number_as_read_record_does(raw: object, expected: int) -> None:
    assert parse_offset(raw) == expected
    assert read_record_tool._parse_offset(raw) == expected


@pytest.mark.parametrize("raw", _REFUSED)
def test_parse_offset_refuses_anything_else_as_read_record_does(raw: object) -> None:
    assert parse_offset(raw) is None
    assert read_record_tool._parse_offset(raw) is None


def test_the_section_size_is_read_records() -> None:
    assert SECTION_CHARS == read_record_tool.SECTION_CHARS == 4000


def test_a_post_within_one_section_is_shown_whole_as_stored() -> None:
    body = "Line one.\n\n  Indented line two.\n" + "z" * 2968
    assert len(body) == 3000
    lines = render_lookup(_post_result(_post(body))).split("\n")
    start = lines.index("[All 3000 characters of this post follow.]")
    assert "\n".join(lines[start + 1:]) == body
    assert lines[start - 1].startswith("From LaForge at ")


def test_a_long_post_reads_in_sections_that_name_the_next_offset() -> None:
    body = _marked(10000)
    result = _post_result(_post(body))
    sections = []
    for offset, place in ((0, _more(0, 4000, 10000)), (4000, _more(4000, 8000, 10000)), (8000, _end(8000, 10000, 10000))):
        head, _, section = render_lookup(result, offset).partition(place + "\n")
        assert head and section, offset
        sections.append(section)
    assert "".join(sections) == body
    assert "[Characters 5 to 4005 of 10000 of this post." in render_lookup(result, 5)


@pytest.mark.parametrize("offset", [10000, 10001])
def test_an_offset_at_or_past_the_end_shows_no_text_and_says_so(offset: int) -> None:
    body = _marked(10000)
    text = render_lookup(_post_result(_post(body)), offset)
    assert text.endswith(
        f"[ward_room_lookup_offset {offset} is at or past the end of this post (10000 characters), so no text is "
        "shown. Leave ward_room_lookup_offset out to read from the start.]"
    )
    assert body[:7] not in text


def test_an_offset_that_is_not_a_whole_number_reads_from_the_start_and_says_so() -> None:
    body = _marked(5000)
    lines = render_lookup(_post_result(_post(body)), None).split("\n")
    at = lines.index("[ward_room_lookup_offset must be a whole number of 0 or more, so this reads from the start.]")
    assert lines[at + 1] == _more(0, 4000, 5000)
    assert lines[at + 2] == body[:4000]


@pytest.mark.parametrize("offset", [0, 4000])
def test_an_empty_body_says_it_has_no_text(offset: int) -> None:
    assert render_lookup(_post_result(_post("")), offset).endswith("\n[This post has no text.]")


def test_a_deleted_post_shows_its_flag_and_no_section() -> None:
    text = render_lookup(_post_result(_post("The removed words.", deleted=True, reason="moderated")), 0)
    assert text.endswith(": [deleted: moderated]")
    assert "The removed words." not in text and "characters of this post" not in text


def test_a_thread_lists_marked_reply_previews_from_the_start_only() -> None:
    opening = _marked(5000)
    replies = (
        _post("short reply", post_id="aa000001-0000-4000-8000-000000000001"),
        _post("r" * 600, post_id="aa000002-0000-4000-8000-000000000002", callsign="Chapel"),
    )
    first = render_lookup(_thread_result(opening, replies, 5), 0).split("\n")
    opened = next(i for i, line in enumerate(first) if line.startswith("Opened by Forge at "))
    assert first[opened + 1] == _more(0, 4000, 5000, "thread's opening post")
    assert first[opened + 2] == opening[:4000]
    assert first[opened + 3:opened + 5] == ["5 replies; the last 2:", PREVIEWS]
    assert first[opened + 5].startswith("- [aa000001] LaForge at ") and first[opened + 5].endswith(": short reply")
    assert first[opened + 6].startswith("- [aa000002] Chapel at ")
    assert first[opened + 6].endswith(": " + "r" * (MAX_BODY_CHARS - 3) + "...")

    later = render_lookup(_thread_result(opening, replies, 5), 4000)
    assert later.endswith(
        _end(4000, 5000, 5000, "thread's opening post") + "\n" + opening[4000:]
        + "\n5 replies; they are listed when this thread is looked up from the start."
    )
    assert "[aa000001]" not in later


@pytest.mark.parametrize("complete", [True, False])
def test_text_over_the_render_cap_ends_with_the_stop_line(complete: bool) -> None:
    replies = tuple(
        _post("p" * 600, post_id=f"bb{n:06d}-0000-4000-8000-000000000000", callsign="C" * 900) for n in range(12)
    )
    text = render_lookup(_thread_result(_marked(4000), replies, 12, complete=complete), 0)
    assert len(text) <= MAX_RENDER_CHARS
    if complete:
        assert text.endswith("\n" + STOP)
    else:
        assert text.endswith("\n" + STOP + "\n" + INCOMPLETE)


def test_the_reader_line_shows_only_when_an_item_is_cut() -> None:
    cut = activity_text({"type": "reply", "post_id": POST_ID, "body": "x" * 500, "body_chars": 501})
    whole = activity_text({"type": "reply", "post_id": POST_ID, "body": "x" * 20, "body_chars": 20})
    assert reader_line([whole, cut]) == READER_LINE
    assert reader_line([whole, None, 7]) == ""
    assert reader_line([]) == ""


def test_the_reader_line_cites_no_id() -> None:
    # BF-922's own extractors: quoting the line adds no id for the output gate or the content firewall to ground.
    assert (cited_ids(READER_LINE), shown_hex_runs(READER_LINE)) == ((), ())
    assert "thread" not in READER_LINE


def test_a_found_answer_grounds_its_ids_for_its_reader_only() -> None:
    replies = (
        _post("one", post_id="abcdef03-0000-4000-8000-000000000003"),
        _post("two", post_id="abcdef04-0000-4000-8000-000000000004"),
    )
    thread_ids = lookup_grounding(_thread_result("opening", replies, 2))
    assert thread_ids == (f"thread {THREAD_ID}", replies[0].post_id, replies[1].post_id)
    assert lookup_grounding(_post_result(_post("body"))) == (f"thread {THREAD_ID}", POST_ID)
    grounding = LookupGrounding(clock=lambda: 0.0)
    grounding.note(FORGE, thread_ids)
    assert grounding.grounding_text(FORGE) == " ".join(thread_ids)
    assert grounding.grounding_text(LAFORGE) == ""


@pytest.mark.parametrize(
    "outcome", [LOOKUP_AMBIGUOUS, LOOKUP_NOT_FOUND, LOOKUP_INVALID_REF, LOOKUP_REFUSED, LOOKUP_UNAVAILABLE],
)
def test_an_answer_that_found_no_single_record_grounds_nothing(outcome: str) -> None:
    listed = (_thread_result("opening", (), 0).matches[0], _post_result(_post("body")).matches[0])
    matches = listed if outcome == LOOKUP_AMBIGUOUS else ()
    assert lookup_grounding(LookupResult(outcome, "abcdef02", matches)) == ()


def test_lookup_grounding_forgets_after_its_window_and_holds_at_most_its_bound() -> None:
    now = [0.0]
    grounding = LookupGrounding(clock=lambda: now[0])
    grounding.note(FORGE, ("thread aaaaaaaa", "bbbbbbbb"))
    now[0] = GROUNDING_TTL_SECONDS
    assert grounding.grounding_text(FORGE) == "thread aaaaaaaa bbbbbbbb"  # at the window's edge: still held
    now[0] = GROUNDING_TTL_SECONDS + 0.001
    assert grounding.grounding_text(FORGE) == ""
    many = tuple(f"{n:08x}" for n in range(MAX_GROUNDED_PER_READER + 6))
    grounding.note(FORGE, many)
    assert grounding.grounding_text(FORGE) == " ".join(many[6:])


async def test_a_long_post_is_read_whole_in_sections_by_a_member_and_not_found_for_anyone_else(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.sub_tasks.query")
    wr = await _ward_room(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    thread = await wr.create_thread(engineering.id, FORGE, "Coolant audit", "Findings follow.", author_callsign="Forge")
    body = _marked(9000)
    post = await wr.create_post(thread.id, LAFORGE, body, author_callsign="LaForge")
    ref = post.id[:8]

    sections = []
    for offset in (None, "4000", 8000):
        context = {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": offset, "_agent_id": FORGE}
        answer = await _query_ward_room_lookup(_Runtime(wr), _SPEC, context)
        assert answer["ward_room_lookup_outcome"] == LOOKUP_FOUND, offset
        sections.append(answer["ward_room_lookup"].split("\n")[-1])
    assert "".join(sections) == body
    assert "read from offset 4000: found" in caplog.text

    smuggled = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC,
        {"ward_room_lookup_ref": ref, "_agent_id": FORGE, "params": {"ward_room_lookup_offset": 8000}},
    )
    assert _more(0, 4000, 9000) in smuggled["ward_room_lookup"]

    outsider = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC, {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": 4000, "_agent_id": CHAPEL},
    )
    absent = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC,
        {"ward_room_lookup_ref": "ffff0000", "ward_room_lookup_offset": 4000, "_agent_id": CHAPEL},
    )
    assert outsider["ward_room_lookup_outcome"] == absent["ward_room_lookup_outcome"] == "not_found"
    assert outsider["ward_room_lookup"].replace(ref, "<id>") == absent["ward_room_lookup"].replace("ffff0000", "<id>")


async def test_a_pruned_long_post_reads_in_the_same_sections(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    archive = tmp_path / "ward_room_archive"
    await wr.start_prune_loop(WardRoomConfig(prune_interval_seconds=3600.0), archive)
    await wr.stop_prune_loop()
    engineering = await wr.get_channel_by_department("engineering")
    thread = await wr.create_thread(engineering.id, FORGE, "Old audit", "Findings follow.", author_callsign="Forge")
    body = _marked(6000)
    post = await wr.create_post(thread.id, LAFORGE, body, author_callsign="LaForge")
    await wr.prune_old_threads(
        retention_days=-1, retention_days_endorsed=-1, archive_path=str(archive / "ward_room_archive_2026-10.jsonl"),
    )
    assert await wr.get_thread(thread.id) is None, "premise: only the archive holds it"

    result = await wr.lookup_record(FORGE, post.id[:8])

    assert result.outcome == LOOKUP_FOUND and result.matches[0].candidate.source == SOURCE_ARCHIVE
    assert render_lookup(result, 4000).endswith(_end(4000, 6000, 6000) + "\n" + body[4000:])
    assert render_lookup(result).split("\n")[-1] == body[:4000]


async def test_an_offset_named_in_analyze_reaches_compose_as_that_section(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    thread = await wr.create_thread(
        engineering.id, LAFORGE, "Coolant audit", "Forge, see my numbers.", author_callsign="LaForge",
    )
    body = _marked(9000)
    post = await wr.create_post(thread.id, LAFORGE, body, author_callsign="LaForge")
    compose = _Compose()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, QueryHandler(_Runtime(wr)))
    executor.register_handler(SubTaskType.ANALYZE, _Analysis({
        "intended_actions": ["ward_room_reply", "ward_room_lookup"],
        "ward_room_lookup_ref": post.id[:8],
        "ward_room_lookup_offset": "4000",
        "contribution_assessment": "RESPOND",
    }))
    executor.register_handler(SubTaskType.COMPOSE, compose)
    agent: Any = CognitiveAgent(agent_id=FORGE, instructions="Test instructions.", runtime=None)
    agent.agent_type = "engineering_officer"
    agent.callsign = "Forge"
    agent.set_sub_task_executor(executor)
    observation = {
        "intent": "ward_room_notification",
        "intent_id": "bf1020-s2",
        "context": "LaForge: Forge, see my numbers.",
        "params": {
            "thread_id": thread.id, "channel_name": "Engineering", "is_dm_channel": False,
            "author_id": LAFORGE, "author_callsign": "LaForge",
            "title": "Coolant audit", "text": "Forge, see my numbers.",
        },
    }

    await agent._execute_chain_with_intent_routing(observation)

    assert compose.prompts, "premise: the communication chain ran to COMPOSE"
    prompt = compose.prompts[-1]
    assert "## Ward Room Record (looked up by id)" in prompt, "premise: the lookup reached COMPOSE"
    # The QUERY step's thread_metadata Prior Data already holds the thread's whole posts, so the sections are
    # read from the looked-up record's own block of the prompt.
    record = prompt.split("## Ward Room Record (looked up by id)", 1)[1].split("\n## ", 1)[0]
    assert _more(4000, 8000, 9000) + "\n" + body[4000:8000] in record
    assert body[:7] not in record and body[8000:8007] not in record
    assert observation["ward_room_lookup_offset"] == "4000"


async def test_a_cut_item_in_the_proactive_context_names_the_reader_and_its_post_id_reads_it_whole(
    tmp_path: Path,
) -> None:
    wr = await _ward_room(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    await wr.subscribe(ENGINEER, engineering.id)
    body = _marked(4000)
    captain = await wr.create_thread(engineering.id, "captain-1", "Episode counts", body, author_callsign="Captain")
    context = await _context_loop(_proactive_runtime(wr))._gather_context(_engineer(), trust_score=0.7)

    rendered = CognitiveAgent.__new__(CognitiveAgent)._sensorium_situation_ward_room_activity(
        {"_context_parts": context},
    )

    lines = rendered.split("\n")
    assert lines[-1] == READER_LINE
    assert any(f"post:{captain.id[:8]}" in line for line in lines)
    answer = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC, {"ward_room_lookup_ref": captain.id[:8], "_agent_id": ENGINEER},
    )
    assert answer["ward_room_lookup_outcome"] == LOOKUP_FOUND
    assert answer["ward_room_lookup"].endswith(
        "[All 4000 characters of this thread's opening post follow.]\n" + body + "\n0 replies:"
    )


@pytest.mark.parametrize("kind", ["reply", "thread"])
async def test_ids_a_lookup_returned_are_grounded_when_its_reader_cites_them_elsewhere(
    tmp_path: Path, kind: str,
) -> None:
    """Each write goes to a fresh destination, so no earlier write's body grounds a later one."""
    wr = await _firewalled(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    source, readings = await _source_with_replies(wr)
    cited = f"I read [{readings[0].id[:8]}] and [{readings[1].id[:8]}] in thread {source.id[:8]}. {LOCAL}"
    invented = f"I read [{readings[0].id[:8]}], [e1e2e3e4] and [f5f6f7f8]. {LOCAL}"

    async def write(author: str, body: str) -> str:
        if kind == "thread":  # a new thread's context is its title, which holds LOCAL's ids
            return (await wr.create_thread(engineering.id, author, LOCAL, body)).body
        dest = await wr.create_thread(
            engineering.id, "captain", "Current record", "Compare the audit.", author_callsign="Captain",
        )
        await wr.create_post(dest.id, "captain", LOCAL, author_callsign="Captain")  # the Captain is not scanned
        return (await wr.create_post(dest.id, author, body)).body

    assert (await wr.lookup_record(FORGE, source.id[:8])).outcome == LOOKUP_FOUND

    assert (await write(LAFORGE, cited)).startswith(LABEL), "premise: the destination's context holds none of them"
    assert await write(FORGE, cited) == cited
    assert (await write(FORGE, invented)).startswith(LABEL + "ungrounded_hex_ids")


async def test_a_reply_that_cites_ids_its_chain_looked_up_is_stored_with_no_label(tmp_path: Path) -> None:
    wr = await _firewalled(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    source, readings = await _source_with_replies(wr)
    dest = await wr.create_thread(
        engineering.id, LAFORGE, "Current record", "Forge, compare the audit.", author_callsign="LaForge",
    )
    other = await wr.create_thread(
        engineering.id, LAFORGE, "Another record", "Unrelated.", author_callsign="LaForge",
    )
    cited = f"I read [{readings[0].id[:8]}] and [{readings[1].id[:8]}]."
    compose = _Compose(cited)
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, QueryHandler(_Runtime(wr)))
    executor.register_handler(SubTaskType.ANALYZE, _Analysis({
        "intended_actions": ["ward_room_reply", "ward_room_lookup"],
        "ward_room_lookup_ref": source.id[:8],
        "contribution_assessment": "RESPOND",
    }))
    executor.register_handler(SubTaskType.COMPOSE, compose)
    agent: Any = CognitiveAgent(agent_id=FORGE, instructions="Test instructions.", runtime=None)
    agent.agent_type = "engineering_officer"
    agent.callsign = "Forge"
    agent.set_sub_task_executor(executor)
    observation = {
        "intent": "ward_room_notification",
        "intent_id": "bf1020-s2-grounding",
        "context": "LaForge: Forge, compare the audit.",
        "params": {
            "thread_id": dest.id, "channel_name": "Engineering", "is_dm_channel": False,
            "author_id": LAFORGE, "author_callsign": "LaForge",
            "title": "Current record", "text": "Forge, compare the audit.",
        },
    }

    await agent._execute_chain_with_intent_routing(observation)

    record = compose.prompts[-1].split("## Ward Room Record (looked up by id)", 1)[1].split("\n## ", 1)[0]
    assert all(f"[{post.id[:8]}]" in record for post in readings), "premise: the chain showed the reader both marks"
    assert readings[0].id in wr._lookup_grounding.grounding_text(agent.id), "premise: noted under the agent's id"
    assert (await wr.create_post(other.id, LAFORGE, cited)).body.startswith(LABEL), "premise: not grounded otherwise"
    # The author id every chain posting path passes (ward_room_pipeline.py:389, proactive.py:3774).
    assert (await wr.create_post(dest.id, agent.id, cited, author_callsign="Forge")).body == cited
```

### Section 8: trackers

**P-T1** (`PROGRESS.md`; the new entry goes directly under the title)

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1020 S2 (2026-12-08), #1931 slice 2 of 4 -- `ward_room_lookup` reads a Ward Room post whole by id, in sections of 4,000 characters, and the chain's activity section names that read when an item in it is cut.**
- **The change.** `ward_room/lookup.py`: a found record's own text (a post's body; a thread's opening post) is shown as stored, in sections of `SECTION_CHARS` (4,000, read_record's size) from an offset, each opened by a line with its characters, the total and the next offset; an offset past the end, one that is not a whole number, an empty body and a deleted post each say so. A thread's replies are listed from the start only, as 400-character previews marked with the first 8 characters of their ids. Text over `MAX_RENDER_CHARS` (12,000; it was cut at 2,000 with no notice) ends with a line saying it stops there. Both ANALYZE prompts that offer the lookup take an optional `ward_room_lookup_offset`; `_maybe_dispatch_ward_room_lookup` copies it with the ref, and the QUERY step reads it from the context only (never `params`), parsed by read_record's rules, and logs a read from an offset other than 0. `cut_notice.READER_LINE` ends the chain's activity section (`_sensorium_situation_ward_room_activity`) when an item in it holds a cut notice; it names no id. AD-621's visibility check is unchanged: the offset only picks characters of a record it returned. `WardRoomService` notes the ids a found lookup returned to its reader (`lookup.LookupGrounding`: in memory, one hour, at most 64 per reader) and adds that reader's ids to the content firewall's context when the reader posts or opens a thread, so a citation of a looked-up record is not labelled `ungrounded_hex_ids`; `content_firewall.py` is unchanged.
- **Not in this change.** The S1 notice wording (it also reaches the one-shot proactive think, which offers no lookup); slice 3 (episodes and recall); slice 4 (the notification context's omitted replies). The firewall still does not ground the notification context's `[id8]` marks, ids inside a looked-up record's text, the ambiguous answer's listed ids, or a citation made more than an hour after its lookup or after a restart. Guard `tests/test_bf1020_s2_whole_post_lookup.py`; the ANALYZE key-count asserts in three test files move by one. Contract `prompts/bf-1020-s2-whole-post-lookup.md`.
```

**P-T2** (`DECISIONS.md`; the new entry goes directly under the Era V heading)

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1020 S2 -- a Ward Room post is read whole by id in sections through ward_room_lookup, and the chain's activity section names that read (2026-12-08, #1931)

- *Scope.* `ward_room/lookup.py`, `ward_room/cut_notice.py`, `ward_room/service.py`, `ward_room/messages.py`, `ward_room/threads.py`, `cognitive/sub_tasks/query.py`, `cognitive/sub_tasks/analyze.py`, `cognitive/cognitive_agent.py` (`_maybe_dispatch_ward_room_lookup`, `_sensorium_situation_ward_room_activity`); `docs/development/architecture-baseline.yaml` (the `WardRoomService` row gains the `lines` trigger: its body is 507 lines against a limit of 500); new `tests/test_bf1020_s2_whole_post_lookup.py`; key counts in `tests/test_ad645_composition_briefs.py`, `tests/test_ad643a_intent_routing.py` and `tests/test_ad1347_s4_chain_lookup.py`; the baseline pin in `tests/test_ad1324_srp_layout.py` (it holds the baseline file's hash and moves with the row). Contract `prompts/bf-1020-s2-whole-post-lookup.md`.
- *Section choice.* An optional character offset from ANALYZE (`ward_room_lookup_offset`), read_record's convention, parsed by the same rules (a test holds the two parsers equal). Rejected: a section number (the model must know the total to use it) and an opaque cursor (model-written JSON would have to copy it verbatim; an offset is checked by its range).
- *Section size.* 4,000 characters, read_record's `SECTION_CHARS`; a test holds the two equal. ANALYZE never sees the lookup's text (the lookup runs after it); COMPOSE has no input cap; a found record renders at most 12,000 characters, and text past that is replaced by a line that says so.
- *What is sectioned.* The record's own text: a post's body, or a thread's opening post, shown as stored so that sections joined in order are the body. A thread's replies are not sectioned: they are listed from the start only, each a 400-character preview marked with the first 8 characters of its id, so any reply is read whole by its own id under its own visibility check.
- *Reader named once, on the chain renderer.* The S1 notice is unchanged, because it also reaches the one-shot proactive think, which offers no lookup. The chain's activity section, read by the situation-review ANALYZE that offers `ward_room_lookup`, ends with one line naming the read and the item's `post:` id when an item holds a notice line. The line holds no id, so S1's conditions for naming a post hold without a handle; the `post:<id8>` it points to is already printed there and grounded for BF-922.
- *Visibility.* Unchanged: the offset only selects characters of a match `_visible` returned; a record the asker may not see reads exactly as an absent one, at any offset.
- *Firewall grounding.* The lookup's ids reach the content firewall through the service that answered the lookup: `WardRoomService` holds, per reader and for an hour, the ids of each found answer and hands them to `MessageStore.create_post` and `ThreadManager.create_thread` as extra context. Only ids of records the visibility check returned to that same reader are held, so an invented id is scanned as before and the label never tells an author whether a record it may not see exists. Rejected: carrying the chain's grounding text through the public create calls (many callers; any caller could pass any text) and grounding any stored id in the firewall (a hidden record's existence would show in the label; BF-1021 rejected store lookups there).
- *Limit.* The next-section line reaches COMPOSE only; a later think's ANALYZE knows the offset only through the agent's memory of the earlier reply (slice 3's episodes are where it can be carried).
```

The ledger pair is regenerated afterwards by `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

| # | Mutation | Killed by |
|---|---|---|
| M1 | `_section_lines`: `start + SECTION_CHARS` changed to `start + MAX_BODY_CHARS` | `test_a_long_post_reads_in_sections_that_name_the_next_offset`; `..._not_a_whole_number_...`; I1; I3 |
| M2 | `_SECTION_MORE` names `{start}` as the next offset | sections test; I3 |
| M3 | `if start >= total` removed | `test_an_offset_at_or_past_the_end_shows_no_text_and_says_so` |
| M4 | `lead` dropped (no `_BAD_OFFSET`) | `test_an_offset_that_is_not_a_whole_number_reads_from_the_start_and_says_so` |
| M5 | `if total == 0` removed | `test_an_empty_body_says_it_has_no_text` (both cases give the past-end line) |
| M6 | `_whole_post_lines` without its deleted branch | `test_a_deleted_post_shows_its_flag_and_no_section`; `test_ad1347_s4_ward_room_lookup.py::test_a_post_flagged_deleted_shows_the_flag_and_reason_never_its_body` |
| M7 | `if offset:` removed (replies always listed) | `test_a_thread_lists_marked_reply_previews_from_the_start_only` |
| M8 | `mark` removed from `_post_line` | the thread-list test |
| M9 | the section collapses whitespace (`" ".join(text.split())`) | `test_a_post_within_one_section_is_shown_whole_as_stored` |
| M10 | the 2,000-style silent cut returns (`text[:room]`, no stop line) | `test_text_over_the_render_cap_ends_with_the_stop_line` (both) |
| M11 | `tail` dropped | the render-limit test (False); `test_ad1347_s4_ward_room_lookup.py` "stopped at a size limit" tests |
| M12 | query reads the offset with `_ctx` (falls back to `params`) | I1 (`smuggled`) |
| M13 | query calls `render_lookup(result)` | I1; I3 |
| M14 | dispatch does not copy the offset | I3 |
| M15 | `parse_offset` without the bool check | `test_parse_offset_refuses_anything_else_as_read_record_does` (True, False) |
| M16 | `parse_offset` without the range check | refuse test (-1, 1,000,000,000) |
| M17 | `parse_offset` str via `int()` without the pattern | refuse test ("-4" gives -4; "1e3" raises) |
| M18 | `reader_line` always returns `READER_LINE` | `test_the_reader_line_shows_only_when_an_item_is_cut` |
| M19 | renderer does not append the line | I4 |
| M20 | ANALYZE prompts lack the offset key | `test_ad1347_s4_chain_lookup.py::test_both_analyze_prompts_teach_the_lookup_and_its_key`; `test_ad645` and `test_ad643a` count tests |
| M21 | `SECTION_CHARS = 5000` | `test_the_section_size_is_read_records`; sections test |
| M22 | log line removed | I1 (caplog) |
| M23 | thread section reads `found.title` | I4; the thread-list test |
| M24 | `_REPLY_PREVIEWS` line not added | the thread-list test |
| M25 | `READER_LINE` names `thread:` | `test_the_reader_line_cites_no_id` |
| M27 | `lookup_record` does not call `note` | I5 (both); I6 |
| M28 | `WardRoomService.create_post` passes no `grounding` | I5 (reply); I6 |
| M29 | `WardRoomService.create_thread` passes no `grounding` | I5 (thread) |
| M30 | `MessageStore.create_post` scans with `_thread_ctx` only | I5 (reply); I6 |
| M31 | `ThreadManager.create_thread` scans with the title only | I5 (thread) |
| M32 | messages.py scans with `grounding` alone (bodies dropped) | I5 (reply: LOCAL's ids labelled) |
| M33 | threads.py scans with `grounding` alone (title dropped) | I5 (thread) |
| M34 | `grounding_text` joins every reader's ids | G1; I5 (premise) |
| M35 | the window loop removed | G3 |
| M36 | `deque` without `maxlen` | G3 |
| M37 | `lookup_grounding` without the outcome check | G2 (ambiguous) |
| M38 | the thread entry is the bare thread id (no `thread `) | G1; I5 (phantom_thread_ref) |
| M39 | `lookup_grounding` leaves out the listed replies | G1; I5; I6 |
| M40 | block B1 left out: the `WardRoomService` row without the `lines` trigger, so the baseline file keeps the base's hash while the pin holds the new one | `tests/test_ad1324_srp_layout.py::test_architecture_baseline_is_byte_identical_to_the_reviewed_base` (an existing test) |

I1 to I6 are the six integration tests and G1 to G3 the grounding unit tests, in section 5's order. M40 is killed by an existing test, which is in the focused set. M26 is the survivor recorded below.

Not killed, and recorded: in `render_lookup`, `len(text) > room` changed to `>=`. No test builds a text exactly the length of the room.

## 8. Focused command and gate

How the set was built:
- Every test file that names a changed symbol (`ward_room_lookup`, `_sensorium_situation_ward_room_activity`, `render_lookup`, `reader_line`, `_build_situation_review_prompt`, `_build_thread_analysis_prompt`).
- Every test file that names a changed source file by path or module (Absence AV5).
- `test_layer_boundaries.py` and `test_ad1270b_architecture_fitness.py`.
- D9's files (Absence AV8): every test file that names `set_content_firewall`, `ContentFirewall`, `scan_post`, `lookup_record`, `UNVERIFIED` or `WardRoomService.__new__`, and every test file that names `ward_room/service.py`, `ward_room/messages.py` or `ward_room/threads.py` by path. 14 files are not already in the set.
- Block H1's file, `tests/test_ad1324_srp_layout.py`, which pins the baseline's hash, found by the baseline file's basename (Absence AV9). It is one more file than the set above.

51 files. Limit: tests that reach these functions only through a full proactive or notification chain, without naming them, are left to the broad gate. The tests that post through the service reach D9's code through `grounding_text` of an author with nothing noted, which leaves the firewall's context byte-identical; they are left to the broad gate.

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1020_s2_whole_post_lookup.py tests/test_ad1347_s4_ward_room_lookup.py tests/test_ad1347_s4_chain_lookup.py tests/test_bf1020_s1_cut_notices.py tests/test_bf922_output_grounding.py tests/test_ad1270_boot_camp_trust.py tests/test_ad1346_admission_store_writes.py tests/test_trigger_learning.py tests/test_issue1419_failed_start_rollback.py tests/test_bf934_s1_decision_routing.py tests/test_bf934_s3_intended_actions_ledger.py tests/test_bf907_trust_identity.py tests/test_bf901_s2_journal_token_provenance.py tests/test_bf688_chain_priority_inheritance.py tests/test_bf213_proactive_action_vocabulary.py tests/test_bf186_compose_standing_orders.py tests/test_bf189_chain_memory_context.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad653_dynamic_register.py tests/test_ad646b_chain_parity.py tests/test_ad649_communication_context.py tests/test_ad650_analytical_depth.py tests/test_ad644_phase3_situation_awareness.py tests/test_ad645_composition_briefs.py tests/test_ad646_cognitive_baseline.py tests/test_ad643a_intent_routing.py tests/test_ad644_phase1_duty_context.py tests/test_ad644_phase2_innate_faculties.py tests/test_ad635f_clinical_proactive_context.py tests/test_ad632b_query_handler.py tests/test_ad632c_analyze_handler.py tests/test_ad462f_memory_refs.py tests/test_ad1258_self_knowledge.py tests/test_ad1260_wellness_domain.py tests/test_layer_boundaries.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1346_admission_service.py tests/test_ad1346_admission_store_census.py tests/test_ad1358_s2_a2_repairs.py tests/test_ad1358_s2_lookup_claim.py tests/test_ad529_contagion_firewall.py tests/test_ad615_wardroom_db_hardening.py tests/test_ad630_leadership_feedback.py tests/test_architect_agent.py tests/test_bf1021_content_firewall_ids.py tests/test_bf921_counselor_event_delivery.py tests/test_bf934_s2_secondary_gates.py tests/test_bf953_read_floor_spellings.py tests/test_social_verification.py tests/test_ward_room_identity_keys.py tests/test_ad1324_srp_layout.py -q -n 0
```

Then:
1. Regenerate the ledger pair with `scripts/gen_ad_ledger.py`.
2. Run the single broad gate once the reviewed tree is committed: `scripts/run_test_gate.py --label bf1020-s2 --receipt logs/gates/bf1020-s2.receipt.json`. If S4 is batched with this slice, use the batch label instead.

## 9. What This Does NOT Change

- AD-621's `_visible`, `_find`, `live_candidates`, `scan_archive`, `normalize_ref`, the bounds on matches and the archive, and the texts of the ambiguous, not-found, invalid, refused and unavailable outcomes.
- The S1 notice text, `activity_text`, `preview_cut_notice`, the `[id8]` mark rule and every `get_recent_activity` key.
- The one-shot proactive think's activity section (`cognitive_agent.py:11626-11637`) and self-monitoring.
- BF-922's output gate, `composer_world_text`, COMPOSE's `## Ward Room Record` heading, and `content_firewall.py` (its scan gating, patterns, threshold and label). The firewall's context gains only D9's ids.
- `read_record` and its tool, BF-1015's records paths, `web_agents` sections (8,000), and the DM reply pipeline's lookup claims (AD-1358).
- Episodes, recall, the notification thread context and mention payloads (slices 3 and 4).
- The notification context's `[id8]` marks (AD-629) and the other ids the chain shows. The firewall does not ground them (B3).

## 10. Acceptance Criteria

- Every block in section 6 applies, and each SEARCH occurs exactly once at `29328ad3`.
- The focused command passes.
- The architecture and registry counts match D8, and `scripts/check_architecture_principles.py --check` passes with block B1's row and `tests/test_ad1324_srp_layout.py` passes with block H1's pin.
- Diff Reviewer properties:
  - P1: the offset only selects characters of a `LookupMatch` that `_visible` returned. No new query or archive path exists, and a record the asker may not see reads byte for byte as an absent one at any offset.
  - P2: the sections from offset 0, following each named next offset, join to the stored body exactly (whitespace kept), and each is at most `SECTION_CHARS`.
  - P3: `render_lookup` has no silent cut. Text over `MAX_RENDER_CHARS` ends with `_RENDER_STOP`, `_INCOMPLETE` stays last when the search is incomplete, and the result is never longer than `MAX_RENDER_CHARS`.
  - P4: the offset is read from the context only, never `params`. The dispatch writes it only after a non-empty ref, and an observation is otherwise untouched (`test_ad1347_s4_chain_lookup.py:189-193`).
  - P5: `READER_LINE` appears only in `_sensorium_situation_ward_room_activity`, and only when an item body holds `"\n[cut: "`. It holds no id and no `thread`, and the S1 notice text is byte-identical.
  - P6: non-found outcome texts are byte-identical to base, and the only existing test edits are ANALYZE key counts, one offset-key assert and the baseline pin of block H1.
  - P7: one class (`LookupGrounding`, in memory) and no method on an existing class, database access or task is added. No test calls an LLM, reads live data or sleeps.
  - P8: an id the firewall grounds through D9 is one that `lookup_grounding` took from a found `LookupResult` returned to that same reader, noted within `GROUNDING_TTL_SECONDS`.
    - Another author's post gains nothing.
    - An invented id is scanned as before.
    - With `grounding == ""` the scan context equals base byte for byte.
    - `content_firewall.py` is unchanged.
    - The `WardRoomService.create_post` and `create_thread` signatures are unchanged.
- PR body:

```
BF-1020 S2 (#1931 slice 2 of 4): ward_room_lookup reads a post whole by id, in sections

- ward_room/lookup.py: a found record's own text in 4,000-character sections from an offset (read_record's size and offset rules), each opened by a line with its characters, the total and the next offset; past-end, bad-offset, empty and deleted cases each say so.
- A thread's replies are listed from the start only, as 400-character previews marked [id8]; text over 12,000 characters ends with a line saying it stops there (it was cut at 2,000 with no notice).
- ANALYZE takes an optional ward_room_lookup_offset; the QUERY step reads it from the context only and logs a read from an offset other than 0.
- The chain's Ward Room activity section ends with one line naming ward_room_lookup when an item in it is cut; it names no id. The S1 notice is unchanged.
- AD-621 visibility unchanged: a hidden record reads as an absent one at any offset.
- ward_room/service.py, messages.py, threads.py: the ids a found lookup returned to its reader are added to the content firewall's context for that reader's posts for an hour (lookup.LookupGrounding, in memory), so a reply that cites them is not labelled ungrounded; content_firewall.py is unchanged.
- docs/development/architecture-baseline.yaml: the WardRoomService row gains the lines trigger (its body is 507 lines, the limit is 500); no method is added to it.
- tests/test_ad1324_srp_layout.py: its pin of the baseline file's hash moves with that row (the file requires a baseline edit to move the pin in the same commit).
- Tests: tests/test_bf1020_s2_whole_post_lookup.py (22 functions, 46 cases; real WardRoomService, real chain, no LLM); ANALYZE key counts updated in three test files.

Refs #1931
```

- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 11. Verified Against Codebase (2026-12-08, `29328ad3`)

```
Grep MAX_BODY_CHARS|MAX_RENDER_CHARS src/probos/ward_room/lookup.py
  47: MAX_BODY_CHARS = 400
  48: MAX_RENDER_CHARS = 2000
Read lookup.py:375-400   render_lookup; :398-400 the cuts (complete: text[:MAX_RENDER_CHARS])
Read lookup.py:403-428   _match_lines (Opened by ...: <clip 400>; replies line)
Read lookup.py:437-451   _post_line (no id); _clip collapses whitespace
Read lookup.py:154-159   normalize_ref: 8 to 36 id characters (_REF_RE :67)
Read lookup.py:512-536   _find / _visible (AD-621)
Read lookup.py:198-233   live candidate bodies are whole columns; :365-372 archived bodies whole
Grep "def lookup_record" src  -> ward_room/service.py:465
Read query.py:415-444    _query_ward_room_lookup; :429 _ctx(ref); :440 lookup_record; :444 render_lookup(result)
Read query.py:20-27      _ctx falls back to params when the value is falsy
Read cognitive_agent.py:6008-6069  _maybe_dispatch_ward_room_lookup; :6512 fired reset; :6640-6641 gate
Read cognitive_agent.py:9927-9947  _sensorium_situation_ward_room_activity (thread:/post: ids, body)
Read cognitive_agent.py:1372-1377  output_key _ward_room_activity, path CHAIN_SITUATION; :6524-6528 proactive only
Read cognitive_agent.py:11626-11637  one-shot proactive renderer (separate text)
Read cognitive_agent.py:10139-10160  _track_sensorium_budget measures and warns (warning_chars 10,000), no trim
Read analyze.py:179-194, :224-228 (9 keys); :402-416, :449-453 (8 keys); :278-280 situation review reads _ward_room_activity
Read compose.py:505-513 (lookup section); :538-540 (activity); :577-595 composer_world_text
Grep max_tokens src/probos/cognitive/sub_tasks  -> compose.py:693 2048; analyze.py:607 1536
Read read_record_tool.py:57 SECTION_CHARS = 4000; :61-62 _MAX_OFFSET, _OFFSET_RE; :126-142 _parse_offset; :145-152 _header
Read cut_notice.py:21 Mapping import; :33-34 _ACTIVITY_CUT/_PREVIEW_CUT; :85-104 activity_text (notice after "\n")
Read threads.py:393-425  thread items post_id == thread_id (:404-405); reply post_id (:423)
Read proactive.py:2361, :2395, :2434  "body": activity_text(...); :2363, :2398, :2437 post_id
Read content_firewall.py:25-27 phantom pattern thread\s+hex; :244-256 ungrounded ids; crew.py:405 hex_id_threshold = 2
Read tests/test_ad1347_s4_ward_room_lookup.py:114-149, :416-452 (asserts hold under this change: `in` checks, line length <= 480 with the 11-character mark, len <= MAX_RENDER_CHARS)
Read tests/test_ad1347_s4_chain_lookup.py:169-194 (untouched observation on a blank ref), :246-252 (key counts)
Read tests/test_ad645_composition_briefs.py:64-66, :76-78; tests/test_ad643a_intent_routing.py:514-528
Read tests/test_layer_boundaries.py:16-27 (ward_room not in LAYER_MAP)
git log c87236d0..29328ad3 -- src/probos/ward_room src/probos/cognitive/sub_tasks src/probos/cognitive/cognitive_agent.py src/probos/proactive.py  -> empty
Read content_firewall.py:110-167 scan_post; :136-141 gating; :169-238 record_flag; :244-256 hex ids; :258-269 phantom
Read messages.py:197-215 firewall context = last 5 bodies; threads.py:471-480 = title
Read service.py:81 _archive_dir; :423-431 create_thread; :465-471 lookup_record; :477-483 create_post
Read finalize.py:5874-5882 firewall wired into _messages and _threads only
Read query.py:434-441 requester = context["_agent_id"], then ward_room.lookup_record(requester, ref); cognitive_agent.py:6273, :6440 _agent_id = self.id
Read ward_room_pipeline.py:387-389 author_id=agent.id; proactive.py:3774, :3857, :4291, :4383 author_id=agent.id
Read lookup.py:115-162 LookupMatch / LookupResult (a found result holds exactly one match); :198-233 and :338-358 a thread candidate lists at most MAX_POSTS_SHOWN posts, a post candidate its one post
Read architecture-baseline.yaml:1009-1034 MessageStore (lines, methods), WardRoomService (methods), ThreadManager (lines, methods)
Read scripts/check_architecture_principles.py:187-188, :557-583 SRP_MAX_BODY_LINES 500 (span > 500), SRP_MAX_DIRECT_METHODS 15; ast span of WardRoomService: 500 lines at def67afe, 507 with D9 (run at build; the check printed "TRIGGER DRIFT [srp-size] ... baseline records ['methods'], tree now shows ['lines', 'methods']")
Read tests/test_ad1324_srp_layout.py:21-40 ARCHITECTURE_BASELINE_SHA256 (the LF-normalised sha256 of architecture-baseline.yaml; each reviewed edit is listed beside it with the pin before it), :75-78 test_architecture_baseline_is_byte_identical_to_the_reviewed_base; sha256 of the base's baseline 200a0198ed35..., of the baseline with block B1 a315e2f411ea... (run at build)
```

## 12. Absence Verified (2026-12-08)

```
AV1 CLAIM: no src module parses the lookup's found text lines
    RUN:   Grep "Opened by|Thread title:|replies; the last|_ward_room_lookup_context" src/probos
    FOUND: lookup.py:414,418,424 (producers); cognitive_agent.py:6015,6064; compose.py:506,594 (carry the whole text)
    HOLDS: yes
AV2 CLAIM: render_lookup and lookup_record have one src caller each
    RUN:   Grep "lookup_record\(|render_lookup\(" src/probos
    FOUND: query.py:440, query.py:444 (and the definitions service.py:465, lookup.py:375)
    HOLDS: yes
AV3 CLAIM: ward_room_lookup_offset, READER_LINE, reader_line and parse_offset (in lookup.py) do not exist at base
    RUN:   Grep "ward_room_lookup_offset|READER_LINE|reader_line|test_bf1020_s2" (repo, logs excluded); Grep "parse_offset" src/probos
    FOUND: prompts/bf-1020-s1-ward-room-cut-notices.md only (a plan); parse_offset only as _parse_offset in web_agents.py:293, read_record_tool.py:126, routers/ard.py:165
    HOLDS: yes
AV4 CLAIM: COMPOSE has no input cap
    RUN:   Grep "budget|truncat|\[:\d|_MAX_|MAX_" src/probos/cognitive/sub_tasks/compose.py
    FOUND: none
    HOLDS: yes
AV5 CLAIM: test census by path and by text, and how each hit is handled
    RUN:   Grep tests for "lookup\\?\.py|cut_notice\\?\.py|ward_room[/\\.]+lookup|ward_room[/\\.]+cut_notice"
    FOUND: 5 lines in 5 files; kept test_ad1346_admission_store_writes.py (names lookup.py by path), test_ad1347_s4_ward_room_lookup.py, test_bf1020_s1_cut_notices.py; ruled out tests/fixtures/file_durations.json (timing data) and test_bf949_notebook_reader_identity.py (dm_targeted_lookup.py)
    RUN:   Grep tests for "sub_tasks[/\\.]+(query|analyze)|(query|analyze)\\?\.py"
    FOUND: 30 files; 28 test files kept (focused set); tests/fixtures/file_durations.json and tests/fixtures/ad1346_store_family_census.py ruled out (timing data; the census names _query_oracle_lookup, not a changed function)
    RUN:   Grep tests for "cognitive_agent\\?\.py|cognitive[/\\]+cognitive_agent"
    FOUND: 47 files; ruled out by text: Grep "ward_room_lookup|_sensorium_situation|render_lookup|reader_line" -> 9 files, all kept; Grep "wr_lines|raw_ref|score_str|Recent Ward Room discussion|lookup_chain|MAX_RENDER|_clip|_post_line|_match_lines|Opened by|replies; the last" -> 18 files: 3 already kept (test_ad644_phase3, test_ad645, test_ad1347_s4_ward_room_lookup), 15 name other modules' _clip, raw_ref or clip helpers (ad1171, ad1203, ad1205, ad1206, ad1207, ad1243, ad1267, ad1378 x5, ad721e, bf776, bf856), ruled out
    RUN:   Grep tests for "\d+ keys|No other text|Return a JSON object"
    FOUND: test_ad645 :66,:78; test_ad643a :515-528; test_ad1347_s4_chain_lookup :252 (all edited in section 6); other hits name unrelated keys
    HOLDS: yes
AV6 CLAIM: the mention body_preview reaches no prompt (S4 scope note)
    RUN:   Grep "body_preview" src/probos
    FOUND: threads.py:30,55,75,536; messages.py:280 (producers only)
    HOLDS: yes
AV7 CLAIM: MessageStore.create_post and ThreadManager.create_thread have one src caller each
    RUN:   Grep "_messages\.create_post\(|_threads\.create_thread\(" src/probos
    FOUND: service.py:429, service.py:483
    HOLDS: yes
AV8 CLAIM: no test asserts the arguments the service passes to them, and no test calls the create methods on a constructor-less service
    RUN:   Grep tests "_messages\.create_post|_threads\.create_thread|MessageStore.*create_post|ThreadManager.*create_thread"; Grep tests "WardRoomService\.__new__|create_autospec\((MessageStore|ThreadManager)"
    FOUND: tests/fixtures/ad1346_store_census.py:240,243 (names both delegations; read by test_ad1346_admission_store_census.py, which is in the focused set); test_ad1346_admission_store_census.py:165,168; test_ad529_contagion_firewall.py:379-381 (a counselor's `_messages` mock, `set_restriction` only); test_ad630_leadership_feedback.py:302-345 (calls only get_agent_comm_stats); test_bf921_counselor_event_delivery.py:746 (autospec of MessageStore; no create call)
    RUN:   Grep tests for the D9 files, by symbol and by path (section 8): 13 files by symbol, 8 by path, 14 not already in the set
    HOLDS: yes
AV9 CLAIM: two test files read the baseline file, and only test_ad1324_srp_layout.py pins its content
    RUN:   Grep tests "architecture-baseline|ARCHITECTURE_BASELINE|architecture_baseline|BASELINE_SHA" (by the file's basename and by the pin's name: test_ad1324_srp_layout.py builds the path from parts, so a search by the slash-joined path misses it); the same Grep over scripts, src, .github and docs
    FOUND: tests/test_ad1270b_architecture_fitness.py:37,:206-267 (runs the checker, parses the rows, pins no content; kept in the set) and tests/test_ad1324_srp_layout.py:21-40,:75-78 (the pin; block H1); scripts/check_architecture_principles.py (the checker) and docs/development/platform-maturity-program.md (prose); nothing in src or .github
    HOLDS: yes
```

## 13. Check again at build time (and the live check, the Captain's)

At build time:
- The oracle re-checks every SEARCH at the build base.
- This slice changes `ward_room/service.py`, `ward_room/messages.py` and `ward_room/threads.py` (D9). The Ward Room write-receipt change (`098b5641`, #1969) changed the last two after `29328ad3`.
- Block B1 edits the `WardRoomService` row of `docs/development/architecture-baseline.yaml`. If `service.py` changes before the build, measure the class's body again (`ast`: `end_lineno - lineno + 1`) and run `scripts/check_architecture_principles.py --check`; at 500 lines or fewer the row keeps `methods` only, and block H1 does not apply either.
- Block H1 moves the pin in `tests/test_ad1324_srp_layout.py` to the baseline's LF-normalised sha256 with block B1 applied (`hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()` over the file); run that test file. When a block changes a file that a test pins by hash, search `tests/` for it by its basename and by the pin's name, not only by its path.
- Before building, re-run `git log 29328ad3..HEAD -- src/probos/ward_room/lookup.py src/probos/ward_room/cut_notice.py src/probos/ward_room/service.py src/probos/ward_room/messages.py src/probos/ward_room/threads.py src/probos/cognitive/sub_tasks/query.py src/probos/cognitive/sub_tasks/analyze.py src/probos/cognitive/cognitive_agent.py tests/test_ad645_composition_briefs.py tests/test_ad643a_intent_routing.py tests/test_ad1347_s4_chain_lookup.py`. If anything is listed, re-anchor the affected blocks.

Live check (Captain, after deploy and restart):
1. Post an INFORM-mode thread of about 6,000 characters in Science, with a title of 20 to 40 characters. INFORM threads notify no one, but the department activity path shows them. After character 4,000, write one sentence with an unusual final word. The last paragraph asks: "If this post reached you cut, read it whole and reply with its final word."
2. Within the next Science proactive cycles, `%LOCALAPPDATA%\ProbOS\data\logs\probos.log` should show `AD-1347: Ward Room lookup by <agent> for '<id8>': found (1 visible)`. That proves the reader line and the `post:` id were used.
3. A reply with the final word, together with `BF-1020 S2: ward_room_lookup by <agent> for '<id8>' read from offset 4000: found`, proves a section read.
4. If no crew member reads past the first section within a few cycles, record that on #1931 as the known limit: the next offset reaches COMPOSE only. This is not a defect of the build.

## 14. Prior Art and Blind Spots

Internal:
- BF-1015 S2 `oracle_query_tool._cut_notice` names read_record only when the run offers it (`oracle_query_tool.py:171-189`). Adopted: the reader line is placed only where ANALYZE offers the lookup.
- read_record DD-4, from BF-889 read_page (`read_record_tool.py:30-33`, `:69-77`). Adopted: character offsets, a section header with the next offset, and the same section size and offset rules.
- `web_agents._SECTION_CHARS` (8,000). Rejected: issue item 5 asks for BF-1015's size.
- AD-1400 (#1982), citable results the firewall accepts. D9 is the lookup's instance of it, keyed per reader, and AD-1400 can extend or replace it.
- BF-1021 (#1954) rejected store lookups in the firewall. D9 keeps the firewall free of stores: the service that answered the lookup supplies the ids.

External:
- MCP reference fetch server: `start_index` plus `max_length`, with the next start given back to the model. Adopted: the same shape. https://mcpservers.org/servers/modelcontextprotocol/fetch
- MCP pagination's opaque `nextCursor`. Rejected: the cursor here would be written by the model inside ANALYZE JSON. https://modelcontextprotocol.io/specification/2025-06-18/server/utilities/pagination

Reference projects (judged 2026-12-08):
- OpenCode (last reviewed 2026-11-02) and SWE-agent (2026-11-18) are relevant but not overdue (90-day interval).
- MCP Apps (2026-04-08) and AG-UI (never reviewed) are overdue but not relevant: considered, deferred.
- No row updates.

Blind spots:
- B1: The next-section line reaches COMPOSE only. A later ANALYZE knows the offset only through memory. Slice 3's episodes can carry it.
- B2: An 8-character mark can match two records. The existing ambiguous outcome asks for more of the id.
- B3: The content firewall grounds a post on the destination thread's last 5 bodies or a new thread's title, which hold no Ward Room ids. D9 adds the record ids a found lookup returned to its reader, for an hour, so a reader who cites them in another thread is not labelled.
  - Not covered:
    - the `[id8]` marks of the notification context (AD-629);
    - ids that appear inside a looked-up record's text;
    - the ambiguous answer's listed ids;
    - a citation made more than an hour after its lookup or after a restart;
    - the other ids the chain shows (activity `post:<id8>`, QUERY's thread data).
  - An author below `scan_trust_threshold` who cites two of those is still labelled `ungrounded_hex_ids`.
- B4: Stored text is quoted under the existing frame (`lookup.py:75`). Text inside a section that looks like a header line is still quoted text.
- B5: Titles over 400 characters keep `...`.
- B6: The line-length check in `test_ad1347_s4_ward_room_lookup.py:430` (at most 480 per line) would fail for a reply with a callsign longer than about 49 characters. No such test record exists.
