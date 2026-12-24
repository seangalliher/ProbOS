# BF-1125 (#2246): the browser tool's visual checks read the vision model's reply from the field it is in

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (v2: round 1's finding F1, a JSON reply without a yes or no lost the model's words; decision D3: the parser reports them)
**Status:** v2, ready to build. What was executed while drafting is stated once, at the end of section 6. **Owning issue:** #2246 (BF-1125). The authored part of each commit body ends with `Refs #1820.`, `Refs #2246.` (`#2246` last); only the repository's standing attribution trailer follows them.
**Base:** main `aa6cc8a6f` (the merge of #2245). Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** BF-1125, allocated by the orchestrator (2026-12-24 00:37Z; highest BF-1124 in issue titles, BF-1123 in git). No new AD.
**Decision:** read both replies with the existing `probos.types.llm_response_text` (consult `nextitem3`, 2026-12-24).
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR. No flake-record commit.
**Size:** product `tools/browser/actions.py` and `tools/browser/compute_use.py`; the stand-in client of two test files; one new test file. Blocks, nodes, mutants and paths are counted once, at the end of section 13.
**Text:** all new text is ASCII. No added prose line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); tracker and commit text hold none of the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

`action_verify` (`src/probos/tools/browser/actions.py:1299`) and `action_compute_use_click` (`src/probos/tools/browser/compute_use.py:213`) read the vision model's reply as `getattr(response, "text", "") or ""`. An `LLMResponse` has `content` and no `text` (`src/probos/types.py:338-377`), so with any real client both read "".

- **`verify`.** It always answers `{"ok": None, "observation": "empty vision response", "skipped_reason": None}` and emits `BROWSER_VERIFY_OBSERVED` with `ok: None`. With no `skipped_reason` that looks like a check that ran.
- **An outage looks the same.** `OpenAICompatibleClient.complete` does not raise when the tier fails: it returns `content=""` with `error` set (`llm_client.py:1878-1992`, `:2066` on). The handler's `except` branch, which names `vision_unavailable`, is therefore not reached by an outage.
- **The token budget.** `verify` asks for 300 tokens. That overrides the tier's own setting, because the client applies `llm_max_tokens_vision` only to a request left at the default 2048 (`llm_client.py:1669-1671`). `config/system.yaml:92` sets 8192 for this tier, and commit `28784471e` says why: with `qwen3.6:27b` even 2048 tokens went to reasoning and the content stayed empty. Repairing the field alone would probably leave `verify` without a verdict on that model.
- **A JSON reply without a yes or no loses its words (F1 of round 1).** Once a real reply reaches `_parse_verify_response` (`actions.py:1135-1162`), `{"description": "The page is a login screen"}` or `{"ok": "uncertain", "details": "..."}` comes back as `ok: None` with an empty observation and no `skipped_reason`: neither a verdict nor what the model said. A reply written on the code-fence line itself comes back empty too, because the parser drops every line that starts with a fence. The code is the base's; it was not reachable by a real reply before this item.
- **`compute_use_click`.** Its handler answers `parse_error` after counting the call. The issue calls it "not live today (its tier is null)". It is further away than that: `BrowserTool.invoke` refuses the verb before any tier check, because it is not in `_AGENT_ACTIONS` (`tool.py:123-128`, `:791-805`; pinned by `tests/test_bf701_browser_action_vocabulary.py:168-200`).

**Why no test caught it:** the stand-in clients of `tests/test_ad706c_1_browser_verify.py` and `tests/test_ad706c2_compute_use.py` answer with an object that carries `.text`.

**Reach of `verify`:** an agent that holds a Captain's grant of the `browser` tool. It is narrower than "in the tool's vocabulary": the ordinary read-only offer leaves `verify` out (`agentic_dispatch.py:186-188`, `:3831-3834`), and the DM action path needs `runtime.action_dispatcher`, which nothing in `src/` sets, behind a flag that is off (`config/system.yaml:1549`). Whether a crew member holds such a grant on the running ship was not checked.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | The read | **`llm_response_text` at both sites.** It exists for this (BF-988): `content` stripped, "" when `error` is set, a double's `text` only when `content` is not a string. No new helper. Imported beside `LLMRequest`, inside the handlers, as their other late imports are. |
| D2 | An errored or empty reply to `verify` | **`skipped_reason="vision_unavailable"`, observation "the vision tier gave no answer", no `BROWSER_VERIFY_OBSERVED` event.** One branch for both, because `llm_response_text` answers "" for both and the agent's next step is the same. The word is the one the handler already uses for a failed call. Every existing skip returns before the event, and the event has no field for a reason; nothing in this repository reads it (A3). (`DECISIONS.md:11529` says the event is emitted on "every successful or honest-degrade verify call"; the code never did that for a skip with a reason, and this follows the code.) One log line names the session. |
| D3 | A reply that is not a verdict (prose, or JSON without a boolean `ok`) | **`ok: None`, the model's own words as the observation, no `skipped_reason`, and the event.** The words are the reply's own `observation` string when it gave one that is not blank, else the first 200 characters of the reply, without its code-fence lines unless nothing else is left. The model did answer, and its words say what. Prose behaves as before; for JSON, Q-1 makes it true (v1 said "unchanged", which F1 showed to be wrong). A reply with a boolean `ok` is not touched: a verdict may come without an explanation, and its observation is then "". |
| D4 | The token budget | **The tier's own `llm_max_tokens_vision` when it is set, else 300 as now.** `compute_use.py:205` already reads its tier's setting in the same way. No new setting. Accepted cost: on a ship that sets it, one `verify` may take as long as any other vision call, up to `llm_timeout_vision`. |
| D5 | Does `compute_use.py` stay in the item? | **Yes: approval is enforced, by code read.** Section 4 traces it. The repair is the one read; it changes nothing a running ship can do today, because the verb is refused earlier. Leaving the read would leave a second copy of the same defect behind a test double that hides it. |
| D6 | An errored or empty reply to `compute_use_click` | **Unchanged: `parse_error`, and the call is counted.** That already names a reason and never clicks. Splitting outage from bad text is not worth code in a verb no caller can reach. |
| D7 | The verdict inside the click | **Fails safe, unchanged.** The click needs `verify_result["ok"] is True` (`compute_use.py:277-306`). A skipped `verify`, and a reply that is no verdict, have `ok: None`, so they end as `verification_failed` with no click. T6 and T7 pin both sides. |
| D8 | Tests | **Through `BrowserTool.invoke` with a real `LLMResponse`.** For the click the test adds the verb to the tool's vocabulary for its own duration, which is the only way to reach the handler through the tool, and passes the real approval gate with a token. |

**The options for F1, ranked.** None changes an authority, a default or a wire format; each keeps the four keys of the answer and the five of the event.

| Rank | Option | Agent and event | The click | Existing tests | Why this rank |
|---|---|---|---|---|---|
| 1, chosen | The reply's text when there is no verdict and no observation of its own (Q-1) | always a verdict or words | `ok` stays `None`: refused, and `verify_observation` says why | unchanged (the one parser test uses prose) | settles F1 and its fence-line sibling; keeps a clean observation; three lines in one function |
| 2 | The reply's text whenever there is no verdict (the reviewer's wording) | words, but a good `observation` arrives wrapped in raw JSON and may be cut off by the 200 characters | same | unchanged | loses readable text the base already reports |
| 3 | The reply's text whenever the observation is blank, also beside a verdict | `{"ok": true}` is echoed back as its own explanation | same | unchanged | adds noise where nothing is missing |
| 4 | The parser stays, and D3 and the trackers say less | still neither verdict nor words | same | unchanged | records an ordinary-reach finding instead of repairing it |

