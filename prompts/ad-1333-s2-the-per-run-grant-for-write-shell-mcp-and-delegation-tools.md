# AD-1333 slice 2 -- the per-run grant for write, shell, MCP and delegation tools

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28 (round 1)

**Status:** ready to build. **Issue:** #1537; this slice ends it. **Number:** AD-1333, as the issue gives it. No new number.
**Dependencies:** slice 1 (PR #2298, on main).
**Base:** `G:\tmp\bld-ad1333s2-base`, main `2c9d62f94`. Line numbers are readings of that tree; the blocks go by text. Of the files the blocks touch, main `655eb42e4` changes only the trackers and the ledger pair.
**Size:** 5 product files, 1 new test file (59 cases), 3 existing test files (one block each), 3 docs under `docs/development/` (one by hand, two generated), the trackers and the ledger pair. No block touches a file of BF-1016 slice 3 (`action_billets.py`, `sub_tasks/compose.py`, `cognitive_agent.py`, `proactive.py`).

**Length.** This file is over the 900-line aim: about two thirds of it are the blocks and the test file. Two commits, C1 and C2, follow this contract.

**Not run.** No test, probe or mutant was run for this contract. Each "red before" and each mutant result below is read from the code, and your run is the first measurement.

## 1. Problem

Slice 1 lets a script call the agent's read-only tools. `ShipCalls._refusal` refuses every other tool (`ship_call.py:258`). Two acceptance lines of #1537 remain:

- a write tool passes the direct call's route when the caller grants it;
- an `escalate` decision fails the nested call with its reference and never blocks the script.

Slice 1 left four points that a write makes matter:

| Point | On the base |
|---|---|
| a late write has taken effect, and its answer does not say so | `_run`, 210-211: "did not answer within" |
| a worker that outlives the 5 s wait has no owner | `close`, 104 and 111: the only strong reference ends with the method |
| a tool that ends the worker's own task leaves its caller waiting | `_serve`, 155-156: `raise` before the answer is set |
| a log handler that raises while the guard reports ends the worker | `_serve`, 157: the log call is inside the handler, before the answer is set |

## 2. Decisions

### 2.1 The grant: designs in rank order

| # | Design | Adds | Verdict |
|---|---|---|---|
| **1** | `run_python` takes `ship_tools`, a list of tool names. The parameter exists only when a second switch, `ship_call_grants_enabled`, is on as well. `_refusal` admits the read set or the named set; the offer check and the route after it stay as they are | one condition, one parameter, one config field | **chosen** |
| 2 | the same, without the second switch | one field less | rejected: an operator who turned on the reads was told they were read-only, and would get writes at the merge without choosing them |
| 3 | the script grants itself (`ship.grant(...)`) | a new relay operation | rejected: the grant would not be in the model's recorded call, and the issue asks for a grant "from the caller" |
| 4 | an operator's list of grantable tools in config | a second policy beside the permission ladder and the offer | rejected: no acceptance line asks for it |

Design 1 adds the least text and state of those that keep the operator's choice. The grant is part of the arguments of the recorded `run_python` call, and it ends with that call, because `ShipCalls` is made for each one (`agentic_loop.py:2788-2794`).

Rejected as well, one line each: pausing a script until an approval (the issue: a script never waits on a human); sending the late result of a granted tool (it would undo slice 1's cap answer); waiting without limit in `close()` (a stuck tool would hold the agent); accepting the canonical id of an aliased tool (a direct call is an exact match on the offered name, `agentic_loop.py:2663`).

### 2.2 The same route as a direct call

A nested call and a direct call both enter `self._executor.invoke` of the **same executor object** (`agentic_loop.py:2791` and `2800`), with the same agent id, department, rank and context. This slice does not touch that call (`ship_call.py:185-188`).

| Control | Where it stands | Nested call |
|---|---|---|
| offer | `agentic_loop.py:2663` | `_refusal`, `ship_call.py:260`, against the same `offered` set. Tested |
| plan mode, confinement, deferred schemas, approval inbox | `agentic_dispatch.py:834-976`, state of the executor object | same object. Plan mode and confinement tested |
| permission ladder, maintenance lock, stop gate | `registry.py:405`, `429-476`, `479-490` | inside the same `invoke`. Restriction and lock tested |
| consensus tier of an MCP tool, and its own authorisation | `agentic_dispatch.py:1844`, `1909-1932` | inside the tool. The vote is tested against a consensus-tier tool, for both outcomes |
| command policy and escalation (AD-1328) | `swe_harness/tools.py:1528-1538`, `1599-1609` | inside the tool. Tested: reference given, nothing started, one start after approval |
| child environment (BF-890) | `swe_harness/tools.py:1618` | inside the tool. The same test compares the start's `env` |
| effect broker (AD-1316) | `executor.py:854-870` | see 2.3 |
| durable rows | the hooks of the executor | the nested call has its own run id, as in slice 1. Tested over the whole chain |

**What a script can name does not widen what the agent may do.** A name in `ship_tools` lifts one refusal only: "is not one of the read-only tools". The offer check comes after it and the route after that. `run_python` stays refused when it is named.

**What `ship.tools()` lists.** An offered name can be a provider's alias of the tool's id. The list finds the tool as a direct call does (`executor.py:643-658`): by the registered ids that claim the name. One claimant is listed under its offered name, whatever the length of its id. A name that two tools claim is not listed, and calling it gives the direct call's refusal. Test 19.

Four tools need the loop's own presentation object, which a nested context does not carry (`_KEPT_OUT`, slice 1): `claim_work_item`, `discover_work_items`, `review_requests` and `read_owned_steps`. They refuse such a call before they act (`work_item_pull_tool.py:157-163`, `review_requests_tool.py:185-188`). They stay direct calls.

### 2.3 Strict mode

With the effect broker required, `run_python` itself is refused until an isolation backend proves containment (`effect_broker.py:121`, `effect_adapters.py:168` and `178`; held by `tests/test_ad1316_real_effect_routes.py:385-388`), and the loop makes no `ShipCalls` (`agentic_loop.py:2789`). So no script runs there and no nested call exists. Without the broker a direct call has none either. This slice changes neither side.

### 2.4 How a nested call ends (return-path table)

"Stands" is the suffix `. The call had begun, and what it did stands: check before you repeat it`. It is added for a **granted** tool only. "Told" is the line the loop shows the model after the script's own result (2.5). Every row of the graph and ledger comes from the executor's hooks, so a call refused before the executor has none.

| # | Ending | What the script receives | Record | Caller waits for | Told | Test (section 5) |
|---|---|---|---|---|---|---|
| 1 | answered | the masked JSON | started and ended rows | the tool | yes | 2, 14 |
| 2 | not named | `is not one of the read-only tools...` | none | nothing | no | 4 |
| 3 | named, not offered | `is not one of your tools in this run` | none | nothing | no | 4, 5 |
| 4 | `run_python` | `a script may not start another script` | none | nothing | no | 4 |
| 5 | malformed `ship_tools` | no script starts: `ship_tools is a list of tool names.` | that of the `run_python` call | nothing | no | 17 |
| 6 | refused by the route (restriction, lock, plan mode, confinement) | the direct call's text, no suffix | as the direct call | the route | yes | 3 |
| 7 | vote lost | `consensus_blocked`, as a direct call | as the direct call | the vote, under the caps | yes | 5 |
| 8 | escalated | the refusal with `request <id>` in it | the request is filed as for a direct call | the filing, not the approval | yes | 6 |
| 9 | the tool's own error | that text, no suffix | as the direct call | the tool | yes | 8 |
| 10 | raised | the type's name, stands | failed row | the tool | yes | 7 |
| 11 | cut at a cap (one call, or all calls) | the cap's text, stands | cancelled at the tool | the cap | yes | 7 |
| 12 | late: returned or failed after the cap | the cap's text, stands | ended rows | the tool | yes | 9 |
| 13 | late: denied after the cap | the cap's text, no suffix | denied | the route | yes | 9 |
| 14 | over the bytes cap | the cap's text, stands; later calls the same text without it | ended rows | the tool | yes | 7 |
| 15 | no JSON form | that text, stands | ended rows | the tool | yes | 7 |
| 16 | could not be masked, or the masker raised | withheld, stands | ended rows | the tool | yes | 10 |
| 17 | the tool cancelled itself | `could not finish this call`, stands | as the direct call | the tool | yes | 7 |
| 18 | the worker is lost during the call (its task is cancelled by the tool, a `BaseException`, a log handler that raises) | the call in progress: `could not finish this call`, stands; whoever waits behind it and whoever asks later: `the ship has stopped answering this script's calls`, no suffix | what the executor wrote before | nothing further | yes | 12 |
| 19 | the script ended first | nothing: the script is gone | cancelled at the tool, or ended rows if it finishes | `close()`: at most 5 s | yes | 13, 20 |

Row 6 and row 9 are passed on as the executor gives them, so their text is the direct call's. The executor's own "masking failed" error is one of these, and a nested call adds nothing to it.

### 2.5 The model is told

A script can swallow an answer, print nothing, or be stopped by its own timeout in the middle of a write. So the model is shown one line from the ship after the result of `run_python`: `[calls made with ship_tools: write_file 2. What they did stands, however the script ended]`. It names tools and counts, no parameter and no result. A script that began no granted call has no line. Issue line 5 says that the script's own output is the only thing that returns; this line is the one exception, and it exists only for calls that can change something.

`ShipCalls.told` writes the line. The loop keeps it on the call's result as `ship_line`, and both places that put a tool result into the history add it after the message bound, where BF-1136 adds its frame (`agentic_loop.py:2258-2264`, `2287-2301`). Test 20 reads the model's next request for each form a result takes: small, stored and shown as a pointer (AD-1240), rendered shape-first (BF-728), an error, and the text of an exception.

- **Not in the output.** The recorded result keeps the tool's own text (test 20). `ship_line` is a class attribute that the loop sets on the instance, as `effect_correlation` is, because three tests pin the fields of `ToolCallResult`.
- **Masked** by the masker of the loop's executor, as the script's answers are (test 15).
- **Bounded** by its own limit: at most 500 characters of names and counts (test 21). It is outside `tool_result_max_chars`, as BF-1136's frame is, so the message can pass that cap by the length of the line.

| # | Where the line rides | Verdict |
|---|---|---|
| **1** | after the bound, beside the text | **chosen**: one attribute, one assignment, two additions |
| 2 | a result type of its own, inside the bound, as a delegation's evidence is | rejected: a type for each mix with the guidance and delivery extensions, and reserved space in `prepare_result`, the formatter and `RenderMask`. A failed delivery shows its bounded code only (`agentic_loop.py:881-885`), so the line would be lost there |
| 3 | in the output or the error text | rejected: a stored result is shown as an outline (`result_offload.py:640-677`), and a long one is cut |
| 4 | no line | rejected: after a timeout in the middle of a write the model would read the timeout and nothing about the write |

### 2.6 The worker's lifetime

- The answer is set in a `finally`, so the caller is answered also when the worker ends in that same step.
- `_let_go`, a done callback of the worker, answers everybody else who waits. A later `call` sees `worker.done()` and is refused.
- `_ENDING`, a module set, holds the worker from `close()` until it ends. The event loop holds a task only weakly ([Python docs](https://docs.python.org/3/library/asyncio-task.html)).
- The loop of `_serve` runs only while `_worker` is set, so a worker that outlasted `close()` ends after its call and serves nothing else.
- **`SystemExit` and `KeyboardInterrupt` from a tool are not handled here.** The guard names `Exception` and cancellation; a direct call catches `Exception` (`agentic_loop.py:2943`). Nothing more is claimed about them.

### 2.7 Delegation

A direct call's text holds the evidence frame of a delegation, put there by `format_tool_result_content` (`agentic_loop.py:872-912`), not by the tool. A script would get the output without it. `_shown` adds the evidence, as JSON, under `evidence`. In the run graph the delegated run already hangs from the nested call (`run_reducer.py:469-508`); test 18 holds that and passes on the base.

**Limits, stated plainly.** The caps of slice 1 hold for granted calls: 30 s for one call and 120 s for all by default, up to 300 s and 3,600 s by config. A delegation or a vote that takes longer is cut, and row 11 is its answer. A Tier-1 script keeps the host account's file access and sockets; the grant neither governs nor widens that.

### 2.8 ad-1337 R5 (unmasked repository guidance): out, it stays on #1820

- It is not a grant matter. The text reaches the system prompt of every direct run and of the Copilot adapter (`agentic_loop.py:1763`, `copilot_adapter.py:753`), with this feature on or off.
- Masking the appended text would be the wrong repair. `render_repository_instructions` cuts each file's text (256 bytes at least, by budget) and escapes it before it is appended (`repository_instructions.py:537`, `569-696`). A registered value split by the cut would no longer match. The text must be masked whole before the cut, with a rule for a failed pass, at two callers.
- It masks more and allows nothing, so it needs no Captain decision. **Recommendation:** its own small contract next.

### 2.9 Authority

No part of this needs the Captain to build. No control is weakened: every control of 2.2 stays in the path, and both switches are off by default. Turning either one on is his decision and is not taken here.

## 3. Operation order and commits

1. **C0**: this contract.
2. **F0** (scratch): T-1 on the base, for the red-before readings.
3. **C1**: U-1 to U-5, T-1 to T-5, then `scripts/gen_config_reference.py` and `scripts/check_config_facade.py --update-baseline`. Body: `Refs #1537.`
4. **C2**: U-K1, U-K2 and the ledger pair by `scripts/gen_ad_ledger.py`.

**May not:** change `tools/executor.py`, `tools/registry.py`, `agentic_dispatch.py`, `run_reducer.py`, `fetch_broker.py`, `result_offload.py`, `render_masking.py`, `swe_harness/tools.py` or any tool; add a tool to `SCRIPT_READ_TOOL_IDS`; arm a switch in `config/system.yaml`; change `tests/test_ad1333_ship_call.py` or `tests/test_ad1333_off_golden.py`.

**Hard stops:** a SEARCH text that does not stand exactly once; an existing test outside T-2 to T-4 that needs a change; a changed row in the config baseline other than `ship_call_grants_enabled` and the digests and count that follow from it.

**No stop:** another change moved the pinned count of config fields. T-3's number is then the base's plus one.

## 4. Census: what moves

| Item | Moves | Why the rest cannot |
|---|---|---|
| `test_ad1270e2e_operations_models.py` | one line (T-2) | it pins the model's dump |
| `test_ad1270e1_config_facade.py` | one count (T-3) | it pins the number of fields |
| `test_ad1152_agentic_correlation.py` | one line (T-4) | it pops added fields |
| `config-profiles.yaml` | one row, three counts, the note (T-5) | a default-off flag must be listed |
| `config-reference.md`, `config-facade-baseline.yaml` | generated | one field |
| route census of the render seam (`test_ad1337_render_seam.py:676`) | no | it names `ShipCalls._run`; that `invoke` call stays in it, and none is added |
| result census of the render seam (`test_ad1337_render_seam.py:612-641`) | no | no result is built in an added line, `capture` and `final` stay one each, and `ship_line` is set after `final`, so the first `object.__setattr__` still follows it |
| pinned fields and dumps of `ToolCallResult` (`test_ad1151_durable_tool_outputs.py:1012`, `test_ad1200_repository_instruction_wire.py:338`, `test_ad1191_delegated_evidence.py:140`, the `asdict` goldens) | no | `ship_line` is a `ClassVar`, which `fields` and `asdict` leave out |
| delivery and bound tests (`test_ad1240_tool_result_delivery.py`, `test_ad1148_tool_result_bounds.py`, `test_bf946_read_only_delivery_failures.py`, `test_ad1361_slice_notes.py`, `test_bf1136_s1_web_text_frame.py`) | no | `prepare_result` and the formatter are not touched, and the added text is empty without a granted call |
| method count of the loop (`test_ad1324_srp_layout.py:55`, `84`) | no | no method is added to `AgenticLoop` |
| write census (`test_ad1344_constitution_write_refusal.py:750-756`) | no | no added call is named `write_text`, `unlink`, `rename`, `save` or another listed name; `replace` counts only on `os` |
| schema golden (`test_ad1179_tool_schema_golden.py`) and slice 1's off golden | no | the parameter and the text exist only with both switches on |
| undeclared-parameter guards (`test_ad1179_parameter_vocabulary_guards.py`) | no | `run_python` still refuses an unknown key first |

## 5. Tests

T-1 is `tests/test_ad1333_s2_ship_grants.py`. It imports only names that stand on the base, so each case fails at its own assertion there.

| # | Test (cases) | On the base |
|---|---|---|
| 1 | `test_without_both_switches_the_parameter_is_unknown` (3) | passes; guards the switches |
| 2 | `test_a_granted_call_runs_as_the_direct_call_does` | red: `nested == direct` |
| 3 | `test_a_granted_call_is_refused_where_the_direct_call_is` (4) | red: `nested == direct` |
| 4 | `test_a_tool_runs_only_when_it_is_named_and_offered` (4) | `named-not-offered` red: the text; the other three pass |
| 5 | `test_an_mcp_call_goes_to_the_vote_as_a_direct_call_does` (2) | red: `nested == direct` |
| 6 | `test_an_escalated_command_gives_its_reference_and_runs_once_approved` | red: `filed for review` not in the text |
| 7 | `test_an_ending_that_hides_the_outcome_says_the_call_had_begun` (12) | the 6 `write_file` cases red: the reply; the 6 `read_file` cases pass |
| 8 | `test_a_granted_tools_own_error_is_passed_on_as_it_is` | red: the reply |
| 9 | `test_a_late_answer_says_the_call_had_begun_unless_it_was_refused` (3) | red: the reply |
| 10 | `test_what_is_withheld_says_the_call_had_begun` (3) | red: the reply |
| 11 | `test_a_delegations_evidence_reaches_the_script` | red: `"result" in reply` |
| 12 | `test_a_worker_that_ends_leaves_no_caller_waiting` (6) | red: the 3 `read_file` cases by `TimeoutError` after 5 s each; the 3 `write_file` cases at the first reply |
| 13 | `test_a_worker_that_outlasts_its_script_is_kept_until_it_ends` | red: the worker is in no set |
| 14 | `test_the_whole_chain_of_a_granted_write` | red: `target.is_file()` |
| 15 | `test_the_ships_line_counts_the_granted_calls_that_began` | red: a reply holds no result |
| 16 | `test_the_grant_is_offered_only_when_on` | red: the schema has no `ship_tools` |
| 17 | `test_a_malformed_grant_starts_nothing` (3) | red: the error's text |
| 18 | `test_a_delegation_from_a_script_hangs_from_its_call` | passes; holds 2.7 |
| 19 | `test_a_granted_tool_is_listed_when_one_tool_claims_its_name` (3) | red: `nested == direct` |
| 20 | `test_the_ships_line_reaches_the_model_whatever_becomes_of_the_result` (6) | red: `assert line` |
| 21 | `test_the_ships_line_has_its_own_limit` | red: a reply holds no result |

By the code: 59 cases, 46 red on the base and 13 that pass (1, three of 4, six of 7, 18).

**Acceptance lines:** write with a grant, same route: 2, 3, 5, 14. Without a grant: 4. `escalate`: 6. No hang: 7, 12. Off: 1 and slice 1's golden.

**Test 20 is at the model's boundary.** It runs the real loop, delivery store and bound, and reads the text of the second request. Only the script is a stand-in: a tool named `run_python` that makes one granted call through the `ShipCalls` the loop gave it. Test 14 has the same line through the real sandbox.

**The host's scheduler (BF-1030).** Test 14 starts a real child that must end inside the 30 s execution timeout (`operations.py:351`), so it carries `process_timing`. No other case starts one: `_python` replaces `SubprocessSandbox.run`, and test 6 replaces the start of the command. The caps of 0.05 s and the 0.01 s wait are given to tools that never answer or never let go, so a slow host changes when they run out and not the verdict. The 5 s and 10 s limits end a hang; the work under them is in this process.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

SC is `src/probos/tools/ship_call.py`, CE is `src/probos/tools/code_execution_tool.py`, AL is `src/probos/cognitive/swe_harness/agentic_loop.py`. The number is the test of section 5 that must go red; others may as well.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | SC | `if tool_id not in SCRIPT_READ_TOOL_IDS and tool_id not in self.granted:` | `if False:` | 4 (`not-named`, `another-named`) |
| M2 | SC | `if tool_id not in self._offered:` | `if False:` | 4 (`named-not-offered`), 5 |
| M3 | SC | `held.granted = granted` | `pass` | 14 |
| M4 | SC | `("ship_call_enabled", "ship_call_grants_enabled")` | `("ship_call_enabled",)` | 1 |
| M5 | SC | same Old as M4 | `("ship_call_grants_enabled",)` | 1 |
| M6 | SC | `self._untold = True` | `pass` | 7, 9, 10, 12 (`write_file` cases) |
| M7 | SC | `self._untold = False  # refused before the tool ran` | `pass` | 9 (`denied`), 10 (`denied`) |
| M8 | SC | `self._untold = False  # the tool's own answer` | `pass` | 8, 3 (`_locked`) |
| M9 | SC | `self._untold = False  # the script has the result` | `pass` | 2 |
| M10 | SC | `if tool_id not in SCRIPT_READ_TOOL_IDS:  # a granted call` | `if True:` | 7 (`read_file` cases), 15 |
| M11 | SC | `reply = {"error": reply["error"] + _STANDS}` | `pass` | 7, 9, 10, 12 (`write_file` cases) |
| M12 | SC | `while self._worker is not None:` | `while True:` | 13 |
| M13 | SC | `_ENDING.add(worker)` | `pass` | 13 |
| M14 | SC | `if self._worker.done():` | `if False:` | 12 |
| M15 | SC | `self._worker.add_done_callback(self._let_go)` | `pass` | 12 |
| M16 | SC | `finally:  # also when the worker ends here: its caller does not go on waiting` | `else:` | 12 |
| M17 | SC | `json.dumps(_shown(result), default=str)` | `json.dumps(result.output, default=str)` | 11 |
| M18 | SC | `llm_function_name_claimants(tool_id, known)` | `[tool_id]` | 5, 19 |
| M19 | SC | `(SCRIPT_READ_TOOL_IDS \| self.granted)` (one `\|` in the file; the backslash is this table's) | `SCRIPT_READ_TOOL_IDS` | 5 |
| M20 | AL | `web_frames.frame(use, tool_result, message["content"]) + tool_result.ship_line` | `web_frames.frame(use, tool_result, message["content"])` | 20 (all but `flattened`) |
| M21 | AL | `+ trb.result.ship_line` | `+ ""` | 14, 20 (`flattened`) |
| M22 | CE | `if granted is None:` | `if False:` | 17 |
| M23 | CE | `*armed_ship_calls(cfg, ctx, granted)` | `*armed_ship_calls(cfg, ctx)` | 14 |
| M24 | AL | `object.__setattr__(tcr, "ship_line", script_calls.told())` | `pass` | 14, 20 |
| M25 | SC | `result = await self._executor.invoke(` | `result = await self._registry.get_tool(tool_id).invoke(params, {}) if True else await self._executor.invoke(` | 3 |
| M26 | SC | `shorten(self._masked(made), _TOLD_CHARS, placeholder=" ...")` | `self._masked(made)` | 21 |
| M27 | SC | `shorten(self._masked(made),` | `shorten(made,` | 15 |
| M28 | SC | `if not self._granted_calls:` | `if False:` | 15 |
| M29 | SC | `self._registry.get_tool(claimants[0])` | `self._registry.get_tool(claimants[0][:128])` | 19 (`id-past-128-bytes`) |
| M30 | SC | `if len(claimants) == 1 else None` | `if claimants else None` | 19 (`two-claimants`) |
| control | SC | `ended the worker that answers a script` | `ended the worker which answers a script` | none |

Thirty mutants and a control. Run each on T-1. By the code, M12 waits 5 s once, M14 and M15 5 s in each of six cases, and M16 10 s in each of four cases of tests 7 and 10; the tests' own clocks bound them. None of these mutants makes `close()` wait its 5 s on T-1.

## 7. Focused groups, checks, host time

| Group | Files |
|---|---|
| G1 relay and tool (177 functions, a slice-1 reading, plus the two AD-1333 files) | `test_sandbox_fetch_broker`, `test_ad1066_code_execution_tool`, `test_ad1247_execution_audit`, `test_ad1278_audit_durability`, `test_issue1417_run_python_child_ownership`, `test_issue1421_http_fetch_safe_methods`, `test_bf734_ship_helper_not_a_package`, `test_bf781_execution_tool_claims`, `test_bf785_ship_fetch_is_offered_only_when_usable`, `test_bf786_run_python_describes_itself`, `test_ad1333_ship_call`, `test_ad1333_off_golden` |
| G2 loop and graph | `test_ad1191_delegation_wire`, `test_ad1329_run_reducer`, `test_ad1329_run_evidence`, `test_ad1152_agentic_correlation`, `test_ad1147_parallel_tools`, `test_ad1179_tool_schema_golden`, `test_ad1179_parameter_vocabulary_guards`, `test_ad1240_tool_result_delivery`, `test_bf946_read_only_delivery_failures`, `test_ad1361_slice_notes`, `test_ad1148_tool_result_bounds`, `test_ad1151_durable_tool_outputs`, `test_ad1191_delegated_evidence`, `test_ad1200_repository_instruction_wire`, `test_bf1136_s1_web_text_frame`, `test_bf754_mcp_callable_definitions`, `test_ad1324_srp_layout` |
| G3 config (218 functions, a slice-1 reading) | `test_ad1270e1_config_facade`, `test_ad1270e2e_operations_models`, `test_ad1185_config_profiles` |
| G4 censuses | `test_ad1337_render_seam`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1344_constitution_write_refusal`, `test_ad1346_admission_service`, `test_ad1346_admission_subprocess_plumbing`, `test_ad1356_s2_tool_effect_table`, `test_bf1030_process_timing_marker` |
| G5 routes | `test_ad1328_s2b_tool_router_shell`, `test_ad1019c_adapter_tiers`, `test_ad1316_real_effect_routes` |
| G6 ledger | your ledger group |

T-1 runs alone and with `-n 2 --dist=loadfile` under `scripts/_gate_pytest_plugin.py`. It has no sleep; four cases of test 7 wait on a 0.05 s cap, and test 13 on a 0.01 s one. Its files are under `tmp_path`.

**Repository checks.** Moved: `gen_config_reference.py`, `check_config_facade.py`, `check_config_profiles.py` (one field), `gen_ad_ledger.py --check` (C2). Not moved: `check_seam_contracts.py` (no name in `docs/development/seams` changes), `check_store_registry.py` (no store), `check_architecture_principles.py` (no new module; `ShipCalls` has 13 methods and under 300 lines, against limits of 15 and 500, by my count). `compileall` must pass.

**Host time.** Readings from `tests/fixtures/file_durations.json`: `test_ad1185` 29.7 s, `test_ad1270e1` 11.5 s, `test_ad1247` 9.8 s, `test_ad1152` 6.9 s, `test_ad1200` 5.7 s, `test_ad1191` 3.7 s, `test_ad1151` 1.5 s, `test_ad1191_delegated_evidence` 1.4 s, `test_ad1270e2e` 1.2 s, `test_ad1066` 1.0 s, `test_bf754` 0.9 s, `test_sandbox_fetch_broker` 0.4 s, `test_ad1019c` 0.3 s, `test_ad1148` 0.1 s. `test_ad1240`, `test_bf946`, `test_ad1361` and `test_bf1136_s1` have no reading there. T-1 and the mutation run are not measured, so no total is given.

## 8. Implementation

Every added line is ASCII. Each SEARCH stands once on the base.

### U-1: `src/probos/config_models/operations.py` (one block)

SEARCH:
```python
    ship_call_enabled: bool = False
```
REPLACE:
```python
    ship_call_enabled: bool = False
    # AD-1333: a run_python call may also name, in `ship_tools`, others of the agent's own tools for its script to call:
    # write, shell, MCP and delegation tools. Each call takes the route a direct call takes. Needs ship_call_enabled.
    # Its own switch, so that turning on the reads turns on nothing else. Default OFF.
    ship_call_grants_enabled: bool = False
```

### U-2: `src/probos/tools/ship_call.py` (twenty-one blocks)

**1.** SEARCH:
```python
this run. The script holds no authority of its own.
```
REPLACE:
```python
this run. The script holds no authority of its own. Any other tool needs a grant as well: the ``run_python`` call names
it in ``ship_tools`` (``execution.ship_call_grants_enabled``), and it must be in the offer too.
```

**2.** SEARCH:
```python
import uuid
from dataclasses import dataclass
```
REPLACE:
```python
import uuid
from collections import Counter
from dataclasses import dataclass
from textwrap import shorten
```

**3.** SEARCH:
```python
from probos.tools.effect_tiers import ROUTINE_TOOL_IDS
from probos.tools.executor import tool_call_scope, tool_recording_scope
```
REPLACE:
```python
from probos.tools.delegation_evidence import DelegatedToolResult
from probos.tools.effect_tiers import ROUTINE_TOOL_IDS
from probos.tools.executor import tool_call_scope, tool_recording_scope
from probos.tools.protocol import ToolResult
```

**4.** SEARCH:
```python
_END_SECONDS: Final = 5.0
```
REPLACE:
```python
_STOPPED: Final = "the ship has stopped answering this script's calls"
_STANDS: Final = ". The call had begun, and what it did stands: check before you repeat it"
_END_SECONDS: Final = 5.0
#: How much of the names and counts of the granted calls the model is shown.
_TOLD_CHARS: Final = 500
#: The parameter of ``run_python`` that names the other tools its script may call.
SHIP_TOOLS_PARAM: Final = "ship_tools"
#: Workers whose script has ended, until they end themselves: the event loop holds a task only weakly.
_ENDING: Final[set[asyncio.Task[None]]] = set()
```

**5.** SEARCH:
```python
        self.instructions: InstructionObservation | None = None
```
REPLACE:
```python
        self.instructions: InstructionObservation | None = None
        #: The other tools this script may call: what the ``run_python`` call named in ``ship_tools``.
        self.granted: frozenset[str] = frozenset()
```

**6.** SEARCH:
```python
        self._seconds = 0.0
```
REPLACE:
```python
        self._seconds = 0.0
        self._granted_calls: Counter[str] = Counter()
        self._untold = False  # a granted call has begun, and nothing yet tells the script how it ended
```

**7.** SEARCH:
```python
        self._worker = asyncio.create_task(self._serve(), name="ship-calls")
```
REPLACE:
```python
        self._worker = asyncio.create_task(self._serve(), name="ship-calls")
        self._worker.add_done_callback(self._let_go)
```

**8.** SEARCH:
```python
        worker.cancel()
        for answer in self._waiting:
```
REPLACE:
```python
        _ENDING.add(worker)
        worker.add_done_callback(_ENDING.discard)
        worker.cancel()
        for answer in self._waiting:
```

**9.** SEARCH:
```python
        listed = []
        for tool_id in sorted(SCRIPT_READ_TOOL_IDS & self._offered):
            tool = None if self._registry is None else self._registry.get_tool(tool_id)
            if tool is not None:
```
REPLACE:
```python
        # Imported here, as the executor does for the same rule.
        from probos.cognitive.swe_harness.tool_call import llm_function_name_claimants

        listed = []
        known = [] if self._registry is None else self._registry.list_ids()
        for tool_id in sorted((SCRIPT_READ_TOOL_IDS | self.granted) & (self._offered - {SCRIPT_TOOL_ID})):
            # An offered name may be a provider's alias of the tool's id (BF-754). Two tools may claim one (BF-757).
            claimants = llm_function_name_claimants(tool_id, known)
            tool = self._registry.get_tool(claimants[0]) if len(claimants) == 1 else None
            if tool is not None:
```

**10.** SEARCH:
```python
        answer: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
```
REPLACE:
```python
        if self._worker.done():
            return {"error": _STOPPED}
        answer: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
```

**11.** SEARCH:
```python
            while True:
                answer, tool_id, params = await self._queue.get()
                if answer.done():
                    continue
                try:
                    reply = await self._run(tool_id, params)
                except (Exception, asyncio.CancelledError) as exc:
                    worker = asyncio.current_task()
                    if isinstance(exc, asyncio.CancelledError) and (worker is None or worker.cancelling()):
                        raise  # the script has ended; any other cancellation is the tool's own
```
REPLACE:
```python
            while self._worker is not None:  # a tool may outlast its script; nothing is served after it
                answer, tool_id, params = await self._queue.get()
                if answer.done():
                    continue
                reply: dict[str, Any] = {"error": _UNFINISHED}
                try:
                    reply = await self._run(tool_id, params)
                except (Exception, asyncio.CancelledError) as exc:
                    worker = asyncio.current_task()
                    if isinstance(exc, asyncio.CancelledError) and (worker is None or worker.cancelling()):
                        raise  # the worker is to end; any other cancellation is the tool's own
```

**12.** SEARCH:
```python
                    reply = {"error": _UNFINISHED}
                if not answer.done():
                    answer.set_result(reply)
```
REPLACE:
```python
                finally:  # also when the worker ends here: its caller does not go on waiting
                    if self._untold:
                        self._untold = False
                        reply = {"error": reply["error"] + _STANDS}
                    if not answer.done():
                        answer.set_result(reply)

    def _let_go(self, worker: asyncio.Task[None]) -> None:
        """The worker has ended: whoever still waits is answered."""
        for answer in self._waiting:
            if not answer.done():
                answer.set_result({"error": _STOPPED})
        if not worker.cancelled() and worker.exception() is not None:
            logger.error(
                "AD-1333: %s ended the worker that answers a script of agent %s; the script's later calls are refused",
                type(worker.exception()).__name__, self._agent_id[:12],
            )
```

**13.** SEARCH:
```python
        seconds = min(limits.call_seconds, left)
```
REPLACE:
```python
        seconds = min(limits.call_seconds, left)
        if tool_id not in SCRIPT_READ_TOOL_IDS:  # a granted call
            self._granted_calls[tool_id] += 1
            self._untold = True
```

**14.** SEARCH:
```python
            failure = self._masked(str(exc))
```
REPLACE:
```python
            self._untold = False  # refused before the tool ran
            failure = self._masked(str(exc))
```

**15.** SEARCH:
```python
            return {"error": self._masked(str(result.error))[:_MAX_ERROR_CHARS]}
        try:
            text = json.dumps(result.output, default=str)
```
REPLACE:
```python
            shown = self._masked(str(result.error))[:_MAX_ERROR_CHARS]
            self._untold = False  # the tool's own answer
            return {"error": shown}
        try:
            text = json.dumps(_shown(result), default=str)
```

**16.** SEARCH:
```python
        self._bytes += len(sent)
```
REPLACE:
```python
        self._bytes += len(sent)
        self._untold = False  # the script has the result
```

**17.** SEARCH:
```python
        if tool_id not in SCRIPT_READ_TOOL_IDS:
            return f"{shown} is not one of the read-only tools a script may call; ship.tools() lists them"
```
REPLACE:
```python
        if tool_id not in SCRIPT_READ_TOOL_IDS and tool_id not in self.granted:
            return f"{shown} is not one of the read-only tools a script may call; ship.tools() lists them"
```

**18.** SEARCH:
```python
    def _refuse_from_now(self, reason: str) -> dict[str, Any]:
        """A spent cap: this call and every later one gets the same answer."""
        self._refused_from_now = reason
        return {"error": reason}


```
REPLACE:
```python
    def _refuse_from_now(self, reason: str) -> dict[str, Any]:
        """A spent cap: this call and every later one gets the same answer."""
        self._refused_from_now = reason
        return {"error": reason}

    def told(self) -> str:
        """The line the model is shown after the script's result: the granted calls that began, by tool.

        Empty when none did. A script may print nothing about a call, or be stopped in the middle of one.
        """
        if not self._granted_calls:
            return ""
        made = ", ".join(f"{tool_id} {count}" for tool_id, count in self._granted_calls.items())
        shown = shorten(self._masked(made), _TOLD_CHARS, placeholder=" ...")
        return f"\n[calls made with ship_tools: {shown}. What they did stands, however the script ended]"


def _shown(result: ToolResult) -> Any:
    """What a script gets of ``result``: its output, with a delegation's evidence, which the loop shows beside it."""
    if isinstance(result, DelegatedToolResult) and isinstance(result.output, dict):
        return {**result.output, "evidence": result.evidence.model_dump(mode="json")}
    return result.output


```

**19.** SEARCH:
```python
def armed_ship_calls(cfg: Any, context: dict[str, Any]) -> tuple[ShipCalls, ...]:
    """The loop's ``ShipCalls`` when the operator turned the capability on, else nothing."""
    held = context.get(SHIP_CALLS_KEY)
    if getattr(cfg, "ship_call_enabled", False) is True and type(held) is ShipCalls:
        return (held,)
    return ()
```
REPLACE:
```python
def ship_grants_on(cfg: Any) -> bool:
    """Whether a ``run_python`` call may name other tools for its script."""
    return all(getattr(cfg, name, False) is True for name in ("ship_call_enabled", "ship_call_grants_enabled"))


def named_ship_tools(params: dict[str, Any] | None) -> frozenset[str] | None:
    """The tools a ``run_python`` call names for its script. None when what it gives is no list of names."""
    named = (params or {}).get(SHIP_TOOLS_PARAM, [])
    if not isinstance(named, list) or not all(type(name) is str for name in named):
        return None
    return frozenset(named)


def armed_ship_calls(
    cfg: Any, context: dict[str, Any], granted: frozenset[str] = frozenset(),
) -> tuple[ShipCalls, ...]:
    """The loop's ``ShipCalls`` when the operator turned the capability on, with what this call grants. Else nothing."""
    held = context.get(SHIP_CALLS_KEY)
    if getattr(cfg, "ship_call_enabled", False) is True and type(held) is ShipCalls:
        held.granted = granted
        return (held,)
    return ()
```

**20.** SEARCH:
```python
#: Appended to ``SANDBOX_HELPER_SOURCE`` (AD-1221) for an armed run. Standard library only.
```
REPLACE:
```python
#: Prompt text, after ``SHIP_CALL_CLAUSE`` when grants are on. The same wording rule.
SHIP_GRANT_CLAUSE: Final = (
    " To let the script call your other tools as well, name them in `ship_tools`, as they are named to you. Such a call "
    "takes the route your own call takes. One that needs an approval is not waited for: the script gets the refusal, "
    "with its reference if one was filed, and goes on. What a call did stands, also when the script ends early."
)

#: Appended to ``SANDBOX_HELPER_SOURCE`` (AD-1221) for an armed run. Standard library only.
```

**21.** SEARCH:
```python
    """Run one of your own read-only ship tools and return its output. Raises ShipError with the reason."""
```
REPLACE:
```python
    """Run one of the tools `tools()` lists and return its output. Raises ShipError with the reason."""
```

### U-3: `src/probos/tools/code_execution_tool.py` (six blocks)

**1.** SEARCH:
```python
    SHIP_CALL_HELPER_SOURCE,
    ShipBroker,
```
REPLACE:
```python
    SHIP_CALL_HELPER_SOURCE,
    SHIP_GRANT_CLAUSE,
    SHIP_TOOLS_PARAM,
    ShipBroker,
```

**2.** SEARCH:
```python
    armed_ship_calls,
)
```
REPLACE:
```python
    armed_ship_calls,
    named_ship_tools,
    ship_grants_on,
)
```

**3.** SEARCH:
```python
            + (SHIP_CALL_CLAUSE if getattr(self._cfg(), "ship_call_enabled", False) is True else "")  # AD-1333
```
REPLACE:
```python
            + (SHIP_CALL_CLAUSE if getattr(self._cfg(), "ship_call_enabled", False) is True else "")  # AD-1333
            + (SHIP_GRANT_CLAUSE if ship_grants_on(self._cfg()) else "")
```

**4.** SEARCH:
```python
        reach = _long_reach_seconds(self._cfg())
```
REPLACE:
```python
        if ship_grants_on(self._cfg()):
            # AD-1333: with a switch off the parameter is not declared, so naming it is refused as unknown (AD-1179).
            schema["properties"][SHIP_TOOLS_PARAM] = {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional. Names of your other tools that this script may call with ship.call.",
            }
        reach = _long_reach_seconds(self._cfg())
```

**5.** SEARCH:
```python
            return ToolResult(error="No code provided.")
```
REPLACE:
```python
            return ToolResult(error="No code provided.")
        granted = named_ship_tools(params)
        if granted is None:
            return ToolResult(error="ship_tools is a list of tool names.")
```

**6.** SEARCH:
```python
            broker_env, broker = await self._start_fetch_broker(cfg, workdir, *armed_ship_calls(cfg, ctx))
```
REPLACE:
```python
            broker_env, broker = await self._start_fetch_broker(cfg, workdir, *armed_ship_calls(cfg, ctx, granted))
```

### U-4: `src/probos/cognitive/swe_harness/agentic_loop.py` (five blocks)

**1.** SEARCH:
```python
                # BF-1136: framed after the AD-1148 bound, so no cut can take a part of the frame.
                shown_messages = [
                    {**message, "content": web_frames.frame(use, tool_result, message["content"])}
```
REPLACE:
```python
                # BF-1136: framed after the AD-1148 bound, so no cut can take a part of the frame.
                # AD-1333 (#1537): the ship's line about a script's granted calls comes after the bound as well.
                shown_messages = [
                    {
                        **message,
                        "content": web_frames.frame(use, tool_result, message["content"]) + tool_result.ship_line,
                    }
```

**2.** SEARCH:
```python
                        else self._bound_tool_output(trb.result.output)
                    ))
```
REPLACE:
```python
                        else self._bound_tool_output(trb.result.output)
                    ))
                    + trb.result.ship_line
```

**3.** SEARCH:
```python
        diff_call: tuple[str, ...] | None = None  # AD-1332 S2 (#1535): a tracked call's keys, until its outcome
```
REPLACE:
```python
        diff_call: tuple[str, ...] | None = None  # AD-1332 S2 (#1535): a tracked call's keys, until its outcome
        script_calls: ShipCalls | None = None  # AD-1333 (#1537): what a run_python call's script may call
```

**4.** SEARCH:
```python
            # Inert unless the operator armed ``execution.ship_call_enabled``.
            script_calls: ShipCalls | None = None
```
REPLACE:
```python
            # Inert unless the operator armed ``execution.ship_call_enabled``.
```

**5.** SEARCH:
```python
            tcr, emit_fn=self._emit, tool_name=use.tool_call.name, strict=strict, correlation=trace_correlation,
        )
