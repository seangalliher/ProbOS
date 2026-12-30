# AD-1383 slice 1 -- a transferred crew identity no longer acts at its origin

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29
**Revised by:** claude-architect (Opus 5.6), 2026-12-29, after round 1 of the review, and after a read-only trace of the new tests

Design: holds: the departure is one row in the transaction that writes the certificate, and the refusal is an answer of the ship's existing stop service, which every dispatch seam already asks. Evidence: `identity.py:1390` (one unit), `agent_stop.py:376` (`stop_for`), and `tests/test_ad1343_stop_seam_inventory.py`, which pins those seams.

**Status:** ready to build. **Issue:** #1949, which stays open (section 2.8).
**Number:** AD-1383, the issue's own. None allocated (ceiling read today: AD-1435, from `git log --all` subjects).
**Dependencies:** none. No product file is shared with #1948; only the trackers and `docs/development/store-baseline.yaml` (another row) are.
**Base:** `G:\tmp\prep-3a` (main's tree). Line numbers are readings of that tree; the blocks go by text.
**Size:** 1 new product file, 6 changed ones, 1 new test file, 7 changed test files, one baseline row, the trackers and the ledger pair. The counts are in section 4.
**Not run.** The author ran no test, probe or mutant, and imported nothing. Each "red before" and mutant result is read from the code; your run is the first measurement.

## 1. Problem

1. **A transfer stops nobody.** `issue_transfer_certificate` (`identity.py:1341-1426`) writes an outgoing certificate that even says `departed_at`, and the origin's crew member goes on acting. The destination then has a second one.
2. **One identity can be transferred twice.** Nothing refuses a second certificate for another ship, so two destinations can each hold a valid one. Existing tests do exactly that (section 7).
3. **An identity can be imported where it was born.** `import_transfer_certificate` (`:1428-1571`) does not ask whether the identity is native here.
4. **A refusal at the boot's identity look-up would stop nothing.** Both callers (`agent_onboarding.py:492`, `startup/communication.py:990`) catch every exception and log it at debug. The body would run on, with its callsign and without its DID.
5. **Not reachable today.** `issue_transfer_certificate` has no caller in `src/` (section 11). This slice makes the path safe before one is built.

## 2. Decisions

### 2.1 The invariant and what "acting" means

Written once, in the docstring of the new module `src/probos/identity_departure.py`. `identity.py`'s docstring points to it. A module docstring stands next to the code that enforces it; a design document would not be read by whoever adds the next caller.

| Act | Slice 1, at the origin |
|---|---|
| Taking a turn: DM, Ward Room reply, group turn, proactive or duty cycle, consultation, agentic run, delegation, work it claims or asks for, browser action | **gated**: all eleven seams of `agent_stop.SEAMS` |
| Any tool call, in a turn that was already running too | **gated**: the tool sink |
| Posts, memories and trust evidence that a new turn would make | **gated**, because the turn does not start |
| Being attested by the ship's key: a second transfer certificate | **gated**, before the key signs |
| Getting a post on this ship (`reassign_slot`) | **gated** |
| The last words of a turn that was running at the transfer | **left**: it may finish and post, as under the Captain's stop (AD-1343 S2) |
| The ship's upkeep of its records: dreams, trust decay | **left**: as under the Captain's stop |
| A crew agent whose class overrides `handle_intent` | **left** in that method; its tool calls and the routed seams are gated |

### 2.2 The departure record

| Question | Ruling |
|---|---|
| Where | `identity.db`, a new table `identity_departures`, in the registry's own schema |
| When | in the unit that writes the certificate, its ledger block and its signature: all or none |
| Shape | `did` (primary key), `agent_uuid`, `departed_at`, `target_instance_did`, `certificate_hash`. No existing row is read or rewritten |
| Old database | `CREATE TABLE IF NOT EXISTS` adds an empty table at the next start: no departure |
| Old certificates | an outgoing certificate that is older than the table stops nobody. Deriving the departure from those rows would need no table, but it would silence a crew member at a restart on the strength of a row nobody has looked at |
| Restart | the rows are loaded with the certificates; if there are any, one WARNING names the DIDs |
| Older code on a newer file | ignores the table |

**Proof of handover.** The caller gets the certificate only after the unit has committed, so no certificate leaves the ship without its departure. A failure in between leaves neither. The stored certificates are read (`get_transfer_certificates_for`) under the writer's `read()`, as `export_chain` reads the ledger, so a certificate whose departure has not committed is not shown either.

### 2.3 The refusal

**The stop service answers for a departed identity.** `AgentStopService` gets an optional source of departures (the registry). `stop_for(slot)` answers the Captain's order if there is one, else a `StopRecord` made from the departure. So no seam changes, and one restart needs nothing new.

| Seam | Refusal |
|---|---|
| the eleven stop seams | as for a stopped agent; the text says "was transferred to another ship", never "by the Captain's order"; the code stays `agent_stopped`, which its consumers know |
| `issue_transfer_certificate` | raises `IdentityDeparted` (a `ValueError`, as for an unknown uuid), inside the unit and before the signature |
| `reassign_slot` | returns `(False, reason)`, decided inside the admitted unit: a call that waited for a transfer to commit is refused, writes no mapping and runs no hook |
| the boot's look-up of a slot's certificate (`identity.py:1004-1036`) | **unchanged**: it returns the certificate. My ruling was "refuse to start"; it is kept at the stop seams, because a raise there is swallowed (section 1, item 4) |

**The Captain sees it** in `GET /api/stops`: one entry with `issued_by: identity_transfer` and a reason that names the DID, the target ship and the certificate; and in the WARNING at each start. A lift is refused with 422: the departure is not his order, and lifting it would make the second instance. When he lifts his own order over a departure, the answer's `note` says that dispatch is not restored, and why; without a departure the note is the one of today.

**The identity is refused, not the post.** The record is keyed by DID, so the slot works again as soon as somebody else holds it. The ship does not fill it by itself.

**An identity that has not departed.** `departure_at` returns `None` at its first line while the ship has no departure, and `stop_for`, `active` and the refusal give what they give today. Shown by `test_no_departure_changes_no_answer` and by AD-1343's own tests, unchanged.

### 2.4 The import side: in slice 1

`import_transfer_certificate` refuses a certificate for an identity that was **born on this ship**, departed or not. Today only this ship can issue a certificate for it (a foreign uuid is refused at issue), so such a certificate is its own, come back, or a false one. It is one condition in a function this slice already hardens (the uuid or the DID is a native one, so a certificate whose uuid does not match its DID is refused too), and without it the ship would hold two records of one person. A second import of a **foreign** certificate stays as it is: AD-1198 stores it again. Import never ends a departure.

**What the refusal does not write** is the certificate unit's two rows. A peer's transfer request imports the peer's chain first, in a unit of its own (`federation/bridge.py:2236`, then `:2252` through `federation/continuity.py:315`), so that chain can be stored although the certificate is then refused.

### 2.5 No caller today

The tests call the real registry on a real `identity.db`. One test boots a real `ProbOSRuntime`, transfers a crew member and shows across a restart that her DM, her tool call and the Captain's list behave as decided: that is the start-up's acceptance. **On a running ship nothing changes** but one empty table in `identity.db` at the next start, because nothing there issues a transfer.

### 2.6 Settings

None. The control has no off position that anyone should want, it cannot fire without a certificate, and a switch would leave a way to run two instances. So no config document or baseline moves.

### 2.7 Rejected, one line each

- Issuing a Captain's stop at the transfer: it would forge an order, the Captain could lift it, and it lives in another database, so not in one transaction.
- A gate in the agent class: a second set of seams beside eleven that are pinned.
- An epoch number carried in each message: the right tool for slice 2's detection; no message changes here.
- Removing the slot, the certificate or the agent: nothing is deleted.

### 2.8 What slice 2 owes

A restored copy of this ship's data is refused or labelled as a new identity with its lineage; two instances that sign or act as one identity are detected at run time; the Captain is alerted and decides, and nothing is deleted. A database restored from before a transfer has no departure row, so **slice 1 does not protect against it**.

**Messages that name the Captain.** Two in the admission shadow's records are source-neutral from this slice on (U-7, U-8). Slice 2 rewords the three that remain: `agent_work.py:384`, `agent_work_runner.py:659`, `crew_verifier.py:2194`. Only `agent_work.py:384` can reach a user (an agent's posted answer, when agent work is enabled), and none can arise in slice 1, because nothing in production issues a transfer; so they wait, and must be done before the first caller.

**The first production caller owes one more thing:** a way for the Captain to cancel a transfer that was never delivered, and a way back. Until then a departure has no end.

## 3. Return-path table

| # | Event | Result | Shown by (T-1) |
|---|---|---|---|
| 1 | first transfer | certificate and departure, one unit | `test_the_departure_is_written_with_the_certificate` |
| 2 | the departure cannot be written | the error; no certificate, block, signature or departure; a retry works | `test_a_departure_that_cannot_be_written_leaves_no_certificate` |
| 3 | a second transfer | `IdentityDeparted`; nothing signed | `test_an_identity_is_transferred_once` |
| 4 | two at once | one certificate | `test_two_transfers_at_once_leave_one` |
| 5 | restart | still departed | `test_a_restart_keeps_a_departure`, `test_a_transferred_crew_member_stops_acting_on_a_real_ship` |
| 6 | an older database | nobody departed | `test_a_certificate_older_than_the_record_stops_nobody` |
| 7 | work for a departed identity | refused at each seam | `test_every_stop_seam_refuses_a_departed_identity` |
| 8 | the Captain stops and lifts on top | his order first, then the departure again; the answer to the lift says so | `test_a_captains_order_stands_above_a_departure`, `test_a_lift_over_a_departure_does_not_say_dispatch_is_restored` |
| 9 | the stored certificates are read while a transfer commits | the read waits, and sees what committed | `test_a_certificate_is_not_read_before_its_departure_commits` |
| 10 | a post is asked for while a transfer commits | refused; no mapping | `test_a_post_asked_for_while_a_transfer_commits_is_refused` |

**Limit.** A caller that is cancelled or that stops waiting at the writer's bound may see an error while the unit commits (BF-885). If it commits, the departure stands and the certificate is in the database (`get_transfer_certificates_for`, which refuses with `IdentityUnitUnsettled` until that unit has ended). That is the safe side: nobody acts, rather than two.

## 4. Operation order and commits

1. **C0**: this contract.
2. **C1**: U-1 to U-8 and T-1 to T-8. Body: `Refs #1949.`
3. **C2**: U-K1, U-K2 and the ledger pair by `scripts/gen_ad_ledger.py`.

