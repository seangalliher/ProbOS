# AD-1337 S6 -- known values are masked in repository guidance, delegation evidence and two inner prompts

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-29
**Revised by:** `claude-architect` (Opus 5.6), 2026-12-29, after review round 1 (six findings; section 2.8)

**Status:** ready to build. **Issues:** #1820 (item `ad-1337 R5`) and #1754 (the item of comment 8087452204). The slice ends those two items and neither issue.
**Number:** none allocated. This is the sixth slice of AD-1337. `scripts/ad_ceiling.py` gave AD-1435, from the `git log --all` subjects.
**Dependencies:** AD-1333 slice 2, which merges first.
**Base:** `G:\tmp\arch-oracle-r5`, commit `3dfc686f6`. Line numbers are readings of that tree; the blocks go by text.
**Size:** 8 product files, 1 new test file (32 cases), 1 line in an existing test, the trackers and the ledger pair. No config, no doc page.
**Not run.** The author ran no test, probe or mutant. Each "red before" and mutant result is read from the code; your run is the first measurement. The reviewer of round 1 ran probes, and a sentence that rests on one says so.

## 1. Problem

AD-1337 masks known credential values in tool output. Four texts reach a model without passing a mask:

1. **Repository guidance.** `append_repository_instructions` puts the text of `AGENTS.md` files in the system prompt at two sites (`agentic_loop.py:1763`, `copilot_adapter.py:753`).
2. **A delegation's evidence.** `format_tool_result_content` renders `result.evidence` as a frame before the masked output (`agentic_loop.py:900`). A finding's title, claim and basis are free text.
3. **`read_page`.** The page section goes to the reader's own model (`web_agents.py:791`). Only the summary passes a seam later.
4. **`ward_room_lookup`.** The record's text goes into the COMPOSE prompt (`query.py:449`, `compose.py:512`).

A mask over the finished text would miss values. The guidance renderer cuts at a byte bound and writes `<`, `>` and `&` as `\u003c`, `\u003e` and `\u0026` (`repository_instructions.py:530-549`), and both readers cut sections (`web_agents.py:234`, `lookup.py:551`).

## 2. Decisions

**2.1 Where each source is masked, and with whose masker.** All four use `RouteTextMask`, which logs labels at WARNING and never a value.

| Source | Point | Masker |
|---|---|---|
| Guidance, agentic loop | inside the renderer: each file text, path and notice scope, whole, before the cut and the escape | `self.secret_masker`, the run's |
| Guidance, Copilot adapter | the same renderer | `secret_masker_of(self._runtime)` |
| Evidence | the complete frame, in `format_tool_result_content` | `self.secret_masker`, passed as `masker` |
| `read_page` | the extracted page text, before the offset check and the cut | `secret_masker_of(self._runtime)` |
| `ward_room_lookup` | titles, bodies, callsigns, deletion reasons, channel names, author ids and the asked reference, before `render_lookup` | `secret_masker_of(runtime)` |

Without a masker each text is what it was.

**The lookup's reference and ids.** An answer that finds no single record repeats the reference that was asked for, which is ANALYZE's text. `masked_lookup` masks that reference as it was asked and then shortens it, because `WardRoomRecordLookup.lookup` has already cut a malformed one to 40 characters (`lookup.py:710`). The lookup itself still gets the reference as asked. An author id is a caller's text too (`api_models.py:216`), and its first 8 characters stand in for a missing callsign, so it is masked before that cut. Thread and post ids are not masked: the Ward Room makes them (`threads.py:574`, `messages.py:243`), and a reader looks them up again. *Rejected:* an answer without the reference. It changes `render_lookup`, and the agent would not see what it asked for.

**The evidence frame is masked after it is rendered, and that is safe.** `_pack` leaves out whole entries and never cuts a string, and the frame is plain ASCII JSON, whose escaped form `secret_forms` holds. *Rejected:* a masked `DelegationEvidence`. A claim is checked against its own hash, so a masked claim does not validate, and a new omission reason would change a shared type. The frame keeps its half of the message bound: a masked frame that no longer fits becomes the existing omission marker.

**The page is masked after extraction.** In the HTML source a value may be written with entities, and `<secret:NAME>` there would read as a tag. *Rejected:* one mask in `_mesh_fetch_detailed`.

**2.2 The bound on repeated masking.** The loop builds the system prompt on each turn. `KeptRouteText` keeps the finished guidance until the observation is another object or the known values change, which it asks `SecretMasker.values_revision`. What is bounded is the pass over the guidance text. T-1 counts the passes over one guidance file's text in a run of four requests: one while nothing changes, and two when a value becomes known between two requests, with the placeholder from the next request on. It does not bound the masker's other work: each tool result has its own passes, and each turn reads the table of known values. In two such runs the round 1 reviewer counted 9 and 15 calls of `mask_text` and 16 and 22 reads of that table. *Rejected:* one mask per run. AD-1337 reads the values again on every pass, and a run that kept its first answer would go on showing a value that a tool registered later.

**2.3 Order against the other seams.** The producer and render seams do not change. They mask output; this slice masks guidance and evidence, which are other fields. The two readers mask before their own cut. R6 (a leaf the shape renderer cut) is not touched.

**With AD-1240 delivery, evidence passes the masker twice.** The render seam checks the delivery's frame, which holds the raw evidence, and withholds the whole frame when it holds a known value (`render_masking.py:140-143`). `_withheld` then keeps the raw evidence, and the message boundary renders and masks it: 2.1 covers that path too. The round 1 reviewer counted these two passes over the raw evidence. Both are needed: the first decides that the frame is not shown, and the second makes the text that is shown. The check stays as it is. No test pins the number of passes, because it is no promise to anyone; `test_a_withheld_delivery_shows_masked_evidence` pins what the model gets.

**2.4 AD-1333 slice 2.** It added the `ship_line` that the loop appends to each result at two sites (`agentic_loop.py:2263` and `:2304`). U-4 blocks 9 and 10 add one argument to the calls just before those lines and do not change them. `ship_line` is already masked (`ShipCalls.told`), and so is the evidence a script receives (`ShipCalls._run` masks the JSON of `_shown`). The guidance of files a script read is merged into the loop's own (`agentic_loop.py:2199`) and is masked there by this slice. Nothing is repeated.

**2.5 A failed pass** sends none of the text. Guidance becomes a fixed notice that says the rules are unknown, not absent. The evidence frame becomes `MASKING_FAILED_TEXT`. `read_page` returns an error and makes no model call. The lookup answers with its existing "not available" line and outcome.

