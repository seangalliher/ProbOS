# BF-1131 (#2165 M1): a stop notice does not wake the crew it was posted for

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (v2)
**Status:** v2, ready for the build and review round 1. v1's F1i had one failure: Q-5 put a docstring before the BF-903 guard of `WardRoomService.create_post`, and `tests/test_ad1346_admission_store_writes.py:327` pins the store-write check as statement 1 of that body. v2 changes one product block, Q-5 (a comment on the signature line, no docstring), adds the window F1q, and corrects the text that the repair touches. Its author executed nothing of the product (section 14, last paragraph). **Owning issue:** the umbrella #2165, entry M1. No new issue. The authored part of each commit body ends with `Refs #2165.`; only the repository's standing attribution trailer follows it.
**Base:** main `ecf7a2648b8df290233bbeb616cdcbc5bc9000f7`. Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid. The build is on main `c68be017fae83f1af104e0d3664e229620db7dff`, a UI-only merge later; the orchestrator reports that none of this slice's files moved.
**Number:** BF-1131. The orchestrator first allocated BF-1130 (highest on its three sources: BF-1129, 14:36Z) and renumbered this contract to BF-1131 on 2026-12-24 at 14:5xZ, by a mechanical replacement of the number and of the names that carry it (this file, the test file): the HXI lane named BF-1130 for its own next change on #2173 at 14:49Z, and its consult had begun before this one.
**Kind:** one slice, three commits (contract, change, trackers).
**Dependencies:** none. It shares no product or test file with #2254 slices 1 and 2, only the trackers' insertion points. The orchestrator checks the overlap with #1927 slice 2, which was not read here.
**Size:** product: `src/probos/ward_room/messages.py`, `src/probos/ward_room/service.py`, `src/probos/ward_room_router.py`. Tests: one new file, no existing test edited. Counts are at the end of section 13.
**Text:** all new text is ASCII. No added prose line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`) or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

When a thread names a member whom the Captain has stopped, the router posts one line that says so. The router then receives its own post as an event and routes it as if a colleague had spoken.

1. `_post_stop_notice` posts with `author_id="system"` (`ward_room_router.py:330-335`).
2. The Ward Room emits `ward_room_post_created` for it (`ward_room/messages.py:283`).
3. `route_event` counts every named author but the Captain as an agent (`:462-464`).
4. In a department channel every subscribed member who may respond is notified (`find_targets_for_agent`, `:1110-1131`), so members who already have the thread are woken a second time, and members the thread did not name are woken too.
5. One dispatch spends one of the thread's agent rounds (`:850-851`): one of three in `config/system.yaml:905`, before any member has replied.
6. The stopped member is visited again, so the stop counts a second refusal for one message (`agent_stop.py:389-390`).

**Reach, by reading.** Three things together: a Captain's stop in effect (AD-1343, set by hand); a thread or post that names the stopped member, or a DM to them; and the first such post under that `stop_id` in that thread (later ones are deduplicated by `(thread_id, "agent_stop:<stop_id>")`). Ordinary, but seldom. Severity P3. No live row was looked for.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | How the router knows its own notice | **The post says so.** `create_post(..., wakes_crew=False)` puts `"wakes_crew": False` in that post's event. Ranking below. |
| D2 | The key on other posts | **Absent.** Every other event keeps its exact shape, and an absent key means "routes as before". |
| D3 | What `route_event` does with it | **Returns right after the event-type check.** The two eviction steps before it still run. No target is looked up, so there is no dispatch, no round, no second refusal, and no BF-200 notice caused by a notice. |
| D4 | The coalescing window | **The notice goes straight to `route_event` and leaves the timer alone.** See the trap below. |
| D5 | BF-200's cap notices | **Unchanged.** Three of the four kinds already notify nobody. The DM exchange-limit notice does wake the next member; it is a separate decision, recorded in section 12. |
| D6 | Every other `system` post | **Unchanged.** Only a caller that passes `wakes_crew=False` is affected, and there is one. |
| D7 | DMs | **The same rule.** Today the notice in a DM between two members is routed to whichever of the two is first in the registry, so the sender was told only by luck. The line stays in the thread. BF-1048 already treats it as no turn of the conversation (`messages.py:924-927`). |

**D1, ranked.**

| Rank | Mechanism | Free of a race | Shared shape it changes | Verdict |
|---|---|---|---|---|
| 1, chosen | A keyword on `create_post`, carried in the event | Yes: the mark travels with the event, through JetStream, a restart and a redelivery | one optional keyword on `WardRoomService.create_post` and `MessageStore.create_post`; one extra key on one kind of post | cannot take another producer's post for the notice |
| 2 | A context variable set around the call and read where the event is built, as `cycle_id` is | Yes: the emit runs inline, before any other task | no signature, but the same extra key | works, but the coupling is invisible at the call and leaks to any post made under the call |
| 3 | The router notes `(thread_id, body)` before it posts and compares the stored post | Partly: needs a read of the thread first, so it cannot protect the waiting timer; lost on a restart; the content firewall may put a label before the body | none | heavier and weaker than 1 |
| 4 | The router notes the id that `create_post` returns | **No.** The event is emitted before `create_post` returns, and the steps after it (episode, links) can outlast the 200 ms window | none | rejected |
| 5 | `author_callsign == "System"` | Yes | none | rejected: a display name is not an identity; any API client can send it, and it also covers BF-200's notices |
| 6 | A new `author_id` for the notice | Yes | the author that BF-1048's query, the receipts tool and tests key on | rejected |

**BF-1072 rejected this marker for its own slice** (`DECISIONS.md:556`): "a field in the API or the event would widen a shared shape in this slice". That reason was about scope. Its other finding stands and is why rank 4 fails. Here the widening is the whole change, is additive, and shows on one event only.

**The trap (D4).** Handling the notice only in `route_event` would add a new defect. `route_event_coalesced` keeps one timer per thread, and a new post event cancels the one that waits (`:388-391`). If the Captain replies just before the notice is posted, the notice takes the timer, fires, and is ignored: the Captain's reply is never routed. Today the reply is lost in the same way, but the notice at least wakes the crew. T2 holds this.

**Heavier designs rejected:** a list of `system` producers that may wake crew (a policy the Captain owns, and M1 does not need it); a new event type for notices (the HXI, persistence and JetStream would all need it).

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

1. **C0, the contract.** Subject: `Build prompt for a stop notice that wakes nobody (#2165)`. Path: this file.
2. **C1, the change.** Apply Q-10 (the new test file) first and run it on the base: section 5 gives the counts. Then apply Q-1 to Q-9, stage, and run F1 (section 7). Subject: `A stop notice does not wake the crew it was posted for (#2165)`. Four paths: `src/probos/ward_room/messages.py`, `src/probos/ward_room/service.py`, `src/probos/ward_room_router.py`, `tests/test_bf1131_stop_notice_wakes_nobody.py`.
3. **Mutants (section 6)** in a detached scratch worktree of C1, removed afterwards.
4. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: a stop notice wakes nobody (#2165)`. Paths: `PROGRESS.md`, `DECISIONS.md`, and `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` if the generator changes them.
5. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**Commit bodies** (each followed by a line `Refs #2165.`):
- C0: `The contract: the router's notice that a named member is stopped notifies nobody and spends no agent round.`
- C1: `When a thread named a member whom the Captain had stopped, the router posted a notice and then routed its own notice as a crew post. The members subscribed to the channel were notified again and the thread lost one agent round. create_post now takes wakes_crew, True by default. The stop notice passes False, its event says so, and the router ignores it. The notice also no longer takes the place of a post that waits in the coalescing window. Every other post, those of the Ship's Computer included, has the same event and the same routing as before.`
- C2: `The progress and decision entries, and the regenerated ledger pair.`

**May not:** edit `_post_cap_notification`, any other producer of a `system` post, `events.py`, any configuration file, any file under `ui/`, or any existing test; add a dependency; read or write the live data directory.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run differs from section 5.
- A mutant cell differs from section 6, or a focused test is red.
- An existing test needs a change.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and consumers

- **Inside the envelope:** all of this change. It alters no default, setting, schema, authority or approval rule. The stop itself is untouched: a stopped member is still refused, and the thread is still told once.
- **Only the Captain:** deciding which other `system` posts may wake agents.
- **Licence posture.** No new dependency. Nothing crosses the OSS/commercial boundary.

**The 16 producers of `author_id="system"`** (the entry's scan; line numbers on this base). The change touches the last row only.

| Producer | Wakes crew today, by reading | Must it stay as it is |
|---|---|---|
| `agent_work_runner.py:798` (work request), `:827` (work post, new thread) | yes, a department thread; the first names members | yes: the request asks them to claim the work |
| `agent_work_runner.py:813` (decline or outcome, in the thread) | yes | yes: it names the requester who waits for it. T4 holds this one |
| `cognitive/drill_due_checker.py:397` | not by the router: an `inform` thread (`:498-500`); the checker sends its own notice | yes |
| `agent_onboarding.py:557`, `commands_autonomous.py:49`, `:108`, `crew_start.py:62`, `finalize.py:6813`, `:6927`, `shutdown.py:1168` | no: All Hands is a ship channel, and a post that is not the Captain's reaches only members it names there; none of these bodies writes an `@` of its own | unchanged |
| `mode_command.py:250`, `routers/agents.py:3108`, `routers/chat.py:558` | no: chat-store messages, not Ward Room posts (the entry's reading) | unchanged |
| `ward_room_router.py:310` (BF-200) | agent-round limit, thread-post limit and DM convergence: no, the gate that posted the notice stops it again. DM exchange limit: yes | unchanged (D5) |
| `ward_room_router.py:330` (the stop notice) | yes, the defect | **changed** |

| Consumer | What changes |
|---|---|
| `route_event_coalesced`, `route_event` | the marked post is ignored; nothing else |
| The dedup key `(thread_id, "agent_stop:<stop_id>")` | nothing; `cleanup_tracking` still drops it with the thread |
| AD-1346's shadow decision (`ward_room_router.py:713`) | no row for the notice's own routing, because no target is visited. Its `origin` labels are unchanged for every other post |
| AD-1343's refusal counts | one refusal for one message, where there were two |
| AD-1393's shadow attention policy (`:785`) | sees no notice intents caused by a stop notice |
| JetStream (`communication.py:484`, `finalize.py:6010`) | both hand the whole dict on; a JSON `false` comes back as `False`. T1 sends the event through JSON |
| The HXI (`useStore.ts:4231`) | reads `thread_id` only and has no special case for the notice; the thread still refreshes |
| `cycle_posts.py`, `evidence_collector.py` | read named keys; the extra key is ignored |
| `WardRoomPostCreatedEvent` (`events.py:369`) | no code builds it and it already lacks `cycle_id`; not touched |
| The unread-DM pass (`messages.py:927`) | nothing: BF-1048 already skips `system` posts |

## 5. Tests

One new file, `tests/test_bf1131_stop_notice_wakes_nobody.py`: 4 functions, 5 nodes. Real Ward Room on `tmp_path`, real router, callsign registry and stop service, from BF-1072's rig; the agents are stand-ins and the bus records what it is given. T4 uses the real `AgentWorkRunner`. The file imports no new name, so it collects on the base.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_a_stop_notice_wakes_nobody_and_spends_no_round` | 2: cap 0 and cap 1 | red 2 | D3: no dispatch, no round, one refusal; the event has been through JSON |
| T2 | `test_a_stop_notice_does_not_take_the_place_of_a_post_that_waits` | 1 | red 1 | D4: the Captain's waiting reply is routed, and only it |
| T3 | `test_only_the_stop_notice_says_that_it_wakes_nobody` | 1 | red 1 | D2: the key is on that one event |
| T4 | `test_a_work_notice_in_the_same_kind_of_thread_still_wakes_the_crew` | 1 | green | control, D6 |

**Red before, new file: 4 failed, 1 passed of 5.** Where each red node fails on the base:
- T1: at `rig.sent == []`. Cap 0 dispatches LaForge and Tucker, cap 1 LaForge.
- T2: at the last assertion. The notice takes the timer, so the trigger is the notice's id and not the reply's.
- T3: at `notice.get("wakes_crew") is False` (`None`).

**Existing tests: none needs a change (by reading).**
- `test_ad628i_drill_due_checker.py:534-550` routes a `system` **thread**; the mark is on posts only. Its last assertions hold as they are.
- `test_bf1072_ward_room_cap_mentions_mode.py:141-164` routes the thread event and never the notice's event.
- `test_ad1343_agent_stop.py:1049`: the stand-in Ward Room takes `**kwargs`, and the test reads named keys of the post.
- `test_ad616_router_hot_path.py:92` and the BF-602 tests pass plain dicts without the key.
- `test_ad1346_admission_store_writes.py:323-328` pins the body of `WardRoomService.create_post`: statement 0 is the `_require_visitor` guard, statement 1 is `check_at`, statement 2 starts with `return await self._messages.create_post(`. A docstring counts as a statement, so v1's Q-5 failed here. v2 adds none, and Q-6 keeps the start of the return.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once in the file named (the script asserts the count before writing). Read and write with universal newlines. One command for every row: `PY -m pytest tests/test_bf1131_stop_notice_wakes_nobody.py -q -n 0`. It collects 5 nodes. The count is pytest's number of failed nodes. M2, M5 and M8 let T2 run into its own 10-second bound; that is the expected failure.

**In `src/probos/ward_room/messages.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 the event never carries the mark | `**({} if wakes_crew else {"wakes_crew": False}),` | `**{},` | T1 2, T2, T3: 4 |
| M2 every post event carries it | `**({} if wakes_crew else {"wakes_crew": False}),` | `"wakes_crew": False,` | T2, T3, T4: 3 |
| M3 the mark is lost before the event | `peer_matches, wakes_crew=wakes_crew)` | `peer_matches)` | T1 2, T2, T3: 4 |
| N1 no-op control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/ward_room/service.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M4 the service drops the mark | `wakes_crew=wakes_crew,` | `wakes_crew=True,` | T1 2, T2, T3: 4 |
| M5 a post wakes nobody by default | `*, wakes_crew: bool = True,` | `*, wakes_crew: bool = False,` | T2, T3, T4: 3 |

**In `src/probos/ward_room_router.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M6 the notice is not marked | `wakes_crew=False,  # BF-1131` | `wakes_crew=True,  # BF-1131` | T1 2, T2, T3: 4 |
| M7 the router ignores the mark | `if data.get("wakes_crew") is False:` | `if False:` | T1 2, T2: 3 |
| M8 the notice takes the timer | `self._coalesce_ms <= 0 or data.get("wakes_crew") is False:` | `self._coalesce_ms <= 0:` | T2: 1 |
| M9 no system post wakes the crew | `if data.get("wakes_crew") is False:` | `if data.get("author_id") == "system":` | T4: 1 |
| M10 a post without the key wakes nobody | `if data.get("wakes_crew") is False:` | `if not data.get("wakes_crew"):` | T1 2, T2, T3, T4: 5 |
| N2 no-op control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

M10 also drops the thread event that causes the notice, so T1 to T3 fail where they unpack the post events.

**Campaign of record:** one run of the whole table on C1. Record the C1 tree id, the sha256 of the three product files and of the new test file, and the results. If one of them differs later, rerun all rows.

## 7. Focused commands, gate

One process at a time. **F1 (C1, staged), 85 files in seventeen groups of five:**
- **F1a, the notice and its neighbours:** `PY -m pytest tests/test_bf1131_stop_notice_wakes_nobody.py tests/test_bf1072_ward_room_cap_mentions_mode.py tests/test_ad1343_agent_stop.py tests/test_bf200_thread_cap_awareness.py tests/test_bf201_thread_post_cap.py -q -n 0`
- **F1b, dispatch and rounds:** `PY -m pytest tests/test_ward_room_agents.py tests/test_bf771_intent_authorization.py tests/test_bf810_811_consumers.py tests/test_ad654a_async_dispatch.py tests/test_bf193_parallel_captain_dispatch.py -q -n 0`
- **F1c, the coalesced entry:** `PY -m pytest tests/test_bf602_ward_room_shutdown_quiesce.py tests/test_ad616_router_hot_path.py tests/test_ad637c_wardroom_nats.py tests/test_ad628i_drill_due_checker.py tests/test_bf236_dispatch_dedup_gate.py -q -n 0`
- **F1d, real Ward Room and router:** `PY -m pytest tests/test_bf1056_thread_creation_responder_cap.py tests/test_bf1057_registry_aware_mentions.py tests/test_bf1055_mention_task_event.py tests/test_bf1020_s4_notification_replies.py tests/test_ad1393_s1b_cycle_posts.py -q -n 0`
- **F1e, shadows, DMs, membership:** `PY -m pytest tests/test_ad1393_s3a_shadow_attention_policy.py tests/test_ad1346_admission_shadow_routing.py tests/test_ad623_dm_convergence.py tests/test_ad621_channel_visibility.py tests/test_bf187_bf188_dm_captain_delivery.py -q -n 0`
- **F1f, the tests that read these files as text:** `PY -m pytest tests/test_bf190_bf191_route_evaluate.py tests/test_bf156_dm_delivery.py tests/test_bf157_mention_response.py tests/test_bf164_stale_unread_dm.py tests/test_ad615_wardroom_db_hardening.py -q -n 0`
- **F1g, the Ward Room store:** `PY -m pytest tests/test_ward_room.py tests/test_issue1969_ward_room_write_receipt.py tests/test_bf903_ward_room_scope.py tests/test_bf903_seam_was_open.py tests/test_ad529_contagion_firewall.py -q -n 0`
- **F1h, unread DMs and the runner:** `PY -m pytest tests/test_bf1048_unread_dm_reroute_last_author.py tests/test_unread_dms.py tests/test_ward_room_dms.py tests/test_bf1017_thread_ownership.py tests/test_bf1074_fanout_log_level_announce_name_queue_order.py -q -n 0`
- **F1i, architecture and store censuses:** `PY -m pytest tests/test_ad1270b_architecture_fitness.py tests/test_layer_boundaries.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_service.py -q -n 0`
- **F1j, the other AD-1346 and AD-1343 censuses:** `PY -m pytest tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_egress_census.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py -q -n 0`
- **F1k, other scans of all of `src`:** `PY -m pytest tests/test_ad1428_s2_credit_census.py tests/test_ad1248_slice_b.py tests/test_ad1248_slice_c_one_shape.py tests/test_bf925_guard_names.py tests/test_ad1195_eventlog_pair_freeze.py -q -n 0`
- **F1l, events:** `PY -m pytest tests/test_ad1195_event_persistence_contract.py tests/test_events.py tests/test_ad1433_eventtype_declarations.py tests/test_bf925_silent_guards.py tests/test_ad454_evidence_collector.py -q -n 0`
- **F1m, stops, admission, routing by others:** `PY -m pytest tests/test_ad1343_stop_crossing.py tests/test_ad1156_plan_mode_containment.py tests/test_bf815_dispatch_admission.py tests/test_bf934_s2_secondary_gates.py tests/test_ad1270_night_orders_delivery.py -q -n 0`
- **F1n, other builders of the router:** `PY -m pytest tests/test_bridge_alerts.py tests/test_proactive.py tests/test_recreation_channels.py tests/test_promotion_post_identity.py tests/test_bf1073_challenge_tag_and_backlinks.py -q -n 0`
- **F1o, agent work and the API:** `PY -m pytest tests/test_ad1347_s2_chain_tags.py tests/test_ad1347_s3_execution.py tests/test_bf1009_records_history_alert.py tests/test_ad654d_internal_emitters.py tests/test_api_wardroom.py -q -n 0`
- **F1p, other users of `MessageStore` and the dedup:** `PY -m pytest tests/test_ad1426_s3_observable_mismatch.py tests/test_bf921_counselor_event_delivery.py tests/test_bf1021_content_firewall_ids.py tests/test_bf920_cross_agent_verification.py tests/test_bf198_router_proactive_dedup.py -q -n 0`
- **F1q (v2), scans that parse or match the edited files, and one more wrapper of the real `create_post`:** `PY -m pytest tests/test_bf938_episode_source_guard.py tests/test_ad1360_s2b_direct_producer_guard.py tests/test_ad1346_admission_store_family_census.py tests/test_ad1375_s1a_conclusions_and_census.py tests/test_issue2089_divergence_report.py -q -n 0`

Also `PY scripts/check_architecture_principles.py` on the staged tree.

**F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`. `git diff --check` before each commit.

**What could move, by reading and search. None is expected to; F1 is the check by execution.**

| Census | What it keys on | This change |
|---|---|---|
| `srp-size` | a class over 500 lines or 15 direct methods; it freezes which trigger a class has crossed, not by how much | `MessageStore`, `WardRoomService` and `WardRoomRouter` are frozen as debt with both triggers already (`architecture-baseline.yaml:1003-1036`). They grow by 3, 1 and 7 lines and by no method, so no row changes |
| AD-1346's store census | `(file, function)` rows for `MessageStore.create_post` and its check in `WardRoomService.create_post`, and the name of the author parameter | same functions, same check call, same `author_id` |
| AST positions: AD-1346's store writes (`test_ad1346_admission_store_writes.py:323-328`) | the statement index of the check in the four Ward Room service methods: 1, right after the guard and right before the `return` | **v1 moved it to 2 with a docstring.** v2 adds no statement to `WardRoomService.create_post`. The other three methods are not edited |
| Calls keyed by `file:line`: BF-938, AD-1360 S2b | each `Episode(` call with its innermost function; the line comes from the same parse and only labels a message | the two calls in `_after_post_commit` move down by 3 lines; their function and arguments stay |
| AD-1343's seam registry | the `active_stop` and `dispatch_async` calls in `_route_to_agents` | that function is untouched |
| AD-1428's credit census, AD-1195's pair freeze | `record_outcome`, `log` pairs | untouched |
| Text pins | `list_channels`, `now = time.time()` in `route_event`; words in `messages.py` and `service.py` | none is added or removed |

**Gate (main session):** one canonical broad gate with `--receipt`, after `--preflight-only` against the committed candidate.

## 8. Review brief (GPT Diff Reviewer, round 1)

"Item #2165 entry M1 (BF-1131). When a thread names a member whom the Captain has stopped, `WardRoomRouter._post_stop_notice` posts a notice, and the router then routed that notice as a crew post: members were notified again and the thread lost one agent round. `create_post` now takes `wakes_crew` (True by default); the stop notice passes False; the post-created event then carries `wakes_crew: False`; the router ignores that event. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) The notice is still posted once per thread and stop, with the same text and author. (b) Its event causes no dispatch, no change of `_thread_rounds`, no second refusal count and no BF-200 notice, in a department channel and in a DM. (c) In `route_event_coalesced` the notice neither cancels nor replaces a waiting timer. (d) An event without the key is routed as before, in both entries, and the event of every other post is equal to what it was. (e) The mark survives JetStream's JSON in `startup/communication.py` and `startup/finalize.py`. (f) No caller other than `_post_stop_notice` passes `wakes_crew`, and no API route forwards it from a request. (g) The AgentWork posts, which are `system` posts too, still wake the members. (h) BF-903's visitor guard and AD-1346's store check in `WardRoomService.create_post` are unchanged and still are the first two statements of its body (no docstring comes before them). (i) No consumer of the event expects an exact set of keys. (j) The tests fail without the change, and no existing test was edited. (k) The tracker entries and the PR paragraph claim no more than the diff does and carry the commit date. Accepted limits, intended: BF-200's DM exchange-limit notice still wakes the next member; which other `system` posts may wake crew is not decided here; the sender in a DM is not notified of the notice, which stays in the thread; two ordinary posts in one coalescing window still behave as before. Out of scope: any file under `ui/`, the live data directory. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumer that must accept it:** `WardRoomRouter.route_event_coalesced`, the one production entry for both the JetStream consumer and the fallback path.

## 9. Implementation

### Q-1: `src/probos/ward_room/messages.py` (base `:165-172`, the signature and docstring of `create_post`; commit C1)

SEARCH:
```python
        parent_id: str | None = None, author_callsign: str = "",
        *, grounding: str = "",
    ) -> WardRoomPost:
        """Reply to thread or nested reply to post, and return the post once its commit completed.

        #2089 A2: the steps after the commit (``_after_post_commit``) log and degrade an ``Exception``, so a return
        means the post is stored and an ``Exception`` means the commit did not complete. A cancellation propagates.
        """
```
REPLACE:
```python
        parent_id: str | None = None, author_callsign: str = "",
        *, grounding: str = "", wakes_crew: bool = True,
    ) -> WardRoomPost:
        """Reply to thread or nested reply to post, and return the post once its commit completed.

        #2089 A2: the steps after the commit (``_after_post_commit``) log and degrade an ``Exception``, so a return
        means the post is stored and an ``Exception`` means the commit did not complete. A cancellation propagates.
        BF-1131 (#2165 M1): ``wakes_crew=False`` marks the post's event, and the router then notifies nobody of it.
        The mark is in the event because the event is sent before this returns, so the caller cannot name the post.
        """
```

### Q-2: `src/probos/ward_room/messages.py` (base `:266`, the call of `_after_post_commit`)

SEARCH:
```python
            await self._after_post_commit(post, thread_channel_id, peer_matches)
```
REPLACE:
```python
            await self._after_post_commit(post, thread_channel_id, peer_matches, wakes_crew=wakes_crew)
```

### Q-3: `src/probos/ward_room/messages.py` (base `:272-273`, the signature of `_after_post_commit`)

SEARCH:
```python
        self, post: WardRoomPost, thread_channel_id: str, peer_matches: list[dict[str, Any]],
    ) -> None:
```
REPLACE:
```python
        self, post: WardRoomPost, thread_channel_id: str, peer_matches: list[dict[str, Any]], *, wakes_crew: bool = True,
    ) -> None:
```

### Q-4: `src/probos/ward_room/messages.py` (base `:290`, the post-created event)

SEARCH:
```python
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the post is made; "" outside one
        })
```
REPLACE:
```python
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the post is made; "" outside one
            **({} if wakes_crew else {"wakes_crew": False}),  # BF-1131: only on a post that wakes nobody
        })
```

### Q-5: `src/probos/ward_room/service.py` (base `:493-495`, the signature of `create_post`; changed in v2)

No docstring here: AD-1346's census pins the guard and the check as statements 0 and 1 of this body. Q-1's docstring documents `wakes_crew`.

SEARCH:
```python
        parent_id: str | None = None, author_callsign: str = "",
    ) -> WardRoomPost:
        await self._require_visitor_write(author_id, "create_post", _CHANNEL_TYPE_OF_THREAD, thread_id)  # BF-903
```
REPLACE:
```python
        parent_id: str | None = None, author_callsign: str = "",
        *, wakes_crew: bool = True,  # BF-1131: MessageStore.create_post says what it does
    ) -> WardRoomPost:
        await self._require_visitor_write(author_id, "create_post", _CHANNEL_TYPE_OF_THREAD, thread_id)  # BF-903
