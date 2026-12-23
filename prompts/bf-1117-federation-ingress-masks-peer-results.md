# BF-1117 (#2238): a federated peer's result is masked with the receiving runtime's masker before anything here reads it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23 (v2, after review round 1: findings F1 to F5, section 2a)
**Status:** v2, ready to build. Nothing in this contract was executed while drafting it: no pytest, no python except `scripts/ad_ceiling.py`, no probe. What round 1 executed is quoted as the reviewer's. **Owning issue:** #2238 (BF-1117). The authored part of each commit body ends with `Refs #1535.`, `Refs #2238.` (`#2238` last); only the repository's standing attribution trailer follows them.
**Base:** main `4feda6493` (BF-1113 merged; it touched none of this item's product or test files). Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** BF-1117, allocated by the orchestrator (07:02Z; highest BF-1116). No new AD (`scripts/ad_ceiling.py`, 2026-12-23: highest AD-1433).
**Decision:** masking on receipt only (consult `postmerge56`, 2026-12-23 06:40Z); the slice-2 gate stays (D4).
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR.
**Size:** product `federation/bridge.py`, `startup/fleet_organization.py`, `runtime.py`, `routers/build.py` (code, since v2) and `routers/design.py` (new in v2); one new test file, two test files re-pinned or reworded. Blocks, nodes, mutants and paths are counted once, at the end of section 13.
**Text:** all new text is ASCII. No added prose line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); tracker and commit text hold none of the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

`FederationBridge.forward_intent` builds an `IntentResult` from a peer's reply and keeps every string the peer wrote (`src/probos/federation/bridge.py:1249-1258`). `IntentBus.broadcast` appends it (`src/probos/mesh/intent.py:1518-1524`), and the build router takes the first success and forwards its text into `build_generated` (`src/probos/routers/build.py:467-471`, `:504-520`), or joins the errors into `build_failure` (`:473-484`).

The peer masked its text with **its** masker. A value only **this** runtime registered (from the request it sent, or from a file both ships hold) is unknown there, so it comes back in clear and goes on to the HXI event stream and to every other reader of a broadcast's results. Executed evidence is on #2238 (the reviewer's `probe_provenance_chain.py`, re-run by the orchestrator).

The directed path has the same shape: `forward_direct_message` rebuilds an `IntentResult`, and the DM metadata beside it, from the peer's reply (`bridge.py:1452-1466`). It has no caller in `src/` today (A2), but it is public and is the same ingress.

Reach: ordinary in a non-default setup. Federation is off by default (`src/probos/config.py:2488`).

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | Where the mask sits, and what it covers | **One private method of the bridge, `_masked_on_receipt`, called at both ingress sites on the whole reply record, before the `IntentResult` is built and before `_validate_fn`.** The record is a dict, so one call covers every string the peer wrote: `intent_id`, `agent_id`, `success`, `result` (nested), `error`, `confidence`, and on the directed path the DM metadata. The enumeration (A1) finds two sites that take peer data; the third `IntentResult(` in `federation/` is `_directed_error` (`:1302`), local constants. **Dict keys and strings past the masker's bounds:** `mask_result` never rewrites a key and stops at 32 levels and 10,000 nodes (`src/probos/security/secret_masking.py:540-566`), so the method then calls `residue_after_masking` over the complete JSON text and withholds the result when a known value is left. That pair is what the MCP client already does with a server's reply (`src/probos/integrations/mcp_bridge/client.py:42-61`). **A non-string value** is left as it is; a record whose JSON text cannot be built is withheld (`residue_after_masking` answers `failed`). |
| D2 | Where the masker comes from | **Constructor injection of a lookup:** `secret_masker_fn: Callable[[], SecretMasker \| None] \| None = None` on `FederationBridge`, passed through `organize_fleet`, and `lambda: secret_masker_of(self)` at the runtime's one call. A lookup and not a masker, because the bridge is built in startup phase 3 (`src/probos/runtime.py:3035-3069`) and the masker later in `finalize_startup` (`src/probos/startup/finalize.py:6223`). `registration.py:133` hands the MCP client the same lambda. The bridge never sees the runtime (`tests/test_ad731a_1c_auto_resolve.py:367-378` forbids a runtime reference on it). |
| D2a | No masker | Two cases. **No lookup** (`None`, a bridge built by hand in a test): the record passes as it came, as every AD-1337 seam does for a holder that has no masker; every existing bridge test is therefore unchanged. **A lookup that answers None:** in production that only means "startup has not built the masker yet" (`_wire_secret_masker` always builds one for a real `ProbOSRuntime`, `finalize.py:1000-1003`), so "no masker masks nothing" is wrong here and the result is withheld. **v2 (F3): a lookup that raises withholds too**, and only the exception's type name is logged. With that, no bridge a runtime wires returns a peer's text unmasked at any moment. What stays unmasked: values nobody registered, forms the masker does not know, and results of a bridge with no lookup. |
| D3 | Failure policy | **Withhold the whole result, and it is not a success:** `success=False`, `result=None`, `error=MASKING_FAILED_TEXT`, `confidence=0.0`, with the local fallbacks for the two ids. `mask_result` already turns a failed pass into an error result (`secret_masking.py:493-496`). Leaving `success=True` around a withheld body would make the router announce a generated build whose output is the withheld text. The directed path returns the same text through `_directed_error`. Log: one WARNING with the configured peer id and a constant reason; the masker's own ERROR line names the exception type only, and a hit logs labels only (`:201-203`, `:229-230`). **v2 (F4): for a withheld result, and only for one, the peer's outcome record keeps what the peer reported** (`reported`): a pass that failed here is not the peer's failure. Every other record is made as before this item, from the result after the validator, with a lookup or without. (Production passes no trust network to the bridge today, A4; tests do.) **v2 (F2): a directed record the mask changed is held to the directed record's own checks again** (id formats, error, string and node bounds: `_detach_serialized_directed_result`), and is withheld with the local ids when it no longer passes. |
| D4 | The slice-2 gate | **It stays; `_with_turn_diff` itself changes in comment and docstring only.** The mask settles confidentiality, not provenance. A native turn diff says "these files changed on disk"; a peer's names files on the peer's disk, and in a native build it is the event's only carrier of changed text (`file_changes` is `[]`), so the Captain would read it as this checkout's. The router cannot tell the two apart: `IntentResult` names no node (`src/probos/types.py:77-104`) and `agent_id` is what the peer sends. A pass over the hand-back can also rewrite a status word, which decision `s2brake7` forbids. What relaxing needs: a mark set by the bridge that names the peer node, and a gate that reads the selected result, so a local build on a federation-wired runtime gets its diff back. That is the follow-up in section 11. **Pinned by** T68 and T69 (`tests/test_ad1332_s2_turn_net_diff.py:2530`, `:2603`); this item's T1 also asserts the key is absent for a masked peer result. The docstring must change because it says the gate holds "until #2238 lands". |
| D5 | Scope against #2072 | **Masking only.** No field on `IntentResult`, no metadata key, no wire change. #2072 is about the source and confidence of a stored episode, which a mask does not settle; its mark needs its own decision about who reads it. The new method is on the path a mark would use, so nothing here is thrown away. |
| D6 | Tests | Section 5. The chain tests run the production JSON codec on an in-memory transport, two real bridges, two real intent buses and the real router; one runs `organize_fleet` over the NATS transport; one starts a real `ProbOSRuntime`. |
| D7 (v2, F1) | A masked text that outgrows the event stream | **The guard sits in the router, on a runtime whose bus forwards to peers.** Before it sends a result event or a joined-error event, the router measures it with slice 2's `_stream_frame_bytes`; when the stream would drop it, the router sends the failure event with constant text (`RESULT_DOES_NOT_FIT`) instead. The bound belongs to the stream and the text around the result (the joined errors, the message) to the router, so the bridge cannot decide it. **Two routers, not one:** `routers/design.py` has the same shape as `routers/build.py` and the same defect, so it takes the same guard; no other reader puts a peer's text on the stream (A8). **Local results:** on a single ship nothing is measured and nothing changes. On a federation-wired ship a local result whose event the stream would drop is announced as a failure too, because the router cannot tell whose result it is (D4); before, the HXI got nothing for it. Consequences there: the `build_failure` Night Orders trigger sees it, and an oversized design leaves neither a pending design nor a durable `design_generated` row. The single ship's silent drop is older than this item and pinned by slice 2's tests; it is a follow-up (section 11). |

### 2a. Round 1 findings and what v2 does

| Finding | Architect's rating | Decision | Blocks |
|---|---|---|---|
| F1 a placeholder can make the stream drop a build event | P2, ordinary (non-default setup), regression | Repaired in both routers (D7) | Q-17 to Q-26, T11 |
| F2 the directed ids are checked before the mask | P2, injected-only, regression | Repaired: the changed record is checked again (D3) | Q-6, Q-7, T12 |
| F3 a raising lookup escapes withholding | P2, injected-only, not a regression | Repaired now, not recorded: one `try` in a method that round 2 reads anyway, and "any failure withholds" is then true without an exception | Q-6, T4 |
| F4 no-lookup accounting differs from the base | P3, injected-only, regression | Repaired: the base's accounting everywhere except for a withheld result (D3) | Q-4, Q-5, Q-14, T13 |
| F5 T2 has no wire premise | P3, ordinary, not a regression | Repaired: T1's assertion in T2 | Q-16 |

Heavier designs rejected, one line each:
- **(v2, F1) A length rule in the bridge:** it would have to know the stream's bounds and the text each router adds, and would withhold results for readers that have no such bound.
- **(v2, F1) The guard on every runtime:** it changes what a single ship emits, which `test_ad1332_s2_turn_net_diff.py` pins (T37 `no-room`, T39 `event-refused`); a separate decision.
- **(v2, F2) The mask before the existing checks:** a local masking effect would then be reported as the peer's invalid response.
- **A new walker that masks keys too:** a second copy of `_map_strings` for a case that has no honest producer; withholding is enough.
- **Masking in `IntentBus.broadcast` or in the router:** the bus also carries local results, and the router is one of many readers (A3); the ingress is the one place that knows the data is a peer's.
- **Masking in each transport:** two transports, and it would touch gossip, chains and signed envelopes.
- **A setter called from `finalize`:** a second wiring step someone can forget, with an unmasked interval before it.
- **Building the masker before the bridge:** moves AD-1337's priming and its pinned order in `finalize_startup`.
- **`success=True` with each failed string replaced:** a false success (D3).

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

0. **C0, the contract.** Subject: `Build prompt for masking a federated peer's result on receipt (#2238)`. Path: this file.
1. **C1, the change.** Apply Q-1 to Q-13 and Q-17 to Q-26, and create Q-16's file. Save the script below as `G:\probos-scratch\bf-1117\hashes.py` and run `PY G:\probos-scratch\bf-1117\hashes.py` from the build worktree root; put its two values in place of `<AST_FORWARD_INTENT>` and `<AST_FORWARD_DIRECT_MESSAGE>` in Q-14 and Q-15 and apply those. **Stage the files before any test run:** `test_federation_relay_contract_has_no_unrelated_worktree_diff` (`tests/test_ad1123_bounded_federation_relay.py:2065-2092`) is red while `bridge.py` differs from the index. Run F1 and F2 (section 7). Subject: `A federated peer's result is masked with this runtime's masker on receipt, or withheld (#2238)`. Paths: `src/probos/federation/bridge.py`, `src/probos/startup/fleet_organization.py`, `src/probos/runtime.py`, `src/probos/routers/build.py`, `src/probos/routers/design.py`, `tests/test_ad1332_s2_turn_net_diff.py`, `tests/test_ad1123_bounded_federation_relay.py`, `tests/test_bf1117_federation_ingress_masks_peer_results.py`.
2. **Mutants (section 6)** in a detached scratch worktree of C1 at `G:\probos-scratch\bf-1117\mut`, removed afterwards.
3. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: a federated peer's result is masked on receipt (#2238)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