```
REPLACE:
```python
            tcr, emit_fn=self._emit, tool_name=use.tool_call.name, strict=strict, correlation=trace_correlation,
        )
        # AD-1333 (#1537): the model is told which granted calls a script made, whatever it printed and however it ended.
        if script_calls is not None:
            object.__setattr__(tcr, "ship_line", script_calls.told())
```

### U-5: `src/probos/cognitive/swe_harness/tool_call.py` (one block)

SEARCH:
```python
    effect_correlation: ClassVar[Any | None] = None
```
REPLACE:
```python
    effect_correlation: ClassVar[Any | None] = None
    #: AD-1333 (#1537): the ship's own line about this call, shown to the model after the message bound. The loop sets
    #: it on the instance. No field, as ``effect_correlation`` is none: the result's pinned shape does not change.
    ship_line: ClassVar[str] = ""
```

### T-1: new file `tests/test_ad1333_s2_ship_grants.py`

```python
"""AD-1333 slice 2 (#1537): a script calls the tools its ``run_python`` call names, on the route of a direct call."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.cognitive.agentic_dispatch import CONFINEMENT_REFUSED, ToolCallConfinement, _McpTool
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.run_reducer import RunEvidence, reduce_run
from probos.cognitive.swe_harness import tools as swe_tools
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop
from probos.cognitive.swe_harness.tool_call import llm_function_name, tool_registration_to_llm_definition
from probos.cognitive.swe_harness.tools import WriteFileTool
from probos.config import ExecutionConfig
from probos.execution.isolation import ExecutionRequest, ExecutionResult, SubprocessSandbox
from probos.integrations.mcp_bridge.risk import McpToolRisk
from probos.security.secret_masking import MASKING_FAILED_TEXT, MaskOutcome
from probos.substrate.event_log import EventLog
from probos.tools import ship_call
from probos.tools.code_execution_tool import CodeExecutionTool
from probos.tools.delegation_evidence import DelegatedToolResult, unobserved_delegation_evidence
from probos.tools.protocol import ToolPermission, ToolResult
from probos.tools.registry import ToolPermissionDenied
from tests.test_ad1191_delegation_wire import _calls, _LLM, _parent, _text, _use
from tests.test_ad1191_delegation_wire import _runtime as _crew_runtime
from tests.test_ad1240_tool_result_delivery import _done, _environment, _FakeLLM, _last_result, _started, _turn
from tests.test_ad1328_s2b_tool_router_shell import _CHILD_PATH, _COMMAND, _gate, _spawn_of, _Spawns, _stack, _wired
from tests.test_ad1328_s2b_tool_router_shell import _tool as _command_tool
from tests.test_ad1329_run_evidence import _reduce
from tests.test_ad1329_run_reducer import CHILD_A, CHILD_B, PARENT, edges, gaps, kinds, pair
from tests.test_ad1333_ship_call import AGENT_RUN, ENDLESS, LIMITS, SECRET, UNFINISHED, _call, _Ship, _Stuck, _Tool
from tests.test_ad1337_secret_masking import _masker, _store
from tests.test_sandbox_fetch_broker import _runtime

STANDS = ". The call had begun, and what it did stands: check before you repeat it"
STOPPED = "the ship has stopped answering this script's calls"


def _granted(ship: _Ship, *tool_ids: str) -> _Ship:
    """What ``run_python`` does with the names in ``ship_tools``."""
    ship.calls.granted = frozenset(tool_ids)
    return ship


def _denied() -> ToolPermissionDenied:
    return ToolPermissionDenied("agent", "write_file", ToolPermission.READ, ToolPermission.NONE, reason="no")


def _python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, ship: bool = True, grants: bool = True,
) -> tuple[CodeExecutionTool, list[ExecutionRequest]]:
    """``run_python`` with these switches, and what it hands to the sandbox. No process starts."""
    requests: list[ExecutionRequest] = []

    async def run(self: SubprocessSandbox, request: ExecutionRequest) -> ExecutionResult:
        requests.append(request)
        return ExecutionResult(success=True, exit_code=0)

    monkeypatch.setattr(SubprocessSandbox, "run", run)
    cfg = ExecutionConfig(
        enabled=True, scratch_dir=str(tmp_path), stage_thread_artifacts=False, ship_call_enabled=ship,
        ship_call_grants_enabled=grants,
    )
    return CodeExecutionTool(runtime=_runtime(cfg, None)), requests


# -- the switch and the parameter -----------------------------------------------------------------------------------


@pytest.mark.parametrize(("ship", "grants"), [(True, False), (False, True), (False, False)])
async def test_without_both_switches_the_parameter_is_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ship: bool, grants: bool,
) -> None:
    tool, requests = _python(tmp_path, monkeypatch, ship=ship, grants=grants)

    result = await tool.invoke({"code": "pass", "ship_tools": ["write_file"]}, {})

    assert "unknown parameter(s)" in (result.error or "") and requests == []
    assert set(tool.input_schema["properties"]) == {"code", "timeout"} and "ship_tools" not in tool.description


def test_the_grant_is_offered_only_when_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    on, _ = _python(tmp_path, monkeypatch)
    reads, _ = _python(tmp_path, monkeypatch, grants=False)

    assert set(on.input_schema["properties"]) == {"code", "timeout", "ship_tools"}
    assert on.description == reads.description + ship_call.SHIP_GRANT_CLAUSE
    assert not is_capability_gap(ship_call.SHIP_GRANT_CLAUSE)


@pytest.mark.parametrize("given", ["write_file", [1], None])
async def test_a_malformed_grant_starts_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, given: Any,
) -> None:
    tool, requests = _python(tmp_path, monkeypatch)

    result = await tool.invoke({"code": "pass", "ship_tools": given}, {})

    assert result.error == "ship_tools is a list of tool names." and requests == []


# -- the same route as a direct call ----------------------------------------------------------------------------------


async def test_a_granted_call_runs_as_the_direct_call_does() -> None:
    tool = _Tool("write_file")
    ship = _granted(_Ship(tool), "write_file")
    direct = await ship.direct("write_file", {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call("write_file", {"n": 1}))

    assert nested == direct == {"result": '{"ok": 1}'} and tool.asked == [{"n": 1}] * 2
    by_loop, by_script = tool.contexts
    changed = {key for key in {*by_loop, *by_script} if by_loop.get(key) != by_script.get(key)}
    assert changed == {"_agentic_run_id", "iteration"}
    assert by_script["_agentic_run_id"] == ship.calls.run_id != AGENT_RUN


async def _restricted(ship: _Ship) -> None:
    await ship.permissions.issue_grant("agent", "write_file", ToolPermission.NONE, is_restriction=True)


async def _locked(ship: _Ship) -> None:
    assert ship.registry.acquire_lock("write_file", "another-agent", "maintenance")


async def _plan_mode(ship: _Ship) -> None:
    ship.executor.restrict_to_plan_mode(frozenset({"self_query"}))


async def _confined(ship: _Ship) -> None:
    async def gate(agent_id: str, tool_id: Any, params: Any) -> str:
        return CONFINEMENT_REFUSED

    ship.executor.confine_calls(ToolCallConfinement(frozenset(), gate))


@pytest.mark.parametrize("deny", [_restricted, _locked, _plan_mode, _confined])
async def test_a_granted_call_is_refused_where_the_direct_call_is(deny: Callable[[_Ship], Awaitable[None]]) -> None:
    tool = _Tool("write_file")
    ship = _granted(_Ship(tool), "write_file")
    await deny(ship)
    direct = await ship.direct("write_file", {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call("write_file", {"n": 1}))

    assert "error" in direct and nested == direct and tool.asked == []


@pytest.mark.parametrize(("named", "offered", "tool_id", "reason"), [
    pytest.param((), {"write_file"}, "write_file", "not one of the read-only tools", id="not-named"),
    pytest.param(
        ("write_file",), {"write_file", "edit_file"}, "edit_file", "not one of the read-only tools", id="another-named",
    ),
    pytest.param(("write_file",), {"read_file"}, "write_file", "not one of your tools", id="named-not-offered"),
    pytest.param(("run_python",), {"run_python"}, "run_python", "may not start another script", id="a-script"),
])
async def test_a_tool_runs_only_when_it_is_named_and_offered(
    named: tuple[str, ...], offered: set[str], tool_id: str, reason: str,
) -> None:
    tool = _Tool(tool_id)
    ship = _granted(_Ship(tool, offered=frozenset(offered)), *named)
    async with ship.relay() as ask:
        reply = await ask(_call(tool_id))
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert reason in reply["error"] and tool.asked == [] and listed == []


@pytest.mark.parametrize("committed", [True, False])
async def test_an_mcp_call_goes_to_the_vote_as_a_direct_call_does(committed: bool) -> None:
    """A consensus-tier tool, called by the name the model has for it. Its id is not that name."""
    votes: list[Any] = []

    async def vote(url: str, name: str, args: dict[str, Any]) -> dict[str, Any]:
        votes.append((url, name, args))
        return {"committed": committed, "invoke_result": {"moved": 1}}

    class _Bridge:
        async def invoke(self, *args: Any, **kwargs: Any) -> Any:
            raise AssertionError("a consensus-tier tool goes to the vote")

    tool = _McpTool(
        bridge=_Bridge(), server_url="http://srv", server_name="srv", server_id="srv-1", tool_name="danger",
        name="Danger", description="a consensus-tier tool", input_schema={"type": "object"},
        server_default_risk=McpToolRisk.CONSENSUS.value, risk_store=None, consensus_invoke=vote,
        authorize=lambda agent_id: agent_id == "agent",
    )
    alias = llm_function_name(tool.tool_id)
    assert alias != tool.tool_id
    ship = _granted(_Ship(tool, offered=frozenset({alias})), alias, tool.tool_id)  # type: ignore[arg-type]
    direct = await ship.direct(alias, {"x": 1})

    async with ship.relay() as ask:
        nested = await ask(_call(alias, {"x": 1}))
        by_id = await ask(_call(tool.tool_id, {"x": 1}))
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert nested == direct == ({"result": '{"moved": 1}'} if committed else {"error": "consensus_blocked"})
    assert votes == [("http://srv", "danger", {"x": 1})] * 2
    assert "not one of your tools" in by_id["error"] and [entry["tool_id"] for entry in listed] == [alias]


@pytest.mark.parametrize(("tool_id", "claimed_twice"), [
    pytest.param("mcp:srv:danger", False, id="short-id"),
    pytest.param("mcp:srv:" + "d" * 140, False, id="id-past-128-bytes"),
    pytest.param("mcp:srv:danger", True, id="two-claimants"),
])
async def test_a_granted_tool_is_listed_when_one_tool_claims_its_name(tool_id: str, claimed_twice: bool) -> None:
    """The name the model has for it is an alias of its id. A second tool may have that alias as its id."""
    alias = llm_function_name(tool_id)
    assert alias != tool_id
    tool = _Tool(tool_id)
    ship = _granted(_Ship(tool, *([_Tool(alias)] if claimed_twice else []), offered=frozenset({alias})), alias)
    direct = await ship.direct(alias, {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call(alias, {"n": 1}))
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert nested == direct and ("error" in direct) is claimed_twice
    entry = {"tool_id": alias, "description": tool.description, "input_schema": tool.input_schema}
    assert listed == ([] if claimed_twice else [entry])


async def test_an_escalated_command_gives_its_reference_and_runs_once_approved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real policy, approval stores and command tool. Only the start of a process is a stand-in."""
    spawns = _Spawns()
    monkeypatch.setattr(asyncio, "create_subprocess_shell", spawns.create_subprocess_shell)
    monkeypatch.setattr(swe_tools, "ProcessTree", SimpleNamespace(attach=spawns.attach))
    monkeypatch.setenv("PATH", _CHILD_PATH)
    gate = _gate(_stack())
    async with _wired(tmp_path, gate) as wired:
        ship = _granted(_Ship(_command_tool(gate, wired.service)), "run_command")  # type: ignore[arg-type]
        async with ship.relay() as ask:
            escalated = await ask(_call("run_command", {"command": _COMMAND}))
            assert "filed for review" in escalated["error"] and STANDS not in escalated["error"]
            [request] = await wired.requests.list_pending()
            assert f"request {request.id} and was not run" in escalated["error"] and spawns.calls == []

            decided = await wired.requests.decide(request.id, True, decided_by="captain")
            assert await wired.service.fulfil_approval(wired.requests, decided) is not None and spawns.calls == []
            ran = await ask(_call("run_command", {"command": _COMMAND}))

        assert json.loads(ran["result"]) == {"stdout": "out", "stderr": "", "exit_code": 0}
        assert spawns.calls == [_spawn_of(_COMMAND)]