```

### Q-6: `src/probos/ward_room/service.py` (base `:498-500`, the delegation)

SEARCH:
```python
            thread_id, author_id, body, parent_id, author_callsign,
            grounding=self._lookup_grounding.grounding_text(author_id),
        )
```
REPLACE:
```python
            thread_id, author_id, body, parent_id, author_callsign,
            grounding=self._lookup_grounding.grounding_text(author_id), wakes_crew=wakes_crew,
        )
```

### Q-7: `src/probos/ward_room_router.py` (base `:333-335`, the stop notice)

SEARCH:
```python
                body=f"[System] {stopped.notice(callsign)}",
                author_callsign="System",
            )
```
REPLACE:
```python
                body=f"[System] {stopped.notice(callsign)}",
                author_callsign="System",
                wakes_crew=False,  # BF-1131 (#2165 M1): it informs the thread; it is not a turn for the crew to answer
            )
```

### Q-8: `src/probos/ward_room_router.py` (base `:378-379`, the coalesced entry)

SEARCH:
```python
        # Thread creation and non-post events: route immediately
        if event_type != "ward_room_post_created" or self._coalesce_ms <= 0:
```
REPLACE:
```python
        # Thread creation and non-post events: route immediately. BF-1131: so is a post that wakes nobody. route_event
        # ignores it, and on the timer below it would take the place of a post of this thread that waits to be routed.
        if event_type != "ward_room_post_created" or self._coalesce_ms <= 0 or data.get("wakes_crew") is False:
```

### Q-9: `src/probos/ward_room_router.py` (base `:458-462`, `route_event`, after the event-type check)

SEARCH:
```python
        if event_type not in ("ward_room_thread_created", "ward_room_post_created"):
            return

        author_id = data.get("author_id", "")
```
REPLACE:
```python
        if event_type not in ("ward_room_thread_created", "ward_room_post_created"):
            return

        # BF-1131 (#2165 M1): a post marked as waking nobody notifies no agent and spends no agent round. Only the stop
        # notice is marked; any other post by "system" is routed as before.
        if data.get("wakes_crew") is False:
            return

        author_id = data.get("author_id", "")
```

### Q-10: `tests/test_bf1131_stop_notice_wakes_nobody.py` (new file)

```python
"""BF-1131 (#2165 M1): the notice that a named member is stopped wakes nobody and spends no agent round.

Real objects: the Ward Room on tmp_path, the router, the callsign registry and the stop service (BF-1072's rig), and
the runner of agent work. Forge, LaForge and Tucker are stand-ins subscribed to Engineering; the bus records each
notification and admits it. The post events are the ones the Ward Room emitted.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.agent_work_runner import AgentWorkRunner
from probos.workforce import AGENT_WORK_METADATA_KEY
from tests.test_bf1072_ward_room_cap_mentions_mode import (
    _POST_EVENT,
    _STOP_REASON,
    _THREAD_EVENT,
    _create,
    _notices,
    _rig,
)
from tests.test_bf1074_fanout_log_level_announce_name_queue_order import _item

_QUESTION = "@Forge @LaForge coolant loop status?"


def _posts(rig: SimpleNamespace) -> list[dict[str, Any]]:
    """The data of each post event since the thread was created, in the order emitted."""
    return [data for name, data in rig.events if name == _POST_EVENT]


@pytest.mark.parametrize("cap", [0, 1])
async def test_a_stop_notice_wakes_nobody_and_spends_no_round(tmp_path: Path, cap: int) -> None:
    """D3: a Captain thread names Forge, who is stopped, and LaForge. LaForge is notified once, by the thread; the
    notice about Forge, sent through JSON as JetStream sends it, notifies nobody. Before, it notified LaForge again
    (and Tucker without a cap), spent a round and counted a second refusal."""
    async with _rig(tmp_path) as rig:
        issued = await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", _QUESTION, max_responders=cap)
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.laforge.id, True)]  # premise
        [notice] = _posts(rig)
        assert notice["author_id"] == "system"  # premise: the router's own post
        rig.sent.clear()

        await rig.router.route_event(_POST_EVENT, json.loads(json.dumps(notice)))

        assert rig.sent == []
        assert rig.router._thread_rounds.get(created["thread_id"], 0) == 0
        assert rig.stops.refused_counts(issued.record.stop_id) == {"ward_room": 1}


async def test_a_stop_notice_does_not_take_the_place_of_a_post_that_waits(tmp_path: Path) -> None:
    """D4: the Captain's reply waits in the coalescing window when the notice arrives. The reply is still routed. A
    notice that took over the thread's timer would leave the reply unrouted."""
    async with _rig(tmp_path) as rig:
        await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", _QUESTION)
        reply = await rig.ward_room.create_post(
            created["thread_id"], "captain", "The port loop, I mean.", author_callsign="Captain",
        )
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        waiting, notice = _posts(rig)
        assert (waiting["post_id"], notice["author_id"]) == (reply.id, "system")  # premise
        rig.sent.clear()

        await rig.router.route_event_coalesced(_POST_EVENT, waiting)
        await rig.router.route_event_coalesced(_POST_EVENT, notice)
        async with asyncio.timeout(10.0):  # the window is 200 ms
            while not rig.sent:
                await asyncio.sleep(0.01)

        assert {intent.params["trigger_post_id"] for intent in rig.sent} == {reply.id}