```python
import ast
import hashlib
from pathlib import Path

source = Path("src/probos/federation/bridge.py").read_text(encoding="utf-8")
[bridge] = [n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == "FederationBridge"]
for name in ("forward_intent", "forward_direct_message"):
    [method] = [n for n in bridge.body if isinstance(n, ast.AsyncFunctionDef) and n.name == name]
    print(name, hashlib.sha256(ast.dump(method, include_attributes=False).encode("utf-8")).hexdigest())
```

It is the computation of `_method_ast_hash` (`tests/test_ad1123_bounded_federation_relay.py:1912-1921`). As a premise, run it once at C0: it must print the two current values, `3e5af121...` and `3d5920d7...`.

**May not:** change a field of `IntentResult` or any wire payload; change the gate's code line or its debug line in `routers/build.py`; edit `secret_masking.py`, `finalize.py`, `ws_event_stream.py` or a transport; touch any other frozen hash; add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- `hashes.py` at C0 prints anything but the two current values.
- A mutant cell differs from section 6, or a focused test is red.
- An import cycle at collection (`probos.federation.bridge` now imports `probos.security.secret_masking` at module level, as `consensus/escalation.py:17` and `cognitive/decomposer.py:18` do).
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Captain boundary.** Inside the Delegated AD Execution envelope: it strengthens a control, changes no authority, approval rule, default or flag, and leaves the slice-2 gate as it is. No public type and no wire format changes. Federation is off by default, and a single ship masks nothing here and measures nothing: its two routers ask the bus once whether it forwards to peers and send their events as before.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

## 5. Tests (`tests/test_bf1117_federation_ingress_masks_peer_results.py`, Q-16)

| Id | Node(s) | Claim |
|---|---|---|
| T1 (2) | `test_a_peers_build_result_is_masked_before_build_generated[dict]`, `[json-text]` | codec, two bridges, two buses, router: the value left the peer in clear (premise, read from the wire bytes) and no event holds it; the peer's own placeholder is unchanged; no `turn_diff` key |
| T2 | `test_a_peers_error_is_masked_before_build_failure` | the same chain for `error`, with T1's wire premise (v2, F5) |
| T3 | `test_every_field_a_peer_writes_is_masked_before_the_validator_reads_it` | all six fields, nested strings; the validator saw no value |
| T4 (6) | `test_a_result_that_cannot_be_masked_is_withheld[failing-masker]`, `[value-in-a-key]`, `[past-the-depth-bound]`, `[past-the-node-bound]`, `[no-masker-yet]`, `[lookup-raises]` (v2, F3) | D3's shape; no value in the result or in a DEBUG log; the peer's record says what the peer reported |
| T5 (3) | `test_a_result_that_needs_no_mask_passes_unchanged[peer-placeholder]`, `[past-the-bounds-and-clean]`, `[no-lookup]` | nothing is lost or rewritten without a hit; `no-lookup` states D2a's first case |
| T6 | `test_a_withheld_build_is_a_build_failure_not_a_generated_build` | the chain with a failing masker |
| T7 (2) | `test_a_directed_reply_and_its_metadata_are_masked_or_withheld[masked]`, `[withheld]` | the directed site |
| T8 | `test_fleet_organization_hands_the_lookup_to_the_bridge` | `organize_fleet` for two nodes over the NATS transport; a broadcast's peer result is masked |
| T9 | `test_the_runtime_hands_fleet_organization_a_lookup_of_its_own_masker` | a real runtime: None at phase 3, the runtime's own masker after start |
| T10 | `test_a_local_result_on_a_federated_bus_is_not_touched` | the local build's own objects reach the event |
| T11 (4, v2, F1) | `test_a_result_that_outgrows_the_stream_when_masked_is_announced_as_a_failure[build-generated]`, `[build-failure]`, `[design-generated]`, `[design-failure]` | a text at the stream's string bound: unmasked it is sent and the stream takes it; masked it would be dropped (premise), and the constant failure is sent and taken instead |
| T12 (2, v2, F2) | `test_a_directed_reply_the_mask_makes_invalid_is_withheld[an-id]`, `[past-a-bound]` | a placeholder in the agent id, or past the directed string bound: withheld with the local ids, and the validator is not called |
| T13 (2, v2, F4) | `test_the_peers_record_follows_the_validator_unless_the_result_is_withheld[no-lookup]`, `[lookup]` | the base's accounting for every result that is not withheld |

Red-before: the new file cannot run at C0 (the keyword does not exist), so the mutants are the red-before proof: M1 and M2 for the defect of #2238, M10 to M16 for round 1's findings.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once (the script asserts the count before writing). Command for every mutant but M9 and M17: `PY -m pytest tests/test_bf1117_federation_ingress_masks_peer_results.py -q -n 0`. For M17: `PY -m pytest "tests/test_ad1332_s2_turn_net_diff.py::test_the_build_generated_event_with_the_net_diff_passes_the_real_stream" "tests/test_ad1332_s2_turn_net_diff.py::test_a_turn_diff_the_stream_would_refuse_is_left_out" -q -n 0`. For M9: `PY -m pytest "tests/test_ad1332_s2_turn_net_diff.py::test_a_bus_that_forwards_to_peers_gets_no_turn_diff" "tests/test_ad1332_s2_turn_net_diff.py::test_the_gate_keeps_the_key_only_for_a_bus_that_answers_false" -q -n 0`. Set the scratch tree's own `PYTHONPATH`.

| Mutant | File | Old | New | Expected red |
|---|---|---|---|---|
| M1 generic site unmasked | `federation/bridge.py` | `received = self._masked_on_receipt(rr, peer_id)` | `received = rr` | T1 (2), T2, T3, T4 (6), T6, T8, T11 (4): 16 |
| M2 directed site unmasked | same | `detached_result = self._masked_directed_record(detached_result, target_node_id)` | `pass` | T7 (2), T12 (2): 4 |
| M3 residue ignored | same | `if not left.failed and not left.names:` | `if True:` | T4 value-in-a-key, past-the-depth-bound, past-the-node-bound: 3 |
| M4 no masker yet passes | same | `reason = "startup has not built the secret masker yet"` | `return received` | T4 no-masker-yet: 1 |
| M5 a withheld result keeps the peer's record | same | `received = {"success": False, "error": MASKING_FAILED_TEXT}` | `received = rr` | T4 (6), T6: 7 |
| M6 the peer is charged for it | same | `success=bool(ir.success) if reported is None else reported,` | `success=bool(ir.success),` | T4 (6): 6 |
| M7 not wired in the fleet | `startup/fleet_organization.py` | `secret_masker_fn=secret_masker_fn,` | `secret_masker_fn=None,` | T8: 1 |
| M8 not wired in the runtime | `runtime.py` | `secret_masker_fn=lambda: secret_masker_of(self),` | `secret_masker_fn=None,` | T9: 1 |
| M9 the gate removed | `routers/build.py` | `if rt.intent_bus.forwards_to_peers is not False:` | `if False:` | T68 (2); T69 none, zero, empty-text, one: 6 |
| M10 the validator's answer is not recorded (F4) | `federation/bridge.py` | `success=bool(ir.success) if reported is None else reported,` | `success=bool(rr.get("success", False)),` | T13 (2): 2 |
| M11 a raising lookup escapes (F3) | same | `reason = f"the masker lookup failed ({type(exc).__name__})"` | `raise` | T4 lookup-raises: 1 |
| M12 a changed directed record is not checked again (F2) | same | `if masked is None or masked is checked:` | `if True:` | T12 (2): 2 |
| M13 no guard on a generated build (F1) | `routers/build.py` | `if not event_reaches_stream(rt, EventType.BUILD_GENERATED, generated):` | `if False:` | T11 build-generated: 1 |
| M14 no guard on a build's joined errors (F1) | same | `if not event_reaches_stream(rt, EventType.BUILD_FAILURE, failure):` | `if False:` | T11 build-failure: 1 |
| M15 no guard on a generated design (F1) | `routers/design.py` | `if not event_reaches_stream(rt, EventType.DESIGN_GENERATED, generated):` | `if False:` | T11 design-generated: 1 |
| M16 no guard on a design's joined errors (F1) | same | `if not event_reaches_stream(rt, EventType.DESIGN_FAILURE, failure):` | `if False:` | T11 design-failure: 1 |
| M17 a single ship is measured too (D7) | `routers/build.py` | `if rt.intent_bus.forwards_to_peers is False:` | `if False:` | T37 no-room, T39 event-refused (`test_ad1332_s2_turn_net_diff.py`): 2 |

All other cells green. Not listed because it is equivalent: dropping `if masked.error is None:` (a failed pass has `output=None`, which the caller reads as withheld).

**Campaign of record:** v1's campaign does not carry over (`bridge.py`, `routers/build.py` and the test file differ): run the whole table once on v2's C1. Record the C1 tree id, the sha256 of each product file and of the new test file, and the results. A Builder whose files match does not repeat it; if one product file differs later, rerun the mutants of that file, and if the test file differs, all of them.

## 7. Focused commands, gate

One process at a time on a quiet host. No duration was measured; if one command passes 10 minutes, split it by file.

- **F1 (C1, staged):** `PY -m pytest tests/test_bf1117_federation_ingress_masks_peer_results.py tests/test_ad1123_bounded_federation_relay.py tests/test_bf799_federation_carriage.py tests/test_ad730_4_directed_federated_vision_dm.py tests/test_federation.py tests/test_federation_nats.py tests/test_ad479_federation_hardening.py tests/test_ad1276_federation_denial_reaches_the_peer.py tests/test_bf1043_s2_episode_source_default.py tests/test_bf265_transport_stripped_params.py tests/test_ad731a_1c_auto_resolve.py tests/test_ad731a_1d_reference_only_federation_send.py -q -n 0`. The new file passes whole.
- **F2 (C1, staged):** `PY -m pytest tests/test_ad1332_s2_turn_net_diff.py tests/test_architect_api.py tests/test_builder_api.py tests/test_ad1195_durable_producers.py tests/test_ad1270_night_orders_triggers.py tests/test_ad1197_envelope_wiring.py tests/test_ad1156_plan_mode_learning.py tests/test_ad1428_s2_credit_census.py tests/test_ad1337_secret_masking.py tests/test_ad1337_executor_seam.py tests/test_ad1337_render_seam.py tests/test_ad1337_per_run.py tests/test_ad1337_reflect_route.py -q -n 0`.
- **F3 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Gate (main session):** one full canonical broad gate, `PY scripts/run_test_gate.py --label bf-1117 --receipt logs/gates/bf-1117.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`); **Broad-gate currency** applies (`:176`).

