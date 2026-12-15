# BF-1074: the fan-out logs a lost hard-include set at WARNING, `SessionManager.handle_at` goes, a test comment states its premise, work notices write a member with no callsign by its plain slot id, the queue comment names what it sheds, and three unused imports go (#2143 F2, F5, F10, F11, B2, B3)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15

**Number:** BF-1074 (allocated on #2143 in the wave 3 plan comment, about 03:27Z: BF-1072 = slice A, BF-1073 = slice B, BF-1074 = slice C). `prompts/bf-1074*` matches nothing on this base and `git log --all --oneline --grep=BF-1074` is empty (section 11, A10).

**Base:** `27469815374b` (main `20005080a7e6` plus wave 1 and wave 2). `git diff --stat 20005080a7e6 HEAD` over the nine files of section 6 is empty, so waves 1 and 2 touch none of them and this slice applies to main with or without them. Siblings drafted on the same base: BF-1072 (`ward_room_router.py`, `api_models.py`) and BF-1073 (`callsign_grammar.py`, `ward_room_router.py`, `proactive.py`, `dm_sanity_gate.py`, `dm/reply_pipeline.py`, `knowledge/backlinks.py`). No file is shared. One reading dependency: the new notice tests call `callsign_grammar.find_mentions`, which BF-1073 refactors (F8, `_ordered_names`) without a change of behaviour; rerun the new file once both have merged (section 12, probe 8).

**Status:** ready to build. **Dependencies:** none. **Estimated tests:** one new file, `tests/test_bf1074_fanout_log_level_announce_name_queue_order.py`, 7 functions / 8 cases. `tests/test_bf1057_s2a_captain_entry_points.py` loses 1 function (1 case; it is not parametrized): 16 test functions -> 15. `tests/test_bf1057_s2b_handoff_parsers.py` (17 functions) and `tests/test_ad654d_internal_emitters.py` (39 functions) change a comment and an import only. Function counts are by `grep -c "^(async )?def test_"` (and the indented form for the class-based file); collected case counts are probe 7.

**Design decided** in the Architect's read-only consult of 2026-12-15 03:13Z (#2143, comment 7722303623): design holds; each item reuses a seam that exists. Inside the delegated envelope; nothing needs the Captain.

## 1. Problem

| Item | Where (this tree) | What is wrong |
|---|---|---|
| F2 | `routers/thread_fanout.py:249-250` and `:257-258` | `_assemble_speaker_signals` catches a failed roster read and a failed mention scan with `logger.debug(..., exc_info=True)`. Both lose part of the hard-include set (`mention_callsigns`, read at `:284-287`), so they change who answers the next turn, yet nothing is visible above DEBUG. The neighbours at `:294` and `:302` (department, trust) only weaken a speaker signal; the neighbour at `:282` (identity) also takes that speaker out of the hard-include set, because `mentioned` is read from the identity (`:284-289`), and this item leaves it at DEBUG (follow-up F5, found by review round 1). |
| F5 | `experience/commands/session.py:29-38` | `SessionManager.handle_at` has no caller: the shell calls `handle_at_parsed` (`shell.py:240`, `:254`). Its only exercise is `tests/test_bf1057_s2a_captain_entry_points.py:409-417`. |
| F10 | `tests/test_bf1057_s2b_handoff_parsers.py:312-316` | The comment says that in a room of 2-4 the next round has no one left for a hand-off. That holds only when every member answered round 0: declines are dropped from a round's replies (`thread_fanout.py:1070`), the next round excludes only that round's speakers (`:1742`, `:1791`), so a member who declined stays eligible. |
| F11 | `agent_work_runner.py:524`, `:564`, `:780` | Each writes `f"@{...}"` around `callsign_of(slot)`, and the runner's `callsign_of` (`startup/finalize.py:3851-3854`) returns the slot id for a member with no callsign. `@operations_officer-0` is read by the word fallback as `operations_officer` (`callsign_grammar.py:20`, `\w` stops at the hyphen), a name no callsign holds, so the notice shows a broken mention and names nobody. |
| B2 | `cognitive/queue.py:134` | The comment says "Shed the lowest-priority, oldest item"; `:139-145` takes `max` over `(priority order, enqueued_at)`, which is the NEWEST of the lowest priority (and on equal `enqueued_at`, `max` returns the first index, the earlier insertion). |
| B3 | `ward_room/service.py:15`, `ward_room/threads.py:11`, `tests/test_ad654d_internal_emitters.py:16` | `EventType`, `Awaitable` and `re` are imported and never used (each file greps to the import line only; no re-export, section 11 A4). |

**What the Captain sees today:** nothing from F2 (DEBUG); for F11, a notice with `@operations_officer-0` only if a member has no callsign, which the default crew never has.

## 2. Solution

- **F2:** `:250` and `:258` become `logger.warning(...)` with the same text and `exc_info=True`, each with a one-line comment giving the reason. `:282`, `:294`, `:302` stay at DEBUG.
- **F5:** delete `handle_at` (11 lines with its trailing blank) and its test, and the test file's then-unused `SessionManager` import.
- **F10:** the comment gains its premise and points to #2143 F1.
- **F11:** a new module-level function `member_mention(slot_id, callsign) -> str` in `agent_work_runner.py` returns `f"@{callsign}"` when `callsign != slot_id`, else the plain slot id. The three sites call it. A module function, not a method: `AgentWorkRunner` holds 15 direct methods, the architecture check's limit (section 9).
- **B2:** the comment states the order the code has, including the tie, and the reason the policy is kept; a new test pins the order and the refusal of an equal-priority arrival (`:151`).
- **B3:** delete the three imports.

**Heavier designs rejected (one line each):** changing `callsign_of` in finalize to return `""` for a member with no callsign (it also names requesters and executors in plain text at `:525`, `:643`, `:667`, `:781`, where the slot id is the right fallback, and the tests' stand-ins mirror it); teaching the matcher to read slot ids (a slot id is not a callsign; the defect is the writer's); a runner method `_mention` (16 methods would trip `srp-size`); a sequence counter in `QueueItem` so ties are ordered by arrival (the tie is real but harmless; follow-up F1); raising all five fan-out lines (the department and trust lines would cost a line per member per round for a weaker signal only; the identity line is follow-up F5).

## 3. Decisions

- D1 (F2): WARNING for the two lines that lose the hard-include set itself (the roster read, the mention scan); DEBUG for the three lookups of a speaker's own data: department and trust only weaken a signal, and identity also takes that speaker out of the hard-include set (follow-up F5). Cost: one WARNING per failed operation, at most two per round, and only when a read raises; reached only by an injected failure (no production path is known to raise it: the vessel's `callsign_registry` is a `CallsignRegistry`, which has `all_callsigns`).
- D2 (F5): delete, do not wire. Coverage lost: only the deleted function's own parse and its own "Usage" line (`session.py:35-37`). The same parse is covered in the shell's two branches by `test_the_shell_enters_and_switches_sessions_by_multi_word_names` (`s2a:394-406`). `handle_at_parsed`'s identical "Usage" line (`session.py:44-46`) has no test today and keeps none (follow-up F3).
- D3 (F11): the helper writes `@name` only when `callsign != slot_id`; the decline's `told` reply (`:526-529`) and the plain-text names (`:525` actor, `:781` requester) are not mentions and stay.
- D4 (B2): keep the policy, correct the comment. Among equals the work that came first keeps its place: an equal-priority arrival is refused (`:151`), and a higher-priority arrival displaces the newest of the lowest priority.
- No shared contract changes: no API shape, persisted schema, event type or payload shape, or config field. The `ward_room_post_created` payload keeps its shape; for a notice that names a member with no callsign, its `mentions` list no longer carries the stray word (`operations_officer`), which no consumer could match (section 4, F11 readers). `member_mention` is a new public name, imported only by the new test.

## 4. Consumers (by enumeration; section 11 shows the commands)

