# AD-1329 -- a run reducer: one graph from the evidence a run already leaves

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.1, after review round 1; see "Revision 1")
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.2, after review round 2; see "Revision 2")
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.3, after review round 3; see "Revision 3")
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.4, after review round 4, text only; see "Revision 4")
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28 (v1.5, after review round 5, text only; see "Revision 5")
**Over the line bound, and kept as one slice on purpose.** 8 product files, inside the bound of about 12. The contract is well past the bound of about 700 lines; most of it is code and tests. A split does not reach 700 either: the reducer with its own tests alone is past it. It would also ship a reducer nothing calls, or ids nothing reads. v1.2 does not need the cut line either: its repairs are in the reader, one reducer line and one new store method. If you want a smaller review, cut here: slice 1 is U-1, U-2, U-N1, U-N2, U-5, U-6, T-1 and T-2 up to the route tests; slice 2 is U-3, U-4, U-4b, the route and CLI tests, and ends #1531.

**Status:** v1.5, ready for a delta review of this text only (round six). Code, tests and mutants are those of v1.3. Not run: every count marked as a reading is one.
**Issue:** #1531. **Number:** AD-1329, as the issue gives it. No new number.
**Dependencies:** AD-1151, AD-1191, AD-1203, AD-1224, BF-906 (all merged).
**Base:** current main `627fc77d7`, read at `G:\tmp\bld-main-base4`. Line numbers of v1 and v1.1 are readings of `919f5528d` (`G:\tmp\bld-main-base3`); those marked v1.2 are of the new base. The blocks go by text, and v1.1 applied to this base.
**Size:** 8 product files (2 new, 6 changed), 2 new test files, no existing test and no generated config document.

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell; save a `.py` file and run it. "Access is denied (os error 5)" before a command starts is reported as a possible Defender block, not reworded.

## Revision 1 (v1.1, 2026-12-27)

Review round 1 on candidate `5c227cdd7fe3` found nine defects; the orchestrator reproduced all nine.

| Finding | Decision | What changed | Test (T) and mutant (M) |
|---|---|---|---|
| F1 a run outside the graph claims the trace too | repaired | one ownership rule (2.4): all recorded runs are asked; the answer goes to the reducer as `RunEvidence.claims` | T-1 `claimed_outside`, T-2 `two_runs_claim`; M17 |
| F2 a named trace skipped the search | repaired | a trace at hand ends no search | T-2 `every_entry` (two traces); M18 |
| F3 run lookup dropped the work item | repaired | the items its rows name, and their parents, are read on every entry | T-2 `every_entry`, `item_nobody_holds`, `item_limit`; M22 |
| F4 silent cuts of 500 ids and 64 runs | repaired | one query without either cut; a reached bound is `limit_reached` and links nothing | T-2 `many_calls`, `many_runs`, `cut_owner_search`, `cut_trace_search`; M19, M20, M21, M25 |
| F5 an empty crew summary lost its `result` edge | repaired | the edge needs a text, also an empty one | T-1 `empty_crew_summary`; M23 |
| F6 `duration_ms` of 10**400, F7 `is_file` raises, F8 a depth of -1 or `"0"` | **not repaired here; recorded in the wave's follow-up issue** | nothing: only an injected fault reaches them, and none is a regression | none |
| F9 CLI bytes | repaired | the CLI writes the bytes to the binary stream, with no line end | T-2 `cli_prints_the_route_bytes` without `.strip()`; M24 |

Also corrected: v1's gap texts `run_without_trace` and `trace_without_run` said more than was known once a trace is refused; two texts held words your block applier refuses.

**Probe note:** `limits-05` asserts `trace_ambiguous` in the *reader's* gaps. The reducer now reports it, so that line must read `reduce_run(evidence).gaps`. The other round-1 probes keep their names and signatures.

## Revision 2 (v1.2, 2026-12-27)

Review round 2 on tree `66044ac307ed` found three defects and the orchestrator a fourth. All four are one class: `owners_known` stayed true, or its result was not reported, although a claim could have been missed.

| Finding | Decision | What changed | Test (T-2 unless given) and mutant |
|---|---|---|---|
| R2-1 a trace at hand is not counted | repaired | the candidate set is counted whole, then a trace at hand is skipped only when reading | `cut_trace_search`, now over all four entries; M26 |
| R2-2 a damaged index reads as "no other trace" | repaired in the store, not by a flag | the store lists the blobs its index does not hold (U-5, U-6), and the reader reads those too; the answer is the one a whole index gives | `index_that_lost_a_trace` (3), `store_names_the_blobs`, `cannot_be_listed` (2); M27, M32, M33 |
| R2-3 no `trace_owner_unproven` without a claimant | repaired | the reducer tests `owners_known` alone | T-1 `trace_without_a_claimant` (2), `search_without_a_claimant`; M29 |
| R2-4 an unreadable candidate is skipped | repaired | one method loads every trace; one it cannot read is `trace_unreadable` and proves no owner | `cannot_be_read` (3), `named_trace_that_is_gone`; M28, M30 |
| found while listing the cases: a trace given by its ref that is older than the run, or kept under another origin, was linked, while a run lookup did not find it | repaired | `trace_unlisted`, linked to no run | `trace_the_search_does_not_list` (2); M31 |

**F6 to F8 of round 1 stay recorded in the wave's follow-up and are not repaired here:** only an injected fault reaches them and none is a regression. The M18 count of v1.1 (4, not 2) was right: the lookup by trace ref and the seam test also start from a trace at hand. Section 5 restates it.

**The reviewer's probes as nodes:** B and C `preloaded-bound` are `cut_trace_search`; C `malformed-index` is `index_that_lost_a_trace[damaged]`; C `missing-owner-store` and L's zero-claim cut are `search_without_a_claimant`; the orchestrator's probe is `cannot_be_read[removed]` and `[not-json]`. L's other default limits stay a script. Expected on rerun: B, C and L's zero-claim cut give the same owner for every entry and name `trace_owner_unproven`, except that `malformed-index` now gives `trace_ambiguous` and no store gap, because both traces were read.

**Follow-up to file against the attachment store (not this change):** a damaged index is never rebuilt, so the blobs it lost are never swept by age or size; and the log text of `_save_index_sync` promises a rebuild that no code does.

**Design: holds.** With whole evidence the ownership rule gave the right owner in every probe of both rounds; each round-2 finding is a way for the completeness flag to say more than was read. v1.2 lists those ways once (2.4), sets the flag in three reader methods, and lets the reducer make no exception. The one choice that did not hold is narrower: the index as the list of all traces. It is replaced by the folder, which the store itself calls its source of truth. A redesign would be due if a new case appears that the table of 2.4 cannot state as "a record that exists and was not read".

## Revision 3 (v1.3, 2026-12-27)

Review round 3 on tree `52a986e1fcdb` found two defects, both P2 and both also present in v1.1; the orchestrator reproduced both. The Architect's round-three brake decision is **continue**: one repair in the reducer, one recorded limit, and round four as a review of the delta only.

| Finding | Decision | What changed | Test and mutant |
|---|---|---|---|
| R3-F1 an index entry that parses but lost its origin, or has a time that is no finite number, hides a competing trace | **recorded, not repaired; the promise is narrowed** | wording in 2.4, 2.7, 12 and 14: "damaged, missing or short" is now "unparseable, missing or short, or with entries dropped" | none |
| R3-F2 a work item whose recorded parent was deleted loses that parent silently | repaired in the reducer | new gap `parent_item_outside_graph` on the child's node | T-1 `each_gap[parent-item]`, T-2 `deleted_parent_item`; M34, M35 |
| Cost: 3.278 s for the first lookup in a heavier setup than the bar was set for | accepted | 2.5 and 6 say which probe the bar is for, and give the heavier setup as measured | none |

**Why R3-F1 is injected-only.** No code writes such an entry:

- *Writers:* only `_save_index_sync` writes the index (`filesystem_store.py:243-256`), called from `write`, `unlink` and `unlink_if_unchanged` (`:379, 457, 509`). One script reads the index (`scripts/tts_audio_inventory.py:225`).
- *Fields:* `write` always sets the origin and `time.time()` (`:364-375`). The first version of the index did too, so no old entry lacks them.
- *A torn write:* the file is replaced atomically. One that does not parse is lost whole, which v1.2 covers.

The reviewer's repair, to test origin and time for a usable form, covers the case and not the class: an origin that is valid but wrong, or a finite time that is too old, would still pass. Covering the class means to type and date every JSON blob from the folder, and each JSON blob that is no trace would then withhold links. That is too heavy for damage that nothing produces. **What would change this:** a product path that writes an index entry without a valid origin or a finite time.

**Why R3-F2 is repaired in the reducer and not in the reader.** The reader could only check the parents of items that rows name. A child without rows, looked up by its own id, would still lose its parent. The reducer sees every item, and already does the same for a run (`parent_outside_graph`).

**What changed, by block.** `run_reducer.py` is a new file of this change, so the repair is an edit inside the U-N1 code block below, not a SEARCH/REPLACE block against the base: three lines in `_crew`, one entry (two lines) in `GAP_MEANINGS`. T-1 gains one case; T-2 gains one test, two imports and an optional argument of `_write_items`. No other block differs from v1.2: U-1 to U-4b, U-N2, U-5, U-6, U-K1 and U-K2 are byte-equal. By reading, no existing assertion changes: every other test that stores a parent id also stores the parent, and `item_limit` tests with `in`.

**Probe note:** `missing_recorded_parent.py` and its `_real_evidence` twin still pass their asserts. After the deletion their printed `gaps` must now hold `parent_item_outside_graph` with the subject `delegation:item:kid`; before it, they must not. Their last printed line ("silently omits") describes v1.2. `index_completeness.py` and `consumer_artifact.py` still reproduce R3-F1, as declared.