**Exact paths of C1 (16):** `docs/development/store-baseline.yaml`, `src/probos/admission/checks.py`, `src/probos/admission/tickets.py`, `src/probos/agent_stop.py`, `src/probos/identity.py`, `src/probos/identity_departure.py`, `src/probos/routers/agent_stop.py`, `src/probos/runtime.py`, `tests/fixtures/federation_cluster.py`, `tests/fixtures/federation_cluster_node.py`, `tests/test_ad1196_did_key_binding.py`, `tests/test_ad1198_identity_continuity.py`, `tests/test_ad1198_identity_gate.py`, `tests/test_ad1198_peer_reset_gate.py`, `tests/test_ad1383_one_instance_acts.py`, `tests/test_bf885_identity_db_units.py`.

**Counts for the build script:** 46 blocks in 14 changed files (U-2 13, U-3 10, U-4 1, U-5 1, U-6 2, U-7 1, U-8 1, T-2 1, T-3 4, T-4 4, T-5 3, T-6 1, T-7 1, T-8 3), 2 new files (U-1, T-1), 16 test functions, 21 cases, all 21 red on the base plus T-1 only, 27 mutants and one control. Trackers: 2 blocks.

**May not:** change `routers/agent_stop.py` beyond U-6 (its import and the lift's `note`), `agent_onboarding.py`, `startup/communication.py`, `identity_key_binding.py`, `identity_transfer_marks.py`, `mobility.py`, anything in `federation/`, `ui/` or `config/`; add a caller of `issue_transfer_certificate`; delete a row of `identity.db`.
**Hard stops:** a SEARCH text that does not stand exactly once; an existing test or test helper outside T-2 to T-8 that needs a change; a T-1 case that differs from section 5.

## 5. Tests

On the base plus T-1 only, the file does not collect: `probos.identity_departure` does not exist. So all 21 cases are red there, as one collection error, which is not 21 separate proofs. The three cases of `test_no_departure_changes_no_answer` are compatibility controls: they show that nothing else changes and detect no missing refusal.

| T-1 function | Cases | Pins |
|---|---|---|
| `test_the_departure_is_written_with_the_certificate` | 2 | unsigned and signed; the row, the memory, the certificate and slot that stay |
| `test_a_departure_that_cannot_be_written_leaves_no_certificate` | 1 | one transaction, on the signed path |
| `test_an_identity_is_transferred_once` | 1 | refused before the key signs; the ledger does not move |
| `test_two_transfers_at_once_leave_one` | 1 | the check is inside the unit |
| `test_a_restart_keeps_a_departure` | 1 | the load, the WARNING, the refusal after it |
| `test_a_certificate_older_than_the_record_stops_nobody` | 1 | an old database; its second certificate is issued on a clock the test sets, one second later, because the row's key holds the time |
| `test_a_departed_identity_gets_no_post_and_its_post_can_be_filled` | 1 | the identity is refused, not the slot |
| `test_a_certificate_is_not_read_before_its_departure_commits` | 1 | the audit read waits for the unit; a unit that fails shows nothing |
| `test_a_post_asked_for_while_a_transfer_commits_is_refused` | 1 | the check is inside the admitted unit; the post keeps its holder |
| `test_an_identity_born_here_is_not_imported` | 3 | departed, present, and a native DID under another uuid; the destination still accepts |
| `test_every_stop_seam_refuses_a_departed_identity` | 1 | all seams, the words, the counts, the list |
| `test_a_captains_order_stands_above_a_departure` | 1 | his order, his lift, no lift of a departure |
| `test_a_lift_over_a_departure_does_not_say_dispatch_is_restored` | 1 | the route's note, with a departure and without |
| `test_an_admission_finding_does_not_name_the_captain_for_a_departure` | 1 | the ticket's cause, twice, and the stop check's |
| `test_no_departure_changes_no_answer` | 3 | no source, nobody left, a stand-in |
| `test_a_transferred_crew_member_stops_acting_on_a_real_ship` | 1 | the whole chain on a booted runtime, and after a restart |

**Not covered:** a turn that is running at the moment of the transfer (section 2.1), a NATS bus, and an import with a native uuid under a foreign DID (refused by the same condition, not tested alone).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks of section 8. A function in Red goes red in at least one case. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/identity.py` | `if gone is not None:` | `if False:` | `test_an_identity_is_transferred_once`, `test_two_transfers_at_once_leave_one`, `test_a_restart_keeps_a_departure` |
| M2 | `src/probos/identity.py` | `self._writer.unit(departed)` | `self._writer.unit()` | `test_the_departure_is_written_with_the_certificate`, `test_an_identity_is_transferred_once`, `test_every_stop_seam_refuses_a_departed_identity` |
| M3 | `src/probos/identity.py` | `"INSERT INTO identity_departures "` | `"SELECT ?, ?, ?, ?, ? -- "` | `test_the_departure_is_written_with_the_certificate`, `test_a_departure_that_cannot_be_written_leaves_no_certificate`, `test_a_restart_keeps_a_departure` |
| M4 | `src/probos/identity.py` | `self._departures[row[0]] = IdentityDeparture(*row)` | `pass` | `test_a_restart_keeps_a_departure`, `test_a_transferred_crew_member_stops_acting_on_a_real_ship` |
| M5 | `src/probos/identity.py` | `if self._departures:` | `if False:` | `test_a_restart_keeps_a_departure` |
| M6 | `src/probos/identity.py` | `if left is not None:` | `if False:` | `test_a_departed_identity_gets_no_post_and_its_post_can_be_filled`, `test_a_post_asked_for_while_a_transfer_commits_is_refused` |
| M7 | `src/probos/identity.py` | `if cert.agent_uuid in self._uuid_cache or any(born.did == cert.did for born in self._uuid_cache.values()):` | `if False:` | `test_an_identity_born_here_is_not_imported` |
| M8 | `src/probos/identity.py` | `return self._departures.get(cert.did) if cert is not None else None` | `return next(iter(self._departures.values()))` | `test_the_departure_is_written_with_the_certificate`, `test_a_departed_identity_gets_no_post_and_its_post_can_be_filled`, `test_every_stop_seam_refuses_a_departed_identity` |
| M9 | `src/probos/identity.py` | ` if cert.did in self._departures}` | `}` | `test_the_departure_is_written_with_the_certificate`, `test_no_departure_changes_no_answer` |
| M10 | `src/probos/identity.py` | `departed_at=now, target_instance_did=target_instance_did,` | `departed_at=0.0, target_instance_did=target_instance_did,` | `test_the_departure_is_written_with_the_certificate`, `test_every_stop_seam_refuses_a_departed_identity` |
| M11 | `src/probos/agent_stop.py` | `if type(departure) is not IdentityDeparture:` | `if departure is None:` | `test_no_departure_changes_no_answer` |
| M12 | `src/probos/agent_stop.py` | `record = _transferred(agent_id, self._departures.departure_at(agent_id))` | `record = None` | `test_every_stop_seam_refuses_a_departed_identity`, `test_a_captains_order_stands_above_a_departure`, `test_a_transferred_crew_member_stops_acting_on_a_real_ship` |
| M13 | `src/probos/agent_stop.py` | `if record is None and self._departures is not None:` | `if self._departures is not None:` | `test_a_captains_order_stands_above_a_departure`, `test_no_departure_changes_no_answer` |
| M14 | `src/probos/agent_stop.py` | `records.setdefault(slot, record)` | `records[slot] = record` | `test_a_captains_order_stands_above_a_departure` |
| M15 | `src/probos/agent_stop.py` | `for slot, departure in self._departures.departed_slots().items():` | `for slot, departure in ():` | `test_every_stop_seam_refuses_a_departed_identity`, `test_a_transferred_crew_member_stops_acting_on_a_real_ship` |
| M16 | `src/probos/agent_stop.py` | `if record.issued_by == IDENTITY_TRANSFER:` | `if False:` | `test_a_captains_order_stands_above_a_departure`, `test_a_transferred_crew_member_stops_acting_on_a_real_ship` |
| M17 | `src/probos/agent_stop.py` | `f"Not delivered: the crew member at {self.agent_id} was transferred to another ship "` | `f"Not delivered: agent {self.agent_id} is stopped by the Captain's order "` | `test_every_stop_seam_refuses_a_departed_identity`, `test_a_transferred_crew_member_stops_acting_on_a_real_ship` |
| M18 | `src/probos/agent_stop.py` | `f"{callsign} was transferred to another ship ` | `f"{callsign} is stopped by the Captain's order ` | `test_every_stop_seam_refuses_a_departed_identity` |
| M19 | `src/probos/agent_stop.py` | `was transferred to {departure.target_instance_did} ` | `was transferred ` | `test_every_stop_seam_refuses_a_departed_identity`, `test_a_transferred_crew_member_stops_acting_on_a_real_ship` |
| M20 | `src/probos/runtime.py` | `departures=self.identity_registry,` | `departures=None,` | `test_a_transferred_crew_member_stops_acting_on_a_real_ship` |
| M21 | `src/probos/identity.py` | `any(born.did == cert.did for born in self._uuid_cache.values())` | `False` | `test_an_identity_born_here_is_not_imported` |
| M22 | `src/probos/identity.py` | `async with self._writer.read():  # AD-1383` | `async with contextlib.nullcontext():  # AD-1383` | `test_a_certificate_is_not_read_before_its_departure_commits` |
| M23 | `src/probos/identity.py` | `async with self._writer.unit(committed) as db:  # BF-885 a slot mapping` | `async with contextlib.nullcontext(self._db) as db:  # BF-885 a slot mapping` | `test_a_post_asked_for_while_a_transfer_commits_is_refused`, `test_a_departed_identity_gets_no_post_and_its_post_can_be_filled` |
| M24 | `src/probos/agent_stop.py` | `if standing is None or standing.issued_by != IDENTITY_TRANSFER:` | `if True:` | `test_a_lift_over_a_departure_does_not_say_dispatch_is_restored` |
| M25 | `src/probos/routers/agent_stop.py` | `lift_note(stops.stop_for(slot))` | `lift_note(None)` | `test_a_lift_over_a_departure_does_not_say_dispatch_is_restored` |
| M26 | `src/probos/admission/tickets.py` | `or an ancestor's is stopped ({stop_id}).` | `or an ancestor's is under the Captain's stop {stop_id}.` | `test_an_admission_finding_does_not_name_the_captain_for_a_departure` |
| M27 | `src/probos/admission/checks.py` | `is stopped ({record.stop_id}).` | `is under the Captain's stop {record.stop_id}.` | `test_an_admission_finding_does_not_name_the_captain_for_a_departure` |
| control | `src/probos/identity_departure.py` | `Nothing is ever deleted.` | `Nothing is deleted, ever.` | none |