**F2, `_assemble_speaker_signals` and its two log lines.** Log text pinned by no test, config or doc (A2). Direct callers in tests (each runs at DEBUG or WARNING; none asserts the absence of a WARNING record from this logger): `tests/test_ad915_turn_taking_facilitator.py:334,359,376,386`, `tests/test_ad933_group_chat_escalation.py:594,1353` (its only `caplog` filter, `:1156-1160`, keeps `"AD-933: escalation subset failed"`), `tests/test_ad951_next_speaker_selection.py:171,182,192`, `tests/test_ad958_conversation_trust.py:314,424,436`, `tests/test_bf1057_s2b_handoff_parsers.py:381` (its `test_a_failed_roster_read_keeps_reading_word_mentions`, `:406-409`, drives the `:250` path and asserts the mention result only: stays green). Source scans of `thread_fanout.py` that do not read log calls: `tests/test_ad1378_s0_turn_provenance.py:341` (AST: `_fan_one_round` callers), `tests/test_ad1248_slice_b.py:261-267` (a registry by function name), `tests/test_ad1346_admission_service.py:648,661,681` and `tests/test_bf791_bf792_bypass_egress.py:348` (file lists), `tests/test_ad933_group_chat_escalation.py:313,744,829` (module/file pairs). No test pins a line number of `thread_fanout.py` other than a docstring at `tests/test_bf868_erasure_declared_fields.py:279` (`:827`, text only).

**F5, `handle_at`.** Every occurrence of `handle_at\b` in `*.py`: `session.py:29` (definition) and `tests/test_bf1057_s2a_captain_entry_points.py:410,414` (the test deleted). No dynamic dispatch reaches it: the `getattr(..."handle_` and `f"handle_` hits (A1) build `handle_<intent>` names for agents and skills, never on `SessionManager`. Other readers of `session.py` that stay green because they do not read `handle_at`: `tests/test_ad636_llm_priority_scheduling.py:381-390` (text scan for `ttl_seconds=60.0`, in `handle_message`), `tests/test_ad1156_plan_mode_scope.py:1222` (a count of `open_plan_mode_session_gate` calls), `tests/test_ad1156_plan_mode_learning.py:952` and `tests/test_ad1378_s0_turn_provenance.py:213` (`handle_message` in a census of setters). `handle_at_parsed` callers that stay: `shell.py:240,254`, `tests/test_session_manager.py:52,66,80`, `tests/test_bf138_sovereign_id_completion.py:349,384`, `tests/test_ad1378_s0_entry_points.py:268`. `SessionManager` is used in the s2a file only at `:41` and `:413`, so P-S2A-1 deletes the import; `tests/test_bf1057_s2b_handoff_parsers.py:31-36`, the file's only importer, imports `_CREW`, `_EMPTY`, `_NAMED_FIRST`, `_registry` only. Docs: `PROGRESS.md:106` and `decisions-era-4-evolution.md:554` name `handle_at` in historical entries (left as history).

**F10.** Comment only; no consumer.

**F11, every place that writes a member into an @ mention or an announcement** (enumerated by `@\{|@%s|"@"\s*\+|\+\s*"@"` over `src/probos`, A6):

| Site | What it writes | This slice |
|---|---|---|
| `agent_work_runner.py:524` (decline), `:564` (outcome), `:780` (activation) | `@` + `callsign_of(slot)`, slot id fallback | **covered** by `member_mention` |
| `cognitive_agent.py:3234,3246,3256` | `@{cs}` from `callsign_registry.all_callsigns()` | stays: always a callsign |
| `counselor.py:1426,2366,2412,2622,2648` | `@{callsign}` of the counselled agent | stays: normally a callsign that the caller looked up, but `counselor.py:1223` accepts the slot-id fallback, which reaches the body at `:2412` (found by review round 1: an opening `@operations_officer-0, ...` with `mentions=['operations_officer']`, reached when the caller omits `callsign`, which the current proactive producer supplies); not this item (follow-up F6) |
| `capability_request_notifier.py:130`, `proactive.py:5103`, `task_completion_notifier.py:140`, `proactive.py:5152` | thread titles with `@{callsign or id}` or `@{callsign}` | stays: titles are not read for mentions (`threads.py:543` reads the body); recorded as follow-up F2 |
| `proactive.py:3846`, `ward_room_router.py:949` | "Your move, @{_next}" in a game post | stays: not this item |
| `routers/chat.py:419,502`, `channels/base.py:456`, `session.py:51`, `commands_clearance.py:73`, `cognitive_agent.py:2963,4266,4268` | the Captain's own text, a help line, an error echo, prompt text | stays: no slot-id fallback in a routed body |

Readers of the notice body: `ward_room/threads.py:543` and `ward_room/messages.py:278` extract mentions; `messages.py:294-298`, `ward_room_router.py:633-638`, `:979-986`, `:1067-1071` pass each to `CallsignRegistry.resolve`, which looks up callsigns only (`crew_profile.py:756-758`). At the base `operations_officer` is looked up and matches nothing; at the head it is not extracted. Routing of the thread is the same in both (`max_responders=len(fresh)` at `:793` is unchanged).

Tests that construct `AgentWorkRunner` (`callsign_of=` with a slot-id fallback): `tests/test_ad1347_s3_execution.py:219-222` and `tests/test_bf947_multi_call_agent_work.py:86-91`, both `lambda slot: CALLSIGNS.get(slot, slot)`. Their `@` assertions (`s3:347-348,362,414,475,491,527`) name only members of `CALLSIGNS` (`s3:80-83`), whose callsigns differ from their slot ids, so they stay green (focused command confirms). `tests/test_ad1347_s3_wiring.py:38-51` builds the runner through finalize (unchanged). `tests/test_ad1337_render_seam.py:651` registers `AgentWorkRunner.claim`'s `check_and_invoke` (unchanged). Stand-in copies of the activation body: `tests/test_bf1057_registry_aware_mentions.py:40-43` and `tests/test_bf1056_thread_creation_responder_cap.py:32-35` name only callsigned members; they stay correct and need no edit. Other importers of the module (`tests/test_ad1356_*`, `tests/test_issue1419_failed_start_rollback.py:1183`) read names this slice does not touch.

**B2.** `tests/test_ad654b_cognitive_queue.py:117-154` (overflow tests: `test_overflow_critical_sheds_low` asserts only that a CRITICAL is kept; neither pins which LOW goes, nor an equal-priority refusal). Nothing else pins the shed order or the comment (A3).

**B3.** No importer of `EventType` from `probos.ward_room.service`, of `Awaitable` from `probos.ward_room.threads`, or of `re` from the test module, and no `patch("...service.EventType")` (A4). `tests/test_ad615_wardroom_db_hardening.py:58-84` reads `service.py` text for relative order of PRAGMAs (no absolute line); `tests/test_ad1346_admission_store_writes.py:168` reads `service.py` by AST for store names (no import rows).

## 5. Tests

New file `tests/test_bf1074_fanout_log_level_announce_name_queue_order.py`:

| Id | Test (cases) | Premise (checked by reading) | Base -> head |
|---|---|---|---|
| WRN-1 | `test_a_failed_roster_read_logs_a_warning` (1) | `_CountingCallsigns(fail=True)` raises from `all_callsigns` (`s2b:368-372`); body has `@`, so `:248` runs and `:249-250` catches; `@Tucker` is still read by the word fallback (`s2b:406-409` shows the same result) | red `assert 10 == 30` (the record exists at DEBUG; `caplog` is set to DEBUG for this logger) -> green |
| WRN-2 | `test_a_failed_mention_parse_logs_a_warning_and_keeps_the_leading_names` (1) | `find_mentions` is looked up in the module namespace (`thread_fanout.py:56`, called `:255`), so `monkeypatch.setattr(thread_fanout, "find_mentions", ...)` reaches it; the leading run is read first and lower-cased (`:253-254`, `crew_profile.py:960`), so `tucker1` stays mentioned | red `assert 10 == 30` -> green |
| HLP-1 | `test_member_mention_writes_a_callsign_with_an_at_and_a_slot_id_plain` (2) | none beyond the helper | red `ImportError: cannot import name 'member_mention'` (local import inside the test, so the rest of the file still collects) -> green |
| ANN-1 | `test_the_activation_notice_writes_a_member_without_a_callsign_by_slot_id` (1) | `_announce` walks `eligible_members` (sync, `agent_work.py:412`), skips the requester (`:772`), claims each (`:774`), reads `reason` from provenance (`:778`), posts with `create_thread(..., max_responders=len(fresh))` (`:791-794`); `read_agent_work` accepts the provenance (`agent_work.py:215-228`: version 1, kind in `KINDS`, identifiers, depth 1, department) | red `'@Forge @operations_officer-0' == '@Forge operations_officer-0'` -> green |
| DEC-1 | `test_a_decline_notice_writes_a_recipient_without_a_callsign_by_slot_id` (1) | `decline` gates on member, item, record, `KIND_REQUEST`, `status == "open"`, department (`:513-517`); `claim_work_notice` 4 positional args (`:518`); `notice_recipients` awaited (`:522`); `_post` posts in the origin thread (`:803-809`, `_origin_thread` `:217-223`); `short = work_item_id[:8]` | red on the body equality (the return-value assertion before it holds at base too: `told` uses plain names) -> green |
| OUT-1 | `test_an_outcome_notice_writes_a_recipient_without_a_callsign_by_slot_id` (1) | `deliver_due_notices` groups `terminal_notices_due()` (`:553-554`), claims each (`:561`), `_denial_reason` returns `""` (no `capability_request_id`, `assigned_to` None, `:344-354`), `outcome_text(..., "failed")` gives `"{mentions} Agent work {id[:8]} (\"title\") failed before it produced a result."` (`:254`, `:276-277`) | red on the body equality -> green |
| SHD-1 | `test_a_full_queue_sheds_the_newest_item_of_the_lowest_priority` (1) | `enqueued_at` defaults to `time.monotonic()` (`queue.py:46`); the test sets it by hand (two reads can be equal, and a tie goes to the first index); `enqueue` with `js_msg=None` needs no loop (`:126-129`); `_dequeue` orders by priority then `enqueued_at` (`:212-224`) | green -> green (characterization: the consult kept the policy) |

