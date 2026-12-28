# AD-1333 slice 1 -- a script calls the ship's read-only tools through `ship.call`

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28

**Where the line falls.** Two slices. An `escalate`, a consensus vote, a write and a delegation can only come from a tool that needs a grant, so read-only calls stand alone and can be gated alone.

| Slice | What | Product files |
|---|---|---|
| **1, this contract** | `ship.call` and `ship.tools` for read-only tools: relay, helper, caps, the record's parent link, the run graph's edge, config (default off), golden | 6 (1 new) |
| **2, ends #1537, own contract** | the per-run grant: a `run_python` parameter naming the non-read tools the script may use, each still required to be in the agent's offer; `run_command`'s `escalate` ending the nested call with its reference; the consensus and effect-broker routes; `mcp:` tools; delegation | not counted here |

Issue acceptance lines that belong to slice 2 and are **not** claimed here: a write tool passing the direct path's route with a grant, and the `escalate` reference. In slice 1 those tools are refused.

Four points wait for slice 2, because a write makes them matter. A late result is dropped here (2.2); a late write has taken effect, so its answer must say so. A worker that outlives the relay's 5 s wait has no owner (2.4). A tool that ends the worker's own task leaves its caller waiting until the script ends (2.1). A log handler that raises while the guard reports ends the worker (2.1).

This file is over the 1,500-line guide. Most of it is code and test text to build. A smaller first slice would drop the caps or the parent link, and both are acceptance lines.

**Status:** ready to build.
**Issue:** #1537. **Number:** AD-1333, as the issue gives it. No new number.
**Dependencies:** #1529 and #1530 (merged); #1531 (AD-1329, the run reducer; merged). This slice stands on a base that holds AD-1351 slice 1 (#1650); on a base without it, only T-4 differs (its count is 1931 + 5 = 1936).
**Base:** `G:\tmp\bld-ad1329g`: main `627fc77d7` plus the 15 paths of #1531. Line numbers are readings of that tree; the blocks go by text.
**Size:** 6 product files, 2 new test files, 4 existing test files, 3 docs under `docs/development/` (one by hand, two by their generators), plus the ledger pair in C2.

## 1. Problem, and the rulings kept

A question that needs twenty reads costs twenty model turns, and every result goes through the conversation. `run_python` can already fetch a URL inside a script (`ship.fetch`, AD-1221). It has no way to call a ship tool.

The `queue13` rulings stand: Tier-1 Python, no JavaScript runtime; #1529 and #1530 complete; built after #1531. The census makes one word of the issue exact:

- **"READ permission" does not separate read tools from write tools.** The loop passes no `required`, so every direct call is checked at READ (`registry.py:377`, `agentic_loop.py:2789-2815`), and a tool without a rank matrix gives READ to every rank (`registry.py:331-333`). The repository's own list of tools that read and stay on the ship is `ROUTINE_TOOL_IDS` (`effect_tiers.py:34`). The default scope is taken from it.

**Ambient authority, stated plainly.** `ship.call` is a governed way to act. It is not the only way a script can act. A Tier-1 script keeps the host account's file access and can open its own sockets (`_network_clause`, `code_execution_tool.py:523-529`). Nothing here governs, narrows or widens that.

## 2. Decisions

### 2.1 (a) What a nested call gets unchanged, and what is added

The nested call uses the agent's **own executor object**, because that instance holds the run's plan mode, confinement, deferred schemas and approval inbox (`agentic_dispatch.py:998-1050`). It passes the same agent id, department, rank and context as the direct call.

| Existing part | Nested call |
|---|---|
| stop gate, permission, lock, unknown tool (`check_and_invoke`, `registry.py:371-509`) | unchanged: same method |
| plan mode, confinement, approval inbox (`_invoke_reserved_body`, `agentic_dispatch.py:834-975`) | unchanged: same instance |
| the executor's own masking and hooks (`executor.py:770, 816-839`) | unchanged: same method |
| derived schemas and parameter refusal (AD-1179) | unchanged: the tool's own `invoke`; `ship.tools()` gives `input_schema` |
| lifecycle rows (AD-1224) and parent link (AD-1329) | unchanged writer; added: a run id for the script and a call id `ship-<n>` |
| the loop's offer check (BF-965, `agentic_loop.py:2661`) | added: the same `offered` set is checked again |
| effect broker (strict mode) | not reached: the loop gives a script nothing in strict mode |

After `executor.invoke` returns, the loop does more to a direct result before the next model request. Every step, in order (`agentic_loop.py`), and what a nested result needs of it:

| Step of the direct path | Nested result |
|---|---|
| tracker of written files (2816) | no use: only write tools are tracked |
| strict correlation and effect handles (2818-2870, 3014-3020) | not reached: strict mode |
| fault capture (2872-2876) | not done: it is keyed to the model's own calls. A failed nested call has its durable row |
| `self_query` presentation (2880-2915) | no use: it proves what the model was shown. The key is kept out of the context (`test_a_nested_call_runs_as_the_agent`) |
| text and shape rendering (2918-2923) | replaced by JSON, in full up to the byte cap |
| a raised exception becomes text (2926-2993) | its type only (`test_an_exceptions_text_does_not_reach_the_script`) |
| capture and offload (AD-1240, 3001-3007), delivery stop (2237), kept groups (2324) | no use: they keep a large result out of the conversation, and a nested result never goes there |
| **the last masking pass (3011, `render_masking.py:127-134`)** | **needed, added:** the executor's pass leaves dictionary keys and what is past its bounds (`secret_masking.py:606-613`). `ShipCalls` masks the text it sends with the same executor's masker (`test_a_registered_value_does_not_reach_the_script`). A hit is logged with its labels; no event, as on the other routes that mask outside the loop |
| started and completed events (2708, 3021) | not sent: they tell of the model's calls. The durable rows tell of these |
| **repository guidance of a file that was read (AD-1200, 2197-2201)** | **needed, added:** `ShipCalls` merges what its reads observed, whatever the script is then sent, and the loop hands it on with the script's own result unless that is an error or is withheld (`test_the_guidance_of_a_file_a_script_read_reaches_the_next_request`, `test_guidance_follows_the_read_and_not_its_payload`, `test_a_result_the_loop_withholds_hands_on_no_guidance`) |
| call history, inner hook, tier control, trace (2206-2230) | not done: they count the model's calls, and the script is one. The nested calls are a run of their own (2.5) |
| message bound, untrusted-web frame, acknowledgement (2249-2319) | no use: no message is built from a nested result. None of the 14 tools is a framed one (`untrusted_text.py:16`) |
| refresh of the offer (2335) | unchanged: it follows every step, whatever ran |

When the result of `run_python` is an error, or the loop withholds it, no guidance is handed on. The same holds for a direct read: the loop merges guidance only from a result that is no error (`agentic_loop.py:2198`), and a withheld one is (`render_masking.py:83-98, 146-167`). What a script prints from a stored web result reaches the model without the untrusted-web frame, as what it prints from `ship.fetch` does today.

An executor without a masker masks nothing here, as in a direct call, and the capability is not refused for it. A production runtime has one (`finalize.py:1002`). When the pass reports a failure, or what it leaves is not JSON (a value that stood as a bare number), the script gets the error `tool output withheld: secret masking failed` and none of the text. A masker that raises instead is answered for by the guard below, and none of the text is sent either.

