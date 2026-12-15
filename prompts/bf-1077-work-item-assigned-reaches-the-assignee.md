# BF-1077: the Captain's push reaches the assignee when nothing else runs the item: one sender per work item, and the push's own booking start is its claim (#2143 B1, the `work_item_assigned` half)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Revised by:** claude-architect (2026-12-15, the redraft decided at the round-three brake; the old design is retired)

**Number:** BF-1077 (allocated on #2143, comment 7722303623; kept by the brake decision, comment 7731736552). No AD is allocated. AD ceiling for reference: AD-1431 (`scripts/ad_ceiling.py`, 2026-12-15, GitHub issue titles).

**Base:** `2c8c44492ecabe7346bb760dcbaf230c4fc62127` (main `798d32bf` plus wave 3, BF-1072 to BF-1074, plus wave 4 slices A and B, BF-1075 and BF-1076) is the base this contract was drafted and verified on; its line numbers are that base's. The stack's parent is now `b9cf491e23ca59bea64d07dfe032acbec6e01519` (main `60b7e2c6e9d0` plus wave 3, BF-1072 to BF-1074; BF-1075, BF-1076 and BF-1080; and BF-1078 and BF-1079): of the five files this contract edits only `cognitive_agent.py` differs between the two (BF-1078's hunks, none inside a region this contract's SEARCH text names; Revision 2 below). No SEARCH below depends on a line number; every cited line is `2c8c44492`'s, for orientation only, and the oracle re-checks every SEARCH on the real base at lay time.

**Status:** ready to build (revision 1, after review round 1). **Dependencies:** none. **Estimated tests:** one new file, `tests/test_bf1077_work_item_assigned_reaches_the_assignee.py`, 16 functions / 48 cases; `tests/test_ad654d_internal_emitters.py`, 2 functions and one class docstring edited in place; `ui/src/store/__tests__/workItemReconciliation.test.ts`, one `it` added. No test deleted, renamed or skipped.

**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for every edited file. The blocks are LF; match after normalising line endings. Every block is ASCII except W9, whose SEARCH and REPLACE repeat the file's own arrow in `"""Transition booking: scheduled → active."""` (`workforce.py:11574`).

**Design verdict:** `Design: holds: every router delivery passes is_dispatchable (work_item_router.py:86-87; its only emitters are :123-130 and :146-152), so a push sent only for an item that predicate refuses has no second sender from the router; the push already owns one booking (workforce.py:11304-11343), and start_booking's own transaction (:11577, BEGIN IMMEDIATE under the row-write lock, :10925-10931) makes that booking's start an atomic claim; no snapshot is compared and nothing is written before the claim. Revision 1: the runners outside the router were re-enumerated by command (section 11, Q3); each one marks its item with a key unassign_work_item keeps (:11539-11567 writes only assigned_to, status, updated_at), so clause b excludes them by marker; and the claim is the commit, so post-commit publication is best effort (D7).`

**Envelope:** inside the delegated envelope. No route, HTTP answer, event type, persisted schema or config field changes. Shared contracts changed (whole-candidate re-review): the push TaskEvent's intent name and one payload key (`booking_id`); `WorkItemStore.start_booking`'s signature (two keyword-only additions), its frames (one `work_item_updated` frame before `booking_started`) and its post-commit failures (D7: a failed snapshot refresh or frame delivery after the commit is logged and the started booking returned, as `_publish_assignment` already treats its own); `WorkItemStore.attach_dispatch_predicate` (new late-bound seam) and its wiring in `_wire_hybrid_dispatch`; the AD-839 handler's admission of a delivery whose `_source_type` is `workforce`, and its after-run claim skipped for such a delivery. No authorization, department, rank, capacity, stop, pre-intent or tool check is added or removed; the admission only refuses to run.

**History.** Three review rounds measured an earlier design (D1-D8) that compared the item's status and assignee with a snapshot before the run and then wrote a take without a compare-and-set. Round 3 (2026-12-15, reviewer gpt-6.1-sol) found four P2 regressions of ordinary reach by execution: a broadcast became first-queue-wins, a board edit or a legacy claim suppressed the only runnable delivery, two deliveries both passed the read before the take, and an unassign and re-push during a run ran twice. At the round-three brake the Architect judged the design suspect (the comparison cannot tell a board edit, a legacy claim or the take from a run) and decided a split: slices A and B land as wave 4, and this slice is redrafted narrower. The old D5, D7 and D8, the router snapshot keys and the take before the run are gone; the old D6 (the board frame) and the compare-and-set on `start_booking` are kept, the latter widened by the assignee.

## Revision 1 (round 1, NOT READY)

**Findings (reviewer gpt-6.1-sol, 2026-12-15, by execution; both P2 regressions against the base).**
- **F1 (ordinary reach).** An AD-1165 promoted turn is a `task` its DM turn creates assigned to the agent, with no booking, and runs inline (`turn_promotion.py:1008-1060`). Unassigned (`open`, unassigned, no started booking), it passed every clause, so a push to another agent ran it a second time while the original run went on (probe `PROMOTED_CONFIRMED`: base 2 model calls / 1 tool call, candidate 4 / 2). Section 11's Q3 had named promoted turns as "created assigned", which is true only until an unassign.
- **F2 (injected reach).** `start_booking` commits, then refreshes the snapshot cache and emits its frames unguarded (`EventEmitterMixin._emit` propagates, `protocols.py:47-49`); `_start_pushed_booking` read any raise as a refused admission, so a committed start ran nothing and left an `active` booking that a later delivery refuses. A positional caller also regressed: with a raising listener of the new item frame, `start_booking(id)` raised where the base returned (AD-1187's `_begin`, `agent_work_runner.py:713`).

**Confirmed by reading** (no pytest, and no `python -c` under the bridge: neither probe was re-run). F1: `turn_promotion.py:1027-1053` creates the record assigned, tag `conversational-turn`, metadata `source`, `thread_id`, `agent_id`, then moves it `open -> in_progress` with no booking; `unassign_work_item` (base `:11539-11567`) cancels no booking (there is none), writes only `assigned_to = NULL, status = 'open', updated_at`, and keeps metadata and tags; base `_push_is_run_by_assignee` clause b tested only `AGENT_WORK_METADATA_KEY`. F2: candidate `workforce.py:11668-11675` as stated; `_start_pushed_booking` `except Exception: return False`. Read the same as the reviewer, with one addition: on the base, a failed snapshot refresh or a raising `booking_started` listener after the commit already raised to `_begin`, leaving an `active` booking that no run followed; D7 removes that too.

**Decisions.**
- **Clause b (F1), by marker.** Re-enumerated every runner outside the router and the board by command (section 11, Q3). Each one marks its item with a key an unassign keeps; the store records no history of an item's assignment or status (its `CREATE TABLE` statements, base `:1395-1698`, keep booking timestamps only, and a promoted turn has no booking), so no property "ever run" is available without a schema change, which is outside the envelope. The clause is now: the item is standalone by AD-1187's own definition (`_standalone_pull_item`, base `:10993-11006`: no parent, no `thread_id`, `room_id`, `session_id`, `crew_session`, `crew_execution` or scaffold key), is not agent work, and is not published for AD-1187's pull (`agent_pull`). A promoted turn is excluded by its `thread_id` key (always written at creation, `turn_promotion.py:1036`; key presence, so even an empty value counts). The store imports nothing from `cognitive` (A15): every marker is a key the store already reads by name. Rejected: a store-local copy of `PROMOTION_SOURCE` (a second definition, and redundant with `thread_id`); a late-bound "other runner" predicate (an unbound seam would silently reopen F1); a persisted run lease (rejected at the brake).
- **D7 (F2), in `start_booking`.** The claim is the commit. After it, the snapshot refresh, the item frame and `booking_started` are each guarded: a failure is logged at WARNING with the booking id and the started booking is returned. `_start_pushed_booking` then admits a committed start, and a positional caller gets the booking. Rejected: re-reading the booking in `_start_pushed_booking` after a raise (a bus redelivery of the same push names the same booking, so both deliveries would read `active` and both run: the compare-and-set exists to prevent exactly that).

**What changed, by section.** Header (status, design line, envelope); section 1 (P9, P10); section 2 (clause b, the prior-status table); section 3 (D1, D3 note, D7); section 4 (rows for `_begin`, promoted turns, published items); section 5 (X2 gains 2 cases, X15 and X16 new; counts 16 / 48; red-first 25 / 23; the order table; 31 focused entries); section 6 (W4's and W10's REPLACE texts; the test file: imports, `_Moves.fail_once`, X2's cases, X15, X16; the SEARCH texts and the edit count are unchanged); section 7 (M27-M32; 32 to kill); section 8 (what stays a notice; L3 narrowed; L4); sections 9-15 (counts, evidence, Q3 rewritten as an enumeration, A15-A20, probes, blind spots, the tracker texts, F11 and F12).

**Re-check in round 2 (whole candidate: `start_booking`'s contract and the push rule changed).** (1) The promoted order (X15) and the published-item and thread-bound pushes (X2's new cases): base 0 runs, candidate 1, this revision 0. (2) Every row of section 5's order table the reviewer held, unchanged. (3) X16's five cases: a failure after the commit runs the push once on an `active` booking, and a positional caller gets the booking; X5's pre-write raise still refuses. (4) That no runner outside the router and the board is missing from Q3's enumeration. (5) The 19 section 6 replacements against the base still reproduce the five files.

---

## 1. Problem

**Premises, checked on this base** (evidence in section 10):

| # | Premise | Verdict |
|---|---|---|
| P1 | The route `POST /api/work-items/{id}/assign` calls `WorkItemStore.assign_work_item(id, body["resource_id"], source=body.get("source", "captain"))` and answers `{"booking": ...}` or 400 | holds (`routers/workforce.py:368-389`) |
| P2 | `assign_work_item` refuses an item that is assigned, terminal, ineligible, outside its requirements or over capacity, then books it (`_assign_work_item`) and publishes it (`_publish_assignment`), which dispatches a `work_item_assigned` TaskEvent when a dispatcher is attached and the assignment is not an agent pull | holds (`workforce.py:11347-11378`, `:11380-11440`); production attaches the dispatcher (`startup/finalize.py:6045-6046`) |
| P3 | No handler exists for `work_item_assigned`; AD-839's handler acts on `work_item_dispatched` | holds: `cognitive_agent.py:8419-8425` routes only `work_item_dispatched` to `_handle_work_item_dispatch` (`:2311`); the #2143 probe (comment 7673202189) measured an accepted push, 0 lifecycle starts, `handle_intent` returned None |
| P4 | The only emitters of `work_item_dispatched` are the router's direct and broadcast events, both after `is_dispatchable`'s early return | holds (`work_item_router.py:86-87`, `:123-130`, `:146-152`); its callers are `on_work_item_created` (`:187`), AD-875 (`quartermaster.py:321`, `:420`) and AD-855 (`capability_gap_driver.py:356`) |
| P5 | The router exists only when hybrid dispatch is wired (default on, `config.py:3492`), and is built after the dispatcher is attached to the store | holds (`finalize.py:3156-3206`, called at `:6054` after `:6046`) |
| P6 | AD-1347's runner owns agent-created work: it starts a created self-task or chief assignment and a claimed request, resumes them for AD-855, and recovers assigned unfinished ones at start | holds (`agent_work_runner.py:461-488`, `:490-511`, `:538-552`, `:837-850`); it reads only created, claimed and status-changed frames (`:98-100`) |
| P7 | The push leaves its item `scheduled` and assigned with one `scheduled` booking of the resource; `start_booking` moves booking and item in one booking transaction | holds (`workforce.py:11316-11345`; `:11573-11599`; `:10925-10940`) |
| P8 | `start_booking(booking_id)` has no compare-and-set: it refuses only a missing or non-scheduled booking and a crew session | holds (`workforce.py:11573-11584`); its only `src` caller is AD-1187's `_begin` (`agent_work_runner.py:713`) |
| P9 | Runners outside the router and the board mark their items with keys `unassign_work_item` keeps: an AD-1165 promoted turn (`thread_id`, `source`, tag), AD-1347 agent work (`AGENT_WORK_METADATA_KEY`), an AD-1187 published item (`agent_pull`), crew sessions and their children (`crew_*`, `parent_id`, owned steps) | holds (section 11, Q3, by enumeration); `unassign_work_item` writes only `assigned_to`, `status`, `updated_at` (`workforce.py:11560-11563`) |
| P10 | `start_booking` refreshes the snapshot cache and emits after its commit, unguarded; `_emit` propagates a listener's raise; `_publish_assignment` already guards each post-commit step | holds (`workforce.py:11597-11599`; `protocols.py:47-49`; `workforce.py:11380-11408`) |

So a Captain push books the agent and dispatches an intent no agent handles. Sending it as `work_item_dispatched` unconditionally (the retired design's D1) creates a second sender for items the router or the AD-1347 runner already run, which is where every reviewed duplicate came from.

**Scope.** Only the Captain-initiated half of B1. `task_assigned`, `task_handoff` and F12's tag readers wait for the Captain (#2143 comment 7722303623). The legacy claim (`claimed=True`) keeps `work_item_assigned`.

## 2. Solution

**One sender per item.** The store decides, inside the push's own transaction and from the item as it was before the push, whether the push is the item's only possible runner and nothing has started it. Only then is the TaskEvent sent as `work_item_dispatched`, carrying its `booking_id`. Otherwise it is sent exactly as on the base. AD-839's handler admits a delivery from the workforce only by starting that booking with a compare-and-set (booking scheduled and the agent's; item scheduled and assigned to the agent) in one transaction, and treats that start as the push's claim.

**The rule (D1).** `work_item_dispatched` when ALL hold, else `work_item_assigned`:

| Clause | Why | Evidence |
|---|---|---|
| (a) the router does not deliver it: `not is_dispatchable(item.to_dict())`, the router's own method bound late (D2); unbound means no router, so no item is the router's | the router is the sender of a dispatchable item, and broadcasts it at least once (BF-606) | `work_item_router.py:59-66`, `:86-87`; `finalize.py:3200` |
| (b) no other runner's marker (revision 1): standalone by AD-1187's definition (`_standalone_pull_item`: no parent, no `thread_id`, `room_id`, `session_id`, `crew_session`, `crew_execution` or scaffold key), not agent-created work (`AGENT_WORK_METADATA_KEY`), not published for pull (`agent_pull`) | another runner may be running it now, and an unassign keeps every one of these keys: an AD-1165 promoted turn (`thread_id`) runs inline with no booking; AD-1347's runner runs agent work (claim tool, start recovery); an AD-1187 pull's claimant works a published item in its own loop with no booking start; crew runs own their children | `workforce.py:10993-11006`, `:11010`, `:1686`; `turn_promotion.py:1027-1053`; `agent_work_runner.py:490-511`, `:542-552`; `work_item_pull_tool.py:367-369`; section 11 Q3 |
| (c) its work type is registered and has an edge into `in_progress` | `start_booking` writes `in_progress`; a card has no such status and would be stranded | `workforce.py:167-182`, `:11591-11595` |
| (d) its status before the push is `draft`, `open` or `scheduled` | started work (`in_progress`, `blocked`, `review`) was or is being run | `workforce.py:167-299` |
| (e) no booking of the item was ever started (`actual_start IS NOT NULL`) | a run of an earlier push may still be going after an unassign or an AD-875 reroute; `unassign_work_item` resets the item to `open` and cancels the booking but keeps its `actual_start` | `workforce.py:11539-11567`, `:11708-11717` |

**What `assign_work_item` does by prior status** (before this change and after it; the push refuses any item already assigned or terminal, `workforce.py:11366-11372`, so these are unassigned items):

| Prior status | Item after the push | Booking after the push | Sent (base) | Sent (this change) | After the delivery is admitted |
|---|---|---|---|---|---|
| `draft`, `open`, `scheduled` (clauses a-c, e hold) | `scheduled`, assigned | `scheduled` | `work_item_assigned` | `work_item_dispatched` + `booking_id` | booking `active`, item `in_progress` |
| `in_progress`, `blocked`, `review` | `scheduled`, assigned (`_assign_work_item` rewrites any status, `:11320-11324`) | `scheduled` | `work_item_assigned` | `work_item_assigned` | not delivered |
| any, clause a, b, c or e failing | as above | `scheduled` | `work_item_assigned` | `work_item_assigned` | not delivered |
| assigned, or `done` / `failed` / `cancelled` | refused (400) | none | none | none | - |

**Options, ranked.** (1) **Chosen: the rule above, with the booking start as the claim** (smallest change that has one sender per item and a claim that is atomic by construction). (2) The retired snapshot comparison (round 3's four findings). (3) A persisted run lease (touches the router, AD-855, AD-875, restart and broadcast at once; rejected at the brake). (4) A `work_item_assigned` handler (would wake a legacy claimant with a Captain message the Captain did not write, `cognitive_agent.py:2344-2360`, and keeps the second-sender problem).

Heavier designs rejected in one line: one-winner broadcast (its own change, section 15 F1); handing a pushed agent-work request to its runner (F9); a pull refusal of an item whose push delivery is pending (needs a persisted delivery mark, option 3).

## 3. Decisions

- **D1 (the rule).** As section 2. Clause b reads only keys the store already reads by name (`_standalone_pull_item`, `agent_pull`, `AGENT_WORK_METADATA_KEY`); it imports nothing from `cognitive`. Decided once, in `assign_work_item`'s transaction before `_assign_work_item` writes, by `_push_is_run_by_assignee(item)` on the item read at the start of that transaction; only when a dispatcher is attached. `_publish_assignment` gains `task_intent` (keyword, default `"work_item_assigned"`), so the legacy claim (`:11533-11536`) is unchanged. The payload gains `booking_id` for both intents (additive; nothing reads the old intent's payload, A1). BF-810's warning names the intent sent.
- **D2 (one definition of dispatchable).** `WorkItemStore.attach_dispatch_predicate(predicate)` late-binds `WorkItemRouter.is_dispatchable`, as `attach_dispatcher` binds the dispatcher (`workforce.py:2838-2840`), so the store never imports `mesh`. `_wire_hybrid_dispatch` binds it right after it builds the router. The store calls it on `item.to_dict()`, the shape the router reads (`work_item_router.py:62-66`; `workforce.py:997-1028`). A predicate that raises counts as dispatchable (the push stays a notice) with one WARNING: a duplicate run is the worse failure.
- **D3 (`start_booking` compare-and-set).** `start_booking(booking_id, *, expected_status=None, expected_assigned_to=None)`. With `expected_assigned_to`, a booking whose `resource_id` differs is refused; with either keyword, the item is read in the same transaction and refused when its status or assignee differs, or when it is missing. A refusal returns None and writes and emits nothing. Without the keywords behaviour is unchanged for every caller (A5).
- **D4 (admission is the claim).** At the top of `_handle_work_item_dispatch`, a delivery whose `_source_type` is `"workforce"` (the Dispatcher writes it after the payload, `activation/dispatcher.py:241-248`; only `_publish_assignment` sends that source, A6) runs only if the module function `_start_pushed_booking(store, params["booking_id"], self.id)` starts that booking with `expected_status="scheduled", expected_assigned_to=self.id`. Otherwise one INFO line names the item, the agent and the booking, and the handler returns `IntentResult(success=False, error="work_item_delivery_stale")` before the AD-1275 task message: no thread row, no lifecycle, no claim, no park, no store write, no frame. A missing store or booking id, or a start that raises (one WARNING), refuses too. The queue ignores the result (`cognitive/queue.py:355`). Every other delivery (router, hand-built, no `_source_type`) is untouched.
- **D5 (the after-run claim leaves a push alone).** For an admitted push, BF-607's assignment write and the BF-900 transition are skipped: the booking start already moved booking and item, and the Captain may have unassigned or reassigned the item during the run, which the old claim would undo (BF-607 would re-assign an unassigned item; a work order reassigned to O'Brien would be moved to `in_progress` for him). The AD-1328 park call is kept unchanged.
- **D6 (kept: a booking start tells the board).** After its commit, `start_booking` emits `WORK_ITEM_UPDATED` with `{"work_item": projection of the moved item, "booking": the started booking}` before its unchanged `BOOKING_STARTED`, when the item exists. The HXI's `work_item_updated` case re-reads the item by id and upserts the booking by id (`ui/src/store/useStore.ts:4014-4030`); the hub validates the frame's `work_item` (`ws_event_stream.py:511-528`). The projection is `dataclasses.replace(item, status="in_progress", updated_at=now)`, the row as written, through `_event_work_item_projection` (`workforce.py:3285-3294`).
- **D7 (revision 1: the claim is the commit).** After `start_booking`'s transaction commits, its snapshot refresh, its item frame (D6) and its `booking_started` frame are each wrapped: a raise is logged at WARNING (`BF-1077: booking <id> is started (committed); ...`, with `exc_info`) and the next step still runs; the started booking is returned. Log-and-degrade, as `_publish_assignment` treats its own post-commit steps (`workforce.py:11380-11408`): the board may be stale until its next frame or reload, and nothing that committed is reported as refused. Callers: `_start_pushed_booking` admits a committed start (one run follows); AD-1187's `_begin` (positional) gets the booking where the base raised for a failed refresh or `booking_started` listener, and its run then follows the started booking instead of failing after it (the same defect shape as F2, on the base); the 23 positional test callers inject no such failure (A18). A raise inside the transaction (before the commit) still propagates and refuses (X5[store_raises]).

## 4. Consumers (by enumeration; sections 10 and 11 show the commands)

| Consumer | What it must accept | Evidence |
|---|---|---|
| `CognitiveAgent._handle_admitted_intent` | `work_item_dispatched` from the workforce, routed as today | `cognitive_agent.py:8419-8425` |
| The router and its three callers | nothing changes: no payload key, no return value, no emit | `work_item_router.py:68-174`; A3 |
| `AgentWorkRunner` | `_begin`'s positional `start_booking` (unchanged moves); D6's frame is not in `_HANDLED_EVENTS`; D7: a post-commit failure returns the booking, so `_begin` returns True and the run follows the committed start (the base raised there) | `agent_work_runner.py:98-100`, `:703-717` |
| AD-1165 promoted turns (`run_with_promotion`, BF-887's resume, BF-825's lease, AD-1360's registry) | a push of the record, after an unassign, stays a notice (`thread_id`); nothing of `turn_promotion.py` changes | `turn_promotion.py:1008-1060`, `:2587-2598`; X15 |
| AD-1187 pull (`work_item_pull_tool.py`) and the published items it claims | a push of a published item stays a notice (`agent_pull`), as on the base | `work_item_pull_tool.py:367-369`; `workforce.py:11010`; X2[published_for_pull] |
| `start_booking` test callers | positional calls (A5) | `test_workforce.py`, `test_ad1187_agent_work_pull.py`, `test_ad1192_owned_steps_store.py`, `test_ad1125_room_bound_execution.py`, `test_ad1128_crew_session_ingress_dedup.py`; `ui/e2e/fixtures/ad1192_backend.py:782`, `:804` |
| Listeners of `work_item_updated` | D6's frame: standing interests (returns for a non-terminal status), the WebSocket hub, the crew session projector, the HXI; not persisted (`event_persistence.py:464`, undeclared) | `finalize.py:4305`; `ws_event_stream.py:58-71`, `:511-528`; `crew_session_live.py:289`; `useStore.ts:4014` |
| Listeners of `booking_started` | unchanged payload and order relative to the store's other frames; it is declared persistent (`event_persistence.py:148`); the HXI does not read it (A12) | Grep `BOOKING_STARTED`, `booking_started` |
| AD-839 handler tests | none passes `_source_type` (A7), so D4 and D5 never apply in them; every pinned AD-839, AD-856, BF-607, BF-900, AD-1328 behaviour is reached as before | `test_ad839_work_item_dispatch.py`, `test_bf900_dispatch_claim_keeps_the_park.py`, `test_ad856_agentic_dispatch.py`, `test_ad1360_s2b_entry_chains.py`, `test_ad1378_s0_e2e.py`, `test_ad1275_sink_side_composition.py`, `test_bf773_failure_reaches_the_captain.py`, `test_ad1328_s2c_resume_seam.py`, `test_ad1328_s2c_park_and_scope.py` |
| Raw scans of the handler | `test_ad1248_slice_a_gaps.py` pins `failures_sink=_dispatch_failures`, `_body = str(_composed.render())`, `body=_body,`, `and _body:`, `result=_body or reply_text or "[NO_RESPONSE]"`; none is edited (A8) | Grep |
| `tests/test_ad654d_internal_emitters.py` | the push (an open task, no predicate bound) asserts the new name (T2); BF-810's warning names it (T3); the legacy claim test keeps `work_item_assigned`; the payload test passes (keys added, none removed) | `:602-668`, `:865-885` |
| `_wire_hybrid_dispatch` callers | `test_ad581_hybrid_dispatch.py:516-549` passes a runtime without `work_item_store`: the wiring reads it with `getattr(..., None)` | Read |
| AD-1346 census and AD-1343 seam registry | `start_booking` writes the same columns; `_push_is_run_by_assignee` only SELECTs; `handle_intent` keeps its stop check | `tests/fixtures/ad1346_store_census.py:348`; `tests/fixtures/ad1343_seam_registry.py` |
| `ui/src` | no source change; one vitest case pins the upsert of D6's booking | `useStore.ts:4014-4030`; `workItemReconciliation.test.ts:1338-1344` |

## 5. Tests

**New file `tests/test_bf1077_work_item_assigned_reaches_the_assignee.py`** (full code in section 6, N1). Real: the workforce route over httpx's ASGI transport, `WorkItemStore` on tmp_path with the production admission (`ProbOSRuntime.resolve_workforce_pull_resource` on an `object.__new__` runtime, as `tests/test_ad1187_agent_work_pull.py` builds it), the AD-654c `Dispatcher`, two real `TrainingAgent`s (Tucker, O'Brien) each with a real `AgentCognitiveQueue` run by its own processor, the real `WorkItemRouter` with its `is_dispatchable` bound into the store as startup binds it, `WSEventStreamHub`'s ingress validator, and `_wire_hybrid_dispatch`. Stand-ins, named: `_Registry`, `_Ontology`, `_Trust`, `_Route` (a direct decision, or a broadcast), `_ThreadStore`, `_Runtime` (agentic run off, so the handler takes its single-shot path; the recorded lifecycle counts the one run either path makes), `_BrokenStore`, `_PredicateSink`. No LLM runs.

| Id | Test (cases) | Holds | Base `src` | Candidate |
|---|---|---|---|---|
| X1 (4: task-open, work_order-draft, work_order-scheduled, duty-scheduled) | `test_a_push_of_an_item_nothing_else_runs_starts_its_booking_and_runs_the_assignee_once` | D1, D3, D4, D5: one `work_item_dispatched` with the booking id; one run; DM thread `["captain", "agent"]`; item `in_progress`; booking `active`; no claim warning | red at the queued intent (`work_item_assigned`) | green |
| X2 (8: dispatchable_metadata, dispatchable_tag, blocked, in_progress, card, agent_work, thread_bound, published_for_pull) | `test_a_push_of_an_item_its_assignee_does_not_run_stays_a_notice_as_on_the_base` | D1 clauses a-d: the push sends `work_item_assigned`; handled as None; 0 runs; item and booking `scheduled` | green | green (round 1 candidate: thread_bound and published_for_pull red, `work_item_dispatched`) |
| X3 (2: unassign, unassign_and_push_to_obrien) | `test_an_unassign_during_a_pushed_run_is_kept_and_a_new_push_of_that_item_stays_a_notice` | D1 clause e, D5 (round 3 F4): during Tucker's run the Captain unassigns (and pushes to O'Brien); Tucker runs once, O'Brien 0; the item stays as the Captain left it | red at the premise (`work_item_assigned` queued) | green |
| X4 (2: obrien, tucker) | `test_a_push_unassigned_and_pushed_again_before_its_delivery_runs_once_on_the_new_booking` | D3, D4: the first delivery is refused (booking cancelled), writes nothing; the second runs once | red at the premise | green |
| X5 (3: no_booking_id, another_agents_booking, store_raises) | `test_a_pushed_delivery_without_its_own_scheduled_booking_is_not_run` | D4: refused, `work_item_delivery_stale`, one INFO line, no row, no frame, O'Brien's booking untouched | red at `success is False` (the base runs it) | green |
| X6 (8: order x to x priority) | `test_a_router_delivery_and_a_push_of_a_dispatchable_item_run_it_once_as_on_the_base` | D1 clause a, the router branch untouched (round 2 F1, round 3): the router's delivery runs once, the push is a notice, in both orders, both priorities, one and two agents | green | green |
| X7 (1) | `test_a_broadcast_of_an_unassigned_item_runs_on_every_recipient_as_on_the_base` | policy (a), round 3 F1: both recipients run (BF-606 at least once) | green | green |
| X8 (1) | `test_an_ad855_resume_of_an_in_progress_item_still_runs` | the router branch untouched | green | green |
| X9 (2: assignee_live, stalled) | `test_an_ad875_redispatch_still_runs` | the router branch untouched | green | green |
| X10 (3: router_board_edit, router_legacy_claim, push_board_edit) | `test_a_board_edit_or_a_legacy_claim_before_the_delivery_leaves_it_runnable` | round 3 F2: a title edit or a legacy claim does not refuse the delivery | router cases green; push red at the outcome (base: `work_item_assigned`, no run) | green |
| X11 (5: item_status, item_assignee, booking_resource, booking_not_scheduled, no_booking) | `test_the_booking_start_compare_and_set_refuses_and_writes_nothing` | D3: None; item and booking rows equal before and after; no frame | red (`TypeError`: unexpected keyword) | green |
| X12 (1) | `test_a_booking_start_sends_the_board_one_item_frame_with_the_started_booking` | D6: frames exactly `["work_item_updated", "booking_started"]`; the frame's booking is the started one; JSON; the hub's ingress validator accepts it with trigger `{id, work_type, status: in_progress, parent_id: None}` | red at the frame list (`["booking_started"]`) | green |
| X13 (1) | `test_hybrid_dispatch_wiring_binds_the_routers_own_predicate_into_the_store` | D2: `_wire_hybrid_dispatch` binds `runtime.work_item_router.is_dispatchable` | red (`[]`) | green |
| X14 (1) | `test_a_dispatchable_check_that_raises_leaves_the_push_a_notice` | D2: notice, one WARNING | red (`AttributeError`: no seam) | green |
| X15 (1) | `test_an_unassigned_promoted_turn_pushed_to_another_agent_stays_a_notice_while_its_run_goes_on` | D1 clause b (round 1 F1): AD-1165's real `run_with_promotion` on the real store and `ChatThreadStore` promotes Tucker's turn (record `in_progress`, assigned, no booking); while its run is held, the Captain unassigns the record and pushes it to O'Brien: O'Brien's queue holds `work_item_assigned`, he runs nothing; released, the promoted run's report reaches the thread once | green | green (round 1 candidate: red at O'Brien's queued intent, `work_item_dispatched`) |
| X16 (5: push_snapshot, push_item_frame, positional_snapshot, positional_item_frame, positional_booking_frame) | `test_a_booking_start_whose_publication_fails_after_its_commit_is_still_a_start` | D7 (round 1 F2): the snapshot refresh, or a board listener of `work_item_updated` or `booking_started`, raises once after the commit; the push's delivery runs once on an `active` booking, a positional `start_booking(id)` returns the started booking; both frames are attempted; one WARNING names the booking | red (push: the queued intent; positional_snapshot, positional_booking_frame: the raise; positional_item_frame: the frame list, the base sends no item frame) | green (round 1 candidate: all 5 red: the push refused `work_item_delivery_stale`, the positional calls raise) |

**Red-first count:** base `src` 48 cases, 25 red (X1 x4, X3 x2, X4 x2, X5 x3, X10[push_board_edit], X11 x5, X12, X13, X14, X16 x5), 23 green by design (X2 x8, X6 x8, X7, X8, X9 x2, X10 router x2, X15). Against the round 1 candidate (`b156fbd79`): 8 red (X2[thread_bound, published_for_pull], X15, X16 x5), 40 green. Revision 1: 48 green. `tests/test_ad654d_internal_emitters.py` on the base `src`: exactly the 2 edited functions red. The new vitest case: green on base and candidate (a characterization of the consumer D6 relies on).

**Every order round 3 measured, and what runs now** (by execution in the tests named):

| Order | Base | Candidate | Test |
|---|---|---|---|
| push of a non-dispatchable open / draft / scheduled item | 0 runs | 1 | X1 |
| push of a dispatchable item | 0 | 0 | X2 |
| re-push of an unassigned in_progress / blocked item | 0 | 0 | X2 |
| push, unassign, push to B (or to A) before handling | 0 | 1 (the second push; the first refused) | X4 |
| push, run, unassign during the run, push to B | 0 | 1 (A's run; B gets a notice) | X3 |
| router delivery then push, push then router delivery; priority 5 and 3; one and two agents | 1 (the router's) | 1 (the router's) | X6 |
| broadcast of an unassigned item | every recipient | every recipient | X7 |
| AD-855 resume, AD-875 live redispatch and stalled reroute of a router item | 1 | 1 | X8, X9 |
| board edit or legacy claim before a router delivery | 1 | 1 | X10 |
| board edit before a push delivery | 0 | 1 | X10 |
| promoted turn running, unassigned, pushed to another agent (round 1 F1) | 0 (the promoted run only) | 0 (the promoted run only; round 1 candidate: 1 more) | X15 |
| push of a thread-bound or published-for-pull item | 0 | 0 (round 1 candidate: 1) | X2 |
| a post-commit refresh or frame failure during a push's admission (round 1 F2) | 0 | 1 (round 1 candidate: 0, booking left `active`) | X16 |

**Focused command** (Builder, after the slice):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1077_work_item_assigned_reaches_the_assignee.py tests/test_ad654d_internal_emitters.py tests/test_ad839_work_item_dispatch.py tests/test_bf900_dispatch_claim_keeps_the_park.py tests/test_ad856_agentic_dispatch.py tests/test_ad1360_s2b_entry_chains.py tests/test_ad1378_s0_e2e.py tests/test_ad1275_sink_side_composition.py tests/test_bf773_failure_reaches_the_captain.py tests/test_ad1248_slice_a_gaps.py tests/test_ad1328_s2c_resume_seam.py tests/test_ad1328_s2c_park_and_scope.py tests/test_workforce.py tests/test_ad1187_agent_work_pull.py tests/test_ad1192_owned_steps_store.py tests/test_ad1192_owned_steps_dm.py tests/test_ad1125_room_bound_execution.py tests/test_ad1128_crew_session_ingress_dedup.py tests/test_bf997_ws_snapshot_and_work_state_resync.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_store_writes.py tests/test_ad1343_seam_registry.py tests/test_ad1347_s3_execution.py tests/test_bf947_multi_call_agent_work.py tests/test_bf1074_fanout_log_level_announce_name_queue_order.py tests/test_ad581_hybrid_dispatch.py tests/test_bf887_continue_resumes_the_promoted_turn.py tests/test_ad855_block_resume.py tests/test_ad875_quartermaster.py tests/test_ad1133_live_crew_session_refresh.py tests/test_ad1165_turn_promotion.py -q -n 0
```

31 entries, no node ids (revision 1 adds `tests/test_ad1165_turn_promotion.py`: the push rule now reads promoted records, and X15 drives its `run_with_promotion`). Then, from `ui/`: `npx vitest run src/store/__tests__/workItemReconciliation.test.ts`.

## 6. Implementation

Every SEARCH below occurs exactly once in its file on base `2c8c44492`. 19 edits in 5 files, plus one new file.

### Section 1: `src/probos/workforce.py`

**W1** (`:112-116`, the prior statuses a push may run from)

SEARCH:
```python
# Terminal statuses (no transitions FROM these)
# ---------------------------------------------------------------------------

_TERMINAL_STATUSES = frozenset({"done", "cancelled", "failed"})
```

REPLACE:
```python
# Terminal statuses (no transitions FROM these)
# ---------------------------------------------------------------------------

_TERMINAL_STATUSES = frozenset({"done", "cancelled", "failed"})
# BF-1077 (#2143 B1): the statuses before ``in_progress`` from which a Captain's push is run by its assignee.
_PUSH_RUN_STATUSES = frozenset({"draft", "open", "scheduled"})
```

**W2** (`:2803-2805`, the late-bound predicate)

SEARCH:
```python
        self._running = False
        self._dispatcher: Any | None = None  # AD-654d: set via attach_dispatcher()
        # In-memory registries (populated from ACM at startup)
```

REPLACE:
```python
        self._running = False
        self._dispatcher: Any | None = None  # AD-654d: set via attach_dispatcher()
        # BF-1077: the work item router's is_dispatchable, set via attach_dispatch_predicate(); None = no router wired.
        self._router_dispatchable: Callable[[dict[str, Any]], bool] | None = None
        # In-memory registries (populated from ACM at startup)
```

**W3** (`:2838-2840`, the seam)

SEARCH:
```python
    def attach_dispatcher(self, dispatcher: Any) -> None:
        """AD-654d: Late-bind dispatcher for work_item_assigned TaskEvent."""
        self._dispatcher = dispatcher
```

REPLACE:
```python
    def attach_dispatcher(self, dispatcher: Any) -> None:
        """AD-654d: Late-bind dispatcher for the assignment TaskEvent (BF-1077: a push its assignee runs is dispatched work)."""
        self._dispatcher = dispatcher

    def attach_dispatch_predicate(self, predicate: Callable[[dict[str, Any]], bool] | None) -> None:
        """BF-1077 (#2143 B1): late-bind the work item router's ``is_dispatchable``, its one definition of the work
        it delivers itself. A push of such an item stays a notice (``work_item_assigned``): the router is that item's
        sender. Unbound (no router wired), the router delivers nothing, so no item is the router's."""
        self._router_dispatchable = predicate
```

**W4** (`:11344-11347`, the rule, after `_assign_work_item`)

SEARCH:
```python
        await self._record_timestamp(booking.id, "scheduled", source)
        return booking

    async def assign_work_item(
```

REPLACE:
```python
        await self._record_timestamp(booking.id, "scheduled", source)
        return booking

    async def _push_is_run_by_assignee(self, item: WorkItem) -> bool:
        """BF-1077 (#2143 B1): whether a push of ``item`` is sent as work its assignee runs (``work_item_dispatched``).

        One sender per item: only an item no other runner owns and that nothing has started. Not one the work item
        router delivers itself (its ``is_dispatchable``, bound by ``attach_dispatch_predicate``). Not one another
        runner marks with a key an unassign keeps (``unassign_work_item`` writes only the assignee and the status):
        an item bound to a parent, thread, room, session or crew run (``_standalone_pull_item``, AD-1187's
        definition; an AD-1165 promoted turn carries ``thread_id`` and runs inline with no booking), agent-created
        work (its AD-1347 runner), or an item published for AD-1187's pull (its claimant works it in its own loop).
        Only a type with an ``in_progress`` status, from a status before it; and not an item a booking was ever
        started on (a run of an earlier push may still be going after an unassign or an AD-875 reroute). Anything
        else is pushed as before, as a notice. Called in the push's transaction, on the item as it was before the
        push writes.
        """
        assert self._db is not None
        if item.status not in _PUSH_RUN_STATUSES:
            return False
        if (
            not self._standalone_pull_item(item)
            or AGENT_WORK_METADATA_KEY in item.metadata
            or "agent_pull" in item.metadata
        ):
            return False
        work_type = self.work_type_registry.get(item.work_type)
        if work_type is None or not any(t.to_status == "in_progress" for t in work_type.valid_transitions):
            return False
        predicate = self._router_dispatchable
        if predicate is not None:
            try:
                if predicate(item.to_dict()):
                    return False
            except Exception:
                logger.warning(
                    "BF-1077: the router's dispatchable check raised for work_item %s; the push is sent as a notice "
                    "(work_item_assigned), as before", item.id, exc_info=True,
                )
                return False
        cursor = await self._db.execute(
            "SELECT 1 FROM bookings WHERE work_item_id = ? AND actual_start IS NOT NULL LIMIT 1", (item.id,),
        )
        return await cursor.fetchone() is None

    async def assign_work_item(
```

**W5** (`:11373-11378`, the push decides its intent before it writes)

SEARCH:
```python
            booking = await self._assign_work_item(item, resource, source)
            if booking is None:
                return None
            updated_item = await self.get_work_item(work_item_id) or item
        await self._publish_assignment(updated_item, booking, resource, source=source)
        return booking
```

REPLACE:
```python
            # BF-1077 (#2143 B1): decided on the item as it was before this push writes (its status and bookings).
            task_intent = "work_item_assigned"
            if self._dispatcher is not None and await self._push_is_run_by_assignee(item):
                task_intent = "work_item_dispatched"
            booking = await self._assign_work_item(item, resource, source)
            if booking is None:
                return None
            updated_item = await self.get_work_item(work_item_id) or item
        await self._publish_assignment(
            updated_item, booking, resource, source=source, task_intent=task_intent,
        )
        return booking
```

**W6** (`:11380-11383`, `_publish_assignment` takes the intent)

SEARCH:
```python
    async def _publish_assignment(
        self, item: WorkItem, booking: Booking, resource: BookableResource, *,
        source: str, claimed: bool = False, agent_pull: bool = False,
    ) -> None:
```

REPLACE:
```python
    async def _publish_assignment(
        self, item: WorkItem, booking: Booking, resource: BookableResource, *,
        source: str, claimed: bool = False, agent_pull: bool = False,
        task_intent: str = "work_item_assigned",
    ) -> None:
```

**W7** (`:11414-11424`, the intent and the booking id)

SEARCH:
```python
                    source_id=item.id,
                    event_type="work_item_assigned",
                    priority=Priority.NORMAL,
                    payload={
                        "work_item_id": item.id,
                        "title": item.title,
                        "description": item.description,
                        "work_type": item.work_type,
                        "status": "scheduled",
                        "assigned_by": source,
                    },
```

REPLACE:
```python
                    source_id=item.id,
                    event_type=task_intent,
                    priority=Priority.NORMAL,
                    payload={
                        "work_item_id": item.id,
                        "title": item.title,
                        "description": item.description,
                        "work_type": item.work_type,
                        "status": "scheduled",
                        "assigned_by": source,
                        # BF-1077: AD-839's handler admits a push by starting exactly this booking.
                        "booking_id": booking.id,
                    },
```

**W8** (`:11430-11434`, BF-810's warning names the intent sent)

SEARCH:
```python
                    logger.warning(
                        "AD-654d: work_item_assigned for %s reached no agent "
                        "(rejected=%d unroutable=%d); booking still stands",
                        item.id, _res.rejected, _res.unroutable,
                    )
```

REPLACE:
```python
                    logger.warning(
                        "AD-654d: %s for %s reached no agent "
                        "(rejected=%d unroutable=%d); booking still stands",
                        task_intent, item.id, _res.rejected, _res.unroutable,
                    )
```

**W9** (`:11573-11584`, `start_booking` compare-and-set)

SEARCH:
```python
    async def start_booking(self, booking_id: str) -> Booking | None:
        """Transition booking: scheduled → active."""
        if not self._db:
            return None
        async with self._booking_transaction():
            booking = await self.get_booking(booking_id)
            await self._guard_owned_booking(booking_id)
            if not booking or booking.status != "scheduled":
                return None
            item = await self.get_work_item(booking.work_item_id)
            if item is not None and item.work_type == "crew_session":
                raise ValueError("crew_session_write_reserved")
```

REPLACE:
```python
    async def start_booking(
        self, booking_id: str, *,
        expected_status: str | None = None, expected_assigned_to: str | None = None,
    ) -> Booking | None:
        """Transition booking: scheduled → active.

        BF-1077 (#2143 B1): the keywords make the start a compare-and-set, read in this transaction: the booking's
        resource must be ``expected_assigned_to``, and its item must exist with ``expected_status`` and that assignee.
        Otherwise None is returned and nothing is written or emitted.
        """
        if not self._db:
            return None
        async with self._booking_transaction():
            booking = await self.get_booking(booking_id)
            await self._guard_owned_booking(booking_id)
            if not booking or booking.status != "scheduled":
                return None
            if expected_assigned_to is not None and booking.resource_id != expected_assigned_to:
                return None
            item = await self.get_work_item(booking.work_item_id)
            if item is not None and item.work_type == "crew_session":
                raise ValueError("crew_session_write_reserved")
            if (expected_status is not None or expected_assigned_to is not None) and (
                item is None
                or (expected_status is not None and item.status != expected_status)
                or (expected_assigned_to is not None and item.assigned_to != expected_assigned_to)
            ):
                return None
```

**W10** (`:11591-11599`, the end of `start_booking`: the board's frame, D6)

SEARCH:
```python
            if item is not None:
                await self._db.execute(
                    "UPDATE work_items SET status = 'in_progress', updated_at = ? WHERE id = ?",
                    (now, booking.work_item_id),
                )
            updated = await self.get_booking(booking_id)
        await self._refresh_snapshot_cache()
        self._emit(EventType.BOOKING_STARTED, {"booking": updated.to_dict() if updated else {}})
        return updated
```

REPLACE:
```python
            moved = None
            if item is not None:
                await self._db.execute(
                    "UPDATE work_items SET status = 'in_progress', updated_at = ? WHERE id = ?",
                    (now, booking.work_item_id),
                )
                moved = dataclasses.replace(item, status="in_progress", updated_at=now)
            updated = await self.get_booking(booking_id)
        # BF-1077 (#2143 B1): the start is committed and is the claim. A failure to publish it is logged and the started
        # booking is returned, as _publish_assignment treats its own: a caller told nothing started would leave an
        # active booking that no run follows.
        try:
            await self._refresh_snapshot_cache()
        except Exception:
            logger.warning(
                "BF-1077: booking %s is started (committed); the snapshot refresh after it failed and the start stands",
                booking_id, exc_info=True,
            )
        if moved is not None and updated is not None:
            # The board does not read BOOKING_STARTED. This frame makes it re-read the item and carries the started
            # booking, as the assignment frame carries its booking.
            try:
                self._emit(EventType.WORK_ITEM_UPDATED, {
                    "work_item": self._event_work_item_projection(moved), "booking": updated.to_dict(),
                })
            except Exception:
                logger.warning(
                    "BF-1077: booking %s is started (committed); its work_item_updated frame was not delivered and the "
                    "start stands", booking_id, exc_info=True,
                )
        try:
            self._emit(EventType.BOOKING_STARTED, {"booking": updated.to_dict() if updated else {}})
        except Exception:
            logger.warning(
                "BF-1077: booking %s is started (committed); its booking_started frame was not delivered and the start "
                "stands", booking_id, exc_info=True,
            )
        return updated
```

W9 and W10 do not overlap (W9 ends at `raise ValueError("crew_session_write_reserved")`, `:11584`; W10 begins at `if item is not None:`, `:11591`). The W10 block occurs once: its SQL string also appears at `:7322`, but there on one line with `(now, child.id),`; the `BOOKING_STARTED` emit line occurs once (`:11598`). `dataclasses` is imported (`:18`), `Callable` is used in the module (`:2768`), `AGENT_WORK_METADATA_KEY` is a module constant (`:1686`), `_standalone_pull_item` is the store's static method (`:10993-11006`, it tests `type(item.metadata) is dict` first, so W4's `in item.metadata` reads run only on a dict), `logger` is the module logger. W4, W5 and W6 are adjacent but disjoint (W4 ends at `async def assign_work_item(`, `:11347`; W5 spans `:11373-11378`; W6 begins at `:11380`).

### Section 2: `src/probos/cognitive/cognitive_agent.py`

**C1** (`:1175-1179`, the module function before `class CognitiveAgent`)

SEARCH:
```python
    status = infrastructure.get("llm_status")
    return status if isinstance(status, str) else "operational"


class CognitiveAgent(BaseAgent):
```

REPLACE:
```python
    status = infrastructure.get("llm_status")
    return status if isinstance(status, str) else "operational"


async def _start_pushed_booking(store: Any, booking_id: Any, agent_id: str) -> bool:
    """BF-1077 (#2143 B1): admit a Captain's push by starting its own booking, before the run.

    The push names the booking it made. Starting it is one compare-and-set in the store's booking transaction: the
    booking still scheduled and this agent's, its item still ``scheduled`` and assigned to this agent. Anything else
    (unassigned, reassigned, parked, already started, ended) is refused and nothing is written. A missing store or
    booking id, or a start that raises, refuses too: running the work twice is the worse failure, and the booking
    stays visible on the board.
    """
    if store is None or type(booking_id) is not str or not booking_id:
        return False
    try:
        started = await store.start_booking(
            booking_id, expected_status="scheduled", expected_assigned_to=agent_id,
        )
    except Exception:
        logger.warning(
            "BF-1077: booking %s could not be started for %s; the push is not run", booking_id, agent_id,
            exc_info=True,
        )
        return False
    return started is not None


class CognitiveAgent(BaseAgent):
```

**C2** (`:2323-2327`, the top of `_handle_work_item_dispatch`: the admission)

SEARCH:
```python
        agent simply produces no acknowledgment.
        """
        params = intent.params or {}
        work_item_id = params.get("work_item_id", "")
        title = (params.get("title") or "").strip()
```

REPLACE:
```python
        agent simply produces no acknowledgment.
        """
        params = intent.params or {}
        work_item_id = params.get("work_item_id", "")
        # BF-1077 (#2143 B1): a Captain's push runs only if starting its own booking now succeeds; that start is its
        # claim. The Dispatcher writes ``_source_type`` after the payload (activation/dispatcher.py), so a payload
        # cannot set it. Every other delivery is handled as before.
        pushed = params.get("_source_type") == "workforce"
        if pushed and not await _start_pushed_booking(
            getattr(self._runtime, "work_item_store", None) if self._runtime else None,
            params.get("booking_id"), self.id,
        ):
            logger.info(
                "BF-1077: a pushed delivery of work_item %s to %s is not run: its booking %s is no longer scheduled "
                "for this agent with the item scheduled and assigned to it; the item and its bookings stay as they are",
                work_item_id, self.id, params.get("booking_id"),
            )
            return IntentResult(
                intent_id=intent.id, agent_id=self.id, success=False,
                error="work_item_delivery_stale", confidence=self.confidence,
            )
        title = (params.get("title") or "").strip()
```

**C3** (`:2478-2480`, BF-607 leaves a push alone)

SEARCH:
```python
                current = await store.get_work_item(work_item_id)
                if current is not None and not current.assigned_to:
                    await store.update_work_item(work_item_id, assigned_to=self.id)
```

REPLACE:
```python
                current = await store.get_work_item(work_item_id)
                # BF-1077: a push was claimed by its booking start; an unassign made during its run is not undone.
                if current is not None and not current.assigned_to and not pushed:
                    await store.update_work_item(work_item_id, assigned_to=self.id)
```

**C4** (`:2493-2494`, the claim's move leaves a push alone)

SEARCH:
```python
            read_status = current.status if current is not None else None
            if read_status is None:
```

REPLACE:
```python
            read_status = current.status if current is not None else None
            if pushed:
                # BF-1077 (#2143 B1): the booking start before the run moved this push's item; a reassignment made
                # during the run is not moved for the new assignee.
                pass
            elif read_status is None:
```

C1-C4 do not overlap. Each SEARCH occurs once (`agent simply produces no acknowledgment.` only at `:2323`; `if current is not None and not current.assigned_to:` only at `:2479`; `read_status = current.status if current is not None else None` only at `:2493`). The refusal sits before the AD-1275 task message (`:2361-2376`), the AD-1360 registry adoption (`:2406-2409`), the AD-1378 run marker (`:2413`) and the run. `logger`, `Any` and `IntentResult` are already imported.

### Section 3: `src/probos/startup/finalize.py`

**F1** (`:3206-3208`, the router's predicate into the store)

SEARCH:
```python
        emit_event=emit_fn,
    )

    # AD-581a: register WorkItemRouter as listener for WORK_ITEM_CREATED.
```

REPLACE:
```python
        emit_event=emit_fn,
    )
    # BF-1077 (#2143 B1): the store asks the router's own predicate whether a push is the router's to deliver.
    work_item_store = getattr(runtime, "work_item_store", None)
    if work_item_store is not None:
        work_item_store.attach_dispatch_predicate(runtime.work_item_router.is_dispatchable)

    # AD-581a: register WorkItemRouter as listener for WORK_ITEM_CREATED.
```

The SEARCH occurs once (the comment line only at `:3208`).

### Section 4: `tests/test_ad654d_internal_emitters.py`

**T1** (`:585`)

SEARCH:
```python
    """WorkItemStore emits work_item_assigned TaskEvent on assign."""
```

REPLACE:
```python
    """WorkItemStore sends the assigned agent a TaskEvent (BF-1077: a push nothing else runs is work_item_dispatched)."""
```

**T2** (`:613-617`)

SEARCH:
```python
        disp.dispatch.assert_called_once()
        event: TaskEvent = disp.dispatch.call_args[0][0]
        assert event.event_type == "work_item_assigned"
        assert event.target.agent_id == "agent-eng"
        assert event.priority == Priority.NORMAL
```

REPLACE:
```python
        disp.dispatch.assert_called_once()
        event: TaskEvent = disp.dispatch.call_args[0][0]
        # BF-1077 (#2143 B1): an open task with no router bound is the push's own to run, so it goes as the intent
        # AD-839's handler acts on; a legacy claim keeps work_item_assigned (test_work_item_legacy_claim_emits_taskevent).
        assert event.event_type == "work_item_dispatched"
        assert event.target.agent_id == "agent-eng"
        assert event.priority == Priority.NORMAL
```

**T3** (`:880-883`)

SEARCH:
```python
            assert any(
                "work_item_assigned" in r.message and "reached no agent" in r.message
                for r in caplog.records
            ), "no warning for an unheard assignment notification"
```

REPLACE:
```python
            # BF-1077 (#2143 B1): the warning names the intent the push sent.
            assert any(
                "work_item_dispatched" in r.message and "reached no agent" in r.message
                for r in caplog.records
            ), "no warning for an unheard assignment notification"
```

### Section 5: `ui/src/store/__tests__/workItemReconciliation.test.ts`

**U1** (`:1338-1344`, one case after the booking upsert on `work_item_assigned`)

SEARCH:
```ts
  it('keeps the booking upsert on work_item_assigned', async () => {
    answer(() => reply(503, {}));
    const booking = { id: 'b-1', resource_id: 'worker-a', work_item_id: 'x' } as unknown as BookingView;
    useStore.getState().handleEvent(frame('work_item_assigned', { work_item: wire('x', 'scheduled'), booking }, 1));
    await workItemReconciler.whenIdle();
    expect(useStore.getState().workBookings).toEqual([booking]);
  });
```

REPLACE:
```ts
  it('keeps the booking upsert on work_item_assigned', async () => {
    answer(() => reply(503, {}));
    const booking = { id: 'b-1', resource_id: 'worker-a', work_item_id: 'x' } as unknown as BookingView;
    useStore.getState().handleEvent(frame('work_item_assigned', { work_item: wire('x', 'scheduled'), booking }, 1));
    await workItemReconciler.whenIdle();
    expect(useStore.getState().workBookings).toEqual([booking]);
  });

  // BF-1077 (#2143 B1): a booking start sends work_item_updated with the started booking; the same case replaces it.
  it('replaces the booking carried by work_item_updated', async () => {
    answer(() => reply(503, {}));
    const scheduled = { id: 'b-1', resource_id: 'worker-a', work_item_id: 'x', status: 'scheduled' } as unknown as BookingView;
    const active = { id: 'b-1', resource_id: 'worker-a', work_item_id: 'x', status: 'active' } as unknown as BookingView;
    useStore.setState({ workBookings: [scheduled] });
    useStore.getState().handleEvent(frame('work_item_updated', { work_item: wire('x', 'in_progress'), booking: active }, 1));
    await workItemReconciler.whenIdle();
    expect(useStore.getState().workBookings).toEqual([active]);
  });
```

### Section 6: `tests/test_bf1077_work_item_assigned_reaches_the_assignee.py` (new file, full; N1)

```python
"""BF-1077 (#2143 B1): the Captain's push reaches the assignee when nothing else runs the item.

Contract: prompts/bf-1077-work-item-assigned-reaches-the-assignee.md (D1-D6). Real: the workforce router
(``POST /api/work-items/{id}/assign`` over httpx's ASGI transport), ``WorkItemStore`` on tmp_path with the production
admission (``ProbOSRuntime.resolve_workforce_pull_resource`` on a runtime object that carries only the resolver's
attributes, as tests/test_ad1187_agent_work_pull.py builds it), the AD-654c ``Dispatcher``, two ``TrainingAgent``s
(Tucker, O'Brien) whose cognitive lifecycle records instead of thinking, each with a real ``AgentCognitiveQueue`` run by
its own processor (priority, then age), the ``WorkItemRouter`` (``HybridDispatchConfig`` defaults) whose
``is_dispatchable`` is bound into the store as startup binds it, the hub's WebSocket ingress validator, and startup's
``_wire_hybrid_dispatch``. Stand-ins, named: the agent registry (``_Registry``), the admission's ontology and trust reads
(``_Ontology``, ``_Trust``), the router's department dispatcher (``_Route``: a direct decision for a named agent, or a
broadcast), the chat thread store (``_ThreadStore``), each agent's runtime (``_Runtime``: the agentic run is off, so
AD-839's handler takes its single-shot path), a store whose booking start raises (``_BrokenStore``), and the wiring
test's store (``_PredicateSink``). No LLM runs; a queue wait is bounded only as a safety net.

Red at the base src: X1 (4), X3 (2), X4 (2), X5 (3), X10[push_board_edit], X11 (5), X12, X13, X14, X16 (5). Green at the
base by design: X2 (8), X6 (8), X7, X8, X9 (2), X10[router_board_edit, router_legacy_claim], X15: pushes the assignee does
not run, the router's deliveries and a promoted turn's run stay as they are (contract section 5). X15 also drives AD-1165's
real ``run_with_promotion`` on the real store and ``ChatThreadStore``.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI

from probos.activation.dispatcher import Dispatcher
from probos.cognitive.queue import AgentCognitiveQueue
from probos.cognitive.training_officer import TrainingAgent
from probos.cognitive.turn_promotion import PROMOTION_SOURCE, run_with_promotion
from probos.config import HybridDispatchConfig, SystemConfig
from probos.events import EventType
from probos.mesh.department_dispatcher import RoutingDecision, RoutingMode
from probos.mesh.work_item_router import WorkItemRouter
from probos.routers import workforce as workforce_router
from probos.routers.deps import get_runtime, get_ws_broadcast
from probos.runtime import ProbOSRuntime
from probos.startup.finalize import _wire_hybrid_dispatch
from probos.threads import ChatThreadStore
from probos.types import AgentState, IntentMessage, IntentResult
from probos.workforce import AGENT_WORK_METADATA_KEY, BookableResource, WorkItemStore
from probos.ws_event_stream import WSEventStreamHub

CA_LOGGER = "probos.cognitive.cognitive_agent"
WF_LOGGER = "probos.workforce"
OTHER = "operations_officer-0"


class _Registry:
    """The agent registry: the Dispatcher resolves an agent-id target with ``get`` and a broadcast with ``all``; the
    admission reads both."""

    def __init__(self, *agents: Any) -> None:
        self.agents = {agent.id: agent for agent in agents}

    def get(self, agent_id: str) -> Any:
        return self.agents.get(agent_id)

    def all(self) -> list[Any]:
        return list(self.agents.values())


class _Ontology:
    """The one ontology read the admission's identity check makes (``get_agent_department``)."""

    def get_agent_department(self, agent_type: str) -> str:
        return "operations"


class _Trust:
    """The trust read of the admission: 0.75, a commander (``Rank.from_trust``)."""

    def get_score(self, agent_id: str) -> float:
        return 0.75


class _RecordingQueue(AgentCognitiveQueue):
    """The real queue. It keeps each intent it accepted and, when its own processor runs (``_drain``), each
    (intent, result) its handler returned, in the order handled."""

    def __init__(self, *, handler: Any, **kwargs: Any) -> None:
        self.accepted: list[Any] = []
        self.handled: list[tuple[Any, Any]] = []
        self._progress = asyncio.Event()

        async def _record(intent: Any) -> Any:
            result = None
            try:
                result = await handler(intent)
                return result
            finally:
                self.handled.append((intent, result))
                self._progress.set()

        super().__init__(handler=_record, **kwargs)

    def enqueue(self, intent: Any, priority: Any, *, js_msg: Any | None = None) -> bool:
        ok = super().enqueue(intent, priority, js_msg=js_msg)
        if ok:
            self.accepted.append(intent)
        return ok

    async def handled_count(self, count: int) -> None:
        while len(self.handled) < count:
            self._progress.clear()
            await self._progress.wait()


class _Route:
    """Stands in for the router's ``DepartmentDispatcher``: a direct decision for ``agent_id`` (its Hebbian pick), or
    a broadcast when ``agent_id`` is None (no confident pick)."""

    def __init__(self, agent_id: str | None) -> None:
        self.agent_id = agent_id

    def route(self, *, intent: str, candidates: list[str], work_item: Any) -> RoutingDecision:
        if self.agent_id is None:
            return RoutingDecision(
                mode=RoutingMode.BROADCAST, agent_id=None, confidence=0.0, runner_up_weight=0.0,
                reason="test_broadcast", department_id=None,
            )
        return RoutingDecision(
            mode=RoutingMode.DIRECT, agent_id=self.agent_id, confidence=1.0, runner_up_weight=0.0,
            reason="test_route", department_id=None,
        )


class _ThreadStore:
    """Stands in for the chat thread store: the one default thread the handler writes to (test_bf900's copy)."""

    def __init__(self) -> None:
        self.thread = SimpleNamespace(id="thread-1")
        self.messages: list[dict[str, Any]] = []

    def get_or_create_default_for_agent(self, agent_id: str, agent_callsign: str) -> Any:
        return self.thread

    def append_message(
        self, thread_id: str, *, author_id: str, role: str, body: str, metadata: dict | None = None, **_kw: Any,
    ) -> None:
        self.messages.append({"thread_id": thread_id, "author_id": author_id, "role": role, "body": body})


class _Runtime(SimpleNamespace):
    """Exactly the attributes the AD-839 handler reads here; every other read is a getattr default."""


class _BrokenStore:
    """A work item store whose booking start raises (a closed database)."""

    async def start_booking(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("the work item database is not open")


class _PredicateSink:
    """The wiring test's store: it records what startup binds as the router's predicate."""

    def __init__(self) -> None:
        self.bound: list[Any] = []

    def attach_dispatch_predicate(self, predicate: Any) -> None:
        self.bound.append(predicate)


class _Moves:
    """The store's ``emit_event``: every frame, in order, as (type, data). A type in ``fail_once`` is recorded, then
    raises once: a board listener that fails (X16)."""

    def __init__(self) -> None:
        self.frames: list[tuple[str, dict[str, Any]]] = []
        self.fail_once: set[str] = set()

    def __call__(self, event_type: Any, data: dict[str, Any]) -> None:
        kind = getattr(event_type, "value", event_type)
        self.frames.append((kind, data))
        if kind in self.fail_once:
            self.fail_once.discard(kind)
            raise RuntimeError(f"a board listener of {kind} failed")


def _member(store: WorkItemStore, agent_id: str | None = None) -> SimpleNamespace:
    """A real TrainingAgent marked active (his run loop is not started), with a recording lifecycle, his own DM thread
    store and runtime, and his own real queue whose processor hands each intent to ``handle_intent``."""
    agent = TrainingAgent(
        pool="training_officer", llm_client=MagicMock(), runtime=None, **({"agent_id": agent_id} if agent_id else {}),
    )
    agent.state = AgentState.ACTIVE

    def _answer(intent: Any, *_args: Any, **_kwargs: Any) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=agent.id, success=True, result="On it.", confidence=0.5)

    lifecycle = AsyncMock(side_effect=_answer)
    agent._run_cognitive_lifecycle = lifecycle  # records that cognition would start
    threads = _ThreadStore()
    agent._runtime = _Runtime(
        work_item_store=store,
        config=SimpleNamespace(agentic_dispatch=SimpleNamespace(enabled=False)),
        chat_thread_store=threads,
    )
    queue = _RecordingQueue(agent_id=agent.id, handler=agent.handle_intent)
    return SimpleNamespace(agent=agent, id=agent.id, lifecycle=lifecycle, answer=_answer, threads=threads, queue=queue)


@pytest.fixture
async def ship(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """The real route, store, Dispatcher, queues and router, with the production admission; Tucker and O'Brien
    aboard."""
    moves = _Moves()
    admission = object.__new__(ProbOSRuntime)  # the resolver's attributes only (tests/test_ad1187_agent_work_pull.py)
    store = WorkItemStore(
        db_path=str(tmp_path / "work.db"), emit_event=moves, tick_interval=1000,
        pull_resource_resolver=admission.resolve_workforce_pull_resource,
    )
    await store.start()
    try:
        tucker = _member(store)
        obrien = _member(store, OTHER)
        for member, callsign in ((tucker, "Tucker"), (obrien, "O'Brien")):
            store.register_resource(
                BookableResource(resource_id=member.id, agent_type="training_officer", callsign=callsign),
            )
        registry = _Registry(tucker.agent, obrien.agent)
        admission.registry = registry
        admission.ontology = _Ontology()
        admission.trust_network = _Trust()
        admission.work_item_store = store
        dispatcher = Dispatcher(
            registry=registry, ontology=None, get_queue={tucker.id: tucker.queue, obrien.id: obrien.queue}.get,
        )
        store.attach_dispatcher(dispatcher)
        routes = _Route(tucker.id)
        router = WorkItemRouter(
            dispatcher=dispatcher, department_dispatcher=routes, registry=registry, config=HybridDispatchConfig(),
        )
        # As startup binds it (_wire_hybrid_dispatch). The base has no such seam, so the red-first run of this file on
        # the base skips the binding; X13 pins the seam and its wiring.
        attach = getattr(store, "attach_dispatch_predicate", None)
        if attach is not None:
            attach(router.is_dispatchable)
        app = FastAPI()
        app.include_router(workforce_router.router)
        route_runtime = SimpleNamespace(work_item_store=store)
        app.dependency_overrides[get_runtime] = lambda: route_runtime
        app.dependency_overrides[get_ws_broadcast] = lambda: (lambda _event: None)
        yield SimpleNamespace(
            store=store, moves=moves, tucker=tucker, obrien=obrien, registry=registry, dispatcher=dispatcher,
            app=app, router=router, routes=routes,
        )
    finally:
        await store.stop()


async def _push(ship: SimpleNamespace, work_item_id: str, resource_id: str) -> dict[str, Any]:
    """The Captain's push as the HXI sends it (``{"resource_id": ...}`` only); returns the booking it answers with."""
    transport = httpx.ASGITransport(app=ship.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(f"/api/work-items/{work_item_id}/assign", json={"resource_id": resource_id})
    assert response.status_code == 200, response.text  # the route's answer is unchanged
    return response.json()["booking"]


async def _item(
    ship: SimpleNamespace, title: str, *, work_type: str = "task", moves: tuple[str, ...] = (), **fields: Any,
) -> Any:
    """A work item made by the Captain, then moved through the board's own transitions."""
    item = await ship.store.create_work_item(
        title=title, description=f"{title}.", work_type=work_type, created_by="captain", **fields,
    )
    for status in moves:
        assert await ship.store.transition_work_item(item.id, status) is not None  # premise: the move is allowed
    return await ship.store.get_work_item(item.id)


async def _dispatchable(ship: SimpleNamespace, title: str, *, priority: int = 3) -> Any:
    """An open task the router delivers (``metadata["dispatchable"]``, as AD-845's delegated task is made)."""
    return await _item(ship, title, priority=priority, metadata={"dispatchable": True})


async def _route_created(ship: SimpleNamespace, item: Any, *, to: str | None) -> None:
    """The router's creation path: the store's own ``work_item_created`` frame, in the runtime's envelope, routed to
    ``to`` (a broadcast when None)."""
    ship.routes.agent_id = to
    queues = (ship.tucker.queue, ship.obrien.queue)
    before = sum(len(queue.accepted) for queue in queues)
    data = next(d for kind, d in ship.moves.frames if kind == "work_item_created" and d["work_item"]["id"] == item.id)
    await ship.router.on_work_item_created({"type": "work_item_created", "data": data})
    # premise: the router delivered it (on_work_item_created swallows errors)
    assert sum(len(queue.accepted) for queue in queues) == before + (1 if to else 2)


async def _route_now(ship: SimpleNamespace, work_item_id: str) -> None:
    """The router as AD-855's resume and AD-875's sweep call it: ``dispatch_work_item`` on the item as it is now."""
    ship.routes.agent_id = ship.tucker.id
    assert await ship.router.dispatch_work_item((await ship.store.get_work_item(work_item_id)).to_dict()) is True


async def _drain(queue: _RecordingQueue, count: int) -> list[tuple[Any, Any]]:
    """Runs the queue's own processor until it has handled ``count`` more intents; returns those, in order."""
    start = len(queue.handled)
    await queue.start()
    try:
        await asyncio.wait_for(queue.handled_count(start + count), timeout=10)  # a safety net, not a wait on the clock
    finally:
        await queue.shutdown()
    return list(queue.handled[start:])


def _outcomes(handled: list[tuple[Any, Any]]) -> list[tuple[str, Any, Any, Any]]:
    """(intent, sender, success, error) per handled delivery; a delivery the agent does not act on (``handle_intent``
    returns None, as for ``work_item_assigned``) has success and error None."""
    return [
        (
            intent.intent, intent.params.get("_source_type"),
            None if result is None else result.success, None if result is None else result.error,
        )
        for intent, result in handled
    ]


def _not_run(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The handler's INFO lines for a push it does not run."""
    return [
        rec.getMessage() for rec in caplog.records
        if rec.name == CA_LOGGER and rec.levelno == logging.INFO
        and rec.getMessage().startswith("BF-1077: a pushed delivery")
    ]


def _claim_failures(caplog: pytest.LogCaptureFixture) -> list[str]:
    """WARNINGs of the after-run claim: BF-900's refusal, AD-839's raise, the registry's refused edge."""
    return [
        rec.getMessage() for rec in caplog.records
        if rec.name in (CA_LOGGER, WF_LOGGER) and rec.levelno >= logging.WARNING
        and rec.getMessage().startswith(("BF-900", "AD-839", "Invalid transition"))
    ]


@pytest.mark.parametrize(("work_type", "moves"), [
    ("task", ()), ("work_order", ()), ("work_order", ("open", "scheduled")), ("duty", ()),
], ids=["task-open", "work_order-draft", "work_order-scheduled", "duty-scheduled"])
async def test_a_push_of_an_item_nothing_else_runs_starts_its_booking_and_runs_the_assignee_once(
    ship: SimpleNamespace, work_type: str, moves: tuple[str, ...], caplog: pytest.LogCaptureFixture,
) -> None:
    """X1 (D1, D3, D4, D5). An item no router delivers, not agent work, never started, pushed from draft, open or
    scheduled: Tucker's queue holds one ``work_item_dispatched`` naming the push's booking; his queue processor runs
    it once, the Captain's task and his answer are in his DM thread, and the booking start moved booking and item."""
    caplog.set_level(logging.INFO)
    item = await _item(ship, "Calibrate the sensor array", work_type=work_type, moves=moves)
    booking = await _push(ship, item.id, ship.tucker.id)
    assert booking["status"] == "scheduled" and booking["resource_id"] == ship.tucker.id  # premise: the push booked

    assert [(i.intent, i.params["_source_type"], i.params.get("booking_id")) for i in ship.tucker.queue.accepted] == [
        ("work_item_dispatched", "workforce", booking["id"]),
    ]

    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "workforce", True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    task = ship.tucker.lifecycle.await_args.args[0]
    assert task.intent == "direct_message" and task.params["from"] == "captain"
    assert "Calibrate the sensor array" in task.params["text"]
    assert [m["role"] for m in ship.tucker.threads.messages] == ["captain", "agent"]
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == ship.tucker.id
    started = await ship.store.get_booking(booking["id"])
    assert started.status == "active" and started.actual_start is not None
    assert _claim_failures(caplog) == [] and _not_run(caplog) == []


_NOTICES: dict[str, tuple[dict[str, Any], str, tuple[str, ...]]] = {
    "dispatchable_metadata": ({"metadata": {"dispatchable": True}}, "task", ()),  # clause a
    "dispatchable_tag": ({"tags": ["consultation"]}, "task", ()),  # clause a (HybridDispatchConfig's default tag)
    "blocked": ({}, "task", ("blocked",)),  # clause d
    "in_progress": ({}, "work_order", ("open", "blocked", "in_progress")),  # clause d (unassigned, by the board)
    "card": ({}, "card", ()),  # clause c: a card has no in_progress status
    "agent_work": ({"metadata": {AGENT_WORK_METADATA_KEY: {"kind": "request"}}}, "task", ()),  # clause b
    "thread_bound": ({"metadata": {"thread_id": "thread-7"}}, "task", ()),  # clause b: AD-1165's promoted-turn key
    "published_for_pull": ({"metadata": {"agent_pull": {"version": 1, "scope": "ship"}}}, "task", ()),  # clause b
}


@pytest.mark.parametrize("case", list(_NOTICES))
async def test_a_push_of_an_item_its_assignee_does_not_run_stays_a_notice_as_on_the_base(
    ship: SimpleNamespace, case: str,
) -> None:
    """X2 (D1, clauses a-d). An item the router delivers, started work, a card, or agent-created work: the push is
    answered and booked as before and sends ``work_item_assigned``, which the agent does not act on. Nothing runs and
    item and booking stay scheduled, as on the base."""
    fields, work_type, moves = _NOTICES[case]
    item = await _item(ship, "Purge the plasma vents", work_type=work_type, moves=moves, **fields)
    booking = await _push(ship, item.id, ship.tucker.id)

    assert [i.intent for i in ship.tucker.queue.accepted] == ["work_item_assigned"]
    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_assigned", "workforce", None, None)]
    assert ship.tucker.lifecycle.await_count == 0 and ship.tucker.threads.messages == []
    current = await ship.store.get_work_item(item.id)
    assert current.status == "scheduled" and current.assigned_to == ship.tucker.id
    assert (await ship.store.get_booking(booking["id"])).status == "scheduled"


@pytest.mark.parametrize("then", ["unassign", "unassign_and_push_to_obrien"])
async def test_an_unassign_during_a_pushed_run_is_kept_and_a_new_push_of_that_item_stays_a_notice(
    ship: SimpleNamespace, then: str, caplog: pytest.LogCaptureFixture,
) -> None:
    """X3 (D1 clause e, D5; review round 3 F4). While Tucker runs a pushed item, the Captain unassigns it (and pushes
    it to O'Brien). Tucker's run is not stopped (no cancellation path exists) and runs once; the claim after it does
    not undo the Captain's edit; the item had a started booking, so O'Brien's push is a notice and he runs nothing."""
    caplog.set_level(logging.INFO)
    item = await _item(ship, "Realign the deflector dish")
    first = await _push(ship, item.id, ship.tucker.id)
    assert [i.intent for i in ship.tucker.queue.accepted] == ["work_item_dispatched"]  # premise: the push is a delivery
    second: list[dict[str, Any]] = []

    async def _the_captain_acts_during_the_run(intent: Any, *args: Any, **kwargs: Any) -> IntentResult:
        assert await ship.store.unassign_work_item(item.id, reason="captain")
        if then == "unassign_and_push_to_obrien":
            second.append(await _push(ship, item.id, ship.obrien.id))
        return ship.tucker.answer(intent, *args, **kwargs)

    ship.tucker.lifecycle.side_effect = _the_captain_acts_during_the_run
    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "workforce", True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    gone = await ship.store.get_booking(first["id"])
    assert gone.status == "cancelled" and gone.actual_start is not None
    current = await ship.store.get_work_item(item.id)
    if then == "unassign":
        assert current.status == "open" and current.assigned_to is None  # the claim after the run did not undo it
        assert ship.obrien.queue.accepted == []
    else:
        assert current.status == "scheduled" and current.assigned_to == ship.obrien.id
        assert [i.intent for i in ship.obrien.queue.accepted] == ["work_item_assigned"]
        notice = await _drain(ship.obrien.queue, 1)
        assert _outcomes(notice) == [("work_item_assigned", "workforce", None, None)]
        assert ship.obrien.lifecycle.await_count == 0
        assert (await ship.store.get_booking(second[0]["id"])).status == "scheduled"
    assert _claim_failures(caplog) == []


@pytest.mark.parametrize("to", ["obrien", "tucker"])
async def test_a_push_unassigned_and_pushed_again_before_its_delivery_runs_once_on_the_new_booking(
    ship: SimpleNamespace, to: str, caplog: pytest.LogCaptureFixture,
) -> None:
    """X4 (D3, D4). Pushed to Tucker, unassigned, pushed again (to O'Brien or to Tucker) before either delivery is
    handled. The first delivery names a cancelled booking: it is refused, writes nothing and logs one INFO line. The
    second starts its own booking and runs once."""
    caplog.set_level(logging.INFO)
    target = ship.obrien if to == "obrien" else ship.tucker
    item = await _item(ship, "Reroute the EPS conduits")
    first = await _push(ship, item.id, ship.tucker.id)
    assert await ship.store.unassign_work_item(item.id, reason="captain")
    second = await _push(ship, item.id, target.id)
    assert [(i.intent, i.params.get("booking_id")) for i in ship.tucker.queue.accepted][0] == (
        "work_item_dispatched", first["id"],
    )  # premise: both pushes are deliveries
    assert [(i.intent, i.params.get("booking_id")) for i in target.queue.accepted][-1] == (
        "work_item_dispatched", second["id"],
    )

    frames_before = len(ship.moves.frames)
    on_tucker = await _drain(ship.tucker.queue, 1 if to == "obrien" else 2)

    assert _outcomes(on_tucker)[0] == ("work_item_dispatched", "workforce", False, "work_item_delivery_stale")
    if to == "obrien":
        assert ship.tucker.lifecycle.await_count == 0 and ship.tucker.threads.messages == []
        assert len(ship.moves.frames) == frames_before  # the refusal wrote nothing the board hears
        assert (await ship.store.get_work_item(item.id)).status == "scheduled"
        ran = await _drain(ship.obrien.queue, 1)
        assert _outcomes(ran) == [("work_item_dispatched", "workforce", True, None)]
    else:
        assert _outcomes(on_tucker)[1] == ("work_item_dispatched", "workforce", True, None)
    assert target.lifecycle.await_count == 1
    assert [m["role"] for m in target.threads.messages] == ["captain", "agent"]
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == target.id
    cancelled = await ship.store.get_booking(first["id"])
    assert cancelled.status == "cancelled" and cancelled.actual_start is None
    assert (await ship.store.get_booking(second["id"])).status == "active"
    lines = _not_run(caplog)
    assert len(lines) == 1 and item.id in lines[0] and first["id"] in lines[0]


@pytest.mark.parametrize("case", ["no_booking_id", "another_agents_booking", "store_raises"])
async def test_a_pushed_delivery_without_its_own_scheduled_booking_is_not_run(
    ship: SimpleNamespace, case: str, caplog: pytest.LogCaptureFixture,
) -> None:
    """X5 (D4). A workforce delivery to Tucker with no booking id, naming O'Brien's booking, or whose store cannot
    start a booking: refused with ``work_item_delivery_stale`` and one INFO line; no thread row, no lifecycle, no
    frame; O'Brien's booking and item untouched (a WARNING names the booking when the start raised)."""
    caplog.set_level(logging.INFO)
    item = await _item(ship, "Inspect the relays")
    theirs = await _push(ship, item.id, ship.obrien.id)  # O'Brien's push: his booking, the item his
    params: dict[str, Any] = {
        "work_item_id": item.id, "title": item.title, "description": item.description, "_source_type": "workforce",
    }
    if case != "no_booking_id":
        params["booking_id"] = theirs["id"]
    if case == "store_raises":
        ship.tucker.agent._runtime.work_item_store = _BrokenStore()
    frames_before = len(ship.moves.frames)

    result = await ship.tucker.agent.handle_intent(
        IntentMessage(intent="work_item_dispatched", params=params, target_agent_id=ship.tucker.id),
    )

    assert result is not None and (result.success, result.error) == (False, "work_item_delivery_stale")
    assert ship.tucker.lifecycle.await_count == 0 and ship.tucker.threads.messages == []
    assert len(ship.moves.frames) == frames_before
    assert (await ship.store.get_booking(theirs["id"])).status == "scheduled"
    current = await ship.store.get_work_item(item.id)
    assert current.status == "scheduled" and current.assigned_to == ship.obrien.id
    assert len(_not_run(caplog)) == 1
    raised = [
        rec.getMessage() for rec in caplog.records
        if rec.name == CA_LOGGER and rec.levelno == logging.WARNING and rec.getMessage().startswith("BF-1077: booking")
    ]
    assert len(raised) == (1 if case == "store_raises" else 0)


@pytest.mark.parametrize("priority", [5, 3])
@pytest.mark.parametrize("to", ["tucker", "obrien"])
@pytest.mark.parametrize("order", ["route_then_push", "push_then_route"])
async def test_a_router_delivery_and_a_push_of_a_dispatchable_item_run_it_once_as_on_the_base(
    ship: SimpleNamespace, order: str, to: str, priority: int,
) -> None:
    """X6 (D1 clause a; review rounds 2 and 3). The router delivers a dispatchable item to Tucker, and the Captain
    pushes it to Tucker or O'Brien, in either order, at priority 5 (the router's delivery is LOW, the push NORMAL) or
    3. The push is a notice, so the router's delivery is the one run, in every queue order and for one or two agents;
    the router's branch is untouched, so the item and booking end as on the base."""
    pushed = ship.tucker if to == "tucker" else ship.obrien
    item = await _dispatchable(ship, "Purge the plasma vents", priority=priority)
    if order == "route_then_push":
        await _route_created(ship, item, to=ship.tucker.id)
        booking = await _push(ship, item.id, pushed.id)
    else:
        booking = await _push(ship, item.id, pushed.id)
        await _route_created(ship, item, to=ship.tucker.id)
    queued = ship.tucker.queue.accepted + ship.obrien.queue.accepted
    assert sorted((i.intent, i.params["_source_type"]) for i in queued) == [
        ("work_item_assigned", "workforce"), ("work_item_dispatched", "work_item_router"),
    ]

    handled = await _drain(ship.tucker.queue, 2 if to == "tucker" else 1)
    if to == "obrien":
        handled += await _drain(ship.obrien.queue, 1)

    outcomes = _outcomes(handled)
    assert [o for o in outcomes if o[0] == "work_item_dispatched"] == [
        ("work_item_dispatched", "work_item_router", True, None),
    ]
    assert [o for o in outcomes if o[0] == "work_item_assigned"] == [("work_item_assigned", "workforce", None, None)]
    assert ship.tucker.lifecycle.await_count == 1 and ship.obrien.lifecycle.await_count == 0
    current = await ship.store.get_work_item(item.id)
    assert current.status == "scheduled" and current.assigned_to == pushed.id  # BF-607 and BF-900 as on the base
    assert (await ship.store.get_booking(booking["id"])).status == "scheduled"


async def test_a_broadcast_of_an_unassigned_item_runs_on_every_recipient_as_on_the_base(ship: SimpleNamespace) -> None:
    """X7 (policy a; review round 3 F1). A router broadcast reaches every crew agent; each recipient runs it, as BF-606
    describes (at least once), and the first claims it."""
    item = await _dispatchable(ship, "Scan for tachyon emissions")
    await _route_created(ship, item, to=None)

    handled = await _drain(ship.tucker.queue, 1) + await _drain(ship.obrien.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "work_item_router", True, None)] * 2
    assert ship.tucker.lifecycle.await_count == 1 and ship.obrien.lifecycle.await_count == 1
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == ship.tucker.id


async def test_an_ad855_resume_of_an_in_progress_item_still_runs(ship: SimpleNamespace) -> None:
    """X8 (the router branch untouched). Tucker's item was parked on a capability request and the Captain approved it:
    the resume moves it blocked -> in_progress and hands it to the router (capability_gap_driver.py ``_resume``,
    ``_redispatch``). The delivery runs."""
    item = await _dispatchable(ship, "Survey the nebula")
    await ship.store.update_work_item(item.id, assigned_to=ship.tucker.id)
    assert await ship.store.transition_work_item(item.id, "in_progress")
    assert await ship.store.transition_work_item(
        item.id, "blocked", metadata_patch={"blocked_reason": "capability", "capability_request_id": "req-1"},
    )
    assert await ship.store.transition_work_item(
        item.id, "in_progress", source="capability_gap_driver", expected_status="blocked",
        expected={"capability_request_id": "req-1"},
    )
    await _route_now(ship, item.id)

    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "work_item_router", True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == ship.tucker.id


@pytest.mark.parametrize("reason", ["assignee_live", "stalled"])
async def test_an_ad875_redispatch_still_runs(ship: SimpleNamespace, reason: str) -> None:
    """X9 (the router branch untouched). The Quartermaster re-dispatches an open item whose assignee is live
    (``live_redispatch``), or a stalled in_progress item after unassigning it (``clear_and_reroute``). The delivery
    runs; the rerouted item is claimed after the run (BF-607), as on the base."""
    item = await _dispatchable(ship, "Survey the nebula")
    await ship.store.update_work_item(item.id, assigned_to=ship.tucker.id)
    if reason == "stalled":
        assert await ship.store.transition_work_item(item.id, "in_progress")
        assert await ship.store.unassign_work_item(item.id, reason="quartermaster: assignee not live")
    await _route_now(ship, item.id)

    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "work_item_router", True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == ship.tucker.id


@pytest.mark.parametrize("case", ["router_board_edit", "router_legacy_claim", "push_board_edit"])
async def test_a_board_edit_or_a_legacy_claim_before_the_delivery_leaves_it_runnable(
    ship: SimpleNamespace, case: str,
) -> None:
    """X10 (review round 3 F2). A title edit, or O'Brien's legacy claim, made before Tucker's delivery is handled: the
    router's delivery runs, as on the base; a push's delivery runs too (its booking start reads status and assignee,
    which a title edit does not change)."""
    booking: dict[str, Any] | None = None
    if case == "push_board_edit":
        item = await _item(ship, "Purge the plasma vents")
        booking = await _push(ship, item.id, ship.tucker.id)
    else:
        item = await _dispatchable(ship, "Purge the plasma vents")
        await _route_created(ship, item, to=ship.tucker.id)
    if case == "router_legacy_claim":
        claimed = await ship.store.claim_work_item(ship.obrien.id, work_item_id=item.id)
        assert claimed is not None and claimed[0].assigned_to == ship.obrien.id  # premise: the legacy claim landed
    else:
        assert await ship.store.update_work_item(item.id, title="Purge the plasma vents now") is not None

    handled = await _drain(ship.tucker.queue, 1)

    sender = "workforce" if case == "push_board_edit" else "work_item_router"
    assert _outcomes(handled) == [("work_item_dispatched", sender, True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    if booking is not None:
        assert (await ship.store.get_booking(booking["id"])).status == "active"
        assert (await ship.store.get_work_item(item.id)).status == "in_progress"


@pytest.mark.parametrize(
    "case", ["item_status", "item_assignee", "booking_resource", "booking_not_scheduled", "no_booking"],
)
async def test_the_booking_start_compare_and_set_refuses_and_writes_nothing(ship: SimpleNamespace, case: str) -> None:
    """X11 (D3). ``start_booking(id, expected_status="scheduled", expected_assigned_to=Tucker)`` on a booking whose item
    was parked, whose item was reassigned by an edit, that is O'Brien's, that was cancelled, or that does not exist:
    None; the item and booking rows are as they were; no frame."""
    owner = ship.obrien if case == "booking_resource" else ship.tucker
    item = await _item(ship, "Inspect the relays", work_type="work_order" if case == "item_status" else "task")
    booking = await ship.store.assign_work_item(item.id, owner.id)
    assert booking is not None
    booking_id = booking.id
    if case == "item_status":
        assert await ship.store.transition_work_item(item.id, "blocked") is not None  # a work order's scheduled edge
    elif case == "item_assignee":
        assert await ship.store.update_work_item(item.id, assigned_to=ship.obrien.id) is not None
    elif case == "booking_resource":
        assert await ship.store.update_work_item(item.id, assigned_to=ship.tucker.id) is not None
    elif case == "booking_not_scheduled":
        assert await ship.store.unassign_work_item(item.id, reason="captain")
    else:
        booking_id = "no-such-booking"
    item_before = await ship.store.get_work_item(item.id)
    booking_before = await ship.store.get_booking(booking.id)
    frames_before = len(ship.moves.frames)

    started = await ship.store.start_booking(
        booking_id, expected_status="scheduled", expected_assigned_to=ship.tucker.id,
    )

    assert started is None
    assert await ship.store.get_work_item(item.id) == item_before
    assert await ship.store.get_booking(booking.id) == booking_before
    assert len(ship.moves.frames) == frames_before


async def test_a_booking_start_sends_the_board_one_item_frame_with_the_started_booking(ship: SimpleNamespace) -> None:
    """X12 (D6). A booking start emits ``work_item_updated`` (the moved item and the started booking, the two keys the
    HXI's case reads) and then ``booking_started``; the frame is JSON and the hub's ingress validator accepts it."""
    item = await _item(ship, "Calibrate the sensor array")
    booking = await ship.store.assign_work_item(item.id, ship.tucker.id)
    before = len(ship.moves.frames)

    started = await ship.store.start_booking(booking.id)

    frames = ship.moves.frames[before:]
    assert [kind for kind, _ in frames] == [EventType.WORK_ITEM_UPDATED.value, EventType.BOOKING_STARTED.value]
    frame = frames[0][1]
    assert frame["work_item"]["id"] == item.id and frame["work_item"]["status"] == "in_progress"
    assert frame["work_item"]["assigned_to"] == ship.tucker.id
    assert frame["booking"] == started.to_dict() and frame["booking"]["status"] == "active"
    json.dumps(frame)  # the WebSocket carries it as JSON
    # The hub's own ingress validator (no public seam returns its verdict).
    accepted = WSEventStreamHub(SimpleNamespace())._prepare_ingress(
        {"type": "work_item_updated", "data": frame, "timestamp": 1.0},
    )
    assert accepted.trigger == {"id": item.id, "work_type": "task", "status": "in_progress", "parent_id": None}


def test_hybrid_dispatch_wiring_binds_the_routers_own_predicate_into_the_store() -> None:
    """X13 (D2). Startup's hybrid dispatch wiring binds the router's own ``is_dispatchable`` into the store, once."""
    sink = _PredicateSink()
    runtime = SimpleNamespace(
        hebbian_router=MagicMock(), ontology=MagicMock(), dispatcher=MagicMock(), registry=_Registry(),
        emit_event=None, work_item_store=sink,
    )

    assert _wire_hybrid_dispatch(runtime=runtime, config=SystemConfig()) is True

    assert sink.bound == [runtime.work_item_router.is_dispatchable]


async def test_a_dispatchable_check_that_raises_leaves_the_push_a_notice(
    ship: SimpleNamespace, caplog: pytest.LogCaptureFixture,
) -> None:
    """X14 (D2). A router predicate that raises counts as dispatchable: the push is a notice, with one WARNING."""
    caplog.set_level(logging.WARNING, logger=WF_LOGGER)

    def _raises(_item: dict[str, Any]) -> bool:
        raise RuntimeError("the router's configuration is not loaded")

    ship.store.attach_dispatch_predicate(_raises)
    item = await _item(ship, "Inspect the relays")
    await _push(ship, item.id, ship.tucker.id)

    assert [i.intent for i in ship.tucker.queue.accepted] == ["work_item_assigned"]
    warned = [
        rec.getMessage() for rec in caplog.records
        if rec.name == WF_LOGGER and rec.getMessage().startswith("BF-1077: the router's dispatchable check raised")
    ]
    assert len(warned) == 1 and item.id in warned[0]


async def test_an_unassigned_promoted_turn_pushed_to_another_agent_stays_a_notice_while_its_run_goes_on(
    ship: SimpleNamespace, tmp_path: Path,
) -> None:
    """X15 (D1 clause b; review round 1 F1). Tucker's DM turn is promoted by AD-1165's real ``run_with_promotion``: its
    record is assigned to him, ``in_progress``, with no booking, while the run goes on. The Captain unassigns the record
    and pushes it to O'Brien before the run ends. The record keeps its ``thread_id``, so the push is a notice: O'Brien
    runs nothing. Released, the promoted run reports to its thread once."""
    threads = ChatThreadStore(tmp_path / "threads.db")
    thread = threads.create_thread(title="Tucker", participants=[ship.tucker.id])
    release = asyncio.Event()
    hold: set[asyncio.Task[Any]] = set()
    report = "The sensor array is calibrated."

    async def _work() -> str:
        await release.wait()
        return report

    try:
        ack = await run_with_promotion(
            _work, promote_after_seconds=0.01,
            runtime=SimpleNamespace(work_item_store=ship.store, chat_thread_store=threads),
            agent_id=ship.tucker.id, thread_id=thread.id, request_text="calibrate the sensor array", hold=hold,
        )
        promoted = [i for i in await ship.store.list_work_items() if i.metadata.get("source") == PROMOTION_SOURCE]
        assert len(promoted) == 1 and promoted[0].id in ack  # premise: the turn was promoted and its run is held
        record = promoted[0]
        assert record.status == "in_progress" and record.assigned_to == ship.tucker.id
        assert record.metadata["thread_id"] == thread.id  # the marker clause b reads
        assert await ship.store.list_bookings(work_item_id=record.id) == []  # premise: a promoted run books nothing
        assert await ship.store.unassign_work_item(record.id, reason="captain")

        await _push(ship, record.id, ship.obrien.id)

        assert [i.intent for i in ship.obrien.queue.accepted] == ["work_item_assigned"]
        notice = await _drain(ship.obrien.queue, 1)
        assert _outcomes(notice) == [("work_item_assigned", "workforce", None, None)]
        assert ship.obrien.lifecycle.await_count == 0 and ship.obrien.threads.messages == []
    finally:
        release.set()
        while hold:  # the promoted run's own tasks, as tests/test_ad1165_turn_promotion.py settles them
            await asyncio.gather(*tuple(hold), return_exceptions=True)
            await asyncio.sleep(0)
    assert [m.body for m in threads.list_messages(thread.id)].count(report) == 1


@pytest.mark.parametrize("case", [
    "push_snapshot", "push_item_frame", "positional_snapshot", "positional_item_frame", "positional_booking_frame",
])
async def test_a_booking_start_whose_publication_fails_after_its_commit_is_still_a_start(
    ship: SimpleNamespace, case: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """X16 (D7; review round 1 F2). The booking start commits, then the snapshot refresh, or a board listener of
    ``work_item_updated`` or of ``booking_started``, raises once. The start stands: a push's delivery runs once on its
    active booking, and a positional caller (AD-1187's ``_begin`` calls so) gets the started booking back. Both frames
    are still attempted and one WARNING names the booking. (X5[store_raises] keeps the raise before any write.)"""
    caplog.set_level(logging.INFO)
    item = await _item(ship, "Calibrate the sensor array")
    if case.startswith("push"):
        booking_id = (await _push(ship, item.id, ship.tucker.id))["id"]
        assert [i.intent for i in ship.tucker.queue.accepted] == ["work_item_dispatched"]  # premise: a delivery
    else:
        booking = await ship.store.assign_work_item(item.id, ship.tucker.id)
        assert booking is not None
        booking_id = booking.id
    if case.endswith("snapshot"):
        refresh = ship.store._refresh_snapshot_cache  # fault injection: no public seam reaches the cache rebuild
        failed: list[bool] = []

        async def _fails_once() -> None:
            if not failed:
                failed.append(True)
                raise RuntimeError("the snapshot read failed")
            await refresh()

        monkeypatch.setattr(ship.store, "_refresh_snapshot_cache", _fails_once)
    else:
        ship.moves.fail_once.add("booking_started" if case == "positional_booking_frame" else "work_item_updated")
    before = len(ship.moves.frames)

    if case.startswith("push"):
        handled = await _drain(ship.tucker.queue, 1)
        assert _outcomes(handled) == [("work_item_dispatched", "workforce", True, None)]
        assert ship.tucker.lifecycle.await_count == 1 and _not_run(caplog) == []
    else:
        started = await ship.store.start_booking(booking_id)
        assert started is not None and started.id == booking_id and started.status == "active"

    assert [kind for kind, _ in ship.moves.frames[before:before + 2]] == ["work_item_updated", "booking_started"]
    assert (await ship.store.get_booking(booking_id)).status == "active"
    assert (await ship.store.get_work_item(item.id)).status == "in_progress"
    warned = [
        rec.getMessage() for rec in caplog.records
        if rec.name == WF_LOGGER and rec.levelno == logging.WARNING and rec.getMessage().startswith("BF-1077: booking")
    ]
    assert len(warned) == 1 and booking_id in warned[0]
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | W4: delete the predicate block (clause a) | X6 (every case: the premise list holds two `work_item_dispatched`; with `to=tucker` two runs); X2[dispatchable_metadata, dispatchable_tag] |
| M2 | W4: delete the `_PUSH_RUN_STATUSES` check (clause d) | X2[blocked, in_progress] |
| M3 | W1: `"draft"` removed from `_PUSH_RUN_STATUSES` | X1[work_order-draft] |
| M4 | W4: delete the `AGENT_WORK_METADATA_KEY` clause (b) | X2[agent_work] |
| M5 | W4: delete the `in_progress`-edge clause (c) | X2[card] |
| M6 | W4: `return True` in place of the started-booking query (clause e) | X3[unassign_and_push_to_obrien] (O'Brien's queue holds `work_item_dispatched`) |
| M7 | W4: the predicate's `except` returns True | X14 |
| M8 | W5: the rule applied to `updated_item` (status after the push, `scheduled`) instead of `item` | X2[blocked, in_progress] |
| M9 | W7: `"booking_id"` dropped from the payload | X1 (all four: refused, `False`) |
| M10 | W9: delete both `expected_assigned_to` comparisons | X11[item_assignee, booking_resource]; X5[another_agents_booking] |
| M11 | W9: delete the booking `resource_id` comparison only | X11[booking_resource] |
| M12 | W9: delete the item assignee comparison only | X11[item_assignee] |
| M13 | W9: delete the item status comparison | X11[item_status] |
| M14 | C1: `expected_assigned_to=None` | X5[another_agents_booking] |
| M15 | C1: the `except` returns True | X5[store_raises] |
| M16 | C2: `pushed` is True for every delivery (the `_source_type` test dropped) | X6, X7, X8, X9, X10 router cases (refused: no booking id) |
| M17 | C2: the admission block moved below the AD-1275 task message | X4[obrien] and X5 (`threads.messages == []`) |
| M18 | C2: the refusal returns `success=True` | X4 (both), X5 (all) |
| M19 | C3: `and not pushed` dropped (BF-607 writes after a pushed run) | X3[unassign] (`assigned_to` Tucker) |
| M20 | C4: the `if pushed: pass` branch dropped (the claim moves a pushed item) | X3 (both: `_claim_failures` holds BF-900 and `Invalid transition`: open needs an assignee, a task has no scheduled edge) |
| M21 | W10: delete the `WORK_ITEM_UPDATED` emit | X12 |
| M22 | W10: the frame emitted after `BOOKING_STARTED` | X12 |
| M23 | W10: project `item` (read before the move) in place of `moved` | X12 (`'scheduled' == 'in_progress'`) |
| M24 | F1: the binding deleted | X13 |
| M25 | W8: the literal `work_item_assigned` back in the warning | `test_workforce_reports_an_unheard_assignment` (edited, T3) |
| M26 | W5: `task_intent` always `"work_item_dispatched"` | X2 (all eight); `test_work_item_legacy_claim_emits_taskevent` is NOT a killer (the claim path keeps the default) |
| M27 | W4: delete `not self._standalone_pull_item(item) or` (clause b's standalone test) | X15 (O'Brien's queue holds `work_item_dispatched`); X2[thread_bound] |
| M28 | W4: delete `or "agent_pull" in item.metadata` | X2[published_for_pull] |
| M29 | W10: the snapshot refresh's `try` removed (unguarded) | X16[push_snapshot] (refused, `work_item_delivery_stale`), X16[positional_snapshot] (raises) |
| M30 | W10: the item frame's `try` removed | X16[push_item_frame], X16[positional_item_frame] |
| M31 | W10: the `booking_started` emit's `try` removed | X16[positional_booking_frame] |
| M32 | W10: one `try` around both emits (an item-frame failure skips `booking_started`) | X16[push_item_frame, positional_item_frame] (the frame list lacks `booking_started`) |

**Equivalent:** none known. **Totals:** 32 to kill; killers are predictions from the code read. The round 1 candidate's files differ from revision 1 (`workforce.py` W4 and W10, the test file), so no earlier campaign matches: run one campaign of record of M1-M32 on the overlay of section 6 against base `2c8c44492` (or the base it is laid on), recording the sha256 of `workforce.py`, `cognitive_agent.py`, `startup/finalize.py`, `tests/test_ad654d_internal_emitters.py` and the new test file; rerun M1-M13, M21-M23 and M25-M32 if `workforce.py` differs, M14-M20 if `cognitive_agent.py` differs, M24 if `finalize.py` differs, all if a test file differs. A Builder whose files match does not repeat it. Test set: the new file and `tests/test_ad654d_internal_emitters.py`.

## 8. What This Does NOT Change, and what stays duplicated or undelivered

**Not changed.** The route, its body, answer and errors; `EventType.WORK_ITEM_ASSIGNED` and its frame; the router (decision, targets, priorities, emits, payload, return value) and its three callers; the Dispatcher, the queue, AD-698, AD-1343, AD-1346 shadow tickets, the agentic dispatch path, BF-900's read and warnings for router deliveries, AD-1328's park; `agent_work_runner.py` (its positional `start_booking` keeps its moves; D6's frame reaches no runner listener); `proactive.py`, `captain_engagement.py`, `runtime.py`; the owned-step booking start (`workforce.py:7299-7313`); no schema, config field, event type or route; no `ui/src` source file.

**What a push still does not deliver** (each is the base's answer; nothing new runs and nothing is refused that ran before):
- A push of a router-dispatchable item, of started work (`in_progress`, `blocked`, `review`, or any item a booking was started on), of agent-created work, or of a card stays a notice: booked, shown, not run (X2, X3). B1 remains open for those (section 15 F8, F9).
- A push of an item another runner marks stays a notice (revision 1, clause b): an AD-1165 promoted turn, during or after its run (X15); an item published for AD-1187's pull (X2); any item bound to a parent, thread, room, session or crew run (`_standalone_pull_item`). This includes a Captain-created child task and a cowork task (`routers/threads.py:742-751`, tagged and bound to its thread), which nothing else runs: the conservative side of one definition, as on the base (F11).
- An AD-855 resume of a parked pushed run is dropped by the router (not dispatchable): `capability_gap_driver.py:367-375` logs it and the item stays `in_progress` with nobody running it. The base never ran a pushed item, so never parked one (F2).
- A delivery lost to a restart (queues are in memory) leaves the item `scheduled` with its booking, as on the base. A stopped (AD-1343) assignee refuses before the handler; nothing redelivers after the stop lifts, as on the base.
- With the board reconciler on (off by default, `config.py:3539`), a pushed run still `in_progress` after the strand timeout (4 h, `config.py:3573`) is stranded `failed`: BF-752's rule for every non-dispatchable `in_progress` item (`quartermaster.py:294-331`).
- An unassign does not stop a run in progress (no cancellation path); the run's answer still reaches the agent's DM thread, and the item stays as the Captain left it (X3[unassign]).

**What can still run twice** (recorded P3 limits; each needs two deliberate Captain edits, or is a path the base already has):
- **L1 (P3, two Captain edits).** The Captain removes the dispatchable tag from an item while its router run is in flight (the item is still `open` and unassigned until BF-607 writes after the run), then pushes it: the router's run continues and the push runs. Clause e does not see a router run (router runs book nothing).
- **L2 (P3, two Captain edits, then AD-875's own behaviour).** The Captain adds the dispatchable tag to a running pushed item; with the reconciler on and a stall timeout set (0 = disabled by default, `config.py:3556`), AD-875's stalled reroute re-dispatches it (`quartermaster.py:299-305`, AD-881's replay of live work).
- **L3 (P4 after revision 1, a path the base has).** The Captain pushes an item to an agent that already knows the item's id by other means, and the agent claims it by id in the same turn: the claim answers that the item is already the agent's (`workforce.py:11499-11507`, no write), the agent works it in its own turn, and the push's delivery runs it once more. A published item, the only kind AD-1187's listing shows an agent (`_pull_visible`), is now a notice (clause b), so the listing no longer leads here. The base has the same shape for every router delivery: the router leaves the item `open` and unassigned until its run ends, so an agent's pull of it before that run also runs it twice. Closing it needs a persisted mark of a pending delivery (the lease rejected at the brake).
- **L4 (P4, a Captain metadata edit, then two more acts).** While another runner's run is in flight, the Captain edits the item's metadata to remove its marker (`thread_id`, `agent_pull`, `agent_work`), unassigns it and pushes it: clause b no longer sees the runner. The store keeps no history that would show it (no schema change in this slice).

**Broadcast** stays as on the base: every recipient runs (X7; BF-606, `workforce.py:10813-10816`). One winner per broadcast is F1.

## 9. Acceptance Criteria

1. Section 6 applies to base `2c8c44492` and, after wave 5, to the base it is laid on: every SEARCH once, 19 edits in 5 files plus the new file (revision 1 changes only W4's and W10's REPLACE texts and the new file). After the build `git status` shows only `src/probos/workforce.py`, `src/probos/cognitive/cognitive_agent.py`, `src/probos/startup/finalize.py`, `tests/test_ad654d_internal_emitters.py`, `ui/src/store/__tests__/workItemReconciliation.test.ts` and the new file (plus this prompt and the trackers in their own commits). `ui/` and `finalize.py` may hold other lanes' work: stage by explicit path, never `git add -A`.
2. Red-first on the base `src`: the new file 48 cases, 25 red at the assertions section 5 names, 23 green; `tests/test_ad654d_internal_emitters.py` exactly 2 red; the vitest case green. Against the round 1 candidate's `src`: exactly X2[thread_bound, published_for_pull], X15 and X16 (5) red.
3. The focused command (31 entries) passes at `-n 0`; the vitest file passes.
4. The campaign kills M1-M32 (section 7).
5. `uvx ruff check` and `uvx pyflakes` on the five Python files: nothing new.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. `WorkItemStore` gains 2 methods (about +90 lines) and keeps its baselined triggers `lines` and `methods` (`docs/development/architecture-baseline.yaml:1054-1058`; identity is the key and triggers, not counts); `CognitiveAgent` gains no method (the handler grows by about 20 lines; the admission is a module function).
7. Section 8 names everything that stays undelivered or can run twice; a measured order that runs twice and is not L1, L2, L3 or L4 is a defect of this contract. A committed booking start is never reported as refused (D7).
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-15, `2c8c44492`)

Grep tool (shown as `grep -n`), Read tool and Bash (`git`, `ls`, `gh issue view`, `scripts/ad_ceiling.py`):

```
git log -1 --format="%h %s"     2c8c44492 #2143: the tracker entries of wave 4 slice B (Refs #2143)
git ls-files --eol <5 files>    i/lf w/crlf for each
gh issue view 2143 --comments   7731736552: the brake decision (split; N as summarised in the History)

grep -n "is_dispatchable\|work_item_dispatched\|def dispatch_work_item\|on_work_item_created" src/probos/mesh/work_item_router.py
  59: def is_dispatchable(self, work_item_dict)   86: if not self.is_dispatchable(wi): return False
  123-130: task_event_for_agent(... event_type="work_item_dispatched")   146-152: task_event_broadcast(...)
  187: await self.dispatch_work_item(wi)
grep -n "WorkItemRouter(\|attach_dispatcher\|_wire_hybrid_dispatch(runtime" src/probos/startup/finalize.py
  3200: runtime.work_item_router = WorkItemRouter(   3208: # AD-581a: register WorkItemRouter as listener ...
  6046: runtime.work_item_store.attach_dispatcher(runtime.dispatcher)   6054: if _wire_hybrid_dispatch(...)
grep -n "enabled: bool = True\|dispatchable_tags" src/probos/config.py
  3492: enabled: bool = True   3504: dispatchable_tags ... ["consultation"]
Read workforce.py:112-116 (_TERMINAL_STATUSES), :167-299 (work types: card has no in_progress; draft initial for
  card, work_order, crew_session; open for task, incident; scheduled for duty), :1686 AGENT_WORK_METADATA_KEY,
  :2803-2805, :2838-2840, :3285-3294 _event_work_item_projection, :10925-10940 _booking_transaction (lock + BEGIN
  IMMEDIATE), :10994-11006, :11039-11064, :11162-11164, :11296-11345 _assign_work_item, :11347-11378
  assign_work_item, :11380-11440 _publish_assignment, :11442-11537 claim_work_item (:11499-11507 already yours),
  :11539-11567 unassign_work_item, :11573-11599 start_booking, :11708-11717 _cancel_booking (keeps actual_start)
Read workforce.py:10813-10830   BF-606: same-status transition returns the item, no warning
Read cognitive_agent.py:1174-1179, :2311-2543 (handler; :2323, :2325-2327, :2361-2376, :2464-2535), :8419-8425
Read activation/dispatcher.py:234-252 (_source_type after the payload), :254-289 (broadcast: is_crew_agent)
grep -n "_WARD_ROOM_CREW\|training_officer" src/probos/crew_utils.py   58-61
Read agent_work_runner.py:96-100, :455-717, :836-850;  agent_work.py:599-611 (created assigned_to=assignee)
Read capability_gap_driver.py:291-375 (resume: agent work, promoted turn, then the router; :367 not dispatchable)
Read quartermaster.py:284-331, :390-421 (is_dispatchable :294; live_redispatch :321; clear_and_reroute :410-420)
grep -n "stall_timeout_seconds\|strand_timeout_seconds" src/probos/config.py   3556 (0 = off), 3573 (14_400)
grep -n "enabled: bool = False" src/probos/config.py   3539 (board reconciler)
Read ws_event_stream.py:58-71, :340-542 (_prepare_ingress; :511-528 work item frame check)
Read ui/src/store/useStore.ts:4014-4030, :4331-4342;  workItemReconciliation.test.ts:1326-1344
Read routers/workforce.py:368-389;  runtime.py:4499-4578 (the admission)
Read substrate/agent.py:46-48 (agent_id kwarg);  training_officer.py:96-98;  cognitive/queue.py:83-127
Read mesh/department_dispatcher.py:41-58, :78-92;  crew_session_live.py:205-227
Read tests/test_ad654d_internal_emitters.py:580-668, :865-885;  tests/test_ad581_hybrid_dispatch.py:516-549
Read docs/development/architecture-baseline.yaml:1054-1059 (WorkItemStore: triggers lines, methods)
ls tests/<the 30 focused files>   all present
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING: AD-1431 (GitHub issue titles)

Revision 1 (2026-12-15, read on the candidate b156fbd79; workforce.py lines converted to the base, checked with
git show 2c8c44492:src/probos/workforce.py | grep -n):
  10994: def _standalone_pull_item(item)   11010: publication = item.metadata.get("agent_pull")
  11380: async def _publish_assignment(   11388: "Workforce snapshot refresh failed after assignment; the booking "
  11539: async def unassign_work_item(   11573: async def start_booking(self, booking_id: str)
Read workforce.py (candidate) :11592-11620 unassign (UPDATE assigned_to = NULL, status = 'open', updated_at only),
  :11626-11676 start_booking (refresh and both emits after the transaction, unguarded), :11430-11458 the guarded
  post-commit steps of _publish_assignment, :11003-11016, :11049-11060 (_ready_for_pull: _pull_visible for a pull),
  :7672-7716 create_work_item, :5912-5970 _guard_owned_write, :4343-4362 _owned_parent_id
Read protocols.py:38-49   EventEmitterMixin._emit calls emit_event with no guard
Read turn_promotion.py:113-122 (PROMOTION_SOURCE, PROMOTION_TAG), :211-248 (BF-825 lease: a metadata key),
  :1008-1060 (_create_promoted_work_item: task, assigned_to, tags, metadata source/thread_id/agent_id; no booking;
  open -> in_progress), :2344-2360 (run_with_promotion signature), :2587-2598 (is_promoted_turn)
Read agent_work.py:585-613 (AGENT_WORK_METADATA_KEY; agent_pull for a request);  agent_work_runner.py:455-552, :703-717
Read tools/work_item_pull_tool.py:365-379 (claim_work_item(agent_pull=True); no start_booking)
Read consultation/dispatch.py:440-500 (tags "consultation"; dispatchable by default, config.py:3504)
Read dm/reply_pipeline.py:2229-2280 (AD-845: metadata dispatchable)
Read routers/threads.py:715-775 (cowork: tags cowork, thread:<id>; metadata thread_id)
Read duty_schedule.py:278-301 (AD-500 producer)   routers/workforce.py:189-227, :392-413
Read task_sessions/scheduler.py:174-223, task_sessions/__init__.py:327-336 (session runs are records, not agent runs)
Read tests/test_ad1165_turn_promotion.py:44-55, :126-159, :974-1023 (the real-store run_with_promotion rig)
Grep src/probos/threads/__init__.py: 246 class ChatThreadStore, 285 def create_thread, 1570 def list_messages
Grep tests/test_ad1187_agent_work_pull.py: 46 _PUBLICATION = {"agent_pull": {"version": 1, "scope": "ship"}}
Grep pyproject.toml line-length|E501: none (ruff's default rules have no line length)
```

## 11. Absence Verified (2026-12-15)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | No `src` code handles or reads `work_item_assigned` as an intent or its TaskEvent payload | Grep `work_item_assigned\|WORK_ITEM_ASSIGNED` in `src/probos` | `workforce.py:2839` (docstring), `:7185`, `:8755`, `:11392` (the board frame), `:11415`, `:11431` (the producer and its log); `events.py:107`; `event_persistence.py:460`; `ws_event_stream.py:69` (the frame set) | yes |
| A2 | The only emitters of `work_item_dispatched` are the router's two events | Grep `work_item_dispatched` in `src` | `work_item_router.py:127`, `:149`; `cognitive_agent.py:8419`, `:8422` (the router check); `workforce.py:10814` (a comment) | yes |
| A3 | Every router delivery goes through `dispatch_work_item`, which returns early for a non-dispatchable item | Grep `dispatch_work_item\(` in `src/probos` | `work_item_router.py:68` (def), `:187`; `quartermaster.py:321`, `:420`; `capability_gap_driver.py:356` | yes |
| A4 | The router's predicate already has outside callers (precedent for D2) | Grep `\.is_dispatchable\(` in `src/probos` | `quartermaster.py:294`; `capability_gap_driver.py:367`; `work_item_router.py:86` | yes |
| A5 | Every `start_booking` caller is positional | Grep `start_booking` (all `*.py`) | `src`: `agent_work_runner.py:713` only; tests `test_ad1128:981`, `test_ad1192_owned_steps_store:726-727, :1542, :1605`, `test_ad1187:323, :462, :541, :858, :1992, :2108, :2379`, `test_ad1125:2950`, `test_workforce:1104-1189, :1410`; `ui/e2e/fixtures/ad1192_backend.py:782, :804` | yes |
| A6 | Only `_publish_assignment` dispatches with source `workforce`; the Dispatcher writes `_source_type` after the payload | Grep `source_type="workforce"\|"_source_type"` in `src/probos` | `workforce.py:11413`; `dispatcher.py:246`; `recreation/turns.py:461`, `:477` (a turn checks `"recreation"`) | yes |
| A7 | No AD-839 handler test passes `_source_type` | Grep `_source_type` in `tests` (files) | `test_recreation_service.py`, `test_cognitive_agent_dm_game.py`, `test_ad871_provenance_envelope.py`, `test_ad654c_taskevent_dispatcher.py`, `test_ad654d_internal_emitters.py`; none drives `_handle_work_item_dispatch` | yes |
| A8 | No test pins the lines C3, C4 or W8 edit | Grep `not current\.assigned_to\|if read_status is None\|work_item_assigned.*reached no agent\|def start_booking\|start_booking\(self` in `tests` | `test_ad654d_internal_emitters.py:881` only (edited by T3) | yes |
| A9 | The new names are free | Grep `\.attach_dispatch_predicate\|_router_dispatchable\|_PUSH_RUN_STATUSES\|_push_is_run_by_assignee\|_start_pushed_booking` in `src` | none | yes |
| A10 | `assign_work_item` has one `src` caller; `_publish_assignment` two | Grep `\.assign_work_item\(\|\._publish_assignment\(` in `src` | `routers/workforce.py:379`; `workforce.py:11377`, `:11533` | yes |
| A11 | No test reads `work_item_updated` from a store whose `start_booking` it calls | Grep `work_item_updated\|WORK_ITEM_UPDATED` in `tests` (count) | 10 files (`ad1126`, `ad1124`, `ad1131`, `ad1133`, `ad1195`, `ad1228` x2, `bf825`, `bf878`, `bf997`); none is a `start_booking` caller of A5 | yes |
| A12 | The HXI does not read `booking_started` | Grep `booking_started\|work_item_assigned\|work_item_dispatched` in `ui/src` (non-test) | `useStore.ts:4015` (`work_item_assigned`) only | yes |
| A13 | Only three test files build an `AgentWorkRunner` | Grep `AgentWorkRunner\(` in `tests` | `test_bf947_multi_call_agent_work.py`, `test_bf1074_fanout_log_level_announce_name_queue_order.py`, `test_ad1347_s3_execution.py` | yes |
| A14 | `_wire_hybrid_dispatch` has one test caller | Grep `_wire_hybrid_dispatch` in `tests` | `test_ad581_hybrid_dispatch.py:516-546` (no `work_item_store` on its runtime) | yes |
| A15 | The store imports nothing from `cognitive` (clause b needs no such import) | Grep `from probos\.cognitive\|import probos\.cognitive` in `src/probos/workforce.py` | none | yes |
| A16 | Every `create_work_item(` caller in `src` (the enumeration's input) | Grep `create_work_item\(` in `src` | `consultation/dispatch.py:466`, `duty_schedule.py:291`, `agent_work.py:602`, `dm/reply_pipeline.py:2254`, `routers/threads.py:742`, `routers/workforce.py:227`, `turn_promotion.py:1027`, `workforce.py:10928` (`create_from_template`); protocol stubs `agent_work.py:239`, `crew_session.py:2114`; the def `workforce.py:7672`. Other inserts: `workforce.py:5553`, `:8431` (owned-steps children, guarded) | yes |
| A17 | AD-500's duty producer has no caller | Grep `emit_due_duties_as_work_items` in `src` | `duty_schedule.py:278` (def) only | yes |
| A18 | No test injects a post-commit failure into `start_booking` | Grep `_refresh_snapshot_cache` in `tests` | direct calls only: `test_ad1192_owned_steps_store.py:696, :758, :783, :817, :841, :865, :879, :888`; `test_workforce.py:1547, :1905`; none patches it, none raises from an `emit_event` around a `start_booking` (A5, A11) | yes |
| A19 | `start_booking`'s `src` callers after this slice | Grep `start_booking` in `src` | `agent_work_runner.py:713`, `cognitive_agent.py` (`_start_pushed_booking`), `workforce.py:7293` (a comment), the def | yes |
| A20 | The store keeps no history of an item's assignment or status | Grep `CREATE TABLE IF NOT EXISTS \w+` in `src/probos/workforce.py` | `work_items`, `owned_steps_*` (4), `bookings`, `booking_timestamps`, `booking_journals`, `resource_requirements`, `crew_trust_outbox`, `crew_delivery_outbox`, `promoted_report_outbox`, `agent_work_watchers`, `agent_work_notices` | yes |

**Q3, revision 1: every runner outside the router and the board, enumerated by command** (A16's creators, read one by one; then the paths that run an existing item: grep `\.start_booking\(` and `\.claim_work_item\(` in `src` (A19; `work_item_pull_tool.py:367`, `routers/workforce.py:402`), A3 for the router's callers, and the promoted turn's own resume and lease read in `turn_promotion.py`). Round 1's Q3 (kept below) named promoted turns as "created assigned"; that holds only until an unassign, which is F1.

| Runner (creator) | Can its run be in flight with the item unassigned, `open` and no started booking? | Marker an unassign keeps | Rule |
|---|---|---|---|
| AD-1165 promoted turn (`turn_promotion.py:1027`), its BF-887 resume, BF-825 lease, AD-1360 registry | yes: runs inline, books nothing, `in_progress`; an unassign resets it to `open` (F1) | `metadata.thread_id` (also `source`, tag) | notice (clause b, standalone), X15 |
| AD-1347 agent work (`agent_work.py:602`): self-task, chief assignment, request | yes (its runner; `_begin` moves `open` items without a booking) | `AGENT_WORK_METADATA_KEY` | notice (clause b), X2[agent_work] |
| AD-1187 pull of a published item (`work_item_pull_tool.py:367`) | yes: the claim books `scheduled` and starts nothing; the claimant works it in its own loop | `agent_pull` | notice (clause b), X2[published_for_pull] |
| Crew sessions (AD-1125/1128) and owned steps (AD-1192), `workforce.py:5553`, `:8431` | the parent refuses a push (`crew_session_write_reserved`); owned children refuse it (`_guard_owned_write`); legacy children carry `parent_id` and `crew_*` keys | `parent_id`, `crew_*`, `room_id`, `session_id` | refused or notice (clause b, standalone) |
| AD-839 handler running a router delivery | yes (no booking) | the dispatchable tag or key | notice (clause a); L1 if the Captain removes it |
| AD-855 resume, AD-875 reroute and live redispatch | only through the router (A3) | dispatchable | notice (clause a) |
| AD-1328 park of a pushed run | parked `blocked`; its booking was started | `actual_start` | notice (clauses d, e) |
| AD-845 delegated task (`reply_pipeline.py:2254`), AD-594c consultation (`dispatch.py:466`) | the router runs them | `dispatchable`, tag `consultation` | notice (clause a) |
| Cowork task (`routers/threads.py:742`) | no runner (session runs are records only) | `thread_id` | notice (clause b: conservative, F11) |
| AD-500 duty producer (`duty_schedule.py:291`) | no caller (A17) | - | - |
| Board create and templates (`routers/workforce.py:227`, `:200`), the legacy claim route (`:402`) | no runner besides the router; the legacy claim books and runs nothing | - | runs on a push when clauses a-e hold |
| The push's own run | yes, after an unassign | `actual_start` | notice (clause e), X3 |

Every runner found marks its item with a key the store already reads; none needs `cognitive`'s constants (A15). The remaining runs-twice orders are L1-L4.

**Q3, round 1 (kept for the audit trail).** AD-1347's `AgentWorkRunner`: a self-task or chief assignment is created assigned (`agent_work.py:602-606`), so a push is refused (`workforce.py:11367`); a request is created unassigned, so a push books it, but clause b makes the push a notice, the runner ignores `work_item_assigned` frames (`agent_work_runner.py:98-100`), and the request then runs only through the runner: the pushed agent's claim tool (already yours, `workforce.py:11499-11507`, then `_start`, `agent_work_runner.py:507-511`) or the start recovery (`:542-552`); `_start` runs one item at a time per process (`:585-600`). Closed by design. The pull path `claim_work_item`: an agent pull refuses an assigned item unless it is already the puller's (then L3); a legacy claim of a router item before its delivery leaves the router delivery runnable (X10). Two scheduled bookings or none: a push makes exactly one booking (`:11304-11343`) and the delivery names it, so the admission starts that booking only; a cancelled earlier booking refuses its own delivery (X4). Closed by construction. Promoted turns (AD-1165) are created assigned (`turn_promotion.py:1027-1031`) and owned-steps children refuse the push's write (`_guard_owned_write`, `workforce.py:5902-5915`).

## 12. Check again at build time (probes for the orchestrator)

1. `d:/ProbOS/.venv/Scripts/python.exe -c "import sys, probos; print(sys.version, probos.__file__)"` from the build worktree: the worktree's own `src`.
2. Red-first: the new file alone on the base `src`: 25 failed, 23 passed, at the assertions of section 5 (X1, X3, X4 at the queued intent; X5 at `success is False`; X10[push_board_edit] at the outcome list; X11 `TypeError`; X12 at the frame list; X13 at `[]`; X14 `AttributeError`; X16 push cases at the queued intent, positional_snapshot and positional_booking_frame at the `RuntimeError`, positional_item_frame at the frame list). Against the round 1 candidate's `src` (`b156fbd79`): 8 failed (X2[thread_bound, published_for_pull] and X15 at the queued intent; X16 push cases at the outcome `work_item_delivery_stale`, positional cases at the `RuntimeError`). A `TimeoutError` from `_drain` means a handler raised or the queue never started; an error in the fixture or a route answer other than 200 means a rig premise is wrong (the admission's stand-ins, O'Brien's `TrainingAgent(agent_id=...)`): report it, do not loosen a test. `tests/test_ad654d_internal_emitters.py` on the base: exactly the two edited functions fail.
3. `pytest --collect-only -q` on the new file: 48.
4. `git grep -n -I "work_item_assigned" -- src tests ui/src` on the head: the A1 and section 4 hits plus the edited tests; a new hit is a consumer this contract missed.
5. The campaign of section 7 (one campaign of record, M1-M32).
6. After the Captain's restart (live, read-only for the board): push one open, non-dispatchable task to one crew member. Expect the task as a Captain message in that member's DM thread and an answer; the card moves to `in_progress` and its booking to active without a reload; no `reached no agent` line. Push one item tagged `consultation`: booked, nothing runs (as before).

## 13. Prior Art and Blind Spots

**Prior art.** Internal: AD-839's handler (reused as is), AD-1187's `_begin` (a scheduled item starts its booking, `agent_work_runner.py:703-717`), BF-878/BF-900 (compare-and-set moves, read in the write transaction), BF-606 (broadcast is at least once), BF-752 (dispatchability decides AD-875's policy, the same split this rule uses), the retired draft's reviews (round 3's four findings shaped clause e and D5). External: none sought; this is ProbOS's own delivery of a work item to an agent queue. The pattern is the atomic claim of a job row by a conditional update in one transaction, as relational job queues claim work, and the single-producer rule of at-least-once messaging (one sender per message key) rather than consumer-side deduplication. `docs/research/reference-projects.md` was examined for the retired draft on this date (2026-12-15) and has no row on work assignment delivery; not re-examined, no row updated.

**Blind spots.**
1. **A push now starts work** in the assignee's agentic loop with its tool grants (`agentic_dispatch.enabled` in `config/system.yaml`), exactly as a router delivery does: the Captain's push is the Captain's instruction.
2. **The booking starts when the run starts**, not after it (the retired F4 is gone for pushes); the board shows `in_progress` from the start of the run.
3. **A refused push is silent to the Captain** beyond the INFO line: the board keeps the booking as the Captain left it, which is the base view.
4. **Clause e is permanent per item**: once any booking of an item has started, no push of it runs again (F3).
5. **A predicate bound late**: a push made before `_wire_hybrid_dispatch` runs (startup, before the API serves) would see no router; the route serves only after finalization.
6. **Custom work types** (`custom_work_types` config, `workforce.py:2821-2829`) take part through clause c on their own transitions; an unregistered type stays a notice.
7. **A runner's marker is the store's only evidence of it** (revision 1). A new runner that creates or claims items without one of clause b's keys reopens F1 for its items; Q3's table is the list to extend, and a runner's own tests should push its unassigned record (as X15 does) before it ships.
8. **Post-commit publication is best effort** (D7). A listener or cache failure after a booking start leaves the board stale until its next frame or reload; the WARNING names the booking. This now also holds for AD-1187's `_begin`, which the base made raise after the commit.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 4 slice C, redrafted after the brake: a push reaches its assignee when nothing else runs the item (Refs #2143)` (this file).
2. `#2143: a push that nothing else runs is sent as dispatched work and claimed by starting its own booking (Refs #2143)` (the five edited files and the new test file).
3. `#2143: the tracker entries of the redrafted slice C (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1077 (2026-12-15), #2143 B1 (the work_item_assigned half) -- a Captain's push reaches the assignee when nothing else runs the item.**
- **Cause.** The push route booked the agent and sent a `work_item_assigned` TaskEvent, an intent no agent of the default catalog handles: the queue accepted it and `handle_intent` returned None, so nothing ran (the #2143 probe). AD-839's handler for `work_item_dispatched` was reached only from the work item router.
- **Change.** A push is sent as `work_item_dispatched`, with its booking id, only when no other runner owns the item and nothing has started it: the work item router does not deliver it (the store asks the router's own `is_dispatchable`, bound at startup), no other runner has marked it (it is standalone by the pull's own definition, so not a promoted DM turn or an item bound to a thread, room, session, crew run or parent; not agent-created work; not published for the pull), its type has an in_progress status, it was draft, open or scheduled before the push, and no booking of it was ever started. Any other push is sent as before. The handler admits a push by starting that booking in one compare-and-set in the store (`start_booking` takes `expected_status` and `expected_assigned_to`); a refused delivery runs nothing, writes nothing, returns `work_item_delivery_stale` and logs one INFO line. That start is the push's claim, so the claim after the run leaves a pushed item as it is. A booking start sends the board a `work_item_updated` frame with the started booking; after its commit, a failed snapshot refresh or frame delivery is logged and the started booking is returned, so a committed start is never reported as refused. Router deliveries are unchanged. Contract `prompts/bf-1077-work-item-assigned-reaches-the-assignee.md`.
- **The Captain sees.** After such a push, the assignee's DM thread shows the task as a message from the Captain and the agent's answer, once; the card moves to in_progress and its booking to active when the run starts, without a reload. A push the agent can no longer act on (unassigned, reassigned or parked since) runs nothing and leaves the board as it was. A push of an item the router delivers, of started work, of agent-created work, of a promoted DM turn, of an item published for the pull or bound to a thread or parent, or of a card is booked and shown as before and runs nothing, as before. Unassigning a running item does not stop the run, and the item stays as the Captain left it. The BF-810 warning names the intent sent.
- **Recorded, not done.** Pushes that stay notices; a parked pushed run is not resumed (the router drops an item it does not deliver); broadcast deliveries stay at least once; four narrow orders can still run twice (contract section 8, L1 to L4); a Captain-created child task or a cowork task stays a notice although nothing else runs it; the legacy claim route's unhandled event; task awareness lists only open items; the owned-step booking start; B1's agent-to-agent half.
- Tests `tests/test_bf1077_work_item_assigned_reaches_the_assignee.py` (16 functions, 48 cases, new); two functions and a docstring of `tests/test_ad654d_internal_emitters.py`; one case in `ui/src/store/__tests__/workItemReconciliation.test.ts`.
```

DECISIONS.md entry:
```
### BF-1077 -- one sender per work item: a push is dispatched work only when nothing else runs the item, and starting its own booking is its claim (2026-12-15, #2143 B1)
- **The rule.** A Captain's push is sent as `work_item_dispatched` only when the push is the item's only possible runner and nothing has started it: the work item router does not deliver the item (its own `is_dispatchable`, bound into the store at startup, the one definition), no other runner has marked it (standalone by the pull's own definition, which excludes a promoted DM turn by its thread key; not agent-created work; not published for the pull), its type has an in_progress status, its status before the push was draft, open or scheduled, and no booking of it was ever started. Otherwise the push is sent as before. The push carries its booking id, and AD-839's handler admits it only by starting that booking in one compare-and-set (booking scheduled and the agent's, item scheduled and assigned to the agent); that start is the claim, and the claim after the run leaves a pushed item as it is.
- **Why.** Every duplicate run the reviews measured came from two senders for one item, or from a check that compared the item with a snapshot and then wrote. The router already returns early for any item its predicate refuses, so asking that predicate keeps one sender per item without a copy of the rule; the push already owns one booking, and the store's booking transaction makes starting it an atomic claim that a board edit, a legacy claim or a second delivery cannot pass by mistake. An item a booking was started on may still be running after an unassign, so a later push of it stays a notice. The other runners (a promoted DM turn, agent-created work, the pull's claimant, crew runs) run without a started booking, and an unassign clears only the assignee and the status, so each is recognised by the key it writes on its item; the store keeps no history of who ran an item. The claim is the commit: a snapshot or frame failure after it is logged and the started booking returned, as the assignment path already does.
- **Rejected.** Comparing the item's status and assignee with a snapshot before the run and taking it after (review round 3: a board edit, a legacy claim and the take change the same pair); a run lease persisted on the item (it touches the router, AD-855, AD-875, restart and broadcast at once); a `work_item_assigned` handler (it would wake a legacy claimant with a Captain message the Captain did not write, and keeps two senders); one winner per broadcast (its own change); a copy of the router's rule in the store (two definitions drift); a store copy of the promotion source constant, or a late-bound predicate for other runners (a second definition, or a seam whose absence silently allows a second run); re-reading the booking after a failed start (a redelivered push would read the same started booking and run twice).
```

Public text check: both entries and the three subjects are ASCII, hold none of the barred words in any form, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 4 slice C, redrafted: a push reaches its assignee when nothing else runs the item`. Body: `Refs #2143`, what it proves (section 5's order table), the focused result, the red-first count, the campaign record, the gate receipt, and section 8's limits. Whole-candidate review (shared contracts in the Envelope line).

## 15. Follow-ups (recorded, not filed; for the tracking issue of the plan)

- **F1 (policy a).** One winner per router broadcast (today every recipient runs, BF-606). Its own change: consumers are BF-607's claim, AD-855's resume and AD-875's reroute.
- **F2 (P3).** Resume a parked pushed run: AD-855 hands a non-dispatchable item to the router, which drops it (`capability_gap_driver.py:367-375`). A resume could re-send the push's delivery to the assignee with a fresh booking.
- **F3 (considered, deferred; policy b).** Revoke or hand over a run in flight (needs a cancellation path in the agent runtime); until then a push of started work stays a notice.
- **F4 (P3).** The legacy claim route still sends `work_item_assigned`, which nobody handles (`routers/workforce.py:393-413`).
- **F5 (P3).** `task_awareness` lists only `open` items assigned to the agent (`captain_engagement.py:189-193`).
- **F6.** B1's agent-to-agent half (`task_assigned`, `task_handoff`, F12's tags) waits for the Captain (#2143 comment 7722303623).
- **F7 (P4).** The owned-step booking start (`workforce.py:7299-7313`) sends no booking with its frame.
- **F8 (P3).** A push of a router-dispatchable item does nothing (B1 remains for those items); the Captain's intent there may be "reroute to this agent", which is the router's to own.
- **F9 (P3).** A pushed agent-created request could be handed to its runner (`AgentWorkRunner._start`) instead of staying a notice.
- **F10 (P4 after revision 1, L3).** A pull of an item whose push delivery is pending answers "already yours"; closing it needs a persisted pending-delivery mark.
- **F11 (considered, deferred; revision 1).** A push of a Captain-created child task or a cowork task stays a notice although nothing else runs it (clause b reuses `_standalone_pull_item` whole). Narrowing it needs a per-key reason for each of that predicate's keys.
- **F12 (P3, the base has it).** A promoted turn's reporter ends its record when its run ends, even if the Captain reassigned the record during the run (round 1's probe: the original reporter marked the reassigned item `done`). Not changed here: the push of such a record is now a notice, as on the base.
- **Not changed, for the PR text.** `POST /api/work-items/{id}/assign` takes only `get_runtime`, with no crew-scope authentication; this slice does not change it.

## Revision 2 (2026-12-15, by the orchestrator, after review round 2 (READY, no finding): the base moves and the build results are measured; no code, test or design change)

1. **The base moves.** The slice lands after wave 3, BF-1075, BF-1076, BF-1080, BF-1078 and BF-1079, on `main` `60b7e2c6e9d0` (the HXI lane's pull request 2163, merged at 12:15Z), so the stack's parent is `b9cf491e23ca59bea64d07dfe032acbec6e01519` and not the `2c8c44492` this contract was drafted on. Of the six files section 6 touches, `workforce.py`, `startup/finalize.py`, `tests/test_ad654d_internal_emitters.py` and the vitest file are byte-identical between the two; `cognitive_agent.py` differs by BF-1078's eleven hunks (`git diff -U0`; +59 lines, 13,500 to 13,559). The header's base paragraph says so. The `cognitive_agent.py` line numbers the contract cites (`:1174`, `:2344` and `:8419`, found by a search of the file for `cognitive_agent.py` followed by a line number) sit at `:1202`, `:2372` and `:8478` on the parent; every other cited line is in a file that did not move.
2. **The oracle** applies section 6 (`--range '## 6. Implementation|## 7.'`) to the parent as 20 edits in 6 files, one of them the new test file; every SEARCH occurs once. Its emit differs from the emit on `2c8c44492` only in `cognitive_agent.py`, and there by exactly BF-1078's 77 changed lines; this slice's own hunks in that file are the same 50 changed lines on both bases. The change commit is patch-identical to the one review round 2 saw (patch id `65ff32dec28f`).
3. **Red-first** (the new file on the parent's `src`): 25 failed, 23 passed of 48, as section 5 predicts: the failing cases are exactly X1 (four), X3 (two), X4 (two), X5 (three), X10 `push_board_edit`, X11 (five), X12, X13, X14 and X16 (five), and the 23 that pass are the guards. `tests/test_ad654d_internal_emitters.py` with its edits laid on the parent's `src`: exactly the two edited functions fail (`test_work_item_assigned_emits_taskevent` and `test_workforce_reports_an_unheard_assignment`), 43 pass.
4. **Green** (the candidate): all 48 cases pass at the head, and the two test files together pass: 93 cases.
5. **The campaign** (control: 93 cases over the two test files, 0 failed): all 32 mutants are killed and every named killer failed, none unmet. Cases failed per mutant: M1 11, M2 2, M3 1, M4 1, M5 1, M6 1, M7 1, M8 2, M9 11, M10 3, M11 1, M12 1, M13 1, M14 1, M15 1, M16 14, M17 5, M18 5, M19 1, M20 2, M21 6, M22 6, M23 1, M24 1, M25 1, M26 19, M27 2, M28 1, M29 2, M30 2, M31 1, M32 2.
6. **The focused command** (31 entries, run as one command) passes at `-n 0`: 2101 passed, 2 warnings, in 444.50 s.
7. **Vitest** (`npx vitest run src/store/__tests__/workItemReconciliation.test.ts`): the file passes at the head (156 passed) and with its added case laid on the parent (156 passed), as section 5 says: the case characterizes the consumer the new frame relies on and holds both ways.
8. **Size.** `src` +167 -11 in three files (`cognitive_agent.py` +48 -2, `startup/finalize.py` +4, `workforce.py` +115 -9); tests +853 -3 in two files (the new file +847, `tests/test_ad654d_internal_emitters.py` +6 -3); the vitest file +11. `WorkItemStore` is `:2755-12155` (9,401 lines, 184 direct methods) on the parent and `:2757-12261` (9,505 lines, 186) at the head: the two methods section 9 predicts, with +104 lines where it says about +90. `CognitiveAgent` is `:1207-13559` (12,353 lines, 209 methods) on the parent and `:1231-13605` (12,375 lines, 209) at the head: no method, the module's admission function adds 24 lines before the class and the handler 22 inside it. The architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`.
9. **The prompt commit's message** said the measured results were pending and named the head of wave 4 as the oracle's base; it now says the prompt carries them as a revision and names the parent.

**Unchanged:** section 6's blocks, every test, the mutation table, the acceptance criteria, the limits and the design.

**The next review (round 3, a delta review) re-checks:** that the code, test and vitest files of the stack equal the oracle's emit on the parent and that the change commit is patch-identical to round 2's; the header's base paragraph and item 1 against `git diff --name-only 2c8c44492 b9cf491e2` and `git diff -U0` of `cognitive_agent.py`; the three moved line numbers; the numbers of items 3 to 8 against the lab logs and an AST measure; that the three commit messages say what the stack holds; and that nothing else of the record changed since round 2.

## Revision 3 (2026-12-15, by the orchestrator, after review round 3 (NOT READY on one P3 finding of the record): the record corrected; no code, test or design change)

1. **R3-F1 (P3, ordinary reach; a regression of Revision 2).** Revision 2's item 1 said that `cognitive_agent.py` differs between the two bases by BF-1078's ten hunks. `git diff -U0 2c8c44492 b9cf491e2 -- src/probos/cognitive/cognitive_agent.py` prints eleven `@@` headers (old lines 126, 3224, 3226, 3232, 3244, 3252, 3254, 3890, 3976, 6026 and 6551: one before the class and ten inside it). The other figures of the item stand (+68 -9 in the file, 77 changed lines, +59 lines, 13,500 to 13,559). Item 1 now says eleven and names the command.

**Unchanged:** everything else of the record, the code, the tests, the commit messages' sentences about the base and the revision, and the design.

**The next review (round 4, a delta review) re-checks:** item 1's sentence against the command it names, that Revision 3 says what happened, and that nothing else of the prompt changed since round 3 (the code, test and vitest files and the change commit's patch id `65ff32dec28f` are as in rounds 2 and 3).