M4, M12, M15 to M17, M19 and M20 name the test that boots two real ships; the others can run with `-k "not real_ship"`. M23 stands for a decision taken before the writer admits the call: moving the check itself is two edits, which one row cannot say.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 this slice | `test_ad1383_one_instance_acts` |
| G2 identity | `test_ad443_mobility`, `test_ad1196_did_key_binding`, `test_ad1196_identity_keys_api`, `test_bf885_identity_db_units`, `test_bf907_trust_identity`, `test_bf906_doctor_check`, `test_ad1346_identity_service`, `test_persistent_identity`, `test_agent_identity`, `test_ad479_federation_hardening` |
| G3 continuity | `test_ad1198_identity_continuity`, `test_ad1198_transfer_recheck`, `test_ad1198_peer_reset`, `test_ad1198_fork_resolution` |
| G4 two real nodes (slow) | `test_ad1198_identity_gate`, `test_ad1198_fork_recovery_gate`, `test_ad1198_peer_reset_gate`, `test_ad1198_cluster_harness_seams` |
| G5 the stop | what `-k "ad1343"` selects, and `test_bf908_crew_scope_token` |
| G6 the stop's other readers | what `-k "ad1346_admission"` selects, `test_ad1347_s1_agent_work`, `test_ad1347_s3_execution`, `test_bf1072_ward_room_cap_mentions_mode`, `test_bf989_guided_reminiscence_recall` |
| G7 censuses | `test_ad1256_store_registry`, `test_ad1265_backup_coverage`, `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1375_s1a_conclusions_and_census`, `test_bf925_guard_names`, `test_ad680_public_runtime_api`, `test_ad1195_eventlog_pair_freeze`, `test_ad1240_workspace_result_lifecycle`, `test_ad1315_protected_execution_authority` |
| G8 ledger | your ledger group |

**Census: what moves.**

| File | Why | Block |
|---|---|---|
| `docs/development/store-baseline.yaml` | it lists every table of `probos.identity` | U-5 |
| `tests/test_ad1196_did_key_binding.py` | `IDENTITY_TABLES` pins the tables of `identity.db` | T-2 |
| `tests/test_ad1198_identity_continuity.py` | it transfers one agent twice (`:553-554`) | T-3 |
| `tests/test_ad1198_identity_gate.py` | its cluster transfers node-1's first crew member twice (`:88-89`) | T-4 |
| `tests/test_bf885_identity_db_units.py` | it transfers one agent twice to make the second row fail (`:523`, `:530`) | T-5 |
| the cluster harness, its node program and its parent | `transfer` always took the first native crew member (`:197` of the node program); it now takes the first who has not left | T-6, T-7 |
| `tests/test_ad1198_peer_reset_gate.py` | it calls `cluster.transfer("node-1", "node-2")` twice (`:61`, `:85`) | T-8 |

**Census: what must not move, by reading.**

| Reader | Why |
|---|---|
| the store-write census of AD-1346 | one row for each file that holds a SQL write; `identity.py` has its row, and the new module holds no SQL |
| `test_ad1343_stop_seam_inventory` | no seam, no call of `issue_stop` or `lift_stop`, no `refusal` call is added outside `agent_stop.py`; U-6 asks `stop_for`, which it does not count |
| `test_ad1343_agent_stop` (`:801`) | it pins the lift's note without a departure, which is still `LIFT_NOTE` |
| `test_ad1346_admission_ticket_offers` (`:215`), `test_ad1346_admission_ticket_record` (`:380`, `:388`) | they write the old ticket text into findings of their own; no test compares the text that `tickets.py` or `checks.py` makes, only that it holds the ids |
| `architecture-baseline.yaml` | `AgentIdentityRegistry` has its size row already; `AgentStopService` stays under 500 lines and at 13 methods (limit 15); no connection, no task |
| the declaration of `identity.db` (`storage_declarations.py:162`) | it describes the companion tables of the key binding; the registry's own tables are in the baseline |
| `test_ad1198_transfer_recheck` (`:850`) | it compares two ships that both have the new table |
| `transfer_marks` | incoming certificates only; a departure is about an outgoing one |
| config facade, config reference, profiles, golden files | no setting |

**Repository checks:** `compileall`; `scripts/check_store_registry.py --check`; `scripts/check_architecture_principles.py --check`; `gen_ad_ledger.py --check` (C2).

## 8. Implementation

Every added line is ASCII except U-K2's heading, which repeats the file's own. `identity.py` and `runtime.py` are in `config/sealed_modules.yaml`: that list warns the ship's own builder and does not bind this one.

### U-1: new file `src/probos/identity_departure.py`

```python
"""AD-1383 (#1949): at most one instance holds the right to act as one crew identity.

THE INVARIANT. At any time at most one instance holds the right to act as a given sovereign identity (one agent DID).
Several bodies that one ship runs for one crew member are one instance writing to one self (AD-1342). Two ships, or a
ship and a restored copy of it, are two instances.

ACTING is what others would take as that person's own: a turn (a reply, a post, a duty or proactive cycle, a
consultation, a tool call, work it claims or delegates) with everything the turn writes (posts, memories, evidence for
trust), and an attestation by the ship's key that names that person.

WHAT IS ENFORCED (slice 1: the origin of a transfer):

1. The departure is one row of ``identity_departures`` in identity.db, written in the transaction that writes the
   outgoing transfer certificate (``AgentIdentityRegistry.issue_transfer_certificate``). No certificate leaves the ship
   without it, and a crash leaves both or neither.
2. A departed identity gets no second certificate, refused before the ship's key signs, and no post
   (``reassign_slot``). An identity born on this ship is not imported (``import_transfer_certificate``).
3. Every seam that asks for the Captain's stop refuses a departed identity, while the ship runs and after a restart:
   ``probos.agent_stop.AgentStopService`` reads the departures through ``DepartureRecord``.

The identity is refused, not its post: a slot that somebody else gets works again. Nothing is ever deleted.

WHAT IS NOT ENFORCED YET (slice 2): a restored copy of a ship's data, also one from before a transfer; detection at run
time of two instances that act as one identity; the Captain's alert. A turn that was running when the certificate was
issued may still finish and post, with its tool calls refused. A departure has no end yet: whoever builds the first
caller of a transfer gives the Captain a way to cancel one that was never delivered.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Protocol

#: ``StopRecord.issued_by`` of the refusal a departure makes; the Captain's own orders say ``captain``.
IDENTITY_TRANSFER: Final = "identity_transfer"


@dataclass(frozen=True, slots=True)
class IdentityDeparture:
    """One crew identity that was transferred away: a row of ``identity_departures``, its fields in column order."""

    did: str
    agent_uuid: str
    departed_at: float
    target_instance_did: str
    certificate_hash: str


class IdentityDeparted(ValueError):
    """The ship was asked to attest an identity that was transferred to another ship; nothing was signed or written."""


class DepartureRecord(Protocol):
    """What the stop service asks of the identity registry. Memory only; never raises."""

    def departure_at(self, slot_id: str) -> IdentityDeparture | None:
        """The departure of the identity that holds ``slot_id``, or None."""
        ...

    def departed_slots(self) -> dict[str, IdentityDeparture]:
        """Every slot whose identity was transferred away, with its departure."""
        ...
```

### U-2: `src/probos/identity.py` (thirteen blocks)

**1.** SEARCH:
```python
'Every agent is born once. Their identity is permanent. Their record is immutable.'
```
REPLACE:
```python
AD-1383: at most one instance acts as one crew identity. The invariant, and what enforces it, is in
probos.identity_departure.

'Every agent is born once. Their identity is permanent. Their record is immutable.'
```

**2.** SEARCH:
```python
from probos.identity_writer import IdentityWriter
```
REPLACE:
```python
from probos.identity_departure import IdentityDeparted, IdentityDeparture
from probos.identity_writer import IdentityWriter
```

**3.** SEARCH:
```sql
    PRIMARY KEY (did, transfer_timestamp, direction)
);
```
REPLACE:
```sql
    PRIMARY KEY (did, transfer_timestamp, direction)
);

-- AD-1383: the identities transferred away, each once; written with the outgoing certificate, never deleted.
CREATE TABLE IF NOT EXISTS identity_departures (
    did TEXT PRIMARY KEY,
    agent_uuid TEXT NOT NULL,
    departed_at REAL NOT NULL,
    target_instance_did TEXT NOT NULL,
    certificate_hash TEXT NOT NULL
);
```

**4.** SEARCH:
```python
        self._ledger_lock = asyncio.Lock()
```
REPLACE:
```python
        self._departures: dict[str, IdentityDeparture] = {}  # AD-1383: did -> its transfer away from this ship
        self._ledger_lock = asyncio.Lock()
```

**5.** SEARCH:
```python
            # AD-443b: Load foreign-chain snapshots.
```
REPLACE:
```python
            # AD-1383: Load the departures; a database written before this table has none.
            async with self._db.execute(
                "SELECT did, agent_uuid, departed_at, target_instance_did, certificate_hash FROM identity_departures"
            ) as cursor:
                async for row in cursor:
                    self._departures[row[0]] = IdentityDeparture(*row)
            if self._departures:
                logger.warning(
                    "AD-1383: %d crew member(s) were transferred to another ship and do not act on this one: %s",
                    len(self._departures), ", ".join(sorted(self._departures)),
                )

            # AD-443b: Load foreign-chain snapshots.
```

**6.** SEARCH:
```python
        Rejects foreign UUIDs (re-transfer is a v2 concern).
```
REPLACE:
```python
        Rejects foreign UUIDs (re-transfer is a v2 concern).

        AD-1383: from here on the identity does not act on this ship. Its
        departure commits with the certificate, or neither does; a second
        transfer raises IdentityDeparted before anything is signed.
```

**7.** SEARCH:
```python
        xfer.certificate_hash = xfer.compute_hash()
```
REPLACE:
```python
        xfer.certificate_hash = xfer.compute_hash()
        departure = IdentityDeparture(
            did=xfer.did, agent_uuid=xfer.agent_uuid, departed_at=now, target_instance_did=target_instance_did,
            certificate_hash=xfer.certificate_hash,
        )

        def departed() -> None:  # AD-1383 the departure is held once it has committed with the certificate
            self._departures[departure.did] = departure
```

**8.** SEARCH:
```python
            async with self._writer.unit() as db:  # BF-885 its block, its signature and its row: all or none
```
REPLACE:
```python
            async with self._writer.unit(departed) as db:  # BF-885 its block, its signature, its row and (AD-1383) its departure: all or none
                gone = self._departures.get(cert.did)  # AD-1383 read once admitted, as committed, and before the key signs
                if gone is not None:
                    raise IdentityDeparted(
                        f"Cannot issue transfer certificate: {cert.did} was transferred to {gone.target_instance_did} "
                        f"(certificate {gone.certificate_hash}) and no longer acts on this ship"
                    )
```

**9.** SEARCH:
```python
                        json.dumps(xfer.to_verifiable_credential()),
                    ),
                )
```
REPLACE:
```python
                        json.dumps(xfer.to_verifiable_credential()),
                    ),
                )
                await db.execute(  # AD-1383 the primary key refuses a second departure too
                    "INSERT INTO identity_departures "
                    "(did, agent_uuid, departed_at, target_instance_did, certificate_hash) VALUES (?, ?, ?, ?, ?)",
                    (
                        departure.did, departure.agent_uuid, departure.departed_at,
                        departure.target_instance_did, departure.certificate_hash,
                    ),
                )
```

