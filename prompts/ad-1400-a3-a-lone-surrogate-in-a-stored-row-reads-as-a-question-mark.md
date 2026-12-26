# AD-1400 item A3 (#1982): a lone surrogate in a stored EventLog row reads as `?` and no longer fails the read

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26: v1.1 after review round 1 (NOT READY). The settlement row is measured as it is stored and read back; the claim about the cut flag is narrowed; the PR date and the writer census are corrected. Section 16 lists it all.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26: v1.2 after review round 2 (NOT READY on two claims; no product regression found). The claim that measure and read agree now covers the rows the crew tool builds; the reason T11 is red on the base is corrected. No product line and no test line changes. Section 16, Revision 2.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26: v1.3 after review round 3 (NOT READY on one claim; no product regression found) and the round-three brake (continue). The claim that measure and read agree for a class of rows is deleted, with its table of bounds, and no narrower one takes its place. No product line and no test line changes. Section 16, Revision 3.
**Status:** v1.3, ready for review round 4. I executed nothing: every line, count and red or green below comes from reading, except where a figure is marked as measured by the reviewer or the orchestrator. **Owning issue:** #1982 (AD-1400), which stays with the backlog after this slice for slices B to F. The authored part of each commit body ends with `Refs #1982.`; only the repository's standing attribution trailer follows it.
**Dependencies:** AD-1129 (the governed query), AD-1195 (the durable router), AD-1400 slice A (#2271), all in the base.
**Base:** main `0de3187ce0a75d15fdab919a0b01e835b511f213`, read at `G:\tmp\pr-ad1377b`. Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** AD-1400, existing. No new AD, BF or issue (ceiling today: AD-1435, from `git log --all`; not used).
**Decision:** consult `d1982a`: replace before the redaction in `_bounded_redacted_text`, before slice B. The Captain can overrule it.
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR.
**Size:** product: one line in `substrate/event_log.py`, one docstring sentence in `tools/event_log_query_tool.py`, one statement and its docstring in `cognitive/retraction_rule.py`. One new test file, 17 nodes. No existing test changes. All counts stand once, at the end of section 11.
**Text:** all new text is ASCII and holds none of the three word stems the request names; tracker and commit text hold none of the status words of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py:137`); commit subjects carry no `AD-` or `BF-` token.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

JSON can carry half of a surrogate pair (`"\ud800"`). Python decodes it to a character that UTF-8 cannot encode. `EventLog.log` writes `data` with `json.dumps` (`event_log.py:659`), which escapes that character, so the row is stored whole. A governed read decodes the row, then encodes it to measure it, and raises. One such row makes every governed read whose window and filters cover it answer `failed`, for every reader, until the row is pruned.

**Where text from a stored row is encoded or dumped, in the order a read reaches it:**

| Step | Place | With a lone surrogate, on the base |
|---|---|---|
| 1 | `_decode_event_data`, `json.loads` (`event_log.py:281`) | does not raise; gives the character back |
| 2 | `_bounded_redacted_text` (`:140-147`), for the seven text columns (`:1038-1046`), each string value (`:204`), each key (`:223`) and each aggregate intent (`:468`) | does not raise; hands the character on |
| 3 | `_canonical_json_size` (`:319-327`), first called at `:333` for every row, also in aggregate mode | **raises `UnicodeEncodeError`: the failure seen today** |
| 4 | `_canonical_json_size` again (`:348`, `:375`) and `_bounded_utf8_text` (`:157`, `:165`), for an oversized row only | would raise; step 3 raises first |
| 5 | `_output_fits` in the tool module (`event_log_query_tool.py:259-269`), its canonical form | would raise; never reached today |
| 6 | `_output_fits`, its `str(envelope)` form (`:268`) | by reading does not raise: `repr` escapes the character |

`GovernedEventLogRead.read` catches the raise and returns `failed` (`event_log_query_tool.py:385-398`). `OracleService.read_event_log` and the `event_log_query` tool only pass that on. `tools/event_log_access.py` handles no stored text.

**All of steps 3 to 6 get only text that went through step 2** (one exception, which cannot hold a surrogate: timestamps, which are parsed). So one change at step 2 covers every column, value, key, nested value and intent, and does so on read, for rows already stored, whoever wrote them.

**Writers, checked again:**

- **An external MCP server's error text: confirmed.** `MCPClient._call` puts the server's `message` into `detail` (`integrations/mcp_bridge/client.py:356-366`, cut at 200 characters at `:456`). `MCP_BRIDGE_FAILED` is a routed durable event (`event_persistence.py:76`), and startup wires the bridge to `runtime.emit_event` (`startup/finalize.py:5421-5423`). `_emit_event` offers it to the router (`runtime.py:2000-2002`), which writes it (`durable_events.py:410`, `:589-601`). Calls with an `effect_context` carry no `detail` (`client.py:441-451`).
- **`DESIGN_GENERATED`: the issue comment is wrong here, on this base.** `routers/design.py:177` first asks `event_reaches_stream`. That measures the payload through `ws_event_stream.detach_json_value`, whose `_bounded_string` encodes every string and key strictly (`ws_event_stream.py:147-149`). The result is `None`, then `False` (`routers/build.py:361-378`, `:436-442`), and the Captain gets `DESIGN_FAILURE` with constant text instead. No `DESIGN_GENERATED` row with a lone surrogate is written. A row from before that check could exist.
- **The settlement row (`retraction_rule.py:558`) writes its `data` raw,** and uses the helper only to measure (`:297`). The tool refuses such a source first (`belief_conflicts_tool.py:158-162`: a surrogate is not printable), so this is injected-only today.
- **Other callers of `EventLog.log`.** The round 1 reviewer measured them by AST; I did not recount: 68 call sites in 22 files, 27 of them with an explicit `data=`, in 14 files, and 5 callers of the feedback wrapper. I did not trace each. The repair is on the read side, so it does not depend on that list.

**Not possible in a column.** SQLite binds text as UTF-8, so a surrogate in `category`, `event`, `detail`, `agent_id`, `agent_type`, `pool` or `correlation_id` makes the write itself raise, and no row is stored (T9). Only `data` can hold one.

**Reach:** ordinary for the MCP route. Whether such a row exists in the live `events.db` is not known; section 9 gives a read-only check.

## 2. Decisions

**D1, where to repair, ranked.**

| Option | Verdict |
|---|---|
| 1. Replace in `_bounded_redacted_text`, before the redaction | **chosen.** One line; every stored text passes here on read; it also cleans new durable rows |
| 2. Measure with `"surrogatepass"` at step 3 | rejected: step 5 then raises, and a caller or slice B would get text it cannot encode or store (M7) |
| 3. Clean `data` in `EventLog.log` | rejected: it does not heal rows already stored, and it touches the hashed write |
| 4. Rewrite the stored rows | rejected: `verify_chain` rehashes stored text, so a rewrite reads as tampering |

**D2, what the character becomes: `?`,** one for each lone surrogate. The repository does the same in `open_conflicts.py:279` and `_storable_name` (`event_log_query_tool.py:107`). Length in characters does not change, so every cap cuts where it did.

**D3, before the redaction.** The redactor then only ever sees text that UTF-8 can hold. By reading, its patterns (`pii_redaction.py:13-28`) treat a surrogate and `?` alike (neither is a word character nor a space, and none of them names either), so what is redacted does not change. T6 holds the order.

**D4, the write path.** `_row_data` projects a durable payload through the same helper before `EventLog.log` (`durable_events.py:589-601`), so **a new durable row stores `?`** and the original character is lost there. Rows written straight through `EventLog.log` (the settlement row, others) still store the escape, and read as `?`.

**D5, the hash chain is not on this path.** `_compute_row_hash` (`:105-116`) hashes the payload that `log` built (`:660-671`), and `verify_chain` rehashes the stored columns (`:1291-1317`). Neither calls the helper (section 13). For a durable row, the replacement happens before `log`, so the hash covers the `?` that is stored. A row from before the repair is read, never written, so its hash still holds. T1, T3 and T9 run `verify_chain`.

**D6, a second change, one docstring sentence.** `_storable_name` says that every read which covers such a row "would fail on it". After this slice that is false, so the sentence changes (Q-2). The function stays: it keeps the name storable for any audit sink.

**D7, the settlement row's `data` is measured as stored and decoded (v1.1, Q-4).** `RetractionRule.record` shortens its row until `_row_bytes` says it fits, then hands `data` to `EventLog.log`, which stores escapes. Two halves that stand side by side but were decoded apart are two characters when measured and ONE four-byte character when read, because `json.loads` joins their escapes.

| | Such a pair, measured | Read | Effect |
|---|---|---|---|
| base | 6 bytes (`"surrogatepass"`) | 4 | counts too much: a source text is dropped early, nothing else is lost |
| v1 | 2 bytes (`??`) | 4 | **counts too little: a row over 4,096 bytes is stored, and the read replaces its whole `data` with `{"_truncated": true}`** |
| v1.1 | 4 bytes | 4 | the pair is counted as read |

So `_row_bytes` first passes `data` through `json.loads(json.dumps(data, sort_keys=True, default=str))`: the very write of `event_log.py:659` and the very decode of `:281`. The helper then sees `data` as the log decodes it. `_row_bytes` has one caller (`:555`), inside the `try` that already covers `log`, so data that JSON refuses ends as the same logged, unwritten row as before. The columns need no such step: `agent_id` and `detail` are bound as text, where two halves are refused, not joined (T9).

Rejected: storing cleaned sources (it changes the stored evidence, which is "each source as given"); joining halves in the helper (a wider rule for every reader and writer, for one injected case); putting back the 3-byte count (it is not what the read hands on, and it would undo D2 for one consumer).

**Limits, stated so nobody assumes otherwise.**
- Two keys of one object that differ only in such a character both read `k?`, and the second is left out (`event_log.py:226-228`). **When the read meets the two keys, `truncated` is true (T5). When a durable row was cut to one key before it was stored, the answer does not say so:** `_row_data` drops the flag (`durable_events.py:591`). The same holds on the base for two valid keys that the redaction makes equal. T11 records this limit; item A5 on #1982 carries it.
- Two halves that stand side by side in a Python string but were decoded apart are stored as `??` in a new durable row. Before, their escapes read back as one character. In a row written straight through `EventLog.log` they still do. I looked for no producer that joins halves.
- One bound of the read that the settlement measure does not know: `data` stored in more than 16,384 bytes reads as `{"_truncated": true}` (`event_log.py:35`, `:1008-1009`). By arithmetic, 16 sources of `https://` and 88 emoji each are stored in more than that and are measured at 1,112 bytes, because the redaction shortens them. Same on the base, valid text, no surrogate: not this item (item A6 on #1982). P11 checks it. By reading, the tool accepts 16 distinct sources of that form, so this one is not limited to injected input.
- **What is claimed about the measure.** `data` goes through the log's own write and decode before it is measured, so halves that join are measured as joined. For a row whose text holds no surrogate, the number is the base's. T10 shows measure and read agreeing for its two rows. Nothing here says that the two sizes are equal for every row: the read has bounds that the measure does not apply, on the base too (item A6).
- `EventLog.query`, `query_structured` and `get_event_chain` still hand out the stored text as decoded. They do not encode it, so they do not raise.
- A column that some other program filled with bytes that are not UTF-8 fails in SQLite's own decoding, before this helper. No writer in the repository can do that.
- `_row_bytes` (`retraction_rule.py:299`) keeps its `"surrogatepass"`, which now has nothing to pass.

## 3. Operation order and commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `docs(event-log): contract for a lone surrogate in a stored row (#1982)` |
| F0 | write Q-3's file only and run it on the unchanged product: 15 failed, 2 passed. Then on the v1 product (Q-1 and Q-2, no Q-4): 2 failed (T10), 15 passed. Red does not mean that a node reached the read: T11 stops at its first assertion (section 5) |
| C1 | Q-1, Q-2, Q-3, Q-4. Subject: `event-log: a stored lone surrogate reads as a question mark, not as a failed read` |
| Checks | section 9, then F1-A and F1-B, then the mutation table, then the review |
| C2 | Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `docs(trackers): record item A3 of #1982 and regenerate the ledger pair` |
| Gate | merge main first, one full broad gate over the three commits, one PR |

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. Each commit body ends with `Refs #1982.` The PR body ends the same way and uses no keyword that would end the issue. Put the date of C2 in its two placeholders. The PR paragraph (section 12) carries 2026-12-26, the build date; if C2 is made on another day, change it to that day.

**May not:** edit any product file but the three of Q-1, Q-2 and Q-4, a configuration file, a standing order, an existing test or anything under `ui/`; rewrite a stored row; add a dependency.

**Hard stops (to the Architect):**
1. A SEARCH does not match exactly once.
2. F0 gives anything but 15 failed and 2 passed, or its second run anything but 2 failed and 15 passed.
3. A premise check of section 9 gives another answer.
4. An existing test needs a change to pass.
5. `verify_chain` is not `(True, None)` in any node.

## 4. Consumers

| Consumer | After this slice |
|---|---|
| `event_log_query` tool, through `OracleService.read_event_log` | answered; the character reads `?` |
| the cooperation-signature aggregate | answered; an intent reads `?` |
| the durable router's write (`durable_events.py:591`) | stores `?`; row still at most 4,096 bytes |
| `durable_answer` (`durable_events.py:481`) | reads through `query_structured`; unchanged |
| the settlement row's measure (`_row_bytes`, called at `retraction_rule.py:555`) | taken on `data` as stored and decoded: one byte for a lone half, four for two halves that join. The read has bounds that the measure does not include, as on the base (item A6) |
| the audit row of a governed read (`event_log.py:1148-1156`) | actor, department, rank and names go through the helper too |
| slice B | gets rows whose text it can encode, hash and store |

Captain boundary: none is met. Who may read, the redaction, the caps, the audit and the hash chain keep their rules. No licence question: no dependency.

## 5. Tests

New file, 11 functions, 17 nodes. "Base" is the node's result on the unchanged product. On the v1 product only T10's two nodes are red. Against v1, T10 and T11 are new and T5 gains a docstring; T1 to T9 assert what they did.

| Test | Nodes | Holds | Base |
|---|---|---|---|
| T1 | 1 | the whole chain: MCP error on the wire, client, emit, router, durable row, crew tool call through the Oracle; the row stores `?`; the chain verifies | red |
| T2 | 1 | the same from the router on, with the surrogate in a **key** | red |
| T3 | 6 | a row **stored before the repair** (written by `EventLog.log`, which does not use the helper): high half, low half, wrong order, key, nested key, list item. Its neighbours are answered too, the stored text is the same after the read, the chain verifies | red |
| T4 | 1 | the aggregate over such rows | red |
| T5 | 1 | two keys that become equal: one kept, `truncated` true | red |
| T6 | 1 | the redactor never gets a lone surrogate, and what stands beside one is still redacted | red |
| T7 | 1 | a settlement row: 16 sources of the longest kept length stay whole in the read | red |
| T8 | 1 | control: whole characters of any script, a whole pair and a NUL are untouched | green |
| T9 | 1 | premise: no text column can store one; the failed write leaves no row and a good chain | green |
| T10 | 2 | a settlement row whose halves join: the last measure equals the bytes the read hands on, and `truncated` is false. `pairs` is the reviewer's data (16 sources of 95 characters; 13 texts kept); `pair_cut` has the 96-character cut split a pair, so whole characters and one lone half stand together (16 kept) | red |
| T11 | 1 | **a recorded limit, item A5, not a promise:** a durable payload cut to one key before the write is answered with `truncated` false | red |

T10 runs the real rule, log and governed read. It starts at `RetractionRule.record`, not at the `belief_conflicts` tool, because that tool refuses such a source (`belief_conflicts_tool.py:158-162`). On the base, `pairs` is red because only 10 texts are kept, and `pair_cut` because the read fails. T11 is red there at its first assertion, before the log is opened: on the base `bounded_json_payload` returns the two keys unchanged and `False`, where the test expects `({"k?": 1}, True)`. So its red result says nothing about the base's durable router or governed read.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1400_a3_a_lone_surrogate_in_a_stored_row.py -q -n 0`. M1 to M6 and N1 are in `src/probos/substrate/event_log.py`; each Old text stands once there after Q-1. M8 and M9 are in `src/probos/cognitive/retraction_rule.py`; each Old text stands once there after Q-4.

| Id | Old | New | Red | Which |
|---|---|---|---|---|
| M1 | `redact_all(value.encode("utf-8", "replace").decode("utf-8"))` | `redact_all(value)` | 14 | all but T8, T9, T10 pairs |
| M2 | `value.encode("utf-8", "replace")` | `value.encode("utf-8", "ignore")` | 14 | all but T8, T9, T10 pairs |
| M3 | `value.encode("utf-8", "replace")` | `value.encode("ascii", "replace")` | 3 | T8, T10 both |
| M4 | `redact_all(value.encode("utf-8", "replace").decode("utf-8"))` | `redact_all(value).encode("utf-8", "replace").decode("utf-8")` | 1 | T6 |
| M5 | `detached[key] = child` | `detached[raw_key[:_MAX_JSON_STRING_CHARS]] = child` | 6 | T2, T3 key, T3 nested_key, T5, T6, T11 |
| M6 | `normalized_intents.add(redacted)` | `normalized_intents.add(normalized)` | 1 | T4 |
| M7 | M1's edit, and `        ).encode("utf-8")` in `_canonical_json_size` | M1's, and `        ).encode("utf-8", "surrogatepass")` | 14 | all but T8, T9, T10 pairs (D1, option 2) |
| M8 | `json.loads(json.dumps(data, sort_keys=True, default=str))` | `data` | 2 | T10 both (this is v1) |
| M9 | `json.dumps(data, sort_keys=True, default=str)` | `json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)` | 2 | T10 both |
| N1 | `value.encode("utf-8", "replace")` | `value.encode("utf-8", errors="replace")` | 0 | control, no change of meaning |

M4 gives the same output as the repair (D3); only what the redactor receives can tell. In M7 the store no longer raises, and the tool's own measure does. T10 `pairs` stays green in M1, M2 and M7 because its halves have joined before any helper sees them. In M9 no escapes are written, so nothing joins them: the escaped write is what the measure must copy.

**Slice A's table.** On this candidate the store also cleans an audit row's key names, so slice A's mutants of `_storable_name` would no longer turn its T14 red. That is expected: there are two layers now. Do not rerun that table.

**Campaign of record:** one run of this table on C1, with the C1 tree id and the sha256 of the three product files and the test file. If one of the four differs later, rerun all: the run is short. The v1 campaign (8 rows, exact) does not count for v1.1.

## 7. Focused commands, gate

One process at a time on a quiet host.

- **F0:** the command of section 6, with Q-3's file on the unchanged product: 15 failed, 2 passed; then on the v1 product: 2 failed, 15 passed. The second run may be M8's row of section 6, which is the same product.
- **Expected passes,** from the v1 runs plus the three new nodes: F1-A 2,290 (v1: 2,287), F1-B 765, F2 79. The files and commands are the same.
- **F1-A, what reads the helper (20 files):** `PY -m pytest tests/test_ad1400_a3_a_lone_surrogate_in_a_stored_row.py tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py tests/test_ad1129_eventlog_query_tool.py tests/test_ad1195_durable_event_seam.py tests/test_ad1195_durable_producers.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad1195_event_persistence_contract.py tests/test_ad1224_durable_tool_start.py tests/test_ad1378_s2_lesson_service.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1427_s2b2_hold_and_list_actions.py tests/test_ad1427_s2b3_episode_citations.py tests/test_ad1427_s4_support_reader.py tests/test_ad1428_s1_deliberation_shadow.py tests/test_ad1428_s3_independent_convergence.py tests/test_ad1428_s3b_retraction_measure.py tests/test_bf1100_belief_conflict_follow_ups.py tests/test_ad449_mcp_bridge.py tests/test_ad1356_s1_input_errors.py tests/test_bf1058_fault_resolution_durable.py -q -n 0`
- **F1-B, the log itself and the structure guards (14 files):** `PY -m pytest tests/test_event_log.py tests/test_ad490_eventlog_hash_chain.py tests/test_ad664_eventlog_diagnostic.py tests/test_bf873_event_log_chain_concurrency.py tests/test_bf925_event_log_window.py tests/test_bf942_eventlog_truncation_anchor.py tests/test_bf980_eventlog_anchor_restart.py tests/test_database_retention.py tests/test_ad1240_tool_result_delivery.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1270b_seam_contracts.py tests/test_ad1324_srp_layout.py tests/test_ad1346_admission_store_census.py tests/test_phantom_api_precheck_method_calls.py -q -n 0`
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Census behind F1.** The helper and its public form are named in four existing test files (`test_ad1129`, `test_ad1195_durable_event_seam`, `test_ad1427_s2b1`, `test_ad1427_s4`). None of them feeds it a surrogate: the last three compare its answer with itself, and `test_ad1129:719-734` calls `_detach_json_value`. `durable_events` or `retraction_rule` is named in 17 test files; those left out of F1 (`test_ad1152`, `test_ad1270_night_orders`, `test_ad1270e1`, `test_ad1337_executor_seam`) do not read projected text, by their names only, and run in the gate.

**Gate (main session):** `PY scripts/run_test_gate.py --label ad-1400-a3 --receipt logs/gates/ad-1400-a3.receipt.json`, the full gate, at the count **Gate workers** sets. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`).

## 8. Review briefs (GPT Diff Reviewer)

### 8.1 Round 4, a delta review (the brief to send)

"Round 4 on item A3 of #1982 (AD-1400): review only the delta of contract v1.3 against the round 3 tree (`714fee0f70bdc3dac026973c196c47bab0443129`). Round 3 found no product regression; it showed that one claim, that the settlement row's measure equals the bytes the governed read hands on for the rows the crew tool builds, is false for an agent id that the redaction lengthens past 256 characters, and that one line of its table of bounds was wrong. v1.3 deletes that claim and that table and puts no narrower equality in their place. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) The delta touches documentation paths only: the contract, one bullet of the DECISIONS.md entry, one sentence of the PROGRESS.md entry and, only if the generator changes them, the ledger pair. `src/` and `tests/` are blob-identical to the round 3 tree. (b) No current text (contract sections 1 to 7 and 9 to 15, the tracker entries, the PR paragraph) claims that the measure equals what the read hands on beyond the two rows of test T10. (c) What section 2 (limits, 'What is claimed about the measure') and the DECISIONS.md bullet now say is true: `data` goes through the log's own write and decode before it is measured, so halves that join are measured as joined; for a settlement row whose text holds no surrogate the number is the base's; the read has bounds that the measure does not include, on the base too. (d) The PROGRESS.md entry, the DECISIONS.md entry and the PR paragraph say no more about the measure than that. Declared, not findings: any row where measure and read differ and the base gives the same numbers (item A6 on #1982 lists the known causes); the base's own sentences 'as the governed query hands it on' in `retraction_rule.py` at line 46 and near line 292, the second of which Q-4 keeps, both recorded in item A6; a durable row's own key collision is not flagged (item A5); the names and docstrings of tests T7 and T10, which describe their own rows; the header's revision lines, sections 8.2 to 8.4 and section 16, which are records of earlier versions. Rounds 1 to 3 verified every other property: do not repeat them. Out of scope: slices B to F, items A4, A5 and A6. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

### 8.2 Round 3, as sent (kept as the record)

Its properties (b) and (c) did not hold: round 3 refuted both, and v1.3 no longer makes either claim. The section numbers in a kept brief are those of its own version.

"Round 3 on item A3 of #1982 (AD-1400): review only the delta of contract v1.2 against the round 2 tree (`490fd6ec29fd20144e0814e26eb55457fb6fb709`). Round 2 found no product regression and two claims to correct; v1.2 corrects those two claims and nothing else. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) The delta changes no file under `src/` or `tests/`: it touches the contract, one bullet of the DECISIONS.md entry and, only if the generator changes them, the ledger pair. (b) Claim 1 is now true as written. For the settlement rows that `BeliefConflictsTool._settle` builds (at most 16 distinct sources, each cut to 96 characters in the row; a conflict id of at most 64 characters; the id, at most 256 characters, of an agent that holds the entry), with `data` stored in at most 16,384 bytes, `_row_bytes` equals the UTF-8 bytes of the five fields (agent_id, category, data, detail, event) that the governed read hands on, and a read that returns that row alone says `truncated` false. The tool refuses a lone surrogate in a source, so test T10 calls `RetractionRule.record` directly with such text inside the same bounds. (c) The bounds in the table of section 2 are the ones the code enforces, at the lines named, including the statement that `_settle` itself checks no length of the agent id. (d) No current text (contract sections 1 to 7 and 9 to 16, the tracker entries, the PR paragraph) claims that equality for every input of `record`. (e) Claim 2 is now true as written: T11 is red on the base at its first assertion, before the log is opened, and no text says that it reaches the base's router or read. Declared, not findings: shapes that only a direct call of `record` can build, such as more than 32 sources or an agent id over 256 characters, are measured as on the base and then meet the read's own caps, so `truncated` can be true and the two sizes can differ; a row whose `data` is stored in more than 16,384 bytes reads as the truncation marker, as on the base (item A6); a durable row's own key collision is not flagged (item A5). Sections 8.2 and 8.3 are records of earlier briefs, kept as sent. Rounds 1 and 2 verified every other property: do not repeat them. Out of scope: slices B to F, items A4, A5 and A6. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

### 8.3 Round 2, as sent (kept as the record)

Its property (a) was too broad and is no longer claimed (section 2, limits).

"Round 2 on item A3 of #1982 (AD-1400): review the delta from the round 1 candidate (tree `94907e78a7c0f5ece466309cfe568a4da6cc6ecc`), not the whole change. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. What changed, by round 1 finding. Finding 1: `_row_bytes` in `src/probos/cognitive/retraction_rule.py` (near lines 291-301; its one caller is near 557) now measures `data` after `json.loads(json.dumps(data, sort_keys=True, default=str))`, the write and the decode of `event_log.py:659` and `:281`; test T10, two nodes, is new. Finding 2: no product change; the claim about the cut flag now covers only keys that the read itself finds equal (contract sections 2 and 5, the DECISIONS.md entry, the PR paragraph), T11 records the limit, and item A5 on #1982 carries the gap. Finding 3: the PR paragraph is dated 2026-12-26. Finding 4: your measured census replaces the rough count. Verify these properties. (a) For any `data` the settlement writer builds whose stored JSON is at most 16,384 bytes, `_row_bytes` equals the UTF-8 bytes of the five fields (agent_id, category, data, detail, event) that the governed read hands on, for whole characters, lone halves and halves that join, and a row kept by that measure is returned with `truncated` false. (b) For settlement rows whose text UTF-8 can encode, the measure, the stored row and the number of source texts kept are the same as on the base. (c) The settlement row is stored as before: the same keys, each source as given and cut to 96 characters, last texts dropped first; only the measure sees the decoded copy, and `verify_chain()` holds. (d) A failure inside the measure still ends as one WARNING and an unwritten row, and the settlement's outcome stands. (e) The durable router's write and size bound are untouched by the delta. (f) No text of the contract, the trackers, the docstrings or the PR paragraph says that a durable row's own cut is reported, and T11's name and docstring read as a limit. (g) The counts in the contract agree with the diff: three product files, one test file, 17 nodes. Consumers the delta touches: `RetractionRule.record` and its measure, the settlement row in the governed read (`query_governed`, then the `event_log_query` tool), and, for the wording only, the durable router. Round 1 verified the other properties (nested values and keys, old rows not rewritten, the hash chain, redaction order and parity, caps and parity for valid text, access, audit and envelope): do not repeat them. Declared, not findings: a durable row's own key collision is not flagged (item A5); two halves decoded apart are stored as `??` in a new durable row; `data` stored in more than 16,384 bytes reads as the truncation marker whatever the settlement measure says, as on the base. Out of scope: slices B to F, items A4 and A5. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

### 8.4 Round 1, as sent (kept as the record)

The second half of its property (g), on the settlement row's measure, did not hold for v1 and is no longer claimed (section 2, limits). Its declared effect "two keys ... `truncated` is true" holds only for keys the read finds equal (section 2, limits).

"Item A3 of #1982 (AD-1400): three commits (contract, change, trackers). A row of the EventLog whose `data` holds a lone surrogate (what the JSON text `\ud800` decodes to) made every governed read that covers it answer `failed`. `_bounded_redacted_text` in `substrate/event_log.py` now replaces each such character with `?` before it redacts. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) A governed read is answered when a row it covers holds a lone surrogate in a value, a key, a nested value or key, a list item or an aggregate intent; the character reads `?`, and the other rows of the window are returned as before. (b) This holds for rows stored before the change; the stored row is not rewritten. (c) No text of a stored row reaches an encode or a size measure in `event_log.py` or `event_log_query_tool.py` without passing the helper. (d) The write, the stored row and `verify_chain()` agree: the helper is not called between building the hashed payload and storing it, a new durable row's hash covers the `?` that is stored, and older rows still verify. (e) The redactor receives only text that UTF-8 can encode, and everything redacted on the base is still redacted. (f) Text that UTF-8 can encode, in any script, is unchanged, and every cap cuts where it did. (g) A durable row stays within 4,096 bytes and a settlement row's measure equals what the read hands on. (h) Who may read, the audit, the output envelope and the error codes are unchanged. (i) The changed docstring, the tracker entries and the PR paragraph claim no more than the diff does and carry the commit date. Declared effects, not findings: new durable rows store `?` in place of the character; two keys that differ only in such a character become one and `truncated` is true; two halves decoded apart and then joined are stored as `??`; `query()`, `query_structured()` and `get_event_chain()` still return the text as decoded. Consumers: the `event_log_query` tool, `OracleService.read_event_log`, the durable router, the retraction rule, slice B. Out of scope: slices B to F, item A4, who may read, other writers' own checks. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 9. Premises to run first (plain scripts, on the built candidate)

Each rests on behaviour I only read. In order:

| # | Check | Expected |
|---|---|---|
| P1 | the chain: `log(data={"d": "\ud800"})`, then `verify_chain()`; the same after a governed read | `(True, None)` both times |
| P2 | `json.loads(json.dumps({"d": "\ud800"}))` | the lone surrogate comes back; the dumped text holds the six ASCII characters of the escape, in lower case |
| P3 | `"a\ud800b\udfff".encode("utf-8", "replace")` | `b"a?b?"`: one `?` for each, no raise |
| P4 | `PIIRedactor.redact_all` on `mail ada@example.org \ud800 token=ab\ud800cd`, and on the same text with `?` | no raise; both give `mail ***@***.*** X token=[REDACTED]`, X being the character given |
| P5 | `EventLog.log(..., detail="\ud800")` | `UnicodeEncodeError`; no row; the next `log` works |
| P6 | `httpx.Response(200, content=<the bytes of T1>).json()` | the message holds the lone surrogate |
| P7 | `event_reaches_stream(EventType.DESIGN_GENERATED, {"llm_output": "\ud800"})` | `False` (section 1; it changes no code here) |

**New in v1.1. Run P8 to P10 before anything else; P1 to P7 passed on v1 (the orchestrator's run) and need no rerun.** Let `pair` be `json.loads(r'"\ud83d"') + json.loads(r'"\udd00"')`, and a source text the reviewer's `record:NN:`, 29 times U+1F680, 28 times `pair`.

| # | Check | Expected |
|---|---|---|
| P8 | `len(pair)`; `json.loads(json.dumps(pair))`; the same with the halves in the other order | 2; one character, U+1F500, 4 bytes in UTF-8; two characters, both still lone |
| P9 | the settlement measures for 16 such sources (agent `bones-1`, conflict id of 64 characters, kept `other`, outcome `refused`) and the bytes of the five fields the read hands on | with Q-4: 4552, 4314, 4076, 3838, then 3838 read, 13 texts, `truncated` false. v1: 3656 measured once, read as `{"_truncated": true}`. Base: last measure 3684, 10 texts. (The reviewer measured these; my arithmetic gives the same.) For T10 `pair_cut`, by arithmetic only: 3656 measured once and read, 16 texts; v1 measures 2280 |
| P10 | `len(json.loads(json.dumps(pair, ensure_ascii=False)))` | 2: unescaped halves do not join (M9) |
| P11 | optional, a limit and not this item: `record` with 16 unclassified sources of `https://` and 88 times U+1F680 | measured 1112; `data` stored in more than 16,384 bytes; read as `{"_truncated": true}`; the same on the base |

**Live check, read-only, optional:** open the live `events.db` with `mode=ro`, select `id, timestamp, category, event, data` where `instr(data, '\ud') > 0`, and in Python keep the rows whose `json.dumps(json.loads(data), ensure_ascii=False).encode("utf-8")` raises. The SQL alone also finds whole pairs (emoji), which are fine. The result changes nothing in this contract; it says whether a crew member could have met the failure.

## 10. Implementation

### Q-1: `src/probos/substrate/event_log.py` (base `:143`)

One line for one line, so the line numbers that other files cite in this module still hold.

SEARCH:
```python
        raise ValueError("event_log_query_invalid:stored_text")
    redacted = PIIRedactor.redact_all(value)
    if len(redacted) <= cap:
```
REPLACE:
```python
        raise ValueError("event_log_query_invalid:stored_text")
    redacted = PIIRedactor.redact_all(value.encode("utf-8", "replace").decode("utf-8"))  # a lone surrogate: "?"
    if len(redacted) <= cap:
```

### Q-2: `src/probos/tools/event_log_query_tool.py` (base `:105`, a sentence that is no longer true)

SEARCH:
```python
    The row's JSON would accept the surrogate, and then every read that covers the row would fail on it.
```
REPLACE:
```python
    The event log writes ``?`` for it as well (#1982, item A3); done here, the name is storable by any audit sink.
```

### Q-3: `tests/test_ad1400_a3_a_lone_surrogate_in_a_stored_row.py` (new file)

```python
"""#1982, item A3: a stored row that holds a lone surrogate is answered by the governed EventLog read, as ``?``.

JSON can carry half of a surrogate pair; Python decodes it to a character that UTF-8 cannot encode. The log stores it
as an escape in ``data``, and before this item every governed read that covered such a row failed.

Real services: ``EventLog`` on a temporary database, ``OracleService``, ``ToolRegistry``, the MCP client over a mock
wire, the runtime's emit method and the durable router.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import aiosqlite
import httpx
import pytest

from probos.cognitive import retraction_rule
from probos.cognitive.retraction_rule import (
    MAX_LOGGED_ID_CHARS,
    SETTLEMENT_CATEGORY,
    SETTLEMENT_EVENT,
    Judgement,
    Reason,
    RetractionRule,
    SourceKind,
    SourceVerdict,
)
from probos.integrations.mcp_bridge import MCPClient, MCPProtocolError, MCPSession
from probos.security.pii_redaction import PIIRedactor
from probos.substrate.durable_events import DurableEventRouter
from probos.substrate.event_log import EventLog, bounded_json_payload
from tests.test_ad1129_eventlog_query_tool import _START, _params, _seed_records
from tests.test_ad1195_durable_event_seam import _EmitHost
from tests.test_ad1400_sa_the_oracle_reads_the_eventlog import (
    _STOPPING,
    _attached,
    _caller,
    _log,
    _Oracle,
    _registered,
    _request,
)

_LONE: str = json.loads(r'"\ud800"')
_ESCAPE = r"\ud"
#: Two halves decoded apart: two characters here, two escapes in the stored row, one character when that row is read.
_HALVES: str = json.loads(r'"\ud83d"') + json.loads(r'"\udd00"')
_JOINED = "\U0001f500"
_ROCKET = "\U0001f680"


def _recent(category: str, event: str) -> dict[str, object]:
    """A request for rows written now, by the real clock."""
    now = datetime.now(timezone.utc)
    return _params(
        category=category, event=event, start_time=now - timedelta(hours=1), end_time=now + timedelta(hours=1),
    )


async def _stored(log: EventLog) -> list[str | None]:
    """The ``data`` text of each row, in order, exactly as the database holds it."""
    async with aiosqlite.connect(log.db_path) as db:
        return [data for (data,) in await db.execute_fetchall("SELECT data FROM events ORDER BY id")]


def _router(log: EventLog) -> DurableEventRouter:
    router = DurableEventRouter(log)
    router.bind_loop(asyncio.get_running_loop())
    return router


async def _crew_query(log: Any, request: dict[str, object]) -> list[dict[str, Any]]:
    """The rows an Engineering lieutenant's ``event_log_query`` call gets, through the registry and the Oracle."""
    result = await _registered(log, _Oracle()).check_and_invoke(
        "forge-1", "event_log_query", request, agent_department="engineering", agent_rank="lieutenant",
    )
    assert result.error is None
    return result.output["rows"]


# T1
async def test_an_mcp_error_text_reaches_the_crew_query(tmp_path: Path) -> None:
    """Wire, client, emit, router, durable row, tool, Oracle, log: the failure as an outside server could cause it."""
    body = rb'{"jsonrpc": "2.0", "id": "1", "error": {"code": -32000, "message": "tool \ud800 died"}}'

    def _answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body, headers={"content-type": "application/json"})

    async with _log(tmp_path) as log, httpx.AsyncClient(transport=httpx.MockTransport(_answer)) as wire:
        router = _router(log)
        client = MCPClient(
            session=MCPSession(server_url="https://mcp.example/mcp"), emit_event=_EmitHost(router)._emit_event,
        )
        client._http = wire
        with pytest.raises(MCPProtocolError):
            await client.call_tool("lookup", {})
        assert (await router.drain()).written == 1

        [row] = await _crew_query(log, _recent("event_type", "mcp_bridge_failed"))
        assert row["data"]["payload"]["reason"] == "rpc_error"
        assert row["data"]["payload"]["detail"] == "-32000:tool ? died"
        durable = (await _stored(log))[1]
        assert durable is not None and "tool ? died" in durable and _ESCAPE not in durable
        assert await log.verify_chain() == (True, None)


# T2
async def test_a_durable_payload_key_reaches_the_crew_query(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        router = _router(log)
        router.offer({"type": "mcp_bridge_failed", "timestamp": 1.0, "data": {f"tool {_LONE}": "x"}})
        assert (await router.drain()).written == 1
        [row] = await _crew_query(log, _recent("event_type", "mcp_bridge_failed"))
        assert row["data"] == {"emitted_at": 1.0, "payload": {"tool ?": "x"}}
        assert await log.verify_chain() == (True, None)


# T3
@pytest.mark.parametrize(
    ("stored", "shown"),
    [
        (r'{"detail": "a\ud800b"}', {"detail": "a?b"}),
        (r'{"detail": "a\udfff"}', {"detail": "a?"}),
        (r'{"detail": "\udd00\ud83d"}', {"detail": "??"}),
        (r'{"k\ud800": 1}', {"k?": 1}),
        (r'{"outer": {"k\ud800": 1}}', {"outer": {"k?": 1}}),
        (r'{"items": ["x", "\ud800"]}', {"items": ["x", "?"]}),
    ],
    ids=["high_half", "low_half", "wrong_order", "key", "nested_key", "list_item"],
)
async def test_a_row_stored_before_the_repair_is_answered_and_not_rewritten(
    tmp_path: Path, stored: str, shown: dict[str, Any],
) -> None:
    """``EventLog.log`` does not use the helper, so it stores what an older durable write stored: the escape."""
    async with _log(tmp_path) as log:
        await _seed_records(log, [
            {**_STOPPING, "timestamp": _START + timedelta(hours=2), "data": json.loads(stored)},
            {**_STOPPING, "timestamp": _START + timedelta(hours=3)},
        ])
        assert await _stored(log) == [None, stored, None]
        result = await _attached(log).read_event_log(_request(order="oldest_first"), caller=_caller())
        assert result.status == "answered", result.reason
        assert [row["data"] for row in result.output["rows"]] == [None, shown, None]
        assert (result.output["matched_count"], result.output["truncated"]) == (3, False)
        assert (await _stored(log))[:3] == [None, stored, None]
        assert await log.verify_chain() == (True, None)


# T4
async def test_the_aggregate_counts_such_rows(tmp_path: Path) -> None:
    evidence = {"evidence": {"intents": ["introspect", f"team{_LONE}"], "avg_weight": 0.995}}
    async with _log(tmp_path) as log:
        await _seed_records(log, [
            {
                "timestamp": _START + timedelta(hours=hour), "category": "emergent", "event": "cooperation_cluster",
                "data": evidence,
            }
            for hour in (1, 2)
        ])
        result = await _attached(log).read_event_log(
            _params(category="emergent", event="cooperation_cluster", aggregate="cooperation_signature"),
            caller=_caller(),
        )
    assert result.status == "answered", result.reason
    assert result.output["aggregate"]["groups"] == [
        {"intents": ["introspect", "team?"], "avg_weight": 0.995, "count": 2},
    ]


# T5
async def test_two_keys_that_become_equal_are_one_and_the_answer_says_it_was_cut(tmp_path: Path) -> None:
    """The read itself meets the two keys here. For a durable row that was cut before it was stored, see T11."""
    data = json.loads(r'{"k\ud800": 1, "k\udfff": 2}')
    async with _log(tmp_path) as log:
        await _seed_records(log, [{**_STOPPING, "event": "two_keys", "data": data}])
        result = await _attached(log).read_event_log(_request(event="two_keys"), caller=_caller())
    assert result.status == "answered", result.reason
    assert [row["data"] for row in result.output["rows"]] == [{"k?": 1}]
    assert result.output["truncated"] is True


# T6
def test_the_redactor_never_receives_a_lone_surrogate(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[str] = []
    redact = PIIRedactor.redact_all

    def _recording(text: str) -> str:
        received.append(text)
        return redact(text)

    monkeypatch.setattr(PIIRedactor, "redact_all", staticmethod(_recording))
    shown, cut = bounded_json_payload({f"note {_LONE}": f"mail ada@example.org {_LONE} token=ab{_LONE}cd"})
    assert received == ["note ?", "mail ada@example.org ? token=ab?cd"]
    assert (shown, cut) == ({"note ?": "mail ***@***.*** ? token=[REDACTED]"}, False)


# T7
async def test_a_settlement_row_is_measured_as_it_is_shown(tmp_path: Path) -> None:
    """The retraction rule measures its row through the same helper and stores the sources as given."""
    verdicts = tuple(
        SourceVerdict(f"record:{number:02d}" + _LONE * 300, SourceKind.RECORD, Reason.NOT_FOUND) for number in range(16)
    )
    async with _log(tmp_path) as log:
        rule = RetractionRule(
            mode="enforce", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
        assert await rule.record(
            agent_id="bones-1", conflict_id="a" * 64, kept="other", outcome="refused", judgement=Judgement(verdicts),
        )
        result = await _attached(log).read_event_log(_recent(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT), caller=_caller())
    assert result.status == "answered", result.reason
    [row] = result.output["rows"]
    assert [source[0] for source in row["data"]["sources"]] == [
        (f"record:{number:02d}" + "?" * 300)[:MAX_LOGGED_ID_CHARS] for number in range(16)
    ]
    assert result.output["truncated"] is False


# T8
async def test_text_that_utf8_can_hold_is_untouched(tmp_path: Path) -> None:
    """The control: letters of other scripts, a whole pair (one character), a NUL, and a key that is not ASCII."""
    stored = r'{"detail": "syst\u00e8me \u505c\u6b62 \ud83d\udd00 \u0000 end", "\u00e9": 1}'
    data = json.loads(stored)
    async with _log(tmp_path) as log:
        await _seed_records(log, [{**_STOPPING, "event": "whole_text", "data": data}])
        assert (await _stored(log))[1] == stored
        result = await _attached(log).read_event_log(_request(event="whole_text"), caller=_caller())
    assert result.status == "answered", result.reason
    assert [row["data"] for row in result.output["rows"]] == [data]
    assert result.output["truncated"] is False
    assert bounded_json_payload(data) == (data, False)


# T9
async def test_no_text_column_can_store_one(tmp_path: Path) -> None:
    """Why ``data`` is the only place to look: SQLite refuses such text in a column, and the chain is left whole."""
    columns = ("category", "event", "agent_id", "agent_type", "pool", "detail", "correlation_id")
    async with _log(tmp_path) as log:
        for name in columns:
            with pytest.raises(UnicodeEncodeError):
                await log.log(**{"category": "system", "event": "stopping", name: _LONE})
        assert await _stored(log) == [None]
        assert type(await log.log("system", "stopping")) is int
        assert await log.verify_chain() == (True, None)


# T10
@pytest.mark.parametrize(
    ("tail", "shown_tail", "kept"),
    [
        (":" + _ROCKET * 29 + _HALVES * 28, ":" + _ROCKET * 29 + _JOINED * 28, 13),
        (_HALVES * 60, _JOINED * 43 + "?", 16),
    ],
    ids=["pairs", "pair_cut"],
)
async def test_a_settlement_row_whose_halves_join_is_measured_as_the_read_hands_it_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tail: str, shown_tail: str, kept: int,
) -> None:
    """The rule measures before the log stores: it has to count the joined character's four bytes, not two marks."""
    measured: list[int] = []
    measure = retraction_rule._row_bytes

    def _recording(agent_id: str, detail: str, data: Any) -> int:
        measured.append(measure(agent_id, detail, data))
        return measured[-1]

    monkeypatch.setattr(retraction_rule, "_row_bytes", _recording)
    verdicts = tuple(
        SourceVerdict(f"record:{number:02d}" + tail, SourceKind.RECORD, Reason.NOT_FOUND) for number in range(16)
    )
    async with _log(tmp_path) as log:
        rule = RetractionRule(
            mode="enforce", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
        assert await rule.record(
            agent_id="bones-1", conflict_id="a" * 64, kept="other", outcome="refused", judgement=Judgement(verdicts),
        )
        result = await _attached(log).read_event_log(_recent(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT), caller=_caller())
        assert await log.verify_chain() == (True, None)
    assert result.status == "answered", result.reason
    assert result.output["truncated"] is False
    [row] = result.output["rows"]
    assert [source[0] for source in row["data"]["sources"]] == [
        f"record:{number:02d}" + shown_tail for number in range(kept)
    ] + [""] * (16 - kept)
    handed_on = {name: row[name] for name in ("agent_id", "category", "data", "detail", "event")}
    text = json.dumps(handed_on, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert measured[-1] == len(text.encode("utf-8"))


# T11
async def test_known_limit_a5_a_cut_made_before_the_durable_write_is_not_reported(tmp_path: Path) -> None:
    """A recorded limit, not a promise (#1982, item A5): the router drops the cut flag, so the answer cannot give it.

    Whoever does item A5 changes the last line.
    """
    payload = json.loads(r'{"k\ud800": 1, "k\udfff": 2}')
    assert bounded_json_payload(payload) == ({"k?": 1}, True)
    async with _log(tmp_path) as log:
        router = _router(log)
        router.offer({"type": "mcp_bridge_failed", "timestamp": 1.0, "data": payload})
        assert (await router.drain()).written == 1
        result = await _attached(log).read_event_log(_recent("event_type", "mcp_bridge_failed"), caller=_caller())
    assert result.status == "answered", result.reason
    assert [row["data"] for row in result.output["rows"]] == [{"emitted_at": 1.0, "payload": {"k?": 1}}]
    assert result.output["truncated"] is False
```

### Q-4: `src/probos/cognitive/retraction_rule.py` (base `:292-296`, `_row_bytes`)

SEARCH:
```python
    """The UTF-8 bytes of the row's JSON as the governed query hands it on: each value through
    ``bounded_json_payload`` (``event_log.py:269-271``: the redaction and string cap ``query_governed`` applies before
    its byte cap), then measured as that query measures a row (``event_log.py:319-327``: sorted keys, no ASCII
    escaping, compact), less the columns the event log adds (id, timestamp and four empty ones)."""
    row = {"agent_id": agent_id, "category": SETTLEMENT_CATEGORY, "data": data, "detail": detail, "event": SETTLEMENT_EVENT}
```
REPLACE:
```python
    """The UTF-8 bytes of the row's JSON as the governed query hands it on: ``data`` as the event log stores and
    decodes it (``event_log.py:659`` and ``:281``: two surrogate halves side by side come back as one character), each
    value through ``bounded_json_payload`` (``event_log.py:269-271``: the redaction and string cap ``query_governed``
    applies before its byte cap), then measured as that query measures a row (``event_log.py:319-327``: sorted keys, no
    ASCII escaping, compact), less the columns the event log adds (id, timestamp and four empty ones)."""
    read = json.loads(json.dumps(data, sort_keys=True, default=str))
    row = {"agent_id": agent_id, "category": SETTLEMENT_CATEGORY, "data": read, "detail": detail, "event": SETTLEMENT_EVENT}
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1982 (YYYY-MM-DD), AD-1400 item A3 -- one stored row with half a character no longer fails every EventLog query that covers it.**
- **Cause.** JSON can carry a lone surrogate, half of a two-part character, which UTF-8 cannot encode. The log stores it as an escape. The governed read decoded it, could not measure the row, and answered `failed` to every reader until the row was pruned. An outside MCP server's error text could cause it.
- **Change.** The read shows such a character as `?`, in values, keys and aggregate intents, before it redacts the text. Rows already stored are answered too and are not rewritten. New durable event rows store the `?`, because their write uses the same step. The `data` of a belief-conflict settlement row is now sized as it is stored and decoded, so two halves that join are counted as one whole character. The hash chain verifies as before. Restart; no new setting. Tests: `tests/test_ad1400_a3_a_lone_surrogate_in_a_stored_row.py`. Contract `prompts/ad-1400-a3-a-lone-surrogate-in-a-stored-row-reads-as-a-question-mark.md`.
- **Unchanged.** Who can read, what is redacted, the limits, the audit, and any text that UTF-8 can hold. Slices B to F stay on #1982.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1982 -- AD-1400 item A3: stored text is made encodable where it is read (YYYY-MM-DD, #1982)
- **The rule.** Text from an EventLog row passes one step, `_bounded_redacted_text`, before it is measured or handed on. That step replaces what UTF-8 cannot encode with `?`, then redacts. A reader of the governed query can encode, hash and store every text it gets.
- **On read, not by rewriting.** Any writer may have stored such a character, and the hash chain covers the stored text, so a stored row is never changed.
- **The price.** A new durable row keeps the `?` and not the character. Two keys that differ only in such a character become one. The answer says that it was cut when the read itself meets both keys. It does not say so for a durable row that was cut to one key before it was stored (item A5 on #1982).
- **A writer that sizes its row sizes the stored text as decoded.** The settlement row is sized after the same JSON write and decode the log uses, because two halves stored side by side are read as one whole character. For text without such characters the size is what it was. The size is not a promise about every row: the read has bounds of its own that it does not include (item A6 on #1982).
- **Rejected.** Measuring with a lenient encoder: the next consumer would fail in place of the log.

```

## 11. Acceptance criteria

- [ ] F0 gave 15 failed and 2 passed, then 2 failed and 15 passed on the v1 product; every Q block applied, each SEARCH matched once.
- [ ] For T10's two rows the last measure equals the bytes the read hands on.
- [ ] No text says that a durable row's own cut is reported (T11 records the limit); item A5 stands on #1982.
- [ ] An MCP error holding a lone surrogate, its durable row and a crew `event_log_query` that covers it: answered (T1); a key too (T2).
- [ ] A row stored before the repair is answered and its stored text is unchanged (T3).
- [ ] `verify_chain()` is `(True, None)` after the write and after the read (T1, T2, T3, T9).
- [ ] Text that UTF-8 can hold is untouched (T8); redaction is unchanged (T6).
- [ ] The new file collects 17 nodes and passes; F1-A and F1-B green before the gate; no existing test changed.
- [ ] The mutants give section 6's counts; the campaign recorded.
- [ ] The diff holds three product files, one test file, this contract and the four tracker files.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] #1982 stays with the backlog for slices B to F after the merge.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 6 `Q-` headings in document order (Q-1, Q-2, Q-3, Q-4, Q-K1, Q-K2), one block each: 5 SEARCH/REPLACE blocks and 1 new file (Q-3). Blocks per file: `event_log.py` 1, `event_log_query_tool.py` 1, `retraction_rule.py` 1, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 4 (`src/probos/substrate/event_log.py`, `src/probos/tools/event_log_query_tool.py`, `src/probos/cognitive/retraction_rule.py`, the test file); C2 4. Placeholders: the date in C2 (2). New test functions 11, new nodes 17; existing test functions changed 0. Red-before: 15 failed, 2 passed on the base; 2 failed, 15 passed on v1. Mutants 9, no-op controls 1 (M1 to M9, N1: 14, 14, 3, 1, 6, 1, 14, 2, 2, 0). F1: 2 groups, 34 files (A 20, B 14). F2: 2 files.