# -- what the script is told -------------------------------------------------------------------------------------------


def _raises(params: Any) -> None:
    raise RuntimeError("hidden")


def _cancels(params: Any) -> None:
    raise asyncio.CancelledError


@pytest.mark.parametrize("tool_id", ["write_file", "read_file"])
@pytest.mark.parametrize(("answer", "limits", "error"), [
    pytest.param(_Stuck, {"call_seconds": 0.05}, "{} did not answer within 0.05 s", id="cut"),
    pytest.param(_Stuck, {"total_seconds": 0.05}, "this script has used its 0.05 s of tool time", id="cut-by-all"),
    pytest.param(_raises, {}, "{} raised RuntimeError", id="raised"),
    pytest.param(_cancels, {}, UNFINISHED, id="cancelled-itself"),
    pytest.param(lambda params: ENDLESS, {}, "the result of {} has no JSON form", id="no-json-form"),
    pytest.param(
        lambda params: "x" * 200, {"max_result_bytes": 100}, "this script has used its 100 bytes of tool results",
        id="over-the-bytes",
    ),
])
async def test_an_ending_that_hides_the_outcome_says_the_call_had_begun(
    tool_id: str, answer: Any, limits: dict[str, Any], error: str,
) -> None:
    """For a granted tool only, and only in the answer to that call."""
    ship = _granted(_Ship(_Tool(tool_id, _Stuck() if answer is _Stuck else answer)), "write_file")
    async with ship.relay(**limits) as ask, asyncio.timeout(10):
        reply, after = await ask(_call(tool_id)), await ask(_call("web_search"))

    assert reply == {"error": error.format(tool_id) + (STANDS if tool_id == "write_file" else "")}
    assert "error" in after and STANDS not in after["error"]