**10.** SEARCH:
```python
        def judged() -> AgentBirthCertificate:  # BF-885 A-1 run inside the import's unit once admitted: the origin chain as committed
```
REPLACE:
```python
        def judged() -> AgentBirthCertificate:  # BF-885 A-1 run inside the import's unit once admitted: the origin chain as committed
            # AD-1383 one person has one record: here it is the birth certificate, whichever of the two names says so
            if cert.agent_uuid in self._uuid_cache or any(born.did == cert.did for born in self._uuid_cache.values()):
                logger.warning(
                    "AD-1383: transfer certificate rejected: %s was born on this ship; cert not imported", cert.did,
                )
                raise _Refused(f"Certificate subject {cert.did} was born on this ship and is not imported")
```

**11.** SEARCH:
```python
        async with self._writer.unit(committed) as db:  # BF-885 a slot mapping is one unit: nothing else commits or rolls back with it
            await db.execute(
                "INSERT OR REPLACE INTO slot_mappings (slot_id, agent_uuid) VALUES (?, ?)",
                (new_slot_id, agent_uuid),
            )
```
REPLACE:
```python
        try:
            async with self._writer.unit(committed) as db:  # BF-885 a slot mapping is one unit: nothing else commits or rolls back with it
                left = self._departures.get(cert.did)  # AD-1383 read once admitted: a transfer may have committed while this call waited
                if left is not None:
                    raise _Refused(f"{cert.did} was transferred to {left.target_instance_did} and gets no post here")
                await db.execute(
                    "INSERT OR REPLACE INTO slot_mappings (slot_id, agent_uuid) VALUES (?, ?)",
                    (new_slot_id, agent_uuid),
                )
        except _Refused as refused:  # AD-1383 rolled back: no mapping written, and the slot's holder in memory stays
            return False, str(refused)
```

**12.** SEARCH:
```python
    async def forget_foreign_chain(self, origin_ship_did: str) -> int:
```
REPLACE:
```python
    def departure_of(self, did: str) -> IdentityDeparture | None:
        """AD-1383: ``did``'s transfer away from this ship, or None. Memory only, as committed."""
        return self._departures.get(did)

    def departure_at(self, slot_id: str) -> IdentityDeparture | None:
        """AD-1383: the departure of the identity that holds ``slot_id``, or None. Read at every stop seam: memory only."""
        if not self._departures:
            return None
        cert = self._slot_cache.get(slot_id)
        return self._departures.get(cert.did) if cert is not None else None

    def departed_slots(self) -> dict[str, IdentityDeparture]:
        """AD-1383: every slot whose identity was transferred away and that nobody else holds yet."""
        return {slot: self._departures[cert.did] for slot, cert in self._slot_cache.items() if cert.did in self._departures}

    async def forget_foreign_chain(self, origin_ship_did: str) -> int:
```

**13.** SEARCH:
```python
        Read-only audit accessor. Returns dict form suitable for HXI rendering.
        """
        if not self._db:
            return []
        out: list[dict[str, Any]] = []
        async with self._db.execute(
            "SELECT did, transfer_timestamp, direction, certificate_hash, "
            "certificate_vc_json FROM transfer_certificates WHERE did = ? "
            "ORDER BY transfer_timestamp ASC",
            (agent_did,),
        ) as cursor:
            async for row in cursor:
                out.append({
                    "did": row[0],
                    "transfer_timestamp": row[1],
                    "direction": row[2],
                    "certificate_hash": row[3],
                    "credential": json.loads(row[4]),
                })
        return out
```
REPLACE:
```python
        Read-only audit accessor. Returns dict form suitable for HXI rendering.
        AD-1383: read as export_chain reads, under the writer's read guard, so
        an outgoing certificate is never shown before its departure has
        committed; refused (``IdentityUnitUnsettled``) as a unit is.
        """
        if not self._db:
            return []
        out: list[dict[str, Any]] = []
        async with self._writer.read():  # AD-1383 no unit has a statement pending while the certificates are read
            async with self._db.execute(
                "SELECT did, transfer_timestamp, direction, certificate_hash, "
                "certificate_vc_json FROM transfer_certificates WHERE did = ? "
                "ORDER BY transfer_timestamp ASC",
                (agent_did,),
            ) as cursor:
                async for row in cursor:
                    out.append({
                        "did": row[0],
                        "transfer_timestamp": row[1],
                        "direction": row[2],
                        "certificate_hash": row[3],
                        "credential": json.loads(row[4]),
                    })
        return out
```

### U-3: `src/probos/agent_stop.py` (ten blocks)

**1.** SEARCH:
```python
The EventLog is told of each order and lift, best effort: the store is authoritative.
```
REPLACE:
```python
AD-1383: the seams get the same answer for a crew member who was transferred to another
ship. That is no order: ``issued_by`` is ``identity_transfer``, the record is the identity
registry's (``probos.identity_departure``), nothing is written here and nobody lifts it here.
A Captain's order for the same agent comes first while it stands.

The EventLog is told of each order and lift, best effort: the store is authoritative.
```

**2.** SEARCH:
```python
from probos.tools.protocol import ToolResult
```
REPLACE:
```python
from probos.identity_departure import IDENTITY_TRANSFER, DepartureRecord, IdentityDeparture
from probos.tools.protocol import ToolResult
```

**3.** SEARCH:
```python
        """What a sender is told. Names the order, never the Captain's reason."""
```
REPLACE:
```python
        """What a sender is told. Names the order, never the Captain's reason."""
        if self.issued_by == IDENTITY_TRANSFER:  # AD-1383: a departure, not an order
            return (
                f"Not delivered: the crew member at {self.agent_id} was transferred to another ship "
                f"({self.stop_id}, since {_utc(self.issued_at)}) and no longer acts on this one. Nothing was started "
                "and nothing is queued for later."
            )
```

**4.** SEARCH:
```python
        """One line for a thread that addressed the stopped agent: the order and its start, never the reason."""
```
REPLACE:
```python
        """One line for a thread that addressed the stopped agent: the order and its start, never the reason."""
        if self.issued_by == IDENTITY_TRANSFER:  # AD-1383: a departure, not an order
            return (
                f"{callsign} was transferred to another ship ({self.stop_id}, since {_utc(self.issued_at)}) and no "
                "longer acts on this one. New messages here are not delivered to them; "
                "a reply already in progress may still post."
            )
```

**5.** SEARCH:
```python
@dataclass(frozen=True, slots=True)
class StopIssued:
```
REPLACE:
```python
def _transferred(agent_id: str, departure: object) -> StopRecord | None:
    """AD-1383: the refusal for a slot whose identity was transferred away; None for anything but a real departure."""
    if type(departure) is not IdentityDeparture:
        return None
    return StopRecord(
        stop_id=f"transfer-{departure.certificate_hash[:16]}",
        agent_id=agent_id,
        reason=(
            f"{departure.did} was transferred to {departure.target_instance_did} "
            f"(certificate {departure.certificate_hash})"
        ),
        issued_by=IDENTITY_TRANSFER,
        issued_at=departure.departed_at,
    )


def lift_note(standing: StopRecord | None) -> str:
    """What the Captain is told with a lift. ``standing`` is what refuses the agent after it; AD-1383: a departure still does."""
    if standing is None or standing.issued_by != IDENTITY_TRANSFER:
        return LIFT_NOTE
    return (
        "The Captain's order is lifted, but dispatch is not restored: this crew member was transferred to another ship "
        "and no longer acts on this one. Work refused while the agent was stopped is not replayed; "
        "refused_while_stopped counts it by seam since the last start."
    )


@dataclass(frozen=True, slots=True)
class StopIssued:
```

**6.** SEARCH:
```python
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._data_dir = Path(data_dir)
```
REPLACE:
```python
        clock: Callable[[], float] = time.time,
        departures: DepartureRecord | None = None,
    ) -> None:
        self._departures = departures  # AD-1383: who was transferred away; None answers as before
        self._data_dir = Path(data_dir)
```

**7.** SEARCH:
```python
        """The order in force for ``agent_id``, or None. Memory only."""
        if type(agent_id) is not str:
            return None
        return self._active.get(agent_id)
```
REPLACE:
```python
        """The order in force for ``agent_id``, else its departure (AD-1383), or None. Memory only."""
        if type(agent_id) is not str:
            return None
        record = self._active.get(agent_id)
        if record is None and self._departures is not None:
            record = _transferred(agent_id, self._departures.departure_at(agent_id))
        return record
```

**8.** SEARCH:
```python
            "AD-1343: refused %s work for %s under the Captain's stop %s (%d at this seam)",
            seam, agent_id, record.stop_id, counts[seam],
```
REPLACE:
```python
            "AD-1343: refused %s work for %s under %s %s (%d at this seam)",
            seam, agent_id,
            "its departure" if record.issued_by == IDENTITY_TRANSFER else "the Captain's stop",
            record.stop_id, counts[seam],
```

**9.** SEARCH:
```python
        """Every order in force, oldest first."""
        return tuple(sorted(self._active.values(), key=lambda record: record.issued_at))
```
REPLACE:
```python
        """Every order in force and every departure without one (AD-1383), oldest first."""
        records = dict(self._active)
        if self._departures is not None:
            for slot, departure in self._departures.departed_slots().items():
                record = _transferred(slot, departure)
                if record is not None:
                    records.setdefault(slot, record)
        return tuple(sorted(records.values(), key=lambda record: record.issued_at))
```

**10.** SEARCH:
```python
            if record is None:
                raise StopNotFound(agent_id)
```
REPLACE:
```python
            if record is None:
                raise StopNotFound(agent_id)
            if record.issued_by == IDENTITY_TRANSFER:  # AD-1383: lifting it would let two instances act as one person
                raise ValueError(
                    f"AD-1383: {agent_id} is not under the Captain's stop: its identity was transferred to another "
                    "ship, and that is not lifted here"
                )
```

### U-4: `src/probos/runtime.py` (one block)

SEARCH:
```python
        self.agent_stops = AgentStopService(data_dir=self._data_dir, event_log=self.event_log)
```
REPLACE:
```python
        # AD-1383: it also refuses a crew member who was transferred away, from the registry that Phase 1 started.
        self.agent_stops = AgentStopService(
            data_dir=self._data_dir, event_log=self.event_log, departures=self.identity_registry,
        )
```

### U-5: `docs/development/store-baseline.yaml` (one block; what its generator writes)

SEARCH:
```yaml
  - foreign_chains
  - identity_ledger
```
REPLACE:
```yaml
  - foreign_chains
  - identity_departures
  - identity_ledger
```

### U-6: `src/probos/routers/agent_stop.py` (two blocks: the lift's note follows what still refuses the agent)