Heavier designs rejected, one line each:
- **A `text` property on `LLMResponse`:** it would turn on every other reader of `.text` at once, unreviewed.
- **The other `.text` readers in the same item:** each has its own reason to stay out (section 11).
- **A new `skipped_reason` word for an empty reply:** the real client reports an empty reply as an error, so the two cannot be told apart in practice.
- **A `skipped_reason` for a reply that is no verdict:** the check did run and the model did answer; the words are the reason.
- **Reading a verdict out of other shapes (`"ok": "true"`, a one-line fenced reply, other field names):** a guess at a yes is worse than an honest `None`, and the click relies on that yes.
- **A repository test that forbids `.text` reads:** it needs an allow list while the other sites remain.
- **Turning reasoning off for this call:** the client has no such request field on the OpenAI-compatible route.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

0. **C0, the contract.** Subject: `Build prompt for reading the vision reply in the browser tool's checks (#2246)`. Path: this file.
1. **C1, the change.** Apply Q-8 to Q-13 and create Q-14's file first, and run the three test files on the unchanged product (the red-before run, the command of section 6): 26 nodes fail and 24 pass (section 5). Then apply Q-1 to Q-7, stage, and run F1 (section 7). Subject: `The browser tool's visual checks read the vision model's reply (#2246)`. Paths: `src/probos/tools/browser/actions.py`, `src/probos/tools/browser/compute_use.py`, `tests/test_ad706c_1_browser_verify.py`, `tests/test_ad706c2_compute_use.py`, `tests/test_bf1125_browser_checks_read_the_vision_reply.py`.
2. **Mutants (section 6)** in a detached scratch worktree of C1 at `G:\probos-scratch\bf-1125\mut`, removed afterwards.
3. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: the browser tool's visual checks read the vision reply (#2246)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**May not:** edit `tool.py`, `classify_action`, `types.py`, `llm_client.py`, any configuration file or any file under `ui/`; add `compute_use_click` to `_AGENT_ACTIONS`; change an event's keys; add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run gives anything but 26 failed and 24 passed.
- A mutant cell differs from section 6, or a focused test is red.
- Any path is found on which `compute_use_click` reaches its handler without the gate of section 4.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Can the click happen without the Captain? No, by this code.** (1) `BrowserTool.invoke` refuses the verb: it is not in `_AGENT_ACTION_SET` (`tool.py:791-805`). (2) If a later change offers it, `classify_action` answers 3 for it before it reads anything else (`actions.py:1388-1389`), and `_invoke_session` then returns `intervention_required` unless a confirmation token is spent (`tool.py:860-906`). A token is single-use, bound to the session and the action, and expires (`:1605-1624`); it is not in the tool's answer to the agent (`:896-904`), and the event carries eight characters of it, which do not redeem it. (3) An agent run with the approval inbox armed files the call before it reaches the tool (`agentic_dispatch.py:252-254`, `:1210`). (4) No other code in `src/` calls the handler (A2).
- **The one switch.** `browser_tool.require_confirmation_for_tier_3` (default true, `config.py:1359`; true in `config/system.yaml:1516`) turns gate (2) off for every tier-3 verb. That is the operator's existing authority; this item neither reads nor changes it, and (1) holds without it.
- **Captain boundary.** Inside the Delegated AD Execution envelope: an existing check starts to report what the model said. No authority, approval rule, default, flag, setting or wire format changes; Q-1 changes the text of one string and leaves `ok` as it was for every reply. It would need the Captain only if review shows a path past the gate above (then Q-6, Q-7, Q-11 to Q-13 and the click tests leave the item), or if someone wants `compute_use_click` offered to crew.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

## 5. Tests

New file `tests/test_bf1125_browser_checks_read_the_vision_reply.py` (Q-14). Each test calls the real `BrowserTool.invoke`. Stand-ins: the page and the session's start (no browser is launched), an in-memory attachment store, and a client that answers with a real `LLMResponse`. The first two come from `tests/test_ad706c_1_browser_verify.py`. Nothing in them depends on the operating system.

| Id | Node(s) | Claim | On the base |
|---|---|---|---|
| T1 (3) | `test_verify_answers_with_the_models_verdict[true]`, `[false]`, `[verdict-only]` | the verdict and the observation reach the caller and the event; a verdict without an observation keeps "" | 3 fail |
| T2 (4) | `test_verify_names_a_reason_when_the_tier_gives_no_answer[errored]`, `[errored-with-text]`, `[empty]`, `[blank]` | `ok: None`, `vision_unavailable`, no event; text beside an error is not a verdict | 4 fail |
| T3 (8) | `test_a_reply_that_is_no_verdict_is_reported_in_the_models_words[prose]`, `[no-ok]`, `[ok-is-no-boolean]`, `[blank-observation]`, `[own-observation]`, `[fenced]`, `[on-the-fence-line]`, `[long]` | D3: `ok: None`, the model's words at the caller and in the event, no reason; `no-ok` and `ok-is-no-boolean` are the reviewer's two shapes | 8 fail |
| T4 (2) | `test_verify_asks_for_the_tiers_own_token_budget[unset]`, `[set]` | D4: 300 when unset, the setting when set | `unset` passes, `set` fails |
| T5 (2) | `test_a_coordinate_click_waits_for_the_captain[no-token]`, `[made-up-token]` | with the verb in the vocabulary: `intervention_required`, no model call, no click | 2 pass |
| T6 (1) | `test_an_approved_coordinate_click_lands_where_the_model_pointed` | one approval gives one click at the model's coordinates; the same token does not give a second | 1 fail |
| T7 (4) | `test_an_approved_coordinate_click_needs_both_answers[coordinates-errored]`, `[coordinates-empty]`, `[verdict-errored]`, `[verdict-disagrees]` | the named reason, no click, the call counted | the two `coordinates` cases pass, the two `verdict` cases fail |

On the base the new file gives 19 failed and 5 passed.

Changed in the two existing files (Q-8 to Q-13): the stand-in client answers with a real `LLMResponse`; the reason is inline. No assertion changes. On the base product they then show the defect:

| File | Fail on the base with the real reply |
|---|---|
| `tests/test_ad706c_1_browser_verify.py` (10 nodes) | `test_verify_happy_path_ok_true`, `test_verify_happy_path_ok_false`, `test_verify_emits_browser_verify_observed`: 3 |
| `tests/test_ad706c2_compute_use.py` (16 nodes) | `test_compute_use_happy_path_writes_ref_and_executes`, `test_compute_use_verification_disagreement_aborts_click`, `test_compute_use_trust_budget_consecutive_cap`, `test_compute_use_trust_budget_per_session_cap`: 4 |

No other test pins the old behaviour (A1, A7).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once (the script asserts the count before writing). In the table, `\n` in Old or New is a line break. One command for every row and for the red-before run, with the scratch tree's own `PYTHONPATH`:

`PY -m pytest tests/test_bf1125_browser_checks_read_the_vision_reply.py tests/test_ad706c_1_browser_verify.py tests/test_ad706c2_compute_use.py -q -n 0`

It collects 50 nodes: 24, 10 and 16. The count is pytest's number of failed nodes. In the last column, V is `tests/test_ad706c_1_browser_verify.py` and K is `tests/test_ad706c2_compute_use.py`.