## 12. PR paragraph, tracking, what this does not change

> **AD-1400 item A3 (#1982, 2026-12-26): a stored row with a lone surrogate no longer fails the EventLog query.** JSON can carry half of a two-part character. The EventLog stores it as an escape, and the governed read could not encode the row to measure it, so every query that covered the row answered `failed` until it was pruned. An outside MCP server's error text could cause that. The read now shows such a character as `?`, in values, keys and aggregate intents, before it redacts the text. Rows already stored are answered too and are not rewritten, and the hash chain verifies as before. New durable event rows store the `?`, because their write uses the same step. The `data` of a belief-conflict settlement row is now sized as it is stored and decoded, so two halves that join are counted as one whole character. A limit stays: when two keys of a durable event become equal before the row is stored, one is kept and the answer does not say that the row was cut (item A5 on #1982). Who may read, the redaction, the limits and the audit are unchanged. No existing test changed. Slices B to F stay on #1982. Refs #1982.

**Tracking.** Q-K1 and Q-K2; `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#1982`, as slice A's do, so AD-1400 is not reported as finished. No roadmap row. **Slice A's sentence about a raised audit error (note A1 of the issue comment) stays for slice B's tracker commit:** no text here touches it. On #1982 before the PR: add item A5 (the text is in the answer to request `r1ad1400a3`), because Q-K2, the PR paragraph and T11 name it. After the merge: record A3 as done, and correct the comment's `DESIGN_GENERATED` example (section 1).

**Not changed:** who may read; the standing orders (A4); slices B to F; `query()`, `query_structured()`, `get_event_chain()`; the MCP client, the design router and the durable router (item A5); the retraction rule's judgement, outcomes and row content (only its measure changes); any stored row.

## 13. Verified Against Codebase (2026-12-26; main `0de3187ce`, read at `G:\tmp\pr-ad1377b`)

```
grep "ensure_ascii|\.encode\(|json\.(loads|dumps)|_bounded_redacted_text|_canonical_json_size" src/probos/substrate/event_log.py
  112, 659 json.dumps (escaped)      114, 115 the hash's encodes      281, 1211 json.loads
  140 def _bounded_redacted_text     callers 153 204 223 468 1038 1039 1148 1149 1150 1155
  157, 160, 165 _bounded_utf8_text   319-327 _canonical_json_size, its calls 333 348 375
grep "PIIRedactor|redact_all" src/probos/substrate/event_log.py
  26: import    143: redacted = PIIRedactor.redact_all(value)          (the anchor of Q-1, once)
grep "would fail on it|_storable_name" src/
  event_log_query_tool.py 102, 105 (the anchor of Q-2, once), 118, 673
grep the Old texts of M5, M6, M7 in event_log.py
  237: detached[key] = child    469: normalized_intents.add(redacted)    326: ).encode("utf-8")   (each once)
grep "query_governed|read_event_log" src/probos
  protocols.py:179; event_log.py:967; event_log_query_tool.py:386 (the one call), 478; oracle_service.py:633
grep "PROGRESS heading | Era V heading"
  PROGRESS.md:1    DECISIONS.md:11                                      (the anchors of Q-K1 and Q-K2, once each)
```

Read whole or in the ranges named: `event_log.py:1-1441`, `event_log_query_tool.py`, `durable_events.py:1-660`, `pii_redaction.py`, `mcp_bridge/client.py:134-472`, `mcp_bridge/transport.py:70-229` (`response.json()` at `:215`), `ws_event_stream.py:136-231`, `routers/build.py:361-442`, `routers/design.py:135-194`, `retraction_rule.py:225-334` and `:495-579`, `belief_conflicts_tool.py:140-175`, `event_persistence.py:36-116`, `runtime.py:1975-2072`.

**Added in v1.1,** read at the staged v1 candidate (`G:\tmp\bld-ad1400a3`, tree `94907e78a`); the anchor line also at the base:

```
grep "_row_bytes|bounded_json_payload" **/*.py
  src: retraction_rule.py:116 (import), 291 (def), 297, 555 (the one call); durable_events.py:39, 591; event_log.py:269
grep '"data": data, "detail": detail' src/probos (base)
  retraction_rule.py:296                                                 (inside the anchor of Q-4, once)
read retraction_rule.py:285   json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)   (not M8's or M9's Old text)
read event_log.py:659   json.dumps(data, sort_keys=True, default=str)     :281  json.loads(raw_data)
read event_log.py:333-347   a row over 4,096 bytes keeps its columns and gets data {"_truncated": true}
read event_log.py:35, 1008-1009   data over 16,384 stored bytes is replaced in the SELECT
read durable_events.py:591   projected, _ = bounded_json_payload(         (the flag dropped; item A5)
read event_log.py:286-287   the read sets the flag only when the whole data equals {"_truncated": true}
read open_conflicts.py:58-59   MAX_SOURCE_IDS = 16, MAX_SOURCE_ID_CHARS = 256
```

**Added in v1.2,** read at the round 2 candidate (`G:\tmp\bld-ad1400a3`, tree `490fd6ec2`):

```
read retraction_rule.py:130, 529   MAX_LOGGED_ID_CHARS = 96; verdict.source_id[:MAX_LOGGED_ID_CHARS]
read event_log.py:33, 34, 1040     32 list items; 512 characters for a string of data; 256 for the agent id column
```

**Added in v1.3,** read at the base and at the round 3 candidate (`G:\tmp\bld-ad1400a3`, tree `714fee0f7`):

```
read event_log.py:1000, 1008-1009, 1040 (base)   substr(agent_id, 1, 257); the 16,384-byte CASE on data; the 256 cap (bounds not in _row_bytes)
read retraction_rule.py:292-299 (base), 292-301 (candidate)   the two bodies differ by the write and decode of data only
read retraction_rule.py:528-547 (candidate)   the row's data: str keys; str and int values, lists of str; JSON gives such data back unchanged
read retraction_rule.py:46-47 (candidate), 292 (base)   "as the governed query hands it on", the base's own words (item A6)
```

**By reading only, to be run first:** section 9. **From an earlier round, by its reviewer's probe and not run here:** SQLite refuses a lone surrogate with `UnicodeEncodeError` (slice A's contract, section 1).