**1.** SEARCH:
```python
from probos.agent_stop import LIFT_NOTE, S1_SCOPE, AgentStopService, StopNotFound
```
REPLACE:
```python
from probos.agent_stop import S1_SCOPE, AgentStopService, StopNotFound, lift_note
```

**2.** SEARCH:
```python
        "note": LIFT_NOTE,
```
REPLACE:
```python
        "note": lift_note(stops.stop_for(slot)),  # AD-1383: a departure under the order still refuses the agent
```

### U-7: `src/probos/admission/tickets.py` (one block: the id says which it is, an order or a departure)

SEARCH:
```python
    """Why a ticket is revoked: the Captain's stop by its order's id, or its issuer; never the Captain's reason."""
    if stop_id:
        return f"Ticket {ticket_id} is revoked: its principal or an ancestor's is under the Captain's stop {stop_id}."
```
REPLACE:
```python
    """Why a ticket is revoked: a stop or (AD-1383) a departure, by its id, or its issuer; never the Captain's reason."""
    if stop_id:
        return f"Ticket {ticket_id} is revoked: its principal or an ancestor's is stopped ({stop_id})."
```

### U-8: `src/probos/admission/checks.py` (one block: the same)

SEARCH:
```python
    cause = f"Agent {record.agent_id} is under the Captain's stop {record.stop_id}."
```
REPLACE:
```python
    cause = f"Agent {record.agent_id} is stopped ({record.stop_id})."  # AD-1383: by an order or by a departure, as the id says
```

### T-1: new file `tests/test_ad1383_one_instance_acts.py`

