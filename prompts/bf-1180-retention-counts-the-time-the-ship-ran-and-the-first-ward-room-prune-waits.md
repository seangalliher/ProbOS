# BF-1180: retention counts the time the ship ran, and the first Ward Room prune waits for the Captain

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Amended:** 2026-12-30, same author, after the ruling on the live probe (#2337): the probe is optional and needs the Captain's approval, the ship reports the first pass itself, and #2337 stays open after the merge. No code block, test or mutant changed.
**Amended again:** 2026-12-30, same author: block D-2 added, the reviewed store-baseline row for the table of S-9, which `check_store_registry.py --check` reported as missing on the built candidate. No existing block, test or mutant changed.
**Amended after review round 1:** 2026-12-30, same author: findings 1 to 8 of the whole review of tree `a15d3297` repaired (section 2.6); finding 9 goes to #2333. Changed: S-7a, S-7c, S-8c, S-9, S-11, D-1, T-1, sections 1, 2, 4 to 8, 10 and 13 to 15, Q-GK1 and Q-GK2.
**Amended after review round 2:** 2026-12-30, same author: finding N3 repaired in T-1; N1 and N2 recorded on #2333 (section 2.7). Changed: T-1 (the cleanup only), one comment in S-7a, Q-GK2, and sections 2.4 to 2.7, 5, 7 and 13. No production statement, case, expected result or mutant changed.
**Amended after review round 3:** 2026-12-30, same author, after the brake decision (split, words only; section 2.7): the limit of the thread check, the reach of N1 and N2 and what bounds `_drain` are said as they are, and the text for #2333 is section 2.8. Changed: one comment in S-7a, Q-GK1, Q-GK2, and sections 2.4 to 2.8, 7 and 13. No product code changed except that comment; no statement, case, expected result or mutant changed, and T-1 is untouched.
**Amended after review round 4:** 2026-12-30, same author, after the decision to continue (round five, words only; section 2.7): what the thread check compares, and what it misses, is said as it is (N5, N6). Changed: the comment in S-7a, two docstrings in S-7c, the `one_copy_each` docstring in S-8c, Q-GK1, Q-GK2, and sections 2.4, 2.6 to 2.8, 7, 8, 13 and 15. No product code changed except those comments and docstrings; no statement, case, expected result or mutant changed, and T-1 is untouched.
**Status:** drafted by reading. I ran no test, imported nothing and could not read the vessel's data: line numbers and expected results come from reading. **Owning issue:** #2337.
**Dependencies:** none. One slice, gated alone. **Base:** commit `106281711769465e0033e86eccac849bb46714f6`, tree `1aa24c1d23f04f9d14f9d1e707c310fb2cd6b63a`; every block also applies to `55aac7794f38c76cb372070294cbbec7b111fbaf` and to `8f7ffc92226bd069397d009bfefbfb98a099fa1d` (section 13). SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1180, given by the orchestrator (enumeration of 20:35Z). It is a defect, so no AD is allocated. AD ceiling on this tree: AD-1438 (`scripts/ad_ceiling.py`).
**Size:** 34 edit blocks and one whole-file replacement in 15 files of `src/`, 2 blocks in `docs/`, 3 in existing tests and fixtures, 2 tracker blocks, 1 new test file (22 functions, 28 cases).
**Time-bound:** the newest event is from 2026-12-24 20:18Z. The old code deletes every event if the ship starts after 2026-12-31 20:18Z. A merge does not prevent that; **the Captain's action in section 9 does**, on the old code or the new.

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. **Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell (a script is a file, run as a file). A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

1. **Two stores age while the ship is off.** `EventLog.prune` cuts at `now - retention_days` (`substrate/event_log.py:1365`) and `CognitiveJournal.prune` does the same (`cognitive/journal.py:442`) for its seven tables. Their loops first run one hour after a start (`runtime.py:4357`, `:4377`). After more than 7 days off, that first pass deletes the last session's events.
2. **The Ward Room prune may never run.** `_prune_loop` sleeps `prune_interval_seconds` (86,400) before its first pass and starts again at every start (`ward_room/threads.py:1140`).
3. **The pass is not safe for a backlog**, and making item 2 run would send months of threads through it:
   - Every thread id, then every thread and post id, goes into one `IN (...)` (`:1020`, `:1059`, `:1073`). Above SQLite's variable limit the statement fails. The second list is bound **after** the archive was appended, so each retry appends the same records again.
   - The archive leaves out the endorsement rows, `parent_id`, `edited_at`, `deleted`, `delete_reason`, `deleted_by`, `locked`, `max_responders` and `channel_name`. The pass then deletes them. A post that was deleted by moderation reads as an ordinary post in the archive.
   - Posts are deleted by `thread_id`, so a reply that arrives while the archive is written is deleted without a copy.
   - Two copies of one record make `ward_room_lookup` answer "ambiguous" (`ward_room/lookup.py:790-793`).
   - The lookup reads at most 64 MiB of archive (`lookup.py:59`), and the archive already holds 62 MB (#2323). A backlog goes into the newest file, which is read first, so the oldest records fall out of reach.

## 2. Decisions

### 2.1 Age is time the ship ran

All three stores take their cutoff from `VesselClock.wall_cutoff` through one new helper, `retention_cutoff`. Stored timestamps do not change. Row caps stay as they are. The Ward Room is included: its threads are the crew's shared record, and with item 2 repaired the first pass after ten days off would otherwise archive all of them.

**When the ledger did not load.** `VesselClock.start()` can fail, and the boot goes on with an empty ledger (`startup/cognitive_services.py:673-678`). An empty ledger reads as calendar time, which is this defect again. The clock therefore gets a `ready` property. Until it is true, the EventLog and journal skip the age stage (the row caps still apply, and a warning is logged) and the Ward Room pass does not run.

**Calendar limits that stay calendar, because each is a promise about real time or a security record:** browser recordings (`recording_retention_days`), room transcripts (`transcript_retention_days`) and the security audit log (`audit_retention_days`). This change touches none of them.

Rejected: "keep calendar age and never prune the last session" (the issue's second option). It needs a session boundary in three stores, and a second long stop would still delete the session before the last.

### 2.2 When the Ward Room prune is due

The time of the last completed pass is stored in `ward_room.db` (`prune_state`, one row). A look happens five minutes after a start and then when due. The interval is **calendar** time: it says how often to look, not how old a thread is. A pass that finds nothing reads the stored time and the candidates and writes the stored time once; a first pass also makes its report. Its cost was not measured. A pass that fails, or that is cancelled before its last batch has ended, records nothing and stays due.

### 2.3 The hold on the first pass

| Rank | Option | For | Against |
|---|---|---|---|
| 1, **chosen** | **The stored time is the hold.** With no completed pass on record, the loop never moves a thread: it logs a report. The Captain approves through the existing `POST /api/ward-room/prune`, naming the largest number of threads the pass may move. | No new setting, no restart; the approval is tied to the reported number; a new ship is never held, because its first pass finds nothing and is recorded; a restored older database is held again, the safe side | The approval is an HTTP call, not a card |
| 2 | A setting `ward_room.first_prune_approved` | Simple to read | Needs an edit and a restart, is not tied to a number, stays in the file for ever |
| 3 | An item in the approval inbox | Visible in the HXI | A new request kind, its fulfiller and UI, for one use |
| 4 | No hold: a few threads per pass | Nothing to approve | The issue says the Captain decides first |

**Approval rule.** `{"approve_up_to": N}`: the pass runs when it would move N threads or fewer. If more have aged since the report, it answers 409 with a new report. The pass chooses its threads once, compares their number with N and moves no other thread; one that ages after that choice waits for the next pass. This holds for the loop and the route, not for the service method that only tests call (2.5). Once a pass has completed, the loop and the route run without an approval, as the route does today. The route has no authentication of its own today (the API has none beyond CORS) and this change adds none.

**Where the report goes.** (a) To the log, at each look while held; the first look is about five minutes after the vessel's next start. (b) `GET /api/ward-room/prune-report`, at any time while the ship runs. (c) To #2337, posted from (a) or (b) after that start; the issue stays open until then (section 9). ProbOS itself posts nothing to GitHub. A probe on a copy of the ship's files before the merge is optional and needs the Captain's approval (section 4); nothing waits for it.

### 2.4 The pass

- **Batches of 100 threads**, oldest first: read, append to the archive and flush to disk, delete, commit. Statements bind at most 500 ids.
- **A thread is deleted whole or not at all.** One statement deletes it, and a trigger takes its posts and their votes in the same statement. The statement asks the rules again, and compares four values, as text, with what was read: the number of posts, their newest edit time, the number of votes and their newest time. If the rules now keep the thread, or one of the four differs, the thread stays whole, and a later pass that takes it archives it whole. A lock, a mode or the 24-hour DM flag that changes in that moment does not keep it: the record then holds the older value. A change that leaves all four the same is missed, and the thread goes with the older vote or text in its record (2.7, N1). This can happen when two writes fall in one clock tick, or after the clock stepped back. A new reply always shows, because it changes the count and a post is deleted only with its thread.
- **The archive record holds every column** of the thread, its posts and their votes, `pinned` included (always 0 here). Old records stay readable. The lookup shows an archived post's deletion flag as it does for a live one.
- **A repeated record is harmless** up to the lookup's limit of 32 matches (2.7, N2). For each thread or post the lookup keeps one archived copy: the one with the most posts, and the newest of equals. No separate journal of batches is needed. The archive may already hold repeats, and copies the old code left without their posts.
- **A torn last line does not swallow the next record:** the writer first ends it with a newline.
- **One pass at a time** (a lock) for the loop and the route, so they cannot archive the same threads twice.
- **A cancel waits for the batch at work.** Its append, delete and commit end first; then the pass ends and the lock is free. Stopping the ship can wait for one batch of at most 100 threads. The same holds for the write of the stored time.
- **The lookup reads up to 256 MiB.** The report gives the archive's size with the backlog; the first prune is approved only if that stays under the limit (section 9).

Rejected as heavier than needed: a second database connection with one transaction over file and delete (a file write cannot join it); an index of the archive; compressing old months; a column that marks archived threads.

### 2.5 Out of scope, one line each

- `archive_dm_messages` hides DM threads after 24 calendar hours, time off included. It deletes nothing.
- `ward_room.retention_days_captain` above 0 has no effect of its own (`threads.py:1009`).
- The lookup still reads the newest 12 monthly files.
- The journal's one cutoff covers all seven of its tables: `journal`, `chain_traces`, `cycle_posts`, `causal_templates`, `cycle_causes`, `crew_attention_shadow` and `ward_room_reads`. All seven now age in time the ship ran. The two shadow stores with a database of their own (`belief_revision.shadow_retention_days`, `group_chat.deliberation_metrics_retention_days`) are not touched and keep calendar time.
- `WardRoomService.prune_old_threads` runs a pass with the retention its caller names, without the hold, the clock check or the lock (review round 1, finding 9). It goes to #2333 with the text of 2.8, F9.
- What the ship keeps beyond these limits is #2323.
- `ward_room.db` stays undeclared in the store registry: declaring it is a larger change of the kind of #2344, so D-2 updates the reviewed baseline row instead.

### 2.6 Review round 1: the options for findings 1 to 3

All nine findings stand. Findings 1 to 3 were design questions.

**Finding 1, the approved number did not bound the pass.**

| Rank | Option | For | Against |
|---|---|---|---|
| 1, **chosen** | One selection per pass (ids, cutoffs, time): the report counts it and the pass moves no other thread; reads and deletes can only drop ids | Bound by construction; one path instead of two selections | An id chosen early must be asked again before it goes, so the delete repeats the rules |
| 2 | Select again and refuse if the number grew | Small | The gap stays between that check and the delete |
| 3 | Fix only the time and pass it on | Smallest | A vote removed or a pin taken off in between still adds a thread |

**Finding 2, a cancel left work running and writes uncommitted.** Every Ward Room writer shares one connection, and any of them commits what another has begun.

| Rank | Option | For | Against |
|---|---|---|---|
| 1, **chosen** | Each batch, and the write of the stored time, is a task of its own that a cancel waits for (`await_result_task`, already in the tree); one statement deletes a thread with its posts and votes | A commit by any writer holds whole threads; nothing needs a rollback; no other writer changes | A trigger in the schema; a stop waits for one batch |
| 2 | One write lock for all Ward Room writers, with a rollback | A true transaction | Some twenty write sites in three files change, and a missed one breaks it |
| 3 | A second connection for the prune | Its own transaction | A post could fail with "database is locked" when its connection holds a read open while the prune commits |
| 4 | A rollback on the shared connection | Small | It would undo another writer's half-made post |

After a cancel the archive holds the finished batches, `prune_state` holds no time (unless the cancel came during the write of that time, when every batch had ended), and the next pass is due, or held again if it is the first.

**Finding 3, a late reply split a thread over two archive records.**

| Rank | Option | For | Against |
|---|---|---|---|
| 1, **chosen** | A thread whose number of posts or votes, or their newest edit or vote time, changed while it was archived stays whole, and a later pass that takes it archives it whole | Covers edits and votes too (limit: 2.7, N1); no change of format or of the lookup's contract | One more copy in the archive for each such thread |
| 2 | The lookup joins the fragments | Nothing is archived twice | Changes the lookup for every reader; must join participants, which decides who may read a DM; a live thread would need its archive read as well |
| 3 | Refuse replies while a batch is archived | Simple to reason about | A post could fail because of housekeeping |

The archive's record gains one field (`pinned`); its one reader, `ward_room/lookup.py`, reads by name and ignores it. `ward_room.db` gains a trigger; `src/` has one statement that deletes from `threads`, the prune's. Because S-7c was largely rewritten and the schema gained that trigger, review round 2 was a whole review.

### 2.7 Review round 2

All three findings stand, by reading.

| # | Decision | Reach and reason |
|---|---|---|
| N1, P2 | **Filed on #2333** | Ordinary in kind, very unlikely; not a regression. `_THREAD_STATE` misses a changed vote (or an edit) only if its four values, as text, all stay the same. Both writers stamp `time.time()` (`messages.py:530`, `:624`), which on the Captain's host moves in steps of 15.6 ms, so two writes in one tick get one time; a clock that stepped back can hide a change too. The change must also fall between the read and the delete, on a thread quiet for its whole limit. Votes have callers; `edit_post` has none. The base has no guard: it deletes such a thread whatever changed |
| N2, P2 | **Filed on #2333** | Ordinary in kind, very unlikely; not a regression. The scan stops at 32 raw matches, so 32 earlier copies of one thread hide a newer one. That takes 32 passes that each archived the thread and then kept it: a vote changed in the window each time, or the delete failed. At most 31 passes a month holds only for the default interval: `prune_interval_seconds` is configurable, and `run_prune` (the route) does not check it. The limit and the scan are the base's (`lookup.py:56`, `:369-371`), where two copies already answered "ambiguous" |
| N3, P3 | **Repaired in T-1** | A regression of the new test file. `_session` stops its loop in `finally`; both cancel tests open their gate and drain their task in `finally`. `GUARD` bounds `_drain`'s first wait only; it then waits until the task has ended, however long its I/O takes. The autouse cleanup stops a prune loop before it closes the service |

Repairing N1 or N2 now would change the delete's statement or the scan that every lookup uses, and needs new cases and mutants, for two gaps that are ordinary in kind but very unlikely, and that leave no thread worse off than the base did.

**Review round 3 and the brake (2026-12-30).** Round 3 found no new defect of behaviour. It corrected the reach of N1 and N2, which this section had called injected-only, and what row N3 said of `GUARD`. The design holds. **Decision: split, words only.** The converged part lands; N1 and N2 are filed on #2333 with the text of 2.8; one short review of the words follows. It confirms that the words match the code, that nothing but comments and documents changed since round 3's candidate, and that the rebuild on the new main kept every block.

**Review round 4 (2026-12-30).** It found two false statements about the thread check (N5, N6) and no new defect of behaviour. The design holds. **Decision: continue, round five, words only.** The loop ends when round five is ready; a false statement it finds needs a new decision, and the default is then to delete the sentence, not to reword it.

### 2.8 The text for #2333

The orchestrator posts this section there. It is the only copy in this contract.

> **From BF-1180 (#2337)**
> - [ ] **N1, P2, ordinary in kind and very unlikely, not a regression.** The prune can delete a thread whose last edit or vote change is not in the archive. `_THREAD_STATE` (`ward_room/threads.py`) holds only the number of a thread's posts with their newest edit time, and the number of its votes with their newest time. A change is missed only when these four values, compared as text, all stay the same. This can happen when two writes fall in one clock tick (15.6 ms on the Captain's host), or after the clock stepped back. A change that lowers the newest time is seen. It must also land between the pass's read and its delete, on a thread past its retention. Only votes have callers today; `edit_post` has none. A new reply always shows. Loss: the archive keeps the older vote or text. Before BF-1180 there was no check. Smallest repair: compare the full content (each vote's id, direction and time; each post's id, edit time and body) in a set order and with NULLs handled, because an unstable order would keep threads forever. Cases: a vote flip and an edit with an equal time.
> - [ ] **N2, P2, ordinary in kind and very unlikely, not a regression.** `scan_archive` (`ward_room/lookup.py`) stops at `MAX_RAW_MATCHES = 32` raw matches, before `one_copy_each` removes repeats, so a later, newer copy can be missed. The lookup then reports the scan as incomplete. It needs 32 earlier copies of one thread, so 32 passes that each archived it and then kept it: a vote changed in the window each time, or the delete failed. A reply does not repeat this, because it makes the thread recent again. The default daily interval makes this remote; a shorter `prune_interval_seconds` or repeated calls to the prune route make it less so. Smallest repair: keep the best copy of each thread or post during the scan and count distinct matches, with the byte and file limits and each copy's participant list unchanged. Case: the newest copy after 32 older ones.
> - [ ] **F9, P2, injected-only, not a regression.** `WardRoomService.prune_old_threads()` runs a pass without the first-pass hold, the clock check or the lock. Only tests call it. Smallest repair: remove it from the service, or send it through `run_prune`.

## 3. Implementation

**Two commits.** C1: this contract, S-1 to S-12, D-1, D-2, T-1 to T-3, subject `BF-1180: retention counts the time the ship ran, and the first Ward Room prune waits (#2337)`. C2: `PROGRESS.md`, `DECISIONS.md` and the ledger pair. Bodies end `Refs #2337.`

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; if the optional probe is run, a stop named in section 4.

### S-1: `src/probos/substrate/vessel_clock.py` (4 blocks)

S-1a (`:175`). SEARCH:
```python
        self._started = False
        self._heartbeat_task: asyncio.Task[None] | None = None
```
REPLACE:
```python
        self._started = False
        self._ready = False  # BF-1180: True once start() has loaded the ledger and recorded this boot's stasis
        self._heartbeat_task: asyncio.Task[None] | None = None
```

S-1b (`:185`). SEARCH:
```python
    @property
    def boot_stasis(self) -> StasisInterval | None:
```
REPLACE:
```python
    @property
    def ready(self) -> bool:
        """BF-1180: whether ``start()`` finished. Until then the ledger is empty and every age is a calendar age."""
        return self._ready

    @property
    def boot_stasis(self) -> StasisInterval | None:
```

S-1c (`:295`). SEARCH:
```python
        self._boot_stasis = interval
        return interval
```
REPLACE:
```python
        self._boot_stasis = interval
        self._ready = True
        return interval
```

S-1d (`:385`). SEARCH:
```python
    return clock.to_active(now_wall) - clock.to_active(since_wall)
```
REPLACE:
```python
    return clock.to_active(now_wall) - clock.to_active(since_wall)


def retention_cutoff(clock: VesselClock | None, days: float, now_wall: float) -> float:
    """BF-1180 (#2337): the wall time before which a row is older than ``days`` days the ship ran.

    Without a clock it is ``now_wall`` less the days, as every store computed before.
    """
    keep_seconds = days * 86400
    if clock is None:
        return now_wall - keep_seconds
    return clock.wall_cutoff(keep_seconds, now_wall)


def prunable_days(clock: VesselClock | None, days: int, store: str) -> int:
    """BF-1180: ``days`` once the clock's ledger is loaded, else 0, which a store's prune reads as "no age limit".

    An unloaded ledger would count the time the ship was off and delete the last session's rows.
    """
    if days > 0 and (clock is None or not clock.ready):
        logger.warning(
            "BF-1180: the vessel clock has no loaded ledger, so %s is not pruned by age this time; "
            "its row cap still applies",
            store,
        )
        return 0
    return days
```

### S-2: `src/probos/substrate/event_log.py` (3 blocks)

S-2a (`:26`). SEARCH:
```python
from probos.security.pii_redaction import PIIRedactor
```
REPLACE:
```python
from probos.security.pii_redaction import PIIRedactor
from probos.substrate.vessel_clock import VesselClock, retention_cutoff
```

S-2b (`:1337`). SEARCH:
```python
    async def prune(self, retention_days: int = 7, max_rows: int = 100_000) -> int:
        """Delete events older than retention_days and enforce max_rows cap.

        Returns number of rows deleted.
```
REPLACE:
```python
    async def prune(
        self, retention_days: int = 7, max_rows: int = 100_000, *, clock: VesselClock | None = None,
    ) -> int:
        """Delete events older than retention_days and enforce max_rows cap.

        Returns number of rows deleted. BF-1180 (#2337): with ``clock`` the age is time the ship ran,
        so a stasis ages no event; without one it is calendar time.
```

S-2c (`:1364`). SEARCH:
```python
                    from datetime import timedelta
                    cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
```
REPLACE:
```python
                    from datetime import timedelta
                    now = datetime.now(timezone.utc)
                    now_wall = now.timestamp()
                    keep_seconds = now_wall - retention_cutoff(clock, retention_days, now_wall)  # BF-1180
                    cutoff = (now - timedelta(seconds=keep_seconds)).isoformat()
```

### S-3: `src/probos/cognitive/journal.py` (3 blocks)

S-3a (`:17`). SEARCH:
```python
from probos.protocols import ConnectionFactory, DatabaseConnection
```
REPLACE:
```python
from probos.protocols import ConnectionFactory, DatabaseConnection
from probos.substrate.vessel_clock import VesselClock, retention_cutoff
```

S-3b (`:429`). SEARCH:
```python
    async def prune(self, retention_days: int = 14, max_rows: int = 500_000) -> int:
        """Delete journal entries older than retention_days and enforce max_rows.

        Returns number of rows deleted.
```
REPLACE:
```python
    async def prune(
        self, retention_days: int = 14, max_rows: int = 500_000, *, clock: VesselClock | None = None,
    ) -> int:
        """Delete journal entries older than retention_days and enforce max_rows.

        Returns number of rows deleted. BF-1180 (#2337): with ``clock`` the age is time the ship ran,
        for every table this method prunes; without one it is calendar time.
```

S-3c (`:442`). SEARCH:
```python
            cutoff = _time.time() - (retention_days * 86400)
```
REPLACE:
```python
            cutoff = retention_cutoff(clock, retention_days, _time.time())  # BF-1180
```

### S-4: `src/probos/runtime.py` (4 blocks)

S-4a (`:131-132`). SEARCH:
```python
from probos.substrate.spawner import AgentSpawner
```
REPLACE:
```python
from probos.substrate.spawner import AgentSpawner
from probos.substrate.vessel_clock import prunable_days
```

S-4b (`:4359`). SEARCH:
```python
                    await self.event_log.prune(
                        retention_days=cfg.retention_days,
                        max_rows=cfg.max_rows,
                    )
```
REPLACE:
```python
                    await self.event_log.prune(  # BF-1180 (#2337): the age is time the ship ran
                        retention_days=prunable_days(self.vessel_clock, cfg.retention_days, "the event log"),
                        max_rows=cfg.max_rows,
                        clock=self.vessel_clock,
                    )
```

S-4c (`:4379`). SEARCH:
```python
                    await self.cognitive_journal.prune(
                        retention_days=cfg.retention_days,
                        max_rows=cfg.max_rows,
                    )
```
REPLACE:
```python
                    await self.cognitive_journal.prune(  # BF-1180 (#2337): the age is time the ship ran
                        retention_days=prunable_days(self.vessel_clock, cfg.retention_days, "the cognitive journal"),
                        max_rows=cfg.max_rows,
                        clock=self.vessel_clock,
                    )
```

S-4d (`:3477`). SEARCH:
```python
            notebook_quality_engine=self._notebook_quality_engine,  # AD-1140
```
REPLACE:
```python
            notebook_quality_engine=self._notebook_quality_engine,  # AD-1140
            vessel_clock=self.vessel_clock,  # BF-1180: the Ward Room's retention age; started in Phase 4
```

### S-5: `src/probos/startup/communication.py` (2 blocks)

S-5a (`:395`). SEARCH:
```python
) -> CommunicationResult:
```
REPLACE:
```python
    vessel_clock: Any = None,  # BF-1180 (#2337): the runtime's VesselClock, for the Ward Room's retention age
) -> CommunicationResult:
```

S-5b (`:522`). SEARCH:
```python
            identity_registry=identity_registry,  # BF-103
```
REPLACE:
```python
            identity_registry=identity_registry,  # BF-103
            vessel_clock=vessel_clock,  # BF-1180
```

### S-6: `src/probos/ward_room/service.py` (3 blocks)

S-6a (`:59-61`). SEARCH:
```python
        identity_registry: Any = None,  # BF-103: for sovereign ID resolution
    ):
        self.db_path = db_path
```
REPLACE:
```python
        identity_registry: Any = None,  # BF-103: for sovereign ID resolution
        vessel_clock: Any = None,  # BF-1180: the runtime's VesselClock; None ages threads in calendar time
    ):
        self._vessel_clock = vessel_clock
        self.db_path = db_path
```

S-6b (`:157`). SEARCH:
```python
            channel_cache=self._channels._channel_cache,
            identity_registry=self._identity_registry,
```
REPLACE:
```python
            channel_cache=self._channels._channel_cache,
            identity_registry=self._identity_registry,
            vessel_clock=self._vessel_clock,
```

S-6c (`:474`). SEARCH:
```python
        await self._threads.stop_prune_loop()
```
REPLACE:
```python
        await self._threads.stop_prune_loop()

    async def run_prune(self, *, approve_up_to: int | None = None) -> dict[str, Any]:
        """BF-1180 (#2337): one retention pass now, or why there was none. ``ThreadManager.run_prune`` says how."""
        result = await self._threads.run_prune(approve_up_to=approve_up_to)
        if result["status"] == "completed":
            self._last_stats = await self._build_stats()
        return result

    async def prune_report(self) -> dict[str, Any]:
        """BF-1180: what the next retention pass would move. Reads only."""
        return await self._threads.prune_report()
```

### S-7: `src/probos/ward_room/threads.py` (4 blocks)

S-7a (`:11-18`). SEARCH:
```python
from typing import Any, Callable

from probos.cognitive.similarity import jaccard_similarity, text_to_words
from probos.cycle_trace import current_cycle_id  # AD-1360 (#1828)
from probos.ward_room.models import WardRoomThread, extract_mentions
from probos.ward_room.unread import MAX_WINDOW_ITEMS  # AD-1438 (#2311)

logger = logging.getLogger(__name__)
```
REPLACE:
```python
from typing import Any, Callable, NamedTuple

from probos.cognitive.similarity import jaccard_similarity, text_to_words
from probos.cycle_trace import current_cycle_id  # AD-1360 (#1828)
from probos.execution.workspace_results import await_result_task  # BF-1180: the shared wait that outlasts a cancel
from probos.substrate.vessel_clock import VesselClock, retention_cutoff, utc_text
from probos.ward_room.lookup import ARCHIVE_GLOB, MAX_ARCHIVE_BYTES, MAX_LINE_BYTES
from probos.ward_room.models import WardRoomThread, extract_mentions
from probos.ward_room.unread import MAX_WINDOW_ITEMS  # AD-1438 (#2311)

logger = logging.getLogger(__name__)

#: BF-1180 (#2337): threads archived and deleted in one commit. A pass over a backlog is many short
#: transactions, and one that fails repeats at most this many archive records.
PRUNE_BATCH_THREADS = 100
#: BF-1180: ids bound in one statement, below SQLite's variable limit on every build (999 before 3.32).
MAX_SQL_IDS = 500
#: BF-1180: seconds after a start before the first look, so that a pass that is due does not compete with the start.
PRUNE_START_DELAY_SECONDS = 300.0

# BF-1180: every column of the pruned rows goes to the archive, because the prune then deletes them.
_THREAD_COLUMNS = (
    "id", "channel_id", "author_id", "author_callsign", "title", "body", "created_at", "last_activity",
    "thread_mode", "net_score", "reply_count", "max_responders", "locked", "pinned", "archived", "channel_name",
)
_POST_COLUMNS = (
    "id", "parent_id", "author_id", "author_callsign", "body", "created_at", "edited_at", "deleted",
    "delete_reason", "deleted_by", "net_score",
)
_ENDORSEMENT_COLUMNS = ("target_id", "target_type", "voter_id", "direction", "created_at")
#: BF-1180: a thread the pass may move. It binds the cutoff of every thread, then the one of a thread voted up.
_PRUNEABLE = "pinned = 0 AND last_activity < ? AND (net_score <= 0 OR last_activity < ?)"
#: BF-1180: a thread's posts and votes as one text: the number of posts, their newest edit time, the number of votes
#: and their newest time. The pass reads it with the rows it archives and deletes the thread only if it is unchanged.
#: Limit (#2333): a change that leaves this text the same is missed. This can happen when two writes fall in one clock
#: tick, or after the clock stepped back.
_THREAD_STATE = (
    "((SELECT COUNT(*) || ' ' || COALESCE(MAX(edited_at), 0) FROM posts WHERE thread_id = threads.id) || ' ' || "
    "(SELECT COUNT(*) || ' ' || COALESCE(MAX(created_at), 0) FROM endorsements WHERE target_id = threads.id "
    "OR target_id IN (SELECT id FROM posts WHERE thread_id = threads.id)))"
)
_THREADS_SQL = (
    "SELECT " + ", ".join(_THREAD_COLUMNS) + ", " + _THREAD_STATE
    + " FROM threads WHERE " + _PRUNEABLE + " AND id IN ({ids}) ORDER BY last_activity, id"
)
_POSTS_SQL = (
    "SELECT thread_id, " + ", ".join(_POST_COLUMNS) + " FROM posts WHERE thread_id IN ({ids}) ORDER BY created_at, id"
)
_ENDORSEMENTS_SQL = "SELECT id, " + ", ".join(_ENDORSEMENT_COLUMNS) + " FROM endorsements WHERE target_id IN ({ids})"


class _PruneSelection(NamedTuple):
    """BF-1180 (#2337): the threads of one pass, chosen once. The report counts them, and the pass moves no other."""

    ids: list[str]  # oldest activity first
    cutoffs: tuple[float, float]  # what ``_PRUNEABLE`` binds
    now: float


def _archive_lines(records: list[dict[str, Any]]) -> list[bytes]:
    """Each record as its archive line: ASCII JSON and a newline."""
    return [(json.dumps(record) + "\n").encode("ascii") for record in records]


def _archive_size(archive_dir: Any) -> tuple[int, int]:
    """The number of the archive's monthly files and their bytes."""
    from pathlib import Path

    root = Path(archive_dir)
    sizes = [path.stat().st_size for path in root.glob(ARCHIVE_GLOB)] if root.is_dir() else []
    return len(sizes), sum(sizes)
```

S-7b (`:154`). SEARCH:
```python
        identity_registry: Any = None,  # BF-103: for sovereign ID resolution
    ) -> None:
        self._db = db
```
REPLACE:
```python
        identity_registry: Any = None,  # BF-103: for sovereign ID resolution
        vessel_clock: VesselClock | None = None,  # BF-1180: threads age in time the ship ran; None: calendar time
    ) -> None:
        self._vessel_clock = vessel_clock
        self._prune_lock = asyncio.Lock()  # BF-1180: one retention pass at a time
        self._db = db
```

S-7c (`:978-1162`, the body of `prune_old_threads`, `count_pruneable`, `start_prune_loop` and `_prune_loop`). SEARCH:
```python
        """Prune old threads, optionally archiving to JSONL first."""
        if not self._db:
            return {"threads_pruned": 0, "posts_pruned": 0, "endorsements_pruned": 0,
                    "archived_to": None}

        now = time.time()
        regular_cutoff = now - (retention_days * 86400)
        endorsed_cutoff = now - (retention_days_endorsed * 86400)

        candidates: list[dict[str, Any]] = []
        async with self._db.execute(
            "SELECT id, channel_id, author_id, title, body, created_at, last_activity, "
            "pinned, locked, thread_mode, max_responders, reply_count, net_score, "
            "author_callsign, channel_name "
            "FROM threads WHERE pinned = 0 AND last_activity < ?",
            (regular_cutoff,),
        ) as cursor:
            async for row in cursor:
                candidates.append({
                    "id": row[0], "channel_id": row[1], "author_id": row[2],
                    "title": row[3], "body": row[4], "created_at": row[5],
                    "last_activity": row[6], "pinned": bool(row[7]), "locked": bool(row[8]),
                    "thread_mode": row[9], "max_responders": row[10],
                    "reply_count": row[11], "net_score": row[12],
                    "author_callsign": row[13], "channel_name": row[14],
                })

        pruneable: list[dict[str, Any]] = []
        for t in candidates:
            if t["net_score"] > 0 and t["last_activity"] >= endorsed_cutoff:
                continue
            if t["author_id"] == "captain" and retention_days_captain == 0:
                continue
            pruneable.append(t)

        if not pruneable:
            return {"threads_pruned": 0, "posts_pruned": 0, "endorsements_pruned": 0,
                    "archived_to": None}

        thread_ids = [t["id"] for t in pruneable]

        post_map: dict[str, list[dict]] = {tid: [] for tid in thread_ids}
        placeholders = ", ".join("?" for _ in thread_ids)
        async with self._db.execute(
            f"SELECT id, thread_id, author_id, author_callsign, body, created_at, net_score "
            f"FROM posts WHERE thread_id IN ({placeholders})",
            thread_ids,
        ) as cursor:
            async for row in cursor:
                post_map[row[1]].append({
                    "id": row[0], "author_id": row[2], "author_callsign": row[3],
                    "body": row[4], "created_at": row[5], "net_score": row[6],
                })

        all_post_ids: list[str] = []
        for posts in post_map.values():
            all_post_ids.extend(p["id"] for p in posts)

        if archive_path:
            records = []
            for t in pruneable:
                records.append({
                    "thread_id": t["id"],
                    "channel_id": t["channel_id"],
                    "author_id": t["author_id"],
                    "author_callsign": t["author_callsign"],
                    "title": t["title"],
                    "body": t["body"],
                    "created_at": t["created_at"],
                    "last_activity": t["last_activity"],
                    "thread_mode": t["thread_mode"],
                    "net_score": t["net_score"],
                    "reply_count": t["reply_count"],
                    "posts": post_map.get(t["id"], []),
                    "pruned_at": now,
                })
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self._write_archive_sync, archive_path, records)

        target_ids = thread_ids + all_post_ids
        if target_ids:
            t_placeholders = ", ".join("?" for _ in target_ids)
            endorsement_cursor = await self._db.execute(
                f"SELECT COUNT(*) FROM endorsements WHERE target_id IN ({t_placeholders})",
                target_ids,
            )
            endorsement_count = (await endorsement_cursor.fetchone())[0]
            await endorsement_cursor.close()
            await self._db.execute(
                f"DELETE FROM endorsements WHERE target_id IN ({t_placeholders})",
                target_ids,
            )
        else:
            endorsement_count = 0

        p_placeholders = ", ".join("?" for _ in thread_ids)
        post_cursor = await self._db.execute(
            f"SELECT COUNT(*) FROM posts WHERE thread_id IN ({p_placeholders})",
            thread_ids,
        )
        post_count = (await post_cursor.fetchone())[0]
        await post_cursor.close()
        await self._db.execute(
            f"DELETE FROM posts WHERE thread_id IN ({p_placeholders})",
            thread_ids,
        )
        await self._db.execute(
            f"DELETE FROM threads WHERE id IN ({p_placeholders})",
            thread_ids,
        )
        await self._db.commit()

        from probos.events import EventType
        summary = {
            "threads_pruned": len(thread_ids),
            "posts_pruned": post_count,
            "endorsements_pruned": endorsement_count,
            "archived_to": archive_path,
            "pruned_thread_ids": thread_ids,
        }
        self._emit(EventType.WARD_ROOM_PRUNED, summary)

        return summary

    async def count_pruneable(
        self,
        retention_days: int = 7,
        retention_days_endorsed: int = 30,
        retention_days_captain: int = 0,
    ) -> int:
        """Dry-run count of pruneable threads."""
        if not self._db:
            return 0

        now = time.time()
        regular_cutoff = now - (retention_days * 86400)
        endorsed_cutoff = now - (retention_days_endorsed * 86400)

        count = 0
        async with self._db.execute(
            "SELECT author_id, last_activity, net_score "
            "FROM threads WHERE pinned = 0 AND last_activity < ?",
            (regular_cutoff,),
        ) as cursor:
            async for row in cursor:
                if row[2] > 0 and row[1] >= endorsed_cutoff:
                    continue
                if row[0] == "captain" and retention_days_captain == 0:
                    continue
                count += 1
        return count

    async def start_prune_loop(self, config: Any, archive_dir: Any) -> None:
        """Start background pruning task (AD-416)."""
        self._prune_config = config
        self._archive_dir = archive_dir
        self._prune_task = asyncio.create_task(self._prune_loop())

    async def _prune_loop(self) -> None:
        """Periodic pruning of old threads."""
        from datetime import datetime
        while True:
            await asyncio.sleep(self._prune_config.prune_interval_seconds)
            try:
                archive_path = None
                if self._prune_config.archive_enabled:
                    from pathlib import Path
                    loop = asyncio.get_running_loop()
                    await loop.run_in_executor(None, lambda: Path(self._archive_dir).mkdir(parents=True, exist_ok=True))
                    month = datetime.now().strftime("%Y-%m")
                    archive_path = str(Path(self._archive_dir) / f"ward_room_archive_{month}.jsonl")
                result = await self.prune_old_threads(
                    retention_days=self._prune_config.retention_days,
                    retention_days_endorsed=self._prune_config.retention_days_endorsed,
                    retention_days_captain=self._prune_config.retention_days_captain,
                    archive_path=archive_path,
                )
                if result["threads_pruned"] > 0:
                    logger.info(
                        "Ward Room pruned: %d threads, %d posts archived to %s",
                        result["threads_pruned"], result["posts_pruned"],
                        result.get("archived_to", "none"),
                    )
            except Exception:
                logger.warning("Ward Room prune failed", exc_info=True)
```
REPLACE:
```python
        """Prune old threads, optionally archiving to JSONL first.

        BF-1180 (#2337): a thread's age is time the ship ran (``vessel_clock``). This is the pass alone, for a
        caller that has settled whether it may run: the ship's own passes go through ``run_prune``.
        """
        if not self._db:
            return {"threads_pruned": 0, "posts_pruned": 0, "endorsements_pruned": 0, "archived_to": None}
        selection = await self._select_pruneable(retention_days, retention_days_endorsed, retention_days_captain)
        return await self._prune_selection(selection, archive_path)

    async def _select_pruneable(
        self, retention_days: int, retention_days_endorsed: int, retention_days_captain: int,
    ) -> _PruneSelection:
        """The threads past their retention now, oldest activity first."""
        now = time.time()
        cutoffs = (
            retention_cutoff(self._vessel_clock, retention_days, now),
            retention_cutoff(self._vessel_clock, retention_days_endorsed, now),
        )
        async with self._db.execute(
            "SELECT id, author_id FROM threads WHERE " + _PRUNEABLE + " ORDER BY last_activity, id", cutoffs,
        ) as cursor:
            ids = [row[0] async for row in cursor if row[1] != "captain" or retention_days_captain != 0]
        return _PruneSelection(ids, cutoffs, now)

    async def _select_by_config(self) -> _PruneSelection:
        """The threads the ship's own next pass would move."""
        config = self._prune_config
        return await self._select_pruneable(
            config.retention_days, config.retention_days_endorsed, config.retention_days_captain,
        )

    async def _prune_selection(self, selection: _PruneSelection, archive_path: str | None) -> dict[str, Any]:
        """Archive and delete the selected threads, ``PRUNE_BATCH_THREADS`` at a time, oldest first.

        Each batch is archived, deleted and committed before the next, and emits its own event. A cancel waits for
        the batch at work to end and then ends the pass, so nothing of it still runs when the caller goes on.
        """
        totals: dict[str, Any] = {
            "threads_pruned": 0, "posts_pruned": 0, "endorsements_pruned": 0, "archived_to": None,
        }
        if not selection.ids:
            return totals
        pruned_ids: list[str] = []
        for start in range(0, len(selection.ids), PRUNE_BATCH_THREADS):
            ids = selection.ids[start:start + PRUNE_BATCH_THREADS]
            batch = await await_result_task(asyncio.create_task(self._prune_batch(ids, selection, archive_path)))
            for key in ("threads_pruned", "posts_pruned", "endorsements_pruned"):
                totals[key] += batch[key]
            pruned_ids.extend(batch["pruned_thread_ids"])
        return {**totals, "archived_to": archive_path, "pruned_thread_ids": pruned_ids}

    async def _rows_in(self, sql: str, ids: list[str], *leading: Any) -> list[Any]:
        """The rows of ``sql``, whose ``{ids}`` takes at most ``MAX_SQL_IDS`` ids a statement."""
        rows: list[Any] = []
        for start in range(0, len(ids), MAX_SQL_IDS):
            chunk = ids[start:start + MAX_SQL_IDS]
            async with self._db.execute(
                sql.format(ids=", ".join("?" for _ in chunk)), (*leading, *chunk),
            ) as cursor:
                rows.extend([row async for row in cursor])
        return rows

    async def _archive_records(
        self, thread_ids: list[str], selection: _PruneSelection,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """The archive record of each thread that is still pruneable, and its ``_THREAD_STATE`` in the same order.

        The state is read before the posts and the votes, so a change between the reads shows at the delete,
        within the limit of ``_THREAD_STATE``.
        """
        records: dict[str, dict[str, Any]] = {}
        states: list[str] = []
        for row in await self._rows_in(_THREADS_SQL, thread_ids, *selection.cutoffs):
            *values, state = row
            columns = dict(zip(_THREAD_COLUMNS, values))
            thread_id = columns.pop("id")
            records[thread_id] = {
                "thread_id": thread_id, **columns, "endorsements": [], "posts": [], "pruned_at": selection.now,
            }
            states.append(state)
        thread_of = {thread_id: thread_id for thread_id in records}  # an endorsement's target -> its thread
        for row in await self._rows_in(_POSTS_SQL, list(records)):
            post = dict(zip(_POST_COLUMNS, row[1:]))
            records[row[0]]["posts"].append(post)
            thread_of[post["id"]] = row[0]
        for row in await self._rows_in(_ENDORSEMENTS_SQL, list(thread_of)):
            endorsement = {"endorsement_id": row[0], **dict(zip(_ENDORSEMENT_COLUMNS, row[1:]))}
            records[thread_of[endorsement["target_id"]]]["endorsements"].append(endorsement)
        return list(records.values()), states

    async def _prune_batch(
        self, thread_ids: list[str], selection: _PruneSelection, archive_path: str | None,
    ) -> dict[str, Any]:
        """Archive one batch, then delete each archived thread that passes the check below, and commit.

        One statement deletes a thread with its posts and their votes (the trigger in ``models.py``). Every writer of
        this store shares the connection and its commits, so whatever is committed here or by another writer is a
        whole thread, and nothing is ever rolled back under another writer. The delete asks the rules and compares
        ``_THREAD_STATE`` again. A thread that the rules now keep, or whose state changed, stays as it is; a later pass
        that takes it archives it whole. The same holds after a
        delete that failed. Limits (#2333): a change that leaves ``_THREAD_STATE`` the same is missed, and the lookup
        stops at ``MAX_RAW_MATCHES``.
        """
        records, states = await self._archive_records(thread_ids, selection)
        if archive_path and records:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self._write_archive_sync, archive_path, records)
        batch_ids = [record["thread_id"] for record in records]
        try:
            await self._db.executemany(
                "DELETE FROM threads WHERE id = ? AND " + _PRUNEABLE + " AND " + _THREAD_STATE + " = ?",
                [(thread_id, *selection.cutoffs, state) for thread_id, state in zip(batch_ids, states)],
            )
        finally:
            await self._db.commit()
        kept = {row[0] for row in await self._rows_in("SELECT id FROM threads WHERE id IN ({ids})", batch_ids)}
        moved = [record for record in records if record["thread_id"] not in kept]
        gone = [record["thread_id"] for record in moved]
        summary = {
            "threads_pruned": len(gone),
            "posts_pruned": sum(len(record["posts"]) for record in moved),
            "endorsements_pruned": sum(len(record["endorsements"]) for record in moved),
            "archived_to": archive_path,
            "pruned_thread_ids": gone,
        }
        if gone:
            from probos.events import EventType
            self._emit(EventType.WARD_ROOM_PRUNED, summary)
        return summary

    async def count_pruneable(
        self,
        retention_days: int = 7,
        retention_days_endorsed: int = 30,
        retention_days_captain: int = 0,
    ) -> int:
        """Dry-run count of pruneable threads."""
        if not self._db:
            return 0
        selection = await self._select_pruneable(retention_days, retention_days_endorsed, retention_days_captain)
        return len(selection.ids)

    async def prune_report(self) -> dict[str, Any]:
        """BF-1180 (#2337): what the next pass would move, and what the archive would then hold. Reads only."""
        if self._prune_config is None or not self._db:
            raise RuntimeError("BF-1180: the Ward Room prune is not set up")
        return await self._report_on(await self._select_by_config())

    async def _report_on(self, selection: _PruneSelection) -> dict[str, Any]:
        """The report of a pass over ``selection``. ``threads`` is the most that pass can move."""
        config, threads = self._prune_config, len(selection.ids)
        async with self._db.execute("SELECT id, channel_type FROM channels") as cursor:
            channel_types = {row[0]: row[1] async for row in cursor}
        loop = asyncio.get_running_loop()
        posts = endorsements = added = largest = 0
        by_type: dict[str, int] = {}
        activity: list[float] = []
        for start in range(0, threads, PRUNE_BATCH_THREADS):
            records, _ = await self._archive_records(selection.ids[start:start + PRUNE_BATCH_THREADS], selection)
            sizes = [len(line) for line in await loop.run_in_executor(None, _archive_lines, records)]
            added += sum(sizes)
            largest = max([largest, *sizes])
            for record in records:
                posts += len(record["posts"])
                endorsements += len(record["endorsements"])
                activity.append(record["last_activity"])
                kind = channel_types.get(record["channel_id"], "unknown")
                by_type[kind] = by_type.get(kind, 0) + 1
        files, size = await loop.run_in_executor(None, _archive_size, self._archive_dir)
        last = await self._last_prune_completed()
        return {
            "held": last is None and threads > 0,
            "last_completed_at": None if last is None else utc_text(last),
            "threads": threads,
            "posts": posts,
            "endorsements": endorsements,
            "threads_by_channel_type": by_type,
            "oldest_activity": utc_text(min(activity)) if activity else None,
            "newest_activity": utc_text(max(activity)) if activity else None,
            "archive_enabled": bool(config.archive_enabled),
            "archive_files": files,
            "archive_bytes": size,
            "archive_bytes_added": added if config.archive_enabled else 0,
            "lookup_reads_bytes": MAX_ARCHIVE_BYTES,
            "largest_record_bytes": largest,
            "lookup_reads_record_bytes": MAX_LINE_BYTES,
        }

    async def run_prune(self, *, approve_up_to: int | None = None) -> dict[str, Any]:
        """BF-1180 (#2337): one retention pass, or why there was none (``status``).

        ``"completed"``: the pass ran, and its time is stored. ``"held"``: no pass has ever completed on this
        ship and this one would move more threads than ``approve_up_to`` (None: none), so nothing moved; the
        Captain approves the first pass by number. ``"unavailable"``: the vessel clock has no loaded ledger (a
        thread's age would count the time the ship was off) or the store is not open.

        The threads are chosen once: a thread that ages after the report waits for the next pass. A failure
        propagates and stores no time, and so does a cancel that comes before the last batch has ended; the pass
        then stays due. The lock is free only when the pass has stopped working.
        """
        async with self._prune_lock:
            clock, config = self._vessel_clock, self._prune_config
            if not self._db or config is None or (clock is not None and not clock.ready):
                return {"status": "unavailable"}
            selection = await self._select_by_config()
            if await self._last_prune_completed() is None:
                report = await self._report_on(selection)
                if report["threads"] > (approve_up_to or 0):
                    return {"status": "held", "report": report}
            result = await self._prune_selection(selection, self._archive_file())
            await await_result_task(asyncio.create_task(self._record_prune_completed()))
            return {"status": "completed", **result}

    def _archive_file(self) -> str | None:
        """This month's archive file, or None when archiving is off."""
        if not self._prune_config.archive_enabled:
            return None
        from datetime import datetime
        from pathlib import Path

        return str(Path(self._archive_dir) / f"ward_room_archive_{datetime.now():%Y-%m}.jsonl")

    async def _last_prune_completed(self) -> float | None:
        """When the last pass completed, or None when none has on this ship."""
        async with self._db.execute("SELECT last_completed_at FROM prune_state WHERE singleton = 1") as cursor:
            row = await cursor.fetchone()
        return float(row[0]) if row else None

    async def _record_prune_completed(self) -> None:
        await self._db.execute(
            "INSERT INTO prune_state (singleton, last_completed_at) VALUES (1, ?) "
            "ON CONFLICT(singleton) DO UPDATE SET last_completed_at = excluded.last_completed_at",
            (time.time(),),
        )
        await self._db.commit()

    async def _seconds_until_prune(self) -> float:
        """Seconds until the next pass is due, 0 when it is due now.

        The interval is calendar time: it says how often to look, not how old a thread is. A stored time in the
        future (the wall clock moved back) counts as due.
        """
        last = await self._last_prune_completed()
        if last is None:
            return 0.0
        elapsed = time.time() - last
        if elapsed < 0:
            return 0.0
        return max(0.0, float(self._prune_config.prune_interval_seconds) - elapsed)

    async def start_prune_loop(self, config: Any, archive_dir: Any) -> None:
        """Start background pruning task (AD-416)."""
        self._prune_config = config
        self._archive_dir = archive_dir
        self._prune_task = asyncio.create_task(self._prune_loop())

    async def _prune_loop(self) -> None:
        """Run a pass when one is due (BF-1180: the time of the last one is stored, so a restart does not reset it)."""
        wait = PRUNE_START_DELAY_SECONDS
        while True:
            await asyncio.sleep(wait)
            wait = float(self._prune_config.prune_interval_seconds)
            try:
                due_in = await self._seconds_until_prune()
                if due_in > 0:
                    wait = due_in
                    continue
                self._log_prune(await self.run_prune())
            except Exception:
                logger.warning(
                    "BF-1180: the Ward Room prune failed; it stays due and is tried again after the next start "
                    "or in %.0f s",
                    wait, exc_info=True,
                )

    @staticmethod
    def _log_prune(result: dict[str, Any]) -> None:
        if result["status"] == "held":
            logger.warning(
                "BF-1180: the first Ward Room prune is held for the Captain; it would move %d threads. Report: %s. "
                "To approve it: POST /api/ward-room/prune with {\"approve_up_to\": %d}",
                result["report"]["threads"], json.dumps(result["report"]), result["report"]["threads"],
            )
        elif result["status"] == "unavailable":
            logger.warning("BF-1180: the Ward Room was not pruned: the vessel clock has no loaded ledger")
        elif result["threads_pruned"] > 0:
            logger.info(
                "Ward Room pruned: %d threads, %d posts archived to %s",
                result["threads_pruned"], result["posts_pruned"], result["archived_to"],
            )
```

S-7d (`:1246-1249`). SEARCH:
```python
        with open(archive_path, "a", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record) + "\n")
```
REPLACE:
```python
        lines = _archive_lines(records)
        with open(archive_path, "a+b") as f:
            if f.seek(0, os.SEEK_END) > 0:
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":  # BF-1180: a torn last line must not swallow the next record
                    f.write(b"\n")
            f.writelines(lines)
            f.flush()
            os.fsync(f.fileno())  # BF-1180: on disk before the rows are deleted
```

### S-8: `src/probos/ward_room/lookup.py` (5 blocks)

S-8a (`:59`). SEARCH:
```python
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
```
REPLACE:
```python
MAX_ARCHIVE_BYTES = 256 * 1024 * 1024  # BF-1180 (#2337): 64 MiB, until the archive reached 62 MB before its backlog
```

S-8b (`:127`). SEARCH:
```python
    """One post as the lookup shows it. Archived posts carry no deletion flag."""
```
REPLACE:
```python
    """One post as the lookup shows it. A post archived before BF-1180 carries no deletion flag."""
```

S-8c (`:435`). SEARCH:
```python
def _archived_post(raw: dict) -> LookupPost:
```
REPLACE:
```python
def one_copy_each(candidates: list[LookupCandidate]) -> list[LookupCandidate]:
    """BF-1180 (#2337): one archived copy per thread or post, the one with the most posts, then the newest.

    An archived thread that the delete left in place is archived again, whole, by a later pass that takes it. The code
    before BF-1180 deleted posts and thread apart, so a later copy it left can list fewer posts.
    """
    best: dict[tuple[str, str], LookupCandidate] = {}
    for candidate in candidates:
        key = (candidate.thread_id, candidate.matched_post_id)
        held = best.get(key)
        if held is None or (candidate.post_count, candidate.pruned_at or 0.0) > (held.post_count, held.pruned_at or 0.0):
            best[key] = candidate
    return list(best.values())


def _archived_post(raw: dict) -> LookupPost:
```

S-8d (`:441`). SEARCH:
```python
        created_at=_number(raw.get("created_at")),
    )
```
REPLACE:
```python
        created_at=_number(raw.get("created_at")),
        deleted=bool(raw.get("deleted")),
        delete_reason=_text(raw.get("delete_reason")),
    )
```

S-8e (`:788`). SEARCH:
```python
            visible = await self._visible(requester, archived)
```
REPLACE:
```python
            visible = await self._visible(requester, one_copy_each(archived))
```

### S-9: `src/probos/ward_room/models.py` (1 block, `:172`)

SEARCH:
```sql
CREATE TABLE IF NOT EXISTS mod_actions (
```
REPLACE:
```sql
-- BF-1180 (#2337): when the last retention pass completed. No row: none has, and the first waits for the Captain.
CREATE TABLE IF NOT EXISTS prune_state (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    last_completed_at REAL NOT NULL
);

-- BF-1180: one statement deletes a thread with its posts and their votes. All writers share one connection and its
-- commits, so three statements could be committed apart and leave half a thread.
CREATE TRIGGER IF NOT EXISTS threads_delete_takes_posts_and_votes BEFORE DELETE ON threads
BEGIN
    DELETE FROM endorsements
        WHERE target_id = OLD.id OR target_id IN (SELECT id FROM posts WHERE thread_id = OLD.id);
    DELETE FROM posts WHERE thread_id = OLD.id;
END;

CREATE TABLE IF NOT EXISTS mod_actions (
```

### S-10: `src/probos/api_models.py` (1 block, `:240`)

SEARCH:
```python
class EndorseRequest(BaseModel):
```
REPLACE:
```python
class WardRoomPruneRequest(BaseModel):
    """BF-1180 (#2337): the Captain's approval of the first Ward Room prune, by number of threads."""
    approve_up_to: int | None = Field(default=None, ge=0)


class EndorseRequest(BaseModel):
```

`Field` is already imported there (`api_models.py:10`).

### S-11: `src/probos/routers/wardroom_admin.py` (whole-file replacement, counted as 1 block)

```python
"""ProbOS API — Ward Room admin routes (AD-416)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from probos.api_models import WardRoomPruneRequest
from probos.routers.deps import get_runtime

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ward-room", tags=["wardroom-admin"])


@router.get("/stats")
async def ward_room_stats(runtime: Any = Depends(get_runtime)):
    if not runtime.ward_room:
        return JSONResponse({"error": "Ward Room not enabled"}, status_code=503)
    stats = await runtime.ward_room.get_stats()
    config = runtime.config.ward_room
    pruneable = await runtime.ward_room.count_pruneable(
        config.retention_days, config.retention_days_endorsed, config.retention_days_captain,
    )
    stats["pruneable_threads"] = pruneable
    stats["retention_days"] = config.retention_days
    stats["retention_days_endorsed"] = config.retention_days_endorsed
    return stats


@router.get("/prune-report", response_model=None)
async def ward_room_prune_report(runtime: Any = Depends(get_runtime)) -> dict[str, Any] | JSONResponse:
    """BF-1180 (#2337): what the next retention pass would move. Reads only."""
    if not runtime.ward_room:
        return JSONResponse({"error": "Ward Room not enabled"}, status_code=503)
    return await runtime.ward_room.prune_report()


@router.post("/prune", response_model=None)
async def ward_room_prune(
    req: WardRoomPruneRequest | None = None, runtime: Any = Depends(get_runtime),
) -> dict[str, Any] | JSONResponse:
    """Run a retention pass now. BF-1180: the ship's first pass needs ``approve_up_to``, else 409 with its report."""
    if not runtime.ward_room:
        return JSONResponse({"error": "Ward Room not enabled"}, status_code=503)
    result = await runtime.ward_room.run_prune(approve_up_to=req.approve_up_to if req else None)
    result.pop("pruned_thread_ids", None)
    if result["status"] != "completed":
        return JSONResponse(result, status_code=409)
    return result
```

### S-12: comments that state the unit (4 blocks)

S-12a `src/probos/config_models/core.py:148`. SEARCH:
```python
    retention_days: int = 7          # Delete events older than N days (0 = keep forever)
```
REPLACE:
```python
    retention_days: int = 7          # Delete events older than N days the ship ran (BF-1180; 0 = keep forever)
```

S-12b `src/probos/config_models/emergence.py:381`. SEARCH:
```python
    retention_days: int = 14         # Keep journal entries for N days (0 = keep forever)
```
REPLACE:
```python
    retention_days: int = 14         # Keep journal entries for N days the ship ran (BF-1180; 0 = keep forever)
```

S-12c `src/probos/config_models/crew.py:319`. SEARCH:
```python
    retention_days: int = 7                    # Regular posts older than this are pruned
```
REPLACE:
```python
    retention_days: int = 7                    # Regular posts older than this many days the ship ran are pruned (BF-1180)
```

S-12d `src/probos/ward_room/storage_declarations.py:27`. SEARCH:
```python
            "30 for endorsed, and 0 (never) for Captain posts, applied by "
            "ThreadManager.start_prune_loop."
```
REPLACE:
```python
            "30 for endorsed, and 0 (never) for Captain posts, in days the ship "
            "ran, applied by ThreadManager.start_prune_loop when a pass is due; "
            "a ship's first pass that would move threads waits for the Captain "
            "(BF-1180)."
```

### D-1: `docs/development/stasis-census.md` (1 block, `:90`)

SEARCH:
```markdown
| `src/probos/skill_decay.py` | `idle_report`, the idle days that would lower a skill level; a shadow report, no level is written | AD-1379 S2 |
```
REPLACE:
```markdown
| `src/probos/skill_decay.py` | `idle_report`, the idle days that would lower a skill level; a shadow report, no level is written | AD-1379 S2 |
| `src/probos/substrate/event_log.py` | `prune`, the age limit of events (`retention_cutoff`) | BF-1180 |
| `src/probos/cognitive/journal.py` | `prune`, the age limit of all seven tables it prunes | BF-1180 |
| `src/probos/ward_room/threads.py` | `_select_pruneable`, the age limit of threads; the interval between passes stays calendar time | BF-1180 |
```

The tripwire's three patterns match none of the new lines, so its first table does not change.

### D-2: `docs/development/store-baseline.yaml` (1 block, `:188`)

SEARCH:
```yaml
  - mod_actions
  - posts
```
REPLACE:
```yaml
  - mod_actions
  - posts
  - prune_state
```

This is the reviewed row of `probos.ward_room.models` for the table that S-9 adds, as `scripts/check_store_registry.py --update-baseline` would write it; `--check` must pass on it.

### T-1: new file `tests/test_bf1180_retention_counts_the_time_the_ship_ran.py`

```python
"""BF-1180 (#2337): retention ages rows in time the ship ran, and the first Ward Room prune waits for the Captain.

Real ``EventLog``, ``CognitiveJournal`` and ``WardRoomService`` files under ``tmp_path`` and a real ``VesselClock``.
The two runtime loops run as written, on a namespace that holds what they read. The Ward Room's loop runs on
``_ShipTime``: its waits take no real time, and a session ends at the first wait it is too short for. No BF-1180
name is imported, so every case also runs on the tree before it.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import threading
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.llm_client import MockLLMClient
from probos.config import CognitiveJournalConfig, EventLogConfig, WardRoomConfig
from probos.routers import wardroom_admin
from probos.routers.deps import get_runtime
from probos.runtime import ProbOSRuntime
from probos.substrate import event_log as event_log_module
from probos.substrate.event_log import EventLog
from probos.substrate.vessel_clock import VesselClock
from probos.ward_room import threads as threads_module
from probos.ward_room.lookup import LOOKUP_FOUND, SOURCE_LIVE, render_lookup
from probos.ward_room.service import WardRoomService
from tests.fixtures.runtime_lifecycle import lifecycle_config

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0
FORGE, LAFORGE = "forge-1", "laforge-1"
GUARD = 10.0  # seconds after which a handshake that never comes fails its test; no test waits for it to pass

_OPEN: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_what_was_started() -> AsyncIterator[None]:
    yield
    while _OPEN:
        opened = _OPEN.pop()
        if isinstance(opened, WardRoomService):
            await opened.stop_prune_loop()  # its stop() closes the database and leaves the loop running
        await opened.stop()


class _Wall:
    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _event_time(monkeypatch: pytest.MonkeyPatch, wall: _Wall) -> None:
    """``log()`` stamps rows, and ``prune()`` takes its cutoff, from ``wall``."""

    class _Now(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> datetime:
            return datetime.fromtimestamp(wall.t, tz)

    monkeypatch.setattr(event_log_module, "datetime", _Now)


async def _clock(wall: Callable[[], float], *, stopped: float) -> VesselClock:
    """A clock whose boot, now, recorded one stasis from ``stopped``."""
    clock = VesselClock(wall_fn=wall)
    _OPEN.append(clock)
    assert await clock.start(previous_shutdown_wall=stopped) is not None, "premise: the stasis is recorded"
    return clock


async def _one_prune(loop_fn: Callable[[Any], Awaitable[None]], runtime: Any, store: Any) -> None:
    """Run a runtime prune loop until it has pruned ``store`` once."""
    done, real = asyncio.Event(), store.prune

    async def counted(**kwargs: Any) -> int:
        try:
            return await real(**kwargs)
        finally:
            done.set()

    store.prune = counted
    task = asyncio.create_task(loop_fn(runtime))
    try:
        await asyncio.wait_for(done.wait(), GUARD)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        store.prune = real


async def _event_log(tmp_path: Path) -> EventLog:
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    _OPEN.append(log)
    return log


async def _log_events(log: EventLog, count: int) -> None:
    for i in range(count):
        await log.log(category="c", event=f"e{i}")


def _ship(**stores: Any) -> Any:
    config = SimpleNamespace(
        event_log=EventLogConfig(prune_interval_seconds=0.01, max_rows=stores.pop("max_rows", 100_000)),
        cognitive_journal=CognitiveJournalConfig(prune_interval_seconds=0.01),
    )
    return SimpleNamespace(config=config, **stores)


# ---------------------------------------------------------------- EventLog and journal


async def test_after_ten_days_off_the_last_sessions_events_are_there_an_hour_after_the_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0 - 10 * DAY - 2 * HOUR)
    _event_time(monkeypatch, wall)
    log = await _event_log(tmp_path)
    await _log_events(log, 3)
    stopped, wall.t = B0 - 10 * DAY - HOUR, B0 - HOUR
    clock = await _clock(wall, stopped=stopped)
    wall.t = B0
    await _one_prune(ProbOSRuntime._event_log_prune_loop, _ship(event_log=log, vessel_clock=clock), log)
    assert await log.count() == 3
    assert tuple(await log.verify_chain()) == (True, None)


async def test_events_older_than_seven_days_the_ship_ran_go_and_the_chain_verifies_as_truncated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    stopped = B0 - 10 * DAY
    wall = _Wall(stopped - 8 * DAY)
    _event_time(monkeypatch, wall)
    log = await _event_log(tmp_path)
    await _log_events(log, 2)
    wall.t = stopped - HOUR
    await _log_events(log, 3)
    wall.t = B0
    clock = await _clock(wall, stopped=stopped)
    await _one_prune(ProbOSRuntime._event_log_prune_loop, _ship(event_log=log, vessel_clock=clock), log)
    verdict = await log.verify_chain()
    assert (await log.count(), tuple(verdict), verdict.state) == (3, (True, None), "truncated")


async def test_without_a_loaded_ledger_no_event_goes_by_age_and_the_row_cap_still_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0 - 10 * DAY)
    _event_time(monkeypatch, wall)
    log = await _event_log(tmp_path)
    await _log_events(log, 3)
    wall.t = B0
    never_started = VesselClock(wall_fn=wall)
    ship = _ship(event_log=log, vessel_clock=never_started, max_rows=2)
    await _one_prune(ProbOSRuntime._event_log_prune_loop, ship, log)
    assert await log.count() == 2


async def test_the_journal_and_its_two_other_tables_age_in_time_the_ship_ran(tmp_path: Path) -> None:
    journal = CognitiveJournal(db_path=str(tmp_path / "journal.db"))
    await journal.start()
    _OPEN.append(journal)
    now = time.time()
    stopped = now - 20 * DAY
    for name, at in (("old", stopped - 15 * DAY), ("kept", stopped - HOUR)):
        await journal._db.execute("INSERT INTO journal (id, timestamp, agent_id) VALUES (?, ?, 'a')", (name, at))
        await journal._db.execute(
            "INSERT INTO chain_traces (chain_id, step_index, step_name, sub_task_type, started_at) "
            "VALUES (?, 0, 's', 't', ?)", (name, at),
        )
        await journal._db.execute(
            "INSERT INTO cycle_posts (post_id, kind, created_at) VALUES (?, 'post', ?)", (name, at),
        )
    await journal._db.commit()
    clock = await _clock(time.time, stopped=stopped)
    ship = _ship(cognitive_journal=journal, vessel_clock=clock)
    await _one_prune(ProbOSRuntime._journal_prune_loop, ship, journal)
    left = {}
    for table, key in (("journal", "id"), ("chain_traces", "chain_id"), ("cycle_posts", "post_id")):
        async with journal._db.execute(f"SELECT {key} FROM {table}") as cursor:
            left[table] = [row[0] async for row in cursor]
    assert left == {"journal": ["kept"], "chain_traces": ["kept"], "cycle_posts": ["kept"]}


# ---------------------------------------------------------------- the Ward Room


async def _ward_room(tmp_path: Path, **kwargs: Any) -> Any:
    service = WardRoomService(db_path=str(tmp_path / "wr.db"), **kwargs)
    await service.start()
    _OPEN.append(service)
    channel = await service.get_channel_by_department("engineering")
    await service.subscribe(FORGE, channel.id)
    return service


async def _close(service: Any) -> None:
    _OPEN.remove(service)
    await service.stop()


async def _thread(wr: Any, title: str, *, days_old: float, replies: int = 0) -> str:
    channel = await wr.get_channel_by_department("engineering")
    thread = await wr.create_thread(channel.id, FORGE, title, f"{title} body", author_callsign="Forge")
    for i in range(replies):
        await wr.create_post(thread.id, LAFORGE, f"{title} reply {i}", author_callsign="LaForge")
    at = time.time() - days_old * DAY
    await wr._db.execute("UPDATE threads SET created_at = ?, last_activity = ? WHERE id = ?", (at, at, thread.id))
    await wr._db.commit()
    return thread.id


async def _last_pass(wr: Any) -> float | None:
    """The stored time of the last completed pass; None where the table does not exist."""
    try:
        async with wr._db.execute("SELECT last_completed_at FROM prune_state") as cursor:
            row = await cursor.fetchone()
    except sqlite3.OperationalError:
        return None
    return row[0] if row else None


class _ShipTime:
    """The clock and the waits of the Ward Room's prune loop. It stands in for the ``time`` and ``asyncio`` of
    ``threads.py``; all but the clock and ``sleep`` is the real ``asyncio``."""

    def __init__(self) -> None:
        self.at = float(int(time.time()))  # whole seconds, so that sums of waits are exact
        self.left = 0.0  # seconds until the session under way ends
        self.ended = asyncio.Event()

    def time(self) -> float:
        return self.at

    async def sleep(self, seconds: float) -> None:
        if seconds <= self.left:
            self.left -= seconds
            self.at += seconds
            return
        self.at += self.left
        self.left = 0.0
        self.ended.set()
        await asyncio.Event().wait()  # the session is over: the loop waits until it is cancelled

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)


@pytest.fixture
def ship_time(monkeypatch: pytest.MonkeyPatch) -> _ShipTime:
    ship = _ShipTime()
    monkeypatch.setattr(threads_module, "time", ship)
    monkeypatch.setattr(threads_module, "asyncio", ship)
    return ship


async def _session(wr: Any, archive: Path, ship: _ShipTime, *, hours: float) -> None:
    """The prune loop of a ship that runs for ``hours``: all it does in that time is done when this returns."""
    ship.left = hours * HOUR
    ship.ended.clear()
    await wr.start_prune_loop(WardRoomConfig(enabled=True), archive)
    try:
        await asyncio.wait_for(ship.ended.wait(), GUARD)
    finally:
        await wr.stop_prune_loop()


async def _attach(wr: Any, archive: Path) -> None:
    await wr.start_prune_loop(WardRoomConfig(enabled=True), archive)
    await wr.stop_prune_loop()


def _elsewhere(tmp_path: Path, sql: str, *values: Any) -> int:
    """One statement on a connection of its own, committed: what the file holds, and what changes it from any thread."""
    other = sqlite3.connect(tmp_path / "wr.db", timeout=5)
    try:
        row = other.execute(sql, values).fetchone()
        other.commit()
        return row[0] if row else 0
    finally:
        other.close()


async def _turns() -> None:
    """Twenty turns of the event loop: a cancelled task that waits for nothing else has ended by then."""
    for _ in range(20):
        await asyncio.sleep(0)


async def _drain(work: asyncio.Task[Any], gate: asyncio.Event | threading.Event) -> None:
    """Open the gate that holds ``work`` and see it end, also when the test failed before it cancelled it."""
    gate.set()
    await asyncio.wait({work}, timeout=GUARD)
    work.cancel()  # nothing to a task that has ended
    await asyncio.gather(work, return_exceptions=True)


async def test_pruning_runs_when_it_is_due_across_several_short_sessions(tmp_path: Path, ship_time: _ShipTime) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _session(wr, archive, ship_time, hours=8)  # a new ship: its first pass finds nothing and is not held
    old = await _thread(wr, "Old", days_old=10)
    seen = []
    for _ in range(3):  # they end 16, 24 and 32 hours after the first start
        await _close(wr)
        wr = await _ward_room(tmp_path)
        await _session(wr, archive, ship_time, hours=8)
        seen.append(await wr.get_thread(old) is None)
    assert seen == [False, False, True]
    assert len(list(archive.glob("ward_room_archive_*.jsonl"))) == 1


async def test_a_pass_that_fails_is_not_recorded_and_runs_at_the_next_start(
    tmp_path: Path, ship_time: _ShipTime,
) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _session(wr, archive, ship_time, hours=1)
    old = await _thread(wr, "Old", days_old=10)
    before = await _last_pass(wr)
    ship_time.at += 30 * HOUR
    reached: list[int] = []

    def broken(_path: str, records: list[dict]) -> None:
        reached.append(len(records))
        raise OSError("the disk is full")

    wr._threads._write_archive_sync = broken
    await _session(wr, archive, ship_time, hours=1)
    assert reached == [1], "the pass came to the failing writer, once"
    assert (await wr.get_thread(old) is not None, await _last_pass(wr)) == (True, before)
    await _close(wr)
    wr = await _ward_room(tmp_path)
    await _session(wr, archive, ship_time, hours=1)
    assert (await wr.get_thread(old) is None, await _last_pass(wr) != before) == (True, True)


async def test_a_ship_with_a_backlog_holds_its_first_pass_and_logs_the_report(
    tmp_path: Path, ship_time: _ShipTime, caplog: pytest.LogCaptureFixture,
) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    old = [await _thread(wr, f"Old {i}", days_old=40) for i in range(2)]
    with caplog.at_level(logging.WARNING, logger="probos.ward_room.threads"):
        await _session(wr, archive, ship_time, hours=1)
    assert any("held for the Captain; it would move 2 threads" in r.getMessage() for r in caplog.records)
    assert [await wr.get_thread(t) is not None for t in old] == [True, True]
    assert (archive.exists(), await _last_pass(wr)) == (False, None)


async def test_the_captain_approves_the_first_pass_by_number_and_later_passes_need_no_approval(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    config = WardRoomConfig(enabled=True)
    await _attach(wr, tmp_path / "ward_room_archive")
    old = [await _thread(wr, f"Old {i}", days_old=40) for i in range(2)]
    app = FastAPI()
    app.include_router(wardroom_admin.router)
    ship = SimpleNamespace(ward_room=wr, config=SimpleNamespace(ward_room=config), _data_dir=tmp_path)
    app.dependency_overrides[get_runtime] = lambda: ship
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ship") as client:
        for body in (None, {"approve_up_to": 1}):
            answer = await client.post("/api/ward-room/prune", json=body)
            assert (answer.status_code, answer.json().get("status")) == (409, "held"), body
            assert answer.json()["report"]["threads"] == 2
        assert [await wr.get_thread(t) is not None for t in old] == [True, True]
        report = (await client.get("/api/ward-room/prune-report")).json()
        assert (report["held"], report["threads"]) == (True, 2)
        approved = await client.post("/api/ward-room/prune", json={"approve_up_to": report["threads"]})
        assert (approved.status_code, approved.json()["threads_pruned"]) == (200, 2)
        await _thread(wr, "Later", days_old=40)
        later = await client.post("/api/ward-room/prune")
        assert (later.status_code, later.json()["threads_pruned"]) == (200, 1)


async def test_the_report_says_what_the_pass_then_writes_and_changes_nothing(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    archive.mkdir()
    earlier = archive / "ward_room_archive_2026-07.jsonl"
    earlier.write_bytes(b"{}\n")
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    await _thread(wr, "First", days_old=50, replies=2)
    second = await _thread(wr, "Second", days_old=40, replies=1)
    await wr.endorse(second, "thread", LAFORGE, "down")
    changes = wr._db.total_changes
    report = await wr.prune_report()
    assert wr._db.total_changes == changes
    assert (report["threads"], report["posts"], report["endorsements"]) == (2, 3, 1)
    assert (report["archive_files"], report["archive_bytes"]) == (1, 3)
    assert report["threads_by_channel_type"] == {"department": 2}
    result = await wr.run_prune(approve_up_to=2)
    assert (result["threads_pruned"], result["posts_pruned"], result["endorsements_pruned"]) == (2, 3, 1)
    written = sum(p.stat().st_size for p in archive.glob("*.jsonl")) - 3
    assert abs(written - report["archive_bytes_added"]) <= 2 * 10  # pruned_at's digits may differ in each record


@pytest.mark.parametrize("reported", [0, 1])
async def test_a_thread_that_ages_after_the_report_waits_for_the_next_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ship_time: _ShipTime, reported: int,
) -> None:
    wr = await _ward_room(tmp_path)
    await _attach(wr, tmp_path / "ward_room_archive")
    old = [await _thread(wr, "Old", days_old=40) for _ in range(reported)]
    later = await _thread(wr, "Later", days_old=6.5)
    size = threads_module._archive_size

    def a_day_later(archive_dir: Any) -> tuple[int, int]:
        ship_time.at += DAY  # the report has read its threads by now, and "Later" passes its limit
        return size(archive_dir)

    monkeypatch.setattr(threads_module, "_archive_size", a_day_later)
    result = await wr.run_prune(approve_up_to=reported or None)
    assert (result["status"], result["threads_pruned"]) == ("completed", reported)
    assert [await wr.get_thread(t) for t in old] == [None] * reported
    assert await wr.get_thread(later) is not None
    assert (await wr.run_prune())["threads_pruned"] == 1


@pytest.mark.parametrize("change", ["voted", "pinned"])
async def test_a_thread_that_the_rules_keep_by_then_stays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str,
) -> None:
    """Voted up after the report (kept for 30 days then), or pinned while the archive is written."""
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Wanted", days_old=10)
    size, write = threads_module._archive_size, wr._threads._write_archive_sync

    def voted(archive_dir: Any) -> tuple[int, int]:
        _elsewhere(tmp_path, "UPDATE threads SET net_score = 1 WHERE id = ?", thread)
        return size(archive_dir)

    def pinned(path: str, records: list[dict]) -> None:
        write(path, records)
        _elsewhere(tmp_path, "UPDATE threads SET pinned = 1 WHERE id = ?", thread)

    if change == "voted":
        monkeypatch.setattr(threads_module, "_archive_size", voted)
    else:
        wr._threads._write_archive_sync = pinned
    result = await wr.run_prune(approve_up_to=1)
    assert (result["threads_pruned"], await wr.get_thread(thread) is not None) == (0, True)


async def test_a_cancelled_pass_ends_the_batch_at_work_before_it_ends(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    await _attach(wr, tmp_path / "ward_room_archive")
    thread = await _thread(wr, "Old", days_old=40)
    loop, entered, release = asyncio.get_running_loop(), asyncio.Event(), threading.Event()
    write = wr._threads._write_archive_sync

    def slow(path: str, records: list[dict]) -> None:
        loop.call_soon_threadsafe(entered.set)
        release.wait(GUARD)
        write(path, records)

    wr._threads._write_archive_sync = slow
    work = asyncio.create_task(wr.run_prune(approve_up_to=1))
    try:
        await asyncio.wait_for(entered.wait(), GUARD)
        work.cancel()
        await _turns()
        assert not work.done(), "the pass ended, and freed its lock, while its archive write went on"
    finally:
        await _drain(work, release)
    assert work.cancelled()
    assert (await wr.get_thread(thread), await _last_pass(wr)) == (None, None)
    assert (await wr.run_prune())["status"] == "completed"


@pytest.mark.parametrize("commit", [1, 2], ids=["delete", "completion"])
async def test_a_cancel_between_a_write_and_its_commit_leaves_nothing_uncommitted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, commit: int,
) -> None:
    """The first commit of a pass is its batch's, the second its stored time. Both are read from the file."""
    wr = await _ward_room(tmp_path)
    await _attach(wr, tmp_path / "ward_room_archive")
    await _thread(wr, "Old", days_old=40)
    entered, release, commits = asyncio.Event(), asyncio.Event(), []
    real = wr._db.commit

    async def held() -> None:
        commits.append(len(commits) + 1)
        if commits[-1] == commit:
            entered.set()
            await release.wait()
        await real()

    monkeypatch.setattr(wr._db, "commit", held)
    work = asyncio.create_task(wr.run_prune(approve_up_to=1))
    try:
        await asyncio.wait_for(entered.wait(), GUARD)
        work.cancel()
        await _turns()
    finally:
        await _drain(work, release)
    assert work.cancelled()
    assert _elsewhere(tmp_path, "SELECT COUNT(*) FROM threads") == 0
    assert _elsewhere(tmp_path, "SELECT COUNT(*) FROM prune_state") == commit - 1


async def test_a_thread_does_not_age_while_the_ship_is_off(tmp_path: Path) -> None:
    clock = await _clock(time.time, stopped=time.time() - 10 * DAY)
    wr = await _ward_room(tmp_path, vessel_clock=clock)
    await _thread(wr, "Last session", days_old=11)  # one day the ship ran
    await _thread(wr, "Old", days_old=18)  # eight
    assert await wr.count_pruneable(retention_days=7) == 1


async def test_without_a_loaded_ledger_no_thread_moves(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path, vessel_clock=VesselClock())
    await _attach(wr, tmp_path / "ward_room_archive")
    old = await _thread(wr, "Old", days_old=40)
    assert await wr.run_prune(approve_up_to=10) == {"status": "unavailable"}
    assert (await wr.get_thread(old) is not None, await _last_pass(wr)) == (True, None)


async def test_a_backlog_above_sqlites_variable_limit_is_archived_once_and_deleted(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    threads = [await _thread(wr, f"Long {i}", days_old=40) for i in range(3)]
    await wr._db.executemany(
        "INSERT INTO posts (id, thread_id, author_id, body, created_at) VALUES (?, ?, 'a', 'b', 1.0)",
        [(str(uuid.uuid4()), thread, ) for thread in threads for _ in range(250)],
    )
    await wr._db.commit()
    await wr._db._execute(wr._db._conn.setlimit, sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 600)
    path = tmp_path / "ward_room_archive_2026-12.jsonl"
    result = await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    assert (result["threads_pruned"], result["posts_pruned"]) == (3, 750)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert sorted(r["thread_id"] for r in records) == sorted(threads)
    assert [len(r["posts"]) for r in records] == [250, 250, 250]


async def test_a_thread_archived_twice_after_a_failed_delete_is_found_once_with_its_posts(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Twice", days_old=40, replies=2)
    path = archive / "ward_room_archive_2026-12.jsonl"
    await wr._db.execute(
        "CREATE TEMP TRIGGER no_room BEFORE DELETE ON threads BEGIN SELECT RAISE(ABORT, 'the disk is full'); END"
    )
    with pytest.raises(sqlite3.DatabaseError, match="the disk is full"):
        await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    live = await wr.lookup_record(FORGE, thread)
    assert (live.matches[0].candidate.source, live.matches[0].candidate.post_count) == (SOURCE_LIVE, 2)
    assert not wr._db.in_transaction, "a pass that fails leaves no open transaction to the next writer"
    await wr._db.execute("DROP TRIGGER no_room")
    await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    copies = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [len(copy["posts"]) for copy in copies] == [2, 2], "premise: two copies"
    left_before_bf1180 = {**copies[1], "posts": [], "pruned_at": copies[1]["pruned_at"] + 1}
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(left_before_bf1180) + "\n")
    result = await wr.lookup_record(FORGE, thread)
    assert result.outcome == LOOKUP_FOUND
    assert result.matches[0].candidate.post_count == 2


async def test_the_archive_keeps_the_votes_the_reply_order_and_the_deletion(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Whole", days_old=40)
    first = await wr.create_post(thread, LAFORGE, "a remark that was removed", author_callsign="LaForge")
    answer = await wr.create_post(thread, FORGE, "an answer", parent_id=first.id, author_callsign="Forge")
    await wr.edit_post(answer.id, FORGE, "an edited answer")
    await wr.endorse(answer.id, "post", LAFORGE, "up")
    await wr._db.execute(
        "UPDATE posts SET deleted = 1, delete_reason = 'off topic', deleted_by = 'captain' WHERE id = ?", (first.id,),
    )
    await wr._db.execute("UPDATE threads SET last_activity = ? WHERE id = ?", (time.time() - 40 * DAY, thread))
    await wr._db.commit()
    path = archive / "ward_room_archive_2026-12.jsonl"
    await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    record = json.loads(path.read_text(encoding="utf-8"))
    posts = {post["id"]: post for post in record["posts"]}
    assert (posts[answer.id]["parent_id"], posts[answer.id]["edited_at"] is not None) == (first.id, True)
    assert (posts[first.id]["deleted"], posts[first.id]["deleted_by"]) == (1, "captain")
    votes = [(e["target_id"], e["voter_id"], e["direction"]) for e in record["endorsements"]]
    assert votes == [(answer.id, LAFORGE, "up")]
    shown = render_lookup(await wr.lookup_record(FORGE, thread))
    assert "[deleted: off topic]" in shown and "a remark that was removed" not in shown
    not_in_the_record = {}
    for table, held in (("threads", record), ("posts", posts[answer.id]), ("endorsements", record["endorsements"][0])):
        async with wr._db.execute(f"PRAGMA table_info({table})") as cursor:
            not_in_the_record[table] = {row[1] async for row in cursor} - set(held)
        assert _elsewhere(tmp_path, f"SELECT COUNT(*) FROM {table}") == 0, table
    # Held under another name (thread_id, endorsement_id), and the thread a post is listed under.
    assert not_in_the_record == {"threads": {"id"}, "posts": {"thread_id"}, "endorsements": {"id"}}


_VOTE = (
    "INSERT INTO endorsements (id, target_id, target_type, voter_id, direction, created_at) "
    "SELECT ?, id, 'post', ?, ?, created_at + ? FROM posts WHERE thread_id = ?"
)
_LATE = {  # what happens to the thread -> its one statement, and then its replies and votes
    "reply": (
        "INSERT INTO posts (id, thread_id, author_id, body, created_at) VALUES ('late', ?, 'a', 'late', 4e9)",
        ["Waking reply 0", "late"], ["down", "up"],
    ),
    "edit": (
        "UPDATE posts SET body = 'edited', edited_at = created_at + 9 WHERE thread_id = ?", ["edited"], ["down", "up"],
    ),
    "unvote": (
        "DELETE FROM endorsements WHERE voter_id = 'v1' AND target_id IN (SELECT id FROM posts WHERE thread_id = ?)",
        ["Waking reply 0"], ["up"],
    ),
    "flip": (
        "UPDATE endorsements SET direction = 'up', created_at = created_at + 9 "
        "WHERE voter_id = 'v1' AND target_id IN (SELECT id FROM posts WHERE thread_id = ?)",
        ["Waking reply 0"], ["up", "up"],
    ),
}


@pytest.mark.parametrize("change", list(_LATE))
async def test_a_thread_that_changes_while_it_is_archived_stays_whole_until_a_later_pass(
    tmp_path: Path, ship_time: _ShipTime, change: str,
) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Waking", days_old=40, replies=1)
    _elsewhere(tmp_path, _VOTE, "e1", "v1", "down", 1.0, thread)
    _elsewhere(tmp_path, _VOTE, "e2", "v2", "up", 2.0, thread)
    path = archive / "ward_room_archive_2026-12.jsonl"
    statement, replies, votes = _LATE[change]
    write = wr._threads._write_archive_sync

    def write_then_change(archive_path: str, records: list[dict]) -> None:
        write(archive_path, records)
        _elsewhere(tmp_path, statement, thread)

    async def looked_up() -> list[str]:
        return [post.body for post in (await wr.lookup_record(FORGE, thread)).matches[0].candidate.posts]

    wr._threads._write_archive_sync = write_then_change
    first = await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    assert (first["threads_pruned"], await looked_up()) == (0, replies)
    wr._threads._write_archive_sync = write
    ship_time.at += HOUR
    second = await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    assert (second["threads_pruned"], await wr.get_thread(thread), await looked_up()) == (1, None, replies)
    copies = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(copies) == 2 and sorted(vote["direction"] for vote in copies[1]["endorsements"]) == votes


async def test_a_torn_last_line_does_not_swallow_the_next_record(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    archive.mkdir()
    path = archive / "ward_room_archive_2026-12.jsonl"
    path.write_bytes(b'{"thread_id": "torn')
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "After the tear", days_old=40)
    await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    assert (await wr.lookup_record(FORGE, thread)).outcome == LOOKUP_FOUND


async def test_the_lookup_reaches_a_record_behind_65_mib_of_newer_archive(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    archive.mkdir()
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Long ago", days_old=40)
    await wr.prune_old_threads(retention_days=7, archive_path=str(archive / "ward_room_archive_2026-07.jsonl"))
    other = {"thread_id": "another-thread", "channel_id": "c", "posts": [], "body": "x" * (1024 * 1024)}
    line = (json.dumps(other) + "\n").encode("ascii")  # a whole record, which the scan reads and passes over
    with open(archive / "ward_room_archive_2026-12.jsonl", "wb") as handle:
        for _ in range(65):
            handle.write(line)
    result = await wr.lookup_record(FORGE, thread)
    assert (result.outcome, result.complete) == (LOOKUP_FOUND, True)


async def test_a_started_ship_gives_its_ward_room_the_running_clock(tmp_path: Path) -> None:
    runtime = ProbOSRuntime(
        config=lifecycle_config(tmp_path, zero_grace=True), data_dir=tmp_path / "data", llm_client=MockLLMClient(),
    )
    await runtime.start()
    try:
        assert runtime.vessel_clock is not None and runtime.vessel_clock.ready
        assert runtime.ward_room._threads._vessel_clock is runtime.vessel_clock
    finally:
        await runtime.stop()
```

In the variable-limit case, `_execute` and `_conn` are aiosqlite's own names (`aiosqlite/core.py:135`, `:150` in this environment). No case sleeps or polls: each waits for a named event, `GUARD` only ends a test whose event never comes, and `_turns` gives a cancelled task the turns it needs to end. A test that fails at a handshake still stops its loop and drains its task before the database closes (`_session`, `_drain`, the autouse cleanup).

### T-2: `tests/fixtures/ad1346_store_census.py` (1 block, `:256`)

SEARCH:
```python
    (_THREADS, "ThreadManager.prune_old_threads"): System(SHIP, "the retention prune"),
```
REPLACE:
```python
    (_THREADS, "ThreadManager._prune_batch"): System(SHIP, "the retention prune, one batch of threads (BF-1180)"),
    (_THREADS, "ThreadManager._record_prune_completed"): System(SHIP, "the time of the last retention prune (BF-1180)"),
```

### T-3: `tests/test_ad1346_admission_store_census.py` (2 blocks)

T-3a (`:11`). SEARCH:
```python
20 check rows, 80 system rows under
```
REPLACE:
```python
20 check rows, 81 system rows under
```

T-3b (`:117`). SEARCH:
```python
{"StoreCheck": 20, "System": 80, "Pending": 16}
```
REPLACE:
```python
{"StoreCheck": 20, "System": 81, "Pending": 16}
```

The file-write census does not change: `threads.py` keeps one `open` call that writes.

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1180 (YYYY-MM-DD), #2337 -- retention counts the time the ship ran, and the first Ward Room prune waits for the Captain.**
- **Cause.** The EventLog and the Cognitive Journal measured age in calendar time, so a ship that was off for more than their limit lost its last session about an hour after the next start. The Ward Room prune slept 24 hours before its first pass and began again at every start.
- **Change.** The three stores age rows on the vessel clock; row caps are unchanged. If the clock's ledger did not load, nothing is deleted by age. The time of the last completed Ward Room pass is stored. A ship with a backlog and no completed pass holds the first one, logs a report, and runs it when the Captain approves its number of threads (`POST /api/ward-room/prune`). A pass moves only the threads it counted. It works in batches, archives every column and the votes, and deletes a thread whole or leaves it whole if it changed meanwhile (an edit or a changed vote that leaves the numbers of posts and votes and their newest times the same is missed: #2333); a cancel waits for the batch at work. The journal's cutoff covers all seven of its tables. The archive lookup reads up to 256 MiB and keeps one copy of a repeated record.
- **Calendar limits kept.** Browser recordings, room transcripts and the security audit log.
- **The vessel.** It reports the first pass at its next start on this code and holds it. #2337 stays open until that report is posted there; the Captain's action before that start is on the issue.
- **Shown by.** `tests/test_bf1180_retention_counts_the_time_the_ship_ran.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1180 -- retention ages in time the ship ran, and the first Ward Room prune waits (YYYY-MM-DD, #2337)
- **The rule.** How long the ship keeps its own working record (events, journal, Ward Room threads) is counted in time it ran. A limit that is a promise about real time stays calendar: recordings, transcripts, the audit log.
- **When the clock is unsure, keep.** Without a loaded ledger no row goes by age; the row caps still bound the stores.
- **The hold.** A ship that has threads to prune and has never completed a pass waits for the Captain, who approves a number. A new ship is not held. The stored time of the last pass is the only state.
- **The number is a limit.** A pass chooses its threads once, for the report and for the move. A thread that ages later waits for the next pass.
- **A thread goes whole or stays whole.** One statement deletes a thread with its posts and votes, because every Ward Room writer shares one connection and its commits. A thread that changed while it was archived stays (an edit or a changed vote that leaves the numbers of posts and votes and their newest times the same is missed: #2333). File and database cannot commit together, so a repeated record is accepted and the reader keeps one copy.
- **Rejected.** Calendar age with an exception for the last session; a setting for the approval; an approval card; a second connection for the prune; one lock for all Ward Room writers; a lookup that joins fragments; an archive index.

```

**Ledger, after the blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and the optional probe

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1180_retention_counts_the_time_the_ship_ran.py -n 0 -q -rf` | 28 failed, 0 passed (section 5) |
| R1b | round 1's candidate `a15d3297` with this T-1 file | the same | 12 failed, 16 passed (section 5, last column) |
| R2 | C1 | the same | 28 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | the groups of section 7 | all pass |
| R5, optional | C1 | the probe below, **only with the Captain's approval on #2337** | the table below |

**The probe is not on this change's path.** Reading the ship's own files is the Captain's decision (`.github/agents/orchestrator.agent.md:167`, access to a live production system). Without a yes on #2337 the orchestrator does not run it, and the build, review, gate and merge go ahead: the ship makes the same report at its next start. What the probe adds is a check before that start.

**If the Captain approves it,** all of these hold:

- One read-only copy, made while the vessel is stopped, of `ward_room.db`, `vessel_clock.db` and `events.db` (with their `-wal` and `-shm` files), `session_last.json` and the `ward_room_archive` folder. Files are copied; no live file is opened with SQLite.
- The scratch folder is outside every repository and every synced folder.
- Check that no ProbOS process runs immediately before the run. The script also stops if the vessel's port answers or if a source file changed during the copy.
- Everything after the copy works on the copy, the archive folder included, so no writer holds a live path.
- Only counts, times and sizes are printed or posted: no titles, text or names.
- The copies are deleted even if the run fails, and the deletion is confirmed on #2337. If the script does not print `copies deleted: True`, delete the folder by hand first.

Save the script outside the repository and run it as a file, with `PYTHONPATH` set to C1's `src` and a new scratch folder as its argument.

```python
import asyncio, json, os, shutil, socket, sys, time
from pathlib import Path

from probos.config import WardRoomConfig
from probos.substrate.event_log import EventLog
from probos.substrate.vessel_clock import VesselClock, utc_text
from probos.ward_room.service import WardRoomService

LIVE = Path(os.environ["LOCALAPPDATA"]) / "ProbOS" / "data"
WORK = Path(sys.argv[1])
NAMES = ["session_last.json"] + [
    name + suffix for name in ("ward_room.db", "vessel_clock.db", "events.db") for suffix in ("", "-wal", "-shm")
]


def sources() -> dict[Path, tuple[int, int]]:
    """Each file to copy, with its size and write time."""
    paths = [LIVE / name for name in NAMES] + sorted((LIVE / "ward_room_archive").glob("ward_room_archive_*.jsonl"))
    return {path: (path.stat().st_size, path.stat().st_mtime_ns) for path in paths if path.exists()}


def vessel_answers() -> bool:
    with socket.socket() as probe:
        probe.settimeout(2)
        return probe.connect_ex(("127.0.0.1", 18900)) == 0


def copy_files() -> None:
    if vessel_answers():
        raise SystemExit("stopped: the vessel runs")
    before = sources()
    for path in before:
        target = WORK / path.relative_to(LIVE)
        target.parent.mkdir(exist_ok=True)
        shutil.copy2(path, target)
    if vessel_answers() or sources() != before:
        raise SystemExit("stopped: the vessel started or a source file changed during the copy")


async def main() -> None:
    services = []
    try:
        await measure(services)
    finally:
        for service in reversed(services):
            await service.stop()


async def measure(services: list) -> None:
    record = WORK / "session_last.json"
    shutdown = json.loads(record.read_text())["shutdown_time_utc"] if record.exists() else None
    clock = VesselClock(db_path=str(WORK / "vessel_clock.db"))
    services.append(clock)
    stasis = await clock.start(previous_shutdown_wall=shutdown)
    print("P-1 stasis", stasis and (utc_text(stasis.start_wall), round(stasis.seconds / 86400, 2), stasis.source))
    log = EventLog(db_path=WORK / "events.db")
    services.append(log)
    await log.start()
    async with log._db.execute("SELECT COUNT(*), MIN(timestamp), MAX(timestamp) FROM events") as cursor:
        print("P-2 events", tuple(await cursor.fetchone()))
    in_a_week = time.time() + 7 * 86400
    print("P-2 pruned now", await log.prune(clock=clock), "left", await log.count(), await log.verify_chain())
    print("P-2 cutoff now", utc_text(clock.wall_cutoff(7 * 86400)), "after 7 more days running",
          utc_text(clock.wall_cutoff(7 * 86400, in_a_week)))
    wr = WardRoomService(db_path=str(WORK / "ward_room.db"), vessel_clock=clock)
    services.append(wr)
    await wr.start()
    await wr.start_prune_loop(WardRoomConfig(enabled=True), WORK / "ward_room_archive")
    await wr.stop_prune_loop()  # it never ran: the loop waits five minutes first
    print("P-3", json.dumps(await wr.prune_report(), indent=1))
    calendar = time.time() - 7 * 86400
    async with wr._db.execute("SELECT COUNT(*) FROM threads WHERE pinned = 0 AND last_activity < ?", (calendar,)) as c:
        print("P-3 quiet for 7 calendar days, Captain's and endorsed included", (await c.fetchone())[0])


WORK.mkdir(parents=True)  # it must be new: an existing folder stops here, before anything can be deleted
try:
    copy_files()
    asyncio.run(main())
finally:
    shutil.rmtree(WORK)
    print("copies deleted:", not WORK.exists())
```

The script uses the default `ward_room:` retention values (7, 30, 0, archive on). If the Captain says that the vessel's own configuration differs, pass its values to `WardRoomConfig`.

| Reading | It must show | Otherwise |
|---|---|---|
| P-1 the stasis | From about 2026-12-24 20:18Z until now | **Stop** if none is recorded: the change would keep nothing on this ship |
| P-2 the newest event, and what a prune deletes | Newest near 2026-12-24T20:18Z, 613 events or the present number. Deleted: only rows older than "cutoff now". The chain verifies (`truncated` if rows were deleted or an anchor exists) | **Stop** if the last session's events are deleted or the chain is broken |
| P-3 the first pass | The report; `threads` above 0 | 0 threads: the hold would not apply. Say so on #2337 |
| P-4 from the report: `archive_bytes + archive_bytes_added`; `largest_record_bytes` | Below 256 MiB (268,435,456); below 4 MiB (4,194,304) | To the Architect: the first prune is not approved as it stands. The merge does not wait |

A probe that is run does not replace the ship's own report: its numbers are from an earlier day, and #2337 still waits for the report of the start.

## 5. Tests

All 28 cases (22 functions) are red on F0. The reason must be the one named here. The last column is the result on round 1's candidate: 12 red, 16 green.

| Case | Red on F0 because | On `a15d3297` |
|---|---|---|
| `after_ten_days_off...` | 0 events left, not 3 | green |
| `events_older_than_seven_days...` | 0 left, not 3 | green |
| `without_a_loaded_ledger_no_event...` | 0 left, not 2 | green |
| `the_journal_and_its_two_other_tables...` | the three lists are empty | green |
| `pruning_runs_when_it_is_due...` | `[False, False, False]` | green |
| `a_pass_that_fails...` | the pass never comes to the writer: `[]`, not `[1]` | green |
| `a_ship_with_a_backlog_holds...` | no report is logged | green |
| `the_captain_approves...` | the first request answers 200 | green |
| `the_report_says...` | no `prune_report` (missing name) | green |
| `a_thread_that_ages_after_the_report...` (0, 1) | no `_archive_size` (missing name) | **red** (finding 1): one thread more than reported is moved |
| `a_thread_that_the_rules_keep...` (voted) | the same | green: it guards the one selection, which could now move a thread chosen before its vote |
| `a_thread_that_the_rules_keep...` (pinned) | the same | **red** (finding 1, the same gap): the pinned thread is deleted |
| `a_cancelled_pass_ends_the_batch...` | no `run_prune` (missing name) | **red** (finding 2): the pass is done while its write goes on |
| `a_cancel_between_a_write_and_its_commit...` (delete, completion) | the same | **red** (finding 2): 1 thread in the file, not 0; 0 stored times, not 1 |
| `a_thread_does_not_age...` | no `vessel_clock` argument (missing name) | green |
| `without_a_loaded_ledger_no_thread...` | the same | green |
| `a_backlog_above_sqlites_variable_limit...` | "too many SQL variables" | green |
| `a_thread_archived_twice...` | the live thread has 0 posts after the failed delete, not 2 | **red** (findings 2 and 3), the same |
| `the_archive_keeps_the_votes...` | `KeyError: 'parent_id'` | **red** (finding 6): `pinned` is not in the record |
| `a_thread_that_changes_while_it_is_archived...` (reply, edit, unvote, flip) | the thread, or its replies, are gone after the first pass | **red** (finding 3), the same |
| `a_torn_last_line...` | not found | green |
| `the_lookup_reaches...` | not found | green |
| `a_started_ship...` | no `ready` (missing name) | green |

Findings 4, 5 and 8 are defects of the test file and finding 7 is a missing annotation, so no case can be red for them on that tree. Finding 4: the loop's sessions run on `_ShipTime`, and the failing-writer case asserts that the writer was reached. Finding 5: the newer archive now holds whole records of another thread.

**Existing tests that this code runs through** (read for this amendment; none needs a change, and all are in G2): the pruning class of `test_ward_room.py` (`:827-1071`: rules, counts, archive lines, event) and its migration case (`:759-820`: an older schema starts; it asserts nothing about the trigger, whose work T-1 shows on a new database in `the_archive_keeps_the_votes...`, mutant M29, and in `a_thread_archived_twice...`); the archive helpers of `test_ad1347_s4_ward_room_lookup.py` (`:93-111`); `test_bf1174_saved_read_position.py:137-159` (`pruned_thread_ids`). `test_ad1347_s4_chain_lookup.py`, `test_ad1437_crew_read_open_channels.py` and `test_bf1020_s2_whole_post_lookup.py` call the same method to fill an archive, and `test_bf922_output_grounding.py` starts and stops the loop; of these four I read only the calls.

The issue's three test lines are the first, second and fifth cases. The first two cross the seam from the runtime's own loop to the store; the fifth reopens the database between sessions. Existing tests cover the stores without a clock (`tests/test_database_retention.py`, `tests/test_bf942_eventlog_truncation_anchor.py`, `tests/test_ward_room.py`).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/substrate/vessel_clock.py` | `return clock.wall_cutoff(keep_seconds, now_wall)` | `return now_wall - keep_seconds` | `test_after_ten_days_off_the_last_sessions_events_are_there_an_hour_after_the_start`, `test_events_older_than_seven_days_the_ship_ran_go_and_the_chain_verifies_as_truncated`, `test_the_journal_and_its_two_other_tables_age_in_time_the_ship_ran`, `test_a_thread_does_not_age_while_the_ship_is_off` |
| M2 | `src/probos/substrate/vessel_clock.py` | `(clock is None or not clock.ready)` | `clock is None` | `test_without_a_loaded_ledger_no_event_goes_by_age_and_the_row_cap_still_holds` |
| M3 | `src/probos/runtime.py` | `"the event log"),<NL>                        max_rows=cfg.max_rows,<NL>                        clock=self.vessel_clock,` | `"the event log"),<NL>                        max_rows=cfg.max_rows,` | `test_after_ten_days_off_the_last_sessions_events_are_there_an_hour_after_the_start`, `test_events_older_than_seven_days_the_ship_ran_go_and_the_chain_verifies_as_truncated` |
| M4 | `src/probos/runtime.py` | `"the cognitive journal"),<NL>                        max_rows=cfg.max_rows,<NL>                        clock=self.vessel_clock,` | `"the cognitive journal"),<NL>                        max_rows=cfg.max_rows,` | `test_the_journal_and_its_two_other_tables_age_in_time_the_ship_ran` |
| M5 | `src/probos/runtime.py` | `vessel_clock=self.vessel_clock,  # BF-1180` | `vessel_clock=None,  # BF-1180` | `test_a_started_ship_gives_its_ward_room_the_running_clock` |
| M6 | `src/probos/ward_room/threads.py` | `(clock is not None and not clock.ready)` | `False` | `test_without_a_loaded_ledger_no_thread_moves` |
| M7 | `src/probos/ward_room/threads.py` | `if report["threads"] > (approve_up_to or 0):` | `if False:` | `test_a_ship_with_a_backlog_holds_its_first_pass_and_logs_the_report`, `test_the_captain_approves_the_first_pass_by_number_and_later_passes_need_no_approval` |
| M8 | `src/probos/ward_room/threads.py` | `if report["threads"] > (approve_up_to or 0):` | `if approve_up_to is None and report["threads"]:` | `test_the_captain_approves_the_first_pass_by_number_and_later_passes_need_no_approval` |
| M9 | `src/probos/ward_room/threads.py` | `await await_result_task(asyncio.create_task(self._record_prune_completed()))` | `` | `test_pruning_runs_when_it_is_due_across_several_short_sessions`, `test_the_captain_approves_the_first_pass_by_number_and_later_passes_need_no_approval`, `test_a_pass_that_fails_is_not_recorded_and_runs_at_the_next_start`, `test_a_thread_that_ages_after_the_report_waits_for_the_next_pass` (0, 1), `test_a_cancel_between_a_write_and_its_commit_leaves_nothing_uncommitted` (completion) |
| M10 | `src/probos/ward_room/threads.py` | `if due_in > 0:` | `if False:` | `test_pruning_runs_when_it_is_due_across_several_short_sessions` |
| M11 | `src/probos/ward_room/threads.py` | `MAX_SQL_IDS = 500` | `MAX_SQL_IDS = 5000` | `test_a_backlog_above_sqlites_variable_limit_is_archived_once_and_deleted` |
| M12 | `src/probos/ward_room/threads.py` | `await self._prune_selection(selection, self._archive_file())` | `await self._prune_selection(await self._select_by_config(), self._archive_file())` | `test_a_thread_that_ages_after_the_report_waits_for_the_next_pass` (0, 1) |
| M13 | `src/probos/ward_room/threads.py` | `if f.read(1) != b"\n":` | `if False:` | `test_a_torn_last_line_does_not_swallow_the_next_record` |
| M14 | `src/probos/ward_room/lookup.py` | `one_copy_each(archived)` | `archived` | `test_a_thread_archived_twice_after_a_failed_delete_is_found_once_with_its_posts`, `test_a_thread_that_changes_while_it_is_archived_stays_whole_until_a_later_pass` (reply, edit) |
| M15 | `src/probos/ward_room/lookup.py` | `(candidate.post_count, candidate.pruned_at or 0.0) > (held.post_count, held.pruned_at or 0.0)` | `(candidate.pruned_at or 0.0) > (held.pruned_at or 0.0)` | `test_a_thread_archived_twice_after_a_failed_delete_is_found_once_with_its_posts` |
| M16 | `src/probos/ward_room/lookup.py` | `256 * 1024 * 1024` | `64 * 1024 * 1024` | `test_the_lookup_reaches_a_record_behind_65_mib_of_newer_archive` |
| M17 | `src/probos/ward_room/lookup.py` | `deleted=bool(raw.get("deleted")),` | `` | `test_the_archive_keeps_the_votes_the_reply_order_and_the_deletion` |
| M18 | `src/probos/ward_room/lookup.py` | `(candidate.post_count, candidate.pruned_at or 0.0) > (held.post_count, held.pruned_at or 0.0)` | `candidate.post_count > held.post_count` | `test_a_thread_that_changes_while_it_is_archived_stays_whole_until_a_later_pass` (edit) |
| M19 | `src/probos/ward_room/threads.py` | `await_result_task(asyncio.create_task(self._prune_batch(ids, selection, archive_path)))` | `self._prune_batch(ids, selection, archive_path)` | `test_a_cancelled_pass_ends_the_batch_at_work_before_it_ends`, `test_a_cancel_between_a_write_and_its_commit_leaves_nothing_uncommitted` (delete) |
| M20 | `src/probos/ward_room/threads.py` | `await_result_task(asyncio.create_task(self._record_prune_completed()))` | `self._record_prune_completed()` | `test_a_cancel_between_a_write_and_its_commit_leaves_nothing_uncommitted` (completion) |
| M21 | `src/probos/ward_room/threads.py` | `"DELETE FROM threads WHERE id = ? AND " + _PRUNEABLE` | `"DELETE FROM threads WHERE id = ? AND (1 OR " + _PRUNEABLE + ")"` | `test_a_thread_that_the_rules_keep_by_then_stays` (pinned) |
| M22 | `src/probos/ward_room/threads.py` | `(net_score <= 0 OR last_activity < ?)` | `(1 OR last_activity < ?)` | `test_a_thread_that_the_rules_keep_by_then_stays` (voted) |
| M23 | `src/probos/ward_room/threads.py` | `((SELECT COUNT(*)` | `((SELECT (COUNT(*) * 0)` | `test_a_thread_that_changes_while_it_is_archived_stays_whole_until_a_later_pass` (reply) |
| M24 | `src/probos/ward_room/threads.py` | `COALESCE(MAX(edited_at), 0)` | `0` | `test_a_thread_that_changes_while_it_is_archived_stays_whole_until_a_later_pass` (edit) |
| M25 | `src/probos/ward_room/threads.py` | `"(SELECT COUNT(*)` | `"(SELECT (COUNT(*) * 0)` | `test_a_thread_that_changes_while_it_is_archived_stays_whole_until_a_later_pass` (unvote) |
| M26 | `src/probos/ward_room/threads.py` | `COALESCE(MAX(created_at), 0)` | `0` | `test_a_thread_that_changes_while_it_is_archived_stays_whole_until_a_later_pass` (flip) |
| M27 | `src/probos/ward_room/threads.py` | `finally:<NL>            await self._db.commit()` | `except KeyError:<NL>            raise<NL>        await self._db.commit()` | `test_a_thread_archived_twice_after_a_failed_delete_is_found_once_with_its_posts` |
| M28 | `src/probos/ward_room/threads.py` | `"pinned", "archived", "channel_name",` | `"archived", "channel_name",` | `test_the_archive_keeps_the_votes_the_reply_order_and_the_deletion` |
| M29 | `src/probos/ward_room/models.py` | `DELETE FROM endorsements<NL>        WHERE target_id = OLD.id OR target_id IN (SELECT id FROM posts WHERE thread_id = OLD.id);` | `` | `test_the_archive_keeps_the_votes_the_reply_order_and_the_deletion` |
| control | `src/probos/ward_room/threads.py` | `#: BF-1180: ids bound in one statement,` | `#: BF-1180: the ids bound in one statement,` | none |

29 mutants and the control, one row each (M1 to M17 are round 1's, with M9, M12 and M14 changed; M18 to M29 are new). M27 commits only after a delete that did not fail. Under M9 the completion case ends at `GUARD`, 10 seconds. Old stands exactly once in its file after C1; `<NL>` is a line break, and an empty New removes the text. M3 and M4 remove the `clock` argument of one loop's call; the same argument stands in both loops, so their Old begins at the store's name two lines above. M8 is red at the request that approves 1 thread of 2. **Campaign of record:** one run, with C1's tree id and the sha256 of the changed files.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the clock and the two stores | `test_bf1180_retention_counts_the_time_the_ship_ran`, `test_bf1018_vessel_clock`, `test_bf1041_unclean_stop`, `test_database_retention`, `test_bf942_eventlog_truncation_anchor`, `test_bf980_eventlog_anchor_restart`, `test_bf873_event_log_chain_concurrency`, `test_ad1393_s1a_cycle_causes`, `test_ad1393_s1b_cycle_posts`, `test_ad1393_s3a_shadow_attention_policy`, `test_ad1438_ward_room_read_shadow` |
| G2 the Ward Room | `test_ward_room`, `test_ad1347_s4_ward_room_lookup`, `test_ad1347_s4_chain_lookup`, `test_ad1437_crew_read_open_channels`, `test_bf1020_s2_whole_post_lookup`, `test_bf922_output_grounding`, `test_bf1174_saved_read_position`, `test_ad1426_s3_observable_mismatch` |
| G3 censuses | `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_store_writes`, `test_ad1346_admission_file_write_census`, `test_ad1375_s1a_conclusions_and_census` |
| G4 the start and the stop | `test_bf1017_alert_persistence`, `test_bf1076_readers_take_the_ontology_department`, `test_ad1400_sa_the_oracle_reads_the_eventlog`, `test_issue1452_stop_leftovers`, `test_issue1419_failed_start_rollback` |
| G5 ledger (C2) | `test_ad1184_ad_ledger` |

**Repository checks:** with `--check`: `check_config_facade.py`, `check_config_profiles.py`, `gen_config_reference.py`, `gen_capability_truth.py`, `check_store_registry.py` (D-2); `gen_ad_ledger.py --check` (C2). S-12 changes comments beside config fields; if `gen_config_reference.py` prints them, regenerate its output in C1 and say so.

**Reviewer's checklist (properties to verify).** (a) No row leaves a store by age on a calendar cutoff when the runtime started normally. (b) A pass deletes no row that it did not first put in a record, and a thread goes with all its posts and votes or not at all, whoever commits; with `archive_enabled` off it deletes without an archive, as before; the one known gap, an edit or a changed vote that leaves the numbers of posts and votes and their newest times the same (possible in one clock tick, or after the clock stepped back), is in the text for #2333 (2.8, N1). (c) Neither the loop nor the route moves a thread before the first approval on a ship with a backlog, or more threads than the approved number (the service's `prune_old_threads` does not enforce this: 2.8, F9). (d) A pass that failed, or was cancelled before its last batch ended, stores no completion time, and nothing of it runs once the lock is free. (e) The chain's anchor and row hashes are untouched. (f) A lookup shows an archived record to no one who could not see it before: `one_copy_each` runs before the visibility check and changes no participant list. (g) The recording, transcript and audit limits are unchanged.

## 8. Pull request paragraph

> **Retention counts the time the ship ran, and the first Ward Room prune waits for the Captain.**
>
> The event log and the cognitive journal measured the age of a row in calendar time, so a ship that was off for more than a week lost the events of its last session about an hour after the next start. The Ward Room prune waited for 24 hours of continuous running, which a ship that runs in short sessions never reaches. The three stores now count only the time the ship ran, the time of the last Ward Room prune is stored, and a ship with a backlog holds its first prune until the Captain approves the number of threads, which the prune then does not exceed. The prune works in batches, archives every thread whole before it deletes it, keeps a thread if its number of posts or votes, or their newest edit or vote time, changed in between (a change that leaves all four the same is missed, which #2333 records), and the archive lookup reaches four times as far. Recordings, transcripts and the audit log keep their calendar limits.
>
> BF-1180, Refs #2337. The ship reports the first pass at its next start and holds it. The issue stays open until that report is posted on it. It also names what the Captain sets before that start, so that the ship keeps the events it holds.

`Refs` is deliberate: no completion keyword goes into the pull request's title, body or commits, because the merge must not end #2337.

## 9. The Captain: one action, one decision; the orchestrator at the merge

**Required action, before the vessel's next start (only the Captain can do it).** In the configuration the vessel loads, set `retention_days: 0` under both `event_log:` and `cognitive_journal:`. It applies to the old code and the new.

- **What it does.** Both versions read 0 as "no age limit" (`substrate/event_log.py:1363`, `cognitive/journal.py:441`; `prunable_days` hands 0 through). The row caps stay. It covers the limit of 2026-12-31 20:18Z whether or not the merge is in time.
- **When to put the values back** (7 and 14 are the repository's): once a start on the new code has recorded the stasis from about 2026-12-24 20:18Z. The log line is `BF-1018: vessel-active clock recorded a stasis of ...`, and its length must reach back to about that time. The values are read at a start, so the restored ones count from the next one. If the line is missing or the length is much shorter, keep 0 and bring it to the Architect.
- **The Ward Room is not covered on the old code:** there, 24 hours of continuous running start its prune with no hold. The hold exists only on the new code.

**Decision, after the report.** *May the first Ward Room prune move [N] threads with [M] posts, last active between [oldest] and [newest], from the live Ward Room to the monthly archive?* Threads by the Captain and pinned threads stay.

- **Recommendation: yes, once the report is on #2337 and the ship has a backup from after its last session.** The crew can still look up every moved thread by id. What they lose is browsing it: a moved thread no longer appears in a channel.
- **Condition, read from the report:** `archive_bytes + archive_bytes_added` is below 268,435,456 and `largest_record_bytes` is below 4,194,304. Otherwise the lookup could not reach every moved thread: do not approve; it comes back to the Architect.
- **How:** with the ship running, `Invoke-RestMethod -Method Post -Uri http://127.0.0.1:18900/api/ward-room/prune -ContentType 'application/json' -Body '{"approve_up_to": [N]}'`. If more threads have aged by then, it answers 409 with the new number and moves nothing.
- **If no:** nothing more is needed. The hold stays, and the log repeats the report at each look.

The merge does not wait for this decision. Nothing moves without it on the new code.

**At the merge (the orchestrator).** The merge does not end #2337: its last "Done when" line asks for the report on the issue.

1. Post the comment below on #2337 and check that the issue is still open.
2. Release the claim: `PY scripts/issue_claim.py release 2337 --lane main --reason parked --note "Merged. Left: the report of the first pass is posted here."`

**The ending comment of the pull request's work, on #2337 at the merge:**

> The change is merged. This issue stays open until the ship's own report of its first Ward Room prune is posted here.
>
> - **Merged as:** pull request [number], merge commit [commit].
> - **Events and journal:** their age is now the time the ship ran. After ten days off, the last session's events are still there an hour after the start, and the hash chain verifies as truncated after a prune. Both have a test.
> - **Ward Room:** the time of the last prune is stored, so the prune runs when it is due across short sessions, with a test.
> - **First prune:** about five minutes after its next start on this code, the ship logs what the prune would move. `GET /api/ward-room/prune-report` gives the same report. A prune that would move threads is held until the Captain approves the number.
> - **Kept in calendar time:** recordings, transcripts and the audit log.
>
> **For the Captain, before the vessel's next start, on the old code or the new:** set `retention_days: 0` under both `event_log:` and `cognitive_journal:`. Put the old values back once a start on the new code has logged the stasis from about 2026-12-24 20:18Z.

**After the vessel's next start on the new code.** The Captain, or a session the Captain directs, reads the report from the log or the route and posts it: the orchestrator does not query the running ship on its own. The report holds counts, times and sizes only.

**The ending comment of the issue, with the report:**

> **Report of the first Ward Room prune**, made by the ship on [date]. Nothing was moved.
>
> - It would move [threads] threads with [posts] posts and [endorsements] votes to the archive, by channel type: [counts]. Their last activity runs from [oldest] to [newest].
> - The archive holds [archive_bytes] bytes in [archive_files] files, and the prune would add [archive_bytes_added]. Together they must stay below 268,435,456. The largest record has [largest_record_bytes] bytes and must stay below 4,194,304.
> - The start recorded a stasis of [length].
>
> The prune is held until the Captain approves the number. With this report every "Done when" line of the issue is met; the prune itself need not have run.

If the report says 0 threads, there is nothing to hold: the first look completes and stores its time. Then the first bullet says so, the second is left out, and the last paragraph's first sentence becomes "There is nothing to approve."

Once this comment is posted, the orchestrator ends #2337 as completed. The Captain's answer on the prune is recorded there too, whenever it comes.

## 10. Acceptance criteria

- [ ] The issue's three test lines hold (section 5, cases 1, 2 and 5). The fourth, the report on #2337, is met after the vessel's next start: the pull request says `Refs`, and after the merge #2337 is open, holds the merge comment of section 9 and its claim is released as `parked`.
- [ ] R1 to R4 gave the named results. R5 ran only if the Captain approved it on #2337; if it ran, no stop of section 4 applied and the deletion of the copies is confirmed there.
- [ ] The mutation table held.
- [ ] A ship with a backlog moves no thread before the approval, by the loop or the route.
- [ ] `git diff --cached --stat` over C1 lists 21 paths: this contract, 15 under `src/`, 2 under `docs/`, 3 under `tests/`; one more if `gen_config_reference.py` rewrote its output.
- [ ] The repository checks and G1 to G5 pass.
- [ ] No text of sections 8 and 9 that is posted holds one of the three stems the request names, and each is ASCII.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** SEARCH/REPLACE blocks: `src/` 34 (S-1 4, S-2 3, S-3 3, S-4 4, S-5 2, S-6 3, S-7 4, S-8 5, S-9 1, S-10 1, S-12 4) and one whole-file replacement (S-11); `docs/` 2 (D-1, D-2); tests 3 (T-2 1, T-3 2); trackers 2 (Q-GK1, Q-GK2). Total: 41 SEARCH/REPLACE blocks, 42 with S-11 counted as one; C1 holds 40 of the 42. New files beside this contract: 1. T-1: 22 functions, 28 cases, 28 red and 0 green on the base (12 red and 16 green on round 1's candidate). Mutants 29, control 1, slow 0. Date placeholders in the tracker blocks: 2, and no bracketed values.

## 11. What this does not change

The hash chain and its anchor, the row caps, the retention numbers, which threads are exempt (pinned, the Captain's, endorsed for 30 days), DM hiding after 24 hours, who may look up a record, the 12-file limit of the lookup, the calendar limits of 2.1, and the event type (`ward_room_pruned` now arrives once per batch; its one reader, the router's clean-up, takes any number of ids).

## 12. License posture

No dependency, lock file, model or vendored code moves.

## 13. Verified Against Codebase (2026-12-30, tree `1aa24c1d23f04f9d14f9d1e707c310fb2cd6b63a`)

| Claim | Evidence |
|---|---|
| The calendar cutoffs | `substrate/event_log.py:1365`; `cognitive/journal.py:442`, used at `:444`, `:451`, `:486` |
| Both loops sleep an hour first | `runtime.py:4357`, `:4377`; `config/system.yaml:1848`, `:1853` |
| `wall_cutoff` and what it means with an empty ledger | `substrate/vessel_clock.py:216-223` |
| A failed clock start leaves the boot running with the clock object in place | `startup/cognitive_services.py:659-678`; `runtime.py:3107` |
| The clock is built in Phase 4, the Ward Room in Phase 7 | `runtime.py:3107`, `:3458` |
| The Ward Room loop sleeps the interval first | `ward_room/threads.py:1140`; `config/system.yaml:913` |
| What the archive record holds | `ward_room/threads.py:1036-1053`; the tables, `ward_room/models.py:108-150` |
| The id list that is bound after the append | `ward_room/threads.py:1055-1069` |
| Posts are deleted by thread | `ward_room/threads.py:1080-1083` |
| The lookup's limits, order and ambiguity | `ward_room/lookup.py:58-60`, `:336-354`, `:783-794` |
| The lookup shows a deleted post as a flag line | `ward_room/lookup.py:565-567`, `:576-577` |
| The prefilter marks (`"thread_id": "`, `"id": "`) do not match the new keys `parent_id`, `target_id`, `endorsement_id` | `ward_room/lookup.py:341-342` |
| The anchor makes the head cut verify as truncated | `substrate/event_log.py:1404-1419`; `tests/test_bf942_eventlog_truncation_anchor.py:181-190` |
| The census rows and counts | `tests/fixtures/ad1346_store_census.py:256`; `tests/test_ad1346_admission_store_census.py:11`, `:117` |
| The file-write census counts one `open` for the writer and accepts mode `a+b` | `tests/fixtures/ad1346_file_write_census.py:50-52`, `:182` |
| Existing tests start and at once stop the loop, relying on a first wait | `tests/test_ad1347_s4_ward_room_lookup.py:93-96` |
| The archive's 62 MB, the 613 events, the last archive write of 2026-07-30 | #2323 (comment) and #2337: the Captain's session, not measured by me |
| No block is stale on `55aac7794f38c76cb372070294cbbec7b111fbaf` (tree `50139ed19e87267b3f746baa62bc9f68cbbbf7c2`) | `git diff --stat` from the base tree: 12 paths. Three hold blocks: `runtime.py` (one line added at `:3135`; the S-4 anchors stand once each at `:131`, `:3478`, `:4360`, `:4380`), `PROGRESS.md` and `DECISIONS.md` (each heading once, at `:1` and `:11`). `startup/finalize.py` is not among the 12 and has no block |
| No block is stale on `8f7ffc92226bd069397d009bfefbfb98a099fa1d` | `git diff --stat 55aac7794 8f7ffc922`: 20 paths, none under `src/` or `tests/`. Of the blocks' files only `PROGRESS.md` and `DECISIONS.md` are among them, each with new entries |
| A post, an edit and a vote are each committed on the shared connection | `ward_room/messages.py:247-266`, `:531-535`, `:600-644` |
| A queued statement runs although its caller was cancelled | `aiosqlite/core.py:54-75`, `:150-160` |
| The wait that outlasts a cancel | `execution/workspace_results.py:439-453`; a batch that fails while a cancel waits for it is not logged, and stays due |
| `DatabaseConnection` has `executemany` | `protocols.py:340` |
| Triggers in a store's schema are in use | `cognitive/elastic_team_store.py:98-127` |
| The store check reads `CREATE TABLE` only, so the trigger needs no baseline row | `scripts/check_store_registry.py:253` |
| The census finds the delete by the start of its text, in `_prune_batch` | `tests/fixtures/ad1346_store_census.py:44`, `:74-84` |
| The journal's seven tables share one cutoff | `cognitive/journal.py:442-565` |
| The reviewed row that S-9 makes stale; D-2's SEARCH stands once at `55aac7794`, and the file is not among the 12 paths | `docs/development/store-baseline.yaml:182-190`; `tests/test_ad1256_store_registry.py:871-885` compares the file with the tree, byte for byte |
| A recorded stasis is logged at the start | `startup/cognitive_services.py:660-663` |
| The release reason and note exist | `scripts/issue_claim.py:60`, `:668-669` |
| No block is stale on BF-1179 (pull request #2352, `080aca6de59bf02a5890c6f61d4c3fff92eb2feb`) | `git diff --stat 8f7ffc922 080aca6de`: 13 paths. Three hold blocks: `store-baseline.yaml` (two lines added at `:76-77`; D-2's row moves to `:190-191` and is otherwise the same), `PROGRESS.md` and `DECISIONS.md` (new entries below the two headings that Q-GK1 and Q-GK2 search). `startup/shutdown.py` has no block |
| `response_model=None` turns the response model off | FastAPI 0.136.1 in this environment, `fastapi/routing.py:847-868`, `:904-915` |
| The import of `await_result_task` closes no cycle | `execution/__init__.py` imports `isolation` and `workspace`; `workspace_results.py:3-15` imports the standard library only. By reading |
| `WardRoomService.stop()` leaves the prune loop running; `stop_prune_loop()` does nothing without one | `ward_room/service.py:171-175` and `threads.py:1333-1341` of round 4's candidate (three lines lower after round 4's docstrings) |
| The wall clock moves in steps of 15.6 ms on this host, so two writes can get one time | `time.get_clock_info('time')`: GetSystemTimeAsFileTime, resolution 0.015625 s, Python 3.12.13. The orchestrator's measurement, not run by me |
| After a thread's creation, `create_post` is the only writer of `threads.last_activity`, so an edit or a vote does not make a thread recent | `ward_room/messages.py:254-256`; the creation, `ward_room/threads.py:612-617`. Grep `last_activity\s*=` in `src/probos`: no other write to the table. `src/probos/ward_room` does not differ on `47bbe55d43ec197d9cb499667dc6104c9a7ec9a3` |
| `edit_post` has no HTTP caller, and no other caller in `src/probos` | Grep `edit_post\b` in `src/probos`: `ward_room/messages.py:514` and `ward_room/service.py:506-509` (the service hands it on) only |
| The scan's limit of 32 raw matches is the base's | `MAX_RAW_MATCHES = 32` at `ward_room/lookup.py:56`, the stop at `:369-371`; the same on `8f7ffc92226bd069397d009bfefbfb98a099fa1d` and on `47bbe55d43ec197d9cb499667dc6104c9a7ec9a3` |
| `run_prune` does not check the interval, which is configurable | S-7c: only `_seconds_until_prune` and `_prune_loop` read `prune_interval_seconds`; `config_models/crew.py:323`, default 86,400 |
| `GUARD` bounds only the first wait of `_drain` | T-1: `asyncio.wait({work}, timeout=GUARD)`, then a `gather` of the task without a limit |
| The new main `47bbe55d43ec197d9cb499667dc6104c9a7ec9a3` is BF-1179 as checked above | `git diff --stat 080aca6de 47bbe55d4`: empty |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing stores the time of the last Ward Room prune | Grep `prune_old_threads\|prune_loop\|prune_interval\|_prune_task` in `src/probos` | the loop, the facade, the route, the start and the stop | yes |
| No test calls `/api/ward-room/prune` | Grep `ward-room/prune\|wardroom_admin` in `tests`, `ui/src`, `scripts` | nothing | yes |
| One reader of the pruned event | Grep `ward_room_pruned\|pruned_thread_ids` in `src`, `ui/src` | `ward_room_router.py:491-494`; the event persistence list | yes |
| No repeated-record handling in the lookup | Read `scan_archive` and `_find` | each match is appended | yes |
| Only the prune deletes from `threads`; nothing else deletes posts, and nothing in `src` sets a post's `deleted` flag | Grep `(DELETE FROM\|UPDATE\|INTO) (threads\|posts\|endorsements)` in `src/probos` | `messages.py:248`, `:256`, `:532`, `:601`, `:626`; `threads.py` (create, update, DM flag, the prune); `messages.py:637` writes `net_score` with the table name in a variable | yes |
| Only tests call the service's `prune_old_threads` | Grep `prune_old_threads` in `src/probos` and `tests` | `service.py:457-461`; seven test files | yes |
| The stasis tripwire matches no new line | its three patterns against the REPLACE texts, by reading | none | the Builder's G3 run decides |

## 15. Prior Art and Blind Spots

- **Internal.** BF-1018 (the clock), AD-1375 (age readers and their census) and BF-942 (the anchor) are reused as they are. The Captain's rule for memory, archive and never delete (AD-1340), is why the pass deletes only what it archived. #2323 owns what the ship keeps for good.
- **External, adopted.** A systemd timer with `Persistent=true` and [anacron](https://www.man7.org/linux/man-pages/man8/anacron.8.html) store the time of the last run on disk and catch up after a start. The due time does the same, and the five-minute delay plays the part of their start delay. [SQLite's limits](https://sqlite.org/limits.html) give 32,766 variables since 3.32.0 and 999 before; 500 ids fit both.
- **Considered, deferred.** Skipping records that are already in the archive before an append (the reader's rule is enough); a report card in the HXI; more than 12 archive files.
- **Not reviewed.** `docs/research/reference-projects.md`: a retention repair has no reference project to examine.
- **Blind spots found.** The empty-ledger case (2.1), which would have kept the defect behind a failed clock start. The late reply, the torn line and the lost deletion flag (section 1, item 3). A merge that does not reach the vessel in time (section 9). A first pass that fails half-way: its finished batches stay archived, no time is stored, so the rest is held again and needs a second approval for a smaller number. A thread whose number of posts or votes, or their newest edit or vote time, changes in every pass while it is archived leaves one copy each time (very unlikely: 2.7, N2).