**Red-first count** (the new file on the base `src`): 8 cases, 7 red (WRN-1, WRN-2, HLP-1 x2, ANN-1, DEC-1, OUT-1), 1 green (SHD-1). Edited existing tests: none gains or changes an assertion (s2a loses one test; s2b and ad654d change a comment and an import), so their red-first count is 0.

**Proves:** the two fan-out degradations are WARNING with the exception, and the hard-include read carries on; each of the three notice writers names a member with no callsign by its plain slot id while a named member keeps `@callsign`, and the Ward Room's own mention reader then finds only real callsigns in the body (the seam between writer and reader); the queue sheds the newest of the lowest priority and refuses an equal-priority arrival. **Does not prove:** that the identity, department and trust lines stay at DEBUG (unchanged lines; no test pins them); the notice on a live vessel (no member lacks a callsign there); routing of the notice thread (unchanged, section 4); the tie order of the queue (follow-up F1).

## 6. Implementation

Every SEARCH below occurs exactly once in its file on base `27469815374b`.

### Section 1: `src/probos/routers/thread_fanout.py`

**P-FAN-1** (`:247-250`, the roster read)

SEARCH:
```python
        try:
            known_callsigns = tuple(runtime.callsign_registry.all_callsigns().values())
        except Exception:
            logger.debug("BF-1057: callsign vocabulary unavailable; reading @word mentions", exc_info=True)
```

REPLACE:
```python
        try:
            known_callsigns = tuple(runtime.callsign_registry.all_callsigns().values())
        except Exception:
            # BF-1074 (#2143 F2): WARNING, because without the vocabulary a multi-word name is not hard-included.
            logger.warning("BF-1057: callsign vocabulary unavailable; reading @word mentions", exc_info=True)
```

**P-FAN-2** (`:257-258`, the mention scan)

SEARCH:
```python
    except Exception:
        logger.debug("AD-915: mention parse failed", exc_info=True)
```

REPLACE:
```python
    except Exception:
        # BF-1074 (#2143 F2): WARNING, because the names this scan reads drop out of the hard-include set.
        logger.warning("AD-915: mention parse failed", exc_info=True)
```

### Section 2: `src/probos/experience/commands/session.py`

**P-SES-1** (`:29-40`, delete `handle_at`)

SEARCH:
```python
    async def handle_at(self, line: str, runtime: ProbOSRuntime, console: Console) -> None:
        """Parse @callsign and enter 1:1 session mode."""
        from probos.crew_profile import extract_callsign_mention
        # BF-1057 (#2142) slice 2a (D4-D5): the callsigns of the registry handle_at_parsed looks the name up in
        known_callsigns = runtime.callsign_registry.all_callsigns().values() if "@" in line else ()
        mention = extract_callsign_mention(line, known_callsigns=known_callsigns)
        if not mention:
            console.print("[red]Usage: @callsign [message][/red]")
            return
        await self.handle_at_parsed(mention[0], mention[1], runtime, console)

    async def handle_at_parsed(
```

REPLACE:
```python
    async def handle_at_parsed(
```

### Section 3: `tests/test_bf1057_s2a_captain_entry_points.py`

**P-S2A-1** (`:40-42`, the import only the deleted test used)

SEARCH:
```python
)
from probos.experience.commands.session import SessionManager
from probos.identity import AgentIdentityRegistry
```

REPLACE:
```python
)
from probos.identity import AgentIdentityRegistry
```

**P-S2A-2** (`:406-417`, delete the test of `handle_at`)

SEARCH:
```python
    assert "Unknown crew member" not in out.getvalue()


async def test_handle_at_reads_a_multi_word_name() -> None:
    """SessionManager.handle_at reads the registry's callsigns (it has no caller today; A1)."""
    _shell, runtime = _make_shell()
    out = StringIO()
    session = SessionManager()
    await session.handle_at("@Number One", runtime, Console(file=out, width=200))
    assert session.callsign == "Number One"
    assert "1:1 with Number One" in out.getvalue()
    assert "Unknown crew member" not in out.getvalue()
```

REPLACE:
```python
    assert "Unknown crew member" not in out.getvalue()
```

`StringIO`, `Console` and `_make_shell` stay used (`:396-399`).

### Section 4: `tests/test_bf1057_s2b_handoff_parsers.py`

**P-S2B-1** (`:312-316`, the comment above `_GATED_ROOM`)

SEARCH:
```python
# gated by max_speakers_per_turn: 1 (AD-956). A room of 2-4 is advisory there: every member may answer in
# round 0, and the next round, which excludes the last round's speakers, has no one left for a hand-off.
# That is pre-existing and not pinned here (contract section 15, F4).
```

REPLACE:
```python
# gated by max_speakers_per_turn: 1 (AD-956). A room of 2-4 is advisory there: every member may answer in
# round 0, and when every member answered round 0, the next round, which excludes the last round's speakers,
# has no one left for a hand-off; a member who declined stays eligible (#2143 F1).
# That is pre-existing and not pinned here (contract section 15, F4).
```

### Section 5: `src/probos/agent_work_runner.py`

**P-RUN-1** (`:368-373`, the helper after `ttl_words`)

SEARCH:
```python
    for unit, size in (("h", 3_600), ("min", 60)):
        if seconds >= size and seconds % size == 0:
            return f"{seconds // size} {unit}"
    return f"{seconds} s"
```

REPLACE:
```python
    for unit, size in (("h", 3_600), ("min", 60)):
        if seconds >= size and seconds % size == 0:
            return f"{seconds // size} {unit}"
    return f"{seconds} s"


def member_mention(slot_id: str, callsign: str) -> str:
    """How a notice names a member: ``@<callsign>``, or the plain slot id when ``callsign`` is the slot id, which is
    what ``callsign_of`` gives for a member with no callsign. A slot id is not a callsign and its hyphen would end the
    mention, so it carries no ``@`` (#2143 F11)."""
    return f"@{callsign}" if callsign != slot_id else slot_id
```

**P-RUN-2** (`:523-525`, the decline notice)

SEARCH:
```python
        names = [self._callsign_of(slot) for slot in recipients]
        mentions = " ".join(f"@{name}" for name in names)
```

REPLACE:
```python
        names = [self._callsign_of(slot) for slot in recipients]
        mentions = " ".join(member_mention(slot, name) for slot, name in zip(recipients, names))
```

**P-RUN-3** (`:564`, the outcome notice)

SEARCH:
```python
                mentions = " ".join(f"@{self._callsign_of(recipient)}" for recipient in claimed)
```

REPLACE:
```python
                mentions = " ".join(member_mention(recipient, self._callsign_of(recipient)) for recipient in claimed)
```

**P-RUN-4** (`:780`, the activation notice)

SEARCH:
```python
            " ".join(f"@{self._callsign_of(slot)}" for slot in fresh)
```

REPLACE:
```python
            " ".join(member_mention(slot, self._callsign_of(slot)) for slot in fresh)
```

### Section 6: `src/probos/cognitive/queue.py`

**P-QUE-1** (`:133-135`)