```python
"""AD-1383 slice 1 (#1949): a crew identity that was transferred to another ship no longer acts at its origin.

The registry, its identity.db, the key binding and the stop service are the real ones, on ``tmp_path``; keys live in a
stand-in keyring. The last test boots two real ships, one after the other, on one data directory. Nothing in production
issues a transfer yet, so the tests call ``issue_transfer_certificate`` themselves.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.admission.checks import check_agent_stop
from probos.admission.tickets import TicketBudget, TicketRegistry, TicketScope
from probos.agent_stop import (
    CAPTAIN,
    LIFT_NOTE,
    SEAM_AGENTIC_RUN,
    SEAM_INTENT,
    SEAM_TOOL,
    SEAMS,
    STOP_METADATA_KEY,
    STOP_REASON_CODE,
    StopRecord,
    active_stop,
    standing_stop,
)
from probos.api import create_app
from probos.config import AuthConfig, SystemConfig
from probos.identity import generate_ship_did
from probos.identity_departure import IDENTITY_TRANSFER, IdentityDeparted, IdentityDeparture
from probos.mobility import TransferCertificate
from tests.test_ad1196_did_key_binding import _armed, _birth, _DuckKeyring, _FailingFactory, _registry
from tests.test_ad1198_peer_reset import _joined
from tests.test_ad1343_agent_stop import STOPS, TOKEN, UNKNOWN_TOOL, _bearer, _client, _service
from tests.test_ad1343_stop_crossing import _calling, _count_llm_requests_for_the_dm, _crew, _send, _ship
from tests.test_bf885_identity_db_units import _rows, _SharedFactory

SHIP_B = generate_ship_did("ship-b")
SHIP_C = generate_ship_did("ship-c")
ALPHA, BRAVO = "slot-Alpha", "slot-Bravo"  # the slots ``_birth`` gives them
_DEPARTED = "SELECT did, agent_uuid, departed_at, target_instance_did, certificate_hash FROM identity_departures"
_OUTGOING = "SELECT certificate_hash FROM transfer_certificates WHERE direction = 'outgoing'"
_FOREIGN = "SELECT did FROM foreign_birth_certificates"
_AWAY = "transferred to another ship"


def _departure(xfer: TransferCertificate) -> IdentityDeparture:
    """The departure that ``xfer`` makes at its origin."""
    return IdentityDeparture(
        xfer.did, xfer.agent_uuid, xfer.transfer_timestamp, xfer.target_instance_did, xfer.certificate_hash,
    )


def _warned(caplog: Any) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING and "AD-1383" in r.getMessage()]


@pytest.mark.parametrize("signed", [False, True])
async def test_the_departure_is_written_with_the_certificate(tmp_path: Path, signed: bool) -> None:
    async with contextlib.AsyncExitStack() as stack:
        if signed:
            registry, _ = await stack.enter_async_context(_armed(tmp_path / "a", _DuckKeyring()))
        else:
            registry = await stack.enter_async_context(_registry(tmp_path / "a"))
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        before = (registry.departure_of(alpha.did), registry.departure_at(ALPHA), registry.departed_slots())
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        left = _departure(xfer)
        assert (registry.departure_of(alpha.did), registry.departure_at(ALPHA)) == (left, left)
        assert registry.departed_slots() == {ALPHA: left}
        assert (registry.departure_of(bravo.did), registry.departure_at(BRAVO)) == (None, None)
        assert registry.departure_at("a slot nobody holds") is None
        kept = registry.get_by_slot(ALPHA)
        assert kept is not None and kept.did == alpha.did  # the certificate and its slot stay
    assert before == (None, None, {})
    assert xfer.target_instance_did == SHIP_B
    db_path = tmp_path / "a" / "identity.db"
    assert _rows(db_path, _DEPARTED) == [
        (alpha.did, alpha.agent_uuid, xfer.transfer_timestamp, SHIP_B, xfer.certificate_hash),
    ]
    assert _rows(db_path, _OUTGOING) == [(xfer.certificate_hash,)]


async def test_a_departure_that_cannot_be_written_leaves_no_certificate(tmp_path: Path) -> None:
    factory = _FailingFactory("INSERT INTO identity_departures")
    db_path = tmp_path / "a" / "identity.db"
    async with _armed(tmp_path / "a", _DuckKeyring(), connection_factory=factory) as (registry, _):
        alpha = await _birth(registry, "Alpha")
        chain = await registry.export_chain()
        factory.arm()
        with pytest.raises(sqlite3.OperationalError, match="injected write failure"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert registry.departure_of(alpha.did) is None and registry.departed_slots() == {}
        assert await registry.export_chain() == chain  # no block and no signature
        assert _rows(db_path, _OUTGOING) == [] and _rows(db_path, _DEPARTED) == []
        assert factory.connection is not None
        factory.connection.armed = False
        retried = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert registry.departure_of(alpha.did) == _departure(retried)
    assert _rows(db_path, _OUTGOING) == [(retried.certificate_hash,)]


async def test_an_identity_is_transferred_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _armed(tmp_path / "a", _DuckKeyring()) as (registry, binding):
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        first = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        chain = await registry.export_chain()
        signatures: list[str] = []
        real_sign = binding.sign_record_locked

        async def counted(credential: dict[str, Any], **kwargs: Any) -> Any:
            signatures.append("signed")
            return await real_sign(credential, **kwargs)

        monkeypatch.setattr(binding, "sign_record_locked", counted)
        for target in (SHIP_C, SHIP_B):  # another ship, and the same one again
            with pytest.raises(IdentityDeparted, match=f"was transferred to {SHIP_B}"):
                await registry.issue_transfer_certificate(alpha.agent_uuid, target)
        assert signatures == []  # refused before the ship's key signs
        assert await registry.export_chain() == chain
        assert registry.departure_of(alpha.did) == _departure(first)
        await registry.issue_transfer_certificate(bravo.agent_uuid, SHIP_C)  # control: another identity is signed and leaves
        assert len(signatures) == 1
    assert len(_rows(tmp_path / "a" / "identity.db", _OUTGOING)) == 2


async def test_two_transfers_at_once_leave_one(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry:
        alpha = await _birth(registry, "Alpha")
        outcomes = await asyncio.gather(
            registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B),
            registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_C),
            return_exceptions=True,
        )
        assert sorted(type(outcome).__name__ for outcome in outcomes) == ["IdentityDeparted", "TransferCertificate"]
        (issued,) = [outcome for outcome in outcomes if isinstance(outcome, TransferCertificate)]
        assert registry.departure_of(alpha.did) == _departure(issued)
    assert _rows(tmp_path / "a" / "identity.db", _OUTGOING) == [(issued.certificate_hash,)]


async def test_a_restart_keeps_a_departure(tmp_path: Path, caplog: Any) -> None:
    caplog.set_level(logging.WARNING, logger="probos.identity")
    async with _registry(tmp_path / "a") as registry:
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    assert _warned(caplog) == []  # nobody was away when the ship first started
    async with _registry(tmp_path / "a") as again:
        assert again.departed_slots() == {ALPHA: _departure(xfer)}
        assert again.departure_at(ALPHA) == _departure(xfer) and again.departure_at(BRAVO) is None
        with pytest.raises(IdentityDeparted):
            await again.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)
        assert again.departure_of(bravo.did) is None
    assert _warned(caplog) == [
        f"AD-1383: 1 crew member(s) were transferred to another ship and do not act on this one: {alpha.did}",
    ]


async def test_a_certificate_older_than_the_record_stops_nobody(
    tmp_path: Path, caplog: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.WARNING, logger="probos.identity")
    async with _registry(tmp_path / "a") as registry:
        alpha = await _birth(registry, "Alpha")
        old = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        async with vars(registry)["_writer"].unit() as db:  # what the code before AD-1383 left: the certificate, no table
            await db.execute("DROP TABLE identity_departures")
    async with _registry(tmp_path / "a") as again:
        assert _rows(tmp_path / "a" / "identity.db", _OUTGOING) == [(old.certificate_hash,)]  # premise
        assert again.departure_of(alpha.did) is None and again.departed_slots() == {}
        with monkeypatch.context() as patched:  # the row's key holds the time: a second later, whatever the real clock's tick
            patched.setattr("probos.identity.time", SimpleNamespace(time=lambda: old.transfer_timestamp + 1.0))
            xfer = await again.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)  # the table is there again, and is used
        assert xfer.transfer_timestamp > old.transfer_timestamp  # premise: one identity, two certificates, two keys
        assert again.departure_at(ALPHA) == _departure(xfer)
    assert _warned(caplog) == []


async def test_a_departed_identity_gets_no_post_and_its_post_can_be_filled(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry:
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        refused, why = await registry.reassign_slot(alpha.agent_uuid, "slot-New")
        assert refused is False and alpha.did in why and SHIP_B in why
        assert registry.get_by_slot("slot-New") is None
        assert registry.departure_at(ALPHA) is not None  # premise: the post is empty in effect
        filled, message = await registry.reassign_slot(bravo.agent_uuid, ALPHA)
        assert filled is True, message
        assert registry.departure_at(ALPHA) is None and registry.departed_slots() == {}  # the identity left, not the post
        assert registry.departure_of(alpha.did) is not None


async def test_a_certificate_is_not_read_before_its_departure_commits(tmp_path: Path) -> None:
    factory = _SharedFactory()
    async with _registry(tmp_path / "a", connection_factory=factory) as registry:
        alpha = await _birth(registry, "Alpha")
        gate = factory.shared.hold = asyncio.Event()
        factory.shared.fail_held = True  # the transfer's COMMIT waits for the gate, then fails: its rows are rolled back
        leaving = asyncio.create_task(registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B))
        reading: asyncio.Task[list[dict[str, Any]]] | None = None
        try:
            await asyncio.wait_for(factory.held.wait(), 5)  # the certificate and its departure are written, not committed
            reading = asyncio.create_task(registry.get_transfer_certificates_for(alpha.did))
            await asyncio.wait({reading}, timeout=0.3)
            waited = not reading.done()
        finally:
            gate.set()
            await _joined(leaving, reading)
        assert isinstance(leaving.exception(), sqlite3.OperationalError), "premise: the transfer did not commit"
        assert (waited, reading.result()) == (True, [])  # a certificate without its departure is never shown
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        stored = await registry.get_transfer_certificates_for(alpha.did)
    assert [(row["direction"], row["certificate_hash"]) for row in stored] == [("outgoing", xfer.certificate_hash)]


async def test_a_post_asked_for_while_a_transfer_commits_is_refused(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry:
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        async with vars(registry)["_writer"].read():  # the writer is busy: both calls wait for it, the transfer first
            leaving = asyncio.create_task(registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B))
            posting = asyncio.create_task(registry.reassign_slot(alpha.agent_uuid, BRAVO))
            await asyncio.wait({leaving, posting}, timeout=0.3)
            early = (leaving.done(), posting.done(), registry.departure_of(alpha.did))
        await _joined(leaving, posting)
        assert early == (False, False, None), "premise: the post was asked for before the departure committed"
        assert leaving.result().target_instance_did == SHIP_B
        assert posting.result() == (False, f"{alpha.did} was transferred to {SHIP_B} and gets no post here")
        held = registry.get_by_slot(BRAVO)
        assert held is not None and held.did == bravo.did and registry.departure_at(BRAVO) is None
    mapped = _rows(tmp_path / "a" / "identity.db", f"SELECT agent_uuid FROM slot_mappings WHERE slot_id = '{BRAVO}'")
    assert mapped == [(bravo.agent_uuid,)]


@pytest.mark.parametrize("who", ["departed", "present", "renumbered"])
async def test_an_identity_born_here_is_not_imported(tmp_path: Path, who: str) -> None:
    async with _registry(tmp_path / "a") as home, _registry(tmp_path / "b", instance_id="ship-b") as away:
        alpha, bravo = await _birth(home, "Alpha"), await _birth(home, "Bravo")
        cert = await home.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        if who != "departed":  # a certificate that this ship never issued, for somebody who is here
            number = bravo.agent_uuid if who == "present" else "a uuid that is not the DID's"
            cert = TransferCertificate.from_dict(
                {**cert.to_dict(), "did": bravo.did, "agent_uuid": number, "callsign": "Bravo"},
            )
            cert.certificate_hash = cert.compute_hash()
        chain = await home.export_chain()
        assert (await home.import_chain(chain))[0], "premise: only the birth stands in the way"
        accepted, why = await home.import_transfer_certificate(cert)
        assert (accepted, why) == (False, f"Certificate subject {cert.did} was born on this ship and is not imported")
        assert (home.departure_of(alpha.did) is None, home.departure_of(bravo.did)) == (False, None)  # no departure ends
        assert (await away.import_chain(chain))[0] and (await away.import_transfer_certificate(cert))[0]  # control
        assert (await away.reassign_slot(cert.agent_uuid, "slot-Guest"))[0]
        assert away.departure_at("slot-Guest") is None  # the destination has the person, and she acts there
    assert _rows(tmp_path / "a" / "identity.db", _FOREIGN) == []


async def test_every_stop_seam_refuses_a_departed_identity(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry, _service(tmp_path / "stops", departures=registry) as stops:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
        assert active_stop(stops, ALPHA, SEAM_INTENT) is None  # premise
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        record = standing_stop(stops, ALPHA)
        assert type(record) is StopRecord
        assert (record.agent_id, record.issued_by, record.issued_at) == (ALPHA, IDENTITY_TRANSFER, xfer.transfer_timestamp)
        assert record.reason == f"{alpha.did} was transferred to {SHIP_B} (certificate {xfer.certificate_hash})"
        assert [active_stop(stops, ALPHA, seam) for seam in sorted(SEAMS)] == [record] * len(SEAMS)
        assert stops.refused_counts(record.stop_id) == dict.fromkeys(SEAMS, 1)
        for text in (record.sender_text(), record.notice("Alpha")):
            assert _AWAY in text and record.stop_id in text
            assert "Captain" not in text and "lifted" not in text and SHIP_B not in text
        assert record.sender_detail()["code"] == STOP_REASON_CODE
        assert stops.active() == (record,)
        assert active_stop(stops, BRAVO, SEAM_INTENT) is None and standing_stop(stops, BRAVO) is None


async def test_a_captains_order_stands_above_a_departure(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry, _service(tmp_path / "stops", departures=registry) as stops:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        left = stops.stop_for(ALPHA)
        assert left is not None and left.issued_by == IDENTITY_TRANSFER  # premise
        order = (await stops.issue_stop(ALPHA, reason="the Captain's own reason")).record
        other = (await stops.issue_stop(BRAVO, reason="another order")).record
        assert order.issued_by == CAPTAIN and stops.stop_for(ALPHA) == order and stops.stop_for(BRAVO) == other
        assert sorted(record.stop_id for record in stops.active()) == sorted([order.stop_id, other.stop_id])
        assert (await stops.lift_stop(ALPHA, reason="lifted")).record == order
        assert stops.stop_for(ALPHA) == left  # she is still on the other ship
        with pytest.raises(ValueError, match=_AWAY):
            await stops.lift_stop(ALPHA, reason="lifted again")
        assert stops.stop_for(ALPHA) == left
        await stops.lift_stop(BRAVO, reason="lifted")
        assert stops.stop_for(BRAVO) is None


async def test_a_lift_over_a_departure_does_not_say_dispatch_is_restored(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry, _service(tmp_path / "stops", departures=registry) as stops:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        runtime = SimpleNamespace(
            agent_stops=stops, config=SystemConfig(auth=AuthConfig(crew_scope_token=TOKEN)), identity_registry=registry,
        )
        notes: dict[str, str] = {}
        async with _client(runtime) as client:
            for slot in (ALPHA, BRAVO):
                await stops.issue_stop(slot, reason="an order")
                lifted = await client.post(f"{STOPS}/{slot}/lift", json={"reason": "x"}, headers=_bearer())
                assert lifted.status_code == 200, lifted.text
                notes[slot] = lifted.json()["note"]
        assert stops.stop_for(ALPHA) is not None and stops.stop_for(BRAVO) is None  # premise: only the departure remains
    assert _AWAY in notes[ALPHA] and "Dispatch is restored" not in notes[ALPHA]
    assert notes[BRAVO] == LIFT_NOTE


async def test_an_admission_finding_does_not_name_the_captain_for_a_departure(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry, _service(tmp_path / "stops", departures=registry) as stops:
        alpha = await _birth(registry, "Alpha")
        tickets = TicketRegistry(stops, max_depth=1)
        ticket = tickets.issue(
            principal_key=ALPHA, work_kind="agentic_run", seam=SEAM_AGENTIC_RUN,
            scope=TicketScope(frozenset({SEAM_TOOL})), budget=TicketBudget(),
        ).ticket
        assert ticket is not None and tickets.check(ticket, effect=SEAM_TOOL).code == "ticket_live"  # premise
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        left = stops.stop_for(ALPHA)
        assert left is not None and left.issued_by == IDENTITY_TRANSFER  # premise
        found = [tickets.check(ticket, effect=SEAM_TOOL) for _ in range(2)]  # the departure itself, then the ticket's own mark
        principal: Any = SimpleNamespace(ref=SimpleNamespace(slot_id=ALPHA))
        verdict = check_agent_stop(principal, stops)
    assert [(finding.code, finding.stop_id) for finding in found] == [("ticket_revoked", left.stop_id)] * 2
    assert verdict is not None and verdict.stop_id == left.stop_id
    for cause in (found[0].cause, found[1].cause, verdict.cause):
        assert left.stop_id in cause and "Captain" not in cause


@pytest.mark.parametrize("source", ["none", "nobody left", "a stand-in"])
async def test_no_departure_changes_no_answer(tmp_path: Path, source: str) -> None:
    async with _registry(tmp_path / "a") as registry:
        await _birth(registry, "Alpha")
        departures: Any = {"none": None, "nobody left": registry, "a stand-in": MagicMock()}[source]
        async with _service(tmp_path / "stops", departures=departures) as stops:
            assert stops.stop_for(ALPHA) is None and stops.active() == ()
            assert active_stop(stops, ALPHA, SEAM_INTENT) is None
            order = (await stops.issue_stop(ALPHA, reason="an order")).record
            assert stops.stop_for(ALPHA) == order and stops.active() == (order,)
            assert "stopped by the Captain's order" in order.sender_text()
            assert "stopped by the Captain's order" in order.notice("Alpha")
            await stops.lift_stop(ALPHA, reason="lifted")
            assert stops.stop_for(ALPHA) is None and stops.active() == ()


async def test_a_transferred_crew_member_stops_acting_on_a_real_ship(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _ship(tmp_path / "data") as rt:
        monkeypatch.setattr(rt.config.auth, "crew_scope_token", TOKEN)
        crew = _crew(rt)
        other = _crew(rt, not_this=crew.id)
        assert rt.identity_registry is not None
        born = rt.identity_registry.get_by_slot(crew.id)
        assert born is not None and rt.agent_stops.stop_for(crew.id) is None  # premise
        reached = _count_llm_requests_for_the_dm(rt, monkeypatch)
        await _send(rt, crew.id)
        assert reached, "premise: before the transfer her DM reaches the model"
        reached.clear()

        await rt.identity_registry.issue_transfer_certificate(born.agent_uuid, SHIP_B)

        refused = await _send(rt, crew.id)
        assert refused is not None and refused.success is False and _AWAY in str(refused.error)
        tool = await rt.tool_registry.check_and_invoke(crew.id, UNKNOWN_TOOL, {})
        assert _AWAY in str(tool.error)
        assert reached == []  # no model call was made for her
        async with _calling(create_app(rt)) as client:
            listed = await client.get(STOPS, headers=_bearer())
            lifted = await client.post(f"{STOPS}/{crew.id}/lift", json={"reason": "x"}, headers=_bearer())
        assert listed.status_code == 200, listed.text
        (shown,) = listed.json()["stops"]
        assert (shown["agent_id"], shown["issued_by"]) == (crew.id, IDENTITY_TRANSFER)
        assert born.did in shown["reason"] and SHIP_B in shown["reason"]
        assert lifted.status_code == 422 and _AWAY in lifted.json()["detail"]
        beside = await _send(rt, other.id)
        assert beside is not None and STOP_METADATA_KEY not in (beside.metadata or {})  # nobody else is refused

    async with _ship(tmp_path / "data") as rt2:
        assert rt2.identity_registry is not None and rt2.registry.get(crew.id) is not None  # premise: the slot is manned
        kept = rt2.identity_registry.get_by_slot(crew.id)
        assert kept is not None and kept.did == born.did  # her record stays
        reached2 = _count_llm_requests_for_the_dm(rt2, monkeypatch)
        again = await _send(rt2, crew.id)
        assert again is not None and again.success is False and _AWAY in str(again.error)
        assert reached2 == []
        assert rt2.agent_stops.stop_for(other.id) is None
```