## 14. Absence Verified (2026-12-26, same tree)

```
CLAIM: only event_log.py, durable_events.py and retraction_rule.py use the helper or its public form
RUN:   Grep "_bounded_redacted_text|_canonical_json_size|bounded_json_payload|_decode_event_data|_detach_json_value" **/*.py
FOUND: src: event_log.py; durable_events.py:39, 591; retraction_rule.py:47, 116, 293, 297. tests: ad1129, ad1195 seam, ad1427 s2b1 and s4
HOLDS: yes

CLAIM: the helper is not on the hashed path
RUN:   the same Grep, its lines in event_log.py set against log (624-738), _insert_chained_row (772-821), verify_chain (1263-1325)
FOUND: no caller in the three ranges; audit_governed_query calls it (1148-1155) before it calls log (1157)
HOLDS: yes

CLAIM: durable_events.py encodes or dumps stored text nowhere but in its own size measure
RUN:   Grep "json\.dumps|\.encode\(|JSONResponse|surrogate" src/probos/substrate/durable_events.py
FOUND: 585 (a docstring), 586 (json.dumps, escaped, no encode)
HOLDS: yes

CLAIM: no DESIGN_GENERATED event is emitted past the stream check
RUN:   Grep "DESIGN_GENERATED" src/probos, then Grep "DesignGeneratedEvent" src/probos
FOUND: routers/design.py:177 (the check), 191 (the one emit, after it); declarations in event_persistence.py:59, events.py:326, event_registry/pipelines.py:32. The class: events.py:324 only, its definition
HOLDS: yes

CLAIM: no existing test pins the old behaviour of the helper on a surrogate
RUN:   Grep "ud[89a-f][0-9a-f]{2}|surrogate" over the test files of ad1129, ad1195, ad1400 sa, ad1427, and "surrogate|ud8|xD8" over bf1100, ad1224, ad1428, ad1378 s2, ad1240, ad1337
FOUND: ad1400 sa T14 wants "?" in an audit row, which stays; ad1427 s4 lines 96 and 192 test the support reader's own text; the others test their tools' own refusals
HOLDS: yes, for those files; the other test files run in the gate

CLAIM (v1.1): no other writer measures raw data through the helper and then stores the raw data
RUN:   Grep "bounded_json|_canonical_json_size|query_governed" src/probos
FOUND: durable_events.py:591 (stores the projection itself, so it measures what it stores) and retraction_rule.py:297 (Q-4)
HOLDS: yes, for writers that use the helper. action_accounting.py:75-78 bounds its text by a count of printable characters, not through it

CLAIM (v1.1): of the projection's cuts, only a dropped key leaves no mark in the stored row
RUN:   Read event_log.py:140-147 and 186-266
FOUND: marked: long text "[TRUNCATED]"; too deep, out of range or of another type {"_truncated": true}; too many items "_truncated"
       unmarked: a key that is not a str (220-222), a key equal to one already kept (226-228)
HOLDS: yes

CLAIM (v1.1): no test patches or calls _row_bytes today
RUN:   Grep '"_row_bytes"|\._row_bytes|import _row_bytes' **/*.py on the v1 candidate
FOUND: nothing
HOLDS: yes
```