SEARCH:
```python
        if len(self._queue) >= self._max_size:
            # Shed the lowest-priority, oldest item
            if not self._queue:
```

REPLACE:
```python
        if len(self._queue) >= self._max_size:
            # Shed the newest item of the lowest priority (the largest enqueued_at; on a tie, the first in the
            # queue). An arrival of equal or lower priority is refused below, so older work keeps its place.
            if not self._queue:
```

### Section 7: `src/probos/ward_room/service.py`

**P-IMP-1** (`:14-16`)

SEARCH:
```python
from probos.config import format_trust
from probos.events import EventType
from probos.protocols import ConnectionFactory, DatabaseConnection, EventEmitterMixin
```

REPLACE:
```python
from probos.config import format_trust
from probos.protocols import ConnectionFactory, DatabaseConnection, EventEmitterMixin
```

### Section 8: `src/probos/ward_room/threads.py`

**P-IMP-2** (`:11`)

SEARCH:
```python
from typing import Any, Callable, Awaitable
```

REPLACE:
```python
from typing import Any, Callable
```

### Section 9: `tests/test_ad654d_internal_emitters.py`

**P-IMP-3** (`:14-17`)

SEARCH:
```python
import inspect
import logging
import re
import uuid
```

REPLACE:
```python
import inspect
import logging
import uuid
```

### Section 10: `tests/test_bf1074_fanout_log_level_announce_name_queue_order.py` (new file, full)