## 8. Review brief (GPT Diff Reviewer, round 2)

**Form: the whole candidate again, not the delta.** v2 changes which event two routes send (`build_failure` or `design_failure` where `build_generated` or `design_generated` went), adds a function one router imports from another, and guards `routers/design.py`, which no finding named. Each of these meets the rule for a whole review. Round 1's passed properties still hold as evidence for code v2 left alone (`fleet_organization.py`, `runtime.py`, the residue pass).

"Item #2238, round 2, whole candidate. A federated peer's result used to reach every reader of a broadcast as the peer made it. The bridge now masks the whole reply record with this runtime's masker before it builds the IntentResult, or withholds it. Round 1 found F1 to F5; v2 answers all five, none is recorded for later. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) Every string a peer writes into a generic or a directed reply passes `_masked_on_receipt` before any local reader (validator, router, bus, log) can see it. (b) After the call no known value is left, and any failure or residue, a raising lookup included (F3), returns None without the exception's text in a log; cancellation still propagates. (c) A withheld result is never a success, holds only constant text and local ids, and is logged without a value. (d) A bridge with no lookup behaves as the base did, its peer accounting included (F4); a lookup that answers None withholds. (e) The peer's outcome record is the base's for every result that is not withheld, and what the peer reported for one that is. (f) A directed success still carries the requested agent id and passes the directed record's own checks after the mask (F2); a reply the mask did not change is not checked twice. (g) On a runtime whose bus forwards to peers, an event of the two routers that the HXI stream would drop because of its data is replaced by a failure event with constant text that the stream takes, for the generated and the joined-error events alike (F1); the measure agrees with ws_event_stream; no pending design is kept for a design that was not shown. (h) On a runtime whose bus does not forward, both routers send what they sent before. (i) No federation wire payload and no IntentResult field changes; the slice-2 gate's code line is unchanged and its docstring is true. (j) The two re-pinned hashes are the only frozen hashes that moved. (k) Each test's premise can fail (F5). Listed readings to check: no other reader of a broadcast puts a peer's text on the HXI stream (contract A8); on a federation-wired ship a local result that does not fit is announced as a failure too (D7, intended). Consumers: IntentBus.broadcast, `_run_build`, `_run_design`, the HXI store's build and design cases, watch_rotation's `build_failure` trigger, `tests/test_ad1123_bounded_federation_relay.py`, `tests/test_ad1332_s2_turn_net_diff.py`, `tests/test_ad1195_durable_producers.py`. Out of scope: provenance of a peer's result and the gate's relaxing (a follow-up), the silent drop on a single ship (a follow-up), #2072, inbound intents, gossip, chains, transfers, the request's own description in the event. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:** `IntentBus.broadcast` (extends a list; the counters are untouched); the two routers (read `success`, `result`, `error`); the HXI store (`useStore.ts` shows a failure event's `message` and clears the progress row for both routes); the frozen-hash test; `test_ad1195_durable_producers.py` (needs an emit call whose first argument is `EventType.DESIGN_GENERATED`) and `test_ad1270_night_orders_triggers.py:52` (needs `emit_event(EventType.BUILD_FAILURE, {` in `routers/build.py`), both kept; the constructor and wiring source tests in `test_ad731a_1c_auto_resolve.py`; `organize_fleet`'s other callers in tests (the keyword has a default).

## 9. Implementation

### Q-1: `src/probos/federation/bridge.py` (base `:29-30`, imports)

SEARCH:
```python
from probos.mesh.pre_intent_auth import IntentAuthorizationDenied
from probos.types import FederationMessage, IntentMessage, IntentResult, NodeSelfModel
```
REPLACE:
```python
from probos.mesh.pre_intent_auth import IntentAuthorizationDenied
from probos.security.secret_masking import (
    MASKING_FAILED_TEXT,
    SecretMasker,
    mask_route_result,
    residue_after_masking,
)
from probos.tools.protocol import ToolResult
from probos.types import FederationMessage, IntentMessage, IntentResult, NodeSelfModel
```

### Q-2: `src/probos/federation/bridge.py` (base `:1020-1021`, the constructor's keywords)

SEARCH:
```python
        identity_exchange: IdentityExchange | None = None,
    ) -> None:
```
REPLACE:
```python
        identity_exchange: IdentityExchange | None = None,
        secret_masker_fn: Callable[[], SecretMasker | None] | None = None,
    ) -> None:
```

### Q-3: `src/probos/federation/bridge.py` (base `:1034-1035`, the constructor's body)

SEARCH:
```python
        self._identity_exchange = identity_exchange
        # AD-479b/c: optional trust + Hebbian handles for per-result outcome wiring.
```
REPLACE:
```python
        self._identity_exchange = identity_exchange
        # BF-1117 (#2238): the runtime's masker, looked up at each receipt because startup builds it after the bridge.
        self._secret_masker_fn = secret_masker_fn
        # AD-479b/c: optional trust + Hebbian handles for per-result outcome wiring.
```

### Q-4: `src/probos/federation/bridge.py` (base `:1250-1258`, the generic ingress)

SEARCH:
```python
            for rr in remote_results:
                ir = IntentResult(
                    intent_id=rr.get("intent_id", intent.id),
                    agent_id=rr.get("agent_id", f"{peer_id}:remote"),
                    success=rr.get("success", False),
                    result=rr.get("result"),
                    error=rr.get("error"),
                    confidence=rr.get("confidence", 0.0),
                )
```
REPLACE:
```python
            for rr in remote_results:
                received = self._masked_on_receipt(rr, peer_id)
                reported: bool | None = None
                if received is None:
                    # BF-1117 (#2238): withheld here, which is not the peer's failure: its record keeps what it reported.
                    reported = bool(rr.get("success", False))
                    received = {"success": False, "error": MASKING_FAILED_TEXT}
                ir = IntentResult(
                    intent_id=received.get("intent_id", intent.id),
                    agent_id=received.get("agent_id", f"{peer_id}:remote"),
                    success=received.get("success", False),
                    result=received.get("result"),
                    error=received.get("error"),
                    confidence=received.get("confidence", 0.0),
                )
```

### Q-5: `src/probos/federation/bridge.py` (base `:1270-1274`, the peer's outcome record)

SEARCH:
```python
                    peer_node_id=peer_id,
                    success=bool(ir.success),
```
REPLACE:
```python
                    peer_node_id=peer_id,
                    success=bool(ir.success) if reported is None else reported,
```

### Q-6: `src/probos/federation/bridge.py` (base `:1284-1286`, the two new methods go before `_directed_error`)

SEARCH:
```python
    def _directed_error(
        self,
        intent: IntentMessage | None,
```
REPLACE:
```python
    def _masked_on_receipt(self, received: Any, peer_node_id: str) -> Any | None:
        """BF-1117 (#2238): a peer's reply record as this runtime may pass it on, or None when it is withheld.

        The peer masked its text with its own masker, which does not know a value only this runtime registered, so
        every string of the record is masked again here, before anything local reads it. ``mask_result`` never
        rewrites a key and stops at its depth and node bounds: a record whose complete JSON text still holds a known
        value is withheld, and so is one whose pass fails. A bridge built without a lookup has no runtime and passes
        the record on as it came; a lookup that raises, or answers None (startup has not built the masker yet),
        withholds.
        """
        if self._secret_masker_fn is None:
            return received
        try:
            masker = self._secret_masker_fn()
        except Exception as exc:  # the type name only: the exception's text may hold a value
            reason = f"the masker lookup failed ({type(exc).__name__})"
        else:
            if masker is None:
                reason = "startup has not built the secret masker yet"
            else:
                masked = mask_route_result(masker, ToolResult(output=received), route="federation_result")
                if masked.error is None:
                    left = residue_after_masking(masker, masked.output)
                    if not left.failed and not left.names:
                        return masked.output
                reason = "masking failed or left a known value"
        logger.warning("BF-1117: a federated result from %s is withheld: %s", peer_node_id, reason)
        return None

    def _masked_directed_record(self, checked: dict[str, Any], peer_node_id: str) -> dict[str, Any] | None:
        """BF-1117 (#2238): ``checked``, a directed reply that passed its checks, masked; None when it is withheld.

        A placeholder can stand in an id, and can be longer than the value it replaces, so a record the mask changed is
        held to the record's own checks again. No id's format allows a placeholder, so an id that passes is unchanged.
        """
        masked = self._masked_on_receipt(checked, peer_node_id)
        if masked is None or masked is checked:
            return masked
        detached, _ = _detach_serialized_directed_result(masked, malformed_error=MASKING_FAILED_TEXT)
        if detached is None:
            logger.warning(
                "BF-1117: a federated result from %s is withheld: the mask changed an id or passed a bound", peer_node_id,
            )
        return detached

    def _directed_error(
        self,
        intent: IntentMessage | None,
```

### Q-7: `src/probos/federation/bridge.py` (base `:1448-1452`, the directed ingress)

SEARCH:
```python
                intent, "federation_result_target_mismatch"
            )
        remote_result = IntentResult(
```
REPLACE:
```python
                intent, "federation_result_target_mismatch"
            )
        # BF-1117 (#2238): the reply and its DM metadata, masked together; what the mask changed is checked again.
        detached_result = self._masked_directed_record(detached_result, target_node_id)
        if detached_result is None:
            return self._directed_error(intent, MASKING_FAILED_TEXT)
        remote_result = IntentResult(
```

### Q-8: `src/probos/startup/fleet_organization.py` (base `:140-141`, the keyword)

SEARCH:
```python
    identity_registry: Any | None = None,
) -> FleetOrganizationResult:
```
REPLACE:
```python
    identity_registry: Any | None = None,
    secret_masker_fn: Callable[[], Any] | None = None,
) -> FleetOrganizationResult:
```

### Q-9: `src/probos/startup/fleet_organization.py` (base `:344-346`, the bridge's construction)

SEARCH:
```python
                    identity_exchange=identity_exchange,  # AD-1198 None unless peer admission is armed: the bridge answers as before
                )
```
REPLACE:
```python
                    identity_exchange=identity_exchange,  # AD-1198 None unless peer admission is armed: the bridge answers as before
                    secret_masker_fn=secret_masker_fn,  # BF-1117 (#2238): a peer's result is masked on receipt
                )
```

### Q-10: `src/probos/runtime.py` (base `:3035-3036`, the local import)

SEARCH:
```python
        # Phase 3: Fleet Organization (AD-517)
        from probos.startup.fleet_organization import organize_fleet
```
REPLACE:
```python
        # Phase 3: Fleet Organization (AD-517)
        from probos.security.secret_masking import secret_masker_of
        from probos.startup.fleet_organization import organize_fleet
```

### Q-11: `src/probos/runtime.py` (base `:3068-3069`, the call)

SEARCH:
```python
            identity_registry=self.identity_registry,  # AD-1198 slice 2a: chains and transfers are exchanged only while admission is armed
        )
```
REPLACE:
```python
            identity_registry=self.identity_registry,  # AD-1198 slice 2a: chains and transfers are exchanged only while admission is armed
            secret_masker_fn=lambda: secret_masker_of(self),  # BF-1117 (#2238): None until finalize builds the masker
        )
```