## 15. Prior Art and Blind Spots

**Internal:** the same rule at `open_conflicts.py:279` and `event_log_query_tool.py:107`; followed. Slice A's contract, section 11, proposed this place. **External:** no search; this is ProbOS plumbing around one documented Python error handler.

**Blind spots considered.** The aggregate reads the decoded row and not the projected one (`event_log.py:1078`), and passes the helper on its own (`:468`): T4. Keys can become equal: T5. Slice A's own guard is now a second layer: section 6. The tool has a second measure that would raise if the store only stopped raising: M7. Considered and left out: cleaning the MCP client's error text at its source, which would heal one writer and no stored row.

**Missed in v1:** v1 asked whether measure and read use the same helper, and not whether they give it the same string. JSON is not neutral for surrogates: writing and reading back joins two halves.

## 16. Revision 1 (v1.1, 2026-12-26, after review round 1: NOT READY)

| Finding | Decision | What changed |
|---|---|---|
| 1, P2, regression, injected-only: the settlement row is measured too small when halves join | upheld by reading and arithmetic; repaired in the consumer, as the reviewer proposed | D7, Q-4, T10 (2 nodes), M8 and M9, P8 to P10, the size and "may not" lists, C1's paths, the consumer table |
| 2, P2, not a regression: a durable row's own cut is not reported | upheld; the claim is narrowed, the gap goes to item A5 | section 2 limits, T5's docstring, T11, Q-K2, the PR paragraph |
| 3, P3: the PR paragraph had no date | upheld | section 12; section 3's sentence on dates |
| 4, P3: the writer census | upheld; the reviewer's figures stand, marked as his | section 1 |