**2.6 No `SECRET_MASKED` event is added.** A hit is logged with labels, as the DAG prompts do it (#1820 `ad-1337 R20`).

**2.7 Neighbouring paths.**

| Path | Ruling |
|---|---|
| The Copilot adapter's build prompt (file contents, `copilot_adapter.py:687-699`) and the replies of its own tool handlers (`:603-653`) | follow-up on #1820, `ad-1337 R29` |
| A value split by a read limit: 8,192 bytes for a guidance file (`file_access.py:699`), the fetch limit for a page | follow-up on #1820, `ad-1337 R30`; R6's kind |
| `web_search`, `get_weather`, `get_news` (`web_agents.py:638`, `:652`, `:835`, `:897`), `research.py:260` and the other parts of the chain's prompts, ANALYZE's own JSON among them, which repeats the asked reference (`compose.py:457`) | follow-up on #1754 |
| The native builder's prompts (`native_builder.py:276`, `:293-308`) and the one-pass builder's (`builder.py:2633-2650`) | a defect, older than this slice: follow-up on #1820, `ad-1337 R31` |
| A history entry whose value became known later: compaction (`session_compactor.py:118-124`) and each main request (`agentic_loop.py:1866-1886`) | a defect, older than this slice: follow-up on #1820, `ad-1337 R32` |
| The delivery frame of a delegation (`result_offload.py:509`) | not a defect: withheld, as in 2.3 |

**2.8 Review round 1.** The first version called the native builder's message and compaction "not a defect". Both rulings were false: the reviewer ran both paths, on this candidate and on the base, and a registered value reached the model in each. The rulings are corrected above. The two repairs are not in this slice, for these reasons:

| Option | Cost and effect |
|---|---|
| **(C) correct the rulings, record R31 and R32** (chosen) | the slice stays at its four texts, and each item names the place where one repair covers the whole path |
| (B) also mask the native builder's first message | it leaves the same description unmasked in the two sibling build prompts. A failure in the native builder falls back to the one-pass builder (`builder.py:2599-2604`), so withholding there withholds nothing. The shipped config leaves the native builder off (`config/system.yaml:893`) |
| (A) also mask the source of a compaction | it leaves the raw entry in every main request, which sends the same history. The place that covers both is the loop, before its compaction step. That changes the run's history, whose AD-1240 groups must stay whole, and is a design of its own. A masker argument on `compact` would also be a change of a shared call: one double takes exactly its two keywords (`test_ad545_agentic_loop.py:304`) |

**Convergence.** What was wrong in this candidate is the two rulings, and they are repaired here. The defects behind them are ordinary reach, not injected faults, and the items say so.

**Authority.** No control is weakened. Nothing here needs the Captain.

## 3. Return-path table

| # | The text | The model receives | Logged | Shown by (T-1) |
|---|---|---|---|---|
| 1 | guidance, no masker or no known value in it | today's text | nothing added | `test_guidance_without_a_known_value_is_unchanged` |
| 2 | guidance with a value, also with characters the renderer escapes | `<secret:NAME>` in its place | one WARNING with labels | `test_guidance_is_masked_whole_before_the_cut_and_the_escape` |
| 3 | guidance over the renderer's byte bound | a cut masked text; that cut leaves no part of a value | as 2 | the same |
| 4 | a guidance path or a notice's scope with a value | the placeholder in the path | as 2 | `test_a_path_in_the_guidance_is_masked` |
| 5 | the same guidance on later turns | the same text | nothing more | `test_unchanged_guidance_is_masked_once_in_a_run` |
| 6 | guidance with a value that becomes known during the run | the placeholder from the next request on | as 2 | `test_a_value_that_becomes_known_is_masked_from_the_next_request` |
| 7 | guidance, the pass fails | `INSTRUCTIONS_WITHHELD` | one ERROR, one WARNING | `test_a_failed_pass_withholds_the_guidance` |
| 8 | guidance in a Copilot session | as 1 and 2 | as 1 and 2 | `test_the_copilot_session_gets_masked_guidance` |
| 9 | evidence with a value, in both message shapes | the placeholder; the claim's hash unchanged | one WARNING with labels | `test_a_findings_text_is_masked_in_both_message_shapes` |
| 10 | evidence, no masker or no value | today's text | nothing added | `test_evidence_without_a_known_value_is_unchanged` |
| 11 | evidence that no longer fits once masked | the omission marker, then the output | as 9 | `test_a_masked_frame_that_no_longer_fits_becomes_the_marker` |
| 12 | evidence, the pass fails | `MASKING_FAILED_TEXT`, then the output | one ERROR, one WARNING | `test_a_failed_pass_withholds_the_evidence` |
| 12a | evidence beside a delivery that the render seam withheld | the masked frame, then `MASKING_FAILED_TEXT` | as 9, after the seam's own WARNING | `test_a_withheld_delivery_shows_masked_evidence` |
| 13 | a page whose section edge splits a value | a part of the placeholder; offsets count the masked text | one WARNING with labels | `test_a_page_is_masked_before_its_section_is_cut` |
| 14 | a page, no masker | today's section | nothing added | the same (`no-masker`) |
| 15 | a page, the pass fails | nothing: no model call; the caller gets an error | one ERROR, one WARNING | `test_a_failed_pass_makes_no_reader_call` |
| 16 | a looked-up post, opening post or reply preview whose edge splits a value | a part of the placeholder | one WARNING with labels | `test_a_looked_up_record_is_masked_before_it_is_cut` |
| 17 | a list of matching records with a value in a title | a part of the placeholder | as 16 | `test_the_titles_of_an_ambiguous_lookup_are_masked` |
| 17a | the asked reference with a value: malformed, well-formed, or in other letter case | the placeholder, or its first part when the reference is long | as 16 | `test_the_asked_reference_is_masked_in_the_answer` |
| 17b | an author id with a value, shown for a missing callsign | the first 8 characters of the placeholder | as 16 | `test_an_author_id_is_masked_before_it_is_shortened` |
| 18 | a lookup, no masker | today's text | nothing added | `test_a_lookup_without_a_masker_is_unchanged` |
| 19 | a lookup, the pass fails, on a record or on the asked reference | "The Ward Room is not available, ..." | one ERROR, one WARNING | `test_a_failed_pass_makes_the_lookup_unavailable` |

**Limits.** The masker matches whole forms. The promise about cut edges is for the cuts of these four renderers. A value that an earlier read limit split (`ad-1337 R30`), or that is written with other whitespace, is not a whole form and stays.

## 4. Operation order and commits

1. **C0**: this contract.
2. **F0** (scratch): T-1 on the base. It does not collect there, because it imports `INSTRUCTIONS_WITHHELD` and `KeptRouteText`. For the red-before readings, apply U-1 and U-2 only.
3. **C1**: U-1 to U-8, T-1, T-2. Body: `Refs #1820. Refs #1754.`
4. **C2**: U-K1, U-K2 and the ledger pair by `scripts/gen_ad_ledger.py`.

**May not:** change `RenderMask`, `mask_text`, `delegation_evidence.py`, `result_offload.py`, `ship_call.py`, `render_lookup`, `native_builder.py` or `session_compactor.py`.
**Hard stops:** a SEARCH text that does not stand exactly once; an existing test other than T-2's that needs a change; a T-1 case that differs from section 5.

## 5. Tests

"With U-1 and U-2 only" is the red-before tree of section 4.

| T-1 case | With U-1 and U-2 only |
|---|---|
| `test_guidance_is_masked_whole_before_the_cut_and_the_escape` | passes: it tests the renderer |
| `test_a_path_in_the_guidance_is_masked` | passes |
| `test_guidance_without_a_known_value_is_unchanged` (2) | passes |
| `test_a_failed_pass_withholds_the_guidance` | passes |
| `test_the_masker_says_when_its_known_values_change` | passes: it tests U-1's accessor |
| `test_unchanged_guidance_is_masked_once_in_a_run` | **red**: the raw value in the first request |
| `test_a_value_that_becomes_known_is_masked_from_the_next_request` | **red** at the second request |
| `test_the_copilot_session_gets_masked_guidance` (2) | `masked` **red**; `no-masker` passes |
| `test_a_findings_text_is_masked_in_both_message_shapes` (2) | **red** |
| `test_evidence_without_a_known_value_is_unchanged` (2) | **red**: no `masker` argument |
| `test_a_masked_frame_that_no_longer_fits_becomes_the_marker` | **red**: the same |
| `test_a_failed_pass_withholds_the_evidence` | **red**: the same |
| `test_a_withheld_delivery_shows_masked_evidence` | **red**: the same |
| `test_a_page_is_masked_before_its_section_is_cut` (2) | `masked` **red**; `no-masker` passes |
| `test_a_failed_pass_makes_no_reader_call` | **red**: the reader's model is called |
| `test_a_looked_up_record_is_masked_before_it_is_cut` (4) | **red** |
| `test_the_titles_of_an_ambiguous_lookup_are_masked` | **red** |
| `test_the_asked_reference_is_masked_in_the_answer` (3) | **red**: the raw reference, or its raw first part, in the prompt |
| `test_an_author_id_is_masked_before_it_is_shortened` | **red**: its raw first 8 characters |
| `test_a_lookup_without_a_masker_is_unchanged` | passes |
| `test_a_failed_pass_makes_the_lookup_unavailable` (2) | **red**: the record, or the raw reference, is returned |

Thirty-two cases; twenty-three red. The nine that pass are the five renderer cases, the accessor case and the three no-masker cases of the callers; they say nothing about the wiring.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks of section 8. A function in Red goes red in at least one case; ids in a parenthesis name the cases. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/security/secret_masking.py` | `if kept is not None and known is not None and kept[0] is source and kept[1] is known:` | `if False:` | `test_unchanged_guidance_is_masked_once_in_a_run`, `test_a_value_that_becomes_known_is_masked_from_the_next_request` |
| M2 | `src/probos/security/secret_masking.py` | `if kept is not None and known is not None and kept[0] is source and kept[1] is known:` | `if kept is not None and kept[0] is source:` | `test_a_value_that_becomes_known_is_masked_from_the_next_request` |
| M3 | `src/probos/security/secret_masking.py` | `return withheld` | `return text` | `test_a_failed_pass_withholds_the_guidance` |
| M4 | `src/probos/repository_instructions.py` | `cache(mask) if mask is not None else str` | `str` | `test_guidance_is_masked_whole_before_the_cut_and_the_escape`, `test_a_path_in_the_guidance_is_masked`, `test_a_failed_pass_withholds_the_guidance`, `test_unchanged_guidance_is_masked_once_in_a_run`, `test_a_value_that_becomes_known_is_masked_from_the_next_request`, `test_the_copilot_session_gets_masked_guidance` (`masked`) |
| M5 | `src/probos/repository_instructions.py` | `_content_prefix(shown(sources[key].read.text), min(` | `_content_prefix(sources[key].read.text, min(` | `test_guidance_is_masked_whole_before_the_cut_and_the_escape`, `test_a_failed_pass_withholds_the_guidance`, `test_unchanged_guidance_is_masked_once_in_a_run`, `test_a_value_that_becomes_known_is_masked_from_the_next_request`, `test_the_copilot_session_gets_masked_guidance` (`masked`) |
| M6 | `src/probos/repository_instructions.py` | `"source": shown(str(source.source)),` | `"source": str(source.source),` | `test_a_path_in_the_guidance_is_masked` |
| M7 | `src/probos/repository_instructions.py` | `"scope": shown(notice.scope),` | `"scope": notice.scope,` | `test_a_path_in_the_guidance_is_masked` |
| M8 | `src/probos/cognitive/swe_harness/agentic_loop.py` | `system_prompt, instruction_state, guidance_mask` | `system_prompt, instruction_state` | `test_unchanged_guidance_is_masked_once_in_a_run`, `test_a_value_that_becomes_known_is_masked_from_the_next_request` |
| M9 | `src/probos/cognitive/copilot_adapter.py` | `KeptRouteText(secret_masker_of(self._runtime), route="repository_instructions"),` | `None,` | `test_the_copilot_session_gets_masked_guidance` (`masked`) |
| M10 | `src/probos/cognitive/swe_harness/render_masking.py` | `shown = mask(frame)` | `shown = frame` | `test_a_findings_text_is_masked_in_both_message_shapes`, `test_a_masked_frame_that_no_longer_fits_becomes_the_marker`, `test_a_failed_pass_withholds_the_evidence`, `test_a_withheld_delivery_shows_masked_evidence` |
| M11 | `src/probos/cognitive/swe_harness/render_masking.py` | `return shown if max_chars <= 0 or len(shown) <= max_chars else None` | `return shown` | `test_a_masked_frame_that_no_longer_fits_becomes_the_marker` |
| M12 | `src/probos/cognitive/swe_harness/agentic_loop.py` | `tool_result_blocks, masker=self.secret_masker,` | `tool_result_blocks,` | `test_a_findings_text_is_masked_in_both_message_shapes` (`structured`) |
| M13 | `src/probos/cognitive/swe_harness/agentic_loop.py` | `trb.result, masker=self.secret_masker,` | `trb.result,` | `test_a_findings_text_is_masked_in_both_message_shapes` (`flat`) |
| M14 | `src/probos/agents/utility/web_agents.py` | `text = await asyncio.to_thread(mask, text)` | `pass` | `test_a_page_is_masked_before_its_section_is_cut` (`masked`), `test_a_failed_pass_makes_no_reader_call` |
| M15 | `src/probos/agents/utility/web_agents.py` | `if not mask.settle():` | `if mask.settle() is None:` | `test_a_failed_pass_makes_no_reader_call` |
| M16 | `src/probos/cognitive/sub_tasks/query.py` | `result = await asyncio.to_thread(masked_lookup, result, mask, ref)` | `pass` | `test_a_looked_up_record_is_masked_before_it_is_cut`, `test_the_titles_of_an_ambiguous_lookup_are_masked`, `test_the_asked_reference_is_masked_in_the_answer`, `test_an_author_id_is_masked_before_it_is_shortened`, `test_a_failed_pass_makes_the_lookup_unavailable` |
| M17 | `src/probos/cognitive/sub_tasks/query.py` | `if not mask.settle():` | `if mask.settle() is None:` | `test_a_failed_pass_makes_the_lookup_unavailable` |
| M18 | `src/probos/ward_room/lookup.py` | `body=shown(post.body),` | `body=post.body,` | `test_a_looked_up_record_is_masked_before_it_is_cut` (`post`, `post-later`, `reply`) |
| M19 | `src/probos/ward_room/lookup.py` | `title=shown(record.title),` | `title=record.title,` | `test_the_titles_of_an_ambiguous_lookup_are_masked` |
| M20 | `src/probos/security/secret_masking.py` | `return self._patterns()` | `return object()` | `test_the_masker_says_when_its_known_values_change`, `test_unchanged_guidance_is_masked_once_in_a_run`, `test_a_value_that_becomes_known_is_masked_from_the_next_request` |
| M21 | `src/probos/ward_room/lookup.py` | `whole = shown(asked)` | `whole = asked` | `test_the_asked_reference_is_masked_in_the_answer` (`cut`) |
| M22 | `src/probos/ward_room/lookup.py` | `ref = shown(result.ref) if whole == asked` | `ref = result.ref if whole == asked` | `test_the_asked_reference_is_masked_in_the_answer` (`other-case`) |
| M23 | `src/probos/ward_room/lookup.py` | `return replace(result, ref=ref, matches=` | `return replace(result, matches=` | `test_the_asked_reference_is_masked_in_the_answer` |
| M24 | `src/probos/ward_room/lookup.py` | `author_id=shown(post.author_id),` | `author_id=post.author_id,` | `test_an_author_id_is_masked_before_it_is_shortened` |
| M25 | `src/probos/ward_room/lookup.py` | `author_id=shown(record.author_id),` | `author_id=record.author_id,` | `test_an_author_id_is_masked_before_it_is_shortened` |
| control | `src/probos/ward_room/lookup.py` | `with the texts people wrote masked whole` | `with the texts its authors wrote masked whole` | none |

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 masking | `test_ad1337_s6_guidance_evidence_and_inner_prompts`, `test_ad1337_secret_masking`, `test_ad1337_render_seam`, `test_ad1337_reflect_route`, `test_bf1139_mask_before_cut`, `test_ad1333_ship_call`, `test_ad1333_s2_ship_grants` |
| G2 guidance | `test_ad1200_repository_instructions`, `test_ad1200_repository_instruction_wire`, `test_ad1200_repository_instruction_transport`, `test_ad1320_agentic_budget_awareness`, `test_copilot_adapter`, `test_bf896_session_permission_handler` |
| G3 results | `test_ad1146_multiturn_messages`, `test_ad1148_tool_result_bounds`, `test_ad1191_delegated_evidence`, `test_ad1191_delegation_wire`, `test_ad1240_tool_result_delivery`, `test_bf761_budget_is_spent_on_real_content` |
| G4 readers | `test_bf889_read_page_sections`, `test_bf1015_s3_finish_paged_read`, `test_bf807_truncation_reaches_readers`, `test_bf772_fetch_failures_are_honest`, `test_bf1136_s1_web_text_frame`, `test_bf1136_s2_later_prompts`, `test_utility_agents`, `test_ad632b_query_handler`, `test_ad1347_s4_chain_lookup`, `test_ad1347_s4_ward_room_lookup`, `test_bf1020_s2_whole_post_lookup`, `test_bf922_output_grounding` |
| G5 censuses | `test_ad1324_srp_layout`, `test_ad1302_s1_claim_currency`, `test_ad1346_admission_store_writes`, `test_bf925_guard_names`, `test_ad1195_durable_producers` |
| G6 ledger | your ledger group |

**Census: what moves.** Only `test_ad1320_agentic_budget_awareness.py` (T-2): its stand-in for `append_repository_instructions` takes two arguments, and the loop now passes three. `AgenticLoop` gains no method (`test_ad1324_srp_layout` allows 13). `SecretMasker` gains one public method, `values_revision`, and no test lists or counts its methods (section 11). `query.py` gains no Oracle call, no guard name is added, and no new producer of `SECRET_MASKED` appears.

**Repository checks:** `compileall`; `gen_ad_ledger.py --check` (C2). No config, seam or store baseline moves.

**Host time** (`file_durations.json`): `test_ad1200_repository_instructions` 39.8 s, its transport file 16.4 s and wire file 5.7 s, `test_ad1191_delegation_wire` 3.7 s. T-1 is not measured.

## 8. Implementation

Every added line is ASCII except U-K2's heading, which repeats the file's own. Each SEARCH stands once on the base.

### U-1: `src/probos/security/secret_masking.py` (two blocks)

**1.** SEARCH:
```python
class SecretHandle:
```
REPLACE:
```python
class KeptRouteText:
    """AD-1337 S6 (#1820): one masked text that a route shows again and again, such as a run's repository guidance.

    ``build`` makes the text with the ``RouteTextMask`` it is given, which it applies to each part before it cuts or
    escapes that part. The answer is kept until ``source`` is another object or the known values change, so an
    unchanged text is not masked again and a value that becomes known is masked from the next call on. When a pass
    fails the answer is ``withheld``, which is not kept.
    """

    def __init__(self, masker: SecretMasker | None, *, route: str) -> None:
        self._masker = masker
        self._route = route
        self._kept: tuple[object, object, str] | None = None

    def __call__(self, source: object, build: Callable[[RouteTextMask], str], *, withheld: str) -> str:
        known = self._known()
        kept = self._kept
        if kept is not None and known is not None and kept[0] is source and kept[1] is known:
            return kept[2]
        mask = RouteTextMask(self._masker, route=self._route)
        text = build(mask)
        if not mask.settle():
            return withheld
        self._kept = (source, known, text)
        return text

    def _known(self) -> object | None:
        """The masker's ``values_revision``, or None when the values cannot be read."""
        if self._masker is None:
            return ()
        try:
            return self._masker.values_revision()
        except Exception:  # not logged here: the passes of ``build`` meet the same failure, log it and withhold
            return None


class SecretHandle:
```

**2.** SEARCH:
```python
    def mask_text(self, text: str) -> MaskOutcome:
```
REPLACE:
```python
    def values_revision(self) -> object:
        """AD-1337 S6 (#1820): the same object from call to call until the known values change, then another one.

        For a caller that keeps a masked text and must know when it is out of date. Compare it with ``is`` only, and
        never log or show it: it is the pattern table, which holds the values. It raises what reading them raises.
        """
        return self._patterns()

    def mask_text(self, text: str) -> MaskOutcome:
```

### U-2: `src/probos/repository_instructions.py` (fourteen blocks)

**1.** SEARCH:
```python
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
```
REPLACE:
```python
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING
```

**2.** SEARCH:
```python
logger = logging.getLogger(__name__)

MAX_ANCESTORS = 64
```
REPLACE:
```python
if TYPE_CHECKING:
    from probos.security.secret_masking import KeptRouteText

logger = logging.getLogger(__name__)

MAX_ANCESTORS = 64
```

**3.** SEARCH:
```python
_FOOTER = "\n</repository-instructions>"
```
REPLACE:
```python
_FOOTER = "\n</repository-instructions>"
#: AD-1337 S6 (#1820): what a model is given when the guidance could not be masked.
INSTRUCTIONS_WITHHELD = (
    "\n\n<repository-instructions>\n"
    "Repository guidance withheld: secret masking failed. Withheld means unknown rules, not absent rules."
    + _FOOTER
)
```

**4.** SEARCH:
```python
    exclusions: tuple[Path, ...] = (),
) -> str:
    provenance: dict[str, object] = {
        "source": str(source.source),
        "scope": str(source.directory) if source.repository is not None else "instance-global",
        "repository": str(source.repository) if source.repository is not None else None,
```
REPLACE:
```python
    exclusions: tuple[Path, ...] = (), shown: Callable[[str], str] = str,
) -> str:
    provenance: dict[str, object] = {
        "source": shown(str(source.source)),
        "scope": shown(str(source.directory)) if source.repository is not None else "instance-global",
        "repository": shown(str(source.repository)) if source.repository is not None else None,
```

**5.** SEARCH:
```python
        provenance["excluded_repositories"] = [str(path) for path in exclusions]
```
REPLACE:
```python
        provenance["excluded_repositories"] = [shown(str(path)) for path in exclusions]
```

**6.** SEARCH:
```python
def render_repository_instructions(observation: InstructionObservation | None) -> str:
    """One addendum, including every escape, provenance byte and partial notice."""
```
REPLACE:
```python
def render_repository_instructions(
    observation: InstructionObservation | None, mask: Callable[[str], str] | None = None,
) -> str:
    """One addendum, including every escape, provenance byte and partial notice.

    AD-1337 S6 (#1820): ``mask`` is applied to each whole file text, path and notice scope, before any is cut or
    escaped: a value that is cut, or written with an escape, is no longer one that a mask knows.
    """
```

**7.** SEARCH:
```python
    sources: dict[tuple[Path, Path | None], DirectoryInstructions] = {}
```
REPLACE:
```python
    shown: Callable[[str], str] = cache(mask) if mask is not None else str  # one pass per distinct text here
    sources: dict[tuple[Path, Path | None], DirectoryInstructions] = {}
```

**8.** SEARCH:
```python
            source, "", "unavailable" if unavailable else "complete", exclusions[key],
```
REPLACE:
```python
            source, "", "unavailable" if unavailable else "complete", exclusions[key], shown,
```

**9.** SEARCH:
```python
            "reason": notice.code, "scope": notice.scope, "count": notice.count,
```
REPLACE:
```python
            "reason": notice.code, "scope": shown(notice.scope), "count": notice.count,
```

**10.** SEARCH:
```python
            content, taken = _content_prefix(sources[key].read.text, min(NEAREST_CONTENT_BYTES, remaining))
```
REPLACE:
```python
            content, taken = _content_prefix(shown(sources[key].read.text), min(NEAREST_CONTENT_BYTES, remaining))
```

**11.** SEARCH:
```python
        text = source.read.text if source.read.status != BoundedReadStatus.EMPTY else ""
        extra, count = _content_prefix(text[taken:], remaining)
```
REPLACE:
```python
        text = shown(source.read.text) if source.read.status != BoundedReadStatus.EMPTY else ""
        extra, count = _content_prefix(text[taken:], remaining)
```

**12.** SEARCH:
```python
        text = source.read.text if source.read.status != BoundedReadStatus.EMPTY else ""
        partial = taken < len(text) or source.read.status == BoundedReadStatus.TRUNCATED
```
REPLACE:
```python
        text = shown(source.read.text) if source.read.status != BoundedReadStatus.EMPTY else ""
        partial = taken < len(text) or source.read.status == BoundedReadStatus.TRUNCATED
```

**13.** SEARCH:
```python
        frames.append(_source_frame(source, content, delivery, exclusions[key]))
```
REPLACE:
```python
        frames.append(_source_frame(source, content, delivery, exclusions[key], shown))
```

**14.** SEARCH:
```python
    base: str, observation: InstructionObservation | None,
) -> str:
    """Derive each effective prompt from the unchanged governance base."""
    return base + render_repository_instructions(observation)
```
REPLACE:
```python
    base: str, observation: InstructionObservation | None, masked: KeptRouteText | None = None,
) -> str:
    """Derive each effective prompt from the unchanged governance base.

    AD-1337 S6 (#1820): with ``masked`` the guidance is masked, and ``INSTRUCTIONS_WITHHELD`` stands for it when a
    pass fails. The base is never masked here.
    """
    if masked is None:
        return base + render_repository_instructions(observation)
    return base + masked(
        observation, lambda mask: render_repository_instructions(observation, mask), withheld=INSTRUCTIONS_WITHHELD,
    )
```

### U-3: `src/probos/cognitive/swe_harness/render_masking.py` (two blocks)

**1.** SEARCH:
```python
from probos.tools.executor import SECRET_MASKED_MAX_NAMES, tool_record_identity
```
REPLACE:
```python
from probos.tools.delegation_evidence import DelegationEvidence, evidence_frame
from probos.tools.executor import SECRET_MASKED_MAX_NAMES, tool_record_identity
```

**2.** SEARCH:
```python
class RenderMask:
```
REPLACE:
```python
def masked_evidence_frame(
    masker: SecretMasker | None, evidence: DelegationEvidence, *, max_chars: int = 0,
) -> str | None:
    """AD-1337 S6 (#1820): ``evidence_frame``'s text, masked, or None when it does not fit ``max_chars``.

    The frame holds whole entries only, so it is masked after it is rendered. A longer placeholder can take it past
    the bound, and then it does not fit. When the pass fails the frame is ``MASKING_FAILED_TEXT``.
    """
    from probos.security.secret_masking import RouteTextMask

    frame = evidence_frame(evidence, max_chars=max_chars)
    if frame is None:
        return None
    mask = RouteTextMask(masker, route="delegation_evidence")
    shown = mask(frame)
    if not mask.settle():
        shown += "\n"
    return shown if max_chars <= 0 or len(shown) <= max_chars else None


class RenderMask:
```

### U-4: `src/probos/cognitive/swe_harness/agentic_loop.py` (ten blocks; 9 and 10 stand next to lines of AD-1333 slice 2)

**1.** SEARCH:
```python
from probos.cognitive.swe_harness.render_masking import RenderMask, SecretMaskerSlot
```
REPLACE:
```python
from probos.cognitive.swe_harness.render_masking import RenderMask, SecretMaskerSlot, masked_evidence_frame
```

**2.** SEARCH:
```python
from probos.tools.delegation_evidence import MESSAGE_OMISSION_MARKER, evidence_frame
```
REPLACE:
```python
from probos.security.secret_masking import KeptRouteText, SecretMasker
from probos.tools.delegation_evidence import MESSAGE_OMISSION_MARKER
```

**3.** SEARCH:
```python
    tail_chars: int = TOOL_RESULT_TAIL_CHARS,
) -> str:
    """Render the typed extension only at the message boundary, never in trace output."""
```
REPLACE:
```python
    tail_chars: int = TOOL_RESULT_TAIL_CHARS,
    masker: SecretMasker | None = None,
) -> str:
    """Render the typed extension only at the message boundary, never in trace output.

    AD-1337 S6 (#1820): ``masker`` masks a delegation's evidence frame. The output was masked by the render seam.
    """
```

**4.** SEARCH:
```python
    frame = evidence_frame(
        result.evidence, max_chars=max_chars // 2 if max_chars > 0 else 0,
    )
```
REPLACE:
```python
    frame = masked_evidence_frame(
        masker, result.evidence, max_chars=max_chars // 2 if max_chars > 0 else 0,
    )
```

**5.** SEARCH:
```python
    result_blocks: list[ToolResultBlock],
    *,
    max_chars: int = 0,
    head_chars: int = TOOL_RESULT_HEAD_CHARS,
    tail_chars: int = TOOL_RESULT_TAIL_CHARS,
) -> list[dict[str, Any]]:
```
REPLACE:
```python
    result_blocks: list[ToolResultBlock],
    *,
    max_chars: int = 0,
    head_chars: int = TOOL_RESULT_HEAD_CHARS,
    tail_chars: int = TOOL_RESULT_TAIL_CHARS,
    masker: SecretMasker | None = None,
) -> list[dict[str, Any]]:
```

**6.** SEARCH:
```python
            "content": format_tool_result_content(
                trb.result,
```
REPLACE:
```python
            "content": format_tool_result_content(
                trb.result,
                masker=masker,
```

**7.** SEARCH:
```python
        instruction_state = repository_instructions or InstructionObservation()
```
REPLACE:
```python
        instruction_state = repository_instructions or InstructionObservation()
        # AD-1337 S6 (#1820): the prompt is built on each turn; guidance whose observation and known values did not
        # change is not masked again.
        guidance_mask = KeptRouteText(self.secret_masker, route="repository_instructions")
```

**8.** SEARCH:
```python
            effective_system_prompt = append_repository_instructions(system_prompt, instruction_state)
```
REPLACE:
```python
            effective_system_prompt = append_repository_instructions(
                system_prompt, instruction_state, guidance_mask
            )
```

**9.** SEARCH:
```python
                result_messages = build_tool_result_messages(
                    tool_result_blocks,
```
REPLACE:
```python
                result_messages = build_tool_result_messages(
                    tool_result_blocks, masker=self.secret_masker,
```

**10.** SEARCH:
```python
                        format_tool_result_content(
                            trb.result,
```
REPLACE:
```python
                        format_tool_result_content(
                            trb.result, masker=self.secret_masker,
```

### U-5: `src/probos/cognitive/copilot_adapter.py` (two blocks)

**1.** SEARCH:
```python
    instruction_read_policy,
    repository_instruction_directory,
)
```
REPLACE:
```python
    instruction_read_policy,
    repository_instruction_directory,
)
from probos.security.secret_masking import KeptRouteText, secret_masker_of
```

**2.** SEARCH:
```python
                system_message["content"], repository_instructions,
            )
```
REPLACE:
```python
                system_message["content"], repository_instructions,
                KeptRouteText(secret_masker_of(self._runtime), route="repository_instructions"),
            )
```

### U-6: `src/probos/agents/utility/web_agents.py` (two blocks)

**1.** SEARCH:
```python
from probos.cognitive.cognitive_agent import CognitiveAgent
```
REPLACE:
```python
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.security.secret_masking import RouteTextMask, secret_masker_of
```

**2.** SEARCH:
```python
        if offset >= len(text):
```
REPLACE:
```python
        # AD-1337 S6 (#1754): this text goes to the reader's own model, which no seam covers. It is masked before the
        # section is cut, so the section's edge splits no value it holds whole, and the offsets count the masked text.
        # In a worker thread, as above.
        mask = RouteTextMask(secret_masker_of(self._runtime), route="read_page")
        text = await asyncio.to_thread(mask, text)
        if not mask.settle():
            self._report_fetch_failure(obs, "the page text was withheld because secret masking failed")
            return
        if offset >= len(text):
```

### U-7: `src/probos/ward_room/lookup.py` (two blocks)

**1.** SEARCH:
```python
from dataclasses import dataclass
```
REPLACE:
```python
from dataclasses import dataclass, replace
```

**2.** SEARCH:
```python
def render_lookup(result: LookupResult, offset: int | None = 0) -> str:
```
REPLACE:
```python
def masked_lookup(result: LookupResult, mask: Callable[[str], str], asked: str) -> LookupResult:
    """AD-1337 S6 (#1754): ``result`` with the texts people wrote masked whole, for ``render_lookup`` to cut.

    Titles, bodies, callsigns, deletion reasons, channel names and author ids are masked. Thread and post ids are
    not: the Ward Room makes them, and a reader looks them up again. Of several matches only the first
    ``MAX_LISTED`` are masked, which are the ones ``render_lookup`` shows.

    ``asked`` is the reference as it was given, which some answers repeat. It is masked before it is shortened:
    ``result.ref`` of a malformed one is already cut.
    """

    def shown(text: str) -> str:
        return mask(text) if text else text

    whole = shown(asked)
    ref = shown(result.ref) if whole == asked else _clip(whole, MAX_REF_CHARS + 4)

    def masked(match: LookupMatch) -> LookupMatch:
        record = match.candidate
        posts = tuple(
            replace(
                post,
                author_id=shown(post.author_id),
                author_callsign=shown(post.author_callsign),
                body=shown(post.body),
                delete_reason=shown(post.delete_reason),
            )
            for post in record.posts
        )
        candidate = replace(
            record,
            title=shown(record.title),
            author_id=shown(record.author_id),
            author_callsign=shown(record.author_callsign),
            body=shown(record.body),
            posts=posts,
        )
        return replace(match, candidate=candidate, channel_name=shown(match.channel_name))

    listed = tuple(masked(match) for match in result.matches[:MAX_LISTED])
    return replace(result, ref=ref, matches=listed + result.matches[MAX_LISTED:])


def render_lookup(result: LookupResult, offset: int | None = 0) -> str:
```

### U-8: `src/probos/cognitive/sub_tasks/query.py` (four blocks)

**1.** SEARCH:
```python
import logging
import time
from dataclasses import asdict
```
REPLACE:
```python
import asyncio
import logging
import time
from dataclasses import asdict
```

**2.** SEARCH:
```python
from probos.cognitive.sub_task import SubTaskResult, SubTaskSpec, SubTaskType
```
REPLACE:
```python
from probos.cognitive.sub_task import SubTaskResult, SubTaskSpec, SubTaskType
from probos.security.secret_masking import RouteTextMask, secret_masker_of
```

**3.** SEARCH:
```python
    from probos.ward_room.lookup import LOOKUP_UNAVAILABLE, LookupResult, parse_offset, render_lookup
```
REPLACE:
```python
    from probos.ward_room.lookup import LOOKUP_UNAVAILABLE, LookupResult, masked_lookup, parse_offset, render_lookup
```

**4.** SEARCH:
```python
    rendered = render_lookup(result, offset)
```
REPLACE:
```python
    # AD-1337 S6 (#1754): the text goes into the chain's prompts, which no seam covers, so the record and the asked
    # reference are masked before render_lookup cuts or repeats them. In a worker thread: an archived body can be long.
    mask = RouteTextMask(secret_masker_of(runtime), route="ward_room_lookup")
    result = await asyncio.to_thread(masked_lookup, result, mask, ref)
    if not mask.settle():
        result = LookupResult(LOOKUP_UNAVAILABLE, "")
    rendered = render_lookup(result, offset)
```

### T-1: new file `tests/test_ad1337_s6_guidance_evidence_and_inner_prompts.py`

```python
"""AD-1337 S6 (#1820, #1754): a known value is masked in four texts that are not tool output.

They are repository guidance, a delegation's evidence, a page section for ``read_page``'s own model, and a Ward Room
record for the chain's COMPOSE prompt. Real masker, renderer, agentic loop, registry, executor, page reader and query
handler. The models, the Copilot SDK and the page fetch are stand-ins, and so is the Ward Room service, except where
the asked reference is tested.

Does not prove: a live run, or a value that a read limit split before the text got here.
"""

from __future__ import annotations

import html
import json
import logging
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.agents.utility.web_agents import FetchOutcome, PageReaderAgent
from probos.cognitive.builder import BuildSpec
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_user_prompt
from probos.cognitive.sub_tasks.query import QueryHandler, _query_ward_room_lookup
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop, format_tool_result_content
from probos.cognitive.swe_harness.render_masking import RenderMask
from probos.cognitive.swe_harness.tool_call import DelegatedToolCallResult, with_result_delivery
from probos.execution.workspace_results import ResultDelivery
from probos.knowledge.claims import FindingClaim
from probos.repository_instructions import (
    INSTRUCTIONS_WITHHELD,
    InstructionObservation,
    append_repository_instructions,
    discover_repository_instructions,
    render_repository_instructions,
)
from probos.security import secret_masking
from probos.security.secret_masking import (
    MASKING_FAILED_TEXT,
    KeptRouteText,
    SecretMasker,
    SecretRegistry,
    secret_forms,
)
from probos.tools.delegation_evidence import (
    MESSAGE_OMISSION_MARKER,
    DelegatedToolResult,
    DelegationEvidence,
    DelegationEvidenceCollector,
    evidence_frame,
)
from probos.tools.executor import ToolExecutor
from probos.tools.protocol import ToolResult
from probos.utils.html_text import html_to_text
from probos.ward_room.lookup import (
    KIND_POST,
    KIND_THREAD,
    LOOKUP_AMBIGUOUS,
    LOOKUP_FOUND,
    LOOKUP_INVALID_REF,
    SOURCE_LIVE,
    LookupCandidate,
    LookupMatch,
    LookupPost,
    LookupResult,
    render_lookup,
)
from probos.ward_room.service import WardRoomService
from tests.test_ad1191_delegated_evidence import _publication
from tests.test_ad1200_repository_instruction_wire import _guidance, _instruction_frames, _repo, _runtime
from tests.test_ad1240_tool_result_delivery import _done, _FakeLLM, _last_result, _RawTool, _turn
from tests.test_ad1337_render_seam import _raise_values, _real_masker, _registered
from tests.test_ad1337_secret_masking import _masker, _no_builtin_env, _store  # noqa: F401 -- _no_builtin_env is autouse
from tests.test_ad1347_s4_chain_lookup import _SPEC, FORGE, UNAVAILABLE, _agent, _observation
from tests.test_bf889_read_page_sections import _agent as _reader
from tests.test_bf889_read_page_sections import _read

#: It holds characters that the guidance renderer (&, <), JSON (") and HTML (all three) write in another way.
VALUE = 'tok&R5<x8"Wm2Qz6Lp4'
#: The same, for a path.
DIR_VALUE = "dir-S6r8Wm2Qz6Lp4Nx9"
RUN_VALUE = "run-S6v8Wm2Qz6Lp4Nx9"
#: One that is also a well-formed Ward Room id prefix.
HEX_VALUE = "5ec2e7c0ffee4a1b9d3f6a8b7c2d1e0f"
PLACEHOLDER = "<secret:github>"
BASE = "fixture governance"
REF = "ab000001"
_ROUTE = "repository_instructions"


def _clean(text: str) -> None:
    """No form of VALUE, and neither part of a VALUE that was cut after five characters, stands in ``text``."""
    assert [form for form in (*secret_forms(VALUE), VALUE[:5], VALUE[5:]) if form in text] == []


def _logged(caplog: pytest.LogCaptureFixture, route: str) -> list[str]:
    """The route's WARNINGs; ``probos.security.secret_masking`` writes them."""
    return [r.getMessage() for r in caplog.records if f"route={route} " in r.getMessage()]


def _masking_errors(caplog: pytest.LogCaptureFixture) -> int:
    return len([r for r in caplog.records if r.name == secret_masking.__name__ and r.levelno == logging.ERROR])


def _append(masker: SecretMasker | None, observation: InstructionObservation) -> str:
    return append_repository_instructions(BASE, observation, KeptRouteText(masker, route=_ROUTE))


def _observed(repo: Path, text: str) -> InstructionObservation:
    _guidance(repo, "AGENTS.md", text)
    return discover_repository_instructions(repo)


# --- repository guidance: the renderer ---------------------------------------------------------------------------


def test_guidance_is_masked_whole_before_the_cut_and_the_escape(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    repo, _source = _repo(tmp_path)
    deep = repo / "a" / "b" / "c" / "d"
    for directory in ("", "a/", "a/b/", "a/b/c/", "a/b/c/d/"):
        _guidance(repo, f"{directory}AGENTS.md", VALUE * 400)
    observation = discover_repository_instructions(deep)

    plain = _instruction_frames(append_repository_instructions(BASE, observation))
    with caplog.at_level(logging.WARNING):
        prompt = _append(_real_masker(tmp_path, github=VALUE), observation)

    frames = _instruction_frames(prompt)
    assert len(plain) == len(frames) == 5
    assert {"prefix", "complete"} >= {frame["delivery"] for frame in frames}
    assert "prefix" in {frame["delivery"] for frame in frames}, "premise: the byte bound cut a source"
    for frame in plain:
        assert frame["content"] == (VALUE * 400)[: len(frame["content"])]
    for frame in frames:
        assert frame["content"] == (PLACEHOLDER * 400)[: len(frame["content"])]
    _clean(prompt)
    assert "R5\\u003cx8" not in prompt, "the renderer's own spelling of the value"
    assert _logged(caplog, _ROUTE) == [f"AD-1337: route={_ROUTE} masked names=['github']"]


def test_a_path_in_the_guidance_is_masked(tmp_path: Path) -> None:
    repo, _source = _repo(tmp_path)
    _guidance(repo, f"{DIR_VALUE}/AGENTS.md", "plain rules")
    observation = discover_repository_instructions(
        repo / DIR_VALUE, target_paths=[str(tmp_path / "elsewhere" / DIR_VALUE)],
    )
    assert DIR_VALUE in render_repository_instructions(observation)

    prompt = _append(_real_masker(tmp_path, path=DIR_VALUE), observation)

    assert DIR_VALUE not in prompt
    [frame] = _instruction_frames(prompt)
    assert frame["content"] == "plain rules"
    assert frame["scope"].endswith("<secret:path>") and "<secret:path>" in frame["source"]
    [notice] = [line for line in prompt.splitlines() if line.startswith("Scope notice ")]
    assert json.loads(notice.removeprefix("Scope notice "))["scope"].endswith("<secret:path>")


@pytest.mark.parametrize("known", [False, True], ids=["no-masker", "no-match"])
def test_guidance_without_a_known_value_is_unchanged(tmp_path: Path, known: bool) -> None:
    repo, _source = _repo(tmp_path)
    observation = _observed(repo, "Keep <tags> & quotes.\n" * 20)
    masker = _real_masker(tmp_path, github=VALUE) if known else None
    assert _append(masker, observation) == BASE + render_repository_instructions(observation)
    assert _append(masker, InstructionObservation()) == BASE


def test_a_failed_pass_withholds_the_guidance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    repo, _source = _repo(tmp_path)
    observation = _observed(repo, f"the key is {VALUE}")
    kept = KeptRouteText(_real_masker(tmp_path, github=VALUE), route=_ROUTE)
    with monkeypatch.context() as broken, caplog.at_level(logging.WARNING):
        broken.setattr(secret_masking, "masked_credential_values", _raise_values)
        assert append_repository_instructions(BASE, observation, kept) == BASE + INSTRUCTIONS_WITHHELD
        assert append_repository_instructions(BASE, InstructionObservation(), kept) == BASE
    assert _masking_errors(caplog) == 1
    assert [message for message in _logged(caplog, _ROUTE) if "failed" in message] == _logged(caplog, _ROUTE)
    assert len(_logged(caplog, _ROUTE)) == 1
    _clean(caplog.text)

    [frame] = _instruction_frames(append_repository_instructions(BASE, observation, kept))
    assert frame["content"] == f"the key is {PLACEHOLDER}", "the failed answer was not kept"


def test_the_masker_says_when_its_known_values_change(tmp_path: Path) -> None:
    registry = SecretRegistry()
    masker = _masker(_store(tmp_path / "store", {"github": VALUE}), registry=registry)
    first = masker.values_revision()
    masker.mask_text(f"the key is {VALUE}")
    assert masker.values_revision() is first

    handle = registry.register("run:key", RUN_VALUE)
    second = masker.values_revision()
    assert second is not first and masker.values_revision() is second

    handle.release()
    assert masker.values_revision() is not second


# --- repository guidance: the two callers ------------------------------------------------------------------------


def _counted(masker: SecretMasker, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every text the masker is asked to mask from now on."""
    seen: list[str] = []
    real = masker.mask_text

    def count(text: str) -> Any:
        seen.append(text)
        return real(text)

    monkeypatch.setattr(masker, "mask_text", count)
    return seen


async def _guided_run(tool: Any, masker: SecretMasker, observation: InstructionObservation) -> list[str]:
    """The guidance that each of four model requests carried: three tool turns, then the answer."""
    registry, definition = _registered(tool)
    llm = _FakeLLM([*(_turn(_call_id=f"call-{index}") for index in range(3)), _done()])
    loop = AgenticLoop(
        llm_client=llm, tool_executor=ToolExecutor(registry=registry, secret_masker=masker), max_iterations=6,
        structured_tool_messages=True,
    )
    loop.secret_masker = masker
    result = await loop.run(
        system_prompt=BASE, user_message="fixture task", tools=[definition],
        context={"agent_id": "fixture-agent"}, repository_instructions=observation,
    )
    assert result.stopped_reason == "complete" and len(llm.requests) == 4
    frames = [_instruction_frames(request.system_prompt) for request in llm.requests]
    return [frame["content"] for [frame] in frames]


async def test_unchanged_guidance_is_masked_once_in_a_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Counts passes over the guidance text only: one in four requests. The run's other texts have their own passes."""
    repo, _source = _repo(tmp_path)
    observation = _observed(repo, f"GUIDE {VALUE}")
    masker = _real_masker(tmp_path, github=VALUE)
    seen = _counted(masker, monkeypatch)

    shown = await _guided_run(_RawTool(ToolResult(output="ok")), masker, observation)

    assert shown == [f"GUIDE {PLACEHOLDER}"] * 4
    assert len([text for text in seen if "GUIDE" in text]) == 1


class _HandsOver(_RawTool):
    """A tool whose first call registers a value for the run, as a session that is handed one does."""

    def __init__(self, registry: SecretRegistry) -> None:
        super().__init__(ToolResult(output="ok"))
        self._registry = registry

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        if not self.calls:
            self._registry.register("run:key", RUN_VALUE)
        return await super().invoke(params, context)


async def test_a_value_that_becomes_known_is_masked_from_the_next_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Counts passes over the guidance text only: a second one when the known values change."""
    repo, _source = _repo(tmp_path)
    observation = _observed(repo, f"GUIDE {RUN_VALUE}")
    registry = SecretRegistry()
    masker = _masker(_store(tmp_path / "store", {"github": VALUE}), registry=registry)
    seen = _counted(masker, monkeypatch)

    shown = await _guided_run(_HandsOver(registry), masker, observation)

    assert shown == [f"GUIDE {RUN_VALUE}", *["GUIDE <secret:run:key>"] * 3]
    assert len([text for text in seen if "GUIDE" in text]) == 2


@pytest.mark.parametrize("masked", [True, False], ids=["masked", "no-masker"])
async def test_the_copilot_session_gets_masked_guidance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, masked: bool,
) -> None:
    from probos.cognitive import copilot_adapter as sdk

    repo, _source = _repo(tmp_path)
    _guidance(repo, "AGENTS.md", f"the key is {VALUE}")
    runtime = _runtime(tmp_path)
    runtime.secret_masker = _real_masker(tmp_path / "masker", github=VALUE) if masked else None
    configs: list[dict[str, Any]] = []

    class _Session:
        async def send_and_wait(self, prompt: dict[str, str], *, timeout: float) -> None:
            return None

        async def get_messages(self) -> list[Any]:
            return []

        async def disconnect(self) -> None:
            return None

    class _Client:
        def __init__(self, options: dict[str, Any]) -> None:
            return None

        async def start(self) -> None:
            return None

        async def create_session(self, config: dict[str, Any]) -> _Session:
            configs.append(config)
            return _Session()

        async def stop(self) -> None:
            return None

    monkeypatch.setattr(sdk, "_SDK_AVAILABLE", True)
    monkeypatch.setattr(sdk, "CopilotClient", _Client, raising=False)
    monkeypatch.setattr(sdk, "PermissionHandler", SimpleNamespace(approve_all=object()), raising=False)
    monkeypatch.setattr(sdk, "SessionEventType", SimpleNamespace(ASSISTANT_MESSAGE="assistant"), raising=False)
    monkeypatch.setattr(sdk, "Tool", lambda **kwargs: SimpleNamespace(**kwargs), raising=False)
    adapter = sdk.CopilotBuilderAdapter(cwd=str(repo), runtime=runtime)
    await adapter.start()
    try:
        await adapter.execute(
            BuildSpec(title="Fixture", description="No change.", target_files=["src/widget.py"]),
            {"src/widget.py": "alpha\nbeta\n"},
        )
    finally:
        await adapter.stop()

    [config] = configs
    prompt = config["system_message"]["content"]
    assert [frame["content"] for frame in _instruction_frames(prompt)] == [
        f"the key is {PLACEHOLDER if masked else VALUE}",
    ]
    if masked:
        _clean(prompt)


# --- a delegation's evidence -------------------------------------------------------------------------------------


def _evidence(claim: str) -> DelegationEvidence:
    collector = DelegationEvidenceCollector(agent_id="delegate-1", thread_id="t")
    collector.observe_publication(_publication(claim=FindingClaim(title="Finding", claim=claim, basis="read")))
    return collector.finish(status="completed")


def _delegated(evidence: DelegationEvidence) -> DelegatedToolCallResult:
    return DelegatedToolCallResult(id="call-1", output="answer", evidence=evidence)


@pytest.mark.parametrize("structured", [True, False], ids=["structured", "flat"])
async def test_a_findings_text_is_masked_in_both_message_shapes(
    tmp_path: Path, structured: bool, caplog: pytest.LogCaptureFixture,
) -> None:
    evidence = _evidence(f"the key is {VALUE}")
    registry, definition = _registered(_RawTool(DelegatedToolResult(output="answer", evidence=evidence)))
    masker = _real_masker(tmp_path, github=VALUE)
    llm = _FakeLLM([_turn(), _done()])
    loop = AgenticLoop(
        llm_client=llm, tool_executor=ToolExecutor(registry=registry, secret_masker=masker), max_iterations=3,
        structured_tool_messages=structured,
    )
    loop.secret_masker = masker

    with caplog.at_level(logging.WARNING):
        await loop.run(
            system_prompt=BASE, user_message="fixture task", tools=[definition], context={"agent_id": "fixture-agent"},
        )

    shown = _last_result(llm.requests[1])
    _clean(shown)
    first, rest = shown.split("\n", 1)
    [claim] = json.loads(first)["evidence"]["claims"]
    assert claim["core"]["claim"] == f"the key is {PLACEHOLDER}"
    assert claim["claim_id"] == evidence.claims[0].claim_id
    assert rest == "answer"
    assert _logged(caplog, "delegation_evidence") == [
        "AD-1337: route=delegation_evidence masked names=['github']",
    ]


@pytest.mark.parametrize("known", [False, True], ids=["no-masker", "no-match"])
def test_evidence_without_a_known_value_is_unchanged(tmp_path: Path, known: bool) -> None:
    evidence = _evidence("the reading is <40> & rising")
    masker = _real_masker(tmp_path, github=VALUE) if known else None
    for max_chars in (0, 6000):
        shown = format_tool_result_content(_delegated(evidence), max_chars=max_chars, masker=masker)
        assert shown == evidence_frame(evidence) + "answer"


def test_a_masked_frame_that_no_longer_fits_becomes_the_marker(tmp_path: Path) -> None:
    value, name = "abcd1234", "n" * 64  # the placeholder is nine times as long
    evidence = _evidence(" ".join([value] * 20))
    frame = evidence_frame(evidence)
    max_chars = 2 * len(frame) + 2
    masker = _real_masker(tmp_path, **{name: value})

    plain = format_tool_result_content(_delegated(evidence), max_chars=max_chars)
    shown = format_tool_result_content(_delegated(evidence), max_chars=max_chars, masker=masker)

    assert plain == frame + "answer", "premise: the frame fits half of the bound"
    assert shown == MESSAGE_OMISSION_MARKER + "\nanswer"


def test_a_failed_pass_withholds_the_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    masker = _real_masker(tmp_path, github=VALUE)
    monkeypatch.setattr(secret_masking, "masked_credential_values", _raise_values)
    with caplog.at_level(logging.WARNING):
        shown = format_tool_result_content(_delegated(_evidence(f"the key is {VALUE}")), masker=masker)
    assert shown == f"{MASKING_FAILED_TEXT}\nanswer"
    assert _masking_errors(caplog) == 1 and len(_logged(caplog, "delegation_evidence")) == 1
    _clean(caplog.text)


async def test_a_withheld_delivery_shows_masked_evidence(tmp_path: Path) -> None:
    masker = _real_masker(tmp_path, github=VALUE)
    delivered = with_result_delivery(
        _delegated(_evidence(f"the key is {VALUE}")), ResultDelivery("workspace", f"a frame that holds {VALUE}"),
    )
    held = await RenderMask(masker).final(
        delivered, emit_fn=None, tool_name="fixture_result", strict=False, correlation=None,
    )
    shown = format_tool_result_content(held, masker=masker)
    assert f"the key is {PLACEHOLDER}" in shown and shown.endswith(f"\n{MASKING_FAILED_TEXT}")
    _clean(shown)


# --- read_page ---------------------------------------------------------------------------------------------------

_LEAD = "x" * 7995  # the first section ends five characters into the value
_TAIL = " tail" * 10
_PAGE = f"<html><body><p>{_LEAD}{html.escape(VALUE)}{_TAIL}</p></body></html>"


@pytest.mark.parametrize("masked", [True, False], ids=["masked", "no-masker"])
async def test_a_page_is_masked_before_its_section_is_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, masked: bool, caplog: pytest.LogCaptureFixture,
) -> None:
    assert html_to_text(_PAGE) == _LEAD + VALUE + _TAIL, "premise: the page's text holds the value"
    agent = _reader(PageReaderAgent, monkeypatch, FetchOutcome(body=_PAGE, status_code=200))
    agent._runtime.secret_masker = _real_masker(tmp_path, github=VALUE) if masked else None
    word = PLACEHOLDER if masked else VALUE

    with caplog.at_level(logging.WARNING):
        first, first_result = await _read(agent, url="https://s6.example/page")
        later, later_result = await _read(agent, url="https://s6.example/page", offset=8000)

    total = len(_LEAD + word + _TAIL)
    assert first_result["success"] and later_result["success"]
    assert first["fetched_content"].startswith(f"{_LEAD}{word[:5]}\n\n[Note: this is one section")
    assert later["fetched_content"].startswith(f"{word[5:]}{_TAIL}\n\n[Note: this is one section")
    assert f"characters 0 to 8000 of {total} " in first_result["result"]
    assert f"characters 8000 to {total} of {total} " in later_result["result"]
    prompts = "\n".join(agent._llm_client.prompts)
    assert _LEAD in prompts and _TAIL in prompts
    if masked:
        _clean(prompts)
    assert len(_logged(caplog, "read_page")) == (2 if masked else 0)


async def test_a_failed_pass_makes_no_reader_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    agent = _reader(PageReaderAgent, monkeypatch, FetchOutcome(body=_PAGE, status_code=200))
    agent._runtime.secret_masker = _real_masker(tmp_path, github=VALUE)
    monkeypatch.setattr(secret_masking, "masked_credential_values", _raise_values)
    with caplog.at_level(logging.WARNING):
        _obs, result = await _read(agent, url="https://s6.example/page")
    assert result == {
        "success": False, "error": "no page was read: the page text was withheld because secret masking failed",
    }
    assert agent._llm_client.prompts == []
    assert _masking_errors(caplog) == 1 and len(_logged(caplog, "read_page")) == 1


# --- ward_room_lookup --------------------------------------------------------------------------------------------


class _WardRoom:
    def __init__(self, result: LookupResult) -> None:
        self._result = result

    async def lookup_record(self, requester_id: str, ref: str) -> LookupResult:
        return self._result


def _match(kind: str, *, title: str = "Coolant audit", body: str = "The audit.", post: str = "") -> LookupMatch:
    posts = (LookupPost(f"{REF}-0000-4000-8000-00000000000a", FORGE, "Forge", post, 0.0),) if post else ()
    return LookupMatch(
        LookupCandidate(
            kind=kind, source=SOURCE_LIVE, thread_id=f"{REF}-0000-4000-8000-00000000000b", channel_id="c1", title=title,
            author_id=FORGE, author_callsign="Forge", body=body, created_at=0.0, posts=posts,
            participants=frozenset({FORGE}), post_count=len(posts),
            matched_post_id=posts[0].post_id if kind == KIND_POST else "",
        ),
        "engineering",
    )


def _found(match: LookupMatch) -> LookupResult:
    return LookupResult(LOOKUP_FOUND, REF, (match,))


def _ship(result: LookupResult, masker: SecretMasker | None) -> SimpleNamespace:
    return SimpleNamespace(ward_room=_WardRoom(result), secret_masker=masker)


async def _looked_up(result: LookupResult, masker: SecretMasker | None, offset: int = 0) -> dict[str, Any]:
    return await _query_ward_room_lookup(
        _ship(result, masker), _SPEC,
        {"_agent_id": FORGE, "ward_room_lookup_ref": REF, "ward_room_lookup_offset": offset},
    )


_LONG = "x" * 3995 + VALUE + "y" * 60  # the first section ends five characters into the value
_LATER = f"{PLACEHOLDER[5:]}{'y' * 60}"


@pytest.mark.parametrize(
    ("match", "offset", "expected"),
    [
        (_match(KIND_POST, post=_LONG), 0, f"of 4070 of this post. More|{'x' * 3995}{PLACEHOLDER[:5]}"),
        (_match(KIND_POST, post=_LONG), 4000, f"4000 to 4070 of 4070 of this post|{_LATER}"),
        (_match(KIND_THREAD, body=_LONG), 0, f"of 4070 of this thread's|{'x' * 3995}{PLACEHOLDER[:5]}"),
        (_match(KIND_THREAD, post="x" * 390 + VALUE + "y" * 60), 0, f"1 replies:|{'x' * 390}{PLACEHOLDER[:7]}..."),
    ],
    ids=["post", "post-later", "opening", "reply"],
)
async def test_a_looked_up_record_is_masked_before_it_is_cut(
    tmp_path: Path, match: LookupMatch, offset: int, expected: str, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime = _ship(_found(match), _real_masker(tmp_path, github=VALUE))
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, QueryHandler(runtime))
    triage = [SubTaskResult(
        sub_task_type=SubTaskType.ANALYZE, name="analyze-thread", success=True,
        result={
            "intended_actions": ["ward_room_reply", "ward_room_lookup"], "ward_room_lookup_ref": REF,
            "ward_room_lookup_offset": offset,
        },
    )]
    observation = {**_observation("live-thread"), "_agent_id": FORGE}

    with caplog.at_level(logging.WARNING):
        await _agent(executor)._maybe_dispatch_ward_room_lookup(triage, observation)

    assert observation["_ward_room_lookup_outcome"] == LOOKUP_FOUND
    prompt = _build_user_prompt(observation, triage)  # what COMPOSE sends its model
    for part in expected.split("|"):
        assert part in prompt
    _clean(prompt)
    assert _logged(caplog, "ward_room_lookup") == ["AD-1337: route=ward_room_lookup masked names=['github']"]


async def test_the_titles_of_an_ambiguous_lookup_are_masked(tmp_path: Path) -> None:
    match = _match(KIND_THREAD, title="t" * 70 + VALUE)
    answer = await _looked_up(
        LookupResult(LOOKUP_AMBIGUOUS, REF, (match, match)), _real_masker(tmp_path, github=VALUE),
    )
    assert answer["ward_room_lookup"].count(f"{'t' * 70}{PLACEHOLDER[:7]}...") == 2
    _clean(answer["ward_room_lookup"])


@pytest.mark.parametrize(
    ("value", "asked", "expected"),
    [
        (VALUE, "x" * 30 + VALUE, f"'{'x' * 30}{PLACEHOLDER[:7]}...' is not a Ward Room id"),
        (HEX_VALUE, HEX_VALUE, f"with id {PLACEHOLDER} that you can see"),
        (HEX_VALUE, HEX_VALUE.upper(), f"with id {PLACEHOLDER} that you can see"),
    ],
    ids=["cut", "well-formed", "other-case"],
)
async def test_the_asked_reference_is_masked_in_the_answer(
    tmp_path: Path, value: str, asked: str, expected: str,
) -> None:
    """The real Ward Room checks, cuts and looks up the reference as asked; the answer repeats it masked.

    "With id" is the answer for a well-formed reference, so that one was looked up as it was, not as a placeholder.
    """
    started = WardRoomService(db_path=str(tmp_path / "wr.db"))
    await started.start()
    try:
        answer = await _query_ward_room_lookup(
            SimpleNamespace(ward_room=started, secret_masker=_real_masker(tmp_path, github=value)), _SPEC,
            {"_agent_id": FORGE, "ward_room_lookup_ref": asked},
        )
    finally:
        await started.stop()
    prompt = _build_user_prompt({"_ward_room_lookup_context": answer["ward_room_lookup"]}, [])  # COMPOSE's
    assert expected in prompt
    assert value[:5] not in prompt


async def test_an_author_id_is_masked_before_it_is_shortened(tmp_path: Path) -> None:
    match = _match(KIND_THREAD, post="The reply.")
    record = match.candidate
    posts = tuple(replace(post, author_id=VALUE, author_callsign="") for post in record.posts)
    match = replace(match, candidate=replace(record, author_id=VALUE, author_callsign="", posts=posts))
    text = (await _looked_up(_found(match), _real_masker(tmp_path, github=VALUE)))["ward_room_lookup"]
    assert f"Opened by {PLACEHOLDER[:8]} at " in text
    assert f"- [{REF}] {PLACEHOLDER[:8]} at " in text
    _clean(text)


async def test_a_lookup_without_a_masker_is_unchanged() -> None:
    result = _found(_match(KIND_POST, post=_LONG))
    for offset in (0, 4000):
        assert await _looked_up(result, None, offset) == {
            "ward_room_lookup": render_lookup(result, offset), "ward_room_lookup_outcome": LOOKUP_FOUND,
        }


@pytest.mark.parametrize(
    "result",
    [_found(_match(KIND_POST, post=_LONG)), LookupResult(LOOKUP_INVALID_REF, VALUE)],
    ids=["record", "reference"],
)
async def test_a_failed_pass_makes_the_lookup_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, result: LookupResult,
) -> None:
    masker = _real_masker(tmp_path, github=VALUE)
    monkeypatch.setattr(secret_masking, "masked_credential_values", _raise_values)
    with caplog.at_level(logging.WARNING):
        answer = await _looked_up(result, masker)
    assert answer == {"ward_room_lookup": UNAVAILABLE, "ward_room_lookup_outcome": "unavailable"}
    assert _masking_errors(caplog) == 1 and len(_logged(caplog, "ward_room_lookup")) == 1
```

### T-2: `tests/test_ad1320_agentic_budget_awareness.py` (one block)

SEARCH:
```python
    def _compose(base: str, observation: Any) -> str:
```
REPLACE:
```python
    def _compose(base: str, observation: Any, _masked: Any = None) -> str:  # AD-1337 S6: the loop passes its mask
```

### U-K1: `PROGRESS.md` (C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1820 and #1754 (YYYY-MM-DD), AD-1337 slice 6 -- known credential values are masked in four texts that are not tool output. One item on each issue is done; both stay open.**
- **Why.** AD-1337 masks tool output. Repository guidance, a delegation's evidence, the page section that `read_page` gives its own model and the Ward Room record that `ward_room_lookup` gives the chain passed no mask.
- **Change.** Guidance, page and record are masked before their renderers cut or escape them; the evidence frame, which cuts no text, is masked once rendered. The guidance text gets one pass in a run and another when the known values change. A failed pass sends none of the text.
- **Shown by.** `tests/test_ad1337_s6_guidance_evidence_and_inner_prompts.py`.
- **Open elsewhere.** The build prompts, a value split by a read limit, and a result recorded before its value became known: #1820. Other inner prompts: #1754.

```

### U-K2: `DECISIONS.md` (C2; the top of Era V; the heading line is the file's own and is not ASCII)

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1337 slice 6 -- text that a renderer cuts or escapes is masked before the renderer (YYYY-MM-DD, #1820, #1754)

**Decision.** The guidance renderer takes the mask and applies it to each whole text and path. A mask over the finished text would miss a value that was cut or written with an escape. A delegation's evidence is the exception: its frame holds whole entries, so it is masked after it is rendered, and the claims keep their hashes.

**Guidance is kept from turn to turn, not for the run.** The kept text is used while the guidance and the known values are the same. A run that masked once would go on showing a value that became known later.

**A failed pass** withholds the text, and the model is told that the rules are unknown, not absent.

```

## 9. Acceptance criteria

1. T-1 passes on C1; on the red-before tree its cases are as section 5 says.
2. G1 to G6 have the same result before and after, but for T-2.
3. Each mutant of section 6 is killed by its test.
4. `compileall` and the ledger check pass.
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
6. Item `ad-1337 R5` of #1820 and the item of comment 8087452204 on #1754 end. Both issues stay open.

## 10. Verified Against Codebase (2026-12-29, `G:\tmp\arch-oracle-r5`, Read and Grep)

```
src/probos/security/secret_masking.py
  139 secret_forms (151 the ASCII JSON form)   221 secret_masker_of   336 RouteTextMask   369 settle
  379 class SecretHandle   514 mask_text   582 _patterns   591-592 the same table while the values are equal   603 a new one
src/probos/repository_instructions.py
  28 MAX_RENDERED_BYTES = 32768   530-534 _html_json   537-549 _content_prefix   552-566 _source_frame   569 the renderer
  645 frame cost   654 notice   663 nearest   671 and 683 the text   689 frames   699-703 append
src/probos/cognitive/swe_harness/agentic_loop.py
  47, 79 imports   83 ship_call, which already imports secret_masking   872 format_tool_result_content   900 the frame
  915, 936 build_tool_result_messages   1375 the masker slot   1698 instruction_state   1763 append
  2199-2203 merge   2252, 2294 the two history sites   2263, 2304 ship_line (AD-1333 slice 2)
src/probos/cognitive/swe_harness/render_masking.py
  71 RenderMask   135-143 a delivery frame with a value is withheld   163-164 _withheld keeps the evidence
src/probos/tools/delegation_evidence.py
  113 the claim's hash is checked   245 _frame   290-343 _pack leaves out whole entries   361 evidence_frame
src/probos/tools/ship_call.py                 272 _masked(text)   329 told()   335-336 the evidence a script gets
src/probos/cognitive/copilot_adapter.py       38-43 imports   687-699 file contents in the prompt   753 append
src/probos/agents/utility/web_agents.py       431 _report_fetch_failure   763-797 _read_section   784 the offset check
src/probos/ward_room/lookup.py                441 render_lookup   455, 461, 463 the reference in an answer   457 MAX_LISTED shown
  551-558 the section   561 _who takes author_id[:8]   565 _clip   706-713 the lookup   710 a malformed reference is cut
src/probos/ward_room/threads.py:574, messages.py:243   a thread's and a post's id is str(uuid.uuid4())
src/probos/api_models.py                      217, 234 author_id is the caller's str (routers/wardroom.py:285, 357)
src/probos/cognitive/sub_tasks/query.py       431 the asked reference   434 the lookup import   449 render_lookup
src/probos/cognitive/sub_tasks/compose.py     512-519 the record in the COMPOSE prompt
src/probos/security/file_access.py            699 INSTRUCTION_FILE_BYTES = 8192
tests/test_ad1320_agentic_budget_awareness.py 426-430 the two-argument stand-in

For R31 and R32 (2.7, 13):
src/probos/cognitive/swe_harness/native_builder.py   276 constraints in the system prompt   293-308 the first message
src/probos/cognitive/builder.py               2580 work_dir is the ship's own root   2599-2604 a failure falls back to one pass
  2616-2652 the one-pass prompt, 2636 its description
src/probos/cognitive/swe_harness/session_compactor.py   118-124 the older messages go to the model as they are
src/probos/cognitive/swe_harness/agentic_loop.py   1804 compaction   1866-1886 the main request sends the history as it is
src/probos/tools/browser/credentials.py:383, integrations/mcp_bridge/registration.py:106   a value is registered in a run
src/probos/credential_store.py                491 the store's entries   494 the last value read for each name
config/system.yaml                            534, 2419 compaction on   893 the native builder off
```

Item texts: #1820 body, `ad-1337 R5`; #1754 comment 8087452204, "New item (P2, by reading, not executed)". `ad-1337 R28` is taken by a comment on #1820, so R29 to R32 are the next free. Read again on 2026-12-29: no `ad-1337` number above R28 stands in the body or a comment of #1820.

**Not verified.** That importing `secret_masking` at the top of `copilot_adapter.py`, `web_agents.py` and `query.py` makes no import cycle: `decomposer.py:18` and `ship_call.py:26` do it already, and `compileall` does not show it; G1 to G4 do.

## 11. Absence Verified (2026-12-29, the same tree, Grep)

```
CLAIM: two sites append guidance, and nothing else renders it
RUN:   (append|render)_repository_instructions\(                          in src
FOUND: agentic_loop.py:1763, copilot_adapter.py:753, and the two definitions (569, 699, with 703 the inner call)

CLAIM: evidence reaches the loop's messages through format_tool_result_content only
RUN:   evidence_frame\(|format_tool_result_content\(|build_tool_result_messages\(   in src
FOUND: agentic_loop.py:900 (the frame), 936 and 2294 (its callers), 2252; result_offload.py:509 (delivery, 2.3); the definitions

CLAIM: each reader has one caller of its cut
RUN:   _read_section\(|render_lookup\(                                    in src
FOUND: web_agents.py:760; query.py:449; the definitions

CLAIM: one test replaces a function whose arguments change
RUN:   agentic_loop\.(evidence_frame|append_repository)|copilot_adapter\.append|append_repository_instructions|query\.render_lookup   in tests
FOUND: test_ad1320:430 replaces it; the uses in test_ad1200_repository_instructions.py pass two arguments, which still works

CLAIM: no test pins the masker's table or replaces web_agents' asyncio
RUN:   _table\b.*mask|masker\._table|web_agents\.asyncio                  in tests
FOUND: none

CLAIM: no test imports evidence_frame from agentic_loop, which stops importing it
RUN:   evidence_frame                                                     in tests
FOUND: test_ad1191_delegated_evidence.py:48 and test_ad1240:2318, both from probos.tools.delegation_evidence

CLAIM: the new names are free
RUN:   KeptRouteText|masked_evidence_frame|masked_lookup|INSTRUCTIONS_WITHHELD|guidance_mask|values_revision   in src
FOUND: none

CLAIM: no test lists or counts the methods of SecretMasker, or replaces _patterns on one
RUN:   dir\(SecretMasker|vars\(SecretMasker|SecretMasker\.__dict__|inspect\.getmembers\(|\._patterns\b          in tests
FOUND: getmembers on CrewSessionService, DmReplyPipeline, ProfileQualificationStore, ProcedureChallengeLedger and
       web_agents; nothing for SecretMasker

CLAIM: compaction has one caller in src, and one double takes exactly its two keywords
RUN:   \.compact\(                                                        in src
FOUND: agentic_loop.py:2431
RUN:   def compact\(                                                      in tests
FOUND: eight doubles; test_ad545_agentic_loop.py:304 takes budget_tokens and fast_llm only
```

## 12. Prior Art and Blind Spots

Technical references only. No dependency moves and no code is copied.

- **Internal.** AD-1337 S5 (`RouteTextMask`) and BF-1139 (mask the whole text, then cut) are the pattern. `mask_before_cut` is not used for the readers: it checks that a second pass changes nothing, and here no second pass follows.
- **External.** One search (2026-12-29). [OpenHands' secret registry](https://docs.openhands.dev/sdk/guides/secrets) keeps values per run beside the tool that needs them, as our registry does. The results named no treatment of repository instruction files. Nothing to adopt. `docs/research/reference-projects.md` was not reviewed for this slice: it adds no new design.

| Blind spot the items do not name | Outcome |
|---|---|
| a withheld delivery still renders its raw evidence | 2.3; masked at the message boundary |
| a value that becomes known during a run | 2.2, tested |
| a path or a notice that holds a value | 2.1, tested |
| a placeholder longer than its value takes the frame past its bound | 2.1, tested |
| the sibling web readers and the Copilot adapter's own prompt | 2.7, recorded |
| the answer to a lookup repeats the reference that was asked for (round 1) | 2.1, tested |
| the build prompts, and a result recorded before its value became known (round 1) | 2.7 and 2.8, recorded |

## 13. Text for GitHub

**Pull request paragraph:**

> Known credential values are now masked in four texts that are not tool output (AD-1337 slice 6; one item each of #1820 and #1754): the `AGENTS.md` guidance in a system prompt, a delegation's evidence, the page section `read_page` gives its own model, and the Ward Room record a lookup gives the chain. Guidance, page and record are masked before their renderers cut or escape them, so those cuts leave no part of a known value; the evidence frame, which cuts no text, is masked once it is rendered. This does not cover a value that an earlier read limit split (`ad-1337 R30`). The guidance text gets one masking pass in a run, and another when the known values change. When a masking pass fails, none of the text is sent. Without a masker every text is what it was. Both issues stay open.

**Comment for #1820 (after the merge; tick `ad-1337 R5`):**

> `ad-1337 R5` is done on main: repository instruction files and a delegation's evidence frames are masked before a model reads them. The guidance is masked at both places that add it to a system prompt, the agentic loop and the Copilot session. A hit is logged with labels and records no event, as in R20. Tests: `tests/test_ad1337_s6_guidance_evidence_and_inner_prompts.py`. This issue stays open for its other items.
>
> Four new items, all older than this slice. R29 was found by reading and not run. R30 (for a guidance file), R31 and R32 were run by the reviewer of round 1:
>
> - [ ] **ad-1337 R29 (P2, as R31 is; reach: ordinary, a build through the Copilot session): the build prompt and the replies of the session's own tools are not masked.** `copilot_adapter.py:687-699` puts whole file contents in the prompt, and the handlers at `:603-653` return source text without passing the tool executor. Smallest repair: `RouteTextMask` over the prompt and over each handler's reply. Nearest neighbour: R5.
> - [ ] **ad-1337 R30 (P3, Low; reach: a value that a read limit splits; a limit of the design): the first part of a value stays visible when the read ends inside it.** A guidance file is read to 8,192 bytes (`file_access.py:699`) and a page to the fetch limit, both before any mask. Smallest repair: drop the end of a text that was cut when it is the start of a known form. Nearest neighbour: R6.
> - [ ] **ad-1337 R31 (P2; reach: ordinary, no fault needed): the build prompts of the native builder and the one-pass builder are not masked.** A title, description, constraint or file name of a build request reaches the model as it was written (`native_builder.py:276`, `:293-308`; by reading, `builder.py:2633-2650`). Run: the real `run_build` with a stand-in model sent a registered value twice in its first message, from the description and from the working directory. What puts a value there: the person or crew member who writes the build request. The working directory is the ship's own root (`builder.py:2580`), so it holds a value only when the install path does. The shipped config leaves the native builder off (`config/system.yaml:893`), and builds then take another builder's prompt. Smallest repair: one slice with R29 that masks all three build prompts and withholds the build on a failed pass. Masking the native builder alone is not enough: its failure falls back to the one-pass builder, which sends the same description (`builder.py:2599-2604`). Nearest neighbour: R29.
> - [ ] **ad-1337 R32 (P2; reach: ordinary, no fault needed): a tool result that was recorded before its value became known stays raw in the run's history, and later requests send it.** Run: in the real loop the first result showed a value, the second call registered it, and the real `SessionCompactor` then sent it to its model (`session_compactor.py:118-124`). By reading, each main request sends the same history without another mask (`agentic_loop.py:1866-1886`). What makes a value known during a run: the browser tool fills a login from the vault (`tools/browser/credentials.py:383`), an MCP server gets its key (`integrations/mcp_bridge/registration.py:106`), or the credential store takes or reads a new one (`credential_store.py:491`, `:494`). What must come first: a tool result that shows the value, such as a file that holds it. Compaction is on in `config/system.yaml` (`:534`, `:2419`). Smallest repair: in the loop, before its compaction step, mask the history again when `SecretMasker.values_revision` gives another object, and keep the AD-1240 groups whole. Masking only what compaction reads would leave the main requests as they are. Nearest neighbour: R5.

**Comment for #1754 (after the merge):**

> The item of comment 8087452204 about inner prompts is done on main: the page section that `read_page` gives its own model and the record that `ward_room_lookup` gives the chain are masked before a section of them is cut, and so is the reference that a lookup's answer repeats. A value that the page's fetch limit split is not covered (#1820, `ad-1337 R30`). Offsets and totals count the masked text. When masking fails, `read_page` returns an error without a model call, and the lookup says that the Ward Room is not available. Tests: `tests/test_ad1337_s6_guidance_evidence_and_inner_prompts.py`. This issue stays open for its other items.
>
> One new item, found by reading and not run:
>
> - [ ] **Other inner prompts pass no mask (P3, Low; older than this slice).** `web_search`, `get_weather` and `get_news` give fetched text to their own model (`web_agents.py:638`, `:652`, `:835`, `:897`), as does `cognitive/research.py:260`. The thread text and the other query results in the chain's ANALYZE and COMPOSE prompts pass no mask either. COMPOSE also repeats ANALYZE's JSON, the asked reference in it, when ANALYZE gave no brief (`compose.py:457`), and two INFO lines write that reference to the log (`lookup.py:715` and `query.py:451`, lines before this slice). Smallest repair for the three readers: the same three lines as in `read_page`, before the cut.

## 14. Review brief: properties to verify

1. Every string of an observation that `render_repository_instructions` writes, except fixed words, statuses and counts, passes `shown` before `_html_json` or `_content_prefix`.
2. `KeptRouteText` returns a kept text only for the same observation object and the same `values_revision` object, never keeps a withheld answer, and reads no private member of `SecretMasker`.
3. With no masker, each of the four texts is byte-identical to the base.
4. A message for a delegation holds no frame past half of `max_chars`, and its frame passes the masker at both history sites.
5. `read_page` masks before it cuts a section. The lookup masks titles, bodies, callsigns, deletion reasons, channel names, author ids and the reference as asked before `render_lookup` shows them, and looks up the reference unchanged. A failed pass sends none of the text. An earlier read limit is outside this promise (R30).
6. No line of AD-1333 slice 2 changes. Evidence is masked at the message boundary only, but for one case: beside a delivery that the render seam withheld, it passes the masker twice (2.3).

**Scope of round 2: a delta.** It covers U-1 (the accessor and its one use), U-7, U-8 block 4, the new cases of T-1 and the changed text. No type or call that is on main changes: `values_revision` is an addition, and `masked_lookup`, which takes one more argument, is new in this slice with one caller.