```python
"""BF-1074 (#2143 slice C): the fan-out's lost-vocabulary and failed-scan lines log at WARNING; a work notice writes a
member with no callsign by its plain slot id; a full cognitive queue sheds the newest item of the lowest priority.

Contract: prompts/bf-1074-fanout-log-level-dead-handler-announce-name-queue-comment-imports.md (section 5). The fan-out
cases run _assemble_speaker_signals over slice 2b's room (tests/test_bf1057_s2b_handoff_parsers.py) with the real
registry over the default crew. The notice cases drive a real AgentWorkRunner over stand-in services that record what
it posts; the item's provenance is read by the real read_agent_work, and the posted body is read back by the Ward
Room's own mention reader. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.agent_work import AgentWorkNotice, read_agent_work
from probos.agent_work_runner import AgentWorkRunner
from probos.callsign_grammar import find_mentions
from probos.cognitive.queue import AgentCognitiveQueue
from probos.routers import thread_fanout
from probos.types import Priority
from probos.workforce import AGENT_WORK_METADATA_KEY
from tests.test_bf1057_s2b_handoff_parsers import _CountingCallsigns, _mentioned

_FANOUT_LOGGER = thread_fanout.__name__
_CALLSIGNS = {"forge-1": "Forge", "pulaski-1": "Pulaski"}
_KNOWN = tuple(_CALLSIGNS.values())
_BARE = "operations_officer-0"  # a member with no callsign: callsign_of gives its slot id back, as finalize's does
_ITEM_ID = "wi-00001-abc"


def _records(caplog: Any, start: str) -> list[logging.LogRecord]:
    """The records of the fan-out's logger whose message starts with ``start`` (``caplog`` is pytest's log capture)."""
    return [r for r in caplog.records if r.name == _FANOUT_LOGGER and r.getMessage().startswith(start)]


def test_a_failed_roster_read_logs_a_warning(caplog: Any) -> None:
    """F2 (thread_fanout.py:250): a raising roster read loses multi-word names from the hard-include set, a visible
    degradation: one WARNING with the exception, and @Tucker is still read."""
    caplog.set_level(logging.DEBUG, logger=_FANOUT_LOGGER)
    assert _mentioned(_CountingCallsigns(fail=True), "@Tucker hi", ["bones1", "tucker1"]) == {
        "bones1": False, "tucker1": True,
    }
    [record] = _records(caplog, "BF-1057: callsign vocabulary unavailable")
    assert record.levelno == logging.WARNING
    assert record.exc_info is not None and record.exc_info[0] is RuntimeError


def test_a_failed_mention_parse_logs_a_warning_and_keeps_the_leading_names(
    caplog: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F2 (thread_fanout.py:258): a raising mention scan drops its names from the hard-include set: one WARNING with
    the exception. The leading run is read before the scan, so @Tucker stays hard-included."""

    def _raise(*_args: Any, **_kwargs: Any) -> list[str]:
        raise ValueError("scan failed")

    monkeypatch.setattr(thread_fanout, "find_mentions", _raise)
    caplog.set_level(logging.DEBUG, logger=_FANOUT_LOGGER)
    assert _mentioned(_CountingCallsigns(), "@Tucker hi", ["bones1", "tucker1"]) == {"bones1": False, "tucker1": True}
    [record] = _records(caplog, "AD-915: mention parse failed")
    assert record.levelno == logging.WARNING
    assert record.exc_info is not None and record.exc_info[0] is ValueError


@pytest.mark.parametrize(("slot_id", "callsign", "expected"), [
    ("forge-1", "Forge", "@Forge"),
    (_BARE, _BARE, _BARE),
])
def test_member_mention_writes_a_callsign_with_an_at_and_a_slot_id_plain(
    slot_id: str, callsign: str, expected: str,
) -> None:
    """F11: ``@callsign`` for a named member; the plain slot id when callsign_of gave the slot id back."""
    from probos.agent_work_runner import member_mention  # imported here so the other cases collect without it

    assert member_mention(slot_id, callsign) == expected


def _item() -> SimpleNamespace:
    """An open department request asked in Ward Room thread th-1, in the shape read_agent_work accepts."""
    provenance = {
        "version": 1, "kind": "request", "requester": "pulaski-1", "depth": 1, "department": "engineering",
        "tool_id": "event_log_query", "reason": "audit", "origin": {"channel": "ward_room", "thread_id": "th-1"},
    }
    return SimpleNamespace(
        id=_ITEM_ID, status="open", title="Coolant log", assigned_to=None,
        metadata={AGENT_WORK_METADATA_KEY: provenance},
    )


class _WardRoom:
    """Records what the runner posts; the department channel always exists."""

    def __init__(self) -> None:
        self.posts: list[dict[str, Any]] = []
        self.threads: list[dict[str, Any]] = []

    async def create_post(self, **kwargs: Any) -> None:
        self.posts.append(kwargs)

    async def get_channel_by_department(self, department: str) -> SimpleNamespace:
        return SimpleNamespace(id=f"ch-{department}")

    async def create_thread(self, **kwargs: Any) -> None:
        self.threads.append(kwargs)


def _runner(
    item: SimpleNamespace, *, recipients: tuple[str, ...] = (), notices: tuple[AgentWorkNotice, ...] = (),
) -> tuple[AgentWorkRunner, _WardRoom]:
    members = tuple(SimpleNamespace(slot_id=slot, department="engineering") for slot in ("forge-1", _BARE, "pulaski-1"))
    service = SimpleNamespace(
        eligible_members=lambda tool_id: members,
        crew_member=lambda key: next((m for m in members if m.slot_id == key), None),
        notice_recipients=AsyncMock(return_value=recipients),
        terminal_notices_due=AsyncMock(return_value=notices),
        claim_notice=AsyncMock(return_value=True),
    )
    store = SimpleNamespace(get_work_item=AsyncMock(return_value=item), claim_work_notice=AsyncMock(return_value=True))
    ward_room = _WardRoom()
    runner = AgentWorkRunner(
        service=service, store=store, ward_room=ward_room, tools=object(), requests=object(), parking=object(),
        executor=object(), runtime=None, agents=object(), callsign_of=lambda slot: _CALLSIGNS.get(slot, slot),
    )
    return runner, ward_room


async def test_the_activation_notice_writes_a_member_without_a_callsign_by_slot_id() -> None:
    """F11 (_announce): the named member keeps @Forge, the member with no callsign is written plain, the requester is
    not told its own request; the Ward Room's mention reader then finds only the real callsign."""
    item = _item()
    runner, ward_room = _runner(item)
    assert await runner._announce(item, read_agent_work(item)) == 2
    [thread] = ward_room.threads
    assert thread["body"].split(" Pulaski asks ")[0] == f"@Forge {_BARE}"
    assert find_mentions(thread["body"], _KNOWN) == ["Forge"]
    assert thread["max_responders"] == 2


async def test_a_decline_notice_writes_a_recipient_without_a_callsign_by_slot_id() -> None:
    """F11 (decline): the requester keeps @Pulaski and a watcher with no callsign is written plain, in the thread
    the work was asked in; the reply to the decliner names both as before."""
    item = _item()
    runner, ward_room = _runner(item, recipients=("pulaski-1", _BARE))
    assert await runner.decline("forge-1", _ITEM_ID, "on the warp core") == (
        "declined", f"you declined work item wi-00001; Pulaski, {_BARE} were told",
    )
    [post] = ward_room.posts
    assert post["thread_id"] == "th-1"
    assert post["body"] == f'@Pulaski {_BARE} Forge declined work item wi-00001 ("Coolant log"): on the warp core'
    assert find_mentions(post["body"], _KNOWN) == ["Pulaski"]


async def test_an_outcome_notice_writes_a_recipient_without_a_callsign_by_slot_id() -> None:
    """F11 (deliver_due_notices): one post names every recipient told; the one with no callsign is written plain."""
    item = _item()
    notices = tuple(AgentWorkNotice(_ITEM_ID, recipient, "failed") for recipient in ("pulaski-1", _BARE))
    runner, ward_room = _runner(item, notices=notices)
    assert await runner.deliver_due_notices() == 2
    [post] = ward_room.posts
    assert post["body"] == f'@Pulaski {_BARE} Agent work wi-00001 ("Coolant log") failed before it produced a result.'
    assert find_mentions(post["body"], _KNOWN) == ["Pulaski"]


def test_a_full_queue_sheds_the_newest_item_of_the_lowest_priority() -> None:
    """B2 (queue.py:133-169): of the lowest-priority items the one with the largest enqueued_at goes, and an arrival
    of equal priority is refused (:151), so the older LOW item keeps its place. enqueued_at is set by hand: two
    back-to-back time.monotonic() reads can be equal, and on a tie the first in the queue goes instead."""
    queue = AgentCognitiveQueue(agent_id="queue-agent-1", handler=AsyncMock(), max_size=3)
    for name, priority in (("low-old", Priority.LOW), ("normal", Priority.NORMAL), ("low-new", Priority.LOW)):
        assert queue.enqueue(SimpleNamespace(intent=name), priority) is True
    for stamp, queued in enumerate(queue._queue, start=1):
        queued.enqueued_at = float(stamp)
    assert queue.enqueue(SimpleNamespace(intent="critical"), Priority.CRITICAL) is True
    assert queue.enqueue(SimpleNamespace(intent="low-late"), Priority.LOW) is False
    drained: list[str] = []
    while (item := queue._dequeue()) is not None:
        drained.append(item.intent.intent)
    assert drained == ["critical", "normal", "low-old"]
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-RUN-1: `if callsign != slot_id` -> `if True` (always `@`) | HLP-1 case 2 (`'@operations_officer-0' == 'operations_officer-0'`); ANN-1, DEC-1, OUT-1 (the base strings) |
| M2 | P-RUN-1: `f"@{callsign}"` -> `callsign` (no `@` for a named member) | HLP-1 case 1; ANN-1 (`'Forge operations_officer-0' == '@Forge ...'`, then `[] == ['Forge']`); DEC-1; OUT-1 |
| M3 | P-RUN-4 reverted to `f"@{self._callsign_of(slot)}"` | ANN-1 only |
| M4 | P-RUN-2 reverted to `f"@{name}" for name in names` | DEC-1 only |
| M5 | P-RUN-3 reverted to `f"@{self._callsign_of(recipient)}"` | OUT-1 only |
| M6 | P-RUN-2: `zip(recipients, names)` -> `zip(names, names)` (every name looks like a slot id) | DEC-1 (`'Pulaski operations_officer-0 ...'` lacks the `@`) |
| M7 | P-FAN-1: `logger.warning` -> `logger.debug` | WRN-1 (`10 == 30`) |
| M8 | P-FAN-1: drop `exc_info=True` | WRN-1 (`record.exc_info is not None`) |
| M9 | P-FAN-2: `logger.warning` -> `logger.debug` | WRN-2 (`10 == 30`) |
| M10 | `queue.py:143`: `self._queue[i].enqueued_at` -> `-self._queue[i].enqueued_at` (shed the oldest) | SHD-1 (`[..., 'low-new'] == [..., 'low-old']`) |
| M11 | `queue.py:151`: `>=` -> `>` (an equal-priority arrival displaces queued work) | SHD-1 (`True is False` on the `low-late` arrival); no existing test kills it (`test_overflow_low_rejected_not_shed_critical` refuses a lower priority) |

**Equivalent:** none known. **Totals:** 11 to kill; killers are predictions from the code read. One campaign of record on the overlay of section 6 against base `27469815374b`, with the sha256 of `agent_work_runner.py`, `thread_fanout.py`, `queue.py` and the new test file; rerun M1-M6 if `agent_work_runner.py` differs, M7-M9 if `thread_fanout.py` differs, M10-M11 if `queue.py` differs. A Builder whose files match does not repeat it. Test set: the new file.

## 8. What This Does NOT Change

- `startup/finalize.py` (`callsign_of` keeps its slot-id fallback), the plain-text names at `agent_work_runner.py:525`, `:526-529`, `:643`, `:667`, `:781`, `max_responders`, the router, the matcher (`callsign_grammar.py`), `CallsignRegistry`.
- `thread_fanout.py:282`, `:294`, `:302` (DEBUG), every other line of `_assemble_speaker_signals`, and the facilitation logic.
- `SessionManager.handle_at_parsed`, `handle_message`, `exit_session`; the shell.
- The queue's policy, `_dequeue`, `_SHED_LOG_LEVEL`, `QueueItem`; the constructor docstring at `queue.py:96` ("Overflow sheds lowest-priority item", true as far as it goes).
- No event type, schema, config field, API shape or store is added; no `src` import is added.

## 9. Acceptance Criteria

1. Section 6 applies to base `27469815374b`: every SEARCH once. After the build `git status` shows only the ten files of section 6 (plus this prompt and the trackers in their own commits).
2. Red-first (the new file on the base `src`): 8 cases, 7 red as section 5 says, 1 green (SHD-1).
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M11 (section 7).
5. `uvx ruff check` and `uvx pyflakes` on the ten files: clean, and pyflakes no longer reports the three B3 names.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. Spans by the script's rule (`check_architecture_principles.py:558-569`: `end_lineno - lineno + 1`, direct `FunctionDef`/`AsyncFunctionDef` children; limits 500 / 15 at `:187-188`, a finding only above them), measured from line numbers: `AgentWorkRunner` `agent_work_runner.py:407-827` = 421 lines / 15 methods at the base -> 421 / 15 at the head (moved down 7 lines by P-RUN-1; P-RUN-2..4 replace lines one for one); `AgentCognitiveQueue` `queue.py:77-373` = 297 / 8 -> 298 / 8; `SessionManager` `session.py:15-216` = 202 / 6 -> 191 / 5. `WardRoomService` (`service.py:47`) and `ThreadManager` (`threads.py:142`) gain or lose no line inside their bodies. None of the five is in `docs/development/architecture-baseline.yaml`. `AgentWorkRunner` stays exactly at 15 methods: any later method there trips the check.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command:**

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1074_fanout_log_level_announce_name_queue_order.py tests/test_bf1057_s2a_captain_entry_points.py tests/test_bf1057_s2b_handoff_parsers.py tests/test_ad654b_cognitive_queue.py tests/test_ad654d_internal_emitters.py tests/test_ad1347_s3_execution.py tests/test_bf947_multi_call_agent_work.py tests/test_ad1347_s3_wiring.py tests/test_ad1337_render_seam.py tests/test_bf1056_thread_creation_responder_cap.py tests/test_bf1057_registry_aware_mentions.py tests/test_session_manager.py tests/test_session_mode.py tests/test_bf138_sovereign_id_completion.py tests/test_ad1378_s0_entry_points.py tests/test_ad636_llm_priority_scheduling.py tests/test_ad1378_s0_turn_provenance.py tests/test_ad915_turn_taking_facilitator.py tests/test_ad951_next_speaker_selection.py tests/test_ad958_conversation_trust.py tests/test_ad933_group_chat_escalation.py tests/test_ad615_wardroom_db_hardening.py tests/test_ad1346_admission_store_writes.py -q -n 0
```

Expected: the new file 8 passed; the s2a file one case fewer than at the base; every other file's base count unchanged and green.

## 10. Verified Against Codebase (2026-12-15, `27469815374b`)

Grep tool (shown as `grep -n`), Read tool and Bash (`git`, `wc`):