### T-2: `tests/test_ad1196_did_key_binding.py` (one block)

SEARCH:
```python
    "identity_ledger", "ship_birth_certificate", "slot_mappings", "transfer_certificates",
```
REPLACE:
```python
    "identity_departures",  # AD-1383: in every identity.db, armed or not
    "identity_ledger", "ship_birth_certificate", "slot_mappings", "transfer_certificates",
```

### T-3: `tests/test_ad1198_identity_continuity.py` (four blocks: an identity is transferred once, so the second certificate is Data's)

**1.** SEARCH:
```python
import probos.identity as identity_module  # noqa: E402
from probos.federation.continuity import (  # noqa: E402
```
REPLACE:
```python
from probos.federation.continuity import (  # noqa: E402
```

**2.** SEARCH:
```python
class _AfterTheLast:
    """AD-1198 slice 2c A-1.15 (F-26): ``identity.py``'s clock while one agent is transferred twice -- every ``time()`` at
    least a millisecond after the one before it, so the two transfer timestamps differ by construction whatever the tick
    of the clock it wraps (by default 15.625 ms on Windows), and that clock's own time whenever it has moved further on."""

    def __init__(self, clock: Any) -> None:
        self._clock = clock
        self._last = float("-inf")

    def time(self) -> float:
        self._last = max(self._clock.time(), self._last + 0.001)
        return self._last

    def __getattr__(self, name: str) -> Any:
        return getattr(self._clock, name)


async def test_s2a_m2_a_chain_or_certificate_that_is_not_the_senders_own_is_refused_and_nothing_is_stored(
```
REPLACE:
```python
async def test_s2a_m2_a_chain_or_certificate_that_is_not_the_senders_own_is_refused_and_nothing_is_stored(
```

**3.** SEARCH:
```python
        with monkeypatch.context() as patched:  # A-1.15 (F-26): one agent's two transfers get two timestamps, whatever the clock's tick
            patched.setattr(identity_module, "time", _AfterTheLast(identity_module.time))
            for_b = await a.registry.issue_transfer_certificate(troi.agent_uuid, ship_b.ship_did)
            for_x = await a.registry.issue_transfer_certificate(troi.agent_uuid, generate_ship_did("ship-x"))
        assert for_b.transfer_timestamp < for_x.transfer_timestamp  # premise: one agent, two transfers, two timestamps
```
REPLACE:
```python
        data = await _birth(a.registry, "Data", instance_id="ship-a")  # AD-1383: an identity is transferred once
        for_b = await a.registry.issue_transfer_certificate(troi.agent_uuid, ship_b.ship_did)
        for_x = await a.registry.issue_transfer_certificate(data.agent_uuid, generate_ship_did("ship-x"))
```

**4.** SEARCH:
```python
        assert b.registry.get_by_uuid(troi.agent_uuid) is None and b.registry.get_by_uuid(worf.agent_uuid) is None
```
REPLACE:
```python
        for subject in (troi, data, worf):  # AD-1383: Data's is the certificate that names another ship
            assert b.registry.get_by_uuid(subject.agent_uuid) is None
            assert await b.registry.get_transfer_certificates_for(subject.did) == []
```

### T-4: `tests/test_ad1198_identity_gate.py` (four blocks: the certificate that names another ship is now one of node-2's crew, sent to node-1)

**1.** SEARCH:
```python
crew and sends it with its chain; node-2 refuses one that names another ship, accepts one that names node-2, and its
identity registry then holds the crew member's record from node-1's vessel, the incoming certificate and node-1's chain.
```
REPLACE:
```python
crew and sends it with its chain; node-2 accepts one that names node-2, and its identity registry then holds the crew
member's record from node-1's vessel, the incoming certificate and node-1's chain. Before that, node-1 refuses one of
node-2's crew whose certificate names another ship (AD-1383: an identity is transferred once, so it is another person's).
```

**2.** SEARCH:
```python
        elsewhere = cluster.transfer("node-1", "node-2", target_did="did:probos:ship-x")
```
REPLACE:
```python
        elsewhere = cluster.transfer("node-2", "node-1", target_did="did:probos:ship-x")
```

**3.** SEARCH:
```python
        assert left["transfers"] == sorted([["outgoing", elsewhere["certificate_hash"]], ["outgoing", moved["certificate_hash"]]])
```
REPLACE:
```python
        assert left["transfers"] == [["outgoing", moved["certificate_hash"]]]
```

**4.** SEARCH:
```python
        assert sorted(outgoing) == sorted([(elsewhere["certificate_hash"],), (moved["certificate_hash"],)])
```
REPLACE:
```python
        assert outgoing == [(moved["certificate_hash"],)]
```

### T-5: `tests/test_bf885_identity_db_units.py` (three blocks: the row that collides is planted, since a second transfer is refused earlier)

**1.** SEARCH:
```python
        await registry.issue_transfer_certificate(troi.agent_uuid, "did:probos:ship-b")
        counted = (
```
REPLACE:
```python
        async with vars(registry)["_writer"].unit() as db:  # AD-1383: an identity is transferred once, so the first row is planted
            await db.execute(
                "INSERT INTO transfer_certificates (did, transfer_timestamp, direction, certificate_hash, "
                "certificate_vc_json) VALUES (?, ?, 'outgoing', 'planted', '{}')",
                (troi.did, identity_module.time.time()),
            )
        counted = (
```

**2.** SEARCH:
```python
        on_ledger = [block for block in await restarted.export_chain() if block["agent_did"] == troi.did]
    assert raised is not None, "premise: the second transfer's row failed on its key"
```
REPLACE:
```python
        on_ledger = [block for block in await restarted.export_chain() if block["agent_did"] == troi.did]
        departed = (registry.departure_of(troi.did), restarted.departure_of(troi.did))
    assert raised is not None, "premise: the issued transfer's row failed on its key"
    assert departed == (None, None)  # AD-1383: nor a departure
```

**3.** SEARCH:
```python
    assert len(on_ledger) == 2  # Troi's birth and its one transfer
```
REPLACE:
```python
    assert len(on_ledger) == 1  # Troi's birth only
```

### T-6: `tests/fixtures/federation_cluster_node.py` (one block: a second transfer from one node is another crew member's)

SEARCH:
```python
        crew = min(registry.get_all(), key=lambda born: born.callsign)
```
REPLACE:
```python
        here = [born for born in registry.get_all() if registry.departure_of(born.did) is None]  # AD-1383: each is transferred once
        crew = min(here, key=lambda born: born.callsign)
```

### T-7: `tests/fixtures/federation_cluster.py` (one block: the docstring that says who is transferred)

SEARCH:
```python
        """``sender`` transfers its first crew member by callsign to ``target``: a transfer certificate naming
```
REPLACE:
```python
        """``sender`` transfers its first crew member by callsign, of those who have not left it (AD-1383: each is
        transferred once, so a second call takes the next one), to ``target``: a transfer certificate naming
```

### T-8: `tests/test_ad1198_peer_reset_gate.py` (three blocks: the transfer after the reset is another crew member's; the first one's records are asked for by themselves)

**1.** SEARCH:
```python
        arrived = cluster.foreign("node-2", second["agent_uuid"], second["did"], second["origin_ship_did"])
```
REPLACE:
```python
        arrived = cluster.foreign("node-2", second["agent_uuid"], second["did"], second["origin_ship_did"])
        kept = cluster.foreign("node-2", first["agent_uuid"], first["did"], first["origin_ship_did"])
```

**2.** SEARCH:
```python
        assert sorted(arrived["transfers"]) == sorted([["incoming", first["certificate_hash"]], ["incoming", second["certificate_hash"]]])
```
REPLACE:
```python
        assert second["did"] != first["did"]  # premise (AD-1383): an identity is transferred once, so the next one goes
        assert arrived["transfers"] == [["incoming", second["certificate_hash"]]]
        assert (kept["did"], kept["transfers"]) == (first["did"], [["incoming", first["certificate_hash"]]])  # through the reset
```

**3.** SEARCH:
```python
        assert births == [(first["did"],)]  # the transferred crew member's record is kept through the reset
```
REPLACE:
```python
        assert sorted(births) == sorted([(first["did"],), (second["did"],)])  # the first one's record is kept through the reset
```

### U-K1: `PROGRESS.md` (C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1949 (YYYY-MM-DD), AD-1383 slice 1 -- a crew member who was transferred to another ship no longer acts at the origin. #1949 stays open.**
- **Why.** A transfer certificate stopped nobody: the origin went on acting, and could issue a second certificate for another ship.
- **Change.** The departure is one row in `identity.db`, written with the certificate or not at all. A departed identity is refused at every seam that asks for the Captain's stop, while the ship runs and after a restart. It gets no second certificate and no post, and an identity born here is not imported. Nothing is deleted.
- **On a running ship nothing changes yet.** No production code issues a transfer.
- **Shown by.** `tests/test_ad1383_one_instance_acts.py`.
- **Next on #1949.** Slice 2: a restored copy, detection at run time, the Captain's alert. The first caller of a transfer also owes the Captain a way to cancel one.

```

### U-K2: `DECISIONS.md` (C2; the top of Era V; the heading line is the file's own and is not ASCII)

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1383 -- at most one instance acts as one crew identity; slice 1: the origin of a transfer (YYYY-MM-DD, #1949)
- **The invariant** and what "acting" means are written once, in `src/probos/identity_departure.py`.
- **The departure commits with the certificate.** No certificate leaves the ship without it. If the destination never gets it, nobody acts as that person: one too few, never two.
- **The refusal is an answer of the stop service, not a new gate.** Every dispatch seam already asks it. A departure is no order of the Captain's: it says so, and he cannot lift it there. A refusal at the boot's identity look-up was rejected, because both callers swallow the error and the body would run on without its DID.
- **The identity is refused, not the post.** Somebody else can hold the slot.
- **An older certificate stops nobody.** The record is a table of its own, not derived from old rows.
- **Not yet covered.** A restored copy, detection at run time, the end of a departure.

```

## 9. Acceptance criteria

