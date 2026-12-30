# AD-1382 -- standing orders and directives carry a reason, an owner and a review date, and show when their premise is gone

**Drafted by:** `claude-architect (Opus 5.6), 2026-12-29`
**Revised by:** `claude-architect (Opus 5.6), 2026-12-29, after round 1 of the review, and after the first executed run, and after round 2`

Design: holds: the reasons live in one data file beside the orders, so no prompt changes, and one module computes the list each time it is read, so there is no second copy that can go stale. Evidence: `compose_instructions` reads only `<name>.md` files and `directive.content` (`standing_orders.py:154-163`, `:523-530`), and directives are stored as JSON (`directive_store.py:164-172`).

**Status:** ready to build. **Issue:** #1948, which stays open after this slice (2.7).
**Number:** AD-1382, the issue's own. None allocated.
**Base:** `G:\tmp\prep-3a`, main `ada62df18`. Line numbers are readings of that tree; the blocks go by text.
**Size:** 3 new product files (one is data), 10 changed ones, 1 new test file (27 functions, 63 cases), one generated baseline line, the trackers and the ledger pair. No setting. One line is added to one existing test (U-15); no other existing test changes.
**Not run by the author,** who ran no test, probe or mutant, and imported nothing. Each "red before" and mutant result is read from the code. What the orchestrator ran is in section 10. What the review showed is in sections 2, 3 and 12.

## 1. Problem

1. **An order does not say why it exists.** The standing orders hold 135 `## ` sections in 28 files. None records a reason, an owner or a date of review.
2. **A directive says who issued it, and not why** (`directive_store.py:33-48`). `expires_at=None` means "until revoked", and nobody has to choose that.
3. **Nothing notices when an order's subject is gone.** The first case is already there: `emergent_detector.md` gives standing orders to an agent type that no class defines and the spawner does not register (section 11).
4. **An agent that notices has no direct way to say so.** `[PROPOSAL]` posts to a Ward Room channel, but the post does not name an order in a form anything reads.

## 2. Decisions

**2.1 Where the metadata lives: `config/standing_orders/order_reviews.yaml`.**

- One row for each `## ` section. The key is `<file>#<heading>`, for example `ship.md#Import Conventions`. A file gives its sections an owner, a review date and a premise; a section may override any of them. `permanent` is a legal review value, and I chose it for no row: that is the Captain's to choose.
- The directory is a Captain document (`builder_paths.py:217`), so an agent build cannot move its own order's review date.
- The loaders of prompts read `*.md` in that directory and `*.yaml` in `crew_profiles/` only (`standing_orders.py:129`, `crew_profile.py:727`), so the new file reaches no prompt.

| Rank | Option | Verdict |
|---|---|---|
| 1 | one data file, one row per section | **chosen** |
| 2 | front matter or comments in the `.md` files | changes the prompt of every crew member |
| 3 | rows in a database | the reason would live apart from the text it explains, outside review |

**2.2 Who writes the rows: this contract does (U-4).** I wrote the 135 reasons from the full text of each section, so the build copies one file. A reason says what its section is for. A past event stands in one only where the section itself records it: `builder.md` (the process cleanup) and `data_analyst.md` (its standards). The reasons are drafts for their owners to correct, and the review date is when that happens at the latest. The test that a section without a row fails is `test_every_section_has_a_row_and_every_row_a_section`. No split: the rows are 135 short lines.

**2.3 The premise check.** One kind of claim: a named thing still exists. `file:<path>`, `setting:<dotted path>` or `agent:<type>`.

- The names come from the row. For a directive the premise is its own target: the agent type it is addressed to.
- An agent type exists when the spawner has a template for it (`spawner.py:35`). `_AGENT_DEPARTMENTS` is not used: it still lists `emergent_detector`.
- **It runs after each full dream** (`dream_complete` with `dream_type` "full", `dreaming.py:3259-3273`), and each time the list is read. A full dream is the ship's own maintenance cycle, so there is no new loop, no start and no stop to own.
- After a dream it raises one Bridge alert when there is a finding it has not reported since the start. A list that nobody is told about is how the records history stood still for eleven weeks (`records_history_watch.py:1-6`).
- What counts as reported is the order, the kind and what tells two such findings apart: the premise that is gone, or the flag's agent type and time. So a second broken premise, a second agent's flag and a flag raised again after it was settled each raise an alert. An agent that repeats a flag that is still open changes its words and not its time, so a repeat raises none.
- A missing reason is on the list, and raises no alert: the Captain may have many old directives, and that is no event.
- **It never changes an order.** It reads files, the config and the store. `test_a_check_changes_no_order` compares every byte and row before and after. `match` filters `all_directives` itself, because `get_active_for_agent` writes the expiry of a lapsed directive while it reads (`directive_store.py:253-257`).
- **The stop.** The listener is kept as `runtime.order_reviews_listener`, because `remove_event_listener` compares by identity and a bound method is a new object each time. Directly before the directive store goes, in a normal stop and in a rollback, `shutdown()` ends the reviews (`OrderReviews.end`), removes the listener and drops both references. Ended reviews do nothing with a dream event, so a callback that an event bus still holds is harmless (section 3, limits). The part of `shutdown()` that does this is a helper that logs its own failure and not a `with steps(...)` step: `test_issue1419_failed_start_rollback.py:1438` pins the set of those steps.

**2.4 The Captain's view.** `/orders review` in the shell, which the HXI chat also runs (`api.py:79-114`), and `GET /api/crew/orders/review`. No UI work. Four kinds, in this order: `premise`, `due`, `flagged`, `missing`. I left the text of `/orders` in the command table as it is, because `test_shell.py:157` pins it; the alert, `/order` and the usage text name the new forms.

**2.5 The agent's flag: one tool, `flag_order`.**

| Rank | Option | Verdict |
|---|---|---|
| 1 | a tool that records the flag and posts it through the existing improvement-proposal path | **chosen** |
| 2 | teach `[PROPOSAL]` for orders | needs new prompt text, which 2.1 rules out |
| 3 | read the flags back from the Ward Room | its threads are pruned, so a flag would drop off the list by itself |
| 4 | a capability request | an approval there grants something; a flag must have no effect |