async def test_a_granted_tools_own_error_is_passed_on_as_it_is() -> None:
    ship = _granted(_Ship(_Tool("write_file", lambda params: ToolResult(error="no such folder"))), "write_file")
    async with ship.relay() as ask:
        assert await ask(_call("write_file")) == {"error": "no such folder"}


@pytest.mark.parametrize(("late", "suffix"), [
    pytest.param("written", STANDS, id="returned"),
    pytest.param(ToolResult(error="half written"), STANDS, id="failed"),
    pytest.param(_denied(), "", id="denied"),
])
async def test_a_late_answer_says_the_call_had_begun_unless_it_was_refused(
    monkeypatch: pytest.MonkeyPatch, late: Any, suffix: str,
) -> None:
    now = [0.0]
    monkeypatch.setattr(ship_call, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def answer(params: Any) -> Any:
        now[0] += 31
        if isinstance(late, Exception):
            raise late
        return late

    async with _granted(_Ship(_Tool("write_file", answer)), "write_file").relay() as ask:
        assert await ask(_call("write_file")) == {"error": "write_file did not answer within 30 s" + suffix}


@pytest.mark.parametrize(("case", "error"), [
    ("unmaskable", MASKING_FAILED_TEXT + STANDS), ("masker-raises", UNFINISHED + STANDS), ("denied", UNFINISHED),
])
async def test_what_is_withheld_says_the_call_had_begun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, error: str,
) -> None:
    def answer(params: Any) -> Any:
        if case == "denied":
            raise _denied()
        return 1234567890  # a value that stood as a bare number leaves no JSON behind

    def fails(text: str) -> MaskOutcome:
        raise RuntimeError(SECRET)

    masker = _masker(_store(tmp_path, {"db": "1234567890"}))
    ship = _granted(_Ship(_Tool("write_file", answer), masker=masker), "write_file")
    async with ship.relay() as ask, asyncio.timeout(10):
        if case != "unmaskable":
            monkeypatch.setattr(masker, "mask_text", fails)
        assert await ask(_call("write_file")) == {"error": error}


