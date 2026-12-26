# BF-1139 (#1754): two paged readers mask the whole text before they cut it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26

**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 (v1.1, after review round 1; section 17)

**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 (v1.2: the Red nodes of Z13 and Z21 corrected after the executed campaign of v1.1 on candidate tree `1e8973738`; nothing else changed)

**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 (v1.3, after review round 2: each carried label is checked by itself; section 18)

**Status:** v1.3, ready to rebuild. The Architect executed nothing. **Executed by the orchestrator, on earlier trees:** the base reds of section 1, v1's counts (F0, Z1 to Z21) and the campaign of v1.1 on tree `1e8973738`, which gave v1.2's counts for Z13 and Z21. **Read, not executed:** every count that v1.3 changes or adds, which is F0 (25 failed, 10 passed), T17, T18, and the rows Z13, Z17, Z18, Z23, Z29 and Z30.

**Owning issue:** #1754, the checklist item "`read_record` and `recall_artifact` cut their text before the executor masks it" (comment 8080602892; ruling in comment 8087452204). One slice, and it ends that item, not the issue. Each commit body ends with `Refs #1754.`
**Security note:** part (2) below shows a crew member's model both halves of a known credential value. The value must already stand in a record or an artifact that this crew member may read.
**Dependencies:** AD-1337 S2 (the executor's masking), BF-1015 S1 (`read_record`), AD-1226 (`recall_artifact`), BF-1117 (the late masker lookup), all in the base.
**Base:** main `58b85d4453380e5ae5912561978f24717aec2034`, read at `G:\tmp\base-1754`. Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** BF-1139. Highest BF in use: BF-1138. Sources: `git log --all` subjects (BF-1137 and BF-1138 are the other lane's, #2034), issue titles in all states, `prompts/bf-*.md`; a GitHub search for "BF-1139" returns no issue with that number in its title. Recheck before C0. The number is announced to the other lane on #2173 (comment 8089377455) and on #1754. **No commit subject carries it:** the ledger pair is generated before the commits are made, and a number in a subject would change the ledger that the gate checks.
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR.
**Size:** 19 hunks in six product files, one new test file. All counts stand once, at the end of section 13.
**Text:** all new text is ASCII. Tracker and commit text hold no status word of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py`).

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`; set `$env:PYTHONPATH = (Get-Item .\src).FullName` first.

**Overlap with the queue.** This item changes one line of `runtime.py`, inside the `init_communication(...)` call of `start()` (base `:3447`). #1934 (`78cbef18c`) changes `runtime.py` at base `:2850` and `:3861`, and none of the other five product files (checked with `git diff 58b85d445...78cbef18c`). Slice 2 of #2274 touches none of the six. No SEARCH here stands inside one of #1934's hunks. All three insert at the top of `PROGRESS.md` and `DECISIONS.md`: keep every entry.

## 1. Problem

Both tools take a section of at most 4,000 characters out of a stored text and return it (`read_record_tool.py:243-253`, `recall_artifact_tool.py:290-308`). The executor masks the result afterwards (`executor.py:772-773`, `:999-1021`). So the mask sees a section, never the text:

| # | Defect | Measured on the base by the orchestrator, 2026-12-26 07:51Z, real masker, registry, executor and loop, `read_record` |
|---|---|---|
| 1 | A placeholder can be longer than the value it replaces. The section then passes the loop's 6,000 limit, the loop cuts its middle, and the header still names the next offset, so that text is lost without a trace | 250 copies of an 8-character value: sections of 5,815, 4,000 and 249 characters; the masked whole is 13,499 and the sections join to 10,064 |
| 2 | A known value that lies across a section's edge is whole in neither section, so neither mask finds it | A 40-character token at 3,980: its first 20 characters stand in section 1, its last 20 in section 2 |

The model chooses `offset`, so for (2) any offset inside a value shows the rest of it; the value need not lie at a multiple of 4,000.

`recall_artifact` has the same order by reading; T2 and T4 are its first executed evidence.

## 2. Decisions

**D1. Mask, then cut.** Each tool masks its whole text with the vessel's own masker and cuts the masked text. Offsets and totals therefore count characters of the masked text. A text that holds no known value gives the exact result of today.

| Rank | Alternative | Why not |
|---|---|---|
| 1 (chosen) | The tool masks the whole text through one shared helper, then cuts | Small; settles both defects |
| 2 | The tool returns the whole text and the executor masks and cuts | Moves one tool's paging into the seam of every tool |
| 3 | The tool cuts with a margin on both sides, so that a split value is seen whole | Needs the longest form of any value, and leaves defect 1 |
| 4 | A code of the text in the answer, as D11 of #1934 | That guards against a text that changes between two calls. Here the next section is read again from the store, as today |

**D2. A settled text or nothing.** `mask_before_cut` runs a second pass when the first one replaced something. If the second pass changes the text, the executor would rewrite the section after the cut, which is the defect again. The tool then answers with `MASKING_FAILED_TEXT` as its error, as after a failed pass. AD-1332's `turn_diff.py:403-419` has the same check. A loop until nothing changes was rejected: it needs a bound, and this case needs one value that contains another value's placeholder.

**D3. The masker is looked up at each call**, because the runtime builds it in Phase 8 and registers `read_record` in Phase 7. `recall_artifact` has the runtime already; `read_record` gets a lookup, as the federation bridge does (`runtime.py:3073`). No masker means no masking, as in the executor today.

**D4. The audit event stays.** After D1 the executor finds nothing left to mask, so `SECRET_MASKED` would fall silent. `PreMaskedResult`, a `ToolResult` with two typed fields, carries the labels and the failed flag, and `_mask_registry_result` adds them to its own. Not `metadata`: that is a free dict of every tool, and a key in it would be read as a label. **The labels are those of the whole text**, so each section of a text that holds a known value gives one event, also a section without a placeholder. A label list for the section alone would miss a placeholder that the cut splits. `read_record`'s `PAST_END` answer carries them too: it read and masked the whole text, and its total is the masked one.

**D5. In a worker thread.** The text has no upper bound, and two passes over it would hold the event loop. One `asyncio.to_thread` covers both.

**D6. The claim at `read_record_tool.py:31-32`** ("so the loop never cuts it") was untrue after masking. It now says why it holds and names its one exception.

**D7. Not in this slice:**

| Matter | Why |
|---|---|
| `read_page` and `ward_room_lookup` | Their sections go to an inner model whose prompt passes no mask at all: its own item on #1754. Whoever builds it must mask before the cut there too (`web_agents.py:234`, `ward_room/lookup.py:551`) |
| `oracle_query`'s cut notice | It states the record's stored length; `read_record` states the masked length. They differ only when a value was replaced, and the notice gives no offset |
| `size_bytes` in `recall_artifact` | The size of the stored file, as before |
| A long `recall_artifact` section full of line ends or quotes | The loop shows a dict as its `repr`, where each such character takes two. About 1,700 of them in one section pass 6,000. Same on the base, and unrelated to masking: record it on #1754 as P3 |

**D8. A section stays 4,000 characters, also when it is over AD-1240's 12,288 bytes.** The loop offloads such a result: the model gets a pointer, and the whole section, with its header and next offset, lies in a workspace file that `read_file` reads. A section needs about 3,000 four-byte characters for that. The base does the same with every such text that holds no known value. With a long known value the base stayed below the bytes only because it cut first and masked afterwards, which made the section short; that is the order this item repairs.

| Rank | Option | Why (not) |
|---|---|---|
| 1 (chosen) | Record it as a limit and pin the offload path (T15) | No text is lost, the offsets hold, and a text with a known value is delivered as the same text without one |
| 2 | Shorten the section by its serialized bytes, only when masking changed the text | A second paging rule that depends on the content, and each tool would have to measure its own rendering, for up to two extra reads in a rare case. The same text without a known value would still be offloaded |
| 3 | Shorten every section by its bytes | Changes the answers of texts without a known value |

**D9. One `SECRET_MASKED` per seam, as AD-1337 built it.** The producer seam emits for what the tool or the executor masked (`executor.py:1594`), the render seam for a text that only the rendering made visible (`render_masking.py:12-14`); the payload's `seam` says which. So one call can give two events, on the base too, when the section and the `repr` of the dict each hold a known value. v1's "once for each call" was the wrong claim, not the code. One combined event was rejected: the hook has already emitted when the loop renders, so it needs state across the executor and the loop, and a payload that names two seams.

**D10. The carried fields are checked before they reach the event.** The event is stored. `carried_labels` runs in the producer seam, because the check needs the vessel's masker, which `PreMaskedResult` does not have. It accepts a `bool` flag and a `frozenset` of plain labels (`secret_label`: characters and at most 64) of which none holds a known value. Anything else is a defect of the tool: the output is withheld, the event says `failed`, it names only what the executor itself masked, and one ERROR line names the tool and no label. That is the treatment of an answer that is not a `ToolResult`.

**Each label is tested by itself (v1.3).** v1.1 masked all labels as one joined text. That text can hold a known value that no label holds, so a correct answer was withheld (section 18). `carried_labels` now reads the known values once, through the masker's own `_patterns`, and looks for each form in each label.

| Rank | Option | Why (not) |
|---|---|---|
| 1 (chosen) | One read of the values, then each label by itself, inside `carried_labels` | No text is made out of two labels, so neither a separator nor the order of the set matters. One read for any number of labels, as in v1.1. No new public method: the function and the masker stand in one module |
| 2 | The same as a new public method of `SecretMasker` | The same behaviour, but a wider shared contract for one caller |
| 3 | `mask_result` over a tuple of the labels | Also one read, and correct for each string. But its walk stops without a sign at `max_nodes`, so labels past that bound would pass unchecked |
| 4 | One `mask_text` for each label, with a bound on their number | One read of all four sources for each label on the event loop, and a bound that withholds a correct answer or skips the check |
| 5 | The join with another separator | A known value can hold any separator |

**Why a label of the masker always passes.** `_patterns` shows a label only when its whole placeholder `<secret:LABEL>` holds no form of a known value, and the label is a part of that placeholder. This holds while the values are those of the tool's pass; limit (d) is the other case. **No bound on the number of labels is needed:** one label has at most 64 characters, the work grows in step with labels times forms, a label of these two tools is the name of a known value, and the event lists 16 and counts the rest. `mask_text` does nothing else that the check loses: it has no counter and no event, and its one ERROR line for a failed read is kept (`_log_failure`).

**Recorded limits.** (a) A value that is rotated, added or removed between two calls changes the masked length, so the next offset can be off by that difference; the executor still masks each section. (b) A record path that holds a known value many times is masked in the header by the executor and could make the answer longer than 6,000. (c) D8: a section over 12,288 bytes is offloaded, and it needs what every offloaded result needs, a workspace and two more turns of the loop. (d) If a value that stands inside a carried label becomes known between the tool's pass and the check, that one answer is withheld, because the event would store the value; at the next call `_patterns` shows that label as `unnamed`. The check covers each label, not a text that a later reader makes out of several, such as the JSON of the event's list; on the base that is the same for the executor's own labels. None needs a repair here.

## 3. Operation order and commits

| Commit | Subject | Holds |
|---|---|---|
| C0 | `docs(prompts): contract for masking a paged text before the cut` | this file. No number in a subject (header, **Number**) |
| C1 | `fix(tools): read_record and recall_artifact mask the whole text before they cut it` | R-1 to R-20 |
| C2 | `docs(trackers): record masking before the cut` | R-K1, R-K2 and two generated files |

1. The premise checks of section 14. 2. F0 on the base (section 5). 3. Apply R-1 to R-20. 4. F1-A to F1-D and the mutation table. 5. Commit C1. 6. Apply R-K1 and R-K2. 7. `PY scripts/gen_ad_ledger.py`. 8. F2. 9. Commit C2. No setting is added, so no config artefact is regenerated.

## 4. Captain boundary and consumer trace

**Nothing to decide.** No setting, consensus, approval, egress or access rule changes, and no control gets weaker. It is live after a restart.

| Case | What the crew member's model gets |
|---|---|
| No known value in the text, or no masker | As today, character for character |
| A known value anywhere in the text | Its placeholder, or a part of the placeholder at an edge; never a part of the value |
| Following each stated offset to the end | The whole masked text, no gap and no overlap |
| An offset at or past the masked end | `read_record`: its `PAST_END` answer with the masked total. `recall_artifact`: an empty last page |
| A pass that fails, or does not settle | `tool output withheld: secret masking failed`, as an error |
| A section over 12,288 bytes in UTF-8 | A pointer to a workspace file that holds the whole section, as for any large result (D8) |

**Other readers:** `metadata` of `read_record` (`start`, `end`, `total`) follows the masked text; nothing in `src/probos` reads it. A `ToolResult` subclass is already normal here (`FindingToolResult`, `WorkPullReceipt`, `OwnedStepsViewResult`), and the one exact-type test on results is for `run_python` (`agentic_dispatch.py:617-621`). The `SECRET_MASKED` payload keeps its shape.

## 5. Tests

New file `tests/test_bf1139_mask_before_cut.py` (R-20): 18 functions, 35 nodes. No other test is edited.

| T | Test | Nodes | Proves |
|---|---|---|---|
| T1 | `test_read_record_never_shows_half_of_a_known_value` | 1 | Real loop; the token lies across the first cut |
| T2 | `test_recall_artifact_never_shows_half_of_a_known_value` | 1 | The same for a stored artifact |
| T3 | `test_read_record_sections_join_to_the_whole_masked_text` | 1 | Real loop; nothing lost between two offsets |
| T4 | `test_recall_artifact_pages_join_to_the_whole_masked_text` | 1 | The same |
| T5 | `test_no_offset_shows_a_piece_of_a_known_value` | 2 | Offsets the model chooses inside the value |
| T6 | `test_a_text_that_does_not_settle_is_withheld_and_audited` | 2 | D2, and the failed flag of the event |
| T7 | `test_a_failed_pass_withholds_the_text_in_the_tool_itself` | 2 | The tool alone, without the executor's own pass |
| T8 | `test_the_audit_event_still_names_what_was_masked` | 2 | D4 |
| T9 | `test_totals_and_the_end_refer_to_the_masked_text` | 2 | Total, an offset between the masked and the stored length, and one event for each of the two calls |
| T10 | `test_a_text_without_a_known_value_is_as_before` | 4 | No masker, and a masker that finds nothing |
| T11 | `test_the_masker_is_looked_up_at_each_call` | 2 | D3 |
| T12 | `test_both_passes_run_in_a_worker_thread` | 1 | D5, and no pass without a masker |
| T13 | `test_a_started_runtime_hands_read_record_its_own_masker` | 1 | A real boot: `runtime.py` through `init_communication` to the registration |
| T14 | `test_the_executor_adds_the_tools_labels_to_its_own` | 1 | The union in the producer seam |
| T15 | `test_a_section_over_the_byte_threshold_is_stored_whole` | 4 | D8, through the real offload: the file holds the whole section and its next offset, with a known value and without one |
| T16 | `test_malformed_masking_fields_withhold_the_output` | 5 | D10: a known value, a line end, 65 characters, no set, a flag that is no `bool` |
| T17 | `test_labels_that_only_together_make_a_known_value_pass` | 2 | D10: review round 2's case, through both real tools and the executor. Ten ways to write the two labels as one text are known values too, in both orders, because a `frozenset` has no fixed order |
| T18 | `test_a_label_check_that_cannot_read_the_values_gives_no_labels` | 1 | D10: a failed read in the check itself is fail closed; T16 shows what the executor makes of that answer |

**Red before (F0: base source with R-20 copied in):** 25 failed, 10 passed. The 10: T8 (2), T10 (4), T17 (2: the base gives this answer and this event) and T15 `plain` (2), which shows that the base offloads the same text without a known value. T1 to T7, T9, T11, T13 and T15 `known` (2) fail on their own assertion (17); T12, T14, T16 (5) and T18 (8) fail on the import of a name that does not exist yet, inside the test. `_register_reader` passes the lookup only when the registration takes one, so that the base fails on what it shows and not with a `TypeError`.

**The loop's other limit.** A result over 12,288 bytes (`workspace_results.py:19`) is offloaded to a workspace that the test runtime of T1 to T4 does not have. T3 and T4 stay below it on the base: 250 copies give a first section of 9,250 characters. T15 brings a real workspace store (`tests/test_ad1240_tool_result_delivery.py`, `_environment`).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; run the new test file)

Tags: SM `security/secret_masking.py`; EX `tools/executor.py`; RR `tools/read_record_tool.py`; RA `tools/recall_artifact_tool.py`; SC `startup/communication.py`; RT `runtime.py`. In the last column `r` is the `read_record` node and `a` the `recall_artifact` node; T15 stands for its `known` node (its `plain` nodes stay green under every mutant). v1.1 changes the rows Z1 to Z6, Z9, Z13 to Z15, Z17 and Z18 and adds Z22 to Z28. v1.3 changes Z13, Z17, Z18 and Z23 and adds Z29 and Z30. The test file and SM change, so run the whole table again.

| # | File | Old text | New text | Red nodes |
|---|---|---|---|---|
| Z1 | RR | `text = masked.text` | (line removed: cut before mask) | T1, T3, T5r, T9r, T11r, T15r (6) |
| Z2 | RA | `self._page(masked.text, offset, located, ref)` | `self._page(text, offset, located, ref)` | T2, T4, T5a, T9a, T11a, T15a (6) |
| Z3 | RR | `text = masked.text` then `total = len(text)` | the two lines swapped (stored total) | T3, T9r, T15r (3) |
| Z4 | RA | `output=self._page(masked.text, offset, located, ref)` | `output={**self._page(masked.text, offset, located, ref), "total_chars": len(text)}` | T4, T9a, T15a (3); executed on v1: T4, T9a (2) |
| Z5 | RR | `self._secret_masker_fn = secret_masker_fn` | `early = secret_masker_fn() if secret_masker_fn is not None else None`, then `self._secret_masker_fn = lambda: early` | T1, T3, T5r, T6r, T7r, T9r, T11r, T15r (8) |
| Z6 | RA | `self._runtime = runtime` and `secret_masker_of(self._runtime)` | the first adds `self._early = secret_masker_of(runtime)`; the second becomes `self._early` | T2, T4, T5a, T6a, T7a, T9a, T11a, T15a (8) |
| Z7 | RT | the `secret_masker_fn=` line of R-19 | (removed) | T13 (1) |
| Z8 | SC | the `secret_masker_fn=secret_masker_fn,` of R-18 | (removed) | T13 (1) |
| Z9 | SC | the `secret_masker_fn=secret_masker_fn,` of R-16 | (removed) | T1, T3, T5r, T6r, T7r, T9r, T11r, T15r (8) |
| Z10 | SM | `if second.text != first.text:` | `if False:` | T6 (2) |
| Z11 | RR | `if masked.failed:` | `if False:` | T6r, T7r (2) |
| Z12 | RA | `if masked.failed:` | `if False:` | T6a, T7a (2) |
| Z13 | EX | `names \| carried` | `names` | T8 (2), T9 (2), T14 (1), T17 (2) |
| Z14 | EX | `failed or result.masking_failed` | `failed` | T6 (2) |
| Z15 | EX | `names \| carried` | `carried` | T14 (1) |
| Z16 | SM | `return await asyncio.to_thread(_mask_settled, masker, text)` | `return _mask_settled(masker, text)` | T12 (1) |
| Z17 | RR | the `masked_names=masked.names,` of the section's answer (R-11) | (removed) | T8r, T9r, T17r (3) |
| Z18 | RA | `masked_names=masked.names,` | (removed) | T8a, T9a, T17a (3) |
| Z19 | RR | `masking_failed=True` | `masking_failed=False` | T6r (1) |
| Z20 | RA | `masking_failed=True` | `masking_failed=False` | T6a (1) |
| Z21 | SM | in `mask_before_cut`: `return MaskOutcome(text, frozenset(), False)` | `return MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)` | T10 without a masker (2), T11 (2), T12 (1) |
| Z22 | RR | the `masked_names=masked.names,` of the `PAST_END` answer (R-10) | (removed) | T9r (1) |
| Z23 | SM | `return None if any(_present(patterns, name) for name in names) else names` | `return names` | T16 `known_value` (1) |
| Z24 | SM | `if any(secret_label(name) != name for name in names):` | `if False:` | T16 `line_end`, `too_long` (2) |
| Z25 | SM | ` or not isinstance(names, frozenset)` | (removed) | T16 `not_a_set` (1) |
| Z26 | SM | `type(result.masking_failed) is not bool or ` | (removed) | T16 `flag_is_no_bool` (1) |
| Z27 | EX | `failed, answer = True, ToolResult(error=MASKING_FAILED_TEXT)` | `failed = True` | T16 (5) |
| Z28 | EX | `failed, answer = True, ToolResult(error=MASKING_FAILED_TEXT)` | `answer = ToolResult(error=MASKING_FAILED_TEXT)` | T16 (5) |
| Z29 | SM | `any(_present(patterns, name) for name in names)` | `_present(patterns, "\n".join(names))` (the join of v1.1) | T17 (2) |
| Z30 | SM | in `carried_labels`: the `return None` after `_log_failure(exc)` | `return names` | T18 (1) |
| M1 | SM | control: one word of a docstring | | none |
| M2 | SM | control: `second` renamed throughout `_mask_settled` | | none |

No row for `not masked.failed and` in EX: without it a pass that fails is still withheld and still gives `failed`, and only a second, misleading ERROR line and a lost `metadata` would differ.

## 7. Focused commands, gate

Form: `PY -m pytest <files> -q -n 4 --dist=loadfile`. Each name stands for `tests/<name>.py`.

- **F0** (base source with R-20, 1 file): `test_bf1139_mask_before_cut`. Expected: section 5.
- **F1-A** (the change and the two tools' users, 12 files): `test_bf1139_mask_before_cut test_bf1015_s1_read_record test_bf1015_s2_cut_notices test_ad1226_recall_artifact test_ad1227_recent_outputs test_ad1228_standing_interests test_ad1179_tool_schema_golden test_bf1020_s2_whole_post_lookup test_bf1020_s3_episode_sources test_ad1139_oracle_query_tool test_bf949_notebook_reader_identity test_ad1140_publish_finding`
- **F1-B** (masking, its events and its other seams, 14 files): `test_ad1337_secret_masking test_ad1337_executor_seam test_ad1337_render_seam test_ad1337_reflect_route test_ad1337_per_run test_ad1337_r23_hermetic_cli test_bf1117_federation_ingress_masks_peer_results test_ad1332_s2_turn_net_diff test_ad1195_durable_event_seam test_ad1195_durable_producers test_ad1195_event_persistence_contract test_ad1203_trace_routes test_ad1240_tool_result_delivery test_ad1316_governed_effect_broker`
- **F1-C** (startup and boot, 13 files): `test_ad1187_agent_work_pull test_ad1400_sa_the_oracle_reads_the_eventlog test_bf1017_alert_persistence test_bf1076_readers_take_the_ontology_department test_ad1346_identity_service_boot test_ad1346_admission_service test_ad1346_admission_store_writes test_ad1393_s3c_shadow_atomic_write_and_run test_bf331_workforce_resource_registration test_ad1129_eventlog_query_tool test_ad1347_s1_agent_work test_ad1356_s2_tool_effect_table test_issue1419_failed_start_rollback`
- **F1-D** (structure and censuses, 15 files): `test_layer_boundaries test_ad1270b_architecture_fitness test_ad1270b_seam_contracts test_ad1324_srp_layout test_ad1343_seam_registry test_ad1343_stop_seam_inventory test_ad1346_admission_effect_census test_ad1346_admission_egress_census test_ad1346_admission_egress_sinks test_ad1346_admission_build_test_sink test_ad1346_admission_subprocess_plumbing test_ad1346_admission_store_family_census test_ad1346_admission_file_write_census test_ad680_public_runtime_api test_distribution`
- **F2** (trackers, 2 files): `test_ad1184_ad_ledger test_standing_orders_layout`, then `PY scripts/gen_ad_ledger.py --check`

**Gate (main session):** one full canonical broad gate over all three commits, `PY scripts/run_test_gate.py --label bf-1139 --receipt logs/gates/bf-1139.receipt.json`, at the count **Gate workers** sets.

## 8. Review brief (GPT Diff Reviewer)

The change claims: `read_record` and `recall_artifact` mask their whole text and then cut it, so a crew member's model never gets a part of a known value and never loses text between two stated offsets. The consumer that must accept it is that model, through the executor and the agentic loop. Check these properties:

1. For every offset, no part of a known value that `mask_text` would replace in the whole text appears in either tool's answer.
2. Following each stated offset from 0 covers the whole masked text, each section once, and the loop drops no part of a section (except the limits below). A section over 12,288 bytes reaches the model as a pointer to a file that holds it whole (D8).
3. A text without a known value, and a runtime without a masker, give the exact answers of the base.
4. When a pass fails or does not settle, no text of the record or the artifact is in the result, and `SECRET_MASKED` says `failed`.
5. The producer seam's `SECRET_MASKED` fires once for each call that masks a text with a known value, also at or past the masked end, with labels only. The render seam keeps its own event (D9). No tool's `metadata` can add a label, and a malformed carried field withholds the output and reaches no event (D10). Labels that the masker made itself pass the check, whatever the other known values are (D10; limit (d)).
6. The masker is the runtime's own and is looked up at each call; a started runtime hands it to `read_record`.
7. The passes over the text do not run on the event loop. The check of the carried labels does: one read of the known values for all labels together, then each short label by itself. The executor's own pass reads them there too, as on the base. So a call on a text with a known value reads them four times in all, twice on the loop; the base once.
8. `read_record`'s access rule, its error texts and `recall_artifact`'s ownership rule are unchanged.

Recorded limits, not findings: the four matters of D7; limits (a) to (d) of section 2; labels of the whole text on each section (D4); one event per seam (D9).

**Not a breach:** `_store` of `tests/test_bf949_notebook_reader_identity.py` runs git (initialise, add, commit) inside the scratch records folder, also with `auto_commit=False`, because the records store owns that repository. It touches no worktree.

End with `Size findings: N`.

## 9. Implementation

### R-1: `src/probos/security/secret_masking.py` (base `:29`, import)

SEARCH:
```python
import base64
import dataclasses
```
REPLACE:
```python
import asyncio
import base64
import dataclasses
```

### R-2: `src/probos/security/secret_masking.py` (base `:96`, the typed result)

SEARCH:
```python
    result: ToolResult
    names: frozenset[str]
    failed: bool


def env_name_is_mask_shaped(name: str) -> bool:
```
REPLACE:
```python
    result: ToolResult
    names: frozenset[str]
    failed: bool


@dataclasses.dataclass(frozen=True)
class PreMaskedResult(ToolResult):
    """BF-1139 (#1754): the result of a tool that masked its whole text before it cut a section (``mask_before_cut``).

    The executor's pass finds nothing left in that section, so the labels of the whole text travel here, and the
    producer seam checks them (``carried_labels``) and adds them to the call's ``SECRET_MASKED`` event. Typed fields
    and not ``metadata``, which any tool may fill: nothing a tool puts there is read as a label. ``masking_failed``:
    the tool withheld its text.
    """

    masked_names: frozenset[str] = frozenset()
    masking_failed: bool = False


def env_name_is_mask_shaped(name: str) -> bool:
```

### R-3: `src/probos/security/secret_masking.py` (base `:270`, the helper)

SEARCH:
```python
class RouteTextMask:
```
REPLACE:
```python
def _mask_settled(masker: SecretMasker, text: str) -> MaskOutcome:
    """``mask_before_cut``'s passes, on the calling thread."""
    first = masker.mask_text(text)
    if first.failed or not first.names:
        return first
    second = masker.mask_text(first.text)
    if second.failed:
        return second
    if second.text != first.text:
        logger.error("BF-1139: a second secret masking pass changed the text; the output is withheld")
        return MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)
    return first


async def mask_before_cut(masker: SecretMasker | None, text: str) -> MaskOutcome:
    """BF-1139 (#1754): ``text`` masked whole, for a tool that returns one section of it.

    The executor masks only what a tool returns. A value that a section's edge splits is whole in neither section, and
    a placeholder longer than its value moves text past the offsets the section states. So such a tool masks first,
    cuts the masked text and counts its offsets there. Without a masker ``text`` itself, as in the executor.

    A second pass must change nothing, or the executor would rewrite the section after the cut. If it changes the text,
    or a pass fails, ``failed`` is true and the text is ``MASKING_FAILED_TEXT``, which the tool returns as its error.
    The passes run in a worker thread, because the length of ``text`` has no bound.
    """
    if masker is None:
        return MaskOutcome(text, frozenset(), False)
    return await asyncio.to_thread(_mask_settled, masker, text)


def carried_labels(masker: SecretMasker, result: PreMaskedResult) -> frozenset[str] | None:
    """BF-1139: the labels ``result`` carries for ``SECRET_MASKED``, or None when one of its two fields is malformed.

    The event is stored, so a tool's word is not enough: the flag is a ``bool``, each name is a plain label and none
    holds a known value. Each name is tested by itself, against one read of the values: a text made of several names
    can hold a known value that none of them holds. The labels of ``mask_text`` pass, because ``_patterns`` applied
    the same rules to them, unless the values changed in between. A read that fails gives None (AD-1337 D7).
    """
    names = result.masked_names
    if type(result.masking_failed) is not bool or not isinstance(names, frozenset):
        return None
    if any(secret_label(name) != name for name in names):
        return None
    try:
        patterns = masker._patterns()
    except Exception as exc:  # AD-1337 D7: fail closed
        _log_failure(exc)
        return None
    return None if any(_present(patterns, name) for name in names) else names


class RouteTextMask:
```

### R-4: `src/probos/tools/executor.py` (base `:1005`, the docstring)

SEARCH:
```python
    is not a ``ToolResult``, withholds the output (fail closed).
```
REPLACE:
```python
    is not a ``ToolResult``, withholds the output (fail closed). A tool that masked its text before cutting it hands
    its labels on in a ``PreMaskedResult``, and they join this pass's own; malformed ones withhold it too (BF-1139).
```

### R-5: `src/probos/tools/executor.py` (base `:1008`, import)

SEARCH:
```python
    from probos.security.secret_masking import MASKING_FAILED_TEXT
```
REPLACE:
```python
    from probos.security.secret_masking import MASKING_FAILED_TEXT, PreMaskedResult, carried_labels
```

### R-6: `src/probos/tools/executor.py` (base `:1018`, the merge)

SEARCH:
```python
    ctx.secrets_masked = tuple(sorted(masked.names))
    ctx.secret_masking_failed = masked.failed
    return masked.result
```
REPLACE:
```python
    names, failed, answer = masked.names, masked.failed, masked.result
    if not masked.failed and isinstance(result, PreMaskedResult):
        carried = carried_labels(masker, result)
        if carried is None:
            logger.error(
                "BF-1139: tool=%s returned malformed masking fields; the output is withheld", ctx.record_tool_id,
            )
            failed, answer = True, ToolResult(error=MASKING_FAILED_TEXT)
        else:
            names, failed = names | carried, failed or result.masking_failed
    ctx.secrets_masked = tuple(sorted(names))
    ctx.secret_masking_failed = failed
    return answer
```

### R-7: `src/probos/tools/read_record_tool.py` (base `:31`, DD-4)

SEARCH:
```python
:data:`SECTION_CHARS`; each answer opens with the characters it holds, the total, and the next call or the end. An answer
is at most :data:`MAX_OUTPUT_CHARS`, below the agentic loop's shipped per-result bound (6,000), so the loop never cuts it.
```
REPLACE:
```python
:data:`SECTION_CHARS`; each answer opens with the characters it holds, the total, and the next call or the end. An answer
is at most :data:`MAX_OUTPUT_CHARS`, below the agentic loop's shipped per-result bound (6,000), so the loop does not cut it.
BF-1139 (#1754): the whole text is masked before it is cut, and every offset and total counts the masked text. So no edge
splits a known value, and the executor's later masking changes no section. It can still lengthen the header, when the
record's own path holds a known value.
```

### R-8: `src/probos/tools/read_record_tool.py` (base `:51`, import)

SEARCH:
```python
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params
```
REPLACE:
```python
from probos.security.secret_masking import MASKING_FAILED_TEXT, PreMaskedResult, SecretMasker, mask_before_cut
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params
```

### R-9: `src/probos/tools/read_record_tool.py` (base `:169`, the lookup)

SEARCH:
```python
    def __init__(self, *, records_store: Any, reader_resolver: ReaderResolver) -> None:
        self._records = records_store
        self._resolve_reader = reader_resolver
```
REPLACE:
```python
    def __init__(
        self,
        *,
        records_store: Any,
        reader_resolver: ReaderResolver,
        secret_masker_fn: Callable[[], SecretMasker | None] | None = None,
    ) -> None:
        self._records = records_store
        self._resolve_reader = reader_resolver
        # BF-1139: asked at each call, because the runtime builds its masker after this tool. None masks nothing.
        self._secret_masker_fn = secret_masker_fn
```

### R-10: `src/probos/tools/read_record_tool.py` (base `:242`, mask before the cut, and the answer past the end)

SEARCH:
```python
        canonical, text = found
        total = len(text)
        if offset > 0 and offset >= total:
            return ToolResult(
                error=PAST_END.format(offset=offset, path=canonical, total=total), duration_ms=_elapsed(started),
            )
```
REPLACE:
```python
        canonical, text = found
        masker = self._secret_masker_fn() if self._secret_masker_fn is not None else None
        masked = await mask_before_cut(masker, text)  # BF-1139: every offset below counts the masked text
        if masked.failed:
            return PreMaskedResult(error=MASKING_FAILED_TEXT, duration_ms=_elapsed(started), masking_failed=True)
        text = masked.text
        total = len(text)
        if offset > 0 and offset >= total:
            return PreMaskedResult(
                error=PAST_END.format(offset=offset, path=canonical, total=total), duration_ms=_elapsed(started),
                masked_names=masked.names,
            )
```

### R-11: `src/probos/tools/read_record_tool.py` (base `:251`, the answer)

SEARCH:
```python
        return ToolResult(
            output=output, duration_ms=_elapsed(started), metadata={"start": offset, "end": end, "total": total},
        )
```
REPLACE:
```python
        return PreMaskedResult(
            output=output, duration_ms=_elapsed(started), metadata={"start": offset, "end": end, "total": total},
            masked_names=masked.names,
        )
```

### R-12: `src/probos/tools/recall_artifact_tool.py` (base `:35`, import)

SEARCH:
```python
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params
```
REPLACE:
```python
from probos.security.secret_masking import MASKING_FAILED_TEXT, PreMaskedResult, mask_before_cut, secret_masker_of
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params
```

### R-13: `src/probos/tools/recall_artifact_tool.py` (base `:268`, mask before the cut)

SEARCH:
```python
        text = bytes(blob or b"").decode("utf-8", errors="replace")
        return _done(self._page(text, offset, located, ref))
```
REPLACE:
```python
        text = bytes(blob or b"").decode("utf-8", errors="replace")
        # BF-1139 (#1754): masked whole, then cut, so no edge splits a known value and every offset and total counts
        # the masked text. The masker is looked up at each call, because the runtime builds it late.
        masked = await mask_before_cut(secret_masker_of(self._runtime), text)
        if masked.failed:
            return PreMaskedResult(
                error=MASKING_FAILED_TEXT, duration_ms=(time.monotonic() - t0) * 1000.0, masking_failed=True,
            )
        return PreMaskedResult(
            output=self._page(masked.text, offset, located, ref),
            duration_ms=(time.monotonic() - t0) * 1000.0,
            masked_names=masked.names,
        )
```

### R-14: `src/probos/startup/communication.py` (base `:28`, type import)

SEARCH:
```python
    from probos.protocols import EventLogQueryAuditSink, EventLogReaderProtocol
```
REPLACE:
```python
    from probos.protocols import EventLogQueryAuditSink, EventLogReaderProtocol
    from probos.security.secret_masking import SecretMasker
```

### R-15: `src/probos/startup/communication.py` (base `:141`, the registration's parameter)

SEARCH:
```python
    ontology: Any,
) -> None:
    """BF-1015 S1 (#1904): register ``read_record`` beside ``oracle_query`` (default-OFF; the same flag).
```
REPLACE:
```python
    ontology: Any,
    secret_masker_fn: Callable[[], SecretMasker | None] | None = None,  # BF-1139: the tool asks it at each call
) -> None:
    """BF-1015 S1 (#1904): register ``read_record`` beside ``oracle_query`` (default-OFF; the same flag).
```

### R-16: `src/probos/startup/communication.py` (base `:163`, the construction)

SEARCH:
```python
        ReadRecordTool(
            records_store=records_store,
```
REPLACE:
```python
        ReadRecordTool(
            records_store=records_store,
            secret_masker_fn=secret_masker_fn,
```

### R-17: `src/probos/startup/communication.py` (base `:384`, `init_communication`'s parameter)

SEARCH:
```python
    records_store: Any = None,  # AD-1140: RecordsStore for the commons-write tool
```
REPLACE:
```python
    records_store: Any = None,  # AD-1140: RecordsStore for the commons-write tool
    secret_masker_fn: Callable[[], SecretMasker | None] | None = None,  # BF-1139 (#1754): for read_record
```

### R-18: `src/probos/startup/communication.py` (base `:900`, the call)

SEARCH:
```python
    _register_read_record_tool(  # BF-1015 S1: the read half of the records search, under the same flag
        tool_registry=tool_registry,
```
REPLACE:
```python
    _register_read_record_tool(  # BF-1015 S1: the read half of the records search, under the same flag
        tool_registry=tool_registry,
        secret_masker_fn=secret_masker_fn,
```

### R-19: `src/probos/runtime.py` (base `:3447`, inside the `init_communication(...)` call of `start()`)

`secret_masker_of` is already imported in `start()` (base `:3039`).

SEARCH:
```python
            records_store=self._records_store,  # AD-1140: commons-write tool
```
REPLACE:
```python
            records_store=self._records_store,  # AD-1140: commons-write tool
            secret_masker_fn=lambda: secret_masker_of(self),  # BF-1139 (#1754): None until finalize builds the masker
```

### R-20: `tests/test_bf1139_mask_before_cut.py` (new file)

```python
"""BF-1139 (#1754): ``read_record`` and ``recall_artifact`` mask their whole text before they cut a section of it.

The executor masks what a tool returns. When the tool had cut first, a known value across a section's edge reached the
model in two halves, and a placeholder longer than its value made the loop drop text between two stated offsets.

- T1 to T4 drive the real agentic loop with a scripted model that follows each stated offset to the end.
- T5 to T11, T15 and T17 call the real tools, most of them through a real registry, masker and executor.
- T12 is the helper, T13 a real boot, T14 and T16 the producer seam alone, T18 its check of the labels.

Every value is made up, every store is under ``tmp_path`` and nothing reaches the network.
"""

from __future__ import annotations

import ast
import inspect
import json
import re
import threading
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NamedTuple

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.llm_client import LLMResponse, MockLLMClient
from probos.cognitive.swe_harness.result_offload import DeliveryContext, prepare_result
from probos.cognitive.swe_harness.tool_call import (
    TextBlock,
    ToolCallRequest,
    ToolUseBlock,
    capture_tool_result,
    result_delivery,
)
from probos.config import AgenticLoopConfig, SystemConfig
from probos.credential_store import CredentialStore
from probos.runtime import ProbOSRuntime
from probos.security.secret_masking import (
    MASKING_FAILED_TEXT,
    EnvSecretSource,
    MaskOutcome,
    SecretMasker,
    SecretRegistry,
    secret_masker_of,
)
from probos.startup import communication as startup_communication
from probos.tools.executor import ToolExecutor, wire_secret_masked_event
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolResult, ToolType
from probos.tools.read_record_tool import PAST_END
from probos.tools.recall_artifact_tool import RecallArtifactTool
from probos.tools.registry import ToolRegistry
from tests import test_ad1240_tool_result_delivery as delivery_tests
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_ad1226_recall_artifact import _seed
from tests.test_bf949_notebook_reader_identity import _store
from tests.test_bf1015_s1_read_record import _agents, _ontology

READER = "agent-ezri"
CONTEXT = {"agent_id": READER, "thread_id": ""}
RECORD_PATH = "notebooks/Ezri/probe.md"
TOOLS = ("read_record", "recall_artifact")

TOKEN = "Zq7kP9xW2mV5rT8nL3cB6yH1dF4gJ0sA" + "uE5wQ7zK"  # 40 characters, longer than its placeholder
LABEL = "env:SERVICE_TOKEN"
PLACEHOLDER = f"<secret:{LABEL}>"
SHORT = "reviewpw"  # 8 characters, shorter than its placeholder
WIDE = chr(0x1F9ED)  # one character, four bytes in UTF-8

_HEADER = re.compile(r"\[read_record: characters (\d+) to (\d+) of (\d+) of the record at ")


# -- the harness ---------------------------------------------------------------------------------------------------


class _Page(NamedTuple):
    text: str
    start: int
    total: int
    next_offset: int | None


def _page(tool_id: str, shown: Any) -> _Page:
    """What one answer says, from a tool's output or from the message the model was sent."""
    if tool_id == "read_record":
        found = _HEADER.search(shown)
        assert found is not None, shown[:300]
        start, end, total = (int(group) for group in found.groups())
        return _Page(shown.partition("\n\n")[2], start, total, end if end < total else None)
    page = shown if isinstance(shown, dict) else ast.literal_eval(shown[shown.index("{"): shown.rindex("}") + 1])
    return _Page(page["text"], page["offset"], page["total_chars"], page["next_offset"])


def _masker(tmp_path: Path, values: dict[str, str], **options: Any) -> SecretMasker:
    return SecretMasker(
        credential_store=CredentialStore(store_path=tmp_path / "secrets.json"), registry=SecretRegistry(),
        env_source=EnvSecretSource(values), **options,
    )


def _no_values() -> tuple[tuple[str, str], ...]:
    """A source of known values that cannot be read, so every pass fails."""
    raise RuntimeError("the values cannot be read")


def _register_reader(registry: ToolRegistry, runtime: Any, store: Any) -> None:
    """The production registration. A registration that takes no lookup gets none, so that a tree without the repair
    fails on what the model is shown and not on the call."""
    register = startup_communication._register_read_record_tool
    options: dict[str, Any] = {}
    if "secret_masker_fn" in inspect.signature(register).parameters:
        options["secret_masker_fn"] = lambda: secret_masker_of(runtime)
    register(
        tool_registry=registry, enabled=True, records_store=store, registry=_agents(), ontology=_ontology(), **options,
    )


async def _source(
    tool_id: str, tmp_path: Path, text: str,
) -> tuple[dict[str, Any], dict[str, Any], Callable[[ToolRegistry, Any], None]]:
    """``text`` stored where the tool reads it: what the runtime then holds, the call's arguments, the registration."""
    if tool_id == "read_record":
        store = await _store(tmp_path)
        await store.write_notebook("Ezri", "probe", text, department="medical")
        entry = await store.read_entry(RECORD_PATH, "Ezri", "medical")
        assert entry is not None and entry["content"] == text  # premise: stored unchanged
        return {}, {"path": RECORD_PATH}, lambda registry, runtime: _register_reader(registry, runtime, store)
    seeded, content_hash = await _seed(tmp_path, text, owner=READER)
    stored = await seeded.attachment_store.read(content_hash)
    assert bytes(stored).decode("utf-8") == text  # premise: stored unchanged
    holds = {
        "attachment_store": seeded.attachment_store,
        "artifact_store": seeded.artifact_store,
        "episodic_memory": seeded.episodic_memory,
    }
    return holds, {"ref": content_hash[:12]}, lambda registry, runtime: registry.register(
        RecallArtifactTool(runtime=runtime), provider="AD-1226", tags=["recall_artifact", "artifacts"],
    )


class _FollowTheOffsets:
    """A scripted model that calls one tool and then follows each offset it is told, to the end."""

    def __init__(self, tool_id: str, args: dict[str, Any]) -> None:
        self._tool_id = tool_id
        self._args = args
        self.calls = 0
        self.pages: list[_Page] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.calls += 1
        args = dict(self._args)
        if self.calls > 1:
            shown = [message["content"] for message in request.messages if message.get("role") == "tool"]
            assert len(shown) == self.calls - 1
            page = _page(self._tool_id, shown[-1])
            self.pages.append(page)
            if page.next_offset is None:
                return LLMResponse(content="read it all", tokens_used=1, content_blocks=[TextBlock(text="read it all")])
            args["offset"] = page.next_offset
        call = ToolCallRequest(name=self._tool_id, arguments=args, id=f"call-{self.calls}")
        return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])


async def _follow(tool_id: str, tmp_path: Path, text: str, masker: SecretMasker) -> list[_Page]:
    """The pages the model was shown by a real run that reads ``text`` to its end."""
    holds, args, register = await _source(tool_id, tmp_path, text)
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        registry = ToolRegistry()
        registry.set_permission_store(permissions)
        runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
        runtime.config.agentic_loop = AgenticLoopConfig(structured_tool_messages=True, tool_result_max_chars=6000)
        if holds:
            vars(runtime).update(holds)
            runtime.config.memory = SystemConfig().memory
            runtime.config.memory.recall_outcome_refs_enabled = True
        register(registry, runtime)
        runtime.secret_masker = masker  # after the registration, as at startup
        llm = _FollowTheOffsets(tool_id, args)
        outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id=READER, instructions="Read the text as data.", task_text="Read your probe note.", runtime=runtime,
            department="medical", rank="ensign", max_iterations=8, tier="standard",
        )
    finally:
        await permissions.stop()
    assert outcome.stopped_reason == "complete", outcome
    return llm.pages


class _Case:
    """One registered tool behind a real executor, and the SECRET_MASKED payloads of its calls."""

    def __init__(self, tool_id: str, args: dict[str, Any], runtime: Any, registry: ToolRegistry) -> None:
        self.tool_id = tool_id
        self.args = args
        self.runtime = runtime
        self.tool: Any = registry.get_tool(tool_id)
        assert self.tool is not None  # premise: registered
        self.events: list[dict[str, Any]] = []
        self._executor = ToolExecutor(registry=registry, secret_masker=runtime.secret_masker)
        wire_secret_masked_event(self._executor, emit_fn=lambda _event, payload: self.events.append(payload))

    async def call(self, offset: int = 0) -> ToolResult:
        return await self._executor.invoke(
            READER, self.tool_id, {**self.args, "offset": offset},
            agent_department="medical", agent_rank="ensign", context=dict(CONTEXT),
        )

    async def call_directly(self) -> ToolResult:
        return await self.tool.invoke(dict(self.args), dict(CONTEXT))


async def _case(tool_id: str, tmp_path: Path, text: str, masker: SecretMasker | None) -> _Case:
    holds, args, register = await _source(tool_id, tmp_path, text)
    runtime = SimpleNamespace(secret_masker=None, registry=None, **holds)
    registry = ToolRegistry()
    register(registry, runtime)
    runtime.secret_masker = masker  # after the registration, as at startup
    return _Case(tool_id, args, runtime, registry)


# -- T1 to T4: the real loop ---------------------------------------------------------------------------------------


async def _assert_no_half_is_shown(tool_id: str, tmp_path: Path) -> None:
    text = "a" * 3980 + TOKEN + " and a tail of ordinary words" * 10
    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN})
    expected = masker.mask_text(text).text
    assert TOKEN not in expected  # premise: the masker knows the token

    pages = await _follow(tool_id, tmp_path, text, masker)

    joined = "".join(page.text for page in pages)
    assert len(pages) == 2
    assert TOKEN[:20] not in joined and TOKEN[20:] not in joined, "a half of the known value reached the model"
    assert joined == expected


async def test_read_record_never_shows_half_of_a_known_value(tmp_path: Path) -> None:
    """T1"""
    await _assert_no_half_is_shown("read_record", tmp_path)


async def test_recall_artifact_never_shows_half_of_a_known_value(tmp_path: Path) -> None:
    """T2"""
    await _assert_no_half_is_shown("recall_artifact", tmp_path)


async def _assert_the_pages_join(tool_id: str, tmp_path: Path) -> None:
    # The first 4,000 stored characters hold every value: masked after the cut they are 9,250, over the loop's 6,000
    # and below the 12,288 bytes at which a result is offloaded to a workspace this runtime does not have.
    text = ((SHORT + " ") * 250 + "tail-word " * 600).rstrip()
    masker = _masker(tmp_path, {"SERVICE_PASSWORD": SHORT})
    expected = masker.mask_text(text).text
    assert len(expected) > len(text) + 5_000  # premise: the placeholder is much longer than the value

    pages = await _follow(tool_id, tmp_path, text, masker)

    assert "".join(page.text for page in pages) == expected, "text between two stated offsets was lost"
    assert [page.start for page in pages] == list(range(0, len(expected), 4_000))
    assert {page.total for page in pages} == {len(expected)}


async def test_read_record_sections_join_to_the_whole_masked_text(tmp_path: Path) -> None:
    """T3"""
    await _assert_the_pages_join("read_record", tmp_path)


async def test_recall_artifact_pages_join_to_the_whole_masked_text(tmp_path: Path) -> None:
    """T4"""
    await _assert_the_pages_join("recall_artifact", tmp_path)


# -- T5 to T11: the tools ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_no_offset_shows_a_piece_of_a_known_value(tool_id: str, tmp_path: Path) -> None:
    """T5: the model chooses the offset, so it can start anywhere inside the value."""
    text = ("plain " * 20)[:100] + TOKEN + " and the end of the note"
    case = await _case(tool_id, tmp_path, text, _masker(tmp_path, {"SERVICE_TOKEN": TOKEN}))
    pieces = [TOKEN[index:index + 8] for index in range(len(TOKEN) - 7)]
    for offset in range(100, 140, 3):
        result = await case.call(offset)
        assert result.error is None
        assert not [piece for piece in pieces if piece in repr(result.output)], f"offset {offset}"


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_a_text_that_does_not_settle_is_withheld_and_audited(tool_id: str, tmp_path: Path) -> None:
    """T6: the first pass builds a second known value out of the first one's placeholder."""
    text = f"start pre{TOKEN} end"
    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN, "SERVICE_PASSWORD": f"pre{PLACEHOLDER}"})
    once = masker.mask_text(text)
    assert not once.failed and masker.mask_text(once.text).text != once.text  # premise: not settled
    case = await _case(tool_id, tmp_path, text, masker)

    result = await case.call()

    assert (result.output, result.error) == (None, MASKING_FAILED_TEXT)
    assert [(event["names"], event["failed"]) for event in case.events] == [([], True)]


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_a_failed_pass_withholds_the_text_in_the_tool_itself(tool_id: str, tmp_path: Path) -> None:
    """T7: called without the executor, whose own pass would withhold the text as well."""
    case = await _case(tool_id, tmp_path, "ordinary words", _masker(tmp_path, {}, config_values=_no_values))

    result = await case.call_directly()

    assert (result.output, result.error) == (None, MASKING_FAILED_TEXT)
    assert "ordinary words" not in repr(result)


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_the_audit_event_still_names_what_was_masked(tool_id: str, tmp_path: Path) -> None:
    """T8"""
    case = await _case(tool_id, tmp_path, f"key {TOKEN} end", _masker(tmp_path, {"SERVICE_TOKEN": TOKEN}))

    result = await case.call()

    assert result.error is None and PLACEHOLDER in repr(result.output) and TOKEN not in repr(result)
    assert [(event["names"], event["failed"]) for event in case.events] == [([LABEL], False)]


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_totals_and_the_end_refer_to_the_masked_text(tool_id: str, tmp_path: Path) -> None:
    """T9"""
    text = f"{TOKEN} is the key of the service"
    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN})
    masked = masker.mask_text(text).text
    assert len(masked) < len(text)  # premise: an offset can lie between the two lengths
    case = await _case(tool_id, tmp_path, text, masker)

    first = await case.call()
    past = await case.call(len(masked))

    assert _page(tool_id, first.output) == _Page(masked, 0, len(masked), None)
    if tool_id == "read_record":
        assert first.metadata == {"start": 0, "end": len(masked), "total": len(masked)}
        assert past.error == PAST_END.format(offset=len(masked), path=RECORD_PATH, total=len(masked))
    else:
        assert _page(tool_id, past.output) == _Page("", len(masked), len(masked), None)
    assert [(event["names"], event["failed"]) for event in case.events] == [([LABEL], False)] * 2  # one per call


@pytest.mark.parametrize("armed", [False, True], ids=["no_masker", "nothing_known"])
@pytest.mark.parametrize("tool_id", TOOLS)
async def test_a_text_without_a_known_value_is_as_before(tool_id: str, armed: bool, tmp_path: Path) -> None:
    """T10"""
    text = ("ordinary words " * 300).rstrip()
    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN}) if armed else None
    case = await _case(tool_id, tmp_path, text, masker)

    first = _page(tool_id, (await case.call()).output)
    second = _page(tool_id, (await case.call(4_000)).output)

    assert first == _Page(text[:4_000], 0, len(text), 4_000)
    assert second == _Page(text[4_000:], 4_000, len(text), None)
    assert case.events == []


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_the_masker_is_looked_up_at_each_call(tool_id: str, tmp_path: Path) -> None:
    """T11: the runtime builds its masker after the tool is registered."""
    case = await _case(tool_id, tmp_path, f"key {TOKEN} end", None)

    before = await case.call_directly()
    case.runtime.secret_masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN})
    after = await case.call_directly()

    assert TOKEN in repr(before.output)  # premise: without a masker nothing is masked
    assert TOKEN not in repr(after.output) and PLACEHOLDER in repr(after.output)


@pytest.mark.parametrize("known", [True, False], ids=["known", "plain"])
@pytest.mark.parametrize("tool_id", TOOLS)
async def test_a_section_over_the_byte_threshold_is_stored_whole(tool_id: str, known: bool, tmp_path: Path) -> None:
    """T15: a section of four-byte characters is over AD-1240's 12,288 bytes. The model then gets a pointer, and the
    file it names holds the whole section with its next offset, for a text with a known value as for one without."""
    long_value = TOKEN * 28
    text = long_value + WIDE * 4_000 if known else WIDE * 4_100
    masker = _masker(tmp_path, {"SERVICE_TOKEN": long_value})
    expected = masker.mask_text(text).text
    assert (expected != text) is known and len(expected) > 4_000  # premise: masked or not, and more than one section
    case = await _case(tool_id, tmp_path, text, masker)
    captured = capture_tool_result("call", await case.call(), 1.0, max_chars=6_000)
    owned = tmp_path / "vessel"
    owned.mkdir()
    runtime, _, context = delivery_tests._environment(owned)

    async with delivery_tests._started(runtime):
        run = delivery_tests._new_run(runtime, context)
        delivery = result_delivery(await prepare_result(captured, DeliveryContext(run, 4)))
        assert delivery is not None and delivery.status == "workspace"
        lines = Path(delivery.reference.path).read_bytes().splitlines()

    stored = "".join(json.loads(line) for line in lines)  # AD-1240 stores a text as JSON strings, one per line
    assert _page(tool_id, stored) == _Page(expected[:4_000], 0, len(expected), 4_000)


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_labels_that_only_together_make_a_known_value_pass(tool_id: str, tmp_path: Path) -> None:
    """T17: each label is checked by itself. Here ten ways to write the two labels as one text are known values too."""
    secrets = {"github": "first-made-up-value-81374629", "discord": "second-made-up-value-94617283"}
    orders = (tuple(secrets), tuple(reversed(secrets)))  # both, because a frozenset has no fixed order
    spliced = [mark.join(order) for order in orders for mark in ("\n", "", " ", ",", "\x00")]
    known = (*secrets.items(), *((f"spliced_{index}", value) for index, value in enumerate(spliced)))
    masker = _masker(tmp_path, {}, config_values=lambda: known)
    text = f"{secrets['github']} and {secrets['discord']} stand in one note"
    whole = masker.mask_text(text)
    assert not whole.failed and whole.names == frozenset(secrets)  # premise: the masker itself made both labels
    assert masker.mask_text(whole.text).text == whole.text  # premise: settled
    assert not any(masker.mask_text(label).names for label in whole.names)  # premise: no label alone holds a value
    assert all(masker.mask_text(value).names for value in spliced)  # premise: each splice is a known value
    case = await _case(tool_id, tmp_path, text, masker)

    result = await case.call()

    assert result.error is None and not [value for value in secrets.values() if value in repr(result)]
    assert "<secret:github>" in repr(result.output) and "<secret:discord>" in repr(result.output)
    assert [(event["names"], event["failed"]) for event in case.events] == [(["discord", "github"], False)]


# -- T12 to T14, T16 and T18: the helper, the wiring, the producer seam --------------------------------------------


async def test_both_passes_run_in_a_worker_thread(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T12"""
    from probos.security.secret_masking import mask_before_cut

    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN})
    original = masker.mask_text
    threads: list[int] = []

    def recording(text: str) -> MaskOutcome:
        threads.append(threading.get_ident())
        return original(text)

    monkeypatch.setattr(masker, "mask_text", recording)

    assert await mask_before_cut(masker, f"key {TOKEN}") == MaskOutcome(f"key {PLACEHOLDER}", frozenset({LABEL}), False)
    assert len(threads) == 2 and threading.get_ident() not in threads
    plain = "nothing known here"
    assert (await mask_before_cut(masker, plain)).text is plain
    assert await mask_before_cut(None, TOKEN) == MaskOutcome(TOKEN, frozenset(), False)


async def test_a_started_runtime_hands_read_record_its_own_masker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T13: a real boot. The lookup answers None while the tool is registered and the runtime's masker afterwards."""
    received: list[tuple[Any, Any]] = []
    delegate = startup_communication._register_read_record_tool

    def recording(**kwargs: Any) -> None:
        lookup = kwargs.get("secret_masker_fn")
        received.append((lookup, lookup() if callable(lookup) else "no lookup"))
        delegate(**kwargs)

    monkeypatch.setattr(startup_communication, "_register_read_record_tool", recording)
    runtime = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path / "data", llm_client=MockLLMClient())
    await runtime.start()
    try:
        [(lookup, early)] = received
        assert callable(lookup), "read_record was registered without the runtime's masker"
        assert early is None
        assert isinstance(runtime.secret_masker, SecretMasker) and lookup() is runtime.secret_masker
    finally:
        await runtime.stop()


async def _seam_answer(tmp_path: Path, fields: dict[str, Any]) -> tuple[ToolResult, list[dict[str, Any]]]:
    """What a real executor makes of a tool's ``PreMaskedResult(**fields)`` over an unmasked output, and its events."""
    from probos.security.secret_masking import PreMaskedResult

    class _Reader:
        tool_id = name = "paged_probe"
        tool_type = ToolType.DETERMINISTIC_FUNCTION
        description = "BF-1139 probe"
        input_schema: dict[str, Any] = {"type": "object", "properties": {}}
        output_schema: dict[str, Any] = {"type": "string"}

        async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
            return PreMaskedResult(output=f"key {TOKEN}", **fields)

    registry = ToolRegistry()
    registry.register(_Reader())
    executor = ToolExecutor(registry=registry, secret_masker=_masker(tmp_path, {"SERVICE_TOKEN": TOKEN}))
    events: list[dict[str, Any]] = []
    assert wire_secret_masked_event(executor, emit_fn=lambda _event, payload: events.append(payload)) is True
    return await executor.invoke(READER, "paged_probe", {}), events


async def test_the_executor_adds_the_tools_labels_to_its_own(tmp_path: Path) -> None:
    """T14"""
    result, events = await _seam_answer(tmp_path, {"masked_names": frozenset({"env:OTHER_TOKEN"})})

    assert (result.output, result.error) == (f"key {PLACEHOLDER}", None)
    assert [(event["names"], event["failed"]) for event in events] == [(["env:OTHER_TOKEN", LABEL], False)]


@pytest.mark.parametrize(
    "fields",
    [
        {"masked_names": frozenset({TOKEN})},
        {"masked_names": frozenset({"env:OTHER_TOKEN\nmore"})},
        {"masked_names": frozenset({"x" * 65})},
        {"masked_names": ["env:OTHER_TOKEN"]},
        {"masking_failed": "yes"},
    ],
    ids=["known_value", "line_end", "too_long", "not_a_set", "flag_is_no_bool"],
)
async def test_malformed_masking_fields_withhold_the_output(fields: dict[str, Any], tmp_path: Path) -> None:
    """T16: the event is stored, so it names only what the executor masked itself."""
    result, events = await _seam_answer(tmp_path, fields)

    assert (result.output, result.error) == (None, MASKING_FAILED_TEXT)
    assert [(event["names"], event["failed"]) for event in events] == [([LABEL], True)]


def test_a_label_check_that_cannot_read_the_values_gives_no_labels(tmp_path: Path) -> None:
    """T18: the values can become unreadable after the executor's own pass. None withholds the output (T16)."""
    from probos.security.secret_masking import PreMaskedResult, carried_labels

    masker = _masker(tmp_path, {}, config_values=_no_values)

    assert carried_labels(masker, PreMaskedResult(masked_names=frozenset({LABEL}))) is None
```

### R-K1: `PROGRESS.md` (base `:1`)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1139 (2026-12-26), #1754 -- a paged record or artifact is masked whole before a section is cut from it.**
- **Cause.** `read_record` and `recall_artifact` cut a section of at most 4,000 characters and the executor masked it afterwards. A known credential value across a section's edge reached the crew member's model in two halves, and a placeholder longer than its value made the loop drop text between two stated offsets.
- **Change.** Both tools mask the whole text with the vessel's masker, in a worker thread, and cut the masked text, so offsets and totals count masked characters. If a pass fails, or a second pass would still change the text, the tool withholds it. The `SECRET_MASKED` event still names what was masked.
- **Unchanged.** A text without a known value, character for character; who may read what; settings, approvals and consensus. A restart brings it in.
- **Limits.** `read_page` and `ward_room_lookup` hand their sections to an inner model without masking: a separate item on #1754.
- **Contract.** `prompts/bf-1139-two-paged-readers-mask-the-whole-text-before-they-cut-it.md`.

```

### R-K2: `DECISIONS.md` (base `:11`)

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1139 -- a tool that returns a part of a text masks the whole text first (2026-12-26, #1754)
- **The rule.** Masking works on whole values, so it runs before any cut. A tool that returns sections calls `mask_before_cut`, cuts the masked text and counts its offsets there. The executor's masking stays as the second line.
- **Settled or withheld.** A second pass must change nothing. If it would, the executor would rewrite the section after the cut, so the tool returns the masking-failed error instead.
- **The audit trail follows the masking.** The labels travel in the typed `PreMaskedResult`, and the executor adds them to `SECRET_MASKED`. They are the labels of the whole text, so a section without a placeholder can also give an event. The executor checks them first: a carried label that is not plain, or that holds a known value, withholds the output.
- **One event per seam.** The render seam keeps its own event, so a call whose rendering alone shows a known value can give two.
- **A section is counted in characters.** One over 12,288 bytes is offloaded whole to the workspace, as any other result.
- **The masker is looked up at each call**, because the runtime builds it after most tools are registered.

```

## 10. PR body paragraph

> `read_record` and `recall_artifact` now mask their whole text with the vessel's own masker before they cut a section from it. Before, the section was cut first: a known credential value across a section's edge reached the crew member's model in two halves, and a placeholder longer than its value made the loop drop text between two stated offsets. Offsets and totals now count the masked text; a text without a known value gives the same answer as before. If masking fails or does not settle, the text is withheld. The `SECRET_MASKED` audit event is kept. `read_page` and `ward_room_lookup` are a separate item. Refs #1754.

## 11. What this does not change

- `SecretMasker`, its sources, its floor, its forms and its placeholders; `mask_result`; the render seam; `RouteTextMask`.
- `read_record`'s access rule, path rules, section size and error texts; `recall_artifact`'s ownership rule and page size.
- `read_page`, `ward_room_lookup`, `oracle_query`, `read_file` and AD-1240's stored results.
- The payload of `SECRET_MASKED`, its hook and its persistence.
- `ui/`, standing orders, settings, tool descriptions and schemas, consensus and approvals.

## 12. Tracking

`PROGRESS.md` (R-K1), `DECISIONS.md` (R-K2), two generated ledger files. On #1754 after the merge: tick the item of comment 8080602892 with the PR, and add one new P3 item for the `repr` width of D7. The issue stays as it is.

## 13. Acceptance criteria

- [ ] No answer of either tool holds a part of a known value, at the first cut (T1, T2) or at a chosen offset (T5).
- [ ] The sections of a text with many values join to the whole masked text through the real loop (T3, T4).
- [ ] A failed or unsettled pass gives the masking-failed error and a `failed` event (T6, T7).
- [ ] A section over 12,288 bytes is stored whole (T15), and malformed masking fields withhold the output (T16, T18); labels that hold a known value only as one text do not (T17).
- [ ] The event names the labels (T8, T14), also past the masked end (T9); without a known value the answers are those of the base (T10).
- [ ] A started runtime hands `read_record` its own masker (T13), looked up at each call (T11).
- [ ] F0 as section 5 says; F1-A to F1-D and F2 green; each mutant red as section 6 says and both controls green.
- [ ] The two ledger files are regenerated in C2 and `--check` passes.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**License posture:** no new dependency, no copied code.

**Counts for the build script:** blocks 22 (R-1 to R-20, R-K1, R-K2): 1 new file (R-20) and 21 SEARCH/REPLACE hunks (19 product: SM 3, EX 3, RR 5, RA 2, SC 5, RT 1; 2 tracker). Paths: C0 1; C1 7 (6 product, all edited; 1 new test); C2 4 (2 trackers, 2 generated); 12 in all. New test file: 18 functions, 35 nodes. Mutants 30 (Z1 to Z30), controls 2 (M1, M2). Red before: 25 failed, 10 passed. F0: 1 file. F1: 4 groups with 12, 14, 13 and 15 files. F2: 2 files.

## 14. Verified Against Codebase (2026-12-26; `58b85d445`, read at `G:\tmp\base-1754`)

```
src/probos/security/secret_masking.py:29-30,83-98,206-213,270,448-496,540   imports, MaskOutcome, MaskedResult, secret_masker_of, RouteTextMask, mask_text, mask_result (dataclasses.replace keeps a subclass), _map_strings
src/probos/tools/protocol.py:80-87                      ToolResult: frozen dataclass; output, error, duration_ms, metadata, all with defaults
src/probos/tools/executor.py:488-489,726,772-774,999-1021,1589-1623   the two fields, the priming wait, the seam, the merge point, the event hook
src/probos/tools/read_record_tool.py:30-33,51,169-171,242-253   DD-4, import, __init__, the cut
src/probos/tools/recall_artifact_tool.py:35,93-94,157-177,268-269,290-308   import, __init__, _done, decode, _page
src/probos/startup/communication.py:28,135-166,366-391,900-906   type import, registration, init_communication, the call
src/probos/runtime.py:2839,3039,3073,3430-3451          start(), the import, the bridge's lookup, the init_communication call
src/probos/startup/finalize.py:997-1037,6237            the masker is built once, in Phase 8
src/probos/cognitive/agentic_dispatch.py:617-621,3507-3530,3693-3702   the one exact-type test, the two offers
src/probos/cognitive/swe_harness/result_offload.py:629  the 12,288-byte threshold (execution/workspace_results.py:19)
src/probos/cognitive/swe_harness/turn_diff.py:403-419   AD-1332's settled check
src/probos/tools/registry.py:213-220,324-333,371-384    get, get_tool, READ for every rank without a matrix, check_and_invoke
tests/test_bf1117_federation_ingress_masks_peer_results.py:522-546   the pattern of T13
tests/test_ad1226_recall_artifact.py:637-664            _seed; tests/test_ad1139_oracle_query_tool.py:231-256 _agentic_runtime
AD ceiling (scripts/ad_ceiling.py): AD-1435. No AD is allocated here.

v1.1, read at the candidate G:\tmp\bld-bf1139 (staged tree 185a9dda0) and at the base:
src/probos/cognitive/swe_harness/result_offload.py:612,629,635-677   the byte count, the threshold, the workspace delivery (needs two more turns and a workspace)
src/probos/execution/workspace_result_store.py:317-349               a payload is JSON strings of 42 characters, one per line
src/probos/cognitive/swe_harness/render_masking.py:12-14,71-125,194-211   one event for the render seam's two passes, "seam": "render"
src/probos/tools/executor.py:1589-1627 (candidate)                   one event for the producer seam, 16 names, the rest counted
src/probos/security/secret_masking.py:79,133-135,560-582 (candidate)  _LABEL_RE, secret_label, D9 of _patterns
src/probos/tools/read_record_tool.py:242-247; executor.py:1018-1021 (base)   the SEARCH texts of R-10 and R-6
tests/test_ad1240_tool_result_delivery.py:406,677-728,4718           _SETTINGS, _environment, _started, _new_run, the decoding of a payload
tests/test_bf1015_s1_read_record.py:617,623,694,922                  PAST_END is compared by its text, so the subclass passes

v1.3, read at the candidate G:\tmp\bld-bf1139 (staged tree c012b3358):
src/probos/security/secret_masking.py:315-327           carried_labels of v1.1: one mask_text over the joined labels
src/probos/security/secret_masking.py:169-170,216-218   _present, _log_failure: what the new check uses
src/probos/security/secret_masking.py:508-518           mask_text: _patterns, _substitute, and on an exception _log_failure; nothing else
src/probos/security/secret_masking.py:540-551,609-618   mask_result: per string, with the NUL join only as a filter; the walk stops at max_nodes
src/probos/security/secret_masking.py:139-149,558-598   secret_forms (a line shorter than the floor of 8 is no form), _values (one read of the four sources), _patterns with D9
src/probos/tools/executor.py:1019-1032                  the producer seam; carried_labels runs after a pass that did not fail
scripts/check_architecture_principles.py:158-170        private access is reported, not gated; here it stays inside one module
```

**Rest on reading only; run a plain script on the built candidate first, in this order:**

1. **T2 and T4: `recall_artifact` in the real loop.** That the run offers and calls it with `_seed`'s stores, that the message holds the dict's `repr`, and that a run with an attachment store ends with `complete`.
2. **T3 and T4 make four calls each** (starts 0, 4,000, 8,000, 12,000). The orchestrator's probe made three: no repetition rule may stop the fourth.
3. **T6's premise:** the first pass builds the second value, and `_patterns` does not refuse the pair (D9 there refuses a placeholder that holds a value; here a value holds a placeholder).
4. **Imports:** `import probos.tools.read_record_tool`, `import probos.tools.recall_artifact_tool` and `import probos.tools.oracle_query_tool` alone, each in a new process. By reading, the new edge adds only `credential_store` and `security.crew_scope`, and neither imports a tool.
5. **T13's boot** with the default configuration, as in `test_bf1117` T9.
6. **T5** reads the file 14 times; it should stay far below one second.

**New in v1.1, on the rebuilt candidate, before the campaign:**

7. **T15's bytes on both trees.** `known` on the base: about 11,750 (`read_record`) and 11,860 (`recall_artifact`), below 12,288, so no delivery. `known` on the candidate and `plain` on both trees: over 16,000 and `workspace`.
8. **D9 on the base.** Run the reviewer's `two_audit_seams` with the token at the start of the text, so that it lies in the first section: the base should give two events, `producer` and `render`. If it gives one, D9's reason falls: stop and ask.
9. **The reviewer's scripts again.** `durable_labels.py`: its assertion on the output now fails, because the output is withheld; with that line changed, both rows should hold no label and `failed`. `audit_boundary.py`: one event past the end for both tools. `audit_and_cost.py` counts one more read of the sources for each call, so its asserted 3 becomes 4 in both of its checks. Its count of `mask_text` passes stays 2: since v1.3 the label check does not call `mask_text`.

**New in v1.3, on the rebuilt candidate, before the campaign:**

10. **Round 2's `stable_labels.py`.** Two of its assertions pin the defect: `carried_labels(masker,raw) is None` (line 66) and the `repair` branch (line 84). With the first changed to `== whole.names`, and `repair` checked like the other two trees, base, round 1 and candidate should give the same text and the names `discord` and `github` for both tools.
11. **T17's premises.** Its two labels are shorter than the floor of 8 on purpose. A known value that holds a line end is also known by each of its lines, so with longer labels the masker would show them as `unnamed` and the case would not arise.

## 15. Absence Verified (2026-12-26, over `src/probos` of `58b85d445`)

| Claim | Enumerated | Holds |
|---|---|---|
| These two are the only tools that return a character section of a stored text to a crew loop before the mask | Grep `"offset": \{`, `"next_offset"`, `offset=\{`: `read_page` (inner model, D7), `agentic_dispatch.py:2038` (the parameter of a mesh tool), `read_file` (whole lines, `swe_harness/tools.py:306-310`; the masker knows each line of a value of several lines), `work_item_pull_tool.py:230-285` (whole items), and these two. `ward_room/lookup.py:537-557` (inner model, D7) | yes for tools with an offset. A tool that only shortens its answer, without an offset, was not enumerated: it can still show a part of a value at its cut |
| One place reads the labels of a producer pass | Grep `secrets_masked`: `executor.py:488`, `:1019`, `:1602`, `:1604` | yes |
| No reader of a result tests for exactly `ToolResult` on these tools | Grep `type\([a-z_]*(result\|observed)\) (is\|is not\|!=\|==) `: `agentic_dispatch.py:620` for `run_python` only; the other hits are other types | yes for that spelling |
| The runtime's masker is built once and never replaced | Grep `secret_masker = `: `finalize.py:1013`, `:1021` for the runtime; the others are a loop's or an executor's own | yes |
| Only these two tools build a `PreMaskedResult` (v1.1, candidate) | Grep `PreMaskedResult`: `read_record_tool.py:258`, `:268`, `recall_artifact_tool.py:274`, `:277`, the class and the producer seam. v1.1 adds the `PAST_END` answer | yes, so finding 4 needs a tool that no code here has |
| `RecallArtifactTool` and `ReadRecordTool` have one production construction each | Grep `RecallArtifactTool\(\|ReadRecordTool\(`: `agentic_dispatch.py:3517`, `communication.py:163` | yes |

## 16. Prior Art and Blind Spots

**Internal.** `RouteTextMask.clip` (AD-1337 S5) already masks a part before it cuts it, for one prompt; this is the same rule for a tool. AD-1332's net diff checks that a mask is settled (D2). BF-1117 gives the late lookup (D3). D11 of the #1934 contract is mask, then cut, for one new tool; its text code is not needed here (D1).

**External.** No search: the masker, its placeholders and the offsets are ProbOS's own, and the rule follows from them.

**Blind spots the item does not name.** The audit event would have fallen silent (D4). The masker does not exist yet when `read_record` is registered (D3). Masking first can still leave a text that a second pass changes (D2). The passes would have run on the event loop (D5). Considered, left for later: tools that shorten an answer without an offset (section 15, first row), as a question for #1754.

## 17. Review round 1 (2026-12-26, candidate tree `185a9dda0`): NOT READY, size findings 0

Reviewer `404584fe` (`gpt-6.1-sol`). The orchestrator reproduced findings 1 to 4.

| # | Finding | Severity, reach, regression | Decision in v1.1 | Reason |
|---|---|---|---|---|
| 1 | A masked section over 12,288 bytes is offloaded, where the base's shorter one was not | P2, ordinary, yes | Recorded limit (c), pinned by T15; property 2 restated (D8) | No text is lost and the offsets hold. The base delivers the same text without a known value in the same way; its shorter section came from the order this item repairs |
| 2 | One call gives a producer and a render event | P2, ordinary, yes | The claim was wrong; property 5 restated (D9). No code | AD-1337 has one event per seam, and the payload names the seam. The new producer event is true: the tool did mask that text |
| 3 | `read_record` past the masked end gives no event | P2, ordinary, no | Repaired as the reviewer proposed (R-10, T9, Z22) | The call masked the whole text, and `recall_artifact` already gives the event |
| 4 | Typed labels reach the stored event unchecked | P2, injected only, yes | Repaired in the producer seam, fail closed (R-3, R-6, T16, Z23 to Z28; D10) | A regression, so it is repaired although no tool here can cause it |
| 5 | The row of Z4 | P3, documentation, no | Corrected: executed T4, T9a (2) | |

**The delta of v1.1:** R-2 (docstring), R-3 (`carried_labels`), R-4, R-5, R-6, R-10, R-20, R-K2. All other blocks are those of v1.

## 18. Review round 2 (2026-12-26, candidate tree `c012b3358`): NOT READY on one finding

Reviewer `gpt-6.1-sol`. The orchestrator ran the reviewer's probe again (`G:\tmp\rev-bf1139-tmp\r2-p13-stable-labels-1d5a3e70be3948559ecdef7eb98dc661\stable_labels.py`) with the same output. The rest of round 2 passed: the six properties it checked, T15's bytes (11,731 to 16,107 and 11,855 to 16,231), the base's two events (D9), and one production caller of `carried_labels`.

| # | Finding | Severity, reach, regression | Decision in v1.3 | Reason |
|---|---|---|---|---|
| F1 | `carried_labels` masks the labels as one text joined by a line end. With the credentials `github` and `discord` and a third whose value is `discord`, a line end, `github`, both tools' correct answer is withheld and the event names nothing | P2, ordinary, yes (against the base and round 1) | Repaired: each label by itself against one read of the values (R-3, T17, T18, Z23, Z29, Z30; D10) | The property is about each label. The joined text was a shortcut of v1.1 to read the values once, and it added a text that no tool made |

**The whole class, so that a third round does not find its next member:**

| Case | v1.3 |
|---|---|
| A known value that spans labels, with any separator | Cannot match: no text is made out of two labels (T17, Z29) |
| The order of the `frozenset` | Has no effect: the tests are independent of each other |
| A label that is a part of a known value | Passes, as in the executor's own labels: it does not hold the value |
| A label that holds a known value, in any of its forms | Withheld (T16 `known_value`, Z23) |
| A very long label | Withheld by its shape before the values are read (T16 `too_long`, Z24) |
| Very many labels | All are checked, against one read; no bound that skips or withholds (D10) |
| The values cannot be read, or no placeholder is safe | Withheld, one ERROR line with the exception's type (T18, Z30) |
| The values change between the tool's pass and the check | Limit (d) |

**The delta of v1.3:** R-3 (`carried_labels`) and R-20 (T17, T18, and T7's `_no_values` moved to the module). All other blocks are those of v1.2. No shared contract changes: no public method, payload field or persisted format. Nothing needs a Captain decision.