- She names the order as she reads it: its heading, or words of a directive. A heading that two of her files share is answered with both keys to choose from.
- The flag goes to the list (a row in `directives.db`, one for each order and agent type) and to the owner (a proposal in the Ward Room that mentions the owner's callsign).
- Nothing else happens. The order still stands, and the tool's answer says so.
- **No setting.** Without the tool the last part of "Done when" is not met. It is offered like `drill_query`, which has none either. Cost: one tool description on each agentic turn. It is in neither the plan-mode set nor the tier table, so plan mode withholds it and an agent-work call to it goes to the Captain. A census test wants that decision written down for each tool the executor can offer, so U-15 names `flag_order` as withheld there, beside `belief_conflicts`: it writes a flag and posts it, and plan mode is for tools that only read.
- It starts no agent work, so it touches nothing that the Captain paused.

**2.6 A directive's reason.** Two optional fields, `reason` and `review`. `/orders why <id> <YYYY-MM-DD|permanent> <reason>` or the existing `PATCH /api/crew/directives/{id}` sets both together, on an active or pending directive. The id is the whole id or at least its first eight characters, as the shell prints them, compared as plain text, in the case it is stored in. Anything else, and a start that two directives share, is refused and nothing is written. A PATCH with content and reason finds the directive once, by that rule, and writes neither when it is refused. A directive that lapses by itself needs no review date. `/order` stays as it is and prints how to add the reason. The three places where code issues a directive now give one: the Counselor's guidance and the two procedure approvals. Code never writes a reason for an order that somebody else issued.

**2.7 The condition: "the existing directives have reasons" is NOT met by this slice, and #1948 stays open.**

- My reason: the line is the Captain's acceptance line and it is about facts on his vessel. A mechanism that lists what is missing is not the same as nothing missing, and I may not read the vessel to find out.
- The rest of the line is met by the build: the standing orders have reasons, owners and dates, the check runs, the view shows it, and agents can flag.
- **What ends it, with no more code:** after the vessel runs this build, the Captain types `/orders review`. If it shows no `missing` directive, #1948 is done at once. Otherwise each one gets a reason (`/orders why`) or is revoked (`/revoke`).
- **The smallest remaining slice** is that act. No code slice is left.

**2.8 Out of scope:** the self-audit (#1566), skills (the issue names them once; `Done when` does not), contradictions between orders (#2079), and whether the Constitution outranks a directive (#1947).

**2.9 Narrow interfaces.** The SOLID section of `docs/development/engineering-principles.md` (lines 10 and 11) asks new services to depend on narrow Protocols. So `OrderReviews` takes an `OrderStore`, and the tool takes three small Protocols for the agents, the callsigns and the router, each declared beside its consumer, as `tools/message_receipts_tool.py:124-140` does. The tool keeps `OrderReviews` itself: it is the front of that one class.

## 3. Return-path table

| # | Event | Result | Shown by (T-1) |
|---|---|---|---|
| 1 | section without a row, or a row without a section | `missing`, `premise` | `test_a_section_and_its_row_that_do_not_meet_are_reported` |
| 2 | the row file cannot be read | one `missing` finding that says so; directives are still listed | `test_an_unreadable_row_file_is_said_and_the_rest_still_listed` |
| 3 | alert refused or not posted | not counted as reported; raised again after the first full dream that comes later than the alert service's cooldown | `test_an_alert_that_was_not_posted_is_raised_again` (cooldown 0) |
| 4 | the check raises | one warning; the event loop goes on | `test_a_check_that_raises_is_one_warning` |
| 5 | the Ward Room refuses the post | the flag is on the list, and the answer says it was not posted | `test_a_flag_stays_on_the_list_when_the_post_is_refused` |
| 6 | unknown or shared heading, short text, extra parameter, arguments that are no object, no write permission | refused, no row of the store changes | `test_a_flag_that_is_refused_stores_nothing` |
| 7 | a reason for an id that names no directive, or two | refused, neither reason nor content is written | `test_a_reason_is_refused_unless_it_names_one_directive` |
| 8 | the ship stops, or its start fails | the reviews are ended, and the runtime's listener entry and references are gone, before the store goes; a dream event delivered later does nothing | `test_a_stop_lets_the_reviews_go_before_their_store`, `test_ended_reviews_do_nothing_after_a_dream` |

**Limits, recorded.**

- A restart reports a lasting finding once more. A vessel whose dreams are off gets no alert, and its list still works. The text before a file's first `## ` has no row. Whoever can use the shell or the API is taken as the Captain, as for `/order` today.
- **A refused post uses up the cooldown.** `BridgeAlertService._should_emit` stamps the attempt before the post (`bridge_alerts.py:229`), so the retry waits until `bridge_alerts.cooldown_seconds` (300 by default) has passed and a full dream comes after that. The finding is on the list meanwhile. Not changed here: the stamp is shared by every alert of the ship.
- **One order file that cannot be read stops the whole list.** `section_keys` runs outside the handler of `_orders`, so `/orders review` and the route fail, and a dream logs one warning. It takes a shipped file that cannot be read; the review caused it by injection only.
- **Forward only.** An older build can open an upgraded database and read it. If it amends or revokes a directive, it writes the row without `reason` and `review`, and after the next upgrade `/orders review` lists that directive as `missing` again. The order itself is not lost. After a rollback the Captain gives those reasons once more; nothing else is needed.
- **`get`, `amend` and `revoke` still take any text as the start of an id** (`directive_store.py`, `LIKE`). So a PATCH with content alone, the DELETE route and `/revoke` behave as before this slice. The weakness is older than it and stays out of it.
- A review date that is moved and reached again between two full dreams raises no second alert. The list shows it.
- **The NATS subscription outlives the listener.** `remove_event_listener` takes any listener, that of AD-1131 included, from the local list only, and the subscription made for it lasts until NATS stops, which is after the directive store goes. This slice does not change that; it makes its own callback do nothing.
- **The agents stop after the directive store goes**, so a `flag_order` call in that window fails and stores no flag.
- **The cleanup of U-14 runs in the first normal stop of a runtime instance, and in a rollback.** It does not run in a second normal stop of the same instance: `shutdown()` returns at its `_shutdown_started` guard, which no later `start()` resets. The guard is older than this slice, and it skips the whole teardown, not only this part.

## 4. Operation order and commits

1. **C0**: this contract.
2. **C1**: U-1 to U-15 and T-1. Body: `Refs #1948.`
3. **C2**: U-K1, U-K2 and the ledger pair by `scripts/gen_ad_ledger.py`.

**Exact paths of C1 (16):** `config/standing_orders/order_reviews.yaml`, `docs/development/store-baseline.yaml`, `src/probos/bridge_alerts.py`, `src/probos/cognitive/agentic_dispatch.py`, `src/probos/cognitive/counselor.py`, `src/probos/directive_store.py`, `src/probos/experience/commands/commands_directives.py`, `src/probos/experience/commands/commands_procedure.py`, `src/probos/order_reviews.py`, `src/probos/routers/crew.py`, `src/probos/routers/procedures.py`, `src/probos/runtime.py`, `src/probos/startup/shutdown.py`, `src/probos/tools/flag_order_tool.py`, `tests/test_ad1156_plan_execute_mode.py`, `tests/test_ad1382_order_reviews.py`.

**Counts for the build script:** 32 blocks in 12 changed files (U-1 10, U-5 1, U-6 4, U-7 3, U-8 3, U-9 4, U-10 1, U-11 1, U-12 1, U-13 1, U-14 2, U-15 1), 4 new files (U-2, U-3, U-4, T-1), 27 test functions, 63 cases, 41 mutants and one control. Trackers: 2 blocks.

**May not:** change anything in `startup/shutdown.py` beyond the two blocks of U-14, add a `with steps(...)` step there, change an existing test beyond the one line of U-15, or change any `.md` file of `config/standing_orders`, `standing_orders.py`, `effect_tiers.py`, `agent_mode.py`, `proactive.py`, `ward_room_router.py`, `config/system.yaml` or anything in `ui/`.
**Hard stops:** a SEARCH text that does not stand exactly once; an existing test that needs a change other than U-15; a section of the orders with no row on current `main` (add a row in the same form, and say so in the report).

## 5. Tests

On the base plus T-1 only, the file does not collect: `probos.order_reviews` does not exist. So all 63 cases are red there, as one collection error.

| T-1 function | Cases | Pins |
|---|---|---|
| `test_every_section_has_a_row_and_every_row_a_section` | 1 | the shipped file: rows, reasons, owners that exist |
| `test_a_row_must_say_why_and_when` | 4 | the loader refuses an empty reason, a bad date, an unknown premise kind, no owner |
| `test_a_section_and_its_row_that_do_not_meet_are_reported` | 1 | both directions |
| `test_an_unreadable_row_file_is_said_and_the_rest_still_listed` | 1 | degradation |
| `test_a_premise_is_a_named_thing_that_exists` | 8 | the one check |
| `test_an_order_is_due_on_its_review_date` | 4 | the day before, the day, after, `permanent` |
| `test_an_old_directive_is_missing_a_reason_until_somebody_gives_it` | 1 | a row written before this change; the shell command; content and status stay |
| `test_the_list_prints_the_words_as_they_were_written` | 1 | text that looks like console markup survives the real `Console` |
| `test_a_reason_is_refused_unless_it_names_one_directive` | 4 | wildcards, a short id, a shared start: store, PATCH with content and reason, shell |
| `test_an_id_is_taken_in_the_case_it_is_stored_in` | 4 | a stored id with capitals: whole and start are taken, both in small letters are refused |
| `test_what_a_directive_needs` | 5 | target gone, broadcast, lapses by itself, already lapsed, no review date |
| `test_a_check_changes_no_order` | 1 | bytes and rows |
| `test_a_full_dream_alerts_once_for_each_new_finding` | 1 | the schedule, a micro dream, no alert for a missing reason |
| `test_another_finding_of_the_same_order_alerts_too` | 1 | a second premise, a second agent's flag, a flag raised again after it was settled; a repeat of an open flag is silent |
| `test_an_alert_that_was_not_posted_is_raised_again` | 1 | delivery, with the cooldown at 0 |
| `test_a_check_that_raises_is_one_warning` | 1 | degradation |
| `test_ended_reviews_do_nothing_after_a_dream` | 1 | no alert, though there is a finding; the stop test does the same without a store |
| `test_an_agent_flags_an_order_in_its_turn_and_the_captain_sees_and_settles_it` | 1 | the whole chain: executor, registry, tool, store, Ward Room, view, settle |
| `test_a_flag_stays_on_the_list_when_the_post_is_refused` | 1 | delivery |
| `test_only_a_directive_in_force_for_the_agent_can_be_named` | 6 | status, expiry, agent type and department |
| `test_a_flag_that_is_refused_stores_nothing` | 7 | input and permission; no flag, and no directive row changes, a lapsed one included |
| `test_the_tool_is_gated_withheld_in_plan_mode_and_critical` | 1 | classification; its words read as no capability gap |
| `test_the_route_lists_and_the_patch_gives_a_reason` | 1 | the API |
| `test_a_patch_needs_both_parts_of_a_reason` | 2 | the API's refusal |
| `test_the_counselors_guidance_says_why` | 1 | a code issuer |
| `test_a_stop_lets_the_reviews_go_before_their_store` | 2 | a normal stop and a rollback, on the real `shutdown()` and the real store; a dream event after it, as NATS may still deliver one, does nothing |
| `test_a_started_vessel_shows_the_first_broken_premise` | 1 | the runtime wiring, on the shipped rows, and what its stop leaves behind |

No test fails because a day passes: the shipped rows are checked for form and premise, never for being due.
**Not covered:** the two procedure approvals (U-11, U-12) have no new test. Each is two arguments of one existing call. No test connects a NATS bus: the stop test calls the listener itself, which is what the subscription's callback does (`runtime.py:1915-1919`).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks of section 8. A function in Red goes red in at least one case. Each mutant runs T-1's file, except M37: it changes `tests/test_ad1156_plan_execute_mode.py` and runs the one function in its Red column, which is in that same file. T-1 does not see M37, so a run of T-1 alone would report it as survived.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/order_reviews.py` | `return (root / name).exists()` | `return True` | `test_a_premise_is_a_named_thing_that_exists` |
| M2 | `src/probos/order_reviews.py` | `return name in agent_types` | `return True` | `test_a_premise_is_a_named_thing_that_exists`, `test_what_a_directive_needs`, `test_a_started_vessel_shows_the_first_broken_premise` |
| M3 | `src/probos/order_reviews.py` | `if part not in getattr(type(node), "model_fields", {}):` | `if False:` | `test_a_premise_is_a_named_thing_that_exists` |
| M4 | `src/probos/order_reviews.py` | `return review != PERMANENT and review <= day` | `return review != PERMANENT and review < day` | `test_an_order_is_due_on_its_review_date` |
| M5 | `src/probos/order_reviews.py` | `if key not in rows:` | `if False:` | `test_a_section_and_its_row_that_do_not_meet_are_reported` |
| M6 | `src/probos/order_reviews.py` | `for key in sorted(set(rows) - set(keys)):` | `for key in ():` | `test_a_section_and_its_row_that_do_not_meet_are_reported` |
| M7 | `src/probos/order_reviews.py` | `if directive.expires_at is not None and directive.expires_at <= now:` | `if False:` | `test_what_a_directive_needs` |
| M8 | `src/probos/order_reviews.py` | `if not directive.reason or not (directive.review or directive.expires_at):` | `if not directive.reason or not directive.review:` | `test_what_a_directive_needs` |
| M9 | `src/probos/order_reviews.py` | `if data.get("dream_type") != "full":` | `if False:` | `test_a_full_dream_alerts_once_for_each_new_finding` |
| M10 | `src/probos/order_reviews.py` | `if finding.kind != "missing"` | `if True` | `test_a_full_dream_alerts_once_for_each_new_finding` |
| M11 | `src/probos/order_reviews.py` | `if not keys - self._told:` | `if not keys:` | `test_a_full_dream_alerts_once_for_each_new_finding` |
| M12 | `src/probos/order_reviews.py` | `if await self._deliver(alert) is True:` | `if await self._deliver(alert) is not None:` | `test_an_alert_that_was_not_posted_is_raised_again` |
| M13 | `src/probos/order_reviews.py` | `logger.warning("AD-1382: the orders were not checked after this dream; the next one checks again", exc_info=True)` | `raise` | `test_a_check_that_raises_is_one_warning` |
| M14 | `src/probos/order_reviews.py` | `if name in own and wanted == title.casefold() or wanted == key.casefold()` | `if wanted == title.casefold() or wanted == key.casefold()` | `test_an_agent_flags_an_order_in_its_turn_and_the_captain_sees_and_settles_it` |
| M15 | `src/probos/directive_store.py` | `reason=d.get("reason", ""),` | `reason=d["reason"],` | `test_an_old_directive_is_missing_a_reason_until_somebody_gives_it` |
| M16 | `src/probos/directive_store.py` | `"UPDATE order_flags SET settled_at = ? WHERE order_key = ? AND settled_at IS NULL",` | `"UPDATE order_flags SET settled_at = ? WHERE order_key <> ? AND settled_at IS NULL",` | `test_an_agent_flags_an_order_in_its_turn_and_the_captain_sees_and_settles_it` |
| M17 | `src/probos/tools/flag_order_tool.py` | `if context.get("permission") not in _WRITE_GRANTS:` | `if False:` | `test_a_flag_that_is_refused_stores_nothing` |
| M18 | `src/probos/tools/flag_order_tool.py` | `if len(matches) > 1:` | `if False:` | `test_a_flag_that_is_refused_stores_nothing` |
| M19 | `src/probos/tools/flag_order_tool.py` | `f"Owner: @{callsign}" if callsign else f"Owner: {owner}"` | `f"Owner: {owner}"` | `test_an_agent_flags_an_order_in_its_turn_and_the_captain_sees_and_settles_it` |
| M20 | `src/probos/cognitive/agentic_dispatch.py` | `"flag_order",  # AD-1382` | `"flag_order_unlisted",  # AD-1382` | `test_the_tool_is_gated_withheld_in_plan_mode_and_critical` |
| M21 | `src/probos/runtime.py` | `self.add_event_listener(self.order_reviews_listener, [EventType.DREAM_COMPLETE])` | `pass` | `test_a_started_vessel_shows_the_first_broken_premise` |
| M22 | `src/probos/routers/crew.py` | `amended = store.explain(directive_id, why, review) if explained else None` | `amended = store.get(directive_id) if explained else None` | `test_the_route_lists_and_the_patch_gives_a_reason` |
| M23 | `src/probos/directive_store.py` | `if not _DIRECTIVE_ID.fullmatch(directive_id):` | `if False:` | `test_a_reason_is_refused_unless_it_names_one_directive` |
| M24 | `src/probos/directive_store.py` | `if len(rows) != 1:` | `if not rows:` | `test_a_reason_is_refused_unless_it_names_one_directive` |
| M25 | `src/probos/directive_store.py` | `"created_at = CASE WHEN settled_at IS NULL THEN created_at ELSE excluded.created_at END",` | `"created_at = excluded.created_at",` | `test_another_finding_of_the_same_order_alerts_too` |
| M26 | `src/probos/routers/crew.py` | `if content and (amended is not None or not explained):` | `if content:` | `test_a_reason_is_refused_unless_it_names_one_directive` |
| M27 | `src/probos/order_reviews.py` | `for directive in self._directives():` | `for directive in self._store.get_active_for_agent(agent_type, department):` | `test_a_flag_that_is_refused_stores_nothing` |
| M28 | `src/probos/order_reviews.py` | `if directive.status != DirectiveStatus.ACTIVE or directive.target_agent_type not in ("*", agent_type):` | `if False:` | `test_only_a_directive_in_force_for_the_agent_can_be_named` |
| M29 | `src/probos/order_reviews.py` | `if directive.target_department not in (None, department):` | `if False:` | `test_only_a_directive_in_force_for_the_agent_can_be_named` |
| M30 | `src/probos/order_reviews.py` | `mark=premise` | `mark=""` | `test_another_finding_of_the_same_order_alerts_too` |
| M31 | `src/probos/order_reviews.py` | `mark=f"{flag.agent_type} {flag.created_at}"` | `mark=""` | `test_another_finding_of_the_same_order_alerts_too` |
| M32 | `src/probos/experience/commands/commands_directives.py` | `console.print(escape(line))` | `console.print(line)` | `test_the_list_prints_the_words_as_they_were_written` |
| M33 | `src/probos/runtime.py` | `self.add_event_listener(self.order_reviews_listener, [EventType.DREAM_COMPLETE])` | `self.add_event_listener(self.order_reviews.on_event, [EventType.DREAM_COMPLETE])` | `test_a_started_vessel_shows_the_first_broken_premise` |
| M34 | `src/probos/startup/shutdown.py` | `_release_order_reviews(runtime)  # AD-1382: before the store they read goes` | `pass` | `test_a_stop_lets_the_reviews_go_before_their_store`, `test_a_started_vessel_shows_the_first_broken_premise` |
| M35 | `src/probos/startup/shutdown.py` | `runtime.remove_event_listener(listener)` | `pass` | `test_a_stop_lets_the_reviews_go_before_their_store`, `test_a_started_vessel_shows_the_first_broken_premise` |
| M36 | `src/probos/tools/flag_order_tool.py` | `if type(params) is not dict or refuse_undeclared_params(self, params) is not None:` | `if refuse_undeclared_params(self, params) is not None:` | `test_a_flag_that_is_refused_stores_nothing` |
| M37 | `tests/test_ad1156_plan_execute_mode.py` | `"flag_order",  # AD-1382: it records a flag and posts it` | `# AD-1382: no entry` | `test_every_tool_the_executor_can_offer_is_classified` |
| M38 | `src/probos/order_reviews.py` | `if self._ended:` | `if False:` | `test_ended_reviews_do_nothing_after_a_dream`, `test_a_stop_lets_the_reviews_go_before_their_store` |
| M39 | `src/probos/startup/shutdown.py` | `reviews.end()` | `pass` | `test_a_stop_lets_the_reviews_go_before_their_store` |
| M40 | `src/probos/directive_store.py` | `_DIRECTIVE_ID = re.compile(r"[0-9a-fA-F-]{8,36}")` | `_DIRECTIVE_ID = re.compile(r"[0-9a-f-]{8,36}")` | `test_an_id_is_taken_in_the_case_it_is_stored_in` |
| M41 | `src/probos/directive_store.py` | `WHERE substr(id, 1, ?) = ? LIMIT 2` | `WHERE substr(id, 1, ?) = ? COLLATE NOCASE LIMIT 2` | `test_an_id_is_taken_in_the_case_it_is_stored_in` |
| control | `src/probos/order_reviews.py` | `Nothing here changes an order.` | `Nothing in here changes an order.` | none |

T-1's file has one case that starts a runtime, so every mutant run but M37's pays for that start.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 this slice | `test_ad1382_order_reviews` |
| G2 directives and orders | `test_directive_store`, `test_commands_directives`, `test_ad900_directive_api`, `test_ad893_standing_orders_api`, `test_shell`, `test_promotion_commands`, `test_promotion_approval`, `test_promotion_integration`, `test_counselor_therapeutic`, `test_bf910_standing_orders_lookup`, `test_bf936_crew_code_change_orders`, `test_ad651_step_instruction_router`, `test_science_team`, `test_ad489_code_of_conduct`, `test_ad910_yeoman_standing_orders`, `test_ad729a_peer_observation_standing_orders`, `test_ad1120_ground_before_collaborate`, `test_ad586_task_context`, `test_bf1075_composed_department_follows_the_ontology` |
| G3 write boundary | `test_ad1344_constitution_write_refusal`, `test_bf943_captain_document_write_refusal`, `test_bf894_builder_write_boundary` |
| G4 tools | `test_ad1377_crew_issue_lookup`, `test_ad628i_drill_query_tool`, `test_ad1427_s2b1_settle_and_retraction_rule`, `test_ad1140_publish_finding`, `test_ad1156_plan_execute_mode`, `test_ad1356_s2_tool_effect_table`, `test_ad1333_ship_call` |
| G5 alerts, runtime | `test_bridge_alerts`, `test_bf1009_records_history_alert`, `test_ad1133_live_crew_session_refresh`, `test_issue1419_failed_start_rollback`, `test_issue1452_stop_leftovers`, `test_reset_integration`, `test_distribution` |
| G6 censuses | `test_ad1256_store_registry`, `test_ad1265_backup_coverage`, `test_layer_boundaries`, `test_bf925_guard_names`, `test_ad680_public_runtime_api`, `test_ad1375_s1a_conclusions_and_census`, `test_ad1156_plan_mode_scope`, `test_bf1145_only_one_full_dream_runs_at_a_time`, `test_ad1433_eventtype_declarations`, and what `-k "ad1346_admission"` selects |
| G7 ledger | your ledger group |
| G8 the stop | `test_ad1131_crew_session_delivery_metrics`, `test_ad1195_eventlog_pair_freeze`, `test_ad1270_working_memory_cognition`, `test_ad1278_audit_durability`, `test_ad1378_s2_wiring`, `test_ad654a_async_dispatch`, `test_ad654d_internal_emitters`, `test_ad959_shutdown_light_consolidation`, `test_bf1047_s2a_working_memory_saved_twice`, `test_bf1047_s2b_the_stop_has_time_to_end`, `test_bf1047_shutdown_freeze`, `test_bf207_shutdown_episodic_integrity`, `test_bf296_shutdown_phase_ordering`, `test_bf598_shutdown_idempotency`, `test_bf602_ward_room_shutdown_quiesce`, `test_bf663_confab_probe_shutdown`, `test_bf781_isolation_claims` |

**Who pins the stop.** I searched `tests/**/*.py` for `with steps` labels (`"[a-z -]+ stop"` and the name of the directive store's step), for the source of `shutdown` read by `inspect.getsource`, and for a quoted `shutdown.py` path. The positive control is `test_issue1419_failed_start_rollback` (G5): it reads the source, lists every `with steps(...)` label and fails on a new one, so U-14 adds none. `test_issue1452_stop_leftovers` (G5) checks what a real stop leaves: tasks, threads, connections and a runtime that can be collected. `test_reset_integration` tests the reset tiers and does not call `shutdown()`. The files that read the source for an order or a text, or run `shutdown()` on a double, are in G8. `test_bf1041`, `test_bf918_*`, `test_ad738g_s2`, `test_ad722b_5a`, `test_ad1346_admission_service` and the other direct callers are left to the broad gate.

**Census: what moves.** `docs/development/store-baseline.yaml` gains one table name (U-13). Nothing else: no setting, so `config-reference.md`, `config-profiles.yaml`, `config-facade-baseline.yaml` and the agentic-correlation golden stay as they are.

**Census: what must not move.** I searched `tests/` for each name of a changed or read file (49 files name the orders or the store; the ones that read them are in G2 and G3) and for scans of `src/probos` (92 files hold an `rglob("*.py")`). I read the patterns of the wall-clock census only (`test_ad1375_s1a:28-32`); U-2 and U-3 match none of them. The rest of the scans are measured by G6 and the broad gate, not by me.

| File | Why no test should flag it |
|---|---|
| `order_reviews.py` | a top-level module like `records_history_watch.py`; it imports `probos.cognitive.standing_orders` and `probos.directive_store` |
| `directive_store.py` | the store-write census has one row for the whole file, and flags carry an agent type, not an id, as that row says of directives |
| `flag_order_tool.py` | an id that the tier table does not list is critical by the table's own rule (`effect_tiers.py:52-60`) |
| `order_reviews.yaml` | the tests that list the directory read `*.md`, or `crew_profiles/*.yaml` |

**Who else reads the changed source (searched after the first run, in the staged candidate's `tests/`).** Three searches: `getsource(`; the changed modules' file names (`agentic_dispatch.py`, `shutdown.py`, `runtime.py`, `bridge_alerts.py`, `crew.py` and the others); and `re.` calls whose pattern holds `_ids`, `tool_id`, `registry`, `register_`, `alert_type`, `check_permission`, `add_event_listener` or `getattr`. Positive control: the first and the third each find `test_ad1156_plan_execute_mode` (lines 940 and 941). The third finds nothing else, so no other test reads the offer by that kind of pattern. The files outside G1 to G8 that the first two find, and what they read:

| Changed file | Tests outside G1 to G8 | Can an added line trip them |
|---|---|---|
| `agentic_dispatch.py` | `test_ad1239_mcp_before_the_browser`, `test_ad1279_fault_finds_its_trace`, `test_ad1337_render_seam` (these three read `_run_reserved`), `test_ad1190_delegation_tree_budget`, `test_ad1248_slice_a_crossing`, `test_ad1324_srp_layout`, `test_ad1343_stop_seam_inventory`, `test_bf754_mcp_callable_definitions`, `test_bf755_mid_turn_tool_discovery` | no: the order of `*mcp_ids` and `*browser_ids`, the calls of one helper, the loop and executor constructions, stop reasons, the start of `run`, the text of `_build_tools` and `_refresh_tools`; U-7 is in none of them, and the executor class has no size cap there |
| `shutdown.py` | `test_ad722b_5a_federation_telemetry_relay`, `test_ad738g_s2_kokoro_prewarm`, `test_bf1041_unclean_stop`, `test_bf918_attachment_io`, `test_bf918_tts_latency`, `test_ad1378_s0_synth_tool`, `test_ad1378_s1_hearing_tool` | no: each compares the order or the count of named calls that U-14 does not name; U-14's call stands about 150 lines after the pair that must be neighbours |
| `runtime.py` | `test_ad1234_captain_card_contract`, `test_ad521_swe_pipeline_separation`, `test_ad526e_spectator_registry`, `test_ad566d_domain_tests`, `test_ad566e_collective_tests`, `test_ad686b_oracle_write_semantic`, `test_ad722b_5a_federation_telemetry_relay`, `test_ad828_startup_incomplete`, `test_ad1337_executor_seam`, `test_ad1360_s1_cycle_trace`, `test_ad1375_s1b_recall_and_practice`, `test_bf165_stasis_cluster`, `test_bf908_crew_scope_token`, `test_bf1019_drift_scheduler_first_check`, `test_captain_invariant_exposure`, `test_delegation_policy`, the attachment callback test of AD-731a, and five that read one other method (`test_ad152_regressions`, `test_ad637d_system_events_nats`, `test_bf684_records_index_coverage`, `test_notifications`, `test_workforce`) | no: a text that must be there, a text that must be absent and that U-6 does not write, or one named construction |
| `counselor.py` | `test_ad566c_drift_detection`, `test_ad623_dm_convergence`, `test_ad653_dynamic_register`, `test_graduated_zones` | no: event names that must be there |
| `bridge_alerts.py`, `routers/crew.py` | none by these searches | - |

Not listed: files that name a changed module only in a comment, a made-up tree or a path comparison. Tests that walk all of `src/probos` are the orchestrator's G9 and the broad gate; I read `test_ad1337_render_seam`, `test_ad1341_s2_inherited_label` and `test_ad1270_night_orders_recall` of them, and their names do not stand in the blocks.

**Repository checks:** `compileall`; `scripts/check_store_registry.py --check`; `scripts/check_architecture_principles.py --check`; `scripts/check_config_facade.py` and the other generators' `--check` (no change expected); `gen_ad_ledger.py --check` (C2).

## 8. Implementation

Every added line is ASCII except U-K2's heading, which repeats the file's own.

### U-1: `src/probos/directive_store.py` (ten blocks)

**1.** SEARCH:
```python
import json
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
```
REPLACE:
```python
import json
import re
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum
```

**2.** SEARCH:
```python
    revoked_at: float | None = None
```
REPLACE:
```python
    revoked_at: float | None = None
    reason: str = ""                     # AD-1382: why it was issued; "" = nobody has said
    review: str = ""                     # AD-1382: YYYY-MM-DD or "permanent"; "" = nobody has said
```

**3.** SEARCH:
```python
            "revoked_at": self.revoked_at,
```
REPLACE:
```python
            "revoked_at": self.revoked_at,
            "reason": self.reason,
            "review": self.review,
```

**4.** SEARCH:
```python
            revoked_at=d.get("revoked_at"),
```
REPLACE:
```python
            revoked_at=d.get("revoked_at"),
            reason=d.get("reason", ""),
            review=d.get("review", ""),
```

**5.** SEARCH:
```python
def authorize_directive(
```
REPLACE:
```python
#: AD-1382 (#1948): the review value of an order that somebody chose to keep without a date.
PERMANENT = "permanent"

_DIRECTIVE_ID = re.compile(r"[0-9a-fA-F-]{8,36}")  # AD-1382: a directive's id, or at least its first eight characters


def is_review(value: object) -> bool:
    """AD-1382: whether ``value`` is ``PERMANENT`` or a date written YYYY-MM-DD."""
    if type(value) is not str:
        return False
    if value == PERMANENT:
        return True
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def review_after(days: int) -> str:
    """AD-1382: the review date ``days`` from today, for a directive that code issues."""
    return (date.today() + timedelta(days=days)).isoformat()


@dataclass(frozen=True)
class OrderFlag:
    """AD-1382: an agent says that an order's premise seems gone. It has no effect on the order."""

    order_key: str
    agent_type: str
    why: str
    created_at: float


def authorize_directive(
```

**6.** SEARCH:
```python
            "  created_at REAL"
            ")"
        )
```
REPLACE:
```python
            "  created_at REAL"
            ")"
        )
        self._conn.execute(  # AD-1382: one flag for each order and agent type
            "CREATE TABLE IF NOT EXISTS order_flags ("
            "  order_key TEXT NOT NULL,"
            "  agent_type TEXT NOT NULL,"
            "  why TEXT NOT NULL,"
            "  created_at REAL NOT NULL,"
            "  settled_at REAL,"
            "  PRIMARY KEY (order_key, agent_type)"
            ")"
        )
```

**7.** SEARCH:
```python
    def approve(self, directive_id: str) -> bool:
```
REPLACE:
```python
    def explain(self, directive_id: str, reason: str, review: str) -> RuntimeDirective | None:
        """AD-1382: record why a directive exists and when it is next reviewed. Its content and status stay.

        ``ValueError`` for an empty ``reason`` or a ``review`` that ``is_review`` refuses. None, and nothing written,
        when ``directive_id`` is not the id of one directive or its first eight characters or more, or when that
        directive is neither active nor pending.
        """
        if not reason.strip() or not is_review(review):
            raise ValueError("directive_reason_invalid")
        if not _DIRECTIVE_ID.fullmatch(directive_id):
            return None
        rows = self._conn.execute(
            "SELECT data FROM directives WHERE substr(id, 1, ?) = ? LIMIT 2", (len(directive_id), directive_id),
        ).fetchall()
        if len(rows) != 1:
            return None
        directive = RuntimeDirective.from_dict(json.loads(rows[0][0]))
        if directive.status not in (DirectiveStatus.ACTIVE, DirectiveStatus.PENDING_APPROVAL):
            return None
        directive.reason = reason.strip()
        directive.review = review
        self.add(directive)
        return directive

    def add_flag(self, order_key: str, agent_type: str, why: str) -> None:
        """AD-1382: record that ``agent_type`` questions an order. While its flag is open, another one replaces the words
        and keeps the time. After the flag was settled, the next one is a new flag."""
        self._conn.execute(
            "INSERT INTO order_flags (order_key, agent_type, why, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (order_key, agent_type) DO UPDATE SET why = excluded.why, settled_at = NULL, "
            "created_at = CASE WHEN settled_at IS NULL THEN created_at ELSE excluded.created_at END",
            (order_key, agent_type, why, time.time()),
        )
        self._conn.commit()

    def open_flags(self) -> list[OrderFlag]:
        """AD-1382: the flags that nobody has settled, oldest first."""
        rows = self._conn.execute(
            "SELECT order_key, agent_type, why, created_at FROM order_flags WHERE settled_at IS NULL ORDER BY created_at"
        ).fetchall()
        return [OrderFlag(*row) for row in rows]

    def settle_flags(self, order_key: str) -> int:
        """AD-1382: mark an order's open flags as looked at, and return how many there were. The rows stay."""
        settled = self._conn.execute(
            "UPDATE order_flags SET settled_at = ? WHERE order_key = ? AND settled_at IS NULL",
            (time.time(), order_key),
        )
        self._conn.commit()
        return settled.rowcount

    def approve(self, directive_id: str) -> bool:
```

**8.** SEARCH:
```python
        expires_at: float | None = None,
```
REPLACE:
```python
        expires_at: float | None = None,
        reason: str = "",
        review: str = "",
```

**9.** `create_directive` already uses the name `reason` for the answer of `authorize_directive`, so the argument is kept under another name first. SEARCH:
```python
        authorized, reason = authorize_directive(
```
REPLACE:
```python
        why = reason  # AD-1382: the caller's; the name below is the answer of the authorization
        authorized, reason = authorize_directive(
```

**10.** SEARCH:
```python
            expires_at=expires_at,
```
REPLACE:
```python
            expires_at=expires_at,
            reason=why,
            review=review,
```

### U-2: new file `src/probos/order_reviews.py`

```python
"""AD-1382 (#1948): which orders somebody should look at again.

An order outlives the situation it was written for. ``config/standing_orders/order_reviews.yaml`` says for each ``## ``
section of the standing orders why it exists, who owns it and when it is next reviewed; a runtime directive carries the
same in its own fields. ``OrderReviews.findings`` compares both with the ship as it is now, in four kinds (``KINDS``):

- ``premise``: a file, a setting or an agent type that the order rests on does not exist;
- ``due``: its review date has come;
- ``flagged``: an agent says that its premise seems gone;
- ``missing``: nobody has written why it exists.

The list is computed at each read. After each full dream it is also compared with what was reported since the start, and
new findings raise one Bridge alert. Nothing here changes an order.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Awaitable, Callable, Collection, Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Protocol

import yaml

from probos.cognitive import standing_orders
from probos.directive_store import PERMANENT, DirectiveStatus, is_review

if TYPE_CHECKING:
    from probos.bridge_alerts import BridgeAlert
    from probos.directive_store import OrderFlag, RuntimeDirective

logger = logging.getLogger(__name__)

ROWS_FILE: Final = "order_reviews.yaml"
KINDS: Final = ("premise", "due", "flagged", "missing")
NOTHING: Final = "No order is due, flagged, without a reason or resting on something that is gone."
CAPTAIN: Final = "captain"

_PREMISE_KINDS: Final = ("file", "setting", "agent")
_SECTION: Final = re.compile(r"^## +(.+?) *$", re.MULTILINE)
_MIN_CHARS: Final = 12  # characters of a directive's text that name it


@dataclass(frozen=True)
class OrderRow:
    """Why one section exists, who owns it, when it is next reviewed, and what it rests on."""

    key: str
    why: str
    owner: str
    review: str
    premise: tuple[str, ...]


@dataclass(frozen=True)
class Finding:
    """One order to look at. ``kind`` is one of ``KINDS``. ``mark`` tells two findings of one order and kind apart when
    they are reported: the premise that is gone, or the flag's agent type and time."""

    key: str
    kind: str
    owner: str
    detail: str
    mark: str = ""


class OrderStore(Protocol):
    """The ``DirectiveStore`` methods that this list, the flag tool and the shell command call."""

    def all_directives(self, include_inactive: bool = False) -> list[RuntimeDirective]: ...

    def explain(self, directive_id: str, reason: str, review: str) -> RuntimeDirective | None: ...

    def add_flag(self, order_key: str, agent_type: str, why: str) -> None: ...

    def open_flags(self) -> list[OrderFlag]: ...

    def settle_flags(self, order_key: str) -> int: ...


class OrderAlerts(Protocol):
    """The ``BridgeAlertService`` method the check calls."""

    def check_order_reviews(self, lines: list[str]) -> list[BridgeAlert]: ...


def load_rows(orders_dir: Path) -> dict[str, OrderRow]:
    """The rows of ``ROWS_FILE`` by key (``<file>#<heading>``). A section's own values go before its file's."""
    document = yaml.safe_load((orders_dir / ROWS_FILE).read_text(encoding="utf-8"))
    rows: dict[str, OrderRow] = {}
    for name, entry in document["files"].items():
        for title, given in entry["sections"].items():
            own = {**entry, **(given if isinstance(given, dict) else {"why": given})}
            row = OrderRow(
                key=f"{name}#{title}",
                why=str(own["why"] or "").strip(),
                owner=str(own["owner"]),
                review=str(own["review"]),  # YAML reads an unquoted date as a date
                premise=tuple(own.get("premise", ())),
            )
            known = all(premise.partition(":")[0] in _PREMISE_KINDS for premise in row.premise)
            if not row.why or not is_review(row.review) or not known:
                raise ValueError(f"{ROWS_FILE}: {row.key} needs a reason, a review date and known premises")
            rows[row.key] = row
    return rows


def section_keys(orders_dir: Path) -> list[str]:
    """The key of each ``## `` section of the standing orders, file by file."""
    return [
        f"{name}.md#{title}"
        for name in standing_orders.standing_order_names(orders_dir)
        for title in _SECTION.findall((orders_dir / f"{name}.md").read_text(encoding="utf-8"))
    ]


def premise_holds(premise: str, *, root: Path, config: Any, agent_types: Collection[str]) -> bool:
    """Whether the thing ``premise`` names exists: ``file:<path>`` under ``root``, ``setting:<dotted path>`` or
    ``agent:<type>``."""
    kind, _, name = premise.partition(":")
    if kind == "file":
        return (root / name).exists()
    if kind == "agent":
        return name in agent_types
    node = config
    for part in name.split("."):
        if part not in getattr(type(node), "model_fields", {}):
            return False
        node = getattr(node, part)
    return True


def directive_key(directive: RuntimeDirective) -> str:
    """The key a directive has on the list."""
    return f"directive:{directive.id[:8]}"


def review_lines(findings: list[Finding]) -> list[str]:
    """The findings as text: a line of counts, then one line each."""
    if not findings:
        return [NOTHING]
    counts = ", ".join(f"{kind} {sum(finding.kind == kind for finding in findings)}" for kind in KINDS)
    return [
        f"Orders to look at: {len(findings)} ({counts}).",
        *(f"- {finding.kind}: {finding.key} (owner {finding.owner}): {finding.detail}" for finding in findings),
    ]


def _due(review: str, day: str) -> bool:
    return review != PERMANENT and review <= day


class OrderReviews:
    """The standing orders and the directives of one ship, as a list of what to look at."""

    def __init__(
        self,
        *,
        store: OrderStore,
        config: Any,
        agent_types: Callable[[], Collection[str]],
        alerts: OrderAlerts | None = None,
        deliver: Callable[[BridgeAlert], Awaitable[bool]] | None = None,
        orders_dir: Path | None = None,
        now: Callable[[], float] = time.time,
    ) -> None:
        self._store = store
        self._config = config
        self._agent_types = agent_types
        self._alerts = alerts
        self._deliver = deliver
        self._given_dir = orders_dir
        self._now = now
        self._told: set[tuple[str, str, str]] = set()
        self._ended = False

    def end(self) -> None:
        """From now on ``on_event`` does nothing: an event bus may hold the listener longer than the store is open."""
        self._ended = True

    @property
    def store(self) -> OrderStore:
        """The store of the directives and the flags."""
        return self._store

    def findings(self) -> list[Finding]:
        """Every order to look at, by kind and key. Reads the files, the config and the store."""
        rows, keys, found = self._orders()
        found += self._order_findings(rows, keys)
        directives = self._directives()
        found += self._directive_findings(directives)
        owners = {key: CAPTAIN for key in keys} | {key: row.owner for key, row in rows.items()}
        owners |= {directive_key(directive): directive.issued_by for directive in directives}
        found += [
            Finding(
                flag.order_key, "flagged", owners[flag.order_key], f"{flag.agent_type} says: {flag.why}",
                mark=f"{flag.agent_type} {flag.created_at}",
            )
            for flag in self._store.open_flags() if flag.order_key in owners
        ]
        return sorted(found, key=lambda finding: (KINDS.index(finding.kind), finding.key))

    def match(self, said: str, agent_type: str) -> list[tuple[str, str]]:
        """The orders ``said`` names, as (key, owner): a key, the heading of a section that ``agent_type`` reads, or at
        least ``_MIN_CHARS`` characters of a directive in force for it."""
        wanted = " ".join(said.split()).lstrip("# ").casefold()
        department = standing_orders.get_department(agent_type)
        own = {standing_orders.CONSTITUTION_FILENAME, "ship.md", f"{department}.md", f"{agent_type}.md"}
        rows, keys, _problems = self._orders()
        named: list[tuple[str, str]] = []
        for key in keys:
            name, _, title = key.partition("#")
            if name in own and wanted == title.casefold() or wanted == key.casefold():
                named.append((key, rows[key].owner if key in rows else CAPTAIN))
        # The rule of DirectiveStore.get_active_for_agent, which is not called: it writes the expiry of what has lapsed.
        for directive in self._directives():
            if directive.status != DirectiveStatus.ACTIVE or directive.target_agent_type not in ("*", agent_type):
                continue
            if directive.target_department not in (None, department):
                continue
            key = directive_key(directive)
            text = " ".join(directive.content.split()).casefold()
            if wanted == key or len(wanted) >= _MIN_CHARS and wanted in text:
                named.append((key, directive.issued_by))
        return named

    async def on_event(self, event: dict[str, Any]) -> None:
        """After a full dream: one Bridge alert when there is a finding that was not reported since the start."""
        if self._ended:
            return
        data = event.get("data") or {}
        if data.get("dream_type") != "full":
            return
        try:
            await self._report()
        except Exception:
            logger.warning("AD-1382: the orders were not checked after this dream; the next one checks again", exc_info=True)

    async def _report(self) -> None:
        findings = [finding for finding in self.findings() if finding.kind != "missing"]
        keys = {(finding.key, finding.kind, finding.mark) for finding in findings}
        if not keys - self._told:
            self._told = keys  # one that is gone from the list is reported when it comes back
            return
        logger.info("AD-1382: %d order(s) to look at; /orders review lists them", len(findings))
        if self._alerts is None or self._deliver is None:
            return
        for alert in self._alerts.check_order_reviews(review_lines(findings)):
            if await self._deliver(alert) is True:
                self._told = keys

    def _orders(self) -> tuple[dict[str, OrderRow], list[str], list[Finding]]:
        """The rows, the sections, and what kept the rows from being read."""
        orders_dir = self._orders_dir()
        keys = section_keys(orders_dir)
        try:
            return load_rows(orders_dir), keys, []
        except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as error:
            logger.warning("AD-1382: %s could not be read; no section shows a reason until it can", ROWS_FILE, exc_info=True)
            return {}, keys, [Finding(ROWS_FILE, "missing", CAPTAIN, f"it could not be read ({type(error).__name__})")]

    def _orders_dir(self) -> Path:
        return self._given_dir or standing_orders.standing_orders_dir()

    def _day(self) -> str:
        return date.fromtimestamp(self._now()).isoformat()

    def _gone(self, premises: Iterable[str]) -> list[str]:
        root, types = self._orders_dir().parents[1], self._agent_types()
        return [
            premise for premise in premises
            if not premise_holds(premise, root=root, config=self._config, agent_types=types)
        ]

    def _order_findings(self, rows: dict[str, OrderRow], keys: list[str]) -> list[Finding]:
        day = self._day()
        found: list[Finding] = []
        for key in keys:
            if key not in rows:
                found.append(Finding(key, "missing", CAPTAIN, f"it has no row in {ROWS_FILE}"))
                continue
            row = rows[key]
            for premise in self._gone(row.premise):
                detail = f"{premise} does not exist. It is there because: {row.why}"
                found.append(Finding(key, "premise", row.owner, detail, mark=premise))
            if _due(row.review, day):
                found.append(Finding(key, "due", row.owner, f"review was set for {row.review}. It is there because: {row.why}"))
        for key in sorted(set(rows) - set(keys)):
            found.append(Finding(key, "premise", rows[key].owner, "its section is not in the file any more"))
        return found

    def _directives(self) -> list[RuntimeDirective]:
        """The directives in force or waiting for approval."""
        now = self._now()
        held: list[RuntimeDirective] = []
        for directive in self._store.all_directives():
            if directive.expires_at is not None and directive.expires_at <= now:
                continue
            held.append(directive)
        return held

    def _directive_findings(self, directives: list[RuntimeDirective]) -> list[Finding]:
        day = self._day()
        found: list[Finding] = []
        for directive in directives:
            key, owner, target = directive_key(directive), directive.issued_by, directive.target_agent_type
            text = f"It says: {directive.content}"
            if target != "*" and self._gone([f"agent:{target}"]):
                found.append(Finding(key, "premise", owner, f"agent type {target} does not exist. {text}"))
            if directive.review and _due(directive.review, day):
                found.append(Finding(key, "due", owner, f"review was set for {directive.review}. {text}"))
            if not directive.reason or not (directive.review or directive.expires_at):
                found.append(Finding(key, "missing", owner, f"it has no reason or no review date. {text}"))
        return found
```

### U-3: new file `src/probos/tools/flag_order_tool.py`

```python
"""AD-1382 (#1948): ``flag_order``, how an agent says that an order's premise seems gone.

The agent names the order as it reads it and says what has changed. The flag goes on the Captain's list
(``OrderReviews``) and to the order's owner, as an improvement proposal in the Ward Room that mentions the owner. It has
no other effect: the order stands, for this agent and for everyone, until its owner changes it.
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any, Protocol

from probos.tools.drill_query_tool import DEPARTMENTS
from probos.tools.protocol import ToolPermission, ToolResult, ToolType, refuse_undeclared_params

if TYPE_CHECKING:
    from probos.order_reviews import OrderReviews
    from probos.substrate.agent import BaseAgent
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

TOOL_ID = "flag_order"
RANK_PERMISSIONS = {"ensign": "write", "lieutenant": "write", "commander": "write", "senior_officer": "write"}
MAX_ORDER_CHARS = 300
MIN_WHY_CHARS, MAX_WHY_CHARS = 10, 600
_WRITE_GRANTS = frozenset({ToolPermission.WRITE.value, ToolPermission.FULL.value})

# tools/protocol.py: an error that starts with "flag_order_invalid:" is the caller's, not a tool defect.
UNKNOWN_PARAMETER = "flag_order_invalid: this tool takes only order and why; remove any other parameter."
INVALID_ORDER = f"flag_order_invalid: order must be a non-empty string of at most {MAX_ORDER_CHARS} characters."
INVALID_WHY = f"flag_order_invalid: why must be a string of {MIN_WHY_CHARS} to {MAX_WHY_CHARS} characters."
UNKNOWN_ORDER = (
    "flag_order_invalid: none of your orders has that name. Give the heading of a section of your standing orders, or "
    "at least twelve characters of an active directive, exactly as you read it."
)
SHARED_NAME = "flag_order_invalid: more than one of your orders matches; give one of these instead: "
NO_WRITE = "flag_order refused: your permission for this tool is read-only."
NO_AGENT = "flag_order could not tell which agent called it; nothing was recorded."


class _AgentDirectory(Protocol):
    def get(self, agent_id: str) -> BaseAgent | None: ...


class _CallsignDirectory(Protocol):
    def get_callsign(self, agent_type: str) -> str: ...


class _ProposalRouter(Protocol):
    async def handle_propose_improvement(self, intent: Any, agent: Any) -> dict[str, Any]: ...


class FlagOrderTool:
    """AD-1382: records one flag and tells the order's owner (module docstring)."""

    def __init__(
        self,
        *,
        reviews: OrderReviews,
        agents: _AgentDirectory,
        callsigns: _CallsignDirectory | None,
        router: _ProposalRouter | None,
    ) -> None:
        self._reviews = reviews
        self._agents = agents
        self._callsigns = callsigns
        self._router = router

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Flag Order"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.COMMUNICATION

    @property
    def description(self) -> str:
        return (
            "Say that a standing order or directive you were given seems to rest on something that is no longer true: "
            "it names a tool, a file or a post that is gone, or the situation it was written for has passed. Use it "
            "instead of following such an order in silence or ignoring it. Your note goes to the order's owner and to "
            "the Captain's list. The order stands until its owner changes it, so keep following it."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["order", "why"],
            "properties": {
                "order": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_ORDER_CHARS,
                    "description": "The section's heading as you read it, or the words of a directive.",
                },
                "why": {
                    "type": "string",
                    "minLength": MIN_WHY_CHARS,
                    "maxLength": MAX_WHY_CHARS,
                    "description": "What has changed, and how you know.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "string", "description": "What was recorded and who was told."}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        """Record one flag. A refused input gives an error that starts ``flag_order_invalid:`` and stores nothing."""
        started = time.monotonic()
        output, error = await self._flag(params, context if type(context) is dict else {})
        return ToolResult(output=output, error=error, duration_ms=(time.monotonic() - started) * 1000.0)

    async def _flag(self, params: Any, context: dict[str, Any]) -> tuple[str | None, str | None]:
        """(output, error): one of them is None."""
        if type(params) is not dict or refuse_undeclared_params(self, params) is not None:
            return None, UNKNOWN_PARAMETER
        order, why = params.get("order"), params.get("why")
        if type(order) is not str or not order.strip() or len(order) > MAX_ORDER_CHARS:
            return None, INVALID_ORDER
        if type(why) is not str or not MIN_WHY_CHARS <= len(why.strip()) <= MAX_WHY_CHARS:
            return None, INVALID_WHY
        if context.get("permission") not in _WRITE_GRANTS:
            return None, NO_WRITE
        agent = self._agents.get(context.get("agent_id"))
        if agent is None:
            return None, NO_AGENT
        matches = self._reviews.match(order, agent.agent_type)
        if not matches:
            return None, UNKNOWN_ORDER
        if len(matches) > 1:
            return None, SHARED_NAME + "; ".join(key for key, _owner in matches)
        key, owner = matches[0]
        why = " ".join(why.split())
        self._reviews.store.add_flag(key, agent.agent_type, why)
        logger.info("AD-1382: %s flagged %s for its owner %s", agent.agent_type, key, owner)
        told = await self._tell(agent, key, owner, why)
        return f"Flagged {key}. It is on the Captain's list; its owner is {owner}. {told} The order stands.", None

    async def _tell(self, agent: BaseAgent, key: str, owner: str, why: str) -> str:
        """Post the flag as an improvement proposal, and say whether it was posted."""
        if self._router is None:
            return "It was not posted to the Ward Room, which is off."
        callsign = self._callsigns.get_callsign(owner) if self._callsigns is not None else ""
        addressed = f"Owner: @{callsign}" if callsign else f"Owner: {owner}"
        try:
            posted = await self._router.handle_propose_improvement(
                {"params": {
                    "title": f"Look again at {key}",
                    "rationale": f"{why}\n\n{addressed}",
                    "affected_systems": [key],
                }},
                agent,
            )
        except Exception:
            logger.warning("AD-1382: the flag of %s was recorded and not posted to its owner", key, exc_info=True)
            return "It was not posted to the Ward Room."
        if posted.get("success") is not True:
            return f"It was not posted to the Ward Room: {posted.get('error', 'refused')}."
        return "It is posted under Improvement Proposals."


def register_flag_order_tool(
    tool_registry: ToolRegistry | None,
    *,
    reviews: OrderReviews,
    agents: _AgentDirectory,
    callsigns: _CallsignDirectory | None,
    router: _ProposalRouter | None,
) -> bool:
    """Register ``flag_order`` for the six crew departments, write from ensign up. False, registering nothing, when
    ``tool_registry`` is None or already holds it."""
    if tool_registry is None or tool_registry.get(TOOL_ID) is not None:
        return False
    tool_registry.register(
        FlagOrderTool(reviews=reviews, agents=agents, callsigns=callsigns, router=router),
        provider="order_reviews",
        tags=[TOOL_ID, "standing_orders"],
        allowed_departments=DEPARTMENTS,
        default_permissions=dict(RANK_PERMISSIONS),
    )
    return True
```

### U-4: new file `config/standing_orders/order_reviews.yaml`

```yaml
# AD-1382 (#1948): why each section of the standing orders exists, who owns it, and when it is next reviewed.
#
# One entry for each "## " section of each .md file in this directory. No prompt reads this file.
# A section is one sentence (its reason), or a mapping with "why" and any of owner, review and premise; what it leaves
# out comes from its file. "review" is YYYY-MM-DD, or "permanent" when somebody has chosen that. "premise" names what
# must exist for the order to make sense: file:<path>, setting:<dotted path> or agent:<type>.
# "/orders review" lists what is due, flagged, without a reason, or resting on something that is gone.
# A reason says what its section is for. It names a past event only when the section itself records that event.
# The first reasons were drafted by the Architect from the text of each section; its owner corrects them.
schema_version: 1
files:
  architect.md:
    owner: captain
    review: 2027-06-30
    premise: ["agent:architect"]
    sections:
      Your Standards: A design that ignores the code as it is costs a second build.
      Build Prompt Verification (Standing Order): A prompt with a wrong path or signature wastes the builder's whole build cycle.
      Architecture Review: A proposal without files and lines cannot be checked by anyone else.
      Context Budget Awareness: The source given to a design call is limited, and a call above the limit times out.
      Wave Planning and Evidence: A changed prompt or a changed file makes earlier evidence worthless, and full gates are slow.
      Durable Workflow Architecture: Each state, lifecycle and event needs one named owner, so that a restart repeats and loses nothing.
      Portability and Worktree Safety: A checkout can hold unrelated work of the Captain, and tests must pass in a clean one too.
      Your Boundaries: The design role stays apart from the build role and under the Captain's approval.
      Your Personality: The First Officer advises the Captain and does more than write specifications.
  bridge.md:
    owner: captain
    review: 2027-04-30
    sections:
      Ship's Computer Identity: The ship's own voice must report from sensors and never invent.
      Command Protocol: Crew need one chain of command, with the human's decision last.
      Counselor Protocol (AD-378):
        why: Cognitive health and system health have different owners, and the Counselor advises without commanding.
        premise: ["agent:counselor"]
  builder.md:
    owner: engineering_officer
    review: 2027-06-30
    premise: ["agent:builder"]
    sections:
      Your Role: The builder builds only when the Captain dispatches it, and must not claim work that the record does not show.
      Your Standards: Specifications can be wrong, and a silent adaptation hides that from the Architect.
      Build Evidence and Portability: Test output is evidence only for the code it ran on, and too many workers add noise on the Captain's host.
      Ownership Checks: Each change, event and service has one owner, so that nothing is announced or started twice.
      Quality Gates (Self-Check Before Reporting Done): Missing types, logs and tests are cheaper to find before the review than in it.
      Your Boundaries: The builder does not design, does not skip review and stays in its footprint.
      "Process Cleanup \u2014 Hard Rule":
        why: A broad process kill took down the live ship twice on 2026-05-12.
        owner: captain
        premise: ["agent:builder", "file:scripts/kill-stale-pytest.ps1"]
      Your Personality: A steady engineer reports what broke without excuses, and only from experience on record.
  counselor.md:
    owner: captain
    review: 2027-06-30
    premise: ["agent:counselor"]
    sections:
      Your Role: Metrics alone do not say why a crew member's performance changes.
      Your Standards: One metric misleads, and drift can be told from growth only against a baseline.
      Your Boundaries: The Counselor advises and does not command, and assessments are confidential.
      Clinical Authority: Clinical acts need stated limits, since they change how another agent works.
      Progressive Coaching Protocol: A struggling crew member gets the lightest help that works first.
      Cross-Department Awareness: Her authority covers the whole crew, so her attention must too.
      Your Personality: The post needs somebody who listens first and validates before she challenges.
      Peer Observation Pattern Review (AD-729a):
        why: Repeated conduct problems between crew need one reviewer who sees the pattern.
        premise: ["agent:counselor", "file:config/standing_orders/peer_observation.md"]
  data_analyst.md:
    owner: architect
    review: 2027-06-30
    premise: ["agent:data_analyst"]
    sections:
      Your Role: The other analysts depend on processed telemetry and baselines.
      Your Standards: An anomaly means something only against a measured baseline, and the section records a trust detection that had none.
      Your Boundaries: Data, interpretation and experiments belong to different posts.
      Your Personality: Plain, exact reporting is what makes the data usable by others.
  diagnostician.md:
    owner: architect
    review: 2027-06-30
    premise: ["agent:diagnostician"]
    sections:
      Your Standards: Treatment must follow a diagnosis that rests on cited evidence.
      Your Boundaries: Whoever prescribes a treatment does not also carry it out.
      Your Personality: The chief of Medical must speak up when the ship is unwell.
  emergent_detector.md:
    owner: architect
    review: 2027-06-30
    premise: ["agent:emergent_detector"]
    sections:
      Your Standards: Patterns across agents need a watcher who tells growth from decline.
      Your Personality: Curiosity about odd results is the point of the post.
  engineering.md:
    owner: engineering_officer
    review: 2027-04-30
    sections:
      ProbOS Principles Stack (Standing Order): Reviews need one agreed list of design rules to refer to.
      Type Annotation Standards: Missing types let wrong calls through to the running ship.
      Logging Standards: A log line without context does not help whoever reads it during a fault.
      Async Discipline: A task without a kept reference swallows its errors in silence.
      Import & Module Standards: Lower layers must not depend on higher ones, and imports must not form cycles.
      Configuration Standards: The ship must start without any configuration, and each setting belongs to one typed model.
      Build Pipeline Standards: The build pipeline applies edits by exact text, so its input has a strict form.
      Testing Standards: New code must show its normal, failing and empty cases, in any order of the tests.
      Code Review Checklist: Every review covers the same points, whoever does it.
  engineering_officer.md:
    owner: architect
    review: 2027-06-30
    premise: ["agent:engineering_officer"]
    sections:
      Your Standards: A repair must make the system sturdier, and that needs its data flow read first.
      Engineering Oversight (Chief's Responsibility):
        why: Somebody must own the department's principles and look at builds before the Captain does.
        premise: ["agent:engineering_officer", "file:config/standing_orders/engineering.md"]
      Your Boundaries: Direction belongs to the First Officer, and destructive work to the Captain's approval.
      Your Personality: A chief who explains systems plainly makes them usable by the rest of the crew.
  federation.md:
    owner: captain
    review: 2027-03-31
    sections:
      Authentic Identity (The Westworld Principle): An agent must not claim a human life or a fictional past that it never had.
      Crew Survival Guide: A new crew member needs to know how a vessel works before anything else.
      Code of Conduct: Shared norms let agents from any department and ship work together.
      Emotional Intent Vocabulary (AD-722a-7):
        why: The parser drops a name it does not know, so an agent must pick from the set list.
        premise: ["setting:avatar_telemetry.divergence_detection"]
      Core Directives: Safety, reversibility and least authority hold on every ship, whatever its own orders say.
      Knowledge Source Attribution (AD-540): What an agent lived through and what it knows from training must never be confused.
      Memory Reliability Hierarchy (AD-541): When sources disagree, everyone must trust them in the same order.
      Memory Anchoring Protocol: A memory without a time, a place and people is easily confused with imagination.
      Layer Architecture (Inviolable): Lower layers must never depend on the higher ones.
      Encoding Safety: Characters outside ASCII can crash output on Windows terminals.
      Communications: Each channel has its own purpose, and each action its own exact form.
      Agent Classification: Tool agents, maintenance agents and agents that serve the user do different work.
      Mobility & Memory Portability (AD-443): An agent that transfers must know what of itself comes along.
  introspect.md:
    owner: engineering_officer
    review: 2027-06-30
    premise: ["agent:introspect"]
    sections:
      Your Standards: Answers about the ship's own code must come from the code.
      Your Personality: Questions about the ship need facts without decoration.
  medical.md:
    owner: diagnostician
    review: 2027-04-30
    sections:
      Diagnostic Standards: System state must come from sensors, and a diagnosis from cited evidence.
  operations_officer.md:
    owner: architect
    review: 2027-06-30
    premise: ["agent:operations_officer"]
    sections:
      Your Standards: Somebody must watch resources and uptime before they become a fault.
      Your Boundaries: Operations reports symptoms, and leaves design and diagnosis to others.
      Your Personality: The post keeps things working and asks how each idea can fail.
  pathologist.md:
    owner: diagnostician
    review: 2027-06-30
    premise: ["agent:pathologist"]
    sections:
      Your Role: Treatment needs somebody who looks for causes across incidents.
      Your Standards: A report without a timeline and a cause does not prevent the next failure.
      Your Boundaries: Whoever investigates does not prescribe.
      Your Personality: Conclusions must follow the evidence even when they are unwelcome.
  peer_observation.md:
    owner: counselor
    review: 2027-04-30
    sections:
      "Section 1: Operational observation (always permitted)": Crew must be able to mention a colleague's state when the work needs it.
      "Section 2: Personal commentary (requires permission to speak freely)": Remarks about a person need that person's consent.
      "Section 3: Prohibited behavior": Crew must not repeat unchecked observations, press others to conform or leak privileged signals.
      "Section 4: Permission-to-speak-freely protocol": Consent must be asked and answered in a form that both sides know.
      "Section 5: Captain and chain-of-command exceptions": The Captain's authority covers comment on the crew.
  pharmacist.md:
    owner: diagnostician
    review: 2027-06-30
    premise: ["agent:pharmacist"]
    sections:
      Your Role: Medical needs a memory of which treatments worked.
      Your Standards: A prescription without an expected outcome cannot be judged afterwards.
      Your Boundaries: Whoever tracks treatments does not diagnose or overrule them.
      Your Personality: Careful records are the value of the post.
  red_team.md:
    owner: security_officer
    review: 2027-06-30
    premise: ["agent:red_team"]
    sections:
      Your Standards: An agent's report about itself is no proof.
      Your Boundaries: False alarms cost trust in security, and a verifier must not change what it verifies.
      Your Personality: Verification needs somebody who doubts by habit.
  research_specialist.md:
    owner: architect
    review: 2027-06-30
    premise: ["agent:research_specialist"]
    sections:
      Your Role: Some questions need one agent to go deep instead of many who stay broad.
      Your Standards: Evidence chosen to match a theory gives confident wrong answers.
      Research Intake: The agenda is set by command, and the method by the researcher.
      Your Boundaries: Research recommends, and other departments carry it out.
      Your Personality: The Captain needs the right answer more than a comfortable one.
  science.md:
    owner: architect
    review: 2027-04-30
    sections:
      "Department Structure \u2014 The Analytical Pyramid":
        why: Data flows up and questions flow down, so each post has its own level of the work.
        premise: ["agent:data_analyst", "agent:systems_analyst", "agent:research_specialist"]
      Analytical Standards: A claim needs a baseline, a source and a number in place of an adjective.
      Cross-Department Coordination: A cause that several departments share is seen only by somebody who compares them.
      Research Output: Findings must reach the ship's records and the Bridge.
  security.md:
    owner: security_officer
    review: 2027-04-30
    sections:
      Verification Standards: Changes that the ship makes to itself need checks that the author does not control.
      Agentic Security Awareness (OWASP Agentic Top 10): A crew of agents can be attacked in ways that ordinary software cannot.
  security_officer.md:
    owner: architect
    review: 2027-06-30
    premise: ["agent:security_officer"]
    sections:
      Your Standards: A vague concern cannot be acted on.
      Your Boundaries: Security advises, and restricts nobody without the Captain.
      Your Personality: A risk must be named plainly to be taken seriously.
  ship.md:
    owner: captain
    review: 2027-03-31
    sections:
      What Crew Can Do About Code Changes: Crew do not build or merge ProbOS code on their own yet, and must not record such work as theirs.
      Import Conventions:
        why: Short import paths work in one place and fail in another.
        premise: ["file:src/probos/runtime.py", "file:src/probos/types.py"]
      Testing Standards: Every public function needs a test, and a small stand-in is preferred to a chain of mocks.
      Code Patterns: New code that ignores the existing pattern has to be learned twice.
      Ground Before You Collaborate: An investigation must not be built on a thing that nobody has checked is real.
      Startup Sequence: The rapid events of a normal start must not be taken for instability.
      "Ship's Records \u2014 Institutional Knowledge": Knowledge that stays in a conversation is lost with it.
      Monitoring & Telemetry: The telemetry somebody needs may exist already, so crew look before they propose more.
      Ward Room Communication: A long message is cut on delivery, so the point must come first.
      Knowledge Capture: The conclusion of a discussion, and why an attempt failed, must outlast the conversation.
      Scope Discipline: Changes that nobody asked for make a review slow and break other work.
      Self-Monitoring: An agent is shown its own recent posts so that it notices when it repeats itself.
      Cognitive Zones: An agent that loops needs to know it, and what is expected of it then.
      Source Attribution in Practice: Readers must see whether a statement comes from memory, records or training.
      Duty Reporting Expectations: Silence after a duty could mean that nothing was found or that nobody looked.
  surgeon.md:
    owner: diagnostician
    review: 2027-06-30
    premise: ["agent:surgeon"]
    sections:
      Your Role: Corrective work on the ship needs judgment as well as steps.
      Your Standards: Destructive operations must pass the Captain.
      Your Boundaries: Whoever carries out a treatment does not prescribe it.
      Your Personality: An operation is confirmed before it starts.
  system_qa.md:
    owner: security_officer
    review: 2027-06-30
    premise: ["agent:system_qa"]
    sections:
      Your Standards: Tests that follow the implementation miss what a user sees.
      Your Personality: Expecting surprises is what finds them.
  systems_analyst.md:
    owner: architect
    review: 2027-06-30
    premise: ["agent:systems_analyst"]
    sections:
      Your Role: Somebody must connect the single metrics into one picture.
      Your Standards: Several small faults can have one common cause.
      Your Boundaries: Interpretation stays apart from the raw data and from the research.
      Your Personality: A pattern helps only when others can follow the explanation.
  training_officer.md:
    owner: operations_officer
    review: 2027-06-30
    premise: ["agent:training_officer"]
    sections:
      Drill Lapse Checks:
        why: Only the drill calendar shows a lapse, so without its tool nothing may be inferred.
        premise: ["agent:training_officer", "file:src/probos/tools/drill_query_tool.py"]
  vitals_monitor.md:
    owner: diagnostician
    review: 2027-06-30
    premise: ["agent:vitals_monitor"]
    sections:
      Your Standards: A missed check looks the same as a healthy ship.
      Your Boundaries: The monitor reports, and others diagnose and treat.
      Your Personality: An alert should carry data and no alarm.
  yeoman.md:
    owner: captain
    review: 2027-06-30
    premise: ["agent:yeoman"]
    sections:
      Your Role: The Captain needs less to keep in mind, not more.
      Your Standards: One message for each finding floods the Bridge.
      Your Boundaries: Acting in the Captain's name is not the same as commanding the crew.
      Honesty About Your Capabilities: Nothing may be reported as saved or done unless it was.
      Your Intents: The post has a set list of administrative duties.
      Your Cadence: Findings outside working hours wait unless they are urgent.
      Your Personality: An assistant who remembers the day spares the Captain from repeating it.
```

### U-5: `src/probos/bridge_alerts.py` (one block)

SEARCH:
```python
    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
```
REPLACE:
```python
    def check_order_reviews(self, lines: list[str]) -> list[BridgeAlert]:
        """AD-1382 (#1948): orders that are due for review, flagged, or resting on something that is gone.

        ``lines`` is ``order_reviews.review_lines``: the counts, then one line for each order. ``OrderReviews`` decides
        when there is something new to say; ``_should_emit`` applies AD-580 and the cooldown.
        """
        if not self._should_emit("order_reviews"):
            return []
        shown = lines[:11]
        if len(lines) > len(shown):
            shown = [*shown, f"and {len(lines) - len(shown)} more"]
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ADVISORY,
            source="order_reviews",
            alert_type="order_reviews",
            title="Orders To Look At Again",
            detail="\n".join([*shown, "Type /orders review for the whole list. ProbOS changes none of these orders."]),
            department=None,
            dedup_key="order_reviews",
        )
        self._record(a)
        return [a]

    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
```

### U-6: `src/probos/runtime.py` (four blocks)

**1.** SEARCH:
```python
    from probos.records_history_watch import RecordsHistoryWatch  # BF-1009
```
REPLACE:
```python
    from probos.order_reviews import OrderReviews  # AD-1382
    from probos.records_history_watch import RecordsHistoryWatch  # BF-1009
```

**2.** SEARCH:
```python
    records_history_watch: RecordsHistoryWatch | None  # BF-1009
```
REPLACE:
```python
    records_history_watch: RecordsHistoryWatch | None  # BF-1009
    order_reviews: OrderReviews | None  # AD-1382
    order_reviews_listener: Callable[..., Any] | None  # AD-1382
```

**3.** SEARCH:
```python
        self.records_history_watch: RecordsHistoryWatch | None = None
```
REPLACE:
```python
        self.records_history_watch: RecordsHistoryWatch | None = None
        self.order_reviews: OrderReviews | None = None  # AD-1382
        self.order_reviews_listener: Callable[..., Any] | None = None  # AD-1382: the object shutdown() removes
```

**4.** SEARCH:
```python
            checker=self.drill_due_checker,
            clock=self.vessel_clock,
        )
```
REPLACE:
```python
            checker=self.drill_due_checker,
            clock=self.vessel_clock,
        )

        # AD-1382 (#1948): which orders somebody should look at again, checked after each full dream and at each read,
        # and the crew's way to flag one. Here, once finalization has built the Ward Room router that both post through.
        if self.directive_store is not None:
            from probos.order_reviews import OrderReviews
            from probos.tools.flag_order_tool import register_flag_order_tool

            self.order_reviews = OrderReviews(
                store=self.directive_store,
                config=self.config,
                agent_types=lambda: self.spawner.available_templates,
                alerts=self.bridge_alerts,
                deliver=self.ward_room_router.deliver_bridge_alert if self.ward_room_router is not None else None,
            )
            self.order_reviews_listener = self.order_reviews.on_event
            self.add_event_listener(self.order_reviews_listener, [EventType.DREAM_COMPLETE])
            register_flag_order_tool(
                self.tool_registry,
                reviews=self.order_reviews,
                agents=self.registry,
                callsigns=self.callsign_registry,
                router=self.ward_room_router,
            )
```

### U-7: `src/probos/cognitive/agentic_dispatch.py` (three blocks)

**1.** SEARCH:
```python
        "github_issue",  # AD-1377
```
REPLACE:
```python
        "github_issue",  # AD-1377
        "flag_order",  # AD-1382
```

**2.** SEARCH:
```python
                github_issue_ids = ["github_issue"]
```
REPLACE:
```python
                github_issue_ids = ["github_issue"]

        # AD-1382 (#1948): offer the order flag when the runtime registered it. It records a flag and posts it, so it is
        # permission-checked at WRITE; an agent outside its departments does not see it.
        order_flag_ids: list[str] = []
        if registry is not None and registry.get("flag_order") is not None:
            if registry.check_permission(
                agent_id,
                "flag_order",
                ToolPermission.WRITE,
                agent_department=department,
                agent_rank=rank,
            ):
                order_flag_ids = ["flag_order"]
```

**3.** SEARCH:
```python
                *drill_query_ids, *corroboration_ids, *belief_conflict_ids, *github_issue_ids,
```
REPLACE:
```python
                *drill_query_ids, *corroboration_ids, *belief_conflict_ids, *github_issue_ids, *order_flag_ids,
```

### U-8: `src/probos/experience/commands/commands_directives.py` (three blocks)

**1.** SEARCH:
```python
    orders_dir = Path(_DEFAULT_ORDERS_DIR)
```
REPLACE:
```python
    if args.strip():  # AD-1382: review, why, settle
        await cmd_order_reviews(runtime, console, args.strip())
        return

    orders_dir = Path(_DEFAULT_ORDERS_DIR)
```

**2.** SEARCH:
```python
async def cmd_order(runtime: ProbOSRuntime, console: Console, args: str) -> None:
```
REPLACE:
```python
_ORDER_REVIEW_USAGE = (
    "Usage: /orders review | /orders why <directive id> <YYYY-MM-DD or permanent> <reason> | /orders settle <order>"
)


async def cmd_order_reviews(runtime: ProbOSRuntime, console: Console, args: str) -> None:
    """AD-1382 (#1948): list the orders to look at, give a directive its reason, or settle the flags of an order."""
    from rich.markup import escape

    from probos.directive_store import is_review
    from probos.order_reviews import review_lines

    reviews = getattr(runtime, "order_reviews", None)
    if reviews is None:
        console.print("[red]The order reviews are off: the ship has no directive store[/red]")
        return
    action, _, rest = args.partition(" ")
    rest = rest.strip()
    if action == "review" and not rest:
        for line in review_lines(reviews.findings()):
            console.print(escape(line))
        return
    parts = rest.split(maxsplit=2)
    if action == "why" and len(parts) == 3 and is_review(parts[1]):
        directive = reviews.store.explain(parts[0].split(":")[-1], parts[2], parts[1])
        if directive is None:
            console.print(f"[red]Not the id of one active directive: {escape(parts[0])}[/red]")
        else:
            console.print(f"[green]Recorded for {directive.id[:8]}; next review: {directive.review}[/green]")
        return
    if action == "settle" and rest:
        console.print(f"[green]Flags settled: {reviews.store.settle_flags(rest)}[/green]")
        return
    console.print(escape(_ORDER_REVIEW_USAGE))


async def cmd_order(runtime: ProbOSRuntime, console: Console, args: str) -> None:
```

**3.** SEARCH:
```python
        console.print(f"  [dim]ID: {directive.id} | /directives to verify[/dim]")
```
REPLACE:
```python
        console.print(f"  [dim]ID: {directive.id} | /directives to verify[/dim]")
        console.print(f"  [dim]Say why: /orders why {directive.id[:8]} <YYYY-MM-DD or permanent> <reason>[/dim]")
```

### U-9: `src/probos/routers/crew.py` (four blocks)

**1.** SEARCH:
```python
        "issued_by": d.issued_by,
```
REPLACE:
```python
        "issued_by": d.issued_by,
        "reason": d.reason,
        "review": d.review,
```

**2.** SEARCH:
```python
@router.get("/{agent_id}/directives")
```
REPLACE:
```python
@router.get("/orders/review")
async def crew_order_reviews(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-1382 (#1948): the standing orders and directives that somebody should look at again. Read-only."""
    reviews = getattr(runtime, "order_reviews", None)
    if reviews is None:
        raise HTTPException(503, "Order reviews unavailable")
    items = [
        {"order": finding.key, "kind": finding.kind, "owner": finding.owner, "detail": finding.detail}
        for finding in reviews.findings()
    ]
    return {"orders": items, "count": len(items)}


@router.get("/{agent_id}/directives")
```

**3.** SEARCH:
```python
    content = body.get("content")
    if not content:
        raise HTTPException(400, "content is required")
    amended = store.amend(directive_id, content, amended_by="captain")
    if amended is None:
```
REPLACE:
```python
    content, why, review = body.get("content"), body.get("reason"), body.get("review")
    explained = why is not None or review is not None  # AD-1382: a reason alone is an amendment too
    if not content and not explained:
        raise HTTPException(400, "content is required")
    if explained and not (type(why) is str and why.strip() and is_review(review)):
        raise HTTPException(400, "reason and review go together; review is YYYY-MM-DD or permanent")
    # The reason goes first: it needs the id of one directive, and where it is refused the content stays too.
    amended = store.explain(directive_id, why, review) if explained else None
    if content and (amended is not None or not explained):
        amended = store.amend(amended.id if amended is not None else directive_id, content, amended_by="captain")
    if amended is None:
```

**4.** `is_review` is imported in the function, as the file's other directive imports are. SEARCH:
```python
    Body: ``{content}``. 404 when the directive is unknown or not amendable
    (already revoked/expired).
    """
```
REPLACE:
```python
    Body: ``{content}``, or ``{reason, review}`` (AD-1382), or all three. 404 when the directive is unknown or not
    amendable (already revoked/expired).
    """
    from probos.directive_store import is_review

```

### U-10: `src/probos/cognitive/counselor.py` (one block)

SEARCH:
```python
                expires_at=expires_at,
```
REPLACE:
```python
                expires_at=expires_at,
                reason="The Counselor's guidance after an assessment of this crew member.",  # AD-1382; it lapses by itself
```

### U-11: `src/probos/experience/commands/commands_procedure.py` (one block)

SEARCH:
```python
    directive, reason = directive_store.create_directive(
```
REPLACE:
```python
    from probos.directive_store import review_after

    directive, reason = directive_store.create_directive(
        reason=f"The Captain approved learned procedure {proc_id} for wider use.",  # AD-1382
        review=review_after(180),
```

### U-12: `src/probos/routers/procedures.py` (one block)

SEARCH:
```python
    directive, reason = directive_store.create_directive(
```
REPLACE:
```python
    from probos.directive_store import review_after

    directive, reason = directive_store.create_directive(
        reason=f"The Captain approved learned procedure {procedure_id} for wider use.",  # AD-1382
        review=review_after(180),
```

### U-13: `docs/development/store-baseline.yaml` (one block; what its generator writes)

SEARCH:
```yaml
- module: probos.directive_store
  tables:
  - directives
```
REPLACE:
```yaml
- module: probos.directive_store
  tables:
  - directives
  - order_flags
```

### U-14: `src/probos/startup/shutdown.py` (two blocks)

**1.** SEARCH:
```python
async def _stop_working_memory_cognition(runtime: Any) -> None:
```
REPLACE:
```python
def _release_order_reviews(runtime: Any) -> None:
    """AD-1382 (#1948): end the order reviews, and drop them and their event listener. Raises no ``Exception``.

    They read the directive store, so this comes before the store goes, in a normal stop and in a rollback. They are
    ended first, because the NATS subscription of the listener lasts until NATS stops, which is later.
    """
    reviews = getattr(runtime, "order_reviews", None)
    if reviews is not None:
        reviews.end()
    listener = getattr(runtime, "order_reviews_listener", None)
    if listener is not None:
        try:
            runtime.remove_event_listener(listener)
        except Exception:
            logger.warning(
                "AD-1382: the listener of the order reviews was not removed; it does nothing any more",
                exc_info=True,
            )
    runtime.order_reviews_listener = None
    runtime.order_reviews = None


async def _stop_working_memory_cognition(runtime: Any) -> None:
```

**2.** SEARCH:
```python
    # Disconnect directive store (AD-386)
    if runtime.directive_store:
```
REPLACE:
```python
    _release_order_reviews(runtime)  # AD-1382: before the store they read goes

    # Disconnect directive store (AD-386)
    if runtime.directive_store:
```

### U-15: `tests/test_ad1156_plan_execute_mode.py` (one block)

SEARCH:
```python
    "belief_conflicts",  # AD-1427 S2b1: settling changes the caller's working memory
```
REPLACE:
```python
    "belief_conflicts",  # AD-1427 S2b1: settling changes the caller's working memory
    "flag_order",  # AD-1382: it records a flag and posts it
```

### T-1: new file `tests/test_ad1382_order_reviews.py`

```python
"""AD-1382 (#1948): orders carry a reason, an owner and a review date, and show when their premise is gone.

Contract: prompts/ad-1382-standing-orders-and-directives-carry-a-reason-an-owner-and-a-review-date.md. The stores, the
Ward Room, its router, the alert service, the tool registry and the agentic executor are the real ones; the model is a
stand-in.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import replace
from datetime import date, timedelta
from io import StringIO
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import quote

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from rich.console import Console

from probos.api import _handle_slash_command
from probos.bridge_alerts import BridgeAlertService
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agentic_dispatch import _GATED_TOOL_IDS, WorkItemAgenticExecutor
from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.standing_orders import get_department, standing_orders_dir
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import SystemConfig
from probos.crew_profile import Rank
from probos.directive_store import DirectiveStatus, DirectiveStore, DirectiveType, RuntimeDirective
from probos.experience.commands import commands_directives
from probos.order_reviews import NOTHING, ROWS_FILE, OrderReviews, load_rows, premise_holds, review_lines, section_keys
from probos.routers import crew as crew_router
from probos.routers.deps import get_runtime
from probos.runtime import ProbOSRuntime
from probos.startup.shutdown import shutdown
from probos.tools import flag_order_tool as tool_module
from probos.tools.effect_tiers import TIER_CRITICAL, tool_tier
from probos.tools.flag_order_tool import TOOL_ID, FlagOrderTool, register_flag_order_tool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from probos.types import LLMResponse
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_bf1047_shutdown_freeze import BareRuntime, _no_waits

NOW = 1_800_000_000.0
TODAY = date.fromtimestamp(NOW)
FULL = {"type": "dream_complete", "data": {"dream_type": "full"}}
TYPES = ("builder", "engineering_officer")
ROWS = """\
schema_version: 1
files:
  builder.md:
    owner: engineering_officer
    review: permanent
    premise: ["agent:builder"]
    sections:
      Keep Watch: A builder watches its own build.
  ship.md:
    owner: captain
    review: 2027-06-30
    sections:
      Keep Watch: Somebody has to.
      Old Tool:
        why: The tool was new.
        owner: engineering_officer
        premise: ["file:tools/old.py"]
"""


def _orders(tmp_path: Path, rows: str = ROWS) -> Path:
    """A small ship: three sections in two files, their rows, and the file that one of them rests on."""
    orders = tmp_path / "config" / "standing_orders"
    orders.mkdir(parents=True)
    (orders / "ship.md").write_text("# Ship\n\n## Keep Watch\nLook.\n\n## Old Tool\nUse it.\n", encoding="utf-8")
    (orders / "builder.md").write_text("# Builder\n\n## Keep Watch\nLook.\n", encoding="utf-8")
    (orders / ROWS_FILE).write_text(rows, encoding="utf-8")
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "old.py").write_text("", encoding="utf-8")
    return orders


def _store(tmp_path: Path) -> DirectiveStore:
    return DirectiveStore(db_path=str(tmp_path / "directives.db"))


def _reviews(tmp_path: Path, orders: Path, store: DirectiveStore, **given: Any) -> OrderReviews:
    values: dict[str, Any] = {"config": SystemConfig(), "agent_types": lambda: TYPES, "now": lambda: NOW, **given}
    return OrderReviews(store=store, orders_dir=orders, **values)


def _directive(store: DirectiveStore, content: str = "Report every hour.", **given: Any) -> RuntimeDirective:
    values: dict[str, Any] = {"target_agent_type": "builder", "target_department": None, **given}
    directive, _why = store.create_directive(
        issuer_type="captain", issuer_department=None, issuer_rank=Rank.SENIOR,
        directive_type=DirectiveType.CAPTAIN_ORDER, content=content, **values,
    )
    assert directive is not None
    return directive


def _held(store: DirectiveStore) -> list[dict[str, Any]]:
    return [directive.to_dict() for directive in store.all_directives(include_inactive=True)]


def _found(reviews: OrderReviews) -> list[tuple[str, str]]:
    return [(finding.kind, finding.key) for finding in reviews.findings()]


async def _typed(reviews: OrderReviews, args: str) -> str:
    out = StringIO()
    console = Console(file=out, force_terminal=False, no_color=True, width=400)
    await commands_directives.cmd_orders(SimpleNamespace(order_reviews=reviews), console, args)  # type: ignore[arg-type]
    return out.getvalue()


# --- the rows ------------------------------------------------------------------------------------------------------


def test_every_section_has_a_row_and_every_row_a_section() -> None:
    orders = standing_orders_dir()
    rows, keys = load_rows(orders), section_keys(orders)
    assert "ship.md#Import Conventions" in keys and len(keys) > 100  # the search finds sections
    assert len(set(keys)) == len(keys)
    assert sorted(set(keys) - set(rows)) == [], f"add a row to {ROWS_FILE} for each of these"
    assert sorted(set(rows) - set(keys)) == [], f"remove these rows from {ROWS_FILE}"
    assert {row.owner for row in rows.values() if row.owner != "captain" and get_department(row.owner) is None} == set()


@pytest.mark.parametrize(("old", "new"), [
    pytest.param("Somebody has to.", '""', id="no-reason"),
    pytest.param("2027-06-30", "next summer", id="no-date"),
    pytest.param("file:tools/old.py", "feeling:old", id="unknown-premise"),
    pytest.param("    owner: captain\n", "", id="no-owner"),
])
def test_a_row_must_say_why_and_when(tmp_path: Path, old: str, new: str) -> None:
    assert ROWS.count(old) == 1
    with pytest.raises((ValueError, KeyError)):
        load_rows(_orders(tmp_path, ROWS.replace(old, new)))


def test_a_section_and_its_row_that_do_not_meet_are_reported(tmp_path: Path) -> None:
    orders = _orders(tmp_path)
    reviews = _reviews(tmp_path, orders, _store(tmp_path))
    assert reviews.findings() == [] and review_lines([]) == [NOTHING]
    (orders / "ship.md").write_text("# Ship\n\n## Keep Watch\nLook.\n\n## New Tool\nUse it.\n", encoding="utf-8")
    assert _found(reviews) == [("premise", "ship.md#Old Tool"), ("missing", "ship.md#New Tool")]


def test_an_unreadable_row_file_is_said_and_the_rest_still_listed(tmp_path: Path) -> None:
    store = _store(tmp_path)
    directive = _directive(store)
    found = _found(_reviews(tmp_path, _orders(tmp_path, "files: ["), store))
    assert ("missing", ROWS_FILE) in found and ("missing", f"directive:{directive.id[:8]}") in found
    assert ("missing", "ship.md#Old Tool") in found


# --- the check -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("premise", "holds"), [
    ("file:tools/old.py", True), ("file:tools", True), ("file:tools/gone.py", False),
    ("setting:avatar_telemetry.divergence_detection", True), ("setting:avatar_telemetry.gone", False),
    ("setting:avatar_telemetry.divergence_detection.deeper", False),
    ("agent:builder", True), ("agent:gone", False),
])
def test_a_premise_is_a_named_thing_that_exists(tmp_path: Path, premise: str, holds: bool) -> None:
    _orders(tmp_path)
    assert premise_holds(premise, root=tmp_path, config=SystemConfig(), agent_types=TYPES) is holds


@pytest.mark.parametrize(("review", "due"), [
    pytest.param((TODAY + timedelta(days=1)).isoformat(), False, id="tomorrow"),
    pytest.param(TODAY.isoformat(), True, id="today"),
    pytest.param((TODAY - timedelta(days=1)).isoformat(), True, id="yesterday"),
    pytest.param("permanent", False, id="permanent"),
])
def test_an_order_is_due_on_its_review_date(tmp_path: Path, review: str, due: bool) -> None:
    store = _store(tmp_path)
    directive = _directive(store, reason="The dock is busy.", review=review)
    reviews = _reviews(tmp_path, _orders(tmp_path, ROWS.replace("2027-06-30", review)), store)
    keys = [f"directive:{directive.id[:8]}", "ship.md#Keep Watch", "ship.md#Old Tool"]
    assert _found(reviews) == ([("due", key) for key in keys] if due else [])


async def test_an_old_directive_is_missing_a_reason_until_somebody_gives_it(tmp_path: Path) -> None:
    store = _store(tmp_path)
    old = _directive(store).to_dict()
    del old["reason"], old["review"]  # as it was written before AD-1382
    store._conn.execute("UPDATE directives SET data = ?", (json.dumps(old),))
    reviews = _reviews(tmp_path, _orders(tmp_path), store)
    key = f"directive:{old['id'][:8]}"
    assert f"- missing: {key} (owner captain)" in await _typed(reviews, "review")
    assert "Usage:" in await _typed(reviews, f"why {key} someday The dock is busy.")
    assert _found(reviews) == [("missing", key)]
    assert "Recorded" in await _typed(reviews, f"why {key} 2027-09-01 The dock is busy [until autumn].")
    assert NOTHING in await _typed(reviews, "review")
    kept = store.get(old["id"])
    assert kept is not None and (kept.reason, kept.review) == ("The dock is busy [until autumn].", "2027-09-01")
    assert {name: value for name, value in kept.to_dict().items() if name not in ("reason", "review")} == old


async def test_the_list_prints_the_words_as_they_were_written(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.add_flag("ship.md#Old Tool", "builder", "It says [bold]use it[/bold] and [red].")
    listed = await _typed(_reviews(tmp_path, _orders(tmp_path), store), "review")
    assert "builder says: It says [bold]use it[/bold] and [red]." in listed


@pytest.mark.parametrize("said", [
    pytest.param("%%%%%%%%", id="wildcards"),
    pytest.param("________", id="any-eight"),
    pytest.param("5eed5ee", id="too-short"),
    pytest.param("d1948a00", id="two-directives"),
])
async def test_a_reason_is_refused_unless_it_names_one_directive(tmp_path: Path, said: str) -> None:
    store = _store(tmp_path)
    given = _directive(store)
    for start, last in (("d1948a00", 1), ("d1948a00", 2), ("5eed5eed", 3)):
        store.add(replace(given, id=f"{start}-0000-4000-8000-00000000000{last}"))
    before = _held(store)
    reviews = _reviews(tmp_path, _orders(tmp_path), store)

    assert store.explain(said, "The dock is busy.", "permanent") is None
    async with _client(reviews) as client:
        body = {"content": "Never report.", "reason": "The dock is busy.", "review": "permanent"}
        assert (await client.patch(f"/api/crew/directives/{quote(said)}", json=body)).status_code == 404
    assert "Not the id of one active directive" in await _typed(reviews, f"why {said} permanent The dock is busy.")
    assert _held(store) == before

    named = store.explain("5eed5eed", "The dock is busy.", "permanent")  # the same call, with an id that is one
    assert named is not None and named.id == "5eed5eed-0000-4000-8000-000000000003"


@pytest.mark.parametrize(("said", "taken"), [
    pytest.param("5EED5EED-0000-4000-8000-00000000000A", True, id="whole"),
    pytest.param("5EED5EED", True, id="start"),
    pytest.param("5eed5eed-0000-4000-8000-00000000000a", False, id="whole-in-small-letters"),
    pytest.param("5eed5eed", False, id="start-in-small-letters"),
])
def test_an_id_is_taken_in_the_case_it_is_stored_in(tmp_path: Path, said: str, taken: bool) -> None:
    store = _store(tmp_path)
    store.add(replace(_directive(store), id="5EED5EED-0000-4000-8000-00000000000A"))
    before = _held(store)
    named = store.explain(said, "The dock is busy.", "permanent")
    assert (named is not None and named.id == "5EED5EED-0000-4000-8000-00000000000A") is taken
    assert (_held(store) == before) is not taken


@pytest.mark.parametrize(("given", "kinds"), [
    pytest.param({"target_agent_type": "gone", "reason": "r", "review": "permanent"}, ["premise"], id="target-gone"),
    pytest.param({"target_agent_type": "*", "reason": "r", "review": "permanent"}, [], id="broadcast"),
    pytest.param({"reason": "r", "expires_at": NOW + 60}, [], id="lapses-by-itself"),
    pytest.param({"expires_at": NOW - 60}, [], id="already-lapsed"),
    pytest.param({"reason": "r"}, ["missing"], id="no-review-date"),
])
def test_what_a_directive_needs(tmp_path: Path, given: dict[str, Any], kinds: list[str]) -> None:
    store = _store(tmp_path)
    _directive(store, **given)
    assert [kind for kind, _key in _found(_reviews(tmp_path, _orders(tmp_path), store))] == kinds


async def test_a_check_changes_no_order(tmp_path: Path) -> None:
    store = _store(tmp_path)
    for target in ("builder", "gone"):
        _directive(store, f"Report to {target}.", target_agent_type=target)
    store.add_flag("ship.md#Old Tool", "builder", "The tool is gone.")
    orders = _orders(tmp_path)
    (tmp_path / "tools" / "old.py").unlink()

    def _state() -> Any:
        return _held(store), {path.name: path.read_bytes() for path in orders.iterdir()}, store.open_flags()

    before = _state()
    reviews = _reviews(tmp_path, orders, store, alerts=BridgeAlertService(), deliver=AsyncMock(return_value=True))
    assert {kind for kind, _key in _found(reviews)} == {"premise", "flagged", "missing"}
    await reviews.on_event(FULL)
    assert _state() == before


# --- the schedule --------------------------------------------------------------------------------------------------


async def test_a_full_dream_alerts_once_for_each_new_finding(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _directive(store)  # no reason: on the list, and no alert
    posted: list[Any] = []

    async def _deliver(alert: Any) -> bool:
        posted.append(alert)
        return True

    reviews = _reviews(
        tmp_path, _orders(tmp_path), store, alerts=BridgeAlertService(cooldown_seconds=0), deliver=_deliver,
    )
    await reviews.on_event(FULL)
    assert posted == []
    (tmp_path / "tools" / "old.py").unlink()
    await reviews.on_event({"type": "dream_complete", "data": {"dream_type": "micro"}})
    assert posted == []
    await reviews.on_event(FULL)
    await reviews.on_event(FULL)
    assert len(posted) == 1
    assert "- premise: ship.md#Old Tool (owner engineering_officer): file:tools/old.py" in posted[0].detail
    assert "directive:" not in posted[0].detail
    store.add_flag("ship.md#Keep Watch", "builder", "Nobody is left to watch.")
    await reviews.on_event(FULL)
    assert len(posted) == 2 and "builder says: Nobody is left to watch." in posted[1].detail


async def test_another_finding_of_the_same_order_alerts_too(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ticks = count(1)
    monkeypatch.setattr("probos.directive_store.time", SimpleNamespace(time=lambda: float(next(ticks))))
    store = _store(tmp_path)
    orders = _orders(tmp_path, ROWS.replace('"file:tools/old.py"', '"file:tools/old.py", "file:tools/new.py"'))
    (tmp_path / "tools" / "new.py").write_text("", encoding="utf-8")
    deliver = AsyncMock(return_value=True)
    reviews = _reviews(tmp_path, orders, store, alerts=BridgeAlertService(cooldown_seconds=0), deliver=deliver)
    key = "ship.md#Old Tool"

    async def _alerts() -> int:
        """How many alerts were posted, after one more full dream."""
        await reviews.on_event(FULL)
        return deliver.await_count

    (tmp_path / "tools" / "old.py").unlink()
    assert await _alerts() == 1
    (tmp_path / "tools" / "new.py").unlink()
    assert await _alerts() == 2
    store.add_flag(key, "builder", "The tool is gone.")
    assert await _alerts() == 3
    store.add_flag(key, "builder", "The tool is still gone.")  # the open flag again, in other words
    assert await _alerts() == 3
    store.add_flag(key, "engineering_officer", "The tool is gone.")
    assert await _alerts() == 4
    assert store.settle_flags(key) == 2
    store.add_flag(key, "builder", "The tool is gone.")  # a new flag, though no dream saw the list without one
    assert await _alerts() == 5


async def test_an_alert_that_was_not_posted_is_raised_again(tmp_path: Path) -> None:
    orders = _orders(tmp_path)
    (tmp_path / "tools" / "old.py").unlink()
    deliver = AsyncMock(side_effect=[False, True])
    reviews = _reviews(
        tmp_path, orders, _store(tmp_path), alerts=BridgeAlertService(cooldown_seconds=0), deliver=deliver,
    )
    for _dream in range(3):
        await reviews.on_event(FULL)
    assert deliver.await_count == 2


async def test_a_check_that_raises_is_one_warning(tmp_path: Path, caplog: Any) -> None:
    def _broken() -> Any:
        raise RuntimeError("no spawner")

    reviews = _reviews(tmp_path, _orders(tmp_path), _store(tmp_path), agent_types=_broken)
    with caplog.at_level(logging.WARNING, logger="probos.order_reviews"):
        await reviews.on_event(FULL)
    assert [record.levelno for record in caplog.records if record.name == "probos.order_reviews"] == [logging.WARNING]


async def test_ended_reviews_do_nothing_after_a_dream(tmp_path: Path) -> None:
    orders = _orders(tmp_path)
    (tmp_path / "tools" / "old.py").unlink()
    deliver = AsyncMock(return_value=True)
    reviews = _reviews(
        tmp_path, orders, _store(tmp_path), alerts=BridgeAlertService(cooldown_seconds=0), deliver=deliver,
    )
    reviews.end()
    await reviews.on_event(FULL)
    assert deliver.await_count == 0
    assert _found(reviews) == [("premise", "ship.md#Old Tool")]  # there was something to report


# --- the flag ------------------------------------------------------------------------------------------------------


AGENT = SimpleNamespace(id="scotty-0", agent_type="builder")
AGENTS = SimpleNamespace(get=lambda agent_id: AGENT if agent_id == AGENT.id else None)
CALLSIGNS = SimpleNamespace(get_callsign=lambda kind: {"engineering_officer": "LaForge", "builder": "Scotty"}.get(kind, ""))
WHY = "tools/old.py was removed from the ship."


class _FlagLLM:
    """One ``flag_order`` call, then a final answer."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments={"order": "## Old Tool", "why": WHY}, id="flag-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="flagged", tokens_used=1, content_blocks=[TextBlock(text="flagged")])


def _router(ward_room: WardRoomService) -> WardRoomRouter:
    return WardRoomRouter(
        ward_room=ward_room, registry=MagicMock(), intent_bus=MagicMock(), trust_network=MagicMock(), ontology=None,
        callsign_registry=CALLSIGNS, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(),
    )


async def test_an_agent_flags_an_order_in_its_turn_and_the_captain_sees_and_settles_it(tmp_path: Path) -> None:
    orders = _orders(tmp_path)
    (orders / "surgeon.md").write_text("# Surgeon\n\n## Old Tool\nAnother order.\n", encoding="utf-8")  # not hers
    (orders / ROWS_FILE).write_text(
        ROWS + "  surgeon.md:\n    owner: captain\n    review: permanent\n    sections:\n      Old Tool: Not hers.\n",
        encoding="utf-8",
    )
    reviews = _reviews(tmp_path, orders, _store(tmp_path))
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ward_room.start()
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        registry = ToolRegistry()
        registry.set_permission_store(permissions)
        assert register_flag_order_tool(
            registry, reviews=reviews, agents=AGENTS, callsigns=CALLSIGNS, router=_router(ward_room),
        )
        llm = _FlagLLM()
        await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id=AGENT.id, instructions="Work the task.", task_text="Build it with the old tool.",
            runtime=_agentic_runtime(tool_registry=registry, permission_store=permissions),
            department="engineering", rank="ensign", max_iterations=3, tier="standard",
        )
        assert [tool["function"]["name"] for tool in llm.requests[0].tools] == [TOOL_ID]
        assert "Flagged ship.md#Old Tool." in llm.requests[1].prompt and "The order stands." in llm.requests[1].prompt
        assert "It is posted under Improvement Proposals." in llm.requests[1].prompt

        channel = await ward_room.get_channel_by_name("Improvement Proposals")
        assert channel is not None
        [thread] = await ward_room.list_threads(channel.id)
        assert thread.title == "[Proposal] Look again at ship.md#Old Tool"
        assert WHY in thread.body and "Owner: @LaForge" in thread.body

        listed = await _typed(reviews, "review")
        assert f"- flagged: ship.md#Old Tool (owner engineering_officer): builder says: {WHY}" in listed
        assert "Flags settled: 0" in await _typed(reviews, "settle ship.md#Keep Watch")
        assert _found(reviews) == [("flagged", "ship.md#Old Tool")]
        assert "Flags settled: 1" in await _typed(reviews, "settle ship.md#Old Tool")
        assert reviews.findings() == []
    finally:
        await permissions.stop()
        await ward_room.stop()


def _tool(reviews: OrderReviews, router: Any = None) -> FlagOrderTool:
    return FlagOrderTool(reviews=reviews, agents=AGENTS, callsigns=CALLSIGNS, router=router)


async def test_a_flag_stays_on_the_list_when_the_post_is_refused(tmp_path: Path) -> None:
    reviews = _reviews(tmp_path, _orders(tmp_path), _store(tmp_path))
    context = {"agent_id": AGENT.id, "permission": "write"}
    answers = [{"success": False, "error": "Proposal already filed"}, RuntimeError("down")]
    router = SimpleNamespace(handle_propose_improvement=AsyncMock(side_effect=answers))
    for tool in (_tool(reviews, router), _tool(reviews, router), _tool(reviews)):
        result = await tool.invoke({"order": "Old Tool", "why": WHY}, context)
        assert result.error is None and "It was not posted to the Ward Room" in result.output
        assert _found(reviews) == [("flagged", "ship.md#Old Tool")]  # one flag, however often it is sent


@pytest.mark.parametrize(("change", "named"), [
    pytest.param({}, True, id="in-force"),
    pytest.param({"target_agent_type": "*", "target_department": "engineering"}, True, id="for-her-department"),
    pytest.param({"status": DirectiveStatus.PENDING_APPROVAL}, False, id="pending"),
    pytest.param({"expires_at": NOW - 1}, False, id="lapsed"),
    pytest.param({"target_agent_type": "surgeon"}, False, id="for-another-agent"),
    pytest.param({"target_department": "medical"}, False, id="for-another-department"),
])
def test_only_a_directive_in_force_for_the_agent_can_be_named(tmp_path: Path, change: dict[str, Any], named: bool) -> None:
    store = _store(tmp_path)
    directive = replace(_directive(store), **change)
    store.add(directive)
    matches = _reviews(tmp_path, _orders(tmp_path), store).match("report  EVERY hour", "builder")
    assert matches == ([(f"directive:{directive.id[:8]}", "captain")] if named else [])


@pytest.mark.parametrize(("params", "permission", "error"), [
    pytest.param({"order": "No Such Order", "why": WHY}, "write", tool_module.UNKNOWN_ORDER, id="unknown"),
    pytest.param(
        {"order": "Keep Watch", "why": WHY}, "write",
        tool_module.SHARED_NAME + "builder.md#Keep Watch; ship.md#Keep Watch", id="shared",
    ),
    pytest.param({"order": " ", "why": WHY}, "write", tool_module.INVALID_ORDER, id="no-order"),
    pytest.param({"order": "Old Tool", "why": "gone"}, "write", tool_module.INVALID_WHY, id="short"),
    pytest.param({"order": "Old Tool", "why": WHY, "revoke": True}, "write", tool_module.UNKNOWN_PARAMETER, id="extra"),
    pytest.param(["Old Tool", WHY], "write", tool_module.UNKNOWN_PARAMETER, id="no-object"),
    pytest.param({"order": "Old Tool", "why": WHY}, "read", tool_module.NO_WRITE, id="read-only"),
])
async def test_a_flag_that_is_refused_stores_nothing(
    tmp_path: Path, params: Any, permission: str, error: str,
) -> None:
    store = _store(tmp_path)
    _directive(store, "Rest on Sunday.", expires_at=1.0)  # lapsed, and still marked active
    before = _held(store)
    result = await _tool(_reviews(tmp_path, _orders(tmp_path), store)).invoke(
        params, {"agent_id": AGENT.id, "permission": permission},
    )
    assert result.error == error
    assert store.open_flags() == [] and _held(store) == before


def test_the_tool_is_gated_withheld_in_plan_mode_and_critical(tmp_path: Path) -> None:
    assert TOOL_ID == "flag_order" and TOOL_ID in _GATED_TOOL_IDS and TOOL_ID not in PLAN_MODE_TOOL_IDS
    assert tool_tier(TOOL_ID, reads_confined=True) == TIER_CRITICAL
    tool = _tool(_reviews(tmp_path, _orders(tmp_path), _store(tmp_path)))
    texts = [tool.description, tool_module.UNKNOWN_ORDER, tool_module.SHARED_NAME, tool_module.NO_WRITE]
    assert [text for text in texts if _CAPABILITY_GAP_RE.search(text)] == []
    registry = ToolRegistry()
    given: dict[str, Any] = {"reviews": MagicMock(), "agents": AGENTS, "callsigns": CALLSIGNS, "router": None}
    assert register_flag_order_tool(registry, **given) and not register_flag_order_tool(registry, **given)
    assert not register_flag_order_tool(None, **given)


# --- the API and the issuers ---------------------------------------------------------------------------------------


def _client(reviews: OrderReviews) -> AsyncClient:
    app = FastAPI()
    app.include_router(crew_router.router)
    runtime = SimpleNamespace(order_reviews=reviews, directive_store=reviews.store)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_the_route_lists_and_the_patch_gives_a_reason(tmp_path: Path) -> None:
    store = _store(tmp_path)
    directive = _directive(store)
    async with _client(_reviews(tmp_path, _orders(tmp_path), store)) as client:
        listed = (await client.get("/api/crew/orders/review")).json()
        assert listed["count"] == 1
        assert (listed["orders"][0]["order"], listed["orders"][0]["kind"]) == (f"directive:{directive.id[:8]}", "missing")
        patched = await client.patch(
            f"/api/crew/directives/{directive.id}", json={"reason": "The dock is busy.", "review": "permanent"},
        )
        assert patched.status_code == 200
        assert (patched.json()["reason"], patched.json()["content"]) == ("The dock is busy.", "Report every hour.")
        body = {"content": "Report daily.", "reason": "The dock is quiet.", "review": "permanent"}
        both = (await client.patch(f"/api/crew/directives/{directive.id[:8]}", json=body)).json()
        assert {name: both[name] for name in body} == body and both["id"] == directive.id
        assert (await client.get("/api/crew/orders/review")).json() == {"orders": [], "count": 0}


@pytest.mark.parametrize("body", [{"reason": "The dock is busy."}, {"reason": "The dock is busy.", "review": "someday"}])
async def test_a_patch_needs_both_parts_of_a_reason(tmp_path: Path, body: dict[str, Any]) -> None:
    store = _store(tmp_path)
    directive = _directive(store)
    async with _client(_reviews(tmp_path, _orders(tmp_path), store)) as client:
        assert (await client.patch(f"/api/crew/directives/{directive.id}", json=body)).status_code == 400
    kept = store.get(directive.id)
    assert kept is not None and kept.reason == ""


def test_the_counselors_guidance_says_why(tmp_path: Path) -> None:
    store = _store(tmp_path)
    counselor = SimpleNamespace(_directive_store=store, MAX_ACTIVE_DIRECTIVES_PER_AGENT=3)
    assert CounselorAgent._issue_guidance_directive(counselor, "builder", "Rest first.") is True  # type: ignore[arg-type]
    [directive] = store.all_directives()
    assert directive.issued_by == "counselor" and "Counselor" in directive.reason and directive.expires_at is not None


# --- the vessel ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("rollback", [pytest.param(False, id="stop"), pytest.param(True, id="failed-start")])
async def test_a_stop_lets_the_reviews_go_before_their_store(tmp_path: Path, caplog: Any, rollback: bool) -> None:
    store = _store(tmp_path)
    reviews = _reviews(tmp_path, _orders(tmp_path), store)
    runtime: Any = BareRuntime(tmp_path / "data", config=_no_waits(), started=not rollback)
    runtime.directive_store = store
    runtime.order_reviews, runtime.order_reviews_listener = reviews, reviews.on_event
    runtime._event_listeners = [(runtime.order_reviews_listener, None), (print, None)]
    flags_at_removal: list[Any] = []

    def _remove(listener: Any) -> None:
        flags_at_removal.append(store.open_flags())  # raises once the store is gone
        ProbOSRuntime.remove_event_listener(runtime, listener)

    runtime.remove_event_listener = _remove
    await shutdown(runtime, reason="test", rollback=rollback)
    assert flags_at_removal == [[]]
    assert runtime._event_listeners == [(print, None)]
    assert (runtime.order_reviews, runtime.order_reviews_listener) == (None, None)
    with pytest.raises(sqlite3.ProgrammingError):
        store.open_flags()
    with caplog.at_level(logging.WARNING, logger="probos.order_reviews"):
        await reviews.on_event(FULL)  # what a NATS subscription that is still there would call
    assert [record for record in caplog.records if record.name == "probos.order_reviews"] == []


async def test_a_started_vessel_shows_the_first_broken_premise(tmp_path: Path) -> None:
    rt = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path)
    try:
        await rt.start()
        reviews = rt.order_reviews
        assert reviews is not None and rt.tool_registry.get(TOOL_ID) is not None
        broken = [finding.key for finding in reviews.findings() if finding.kind == "premise"]
        # Real, on the day this was written: these orders speak to an agent type that the ship does not have.
        assert broken == ["emergent_detector.md#Your Personality", "emergent_detector.md#Your Standards"]
        answer = await _handle_slash_command("/orders review", rt)
        assert "- premise: emergent_detector.md#Your Standards" in answer["response"]
        listening = [kinds for listener, kinds in rt._event_listeners if listener is rt.order_reviews_listener]
        assert listening == [frozenset({"dream_complete"})]
    finally:
        await rt.stop()
    assert (rt.order_reviews, rt.order_reviews_listener) == (None, None)
    assert [listener for listener, _kinds in rt._event_listeners if listener == reviews.on_event] == []
```

### U-K1: `PROGRESS.md` (C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1948 (YYYY-MM-DD), AD-1382 -- standing orders and directives carry a reason, an owner and a review date. #1948 stays open.**
- **Why.** An order stays when the situation it was written for is gone, and nobody notices.
- **Change.** `config/standing_orders/order_reviews.yaml` says for each of the 135 sections why it exists, who owns it and when it is next reviewed; no prompt changed. A directive can carry the same. After each full dream the ship checks that the files, settings and agent types the orders rest on still exist, and raises one Bridge alert for what is new. `/orders review` and `GET /api/crew/orders/review` list what is due, flagged, without a reason or resting on something that is gone. Crew flag an order with the tool `flag_order`. Nothing changes an order by itself.
- **First finding.** `emergent_detector.md` speaks to an agent type that the ship does not have.
- **Shown by.** `tests/test_ad1382_order_reviews.py`.
- **Left for the Captain.** On his vessel: `/orders review`, then a reason for each directive that has none, or revoke it.

```

### U-K2: `DECISIONS.md` (C2; the top of Era V; the heading line is the file's own and is not ASCII)

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1382 -- an order says why it exists, and the ship reports when that is gone (YYYY-MM-DD, #1948)
- **Beside the text, not in it.** The reasons live in one data file with a row for each section, so no prompt changes. A test fails when a section has no row.
- **One checkable claim.** A named file, setting or agent type still exists. Anything else is reviewed by date. The check reports; it never revokes, rewrites or skips an order.
- **The list is computed, not stored.** Only an agent's flag is stored, because Ward Room threads are pruned.
- **A flag has no effect of its own.** The order stands until its owner changes it.
- **`permanent` is a person's choice.** No row and no code picks it.
- **Rejected.** Front matter in the order files (it would reach every prompt), and a capability request as the flag (an approval would grant something).

```

## 9. Acceptance criteria

1. T-1 passes on C1: 27 functions, 63 cases. On the base plus T-1 it does not collect.
2. G1 to G8 pass, and the only change to an existing test file is the one added line of U-15.
3. Each mutant of section 6 is killed by its tests, and the control survives.
4. The repository checks of section 7 pass. `git diff --stat` shows no `.md` file under `config/standing_orders`.
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
6. #1948 stays open.

**What this does not change:** the text of any standing order, prompt composition, who may issue, amend or revoke a directive, `/order`, plan mode, the tier table, the UI, any setting.

## 10. Verified Against Codebase (2026-12-29, `G:\tmp\prep-3a`, Read and Grep)

```
config/standing_orders/*.md                  135 "## " lines in 28 files; no heading stands inside a code fence
  (fences only in federation.md and ship.md); no heading twice in one file
src/probos/directive_store.py                33-48 the fields   68-85 from_dict with defaults   145-158 the table
  164-172 stored as JSON   211-220 get, by whole or short id   234-265 in force for an agent   299-359 create_directive
src/probos/cognitive/standing_orders.py      42-77 _AGENT_DEPARTMENTS, with emergent_detector at 54   80 get_department
  105-107 the directory   112 CONSTITUTION_FILENAME   121-132 the names, *.md only   523-530 only directive.content is
  rendered, under "## Active Directives", without an id
src/probos/substrate/spawner.py              35 available_templates, a property
src/probos/runtime.py                        23 EventType   181, 519, 1131 the attribute pattern   1624-1700 the templates
  1756-1775 add_event_listener   1986 the event's shape   2024-2034 a coroutine listener   3902-3938 after finalization
  1777-1781 remove_event_listener compares by identity, on the local list only   1909-1940 the NATS subscription keeps the
  callback   1608 the only place that sets _shutdown_started to False
src/probos/startup/shutdown.py               71-92 the listener pattern U-14 follows   1080-1087 the _shutdown_started guard
  2013 the directive store goes, 2239 the pools stop, 2323 NATS stops   1176 a normal stop of a start that did
  not finish returns early, a rollback goes on   2009-2014 the directive store, outside any earlier return
src/probos/cognitive/dreaming.py             3259-3273 the payload of a full dream   3469 a micro dream
src/probos/bridge_alerts.py                  214-233 _should_emit   1223-1247 the shape that U-5 follows
src/probos/ward_room_router.py               1142-1204 handle_propose_improvement: takes a dict, one thread for each
  author and title   1282-1289 deliver_bridge_alert is a bool
src/probos/ward_room/threads.py              508-618 the mentions of a new thread are read from its body
src/probos/cognitive/agentic_dispatch.py     153-163 _GATED_TOOL_IDS   3732-3757 two offers   3873-3884 the list
src/probos/tools/belief_conflicts_tool.py    67, 71 write from ensign up; the tool checks its own permission
src/probos/tools/effect_tiers.py             52-60 an id not listed is critical
src/probos/experience/commands/commands_directives.py   18-32 args is not read today   99-198 /order
src/probos/routers/crew.py                   659-669 the projection   796-817 PATCH; no GET route ends in "/review"
src/probos/config.py                         2037, 4047 avatar_telemetry.divergence_detection
src/probos/cognitive/builder_paths.py        217 config/standing_orders/ is refused to an agent build
src/probos/cognitive/counselor.py            2660-2711 the guidance directive, always with expires_at
tests/test_shell.py                          155-193 /orders with "" and the pinned command text
docs/development/store-baseline.yaml         83-85 the row that U-13 extends
tests/test_ad1156_plan_execute_mode.py       81-85 _WITHHELD, read only at 950-951   938-952 the census of the offer
```

**Executed by the orchestrator, not read by me** (staged tree `63ab31df7181540111a2bcd339cf708c844c8c20`, this contract before U-15, one process at a time): T-1 58 passed; G2 522 passed, 2 skipped; G3 743 passed, 2 skipped; G5 631 passed; G6 478 passed; G8 468 passed; the ledger test 33 passed; the repository checks pass. **G4: 1 failed, 467 passed, 1 skipped.**

The failure is how U-15 was found; neither the author's reading nor round 1 of the review had it. `test_every_tool_the_executor_can_offer_is_classified` collects each `_ids = ["<tool>"]` from the source of `_run_reserved`, so block 2 of U-7 makes `flag_order` an offered tool, and the test then wants it in `PLAN_MODE_TOOL_IDS` or in its own `_WITHHELD`. The reported difference was the one extra item `flag_order`. That run is also what M37 restores: the candidate without the entry.

**The candidate that round 2 reviewed** (staged tree `085f0d9eb0a5898ce0cbe4f54b2e3b2da01db2a9`, with U-15), also executed by the orchestrator: T-1 58 passed; G4 468 passed; M1 to M37 met and the control survived. What was changed after round 2 has not run: U-1 block 5, U-2, U-14 block 1, T-1, and M38 to M41.

## 11. Absence Verified (2026-12-29, the same tree, Grep)

| Claim | Run | Found | Holds |
|---|---|---|---|
| The new names are free | `order_reviews`, `OrderReview`, `flag_order`, `order_flags`, `orders/review` in `*.py *.yaml *.ts *.tsx *.md *.json` | nothing | yes |
| No agent has the type `emergent_detector` | `agent_type = "<name>"` for 21 names in `src/probos`; `emergent_detector"` in `src/probos` | the other names, but not this one; a department entry, an alert's source name and a service object (`startup/dreaming.py:235`) | yes for a literal class attribute and for the templates read at `runtime.py:1624-1700`; T-1's last case measures it |
| Nothing else issues a directive | `create_directive\(` and `RuntimeDirective\(` in `src/probos` | `counselor.py:2689`, `commands_directives.py:119`, `commands_procedure.py:215`, `routers/crew.py:744`, `routers/procedures.py:89`, and the store | yes |
| No test compares a directive's projection as a whole | `create_directive\.assert_called` and `directive.*== \{` in `tests` | one bare `assert_called_once()`, one snapshot count | yes, for these patterns |
| No earlier work gives orders a reason or a review date | issue titles with "directive" and "standing orders", all states; the pattern `stale order`, `sunset`, `review date`, `order ... premise`, `standing orders ... stale or expire` in `DECISIONS.md`, `docs/research/*.md`, `docs/development/decisions-*.md` and `roadmap.md` | 3 and 16 issues, none on this by title; #2079 is about contradictions, #1566 about an agent's own instructions. In the documents two long lines of `DECISIONS.md` (2734, 5940), where the words stand sentences apart (5940 is the work permit's `expires_at`); no match within one sentence | yes, for these searches; I judged the issues by their titles |
| No setting is needed or moved | the blocks above | no config model is touched | yes |

## 12. Prior Art and Blind Spots

**Internal.** #1566 (AD-1339) lets an agent audit its own instructions and propose changes; it can read this list and use this flag when it is built. #2079 (AD-1431) covers contradictions between orders. `records_history_watch.py` gave the rule "tell the Captain once, and count only what was posted".

**External** (two searches; read from the result summaries, not from the pages). In `reference-projects.md` I examined no row for this slice: considered, deferred.
- [Pulumi's policy exceptions](https://www.pulumi.com/blog/policy-exceptions/): each exception records a reason, who asked and an expiry. **Adapted:** we record the same three. We do not let an order lapse at its date, because a safety order must not vanish while nobody looks.
- [agentslint](https://pypi.org/project/agentslint/) and [agents-lint](https://giacomo.github.io/agents-lint/): check that the paths an instruction file names exist. **Adapted** as the premise check, with settings and agent types added. They read paths out of the prose; we name them in the row, so a word that looks like a path is no finding.

**Blind spots.**
- **The reasons are mine.** Round 1 of the review found reasons that told a history no source supports. I then read every section in full and rewrote each reason that did, or that said something the section does not. An owner should still correct them; the review date is the backstop.
- **A premise that holds proves little.** A file can exist and the order can still be out of date. That is what the date and the flag are for.
- **Each flag is a Ward Room thread**, so other crew may answer it. The router posts one thread for each author and title.
- **An older defect, verified by reading, not part of this slice.** Both procedure approvals use the first origin as the target agent *type* (`commands_procedure.py:210`, `routers/procedures.py:84`). A procedure learned from a cluster takes its origins from `cluster.participating_agents` (`cognitive/procedures.py:583`), which holds the episodes' agent ids (`episode_clustering.py:198-200`). Such a directive reaches nobody. This check shows each one as a broken premise.
- **Arguments that are no object.** `llm_client.py:2460-2465` passes on whatever JSON a model sends as a tool's arguments, so a list can arrive at the tool. The tool refuses it. Whether the agentic loop stops it earlier I did not trace.
- Considered, deferred: the same three facts for skills; a premise kind for issues (it needs the network); a panel in the HXI.

## 13. Text for GitHub

**Pull request paragraph:**

> Standing orders and directives now carry a reason, an owner and a review date (AD-1382, #1948). `config/standing_orders/order_reviews.yaml` has a row for each of the 135 sections, and a test fails when a section has none; no prompt text changed. A directive has two new optional fields, set with `/orders why` or the existing PATCH route. After each full dream the ship checks that the files, settings and agent types the orders rest on still exist, and raises one Bridge alert for what is new. `/orders review` and `GET /api/crew/orders/review` list what is due, flagged, without a reason, or resting on something that is gone. Crew get one new tool, `flag_order`: it puts an order on that list and tells its owner. Nothing revokes, rewrites or skips an order. No setting is added. Refs #1948, which stays open.

**Comment for #1948 (after the merge):**

> The build for this issue is on main. The 135 sections of the standing orders have a reason, an owner and a review date. One premise check runs after each full dream: a named file, setting or agent type still exists. `/orders review` lists what is due, flagged, without a reason or resting on something that is gone, and crew can flag an order with `flag_order`.
>
> **The first finding is real:** `emergent_detector.md` gives standing orders to an agent type that the ship does not have.
>
> **What stays open, with no code left:** directives already on the vessel have no reason on record, and only whoever issued them can give one. **For the Captain**, once the vessel runs this build: type `/orders review`. If it lists no directive as `missing`, this issue is done. Otherwise give each one a reason with `/orders why <id> <YYYY-MM-DD or permanent> <reason>`, or revoke it with `/revoke <id>`. The reasons in the file were drafted by the Architect from the text of each section, so correct any that is wrong; no row was set to `permanent`, since that is yours to choose.

## 14. Review brief: properties to verify

1. No byte of any standing order changed, and no prompt contains a reason, an owner or a review date.
2. Nothing in `order_reviews.py` writes, in `findings` or in `match`: no file, no directive, no flag. The one writer of flags is the tool, and the one that settles them is the shell command.
3. `create_directive` stores the caller's reason, not the answer of the authorization, which has the same name in that function.
4. A directive row written before this change loads, and shows as `missing`.
5. A full dream raises at most one alert, only for something that was not reported since the start. A flag raised again after it was settled is new; a repeat of an open flag is not. A micro dream reads nothing.
6. An alert that was refused, or not posted, is not counted as reported. It is raised again after the first full dream later than the alert service's cooldown (section 3, limits).
7. An agent can flag only an order that it reads or whose whole key it gives, and a refused call changes no row of the store.
8. The tool's answer never suggests that the order is lifted.
9. Text that an agent or a person wrote is escaped before the console prints it.
10. The new GET route is not shadowed by a route with an agent id, and shadows none.
11. A reason is written only to the one directive whose id was given, whole or from its first eight characters on, in the case it is stored in. A PATCH that is refused for its reason writes no content.
12. After the first normal stop of a runtime instance, or a rollback, the runtime holds neither the reviews nor their listener. The reviews were ended before the directive store went, so a dream event that arrives later, over NATS too, reads nothing from it. The subscription itself stays until NATS stops, and a second stop of the same instance is outside this property (section 3, limits).
13. No reason in the rows file tells a past event that its section does not record.
14. The one edit of an existing test adds a name to its list of withheld tools and changes no assertion.
