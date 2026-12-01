# #1967 reopen repair (item bf-985 F3 of #1820): a startup rollback cancels the knowledge store's armed commit timer and waits a bounded time for a commit already running

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01 (review findings of rounds 1 and 2; section 17)

**Files in the repository:** `prompts/bf-985-f3-startup-rollback-knowledge-flush.md`. It is one slice, the repair of #1967's reopen, and comes after C1 and before B3's build (Architect ruling 2026-12-01 20:15Z, `logs/architect/inputs/ruling-c1red.md`, #1968 comment 7324419982).
**Status:** held until all three preconditions hold:
1. The rerun of C1's unchanged commit `60ecef55` is green, and its controller's `<stem>.passed.jsonl` lists `tests/test_issue1419_failed_start_rollback.py::test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start[finalize_started_event]`. That forms the same-tree pair.
2. The orchestrator has posted the reopen comment on #1967. Its id is `<C>` in section 10.
3. C1 has merged.

If the rerun forms no pair, F3 stays an item of #1820, and this contract is kept for when that item is scheduled. In that case, section 10's P-13 drops its recurrence sentence, and P-15 and P-16 are not applied.

**Owning issues:** #1967 (the reopen) and #1820 (item bf-985 F3).
- No AD or BF number is allocated, and none is needed (ruling: "it gets no new BF").
- Commit and PR text say `Refs #1967` and `Refs #1820`.
- They must not contain the release words `fix`, `close` or `resolve`, even inside another word (`closed`, `fixture`, `prefix`).
- They also carry no uppercase `AD-`/`BF-` token in a subject (the ledger rule; the body may name `bf-985 F3`).

**What it builds:**
- `KnowledgeStore.cancel_pending_commit`: cancels the armed debounce timer without committing, then waits, bounded and never cancelling, for a commit the timer already started.
- A rollback-only call to it in `startup/shutdown.py`.
- Eight new test cases, one of which arms the timer in a real failed boot.
- The flake record's update, as this slice's second commit.