async def test_only_the_stop_notice_says_that_it_wakes_nobody(tmp_path: Path) -> None:
    """D2: the key is on the notice's event and on no other, so every other post event keeps its shape."""
    async with _rig(tmp_path) as rig:
        await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", _QUESTION)
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        for author_id, callsign in (("captain", "Captain"), ("system", "Ship's Computer")):
            await rig.ward_room.create_post(created["thread_id"], author_id, "Any news?", author_callsign=callsign)

        notice, reply, computer = _posts(rig)

        assert notice.get("wakes_crew") is False
        assert "wakes_crew" not in reply and "wakes_crew" not in computer


async def test_a_work_notice_in_the_same_kind_of_thread_still_wakes_the_crew(tmp_path: Path) -> None:
    """D6, the control: a post of the Ship's Computer has the author id of the stop notice. The real runner reports a
    declined work item in the thread, and the members of the channel are notified, as before."""
    async with _rig(tmp_path) as rig:
        created = await _create(rig, "captain", "Captain", "Coolant log, please.")
        item = _item()
        item.metadata[AGENT_WORK_METADATA_KEY]["origin"]["thread_id"] = created["thread_id"]
        member = SimpleNamespace(slot_id="forge-1", department="engineering")
        runner = AgentWorkRunner(
            service=SimpleNamespace(
                crew_member=lambda key: member, notice_recipients=AsyncMock(return_value=("pulaski-1",)),
            ),
            store=SimpleNamespace(
                get_work_item=AsyncMock(return_value=item), claim_work_notice=AsyncMock(return_value=True),
            ),
            ward_room=rig.ward_room, tools=object(), requests=object(), parking=object(), executor=object(),
            runtime=None, agents=object(), callsign_of={"forge-1": "Forge", "pulaski-1": "Pulaski"}.__getitem__,
        )
        assert (await runner.decline("forge-1", item.id, "on the warp core"))[0] == "declined"
        [posted] = _posts(rig)
        assert (posted["author_id"], posted["thread_id"]) == ("system", created["thread_id"])  # premise

        await rig.router.route_event(_POST_EVENT, posted)

        assert [recipient for recipient, _named in _notices(rig)] == [rig.forge.id, rig.laforge.id, rig.tucker.id]
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2165 (YYYY-MM-DD), BF-1131 -- a notice that a member is stopped no longer wakes the crew.**
- **Cause.** When a thread names a member whom the Captain has stopped, the Ward Room router posts one line that says so. The router then routed its own line as a crew post: members subscribed to the channel were notified a second time, and the thread lost one of its agent rounds before anyone had replied.
- **Change.** `create_post` takes `wakes_crew`, True by default. The stop notice passes False, its event carries that, and the router ignores the event. A notice also no longer takes the place of a post that waits in the 200 ms coalescing window. The notice itself is posted as before, once per thread and stop. Restart; no UI change, no new setting. Tests: `tests/test_bf1131_stop_notice_wakes_nobody.py`. Contract `prompts/bf-1131-a-stop-notice-does-not-wake-the-crew-it-was-posted-for.md`.
- **Not in this slice.** Every other post of the Ship's Computer is routed as before, the notice about a DM's exchange limit included, which still wakes the next member.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2165 -- BF-1131: the author of a post says when it wakes nobody (YYYY-MM-DD, #2165)
- **The rule.** A Ward Room post wakes the crew unless its author passes `wakes_crew=False`. The mark travels in the post's event, and only an event that has it is ignored by the router. Today one post has it: the notice that a named member is stopped by the Captain.
- **Why in the event.** The event is sent before `create_post` returns, so the router cannot know the id of its own post in time, and the event may pass through JetStream or outlive a restart. BF-1072 left this mark out because it widens a shared shape; it is added here as the whole of a slice, and the event of every other post is unchanged.
- **A post that wakes nobody never waits.** It skips the coalescing timer, because on the timer it would replace a post that somebody must hear.
- **Rejected.** Recognising the notice by its display name or by the author `system`: the posts about agent work have that author and must wake the members they name. A context variable: it works, but nothing at the call shows it. Which other system posts may wake the crew is not decided here.

```

## 10. PR body paragraph

> **BF-1131 (#2165, entry M1): a notice that a member is stopped no longer wakes the crew.** When a thread names a member whom the Captain has stopped, the Ward Room router posts one line that says so, and then routed that line as a crew post. Members subscribed to the channel were notified again and the thread lost one agent round. `create_post` now takes `wakes_crew` (True by default); the stop notice passes False, its event says so, and the router ignores it. The notice also no longer takes the place of a post that waits in the coalescing window. Reach before this change: a Captain's stop in effect, a thread that names the stopped member, and the first such post under that stop in that thread. Every other post, those of the Ship's Computer included, has the same event and the same routing. The tests run the real Ward Room, router, stop service and agent work runner, and each mutant of the contract's table is detected. No existing test, schema, setting or UI file changes. Not in this slice: the notice about a DM's exchange limit, which still wakes the next member, and which other system posts may wake the crew. Refs #2165.

## 11. What this does not change

- **The notice:** its text, author, display name, dedup key, and the WARNING when it cannot be posted.
- **The stop:** who is refused, and where.
- **BF-200's cap notices,** AgentWork's posts, drill notices, and every `create_thread`: threads have no such keyword.
- **The coalescing of ordinary posts:** the latest still replaces the one that waits.
- **The stored post:** no column, no schema, no episode or credibility change.
- **The HXI and the API:** `POST /threads/{id}/posts` names its arguments and has no field for the mark (`routers/wardroom.py:356-360`).

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2). Both entries start with `#2165`, so `scripts/gen_ad_ledger.py` reads neither as an entry head. `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row.

**After the merge, by the orchestrator, on #2165 (which stays as it is otherwise):**
- Tick M1 by hand and name the merge commit.
- Record two neighbours, no new issue:
  1. **P4, ordinary in a DM between members. BF-200's exchange-limit notice wakes the next member and spends a round.** `ward_room_router.py:734` posts it and `route_event` routes it. It is the part of M1's text that this slice leaves. One argument (`wakes_crew=False` at `:310`) would settle it, but whether that member should be woken to end the talk is a choice about system posts, so M1's wider question goes with it.
  2. **P3, ordinary, read and not run. Within the coalescing window a later post replaces an earlier one, whoever wrote it.** `ward_room_router.py:388-391`. If a member posts in a thread less than 200 ms after the Captain, the Captain's event is dropped: the members he named are not notified as named and the round count is not reset (`:469-478`). AD-616 meant "the latest event stands for the thread", which is untrue when the authors differ. T2 shows the mechanism for a notice. It needs its own contract.

## 13. Acceptance criteria

- [ ] The red-before run gave 4 failed and 1 passed in the new file; every Q block applied, each SEARCH matched once.
- [ ] A stop notice causes no dispatch, no round and no second refusal, with and without a cap (T1).
- [ ] A Captain's reply that waits in the window is routed when the notice arrives (T2).
- [ ] The key is on the stop notice's event and on no other (T3).
- [ ] A post of the real AgentWork runner still wakes the members (T4).
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] F1a to F1q and the architecture check green on the staged tree; no existing test edited.
- [ ] The live data directory was not read or written.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] #2165: M1 ticked by hand, the two neighbours of section 12 recorded, the umbrella not ended.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 12 `Q-` headings in document order (Q-1 to Q-10, Q-K1, Q-K2): 11 SEARCH/REPLACE blocks and 1 new file. Blocks per file: `messages.py` 4, `service.py` 2, `ward_room_router.py` 3, the new test file 1, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 4; C2 4 (2 if the generator changes nothing). Placeholders: the date in C2 (2). New test functions 4, new nodes 5, existing tests edited 0. Mutants 10, no-op controls 2. Scripts outside the repository: 0.

