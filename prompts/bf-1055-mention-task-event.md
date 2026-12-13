# BF-1055: the Ward Room stops sending the AD-654d `mention` TaskEvent, which the default catalog's agents drop (#2116 F1)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Revised by:** claude-architect (Claude Code, Opus 5.5), 2026-12-13 (review round 1: B1, B2, B3 and the catalog qualification; see Revision 1 at the end)
**Number:** BF-1055, allocated by the orchestrator. Its enumeration covered `git log --all` subjects, issue and PR titles in all states, `prompts/bf-*.md` in every worktree and the roadmap. Re-checked here: `git log --all -i --grep=BF-1055` returns nothing, and a Grep for `BF-105[5-9]` over this worktree finds no file. Code and test comments cite `BF-1055 (#2116 F1)`.
**Status:** Ready to build after #2138 (BF-1054) merges. BF-1054 changes no file under `src/` or `tests/`, so no anchor here depends on it. The orchestrator re-verifies the anchors in section 12 on the build head.
**Base read:** main `232696b83994bae02c44bebce9d4757148e2e01e`.
**Dependencies:** none.
**Estimated tests:** 4 new (`tests/test_bf1055_mention_task_event.py`). 12 existing test functions updated in place, each with the reason written inline: `test_ad654d_internal_emitters.py` 9, `test_bf925_silent_guards.py` 2, `test_bf1020_s4_notification_replies.py` 1. Also two fixtures (`test_bf925_silent_guards.py`, `test_ad628i_drill_due_checker.py`) and two assertion lines in `test_ad628i_drill_due_checker.py`. No test is deleted or skipped.
**Scope:** one slice, one commit, one PR carrying `Refs #2116` (the orchestrator ticks F1 with a note after the merge). Files: `src/probos/ward_room/threads.py`, `messages.py`, `service.py`, `src/probos/startup/finalize.py` (one call), the four test files above, the new test file, `PROGRESS.md`, `DECISIONS.md` and the ledger the generator writes. No config field, event type, route or `ui/` change.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for every file edited here. The blocks are LF; match after normalising line endings. Every block is ASCII except P-T2's replacement, which repeats the file's own box-drawing rule line (`tests/test_ad654d_internal_emitters.py:674`).
**Design verdict:** `Design: holds`. AD-654d meant the `mention` event to be processed beside the router's notice ("for now both are processed", `prompts/archive/ad-654d-internal-event-emitters.md:416`) and assumed `handle_intent` would act on it without a handler (`:453`). That assumption was false when it shipped: the agent drops every intent that is neither direct nor handled (`cognitive_agent.py:8388-8411`). The router already delivers each @mention under its loop controls. So the smallest correct change is to remove the event, which no agent of the repository's default catalog consumes (section 1, **Scope of the claim**), and keep the router's notice as the only delivery (D1).

---

## 1. Problem

Every @mention in a Ward Room thread or post builds a `mention` TaskEvent for each agent it names, other than the author, and dispatches it:

- `src/probos/ward_room/threads.py:546-580`: in `_after_thread_commit`, `event_type="mention"` at `:559`. A dispatch that is not accepted logs `AD-654d: mention of @%s (%s) reached no agent` (`:573-578`, BF-810).
- `src/probos/ward_room/messages.py:289-329`: in `_after_post_commit`, `event_type="mention"` at `:307`, with the same warning (`:322-327`). The same loop collects `mention_targets` (`:293`, `:299`). The AD-453 Hebbian block links those targets (`:501-515`, BF-925 #1655).

The Dispatcher turns the event into `IntentMessage(intent=event.event_type, ...)` (`activation/dispatcher.py:241-252`) and puts it in the agent's cognitive queue (`:138`). Production wires `get_queue=_intent_bus._get_agent_queue` (`startup/finalize.py:6025-6031`).

The agent drops it. `CognitiveAgent._handle_admitted_intent` treats only `direct_message`, `ward_room_notification`, `proactive_think` and `compound_step_replay` as direct intents (`cognitive_agent.py:8334-8337`). Any other intent that is not in `_handled_intents` and not a cognitive skill's intent returns `None` (`:8388-8411`). No `_handled_intents` and no repository skill lists `mention` (section 11, A1-A3). Both probes in the item agree: the orchestrator's (a `mention` intent started a real `TrainingAgent`'s lifecycle 0 times) and the reviewer's (real Ward Room, Dispatcher, queue and agent: accepted 1, result `None`, lifecycle 0). `tests/test_bf1020_s4_notification_replies.py:250-277` pins the same chain, a real Ward Room, Dispatcher and TrainingAgent, and asserts `handle_intent(...) is None` (`:276`).

**Scope of the claim.** "Dropped" is a statement about the repository's default catalog: every agent class in `src/` and every skill under `config/skills` (A1-A3). A cognitive skill installed at runtime whose `probos-intents` lists `mention` would have consumed the event: the round-1 reviewer made a real `TrainingAgent` enter its lifecycle once with a temporary catalog holding one such skill. The live catalog on the Captain's machine was not read (blind spot 2). Every other place in this contract that says the event is dropped, unconsumed or acted on by no agent means this scope.

What the event costs while doing nothing:
- one NORMAL queue item for each agent each mention names. In a full queue (50 items, `cognitive/queue.py:65`) it sheds a LOW item, such as a proactive think, or it is refused (`:133-169`). Which LOW item is the queue's policy, not this fix's (`:139-145` picks the newest of the lowest priority; the comment at `:134` says oldest);
- one pass of `handle_intent` through the stop check and the AD-1346 shadow ticket (`cognitive_agent.py:8312-8328`);
- a misleading BF-810 warning when the queue refuses it.

The router's own notice is the delivery that works. For each @mentioned agent it sends a `ward_room_notification` with `was_mentioned=True` and the thread's context (`ward_room_router.py:631-638`, `:751-771`). That notice is classified CRITICAL (`types.py:173-174`), bypasses cooldown and round gates (`:693-749`), and wakes the agent (`cognitive_agent.py:8334-8337`). The router sends nothing for an `inform` thread (`ward_room_router.py:492-494`). That is AD-424's rule: "INFORM (read-only broadcast, no `ward_room_notification` intent sent)... Ship's Computer advisories no longer trigger LLM calls on all crew" (`decisions-era-4-evolution.md:730`). AD-628i S2 relies on that rule. Its drill notice writes an `inform` thread and sends the Training Officer its own targeted notice (`cognitive/drill_due_checker.py:329-357`, `:397-406`).

**Item premises checked.** (a) The item's line numbers have moved; the current ones are cited above. (b) "No `_handled_intents` lists `mention`; no `SKILL.md` lists it": holds (section 11). (c) "An @mention in an `inform` thread reaches nobody" holds, but it is AD-424's rule, not a lost delivery. A `mention` event that woke the agent would break that rule. (d) "AD-654d's tests assert the dispatch": holds (`tests/test_ad654d_internal_emitters.py:676-813`, `:946-1001`).

## 2. Solution

Remove both emitters. The Ward Room keeps only the callsign registry, for the AD-453 mention links. An @mention is then delivered by the router's notice alone, under the router's controls, exactly as it is in effect today.

**Options, ranked** (correctness, safety, compatibility, architectural fit, reversibility, validation cost):

| Rank | Option | Verdict |
|---|---|---|
| 1 | **Remove the emitters** (D1, D2) | Correct: removes a no-op that holds queue space. Safe: no delivery changes, because the default catalog drops the event today (section 1, **Scope of the claim**). Keeps AD-424 and the router's loop controls. Reverted by one `git revert`. Validated by real-stack tests of the router path (X1-X3). **Chosen.** |
| 2 | Route an @mention in an `inform` thread through the router (notify only the mentioned agents) | Changes AD-424, a recorded decision, and would wake agents named in bridge-alert and Ship's Computer bodies (`ward_room_router.py:1309-1316` posts `alert.detail` as the body). Rejected here. If the Captain wants it, it is an AD-424 amendment ("considered, deferred", blind spot 3). |
| 3 | Wake the agent on `mention` (add it to the direct intents, with thread context) | For every routed thread the agent would get two turns, the router's and this one: a double reply. Ruling that out needs a dedup key shared by two producers. The event would also bypass the router's round cap, post cap, DM convergence and stop notice (`ward_room_router.py:501-514`, `:615-622`, `:675-681`, `:541-563`, `:699-706`), which is a loop-safety regression. For `inform` threads it breaks AD-424 as option 2 does. Rejected. |
| 4 | Keep the emitter as a pure observability event (no queue) | No consumer exists in `src/` or `ui/src/` (A4: the "mention dashboard" AD-654d foresaw, `:341`, never landed). It would be dead code with a test. Rejected (YAGNI). |

Heavier designs rejected in one line: making the queue dedupe by `_task_event_id` (AD-654d `:416`), which adds a mechanism for an event no default-catalog agent consumes; moving the router onto the Dispatcher (the UAAA direction), which is a separate AD and would replace the router's notice, not run beside it.

**What an @mention costs after the change:** what the router's notice costs today, one cognitive turn for each mentioned agent in a routed thread and none in an `inform` thread. It saves one queue item and one `handle_intent` pass for each mentioned agent. The removal is unconditional: no flag, because a flag would gate dead code.

## 3. Decisions

- **D1 (the rule). The Ward Room sends no `mention` TaskEvent.** The default catalog drops it (section 1, **Scope of the claim**). An @mention's only delivery is the router's `ward_room_notification` with `was_mentioned=True`, under the router's rules: the AD-424 `inform` skip, the stop notice, the round and post caps and DM convergence. An @mention in an `inform` thread notifies nobody (AD-424). A writer of an `inform` thread that needs a named agent to act sends that agent its own notice, as `drill_due_checker.notice_intent` does.
- **D2. The Ward Room holds no dispatcher.** `WardRoomService.attach_dispatcher(dispatcher, callsign_registry)` becomes `attach_callsign_registry(callsign_registry)`, after the existing `OracleService.attach_callsign_registry` (`cognitive/oracle_service.py:526`). `MessageStore.attach_dispatcher` becomes `attach_callsign_registry`. `ThreadManager` loses `attach_dispatcher`, `_dispatcher` and `_callsign_registry`: the mention event was its only use of them (A5). `startup/finalize.py` binds the registry at the line where it bound both, so boot order and the conditions are unchanged.
- **D3. The AD-453 mention link keeps BF-925's rule** (D3 there: one id per mention, resolved once in the mention block before the later awaits) **and needs only the callsign registry.** BF-925's "no link without a dispatcher" case (`tests/test_bf925_silent_guards.py:250-256`) followed only from the shared loop. Production binds both together in one place (`finalize.py:6047-6048`), so production links exactly as before.

Commit messages, the PR text and both tracker entries point to D1-D3; they do not restate them.

## 4. Consumers

| Consumer | What it must accept | Evidence |
|---|---|---|
| `startup/finalize.py` | `runtime.ward_room.attach_callsign_registry(runtime.callsign_registry)` | `:6047-6048` today |
| The router | unchanged; it reads `mentions` from the created events, which stay | `threads.py:542`, `messages.py:285`; `ward_room_router.py:521`, `:528`, `:633` |
| The AD-453 Hebbian block | `mention_targets`, resolved before the awaits | `messages.py:501-515` |
| AD-628i S2 drill notice | its `inform` thread and its own notice, unchanged; its docstring ("the Ward Room dispatches no mention") stays true | `drill_due_checker.py:368-371` |
| Attention and cycle cause | fed by the router's `was_mentioned`, unchanged | `cognitive_agent.py:3194`, `cycle_cause.py:119` |
| Tests that call `attach_dispatcher` on the Ward Room | `attach_callsign_registry` | A6 lists every call site; all are edited in section 6 |
| `WorkItemStore.attach_dispatcher` | untouched (a different class) | `workforce.py:2838`, `finalize.py:6046` |

## 5. Tests

**New file `tests/test_bf1055_mention_task_event.py`** (full code in P-T1). The router cases run the real `WardRoomService`, the real `WardRoomRouter` and the real `CallsignRegistry`, built as `tests/test_ad628i_drill_due_checker.py:161-225` builds them. The intent bus stands in for the IntentBus queue arm (`mesh/intent.py:1680-1685`: `Priority.classify`, then `queue.enqueue`) and puts each intent in a real `AgentCognitiveQueue` for its agent. Tucker is a real `TrainingAgent` whose lifecycle records instead of thinking.

| Id | Test | Holds |
|---|---|---|
| S1 | `test_the_ward_room_has_no_dispatcher_seam` | D2: `WardRoomService`, `MessageStore` and `ThreadManager` have no `attach_dispatcher`; the service and the store have `attach_callsign_registry` |
| X1 | `test_a_captain_post_mention_reaches_the_agent_once_through_the_router` | D1, post path: no TaskEvent built; exactly one intent, `ward_room_notification` to Tucker with `was_mentioned=True`; Tucker's queue holds 1 item and O'Brien's 0; `handle_intent` starts Tucker's lifecycle once |
| X2 | `test_a_thread_mention_reaches_the_agent_once_through_the_router` | D1, thread path: the same |
| X3 | `test_a_mention_in_an_inform_thread_reaches_nobody` | D1 and AD-424: no TaskEvent, no intent, both queues empty, lifecycle 0 |

The seam these cross: the Ward Room stores and emits; the event is routed through the real router; the bus and real queue receive; the real agent handles it. The Dispatcher leaves this chain (D1). X1-X3 patch `probos.activation.task_event_for_agent` with `wraps=`, the constructor both emitters imported (`threads.py:553`, `messages.py:301`), and assert it is never called. That alone does not catch a restored emitter body (review round 1, B1): the body raises at its `self._dispatcher` guard before it reaches the constructor, and both stores catch a raise in the steps after the commit and log a WARNING (`threads.py:522-525`, `messages.py:264-267`) after the created event was emitted, so routing still passes. So X1-X3 also assert, through `_assert_no_post_commit_failure`, that no `probos.ward_room.*` logger records a WARNING or higher during the create and the route (`caplog` is cleared at the start of that window). The router's logger (`probos.ward_room_router`) is outside the filter on purpose: it does not catch store failures.

**Updated in place** (each with the reason inline):
- `test_ad654d_internal_emitters.py`: the six `TestWardRoomMention` cases (`:676-813`) now hold "nothing is built", with the emitted `mentions` as premise (P-T2). BF-810's two mention-warning cases (`:946-1001`) now hold "no warning, nothing built" (P-T3). `test_an_accepted_notification_warns_about_nothing` (`:1003-1028`) changes only its bind call (P-T3).
- `test_bf925_silent_guards.py`: the fixture binds with `attach_callsign_registry` and takes an episodic-memory stand-in. `test_the_link_goes_to_the_agent_the_mention_was_dispatched_to` becomes `test_the_link_goes_to_the_agent_the_mention_resolved_to`, and recycles the agent during the reply episode's store, an await between the mention block and the links (`messages.py:418`). `test_no_link_without_a_dispatcher_even_with_a_resolver` becomes `test_no_link_without_a_resolver` (D3) (P-T4).
- `test_bf1020_s4_notification_replies.py::test_a_mention_preview_is_carried_to_no_prompt`: there is no preview now, so it holds that nothing is built and the lifecycle does not start (P-T5).
- `test_ad628i_drill_due_checker.py`: the fixture binds with `attach_callsign_registry`; the two `crew.dispatcher.dispatch.assert_not_awaited()` lines become assertions that still bite (P-T6).

**Focused command** (Builder, after the slice):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1055_mention_task_event.py tests/test_ad654d_internal_emitters.py tests/test_bf925_silent_guards.py tests/test_bf1020_s4_notification_replies.py tests/test_ad628i_drill_due_checker.py tests/test_ad1393_s1b_cycle_posts.py tests/test_ad1036_exogenous_mention.py tests/test_bf1020_s3_episode_sources.py -q -n 0
```

The last three are immediate consumers of the router's mention path and of `messages.py`'s episodes; they are not edited.

## 6. Implementation

### Section 1: `src/probos/ward_room/threads.py`

**P-TH-1** (`:167-179`)

SEARCH:
```python
        self._content_firewall: Any = None  # AD-529: late-bound
        self._dispatcher: Any | None = None  # AD-654d: late-bound
        self._callsign_registry: Any | None = None  # AD-654d: late-bound

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f: Late-bind social verification service."""
        self._social_verification = svc

    def attach_dispatcher(self, dispatcher: Any, callsign_registry: Any) -> None:
        """AD-654d: Late-bind dispatcher for mention TaskEvent emission."""
        self._dispatcher = dispatcher
        self._callsign_registry = callsign_registry

```
REPLACE:
```python
        self._content_firewall: Any = None  # AD-529: late-bound

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f: Late-bind social verification service."""
        self._social_verification = svc

```

**P-TH-2** (`:529-531`)

SEARCH:
```python
        """The steps of ``create_thread`` after its commit, in order: the thread-created event, the mention
        TaskEvents, the peer-repetition event, the cascade and echo checks and the two episodes. A step that raises
        ends the rest; ``create_thread`` logs it."""
```
REPLACE:
```python
        """The steps of ``create_thread`` after its commit, in order: the thread-created event, the peer-repetition
        event, the cascade and echo checks and the two episodes. A step that raises ends the rest; ``create_thread``
        logs it. BF-1055 (#2116 F1): no mention TaskEvent is sent; the router's notification delivers an @mention."""
```

**P-TH-3** (`:546-582`): delete the mention block.

SEARCH:
```python
        # AD-654d: Emit mention TaskEvent for each @mentioned agent
        mentions = extract_mentions(body)
        if mentions and self._dispatcher and self._callsign_registry:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                if resolved and resolved.get("agent_id") and resolved["agent_id"] != author_id:
                    try:
                        from probos.activation import task_event_for_agent
                        from probos.types import Priority
                        event = task_event_for_agent(
                            agent_id=resolved["agent_id"],
                            source_type="ward_room",
                            source_id=thread.id,
                            event_type="mention",
                            priority=Priority.NORMAL,
                            payload={
                                "mentioned_by": author_id,
                                "mentioned_by_callsign": author_callsign,
                                "channel_id": channel_id,
                                "body_preview": body[:200],
                            },
                            thread_id=thread.id,
                        )
                        _res = await self._dispatcher.dispatch(event)
                        if not _res.accepted:
                            # BF-810: as in ward_room/messages.py -- an unheard
                            # mention looks exactly like a declined one.
                            logger.warning(
                                "AD-654d: mention of @%s (%s) reached no agent "
                                "(rejected=%d unroutable=%d)",
                                callsign, resolved["agent_id"][:12],
                                _res.rejected, _res.unroutable,
                            )
                    except Exception:
                        logger.debug("AD-654d: mention TaskEvent emission failed", exc_info=True)

        # AD-506b: Emit peer repetition event if matches found
```
REPLACE:
```python
        # AD-506b: Emit peer repetition event if matches found
```

Keep `extract_mentions` imported: `:542` still uses it.

### Section 2: `src/probos/ward_room/messages.py`

**P-MS-1** (`:41-52`)

SEARCH:
```python
        self._content_firewall: Any = None  # AD-529: late-bound
        self._dispatcher: Any | None = None  # AD-654d: late-bound
        self._callsign_registry: Any | None = None  # AD-654d: late-bound

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f: Late-bind social verification service."""
        self._social_verification = svc

    def attach_dispatcher(self, dispatcher: Any, callsign_registry: Any) -> None:
        """AD-654d: Late-bind dispatcher for mention TaskEvent emission."""
        self._dispatcher = dispatcher
        self._callsign_registry = callsign_registry
```
REPLACE:
```python
        self._content_firewall: Any = None  # AD-529: late-bound
        self._callsign_registry: Any | None = None  # AD-453 mention links (BF-1055 D2: bound alone)

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f: Late-bind social verification service."""
        self._social_verification = svc

    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-1055 (#2116 F1, D2): late-bind the callsign registry the AD-453 mention links resolve through."""
        self._callsign_registry = callsign_registry
```

**P-MS-2** (`:273-275`)

SEARCH:
```python
        """The steps of ``create_post`` after its commit, in order: the post-created event, the mention TaskEvents,
        the peer-repetition event, the cascade and echo checks, the two episodes and the Hebbian links. A step that
        raises ends the rest; ``create_post`` logs it."""
```
REPLACE:
```python
        """The steps of ``create_post`` after its commit, in order: the post-created event, the mention resolution,
        the peer-repetition event, the cascade and echo checks, the two episodes and the Hebbian links. A step that
        raises ends the rest; ``create_post`` logs it."""
```

**P-MS-3** (`:289-330`)

SEARCH:
```python
        # AD-654d: Emit mention TaskEvent for each @mentioned agent
        # BF-925 (#1655): the ids resolved here are the ids the AD-453 block below links, so the
        # TaskEvent and the Hebbian social link name the same agent even if the recipient is replaced
        # during the dispatch's awaits; with no dispatcher there is neither a TaskEvent nor a link.
        mention_targets: list[str] = []
        mentions = extract_mentions(body)
        if mentions and self._dispatcher and self._callsign_registry:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                if resolved and resolved.get("agent_id") and resolved["agent_id"] != author_id:
                    mention_targets.append(resolved["agent_id"])
                    try:
                        from probos.activation import task_event_for_agent
                        from probos.types import Priority
                        event = task_event_for_agent(
                            agent_id=resolved["agent_id"],
                            source_type="ward_room",
                            source_id=post.id,
                            event_type="mention",
                            priority=Priority.NORMAL,
                            payload={
                                "mentioned_by": author_id,
                                "mentioned_by_callsign": author_callsign,
                                "channel_id": thread_channel_id,
                                "body_preview": body[:200],
                            },
                            thread_id=thread_id,
                        )
                        _res = await self._dispatcher.dispatch(event)
                        if not _res.accepted:
                            # BF-810: no success record here to correct, but an
                            # unheard mention is indistinguishable from an agent
                            # choosing not to answer.
                            logger.warning(
                                "AD-654d: mention of @%s (%s) reached no agent "
                                "(rejected=%d unroutable=%d)",
                                callsign, resolved["agent_id"][:12],
                                _res.rejected, _res.unroutable,
                            )
                    except Exception:
                        logger.debug("AD-654d: mention TaskEvent emission failed", exc_info=True)

        # AD-506b: Emit peer repetition event if matches found
```
REPLACE:
```python
        # BF-925 (#1655): each @mention is resolved once, here, before the awaits below, and the AD-453 block
        # links these ids, so the link names the agent the post addressed even if it is replaced meanwhile.
        # BF-1055 (#2116 F1, D1): no TaskEvent is sent for a mention; the router's notification delivers it.
        mention_targets: list[str] = []
        mentions = extract_mentions(body)
        if mentions and self._callsign_registry:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                if resolved and resolved.get("agent_id") and resolved["agent_id"] != author_id:
                    mention_targets.append(resolved["agent_id"])

        # AD-506b: Emit peer repetition event if matches found
```

**P-MS-4** (`:492-500`)

SEARCH:
```python
                # @mention connections
                # BF-925 (#1655): one link per agent the AD-654d block above dispatched a mention to, by
                # the id it resolved for that dispatch (the CallsignRegistry attach_dispatcher binds, which
                # reads the live AgentRegistry), whether or not the dispatch was accepted; resolving again
                # here could name a replacement recycled in during the dispatch's awaits. The guarded
                # _resolve_callsign_to_id never existed, so no mention was ever recorded. One reinforcement
                # per mentioned agent per post (the thread author already has the reply link); a
                # self-mention, an unknown callsign, an agent that is not alive or a post with no
                # dispatcher attached records nothing.
```
REPLACE:
```python
                # @mention connections
                # BF-925 (#1655): one link per agent the mention block above resolved, by the id it resolved
                # there (the CallsignRegistry attach_callsign_registry binds, which reads the live
                # AgentRegistry); resolving again here could name a replacement recycled in during the awaits
                # between. One reinforcement per mentioned agent per post (the thread author already has the
                # reply link); a self-mention, an unknown callsign, an agent that is not alive or a Ward Room
                # with no callsign registry bound records nothing (BF-1055 D3).
```

### Section 3: `src/probos/ward_room/service.py`

**P-SV-1** (`:187-192`)

SEARCH:
```python
    def attach_dispatcher(self, dispatcher: Any, callsign_registry: Any) -> None:
        """AD-654d: Late-bind dispatcher into message/thread stores."""
        if self._messages:
            self._messages.attach_dispatcher(dispatcher, callsign_registry)
        if self._threads:
            self._threads.attach_dispatcher(dispatcher, callsign_registry)
```
REPLACE:
```python
    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-1055 (#2116 F1, D2): late-bind the callsign registry into the message store, for the AD-453
        mention links. The Ward Room sends no TaskEvent, so it holds no dispatcher."""
        if self._messages:
            self._messages.attach_callsign_registry(callsign_registry)
```

### Section 4: `src/probos/startup/finalize.py`

**P-FN-1** (`:6044-6048`)

SEARCH:
```python
            # AD-654d: Wire dispatcher into internal emitters
            if runtime.work_item_store:
                runtime.work_item_store.attach_dispatcher(runtime.dispatcher)
            if runtime.ward_room:
                runtime.ward_room.attach_dispatcher(runtime.dispatcher, runtime.callsign_registry)
```
REPLACE:
```python
            # AD-654d: Wire dispatcher into internal emitters
            if runtime.work_item_store:
                runtime.work_item_store.attach_dispatcher(runtime.dispatcher)
            # BF-1055 (#2116 F1, D2): the Ward Room sends no mention TaskEvent; it keeps the callsign registry for
            # the AD-453 mention links, bound here where the dispatcher wiring bound it, so boot order is unchanged.
            if runtime.ward_room:
                runtime.ward_room.attach_callsign_registry(runtime.callsign_registry)
```

### Section 5: new file `tests/test_bf1055_mention_task_event.py` (P-T1)

```python
"""BF-1055 (#2116 F1): the Ward Room sends no ``mention`` TaskEvent; the router's notification delivers an @mention.

Contract: prompts/bf-1055-mention-task-event.md (D1, D2). The router cases run the real WardRoomService on tmp_path,
the real WardRoomRouter and the real CallsignRegistry, built as tests/test_ad628i_drill_due_checker.py builds them.
The intent bus stands in for IntentBus's queue arm (mesh/intent.py: ``Priority.classify``, then ``queue.enqueue``)
and puts each intent in a real AgentCognitiveQueue for its agent; the queues are not started. Tucker is a real
TrainingAgent whose cognitive lifecycle records instead of thinking. No LLM runs and no test waits on the clock.
X1-X3 also fail when a step after a create's commit raises: the stores log that and routing would still pass.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.activation import task_event_for_agent
from probos.cognitive.queue import AgentCognitiveQueue
from probos.cognitive.training_officer import TrainingAgent
from probos.config import SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.types import DispatchAdmission, Priority
from probos.ward_room.messages import MessageStore
from probos.ward_room.service import WardRoomService
from probos.ward_room.threads import ThreadManager
from probos.ward_room_router import WardRoomRouter

_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


async def _crew(tmp_path: Path) -> SimpleNamespace:
    """The real Ward Room, router and callsign registry; Tucker (real TrainingAgent) and O'Brien share a channel."""
    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    _STARTED.append(ward_room)
    officer = TrainingAgent(pool="training_officer", llm_client=MagicMock(), runtime=None)
    lifecycle = AsyncMock(return_value=MagicMock(name="result"))
    officer._run_cognitive_lifecycle = lifecycle  # records that cognition would start
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    obrien = SimpleNamespace(
        id="obrien-0000000000000", agent_type="operations_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    agents = [tucker, obrien]
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    queues = {a.id: AgentCognitiveQueue(agent_id=a.id, handler=a.handle_intent) for a in agents}
    sent: list[Any] = []

    async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
        sent.append(intent)
        priority = Priority.classify(
            intent=intent.intent,
            is_captain=intent.params.get("is_captain", False),
            was_mentioned=intent.params.get("was_mentioned", False),
        )
        return DispatchAdmission(queues[intent.target_agent_id].enqueue(intent, priority), route="queue")

    bus = MagicMock()
    bus.dispatch_async = dispatch_async
    ward_room.attach_callsign_registry(callsigns)  # as startup/finalize.py does (D2)
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(), notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    assert channel is not None  # made by WardRoomService.start
    for agent in agents:
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, events=events, sent=sent, queues=queues, lifecycle=lifecycle,
        officer=officer, tucker=tucker, obrien=obrien, channel=channel,
    )


async def _route(crew: SimpleNamespace) -> None:
    """Route every recorded thread or post event through the real router, then forget them."""
    for event_type, data in list(crew.events):
        if event_type in ("ward_room_thread_created", "ward_room_post_created"):
            await crew.router.route_event(event_type, data)
    crew.events.clear()


def _emitted(crew: SimpleNamespace, event_type: str) -> list[dict[str, Any]]:
    return [data for name, data in crew.events if name == event_type]


def _assert_no_post_commit_failure(caplog: pytest.LogCaptureFixture) -> None:
    """create_thread and create_post catch a raise in the steps after their commit and log a WARNING (#1969 F1,
    #2089 A2), after the created event is emitted, so routing still works. A restored emitter body raises there
    before it reaches task_event_for_agent; this check is what fails it (BF-1055 review round 1, B1)."""
    failures = [
        (r.name, r.getMessage()) for r in caplog.records
        if r.name.startswith("probos.ward_room.") and r.levelno >= logging.WARNING
    ]
    assert failures == []
    assert not [r for r in caplog.records if "AD-654d: mention" in r.getMessage()]


async def _assert_one_notice_wakes_tucker(crew: SimpleNamespace) -> None:
    assert [(i.intent, i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent] == [
        ("ward_room_notification", crew.tucker.id, True),
    ]
    assert crew.queues[crew.tucker.id].pending_count() == 1
    assert crew.queues[crew.obrien.id].pending_count() == 0
    await crew.officer.handle_intent(crew.sent[0])
    assert crew.lifecycle.await_count == 1  # the router's notice is the delivery, and it starts cognition


def test_the_ward_room_has_no_dispatcher_seam() -> None:
    """D2: the Ward Room cannot send a TaskEvent; it keeps only the callsign registry."""
    for cls in (WardRoomService, MessageStore, ThreadManager):
        assert not hasattr(cls, "attach_dispatcher"), cls.__name__
    assert callable(WardRoomService.attach_callsign_registry)
    assert callable(MessageStore.attach_callsign_registry)


async def test_a_captain_post_mention_reaches_the_agent_once_through_the_router(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    crew = await _crew(tmp_path)
    thread = await crew.ward_room.create_thread(
        crew.channel.id, "captain", "Coolant readings", "Post each loop's reading below.", author_callsign="Captain",
    )
    crew.events.clear()  # the opening names nobody; only the post is routed
    with caplog.at_level(logging.DEBUG), patch(
        "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
    ) as built:
        caplog.clear()  # only the create and the route below are judged
        await crew.ward_room.create_post(
            thread.id, "captain", "@Tucker which loop is above 140 C?", author_callsign="Captain",
        )
        assert [d["mentions"] for d in _emitted(crew, "ward_room_post_created")] == [["Tucker"]]  # premise
        await _route(crew)
    assert built.call_count == 0  # D1: no mention TaskEvent
    _assert_no_post_commit_failure(caplog)
    await _assert_one_notice_wakes_tucker(crew)


async def test_a_thread_mention_reaches_the_agent_once_through_the_router(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    crew = await _crew(tmp_path)
    with caplog.at_level(logging.DEBUG), patch(
        "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
    ) as built:
        caplog.clear()  # only the create and the route below are judged
        await crew.ward_room.create_thread(
            crew.channel.id, "captain", "Loop check", "@Tucker read the loop report.", author_callsign="Captain",
        )
        [created] = _emitted(crew, "ward_room_thread_created")
        assert (created["mentions"], created["thread_mode"]) == (["Tucker"], "discuss")  # premise
        await _route(crew)
    assert built.call_count == 0  # D1: no mention TaskEvent
    _assert_no_post_commit_failure(caplog)
    await _assert_one_notice_wakes_tucker(crew)


async def test_a_mention_in_an_inform_thread_reaches_nobody(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """D1 and AD-424: an inform thread notifies no agent, a named one included."""
    crew = await _crew(tmp_path)
    with caplog.at_level(logging.DEBUG), patch(
        "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
    ) as built:
        caplog.clear()  # only the create and the route below are judged
        await crew.ward_room.create_thread(
            crew.channel.id, "captain", "Notice", "@Tucker for the record.", author_callsign="Captain",
            thread_mode="inform",
        )
        [created] = _emitted(crew, "ward_room_thread_created")
        assert (created["mentions"], created["thread_mode"]) == (["Tucker"], "inform")  # premise
        await _route(crew)
    assert built.call_count == 0
    _assert_no_post_commit_failure(caplog)
    assert crew.sent == []
    assert crew.queues[crew.tucker.id].pending_count() == 0
    assert crew.lifecycle.await_count == 0
```

Builder notes for P-T1: `route_event` is the router's public entry (`ward_room_router.py:425`). `test_ad628i` calls `route_event_coalesced` for thread events. Use `route_event` here, so that a post is not held by the coalescing timer. If `TrainingAgent.handle_intent` for a Captain-authored notice does not reach the lifecycle (X1/X2 `await_count`), stop and report. Do not loosen the assertion: `test_ad628i:503-504` reaches it for a Ship's Computer notice. If `_assert_no_post_commit_failure` fails on this change (a `probos.ward_room.*` WARNING during a create or route that is not a restored emitter), stop and report the record: a step after the commit is failing in this setup, which is a finding, not a reason to narrow the filter.

### Section 6: `tests/test_ad654d_internal_emitters.py`

**P-T2**: replace the whole `TestWardRoomMention` class (`:673-813`, from the `# 4) Ward Room @mention` comment line through the end of `test_mention_no_dispatcher`) with:

```python
# 4) Ward Room @mention -- no TaskEvent (BF-1055)
# ───────────────────────────────────────────────────────────────────────────

class TestWardRoomMention:
    """BF-1055 (#2116 F1, D1 of prompts/bf-1055-mention-task-event.md): the Ward Room sends no ``mention``
    TaskEvent. AD-654d's emitter was dropped by the repository's default catalog (no ``_handled_intents`` and no
    repository skill lists ``mention``; the contract's section 1 states the scope), and the router's ``ward_room_notification`` is an @mention's delivery. These cases held the emission; each now
    holds that nothing is built, with the emitted ``mentions`` as premise."""

    @pytest.fixture
    async def ward_room(self, tmp_path):
        from probos.ward_room.service import WardRoomService
        emit = MagicMock()
        svc = WardRoomService(db_path=str(tmp_path / "wardroom.db"), emit_event=emit)
        await svc.start()
        yield SimpleNamespace(svc=svc, emit=emit)
        await svc.stop()

    @staticmethod
    def _mentions(emit: MagicMock, event_type: str) -> list[list[str]]:
        return [
            c.args[1]["mentions"] for c in emit.call_args_list
            if getattr(c.args[0], "value", c.args[0]) == event_type
        ]

    @pytest.mark.asyncio
    async def test_a_post_mention_builds_no_taskevent(self, ward_room):
        """Was test_mention_emits_taskevent (AD-654d)."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))
        ch = await ward_room.svc.create_channel("test", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "Test Thread", "Initial body", author_callsign="Author")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_post(thread.id, "agent-author", "Hey @Reed check this out", author_callsign="Author")
        assert self._mentions(ward_room.emit, "ward_room_post_created") == [["Reed"]]  # premise
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_a_post_naming_two_agents_builds_no_taskevent(self, ward_room):
        """Was test_mention_multiple_agents (AD-654d)."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed", "Atlas": "agent-atlas"}))
        ch = await ward_room.svc.create_channel("test2", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "Multi Thread", "body", author_callsign="Author")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_post(thread.id, "agent-author", "Hey @Reed and @Atlas", author_callsign="Author")
        assert self._mentions(ward_room.emit, "ward_room_post_created") == [["Reed", "Atlas"]]  # premise
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_a_self_mention_builds_no_taskevent(self, ward_room):
        """Was test_mention_self_excluded (AD-654d)."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({"Author": "agent-author"}))
        ch = await ward_room.svc.create_channel("test3", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "Self Thread", "body", author_callsign="Author")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_post(thread.id, "agent-author", "I'm @Author talking to myself", author_callsign="Author")
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_an_unknown_mention_builds_no_taskevent(self, ward_room):
        """Was test_mention_unknown_callsign_skipped (AD-654d): no crash, nothing built."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({}))
        ch = await ward_room.svc.create_channel("test4", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "Unknown Thread", "body", author_callsign="Author")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_post(thread.id, "agent-author", "Hey @Nobody are you there?", author_callsign="Author")
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_a_thread_mention_builds_no_taskevent(self, ward_room):
        """Was test_mention_thread_creation (AD-654d)."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))
        ch = await ward_room.svc.create_channel("test5", "department", "system")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_thread(ch.id, "agent-author", "Attention @Reed", "Please review this @Reed", author_callsign="Author")
        assert self._mentions(ward_room.emit, "ward_room_thread_created") == [["Reed"]]  # premise: the body names Reed
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_mention_no_registry(self, ward_room):
        """Was test_mention_no_dispatcher (AD-654d): with nothing bound, a mention still stores the thread."""
        ch = await ward_room.svc.create_channel("test6", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "No Dispatch", "@Reed ignored", author_callsign="Author")
        assert thread.title == "No Dispatch"
```

Check that `task_event_for_agent`, `patch` and `SimpleNamespace` are imported at the top of the file (`:19`, `:20`, `:24`; they are on the base read). Keep `TaskEvent` and `Priority` imported if other tests still use them; let ruff decide.

**P-T3**: replace `test_ward_room_post_reports_an_unheard_mention` and `test_ward_room_thread_reports_an_unheard_mention` (`:946-1001`) with:

```python
    async def test_ward_room_post_sends_no_mention_to_go_unheard(self, tmp_path, caplog):
        """BF-1055 (D1): BF-810's warning reported a mention TaskEvent nobody accepted. No such event is sent
        now, so a post that names an agent builds nothing and warns about nothing."""
        from probos.ward_room.service import WardRoomService

        svc = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=MagicMock())
        await svc.start()
        try:
            svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))
            ch = await svc.create_channel("test", "department", "system")
            thread = await svc.create_thread(ch.id, "agent-author", "T", "body", author_callsign="Author")
            with caplog.at_level(logging.WARNING), patch(
                "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
            ) as built:
                await svc.create_post(thread.id, "agent-author", "Hey @Reed look", author_callsign="Author")
            assert built.call_count == 0
            assert not [r for r in caplog.records if "reached no agent" in r.getMessage()]
        finally:
            await svc.stop()

    async def test_ward_room_thread_sends_no_mention_to_go_unheard(self, tmp_path, caplog):
        """BF-1055 (D1): as the post case, for a thread that names an agent."""
        from probos.ward_room.service import WardRoomService

        svc = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=MagicMock())
        await svc.start()
        try:
            svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))
            ch = await svc.create_channel("test", "department", "system")
            with caplog.at_level(logging.WARNING), patch(
                "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
            ) as built:
                await svc.create_thread(ch.id, "agent-author", "T", "Hey @Reed look", author_callsign="Author")
            assert built.call_count == 0
            assert not [r for r in caplog.records if "reached no agent" in r.getMessage()]
        finally:
            await svc.stop()
```

In `test_an_accepted_notification_warns_about_nothing` (`:1010-1012`), SEARCH:
```python
            svc.attach_dispatcher(
                _make_dispatcher(), _make_callsign_registry({"Reed": "agent-reed"})
            )
```
REPLACE:
```python
            svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))  # BF-1055 D2
```

### Section 7: `tests/test_bf925_silent_guards.py` (P-T4)

SEARCH (`:144-169`, the two dispatcher stand-ins):
```python
class _AcceptingDispatcher:
    """Stands for AD-654d's dispatcher, which attach_dispatcher binds with the CallsignRegistry.

    It masks only the mention TaskEvent's delivery, which BF-925 does not change; the Hebbian write
    F11 adds links the ids resolved for the dispatch, whatever the dispatch returns (A2).
    """

    async def dispatch(self, event: Any) -> Any:
        return SimpleNamespace(accepted=True, rejected=0, unroutable=0)


class _RecordingDispatcher(_AcceptingDispatcher):
    """An accepting dispatcher that records each TaskEvent and can run one step during the dispatch.

    ``during`` stands for what the real dispatcher's awaits let happen meanwhile (an agent recycled).
    """

    def __init__(self, during: Any = None) -> None:
        self.events: list[Any] = []
        self._during = during

    async def dispatch(self, event: Any) -> Any:
        self.events.append(event)
        if self._during is not None:
            await self._during()
        return await super().dispatch(event)
```
REPLACE:
```python
class _EpisodeHook:
    """Stands for episodic memory: ``store`` keeps each episode and runs ``during`` once, at the next store.

    BF-1055 removed the mention dispatch whose awaits A2 used to recycle an agent in. The reply episode's store
    (ward_room/messages.py, AD-430a) is an await between the mention block and the Hebbian links that a test
    reaches through a public constructor argument, so ``during`` stands there for an agent recycled meanwhile.
    """

    def __init__(self) -> None:
        self.stored: list[Any] = []
        self.during: Any = None

    async def store(self, episode: Any) -> None:
        self.stored.append(episode)
        if self.during is not None:
            during, self.during = self.during, None
            await during()
```

In the fixture, SEARCH (`:186-199`):
```python
    router = HebbianRouter()
    service = WardRoomService(db_path=str(tmp_path / "ward_room.db"), hebbian_router=router)
```
REPLACE:
```python
    router = HebbianRouter()
    episodes = _EpisodeHook()
    service = WardRoomService(db_path=str(tmp_path / "ward_room.db"), hebbian_router=router, episodic_memory=episodes)
```
SEARCH:
```python
    service.attach_dispatcher(_AcceptingDispatcher(), callsigns)  # as startup/finalize.py does
```
REPLACE:
```python
    service.attach_callsign_registry(callsigns)  # as startup/finalize.py does (BF-1055 D2)
```
SEARCH:
```python
        yield SimpleNamespace(service=service, router=router, registry=registry, callsigns=callsigns, thread_id=thread.id)
```
REPLACE:
```python
        yield SimpleNamespace(
            service=service, router=router, registry=registry, callsigns=callsigns, thread_id=thread.id,
            episodes=episodes,
        )
```

Replace the two tests at `:226-256` (from `async def test_the_link_goes_to_the_agent_the_mention_was_dispatched_to` through the end of `test_no_link_without_a_dispatcher_even_with_a_resolver`) with:

```python
async def test_the_link_goes_to_the_agent_the_mention_resolved_to(ward_room: Any) -> None:
    """A2 (BF-925 round-1 review), kept by BF-1055: the recipient is recycled after the mention block resolved
    it (stopped, unregistered, a new agent of its callsign registered), during the reply episode's store. The
    link names the agent the mention resolved to; resolving again would link the replacement (BF-925 D3: one id
    per mention). Was test_the_link_goes_to_the_agent_the_mention_was_dispatched_to."""

    async def replace_bones() -> None:
        bones = ward_room.registry.get("bones-1")
        bones.is_alive = False
        await ward_room.registry.unregister("bones-1")
        await ward_room.registry.register(
            SimpleNamespace(id="bones-2", agent_type="medical_officer", pool="medical_officer", is_alive=True)
        )

    ward_room.episodes.during = replace_bones
    await ward_room.service.create_post(ward_room.thread_id, "author-1", "@Bones please check the scan", author_callsign="Avery")
    # premises, asserted here and not inside the store (create_post catches an exception raised there): the
    # reply's episode was stored, so the recycle ran between the mention block and the links, and a later
    # resolve names the replacement
    assert ward_room.episodes.during is None
    assert any("[Ward Room reply]" in episode.user_input for episode in ward_room.episodes.stored)
    assert ward_room.callsigns.resolve("Bones")["agent_id"] == "bones-2"
    assert _social(ward_room.router, "author-1", "bones-1") == pytest.approx(0.05)
    assert _social(ward_room.router, "author-1", "bones-2") == 0.0


async def test_no_link_without_a_resolver(ward_room: Any) -> None:
    """BF-1055 D3: the mention link needs only the callsign registry; with none bound, a mention records no link
    and the reply link still holds. Was test_no_link_without_a_dispatcher_even_with_a_resolver: the Ward Room no
    longer holds a dispatcher (D2), and startup/finalize.py binds the registry where it bound both."""
    ward_room.service.attach_callsign_registry(None)
    await ward_room.service.create_post(ward_room.thread_id, "author-1", "@Bones please check the scan", author_callsign="Avery")
    social = {key for key in ward_room.router.all_weights_typed() if key[2] == REL_SOCIAL}
    assert social == {("author-1", "thea-1", REL_SOCIAL)}  # only the reply link
```

### Section 8: `tests/test_bf1020_s4_notification_replies.py` (P-T5)

SEARCH (`:6`):
```python
distinct times. The mention test runs the real Ward Room, the real Dispatcher and a real TrainingAgent. No LLM runs
```
REPLACE:
```python
distinct times. The mention test runs the real Ward Room and a real TrainingAgent (BF-1055). No LLM runs
```
Delete `from probos.activation.dispatcher import Dispatcher` (`:23`) and the `_Queue` class (`:64-72` and the two blank lines after it). Both are used only by the test below (A6). Add `from unittest.mock import patch` to the existing `unittest.mock` import (`:18`: `from unittest.mock import AsyncMock, MagicMock, patch`) and `from probos.activation import task_event_for_agent` in the `probos` import group.

Replace `test_a_mention_preview_is_carried_to_no_prompt` (`:250-277`) with:

```python
async def test_a_mention_preview_is_carried_to_no_prompt(tmp_path: Path) -> None:
    """BF-1055 (#2116 F1, D1): the Ward Room sends no ``mention`` TaskEvent, so the 200-character ``body_preview``
    it carried is built nowhere and reaches no prompt. Before BF-1055 this test held that the preview rode in a
    ``mention`` intent the agent dropped (handle_intent returned None). tests/test_bf1055_mention_task_event.py
    holds the delivery an @mention has now."""
    officer = TrainingAgent(pool="training_officer", llm_client=MagicMock(), runtime=None)
    lifecycle = AsyncMock()
    officer._run_cognitive_lifecycle = lifecycle  # records whether cognition would start
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(_registry([tucker]))
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ward_room.start()
    _STARTED.append(ward_room)
    ward_room.attach_callsign_registry(callsigns)
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    body = "@Tucker read the whole report. " + "Loop data follows. " * 40

    with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
        await ward_room.create_thread(channel.id, "captain", "Long report", body, author_callsign="Captain")

    assert built.call_count == 0
    lifecycle.assert_not_awaited()
```

### Section 9: `tests/test_ad628i_drill_due_checker.py` (P-T6)

SEARCH (`:166`):
```python
    records every intent and admits it; a recording dispatcher stands for the Ward Room's mention dispatch. Every
```
REPLACE:
```python
    records every intent and admits it; the Ward Room keeps the callsign registry (BF-1055: no mention TaskEvent). Every
```
SEARCH (`:206-208`):
```python
    dispatcher = MagicMock()
    dispatcher.dispatch = AsyncMock()
    ward_room.attach_dispatcher(dispatcher, callsigns)
```
REPLACE:
```python
    ward_room.attach_callsign_registry(callsigns)  # as startup/finalize.py does (BF-1055 D2)
```
SEARCH (`:223`):
```python
        dispatcher=dispatcher, lifecycle=lifecycle, officer=officer, tucker=tucker, obrien=obrien, forge=forge,
```
REPLACE:
```python
        lifecycle=lifecycle, officer=officer, tucker=tucker, obrien=obrien, forge=forge,
```
SEARCH (`:499`):
```python
        crew.dispatcher.dispatch.assert_not_awaited()  # the thread names nobody: no mention dispatch
```
REPLACE:
```python
        assert "@" not in thread.body  # the thread names nobody (BF-1055: no mention dispatch exists to assert on)
```
SEARCH (`:529`):
```python
        crew.dispatcher.dispatch.assert_not_awaited()
```
REPLACE:
```python
        assert [i.intent for i in crew.sent] == ["ward_room_notification"]  # BF-1055: the notice is the only intent
```

## 7. Mutation table (to execute; not run)

Anchors are on the post-change files. The campaign runs the focused command's files; SV1 also runs over the four `finalize_startup` callers and `tests/test_finalize.py` (A7). H-ids are in `tests/test_bf925_silent_guards.py`, the others in `tests/test_bf1055_mention_task_event.py`.

| # | Mutant (anchor -> replacement) | Killed by |
|---|---|---|
| M1 | `messages.py`: `        if mentions and self._callsign_registry:` -> `        if False:` | H1 `test_a_mention_records_a_social_link_to_the_mentioned_agent`, H4 `test_the_link_goes_to_the_agent_the_mention_resolved_to` |
| M2 | `messages.py`: `        if mentions and self._callsign_registry:` -> `        if mentions:` | H5 `test_no_link_without_a_resolver` (`None.resolve` raises, `create_post` logs it and the reply link is never written) |
| M3 | `messages.py`: `                if resolved and resolved.get("agent_id") and resolved["agent_id"] != author_id:` -> `                if resolved and resolved.get("agent_id"):` | H3 `test_no_link_for_oneself_an_unknown_callsign_or_an_agent_that_is_not_alive` |
| M4 | `messages.py`: `                    for mid in mention_targets:` -> `                    for mid in [r["agent_id"] for r in map(self._callsign_registry.resolve, extract_mentions(body)) if r and r.get("agent_id") and r["agent_id"] != author_id]:` | H4 |
| M5 | `messages.py`: `        self._callsign_registry = callsign_registry` -> `        self._callsign_registry = None` | H1, H4 |
| M6 | `service.py`: `            self._messages.attach_callsign_registry(callsign_registry)` -> `            pass` | H1, H4 |
| M7 | `service.py`: `    def attach_callsign_registry(self, callsign_registry: Any) -> None:` -> `    def attach_dispatcher(self, callsign_registry: Any) -> None:` | S1 `test_the_ward_room_has_no_dispatcher_seam`, X1, X2, X3 (fixture `AttributeError`) |
| M8 | `ward_room_router.py` (unchanged code; shows the AD-424 pin bites): `        if thread_mode == "inform":` -> `        if thread_mode == "inform-never":` | X3 `test_a_mention_in_an_inform_thread_reaches_nobody` |
| M9 | `ward_room_router.py` (unchanged code): `                    "was_mentioned": agent_id in mentioned_agent_ids,` -> `                    "was_mentioned": False,` | X1, X2 |
| M10 | `threads.py` (the base thread emitter's guard put back, B1): `        # AD-506b: Emit peer repetition event if matches found` -> `        if extract_mentions(body) and self._dispatcher: pass` | X2 `test_a_thread_mention_reaches_the_agent_once_through_the_router`, X3 `test_a_mention_in_an_inform_thread_reaches_nobody`, both by `_assert_no_post_commit_failure` only (`task_event_for_agent` is never reached and routing still passes) |
| M11 | `messages.py` (the base post emitter's guard put back, B1): `        if mentions and self._callsign_registry:` -> `        if mentions and self._dispatcher and self._callsign_registry:` | X1 `test_a_captain_post_mention_reaches_the_agent_once_through_the_router` by `_assert_no_post_commit_failure`; also H1, H4 (the raise skips the links) |

**Survivors by design:**
- SV1, `finalize.py`: `                runtime.ward_room.attach_callsign_registry(runtime.callsign_registry)` -> `                pass`. Expected to survive: by search, no test names the binding (A7), and the line is inside `finalize_startup`, which four test files call with stand-in runtimes. Search does not show whether those calls reach the line; the campaign runs SV1 over them and records the result. If no listed test fails, record "no test fails when the line is removed" with the files run; if one fails, move SV1 into the table with that test. Either way the line is also held by review and by live check step 3.
- SV2: the docstring and comment edits (P-TH-2, P-MS-2, P-MS-4).
- Re-adding a whole emitter body is not a one-line mutant. M10 and M11 put back the line where a restored body fails on this change (its `self._dispatcher` guard), and the restoration check in section 9, criterion 5, puts back both whole bodies. Both are caught by X1-X3's `_assert_no_post_commit_failure`. An emitter re-added together with its dispatcher seam is caught by S1 and by the `task_event_for_agent` patch in X1-X3, P-T2, P-T3 and P-T5.

## 8. What This Does NOT Change

- The router: targeting, caps, AD-424's `inform` skip, the notice's params and context.
- `move_required`, `task_assigned`, `task_handoff` and `work_item_assigned` TaskEvents and `WorkItemStore.attach_dispatcher` (blind spot 1).
- The Dispatcher, the cognitive queue, `CognitiveAgent.handle_intent`.
- The `mentions` key of the created events, and `drill_due_checker.py`'s `(at)` rewrite and notice.
- AD-1036 (exogenous mention) and attention: both are fed by the router's `was_mentioned`.
- #2116 F2 (`max_responders` at thread creation): independent.
- `docs/research/universal-agent-activation-research.md` (a research note; blind spot 6).

## 9. Acceptance Criteria

1. Under `src/`, Grep for `event_type="mention"` and `attach_dispatcher(dispatcher, callsign_registry)` finds nothing. Grep for `attach_dispatcher` finds only `workforce.py` and the `work_item_store` call in `finalize.py`.
2. The focused command (section 5) passes at `-n 0`, with the 4 new tests and the 12 updated functions present and none skipped.
3. Each updated test carries its reason inline. No test is deleted or skipped.
4. `ruff check` on the changed files is clean (no unused import is left behind: `Dispatcher` in `test_bf1020_s4`, anything in `test_ad654d`).
5. The mutation table is executed: M1-M11 killed by the named tests, with SV1 and SV2 the only survivors (SV1's result recorded as section 7 says). The restoration check fails: with the base's `_after_thread_commit` and `_after_post_commit` mention blocks put back and this change's `__init__` and attach methods kept, X1, X2 and X3 each fail.
6. PROGRESS.md and DECISIONS.md carry the entries in section 14, and `scripts/gen_ad_ledger.py --check` passes.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-13, base `232696b83994bae02c44bebce9d4757148e2e01e`)

```
Grep '"mention"' src/                          -> messages.py:307, threads.py:559 (event_type=); working_memory.py:143,
                                                  cycle_cause.py:119, attention_faculty.py:77, chat_facilitator.py:298,
                                                  cognitive_agent.py:3194 (router path / unrelated)
Read threads.py:528-581                          _after_thread_commit; :542 "mentions": extract_mentions(body); :546-580 block
Read threads.py:164-178                          :168 _dispatcher, :169 _callsign_registry, :175 attach_dispatcher
Read messages.py:41-52                           :42 _dispatcher, :43 _callsign_registry, :49 attach_dispatcher
Read messages.py:270-330                         :285 mentions; :293 mention_targets; :295 guard; :317 dispatch; :322 warning
Read messages.py:471-517                         :501 if mention_targets; :503 for mid in mention_targets
Read messages.py:354-418                         :354 _check_cascade_risk, :357 _check_echo_trace, :418 episodic store
Read service.py:187-192                          attach_dispatcher fans out to _messages and _threads
Read service.py:52-58                            WardRoomService(db_path, emit_event, episodic_memory, ontology, hebbian_router, ...)
Read finalize.py:6025-6048                       Dispatcher(get_queue=_intent_bus._get_agent_queue); :6048 ward_room.attach_dispatcher
Read dispatcher.py:234-252                       _to_intent_message: intent=event.event_type
Read dispatcher.py:126-143                       queue.enqueue(intent, event.priority)
Read cognitive_agent.py:8330-8411                :8334-8337 is_direct tuple; :8388-8411 return None
Read queue.py:83-202                             :65 _DEFAULT_MAX_QUEUE_SIZE = 50; :133-169 shed/refuse; pending_count :204
Read types.py:155-179                            Priority.classify(*, intent, is_captain, was_mentioned)
Grep 'Priority.classify(' src/                    mesh/intent.py:1680-1685 then enqueue(js_msg=None)
Read ward_room_router.py:425-494                 route_event; :492-494 inform -> return
Read ward_room_router.py:631-638, :751-771       mentioned_agent_ids; notice params incl. was_mentioned
Read ward_room_router.py:968-987                 find_targets: BF-016a Captain mentions -> only those
Read ward_room_router.py:1309-1316               bridge alert thread, body=alert.detail, thread_mode="inform"
Read drill_due_checker.py:329-406                notice_intent; inform thread; "@" -> "(at)"
Read decisions-era-4-evolution.md:730            AD-424 INFORM: no ward_room_notification
Read prompts/archive/ad-654d-internal-event-emitters.md :340-343, :416, :453   intent: additive; both processed; no handler
Read docs/research/universal-agent-activation-research.md:113   UAAA note on a mention TaskEvent
Read oracle_service.py:526                       def attach_callsign_registry(self, callsign_registry: Any) -> None:
Read protocols.py:47-49                          _emit -> self._emit_event(event_type, data)
Read episodic.py:1997-2007                       should_store: "[Ward Room reply]" -> True
Read tests/test_ad628i_drill_due_checker.py:161-225, :486-530
Read tests/test_bf1020_s4_notification_replies.py:1-80, :250-277
Read tests/test_bf925_silent_guards.py:140-257
Read tests/test_ad654d_internal_emitters.py:33-60, :673-813, :940-1028
git ls-files --eol (10 files)                    all i/lf w/crlf

Revision 1 (re-read on main bdc031d8, whose ward_room, queue and finalize lines match the base read):
Read threads.py:522-526                          create_thread: except Exception -> logger.warning("Ward Room thread %s is
                                                  stored; a step after its commit failed")
Read messages.py:264-268                         create_post: the same, "Ward Room post %s is stored; ..."
Grep 'logger = |getLogger' src/probos/ward_room  logging.getLogger(__name__) in threads.py:17, messages.py:19, service.py:38
Grep 'STORE_LOGGERS' tests/test_issue1969_ward_room_write_receipt.py
                                                  :39 {"thread": "probos.ward_room.threads", "post": "probos.ward_room.messages"};
                                                  :41 ROUTER_LOGGER = "probos.ward_room_router"
Grep 'logger\.(warning|error|exception|critical)' src/probos/ward_room
                                                  9 sites: the two post-commit catches, the two BF-810 mention warnings
                                                  (removed here), threads.py:1085 prune, service.py:105 WAL (at start(),
                                                  before the cleared window), lookup.py:334,369,641 (archive and grounding)
Grep 'propagate\s*=\s*False|disable_existing_loggers|logging\.disable' src/ tests/conftest.py pyproject.toml -> none
Grep 'AD-506b: Emit peer repetition event if matches found' src/probos/ward_room
                                                  messages.py:331, threads.py:582: one per file (M10's anchor)
Read threads.py:532                              body = thread.body is a local of _after_thread_commit (M10's replacement)
Read queue.py:133-146                            :134 comment "oldest"; :139-145 max(..., key=(_PRIORITY_ORDER, enqueued_at)):
                                                  the newest of the lowest priority
Grep '^(async )?def ' src/probos/startup/finalize.py
                                                  :4484 finalize_startup is the last top-level def before :6044, so the
                                                  Ward Room binding runs only inside finalize_startup
```

## 11. Absence Verified (2026-12-13)

```
A1 CLAIM: no _handled_intents in src/ lists "mention"
   RUN:   Grep '_handled_intents\s*(:|=)' src/  (62 hits) ; Grep '"mention"' src/ ; Grep "'mention'" src/
   FOUND: no set holds "mention"; the 7 '"mention"' hits are the router path or unrelated (section 10); "'mention'" none
   HOLDS: yes. Multi-line sets (counselor.py:508, training_officer.py:90, yeoman.py:136) have no "mention" line either.
A2 CLAIM: no repository skill lists "mention" as an intent
   RUN:   Glob config/skills/*/SKILL.md (4 files) ; Grep 'intents?:' -i -A3 ; Grep 'mention' config/skills
   FOUND: probos-intents = "direct_message,ward_room_notification,proactive_think" | "proactive_think" (x2) |
          "proactive_think,ward_room_notification"; 'mention' no match
   HOLDS: yes for the repository (catalog dir: communication.py:756 config/skills). The catalog's DB in the live
          data dir was not read (blind spot 2).
A3 CLAIM: no added skill is named "mention" (add_skill puts descriptor.name in _handled_intents, cognitive_agent.py:8496)
   RUN:   Grep '"mention"' and "'mention'" src/   FOUND: no skill descriptor   HOLDS: yes
A4 CLAIM: nothing in src/ or ui/src/ consumes a mention TaskEvent by its type
   RUN:   Grep 'task_event_dispatched|TASK_EVENT_DISPATCHED' src/ ui/src/
   FOUND: dispatcher.py:214 (producer), events.py:431 (enum), event_persistence.py:414 (grandfathered list)
   HOLDS: yes; no reader filters event_type "mention"
A5 CLAIM: ThreadManager uses _dispatcher / _callsign_registry only for the mention event
   RUN:   Grep '_dispatcher|_callsign_registry' src/probos/ward_room
   FOUND: threads.py:168,169,175-178 (binding), :548,:550,:569 (the mention block); messages.py:42,43,49-52,295,297,317
   HOLDS: yes
A6 CLAIM: these are every attach_dispatcher call on the Ward Room
   RUN:   Grep 'attach_dispatcher\(' src/ tests/
   FOUND: Ward Room: finalize.py:6048; service.py:190,192; test_ad628i:208; test_bf1020_s4:268; test_bf925:195,240,253;
          test_ad654d:693,720,745,766,787,952,982,1010. Others: workforce.py:2838, finalize.py:6046,
          test_ad1187:1969,2027, test_ad654d:606,624,656,930 (WorkItemStore; untouched)
   HOLDS: yes; every Ward Room site is edited or removed in section 6. Dispatcher and _Queue in test_bf1020_s4 are
          used only at :262 and :261 (Grep '_Queue\b|Dispatcher').
A7 CLAIM: no test names finalize's Ward Room binding; whether a test executes it is decided by running SV1
          (revision 1, B2: the first draft said "no test runs it" and "none of A6's tests imports finalize"; both false)
   RUN:   Grep 'startup\.finalize|finalize_startup\(' tests/ ; then over the finalize_startup callers below:
          Grep 'attach_dispatcher|attach_callsign_registry|callsign_registry' and Grep 'ward_room' (count)
   FOUND: the binding is inside finalize_startup (finalize.py:4484, section 10). Many test files import from
          probos.startup.finalize; outside the callers below, the hits import named helpers, import the module for an
          AST read or in a subprocess (test_ad1286_wiring.py:42,146), or scan source (test_ad1270a:347-366,
          test_bf908_crew_scope_token.py:951), among them A6's test_ad654d_internal_emitters.py:176,199 (make_cognitive_queue_rehydrator) and :255,308
          (the module, then exec of AST slices: the recreation_registry statements :255-282 and _on_game_completed
          :308-327), and test_finalize.py:10 (_wire_tiered_knowledge_loader). Four files call finalize_startup
          itself, 7 call sites: test_ad1270a_startup_receipts.py:531, test_ad641d_deliberation.py:320,
          test_bf235_stale_identity_cache.py:122, test_new_crew_auto_welcome.py:225,301,367,430. None of the four
          names attach_dispatcher or attach_callsign_registry; they set runtime.callsign_registry = None
          (test_ad1270a:435, test_ad641d:293, test_new_crew_auto_welcome:203,279,345,408) or a MagicMock
          (test_bf235:191); each mentions ward_room (10, 22, 1 and 23 hits in the order above).
   HOLDS: by search, no test asserts the binding. Search does not show whether those finalize_startup calls reach
          :6044-6048; the campaign runs SV1 over the four callers, test_finalize.py and the focused files and
          records the measured result (section 7).
A8 CLAIM: no test reads the mention lines by source
   RUN:   Grep 'ward_room[/\\.](messages|threads)\.py|getsource\((messages|threads|MessageStore|ThreadManager)' tests/
   FOUND: store/file-write census keyed by function name; getsource(ThreadManager.get_posts_by_author) only
   HOLDS: yes; no ?raw test pins the removed lines
A9 CLAIM: task_assigned / task_handoff / work_item_assigned are also handled by no CognitiveAgent (blind spot 1)
   RUN:   Grep 'task_assigned|task_handoff' src/ ; Grep '"work_item_assigned"' src/
   FOUND: proactive.py:3917, :4008 (emitters only); workforce.py:11415 (emitter), events.py:107, ws_event_stream.py:69
   HOLDS: yes by search; not probed
A10 CLAIM: roadmap.md's Bug Tracker carries no recent BF rows
   RUN:   Grep 'BF-105[0-4]' docs/development/roadmap.md ; Grep 'BF-1034|BF-1052' docs/development
   FOUND: none   HOLDS: yes; recent BFs update PROGRESS.md and DECISIONS.md only, and this one follows them
```

## 12. Check again at build time

On the build head, re-open: `threads.py` P-TH-1 to P-TH-3; `messages.py` P-MS-1 to P-MS-4; `service.py:187-192`; `finalize.py:6044-6048`; the test anchors in P-T2 to P-T6. Re-run A6 (a new `attach_dispatcher` caller on the Ward Room since the base read must be edited too) and A1/A2 (a new handler or skill for `mention` would change D1's premise: stop and report).

## 13. Prior Art and Blind Spots

**Internal prior work:**
- AD-654d's contract (`prompts/archive/ad-654d-internal-event-emitters.md:340-343`, `:416`, `:453`): the event was additive, both turns were meant to run, and the cognitive chain was assumed to take it without a handler. **Rejected**: the assumption is false (section 1), and a double turn conflicts with the later dedup (BF-236, BF-239) and the attention budget (AD-1392).
- AD-424 (`decisions-era-4-evolution.md:730`): `inform` = no notification. **Kept**.
- AD-628i S2's `notice_intent` (`drill_due_checker.py:329-357`): the pattern for an `inform` thread that must reach one agent. **Adopted** as D1's guidance.
- The UAAA research note (`docs/research/universal-agent-activation-research.md:113`) wanted a `mention` TaskEvent as "the reactive cognition path that's currently missing". The router's mention notice (BF-157, `ward_room_router.py:631`) now fills that path. **Direction kept, emitter removed**: a later move of the router onto the Dispatcher would emit one event per delivery, with context and the router's controls, in place of the notice ("considered, deferred").

**External prior art:** skipped. This is ProbOS-specific plumbing (an emitter the default catalog does not consume, beside a working delivery path), with no outside analogue worth a search. `docs/research/reference-projects.md` was not consulted because the review is for design ADs, not bug fixes.

**Blind spots:**
1. **Sibling defect, not in scope.** `task_assigned`, `task_handoff` (`proactive.py:3917`, `:4008`) and `work_item_assigned` (`workforce.py:11415`) are dispatched as intents that no `CognitiveAgent` in the repository handles (A9, by search), and unlike `mention` they have no second delivery. A delegation can be recorded as made (BF-810 records it when the queue accepts) and never acted on. This is by search only, not probed. Recommend a separate BF with a probe like the item's.
2. A cognitive skill installed at runtime whose `probos-intents` lists `mention` would have consumed the event; the round-1 reviewer showed it with a temporary catalog. The repository has none (A2); the live catalog was not read. This is the scope every "dropped" in this contract carries (section 1, **Scope of the claim**).
3. The Captain's own `inform` thread that @mentions an agent gets no reply, by AD-424. If the Captain wants an @mention to override `inform`, that is an AD-424 amendment (the router notifies only the mentioned agents) ("considered, deferred").
4. A full queue: the no-op NORMAL mention could shed a LOW item (`queue.py:133-169`). Removing it removes that.
5. AD-1346 shadow admission: every no-op mention took a shadow decision and ticket (`cognitive_agent.py:8318`, `:8324`). The shadow volume falls by one per mentioned agent per @mention, which matters to anyone reading the shadow measurements across the restart.
6. The UAAA direction (internal prior work, last item).

## 14. Rollout

**Commits:** this prompt; the change (P-TH-1 to P-T6 and the new file, one commit); the trackers. Put each entry at the top of its log (PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under `## Era V` at `DECISIONS.md:11`). Then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`, and commit what the generator writes. Stage explicit paths only.

PROGRESS.md entry:
```
**BF-1055 (2026-12-13), #2116 F1 -- the Ward Room stops sending the AD-654d `mention` TaskEvent, which the default catalog's agents dropped.**
- **Cause.** Each @mention in a thread or post dispatched a `mention` TaskEvent to each agent it named. `CognitiveAgent.handle_intent` returns None for it by default (not a direct intent, in no `_handled_intents`, in no repository skill; a skill installed at runtime that lists `mention` would take it, and the live catalog was not read), so it only took a queue slot and could log a misleading BF-810 warning. The router's `ward_room_notification` with `was_mentioned` was already the delivery that wakes the agent.
- **Change.** D1-D3 of `prompts/bf-1055-mention-task-event.md`: both emitters removed; the Ward Room binds only the callsign registry (`attach_callsign_registry`) for the AD-453 mention links, which keep BF-925's one-id-per-mention rule.
- **The Captain sees.** After the next restart: the same replies to an @mention as before (one turn for each mentioned agent in a routed thread, none in an `inform` thread, by AD-424), and no `AD-654d: mention of` warnings in the log.
- **Recorded, not done.** `task_assigned`, `task_handoff` and `work_item_assigned` TaskEvents are handled by no repository agent either (by search), with no second delivery (blind spot 1); an @mention overriding `inform` would be an AD-424 amendment.
- Tests `tests/test_bf1055_mention_task_event.py` (4); 12 functions updated in place in `test_ad654d_internal_emitters.py`, `test_bf925_silent_guards.py`, `test_bf1020_s4_notification_replies.py`, plus fixtures in `test_ad628i_drill_due_checker.py`. Contract `prompts/bf-1055-mention-task-event.md`.
```

DECISIONS.md entry:
```
### BF-1055 -- the Ward Room sends no `mention` TaskEvent; the router's notice delivers an @mention (2026-12-13, #2116 F1)

- **The rule.** D1 of `prompts/bf-1055-mention-task-event.md`; the Ward Room holds no dispatcher (D2, `WardRoomService.attach_callsign_registry`); the AD-453 mention link needs only the callsign registry (D3).
- **Why.** AD-654d's event was meant to be processed beside the router's notice, but no agent of the repository's default catalog handles the `mention` intent (a skill installed at runtime could; the live catalog was not read), so it was dropped. Making it wake the agent would give a second turn in every routed thread, bypass the router's round, post and stop controls, and break AD-424 in `inform` threads.
- **Rejected.** Waking the agent on `mention`; notifying @mentioned agents in `inform` threads (an AD-424 amendment, the Captain's call); keeping the event as observability with no consumer; a queue dedup by task-event id.
```

**The PR:** title `#2116 F1: the Ward Room stops sending the mention TaskEvent no default agent acts on`. The body has `Refs #2116`, the two paragraphs below, the focused result, the mutation campaign record and the gate receipt.

**What the PR proves:** with the real Ward Room, router, queue and agent, an @mention in a routed thread or post reaches the named agent through exactly one notice, which starts its cognition, and an @mention in an `inform` thread reaches nobody (X1-X3). No TaskEvent is built for a mention (X1-X3, P-T2, P-T3, P-T5), and in X1-X3 no step after a create's commit fails. The Ward Room exposes no dispatcher seam (S1). The AD-453 mention link holds, including across an agent recycled after resolution (H1-H5). **What it does not prove:** the `finalize.py` binding beyond review and the SV1 run recorded in the PR (section 7); anything on the running vessel before the Captain's restart; whether a runtime-installed skill consumed `mention` (blind spot 2).

**Live check, after the Captain's next restart.** Not verified here.
1. In the HXI, post a new discuss thread in a department channel: `@<a crew callsign in that department> status of your last task?`. That crew member replies once, as before.
2. In the ProbOS log since the restart, no line contains `AD-654d: mention of`.
3. Optional: the Hebbian social weight from the poster to the mentioned agent grows after the post (a `hebbian_update` event with `rel_type` `social`), showing the callsign registry is bound (SV1).
A second reply to the same @mention would mean another delivery path is still waking the agent; record it on #2116.

**What this contract must not claim about the vessel:** that any reply changes; that the `mention` event was ever consumed on the Captain's machine (the live skill catalog was not read); anything about the live data directory, which was not read.

## Revision 1 (2026-12-13, review round 1 of the F1 candidate, head `cad79d9a`: NOT READY, B1-B3 and a qualification)

D1-D3, the section numbers and the edit labels are unchanged; the test count stays 4 and the test names stay.

| Finding | What it was | What changed |
|---|---|---|
| **B1** (P2) | X1-X3 passed with the base emitter bodies restored: the bodies raise at their `self._dispatcher` guard before `task_event_for_agent`, the stores catch it after the created event was emitted, and routing still passes. | P-T1 adds `_assert_no_post_commit_failure`: no WARNING or higher from a `probos.ward_room.*` logger during the create and the route (`caplog` cleared at the start of that window), plus the existing `AD-654d: mention` check. X1, X2 and X3 (X3 now takes `caplog`) call it. Section 5 explains it; P-T1's Builder notes say to stop on an unexpected record. Section 7 adds M10 (`threads.py` guard put back, killed by X2 and X3 through the new assertion only) and M11 (`messages.py` guard put back, killed by X1 through it, and by H1, H4). Criterion 5 adds the restoration check (it must fail). The "Survivors by design" text is rewritten. |
| **B2** (P3) | A7 said no test runs `finalize`'s binding and none of A6's tests imports finalize; both false. | A7 now names the search, the four `finalize_startup` callers (7 call sites), the A6 and `test_finalize.py` imports and what they import, and concludes only "by search, no test asserts the binding". SV1, the section 7 header (SV1 also runs over the callers and `test_finalize.py`) and the PR's "does not prove" line defer to the measured SV1 run: survive -> "no test fails when the line is removed", with the files; killed -> into the table with its test. |
| **B3** (P3) | Section 1 said a full queue sheds "the oldest LOW item"; `queue.py:139-145` drops the newest of the lowest priority. | Section 1 says "a LOW item" and names the code and the stale `:134` comment as the queue's policy, outside this fix. Blind spot 4 already said "a LOW item". |
| Qualification | "Dropped by every agent" holds only for the repository's default catalog. | Section 1 adds **Scope of the claim** once. The title, design verdict, option 1, the heavier-designs line, D1, P-T2's class docstring, A4, external prior art, blind spots 1 and 2, PROGRESS (head and Cause), DECISIONS (Why) and the PR title point to it or say "default"/"repository". The tracker heads keep the ledger shape; the PROGRESS head's first 120 characters hold none of shipped, closed, landed or staged. |

**Measured (reads and searches in this revision; no test was run here, because this worktree holds the base, not the candidate):**
- `threads.py:522-526` and `messages.py:264-268`: the post-commit catches log a WARNING; the logger names are `probos.ward_room.threads` and `probos.ward_room.messages` (`getLogger(__name__)`; `test_issue1969_ward_room_write_receipt.py:39`). No `propagate=False` or `logging.disable` in `src/`, `tests/conftest.py` or `pyproject.toml`. The other WARNING sites in the package (section 10) are outside a normal create (`service.py:105` is at `start()`, before the cleared window).
- M10's anchor appears once per file (`threads.py:582`, `messages.py:331`), and `body` is a local at `threads.py:532`.
- `queue.py:133-146` read; `finalize.py:4484` is `finalize_startup`, the last top-level def before the binding at `:6044`.
- A7's searches: `Grep 'startup\.finalize|finalize_startup\(' tests/`, then the binding names and `ward_room` over the four callers (section 11).
- The generalisation re-check: `Grep '(?i)every agent|no agent|nothing consumes|nobody consumes|no consumer|no skill|in no skill|oldest|never'` and `Grep '(?i)\bdrop|handles|no-op|does nothing|doing nothing|dead code|nobody'` over this file. Every remaining hit is a code or log quote, a router or test statement that holds (X3's "notifies no agent" is AD-424), a search-scoped A-claim, or the scope statement itself. Option 4's "No consumer" now says `src/` or `ui/src/`. P-T1's module docstring held no "every agent"; the hit was P-T2's class docstring, now qualified.

**Not measured here:** the orchestrator's emitter-restoration script (`G:\tmp\restore_emitters.py`, which must now FAIL) and the SV1 run (`G:\tmp\sv1_probe.py`); their results go into the campaign record.
