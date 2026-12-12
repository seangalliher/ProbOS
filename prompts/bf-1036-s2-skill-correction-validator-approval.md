# BF-1036 (#2010), slice 2: a correction of a designed skill reaches the skill agent; a correction the runtime finds on its own asks for approval first

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- read-only consult (bf1036c), saved by the orchestrator
**Revised by:** orchestrator (Copilot), 2026-12-09: section 8, M4's killers corrected from T1, T5, T17 to T1, T17 (measured on the built tree in scratch, 21 of 22 mutants killed as named: T5's model-error reply returns before `_clean_source`, so under M4 the tests that fail are T1 to T4 and T17); no design change. Revised again by orchestrator (Copilot), 2026-12-09 17:15Z: the Status line moved to main `690250a6` (slice 1, BF-1030 S3b and AD-1393 S1 merged) after the oracle applied all 29 edits on that tree and emitted the same file blobs as on the S3b head, and the Number line records BF-1048 (#2119), filed since; no design change. Revised by `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment for S2 review round 1: F1 fixed (a declined correction gets its own `correction_declined` status, which every refusal reply carries and `approval_refusal` reads; a declined design is unchanged and recorded as #2116 AE1), F2 fixed (the patched skill's temporary module is UTF-8), F3 fixed (both correction-detector callers judge the execution they show the detector; the design callers are recorded as #2116 AE2), F4 corrected (the approval ordering, the pipeline's 11 methods, the baseline column), F5 deleted (size), F6 fixed (`total > 0`), G1 fixed (the new module joins the fast-teardown pinned set and the census joins the focused check), for 35 edits, 19 functions, 21 cases and 20 focused files. Revised again by orchestrator (Copilot), 2026-12-09 18:34Z: the baseline column of section 7 is measured, not read (the new tests ran on main `690250a6`'s source and on the round-1 head, in scratch), and T10's row says what failed; acceptance line 2 names every test that fails on the round-1 head (T11, T12, T17, T18, T19); A10's grep covers `src/probos` (`warm_boot.py` writes UTF-8 too); property 4 says what is the same; D12 and section 11 name the code they mean and A10 to A13 name the head their lines are from; no design change. Revised by `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment for S2 review round 2 (consult s2r2): R2-F1 fixed (`retrying_correction` counts running retries; the flag was lowered by the first of two overlapping retries to end) and its family fixed with it (`apply_correction` and `/correct` read the request they patch and retry before their first await, and a refused correction restores the previous text only while the runtime's text is still its own); R2-F2 fixed (A4 counts 14 sites; D1's clause is a code-size choice, not a saving); property 2, section 4's reader row and section 18's console note corrected; three limits of main's model recorded as #2116 AE3; for 23 functions, 27 cases, M1-M34 and 20 focused files. Revised again by orchestrator (Copilot), 2026-12-09 19:57Z: section 7's rows and counts for T20 to T23 are measured (base 38 of 76, round-1 head 13, round-2 head 6, each failure named), D1's sentence says what it means, two mentions of the old flag read "guard", and section 11 names the order in which two refused corrections leave a text that never ran; no design change. Revised by `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment for S2 review round 3 (brake consult s2brake): R3-F1 fixed (T22 also runs with a concurrent text equal to the correction's in a distinct string object, the case that tells `is` from `==`; M35 mutates `is` to `==`; section 8's backwards sentence is gone, and D4 says when the two differ and what identity cannot tell apart), R3-F2 fixed (property 14 covers the reads that select the request and names the restore predicate as the one read after an await; A15 records the census); no production change; for 23 functions, 28 cases, M1-M35 and 20 focused files. Revised again by orchestrator (Copilot), 2026-12-09 20:40Z: the T22 rows and the counts of section 7 (base 39 of 77, round-1 head 14, round-2 head 7, the head 28 passed) are measured, and match the Architect's text; no design change.
**Status:** Ready to build from main `690250a6` (slice 1, BF-1030 S3b and AD-1393 S1 merged). Every SEARCH outside the trackers names source or test lines that S3b and S1 do not touch.
**Number:** BF-1036 (#2010), already allocated. This item allocates none (the highest BF was BF-1047 when this was drafted; BF-1048 was filed since, #2119). This is slice 2 of 2; the issue closes after the live check.
**Dependencies:** slice 1 (PR #2117, merged).
**Estimated tests:** 1 new file, `tests/test_bf1036_s2_skill_correction_reachable.py`, with 23 test functions and 28 cases. Five existing test files change: the fakes in `test_agent_patcher.py` and `test_correction_detector.py`, one test in `test_correction_runtime.py`, and the fast-teardown pinned set in `tests/fixtures/runtime_factory.py` and `tests/test_ad1270f_shutdown_grace.py`.

---

## 1. Problem

No correction of a designed agent can run in the live system today. Four defects stop it:

1. **The model's reply is read as a string.** `CorrectionDetector.detect` passes the `LLMResponse` from `complete()` to `_parse_response` (`cognitive/correction_detector.py:103-106`). Its `text.strip()` (`:147`) raises inside the `try`, so the method returns None (`:107-109`). `AgentPatcher.patch` passes the same object to `_clean_source` (`cognitive/agent_patcher.py:109-124`), which raises `AttributeError`. Every `complete()` returns `LLMResponse` (`cognitive/llm_client.py:250`, `:1462`, `:2920`; `types.py:338-348`). The test fakes return `str` (`tests/test_agent_patcher.py:54-56`, `tests/test_correction_detector.py:24-26`), so the tests passed.
2. **The shell never records the request text.** `/correct` gives `runtime._last_execution_text` to the detector (`experience/commands/commands_plan.py:247-252`). The detector returns None when it is unset (`correction_detector.py:86-87`). The interactive shell runs requests through `ExecutionRenderer.process_with_feedback` (`experience/shell.py:362`). That sets `_last_execution` (`experience/renderer.py:523`) but never the text; only `runtime.py:5930` and `:6406` set it.
3. **A skill record is looked up by agent type.** `find_designed_record` matches `record.agent_type == agent_type` (`self_mod_manager.py:275-286`). A skill's agent type is the type it was attached to (`cognitive/self_mod.py:664-673`), usually `skill_agent`, which several skills share. The detector only sees the agent id in the DAG summary (`correction_detector.py:133-141`).
4. **A skill patch is checked with `CodeValidator`.** `AgentPatcher.patch` checks every patch this way (`agent_patcher.py:133-141`), and `CodeValidator` refuses a module with no `BaseAgent` subclass. Startup passes only that validator, by reaching into the pipeline's private `_validator` (`startup/cognitive_services.py:577-581`). The `SkillValidator` it builds at `:286` goes to the pipeline only.

Behind these, once they are fixed:

- **No approval check on detected corrections (#2116, Y1).** A correction the runtime detects on its own (`runtime.py:5975-6011`) is patched and hot-swapped without the approval check a design passes (`self_mod.py:195-240`). Today defect 1 keeps that path dead; fixing it makes the path live for every strategy.
- **The runtime's retry reruns the correction text.** `:5930` overwrites `_last_execution_text` before `:5979` and `:5995` read it. The retry (`self_mod_manager.py:152-163`) then reruns the correction text, and detection runs again inside it.
- **`apply_correction` writes an agent record for a skill.** It calls `store_agent` (which writes `agents/<agent_type>.py`) and the Oracle `agent` write (`:132-150`) for a skill record too.
- **`/correct` misreports the retry.** It reads `success`/`total`/`completed` (`commands_plan.py:308-311`). An NL result carries `node_count`/`completed_count` (`cognitive/decomposer.py:852-859`), so every retry prints "Retry did not fully succeed".

## 2. Solution

1. **Approval** (`SelfModificationPipeline.approve_correction`, called by the runtime after the detector's classification call and before the patch-generation model call):
   - It applies the design's policy to a correction the runtime detected on its own, for every strategy.
   - Approval not required: proceed.
   - Required with no callback: refuse with BF-877's `approval_unavailable` marker.
   - The callback declines or raises: refuse, with a status of its own (`correction_declined`) that `approval_refusal` reads too. A declined design keeps `rejected_by_user`, which it does not read (#2116 AE1).
   - `/correct` is the Captain's explicit approval and is not asked again.
2. **Reach:**
   - The detector and the patcher read `LLMResponse.content`; the patcher treats an error reply as a failure.
   - The shell records the request text of its last execution.
   - A skill record is found by its intent.
   - `AgentPatcher` checks a skill with `SkillValidator` (S2-D1). Startup passes the pipeline's public `validator`/`sandbox` and the `SkillValidator` it builds.
   - The patcher writes a skill's temporary module as UTF-8, as the design path does (D13).
   - Both detection callers tell the detector whether the execution they show it succeeded, judged from that execution (D12).
3. **Store:** `apply_correction` skips `store_agent` and the Oracle `agent` write for a skill (S2-D2).
4. **Retry:**
   - The runtime keeps the previous request's text for the detector, the patch and the retry. `/correct` reads the request's text once, before its first await, and `apply_correction` reads the request to retry before its own first await (round 2).
   - `SelfModManager.retrying_correction` is True while any correction's retry runs (a count of running retries), and the runtime does not look for a correction then.
   - A refused correction restores the previous request's text only while the runtime's text is still its own (round 2).
   - `/correct` reports the retry from `node_count`/`completed_count`.

Heavier designs rejected:
- **A shared approval service for designs and corrections:** one method reproduces the policy, and the design path's gate is unchanged.
- **Detection in the shell's renderer path:** `/correct` is the shell's correction path, and plain text there was never a correction.
- **Restoring records at warm boot:** not needed to correct a skill in the session that designed it (recorded as a limit).
- **A transaction around the attach:** that is AA1's scope.

## 3. Decisions

- **D1 (S2-D1). The patcher validates with the validator the design used.**
  - `AgentPatcher(..., *, skill_validator=None)`.
  - `strategy == "skill"` calls `skill_validator.validate(source, record.intent_name)`; other strategies keep `CodeValidator`.
  - With no skill validator wired, a skill patch fails with "Validation failed: no skill validator is wired". The model is still asked once before that failure, because the check sits with the validation after the reply: one place decides, at the cost of the call (a code-size choice, not a saving; a check before the call would save the call). Production always wires it.
- **D2 (S2-D2). No agent record for a skill.** `store_agent` and the Oracle `agent` write run only when `strategy != "skill"`. The skill's attach already ran `store_skill` and the Oracle `skill` write (`runtime.py:7011-7035`).
- **D3 (S2-D3, widened). Approval, for every strategy.**
  - `approve_correction(agent_type, intent_name, explanation)` returns None (go ahead) or `(status, reply)`.
  - `(APPROVAL_UNAVAILABLE, CORRECTION_APPROVAL_UNAVAILABLE_DETAIL)`: approval is required and no callback is wired. A WARNING is logged.
  - `(CORRECTION_DECLINED, CORRECTION_DECLINED_DETAIL)`: the callback declined or raised. `CORRECTION_DECLINED` (`"correction_declined"`) is a status of its own: `approval_refusal` does not read a declined design's `rejected_by_user`, and reusing that status here would change what a declined design does (#2116 AE1).
  - The runtime calls it after the record is found and before `patch`. With no pipeline it refuses as unavailable.
  - Widened because D6 makes Y1 reachable: without this, an agent correction in HXI chat or a scheduled task would hot-swap code unapproved.
- **D4. The refusal reply.**
  - Shape: `{"results": {}, "input", "response": reply, "self_mod": {"status", "error": reply}, "correction": {"success": False, ..., "changes": reply}}`.
  - Every refusal carries `"self_mod"` with the status `approve_correction` returned. `approval_refusal` reads both correction statuses, so a task scheduler, cron or persistent task records the request as refused, not run, and a refused DAG resume keeps its checkpoint (`task_scheduler.py:151`, `workflow_cron.py:206`, `persistent_tasks.py:398`/`:505`). Nothing ran in either case. (Round 1 attached it only to `APPROVAL_UNAVAILABLE`; a declined correction then read as completed work.)
  - `_last_execution_text` goes back to the previous request, because nothing ran, but only while it is still this request's own text (`if self._last_execution_text is text`). Another request may have started while this one waited on the detector or the approval and written its own text; an unconditional restore put the previous request back over it (round 2). The check is identity, not equality. For strings `is` implies `==`, so the two differ only for a concurrent request whose text equals this one's in a distinct string object, as text read from another request normally is: `==` would restore the previous request over it, and `is` does not (T22's `equal` case, M35; round 3). A request that passes this very object (a caller re-submitting the same string, or a string CPython shares, such as a one-character text) cannot be told apart and is restored over; its text equals this one's.
- **D5 (S2-D4).** Test 17 crosses every changed seam of an applied correction: the real `cmd_correct`, `CorrectionDetector`, `find_designed_record`, `AgentPatcher` with the real validators, `apply_correction`, the runtime's `_add_skill_to_agents`, a real `KnowledgeStore` and a `SkillBasedAgent`. Test 19 crosses a declined correction into the real `TaskScheduler` and `PersistentTaskStore.resume_dag`. Tests 20 to 23 cross the overlaps of round 2: two retries through the runtime's guard, a second caller during the attach, and a request during the runtime's and `/correct`'s detection.
- **D6. Read `LLMResponse.content`.** The patcher fails on `response.error` with "LLM call failed: <error>", as the design path refuses an error reply (`skill_designer.py:119-124`).
- **D7. Previous text and the retry guard.**
  - `process_natural_language` keeps `previous_text` before `:5930` overwrites it; `/correct` reads `last_text` before its first await. The detector, the patch and the manager's retry use that copy, so a request that runs while the detector or the patcher waits on the model does not change which request is patched and retried (round 2).
  - `apply_correction` reads the request to retry at its top, before its first await. Both callers set it just before the call, and another correction's caller can set it again while the attach or the store awaits (round 2).
  - `SelfModManager.retrying_correction` is True while any correction's retry runs. It counts running retries: raised as the last statement before the retry's `try`, lowered in its `finally`, so every exit (return, raise, cancellation) lowers it once and it never goes below zero. A flag was lowered by the first of two overlapping retries to end while the other still ran (round 2, R2-F1). The runtime skips detection while it is True.
  - Rejected: a `contextvars.ContextVar` guard. It would check a request that arrives during another's retry, which changes who is checked; the defect does not need it.
  - Limit: a request that arrives while any correction's retry runs is not checked for a correction.
- **D8. A skill record is found by its intent.** `find_designed_record(agent_type, intent_name="")` matches an agent record by type and a skill record only by `intent_name`. A skill is never matched by type alone, because several skills share one type and the wrong one would be patched.
- **D9. The shell records the request text.** `process_with_feedback` sets `runtime._last_execution_text = text` beside `_last_execution`, in the renderer's existing style (`renderer.py:523`).
- **D10. `/correct` reports the retry** from `node_count` and `completed_count`. Success is no error, `node_count > 0` and all nodes completed.
- **D11. Method counts.**
  - `SelfModManager` gains one method (the property), for 13 direct methods; the threshold is 15 (`scripts/check_architecture_principles.py:188`).
  - `SelfModificationPipeline` gains one, for 11 direct methods (10 at the base). Its baseline trigger stays `[lines]` (`docs/development/architecture-baseline.yaml:641-647`).
  - `AgentPatcher` and `CorrectionDetector` stay small. `ProbOSRuntime`'s method count is unchanged. `was_last_execution_successful` gains an optional parameter, not a method.
- **D12. The detector is told whether the execution it is shown succeeded.** `was_last_execution_successful(execution=None)` judges *execution* when given, else the manager's own copy, which only a correction syncs (the correction block of `process_natural_language` and `/correct`). The runtime and `/correct` pass the execution they give the detector. The three design-flow callers keep the manager's copy (#2116 AE2).
- **D13. A skill's temporary module is UTF-8** (`encoding="utf-8"`), as the design path and the sandbox write theirs (`self_mod.py:601-603`, `sandbox.py:79-81`). The locale encoding (cp1252 on Windows) broke a skill with non-ASCII text.

## 4. What reads the change

| Consumer | Where | Effect |
|---|---|---|
| Shell `/correct` | `commands_plan.py:230-329` | Works end to end for a skill. Retry reported correctly. No approval prompt. |
| HXI chat, channels, task scheduler, cron | `routers/chat.py:944-946`, `channels/base.py:391`, `task_scheduler.py:151-184`, `workflow_cron.py:206` | A detected correction with approval required and no callback is refused. The reply text says so and `approval_refusal` reads the marker. In a process with a callback (the attended shell), a declined correction is refused with the `correction_declined` marker, which `approval_refusal` also reads. |
| Attended console approval | `experience/commands/approval_callbacks.py:94-110` | Asked "Correct designed agent: … Approve? [y/n]" when a process with a console callback detects a correction. |
| Design path | `self_mod.py:126-240`, `:473-677` | Unchanged |
| Warm boot | `warm_boot.py:190-215`, `:509` | Restores the patched `skills/<intent>.py`. No `agents/` file for a skill. |
| Feedback reader of the runtime's `_last_execution_text` | `runtime.py:6486` (`record_feedback`) | After a shell request it sees that request's text instead of None or a stale one. The manager's `format_execution_context` (`self_mod_manager.py:309`) reads the manager's copy, which only a correction sets (#2116 AE2): unchanged. |

## 5. Builder

None. Section 6 is complete: the oracle applies every block in order, and each SEARCH occurs exactly once at the base.

## 6. Implementation

### Section 1: `src/probos/cognitive/self_mod.py` (approval)

**P-SM-1** (`src/probos/cognitive/self_mod.py`): the correction refusal texts.

SEARCH:
```
    "capability_triage.unified_ladder_enabled to file it as a build request for the "
    "Captain."
)
```
REPLACE:
```
    "capability_triage.unified_ladder_enabled to file it as a build request for the "
    "Captain."
)

# BF-1036: the statuses and replies of a correction the runtime detected on its own and did
# not apply. The shell's /correct is the Captain's explicit approval and is not asked again.
# A declined correction has its own status (a declined design's is "rejected_by_user"), and
# approval_refusal reads it as it reads APPROVAL_UNAVAILABLE: the request did not run.
CORRECTION_APPROVAL_UNAVAILABLE_DETAIL = (
    "Not corrected: changing a designed agent needs the Captain's approval. None is on "
    "record for this correction, and this process has no approval prompt. Apply it with "
    "/correct at the shell."
)
CORRECTION_DECLINED = "correction_declined"
CORRECTION_DECLINED_DETAIL = "Not corrected: the Captain declined the correction."
```

**P-SM-2** (`src/probos/cognitive/self_mod.py`): the approval check.

SEARCH:
```
    def set_user_approval_fn(self, fn: Callable[[str], Awaitable[bool]] | None) -> None:
        """Install, or clear with ``None``, the callback that approves a design (BF-877)."""
        self._user_approval_fn = fn
```
REPLACE:
```
    def set_user_approval_fn(self, fn: Callable[[str], Awaitable[bool]] | None) -> None:
        """Install, or clear with ``None``, the callback that approves a design (BF-877)."""
        self._user_approval_fn = fn

    async def approve_correction(
        self, agent_type: str, intent_name: str, explanation: str,
    ) -> tuple[str, str] | None:
        """BF-1036: the design's approval policy for a correction the runtime detected on its own.

        None means the correction may be applied: approval is not required, or the callback
        approved it. Otherwise ``(status, reply)``: ``APPROVAL_UNAVAILABLE`` when approval is
        required and no callback is wired (as BF-877 refuses a design), ``CORRECTION_DECLINED``
        when the callback declined or raised. The runtime asks after the detector's
        classification call and before the patch-generation call. The shell's ``/correct`` is
        the Captain's explicit approval, as ``pre_approved`` is for a design, and does not
        call this.
        """
        if not self._config.require_user_approval:
            return None
        if self._user_approval_fn is None:
            logger.warning(
                "BF-1036: refused a correction of designed agent %r (intent %r): "
                "self_mod.require_user_approval is on and no approval callback is wired "
                "in this process; nothing was patched. Apply it with /correct at the shell.",
                agent_type, intent_name,
            )
            return APPROVAL_UNAVAILABLE, CORRECTION_APPROVAL_UNAVAILABLE_DETAIL
        description = (
            f"Correct designed agent: {agent_type}\n"
            f"Intent: {intent_name}\n"
            f"Correction: {explanation}"
        )
        try:
            approved = await self._user_approval_fn(description)
        except Exception:
            logger.warning("Approval callback failed, treating as declined", exc_info=True)
            approved = False
        if not approved:
            return CORRECTION_DECLINED, CORRECTION_DECLINED_DETAIL
        return None
```

**P-SM-3** (`src/probos/cognitive/self_mod.py`): `approval_refusal` reads a declined correction too (round 1, F1). A declined design (`rejected_by_user`) is unchanged (#2116 AE1).

SEARCH:
```
def approval_refusal(result: object) -> str | None:
    """BF-877: the refusal text when an NL ``result`` carries a design refused for want of approval, else None."""
    if not isinstance(result, dict):
        return None
    self_mod = result.get("self_mod")
    if not isinstance(self_mod, dict) or self_mod.get("status") != APPROVAL_UNAVAILABLE:  # BF-877: only the refusal
        return None
```
REPLACE:
```
def approval_refusal(result: object) -> str | None:
    """The refusal text when an NL ``result`` ran nothing for want of approval, else None.

    BF-877: a design refused because nobody could approve it. BF-1036: a correction the
    runtime detected on its own and did not apply, because nobody could approve it or the
    Captain declined it. A design the Captain declined (``rejected_by_user``) is not read
    here (#2116 AE1).
    """
    if not isinstance(result, dict):
        return None
    self_mod = result.get("self_mod")
    if not isinstance(self_mod, dict) or self_mod.get("status") not in (APPROVAL_UNAVAILABLE, CORRECTION_DECLINED):
        return None
```

### Section 2: `src/probos/self_mod_manager.py`

**P-MG-1** (`src/probos/self_mod_manager.py`): the count of running retries (round 2: a count, not a flag).

SEARCH:
```
        # These are set by runtime since they reference runtime state
        self._last_execution: dict[str, Any] | None = None
        self._last_execution_text: str | None = None
```
REPLACE:
```
        # These are set by runtime since they reference runtime state
        self._last_execution: dict[str, Any] | None = None
        self._last_execution_text: str | None = None
        # BF-1036: how many apply_correction retries are running; the runtime does not look
        # for a correction while any runs. A count, not a flag: two corrections' retries can
        # overlap, and the first to end must not lift the guard for the other (round 2).
        self._retrying_corrections = 0
```

**P-MG-2** (`src/probos/self_mod_manager.py`): no agent record for a skill.

SEARCH:
```
        # Persist to knowledge store
        if self._knowledge_store:
            try:
                await self._knowledge_store.store_agent(
                    original_record, patch_result.patched_source,
                )
            except Exception:
                logger.warning("Failed to persist patched agent — may be lost on restart", exc_info=True)
        # AD-686b: route through Oracle write-path
        oracle = getattr(self._runtime, "oracle", None) or getattr(self._runtime, "_oracle_service", None)
        if oracle is not None:
            await oracle.write_semantic(
                "agent",
                agent_type=original_record.agent_type,
                intent_name=original_record.intent_name,
                description=original_record.intent_name,
                strategy=original_record.strategy,
                source_snippet=patch_result.patched_source[:200] if patch_result.patched_source else "",
            )
```
REPLACE:
```
        # Persist an agent to the knowledge store. A skill is not an agent: its attach already
        # stored it under skills/ and wrote its Oracle record (BF-1036).
        if strategy != "skill":
            if self._knowledge_store:
                try:
                    await self._knowledge_store.store_agent(
                        original_record, patch_result.patched_source,
                    )
                except Exception:
                    logger.warning("Failed to persist patched agent — may be lost on restart", exc_info=True)
            # AD-686b: route through Oracle write-path
            oracle = getattr(self._runtime, "oracle", None) or getattr(self._runtime, "_oracle_service", None)
            if oracle is not None:
                await oracle.write_semantic(
                    "agent",
                    agent_type=original_record.agent_type,
                    intent_name=original_record.intent_name,
                    description=original_record.intent_name,
                    strategy=original_record.strategy,
                    source_snippet=patch_result.patched_source[:200] if patch_result.patched_source else "",
                )
```

**P-MG-3** (`src/probos/self_mod_manager.py`): the retry runs counted; the late read of the request is gone (P-MG-6 reads it at the top).

SEARCH:
```
        # Auto-retry the original request
        retry_result = None
        retried = False
        original_text = self._last_execution_text
        if original_text:
            try:
                retried = True
                retry_result = await self._process_natural_language_fn(
                    original_text, on_event=None,
                )
            except Exception as exc:
                retry_result = {"error": str(exc)}
```
REPLACE:
```
        # Auto-retry the original request
        retry_result = None
        retried = False
        if original_text:
            # BF-1036: the last statement before the try, so every exit (return, raise,
            # cancellation) lowers the count exactly once in the finally.
            self._retrying_corrections += 1
            try:
                retried = True
                retry_result = await self._process_natural_language_fn(
                    original_text, on_event=None,
                )
            except Exception as exc:
                retry_result = {"error": str(exc)}
            finally:
                self._retrying_corrections -= 1
```

**P-MG-4** (`src/probos/self_mod_manager.py`): a skill record is found by its intent; the retry guard is readable.

SEARCH:
```
    def find_designed_record(self, agent_type: str) -> Any:
        """Find the most recent active DesignedAgentRecord for an agent type."""
        if not self._self_mod_pipeline:
            return None
        records = self._self_mod_pipeline._records
        # Search in reverse (most recent first)
        for record in reversed(records):
            if record.agent_type == agent_type and record.status in (
                "active", "patched",
            ):
                return record
        return None
```
REPLACE:
```
    def find_designed_record(self, agent_type: str, intent_name: str = "") -> Any:
        """Find the most recent active or patched DesignedAgentRecord a correction names.

        An agent record is found by its agent type. A skill record is found by its intent
        (BF-1036): skills share the agent type they were attached to, and a correction names
        the intent it saw run, so a skill is never matched by agent type alone.
        """
        if not self._self_mod_pipeline:
            return None
        records = self._self_mod_pipeline._records
        # Search in reverse (most recent first)
        for record in reversed(records):
            if record.status not in ("active", "patched"):
                continue
            if record.strategy == "skill":
                if intent_name and record.intent_name == intent_name:
                    return record
            elif record.agent_type == agent_type:
                return record
        return None

    @property
    def retrying_correction(self) -> bool:
        """True while any ``apply_correction`` re-runs its corrected request (BF-1036)."""
        return self._retrying_corrections > 0
```

**P-MG-5** (`src/probos/self_mod_manager.py`): the success of the execution a caller names (round 1, F3).

SEARCH:
```
    def was_last_execution_successful(self) -> bool:
        """Check whether the last execution had any failed nodes."""
        if not self._last_execution:
            return False
        dag = self._last_execution.get("dag")
```
REPLACE:
```
    def was_last_execution_successful(self, execution: dict[str, Any] | None = None) -> bool:
        """Check whether an execution had any failed nodes.

        *execution* is the one to judge; without it, the manager's own copy. BF-1036: that
        copy is synced only before a correction is applied, so the correction detector's two
        callers pass the execution they show the detector.
        """
        execution = self._last_execution if execution is None else execution
        if not execution:
            return False
        dag = execution.get("dag")
```

**P-MG-6** (`src/probos/self_mod_manager.py`): the request to retry is read before the first await (round 2).

SEARCH:
```
        strategy = original_record.strategy
        agent_type = original_record.agent_type

        try:
```
REPLACE:
```
        strategy = original_record.strategy
        agent_type = original_record.agent_type
        # BF-1036: the request to retry, read before the first await. Both callers set it just
        # before this call; another correction's caller can set it again while this one awaits
        # its attach or its store (round 2).
        original_text = self._last_execution_text

        try:
```

### Section 3: `src/probos/runtime.py`

**P-RT-1** (`src/probos/runtime.py`): keep the previous request's text.

SEARCH:
```
        # Reset feedback state for new execution (AD-219)
        self._last_feedback_applied = False
        self._last_execution_text = text
```
REPLACE:
```
        # Reset feedback state for new execution (AD-219)
        self._last_feedback_applied = False
        # BF-1036: the request the previous execution ran, for the correction check below.
        previous_text = self._last_execution_text
        self._last_execution_text = text
```

**P-RT-2** (`src/probos/runtime.py`): approval before the patch, the previous text, no check during a retry.

SEARCH:
```
        # AD-232: Check for correction BEFORE decomposition.
        # The decomposer may turn "use http not https" into a new intent,
        # so correction detection must run first.
        if self._correction_detector and self._last_execution is not None:
            try:
                correction = await self._correction_detector.detect(
                    user_text=text,
                    last_execution_text=self._last_execution_text,
                    last_execution_dag=self._last_execution,
                    last_execution_success=self.self_mod_manager.was_last_execution_successful() if self.self_mod_manager else False,
                )
                if correction:
                    record = self.self_mod_manager.find_designed_record(
                        correction.target_agent_type,
                    ) if self.self_mod_manager else None
                    if record and self._agent_patcher:
                        patch_result = await self._agent_patcher.patch(
                            record, correction,
                            self._last_execution_text or text,
                        )
                        if patch_result.success:
                            if self.self_mod_manager:
                                self.self_mod_manager._last_execution = self._last_execution
                                self.self_mod_manager._last_execution_text = self._last_execution_text
                                result = await self.self_mod_manager.apply_correction(
                                    correction, patch_result, record,
                                )
```
REPLACE:
```
        # AD-232: Check for correction BEFORE decomposition.
        # The decomposer may turn "use http not https" into a new intent,
        # so correction detection must run first.
        # BF-1036: the previous request (not this text) is what a correction refers to and
        # retries, and no correction is looked for while a correction's retry runs.
        if (
            self._correction_detector
            and self._last_execution is not None
            and not (self.self_mod_manager and self.self_mod_manager.retrying_correction)
        ):
            try:
                correction = await self._correction_detector.detect(
                    user_text=text,
                    last_execution_text=previous_text,
                    last_execution_dag=self._last_execution,
                    # BF-1036: the success of the execution the detector is shown, not the manager's copy.
                    last_execution_success=self.self_mod_manager.was_last_execution_successful(self._last_execution) if self.self_mod_manager else False,
                )
                if correction:
                    record = self.self_mod_manager.find_designed_record(
                        correction.target_agent_type,
                        intent_name=correction.target_intent,
                    ) if self.self_mod_manager else None
                    if record and self._agent_patcher:
                        # BF-1036: the design's approval policy, after the detector's classification
                        # call and before the patch-generation model call.
                        from probos.cognitive.self_mod import (
                            APPROVAL_UNAVAILABLE,
                            CORRECTION_APPROVAL_UNAVAILABLE_DETAIL,
                        )

                        refusal = (
                            await self.self_mod_pipeline.approve_correction(
                                record.agent_type, record.intent_name, correction.explanation,
                            )
                            if self.self_mod_pipeline is not None
                            else (APPROVAL_UNAVAILABLE, CORRECTION_APPROVAL_UNAVAILABLE_DETAIL)
                        )
                        if refusal is not None:
                            status, detail = refusal
                            # BF-1036: the previous request is the last one again, unless another
                            # request started during this one's awaits and wrote its own text
                            # (round 2). Identity, not equality: that request passed its own string.
                            if self._last_execution_text is text:
                                self._last_execution_text = previous_text  # nothing ran
                            return {
                                "results": {},
                                "input": text,
                                "response": detail,
                                # BF-877's marker, for either status: approval_refusal reads it, so
                                # an unattended caller records the request as refused, not run.
                                "self_mod": {"status": status, "error": detail},
                                "correction": {
                                    "success": False,
                                    "agent_type": record.agent_type,
                                    "changes": detail,
                                    "retried": False,
                                    "retry_result": None,
                                },
                            }
                        patch_result = await self._agent_patcher.patch(
                            record, correction,
                            previous_text or text,
                        )
                        if patch_result.success:
                            if self.self_mod_manager:
                                self.self_mod_manager._last_execution = self._last_execution
                                self.self_mod_manager._last_execution_text = previous_text
                                result = await self.self_mod_manager.apply_correction(
                                    correction, patch_result, record,
                                )
```

### Section 4: `src/probos/cognitive/correction_detector.py`

**P-CD-1** (`src/probos/cognitive/correction_detector.py`): parse the reply's text.

SEARCH:
```
            resp = await self._llm_client.complete(
                LLMRequest(prompt=prompt, tier="fast", max_tokens=512),
            )
            return self._parse_response(resp)
```
REPLACE:
```
            resp = await self._llm_client.complete(
                LLMRequest(prompt=prompt, tier="fast", max_tokens=512),
            )
            # BF-1036: complete() returns an LLMResponse; parse its text. Parsing the response
            # object raised inside this try, so every detection returned None.
            return self._parse_response(resp.content)
```

### Section 5: `src/probos/cognitive/agent_patcher.py`

**P-AP-1** (`src/probos/cognitive/agent_patcher.py`): the type import.

SEARCH:
```
    from probos.cognitive.sandbox import SandboxRunner
    from probos.cognitive.self_mod import DesignedAgentRecord
```
REPLACE:
```
    from probos.cognitive.sandbox import SandboxRunner
    from probos.cognitive.self_mod import DesignedAgentRecord
    from probos.cognitive.skill_validator import SkillValidator
```

**P-AP-2** (`src/probos/cognitive/agent_patcher.py`): the skill validator.

SEARCH:
```
        llm_client: Any,
        code_validator: CodeValidator,
        sandbox: SandboxRunner,
    ) -> None:
        self._llm_client = llm_client
        self._validator = code_validator
        self._sandbox = sandbox
```
REPLACE:
```
        llm_client: Any,
        code_validator: CodeValidator,
        sandbox: SandboxRunner,
        *,
        skill_validator: SkillValidator | None = None,
    ) -> None:
        self._llm_client = llm_client
        self._validator = code_validator
        self._sandbox = sandbox
        # BF-1036: a skill patch is checked as the design checked it. None refuses every
        # skill patch.
        self._skill_validator = skill_validator
```

**P-AP-3** (`src/probos/cognitive/agent_patcher.py`): the docstring.

SEARCH:
```
        1. Send the original source + correction to the LLM
        2. Validate the patched code (same CodeValidator as self-mod)
        3. Test in sandbox (same SandboxRunner as self-mod)
```
REPLACE:
```
        1. Send the original source + correction to the LLM
        2. Validate the patched code with the validator the design used: CodeValidator
           for an agent, SkillValidator for a skill (BF-1036)
        3. Test an agent in the sandbox (same SandboxRunner as self-mod); compile a skill
```

**P-AP-4** (`src/probos/cognitive/agent_patcher.py`): read the reply's text.

SEARCH:
```
            patched_source = await self._llm_client.complete(
                LLMRequest(
                    prompt=prompt,
                    tier="standard",
                    max_tokens=4096,
                ),
            )
        except Exception as exc:
            logger.warning("AgentPatcher LLM call failed: %s", exc)
            return PatchResult(
                success=False,
                error=f"LLM call failed: {exc}",
                original_source=original_source,
            )

        patched_source = self._clean_source(patched_source)
```
REPLACE:
```
            response = await self._llm_client.complete(
                LLMRequest(
                    prompt=prompt,
                    tier="standard",
                    max_tokens=4096,
                ),
            )
        except Exception as exc:
            logger.warning("AgentPatcher LLM call failed: %s", exc)
            return PatchResult(
                success=False,
                error=f"LLM call failed: {exc}",
                original_source=original_source,
            )

        # BF-1036: complete() returns an LLMResponse; the patched source is its text.
        if response.error:
            logger.warning("AgentPatcher LLM call failed: %s", response.error)
            return PatchResult(
                success=False,
                error=f"LLM call failed: {response.error}",
                original_source=original_source,
            )
        patched_source = self._clean_source(response.content)
```

**P-AP-5** (`src/probos/cognitive/agent_patcher.py`): validate by strategy.

SEARCH:
```
        # 2. Validate
        errors = self._validator.validate(patched_source)
        if errors:
```
REPLACE:
```
        # 2. Validate with the validator the design used (BF-1036): a skill is one handler
        # function, which CodeValidator refuses for want of a BaseAgent subclass.
        if strategy != "skill":
            errors = self._validator.validate(patched_source)
        elif self._skill_validator is not None:
            errors = self._skill_validator.validate(patched_source, record.intent_name)
        else:
            errors = ["no skill validator is wired"]
        if errors:
```

**P-AP-6** (`src/probos/cognitive/agent_patcher.py`): the skill's temporary module is UTF-8 (round 1, F2).

SEARCH:
```
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".py", delete=False,
            ) as f:
                f.write(patched_source)
```
REPLACE:
```
            # BF-1036: UTF-8, the encoding Python reads source in and the design path writes
            # (self_mod.py); the locale encoding (cp1252 on Windows) broke a non-ASCII skill.
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".py", delete=False, encoding="utf-8",
            ) as f:
                f.write(patched_source)
```

### Section 6: `src/probos/startup/cognitive_services.py`

**P-CS-1** (`src/probos/startup/cognitive_services.py`):

SEARCH:
```
    self_mod_pipeline = None
    behavioral_monitor = None
    system_qa = None
```
REPLACE:
```
    self_mod_pipeline = None
    skill_validator = None  # BF-1036: also checks a corrected skill (AgentPatcher below)
    behavioral_monitor = None
    system_qa = None
```

**P-CS-2** (`src/probos/startup/cognitive_services.py`): the patcher gets the skill validator and uses the pipeline's public properties (`cognitive/self_mod.py:698-706`).

SEARCH:
```
        agent_patcher = AgentPatcher(
            llm_client=llm_client,
            code_validator=self_mod_pipeline._validator,
            sandbox=self_mod_pipeline._sandbox,
        )
```
REPLACE:
```
        agent_patcher = AgentPatcher(
            llm_client=llm_client,
            code_validator=self_mod_pipeline.validator,
            sandbox=self_mod_pipeline.sandbox,
            skill_validator=skill_validator,  # BF-1036: a skill patch is checked as the design checked it
        )
```

### Section 7: `src/probos/experience/renderer.py`

**P-RN-1** (`src/probos/experience/renderer.py`):

SEARCH:
```
        # Store execution result for introspection (AD-34 duplication)
        self.runtime._last_execution = execution_result
```
REPLACE:
```
        # Store execution result for introspection (AD-34 duplication)
        self.runtime._last_execution = execution_result
        # BF-1036: and the request it ran, which /correct shows the correction detector and
        # retries; the runtime's own path sets both (ProbOSRuntime.process_natural_language).
        self.runtime._last_execution_text = text
```

### Section 8: `src/probos/experience/commands/commands_plan.py`

**P-CP-1** (`src/probos/experience/commands/commands_plan.py`):

SEARCH:
```
    record = runtime.self_mod_manager.find_designed_record(correction.target_agent_type) if runtime.self_mod_manager else None
```
REPLACE:
```
    # BF-1036: a skill record is found by the intent the correction names. /correct is the
    # Captain's explicit approval, so the runtime's approval check is not asked here.
    record = runtime.self_mod_manager.find_designed_record(
        correction.target_agent_type, intent_name=correction.target_intent,
    ) if runtime.self_mod_manager else None
```

**P-CP-2** (`src/probos/experience/commands/commands_plan.py`):

SEARCH:
```
        if result.retried:
            if result.retry_result and result.retry_result.get("success"):
                total = result.retry_result.get("total", 0)
                ok = result.retry_result.get("completed", 0)
```
REPLACE:
```
        if result.retried:
            # BF-1036: an NL result carries node_count and completed_count; it has no
            # "success", "total" or "completed" key, so every retry read as failed.
            retry = result.retry_result or {}
            total = retry.get("node_count", 0)
            ok = retry.get("completed_count", 0)
            if not retry.get("error") and total > 0 and ok == total:
```

**P-CP-3** (`src/probos/experience/commands/commands_plan.py`): the detector is told the success of the execution it is shown (round 1, F3); the request is read once, before the first await (round 2).

SEARCH:
```
    # Detect correction signal
    correction = await runtime._correction_detector.detect(
        user_text=args,
        last_execution_text=runtime._last_execution_text,
        last_execution_dag=runtime._last_execution,
        last_execution_success=runtime.self_mod_manager.was_last_execution_successful() if runtime.self_mod_manager else False,
    )
```
REPLACE:
```
    # BF-1036: the request this correction refers to, read once before the first await. Another
    # request can start while the detector or the patcher waits on the model and overwrite the
    # runtime's copy; the patch and the retry use this one (round 2).
    last_text = runtime._last_execution_text

    # Detect correction signal
    correction = await runtime._correction_detector.detect(
        user_text=args,
        last_execution_text=last_text,
        last_execution_dag=runtime._last_execution,
        # BF-1036: the success of the execution the detector is shown, not the manager's copy.
        last_execution_success=runtime.self_mod_manager.was_last_execution_successful(runtime._last_execution) if runtime.self_mod_manager else False,
    )
```

**P-CP-4** (`src/probos/experience/commands/commands_plan.py`): the patch uses that request (round 2).

SEARCH:
```
    patch_result = await runtime._agent_patcher.patch(
        record, correction, runtime._last_execution_text or args,
    )
```
REPLACE:
```
    patch_result = await runtime._agent_patcher.patch(
        record, correction, last_text or args,
    )
```

**P-CP-5** (`src/probos/experience/commands/commands_plan.py`): the retry uses that request (round 2).

SEARCH:
```
        runtime.self_mod_manager._last_execution = runtime._last_execution
        runtime.self_mod_manager._last_execution_text = runtime._last_execution_text
        result = await runtime.self_mod_manager.apply_correction(
```
REPLACE:
```
        runtime.self_mod_manager._last_execution = runtime._last_execution
        runtime.self_mod_manager._last_execution_text = last_text
        result = await runtime.self_mod_manager.apply_correction(
```

### Section 9: tests

**P-T-1** (`tests/test_agent_patcher.py`): the real reply type.

SEARCH:
```
from probos.cognitive.agent_patcher import AgentPatcher, PatchResult, CorrectionResult
from probos.cognitive.correction_detector import CorrectionSignal
```
REPLACE:
```
from probos.cognitive.agent_patcher import AgentPatcher, PatchResult, CorrectionResult
from probos.cognitive.correction_detector import CorrectionSignal
from probos.types import LLMResponse
```

**P-T-2** (`tests/test_agent_patcher.py`):

SEARCH:
```
    async def complete(self, request, **_kwargs):
        self.calls.append(request)
        return self._response
```
REPLACE:
```
    async def complete(self, request, **_kwargs):
        self.calls.append(request)
        # BF-1036: the client returns an LLMResponse; a bare str hid the patcher's misread.
        return LLMResponse(content=self._response)
```

**P-T-3** (`tests/test_agent_patcher.py`): a skill validator fake.

SEARCH:
```
    def validate(self, source: str):
        return self._errors
```
REPLACE:
```
    def validate(self, source: str):
        return self._errors


class _FakeSkillValidator:
    """Mock SkillValidator (BF-1036): a skill patch is checked with (source, intent_name)."""
    def __init__(self, errors=None):
        self._errors = errors or []

    def validate(self, source: str, intent_name: str):
        return self._errors
```

**P-T-4** (`tests/test_agent_patcher.py`): the skill test wires the skill validator.

SEARCH:
```
        patcher = AgentPatcher(
            llm_client=_FakeLLM(skill_code),
            code_validator=_FakeValidator(),
            sandbox=_FakeSandbox(),
        )
```
REPLACE:
```
        patcher = AgentPatcher(
            llm_client=_FakeLLM(skill_code),
            code_validator=_FakeValidator(),
            sandbox=_FakeSandbox(),
            skill_validator=_FakeSkillValidator(),
        )
```

**P-T-5** (`tests/test_correction_detector.py`):

SEARCH:
```
from probos.cognitive.correction_detector import CorrectionDetector, CorrectionSignal
```
REPLACE:
```
from probos.cognitive.correction_detector import CorrectionDetector, CorrectionSignal
from probos.types import LLMResponse
```

**P-T-6** (`tests/test_correction_detector.py`):

SEARCH:
```
    async def complete(self, request, **_kwargs):
        self.calls.append(request.prompt if hasattr(request, "prompt") else str(request))
        return self._response
```
REPLACE:
```
    async def complete(self, request, **_kwargs):
        self.calls.append(request.prompt if hasattr(request, "prompt") else str(request))
        # BF-1036: the client returns an LLMResponse; a bare str hid the detector's misread.
        return LLMResponse(content=self._response)
```

**P-T-7** (`tests/test_correction_runtime.py`): the runtime path now asks for approval and checks the retry guard.

SEARCH:
```
        mock_mgr.apply_correction = AsyncMock(return_value=correction_result)
        rt.self_mod_manager = mock_mgr
```
REPLACE:
```
        mock_mgr.apply_correction = AsyncMock(return_value=correction_result)
        mock_mgr.retrying_correction = False  # BF-1036: not inside a correction's retry
        rt.self_mod_manager = mock_mgr
        # BF-1036: the correction is approved (the approval check runs before the patch).
        rt.self_mod_pipeline = MagicMock()
        rt.self_mod_pipeline.approve_correction = AsyncMock(return_value=None)
```

**P-T-8**: the new test file.

CREATE: `tests/test_bf1036_s2_skill_correction_reachable.py`
```python
"""BF-1036 (#2010), slice 2: a correction of a designed skill reaches the skill agent; the runtime asks first.

Before this slice no correction ran in the live system: the correction detector and the agent patcher read the
model's ``LLMResponse`` as a string, the interactive shell never recorded the request text ``/correct`` needs, a
skill record was looked up by an agent type the detector cannot name, and the patcher checked a skill with
``CodeValidator``, which needs a ``BaseAgent`` subclass. A correction the runtime detects on its own had no
approval check (#2116, Part Y1); it now passes the design's approval policy after the detector's classification call
and before the patch-generation call, and a refusal reads as not run to the task scheduler, cron and persistent tasks.
"""

from __future__ import annotations

import asyncio
import functools
import json
import logging
import tempfile
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from rich.console import Console

from probos.cognitive.agent_patcher import AgentPatcher
from probos.cognitive.code_validator import CodeValidator
from probos.cognitive.correction_detector import CorrectionDetector, CorrectionSignal
from probos.cognitive.self_mod import (
    APPROVAL_UNAVAILABLE,
    CORRECTION_APPROVAL_UNAVAILABLE_DETAIL,
    CORRECTION_DECLINED,
    CORRECTION_DECLINED_DETAIL,
    DesignedAgentRecord,
    SelfModificationPipeline,
    approval_refusal,
)
from probos.cognitive.skill_validator import SkillValidator
from probos.cognitive.task_scheduler import TaskScheduler
from probos.config import KnowledgeConfig, SelfModConfig
from probos.experience.commands import commands_plan
from probos.experience.renderer import ExecutionRenderer
from probos.knowledge.store import KnowledgeStore
from probos.persistent_tasks import PersistentTaskStore
from probos.runtime import ProbOSRuntime
from probos.self_mod_manager import SelfModManager
from probos.substrate.skill_agent import SkillBasedAgent
from probos.types import IntentDescriptor, IntentMessage, IntentResult, LLMResponse, Skill
from probos.utils.response_formatter import extract_response_text

from tests.fixtures.experience_shell import runtime  # noqa: F401 -- pytest fixture (a booted runtime)

PREVIOUS_REQUEST = "fetch https://example.org"
CORRECTION_TEXT = "no, use http not https"
OTHER_REQUEST = "count the words on example.org"
EXPLANATION = "Use http, not https"
ORIGINAL_SOURCE = (
    "from probos.types import IntentResult\n"
    "\n"
    "\n"
    "async def handle_fetch_page(intent, llm_client=None):\n"
    '    return IntentResult(intent_id=intent.id, agent_id="skill", success=True, result="https")'
)
PATCHED_SOURCE = ORIGINAL_SOURCE.replace('result="https"', 'result="http"')
DETECTION = json.dumps({
    "is_correction": True, "confidence": 0.9, "correction_type": "url_fix",
    "target_intent": "fetch_page", "target_agent_type": "fetch_page",
    "corrected_values": {"scheme": "http"}, "explanation": EXPLANATION,
})


@pytest.fixture(autouse=True)
def _reset_skill_agent_class():
    """SkillBasedAgent keeps attached intents and descriptors on the class; each test starts from none."""
    SkillBasedAgent._handled_intents = set()
    SkillBasedAgent.intent_descriptors = []
    yield
    SkillBasedAgent._handled_intents = set()
    SkillBasedAgent.intent_descriptors = []


class _Model:
    """A model client that returns the queued replies in order, as ``LLMResponse`` objects, and keeps each request."""

    def __init__(self, *replies: LLMResponse) -> None:
        self._replies = list(replies)
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        return self._replies.pop(0)


class _PastTheCorrectionCheck(Exception):
    """Raised where ``process_natural_language`` goes on towards decomposition, after the correction check."""


def _answer(scheme: str) -> Any:
    """A skill handler that answers *scheme*."""

    async def handle_fetch_page(intent: IntentMessage, llm_client: Any = None) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id="skill", success=True, result=scheme)

    return handle_fetch_page


def _skill_record(intent_name: str = "fetch_page") -> DesignedAgentRecord:
    """A designed-skill record as ``SelfModificationPipeline.handle_add_skill`` stores it."""
    return DesignedAgentRecord(
        intent_name=intent_name, agent_type="skill_agent", class_name=f"handle_{intent_name}",
        source_code=ORIGINAL_SOURCE, created_at=0.0, pool_name="skills", status="active", strategy="skill",
    )


def _agent_record() -> DesignedAgentRecord:
    """A designed-agent record as ``SelfModificationPipeline.handle_unhandled_intent`` stores it."""
    return DesignedAgentRecord(
        intent_name="wipe_disk", agent_type="wipe_disk", class_name="WipeDiskAgent",
        source_code="# agent", created_at=0.0, pool_name="designed_wipe_disk", status="active",
    )


def _signal(**overrides: Any) -> CorrectionSignal:
    fields: dict[str, Any] = dict(
        correction_type="url_fix", target_intent="fetch_page", target_agent_type="fetch_page",
        corrected_values={"scheme": "http"}, explanation=EXPLANATION, confidence=0.9,
    )
    fields.update(overrides)
    return CorrectionSignal(**fields)


def _patch() -> SimpleNamespace:
    return SimpleNamespace(
        success=True, handler=_answer("http"), patched_source=PATCHED_SOURCE,
        changes_description="URL scheme set to http",
    )


def _dag() -> SimpleNamespace:
    """The last execution: one fetch_page node that the designed skill answered."""
    return SimpleNamespace(nodes=[SimpleNamespace(
        intent="fetch_page", status="completed", result={}, params={"url": "https://example.org"},
    )])


def _pipeline(*records: DesignedAgentRecord, require_user_approval: bool = True, approval: Any = None):
    """A real pipeline holding *records*; only its approval policy and records are used."""
    pipeline = SelfModificationPipeline(
        designer=None, validator=None, sandbox=None, monitor=None,
        config=SelfModConfig(enabled=True, require_user_approval=require_user_approval),
        register_fn=None, create_pool_fn=None, set_trust_fn=None, user_approval_fn=approval,
    )
    pipeline._records.extend(records)
    return pipeline


def _manager(pipeline: Any = None, *, attach: Any = None, collect: Any = list, store: Any = None,
             runtime: Any = None, retry: Any = None) -> SelfModManager:
    """A real manager; the services a correction does not use are absent."""
    return SelfModManager(
        self_mod_pipeline=pipeline, knowledge_store=store, trust_network=None, intent_bus=None,
        capability_registry=None, registry=None, pools={}, spawner=SimpleNamespace(_templates={}),
        decomposer=None, feedback_engine=None, llm_client=None, event_emitter=None, config=None,
        semantic_layer=None, collect_intent_descriptors_fn=collect,
        process_natural_language_fn=retry or AsyncMock(return_value={}), add_skill_to_agents_fn=attach,
        register_agent_type_fn=None, unregister_agent_type_fn=None, create_pool_fn=None, runtime=runtime,
    )


def _bare_runtime(*, detect: Any, manager: Any, pipeline: Any, patcher: Any) -> ProbOSRuntime:
    """A runtime wired for ``process_natural_language`` up to its correction check (as test_correction_runtime)."""
    rt = ProbOSRuntime.__new__(ProbOSRuntime)
    rt._last_feedback_applied = False
    rt._last_execution_text = PREVIOUS_REQUEST
    rt._last_execution = {"dag": _dag()}
    rt._previous_execution = None
    rt._last_request_time = 0
    rt.dream_scheduler = None
    rt.attention = MagicMock()
    rt.working_memory = MagicMock()
    rt.episodic_memory = None
    rt.capability_registry = SimpleNamespace(_capabilities={})
    rt.registry = MagicMock()
    rt.trust_network = MagicMock()
    rt.hebbian_router = MagicMock()
    rt._correction_detector = SimpleNamespace(detect=detect)
    rt.self_mod_manager = manager
    rt.self_mod_pipeline = pipeline
    rt._agent_patcher = patcher
    rt._build_system_self_model = MagicMock(side_effect=_PastTheCorrectionCheck())
    return rt


def _patcher(model: _Model, *, skill_validator: Any = "real") -> AgentPatcher:
    return AgentPatcher(
        llm_client=model, code_validator=CodeValidator(SelfModConfig()), sandbox=SimpleNamespace(),
        skill_validator=SkillValidator(SelfModConfig()) if skill_validator == "real" else skill_validator,
    )


def _checkpoint(directory: Path, dag_id: str) -> Path:
    """A DAG checkpoint of the correction text with one node still pending (the shape test_bf817 writes)."""
    path = directory / f"{dag_id}.json"
    path.write_text(json.dumps({
        "dag_id": dag_id, "source_text": CORRECTION_TEXT, "created_at": 0.0,
        "dag_json": {"nodes": [{"id": "a", "intent": "noop", "params": {}, "depends_on": [], "use_consensus": False}]},
        "node_states": {"a": {"status": "pending", "result": None}},
    }), encoding="utf-8")
    return path


class TestThePatcher:
    """A skill patch is read from the reply's text and checked with the skill validator."""

    async def test_a_skill_patch_is_checked_with_the_skill_validator(self):
        model = _Model(LLMResponse(content=PATCHED_SOURCE))

        result = await _patcher(model).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.error, result.patched_source) == (True, None, PATCHED_SOURCE)
        reply = await result.handler(IntentMessage(intent="fetch_page"), llm_client=None)
        assert reply.result == "http"
        assert [request.tier for request in model.requests] == ["standard"]

    async def test_a_skill_patch_the_skill_validator_refuses_is_not_compiled(self):
        model = _Model(LLMResponse(content="import subprocess\n\n\n" + PATCHED_SOURCE))

        result = await _patcher(model).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.handler) == (False, None)
        assert result.error.startswith("Validation failed: ")
        assert "Forbidden import: subprocess" in result.error

    async def test_with_no_skill_validator_wired_a_skill_patch_is_refused(self):
        model = _Model(LLMResponse(content=PATCHED_SOURCE))

        result = await _patcher(model, skill_validator=None).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.handler) == (False, None)
        assert result.error == "Validation failed: no skill validator is wired"

    async def test_an_agent_patch_is_still_checked_with_the_code_validator(self):
        code_validator = SimpleNamespace(validate=MagicMock(return_value=["No BaseAgent subclass found"]))
        skill_validator = SimpleNamespace(validate=MagicMock(return_value=[]))
        patcher = AgentPatcher(
            llm_client=_Model(LLMResponse(content="class WipeDiskAgent: pass")),
            code_validator=code_validator, sandbox=SimpleNamespace(), skill_validator=skill_validator,
        )

        result = await patcher.patch(_agent_record(), _signal(), "wipe the spare disk")

        assert result.error == "Validation failed: No BaseAgent subclass found"
        code_validator.validate.assert_called_once_with("class WipeDiskAgent: pass")
        skill_validator.validate.assert_not_called()

    async def test_a_model_error_reply_is_a_failed_patch(self):
        model = _Model(LLMResponse(content="", error="rate limited"))

        result = await _patcher(model).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.error) == (False, "LLM call failed: rate limited")

    async def test_a_skill_patch_with_non_ascii_text_is_compiled_from_a_utf8_file(self, monkeypatch):
        opened: list[Any] = []
        make_temporary_file = tempfile.NamedTemporaryFile

        def record_the_encoding(*args: Any, **kwargs: Any) -> Any:
            opened.append(kwargs.get("encoding"))
            return make_temporary_file(*args, **kwargs)

        monkeypatch.setattr(tempfile, "NamedTemporaryFile", record_the_encoding)
        text = "caf\u00e9 \u65e5\u672c\u8a9e"
        model = _Model(LLMResponse(content=PATCHED_SOURCE.replace('result="http"', f'result="{text}"')))

        result = await _patcher(model).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.error) == (True, None)
        reply = await result.handler(IntentMessage(intent="fetch_page"), llm_client=None)
        assert reply.result == text
        assert opened == ["utf-8"]


class TestTheDetector:
    async def test_the_detector_reads_the_reply_text(self):
        model = _Model(LLMResponse(content=DETECTION))

        signal = await CorrectionDetector(llm_client=model).detect(
            user_text=CORRECTION_TEXT, last_execution_text=PREVIOUS_REQUEST,
            last_execution_dag={"dag": _dag()}, last_execution_success=True,
        )

        assert signal is not None
        assert (signal.target_intent, signal.target_agent_type, signal.explanation) == (
            "fetch_page", "fetch_page", EXPLANATION,
        )
        assert [request.tier for request in model.requests] == ["fast"]
        assert PREVIOUS_REQUEST in model.requests[0].prompt and CORRECTION_TEXT in model.requests[0].prompt


class TestTheManager:
    """The record a correction names, what is stored, and the retry guard."""

    def test_a_skill_record_is_found_by_its_intent_not_its_agent_type(self):
        fetch, count, agent = _skill_record("fetch_page"), _skill_record("count_words"), _agent_record()
        manager = _manager(_pipeline(fetch, count, agent))

        assert manager.find_designed_record("skill_agent", intent_name="fetch_page") is fetch
        assert manager.find_designed_record("fetch_page", intent_name="fetch_page") is fetch
        assert manager.find_designed_record("skill_agent") is None
        assert manager.find_designed_record("wipe_disk") is agent

    async def test_a_skill_correction_writes_no_agent_record(self):
        store = SimpleNamespace(store_agent=AsyncMock())
        oracle = SimpleNamespace(write_semantic=AsyncMock(return_value=True))
        manager = _manager(attach=AsyncMock(), store=store, runtime=SimpleNamespace(oracle=oracle))

        result = await manager.apply_correction(_signal(), _patch(), _skill_record())

        assert result.success is True
        store.store_agent.assert_not_awaited()
        oracle.write_semantic.assert_not_awaited()

    async def test_an_agent_correction_still_writes_its_agent_record(self):
        store = SimpleNamespace(store_agent=AsyncMock())
        oracle = SimpleNamespace(write_semantic=AsyncMock(return_value=True))
        manager = _manager(attach=AsyncMock(), store=store, runtime=SimpleNamespace(oracle=oracle))
        record = _agent_record()
        patch = SimpleNamespace(agent_class=object, patched_source="# patched", changes_description="device path set")

        result = await manager.apply_correction(_signal(target_agent_type="wipe_disk"), patch, record)

        assert result.success is True
        store.store_agent.assert_awaited_once_with(record, "# patched")
        assert [call.args[0] for call in oracle.write_semantic.await_args_list] == ["agent"]

    async def test_the_retry_runs_with_correction_checks_suspended(self):
        seen: list[bool] = []

        async def retry(text: str, on_event: Any = None) -> dict:
            seen.append(manager.retrying_correction)
            raise RuntimeError("retry failed")

        manager = _manager(attach=AsyncMock(), retry=AsyncMock(side_effect=retry))
        manager._last_execution_text = PREVIOUS_REQUEST  # as the runtime and /correct set it

        result = await manager.apply_correction(_signal(), _patch(), _skill_record())

        assert seen == [True]
        assert manager.retrying_correction is False
        assert (result.success, result.retry_result) == (True, {"error": "retry failed"})

    @pytest.mark.parametrize("how", ["returns", "raises", "cancelled"])
    async def test_overlapping_retries_keep_correction_checks_suspended_until_the_last_one_ends(self, how):
        # Round 2, R2-F1: the first of two overlapping retries to end must not lift the guard for the other.
        texts = ("first corrected request", "second corrected request")
        entered = {text: asyncio.Event() for text in texts}
        release = {text: asyncio.Event() for text in texts}

        async def retry(text: str, on_event: Any = None) -> dict:
            entered[text].set()
            await release[text].wait()
            if text == texts[1]:
                return await rt.process_natural_language(text, on_event=on_event)
            if how == "raises":
                raise RuntimeError("retry failed")
            return {"node_count": 1, "completed_count": 1}

        detect = AsyncMock(return_value=None)
        manager = _manager(attach=AsyncMock(), retry=AsyncMock(side_effect=retry))
        rt = _bare_runtime(detect=detect, manager=manager, pipeline=_pipeline(), patcher=SimpleNamespace(patch=AsyncMock()))

        manager._last_execution_text = texts[0]  # as the first correction's caller sets it
        first = asyncio.create_task(manager.apply_correction(_signal(), _patch(), _skill_record()))
        await entered[texts[0]].wait()
        manager._last_execution_text = texts[1]  # as the second correction's caller sets it
        second = asyncio.create_task(manager.apply_correction(_signal(), _patch(), _skill_record()))
        await entered[texts[1]].wait()
        assert manager.retrying_correction is True

        if how == "cancelled":
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
        else:
            release[texts[0]].set()
            await first
        assert manager.retrying_correction is True  # the second retry still runs

        release[texts[1]].set()
        result = await second

        detect.assert_not_awaited()  # the second retry passed the runtime's correction check unchecked
        assert manager.retrying_correction is False
        assert (result.success, result.retried) == (True, True)

    async def test_a_correction_retries_the_request_set_before_it_when_another_is_set_during_its_attach(self):
        async def attach(skill: Any, *, target_agent_type: str) -> None:
            manager._last_execution_text = OTHER_REQUEST  # a second correction's caller, while this attach awaits

        retry = AsyncMock(return_value={"node_count": 1, "completed_count": 1})
        manager = _manager(attach=attach, retry=retry)
        manager._last_execution_text = PREVIOUS_REQUEST  # as the runtime and /correct set it

        result = await manager.apply_correction(_signal(), _patch(), _skill_record())

        assert (result.success, result.retried) == (True, True)
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)


class TestTheRuntimeApproval:
    """A correction the runtime detects on its own passes the design's approval policy before any patch."""

    @pytest.mark.parametrize("strategy", ["skill", "new_agent"])
    async def test_with_approval_required_and_no_callback_a_detected_correction_is_refused(self, strategy, caplog):
        record = _skill_record() if strategy == "skill" else _agent_record()
        pipeline = _pipeline(record)
        patcher = SimpleNamespace(patch=AsyncMock())
        detect = AsyncMock(return_value=_signal(target_intent=record.intent_name, target_agent_type=record.agent_type))
        rt = _bare_runtime(detect=detect, manager=_manager(pipeline), pipeline=pipeline, patcher=patcher)

        with caplog.at_level(logging.WARNING, logger="probos.cognitive.self_mod"):
            reply = await rt.process_natural_language(CORRECTION_TEXT)

        patcher.patch.assert_not_awaited()
        assert (reply["correction"]["success"], reply["correction"]["agent_type"]) == (False, record.agent_type)
        assert reply["self_mod"] == {"status": APPROVAL_UNAVAILABLE, "error": CORRECTION_APPROVAL_UNAVAILABLE_DETAIL}
        assert approval_refusal(reply) == CORRECTION_APPROVAL_UNAVAILABLE_DETAIL
        assert extract_response_text(reply) == CORRECTION_APPROVAL_UNAVAILABLE_DETAIL
        assert (record.status, rt._last_execution_text) == ("active", PREVIOUS_REQUEST)
        assert detect.await_args.kwargs["last_execution_text"] == PREVIOUS_REQUEST
        assert detect.await_args.kwargs["last_execution_success"] is True  # its node completed; the manager holds no copy
        assert "BF-1036: refused a correction" in caplog.text

    @pytest.mark.parametrize("how", ["declines", "raises"])
    async def test_a_declined_correction_is_refused_with_the_declined_marker(self, how):
        asked: list[str] = []

        async def ask(description: str) -> bool:
            asked.append(description)
            if how == "raises":
                raise RuntimeError("console closed")
            return False

        record = _skill_record()
        pipeline = _pipeline(record, approval=ask)
        patcher = SimpleNamespace(patch=AsyncMock())
        rt = _bare_runtime(
            detect=AsyncMock(return_value=_signal()), manager=_manager(pipeline), pipeline=pipeline, patcher=patcher,
        )

        reply = await rt.process_natural_language(CORRECTION_TEXT)

        patcher.patch.assert_not_awaited()
        assert (reply["response"], reply["correction"]["changes"]) == (CORRECTION_DECLINED_DETAIL, CORRECTION_DECLINED_DETAIL)
        assert reply["self_mod"] == {"status": CORRECTION_DECLINED, "error": CORRECTION_DECLINED_DETAIL}
        assert approval_refusal(reply) == CORRECTION_DECLINED_DETAIL
        assert len(asked) == 1
        assert "skill_agent" in asked[0] and "fetch_page" in asked[0] and EXPLANATION in asked[0]

    async def test_an_approved_correction_is_patched_and_retries_the_previous_request_once(self):
        approve = AsyncMock(return_value=True)
        record = _skill_record()
        pipeline = _pipeline(record, approval=approve)
        patcher = SimpleNamespace(patch=AsyncMock(return_value=_patch()))
        # A second detection would read the retried request as a correction; the guard must not ask.
        detect = AsyncMock(side_effect=[_signal(), None])

        async def through_the_runtime(text: str, on_event: Any = None) -> dict:
            return await rt.process_natural_language(text, on_event=on_event)

        retry = AsyncMock(side_effect=through_the_runtime)
        rt = _bare_runtime(
            detect=detect, manager=_manager(pipeline, attach=AsyncMock(), retry=retry),
            pipeline=pipeline, patcher=patcher,
        )

        reply = await rt.process_natural_language(CORRECTION_TEXT)

        approve.assert_awaited_once()
        assert patcher.patch.await_args.args[2] == PREVIOUS_REQUEST
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)
        assert detect.await_count == 1
        assert (reply["correction"]["success"], reply["correction"]["retried"]) == (True, True)
        assert "self_mod" not in reply
        assert record.status == "patched"

    async def test_without_required_approval_no_callback_is_needed(self):
        record = _skill_record()
        pipeline = _pipeline(record, require_user_approval=False)
        patcher = SimpleNamespace(patch=AsyncMock(return_value=SimpleNamespace(success=False)))
        rt = _bare_runtime(
            detect=AsyncMock(return_value=_signal()), manager=_manager(pipeline), pipeline=pipeline, patcher=patcher,
        )

        with pytest.raises(_PastTheCorrectionCheck):
            await rt.process_natural_language(CORRECTION_TEXT)

        patcher.patch.assert_awaited_once()

    @pytest.mark.parametrize("concurrent", ["different", "equal"])
    async def test_a_refused_correction_does_not_restore_over_a_request_that_ran_during_its_detection(self, concurrent):
        record = _skill_record()
        pipeline = _pipeline(record)
        patcher = SimpleNamespace(patch=AsyncMock())
        # Round 3, R3-F1: an equal text in a distinct string object is what tells `is` from `==`.
        other = OTHER_REQUEST if concurrent == "different" else "".join(list(CORRECTION_TEXT))
        if concurrent == "equal":
            assert other == CORRECTION_TEXT and other is not CORRECTION_TEXT
        checked: list[str] = []

        async def detect(*, user_text: str, **_kwargs: Any) -> CorrectionSignal | None:
            checked.append(user_text)
            if len(checked) > 1:
                return None  # the concurrent request's own check
            # Another request starts and runs while this detection waits on the model (round 2).
            with pytest.raises(_PastTheCorrectionCheck):
                await rt.process_natural_language(other)
            return _signal()

        rt = _bare_runtime(detect=detect, manager=_manager(pipeline), pipeline=pipeline, patcher=patcher)

        reply = await rt.process_natural_language(CORRECTION_TEXT)

        patcher.patch.assert_not_awaited()
        assert reply["self_mod"] == {"status": APPROVAL_UNAVAILABLE, "error": CORRECTION_APPROVAL_UNAVAILABLE_DETAIL}
        assert len(checked) == 2
        assert rt._last_execution_text is other


class TestTheUnattendedConsumers:
    """A declined correction ran nothing: the consumers that read BF-877's marker record it as refused."""

    async def test_a_declined_correction_fails_its_scheduled_task_and_keeps_its_resume_checkpoint(self, tmp_path):
        asked: list[str] = []

        async def decline(description: str) -> bool:
            asked.append(description)
            return False

        record = _skill_record()
        pipeline = _pipeline(record, approval=decline)
        patcher = SimpleNamespace(patch=AsyncMock())
        rt = _bare_runtime(
            detect=AsyncMock(return_value=_signal()), manager=_manager(pipeline), pipeline=pipeline, patcher=patcher,
        )
        scheduler = TaskScheduler(process_fn=rt.process_natural_language)
        task = scheduler.schedule(CORRECTION_TEXT, delay_seconds=0)
        checkpoint = _checkpoint(tmp_path, "bf1036declined")
        store = PersistentTaskStore(process_fn=rt.process_natural_language, checkpoint_dir=str(tmp_path))

        await scheduler._execute_task(task)
        resumed = await store.resume_dag("bf1036declined")

        assert len(asked) == 2
        assert (task.status, approval_refusal(task.last_result)) == ("failed", CORRECTION_DECLINED_DETAIL)
        assert resumed == {"error": CORRECTION_DECLINED_DETAIL, "dag_id": "bf1036declined"}
        assert checkpoint.exists()
        patcher.patch.assert_not_awaited()
        assert record.status == "active"


class TestTheBootedShell:
    """A booted runtime: the shell records its request text, and startup wires the skill validator."""

    async def test_the_shell_records_the_request_its_last_execution_ran(self, runtime, tmp_path):  # noqa: F811
        target = tmp_path / "bf1036.txt"
        target.write_text("shell content")
        text = f"read the file at {target}"

        await ExecutionRenderer(Console(file=StringIO()), runtime).process_with_feedback(text)

        assert runtime._last_execution is not None
        assert runtime._last_execution_text == text

    async def test_startup_gives_the_patcher_the_skill_validator(self, runtime):  # noqa: F811
        assert isinstance(runtime._agent_patcher._skill_validator, SkillValidator)


class TestTheShellCorrection:
    """The seam: /correct, the detector, the record lookup, the patcher with the real validators, the manager,
    the runtime's attach, the knowledge store and the skill agent."""

    async def test_a_shell_correction_of_a_designed_skill_reaches_the_skill_agent_and_the_store(self, tmp_path):
        store = KnowledgeStore(KnowledgeConfig(enabled=True, repo_path=str(tmp_path / "knowledge"), auto_commit=False))
        await store.initialize()
        agent = SkillBasedAgent(pool="skills")
        designed = IntentDescriptor(
            name="fetch_page", params={"url": "page address"}, description="Fetch a web page", requires_reflect=True,
        )
        agent.add_skill(Skill(name="fetch_page", descriptor=designed, source_code=ORIGINAL_SOURCE, handler=_answer("https")))
        oracle = SimpleNamespace(write_semantic=AsyncMock(return_value=True))
        model = _Model(LLMResponse(content=DETECTION), LLMResponse(content=PATCHED_SOURCE))
        record = _skill_record()
        host = SimpleNamespace(
            pools={"skills": SimpleNamespace(healthy_agents=[agent.id])},
            registry=SimpleNamespace(get={agent.id: agent}.get),
            decomposer=SimpleNamespace(refresh_descriptors=lambda descriptors: None),
            _collect_intent_descriptors=lambda: list(SkillBasedAgent.intent_descriptors),
            _knowledge_store=store,
            oracle=oracle,
            _last_execution={"dag": _dag()},
            _last_execution_text=PREVIOUS_REQUEST,
            _correction_detector=CorrectionDetector(llm_client=model),
            _agent_patcher=_patcher(model),
        )
        retry = AsyncMock(return_value={"node_count": 1, "completed_count": 1})
        host.self_mod_manager = _manager(
            _pipeline(record), attach=functools.partial(ProbOSRuntime._add_skill_to_agents, host),
            collect=host._collect_intent_descriptors, store=store, runtime=host, retry=retry,
        )
        console = Console(file=StringIO(), width=200)

        await commands_plan.cmd_correct(host, console, "use http, not https")
        reply = await agent.handle_intent(IntentMessage(intent="fetch_page", params={"url": "example.org"}))

        output = console.file.getvalue()
        assert "Correction applied to skill_agent agent" in output
        assert "Retry successful — 1/1 tasks completed" in output
        assert reply.result == "http"
        assert [(skill.name, skill.origin) for skill in agent.skills] == [("fetch_page", "patched")]
        assert (record.status, record.source_code) == ("patched", PATCHED_SOURCE)
        repo = tmp_path / "knowledge"
        assert (repo / "skills" / "fetch_page.py").read_text(encoding="utf-8") == PATCHED_SOURCE
        assert list((repo / "agents").iterdir()) == []
        assert [call.args[0] for call in oracle.write_semantic.await_args_list] == ["skill"]
        assert [request.tier for request in model.requests] == ["fast", "standard"]
        assert "Execution success: yes" in model.requests[0].prompt  # the shell's execution, not the manager's copy
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)

    async def test_a_shell_correction_patches_and_retries_its_own_request_when_another_runs_during_detection(self):
        retry = AsyncMock(return_value={"node_count": 1, "completed_count": 1})
        manager = _manager(_pipeline(_skill_record()), attach=AsyncMock(), retry=retry)
        patcher = SimpleNamespace(patch=AsyncMock(return_value=_patch()))

        async def detect(**_kwargs: Any) -> CorrectionSignal:
            host._last_execution_text = OTHER_REQUEST  # another request starts while the detector waits on the model
            return _signal()

        host = SimpleNamespace(
            _last_execution={"dag": _dag()}, _last_execution_text=PREVIOUS_REQUEST,
            _correction_detector=SimpleNamespace(detect=detect), _agent_patcher=patcher, self_mod_manager=manager,
        )
        console = Console(file=StringIO(), width=200)

        await commands_plan.cmd_correct(host, console, "use http, not https")

        assert patcher.patch.await_args.args[2] == PREVIOUS_REQUEST
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)
        assert "Retry successful — 1/1 tasks completed" in console.file.getvalue()
```

**P-T-9** (`tests/fixtures/runtime_factory.py`): the new module receives fast teardown through the `runtime` fixture it imports (round 1, G1).

SEARCH:
```
    "tests/test_dag_proposal.py",
    "tests/test_escalation.py",
})
```
REPLACE:
```
    "tests/test_dag_proposal.py",
    "tests/test_escalation.py",
    # BF-1036: its two booted-runtime tests read nothing stop() leaves behind.
    "tests/test_bf1036_s2_skill_correction_reachable.py",
})
```

**P-T-10** (`tests/test_ad1270f_shutdown_grace.py`): the census pins the same set.

SEARCH:
```
        "tests/test_dag_proposal.py",
        "tests/test_escalation.py",
    })
    assert all((_REPO_ROOT / name).is_file() for name in FAST_TEARDOWN_EFFECTIVE_MODULES)
```
REPLACE:
```
        "tests/test_dag_proposal.py",
        "tests/test_escalation.py",
        "tests/test_bf1036_s2_skill_correction_reachable.py",
    })
    assert all((_REPO_ROOT / name).is_file() for name in FAST_TEARDOWN_EFFECTIVE_MODULES)
```

### Section 10: trackers

**P-TR-1** (`PROGRESS.md`): directly under the title line (`# ProbOS Progress`, once).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1036 (2026-12-09), #2010, slice 2 -- a correction of a designed skill reaches the skill agent, and a correction the runtime finds on its own asks for approval first, as a design does.**
- **Reach.** Four defects stopped every correction. The correction detector and the agent patcher read the model's `LLMResponse` as a string, so every live detection returned None. The interactive shell never recorded the request its last execution ran, which `/correct` needs. A skill record was looked up by an agent type the detector cannot name. `AgentPatcher` checked a skill with `CodeValidator`, which needs a `BaseAgent` subclass. Now both read `LLMResponse.content` (an error reply is a failed patch), the shell records the request text, a skill record is found by its intent, and the patcher checks a skill with the `SkillValidator` startup builds; with none wired it refuses. The patcher writes a skill's temporary module as UTF-8 (the locale encoding, cp1252 on Windows, broke a skill with non-ASCII text), and the detector is told whether the execution it is shown succeeded (it read the manager's copy, synced only when a correction is applied, so it said "no" after a success).
- **Approval.** A correction the runtime detects on its own passes `SelfModificationPipeline.approve_correction` after the detector classifies it and before the patch-generation model call, for every strategy. With `require_user_approval` on and no callback it is refused with BF-877's `approval_unavailable` marker; a declined or failing callback refuses it with a new `correction_declined` marker. `approval_refusal` reads both, so a scheduled task, cron trigger or persistent task records the request as not run and a refused DAG resume keeps its checkpoint. A declined design still reads as run to them, as before (#2116 AE1). `/correct` is the Captain's explicit approval. This closes #2116 Y1 (an agent correction hot-swapped without approval), which the detector fix would otherwise have made reachable.
- **Retry.** The runtime's correction retries the previous request (it retried the correction text) and does not look for a correction while any correction's retry runs (a count of running retries: a flag was lowered by the first of two overlapping retries to end). Each correction patches and retries the request its caller saw before its first await, so a request that runs meanwhile cannot take its place, and a refused correction restores the previous request's text only if no other request wrote its own meanwhile. `/correct` reports the retry from `node_count`/`completed_count`; every retry read as failed before.
- **Store.** `apply_correction` writes no `agents/` record and no Oracle `agent` record for a skill; its attach stored it under `skills/`.
- **Guard.** `tests/test_bf1036_s2_skill_correction_reachable.py` (23 tests, 28 cases; one drives a declined correction through the real task scheduler and DAG resume, four drive overlapping requests). The module joins the fast-teardown pinned set (`tests/fixtures/runtime_factory.py`). The fakes in `tests/test_agent_patcher.py` and `tests/test_correction_detector.py` now return `LLMResponse`. Live check: the Captain's, on a scratch data directory. Contract `prompts/bf-1036-s2-skill-correction-validator-approval.md`.
```

**P-TR-2** (`DECISIONS.md`): directly under the Era V heading. The SEARCH is the ASCII part of the heading (once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1036 slice 2 -- a skill correction is validated as the design validated it; a detected correction passes the design's approval policy (2026-12-09, #2010)

- **Approval for every strategy.** `approve_correction` reproduces the design's gate (`cognitive/self_mod.py`, BF-877): approval not required goes ahead; required with no callback is refused (`approval_unavailable`); a declined or raising callback is refused with a status of its own, `correction_declined`. Every refusal carries BF-877's `self_mod` marker and `approval_refusal` reads both statuses, so an unattended consumer records the request as not run; a declined design keeps `rejected_by_user`, which it does not read (#2116 AE1, BF-877's policy). The runtime asks after the detector's classification call and before the patch-generation call. `/correct` is explicit approval, as `pre_approved` is for a design. Widened from skills to every strategy because the detector fix makes the unapproved agent hot-swap (#2116 Y1) reachable. Rejected: a shared approval service (one method suffices; the design gate is unchanged).
- **Validator by strategy.** `AgentPatcher(..., skill_validator=)`. A skill is checked with `SkillValidator.validate(source, intent_name)`; with none wired it is refused. Startup passes the `SkillValidator` it builds and the pipeline's public `validator`/`sandbox`.
- **A skill is found by its intent.** Skills share the agent type they attach to, so matching a skill by type could patch the wrong skill. The detector names the intent it saw run.
- **No agent record for a skill.** `store_agent` and the Oracle `agent` write run for agents only; a skill's attach stores it.
- **Retry.** The previous request is detected against, patched against and retried. `retrying_correction` counts the retries running and suspends detection while any runs, so a retry is never taken for another correction; a flag was lowered by the first of two overlapping retries to end. Each correction reads the request it refers to before its first await (the runtime, `/correct`, `apply_correction`), so a request that runs meanwhile cannot take its place, and a refused correction restores the previous request's text only while the text is still its own. Rejected: a `contextvars` guard (it would also check a request that arrives during another's retry, which changes who is checked). Limit: a request arriving while any retry runs is not checked for a correction.
- **Shell text.** The renderer records the request text with the execution, in its existing AD-34 style. Rejected: detection on the renderer path (`/correct` is the shell's correction path).
- **Detector's success value.** `was_last_execution_successful(execution)` judges the execution the detector is shown; the manager's copy is synced only when a correction is applied. The design-flow callers keep the manager's copy (#2116 AE2).
- **UTF-8 temporary module** for a patched skill, as the design path and the sandbox write theirs.
- **Reversal.** Revert the commit; corrections become unreachable again.
```

## 7. Tests

| # | Test | Result on the base source |
|---|---|---|
| T1 | `TestThePatcher::test_a_skill_patch_is_checked_with_the_skill_validator` | FAILS: `TypeError` (no `skill_validator` keyword) |
| T2 | `TestThePatcher::test_a_skill_patch_the_skill_validator_refuses_is_not_compiled` | FAILS: `TypeError` |
| T3 | `TestThePatcher::test_with_no_skill_validator_wired_a_skill_patch_is_refused` | FAILS: `TypeError` (no `skill_validator` keyword) |
| T4 | `TestThePatcher::test_an_agent_patch_is_still_checked_with_the_code_validator` | FAILS: `TypeError` |
| T5 | `TestThePatcher::test_a_model_error_reply_is_a_failed_patch` | FAILS: `TypeError` |
| T6 | `TestTheDetector::test_the_detector_reads_the_reply_text` | FAILS: the signal is None |
| T7 | `TestTheManager::test_a_skill_record_is_found_by_its_intent_not_its_agent_type` | FAILS: `TypeError` (no `intent_name`) |
| T8 | `TestTheManager::test_a_skill_correction_writes_no_agent_record` | FAILS: `store_agent` awaited |
| T9 | `TestTheManager::test_an_agent_correction_still_writes_its_agent_record` | passes; the control |
| T10 | `TestTheManager::test_the_retry_runs_with_correction_checks_suspended` | FAILS: the guard is never seen raised (`seen` is `[]`, not `[True]`: the base manager has no `retrying_correction`) |
| T11 | `TestTheRuntimeApproval::test_with_approval_required_and_no_callback_a_detected_correction_is_refused` [skill, new_agent] | FAILS: the patch is awaited (the base looks the record up by its agent type and asks no approval). Also fails on the round-1 head: the detector is told `last_execution_success` is False |
| T12 | `TestTheRuntimeApproval::test_a_declined_correction_is_refused_with_the_declined_marker` [declines, raises] | FAILS: `_PastTheCorrectionCheck` is raised (the base lookup by agent type `fetch_page` finds no skill). Also fails on the round-1 head: no `self_mod` marker |
| T13 | `TestTheRuntimeApproval::test_an_approved_correction_is_patched_and_retries_the_previous_request_once` | FAILS: as T12 |
| T14 | `TestTheRuntimeApproval::test_without_required_approval_no_callback_is_needed` | FAILS: `patch` not awaited |
| T15 | `TestTheBootedShell::test_the_shell_records_the_request_its_last_execution_ran` | FAILS: `_last_execution_text` is None |
| T16 | `TestTheBootedShell::test_startup_gives_the_patcher_the_skill_validator` | FAILS: no `_skill_validator` |
| T17 | `TestTheShellCorrection::test_a_shell_correction_of_a_designed_skill_reaches_the_skill_agent_and_the_store` | FAILS: `TypeError` (no `skill_validator` keyword) when the patcher is built. Also fails on the round-1 head: the detector's prompt says `Execution success: no` |
| T18 | `TestThePatcher::test_a_skill_patch_with_non_ascii_text_is_compiled_from_a_utf8_file` | FAILS: `TypeError` (no `skill_validator` keyword). On the round-1 head it fails on any host: the temporary file is opened with no encoding |
| T19 | `TestTheUnattendedConsumers::test_a_declined_correction_fails_its_scheduled_task_and_keeps_its_resume_checkpoint` | FAILS: the callback is never asked (as T12). On the round-1 head: the task completes and the checkpoint is deleted |
| T20 | `TestTheManager::test_overlapping_retries_keep_correction_checks_suspended_until_the_last_one_ends` [returns, raises, cancelled] | FAILS (all three cases): `AttributeError: 'SelfModManager' object has no attribute 'retrying_correction'` on the base source. On the round-1 and round-2 heads `assert False is True`, where the test asks whether the guard is still raised after the first retry ended: it is not, while the second retry still runs |
| T21 | `TestTheManager::test_a_correction_retries_the_request_set_before_it_when_another_is_set_during_its_attach` | FAILS on the base source, the round-1 head and the round-2 head alike: the retry is awaited with `OTHER_REQUEST` (`Expected: mock('fetch https://example.org', on_event=None)`, `Actual: mock('count the words on example.org', on_event=None)`; all three read the request after the attach) |
| T22 | `TestTheRuntimeApproval::test_a_refused_correction_does_not_restore_over_a_request_that_ran_during_its_detection` [different, equal] | FAILS (both cases) on the base source with `_PastTheCorrectionCheck` (as T12: the base runtime does not stop at a correction check). On the round-1 and round-2 heads `_last_execution_text` is `PREVIOUS_REQUEST`, not the concurrent request's text: the restore put the previous request back over the one that ran. `equal` (round 3) is the case in which `is` and `==` differ |
| T23 | `TestTheShellCorrection::test_a_shell_correction_patches_and_retries_its_own_request_when_another_runs_during_detection` | FAILS on the base source: `AttributeError: 'NoneType' object has no attribute 'args'` (the patch is never awaited; the base looks the record up by agent type). On the round-1 and round-2 heads the patch's third argument is `OTHER_REQUEST`, not `PREVIOUS_REQUEST` |
| E1 | `test_agent_patcher.py`, `test_correction_detector.py` with the new fakes | Their patch/detect cases fail on the base source: the fakes now return the real type |
| E2 | the other files in section 9 | must pass |

23 functions, 28 cases. No clock sleeps and no model calls (T20 orders its two retries with `asyncio.Event`s); two tests boot the standard runtime fixture. Every row is a measured failure, not a reading (2026-12-09, scratch worktree, `-n 0`). On the source with the eight changed modules reverted to main `690250a6`, and the new constants of `self_mod.py` stubbed because the test module cannot be collected without them, 39 of the 77 cases in the four test files fail: 27 of the 28 cases of the new file (T9 passes) and 12 cases of the two changed files (E1). On the round-1 head `bcf509df`, with only `CORRECTION_DECLINED` stubbed, 14 cases fail: T11 (both cases), T12 (both), T17, T18, T19 and the seven cases of T20 to T23. On the round-2 head `b81b3e25`, the 7 cases of T20 to T23 fail and no other case of the new file.

## 8. Mutation table

Each mutant is applied to the post-build source alone, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | the validation step always calls `self._validator.validate(patched_source)` | T1, T17 |
| M2 | the skill validator is passed `record.agent_type` | T1 |
| M3 | `else: errors = ["no skill validator is wired"]` becomes `errors = []` | T3 |
| M4 | `self._clean_source(response.content)` becomes `self._clean_source(response)` | T1, T17 |
| M5 | the `if response.error:` branch is deleted | T5 |
| M6 | the detector parses `resp` | T6, T17 |
| M7 | `find_designed_record` matches every record by `agent_type` (the base logic) | T7, T17 |
| M8 | `if strategy != "skill":` is removed (store and Oracle always run) | T8, T17 |
| M9 | `finally:` (`self_mod_manager.py`) becomes `else:` (the count is lowered only when the retry returns) | T10, T20[raises], T20[cancelled] |
| M10 | the `retrying_correction` clause is removed from the runtime condition | T13, T20 |
| M11 | `self_mod_manager._last_execution_text = previous_text` becomes `= self._last_execution_text` | T13 |
| M12 | `refusal = (...)` becomes `refusal = None` | T11, T12, T19 |
| M13 | `approve_correction`'s no-callback branch returns None | T11 |
| M14 | `approve_correction`'s `except` sets `approved = True` | T12[raises] |
| M15 | `approve_correction`'s `require_user_approval` early return is deleted | T14 |
| M16 | the line `"self_mod": {"status": status, "error": detail},` is deleted | T11, T12, T19 |
| M17 | `self._last_execution_text = previous_text  # nothing ran` becomes `pass  # nothing ran` (deleting it would leave the `if` without a body) | T11 |
| M18 | the detector gets `last_execution_text=text` | T11 |
| M19 | the renderer's new assignment is deleted | T15 |
| M20 | `skill_validator=skill_validator` is deleted at startup | T16 |
| M21 | `/correct` drops `intent_name=correction.target_intent` | T17 |
| M22 | `/correct`'s condition becomes `retry.get("success")` | T17 |
| M23 | `if not isinstance(self_mod, dict) or self_mod.get("status") not in (APPROVAL_UNAVAILABLE, CORRECTION_DECLINED):` becomes `if not isinstance(self_mod, dict) or self_mod.get("status") != APPROVAL_UNAVAILABLE:` | T12, T19 |
| M24 | `return CORRECTION_DECLINED, CORRECTION_DECLINED_DETAIL` becomes `return "rejected_by_user", CORRECTION_DECLINED_DETAIL` | T12, T19 |
| M25 | `mode="w", suffix=".py", delete=False, encoding="utf-8",` (agent_patcher.py) becomes `mode="w", suffix=".py", delete=False,` | T18 |
| M26 | `last_execution_success=self.self_mod_manager.was_last_execution_successful(self._last_execution) if self.self_mod_manager else False,` becomes the same line with `was_last_execution_successful()` | T11 |
| M27 | `last_execution_success=runtime.self_mod_manager.was_last_execution_successful(runtime._last_execution) if runtime.self_mod_manager else False,` becomes the same line with `was_last_execution_successful()` | T17 |
| M28 | `execution = self._last_execution if execution is None else execution` becomes `execution = self._last_execution` | T11, T17 |
| M29 | `self._retrying_corrections -= 1` becomes `self._retrying_corrections = 0` (a flag again) | T20 |
| M30 | `self._retrying_corrections += 1` becomes `self._retrying_corrections = 1` | T20 |
| M31 | `original_text = self._last_execution_text` (`self_mod_manager.py`) is deleted, and `retried = False` becomes `retried = False; original_text = self._last_execution_text` (the read after the attach, as at the base) | T21 |
| M32 | `if self._last_execution_text is text:` becomes `if True:` | T22 |
| M33 | `record, correction, last_text or args,` becomes `record, correction, runtime._last_execution_text or args,` | T23 |
| M34 | `runtime.self_mod_manager._last_execution_text = last_text` becomes `runtime.self_mod_manager._last_execution_text = runtime._last_execution_text` | T23 |
| M35 | `if self._last_execution_text is text:` becomes `if self._last_execution_text == text:` | T22[equal] |

Not mutated: `total > 0` in `/correct` (round 1, F6). Only an injected result carries a negative count: Grep `"node_count"|"completed_count"` over `src/probos` finds each written as a `len(...)`, a sum, `0`, a test total or a counter (`decomposer.py:856-857`, `runtime.py:6215-6216`, `renderer.py:721-722`), none negative.

## 9. Focused check and process facts

**Focused check:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1036_s2_skill_correction_reachable.py tests/test_bf1036_skill_correction_attach.py tests/test_agent_patcher.py tests/test_correction_detector.py tests/test_correction_runtime.py tests/test_bf877_unapproved_design_is_refused.py tests/test_commands_plan.py tests/test_experience_panels.py tests/test_feedback_runtime.py tests/test_self_mod.py tests/test_selfmod_e2e.py tests/test_skill_agent.py tests/test_runtime_skill_routing.py tests/test_ad886_selfmod_tool_registration.py tests/test_ad1337_reflect_route.py tests/test_ad1360_s2b_direct_producer_guard.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1256_store_registry.py tests/test_ad1270f_shutdown_grace.py -q -n 0` (20 files)

**How the set was built:**
- Grep over `tests/` for `AgentPatcher|CorrectionDetector|find_designed_record|apply_correction|_last_execution_text|process_with_feedback|approval_refusal`.
- Added: the census and the architecture and registry checkers, the renderer-route tests, and (round 1, G1) the fast-teardown census `test_ad1270f_shutdown_grace.py`, which pins every module that imports the `runtime` fixture from `tests/fixtures/experience_shell.py`.
- Not added: `test_ad1194_unified_capability_triage.py`, which matches `was_last_execution_successful`; its fake serves `nl_gap_triage`, a caller this slice does not change (broad gate).
- **Limit:** a booted-runtime test that reaches the correction check without naming these symbols is covered by the broad gate.

**Expected counts:**
- **Registry:** unchanged (no store module).
- **Architecture:** equal before and after. Run `scripts/check_architecture_principles.py` at the base and record it. `SelfModManager` gains 1 method (13 ≤ 15) and `SelfModificationPipeline` 1 (11, from 10; triggers stay `[lines]`). No import crosses a layer (`runtime` → `cognitive.self_mod` already exists at `runtime.py:6048`). No connection or task is added.

**The ledger pair:** `scripts/gen_ad_ledger.py` regenerates it after the tracker blocks. No configuration setting.

## 10. Review properties (for the Diff Reviewer)

1. For any record whose `strategy` is `skill`, `AgentPatcher.patch` never calls `CodeValidator.validate`. It calls `SkillValidator.validate(source, record.intent_name)` exactly once, or returns failure when none is wired. Other strategies keep `CodeValidator` and the sandbox.
2. `CorrectionDetector.detect` reads only `LLMResponse.content`. `AgentPatcher.patch` reads its `content` and its `error`; an `error` gives a failed `PatchResult`. Neither passes the `LLMResponse` itself where text is expected.
3. In `process_natural_language`, no `AgentPatcher.patch` call happens for a detected correction unless `approve_correction` returned None. With no pipeline it refuses.
4. `approve_correction` matches `handle_unhandled_intent`'s gate (`self_mod.py:197-240`):
   - not required → None;
   - no callback → `APPROVAL_UNAVAILABLE` and a WARNING;
   - callback raises or declines → `CORRECTION_DECLINED` (the design's record says `rejected_by_user`; the gate's rule, decline or raise means not approved, is the same).
5. Every refusal reply carries `self_mod = {"status", "error"}`: `APPROVAL_UNAVAILABLE` when no callback is wired, `CORRECTION_DECLINED` when the callback declined or raised. In every refusal, `approval_refusal` and `extract_response_text` return the refusal text, and `_last_execution_text` is restored to the previous request unless it is no longer this request's string object (`is text`): another request wrote its own since (D4 names the one case identity cannot tell apart). `approval_refusal` still returns None for a declined design (`rejected_by_user`).
6. While any `apply_correction` retry runs, `retrying_correction` is True; it turns False only when the last running retry ends. The count of running retries is raised once, as the last statement before each retry's `try`, and lowered once in its `finally`, so no path (return, raise, cancellation) leaves it raised or takes it below zero. The runtime does not call the detector while it is True.
7. `find_designed_record` never returns a skill record unless `intent_name` equals the record's intent. Agent records match by type, as before.
8. For a skill record, `apply_correction` calls neither `store_agent` nor the Oracle `agent` write. For other strategies both run as before.
9. `/correct` asks no approval. It reports success only when the retry has no `error`, `node_count > 0` and `completed_count == node_count`.
10. Only the files of section 6, this contract, `PROGRESS.md`, `DECISIONS.md` and the ledger pair change.
11. `AgentPatcher._patch_skill` opens its temporary module with `encoding="utf-8"`.
12. The runtime's and `/correct`'s detection calls pass `was_last_execution_successful` the execution they give the detector. Its other callers are unchanged.
13. `tests/test_bf1036_s2_skill_correction_reachable.py` is in both pinned fast-teardown lists, and no test body in it reads what `stop()` leaves behind.
14. Each correction patches and retries the request its caller saw before its first await: the runtime's `previous_text`, `/correct`'s `last_text` and `apply_correction`'s `original_text`. No read of `_last_execution_text` that selects the request to detect against, patch or retry follows an `await` of the same function. The one read after an await in these three is the runtime's restore predicate (`if self._last_execution_text is text`, after the detector and approval awaits), which must see the current text and selects no request (round 3, R3-F2; A15).

## 11. What This Does NOT Change

- **#2116 AA1, AA2, AA4, AA5** (injected-only; reach unchanged). AA3's agent store and Oracle `agent` write are removed here.
- **Designed records are not restored at warm boot** (absence A4), so a skill restored after a restart cannot be corrected. Recorded for #2116.
- **Typed plain text in the interactive shell** does not run detection (renderer path); `/correct` is the shell's path.
- **Dependency resolution for a patched skill** (the design runs it, `self_mod.py:533-582`); a patch that imports an uninstalled package fails to compile.
- **`_PATCH_PROMPT`'s agent-class wording** for a skill; **`created_at=time.time()`**; `commands_plan`'s existing reaches into `runtime._agent_patcher` and `runtime._correction_detector`.
- **The design path's approval**, `handle_add_skill` (approved by the Captain's menu choice), warm boot, `_add_skill_to_agents`.
- **A declined design** (`rejected_by_user`) still reads as completed work to the task scheduler, cron and persistent tasks, as at the base; the consumers' BF-877 WARNINGs say "a design it needs" for a correction refusal too (#2116 AE1, P2, ordinary in an attended process).
- **Design-flow readers of the manager's execution copy** (the design path of `process_natural_language`, `routers/chat.py:1537`, `nl_gap_triage.py:58`) see None until a correction is applied, so designs get no AD-235 execution context until then and a stale copy of the correction's execution after it (#2116 AE2, P3, ordinary).
- **`approval_refusal`'s empty-error fallback** returns the design's text for either correction status; only an injected reply has an empty error.
- **Overlapping requests in main's model** (#2116 AE3, recorded, not changed here): (a) a request's text is written when it starts and its execution when it ends (`runtime.py:5932`, `:6346`), so a correction that starts while another request still runs can be shown one request's text with another's DAG, and two corrections refused while they overlap can leave the first one's text, which never ran, as the last request (each restores the text it saw at its start; the restore is skipped when another request wrote since) (P3; a correction sent while another request runs); (b) two corrections of one record at once can finish their attach, store and record update out of order, since `apply_correction` holds no per-record lock (P3; two corrections of the same agent or skill at once); (c) the console approval callback is not serialized, so with two prompts pending an answer can reach the other prompt (`approval_callbacks.py:94-110`; designs share it; P3; only the console-only shell, `__main__.py:838`, wires it, with a background request). The manager's execution copy, synced after the callers' awaits (`runtime.py:6036`, `commands_plan.py:298`), is read by no correction code, only by the design flows (#2116 AE2).

## 12. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2). The ledger pair is regenerated after them. No roadmap row.
- On merge, tick #2116 Y1. Record the AA3 update and the limits of section 11 on #2116, with AE1, AE2 and AE3 filed as #2116 Part AE items. #2010 closes after the live check.

## 13. Acceptance Criteria

1. Section 6 is applied as written; the oracle's files match it byte for byte.
2. The focused check passes. T1-T8 and T10-T23 fail on the base source; T11, T12, T17, T18 and T19 also fail on the round-1 head `bcf509df`, and T20 (all three cases), T21, T22 (both cases) and T23 on the round-2 head `b81b3e25` (measured, section 7).
3. M1-M35 are each killed by the tests named in section 8.
4. Registry and architecture counts are equal before and after.
5. One broad gate with a receipt (the orchestrator's).
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-09, main `67d49c57`)

- **`cognitive/agent_patcher.py`:** :9-13 type imports; :69-77 `__init__`; :85-91 docstring; :106-122 `complete` call; :124 `_clean_source(patched_source)`; :133-141 `CodeValidator` for every strategy; :144-151 strategy branch; :186-248 `_patch_skill` (:219 `exec_module`, :221 `handle_{intent_name}`); :254-267 `_clean_source` calls `.strip()`
- **`cognitive/correction_detector.py`:**
  - :45 `is_correction`; :86-87 no last text gives None; :100-109 `detect` try/except returns None
  - :115-143 `_format_dag` (`agent=` is the agent id); :145-147 `_parse_response(text)` and `text.strip()`; :171-172 `target_agent_type` defaults to `target_intent`
- **`types.py`:** :338-348 `LLMResponse(content, ..., error)`. **`cognitive/llm_client.py`:** :250, :1462, :2920 `complete -> LLMResponse`. **`cognitive/skill_designer.py`:** :119-127 reads `response.content`, refuses an error; :133-135 `handle_{intent_name}`
- **`cognitive/skill_validator.py`:** :31 `validate(source_code, intent_name) -> list[str]`; :45-61 imports and patterns; :63-88 one top-level async handler; :90-100 module-level statements
- **`cognitive/self_mod.py`:**
  - :30-39 `APPROVAL_UNAVAILABLE`, `_DETAIL`; :42-50 `approval_refusal`; :54-66 `DesignedAgentRecord`
  - :97, :115 the callback; :195-240 approval gate; :473-490, :518 `handle_add_skill` (no gate; its only caller is the shell's menu, `renderer.py:329-343`); :664-673 skill record
  - :679-681 `set_user_approval_fn`; :698-706 `validator`/`sandbox` properties
- **`self_mod_manager.py`:** :35-36 class; :85-87 last-execution fields; :89-188 `apply_correction`; :132-150 store and Oracle; :152-163 retry; :230-273 `_apply_skill_correction`; :275-286 `find_designed_record`; 12 direct methods
- **`runtime.py`:**
  - :669 default config `load_config(_DEFAULT_CONFIG)`; :1356 `self_mod_pipeline`; :1378 `self_mod_manager`; :1412 `_last_execution_text`
  - :5906-5933 preamble (:5928-5930 the SEARCH); :5972-6011 correction block; :6029 `_build_system_self_model` before :6031 decompose
  - :6048 local import of `APPROVAL_UNAVAILABLE`; :6174-6181 BF-877 reply; :6303-6304; :6406; :6923-6963 AD-886; :6970-7035 attach
- **`experience/renderer.py`:** :70-79; :329-343 skill design; :523 `_last_execution` (no text). **`experience/shell.py`:** :154-160, :362. **`__main__.py`:** :838, :4457-4462 `--data-dir`
- **`experience/commands/commands_plan.py`:** :230-329 (:247-252 detect, :262 lookup, :276-278 patch, :292-297 apply, :308-321 retry keys). **`experience/commands/approval_callbacks.py`:** :94-110
- **`cognitive/decomposer.py`:** :852-859 executor result keys. **`utils/response_formatter.py`:** :39-41. **`routers/chat.py`:** :944-946, :1005-1008 (only `proposed` is read). **Approval consumers:** `task_scheduler.py:151`, `workflow_cron.py:206`, `persistent_tasks.py:398`, `:505`
- **`startup/cognitive_services.py`:** :245-247; :279-286; :299-317; :570-581
- **Config:** `config_models/cognition.py:245-246`; `config/system.yaml:327-329` (`self_mod.enabled: true`, `require_user_approval: true`)
- **`warm_boot.py`:** :190-215; :259 "Warm boot restored: %s"; :509. **`knowledge/store.py`:** :34-44 subdirectories; :132-141 `initialize`; :258-277 `store_agent`; :321-343 `store_skill`
- **Architecture:** `docs/development/architecture-baseline.yaml:641-647`; `scripts/check_architecture_principles.py:187-188`
- **Tests:**
  - `test_agent_patcher.py:10-11`, :48-56, :59-65, :199-216
  - `test_correction_detector.py:9`, :17-26
  - `test_correction_runtime.py:539-599` (:579-580 the SEARCH)
  - `tests/fixtures/experience_shell.py:26-30`; `tests/fixtures/runtime_factory.py:102-106`
  - `test_experience_panels.py:144-153` (the read-file pattern)
  - `test_bf1036_skill_correction_attach.py:31-38`, :227-256
- **Round-1 repair, verified at head `bcf509df` (2026-12-09):**
  - `cognitive/self_mod.py`: :51-59 `approval_refusal` reads only `APPROVAL_UNAVAILABLE`; :233-249 a declined design's `rejected_by_user` record; :601-603 the design's UTF-8 temporary file; :692-726 `approve_correction` (:725 the decline return); `SelfModificationPipeline` has 11 direct methods (:95 to :758).
  - `runtime.py`: :5985-5990 detection (:5989 the manager's success); :6010-6028 the refusal reply (:6025-6027 the marker only when unavailable); :6168-6173 a declined design's `self_mod`; :6215-6216 attached to a no-node reply.
  - `self_mod_manager.py`: :309-322 `was_last_execution_successful` reads `self._last_execution`; 13 direct methods. `cognitive/agent_patcher.py:223-227` the temporary file with no encoding; `cognitive/sandbox.py:79-81` UTF-8.
  - `experience/commands/commands_plan.py:251` the manager's success; :297-298 the sync; :318 `total`.
  - Consumers: `task_scheduler.py:151-161`; `workflow_cron.py:206`; `persistent_tasks.py:398-407` (a refused resume returns before :407 deletes the checkpoint), :505.
  - `startup/cognitive_services.py:273-287` (the `SkillValidator` only when `self_mod.enabled`), :576-582.
  - Tests: `tests/fixtures/runtime_factory.py:82-92`; `tests/test_ad1270f_shutdown_grace.py:1354-1378`; `tests/test_bf877_unapproved_design_is_refused.py:604` (`another-status`: `rejected_by_user` reads as None; unchanged), :863-897; `tests/test_bf817_resume_redecomposes.py:32-66` (the checkpoint shape); `tests/test_agent_patcher.py:70-78`.

## 15. Absence Verified (2026-12-09)

- **A1. CLAIM:** the detector and the patcher receive an `LLMResponse`, and no caller unwraps it.
  - RUN: Grep `async def complete\(` over `src/probos`; read `correction_detector.py:100-109`, `:145-147`, `agent_patcher.py:106-124`.
  - FOUND: `llm_client.py:250`, `:1462`, `:2920` (all `-> LLMResponse`); the result goes straight into `_parse_response` and `_clean_source`.
  - HOLDS: yes.
- **A2. CLAIM:** the interactive shell never sets `_last_execution_text`.
  - RUN: Grep `_last_execution_text\s*=` over `src/probos`.
  - FOUND: `runtime.py:5930`, `:5995`, `:6406`; `commands_plan.py:294` (the manager's). Nothing in `renderer.py`; `shell.py:362` calls `process_with_feedback`.
  - HOLDS: yes.
- **A3. CLAIM:** an NL result has no `success`, `total` or `completed` key.
  - RUN: Grep `execution_result\["(success|total|completed)"\]|"total":` in `runtime.py`; read `decomposer.py:852-859`.
  - FOUND: none.
  - HOLDS: yes.
- **A4. CLAIM:** designed records are not restored at warm boot.
  - RUN: Grep `DesignedAgentRecord\(` over `src/probos`.
  - FOUND: `cognitive/self_mod.py` only (14 sites; `git grep -n -F 'DesignedAgentRecord(' 690250a6 -- src/probos`, also 14 at the round-2 head).
  - HOLDS: yes.
- **A5. CLAIM:** only two test files build the detector or the patcher, and their fakes return `str`.
  - RUN: Grep `AgentPatcher\(|CorrectionDetector\(` over `tests/` (count).
  - FOUND: `test_agent_patcher.py` 9, `test_correction_detector.py` 12; fakes at :54-56 and :24-26.
  - HOLDS: yes.
- **A6. CLAIM:** `MockLLMClient` never answers `is_correction`, so booted tests are not changed by the detector fix.
  - RUN: Grep `is_correction` over `src/probos`.
  - FOUND: `correction_detector.py:45`, `:163`.
  - HOLDS: yes.
- **A7. CLAIM:** one existing test drives `process_natural_language` through a wired detector.
  - RUN: Grep `_correction_detector = ` over `tests/`.
  - FOUND: `test_correction_runtime.py:564`; `conftest.py:548` and `test_commands_plan.py:30` set None.
  - HOLDS: yes (it is updated by P-T-7).
- **A8. CLAIM:** the correction path has no approval check today.
  - RUN: case-insensitive Grep `approv` in `cognitive/agent_patcher.py`, `cognitive/correction_detector.py` and `self_mod_manager.py`.
  - FOUND: `self_mod_manager.py:97`, `:168` only.
  - HOLDS: yes.
- **A9. CLAIM:** no test pins `code_validator=self_mod_pipeline._validator` or the renderer line.
  - RUN: Grep `code_validator=self_mod_pipeline|AD-34 duplication|_last_execution = execution_result` over `tests/`.
  - FOUND: none.
  - HOLDS: yes.
- *A10 to A13 were run on head `bcf509df`, round 1's candidate: their line numbers are that head's, and the repair moves the lines after its first edit in `self_mod.py`, `runtime.py`, `commands_plan.py` and `agent_patcher.py` down by a few.*
- **A10. CLAIM:** among the self-mod paths, only `AgentPatcher._patch_skill` opens a temporary source file without an encoding.
  - RUN: Grep `NamedTemporaryFile\(` over `src/probos` and read the call at each hit.
  - FOUND: `agent_patcher.py:223` (none); `sandbox.py:79`, `self_mod.py:601`, `warm_boot.py:143` and `:563` (`utf-8`). The other hits write binary or non-source files: `avatars/rhubarb_backend.py:168`, `episodic_health.py:386`, `integrations/template_registry.py:85`, `skill_framework.py:226` and `:441`.
  - HOLDS: yes.
- **A11. CLAIM:** only the two correction sites write the manager's `_last_execution`.
  - RUN: Grep `self_mod_manager\._last_execution\b|\._last_execution = |_last_execution=` over `src/probos`.
  - FOUND: `commands_plan.py:297`, `runtime.py:6035` (the manager's); `renderer.py:523`, `commands_plan.py:185`, `runtime.py:6345` (the runtime's).
  - HOLDS: yes.
- **A12. CLAIM:** no test pins `approval_refusal`'s source, and the only readers of a reply's `self_mod` are `approval_refusal` and the chat route's `proposed` check.
  - RUN: Grep `approval_refusal|NamedTemporaryFile` over `tests/` (files); Grep `\["self_mod"\]|get\("self_mod"` over `src/probos`.
  - FOUND: tests: `test_bf877_unapproved_design_is_refused.py`, the new file, and `test_sandbox_security.py`/`test_code_validator_security.py` (their own temporary files); src: `self_mod.py:55`, `routers/chat.py:1005` (`proposed` only), `experience/panels.py:175` (the status panel, not a reply), and the writers `runtime.py:6027`, `:6216`, `:6631`.
  - HOLDS: yes.
- **A13. CLAIM:** no zero-argument fake of `was_last_execution_successful` is reached by the two changed callers.
  - RUN: Grep `was_last_execution_successful` over `*.py`.
  - FOUND: `test_correction_runtime.py:578` (`MagicMock`, any arguments); `test_ad1194_unified_capability_triage.py:1506` (`lambda: ok`, served to `nl_gap_triage.successful_execution_context`, unchanged).
  - HOLDS: yes.
- **A14. CLAIM (round 2, head `b81b3e25`):** the correction path's shared request state is written and read only where D4, D7 and section 11 say.
  - RUN: Grep `_last_execution_text|_last_execution\b|retrying_correction` over `src/probos`; Grep `apply_correction\(` over `src/probos` and `tests/`; Grep `_user_approval_fn` over `src/probos`.
  - FOUND: the runtime's text written at `runtime.py:5932` (request start), `:6014` (the refusal restore), `:6448` (`execute_proposal`), `renderer.py:526`; the manager's text and execution written only at `runtime.py:6036-6037` and `commands_plan.py:298-299`, each just before `apply_correction`, whose only callers are `runtime.py:6038` and `commands_plan.py:300` (tests set the field before the call); read in `apply_correction` at `self_mod_manager.py:160`, after the attach await (`:107`/`:111`) and, for an agent, the store (`:140`, `:148`); `/correct` re-reads the runtime's text after its detect and patch awaits (`commands_plan.py:282`, `:299`); the guard written at `self_mod_manager.py:90`, `:162`, `:171` and read at `runtime.py:5982`; the approval callback awaited at `self_mod.py:243` (design) and `:730` (`approve_correction`), wired only by `shell.py:158` when `self_mod_console_approval` (`__main__.py:838`).
  - HOLDS: yes; each is fixed here (D4, D7) or recorded (section 11: AE2, AE3).
- **A15. CLAIM (round 3, head `12edd999`):** in `process_natural_language`, `cmd_correct` and `apply_correction` the only read of `_last_execution_text` after the function's first await is the runtime's restore predicate (property 14).
  - RUN: Grep `_last_execution_text` over `src/probos`.
  - FOUND: reads in the three at `runtime.py:5931` (before the first await, `:5946`) and `:6017` (the restore predicate, after the detect and approval awaits), `commands_plan.py:249` (before `:252`), `self_mod_manager.py:108` (before `:112`). Every other hit is a write (`runtime.py:5932`, `:6018`, `:6041`, `:6452`, `renderer.py:526`, `commands_plan.py:304`), a declaration (`runtime.py:620`, `:1412`, `self_mod_manager.py:87`) or a reader outside the three (`runtime.py:6532` `record_feedback`; `self_mod_manager.py:342`, #2116 AE2). The round-3 review's AST census found the same reads.
  - HOLDS: yes.

## 16. Check again at build time

- `git diff --stat 67d49c57 <build base> -- src/probos tests/test_agent_patcher.py tests/test_correction_detector.py tests/test_correction_runtime.py` touches none of section 6's files, or each SEARCH still occurs exactly once.
- `# ProbOS Progress` and `Civilization (Phases 31-36)` each occur once.
- `tests/test_bf1036_s2_skill_correction_reachable.py` does not exist.

## 17. Live check (the Captain's, after deploy; S2-D5)

Run it on a scratch data directory, never the vessel's. Stop the vessel first: the scratch instance uses the same ports. Use a config with `self_mod.enabled: true` and `require_user_approval: true` (`config/system.yaml` has both; otherwise use a copy of your usual config with those two set).

**A. Shell (approved correction, before and after a restart)**
1. Start `probos --config <config> --data-dir <empty scratch dir>`.
2. Ask for something no agent does. At the self-modification menu, choose the **add skill** option. If only "Create new …" is offered, rephrase.
   - Expect "✓ Skill '<type>' designed and registered" and an answer.
3. Run `/correct <what to change>`.
   - Expect "Correction applied to <type> agent", "Changed: …" and "Retry successful — N/N tasks completed".
4. Ask the same request again. Expect the corrected answer.
5. Check the files:
   - `<scratch>\knowledge\skills\<intent>.py` holds the corrected source.
   - `<scratch>\knowledge\agents\` has no `<type>.py`.
6. `/quit`, start the same command again, and ask again.
   - Expect the corrected answer.
   - The log has "Warm boot restored: … skill(<intent>) …".

**B. Runtime-detected correction with no approval prompt (the refusal)**
1. Start `probos serve --config <config> --data-dir <scratch>`.
2. In the HXI main chat (the Ship's Computer, not a crew DM), ask for something unhandled and approve it with **Build Agent**. Expect an answer.
3. Send a correction such as "that's wrong, the X should be Y".
   - Expect the reply "Not corrected: changing a designed agent needs the Captain's approval. None is on record for this correction, and this process has no approval prompt. Apply it with /correct at the shell."
   - Expect a WARNING "BF-1036: refused a correction of designed agent '<type>' (intent '<intent>')".
   - The agent still answers the old way.
   - If you get a normal answer instead, the detector did not read the message as a correction: rephrase.

**If the corrected skill is not attached**
- "Could not interpret correction": the detector returned None. Look in the log for "CorrectionDetector" (DEBUG) and check that the last request ran in this session.
- "No designed agent found for '…'": no record has this intent. Records do not survive a restart, so design and correct in one session.
- "Correction failed: patched code did not pass validation" with "Error: …": `SkillValidator`'s errors on the model's patch. Rephrase the correction.
- "Correction could not be applied to <type>": the WARNING "apply_correction failed: <exc>".
- Applied but the old answer after the restart: the WARNING "Failed to persist skill", "Warm boot: skill <intent> restore failed", or a marker under `<scratch>\knowledge\skill_quarantine\`.

## 18. Prior Art and Blind Spots

- **External:** not reviewed; this is ProbOS plumbing (a misread return type, wiring, and an approval gate copied from BF-877). `docs/research/reference-projects.md` was not consulted because no external review was done.
- **Internal:** AD-229/230/232 (detector, patcher, detection before decomposition), BF-877 (the approval-unavailable refusal and its consumers), AD-1194 (`pre_approved`), slice 1 of this issue.
- **Blind spots:**
  - **Typed clients.** `llm_client: Any` let both misreads pass type checking. Considered and deferred: typing these parameters as `BaseLLMClient`, or scanning for other callers that treat `LLMResponse` as `str` (for #2116).
  - **Console prompt under a spinner.** The only process with a console callback is the console-only shell (`__main__.py:838`; `serve` wires none, `:1086`). A background request there (a scheduled task or cron) could prompt at the console mid-request, and `user_self_mod_approval` does not stop the renderer's spinner (`approval_callbacks.py:94-110`); two prompts at once are #2116 AE3 (c). This is the same for designs.
  - **The retry-window guard.** A request arriving while any correction's retry runs is not checked for a correction (D7).
  - **Overlapping requests (round 2).** A shared flag, a read of the request after an await and an unconditional restore each let one request's run change another's correction. The request is now read before the first await, the guard counts, and the restore checks identity (D4, D7); the limits of main's model are #2116 AE3.
  - **Refusal kinds × consumers (round 1).** The marker was first attached to one refusal kind only; a declined correction read as completed work. Each refusal kind now has a status `approval_refusal` reads, and T19 crosses one into the real consumers. A declined design is the same gap at the base (#2116 AE1).
  - **Locale encoding.** A temporary module written in the locale encoding breaks a non-ASCII skill on Windows (D13).