## 14. Verified Against Codebase (2026-12-24; `ecf7a2648`, this worktree)

```
src/probos/ward_room_router.py:267-317                 BF-200's cap notices: author "system", callsign "System"
ward_room_router.py:319-340                            _post_stop_notice; the dedup key at :323
ward_room_router.py:365-429                            route_event_coalesced: one timer per thread, cancelled at :389-391
ward_room_router.py:431-478                            route_event: evictions, prune, type check, author, Captain reset
ward_room_router.py:507-520,547-569,623-628,686-692    the three gates that stop the other cap notices again
ward_room_router.py:703-717                            stop check, shadow decision, the notice for a direct target only
ward_room_router.py:850-851                            the round counter
ward_room_router.py:1069-1133                          find_targets_for_agent: named, DM partner, department; never ship-wide
src/probos/ward_room/messages.py:163-269               create_post; _after_post_commit awaited at :266 before the return
messages.py:271-291                                    the emit is a plain call, inline, the first step after the commit
messages.py:924-927                                    BF-1048: a system post is not a turn of the conversation
src/probos/ward_room/service.py:491-500                the service method: visitor guard, store check, delegation
src/probos/startup/communication.py:470-508            emit: HXI at once; then JetStream, or a new task on the fallback
src/probos/startup/finalize.py:6003-6020               the JetStream consumer: msg.data without event_type, then the router
src/probos/agent_stop.py:258-264,382-396               the notice's text; the refusal count
src/probos/agent_work_runner.py:84-85,217-223,513-536,807-834   SHIP_COMPUTER_ID; the origin thread; decline; _post
src/probos/routers/wardroom.py:356-360                 the API's call names its five arguments
src/probos/proactive.py:1347-1370                      the one direct caller of route_event builds its own dict, no mark
ui/src/store/useStore.ts:4231-4240                     reads thread_id only
DECISIONS.md:554-556                                   BF-1072's rejection of a marker, "in this slice"
tests/test_bf1072_ward_room_cap_mentions_mode.py:1-211 the rig and its helpers, read in full
tests/test_bf1074_...order.py:83-129                   _item and the runner's constructor over stand-ins
tests/test_ad628i_drill_due_checker.py:534-550         a system thread, not a post
tests/test_ad1343_agent_stop.py:1041-1153              the stand-in Ward Room takes **kwargs
tests/test_ad1346_admission_store_writes.py:306-336    WM1: the check's statement index is 1, the guard before it, the return after it
tests/fixtures/ad1346_store_census.py:242-245          the four Ward Room rows; create_post is the one this slice edits
docs/development/architecture-baseline.yaml:1003-1036  the three classes, triggers lines and methods
scripts/gen_ad_ledger.py:137-143                       the status words
```