**Follow-up record (the wave's follow-up issue, beside F6 to F8 and the index-rebuild item):**

1. R3-F1, P2, injected-only: `list_unindexed` takes any numeric `written_at` as known, and `list_by_origin` takes any origin at its word.
2. The store lists its whole folder for every read of one blob (`filesystem_store.py:400-402`), on the base too. A direct lookup by the known extensions would avoid it.

**Design: holds.** With complete listings the ownership rule gave the right owner in every probe of all three rounds. R3-F1 needs an entry that no code writes, and R3-F2 is about work-item parents, outside that rule. Any round after round four needs a new decision.

## Revision 4 (v1.4, 2026-12-27)

Review round 4 on tree `ad5e9beb1f53` found one defect, P3, in this text only; the orchestrator reproduced it. The Architect's round-four brake decision is **continue**: correct that sentence and every other one that is wrong in the same way, and hold round five as a review of this contract only.

| Finding | Decision | What changed | Test and mutant |
|---|---|---|---|
| R4-F1 section 2.7 said that a trace stored again under a more durable origin "is not searched for as a rival". It is, when a collected work item names it (`run_evidence.py:288`) | the text is corrected; the reader is right and stays | the sentences listed below | none |

**The evidence: every way the reader finds a trace (by reading).** Only `_load` (`run_evidence.py:181-195`) reads one, called at `:199`, `:243` and `:294`.

| # | Way | Bound | Finds a trace whose bytes are also stored as `chat_attachment` or `agent_artifact`? |
|---|---|---|---|
| a | `list_by_origin("crew_trace")`, `:279` | the window, by the index's time | no, whichever write came first (`filesystem_store.py:128-136, 370-375`) |
| b | `list_unindexed`, `:278` | the window, by the file's time | not while its index entry has a numeric time; yes once that entry is lost |
| c | a collected work item names it, `:288` | none: any origin, any age | yes, as a full candidate: it can be linked and it can compete |
| d | the lookup gives its ref, `:199` | none | it is read, but this alone makes it no candidate. If it claims a collected run, it is `trace_unlisted` and nothing is linked (`:295-298`) |
| e | read at the start of a work item lookup, `:242-243` | none | yes, and it is always in c too, because no collected item is dropped again |

- **The window** starts 1 second before the *earliest* last row among the collected runs that recorded a call id (`:276`), not at each run's own last row.
- **The bound of 200** counts a, b and c together (`:289-292`).
- **Nothing is searched** when no collected run has a call id (`:265`), when there is no store (`:267`), or when a listing fails (`:280`). The last two are case 1 of 2.4.

**Corrected sentences.** The first column is the line in v1.3, the second the line here.

| v1.3 | v1.4 | Where | What was wrong |
|---|---|---|---|
| 104 | 162 | 2.1, attachment store | left out the traces found by c and d |
| 168 | 226 | 2.4, point 2 | the window was loose; and "a trace at hand is counted" is true of a candidate only |
| 173 | 231 | 2.4, when the search is whole | "every claim that the stores still record was seen" is false for a re-stored trace that nothing names |
| 180 | 238 | 2.4, case 4 | left out the exception for a named trace |
| 189 | 247 | 2.4, damaged index | "nothing is missed" contradicted 2.7 (a blob with an old file time) |
| 190 | 248 | 2.4, time window | left out the exception for a named trace |
| 192 | 250 | 2.4, row, run and level limits | "a cut collection hides no claim" is true of runs, not of a trace that only a name finds. Found while writing v1.4 |
| 193 | 251 | 2.4, `workforce.db` | "the two listings find every blob that exists" is false |
| 205 | 263 | 2.4, the same answer | "three differences": there is a fourth |
| 242 | 300 | 2.7, an older trace | used the run's own last row, not the window |
| 246 | 304 | 2.7, a re-stored trace | R4-F1 |
| 248 | 306 | 2.7, an unindexed blob | left out the exception for a named trace |
| 2877 | 2937 | 12, same nodes, edges and gaps | stated no exception |
| 2878 | 2938 | 12, a competing claim | stated no bound |
| 2879 | 2939 | 12, damaged index | stated no exception |
| 2890 | 2950 | 13, pull request paragraph | "every other claim on it could be checked" |
| 2906 | 2966 | 14 | the brief of round four, now of round five |
| 2909 | 2969 | 14, property 2 | as 2877 |
| 2918 | 2978 | 14, property 11 | as 2879 |
| 2919 | 2979 | 14, property 12 | "three differences" |

**Two limits newly declared, as the last two lines of 2.7 (312 and 313).** (1) A trace that only an unread work item names is not searched, and `owners_known` stays as it is. (2) A session lookup can withhold a link that the lookup of a child's run makes. Properties 14 and 15 of section 14 cover them.

**What does not change.** No public signature, return shape, event key, setting or stored field; no test and no mutant. Sections 3 to 11 are byte-equal to v1.3, so every code block, count and result stands. For a blob, "no trace" has the sense that 2.4 defines under "What counts as a trace".

**Left alone, by decision.** The docstring of `_find_traces` says "the same answer", which 2.4 defines. The "Whose trace" entry for `DECISIONS.md` states the ownership rule, not how far the search reaches.

**Read only, not run:** all of v1.4. Read on 2026-12-27 in `G:\tmp\bld-ad1329d`: `run_evidence.py` whole, `run_reducer.py:94-343, 488-519`, `filesystem_store.py:121-557`, `load_trace` in `trace_analysis.py:598-623`. The orchestrator's rerun executed the named and the unnamed re-stored rival.

**Design: holds.** The reader builds its candidate set in one place and errs towards withholding a link. What would make the design suspect: an executed case of a wrong link that 2.7 does not declare.

## Revision 5 (v1.5, 2026-12-28)

Review round 5 on tree `34e67f33db9c` found one defect, P3, in the text of v1.4 only; the orchestrator reproduced it. The Architect's round-five brake decision is **continue**: contract text only, written from probes that were executed first. Line numbers in Revision 4 are those of v1.4.

| Finding | Decision | What changed | Test and mutant |
|---|---|---|---|
| R5-F1 section 2.4 said that a JSON list that is no trace claims nothing. A list of `id` and `title` records with the run's call id does claim the run (`trace_analysis.py:598-623`, `run_reducer.py:213-221, 315-327`) | the text is corrected; the code stays | 2.4 defines what counts as a trace; 2.7 says what such a list does after an index loss | none |
| The same rule, found by the Architect: such a list can be the only claim, and it counts toward the bound of 200 | declared | the same line of 2.7 | none |

**The probes,** run by the orchestrator on the unchanged tree. P1 is the reviewer's `nontrace_array_claim.py` (its result is in the round-five report, `review-f-r5.report.md`). P2a to P6 are `probes_p2_p6.py`, with the output `probes-f-r5.out.txt`. "Lost" means that the index file was renamed away. Each foreign blob was stored as `chat_attachment`, with its file time inside the window.

| Probe | Evidence | Index intact | Index lost |
|---|---|---|---|
| P1 | own trace; a list with the run's call id | own trace linked | both `trace_ambiguous`, nothing linked, `owners_known` true |
| P2a | the same list; no own trace | `run_without_trace` | the list is the run's trace: no `run_without_trace`; `trace_entry_unreadable`, `result_not_recorded`, 0 items |
| P2b | a re-indented copy of a real trace; no own trace | `run_without_trace` | the copy is the run's trace: 2 items, no `trace_entry_unreadable` |
| P3 | own trace with c1 and c2; a list with c1 only | 4 items | 4 items; the list is not kept |
| P4 | own trace; 200 lists without the id | 2 items | `limit_reached`, `trace_owner_unproven`, `run_without_trace`, 0 items, `owners_known` false. The own trace is in `traces_read`: it was read and its link withheld |
| P5 | own trace; one JSON object | 2 items | `trace_unreadable`, `trace_owner_unproven`, `run_without_trace`, 0 items, `owners_known` false |
| P6 | a run with c1 and c2, the rows of c1 deleted; a trace with c2 only | 2 items | not run |

**Changed sentences.**

| v1.4 | v1.5 | Where | Shown by |
|---|---|---|---|
| 136 | 137 | Revision 4, "no trace" | no behaviour: points to the definition |
| none | 271 | 2.4, what counts as a trace | P1, P2a, P3 (a list); P5 (no list) |
| 247 | 295 | 2.4, damaged index, second sentence | P5 (no list); P1, P2a, P4 (a list) |
| 256 | 304 | 2.4, option A: "apart from the limits of 2.7" added | P1, P4, P5: the answer can be a withheld one |
| 280 | 328 | 2.4, CLI folder: the sentence that equal ids exclude a false link is cut, and a function name that your block applier refuses | P2a: a list with equal ids is linked and is not the run's own trace |
| 301 | 349 | 2.7, what claims nothing | third sentence: P6. Second sentence: **read only** in v1.5 (`run_evidence.py:264-266`, `run_reducer.py:221`), kept as a declared reading |
| 302 | 350 | 2.7, a lost index | P1 to P5 |
| 2966 | 3014 | 14, the brief of round six | no behaviour |
| 2979 | 3027 | 14, property 12 | P1, P2a, P2b, P3 |

**Why the only-claim case is declared, although 2.4 rejects option D.** Option D would have declared a rival that was never read. Here every candidate is read, and the ids are equal.

**Follow-up record (the wave's follow-up issue, beside R3-F1 and the index-rebuild item):** after an index loss, a foreign JSON list with a run's call ids can withhold the link (P1) or be linked as its trace (P2a, P2b). Attach the outputs of P1, P2a and P2b.

**What does not change.** Nothing in code, tests, mutants, trackers, signatures, return shapes, event keys, settings or stored fields. Sections 3 to 11 are byte-equal to v1.4. The two promises on a damaged index in 12 and 14 stay as they were: 2.7 now states the limits they point to.

**Not checked:** whether any product code stores a list with provider call ids under another origin. One that does so routinely would change this decision.

**Design: holds.** P1 to P3 and P6 follow one rule of the code: a JSON list that holds every recorded call id of a run claims it. P4 and P5 follow point 4 of 2.4.

## 1. Problem, and the rulings kept

After a run, "which call failed, what did the child do, what did the model see?" is answered by hand from three places: tool rows in `events.db`, trace blobs in the attachment store, and work items in `workforce.db`. Nothing joins them.

| `queue13` ruling | Census | Kept |
|---|---|---|
| Pure, deterministic, read-only reducer; one route, one CLI command; no store; no screen | nothing speaks against it | yes |
| Run ids are recorded only with `event_correlation_enabled` | **wrong for durable tool rows.** Every row of a loop run has `run_id` and `iteration` (`agentic_loop.py:1609-1615`, `executor.py:1075-1076`). It holds for the live loop events only | corrected: a tool call's model request is known by run and iteration |
| No new write unless the census proves a link impossible to read | **proved for two links** (2.2) | up to three optional keys on existing rows |
| Report unrecorded model input; store no prompt | three kinds of input are never recorded (2.3) | yes, as gaps |

## 2. Decisions

### 2.1 (a) What is read

| Store | Reader | Ids it carries | Links to |
|---|---|---|---|
| `events.db`, category `tool`: `tool_started`, `tool_invoked`, `tool_record_budget_exhausted` | new SQL over a `mode=ro` connection | `run_id`, `iteration`, `invocation_id`, `agent_id`, `tool_id`, `thread_id`, `work_item_id` | a work item by `work_item_id`; start to end by `invocation_id` |
| attachment store: origin `crew_trace`, JSON blobs the index does not hold, and any blob that a collected work item or the lookup names | `load_trace`, `list_by_origin`, `list_unindexed` (new) | provider call `id`; the blob's hash is its ref. No run id, no iteration | nothing, before this change |
| `workforce.db` `work_items` | new SQL over a `mode=ro` connection | `id`, `parent_id`, `metadata.crew_execution` (14 keys, with `tool_trace_ref`) | a crew child to its session, its trace and its runs |

**Named and not read.** Cognitive journal: hashes and a correlation id, no run id. Delegation evidence frame (AD-1191): shown to the parent's model, not stored. Promoted-turn outbox: run and trace of a promoted turn, which the new link already joins. Elastic attempts (AD-1286): no production writer; #1335 adds them when it writes them.

### 2.2 The two links that nothing recorded

1. **A trace entry and its tool row.** The entry has the provider's call id, the row has the invocation id. No record has both.
2. **A delegated run and the call that started it.** The child's rows have its own run id. The thread is shared by every run in it.

Both are written as keys of the row's `data`, absent when unknown: `tool_call_id`, and for a delegated run `parent_run_id` with `parent_tool_call_id`. Row columns, events and sinks do not change.

**How they travel.** A `ContextVar` scope around the loop's one executor call, like `tool_recording_scope`. Not through the invocation context: the AD-1152 golden pins that dict, and the AD-1190/1191 tests pin the delegate's `extra_context`. Two guards keep a stale scope from naming a false parent: the row's run id must equal the scope's, and an outer scope is a parent only when the loop runs at a delegation depth of 1 or more.

Strict-effect rows and traces keep their own fields and gain nothing.

### 2.3 (b) The graph

One JSON object: `schema_version` (1), `run`, `nodes`, `edges`, `gaps`, `gap_meanings`.

| Node | Id | From |
|---|---|---|
| `InferenceCall` | `inference:<run>:<iteration>` | the iteration its tool rows name |
| `ToolCall` | `tool:<run>:<invocation id>`, or `tool:<trace ref>:<index>` with no row | row pair, trace entry, or both |
| `ConversationItem` | `item:<trace ref>:<index>:call` or `:output` | the trace entry only |
| `Delegation` | `delegation:<the tool call's id>`, or `delegation:item:<work item id>` | a `delegate_task` call, or a crew work item |
| `Compaction` | declared, never produced | nothing records one: gap `compaction_unrecorded` |

Every node has `raw`, a list of `events.db/events/<row>`, `crew_trace/<ref>/<index>` or `workforce.db/work_items/<id>`. Ids come from stored ids, so they are the same in every replay.

| Edge | From, to | When |
|---|---|---|
| `spawn` | tool call to delegation; session to crew child | always |
| `task` | delegation to the child's first recorded inference | the child's rows name this call, or this work item |
| `result` | delegation to the output item the parent's model read; crew child to session | the outcome is recorded; for a crew child, its record has a text `output_summary`, also an empty one. An absent or malformed summary gives no edge |
| `close` | delegation to its tool call; crew child to session | an end is recorded |
| `retry` | failed call to the next call of the same tool with byte-equal arguments in a later iteration | same run; between delegations for `delegate_task` |

`retry` is a definition, not a guess: other wording is a new call. A child's failure counts as failed when the recorded `stopped_reason` is not `complete`.

**`ConversationItem` rule.** Only two sources: the name and arguments the model sent, and the `output` the trace kept as the model received it. Never from a tool row, a `delivery` record, `source_chars`, a crew `output_summary`, or a child's output in the parent's run. An item has a sha256, a character count and its raw reference, not a second copy of the text; `GET /api/traces/{ref}` serves the text.

**Determinism.** Nodes, edges and gaps are sorted; keys are sorted; compact separators; ASCII; no clock, no randomness, no logging in the reducer.

**Gaps** are `{code, subject}`, each code explained once in `gap_meanings`. Three stand for every run, because no record of them exists: `model_input_unrecorded` (the issue's "unrecorded model-visible input"), `final_inference_unrecorded`, `compaction_unrecorded`.

### 2.4 (c) Where the code lives

| File | What | Direct methods |
|---|---|---|
| `cognitive/run_reducer.py` (new) | evidence types, `reduce_run`, `RunGraph`; standard library only | `RunGraph` 2, `_Graph` 4, `_Call` 1 |
| `cognitive/run_evidence.py` (new) | `RunEvidenceReader`, `reduce_stored_run` | 12 |
| `tools/executor.py` | the scope and three keys, as module functions | `ToolExecutor` unchanged |
| `cognitive/swe_harness/agentic_loop.py` | enters the scope | `AgenticLoop` gains no method |
| `routers/traces.py` | `GET /api/traces/runs/{run}` | none |
| `__main__.py` | `probos trace reduce RUN [--data-dir DIR] [--config PATH]` | none |
| `attachments/filesystem_store.py` | `list_unindexed(mime)`, read-only | one more. The class is a known debt on `methods`; it stays below 500 lines, so its baseline row does not change |
| `attachments/store.py` | the same method in the protocol, as `unlink_if_unchanged` was added | protocol |

**`RUN`** is a run id, a trace ref (64 hex) or a work item or CrewSession id.

**The ownership rule (one rule, every entry).** A run *claims* a trace when the trace holds every call id the run recorded. A trace belongs to a run only when that run is its one claimant and the trace is the one trace the run claims.

**What counts as a trace.** Any blob that decodes to a JSON list. Its entries are not checked for the fields of a tool trace; for ownership only their `id` values count. A blob that "is no trace" is one that does not decode to a JSON list.

1. **Runs asked.** Every run in `events.db` that names any call id of the traces at hand, also a run outside this graph. One query returns each such run with all its recorded ids. No id and no run is dropped before the comparison.
2. **Traces asked: the candidates.** Three kinds. (a) Every blob the index calls `crew_trace`, by the index's time, and (b) every JSON blob the index does not hold (or holds without a numeric time), by the file's time, each only inside the window: it starts 1 second before the earliest last row of the collected runs that recorded a call id. (c) Every trace a collected work item names, whatever its origin or age. The set does not depend on what is already at hand. A candidate at hand is counted, and not read twice.
3. **A competing claim** is a second claimant of the trace, or a second trace the run claims. Then nothing is linked: `trace_ambiguous`.
4. **An incomplete search proves no owner.** When `owners_known` is false, *every* trace of the graph gets `trace_owner_unproven` and is linked to no run, whether a claimant was found or not. The gap beside it says why.
5. The reader collects; the reducer decides, in `_link_traces` only.

**When the search is whole (one list).** `owners_known` is true only when every claim that points 1 and 2 ask for was seen. What they do not ask for, or cannot read in a row, is declared in 2.7. An index entry that parses is taken at its word (2.7). The reader starts with true and sets false in these six cases and in no other:

| # | Case | Gap that says why | Set in |
|---|---|---|---|
| 1 | there is no attachment store, or one of its two listings raised (a store without `list_unindexed` too) | `store_unavailable`, `attachments` | `_find_traces` |
| 2 | there are more candidates than `MAX_TRACES` | `limit_reached`, `attachments` | `_find_traces` |
| 3 | a candidate, or the trace the lookup names, is missing, unreadable, not JSON or not a list | `trace_unreadable`, `crew_trace/<ref>` | `_load` |
| 4 | the trace given by its ref claims a collected run and is no candidate: no collected work item names it, and it is older than the window or its bytes are kept under another origin | `trace_unlisted`, `crew_trace/<ref>` | `_find_traces` |
| 5 | the claims query has more than 5,000 pairs | `limit_reached`, `trace owners` | `_claims` |
| 6 | `events.db` is missing or unreadable | `store_unavailable`, `events.db` | `_claims` |

`trace_unreadable` is the right code for case 3: the fact is the same for a named trace and for a candidate, and the subject says which blob. Its meaning now covers a blob that is no trace.

Checked, and no case of its own:

- **A stale index entry** (blob gone): case 3.
- **An index that is unparseable, missing or short, or with entries dropped:** the folder lists what the index lost, so a lost `crew_trace` entry hides no trace, except as 2.7 says for a blob with an old file time. A blob in the window that then is not a JSON list is case 3. A JSON list is a candidate like any other, also when its entries lack the fields of a tool trace: 2.7 says what follows.
- **The time window:** a run's own trace is written after its last row, so a blob older than the window is no candidate unless a collected work item names it. One that is no candidate, is given by its ref and still claims a collected run is case 4.
- **No collected run recorded a call id:** no run of the graph can own a trace, so no trace is searched.
- **The row, run and level limits:** the claims query reads all rows under its own bound, so a cut collection hides no run that claims a trace at hand. What only a cut row carries, a work item or a run's call id, starts no search for a trace: a `limit_reached` gap says that rows were cut, and the rest is the limit of 2.7.
- **`workforce.db` unavailable, or cut at 200 items:** the names in the items not read are lost, and with them any trace that only (c) finds. The gap on `workforce.db` says so, and the rest is the limit of 2.7. This does not set the flag to false, because otherwise a data folder without this store would link no run whose rows name a work item.
- **A tool row that is not valid JSON:** the claims query cannot read it. Both hooks write bounded texts, numbers and a digest through `json.dumps`, so none is written; declared in 2.7.

| Option for a damaged index, ranked | Verdict |
|---|---|
| **A. The store lists the blobs its index does not hold; the reader reads them** | chosen. Right answer instead of a withheld one, apart from the limits of 2.7; holds for every later instance; read-only; no state. One scan of the folder more |
| B. A property `index_degraded` on the instance | rejected: it forgets. The damaged instance's next write saves its short index as a valid file (`filesystem_store.py:364, 379`), so every later instance, and each CLI call is one, would call the short index whole. It also misses a deleted index (`:216`) and dropped entries (`:230`) |
| C. `list_by_origin` raises on a damaged index | rejected: changes the reaper and `GET /api/traces`, and forgets in the same way |
| D. Declare the limit | rejected: a guessed link is what this rule forbids, and an ordinary fault reaches it |

The method is in the protocol because the reader depends on it. The protocol is not checked at run time, so no fake and no other implementation breaks; a store that lacks it is case 1 and links nothing. **`GET /api/traces` and the reaper stay as they are:** they read the same index, but a short one only makes the first list fewer rows and the second delete less. Neither concludes ownership.

**What "the same answer for every entry" means.** The same owner and the same reasons for the same work. Four differences remain: a lookup by trace ref whose owner is not proven by the claims query shows no run at all; a trace beyond the bound is shown only by a lookup that names it; `owners_known` is one flag for the graph, so one unreadable trace withholds the links of a whole session, while a lookup of a sibling's run may still link; and the candidates come from the runs and work items the entry collects, so an entry that collects more can have an earlier window and more names, and can find a rival that a narrower one does not.

| Option, ranked | Verdict |
|---|---|
| **A. One query for all claimants; the reducer decides** | chosen. Exact below its bound; one place; one query more; nothing is written; easy to undo |
| B. Batches of 500 ids, then the full rows of each candidate run | correct, but reads up to all rows of runs outside the graph, and needs its own run limit |
| C. Link from a cut search and report the limit | rejected: an edge that a gap calls unproven is a guess |
| D. Write the run id into the trace blob | exact, but changes bytes and hashes that goldens pin; the issue keeps records as they are |

*What point 4 costs:* a run with more than 200 later traces is not linked, and while the index has an entry whose blob is gone, runs older than that entry are not linked either. On the vessel the index held 262 JSON entries (249 `crew_trace`) and the folder 262 JSON blobs, so by count neither a stale entry nor an unindexed blob exists there now (counted 2026-12-27, v1.2; the names were not compared). The v1.1 reading: The vessel's index held more than 200 and at most 350 `crew_trace` entries in all (read 2026-12-27), and tool rows are pruned after 7 days by default. If the daily count grows past that, raise `MAX_TRACES`; do not weaken the rule.

**Work items.** On every entry the reader takes the work items the collected rows name, and the recorded parent of each, inside the bound of 200. It does not read the parent's other children or the child's other runs. So a run lookup shows the crew child and its session with `spawn`, `task`, `result` and `close`, the same edges a session lookup gives. `result` and `close` state what the child's record says, not what this one run did. A named item that `workforce.db` does not hold is the gap `work_item_unrecorded`.

**A recorded parent that is not in the graph** is the gap `parent_item_outside_graph` on the child's node (v1.3). The usual cause is a deleted session: `delete_work_item` removes the row and leaves the children's `parent_id`. The child then keeps its node and its `task` edge, has no edge to the parent, and no parent node is invented. The child's raw reference leads to the recorded parent id. The reducer sets the gap, so it holds for every entry and every cause.

**Answers.** Route: 200 with the graph; 404 with the graph when nothing was found (one gap says so); 400 bad id; 401/403 as the consulted route; 500 without detail. CLI: 0, 1, 2 in the same order, the graph on stdout. Both give the same bytes: the CLI writes them to `sys.stdout.buffer`, with no line end, because text mode translates line ends on Windows. The route keeps the consulted route's rule: authorization before storage, `Cache-Control: no-store`.

**CLI attachment folder.** With `--data-dir`, `<dir>/attachments` when it exists; otherwise the folder the vessel uses, because the vessel ignores `--data-dir` for attachments.

### 2.5 (e) Cost and failure

At most 5,000 rows, 64 runs, 8 delegation levels, 200 traces searched and 200 work items; each limit reached is a `limit_reached` gap. The owner query has the same bound of 5,000, counted in pairs of run and call id. The row query reads the `tool` category (100,000 rows at most by retention) twice per level: 17 queries and about 1 second at 8 levels, measured on v1. v1.1 adds one owner query over the same rows when a trace is at hand (two for a trace ref) and at most two queries of `workforce.db` when a row names an item. v1.2 adds one listing of the attachment folder, under the store's lock and on its own thread, beside the up to 200 lookups that each list it already. Measured on v1.2 with 100,000 tool rows and 8 levels: the original probe with a stored trace took 1.20 and 1.22 seconds, and **the bar of 3 seconds is for that probe**. The round-3 reviewer's heavier setup (200 candidate traces, 5,000 other files) took 3.278 seconds at the first lookup and 2.185 to 2.663 after it, against 2.023 to 2.535 on v1.1. It is stated as measured and has no bar. The new listing is 11 to 13 ms of it; the named cause is the base store, which lists the whole folder for each blob it reads (follow-up). v1.3 adds one comparison per work item. The reduction is a sort plus one pass and runs in a worker thread. A missing file, table, blob or key is a gap, never an exception (F6 and F7 of round 1 are the known exceptions, both injected-only and recorded). Only an id in a bad form is refused.

### 2.6 Rejected as heavier than the issue needs

- A run table or index: a new store; the ids fit on the rows.
- A run id inside the trace blob: changes its bytes and hash, which goldens pin.
- A new event for a delegated child: the row keys carry the same fact.
- Storing prompts: ruled out by the issue's comment.

### 2.7 Declared

- Runs from before this change have no `tool_call_id`: they reduce to tool calls and gaps (`run_without_trace`).
- A run that called no tool leaves no row, so it is not found by run id.
- Several runs of one crew child may be work, repair or verification; no record says which: gap `run_role_unrecorded`, no `retry` edge.
- A run lookup names a crew child without its other runs, so it does not say that they exist.
- Where a provider uses the same call ids again, equal claims are ambiguous and stay unlinked.
- A trace older than the window (2.4) is not linked when it is given by its ref, unless a collected work item names it. A clock set back between the two writes has the same effect.
- A trace that was deleted together with its index entry, and that no work item names, claims nothing. Neither does a run of which no row with a call id is left or was ever written. A run that lost only some of its rows claims with the ids that are left.
- After an index was lost, every JSON blob in the window is a candidate, an uploaded file too, and counts toward the bound of 200. Past the bound nothing is linked: the gaps are `limit_reached` and, for a run whose own trace was read, `trace_owner_unproven` and `run_without_trace`. One blob that is not a JSON list has the same effect, with `trace_unreadable` in place of `limit_reached`. A JSON list that holds every recorded call id of a run claims that run; one that holds only some of them does not. Beside the run's own trace, both are `trace_ambiguous` and nothing is linked. As the only claim, the list is linked as the run's trace, where an intact index gives `run_without_trace`: a copy of a real trace gives its items, and a list of records with only an `id` and a title gives no item.
- An index entry that parses is taken at its word. One whose origin or time was edited by hand can hide a competing trace; nothing in the product writes such an entry (R3-F1).
- A trace whose exact bytes are also stored under a more durable origin (`chat_attachment` or `agent_artifact`, before or after) is found by neither listing, not as the run's own trace and not as a rival. A collected work item that names it makes it a candidate like any other. Given by its ref, it is read; if it claims a collected run and no collected work item names it, it is `trace_unlisted` and nothing is linked. If the index loses its entry, it is an unindexed blob.
- A work item without tool rows, looked up by its own id, does not get its parent read, and the parent of a parent is never read. `parent_item_outside_graph` then says that the parent is not in the graph, not that it is gone.
- An unindexed blob is dated by its file. One first written before the window, written again inside it, and then lost from the index is no candidate unless a collected work item names it.
- The CLI reads the index when it starts. A JSON blob that the running vessel writes in the moment after is read as an unindexed one; half written, it withholds the links once. The route uses the vessel's own store and lock, so it has no such moment.
- An index whose bytes are not UTF-8 makes the store's constructor raise, as on the base. No graph is made.
- A tool row that is not valid JSON would hide its claim. Nothing in the product writes one.
- The CLI's output ends without a line end, so a terminal prompt follows it directly.
- Opening a WAL database read-only may create its `-wal`/`-shm` files (BF-906); contents do not change.
- When `workforce.db` is unavailable, or its work items are cut at 200, a trace that only an unread work item names is not searched, neither as a run's own trace nor as a rival. A run whose own trace is found another way is still linked when no other rival is found and the search is otherwise whole. The reader of the graph sees `store_unavailable` or `limit_reached` on `workforce.db` beside that link; nothing names the trace that was not searched. `owners_known` stays as it is. The same holds for what only a cut row carries, a work item or a run's call id: the gap is then `limit_reached` on `events.db`, `runs` or `delegation levels`.
- A session lookup can collect more runs and work items than the lookup of one child's run, so its window can start earlier and it can have more names. It can then find a rival that the child's lookup does not, and withhold a link that the child's lookup makes. The reader of the graph sees `trace_ambiguous` and the missing link in the session's graph, and no sign of the rival in the child's. `owners_known` stays as it is in both: each search was whole for what it collected.

## 3. Operation order and commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `prompts: the contract of AD-1329` |
| F0 | T-1, T-2 only, on C0 (section 4) |
| C1 | U-1 to U-6 (with U-4b), U-N1, U-N2, T-1, T-2. Subject: `traces: reduce a run's stored evidence to one graph (AD-1329)`. Body ends `Refs #1531.` |
| C2 | U-K1, U-K2, the ledger pair by its generator. Subject: `trackers: AD-1329` |

**May not:** change the trace blob, the invocation context, `extra_context` or `DelegateTaskTool`; add an event type, a config field or a table.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; an existing test that needs a change; a new row in the architecture baseline.

## 4. Tests

| Id | File | Nodes | On C0 |
|---|---|---|---|
| T-1 | `tests/test_ad1329_run_reducer.py` (new) | 39 | 1 collection error (`probos.cognitive.run_reducer` does not exist) |
| T-2 | `tests/test_ad1329_run_evidence.py` (new) | 43 | 1 collection error (`probos.cognitive.run_evidence` does not exist) |

New in v1.3, two nodes (80 to 82): the case `parent-item` of T-1 `each_gap`, which is parametrized, so the case is a node of its own (38 to 39); and T-2 `test_a_deleted_parent_item_is_a_gap_on_every_entry` (42 to 43). The second writes the producer's own execution record of 14 keys, deletes the session through the real `WorkItemStore.delete_work_item`, and compares four entries. On the v1.2 code both are red.

On C0 every node is red as a collection error (unchanged by v1.2), so the mutants of section 5 are what shows that each repair has a test. New in v1.2: T-1 `trace_without_a_claimant` (2); T-2 `search_without_a_claimant`, `cannot_be_read` (3), `named_trace_that_is_gone`, `index_that_lost_a_trace` (3), `trace_the_search_does_not_list` (2), `cannot_be_listed` (2), `store_names_the_blobs`. Changed: `cut_trace_search` compares all four entries. Every damage is a real file changed under the real store. Where the entries can agree, the test compares the nodes, edges and gaps of a run id, a trace ref, the session and the child. New in v1.1: T-1 `claimed_outside` (3), `empty_crew_summary` (3); T-2 `two_runs_claim`, `every_entry` (2), `many_calls`, `many_runs`, `cut_owner_search`, `cut_trace_search`, `item_nobody_holds`, `item_limit`. Changed: the CLI bytes test.

Readings, not runs. On C1 all pass. T-2 loads its fixture from T-1. The traces in both come from the product's own `build_tool_trace_payload`; the seam test runs a real parent, `delegate_task` and child against a real `EventLog` and attachment store, with a scripted model.

| Acceptance line | Tests |
|---|---|
| 1 nodes, edges, raw | T-1 `exact_nodes`, `exact_edges`, `raw_reference`; T-2 `real_parent_and_child` |
| 2 model-visible only | T-1 `runtime_only_output` (2), `crew_summary` |
| 3 byte-identical | T-1 `same_bytes`; T-2 `reader_gives_the_fixture_graph`, `cli_prints_the_route_bytes` |
| 4 gaps | T-1 `each_gap` (10), `malformed` (6), `claimed_outside` (3); T-2 `missing_stores`, `limit`, `two_runs_claim`, `cut_owner_search`, `cut_trace_search`, `deleted_parent_item`, and the v1.2 nodes |
| 5 read-only | T-2 `no_stored_byte_changes`, `refuses_a_write` |
| 6 principles | the architecture check |

## 5. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1329_run_reducer.py tests/test_ad1329_run_evidence.py -q -n 0`. `\n` is a line break. Paths under `src/probos/`. Counts are readings: 0 red comes back to the Architect, another count above 0 is reported and is no stop.

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| M1 | `cognitive/run_reducer.py` | `if "delivery" in entry or (not output and entry.get("output_truncated") is True):` | `if False:` | 1 | runtime-only, `delivered` |
| M2 | `cognitive/run_reducer.py` | `if earlier is None or not earlier.failed:` | `if earlier is None:` | 1 | repeat of a call that worked |
| M3 | `cognitive/run_reducer.py` | `for node_id in sorted(self.nodes)` | `for node_id in self.nodes` | 1 | same bytes |
| M4 | `cognitive/run_reducer.py` | `if known and known <= ids` | `if known and known & ids` | 3 | gap `partial-trace`; `claimed_outside`, partial; `many_runs` |
| M5 | `cognitive/run_reducer.py` | `if len(matches) == 1 and counts[call_id] == 1:` | `if matches:` | 1 | gap `ambiguous` |
| M6 | `cognitive/run_reducer.py` | `call.iteration <= earlier.iteration` | `call.iteration < earlier.iteration` | 1 | two equal calls in one iteration |
| M7 | `cognitive/run_reducer.py` | `return self.outcome not in (None, "complete")` | `return False` | 2 | edges; seam |
| M8 | `tools/executor.py` | `outer if delegated else None` | `outer` | 1 | an outer scope is no parent |
| M9 | `tools/executor.py` | `if origin is None or origin.run_id is None or origin.run_id != run_id:` | `if origin is None:` | 1 | a stale scope |
| M10 | `cognitive/swe_harness/agentic_loop.py` | `delegated=bool(context.get("_delegation_depth"))` | `delegated=False` | 1 | seam |
| M11 | `cognitive/swe_harness/agentic_loop.py` | `context.get("_agentic_run_id"), use.tool_call.id,` | `context.get("_agentic_run_id"), None,` | 1 | seam |
| M12 | `cognitive/run_evidence.py` | `read_only=True` | `read_only=False` | 1 | refuses a write |
| M13 | `cognitive/run_evidence.py` | `if len(rows) > room:` | `if False:` | 1 | row limit |
| M14 | `routers/traces.py` | `200 if graph.found else 404` | `200` | 2 | route, nothing found; route, token |
| M15 | `routers/traces.py` | `    try:\n        await require_crew_scope(request, authorization, runtime)` | `    try:\n        pass` | 1 | route, token |
| M16 | `__main__.py` | `return 0 if graph.found else 1` | `return 0` | 1 | CLI, nothing found |
| M17 | `cognitive/run_reducer.py` | `known = {**evidence.claims, **inside}` | `known = inside` | 2 | `claimed_outside`, whole; `two_runs_claim` |
| M18 | `cognitive/run_evidence.py` | `call_ids_by_run(found.rows.values()).items() if ids}` | `call_ids_by_run(found.rows.values()).items() if ids and not found.traces}` | 13 | `a_trace_ref_finds`; `every_entry`, two traces; `cut_trace_search`; seam; `cannot_be_read` (3); `named_trace_that_is_gone`; `index_that_lost_a_trace` (3); `does_not_list` (2) |
| M19 | `cognitive/run_evidence.py` | `[json.dumps(ids), MAX_ROWS + 1]` | `[json.dumps(ids[:500]), MAX_ROWS + 1]` | 1 | `many_calls` |
| M20 | `cognitive/run_evidence.py` | `if len(pairs) > MAX_ROWS:` | `if False:` | 2 | `cut_owner_search`; `search_without_a_claimant` |
| M21 | `cognitive/run_reducer.py` | `if not evidence.owners_known:` | `if False:` | 11 | T-1 `claimed_outside`, cut; `without_a_claimant`, not searched; T-2 both cut searches; `search_without_a_claimant`; `cannot_be_read` (3); `named_trace_that_is_gone`; `does_not_list` (2) |
| M22 | `cognitive/run_evidence.py` | `await self._items_of_rows(found)` | `pass` | 13 | `every_entry` (2); `item_nobody_holds`; `item_limit`; `cut_trace_search`; `cannot_be_read` (3); `named_trace_that_is_gone`; `index_that_lost_a_trace` (3); `deleted_parent_item` (v1.3) |
| M23 | `cognitive/run_reducer.py` | `if type(execution.get("output_summary")) is str:` | `if _text(execution.get("output_summary")) is not None:` | 1 | `empty_crew_summary`, empty |
| M24 | `__main__.py` | `sys.stdout.buffer.write(graph.to_bytes())` | `print(graph.to_bytes().decode("ascii"))` | 1 | CLI bytes |
| M25 | `cognitive/run_evidence.py` | `found.gaps.add(("limit_reached", "attachments"))\n            found.owners_known = False` | `found.gaps.add(("limit_reached", "attachments"))` | 1 | `cut_trace_search` |
| M26 | `cognitive/run_evidence.py` | `if len(refs) > MAX_TRACES:` | `if len(refs.keys() - found.traces.keys()) > MAX_TRACES:` | 1 | `cut_trace_search` (R2-1) |
| M27 | `cognitive/run_evidence.py` | `written = await self._attachments.list_unindexed("application/json")` | `written = []` | 4 | `index_that_lost_a_trace` (3); `cannot_be_listed`, folder gone (R2-2) |
| M28 | `cognitive/run_evidence.py` | `found.gaps.add(("trace_unreadable", f"crew_trace/{ref}"))\n            found.owners_known = False` | `found.gaps.add(("trace_unreadable", f"crew_trace/{ref}"))` | 4 | `cannot_be_read` (3); `named_trace_that_is_gone` (R2-4) |
| M29 | `cognitive/run_reducer.py` | `if not evidence.owners_known:` | `if found and not evidence.owners_known:` | 2 | T-1 `without_a_claimant`, not searched; `search_without_a_claimant` (R2-3) |
| M30 | `cognitive/run_evidence.py` | `refs.update(dict.fromkeys(_named_traces(found.items.values())))` | `pass` | 1 | `named_trace_that_is_gone` |
| M31 | `cognitive/run_evidence.py` | `if ref not in refs and runs_of_trace(entries, calls):` | `if False:` | 2 | `does_not_list` (2) |
| M32 | `cognitive/run_evidence.py` | `if self._attachments is None:\n            found.gaps.add(("store_unavailable", "attachments"))\n            found.owners_known = False` | `if self._attachments is None:\n            found.gaps.add(("store_unavailable", "attachments"))` | 1 | `cannot_be_listed`, no store |
| M33 | `attachments/filesystem_store.py` | `if type(entry.get("written_at")) in (int, float)` | `if True` | 1 | `store_names_the_blobs` |
| M34 | `cognitive/run_reducer.py` | `if item.parent_id:` | `if False:` | 2 | T-1 `each_gap`, `parent-item`; T-2 `deleted_parent_item` (R3-F2) |
| M35 | `cognitive/run_reducer.py` | `if item.parent_id:` | `if True:` | 11 | T-2 `crew_session_id_gives_its_children`; `every_entry` (2); `cut_trace_search`; `cannot_be_read` (3); `named_trace_that_is_gone`; `index_that_lost_a_trace` (3): the session has no parent and must not get the gap |
| N1 | `cognitive/run_evidence.py` | `MAX_TRACES = 200` | `MAX_TRACES = 201` | 0 | control |

**v1.3 runs five rows:** M34, M35, M22, M23 and N1. The code that the other mutants change is byte-equal to v1.2, so their results stand. By reading, the two new nodes move one other count: M22, 12 to 13. M34 and M35 share one Old text, and so do M21 and M29; each occurs once in the file.

## 6. Focused groups, checks and host time

Run each group on C0 and on C1, `PY -m pytest <files> -q -n 0`. C1 must equal C0.

- **G1 tool rows and loop:** `test_ad1224_durable_tool_start test_ad1152_agentic_correlation test_ad1174_live_tool_progress test_ad1195_durable_event_seam test_ad1195_durable_producers test_ad545_agentic_loop test_ad1147_parallel_tools test_ad1142_crew_child_compaction test_ad1240_tool_result_delivery test_ad1324_srp_layout test_ad1337_render_seam test_ad1337_executor_seam`
- **G2 delegation and strict effects:** `test_ad1072_agentic_tools test_ad1190_delegation_tree_budget test_ad1191_delegated_evidence test_ad1191_delegation_wire test_ad1316_governed_effect_broker test_ad1316_real_effect_routes`
- **G3 routes and CLI:** `test_ad1203_trace_routes test_ad1203_turn_provenance test_ad1243_consulted_evidence test_bf916_root_options_reach_every_command test_distribution test_ad1341_s3_review_cli`
- **G4 censuses:** `test_ad1346_admission_file_write_census test_ad1346_admission_store_census test_ad1346_admission_store_family_census test_ad1346_admission_effect_census`
- **G5 ledger:** your standing ledger group, on C2.
- **G6 attachment store (new in v1.2):** `test_ad720_attachment_store test_filesystem_store_origin test_attachment_reaper test_bf918_attachment_io test_bf918_tts_retention test_bf930_voice_path_timing test_bf939_shared_attachment_ownership test_bf939_forget_route test_camera_frame_origin test_ad1151_durable_tool_outputs test_ad1242_crew_verifier_trace`

| Check | Touched? |
|---|---|
| `check_architecture_principles.py --check` | yes: two new modules. No class near 15 methods or 500 lines; `probos.cognitive` imports only `probos.storage` and its own; no direct connect; no task |
| `gen_ad_ledger.py --check` | yes, by C2 only |
| `compileall` | yes |
| `check_store_registry.py --check` | no: it lists modules that create tables. The reader creates none; it reads the tool rows, the attachment index and `work_items` |
| `check_seam_contracts.py --check` | no: it validates a catalog and no row names these files' new seam |
| `gen_config_reference.py`, `check_config_facade.py`, `check_config_profiles.py` | no config field changes |

**Existing tests and generated documents moved:** none found, apart from the ledger pair. No test counts routes or CLI commands. `test_bf916_...` walks every subcommand, so `trace reduce` uses `argparse.SUPPRESS` for both root options.

**For v1.2:** no existing test needs a change, as far as reading shows. U-1 to U-4b do not differ from v1.1, so G1 and G2 stand if those files are equal to the last candidate. Run G6 on C0 and C1; rerun G3, G4 and your 35 source-scanning files, because two more product files change. The file-write census pins `filesystem_store.py` by its writes, and the new method has none. No test lists the protocol's or the store's members, and no store test reads their source text (section 9). `srp-size` stays 92: the store class grows from 448 to about 480 lines and keeps the one trigger it has. **A class above 500 lines there is a hard stop.** Rerun probes B, C, L and the unreadable-candidate probe (expected results in "Revision 2"), and the 8-level cost probe with a stored trace. A cost above 3 seconds in that 8-level probe comes back to me; the round-3 reviewer's heavier setup has no bar (2.5).

**For v1.3 (instead of the v1.2 list), in this order:**

1. Compare the product files with the v1.2 candidate `52a986e1fcdb`. Only `cognitive/run_reducer.py` may differ. If so, G1 to G4 and G6 stand and are not run again, and neither is the cost probe. If another product file differs, stop and tell the Architect.
2. T-1 and T-2, whole: 82 passed.
3. The five mutants M34, M35, M22, M23 and N1.
4. `check_architecture_principles.py --check`.
5. The probe `missing_recorded_parent.py`, with the data folder of `index_completeness.py` as its argument (expected result in "Revision 3").
6. Your consolidated focused check on the frozen candidate. G5 and the ledger check belong to C2, as before.

**Host time, a reading and not measured:** each new file under 30 s; G3, G4 and G6 a few minutes; all 36 mutant rows at about 15 s, about 9 minutes; the five of v1.3 under 2 minutes.

## 7. Implementation

Blocks apply in document order.

### U-1: `src/probos/tools/executor.py` (two blocks)

SEARCH:
```python
        _RUN_RECORD_COUNTER.reset(token)


class ToolRecordBudget:
```
REPLACE:
```python
        _RUN_RECORD_COUNTER.reset(token)


@dataclass(frozen=True)
class _ToolCallOrigin:
    """AD-1329: which model tool call is executing, and the call that started its run when that is a delegation."""

    run_id: str | None
    tool_call_id: str | None
    parent: _ToolCallOrigin | None = None


_TOOL_CALL_ORIGIN: ContextVar[_ToolCallOrigin | None] = ContextVar("probos_tool_call_origin", default=None)


@contextmanager
def tool_call_scope(run_id: str | None, tool_call_id: str | None, *, delegated: bool) -> Iterator[None]:
    """AD-1329 (#1531): name the model tool call whose rows are about to be written.

    A delegated run executes inside its parent's call, so the surrounding scope is that call. ``delegated`` guards it: a
    background task inherits the context it was started in, and its own run must not name that call as its parent.
    """
    outer = _TOOL_CALL_ORIGIN.get()
    token = _TOOL_CALL_ORIGIN.set(_ToolCallOrigin(
        recording_identity(run_id), recording_identity(tool_call_id), outer if delegated else None,
    ))
    try:
        yield
    finally:
        _TOOL_CALL_ORIGIN.reset(token)


def _tool_call_links(run_id: str | None) -> dict[str, str]:
    """AD-1329: the correlation ids this row can state. Absent keys mean the link is unknown."""
    origin = _TOOL_CALL_ORIGIN.get()
    if origin is None or origin.run_id is None or origin.run_id != run_id:
        return {}
    links: dict[str, str] = {}
    if origin.tool_call_id is not None:
        links["tool_call_id"] = origin.tool_call_id
    parent = origin.parent
    if parent is not None and parent.run_id is not None and parent.tool_call_id is not None:
        links["parent_run_id"] = parent.run_id
        links["parent_tool_call_id"] = parent.tool_call_id
    return links


class ToolRecordBudget:
```

SEARCH:
```python
            "iteration": _bounded_int(call_context.get("iteration")),
        }
```
REPLACE:
```python
            "iteration": _bounded_int(call_context.get("iteration")),
        }
        metadata.update(_tool_call_links(metadata["run_id"]))  # AD-1329
```

### U-2: `src/probos/cognitive/swe_harness/agentic_loop.py` (two blocks)

SEARCH:
```python
from probos.tools.executor import recording_identity, tool_record_identity, tool_recording_scope
```
REPLACE:
```python
from probos.tools.executor import recording_identity, tool_call_scope, tool_record_identity, tool_recording_scope
```

SEARCH:
```python
            raw_result = await self._executor.invoke(
                agent_id=str(context.get("agent_id", "")),
                tool_id=use.tool_call.name,
                params=use.tool_call.arguments,
                **(
                    {
                        "protected_logical_key": uuid.uuid4().hex,
                        "protected_provider_call_id": use.tool_call.id,
                        "protected_operation_handle": (
                            await self._executor.match_operation_handle(
                                agent_id=str(context.get("agent_id", "")),
                                tool_id=use.tool_call.name,
                                params=use.tool_call.arguments,
                                context=invocation_context,
                                handles=tuple(self._effect_handles.values()),
                            )
                        ),
                    }
                    if getattr(
                        self._executor, "protected_effects_enabled", False
                    )
                    else {}
                ),
                agent_department=context.get("department", "engineering"),
                agent_rank=context.get("rank", "ensign"),
                context=invocation_context,
            )
```
REPLACE:
```python
            # AD-1329 (#1531): the durable rows of this call name it, and a run delegated inside it names it as parent.
            with tool_call_scope(
                context.get("_agentic_run_id"), use.tool_call.id,
                delegated=bool(context.get("_delegation_depth")),
            ):
                raw_result = await self._executor.invoke(
                    agent_id=str(context.get("agent_id", "")),
                    tool_id=use.tool_call.name,
                    params=use.tool_call.arguments,
                    **(
                        {
                            "protected_logical_key": uuid.uuid4().hex,
                            "protected_provider_call_id": use.tool_call.id,
                            "protected_operation_handle": (
                                await self._executor.match_operation_handle(
                                    agent_id=str(context.get("agent_id", "")),
                                    tool_id=use.tool_call.name,
                                    params=use.tool_call.arguments,
                                    context=invocation_context,
                                    handles=tuple(self._effect_handles.values()),
                                )
                            ),
                        }
                        if getattr(
                            self._executor, "protected_effects_enabled", False
                        )
                        else {}
                    ),
                    agent_department=context.get("department", "engineering"),
                    agent_rank=context.get("rank", "ensign"),
                    context=invocation_context,
                )
```

### U-N1: new file `src/probos/cognitive/run_reducer.py`

```python
"""AD-1329 (#1531): reduce the evidence one run left behind to one graph.

Pure: no I/O, no clock, no logging. The same evidence gives the same bytes. ``run_evidence`` reads the stores. What the
evidence does not show becomes a gap, never a guessed edge and never an exception.

A ``ConversationItem`` comes only from what the model sent (a call's name and arguments) or received (the output the
trace kept). A length, a delivery record or a lifecycle row is a runtime fact and never one.
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = 1
#: ``Compaction`` is declared and never produced: nothing records one (gap ``compaction_unrecorded``).
NODE_TYPES = ("Compaction", "ConversationItem", "Delegation", "InferenceCall", "ToolCall")
EDGE_TYPES = ("close", "result", "retry", "spawn", "task")

STARTED = "tool_started"
FINISHED = "tool_invoked"
BUDGET_SPENT = "tool_record_budget_exhausted"
DELEGATE_TOOL = "delegate_task"
#: The most characters of a delegation's output that are parsed for its outcome.
_OUTCOME_MAX_CHARS = 65_536

GAP_MEANINGS: dict[str, str] = {
    "ambiguous_call_id": "the provider's call id occurs more than once in this run, so entry and row are not joined",
    "child_execution_unrecorded": "the crew child has no execution record",
    "child_run_unrecorded": "no tool row names this delegation: it did not start, called no tool, or is older than AD-1329",
    "compaction_unrecorded": "nothing records whether the conversation was compacted",
    "completion_missing": "the call started and no end was recorded",
    "delegation_outcome_unreadable": "the recorded output does not state how the child stopped",
    "final_inference_unrecorded": "the model request that ended the run called no tool, so no row names it",
    "iteration_unrecorded": "the row does not say which model request made the call",
    "limit_reached": "more evidence exists than one reduction reads",
    "model_input_unrecorded": "system prompt, messages, memories, tool schemas and evidence frames the model saw are not stored",
    "no_evidence": "no record was found for this id",
    "output_elided": "the output the model received is not in the trace",
    "output_truncated": "the trace holds only the start and end of the output",
    "parent_item_outside_graph": "the work item's recorded parent is not in this graph: the store no longer holds it, "
    "or the lookup did not read it",
    "parent_outside_graph": "the run names a parent call that is not in this graph",
    "record_budget_exhausted": "the run spent its budget of tool rows; later calls have none",
    "record_unreadable": "the row has no usable run or invocation id, or is not valid JSON",
    "result_not_recorded": "the trace has the call and no output for it",
    "run_role_unrecorded": "several runs belong to this crew child, and no record says which were work, repair or verification",
    "run_without_trace": "no stored trace is linked to this run",
    "start_missing": "the call's end is recorded and its start is not",
    "store_unavailable": "the store is missing or could not be read",
    "strict_record": "a protected effect keeps digests only",
    "tool_call_unrecorded": "the trace has a call without a tool row: refused before it ran, or not recorded",
    "trace_ambiguous": "more than one run or trace claims the same calls",
    "trace_entry_unreadable": "the trace entry, or a part of it, has no usable shape",
    "trace_owner_unproven": "the search for other claims on this trace was cut or failed, so it is linked to no run",
    "trace_unlisted": "the store does not list this trace among those written after the run, so its list is not proven whole",
    "trace_unreadable": "the stored blob is missing or is no trace, so what it claims is unknown",
    "trace_without_run": "no run in this graph recorded this trace's calls",
    "work_item_unrecorded": "a tool row names this work item and the store does not hold it",
}


@dataclass(frozen=True)
class ToolRow:
    """One ``events`` row of category ``tool``."""

    row_id: int
    event: str
    data: Mapping[str, Any]


@dataclass(frozen=True)
class StoredTrace:
    """One ``crew_trace`` blob, decoded."""

    ref: str
    entries: Sequence[Any]


@dataclass(frozen=True)
class WorkItem:
    """One ``work_items`` row of a CrewSession: the session itself, or a child with its execution record."""

    item_id: str
    parent_id: str | None = None
    work_type: str | None = None
    execution: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class RunEvidence:
    """Everything one reduction may use. ``gaps`` are the reader's own ``(code, subject)`` pairs.

    ``claims`` has every recorded run that names a call of these traces, with all its call ids, also a run outside this
    graph. ``owners_known`` is false when a recorded claim may have been missed: a search was cut or failed, or a trace
    could not be read. ``gaps`` says which.
    """

    identity: str
    rows: tuple[ToolRow, ...] = ()
    traces: tuple[StoredTrace, ...] = ()
    items: tuple[WorkItem, ...] = ()
    gaps: tuple[tuple[str, str], ...] = ()
    claims: Mapping[str, frozenset[str]] = field(default_factory=dict)
    owners_known: bool = True


@dataclass(frozen=True)
class RunGraph:
    """The reduced run. ``to_bytes`` is the one serialisation: the route and the CLI both give it."""

    identity: str
    nodes: tuple[dict[str, Any], ...]
    edges: tuple[dict[str, str], ...]
    gaps: tuple[dict[str, str], ...]

    @property
    def found(self) -> bool:
        return bool(self.nodes)

    def to_bytes(self) -> bytes:
        return _canonical({
            "schema_version": SCHEMA_VERSION, "run": self.identity,
            "nodes": self.nodes, "edges": self.edges, "gaps": self.gaps,
            "gap_meanings": {gap["code"]: GAP_MEANINGS[gap["code"]] for gap in self.gaps},
        }).encode("ascii")


class _Graph:
    """Nodes, edges and gaps while they are collected. Order of arrival never reaches the result."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: set[tuple[str, str, str]] = set()
        self.gaps: set[tuple[str, str]] = set()

    def node(self, node_id: str, kind: str, raw: Iterable[str], **fields: Any) -> str:
        self.nodes[node_id] = {"id": node_id, "type": kind, "raw": list(raw), **fields}
        return node_id

    def edge(self, kind: str, source: str, target: str) -> None:
        self.edges.add((kind, source, target))

    def finish(self, identity: str) -> RunGraph:
        if not self.nodes:
            self.gaps.add(("no_evidence", identity))
        return RunGraph(
            identity=identity,
            nodes=tuple(self.nodes[node_id] for node_id in sorted(self.nodes)),
            edges=tuple({"type": k, "source": s, "target": t} for k, s, t in sorted(self.edges)),
            gaps=tuple({"code": code, "subject": subject} for code, subject in sorted(self.gaps)),
        )


@dataclass
class _Call:
    """One tool call, from its rows, its trace entry, or both."""

    node_id: str
    run: str | None
    raw: list[str]
    call_id: str | None = None
    agent_id: str | None = None
    tool: str | None = None
    iteration: int | None = None
    status: str = "unknown"
    error_category: str | None = None
    duration_ms: float | None = None
    finished: bool = False
    delegation: bool = False
    runtime_output_chars: int | None = None
    asked: str | None = None
    output_item: str | None = None
    outcome: str | None = None

    @property
    def failed(self) -> bool:
        if self.status == "failed":
            return True
        return self.outcome not in (None, "complete")


@dataclass
class _Rows:
    """What the tool rows say: calls, each run's parent call, each run's work item."""

    calls: list[_Call] = field(default_factory=list)
    runs: list[str] = field(default_factory=list)
    parents: dict[str, tuple[str, str]] = field(default_factory=dict)
    work_items: dict[str, str] = field(default_factory=dict)


def call_ids_by_run(rows: Iterable[ToolRow]) -> dict[str, frozenset[str]]:
    """Each run's recorded provider call ids. A run whose rows name none has an empty set."""
    found: dict[str, set[str]] = {}
    for row in rows:
        run = _text(row.data.get("run_id"))
        if run is None:
            continue
        ids = found.setdefault(run, set())
        call_id = _text(row.data.get("tool_call_id"))
        if call_id is not None:
            ids.add(call_id)
    return {run: frozenset(ids) for run, ids in found.items()}


def trace_call_ids(entries: Sequence[Any]) -> frozenset[str]:
    ids = (_text(entry.get("id")) for entry in entries if isinstance(entry, Mapping))
    return frozenset(call_id for call_id in ids if call_id is not None)


def runs_of_trace(entries: Sequence[Any], calls: Mapping[str, frozenset[str]]) -> list[str]:
    """The runs whose every recorded call is in this trace. A trace keeps all calls of its run."""
    ids = trace_call_ids(entries)
    return sorted(run for run, known in calls.items() if known and known <= ids)


def reduce_run(evidence: RunEvidence) -> RunGraph:
    """Join rows, traces and work items on recorded ids only."""
    graph = _Graph()
    graph.gaps.update(evidence.gaps)
    rows = _read_rows(graph, evidence.rows)
    by_id: dict[tuple[str | None, str | None], list[_Call]] = {}
    for call in rows.calls:
        if call.call_id is not None:
            by_id.setdefault((call.run, call.call_id), []).append(call)
    calls = list(rows.calls)
    for trace, run in _link_traces(graph, evidence, rows.runs):
        ordered = _read_trace(graph, trace, run, by_id)
        known = {id(call) for call in calls}
        calls.extend(call for call in ordered if id(call) not in known)
        _retries(graph, ordered)
    first = _inferences(graph, rows.calls)
    for run in rows.runs:
        for code in ("model_input_unrecorded", "final_inference_unrecorded", "compaction_unrecorded"):
            graph.gaps.add((code, run))
    for call in calls:
        graph.node(
            call.node_id, "ToolCall", call.raw, run=call.run, agent_id=call.agent_id, tool=call.tool,
            call_id=call.call_id, status=call.status, error_category=call.error_category,
            duration_ms=call.duration_ms, runtime_output_chars=call.runtime_output_chars,
            inference=None if call.run is None or call.iteration is None else _inference_id(call.run, call.iteration),
        )
    _delegations(graph, calls, _children(graph, rows.parents, by_id), first)
    _crew(graph, evidence.items, rows, first)
    return graph.finish(evidence.identity)


def _read_rows(graph: _Graph, rows: Iterable[ToolRow]) -> _Rows:
    result = _Rows()
    pairs: dict[tuple[str, str], dict[str, ToolRow]] = {}
    for row in sorted(rows, key=lambda candidate: candidate.row_id):
        run = _text(row.data.get("run_id"))
        invocation = _text(row.data.get("invocation_id"))
        if run is None or (invocation is None and row.event != BUDGET_SPENT):
            graph.gaps.add(("record_unreadable", _row_ref(row)))
            continue
        if run not in result.runs:
            result.runs.append(run)
        parent = (_text(row.data.get("parent_run_id")), _text(row.data.get("parent_tool_call_id")))
        if parent[0] is not None and parent[1] is not None:
            result.parents.setdefault(run, (parent[0], parent[1]))
        item = _text(row.data.get("work_item_id"))
        if item is not None:
            result.work_items.setdefault(run, item)
        if row.event == BUDGET_SPENT:
            graph.gaps.add(("record_budget_exhausted", run))
        elif invocation is not None:
            pairs.setdefault((run, invocation), {}).setdefault(row.event, row)
    for (run, invocation), pair in pairs.items():
        result.calls.append(_call_of(graph, run, invocation, pair))
    return result


def _call_of(graph: _Graph, run: str, invocation: str, pair: Mapping[str, ToolRow]) -> _Call:
    node_id = f"tool:{run}:{invocation}"
    start, end = pair.get(STARTED), pair.get(FINISHED)
    recorded = [row for row in (start, end) if row is not None]
    data: Mapping[str, Any] = recorded[0].data if recorded else {}
    iteration = data.get("iteration")
    if type(iteration) is not int:
        iteration = None
        graph.gaps.add(("iteration_unrecorded", node_id))
    if start is None:
        graph.gaps.add(("start_missing", node_id))
    if end is None:
        graph.gaps.add(("completion_missing", node_id))
    tool = _text(data.get("tool_id"))
    return _Call(
        node_id=node_id, run=run, raw=[_row_ref(row) for row in recorded],
        call_id=_text(data.get("tool_call_id")), agent_id=_text(data.get("agent_id")), tool=tool,
        iteration=iteration, status="unfinished" if end is None else _status(end.data.get("is_error")),
        error_category=None if end is None else _text(end.data.get("error_category")),
        duration_ms=None if end is None else _number(end.data.get("duration_ms")),
        finished=end is not None, delegation=tool == DELEGATE_TOOL,
    )


def _link_traces(
    graph: _Graph, evidence: RunEvidence, runs: Iterable[str],
) -> list[tuple[StoredTrace, str | None]]:
    """Each trace with the one run it belongs to, or ``None``.

    The one place that decides ownership. A run claims a trace that holds all its recorded calls. A shared claim links
    nothing, also when the other run is outside this graph. An incomplete search for claims links nothing and says so of
    every trace, also of one without a claimant.
    """
    inside = {
        run: ids | evidence.claims.get(run, frozenset()) for run, ids in call_ids_by_run(evidence.rows).items()
    }
    known = {**evidence.claims, **inside}
    traces = sorted(evidence.traces, key=lambda trace: trace.ref)
    matches = {trace.ref: runs_of_trace(trace.entries, known) for trace in traces}
    claims = Counter(run for found in matches.values() for run in found)
    linked: list[tuple[StoredTrace, str | None]] = []
    for trace in traces:
        found = matches[trace.ref]
        if not evidence.owners_known:
            code = "trace_owner_unproven"
        elif len(found) > 1 or any(claims[run] > 1 for run in found):
            code = "trace_ambiguous"
        elif not found or found[0] not in inside:
            code = "trace_without_run"
        else:
            linked.append((trace, found[0]))
            continue
        graph.gaps.add((code, f"crew_trace/{trace.ref}"))
        linked.append((trace, None))
    for run in set(runs) - {run for _, run in linked if run is not None}:
        graph.gaps.add(("run_without_trace", run))
    return linked


def _read_trace(
    graph: _Graph, trace: StoredTrace, run: str | None,
    by_id: Mapping[tuple[str | None, str | None], list[_Call]],
) -> list[_Call]:
    """The trace's calls in the order the model made them, joined to their rows where the id is unique."""
    entry_ids = [_text(entry.get("id")) if isinstance(entry, Mapping) else None for entry in trace.entries]
    counts = Counter(entry_ids)
    ordered: list[_Call] = []
    for index, entry in enumerate(trace.entries):
        raw = f"crew_trace/{trace.ref}/{index}"
        if not isinstance(entry, Mapping):
            graph.gaps.add(("trace_entry_unreadable", raw))
            continue
        call_id = entry_ids[index]
        matches = by_id.get((run, call_id), []) if run is not None and call_id is not None else []
        if len(matches) == 1 and counts[call_id] == 1:
            call = matches[0]
            call.raw.append(raw)
        else:
            if run is not None:
                graph.gaps.add(("ambiguous_call_id" if matches else "tool_call_unrecorded", raw))
            call = _Call(
                node_id=f"tool:{trace.ref}:{index}", run=run, raw=[raw], call_id=call_id,
                status=_status(entry.get("is_error")),
            )
        ordered.append(call)
        if "tool_digest" in entry:
            graph.gaps.add(("strict_record", raw))
            continue
        name = _text(entry.get("name"))
        call.tool = name or call.tool  # a row's tool id is opaque when no catalog verified it
        call.delegation = call.delegation or name == DELEGATE_TOOL
        source_chars = entry.get("source_chars")
        call.runtime_output_chars = source_chars if type(source_chars) is int else None
        _items(graph, call, entry, raw, f"item:{trace.ref}:{index}")
    return ordered


def _items(graph: _Graph, call: _Call, entry: Mapping[str, Any], raw: str, base: str) -> None:
    """The model-visible items of one entry: its request, and the output the model received."""
    try:
        if "name" not in entry or "arguments" not in entry:
            raise ValueError("request_missing")
        request = _canonical({"name": entry["name"], "arguments": entry["arguments"]}, allow_nan=True)
    except (TypeError, ValueError, RecursionError):
        graph.gaps.add(("trace_entry_unreadable", raw))
    else:
        call.asked = _sha256(request)
        graph.node(
            f"{base}:call", "ConversationItem", [raw], role="tool_call", run=call.run, tool_call=call.node_id,
            sha256=call.asked, chars=len(request), complete=True,
        )
    if "output" not in entry:
        graph.gaps.add(("result_not_recorded", raw))
        return
    output = entry["output"]
    if type(output) is not str:
        graph.gaps.add(("trace_entry_unreadable", raw))
        return
    if "delivery" in entry or (not output and entry.get("output_truncated") is True):
        graph.gaps.add(("output_elided", raw))
        return
    complete = entry.get("output_truncated") is not True
    if not complete:
        graph.gaps.add(("output_truncated", raw))
    call.output_item = graph.node(
        f"{base}:output", "ConversationItem", [raw], role="tool_result", run=call.run, tool_call=call.node_id,
        sha256=_sha256(output), chars=len(output), complete=complete,
    )
    if call.delegation:
        call.outcome = _stopped_reason(output)


def _retries(graph: _Graph, ordered: Iterable[_Call]) -> None:
    """A failed call, then the next one with the same tool and byte-equal arguments, in a later model request."""
    latest: dict[str, _Call] = {}
    for call in ordered:
        if call.asked is None:
            continue
        earlier = latest.get(call.asked)
        latest[call.asked] = call
        if earlier is None or not earlier.failed:
            continue
        if earlier.iteration is None or call.iteration is None or call.iteration <= earlier.iteration:
            continue
        if call.delegation:
            graph.edge("retry", _delegation_id(earlier), _delegation_id(call))
        else:
            graph.edge("retry", earlier.node_id, call.node_id)


def _inferences(graph: _Graph, calls: Iterable[_Call]) -> dict[str, str]:
    """One node per model request that made a recorded call. Returns each run's first."""
    grouped: dict[tuple[str, int], list[_Call]] = {}
    for call in calls:
        if call.run is not None and call.iteration is not None:
            grouped.setdefault((call.run, call.iteration), []).append(call)
    first: dict[str, str] = {}
    for run, iteration in sorted(grouped):
        made = grouped[(run, iteration)]
        node_id = graph.node(
            _inference_id(run, iteration), "InferenceCall", [call.raw[0] for call in made],
            run=run, iteration=iteration, agent_id=made[0].agent_id,
        )
        first.setdefault(run, node_id)
    return first


def _children(
    graph: _Graph, parents: Mapping[str, tuple[str, str]],
    by_id: Mapping[tuple[str | None, str | None], list[_Call]],
) -> dict[str, list[str]]:
    """Delegated runs by the node of the call that started them."""
    found: dict[str, list[str]] = {}
    for run, parent in parents.items():
        matches = by_id.get(parent, [])
        if len(matches) == 1:
            matches[0].delegation = True  # it started a delegated run, whatever its row calls it
            found.setdefault(matches[0].node_id, []).append(run)
        else:
            graph.gaps.add(("parent_outside_graph", run))
    return found


def _delegations(
    graph: _Graph, calls: Iterable[_Call], children: Mapping[str, list[str]], first: Mapping[str, str],
) -> None:
    for call in calls:
        if not call.delegation:
            continue
        status = "failed" if call.status == "failed" else (call.outcome or "unknown")
        node_id = graph.node(
            _delegation_id(call), "Delegation", call.raw, run=call.run, source=DELEGATE_TOOL,
            tool_call=call.node_id, status=status,
        )
        graph.edge("spawn", call.node_id, node_id)
        runs = children.get(call.node_id, [])
        if not runs:
            graph.gaps.add(("child_run_unrecorded", node_id))
        for run in runs:
            if run in first:
                graph.edge("task", node_id, first[run])
        if call.outcome is not None and call.output_item is not None:
            graph.edge("result", node_id, call.output_item)
        elif call.status != "failed":
            graph.gaps.add(("delegation_outcome_unreadable", node_id))
        if call.finished:
            graph.edge("close", node_id, call.node_id)


def _crew(graph: _Graph, items: Iterable[WorkItem], rows: _Rows, first: Mapping[str, str]) -> None:
    """A CrewSession and its children. A child's summary is a runtime record, so it makes an edge and never an item."""
    known = {item.item_id: item for item in items}
    for item_id, item in known.items():
        execution = item.execution or {}
        node_id = graph.node(
            f"delegation:item:{item_id}", "Delegation", [f"workforce.db/work_items/{item_id}"], run=None,
            source=item.work_type or "work_item", tool_call=None, status=_text(execution.get("status")) or "unknown",
        )
        runs = [run for run in rows.runs if rows.work_items.get(run) == item_id and run not in rows.parents]
        for run in runs:
            if run in first:
                graph.edge("task", node_id, first[run])
        if len(runs) > 1:
            graph.gaps.add(("run_role_unrecorded", node_id))
        if item.parent_id not in known:
            if item.parent_id:
                graph.gaps.add(("parent_item_outside_graph", node_id))
            continue
        parent = f"delegation:item:{item.parent_id}"
        graph.edge("spawn", parent, node_id)
        if not runs:
            graph.gaps.add(("child_run_unrecorded", node_id))
        if item.execution is None:
            graph.gaps.add(("child_execution_unrecorded", node_id))
        if type(execution.get("output_summary")) is str:  # an empty answer is a recorded outcome too
            graph.edge("result", node_id, parent)
        if execution.get("finished_at"):
            graph.edge("close", node_id, parent)


def _stopped_reason(output: str) -> str | None:
    """How a delegated child stopped. The trace keeps the tool's dict as Python literal text."""
    if len(output) > _OUTCOME_MAX_CHARS:
        return None
    try:
        value = ast.literal_eval(output)
    except (ValueError, SyntaxError, TypeError, RecursionError, MemoryError):
        return None
    reason = _text(value.get("stopped_reason")) if isinstance(value, dict) else None
    return None if reason is None else reason[:64]


def _status(is_error: Any) -> str:
    if type(is_error) is not bool:
        return "unknown"
    return "failed" if is_error else "completed"


def _text(value: Any) -> str | None:
    return value if type(value) is str and value else None


def _number(value: Any) -> float | None:
    return float(value) if type(value) in (int, float) and math.isfinite(value) else None


def _row_ref(row: ToolRow) -> str:
    return f"events.db/events/{row.row_id}"


def _inference_id(run: str, iteration: int) -> str:
    return f"inference:{run}:{iteration}"


def _delegation_id(call: _Call) -> str:
    return f"delegation:{call.node_id}"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def _canonical(value: Any, *, allow_nan: bool = False) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=allow_nan)
```

### U-N2: new file `src/probos/cognitive/run_evidence.py`

```python
"""AD-1329 (#1531): read what one run left in the stores, read-only, for ``run_reducer``.

``events.db`` and ``workforce.db`` are opened through SQLite's ``mode=ro`` (BF-906), so no write is possible and no
file is created. A store that is missing or unreadable is a gap. Every read is bounded; a bound that is reached is a gap.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.run_reducer import (
    RunEvidence,
    RunGraph,
    StoredTrace,
    ToolRow,
    WorkItem,
    call_ids_by_run,
    reduce_run,
    runs_of_trace,
    trace_call_ids,
)
from probos.cognitive.trace_analysis import load_trace
from probos.storage.sqlite_factory import default_factory

if TYPE_CHECKING:
    from probos.protocols import DatabaseConnection

logger = logging.getLogger(__name__)

MAX_ROWS = 5000
MAX_RUNS = 64
MAX_LEVELS = 8
MAX_TRACES = 200
MAX_ITEMS = 200

_IDENTITY = re.compile(r"[A-Za-z0-9._:-]{1,128}")
_TRACE_REF = re.compile(r"[0-9a-f]{64}")

_ROWS_SQL = (
    "SELECT id, event, data FROM events WHERE category = 'tool' "
    "AND event IN ('tool_started', 'tool_invoked', 'tool_record_budget_exhausted') "
    "AND CASE WHEN json_valid(data) THEN json_extract(data, ?) END IN ({marks}) ORDER BY id LIMIT ?"
)
#: Each run that names one of the given call ids, with all its call ids. The ids are one JSON parameter, so their number
#: has no limit of its own.
_CLAIMS_SQL = (
    "WITH calls AS (SELECT DISTINCT "
    "CASE WHEN json_valid(data) THEN json_extract(data, '$.run_id') END AS run, "
    "CASE WHEN json_valid(data) THEN json_extract(data, '$.tool_call_id') END AS call_id "
    "FROM events WHERE category = 'tool' "
    "AND event IN ('tool_started', 'tool_invoked', 'tool_record_budget_exhausted')) "
    "SELECT run, call_id FROM calls WHERE call_id IS NOT NULL "
    "AND run IN (SELECT run FROM calls WHERE call_id IN (SELECT value FROM json_each(?))) "
    "ORDER BY run, call_id LIMIT ?"
)
_ITEMS_SQL = (
    "SELECT id, parent_id, work_type, metadata FROM work_items "
    "WHERE id IN (SELECT value FROM json_each(?)) OR parent_id IN (SELECT value FROM json_each(?)) "
    "ORDER BY created_at, id LIMIT ?"
)


class InvalidRunIdentity(ValueError):
    """The given id cannot be a run id, a trace ref or a work item id."""


async def open_read_only(path: str) -> DatabaseConnection:
    return await default_factory.connect(path, read_only=True)


@dataclass
class _Found:
    """One collection's findings. ``owners_known`` turns false when a recorded claim on a trace may have been missed."""

    rows: dict[int, ToolRow] = field(default_factory=dict)
    traces: dict[str, list[Any]] = field(default_factory=dict)
    items: dict[str, WorkItem] = field(default_factory=dict)
    gaps: set[tuple[str, str]] = field(default_factory=set)
    owners_known: bool = True


class RunEvidenceReader:
    """Collect the evidence of one run id, trace ref or work item id. Mutates no store."""

    def __init__(
        self, *, data_dir: Path, attachments: Any,
        connect: Callable[[str], Awaitable[DatabaseConnection]] = open_read_only,
    ) -> None:
        self._data_dir = data_dir
        self._attachments = attachments
        self._connect = connect

    async def collect(self, identity: str) -> RunEvidence:
        if type(identity) is not str or _IDENTITY.fullmatch(identity) is None:
            raise InvalidRunIdentity("run_identity_invalid")
        found = _Found()
        if _TRACE_REF.fullmatch(identity):
            runs = await self._runs_of_trace(found, identity)
        else:
            runs = _run_ids(await self._rows(found, "$.run_id", [identity]))
            if not runs:
                runs = await self._runs_of_item(found, identity)
        await self._descend(found, runs)
        await self._items_of_rows(found)
        await self._find_traces(found)
        claims = await self._claims(found, found.traces.values())
        return RunEvidence(
            identity=identity,
            rows=tuple(found.rows[row_id] for row_id in sorted(found.rows)),
            traces=tuple(StoredTrace(ref, found.traces[ref]) for ref in sorted(found.traces)),
            items=tuple(found.items[item_id] for item_id in sorted(found.items)),
            gaps=tuple(sorted(found.gaps)),
            claims=claims,
            owners_known=found.owners_known,
        )

    async def _query(self, found: _Found, store: str, sql: str, params: Sequence[Any]) -> list[Any]:
        path = self._data_dir / store
        if not path.is_file():
            found.gaps.add(("store_unavailable", store))
            return []
        try:
            connection = await self._connect(str(path))
            try:
                cursor = await connection.execute(sql, tuple(params))
                return list(await cursor.fetchall())
            finally:
                await connection.close()
        except Exception as exc:
            logger.warning(
                "AD-1329: %s could not be read (%s); the graph reports it as a gap", store, type(exc).__name__,
            )
            found.gaps.add(("store_unavailable", store))
            return []

    async def _rows(self, found: _Found, path: str, values: Sequence[str]) -> list[ToolRow]:
        """Tool rows whose ``data`` has one of ``values`` at ``path``, at most ``MAX_ROWS`` in one collection."""
        if not values:
            return []
        room = max(0, MAX_ROWS - len(found.rows))
        sql = _ROWS_SQL.format(marks=", ".join("?" for _ in values))
        rows = await self._query(found, "events.db", sql, [path, *values, room + 1])
        if len(rows) > room:
            found.gaps.add(("limit_reached", "events.db"))
            rows = rows[:room]
        decoded: list[ToolRow] = []
        for row_id, event, data in rows:
            value = _json_object(data)
            if value is None:
                found.gaps.add(("record_unreadable", f"events.db/events/{row_id}"))
            else:
                decoded.append(ToolRow(row_id, event, value))
        return decoded

    async def _descend(self, found: _Found, runs: Iterable[str]) -> None:
        """Read these runs, then the runs delegated by them, level by level."""
        seen: set[str] = set()
        level = list(runs)
        for _ in range(MAX_LEVELS):
            level = [run for run in level if run not in seen]
            if not level:
                return
            room = MAX_RUNS - len(seen)
            if len(level) > room:
                found.gaps.add(("limit_reached", "runs"))
                level = level[:room]
            seen.update(level)
            for row in await self._rows(found, "$.run_id", level):
                found.rows[row.row_id] = row
            level = _run_ids(await self._rows(found, "$.parent_run_id", level))
        if any(run not in seen for run in level):
            found.gaps.add(("limit_reached", "delegation levels"))

    async def _load(
        self, found: _Found, ref: str, calls: Mapping[str, frozenset[str]] | None = None,
    ) -> list[Any]:
        """Read one trace and keep it; with ``calls``, keep it only when it claims one of those runs.

        The one place a trace is read. What an unreadable one claims is unknown, so after it no owner is proven.
        """
        entries = await load_trace(self._attachments, ref)
        if entries is None:
            found.gaps.add(("trace_unreadable", f"crew_trace/{ref}"))
            found.owners_known = False
            return []
        if calls is None or runs_of_trace(entries, calls):
            found.traces[ref] = entries
        return entries

    async def _runs_of_trace(self, found: _Found, ref: str) -> list[str]:
        """The one run that claims this trace, to start from. The reducer says why when there is none."""
        entries = await self._load(found, ref)
        runs = runs_of_trace(entries, await self._claims(found, [entries]))
        return runs if len(runs) == 1 and found.owners_known else []

    async def _claims(self, found: _Found, traces: Iterable[Sequence[Any]]) -> dict[str, frozenset[str]]:
        """Every recorded run that names a call of these traces, with all its call ids.

        All rows are asked, so a run outside this collection is heard too. A cut or failed answer proves no owner.
        """
        ids = sorted({call_id for entries in traces for call_id in trace_call_ids(entries)})
        if not ids:
            return {}
        pairs = await self._query(found, "events.db", _CLAIMS_SQL, [json.dumps(ids), MAX_ROWS + 1])
        if len(pairs) > MAX_ROWS:
            found.gaps.add(("limit_reached", "trace owners"))
            found.owners_known = False
        if ("store_unavailable", "events.db") in found.gaps:
            found.owners_known = False
        claims: dict[str, set[str]] = {}
        for run, call_id in pairs[:MAX_ROWS]:
            if type(run) is str and run and type(call_id) is str and call_id:
                claims.setdefault(run, set()).add(call_id)
        return {run: frozenset(known) for run, known in claims.items()}

    async def _read_items(self, found: _Found, ids: Iterable[str], parents: Sequence[str] = ()) -> None:
        """Keep the work items with these ids, or directly below these parents, within ``MAX_ITEMS`` in all."""
        wanted = [item_id for item_id in ids if item_id not in found.items]
        if not wanted:
            return
        free = MAX_ITEMS - len(found.items)
        rows = await self._query(
            found, "workforce.db", _ITEMS_SQL, [json.dumps(wanted), json.dumps(list(parents)), free + 1],
        )
        if len(rows) > free:
            found.gaps.add(("limit_reached", "workforce.db"))
        for row_id, parent_id, work_type, metadata in rows[:free]:
            execution = (_json_object(metadata) or {}).get("crew_execution")
            execution = execution if isinstance(execution, dict) else None
            found.items[row_id] = WorkItem(row_id, parent_id, work_type, execution)

    async def _runs_of_item(self, found: _Found, item_id: str) -> list[str]:
        """The runs of a work item and its children. A crew child's record names its last trace."""
        await self._read_items(found, [item_id], [item_id])
        for ref in _named_traces(found.items.values()):
            await self._load(found, ref)
        return _run_ids(await self._rows(found, "$.work_item_id", list(found.items)))

    async def _items_of_rows(self, found: _Found) -> None:
        """The work items the collected rows name, and the recorded parent of each. No sibling is read."""
        values = [row.data.get("work_item_id") for row in found.rows.values()]
        named = list(dict.fromkeys(value for value in values if type(value) is str and value))
        await self._read_items(found, named)
        parents = [found.items[item_id].parent_id for item_id in named if item_id in found.items]
        await self._read_items(found, dict.fromkeys(parent for parent in parents if parent))
        if found.gaps.isdisjoint({("store_unavailable", "workforce.db"), ("limit_reached", "workforce.db")}):
            found.gaps.update(("work_item_unrecorded", item_id) for item_id in named if item_id not in found.items)

    async def _find_traces(self, found: _Found) -> None:
        """Look for every trace that claims a collected run, and say so when that may not be all of them.

        A candidate is a blob written after the runs' last rows that the index calls a trace or does not hold at all, or
        a trace that a collected work item names. What is already at hand changes neither the set nor its count, so every
        lookup of the same work gets the same answer. The unindexed blobs are asked for first: one that is indexed
        between the two questions is then in the second answer.
        """
        calls = {run: ids for run, ids in call_ids_by_run(found.rows.values()).items() if ids}
        if not calls:
            return
        if self._attachments is None:
            found.gaps.add(("store_unavailable", "attachments"))
            found.owners_known = False
            return
        last: dict[str, float] = {}
        for row in found.rows.values():
            run, at = row.data.get("run_id"), row.data.get("timestamp")
            if run in calls and type(at) in (int, float):
                last[run] = max(last.get(run, 0.0), at)
        since = min(last.get(run, 0.0) for run in calls) - 1.0
        try:
            written = await self._attachments.list_unindexed("application/json")
            written += await self._attachments.list_by_origin("crew_trace")
        except Exception as exc:
            logger.warning(
                "AD-1329: the stored traces could not be listed (%s); the graph reports it as a gap", type(exc).__name__,
            )
            found.gaps.add(("store_unavailable", "attachments"))
            found.owners_known = False
            return
        refs = dict.fromkeys(ref for ref, written_at in written if written_at >= since)
        refs.update(dict.fromkeys(_named_traces(found.items.values())))
        if len(refs) > MAX_TRACES:
            found.gaps.add(("limit_reached", "attachments"))
            found.owners_known = False
        for ref in list(refs)[:MAX_TRACES]:
            if ref not in found.traces:
                await self._load(found, ref, calls)
        for ref, entries in found.traces.items():
            if ref not in refs and runs_of_trace(entries, calls):
                found.gaps.add(("trace_unlisted", f"crew_trace/{ref}"))
                found.owners_known = False


async def reduce_stored_run(identity: str, *, data_dir: Path, attachments: Any) -> RunGraph:
    """Read one run's evidence and reduce it. The one entry point of the route and the CLI."""
    evidence = await RunEvidenceReader(data_dir=data_dir, attachments=attachments).collect(identity)
    return await asyncio.to_thread(reduce_run, evidence)


def _run_ids(rows: Iterable[ToolRow]) -> list[str]:
    """The rows' run ids, each once, in row order."""
    runs = (row.data.get("run_id") for row in rows)
    return list(dict.fromkeys(run for run in runs if type(run) is str and run))


def _named_traces(items: Iterable[WorkItem]) -> list[str]:
    """The trace refs that the items' execution records name."""
    refs = ((item.execution or {}).get("tool_trace_ref") for item in items)
    return [ref for ref in refs if type(ref) is str and _TRACE_REF.fullmatch(ref)]


def _json_object(text: Any) -> dict[str, Any] | None:
    try:
        value = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None
```

### U-3: `src/probos/routers/traces.py` (three blocks)

SEARCH:
```python
from fastapi.responses import JSONResponse

from probos.cognitive.trace_analysis import (
```
REPLACE:
```python
from fastapi.responses import JSONResponse, Response

from probos.cognitive.run_evidence import InvalidRunIdentity, reduce_stored_run
from probos.cognitive.trace_analysis import (
```

SEARCH:
```python
Strictly read-only: these routes decode and summarise what is already stored
and mutate nothing.
"""
```
REPLACE:
```python
AD-1329 (#1531) added ``/runs/{run}``, which joins a run's tool rows, its trace
and its delegated children into one graph.

Strictly read-only: these routes decode and summarise what is already stored
and mutate nothing.
"""
```

SEARCH:
```python
@router.get("/{ref}")
async def get_trace(ref: str, runtime: Any = Depends(get_runtime)) -> JSONResponse:
```
REPLACE:
```python
@router.get("/runs/{run}")
async def get_run_graph(
    run: str,
    request: Request,
    authorization: str | None = Header(default=None),
    runtime: Any = Depends(get_runtime),
) -> Response:
    """AD-1329 (#1531): one run as a graph of model requests, tool calls, items and delegations.

    ``run`` is a run id, a trace ref or a work item id. The body is the reducer's own bytes, the same as
    ``probos trace reduce`` writes. 404 carries a graph too: its gaps say what was looked for. Authorization comes
    before any storage access, as on ``/{ref}/consulted``.
    """
    no_store = {"Cache-Control": "no-store"}
    try:
        await require_crew_scope(request, authorization, runtime)
    except HTTPException as exc:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": "Crew authorization required"}, headers=no_store,
        )
    try:
        graph = await reduce_stored_run(
            run, data_dir=runtime.data_dir, attachments=getattr(runtime, "attachment_store", None),
        )
        body = graph.to_bytes()
    except InvalidRunIdentity:
        return JSONResponse(status_code=400, content={"detail": "Invalid run identity"}, headers=no_store)
    except Exception as exc:
        logger.warning(
            "AD-1329: a run could not be reduced (%s); returning a sanitised 500", type(exc).__name__,
        )
        return JSONResponse(status_code=500, content={"detail": "Could not reduce the run"}, headers=no_store)
    return Response(
        content=body, status_code=200 if graph.found else 404, media_type="application/json", headers=no_store,
    )


@router.get("/{ref}")
async def get_trace(ref: str, runtime: Any = Depends(get_runtime)) -> JSONResponse:
```

### U-4: `src/probos/__main__.py` (three blocks)

SEARCH:
```python
def _cmd_archive(args: argparse.Namespace) -> int:
```
REPLACE:
```python
def _cmd_trace(args: argparse.Namespace) -> int:
    """Handle ``probos trace reduce RUN`` (AD-1329, #1531): print one run's graph. Read-only.

    0 printed; 1 nothing was found (the graph still names its gaps); 2 a bad id. The vessel keeps attachments in the
    configured folder whatever its data directory is, so a copy's own folder is used only when ``--data-dir`` has one.
    """
    from probos.attachments.store import _resolve_attachments_dir
    from probos.cognitive.run_evidence import InvalidRunIdentity

    config, _ = _load_config_with_fallback(getattr(args, "config", None))
    chosen = getattr(args, "data_dir", None)
    data_dir = (chosen or _default_data_dir()).resolve()
    root = data_dir / "attachments"
    if chosen is None or not root.is_dir():
        root = _resolve_attachments_dir(config.attachments.attachments_dir)
    try:
        graph = asyncio.run(_reduce_run(args.run, data_dir, root))
    except InvalidRunIdentity:
        print("RUN is a run id, a trace ref or a work item id.", file=sys.stderr)
        return 2
    sys.stdout.flush()
    sys.stdout.buffer.write(graph.to_bytes())  # the route's exact bytes: text mode would translate a line end
    sys.stdout.buffer.flush()
    return 0 if graph.found else 1


async def _reduce_run(run: str, data_dir: Path, attachments_root: Path) -> RunGraph:
    """AD-1329: the attachment store makes its folder when built, so it is built only over one that exists."""
    from probos.attachments.filesystem_store import FilesystemAttachmentStore
    from probos.cognitive.run_evidence import reduce_stored_run

    store = FilesystemAttachmentStore(attachments_root) if attachments_root.is_dir() else None
    try:
        return await reduce_stored_run(run, data_dir=data_dir, attachments=store)
    finally:
        if store is not None:
            store.close()


def _cmd_archive(args: argparse.Namespace) -> int:
```

SEARCH:
```python
    args = parser.parse_args()

    if args.command in ("setup", "model"):
```
REPLACE:
```python
    # --- probos trace (AD-1329): what one stored run did ---
    trace_parser = subparsers.add_parser("trace", help="Read stored run evidence (AD-1329)")
    trace_sub = trace_parser.add_subparsers(dest="trace_cmd", required=True)
    trace_reduce = trace_sub.add_parser(
        "reduce", help="Print one run as a graph of model requests, tool calls and delegations",
    )
    trace_reduce.add_argument("run", type=str, help="A run id, a trace ref or a work item id")
    trace_reduce.add_argument("--config", "-c", type=Path, default=argparse.SUPPRESS, help="Path to config YAML")
    trace_reduce.add_argument("--data-dir", type=Path, default=argparse.SUPPRESS, help="Data directory")

    args = parser.parse_args()

    if args.command in ("setup", "model"):
```

SEARCH:
```python
    if args.command == "archive":  # AD-1341 S1: the Captain's erasure
```
REPLACE:
```python
    if args.command == "trace":  # AD-1329
        import sys
        sys.exit(_cmd_trace(args))

    if args.command == "archive":  # AD-1341 S1: the Captain's erasure
```

### U-4b: `src/probos/__main__.py` (one block)

SEARCH:
```python
    from probos.config import SystemConfig
```
REPLACE:
```python
    from probos.cognitive.run_reducer import RunGraph
    from probos.config import SystemConfig
```

### U-5: `src/probos/attachments/filesystem_store.py` (one block)

SEARCH:
```python
    async def total_size_bytes(self) -> int:
        """AD-733-1: total bytes occupied. Falls back to a disk scan when
```
REPLACE:
```python
    async def list_unindexed(self, mime: str) -> list[tuple[str, float]]:
        """AD-1329 (#1531): ``[(sha, modified_at)]`` of the stored blobs of this type that the index does not hold.

        The index is a hint. One that could not be loaded starts empty, and the next write saves that short index as a
        valid file, so ``list_by_origin`` alone never shows that it is whole. Oldest first. Raises ``OSError`` when the
        folder cannot be listed. Held under the lock, so a blob this store is writing is not seen before its entry.
        """
        wanted = f".{_MIME_TO_EXT[mime]}"

        def _scan(known: set[str]) -> list[tuple[str, float]]:
            rows: list[tuple[str, float]] = []
            with os.scandir(self._root) as entries:
                for entry in entries:
                    sha, ext = os.path.splitext(entry.name)
                    if ext != wanted or len(sha) != 64 or sha in known:
                        continue
                    try:
                        rows.append((sha, entry.stat().st_mtime))
                    except FileNotFoundError:
                        continue  # removed while the folder was read
            return sorted(rows, key=lambda row: (row[1], row[0]))

        async with self._lock:
            self._lock_holder = "list_unindexed"  # BF-930: log-only
            known = {
                sha for sha, entry in self._index.items()
                if type(entry.get("written_at")) in (int, float)  # without a time, list_by_origin does not place it
            }
            return await self._run(_scan, known)

    async def total_size_bytes(self) -> int:
        """AD-733-1: total bytes occupied. Falls back to a disk scan when
```

### U-6: `src/probos/attachments/store.py` (one block)

SEARCH:
```python
    async def total_size_bytes(self) -> int:
        """AD-733-1: return the total bytes occupied by the store."""
```
REPLACE:
```python
    async def list_unindexed(self, mime: str) -> list[tuple[str, float]]:
        """AD-1329 (#1531): return ``[(content_hash, modified_at)]`` for the
        stored blobs of this MIME type that the origin index does not hold,
        oldest first; empty when the index is whole. A reader that must see
        every blob of an origin asks this before ``list_by_origin``. Raises
        when the store cannot tell.
        """
        ...

    async def total_size_bytes(self) -> int:
        """AD-733-1: return the total bytes occupied by the store."""
```

### T-1: new file `tests/test_ad1329_run_reducer.py`

```python
"""AD-1329 (#1531): the reducer is pure. Rows have the shape ``tools/executor.py`` writes; traces come from its writer."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from typing import Any

import pytest

from probos.cognitive.run_reducer import (
    EDGE_TYPES,
    GAP_MEANINGS,
    NODE_TYPES,
    RunEvidence,
    RunGraph,
    StoredTrace,
    ToolRow,
    WorkItem,
    reduce_run,
)
from probos.cognitive.swe_harness.agentic_loop import build_tool_trace_payload
from probos.cognitive.swe_harness.tool_call import ToolCallRequest, ToolCallResult

PARENT, CHILD_A, CHILD_B = "a" * 32, "b" * 32, "c" * 32
TASK = {"task": "count the lines", "to": "Child"}
#: These hold for every run: nothing records them.
ALWAYS = {"model_input_unrecorded", "final_inference_unrecorded", "compaction_unrecorded"}


def pair(
    first_row: int, run: str, call_id: str, tool: str, iteration: int, *,
    failed: bool = False, parent: tuple[str, str] | None = None, item: str | None = None,
) -> tuple[ToolRow, ToolRow]:
    """One call's start and end row, as ``make_start_hook`` and ``make_audit_hook`` write them."""
    data: dict[str, Any] = {
        "invocation_id": f"inv-{call_id}", "agent_id": "agent", "tool_id": tool, "thread_id": "thread",
        "work_item_id": item, "run_id": run, "iteration": iteration, "tool_call_id": call_id,
    }
    if parent is not None:
        data["parent_run_id"], data["parent_tool_call_id"] = parent
    return (
        ToolRow(first_row, "tool_started", {**data, "params": {}, "timestamp": 1.0}),
        ToolRow(first_row + 1, "tool_invoked", {
            **data, "duration_ms": 1.5, "timestamp": 2.0, "is_error": failed,
            "error_category": "other" if failed else None,
        }),
    )


def trace_blob(*calls: tuple[str, str, dict[str, Any], str]) -> bytes:
    """A stored trace: ``(call id, tool, arguments, output the model received)`` through the product's writer."""
    requests = [ToolCallRequest(name=tool, arguments=args, id=call_id, timestamp=1.0) for call_id, tool, args, _ in calls]
    results = [ToolCallResult(id=call_id, output=output) for call_id, _, _, output in calls]
    return build_tool_trace_payload(requests, results, output_max_chars=4000, blob_max_bytes=0)[1]


def stored(blob: bytes) -> StoredTrace:
    return StoredTrace(hashlib.sha256(blob).hexdigest(), json.loads(blob))


def delegated(result: str, stopped_reason: str) -> str:
    return str({"delegated": True, "to": "Child", "result": result, "stopped_reason": stopped_reason})


def fixture_blobs() -> tuple[bytes, bytes, bytes]:
    return (
        trace_blob(
            ("c1", "search", {"query": "lines"}, "two hits"), ("c2", "read_file", {"path": "a.txt"}, "one\ntwo"),
            ("d1", "delegate_task", TASK, delegated("", "error")),
            ("d2", "delegate_task", TASK, delegated("2 lines", "complete")),
        ),
        trace_blob(("x1", "read_file", {"path": "a.txt"}, "one")),
        trace_blob(("x2", "read_file", {"path": "a.txt"}, "one\ntwo")),
    )


def fixture_evidence() -> RunEvidence:
    """A parent turn with two tool calls, one child that fails, and the same delegation again."""
    return RunEvidence(
        identity=PARENT,
        rows=(
            *pair(1, PARENT, "c1", "search", 0), *pair(3, PARENT, "c2", "read_file", 0),
            *pair(5, PARENT, "d1", "delegate_task", 1),
            *pair(7, CHILD_A, "x1", "read_file", 0, parent=(PARENT, "d1")),
            *pair(9, PARENT, "d2", "delegate_task", 2),
            *pair(11, CHILD_B, "x2", "read_file", 0, parent=(PARENT, "d2")),
        ),
        traces=tuple(stored(blob) for blob in fixture_blobs()),
    )


def refs() -> list[str]:
    return [hashlib.sha256(blob).hexdigest() for blob in fixture_blobs()]


def gaps(graph: RunGraph) -> set[tuple[str, str]]:
    return {(gap["code"], gap["subject"]) for gap in graph.gaps if gap["code"] not in ALWAYS}


def kinds(graph: RunGraph, kind: str) -> list[dict[str, Any]]:
    return [node for node in graph.nodes if node["type"] == kind]


def edges(graph: RunGraph, kind: str) -> list[tuple[str, str]]:
    return [(edge["source"], edge["target"]) for edge in graph.edges if edge["type"] == kind]


def one_run(entries: list[Any], *rows: ToolRow) -> RunGraph:
    return reduce_run(RunEvidence(identity=PARENT, rows=rows, traces=(StoredTrace("f" * 64, entries),)))


# -- the sample run -----------------------------------------------------------------------------------------------


def test_the_fixture_run_has_exactly_its_nodes() -> None:
    parent_ref, first_ref, second_ref = refs()
    tools = {f"tool:{PARENT}:inv-{call}" for call in ("c1", "c2", "d1", "d2")}
    tools |= {f"tool:{CHILD_A}:inv-x1", f"tool:{CHILD_B}:inv-x2"}
    items = {f"item:{parent_ref}:{index}:{side}" for index in range(4) for side in ("call", "output")}
    items |= {f"item:{ref}:0:{side}" for ref in (first_ref, second_ref) for side in ("call", "output")}
    requests = {f"inference:{PARENT}:{index}" for index in range(3)}
    requests |= {f"inference:{CHILD_A}:0", f"inference:{CHILD_B}:0"}
    delegations = {f"delegation:tool:{PARENT}:inv-d1", f"delegation:tool:{PARENT}:inv-d2"}

    graph = reduce_run(fixture_evidence())

    by_type = {kind: {node["id"] for node in kinds(graph, kind)} for kind in NODE_TYPES}
    assert by_type == {
        "ToolCall": tools, "ConversationItem": items, "InferenceCall": requests, "Delegation": delegations,
        "Compaction": set(),
    }
    assert [node["status"] for node in kinds(graph, "Delegation")] == ["error", "complete"]


def test_the_fixture_run_has_exactly_its_edges() -> None:
    parent_ref = refs()[0]
    first, second = (f"tool:{PARENT}:inv-{call}" for call in ("d1", "d2"))

    graph = reduce_run(fixture_evidence())

    assert {(edge["type"], edge["source"], edge["target"]) for edge in graph.edges} == {
        ("spawn", first, f"delegation:{first}"), ("spawn", second, f"delegation:{second}"),
        ("task", f"delegation:{first}", f"inference:{CHILD_A}:0"),
        ("task", f"delegation:{second}", f"inference:{CHILD_B}:0"),
        ("result", f"delegation:{first}", f"item:{parent_ref}:2:output"),
        ("result", f"delegation:{second}", f"item:{parent_ref}:3:output"),
        ("close", f"delegation:{first}", first), ("close", f"delegation:{second}", second),
        ("retry", f"delegation:{first}", f"delegation:{second}"),
    }
    assert {edge["type"] for edge in graph.edges} == set(EDGE_TYPES)
    assert gaps(graph) == set()


def test_every_node_has_a_raw_reference_to_a_record_that_exists() -> None:
    evidence = fixture_evidence()
    known = {f"events.db/events/{row.row_id}" for row in evidence.rows}
    known |= {f"crew_trace/{trace.ref}/{index}" for trace in evidence.traces for index in range(len(trace.entries))}

    graph = reduce_run(evidence)

    assert all(node["raw"] and set(node["raw"]) <= known for node in graph.nodes)
    call = next(node for node in graph.nodes if node["id"] == f"tool:{PARENT}:inv-c1")
    assert call["raw"] == ["events.db/events/1", "events.db/events/2", f"crew_trace/{refs()[0]}/0"]
    assert call["inference"] == f"inference:{PARENT}:0"


def test_the_same_evidence_gives_the_same_bytes_in_any_order() -> None:
    evidence = fixture_evidence()
    turned = dataclasses.replace(evidence, rows=evidence.rows[::-1], traces=evidence.traces[::-1])

    body = reduce_run(evidence).to_bytes()

    assert reduce_run(evidence).to_bytes() == body
    assert reduce_run(turned).to_bytes() == body
    decoded = json.loads(body)
    assert decoded["schema_version"] == 1 and decoded["run"] == PARENT
    assert [node["id"] for node in decoded["nodes"]] == sorted(node["id"] for node in decoded["nodes"])
    assert set(decoded["gap_meanings"]) == ALWAYS


# -- what the model saw, and what it did not ----------------------------------------------------------------------


@pytest.mark.parametrize("case", ["delivered", "rows-only"])
def test_a_runtime_only_output_never_becomes_an_item(case: str) -> None:
    rows = pair(1, PARENT, "c1", "search", 0)
    if case == "rows-only":
        graph = reduce_run(RunEvidence(identity=PARENT, rows=rows))
        assert kinds(graph, "ConversationItem") == []
        assert gaps(graph) == {("run_without_trace", PARENT)}
        return
    entry = {
        "name": "search", "arguments": {}, "id": "c1", "timestamp": 1.0, "output": "", "is_error": False,
        "output_chars": 90, "output_truncated": True, "source_chars": 12345, "delivery": {"status": "offloaded"},
    }
    graph = one_run([entry], *rows)
    assert [node["role"] for node in kinds(graph, "ConversationItem")] == ["tool_call"]
    assert gaps(graph) == {("output_elided", f"crew_trace/{'f' * 64}/0")}
    [call] = kinds(graph, "ToolCall")
    assert call["status"] == "completed" and call["runtime_output_chars"] == 12345


def test_an_item_is_the_text_the_model_received() -> None:
    graph = one_run(json.loads(trace_blob(("c1", "search", {"q": 1}, "two hits"))), *pair(1, PARENT, "c1", "search", 0))

    output = next(node for node in kinds(graph, "ConversationItem") if node["role"] == "tool_result")

    assert output["sha256"] == hashlib.sha256(b"two hits").hexdigest()
    assert (output["chars"], output["complete"]) == (8, True)


def test_a_crew_summary_is_an_edge_and_not_an_item() -> None:
    execution = {
        "status": "done", "output_summary": "RUNTIME SUMMARY", "finished_at": 3.0, "tool_trace_ref": None,
    }
    graph = reduce_run(RunEvidence(
        identity="session",
        rows=pair(1, CHILD_A, "x1", "read_file", 0, item="kid"),
        items=(WorkItem("session", None, "crew_session"), WorkItem("kid", "session", "task", execution)),
    ))

    session, kid = "delegation:item:session", "delegation:item:kid"
    assert edges(graph, "spawn") == [(session, kid)]
    assert edges(graph, "task") == [(kid, f"inference:{CHILD_A}:0")]
    assert edges(graph, "result") == edges(graph, "close") == [(kid, session)]
    assert kinds(graph, "ConversationItem") == []
    assert b"RUNTIME SUMMARY" not in graph.to_bytes()


@pytest.mark.parametrize(("summary", "expected"), [("", 1), (None, 0), (7, 0)], ids=["empty", "absent", "malformed"])
def test_an_empty_crew_summary_is_a_recorded_result(summary: Any, expected: int) -> None:
    execution = {"status": "done", "output_summary": summary, "finished_at": 3.0}
    graph = reduce_run(RunEvidence(
        identity="session", items=(WorkItem("session"), WorkItem("kid", "session", "task", execution)),
    ))

    assert len(edges(graph, "result")) == expected
    assert edges(graph, "close") == [("delegation:item:kid", "delegation:item:session")]
    assert kinds(graph, "ConversationItem") == []


def test_two_runs_of_one_crew_child_are_not_called_a_retry() -> None:
    graph = reduce_run(RunEvidence(
        identity="session",
        rows=(*pair(1, CHILD_A, "x1", "t", 0, item="kid"), *pair(3, CHILD_B, "x2", "t", 0, item="kid")),
        items=(WorkItem("session"), WorkItem("kid", "session", "task", {"status": "done"})),
    ))

    assert ("run_role_unrecorded", "delegation:item:kid") in gaps(graph)
    assert edges(graph, "retry") == []


# -- retry --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("failed", "second_iteration", "second_args", "expected"), [
    (True, 1, {"q": 1}, 1),
    (False, 1, {"q": 1}, 0),
    (True, 0, {"q": 1}, 0),
    (True, 1, {"q": 2}, 0),
], ids=["failed-then-same", "worked-then-same", "same-iteration", "other-arguments"])
def test_retry_is_a_failed_call_made_again_later(
    failed: bool, second_iteration: int, second_args: dict[str, Any], expected: int,
) -> None:
    entries = json.loads(trace_blob(("c1", "search", {"q": 1}, "no"), ("c2", "search", second_args, "yes")))
    graph = one_run(
        entries, *pair(1, PARENT, "c1", "search", 0, failed=failed), *pair(3, PARENT, "c2", "search", second_iteration),
    )

    assert len(edges(graph, "retry")) == expected


# -- partial evidence ---------------------------------------------------------------------------------------------


def _gap_case(name: str) -> tuple[RunGraph, tuple[str, str]]:
    start, end = pair(1, PARENT, "c1", "search", 0)
    [entry] = json.loads(trace_blob(("c1", "search", {}, "text")))
    raw, node = f"crew_trace/{'f' * 64}/0", f"tool:{PARENT}:inv-c1"
    if name == "no-end":
        return one_run([entry], start), ("completion_missing", node)
    if name == "no-start":
        return one_run([entry], end), ("start_missing", node)
    if name == "no-iteration":
        bare = ToolRow(1, start.event, {**start.data, "iteration": None})
        return one_run([entry], bare, end), ("iteration_unrecorded", node)
    if name == "no-result":
        return one_run([{key: entry[key] for key in ("name", "arguments", "id")}], start, end), ("result_not_recorded", raw)
    if name == "truncated":
        return one_run([{**entry, "output_truncated": True}], start, end), ("output_truncated", raw)
    if name == "ambiguous":
        return one_run([entry, entry], start, end), ("ambiguous_call_id", raw)
    if name == "partial-trace":
        return one_run([entry], start, end, *pair(3, PARENT, "c2", "search", 1)), ("run_without_trace", PARENT)
    if name == "budget":
        spent = ToolRow(3, "tool_record_budget_exhausted", {"run_id": PARENT})
        return one_run([entry], start, end, spent), ("record_budget_exhausted", PARENT)
    if name == "parent-item":
        child = WorkItem("kid", "gone", "task")
        return reduce_run(RunEvidence(identity="kid", items=(child,))), ("parent_item_outside_graph", "delegation:item:kid")
    assert name == "lost-parent"
    rows = pair(1, PARENT, "c1", "search", 0, parent=(CHILD_A, "gone"))
    return one_run([entry], *rows), ("parent_outside_graph", PARENT)


@pytest.mark.parametrize("name", [
    "no-end", "no-start", "no-iteration", "no-result", "truncated", "ambiguous", "partial-trace", "budget", "lost-parent",
    "parent-item",
])
def test_each_gap_is_named_and_the_graph_still_stands(name: str) -> None:
    graph, expected = _gap_case(name)

    assert expected in gaps(graph)
    assert graph.found and all(gap["code"] in GAP_MEANINGS for gap in graph.gaps)
    assert {edge["type"] for edge in graph.edges} == set(), "no edge is guessed from partial evidence"


@pytest.mark.parametrize(("other_calls", "owners_known", "code"), [
    ({"c1"}, True, "trace_ambiguous"),
    ({"c1", "c9"}, True, None),
    (set(), False, "trace_owner_unproven"),
], ids=["whole", "partial", "cut"])
def test_a_trace_claimed_outside_the_graph_is_linked_to_no_run(
    other_calls: set[str], owners_known: bool, code: str | None,
) -> None:
    trace = stored(trace_blob(("c1", "search", {"q": 1}, "two hits")))
    graph = reduce_run(RunEvidence(
        identity=PARENT, rows=pair(1, PARENT, "c1", "search", 0), traces=(trace,),
        claims={PARENT: frozenset({"c1"}), CHILD_A: frozenset(other_calls)}, owners_known=owners_known,
    ))

    owner = PARENT if code is None else None
    assert [node["run"] for node in kinds(graph, "ConversationItem")] == [owner, owner]
    unlinked = {("run_without_trace", PARENT), (str(code), f"crew_trace/{trace.ref}")}
    assert gaps(graph) == (set() if code is None else unlinked)


@pytest.mark.parametrize(("owners_known", "code"), [
    (True, "trace_without_run"), (False, "trace_owner_unproven"),
], ids=["searched", "not-searched"])
def test_a_trace_without_a_claimant_says_whether_all_were_asked(owners_known: bool, code: str) -> None:
    trace = stored(trace_blob(("c1", "search", {"q": 1}, "two hits")))

    graph = reduce_run(RunEvidence(identity=trace.ref, traces=(trace,), owners_known=owners_known))

    assert gaps(graph) == {(code, f"crew_trace/{trace.ref}")}


@pytest.mark.parametrize("entries", [
    [None, 7, "text", []],
    [{}],
    [{"id": ["c1"], "name": 3, "arguments": "x", "output": 5}],
    [{"id": "c1", "name": "search", "arguments": {"n": float("nan")}, "output": "\ud800"}],
    [{"id": "c1", "name": "delegate_task", "arguments": {}, "output": "{'stopped_reason': "}],
    [{"tool_digest": "d", "operation_id": "o", "attempt_id": "a", "is_error": True}],
], ids=["not-objects", "empty", "wrong-types", "odd-values", "cut-outcome", "strict"])
def test_malformed_entries_reduce_to_gaps(entries: list[Any]) -> None:
    rows = (ToolRow(1, "tool_started", {}), ToolRow(2, "tool_invoked", {"run_id": 5}), *pair(3, PARENT, "c1", "search", 0))

    graph = one_run(entries, *rows)

    assert ("record_unreadable", "events.db/events/1") in gaps(graph)
    assert ("record_unreadable", "events.db/events/2") in gaps(graph)
    assert json.loads(graph.to_bytes())["run"] == PARENT


def test_no_evidence_is_a_graph_with_one_gap() -> None:
    graph = reduce_run(RunEvidence(identity="nothing"))

    assert not graph.found
    assert [dict(gap) for gap in graph.gaps] == [{"code": "no_evidence", "subject": "nothing"}]


def test_a_run_of_thousands_of_rows_is_reduced_whole() -> None:
    count = 2500
    rows = [row for index in range(count) for row in pair(2 * index + 1, PARENT, f"c{index}", "search", index)]
    entries = json.loads(trace_blob(*((f"c{index}", "search", {"n": index}, "ok") for index in range(count))))

    graph = one_run(entries, *rows)

    assert len(graph.nodes) == 4 * count
    assert gaps(graph) == set()
```

### T-2: new file `tests/test_ad1329_run_evidence.py`

```python
"""AD-1329 (#1531): real stores, the route, the CLI, and the one test that crosses parent, delegate and child."""

from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import probos.__main__ as cli
from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.cognitive import run_evidence
from probos.cognitive.crew_executor import _build_execution_evidence
from probos.cognitive.run_evidence import RunEvidenceReader, open_read_only, reduce_stored_run
from probos.cognitive.run_reducer import RunGraph, ToolRow, reduce_run
from probos.config import SystemConfig
from probos.routers import traces as traces_router
from probos.routers.deps import get_runtime
from probos.storage.sqlite_factory import default_factory
from probos.substrate.event_log import EventLog
from probos.tools.executor import _retained_metadata, tool_call_scope
from probos.workforce import _SCHEMA as WORKFORCE_SCHEMA
from probos.workforce import WorkItem, WorkItemStore
from tests.test_ad1191_delegation_wire import _calls, _finding, _LLM, _parent, _runtime, _text, _use
from tests.test_ad1329_run_reducer import (
    CHILD_A,
    CHILD_B,
    PARENT,
    edges,
    fixture_blobs,
    fixture_evidence,
    gaps,
    kinds,
    pair,
    refs,
    trace_blob,
)


async def _write_rows(data: Path, rows: tuple[ToolRow, ...]) -> None:
    log = EventLog(db_path=data / "events.db")
    await log.start()
    try:
        for row in rows:
            assert await log.log(category="tool", event=row.event, data=dict(row.data)) == row.row_id
    finally:
        await log.stop()


async def _write_blobs(data: Path, blobs: tuple[bytes, ...], origin: str = "crew_trace") -> None:
    store = FilesystemAttachmentStore(data / "attachments")
    try:
        for blob in blobs:
            await store.write(
                content_hash=hashlib.sha256(blob).hexdigest(), blob=blob, mime="application/json", origin=origin,
            )
    finally:
        store.close()


async def _write_fixture(data: Path) -> None:
    data.mkdir(parents=True, exist_ok=True)
    await _write_rows(data, fixture_evidence().rows)
    await _write_blobs(data, fixture_blobs())


async def _write_items(data: Path, trace_ref: str | None = None, record: dict[str, Any] | None = None) -> None:
    """A CrewSession and its one child, in the product's own schema. ``record`` replaces the short execution record."""
    execution = record or {"status": "done", "output_summary": "done", "finished_at": 3.0, "tool_trace_ref": trace_ref}
    db = await default_factory.connect(str(data / "workforce.db"))
    try:
        await db.executescript(WORKFORCE_SCHEMA)
        for item_id, parent_id, work_type, metadata in (
            ("session", None, "crew_session", {}), ("kid", "session", "task", {"crew_execution": execution}),
        ):
            await db.execute(
                "INSERT INTO work_items (id, parent_id, work_type, created_at, updated_at, metadata) "
                "VALUES (?, ?, ?, 1.0, 1.0, ?)",
                (item_id, parent_id, work_type, json.dumps(metadata)),
            )
        await db.commit()
    finally:
        await db.close()


def _ref(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _item_runs(graph: RunGraph) -> set[str | None]:
    return {node["run"] for node in kinds(graph, "ConversationItem")}


async def _reduce(data: Path, identity: str) -> RunGraph:
    root = data / "attachments"
    store = FilesystemAttachmentStore(root) if root.is_dir() else None
    try:
        return await reduce_stored_run(identity, data_dir=data, attachments=store)
    finally:
        if store is not None:
            store.close()


async def _write_contested(data: Path) -> tuple[str, str]:
    """One crew run and two traces that both hold its one call. The child's record names the first."""
    first, second = (trace_blob(("x1", "read_file", {"path": "a.txt"}, text)) for text in ("one", "two"))
    await _write_rows(data, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(data, (first, second))
    await _write_items(data, _ref(first))
    return _ref(first), _ref(second)


async def _same_on_every_entry(data: Path, entries: tuple[str, ...]) -> RunGraph:
    """The one graph that all these lookups of the same work give."""
    graphs = [await _reduce(data, identity) for identity in entries]
    for identity, graph in zip(entries, graphs, strict=True):
        assert (graph.nodes, graph.edges, graph.gaps) == (graphs[0].nodes, graphs[0].edges, graphs[0].gaps), identity
    return graphs[0]


# -- the reader ---------------------------------------------------------------------------------------------------


async def test_the_reader_gives_the_fixture_graph_from_real_stores(tmp_path: Path) -> None:
    await _write_fixture(tmp_path)

    graph = await _reduce(tmp_path, PARENT)

    assert graph.to_bytes() == reduce_run(fixture_evidence()).to_bytes()


async def test_a_trace_ref_finds_the_same_run(tmp_path: Path) -> None:
    await _write_fixture(tmp_path)

    graph = await _reduce(tmp_path, refs()[0])

    expected = reduce_run(fixture_evidence())
    assert (graph.nodes, graph.edges, graph.gaps) == (expected.nodes, expected.edges, expected.gaps)


async def test_a_child_run_names_its_parent_as_outside_the_graph(tmp_path: Path) -> None:
    await _write_fixture(tmp_path)

    graph = await _reduce(tmp_path, CHILD_A)

    assert {node["run"] for node in graph.nodes} == {CHILD_A}
    assert gaps(graph) == {("parent_outside_graph", CHILD_A)}


async def test_a_crew_session_id_gives_its_children(tmp_path: Path) -> None:
    blob = trace_blob(("x1", "read_file", {"path": "a.txt"}, "one"))
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(tmp_path, (blob,))
    await _write_items(tmp_path, _ref(blob))

    graph = await _reduce(tmp_path, "session")

    assert edges(graph, "task") == [("delegation:item:kid", f"inference:{CHILD_A}:0")]
    assert [node["run"] for node in kinds(graph, "ConversationItem")] == [CHILD_A, CHILD_A]
    assert gaps(graph) == set()


@pytest.mark.parametrize("count", [1, 2], ids=["one-trace", "two-traces"])
async def test_every_entry_gives_the_same_answer(tmp_path: Path, count: int) -> None:
    """A run id, each trace ref, the session and the child: one ownership rule and the same work items."""
    blobs = tuple(trace_blob(("x1", "read_file", {"path": "a.txt"}, text)) for text in ("one", "two")[:count])
    named = [_ref(blob) for blob in blobs]
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(tmp_path, blobs)
    await _write_items(tmp_path, named[0])

    graphs = {identity: await _reduce(tmp_path, identity) for identity in (CHILD_A, *named, "session", "kid")}

    ambiguous = {("trace_ambiguous", f"crew_trace/{ref}") for ref in named} | {("run_without_trace", CHILD_A)}
    first = graphs[CHILD_A]
    for identity, graph in graphs.items():
        assert (graph.nodes, graph.edges, graph.gaps) == (first.nodes, first.edges, first.gaps), identity
    assert gaps(first) == (set() if count == 1 else ambiguous)
    assert _item_runs(first) == {CHILD_A if count == 1 else None}
    session, kid = "delegation:item:session", "delegation:item:kid"
    assert edges(first, "spawn") == [(session, kid)]
    assert edges(first, "task") == [(kid, f"inference:{CHILD_A}:0")]
    assert edges(first, "result") == edges(first, "close") == [(kid, session)]


async def test_a_trace_two_runs_claim_is_linked_to_neither(tmp_path: Path) -> None:
    blob = trace_blob(("c1", "search", {}, "text"))
    await _write_rows(tmp_path, (*pair(1, PARENT, "c1", "search", 0), *pair(3, CHILD_A, "c1", "search", 0)))
    await _write_blobs(tmp_path, (blob,))

    for identity in (PARENT, CHILD_A, _ref(blob)):
        graph = await _reduce(tmp_path, identity)
        assert ("trace_ambiguous", f"crew_trace/{_ref(blob)}") in gaps(graph), identity
        assert _item_runs(graph) == {None}, identity


async def test_a_trace_of_many_calls_finds_its_run_by_any_of_them(tmp_path: Path) -> None:
    blob = trace_blob(*((f"t{index:03d}", "search", {"n": index}, "ok") for index in range(501)))
    await _write_rows(tmp_path, pair(1, PARENT, "t500", "search", 0))
    await _write_blobs(tmp_path, (blob,))

    graph = await _reduce(tmp_path, _ref(blob))

    assert _item_runs(graph) == {PARENT}
    assert {code for code, _ in gaps(graph)} == {"tool_call_unrecorded"}


async def test_a_trace_finds_its_run_among_many_runs_that_share_a_call_id(tmp_path: Path) -> None:
    rows = [
        row for index in range(64) for row in (
            *pair(4 * index + 1, f"older{index}", "shared", "search", 0),
            *pair(4 * index + 3, f"older{index}", f"other{index}", "search", 0),
        )
    ]
    blob = trace_blob(("shared", "search", {}, "text"))
    await _write_rows(tmp_path, (*rows, *pair(257, "target", "shared", "search", 0)))
    await _write_blobs(tmp_path, (blob,))

    for identity in (_ref(blob), "target"):
        graph = await _reduce(tmp_path, identity)
        assert _item_runs(graph) == {"target"} and gaps(graph) == set(), identity


async def test_a_cut_owner_search_links_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blob = trace_blob(("c1", "search", {}, "text"))
    await _write_rows(tmp_path, (
        *pair(1, PARENT, "c1", "search", 0),
        *pair(3, CHILD_A, "c1", "search", 0), *pair(5, CHILD_A, "x1", "search", 0),
        *pair(7, CHILD_B, "c1", "search", 0), *pair(9, CHILD_B, "x2", "search", 0),
    ))
    await _write_blobs(tmp_path, (blob,))
    monkeypatch.setattr(run_evidence, "MAX_ROWS", 2)  # the run's own two rows fit; the five pairs do not

    cut = {("limit_reached", "trace owners"), ("trace_owner_unproven", f"crew_trace/{_ref(blob)}")}
    by_run, by_ref = await _reduce(tmp_path, PARENT), await _reduce(tmp_path, _ref(blob))
    assert gaps(by_run) == cut | {("run_without_trace", PARENT)} and _item_runs(by_run) == {None}
    assert gaps(by_ref) == cut and _item_runs(by_ref) == {None}


async def test_a_cut_trace_search_links_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A trace at hand counts against the bound, so every entry reaches it at the same number of traces."""
    blob = trace_blob(("x1", "read_file", {"path": "a.txt"}, "one"))
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(tmp_path, (blob, trace_blob(("z9", "search", {}, "later"))))
    await _write_items(tmp_path, _ref(blob))
    entries = (CHILD_A, _ref(blob), "session", "kid")

    monkeypatch.setattr(run_evidence, "MAX_TRACES", 1)
    cut = await _same_on_every_entry(tmp_path, entries)
    monkeypatch.setattr(run_evidence, "MAX_TRACES", 2)
    whole = await _same_on_every_entry(tmp_path, entries)

    assert gaps(cut) == {
        ("limit_reached", "attachments"), ("trace_owner_unproven", f"crew_trace/{_ref(blob)}"),
        ("run_without_trace", CHILD_A),
    }
    assert _item_runs(cut) == {None}
    assert gaps(whole) == set() and _item_runs(whole) == {CHILD_A}


async def test_an_owner_search_without_a_claimant_says_it_proved_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    blob = trace_blob(("c1", "search", {}, "text"))
    unproven = ("trace_owner_unproven", f"crew_trace/{_ref(blob)}")
    await _write_blobs(tmp_path, (blob,))

    no_rows = await _reduce(tmp_path, _ref(blob))
    assert gaps(no_rows) == {("store_unavailable", "events.db"), unproven}

    await _write_rows(tmp_path, (
        *pair(1, PARENT, "c1", "search", 0), *pair(3, PARENT, "x1", "search", 0), *pair(5, CHILD_A, "c1", "search", 0),
    ))
    monkeypatch.setattr(run_evidence, "MAX_ROWS", 2)  # both pairs of the partial claimant; the owner is the third
    cut = await _reduce(tmp_path, _ref(blob))
    assert gaps(cut) == {("limit_reached", "trace owners"), unproven}
    assert _item_runs(cut) == {None}


@pytest.mark.parametrize("damage", [None, b"{", b"{}"], ids=["removed", "not-json", "not-a-trace"])
async def test_a_trace_that_cannot_be_read_withholds_the_owner(tmp_path: Path, damage: bytes | None) -> None:
    named, other = await _write_contested(tmp_path)
    file = tmp_path / "attachments" / f"{other}.json"
    if damage is None:
        file.unlink()
    else:
        file.write_bytes(damage)

    graph = await _same_on_every_entry(tmp_path, (CHILD_A, named, "session", "kid"))

    assert gaps(graph) == {
        ("trace_unreadable", f"crew_trace/{other}"), ("trace_owner_unproven", f"crew_trace/{named}"),
        ("run_without_trace", CHILD_A),
    }
    assert _item_runs(graph) == {None}


async def test_a_named_trace_that_is_gone_withholds_the_owner(tmp_path: Path) -> None:
    """The store removed blob and index entry. The child's record still says that the trace existed."""
    named, other = await _write_contested(tmp_path)
    store = FilesystemAttachmentStore(tmp_path / "attachments")
    try:
        assert await store.unlink(named)
    finally:
        store.close()

    graph = await _same_on_every_entry(tmp_path, (CHILD_A, other, "session", "kid"))

    assert gaps(graph) == {
        ("trace_unreadable", f"crew_trace/{named}"), ("trace_owner_unproven", f"crew_trace/{other}"),
        ("run_without_trace", CHILD_A),
    }
    assert _item_runs(graph) == {None}


@pytest.mark.parametrize("case", ["damaged", "gone", "rewritten"])
async def test_an_index_that_lost_a_trace_hides_no_claim(tmp_path: Path, case: str) -> None:
    named, other = await _write_contested(tmp_path)
    whole = (await _reduce(tmp_path, CHILD_A)).to_bytes()
    index = tmp_path / "attachments" / ".index.json"
    if case == "gone":
        index.unlink()
    else:
        index.write_text("{", encoding="utf-8")
    if case == "rewritten":  # the next write makes the short index a valid file, and no later instance can tell
        await _write_blobs(tmp_path, (trace_blob(("z9", "search", {}, "later")),))
        assert len(json.loads(index.read_text(encoding="utf-8"))) == 1

    graph = await _same_on_every_entry(tmp_path, (CHILD_A, named, other, "session", "kid"))

    assert graph.to_bytes() == whole
    assert gaps(graph) == {
        ("trace_ambiguous", f"crew_trace/{named}"), ("trace_ambiguous", f"crew_trace/{other}"),
        ("run_without_trace", CHILD_A),
    }


@pytest.mark.parametrize("case", ["older", "other-origin"])
async def test_a_trace_the_search_does_not_list_is_linked_to_no_run(tmp_path: Path, case: str) -> None:
    blob = trace_blob(("c1", "search", {}, "text"))
    rows = pair(1, PARENT, "c1", "search", 0)
    await _write_blobs(tmp_path, (blob,))
    if case == "older":
        later = time.time() + 3600
        rows = tuple(ToolRow(row.row_id, row.event, {**row.data, "timestamp": later}) for row in rows)
    else:
        await _write_blobs(tmp_path, (blob,), origin="chat_attachment")  # the index keeps the more durable origin
    await _write_rows(tmp_path, rows)

    by_run, by_ref = await _reduce(tmp_path, PARENT), await _reduce(tmp_path, _ref(blob))

    unlinked = {("run_without_trace", PARENT)}
    assert gaps(by_run) == unlinked
    assert gaps(by_ref) == unlinked | {
        ("trace_unlisted", f"crew_trace/{_ref(blob)}"), ("trace_owner_unproven", f"crew_trace/{_ref(blob)}"),
    }
    assert _item_runs(by_ref) == {None}


@pytest.mark.parametrize("case", ["no-store", "folder-gone"])
async def test_a_store_that_cannot_be_listed_proves_no_owner(tmp_path: Path, case: str) -> None:
    await _write_rows(tmp_path, pair(1, PARENT, "c1", "search", 0))
    store = FilesystemAttachmentStore(tmp_path / "attachments")
    try:
        (tmp_path / "attachments").rmdir()
        attachments = store if case == "folder-gone" else None
        evidence = await RunEvidenceReader(data_dir=tmp_path, attachments=attachments).collect(PARENT)
    finally:
        store.close()

    assert evidence.gaps == (("store_unavailable", "attachments"),)
    assert evidence.owners_known is False


async def test_the_store_names_the_blobs_its_index_does_not_hold(tmp_path: Path) -> None:
    kept, lost, undated = fixture_blobs()
    await _write_blobs(tmp_path, (kept, lost, undated))
    root = tmp_path / "attachments"
    index = json.loads((root / ".index.json").read_text(encoding="utf-8"))
    del index[_ref(lost)]
    index[_ref(undated)]["written_at"] = "unknown"
    (root / ".index.json").write_text(json.dumps(index), encoding="utf-8")
    (root / f"{'e' * 64}.png").write_bytes(b"another type")

    store = FilesystemAttachmentStore(root)
    try:
        named = await store.list_unindexed("application/json")
        listed = await store.list_by_origin("crew_trace")
    finally:
        store.close()

    assert {ref for ref, _ in named} == {_ref(lost), _ref(undated)}
    assert [ref for ref, _ in listed] == [_ref(kept)]


async def test_an_item_nobody_holds_is_a_gap(tmp_path: Path) -> None:
    await _write_rows(tmp_path, pair(1, PARENT, "c1", "search", 0, item="gone"))
    await _write_blobs(tmp_path, (trace_blob(("c1", "search", {}, "text")),))
    await _write_items(tmp_path)

    graph = await _reduce(tmp_path, PARENT)

    assert gaps(graph) == {("work_item_unrecorded", "gone")}
    assert kinds(graph, "Delegation") == []


async def test_a_deleted_parent_item_is_a_gap_on_every_entry(tmp_path: Path) -> None:
    """The real store deletes the session. The child still records it as its parent, and every lookup says it is absent."""
    blob = trace_blob(("x1", "read_file", {"path": "a.txt"}, "one"))
    record = _build_execution_evidence(
        parent_id="session", child=WorkItem(id="kid", parent_id="session"), thread_id="thread", status="done",
        stopped_reason="complete", output="", tool_trace_ref=_ref(blob), artifact_refs=[], actual_tokens=0,
        started_at=1.0, finished_at=3.0, blocked_dependency_ids=[],
    )
    assert len(record) == 14 and record["output_summary"] == ""
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(tmp_path, (blob,))
    await _write_items(tmp_path, record=record)
    work = WorkItemStore(db_path=str(tmp_path / "workforce.db"), tick_interval=1000)
    await work.start()
    try:
        assert await work.delete_work_item("session")
    finally:
        await work.stop()

    graph = await _same_on_every_entry(tmp_path, (CHILD_A, _ref(blob), "kid", "session"))

    kid = "delegation:item:kid"
    assert gaps(graph) == {("parent_item_outside_graph", kid)}
    assert edges(graph, "task") == [(kid, f"inference:{CHILD_A}:0")]
    assert {edge["type"] for edge in graph.edges} == {"task"}, "no edge to a parent that is not there"
    assert _item_runs(graph) == {CHILD_A}


async def test_a_reached_item_limit_is_a_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_items(tmp_path)
    monkeypatch.setattr(run_evidence, "MAX_ITEMS", 1)

    graph = await _reduce(tmp_path, CHILD_A)

    assert ("limit_reached", "workforce.db") in gaps(graph)
    assert [node["id"] for node in kinds(graph, "Delegation")] == ["delegation:item:kid"]


async def test_no_stored_byte_changes(tmp_path: Path) -> None:
    await _write_fixture(tmp_path)

    def snapshot() -> dict[str, bytes]:
        sidecars = ("-wal", "-shm")  # any reader of a WAL database may create these (BF-906)
        return {
            str(path.relative_to(tmp_path)): path.read_bytes()
            for path in tmp_path.rglob("*") if path.is_file() and not path.name.endswith(sidecars)
        }

    before = snapshot()
    for identity in (PARENT, refs()[0], "no-such-run"):
        await _reduce(tmp_path, identity)

    assert snapshot() == before and len(before) >= 4


async def test_the_readers_connection_refuses_a_write(tmp_path: Path) -> None:
    await _write_rows(tmp_path, fixture_evidence().rows)
    connection = await open_read_only(str(tmp_path / "events.db"))
    try:
        with pytest.raises(sqlite3.OperationalError):
            await connection.execute("DELETE FROM events")
    finally:
        await connection.close()


async def test_missing_stores_are_gaps_and_nothing_is_created(tmp_path: Path) -> None:
    graph = await _reduce(tmp_path, PARENT)

    assert gaps(graph) == {
        ("no_evidence", PARENT), ("store_unavailable", "events.db"), ("store_unavailable", "workforce.db"),
    }
    assert list(tmp_path.iterdir()) == []


async def test_a_file_that_is_no_database_is_a_gap(tmp_path: Path) -> None:
    (tmp_path / "events.db").write_bytes(b"not a database, and long enough to be read as a header " * 4)

    graph = await _reduce(tmp_path, PARENT)

    assert ("store_unavailable", "events.db") in gaps(graph)


async def test_a_reached_limit_is_a_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    await _write_fixture(tmp_path)
    monkeypatch.setattr(run_evidence, "MAX_ROWS", 3)

    graph = await _reduce(tmp_path, PARENT)

    assert graph.found
    assert ("limit_reached", "events.db") in gaps(graph)


# -- the links a row gains ----------------------------------------------------------------------------------------


def _row_data(run: str) -> dict[str, Any]:
    return _retained_metadata({"agent_id": "agent", "tool_id": "search", "context": {"_agentic_run_id": run}})


def test_a_row_without_a_scope_has_the_keys_it_always_had() -> None:
    assert set(_row_data("run")) == {
        "invocation_id", "agent_id", "tool_id", "thread_id", "work_item_id", "run_id", "iteration",
    }


def test_a_delegated_scope_names_its_call_and_its_parent() -> None:
    with tool_call_scope("outer", "call-1", delegated=False):
        with tool_call_scope("inner", "call-2", delegated=True):
            data = _row_data("inner")
        restored = _row_data("outer")

    assert (data["tool_call_id"], data["parent_run_id"], data["parent_tool_call_id"]) == ("call-2", "outer", "call-1")
    assert restored["tool_call_id"] == "call-1" and "parent_run_id" not in restored


def test_an_enclosing_scope_is_no_parent_for_a_run_that_was_not_delegated() -> None:
    with tool_call_scope("outer", "call-1", delegated=False), tool_call_scope("inner", "call-2", delegated=False):
        data = _row_data("inner")

    assert data["tool_call_id"] == "call-2" and "parent_run_id" not in data


def test_a_stale_scope_names_nothing_for_another_run() -> None:
    with tool_call_scope("outer", "call-1", delegated=False):
        data = _row_data("another")

    assert "tool_call_id" not in data and "parent_run_id" not in data


async def test_a_real_parent_and_child_join_from_model_call_to_graph(tmp_path: Path) -> None:
    """Producer to consumer: the loop, ``delegate_task``, the durable hooks, both stores, the reader, the reducer."""
    task = {"task": "child task", "to": "Child"}
    llm = _LLM([
        _calls(_use("publish_finding", _finding("One"), "own-1"), _use("publish_finding", _finding("Two"), "own-2")),
        _calls(_use("delegate_task", task, "ask-1")),
        _calls(_use("publish_finding", _finding("Three"), "kid-1")),
        RuntimeError("the child's provider failed"),
        _calls(_use("delegate_task", task, "ask-2")),
        _calls(_use("publish_finding", _finding("Four"), "kid-2")),
        _text("child answer"),
        _text("parent completed"),
    ])
    runtime = _runtime(tmp_path / "ship", llm)
    data = tmp_path / "data"
    data.mkdir()
    runtime.attachment_store = FilesystemAttachmentStore(data / "attachments")
    runtime.event_log = EventLog(db_path=data / "events.db")
    await runtime.event_log.start()
    try:
        outcome = await _parent(runtime, llm)
    finally:
        await runtime.event_log.stop()
        runtime.attachment_store.close()
    assert not llm.responses and outcome.tool_trace_ref

    graph = await _reduce(data, outcome.tool_trace_ref)

    calls = {node["call_id"]: node["id"] for node in kinds(graph, "ToolCall")}
    assert set(calls) == {"own-1", "own-2", "ask-1", "ask-2", "kid-1", "kid-2"}
    first, second = f"delegation:{calls['ask-1']}", f"delegation:{calls['ask-2']}"
    assert [node["status"] for node in graph.nodes if node["id"] == first] == ["error"]
    assert edges(graph, "retry") == [(first, second)]
    runs = {node["call_id"]: node["run"] for node in kinds(graph, "ToolCall")}
    assert set(edges(graph, "task")) == {
        (first, f"inference:{runs['kid-1']}:{_iteration(graph, 'kid-1')}"),
        (second, f"inference:{runs['kid-2']}:{_iteration(graph, 'kid-2')}"),
    }
    assert len(set(runs.values())) == 3
    assert len(kinds(graph, "ConversationItem")) == 12
    assert gaps(graph) == set()


def _iteration(graph: RunGraph, call_id: str) -> int:
    [inference] = [node["inference"] for node in kinds(graph, "ToolCall") if node["call_id"] == call_id]
    return int(inference.rsplit(":", 1)[1])


# -- the route ----------------------------------------------------------------------------------------------------


def _client(data: Path, *, token: str = "") -> TestClient:
    app = FastAPI()
    app.include_router(traces_router.router)
    root = data / "attachments"
    runtime = SimpleNamespace(
        data_dir=data, config=SystemConfig(auth={"crew_scope_token": token}),
        attachment_store=FilesystemAttachmentStore(root) if root.is_dir() else None,
    )
    app.dependency_overrides[get_runtime] = lambda: runtime
    return TestClient(app)


def test_the_route_answers_the_reducers_bytes(tmp_path: Path) -> None:
    asyncio.run(_write_fixture(tmp_path))

    response = _client(tmp_path).get(f"/api/traces/runs/{PARENT}")

    assert response.status_code == 200
    assert response.content == reduce_run(fixture_evidence()).to_bytes()
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"].startswith("application/json")


def test_the_route_says_what_it_did_not_find(tmp_path: Path) -> None:
    response = _client(tmp_path).get("/api/traces/runs/no-such-run")

    assert response.status_code == 404
    assert "no_evidence" in {gap["code"] for gap in response.json()["gaps"]}


def test_the_route_refuses_a_bad_id_and_hides_a_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(tmp_path)
    assert client.get("/api/traces/runs/a%20b").status_code == 400

    async def broken(*args: Any, **kwargs: Any) -> RunGraph:
        raise RuntimeError("private detail")

    monkeypatch.setattr(traces_router, "reduce_stored_run", broken)
    response = client.get(f"/api/traces/runs/{PARENT}")
    assert response.status_code == 500 and "private detail" not in response.text


def test_the_route_needs_the_crew_token_when_one_is_set(tmp_path: Path) -> None:
    client = _client(tmp_path, token="secret")

    assert client.get(f"/api/traces/runs/{PARENT}").status_code == 401
    allowed = client.get(f"/api/traces/runs/{PARENT}", headers={"Authorization": "Bearer secret"})
    assert allowed.status_code == 404


# -- the CLI ------------------------------------------------------------------------------------------------------


def _run_cli(monkeypatch: pytest.MonkeyPatch, *argv: str) -> int:
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(asyncio, "set_event_loop_policy", lambda policy: None)
    monkeypatch.setattr(cli, "_load_config_with_fallback", lambda path: (SystemConfig(), None))
    monkeypatch.setattr("sys.argv", ["probos", *argv])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    return int(exited.value.code or 0)


def test_the_cli_prints_the_route_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    asyncio.run(_write_fixture(tmp_path))

    code = _run_cli(monkeypatch, "trace", "reduce", PARENT, "--data-dir", str(tmp_path))

    assert code == 0
    assert capsysbinary.readouterr().out == _client(tmp_path).get(f"/api/traces/runs/{PARENT}").content


def test_the_cli_exit_codes_for_nothing_found_and_a_bad_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PROBOS_DATA_DIR", str(tmp_path))

    assert _run_cli(monkeypatch, "trace", "reduce", "no-such-run") == 1
    assert json.loads(capsys.readouterr().out)["nodes"] == []
    assert _run_cli(monkeypatch, "trace", "reduce", "a b") == 2
    assert capsys.readouterr().out == ""
    assert list(tmp_path.iterdir()) == []
```

### U-K1: `PROGRESS.md` (commit C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1531 (YYYY-MM-DD), AD-1329 -- one stored run reads as one graph.**
- **Why.** What a run did was spread over tool rows, trace blobs and work items, and nothing joined them.
- **Change.** `probos trace reduce RUN` and `GET /api/traces/runs/{run}` give model requests, tool calls, what the model sent and received, and delegated children with their retries. RUN is a run id, a trace ref or a work item id. Every node names its raw record.
- **Links.** Tool rows now carry the model's call id, and in a delegated run the parent's run and call. Nothing else is written differently.
- **Gaps.** What was never recorded is listed as a gap: prompts and other model input, the final model request, compaction. Runs from before this change have no link to their trace.
- **Contract.** `prompts/ad-1329-run-reducer.md`. Tests: `tests/test_ad1329_run_reducer.py`, `tests/test_ad1329_run_evidence.py`.

```

### U-K2: `DECISIONS.md` (commit C2; the top of Era V)

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1531 -- AD-1329: a run is reduced from the evidence it already leaves (YYYY-MM-DD, #1531)
- **The rule.** Records are joined on equal recorded ids only. A missing link is a gap in the graph, never a guess and never an error.
- **Whose trace.** A trace belongs to a run only when it holds all the run's recorded calls and no other recorded run or stored trace makes the same claim. All recorded runs are asked, whatever id the reader was given. A search that was cut, or that met a trace it could not read, links nothing.
- **The attachment index is a hint.** After damage it starts empty and is saved again as a short, valid file. A reader that must see every blob also asks the store for the blobs its index does not hold.
- **Model-visible.** An item is what the model sent or received as the trace kept it. Lengths, delivery records and summaries are runtime facts.
- **No store.** The graph is computed on request; the same evidence gives the same bytes.
- **Two links were missing.** The model's call id on a tool row, and a delegated run's parent call. They travel in a context variable, because the invocation context is pinned byte for byte.
- **Retry** means a failed call made again in a later request with byte-equal arguments. Other wording is a new call.
- **Prompts stay unstored.** The graph reports them as unrecorded model input.

```

## 8. Verified Against Codebase (2026-12-27, `G:\tmp\bld-main-base3`)

Paths under `src/probos/` unless given.

| Claim | Evidence |
|---|---|
| Durable tool events, owner-written | `event_persistence.py:93-95, 110-112`; loop iteration not durable `:121` |
| Row keys; the start and end payloads | `tools/executor.py:1069-1077, 1298-1303, 1424-1427` |
| `_retained_metadata` keeps the first result for the pair | `executor.py:1060-1061, 1087-1088` |
| The scope pattern copied; imports present | `executor.py:24-27, 401-413` |
| A bounded id or `None` | `executor.py:100-110` |
| Dispatched runs write durable rows | `agentic_dispatch.py:3127-3130`; `executor.py:1553-1576` |
| Every loop run has `_agentic_run_id` | `agentic_loop.py:1609-1615`; passed on at `:1647-1649` |
| One executor call per tool call, in one method | `agentic_loop.py:2628-2635, 2784-2810` |
| Trace entry shape; `delivery`, `source_chars`; strict entries | `agentic_loop.py:546-566, 577-653` |
| A dict output is kept as `str(dict)` when it fits | `tool_call.py:433-446` |
| Trace blob origin and ref | `agentic_dispatch.py:4912-4919` |
| `ToolCallRequest` and `ToolCallResult` fields | `tool_call.py:670-686` |
| Delegate output, and its nested context of depth only | `tools/delegate_task_tool.py:468, 523-528, 580-585` |
| `stopped_reason` values | `tools/delegation_evidence.py:232-242` |
| `work_items` columns | `workforce.py:1396-1431` |
| Crew execution record | `crew_executor.py:1065-1080` |
| Read-only open; sidecar note | `storage/sqlite_factory.py:18-38` |
| `load_trace` never raises | `cognitive/trace_analysis.py:598-623` |
| The attachment store makes its folder; `write`, `close` | `attachments/filesystem_store.py:138-151, 199-210` |
| Attachments ignore `--data-dir` | `attachments/store.py:107-120`; `routers/chat.py:1093-1095` |
| Route pattern | `routers/traces.py:192, 231-301`; `routers/auth.py:31-72` |
| `runtime.data_dir`, `runtime.attachment_store` | `runtime.py:2273-2276, 2365-2373` |
| CLI anchors | `__main__.py:71, 4056, 4930-4932, 4993` |
| The loop's class is a known size debt on `lines` | `docs/development/architecture-baseline.yaml:665-672`; at most 13 methods, `tests/test_ad1324_srp_layout.py:84` |
| The pinned invocation context | `tests/test_ad1152_agentic_correlation.py:510-513, 679` |
| The pinned delegate context | `tests/test_ad1191_delegation_wire.py:557` |
| The pinned executor call site is by function, not line | `tests/test_ad1337_render_seam.py:674-675` |
| The seam test's helpers | `tests/test_ad1191_delegation_wire.py:141-150, 160-171, 218-280` |
| v1.1: `json_each(?)` over one JSON parameter is in use | `workforce.py:6486`; also `:4350, 4354` |
| v1.1: a crew record's `output_summary` is always written, and may be empty | `crew_executor.py:1073`; the round-1 probe `crew-outcome-12` |
| v1.1: a row's work item is the crew child's id | `tools/executor.py` `_retained_metadata`, key `_crew_work_item_id` or the recorder's provider |
| v1.1: traces are listed oldest first; a repeated write moves the time later | `attachments/filesystem_store.py:512-527, 360-375` |
| v1.1: rows are pruned after 7 days or 100,000 rows by default | `substrate/event_log.py:1337` |
| v1.1: `sys` is a module import of the CLI; a piped stdout is a text stream over a binary one | `__main__.py:25, 39-43` |
| v1.1: live trace count, more than 200 and at most 350 | Grep of `"origin": "crew_trace"` in the vessel's attachment index, read only: a match at offset 200, none at 350 |
| v1.2 (new base): a damaged index starts empty; a missing one too; entries that are no object are dropped | `attachments/filesystem_store.py:214-241` |
| v1.2: the next write saves that index as a valid file | `filesystem_store.py:361-379, 243-256` |
| v1.2: the folder is the store's source of truth | `filesystem_store.py:18-20` |
| v1.2: a write may move the origin to a more durable one; `list_by_origin` skips an entry without a usable time | `filesystem_store.py:128-136, 370-375, 520-525` |
| v1.2: blobs are `<sha>.<ext>` directly in the root | `filesystem_store.py:291-306` |
| v1.2: the store class spans 448 lines and has the trigger `methods` only | `filesystem_store.py:121-569`; `docs/development/architecture-baseline.yaml:315-322`; limits `scripts/check_architecture_principles.py:187-188` |
| v1.2: the protocol gained a method before in the same way | `attachments/store.py:81-94` (BF-918) |
| v1.2: `load_trace` gives `None` for missing, unreadable, not JSON, not a list | `cognitive/trace_analysis.py:598-623` |
| v1.2: the other readers of the index | `attachments/reaper.py:166, 211`; `routers/traces.py:160` |
| v1.2: tool rows hold bounded texts, finite numbers and a digest of the parameters | `tools/executor.py:1069-1077, 1280-1283, 1298-1303, 1424-1427` |
| v1.2: the vessel's index and folder agree | Grep counts, read only: 262 `application/json` entries, 249 of them `crew_trace`; 263 `*.json` files, one of them the index |
| v1.3: deleting a work item removes its row and leaves its children's `parent_id`; a public route calls it | `workforce.py:10868-10912`; `routers/workforce.py:814-822` |
| v1.3: the crew record's producer, 14 keys; an empty output gives an empty summary | `cognitive/crew_executor.py:1019-1080`; asserted by the round-3 probe `missing_recorded_parent_real_evidence.py` |
| v1.3: every write of an index entry sets origin and time; one method writes the file | `attachments/filesystem_store.py:361-379, 243-256` |
| v1.3: a read of one blob lists the whole folder | `attachments/filesystem_store.py:400-402` |

**Read only, not run:** every test and mutant count of v1.3. The measured times in 2.5 are the orchestrator's and the round-3 reviewer's.

**Read only, not run:** every test, mutant count and time of v1.2. The v1 and v1.1 results are the orchestrator's. I ran no pytest and imported nothing. The commit id of the base is the request's; git on that path was denied to me.

## 9. Absence Verified (2026-12-27)

| Claim | Run | Found | Holds |
|---|---|---|---|
| The new names are free | Grep `run_reducer\|run_evidence\|parent_tool_call_id\|tool_call_scope\|_cmd_trace` in `src, tests, scripts, config` | only `fault_run_evidence_invalid`, an error text | yes |
| No record joins a provider call id to a row | Read of both payload builders | neither writes the other's id | yes |
| Nothing else sets a run id for tool rows | Grep `_agentic_run_id` in `src/probos/*.py` | the loop writes it; the broker and executor read it; `turn_promotion.py` names a metadata key | yes |
| Compaction is not recorded | Grep `_fire_event` in `agentic_loop.py` | three sites, none for compaction | yes |
| No production writer of elastic attempts | Grep `ElasticCommissionService\(` | tests only | yes |
| No journal row per loop step | Grep `journal\.record\(` | 6 sites, none in the loop | yes |
| No test counts routes or CLI commands | Grep of the tests for route and command lists | `test_bf916_...` walks them; none has a number | yes, as far as a search shows |
| v1.2: the new names are free | Grep `unindexed\|trace_unlisted\|_named_traces` in `src, tests, scripts, config` | `unindexed_wavs` in the TTS inventory script and its tests; one comment; one test of the records index | yes |
| v1.2: one production implementation of the store, built in one place | Grep `FilesystemAttachmentStore\(` in `src/probos` | `routers/chat.py:1095` (U-4 adds the CLI) | yes |
| v1.2: no test pins the protocol's or the store's members or source text | Grep in the tests for `dir(`, `vars(`, `get_type_hints(`, `getsource(` on either name, for the two paths, and for `getsource\|ast.parse\|inspect.` in the nine store test files | the file-write census names the path by its writes; `test_bf918_attachment_io.py:283` parses `shutdown` only | yes, as far as a search shows. 161 test files hold a tree walk or census; your 35 source-scanning files cover them, not this search |
| v1.2: nothing rebuilds a lost index | Grep `list_by_origin\|_load_index\|_index` and a read of `reaper.py` | the reaper only lists and unlinks | yes |
| v1.3: the new gap code is free | Grep `parent_item_outside_graph` in `src, tests, scripts, config, ui/src` of the base | nothing | yes |
| v1.3: no product code writes an index entry without origin and time | Grep `\.index\.json` in `src, scripts, config`; Grep `_index\[`, `\._index\b` and `_save_index_sync` in `src/probos/attachments` | one entry writer (`filesystem_store.py:364`), one file writer (`:243`), one script that only reads (`tts_audio_inventory.py:225`) | yes |

## 10. License posture

No dependency is added, removed or upgraded. No third-party code, text or data is copied. The OpenAI Codex design below was read as a reference only. `THIRD_PARTY_LICENSES` does not change.

## 11. Prior Art and Blind Spots

- **Internal:** `docs/research/codex-harness-absorption.md` (the source of this issue); AD-1203 named the missing per-run link; AD-1224 gave the rows.
- **OpenAI Codex, [`rollout-trace`](https://github.com/openai/codex/tree/main/codex-rs/rollout-trace)** (reviewed 2026-12-21 per `reference-projects.md`, not overdue): keeps an ordered raw log and interprets it offline; conversation items come only from model-facing payloads. Adopted: that split, the item rule, raw references, explicit partial status. Adapted: its ids are stable within one replay; ours come from stored ids and hold across replays. Not adopted: a raw log of its own, since our stores exist.
- **OpenTelemetry GenAI [agent spans](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/gen-ai-agent-spans.md)**: model, tool and agent operations as nested spans. Considered, deferred: an export is telemetry, which the issue rules out.
- **Blind spots found while drafting:** a background task inherits the call scope and would name a false parent (guard, M8 and M9); some providers reuse short call ids across runs, so an equal id alone is not a link (whole-set and single-claim rule, M4, M5 and M17; v1 stated it and asked only the collected runs); a crew child's several runs look like retries and may be verification; the vessel ignores `--data-dir` for attachments.
- **Considered, later:** an index on the row's run id, if the query becomes slow; the per-run message digest, if unrecorded input must be shown by size.

## 12. Acceptance criteria

- [ ] The fixture run has exactly the expected nodes and edges, each with its raw reference; the real parent and child reduce the same way.
- [ ] A runtime-only output is never a `ConversationItem`.
- [ ] Two reductions are byte-identical, also from shuffled input, and the route and the CLI give the same bytes.
- [ ] A run id, a trace ref, a session id and a child id of the same work give the same nodes, edges and gaps, apart from the four differences stated in 2.4 and the runs and work items that a lookup does not collect (2.4, Work items; 2.7).
- [ ] A trace with a competing claim among the runs and traces asked (2.4) is linked to no run. After an incomplete search (the six cases of 2.4) no trace is linked and each one says so, whatever the entry.
- [ ] An attachment index that is unparseable, missing or short, or with entries dropped, gives the graph that a whole one gives, apart from the limits 2.7 states for unindexed blobs.
- [ ] A work item whose recorded parent is not in the graph has the gap `parent_item_outside_graph`, whatever the entry.
- [ ] Missing or partial evidence gives gaps; no exception and no guessed edge.
- [ ] No store changes: the snapshot is equal and the connection refuses a write.
- [ ] G1 to G4 and G6 equal their base results with no test edited. Each mutant is red; the control is not.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** SEARCH/REPLACE blocks: U-1 2, U-2 2, U-3 3, U-4 3, U-4b 1, U-5 1, U-6 1, U-K1 1, U-K2 1: 15, of which 13 in C1 and 2 in C2. New files 4 (U-N1, U-N2, T-1, T-2). Paths 15: C0 1 (this contract); C1 10 (8 product, 2 test); C2 4 (`PROGRESS.md`, `DECISIONS.md`, the ledger pair). Nodes: 39 + 43 = 82. Mutants 35 (M1 to M35), controls 1 (N1): 36 rows. M21 and M29 share one Old text, and M34 and M35 share another; each occurs once in the file. Placeholders: the date, twice.

## 13. Pull request paragraph and ending comment

> **#1531, AD-1329.** A stored run can now be read as one graph. `probos trace reduce RUN` and `GET /api/traces/runs/{run}` join the run's tool rows, its stored trace and its delegated children: which model request made which tool call, what the model sent and received, which child each delegation started, how it ended, and whether it was a retry. RUN is a run id, a trace ref or a work item id. Every node names the raw record it came from, and the same evidence always gives the same bytes. An item counts as model-visible only when it comes from what the model sent or received; a runtime-only output never does. What was never recorded is listed as a gap, including the prompts and other model input that ProbOS does not store. A trace is joined to a run only when no other claim on it was found and the search of the tool rows and stored traces for one was neither cut nor failed; otherwise the graph says why it is not joined. When work items could not be read, a trace that only they name is not searched, and a gap says that they were not read. For that search the attachment store can now list the blobs its index does not hold. Reading changes no store. Two links were missing, so tool rows now also carry the model's own call id and, in a delegated run, the parent's run and call. Runs from before this change show their tool calls and a gap where the trace link would be. No new store, setting, event type or screen.

Ending comment for #1531:

> AD-1329 is merged. The six acceptance lines are met: the sample run (a parent turn, two tool calls, a delegated child and its retry) gives exactly the expected graph, with a raw reference on every node; a runtime-only output never becomes a conversation item; two reductions are byte-identical; missing evidence gives named gaps; no store is changed by a read; the architecture check passes without a new exception.
>
> **To use it:** `probos trace reduce RUN`, or `GET /api/traces/runs/{run}`. RUN is a run id, a trace ref or a work item id.
>
> **On "model-visible means logged":** each run lists `model_input_unrecorded`, so the graph never claims to hold the whole request. Prompts are not stored. Compaction and the last model request of a run leave no record either, and are listed the same way.
>
> **Limits:** the links exist for runs made after this change. A run with more than 200 later traces, or searched past a trace that cannot be read, is shown without its trace link, and the graph says why. A run that called no tool leaves no tool row. Several runs of one crew child are listed without saying which was work, repair or verification.
>
> **Not part of this:** a screen for the graph, telemetry export, and elastic attempts, which #1335 adds when it records them.

## 14. Review brief (GPT Diff Reviewer): properties to verify

**Round six reviews the text of v1.5 only.** Execute P1 to P6 again and check each sentence in the table of Revision 5 against them. Execute the one sentence marked "read only" there: a run without any recorded call id claims nothing. Confirm that no other sentence in 2.1, 2.4, 2.7, 12, 13 or 14 contradicts them on what counts as a trace, what a JSON list can claim, or what counts toward the bound. The code is unchanged and is not under review. The other sentences of Revision 4, and the two items it marks "left alone", are settled. Properties 11 and 12 are the ones v1.5 touches.

1. The reducer does no I/O, reads no clock and logs nothing; the order of its input never reaches its bytes.
2. Every edge rests on equal recorded ids, or on the stated `retry` definition. A shared or partial claim links nothing, also when the other run is outside the graph. Ownership is decided in `_link_traces` only (2.4), and a run id, a trace ref, a session id and a child id of the same work give the same nodes, edges and gaps, apart from the four differences stated in 2.4 and the runs and work items that a lookup does not collect (2.4, Work items; 2.7).
3. A `ConversationItem` is built in one function, from a trace entry's request or kept output only.
4. `tool_call_id`, `parent_run_id` and `parent_tool_call_id` are the only new keys, absent without a scope. The invocation context, `extra_context`, the trace blob and strict rows are what they were on the base.
5. The scope is reset on every exit, also when the call raises or is cancelled, and parallel calls keep their own.
6. A run that was not delegated names no parent, whatever scope it inherited.
7. The reader opens both databases read-only, creates no file of its own, and turns every store failure into a gap.
8. Each limit of 2.5 is enforced and reported, and no lookup is cut anywhere else. `owners_known` is false in exactly the six cases of 2.4, each with its gap; then every trace has `trace_owner_unproven` and none is linked, with or without a claimant. The number of candidates does not depend on which trace is at hand.
9. The route checks authorization before storage and leaks no exception text. The CLI builds no attachment folder, and its stdout is the route's body byte for byte.
10. Work items come from the rows on every entry, with their recorded parents, inside the bound. An empty recorded crew summary gives a `result` edge and no item.
11. An attachment index that is unparseable, missing or short, or with entries dropped, changes no answer, apart from the limits 2.7 states for unindexed blobs. `list_unindexed` writes nothing, holds the store's lock during one folder listing, raises when the folder cannot be listed, and is asked before `list_by_origin`. The reaper, `GET /api/traces` and every other store method are what they were.
12. Section 2.7, and the four differences between entries at the end of the ownership rule in 2.4, state the accepted limits. Report them only if the code does more or less than it says. F6 to F8 of round 1 are recorded in the follow-up issue: do not report them again unless their reach is wider than injected-only. R3-F1 (an index entry that parses, with a wrong or missing origin or time) is declared in 2.7: do not report it again unless a product writer of such an entry is found. R5-F1 (after an index was lost, a JSON list with every recorded call id of a run competes with the run's own trace) and the case where such a list is the only claim are declared in 2.7: report them only if a list that lacks one of those ids competes or is linked.
13. A work item whose recorded parent is not in the graph has the gap `parent_item_outside_graph` on its own node, whatever the entry and the cause. A work item without a recorded parent never has it. The gap adds no node and no edge, and takes none away.
14. A rival trace that only the name in the run's own work item finds (its bytes are also stored under a more durable origin) withholds the link while `workforce.db` can be read: `trace_ambiguous`. With `workforce.db` unavailable and the search otherwise whole, a lookup of the run links the run's own trace, `store_unavailable` on `workforce.db` stands beside the link, and nothing names the rival.
15. Given one child run with its own trace, no other run that claims that trace, and a search that is otherwise whole: where a rival is outside the window of the child's run, is inside the window of its session, and is named by no work item, the session lookup gives `trace_ambiguous` and no link, and the lookup of the child's run links the trace. The same holds for a rival that only a sibling's work item names.