| Mutant | File | Old | New | Expected red |
|---|---|---|---|---|
| M1 the defect, in `verify` | `tools/browser/actions.py` | `raw_response = llm_response_text(response)` | `raw_response = getattr(response, "text", "") or ""` | T1 (3), T3 (8), T6; V's 3 of section 5; K's happy path and two caps (3): 18 |
| M2 the defect, in the click | `tools/browser/compute_use.py` | `raw_response = llm_response_text(response)` | `raw_response = getattr(response, "text", "") or ""` | T6, T7 `verdict` (2); K's 4 of section 5: 7 |
| M3 `verify` ignores the error | `tools/browser/actions.py` | `raw_response = llm_response_text(response)` | `raw_response = response.content.strip()` | T2 errored-with-text, T7 verdict-errored: 2 |
| M4 the click ignores the error | `tools/browser/compute_use.py` | `raw_response = llm_response_text(response)` | `raw_response = response.content.strip()` | T7 coordinates-errored: 1 |
| M5 no reason for a missing answer | `tools/browser/actions.py` | `if not raw_response:` | `if False:` | T2 (4): 4 |
| M6 a missing answer is a failed check | same | `            "ok": None,\n            "observation": "the vision tier gave no answer",` | `            "ok": False,\n            "observation": "the vision tier gave no answer",` | T2 (4): 4 |
| M7 the tier's budget is not used | same | `max_tokens=max_tokens,` | `max_tokens=300,` | T4 set: 1 |
| M8 another budget when none is set | same | `"llm_max_tokens_vision", None) or 300)` | `"llm_max_tokens_vision", None) or 2048)` | T4 unset: 1 |
| M9 the click needs no approval | same | `    if action == "compute_use_click":\n        return 3` | `    if action == "compute_use_click":\n        return 2` | T5 (2), T6, T7 (4); K `test_compute_use_always_tier_3`: 8 |
| M10 F1: JSON without a verdict loses its words | same | `if ok is None and not observation.strip():` | `if False:` | T3 no-ok, ok-is-no-boolean, blank-observation, fenced, long: 5 |
| M11 raw text replaces the model's own observation | same | `if ok is None and not observation.strip():` | `if ok is None:` | T3 own-observation: 1 |
| M12 a verdict is echoed back as its explanation | same | `if ok is None and not observation.strip():` | `if not observation.strip():` | T1 verdict-only: 1 |
| M13 words on the fence line are dropped | same | `.strip() or text` | `.strip()` | T3 on-the-fence-line: 1 |
| M14 the words are not cut at 200 | same | `"observation": observation[:200]}` | `"observation": observation}` | T3 long: 1 |
| N1 no-op control | `tools/browser/actions.py` | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N2 no-op control | `tools/browser/compute_use.py` | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

The line that M9 mutates is not one this item changes: the row shows that the click tests go through the real gate. M14 mutates a line that Q-1 keeps: it now also cuts the reply's text.

**Campaign of record:** one run of the whole table on C1. Record the C1 tree id, the sha256 of both product files and of the three test files, and the results. A Builder whose files match does not repeat it; if one product file differs later, rerun that file's rows, and if a test file differs, all of them. The campaign on v1's candidate does not carry over: `actions.py` and the new test file differ.

**Executed while drafting v2 (2026-12-24 02:18Z, Windows, the ProbOS venv, one process):** a scratch script, `G:\tmp\scratch-probes\bf1125r1\test_campaign.py`, read this file, applied its Q blocks in memory in document order to the sources of this worktree (each SEARCH once, in the base file and in the file as edited so far) and ran the 50 nodes above for each row. Unmutated: 50 passed. The three test files on the base product: 26 failed and 24 passed, the nodes section 5 lists. Each of the 16 rows alone: the count and the nodes of its cell. It also checked the added lines of every block for ASCII, the banned stems and, in the tracker blocks, the status words. This was an overlay in memory, not a commit, so the campaign on C1 stays the record. After that run only this paragraph and one line of section 14 were edited.

## 7. Focused commands, gate

One process at a time on a quiet host. If one command passes 10 minutes, split it by file.

- **F1 (C1, staged):** `PY -m pytest tests/test_bf1125_browser_checks_read_the_vision_reply.py tests/test_ad706c_1_browser_verify.py tests/test_ad706c2_compute_use.py tests/test_ad706_browser_tool.py tests/test_ad706d_llm_action_classifier.py tests/test_bf701_browser_action_vocabulary.py tests/test_bf706_input_verbs.py tests/test_bf695_playwright_host.py tests/test_bf988_llm_response_text.py tests/test_ad1160_canvas_actions.py tests/test_ad1179_schema_vocabulary_guards.py tests/test_ad1179_parameter_vocabulary_guards.py tests/test_bf925_guard_names.py tests/test_ad1344_constitution_write_refusal.py -q -n 0`. The new file passes whole. v1's candidate gave 577 passed and 1 skipped here (the orchestrator's run); v2 adds eight nodes.
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.
- **After the merge and a restart, once:** one live `verify` on the reference ship. It settles what no test here can: whether `qwen3.6:27b` reaches a verdict within the configured budget. Record the answer on #2246. A `None` with the model's reasoning as its observation means the budget is still spent on reasoning; that is a new entry on #1820, not a reason to revert.

**Gate (main session):** one full canonical broad gate over all three commits, `PY scripts/run_test_gate.py --label bf-1125 --receipt logs/gates/bf-1125.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`); **Broad-gate currency** applies (`:176`).

## 8. Review brief (GPT Diff Reviewer, round 2)

"Item #2246, round 2: the repair of round 1's F1, in a candidate of three commits. The delta against the tree reviewed in round 1 (`888486652508f4dfa66d72be7818d66f019ca86c`): `_parse_verify_response` in `actions.py`; T1 and T3 of the new test file; one sentence in each tracker entry; the PR paragraph; the contract. The rest is as reviewed. The item: the browser tool's `verify` and `compute_use_click` read the vision model's reply from `.text`, which a real `LLMResponse` does not have, so both always read an empty string. Both now use `probos.types.llm_response_text`. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) With a real `LLMResponse`, a verdict JSON in `content` reaches the caller of `BrowserTool.invoke` and the `BROWSER_VERIFY_OBSERVED` event. (b) A reply with `error` set, or with no text, gives `ok: None` and `skipped_reason='vision_unavailable'`, emits no `BROWSER_VERIFY_OBSERVED`, and is never a verdict, also when text stands beside the error. (c) A reply that is no verdict (prose, JSON that is no object, or an object whose `ok` is missing or not a boolean) gives `ok: None`, no `skipped_reason` and the model's words, at the caller and in the event: its own `observation` string when that is not blank, else the first 200 characters of the reply, without its code-fence lines unless nothing else is left. A reply with a boolean `ok` gives the same answer as the parser of the base, including an empty observation when it carries none. The repair turns no reply into a verdict. (d) `verify` asks for `llm_max_tokens_vision` when it is set and for 300 otherwise, and no setting is added. (e) `compute_use_click` stays refused by the shipped vocabulary, and no path in `src/` reaches its handler without the tier-3 gate; check the trace of section 4 yourself and say so if you find a path. (f) With the verb admitted by a test, one confirmation token gives at most one click, and an errored, empty or disagreeing answer from either model call gives none. (g) The two existing test files change only their stand-in client, and no assertion is weaker. (h) No consumer relied on the old answer (contract A3, A7). (i) The tracker entries and the PR paragraph claim no more than the diff does, in particular what they say about a reply without a yes or no; the live behaviour of the model is stated as unknown. The tracker entries carry the commit date. Accepted effects to check, intended: an outage no longer emits `BROWSER_VERIFY_OBSERVED`; `verify` can take longer on a ship that sets the tier's budget; a yes written as a string, or a verdict written on the fence line, is reported as words and not read as a verdict. Consumers: `BrowserTool._invoke_session`, `action_compute_use_click`'s handshake, `agentic_dispatch`, `routers/agent_actions.py`. Out of scope: the other `.text` readers (section 11), offering the click to crew, the confirmation switch, the client's use of the `reasoning` field. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:** `BrowserTool._invoke_session` (returns the handler's dict as the tool's output); the handshake in `compute_use.py` (reads `ok` and `observation`); `tests/test_bf695_playwright_host.py` (a frozen list of page accesses, by function name; none is added or removed).

## 9. Implementation

### Q-1: `src/probos/tools/browser/actions.py` (base `:1149-1162`, `_parse_verify_response`)