**What differs from the premise as given:**
- The premise holds. Line numbers moved: the notice is at `:319-340`, the author check at `:462-464`, the shadow decision at `:713`, the round at `:850-851`.
- A change in `route_event` alone would lose a waiting post (section 2, the trap).
- The notice's routing also counts a second refusal under the stop.
- DM convergence is a fourth kind of BF-200 notice that the entry does not list. Its gate normally stops it again; read, not run.
- Of the 13 Ward Room producers, the seven in All Hands wake nobody today, because a post that is not the Captain's is never sent ship-wide.

**Executed while drafting.** No pytest and nothing of the product. File reads; repository searches (Grep, Glob and `grep`); `ls`; `wc -l`; `sha256sum` of this file; `git log`; `git status --short`; one `gh search issues` that the repository name made fail. No scratch script was written. `scripts/ad_ceiling.py` was not run, because the number was given. Every count (5 nodes, 4 red before, the mutant cells) comes from reading the test code and the change.

**v2 (2026-12-24).** File reads and Grep searches only; no pytest, no script. A hash command was refused by the tool permissions, so this file's sha256 was not taken. The orchestrator ran v1's candidate (tree `8e2ec60feffd587ee81a7d7ed91950121ac4bf73`): red-before 4 failed and 1 passed, the 5 nodes green on the change, the architecture check, every F1 group but F1i, and F2 green; F1i had the one failure that v2 repairs. The mutation rows were read again against v2's Q-5: M4's and M5's Old texts each occur once in `service.py`, and no count changes.