**Base:** `main` at C1's merge commit, which was unknown when this was drafted. Drafted at `6df942d8ade1e449d15ea6223cbba381f8d6d366` (tree `5702c9d3811561d7772af5a7c1202e99b0de7aae`). Blobs at that commit:
- `src/probos/knowledge/store.py` `88da0fff3a85ee5aeb51b32faf306d87baa2b73e` (P-1)
- `src/probos/startup/shutdown.py` `786bc734817d2976d9d7d743499ff357754687b2` (P-2 to P-4)
- `tests/test_bf960_knowledge_flush_race.py` `fce2e591fdc8479e131a57652a059f5422e312ce` (P-5)
- `tests/test_issue1419_failed_start_rollback.py` `479ebca6c559ba914d17e1130c4f064f90f721b5` (P-6 to P-10)
- `PROGRESS.md` `960b4a4a3c7263c6d6843c81e2289180d8c4e1b0`, `DECISIONS.md` `cb56bf0c31b1111e7f1a540554b11c5dea59c983` (P-11, P-12; C1 adds its own entries, and the anchors are BF-1035's lines, which C1 does not edit)
- `docs/development/gate-flake-record.json` `4642e0a73f0761f485a04c250c9e7aef443f1ff2` (P-13 to P-17, commit 2; the ruling says C1 does not edit it)
- `tests/test_bf1030_flake_record.py` `982633885f9ca2e58c1e8409f418133afe06d994` (P-18, commit 2)

At the real base, run `git diff 6df942d8 HEAD -- <the six files other than PROGRESS.md and DECISIONS.md>`. It must print nothing; if it prints anything, stop and ask the Architect.

**Estimated tests:** 8 new collected cases and 2 existing tests that gain one assertion each:
- `tests/test_bf960_knowledge_flush_race.py`: 5 cases from 4 functions (one is parametrized twice).
- `tests/test_issue1419_failed_start_rollback.py`: 3 new functions, plus one assertion added to each of 2 existing tests.
- `tests/test_bf1030_flake_record.py`: 1 pinned count changes (commit 2).

**Line endings:** every edited file is `i/lf w/crlf`. The blocks are LF, so match after normalising. ASCII only.

---

## 1. Problem

**The store.** `KnowledgeStore` debounces its git commits. Each write calls `_schedule_commit` (`src/probos/knowledge/store.py:1072-1106`), which:
- appends the message to `_pending_messages` (`:1090`);
- cancels the previous timer;
- arms `_commit_timer = loop.call_later(commit_debounce_seconds, self._on_commit_timer)` (`:1095-1103`). The default is 5.0 s (`config_models/knowledge.py:286`).

When the timer fires, `_on_commit_timer` (`:1108-1120`) clears `_commit_timer` and starts a `_flush_pending` task. It keeps the task in `_commit_tasks` until the task is done (`:1122-1124`). `_flush_pending` (`:1149-1162`) commits under `_commit_lock`, running `git add -A` and `git commit` in executor threads (`:1164-1176`, `_git_run` `:1340-1353`, each command `timeout=30`). `flush()` (`:1274-1338`) is the only thing that cancels the timer (`:1306-1308`) and waits for those tasks (`:1310-1312`; BF-960: wait, never cancel). Its only production caller is the normal shutdown, at `startup/shutdown.py:2135`.

**The rollback.** A failed or cancelled `start()` is rolled back (`startup/rollback.py:40-62`, `:65-136`) by `shutdown(runtime, reason="startup_failed", rollback=True)` (`:97-100`). In `shutdown()`, the whole knowledge-store block, including `flush()`, is guarded by `if runtime._knowledge_store and not rollback:` (`shutdown.py:2114-2137`), because BF-882 persists nothing a completed session would. Nothing else in the rollback touches the store; the only other reference is the cooldown write at `:1641`, also `not rollback`. So a rollback:
- leaves an armed timer armed;
- does not wait for a commit the timer already started.

A write in the failed boot therefore fires its commit up to 5 s later, into whatever runs next in the process, on the repository the next boot in the same data directory uses (`cognitive_services.py:580-586`: `data_dir/knowledge`).

**The two record entries** (`docs/development/gate-flake-record.json:757-783`, `:786-812`, both class R and owned by #1820) failed with `{'tasks': ['Task-N <KnowledgeStore._flush_pending>']}` at a leftovers check:
- The three-boot test `test_a_failed_start_after_a_real_session_..._from_the_failed_start[finalize_started_event]` (`tests/test_issue1419_failed_start_rollback.py:2566-2600`). Its last assertion is `:2600`. It failed on 2026-11-19 and 2026-11-22, and again today on C1's tree `ea4a993a` (gw10, `Task-28146`, `logs/architect/inputs/c1-gate-red.md`).
- `test_a_real_boot_is_rolled_back_when_every_component_that_can_stop_raises[after]` (`:2513-2535`). It failed on 2026-11-30.

That test boots **one** runtime, so its leftover task can only belong to the failed boot's store. This answers the item's attribution probe (step (a)) without a probe.

**Why the existing check cannot hold it.** `LifecycleBaseline.leftovers()` (`tests/fixtures/runtime_lifecycle.py:263-278`) lists tasks, non-daemon threads and connections, and waits at most 0.5 s. An armed `TimerHandle` is not a task, so the check sees the defect only when the timer fires inside that window, or when its commit is still running at it. That happens about once in 267 gate manifests (the input's count).

## 2. Solution

**What a rollback is for, and what it owes a store that wrote.** A rollback tears down a boot that never completed. It must:
- release everything the boot left running, so that the process can exit and a new runtime can boot (`rollback.py:1-18`);
- persist nothing a completed session would (BF-882).

So, for the knowledge store, the rollback must not:
- **persist**: no flush, no commit of the failed boot's writes;
- **discard**: delete nothing on disk. The writes were made by the boot itself, and the next commit in that repository stages them (`git add -A`, `:1186`), which is what happens today when `asyncio.run` drops the armed timer.

It must **stop the armed timer**, so that no commit fires into the next boot. It must **wait for a commit already started**, because cancelling its task cannot stop its git child, and a cancelled sequence can stop between `add` and `commit` or leave `index.lock` behind (BF-960's reason, `store.py:1279-1285`).

**Options, ranked:**

| # | Option | Correct | Safe | Compatible | Fit | Reversible | Validation cost | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | **New `KnowledgeStore.cancel_pending_commit(*, timeout_seconds)`**: cancel the timer, wait (bounded, never cancel) for started tasks, commit nothing. Called only in a rollback, through a rollback-only helper right after the skipped block | yes | yes: no commit, no cancel | normal stop byte-identical; both rollback pins still hold (section 6) | the store owns its timer (no private reach from `shutdown.py`); the same position as `flush()` in a normal stop | revert | low: deterministic tests | **chosen** |
| 2 | Call `flush()` in the rollback too | removes the leftover | commits the failed boot's writes | breaks BF-882's rule and its two pins (`test_issue1419:602-613`, `:2721-2751`, which spy `flush`) | reverses a recorded decision | revert | needs BF-882 reopened | rejected |
| 3 | Cancel the timer and **cancel** the started tasks | removes the leftover | a cancelled git sequence can leave `index.lock` or a staged-but-uncommitted index (BF-960) | yes | contradicts BF-960's wait-never-cancel | revert | low | rejected |
| 4 | Test-only: raise the leftovers settle, or set `auto_commit=False` in `lifecycle_config` | hides it | the product defect stays (a stray commit into the next boot) | yes | treats the symptom | revert | lowest | rejected (the item's direction rejects the settle too) |

**The design (option 1).**
- `cancel_pending_commit` takes the timer reference and clears `_commit_timer`, then cancels the timer. It collects the debounce tasks not yet done. If there are none, it returns True. Otherwise it runs `asyncio.wait(started, timeout=timeout_seconds)`, which does not cancel on timeout (bpo-23859, section 16).
  - Returns True when none is left.
  - Otherwise it logs one warning naming the repository, the count and the bound, and returns False; the tasks finish by themselves.
  - It never touches `_pending_messages` and never calls `_git_commit`. If it is itself cancelled, the tasks run on (asyncio.wait's documented behaviour, as in `flush()`).
- **The caller:** `_cancel_knowledge_store_commit(runtime, steps)` in `shutdown.py`, run by `if rollback:` right after the knowledge-store block (`:2137`), at the same point as `flush()` in a normal stop. It is a module function, as `_quiesce_surviving_agents` (`:840-862`, called `:2094-2095`) is, because only a rollback runs it. The test file's step census (`_guarded_steps`, `test_issue1419:1373-1399`) parses `shutdown()` only, and its parametrized `test_without_rollback_a_teardown_step_that_raises_still_propagates` (`:1478-1487`) would fail for a step that a normal stop never reaches.
- **The step guard:** `with steps("knowledge store commit cancel", store)`. A raising call is logged by name, and the rollback goes on (`_RollbackSteps._best_effort`, `:711-737`).
- **The bound:** `_KNOWLEDGE_COMMIT_WAIT_SECONDS = 30.0`, a module constant beside `_LAST_RESORT_SECONDS` (`:43-49`).
  - **Owner:** the rollback, which decides how long the `start()` error waits.
  - It is not configuration, for the same reason as `_LAST_RESORT_SECONDS`.
  - **Why 30 s:** it equals one hung git command's own bound (`_git_run`, `timeout=30`). It is above a healthy add and commit, and above two git processes at the slowest process end measured on this host (about 9.6 s under 64 spawners, BF-1035).
  - **Why not 5 s:** a slow but healthy commit under gate load would then outlive the wait and run into the next boot, which is the defect itself.
- **Smallest-design check.** Heavier designs rejected:
  - *A "stopped" flag that makes `_schedule_commit` refuse a timer after the call.* Writers can run after the call (section 16, blind spot 1, enumerated): two tasks nothing owns (a designed agent's QA run, `runtime.py:6045`, `routers/chat.py:1718`) and the task scheduler, which stops later (`shutdown.py:2263-2266`). Each reaches the store only on an injected path in a failed start, and each reaches a normal stop's `flush()` the same way. The defect is that the runtime does not own or stop those writers before the store's block; a flag in the store would refuse their timer in one stop path and leave the tasks running and writing files. Their repair is ownership and order, recorded on #1820 (section 16). It would also add a state to every write.
  - *Extending `leftovers()` to list timers.* That needs the loop's private `_scheduled` heap. The new test looks at the store's timer instead.
  - *Clearing `_pending_messages`.* No effect: a rolled-back runtime cannot start again (`rollback.py:52-53`), so the store is never used again.

**What changes in production.** Only a failed or cancelled `start()` reaches the new code (`if rollback:`). A normal boot and stop are unchanged: the `flush()` path is not edited. In a failed start whose store has written:
- **Armed timer only (the usual case).** The timer is cancelled before `start()` re-raises, where before `asyncio.run` dropped it at loop close. On disk the end state is the same: the files are written and uncommitted, and the next session's first commit stages them under its own message.
- **Commit already running.** It is now waited for, at most 30 s and never cancelled, which adds at most 30 s to the failed start's exit. A healthy commit ends as a whole before the rollback goes on. One that outlasts the bound gets one warning and is left running; it finishes by itself after `start()` re-raises. Before, `asyncio.run` cancelled its task at loop close, which could stop the sequence between `add` and `commit`.

**What the call does not guarantee.** It cancels the timer armed when it runs and waits a bounded time for the commits already started. It does not stop a commit past the bound, and it does not stop a write that comes after it: such a write arms a new timer, as a write after a normal stop's `flush()` does (section 16, blind spot 1).

`src/` has no in-process restart: `ProbOSRuntime(` only at `__main__.py:695` and `runtime.start()` only at `:712`, neither in a loop (section 15). So the reach outside tests stays injected-only, as the item says.

**Captain: not needed.** None of the conditions at `.github/agents/orchestrator.agent.md:144-151` applies:
- no destructive data operation: nothing is deleted, and writes stay on disk;
- no control is weakened: BF-882's no-persistence rule is kept and pinned;
- no public API, schema or protocol is broken: one method is added;
- no spending or live-system operation;
- no OSS/commercial boundary;
- no unresolved Critical or High risk.

**A live vessel run adds nothing.** The code runs only in a failed start. Inducing one on the live vessel would be an operation against a live system, for a measurement the deterministic seam test already makes exactly: the armed timer cancelled, and (with a 600 s debounce) no commit started.

## 3. Operation order and commits

| Step | Who | What |
|---|---|---|
| 0 | Orchestrator | Preconditions (header). Merge done for C1; the Builder works on a branch from `main` at C1's merge. |
| 1 | Builder | Check the base (header). Apply P-1 to P-10. Each SEARCH occurs once (section 14). |
| 2 | Builder | Focused command (section 6). |
| 3 | Builder | Mutation campaign (section 7), the campaign of record. |
| 4 | Builder | Apply P-11 and P-12, regenerate the ledger pair (section 5, Section 6 end), `git diff --cached --stat`, commit with explicit paths (the eight paths of P-1 to P-12, the ledger pair and this contract). Subject `a startup rollback cancels the knowledge store's armed commit timer and waits a bounded time for its commit in flight (Refs #1967)`; the body's first line: `Item bf-985 F3 of #1820 (Refs #1820).` Capture the id at once: `git rev-parse --short=8 HEAD` is `<R8>`. |
| 5 | Orchestrator | Consolidated focused check on the frozen candidate; Diff Reviewer (section 11). |
| 6 | Orchestrator | Section 10 (the record) as commit 2, its delta reviewed. |
| 7 | Orchestrator | Merge `main` if it moved, `--preflight-only`, then the broad gate (section 9). Push one PR. |
| 8 | Orchestrator | After the merge: section 13's ticks and comments. |

## 4. Builder: may and may not

**May:** wrap lines; adjust comments and docstrings, keeping their facts; order the new tests within their new blocks.
**May not:**
- edit `flush()`, `_schedule_commit`, `_on_commit_timer`, `_flush_pending`, the normal-stop branch of the knowledge-store block, `rollback.py`, `tests/fixtures/runtime_lifecycle.py`, or any existing test other than P-7 to P-9's assertions;
- add a `time.sleep`;
- change `_KNOWLEDGE_COMMIT_WAIT_SECONDS` from 30.0 or the new step's label;
- edit `docs/development/gate-flake-record.json` or `tests/test_bf1030_flake_record.py` (commit 2 is the orchestrator's);
- stage with `git add -A`.

A SEARCH that does not match once is a hard stop.

## 5. Implementation

### Section 1: the store's call (`src/probos/knowledge/store.py`)

**P-1** (`src/probos/knowledge/store.py`, the new method after `flush()`)

SEARCH:
```
        finally:
            self._flushing = False

    async def _git_run(self, *args: str) -> subprocess.CompletedProcess:
```
REPLACE:
```
        finally:
            self._flushing = False

    async def cancel_pending_commit(self, *, timeout_seconds: float) -> bool:
        """Cancel the armed debounce timer without committing; wait for a commit already started.

        bf-985 F3 (#1820, #1967): for a startup rollback (``startup/shutdown.py``), which
        persists nothing (BF-882) and so does not call ``flush()``. Like ``flush()`` it cancels
        the armed timer and waits for the debounce tasks already started; unlike it, it commits
        nothing. The writes whose timer it cancels stay on disk, uncommitted, and the next commit
        in this repository stages them (``git add -A``). A task already started is waited for, at
        most ``timeout_seconds``, and never cancelled, for ``flush()``'s reason: its git child
        runs in an executor thread that cancelling cannot stop, and a cancelled task could leave
        git holding ``index.lock``. If this call is itself cancelled, the tasks run on.

        Returns True when no debounce task is still running; False after the bound, with a
        warning, while the tasks left finish by themselves (each git command is bounded by
        ``_git_run``'s 30 s timeout). A write after this call arms a new timer, as a write after
        ``flush()`` returns does.
        """
        timer, self._commit_timer = self._commit_timer, None
        if timer is not None:
            timer.cancel()  # bf-985 F3: the armed commit never fires, and nothing commits instead
        started = {task for task in self._commit_tasks if not task.done()}
        if not started:
            return True  # bf-985 F3: no commit was started, so none is left running
        _, still_running = await asyncio.wait(started, timeout=timeout_seconds)  # wait, never cancel
        if not still_running:
            return True  # bf-985 F3: every commit the timer started has ended
        log.warning(
            "Knowledge store at %s: %d debounced commit(s) still running after %g s; "
            "they are not cancelled and finish by themselves",
            self._repo_path,
            len(still_running),
            timeout_seconds,
        )
        return False  # bf-985 F3: past the bound the commits run on

    async def _git_run(self, *args: str) -> subprocess.CompletedProcess:
```

### Section 2: the rollback's call (`src/probos/startup/shutdown.py`)

**P-2** (`src/probos/startup/shutdown.py`, the bound)

SEARCH:
```
# awaited (``_RollbackSteps._bounded``).
_LAST_RESORT_SECONDS: float = 5.0
```
REPLACE:
```
# awaited (``_RollbackSteps._bounded``).
_LAST_RESORT_SECONDS: float = 5.0

# bf-985 F3 (#1820): how long a startup rollback waits for a knowledge-store commit that the
# store's debounce timer had already started (``KnowledgeStore.cancel_pending_commit``). The
# commit is never cancelled and each of its git commands is bounded by the store's own 30 s
# timeout, so this only decides how long the start() error waits for it. A healthy add and
# commit take well under a second; 30 s is one hung git command's bound, and above two git
# processes at the slowest process end measured on the gate host (about 9.6 s, BF-1035). A
# shorter wait would let a slow but healthy commit run on into the next boot. Not a tuning knob.
_KNOWLEDGE_COMMIT_WAIT_SECONDS: float = 30.0
```

**P-3** (`src/probos/startup/shutdown.py`, the rollback-only helper after `_quiesce_surviving_agents`)

SEARCH:
```
        ):
            await agent.stop()


async def _stop_pools_and_drain_intent_bus(
```
REPLACE:
```
        ):
            await agent.stop()


async def _cancel_knowledge_store_commit(runtime: Any, steps: _RollbackSteps) -> None:
    """bf-985 F3 (#1820, #1967): cancel the store's armed commit timer; wait, bounded. Rollback only.

    A normal stop's ``flush()`` cancels the knowledge store's debounce timer and waits for the
    commit the timer started before it commits the session. A rollback persists nothing (BF-882),
    so it skips ``flush()``, and before F3 it left the timer armed: a write in the failed boot then
    fired its commit up to ``commit_debounce_seconds`` later, into whatever ran next in the process,
    on the repository the next boot uses. This cancels the timer without committing and waits, at
    most ``_KNOWLEDGE_COMMIT_WAIT_SECONDS``, for a commit already started. It never cancels that
    commit: past the bound it warns and the commit runs on after ``start()`` re-raises. A write
    after this call, from a task the runtime does not own or stops later (a designed agent's QA
    run, the task scheduler), arms a new timer, as after ``flush()`` (#1820). It is a function of
    its own, as ``_quiesce_surviving_agents`` is, because only a rollback runs it.
    """
    store = runtime._knowledge_store
    if not store:
        return
    with steps("knowledge store commit cancel", store):
        await store.cancel_pending_commit(timeout_seconds=_KNOWLEDGE_COMMIT_WAIT_SECONDS)


async def _stop_pools_and_drain_intent_bus(
```

**P-4** (`src/probos/startup/shutdown.py`, the call after the knowledge-store block)

SEARCH:
```
            # Flush all pending commits
            await runtime._knowledge_store.flush()
        except Exception as e:
            logger.warning("Knowledge store shutdown persistence failed: %s", e)

    # Stop mesh and consensus services
```
REPLACE:
```
            # Flush all pending commits
            await runtime._knowledge_store.flush()
        except Exception as e:
            logger.warning("Knowledge store shutdown persistence failed: %s", e)
    # bf-985 F3 (#1820): a rollback commits nothing (above), but it cancels the store's armed
    # debounce timer and waits, at most the bound and never cancelling, for a commit already started.
    if rollback:  # bf-985 F3: only a rollback skips flush(), so only it cancels
        await _cancel_knowledge_store_commit(runtime, steps)

    # Stop mesh and consensus services
```

### Section 3: the store's tests (`tests/test_bf960_knowledge_flush_race.py`)

**P-5** (`tests/test_bf960_knowledge_flush_race.py`, appended after the last test; the file's autouse `_hermetic_git` applies)

SEARCH:
```
    assert store._pending_messages == ["Store routing weights"]
    assert [w for w in _store_warnings(caplog) if "still landing" in w] != []
    assert store._flushing is False
    assert seen == [True, True, True], "premise: a write landed in each of the three commits"
```
REPLACE:
```
    assert store._pending_messages == ["Store routing weights"]
    assert [w for w in _store_warnings(caplog) if "still landing" in w] != []
    assert store._flushing is False
    assert seen == [True, True, True], "premise: a write landed in each of the three commits"


# ---------------------------------------------------------------- the startup rollback's call (bf-985 F3)


@pytest.mark.parametrize("git", ["absent", pytest.param("present", marks=_GIT)])
async def test_cancel_pending_commit_cancels_the_armed_timer_and_commits_nothing(
    tmp_path: Path, git: str,
) -> None:
    """F3-1: the rollback's call on a store whose write armed the timer. The timer is cancelled, no commit
    starts and none is made, and the write stays on disk for the next commit to stage."""
    store = _store(tmp_path, 3600.0)
    await store.initialize()
    if git == "absent":
        store._git_available = False  # a host without git: the timer is armed all the same
    await store.store_trust_snapshot(_snapshot(2.0))
    armed = store._commit_timer
    assert armed is not None and not armed.cancelled(), "premise: the write armed the timer"
    assert await store.cancel_pending_commit(timeout_seconds=_TIMEOUT) is True
    assert armed.cancelled() and store._commit_timer is None
    assert _live_commits() == [] and store._commit_tasks == set()
    assert (store.repo_path / "trust" / "snapshot.json").is_file()
    if git == "present":
        count = await store._git_run("rev-list", "--all", "--count")
        assert count.stdout.strip() == "0"  # no commit at all, not even an empty one


@_GIT
@pytest.mark.process_timing(reason="the timer's real git add and commit must end inside the 60 s _TIMEOUT")
async def test_cancel_pending_commit_waits_for_the_commit_the_timer_started_and_never_cancels_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """F3-2: the timer has fired and its task's add holds index.lock when the call starts. The call returns
    only once that commit has ended, never cancels it, and makes no commit of its own."""
    store = _store(tmp_path, 0.05)
    await store.initialize()
    git = _Git(store)
    git.hold_next_add = True
    try:
        with caplog.at_level(logging.WARNING, logger=_LOGGER):
            await store.store_trust_snapshot(_snapshot(2.0))
            await git.wait_until_held()
            (task,) = _live_commits()
            asyncio.get_running_loop().call_later(_RELEASE_AFTER, git.release.set)
            assert await asyncio.wait_for(store.cancel_pending_commit(timeout_seconds=_TIMEOUT), _TIMEOUT) is True
            assert task.done() and not task.cancelled()
            assert _live_commits() == [] and store._commit_tasks == set()
            assert await git.subjects() == ["Store trust snapshot"]  # the timer's commit, none of the call's
        assert _store_warnings(caplog) == []
    finally:
        git.release.set()
        await _settle()


@_GIT
@pytest.mark.process_timing(reason="after the release the real git add and commit must end inside _settle's 60 s _TIMEOUT")
async def test_cancel_pending_commit_stops_waiting_at_its_bound_warns_and_leaves_the_commit_running(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """F3-3: a commit that outlasts the bound is left running, not cancelled; the call returns False and
    says so once, naming the repository."""
    store = _store(tmp_path, 0.05)
    await store.initialize()
    git = _Git(store)
    git.hold_next_add = True
    try:
        with caplog.at_level(logging.WARNING, logger=_LOGGER):
            await store.store_trust_snapshot(_snapshot(2.0))
            await git.wait_until_held()
            (task,) = _live_commits()
            assert await asyncio.wait_for(store.cancel_pending_commit(timeout_seconds=0.2), 10.0) is False
            assert not task.done()  # still on the held add: waited for, not cancelled
        warnings = _store_warnings(caplog)
        assert len(warnings) == 1, warnings
        assert "1 debounced commit(s) still running after 0.2 s" in warnings[0]
        assert str(store.repo_path) in warnings[0]
    finally:
        git.release.set()
        await _settle()
    assert task.done() and not task.cancelled()
    assert await git.subjects() == ["Store trust snapshot"]


async def test_cancel_pending_commit_on_an_idle_store_returns_true_at_once(tmp_path: Path) -> None:
    """F3-4: nothing armed and nothing running. It returns True without suspending and leaves the store
    as it was."""
    store = _store(tmp_path, 3600.0)
    await store.initialize()
    assert await asyncio.wait_for(store.cancel_pending_commit(timeout_seconds=_TIMEOUT), 1.0) is True
    assert store._commit_timer is None and store._commit_tasks == set() and store._pending_messages == []
```

### Section 4: the rollback's tests (`tests/test_issue1419_failed_start_rollback.py`)

**P-6** (`tests/test_issue1419_failed_start_rollback.py`, the import)

SEARCH:
```
from probos.config import MemoryConfig, SystemConfig
```
REPLACE:
```
from probos.config import KnowledgeConfig, MemoryConfig, SystemConfig
```

**P-7** (`tests/test_issue1419_failed_start_rollback.py`, the store double gains the call)

SEARCH:
```
        store_workflows=_async_recording(calls, "knowledge_store.store_workflows"),
        flush=_async_recording(calls, "knowledge_store.flush"),
    )
```
REPLACE:
```
        store_workflows=_async_recording(calls, "knowledge_store.store_workflows"),
        flush=_async_recording(calls, "knowledge_store.flush"),
        cancel_pending_commit=_async_recording(calls, "knowledge_store.cancel_pending_commit"),  # bf-985 F3
    )
```

**P-8** (`tests/test_issue1419_failed_start_rollback.py`, a clean stop never cancels)

SEARCH:
```
    assert _SESSION_WRITES <= set(runtime.calls), _SESSION_WRITES - set(runtime.calls)
    assert _RELEASES <= set(runtime.calls), _RELEASES - set(runtime.calls)


async def test_a_rollback_makes_no_session_write_and_still_makes_every_release(
```
REPLACE:
```
    assert _SESSION_WRITES <= set(runtime.calls), _SESSION_WRITES - set(runtime.calls)
    assert _RELEASES <= set(runtime.calls), _RELEASES - set(runtime.calls)
    assert "knowledge_store.cancel_pending_commit" not in runtime.calls  # bf-985 F3: a clean stop flushes


async def test_a_rollback_makes_no_session_write_and_still_makes_every_release(
```

**P-9** (`tests/test_issue1419_failed_start_rollback.py`, the rollback cancels once; the bound and the guard)

SEARCH:
```
    assert not _SESSION_WRITES & set(runtime.calls), _SESSION_WRITES & set(runtime.calls)
    assert _RELEASES <= set(runtime.calls), _RELEASES - set(runtime.calls)
    assert integrity.calls == []
    assert not (runtime._data_dir / "shutdown_status.json").exists()
```
REPLACE:
```
    assert not _SESSION_WRITES & set(runtime.calls), _SESSION_WRITES & set(runtime.calls)
    assert _RELEASES <= set(runtime.calls), _RELEASES - set(runtime.calls)
    assert integrity.calls == []
    assert not (runtime._data_dir / "shutdown_status.json").exists()
    assert runtime.calls.count("knowledge_store.cancel_pending_commit") == 1  # bf-985 F3


async def test_a_rollback_waits_at_most_30_s_for_the_knowledge_stores_commit_in_flight(tmp_path: Path) -> None:
    """bf-985 F3: the bound the rollback hands the store, pinned as a literal (``_KNOWLEDGE_COMMIT_WAIT_SECONDS``)."""
    runtime = await _runtime_with_every_session_write(tmp_path)
    seen: list[dict[str, Any]] = []

    async def cancel_pending_commit(**kwargs: Any) -> bool:
        seen.append(kwargs)
        return True

    runtime._knowledge_store.cancel_pending_commit = cancel_pending_commit
    await shutdown_module.shutdown(runtime, reason="startup_failed", rollback=True)  # type: ignore[arg-type]

    assert seen == [{"timeout_seconds": 30.0}]


async def test_a_knowledge_store_whose_commit_cancel_raises_is_logged_and_the_rollback_goes_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """bf-985 F3: the call is a guarded rollback step. One that raises is logged once by name, with its
    traceback, and every release after it is still made."""
    runtime = await _runtime_with_every_session_write(tmp_path)
    boom = RuntimeError("INJECTED knowledge store commit cancel failure")

    async def cancel_pending_commit(**kwargs: Any) -> bool:
        runtime.calls.append("knowledge_store.cancel_pending_commit")
        raise boom

    runtime._knowledge_store.cancel_pending_commit = cancel_pending_commit
    with caplog.at_level(logging.WARNING, logger=_SHUTDOWN_LOGGER):
        await shutdown_module.shutdown(runtime, reason="startup_failed", rollback=True)  # type: ignore[arg-type]

    named = _named_step_warnings(caplog, "knowledge store commit cancel")
    assert len(named) == 1 and named[0].exc_info is not None and named[0].exc_info[1] is boom
    assert _RELEASES <= set(runtime.calls), _RELEASES - set(runtime.calls)
    assert runtime._started is False
```

**P-10** (`tests/test_issue1419_failed_start_rollback.py`, the seam test after the three-boot test)

SEARCH:
```
        assert 0.0 <= second._stasis_duration < 3600.0  # a day old if the stamp had not been refreshed
    finally:
        await second.stop()

    assert await baseline.leftovers() == NOTHING_LEFT
```
REPLACE:
```
        assert 0.0 <= second._stasis_duration < 3600.0  # a day old if the stamp had not been refreshed
    finally:
        await second.stop()

    assert await baseline.leftovers() == NOTHING_LEFT


@pytest.mark.process_timing(reason="the real boot, with the store's git --version, init and two config, must park inside the 60 s readiness wait")
async def test_a_rollback_cancels_the_knowledge_stores_armed_commit_and_leaves_none_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tracker: SqliteTracker,
) -> None:
    """bf-985 F3 (#1820, #1967): a write in a failed boot arms the knowledge store's debounce timer.

    Before F3 the rollback skipped the store entirely, so the timer stayed armed and its commit fired
    into whatever ran next in the process (the three-boot test above met that commit still running).
    ``leftovers()`` lists tasks, not timers, so this looks at the timer itself. The 600 s debounce keeps
    it from firing during the test: the timer the write armed is the one the rollback must cancel. The
    start is parked at the ``started`` row and cancelled, which takes the same rollback as a start that
    raises (``rollback_on_failed_start`` catches both)."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    baseline = LifecycleBaseline.capture(tracker)
    config = lifecycle_config(tmp_path, zero_grace=True).model_copy(
        update={"knowledge": KnowledgeConfig(commit_debounce_seconds=600.0)},
    )
    runtime = make_runtime(tmp_path, config=config)
    failure = inject_start_failure(monkeypatch, runtime, "finalize_started_event", block=True)
    start_task = asyncio.create_task(runtime.start(), name="blocked-start")
    await asyncio.wait_for(failure.reached.wait(), timeout=60)
    _assert_the_injection_reached_its_phase("finalize_started_event", failure.facts, baseline)
    store = runtime._knowledge_store
    assert store is not None, "premise: the boot built its knowledge store"
    await store.store_trust_snapshot({"agent-f3": {"alpha": 2.0, "beta": 1.0, "observations": 1}})
    armed = store._commit_timer
    assert armed is not None and not armed.cancelled(), "premise: the write armed the debounce timer"

    start_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await start_task

    assert armed.cancelled(), "the rollback left the knowledge store's debounce timer armed"
    assert store._commit_timer is None and store._commit_tasks == set()
    await _assert_fully_rolled_back(runtime, baseline)
```

**Why each new test fails on the base (read, not run):**
- *F3-1 to F3-4* call `cancel_pending_commit`, which does not exist at the base, so each raises `AttributeError`. The mutation rows (section 7) show they discriminate on the repaired code.
- *The clean-stop assertion (P-8)* passes at the base. It is a guard against R-M2, not a red-first test.
- *P-9's count assertion:* at the base the rollback never calls the double, so the count is 0.
- *The 30 s test:* `seen == []` at the base.
- *The raising test:* no named warning at the base (0, not 1).
- *The seam test (P-10):* at the base the rollback never touches the store (`shutdown.py:2116`), so `armed.cancelled()` is False at its first assertion after the rollback. With the 600 s debounce the timer cannot fire first, so no timing makes the base pass.

**The existing nodes stay as they are.** The two record nodes (`:2566`, `:2513`) and `test_a_rollback_persists_nothing_a_clean_stop_persists_and_drains_the_audit_log_once` (`:2721-2751`, which spies `flush` on a real store) are unchanged, and they still hold on the repaired code: the new call is neither `flush` nor a `store_*` write.

### Section 5: progress (`PROGRESS.md`)

**P-11** (`PROGRESS.md`, a new entry before BF-1035's)

SEARCH:
```
**BF-1035 (2026-12-01), #2006 -- the music host client waits for a killed worker to end before it removes the worker's directory.**
```
REPLACE:
```
**#1967 reopen repair (2026-12-01), item bf-985 F3 of #1820 -- a startup rollback cancels the knowledge store's armed commit timer and waits a bounded time for a commit already running.**
- **Change.** A startup rollback (`startup/shutdown.py`, `rollback=True`) still commits nothing to the knowledge store, but after the store's skipped persistence block it now calls `KnowledgeStore.cancel_pending_commit` (`src/probos/knowledge/store.py`): the armed debounce timer is cancelled without a commit, and a commit the timer already started is waited for, at most 30 s and never cancelled; past the bound the rollback warns once and that commit runs on to its end. A write after the call, from a task the runtime does not own or stops later (a designed agent's QA run, the task scheduler), can still arm a new timer, as after a normal stop's flush; that is an item on #1820. Before, the rollback skipped the store entirely, so a write in the failed boot left a 5 s timer armed whose commit ran into whatever ran next in the process. Two rollback tests met that commit still running at their leftovers check (the three-boot test's `[finalize_started_event]` case and the every-stop-raises test's `[after]` case); the first failed again on an unchanged tree on 2026-12-01 and reopened #1967. New tests arm the timer in a real failed boot and require the rollback to cancel it, and pin the store call's no-commit, wait and bound behaviour. The failed boot's writes stay on disk uncommitted, and the next commit in that repository stages them. Contract `prompts/bf-985-f3-startup-rollback-knowledge-flush.md`.

**BF-1035 (2026-12-01), #2006 -- the music host client waits for a killed worker to end before it removes the worker's directory.**
```

### Section 6: decisions (`DECISIONS.md`)

**P-12** (`DECISIONS.md`, a new section before BF-1035's)

SEARCH:
```
### BF-1035 -- the music host client waits for a killed worker to end before it removes the worker's directory (2026-12-01, #2006)
```
REPLACE:
```
### #1967 reopen repair -- a startup rollback cancels the knowledge store's armed commit timer and waits a bounded time for a commit already running (2026-12-01, item bf-985 F3 of #1820)

- *Scope.* `src/probos/knowledge/store.py` (`cancel_pending_commit`), `src/probos/startup/shutdown.py` (`_KNOWLEDGE_COMMIT_WAIT_SECONDS`, `_cancel_knowledge_store_commit`, one rollback-only call after the knowledge-store block), and tests in `tests/test_bf960_knowledge_flush_race.py` and `tests/test_issue1419_failed_start_rollback.py`. Contract `prompts/bf-985-f3-startup-rollback-knowledge-flush.md`.
- *What a rollback owes the store.* A rollback tears down a boot that never completed and persists nothing a completed session would, so it does not flush. It must still release what the boot left running. The armed debounce timer is cancelled, so its commit cannot fire into the next boot on the same repository. A commit the timer already started is waited for up to the bound and never cancelled, because cancelling it cannot stop its git child and could leave `index.lock` behind. The failed boot's writes stay on disk, uncommitted, and the next commit stages them.
- *Limits.* The call does not stop a commit past the bound, which ends by itself after `start()` re-raises. It does not stop a later write either: a task the runtime does not own (a designed agent's QA run) or stops after the call (the task scheduler) can still write and arm a new timer, as after a normal stop's `flush()`. Owning and ordering those writers is an item on #1820.
- *The bound.* 30 s, owned by the rollback. It is above a healthy add and commit and above two slow process ends measured on the gate host, and it equals one hung git command's own timeout. Past it the rollback warns and goes on, and the commit finishes by itself.
- *Rejected.*
  - Calling `flush()` in the rollback: it commits the failed boot's writes, which the rollback rule forbids, and two tests pin that rule.
  - Cancelling the running commit: a stale `index.lock`.
  - A longer leftovers settle in the tests: it hides the leak.
  - Clearing the pending messages: no effect, because the store is never used again.
  - A stopped flag that refuses later timers: the late writers are tasks the runtime does not own or stops too late, in both stop paths; their repair is ownership and order, and a flag would add a state to every write.
- *Reversal.* Revert the commit.

### BF-1035 -- the music host client waits for a killed worker to end before it removes the worker's directory (2026-12-01, #2006)
```

**The AD ledger pair** is regenerated, never hand-edited:
1. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`.
2. Run it again with `--check`; it must exit 0.
3. Run `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly`.

Expected to move, all derived:
- the snapshot's `captured_at`, `head` and `subject_count`, and the report row that repeats them;
- the `PROGRESS.md:<line>` references below P-11, shifted by its three lines.

P-11 and P-12 carry no uppercase `AD-`/`BF-` token and none of the ledger's status words (`open`, `closed`, `shipped`, `staged`, `landed`, `deferred`, `postponed`, `retired`, `abandoned`, `withdrawn`, `superseded`; `scripts/gen_ad_ledger.py:113`, `:127-131`). So no ceiling, shipped or unaccounted value may move. Anything else is a hard stop. `docs/development/roadmap.md`: none (no BF number).

## 6. Tests (named) and the focused command

| Test | Property | Kills (section 7) |
|---|---|---|
| `test_cancel_pending_commit_cancels_the_armed_timer_and_commits_nothing[absent]` | the armed timer is cancelled and cleared; no task; the file stays; returns True | S-M1, S-M2, S-M3 |
| `test_cancel_pending_commit_cancels_the_armed_timer_and_commits_nothing[present]` | the same, and the repository has no commit | S-M1, S-M2, S-M3, S-M10 |
| `test_cancel_pending_commit_waits_for_the_commit_the_timer_started_and_never_cancels_it` | returns only after the started commit ended, not cancelled; no commit of its own; no warning | S-M4, S-M5, S-M7 |
| `test_cancel_pending_commit_stops_waiting_at_its_bound_warns_and_leaves_the_commit_running` | past the bound: False, one warning with the count, bound and path; the commit runs on and lands | S-M4, S-M5, S-M6, S-M8, S-M9 |
| `test_cancel_pending_commit_on_an_idle_store_returns_true_at_once` | the empty case | S-M3 |
| `test_a_rollback_cancels_the_knowledge_stores_armed_commit_and_leaves_none_running` | the seam: a real failed boot, a real write, the real rollback cancels the timer; nothing left | S-M1, S-M2, R-M1 |
| `test_a_rollback_makes_no_session_write_and_still_makes_every_release` (P-9's assertion) | the rollback calls the store once and makes no session write | R-M1, R-M5 |
| `test_a_clean_stop_makes_every_session_write_and_the_spies_see_them` (P-8's assertion) | a normal stop never calls it | R-M2 |
| `test_a_rollback_waits_at_most_30_s_for_the_knowledge_stores_commit_in_flight` | the bound handed over is 30.0 | R-M1, R-M3 |
| `test_a_knowledge_store_whose_commit_cancel_raises_is_logged_and_the_rollback_goes_on` | the step guard | R-M1, R-M4 |
| `test_a_rollback_persists_nothing_a_clean_stop_persists_and_drains_the_audit_log_once` (existing, unchanged) | a real rollback never calls `flush` | S-M10, R-M5 |

**Focused command** (the Builder after each milestone; the orchestrator's consolidated check):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf960_knowledge_flush_race.py tests/test_knowledge_store.py tests/test_bf207_shutdown_episodic_integrity.py tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_file_write_census.py tests/test_issue1419_failed_start_rollback.py -q -n 0 -p no:randomly
```
Expected: all pass. The files are:
- `test_knowledge_store.py`, the store's own suite (it touches `_commit_timer` at `:1817-1819` and `_flush_pending` at `:3313-3316`);
- BF-207's source-order pin on "Persist knowledge store artifacts" (`test_bf207_shutdown_episodic_integrity.py:184-210`; that comment is unchanged);
- the two AD-1346 censuses, which list `store.py` and `shutdown.py` (`tests/fixtures/ad1346_effect_census.py:147`, `tests/fixtures/ad1346_file_write_census.py:170`, `:232`). This slice adds no git, file or network call, so their counts stay.

After P-11 and P-12, also run `tests/test_ad1184_ad_ledger.py`. The rollback file runs real boots and takes minutes serially. That is expected.

**Timing marks (corrected in round 2).** A test carries `@pytest.mark.process_timing(reason=...)` (Testing Standards, `docs/development/engineering-principles.md:53`) when its verdict waits for a real git process to end inside a bound the test sets: a `wait_for`, a readiness wait, or `_settle`. The census below covers every test this change adds or edits, and follows each one's path to git by reading the code. Round 1 reasoned from the seam test's debounce alone; that debounce stops a commit, but not the git init that the boot itself runs.

| Test | Real runtime or real git (the path) | Inside a bound the test sets | Marked |
|---|---|---|---|
| F3-1[absent] | real store, no git: `_git_available = False` before the write, so `_ensure_repo` writes `meta.json` and returns (`store.py:1053-1055`) | no process to wait for | no |
| F3-1[present] | real git: the write's `_schedule_commit` (`store.py:1088`) runs `_ensure_repo`'s `--version`, `init` and two `config` (`:1060-1068`), and the test runs `rev-list` | no. The call returns at once (no task was started), and no test wait covers a git process. Each process runs only under `_git_run`'s own per-command `timeout=30` (`:1351`), the product's hang bound. Every git-writing test runs under that bound, and neither the BF-960 file's existing tests nor `tests/test_knowledge_store.py` is marked (section 15). | no |
| F3-2 | real git: `_ensure_repo` as above, then the timer's `add` (held by `_Git`) and `commit` | yes: `wait_for(cancel_pending_commit(...), _TIMEOUT)` (60 s) returns only after that add and commit end | **yes** |
| F3-3 | the same | yes: `_settle` (`asyncio.wait(..., timeout=_TIMEOUT)`, 60 s) must end before `task.done()` and the subject check | **yes** |
| F3-4 | real store, no git: `initialize()` only makes directories (`store.py:132-141`, "Git init on first write, not here"), and nothing writes | its 1.0 s `wait_for` covers no process | no |
| the seam test (P-10) | a real runtime. `make_runtime` with `lifecycle_config`, which leaves `knowledge` at its defaults (`runtime_lifecycle.py:74-99`); P-10 replaces it with a `KnowledgeConfig` that changes only the debounce, so `enabled=True` and `auto_commit=True` (`config_models/knowledge.py:283-286`). The boot builds the store (`cognitive_services.py:576-586`), and its structural phase persists the manifest: `structural_services.py:74` (`persist_manifest_fn`, wired at `runtime.py:3336`) -> `runtime._persist_manifest` (`:6772-6776`) -> `store_manifest` (`store.py:994-998`) -> `_schedule_commit` -> `_ensure_repo`, which runs `--version`, `init` and two `config` | yes: the 60 s readiness wait (`wait_for(failure.reached.wait(), timeout=60)`) covers the whole boot, including those four git processes; the round-2 reviewer's instrumented run saw all four inside it. After that wait the test's own write runs no git (`_ensure_repo` returns at `:1037-1038`), and the 600 s debounce starts no commit | **yes** |
| `test_a_clean_stop_makes_every_session_write_and_the_spies_see_them` (P-8's assertion) | none: a `BareRuntime` with the `SimpleNamespace` store double (`test_issue1419:540-547`); every other service reads `None` (`runtime_lifecycle.py:528-532`) | no wait | no |
| `test_a_rollback_makes_no_session_write_and_still_makes_every_release` (P-9's assertion) | none: the same double | no wait | no |
| `test_a_rollback_waits_at_most_30_s_for_the_knowledge_stores_commit_in_flight` | none: the same double, with `cancel_pending_commit` replaced by a recording coroutine | no wait | no |
| `test_a_knowledge_store_whose_commit_cancel_raises_is_logged_and_the_rollback_goes_on` | none: the same double; the replacement raises | no wait | no |

Three tests are marked: F3-2, F3-3 and the seam test. The rollback file's existing real-boot tests are unmarked at the base: the rollback file has no `process_timing` mark (section 15). Those that boot through the structural phase run the same first write. This slice edits none of them (section 4), so marking them is not part of it.

Nothing that counts moves:
- Collected cases stay 8. A mark changes selection only under `-m`, and neither the focused command nor section 7's selection passes `-m`.
- `tests/test_bf1030_process_timing_marker.py` checks every mark's literal reason and `len(files) >= len(PLACED)` (`:100-112`), so adding the rollback file to the marked files moves no pin.
- `tests/test_ad1391_serial_pass.py` uses its own planted files (`MARKED_FILES`, `:111`), not the repository's census.
- With `--serial-process-timing`, the gate runs the three nodes in its serial pass (`scripts/run_test_gate.py:2520-2524`). This slice's gate runs without that flag (section 9), so they run in its parallel run.

**Checks.** Each collect command must list exactly the ids given and no other:
- `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf960_knowledge_flush_race.py -m process_timing --collect-only -q -n 0 -p no:randomly` lists two ids: `tests/test_bf960_knowledge_flush_race.py::test_cancel_pending_commit_waits_for_the_commit_the_timer_started_and_never_cancels_it` and `tests/test_bf960_knowledge_flush_race.py::test_cancel_pending_commit_stops_waiting_at_its_bound_warns_and_leaves_the_commit_running`.
- `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_issue1419_failed_start_rollback.py -m process_timing --collect-only -q -n 0 -p no:randomly` lists one id: `tests/test_issue1419_failed_start_rollback.py::test_a_rollback_cancels_the_knowledge_stores_armed_commit_and_leaves_none_running`.
- `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_process_timing_marker.py -q -n 0 -p no:randomly` passes. It requires every mark to take only `reason=`, with one non-empty literal string (`:38-48`), and the marks BF-1030 placed to stay placed (`PLACED`, `:109-112`).

## 7. Mutation rows (the campaign of record; the Builder runs it)

**How to run it:**
- Before the campaign, record the sha256 of `store.py`, `shutdown.py` and the two test files.
- Run the baseline (S-M0) first, and abort if it is red.
- Mutate **in place** with a `.mutbak` sibling, restoring in `finally`.
- Use single-line anchors (the tree is CRLF). An anchor that matches other than once is INERT, not killed: say so.
- A timeout banner is INVALID, never SURVIVED.

**Selection, every row:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf960_knowledge_flush_race.py tests/test_issue1419_failed_start_rollback.py -k "cancel_pending_commit or knowledge_store or session_write or persists_nothing" -q -n 0 -p no:randomly
```
It selects the eleven nodes of section 6's table (five in the store file, six in the rollback file). Check the summary's count against that list once at S-M0.

**Reruns.** A repair round that changes a file reruns the rows that touch it. A change confined to docstrings and comments, proven by comparing each file's AST with docstrings removed, reruns none.
- **Which rows rerun is decided from section 6's test-to-row table (its "Kills" column), not from this section's "Killed by" column** (amended in C0d, round 3). A row reruns when any test that table maps to it is in a changed test file, or when its anchor is in a changed source file. The "Killed by" column states the killers each row must show at least; it is not the source of a rerun list. The round-2 list was built from that column and left out S-M10 (section 17, round 3).

**Round-1 repair: what reruns.**
- `store.py` (P-1): unchanged, same blob as the round-1 candidate.
- `shutdown.py` (P-3 docstring, P-4 comment): docstrings and comments only. Prove it by comparing the AST with docstrings removed between the round-1 candidate's blob and the repaired one; equal means no R row reruns. Every row's anchor is unchanged and still occurs once (none sits in the reworded text).
- `tests/test_bf960_knowledge_flush_race.py` (P-5): two decorators added, so the rows whose killing test is in that file rerun: **S-M1 to S-M10**, with the selection narrowed to that file, `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf960_knowledge_flush_race.py -k cancel_pending_commit -q -n 0 -p no:randomly` (5 nodes at S-M0). Each row must be killed by the store-file tests its row names.
- **R-M1 to R-M5 and C-1: no rerun.** Their killing tests are in the rollback file, which is unchanged, and `shutdown.py` is AST-equal.

**Round-2 repair: what reruns.**
- Only `tests/test_issue1419_failed_start_rollback.py` changes, by P-10's decorator. `store.py`, `shutdown.py` and the store test file keep the round-2 candidate's blobs.
- Under the rule, every row that section 6's table maps to a test in that file reruns, with the selection narrowed to the file. The rows are S-M1, S-M2, S-M10 and R-M1 to R-M5: S-M1 and S-M2 map to the seam test, S-M10 to `test_a_rollback_persists_nothing_a_clean_stop_persists_and_drains_the_audit_log_once`, and each of R-M1 to R-M5 to at least one rollback-file test (section 6, the rollback file's six rows). Run S-M0 first, then each row, with:
  ```
  d:/ProbOS/.venv/Scripts/pytest.exe tests/test_issue1419_failed_start_rollback.py -k "cancel_pending_commit or knowledge_store or session_write or persists_nothing" -q -n 0 -p no:randomly
  ```
- At S-M0 this command selects the rollback file's six nodes from section 6's table, and all of them pass. Each row must fail at least the rollback-file tests its row names; for S-M1 and S-M2 that is the seam test, and for S-M10 it is `test_a_rollback_persists_nothing_...` (its `flush` spy reports `{'knowledge_store.flush'}`).
- C-1 reruns as its row says (S-M1, then the two record nodes by its `-k`) and is expected to survive. It runs nodes of the changed file.
- **S-M3 to S-M9: no rerun.** Section 6's table maps each of them only to store-file tests, and the store test file has not changed since round 2's store-row rerun (f3-campaign-2) killed S-M1 to S-M10 on it.
- Every row's anchor is in `store.py` or `shutdown.py`, which do not change, so each still occurs once.

| Row | Mutant (single-line anchor -> replacement) | Killed by (at least) |
|---|---|---|
| S-M0 | none | all pass |
| S-M1 | `timer.cancel()  # bf-985 F3: the armed commit never fires, and nothing commits instead` -> `pass` | F3-1 (both), the seam test |
| S-M2 | `timer, self._commit_timer = self._commit_timer, None` -> `timer = self._commit_timer` | F3-1 (both: `_commit_timer is None`), the seam test |
| S-M3 | `return True  # bf-985 F3: no commit was started, so none is left running` -> `return False` | F3-1 (both), F3-4 |
| S-M4 | the `await asyncio.wait(started, timeout=timeout_seconds)` line -> `still_running = set()` (no wait) | F3-2 (`task.done()`), F3-3 (returns True, no warning) |
| S-M5 | the same line -> `[t.cancel() for t in started]; _, still_running = await asyncio.wait(started, timeout=timeout_seconds)` | F3-2 (`not task.cancelled()`, no commit lands), F3-3 (returns True) |
| S-M6 | in the same line `timeout=timeout_seconds` -> `timeout=None` | F3-3 (the 10 s `wait_for` raises `TimeoutError`) |
| S-M7 | `return True  # bf-985 F3: every commit the timer started has ended` -> `return False` | F3-2 |
| S-M8 | `return False  # bf-985 F3: past the bound the commits run on` -> `return True` | F3-3 |
| S-M9 | `"Knowledge store at %s: %d debounced commit(s) still running after %g s; "` -> `"Knowledge store at %s: %d commit(s) left after %g s; "` | F3-3 |
| S-M10 | `started = {task for task in self._commit_tasks if not task.done()}` -> `started = {task for task in self._commit_tasks if not task.done()} if await self.flush() is None else set()` (the call commits) | F3-1[present] (`rev-list` count 1), F3-2 (a `Shutdown flush` subject), `test_a_rollback_persists_nothing_...` (its `flush` spy: `{'knowledge_store.flush'}`) |
| R-M1 | `await _cancel_knowledge_store_commit(runtime, steps)` -> `pass` | the seam test, P-9's count, the 30 s test, the raising test |
| R-M2 | `if rollback:  # bf-985 F3: only a rollback skips flush(), so only it cancels` -> `if True:` | the clean-stop test (P-8) |
| R-M3 | `_KNOWLEDGE_COMMIT_WAIT_SECONDS: float = 30.0` -> `_KNOWLEDGE_COMMIT_WAIT_SECONDS: float = 5.0` | the 30 s test |
| R-M4 | `with steps("knowledge store commit cancel", store):` -> `with contextlib.nullcontext():` | the raising test (the error leaves `shutdown`) |
| R-M5 | `await store.cancel_pending_commit(timeout_seconds=_KNOWLEDGE_COMMIT_WAIT_SECONDS)` -> `await store.flush()` | P-9's rollback double (`knowledge_store.flush` is a session write), `test_a_rollback_persists_nothing_...` (its `flush` spy) |
| C-1 (control) | S-M1, then run only the two record nodes: `-k "every_component_that_can_stop_raises and after or real_session_leaves_the_next_boot and finalize_started_event"` | **expected to survive (both pass).** The existing checks cannot see an armed timer, which is why the seam test exists. Restore after. |

## 8. The proof

The rate, about 1 in 267 gate manifests, rules out a statistical proof. The proof is:
1. **Deterministic.** The seam test (P-10) and F3-1 to F3-4 fail on the base (section 5) and pass on the candidate.
2. **Discriminating.** Section 7's campaign kills every row, and the control C-1 survives.
3. **The record nodes pass.** The two record nodes pass in the focused command and in the broad gate.

**A churn run (BF-1035's `churn.py` load) is not required, and is not part of acceptance.**
- A run under load adds evidence only against a base it reproduces on, and none exists: the item records six serial passes on the failing heads and their base, and 7 of 8 window runs passed the node.
- BF-1035's lesson was a premise that rested on the light case. Here no premise rests on load:
  - the timer is cancelled whatever the timing;
  - a started commit is waited for up to a bound that a commit only exceeds when it is hung;
  - the attribution rests on the `[after]` case, which boots one runtime (section 1).
- If a later gate fails a record node again, the next step is a base reproduction under churn, not a rerun.

## 9. Gate and completion

1. **Broad gate.** After commit 2 and a merge of `main` if it moved:
   - Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label bf-985-f3`, then `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-985-f3 --receipt logs/gates/bf-985-f3.receipt.json`.
   - Run it unflagged, at the wrapper's default 12 workers (no `--workers`; `.github/agents/orchestrator.agent.md:162`, Gate workers).
2. **Measure after the gate** (from `logs/gates/<stem>.*`):
   - (a) The receipt is green: `Gate exit=0`.
   - (b) Each of these three node ids, searched with `grep -c -F "<nodeid>" logs/gates/<stem>.passed.jsonl`, prints `1`:
     - `tests/test_issue1419_failed_start_rollback.py::test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start[finalize_started_event]`
     - `tests/test_issue1419_failed_start_rollback.py::test_a_real_boot_is_rolled_back_when_every_component_that_can_stop_raises[after]`
     - `tests/test_issue1419_failed_start_rollback.py::test_a_rollback_cancels_the_knowledge_stores_armed_commit_and_leaves_none_running`
   - (c) `grep -c "KnowledgeStore._flush_pending" logs/gates/<stem>.log` prints `0`.
3. **How this gate counts.** It runs before F3 merges, so its tested tree does not descend from F3's merge commit. It does not count toward the new window, and the old window is already closed. It is F3's receipt and nothing else.
   - A red on a listed node is triaged under the watch rule. A red on either record node is a hard stop for the Architect, because the repair would be wrong.
   - **The new window's first run** is the first canonical full-suite gate, from any lane, whose tested tree contains F3's merge commit. Count it with `files\audit\watch_count.py <F3 merge commit, 40 hex>`.
4. **Push** one PR. Title: `A startup rollback cancels the knowledge store's armed commit timer (Refs #1967)`. Body: `Refs #1967` and `Refs #1820`, with no release word in its title, body or commits. Merge it with a merge commit, never a squash or rebase, so that `<R8>` holds on `main` (main merges this way: `6df942d8` has two parents).

## 10. The record: commit 2 (the orchestrator applies it; no redraft)

**When:** after commit 1 and its review, before the gate.
**Subject:** `the flake record names the repair of the two rollback leftover-task entries (Refs #1967)`.
**Body:** names item bf-985 F3 of #1820.
**Precondition:** the record's blob is `4642e0a7` (header). Otherwise stop and ask the Architect; do not adapt the hunks.

**Placeholders:**
- `<R8>`: the first 8 hex of commit 1 (section 3 step 4).
- `<C>`: the id of the reopen comment on #1967.
- `<N>`: the run at which the window from `efc50d4b` closed, from `watch_count.py`. The ruling expects 9.
- `<D>`: the date of commit 2, YYYY-MM-DD.
- `<FAILED>` and `<PASSED>`: the full paths of the two C1 manifests:
  - `<FAILED>` is `.../logs/gates/20261201T193110.452035Z-bf-1008-c1-60ecef5548d1-p20880-90272051.json`;
  - `<PASSED>` is the rerun's manifest. Its `<stem>.passed.jsonl` and the failed run's `<stem>.failures.jsonl` must sit beside them.

**Step 1: the pair, written by the tool, not by hand** (it takes `started_at`, heads, workers and the failure text from the manifests):
```
d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --write <FAILED> <PASSED>
```
Expected output (`scripts/gate_flake_record.py:404-417`, `:444-449`):
```
gate flake record: 2 run(s) with a tested tree, 0 skipped, 0 unreadable; 1 new pair(s)
LISTED (open) tests/test_issue1419_failed_start_rollback.py::test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start[finalize_started_event] tree=ea4a993a6b2da34cdadff0cfde0285a9ec8534dd failed=20261201T193110.452035Z-bf-1008-c1-60ecef5548d1-p20880-90272051.json passed=<the rerun's manifest name>
wrote 1 pair(s) to <the record's path>
```
Exit 0. Any other output is a stop. `--write` appends the pair to that entry's `evidence` and rewrites the file in the writer's format (`:446-448`), which the record already is (`tests/test_bf1030_flake_record.py:342`).

**Step 2: P-13 to P-17 by hand. Step 3: P-18.**

### Section 7: the record (`docs/development/gate-flake-record.json`)

**P-13** (`docs/development/gate-flake-record.json`, the `[finalize_started_event]` entry)

SEARCH:
```
      "nodeid": "tests/test_issue1419_failed_start_rollback.py::test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start[finalize_started_event]",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1820,
      "mechanism": "A leftover KnowledgeStore._flush_pending task at the last assertion (tasks: ['Task-26889 <KnowledgeStore._flush_pending>'], 3 workers, 2026-11-21): a startup rollback skips the knowledge store's flush, so a debounce timer armed in the failed boot can still be running when the leftovers check looks. Item bf-985 F3 of #1820 (first recorded 2026-11-19) owns it.",
```
REPLACE:
```
      "nodeid": "tests/test_issue1419_failed_start_rollback.py::test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start[finalize_started_event]",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "<R8>"
      ],
      "issue": 1820,
      "mechanism": "A leftover KnowledgeStore._flush_pending task at the last assertion (tasks: ['Task-26889 <KnowledgeStore._flush_pending>'], 3 workers, 2026-11-21): a startup rollback skips the knowledge store's flush, so a debounce timer armed in the failed boot can still be running when the leftovers check looks. Item bf-985 F3 of #1820 (first recorded 2026-11-19) owns it. It failed again on 2026-12-01 on tree ea4a993a (bf-1008-c1, 12 workers, Task-28146) and passed in the rerun of the same commit; that pair reopened #1967 (comment <C>). <R8> (item bf-985 F3 of #1820) makes a startup rollback cancel the store's armed debounce timer without committing and wait, at most 30 s and never cancelling, for a commit the timer already started; a test arms the timer in a real failed boot and requires the rollback to cancel it.",
```

**P-14** (`docs/development/gate-flake-record.json`, the `[after]` entry)

SEARCH:
```
      "nodeid": "tests/test_issue1419_failed_start_rollback.py::test_a_real_boot_is_rolled_back_when_every_component_that_can_stop_raises[after]",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1820,
      "mechanism": "A leftover KnowledgeStore._flush_pending task at the rollback's leftovers check (tasks: ['Task-17105 <KnowledgeStore._flush_pending>'], 12 workers, ad-1378-s0 run 2, 2026-11-30): the mechanism of the [finalize_started_event] entry. A startup rollback skips the knowledge store's flush, so a debounce timer armed in the failed boot can still be running when the leftovers check looks. Item bf-985 F3 of #1820 owns it; this recurrence is recorded on #1820 (comment 7283119698).",
```
REPLACE:
```
      "nodeid": "tests/test_issue1419_failed_start_rollback.py::test_a_real_boot_is_rolled_back_when_every_component_that_can_stop_raises[after]",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "<R8>"
      ],
      "issue": 1820,
      "mechanism": "A leftover KnowledgeStore._flush_pending task at the rollback's leftovers check (tasks: ['Task-17105 <KnowledgeStore._flush_pending>'], 12 workers, ad-1378-s0 run 2, 2026-11-30): the mechanism of the [finalize_started_event] entry. A startup rollback skips the knowledge store's flush, so a debounce timer armed in the failed boot can still be running when the leftovers check looks. Item bf-985 F3 of #1820 owns it; this recurrence is recorded on #1820 (comment 7283119698). This test boots one runtime, so the task was the failed boot's own store's. <R8> (item bf-985 F3 of #1820) makes a startup rollback cancel the store's armed debounce timer without committing and wait, at most 30 s and never cancelling, for a commit the timer already started.",
```

**P-15** (`docs/development/gate-flake-record.json`, the window is closed until F3 merges)

SEARCH:
```
    "after_commit": "efc50d4b9f2763f19658115c07fcd9adf2a2bd86",
```
REPLACE:
```
    "after_commit": null,
```

**P-16** (`docs/development/gate-flake-record.json`, the ended window, inside `watch.rule`)

SEARCH:
```
Windows so far: 53fb5cfd (BF-1030), closed 2026-11-30 by the CI-shard shutdown-dump test (#1967 comment 7283117746).
```
REPLACE:
```
Windows so far: 53fb5cfd (BF-1030), closed 2026-11-30 by the CI-shard shutdown-dump test (#1967 comment 7283117746); efc50d4b (BF-1030 S3, #1997), closed 2026-12-01 at run <N> of 20 by the [finalize_started_event] case of the three-boot rollback test, a listed class R entry whose mechanism names no input, so no probe exemption applied (#1967 comment <C>).
```

**P-17** (`docs/development/gate-flake-record.json`, only if `<D>` is not the date already there)

SEARCH:
```
  "last_reviewed": "2026-12-01",
```
REPLACE:
```
  "last_reviewed": "<D>",
```

### Section 8: the record's pin (`tests/test_bf1030_flake_record.py`)

**P-18** (`tests/test_bf1030_flake_record.py`, one more pair)

SEARCH:
```
    assert len(entries) == 25 and sum(len(entry["evidence"]) for entry in entries) == 31
```
REPLACE:
```
    assert len(entries) == 25 and sum(len(entry["evidence"]) for entry in entries) == 32
```

**Checks before commit 2:**
- `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --check <FAILED> <PASSED>`: prints `...; 0 new pair(s)` and exits 0.
- `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py -q -n 0 -p no:randomly`: all pass.

**Validity:**
- class A unmarked implies `fixed` (`scripts/gate_flake_record.py:146-151`);
- class A needs a non-empty `repaired_by` (`:155-159`);
- `after_commit` may be null (`:183-185`).

**Ledger:** commit 2 has no `PROGRESS.md` or `DECISIONS.md` hunk. Run `scripts/gen_ad_ledger.py --check` once anyway (exit 0 expected; the ruling asks for the ledger step with every record edit). If it reports drift, regenerate and include the pair in commit 2.

**What this PR records, and what the next one does:**

| Item | F3's PR (commit 2) | The next PR that lands the record |
|---|---|---|
| `[finalize_started_event]` evidence pair (tree `ea4a993a`) | added by `--write` | none |
| both entries: status, class, `repaired_by`, mechanism | `fixed`, `A`, `["<R8>"]`, a sentence appended | none |
| `watch.after_commit` | `null` (the window is closed until the repair merges) | **F3's merge commit, 40 hex** (`_OBJECT_ID` refuses a short id, `gate_flake_record.py:45`); this is the only F3 item it carries |
| "Windows so far" | the `efc50d4b` window, closed at run `<N>` | none |
| `last_reviewed` | `<D>` if it differs | its own date |
| pin test | 31 -> 32 | its own counts |
| `PROGRESS.md`, `DECISIONS.md`, ledger pair | in commit 1 | its own |

The orchestrator records the next PR's duty as an unticked item in #1968's status comment, so that whichever PR lands the record first after F3's merge (B3's, by the plan) writes it. The window counts from F3's merge commit whether or not the record says so yet (`watch.rule`: "the orchestrator counts the new window from that merge commit").

## 11. Diff Reviewer: properties to verify

- **(a) No commit in a rollback.** `cancel_pending_commit` calls none of `_git_commit`, `_take_pending`, `flush` or `_flush_pending`, and does not touch `_pending_messages`. The rollback path calls nothing else on the store.
- **(b) Wait, never cancel.** A started debounce task is waited for with `asyncio.wait(..., timeout=timeout_seconds)` and is never cancelled. Past the bound there is one warning and a return of False, and the tasks stay referenced in `_commit_tasks` (done callback `store.py:1122-1124`).
- **(c) Rollback only.** The call runs under `if rollback:`. The normal-stop branch of the knowledge-store block is byte-identical. The helper is outside `shutdown()`, so the step census (`test_issue1419:1373-1399`) and the parametrized step tests (`:1459-1503`) are unchanged. The guard passes the store as its component.
- **(d) Position.** The call comes after the knowledge-store block and before the mesh stops (`shutdown.py:2139`), the same point as `flush()` in a normal stop. The writers that can still run after it (two unowned QA tasks and the task scheduler) are enumerated in section 16, blind spot 1, and recorded on #1820; none is new.
- **(e) The tests.** Each new test fails on the base (section 5). The seam test uses a 600 s debounce, so no commit starts and no timing reaches its assertions after the rollback. Its readiness wait does cover real git, so it is marked (h). Nothing sleeps except the existing `_RELEASE_AFTER` `call_later` pattern. The BF-960 file's hermetic-git fixture covers the new store tests.
- **(f) The record (commit 2).** The record loads as JSON and is in the writer's format. Only P-13 to P-17 and the one pair change it. The pin is 32.
- **(g) What the text promises.** The docstrings, comments, `PROGRESS.md` and `DECISIONS.md` say the timer is cancelled and a started commit is waited for, at most 30 s and never cancelled, and they name the later writers; none promises that no commit runs after the call.
- **(h) Timing marks.** F3-2, F3-3 and the seam test carry `process_timing` with a literal reason. Section 6's census gives every added or edited test's path to git, and the reason each of the others is unmarked.

**Consumers that must accept it:**
- `rollback_failed_start` (`rollback.py:97-100`);
- `_RollbackSteps` (`shutdown.py:620-837`);
- the step census and component census tests (`test_issue1419:1373-1426`);
- BF-207's source-order test;
- BF-960's tests;
- `scripts/gate_flake_record.py --check` and `tests/test_bf1030_flake_record.py`;
- the watch counting.

## 12. What this does NOT change

- `flush()`, `_schedule_commit`, `_on_commit_timer`, `_flush_pending`, `_git_run`, or the normal stop's knowledge-store block.
- BF-882's rule: a rollback persists nothing, and both pins of it stay.
- `rollback.py`, `tests/fixtures/runtime_lifecycle.py` and `leftovers()`, which is not taught to see timers.
- The other `not rollback` guards. The finding is in section 15, recorded and not acted on here.
- `RecordsStore`: its `commit_debounce_seconds` is not read by any timer (section 15).
- The writers that can reach the store after the call: the untracked `create_task`s at `proactive.py:1030`, `runtime.py:6045` and `routers/chat.py:1718`, and the task scheduler's late stop (`shutdown.py:2263-2266`) (section 16, blind spot 1).
- Configuration and standing orders.

## 13. Acceptance criteria and ticks

1. P-1 to P-12 each match once at the base. The ledger regenerates, `--check` exits 0, and `tests/test_ad1184_ad_ledger.py` passes.
2. The focused command passes, and section 6's three timing-mark checks print what it states (section 6).
3. Section 7's campaign: S-M1 to S-M10 and R-M1 to R-M5 are killed in one run, and C-1 survives. After the round-1 repair, the rerun section 7 names (S-M1 to S-M10 on the store file) kills every row, and the `shutdown.py` AST comparison is equal. After the round-2 repair, the rerun section 7 names (S-M1, S-M2, S-M10 and R-M1 to R-M5 on the rollback file) kills every row, and C-1 survives.
4. Commit 2 is applied: the `--write` output is as in section 10, `--check` prints `0 new pair(s)` and exits 0, and `tests/test_bf1030_flake_record.py` passes.
5. The record's state, checked with this command:
   ```
   d:/ProbOS/.venv/Scripts/python.exe -c "import json;r=json.load(open('docs/development/gate-flake-record.json',encoding='utf-8'));e={x['nodeid'].split('::')[1]:x for x in r['entries']};print(r['watch']['after_commit'],[(e[k]['status'],e[k]['class'],len(e[k]['evidence'])) for k in ('test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start[finalize_started_event]','test_a_real_boot_is_rolled_back_when_every_component_that_can_stop_raises[after]')])"
   ```
   It prints `None [('fixed', 'A', 2), ('fixed', 'A', 1)]`.
6. The broad gate is green, and section 9 step 2's measurements are as stated.
7. Section 11's properties hold.
8. **After the merge, on #1820:** tick F3 by replacing `- [ ] **bf-985 F3 ` with `- [x] **bf-985 F3 ` in the body. Add one sub-bullet: "**Repaired:** `<R8>` (merge `<merge>`), as the repair of #1967's reopen; contract `prompts/bf-985-f3-startup-rollback-knowledge-flush.md`." Then check:
   - `gh issue view 1820 --json body --jq ".body | contains(\"- [x] **bf-985 F3 \")"` prints `true`;
   - the same with `- [ ] **bf-985 F3 ` prints `false`;
   - `gh issue view 1820 --json state --jq .state` prints `OPEN`, because #1820 keeps its other items.
9. **After the merge, on #1967**, a comment naming:
   - F3's merge commit in full;
   - that the new window opens at it, 0 of 20;
   - that the next PR that lands the record writes it into `watch.after_commit`;
   - the gate's measurements (section 9 step 2).

   Check: `gh issue view 1967 --json comments --jq ".comments[-1].body | contains(\"<merge, 40 hex>\")"` prints `true`.
10. **After the next record-landing PR merges:** `git show origin/main:docs/development/gate-flake-record.json` contains `"after_commit": "<F3 merge, 40 hex>",`. Check it with `| grep -c -F`, which prints `1`.
11. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-01, at `6df942d8`)

| Claim | Command | Hit |
|---|---|---|
| blobs, tree, line endings | `git rev-parse HEAD HEAD^{tree} HEAD:<file>`; `git ls-files --eol` | as in the header; all `i/lf w/crlf` |
| the timer and the tasks | grep `_commit_timer\|_commit_tasks` in `store.py` | `:119`, `:125`; arm `:1095-1103`; fire `:1117-1120`; done `:1124`; flush `:1306-1310` |
| `_schedule_commit`, `_on_commit_timer`, `_flush_pending`, `_git_commit`, `flush`, `_git_run` | read `store.py:1072-1353` | as cited in section 1; `timeout=30` at `:1351` |
| the debounce default | read `config_models/knowledge.py:280-289` | `auto_commit = True`, `commit_debounce_seconds = 5.0` |
| the store's repository per data dir | read `startup/cognitive_services.py:574-609` | `data_dir / "knowledge"` `:583` |
| the guarded block and its place | read `shutdown.py:2092-2147` | `if runtime._knowledge_store and not rollback:` `:2116`; `flush()` `:2135`; warning `:2137`; mesh stops `:2139` |
| the rollback | read `rollback.py:40-136` | decorator catches `BaseException` `:58-60`; `shutdown(..., rollback=True)` `:97-100`; `_start_failed` refuses a restart `:52-53` |
| the step guard and the rollback-only helper precedent | read `shutdown.py:620-737`, `:840-862`, `:2092-2095` | `steps(...)`; `_quiesce_surviving_agents` under `if rollback:` |
| the bound's neighbour | read `shutdown.py:43-49` | `_LAST_RESORT_SECONDS: float = 5.0` |
| `leftovers()` lists tasks, threads, connections | read `runtime_lifecycle.py:263-281` | as cited; settle 0.5 s |
| `lifecycle_config` leaves knowledge at defaults | read `runtime_lifecycle.py:74-99` | no `knowledge=` |
| the injection, `on_fire`, `block` | read `runtime_lifecycle.py:291-398` | `finalize_started_event` wraps `event_log.log` `:389-397`; `block` parks `:318-319` |
| the cancel-a-parked-start precedent | grep `block=True` in the rollback test file | `:1059-1068` |
| the two record nodes | read the rollback test file `:2513-2535`, `:2566-2600` | as cited |
| the rollback pins of the store | read `:511-613`, `:2667-2751` | the double `:540-547`; `_SESSION_WRITES` holds `knowledge_store.flush` `:582`; the spies wrap `flush` `:2695-2700` |
| the step census | read `:1373-1503` | parses `shutdown()` only `:1375`; `_ALL_STEPS` `:1208`; the without-rollback parametrization `:1478-1487` |
| BF-207's source pin | grep `Persist knowledge store artifacts` in tests | `test_bf207_shutdown_episodic_integrity.py:191`, `:205` |
| the BF-960 test helpers | read `test_bf960_knowledge_flush_race.py:1-200`, `:442-529` | `_store`, `_Git`, `_live_commits`, `_settle`, `_store_warnings`, `_hermetic_git` (autouse), `_RELEASE_AFTER` |
| `asyncio_mode` | grep `pyproject.toml` | `asyncio_mode = "auto"` `:181` |
| the record entries and the watch | read the record `:1-16`, `:757-812`; grep `Windows so far` | as in P-13 to P-16; `after_commit` `efc50d4b` `:14` |
| the record tool | read `scripts/gate_flake_record.py:1-22`, `:94-188`, `:326-450` | `--write` with manifests adds a pair to a listed entry; validity rules |
| the pin | read `tests/test_bf1030_flake_record.py:336-346` | 25 entries, 31 pairs, the writer's format |
| `efc50d4b` | `git log -1 efc50d4b` | `Merge pull request #1997 ... bf-1008-f5-bf-1030-s3` |
| merge commits on `main` | `git log -3 --format="%H %P %s"` | `6df942d8` has two parents |
| the ledger's token and status words | read `scripts/gen_ad_ledger.py:113-131` | `\b(AD\|BF)-(\d{1,5})`; status words case-insensitive |
| tracker anchors | grep `^\*\*BF-1035 (2026-12-01)` in `PROGRESS.md`; `^### BF-1035 --` in `DECISIONS.md` | `PROGRESS.md:10`, `DECISIONS.md:25`, once each |
| gate workers | read `.github/agents/orchestrator.agent.md:162` | default 12, no `--workers` |
| Captain conditions | read `.github/agents/orchestrator.agent.md:144-151` | none applies (section 2) |
| #1820, #1967 | `gh issue view 1820`, `gh issue view 1967` | both `OPEN`; #1820's body contains `- [ ] **bf-985 F3 ` |
| round 1: `store_cooldowns` arms no timer | read `store.py:918-923`, `:1590-1599` | `_write_json` only, no `_schedule_commit`; `_write_json` writes in an executor and schedules nothing |
| round 1: the QA run's write arms a timer | read `store.py:969-973`; `runtime.py:6977`, `:7008` | `store_qa_report` calls `_schedule_commit` `:973`; `_run_qa_for_designed_agent` calls it |
| round 1: the QA tasks are discarded | read `runtime.py:6043-6047`, `routers/chat.py:1716-1718` | `asyncio.create_task(...)` with the result unused, in both |
| round 1: the task scheduler runs NL and stops after the call | grep `task_scheduler` in `shutdown.py`; read `cognitive/task_scheduler.py:108-147`, `startup/dreaming.py:312-325` | stop `:2263-2266`; loop task `:113` awaits `process_fn` `:147`; the boot schedules only the scout scan, 60 s delay, when a scout channel is set |
| round 1: owned writers stop before the call | read `shutdown.py:1101-1110`, `:1406-1427`, `:1522-1526`, `:1647`, `:1803` | periodic flush task cancelled and awaited; `_background_tasks` swept; workflow cron, proactive loop, persistent task store stopped |
| round 1: front ends start after a completed boot | read `__main__.py:873-933` | boot `:873`, `create_app` `:879`, channel adapters `:893-926` |
| round 1: the timing marker and its consumers | read `engineering-principles.md:53`; `tests/test_bf1030_process_timing_marker.py:88-112`; grep `MARKED_FILES` in `tests/test_ad1391_serial_pass.py` | literal reason required; `>=` count and `PLACED` subset; planted `:111` |
| round 2: the boot's path to git | read `structural_services.py:73-74`, `runtime.py:3336`, `:6772-6776`, `store.py:994-998`, `:1031-1070`, `:1086-1088`, `:1340-1353`; `config_models/knowledge.py:283-286` | `await persist_manifest_fn()` `:74`; `persist_manifest_fn=self._persist_manifest` `:3336`; `store_manifest` -> `_schedule_commit` `:998`; `_ensure_repo` runs `--version`, `init`, two `config` `:1060-1068`; early return when initialised `:1037-1038`; `timeout=30` `:1351`; `enabled`, `auto_commit` default True |
| round 2: the store tests' git use | read `store.py:132-141`, `:1053-1055`; `test_bf960_knowledge_flush_race.py:30-36`, `:43-67`, `:90-94` | `initialize()` makes directories only; no git when `_git_available` is False; `_TIMEOUT = 60.0`; `_store` sets `auto_commit=True`; `_settle` waits with `timeout=_TIMEOUT` |
| round 2: the rollback doubles | read `test_issue1419:511-613`; `runtime_lifecycle.py:525-564` | `BareRuntime` with the `SimpleNamespace` store; unknown names read `None` |
| round 2: the marker guard | read `tests/test_bf1030_process_timing_marker.py:38-48`, `:100-112` | only `reason=`, one non-empty literal; `PLACED <= found` |

**Each SEARCH occurs exactly once at `6df942d8`:**
- P-1: `self._flushing = False` occurs only at `store.py:1338`, followed by `_git_run`'s def.
- P-2: `_LAST_RESORT_SECONDS: float = 5.0` occurs only at `:49`.
- P-3: `async def _stop_pools_and_drain_intent_bus(` occurs only at `:865`.
- P-4: `Knowledge store shutdown persistence failed` occurs only at `:2137`.
- P-5: the premise message occurs only at `test_bf960:529`.
- P-6: the rollback test file's `from probos.config import ...` line is at `:89`, once.
- P-7: `flush=_async_recording(calls, "knowledge_store.flush")` occurs at `:546`, once.
- P-8: `_SESSION_WRITES <=` occurs at `:598`, once.
- P-9: `not _SESSION_WRITES &` occurs at `:610`, once.
- P-10: `a day old if the stamp had not been refreshed` occurs at `:2596`, once.
- P-11 and P-12: the anchor counts are given above.
- P-13 and P-14: each nodeid occurs once (`:757`, `:786`).
- P-15: `:14`. P-16: once, at line 16. P-17: `:3`. P-18: `:343`.

## 15. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| `KnowledgeStore.flush` has one production caller | grep `\.flush\(\)` in `src/` | `shutdown.py:2135`; the other hits are file or pipe handles (`file_writer.py:193`, `host_client.py:222`, `warm_boot.py:147`, ...) and `substrate/telemetry.py:131` (`self.flush()`) | yes |
| nothing else in a rollback touches the store | grep `_knowledge_store` in `src/probos/startup/` | `shutdown.py:1641` (`not rollback`), `:2116` (`not rollback`); `finalize.py` wiring only | yes |
| the new names do not exist yet | grep `cancel_pending_commit\|_cancel_knowledge_store_commit\|_KNOWLEDGE_COMMIT_WAIT_SECONDS\|knowledge store commit cancel` in `src/`, `tests/` | none | yes |
| no other store arms a commit timer | grep `call_later\(` in `src/probos`; grep `commit_debounce_seconds` outside `config_models/` | `call_later` at `recreation/turns.py:70`, `ward_room_router.py:388`, `store.py:1100`; the debounce is read only at `store.py:1101` (RecordsStore's own field is unread) | yes |
| the other `not rollback` guards skip a write or a marker, not a release | grep `rollback` in `shutdown.py`, read each | `:952` re-entry; `:1016` session record; `:1048` not started; `:1067` stasis announcement; `:1231` consolidation and marker; `:1450` integrity marker; `:1641` cooldown write (the loop's stop `:1646` runs); `:1655` Night Orders `expire()` (synchronous, `watch_rotation.py:379`); `:2050` working-memory freeze (the store's stop `:2159` runs); `:2116` this block | yes: only `:2116` skips a release (`flush()`'s timer cancel and task wait) |
| no in-process restart in `src/` | grep `ProbOSRuntime\(` and `runtime\.start\(` in `src/probos` | `__main__.py:695` and `:712` only, not in a loop | yes |
| no test pins the rollback's skipping of the store by source | grep `_knowledge_store and not rollback\|Knowledge store shutdown persistence` in `tests/` | none; behaviour pins at `test_issue1419:602-613`, `:2721-2751` stay valid | yes |
| no other rollback test sets a knowledge store | grep `rollback=True\|_knowledge_store` in `rollback_child.py`, `test_ad1240_*`, `test_ad1326_*` | `rollback=True` only; `BareRuntime` reads unknown names as None (`runtime_lifecycle.py:525-535`), so the helper returns | yes |
| the rollback test file has no `KnowledgeConfig` or timer use yet | grep `KnowledgeConfig\|_commit_timer\|_commit_tasks` there | none | yes |
| no architecture doc states the rollback's store behaviour | grep `rollback.{0,80}knowledge` in `docs/` | `getting-started/shell.md:68` (`/rollback` of an artifact, unrelated) and the record | yes |
| round 1: the store's direct writers in `src/` | grep `_knowledge_store\.(store_\|remove_\|quarantine\|clear_)`, `\.store_(episode\|agent\|trust_snapshot\|routing_weights)\(`, `\.(remove_skill\|quarantine_skill\|clear_skill_quarantine\|store_qa_report\|store_workflows\|store_manifest\|store_skill)\(` | `dream_adapter.py:327`, `:334`; `proactive.py:1030`; `runtime.py:6051`, `:6225`, `:6776`, `:6962`, `:7008`; `routers/chat.py:1603`; `self_mod_manager.py:135`; `warm_boot.py:397`, `:416`, `:466`, `:535`; `shutdown.py:1643`, `:2119-2131` (`image_gen_dispatch.py:99` is episodic memory) | yes: section 16, blind spot 1 places each |
| round 1: the tasks that reach them | grep `create_task\|ensure_future` in `runtime.py`, `routers/chat.py`, `proactive.py`; grep `process_natural_language` callers and injections in `src/` | discarded: `proactive.py:1030`, `runtime.py:6045`, `routers/chat.py:1718`; owned: `dreaming.py:328`/`finalize.py:6391`, `workflow_cron.py:108`, `task_scheduler.py:113`, `persistent_task_store` (`communication.py:356-363`), `track_task` (`routers/chat.py:1448`, `api.py:218-226`) | yes |
| round 1: no committed test pins the marked-node count or the marked files | grep `process_timing` in `tests/` (12 files) and `test_bf960_knowledge_flush_race` in `*.py`, `*.json`, `*.toml` | the marker test's `>=` and `PLACED` subset; the serial-pass test's planted files; no file names the BF-960 test file | yes |
| round 2: neither test file nor `tests/test_knowledge_store.py` carries a `process_timing` mark at the base | grep `process_timing` in `tests/` (files) | 12 files: `test_gate_timing`, `test_bf893_process_tree`, `test_bf874_dm_callsign_and_fail_closed`, `test_bf1030_process_timing_marker`, `test_ad822b_hnsw_validation`, `test_ad1391_serial_pass`, `test_ad1391_nightly_gate`, `test_ad1378_s1_hearing_tool`, `test_ad1378_s1_listener`, `test_ad1378_s1_e2e`, `test_ad1246_long_run_promotion`, `test_ad1198_cluster_gate` | yes |

**Not verified:**
- that the tests pass, that the rows die and that C-1 survives (no pytest in a drafting call);
- round 2: the three timing-mark checks' output (no pytest in a drafting call). The seam test's git inside its readiness wait rests on the reading above and the round-2 reviewer's instrumented run, not on a run of mine;
- C1's merged blobs (the header's diff check stops on a difference);
- the rerun's outcome and its manifest name;
- `git rev-list --all --count` printing `0` on a repository with no commit (F3-1's `[present]` case; the Builder sees it at S-M0);
- `scripts/ad_ceiling.py` was not run, because no number is allocated.

## 16. Prior Art and Blind Spots

**Prior art** (two searches, 2026-12-01):
- **Absorbed: lodash `_.debounce`.** It exposes both `flush` (invoke the pending call now) and `cancel` (drop it) ([lodash source mirror](https://deno.land/x/lodash@4.17.5-es/debounce.js?source); [typings](https://cdn.jsdelivr.net/npm/@sapphire/utilities@3.18.2/dist/cjs/lib/debounce/debounce.d.cts)). The store had only the first. A normal stop flushes; a rollback, which must not persist, cancels. The store's version also waits for an invocation already running, because a git commit cannot be stopped halfway.
- **Absorbed: `asyncio.wait` does not cancel on timeout** ([bpo-23859 docs change](https://www.python.org/pipermail/python-checkins/2018-May/155266.html)). That is the bounded-wait-never-cancel primitive, as in BF-960's `flush()`. `asyncio.wait_for` would cancel the commit.
- **Internal:** BF-960 (`prompts/bf-960-knowledge-flush-race.md`), whose limits assume one flush from a normal stop; BF-882 and #1419, the rollback and its rule; item bf-985 F3's direction on #1820 (`logs/architect/inputs/f3-item-1820.md`), followed step for step except the attribution probe, which the `[after]` case answers.
- `docs/research/reference-projects.md`: not examined. This is ProbOS-specific teardown plumbing, and no row's overdue status was checked.

**Blind spots:**
1. **Writers after the call** (corrected in round 1; the draft said none runs, and its cooldown sentence was wrong). Enumerated by grep (section 15): every task that can reach a store write, and whether the runtime owns it at a rollback.

   | Task (created at) | Reaches | Owned at a rollback | After the call |
   |---|---|---|---|
   | `_run_qa_for_designed_agent`, `asyncio.create_task` discarded (`runtime.py:6045`, `routers/chat.py:1718`) | `store_qa_report` (`runtime.py:7008`), which arms a timer (`store.py:969-973`) | **no** | **can write and arm a new timer** (the reviewer's probe `f3-rv-late-qa`: `new_timer_armed_after_shutdown: true`) |
   | `_persist_cooldowns`, `loop.create_task` discarded (`proactive.py:1030`) | `store_cooldowns` | **no** | can write `cooldowns.json`, but **arms no timer**: `store_cooldowns` only calls `_write_json` (`store.py:918-923`, `:1590-1599`) |
   | `TaskScheduler._tick_loop` (`task_scheduler.py:113`) | `process_natural_language` (`:147`), so `store_episode`, `store_agent` and the QA task above | yes, stopped at `shutdown.py:2263-2266`, **after** the call | can write and arm a timer if an entry is due; at boot the only entry is the scout scan, 60 s after boot and only with a scout channel (`dreaming.py:318-325`) |
   | periodic flush loop (`dreaming.py:328`, `finalize.py:6391`) | `dream_adapter.py:327`, `:334` | yes, cancelled and awaited (`shutdown.py:1101-1110`) | no |
   | workflow cron (`workflow_cron.py:108`), persistent task store (`communication.py:356-363`) | `process_natural_language` | yes, stopped at `shutdown.py:1522-1526`, `:1803` | no (a QA task they started is the first row) |
   | `_spawn_background` tasks (`runtime.py:4059-4114`) | any | yes, swept at `shutdown.py:1406-1427` | no |
   | `_run_selfmod` (`routers/chat.py:1448`, `track_task`, `api.py:218-226`) | `store_agent` (`routers/chat.py:1603`) | by the API app (`api.py:139-147`) | no: the API, the shell and the channel adapters start only after a completed boot (`__main__.py:873-933`) |
   | boot-time and shutdown-time calls (`warm_boot.py:397-535`, `shutdown.py:1643`, `:2119-2131`) | awaited in `start()` / the normal stop | n/a | no (`not rollback`) |

   No supported actor reaches the first or third row in a failed start: the QA task needs a natural-language turn with self-modification during the boot, and the scheduler needs a due entry. Each reaches a normal stop's `flush()` the same way, and none is a regression of this slice (before F3 the rollback cancelled nothing). *Recorded, not repaired here.* The orchestrator adds this item to #1820 (the text below), and it replaces the P3 cooldown item the draft asked for:

   > - [ ] **bf-985 F5 (P2 as the reviewer classed it; reach: injected-only; pre-existing, not a regression; found by round 1 of the review of the F3 repair, 2026-12-01, contract `prompts/bf-985-f3-startup-rollback-knowledge-flush.md`): writers the runtime does not own, or stops too late, reach the knowledge store after a stop has cancelled its commit timer, so a new timer can be armed after a startup rollback's `cancel_pending_commit` or a normal stop's `flush()`.**
   >   - **Evidence:** `_run_qa_for_designed_agent` is started with a discarded `asyncio.create_task` at `runtime.py:6045` and `routers/chat.py:1718`; its `store_qa_report` (`runtime.py:7008`) calls `_schedule_commit` (`knowledge/store.py:969-973`). The reviewer's probe `f3-rv-late-qa` (real QA path, real store, real rollback): `old_timer_cancelled: true`, `new_timer_armed_after_shutdown: true`, `runtime_started: false`. The task scheduler, whose loop runs `process_natural_language` (`cognitive/task_scheduler.py:113`, `:147`), stops at `startup/shutdown.py:2263-2266`, after the knowledge-store block (`:2116-2137`). The cooldown task (`proactive.py:1030`, also discarded) writes `cooldowns.json` late but arms no timer (`store.py:918-923`).
   >   - **Smallest repair:** start the QA run through `runtime._spawn_background` (`runtime.py:4059`), whose tasks the stop's sweep cancels before the knowledge-store block (`shutdown.py:1406-1427`), or drain it there; stop the task scheduler before that block in both stop paths; keep the cooldown task's reference the same way. Test: a QA task held inside `store_qa_report` across a rollback leaves `store._commit_timer` `None` at the end.
2. **A failed start waits up to 30 s** when a commit is running and slow. That is bounded, and it happens only on a path that is already failing.
3. **History attribution.** The failed boot's writes are committed later, under the next session's commit message, as they are today.
4. **The next boot's own store.** A write after its `flush()` still arms a timer, which is BF-960's accepted exposure and unchanged here. The item rated it the less likely owner.
5. **The rollback cancelled while it waits.** The commit runs on (`asyncio.wait`), and `asyncio.run` then treats it as before.
6. **Two stores on one repository in one process.** There is no lock across stores. After F3, a healthy commit of the failed store has ended before `start()` re-raises; one that outlasts the 30 s bound can still overlap the next boot, as any started commit could before F3.

## 17. Review history (append-only)

- **Draft (2026-12-01).** Drafted by `claude-architect` (headless) at `6df942d8`, while C1's rerun was running. Not run: pytest, the mutation rows, any script that writes.
- **Round 1 (2026-12-01, Diff Reviewer `gpt-6.1-sol`, staged tree `1dbbbd19` on C0 `d2122612`): BLOCKED, three findings.** Build: P-1 to P-10 applied; campaign: S-M1 to S-M10 and R-M1 to R-M5 killed, C-1 survived; consolidated focused check 673 passed, 1 skipped.
  1. **P2, injected-only, pre-existing, not a regression.** An unowned QA task (`runtime.py:6045`, `routers/chat.py:1718`) writes after the rollback's call and arms a new timer (probe `f3-rv-late-qa`). *Disposition:* recorded, not repaired here: item bf-985 F5 on #1820 (section 16, blind spot 1, which also adds the task scheduler's late stop found by the re-run enumeration). Design re-decided: holds; the stopped-flag option stays rejected on the true premise (section 2).
  2. **P3, ordinary documentation, a regression.** The text promised no armed timer and no commit running; the code cancels the timer and waits at most 30 s without cancelling (probe `f3-rv-bound-30`: 30.015 s, one warning, the commit still running). The draft's cooldown sentence was also wrong: `store_cooldowns` arms no timer. *Disposition:* repaired in the contract title, section 2, P-3, P-4, P-11, P-12, sections 11 and 12, and blind spots 1 and 6; P-1, P-2, P-13, P-14 and P-16 already said what the code does and are unchanged.
  3. **P3, ordinary, a regression.** F3-2 lacked `process_timing`. *Disposition:* repaired in P-5 for F3-2 and F3-3 (the other new test whose verdict waits for a real git add and commit); no count moves (section 6). Reruns: S-M1 to S-M10 on the store file; no R row and no C-1 (section 7).
- **Round 2 (2026-12-01, Diff Reviewer `gpt-6.1-sol`, delta round, staged tree `43372165` on C0b `9c6d5367`): BLOCKED, one finding.** Build: P-1 to P-12 applied from the oracle's emission; consolidated focused check 684 passed, 1 skipped; store-row rerun f3-campaign-2: S-M1 to S-M10 killed.
  1. **P3, ordinary, a regression of this change (a candidate-introduced test, present since round 1).** The seam test was unmarked, but its 60 s readiness wait covers the boot's real git (`--version`, `init`, two `config`, through `structural_services.py:74` -> `_persist_manifest` -> `_schedule_commit` -> `_ensure_repo`; verified by the reviewer's instrumented run). Section 6's round-1 claim that no rollback-file test runs git inside a bound was false. *Disposition:* repaired in P-10 (the mark, naming the readiness wait). Section 6's census now covers every added or edited test by its path to git, with three checks; sections 11 (e) and (h) and 13 (items 2 and 3) are corrected; section 7 names the reruns (S-M1, S-M2 and R-M1 to R-M5 on the rollback file, then C-1). No other pair changes, and the collected count stays 8.
  - Round 1's finding 1 stays recorded for #1820, as item bf-985 F5 (section 16, blind spot 1). The reviewer retained it as a scheduled finding.
- **Round 3 (2026-12-01, Diff Reviewer `gpt-6.1-sol`, delta round, staged tree `05e76ac5` on C0c `6f321c36`): BLOCKED, one finding.** The reviewer confirmed the round-2 marker finding resolved, the decorator as the only executable delta, the five round-2 blobs unchanged and the ledger consumer current.
  1. **P3, ordinary reach, a regression (of the round-2 revision of this contract).** Section 6's table maps S-M10 to the rollback-file test `test_a_rollback_persists_nothing_a_clean_stop_persists_and_drains_the_audit_log_once`, but section 7's round-2 rerun list left S-M10 out and excluded it as having no rollback-file killer. Cause: the list was built from section 7's "Killed by" column, whose S-M10 row named only F3-1[present] and F3-2. The reviewer's discriminator on a disposable copy: baseline 1 passed; S-M10 failed at `tests/test_issue1419_failed_start_rollback.py:2826` with `AssertionError: {'knowledge_store.flush'}`. *Disposition:* the round-three brake (Architect, 23:45Z) ruled **continue, with a narrow round 4**; design holds, and rescope cannot defer a regression. Repaired in contract C0d alone, committed before code commit 1: section 7's S-M10 row names the test, the round-2 rerun list reads S-M1, S-M2, S-M10 and R-M1 to R-M5, the exclusion reads S-M3 to S-M9, the rerun rule now takes rows from section 6's table, and acceptance item 3 names S-M10. No pair changes, and every code, test and tracker file keeps its round-3 blob. After C0d the ledger snapshot and report regenerate (they pin `head` and `subject_count`) and `tests/test_ad1184_ad_ledger.py` runs; those two files are the only staged change.
  - **Evidence to produce once, before round 4: f3-campaign-3b.** On the narrowed rollback-file selection (section 7's round-2 command), S-M0 passes the six nodes, then S-M10 fails `test_a_rollback_persists_nothing_a_clean_stop_persists_and_drains_the_audit_log_once` with `{'knowledge_store.flush'}`. Restore the store byte-exactly after.
  - **Round 4 scope (a delta round):** (a) C0d's section 7, section 13 and round-record changes against section 7's rerun rule: every row whose section-6 killers include a rollback-file test is in the list; (b) the f3-campaign-3b record; (c) the staged tree equals `05e76ac5` apart from the two regenerated ledger files; (d) the ledger consumer passes. Anything outside this delta is recorded, and blocks only if it is a P1 or a regression this delta introduces. A round 4 that is not clean is a Captain condition (an unresolved finding with no remaining option). Commit 2 (the record) keeps its own planned delta review.
  - Round 1's finding 1 stays recorded for #1820, as item bf-985 F5. The reviewer retained it again, checked by reading.