async def test_a_delegations_evidence_reaches_the_script() -> None:
    evidence = unobserved_delegation_evidence(status="completed", agent_id="child")
    result = DelegatedToolResult(output={"result": "done"}, evidence=evidence)
    async with _granted(_Ship(_Tool("delegate_task", lambda params: result)), "delegate_task").relay() as ask:
        reply = await ask(_call("delegate_task"))

    assert "result" in reply
    assert json.loads(reply["result"]) == {"result": "done", "evidence": evidence.model_dump(mode="json")}


# -- what the model is told --------------------------------------------------------------------------------------------


async def test_the_ships_line_counts_the_granted_calls_that_began(tmp_path: Path) -> None:
    """By the tool's name, masked. A read is not counted, and without a granted call there is no line."""
    named = f"write_{SECRET}"
    tools = [_Tool("write_file"), _Tool("read_file"), _Tool(named)]
    ship = _granted(_Ship(*tools, masker=_masker(_store(tmp_path, {"db": SECRET}))), "write_file", named)
    async with ship.relay() as ask:
        replies = [await ask(_call(tool_id)) for tool_id in ("write_file", "read_file", "write_file", named)]
    assert all("result" in reply for reply in replies), replies

    line = ship.calls.told()
    assert line == (
        "\n[calls made with ship_tools: write_file 2, write_<secret:db> 1. "
        "What they did stands, however the script ended]"
    )
    assert not is_capability_gap(line) and _Ship(_Tool()).calls.told() == ""