### Q-12: `src/probos/routers/build.py` (base `:382-387`, docstring and comment only)

SEARCH:
```python
    intent bus forwards to peers (``forwards_to_peers`` not False): the selected result may then be a peer's, made
    under its masker, so a federation-wired runtime gets no turn diff, a local build's included, until #2238 lands."""
    if "turn_diff" not in result_data:
        return payload
    # v9 (R9-1, #2238): with federation wired the selected result may be a peer's, made under its masker
```
REPLACE:
```python
    intent bus forwards to peers (``forwards_to_peers`` not False): the selected result may then be a peer's, whose
    turn diff describes files on the peer's disk. The bridge masks a peer's result on receipt (BF-1117), but no result
    names its node, so until one does a federation-wired runtime gets no turn diff, a local build's included."""
    if "turn_diff" not in result_data:
        return payload
    # v9 (R9-1, #2238): with federation wired the selected result may be a peer's, about files on the peer's disk
```

### Q-13: `tests/test_ad1332_s2_turn_net_diff.py` (base `:2535`, T68's docstring only)

SEARCH:
```python
    the router builds for that result (the trade-off: a federation-wired runtime gets no turn diff until #2238)."""
```
REPLACE:
```python
    the router builds for that result (the trade-off: a federation-wired runtime gets no turn diff until a result
    names its node; BF-1117, #2238, masks a peer's result on receipt and leaves this gate as it is)."""
```

### Q-14: `tests/test_ad1123_bounded_federation_relay.py` (base `:1821-1823`; both values from `hashes.py`)

SEARCH:
```python
    # Previous hash: 595c3fd2fc311b91f8ba3049909d0c383985dbdb15f9d9f19b35f806bf1a7eac
    ("src/probos/federation/bridge.py", "FederationBridge", "forward_intent"):
        "3e5af121362258e5a29ca9cd0c9faf2c703898a15ceecff33670492c4afd2cab",
```
REPLACE:
```python
    # Previous hash: 595c3fd2fc311b91f8ba3049909d0c383985dbdb15f9d9f19b35f806bf1a7eac
    # BF-1117 (#2238): rewritten deliberately, not as a side effect. Each reply
    # record is masked with this runtime's masker before the IntentResult is
    # built from it, or withheld as a failure; for a withheld result the peer's
    # outcome record keeps what the peer reported. A bridge built without a
    # masker lookup behaves as at the previous hash. Nothing on the wire
    # changes.
    # Previous hash: 3e5af121362258e5a29ca9cd0c9faf2c703898a15ceecff33670492c4afd2cab
    ("src/probos/federation/bridge.py", "FederationBridge", "forward_intent"):
        "<AST_FORWARD_INTENT>",
```

### Q-15: `tests/test_ad1123_bounded_federation_relay.py` (base `:1830-1832`)

SEARCH:
```python
    # Previous hash: 8189296e1b8902126031f0f9e35050c48eebce5f2e03ea142ecc968285595cb4
    ("src/probos/federation/bridge.py", "FederationBridge", "forward_direct_message"):
        "3d5920d7631f6d306d27315c7191133d362662a329158fb6eb76d1a5dc0b6de7",
```
REPLACE:
```python
    # Previous hash: 8189296e1b8902126031f0f9e35050c48eebce5f2e03ea142ecc968285595cb4
    # BF-1117 (#2238): rewritten deliberately, not as a side effect. The reply
    # and its DM metadata are masked with this runtime's masker before the
    # IntentResult is built, and a record the mask changed is checked again, or
    # the call answers with the constant withheld text. Nothing on the wire
    # changes.
    # Previous hash: 3d5920d7631f6d306d27315c7191133d362662a329158fb6eb76d1a5dc0b6de7
    ("src/probos/federation/bridge.py", "FederationBridge", "forward_direct_message"):
        "<AST_FORWARD_DIRECT_MESSAGE>",
```

### Q-16: `tests/test_bf1117_federation_ingress_masks_peer_results.py` (new file)