**The guidance rule.** When the executor returns a result without an error, its guidance is merged, before anything decides whether the script is sent the payload. Guidance is not masked, here or for a direct read: a registered value in an instruction file that is selected can reach the next system prompt (on the base too; ad-1337 R5, #1820). A tool error carries none, as in a direct call (`tool_call.py:825`). A call cut at its cap returned nothing, so it has none, even when the file was read: the hook that writes the durable row waits after the read (`executor.py:820-824`), and the clock can cut the call there.

**How one call ends in `ShipCalls`**, in the order of the code. The rule: while the script runs, no path leaves a waiting caller unanswered, and no `Exception` and no cancellation of its own that a tool or a masker raises ends the worker. One guard in `_serve` holds it. In `_run`, every outcome of a tool that ran goes through one sequence: time, guidance, late or not, error, masking, bytes. The first three rows are the relay's own answers. The relay also answers `op: tools` with the list, and a request with neither an `op` it knows nor a URL with `no url`; neither is a call.

Lines are of `ship_call.py` as built from U-N1, or of `fetch_broker.py` (FB) after U-2. "Counted" is calls / seconds / bytes. "Masked" says whether the text sent went through the outgoing pass; "own" is the ship's own text, which needs none.

| Line | What happened | The script gets | Counted | Guidance | Masked | Test |
|---|---|---|---|---|---|---|
| FB 138-140 | the line is no request | `malformed request` | - / - / - | no | own | `test_sandbox_fetch_broker.py` (AD-1221) |
| FB 146-154 | wrong token | `unauthorized` | - / - / - | no | own | `test_without_the_token_nothing_runs` |
| FB 159-165 | an exception outside `_serve`: a tool list that cannot be made, or a reply that cannot be written | `broker failure`, if it can still be written | what the call had counted | if merged before | own | none: injected-only |
| 135-136 | the script has ended, or serving has not begun | `this script has ended` | - / - / - | no | own | `test_with_the_flag_off_the_calls_stay_shut` |
| 108-110 | the script ends while a call waits or runs | `this script has ended` | what had been counted | no | own | `test_ending_the_relay_ends_the_call_in_progress` |
| 167-168 | a spent cap, again | that cap's text | - / - / - | no | own | `test_the_calls_cap` |
| 169-170 | no calls left | the calls cap | - / - / - | no | own | `test_the_calls_cap` |
| 172-173 | no time left: a late call spent more than there was | the total time cap | - / - / - | no | own | `test_late_answers_spend_the_scripts_time` |
| 175-177 | not a tool the script may call, or malformed | the reason | yes / - / - | no | own | `test_what_is_not_a_read_tool_is_refused_and_does_not_run`, `test_a_malformed_call_is_refused` |
| 192-193 | the clock cut the call | the time cap reached | yes / yes / - | none came back | own | `test_one_call_out_of_time`, `test_all_calls_out_of_time` |
| 210-211 | the tool returned, was refused or raised after its cap | the time cap reached | yes / yes / - | if it returned without an error | own | `test_a_late_answer_is_dropped`, `test_late_answers_spend_the_scripts_time` |
| 189-190, 212-213 | refused in time | the refusal | yes / yes / - | no | yes | `test_a_nested_call_is_refused_where_the_direct_call_is`, `test_a_registered_value_does_not_reach_the_script` |
| 191-199, 212-213 | raised in time | the type of the exception | yes / yes / - | no | own | `test_an_exceptions_text_does_not_reach_the_script` |
| 214-215 | the tool gave an error | the error, up to 2,000 characters | yes / yes / - | no | yes | `test_guidance_follows_the_read_and_not_its_payload[tool-error]` |
| 216-222 | no JSON form | an error that says so | yes / yes / - | yes | own | `test_a_result_without_a_json_form_is_an_error_and_the_next_call_runs` |
| 224-228 | the masked text is not JSON, or the pass reports a failure | `tool output withheld: secret masking failed` | yes / yes / - | yes | withheld | `test_what_cannot_be_masked_is_withheld` |
| 229-230 | over the byte cap | the bytes cap | yes / yes / - | yes | own | `test_the_result_bytes_cap` |
| 231-232 | sent | the result | yes / yes / yes | yes | yes | `test_a_nested_call_runs_as_the_agent` |
| 153-161 | the guard: something raised that nothing above answers | `the ship could not finish this call; any result is withheld` | yes / what was measured / - | if merged before | withheld | `test_a_masker_that_raises_withholds_and_the_next_call_runs`, `test_a_tools_own_cancellation_ends_its_call_and_not_the_next` |

What each outside call does when it raises:

- `executor.invoke`: a refusal is masked and sent, another `Exception` gives its type, a cancellation of the tool's own goes to the guard.
- `asyncio.timeout`: its `TimeoutError` is the cap when its clock ran out, and the tool's own otherwise (`test_a_tools_own_timeout_is_not_the_cap`).
- `json.dumps`: the row "no JSON form".
- The masker: the guard, on a result, a refusal and a tool's error alike. The log names the type only.
- `merge_instruction_observations`, `time.monotonic`: the guard. Injected-only, with no test of their own.

Outside the rule, and not tested: a tool that cancels the worker's own task, one that raises what is no `Exception`, and a log handler that raises while the guard reports. The worker ends, and a caller waits until the script does. `SystemExit` and `KeyboardInterrupt` go further: they leave the event loop, and its unwinding cancels the caller.

### 2.2 (b) The protocol

One JSON line per connection on the AD-1221 relay, with the same token and the same 8 KiB request limit.

| Request | Reply |
|---|---|
| `{"token", "op": "call", "tool_id", "params"}` | `{"result": "<JSON text>"}` or `{"error": "<reason>"}` |
| `{"token", "op": "tools"}` | `{"result": "<JSON text of a list>"}` |
| `{"token", "url", "method"}` | today's fetch reply |

`ship.call` returns the decoded output, or raises `ShipError` with the reason. One worker task per script serves the calls one at a time.

Caps, on `ExecutionConfig`:

| Field | Default | Reached |
|---|---|---|
| `ship_call_enabled` | `False` | |
| `ship_call_max_calls` | 100 | every later call is refused; refused calls count |
| `ship_call_max_result_bytes` | 8 MiB | that result is not sent, and every later call is refused |
| `ship_call_timeout_seconds` | 30 | that call ends with an error; the next may run |
| `ship_call_max_seconds` | 120 | every later call is refused; the sum of the nested calls' time |

The two time caps say what counts as an answer, not how long a tool can run. A tool that waits is cancelled at the cap. A tool that never waits (a plain file read) runs to its end, and what it returns or raises late is dropped. The script sees the same error either way, and the time is counted either way.

### 2.3 (c) Authority

- **By default:** `SCRIPT_READ_TOOL_IDS` = `ROUTINE_TOOL_IDS` without `load_tools` and `read_owned_steps` (both act on the conversation, not on ship data): 14 ids. Each must also be in the agent's offer for this run.
- **Needs a grant (slice 2), refused now:** everything else, including tools that leave the ship (`web_search`, `read_page`, `http_fetch`, `github_issue`) and `list_files`, whose tier waits for the Captain (`effect_tiers.py:44-46`).
- **Refused outright:** `run_python`.
- **Who may arm it:** the loop alone. It builds the `ShipCalls` object at the call. A caller of a dispatched run cannot pass one in: the context keys it may give are an allowlist (`agentic_dispatch.py:123-142, 3002-3012`).
- **A process outside the run:** the relay binds an ephemeral loopback port and runs a tool or a fetch only for the run's token (`fetch_broker.py:106-108, 145`). Without it the reply is `unauthorized`, or AD-1221's `malformed request` for a line that is no request. The token is compared as bytes, so one that is not ASCII is `unauthorized` too.

### 2.4 (d) Where it lives

`src/probos/tools/ship_call.py`, new: `ShipCallLimits` (1 method), `ShipCalls` (11), `ShipBroker` (3). `SandboxFetchBroker` goes from 9 to 10. No class passes 15. `CodeExecutionTool` and `AgenticLoop` gain no method. Imports go from tools to execution, security, `repository_instructions` and tools; `recall_artifact_tool.py:35` imports the masking module the same way. The worker task is held by `ShipCalls` and cancelled in `close()`, which waits 5 s for it. A tool that takes longer to give up runs on without an owner, and a warning says so. The worker's lifetime is slice 2's: this unfinished worker, and a worker that ends because the guard's own log call raised (2.1).

With the flag off, `ship.py`, the script's environment, the tool description and the result are today's (T-1).

### 2.5 (e) The run graph

Without a change the reducer would show `run_python` as a delegation with a child run, and would report a missing model request for a script. It now draws a `spawn` edge from the `run_python` call to each nested call, and neither of those.

### 2.6 Rejected, one line each

- A second listener with its own token: the relay already has one per run.
- Concurrent nested calls: needs ordering rules for the caps, and no acceptance line asks for it.
- The agent's own run id for nested calls: a run claims a trace only if the trace holds all its calls (`run_reducer.py:218-221`), so nested calls would unlink the agent's own trace.
- One function for the direct and the nested call: of the loop's steps after `invoke` (2.1) a nested result needs two, so the function would be switches for the rest. The two use the loop's own parts: the masker, and the merge of guidance.
- A handler at each outside call in place of the one guard in `_serve`: each needs its own test, and the next outside call would need one more.
- A separate function from outcome to reply, called by every return: it needs a type for the outcome, and `_run` is that one sequence already.
- Guidance only for a payload the script was sent: the caps are the script's limits, and the file was read all the same.
- `read_file` and `codebase_read_source`, the two tools whose results carry guidance, left out of the script's tools: reading many files is the main use.
- `unauthorized` for every request that fails before the token is read: AD-1221's tests pin `malformed request`.
- A nested `ShipCallConfig` model: five fields sit beside the two `fetch_broker_*` ones.
- A JavaScript or WASM runtime: the issue excludes it.

## 3. Census

| What | Total | Where |
|---|---|---|
| Users of `SandboxFetchBroker` in `src/` | 1 | `code_execution_tool.py:649` |
| Users of `_start_fetch_broker` in `src/` | 1 | `code_execution_tool.py:798` |
| Test fakes of `_start_fetch_broker` taking exactly `(self, cfg, workdir)` | 2 | `test_ad1247_execution_audit.py:457, 586`; so no third argument is passed when off |
| `fetch_broker=bool(broker_env)` audit lines | 3 | `code_execution_tool.py:840, 906, 959` |
| Places that write the helper | 1 `.write_text` | pinned by `test_ad1344_constitution_write_refusal.py:795`; stays one |
| Routine tools | 16 | `effect_tiers.py:34-39`; 14 for a script |

## 4. Operation order and commits

1. **C0**: this contract.
2. **F0**: T-1 and T-2 only. T-1 passes; T-2 does not import.
3. **C1**: U-1 to U-6, T-1 to T-7, then run `scripts/gen_config_reference.py` and `scripts/check_config_facade.py --update-baseline`. Commit body `Refs #1537.`
4. **C2**: U-K1, U-K2 and the ledger pair by `scripts/gen_ad_ledger.py`.

**May not:** add a tool to the script's set; pass a third argument to `_start_fetch_broker` when nothing is armed; add a second `.write_text` there; change `tools/executor.py`, `tools/registry.py` or `agentic_dispatch.py`; arm the flag in `config/system.yaml`.

**Hard stops:** a SEARCH text that does not stand exactly once; an existing test outside T-3 to T-7 that needs a change; T-1 failing on either tree; #1531 not on main.

**No stop:** if the base does not hold AD-1351 slice 1, or another change moved the pinned number of config fields, T-4's SEARCH is the base's own assert line and its count is five up from what the base has.

## 5. Tests

Results on the unchanged product are readings, not runs.

| File | Nodes | On C0 |
|---|---|---|
| `tests/test_ad1333_off_golden.py` (T-1) | 5 | all pass |
| `tests/test_ad1333_ship_call.py` (T-2) | 78 | the file does not import: `probos.tools.ship_call` is not there |

Acceptance lines and their tests:

| Issue line | Test |
|---|---|
| 20 reads, one printed line, 20 children of the script run | `test_twenty_reads_and_one_line_reaches_the_model` |
| a write tool without a grant is refused | `test_what_is_not_a_read_tool_is_refused_and_does_not_run` |
| a nested call can do no more than a direct one | `test_a_nested_call_is_refused_where_the_direct_call_is`, `test_a_tool_outside_the_offer_is_refused`, `test_a_nested_call_runs_as_the_agent` |
| caps, a clear error, no hang | `test_the_calls_cap`, `test_the_result_bytes_cap`, `test_one_call_out_of_time`, `test_all_calls_out_of_time`, `test_a_late_answer_is_dropped`, `test_late_answers_spend_the_scripts_time`, `test_a_masker_that_raises_withholds_and_the_next_call_runs`, `test_a_tools_own_cancellation_ends_its_call_and_not_the_next` |
| a process without the token | `test_without_the_token_nothing_runs` |
| nested `run_python` | `test_what_is_not_a_read_tool_is_refused_and_does_not_run[run_python]` |
| off is today's | T-1 |

In `test_one_call_out_of_time` the cap is 0.5 s so that the quick tool has room on a busy host; the value pins nothing else. The reason in T-7's row is a record: that census asserts which call sites exist, not what their reasons say. The behaviour the reason names is asserted in T-2.

The model for a real sandbox is `test_script_in_real_sandbox_fetches_through_ship` (`test_sandbox_fetch_broker.py:338`); for the crossing test, `test_a_real_parent_and_child_join_from_model_call_to_graph` (`test_ad1329_run_evidence.py:545`).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Red counts are readings, not runs, but for M2 and M17, which were measured. M2 fails `test_the_script_set_is_pinned`, `test_what_is_not_a_read_tool_is_refused_and_does_not_run[write_file]`, `test_the_list_names_what_may_be_called` and `test_the_real_helper_in_a_real_sandbox`; M17 fails `test_an_exceptions_text_does_not_reach_the_script` and `test_a_tools_own_timeout_is_not_the_cap`. `SC` is `src/probos/tools/ship_call.py`, `CE` `src/probos/tools/code_execution_tool.py`, `AL` `src/probos/cognitive/swe_harness/agentic_loop.py`, `RR` `src/probos/cognitive/run_reducer.py`, `FB` `src/probos/execution/fetch_broker.py`.

| # | File | Old | New | Red | Killed by |
|---|---|---|---|---|---|
| M1 | SC | `result = await self._executor.invoke(` | `result = await self._registry.get_tool(tool_id).invoke(params, {}) if True else await self._executor.invoke(` | 6 or more | `test_a_nested_call_is_refused_where_the_direct_call_is` |
| M2 | SC | `ROUTINE_TOOL_IDS - {"load_tools", "read_owned_steps"}` | `ROUTINE_TOOL_IDS ^ {"load_tools", "read_owned_steps", "write_file"}` | 4 | `test_the_script_set_is_pinned` |
| M3 | FB | `if not isinstance(token, str) or not secrets.compare_digest(` + newline + `                token.encode("utf-8", "surrogatepass"), self._token.encode("utf-8")` + newline + `            ):` | `if not isinstance(token, str):` | 2 or more | `test_without_the_token_nothing_runs` |
| M4 | SC | `if self._made >= limits.max_calls:` | `if False:` | 1 | `test_the_calls_cap` |
| M5 | SC | `if self._bytes + len(sent) > limits.max_result_bytes:` | `if False:` | 3 | `test_the_result_bytes_cap` |
| M6 | SC | `async with asyncio.timeout(seconds) as clock:` | `async with asyncio.timeout(None) as clock:` | 2 | `test_one_call_out_of_time` |
| M7 | SC | `seconds = min(limits.call_seconds, left)` | `seconds = limits.call_seconds` | 2 | `test_all_calls_out_of_time` |
| M8 | SC | `return "a script may not start another script"` | `return None` | 1 | `test_what_is_not_a_read_tool_is_refused_and_does_not_run[run_python]` |
| M9 | SC | `if tool_id not in self._offered:` | `if False:` | 1 | `test_a_tool_outside_the_offer_is_refused` |
| M10 | SC | `self.run_id = uuid.uuid4().hex` | `self.run_id = str(context.get("_agentic_run_id"))` | 2 | `test_a_nested_call_runs_as_the_agent` |
| M11 | SC | `delegated=True` | `delegated=False` | 1 | `test_twenty_reads_and_one_line_reaches_the_model` |
| M12 | SC | `with tool_recording_scope():` | `if True:` | 1 | `test_a_script_spends_its_own_record_budget` |
| M13 | SC | `worker.cancel()` | `pass` | 1 | `test_ending_the_relay_ends_the_call_in_progress` |
| M14 | SC | `if getattr(cfg, "ship_call_enabled", False) is True and type(held) is ShipCalls:` | `if type(held) is ShipCalls:` | 2 | `test_only_the_flag_and_the_loops_own_object_arm_it` |
| M15 | SC | same Old as M14 | `if getattr(cfg, "ship_call_enabled", False) is True and held is not None:` | 1 | `test_only_the_flag_and_the_loops_own_object_arm_it` |
| M16 | AL | `if use.tool_call.name == SCRIPT_TOOL_ID and not strict:` | `if use.tool_call.name == SCRIPT_TOOL_ID:` | 1 | `test_the_loop_gives_calls_to_a_script_only` |
| M17 | SC | `raised {type(exc).__name__}"` | `raised {exc}"` | 2 | `test_an_exceptions_text_does_not_reach_the_script` |
| M18 | CE | `fetch_relay = bool(broker_env) and getattr(broker, "fetches", True)` | `fetch_relay = bool(broker_env)` | 1 | `test_the_real_helper_in_a_real_sandbox` |
| M19 | RR | `if len(matches) == 1 and matches[0].tool == SCRIPT_TOOL:` | `if False:` | 2 | `test_a_scripts_calls_hang_from_the_script` |
| M20 | SC | `"_tool_result_presentation", "iteration",` | `"_tool_result_presentation",` | 2 | `test_a_nested_call_runs_as_the_agent` |
| M21 | SC | `mask = RouteTextMask(self._masker, route="ship_call")` | `mask = RouteTextMask(None, route="ship_call")` | 4 | `test_a_registered_value_does_not_reach_the_script` |
| M22 | SC | `if sent is not text and not _is_json(sent):` | `if False:` | 2 | `test_what_cannot_be_masked_is_withheld` |
| M23 | SC | `failure = self._masked(str(exc))` | `failure = str(exc)` | 2 | `test_a_registered_value_does_not_reach_the_script` |
| M24 | SC | `if spent > seconds:` | `if False:` | 8 | `test_a_late_answer_is_dropped` |
| M25 | SC | `if type(observed) is InstructionObservation and result.error is None:` | `if False:` | 6 | `test_the_guidance_of_a_file_a_script_read_reaches_the_next_request` |
| M26 | AL | `if script_calls is not None and script_calls.instructions is not None and type(raw_result) is ToolResult:` | `if False:` | 2 | `test_the_guidance_of_a_file_a_script_read_reaches_the_next_request` |
| M27 | FB | `token.encode("utf-8", "surrogatepass"), self._token.encode("utf-8")` | `token, self._token` | 4 | `test_without_the_token_nothing_runs` |
| M28 | FB | `"surrogatepass"` | `"strict"` | 2 | `test_without_the_token_nothing_runs` |
| M29 | SC | `self._seconds += spent` | `pass` | 1 | `test_late_answers_spend_the_scripts_time` |
| M30 | SC | same Old as M25 | `if type(observed) is InstructionObservation:` | 1 | `test_guidance_follows_the_read_and_not_its_payload[tool-error]` |
| M31 | SC | same Old as M25 | `if type(observed) is InstructionObservation and result.error is None and spent <= seconds:` | 1 | `test_guidance_follows_the_read_and_not_its_payload[late]` |
| M32 | SC | `except (Exception, asyncio.CancelledError) as exc:` | `except asyncio.CancelledError as exc:` | 1 | `test_a_masker_that_raises_withholds_and_the_next_call_runs` |
| M33 | SC | same Old as M32 | `except Exception as exc:` | 1 | `test_a_tools_own_cancellation_ends_its_call_and_not_the_next` |
| M34 | SC | `if isinstance(exc, asyncio.CancelledError) and (worker is None or worker.cancelling()):` | `if False:` | 1 | `test_ending_the_relay_ends_the_call_in_progress` |
| M35 | SC | `if left <= 0:` | `if False:` | 1 | `test_late_answers_spend_the_scripts_time` |
| M36 | AL | `if isinstance(tool_result, InstructionToolCallResult) and not tool_result.is_error:` | `if isinstance(tool_result, InstructionToolCallResult):` | 2 | `test_a_result_the_loop_withholds_hands_on_no_guidance` |
| control | SC | `AD-1333: a script made` | `AD-1333: one script made` | 0 | none |

No mutant stands for the masking of a tool's own error text: the executor has masked it before, so no test would see the difference.

## 7. Focused groups and premises

Counts are test functions by a search for `def test` (parametrised cases are more).

| Group | Files | Functions |
|---|---|---|
| G1 relay and tool | `test_sandbox_fetch_broker`, `test_ad1066_code_execution_tool`, `test_ad1247_execution_audit`, `test_ad1278_audit_durability`, `test_issue1417_run_python_child_ownership`, `test_issue1421_http_fetch_safe_methods`, `test_bf734_ship_helper_not_a_package`, `test_bf781_execution_tool_claims`, `test_bf785_ship_fetch_is_offered_only_when_usable`, `test_bf786_run_python_describes_itself` | 177 |
| G2 loop and graph | `test_ad1191_delegation_wire`, `test_ad1329_run_reducer`, `test_ad1329_run_evidence`, `test_ad1152_agentic_correlation`, `test_ad1147_parallel_tools`, `test_ad1179_tool_schema_golden` | not all counted |
| G3 config | `test_ad1270e1_config_facade`, `test_ad1270e2e_operations_models`, `test_ad1185_config_profiles` | 218 |
| G4 censuses | `test_ad1337_render_seam`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1344_constitution_write_refusal`, `test_ad1346_admission_service`, `test_ad1346_admission_subprocess_plumbing`, `test_ad1356_s2_tool_effect_table` | not all counted |
| G5 ledger | the ledger group you ran for #1531 | |

New files: run alone, and with `-n 2 --dist=loadfile` under `scripts/_gate_pytest_plugin.py`.

**Repository checks.** Moved: `check_config_facade.py` and `gen_config_reference.py` (five fields, generated), `check_config_profiles.py` (one default-off flag, T-6), `gen_ad_ledger.py` (C2). Not moved: `check_seam_contracts.py` (it reads `docs/development/seams/*.yaml`, and no name there changes), `check_store_registry.py` (no store), `check_architecture_principles.py` (2.4). `compileall` must pass.

**Premises to check first.** PK1: #1531 is on main. PK2: every SEARCH text stands once. PK3: `field_definitions` reads 1932, or five less than you will write.

**Host time.** From `tests/fixtures/file_durations.json`: `test_ad1191` 3.7 s, `test_ad1247` 9.8 s, `test_ad1066` 1.0 s, `test_sandbox_fetch_broker` 0.4 s. The other files and the mutation run were not measured, so no total is given.

## 8. Implementation

### U-1: `src/probos/config_models/operations.py` (one block)

SEARCH:
```python
    fetch_broker_max_body_bytes: int = 8 * 1024 * 1024
```
REPLACE:
```python
    fetch_broker_max_body_bytes: int = 8 * 1024 * 1024
    # AD-1333: a script run by run_python may call the ship's read-only tools (`import ship; ship.call(...)`), each
    # through the calling agent's own executor and offer. Default OFF: a capability increase is the operator's choice.
    ship_call_enabled: bool = False
    # AD-1333: what one script may spend. A reached cap refuses the script's later calls; it never waits.
    ship_call_max_calls: int = Field(default=100, ge=1, le=1000)
    ship_call_max_result_bytes: int = Field(default=8 * 1024 * 1024, ge=1024, le=64 * 1024 * 1024)
    # AD-1333: one call's clock, and the clock of all of one script's calls together.
    ship_call_timeout_seconds: float = Field(default=30.0, gt=0.0, le=300.0)
    ship_call_max_seconds: float = Field(default=120.0, gt=0.0, le=3600.0)
```

### U-2: `src/probos/execution/fetch_broker.py` (three blocks)

SEARCH:
```python
            if not isinstance(token, str) or not secrets.compare_digest(
                token, self._token
            ):
```
REPLACE:
```python
            # Compared as bytes: compare_digest raises for text that is not ASCII.
            if not isinstance(token, str) or not secrets.compare_digest(
                token.encode("utf-8", "surrogatepass"), self._token.encode("utf-8")
            ):
```

SEARCH:
```python
            url = payload.get("url")
            if not isinstance(url, str) or not url:
                await self._respond(writer, {"error": "no url"})
                return
            method = payload.get("method")
            method = method if isinstance(method, str) and method else "GET"

            result = await self._fetch(url, method)
            self._served += 1
            await self._respond(writer, result)
```
REPLACE:
```python
            reply, fetched = await self._answer(payload)
            self._served += fetched
            await self._respond(writer, reply)
```

SEARCH:
```python
    async def _read_request(
```
REPLACE:
```python
    async def _answer(self, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
        """The reply to a request whose token was right, and how many fetches it was. AD-1333 answers more kinds."""
        url = payload.get("url")
        if not isinstance(url, str) or not url:
            return {"error": "no url"}, 0
        method = payload.get("method")
        method = method if isinstance(method, str) and method else "GET"
        return await self._fetch(url, method), 1

    async def _read_request(
```

### U-N1: new file `src/probos/tools/ship_call.py`

```python
"""AD-1333 (#1537): a script run by ``run_python`` calls the ship's read-only tools.

The script asks over the run's own loopback relay (AD-1221). Each call goes through the calling agent's own executor,
with that agent's identity, and only for a tool that is both in ``SCRIPT_READ_TOOL_IDS`` and in the agent's offer for
this run. The script holds no authority of its own.

This governs ``ship.call`` and nothing else: a Tier-1 script keeps the host account's file access and sockets.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass
from typing import Any, Final

from probos.execution.fetch_broker import SandboxFetchBroker
from probos.execution.long_runs import EXECUTION_LONG_RUN_GRANT_KEY
from probos.repository_instructions import InstructionObservation, merge_instruction_observations
from probos.security.secret_masking import MASKING_FAILED_TEXT, RouteTextMask, secret_masker_of
from probos.tools.effect_tiers import ROUTINE_TOOL_IDS
from probos.tools.executor import tool_call_scope, tool_recording_scope
from probos.tools.registry import ToolPermissionDenied

logger = logging.getLogger(__name__)

SCRIPT_TOOL_ID: Final = "run_python"
#: The key under which the agentic loop hands ``run_python`` its ``ShipCalls``.
SHIP_CALLS_KEY: Final = "_ship_calls"
#: The tools a script may call without a grant: the routine tools (each reads and stays on the ship), less the two that
#: act on the conversation itself.
SCRIPT_READ_TOOL_IDS: Final[frozenset[str]] = ROUTINE_TOOL_IDS - {"load_tools", "read_owned_steps"}

#: What belongs to the ``run_python`` call and not to a call made inside it.
_KEPT_OUT: Final[frozenset[str]] = frozenset({
    EXECUTION_LONG_RUN_GRANT_KEY, "_workspace_read", "_tool_result_presentation", "iteration",
})
_ENDED: Final = "this script has ended"
_UNFINISHED: Final = "the ship could not finish this call; any result is withheld"
_END_SECONDS: Final = 5.0
_MAX_ERROR_CHARS: Final = 2_000
_SHOWN_ID_CHARS: Final = 80


@dataclass(frozen=True)
class ShipCallLimits:
    """What one script may spend."""

    max_calls: int
    max_result_bytes: int
    call_seconds: float
    total_seconds: float

    @classmethod
    def from_config(cls, cfg: Any) -> ShipCallLimits:
        return cls(
            max_calls=cfg.ship_call_max_calls, max_result_bytes=cfg.ship_call_max_result_bytes,
            call_seconds=cfg.ship_call_timeout_seconds, total_seconds=cfg.ship_call_max_seconds,
        )


class ShipCalls:
    """One script's calls to the ship's tools: the agent's executor, offer and identity, and what the script has spent.

    The agentic loop makes one for each ``run_python`` call. It does nothing until ``start_serving``.
    """

    def __init__(
        self, executor: Any, offered: frozenset[str], *, agent_id: str, department: Any, rank: Any,
        context: dict[str, Any],
    ) -> None:
        self.run_id = uuid.uuid4().hex
        #: The repository guidance of the files this script read (AD-1200). The loop hands it on with its result.
        self.instructions: InstructionObservation | None = None
        self._executor = executor
        self._masker = secret_masker_of(executor)
        self._offered = offered
        self._agent_id = agent_id
        self._department = department
        self._rank = rank
        self._context = {key: value for key, value in context.items() if key not in _KEPT_OUT}
        self._context["_agentic_run_id"] = self.run_id
        self._registry: Any = None
        self._limits = ShipCallLimits(0, 0, 0.0, 0.0)
        self._queue: asyncio.Queue[tuple[asyncio.Future[dict[str, Any]], Any, Any]] = asyncio.Queue()
        self._waiting: set[asyncio.Future[dict[str, Any]]] = set()
        self._worker: asyncio.Task[None] | None = None
        self._refused_from_now: str | None = None
        self._made = 0
        self._bytes = 0
        self._seconds = 0.0

    def start_serving(self, limits: ShipCallLimits, registry: Any) -> None:
        """Start serving. Called inside ``run_python``, so the worker inherits that call as the parent of its rows."""
        self._limits = limits
        self._registry = registry
        self._worker = asyncio.create_task(self._serve(), name="ship-calls")

    async def close(self) -> None:
        """Answer whoever waits, and end the call in progress. Safe to call twice and before ``start_serving``."""
        worker, self._worker = self._worker, None
        if worker is None:
            return
        worker.cancel()
        for answer in self._waiting:
            if not answer.done():
                answer.set_result({"error": _ENDED})
        _, running = await asyncio.wait({worker}, timeout=_END_SECONDS)
        if running:
            logger.warning(
                "AD-1333: a tool called from a script did not end within %.0f s of the script's end; its answer goes "
                "nowhere, and the script's own result is unaffected", _END_SECONDS,
            )
        logger.info(
            "AD-1333: a script made %d tool calls in %.1f s and took %d result bytes",
            self._made, self._seconds, self._bytes,
        )

    def tools(self) -> str:
        """JSON text: the tools this script may call, with their parameters."""
        listed = []
        for tool_id in sorted(SCRIPT_READ_TOOL_IDS & self._offered):
            tool = None if self._registry is None else self._registry.get_tool(tool_id)
            if tool is not None:
                listed.append({
                    "tool_id": tool_id, "description": tool.description, "input_schema": tool.input_schema,
                })
        return json.dumps(listed, default=str)

    async def call(self, tool_id: Any, params: Any) -> dict[str, Any]:
        """The reply to one ``ship.call``. Calls run one at a time, in the order they arrive."""
        if self._worker is None:
            return {"error": _ENDED}
        answer: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._waiting.add(answer)
        self._queue.put_nowait((answer, tool_id, params))
        try:
            return await answer
        finally:
            self._waiting.discard(answer)

    async def _serve(self) -> None:
        with tool_recording_scope():  # a script spends its own budget of tool rows, not the agent's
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
                    logger.warning(
                        "AD-1333: %s ended the answer to a call of %s by a script of agent %s; any result is withheld, "
                        "and the script gets an error and goes on", type(exc).__name__, tool_id, self._agent_id[:12],
                    )
                    reply = {"error": _UNFINISHED}
                if not answer.done():
                    answer.set_result(reply)

    async def _run(self, tool_id: Any, params: Any) -> dict[str, Any]:
        limits = self._limits
        if self._refused_from_now is not None:
            return {"error": self._refused_from_now}
        if self._made >= limits.max_calls:
            return self._refuse_from_now(f"this script has used its {limits.max_calls} tool calls")
        left = limits.total_seconds - self._seconds
        if left <= 0:
            return self._out_of_time(tool_id, left)
        self._made += 1
        refusal = self._refusal(tool_id, params)
        if refusal is not None:
            return {"error": refusal}
        seconds = min(limits.call_seconds, left)
        result: Any = None
        failure: str | None = None
        started = time.monotonic()
        try:
            with tool_call_scope(self.run_id, f"ship-{self._made}", delegated=True):
                async with asyncio.timeout(seconds) as clock:
                    result = await self._executor.invoke(
                        agent_id=self._agent_id, tool_id=tool_id, params=params,
                        agent_department=self._department, agent_rank=self._rank, context=dict(self._context),
                    )
        except ToolPermissionDenied as exc:
            failure = self._masked(str(exc))
        except Exception as exc:
            if isinstance(exc, TimeoutError) and clock.expired():
                return self._out_of_time(tool_id, left)
            # The text of an exception has not been masked, so only its type leaves the ship.
            logger.warning(
                "AD-1333: %s raised %s when a script of agent %s called it; the script gets an error and goes on",
                tool_id, type(exc).__name__, self._agent_id[:12],
            )
            failure = f"{tool_id} raised {type(exc).__name__}"
        finally:
            spent = time.monotonic() - started
            self._seconds += spent
        # Guidance follows the read, whatever the script is sent. The typed result belongs to the cognitive layer, so
        # the observation is read by its own type.
        observed = getattr(result, "repository_instructions", None)
        if type(observed) is InstructionObservation and result.error is None:
            self.instructions = merge_instruction_observations(
                self.instructions or InstructionObservation(), observed,
            )
        if spent > seconds:  # a tool that never waits cannot be cut short: what it returns or raises late is dropped
            return self._out_of_time(tool_id, left)
        if failure is not None:
            return {"error": failure}
        if result.error:
            return {"error": self._masked(str(result.error))[:_MAX_ERROR_CHARS]}
        try:
            text = json.dumps(result.output, default=str)
        except Exception:
            logger.warning(
                "AD-1333: a result of %s has no JSON form; the script gets an error and goes on", tool_id,
            )
            return {"error": f"the result of {tool_id} has no JSON form"}
        sent = self._masked(text)
        if sent is not text and not _is_json(sent):
            logger.warning(
                "AD-1333: a result of %s could not be masked and stay JSON; it is withheld from the script", tool_id,
            )
            return {"error": MASKING_FAILED_TEXT}
        if self._bytes + len(sent) > limits.max_result_bytes:  # ASCII, so characters are bytes
            return self._refuse_from_now(f"this script has used its {limits.max_result_bytes} bytes of tool results")
        self._bytes += len(sent)
        return {"result": sent}

    def _masked(self, text: str) -> str:
        """``text`` after the pass the loop makes over a direct result's text (AD-1337 S3), with the same masker.

        The executor's own pass leaves dictionary keys and what is past its bounds. ``text`` itself when it holds no
        known value; ``MASKING_FAILED_TEXT`` when the pass fails. A masker that raises is answered for by ``_serve``.
        """
        mask = RouteTextMask(self._masker, route="ship_call")
        sent = mask(text)
        mask.settle()  # logs the labels, or that the pass failed
        return sent

    def _out_of_time(self, tool_id: Any, left: float) -> dict[str, Any]:
        """The answer to a call that ran past its cap, or that had no time left; ``left`` is what the script had."""
        limits = self._limits
        if left <= limits.call_seconds:
            return self._refuse_from_now(f"this script has used its {limits.total_seconds:g} s of tool time")
        return {"error": f"{tool_id} did not answer within {limits.call_seconds:g} s"}

    def _refusal(self, tool_id: Any, params: Any) -> str | None:
        if type(tool_id) is not str:
            return "a tool id is text"
        shown = repr(tool_id[:_SHOWN_ID_CHARS])
        if tool_id == SCRIPT_TOOL_ID:
            return "a script may not start another script"
        if tool_id not in SCRIPT_READ_TOOL_IDS:
            return f"{shown} is not one of the read-only tools a script may call; ship.tools() lists them"
        if tool_id not in self._offered:
            return f"{shown} is not one of your tools in this run"
        if type(params) is not dict:
            return "params is a dict"
        return None

    def _refuse_from_now(self, reason: str) -> dict[str, Any]:
        """A spent cap: this call and every later one gets the same answer."""
        self._refused_from_now = reason
        return {"error": reason}


def _is_json(text: str) -> bool:
    try:
        json.loads(text)
    except (ValueError, RecursionError):
        return False
    return True


class ShipBroker(SandboxFetchBroker):
    """The AD-1221 relay, answering a script's tool calls as well."""

    def __init__(self, calls: ShipCalls, *, fetch: Any = None) -> None:
        super().__init__(fetch=_no_fetch if fetch is None else fetch)
        self._calls = calls
        #: Whether ``ship.fetch`` has a fetcher behind it in this run.
        self.fetches = fetch is not None

    async def _answer(self, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
        op = payload.get("op")
        if op == "call":
            return await self._calls.call(payload.get("tool_id"), payload.get("params")), 0
        if op == "tools":
            return {"result": self._calls.tools()}, 0
        return await super()._answer(payload)

    async def stop(self) -> None:
        try:
            await self._calls.close()
        finally:
            await super().stop()


async def _no_fetch(url: str, method: str) -> dict[str, Any]:
    return {"error": "the ship's fetch relay is not available in this run"}


def armed_ship_calls(cfg: Any, context: dict[str, Any]) -> tuple[ShipCalls, ...]:
    """The loop's ``ShipCalls`` when the operator turned the capability on, else nothing."""
    held = context.get(SHIP_CALLS_KEY)
    if getattr(cfg, "ship_call_enabled", False) is True and type(held) is ShipCalls:
        return (held,)
    return ()


#: Prompt text. Its wording stays clear of ``decomposer._CAPABILITY_GAP_RE``.
SHIP_CALL_CLAUSE: Final = (
    " READ-ONLY SHIP TOOLS FROM A SCRIPT: `import ship; ship.call(tool_id, params)` runs one of your own read-only "
    "tools and returns its output, and `ship.tools()` lists the ones you may call, with their parameters. Use it when "
    "a question needs many reads: loop and filter here, and print only the answer. The same permissions apply as when "
    "you call the tool yourself. A refusal or a tool error raises ship.ShipError."
)

#: Appended to ``SANDBOX_HELPER_SOURCE`` (AD-1221) for an armed run. Standard library only.
SHIP_CALL_HELPER_SOURCE: Final = '''

__all__ += ["call", "tools", "ShipError"]


class ShipError(RuntimeError):
    """The ship refused the call, or the tool gave an error. The text is the reason."""


def _ask(request):
    host = os.environ.get("PROBOS_FETCH_HOST")
    port = os.environ.get("PROBOS_FETCH_PORT")
    token = os.environ.get("PROBOS_FETCH_TOKEN")
    if not (host and port and token):
        raise ShipError("the ship's tools are not available in this run")
    try:
        line = json.dumps({"token": token, **request}).encode("utf-8") + b"\\n"
    except (TypeError, ValueError) as exc:
        raise ShipError("params must be JSON: %s" % exc)
    if len(line) > 8192:
        raise ShipError("this call is %d bytes; a call holds at most 8192" % len(line))
    chunks = []
    try:
        with socket.create_connection((host, int(port)), timeout=30) as sock:
            sock.settimeout(None)
            sock.sendall(line)
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
    except OSError as exc:
        raise ShipError("the ship did not answer: %s" % exc)
    try:
        payload = json.loads(b"".join(chunks).decode("utf-8"))
    except ValueError:
        raise ShipError("the ship gave no readable answer")
    if "error" in payload:
        raise ShipError(str(payload["error"]))
    return json.loads(payload["result"])


def call(tool_id, params=None):
    """Run one of your own read-only ship tools and return its output. Raises ShipError with the reason."""
    return _ask({"op": "call", "tool_id": tool_id, "params": {} if params is None else params})


def tools():
    """The tools this script may call: a list of dicts with `tool_id`, `description` and `input_schema`."""
    return _ask({"op": "tools"})
'''
```

### U-3: `src/probos/tools/code_execution_tool.py` (eleven blocks)

SEARCH:
```python
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params
```
REPLACE:
```python
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params
from probos.tools.ship_call import (
    SHIP_CALL_CLAUSE,
    SHIP_CALL_HELPER_SOURCE,
    ShipBroker,
    ShipCallLimits,
    ShipCalls,
    armed_ship_calls,
)
```

SEARCH:
```python
            + limits
            + network
        )
```
REPLACE:
```python
            + limits
            + network
            + (SHIP_CALL_CLAUSE if getattr(self._cfg(), "ship_call_enabled", False) is True else "")  # AD-1333
        )
```

SEARCH:
```python
        self, cfg: Any, workdir: Path,
    ) -> tuple[dict[str, str], SandboxFetchBroker | None]:
```
REPLACE:
```python
        self, cfg: Any, workdir: Path, calls: ShipCalls | None = None,
    ) -> tuple[dict[str, str], SandboxFetchBroker | None]:
```

SEARCH:
```python
        if not getattr(cfg, "fetch_broker_enabled", False):
            return {}, None

        fetcher = self._governed_fetcher()
        if fetcher is None:
            logger.warning(
```
REPLACE:
```python
        fetch_on = bool(getattr(cfg, "fetch_broker_enabled", False))
        if not fetch_on and calls is None:
            return {}, None

        fetcher = self._governed_fetcher() if fetch_on else None
        if fetch_on and fetcher is None:
            logger.warning(
```

SEARCH:
```python
                "probos.fetch() will report it is unavailable"
            )
            return {}, None
```
REPLACE:
```python
                "probos.fetch() will report it is unavailable"
            )
            if calls is None:
                return {}, None
```

SEARCH:
```python
        broker = SandboxFetchBroker(fetch=_fetch)
        try:
            host, port, token = await broker.start()
            (workdir / SANDBOX_HELPER_FILENAME).write_text(
                SANDBOX_HELPER_SOURCE, encoding="utf-8"
            )
```
REPLACE:
```python
        broker: SandboxFetchBroker
        helper = SANDBOX_HELPER_SOURCE
        if calls is None:
            broker = SandboxFetchBroker(fetch=_fetch)
        else:  # AD-1333: the same relay also answers this script's tool calls
            broker = ShipBroker(calls, fetch=None if fetcher is None else _fetch)
            helper += SHIP_CALL_HELPER_SOURCE
        try:
            host, port, token = await broker.start()
            if calls is not None:
                calls.start_serving(ShipCallLimits.from_config(cfg), getattr(self._runtime, "tool_registry", None))
            (workdir / SANDBOX_HELPER_FILENAME).write_text(helper, encoding="utf-8")
```

SEARCH:
```python
        broker_env: dict[str, str] = {}
        res: Any = None
```
REPLACE:
```python
        broker_env: dict[str, str] = {}
        fetch_relay = False  # AD-1333: whether the script had a fetch relay, which is what the audit field says
        res: Any = None
```

SEARCH:
```python
            broker_env, broker = await self._start_fetch_broker(cfg, workdir)
```
REPLACE:
```python
            broker_env, broker = await self._start_fetch_broker(cfg, workdir, *armed_ship_calls(cfg, ctx))
            fetch_relay = bool(broker_env) and getattr(broker, "fetches", True)
```

SEARCH:
```python
                fetch_broker=bool(broker_env),
                error_type=(
                    "stopped_at_shutdown" if res.error == "stopped: shutdown"
```
REPLACE:
```python
                fetch_broker=fetch_relay,
                error_type=(
                    "stopped_at_shutdown" if res.error == "stopped: shutdown"
```

SEARCH:
```python
                    fetch_broker=bool(broker_env),
                    error_type=type(exc).__name__,
```
REPLACE:
```python
                    fetch_broker=fetch_relay,
                    error_type=type(exc).__name__,
```

SEARCH:
```python
                        fetch_broker=bool(broker_env),
                        # Named for what is known here. Cancellation is the
```
REPLACE:
```python
                        fetch_broker=fetch_relay,
                        # Named for what is known here. Cancellation is the
```

### U-4: `src/probos/cognitive/swe_harness/agentic_loop.py` (four blocks)

SEARCH:
```python
from probos.cognitive.swe_harness.turn_diff import TurnDiffSlot
```
REPLACE:
```python
from probos.cognitive.swe_harness.tools import InstructionToolResult
from probos.cognitive.swe_harness.turn_diff import TurnDiffSlot
```

SEARCH:
```python
from probos.tools.self_query_tool import SELF_QUERY_OPTIONAL_DOMAINS
```
REPLACE:
```python
from probos.tools.self_query_tool import SELF_QUERY_OPTIONAL_DOMAINS
from probos.tools.ship_call import SCRIPT_TOOL_ID, SHIP_CALLS_KEY, ShipCalls
```

SEARCH:
```python
            # AD-1329 (#1531): the durable rows of this call name it, and a run delegated inside it names it as parent.
```
REPLACE:
```python
            # AD-1333 (#1537): what a script may call is what this agent may: this executor, this offer, this identity.
            # Inert unless the operator armed ``execution.ship_call_enabled``.
            script_calls: ShipCalls | None = None
            if use.tool_call.name == SCRIPT_TOOL_ID and not strict:
                script_calls = invocation_context[SHIP_CALLS_KEY] = ShipCalls(
                    self._executor, offered, agent_id=str(context.get("agent_id", "")),
                    department=context.get("department", "engineering"), rank=context.get("rank", "ensign"),
                    context=invocation_context,
                )
            # AD-1329 (#1531): the durable rows of this call name it, and a run delegated inside it names it as parent.
```

SEARCH:
```python
            if diff_call is not None:  # AD-1332 S2 (#1535): the tracker records whether the call succeeded
```
REPLACE:
```python
            # AD-1333 (#1537): the guidance of the files a script read goes with its result, as with a direct read's.
            if script_calls is not None and script_calls.instructions is not None and type(raw_result) is ToolResult:
                raw_result = InstructionToolResult(
                    output=raw_result.output, error=raw_result.error, duration_ms=raw_result.duration_ms,
                    metadata=raw_result.metadata, repository_instructions=script_calls.instructions,
                )
            if diff_call is not None:  # AD-1332 S2 (#1535): the tracker records whether the call succeeded
```

### U-5: `src/probos/cognitive/run_reducer.py` (four blocks)

SEARCH:
```python
DELEGATE_TOOL = "delegate_task"
```
REPLACE:
```python
DELEGATE_TOOL = "delegate_task"
#: AD-1333: a script's own tool calls are a run whose parent is this tool's call. No model asked for them.
SCRIPT_TOOL = "run_python"
```

SEARCH:
```python
    first = _inferences(graph, rows.calls)
    for run in rows.runs:
        for code in ("model_input_unrecorded", "final_inference_unrecorded", "compaction_unrecorded"):
```
REPLACE:
```python
    first = _inferences(graph, rows.calls)
    scripts = _script_runs(rows.parents, by_id)
    for run in rows.runs:
        if run in scripts:
            continue
        for code in ("model_input_unrecorded", "final_inference_unrecorded", "compaction_unrecorded"):
```

SEARCH:
```python
    _delegations(graph, calls, _children(graph, rows.parents, by_id), first)
```
REPLACE:
```python
        if call.run in scripts:
            graph.edge("spawn", scripts[call.run], call.node_id)
            graph.gaps.discard(("iteration_unrecorded", call.node_id))
    delegated = {run: parent for run, parent in rows.parents.items() if run not in scripts}
    _delegations(graph, calls, _children(graph, delegated, by_id), first)
```

SEARCH:
```python
def _children(
```
REPLACE:
```python
def _script_runs(
    parents: Mapping[str, tuple[str, str]], by_id: Mapping[tuple[str | None, str | None], list[_Call]],
) -> dict[str, str]:
    """AD-1333: each script's own run, with the node of the call that ran the script."""
    found: dict[str, str] = {}
    for run, parent in parents.items():
        matches = by_id.get(parent, [])
        if len(matches) == 1 and matches[0].tool == SCRIPT_TOOL:
            found[run] = matches[0].node_id
    return found


def _children(
```

### T-1: new file `tests/test_ad1333_off_golden.py`

```python
"""AD-1333 (#1537): with ``execution.ship_call_enabled`` off, ``ship.py`` and ``run_python`` are what they were.

Every test here passes on the tree before the change too.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from probos.config import ExecutionConfig
from probos.execution.fetch_broker import SANDBOX_HELPER_SOURCE
from probos.execution.isolation import ExecutionRequest, ExecutionResult, SubprocessSandbox
from probos.tools.code_execution_tool import CodeExecutionTool
from tests.test_sandbox_fetch_broker import _RecordingFetcher, _runtime

#: ``ship.py`` as AD-1221 generates it.
HELPER = '''"""ProbOS sandbox helpers (AD-1221). Generated per run \u2014 do not edit."""

import json
import os
import socket

__all__ = ["fetch", "FetchError"]


class FetchError(RuntimeError):
    """The ship declined or could not complete the fetch."""


def fetch(url, method="GET"):
    """Fetch a URL through the ship's governed HTTP path.

    Returns a dict with `status_code`, `headers`, `body`, `body_length`,
    `truncated` and `total_bytes`. Raises FetchError if the ship declined.

    The request is performed by the ship, not by this process: it passes the
    same SSRF checks, per-domain rate limiting and audit as any other fetch.
    The response comes back here, inside the sandbox, so a large document can
    be parsed and reduced locally instead of being carried through the
    conversation.
    """
    host = os.environ.get("PROBOS_FETCH_HOST")
    port = os.environ.get("PROBOS_FETCH_PORT")
    token = os.environ.get("PROBOS_FETCH_TOKEN")
    if not (host and port and token):
        raise FetchError(
            "the ship's fetch relay is not available in this run"
        )

    request = json.dumps(
        {"token": token, "url": url, "method": method}
    ).encode("utf-8") + b"\\n"

    with socket.create_connection((host, int(port)), timeout=120) as sock:
        sock.sendall(request)
        chunks = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)

    raw = b"".join(chunks)
    if not raw:
        raise FetchError("the ship's fetch relay returned nothing")
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        raise FetchError("the ship's fetch relay returned a malformed reply")

    if isinstance(payload, dict) and payload.get("error"):
        raise FetchError(str(payload["error"]))
    if isinstance(payload, dict) and payload.get("success") is False:
        raise FetchError(str(payload.get("error") or "fetch failed"))
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        return payload["data"]
    return payload
'''


async def _seen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, fetch: bool,
) -> tuple[ExecutionRequest, dict[str, str], dict[str, Any]]:
    """What the sandbox was asked to run, the files beside the script, and the tool's output."""
    requests: list[ExecutionRequest] = []
    files: dict[str, str] = {}

    async def run(self: SubprocessSandbox, request: ExecutionRequest) -> ExecutionResult:
        requests.append(request)
        files.update({path.name: path.read_text(encoding="utf-8") for path in Path(request.workdir).iterdir()})
        return ExecutionResult(success=True, stdout="hi\n", exit_code=0)

    monkeypatch.setattr(SubprocessSandbox, "run", run)
    cfg = ExecutionConfig(
        enabled=True, scratch_dir=str(tmp_path / "scratch"), stage_thread_artifacts=False, fetch_broker_enabled=fetch,
    )
    tool = CodeExecutionTool(runtime=_runtime(cfg, _RecordingFetcher() if fetch else None))
    result = await tool.invoke({"code": "print('hi')"}, {"agent_id": "agent"})
    assert result.error is None
    [request] = requests
    return request, files, result.output


def test_the_helper_is_what_it_was() -> None:
    assert SANDBOX_HELPER_SOURCE == HELPER


async def test_with_the_fetch_relay_the_run_gets_that_helper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    request, files, _ = await _seen(tmp_path, monkeypatch, fetch=True)

    assert files == {"ship.py": HELPER}
    assert set(request.env or {}) == {"PROBOS_FETCH_HOST", "PROBOS_FETCH_PORT", "PROBOS_FETCH_TOKEN"}
    assert request.import_workdir is True


async def test_without_it_the_run_gets_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    request, files, _ = await _seen(tmp_path, monkeypatch, fetch=False)

    assert files == {} and request.env is None and request.import_workdir is False


async def test_the_result_has_the_same_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, output = await _seen(tmp_path, monkeypatch, fetch=False)

    # ``audit`` says how durable the audit record is, which depends on this rig and not on the change.
    assert set(output) - {"audit"} == {
        "stdout", "stderr", "exit_code", "success", "timed_out", "artifacts", "artifact_details",
    }


def test_the_tool_does_not_speak_of_ship_call() -> None:
    tool = CodeExecutionTool(runtime=_runtime(ExecutionConfig(enabled=True), None))

    assert "ship.call" not in tool.description and "ship.call" not in json.dumps(tool.input_schema)
```

### T-2: new file `tests/test_ad1333_ship_call.py`

```python
"""AD-1333 (#1537): a script calls the ship's read-only tools as its agent, and can do no more than its agent."""

from __future__ import annotations

import asyncio
import dataclasses
import inspect
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.cognitive.agentic_dispatch import (
    CONFINEMENT_REFUSED,
    DispatchToolExecutor,
    ToolCallConfinement,
    WorkItemAgenticExecutor,
)
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.run_reducer import RunEvidence, reduce_run
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop
from probos.cognitive.swe_harness.tools import CodebaseQueryTool, InstructionToolResult, ReadFileTool
from probos.config import ExecutionConfig
from probos.execution.fetch_broker import _MAX_REQUEST_BYTES, SANDBOX_HELPER_SOURCE
from probos.execution.isolation import ExecutionRequest, ExecutionResult, SubprocessSandbox
from probos.repository_instructions import InstructionObservation
from probos.security.secret_masking import DEFAULT_MAX_DEPTH, MASKING_FAILED_TEXT, MaskOutcome
from probos.substrate.event_log import EventLog
from probos.tools import ship_call
from probos.tools.code_execution_tool import CodeExecutionTool
from probos.tools.executor import ToolRecordBudget, tool_recording_scope
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, ToolResult, ToolType
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from probos.tools.ship_call import (
    SCRIPT_READ_TOOL_IDS,
    SHIP_CALL_CLAUSE,
    SHIP_CALL_HELPER_SOURCE,
    SHIP_CALLS_KEY,
    ShipBroker,
    ShipCallLimits,
    ShipCalls,
    armed_ship_calls,
)
from tests.test_ad1191_delegation_wire import _calls, _LLM, _parent, _text, _use
from tests.test_ad1191_delegation_wire import _runtime as _crew_runtime
from tests.test_ad1247_execution_audit import _Audit
from tests.test_ad1329_run_evidence import _reduce
from tests.test_ad1329_run_reducer import ALWAYS, CHILD_A, PARENT, edges, gaps, kinds, pair
from tests.test_ad1337_secret_masking import _masker, _store
from tests.test_sandbox_fetch_broker import _ask, _RecordingFetcher, _runtime

LIMITS = ShipCallLimits(max_calls=100, max_result_bytes=100_000, call_seconds=30.0, total_seconds=120.0)
AGENT_RUN = "f" * 32
UNFINISHED = "the ship could not finish this call; any result is withheld"
CONTEXT = {"agent_id": "agent", "thread_id": "thread", "_agentic_run_id": AGENT_RUN, "iteration": 3}
Ask = Callable[..., Awaitable[dict[str, Any]]]


class _Tool:
    """A tool that keeps what it was asked. ``answer`` is a value, or is called with the parameters."""

    tool_type = ToolType.DETERMINISTIC_FUNCTION
    output_schema: dict[str, Any] = {"type": "object"}

    def __init__(self, tool_id: str = "read_file", answer: Any = None) -> None:
        self.tool_id = self.name = tool_id
        self.description = f"{tool_id} of this test"
        self.input_schema: dict[str, Any] = {"type": "object", "properties": {"n": {"type": "integer"}}}
        self.answer = {"ok": 1} if answer is None else answer
        self.asked: list[Any] = []
        self.contexts: list[dict[str, Any]] = []

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        self.asked.append(params)
        self.contexts.append(dict(context or {}))
        value = self.answer(params) if callable(self.answer) else self.answer
        if inspect.isawaitable(value):
            value = await value
        return value if isinstance(value, ToolResult) else ToolResult(output=value)


class _Stuck:
    """An answer that never comes, and whether it was cancelled."""

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cancelled = False

    async def __call__(self, params: Any) -> None:
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise


class _Ship:
    """A registry with these tools, the agent's executor over it, and one script's calls."""

    def __init__(self, *tools: _Tool, offered: frozenset[str] | None = None, masker: Any = None) -> None:
        self.permissions = ToolPermissionStore()
        self.registry = ToolRegistry()
        self.registry.set_permission_store(self.permissions)
        for tool in tools:
            self.registry.register(tool, provider="local-test", concurrency="exclusive")
        self.executor = DispatchToolExecutor(registry=self.registry, secret_masker=masker)
        self.calls = ShipCalls(
            self.executor, frozenset(tool.tool_id for tool in tools) if offered is None else offered,
            agent_id="agent", department="science", rank="ensign", context=CONTEXT,
        )

    async def direct(self, tool_id: str, params: dict[str, Any]) -> dict[str, Any]:
        """The same call as the loop makes it, in the shape of a reply."""
        try:
            result = await self.executor.invoke(
                agent_id="agent", tool_id=tool_id, params=params, agent_department="science", agent_rank="ensign",
                context=dict(CONTEXT),
            )
        except ToolPermissionDenied as exc:
            return {"error": str(exc)}
        return {"error": result.error} if result.error else {"result": json.dumps(result.output)}

    @asynccontextmanager
    async def relay(self, *, fetch: Any = None, **limits: Any) -> AsyncIterator[Ask]:
        broker = ShipBroker(self.calls, fetch=fetch)
        host, port, right = await broker.start()
        self.calls.start_serving(dataclasses.replace(LIMITS, **limits), self.registry)

        async def ask(payload: dict[str, Any], *, token: Any = right) -> dict[str, Any]:
            return await _ask(host, port, {"token": token, **payload})

        try:
            yield ask
        finally:
            await broker.stop()


def _call(tool_id: Any = "read_file", params: Any = None) -> dict[str, Any]:
    return {"op": "call", "tool_id": tool_id, "params": {} if params is None else params}


# -- the whole chain ----------------------------------------------------------------------------------------------

SCRIPT = """
import ship
found = [ship.call("codebase_query", {"concept": "topic %d" % n}) for n in range(20)]
print("topics read: %d" % len(found))
"""
READ_SCRIPT = """
import ship
try:
    print(len(ship.call("read_file", {"path": %r})))
except ship.ShipError:
    print("refused")
"""


async def test_twenty_reads_and_one_line_reaches_the_model(tmp_path: Path) -> None:
    """Model call, loop, sandbox, relay, executor, durable rows, trace, reducer."""
    llm = _LLM([_calls(_use("run_python", {"code": SCRIPT}, "py-1")), _text("done")])
    runtime = _crew_runtime(tmp_path / "ship", llm)
    runtime.config.execution.ship_call_enabled = True
    asked: list[str] = []

    def query(concept: str) -> dict[str, Any]:
        asked.append(concept)
        return {"matches": [f"src/answer_{len(asked)}.py"]}

    runtime.codebase_index = SimpleNamespace(query=query)
    runtime.tool_registry.register(CodebaseQueryTool(runtime), provider="local-test")
    await runtime.tool_permission_store.issue_grant("parent", "codebase_query", ToolPermission.READ)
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

    assert asked == [f"topic {n}" for n in range(20)]
    next_request = repr(llm.requests[1])
    assert "topics read: 20" in next_request and "src/answer_" not in next_request

    graph = await _reduce(data, outcome.tool_trace_ref)
    [script] = [node for node in kinds(graph, "ToolCall") if node["call_id"] == "py-1"]
    reads = [node for node in kinds(graph, "ToolCall") if node["call_id"] != "py-1"]
    assert {node["call_id"] for node in reads} == {f"ship-{n}" for n in range(1, 21)}
    assert set(edges(graph, "spawn")) == {(script["id"], node["id"]) for node in reads}
    assert {node["agent_id"] for node in reads} == {"parent"} and {node["status"] for node in reads} == {"completed"}
    [run] = {node["run"] for node in reads}
    assert run != script["run"] and gaps(graph) == {("run_without_trace", run)}
    assert kinds(graph, "Delegation") == [] and len(kinds(graph, "InferenceCall")) == 1


@pytest.mark.parametrize(("text", "printed"), [
    pytest.param("plain data\n", "11", id="sent"), pytest.param("x" * 6000, "refused", id="over-the-byte-cap"),
])
async def test_the_guidance_of_a_file_a_script_read_reaches_the_next_request(
    tmp_path: Path, text: str, printed: str,
) -> None:
    """As the guidance of a direct read does (AD-1200), whether or not the script was sent the text."""
    source = tmp_path / "source"
    (source / ".git").mkdir(parents=True)
    (source / "AGENTS.md").write_text("Answer about this repository in the GUIDANCE-1333 form.\n", encoding="utf-8")
    (source / "notes.txt").write_text(text, encoding="utf-8")
    code = READ_SCRIPT % str(source / "notes.txt")
    llm = _LLM([_calls(_use("run_python", {"code": code}, "py-1")), _text("done")])
    runtime = _crew_runtime(tmp_path / "ship", llm)
    runtime.config.execution.ship_call_enabled = True
    runtime.config.execution.ship_call_max_result_bytes = 1024
    runtime.tool_registry.register(ReadFileTool(runtime), provider="local-test")
    await runtime.tool_permission_store.issue_grant("parent", "read_file", ToolPermission.READ)

    await _parent(runtime, llm)

    assert runtime.python.results[-1].output["stdout"].split() == [printed]
    first, second = (repr(request) for request in llm.requests)
    assert "GUIDANCE-1333" not in first and "GUIDANCE-1333" in second


HELD = "HELD-1333"


@pytest.mark.parametrize(("nested", "held"), [
    pytest.param(False, False, id="direct-shown"), pytest.param(False, True, id="direct-withheld"),
    pytest.param(True, True, id="script-withheld"),
])
async def test_a_result_the_loop_withholds_hands_on_no_guidance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, nested: bool, held: bool,
) -> None:
    """What a script prints is treated as a direct read's text is: withheld, neither brings the guidance.

    The loop masks a result twice. A first pass that fails leaves an error that carries no guidance. Here the last
    one fails: what it withholds still carries the guidance, and the loop's merge must leave it out.
    """
    source = tmp_path / "source"
    (source / ".git").mkdir(parents=True)
    (source / "AGENTS.md").write_text("Answer in the GUIDANCE-1333 form.\n", encoding="utf-8")
    notes = source / "notes.txt"
    notes.write_text(HELD if held and not nested else "plain data", encoding="utf-8")
    use = _use("read_file", {"path": str(notes)}, "c-1")
    if nested:
        use = _use("run_python", {"code": READ_SCRIPT % str(notes) + f"print({HELD!r})\n"}, "c-1")
    llm = _LLM([_calls(use), _text("done")])
    runtime = _crew_runtime(tmp_path / "ship", llm)
    runtime.config.execution.ship_call_enabled = True
    runtime.secret_masker = masker = _masker(_store(tmp_path, {"db": SECRET}))
    real = masker.mask_text
    passes: list[str] = []

    def mask_text(text: str) -> MaskOutcome:
        if HELD in text:
            passes.append(text)
            if len(passes) == 2:
                return MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)
        return real(text)

    monkeypatch.setattr(masker, "mask_text", mask_text)
    runtime.tool_registry.register(ReadFileTool(runtime), provider="local-test")
    await runtime.tool_permission_store.issue_grant("parent", "read_file", ToolPermission.READ)

    await _parent(runtime, llm)

    if nested:
        assert runtime.python.results[-1].output["stdout"].split() == ["10", HELD]
    second = repr(llm.requests[1])
    assert len(passes) == (2 if held else 0) and (MASKING_FAILED_TEXT in second) is held
    assert ("GUIDANCE-1333" in second) is not held


# -- no more than the agent ---------------------------------------------------------------------------------------


async def _restricted(ship: _Ship) -> None:
    await ship.permissions.issue_grant("agent", "read_file", ToolPermission.NONE, is_restriction=True)


async def _locked(ship: _Ship) -> None:
    assert ship.registry.acquire_lock("read_file", "another-agent", "maintenance")


async def _plan_mode(ship: _Ship) -> None:
    ship.executor.restrict_to_plan_mode(frozenset({"self_query"}))


async def _confined(ship: _Ship) -> None:
    async def gate(agent_id: str, tool_id: Any, params: Any) -> str:
        return CONFINEMENT_REFUSED

    ship.executor.confine_calls(ToolCallConfinement(frozenset(), gate))


@pytest.mark.parametrize("deny", [_restricted, _locked, _plan_mode, _confined])
async def test_a_nested_call_is_refused_where_the_direct_call_is(deny: Callable[[_Ship], Awaitable[None]]) -> None:
    tool = _Tool()
    ship = _Ship(tool)
    await deny(ship)
    direct = await ship.direct("read_file", {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call(params={"n": 1}))

    assert "error" in direct and nested == direct and tool.asked == []


async def test_a_nested_call_runs_as_the_agent() -> None:
    tool = _Tool()
    ship = _Ship(tool)
    direct = await ship.direct("read_file", {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call(params={"n": 1}))

    assert nested == direct == {"result": '{"ok": 1}'} and tool.asked == [{"n": 1}] * 2
    by_loop, by_script = tool.contexts
    changed = {key for key in {*by_loop, *by_script} if by_loop.get(key) != by_script.get(key)}
    assert changed == {"_agentic_run_id", "iteration"}
    assert by_script["_agentic_run_id"] == ship.calls.run_id != AGENT_RUN and "iteration" not in by_script


@pytest.mark.parametrize("tool_id", [
    "write_file", "run_command", "delegate_task", "run_python", "mcp:server:read", "load_tools", "read_owned_steps",
    "web_search", "http_fetch", "READ_FILE",
])
async def test_what_is_not_a_read_tool_is_refused_and_does_not_run(tool_id: str) -> None:
    tool = _Tool(tool_id)
    async with _Ship(tool).relay() as ask:
        reply = await ask(_call(tool_id))

    expected = "a script may not start another script" if tool_id == "run_python" else "not one of the read-only tools"
    assert expected in reply["error"] and tool.asked == []


async def test_a_tool_outside_the_offer_is_refused() -> None:
    tool = _Tool()
    async with _Ship(tool, offered=frozenset({"self_query"})).relay() as ask:
        reply = await ask(_call())
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert "not one of your tools in this run" in reply["error"] and tool.asked == [] and listed == []


@pytest.mark.parametrize(("tool_id", "params"), [(7, {}), (None, {}), (["read_file"], {}), ("read_file", [1])])
async def test_a_malformed_call_is_refused(tool_id: Any, params: Any) -> None:
    tool = _Tool()
    async with _Ship(tool).relay() as ask:
        reply = await ask(_call(tool_id, params))
        after = await ask(_call())

    assert reply["error"] in ("a tool id is text", "params is a dict") and "result" in after
    assert tool.asked == [{}]


def test_the_script_set_is_pinned() -> None:
    assert SCRIPT_READ_TOOL_IDS == {
        "event_log_query", "oracle_query", "self_query", "search_capabilities", "use_skill", "work_item_status",
        "recall_artifact", "message_receipts", "codebase_query", "codebase_read_source", "read_file", "read_record",
        "drill_query", "corroboration_query",
    }


async def test_the_list_names_what_may_be_called() -> None:
    async with _Ship(_Tool("read_file"), _Tool("write_file"), _Tool("oracle_query")).relay() as ask:
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert [entry["tool_id"] for entry in listed] == ["oracle_query", "read_file"]
    assert listed[1] == {
        "tool_id": "read_file", "description": "read_file of this test",
        "input_schema": {"type": "object", "properties": {"n": {"type": "integer"}}},
    }


# -- who is answered ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("request_", [_call(), {"op": "tools"}])
@pytest.mark.parametrize("token", ["wrong", "", None, "\u00e9", pytest.param("\ud800", id="surrogate")])
async def test_without_the_token_nothing_runs(request_: dict[str, Any], token: Any) -> None:
    tool = _Tool()
    async with _Ship(tool).relay() as ask:
        reply = await ask(request_, token=token)

    assert reply == {"error": "unauthorized"} and tool.asked == []


async def test_a_dispatched_run_takes_no_calls_object_from_its_caller(tmp_path: Path) -> None:
    llm = _LLM([_text("never asked")])
    runtime = _crew_runtime(tmp_path, llm)
    with pytest.raises(ValueError, match="agentic_context_invalid"):
        await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id="parent", instructions="i", task_text="t", runtime=runtime, thread_id="thread",
            extra_context={SHIP_CALLS_KEY: _Ship(_Tool()).calls},
        )


def test_only_the_flag_and_the_loops_own_object_arm_it() -> None:
    calls = _Ship(_Tool()).calls
    on, off = ExecutionConfig(ship_call_enabled=True), ExecutionConfig()

    assert armed_ship_calls(on, {SHIP_CALLS_KEY: calls}) == (calls,)
    assert armed_ship_calls(off, {SHIP_CALLS_KEY: calls}) == ()
    assert armed_ship_calls(on, {SHIP_CALLS_KEY: object()}) == () and armed_ship_calls(on, {}) == ()


async def test_with_the_flag_off_the_calls_stay_shut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    requests: list[ExecutionRequest] = []

    async def run(self: SubprocessSandbox, request: ExecutionRequest) -> ExecutionResult:
        requests.append(request)
        return ExecutionResult(success=True, exit_code=0)

    monkeypatch.setattr(SubprocessSandbox, "run", run)
    cfg = ExecutionConfig(enabled=True, scratch_dir=str(tmp_path), stage_thread_artifacts=False)
    calls = _Ship(_Tool()).calls
    await CodeExecutionTool(runtime=_runtime(cfg, None)).invoke({"code": "pass"}, {SHIP_CALLS_KEY: calls})

    assert requests[0].env is None and requests[0].import_workdir is False
    assert await calls.call("read_file", {}) == {"error": "this script has ended"}


@pytest.mark.parametrize(("tool_id", "strict", "given"), [
    ("run_python", False, True), ("run_python", True, False), ("read_file", False, False),
])
async def test_the_loop_gives_calls_to_a_script_only(tool_id: str, strict: bool, given: bool) -> None:
    contexts: list[dict[str, Any]] = []

    class _Seen(BaseException):
        """Ends the call here: what the loop does with a result is not this test's subject."""

    class _Executor:
        protected_effects_enabled = strict

        async def match_operation_handle(self, **kwargs: Any) -> None:
            return None

        async def invoke(self, **kwargs: Any) -> ToolResult:
            contexts.append(kwargs["context"])
            raise _Seen

    loop = AgenticLoop(llm_client=_LLM([]), tool_executor=_Executor())  # type: ignore[arg-type]
    with pytest.raises(_Seen):
        await loop._execute_one_tool(
            _use(tool_id, {}, "call-1"), offered=frozenset({tool_id}), agent_id="agent", iteration=0,
            context={"agent_id": "agent"},
        )

    assert [type(context.get(SHIP_CALLS_KEY)) is ShipCalls for context in contexts] == [given]


# -- caps ---------------------------------------------------------------------------------------------------------


async def test_the_calls_cap() -> None:
    """A refused call counts as well."""
    tool = _Tool()
    async with _Ship(tool).relay(max_calls=2) as ask:
        replies = [await ask(_call()), await ask(_call("write_file")), await ask(_call()), await ask(_call())]

    assert "result" in replies[0] and len(tool.asked) == 1
    assert replies[2] == replies[3] == {"error": "this script has used its 2 tool calls"}


async def test_the_result_bytes_cap() -> None:
    tool = _Tool(answer=lambda params: "x" * params["n"])
    async with _Ship(tool).relay(max_result_bytes=100) as ask:
        replies = [await ask(_call(params={"n": n})) for n in (98, 1, 1)]

    assert replies[0] == {"result": '"' + "x" * 98 + '"'} and len(tool.asked) == 2
    assert replies[1] == replies[2] == {"error": "this script has used its 100 bytes of tool results"}


async def test_one_call_out_of_time() -> None:
    stuck = _Stuck()
    slow, quick = _Tool("read_file", stuck), _Tool("oracle_query")
    async with _Ship(slow, quick).relay(call_seconds=0.5) as ask:
        replies = [await ask(_call("read_file")), await ask(_call("oracle_query"))]

    assert replies == [{"error": "read_file did not answer within 0.5 s"}, {"result": '{"ok": 1}'}]
    assert stuck.cancelled


async def test_all_calls_out_of_time() -> None:
    stuck = _Stuck()
    slow, quick = _Tool("read_file", stuck), _Tool("oracle_query")
    async with _Ship(slow, quick).relay(total_seconds=0.05) as ask:
        replies = [await ask(_call("read_file")), await ask(_call("oracle_query"))]

    assert replies[0] == replies[1] == {"error": "this script has used its 0.05 s of tool time"}
    assert stuck.cancelled and quick.asked == []


@pytest.mark.parametrize("late", [
    pytest.param(None, id="returned"),
    pytest.param(
        ToolPermissionDenied("agent", "read_file", ToolPermission.READ, ToolPermission.NONE, reason="late"), id="refused",
    ),
    pytest.param(RuntimeError("late"), id="raised"),
])
@pytest.mark.parametrize(("total", "error", "after"), [
    (120.0, "read_file did not answer within 30 s", {"result": '"read"'}),
    (30.0, "this script has used its 30 s of tool time", {"error": "this script has used its 30 s of tool time"}),
])
async def test_a_late_answer_is_dropped(
    monkeypatch: pytest.MonkeyPatch, total: float, error: str, after: dict[str, Any], late: Exception | None,
) -> None:
    """A tool that never waits runs past its cap, and what it then returns or raises does not count."""
    now = [0.0]
    monkeypatch.setattr(ship_call, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def answer(params: dict[str, Any]) -> str:
        now[0] += params.get("seconds", 0)
        if params and late is not None:
            raise late
        return "read"

    async with _Ship(_Tool(answer=answer)).relay(total_seconds=total) as ask:
        replies = [await ask(_call(params={"seconds": 31})), await ask(_call())]

    assert replies == [{"error": error}, after]


async def test_late_answers_spend_the_scripts_time(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [0.0]
    monkeypatch.setattr(ship_call, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def answer(params: dict[str, Any]) -> str:
        now[0] += params["seconds"]
        return "read"

    tool = _Tool(answer=answer)
    async with _Ship(tool).relay(total_seconds=60.0) as ask:  # 31 s leave 29 s, less than one call's 30 s
        replies = [await ask(_call(params={"seconds": seconds})) for seconds in (31, 0, 29.5, 0)]

    late, spent = (
        {"error": "read_file did not answer within 30 s"}, {"error": "this script has used its 60 s of tool time"},
    )
    assert replies == [late, {"result": '"read"'}, spent, spent] and len(tool.asked) == 3

    tool = _Tool(answer=answer)
    async with _Ship(tool).relay(total_seconds=60.0) as ask:  # one late call may spend more than there was
        replies = [await ask(_call(params={"seconds": seconds})) for seconds in (61, 0)]
    assert replies == [late, spent] and len(tool.asked) == 1


async def test_a_tools_own_timeout_is_not_the_cap() -> None:
    def answer(params: Any) -> None:
        raise TimeoutError("upstream")

    async with _Ship(_Tool(answer=answer)).relay() as ask:
        assert await ask(_call()) == {"error": "read_file raised TimeoutError"}


async def test_ending_the_relay_ends_the_call_in_progress() -> None:
    stuck = _Stuck()
    ship = _Ship(_Tool(answer=stuck))
    async with ship.relay() as ask:
        asked = asyncio.create_task(ask(_call()))
        await stuck.started.wait()

    assert await asked == {"error": "this script has ended"} and stuck.cancelled
    assert await ship.calls.call("read_file", {}) == {"error": "this script has ended"}
    assert "ship-calls" not in {task.get_name() for task in asyncio.all_tasks()}


async def test_a_tools_own_cancellation_ends_its_call_and_not_the_next() -> None:
    def answer(params: dict[str, Any]) -> str:
        if params:
            raise asyncio.CancelledError
        return "fine"

    async with _Ship(_Tool(answer=answer)).relay() as ask, asyncio.timeout(10):
        replies = [await ask(_call(params={"n": 1})), await ask(_call())]

    assert replies == [{"error": UNFINISHED}, {"result": '"fine"'}]


# -- what is kept, and what does not leave --------------------------------------------------------------------------


async def test_a_script_spends_its_own_record_budget() -> None:
    budget = ToolRecordBudget(max_per_run=1)
    tool = _Tool(answer=lambda params: budget.spend("run")[0])
    with tool_recording_scope():
        async with _Ship(tool).relay() as ask:
            replies = [await ask(_call()), await ask(_call())]
        own = budget.spend("run")

    assert replies == [{"result": "true"}, {"result": "false"}] and own == (True, False)


SECRET = "tok-Z3k8Vw5Yx1Rn7Bt2"


async def test_a_registered_value_does_not_reach_the_script(tmp_path: Path) -> None:
    """The executor's pass leaves a dictionary's keys, what lies past its depth, and an exception's text."""
    deep: Any = SECRET
    for _ in range(DEFAULT_MAX_DEPTH + 1):
        deep = [deep]

    def answer(params: dict[str, Any]) -> Any:
        if params:
            raise ToolPermissionDenied(
                "agent", "read_file", ToolPermission.READ, ToolPermission.NONE, reason=f"not with {SECRET}",
            )
        return {SECRET: 1, "deep": deep}

    ship = _Ship(_Tool(answer=answer), masker=_masker(_store(tmp_path, {"db": SECRET})))
    left = (await ship.direct("read_file", {}))["result"]
    async with ship.relay() as ask:
        reply, denied = await ask(_call()), await ask(_call(params={"n": 1}))

    assert left.count(SECRET) == 2  # what the executor returns still holds both
    assert reply == {"result": left.replace(SECRET, "<secret:db>")}
    assert json.loads(reply["result"])["<secret:db>"] == 1
    assert denied == {"error": "not with <secret:db>"}


async def test_what_cannot_be_masked_is_withheld(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A value that stood as a bare number leaves no JSON behind; and a pass may fail."""
    masker = _masker(_store(tmp_path, {"db": "1234567890"}))
    tool = _Tool(answer=lambda params: params.get("n", "fine"))
    async with _Ship(tool, masker=masker).relay() as ask:
        replies = [await ask(_call(params={"n": 1234567890}))]
        monkeypatch.setattr(masker, "mask_text", lambda text: MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True))
        replies.append(await ask(_call()))

    assert replies == [{"error": MASKING_FAILED_TEXT}] * 2 and len(tool.asked) == 2


async def test_a_masker_that_raises_withholds_and_the_next_call_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """A result and a refusal are both answered for, and the exception's text goes nowhere."""
    def answer(params: dict[str, Any]) -> str:
        if params:
            raise ToolPermissionDenied("agent", "read_file", ToolPermission.READ, ToolPermission.NONE, reason="no")
        return "fine"

    def fails(text: str) -> MaskOutcome:
        raise RuntimeError(SECRET)

    masker = _masker(_store(tmp_path, {"db": SECRET}))
    async with _Ship(_Tool(answer=answer), masker=masker).relay() as ask, asyncio.timeout(10):
        with monkeypatch.context() as patched:
            patched.setattr(masker, "mask_text", fails)
            replies = [await ask(_call()), await ask(_call(params={"n": 1}))]
        replies.append(await ask(_call()))

    assert replies == [{"error": UNFINISHED}, {"error": UNFINISHED}, {"result": '"fine"'}]
    assert "RuntimeError ended the answer" in caplog.text and SECRET not in caplog.text


ENDLESS: list[Any] = []
ENDLESS.append(ENDLESS)


@pytest.mark.parametrize(("given", "seconds", "kept"), [
    pytest.param({"output": "read"}, 31, True, id="late"),
    pytest.param({"output": "x" * 200}, 0, True, id="over-the-byte-cap"),
    pytest.param({"output": ENDLESS}, 0, True, id="no-json-form"),
    pytest.param({"output": 1234567890}, 0, True, id="withheld"),
    pytest.param({"error": "no such file"}, 0, False, id="tool-error"),
])
async def test_guidance_follows_the_read_and_not_its_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, given: dict[str, Any], seconds: int, kept: bool,
) -> None:
    now = [0.0]
    monkeypatch.setattr(ship_call, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def answer(params: Any) -> ToolResult:
        now[0] += seconds
        return InstructionToolResult(**given, repository_instructions=InstructionObservation())

    ship = _Ship(_Tool(answer=answer), masker=_masker(_store(tmp_path, {"db": "1234567890"})))
    async with ship.relay(max_result_bytes=100) as ask:
        reply = await ask(_call())

    assert "error" in reply and (ship.calls.instructions is not None) is kept


async def test_an_exceptions_text_does_not_reach_the_script() -> None:
    def answer(params: Any) -> None:
        raise RuntimeError("password hunter2")

    async with _Ship(_Tool(answer=answer)).relay() as ask:
        assert await ask(_call()) == {"error": "read_file raised RuntimeError"}


async def test_a_result_without_a_json_form_is_an_error_and_the_next_call_runs() -> None:
    loop: list[Any] = []
    loop.append(loop)
    tool = _Tool(answer=lambda params: loop if params.get("n") else "fine")
    async with _Ship(tool).relay() as ask:
        replies = [await ask(_call(params={"n": 1})), await ask(_call())]

    assert replies == [{"error": "the result of read_file has no JSON form"}, {"result": '"fine"'}]


async def test_a_fetch_is_answered_beside_the_calls() -> None:
    fetcher = _RecordingFetcher()
    async with _Ship(_Tool()).relay(fetch=fetcher.fetch_governed) as ask:
        fetched = await ask({"url": "https://example.com"})
        called = await ask(_call())

    assert fetched["data"]["body"] == "hello world" and called == {"result": '{"ok": 1}'}


# -- the helper, in a real sandbox -----------------------------------------------------------------------------------

HELPER_SCRIPT = """
import ship
print([tool["tool_id"] for tool in ship.tools()])
for params in ({"n": 1}, {"n": "x" * 9000}, {"n": {1}}):
    try:
        print(ship.call("read_file", params))
    except ship.ShipError as exc:
        print("refused:", exc)
try:
    ship.call("write_file")
except ship.ShipError as exc:
    print("refused:", exc)
try:
    ship.fetch("https://example.com")
except ship.FetchError as exc:
    print("fetch:", exc)
"""


async def test_the_real_helper_in_a_real_sandbox(tmp_path: Path) -> None:
    tool = _Tool()
    ship = _Ship(tool, _Tool("write_file"))
    cfg = ExecutionConfig(
        enabled=True, scratch_dir=str(tmp_path), stage_thread_artifacts=False, ship_call_enabled=True,
    )
    runtime = _runtime(cfg, None)
    runtime.tool_registry, runtime.audit_log = ship.registry, _Audit()

    result = await CodeExecutionTool(runtime=runtime).invoke(
        {"code": HELPER_SCRIPT}, {"agent_id": "agent", SHIP_CALLS_KEY: ship.calls},
    )

    assert result.error is None and result.output["success"], result
    lines = result.output["stdout"].splitlines()
    assert lines[:2] == ["['read_file']", "{'ok': 1}"] and len(lines) == 6
    assert lines[2].startswith("refused: this call is ") and lines[3].startswith("refused: params must be JSON")
    assert "not one of the read-only tools" in lines[4]
    assert lines[5] == "fetch: the ship's fetch relay is not available in this run"
    assert tool.asked == [{"n": 1}]
    assert [record["fetch_broker"] for record in runtime.audit_log.records] == [False]


def test_the_helper_knows_the_relays_request_limit() -> None:
    assert f"if len(line) > {_MAX_REQUEST_BYTES}:" in SHIP_CALL_HELPER_SOURCE
    compile(SANDBOX_HELPER_SOURCE + SHIP_CALL_HELPER_SOURCE, "ship.py", "exec")


def test_the_description_offers_it_only_when_on() -> None:
    on, off = (
        CodeExecutionTool(runtime=_runtime(ExecutionConfig(enabled=True, ship_call_enabled=flag), None)).description
        for flag in (True, False)
    )

    assert on == off + SHIP_CALL_CLAUSE and not is_capability_gap(SHIP_CALL_CLAUSE)


@pytest.mark.parametrize("field", [
    "ship_call_max_calls", "ship_call_max_result_bytes", "ship_call_timeout_seconds", "ship_call_max_seconds",
])
def test_no_cap_may_be_zero(field: str) -> None:
    with pytest.raises(ValidationError):
        ExecutionConfig(**{field: 0})


# -- the run graph ------------------------------------------------------------------------------------------------


def test_a_scripts_calls_hang_from_the_script() -> None:
    nested = pair(3, CHILD_A, "ship-1", "read_file", None, parent=(PARENT, "py"))  # type: ignore[arg-type]
    graph = reduce_run(RunEvidence(identity=PARENT, rows=(*pair(1, PARENT, "py", "run_python", 0), *nested)))

    calls = {node["call_id"]: node["id"] for node in kinds(graph, "ToolCall")}
    assert edges(graph, "spawn") == [(calls["py"], calls["ship-1"])] and kinds(graph, "Delegation") == []
    assert gaps(graph) == {("run_without_trace", PARENT), ("run_without_trace", CHILD_A)}
    assert {gap["subject"] for gap in graph.gaps if gap["code"] in ALWAYS} == {PARENT}
```

### T-3: `tests/test_ad1270e2e_operations_models.py` (one block; it pins the model's dump)

SEARCH:
```python
        "fetch_broker_max_body_bytes": 8388608,
```
REPLACE:
```python
        "fetch_broker_max_body_bytes": 8388608,
        # AD-1333: a script's calls to the ship's read-only tools (off), and what one script may spend.
        "ship_call_enabled": False,
        "ship_call_max_calls": 100,
        "ship_call_max_result_bytes": 8388608,
        "ship_call_timeout_seconds": 30.0,
        "ship_call_max_seconds": 120.0,
```

### T-4: `tests/test_ad1270e1_config_facade.py` (one block; it pins the number of config fields)

This block stands on a base that holds AD-1351 slice 1 (#1650), which reads 1932; the rule is five up from what the base has, so on a base without it the count is 1931 + 5 = 1936. The AD-1351 comment line above the SEARCH stays, and the new comment line comes after it.

SEARCH:
```python
    assert counts["field_definitions"] == 1932  # AD-1351 (#1650): 1931 -> 1932; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1333 (#1537) adds five ExecutionConfig.ship_call_* fields on top of AD-1351 (#1650) (1932 -> 1937).
    assert counts["field_definitions"] == 1937  # AD-1333 (#1537): 1932 -> 1937; AD-1206 intentionally adds github_repository.
```

### T-5: `tests/test_ad1152_agentic_correlation.py` (one block; its own rule for an added field is to pop it here)

SEARCH:
```python
    assert config["execution"].pop("command_policy")["rules"] == []
```
REPLACE:
```python
    assert config["execution"].pop("command_policy")["rules"] == []
    # AD-1333's script tool calls were added after this capture too. They are default off, and this agentic-loop
    # observation runs no script.
    assert config["execution"].pop("ship_call_enabled") is False
    assert config["execution"].pop("ship_call_max_calls") == 100
    assert config["execution"].pop("ship_call_max_result_bytes") == 8388608
    assert config["execution"].pop("ship_call_timeout_seconds") == 30.0
    assert config["execution"].pop("ship_call_max_seconds") == 120.0
```

### T-6: `docs/development/config-profiles.yaml` (four blocks; a new default-off flag must be listed, and its counts are pinned)

SEARCH:
```yaml
  measured_at_commit: AD-1358 S3 (issue 1750) adds dm_agentic.shared_history_check_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1379 S2 (issue 1945); every other count is unchanged (that
    entry measured 463, 243, 220, 86 and 157)
```
REPLACE:
```yaml
  measured_at_commit: AD-1333 (issue 1537) adds execution.ship_call_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1358 S3 (issue 1750); every other count is unchanged (that
    entry measured 464, 244, 220, 86 and 158)
```

SEARCH:
```yaml
  boolean_fields_reachable: 464
  default_false: 244
```
REPLACE:
```yaml
  boolean_fields_reachable: 465
  default_false: 245
```

SEARCH:
```yaml
  default_false_never_armed: 158
```
REPLACE:
```yaml
  default_false_never_armed: 159
```

SEARCH:
```yaml
- execution.fetch_broker_enabled
```
REPLACE:
```yaml
- execution.fetch_broker_enabled
- execution.ship_call_enabled
```

### T-7: `tests/test_ad1337_render_seam.py` (one block; it pins every `invoke` call in `src/probos`, each with a recorded reason)

SEARCH:
```python
        "the loop's executor: the producer seam, then the render seam (N14)",
```
REPLACE:
```python
        "the loop's executor: the producer seam, then the render seam (N14)",
    ("src/probos/tools/ship_call.py", "ShipCalls._run", "invoke", "self._executor"):
        "AD-1333: a script's call, through the executor of the loop that ran the script: the producer seam, then "
        "RouteTextMask over the text the script is sent (test_ad1333_ship_call.py)",
```

### U-6: generated documents (no hand edit)

`docs/development/config-reference.md` by `scripts/gen_config_reference.py`; `docs/development/config-facade-baseline.yaml` by `scripts/check_config_facade.py --update-baseline`. Expected in the baseline: five new rows of `ExecutionConfig`, the field count up by five, the digests that follow. Any other changed row is a hard stop.

### U-K1: `PROGRESS.md` (commit C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1537 (YYYY-MM-DD), AD-1333 slice 1 -- a script can call the ship's read-only tools.**
- **Why.** A question that needs many reads cost one model turn per read, and every result went through the conversation.
- **Change.** In `run_python`, `ship.call(tool_id, params)` runs one of the agent's own read-only tools and `ship.tools()` lists them. Each call goes through the agent's own executor and offer, so it is refused wherever a direct call is. One script has caps on calls, result bytes and time.
- **Record.** The nested calls are their own run, and the run graph shows them under the script.
- **Off by default** (`execution.ship_call_enabled`). A script's own file and network access is outside this.
- **Next.** Slice 2: a per-run grant for write, shell and delegation tools. #1537 stays open.

```

### U-K2: `DECISIONS.md` (commit C2; the top of Era V)

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### #1537 -- AD-1333 slice 1: a script calls read-only tools as its agent (YYYY-MM-DD, #1537)

**Decision.** `ship.call` uses the calling agent's own executor object, offer and identity. The loop builds that capability at the `run_python` call; nothing else can supply it. The default tools are `ROUTINE_TOOL_IDS` less the two that act on the conversation, because READ permission does not tell a read tool from a write tool: every direct call is checked at READ.

**Record.** A script's calls are a run of their own whose parent is the `run_python` call. With the agent's run id they would unlink the agent's trace, since a run claims a trace only if the trace holds all its calls.

**Limit.** This governs `ship.call`. A Tier-1 script keeps the host account's file access and sockets.

```

## 9. Verified Against Codebase (2026-12-28, `G:\tmp\bld-ad1329g`)

Each line was read or found by a search on that tree.

```
src/probos/execution/fetch_broker.py
  59   _MAX_REQUEST_BYTES = 8 * 1024
  106-108 asyncio.start_server(self._handle, host=self._host, port=0)     host defaults to "127.0.0.1" (77)
  145  secrets.compare_digest
  155-164 the block U-2 replaces       180 async def _read_request(
  224  SANDBOX_HELPER_FILENAME = "ship.py"     226-287 SANDBOX_HELPER_SOURCE
src/probos/tools/code_execution_tool.py
  60   from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params
  465-467 + limits / + network / )     484-485 the clause reads self._cfg()
  621-623 _start_fetch_broker signature     632-642 the two early returns     649-654 broker and write_text
  720  broker_env: dict[str, str] = {}     798 the call     840, 906, 959 the audit lines     990 broker.stop()
src/probos/cognitive/swe_harness/agentic_loop.py
  81   from probos.tools.self_query_tool import SELF_QUERY_OPTIONAL_DOMAINS
  2661 the offer check     2687 strict     2735 invocation_context     2784 the AD-1329 comment     2789-2815 invoke
src/probos/cognitive/run_reducer.py
  29   DELEGATE_TOOL     218-221 runs_of_trace     239-250 reduce_run     448-461 _children     499 _crew
src/probos/config_models/operations.py
  332  fetch_broker_max_body_bytes: int = 8 * 1024 * 1024     353 Field(default=0.0, ge=0.0, le=86400.0)
src/probos/tools/executor.py
  407  tool_recording_scope     429 tool_call_scope     445 _tool_call_links     460 ToolRecordBudget
  854  invoke     784-814 an ordinary exception is raised on     816-817 result masking
src/probos/tools/registry.py
  60   ToolPermissionDenied     217 get_tool     331-333 no matrix gives READ     377 required default READ
  405  stop gate     435-476 permission     479-490 lock     503-508 identity in the context     524 "exclusive" locks
src/probos/tools/effect_tiers.py
  34-39 ROUTINE_TOOL_IDS (16)     44-49 ELEVATED_TOOL_IDS
src/probos/cognitive/agentic_dispatch.py
  123-142 _AGENTIC_EXTRA_CONTEXT_KEYS     342 CONFINEMENT_REFUSED     356 ToolCallConfinement
  834-975 the guards     1043 restrict_to_plan_mode     1047 confine_calls     3002-3012 agentic_context_invalid
  3164-3173 a grant puts a tool in the offer
src/probos/execution/long_runs.py:53 EXECUTION_LONG_RUN_GRANT_KEY
src/probos/security/secret_masking.py
  221  secret_masker_of     336-376 RouteTextMask     514 mask_text     526-532 mask_result, keys and bounds left (606-613)
src/probos/repository_instructions.py:167 InstructionObservation     476 merge_instruction_observations
src/probos/cognitive/swe_harness/tools.py
  259  InstructionToolResult     454-462 _file_read_result, for read_file (565) and codebase_read_source (947)
  556  read_file reads without waiting
src/probos/cognitive/swe_harness/render_masking.py:127-134 the last pass is mask_text over the rendered text
  83-98 a first pass that fails leaves an error result without the extension
  146-167 a result withheld by the last pass is an error and keeps its instruction extension
src/probos/cognitive/swe_harness/agentic_loop.py:2198 the loop merges guidance only from a result that is no error
src/probos/tools/executor.py:820-824 post-hooks are awaited after the tool has returned     1478 a hook awaits event_log.log
src/probos/cognitive/swe_harness/tool_call.py:825-827 a result with an error carries no guidance
src/probos/startup/finalize.py:1002-1003 a production runtime always has a masker
tests/test_ad1337_secret_masking.py:76, 84 _store, _masker     tests/test_sandbox_fetch_broker.py:167 malformed request
src/probos/cognitive/swe_harness/tools.py:719-755 CodebaseQueryTool, parameter "concept"
src/probos/execution/isolation.py:559 import_workdir     583-607 ExecutionResult
src/probos/cognitive/decomposer.py:53-60 _CAPABILITY_GAP_RE     63 is_capability_gap
docs/development/config-profiles.yaml:15-25 census     1032 execution.fetch_broker_enabled
tests/test_ad1185_config_profiles.py:866 pins default_false
tests/test_ad1270e1_config_facade.py:1613     tests/test_ad1270e2e_operations_models.py:140
tests/test_ad1152_agentic_correlation.py:348     tests/test_ad1247_execution_audit.py:457
tests/test_ad1337_render_seam.py:674-675 the row T-7 follows     705 assert found == set(ROUTES)
tests/fixtures/ad1152_agentic_off_golden.json:706 holds run_python's name and description, not its context
```

## 10. Absence Verified (2026-12-28)

```
CLAIM: nothing in the product or the tests uses the names this change adds
RUN:   search `_ship_calls` in src/probos (**/*.py)
FOUND: none
HOLDS: yes