SEARCH:
```python
        text = "\n".join(lines).strip()
    try:
        payload = _json.loads(text)
    except (ValueError, TypeError):
        return {"ok": None, "observation": text[:200]}
    if not isinstance(payload, dict):
        return {"ok": None, "observation": text[:200]}
    ok = payload.get("ok")
    if not isinstance(ok, bool):
        ok = None
    observation = payload.get("observation", "")
    if not isinstance(observation, str):
        observation = ""
    return {"ok": ok, "observation": observation[:200]}
```
REPLACE:
```python
        text = "\n".join(lines).strip() or text  # a reply written on the fence line itself keeps its words
    try:
        payload = _json.loads(text)
    except (ValueError, TypeError):
        return {"ok": None, "observation": text[:200]}
    if not isinstance(payload, dict):
        return {"ok": None, "observation": text[:200]}
    ok = payload.get("ok")
    if not isinstance(ok, bool):
        ok = None
    observation = payload.get("observation", "")
    if not isinstance(observation, str):
        observation = ""
    if ok is None and not observation.strip():
        # BF-1125 (#2246): no yes or no, and no observation under the name asked for. The reply itself says what the
        # model saw; without it the caller would get neither a verdict nor a reason.
        observation = text
    return {"ok": ok, "observation": observation[:200]}
```

### Q-2: `src/probos/tools/browser/actions.py` (base `:1176`, `action_verify`'s docstring)

SEARCH:
```python
    unavailable / unhealthy / call-error returns ``ok=None`` with a
```
REPLACE:
```python
    unavailable / unhealthy / call-error / no answer returns ``ok=None`` with a
```

### Q-3: `src/probos/tools/browser/actions.py` (base `:1275`)

SEARCH:
```python
        from probos.cognitive.llm_client import LLMRequest

        attach_cfg = getattr(cfg, "attachments", None)
```
REPLACE:
```python
        from probos.cognitive.llm_client import LLMRequest
        from probos.types import llm_response_text

        attach_cfg = getattr(cfg, "attachments", None)
```

### Q-4: `src/probos/tools/browser/actions.py` (base `:1292-1299`)

SEARCH:
```python
        request = LLMRequest(
            prompt=prompt_text,
            tier="vision",
            max_tokens=300,
            messages=messages,
        )
        response = await runtime.llm_client.complete(request)
        raw_response = getattr(response, "text", "") or ""
```
REPLACE:
```python
        # BF-1125 (#2246): the tier's own token budget when one is set (compute_use reads its tier's in the same way).
        # A reasoning model spends tokens before its answer, and an explicit 300 here would override the setting.
        max_tokens = int(getattr(cog_cfg, "llm_max_tokens_vision", None) or 300)
        request = LLMRequest(
            prompt=prompt_text,
            tier="vision",
            max_tokens=max_tokens,
            messages=messages,
        )
        response = await runtime.llm_client.complete(request)
        raw_response = llm_response_text(response)
```

### Q-5: `src/probos/tools/browser/actions.py` (base `:1307-1312`)

SEARCH:
```python
            "observation": "vision tier call failed",
            "screenshot_ref": screenshot_ref,
            "skipped_reason": "vision_unavailable",
        }

    parsed = _parse_verify_response(raw_response)
```
REPLACE:
```python
            "observation": "vision tier call failed",
            "screenshot_ref": screenshot_ref,
            "skipped_reason": "vision_unavailable",
        }

    if not raw_response:
        # BF-1125 (#2246): the client answers a failed call with ``error`` set and does not raise, so an outage arrives
        # here. Without a reason it would look like a check that ran.
        logger.warning(
            "BF-1125: the vision tier gave no answer for browser session %s; the page was not verified",
            session.session_id,
        )
        return {
            "ok": None,
            "observation": "the vision tier gave no answer",
            "screenshot_ref": screenshot_ref,
            "skipped_reason": "vision_unavailable",
        }

    parsed = _parse_verify_response(raw_response)
```

### Q-6: `src/probos/tools/browser/compute_use.py` (base `:188`)

SEARCH:
```python
        from probos.cognitive.llm_client import LLMRequest

        attach_cfg = getattr(cfg, "attachments", None)
```
REPLACE:
```python
        from probos.cognitive.llm_client import LLMRequest
        from probos.types import llm_response_text

        attach_cfg = getattr(cfg, "attachments", None)
```

### Q-7: `src/probos/tools/browser/compute_use.py` (base `:213`)

SEARCH:
```python
        raw_response = getattr(response, "text", "") or ""
```
REPLACE:
```python
        raw_response = llm_response_text(response)  # BF-1125 (#2246): the text is in ``content``
```

### Q-8: `tests/test_ad706c_1_browser_verify.py` (base `:29`, the import)

SEARCH:
```python
from probos.tools.browser.tool import BrowserTool
```
REPLACE:
```python
from probos.tools.browser.tool import BrowserTool
from probos.types import LLMResponse
```

### Q-9: `tests/test_ad706c_1_browser_verify.py` (base `:102-109`, the stand-in reply goes)

SEARCH:
```python
class _FakeLLMResponse:
    def __init__(self, text: str) -> None:
        self.text = text
        self.tier = "vision"
        self.latency_ms = 10.0


class _FakeLLMClient:
```
REPLACE:
```python
class _FakeLLMClient:
```

### Q-10: `tests/test_ad706c_1_browser_verify.py` (base `:116-120`, `complete`)

SEARCH:
```python
    async def complete(self, request: Any, *, priority: Any = None) -> _FakeLLMResponse:
        self.calls.append(request)
        if self._raise_exc:
            raise RuntimeError("vision tier offline")
        return _FakeLLMResponse(self._response_text)
```
REPLACE:
```python
    async def complete(self, request: Any, *, priority: Any = None) -> LLMResponse:
        self.calls.append(request)
        if self._raise_exc:
            raise RuntimeError("vision tier offline")
        # BF-1125 (#2246): a real reply. The stand-in object carried ``.text``, which no client's reply has, and that
        # hid a handler that read nothing else.
        return LLMResponse(content=self._response_text, tier=request.tier)
```

### Q-11: `tests/test_ad706c2_compute_use.py` (base `:24`, the import)

SEARCH:
```python
from probos.tools.browser.session import BrowserSession
```
REPLACE:
```python
from probos.tools.browser.session import BrowserSession
from probos.types import LLMResponse
```

### Q-12: `tests/test_ad706c2_compute_use.py` (base `:72-79`, the stand-in reply goes)

SEARCH:
```python
class _FakeLLMResponse:
    def __init__(self, text: str) -> None:
        self.text = text
        self.tier = "compute_use"
        self.latency_ms = 12.0


class _FakeLLMClient:
```
REPLACE:
```python
class _FakeLLMClient:
```

### Q-13: `tests/test_ad706c2_compute_use.py` (base `:94-103`, `complete`)

SEARCH:
```python
    async def complete(self, request: Any, *, priority: Any = None) -> _FakeLLMResponse:
        self.calls.append(request)
        if request.tier == "compute_use":
            if self._raise_compute_use:
                raise RuntimeError("compute_use offline")
            if not self._compute_use_responses:
                return _FakeLLMResponse('{"x": 0, "y": 0, "confidence": 0.0}')
            return _FakeLLMResponse(self._compute_use_responses.pop(0))
        # vision-tier verify call
        return _FakeLLMResponse(self._vision_response)
```
REPLACE:
```python
    async def complete(self, request: Any, *, priority: Any = None) -> LLMResponse:
        # BF-1125 (#2246): real replies. The stand-in object carried ``.text``, which no client's reply has, and that
        # hid a handler that read nothing else.
        self.calls.append(request)
        if request.tier == "compute_use":
            if self._raise_compute_use:
                raise RuntimeError("compute_use offline")
            if not self._compute_use_responses:
                return LLMResponse(content='{"x": 0, "y": 0, "confidence": 0.0}', tier=request.tier)
            return LLMResponse(content=self._compute_use_responses.pop(0), tier=request.tier)
        # vision-tier verify call
        return LLMResponse(content=self._vision_response, tier=request.tier)
```