```
git rev-parse HEAD                                  27469815374bbe059c36ec9166709e3537b17f7b
git diff --stat 20005080a7e6 HEAD -- <the nine edited files>   (empty)

grep -n "find_mentions\|^logger" src/probos/routers/thread_fanout.py
  56: from probos.callsign_grammar import find_mentions
  69: logger = logging.getLogger(__name__)
  227: def _assemble_speaker_signals(
  247-250: try / known_callsigns = tuple(runtime.callsign_registry.all_callsigns().values()) / except / logger.debug("BF-1057: callsign vocabulary unavailable; ...", exc_info=True)
  252-258: try / extract_all_leading_callsign_mentions / mention_callsigns.update(leading) / for m in find_mentions(...) / except / logger.debug("AD-915: mention parse failed", exc_info=True)
  282, 294, 302: logger.debug("AD-915: identity|department resolve failed ..." / "trust lookup failed ...")
  284-287: mentioned = bool(callsign) and (cl in mention_callsigns or ... addressed_callsigns)
  1070: replies = [r for r in raw if not r.get("_declined")]
  1742: spoke_ids = {r["agent_id"] for r in last if r.get("agent_id")}
  1791: _exclude = broadcast_spoke if broadcast_mode else spoke_ids

src/probos/experience/commands/session.py (216 lines)
  15: class SessionManager:     18 __init__, 25-26 @property active, 29 handle_at, 40 handle_at_parsed, 103 handle_message, 206 exit_session
  29-38: handle_at (body above); 35-37 and 44-46: "[red]Usage: @callsign [message][/red]"
src/probos/experience/shell.py
  240, 254: await self.session.handle_at_parsed(

tests/test_bf1057_s2a_captain_entry_points.py (417 lines; 16 "def test_")
  41: from probos.experience.commands.session import SessionManager
  394-406: test_the_shell_enters_and_switches_sessions_by_multi_word_names
  409-417: test_handle_at_reads_a_multi_word_name
tests/test_bf1057_s2b_handoff_parsers.py (409 lines; 17 "def test_")
  31-36: from tests.test_bf1057_s2a_captain_entry_points import (_CREW, _EMPTY, _NAMED_FIRST, _registry,)
  240-242: _ROOM = {"tucker1": "training_officer", ... "obrien1": "operations_officer", "one1": "architect"}
  312-317: the comment and _GATED_ROOM
  357-372: class _CountingCallsigns (fail -> RuntimeError("roster unavailable"))
  375-381: def _mentioned(...): SimpleNamespace(registry=..., callsign_registry=callsigns, ontology=None)
  406-409: test_a_failed_roster_read_keeps_reading_word_mentions

src/probos/agent_work_runner.py (843 lines)
  252-254: def outcome_text(item, outcome, *, mentions, denial="") / head = f"{mentions} Agent work {item.id[:8]} (\"{item.title}\")"
  276-277: if outcome == "failed": return f"{head} failed before it produced a result."
  217-223: def _origin_thread(item)
  338-354: async def _denial_reason(requests, item)
  368-373: def ttl_words(seconds)
  407: class AgentWorkRunner:   direct methods 410, 450 (@property 449), 454, 483, 506, 531, 535, 547, 570, 578, 595, 696, 712, 765, 800 = 15
  422, 438: callsign_of: Callable[[str], str] / self._callsign_of = callsign_of
  427-428: any(value is None for value in (service, store, ward_room, tools, requests, parking, executor, agents))
  513-529: decline gates, claim_work_notice(item.id, member.slot_id, NOTICE_DECLINE, self._clock()), notice_recipients, names/mentions/posted/told
  553-566: terminal_notices_due(), claim_notice, mentions = " ".join(f"@{self._callsign_of(recipient)}" ...), outcome_text
  765-798: _announce; 771 eligible_members(record.tool_id); 772 skip requester; 774 claim_work_notice; 778 reason; 779-785 body; 791-794 create_thread(..., max_responders=len(fresh))
  800-827: _post (803-809 create_post in the origin thread); 827 last line of the class; 830 async def resume_agent_work
src/probos/startup/finalize.py
  3851-3854: def callsign_of(slot_id) ... return callsign or slot_id
  3857-3861: runner = AgentWorkRunner(... callsign_of=callsign_of, ...)
src/probos/agent_work.py
  53 AGENT_WORK_VERSION: Final = 1; 57 KIND_REQUEST: Final = "request"; 121-123 _identifier
  200-205 class AgentWorkNotice (work_item_id, recipient, outcome); 208-228 read_agent_work
  412 def eligible_members(self, tool_id); 421 def crew_member(self, key); 471 async def notice_recipients; 480 async def terminal_notices_due(self, limit=50); 495 async def claim_notice
src/probos/workforce.py
  1686: AGENT_WORK_METADATA_KEY = "agent_work"
src/probos/callsign_grammar.py
  20: WORD_MENTION_PATTERN: re.Pattern[str] = re.compile(r"@(\w+)")
  23-35: def mention_pattern ... rf"@(?:({alternatives})(?!\w)|(\w+)){suffix}"
  43-45: def find_mentions(text, known_callsigns=None)
src/probos/crew_profile.py
  750-758: def resolve(self, callsign) ... self._callsign_to_type.get(callsign.lower())
  934-962: extract_all_leading_callsign_mentions ... callsigns.append(mention_name(m).lower())
src/probos/ward_room/messages.py  276-298 (mentions event; resolve per mention)
src/probos/ward_room/threads.py   543: "mentions": extract_mentions(body, known_callsigns=known)
src/probos/ward_room_router.py    633-638, 979-986, 1067-1071 (resolve per mention)

src/probos/cognitive/queue.py (373 lines)
  21-23: import time / dataclass, field / from typing import Any, Callable, Awaitable (87 uses Awaitable)
  46: enqueued_at: float = field(default_factory=time.monotonic)
  77: class AgentCognitiveQueue:   direct methods 83, 117, 204, 208, 212, 226, 236, 293 = 8; last line 373
  133-151: overflow; 134 "# Shed the lowest-priority, oldest item"; 139-145 max(... (_PRIORITY_ORDER..., enqueued_at)); 151 if incoming_order >= worst_order:
  212-224: _dequeue (min over the same key)

src/probos/ward_room/service.py   14-16 (format_trust / EventType / protocols); 47 class WardRoomService
src/probos/ward_room/threads.py   11 from typing import Any, Callable, Awaitable; 142 class ThreadManager; 148, 151 Callable uses
tests/test_ad654d_internal_emitters.py   14-17 import inspect / logging / re / uuid

scripts/check_architecture_principles.py   187 SRP_MAX_BODY_LINES = 500; 188 SRP_MAX_DIRECT_METHODS = 15; 558-569 span and method count
pyproject.toml   181 asyncio_mode = "auto"; 196 addopts = "-n 16 --dist=loadfile"
```

## 11. Absence Verified (2026-12-15)

The bridge denies `git grep`; each enumeration ran with the Grep tool (ripgrep) over the whole worktree unless a path is named. Probe 3 reruns them with `git grep -n -I`.