async def test_the_ships_line_has_its_own_limit() -> None:
    names = [f"tool_{n:02d}_{'x' * 50}" for n in range(12)]
    ship = _granted(_Ship(*map(_Tool, names)), *names)
    async with ship.relay():
        replies = [await ship.calls.call(name, {}) for name in names]
    assert all("result" in reply for reply in replies), replies

    line = ship.calls.told()
    assert sum(map(len, names)) > 600 >= len(line) and names[0] in line
    assert line.endswith(" .... What they did stands, however the script ended]")


class _Script(_Tool):
    """``run_python`` with a script that calls ``act`` once and then ends so. No process starts."""

    def __init__(self, registry: Any, ending: ToolResult | Exception) -> None:
        super().__init__("run_python")
        self.registry = registry
        self.ending = ending

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        calls = (context or {})[ship_call.SHIP_CALLS_KEY]
        calls.granted = frozenset({"act"})
        calls.start_serving(LIMITS, self.registry)
        await calls.call("act", {})
        await calls.close()
        if isinstance(self.ending, Exception):
            raise self.ending
        return self.ending


@pytest.mark.parametrize(("ending", "shown", "cap", "structured"), [
    pytest.param(ToolResult(output={"stdout": "x"}), "'stdout': 'x'", 6000, True, id="small"),
    pytest.param(ToolResult(output={"stdout": "x"}), "'stdout': 'x'", 6000, False, id="flattened"),
    pytest.param(ToolResult(output={"stdout": "x" * 20_000}), "Outline:", 6000, True, id="offloaded"),
    pytest.param(ToolResult(output={"stdout": "x" * 5_000}), "<elided", 1000, True, id="shape-first"),
    pytest.param(ToolResult(error="timed out"), "timed out", 6000, True, id="error"),
    pytest.param(RuntimeError("went away"), "run_python failed: went away", 6000, True, id="raised"),
])
async def test_the_ships_line_reaches_the_model_whatever_becomes_of_the_result(
    tmp_path: Path, ending: ToolResult | Exception, shown: str, cap: int, structured: bool,
) -> None:
    """The real loop, delivery store and bound; what is read is the model's next request."""
    runtime, executor, context = _environment(tmp_path)
    act = _Tool("act")
    offer = [
        tool_registration_to_llm_definition(runtime.tool_registry.register(tool))
        for tool in (_Script(runtime.tool_registry, ending), act)
    ]
    llm = _FakeLLM([_turn("run_python"), _done()])
    loop = AgenticLoop(
        llm_client=llm, tool_executor=executor, max_iterations=3, tool_result_max_chars=cap,  # type: ignore[arg-type]
        structured_tool_messages=structured, workspace_results=runtime.workspace_results,
    )
    async with _started(runtime):
        result = await loop.run(system_prompt="fixture", user_message="go", tools=offer, context=context)

    body, line, _ = _last_result(llm.requests[1]).partition(
        "\n[calls made with ship_tools: act 1. What they did stands, however the script ended]",
    )
    assert line and act.asked == [{}]
    assert shown in body and len(body) <= cap
    assert "ship_tools" not in result.tool_results[0].output


