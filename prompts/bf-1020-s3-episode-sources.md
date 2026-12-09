# BF-1020 S3 (#1931 slice 3 of 4): a recalled Ward Room memory names its source record by id and says when its text is cut

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08
**Revised by:** the orchestrator, 2026-12-09 -- the mutation campaign on the built tree (M1 to M27) found that the channel check (M1) and the outcomes type check (M26) were held by no test, and that U8 does not kill M12: U5 gains a reply-shaped episode under another channel, U4 gains an episode whose outcomes are not a list, section 7 names the real killers and adds M26 and M27 (30 cases); the focused set adds `tests/test_ad1324_srp_layout.py`, which S2's block H1 added to the base's set (134 files)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- D9: when the content firewall flags a post, the store grounds the ids of the author's own records its body names and scans again (`lookup.own_record_grounding`, blocks L1, M4, T3); G1 to G6 (10 cases); two premise lines of S2's test change (blocks W1, W2); M28 to M40
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- round 1 review (F1, F2, F3): the proactive chain shows the proactive recall's memories (K3; D13); own_record_grounding asks about every run of a flagged body, the context no longer read (L1, M4, T3; D9); G8 holds the flag event's reasons and severity; U10, I5, G7, G8 added, G3 to G6 follow the new signature; 23 functions, 48 cases; M1 to M46; 144 focused files
**Revised by:** the orchestrator, 2026-12-09 -- applied the Architect's round 1 blocks with these departures, each checked against the tree: line numbers in sections 1 to 4, 11 and 12 are the build base's (main `24acc8ee`), not the reviewed candidate's; section 4 names the three test doubles of `_recall_relevant_memories` (`test_ad1034_cognitive_spine.py:141`, `test_ad1360_s1_cycle_trace.py:544`, `test_ad1360_s2a_producers.py:58`), where the answer named one; M43 is killed by U10's both and neither cases; a K3 that writes None for an absent key is killed by U10 (it asserts the key absent), so section 7 records it as a note, not as a survivor
**Revised by:** the orchestrator, 2026-12-09 -- round 2 review (F4, P3): the DECISIONS entry said every proactive chain prompt carries the memory section, but `_formatted_memories` is read by the ANALYZE and COMPOSE builders only (`sub_tasks/analyze.py`, `sub_tasks/compose.py`); EVALUATE and REFLECT do not read it. The entry (block P-T2) now names situation-review ANALYZE and COMPOSE, and its gates paragraph states the bound of 8 runs that `own_record_grounding` holds (section 4 and B1 already did). No code, test or runtime change
**Status:** ready to build, after the two queue items ahead (a gate-script slice and a skill-correction slice; this slice changes none of their files). **Base:** `a2db1433` (BF-1020 S2 and S4 on main `a4438b5f`); the oracle re-checks every SEARCH at the build base. **Dependencies:** BF-1020 S1 (merged, `c87236d0`: `ward_room/cut_notice.py`), S2 and S4 (in the base: their tracker entries are the anchors' neighbours). **Estimated tests:** 23 new functions, 48 cases, in `tests/test_bf1020_s3_episode_sources.py`; two premise lines of `tests/test_bf1020_s2_whole_post_lookup.py` change (D9).
**Allocates:** no AD or BF number (BF-1020 is #1931).

## 1. Problem

A crew member who recalls their own long Ward Room reply sees part of it, with no count and no way to find the post:

- `MessageStore` stores a reply episode whose `user_input` ends with the first 500 characters of the body (`ward_room/messages.py:366-367`) and whose `reflection` holds 300 (`:378`). The outcome records no length (`:370-377`).
- `ThreadManager` stores a thread episode whose `user_input` ends with the title alone (`ward_room/threads.py:610-611`); the body is not in the memory.
- Recall cuts again. The intent path (`cognitive/cognitive_agent.py:12290-12295`) keeps 200 characters of input with no mark. The proactive path (`proactive.py:2194-2196`) keeps 500 and appends ` [trimmed]`.
- `_format_memory_section` (`cognitive_agent.py:10684-10685`), the one renderer of recalled memories, prints the text alone.
- The proactive chain shows no recalled memory at all. The proactive loop puts its memories and framing in `context["recent_memories"]` and `context["_source_framing"]` (`proactive.py:2184`, `:2211`), which travel as `IntentMessage.params["context_parts"]`; `perceive` (`cognitive_agent.py:3118-3137`) does not lift them, `_recall_relevant_memories` returns at once for `proactive_think` (`:11793-11794`), and both chain entries format memories from the observation's top level only (`:6317-6324`, `:6538-6545`; phase 2 reuses the observation, `:6692-6694`). So situation-review ANALYZE (`analyze.py:321-325`, BF-189's memory section in the proactive-only prompt) and COMPOSE (`compose.py:472-475`) get none, while the AD-646 source line says the response draws on N episodes (`cognitive_agent.py:9833-9847`). On main since BF-189 (`171aedeb`) and AD-643a (`66770810`).

The record id is already in each episode, `source_origin_id` `wr-post:<post id>` (`messages.py:392`) or `wr-thread:<thread id>` (`threads.py:636`, AD-663), stored in `anchors_json` (`cognitive/episodic.py:4469`) and read back (`:4611`). Nothing shows it. Issue item 3 and the done-when: "A recalled Ward Room episode names its source post."

## 2. Solution

- **`ward_room/cut_notice.py`.**
  - `episode_text_counts(kept, text)` gives the two outcome keys `wr_text_chars` (the whole length of the record's text) and `wr_kept_chars` (how many of its first characters the episode's `user_input` ends with).
  - `episode_source_notice(episode, input_shown)` gives the line for a memory of the agent's own reply or thread, from the anchors' id and the recorded counts, against the `input_shown` characters the recall shows.
  - `MEMORY_SOURCE_KEY` (`wr_source`) is the memory key that carries the line.
- **Producers.** The reply episode records `episode_text_counts(body[:500], body)`. The thread episode records `episode_text_counts(title, <title, newline, body>)`. The outcome dict gains these two keys and nothing else changes. A reply episode of a post longer than it keeps logs one line.
- **Recall.** `_recall_relevant_memories` (200) and `ProactiveCognitiveLoop._gather_context` (500) set `wr_source` when the helper gives a line.
- **Renderer.** `_format_memory_section` prints a non-empty str `wr_source` on its own line under the memory's text.
- **Proactive chain.** `_recall_relevant_memories` carries `context_parts["recent_memories"]` and `["_source_framing"]` to the observation's top level for `proactive_think` (no second recall), so both chain entries format them and situation-review ANALYZE and COMPOSE show them, as the single-call proactive path already does (`cognitive_agent.py:11581-11584`).

The lines:
- `[cut: 161 of 4,023 characters of your post 1a2b3c4d; the rest is not shown here.]`
- `[source: your post 1a2b3c4d.]` when the memory shows the whole post.
- `[source: your post 1a2b3c4d; its length was not recorded, so part of it may not be shown here.]` for an episode stored before this change.
- A thread reads `your thread's opening post 1a2b3c4d`.

Heavier designs not taken:
- A notice written into `user_input` when the episode is made: it changes what is embedded, deduplicated and gated (`episodic.py:1982-1999`), leaves the recall's own cut silent, and older episodes get nothing.
- New `AnchorFrame` or `Episode` fields: a stored-schema change. An older build reads a newer row through `AnchorFrame(**json.loads(...))` (`episodic.py:4611`) and would raise. The outcome dict already holds free keys.
- The whole body in the episode: memory and prompt size, and `ward_room_lookup` already reads a post whole (S2).
- Reading `context_parts` at both chain entries: two copies, and the external-chain path (`:3966` -> `:6318`) would still need a third.

## 3. Decisions

- **D1 The id.** It is read from `anchors.source_origin_id`, which the store writes at `messages.py:392` and `threads.py:636`. It is shown as its first 8 characters, the form `ward_room_lookup` takes (`lookup.py:196-201`, `:244-250`) and the form S1's activity marks and S2's reply marks use. No new field holds it.
- **D2 The counts.**
  - Two int keys in the producer's existing outcome dict: `outcomes_json` is written with `json.dumps` (`episodic.py:4462`) and read with `json.loads` (`:4683`).
  - No `Episode` or `AnchorFrame` field and no metadata key is added, so this is not a stored-schema change. An older row reads back with no keys.
  - `compute_episode_hash` covers `outcomes` (`:1093-1104`), so a new episode's hash covers the keys; no stored hash changes.
  - A thread's text is counted as the S1 notice counts it (`cut_notice.activity_text`): the title, a newline and the body.
- **D3 Where the cut is marked.**
  - At recall, from the recorded counts and the recall's own cut. The record's text starts `kept` characters before the end of `user_input`. The characters of it among the first `input_shown` are the ones shown, so the store's cut (500) and the recall's (200 or 500) are stated as one count.
  - Each builder passes the width it slices with: 200 at `cognitive_agent.py:12292`, 500 at `proactive.py:2195`.
  - `user_input` and `reflection` do not change.
- **D4 Which episodes qualify.**
  - Anchors with the channel `ward_room` and either `trigger_type` `ward_room_reply` with `wr-post:<id>`, or `ward_room_post` with `wr-thread:<id>`. These are the episodes the store keeps for the record's author (`agent_ids=[author]`, `messages.py:369`, `threads.py:613`), so "your" is true.
  - These give no line:
    - The proactive thought episode, which carries `wr-post:<first activity post>` under `channel="duty_report"` (`proactive.py:1824-1861`); that post is not the agent's.
    - Peer-echo episodes (no `source_origin_id`).
    - Episodes stored before AD-663 (no id).
    - A redacted copy whose `user_input` is empty (`memory_security.py:435-453`).
    - Counts whose `kept` is longer than `user_input`.
    - Cross-agent peer recall, which builds its own memories (`cognitive_agent.py:12584-12606`) and so sets no key.
- **D5 No reader named.**
  - The memory section reaches the thread-analysis and situation-review ANALYZE, which offer `ward_room_lookup` and already teach that an id's first 8 characters are enough (`analyze.py:190-194`, `:416-420`).
  - It also reaches DM ANALYZE (`:500`), COMPOSE (`compose.py:473-475`) and the three one-shot paths (`cognitive_agent.py:11034`, `:11375`, `:11584`), which offer none.
  - The id is the memory's provenance, shown on every path that renders memories, as S1's activity mark is. The line says what the memory holds and promises no read.
- **D6 Wording.**
  - S1's form `[cut: <counts>; the rest is not shown here.]`, with the counts from `snippet_cut_text` through `_counts`.
  - A thread is named `your thread's opening post`, the text `ward_room_lookup` sections for a thread id (`lookup.py:495`). The line therefore never reads `thread` before an id, which the content firewall's phantom-reference check reads (`content_firewall.py:25-27`, `:258-269`).
- **D7 Older episodes.** An episode stored before this change has no counts: its line names the record and says its length was not recorded. An episode with no id gets no line.
- **D8 The lookup offset is not carried.**
  - The reply episode's source is the agent's own post, whose first section the lookup reads from offset 0, and whose section header names the next offset (S2).
  - The offset a lookup named belongs to the record read, not to the reply written. Carrying it would need a new parameter through `create_post`, which S2 rejected (its callers are many).
- **D9 The two id gates.**
  - BF-922: COMPOSE's world text holds the memory section (`compose.py:473-475`, `:577-595`), and the single-call fallback grounds on its own prompt (`cognitive_agent.py:4856-4859`), so an output citing the id is grounded.
  - The content firewall's context is the destination's last 5 bodies, or a new thread's title, plus S2's lookup ids (`messages.py:199-216`, `threads.py:475-481`); a memory's id is not in it. Without grounding, a post by an author below `scan_trust_threshold` would be labelled at one memory id after the word `thread` (`phantom_thread_ref` has no threshold, `content_firewall.py:258-269`), and at one memory id beside any other ungrounded id (`hex_id_threshold` 2 counts every ungrounded id, `:244-256`); each label counts toward the quarantine recommendation (`:169-238`). The id is a real record the author wrote, and the line reaches paths that offer no lookup (D5), so the slice grounds what it shows, as S2's D9 does (F1).
  - When the first scan flags a body, `MessageStore.create_post` and `ThreadManager.create_thread` ask `lookup.own_record_grounding` for the posts and threads the same author wrote whose id starts with any run of the body, add those ids (a thread also as `thread <id>`) and scan again. The context is not read: the hex check grounds an id inside any run of the context, but the phantom check needs the text `thread <id>`, so a run the context holds as a bare id can still be the one flagged (review F2). The label and `record_flag` see only the last scan; an unflagged body is scanned once, as at base.
  - Only the author's own records: an invented id and another author's record are scanned as before, and the label tells the author nothing about a record it did not write (S2's DECISIONS entry rejected grounding any stored id for that reason; scoping to the author removes it). `content_firewall.py` is unchanged (BF-1021: no store reads there).
  - Read from the tables, so a restart changes nothing; a record no longer in them (pruned to the archive) is scanned as before. At most `MAX_OWN_RUNS_CHECKED` (8) runs, those with a letter first, two SELECTs each; runs the context already holds count toward the 8; only for a flagged body. A failed query logs a warning and the first scan stands.
  - The same rule grounds the author's own id wherever else it was shown: the notification context's `[id8]` mark of its own reply (`ward_room_router.py:596-602`) and S2's lookup ids after their hour.
- **D10 `[trimmed]`.** Unchanged: it is the proactive recall's marker for every memory, and stays true for a Ward Room one. The line under it gives the counts.
- **D11 Live evidence.** `MessageStore` logs `BF-1020 S3: reply episode for post <id8> keeps <kept> of the post's <whole> characters (store: <outcome>)` after the store call, when the post is longer than the episode keeps. The thread episode logs nothing (almost every thread would log).
- **D12 Registry and architecture.**
  - No class, method, task or file under `src` is added (K3 adds lines inside `_recall_relevant_memories`; no method). The helpers are module-level in `cut_notice.py`, and `ward_room/lookup.py` gains `own_record_grounding` and `MAX_OWN_RUNS_CHECKED`, whose reads are SELECTs of `posts` and `threads`, tables `lookup.py` already reads (`:244`, `:248`). No connection is opened and nothing is written (the AD-1346 store census counts writes). `MessageStore` and `ThreadManager` grow by the second scan; both rows already hold `lines`.
  - `MessageStore`, `ThreadManager`, `ProactiveCognitiveLoop` and `CognitiveAgent` are already baselined for size on `lines` (`docs/development/architecture-baseline.yaml:870-874`, `:1010-1014`, `:1028-1032`, `:424-428`). `WardRoomService` gains no line (507 stays 507).
  - Declarations 29, store modules 75, undeclared 46 and baselined 46 all stay +0. srp-size 93, layer-import 0, db-connect 30 and unowned-task 13 all stay +0.
  - `proactive.py` already imports `cut_notice` at module level (`:54`). `messages.py`, `threads.py` and `cognitive_agent.py` import it at use, as S2 and S4 do.
- **D13 The proactive chain.** The memories S3 marks reach a proactive chain only if the chain sees them. `_recall_relevant_memories`, at its `proactive_think` early return, copies `context_parts["recent_memories"]` and `["_source_framing"]` (each when present) to the observation's top level. No second recall runs. Both chain entries and phase 2 then format them; the AD-646 extensions already state the same counts (`:9825-9847`, `:9904-9925`), so the sensorium text does not change; the single-call proactive path reads `context_parts` and not these keys (`:11480`, `:11581-11584`), so nothing renders twice. It realizes BF-189's scope (its commit: "add memory to dm_comprehension/situation_review/compose"; `analyze.py:321`) and AD-646b parity. Cost: each situation-review ANALYZE and each proactive COMPOSE gains the memory section, about 4,000 characters, the same section the single-call proactive path sends.

## 4. Consumers

| Consumer | Effect |
|---|---|
| `_format_memory_section` (`cognitive_agent.py:10640`); callers `:6321` (chain intents), `:6542` (intent-routed triage; the proactive chain reaches it through K3), `:11034` (one-shot DM), `:11375` (one-shot notification), `:11584` (one-shot proactive) | A memory whose `wr_source` is a non-empty str gets one line under its text; every other memory renders as at base |
| Thread-analysis and situation-review ANALYZE (`analyze.py:95-98`, `:322`) | Print the line; both offer the lookup by an id's first 8 characters |
| DM ANALYZE (`:500`), COMPOSE (`compose.py:473-475`) | Print the line; no lookup offered |
| BF-922 `composer_world_text` (`compose.py:577-595`), fallback gate (`cognitive_agent.py:4856-4859`) | Ground the id |
| Content firewall (`content_firewall.py:110-167`, `:244-269`) | Code unchanged; a flagged body is scanned again with the author's own records it names added to the context, whether or not the context holds them as bare ids (D9) |
| `test_bf1020_s2_whole_post_lookup.py:559`, `:604` | The "not grounded" premise posts as Chapel, who wrote none of the cited records (W1, W2) |
| `test_ad529_contagion_firewall.py:577-631` | Its minimal `threads` table has no `author_id`: the query fails, the first scan stands; passes unchanged |
| `should_store` (`episodic.py:1982-1999`), embeddings and the FTS sidecar | Read `user_input` and `reflection`, which do not change |
| `_metadata_to_episode` (`episodic.py:4610-4611`, `:4683`) | Reads the keys back for a new row; an older row has none |
| Cross-agent peer recall (`cognitive_agent.py:12584-12606`), AD-657 exemplars (`proactive.py:2238-2246`), AD-980a interpretation (`cognitive_agent.py:13140-13146`), the Oracle's episodic tier (`oracle_service.py:1070`, `:1088`, `:865`) | Unchanged; no line |
| `test_ward_room.py:1105-1107`, `:1140` | Read outcome keys by name; pass unchanged |
| `test_ad1226_recall_artifact.py:242-264` and 13 other files that call `_format_memory_section` with hand-built memories | No `wr_source` key: byte-identical |
| `test_ad584_recall_qa_fix.py:347-373`, `test_ad979d_slice2_live_wiring.py:190-199`, `test_ad981b_recall_confidence_gating.py:245-254` | Scan `_recall_relevant_memories` for strings this slice does not write (`f"Ward Room`, the cross-agent guard, the probe gate); K3 sits before both guards they order |
| `_recall_relevant_memories` `proactive_think` return (`cognitive_agent.py:11793-11794`) | Carries the proactive memories and framing to the observation's top level (K3); no recall call (`test_cognitive_agent.py:542-556` passes) |
| Baseline sensorium readers (`cognitive_agent.py:9659`, `:9683`) | `:9659` now reads "episodic memory (N episodes)" and `:9683` now "" when the memories exist; the AD-646 extensions (`:9825-9847`, `:9917-9919`) override the same keys with the same values whenever the context holds memories or framing, so the prompt text does not change |
| `_build_user_message` proactive branch (`:11480`, `:11581-11584`) | Reads `context_parts`; unchanged. The top-level keys are read only in the DM (`:11021`) and notification (`:11363`) branches, which a proactive think does not reach |
| Situation-review ANALYZE (`analyze.py:321-325`), proactive COMPOSE (`compose.py:472-475`), BF-922 world text (`:577-595`) | Show and ground the proactive memories |
| Decision cache key (`cognitive_agent.py:13304`) | An allowlist (intent, params, context, thread_id and four perceive-added fields): it holds neither key |
| `test_ad1034_cognitive_spine.py:141`, `test_ad1360_s1_cycle_trace.py:544`, `test_ad1360_s2a_producers.py:58` | Test doubles that override `_recall_relevant_memories` (the only overrides in `src` and `tests`: one definition in `src`); unaffected |

## 5. Tests

23 functions, 48 cases, in `tests/test_bf1020_s3_episode_sources.py`:

| # | Test | Cases | What it runs |
|---|---|---|---|
| U1 | `test_a_cut_reply_memory_counts_the_characters_shown_and_names_its_post` | 2 | Input widths 200 and 500: 161 and 461 of 4,023 |
| U2 | `test_a_reply_memory_that_shows_the_whole_post_names_it_with_no_counts` | 1 | |
| U3 | `test_a_thread_memory_counts_the_title_a_newline_and_the_body` | 1 | |
| U4 | `test_a_memory_stored_without_counts_names_its_post_and_says_its_length_was_not_recorded` | 2 | Outcomes with no count keys, and outcomes that are not a list |
| U5 | `test_no_line_for_a_memory_that_is_not_of_the_agents_own_record_or_holds_no_text_of_it` | 11 | Thought, a reply-shaped episode under another channel, peer echo, no id, empty id, other kind, no anchors, redacted (with and without counts), counts over the text, a mock |
| U6 | `test_counts_that_are_not_whole_numbers_in_order_read_as_not_recorded` | 4 | (4023, True), ("4023", 500), (4023, -1), (400, 500) |
| U7 | `test_a_shown_length_that_is_not_an_int_of_zero_or_more_gives_no_line` | 3 | True, -1, 200.0 |
| U8 | `test_each_line_cites_only_the_record_mark_and_never_reads_thread_then_an_id` | 1 | BF-922 `cited_ids`; the firewall's phantom pattern |
| U9 | `test_the_memory_section_prints_the_line_under_the_memory_text_and_nothing_else` | 1 | A str line; "", None and a mock add nothing |
| U10 | `test_the_proactive_recall_carries_the_contexts_memories_and_framing_to_the_top_level_and_recalls_nothing` | 3 | both, neither, no context_parts; no recall call |
| I1 | `test_a_long_reply_is_recalled_with_its_cut_and_the_id_on_the_line_reads_it_whole` | 1 | Real store and EpisodicMemory: the stored keys and the log line; the real `_recall_relevant_memories`; the real renderer; the id taken from the rendered line is looked up and the first section is the body; BF-922's world text holds the id |
| I2 | `test_a_thread_the_agent_opened_is_recalled_naming_its_opening_post` | 1 | The same for a thread |
| I3 | `test_the_proactive_context_carries_the_line_for_a_recalled_reply` | 1 | Real store and EpisodicMemory produce and read back the episode; the real `_gather_context` builds the memory (its ranking call returns that episode, as `tests/test_proactive.py` drives it); the real renderer, as the single-call proactive path renders `context_parts` (`:11581-11584`); the chain handoff is I5 |
| I4 | `test_a_reply_memory_stored_before_the_counts_reads_back_naming_its_post` | 1 | An episode as the base store built it, stored in and recalled from a real EpisodicMemory |
| I5 | `test_the_proactive_chain_shows_analyze_and_compose_the_memories_and_the_line_the_proactive_context_holds` | 1 | Real `_gather_context`, `perceive`, `_recall_relevant_memories`, `_execute_chain_with_intent_routing`; stand-in QUERY, ANALYZE and COMPOSE record `_formatted_memories` and BF-922's world text; the control without the recall shows none |
| G1 | `test_a_post_citing_its_authors_own_records_by_the_ids_its_memories_name_is_stored_with_no_label` | 2 | Reply and thread: real store, EpisodicMemory and firewall; ids from `episode_source_notice` on the episodes read back; another author's identical write is labelled (premise); the author's is stored as written and no flag event names it |
| G2 | `test_an_invented_id_or_another_authors_record_beside_an_own_record_is_still_labelled` | 2 | Exact labels |
| G3 | `test_own_record_grounding_gives_nothing_and_asks_nothing_without_a_run_an_author_or_a_store` | 3 | no_run, blank_author, no_db |
| G4 | `test_own_record_grounding_gives_nothing_and_logs_when_a_query_fails` | 1 | |
| G5 | `test_own_record_grounding_asks_at_most_its_bound_of_runs_ids_with_a_letter_first` | 1 | The queries in order, with the author filter |
| G6 | `test_own_record_grounding_gives_each_own_post_id_and_each_own_thread_also_after_the_word_thread` | 1 | And its log line |
| G7 | `test_a_citation_after_the_word_thread_of_an_own_thread_the_context_holds_as_a_bare_id_is_stored_with_no_label` | 2 | Reply and thread; another author labelled (premise) |
| G8 | `test_the_label_and_the_flag_event_carry_the_last_scans_reasons_and_severity` | 2 | Reply and thread; first scan medium with two reasons (premise), last low with one |

No LLM runs and no test sleeps. Each integration test asserts its premise (the stored episode and its keys) before the property.

## 6. Implementation

### Section 1: `src/probos/ward_room/cut_notice.py`

**K1**

SEARCH:
```
that counts the replies before them (:func:`earlier_replies_notice`). That line also names no id and no reader: the
context reaches the one-shot reply path, which offers no lookup, and ``ward_room_lookup`` lists only a thread's
last replies.
```
REPLACE:
```
that counts the replies before them (:func:`earlier_replies_notice`). That line also names no id and no reader: the
context reaches the one-shot reply path, which offers no lookup, and ``ward_room_lookup`` lists only a thread's
last replies.

BF-1020 S3: a recalled memory of the agent's own Ward Room post or thread carries one line
(:func:`episode_source_notice`), the one text here that names an id: the first 8 characters of the record's id, the
form ``ward_room_lookup`` takes. The reply and thread episodes record the whole length of the record's text and how
many of its characters they keep (:func:`episode_text_counts`); the line states the characters the recall shows
against that length. The id is the memory's provenance, shown on every path that renders memories, as a channel
item's mark is, and the line names no reader. COMPOSE's world text holds the memory section, so BF-922 grounds the
id, and when the content firewall flags a post citing it, the store grounds its author's own records
(``lookup.own_record_grounding``). The line never reads ``thread`` before an id.
```

**K2**

SEARCH:
```
    earlier = total - shown
    noun = "reply is" if earlier == 1 else "replies are"
    return _EARLIER_REPLIES.format(shown=f"{shown:,}", total=f"{total:,}", earlier=f"{earlier:,}", noun=noun)
```
REPLACE:
```
    earlier = total - shown
    noun = "reply is" if earlier == 1 else "replies are"
    return _EARLIER_REPLIES.format(shown=f"{shown:,}", total=f"{total:,}", earlier=f"{earlier:,}", noun=noun)


#: BF-1020 S3: the two outcome keys a Ward Room reply or thread episode records (``ward_room/messages.py``,
#: ``ward_room/threads.py``): the whole length of the record's text, and how many leading characters of that text the
#: episode's ``user_input`` ends with.
EPISODE_TEXT_CHARS = "wr_text_chars"
EPISODE_KEPT_CHARS = "wr_kept_chars"
#: BF-1020 S3: the key of a recalled memory that carries its line to ``CognitiveAgent._format_memory_section``.
MEMORY_SOURCE_KEY = "wr_source"
#: BF-1020 S3: per anchors ``trigger_type``, the tag the store's ``source_origin_id`` starts with and what the line
#: calls the record. A thread is named by its opening post, the text ``ward_room_lookup`` sections for a thread id, so
#: the line never reads ``thread`` before an id (the content firewall's phantom-reference check).
_MEMORY_RECORDS = {
    "ward_room_reply": ("wr-post:", "your post"),
    "ward_room_post": ("wr-thread:", "your thread's opening post"),
}
_MEMORY_CUT = "[cut: {counts} of {record} {mark}; the rest is not shown here.]"
_MEMORY_WHOLE = "[source: {record} {mark}.]"
_MEMORY_UNCOUNTED = "[source: {record} {mark}; its length was not recorded, so part of it may not be shown here.]"


def episode_text_counts(kept: str, text: str) -> dict[str, int]:
    """BF-1020 S3 (#1931): the outcome keys of an episode whose ``user_input`` ends with ``kept``, the start of ``text``.

    ``text`` is the record's text as the S1 notice counts it: a reply's body, or a thread's title, a newline and its
    body.
    """
    return {EPISODE_TEXT_CHARS: len(text), EPISODE_KEPT_CHARS: len(kept)}


def _recorded_counts(outcomes: object) -> tuple[int, int] | None:
    """The first outcome's ``(whole, kept)`` that are ints (a bool is not one) with ``0 <= kept <= whole``; else None."""
    if not isinstance(outcomes, list):
        return None
    for outcome in outcomes:
        if not isinstance(outcome, dict):
            continue
        whole, kept = outcome.get(EPISODE_TEXT_CHARS), outcome.get(EPISODE_KEPT_CHARS)
        if type(whole) is int and type(kept) is int and 0 <= kept <= whole:
            return whole, kept
    return None


def episode_source_notice(episode: object, input_shown: object) -> str:
    """BF-1020 S3 (#1931): the line a recalled memory of the agent's own Ward Room post or thread carries.

    ``input_shown`` is how many leading characters of the episode's ``user_input`` the recall shows. A line is given
    when the episode's ``anchors`` have the channel ``ward_room``, a ``trigger_type`` in ``_MEMORY_RECORDS`` and a
    ``source_origin_id`` that starts with that trigger's tag and holds an id after it (the reply and thread episodes
    the store keeps for the record's author), ``user_input`` is a non-empty str, and ``input_shown`` is an int of 0 or
    more. Otherwise "".

    With counts recorded (``_recorded_counts``), the record's text starts ``kept`` characters before the end of
    ``user_input``, and the characters of it among the first ``input_shown`` are the ones shown: the line states them
    against the whole length when they are fewer, and names the record alone when they are not. Counts whose ``kept``
    is longer than ``user_input`` give "": that text is not the one the counts describe (a redacted copy). Without
    counts (an episode stored before BF-1020 S3) the line names the record and says its length was not recorded. The
    record is named by the first ``_MARK_CHARS`` characters of its id.
    """
    anchors = getattr(episode, "anchors", None)
    trigger = getattr(anchors, "trigger_type", None)
    origin = getattr(anchors, "source_origin_id", None)
    if getattr(anchors, "channel", None) != "ward_room" or type(trigger) is not str or type(origin) is not str:
        return ""
    tag, record = _MEMORY_RECORDS.get(trigger, ("", ""))
    record_id = origin[len(tag):] if tag and origin.startswith(tag) else ""
    raw_input = getattr(episode, "user_input", None)
    text = raw_input if type(raw_input) is str else ""
    if not record_id or not text or type(input_shown) is not int or input_shown < 0:
        return ""
    mark = record_id[:_MARK_CHARS]
    counts = _recorded_counts(getattr(episode, "outcomes", None))
    if counts is None:
        return _MEMORY_UNCOUNTED.format(record=record, mark=mark)
    whole, kept = counts
    if kept > len(text):
        return ""
    start = len(text) - kept
    shown = text[start:max(start, min(len(text), input_shown))]
    cut = _counts(shown, whole)
    if cut:
        return _MEMORY_CUT.format(counts=cut, record=record, mark=mark)
    return _MEMORY_WHOLE.format(record=record, mark=mark)
```

### Section 1a: `src/probos/ward_room/lookup.py`

**L1**

SEARCH:
```
    found = result.matches[0].candidate
    ids = (f"thread {found.thread_id}", found.matched_post_id, *(post.post_id for post in found.posts))
    return tuple(dict.fromkeys(record_id for record_id in ids if record_id))
```
REPLACE:
```
    found = result.matches[0].candidate
    ids = (f"thread {found.thread_id}", found.matched_post_id, *(post.post_id for post in found.posts))
    return tuple(dict.fromkeys(record_id for record_id in ids if record_id))


#: BF-1020 S3 (#1931): how many runs of a flagged body ``own_record_grounding`` asks the tables about; a run past it is
#: scanned as before.
MAX_OWN_RUNS_CHECKED = 8


async def own_record_grounding(db: Any, author_id: str, body: str) -> str:
    """BF-1020 S3 (#1931): the ids of the author's own posts and threads that ``body`` names.

    A recalled memory of the author's own post or thread names it by the first 8 characters of its id, on paths that
    offer no lookup too, and the content firewall's context (the destination's bodies or a new thread's title, and S2's
    ``LookupGrounding`` ids) need not hold it. ``MessageStore.create_post`` and ``ThreadManager.create_thread`` call
    this only after the firewall flagged a body, and scan again with its answer added.

    Each distinct run of six or more hex characters in ``body`` (``output_grounding.shown_hex_runs``) is asked about,
    runs with a letter a-f first, at most ``MAX_OWN_RUNS_CHECKED``, whether or not the context already holds it: the
    firewall's two id checks ground differently (the hex check accepts an id inside any run of the context, the phantom
    check needs the text ``thread <id>``), so a run the context holds as a bare id can still be the one a flag names.
    The answer is the ids of the posts and threads ``author_id`` wrote whose id starts with such a run, a thread also
    as ``thread <id>``, each once. Only that author's records are given: an invented id and another author's record are
    scanned as before, and the label tells the author nothing about a record it did not write. A record no longer in
    the tables (pruned to the archive) is not found. "" when the body holds no run, there is no author or no database,
    or a query fails (logged; the first scan then stands).
    """
    from probos.cognitive.output_grounding import shown_hex_runs  # at use, as _requester imports is_sovereign_identity_key

    if db is None or type(author_id) is not str or not author_id:
        return ""
    # stable: the body's order within each group
    runs = sorted(shown_hex_runs(body), key=str.isdigit)[:MAX_OWN_RUNS_CHECKED]
    if not runs:
        return ""
    found: dict[str, None] = {}
    try:
        for run in runs:
            async with db.execute(
                "SELECT id FROM posts WHERE author_id = ? AND substr(id, 1, ?) = ? LIMIT ?",
                (author_id, len(run), run, MAX_RAW_MATCHES),
            ) as cursor:
                rows = await cursor.fetchall()
            found.update((row[0], None) for row in rows)
            async with db.execute(
                "SELECT id FROM threads WHERE author_id = ? AND substr(id, 1, ?) = ? LIMIT ?",
                (author_id, len(run), run, MAX_RAW_MATCHES),
            ) as cursor:
                rows = await cursor.fetchall()
            found.update((f"thread {row[0]}", None) for row in rows)
    except Exception:
        logger.warning(
            "BF-1020 S3: own-record grounding for %s failed; the first scan stands", author_id[:8], exc_info=True,
        )
        return ""
    if found:
        logger.info(
            "BF-1020 S3: a post by %s names %d of its own records; they are added to the firewall's context",
            author_id[:8], len(found),
        )
    return " ".join(found)
```

### Section 2: `src/probos/ward_room/messages.py`

**M1**

SEARCH:
```
                except Exception:
                    logger.debug("Thread title lookup failed", exc_info=True)
                episode = Episode(
```
REPLACE:
```
                except Exception:
                    logger.debug("Thread title lookup failed", exc_info=True)
                # BF-1020 S3 (#1931): the reply's whole length and how many of its characters user_input keeps
                # (body[:500]); imported at use, as ward_room_router.py imports cut_notice.
                from probos.ward_room.cut_notice import EPISODE_KEPT_CHARS, EPISODE_TEXT_CHARS, episode_text_counts

                text_counts = episode_text_counts(body[:500], body)
                episode = Episode(
```

**M2**

SEARCH:
```
                        "thread_id": thread_id,
                        "is_reply": True,
                    }],
```
REPLACE:
```
                        "thread_id": thread_id,
                        "is_reply": True,
                        **text_counts,  # BF-1020 S3 (#1931): wr_text_chars and wr_kept_chars
                    }],
```

**M3**

SEARCH:
```
                if EpisodicMemory.should_store(episode):
                    await self._episodic_memory.store(episode)
            except Exception:
                logger.debug("Failed to store reply episode", exc_info=True)
```
REPLACE:
```
                if EpisodicMemory.should_store(episode):
                    stored = await self._episodic_memory.store(episode)
                    if text_counts[EPISODE_TEXT_CHARS] > text_counts[EPISODE_KEPT_CHARS]:
                        # BF-1020 S3 (#1931): live evidence that a long reply's episode records its counts
                        logger.info(
                            "BF-1020 S3: reply episode for post %s keeps %d of the post's %d characters (store: %s)",
                            post.id[:8], text_counts[EPISODE_KEPT_CHARS], text_counts[EPISODE_TEXT_CHARS], stored,
                        )
            except Exception:
                logger.debug("Failed to store reply episode", exc_info=True)
```

**M4**

SEARCH:
```
            _scan = self._content_firewall.scan_post(
                author_id=author_id, body=body,
                thread_context=" ".join(part for part in (_thread_ctx, grounding) if part),
            )
            if _scan.flagged:
```
REPLACE:
```
            _fw_ctx = " ".join(part for part in (_thread_ctx, grounding) if part)
            _scan = self._content_firewall.scan_post(author_id=author_id, body=body, thread_context=_fw_ctx)
            if _scan.flagged:
                # BF-1020 S3 (#1931): a recalled memory names the author's own post or thread by its id. The ids of
                # the author's own records the body names are added (whether or not the context holds them as bare
                # ids: the phantom check needs ``thread <id>``) and the body is scanned again; the label and
                # record_flag below see only the last scan. Imported at use, as this module imports cut_notice.
                from probos.ward_room.lookup import own_record_grounding

                _own = await own_record_grounding(self._db, author_id, body)
                if _own:
                    _scan = self._content_firewall.scan_post(
                        author_id=author_id, body=body,
                        thread_context=" ".join(part for part in (_fw_ctx, _own) if part),
                    )
            if _scan.flagged:
```

### Section 3: `src/probos/ward_room/threads.py`

**T1**

SEARCH:
```
                        ch_name = ch.get("name", "")
                        break
                episode = Episode(
```
REPLACE:
```
                        ch_name = ch.get("name", "")
                        break
                # BF-1020 S3 (#1931): user_input ends with the title, the start of the thread's text as the S1 notice
                # counts it (the title, a newline and the body); imported at use, as ward_room_router.py imports it.
                from probos.ward_room.cut_notice import episode_text_counts

                text_counts = episode_text_counts(title, f"{title}\n{body}" if title and body else (title or body))
                episode = Episode(
```

**T2**

SEARCH:
```
                        "is_reply": False,
                        "thread_mode": thread_mode,
                    }],
```
REPLACE:
```
                        "is_reply": False,
                        "thread_mode": thread_mode,
                        **text_counts,  # BF-1020 S3 (#1931): wr_text_chars and wr_kept_chars
                    }],
```

**T3**

SEARCH:
```
            _thread_ctx = title or ""
            _scan = self._content_firewall.scan_post(
                author_id=author_id, body=body,
                thread_context=" ".join(part for part in (_thread_ctx, grounding) if part),
            )
            if _scan.flagged:
```
REPLACE:
```
            _thread_ctx = title or ""
            _fw_ctx = " ".join(part for part in (_thread_ctx, grounding) if part)
            _scan = self._content_firewall.scan_post(author_id=author_id, body=body, thread_context=_fw_ctx)
            if _scan.flagged:
                # BF-1020 S3 (#1931): the ids of the author's own records the body names are added and the body is
                # scanned again (``lookup.own_record_grounding``); imported at use, as this module imports cut_notice.
                from probos.ward_room.lookup import own_record_grounding

                _own = await own_record_grounding(self._db, author_id, body)
                if _own:
                    _scan = self._content_firewall.scan_post(
                        author_id=author_id, body=body,
                        thread_context=" ".join(part for part in (_fw_ctx, _own) if part),
                    )
            if _scan.flagged:
```

### Section 4: `src/probos/proactive.py`

**P1**

SEARCH:
```
from probos.ward_room.content_firewall import strip_unverified_label  # BF-934 A5
from probos.ward_room.cut_notice import SELF_POST_PREVIEW_CHARS, activity_text, preview_cut_notice  # BF-1020 S1 (#1931)

if TYPE_CHECKING:
```
REPLACE:
```
from probos.ward_room.content_firewall import strip_unverified_label  # BF-934 A5
from probos.ward_room.cut_notice import (  # BF-1020 S1 and S3 (#1931)
    MEMORY_SOURCE_KEY,
    SELF_POST_PREVIEW_CHARS,
    activity_text,
    episode_source_notice,
    preview_cut_notice,
)

if TYPE_CHECKING:
```

**P2**

SEARCH:
```
                            mem["anchor_department"] = anchors.department or ""
                            mem["anchor_participants"] = ", ".join(anchors.participants) if anchors.participants else ""
                            mem["anchor_trigger"] = anchors.trigger_type or ""
                        memory_list.append(mem)
```
REPLACE:
```
                            mem["anchor_department"] = anchors.department or ""
                            mem["anchor_participants"] = ", ".join(anchors.participants) if anchors.participants else ""
                            mem["anchor_trigger"] = anchors.trigger_type or ""
                        # BF-1020 S3 (#1931): a memory of the agent's own Ward Room post or thread names the record,
                        # and says when the 500 characters of input shown here leave part of it out.
                        source_line = episode_source_notice(ep, 500)
                        if source_line:
                            mem[MEMORY_SOURCE_KEY] = source_line
                        memory_list.append(mem)
```

### Section 5: `src/probos/cognitive/cognitive_agent.py`

**C1** (`_format_memory_section`)

SEARCH:
```
        for mem in memories:
            # Anchor header line (AD-567b)
            anchor_parts = []
```
REPLACE:
```
        # BF-1020 S3 (#1931): at use, as _sensorium_situation_ward_room_activity imports reader_line
        from probos.ward_room.cut_notice import MEMORY_SOURCE_KEY

        for mem in memories:
            # Anchor header line (AD-567b)
            anchor_parts = []
```

**C2** (`_format_memory_section`)

SEARCH:
```
            lines.append(header)
            lines.append(f"    {mem.get('input', '') or mem.get('reflection', '')}")
            # AD-1226: one extra line, only when this episode carries a ref to
```
REPLACE:
```
            lines.append(header)
            lines.append(f"    {mem.get('input', '') or mem.get('reflection', '')}")
            # BF-1020 S3 (#1931): a memory of the agent's own Ward Room post or thread names the record, and says when
            # part of it is not shown here. The recall builders set it; a value that is not a non-empty str adds nothing.
            source_line = mem.get(MEMORY_SOURCE_KEY)
            if type(source_line) is str and source_line:
                lines.append(f"    {source_line}")
            # AD-1226: one extra line, only when this episode carries a ref to
```

**C3** (`_recall_relevant_memories`)

SEARCH:
```
                _outcome_refs_on = _recall_outcome_refs_on(self._runtime)
                for ep in episodes:
                    mem = {
                        "input": ep.user_input[:200] if ep.user_input else "",
```
REPLACE:
```
                _outcome_refs_on = _recall_outcome_refs_on(self._runtime)
                # BF-1020 S3 (#1931): at use, as _sensorium_situation_ward_room_activity imports reader_line
                from probos.ward_room.cut_notice import MEMORY_SOURCE_KEY, episode_source_notice

                for ep in episodes:
                    mem = {
                        "input": ep.user_input[:200] if ep.user_input else "",
```

**C4** (`_recall_relevant_memories`)

SEARCH:
```
                        mem["anchor_department"] = anchors.department or ""
                        mem["anchor_participants"] = ", ".join(anchors.participants) if anchors.participants else ""
                        mem["anchor_trigger"] = anchors.trigger_type or ""
```
REPLACE:
```
                        mem["anchor_department"] = anchors.department or ""
                        mem["anchor_participants"] = ", ".join(anchors.participants) if anchors.participants else ""
                        mem["anchor_trigger"] = anchors.trigger_type or ""
                    # BF-1020 S3 (#1931): a memory of the agent's own Ward Room post or thread names the record, and
                    # says when the 200 characters of input shown here leave part of it out.
                    source_line = episode_source_notice(ep, 200)
                    if source_line:
                        mem[MEMORY_SOURCE_KEY] = source_line
```

**K3** (`_recall_relevant_memories`)

SEARCH:
```
        if intent.intent == "proactive_think":
            return observation

        # Guard: need runtime + episodic memory + crew check
```
REPLACE:
```
        if intent.intent == "proactive_think":
            # BF-1020 S3 (#1931): no second recall. The proactive loop's memories and their framing travel in
            # params["context_parts"] (ProactiveCognitiveLoop._gather_context), and both chain entries format memories
            # from the observation's top level only (BF-189), so they are carried there. The single-call proactive
            # path reads context_parts and never these two keys, so nothing renders twice.
            context_parts = intent.params.get("context_parts")
            if isinstance(context_parts, dict):
                for key in ("recent_memories", "_source_framing"):
                    if key in context_parts:
                        observation[key] = context_parts[key]
            return observation

        # Guard: need runtime + episodic memory + crew check
```

### Section 6: new tests

CREATE: `tests/test_bf1020_s3_episode_sources.py`

```python
"""BF-1020 S3 (#1931): a recalled Ward Room memory names its source record and says when its text is cut.

The unit tests build episodes as MessageStore and ThreadManager store them. The integration tests run a real
WardRoomService and a real EpisodicMemory on tmp_path: the store makes the reply or thread episode, the memory
persists it and reads it back, the agent's real recall path recalls it (for the proactive context, the ranking call
returns the episode the real memory read back, as tests/test_proactive.py drives _gather_context), and the real memory
section renders it; the id taken from the rendered line is then looked up through the real Ward Room. No LLM runs and
no test waits on the clock.
"""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.output_grounding import cited_ids, shown_hex_runs
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import composer_world_text
from probos.config import FirewallConfig, SystemConfig
from probos.events import EventType
from probos.types import AnchorFrame, Episode, IntentDescriptor, IntentMessage, RecallScore
from probos.ward_room import WardRoomService
from probos.ward_room.content_firewall import _PHANTOM_THREAD_RE, ContentFirewall
from probos.ward_room.cut_notice import (
    EPISODE_KEPT_CHARS,
    EPISODE_TEXT_CHARS,
    MEMORY_SOURCE_KEY,
    episode_source_notice,
    episode_text_counts,
)
from probos.ward_room.lookup import (
    LOOKUP_FOUND,
    MAX_OWN_RUNS_CHECKED,
    MAX_RAW_MATCHES,
    own_record_grounding,
    render_lookup,
)
from tests.test_proactive import _make_loop, _make_mock_agent, _make_mock_runtime

AGENT = "builder_builder_0_abc"
CALLSIGN = "Forge"
REF = "1a2b3c4d-0000-4000-8000-000000000001"
MARK = "1a2b3c4d"
HEAD = "[Ward Room reply] Engineering - Forge: "
BODY = ("Coolant loop table:\n" + "".join(f"| loop {n:03d} | {40 + n % 60} C | nominal |\n" for n in range(1, 200)))[
    :4023
]
UNCOUNTED = f"[source: your post {MARK}; its length was not recorded, so part of it may not be shown here.]"
QUESTION = "Which loop runs hottest?"
LABEL = "[UNVERIFIED \u2014 "  # the firewall's label at the start of a flagged body (messages.py and threads.py hold the dash)
_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open store keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


def _cut(shown: int, total: int, record: str, mark: str) -> str:
    return f"[cut: {shown:,} of {total:,} characters of {record} {mark}; the rest is not shown here.]"


def _reply(
    body: str,
    *,
    counts: bool = True,
    origin: str = f"wr-post:{REF}",
    user_input: str | None = None,
    outcomes: list[dict[str, Any]] | None = None,
) -> Episode:
    """A reply episode as MessageStore stores it: user_input ends with the body's first 500 characters."""
    outcome: dict[str, Any] = {"intent": "ward_room_post", "success": True, "is_reply": True}
    if counts:
        outcome.update(episode_text_counts(body[:500], body))
    return Episode(
        user_input=HEAD + body[:500] if user_input is None else user_input,
        timestamp=1_765_000_000.0,
        agent_ids=[AGENT],
        outcomes=[outcome] if outcomes is None else outcomes,
        reflection=f"Forge replied in thread 'Coolant readings': {body[:300]}",
        anchors=AnchorFrame(
            channel="ward_room", trigger_type="ward_room_reply", source_origin_id=origin, thread_id="thread-1",
        ),
    )


def _thread(title: str = "Coolant table", body: str = "y" * 3402) -> Episode:
    """A thread episode as ThreadManager stores it: user_input ends with the title."""
    return Episode(
        user_input=f"[Ward Room] Engineering - Forge: {title}",
        agent_ids=[AGENT],
        outcomes=[{"intent": "ward_room_post", "is_reply": False, **episode_text_counts(title, f"{title}\n{body}")}],
        anchors=AnchorFrame(channel="ward_room", trigger_type="ward_room_post", source_origin_id=f"wr-thread:{REF}"),
    )


class _Recaller(CognitiveAgent):
    """A minimal crew agent, as tests/test_ad1226_recall_artifact.py builds one for the real recall path."""

    agent_type = "recall_test"
    _handled_intents = {"direct_message"}
    instructions = "You are a test agent."
    intent_descriptors = [
        IntentDescriptor(name="direct_message", params={"text": "input"}, description="DM", tier="domain"),
    ]


def _recaller(runtime: Any) -> _Recaller:
    agent = _Recaller.__new__(_Recaller)
    agent.id = AGENT
    agent.sovereign_id = AGENT
    agent.agent_type = "recall_test"
    agent._runtime = runtime
    agent._question_classifier = None
    agent._retrieval_strategy_selector = None
    agent._spreading_activation = None
    return agent


async def _recall(memory: EpisodicMemory) -> list[dict[str, Any]]:
    """The agent's real recall for a direct message, driven as tests/test_ad1226_recall_artifact.py drives it."""
    runtime = SimpleNamespace(config=SystemConfig(), episodic_memory=memory, ontology=None, registry=None)
    intent = IntentMessage(intent="direct_message", params={"text": QUESTION}, target_agent_id=AGENT)
    observation = {"intent": "direct_message", "params": intent.params}
    with patch("probos.crew_utils.is_crew_agent", return_value=True):
        observation = await _recaller(runtime)._recall_relevant_memories(intent, observation)
    return observation.get("recent_memories") or []


async def _memory(tmp_path: Path) -> EpisodicMemory:
    memory = EpisodicMemory(db_path=str(tmp_path / "episodes.db"))
    await memory.start()
    _STARTED.append(memory)
    return memory


async def _vessel(tmp_path: Path) -> SimpleNamespace:
    """A real EpisodicMemory, and a real Ward Room that stores its episodes there; AGENT is subscribed to a channel."""
    memory = await _memory(tmp_path)
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"), episodic_memory=memory)
    await ward_room.start()
    _STARTED.append(ward_room)
    channel = (await ward_room.list_channels())[0]
    await ward_room.subscribe(AGENT, channel.id)
    return SimpleNamespace(memory=memory, ward_room=ward_room, channel=channel)


async def _long_reply(vessel: SimpleNamespace) -> tuple[Any, Any, Episode]:
    """The Captain opens a thread and AGENT replies with BODY; returns the thread, the post and AGENT's stored episode."""
    thread = await vessel.ward_room.create_thread(
        vessel.channel.id, "captain", "Coolant readings", "Post each loop's reading.", author_callsign="Captain",
    )
    post = await vessel.ward_room.create_post(thread.id, AGENT, BODY, author_callsign=CALLSIGN)
    [stored] = await vessel.memory.recent_for_agent(AGENT, k=5)
    assert len(BODY) == 4023 and stored.user_input.endswith(BODY[:500])  # premise: the episode keeps the first 500
    assert (stored.outcomes[0][EPISODE_TEXT_CHARS], stored.outcomes[0][EPISODE_KEPT_CHARS]) == (4023, 500)
    return thread, post, stored


def _line_after_text(rendered: list[str], memory: dict[str, Any]) -> str:
    return rendered[rendered.index(f"    {memory['input']}") + 1]


@pytest.mark.parametrize(("input_shown", "shown"), [(200, 200 - len(HEAD)), (500, 500 - len(HEAD))])
def test_a_cut_reply_memory_counts_the_characters_shown_and_names_its_post(input_shown: int, shown: int) -> None:
    assert len(BODY) == 4023 and len(HEAD) == 39  # premise
    assert episode_source_notice(_reply(BODY), input_shown) == _cut(shown, 4023, "your post", MARK)


def test_a_reply_memory_that_shows_the_whole_post_names_it_with_no_counts() -> None:
    assert episode_source_notice(_reply("Loop 4 reads 44 C."), 200) == f"[source: your post {MARK}.]"


def test_a_thread_memory_counts_the_title_a_newline_and_the_body() -> None:
    assert episode_source_notice(_thread(), 200) == _cut(13, 3416, "your thread's opening post", MARK)


@pytest.mark.parametrize("episode", [
    _reply(BODY, counts=False),
    Episode(user_input=HEAD + BODY[:500], outcomes=None, anchors=_reply(BODY).anchors),
], ids=["no_keys", "outcomes_not_a_list"])
def test_a_memory_stored_without_counts_names_its_post_and_says_its_length_was_not_recorded(episode: Any) -> None:
    assert episode_source_notice(episode, 200) == UNCOUNTED


@pytest.mark.parametrize("episode", [
    Episode(
        user_input="[Proactive thought] Forge: loop 4 runs hot",
        anchors=AnchorFrame(channel="duty_report", trigger_type="proactive_think", source_origin_id=f"wr-post:{REF}"),
    ),
    Episode(
        user_input=HEAD + "Loop 4 reads 44 C.",
        anchors=AnchorFrame(channel="duty_report", trigger_type="ward_room_reply", source_origin_id=f"wr-post:{REF}"),
    ),
    Episode(
        user_input="[Peer echo] Your reply was similar to Reyes's recent post (similarity 91%)",
        anchors=AnchorFrame(channel="ward_room", trigger_type="peer_repetition"),
    ),
    _reply(BODY, origin=""),
    _reply(BODY, origin="wr-post:"),
    _reply(BODY, origin=f"wr-thread:{REF}"),
    Episode(user_input=HEAD + "Loop 4 reads 44 C.", anchors=None),
    _reply(BODY, user_input=""),
    _reply(BODY, counts=False, user_input=""),
    _reply(BODY, user_input="Loop 4 reads 44 C."),
    MagicMock(),
], ids=[
    "thought", "other_channel", "peer_echo", "no_id", "empty_id", "other_kind", "no_anchors", "redacted",
    "redacted_uncounted", "counts_over_the_text", "mock",
])
def test_no_line_for_a_memory_that_is_not_of_the_agents_own_record_or_holds_no_text_of_it(episode: Any) -> None:
    assert episode_source_notice(episode, 200) == ""


@pytest.mark.parametrize(("whole", "kept"), [(4023, True), ("4023", 500), (4023, -1), (400, 500)])
def test_counts_that_are_not_whole_numbers_in_order_read_as_not_recorded(whole: Any, kept: Any) -> None:
    outcomes = [{"intent": "ward_room_post", EPISODE_TEXT_CHARS: whole, EPISODE_KEPT_CHARS: kept}]
    assert episode_source_notice(_reply(BODY, outcomes=outcomes), 200) == UNCOUNTED


@pytest.mark.parametrize("input_shown", [True, -1, 200.0])
def test_a_shown_length_that_is_not_an_int_of_zero_or_more_gives_no_line(input_shown: Any) -> None:
    assert episode_source_notice(_reply(BODY), input_shown) == ""


def test_each_line_cites_only_the_record_mark_and_never_reads_thread_then_an_id() -> None:
    lines = [
        episode_source_notice(_reply(BODY), 200),
        episode_source_notice(_reply("Loop 4 reads 44 C."), 200),
        episode_source_notice(_reply(BODY, counts=False), 200),
        episode_source_notice(_thread(), 200),
    ]
    assert all(lines)  # premise: each form gives a line
    for line in lines:
        assert cited_ids(line) == (MARK,)
        assert _PHANTOM_THREAD_RE.findall(line) == []
        assert "ward_room_lookup" not in line


def test_the_memory_section_prints_the_line_under_the_memory_text_and_nothing_else() -> None:
    agent = _recaller(None)
    plain = {"input": HEAD + "Loop 4 reads 44 C.", "reflection": "", "source": "direct"}
    base = agent._format_memory_section([plain])
    assert base[-3:] == [f"    {plain['input']}", "", "=== END SHIP MEMORY ==="]  # premise: the text ends the memory
    line = f"[source: your post {MARK}.]"
    assert agent._format_memory_section([{**plain, MEMORY_SOURCE_KEY: line}]) == [*base[:-2], f"    {line}", *base[-2:]]
    for value in ("", None, MagicMock()):
        assert agent._format_memory_section([{**plain, MEMORY_SOURCE_KEY: value}]) == base


@pytest.mark.parametrize("params", [
    {"context_parts": {"recent_memories": [{"input": "Loop 4 runs hot."}], "_source_framing": "framing"}},
    {"context_parts": {}},
    {"trust_score": 0.7},
], ids=["both", "neither", "no_context_parts"])
async def test_the_proactive_recall_carries_the_contexts_memories_and_framing_to_the_top_level_and_recalls_nothing(
    params: dict[str, Any],
) -> None:
    """The proactive loop's memories travel in params.context_parts; the chain entries read the top level (BF-189)."""
    memory = MagicMock()  # any recall would be recorded here
    runtime = SimpleNamespace(config=SystemConfig(), episodic_memory=memory, ontology=None, registry=None)
    intent = IntentMessage(intent="proactive_think", params=params, target_agent_id=AGENT)
    observation = {"intent": "proactive_think", "params": params}
    with patch("probos.crew_utils.is_crew_agent", return_value=True):
        carried = await _recaller(runtime)._recall_relevant_memories(intent, observation)
    context_parts = params.get("context_parts", {})
    assert carried is observation
    for key in ("recent_memories", "_source_framing"):
        if key in context_parts:
            assert carried[key] is context_parts[key]
        else:
            assert key not in carried
    assert memory.method_calls == []


async def test_a_long_reply_is_recalled_with_its_cut_and_the_id_on_the_line_reads_it_whole(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.ward_room.messages")
    vessel = await _vessel(tmp_path)
    thread, post, stored = await _long_reply(vessel)
    assert (
        f"BF-1020 S3: reply episode for post {post.id[:8]} keeps 500 of the post's 4023 characters (store: stored)"
        in caplog.text
    )

    memories = await _recall(vessel.memory)

    [memory] = [m for m in memories if MEMORY_SOURCE_KEY in m]
    start = len(stored.user_input) - 500
    line = _cut(200 - start, 4023, "your post", post.id[:8])
    assert (memory["input"], memory[MEMORY_SOURCE_KEY]) == (stored.user_input[:200], line)
    rendered = _recaller(None)._format_memory_section(memories)
    assert _line_after_text(rendered, memory) == f"    {line}"
    quoted = re.search(r"of your post (\S+);", _line_after_text(rendered, memory))
    assert quoted is not None
    ref = quoted.group(1)
    found = await vessel.ward_room.lookup_record(AGENT, ref)
    text = render_lookup(found)
    assert found.outcome == LOOKUP_FOUND
    assert f"Post {post.id} in thread {thread.id}" in text and BODY[:4000] in text
    assert ref in shown_hex_runs(composer_world_text({"_formatted_memories": "\n".join(rendered)}, []))


async def test_a_thread_the_agent_opened_is_recalled_naming_its_opening_post(tmp_path: Path) -> None:
    vessel = await _vessel(tmp_path)
    title, body = "Coolant loop table, all loops", BODY[:3000]
    thread = await vessel.ward_room.create_thread(vessel.channel.id, AGENT, title, body, author_callsign=CALLSIGN)
    [stored] = await vessel.memory.recent_for_agent(AGENT, k=5)
    assert stored.user_input.endswith(title) and len(stored.user_input) <= 200  # premise: recall shows the whole title

    memories = await _recall(vessel.memory)

    [memory] = [m for m in memories if MEMORY_SOURCE_KEY in m]
    line = _cut(len(title), len(title) + 1 + len(body), "your thread's opening post", thread.id[:8])
    assert memory[MEMORY_SOURCE_KEY] == line
    rendered = _recaller(None)._format_memory_section(memories)
    assert _line_after_text(rendered, memory) == f"    {line}"
    found = await vessel.ward_room.lookup_record(AGENT, thread.id[:8])
    assert found.outcome == LOOKUP_FOUND and body in render_lookup(found)


async def test_the_proactive_context_carries_the_line_for_a_recalled_reply(tmp_path: Path) -> None:
    vessel = await _vessel(tmp_path)
    _, post, stored = await _long_reply(vessel)
    assert len(stored.user_input) > 500  # premise: the proactive recall trims this memory's input
    agent = _make_mock_agent(agent_id=AGENT)
    rt = _make_mock_runtime(agents=[agent])
    rt.episodic_memory.count_for_agent = AsyncMock(return_value=1)
    rt.episodic_memory.recall_weighted = AsyncMock(return_value=[RecallScore(episode=stored, composite_score=0.5)])
    loop = _make_loop()
    loop.set_runtime(rt)

    context = await loop._gather_context(agent, 0.7)

    [memory] = context["recent_memories"]
    line = _cut(1000 - len(stored.user_input), 4023, "your post", post.id[:8])
    assert (memory["input"], memory[MEMORY_SOURCE_KEY]) == (stored.user_input[:500] + " [trimmed]", line)
    rendered = _recaller(None)._format_memory_section(context["recent_memories"])
    assert _line_after_text(rendered, memory) == f"    {line}"


async def test_a_reply_memory_stored_before_the_counts_reads_back_naming_its_post(tmp_path: Path) -> None:
    memory_store = await _memory(tmp_path)
    await memory_store.store(_reply(BODY, counts=False))
    [stored] = await memory_store.recent_for_agent(AGENT, k=5)
    assert EPISODE_TEXT_CHARS not in stored.outcomes[0]  # premise: an episode as the base store built it
    assert stored.anchors is not None and stored.anchors.source_origin_id == f"wr-post:{REF}"

    memories = await _recall(memory_store)

    [memory] = [m for m in memories if MEMORY_SOURCE_KEY in m]
    assert memory[MEMORY_SOURCE_KEY] == UNCOUNTED


class _ChainStep:
    """QUERY, ANALYZE or COMPOSE with no model call. Each records the memory section its context holds (what analyze.py
    and compose.py read, ``_formatted_memories``); COMPOSE also records BF-922's world text (its user prompt without
    the ANALYZE result)."""

    def __init__(self, sub_task_type: SubTaskType, result: dict[str, Any]) -> None:
        self.sub_task_type, self.result = sub_task_type, result
        self.memories: list[str] = []
        self.prompts: list[str] = []

    async def __call__(self, spec: Any, context: dict[str, Any], prior: list[SubTaskResult]) -> SubTaskResult:
        self.memories.append(context.get("_formatted_memories", "<absent>"))
        if self.sub_task_type == SubTaskType.COMPOSE:
            self.prompts.append(composer_world_text(context, prior))
        return SubTaskResult(sub_task_type=self.sub_task_type, name=spec.name, success=True, result=dict(self.result))


def _chain_agent() -> tuple[Any, dict[SubTaskType, _ChainStep]]:
    """A CognitiveAgent whose executor runs the three stand-ins; EVALUATE and REFLECT are optional and skipped."""
    steps = {
        SubTaskType.QUERY: _ChainStep(SubTaskType.QUERY, {}),
        SubTaskType.ANALYZE: _ChainStep(
            SubTaskType.ANALYZE, {"intended_actions": ["ward_room_post"], "contribution_assessment": "RESPOND"},
        ),
        SubTaskType.COMPOSE: _ChainStep(SubTaskType.COMPOSE, {"output": "Loop 4 still runs hot."}),
    }
    executor = SubTaskExecutor(config=None)
    for sub_task_type, step in steps.items():
        executor.register_handler(sub_task_type, step)
    agent: Any = CognitiveAgent(agent_id=AGENT, instructions="Test instructions.", runtime=None)
    agent.agent_type = "engineering_officer"
    agent.callsign = CALLSIGN
    agent.set_sub_task_executor(executor)
    return agent, steps


async def test_the_proactive_chain_shows_analyze_and_compose_the_memories_and_the_line_the_proactive_context_holds(
    tmp_path: Path,
) -> None:
    """The real _gather_context builds the memory (as I3), the real perceive nests it under params.context_parts, the
    real _recall_relevant_memories carries it to the top level, and the real _execute_chain_with_intent_routing formats
    it for ANALYZE (triage) and again for COMPOSE (phase 2, the same observation). The control skips the recall: the
    chain then shows no memory, as at base."""
    vessel = await _vessel(tmp_path)
    _, post, stored = await _long_reply(vessel)
    agent = _make_mock_agent(agent_id=AGENT)
    rt = _make_mock_runtime(agents=[agent])
    rt.episodic_memory.count_for_agent = AsyncMock(return_value=1)
    rt.episodic_memory.recall_weighted = AsyncMock(return_value=[RecallScore(episode=stored, composite_score=0.5)])
    loop = _make_loop()
    loop.set_runtime(rt)
    context = await loop._gather_context(agent, 0.7)
    [memory] = context["recent_memories"]
    line = memory[MEMORY_SOURCE_KEY]
    framing = context.get("_source_framing")
    assert line == _cut(1000 - len(stored.user_input), 4023, "your post", post.id[:8])  # premise: the S3 line
    assert framing is not None and framing.header  # premise: the context holds the recall's framing

    def think() -> IntentMessage:
        return IntentMessage(
            intent="proactive_think", params={"context_parts": context, "trust_score": 0.7}, target_agent_id=AGENT,
        )

    control_agent, control = _chain_agent()
    skipped = await control_agent.perceive(think())
    assert "recent_memories" not in skipped and "_source_framing" not in skipped  # premise: perceive nests them only
    await control_agent._execute_chain_with_intent_routing(skipped)
    assert control[SubTaskType.ANALYZE].memories == [""]  # premise: without the carry the chain shows no memory
    assert control[SubTaskType.COMPOSE].memories == [""]

    chain_agent, steps = _chain_agent()
    message = think()
    observation = await chain_agent.perceive(message)
    observation = await chain_agent._recall_relevant_memories(message, observation)
    await chain_agent._execute_chain_with_intent_routing(observation)

    [analyzed] = steps[SubTaskType.ANALYZE].memories
    [composed] = steps[SubTaskType.COMPOSE].memories
    assert analyzed == composed  # phase 2 formats the same observation again; nothing empties it
    assert framing.header in analyzed and f"    {memory['input']}\n    {line}" in analyzed
    [prompt] = steps[SubTaskType.COMPOSE].prompts
    assert f"## Your Episodic Memories\n\n{composed}" in prompt
    assert post.id[:8] in shown_hex_runs(prompt)  # BF-922's world text grounds the id the line names


def _firewall_over(vessel: SimpleNamespace) -> MagicMock:
    """The default content firewall over authors at 0.5, below scan_trust_threshold (0.65), on the posts and the
    threads as startup/finalize.py wires it; returns its event sink."""
    trust = MagicMock()
    trust.get_score = MagicMock(return_value=0.5)
    emit = MagicMock()
    firewall = ContentFirewall(trust_network=trust, emit_event_fn=emit, config=FirewallConfig())
    vessel.ward_room._messages.set_content_firewall(firewall)
    vessel.ward_room._threads.set_content_firewall(firewall)
    return emit


def _flagged_authors(emit: MagicMock) -> list[str]:
    return [
        call.args[1]["agent_id"] for call in emit.call_args_list
        if call.args and call.args[0] == EventType.CONTENT_CONTAGION_FLAGGED.value
    ]


def _flag_events(emit: MagicMock, author: str) -> list[tuple[list[str], str]]:
    """The (reasons, severity) of each flag event that names ``author``."""
    return [
        (call.args[1]["reasons"], call.args[1]["severity"]) for call in emit.call_args_list
        if call.args and call.args[0] == EventType.CONTENT_CONTAGION_FLAGGED.value and call.args[1]["agent_id"] == author
    ]


def _named(line: str) -> str:
    """The 8 characters a memory line names its record by."""
    found = re.search(r"your (?:post|thread's opening post) ([0-9a-f]{8})[;.]", line)
    assert found is not None, line
    return found.group(1)


class _Rows:
    def __init__(self, rows: list[tuple[str]]) -> None:
        self._rows = rows

    async def __aenter__(self) -> _Rows:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def fetchall(self) -> list[tuple[str]]:
        return list(self._rows)


class _Db:
    """What own_record_grounding reads: each query is recorded and answered with the rows given for its table."""

    def __init__(self, *, posts: tuple[str, ...] = (), threads: tuple[str, ...] = (), fail: bool = False) -> None:
        self.queries: list[tuple[str, tuple[Any, ...]]] = []
        self._rows = {"posts": [(i,) for i in posts], "threads": [(i,) for i in threads]}
        self._fail = fail

    def execute(self, sql: str, params: tuple[Any, ...]) -> _Rows:
        if self._fail:
            raise RuntimeError("database is locked")
        self.queries.append((sql, params))
        return _Rows(self._rows["threads" if "FROM threads" in sql else "posts"])


@pytest.mark.parametrize("kind", ["reply", "thread"])
async def test_a_post_citing_its_authors_own_records_by_the_ids_its_memories_name_is_stored_with_no_label(
    tmp_path: Path, kind: str,
) -> None:
    """The ids come from the lines of the author's own episodes as the real EpisodicMemory reads them back; the author
    looks nothing up, so S2's grounding holds none of them. Each write goes to a fresh destination."""
    vessel = await _vessel(tmp_path)
    _, post, stored = await _long_reply(vessel)
    opened = await vessel.ward_room.create_thread(
        vessel.channel.id, AGENT, "Coolant loop table", "Loop 4 runs hot.", author_callsign=CALLSIGN,
    )
    [thread_episode] = [
        episode for episode in await vessel.memory.recent_for_agent(AGENT, k=5)
        if episode.anchors is not None and episode.anchors.source_origin_id == f"wr-thread:{opened.id}"
    ]
    post_mark = _named(episode_source_notice(stored, 200))
    thread_mark = _named(episode_source_notice(thread_episode, 200))
    assert (post_mark, thread_mark) == (post.id[:8], opened.id[:8])  # premise: each line names its record
    emit = _firewall_over(vessel)
    assert vessel.ward_room._lookup_grounding.grounding_text(AGENT) == ""  # premise: nothing looked up
    citing = f"My post {post_mark} and my thread {thread_mark} hold the loop table."

    async def write(author: str) -> str:
        if kind == "thread":  # a new thread's context is its title
            return (await vessel.ward_room.create_thread(vessel.channel.id, author, "Loop table again", citing)).body
        dest = await vessel.ward_room.create_thread(
            vessel.channel.id, "captain", "Current record", "Compare the table.", author_callsign="Captain",
        )
        return (await vessel.ward_room.create_post(dest.id, author, citing)).body

    other = await write("medic-1")
    assert other.startswith(LABEL) and "phantom_thread_ref" in other, "premise: the context holds neither id"
    assert await write(AGENT) == citing
    assert _flagged_authors(emit) == ["medic-1"]


@pytest.mark.parametrize(("case", "reason"), [("invented", "ungrounded_hex_ids"), ("another_author", "phantom_thread_ref")])
async def test_an_invented_id_or_another_authors_record_beside_an_own_record_is_still_labelled(
    tmp_path: Path, case: str, reason: str,
) -> None:
    vessel = await _vessel(tmp_path)
    captains, post, _ = await _long_reply(vessel)
    _firewall_over(vessel)
    body = {
        "invented": f"My post {post.id[:8]} cites e1e2e3e4 and f5f6f7f8.",
        "another_author": f"My post {post.id[:8]} answers thread {captains.id[:8]}.",
    }[case]
    dest = await vessel.ward_room.create_thread(
        vessel.channel.id, "captain", "Current record", "Compare the table.", author_callsign="Captain",
    )
    assert (await vessel.ward_room.create_post(dest.id, AGENT, body)).body == f"{LABEL}{reason}] {body}"


@pytest.mark.parametrize(("author", "body", "with_db"), [
    (AGENT, "Read the loop table.", True),
    ("", "Read aa11bb22.", True),
    (AGENT, "Read aa11bb22.", False),
], ids=["no_run", "blank_author", "no_db"])
async def test_own_record_grounding_gives_nothing_and_asks_nothing_without_a_run_an_author_or_a_store(
    author: str, body: str, with_db: bool,
) -> None:
    db = _Db(posts=(REF,), threads=(REF,))
    assert await own_record_grounding(db if with_db else None, author, body) == ""
    assert db.queries == []


async def test_own_record_grounding_gives_nothing_and_logs_when_a_query_fails(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger="probos.ward_room.lookup")
    assert await own_record_grounding(_Db(fail=True), AGENT, "Read aa11bb22.") == ""
    assert f"BF-1020 S3: own-record grounding for {AGENT[:8]} failed" in caplog.text


async def test_own_record_grounding_asks_at_most_its_bound_of_runs_ids_with_a_letter_first() -> None:
    letters = [f"a{n:05d}" for n in range(1, MAX_OWN_RUNS_CHECKED + 3)]
    db = _Db()
    assert await own_record_grounding(db, AGENT, " ".join(["20261208", *letters])) == ""
    expected = letters[:MAX_OWN_RUNS_CHECKED]
    assert [params for _, params in db.queries] == [
        (AGENT, 6, run, MAX_RAW_MATCHES) for run in expected for _ in ("posts", "threads")
    ]
    assert [sql.split(" WHERE ")[0] for sql, _ in db.queries] == (
        ["SELECT id FROM posts", "SELECT id FROM threads"] * MAX_OWN_RUNS_CHECKED
    )
    assert all(sql.endswith("WHERE author_id = ? AND substr(id, 1, ?) = ? LIMIT ?") for sql, _ in db.queries)


async def test_own_record_grounding_gives_each_own_post_id_and_each_own_thread_also_after_the_word_thread(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.ward_room.lookup")
    post_id, thread_id = "a1b2c3d4-0000-4000-8000-000000000001", "b5c6d7e8-0000-4000-8000-000000000002"
    db = _Db(posts=(post_id,), threads=(thread_id,))
    grounding = await own_record_grounding(db, AGENT, "Read a1b2c3d4 and b5c6d7e8.")
    assert grounding == f"{post_id} thread {thread_id}"
    assert f"BF-1020 S3: a post by {AGENT[:8]} names 2 of its own records" in caplog.text


@pytest.mark.parametrize("kind", ["reply", "thread"])
async def test_a_citation_after_the_word_thread_of_an_own_thread_the_context_holds_as_a_bare_id_is_stored_with_no_label(
    tmp_path: Path, kind: str,
) -> None:
    """The phantom check needs the text ``thread <id>`` in the context; a bare id there grounds the hex check only. The
    destination's context holds the bare id: a reply's in another member's earlier post, a new thread's in its title.
    Each write goes to a fresh destination."""
    vessel = await _vessel(tmp_path)
    emit = _firewall_over(vessel)
    own = await vessel.ward_room.create_thread(
        vessel.channel.id, AGENT, "Coolant loop table", "Loop 4 runs hot.", author_callsign=CALLSIGN,
    )
    mark = own.id[:8]
    body = f"As I wrote in thread {mark}, loop 4 runs hot."
    title = f"Re [{mark}] table"

    async def write(author: str) -> tuple[str, str]:
        """Writes ``body`` as ``author``; returns the destination's context text and the stored body."""
        if kind == "thread":
            return title, (await vessel.ward_room.create_thread(vessel.channel.id, author, title, body)).body
        dest = await vessel.ward_room.create_thread(
            vessel.channel.id, "captain", "Current record", "Compare the table.", author_callsign="Captain",
        )
        seed = await vessel.ward_room.create_post(dest.id, "medic-1", f"See [{mark}] for the table.", author_callsign="Doc")
        assert seed.body == f"See [{mark}] for the table."  # premise: the seed is stored plain
        return seed.body, (await vessel.ward_room.create_post(dest.id, author, body)).body

    context, other = await write("medic-2")
    assert mark in shown_hex_runs(context) and f"thread {mark}" not in context  # premise: the bare id only
    assert other == f"{LABEL}phantom_thread_ref] {body}", "premise: the first scan over that context flags it"
    assert (await write(AGENT))[1] == body
    assert AGENT not in _flagged_authors(emit)


@pytest.mark.parametrize("kind", ["reply", "thread"])
async def test_the_label_and_the_flag_event_carry_the_last_scans_reasons_and_severity(tmp_path: Path, kind: str) -> None:
    """Own-record grounding changes the scan: the citation of the author's own thread after the word thread is grounded
    and the three invented ids stay ungrounded, so the reasons drop from two (medium) to one (low). Each write goes to a
    fresh destination, so a labelled body never enters the next write's context."""
    vessel = await _vessel(tmp_path)
    emit = _firewall_over(vessel)
    own = await vessel.ward_room.create_thread(
        vessel.channel.id, AGENT, "Coolant loop table", "Loop 4 runs hot.", author_callsign=CALLSIGN,
    )
    body = f"As I wrote in thread {own.id[:8]}, loops e1e2e3e4, f5f6f7f8 and a9a8a7a6 run hot."

    async def write(author: str) -> str:
        if kind == "thread":
            return (await vessel.ward_room.create_thread(vessel.channel.id, author, "Loop table again", body)).body
        dest = await vessel.ward_room.create_thread(
            vessel.channel.id, "captain", "Current record", "Compare the table.", author_callsign="Captain",
        )
        return (await vessel.ward_room.create_post(dest.id, author, body)).body

    assert await write("medic-1") == f"{LABEL}ungrounded_hex_ids, phantom_thread_ref] {body}", "premise: first scan"
    assert _flag_events(emit, "medic-1") == [(["ungrounded_hex_ids", "phantom_thread_ref"], "medium")]  # premise
    assert await write(AGENT) == f"{LABEL}ungrounded_hex_ids] {body}"
    assert _flag_events(emit, AGENT) == [(["ungrounded_hex_ids"], "low")]
```

### Section 6a: `tests/test_bf1020_s2_whole_post_lookup.py` (two premise lines of slice 2's test file)

LaForge wrote the records these lines cite (`_source_with_replies`, `:233-238`). Under D9 LaForge's citation is grounded, so the "not grounded" control must be an author who wrote none of them (Chapel, a Medical member). Slice 2's design does not change.

**W1**

SEARCH:
```
    assert (await write(LAFORGE, cited)).startswith(LABEL), "premise: the destination's context holds none of them"
```
REPLACE:
```
    # Chapel wrote none of the cited records, so BF-1020 S3's own-record grounding gives her nothing.
    assert (await write(CHAPEL, cited)).startswith(LABEL), "premise: the destination's context holds none of them"
```

**W2**

SEARCH:
```
    assert (await wr.create_post(other.id, LAFORGE, cited)).body.startswith(LABEL), "premise: not grounded otherwise"
```
REPLACE:
```
    # Chapel wrote none of the cited records (LaForge did; BF-1020 S3 grounds an author's own records).
    assert (await wr.create_post(other.id, CHAPEL, cited)).body.startswith(LABEL), "premise: not grounded otherwise"
```

### Section 7: trackers

**P-T1** (`PROGRESS.md`; the new entry goes directly under the title, above S4's)

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1020 S3 (2026-12-09), #1931 slice 3 of 4 -- a recalled Ward Room memory of the agent's own post or thread names that record by id and says when its text is cut.**
- **The change.** `ward_room/messages.py` and `ward_room/threads.py`: the reply and thread episodes record, in their outcome, the whole length of the record's text (`wr_text_chars`; for a thread, the title, a newline and the body) and how many of its characters `user_input` keeps (`wr_kept_chars`; 500 of a reply's body, a thread's title). The record id was already stored in the episode's anchors (`source_origin_id`, AD-663). Both recall paths (`CognitiveAgent._recall_relevant_memories`, 200 characters of input; `ProactiveCognitiveLoop._gather_context`, 500) set `wr_source` from `cut_notice.episode_source_notice`, and `_format_memory_section`, the one renderer of recalled memories, prints it on its own line under the memory: `[cut: 161 of 4,023 characters of your post 1a2b3c4d; the rest is not shown here.]`; `[source: your post 1a2b3c4d.]` when the memory shows the whole post; `[source: your post 1a2b3c4d; its length was not recorded, so part of it may not be shown here.]` for an episode stored before this change. A thread is `your thread's opening post`. The id is its first 8 characters, the form `ward_room_lookup` takes; the line names no reader. A proactive think's chain now shows these memories: `_recall_relevant_memories` carries the proactive loop's `context_parts["recent_memories"]` and `["_source_framing"]` to the observation's top level (no second recall). Before this change, situation-review ANALYZE and COMPOSE of every proactive chain showed no recalled memory, because the BF-189 pre-format read only the top level and those memories travel nested; the AD-646 source line still told the agent it drew on N episodes. Each such prompt gains the memory section the single-call proactive path already sends (about 4,000 characters). A reply episode of a post longer than it keeps logs `BF-1020 S3: reply episode for post <id8> keeps 500 of the post's <n> characters (store: <outcome>)`. When the content firewall flags a post or thread, the store adds the ids of the author's own posts and threads its body names (`ward_room/lookup.py` `own_record_grounding`; whether or not the context already holds them as bare ids) and scans again, so a crew member citing its own record by the id its memory shows is not labelled; an invented id or another author's record is scanned as before.
- **Not in this change.** No episode field and no stored key changes: the counts are two keys of the existing outcome dict, and an older episode reads back with none. The other episode renderers (the AD-980a interpretation, AD-657 exemplars, the Oracle's episodic tier, cross-agent recall), the proactive recall's `[trimmed]` marker and the intent recall's unmarked 200-character cut of every other memory are unchanged. The lookup offset is not carried in the episode. Guard `tests/test_bf1020_s3_episode_sources.py`. Contract `prompts/bf-1020-s3-episode-sources.md`.
```

**P-T2** (`DECISIONS.md`; the new entry goes directly under the Era V heading, above S4's)

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1020 S3 -- a recalled Ward Room memory names its source record by id and says when its text is cut (2026-12-09, #1931)

- *Scope.* `ward_room/cut_notice.py` (`episode_text_counts`, `episode_source_notice`, `EPISODE_TEXT_CHARS`, `EPISODE_KEPT_CHARS`, `MEMORY_SOURCE_KEY`), `ward_room/messages.py` and `ward_room/threads.py` (the reply and thread episodes' outcome), `proactive.py` and `cognitive/cognitive_agent.py` (the two recall builders, `_format_memory_section` and `_recall_relevant_memories`' proactive return); new `tests/test_bf1020_s3_episode_sources.py`. Contract `prompts/bf-1020-s3-episode-sources.md`.
- *The id.* Read from `anchors.source_origin_id` (`wr-post:<id>` or `wr-thread:<id>`, AD-663), which the store already wrote; shown as its first 8 characters, the form `ward_room_lookup` takes. A thread is named by its opening post, so the line never reads `thread` before an id (the content firewall's phantom-reference check).
- *The counts.* Two int keys in the existing outcome dict, stored as free JSON in `outcomes_json`: not a stored-schema change, and an older episode reads back with none (its line says its length was not recorded). Rejected: `AnchorFrame` or `Episode` fields (an older build reads a newer row through `AnchorFrame(**...)` and would raise), a notice written into `user_input` (it changes what is embedded, deduplicated and gated, and leaves the recall's own cut unmarked), and the whole body in the episode (memory and prompt size; the lookup reads posts whole).
- *Where the cut is marked.* At recall: the line states the characters of the record the recall shows (the store's 500 and the recall's 200 or 500 as one count) against the whole length.
- *No reader named.* The memory section reaches the two ANALYZE prompts that offer `ward_room_lookup` (each teaches that an id's first 8 characters are enough), and also DM ANALYZE, COMPOSE and the one-shot paths, which offer none. The id is the memory's provenance, as a channel item's mark is.
- *Which memories.* Only the agent's own reply and thread episodes (channel `ward_room`, trigger `ward_room_reply` or `ward_room_post`). The proactive thought episode names a post the agent read, not one it wrote, and gets no line; cross-agent recall builds its own memories and gets none.
- *Offset.* Not carried: the reply episode's source is the agent's own post, which the lookup reads from its start with a header naming the next offset; carrying a lookup's offset would need a new parameter through `create_post`, which S2 rejected.
- *Gates.* BF-922 grounds the id (COMPOSE's world text holds the memory section). The content firewall would label it at one citation after `thread` and at one beside any other ungrounded id, on a record the author wrote, and the line reaches paths with no lookup; so, as S2's grounding does for what a lookup shows, the store grounds the author's own records: when the first scan flags a body, `lookup.own_record_grounding` gives the ids of the posts and threads that author wrote whose id starts with a run of the body (at most `MAX_OWN_RUNS_CHECKED`, 8, those with a letter a-f first; a run the context holds as a bare id is asked too: the phantom check needs `thread <id>`), and the body is scanned again. Scoped to the author, it shows no record the author did not write (the reason S2 rejected grounding any stored id); read from the tables, it holds across a restart. Rejected: noting memory ids into S2's per-reader grounding at recall (lost after an hour or a restart, churns its bound, and the cognitive layer would reach the service) and dropping the id from the line (the issue asks the memory to name its post).
- *Proactive chain.* The proactive loop's memories reach the chain by a copy to the observation's top level at `_recall_relevant_memories`' `proactive_think` return. This is BF-189's stated scope (situation review and COMPOSE), never reached because the memories travel in `params.context_parts`. Every proactive chain's situation-review ANALYZE and COMPOSE prompts now carry the memory section the single-call path sends. Rejected: reading `context_parts` at both chain entries (two copies, and the external chain needs a third); a second recall (duplicates the loop's).
```

The ledger pair is regenerated afterwards by `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

| # | Mutation | Killed by |
|---|---|---|
| M1 | the channel check removed | U5 (other_channel) |
| M2 | `record_id = origin.partition(":")[2]` (the tag check removed) | U5 (other_kind) |
| M3 | `not text` removed | U5 (redacted_uncounted) |
| M4 | `if kept > len(text): return ""` removed | U5 (counts_over_the_text) |
| M5 | `type(...) is int` in `_recorded_counts` changed to `isinstance(..., int)` | U6 (4023, True) |
| M6 | `0 <= kept` removed | U6 (4023, -1) |
| M7 | `kept <= whole` removed | U6 (400, 500) |
| M8 | `min(len(text), input_shown)` changed to `len(text)` | U1 (200); I1 |
| M9 | the `input_shown` checks removed | U7 (True gives a line; -1 gives "0 of"; 200.0 raises) |
| M10 | the whole-record line returned when the text is cut | U1; I1 |
| M11 | the cut line returned when the text is whole (`_counts` ignored) | U2 |
| M12 | the mark is the whole id | U1; I1 |
| M13 | the thread record named `your thread` | U3; U8 (phantom pattern) |
| M14 | `_recorded_counts` returns None always | U1; I1 |
| M15 | the intent builder passes 500 | I1 |
| M16 | the proactive builder passes 200 | I3; I5 |
| M17 | the intent builder sets no key | I1; I2; I4 |
| M18 | the renderer does not print the line | U9; I1; I2; I3; I5 |
| M19 | the renderer prints the line before the text | U9 |
| M20 | the renderer's `type(...) is str` check removed (`if source_line:`) | U9 (mock) |
| M21 | `**text_counts` removed from the reply outcome | I1 (premise keys) |
| M22 | the reply records `episode_text_counts(body, body)` | I1 (premise kept 500) |
| M23 | the thread records `episode_text_counts(title, body)` | I2 |
| M24 | `**text_counts` removed from the thread outcome | I2 (the line becomes the uncounted form) |
| M25 | the reply log removed | I1 (caplog) |
| M26 | the `isinstance(outcomes, list)` check in `_recorded_counts` removed | U4 (outcomes_not_a_list) |
| M27 | `episode_text_counts` returns its two counts swapped | I1 (premise keys) |
| M28 | the second scan removed from `create_post` | G1 (reply) |
| M29 | the second scan removed from `create_thread` | G1 (thread) |
| M30 | the first scan kept and passed to `record_flag` (the label from the last scan) | G8 (flag event reasons and severity) |
| M31 | `author_id = ?` removed from both queries | G2 (another_author); G5 |
| M32 | `own_record_grounding` gives the body's runs, each also as `thread <run>`, with no query | G2 (invented) |
| M33 | a thread row given without `thread ` | G1; G6 |
| M34 | the posts query removed | G6 |
| M35 | the context filter reintroduced (`_fw_ctx` passed; runs it holds skipped) | G7 (both) |
| M36 | the author check removed | G3 (blank_author) |
| M37 | the `except` re-raises | G4 |
| M38 | `[:MAX_OWN_RUNS_CHECKED]` removed | G5 |
| M39 | the letter-first order removed | G5 |
| M40 | the info log removed | G6 |
| M41 | K3: the memories not carried | U10 (both); I5 |
| M42 | K3: the framing not carried | U10 (both); I5 (framing header) |
| M43 | K3: the carry inverted (`if key not in context_parts`) | U10 (both, neither); I5 |
| M44 | K3: the `isinstance(context_parts, dict)` check removed | U10 (no_context_parts raises) |
| M45 | `record_flag` called for the first scan before the second scan | G1 (a flag event names the author); G8 (two events) |
| M46 | the label built from the first scan | G8 |

U1 to U10 are the unit tests and I1 to I5 the integration tests, in section 5's order.

Not killed, and recorded: `_recorded_counts` reading only `outcomes[0]` (each producer writes one outcome).

Not a mutant: K3 writing `None` for a key the context lacks (`observation[key] = context_parts.get(key)`) reads the same to every consumer (None is no memories and no framing); U10 fails it anyway, because it asserts the key absent.

## 8. Focused command and gate

How the set was built:
- S2 and S4's 70 files, because this slice is built on their tree.
- The new file.
- Every test file that calls `_format_memory_section` (14; 1 already in the set).
- Every test file that calls `_recall_relevant_memories(` (14; 1 already in the set) or scans its source (`test_ad584_recall_qa_fix.py`, `test_ad981b_recall_confidence_gating.py`; `test_ad979d_slice2_live_wiring.py` is counted above).
- Every other test file that names `recent_memories` (4 new: `test_proactive`, `test_ad723_sensorium_dispatch`, `test_bf037_ontology_rendering`, and `test_ad604_spreading_activation`, which is counted with the recall callers).
- Every test file that holds `[Ward Room reply]` or `[Ward Room] ` (7; 5 new).
- The provenance and episode-source files (`test_ad663_provenance_producers`, `test_ad577_temporal_sequence`, `test_bf938_episode_source_guard`, `test_ad657_trace_exemplars`).
- The files that build a Ward Room store with an episodic memory (`test_peer_repetition_credits`, `test_ad1360_s2b_entry_chains`, `test_bf920_cross_agent_verification`).
- Every test file that names `proactive.py` or `cognitive_agent.py` by path (28; 22 new), and the two tests that read the path-naming fixtures (`test_ad1346_admission_file_write_census`, `test_bf925_guard_names`).
- The files that name `_recall_relevant_memories` without calling it, and the routed-think harnesses that run `_execute_chain_with_intent_routing` (10 new, for the proactive carry, K3): `test_fallback_learning`, `test_temporal_context`, `test_bf932_reply_path_timing`, `test_bf924_compilation_trust`, `test_cognitive_skill_596b`, `test_bf632_dm_recall_query`, `test_bf630_keyword_search_nl`, `test_bf1016_one_decision_per_think`, `test_bf1016_s2_compose_reads_the_decision`, `test_ad1270_boot_camp_repair_a1`.

144 files. Limit: the tests that reach the recall builders only through a whole proactive cycle or notification chain, without naming them, are left to the broad gate. There, an episode the test stores by hand carries no `source_origin_id`, so it renders as at base.

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1020_s3_episode_sources.py tests/test_bf1020_s4_notification_replies.py tests/test_bf1020_s2_whole_post_lookup.py tests/test_ad1347_s4_ward_room_lookup.py tests/test_ad1347_s4_chain_lookup.py tests/test_bf1020_s1_cut_notices.py tests/test_bf922_output_grounding.py tests/test_ad1270_boot_camp_trust.py tests/test_ad1346_admission_store_writes.py tests/test_trigger_learning.py tests/test_issue1419_failed_start_rollback.py tests/test_bf934_s1_decision_routing.py tests/test_bf934_s3_intended_actions_ledger.py tests/test_bf907_trust_identity.py tests/test_bf901_s2_journal_token_provenance.py tests/test_bf688_chain_priority_inheritance.py tests/test_bf213_proactive_action_vocabulary.py tests/test_bf186_compose_standing_orders.py tests/test_bf189_chain_memory_context.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad653_dynamic_register.py tests/test_ad646b_chain_parity.py tests/test_ad649_communication_context.py tests/test_ad650_analytical_depth.py tests/test_ad644_phase3_situation_awareness.py tests/test_ad645_composition_briefs.py tests/test_ad646_cognitive_baseline.py tests/test_ad643a_intent_routing.py tests/test_ad644_phase1_duty_context.py tests/test_ad644_phase2_innate_faculties.py tests/test_ad635f_clinical_proactive_context.py tests/test_ad632b_query_handler.py tests/test_ad632c_analyze_handler.py tests/test_ad462f_memory_refs.py tests/test_ad1258_self_knowledge.py tests/test_ad1260_wellness_domain.py tests/test_layer_boundaries.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1346_admission_service.py tests/test_ad1346_admission_store_census.py tests/test_ad1358_s2_a2_repairs.py tests/test_ad1358_s2_lookup_claim.py tests/test_ad529_contagion_firewall.py tests/test_ad615_wardroom_db_hardening.py tests/test_ad630_leadership_feedback.py tests/test_architect_agent.py tests/test_bf1021_content_firewall_ids.py tests/test_bf921_counselor_event_delivery.py tests/test_bf934_s2_secondary_gates.py tests/test_bf953_read_floor_spellings.py tests/test_social_verification.py tests/test_ward_room_identity_keys.py tests/test_ad1324_srp_layout.py tests/test_ad616_router_hot_path.py tests/test_ad628i_drill_due_checker.py tests/test_ad623_dm_convergence.py tests/test_ad637c_wardroom_nats.py tests/test_bf190_bf191_route_evaluate.py tests/test_bf236_dispatch_dedup_gate.py tests/test_bf602_ward_room_shutdown_quiesce.py tests/test_ward_room_agents.py tests/test_ad1036_exogenous_mention.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad625_comm_discipline.py tests/test_bf156_dm_delivery.py tests/test_bf157_mention_response.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1346_admission_ticket_issue.py tests/test_ad1337_render_seam.py tests/test_ad626_skill_activation.py tests/test_ad1030_salience.py tests/test_ad1226_recall_artifact.py tests/test_ad567b_anchor_recall.py tests/test_ad575_self_awareness.py tests/test_ad588_telemetry_introspection.py tests/test_ad666_sensorium.py tests/test_ad979d_slice2_live_wiring.py tests/test_bf950_oracle_result_age.py tests/test_memory_integrity.py tests/test_provenance_boundary.py tests/test_self_monitoring.py tests/test_source_governance.py tests/test_cognitive_agent.py tests/test_bf984_recall_gate_coverage.py tests/test_bf138_sovereign_id_completion.py tests/test_ad604_spreading_activation.py tests/test_ad570c_nl_anchor_query.py tests/test_ad1360_s1_cycle_trace.py tests/test_ad1360_s2a_producers.py tests/test_ad1360_s2b_entry_chains.py tests/test_ad1357_context_manifest.py tests/test_ad1358_s1_head_to_head.py tests/test_ad1038_remember_know_render.py tests/test_ad1034_cognitive_spine.py tests/test_ad584_recall_qa_fix.py tests/test_ad981b_recall_confidence_gating.py tests/test_proactive.py tests/test_ad723_sensorium_dispatch.py tests/test_bf037_ontology_rendering.py tests/test_ward_room.py tests/test_selective_encoding.py tests/test_bf139_140_probe_hardening.py tests/test_ad567a_anchor_metadata.py tests/test_ad663_provenance_producers.py tests/test_ad577_temporal_sequence.py tests/test_bf938_episode_source_guard.py tests/test_ad657_trace_exemplars.py tests/test_peer_repetition_credits.py tests/test_bf920_cross_agent_verification.py tests/test_combo_a_ad576b_retry.py tests/test_bf949_notebook_reader_identity.py tests/test_bf925_event_log_window.py tests/test_bf874_dm_callsign_and_fail_closed.py tests/test_bf791_bf792_bypass_egress.py tests/test_bf798_cache_replays_no_provenance.py tests/test_bf257_dm_receive_rate_limiter.py tests/test_bf163_dm_send_flood.py tests/test_bf164_stale_unread_dm.py tests/test_ad722_avatar_telemetry.py tests/test_ad721d_propose_appearance.py tests/test_ad614_dm_conversation_termination.py tests/test_ad591_quality_aware_budget.py tests/test_ad590_composite_score_floor.py tests/test_ad584c_scoring_rebalance.py tests/test_ad1355_birth_chamber_removed.py tests/test_ad1270_boot_camp_orientation.py tests/test_ad1204_approval_resumes_the_turn.py tests/test_ad1180_agentic_disposition.py tests/test_ad1164_continue_or_ask.py tests/test_ad1156_plan_mode_scope.py tests/test_ad1025b_path_anchoring.py tests/test_ad1346_admission_file_write_census.py tests/test_bf925_guard_names.py tests/test_fallback_learning.py tests/test_temporal_context.py tests/test_bf932_reply_path_timing.py tests/test_bf924_compilation_trust.py tests/test_cognitive_skill_596b.py tests/test_bf632_dm_recall_query.py tests/test_bf630_keyword_search_nl.py tests/test_bf1016_one_decision_per_think.py tests/test_bf1016_s2_compose_reads_the_decision.py tests/test_ad1270_boot_camp_repair_a1.py -q -n 0
```

Then:
1. Regenerate the ledger pair with `scripts/gen_ad_ledger.py`.
2. Once the reviewed tree is committed, run the broad gate: `scripts/run_test_gate.py --label bf1020-s3 --receipt logs/gates/bf1020-s3.receipt.json`.

## 9. What This Does NOT Change

- `user_input`, `reflection`, `anchors`, `source` and `importance` of every episode; `should_store`; embeddings and the FTS sidecar; the `Episode` and `AnchorFrame` fields; the stored metadata keys.
- The proactive recall's `[trimmed]` marker, and both recall widths (200, 500).
- No second recall for `proactive_think`; the proactive loop's recall, its width (500) and `[trimmed]`; the single-call proactive path; the sensorium texts (the AD-646 extensions already state the carried counts).
- The S1 notice texts, S2's `READER_LINE` and lookup, S4's `earlier_replies_notice`.
- `content_firewall.py` and BF-922's gate. The firewall's first scan of a post is unchanged; a flagged body is scanned a second time with the author's own records it names added to the context (D9).
- Cross-agent recall, AD-657 exemplars, the AD-980a interpretation, the Oracle's episodic tier, dreaming, guided reminiscence and `maintenance/rebuild_episodic.py`.
- The proactive thought episode, peer-echo episodes, DM and group-chat episodes.
- Episodes already stored: no backfill.

## 10. Acceptance Criteria

- Every block in section 6 applies, and each SEARCH occurs exactly once at the build base.
- The focused command passes.
- The architecture and registry counts match D12.
- Diff Reviewer properties:
  - P1: A memory renders as at base unless its recall builder set `wr_source` to a non-empty str. The only new rendered text is that one line, directly under the memory's text line.
  - P2: `episode_source_notice` gives a line only for anchors with the channel `ward_room` and either `ward_room_reply` with `wr-post:<id>` or `ward_room_post` with `wr-thread:<id>`, a non-empty str `user_input`, and an int `input_shown` of 0 or more. It never raises on any episode value (None anchors, a mock, outcomes that are not a list).
  - P3: With counts recorded (ints, `0 <= kept <= whole`, `kept <= len(user_input)`), the shown count is the number of the record's characters among the first `input_shown` characters of `user_input`, the record starting `kept` characters before its end. Counts missing give the not-recorded line; counts longer than the text give "". Each builder passes the width it slices with (200 intent, 500 proactive).
  - P4: Each line holds one id, the first 8 characters of the record's id; it never matches the firewall's `thread <id>` pattern and names no reader.
  - P5: The producers add only `wr_text_chars` and `wr_kept_chars` to their existing outcome dict. No episode field, anchor field or stored metadata key is added.
  - P6: No class, method or task is added (K3 adds lines inside `_recall_relevant_memories`); the SELECTs of `own_record_grounding` (two per run it asks about) are the only new database access and nothing is written; two premise lines of `tests/test_bf1020_s2_whole_post_lookup.py` change and no other existing test file does. The tests use a real `WardRoomService` and `EpisodicMemory` on `tmp_path`, call no LLM, read no live data and do not sleep.
  - P7: An unflagged body is scanned once, as at base. A flagged body is scanned a second time only when `own_record_grounding` gives ids; it asks about every distinct run of the body, letters first, at most 8, whether or not the context holds it. The label and `record_flag` see the last scan (reasons and severity). Only ids of records the same author wrote are given (a thread also as `thread <id>`); an invented id, another author's record, a pruned record and a failed query leave the first scan standing; `content_firewall.py` is unchanged.
  - P8: For `proactive_think`, `_recall_relevant_memories` runs no recall and copies only `recent_memories` and `_source_framing`, each when `params["context_parts"]` holds it, to the observation's top level. Both chain entries and phase 2 format them; the single-call proactive path's prompt does not change; no other intent changes.
- PR body:

```
BF-1020 S3 (#1931 slice 3 of 4): a recalled Ward Room memory names its source record and says when its text is cut

- ward_room/messages.py, ward_room/threads.py: the reply and thread episodes record the whole length of the record's text and how many of its characters user_input keeps (two keys in the existing outcome dict; no schema change). The record id was already stored in anchors.source_origin_id (AD-663).
- Both recall paths set a line from cut_notice.episode_source_notice and _format_memory_section prints it under the memory: [cut: 161 of 4,023 characters of your post 1a2b3c4d; the rest is not shown here.] ([source: your post 1a2b3c4d.] when whole; an older episode says its length was not recorded). The id is the 8 characters ward_room_lookup takes; the line names no reader.
- A long reply's episode logs BF-1020 S3: reply episode for post <id8> keeps 500 of the post's <n> characters.
- ward_room/lookup.py, messages.py, threads.py: when the content firewall flags a post or thread, the store adds the ids of the author's own posts and threads its body names (own_record_grounding, whether or not the context already holds them as bare ids) and scans again, so a crew member that cites its own record by the id its memory shows is not labelled; an invented id or another author's record is scanned as before. Two premise lines of the slice 2 test move to an author who wrote none of the cited records.
- cognitive/cognitive_agent.py: a proactive think's chain now shows the memories the proactive loop recalls (situation-review ANALYZE and COMPOSE). They travelled nested in params.context_parts, which the BF-189 pre-format never read, so the chain had shown none since BF-189 while its source line counted them. Each such prompt gains the memory section the single-call proactive path already sends (about 4,000 characters); no new recall.
- Tests: tests/test_bf1020_s3_episode_sources.py (23 functions, 48 cases; real WardRoomService, EpisodicMemory, recall paths, renderer, chain and content firewall; no LLM).

Refs #1931
```

- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 11. Verified Against Codebase (2026-12-08, `a2db1433`)

```
Grep "Episode\(" src/probos                     49 matches in 32 files (r2 said 47: wrong); Ward Room post text at messages.py:366 and threads.py:610 only
Read messages.py:162-254                         create_post: firewall label in body (:218), post id uuid4 (:229), _after_post_commit awaited (:254)
Read messages.py:347-402                         reply episode: user_input body[:500] (:367), outcome (:370-377), reflection body[:300] (:378), source_origin_id wr-post (:392), store (:399-400)
Read threads.py:519-524, :599-646                _after_thread_commit; thread episode user_input title (:611), outcome (:614-622), wr-thread (:636), store (:643-644)
Read types.py:526-586, :691-755                  AnchorFrame.source_origin_id; Episode fields
Read episodic.py:1080-1106                       compute_episode_hash includes outcomes
Read episodic.py:1976-1999                       should_store reads the [Ward Room markers
Read episodic.py:2060-2203                       store returns EpisodeStoreOutcome; gates off by default
Read episodic.py:4458-4471, :4605-4697           outcomes_json/anchors_json written; AnchorFrame(**json) (:4611); outcomes json.loads (:4683)
Read episodic.py:4205-4207                       recent_for_agent(agent_id, k)
Read cognitive_agent.py:10640-10696              _format_memory_section (C1 :10664-10666, C2 :10684-10686)
Read cognitive_agent.py:12268-12339              intent recall builder: [:200] (:12292), anchors (:12305-12311) (C3, C4)
Read cognitive_agent.py:12584-12606              cross-agent builder: own dicts
Read cognitive_agent.py:6318-6324, :6539-6545    _formatted_memories built from _format_memory_section
Read cognitive_agent.py:11021-11036, :11363-11376, :11581-11588   one-shot renderers
Read cognitive_agent.py:4856-4859                BF-922 fallback grounds on its prompt
Read cognitive_agent.py:12900-12921              action episode skips ward_room_notification
Read cognitive_agent.py:13138-13149              AD-980a recalled_block (unchanged)
Read proactive.py:54                             cut_notice import (P1)
Read proactive.py:2186-2211                      proactive builder [:500] + " [trimmed]" (:2195), anchors (:2203-2209) (P2)
Read proactive.py:1823-1861                      thought episode wr-post under channel duty_report
Read analyze.py:95-98, :182-194, :322, :408-420, :500   memories printed; lookup offered in two prompts by an 8-character id
Read compose.py:473-475, :577-595                memories in COMPOSE and in its world text
Read content_firewall.py:25-27, :244-269; messages.py:199-216; config_models/crew.py:402-405   firewall rules and context
Read lookup.py:196-201, :238-261, :441-451, :475-558, :677-701   lookup by 8 to 36 characters; post and thread rendering; AD-621 _visible
Read service.py:52-69, :467-475                  WardRoomService(episodic_memory=); lookup_record
Read cut_notice.py:1-147                         K1 anchor (:7-10), K2 anchor (:94-96), _MARK_CHARS (:38), _counts (:65-73)
Read records_store.py:282-297                    snippet_cut_text
Read memory_security.py:432-453                  a redacted copy keeps anchors and outcomes, empties user_input
Read tests/test_ad1226_recall_artifact.py:78-92, :162-165, :226-235, :925-998   real recall harness
Read tests/test_proactive.py:29-33, :82-198, :434-452   _make_loop, _make_mock_agent, _make_mock_runtime, recall_weighted drive
Grep tests "from tests.test_proactive import"   test_ad1195_durable_event_seam.py:53, test_bf909_proactive_young_clock.py:30
Read docs/development/architecture-baseline.yaml:424-431, :870-874, :1010-1032   rows hold lines
Grep PROGRESS.md "ProbOS Progress" -> 1; DECISIONS.md "Civilization (Phases 31-36)" -> 1
Read cognitive_agent.py:11793-11796              proactive_think early return (K3 anchor; once)
Read cognitive_agent.py:3106-3137                perceive: intent, params, context, ids
Read cognitive_agent.py:7724, :7755-7796, :8246  the one lifecycle: perceive -> recall -> decide
Read cognitive_agent.py:6146-6179                proactive chain; situation_review; evaluate and reflect optional
Read cognitive_agent.py:6317-6324, :6538-6545, :6561-6694   pre-format; triage; phase 2 reuses the observation
Read cognitive_agent.py:9657-9689, :9825-9925    baseline readers and AD-646 overrides
Read cognitive_agent.py:10883, :11230, :11480, :11581-11584   _build_user_message branches
Read analyze.py:237, :321-325, :387; compose.py:404, :472-475, :491   BF-189 sections; one user-prompt builder
git show 171aedeb                                "add memory to dm_comprehension/situation_review/compose"
Read content_firewall.py:110-167, :169-196, :244-269   scan order; severity by count; flag payload reasons and severity
Read messages.py:199-229, threads.py:475-493     scan, label and record_flag at base (M4 and T3 add the second scan; both then follow the last scan)
Read sub_task.py:309-314, :590-601               an optional step with no handler is skipped
scripts/ad_ceiling.py: CEILING AD-1431 (GitHub issue titles); this slice allocates no number
```

## 12. Absence Verified (2026-12-08)

```
AV1 CLAIM: only the reply and thread episodes store the text of a real Ward Room post with a record id
    RUN:   Grep "Episode\(" src/probos (49 matches in 32 files); Grep "user_input\s*=|\"user_input\":" src/probos
    FOUND: messages.py:366, threads.py:610; thread_fanout.py:1132 (HXI group chat), dm/reply_pipeline.py:1240, :2637 (DM),
           proactive.py:1557, :1838 (thought), rebuild_episodic.py:144, :162 (whole body, no anchors), memory_probes.py (probes)
    RUN:   Grep "source_origin_id" src/probos -> threads.py:636, messages.py:392, proactive.py:1861, cognitive_agent.py:13020, types.py:581, social_verification.py
    HOLDS: yes
AV2 CLAIM: recalled memories are printed by _format_memory_section alone
    RUN:   Grep "recent_memories" src/probos -> builders cognitive_agent.py:12339 (+12373 peer extend), proactive.py:2211; readers :6318, :6539, :9659, :9683, :9833, :9915, :11021, :11363, :11581
    RUN:   Grep "_format_memory_section\(" src/probos -> :6321, :6542, :11034, :11375, :11584
    HOLDS: yes (:9659-:9915 count memories and print none)
AV3 CLAIM: no new name exists at base
    RUN:   Grep "wr_text_chars|wr_kept_chars|wr_source|episode_text_counts|episode_source_notice|MEMORY_SOURCE_KEY|EPISODE_TEXT_CHARS|EPISODE_KEPT_CHARS|test_bf1020_s3|bf-1020-s3" (repo, logs excluded)
    FOUND: memory_security.py (_PRODUCTION_EPISODE_SOURCES, another name); none else
    RUN:   Grep "\b_MEMORY_RECORDS\b|\b_recorded_counts\b" -> none
    HOLDS: yes
AV4 CLAIM: no existing test pins a text this slice changes
    RUN:   Grep tests "ward_room/messages\.py|ward_room/threads\.py|ward_room/cut_notice\.py" -> 7 files (2 census fixtures; 5 tests already in S2's set); kept
    RUN:   Grep tests "/proactive\.py|/cognitive_agent\.py|\"proactive\.py\"|\"cognitive_agent\.py\"" -> 31 entries: 28 test files (all kept), 3 fixtures (ad1343_seam_registry keys functions; ad1346_file_write_census names a file write; guard_name_allowlist names a call), whose readers are kept
    RUN:   Grep tests "_format_memory_section" -> 14 files, hand-built memories with no wr_source; kept
    RUN:   Grep tests "_recall_relevant_memories\(" -> 14 files; getsource scanners test_ad584:347-373, test_ad979d:190-199, test_ad981b:245-254 read strings this slice does not write; kept
    RUN:   Grep tests "\[trimmed\]" -> test_ad657_trace_exemplars.py:246-247 (exemplars, unchanged); kept
    RUN:   Grep tests "\"is_reply\":|outcomes\[0\] ==|outcomes == \[" -> test_ward_room.py:1105-1107, :1140 (keys by name), test_ad1156_plan_mode_learning.py:789 (an action episode); none pins a Ward Room outcome dict
    RUN:   Grep tests "\[Ward Room reply\]|\[Ward Room\] " -> 7 files; kept
    RUN:   Grep tests "wr-post|wr-thread|source_origin_id" in fixtures -> none; test_ad663 and test_ward_room_identity_keys build anchors they never render through a recall builder
    HOLDS: yes
AV5 CLAIM: the counts are not a stored-schema change
    RUN:   Read episodic.py:4458-4471, :4683 -> outcomes stored as json.dumps(ep.outcomes), read as json.loads; no field list
    HOLDS: yes
AV6 CLAIM: after K3 no proactive prompt renders the memories twice, and nothing else writes the two keys for proactive_think
    RUN:   Grep "recent_memories|_source_framing" src/probos
    FOUND: writes proactive.py:2184, :2211 (context); cognitive_agent.py:12221, :12339, :12373 (after the early return);
           top-level readers :6318, :6320, :6539, :6541 (chain), :9659, :9683 (counts), :11021, :11023, :11363, :11365 (DM and notification branches)
    RUN:   Grep "def _recall_relevant_memories|def _run_cognitive_lifecycle" src/probos -> one each; Grep tests -> three test doubles of the first (spine :141, cycle_trace :544, s2a_producers :58)
    HOLDS: yes
```

## 13. Check again at build time (and the live check, the Captain's)

At build time:
- Re-run `git log a2db1433..HEAD -- src/probos/ward_room/cut_notice.py src/probos/ward_room/messages.py src/probos/ward_room/threads.py src/probos/proactive.py src/probos/cognitive/cognitive_agent.py PROGRESS.md DECISIONS.md tests/test_proactive.py`. Re-anchor any block whose lines are listed.
- P-T1 and P-T2 anchor on `# ProbOS Progress` and `Civilization (Phases 31-36)`. Each new entry goes directly under its anchor, above the entries of S4 and any queue item ahead.
- I3 and I5 import `_make_loop`, `_make_mock_agent` and `_make_mock_runtime` from `tests/test_proactive.py`. If a queue item ahead changes them, re-read I3 and I5.

Live check (Captain, after deploy and restart; data in `%LOCALAPPDATA%\ProbOS\data`):
1. In a department thread, ask a crew member for a full per-loop table, so their reply runs past 500 characters.
2. `logs\probos.log` should show `BF-1020 S3: reply episode for post <id8> keeps 500 of the post's <n> characters (store: stored)`. This shows the store made that reply's episode with its counts and the episodic store answered `stored`. It does not show that any recall later printed the line.
3. Later, ask the same crew member about that reply in the thread. A line `AD-1347: Ward Room lookup by <agent> for '<id8>': found` with the same id8 shows the agent read that post by its id. It does not show where the id came from: the activity section prints `[id8]` marks too (S1, S2).
4. No log line shows a rendered memory section. The line itself is held by I1 to I5, not by this check.

## 14. Prior Art and Blind Spots

Internal:
- AD-663 provenance anchors (`source_origin_id`): the id. Adopted.
- AD-1226 (`_format_produced_line`): one extra line per memory naming how to read a thing back, appended by the one renderer. Adopted as the form.
- BF-1020 S1 (`_counts`, the `[cut: ...; the rest is not shown here.]` form), S2 (lookup by 8 characters, AD-621 unchanged), S4 (counts only where no reader exists). Adopted.
- AD-605 (`user_input` preserved for recall): kept unchanged.

External: not searched. This is a bug-fix slice of ProbOS memory plumbing, not a new capability; the review in Prompt Drafting Standards applies to capability and design ADs. Reference projects (judged 2026-12-08): none examined, for the same reason. No row updates.

Blind spots:
- B1: Own-record grounding runs only when the first scan flags a body, asks about at most `MAX_OWN_RUNS_CHECKED` (8) runs with a letter first (runs the context already holds count toward the 8, review F2), and finds only records still in the `posts` and `threads` tables: a record pruned to the archive, an id the author never wrote and a record of another author are scanned as before. The firewall still does not ground the notification context's `[id8]` marks of other authors' records, ids inside a looked-up record's text, or a lookup's ids after an hour (for the follow-up issue).
- B2: Other episode renderers stay silent: the AD-980a interpretation (300), AD-657 exemplars (300 with `[trimmed]`), the Oracle's episodic tier (300), cross-agent recall (200).
- B3: The intent recall cuts every memory's input to 200 characters with no mark, Ward Room or not; only Ward Room memories gain the line.
- B4: The proactive thought episode carries the first activity post's id but names no post: that post is not the agent's, and the thought need not concern it.
- B5: A thread memory holds only the title; the line counts the body as not shown. The store still keeps no body in the thread episode.
- B6: A post the author can no longer see (left channel) reads as not found (AD-621); the line promises no read.
- B7: New episodes' content hashes cover the two keys; no stored hash changes and nothing is backfilled.
- B8: Each Ward Room memory gains a line of about 90 characters in the prompt; the budget code counts `user_input` only.
- B9: The proactive chain's prompts grow by the memory section, about 4,000 characters on each situation-review ANALYZE and each proactive COMPOSE: BF-189's stated scope, and AD-646b parity with the single-call path. The figure is worked out from the code's widths (`proactive.py` 500 characters of input, k of 5, the framing block), not measured, and the share of proactive thinks that run the chain rather than the single call was not measured either.
- B10: The proactive COMPOSE's world text now holds the memories' ids; BF-922 grounds them, and D9 grounds the author's own.