**Why finding 2 is not repaired here:** the gap is older than this item, needs a mark in the stored row and a reader for it, and changes the durable row's format, which has its own tests. This item only had to stop claiming more than is true.

**Also changed:** the red counts of M1, M2, M3, M5 and M7, because the new nodes join them; Q-K1 has one sentence on the settlement row; the raw limit of 16,384 bytes is stated (section 2). **Not changed:** Q-1, Q-2, and what T1 to T9 assert.

### Revision 2 (v1.2, 2026-12-26, after review round 2: NOT READY, two claims, no product regression)

| Finding | Decision | What changed |
|---|---|---|
| 1, P2, injected-only, not a regression: "for any `data` the settlement writer builds" is too broad | upheld by reading; the claim is narrowed to the crew tool's bounds, nothing is repaired | section 2 (the bounds and the limit), section 4, section 8.1, Q-K2's bullet, one line of section 11, section 14 |
| 2, P3: the reason T11 is red on the base | upheld by reading | sections 3 and 5 |

**Not changed:** Q-1 to Q-4, Q-K1, the PR paragraph (both say how the row is sized, not that the two sizes are equal), every count, the red numbers and the mutation table. The product and test files keep their bytes, so the campaign of record and the F0 and F1 runs stand. Only commit C2 is rebuilt (`DECISIONS.md`, then the generator and F2).