### Q-14: `tests/test_bf1125_browser_checks_read_the_vision_reply.py` (new file)

```python
"""BF-1125 (#2246): the browser tool's visual checks read the vision model's reply.

``verify`` and ``compute_use_click`` read the reply's ``.text``, which an ``LLMResponse`` does not have, so with a real
client they always read an empty string. These tests go through ``BrowserTool.invoke`` with real ``LLMResponse`` objects.
The page, the session start and the attachment store are the stand-ins of the AD-706c-1 tests: no browser is launched.
"""

from __future__ import annotations

import hashlib
from types import SimpleNamespace
from typing import Any

import pytest

from probos.config import SystemConfig
from probos.events import EventType
from probos.tools.browser import tool as tool_module
from probos.tools.browser.tool import BrowserTool
from probos.types import LLMRequest, LLMResponse
from tests.test_ad706c_1_browser_verify import (
    _FakeAttachmentStore,
    _FakePage,
    _patch_attachment_store_lookup,
    _session_factory,
)

PNG = b"\x89PNG-bf1125"
CONTEXT = {"agent_id": "a1"}
POINT = LLMResponse(content='{"x": 100, "y": 200, "confidence": 0.9}')
AGREES = LLMResponse(content='{"ok": true, "observation": "Play button there"}')
CLICK = {"action": "compute_use_click", "intent": "the play button", "session_id": "s-bf1125"}
FENCE = "`" * 3
NO_OK = '{"description": "The page is a login screen"}'
LONG = '{"description": "%s"}' % ("x" * 300)


class _Page(_FakePage):
    def __init__(self) -> None:
        super().__init__(screenshot_bytes=PNG)
        self.clicks: list[tuple[int, int]] = []
        self.mouse = SimpleNamespace(click=self._mouse_click)

    async def _mouse_click(self, x: int, y: int) -> None:
        self.clicks.append((x, y))


class _Client:
    """Answers each tier with the given reply and keeps the requests."""

    def __init__(self, replies: dict[str, LLMResponse]) -> None:
        self._replies = replies
        self.requests: list[LLMRequest] = []

    async def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        return self._replies[request.tier]


def _ship(monkeypatch: pytest.MonkeyPatch, *, budget: int | None = None, **replies: LLMResponse) -> SimpleNamespace:
    """A browser tool on a ship with both vision tiers configured, whose models give ``replies``."""
    config = SystemConfig()
    config.browser_tool.enabled = True
    cognitive = config.cognitive
    cognitive.llm_base_url_vision = cognitive.llm_base_url_compute_use = "http://127.0.0.1:1/v1"
    cognitive.llm_model_vision = cognitive.llm_model_compute_use = "a-vision-model"
    cognitive.llm_max_tokens_vision = budget
    client = _Client(replies)
    _patch_attachment_store_lookup(monkeypatch, _FakeAttachmentStore())
    events: list[tuple[Any, dict[str, Any]]] = []
    tool = BrowserTool(
        config=config.browser_tool,
        emit_event=lambda event, data: events.append((event, data)),
        runtime=SimpleNamespace(config=config, llm_client=client),
    )
    page = _Page()
    tool._session_factory = _session_factory(page)
    return SimpleNamespace(tool=tool, client=client, page=page, events=events)


def _observed(ship: SimpleNamespace) -> list[dict[str, Any]]:
    return [data for event, data in ship.events if event == EventType.BROWSER_VERIFY_OBSERVED]


async def _verify(ship: SimpleNamespace) -> dict[str, Any]:
    result = await ship.tool.invoke({"action": "verify", "expectation": "A banner is visible"}, CONTEXT)
    assert result.error is None, result.error
    return result.output


@pytest.mark.parametrize(
    ("text", "ok", "observation"),
    [
        ('{"ok": true, "observation": "Banner at the top"}', True, "Banner at the top"),
        ('{"ok": false, "observation": "Banner at the top"}', False, "Banner at the top"),
        ('{"ok": true}', True, ""),
    ],
    ids=["true", "false", "verdict-only"],
)
async def test_verify_answers_with_the_models_verdict(
    monkeypatch: pytest.MonkeyPatch, text: str, ok: bool, observation: str,
) -> None:
    """T1: the verdict and the observation reach the caller and the event. A verdict needs no explanation."""
    ship = _ship(monkeypatch, vision=LLMResponse(content=text))
    ref = hashlib.sha256(PNG).hexdigest()
    assert await _verify(ship) == {
        "ok": ok, "observation": observation, "screenshot_ref": ref, "skipped_reason": None,
    }
    [event] = _observed(ship)
    assert (event["ok"], event["observation"], event["screenshot_ref"]) == (ok, observation, ref)


@pytest.mark.parametrize(
    "reply",
    [
        LLMResponse(content="", error="LLM endpoint unreachable"),
        LLMResponse(content='{"ok": true, "observation": "half an answer"}', error="LLM request timed out"),
        LLMResponse(content=""),
        LLMResponse(content=" \n"),
    ],
    ids=["errored", "errored-with-text", "empty", "blank"],
)
async def test_verify_names_a_reason_when_the_tier_gives_no_answer(
    monkeypatch: pytest.MonkeyPatch, reply: LLMResponse,
) -> None:
    """T2: a client answers a failed call with ``error`` set and does not raise. That is a skipped check with a reason,
    never a verdict, and it is not announced as an observation."""
    ship = _ship(monkeypatch, vision=reply)
    assert await _verify(ship) == {
        "ok": None,
        "observation": "the vision tier gave no answer",
        "screenshot_ref": hashlib.sha256(PNG).hexdigest(),
        "skipped_reason": "vision_unavailable",
    }
    assert len(ship.client.requests) == 1  # premise: the model was asked
    assert _observed(ship) == []


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("I can see a login page.", "I can see a login page."),
        (NO_OK, NO_OK),
        ('{"ok": "uncertain", "details": "Still loading"}', '{"ok": "uncertain", "details": "Still loading"}'),
        ('{"ok": null, "observation": " "}', '{"ok": null, "observation": " "}'),
        ('{"ok": "uncertain", "observation": "A login page"}', "A login page"),
        (f"{FENCE}json\n{NO_OK}\n{FENCE}", NO_OK),
        (f"{FENCE}json {NO_OK} {FENCE}", f"{FENCE}json {NO_OK} {FENCE}"),
        (LONG, LONG[:200]),
    ],
    ids=[
        "prose", "no-ok", "ok-is-no-boolean", "blank-observation", "own-observation", "fenced", "on-the-fence-line", "long",
    ],
)
async def test_a_reply_that_is_no_verdict_is_reported_in_the_models_words(
    monkeypatch: pytest.MonkeyPatch, text: str, words: str,
) -> None:
    """T3: the model answered, but without a yes or no. The caller and the event get its own observation when it gave
    one, else the start of its reply: never neither a verdict nor a word."""
    ship = _ship(monkeypatch, vision=LLMResponse(content=text))
    output = await _verify(ship)
    assert (output["ok"], output["observation"], output["skipped_reason"]) == (None, words, None)
    [event] = _observed(ship)
    assert (event["ok"], event["observation"]) == (None, words)


@pytest.mark.parametrize(("budget", "asked"), [(None, 300), (8192, 8192)], ids=["unset", "set"])
async def test_verify_asks_for_the_tiers_own_token_budget(
    monkeypatch: pytest.MonkeyPatch, budget: int | None, asked: int,
) -> None:
    """T4: a reasoning model can spend a small budget before it answers, so the tier's setting is used when there is one."""
    ship = _ship(monkeypatch, budget=budget, vision=AGREES)
    await _verify(ship)
    assert [(request.tier, request.max_tokens) for request in ship.client.requests] == [("vision", asked)]