# -- the worker --------------------------------------------------------------------------------------------------------


class _Ends(BaseException):
    """What no guard names."""


async def _cancels_the_worker(params: Any) -> None:
    task = asyncio.current_task()
    assert task is not None
    task.cancel()
    await asyncio.Event().wait()


def _raises_past_the_guard(params: Any) -> None:
    raise _Ends


class _RaisingHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if "ended the answer" in record.getMessage():
            raise RuntimeError("the log is full")


@pytest.mark.parametrize("tool_id", ["read_file", "write_file"])
@pytest.mark.parametrize(("answer", "handlers"), [
    pytest.param(_cancels_the_worker, [], id="its-task-cancelled"),
    pytest.param(_raises_past_the_guard, [], id="past-the-guard"),
    pytest.param(_cancels, [_RaisingHandler()], id="log-handler"),
])
async def test_a_worker_that_ends_leaves_no_caller_waiting(
    monkeypatch: pytest.MonkeyPatch, answer: Any, handlers: list[logging.Handler], tool_id: str,
) -> None:
    """The call in progress, the one behind it, and one that comes later. Only the first had begun."""
    monkeypatch.setattr(ship_call.logger, "handlers", handlers)
    tool = _Tool(tool_id, answer)
    ship = _granted(_Ship(tool), "write_file")
    async with ship.relay(), asyncio.timeout(5):
        both = await asyncio.gather(ship.calls.call(tool_id, {}), ship.calls.call(tool_id, {}))
        later = await ship.calls.call(tool_id, {})

    begun = {"error": UNFINISHED + (STANDS if tool_id == "write_file" else "")}
    assert both == [begun, {"error": STOPPED}] and later == {"error": STOPPED}
    assert len(tool.asked) == 1


async def test_a_worker_that_outlasts_its_script_is_kept_until_it_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ship_call, "_END_SECONDS", 0.01)
    started, release = asyncio.Event(), asyncio.Event()

    async def answer(params: Any) -> str:
        started.set()
        while not release.is_set():
            try:
                await release.wait()
            except asyncio.CancelledError:
                continue  # a tool that does not let itself be stopped
        return "late"

    async with _Ship(_Tool(answer=answer)).relay() as ask:
        asked = asyncio.create_task(ask(_call()))
        await started.wait()
    [worker] = [task for task in asyncio.all_tasks() if task.get_name() == "ship-calls"]
    kept = worker in getattr(ship_call, "_ENDING", ())
    release.set()
    await asyncio.wait({worker}, timeout=5)

    assert kept and worker.done() and worker not in ship_call._ENDING
    assert await asked == {"error": "this script has ended"}


# -- the whole chain, and the graph --------------------------------------------------------------------------------------

SCRIPT = """
import ship
ship.call("write_file", {"path": %r, "content": "made by a script"})
try:
    ship.call("edit_file", {})
except ship.ShipError:
    print("refused")
"""


@pytest.mark.process_timing(reason="a real sandbox child must start and end inside the 30 s execution timeout")
async def test_the_whole_chain_of_a_granted_write(tmp_path: Path) -> None:
    """Model call, loop, sandbox, relay, executor, the real tool, durable rows, trace, reducer, next request."""
    target = tmp_path / "made" / "note.txt"
    use = _use("run_python", {"code": SCRIPT % str(target), "ship_tools": ["write_file"]}, "py-1")
    llm = _LLM([_calls(use), _text("done")])
    runtime = _crew_runtime(tmp_path / "ship", llm)
    runtime.config.execution = runtime.config.execution.model_copy(
        update={"ship_call_enabled": True, "ship_call_grants_enabled": True},
    )
    runtime.tool_registry.register(WriteFileTool(SimpleNamespace()), provider="local-test")  # type: ignore[arg-type]
    await runtime.tool_permission_store.issue_grant("parent", "write_file", ToolPermission.WRITE)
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

    assert target.is_file(), runtime.python.results
    assert target.read_text(encoding="utf-8") == "made by a script"
    assert runtime.python.results[-1].output["stdout"].split() == ["refused"]
    assert "calls made with ship_tools: write_file 1. What they did stands" in repr(llm.requests[1])

    graph = await _reduce(data, outcome.tool_trace_ref)
    calls = {node["call_id"]: node for node in kinds(graph, "ToolCall")}
    assert set(calls) == {"py-1", "ship-1"} and calls["ship-1"]["status"] == "completed"
    assert calls["ship-1"]["agent_id"] == "parent"
    assert edges(graph, "spawn") == [(calls["py-1"]["id"], calls["ship-1"]["id"])]


def test_a_delegation_from_a_script_hangs_from_its_call() -> None:
    graph = reduce_run(RunEvidence(identity=PARENT, rows=(
        *pair(1, PARENT, "py", "run_python", 0),
        *pair(3, CHILD_A, "ship-1", "delegate_task", None, parent=(PARENT, "py")),  # type: ignore[arg-type]
        *pair(5, CHILD_B, "c1", "read_file", 0, parent=(CHILD_A, "ship-1")),
    )))

    calls = {node["call_id"]: node["id"] for node in kinds(graph, "ToolCall")}
    [delegation] = kinds(graph, "Delegation")
    spawned = edges(graph, "spawn")
    assert (calls["py"], calls["ship-1"]) in spawned and (calls["ship-1"], delegation["id"]) in spawned
    assert ("parent_outside_graph", CHILD_B) not in gaps(graph)
```

### T-2: `tests/test_ad1270e2e_operations_models.py` (one block)

SEARCH:
```python
        "ship_call_enabled": False,
```
REPLACE:
```python
        "ship_call_enabled": False,
        "ship_call_grants_enabled": False,
```

### T-3: `tests/test_ad1270e1_config_facade.py` (one block)

SEARCH:
```python
    assert counts["field_definitions"] == 1937  # AD-1333 (#1537): 1932 -> 1937; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1333 slice 2 (#1537) adds ExecutionConfig.ship_call_grants_enabled (1937 -> 1938).
    assert counts["field_definitions"] == 1938  # AD-1206 intentionally adds github_repository.
```

### T-4: `tests/test_ad1152_agentic_correlation.py` (one block)

SEARCH:
```python
    assert config["execution"].pop("ship_call_enabled") is False
```
REPLACE:
```python
    assert config["execution"].pop("ship_call_enabled") is False
    assert config["execution"].pop("ship_call_grants_enabled") is False
```

### T-5: `docs/development/config-profiles.yaml` (four blocks)

**1.** SEARCH:
```yaml
  measured_at_commit: AD-1333 (issue 1537) adds execution.ship_call_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1358 S3 (issue 1750); every other count is unchanged (that
    entry measured 464, 244, 220, 86 and 158)
```
REPLACE:
```yaml
  measured_at_commit: AD-1333 slice 2 (issue 1537) adds execution.ship_call_grants_enabled, default-False and
    not armed by config/system.yaml, to the counts of AD-1333 slice 1 (issue 1537); every other count is unchanged
    (that entry measured 465, 245, 220, 86 and 159)
```

**2.** SEARCH:
```yaml
  boolean_fields_reachable: 465
  default_false: 245
```
REPLACE:
```yaml
  boolean_fields_reachable: 466
  default_false: 246
```

**3.** SEARCH:
```yaml
  default_false_never_armed: 159
```
REPLACE:
```yaml
  default_false_never_armed: 160
```

**4.** SEARCH:
```yaml
- execution.ship_call_enabled
```
REPLACE:
```yaml
- execution.ship_call_enabled
- execution.ship_call_grants_enabled
```

### U-K1: `PROGRESS.md` (C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1537 (YYYY-MM-DD), AD-1333 slice 2 -- a `run_python` call can grant its script more of the agent's tools. #1537 is done.**
- **Why.** A script could read but not act, so work that ends in a write, a command or a delegation still took one model turn per call.
- **Change.** `ship_tools` names the agent's other tools a script may call. Each call takes the direct call's route: offer, permissions, vote, command policy. An escalated command gives the script its reference and does not wait.
- **Honest endings.** An answer that hides how a granted call ended says that what it did stands, and the model is told which granted calls a script made.
- **Off by default** (`execution.ship_call_grants_enabled`, which also needs `ship_call_enabled`).
- **Open elsewhere.** Repository guidance is still not masked: #1820.

```

### U-K2: `DECISIONS.md` (C2; the top of Era V; the heading line is the file's own and is not ASCII)

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### #1537 -- AD-1333 slice 2: a script's grant is an argument of the call that starts it (YYYY-MM-DD, #1537)

**Decision.** The grant is the `ship_tools` list of one `run_python` call. It lifts the read-only rule of `ship.call` for those names and nothing else: the tool must still be in the agent's offer, and the call still goes through the agent's own executor. So the grant is in the recorded call, ends with it, and cannot be made by the script.

**Its own switch.** `execution.ship_call_grants_enabled` is separate from `ship_call_enabled`, so an operator who turned on the reads does not get writes by an upgrade.

**No waiting on a person.** An approval that is needed ends the nested call with its reference. The agent goes on with it outside the script.

```

## 9. Verified Against Codebase (2026-12-28, `G:\tmp\bld-ad1333s2-base`)

By the Read and Grep tools on that tree.

```
src/probos/tools/ship_call.py
  30 SCRIPT_TOOL_ID   35 SCRIPT_READ_TOOL_IDS   38 _KEPT_OUT   42 _UNFINISHED   43 _END_SECONDS = 5.0
  100 self._worker = asyncio.create_task(self._serve(), name="ship-calls")
  104 worker, self._worker = self._worker, None   107 worker.cancel()   111 asyncio.wait({worker}, timeout=_END_SECONDS)
  125 sorted(SCRIPT_READ_TOOL_IDS & self._offered)   147 while True:   155-156 raise before the answer is set
  162-163 answer.set_result(reply)   178 seconds = min(...)   185-188 self._executor.invoke   190 failure = self._masked(str(exc))
  210-211 spent > seconds   215 the tool's own error   231 self._bytes += len(sent)   258 the read-only rule   260 the offer rule
  308-313 armed_ship_calls   317 SHIP_CALL_CLAUSE   325 SHIP_CALL_HELPER_SOURCE   368 the helper's docstring
src/probos/tools/code_execution_tool.py
  61-68 imports   475 SHIP_CALL_CLAUSE   557 reach = _long_reach_seconds(self._cfg())   572 _cfg reads the runtime at each call
  699 refuse_undeclared_params first   709 "No code provided."   816 armed_ship_calls(cfg, ctx)   866-903 the result, a dict