### Revision 3 (v1.3, 2026-12-26, after review round 3: NOT READY, one claim, no product regression; then the round-three brake)

**The brake's decision: continue, by deletion.** Three rounds each broke the same kind of sentence, "the measure equals what the read hands on", at a new place; rounds 2 and 3 did so at bounds of the read that the measure does not apply, on the base too. A narrower sentence would invite a fourth. D7 itself held in rounds 2 and 3.

| Finding | Decision | What changed |
|---|---|---|
| 1, P2, ordinary, not a regression: the claim is false inside its own bounds, for a registered agent id of 201 characters that the redaction lengthens past 256 (658 measured, 543 read, `truncated` true) | upheld by reading; the claim is deleted, not narrowed; the base's behaviour under it is item A6 on #1982 | D7's heading, table and one sentence; section 2 (limits); section 4; Q-K1, Q-K2, one line of section 11, the PR paragraph; section 8 |
| 2, P3, ordinary, not a regression: `HeldConflicts.hold` bounds a copy of the agent id with its whitespace collapsed, not the id itself | upheld by reading; the table that said otherwise is deleted | section 2 (the table); sections 13 and 14 (the evidence that served only that table) |

**What stays, and why it holds.** JSON gives text without surrogates back unchanged, and so does the `replace` encode, so for such a row the measure is the base's. For halves that join, the measure copies the log's own write and decode. T10 pins its two rows.

**Not changed:** Q-1 to Q-4 to the character, every SEARCH text, every count, the red numbers and the mutation table. The four product and test files keep their bytes, so the campaign of record and the F0 and F1 runs stand. Only the contract and commit C2 are rebuilt (`PROGRESS.md`, `DECISIONS.md`, then the generator and F2). Q-4's docstring opens with the base's own words, "as the governed query hands it on"; item A6 corrects them where it changes the measure.