def _ship_that_offers_the_click(monkeypatch: pytest.MonkeyPatch, **replies: LLMResponse) -> SimpleNamespace:
    """The tool refuses ``compute_use_click`` by its vocabulary. These tests add the verb for their own duration, so that
    the approval gate behind the vocabulary and the handler behind the gate are the real ones."""
    offered = tool_module._AGENT_ACTION_SET
    assert "compute_use_click" not in offered  # premise: crew are not offered it
    monkeypatch.setattr(tool_module, "_AGENT_ACTION_SET", offered | {"compute_use_click"})
    return _ship(monkeypatch, **replies)


def _is_held(output: dict[str, Any]) -> bool:
    return output == {"intervention_required": True, "tier": 3, "session_id": CLICK["session_id"]}


async def _approved_click(ship: SimpleNamespace) -> dict[str, Any]:
    """Ask for the click, find it held, approve it once and ask again."""
    held = await ship.tool.invoke(dict(CLICK), CONTEXT)
    assert _is_held(held.output) and ship.client.requests == []
    ship.tool.seed_confirmation_token(token="approved", session_id=CLICK["session_id"], action="compute_use_click")
    result = await ship.tool.invoke({**CLICK, "confirmation_token": "approved"}, CONTEXT)
    assert result.error is None, result.error
    return result.output


@pytest.mark.parametrize("extra", [{}, {"confirmation_token": "a-guess"}], ids=["no-token", "made-up-token"])
async def test_a_coordinate_click_waits_for_the_captain(monkeypatch: pytest.MonkeyPatch, extra: dict[str, str]) -> None:
    """T5: without an approval the model is not asked and nothing is clicked."""
    ship = _ship_that_offers_the_click(monkeypatch, compute_use=POINT, vision=AGREES)
    result = await ship.tool.invoke({**CLICK, **extra}, CONTEXT)
    assert _is_held(result.output)
    assert ship.client.requests == [] and ship.page.clicks == []


async def test_an_approved_coordinate_click_lands_where_the_model_pointed(monkeypatch: pytest.MonkeyPatch) -> None:
    """T6: both replies are read, and one approval gives one click."""
    ship = _ship_that_offers_the_click(monkeypatch, compute_use=POINT, vision=AGREES)
    output = await _approved_click(ship)
    assert (output["ok"], output["x"], output["y"], output["verified"]) == (True, 100, 200, True), output
    assert ship.page.clicks == [(100, 200)]
    again = await ship.tool.invoke({**CLICK, "confirmation_token": "approved"}, CONTEXT)
    assert _is_held(again.output) and ship.page.clicks == [(100, 200)]


@pytest.mark.parametrize(
    ("point", "verdict", "reason"),
    [
        (LLMResponse(content=POINT.content, error="LLM request timed out"), AGREES, "parse_error"),
        (LLMResponse(content=""), AGREES, "parse_error"),
        (POINT, LLMResponse(content=AGREES.content, error="LLM request timed out"), "verification_failed"),
        (POINT, LLMResponse(content='{"ok": false, "observation": "nothing there"}'), "verification_failed"),
    ],
    ids=["coordinates-errored", "coordinates-empty", "verdict-errored", "verdict-disagrees"],
)
async def test_an_approved_coordinate_click_needs_both_answers(
    monkeypatch: pytest.MonkeyPatch, point: LLMResponse, verdict: LLMResponse, reason: str,
) -> None:
    """T7: an approval is not enough. Without coordinates, or without a verdict that agrees, nothing is clicked, the
    reason is named and the call counts against the session's budget."""
    ship = _ship_that_offers_the_click(monkeypatch, compute_use=point, vision=verdict)
    output = await _approved_click(ship)
    assert (output["ok"], output["skipped_reason"]) == (False, reason), output
    assert ship.page.clicks == []
    session = ship.tool.get_session(CLICK["session_id"])
    assert session is not None and session.compute_use_total_calls == 1
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2246 (YYYY-MM-DD), BF-1125 -- the browser tool's visual checks read the vision model's reply.**
- **Cause.** `verify` and `compute_use_click` read the reply's `.text`, and an `LLMResponse` keeps its text in `content`. So `verify` always answered "empty vision response" with no reason, as if the check had run, and a failed vision call looked the same. The tests did not show it because their stand-in reply carried `.text`.
- **Change.** Both read the reply with `probos.types.llm_response_text`. When the vision tier gives no answer, `verify` says so (`skipped_reason` `vision_unavailable`) and announces no observation. When the model answers without a yes or no, `verify` reports the model's own observation, or the start of its reply when it gave none; JSON of that kind used to lose its words. `verify` asks for the tier's own token budget (`llm_max_tokens_vision`) when one is set, else 300 as before, because a reasoning model spends tokens before it answers. Restart; no UI change, no new setting. Tests: `tests/test_bf1125_browser_checks_read_the_vision_reply.py`, and the stand-in clients of the two AD-706c test files now give a real `LLMResponse`. Contract `prompts/bf-1125-browser-verify-reads-the-reply-content.md`.
- **Not in this item.** Offering `compute_use_click` to crew: the tool still refuses it, and behind that refusal every such click needs the Captain's approval. The other readers of a reply's `.text` stay on #1820.
- **The Captain sees.** An agent that holds the browser grant gets a real yes or no from `verify`, or what the model said instead, or the reason there is no answer. Whether the ship's vision model reaches a verdict within its budget is checked once, live, after the restart.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2246 -- BF-1125: a visual check that got no answer says so (YYYY-MM-DD, #2246)
- **The rule.** The browser tool reads a model's reply only through `probos.types.llm_response_text`. An errored or empty reply is a skipped check with a reason (`vision_unavailable`), never a verdict and never an announced observation. A reply without a boolean `ok` is no verdict and is reported in the model's own words: its `observation` when it gave one, else the first 200 characters of the reply (code-fence lines left out when other text remains). Only a verdict may come without words.
- **The budget belongs to the tier.** `verify` uses `llm_max_tokens_vision` when it is set. A number written at the call would override the operator's setting, which exists because a reasoning model can spend a small budget before it answers.
- **The coordinate click keeps both of its locks.** `compute_use_click` is not in the vocabulary the tool admits, and behind that it is tier 3, so each click spends one approval. Reading the reply gives the handler a coordinate; it gives no one a new right to click.
- **Rejected.** A `text` property on `LLMResponse`: it would switch on every other reader of `.text` at once, unreviewed. Guessing a yes from other shapes, such as `"ok": "true"`: the click relies on that yes.