```
A1 CLAIM: handle_at has no caller in src, config or tests
   RUN:   Grep 'handle_at' --glob '*.{py,md,yaml,yml,json,ts,tsx,txt,toml}'
   FOUND: src session.py:29 (def), :32/:38 (its own body), shell.py:235 (a comment naming handle_at_parsed), handle_at_parsed at
          shell.py:240,254, session.py:40; tests test_bf1057_s2a:409,410,414 (the deleted test); handle_at_parsed in
          test_session_manager.py:52,66,80, test_bf138:349,384, test_ad1378_s0_entry_points.py:268; test_ad1156_plan_mode_scope.py:169
          (a comment); docs/history PROGRESS.md:106, decisions-era-4-evolution.md:554; prompts (archive and bf-1057 slice 2a)
   RUN:   Grep 'getattr\([^)]*["']handle_|f["']handle_|["']handle_at["']' --glob '*.py'
   FOUND: agent_patcher.py:244, knowledge/store.py:79, warm_boot.py:578, gap_predictor.py:117, agent_stop.py:75-76, sandbox.py:130,
          skill_validator.py:65, skill_designer.py:135, tests/test_bf1036_s2_...:111 (all handle_<intent> or handle_intent)
   RUN:   Grep 'handle_at\b|...' config/  ->  no matches;  docs/  ->  no matches
   HOLDS: yes
A2 CLAIM: no test, config or doc pins either F2 log text
   RUN:   Grep 'callsign vocabulary unavailable|mention parse failed' (whole worktree)
   FOUND: thread_fanout.py:250, :258; prompts/archive/ad-915...:340; prompts/bf-1057-slice-2b...:437,451,459,1248,1302,1303
   HOLDS: yes
A3 CLAIM: nothing outside queue.py states or pins the shed order
   RUN:   Grep '(?i)(lowest.priority.{0,20}oldest|oldest.{0,30}shed|shed.{0,40}oldest)' --glob '!prompts/**'
   FOUND: queue.py:134 only
   RUN:   Read tests/test_ad654b_cognitive_queue.py:106-154 (the overflow class)
   FOUND: test_overflow_critical_sheds_low asserts `Priority.CRITICAL in priorities` only; no equal-priority case
   HOLDS: yes
A4 CLAIM: the three B3 names are unused and not re-exported
   RUN:   Grep 'EventType' service.py -> :15 only; Grep 'Awaitable|Callable' threads.py -> :11, :148, :151 (Callable);
          Grep '\bre\b' test_ad654d -> :16 only
   RUN:   Grep 'ward_room\.service\.EventType|ward_room\.service import[^\n]*EventType|ward_room\.threads\.Awaitable|
          ward_room\.threads import[^\n]*Awaitable|test_ad654d_internal_emitters import' --glob '*.py'  ->  no matches
   RUN:   Grep multi-line 'from probos\.ward_room\.(service|threads) import \($' --glob '*.py'  ->  no matches
   HOLDS: yes
A5 CLAIM: member_mention and the new test file name are free
   RUN:   Grep 'member_mention|test_bf1074|bf-1074' (whole worktree)  ->  no matches
   HOLDS: yes
A6 CLAIM: the three runner sites are the only writers that put callsign_of's slot-id fallback after an @ in a routed body
   RUN:   Grep '@\{|@%s|"@"\s*\+|\+\s*"@"' src/probos --glob '*.py'
   FOUND: the 40 hits listed in section 4's table (plus log format strings at proactive.py:1313,3907,3910,3997,4000,5162,5186,
          telegram_adapter.py:74, and non-mention uses: discord_adapter.py:302, drill_calendar.py:245, provo.py:131,136,
          url_route_guard.py:187, pool.py:395, m365_connector.py:43, channel_telegram_check.py:81, __main__.py:2690)
   RUN:   Grep 'callsign_of\s*=' --glob '*.py'  ->  agent_work_runner.py:438, finalize.py:3861, test_ad1347_s3_execution.py:222,
          test_bf947_multi_call_agent_work.py:91
   HOLDS: yes
A7 CLAIM: no test pins a line number of the edited src files
   RUN:   Grep '(thread_fanout|ward_room/service|ward_room/threads|cognitive/queue|commands/session|agent_work_runner)\.py[:"]? ?:?\d+' tests/
   FOUND: test_bf868_erasure_declared_fields.py:279 (a docstring, thread_fanout.py:827)
   HOLDS: yes
A8 CLAIM: no test asserts the absence of a WARNING from thread_fanout's logger in a path that now warns
   RUN:   Grep 'caplog|WARNING|_assemble_speaker_signals\(' over the five callers' files
   FOUND: caplog only at test_ad933:1037,1157 (filters "AD-933: escalation subset failed")
   HOLDS: yes
A9 CLAIM: no touched class is baselined
   RUN:   Grep 'AgentWorkRunner|AgentCognitiveQueue|SessionManager|ward_room/service.py|ward_room/threads.py|thread_fanout'
          docs/development/architecture-baseline.yaml  ->  no matches
   HOLDS: yes
A10 CLAIM: BF-1074 is unused
   RUN:   git log --all --oneline --grep=BF-1074  ->  (empty);  Glob prompts/bf-10{65..74}*.md  ->  1065, 1066, 1067, 1069, 1070, 1071 only
   HOLDS: yes
```

**Not verified:** no test was run (by instruction). The red-first count and every killer in section 7 are predictions from the code read. `check_architecture_principles.py --check` and `check_store_registry.py --check` could not be run here (the bridge refuses the interpreter); the spans in section 9 are from line numbers against the script's rule, not from an AST run. Collected case counts (probe 7) were not taken. No change touches a store.

## 12. Check again at build time (probes for the orchestrator)

1. `d:/ProbOS/.venv/Scripts/python.exe -c "import sys, probos; print(sys.version, probos.__file__)"` from the build worktree: the worktree's own `src`. Otherwise the run measures another tree.
2. Red-first: the new file alone on the base `src`, `pytest tests/test_bf1074_fanout_log_level_announce_name_queue_order.py -q -n 0`: 7 failed, 1 passed (SHD-1). WRN-1 and WRN-2 must fail at `assert 10 == 30`; a failure at the `[record] =` unpack means the record was not captured (a logging premise is wrong). ANN-1, DEC-1 and OUT-1 must fail at the body comparison; a failure earlier (the return value, `TypeError` from a stand-in) means a rig premise of section 5 is wrong: report it, do not loosen the test. HLP-1 fails with `ImportError`.
3. `git grep -n -I -w handle_at -- src config tests docs` on the head: no hit. `git grep -n -I -e "callsign vocabulary unavailable" -e "mention parse failed" -- tests config docs`: only the new file. A new hit is a consumer this contract missed.
4. `uvx pyflakes src/probos/ward_room/service.py src/probos/ward_room/threads.py tests/test_ad654d_internal_emitters.py tests/test_bf1057_s2a_captain_entry_points.py` at the head: none of the B3 names and no `SessionManager`. A new unused name means a deletion went too far or not far enough.
5. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` on the head: clean. An `srp-size` finding on `AgentWorkRunner` means a method was added (the helper must be a module function).
6. `d:/ProbOS/.venv/Scripts/python.exe -c "import probos.ward_room.service, probos.ward_room.threads, probos.agent_work_runner, probos.experience.commands.session, probos.cognitive.queue"`: imports clean. Failure means a deleted import was used after all.
7. `pytest --collect-only -q` on the s2a file at base and head: one case fewer at the head; on the new file: 8.
8. After BF-1073 merges (it refactors `callsign_grammar.py`), rerun the new file: ANN-1, DEC-1, OUT-1 read the body with `find_mentions`. A change there means F8 changed behaviour, not only structure.

## 13. Prior Art and Blind Spots

**Prior art.** None sought outside the repository: six hygiene items on ProbOS's own log levels, a dead method, a comment and the writer of its own notice format, with no outside analogue worth a search; `docs/research/reference-projects.md` not consulted for that reason (date used: 2026-12-15). Internal precedent applied: the three-tier exception rule (log-and-degrade with visible degradation, `.github/copilot-instructions.md`), BF-1057 slice 2a's A1 (the dead `handle_at`), slice 2b's F-4 (the DEBUG line), BF-1055's choice that a mention's notice comes from the router, which is why only the text needs to change here.

**Blind spots:**
- A callsign equal to its own slot id would be written plain. No such member: callsigns come from the crew profiles and slot ids are `<agent_type>-<n>`.
- `max_responders=len(fresh)` counts the member with no callsign, who is not mentioned at the base or the head; it is reached by the channel's ambient routing up to the cap. Unchanged by this slice.
- The post event's `mentions` list loses the stray word for such a member (section 3). Its readers look each name up and ignored the unmatched word, so no behaviour changes.
- The equal-`enqueued_at` tie sheds the earlier insertion, against the comment's "newest"; the comment says so. Follow-up F1.
- Under xdist the new file and s2b both import s2a (heavy app imports); `--dist=loadfile` keeps each file on one worker. No shared mutable state: each test builds its own runner, queue and registry.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 3 slice C: fan-out log levels, a dead handler, notice names, a queue comment, imports (Refs #2143)` (this file).
2. `#2143: the fan-out logs a lost hard-include set at WARNING, work notices write a member with no callsign plainly, handle_at and three unused imports go (Refs #2143)` (the nine edited files and the new test file).
3. `#2143: the tracker entries of wave 3 slice C (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1074 (2026-12-15), #2143 F2, F5, F10, F11, B2, B3 -- six small items of the group fan-out, the shell, the agent work notices and the cognitive queue.**
- **Cause.** The group fan-out logged a failed roster read and a failed mention scan at DEBUG, although both change who is hard-included in the next turn. `SessionManager.handle_at` had no caller. A test comment stated the small-room limitation without its premise. The agent work runner wrote an `@` plus the slot id for a member with no callsign, which the mention reader cuts at the hyphen, so the notice named nobody. The cognitive queue's comment said the oldest item of the lowest priority is shed; the code sheds the newest. Three imports were unused.
- **Change.** The two fan-out lines log at WARNING with the exception; the identity, department and trust lookups stay at DEBUG. `handle_at` and its one test are deleted; the shell calls `handle_at_parsed`, as before. The test comment names its premise. A new module function `member_mention` in `agent_work_runner.py` writes an `@` plus the callsign, or the plain slot id when `callsign_of` gave the slot id back, in the activation, decline and outcome notices. The queue comment states the shed order, and a new test pins it together with the refusal of an equal-priority arrival. The unused imports go from `ward_room/service.py`, `ward_room/threads.py` and `tests/test_ad654d_internal_emitters.py`. Contract `prompts/bf-1074-fanout-log-level-dead-handler-announce-name-queue-comment-imports.md`.
- **The Captain sees.** A new WARNING when the roster read or the mention scan raises (reached only by an injected failure; no production path is known to raise it). A member with no callsign is named by its plain slot id in a work notice (the default crew has a callsign for every member). Nothing else.
- **Recorded, not done.** The queue's order on equal timestamps; `@` names with an id fallback in thread titles; a test for `handle_at_parsed`'s usage line; the identity lookup's failure, which also takes that speaker out of the hard-include set and still logs at DEBUG; the Counselor's `@` plus slot id.
- Tests `tests/test_bf1074_fanout_log_level_announce_name_queue_order.py` (new, 8 cases); one test deleted from `tests/test_bf1057_s2a_captain_entry_points.py`; a comment and an import edited in two more test files.
```