1. T-1 passes on C1; on the base plus T-1 only the file does not collect.
2. G1 to G8 pass; only T-2 to T-8 change an existing test or test helper, by the lines shown.
3. Each mutant of section 6 is killed by its tests, and the control survives.
4. The repository checks of section 7 pass, and `architecture-baseline.yaml` does not move.
5. `issue_transfer_certificate` still has no caller in `src/`, and nothing in `src/` deletes a row of `identity_departures`.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
7. #1949 stays open.

**What this does not change:** the transfer certificate and every message between ships, birth and the boot's identity look-up, the key binding, the marks of incoming certificates, the Captain's stop and its routes (but the `note` of a lift over a departure), `S1_SCOPE`, any setting, the UI.

## 10. Verified Against Codebase (2026-12-29, `G:\tmp\prep-3a`, Read and Grep)

```
src/probos/identity.py
  423-515 the schema   537-558 __init__   560-676 start: loads, the marks, the ship   767-827 look-ups, memory only
  956-991 a birth is one unit   1004-1036 a slot's certificate is returned as it is   1341-1426 issue: the native
  check, now, the certificate, the unit with signature, block and row   1428-1571 import: hash, judged() in the unit,
  two rows   1573-1607 reassign_slot   1650-1674 the stored certificates of a DID
src/probos/identity_writer.py          72-204 one unit at a time; ``committed`` runs before the lock is given up
src/probos/agent_stop.py               60-75 eleven seams   230-294 StopRecord   328-396 the service   398-400 active
  438-480 lift   566-612 the three helpers every seam uses, each on stop_for
src/probos/routers/agent_stop.py       80-89 the list   126-140 ValueError -> 422 on a lift   149 the note
src/probos/admission/tickets.py        383-395 both users of _revoked_cause   440-444 its text
src/probos/admission/checks.py         83-91 the stop check
src/probos/runtime.py                  2924 the registry, started   2934 the stop service   2952-2972 the fleet comes later
src/probos/agent_onboarding.py         461-493 the identity at wiring; except Exception -> debug
src/probos/startup/communication.py    966-991 the same for deferred certificates
src/probos/identity_transfer_marks.py  129 reads incoming certificates
src/probos/federation/bridge.py        2252 the one caller of the import (through federation/continuity.py:315)
scripts/check_architecture_principles.py  187-188 500 lines, 15 methods
docs/development/store-baseline.yaml   99-108 the tables of probos.identity
tests/test_ad1196_did_key_binding.py   119-122, 468, 1762, 1878, 1998 the tables; 202-230 the failing factory; 270-317 helpers
tests/test_ad1343_agent_stop.py        189-197 _service passes its keywords on
tests/test_ad1343_stop_crossing.py     46-98 the booted ship and its helpers   107-180 the same chain for an order
tests/test_ad1198_identity_gate.py     82-113; its harness transfers the first crew member by callsign
tests/test_ad1198_peer_reset_gate.py   61, 85 two transfers from node-1   86-105 what the second must show
tests/test_bf885_identity_db_units.py  44-111 a COMMIT held on a gate, and failing once it is let go
```

## 11. Absence Verified (2026-12-29, the same tree, Grep)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in `src/` calls `issue_transfer_certificate` | that name with `import_transfer_certificate` and `reassign_slot` in `src` | the definition only; positive control: `import_transfer_certificate` has its caller `bridge.py:2252` | yes |
| Nothing in `src/` calls `reassign_slot` | same run | the definition and two comments | yes |
| The new names are free | `identity_departure`, `IdentityDepart`, `departure_at`, `departed_slots`, `departure_of`, `test_ad1383`, `identity_transfer\b` in `*.py`, `*.md`, `*.yaml`, `*.ts`, `*.tsx` | nothing | yes |
| No test but five needs a change | each use of `issue_transfer_certificate`, `import_transfer_certificate`, `reassign_slot` in `tests` and of `transfer_certificates`, `foreign_chains` in `*.py`, `*.yaml`, `*.json` | three tests transfer one identity twice by the method itself (T-3 to T-5), one list pins the tables (T-2); no importer has the identity as a native; round 1 found the fifth, an indirect caller (next row) | by reading; G2 to G4 measure it |
| No other indirect caller transfers one identity twice | `issue_transfer_certificate`, `.transfer(`, `"transfer"`, `def transfer`, `_transfer(` in `tests`; every user of `ClusterHarness`; the method, the harness and the gate's name in `scripts` | `.transfer(` has five calls in three files: the reset gate twice from node-1 (T-8, the positive control), the identity gate once from each node after T-4, the fork recovery gate once. The one implementation is the node program's `transfer` op. Helpers that wrap the method (`_origin`, `_ships` in `test_ad1198_transfer_recheck`; `_origin_with_void_transfer`, `_unsigned_birth_transfer` in `test_ad1196_did_key_binding`) transfer each identity once per database. `scripts`: nothing | yes, by reading |
| No other new or changed test commits two rows with one key `(did, transfer_timestamp, direction)` | `issue_transfer_certificate`, `import_transfer_certificate`, `.transfer(`, `transfer_certificates`, `time.time` in T-1's file and the files of T-2 to T-5 and T-8 (on the built candidate) | positive control: the old-database test (T-1), which now sets the clock. T-1's other second calls for one identity follow a rollback or are refused before the row; its imports store one `incoming` row in another database. T-3, T-4 and T-8 transfer each identity once. T-5 makes the collision on purpose, on a clock that stands still | yes, by reading |
| Nothing in `src/` calls `get_transfer_certificates_for`, so no caller meets the new wait | that name in `*.py` | the definition; positive control: four files under `tests` call it, none inside a unit | yes |
| No other place lists the tables of `identity.db` | the same second run | `store-baseline.yaml`, `test_ad1196` | yes |
| No other place builds the service in production | `AgentStopService(` in `src` | `runtime.py:2934` | yes |
| `active()` of the stop service has one reader | `stops.active(` in `src` | `routers/agent_stop.py:86` | yes |
| No earlier work on this AD | `AD-1383`, `#1949` in `*.md`, `*.yaml`, `*.json`, `*.py` | nothing | yes |

## 12. Prior Art and Blind Spots

**Internal.** AD-1343 (the stop), AD-1198 (the marks: an append-only standing beside the certificates) and BF-885 (one unit of work) are the patterns followed. A search of `docs/` for a duplicate instance, two copies or a forked identity found nothing.

**External** (two searches, read from the search summaries, not from the pages; reference date 2026-12-29).
- [Continuation Authority in Agent Migration](https://agentpatterns.ai/patterns/agent-design/continuation-authority-agent-migration/): the source loses its right before the state moves, by an epoch number. **Adopted:** the order (the departure commits before the certificate can be sent). **Deferred to slice 2:** the number.
- [How to Prevent Split-Brain and Stale Writes](https://oneuptime.com/blog/post/2026-09-02-prevent-split-brain-stale-writes/view): an unreachable source is not a stopped one. **Adopted:** the origin refuses itself, on its own record.
- [AT Protocol account specification](https://atproto.com/specs/account) and its [migration guide](https://atproto.com/guides/account-migration): the new host is activated first and the old one deactivated last. **Rejected:** that order leaves a time with two active hosts.
- `docs/research/reference-projects.md`: no row was examined; considered, deferred.

**Blind spots.**
- **A backup from before a transfer** brings the person back to life at the origin. That is slice 2's first case, and the module says so.
- **The undelivered certificate.** The person then acts nowhere. The certificate can be read again and sent again to the same ship.
- **The Captain's list needs a crew-scope token.** Without one the route answers 403, and the WARNING at start and the refusal texts are what he has.
- **Trust and dreams go on** for the departed record at the origin. They change only this ship's copy.
- Considered, deferred: a mark on the crew screen for a post whose holder left.

## 13. Text for GitHub

**Pull request paragraph:**

> A crew member who is transferred to another ship no longer acts at the origin (AD-1383 slice 1, #1949). The departure is one new row in `identity.db`, written in the same transaction as the transfer certificate, so no certificate leaves the ship without it. From then on every seam that asks for the Captain's stop refuses that identity, while the ship runs and after a restart; the text says "transferred to another ship", and the Captain sees the entry in `GET /api/stops`. A second certificate for the same identity is refused before the ship's key signs, a departed identity gets no post, and an identity born on this ship is not imported. Nothing is deleted, and somebody else can hold the post. **No behaviour of a running ship changes today:** nothing in production issues a transfer yet, and the only visible trace is one empty table at the next start. This hardens the path before a caller is built. There is no setting. Refs #1949, which stays open.

**Comment for #1949 (after the merge):**

> Slice 1 is on main: the origin of a transfer stops acting. The invariant, and what "acting" means, is written in `src/probos/identity_departure.py`. The departure commits together with the certificate; the refusal is an answer of the existing stop service, so it holds at all of its seams and after a restart; one identity gets one certificate; an identity born on this ship is not imported here.
>
> This changes nothing on a running ship today, because no production code issues a transfer.
>
> **This does not end the issue.** Slice 2 covers a restored copy (refused, or labelled as a new identity with its lineage), detection at run time of two instances that act as one identity, and the Captain's alert, with the decision his and nothing deleted. Until then a backup from before a transfer can bring the person back at the origin. Whoever builds the first caller of a transfer also gives the Captain a way to cancel one that was never delivered.

## 14. Review brief: properties to verify

1. No path returns a transfer certificate whose departure has not committed: not the issue, which returns after its unit, and not the read of the stored certificates, which the writer admits as it admits a unit. No failure leaves one without the other, signed or not.
2. The check for an earlier departure runs inside the unit and before `sign_record_locked`; two calls at once give one certificate.
3. With no departure, `stop_for`, `refusal`, `active`, `issue_stop` and `lift_stop` answer as on the base, and the log line of a refusal under the Captain's stop is the same text.
4. A departed identity is refused at each seam of `SEAMS`, and after a restart from the database alone. The registry is started before the stop service is built, and the stop service before any agent exists.
5. The refusal follows the DID: another holder of the slot is not refused. A departed identity gets no post, also when the transfer commits while the call for the post waits; the refusal writes no mapping and runs no hook.
6. A departure is never lifted, and a Captain's order for the same agent can be issued and lifted beside it. The answer to that lift does not say that dispatch is restored; without a departure it is the answer of the base.
7. No refusal text that `StopRecord` makes for a departure names the Captain or the target ship, and no admission finding names the Captain for one; the Captain's list names the ship. Three texts elsewhere are left for slice 2 (section 2.8).
8. An import of an identity born here, named by its uuid or by its DID, writes neither the foreign birth nor the certificate; the peer's chain, imported before it in the same request, may stand (section 2.4). An import at the destination, and a second one there, work as before.
9. Each changed existing test still proves what its name says: T-3 three refusals of a certificate, with nothing stored for any of the three persons; T-4 a refusal and a transfer between two real nodes; T-5 a failed row that leaves no block or signature; T-8 a peer that is let back in after a reset, with the first person's records kept.
10. No row of `identity.db` is deleted or rewritten by this change, and no message between ships changes.