```

## 10. PR body paragraph

> **BF-1125 (#2246): the browser tool's visual checks read the vision model's reply.** `verify` and `compute_use_click` read the reply's `.text`, which an `LLMResponse` does not have, so with a real client `verify` always answered "empty vision response" with no reason, and an outage looked the same. Both now read it with `probos.types.llm_response_text`. When the vision tier gives no answer, `verify` returns `skipped_reason: "vision_unavailable"` and emits no `BROWSER_VERIFY_OBSERVED`. When the model answers without a boolean `ok`, `verify` returns `ok: None` with the model's own `observation`, or with the first 200 characters of its reply when it gave none; before, a JSON reply of that kind would have come back with an empty observation. It asks for the tier's own `llm_max_tokens_vision` when that is set (300 otherwise, as before), because a reasoning model can spend a small budget before it answers; no setting is added. `compute_use_click` is still not offered: the tool refuses the verb, and tests that admit it for their own duration show that a click still needs a single-use approval and two usable answers. The stand-in clients of the two existing test files now give a real `LLMResponse`, no assertion changed, and each mutant of the contract's table is detected. Not shown by any test: what the ship's vision model answers; one live `verify` after the merge records that on the issue. Refs #1820. Refs #2246.

## 11. What this does not change

- `tool.py`, `classify_action`, the confirmation gate and its switch, `_AGENT_ACTIONS`, the click's budget counters and its events.
- `_parse_coordinate_response`. In `_parse_verify_response` only the observation of a reply that is no verdict changes (Q-1): the value of `ok`, the answer to a reply with a boolean `ok`, the 200-character cut and the answer to prose stay. It keeps its own guard for an empty string, which `action_verify` no longer reaches.
- `BROWSER_ACTION_EXECUTED` and the audit row: a skipped check still counts as an action that ran.
- `LLMResponse`, `llm_response_text` and the client. When `content` is empty the client puts the model's `reasoning` text there (`llm_client.py:2395-2397`), so a model that runs out of budget answers `verify` with prose, and D3 reports it.
- `ui/`: nothing there reads this event or these answers (A3, A7).
- **The other readers of a reply's `.text`, each on #1820 already:** `render_verification.py:294`: both callers pass no picture, so the model is not reached. `vision_intent_divergence.py:209`: its flag is off (`config/system.yaml:1582`). `self_render_verify.py:141`: its flag is off (`:1584`). `llm_classifier.py:154`: its flag is off (`:1527`). `counselor.py:918`: its own entry (bf-988 R1), whose chain breaks earlier (consult `nextitem3`; not read again here).
- **Shared files:** the four tracker files, by top insertion; regenerate the ledger pair after any merge.
- **Follow-up, for #1820, text (add to its entry on the three avatar readers):** "The three avatar readers also ask the vision tier for an explicit 300 tokens (`render_verification.py:288` and `:291`, `vision_intent_divergence.py:204` and `:207`, `self_render_verify.py:136` and `:139`), which overrides `llm_max_tokens_vision`. When their `.text` read is repaired, take the tier's budget as BF-1125 did. By reading."

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#2246`, so `scripts/gen_ad_ledger.py` reads neither as an entry head, as for #2238. No roadmap row (as BF-1117). No new AD. On #1820: the entry bf-988 R3 is ticked when #2246 is finished, and the follow-up of section 11 is added.

## 13. Acceptance criteria

