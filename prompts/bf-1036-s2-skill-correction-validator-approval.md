# BF-1036 (#2010), slice 2: a correction of a designed skill reaches the skill agent; a correction the runtime finds on its own asks for approval first

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- read-only consult (bf1036c), saved by the orchestrator
**Revised by:** orchestrator (Copilot), 2026-12-09: section 8, M4's killers corrected from T1, T5, T17 to T1, T17 (measured on the built tree in scratch, 21 of 22 mutants killed as named: T5's model-error reply returns before `_clean_source`, so under M4 the tests that fail are T1 to T4 and T17); no design change. Revised again by orchestrator (Copilot), 2026-12-09 17:15Z: the Status line moved to main `690250a6` (slice 1, BF-1030 S3b and AD-1393 S1 merged) after the oracle applied all 29 edits on that tree and emitted the same file blobs as on the S3b head, and the Number line records BF-1048 (#2119), filed since; no design change.
**Status:** Ready to build from main `690250a6` (slice 1, BF-1030 S3b and AD-1393 S1 merged). Every SEARCH outside the trackers names source or test lines that S3b and S1 do not touch.
**Number:** BF-1036 (#2010), already allocated. This item allocates none (the highest BF was BF-1047 when this was drafted; BF-1048 was filed since, #2119). This is slice 2 of 2; the issue closes after the live check.
**Dependencies:** slice 1 (PR #2117, merged).
**Estimated tests:** 1 new file, `tests/test_bf1036_s2_skill_correction_reachable.py`, with 17 test functions and 19 cases. Three existing files change: the fakes in `test_agent_patcher.py` and `test_correction_detector.py`, and one test in `test_correction_runtime.py`.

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

1. **Approval** (`SelfModificationPipeline.approve_correction`, called by the runtime before any model patch call):
   - It applies the design's policy to a correction the runtime detected on its own, for every strategy.
   - Approval not required: proceed.
   - Required with no callback: refuse with BF-877's `approval_unavailable` marker.
   - The callback declines or raises: refuse.
   - `/correct` is the Captain's explicit approval and is not asked again.
2. **Reach:**
   - The detector and the patcher read `LLMResponse.content`; the patcher treats an error reply as a failure.
   - The shell records the request text of its last execution.
   - A skill record is found by its intent.
   - `AgentPatcher` checks a skill with `SkillValidator` (S2-D1). Startup passes the pipeline's public `validator`/`sandbox` and the `SkillValidator` it builds.
3. **Store:** `apply_correction` skips `store_agent` and the Oracle `agent` write for a skill (S2-D2).
4. **Retry:**
   - The runtime keeps the previous request's text for the detector, the patch and the retry.
   - `SelfModManager.retrying_correction` is True while the retry runs, and the runtime does not look for a correction then.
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
  - With no skill validator wired, a skill patch fails with "Validation failed: no skill validator is wired". The model is still asked once, which is cheaper than a second check before the call; production always wires it.
- **D2 (S2-D2). No agent record for a skill.** `store_agent` and the Oracle `agent` write run only when `strategy != "skill"`. The skill's attach already ran `store_skill` and the Oracle `skill` write (`runtime.py:7011-7035`).
- **D3 (S2-D3, widened). Approval, for every strategy.**
  - `approve_correction(agent_type, intent_name, explanation)` returns None (go ahead) or `(status, reply)`.
  - `(APPROVAL_UNAVAILABLE, CORRECTION_APPROVAL_UNAVAILABLE_DETAIL)`: approval is required and no callback is wired. A WARNING is logged.
  - `("rejected_by_user", CORRECTION_DECLINED_DETAIL)`: the callback declined or raised.
  - The runtime calls it after the record is found and before `patch`. With no pipeline it refuses as unavailable.
  - Widened because D6 makes Y1 reachable: without this, an agent correction in HXI chat or a scheduled task would hot-swap code unapproved.
- **D4. The refusal reply.**
  - Shape: `{"results": {}, "input", "response": reply, "correction": {"success": False, ..., "changes": reply}}`.
  - When the status is `APPROVAL_UNAVAILABLE`, it also carries `"self_mod": {"status", "error"}`. `approval_refusal` then reads it, so a task scheduler, cron or persistent task records the request as refused, not run (`task_scheduler.py:151`, `workflow_cron.py:206`, `persistent_tasks.py:398`/`:505`).
  - `_last_execution_text` goes back to the previous request, because nothing ran.
- **D5 (S2-D4).** Test 17 crosses every changed seam: the real `cmd_correct`, `CorrectionDetector`, `find_designed_record`, `AgentPatcher` with the real validators, `apply_correction`, the runtime's `_add_skill_to_agents`, a real `KnowledgeStore` and a `SkillBasedAgent`.
- **D6. Read `LLMResponse.content`.** The patcher fails on `response.error` with "LLM call failed: <error>", as the design path refuses an error reply (`skill_designer.py:119-124`).
- **D7. Previous text and the retry guard.**
  - `process_natural_language` keeps `previous_text` before `:5930` overwrites it.
  - The detector, the patch and the manager's retry use it.
  - `SelfModManager.retrying_correction` is set in a `try/finally` around the retry. The runtime skips detection while it is True.
  - Limit: a request that arrives during another request's retry is not checked for a correction.
- **D8. A skill record is found by its intent.** `find_designed_record(agent_type, intent_name="")` matches an agent record by type and a skill record only by `intent_name`. A skill is never matched by type alone, because several skills share one type and the wrong one would be patched.
- **D9. The shell records the request text.** `process_with_feedback` sets `runtime._last_execution_text = text` beside `_last_execution`, in the renderer's existing style (`renderer.py:523`).
- **D10. `/correct` reports the retry** from `node_count` and `completed_count`. Success is no error, `node_count > 0` and all nodes completed.
- **D11. Method counts.**
  - `SelfModManager` gains one method (the property), for 13 direct methods; the threshold is 15 (`scripts/check_architecture_principles.py:188`).
  - `SelfModificationPipeline` gains one, for 12. Its baseline trigger stays `[lines]` (`docs/development/architecture-baseline.yaml:641-647`).
  - `AgentPatcher` and `CorrectionDetector` stay small. `ProbOSRuntime`'s method count is unchanged.

## 4. What reads the change

| Consumer | Where | Effect |
|---|---|---|
| Shell `/correct` | `commands_plan.py:230-329` | Works end to end for a skill. Retry reported correctly. No approval prompt. |
| HXI chat, channels, task scheduler, cron | `routers/chat.py:944-946`, `channels/base.py:391`, `task_scheduler.py:151-184`, `workflow_cron.py:206` | A detected correction with approval required and no callback is refused. The reply text says so and `approval_refusal` reads the marker. |
| Attended console approval | `experience/commands/approval_callbacks.py:94-110` | Asked "Correct designed agent: … Approve? [y/n]" when a process with a console callback detects a correction. |
| Design path | `self_mod.py:126-240`, `:473-677` | Unchanged |
| Warm boot | `warm_boot.py:190-215`, `:509` | Restores the patched `skills/<intent>.py`. No `agents/` file for a skill. |
| Feedback/introspection readers of `_last_execution_text` | `self_mod_manager.py:309`, `runtime.py:6486` | After a shell request they now see that request's text instead of None or a stale one. |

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

# BF-1036: the replies to a correction the runtime detected on its own and did not apply.
# The shell's /correct is the Captain's explicit approval and is not asked again.
CORRECTION_APPROVAL_UNAVAILABLE_DETAIL = (
    "Not corrected: changing a designed agent needs the Captain's approval. None is on "
    "record for this correction, and this process has no approval prompt. Apply it with "
    "/correct at the shell."
)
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
        required and no callback is wired (as BF-877 refuses a design), ``"rejected_by_user"``
        when the callback declined or raised. The runtime asks before any model call. The
        shell's ``/correct`` is the Captain's explicit approval, as ``pre_approved`` is for a
        design, and does not call this.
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
            return "rejected_by_user", CORRECTION_DECLINED_DETAIL
        return None
```

### Section 2: `src/probos/self_mod_manager.py`

**P-MG-1** (`src/probos/self_mod_manager.py`): the retry flag.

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
        # BF-1036: True while apply_correction re-runs the corrected request; the runtime
        # does not look for a correction in that run.
        self._retrying_correction = False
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

**P-MG-3** (`src/probos/self_mod_manager.py`): the retry runs with the flag set.

SEARCH:
```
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
        if original_text:
            self._retrying_correction = True
            try:
                retried = True
                retry_result = await self._process_natural_language_fn(
                    original_text, on_event=None,
                )
            except Exception as exc:
                retry_result = {"error": str(exc)}
            finally:
                self._retrying_correction = False
```

**P-MG-4** (`src/probos/self_mod_manager.py`): a skill record is found by its intent; the flag is readable.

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
        """True while ``apply_correction`` re-runs the corrected request (BF-1036)."""
        return self._retrying_correction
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
                    last_execution_success=self.self_mod_manager.was_last_execution_successful() if self.self_mod_manager else False,
                )
                if correction:
                    record = self.self_mod_manager.find_designed_record(
                        correction.target_agent_type,
                        intent_name=correction.target_intent,
                    ) if self.self_mod_manager else None
                    if record and self._agent_patcher:
                        # BF-1036: the design's approval policy, before any model patch call.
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
                            self._last_execution_text = previous_text  # nothing ran
                            reply: dict[str, Any] = {
                                "results": {},
                                "input": text,
                                "response": detail,
                                "correction": {
                                    "success": False,
                                    "agent_type": record.agent_type,
                                    "changes": detail,
                                    "retried": False,
                                    "retry_result": None,
                                },
                            }
                            if status == APPROVAL_UNAVAILABLE:
                                # BF-877's marker: an unattended caller reads the request as refused.
                                reply["self_mod"] = {"status": status, "error": detail}
                            return reply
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
            if not retry.get("error") and total and ok == total:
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
        self.calls: list = []

    def validate(self, source: str, intent_name: str):
        self.calls.append(intent_name)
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

**P-T-7** (`tests/test_correction_runtime.py`): the runtime path now asks for approval and checks the retry flag.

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
approval check (#2116, Part Y1); it now passes the design's approval policy before any model call.
"""

from __future__ import annotations

import functools
import json
import logging
from io import StringIO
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
    CORRECTION_DECLINED_DETAIL,
    DesignedAgentRecord,
    SelfModificationPipeline,
    approval_refusal,
)
from probos.cognitive.skill_validator import SkillValidator
from probos.config import KnowledgeConfig, SelfModConfig
from probos.experience.commands import commands_plan
from probos.experience.renderer import ExecutionRenderer
from probos.knowledge.store import KnowledgeStore
from probos.runtime import ProbOSRuntime
from probos.self_mod_manager import SelfModManager
from probos.substrate.skill_agent import SkillBasedAgent
from probos.types import IntentDescriptor, IntentMessage, IntentResult, LLMResponse, Skill
from probos.utils.response_formatter import extract_response_text

from tests.fixtures.experience_shell import runtime  # noqa: F401 -- pytest fixture (a booted runtime)

PREVIOUS_REQUEST = "fetch https://example.org"
CORRECTION_TEXT = "no, use http not https"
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
    """The record a correction names, what is stored, and the retry flag."""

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
        assert "BF-1036: refused a correction" in caplog.text

    @pytest.mark.parametrize("how", ["declines", "raises"])
    async def test_a_declined_correction_is_refused_without_the_unattended_marker(self, how):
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
        assert "self_mod" not in reply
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
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)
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
- **Reach.** Four defects stopped every correction. The correction detector and the agent patcher read the model's `LLMResponse` as a string, so every live detection returned None. The interactive shell never recorded the request its last execution ran, which `/correct` needs. A skill record was looked up by an agent type the detector cannot name. `AgentPatcher` checked a skill with `CodeValidator`, which needs a `BaseAgent` subclass. Now both read `LLMResponse.content` (an error reply is a failed patch), the shell records the request text, a skill record is found by its intent, and the patcher checks a skill with the `SkillValidator` startup builds; with none wired it refuses.
- **Approval.** A correction the runtime detects on its own passes `SelfModificationPipeline.approve_correction` before any model call, for every strategy. With `require_user_approval` on and no callback it is refused, with BF-877's `approval_unavailable` marker so a scheduled task reads it as not run. A declined or failing callback refuses it too. `/correct` is the Captain's explicit approval. This closes #2116 Y1 (an agent correction hot-swapped without approval), which the detector fix would otherwise have made reachable.
- **Retry.** The runtime's correction retries the previous request (it retried the correction text) and does not look for a correction during that retry. `/correct` reports the retry from `node_count`/`completed_count`; every retry read as failed before.
- **Store.** `apply_correction` writes no `agents/` record and no Oracle `agent` record for a skill; its attach stored it under `skills/`.
- **Guard.** `tests/test_bf1036_s2_skill_correction_reachable.py` (17 tests, 19 cases). The fakes in `tests/test_agent_patcher.py` and `tests/test_correction_detector.py` now return `LLMResponse`. Live check: the Captain's, on a scratch data directory. Contract `prompts/bf-1036-s2-skill-correction-validator-approval.md`.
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

- **Approval for every strategy.** `approve_correction` reproduces the design's gate (`cognitive/self_mod.py`, BF-877): approval not required goes ahead; required with no callback is refused (`approval_unavailable`); a declined or raising callback is refused. The runtime asks before the patch's model call. `/correct` is explicit approval, as `pre_approved` is for a design. Widened from skills to every strategy because the detector fix makes the unapproved agent hot-swap (#2116 Y1) reachable. Rejected: a shared approval service (one method suffices; the design gate is unchanged).
- **Validator by strategy.** `AgentPatcher(..., skill_validator=)`. A skill is checked with `SkillValidator.validate(source, intent_name)`; with none wired it is refused. Startup passes the `SkillValidator` it builds and the pipeline's public `validator`/`sandbox`.
- **A skill is found by its intent.** Skills share the agent type they attach to, so matching a skill by type could patch the wrong skill. The detector names the intent it saw run.
- **No agent record for a skill.** `store_agent` and the Oracle `agent` write run for agents only; a skill's attach stores it.
- **Retry.** The previous request is detected against, patched against and retried. `retrying_correction` suspends detection during the retry, so a retry is never taken for another correction. Limit: a request arriving during another's retry is not checked for a correction.
- **Shell text.** The renderer records the request text with the execution, in its existing AD-34 style. Rejected: detection on the renderer path (`/correct` is the shell's correction path).
- **Reversal.** Revert the commit; corrections become unreachable again.
```

## 7. Tests

| # | Test | Result on the base source |
|---|---|---|
| T1 | `TestThePatcher::test_a_skill_patch_is_checked_with_the_skill_validator` | FAILS: `TypeError` (no `skill_validator` keyword) |
| T2 | `TestThePatcher::test_a_skill_patch_the_skill_validator_refuses_is_not_compiled` | FAILS: `TypeError` |
| T3 | `TestThePatcher::test_with_no_skill_validator_wired_a_skill_patch_is_refused` | FAILS: `AttributeError` (`LLMResponse` has no `strip`) |
| T4 | `TestThePatcher::test_an_agent_patch_is_still_checked_with_the_code_validator` | FAILS: `TypeError` |
| T5 | `TestThePatcher::test_a_model_error_reply_is_a_failed_patch` | FAILS: `TypeError` |
| T6 | `TestTheDetector::test_the_detector_reads_the_reply_text` | FAILS: the signal is None |
| T7 | `TestTheManager::test_a_skill_record_is_found_by_its_intent_not_its_agent_type` | FAILS: `TypeError` (no `intent_name`) |
| T8 | `TestTheManager::test_a_skill_correction_writes_no_agent_record` | FAILS: `store_agent` awaited |
| T9 | `TestTheManager::test_an_agent_correction_still_writes_its_agent_record` | passes; the control |
| T10 | `TestTheManager::test_the_retry_runs_with_correction_checks_suspended` | FAILS: no `retrying_correction` |
| T11 | `TestTheRuntimeApproval::test_with_approval_required_and_no_callback_a_detected_correction_is_refused` [skill, new_agent] | FAILS: the lookup `TypeError` is swallowed, then `_PastTheCorrectionCheck` is raised |
| T12 | `TestTheRuntimeApproval::test_a_declined_correction_is_refused_without_the_unattended_marker` [declines, raises] | FAILS: as T11 |
| T13 | `TestTheRuntimeApproval::test_an_approved_correction_is_patched_and_retries_the_previous_request_once` | FAILS: as T11 |
| T14 | `TestTheRuntimeApproval::test_without_required_approval_no_callback_is_needed` | FAILS: `patch` not awaited |
| T15 | `TestTheBootedShell::test_the_shell_records_the_request_its_last_execution_ran` | FAILS: `_last_execution_text` is None |
| T16 | `TestTheBootedShell::test_startup_gives_the_patcher_the_skill_validator` | FAILS: no `_skill_validator` |
| T17 | `TestTheShellCorrection::test_a_shell_correction_of_a_designed_skill_reaches_the_skill_agent_and_the_store` | FAILS: "Could not interpret correction" |
| E1 | `test_agent_patcher.py`, `test_correction_detector.py` with the new fakes | Their patch/detect cases fail on the base source: the fakes now return the real type |
| E2 | the other files in section 9 | must pass |

17 functions, 19 cases. No clock sleeps and no model calls; two tests boot the standard runtime fixture.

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
| M9 | the `finally:` reset moves into the `try` after the call | T10 |
| M10 | the `retrying_correction` clause is removed from the runtime condition | T13 |
| M11 | `self_mod_manager._last_execution_text = previous_text` becomes `= self._last_execution_text` | T13 |
| M12 | `refusal = (...)` becomes `refusal = None` | T11, T12 |
| M13 | `approve_correction`'s no-callback branch returns None | T11 |
| M14 | `approve_correction`'s `except` sets `approved = True` | T12[raises] |
| M15 | `approve_correction`'s `require_user_approval` early return is deleted | T14 |
| M16 | the two `reply["self_mod"]` lines are deleted | T11 |
| M17 | `self._last_execution_text = previous_text  # nothing ran` is deleted | T11 |
| M18 | the detector gets `last_execution_text=text` | T11 |
| M19 | the renderer's new assignment is deleted | T15 |
| M20 | `skill_validator=skill_validator` is deleted at startup | T16 |
| M21 | `/correct` drops `intent_name=correction.target_intent` | T17 |
| M22 | `/correct`'s condition becomes `retry.get("success")` | T17 |

## 9. Focused check and process facts

**Focused check:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1036_s2_skill_correction_reachable.py tests/test_bf1036_skill_correction_attach.py tests/test_agent_patcher.py tests/test_correction_detector.py tests/test_correction_runtime.py tests/test_bf877_unapproved_design_is_refused.py tests/test_commands_plan.py tests/test_experience_panels.py tests/test_feedback_runtime.py tests/test_self_mod.py tests/test_selfmod_e2e.py tests/test_skill_agent.py tests/test_runtime_skill_routing.py tests/test_ad886_selfmod_tool_registration.py tests/test_ad1337_reflect_route.py tests/test_ad1360_s2b_direct_producer_guard.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1256_store_registry.py -q -n 0`

**How the set was built:**
- Grep over `tests/` for `AgentPatcher|CorrectionDetector|find_designed_record|apply_correction|_last_execution_text|process_with_feedback`.
- Added: the census and the architecture and registry checkers, and the renderer-route tests.
- **Limit:** a booted-runtime test that reaches the correction check without naming these symbols is covered by the broad gate.

**Expected counts:**
- **Registry:** unchanged (no store module).
- **Architecture:** equal before and after. Run `scripts/check_architecture_principles.py` at the base and record it. `SelfModManager` gains 1 method (13 ≤ 15) and `SelfModificationPipeline` 1 (12; triggers stay `[lines]`). No import crosses a layer (`runtime` → `cognitive.self_mod` already exists at `runtime.py:6048`). No connection or task is added.

**The ledger pair:** `scripts/gen_ad_ledger.py` regenerates it after the tracker blocks. No configuration setting.

## 10. Review properties (for the Diff Reviewer)

1. For any record whose `strategy` is `skill`, `AgentPatcher.patch` never calls `CodeValidator.validate`. It calls `SkillValidator.validate(source, record.intent_name)` exactly once, or returns failure when none is wired. Other strategies keep `CodeValidator` and the sandbox.
2. `AgentPatcher.patch` and `CorrectionDetector.detect` read only `LLMResponse.content`. An `LLMResponse.error` gives a failed `PatchResult`.
3. In `process_natural_language`, no `AgentPatcher.patch` call happens for a detected correction unless `approve_correction` returned None. With no pipeline it refuses.
4. `approve_correction` matches `handle_unhandled_intent`'s gate (`self_mod.py:197-240`):
   - not required → None;
   - no callback → `APPROVAL_UNAVAILABLE` and a WARNING;
   - callback raises or declines → `rejected_by_user`.
5. A refusal reply carries `self_mod.status == APPROVAL_UNAVAILABLE` only in the no-callback case. In every refusal, `approval_refusal` and `extract_response_text` return the refusal text, and `_last_execution_text` is restored.
6. While `apply_correction`'s retry runs, `retrying_correction` is True, and False after it on every path. The runtime does not call the detector then.
7. `find_designed_record` never returns a skill record unless `intent_name` equals the record's intent. Agent records match by type, as before.
8. For a skill record, `apply_correction` calls neither `store_agent` nor the Oracle `agent` write. For other strategies both run as before.
9. `/correct` asks no approval. It reports success only when the retry has no `error`, `node_count > 0` and `completed_count == node_count`.
10. Only the files of section 6, this contract, `PROGRESS.md`, `DECISIONS.md` and the ledger pair change.

## 11. What This Does NOT Change

- **#2116 AA1, AA2, AA4, AA5** (injected-only; reach unchanged). AA3's agent store and Oracle `agent` write are removed here.
- **Designed records are not restored at warm boot** (absence A4), so a skill restored after a restart cannot be corrected. Recorded for #2116.
- **Typed plain text in the interactive shell** does not run detection (renderer path); `/correct` is the shell's path.
- **Dependency resolution for a patched skill** (the design runs it, `self_mod.py:533-582`); a patch that imports an uninstalled package fails to compile.
- **`_PATCH_PROMPT`'s agent-class wording** for a skill; **`created_at=time.time()`**; `commands_plan`'s existing reaches into `runtime._agent_patcher` and `runtime._correction_detector`.
- **The design path's approval**, `handle_add_skill` (approved by the Captain's menu choice), warm boot, `_add_skill_to_agents`.

## 12. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2). The ledger pair is regenerated after them. No roadmap row.
- On merge, tick #2116 Y1. Record the AA3 update and the limits of section 11 on #2116. #2010 closes after the live check.

## 13. Acceptance Criteria

1. Section 6 is applied as written; the oracle's files match it byte for byte.
2. The focused check passes. T1-T8 and T10-T17 fail on the base source.
3. M1-M22 are each killed by the tests named in section 8.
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
  - FOUND: `cognitive/self_mod.py` only (13 sites).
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
  - **Console prompt under a spinner.** A process with a console callback and HXI chat could prompt at the console mid-request. `user_self_mod_approval` does not stop the renderer's spinner (`approval_callbacks.py:94-110`). This is the same for designs.
  - **The retry-window guard.** A request arriving during another request's retry is not checked for a correction (D7).
