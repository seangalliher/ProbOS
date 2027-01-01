# AD-1449: a copy from before a transfer is refused, and the Captain is told of a second instance

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect`, 2027-01-01, after review rounds 1 and 2
**Status:** drafted by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #1949 (AD-1383). **This change ends it:** it is slice 2, after slice 1 (PR #2326). What the end of the issue means, and what it does not, is in 2.7.
**Dependencies:** AD-1383 slice 1 (on main), AD-1446, AD-1447 and BF-1196, whose merges must be in the base. AD-1448 is no dependency; if it is in the base, section 3 names one more check. **Read at:** commit `96d0e4dfeefdbd8199ae7590bef3bc7c7d93de45`, tree `3762ee2a8be4c74921f042205e2ccefc8e44488e`. **The builder records the tree id of the base it finds first.** That base is allowed if every existing path of C1 is the same there as at the commit above and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1449, given by the orchestrator (`scripts/ad_ceiling.py` in this worktree: ceiling AD-1448, next AD-1449).
**Kind:** one slice. Ten changed source files, one new source file, one new test file, two changed test files. No new setting, route, table, event type or dependency. **Size:** 36 edit blocks in `src/`, 5 in `tests/`, 2 tracker blocks, 2 new files (the module, and 30 test functions with 50 cases).
**Round 1** (report `review-ad1449-r1.txt`, twelve findings): 1, 2, 3, 4, 9, 10, 11 and 12 are repaired here; 5, 6, 7 and 8 take an injected fault to reach and are recorded in 9a, with the limits stated where the code or this text claimed more.
**Round 2** (report `review-ad1449-r2.txt`, findings 13 to 17): 13 (who owns the worker), 14 (the log of a transfer that fails), 15 (the gate of peer admission) and 16 (what the next start can promise) are repaired here; 17 is recorded in 9a as R6.

Design: holds: slice 1 already refuses a departed identity at every seam from one record in memory, so this slice only has to bring that record back after a restore, from a place that the restore does not touch.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

Slice 1 writes a departure as a row of `identity.db`. That row goes back in time with the database: if a snapshot from before the transfer is put back, the row is gone, and the crew member acts here again while she also acts on the other ship. Nothing notices, and nobody is told. An arriving certificate for somebody who was born here is refused, but the Captain learns of it only from the log.

## 2. Decisions

### 2.1 What a restore is

**ProbOS has no restore command.** `BackupService` writes snapshots, and AD-1266 (point-in-time restore) has a prompt and no code (section 14). A restore is a person who stops the ship and copies files back, in one of two ways:

| Way | What comes back | What does not |
|---|---|---|
| the `*.db` files of a snapshot | `identity.db` as it was, without the departure and without the outgoing certificate | every file that is not `*.db` (`backup_inventory.py`: "Only databases are backed up") |
| an older copy of the whole data directory | the same, and the other files of that time | nothing inside the directory |

**So the witness lies beside the data directory and not in it:** for `.../ProbOS/data` it is `.../ProbOS/data.departures.json`. My consult proposed "a non-database file"; inside the directory it would be lost in the second way.

**"Beside" is meant as the disk has it** (finding 3). A link or a relative path is followed first, so the file lies beside the directory itself and not beside a link to it (`test_the_witness_lies_beside_the_directory_itself`). **The root of a drive or file system has nothing beside it.** Then there is no witness: no transfer leaves, because the error comes before the key signs, and the Captain is told at each start, in the same way as for a file that cannot be read (`test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves`). A ship that refuses to start was the other choice, and 2.8 rejects it.

### 2.2 The witness

One JSON file. For each departure: DID, uuid, time, target ship, the hash of the certificate, and two marks. It holds no name, no text, no key (`test_no_backup_holds_the_witness` pins the keys).

- **`unfinished`:** the transfer was begun, and its certificate was not seen to commit.
- **`owed`:** the Captain has not yet had the alert about this entry.

It is written whole to a draft, whose bytes are flushed to the disk, and then moved over the old file, so a reader sees the old or the new one. **Limit (finding 8):** the move itself is not flushed. After a power cut the old file may be there, or none if it was the first (9a, R4). The file is made at the first departure (`test_a_ship_without_a_departure_writes_nothing`).

### 2.3 The order, and what a crash leaves

| Step | What is done | If the process ends after it |
|---|---|---|
| 1 | the witness gets the entry, `unfinished` | refused at the next start, and the Captain decides (2.5) |
| 2 | the key signs; the certificate and the departure are written | the same: the database rolls both back |
| 3 | the transaction commits | the next start finds the row, and refuses by it; it tries to end the mark, and raises no alert |
| 4 | the entry loses the mark `unfinished` | a complete departure |
| 5 | the certificate is handed to the caller | - |

Before step 1 nothing has happened and the crew member stays (`test_a_crash_at_each_step_refuses_or_leaves_nothing`, its three cases). Step 1 stands inside the unit of `identity.db`, after the check for an earlier departure and before the signature (`test_the_witness_is_written_before_the_key_signs`).

**A witness that cannot be written stops the transfer,** before the key signs. **A transfer that fails while the ship runs** is taken to have been rolled back, so its entry is taken out at once (`test_a_transfer_that_fails_leaves_no_entry`). **Limit (finding 5):** the code does not prove that. If the rollback itself failed, or if an earlier attempt with the same hash is still unfinished, the entry goes all the same (9a, R1). **If the entry cannot be taken out,** the log says what is known (finding 14): that the entry is still there, when it was read and the file could not be written (`test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log`); that one may be there, when the witness could not be read or has no place. **When the outcome is not known** (`IdentityUnitUnsettled`) or the caller was cancelled, the entry stays (`test_an_unknown_outcome_keeps_the_entry_until_it_is_known`).

### 2.4 The start

`AgentIdentityRegistry.start` compares the two records right after it has read its departures. `ProbOSRuntime.start` builds the stop service after that and the agents later still, so no seam is asked before it.

- **A departure in the witness and not in the database, of somebody born here:** refused from this moment, written to `identity.db` again, and an alert is owed. If the row cannot be written, she is refused all the same and the next start tries again.
- **An unfinished entry without a row:** refused, no row is written, and an alert is owed.
- **A departure in the database and not in the witness** (from before this change, or a data directory that was moved): the witness gets it, without an alert.
- **An entry of somebody who was not born here** (the ship was reset): kept, and it refuses nobody.
- **A witness that cannot be read:** the file stays as it is. Departures in the database stay refused, no new transfer leaves, and the Captain is told at each start while it lasts.

**A mark that could not be taken off or written** is tried again at each start. While the witness can be read and not written, the next start tries in vain and logs it; while it cannot be read, the start says so. The row in `identity.db` refuses her in either case.

**Three limits of the start.** If the witness cannot be brought up to date and the alert is not delivered in that run either, the next start finds the row in the database again and may say nothing; the refusal is not affected (finding 6; 9a, R2). A file that parses but holds a value of a wrong kind is not always found out: the value is used as it is, or the start ends with its error (finding 7; 9a, R3). **What is not compared:** two complete records of one identity, one in the witness and one in the database, with another time, ship or hash. She is refused by the database's record, and nothing tells of the difference (finding 17; 9a, R6).

**No certificate is made up.** The restored database has lost the outgoing certificate, and only the departure is written again.

**The eleven seams need no change.** They ask `AgentStopService.refusal`, which asks `departure_at`; the list is `probos.agent_stop.SEAMS` (`test_a_copy_from_before_a_transfer_brings_the_departure_back` asks each of them).

**Why refused and not relabelled.** The issue allows either. A new identity for the copy would change a person's DID, memories and trust by a rule of the ship, and it could not be undone by putting a file back. A refusal changes nothing and leaves the fork to the Captain, as the issue's item 6 asks.

### 2.5 The Captain's way out of an unfinished transfer

An unfinished entry is not a departure: no certificate of it is in this ship's database. Two things can have left it: the ship stopped in the middle, or the data is a copy from before the transfer and the mark was never taken off. The ship cannot tell them apart, so it refuses, and the Captain decides.

**He uses the route that he has:** `POST /api/stops/{agent}/lift` with a reason. `GET /api/stops` shows the entry and says when to lift it. The lift takes the entry out of the witness first. If that fails, the refusal stays and the answer is 503 (`test_an_entry_that_cannot_be_taken_out_keeps_the_refusal`).

**"A departure is never lifted" still holds.** A complete departure answers 422 as before, also after a restore. The registry itself refuses to end one (`end_unfinished`).

**Limit:** the reason that the Captain gives is asked for and not kept, because there is no order in `agent_stops.db` to keep it with. The event log gets the lift.

### 2.6 The alerts

They go through the Bridge alerts to the Ward Room and to the Captain's notifications, as every other ship alert (AD-410), with the severity that asks for an action. `bridge_alerts.py` gets one method. Each alert holds a DID, a time, the first 16 characters of the certificate's hash and what to do.

| Kind | When | How often |
|---|---|---|
| `restored` | the witness brought a departure back | once per restore: the mark `owed` is in the witness and goes when the Ward Room has taken the alert |
| `unfinished` | an unfinished entry was found at a start | once, in the same way |
| `presented` | a certificate for somebody born here reaches the registry; it is refused, as slice 1 does. Peer admission refuses others before that (below) | once per identity while the ship runs |
| `unreadable` | the witness cannot be read, or there is no place for it | once per start while it lasts: there is no place to note it |

**`presented` gives no word of the other ship.** The certificate's claimed DID and origin are text from outside and would be read by the crew in the Ward Room. The alert names the DID of this ship's own birth certificate and the hash that the registry has just computed itself (finding 9), and the line of the log names the same DID (finding 10; `test_an_identity_born_here_that_arrives_raises_one_alert`, `renamed`). It also says that the certificate may be false. The answer to the sender is as before and gives its own claim back.

**One worker, owned by the ship** (findings 1, 2 and 13). `InstanceAlerts` has one task. It begins with what the ship's start found, and then waits for a flag.

- **`start()` waits for nothing.** It is no coroutine: it makes the task, keeps it and returns. So `finalize.py` holds the worker on the runtime (`runtime.instance_alerts = start_instance_alerts(...)`, S-7) before the opening alert is sent, with no wait in between in which the ship's start could be cancelled. Whoever stops the ship after that finds it there. A slow Ward Room no longer holds up the start either.
- **One task, and none after a stop.** A second `start()` does nothing, and neither does one after `stop()`, also when `stop()` came first (`test_a_second_start_makes_no_second_task`, `test_a_stop_before_a_start_is_honoured`).
- **The listener lives as long as the task.** The task takes it before its first round and gives it back when it ends, however it ends. A task that never had its turn never took it (`test_a_stop_before_the_opening_alert_is_out_ends_the_worker`, its three cases).

An arriving certificate sets the flag and nothing else. Any number of arrivals during a delivery is one more round, and the findings are kept by identity, so their number is bounded by the number of identities born here (`test_a_burst_makes_one_task_and_one_alert`).

**The ship's stop ends it** in `startup/shutdown.py`, beside the Ship's Records watch (BF-1009) and the drill check (AD-628i). These are the two other loops that post to the Ward Room from a task of their own, and the place is before the step `ward room stop` and after the registry has stopped, so nothing new can arrive. `stop()` cancels the task in the middle of a delivery too, and waits for it at most `STOP_WAIT_S` (`test_nothing_is_delivered_after_the_alerts_stopped`, and the real ship's case). The sweep of `_background_tasks` (AD-824) was not chosen: it would end this task and not keep a later `start()` from making another. A delivery that is cut off may have been posted already; what the start found can then be told a second time, and a `presented` alert is not.

**The gate before the `presented` alert is peer admission** (finding 15). The ship builds its one federation bridge in `startup/fleet_organization.py` and gives it no registry. What the bridge does with an arriving certificate depends on `federation.peer_admission_enabled`. It is off by default, and it needs identity keys and envelope signing, which are off by default too:

| The ship | An arriving certificate | Alert |
|---|---|---|
| admission off | answered `identity_registry not wired`; the registry is not asked | none |
| admission armed | `IdentityExchange.import_transfer_from` asks first: a pinned peer, the peer's own ship as origin, this ship as target, a verified chain of that ship (the chain that comes along is judged before). One that fails is refused and counted, and the log has a sample of them | none |
| admission armed, and all four hold | the registry, which refuses somebody born here | `presented` |

**What follows from the second row.** The certificate that this ship itself gave her names this ship as its origin. If a peer presents that one, it is refused there and the Captain gets no alert. The alert is for a certificate in the peer's own name about somebody of ours. The registry's `issue_transfer_certificate` does not make such a one, so the peer's data or its program was changed. `test_what_reaches_the_alert_through_the_federation_bridge` runs all three rows with the real exchange, signed envelopes and registries, in one process over the mock transport. **What it does not show:** `organize_fleet` itself and a socket. The two-node tests of G3 run both, with certificates for people born on the sending node, so none of them reaches this alert.

**With Bridge alerts or the Ward Room switched off,** the log alone tells it, and the alert stays owed.

### 2.7 What one ship cannot see, and what the end of the issue means

- **A copy on another machine, or in another folder, that never makes contact.** Each has a database without the departure and no witness of it. No check inside one ship can find the other; it needs a third party that both ask, which ProbOS does not have.
- **A restore of the folder that holds both** the data directory and the witness.
- **A witness that does not outlast the process, or a link that is pointed elsewhere.** In the repository's own `Dockerfile` the data directory is the volume `/data`, so the witness is `/data.departures.json` in the container's own layer, and a new container has none. A link to the data directory that is pointed at an older copy is a data directory in another folder. In both cases the next start makes a new witness from the database and sees nothing (9a, R5).
- **Somebody of ours who comes back with this ship's own certificate.** Peer admission refuses it, and only the log and the count tell (2.6).
- **Two ships that sign as this ship.** A copy of a whole ship has its DID and, on the same account, its key. Peers see that by the key history (AD-1198); this slice adds nothing there.
- **A turn that was running** when the certificate was issued (slice 1).

**Reach today.** For the witness, the restore and the first two alerts it is nil: no code of `src/` issues a transfer (section 14), so no running ship has a departure. **The `presented` alert is reachable on one kind of ship only:** one with peer admission armed, from a pinned peer whose certificate passes the four checks (2.6). The configuration in the repository has federation and admission off, so a ship that runs with it cannot raise this alert. Where it is reachable, the worker bounds what it costs. The `unreadable` alert needs a witness, or a data directory that is a root. Each ship with Bridge alerts and a Ward Room has one more idle task. **A reviewer should accept the end of the issue all the same,** because "Done when" asks for an invariant that is written down, enforced at transfer and restore, detected at run time, and a test of a refused second instance. Each of these is code on the path that the first caller of a transfer will use. It does not say that the ship was ever in this state.

**Left with whoever builds that caller:** a way to cancel a complete departure whose certificate was never delivered, and a way for a person to come back. Both must take the entry out of the witness too.

**The three texts that slice 1 left to this slice** (its section 2.8; finding 4). They said "the Captain" for every stop, a departure included: the refusal of an assignment (`agent_work.py`; `agent_work_tags.py` puts it into the chief's posted answer), the reason of a released request (`agent_work_runner.py`), and a WARNING of the verifier (`crew_verifier.py`). Each now takes its words from the stop record (`StopRecord.cause`), the same words as the sender's text. The store does not keep the runner's reason today (`unassign_work_item` takes `reason` and does not use it), so that one reaches nobody yet.

### 2.8 Rejected, each heavier than the issue needs

- **The witness inside the data directory:** an older copy of the directory takes it along.
- **The witness in `identity.db`, or in a second database:** both are in the snapshots.
- **The witness in the OS keyring:** it is there for secrets, a test ship would share it, and nobody can read it with an editor.
- **A refusal to start the ship after a restore:** it would stop everybody because of one person, at the moment when the Captain repairs something else.
- **A new identity for the copy:** see 2.4.
- **A new route or command for the unfinished case:** the stop's lift is the same act, with the same authority.
- **A lease or a central register of who is where:** it would see the copy on another machine, and it makes every ship depend on a service.
- **An alert for each refused certificate:** a peer could then fill the Ward Room.
- **A task for each arrival** (round 1's candidate): they pile up behind a delivery that waits.
- **A `start()` that sends the opening alert before it makes the task** (round 2's candidate): a stop or a cancelled start in that wait finds nothing to stop. A lock around it would guard what a start without a wait does not have.
- **The registry given to the bridge of a ship without admission,** so that the alert is reached more often: it would let unsigned peers ask the registry.
- **A step of its own in the rollback's guard (`with steps(...)`):** the watch of BF-1009 has a plain `try`, and the guard would need a case in `tests/test_issue1419_failed_start_rollback.py`.

### 2.9 Why it is one slice

The witness, the start and the alert are one chain, and each is without effect alone. It fits one gate and leaves nothing of the issue but what 2.7 declares.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-11, T-1 to T-3, subject `AD-1449: a copy from before a transfer is refused, and the Captain is told of a second instance (#1949)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #1949.`

**Generated documents of C1: none.** No setting, table, route, event type or class that a baseline counts is added. **The architecture baseline, by reading `scripts/check_architecture_principles.py`:** `srp-size` counts a class's own lines (over 500) and direct methods (over 15), and a row names the class and its triggers, no size. `AgentIdentityRegistry` and `BridgeAlertService` have both triggers already; `SubtaskVerifier` is listed too and gets one line less; no other class that is touched comes near a limit. `identity.py` grows by about 73 lines net (+87/-14 by reading; round 1's candidate had +85/-13; the builder reads git's numbers). `unowned-task` counts a `create_task` that is a statement by itself; the one here is assigned to `self._task` and is not counted: 13 before, 13 after. `db-connect`: 30 rows before and after. The witness is no database, so the store registry does not ask for a declaration. **If AD-1448 is in the base,** also run `PY scripts/check_store_traces.py --check`. If it says that its report is out of date, run it with `--write`, add `docs/development/store-trace-report.md` to C1 and give the diff to the Architect; no change of a table is expected in it, because this slice adds an `INSERT` that stood there before.

**The batch before this item is merged** (pull request #2365, `dfe04a474c45f8917554187489451e835612c874`, the same tree as the commit above), so a block may stand in any file. `runtime.py` needs none: the registry is built in `startup/infrastructure.py`; `startup/finalize.py`, where the Ward Room's router exists, wires the alerts and puts the worker on the runtime as `instance_alerts`, as it does with its other services; `startup/shutdown.py` reads that name with `getattr`, as its neighbours do.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than the blocks of T-2 and T-3, that needs a change to pass; an import cycle; any run that would touch the vessel's live data.

### S-1: `src/probos/identity_departure.py` (4 blocks)

S-1.1, the invariant's second half (base `:21-27`).

SEARCH:
```python
WHAT IS NOT ENFORCED YET (slice 2): a restored copy of a ship's data, also one from before a transfer; detection at run
time of two instances that act as one identity; the Captain's alert. A turn that was running when the certificate was
issued may still finish and post, with its tool calls refused. A departure has no end yet: whoever builds the first
caller of a transfer gives the Captain a way to cancel one that was never delivered.
```
REPLACE:
```python
A COPY FROM BEFORE A TRANSFER (AD-1449, slice 2; ``probos.identity_instances``):

4. Each departure is also in the witness, a small file beside the data directory, which no snapshot of ProbOS holds. It is
   written before the ship's key signs. At each start the registry compares the two: a departure that the witness holds
   and identity.db does not is refused and written again, and the Captain gets an alert.
5. A transfer that was begun and has no certificate here is ``unfinished``. It is no departure. The identity is refused
   all the same, until the Captain lifts it (``AgentStopService.lift_stop``).
6. A transfer certificate for an identity born on this ship that reaches the registry is refused (2.) and raises an alert.
   Only a ship with peer admission armed hands one to its registry, and ``IdentityExchange.import_transfer_from`` refuses
   every certificate before that whose origin is not the sender's own ship: that is logged, without an alert.

WHAT ONE SHIP CANNOT SEE: a copy on another machine, or in another folder, that never makes contact with it; a restore of
the folder that holds both the data directory and the witness; a witness that is lost, because its folder does not outlast
the process; a copy of this whole ship that signs as this ship (its peers see that by the key history, AD-1198). A turn that
was running when the certificate was issued may still finish and post, with its tool calls refused. A departure has no end
yet: whoever builds the first caller of a transfer gives the Captain a way to cancel one that was never delivered, and takes
its entry out of the witness.
```

S-1.2, the mark (base `:40-46`).

SEARCH:
```python
    target_instance_did: str
    certificate_hash: str
```
REPLACE:
```python
    target_instance_did: str
    certificate_hash: str
    unfinished: bool = False  # AD-1449: begun, and no certificate of it is known here; no column, never a row

    @property
    def how(self) -> str:
        """AD-1449: the words before "to <ship>" in a refusal."""
        return "has an unfinished transfer" if self.unfinished else "was transferred"
```

S-1.3, what the protocol says of itself (base `:54`).

SEARCH:
```python
    """What the stop service asks of the identity registry. Memory only; never raises."""
```
REPLACE:
```python
    """What the stop service asks of the identity registry. The two questions read memory only and never raise."""
```

S-1.4, the Captain's word (base `:60-62`).

SEARCH:
```python
    def departed_slots(self) -> dict[str, IdentityDeparture]:
        """Every slot whose identity was transferred away, with its departure."""
        ...
```
REPLACE:
```python
    def departed_slots(self) -> dict[str, IdentityDeparture]:
        """Every slot whose identity was transferred away, with its departure."""
        ...

    def end_unfinished(self, slot_id: str) -> None:
        """AD-1449: the Captain says that the unfinished transfer of ``slot_id``'s identity did not happen.

        Raises ``ValueError`` when there is none, a departure included, and the witness's own error when its entry
        cannot be taken out; the identity stays refused then.
        """
        ...
```

### S-2: new file `src/probos/identity_instances.py`

```python
"""AD-1449 (#1949, AD-1383 slice 2): a second instance of a crew identity, as far as one ship can see it.

``probos.identity_departure`` holds the invariant. This module holds what slice 1 left out:

- ``DepartureWitness``: the departures once more, in a file BESIDE the data directory. A snapshot of ProbOS holds ``*.db``
  files only, and a person who puts an older data directory back replaces that directory, so neither takes this file back
  in time. It holds ids, times and hashes: no name, no text, no key.
- ``InstanceWatch``: the identity registry tells it of each transfer and asks it at each start what identity.db has lost.
  It keeps what the Captain is to be told.
- ``InstanceAlerts``: tells him, through the Bridge alerts (AD-410), from one task that the ship's stop ends.

A certificate that another ship presents comes here only while ``federation.peer_admission_enabled`` is armed, and only
after ``IdentityExchange.import_transfer_from`` has let it through. One that this ship itself issued does not get through.

The order of a transfer is in ``AgentIdentityRegistry.issue_transfer_certificate``: the witness first, marked
``unfinished``; then the signature, the certificate and the departure in one transaction; then the mark is taken off. A
process that ends in between leaves an entry that refuses.

Nothing here deletes an identity, a memory or a certificate, and no entry of a complete departure is ever taken out.

What one ship cannot see is listed in ``probos.identity_departure``. What this module does not promise (#2333, "From
AD-1449"; each takes a fault to reach):

- A transfer that failed is taken to have been rolled back. When the rollback itself failed, or an earlier attempt with the
  same hash is still unfinished, the entry is taken out all the same.
- When a start cannot bring the witness up to date and its alert is not delivered either, the next start may have nothing
  to tell. The refusal stays.
- A value of a wrong kind in a witness that parses is used as it is, or ends the start with its own error.
- Two complete records of one identity that differ, one in the witness and one in identity.db, are not compared. The
  identity is refused by identity.db's, and nothing tells of the difference.
- The bytes of the file are on the disk before it takes the old one's place. Its new name is not flushed: after a power cut
  the old file may be there.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections.abc import Awaitable, Callable, Collection, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Any, Final, Protocol

from probos.identity_departure import IdentityDeparture

if TYPE_CHECKING:
    from probos.bridge_alerts import BridgeAlert

logger = logging.getLogger(__name__)

WITNESS_VERSION: Final = 1
STOP_WAIT_S: Final = 5.0  # how long the ship's stop waits for the task of the alerts, as its own sweep of tasks does (AD-824)
_TASK_NAME: Final = "ad1449-instance-alerts"

RESTORED: Final = "restored"  # the witness held a departure that identity.db had lost
UNFINISHED: Final = "unfinished"  # a transfer was begun and no certificate of it is known here
PRESENTED: Final = "presented"  # another ship presented a certificate for an identity born here
UNREADABLE: Final = "unreadable"  # the witness cannot be read, or has no place

_TITLES: Final[dict[str, str]] = {
    RESTORED: "A Transferred Crew Member Came Back With Older Data",
    UNFINISHED: "A Transfer Was Begun And Not Finished",
    PRESENTED: "A Crew Member Of This Ship Was Presented By Another Ship",
    UNREADABLE: "The Record Of Departures Cannot Be Read",
}
_DETAILS: Final[dict[str, str]] = {
    RESTORED: (
        "{did} was transferred to another ship at {since} (certificate {certificate}), and this ship's data did not know "
        "it any more: it is probably a copy from before the transfer. The identity is refused here again, so that it does "
        "not act in two places. Nothing was deleted. GET /api/stops lists it. Whether a second instance is wanted is the "
        "Captain's decision."
    ),
    UNFINISHED: (
        "A transfer of {did} to another ship was begun at {since} (certificate {certificate}), and this ship's data holds "
        "no certificate of it. Either the ship stopped in the middle, or the data is a copy from before the transfer. The "
        "identity does not act here until the Captain decides. If that certificate reached no other ship, "
        "POST /api/stops/{did}/lift with a reason lets it act again. If it may have, leave it as it is."
    ),
    PRESENTED: (
        "Another ship presented a transfer certificate for {did} at {since} (certificate {certificate}). This identity was "
        "born on this ship, so the certificate was refused and nothing was imported. Either a second instance of it acts "
        "elsewhere, or the certificate is false: this ship cannot tell which. Further ones for the same identity are "
        "refused without another alert while the ship runs."
    ),
    UNREADABLE: (
        "The record of departures of crew members, a file beside the data directory, cannot be read, or there is no place "
        "for it; the log says which. Who left according to identity.db stays refused, and no transfer is issued. A copy of "
        "the data from before a transfer would not be noticed until this changes. ProbOS does not change or delete a file "
        "that it cannot read."
    ),
}


def witness_place(home: PurePath) -> PurePath | None:
    """Where the witness of the data directory ``home`` lies: beside it. None for a root, which has nothing beside it."""
    return home.with_name(f"{home.name}.departures.json") if home.name else None


@dataclass(frozen=True, slots=True)
class InstanceFinding:
    """One thing the Captain is to be told: a kind, and the identity, the time and the certificate it is about."""

    kind: str
    did: str = ""
    at: float = 0.0
    certificate_hash: str = ""

    @property
    def title(self) -> str:
        """The alert's title."""
        return _TITLES[self.kind]

    @property
    def detail(self) -> str:
        """The alert's text: ids, a time and what to do."""
        since = datetime.fromtimestamp(self.at, tz=timezone.utc).isoformat(timespec="seconds")
        return _DETAILS[self.kind].format(did=self.did, since=since, certificate=self.certificate_hash[:16])


@dataclass(frozen=True, slots=True)
class WitnessEntry:
    """One identity in the witness. ``owed``: the Captain has not had the alert about it yet."""

    departure: IdentityDeparture
    owed: bool


class WitnessUnreadable(RuntimeError):
    """The witness has no place, or it exists and cannot be read as what it is; then it is left as it is."""


class DepartureWitness:
    """The file. It is read and written whole; one process, the ship, writes it. ``None``: there is no place for it."""

    def __init__(self, path: Path | None) -> None:
        self._path = path

    @classmethod
    def beside(cls, data_dir: Path) -> DepartureWitness:
        """The witness of the ship whose data is in ``data_dir``: ``<data_dir>.departures.json``, outside of it.

        Beside the directory itself: a link or a relative path is followed first. A root has no place for one.
        """
        home = Path(os.path.realpath(data_dir))
        place = witness_place(home)
        return cls(None if place is None else Path(place))

    @property
    def path(self) -> Path | None:
        """Where the file is, or will be at the first departure; None when there is no place for it."""
        return self._path

    def _file(self) -> Path:
        if self._path is None:
            raise WitnessUnreadable("the data directory is the root of a drive or file system, and nothing lies beside it")
        return self._path

    def entries(self) -> dict[str, WitnessEntry]:
        """What it holds, by DID; empty when there is no file. Raises ``WitnessUnreadable``."""
        path = self._file()
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return {}
        except OSError as exc:
            raise WitnessUnreadable(f"{path} cannot be read ({type(exc).__name__})") from exc
        try:
            document = json.loads(raw.decode("utf-8"))
            if document["version"] != WITNESS_VERSION:
                raise ValueError("another version")
            return {
                did: WitnessEntry(
                    IdentityDeparture(
                        did=did,
                        agent_uuid=str(held["agent_uuid"]),
                        departed_at=float(held["departed_at"]),
                        target_instance_did=str(held["target_instance_did"]),
                        certificate_hash=str(held["certificate_hash"]),
                        unfinished=bool(held["unfinished"]),
                    ),
                    owed=bool(held["owed"]),
                )
                for did, held in document["departures"].items()
            }
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise WitnessUnreadable(f"{path} is not a record of departures ({type(exc).__name__})") from exc

    def write(self, entries: Mapping[str, WitnessEntry]) -> None:
        """Put ``entries`` in the file's place, their bytes on the disk first. Raises ``OSError``; the old file stays."""
        path = self._file()
        document: dict[str, Any] = {
            "version": WITNESS_VERSION,
            "departures": {did: {**asdict(entry.departure), "owed": entry.owed} for did, entry in entries.items()},
        }
        draft = path.with_name(f"{path.name}.tmp")  # one name: a draft that stays is written over
        with open(draft, "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(draft, path)


class InstanceWatch:
    """What the identity registry tells of its transfers, and what the Captain is to be told. One per registry."""

    def __init__(self, witness: DepartureWitness, *, clock: Callable[[], float] = time.time) -> None:
        self._witness = witness
        self._clock = clock
        self._findings: dict[tuple[str, str], InstanceFinding] = {}
        self._told: set[tuple[str, str]] = set()
        self._wake: Callable[[], None] | None = None

    def reconcile(
        self, departures: Mapping[str, IdentityDeparture], born: Collection[str],
    ) -> list[IdentityDeparture]:
        """What the witness knows and identity.db does not, of the identities ``born`` here.

        The registry refuses each of them. One that is not ``unfinished`` is a departure, and the registry writes its row
        again. The witness is brought up to date, and the findings are kept until ``told``. A witness that cannot be read or
        written is logged and ends nothing.
        """
        try:
            found = self._witness.entries()
        except WitnessUnreadable as exc:
            logger.error(
                "AD-1449: there is no readable witness of departures (%s). Nothing is changed there; a copy of the data from "
                "before a transfer is not noticed, and no transfer is issued, until there is one", exc, exc_info=True,
            )
            self._findings[(UNREADABLE, "")] = InstanceFinding(UNREADABLE)
            return []
        kept = dict(found)
        for did, departure in departures.items():
            entry = found.get(did)
            if entry is None or entry.departure.unfinished:
                kept[did] = WitnessEntry(departure, owed=False)
        missing = [entry.departure for did, entry in found.items() if did in born and did not in departures]
        for left in missing:
            if not left.unfinished:
                kept[left.did] = WitnessEntry(left, owed=True)
            logger.warning(
                "AD-1449: %s does not act on this ship: the witness says that it %s to %s (certificate %s), and "
                "identity.db did not hold it", left.did, left.how, left.target_instance_did, left.certificate_hash,
            )
        if kept != found:
            try:
                self._witness.write(kept)
            except OSError:
                logger.error(
                    "AD-1449: the witness of departures %s was not brought up to date. The next start tries again, but an "
                    "alert of this start that is not delivered now may not be raised then", self._witness.path, exc_info=True,
                )
        for did, entry in kept.items():
            if entry.owed and did in born:
                kind = UNFINISHED if entry.departure.unfinished else RESTORED
                self._findings[(kind, did)] = InstanceFinding(
                    kind, did, entry.departure.departed_at, entry.departure.certificate_hash,
                )
        return missing

    def leaving(self, departure: IdentityDeparture) -> None:
        """A transfer begins: the entry is written before anything is signed. Raises when it cannot be."""
        entries = self._witness.entries()
        entries[departure.did] = WitnessEntry(replace(departure, unfinished=True), owed=True)
        self._witness.write(entries)

    def left(self, departure: IdentityDeparture) -> None:
        """The transfer has committed: the mark goes. A witness that fails is logged, and the next start tries again.

        The row in identity.db refuses the identity, whatever becomes of the mark.
        """
        try:
            entries = self._witness.entries()
            entries[departure.did] = WitnessEntry(departure, owed=False)
            self._witness.write(entries)
        except (OSError, WitnessUnreadable):
            logger.error(
                "AD-1449: %s left, and its entry in the witness %s was not marked as complete; the next start tries again, and "
                "identity.db refuses the identity in any case",
                departure.did, self._witness.path, exc_info=True,
            )

    def stayed(self, departure: IdentityDeparture) -> None:
        """The transfer failed and is taken to have been rolled back: its entry goes. A witness that fails is logged.

        The log says that an entry is there only when it was read: a transfer that failed because there is no readable
        witness may have left none, and then nothing refuses the identity.
        """
        try:
            self.withdraw(departure)
        except WitnessUnreadable as exc:
            logger.error(
                "AD-1449: the transfer of %s failed, and the witness could not be searched for an entry of it (%s). An "
                "unfinished entry, if one remains there, refuses the identity from the next start until the Captain lifts it",
                departure.did, exc, exc_info=True,
            )
        except OSError:
            logger.error(
                "AD-1449: the transfer of %s failed, and its unfinished entry is still in the witness %s: from the next "
                "start on the identity is refused until the Captain lifts it",
                departure.did, self._witness.path, exc_info=True,
            )

    def withdraw(self, departure: IdentityDeparture) -> None:
        """Take out the unfinished entry of this transfer, and no other. Raises when the file cannot be written."""
        entries = self._witness.entries()
        entry = entries.get(departure.did)
        if entry is not None and entry.departure.unfinished and entry.departure.certificate_hash == departure.certificate_hash:
            del entries[departure.did]
            self._witness.write(entries)
            self._findings.pop((UNFINISHED, departure.did), None)

    def presented(self, did: str, certificate_hash: str) -> None:
        """A certificate for ``did``, born on this ship, arrived and is refused. The first is kept; the listener is woken.

        Both arguments are this ship's own: the DID of its birth record, and the hash that it computed.
        """
        self._findings.setdefault((PRESENTED, did), InstanceFinding(PRESENTED, did, self._clock(), certificate_hash))
        if self._wake is not None:
            self._wake()

    def listen(self, wake: Callable[[], None] | None) -> None:
        """Call ``wake`` from now on when a certificate is presented; None: nobody. It must return at once."""
        self._wake = wake

    def findings(self) -> list[InstanceFinding]:
        """What the Captain has not been told yet."""
        return [finding for key, finding in self._findings.items() if key not in self._told]

    def told(self, finding: InstanceFinding) -> None:
        """The Captain has the alert: not again in this run, and for an entry of the witness not after a restart either."""
        self._told.add((finding.kind, finding.did))
        if finding.kind not in (RESTORED, UNFINISHED):
            return
        try:
            entries = self._witness.entries()
            entry = entries.get(finding.did)
            if entry is not None:
                entries[finding.did] = replace(entry, owed=False)
                self._witness.write(entries)
        except (OSError, WitnessUnreadable):
            logger.warning(
                "AD-1449: the witness %s does not say that the Captain was told of %s; a later start may tell it again",
                self._witness.path, finding.did, exc_info=True,
            )


class SecondInstanceAlerts(Protocol):
    """The ``BridgeAlertService`` method that the alerts call."""

    def check_second_instance(self, finding: InstanceFinding) -> list[BridgeAlert]: ...


class InstanceAlerts:
    """Delivers the findings of one watch, from ``start`` to ``stop``, in one task of its own.

    A finding counts as told when the Ward Room has taken its alert. A wake only sets a flag: certificates that arrive while
    a delivery is under way are one more round of that task, however many they are.

    The task is held before it delivers or listens: ``start`` waits for nothing, and the task itself begins with what the
    ship's start found. It listens while it runs, and no longer, however it ends.
    """

    def __init__(
        self,
        watch: InstanceWatch,
        *,
        alerts: SecondInstanceAlerts,
        deliver: Callable[[BridgeAlert], Awaitable[bool]],
    ) -> None:
        self._watch = watch
        self._alerts = alerts
        self._deliver = deliver
        self._woken = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._stopped = False

    def start(self) -> None:
        """Begin the task, and wait for nothing. A second call does nothing, and neither does one after ``stop``."""
        if self._stopped or self._task is not None:
            return
        self._task = asyncio.create_task(self._work(), name=_TASK_NAME)

    async def stop(self) -> None:
        """End the task, in the middle of a delivery too, for good. What was not told stays in the watch.

        A second call does nothing. Before ``start``: that one begins nothing then.
        """
        self._stopped = True
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        await asyncio.wait({task}, timeout=STOP_WAIT_S)
        if not task.done():
            logger.warning("AD-1449: the task of the instance alerts did not end within %g s and is left", STOP_WAIT_S)

    def wake(self) -> None:
        """Ask for one more round. It returns at once: an import does not wait for the Ward Room."""
        self._woken.set()

    async def _work(self) -> None:
        self._watch.listen(self.wake)
        try:
            while True:
                await self.report()
                await self._woken.wait()
                self._woken.clear()
        finally:
            self._watch.listen(None)

    async def report(self) -> None:
        """One alert for each finding that is not told yet. Logs a failure and goes on; the next report asks again."""
        for finding in self._watch.findings():
            try:
                for alert in self._alerts.check_second_instance(finding):
                    if await self._deliver(alert) is True:
                        self._watch.told(finding)
            except Exception:
                logger.warning(
                    "AD-1449: the alert %s for %s was not delivered", finding.kind, finding.did or "the witness",
                    exc_info=True,
                )


def start_instance_alerts(
    registry: object, *, alerts: SecondInstanceAlerts | None, router: Any,
) -> InstanceAlerts | None:
    """Begin to tell what the start found, and what arrives. The caller keeps what it returns, and stops it with the ship.

    It waits for nothing: the caller has it before the first alert is sent, and cannot be cancelled in between.
    None, and the log has it alone, without Bridge alerts or a Ward Room router. ``registry`` is the ship's identity
    registry; a test double without a real watch is passed over.
    """
    watch = getattr(registry, "instance_watch", None)
    if not isinstance(watch, InstanceWatch) or alerts is None or router is None:
        return None
    reporter = InstanceAlerts(watch, alerts=alerts, deliver=router.deliver_bridge_alert)
    reporter.start()
    return reporter
```

### S-3: `src/probos/identity.py` (14 blocks)

S-3.1, a type (base `:35`).

SEARCH:
```python
from collections.abc import Callable, Mapping, Sequence
```
REPLACE:
```python
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
```

S-3.2, the imports (base `:42-43`).

SEARCH:
```python
from probos.identity_writer import IdentityWriter
```
REPLACE:
```python
from probos.identity_instances import InstanceWatch
from probos.identity_writer import IdentityUnitUnsettled, IdentityWriter, UnitConnection
```

S-3.3, the one statement that writes a departure, for the transfer and for the start (base `:423`).

SEARCH:
```python
class _Refused(Exception):
```
REPLACE:
```python
async def _insert_departure(db: UnitConnection, departure: IdentityDeparture) -> None:
    """AD-1383: one departure's row, in the caller's unit. The primary key refuses a second one for the same DID."""
    await db.execute(
        "INSERT INTO identity_departures "
        "(did, agent_uuid, departed_at, target_instance_did, certificate_hash) VALUES (?, ?, ?, ?, ?)",
        (
            departure.did, departure.agent_uuid, departure.departed_at,
            departure.target_instance_did, departure.certificate_hash,
        ),
    )


class _Refused(Exception):
```

S-3.4, the constructor (base `:548`).

SEARCH:
```python
        transfer_marks: TransferMarks | None = None,
```
REPLACE:
```python
        transfer_marks: TransferMarks | None = None,
        instance_watch: InstanceWatch | None = None,
```

S-3.5, its state (base `:560`).

SEARCH:
```python
        self._departures: dict[str, IdentityDeparture] = {}  # AD-1383: did -> its transfer away from this ship
```
REPLACE:
```python
        self._departures: dict[str, IdentityDeparture] = {}  # AD-1383: did -> its transfer away from this ship
        self._instances = instance_watch  # AD-1449: the witness of departures; None keeps every path as it was before it
```

S-3.6, the start (base `:660`; right after the departures were read and named in the log).

SEARCH:
```python
            # AD-443b: Load foreign-chain snapshots.
```
REPLACE:
```python
            # AD-1449: what the witness knows and this database does not: it is probably a copy from before a transfer.
            if self._instances is not None:
                missing = self._instances.reconcile(
                    dict(self._departures), {cert.did for cert in self._uuid_cache.values()},
                )
                for left in missing:
                    self._departures[left.did] = left  # refused from here on, whatever becomes of the row
                again = [left for left in missing if not left.unfinished]
                if again:
                    try:
                        async with self._writer.unit() as db:
                            for left in again:
                                await _insert_departure(db, left)
                    except Exception:  # noqa: BLE001 -- log-and-degrade: memory refuses them, and the next start tries again
                        logger.error(
                            "AD-1449: %d departure(s) that the witness holds could not be written to identity.db again; "
                            "they are refused while this ship runs, and the next start tries once more",
                            len(again), exc_info=True,
                        )

            # AD-443b: Load foreign-chain snapshots.
```

S-3.7, what the transfer promises (base `:1381`).

SEARCH:
```python
        transfer raises IdentityDeparted before anything is signed.
```
REPLACE:
```python
        transfer raises IdentityDeparted before anything is signed.

        AD-1449: the witness has the departure before the key signs, and a
        witness that cannot be written raises its own error: nothing is signed
        or written then, and the identity stays.
```

S-3.8, the mark goes with the commit, and a failure takes the entry out (base `:1424-1426`).

SEARCH:
```python
            self._departures[departure.did] = departure

        async with self._ledger_lock if self._key_binding is not None else contextlib.nullcontext():  # BF-885 held through the unit, and as before only when signed
```
REPLACE:
```python
            self._departures[departure.did] = departure
            if self._instances is not None:  # AD-1449 in the unit's end, so before anybody can read the certificate
                self._instances.left(departure)

        async with (
            self._transfer_attempt(departure),  # AD-1449 outermost: it sees how the unit ended
            self._ledger_lock if self._key_binding is not None else contextlib.nullcontext(),  # BF-885 held through the unit, and as before only when signed
        ):
```

S-3.9, the words for an earlier transfer (base `:1431`).

SEARCH:
```python
                        f"Cannot issue transfer certificate: {cert.did} was transferred to {gone.target_instance_did} "
```
REPLACE:
```python
                        f"Cannot issue transfer certificate: {cert.did} {gone.how} to {gone.target_instance_did} "
```

S-3.10, the witness comes first (base `:1432-1433`).

SEARCH:
```python
                        f"(certificate {gone.certificate_hash}) and no longer acts on this ship"
                    )
```
REPLACE:
```python
                        f"(certificate {gone.certificate_hash}) and no longer acts on this ship"
                    )
                if self._instances is not None:  # AD-1449 before the key signs: a process that ends from here on leaves a refusal
                    self._instances.leaving(departure)
```

S-3.11, the statement moves to S-3.3 (base `:1465-1472`).

SEARCH:
```python
                await db.execute(  # AD-1383 the primary key refuses a second departure too
                    "INSERT INTO identity_departures "
                    "(did, agent_uuid, departed_at, target_instance_did, certificate_hash) VALUES (?, ?, ?, ?, ?)",
                    (
                        departure.did, departure.agent_uuid, departure.departed_at,
                        departure.target_instance_did, departure.certificate_hash,
                    ),
                )
```
REPLACE:
```python
                await _insert_departure(db, departure)
```

S-3.12, somebody born here arrives (base `:1508-1511`). `expected_hash` is the hash that the call computed above and found equal to the certificate's. Without a watch the line of the log stays as slice 1 wrote it.

SEARCH:
```python
            if cert.agent_uuid in self._uuid_cache or any(born.did == cert.did for born in self._uuid_cache.values()):
                logger.warning(
                    "AD-1383: transfer certificate rejected: %s was born on this ship; cert not imported", cert.did,
                )
```
REPLACE:
```python
            if cert.agent_uuid in self._uuid_cache or any(born.did == cert.did for born in self._uuid_cache.values()):
                born_did = cert.did
                if self._instances is not None:  # AD-1449 by the DID of this ship's own record: the certificate's is a claim
                    born_did = self._uuid_cache[cert.agent_uuid].did if cert.agent_uuid in self._uuid_cache else cert.did
                    self._instances.presented(born_did, expected_hash)
                logger.warning(
                    "AD-1383: transfer certificate rejected: %s was born on this ship; cert not imported", born_did,
                )
```

S-3.13, the words for a post (base `:1657`).

SEARCH:
```python
                    raise _Refused(f"{cert.did} was transferred to {left.target_instance_did} and gets no post here")
```
REPLACE:
```python
                    raise _Refused(f"{cert.did} {left.how} to {left.target_instance_did} and gets no post here")
```

S-3.14, three members (base `:1699`).

SEARCH:
```python
    async def forget_foreign_chain(self, origin_ship_did: str) -> int:
```
REPLACE:
```python
    @property
    def instance_watch(self) -> InstanceWatch | None:
        """AD-1449: what this registry knows of second instances, for the alerts."""
        return self._instances

    def end_unfinished(self, slot_id: str) -> None:
        """AD-1449: end the unfinished transfer of the identity that holds ``slot_id``, by the Captain's word.

        The witness first: when its entry cannot be taken out, that error is raised and the identity stays refused.
        ``ValueError`` when there is no unfinished transfer; a departure is never ended here.
        """
        left = self.departure_at(slot_id)
        if left is None or not left.unfinished or self._instances is None:
            raise ValueError(f"AD-1449: {slot_id} has no unfinished transfer")
        self._instances.withdraw(left)
        del self._departures[left.did]

    @contextlib.asynccontextmanager
    async def _transfer_attempt(self, departure: IdentityDeparture) -> AsyncIterator[None]:
        """AD-1449: a transfer that failed is taken to have been rolled back, so its entry leaves the witness. One whose
        outcome is not known keeps it, and so does one whose caller was cancelled: it may have committed."""
        try:
            yield
        except IdentityUnitUnsettled:  # AD-1449 the unit may still commit, and ends the mark itself then
            raise
        except Exception:
            if self._instances is not None:
                self._instances.stayed(departure)
            raise

    async def forget_foreign_chain(self, origin_ship_did: str) -> int:
```

### S-4: `src/probos/agent_stop.py` (9 blocks)

S-4.1, the module's account (base `:22`).

SEARCH:
```python
registry's (``probos.identity_departure``), nothing is written here and nobody lifts it here.
```
REPLACE:
```python
registry's (``probos.identity_departure``), nothing is written here and nobody lifts it here.
AD-1449: a transfer that was begun and not finished refuses in the same way, and that one the
Captain lifts: ``lift_stop`` has the registry end it.
```

S-4.2, the mark of its id (base `:57`).

SEARCH:
```python
MAX_REASON_CHARS: Final = 500
```
REPLACE:
```python
MAX_REASON_CHARS: Final = 500
UNFINISHED_ID: Final = "unfinished-"  # AD-1449: how the id of an unfinished transfer begins; a departure's is ``transfer-``
```

S-4.3, the words (base `:153`).

SEARCH:
```python
def _valid_reason(reason: object) -> str:
```
REPLACE:
```python
def _away(stop_id: str) -> str:
    """What is said of a crew member whose record is no order (AD-1383, AD-1449)."""
    return "has an unfinished transfer to another ship" if stop_id.startswith(UNFINISHED_ID) else "was transferred to another ship"


def _valid_reason(reason: object) -> str:
```

S-4.4, for a sender (base `:250`).

SEARCH:
```python
                f"Not delivered: the crew member at {self.agent_id} was transferred to another ship "
```
REPLACE:
```python
                f"Not delivered: the crew member at {self.agent_id} {_away(self.stop_id)} "
```

S-4.5, for a thread (base `:274`).

SEARCH:
```python
                f"{callsign} was transferred to another ship ({self.stop_id}, since {_utc(self.issued_at)}) and no "
```
REPLACE:
```python
                f"{callsign} {_away(self.stop_id)} ({self.stop_id}, since {_utc(self.issued_at)}) and no "
```

S-4.6, the record (base `:320-325`).

SEARCH:
```python
        stop_id=f"transfer-{departure.certificate_hash[:16]}",
        agent_id=agent_id,
        reason=(
            f"{departure.did} was transferred to {departure.target_instance_did} "
            f"(certificate {departure.certificate_hash})"
        ),
```
REPLACE:
```python
        stop_id=f"{UNFINISHED_ID if departure.unfinished else 'transfer-'}{departure.certificate_hash[:16]}",
        agent_id=agent_id,
        reason=(
            f"{departure.did} {departure.how} to {departure.target_instance_did} "
            f"(certificate {departure.certificate_hash})"
            + (". Lift it only if that certificate reached no other ship." if departure.unfinished else "")
        ),
```

S-4.7, the note of a lifted order (base `:336`).

SEARCH:
```python
        "The Captain's order is lifted, but dispatch is not restored: this crew member was transferred to another ship "
```
REPLACE:
```python
        f"The Captain's order is lifted, but dispatch is not restored: this crew member {_away(standing.stop_id)} "
```

S-4.8, the Captain's word (base `:515`).

SEARCH:
```python
            if record.issued_by == IDENTITY_TRANSFER:  # AD-1383: lifting it would let two instances act as one person
```
REPLACE:
```python
            if record.stop_id.startswith(UNFINISHED_ID) and self._departures is not None:  # AD-1449: no certificate of it is known here
                self._departures.end_unfinished(agent_id)  # raises when the witness cannot be written: the agent stays refused
                ended_at, counted = self._clock(), self._refused.pop(record.stop_id, {})
                logger.warning(
                    "AD-1449: the Captain ended the unfinished transfer of %s (%s); it acts on this ship again",
                    agent_id, record.stop_id,
                )
                cancellation = await self._record_lifted(record, ended_at, counted)
                if cancellation is not None:
                    raise cancellation
                return StopLifted(record, ended_at, counted)
            if record.issued_by == IDENTITY_TRANSFER:  # AD-1383: lifting it would let two instances act as one person
```

S-4.9, the cause in a few words, for S-9 to S-11 (base `:247`; finding 4).

SEARCH:
```python
    def sender_text(self) -> str:
```
REPLACE:
```python
    @property
    def cause(self) -> str:
        """AD-1449: what stops the agent, to follow a name or "the colleague". Never the Captain's reason."""
        return _away(self.stop_id) if self.issued_by == IDENTITY_TRANSFER else "is stopped by the Captain's order"

    def sender_text(self) -> str:
```

### S-5: `src/probos/bridge_alerts.py` (2 blocks)

S-5.1, a type (base `:25-26`).

SEARCH:
```python
if TYPE_CHECKING:
    from probos.knowledge.records_git_reading import RecordsGitReading
```
REPLACE:
```python
if TYPE_CHECKING:
    from probos.identity_instances import InstanceFinding
    from probos.knowledge.records_git_reading import RecordsGitReading
```

S-5.2, the alert (base `:1273`).

SEARCH:
```python
    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
```
REPLACE:
```python
    def check_second_instance(self, finding: InstanceFinding) -> list[BridgeAlert]:
        """AD-1449 (#1949): a crew identity may act in two places, or the record that would show it cannot be read.

        ``InstanceAlerts`` (``probos.identity_instances``) asks once per finding; ``_should_emit`` applies AD-580 and the
        cooldown. The text is the finding's: ids, a time and what to do.
        """
        key = f"second_instance:{finding.kind}:{finding.did}"
        if not self._should_emit(key):
            return []
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ALERT,  # AD-1449: the Captain decides about a fork
            source="identity_instances",
            alert_type=f"second_instance_{finding.kind}",
            title=finding.title,
            detail=finding.detail,
            department=None,
            dedup_key=key,
        )
        self._record(a)
        return [a]

    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
```

### S-6: `src/probos/startup/infrastructure.py` (1 block)

Base `:170-172`.

SEARCH:
```python
        identity_registry = AgentIdentityRegistry(
            data_dir=data_dir, key_binding=identity_key_binding, transfer_marks=transfer_marks,
        )
```
REPLACE:
```python
        # AD-1449: the witness of departures, beside the data directory. Its file is made at the first departure.
        from probos.identity_instances import DepartureWitness, InstanceWatch

        identity_registry = AgentIdentityRegistry(
            data_dir=data_dir, key_binding=identity_key_binding, transfer_marks=transfer_marks,
            instance_watch=InstanceWatch(DepartureWitness.beside(data_dir)),
        )
```

### S-7: `src/probos/startup/finalize.py` (1 block)

Base `:6693`. The router was built above it, and the crew's first proactive cycle comes below it. The comment that the block anchors on is the only one with its text. **No `await` in the statement** (finding 13): `start_instance_alerts` is a plain function, so the runtime has the worker in the same step that makes its task, and a `shutdown()` that runs after a start was cancelled or failed below this line finds it. The opening alert goes out from the task, while the rest of the phase runs.

SEARCH:
```python
    # BF-125: Subscribe to GAME_COMPLETED to clean both players' working memory
```
REPLACE:
```python
    # AD-1449 (#1949): what the identity registry found at its start, and what arrives later, told to the Captain.
    # It waits for nothing, so the runtime holds it before the first alert; shutdown() stops it before the Ward Room.
    from probos.identity_instances import start_instance_alerts

    runtime.instance_alerts = start_instance_alerts(runtime.identity_registry, alerts=runtime.bridge_alerts, router=ward_room_router)

    # BF-125: Subscribe to GAME_COMPLETED to clean both players' working memory
```

### S-8: `src/probos/startup/shutdown.py` (1 block)

Base `:1925`, between the two other loops that post to the Ward Room (2.6). A plain `try`, as the block above it has.

SEARCH:
```python
    # AD-628i S2 (#1928): stop the drill due check before the Ward Room it posts to and the store it writes. A
```
REPLACE:
```python
    # AD-1449 (#1949): stop the alerts of second instances before the Ward Room that they post to. A delivery in progress is
    # cancelled; what the start found and nobody was told stays owed in the witness. getattr, as its neighbours.
    instance_alerts = getattr(runtime, "instance_alerts", None)
    if instance_alerts is not None:
        try:
            await instance_alerts.stop()
        except Exception:
            logger.warning("AD-1449: instance_alerts.stop() failed", exc_info=True)
        runtime.instance_alerts = None

    # AD-628i S2 (#1928): stop the drill due check before the Ward Room it posts to and the store it writes. A
```

### S-9: `src/probos/agent_work.py` (2 blocks)

S-9.1, what the chief is told (base `:383-384`).

SEARCH:
```python
                if self._stopped_now(target.slot_id):
                    return AgentWorkRefusal(REFUSAL_ASSIGNEE_STOPPED, "the colleague is stopped by the Captain's order")
```
REPLACE:
```python
                if (stopped := self._stopped_now(target.slot_id)) is not None:  # AD-1449: an order, or a departure
                    return AgentWorkRefusal(REFUSAL_ASSIGNEE_STOPPED, f"the colleague {stopped.cause}")
```

S-9.2, the question gives the record back (base `:538-540`). Its three other callers ask for its truth only. The call of `standing_stop` stays in this method, which the census of AD-1343 names (`tests/fixtures/ad1343_seam_registry.py`).

SEARCH:
```python
    def _stopped_now(self, slot_id: str) -> bool:
        """AD-1343: whether a colleague is stopped; asked of many candidates, so nothing is counted."""
        return standing_stop(self._stop_gate, slot_id) is not None
```
REPLACE:
```python
    def _stopped_now(self, slot_id: str) -> StopRecord | None:
        """AD-1343: what stops a colleague, or None; asked of many candidates, so nothing is counted."""
        return standing_stop(self._stop_gate, slot_id)
```

### S-10: `src/probos/agent_work_runner.py` (1 block)

Base `:657-659`.

SEARCH:
```python
            except AgentStopped:
                if record.kind == KIND_REQUEST:
                    await self._store.unassign_work_item(item.id, reason="the claimant was stopped by the Captain")
```
REPLACE:
```python
            except AgentStopped as refused:  # AD-1449: by an order, or because the claimant left
                if record.kind == KIND_REQUEST:
                    await self._store.unassign_work_item(item.id, reason=f"the claimant {refused.record.cause}")
```

### S-11: `src/probos/cognitive/crew_verifier.py` (1 block)

Base `:2193-2195`.

SEARCH:
```python
                        "AD-1343: correction %d of child %s was admitted but not executed: its producer %s is "
                        "stopped by the Captain's order",
                        attempt_index, current.work_item_id, current.agent_id,
```
REPLACE:
```python
                        "AD-1343: correction %d of child %s was admitted but not executed: its producer %s %s",
                        attempt_index, current.work_item_id, current.agent_id, stop_refusal.record.cause,
```

### T-1: new file `tests/test_ad1449_a_second_instance.py`

The new module is imported inside each test, so that a case fails on the base by itself and the file is still read.

```python
"""AD-1449 (#1949, AD-1383 slice 2): a copy of the data from before a transfer, and a second instance that shows itself.

The registry, its identity.db, the key binding, the stop service, the backup service, the federation bridge and the Bridge
alert service are the real ones, on ``tmp_path``. A restore is what a person does: files are copied back while the ship is
stopped. The last test boots three real ships, one after the other, on one data directory. Nothing in production issues a
transfer yet, so the tests call ``issue_transfer_certificate`` themselves. The three texts that named the Captain for every
stop are read where they come out, on the rigs of AD-1343 and AD-1347.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import shutil
import sqlite3
from collections.abc import AsyncIterator
from functools import partial
from importlib import import_module
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath
from types import SimpleNamespace
from typing import Any

import pytest

from probos.agent_stop import LIFT_NOTE, SEAMS, AgentStopped, AgentStopService, active_stop
from probos.agent_work_tags import apply_agent_work_tags
from probos.bridge_alerts import AlertSeverity, BridgeAlert, BridgeAlertService
from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.config import AuthConfig, SystemConfig
from probos.crew_profile import Rank
from probos.identity import AgentBirthCertificate, AgentIdentityRegistry, generate_ship_did
from probos.identity_departure import IDENTITY_TRANSFER, IdentityDeparted, IdentityDeparture
from probos.identity_key_binding import IdentityKeyBinding
from probos.identity_key_store import KeyringKeyStore
from probos.identity_writer import IdentityUnitUnsettled
from probos.infrastructure.backup import BackupService
from probos.mobility import TransferCertificate
from probos.types import FederationMessage
from tests.test_ad479_federation_hardening import _make_single_bridge
from tests.test_ad1196_did_key_binding import _birth, _DuckKeyring, _FailingFactory, _registry
from tests.test_ad1197_signed_envelopes import _RecordingIntentBus, _Wire
from tests.test_ad1198_identity_continuity import _exchange, _exchange_bridge, _pinned_pair, _until
from tests.test_ad1200_instruction_file_access import _junction
from tests.test_ad1343_agent_stop import AGENT, STOPS, TOKEN, _bearer, _client, _service
from tests.test_ad1343_agent_stop_crew import _converge_session, _CountingLLM, _Judge, _owned_snapshot, _runtime, _verifier
from tests.test_ad1343_stop_crossing import _crew, _send, _ship
from tests.test_ad1347_s1_agent_work import _ship as _work_ship
from tests.test_ad1347_s3_execution import _pump, _request, _rig, _thread_in, _with_tool
from tests.test_ad1383_one_instance_acts import _DEPARTED, _OUTGOING, ALPHA, BRAVO, SHIP_B, SHIP_C, _departure
from tests.test_bf885_identity_db_units import _rows, _SharedFactory

_AWAY = "transferred to another ship"
_BEGUN = "unfinished transfer to another ship"
_SAID = {"departed": f"was {_AWAY}", "unfinished": f"has an {_BEGUN}"}


def _module() -> Any:
    return import_module("probos.identity_instances")


def _witness(data_dir: Path) -> Any:
    return _module().DepartureWitness.beside(data_dir)


def _held(data_dir: Path) -> dict[str, dict[str, Any]]:
    """What the witness holds on the disk, by DID."""
    path = _witness(data_dir).path
    return json.loads(path.read_text(encoding="utf-8"))["departures"] if path.exists() else {}


@contextlib.asynccontextmanager
async def _home(data_dir: Path, **kwargs: Any) -> AsyncIterator[AgentIdentityRegistry]:
    """A started registry with its witness, as the ship's start builds it; stopped at the end."""
    watch = _module().InstanceWatch(_witness(data_dir))
    async with _registry(data_dir, instance_watch=watch, **kwargs) as registry:
        yield registry


def _kinds(registry: Any) -> list[str]:
    return [finding.kind for finding in registry.instance_watch.findings()]


class _WardRoom:
    """A router that records the alerts it takes. ``answers`` are given first; after them each alert is taken.

    While ``gate`` is not set, a delivery that has ``begun`` waits.
    """

    def __init__(self, *answers: bool) -> None:
        self.taken: list[BridgeAlert] = []
        self.begun, self.asked, self.gate = asyncio.Event(), asyncio.Event(), asyncio.Event()
        self.gate.set()
        self._answers = list(answers)

    async def deliver_bridge_alert(self, alert: BridgeAlert) -> bool:
        self.begun.set()
        await self.gate.wait()
        answer = self._answers.pop(0) if self._answers else True
        if answer:
            self.taken.append(alert)
        self.asked.set()
        return answer


@contextlib.asynccontextmanager
async def _telling(registry: Any, room: _WardRoom) -> AsyncIterator[Any]:
    """The alerts of a ship whose opening round is over, with its real alert service; stopped at the end, as the ship does."""
    reporter = _module().start_instance_alerts(registry, alerts=BridgeAlertService(), router=room)
    assert reporter is not None
    opened, real_report = asyncio.Event(), reporter.report

    async def report() -> None:
        await real_report()
        opened.set()

    reporter.report = report  # in time: the start waits for nothing, so the worker has not had its turn
    try:
        await asyncio.wait_for(opened.wait(), 5)
        yield reporter
    finally:
        await reporter.stop()


async def _told(registry: Any, *answers: bool) -> list[BridgeAlert]:
    """What the Captain is told at this start."""
    room = _WardRoom(*answers)
    async with _telling(registry, room):
        return room.taken


def _alert_tasks() -> list[Any]:
    """The tasks of instance alerts that have not ended."""
    return [task for task in asyncio.all_tasks() if task.get_name() == "ad1449-instance-alerts"]


def _listening(monkeypatch: pytest.MonkeyPatch, watch: Any) -> list[bool]:
    """Each time from now on that somebody begins (True) or ends (False) to listen to ``watch``."""
    seen: list[bool] = []
    real_listen = watch.listen

    def listen(wake: Any) -> None:
        seen.append(wake is not None)
        real_listen(wake)

    monkeypatch.setattr(watch, "listen", listen)
    return seen


def _said_of_a_failed_transfer(caplog: Any) -> list[str]:
    return [line for line in (record.getMessage() for record in caplog.records) if "AD-1449: the transfer of" in line]


def _put_back(database: Path, data_dir: Path) -> None:
    """A person restores one database of a stopped ship."""
    for tail in ("-wal", "-shm"):
        (data_dir / f"identity.db{tail}").unlink(missing_ok=True)
    shutil.copy2(database, data_dir / "identity.db")


async def _restored(data_dir: Path, how: str) -> tuple[AgentBirthCertificate, TransferCertificate]:
    """Alpha and Bravo are born, a copy is made, Alpha is transferred, and the copy is put back."""
    kept = data_dir.parent / "kept"
    async with _home(data_dir) as registry:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
    if how == "snapshot":
        made = BackupService(data_dir=data_dir, backup_root=kept).snapshot()
        assert made.succeeded, made.error
    else:
        shutil.copytree(data_dir, kept)
    async with _home(data_dir) as registry:
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    assert len(_rows(data_dir / "identity.db", _DEPARTED)) == 1  # premise
    if how == "snapshot":
        _put_back(Path(made.snapshot_dir) / "data" / "identity.db", data_dir)
    else:
        shutil.rmtree(data_dir)
        shutil.copytree(kept, data_dir)
    assert _rows(data_dir / "identity.db", _DEPARTED) == []  # premise: the copy does not know that she left
    return alpha, xfer


class _Crash(BaseException):
    """The process ends here: no handler of the ship's code runs after it."""


async def _crashed(data_dir: Path, monkeypatch: pytest.MonkeyPatch, step: str) -> AgentBirthCertificate:
    """Alpha and Bravo are born, and the process ends at ``step`` of Alpha's transfer."""

    def ends(*_args: Any, **_kwargs: Any) -> None:
        raise _Crash

    async with _home(data_dir) as registry:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
        with monkeypatch.context() as patched:
            if step == "before-the-witness":
                patched.setattr(registry.instance_watch, "leaving", ends)
            elif step == "before-the-row":  # the certificate is put in its signed form after the witness and before the rows
                patched.setattr(TransferCertificate, "to_verifiable_credential", ends)
            else:
                patched.setattr(registry.instance_watch, "left", ends)
            with pytest.raises(_Crash):
                await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    return alpha


@pytest.mark.parametrize("how", ["snapshot", "whole-directory"])
async def test_a_copy_from_before_a_transfer_brings_the_departure_back(tmp_path: Path, how: str) -> None:
    data_dir = tmp_path / "a"
    alpha, xfer = await _restored(data_dir, how)
    left = _departure(xfer)
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        record = stops.stop_for(ALPHA)
        assert record is not None and record.issued_by == IDENTITY_TRANSFER
        assert [active_stop(stops, ALPHA, seam) for seam in sorted(SEAMS)] == [record] * len(SEAMS)
        assert stops.stop_for(BRAVO) is None  # nobody else is refused
        assert registry.departed_slots() == {ALPHA: left}
        with pytest.raises(IdentityDeparted):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)
        with pytest.raises(ValueError, match=_AWAY):
            await stops.lift_stop(ALPHA, reason="a departure is not lifted")
        with pytest.raises(ValueError, match="no unfinished transfer"):
            registry.end_unfinished(ALPHA)
        kept = registry.get_by_slot(ALPHA)
        assert kept is not None and kept.did == alpha.did  # her record stays
        assert registry.departure_of(alpha.did) == left and _kinds(registry) == ["restored"]
    db_path = data_dir / "identity.db"
    assert _rows(db_path, _DEPARTED) == [(alpha.did, alpha.agent_uuid, left.departed_at, SHIP_B, xfer.certificate_hash)]
    assert _rows(db_path, _OUTGOING) == []  # no certificate is made up


@pytest.mark.parametrize("kind", ["restored", "unfinished"])
async def test_the_alert_is_raised_once_and_names_ids_and_times_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    data_dir = tmp_path / "a"
    if kind == "restored":
        alpha, _ = await _restored(data_dir, "snapshot")
    else:
        alpha = await _crashed(data_dir, monkeypatch, "before-the-row")
    certificate = _held(data_dir)[alpha.did]["certificate_hash"]
    async with _home(data_dir) as registry:
        assert await _told(registry, False) == []  # the Ward Room did not take it: it is still owed
    async with _home(data_dir) as registry:
        (alert,) = await _told(registry)
    async with _home(data_dir) as registry:
        assert registry.departure_of(alpha.did) is not None  # premise: the state lasts
        assert await _told(registry) == []
    assert (alert.severity, alert.alert_type) == (AlertSeverity.ALERT, f"second_instance_{kind}")
    text = f"{alert.title}\n{alert.detail}"
    assert alpha.did in text and certificate[:16] in text and "/api/stops" in text
    assert "Alpha" not in text and str(tmp_path) not in text


@pytest.mark.parametrize("step", ["before-the-witness", "before-the-row", "after-the-commit"])
async def test_a_crash_at_each_step_refuses_or_leaves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str,
) -> None:
    data_dir = tmp_path / "a"
    alpha = await _crashed(data_dir, monkeypatch, step)
    began, written = step != "before-the-witness", step == "after-the-commit"
    assert [entry["unfinished"] for entry in _held(data_dir).values()] == [True] * began
    db_path = data_dir / "identity.db"
    assert (len(_rows(db_path, _DEPARTED)), len(_rows(db_path, _OUTGOING))) == (written, written)
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        assert (stops.stop_for(ALPHA) is not None) is began  # refused as soon as the witness has it
        assert stops.stop_for(BRAVO) is None
        left = registry.departure_of(alpha.did)
        assert (left is not None and left.unfinished) is (began and not written)
        assert _kinds(registry) == (["unfinished"] if began and not written else [])
    assert [entry["unfinished"] for entry in _held(data_dir).values()] == [not written] * began
    assert len(_rows(db_path, _DEPARTED)) == written  # an unfinished transfer is no departure: no row is made


async def test_the_witness_is_written_before_the_key_signs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = tmp_path / "a"
    binding = IdentityKeyBinding(KeyringKeyStore(backend=_DuckKeyring()), recovery_public_key="")
    async with _home(data_dir, key_binding=binding) as registry:
        alpha = await _birth(registry, "Alpha")
        chain = await registry.export_chain()
        seen: list[bool] = []
        real_sign = binding.sign_record_locked

        async def watched(credential: dict[str, Any], **kwargs: Any) -> Any:
            seen.append(_held(data_dir)[alpha.did]["unfinished"])
            return await real_sign(credential, **kwargs)

        monkeypatch.setattr(binding, "sign_record_locked", watched)
        path = _witness(data_dir).path
        in_the_way = path.with_name(f"{path.name}.tmp")
        in_the_way.mkdir()  # the witness cannot be written
        with pytest.raises(OSError):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert seen == [] and await registry.export_chain() == chain
        assert registry.departure_of(alpha.did) is None and _held(data_dir) == {}
        assert _rows(data_dir / "identity.db", _OUTGOING) == []
        in_the_way.rmdir()
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert seen == [True]  # one signature, and the witness had the entry by then
        assert registry.departure_of(alpha.did) == _departure(xfer)
        assert _held(data_dir)[alpha.did]["unfinished"] is False


async def test_a_transfer_that_fails_leaves_no_entry(tmp_path: Path) -> None:
    data_dir = tmp_path / "a"
    factory = _FailingFactory("INSERT INTO identity_departures")
    async with _home(data_dir, connection_factory=factory) as registry:
        alpha = await _birth(registry, "Alpha")
        factory.arm()
        with pytest.raises(sqlite3.OperationalError, match="injected write failure"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert _held(data_dir) == {} and registry.departure_of(alpha.did) is None  # she stays, also after a restart
        assert factory.connection is not None
        factory.connection.armed = False
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    async with _home(data_dir) as again:
        assert again.departure_of(alpha.did) == _departure(xfer)
        assert _kinds(again) == []  # an ordinary departure is no alert


async def test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    data_dir = tmp_path / "a"
    factory = _FailingFactory("INSERT INTO identity_departures")
    async with _home(data_dir, connection_factory=factory) as registry:
        alpha = await _birth(registry, "Alpha")
        path = _witness(data_dir).path
        in_the_way, real_leaving = path.with_name(f"{path.name}.tmp"), registry.instance_watch.leaving

        def leaving(departure: IdentityDeparture) -> None:
            real_leaving(departure)
            in_the_way.mkdir()  # from here on the witness can be read and not written

        monkeypatch.setattr(registry.instance_watch, "leaving", leaving)
        factory.arm()
        with pytest.raises(sqlite3.OperationalError, match="injected write failure"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        (said,) = _said_of_a_failed_transfer(caplog)
        assert alpha.did in said and "still in the witness" in said and "if one remains" not in said
        assert registry.departure_of(alpha.did) is None  # not before the next start
    in_the_way.rmdir()
    async with _home(data_dir) as again:
        left = again.departure_of(alpha.did)
        assert left is not None and left.unfinished  # the log was right


async def test_an_unknown_outcome_keeps_the_entry_until_it_is_known(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    data_dir = tmp_path / "a"
    factory = _SharedFactory()
    async with _home(data_dir, connection_factory=factory) as registry:
        alpha = await _birth(registry, "Alpha")
        gate = factory.shared.hold = asyncio.Event()  # the transfer's COMMIT waits for the gate
        ended, real_left = asyncio.Event(), registry.instance_watch.left

        def left(departure: IdentityDeparture) -> None:  # the last thing that the unit does once it has committed
            real_left(departure)
            ended.set()

        monkeypatch.setattr(registry.instance_watch, "left", left)
        monkeypatch.setattr("probos.identity_writer.IDENTITY_UNIT_SETTLE_S", 0.2)
        try:
            with pytest.raises(IdentityUnitUnsettled):
                await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
            during = {did: entry["unfinished"] for did, entry in _held(data_dir).items()}
        finally:
            gate.set()
        await asyncio.wait_for(ended.wait(), 10)
        assert during == {alpha.did: True} and registry.departure_of(alpha.did) is not None
        assert _held(data_dir)[alpha.did]["unfinished"] is False  # it did commit, and the mark went with it


async def test_a_failed_attempt_takes_out_its_own_entry_only(tmp_path: Path) -> None:
    data_dir = tmp_path / "a"
    watch = _module().InstanceWatch(_witness(data_dir))
    first = IdentityDeparture("did:probos:ship-a:1", "1", 1_790_000_000.0, SHIP_B, "a" * 64)
    later = IdentityDeparture("did:probos:ship-a:1", "1", 1_790_000_001.0, SHIP_C, "b" * 64)
    watch.leaving(first)
    watch.stayed(first)
    assert _held(data_dir) == {}
    watch.leaving(later)
    watch.stayed(first)  # the first attempt is told late that it failed
    assert _held(data_dir)[later.did]["certificate_hash"] == later.certificate_hash
    watch.left(later)
    watch.stayed(later)  # a second attempt inside one tick of the clock has the same hash and is refused
    assert _held(data_dir)[later.did]["unfinished"] is False


async def test_the_captain_ends_an_unfinished_transfer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = tmp_path / "a"
    alpha = await _crashed(data_dir, monkeypatch, "before-the-row")
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        record = stops.stop_for(ALPHA)
        assert record is not None and SHIP_B in record.reason and "Lift it only if" in record.reason
        for text in (record.sender_text(), record.notice("Alpha")):
            assert _BEGUN in text and "Captain" not in text and SHIP_B not in text
        with pytest.raises(IdentityDeparted, match="unfinished transfer"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)
        assert list(_held(data_dir)) == [alpha.did] and _kinds(registry) == ["unfinished"]  # a refused attempt takes nothing out
        posted, why = await registry.reassign_slot(alpha.agent_uuid, "slot-New")
        assert posted is False and "unfinished transfer" in why
        runtime = SimpleNamespace(
            agent_stops=stops, config=SystemConfig(auth=AuthConfig(crew_scope_token=TOKEN)), identity_registry=registry,
        )
        async with _client(runtime) as client:
            unasked = await client.post(f"{STOPS}/{ALPHA}/lift", json={"reason": "it never left"})
            assert unasked.status_code == 401 and stops.stop_for(ALPHA) == record
            lifted = await client.post(f"{STOPS}/{ALPHA}/lift", json={"reason": "it never left"}, headers=_bearer())
        assert lifted.status_code == 200, lifted.text
        assert lifted.json()["note"] == LIFT_NOTE and lifted.json()["stop"]["stop_id"] == record.stop_id
        assert stops.stop_for(ALPHA) is None and registry.departure_of(alpha.did) is None
        assert _kinds(registry) == []
    assert _held(data_dir) == {}
    async with _home(data_dir) as again:
        assert again.departure_of(alpha.did) is None and _kinds(again) == []
        xfer = await again.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)
        assert again.departure_of(alpha.did) == _departure(xfer)


async def test_a_captains_order_over_an_unfinished_transfer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = tmp_path / "a"
    await _crashed(data_dir, monkeypatch, "before-the-row")
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        begun = stops.stop_for(ALPHA)
        assert begun is not None and begun.issued_by == IDENTITY_TRANSFER  # premise
        order = (await stops.issue_stop(ALPHA, reason="an order")).record
        runtime = SimpleNamespace(
            agent_stops=stops, config=SystemConfig(auth=AuthConfig(crew_scope_token=TOKEN)), identity_registry=registry,
        )
        notes: list[str] = []
        async with _client(runtime) as client:
            for standing in (order, begun):  # the order first, then what was under it
                assert stops.stop_for(ALPHA) == standing
                lifted = await client.post(f"{STOPS}/{ALPHA}/lift", json={"reason": "x"}, headers=_bearer())
                assert lifted.status_code == 200, lifted.text
                notes.append(lifted.json()["note"])
        assert stops.stop_for(ALPHA) is None
    assert _BEGUN in notes[0] and "Dispatch is restored" not in notes[0]
    assert notes[1] == LIFT_NOTE


async def test_an_entry_that_cannot_be_taken_out_keeps_the_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    data_dir = tmp_path / "a"
    alpha = await _crashed(data_dir, monkeypatch, "before-the-row")
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        record = stops.stop_for(ALPHA)
        assert record is not None  # premise
        path = _witness(data_dir).path
        path.with_name(f"{path.name}.tmp").mkdir()  # the witness cannot be written
        runtime = SimpleNamespace(
            agent_stops=stops, config=SystemConfig(auth=AuthConfig(crew_scope_token=TOKEN)), identity_registry=registry,
        )
        async with _client(runtime) as client:
            lifted = await client.post(f"{STOPS}/{ALPHA}/lift", json={"reason": "x"}, headers=_bearer())
        assert lifted.status_code == 503
        assert stops.stop_for(ALPHA) == record
    assert list(_held(data_dir)) == [alpha.did]


@pytest.mark.parametrize("who", ["departed", "present", "renamed"])
async def test_an_identity_born_here_that_arrives_raises_one_alert(
    tmp_path: Path, caplog: Any, who: str,
) -> None:
    async with _home(tmp_path / "a") as home:
        alpha, bravo = await _birth(home, "Alpha"), await _birth(home, "Bravo")
        cert = await home.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        born = alpha
        if who != "departed":  # a certificate that this ship never issued, for somebody who is here
            born = bravo
            did = bravo.did if who == "present" else "did:probos:elsewhere:please-read-this"
            cert = TransferCertificate.from_dict({**cert.to_dict(), "did": did, "agent_uuid": bravo.agent_uuid})
            cert.certificate_hash = cert.compute_hash()
        chain = await home.export_chain()
        room = _WardRoom()
        bridge = _make_single_bridge(identity_registry=home)  # wired by hand: the ship's own way is the next test's
        answers: list[FederationMessage] = []

        async def _sent(_peer: str, message: FederationMessage) -> None:
            answers.append(message)

        bridge._transport.send_to_peer = _sent
        async with _telling(home, room):
            assert room.taken == []  # premise
            with caplog.at_level(logging.WARNING):
                for number in range(3):
                    await bridge.handle_inbound(FederationMessage(
                        type="transfer_request", source_node="node-b", message_id=f"ad1449-{number}",
                        payload={"cert_dict": cert.to_dict(), "chain_blocks": chain}, timestamp=1.0,
                    ))
                    await asyncio.wait_for(room.asked.wait(), 5)
        assert [answer.payload["accepted"] for answer in answers] == [False] * 3
        assert "was born on this ship" in answers[0].payload["message"]
        (alert,) = room.taken
        assert alert.alert_type == "second_instance_presented"
        assert born.did in alert.detail and cert.certificate_hash[:16] in alert.detail
        assert "please-read-this" not in f"{alert.title}\n{alert.detail}"
        logged = [record.getMessage() for record in caplog.records]
        assert len([line for line in logged if "was born on this ship" in line and born.did in line]) == 3
        assert not any("please-read-this" in line for line in logged)  # no word of the other ship
        assert home.instance_watch is not None and home.instance_watch.findings() == []
        assert home.departure_of(bravo.did) is None  # who is here goes on acting


@pytest.mark.parametrize("case", ["armed", "armed-own-certificate", "unarmed"])
async def test_what_reaches_the_alert_through_the_federation_bridge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """The bridge has what ``organize_fleet`` gives it: no registry, and an identity exchange only with peer admission."""

    def watched(data_dir: Path, **kwargs: Any) -> AgentIdentityRegistry:  # each ship with its witness
        return AgentIdentityRegistry(
            data_dir=data_dir, instance_watch=_module().InstanceWatch(_witness(data_dir)), **kwargs,
        )

    monkeypatch.setattr("tests.test_ad1196_did_key_binding.AgentIdentityRegistry", watched)
    wire, room = _Wire(), _WardRoom()
    async with contextlib.AsyncExitStack() as stack:
        peer, home, pin, _ = await _pinned_pair(stack, wire, tmp_path)  # ship-a and ship-b, each pinned by the other
        exchange = _exchange(home, {"node-a": pin})
        stack.push_async_callback(exchange.stop)
        there = await _exchange_bridge(stack, peer, None, _RecordingIntentBus("node-a"), peer="node-b")
        await _exchange_bridge(
            stack, home, None if case == "unarmed" else exchange, _RecordingIntentBus("node-b"), peer="node-a",
        )
        alpha = await _birth(peer.registry, "Alpha")
        born = await _birth(home.registry, "Bravo", instance_id="ship-b")
        if case == "armed-own-certificate":  # what this ship gave her when she left comes back
            cert = await home.registry.issue_transfer_certificate(born.agent_uuid, generate_ship_did("ship-a"))
        else:  # the peer's own certificate, with somebody of this ship put into it: no code of ProbOS makes such a one
            cert = await peer.registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
            cert = TransferCertificate.from_dict({**cert.to_dict(), "did": born.did, "agent_uuid": born.agent_uuid})
            cert.certificate_hash = cert.compute_hash()
        async with _telling(home.registry, room):
            answer = await there.request_transfer("node-b", cert, await peer.registry.export_chain())
            if case == "armed":
                await asyncio.wait_for(room.asked.wait(), 5)
            assert home.registry.instance_watch.findings() == []
        assert answer == (False, {
            "armed": f"Certificate subject {born.did} was born on this ship and is not imported",
            "armed-own-certificate": "identity exchange refused (not the sender's ship)",
            "unarmed": "identity_registry not wired",
        }[case])
        assert exchange.refusal_counts == ({"not the sender's ship": 1} if case == "armed-own-certificate" else {})
        assert [alert.alert_type for alert in room.taken] == ["second_instance_presented"] * (case == "armed")
        assert all(born.did in alert.detail and cert.certificate_hash[:16] in alert.detail for alert in room.taken)


async def test_no_backup_holds_the_witness(tmp_path: Path) -> None:
    data_dir, kept = tmp_path / "a", tmp_path / "kept"
    async with _home(data_dir) as registry:
        alpha = await _birth(registry, "Alpha")
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    made = BackupService(data_dir=data_dir, backup_root=kept).snapshot()
    assert made.succeeded, made.error
    names = {path.name for path in kept.rglob("*")}
    assert "identity.db" in names and not any("departures" in name for name in names)
    path = _witness(data_dir).path
    assert path == Path(os.path.realpath(data_dir)).parent / "a.departures.json" and path.is_file()
    assert set(_held(data_dir)[alpha.did]) == {
        "did", "agent_uuid", "departed_at", "target_instance_did", "certificate_hash", "unfinished", "owed",
    }
    assert "Alpha" not in path.read_text(encoding="utf-8")


async def test_a_ship_without_a_departure_writes_nothing(tmp_path: Path, caplog: Any) -> None:
    caplog.set_level(logging.WARNING)
    data_dir = tmp_path / "a"
    for start in range(2):
        async with _home(data_dir) as registry:
            if start == 0:
                await _birth(registry, "Alpha")
            assert registry.departed_slots() == {} and _kinds(registry) == []
            assert await _told(registry) == []
    assert [path.name for path in tmp_path.iterdir()] == ["a"]
    assert _rows(data_dir / "identity.db", _DEPARTED) == []
    assert [record.getMessage() for record in caplog.records if "AD-1449" in record.getMessage()] == []


async def test_a_departure_from_before_the_witness_gets_its_entry(tmp_path: Path) -> None:
    data_dir = tmp_path / "a"
    async with _registry(data_dir) as registry:  # the code of slice 1: no witness
        alpha = await _birth(registry, "Alpha")
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    assert _held(data_dir) == {}  # premise
    async with _home(data_dir) as again:
        assert again.departure_of(alpha.did) == _departure(xfer) and _kinds(again) == []
    entry = _held(data_dir)[alpha.did]
    assert (entry["certificate_hash"], entry["unfinished"], entry["owed"]) == (xfer.certificate_hash, False, False)


async def test_an_entry_of_somebody_not_born_here_refuses_nobody(tmp_path: Path) -> None:
    data_dir = tmp_path / "a"
    other = IdentityDeparture("did:probos:an-older-ship:1", "1", 1_790_000_000.0, SHIP_B, "a" * 64)
    _witness(data_dir).write({other.did: _module().WitnessEntry(other, owed=True)})  # the ship before a reset
    before = _held(data_dir)
    async with _home(data_dir) as registry:
        await _birth(registry, "Alpha")
        assert registry.departure_of(other.did) is None and _kinds(registry) == []
    assert _held(data_dir) == before
    assert _rows(data_dir / "identity.db", _DEPARTED) == []


@pytest.mark.parametrize("content", [b"{not json", b'{"version": 2, "departures": {}}'], ids=["not-json", "other-version"])
async def test_an_unreadable_witness_is_told_and_no_transfer_leaves(tmp_path: Path, content: bytes) -> None:
    data_dir = tmp_path / "a"
    async with _home(data_dir) as registry:
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        await registry.issue_transfer_certificate(bravo.agent_uuid, SHIP_B)
    path = _witness(data_dir).path
    path.write_bytes(content)
    async with _home(data_dir) as registry:
        assert list(registry.departed_slots()) == [BRAVO]  # identity.db still knows her
        with pytest.raises(_module().WitnessUnreadable):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert registry.departure_of(alpha.did) is None
        (alert,) = await _told(registry)
    assert alert.alert_type == "second_instance_unreadable" and str(tmp_path) not in alert.detail
    assert path.read_bytes() == content  # left as it is
    assert len(_rows(data_dir / "identity.db", _OUTGOING)) == 1


@pytest.mark.parametrize("how", ["link", "relative"])
def test_the_witness_lies_beside_the_directory_itself(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str) -> None:
    home = Path(os.path.realpath(tmp_path)) / "ship" / "data"
    home.mkdir(parents=True)
    if how == "link":
        named = tmp_path / "link"
        _junction(named, home)
    else:
        monkeypatch.chdir(home.parent)
        named = Path("data")
    assert _witness(named).path == home.parent / "data.departures.json"


@pytest.mark.parametrize(
    ("home", "place"),
    [
        (PureWindowsPath("D:/ship/data"), PureWindowsPath("D:/ship/data.departures.json")),
        (PureWindowsPath("D:/data"), PureWindowsPath("D:/data.departures.json")),
        (PureWindowsPath("D:/"), None),
        (PureWindowsPath("//server/share/"), None),
        (PurePosixPath("/data"), PurePosixPath("/data.departures.json")),
        (PurePosixPath("/"), None),
    ],
    ids=["windows", "windows-top", "windows-root", "windows-share", "posix-top", "posix-root"],
)
def test_a_root_has_nothing_beside_it(home: PurePath, place: PurePath | None) -> None:
    assert _module().witness_place(home) == place


async def test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    data_dir = tmp_path / "a"
    module = _module()
    with monkeypatch.context() as patched:  # as if the data directory were the root of its drive; no root is touched
        patched.setattr(os.path, "realpath", lambda path, **_kwargs: Path(path).anchor)
        witness = module.DepartureWitness.beside(data_dir)
    assert witness.path is None
    async with _registry(data_dir, instance_watch=module.InstanceWatch(witness)) as registry:
        alpha = await _birth(registry, "Alpha")
        with pytest.raises(module.WitnessUnreadable, match="nothing lies beside it"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert registry.departure_of(alpha.did) is None
        (said,) = _said_of_a_failed_transfer(caplog)
        assert "if one remains" in said and "still in the witness" not in said  # no stop is named that is not there
        (alert,) = await _told(registry)
    assert alert.alert_type == "second_instance_unreadable"
    assert _rows(data_dir / "identity.db", _OUTGOING) == []  # refused before the certificate
    assert [path.name for path in tmp_path.iterdir()] == ["a"]


async def test_a_burst_makes_one_task_and_one_alert(tmp_path: Path) -> None:
    watch, room = _module().InstanceWatch(_witness(tmp_path / "a")), _WardRoom()
    first, second = "did:probos:ship-a:1", "did:probos:ship-a:2"
    room.gate.clear()  # the Ward Room is slow
    async with _telling(SimpleNamespace(instance_watch=watch), room):
        for _ in range(50):
            watch.presented(first, "a" * 64)
        await asyncio.wait_for(room.begun.wait(), 5)
        for _ in range(50):
            watch.presented(first, "a" * 64)  # while the delivery waits
        assert len(_alert_tasks()) == 1
        room.gate.set()
        await asyncio.wait_for(room.asked.wait(), 5)
        room.asked.clear()
        watch.presented(second, "b" * 64)  # the same task goes on, and has told everything before this by then
        await asyncio.wait_for(room.asked.wait(), 5)
        assert len(_alert_tasks()) == 1
        assert [first in alert.detail for alert in room.taken] == [True, False] and watch.findings() == []


async def test_nothing_is_delivered_after_the_alerts_stopped(tmp_path: Path) -> None:
    watch, room = _module().InstanceWatch(_witness(tmp_path / "a")), _WardRoom()
    first, second = "did:probos:ship-a:1", "did:probos:ship-a:2"
    room.gate.clear()
    async with _telling(SimpleNamespace(instance_watch=watch), room) as reporter:
        watch.presented(first, "a" * 64)
        await asyncio.wait_for(room.begun.wait(), 5)
        await reporter.stop()  # the ship stops in the middle of a delivery
        assert _alert_tasks() == []
        room.gate.set()
        watch.presented(second, "b" * 64)  # a certificate that arrives all the same wakes nobody
        await reporter.stop()  # again: nothing
        assert _alert_tasks() == [] and room.taken == []
        assert [finding.did for finding in watch.findings()] == [first, second]  # not told


async def test_a_second_start_makes_no_second_task(tmp_path: Path) -> None:
    watch = _module().InstanceWatch(_witness(tmp_path / "a"))
    async with _telling(SimpleNamespace(instance_watch=watch), _WardRoom()) as reporter:
        reporter.start()
        assert len(_alert_tasks()) == 1
        await reporter.stop()
        assert _alert_tasks() == []


@pytest.mark.parametrize("moment", ["before-it-ran", "in-the-opening-alert", "ship-start-cancelled"])
async def test_a_stop_before_the_opening_alert_is_out_ends_the_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, moment: str,
) -> None:
    watch, room = _module().InstanceWatch(_witness(tmp_path / "a")), _WardRoom()
    first, second = "did:probos:ship-a:1", "did:probos:ship-a:2"
    watch.presented(first, "a" * 64)  # stands for what the ship's start found
    room.gate.clear()
    listening = _listening(monkeypatch, watch)
    ship, rest = SimpleNamespace(), asyncio.Event()

    async def starts() -> None:  # the statement of ``finalize_startup``, then the rest of the ship's start
        ship.instance_alerts = _module().start_instance_alerts(
            SimpleNamespace(instance_watch=watch), alerts=BridgeAlertService(), router=room,
        )
        await rest.wait()

    if moment == "before-it-ran":
        rest.set()
        await starts()  # it waits for nothing, so the worker has not had its turn
        assert not room.begun.is_set()
    else:
        starting = asyncio.create_task(starts())
        await asyncio.wait_for(room.begun.wait(), 5)
        if moment == "ship-start-cancelled":
            starting.cancel()
        rest.set()
        await asyncio.wait({starting}, timeout=5)
        assert starting.cancelled() is (moment == "ship-start-cancelled")
    await ship.instance_alerts.stop()  # as ``shutdown()`` does: the handle is there in each case
    ship.instance_alerts.start()  # too late
    assert _alert_tasks() == [] and listening == ([] if moment == "before-it-ran" else [True, False])
    room.gate.set()
    watch.presented(second, "b" * 64)  # nobody listens
    assert _alert_tasks() == [] and room.taken == []
    assert [finding.did for finding in watch.findings()] == [first, second]


async def test_a_stop_before_a_start_is_honoured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    watch, room = _module().InstanceWatch(_witness(tmp_path / "a")), _WardRoom()
    listening = _listening(monkeypatch, watch)
    reporter = _module().InstanceAlerts(watch, alerts=BridgeAlertService(), deliver=room.deliver_bridge_alert)
    await reporter.stop()
    reporter.start()
    assert _alert_tasks() == [] and listening == []


class _Away:
    """What the stop service asks the identity registry: nobody left until ``leaves`` is called."""

    def __init__(self, kind: str) -> None:
        mark = {"unfinished": True} if kind == "unfinished" else {}
        self._departure = IdentityDeparture("did:probos:ship-a:1", "1", 1_790_000_000.0, SHIP_B, "a" * 64, **mark)
        self._slots: dict[str, IdentityDeparture] = {}

    def leaves(self, slot_id: str) -> None:
        self._slots[slot_id] = self._departure

    def departure_at(self, slot_id: str) -> IdentityDeparture | None:
        return self._slots.get(slot_id)

    def departed_slots(self) -> dict[str, IdentityDeparture]:
        return dict(self._slots)

    def end_unfinished(self, slot_id: str) -> None:
        raise AssertionError(f"nobody lifts anything here: {slot_id}")


@pytest.mark.parametrize("kind", ["departed", "unfinished"])
async def test_a_chief_is_told_that_the_colleague_left(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    away = _Away(kind)
    monkeypatch.setattr("tests.test_ad1347_s1_agent_work.AgentStopService", partial(AgentStopService, departures=away))
    reply = (
        "[REQUEST_WORK]\nTitle: Read the EventLog window\nReason: the thread cannot show it\n"
        "Tool: event_log_query\nAssignee: @forge-1\n[/REQUEST_WORK]"
    )
    async with _work_ship(tmp_path) as ship:

        async def posted() -> str:
            text, actions = await apply_agent_work_tags(
                reply, runtime=SimpleNamespace(agent_work=ship.service), actor="laforge-1", rank=Rank.LIEUTENANT,
                thread_id="51d91a7d",
            )
            assert [action["outcome"] for action in actions] == ["refused:assignee_stopped"]
            return text

        away.leaves("forge-1")
        assert await posted() == f"(Ship's Computer: agent work was not filed: the colleague {_SAID[kind]}.)"
        await ship.stops.issue_stop("forge-1", reason="a private reason")  # an order comes first while it stands
        assert await posted() == (
            "(Ship's Computer: agent work was not filed: the colleague is stopped by the Captain's order.)"
        )


@pytest.mark.parametrize("kind", ["departed", "unfinished"])
async def test_a_released_request_says_that_the_claimant_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    away = _Away(kind)
    monkeypatch.setattr("tests.test_ad1347_s3_execution.AgentStopService", partial(AgentStopService, departures=away))
    real_run = WorkItemAgenticExecutor.run

    async def leaves_first(self: Any, **kwargs: Any) -> Any:  # after the runner's own question, before the run's entry
        away.leaves("forge-1")
        return await real_run(self, **kwargs)

    monkeypatch.setattr(WorkItemAgenticExecutor, "run", leaves_first)
    reasons: list[str] = []
    async with _rig(tmp_path, []) as rig:
        real_release = rig.store.unassign_work_item

        async def released(work_item_id: str, reason: str = "") -> bool:
            reasons.append(reason)
            return await real_release(work_item_id, reason=reason)

        monkeypatch.setattr(rig.store, "unassign_work_item", released)
        thread = await _thread_in(rig, "medical", "bones-1")
        item_id = await _request(rig, "pulaski-1", thread.id)
        await _pump(rig)
        await _with_tool(rig, "forge-1", "claim_work_item", {"work_item_id": item_id})
        await _pump(rig)
        item = await rig.store.get_work_item(item_id)
        assert item is not None and (item.status, item.assigned_to) == ("open", None)
        assert rig.llm.requests == []  # refused at the run's entry
    assert reasons == [f"the claimant {_SAID[kind]}"]


@pytest.mark.parametrize("kind", ["departed", "unfinished"])
async def test_a_correction_that_does_not_run_says_that_its_producer_left(
    tmp_path: Path, caplog: Any, kind: str,
) -> None:
    away = _Away(kind)

    class _Port:
        """The owned-steps port: the producer leaves while her correction is admitted."""

        async def admit_correction(self, *_args: Any, **_kwargs: Any) -> Any:
            away.leaves(AGENT)
            return SimpleNamespace(permit="ad1449-permit", disposition="new")

        def correction_execution_lease(self, snapshot: Any) -> Any:
            return SimpleNamespace(snapshot=snapshot)

    async with _service(tmp_path / "stops", departures=away) as stops:
        verifier = _verifier(_runtime(stops), _Judge(), WorkItemAgenticExecutor(llm_client=_CountingLLM()))
        verifier.bind_owned_steps_correction_port(_Port())
        with caplog.at_level(logging.WARNING), pytest.raises(AgentStopped):
            await _converge_session(verifier, snapshot=_owned_snapshot())
    (said,) = [record.getMessage() for record in caplog.records if "admitted but not executed" in record.getMessage()]
    assert said.endswith(f"its producer {AGENT} {_SAID[kind]}")


async def test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")  # each of the three boots reads it, whatever the shell has set
    data_dir, kept = tmp_path / "data", tmp_path / "kept.db"

    def _alerts(rt: Any) -> list[str]:
        assert rt.config.nats.enabled is False  # premise: no bus outside this process
        assert rt.bridge_alerts is not None and rt.ward_room_router is not None  # premise: both are on by the ship's config
        return [alert.alert_type for alert in rt.bridge_alerts.get_recent_alerts(200) if alert.source == "identity_instances"]

    async with _ship(data_dir) as rt:
        crew = _crew(rt)
        assert rt.identity_registry is not None
        born = rt.identity_registry.get_by_slot(crew.id)
        assert born is not None
        _rows(data_dir / "identity.db", f"VACUUM INTO '{kept.as_posix()}'")  # a copy from before the transfer
        await rt.identity_registry.issue_transfer_certificate(born.agent_uuid, SHIP_B)
        assert _alerts(rt) == []
    _put_back(kept, data_dir)
    assert _rows(data_dir / "identity.db", _DEPARTED) == []  # premise

    async with _ship(data_dir) as rt2:
        refused = await _send(rt2, crew.id)
        assert refused is not None and refused.success is False and _AWAY in str(refused.error)
        other = _crew(rt2, not_this=crew.id)
        assert rt2.agent_stops.stop_for(other.id) is None
        watch = rt2.identity_registry.instance_watch
        await _until(lambda: watch.findings() == [], what="the opening alert")  # the ship's start does not wait for it
        assert _alerts(rt2) == ["second_instance_restored"]
        assert len(_alert_tasks()) == 1  # this ship's; the first ship took its own along
    assert rt2.instance_alerts is None and _alert_tasks() == []
    assert _held(data_dir)[born.did]["owed"] is False  # the real Ward Room took it

    async with _ship(data_dir) as rt3:
        assert rt3.agent_stops.stop_for(crew.id) is not None
        assert rt3.identity_registry.instance_watch.findings() == [] and _alerts(rt3) == []  # nothing told, nothing to tell
```

### T-2: `tests/fixtures/ad1346_file_write_census.py` (1 block)

The census of AD-1346 wants a row for each file of `src/` that writes a file (base `:183`).

SEARCH:
```python
    "src/probos/ward_room/erase.py": System(SHIP, "the Captain's erase (AD-1445): rewrite_archive writes a Ward Room archive file again without the text of one record"),
```
REPLACE:
```python
    "src/probos/ward_room/erase.py": System(SHIP, "the Captain's erase (AD-1445): rewrite_archive writes a Ward Room archive file again without the text of one record"),
    "src/probos/identity_instances.py": System(SHIP, "AD-1449: DepartureWitness.write writes the DIDs, uuids, times and certificate hashes of transferred identities through a draft: no text"),
```

### T-3: `tests/test_ad1346_admission_file_write_census.py` (4 blocks)

One more file, one more `open` and one more `replace`.

T-3.1 (base `:168`, one whole line).

SEARCH:
```python
    assert len(found) == 80, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file; BF-1017 S4 (#1909) adds bridge_alert_state.py; AD-1332 S1 (#1535) adds swe_harness/apply_patch.py
```
REPLACE:
```python
    # AD-1449 (#1949): identity_instances.py is one more file, the ship's (80 -> 81, System 75 -> 76).
    assert len(found) == 81, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file; BF-1017 S4 (#1909) adds bridge_alert_state.py; AD-1332 S1 (#1535) adds swe_harness/apply_patch.py
```

T-3.2 (base `:170`, one whole line).

SEARCH:
```python
    assert kinds == {"Pending M3e4d": 3, "System": 75, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72; BF-1017 S4: 72 -> 73; AD-1332 S1: 73 -> 74
```
REPLACE:
```python
    assert kinds == {"Pending M3e4d": 3, "System": 76, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72; BF-1017 S4: 72 -> 73; AD-1332 S1: 73 -> 74
```

T-3.3 (base `:192`).

SEARCH:
```python
        "replace": 30,
```
REPLACE:
```python
        # AD-1449 (#1949) (identity_instances.py): replace and open +1 each (DepartureWitness.write's draft).
        "replace": 31,
```

T-3.4 (base `:194`).

SEARCH:
```python
        "open": 26,
```
REPLACE:
```python
        "open": 27,
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1449 (YYYY-MM-DD), #1949 -- a copy from before a transfer is refused, and the Captain is told of a second instance.** Slice 2 of AD-1383; it ends #1949.
- **Why.** The departure of a transferred crew member was a row of `identity.db` only. An older copy of the data brought her back, and she would have acted on two ships.
- **Change.** Each departure is also in a small file beside the data directory (`<data_dir>.departures.json`: ids, times, hashes). It is written before the certificate is signed. At each start a departure that the database has lost is refused and written again.
- **Alerts.** A Bridge alert for a departure that came back in this way, for a transfer that was begun and not finished, for a certificate about somebody born here that peer admission lets through, and for a file that cannot be read.
- **The Captain's way out.** An unfinished transfer is refused until he lifts it with `POST /api/stops/{agent}/lift`. A complete departure is still never lifted.
- **Words.** Three texts that named the Captain for every stop now say "was transferred" or "has an unfinished transfer" where that is the cause.
- **Cannot be seen.** A copy on another machine or in another folder that never makes contact, a restore of the folder that holds both the data directory and the file, and a file that was lost (in a container, one that lies outside the volume).
- **Today.** No code issues a transfer yet, so the file, the restore and the first two alerts have nothing to act on. An arriving certificate raises its alert only on a ship with `federation.peer_admission_enabled` (off by default), from a pinned peer and in that peer's own name; without admission the bridge does not ask the registry. This ship's own certificate that comes back is refused before that, without an alert. One task sends the alerts, and the ship's stop ends it.
- **Recorded, not repaired.** Five limits that take a fault to reach, and the container: #2333, "From AD-1449".
- **Shown by.** `tests/test_ad1449_a_second_instance.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1449 -- the witness of a departure lies outside what a restore brings back (YYYY-MM-DD, #1949)

**Decision.** A departure is kept twice: in `identity.db`, and in a file beside the data directory. Snapshots hold databases only, and an older data directory replaces only itself, so the file survives both kinds of restore.

**The file comes first.** It has the entry before the ship's key signs. A process that ends in between leaves a person who is refused here, and never one who may act twice.

**Refused, not relabelled.** A copy from before a transfer is not made a new person. The ship refuses it, tells the Captain and deletes nothing; a fork is his decision.

**An unfinished transfer is no departure.** The Captain may lift it with the route of his stop orders. A complete departure is never lifted.

**One worker tells the Captain.** The ship holds it before it sends anything. An arriving certificate only sets its flag, and the ship's stop ends it before the Ward Room.

**Limit.** One ship cannot see a copy that never makes contact with it. That would need a party that both ask.

**Rejected.** The file inside the data directory; a second database; the OS keyring; a ship that refuses to start; a central register of who is where.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1449_a_second_instance.py -n 0 -q -rf` | 50 failed (section 5) |
| R2 | C1 | the same | 50 passed |
| R3 | C1 | `PY -m pytest tests/test_ad1383_one_instance_acts.py tests/test_ad1346_admission_file_write_census.py -n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

**What each red case of R1 fails on first** (a reading, to be compared with the run; 43 + 1 + 3 + 3 = 50):

- **`ModuleNotFoundError`, no `probos.identity_instances`, 43 cases:** every case that is not named below.
- **`AssertionError` at `refused.success is False`, 1 case:** `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told`. This is the fault itself: after the restore the base delivers the message to the crew member who left.
- **`AssertionError` at the words, 3 cases, each `departed`:** `test_a_chief_is_told_that_the_colleague_left`, `test_a_released_request_says_that_the_claimant_left`, `test_a_correction_that_does_not_run_says_that_its_producer_left`. The base names the Captain for somebody who was transferred (finding 4).
- **`TypeError` for the keyword `unfinished`, 3 cases:** the `unfinished` case of the same three. The base has no such mark.

The 43 show only that the module is missing. That each step does what it should is shown by the mutants. A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_a_copy_from_before_a_transfer_brings_the_departure_back` (`snapshot`, `whole-directory`) | 2 | **red** | both kinds of restore; the eleven seams; no certificate is made up; not lifted |
| `test_the_alert_is_raised_once_and_names_ids_and_times_only` (`restored`, `unfinished`) | 2 | **red** | once over three starts; owed until it is taken; no name and no path |
| `test_a_crash_at_each_step_refuses_or_leaves_nothing` (`before-the-witness`, `before-the-row`, `after-the-commit`) | 3 | **red** | the order of 2.3 |
| `test_the_witness_is_written_before_the_key_signs` | 1 | **red** | the order against the signature; a witness that cannot be written stops the transfer |
| `test_a_transfer_that_fails_leaves_no_entry` | 1 | **red** | a known failure refuses nobody; an ordinary departure raises no alert |
| `test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log` | 1 | **red** | the log names the entry that stays, and the next start refuses by it (finding 14) |
| `test_an_unknown_outcome_keeps_the_entry_until_it_is_known` | 1 | **red** | a unit that is not settled |
| `test_a_failed_attempt_takes_out_its_own_entry_only` | 1 | **red** | a late failure and a second attempt |
| `test_the_captain_ends_an_unfinished_transfer` | 1 | **red** | the way out, by the real route and its token; the words; the person can be transferred again |
| `test_a_captains_order_over_an_unfinished_transfer` | 1 | **red** | an order above it, and its note |
| `test_an_entry_that_cannot_be_taken_out_keeps_the_refusal` | 1 | **red** | the lift fails towards refusing |
| `test_an_identity_born_here_that_arrives_raises_one_alert` (`departed`, `present`, `renamed`) | 3 | **red** | with a registry wired to the bridge by hand, which no code in `src/` does: from the message to the alert; once; the computed hash; no text of the other ship in the alert or the log |
| `test_what_reaches_the_alert_through_the_federation_bridge` (`armed`, `armed-own-certificate`, `unarmed`) | 3 | **red** | the gate of peer admission, by the three rows of 2.6 (finding 15) |
| `test_no_backup_holds_the_witness` | 1 | **red** | the real backup service; the place; the keys of an entry |
| `test_a_ship_without_a_departure_writes_nothing` | 1 | **red** | no file, no row, no log line, no alert |
| `test_a_departure_from_before_the_witness_gets_its_entry` | 1 | **red** | a database of slice 1 |
| `test_an_entry_of_somebody_not_born_here_refuses_nobody` | 1 | **red** | after a reset |
| `test_an_unreadable_witness_is_told_and_no_transfer_leaves` (`not-json`, `other-version`) | 2 | **red** | it fails towards refusing a transfer and leaves the file |
| `test_the_witness_lies_beside_the_directory_itself` (`link`, `relative`) | 2 | **red** | the real directory (finding 3) |
| `test_a_root_has_nothing_beside_it` (`windows`, `windows-top`, `windows-root`, `windows-share`, `posix-top`, `posix-root`) | 6 | **red** | the place by both path rules; no real root is touched |
| `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves` | 1 | **red** | a root stops a transfer before the certificate, and the Captain is told; the log names no stop that is not there (finding 14) |
| `test_a_burst_makes_one_task_and_one_alert` | 1 | **red** | 100 arrivals, half of them during a delivery that waits: one task, one alert (finding 1) |
| `test_nothing_is_delivered_after_the_alerts_stopped` | 1 | **red** | a stop in the middle of a delivery; an arrival after it; a second stop (finding 2) |
| `test_a_second_start_makes_no_second_task` | 1 | **red** | one task, and the stop ends it (finding 13) |
| `test_a_stop_before_the_opening_alert_is_out_ends_the_worker` (`before-it-ran`, `in-the-opening-alert`, `ship-start-cancelled`) | 3 | **red** | the handle is there before the first alert; the stop ends the delivery and the listener; a later start begins nothing (finding 13) |
| `test_a_stop_before_a_start_is_honoured` | 1 | **red** | no task and no listener (finding 13) |
| `test_a_chief_is_told_that_the_colleague_left` (`departed`, `unfinished`) | 2 | **red** | the posted answer, and the Captain's order when there is one (finding 4) |
| `test_a_released_request_says_that_the_claimant_left` (`departed`, `unfinished`) | 2 | **red** | the reason given to the store |
| `test_a_correction_that_does_not_run_says_that_its_producer_left` (`departed`, `unfinished`) | 2 | **red** | the verifier's log line |
| `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` | 1 | **red** | three boots: the start, the seam, the Ward Room, no second alert, and no task left after a stop |

Thirty functions, 50 cases, 50 red on the base.

**Existing tests.** Two files change, T-2 and T-3: the census counts one more file. No test pins one of the three texts of finding 4 (section 14), so none changes for them. `tests/test_ad1383_one_instance_acts.py` does not change. It builds its registries without a watch, which keeps the paths of slice 1, and its words for a departure stay as they are. Its last test boots real ships and now also writes `data.departures.json` into its `tmp_path`.

**Not tested:** that the bytes are on the disk after a power cut (`fsync` is called, and a test cannot cut the power); a cancelled caller (it takes the same branch as a process that ends: no handler takes the entry out); a cancelled start of the real ship (the case `ship-start-cancelled` cancels a stand-in that runs the same statement; that the statement waits for nothing is shown by `before-it-ran`, and that `finalize.py` has it by the real ship's case); the alert over a socket between two nodes (2.6); the limits that 9a records.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. A mutant counts as killed only by a test that the column names. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/identity_instances.py` | `missing = [entry.departure for did, entry in found.items() if did in born and did not in departures]` | `missing: list[IdentityDeparture] = []` | `test_a_copy_from_before_a_transfer_brings_the_departure_back`, `test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log`, `test_the_alert_is_raised_once_and_names_ids_and_times_only`, `test_a_crash_at_each_step_refuses_or_leaves_nothing` (`before-the-row`), `test_the_captain_ends_an_unfinished_transfer`, `test_a_captains_order_over_an_unfinished_transfer`, `test_an_entry_that_cannot_be_taken_out_keeps_the_refusal`, `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M2 | `src/probos/identity_instances.py` | `missing = [entry.departure for did, entry in found.items() if did in born and did not in departures]` | `missing = [entry.departure for did, entry in found.items() if did not in departures]` | `test_an_entry_of_somebody_not_born_here_refuses_nobody` |
| M3 | `src/probos/identity_instances.py` | `kept[left.did] = WitnessEntry(left, owed=True)` | `pass` | `test_a_copy_from_before_a_transfer_brings_the_departure_back`, `test_the_alert_is_raised_once_and_names_ids_and_times_only` (`restored`), `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M4 | `src/probos/identity_instances.py` | `entries[departure.did] = WitnessEntry(replace(departure, unfinished=True), owed=True)` | `entries[departure.did] = WitnessEntry(departure, owed=True)` | `test_the_alert_is_raised_once_and_names_ids_and_times_only` (`unfinished`), `test_a_crash_at_each_step_refuses_or_leaves_nothing` (`before-the-row`, `after-the-commit`), `test_the_witness_is_written_before_the_key_signs`, `test_a_transfer_that_fails_leaves_no_entry`, `test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log`, `test_an_unknown_outcome_keeps_the_entry_until_it_is_known`, `test_a_failed_attempt_takes_out_its_own_entry_only`, `test_the_captain_ends_an_unfinished_transfer`, `test_a_captains_order_over_an_unfinished_transfer`, `test_an_entry_that_cannot_be_taken_out_keeps_the_refusal` |
| M5 | `src/probos/identity_instances.py` | `if entry is None or entry.departure.unfinished:` | `if entry is None:` | `test_a_crash_at_each_step_refuses_or_leaves_nothing` (`after-the-commit`) |
| M6 | `src/probos/identity_instances.py` | `if entry is None or entry.departure.unfinished:` | `if entry is not None and entry.departure.unfinished:` | `test_a_departure_from_before_the_witness_gets_its_entry` |
| M7 | `src/probos/identity_instances.py` | `entries[finding.did] = replace(entry, owed=False)` | `pass` | `test_the_alert_is_raised_once_and_names_ids_and_times_only`, `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M8 | `src/probos/identity_instances.py` | `if await self._deliver(alert) is True:` | `if await self._deliver(alert) is not None:` | `test_the_alert_is_raised_once_and_names_ids_and_times_only` |
| M9 | `src/probos/identity_instances.py` | `return [finding for key, finding in self._findings.items() if key not in self._told]` | `return list(self._findings.values())` | `test_an_identity_born_here_that_arrives_raises_one_alert`, `test_what_reaches_the_alert_through_the_federation_bridge` (`armed`), `test_a_burst_makes_one_task_and_one_alert`, `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M10 | `src/probos/identity_instances.py` | `if entry is not None and entry.departure.unfinished and entry.departure.certificate_hash == departure.certificate_hash:` | `if entry is not None and entry.departure.unfinished:` | `test_a_failed_attempt_takes_out_its_own_entry_only`, `test_the_captain_ends_an_unfinished_transfer` |
| M11 | `src/probos/identity_instances.py` | `if entry is not None and entry.departure.unfinished and entry.departure.certificate_hash == departure.certificate_hash:` | `if entry is not None and entry.departure.certificate_hash == departure.certificate_hash:` | `test_a_failed_attempt_takes_out_its_own_entry_only` |
| M12 | `src/probos/identity_instances.py` | `self._findings.pop((UNFINISHED, departure.did), None)` | `pass` | `test_the_captain_ends_an_unfinished_transfer` |
| M13 | `src/probos/identity_instances.py` | `entries[departure.did] = WitnessEntry(departure, owed=False)` | `entries[departure.did] = WitnessEntry(departure, owed=True)` | `test_a_transfer_that_fails_leaves_no_entry` |
| M14 | `src/probos/identity_instances.py` | `self._findings[(UNREADABLE, "")] = InstanceFinding(UNREADABLE)` | `pass` | `test_an_unreadable_witness_is_told_and_no_transfer_leaves`, `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves` |
| M15 | `src/probos/identity_instances.py` | `return home.with_name(f"{home.name}.departures.json") if home.name else None` | `return home / "departures.json" if home.name else None` | `test_a_copy_from_before_a_transfer_brings_the_departure_back` (`whole-directory`), `test_no_backup_holds_the_witness`, `test_an_entry_of_somebody_not_born_here_refuses_nobody`, `test_a_failed_attempt_takes_out_its_own_entry_only`, `test_the_witness_lies_beside_the_directory_itself`, `test_a_root_has_nothing_beside_it` (`windows`, `windows-top`, `posix-top`) |
| M16 | `src/probos/identity_instances.py` | `self._wake()` | `pass` | `test_an_identity_born_here_that_arrives_raises_one_alert`, `test_what_reaches_the_alert_through_the_federation_bridge` (`armed`), `test_a_burst_makes_one_task_and_one_alert`, `test_nothing_is_delivered_after_the_alerts_stopped` |
| M17 | `src/probos/identity.py` | `self._instances.leaving(departure)` | `pass` | `test_the_alert_is_raised_once_and_names_ids_and_times_only` (`unfinished`), `test_a_crash_at_each_step_refuses_or_leaves_nothing` (`before-the-witness`, `before-the-row`, `after-the-commit`), `test_the_witness_is_written_before_the_key_signs`, `test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log`, `test_an_unknown_outcome_keeps_the_entry_until_it_is_known`, `test_the_captain_ends_an_unfinished_transfer`, `test_a_captains_order_over_an_unfinished_transfer`, `test_an_entry_that_cannot_be_taken_out_keeps_the_refusal`, `test_an_unreadable_witness_is_told_and_no_transfer_leaves`, `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves` |
| M18 | `src/probos/identity.py` | `self._departures[left.did] = left  # refused from here on, whatever becomes of the row` | `pass` | `test_a_copy_from_before_a_transfer_brings_the_departure_back`, `test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log`, `test_a_crash_at_each_step_refuses_or_leaves_nothing` (`before-the-row`), `test_the_alert_is_raised_once_and_names_ids_and_times_only` (`unfinished`), `test_the_captain_ends_an_unfinished_transfer`, `test_a_captains_order_over_an_unfinished_transfer`, `test_an_entry_that_cannot_be_taken_out_keeps_the_refusal`, `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M19 | `src/probos/identity.py` | `again = [left for left in missing if not left.unfinished]` | `again = list(missing)` | `test_the_alert_is_raised_once_and_names_ids_and_times_only` (`unfinished`), `test_a_crash_at_each_step_refuses_or_leaves_nothing` (`before-the-row`), `test_the_captain_ends_an_unfinished_transfer` |
| M20 | `src/probos/identity.py` | `for left in again:` | `for left in ():` | `test_a_copy_from_before_a_transfer_brings_the_departure_back`, `test_the_alert_is_raised_once_and_names_ids_and_times_only` (`restored`), `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M21 | `src/probos/identity.py` | `except IdentityUnitUnsettled:  # AD-1449 the unit may still commit, and ends the mark itself then` | `except KeyboardInterrupt:` | `test_an_unknown_outcome_keeps_the_entry_until_it_is_known` |
| M22 | `src/probos/identity.py` | `self._instances.stayed(departure)` | `pass` | `test_a_transfer_that_fails_leaves_no_entry`, `test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log`, `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves` |
| M23 | `src/probos/identity.py` | `del self._departures[left.did]` | `pass` | `test_the_captain_ends_an_unfinished_transfer`, `test_a_captains_order_over_an_unfinished_transfer` |
| M24 | `src/probos/identity.py` | `if left is None or not left.unfinished or self._instances is None:` | `if left is None or self._instances is None:` | `test_a_copy_from_before_a_transfer_brings_the_departure_back` |
| M25 | `src/probos/identity.py` | `self._instances.presented(born_did, expected_hash)` | `pass` | `test_an_identity_born_here_that_arrives_raises_one_alert`, `test_what_reaches_the_alert_through_the_federation_bridge` (`armed`) |
| M26 | `src/probos/identity.py` | `born_did = self._uuid_cache[cert.agent_uuid].did if cert.agent_uuid in self._uuid_cache else cert.did` | `born_did = cert.did` | `test_an_identity_born_here_that_arrives_raises_one_alert` (`renamed`) |
| M27 | `src/probos/agent_stop.py` | `if record.stop_id.startswith(UNFINISHED_ID) and self._departures is not None:  # AD-1449: no certificate of it is known here` | `if False:` | `test_the_captain_ends_an_unfinished_transfer`, `test_a_captains_order_over_an_unfinished_transfer`, `test_an_entry_that_cannot_be_taken_out_keeps_the_refusal` |
| M28 | `src/probos/agent_stop.py` | `return "has an unfinished transfer to another ship" if stop_id.startswith(UNFINISHED_ID) else "was transferred to another ship"` | `return "was transferred to another ship"` | `test_the_captain_ends_an_unfinished_transfer`, `test_a_captains_order_over_an_unfinished_transfer`, and the case `unfinished` of `test_a_chief_is_told_that_the_colleague_left`, `test_a_released_request_says_that_the_claimant_left` and `test_a_correction_that_does_not_run_says_that_its_producer_left` |
| M29 | `src/probos/bridge_alerts.py` | `severity=AlertSeverity.ALERT,  # AD-1449: the Captain decides about a fork` | `severity=AlertSeverity.ADVISORY,` | `test_the_alert_is_raised_once_and_names_ids_and_times_only` |
| M30 | `src/probos/startup/infrastructure.py` | `instance_watch=InstanceWatch(DepartureWitness.beside(data_dir)),` | `instance_watch=None,` | `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M31 | `src/probos/startup/finalize.py` | `runtime.instance_alerts = start_instance_alerts(runtime.identity_registry, alerts=runtime.bridge_alerts, router=ward_room_router)` | `pass` | `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M32 | `src/probos/identity_instances.py` | `home = Path(os.path.realpath(data_dir))` | `home = Path(os.path.abspath(data_dir))` | `test_the_witness_lies_beside_the_directory_itself` (`link`), `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves` |
| M33 | `src/probos/identity_instances.py` | `return home.with_name(f"{home.name}.departures.json") if home.name else None` | `return home.with_name(f"{home.name}.departures.json")` | `test_a_root_has_nothing_beside_it` (`windows-root`, `windows-share`, `posix-root`), `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves` |
| M34 | `src/probos/identity_instances.py` | `self._woken.set()` | `asyncio.create_task(self.report(), name=_TASK_NAME)` | `test_a_burst_makes_one_task_and_one_alert`, `test_nothing_is_delivered_after_the_alerts_stopped` |
| M35 | `src/probos/identity_instances.py` | `task.cancel()` | `pass` | `test_nothing_is_delivered_after_the_alerts_stopped`, `test_a_second_start_makes_no_second_task`, `test_a_stop_before_the_opening_alert_is_out_ends_the_worker`, `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M36 | `src/probos/startup/shutdown.py` | `await instance_alerts.stop()` | `pass` | `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M37 | `src/probos/startup/finalize.py` | `runtime.instance_alerts = start_instance_alerts(runtime.identity_registry, alerts=runtime.bridge_alerts, router=ward_room_router)` | `start_instance_alerts(runtime.identity_registry, alerts=runtime.bridge_alerts, router=ward_room_router)` | `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M38 | `src/probos/identity.py` | `self._instances.presented(born_did, expected_hash)` | `self._instances.presented(born_did, "")` | `test_an_identity_born_here_that_arrives_raises_one_alert`, `test_what_reaches_the_alert_through_the_federation_bridge` (`armed`) |
| M39 | `src/probos/identity.py` | `"AD-1383: transfer certificate rejected: %s was born on this ship; cert not imported", born_did,` | `"AD-1383: transfer certificate rejected: %s was born on this ship; cert not imported", cert.did,` | `test_an_identity_born_here_that_arrives_raises_one_alert` (`renamed`) |
| M40 | `src/probos/agent_stop.py` | `return _away(self.stop_id) if self.issued_by == IDENTITY_TRANSFER else "is stopped by the Captain's order"` | `return "is stopped by the Captain's order"` | `test_a_chief_is_told_that_the_colleague_left`, `test_a_released_request_says_that_the_claimant_left`, `test_a_correction_that_does_not_run_says_that_its_producer_left` |
| M41 | `src/probos/agent_stop.py` | `return _away(self.stop_id) if self.issued_by == IDENTITY_TRANSFER else "is stopped by the Captain's order"` | `return _away(self.stop_id)` | `test_a_chief_is_told_that_the_colleague_left` |
| M42 | `src/probos/agent_work.py` | `return AgentWorkRefusal(REFUSAL_ASSIGNEE_STOPPED, f"the colleague {stopped.cause}")` | `return AgentWorkRefusal(REFUSAL_ASSIGNEE_STOPPED, "the colleague is stopped by the Captain's order")` | `test_a_chief_is_told_that_the_colleague_left` |
| M43 | `src/probos/agent_work_runner.py` | `await self._store.unassign_work_item(item.id, reason=f"the claimant {refused.record.cause}")` | `await self._store.unassign_work_item(item.id, reason="the claimant was stopped by the Captain")` | `test_a_released_request_says_that_the_claimant_left` |
| M44 | `src/probos/cognitive/crew_verifier.py` | `attempt_index, current.work_item_id, current.agent_id, stop_refusal.record.cause,` | `attempt_index, current.work_item_id, current.agent_id, "is stopped by the Captain's order",` | `test_a_correction_that_does_not_run_says_that_its_producer_left` |
| M45 | `src/probos/identity_instances.py` | `self._task = asyncio.create_task(self._work(), name=_TASK_NAME)` | `pass` | `test_the_alert_is_raised_once_and_names_ids_and_times_only`, `test_an_identity_born_here_that_arrives_raises_one_alert`, `test_what_reaches_the_alert_through_the_federation_bridge`, `test_a_ship_without_a_departure_writes_nothing`, `test_an_unreadable_witness_is_told_and_no_transfer_leaves`, `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves`, `test_a_burst_makes_one_task_and_one_alert`, `test_nothing_is_delivered_after_the_alerts_stopped`, `test_a_second_start_makes_no_second_task`, `test_a_stop_before_the_opening_alert_is_out_ends_the_worker` (`in-the-opening-alert`, `ship-start-cancelled`), `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told` |
| M46 | `src/probos/identity_instances.py` | `if self._stopped or self._task is not None:` | `if self._stopped:` | `test_a_second_start_makes_no_second_task` |
| M47 | `src/probos/identity_instances.py` | `if self._stopped or self._task is not None:` | `if self._task is not None:` | `test_a_stop_before_the_opening_alert_is_out_ends_the_worker`, `test_a_stop_before_a_start_is_honoured` |
| M48 | `src/probos/identity_instances.py` | `self._stopped = True` | `pass` | `test_a_stop_before_the_opening_alert_is_out_ends_the_worker`, `test_a_stop_before_a_start_is_honoured` |
| M49 | `src/probos/identity_instances.py` | `self._watch.listen(None)` | `pass` | `test_a_stop_before_the_opening_alert_is_out_ends_the_worker` (`in-the-opening-alert`, `ship-start-cancelled`) |
| M50 | `src/probos/identity_instances.py` | `"unfinished entry, if one remains there, refuses the identity from the next start until the Captain lifts it",` | `"unfinished entry refuses the identity from the next start until the Captain lifts it",` | `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves` |
| M51 | `src/probos/identity_instances.py` | `"AD-1449: the transfer of %s failed, and its unfinished entry is still in the witness %s: from the next "` | `"AD-1449: the transfer of %s failed; an entry, if one remains in the witness %s, counts: from the next "` | `test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log` |
| control | `src/probos/identity_instances.py` | `"""What the Captain has not been told yet."""` | `"""What the Captain was not told yet."""` | `none` |

Fifty-one mutants and the control. M46 to M51 are new in round 2's repair; M31 and M37 have a new Old text, and M1, M4, M9, M16, M17, M18, M22, M25, M35, M38 and M45 a longer Red column. Eight pairs share an anchor: M1 and M2, M5 and M6, M10 and M11, M15 and M33, M25 and M38, M31 and M37, M40 and M41, M46 and M47. M35 waits `STOP_WAIT_S` at each stop; M45 and M9 wait for the limits of the tests' own waits. The Red column is a reading. A mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the eleven source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and slice 1 | `test_ad1449_a_second_instance`, `test_ad1383_one_instance_acts` |
| G2 the registry, its database and who builds it | `test_ad443_mobility`, `test_ad1196_did_key_binding`, `test_ad1196_identity_keys_api`, `test_bf885_identity_db_units`, `test_bf907_trust_identity`, `test_persistent_identity`, `test_agent_identity`, `test_ad479_federation_hardening`, `test_ad1346_identity_service`, `test_ad1198_identity_continuity`, `test_ad1198_transfer_recheck`, `test_ad1198_peer_reset`, `test_ad1198_fork_resolution`, `test_ad1240_workspace_result_lifecycle`, `test_ad1315_protected_execution_authority` |
| G3 two real nodes (slow) | `test_ad1198_identity_gate`, `test_ad1198_fork_recovery_gate`, `test_ad1198_peer_reset_gate`, `test_ad1198_cluster_harness_seams` |
| G4 the stop and its readers | `test_ad1343_agent_stop`, `test_ad1343_agent_stop_crew`, `test_ad1343_agent_stop_lift`, `test_ad1343_agent_stop_runs`, `test_ad1343_agent_stop_settle`, `test_ad1343_agent_stop_verify`, `test_ad1343_seam_registry`, `test_ad1343_stop_crossing`, `test_ad1343_stop_crossing_crew`, `test_ad1343_stop_crossing_finalizer`, `test_ad1343_stop_crossing_resume`, `test_ad1343_stop_crossing_retry`, `test_ad1343_stop_crossing_runs`, `test_ad1343_stop_seam_inventory`, `test_bf908_crew_scope_token`, `test_ad1346_admission_service`, `test_ad1346_admission_service_boot`, `test_ad1347_s1_agent_work`, `test_ad1347_s3_execution`, `test_ad1347_s1_wiring`, `test_ad1347_s2_chain_tags`, `test_ad1347_s3_wiring`, `test_bf947_multi_call_agent_work`, `test_ad1126_verified_finalization`, `test_ad1192_owned_steps_finalization`, `test_ad1282_verifier_credit_full_chain`, `test_ad1346_admission_shadow_crew` |
| G5 the alerts, the finalize phase, the ship's stop and the scans of the tree | `test_bridge_alerts`, `test_ad580_alert_feedback`, `test_bf1009_records_history_alert`, `test_bf1017_alert_persistence`, `test_ad1382_order_reviews`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_writes`, `test_ad1346_admission_egress_census`, `test_ad641d_deliberation`, `test_bf235_stale_identity_cache`, `test_new_crew_auto_welcome`, `test_ad1265_backup_coverage`, `test_ad1270a_startup_receipts`, `test_bf927_boot_claims`, `test_bf941_fresh_start_window`, `test_ad1438_ward_room_read_shadow`, `test_ad1198_a2a_peer_identity`, `test_counselor_therapeutic`, `test_bf987_drain_prunes_finished_tasks`, `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_bf925_guard_names`, `test_ad1256_store_registry`, `test_issue1419_failed_start_rollback`, `test_issue1452_stop_leftovers`, `test_bf602_ward_room_shutdown_quiesce`, `test_bf296_shutdown_phase_ordering`, `test_bf598_shutdown_idempotency`, `test_bf207_shutdown_episodic_integrity`, `test_bf1047_s2b_the_stop_has_time_to_end`, `test_ad1278_audit_durability`, `test_ad654d_internal_emitters`, `test_ad824_shutdown_hygiene`, `test_ad825_drain_shutdown`, `test_bf291_shutdown_field_absence` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/`.** (1) By name: `AgentIdentityRegistry`, `issue_transfer_certificate`, `IDENTITY_TRANSFER`, `lift_stop`, `boot_infrastructure(`, `finalize_startup(`, `BridgeAlertService(`; for round 1's repair also `AgentWorkService`, `AgentWorkRunner`, `SubtaskVerifier`, `converge_for_session` and `startup.shutdown`. (2) By path: `identity.py`, `agent_stop.py`, `bridge_alerts.py`, `infrastructure.py` and `finalize.py` after a slash or a quotation mark, which also finds `"startup" / "finalize.py"`; and `shutdown.py` in the same way. The first searches ran in the drafting worktree, which is older than the tip (section 13 names the difference); those of the repair ran in the work tree of round 1's candidate. G4 and G5 hold the files that run the changed method or read its statements. The first search by path names 67 files of `tests/`, with the censuses' own tables and with files that mean another `identity.py` or `finalize.py`. Many read `finalize.py` for one wiring of their own. G5 holds those that run the phase, read its statements in order or count over the whole tree; the broad gate runs the rest.

**Repository checks:** `compileall`; with `--check`: `scripts/check_store_registry.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`; `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If one says that a generated document or a baseline is out of date, stop and report which, apart from the one case that section 3 names.

**Reviewer's checklist (properties to verify).** (a) No path takes a complete departure out of the witness or out of `identity_departures`. (b) Between the admission of the unit and the signature the witness is written, and its error leaves the unit before anything is signed. (c) `left` and `stayed` log an `OSError` and a `WitnessUnreadable`, so neither hides how the transfer ended. (d) With `instance_watch=None` the registry does what slice 1 did. (e) The lift of an unfinished transfer has one caller, the Captain's route, and the same token. (f) No text of an arriving certificate reaches an alert or, with a watch, the line of the refusal in the log; the hash is the one that the registry computed. (g) The alert and the witness hold no callsign, no path and no key. (h) The module's list of what one ship cannot see is complete; look for a state of the two records that 2.4 does not name (two complete ones that differ are named there, R6). (i) Finding 1: one task sends the alerts, and an arrival adds no task, no second finding of the same identity and no wait to the import. (j) Finding 2: `shutdown()` ends that task and its listener before the Ward Room stops, also when a delivery waits, and a ship without the worker stops as before. (k) Finding 3: the witness lies beside the real directory, and a data directory that is a root stops a transfer before the signature and is told at each start. (l) Finding 4: none of the three texts names the Captain for a departure or an unfinished transfer, and each still does for his order. (m) Finding 13: from the first statement of `start()` on there is no moment in which a task or a listener exists and the runtime does not hold what ends it; no second task, and none after a stop. (n) Finding 14: no line of the log says that an entry is in the witness when the witness was not read. (o) Finding 15: no text says that a certificate reaches the alert without peer admission, or that this ship's own certificate does. (p) Finding 16: no text promises that a later start repairs something; it tries.

## 8. Pull request paragraph

> **A copy from before a transfer is refused, and the Captain is told of a second instance.** When a crew member is transferred to another ship, her origin stops acting. That was written in `identity.db` only, so an older copy of the data brought her back, and she would have acted on two ships at once.
>
> Each departure is now also in a small file beside the data directory, which neither a snapshot nor an older data directory takes back in time. The file is written before the certificate is signed. At each start the ship compares the two: a departure that the database has lost is refused and written again, and the Captain gets a Bridge alert.
>
> A transfer that was begun and not finished, for example because the process ended, is refused too. The Captain may lift it with the route of his stop orders. He also gets an alert when a pinned peer presents a certificate of its own for somebody who was born here.
>
> That alert needs `federation.peer_admission_enabled`, which is off by default: without it the bridge does not ask the registry. If a peer presents the certificate that this ship itself issued, admission refuses it first, and only the log tells. One task sends the alerts, and the ship's stop ends it. The rest has nothing to act on yet, because no code issues a transfer. Three texts that named the Captain for every stop now name a transfer when that is the cause.
>
> Nothing is deleted, and no setting was added. Five limits that take a fault to reach are recorded in #2333, and the container. One ship cannot see a copy on another machine that never makes contact with it; the module says so.
>
> AD-1449. Refs #1949.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **Slice 2 is in, and with it this issue ends:** a restored copy is refused, and the Captain is told of a second instance.
>
> **The five questions of "Done when":**
>
> 1. **The invariant is written down:** `src/probos/identity_departure.py` (slice 1, completed here).
> 2. **Enforced at transfer:** slice 1.
> 3. **Enforced at restore:** the departure is also in a file beside the data directory. After a restore of a snapshot, or of the whole data directory, from before the transfer, the crew member is refused at the same eleven seams.
> 4. **Detected at run time:** a Bridge alert when a departure came back in this way, and, on a ship with peer admission armed, when a pinned peer presents a certificate of its own for somebody who was born here.
> 5. **A test shows a second instance refused:** `tests/test_ad1449_a_second_instance.py`, one case of it with three real boots ([passed] cases, read from R2).
>
> **What the Captain sees.** An alert in the Ward Room and in his notifications, with the identity's DID, a time and what to do. `GET /api/stops` lists who is refused and why. For a transfer that was begun and not finished he decides: `POST /api/stops/{agent}/lift` lets the person act again, and is right only if the certificate reached no other ship. Nothing is needed to build or use this.
>
> **Honest limits.** One ship cannot see a copy on another machine or in another folder that never makes contact with it, nor a restore of the folder that holds both the data directory and the file. Two ships that sign as the same ship are a matter of the key history (AD-1198). A witness that is lost is not noticed either; in the repository's container it lies outside the volume `/data` and goes with the container. **No code issues a transfer today,** so the witness and the restore are enforced on the path and have never run on a live ship. **The alert about an arriving certificate** needs `federation.peer_admission_enabled`, which is off by default; a ship without it answers that no registry is wired and raises nothing. With it, the certificate that this ship itself issued is refused as not the sender's own when it comes back: that is logged, and raises no alert. No run between two real nodes has raised this alert; the tests raise it in one process.
>
> **Recorded in #2333, "From AD-1449" (each but the container takes a fault to reach):** an entry is taken out after a failed transfer without a proof that the database rolled back; an alert can be lost when a start can write neither the witness nor the Ward Room; a value of a wrong kind in the witness is not always found out; after a power cut the witness may be the one before; the container; two complete records of one departure that differ are not compared.
>
> **Declared out of this issue.** Item 4, many harnesses: the rule is written (several bodies of one ship are one instance), and its enforcement comes with AD-1342 (#1582), which is paused. Left with whoever builds the first caller of a transfer: a way to cancel a departure that was never delivered, and a way for a person to come back.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why these are recorded and not repaired here.** R1 to R4 are findings 5 to 8 of the first review. Each takes an injected fault to reach, none is a regression, and no repair of another finding touches the same lines. R1 to R3 wait for the first caller of a transfer, without which no ship has an entry. R5 is mine, found while I read where "beside" can be. R6 is finding 17 of the second review: it takes an injected fault too, is no regression, and the refusal holds in it.

```markdown
## From AD-1449 (#1949, a copy from before a transfer is refused, and the Captain is told of a second instance)

- [ ] **R1, P2, injected-only, by reading only: a failed transfer takes its entry out of the witness without a proof that the database rolled back.** `_transfer_attempt` (`identity.py`, search `async def _transfer_attempt`) calls `stayed` for every error but an unknown outcome, and `withdraw` (`identity_instances.py`, search `def withdraw`) tells entries apart by DID, mark and hash. Two states pass: a rollback that failed itself (`identity_writer.py`, search `could not be rolled back`), and a second attempt with the same hash, in the same tick of the clock, over an entry that an earlier attempt left unfinished. Reach: a fault of the database, or two attempts in one tick after a fault. Smallest repair: `leaving` returns whether this attempt made the entry, and only that attempt takes it out, after a rollback that is known to have worked. Cases: a second attempt with the same hash over an unfinished entry fails, and the entry stays; a rollback that raises, and the entry stays.
- [ ] **R2, P2, injected-only, by reading only: an alert about a departure that came back can be lost.** `reconcile` (`identity_instances.py`, search `was not brought up to date`) goes on when the mark `owed` cannot be written, and the start writes the departure's row again (`identity.py`, search `_insert_departure(db, left)`). If the Ward Room does not take the alert in that run, the next start finds the row and has nothing to tell. The refusal is not affected. Reach: a witness that can be read and not written, and a Ward Room that takes no alert, in one run. Smallest repair: write the row only after the mark is stored; until then the refusal comes from memory and the next start finds the same state. Case: one start with a witness that cannot be written and a router that answers False, then a start without faults; assert one alert of the kind `restored`.
- [ ] **R3, P2, injected-only, by reading only: a value of a wrong kind in the witness is used, or ends the start.** `entries` (`identity_instances.py`, search `def entries`) takes `bool(held["unfinished"])` and `float(held["departed_at"])`. The text "false" reads as true. NaN, or a number that no date can hold, passes here and raises when it is shown (`agent_stop.py`, search `def _utc`; `InstanceFinding.detail`); an integer that is too large for a float raises `OverflowError`, which is not caught and ends the start. Reach: somebody edits the file, or its bytes are damaged and still parse. Smallest repair: check each value (a true bool, a finite time that a date can hold, texts that are not empty), and raise `WitnessUnreadable` for anything else, which is told and leaves the file alone. Cases: "false" as a text, NaN, and 10 to the power of 400 as the time; assert one alert of the kind `unreadable`, an unchanged file and a ship that starts.
- [ ] **R4, P2, injected-only (a power cut), by reading only: the new name of the witness is not flushed.** `write` (`identity_instances.py`, search `os.replace(draft, path)`) flushes the draft's bytes and not the folder. After a power cut the folder may still name the old file, or none, while the certificate was signed and has left. Reach: a power cut shortly after a transfer. Smallest repair: flush the folder after the move where the system allows it, as `_fsync_dir` in `infrastructure/snapshot_manifest.py` does; on Windows that function does nothing, so there the limit stays. Case: on POSIX, a spy on `os.fsync` that sees the folder's handle after the move.
- [ ] **R5, P3, ordinary reach once a transfer has a caller, not a finding of the review, by reading only: in the repository's container the witness goes with the container.** `Dockerfile` (search `VOLUME ["/data"`) makes the data directory the volume itself, so the file beside it, `/data.departures.json`, lies in the container's own layer. A new container has none: a restore is not noticed there, and nothing says so. Where the process may not write to `/`, a transfer is refused instead. Smallest repair: a data directory one level down in the volume (`/data/ship`), with a move for volumes that exist, or a documented mount for the file. Case: none that is short; a container that is made anew between a transfer and a restore.
- [ ] **R6, P3, injected-only, by reading only: two complete records of one departure that differ are not reported.** `reconcile` (`identity_instances.py`, search `if entry is None or entry.departure.unfinished:` and `missing = [`) takes the database's record only for an absent or unfinished entry, and counts a departure as missing only when its DID is not in the database. A complete entry and a complete row with another hash, target ship or time pass both, and nothing is told. The registry keeps the database's (`identity.py`, search `SELECT did, agent_uuid, departed_at`). The refusal is not affected. Reach: one of the two files was edited or put back by hand; the ship's own code refuses a second departure of one identity. Smallest repair: compare the two in `reconcile`, log both, keep a finding of a kind of its own for the Captain, and change neither record. Case: a witness whose complete entry has another hash and target ship than the row; assert the refusal by the row, one alert, and both records as they were.
```

## 10. Acceptance criteria

**The issue's "Done when" lines and its Decide list:**

- [ ] **The invariant is written down, and "acting" is defined (Decide 1).** Met: slice 1, and S-1.
- [ ] **Enforced at transfer (Decide 2).** Met by slice 1: `test_every_stop_seam_refuses_a_departed_identity`, `test_a_transferred_crew_member_stops_acting_on_a_real_ship`.
- [ ] **Enforced at restore (Decide 3).** Met for a restore on this ship: `test_a_copy_from_before_a_transfer_brings_the_departure_back`. Not for a copy elsewhere (2.7).
- [ ] **Many harnesses (Decide 4).** Declared out: the rule is written, and #1582 is paused.
- [ ] **Detected at run time, with an alert (Decide 5).** Met for what one ship can see: `test_an_identity_born_here_that_arrives_raises_one_alert`, `test_the_alert_is_raised_once_and_names_ids_and_times_only`. "Signing as one identity" is seen only when a certificate passes peer admission (2.6: `test_what_reaches_the_alert_through_the_federation_bridge`).
- [ ] **A fork is the Captain's decision, and nothing is deleted (Decide 6).** Met: the refusal and the alert change no identity, memory or certificate.
- [ ] **A test shows a second instance refused.** Met: `test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told`.

**This slice:**

- [ ] A ship without a departure writes no file and raises nothing (T-1: `test_a_ship_without_a_departure_writes_nothing`).
- [ ] **Finding 1:** arrivals add no task and no work behind a delivery that waits (T-1: `test_a_burst_makes_one_task_and_one_alert`).
- [ ] **Finding 2:** the ship's stop ends the worker, and nothing is delivered after it (T-1: `test_nothing_is_delivered_after_the_alerts_stopped`, and the real ship's case).
- [ ] **Finding 3:** the witness lies beside the real directory, and a root refuses a transfer and is told (T-1: `test_the_witness_lies_beside_the_directory_itself`, `test_a_root_has_nothing_beside_it`, `test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves`).
- [ ] **Finding 4:** the three texts name a transfer where that is the cause (T-1: `test_a_chief_is_told_that_the_colleague_left`, `test_a_released_request_says_that_the_claimant_left`, `test_a_correction_that_does_not_run_says_that_its_producer_left`).
- [ ] **Finding 13:** one task, held before it delivers, and none after a stop (T-1: `test_a_second_start_makes_no_second_task`, `test_a_stop_before_the_opening_alert_is_out_ends_the_worker`, `test_a_stop_before_a_start_is_honoured`).
- [ ] **Finding 14:** the log names an entry only where it was read (T-1: `test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log`, and the root's case).
- [ ] **Finding 15:** the three ways of an arriving certificate (T-1: `test_what_reaches_the_alert_through_the_federation_bridge`).
- [ ] **Finding 16:** the log and the docstrings say that a later start tries again (by reading).
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] #2333 holds the section "From AD-1449" with its items R1 to R6 (section 9a) before #1949 ends.
- [ ] `git diff --cached --stat` over C1 shows fifteen paths: this contract, eleven under `src/`, three under `tests/`.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, alone, then the pull request.
- [ ] #1949 has the comment of section 9 and is ended by hand.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 43 SEARCH/REPLACE blocks: 36 in `src/` (S-1 four, S-3 fourteen, S-4 nine, S-5 two, S-6 one, S-7 one, S-8 one, S-9 two, S-10 one, S-11 one), 5 in `tests/` (T-2 one, T-3 four) and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-2, T-1). Paths: fifteen in C1 (this contract, eleven under `src/`, three under `tests/`), four in C2, nineteen in all. Generated files in C1: none. Date placeholders 2 in the tracker blocks. T-1 30 functions, 50 cases (50 red, 0 green on the base); mutants 51 (M1 to M51; every anchor is one line; eight pairs share one, section 6), control 1, slow 0. Focused groups 6 (G1 to G6), with 2, 15, 4, 27, 40 and 1 files.

**Batching:** alone. It changes the identity registry, the stop service, the ship's stop and the order of a transfer, and a fault there should not wait on a neighbour.

## 11. What this does not change

The eleven seams and who may ask for a stop; the wire form of a certificate; the import of somebody from elsewhere; what a snapshot holds and how long it is kept; `probos reset` (it does not touch the witness, whose older entries then refuse nobody); key histories and peer admission (AD-1196, AD-1198); the memory rule; `runtime.py` and `startup/communication.py`; who is refused agent work, a claim or a correction, and the codes of those refusals; `Dockerfile`; `config/system.yaml`; the screens.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `96d0e4dfeefdbd8199ae7590bef3bc7c7d93de45`, tree `3762ee2a8be4c74921f042205e2ccefc8e44488e`)

Every file that a block changes was read with `git show` at that commit. A search over all of `src/probos` or `tests` ran in the older worktree (`106281711`). `git diff --stat` from there to the tip, over the files that this contract cites, names four that differ: `startup/finalize.py`, `ward_room_router.py` and the two files of the file-write census. Those four were read at the tip. **For round 1's repair** the whole tree was searched in the work tree of its candidate, which is the commit above with this contract's first blocks; `git diff --stat` from that commit to `dfe04a474c45f8917554187489451e835612c874` on main is empty. **For round 2's repair** it was searched in the work tree of round 2's candidate (`refs/tmp/ad1449-review-r2`).

| Claim | Evidence (file: search string) |
|---|---|
| What slice 1 left open | `identity_departure.py`: `WHAT IS NOT ENFORCED YET (slice 2)` |
| A departure is one row, written with the certificate | `identity.py`: `INSERT INTO identity_departures`, `self._writer.unit(departed)` |
| A snapshot holds `*.db` files and nothing else | `infrastructure/backup_inventory.py`: `**Only databases are backed up**`, `root.path.rglob("*.db")` |
| An older data directory takes a file inside it along | the same file names `bridge_alert_state.json` as a file of the data directory that no snapshot has |
| The registry starts before the stop service and before any agent | `runtime.py`: `infra = await boot_infrastructure(`, then `self.agent_stops = AgentStopService(`, whose comment says "Started before any agent exists" |
| The seams ask one service, and it asks memory | `agent_stop.py`: `SEAMS: Final[frozenset[str]]` (eleven names), `self._departures.departure_at(agent_id)` |
| A unit's `committed` runs after its COMMIT and before the writer admits another | `identity_writer.py`: `committed()  # BF-885 memory follows exactly what committed`, `self._lock.release()  # BF-885 the next unit begins only once this one has ended` |
| A certificate is read only between units, so after the mark is gone | `identity.py`: `async with self._writer.read():  # AD-1383` |
| A body that raises is rolled back before its error goes on | `identity_writer.py`: `await self._end(db, ran, committed)` |
| An outcome that is not known has its own error | `identity_writer.py`: `class IdentityUnitUnsettled` |
| Two transfers inside one tick have one hash | `mobility.py`: `"transfer_timestamp": self.transfer_timestamp` in `compute_hash`; `issue_transfer_certificate` takes `time.time()` |
| The bridge hands an arriving certificate to the registry | `federation/bridge.py`: `cert_ok, cert_msg = await registry.import_transfer_certificate(cert)` (`:2252`) |
| Armed admission refuses earlier | `federation/continuity.py`: `async def import_transfer_from`, its four reasons, `reason = "not the sender's ship"` among them; `_note_refusal` counts each and logs the 1st, 2nd, 4th, 8th |
| Only an armed ship hands a certificate to its registry | `startup/fleet_organization.py`: `if config.federation.peer_admission_enabled is True and identity_registry is not None:`, and `bridge = FederationBridge(`, which has `identity_exchange=` and no `identity_registry=`; `federation/bridge.py`: `"message": "identity_registry not wired"` |
| Admission, signing and keys are off by default | `config.py`: `peer_admission_enabled: bool = False`, `envelope_signing_enabled: bool = False`, `identity_keys_enabled: bool = False`; `config/system.yaml`: `federation:` with `enabled: false` |
| The armed way can be run in one process | `tests/test_ad1198_identity_continuity.py`: `_pinned_pair`, `_exchange`, `_exchange_bridge` ("as fleet organization builds it while armed"), used in this way by `test_s2a_m2_a_transfer_imports_its_senders_own_chain_and_certificate` |
| The two-node tests transfer people of the sending node only | `tests/fixtures/federation_cluster_node.py`: `here = [born for born in registry.get_all() if registry.departure_of(born.did) is None]`, then `bridge.request_transfer(` |
| A cancelled delivery ends the worker | `ward_room_router.py`: `async def deliver_bridge_alert`, whose docstring says that the handlers catch no `CancelledError`; `report` catches `Exception` |
| The Captain's alert path | `bridge_alerts.py`: `ALERT = "alert"        # All Hands, action_required notification to Captain`; `ward_room_router.py`: `async def deliver_bridge_alert` |
| The lift is the Captain's alone, and its errors have codes | `routers/agent_stop.py`: `dependencies=[Depends(require_crew_scope)]`, `status_code=422`, `status_code=503, detail="stop_store_write_failed"`; `tests/test_ad1343_stop_seam_inventory.py`: `"issue_stop", "lift_stop"` |
| A stand-in runtime passes the new line of the finalize phase | `tests/test_ad641d_deliberation.py`, `test_bf235_stale_identity_cache.py`, `test_new_crew_auto_welcome.py`, `test_ad1270a_startup_receipts.py`: `runtime = MagicMock()` before `finalize_startup(runtime=`; its `instance_watch` is no `InstanceWatch` |
| The router exists where the alert is wired | `startup/finalize.py`: `ward_room_router = WardRoomRouter(` at `:6100`; the anchor at `:6693` |
| Where the ship stops a loop that posts to the Ward Room | `startup/shutdown.py`: `# AD-628i S2 (#1928): stop the drill due check before the Ward Room it posts to`; the step `ward room stop` comes after it, and the registry's stop before it |
| A stop with `with steps(...)` would need a case of its own | `tests/test_issue1419_failed_start_rollback.py`: `test_every_guarded_step_in_shutdown_has_a_case_in_this_file` |
| The three texts of finding 4 | `agent_work.py`: `the colleague is stopped by the Captain's order`; `agent_work_runner.py`: `the claimant was stopped by the Captain`; `cognitive/crew_verifier.py`: `"stopped by the Captain's order",`; slice 1's contract: `Slice 2 rewords the three that remain` |
| Each of the three sites has the stop record | `standing_stop` returns it; `AgentStopped` carries it as `record` (`agent_stop.py`) |
| The store does not keep the runner's reason | `workforce.py`: `async def unassign_work_item`, whose body does not name `reason` |
| A boot reads `PROBOS_NATS_ENABLED` | `config.py`: the validator of `NatsConfig`; `config/system.yaml` has `nats:` with `enabled: true`, so the value is read at each load; `tests/conftest.py` sets it with `setdefault` |
| A task that is assigned is not counted as unowned | `scripts/check_architecture_principles.py`: `unowned-task`; `docs/development/architecture-baseline.yaml` has 13 such rows and 30 of `db-connect` |
| The container's data directory is the volume | `Dockerfile`: `ENV PROBOS_DATA_DIR=/data`, `VOLUME ["/data", "/config"]` |
| A new file that writes needs a census row | `tests/test_ad1346_admission_file_write_census.py`: `assert len(found) == 80`, `"System": 75`, `"replace": 30`, `"open": 26` |
| Both classes are in the size baseline already | `docs/development/architecture-baseline.yaml`: `probos.identity::AgentIdentityRegistry`, `probos.bridge_alerts::BridgeAlertService`, triggers `lines` and `methods` |
| The alerts and the Ward Room are on by the checkout's config | `config/system.yaml`: `bridge_alerts:` and `ward_room:`, each `enabled: true` |

**Against the consult `dnext4`:** its premise, its gap and its reach hold. I differ in two points. The witness lies beside the data directory and not in it (2.1). An unfinished transfer is a state of its own, with a way out, and not a departure that is written again (2.5).

## 14. Absence Verified (2027-01-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No production code issues a transfer | search for `issue_transfer_certificate` in `src`, `scripts`, `tests`, `ui/src` | in `src`: the definition (`identity.py:1367`) and one docstring (`identity_departure.py`); every call is in `tests`. `identity.py` and `federation/` are the same at the tip; the 15 source files of the batch were named by `git diff --stat`, and none deals with transfers | yes |
| No restore command, script or route | search in `src` and `scripts` for `copytree`, `make_archive`, `unpack_archive`, `zipfile`, `tarfile`, `restore_snapshot`, and for `def` with `restore` in its name | restores of single things (an episode, a procedure, a session, a skill, a warm boot's knowledge); a copy of a skill's folder; a tar of the episodes; a zip of Ship's Records; none of a database or a data directory | yes |
| No record of a departure outside `identity.db` | search for `departure` in `src/probos` names of files and for `departures.json` | none | yes |
| Nothing else asks for the departure's words | search for `IDENTITY_TRANSFER`, `transferred to another ship`, `lift_note`, `departure_at`, `departed_slots` | `agent_stop.py`, `identity.py`, `identity_departure.py`, `routers/agent_stop.py` and slice 1's test | yes |
| No test double of the registry refuses a new keyword | search for `boot_infrastructure(` and `identity.AgentIdentityRegistry` in `tests` | one double, `create(**kwargs)` in `test_ad1240_workspace_result_lifecycle.py` | yes |
| No shared helper that writes a file through a draft with `fsync` | search for `os\.fsync` in `src` of the candidate | 14 calls in 11 files, one of them this module's: 13 calls in 10 files at the base, each for its owner's own format; `bridge_alert_state.save` is public, has no `fsync` and logs the alert state's name | yes; one more private one is the custom here |
| No test pins one of the three texts of finding 4 | search in `tests` for the three texts of section 13 and for `admitted but not executed`, `assignee_stopped`, `stopped by the Captain` | `test_ad1347_s1_agent_work.py` pins the code `assignee_stopped`; three files of AD-1343 look for `admitted but not executed`; `stopped by the Captain's order` in `test_ad1383_one_instance_acts.py` and in BF-1072's file is the sender's text, which is not changed | yes |
| No sleep in T-1 | search for `sleep` in this contract's T-1 | none; `_until`, which the real ship's case calls, polls with a limit | yes |
| No other code builds a federation bridge, or hands a certificate to the registry | search for `FederationBridge(` and `import_transfer_certificate(` in `src/probos` of round 2's candidate | one constructor (`startup/fleet_organization.py`); the registry's method is called in `federation/bridge.py` and `federation/continuity.py` | yes |
| Nothing else uses the worker or its function | search for `instance_alerts` in round 2's candidate | the module, `startup/finalize.py`, `startup/shutdown.py` and T-1 | yes |
| The number is free | `scripts/ad_ceiling.py`; `git log --all --oneline --grep=AD-1449` | ceiling AD-1448, next AD-1449; no hit | yes |

**Not verified:** I ran nothing, in the repairs of rounds 1 and 2 neither. That a junction is followed by `os.path.realpath` and not by `os.path.abspath` is Python's documented behaviour. `git grep` was denied, so searches of the whole tree ran in the worktrees named in section 13. What a write of the witness costs on a slow disk was not measured: it runs on the event loop, one small file, twice in a transfer.

**Existing names that hold one of the letter groups this contract avoids:** the directory `tests/fixtures`, in the paths of T-2, of S-9.2 and of one row of section 13, and no other.

## 15. Prior Art and Blind Spots

**Inside.** Slice 1; AD-1265 (what a snapshot holds); AD-1266 (the restore that is not built: when it is, it should name this file and leave it alone); BF-1009 (an alert counts as raised when the Ward Room took it), adopted; BF-1017 (a state file beside the databases), whose loss at a restore is why this one lies elsewhere. `docs/development/ship-ledger.md` says the same of the hash chain: a restore takes the chain back with the data, and only a holder outside notices.

**Outside (three sources, two searches, read as summaries).**

- **A virtual domain controller put back from a snapshot** ([Microsoft](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/introduction-to-active-directory-domain-services-ad-ds-virtualization-level-100)): an id held outside the snapshot is compared with the one inside at each start, and the copy is given a new instance id. **Adopted:** the value outside, and the comparison at each start. **Rejected:** the new id, because here it would be a new person.
- **State continuity for enclaves, [Memoir](https://www.andrew.cmu.edu/user/bparno/papers/memoir.pdf) and [ROTE](https://arxiv.org/pdf/1701.00981):** a counter outside the state shows a rollback, and a counter that is written first cannot tell a rollback from a crash. **Adopted:** the separate state for that case, and a person who decides. ROTE keeps the counter with other machines, which would also find a copy elsewhere. **Considered, deferred:** it needs peers that are always there.

**Blind spots found.** (1) A second attempt inside one tick of the clock has the same certificate hash; without the mark `unfinished` in the check, its refusal would take out the entry of the first (T-1: `test_a_failed_attempt_takes_out_its_own_entry_only`). (2) A reset ship keeps the witness of the ship before it. (3) A data directory that is moved leaves its witness behind; the next start makes a new one from the database. (4) The file has the same protection as `identity.db`, that of the operating system's account: a program that can write the one can write the other, and a false entry would refuse a colleague until somebody takes it out by hand. (5) When a person may come back to her ship one day, the entry must go with the departure, or the next start would refuse her again. (6) "Beside the data directory" can be a place that does not last: the layer of a container (9a, R5). (7) A link to the data directory that is pointed at an older copy has that copy's own folder as its place, without a witness (2.7).