## 15. Absence Verified (2026-12-24)

```
A1  CLAIM: nothing in the repository uses the name wakes_crew yet
    RUN:   grep "wakes_crew|wake_crew" over *.py, *.ts, *.tsx, *.yaml, *.md
    FOUND: no match
    HOLDS: yes
A2  CLAIM: the stop notice has one producer and its dedup key one writer
    RUN:   grep "_post_stop_notice|_cap_notices_posted|agent_stop:" over *.py, *.ts, *.tsx
    FOUND: ward_room_router.py:136,275-281,319-326,716,1417-1418; tests bf193 and bf201 (the set only)
    HOLDS: yes
A3  CLAIM: no other product code reads _thread_rounds
    RUN:   the same grep with "_thread_rounds"
    FOUND: ward_room_router.py:119,470,512,617,851,1411; tests
    HOLDS: yes
A4  CLAIM: no product consumer of the post event needs an exact set of keys
    RUN:   grep "ward_room_post_created|WARD_ROOM_POST_CREATED" over *.py, *.ts, *.tsx
    FOUND: cycle_posts.py, evidence_collector.py, event_persistence.py (a name in a list), finalize.py (subscriptions),
           ward_room_pipeline.py (the name), the router, useStore.ts. The bodies of cycle_posts and event_persistence
           were not read in full
    HOLDS: yes, as far as read; T3 keeps the shape for every other post
A5  CLAIM: no test pins the key set of the event
    RUN:   grep for set(...) == and .keys() == over the seven test files that read the event's data most closely
    FOUND: no match
    HOLDS: for those files; F1 decides
A6  CLAIM: the HXI has no special case for a notice
    RUN:   grep "[System]" and "system" in quotes over ui/src/components/wardroom; grep "stop notice|BF-200" over ui/src
    FOUND: no match
    HOLDS: yes, for that folder and those words
A7  CLAIM: no test calls _after_post_commit or asserts the arguments of create_post through assert_called_with
    RUN:   grep "_after_post_commit"; grep "_messages\.create_post|create_post\.assert_(called|awaited)...with" over tests
    FOUND: no match for either
    HOLDS: yes
A8  CLAIM: #2165 does not name the coalescing neighbour
    RUN:   grep "coalesc" (any case) over the orchestrator's copy of the umbrella's body
    FOUND: no match. Its comments were not read
    HOLDS: for the body
A9  CLAIM: no commit uses BF-1131 yet
    RUN:   git log --all --grep=BF-1131
    FOUND: no commit
    HOLDS: yes, for commits; issue titles were not searched
A10 CLAIM (v2): one test pins a statement position in a function this slice edits, and v2 keeps that position
    RUN:   three greps over tests/**/*.py.
           (1) get_docstring | .body[0], [1], [index], [-1] | index == | body.index( | enumerate(...body) | end_lineno |
               co_firstlineno | getsourcelines
           (2) getsource | ast.parse | ast.unparse | .lineno | inspect.signature | read_text(, over 38 test files that
               name the router, the service or the store and also match a shape pattern; test_bf157 and test_ad615, which
               only read the files as text, were read beside them
           (3) rglob("*.py") | src_sources() | os.walk(, the scans of the whole of src or tests
    FOUND: (1) test_ad1346_admission_store_writes.py:323-328, WardRoomService.create_post. The other hits are loop
               counters, page or model indexes, synthetic sources, or functions of other files
           (2) route_event: test_ad616:25 (no "list_channels"), test_bf190:34 (no "now = time.time()"). The three files
               as text: test_bf156:56,68, test_bf157:13,20,45, test_bf164:33-62, test_ad615:58,68. The router's
               dispatch_async guard: test_bf815:445-467. No edit adds or removes what these look for
           (3) by the lines around each hit, each looks for names, imports, calls or patterns that no edit adds.
               The helper each scan calls was not opened in every case
    HOLDS: yes, as far as read; F1 decides
```

**Not verified:**
- Anything by execution: the red-before run, the windows, the mutation table, the broad gate.
- That each SEARCH matches once by a script: checked against grep results and the text read.
- The entry's scan of 16 producers was not repeated as an AST scan. A text search for the literal and for `SHIP_COMPUTER_ID` found the same 16 sites.
- That the JetStream client returns a JSON `false` as `False`: read as ordinary JSON, not run over NATS.
- Whether the live vessel has ever posted a stop notice.

## 16. Prior Art and Blind Spots

- **Internal.** BF-1072 (review round 1, F8) measured the defect and rejected a marker for its own slice. BF-1048 decided that a system notice is not a turn of the conversation; this gives the router the same rule for one notice. AD-1393 S1b put `cycle_id` into the same event additively and is the precedent for the extra key.
- **External.** None searched: this is plumbing between two ProbOS components. No row of `docs/research/reference-projects.md` was examined or updated.
- **Blind spots, each decided.** (1) The coalescing timer (D4, T2). (2) The second refusal count (T1). (3) A notice in a DM (D7). (4) A marked post at the round limit used to make a BF-200 notice about a notice; it no longer can (D3). (5) A mark sent by an API client: not possible, the route names its arguments. (6) Two ordinary posts in one window: recorded, not in this slice (section 12).