src/probos/cognitive/swe_harness/agentic_loop.py
  2663 offer check   2788-2794 ShipCalls   2800 self._executor.invoke   2828 type(raw_result) is ToolResult
  2943 except Exception   872-912 format_tool_result_content   1763 append_repository_instructions
  2252 build_tool_result_messages   2258-2264 the frame, structured   2287-2301 the frame, flattened   2735 diff_call
  2786-2788 script_calls, inside the try   3028-3030 render.final   3034-3037 the effect correlation, after it
src/probos/cognitive/swe_harness/result_offload.py  629 the threshold   640 _evidence_prefix   668, 673 the workspace frame
src/probos/cognitive/swe_harness/render_masking.py  105-144 final masks the output and the frame
src/probos/execution/workspace_results.py  19 TOOL_RESULT_THRESHOLD_BYTES = 12_288
src/probos/tools/executor.py            288-299 _catalog_claimants, a local import   643-658 the direct call's rule   854-870 invoke
src/probos/tools/registry.py            217 get_tool   222 list_ids   371-509 check_and_invoke: 405 stop, 429 permission, 479 lock, 503 identity
src/probos/tools/protocol.py            80-87 ToolResult, frozen, all fields in __init__   196-223 refuse_undeclared_params
src/probos/tools/delegation_evidence.py 224 DelegatedToolResult(ToolResult), evidence   505 unobserved_delegation_evidence
src/probos/cognitive/agentic_dispatch.py  834-976 executor guards   1720 _McpTool   1774 its id   1909-1932 the vote
src/probos/cognitive/run_reducer.py     457-466 _script_runs   469-482 _children   485-508 _delegations
src/probos/cognitive/swe_harness/tools.py  1127-1216 WriteFileTool   1484-1652 RunCommandTool
src/probos/cognitive/swe_harness/tool_call.py  64 llm_function_name   74 llm_function_name_claimants   693 effect_correlation: ClassVar
src/probos/config_models/operations.py  335 ship_call_enabled: bool = False   351 timeout_seconds: float = 30.0
tests: test_ad1270e2e:142   test_ad1270e1:1615   test_ad1152:351   config-profiles.yaml:15-17, 21-22, 25, 1033
tests/test_ad1240_tool_result_delivery.py: 151 _FakeLLM   181 _turn   190 _done   677 _environment   713 _started   1876 _last_result
tests/test_ad1333_ship_call.py: 59 LIMITS   60 AGENT_RUN   61 UNFINISHED   66 _Tool   89 _Stuck   105 _Ship   146 _call   602 SECRET   664 ENDLESS
tests/test_ad1328_s2b_tool_router_shell.py: 85 _CHILD_PATH  88 _COMMAND  94 _stack  117 _gate  167 _Spawns  198 _spawn_of  238 _wired  303 _tool
```

## 10. Absence Verified (2026-12-28, the same tree, Grep tool)

```
CLAIM: the new names are free
RUN:   ship_tools|_granted|ship_call_grants|granted_calls        in src/probos, *.py
FOUND: only unrelated names (is_granted..., tools_granted, _granted of other modules); no ship_tools, no ship_call_grants
RUN:   ship_line                                                in the whole tree, *.py
FOUND: none

CLAIM: one place makes a ShipCalls, so the loop is the one producer of the line
RUN:   ShipCalls\(                                              in src/probos, *.py
FOUND: agentic_loop.py:2790

CLAIM: two places put a tool result into the loop's history
RUN:   build_tool_result_messages\(|format_tool_result_content\(|web_frames\.frame\(   in src/probos, *.py
FOUND: agentic_loop.py: 872 and 915 (the definitions), 936 (inside build_tool_result_messages), 2252 and 2260 (structured),
       2289 and 2290 (flattened)

CLAIM: the tests that pin the shape of ToolCallResult read its fields, which a ClassVar is not
RUN:   fields\(ToolCallResult                                   in tests, *.py
FOUND: test_ad1151_durable_tool_outputs:1012, test_ad1191_delegated_evidence:140, test_ad1200_repository_instruction_wire:338

CLAIM: one rule in the tree says which tool a name stands for
RUN:   llm_function_name_claimants                              in src/probos, *.py
FOUND: tool_call.py:74 (the rule) and 99; executor.py:292-297; agentic_dispatch.py:2138-2161; result_offload.py:37, 270; prose in
       tool_call.py:92, agentic_dispatch.py:2115 and fault_report.py:303

CLAIM: one case of T-1 starts a real child
RUN:   asyncio\.(timeout|wait|sleep|create_subprocess)|0\.05|0\.01|_Spawns|_python\(|_parent\(|Sandbox     in T-1
FOUND: _parent( in test 14 only; _python( in tests 1, 16 and 17, with SubprocessSandbox.run replaced; _Spawns in test 6, in place of
       the start; 0.05 in test 7; 0.01 and asyncio.wait(5) in test 13; asyncio.timeout(10) in 7 and 10, (5) in 12; no sleep

CLAIM: no loop that tracks a turn's diff offers run_python, so a nested write escapes no tracker
RUN:   run_python                                                in src/probos, *.py
FOUND: no hit in cognitive/native_builder.py, the one place that arms turn_diff (line 184)

CLAIM: no seam contract and no script names these modules
RUN:   ship_call|code_execution_tool in docs/development/seams;  ship_call|delegation_evidence in scripts
FOUND: none

CLAIM: no existing test pins the new names or another count of them
RUN:   1937|AD-1333                                              in tests, *.py
FOUND: test_ad1270e1:1614-1615 (T-3), test_ad1152:349 (T-4), test_ad1270e2e:141 (T-2), the two AD-1333 files, and
       test_ad1337_render_seam:677 (a reason text that stays true); the other hits are digests and decimals
```

## 11. License posture

Standard library and the repository's own modules only. No dependency moves, no copied code, no entry for `THIRD_PARTY_LICENSES`.

## 12. Prior Art and Blind Spots

Technical references only.

- **Internal.** AD-1221 (relay), AD-1329 (parent link), AD-1191 (delegation evidence), AD-1328 (escalation) are used as they are. `docs/research/codex-harness-absorption.md` is the study #1537 comes from.
- **Opt-in for calls from code.** [OpenAI's guide to programmatic tool calling](https://developers.openai.com/api/docs/guides/tools-programmatic-tool-calling) keeps writes and actions that need an approval as direct calls by default. [Claude's programmatic tool calling](https://platform.claude.com/docs/en/agents-and-tools/tool-use/programmatic-tool-calling) marks each tool with who may call it. Adopted: not callable unless named. Rejected: pausing a program for an approval, because the issue rules it out.
- **Strong reference to a task.** The [Python docs](https://docs.python.org/3/library/asyncio-task.html) advise a set and a done callback. Adopted for `_ENDING`.
- **`docs/research/reference-projects.md`** (judged at 2026-12-28): Codex was reviewed on 2026-12-21. No overdue project was examined; considered, deferred.

| Blind spot the issue does not name | Outcome |
|---|---|
| a script can write and say nothing, or be stopped in the middle | the model is told (2.5), tested |
| a large result is shown as a pointer or an outline, so a line inside it is not read | the line is outside the result's text (2.5), tested |
| an MCP tool's name for the model is an alias, so `ship.tools()` would not find it | found by the direct call's rule, whatever the length of the id (2.2), tested |
| a delegation's evidence is added by the loop, not by the tool | in the script's answer (2.7), tested |
| an operator who turned on the reads would get writes by an upgrade | a second switch, tested |
| a repeated write after a cut call | the answer says to check first; nothing prevents the repeat. Considered, deferred |

## 13. Acceptance criteria

1. T-1 passes on C1, alone and at `-n 2`; on the base its cases are as section 5 says.
2. `test_ad1333_ship_call` and `test_ad1333_off_golden` pass unchanged.
3. G1 to G6 have the same result before and after, but for T-2 to T-5.
4. Each mutant of section 6 is killed by its test, and the control is not.
5. The repository checks of section 7 pass.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
7. #1537 ends with this slice. #1820 keeps ad-1337 R5.

## 14. Pull request paragraph and ending comment

**Pull request paragraph:**

> AD-1333 slice 2, the last slice of #1537. A `run_python` call can name, in `ship_tools`, more of the agent's own tools for its script to call: write, shell, MCP and delegation tools. A name lifts the read-only rule and nothing else. The tool must still be in the agent's offer, and the call goes through the agent's own executor, so permissions, plan mode, confinement, the vote and the command policy apply as for a direct call. An escalated command gives the script its request id and does not wait. When a granted call is cut, late or withheld, the answer says that what it did stands, and the model is told which granted calls a script made. A worker that ends early leaves no caller waiting. Off by default (`execution.ship_call_grants_enabled`, which also needs `execution.ship_call_enabled`). A script's own file and network access is outside this. Masking of repository guidance stays on #1820. Refs #1537.

**Ending comment for #1537 (after the merge):**

> Both slices of this issue are on main, and its acceptance lines are met.
>
> Slice 1 gave scripts the agent's read-only tools through `ship.call` and `ship.tools`, with caps on calls, bytes and time, and the nested calls under the script in the run graph. Slice 2 added the per-run grant: `run_python` takes `ship_tools`, the names of other tools the script may call. Each must be in the agent's offer, and each call takes the direct call's route. An `escalate` decision ends the nested call with its reference, and the script goes on.
>
> Both switches are off by default, and turning them on is the Captain's choice. A Tier-1 script keeps the host account's own file and network access, which this does not govern. Two limits: a delegation or a vote that takes longer than the caps is cut, and strict effect mode runs no script at all. Masking of repository guidance is a separate item on #1820.

## 15. Review brief: properties to verify

1. Every path from the relay to a tool still goes through `self._executor.invoke` in `_run`, unchanged, with the loop's own executor object, offer and identity.
2. A name in `ship_tools` changes one condition of `_refusal`. The offer check runs for a named tool, and `run_python` is refused when named.
3. With either switch off, `run_python` has slice 1's schema and text, refuses `ship_tools` as unknown before anything starts, and `granted` is empty.
4. Each row of 2.4 is what the code does. In particular `_untold` is set only after `_refusal` passed, and it is cleared on a denial, on the tool's own error and on a sent result, and nowhere else but in the `finally`.
5. In the `finally`, `reply` holds `error` whenever `_untold` is set.
6. No caller waits after the worker has ended, whatever ended it, `SystemExit` and `KeyboardInterrupt` excepted (2.6).
7. A worker that outlasts `close()` is referenced until it ends, and serves nothing after its call.
8. `told` is empty when no granted call began. Its line holds tool names and counts only, is masked before it is shortened, and is added after the message bound in both history forms. Without a granted call every message is what it was.
9. The whole text of a granted result, evidence included, passes `_masked` before it is sent.
10. No file of BF-1016 slice 3 and no control's own file is changed.
11. `ship.tools()` looks a name up by the rule of a direct call. A tool it lists is the one the call runs.