```python
"""BF-1117 (#2238): a federated peer's result is masked with the receiving runtime's masker before anything reads it.

A peer masks with its own masker, which does not know a value only the origin registered. The chain tests run the
production ZeroMQ transport's JSON codec on an in-memory transport, two real bridges, two real intent buses and the
build and design routers; ``organize_fleet`` and a real runtime cover the wiring.
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos.startup.fleet_organization as fleet_organization_module
from probos.api_models import BuildRequest, DesignRequest
from probos.config import (
    FederationConfig,
    MedicalConfig,
    PeerConfig,
    ScalingConfig,
    SelfModConfig,
    SystemConfig,
    UtilityAgentsConfig,
)
from probos.dm_reply import DM_REPLY_METADATA_KEY
from probos.events import EventType
from probos.federation.bridge import _DIRECTED_RESULT_MAX_STRING_CHARS, FederationBridge
from probos.federation.mock_transport import MockFederationTransport, MockTransportBus
from probos.federation.router import FederationRouter
from probos.federation.transport import FederationTransport
from probos.mesh.intent import IntentBus
from probos.mesh.nats_bus import MockNATSBus
from probos.mesh.signal import SignalManager
from probos.routers import build as build_router
from probos.routers import design as design_router
from probos.security.secret_masking import MASKING_FAILED_TEXT, SecretMasker, SecretRegistry, secret_masker_of
from probos.substrate.pool_group import PoolGroupRegistry
from probos.types import FederationMessage, IntentMessage, IntentResult, NodeSelfModel
from probos.ws_event_stream import MAX_STRING_CHARS, WireValueError, WSEventStreamHub
from tests.test_ad1337_secret_masking import _masker, _no_builtin_env, _store  # noqa: F401 -- _no_builtin_env is autouse

VALUE = "ORIGIN-ONLY-TEST-VALUE-1"
MASKED = "<secret:origin>"
SHORT = "SHORT-01"  # long enough to be masked, and shorter than its placeholder
PEER_TEXT = "<secret:peer-db>"  # what the peer's own masker left
PEER_AGENT = "peer_builder_001"

_Answer = Callable[[IntentMessage], IntentResult]


def _origin_masker(tmp_path: Path, value: str = VALUE, **kwargs: Any) -> SecretMasker:
    registry = SecretRegistry()
    registry.register("origin", value)
    return _masker(_store(tmp_path / "origin"), registry=registry, **kwargs)


def _failing_masker(tmp_path: Path) -> SecretMasker:
    def refuse() -> Any:
        raise RuntimeError(f"no config, near {VALUE}")

    return _origin_masker(tmp_path, config_values=refuse)


def _codec(node_id: str) -> FederationTransport:
    """The production transport, never started: only its JSON codec is used, so it holds no socket."""
    return FederationTransport(node_id=node_id, bind_address="tcp://127.0.0.1:65530", peers=[])


class _WireTransport(MockFederationTransport):
    """In-memory delivery of what the production codec writes and reads back."""

    def __init__(self, node_id: str, bus: MockTransportBus) -> None:
        super().__init__(node_id, bus)
        self._wire_codec = _codec(node_id)
        self.frames: list[bytes] = []

    async def send_to_peer(self, peer_node_id: str, message: FederationMessage) -> None:
        frame = self._wire_codec._serialize(message)
        self.frames.append(frame)
        await super().send_to_peer(peer_node_id, self._wire_codec._deserialize(frame))


class _CannedTransport:
    """One peer whose generic reply is ``results``, as the production codec hands it over."""

    connected_peers = ["node-b"]

    def __init__(self, *results: dict[str, Any]) -> None:
        codec = _codec("node-b")
        self._reply = codec._deserialize(codec._serialize(FederationMessage(
            type="intent_response", source_node="node-b", payload={"admitted": True, "results": list(results)},
        )))

    async def send_to_peer(self, peer_node_id: str, message: FederationMessage) -> None:
        return None

    async def receive_with_timeout(self, peer_node_id: str, timeout_ms: int) -> FederationMessage:
        return self._reply


class _Trust:
    """Stands in for the trust network: keeps each outcome recorded for a peer."""

    def __init__(self) -> None:
        self.outcomes: list[tuple[str, bool]] = []

    def record_outcome(self, record_id: str, *, success: bool, **_: Any) -> None:
        self.outcomes.append((record_id, success))


def _bridge(node_id: str, peer: str, transport: Any, bus: Any, **kwargs: Any) -> FederationBridge:
    return FederationBridge(
        node_id=node_id,
        transport=transport,
        router=FederationRouter(),
        intent_bus=bus,
        config=FederationConfig(
            enabled=True, node_id=node_id, peers=[PeerConfig(node_id=peer, address="tcp://127.0.0.1:65530")],
            forward_timeout_ms=2_000, gossip_interval_seconds=100.0,
        ),
        self_model_fn=lambda: NodeSelfModel(node_id=node_id),
        **kwargs,
    )


def _answering(answer: _Answer) -> Callable[[IntentMessage], Any]:
    async def handler(intent: IntentMessage) -> IntentResult:
        return answer(intent)

    return handler


def _no_file_blocks(intent: IntentMessage) -> IntentResult:
    return IntentResult(intent_id=intent.id, agent_id="origin-builder", success=False, error="no file blocks")


@asynccontextmanager
async def _two_nodes(
    remote: _Answer, *, masker: SecretMasker | None, local: _Answer = _no_file_blocks, **bridge_kwargs: Any,
) -> AsyncIterator[SimpleNamespace]:
    """An origin (runtime double, bus, bridge) and a peer whose agent answers with ``remote``."""
    wire = MockTransportBus()
    origin_bus, peer_bus = IntentBus(SignalManager()), IntentBus(SignalManager())
    origin_bus.subscribe("origin-builder", _answering(local), ["build_code", "design_feature"])
    peer_bus.subscribe(PEER_AGENT, _answering(remote), ["build_code", "design_feature", "direct_message"])
    events: list[tuple[Any, dict[str, Any]]] = []
    runtime = SimpleNamespace(secret_masker=masker, intent_bus=origin_bus)
    runtime.emit_event = lambda event, payload: events.append((event, payload))
    peer_transport = _WireTransport("node-b", wire)
    origin = _bridge(
        "node-a", "node-b", _WireTransport("node-a", wire), origin_bus,
        secret_masker_fn=lambda: secret_masker_of(runtime), **bridge_kwargs,
    )
    peer = _bridge("node-b", "node-a", peer_transport, peer_bus)
    origin_bus.set_federation_handler(origin.forward_intent)
    await origin.start()
    await peer.start()
    try:
        yield SimpleNamespace(runtime=runtime, bridge=origin, events=events, peer_frames=peer_transport.frames)
    finally:
        await peer.stop()
        await origin.stop()


async def _build(nodes: SimpleNamespace) -> None:
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", nodes.runtime)


def _payloads(nodes: SimpleNamespace, event: EventType) -> list[dict[str, Any]]:
    return [payload for kind, payload in nodes.events if kind == event]


def _peer_build() -> dict[str, Any]:
    return {
        "file_changes": [{"path": "a.py", "content": f"KEY = '{VALUE}'\n"}],
        "change_count": 1,
        "llm_output": f"wrote {VALUE} and {PEER_TEXT}",
        "builder_source": "native",
        "turn_diff": {"files": [], "text": f"+{VALUE}"},
    }


# -- T1, T2, T6, T10: the chain to the build router's events ---------------------------------------------------------


@pytest.mark.parametrize("as_text", [False, True], ids=["dict", "json-text"])
async def test_a_peers_build_result_is_masked_before_build_generated(tmp_path: Path, as_text: bool) -> None:
    """T1: the router selects the peer's success; what it emits holds the origin's placeholder and no value."""
    result: Any = json.dumps(_peer_build()) if as_text else _peer_build()

    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result=result)

    async with _two_nodes(remote, masker=_origin_masker(tmp_path)) as nodes:
        await _build(nodes)
    assert any(VALUE.encode() in frame for frame in nodes.peer_frames)  # premise: the peer sent the value in clear
    [payload] = _payloads(nodes, EventType.BUILD_GENERATED)
    assert payload["llm_output"] == f"wrote {MASKED} and {PEER_TEXT}"
    assert payload["file_changes"] == [{"path": "a.py", "content": f"KEY = '{MASKED}'\n"}]
    assert "turn_diff" not in payload  # the slice-2 gate stays: a peer's diff is about files on the peer's disk
    assert VALUE not in repr(nodes.events)


async def test_a_peers_error_is_masked_before_build_failure(tmp_path: Path) -> None:
    """T2: a failed peer build; the router joins the errors into the failure event."""
    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=False, error=f"denied for {VALUE}")

    async with _two_nodes(remote, masker=_origin_masker(tmp_path)) as nodes:
        await _build(nodes)
    assert any(VALUE.encode() in frame for frame in nodes.peer_frames)  # premise: the peer sent the value in clear
    [payload] = _payloads(nodes, EventType.BUILD_FAILURE)
    assert payload["error"] == f"no file blocks; denied for {MASKED}"
    assert VALUE not in repr(nodes.events)


async def test_a_withheld_build_is_a_build_failure_not_a_generated_build(tmp_path: Path) -> None:
    """T6: a pass that fails withholds the peer's build, and the router does not announce it as generated."""
    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result=_peer_build())

    async with _two_nodes(remote, masker=_failing_masker(tmp_path)) as nodes:
        await _build(nodes)
    assert _payloads(nodes, EventType.BUILD_GENERATED) == []
    [payload] = _payloads(nodes, EventType.BUILD_FAILURE)
    assert payload["error"] == f"no file blocks; {MASKING_FAILED_TEXT}"
    assert VALUE not in repr(nodes.events)


async def test_a_local_result_on_a_federated_bus_is_not_touched(tmp_path: Path) -> None:
    """T10: the mask sits at the ingress, so the local build's own objects reach the event."""
    own = {"file_changes": [{"path": "b.py", "content": "x = 1\n"}], "change_count": 1, "llm_output": "local"}

    def local(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id="origin-builder", success=True, result=own)

    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result=_peer_build())

    async with _two_nodes(remote, masker=_origin_masker(tmp_path), local=local) as nodes:
        await _build(nodes)
    [payload] = _payloads(nodes, EventType.BUILD_GENERATED)
    assert payload["file_changes"] is own["file_changes"] and payload["llm_output"] == "local"


# -- T11: a placeholder longer than the value it replaces ----------------------------------------------------------------


def _ingress(event: EventType, payload: dict[str, Any]) -> None:
    """The HXI stream's own check of one event: it raises where the stream would drop the event."""
    WSEventStreamHub(SimpleNamespace())._prepare_ingress({"type": event, "timestamp": 1.0, "data": payload})


@pytest.mark.parametrize("failed", [False, True], ids=["generated", "failure"])
@pytest.mark.parametrize("route", ["build", "design"])
async def test_a_result_that_outgrows_the_stream_when_masked_is_announced_as_a_failure(
    tmp_path: Path, route: str, failed: bool,
) -> None:
    """T11: a peer's text whose string in the event is at the stream's bound. The event is sent as it is while the
    origin does not know the value inside it; when it does, the longer placeholder would make the stream drop the
    event, so the router sends the failure event with constant text."""
    label = route.capitalize()
    generated, failure = EventType[f"{route.upper()}_GENERATED"], EventType[f"{route.upper()}_FAILURE"]
    field, lead = ("message", f"{label} failed: no file blocks; ") if failed else ("llm_output", "")
    text = "x" * (MAX_STRING_CHARS - len(lead) - len(SHORT)) + SHORT

    def remote(intent: IntentMessage) -> IntentResult:
        if failed:
            return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=False, error=text)
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result={"llm_output": text})

    async def last_event(registered: str) -> tuple[EventType, dict[str, Any], dict[str, Any]]:
        pending: dict[str, Any] = {}
        async with _two_nodes(remote, masker=_origin_masker(tmp_path / registered, registered)) as nodes:
            if route == "design":
                await design_router._run_design(DesignRequest(feature="f"), "id-1", nodes.runtime, pending)
            else:
                await build_router._run_build(BuildRequest(title="t", description="d"), "id-1", nodes.runtime)
        event, payload = nodes.events[-1]
        return event, payload, pending

    event, payload, pending = await last_event(VALUE)  # the control: nothing in the text is known here
    assert event == (failure if failed else generated) and payload[field] == lead + text
    assert bool(pending) is (route == "design" and not failed)
    _ingress(event, payload)
    with pytest.raises(WireValueError, match="wire_string_too_long"):  # premise: with the placeholder it is dropped
        _ingress(event, {**payload, field: payload[field].replace(SHORT, MASKED)})

    event, payload, pending = await last_event(SHORT)
    reason = build_router.RESULT_DOES_NOT_FIT
    assert event == failure
    assert payload == {f"{route}_id": "id-1", "message": f"{label} failed: {reason}", "error": reason}
    assert pending == {}
    _ingress(event, payload)


# -- T3, T4, T5, T13: one reply record at the generic ingress ---------------------------------------------------------------


async def test_every_field_a_peer_writes_is_masked_before_the_validator_reads_it(tmp_path: Path) -> None:
    """T3: a peer decides what each member holds, so each is masked, the ones typed as bool and float too."""
    seen: list[str] = []

    async def validate(result: IntentResult) -> bool:
        seen.append(repr(result))
        return True

    masker = _origin_masker(tmp_path)
    transport = _CannedTransport({
        "intent_id": f"i-{VALUE}", "agent_id": f"a-{VALUE}", "success": f"yes {VALUE}",
        "result": {"a": [{"b": VALUE}], "c": f"{VALUE} {PEER_TEXT}", "n": 3}, "error": f"e {VALUE}",
        "confidence": f"c {VALUE}", "extra": VALUE,
    })
    bridge = _bridge(
        "node-a", "node-b", transport, IntentBus(SignalManager()), secret_masker_fn=lambda: masker, validate_fn=validate,
    )
    outcome = await bridge.forward_intent(IntentMessage(intent="read_file"))
    [result] = outcome
    assert (result.intent_id, result.agent_id, result.success) == (f"i-{MASKED}", f"a-{MASKED}", f"yes {MASKED}")
    assert result.result == {"a": [{"b": MASKED}], "c": f"{MASKED} {PEER_TEXT}", "n": 3}
    assert (result.error, result.confidence) == (f"e {MASKED}", f"c {MASKED}")
    assert outcome.peers_admitted == 1 and len(seen) == 1 and VALUE not in seen[0]


def _nested(depth: int, leaf: str = VALUE) -> Any:
    value: Any = leaf
    for _ in range(depth):
        value = [value]
    return value


@pytest.mark.parametrize(("case", "body"), [
    ("failing-masker", {"text": VALUE}),
    ("value-in-a-key", {VALUE: 1}),
    ("past-the-depth-bound", _nested(40)),
    ("past-the-node-bound", [0] * 10_001 + [VALUE]),
    ("no-masker-yet", {"text": VALUE}),
    ("lookup-raises", {"text": VALUE}),
], ids=[
    "failing-masker", "value-in-a-key", "past-the-depth-bound", "past-the-node-bound", "no-masker-yet", "lookup-raises",
])
async def test_a_result_that_cannot_be_masked_is_withheld(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str, body: Any,
) -> None:
    """T4: a withheld result is a failure with constant text and local ids; no log line holds the value, and the
    peer's record says what the peer reported."""
    caplog.set_level(logging.DEBUG)
    masker = {"failing-masker": _failing_masker, "no-masker-yet": lambda _: None}.get(case, _origin_masker)(tmp_path)

    def lookup() -> SecretMasker | None:
        if case == "lookup-raises":
            raise RuntimeError(f"no masker, near {VALUE}")
        return masker

    trust = _Trust()
    transport = _CannedTransport({
        "intent_id": "i", "agent_id": f"a-{VALUE}", "success": True, "result": body, "error": None, "confidence": 0.9,
    })
    bridge = _bridge(
        "node-a", "node-b", transport, IntentBus(SignalManager()), secret_masker_fn=lookup, trust_network=trust,
    )
    intent = IntentMessage(intent="read_file")
    outcome = await bridge.forward_intent(intent)
    [result] = outcome
    assert (result.success, result.result, result.error) == (False, None, MASKING_FAILED_TEXT)
    assert (result.intent_id, result.agent_id, result.confidence) == (intent.id, "node-b:remote", 0.0)
    assert outcome.peers_admitted == 1  # the peer did admit the intent: only its text is withheld
    assert trust.outcomes == [("federation_peer:node-b", True)]
    assert "BF-1117: a federated result from node-b is withheld: " in caplog.text
    assert VALUE not in caplog.text


@pytest.mark.parametrize(("body", "lookup"), [
    ({"text": f"made {PEER_TEXT}", "n": [1, None, True]}, True),
    ({"deep": _nested(40, "x"), "flat": [0] * 10_001}, True),
    ({"text": VALUE}, False),
], ids=["peer-placeholder", "past-the-bounds-and-clean", "no-lookup"])
async def test_a_result_that_needs_no_mask_passes_unchanged(tmp_path: Path, body: Any, lookup: bool) -> None:
    """T5: without a hit nothing is rewritten or lost, past the masker's bounds too. ``no-lookup``: a bridge built
    without a masker lookup (no runtime) masks nothing, as every AD-1337 seam does for a holder without a masker."""
    masker = _origin_masker(tmp_path)
    kwargs: dict[str, Any] = {"secret_masker_fn": lambda: masker} if lookup else {}
    transport = _CannedTransport({
        "intent_id": "i", "agent_id": "a", "success": True, "result": body, "error": "note", "confidence": 0.5,
    })
    bridge = _bridge("node-a", "node-b", transport, IntentBus(SignalManager()), **kwargs)
    [result] = await bridge.forward_intent(IntentMessage(intent="read_file"))
    assert (result.intent_id, result.agent_id, result.success) == ("i", "a", True)
    assert (result.result, result.error, result.confidence) == (body, "note", 0.5)


@pytest.mark.parametrize("has_lookup", [False, True], ids=["no-lookup", "lookup"])
async def test_the_peers_record_follows_the_validator_unless_the_result_is_withheld(
    tmp_path: Path, has_lookup: bool,
) -> None:
    """T13: the validator may change the result it is given, and the peer's record is made from the result after it;
    only a withheld result (T4) is recorded as the peer reported it."""
    async def validate(result: IntentResult) -> bool:
        result.success = False
        return True

    masker = _origin_masker(tmp_path)
    kwargs: dict[str, Any] = {"secret_masker_fn": lambda: masker} if has_lookup else {}
    trust = _Trust()
    bridge = _bridge(
        "node-a", "node-b", _CannedTransport({"success": True, "result": "ordinary"}), IntentBus(SignalManager()),
        trust_network=trust, validate_fn=validate, **kwargs,
    )
    [result] = await bridge.forward_intent(IntentMessage(intent="read_file"))
    assert result.success is False and trust.outcomes == [("federation_peer:node-b", False)]


# -- T7, T12: the directed ingress --------------------------------------------------------------------------------------


@pytest.mark.parametrize("fails", [False, True], ids=["masked", "withheld"])
async def test_a_directed_reply_and_its_metadata_are_masked_or_withheld(tmp_path: Path, fails: bool) -> None:
    """T7: ``forward_direct_message`` through two bridges: the body and the DM metadata carried beside it."""
    seen: list[str] = []

    async def validate(result: IntentResult) -> bool:
        seen.append(repr(result))
        return True

    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(
            intent_id=intent.id, agent_id=PEER_AGENT, success=True, result={"text": f"hello {VALUE} {PEER_TEXT}"},
            metadata={DM_REPLY_METADATA_KEY: {"v": 1, "entries": [["k", VALUE]]}},
        )

    masker = (_failing_masker if fails else _origin_masker)(tmp_path)
    intent = IntentMessage(intent="direct_message", params={"text": "status?"}, target_agent_id=PEER_AGENT)
    async with _two_nodes(remote, masker=masker, validate_fn=validate) as nodes:
        result = await nodes.bridge.forward_direct_message("node-b", intent)
    assert any(VALUE.encode() in frame for frame in nodes.peer_frames)  # premise: the peer sent the value in clear
    assert (result.intent_id, result.agent_id) == (intent.id, PEER_AGENT)
    if fails:
        assert (result.success, result.result, result.error) == (False, None, MASKING_FAILED_TEXT)
        assert result.metadata == {} and seen == []
    else:
        assert (result.success, result.error) == (True, None)
        assert result.result == {"text": f"hello {MASKED} {PEER_TEXT}"}
        assert result.metadata == {DM_REPLY_METADATA_KEY: {"v": 1, "entries": [["k", MASKED]]}}
        assert len(seen) == 1 and VALUE not in seen[0]


@pytest.mark.parametrize("case", ["an-id", "past-a-bound"])
async def test_a_directed_reply_the_mask_makes_invalid_is_withheld(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str,
) -> None:
    """T12: the reply passes the directed checks as the peer sent it. A placeholder in its agent id, or one that
    makes its text longer than the directed bound, makes it a record those checks refuse: it is withheld."""
    seen: list[str] = []

    async def validate(result: IntentResult) -> bool:
        seen.append(repr(result))
        return True

    text = "x" * (_DIRECTED_RESULT_MAX_STRING_CHARS - len(SHORT)) + SHORT

    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result={"text": text})

    masker = _origin_masker(tmp_path, PEER_AGENT if case == "an-id" else SHORT)
    intent = IntentMessage(intent="direct_message", params={"text": "status?"}, target_agent_id=PEER_AGENT)
    async with _two_nodes(remote, masker=masker, validate_fn=validate) as nodes:
        result = await nodes.bridge.forward_direct_message("node-b", intent)
    assert (result.success, result.result, result.error) == (False, None, MASKING_FAILED_TEXT)
    assert (result.intent_id, result.agent_id) == (intent.id, PEER_AGENT) and seen == []
    assert "withheld: the mask changed an id or passed a bound" in caplog.text


# -- T8, T9: the wiring --------------------------------------------------------------------------------------------------


async def _organized(node_id: str, peer: str, bus: IntentBus, nats: MockNATSBus, **kwargs: Any) -> Any:
    return await fleet_organization_module.organize_fleet(
        config=SystemConfig(
            federation=FederationConfig(
                enabled=True, node_id=node_id, peers=[PeerConfig(node_id=peer, address="tcp://127.0.0.1:65530")],
                forward_timeout_ms=2_000, gossip_interval_seconds=100.0, validate_remote_results=False,
            ),
            scaling=ScalingConfig(enabled=False), utility_agents=UtilityAgentsConfig(enabled=False),
            medical=MedicalConfig(enabled=False), self_mod=SelfModConfig(enabled=False),
        ),
        pools={}, pool_groups=PoolGroupRegistry(), escalation_manager=SimpleNamespace(), intent_bus=bus,
        trust_network=SimpleNamespace(), llm_client=SimpleNamespace(), build_pool_intent_map_fn=dict,
        find_consensus_pools_fn=set, build_self_model_fn=lambda: NodeSelfModel(node_id=node_id),
        validate_remote_result_fn=None, attachment_resolver_fn=None, nats_bus=nats, **kwargs,
    )


async def test_fleet_organization_hands_the_lookup_to_the_bridge(tmp_path: Path) -> None:
    """T8: two nodes built by ``organize_fleet`` over one NATS bus; the origin's broadcast returns masked text."""
    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result=f"out {VALUE}")

    masker = _origin_masker(tmp_path)
    origin_bus, peer_bus = IntentBus(SignalManager()), IntentBus(SignalManager())
    peer_bus.subscribe(PEER_AGENT, _answering(remote), ["build_code"])
    nats = MockNATSBus()
    await nats.start()
    nodes: list[Any] = []
    try:
        nodes.append(await _organized("node-a", "node-b", origin_bus, nats, secret_masker_fn=lambda: masker))
        nodes.append(await _organized("node-b", "node-a", peer_bus, nats))
        [result] = await origin_bus.broadcast(IntentMessage(intent="build_code"))
    finally:
        for node in reversed(nodes):
            await node.federation_bridge.stop()
            await node.federation_transport.stop()
        await nats.stop()
    assert (result.agent_id, result.success, result.result) == (PEER_AGENT, True, f"out {MASKED}")


async def test_the_runtime_hands_fleet_organization_a_lookup_of_its_own_masker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T9: a real runtime. The lookup answers None while the fleet is organized (the masker is built later in
    startup) and the runtime's one masker once it has started."""
    from probos.cognitive.llm_client import MockLLMClient
    from probos.runtime import ProbOSRuntime

    received: list[tuple[Callable[[], Any], Any]] = []
    delegate = fleet_organization_module.organize_fleet

    async def recording(**kwargs: Any) -> Any:
        lookup = kwargs["secret_masker_fn"]
        received.append((lookup, lookup()))
        return await delegate(**kwargs)

    monkeypatch.setattr(fleet_organization_module, "organize_fleet", recording)
    runtime = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path / "data", llm_client=MockLLMClient())
    await runtime.start()
    try:
        [(lookup, early)] = received
        assert early is None
        assert isinstance(runtime.secret_masker, SecretMasker) and lookup() is runtime.secret_masker
    finally:
        await runtime.stop()
```

