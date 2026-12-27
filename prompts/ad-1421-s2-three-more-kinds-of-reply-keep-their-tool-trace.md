# AD-1421 slice 2 -- three more kinds of reply keep the reference to their tool trace

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.1, after review round 1; section 16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.2, after review round 2; section 17; text only)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.3, after review round 3; section 18; text only)
**Status:** v1.3, ready for the rebuild of C0 and review round 4 (text only). Item 1 of a batch of two; the other is slice 3 of AD-1358 (#1750), `prompts/ad-1358-s3-a-shared-past-nobody-raised-is-checked-before-it-is-sent.md`.
**Issue:** #2066 (stays active: slices 3 and 4 follow).
**Dependencies:** AD-1421 slice 1 (merged). No code of the other item.
**Base:** `G:\tmp\bld-s2guard` = `origin/main` `9b5fc0689362` + AD-1379 slices 1 and 2 + BF-1145. Every line number below is a reading of that tree. v1.1 is built on the committed tip of the AD-1379 batch. That batch and this item share one product file, `startup/finalize.py` (its block is at base `:5954`, the six here at `:3396-3465`), and the two trackers; no test file (section 14).
**Number:** AD-1421, already in use. No new number.
**Size:** six product files, one new test file, 25 nodes. No setting, no baseline file, no UI change.
**Text:** ASCII. Three stems and the ledger's status words stay out of prose, tracker and commit text; existing identifiers inside code are the declared exception.

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell; save a `.py` file and run it. "Access is denied (os error 5)" before a command starts is reported as a possible Defender block, not reworded. Defender settings are never changed.

## 1. Problem

A reply that used tools has a trace, and its `IntentResult.metadata` (or the run's outcome) carries the reference. An ordinary one-to-one reply writes it on its row. Three other agent rows are written in the same conversation without it:

| Row | Where | Metadata today |
|---|---|---|
| inline `@callsign` in the main chat | `routers/chat.py:655-661` | `intent_id`, `source` |
| a held turn answered after the model recovers | `startup/finalize.py:3456-3466` | `source` |
| a work item's acknowledgement | `cognitive/cognitive_agent.py:2541-2547` | `intent_id`, `work_item_id` |

So the own-trace section of slice 1 cannot list those replies, and the profile's "consulted" evidence is blank for them.

## 2. Decisions

### 2.1 No schema, stored format or wire shape changes (not a Captain boundary)

`metadata` is an existing JSON column holding an open dict. `tool_trace_ref` is an existing optional key of it, already written on direct replies (`routers/agents.py:2916-2951`) and promoted reports (`promoted_report_delivery.py:100-121`), and the three readers of a row's key (`own_trace.py:93-95`, `dm/earlier_lookup.py:80-82`, `ConsultedEvidence.tsx:17`) treat an absent key as "no trace". Three more rows now carry it. Old rows stay as they are, no migration, one revert undoes it.

### 2.2 Where the reference is checked

| Rank | Option | Verdict |
|---|---|---|
| **1** | One small pair in `trace_analysis.py`: `result_trace_ref(result)` reads it, `trace_ref_metadata(value)` returns `{"tool_trace_ref": ref}` for 64 lowercase hex and `{}` otherwise | **chosen**: a row gets a valid reference or no key |
| 2 | Copy the value as it is | a malformed value would reach stored rows |
| 3 | Move the two existing writers to the helper too | wider than the issue; considered, later |

### 2.3 How a held turn carries it

`DeferredTurnQueue` calls `dispatch` for text and `post` with text. The reference must travel with the answer and never with a note.

| Rank | Option | Verdict |
|---|---|---|
| **1** | `HeldAnswer(text, tool_trace_ref)`: `dispatch` may return it or a plain `str`; `post` gets a fourth argument only when there is a reference | **chosen**: the queue's three notes cannot carry one, and the three test files with fakes stay as they are |
| 2 | A side dict in `finalize` between `_dispatch` and `_post` | a stale reference could reach a note |
| 3 | A `str` subclass | lost in `compose_bypass_reply` |
| 4 | A changed signature for every `post` | churn in tests, no gain |

### 2.4 How the work item carries it

The run already reports through `failures_sink`. It gains one key, `tool_trace_ref`; the fallback path writes the same key from its `IntentResult`. The row reads one place.

### 2.5 N3 of slice 1

`own_trace_enabled` says that it never raises an `Exception`. Its handler reads `type(exc).__name__` and writes a warning, and either can raise. **Docstring only**: the one caller, `own_trace_for_prompt`, already guards it. Changing the handler would add code for a case no supported caller reaches unguarded.

### 2.6 Effects that no switch governs (declared)

1. **BF-1013's earlier-lookup check** reads references on the agent's last three rows. It now sees lookups of these rows, so its sentence is rightly left off more often.
2. **The profile's consulted evidence** (`ui/src/components/profile/ConsultedEvidence.tsx:16-23`) shows for any agent row with a valid reference, so these rows gain it.
3. **The own-trace section** stays behind its switch, off by default.

### 2.7 The twelve declared items of slice 1

| Item | This slice |
|---|---|
| 1, an attachment store not built yet is built when a traced reply exists | wider: more conversations hold a traced reply |
| N3 | narrowed (2.5) |
| the other eleven declared items | untouched |

### 2.8 Standing decisions and the Captain

The record is told as it is (SD-12, SD-13). No reader, permission, control or authority changes. **Nothing here needs the Captain.**

### 2.9 A reference that cannot be read costs the reference, never the reply (review round 1)

**What this slice adds between a run's result and its stored row, read from the diff of C1 (`G:\tmp\bld-gatea2`, 2026-12-27), and whether it can raise:**

| Path | Statement | Can it raise |
|---|---|---|
| inline | `from probos.cognitive.trace_analysis import result_trace_ref, trace_ref_metadata` (`routers/chat.py:644`): after the result, before the append's own guard at `:656` | yes, and it is not guarded: a failed import is a programming failure and leaves the route, as the `DmReply` import two lines above it (`:642`, on the base too) does. It is no read of a reference, so the rule of this section does not cover it |
| all but the tool loop | `getattr(result, "metadata", None)`, also as the second read after `DmReply.from_intent_result` | yes: guarded in the helper |
| the same | `metadata.get("tool_trace_ref")` on a plain dict: it compares keys | yes (F-A2): now inside the same guard |
| the same | the handler's own diagnostic | yes (F-A2): now there is none |
| tool loop | `getattr(outcome, "tool_trace_ref", None)` | yes (F-A1): now guarded |
| all | `_is_trace_ref(value)`, `trace_ref_metadata(value)` | no: the exact type is checked first, then a regular expression reads a plain `str` |
| held turn | `HeldAnswer(...)`, `isinstance`, the unpacking, `if tool_trace_ref`, the fourth argument | no: values the helper or `HeldAnswer` made |
| work item | write and read of one key of `_dispatch_failures` | no: a plain dict with this function's own text keys |

The slice adds no await, so no new place where a cancel can arrive. A `BaseException` is not caught, as before.

**F-A2, the helper:**

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **(A) The whole body in one guard that returns `""`, and no diagnostic** | The claim is then true by reading: no statement stands outside, and the handler returns a constant. One block serves all four calls |
| 2 | (B) Each caller guards its own call | Four guards for one property, and a fifth caller can forget it |
| 3 | (C) Withdraw the claim and record the defect | Three readable replies stay lost where the base kept them |

A diagnostic inside a guard of its own was considered: four lines more for a case that only injected faults reach. **The cost, declared:** such a row looks like the row of a reply without tools, and nothing is logged.

**F-A1, the tool loop's outcome:**

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **(A) A small guard at the read; the value is None when it fails** | Four lines at the one place that reads an outcome |
| 2 | (B) One never-raising helper for results and outcomes | They differ in where the reference stands (`metadata` or an attribute), so it needs a second helper or a reader passed in: more code than the guard |
| 3 | (C) Record it | A readable answer stays lost where the base kept it |

**The line above it,** `failures_sink["tool_failures"] = getattr(outcome, "tool_failures", None)`, is unguarded on the base too, and so are `outcome.denied_tools` and `outcome.final_text` after it. That does not make the new line right: an outcome whose reference alone cannot be read was answered on the base. The old lines are not this slice's and stay; the first is recorded with the wave's follow-up.

## 3. Operation order and commits (the batch)

| Step | What |
|---|---|
| C0 | both contracts. Subject: `docs(dm): contracts for three more traced replies and a shared-history check (#2066, #1750)`. Body ends `Refs #2066.` then `Refs #1750.` |
| F0-T | write Q-T7's file only, on the unchanged product: 14 failed, 11 passed |
| C1 | **this item**: Q-T1 to Q-T7. Subject: `dm: inline, held and work-item replies keep their tool trace reference`. Body ends `Refs #2066.` |
| C2 | slice 3 of AD-1358, per its own contract |
| C3 | the trackers of both, one ledger run. Subject: `docs(trackers): record three more traced replies and the shared-history check (#2066, #1750)` |
| Gate | merge main first; one broad gate: `PY scripts/run_test_gate.py --label ad-1421-s2-ad-1358-s3 --receipt logs/gates/ad-1421-s2-ad-1358-s3.receipt.json`; one PR |

This item goes first because it is smaller and moves no setting. The two could be built in either order. **No product or test file is touched by both**: this item has `trace_analysis.py`, `deferred_turns.py`, `cognitive_agent.py`, `own_trace.py`, `finalize.py`, `chat.py`; the other has `dm/shared_history.py`, `dm/reply_pipeline.py`, `dm/lookup_claim.py`, `recreation/history.py`, `config_models/agentic.py`. Only the two trackers are shared, and their blocks apply in turn on the same anchors.

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. Every commit body ends with the attribution line in force.

**May not:** change what a held turn says, when it is replayed, who may read a trace, or the UI.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; F0-T other than 14 failed and 11 passed; any existing test that needs a change.

## 4. Tests

New file `tests/test_ad1421_s2_three_more_replies_keep_their_trace.py`: 13 functions, 25 nodes.

| Node | Proves | On the base |
|---|---|---|
| T1 | inline `@Ezri` through the real route and bus: the row holds the reference | red |
| T2 (5) | absent, short, upper-case, non-text or unreadable reference: the row is exactly as before | green (guards) |
| T3 | a held turn through the real wire: the row holds the reference | red |
| T4 (2) | a held turn without one, or with one that cannot be read: answered at the first try, and the row is exactly as before | green (guards) |
| T5 | a held turn given up: its note holds no reference although the empty answer had one | green (guard) |
| T6 | the queue passes four arguments for a traced answer and three for a plain one | red |
| T7 | work item, fallback path: the row holds the reference | red |
| T8 | work item, tool-loop path: the row holds the reference | red |
| T9 (2) | work item, fallback path, without one or with one that cannot be read: the row is exactly as before | green (guards) |
| T10 | **the seam**: a trace from the real producer, an inline row from the real route, and slice 1's section lists its call | red |
| T11 (7) | `trace_ref_metadata`: one valid value, six that give `{}` | red |
| T12 | `result_trace_ref` never raises: the accessor, the key comparison (its premise asserted), and a logger that raises when used | red |
| T13 | work item, tool-loop path: an outcome whose reference alone cannot be read is still answered, and its row is as before | green (guard) |

"Unreadable" is a plain dict with a key that hashes like `tool_trace_ref` and raises when compared (`_BadKey`). The base never looks that key up.

**Red on the base: 14** (T1, T3, T6, T7, T8, T10, T11 all, T12). **Green: 11** (T2 five, T4 two, T5, T9 two, T13).

**On v1's C1: 5 red** (T2, T4 and T9 unreadable, T12, T13) and 20 green. Of the five, T12 alone is red on the base too, because the helper is missing there; the other four are the regressions of round 1.

**Existing tests that move:** none. Read for it: `test_ad1230_deferred_turns.py`, `test_bf1023_late_call_greeting.py`, `test_bf791_bf792_bypass_egress.py` (fakes return `str`, `post` takes three), `test_ad1378_s0_entry_points.py`, `test_ad1156_plan_mode_learning.py:636` (reads `source` only), `test_ad839_work_item_dispatch.py`, `test_ad1248_slice_a_gaps.py:226-248, 369-390` and `test_ad1248_slice_b.py:125-155` (source strings, all kept: see section 10).

**The 35 tests that scan the source tree** (`g1-tests.txt`), those that could trip:

| Test | Why it could | What I read |
|---|---|---|
| `test_ad1375_s1a_conclusions_and_census` | a stored time taken from the clock | no new line subtracts a time, calls `age_seconds()` or compares `next_due`: no census row |
| `test_ad1248_slice_b` | every read of a sent result's `.result` composes | no new `.result` read; the two compositions in `chat.py` stay two |
| `test_bf791_bf792_bypass_egress` | every writer of a chat row is listed | no new `append_message` |
| `test_ad1343_seam_registry`, `test_ad1346_*` | new seams, stores or effects | none added |
| `test_ad1270b_architecture_fitness` | class size | `CognitiveAgent` is listed for lines and methods; no method added |
| `test_layer_boundaries` | imports | `routers`, `startup` and `cognitive` already import `probos.cognitive.*` |
| `test_ad1156_plan_mode_learning` | drives the held-turn wire | text unchanged |

The other tests in that list look for things this item does not add. All 35 run once, on C2.

## 5. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1421_s2_three_more_replies_keep_their_trace.py -q -n 0`

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| D1 | `routers/chat.py` | `**trace_ref_metadata(result_trace_ref(result)),` | (nothing) | 2 | T1, T10 |
| D2 | `startup/finalize.py` | `metadata={"source": "deferred_turn", **trace_ref_metadata(tool_trace_ref)},` | `metadata={"source": "deferred_turn"},` | 1 | T3 |
| D3 | `cognitive/deferred_turns.py` | `            if tool_trace_ref:` | `            if True:` | 1 | T6 |
| D4 | `cognitive/cognitive_agent.py` | `failures_sink["tool_trace_ref"] = getattr(outcome, "tool_trace_ref", None)` | `pass` | 1 | T8 |
| D5 | `cognitive/cognitive_agent.py` | `_dispatch_failures["tool_trace_ref"] = result_trace_ref(result)` | `pass` | 1 | T7 |
| D6 | `cognitive/trace_analysis.py` | `type(value) is str and _TRACE_REF.fullmatch(value) is not None` | `type(value) is str` | 14 | T2 all five, T4 both, T5, T9 both, T11 upper, short, newline, empty |
| D7 | `cognitive/trace_analysis.py` | `        ref = metadata.get("tool_trace_ref") if type(metadata) is dict else None\n        return ref if _is_trace_ref(ref) else ""\n    except Exception:\n        return ""` | `    except Exception:\n        return ""\n    ref = metadata.get("tool_trace_ref") if type(metadata) is dict else None\n    return ref if _is_trace_ref(ref) else ""` | 4 | T2, T4 and T9 unreadable, T12 (v1's guard) |
| D8 | `cognitive/trace_analysis.py` | `    except Exception:\n        return ""` | `    except Exception:\n        logger.debug("AD-1421: no trace reference")\n        return ""` | 1 | T12 (v1's diagnostic) |
| D9 | `cognitive/cognitive_agent.py` | `            except Exception:\n                failures_sink["tool_trace_ref"] = None` | `            except LookupError:\n                failures_sink["tool_trace_ref"] = None` | 1 | T13 |
| N1 | `cognitive/deferred_turns.py` | `if isinstance(answer, HeldAnswer)` | `if type(answer) is HeldAnswer` | 0 | control |

The red counts are by reading. `\n` is a line break. **Campaign of record:** one run on C1 with its tree id and the sha256 of the six product files and the test file. C2 touches none of them, so no second run.

**Not pinned by a node:** the plan-mode branch of the held turn (`finalize.py:3452`) returns the same reference by the same call; the review reads it.

## 6. Generated and baseline files

The ledger pair in C3 (`docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`, by `PY scripts/gen_ad_ledger.py`). Nothing else.

## 7. Focused commands

- **F0-T:** the command of section 5 on the unchanged product.
- **F1-T (13 files; run the 12 existing ones on the base first and compare):** `PY -m pytest tests/test_ad1421_s2_three_more_replies_keep_their_trace.py tests/test_ad1421_s1_own_trace.py tests/test_ad1378_s0_entry_points.py tests/test_ad1378_s0_e2e.py tests/test_ad1230_deferred_turns.py tests/test_bf1023_late_call_greeting.py tests/test_bf791_bf792_bypass_egress.py tests/test_ad1156_plan_mode_learning.py tests/test_ad839_work_item_dispatch.py tests/test_ad1248_slice_a_gaps.py tests/test_ad1248_slice_b.py tests/test_bf1013_s2_earlier_turn_lookup.py tests/test_ad1243_consulted_evidence.py -q -n 0`
- **F2 (C3):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py -q -n 0`.
- `git diff --check` before each commit.

## 8. Premises to run first (plain scripts, scratch folder)

| Id | Check | Expected |
|---|---|---|
| PT1 | On the BASE: T1's request; print the agent row's metadata | no `tool_trace_ref` (the defect) |
| PT2 | On C1: `_handle_work_item_dispatch` with `config.agentic_dispatch.enabled = True` on the `MagicMock` runtime of `test_ad839` and `WorkItemAgenticExecutor.run` replaced | it returns, and the row's metadata has three keys |
| PT3 | On C1: count by AST the calls of `trace_ref_metadata` in `src/probos` | 3 |
| PT4 | `files\audit\census_wall_age_probe.py <worktree>` on C1 | no line without a row, no row without a line |
| PT5 | **First on the rebuilt C1.** The reviewer's `faults.py c1` from a fresh copy that holds the rebuilt files | it now stops at `trace-key-read-fails`, surface `inline`, with one stored row where the script expects none: the defect it was written for is gone. To see the other surfaces, drop the two labels and `IS_C1` from `expected_written`, and the premises on `debug_calls` and on the outcome's lost row |

**Claims that rest on behaviour I only read:** that a `MagicMock` runtime carries the tool-loop path of T8 to its row; that the real app's route and an attachment store work beside each other in T10 when the request runs in a worker thread.

**Not run, for want of a decision on live data:** how many stored rows of these three kinds exist and how many used tools. I would have asked that of a copy of the chat-thread database. The change does not depend on it.

## 9. Review brief for round 1 (GPT Diff Reviewer)

As it was run on v1. Round 2 reviews the delta of section 16; its brief is in the Architect's answer `r2s2a`.

"Round 1 on AD-1421 slice 2 (#2066), contract `prompts/ad-1421-s2-three-more-kinds-of-reply-keep-their-tool-trace.md`, commit C1 only. Three agent rows that dropped the reference to their tool trace now keep it: the inline callsign reply, a held turn's answer and a work item's acknowledgement. The consumers that must accept it are the own-trace section (`cognitive/own_trace.py`), the earlier-lookup check (`cognitive/dm/earlier_lookup.py`), the consulted-evidence route and panel, and every existing caller of `DeferredTurnQueue`. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) Each of the three rows holds `tool_trace_ref` exactly when its own run gave 64 lowercase hex characters, and is otherwise equal to the base's row. (b) The reference on a row belongs to the run that produced that row's text: a held turn's note, an empty answer or an earlier attempt never lends one, and the plan-mode branch of the replay carries its own. (c) A `dispatch` that returns a plain `str` and a `post` that takes three arguments still work. (d) No new failure path: a result without metadata, with metadata of another type, or whose attribute read raises, leaves the row written without the key. (e) Text, order, timing and retries of all three paths are the base's. (f) No stored format, schema, route or permission changes. (g) The docstring of `own_trace_enabled` now says no more than the code does. Declared, not findings: the earlier-lookup check and the profile panel now see these rows without a switch; the two older writers of the key keep their own validation; the plan-mode branch has no node of its own; `failures_sink` carries one key that is not a failure. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 10. Implementation

Blocks apply in document order. Paths are from the repository root.

### Q-T1: `src/probos/cognitive/trace_analysis.py` (one block, base `:73`)

SEARCH:
```python
_MISSING = object()
```
REPLACE:
```python
_MISSING = object()

#: AD-1203's reference: the sha256 of a stored trace, as lowercase hex.
_TRACE_REF = re.compile(r"[0-9a-f]{64}")


def _is_trace_ref(value: object) -> bool:
    return type(value) is str and _TRACE_REF.fullmatch(value) is not None


def result_trace_ref(result: Any) -> str:
    """AD-1421 S2 (#2066): the trace reference an ``IntentResult`` carries, or ``""``. Never raises an ``Exception``.

    A reply is worth more than its reference, so a result whose reference cannot be read has none. Every statement
    stands inside the guard: the lookup compares keys and can raise too, and so could a diagnostic, so there is none.
    """
    try:
        metadata = getattr(result, "metadata", None)
        ref = metadata.get("tool_trace_ref") if type(metadata) is dict else None
        return ref if _is_trace_ref(ref) else ""
    except Exception:
        return ""


def trace_ref_metadata(value: object) -> dict[str, str]:
    """AD-1421 S2 (#2066): the row metadata for a trace reference: one key, or none when ``value`` is not one."""
    return {"tool_trace_ref": value} if _is_trace_ref(value) else {}
```

### Q-T2: `src/probos/cognitive/deferred_turns.py` (eight blocks, base `:58`, `:127`, `:133-135`, `:144-145`, `:280`, `:291`, `:298-301`, `:373-375`)

SEARCH:
```python
from typing import Any, Awaitable, Callable
```
REPLACE:
```python
from typing import Any, Awaitable, Callable, NamedTuple
```

SEARCH:
```python
class DeferredTurnQueue:
```
REPLACE:
```python
class HeldAnswer(NamedTuple):
    """AD-1421 S2 (#2066): a replayed turn's text with the reference of the tool trace behind it, ``""`` for none."""

    text: str
    tool_trace_ref: str = ""


class DeferredTurnQueue:
```

SEARCH:
```python
    ``dispatch`` -- ``async (thread_id, agent_id, params) -> str``; re-runs the
    turn and returns the reply text (empty string means it failed again).
    ``post`` -- ``(thread_id, agent_id, body) -> None``; appends into the thread.
```
REPLACE:
```python
    ``dispatch`` -- ``async (thread_id, agent_id, params) -> str | HeldAnswer``;
    re-runs the turn and returns the reply text (empty string means it failed
    again), with its trace reference when it has one.
    ``post`` -- ``(thread_id, agent_id, body) -> None``; appends into the thread.
    An answer with a trace reference passes it as a fourth argument; a note
    never does (AD-1421 S2).
```

SEARCH:
```python
        dispatch: Callable[[str, str, dict[str, Any]], Awaitable[str]],
        post: Callable[[str, str, str], None],
```
REPLACE:
```python
        dispatch: Callable[[str, str, dict[str, Any]], Awaitable[str | HeldAnswer]],
        post: Callable[..., None],
```

SEARCH:
```python
                reply = await self._dispatch(
```
REPLACE:
```python
                answer = await self._dispatch(
```

SEARCH:
```python
                reply = ""
```
REPLACE:
```python
                answer = ""
```

SEARCH:
```python
            reply = compose_bypass_reply(reply)
            if reply:
                ago = format_ago(max(0.0, self._now() - entry.queued_at))
                self._deliver(entry, _ANSWER_PREFIX.format(ago=ago) + reply)
```
REPLACE:
```python
            text, trace_ref = answer if isinstance(answer, HeldAnswer) else (answer, "")
            reply = compose_bypass_reply(text)
            if reply:
                ago = format_ago(max(0.0, self._now() - entry.queued_at))
                self._deliver(entry, _ANSWER_PREFIX.format(ago=ago) + reply, tool_trace_ref=trace_ref)
```

SEARCH:
```python
    def _deliver(self, entry: DeferredTurn, body: str) -> None:
        try:
            self._post(entry.thread_id, entry.agent_id, body)
```
REPLACE:
```python
    def _deliver(self, entry: DeferredTurn, body: str, *, tool_trace_ref: str = "") -> None:
        try:
            if tool_trace_ref:
                self._post(entry.thread_id, entry.agent_id, body, tool_trace_ref)
            else:
                self._post(entry.thread_id, entry.agent_id, body)
```

### Q-T3: `src/probos/startup/finalize.py` (six blocks, base `:3396-3397`, `:3401`, `:3452`, `:3453`, `:3456`, `:3465`)

SEARCH:
```python
    from probos.cognitive.deferred_turns import DeferredTurnQueue
    from probos.cognitive.live_call import mark_live_call
```
REPLACE:
```python
    from probos.cognitive.deferred_turns import DeferredTurnQueue, HeldAnswer
    from probos.cognitive.live_call import mark_live_call
    from probos.cognitive.trace_analysis import result_trace_ref, trace_ref_metadata
```

SEARCH:
```python
    async def _dispatch(thread_id: str, agent_id: str, params: dict[str, Any]) -> str:
```
REPLACE:
```python
    async def _dispatch(thread_id: str, agent_id: str, params: dict[str, Any]) -> str | HeldAnswer:
```

SEARCH:
```python
                return str(projected.render())
```
REPLACE:
```python
                return HeldAnswer(str(projected.render()), result_trace_ref(result))
```

SEARCH:
```python
            return str(DmReply.from_intent_result(result).render())
```
REPLACE:
```python
            # AD-1421 S2 (#2066): with the trace of the run that wrote it.
            return HeldAnswer(str(DmReply.from_intent_result(result).render()), result_trace_ref(result))
```

SEARCH:
```python
    def _post(thread_id: str, agent_id: str, body: str) -> None:
```
REPLACE:
```python
    def _post(thread_id: str, agent_id: str, body: str, tool_trace_ref: str = "") -> None:
```

SEARCH:
```python
            metadata={"source": "deferred_turn"},
```
REPLACE:
```python
            metadata={"source": "deferred_turn", **trace_ref_metadata(tool_trace_ref)},
```

### Q-T4: `src/probos/routers/chat.py` (two blocks, base `:644`, `:660`)

SEARCH:
```python
            _inline_body = (
```
REPLACE:
```python
            from probos.cognitive.trace_analysis import result_trace_ref, trace_ref_metadata

            _inline_body = (
```

SEARCH:
```python
                        metadata={"intent_id": intent.id, "source": "inline_callsign"},
```
REPLACE:
```python
                        metadata={
                            "intent_id": intent.id, "source": "inline_callsign",
                            # AD-1421 S2 (#2066): the trace behind this reply, as the 1:1 route keeps it.
                            **trace_ref_metadata(result_trace_ref(result)),
                        },
```

### Q-T5: `src/probos/cognitive/cognitive_agent.py` (four blocks, base `:2491`, `:2522`, `:2546`, `:2710`)

SEARCH:
```python
        _dispatch_failures: dict = {}
```
REPLACE:
```python
        from probos.cognitive.trace_analysis import result_trace_ref, trace_ref_metadata

        _dispatch_failures: dict = {}
```

SEARCH:
```python
                    _reply = DmReply.from_intent_result(result)
```
REPLACE:
```python
                    _reply = DmReply.from_intent_result(result)
                    _dispatch_failures["tool_trace_ref"] = result_trace_ref(result)  # AD-1421 S2
```

SEARCH:
```python
                    metadata={"intent_id": intent.id, "work_item_id": work_item_id},
```
REPLACE:
```python
                    metadata={
                        "intent_id": intent.id, "work_item_id": work_item_id,
                        # AD-1421 S2 (#2066): the trace of whichever path wrote this reply.
                        **trace_ref_metadata(_dispatch_failures.get("tool_trace_ref")),
                    },
```

SEARCH:
```python
            failures_sink["tool_failures"] = getattr(outcome, "tool_failures", None)
```
REPLACE:
```python
            failures_sink["tool_failures"] = getattr(outcome, "tool_failures", None)
            # AD-1421 S2 (#2066): and the run's trace reference, for the row that shows its reply. One that cannot be
            # read costs the row its reference, never the reply.
            try:
                failures_sink["tool_trace_ref"] = getattr(outcome, "tool_trace_ref", None)
            except Exception:
                failures_sink["tool_trace_ref"] = None
```

### Q-T6: `src/probos/cognitive/own_trace.py` (one block, base `:75-76`; docstring only)

SEARCH:
```python
    An absent attribute counts as off, quietly, and so does an ``AttributeError`` from an accessor. Any other
    ``Exception`` counts as off, with one warning for each prompt. Never raises an ``Exception``.
```
REPLACE:
```python
    An absent attribute counts as off, quietly, and so does an ``AttributeError`` from an accessor. Any other
    ``Exception`` counts as off, with one warning for each prompt. The handler reads the error's type name and writes
    that warning unguarded: an ``Exception`` from either leaves this helper, and :func:`own_trace_for_prompt`, its
    caller, catches it.
```

### Q-T7: `tests/test_ad1421_s2_three_more_replies_keep_their_trace.py` (new file)

```python
"""AD-1421 S2 (#2066): inline, held and work-item replies keep the reference to their tool trace.

Contract: prompts/ad-1421-s2-three-more-kinds-of-reply-keep-their-tool-trace.md. The routes, the bus, the queue's wire and
the conversation store are real. Names this slice adds are imported inside the tests, so the file collects on the base.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor, WorkItemAgenticOutcome
from probos.startup.finalize import _wire_deferred_turns
from probos.threads import ChatThreadStore
from probos.types import IntentMessage, IntentResult
from tests.test_ad1378_s0_entry_points import EZRI, Recorder, _chat_client
from tests.test_ad1421_s1_own_trace import _FETCH, _HEADER, _Rig
from tests.test_ad839_work_item_dispatch import (
    _dispatch_intent,
    _FakeThreadStore,
    _FakeWorkItemStore,
    _make_agent,
    _make_runtime,
)

REF = "0123456789abcdef" * 4


class _BadKey:
    """A dict key that hashes like the reference's own key and raises when a lookup compares the two."""

    asked = 0

    def __hash__(self) -> int:
        return hash("tool_trace_ref")

    def __eq__(self, other: object) -> bool:
        self.asked += 1
        raise RuntimeError("key down")


class _UnreadableOutcome(WorkItemAgenticOutcome):
    """A run whose answer can be read and whose trace reference cannot."""

    def __getattribute__(self, name: str) -> Any:
        if name == "tool_trace_ref":
            raise RuntimeError("reference down")
        return super().__getattribute__(name)


def _answering(rec: Recorder, metadata: dict[str, Any], text: str = "All clear.") -> None:
    """Ezri answers on the real bus with this result metadata."""

    async def receive(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=EZRI, success=True, result=text, metadata=dict(metadata))

    rec.bus.subscribe(EZRI, receive, intent_names=["direct_message"])


def _agent_rows(store: Any, thread_id: str) -> list[Any]:
    return [row for row in store.list_messages(thread_id, limit=20) if row.role == "agent"]


def _inline_row(tmp_path: Path, metadata: dict[str, Any]) -> tuple[Any, str]:
    rec = Recorder()
    _answering(rec, metadata)
    response = _chat_client(rec, tmp_path).post("/api/chat", json={"message": "@Ezri status?"})
    assert response.status_code == 200, response.text
    thread_id = response.json()["thread_id"]
    [row] = _agent_rows(ChatThreadStore(tmp_path / "threads.db"), thread_id)
    assert row.body == "All clear."
    return row, thread_id


# -- the inline callsign reply ----------------------------------------------


def test_an_inline_callsign_reply_keeps_its_trace_reference(tmp_path: Path) -> None:
    row, _ = _inline_row(tmp_path, {"tool_trace_ref": REF})

    assert row.metadata["tool_trace_ref"] == REF
    assert row.metadata["source"] == "inline_callsign" and row.metadata["intent_id"]


@pytest.mark.parametrize(
    "metadata",
    [{}, {"tool_trace_ref": REF[:-1]}, {"tool_trace_ref": REF.upper()}, {"tool_trace_ref": 5}, {_BadKey(): REF}],
    ids=["absent", "short", "upper", "not-text", "unreadable"],
)
def test_an_inline_reply_without_a_valid_reference_is_stored_as_before(
    tmp_path: Path, metadata: dict[str, Any],
) -> None:
    row, _ = _inline_row(tmp_path, metadata)

    assert set(row.metadata) == {"intent_id", "source"}


# -- the held turn ------------------------------------------------------------


async def _held(tmp_path: Path, metadata: dict[str, Any], *, text: str = "All clear.", drains: int = 1) -> list[Any]:
    rec = Recorder()
    _answering(rec, metadata, text)
    store = ChatThreadStore(tmp_path / "threads.db")
    thread = store.create_thread(title="1:1", participants=["captain", EZRI])
    healthy = {"tiers": {"standard": {"status": "operational", "endpoint_cooldown_remaining_seconds": 0}}}
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=rec.bus,
        llm_client=SimpleNamespace(get_health_status=lambda: healthy),
    )
    config = SimpleNamespace(dm_agentic=SimpleNamespace(hold_degraded_turns=True))
    assert _wire_deferred_turns(runtime=runtime, config=config) is True
    queue = runtime.deferred_turn_queue
    try:
        assert queue.offer(thread_id=thread.id, agent_id=EZRI, params={"text": "Status?"}) is True
        for _ in range(drains):
            await asyncio.wait_for(queue.drain_once(), timeout=30)
    finally:
        await queue.stop()
    return _agent_rows(store, thread.id)


async def test_a_held_turns_answer_keeps_its_trace_reference(tmp_path: Path) -> None:
    [row] = await _held(tmp_path, {"tool_trace_ref": REF})

    assert row.body.endswith("All clear.")
    assert row.metadata == {"source": "deferred_turn", "tool_trace_ref": REF}


@pytest.mark.parametrize("metadata", [{}, {_BadKey(): REF}], ids=["absent", "unreadable"])
async def test_a_held_turns_answer_without_a_reference_is_stored_as_before(
    tmp_path: Path, metadata: dict[Any, Any],
) -> None:
    [row] = await _held(tmp_path, metadata)

    assert row.body.endswith("All clear.")
    assert row.metadata == {"source": "deferred_turn"}


async def test_the_note_of_a_held_turn_that_is_given_up_has_no_reference(tmp_path: Path) -> None:
    """Both attempts came back empty with a trace; the note is the ship's text, not an answer of that run."""
    [row] = await _held(tmp_path, {"tool_trace_ref": REF}, text="", drains=2)

    assert "still got nothing usable" in row.body
    assert row.metadata == {"source": "deferred_turn"}


async def test_the_queue_hands_over_a_reference_only_when_the_answer_has_one() -> None:
    from probos.cognitive.deferred_turns import DeferredTurnQueue, HeldAnswer

    answers: dict[str, Any] = {"traced": HeldAnswer("Clear.", REF), "bare": HeldAnswer("Clear."), "plain": "Clear."}
    posted: dict[str, tuple[Any, ...]] = {}

    async def dispatch(thread_id: str, _agent_id: str, _params: dict[str, Any]) -> Any:
        return answers[thread_id]

    def post(*args: Any) -> None:
        posted[args[0]] = args[3:]

    queue = DeferredTurnQueue(dispatch=dispatch, post=post, is_healthy=lambda: True)
    for thread_id in answers:
        assert queue.offer(thread_id=thread_id, agent_id=EZRI, params={})

    assert await queue.drain_once() == 3
    assert posted == {"traced": (REF,), "bare": (), "plain": ()}


# -- the work item ------------------------------------------------------------


async def _work_item_row(agent: Any, thread_store: _FakeThreadStore) -> dict[str, Any]:
    result = await agent._handle_work_item_dispatch(_dispatch_intent())
    assert result.success is True and result.result == "On it, Captain."
    [row] = [entry for entry in thread_store.appended if entry["role"] == "agent"]
    assert row["body"] == "On it, Captain." and row["metadata"]["work_item_id"] == "wi-1"
    return row["metadata"]


def _fallback_agent(thread_store: _FakeThreadStore, metadata: dict[str, Any]) -> Any:
    agent = _make_agent(runtime=_make_runtime(thread_store, _FakeWorkItemStore()))
    agent.handle_intent = AsyncMock(return_value=IntentResult(
        intent_id="dm", agent_id=agent.id, success=True, result="On it, Captain.", confidence=0.5, metadata=metadata,
    ))
    return agent


async def test_a_work_item_reply_of_the_single_answer_path_keeps_its_reference() -> None:
    store = _FakeThreadStore()

    metadata = await _work_item_row(_fallback_agent(store, {"tool_trace_ref": REF}), store)

    assert metadata["tool_trace_ref"] == REF


async def _tool_loop_row(monkeypatch: pytest.MonkeyPatch, outcome: WorkItemAgenticOutcome) -> dict[str, Any]:
    """The row of a work item whose run of the tool loop ended in ``outcome``."""
    store = _FakeThreadStore()
    runtime = _make_runtime(store, _FakeWorkItemStore())
    runtime.config.agentic_dispatch.enabled = True

    async def run(_self: Any, **_kwargs: Any) -> WorkItemAgenticOutcome:
        return outcome

    monkeypatch.setattr(WorkItemAgenticExecutor, "run", run)
    return await _work_item_row(_make_agent(runtime=runtime), store)


async def test_a_work_item_reply_of_the_tool_loop_keeps_its_reference(monkeypatch: pytest.MonkeyPatch) -> None:
    outcome = WorkItemAgenticOutcome(final_text="On it, Captain.", tool_trace_ref=REF)

    metadata = await _tool_loop_row(monkeypatch, outcome)

    assert metadata["tool_trace_ref"] == REF


async def test_a_tool_loop_reply_survives_a_reference_that_cannot_be_read(monkeypatch: pytest.MonkeyPatch) -> None:
    metadata = await _tool_loop_row(monkeypatch, _UnreadableOutcome(final_text="On it, Captain."))

    assert set(metadata) == {"intent_id", "work_item_id"}


@pytest.mark.parametrize("unread", [{}, {_BadKey(): REF}], ids=["absent", "unreadable"])
async def test_a_work_item_reply_without_a_reference_is_stored_as_before(unread: dict[Any, Any]) -> None:
    store = _FakeThreadStore()

    metadata = await _work_item_row(_fallback_agent(store, unread), store)

    assert set(metadata) == {"intent_id", "work_item_id"}


# -- the seam: a real trace, the real route, slice 1's section ---------------------


async def test_a_traced_inline_reply_is_listed_in_her_own_trace_section(tmp_path: Path, request: Any) -> None:
    from probos.cognitive.own_trace import own_trace_segments

    rig = _Rig(tmp_path, request)
    ref = await rig.trace(_FETCH)
    _, thread_id = await asyncio.to_thread(_inline_row, tmp_path, {"tool_trace_ref": ref})

    lines = await own_trace_segments(rig.runtime, thread_id=thread_id, agent_id=EZRI)

    assert _HEADER in lines
    assert any(f"(trace {ref[:12]})" in line for line in lines)
    assert any("1. http_fetch(" in line for line in lines)


# -- the helpers --------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (REF, {"tool_trace_ref": REF}),
        (REF.upper(), {}), (REF[:-1], {}), (REF + "\n", {}), ("", {}), (5, {}), (None, {}),
    ],
    ids=["valid", "upper", "short", "newline", "empty", "number", "none"],
)
def test_only_a_valid_reference_becomes_row_metadata(value: object, expected: dict[str, str]) -> None:
    from probos.cognitive.trace_analysis import trace_ref_metadata

    assert trace_ref_metadata(value) == expected


def test_reading_a_results_reference_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.cognitive import trace_analysis

    class _Broken:
        @property
        def metadata(self) -> Any:
            raise RuntimeError("metadata down")

    monkeypatch.setattr(trace_analysis, "logger", None)  # a diagnostic of the helper would raise
    read, key = trace_analysis.result_trace_ref, _BadKey()
    unreadable = [None, _Broken(), SimpleNamespace(metadata="text"), SimpleNamespace(metadata={key: REF})]

    assert read(SimpleNamespace(metadata={"tool_trace_ref": REF})) == REF
    assert [read(value) for value in unreadable] == ["", "", "", ""]
    assert key.asked == 1  # premise: the lookup did compare
```

### Q-TK1: `PROGRESS.md` (base `:1-2`; the entry goes above whatever entry is first; commit C3)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2066 (YYYY-MM-DD), AD-1421 slice 2 -- three more kinds of reply keep the reference to their tool trace.**
- **Why.** An agent asked why it did something is shown the ship's record of its calls, but an inline `@callsign` reply, a held turn's answer and a work item's acknowledgement lost the link to that record.
- **Change.** Each of the three rows now keeps `tool_trace_ref` when its run had one. A held turn's notes never do. Old rows are unchanged, and no stored format changes.
- **Without a switch.** The profile shows the consulted evidence for these replies too, and the earlier-lookup check counts them. The own-trace section stays off by default.
- **Next on #2066.** Slices 3 and 4.
- **Contract.** `prompts/ad-1421-s2-three-more-kinds-of-reply-keep-their-tool-trace.md`. Tests: `tests/test_ad1421_s2_three_more_replies_keep_their_trace.py`.

```

### Q-TK2: `DECISIONS.md` (base `:11-12`, the top of Era V; commit C3)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2066 -- AD-1421 slice 2: a trace reference travels with the text it explains (YYYY-MM-DD, #2066)
- **The rule.** A row that shows a run's reply keeps that run's trace reference, valid or not at all. Text the ship writes itself, such as a held turn's note, never carries one.
- **The held turn returns both together** (`HeldAnswer`), so a reference cannot reach another turn's row. A caller that returns plain text still works.
- **No format change.** The key existed on direct replies; three more rows use it.
- **Rejected.** A side table between the replay and the post, and copying the value unchecked.

```

## 11. Acceptance criteria

- [ ] T1 to T13 pass (25 nodes), 14 of them red on the base.
- [ ] A reference that cannot be read costs no reply on any of the four paths (T2, T4, T9, T13).
- [ ] Each mutant of section 5 has the stated red count.
- [ ] A row without a valid reference equals the base's row on all three paths.
- [ ] No existing test changed.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 9 `Q-` headings in document order (Q-T1 to Q-T7, Q-TK1, Q-TK2): 24 SEARCH/REPLACE blocks and 1 new file (Q-T7). `trace_analysis.py` 1, `deferred_turns.py` 8, `finalize.py` 6, `chat.py` 2, `cognitive_agent.py` 4, `own_trace.py` 1 (22 product); `PROGRESS.md` 1, `DECISIONS.md` 1. Paths in C1: 7. Placeholders: the date, twice. Test functions 13, nodes 25; before the change 14 red and 11 green. Mutants 9 (2, 1, 1, 1, 1, 14, 4, 1, 1), controls 1.

## 12. PR paragraph, tracking, what this does not change

> **#2066, AD-1421 slice 2.** An agent can be shown the ship's record of the tool calls behind its recent replies. Three kinds of reply lost the link to that record: an inline `@callsign` answer, a held turn answered after the model recovered, and a work item's acknowledgement. Each row now keeps the reference its run produced, and only a valid one. The ship's own notes about a held turn never carry one. Nothing stored changes shape. Without any switch, the profile's consulted evidence now shows for these replies and the earlier-lookup check counts them; the own-trace prompt section stays off by default. Refs #2066.

**Tracking.** Q-TK1, Q-TK2 and the ledger pair. After the merge: record slice 2 on #2066.

**Not changed:** the trace itself, who may read one, `@A @B` chat, crew-session replies, the Ward Room, agent work, slices 3 and 4, any setting.

## 13. Verified Against Codebase (2026-12-26, `G:\tmp\bld-s2guard`)

| Claim | Evidence |
|---|---|
| The inline row and its metadata | `routers/chat.py:655-661`; the captain's row at `:610-616` has another literal |
| `result` there is the bus's `IntentResult` or None | `routers/chat.py:637`, `:645-646` |
| The held turn's wire | `startup/finalize.py:3396-3399, 3401, 3452-3454, 3456-3466, 3505-3512` |
| The queue's delivery | `cognitive/deferred_turns.py:280-307, 369-381` |
| The work item's row, sink and fallback | `cognitive_agent.py:2491, 2508-2523, 2541-2547, 2709-2710` |
| `AgenticOutcome.tool_trace_ref` exists | `cognitive/agentic_dispatch.py:2458, 4682` |
| `IntentResult.metadata` carries `tool_trace_ref` | `types.py:88-94`; `cognitive_agent.py:87, 117-119` |
| `from_intent_result` reads `metadata` once, before the helper does (2026-12-27) | `dm_reply.py:928-935` |
| The outcome is read unguarded on the base too (2026-12-27) | `cognitive_agent.py:2710`, `:2712`, `:2726` |
| `WorkItemAgenticOutcome` can be built from its text alone; `tool_failures` has a default (2026-12-27) | `cognitive/agentic_dispatch.py:2443-2458`, `:2481` |
| Slice 1 reads rows by role, author and a 64-hex reference | `cognitive/own_trace.py:86-94` |
| The over-claim of N3 | `cognitive/own_trace.py:75-83` |
| Source strings that tests need, all kept | `failures_sink=_dispatch_failures`, `_body = str(_composed.render())`, `body=_body,`, `and _body:`, `result=_body or reply_text or "[NO_RESPONSE]"`, `DmReply.from_intent_result(result).render()` (twice in `chat.py`), `body=_inline_body,`, `if result is not None:` |

## 14. Absence Verified (2026-12-26)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing else in `src` builds a `DeferredTurnQueue` | Grep `DeferredTurnQueue\(` in `src/probos` | `finalize.py:3505` | yes |
| No test pins the whole metadata of the held or inline row | Grep `deferred_turn"\|inline_callsign"` in `tests` | `test_ad1156_plan_mode_learning.py:636` (source only), `test_ad1378_s0_e2e.py:360`, `test_ad1378_s0_practice_record.py:539, 578` (its own rows, a set of names) | yes |
| The queue is built in tests only with plain-text fakes or the real wire | Grep `DeferredTurnQueue\(\|_wire_deferred_turns\(` in `tests` | `test_ad1230:68`, `test_bf1023:102`, `test_bf791_bf792:255, 279`; wire: `test_ad1156_plan_mode_learning:617`, `test_ad1378_s0_e2e:224`, `test_ad1378_s0_entry_points:239` | yes |
| No name of this slice exists yet | read of `trace_analysis.py:1-110` and `deferred_turns.py` whole; Grep `tool_trace_ref` in `src/probos` | no such helper | yes for these files |
| Every product SEARCH stands once in both trees v1.1 can meet (2026-12-27) | Grep of a line of each of the 22 SEARCH blocks in `G:\tmp\bld-s2guard` and `G:\tmp\pr-gatea-base` | one hit each, on the same line numbers in both | yes |
| No fifth call of the helper in the product (2026-12-27) | Grep `result_trace_ref\|trace_ref_metadata` in `*.py` of `G:\tmp\bld-gatea` | `result_trace_ref`: `chat.py:665`, `finalize.py:3453`, `:3455`, `cognitive_agent.py:2525`; `trace_ref_metadata`: `chat.py:665`, `finalize.py:3467`, `cognitive_agent.py:2552`; the rest are imports, the definitions and the new test file | yes |
| The AD-1379 batch shares only `finalize.py` and the trackers with this item (2026-12-27) | Grep `AD-1379 S2\|BF-1145` in `*.py`, `*.md`, `*.yaml` of `G:\tmp\bld-s2guard` | product: `skill_decay.py`, `skill_framework.py`, `config_models/cognition.py`, `cognitive/dreaming.py`, `startup/finalize.py`, `agents/medical/surgeon.py`, `experience/commands/commands_memory.py`; tests: `test_ad1152`, `test_ad1270e1`, `test_medical_team` and its two new files | yes, as far as its edits carry a marker (`test_ad1270e2b`, Q-11 of that contract, carries none and is not used here); its staged diff could not be listed from here |

## 15. Prior Art and Blind Spots

- **Internal:** AD-1203 (the reference), AD-1243 (consulted evidence), BF-1013 (earlier lookups), BF-955 (promoted reports keep theirs). This slice finishes the same rule for three rows.
- **External:** none searched for this item. It carries an existing key through ProbOS's own wiring.
- **Blind spots looked at:** a stale reference on a note (2.3), a failed first attempt's reference (each attempt returns its own), readers without a switch (2.6), a result that is None (`""`).
- **Considered, later:** the two older writers on the shared helper; the main chat's `@A @B` rows; crew-session replies.
- **Inherited, not repaired here:** a `metadata` accessor that always raises fails in `DmReply.from_intent_result`, before this slice's code, on the base as well (wave follow-up).

## 16. Revision 1 (v1.1, 2026-12-27, after review round 1)

Round 1 on v1 (sha16 `9f8c57b4be5a1ab9`): NOT READY, two P2, injected-only, both regressions; properties (b), (c), (f) and (g) hold, size findings 0. The orchestrator ran the reviewer's probes again on fresh copies: the base stored a reply in each case and C1 stored none.

| Finding | Decision | What changed |
|---|---|---|
| F-A1: an outcome whose `tool_trace_ref` cannot be read aborts the acknowledgement | Option A of 2.9: a guard at that read | Q-T5, last block. T13 (new), `_tool_loop_row` shared with T8. D9 |
| F-A2: the helper guarded one statement of three, and its diagnostic could raise | Option A of 2.9: the whole body in one guard, no diagnostic, and a docstring that says so | Q-T1. T12 wider; T2, T4 and T9 one node more each. D7, D8; D6 11 to 14 |

**Why v1 missed them.** T12 gave the helper an accessor that raises and nothing else, and no test let the read of an outcome fail. The claim was checked against the guard, not against every statement of the function; the table in 2.9 does that now.

**Counts, v1 to v1.1:** functions 12 to 13; nodes 21 to 25; F0-T 14 red and 7 green to 14 red and 11 green; mutants 6 to 9. Unchanged: blocks (24, of them 22 product), paths in C1 (7), F1-T (13 files), every other block of Q-T2 to Q-T6, Q-TK1, Q-TK2 and the PR paragraph. No setting, store, import or baseline file moves.

## 17. Revision 2 (v1.2, 2026-12-27, after review round 2)

Round 2 on v1.1 (sha16 `6e464a0445e2234d`): NOT READY on one P3 about the text; F-A1 and F-A2 hold by execution; properties (a), (b), (c) and (e) hold.

| Finding | Decision | What changed |
|---|---|---|
| F-R2-1: the table of 2.9 said "every statement" and left out the inline import at `routers/chat.py:644` | One row for the import, and a heading that says what was read instead of "every" | 2.9: heading, one row |

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | The row, and the smaller heading | The reader sees the edge, and the heading claims no more than the reading behind it |
| 2 | The row alone | The word "every" stays, for the next omission to disprove |
| 3 | Move the import above the send | A product change, a new candidate and a new campaign, for a failure that ends the request either way |

**The claims of 2.1 to 2.9 were read again against the diff of C1.** One sentence got smaller: 2.1 named "every reader" and now names the three. These were tested and stay: "the three notes" of 2.3 (`deferred_turns.py:249, 316, 364`); "the one caller" of 2.5 (`own_trace.py:193`); "four calls" of 2.9 (`chat.py:665`, `finalize.py:3453, 3455`, `cognitive_agent.py:2525`); "no statement stands outside" of 2.9 (`trace_analysis.py:83-94`); "adds no await" of 2.9 (the one changed await, `deferred_turns.py:290`, is the base's with another name on its left).

**Unchanged:** section 10 whole, so the seven files of C1 are byte for byte those of v1.1; tests (13 functions, 25 nodes, 14 red and 11 green before the change), blocks (24), mutants (9 and one control), F1-T, the trackers and the PR paragraph. The campaign of record on v1.1's C1 stands if the seven sha256 match.

## 18. Revision 3 (v1.3, 2026-12-27, after review round 3)

Round 3 on v1.2 (sha16 `bf5ca5f19fae6440`): F-R2-1 is settled. NOT READY on one P3, F-R3-1, reach ordinary, a regression of the text that v1.2 brought in: a sentence of 2.9 gave a wrong number of imports.

**Decision at the brake:** continue, by deletion only. The design line is "suspect"; the choice is prose that claims to list or count everything the code does.

**What changed.** Deleted: that sentence, which v1.2 had added below the table of 2.9, and its mention in the table of section 17. The header names this revision and its review. The brief of round 4 is in the Architect's answer `brakegatea66`.

**Unchanged:** section 10, and so the seven files of C1; all test, block and mutant counts, the tracker blocks and the PR paragraph.