- [ ] The red-before run gave 26 failed and 24 passed; every Q block applied, each SEARCH matched once.
- [ ] The new file collects the counted nodes and passes; F1 green on the staged tree.
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] `git diff` of the two existing test files changes only the import, the stand-in reply and `complete`.
- [ ] `git diff` of `_parse_verify_response` is Q-1 and nothing else.
- [ ] `compute_use_click` is still absent from `_AGENT_ACTIONS`; no other file under `src/`, `ui/`, `config/`, `scripts/` or `tests/` changed in C1.
- [ ] F2 green; `DECISIONS.md` after C2 is the base with one entry inserted.
- [ ] The one full canonical broad gate is green on the reviewed tree.
- [ ] The follow-up of section 11 is on #1820 before #2246 is finished, and the live `verify` is recorded on #2246 or named there as still to do.
- [ ] All added text ASCII; the text rules of the header hold.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** DRY: the existing reader, the existing skip word, the budget pattern of `compute_use.py`; the new tests reuse the AD-706c-1 stand-ins. Exceptions: a visible degradation, logged with its session and named to the caller. Configuration: an existing setting is honoured, none added. Security: no gate, tier or vocabulary changes, and tests pin the gate. Tests: happy path, error, empty and malformed; typed; order-independent; no shared mutable state (the module's replies are only read).

**Counts for the build script:** 16 `Q-` headings in document order (Q-1 to Q-14, Q-K1, Q-K2): 15 SEARCH/REPLACE blocks and 1 new file (Q-14). Blocks per file: `actions.py` 5, `compute_use.py` 2, `test_ad706c_1_browser_verify.py` 3, `test_ad706c2_compute_use.py` 3, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 5; C2 4. Placeholders: the date in C2 (2). New test functions 7, new nodes 24; existing test functions changed 0 (two stand-in clients). Mutants 14, no-op controls 2. Scripts outside the repository: 0.

**Against v1:** Q-1 is new; v1's Q-1 to Q-13 are now Q-2 to Q-14. Of those only Q-14 changed (the constants `FENCE`, `NO_OK` and `LONG`, T1 and T3); Q-K1 changed in its Change and Captain lines, Q-K2 in its rule and Rejected lines. Mutation table: M10 to M14 are new, M1 is now 18 (was 10); M2 to M9, N1 and N2 are as they were. Nodes: the new file 24 (was 16), the command 50 (was 42), red-before 26 failed and 24 passed (was 18 and 24). Text: D3, D7, the option table and two rejected designs in section 2, one bullet in section 1, sections 4, 8, 10 and 11, A1 and A7 in section 15, section 16. Commits, subjects, paths and placeholders are as they were.

## 14. Verified Against Codebase (2026-12-24; `aa6cc8a6f`, this worktree)

Read again for v2:

```
src/probos/tools/browser/actions.py:1135-1162    _parse_verify_response: the fence lines, the two prose branches, ok and observation
actions.py:1165-1333                             action_verify: the one caller (:1312), the event's five keys (:1318-1327)
actions.py:1149,1156,1159,1162                   the lines Q-1 builds on, one occurrence each in the file (M14's Old is :1162; M10 to M13 anchor on Q-1's new text)
src/probos/tools/browser/compute_use.py:205-306  the handshake: ok is not True refuses (:277-306); the observation is copied as text (:290, :305)
compute_use.py:62                                the coordinate parser's own fence line, in another file; not touched
src/probos/tools/browser/tool.py:917-937,983-998,1009-1033   the dispatch; an exception becomes the tool's error; the output is passed on whole
tests/test_ad706c_1_browser_verify.py:165-315    the ten tests; the one parser test (:311-315) uses prose
scripts/gen_ad_ledger.py:137-143                 the status words
```

Read for v1, not read again except where listed above:

```
src/probos/types.py:310-377,380-399              LLMRequest, LLMResponse (content, error; no text), llm_response_text
actions.py:1384-1389                             classify_action answers 3 for compute_use_click before anything else
src/probos/tools/browser/compute_use.py:82-368   the handler: budget, screenshot, the read :213, parse_error :224-231, handshake :255-306, click :324-342
compute_use.py:205                               the tier's own token budget, else 256
src/probos/tools/browser/tool.py:98-128          the agent-facing vocabulary; compute_use_click left out on purpose
tool.py:791-805,859-906                          the vocabulary refusal; the tier; the confirmation gate
tool.py:1589-1641                                token: made, spent once, checked for session, action and age; the seed helper
src/probos/tools/browser/session.py:621-645      the click's counters
src/probos/cognitive/llm_client.py:1556-1557     vision and compute_use have no fallback tier
llm_client.py:1669-1671                          the tier's max_tokens applies only to a request at 2048
llm_client.py:1777-1804,1878-1992,2066           an empty or failed attempt ends as a response with error set, not a raise
llm_client.py:2163-2182,2364-2376                api_format openai: the payload has no think key
llm_client.py:2392-2397                          empty content falls back to the message's reasoning text
llm_client.py:1357,2479                          "think": False is sent only on the two ollama-native calls
config/system.yaml:50-62,92                      vision: qwen3.6:27b, api_format openai, 8192 tokens; compute_use: all null
config/system.yaml:709,1441,1516,1549            browser offer on, browser tool on, tier-3 confirmation on, DM action dispatch off
src/probos/config.py:588,1359                    llm_max_tokens_vision (default None); require_confirmation_for_tier_3 (default True)
git show 28784471e                               why the vision tier's budget exists: 2048 went to reasoning on qwen3.6:27b
src/probos/cognitive/agentic_dispatch.py:186-188,252-254,1192-1217,3803-3834   the read-only offer; the approval inbox
src/probos/cognitive/dm/reply_pipeline.py:1106-1114,1204-1212; src/probos/routers/agent_actions.py:75-83   both go through BrowserTool.invoke
src/probos/event_persistence.py:175              BROWSER_VERIFY_OBSERVED is on the not-durable list
src/probos/provider_setup.py:55-58               comments that name lines of both files; every added line is below them
tests/test_ad706c_1_browser_verify.py:69-143     the stand-ins the new file imports
tests/test_bf701_browser_action_vocabulary.py:168-200   the click is absent from the offer and refused at the gate
tests/test_bf695_playwright_host.py:912-915,931-938     the page accesses, by function name
PROGRESS.md:1-2; DECISIONS.md:11-12              the two tracker anchors, one occurrence each
.github/agents/orchestrator.agent.md:176,181     Broad-gate currency; Selected gate status: not in effect
```

## 15. Absence Verified (2026-12-24; A7 for v2)

```
A1  CLAIM: only the stand-ins of the two AD-706c files pin the old read
    RUN:   rg "empty vision response|parse_error|_parse_verify_response|_parse_coordinate_response|BROWSER_VERIFY_OBSERVED|action_verify|
           compute_use_click|getattr\(response, .text." over the repository without prompts/; grep -rn '"verify"' over tests
    FOUND: "empty vision response": actions.py:1144 only, no test. parse_error of the click: test_ad706c2 :322 (text that is no JSON, stays).
           _parse_verify_response: test_ad706c_1 :313 (prose, stays). BROWSER_VERIFY_OBSERVED: test_ad706c_1 :303 (stays), and two name lists
           (ad1433_eventtype_members.py:174, test_ad1195_event_persistence_contract.py:93). action_verify: test_bf695 :912 (page accesses) and
           comments. compute_use_click: vocabulary and tier tests (bf701, bf706, ad1160, ad1208), approval payloads (ad1212_1216,
           approval_ui_bridge, ui/e2e, AgentActionLog.test.tsx), and test_ad745_pipeline_dispatch.py:134 (its confirmation). Other
           "parse_error" hits belong to other modules
    HOLDS: yes
A2  CLAIM: nothing in src/ runs the click's handler except BrowserTool's dispatch
    RUN:   rg "dispatch_action\(|_HANDLERS\b|_AGENT_ACTION_SET|seed_confirmation_token" over src; the A1 search for action_compute_use_click;
           grep "browser_tool\.invoke\(|tool\.invoke\(" over src/probos
    FOUND: the handler: actions.py:1342-1343 (registered in _HANDLERS), tool.py:931-932. _HANDLERS is read only by dispatch_action
           (actions.py:348), called only at tool.py:950, after the gate. BrowserTool.invoke is called at reply_pipeline.py:1210,
           agent_actions.py:81 and registry.py:501. seed_confirmation_token has no caller in src
    HOLDS: yes for this repository. A plugin is outside the search
A3  CLAIM: nothing reads BROWSER_VERIFY_OBSERVED or a verify answer's skipped_reason
    RUN:   rg "browser_verify_observed|BROWSER_VERIFY_OBSERVED|BrowserVerify" over src and ui/src; rg "skipped_reason|browser_verify|empty vision"
           over ui without node_modules; rg '"skipped_reason"' over src
    FOUND: the enum member, the emit, its log line and the not-durable list; nothing in ui. skipped_reason of verify is written in
           actions.py only; compute_use.py reads ok and observation of the answer
    HOLDS: yes. The agent reads the tool's output as text
A4  CLAIM: no test or tool pins a hash or a line number of a file this item changes
    RUN:   grep -rlE "actions\.py|compute_use\.py" over tests and scripts; grep "test_ad706c_1_browser_verify|test_ad706c2_compute_use" over the
           repository's text files; rg "browser/(actions|compute_use)\.py" over the repository without prompts and trackers
    FOUND: file_write_census, test_ad1337_per_run.py, test_ad1344 (all by function name, none of these two handlers); test_bf695 (page
           accesses by function name); test_ad1346_admission_service.py and test_ad1337_render_seam.py (session.py, tool.py);
           ad1343_seam_registry.py, guard_name_allowlist.txt, test_ad745_episode_anchor.py (routers/agent_actions.py);
           file_durations.json (durations of the two test files). Source reads: test_ad706c2 :429, :441 and
           test_ad1179_parameter_vocabulary_guards.py:200, whose texts stay. No hash
    HOLDS: yes for pins that name the file. A test that hashes a whole folder without naming files would not show here; the broad gate
           covers that
A5  CLAIM: the new names collide with nothing, and the new text's guard names are real
    RUN:   grep -rln "BF-1125|bf1125|bf-1125" over src, tests, prompts, docs, scripts, config, PROGRESS.md, DECISIONS.md; grep of
           llm_max_tokens_vision over src
    FOUND: none; config.py:588
    HOLDS: yes
A6  CLAIM: no UI file on main is touched or reads what changes
    RUN:   A3's search over ui
    FOUND: none
    HOLDS: on main. The HXI lane's unmerged branches were not read
A7  CLAIM: nothing depends on the empty observation that a JSON reply without a verdict had (v2, for Q-1)
    RUN:   rg '_parse_verify_response|"observation"|BROWSER_VERIFY_OBSERVED|browser_verify_observed' over the repository's .py, .ts, .tsx, .js
           and .yaml files; rg "verify_observation|browser_verify_observed|BROWSER_VERIFY_OBSERVED|CLICK_ABORTED|click_aborted" over the
           repository without prompts/; rg "browser_verify|verify_observation|skipped_reason" over ui without node_modules
    FOUND: the parser: its definition, one call (actions.py:1312) and one test (test_ad706c_1 :311-315, prose). Its observation goes on to
           the tool's output, to the event (actions.py:1325) and, for the click, as text into the aborted event and the answer
           (compute_use.py:290, :305); no code branches on it, and the click decides on ok alone (:277-278). Both events are otherwise
           named only by their members, the not-durable list, name lists and two tests of the emit. verify_observation: no reader. ui:
           no match. The other "observation" hits are the avatar readers' own parsers and unrelated fields
    HOLDS: yes for this repository, with the limits of A2 and A6. The agent gets text where it got ""
```

**Not verified:**
- F1, F2 and the broad gate.
- A live ship: what `qwen3.6:27b` answers, how many tokens it spends first, and how long it takes. By reading, this route does not turn reasoning off; the commit cited in section 1 is the only measurement, and it was not repeated. How often that model leaves out the boolean `ok` is unknown as well; Q-1 only makes such a reply readable.
- The running vessel's configuration and grants (only the repository's `config/system.yaml` was read), and how often crew call `verify`.
- The unmerged branches of the HXI lane (A6), and plugins (A2).

## 16. Prior Art and Blind Spots

- **Internal.** BF-988 (#1523 F-19): `llm_response_text`; adopted whole. AD-706c-1 and AD-706c-2: the skip convention, the parser's rule for text that is no JSON (now applied to JSON without a verdict too) and the handshake; kept. `28784471e` (AD-732): the tier's token budget; honoured here. BF-701 and BF-706: why the click is not offered; kept.
- **External.** None sought: a wrong field name in ProbOS's own plumbing, with no outside analogue that would change the choice.
- **Blind spots, each decided.** (1) The field alone would probably not be enough on the reference model: D4. (2) An outage never raised, so its own branch was not reached: D2. (3) Text beside an error could pass for a verdict: T2 and T7, M3 and M4. (4) The issue took the click for merely unconfigured; it is refused earlier, and the gate behind that is now pinned with the handler: D5, T5, M9. (5) `verify` reaches fewer agents than the issue says (section 1): it does not change the repair, and offering it more widely is not part of this item: considered, deferred. (6) A spent budget arrives as reasoning prose, not as an empty reply: D3 shows it, and the live check looks for it. (7) F1 had a sibling: a reply on the fence line itself was emptied before it was read. Q-1 covers both, so an empty observation without a reason stands only beside a verdict: T3, M10, M13. (8) A verdict on the fence line is reported as words, not read as a verdict: considered, deferred, because an honest `None` is safe for both callers. (9) JSON nested deeper than Python's limit would raise in the parser, as on the base; by reading, `BrowserTool` returns that as the tool's error (`tool.py:983-998`) and the click refuses (`compute_use.py:266-276`). No model reply of that shape is expected, and no code is added.