### Q-17: `src/probos/routers/build.py` (v2, F1; base `:357-359`, the measure takes the event's type)

SEARCH:
```python
def _stream_frame_bytes(data: dict[str, Any]) -> int | None:
    """AD-1332 S2 (#1535): the UTF-8 bytes of the largest frame the HXI event stream can publish for a
    ``build_generated`` event holding ``data``, measured as the stream measures one (``ws_event_stream``: its public
```
REPLACE:
```python
#: BF-1117 (#2238): what a failure event says when the event stream would drop the event that holds the result.
RESULT_DOES_NOT_FIT = "the result does not fit the HXI event stream"


def _stream_frame_bytes(data: dict[str, Any], event: EventType = EventType.BUILD_GENERATED) -> int | None:
    """AD-1332 S2 (#1535): the UTF-8 bytes of the largest frame the HXI event stream can publish for an ``event``
    (``build_generated`` by default) holding ``data``, measured as the stream measures one (``ws_event_stream``: its public
```

### Q-18: `src/probos/routers/build.py` (v2, F1; base `:367`)

SEARCH:
```python
            "type": EventType.BUILD_GENERATED.value,
```
REPLACE:
```python
            "type": event.value,
```

### Q-19: `src/probos/routers/build.py` (v2, F1; base `:416-417`, the guard goes before `_run_build`)

SEARCH:
```python
async def _run_build(
    req: BuildRequest,
```
REPLACE:
```python
def event_reaches_stream(rt: Any, event: EventType, data: dict[str, Any]) -> bool:
    """BF-1117 (#2238): False when ``rt``'s intent bus forwards to peers and the HXI event stream would drop ``event``.

    A peer's result is masked on receipt, and a placeholder can be longer than the value it replaces, so a text that
    fitted when the peer sent it can pass a bound of the stream, which then drops the whole event. The caller sends a
    failure with constant text instead. On a bus that does not forward nothing is measured and the answer is True.
    """
    if rt.intent_bus.forwards_to_peers is False:
        return True
    from probos.ws_event_stream import MAX_FRAME_BYTES

    size = _stream_frame_bytes(data, event)
    if size is not None and size <= MAX_FRAME_BYTES:
        return True
    logger.warning(
        "BF-1117: the event stream would drop the %s event; a failure with constant text is sent instead", event.value,
    )
    return False


async def _run_build(
    req: BuildRequest,
```

### Q-20: `src/probos/routers/build.py` (v2, F1; base `:479-484`, the joined errors)

SEARCH:
```python
            rt.emit_event(EventType.BUILD_FAILURE, {
                "build_id": build_id,
                "message": f"Build failed: {error_msg}",
                "error": error_msg,
            })
            return
```
REPLACE:
```python
            failure = {
                "build_id": build_id,
                "message": f"Build failed: {error_msg}",
                "error": error_msg,
            }
            if not event_reaches_stream(rt, EventType.BUILD_FAILURE, failure):
                failure.update(message=f"Build failed: {RESULT_DOES_NOT_FIT}", error=RESULT_DOES_NOT_FIT)
            rt.emit_event(EventType.BUILD_FAILURE, failure)
            return
```

### Q-21: `src/probos/routers/build.py` (v2, F1; base `:510-511`, the generated event is built first)

SEARCH:
```python
        rt.emit_event(EventType.BUILD_GENERATED, _with_turn_diff(result_data, rt, {
            "build_id": build_id,
```
REPLACE:
```python
        generated = _with_turn_diff(result_data, rt, {
            "build_id": build_id,
```

### Q-22: `src/probos/routers/build.py` (v2, F1; base `:520-523`, and sent when the stream takes it)

SEARCH:
```python
        }))

    except Exception as e:
        logger.warning("Build pipeline failed: %s", e, exc_info=True)
```
REPLACE:
```python
        })
        if not event_reaches_stream(rt, EventType.BUILD_GENERATED, generated):
            rt.emit_event(EventType.BUILD_FAILURE, {
                "build_id": build_id,
                "message": f"Build failed: {RESULT_DOES_NOT_FIT}",
                "error": RESULT_DOES_NOT_FIT,
            })
            return
        rt.emit_event(EventType.BUILD_GENERATED, generated)

    except Exception as e:
        logger.warning("Build pipeline failed: %s", e, exc_info=True)
```