CLAIM: nothing outside code_execution_tool.py reads the relay's environment names, but the helper itself
RUN:   search `PROBOS_FETCH|import_workdir` in src/probos (**/*.py)
FOUND: fetch_broker.py:251-253 (the helper), code_execution_tool.py:668-670, 814, isolation.py:559, 1000, 1005, 1020 (import_workdir)
HOLDS: yes

CLAIM: no lock in either executor makes a call inside a call wait on itself
RUN:   search `Lock\(|Semaphore\(|async with self\._` in tools/executor.py and cognitive/agentic_dispatch.py
FOUND: none in both
HOLDS: yes, for those two files

CLAIM: no test fixture lists the relay's listener
RUN:   search `asyncio\.start_server|SandboxFetchBroker` in tests/fixtures
FOUND: none
HOLDS: yes
```

## 11. License posture

Standard library only. No new dependency, no copied code, no entry for `THIRD_PARTY_LICENSES`.

## 12. Prior Art and Blind Spots

Technical references only.

- **Internal.** AD-1221 (relay, helper) and AD-1329 (parent link) are extended. `docs/research/codex-harness-absorption.md` is the study #1537 comes from.
- **Per-tool opt-in for calls from code.** Two published tool-calling interfaces mark each tool with who may call it (`allowed_callers`): [programmatic tool calling, Claude API](https://platform.claude.com/docs/en/agents-and-tools/tool-use/programmatic-tool-calling) and [programmatic tool calling, OpenAI API](https://developers.openai.com/api/docs/guides/tools-programmatic-tool-calling). Adopted: a tool is not callable from a script unless it is listed. The list is ours.
- **A runtime with no ambient authority** ([Pi's code mode](https://github.com/earendil-works/pi), named in the issue's comment). Rejected here: the issue excludes a second runtime.
- **`docs/research/reference-projects.md`** (judged at 2026-12-28): OpenAI Codex was reviewed on 2026-12-21. No overdue project was examined; considered, deferred.

Blind spots the issue does not name, and what became of each:

| Point | Outcome |
|---|---|
| READ permission does not separate reads from writes | the default set (1) |
| nested calls would unlink the agent's own trace | own run id (2.6) |
| a script could spend the agent's budget of tool rows | own recording scope, tested |
| an exception's text is not masked | only its type goes to the script, tested |
| the loop masks a direct result once more and hands on repository guidance, after the executor returns | both done for a nested result, tested (2.1) |
| a tool that never waits outlasts any clock | what it returns or raises late is dropped, tested |
| a masker that raises, or a tool's own cancellation, would end the worker with the caller waiting | one guard answers, tested (2.1) |
| the audit field `fetch_broker` would say true for a run without a fetch relay | `fetch_relay`, tested |

## 13. Acceptance criteria

1. T-1 passes on C0 and on C1.
2. T-2 passes on C1, alone and at `-n 2`.
3. G1 to G5 have the same result before and after, but for T-3 to T-7.
4. Each mutant of section 6 is killed by its test, and the control is not.
5. The repository checks of section 7 pass.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
7. #1537 stays open after this slice.

## 14. Pull request paragraph and ending comment

**Pull request paragraph:**

> AD-1333 slice 1. A script run by `run_python` can call the agent's own read-only tools: `ship.call(tool_id, params)`, and `ship.tools()` for the list. Each call uses the agent's executor, offer and identity, so it is refused wherever a direct call is. One script has caps on calls, result bytes and time. The nested calls are recorded as a run whose parent is the script, and the run graph shows them there. Off by default (`execution.ship_call_enabled`); with it off, `ship.py` and `run_python` are unchanged, and a golden test holds that. This governs `ship.call` only: a script's own file and network access is outside it. Write, shell, MCP and delegation tools are refused until slice 2. Refs #1537.

**Ending comment for #1537 (post it after slice 2, not now):**

> AD-1333 is done in two slices. Slice 1 gave scripts the agent's read-only tools through `ship.call` and `ship.tools`, with caps, the parent link in the record and the edge in the run graph. Slice 2 added the per-run grant for write, shell, MCP and delegation tools, on the same path as a direct call, and an `escalate` decision ends the nested call with its reference. The capability is off by default. A Tier-1 script keeps the host account's own file and network access, which this does not govern.

## 15. Review brief: properties to verify

1. Every path from the relay to a tool goes through `self._executor.invoke`, with the agent's id, department, rank and context.
2. The executor object and the `offered` set are the ones of the loop that ran the script.
3. A tool runs only if it is in `SCRIPT_READ_TOOL_IDS` and in the offer. `run_python` is refused.
4. Without the run's token no tool and no fetch runs. The reply is `unauthorized` for any wrong token, and AD-1221's `malformed request` for a line that is no request.
5. Each cap ends in an answer. What a tool returns or raises past a time cap is dropped, and its time is counted. No call waits after the script has ended. No `Exception` and no cancellation of its own that a tool or a masker raises ends the worker or leaves a caller waiting; 2.1 names what is outside this, a raising log handler included.
6. The worker task is cancelled when the relay stops, and `close()` waits 5 s for it. A tool that takes longer is outside this slice (2.4).
7. With the flag off, no new argument, file, environment name or text reaches the sandbox or the model.
8. The audit field `fetch_broker` keeps its meaning.
9. In the graph, a delegated run still gives a `Delegation` node, and a script's run does not.
10. The whole text of a tool's result or error passes `mask_text` of the executor's masker before it is sent to the script: keys, values and what is past the executor's bounds. What cannot be masked is withheld.
11. When the executor returned a script's read without an error, its guidance is in the next model request, whether or not the script was sent the text, unless the result of `run_python` is an error or the loop withholds it. A withheld direct read hands on none either. A call cut at its cap has none.
12. The first long table of 2.1 names the steps the loop takes between `executor.invoke` and the next request. The second names every return of `ShipCalls` and its guard; for the relay it names only what the text above it says.