DECISIONS.md entry:
```
### BF-1074 -- how a work notice names a member, which fan-out failures warn, and what a full queue sheds (2026-12-15, #2143 F2, F11, B2)
- **The rule.** A notice of the agent work runner writes an `@` plus the callsign only when the member has a callsign other than its slot id; otherwise it writes the slot id with no `@` (`member_mention`). In the group fan-out, a failure that loses part of the hard-include set (the roster read, the mention scan) logs at WARNING; the lookups of a speaker's own identity, department and trust stay at DEBUG, the identity one although its failure also takes that speaker out of the hard-include set (recorded as a follow-up). A full cognitive queue sheds the newest item of the lowest priority and refuses an arrival of equal or lower priority, so among equals the work that came first keeps its place.
- **Why.** A slot id is not a callsign and the mention reader stops at its hyphen, so an `@` plus a slot id named nobody and showed a broken mention. A lost hard-include set changes who answers, a visible degradation under the three-tier rule; a department or trust failure keeps the speaker's hard inclusion but may change the ranking, which the DEBUG line records. The queue's policy already agreed with its refusal rule; only its comment was wrong.
- **Rejected.** Making `callsign_of` return an empty name (it also names requesters and executors in plain text, where the slot id is the right fallback); teaching the matcher to read slot ids (the writer was wrong, not the reader); a runner method instead of a module function (the class already holds 15 methods, the architecture check's limit); shedding the oldest item instead (it would drop the work that has waited longest); raising all five fan-out lines (the department and trust lines would cost a line per member per round for a weaker signal only; the identity line is recorded as a follow-up).
```

Public text check: the two entries and the three subjects are ASCII, hold none of the barred words in any form, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 3 slice C: fan-out log levels, notice names, a queue comment, dead code` (no `BF-` token). Body: `Refs #2143`, what it proves (section 5), the focused result, the red-first count, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** Queue ties: when two items of the lowest priority share `enqueued_at`, `max` sheds the earlier insertion (`queue.py:139-145`). A per-queue sequence number in the key would make "newest" exact. Harmless today; decide if a monotonic clock with coarse ticks is ever observed to tie on the vessel.
- **F2 (P4).** Thread titles with `@{callsign or id}` (`capability_request_notifier.py:130`, `proactive.py:5103`): visual only, since titles are not read for mentions; apply `member_mention`'s rule if they are ever read.
- **F3 (P4, pre-existing).** `SessionManager.handle_at_parsed`'s "Usage" line (`session.py:44-46`) has no test.
- **F4 (P4).** `AgentWorkRunner` sits at exactly 15 direct methods; the next addition needs a split or a module function.
- **F5 (P2, injected-only, not a regression; found by review round 1).** The identity lookup of `_assemble_speaker_signals` (`routers/thread_fanout.py:282`) logs at DEBUG when it fails, but `mentioned` is read from the identity (`:284-289`), so the failure also takes that speaker out of the hard-include set: the reviewer's probe through the real facilitator gave `['one-1'] -> ['forge-1']`, the required speaker gone and the only diagnostic a DEBUG line. The literal `mention_callsigns` set survives; its application to the speaker does not. Direction: raise the line to WARNING under the rule of D1, or read the identity once and guard its use.
- **F6 (P4, injected-only, not a regression; found by review round 1).** The Counselor writes a member with no callsign as `@` plus the slot id: `cognitive/counselor.py:1223` accepts the slot-id fallback and it reaches the body at `:2412` (the reviewer's probe through the real event handler, with `callsign` omitted: the opening `@operations_officer-0, I wanted to check in with you.` and `mentions=['operations_officer']`). The current proactive producer supplies the callsign, so the default crew is not affected. Direction: the rule of `member_mention`, or a shared helper for the writers.

## Revision 1 (2026-12-15, build time, by the orchestrator: the measured results; no design change)

- The oracle applies section 6 to the head of wave 2 (`197162cbee41`, the same source as the stacked head) as 15 edits in 10 files; every SEARCH occurs once.
- Red-first (the new file on the base `src`): 7 failed, 1 passed of 8: WRN-1, WRN-2, HLP-1 (both cases), ANN-1, DEC-1 and OUT-1 are red at the assertions of section 5; SHD-1 is the green characterization. All 8 pass at the head.
- The campaign: control 8 cases (the new file); M1 to M11 are all killed, and every named killer failed.
- The focused command (23 files) passes: 640 passed.
- Static checks (the bridge refused them during drafting), on the cumulative tree of the three wave 3 slices: the architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`, and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`, as at the parent; the unused-name check reports no new finding.

## Revision 2 (2026-12-15, by the orchestrator, after review round 1: three claims corrected; no design change)

1. **R1 (P2, injected-only, not a regression).** Section 1, D1 and the DECISIONS entry said that the identity, department and trust lookups only weaken a speaker signal. The identity lookup (`routers/thread_fanout.py:282`) also takes that speaker out of the hard-include set, because `mentioned` is read from the identity (`:284-289`); the reviewer's probe through the real facilitator gave `['one-1'] -> ['forge-1']`. Corrected in section 1 (the F2 row), D1, the rejected-designs line, the DECISIONS entry and the PROGRESS entry's "Recorded, not done", and recorded as follow-up F5; the code is unchanged (the identity line stays at DEBUG here).
2. **R2 (P3, injected-only, not a regression).** Section 4's table called the Counselor's mention a callsign that the caller looked up; `cognitive/counselor.py:1223` accepts the slot-id fallback, which reaches the body at `:2412`. Qualified in the table and recorded as follow-up F6; no code change.
3. **R3 (P3, injected-only, not a regression).** D1's cost said one line per facilitated round; it is one WARNING per failed operation, at most two per round. Corrected.

**Unchanged:** section 6's `src` block, every test change, the mutation table, the acceptance criteria and the numbers of Revision 1.

## Revision 3 (2026-12-15, by the orchestrator, after review round 2: one rationale clause corrected; no design change)

1. **R4 (P3, injected-only, not a regression; non-blocking, round 2 READY).** The DECISIONS "Why" said that a weaker signal (department, trust) does not change who answers. The reviewer measured, with two unmentioned candidates and a cap of one, that a failing department read and a failing trust read each changed the answerer (`['one-1'] -> ['forge-1']`), because both keep `mentioned` but change the ranking. The clause now says that a department or trust failure keeps the speaker's hard inclusion but may change the ranking; the rationale for DEBUG is unchanged (neither failure takes a speaker out of the hard-include set). The wording is the reviewer's; no code or test changes.

**Unchanged:** section 6's `src` block, every test change, the mutation table, the acceptance criteria and the numbers of Revision 1.