### Q-23: `src/probos/routers/design.py` (v2, F1; base `:108-110`, a local import, as `approve_design` imports `_run_build`)

SEARCH:
```python
        from probos.types import IntentMessage
        intent = IntentMessage(
            intent="design_feature",
```
REPLACE:
```python
        from probos.routers.build import RESULT_DOES_NOT_FIT, event_reaches_stream
        from probos.types import IntentMessage
        intent = IntentMessage(
            intent="design_feature",
```

### Q-24: `src/probos/routers/design.py` (v2, F1; base `:132-137`, the joined errors)

SEARCH:
```python
            rt.emit_event(EventType.DESIGN_FAILURE, {
                "design_id": design_id,
                "message": f"Design failed: {error_msg}",
                "error": error_msg,
            })
            return
```
REPLACE:
```python
            failure = {
                "design_id": design_id,
                "message": f"Design failed: {error_msg}",
                "error": error_msg,
            }
            if not event_reaches_stream(rt, EventType.DESIGN_FAILURE, failure):
                failure.update(message=f"Design failed: {RESULT_DOES_NOT_FIT}", error=RESULT_DOES_NOT_FIT)
            rt.emit_event(EventType.DESIGN_FAILURE, failure)
            return
```

### Q-25: `src/probos/routers/design.py` (v2, F1; base `:160-167`, the generated event is built first)

SEARCH:
```python
        # Store proposal for later approval
        pending_designs[design_id] = {
            "proposal": proposal,
            "build_spec": proposal.get("build_spec", {}),
        }

        rt.emit_event(EventType.DESIGN_GENERATED, {
            "design_id": design_id,
```
REPLACE:
```python
        generated = {
            "design_id": design_id,
```

### Q-26: `src/probos/routers/design.py` (v2, F1; base `:178-181`, stored and sent when the stream takes it)

SEARCH:
```python
        })

    except Exception as e:
        logger.warning("Design pipeline failed: %s", e, exc_info=True)
```
REPLACE:
```python
        }
        if not event_reaches_stream(rt, EventType.DESIGN_GENERATED, generated):
            rt.emit_event(EventType.DESIGN_FAILURE, {
                "design_id": design_id,
                "message": f"Design failed: {RESULT_DOES_NOT_FIT}",
                "error": RESULT_DOES_NOT_FIT,
            })
            return

        # Store proposal for later approval
        pending_designs[design_id] = {
            "proposal": proposal,
            "build_spec": proposal.get("build_spec", {}),
        }

        rt.emit_event(EventType.DESIGN_GENERATED, generated)

    except Exception as e:
        logger.warning("Design pipeline failed: %s", e, exc_info=True)
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2238 (YYYY-MM-DD), BF-1117 -- a federated peer's result is masked with this ship's masker on receipt, or withheld.**
- **Cause.** The federation bridge handed a peer's result on exactly as the peer made it. The peer masks with its own masker, which does not know a value only this ship registered, so such a value inside a peer's build result reached the `build_generated` event, and a peer's error the `build_failure` event, in clear.
- **Change.** `FederationBridge` masks the whole reply record (ids, result, error and the DM metadata) with the runtime's masker before it builds an `IntentResult`, on the generic and the directed path. A result is withheld as a failure ("tool output withheld: secret masking failed") when the pass fails, when a known value is left in a key or past the masker's bounds, when the mask makes a directed reply invalid, or when startup has not built the masker yet. The masker reaches the bridge as a lookup through `organize_fleet`. A placeholder can be longer than the value it replaces, so on a ship with federation wired the build and design routers send a failure with constant text where the HXI event stream would drop the event. No wire format and no public type changes. Tests: `tests/test_bf1117_federation_ingress_masks_peer_results.py`. Contract `prompts/bf-1117-federation-ingress-masks-peer-results.md`.
- **Not in this item.** The provenance of a peer's result: a federation-wired ship still gets no turn diff in `build_generated`, because a result does not name its node.
- **The Captain sees.** Nothing on a single ship (federation is off by default). On a federated one, a peer's text shows `<secret:NAME>` where this ship knows a value, and a build or design too large for the event stream is reported as a failure instead of never appearing.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2238 -- BF-1117: a peer's text is masked by the ship that receives it (YYYY-MM-DD, #2238)
- **The rule.** Each ship masks what it receives from a peer with its own masker, at the federation bridge, before anything local reads it; the peer's masking is not relied on, because only the receiver knows its own values. A result that cannot be masked whole is withheld as a failure, never passed on as a success, and for such a result the peer's outcome record keeps what the peer reported.
- **A lookup that answers nothing withholds.** The bridge is built before the masker. A bridge with a masker lookup that gives None, or that raises, withholds the result; only a bridge built without any lookup (a test) passes text on as it came.
- **Why at the bridge.** A broadcast's results have many readers; the bridge is the one place that knows the data is a peer's.
- **A mask can lengthen a text.** A bound is checked again by whoever owns it: the bridge for a directed reply's record, the build and design routers for the event stream, on a ship whose bus forwards to peers.
- **What it does not settle.** Provenance. A peer's turn diff describes the peer's disk, so the gate of #1535 slice 2 stays until a result names the node it came from.

```

## 10. PR body paragraph

> **BF-1117 (#2238): a federated peer's result is masked on receipt.** A peer masks its output with its own masker, which does not know a value only this ship registered, so such a value inside a peer's build result reached the `build_generated` event in clear. The federation bridge now masks the whole reply record with the receiving runtime's masker before it builds the result, on the generic and the directed path, and withholds the result as a failure when the pass fails, when a known value is left in a key or past the masker's bounds, when the mask makes a directed reply invalid, or when startup has not built the masker yet. A placeholder can be longer than the value it replaces, so on a runtime whose bus forwards to peers the build and design routers measure their event and send a failure with constant text where the HXI stream would drop it. No federation wire format, no public type and no dependency changes; federation is off by default and a single ship's events are unchanged. Two frozen method hashes in `tests/test_ad1123_bounded_federation_relay.py` are re-pinned with their reasons. The slice-2 gate of #1535 stays: a mask does not say which ship's disk a turn diff describes. The tests run the production JSON codec, two bridges, the intent bus and the two routers; each mutant of the contract's table is detected. Refs #1535. Refs #2238.

## 11. What this does not change

- `IntentResult`, `ToolResult`, `SecretMasker` and every wire payload; the producer side (`_serialize_directed_result`, `_handle_intent_request`).
- `_with_turn_diff`'s gate and its debug line; `run_build`'s own return.
- Other peer data the bridge receives (inbound intents, gossip, chains, transfers, relays) and #2072's episode source.
- The request's own `description`, which `build_generated` carries as the Captain typed it (`routers/build.py:513`): local text, not a peer's.
- **Shared files:** the four tracker files, by top insertion; regenerate the ledger pair after any merge.
- What a single ship's build and design routers send, and the event stream's bounds.
- **Follow-up 2 (v2), for #1820, text:** "On a ship without federation, a build or design whose event passes a bound of the HXI event stream (for example an `llm_output` over 65,536 characters) is dropped with a log line only: the Captain sees the progress row and never a result. BF-1117 announces a failure for it when federation is wired; `event_reaches_stream` in `routers/build.py` can do the same everywhere, which changes what `tests/test_ad1332_s2_turn_net_diff.py` T37 `no-room` and T39 `event-refused` pin. Reach: ordinary. Severity P2, not a regression of BF-1117. By reading; not executed."
- **Follow-up 1, for the orchestrator to file (or to carry on #2072), text:** "A result does not name the node it came from. The federation bridge should set a mark that only it writes (`IntentResult.metadata`, naming the peer node), and `_with_turn_diff` should read the selected result's mark instead of `forwards_to_peers`, so a local build on a federation-wired ship keeps its turn diff and a peer's is either left out or labelled with its node. Decide with #2072, which needs the same mark for an episode's source. Reach: federation wired, native build. Severity P3: an additive field is missing in a non-default setup; nothing is exposed."

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#2238`, so `scripts/gen_ad_ledger.py` reads neither as an entry head (`parse_entry_lines`). No roadmap row (as BF-1105 and BF-1106). No new AD.

## 13. Acceptance criteria

- [ ] `hashes.py` printed the two current values at C0; every Q block applied, each SEARCH matched once, both placeholders replaced.
- [ ] The new file collects the counted nodes and passes; F1 and F2 green on the staged tree.
- [ ] The mutants give section 6's cells; the campaign recorded.
- [ ] `git diff` of `_with_turn_diff` changes only docstring and comment lines; of `test_ad1332_s2_turn_net_diff.py` only T68's docstring; of `test_ad1123_bounded_federation_relay.py` only the two hashes and their comments.
- [ ] No other file under `src/`, `scripts/` or `tests/` changed; no wire payload or public type changed.
- [ ] F3 green; `gen_ad_ledger.py --check` current; `DECISIONS.md` after C2 is the base with one entry inserted.
- [ ] The one full canonical broad gate is green on the reviewed tree.
- [ ] The follow-ups of section 11 have an owner before #2238 is finished.
- [ ] All added text ASCII; the text rules of the header hold.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** Single responsibility: the bridge owns its ingress, the masker owns masking. Dependency inversion: a narrow lookup is injected, no runtime reference. Demeter: only public functions of `secret_masking` are used across the module boundary. DRY: the MCP client's pair of functions, no second walker. Exceptions: the data-integrity tier; a failure withholds, visibly. Configuration: none added. Tests: happy, failure, boundary (depth, nodes, key) and absent-masker cases; typed; order-independent; no shared mutable state. The test file calls the codec's `_serialize` and `_deserialize`, the production functions under test, and `_run_build`, as `test_ad1332_s2_turn_net_diff.py:2584` does.

**Counts for the build script:** 28 `Q-` headings in document order (Q-1 to Q-26, Q-K1, Q-K2): 27 SEARCH/REPLACE blocks and 1 new file (Q-16). Blocks per file: `bridge.py` 7, `fleet_organization.py` 2, `runtime.py` 2, `routers/build.py` 7 (Q-12, Q-17 to Q-22), `routers/design.py` 4 (Q-23 to Q-26), `test_ad1332_s2_turn_net_diff.py` 1, `test_ad1123_bounded_federation_relay.py` 2, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 8; C2 4. Placeholders: 2 (`<AST_...>`) and the date in C2 (2). New nodes 27; mutants 17; scripts outside the repository 1. `routers/build.py` changes in code, not only in comment.

## 14. Verified Against Codebase (2026-12-23; main `d120cd426`; v2's rows at `4feda6493`, this worktree)

```
v2:
src/probos/ws_event_stream.py:32-40,140-153      MAX_FRAME_BYTES, MAX_STRING_CHARS 65,536; the string check
ws_event_stream.py:416-445,464-481               one refused value drops the whole event; ingress detaches the data
src/probos/routers/build.py:357-374,473-484,510-528   the measure; the joined errors; the generated event; the exception path
src/probos/routers/design.py:108-137,157-186     the same shape; the pending design is stored before the event is sent
src/probos/federation/bridge.py:59-61,107-110    the id formats (no "<" or ":"); the directed string and error bounds
bridge.py:668-757                                _detach_serialized_directed_result: keys, id formats, error, strings, nodes
src/probos/watch_rotation.py:190,219             the build_failure trigger
src/probos/event_persistence.py:59               DESIGN_GENERATED is durable
ui/src/store/useStore.ts:3905-3917,4200-4207     a failure event's message is shown and the progress row cleared
tests/test_ad1332_s2_turn_net_diff.py:1101-1213  T37 and T39: a bus that does not forward still sends a refused event
tests/test_ad1195_durable_producers.py:151-161; tests/test_ad1270_night_orders_triggers.py:52   the two emit scans
v1:
src/probos/federation/bridge.py:29-30            the two import lines (Q-1)
bridge.py:924-948                                _serialize_directed_result: six keys plus the DM metadata key
bridge.py:1006-1051                              constructor; identity_exchange last keyword (Q-2); :1034-1035 (Q-3)
bridge.py:1243-1274                              admitted counters; remote_results; IntentResult from rr (Q-4); validator; outcome record (Q-5)
bridge.py:1284-1309                              _directed_error: ids checked or taken from the intent, constant error, confidence 0.0
bridge.py:1429-1466                              directed reply: detach, finalize, two id checks (Q-7), IntentResult, metadata put back
bridge.py:1467-1489                              the directed validator, after the build
bridge.py:1781-1790                              producer side of the generic reply: the six members
bridge.py:2298-2334                              _record_zmq_peer_outcome: record_outcome(record_id, success=..., weight=..., intent_type=..., source=...)
src/probos/security/secret_masking.py:50-51,58   bounds 32 and 10,000; MASKING_FAILED_TEXT
secret_masking.py:206-213,216-231                secret_masker_of; mask_route_result (logs labels; ToolResult(error=...) on failure)
secret_masking.py:255-267                        residue_after_masking: complete JSON text; failed when it cannot be built
secret_masking.py:460-496,540-566                mask_result: catches every Exception; _map_strings: keys never rewritten, bounds
secret_masking.py:41-42; tools/protocol.py:80-91 imports credential_store and tools.protocol; ToolResult(output, error, duration_ms, metadata)
src/probos/integrations/mcp_bridge/client.py:31-61   the same pair of functions on an MCP reply
src/probos/integrations/mcp_bridge/registration.py:133   lambda: secret_masker_of(runtime)
src/probos/startup/fleet_organization.py:11,140-141,334-345   Callable imported; the keyword's place (Q-8); the construction (Q-9)
src/probos/runtime.py:3035-3036,3051-3069        phase 3 import (Q-10) and call (Q-11)
src/probos/startup/finalize.py:997-1037,6223     _wire_secret_masker: None for a double without a store; built in finalize_startup
src/probos/mesh/intent.py:1020-1029,1518-1552    forwards_to_peers; remote results extended, any exception caught
src/probos/routers/build.py:377-413              _with_turn_diff: gate :388, debug :389 (Q-12 leaves both)
build.py:465-484,495-520                         selection of the first success; joined errors; string decoder; the event
src/probos/types.py:77-104,1160-1169             IntentResult has no origin field; FederationMessage
src/probos/config.py:2488,2494                   enabled False; validate_remote_results True
src/probos/federation/transport.py:72-98,297-320 the constructor holds no socket; _serialize / _deserialize
src/probos/federation/mock_transport.py:48-78,141-166,203-226   in-line delivery; the reply queue by source node
tests/test_ad1123_bounded_federation_relay.py:1821-1832,1912-1927,2065-2092   the two hashes; the hash function; the worktree-diff guard
tests/test_ad731a_1c_auto_resolve.py:324-378     constructor source contract; no runtime reference on the bridge
tests/test_ad1332_s2_turn_net_diff.py:2529-2613  T68, T69 (the gate's pins); :2535 (Q-13)
tests/test_ad1337_secret_masking.py:69-96        _no_builtin_env, _store, _masker (reused as test_ad1337_per_run.py:76 does)
tests/test_ad1197_envelope_wiring.py:345-370     a real runtime with a recording organize_fleet (T9's form)
tests/test_ad730_4_directed_federated_vision_dm.py:321-355   organize_fleet on MockNATSBus (T8's form)
tests/test_bf799_federation_carriage.py:75-98    two started bridges, a directed hop (T7's form)
pyproject.toml:33,194                            pyzmq is a dependency; asyncio_mode = "auto"
PROGRESS.md:1-2; DECISIONS.md:11-12              the two tracker anchors, one occurrence each
.github/agents/orchestrator.agent.md:176,181,196 Broad-gate currency; Selected gate status: not in effect; Gate workers
```

## 15. Absence Verified (2026-12-23)

```
A1  CLAIM: only two places build an IntentResult from a peer's data
    RUN:   grep -rnE "IntentResult\(" over src/probos/federation, mesh, startup, runtime.py, mobility.py, integrations, ward_room, routers, channels
    FOUND: federation/bridge.py:1251, :1302 (_directed_error, constants), :1452; mesh/intent.py:652,1231,1265,1902,2424; runtime.py:5792
    HOLDS: yes. mesh/intent.py:2424 (_deserialize_result) reads this ship's own agents' replies on its NATS subjects, not a federation message
A2  CLAIM: forward_direct_message has no caller in src/
    RUN:   grep -rnE "forward_direct_message" src tests --include=*.py
    FOUND: src: bridge.py:1311 (the definition) only; the rest are tests
    HOLDS: yes
A3  CLAIM: more readers than the build router get remote results
    RUN:   grep -rnE "\.broadcast\(" src/probos --include=*.py
    FOUND: runtime.py:4681,4903; tools/adapters.py:87; agentic_dispatch.py:1659,1661; web_agents.py:341; organizer_agents.py:63;
           stored_list.py:49; design.py:118; vitals_monitor.py:407; perception.py:257; system.py:593 and build.py:465
    HOLDS: yes (federated defaults to True, mesh/intent.py:1299)
A4  CLAIM: production gives the bridge no trust network and no Hebbian map
    RUN:   Read fleet_organization.py:334-345 (the one construction in src/); grep for "bridge\._" writes in startup and runtime.py
    FOUND: neither keyword is passed; no later assignment
    HOLDS: yes
A5  CLAIM: the new names collide with nothing
    RUN:   grep -rnE "secret_masker_fn|BF-1117|_mask_received|masked_on_receipt|test_bf1117|federation_result\b" over src, tests, prompts, docs, PROGRESS.md, DECISIONS.md
    FOUND: none
    HOLDS: yes
A6  CLAIM: no census or fixture keys these three product files in a way the change breaks
    RUN:   grep -rnE "routers/build\.py|fleet_organization|federation/bridge" over tests/fixtures, scripts, config; the same names in tests/*.py
    FOUND: fixtures, scripts, config: none; tests: the frozen hashes (Q-14, Q-15), test_ad1428_s2_credit_census.py:87 (counts record_outcome
           calls in bridge.py, unchanged), test_ad1156_plan_mode_learning.py:954,960 (a dict literal, unchanged), test_ad731a_1c (constructor, F1)
    HOLDS: yes
A7  CLAIM: no module that secret_masking imports leads back to probos.federation at import time
    RUN:   grep for top-level "from probos.federation" in src/probos; top-level imports of credential_store.py, command_env.py, crew_scope.py,
           execution/isolation.py, execution/workspace.py, probos/admission/*.py
    FOUND: importers of probos.federation at module level: routers/ard.py, federation_attachments.py, system.py, startup/federation_telemetry.py
           and the package itself; none is in the chain read
    HOLDS: as far as read (agent_stop.py imports tools.protocol and types only, identity_service.py nothing of probos at module level);
           F1's collection proves it, and a cycle is a hard stop
A8  CLAIM: only the build and design routers put a federated broadcast's result text on the HXI event stream (v2)
    RUN:   grep -nE "\.broadcast\(" over src/probos/**/*.py, and the callers' handling of the results read
    FOUND: the sites of A3. The tool adapters and organizer agents return the text to a caller; vitals_monitor, perception and system.py read
           success or a count. runtime.py:4681 reaches decomposer.py:1083, whose node_complete data holds IntentResult objects; the stream
           refuses those already, because IntentResult.timestamp is a datetime (types.py:87) and detach_json_value has no case for one
           (ws_event_stream.py:171-212)
    HOLDS: as far as read; it is a listed reading for round 2
A9  CLAIM: no test drives the two routers' runs with a bus double that lacks forwards_to_peers (v2)
    RUN:   grep -nE "_run_build\(|_run_design|api/build/submit|api/design/submit" over tests
    FOUND: test_ad1332_s2_turn_net_diff.py (each double sets it, or a real IntentBus); test_builder_api.py and test_architect_api.py (a real
           runtime); test_architect_agent.py:588-599 (source text); test_bf896 has its own _run_build
    HOLDS: yes
```

**Not verified (no execution while drafting):** that the new nodes pass and the mutants give section 6's cells; the two new hashes (computed at C1); the time of any command; whether any broadcast is forwarded between startup phase 3 and the masker's construction (D2a makes such a result a withheld failure, so the cost is availability, not exposure); the reviewer's probe files (reading `G:\tmp\review-ad1332s2-r9` was denied; the evidence is quoted from #2238's body).
## 16. Prior Art and Blind Spots

- **Internal.** AD-1337 S4's MCP reply mask (`client.py:31-61`), the same trust boundary for another carrier: adopted, with its residue check. AD-1337 S3's `mask_route_result`: adopted for the pass and its label log. BF-1043 (#2072, `821f979b8`): the bridge already replaces a peer's `from` at the same ingress; it stays the home of provenance. AD-1332 slice 2, section 2f: the gate this item leaves in place.
- **External** (2026-12-23; one search, its summaries only, no page fetched). [Sim, secret provenance](https://sim-dev.ilchat.mss.illinois.edu/blog/secret-provenance): exact-value matching against a registry, and a payload withheld when it cannot be decided: the same policy as D3. [A DEV article on tool output redaction](https://dev.to/hex_tracker/redaction-fails-open-whitelist-your-mcp-tools-output-instead-3mpn): prefer an allow-list of fields; considered, not adopted (an agent's result has no fixed schema). `docs/research/reference-projects.md` lists no project on masking or federation; none examined.
- **Blind spots, each decided.** (1) A masking failure must not lower the peer's record: D3, M6. (2) The interval before the masker exists: D2a, M4. (3) A withheld result of an intent with side effects reads as a failure though the peer may have done the work: `peers_admitted` still says it was admitted, and the text says withheld; the same limit as every AD-1337 seam. (4) A known value equal to a member name (for example `llm_output` as a password) withholds every peer result: accepted, visible in the log. (5) A JSON-text result whose escapes the masker does not know (`\u0041` for a plain letter) would be decoded by the router into the value; a ProbOS peer writes `json.dumps` forms, which are covered (`secret_masking.py:136-137`): considered, no change. (6) Results past the masker's bounds without a hit must still pass: T5. (7) The mask runs on the event loop, as the tool executor's does; it runs only for a federated reply: accepted; round 1's reviewer measured a mean of 0.315 ms for a clean 64-KiB record on its host. (8, v2) A mask lengthens text, so any bound checked before it or after it by another owner can be passed: D3 for the directed record, D7 for the stream; the total JSON size of a directed reply is a bound of the wire the reply has already left, and is not checked again.
