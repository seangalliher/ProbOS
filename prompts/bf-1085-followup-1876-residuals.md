# BF-1085: the open residuals of #1876 -- E2 (a forced describe dropped by the default source binding), M (two mutation survivors of the loop-stall sampler), T (`ChatThreadStore` keeps `chat_threads.db` open until garbage collection) and B (a group round's episode binds a frame read after the reply)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16 (review round 1; the retractions below)

**Status:** ready to build. **Issue:** #1876 (boxes E2, M, T, B). **Base:** origin/main `20678b2ef26746d9c8c38239d2879c373ba63b7a` (after PRs 2167, 2168, 2169).
**Dependencies:** none. Independent of BF-1082 (#1869, the Kokoro slice) and of the two parked slices: no file of this contract is touched by them (this contract touches `crew_profile.py`, `perception/consumer.py`, `threads/__init__.py`, `routers/thread_fanout.py` and four test files).
**Estimated tests:** 13 new test functions (E2: 3, M: 1, T: 5, B: 4), about 430 changed lines in 10 files (39 of them a mechanical one-line replacement).
**Severity:** E2 P2, B P2 (**possible data-integrity defect: false visual provenance in a stored episode**), T P3, M P4. Reach on the vessel: ordinary for E2 and B (`config/system.yaml:1766` `perception.enabled: true`, `:143` `episode_visual_binding_enabled: true`); the model defaults are off (`config.py:1080`, `PerceptionConfig.enabled` false, pinned by `tests/test_ad741_integration.py:83`).
**License posture:** no new dependency; standard library only (`contextlib`, `typing`).

## Revision note (round 1, 2026-12-16)

This note supersedes the wording below where they differ; the sections, tables and tracker text are left as drafted.

Retracted phrases (new reading; where the contract uses the old one):
- "one connection per call" -> "per connection scope": 39 scopes, and one `maybe_auto_name()` call opens five (measured by the reviewer and again by a probe on the candidate). Used in Section 3 Problem and Solution, the `Tracking` text and the Section 3 helper docstring.
- "an anchor no one could recall" and "an anchor episode with no agent ids" -> "the filtered observers were left out of the anchor's agent ids, observers with no binding were kept". Observers are registered only for `vision_capable` crew (`startup/finalize.py:6928-6934`). Used in Section 1 Problem, the `Tracking` text and `What the Captain sees`.
- "the frame its prompt carried" -> "the latest observation in the agent's ring, read as its prompt was composed". A stale observation (which the prompt shows as the no-data sentinel) and an observation present with perception off are still bound: AD-987's behaviour, preserved. Used in Section 4, `What the Captain sees` and the `Tracking` text.

Retracted premise (Section 4a): "An agent speaks once per round ... `agent_id` is a sufficient key". `CreateThreadRequest(participants=["scout1","scout1"])` is accepted (`routers/threads.py:64-66`) and the same agent is dispatched twice, both replies binding its last snapshot. Recorded as a comment item on #2116 (a duplicate-roster defect upstream, its own small repair later); the shipped comment at `dispatch_frames` says so.

E2 rule scope: it now reads "through the observer fan-out". BF-617's shared append (`routers/thread_fanout.py:506-514`) copies the latest observation into every participant's ring with no binding check; it also bypasses AD-742c's `bound_agent_ids`, because `_last_observation` is set at `consumer.py:739` before both filters. That path is unchanged and filed as #2171 (BF-1086). Section 4a's seam test does not cover it.

Mutation table corrections:
- E2-M5 is EQUIVALENT, not killed by test 3: without its early return, a missing profile store makes `profile_store.get(aid)` raise inside the loop's own `except Exception`, so every agent is kept in order. Its behavioural variant (an early return of an empty list for a forced describe) is killed by test 3.
- Measured totals: 14 killed, 3 equivalent (M-M3, T-M2, E2-M5), not 15 killed and 2 equivalent.
- B-M2 and B-M5 are killed by B2 and B4 (which pass on the base by construction).
- B-M3 as written is killed by `test_visual_binding_captures_current_frame`; its late-read reading is killed by B1.

Tracking: the `Tracking` text below is superseded by the staged `PROGRESS.md` and `DECISIONS.md` entries of the candidate (wording of the three retractions, `#2171`, the connection-scope sentence). The Builder follows the staged entries.

## Section list (for the Builder brief)

| # | Box | Production files | Test file | Size |
|---|---|---|---|---|
| 1 | E2 | `src/probos/crew_profile.py`, `src/probos/perception/consumer.py` | `tests/test_ad746_source_binding.py` (append) | about 115 lines: S |
| 2 | M | none | `tests/test_bf932_d2_loop_stall_sampler.py` (append) | about 25 lines: S |
| 3 | T | `src/probos/threads/__init__.py` | `tests/test_bf1085_thread_store_handles.py` (new) | about 170 lines, 39 of them a one-line replacement: M |
| 4 | B | `src/probos/routers/thread_fanout.py` | `tests/test_ad986a_987_group_memory_enrichment.py` (append, one helper keyword) | about 120 lines: M |
| 5 | Trackers | `PROGRESS.md`, `DECISIONS.md` | -- | about 12 lines |

One delegation is enough (about 430 lines, 10 files). If the Builder brief must be split, split after Section 3: delegation 1 = Sections 1 to 3, delegation 2 = Section 4 (it starts with a reproduction gate and may end with no code) plus Section 5.

**Coupling of E2 and B.** They share no file. They share one runtime path: each agent's vision working-memory ring. E2 adds appends to it (`consumer.py:763-765`, now also for a forced describe); B's defect is the episode's late read of the same ring (`thread_fanout.py:1128`). So E2 widens B's reach on the vessel: a DM's background refresh (BF-932) that lands during a group round now reaches default-bound rings too. Order: E2 first, B last, in one pull request, so no merged state has E2 without B unless B is declined at its reproduction gate; if it is declined, the residual stays recorded where it is now (`thread_fanout.py:423-426`).

---

## Section 1 -- E2: a forced describe reaches the agents whose binding covers every source

### Problem

`VisionConsumer._force_describe_owned` builds its synthetic intent with `"source": "force_describe"` (`src/probos/perception/consumer.py:957`). `_process` turns that into `sources_list = ["force_describe"]` (`:611-612`) and filters fan-out through `_filter_by_bound_sources` (`:760-762`, defined `:1261-1304`), which keeps an agent only when `frame_sources & bound_set` is non-empty (`:1302`). A crew profile's default `bound_sources` is `["camera", "screen"]` (`crew_profile.py:361-363`; `from_dict` `:390`), and `__post_init__` drops any value outside `{"camera", "screen"}` (`:374-383`). Production has a profile store (`runtime.py:798`), so every crew member with a stored profile is dropped: the observation is not appended to its ring (`consumer.py:763-765`) and the anchor episode is stored with `agent_ids=[]` (`:775-781`, `:1245`), which per-agent recall cannot find (the BF-311 note at `:768-772`).

The latest-frame cache does not record the source a frame was captured from: a candidate is `(sha, captured_at)` (`consumer.py:42`, `:464`), filled by `_handle` (`:566`) and by the router's mirror (`routers/perception.py:250`, `record_uploaded_frame(sha, session_id, captured_at)`).

### Solution (the smallest design)

A forced frame's capture source is unknown to the filter. Treat it as "any known source": keep an agent when its binding covers **every** known source (the default binding, and any profile that lists both), and drop an agent whose binding is narrower (fail closed: an agent bound only to `screen` must not receive a camera frame, and the filter cannot tell which it is). Agents with no profile, or a binding that is not a concrete list, keep their pass-through (unchanged `:1286-1301`).

Rejected, heavier:
- Carry the capture source through the latest-frame cache (a third tuple field or a side map). It would let a narrowed agent receive a forced frame of its own source, but it changes `_LatestFrameCandidate`, which 58 test lines across 5 files read (`_latest_frame_global` / `_latest_frame_by_session` / `record_uploaded_frame(`), and #1876 E2 does not need it. Considered, deferred.
- Add `"force_describe"` to the default binding: `__post_init__` would strip it (`crew_profile.py:374-375`) and stored profiles carry the old list explicitly.
- Exempt a forced frame from the filter: an agent bound to other sources would receive it, which E2's own text forbids.
- A new keyword on `_process`: three test doubles of `_process` accept only `cache_candidate` (`tests/test_ad746a_force_describe_mirror.py:101-105`, `tests/test_bf666_force_describe_cache_expiry.py:901-905`, `tests/test_dm_camera_hook_deadline.py:225-227`) and would raise `TypeError`. The filter detects the force source itself instead, so `_process`'s signature is unchanged.

### Section 1a -- `src/probos/crew_profile.py`: one named set of sources

SEARCH:
```python
@dataclass
class PerceptionProfile:
    """AD-733c-5 + AD-742c + AD-746: per-agent perception bindings.
```
REPLACE:
```python
#: AD-746 Layer 2: every visual source an agent can be bound to. BF-1085 (#1876 E2): the vision consumer treats a
#: forced describe, whose capture source it does not know, as any of these.
PERCEPTION_SOURCES: frozenset[str] = frozenset({"camera", "screen"})


@dataclass
class PerceptionProfile:
    """AD-733c-5 + AD-742c + AD-746: per-agent perception bindings.
```

SEARCH:
```python
        _valid = {"camera", "screen"}
        cleaned = [s for s in self.bound_sources if s in _valid]
```
REPLACE:
```python
        cleaned = [s for s in self.bound_sources if s in PERCEPTION_SOURCES]
```

### Section 1b -- `src/probos/perception/consumer.py`

Import (beside the other `probos` imports at `:28-30`):
```python
from probos.crew_profile import PERCEPTION_SOURCES  # BF-1085 (#1876 E2)
```
(`crew_profile.py` imports only `probos.callsign_grammar` from `probos` (`crew_profile.py:25`), so this adds no cycle.)

Module constant, after `_LatestFrameCandidate = tuple[str, float]` (`:42`):
```python
#: BF-1085 (#1876 E2): the source a forced describe's synthetic intent carries; the frame's capture source is unknown.
_FORCE_DESCRIBE_SOURCE = "force_describe"
```

At `:957`, SEARCH `"source": "force_describe",` REPLACE `"source": _FORCE_DESCRIBE_SOURCE,` (the value is unchanged, so the anchor's `sources` and every test that reads `msg.params["source"]` are unchanged).

In `_filter_by_bound_sources` (`:1261-1304`):

SEARCH:
```python
        profile_store = getattr(self._runtime, "profile_store", None)
        if profile_store is None:
            return list(agent_ids)
        frame_sources = set(sources_list)
```
REPLACE:
```python
        profile_store = getattr(self._runtime, "profile_store", None)
        if profile_store is None:
            return list(agent_ids)
        frame_sources = set(sources_list)
        # BF-1085 (#1876 E2): a forced describe does not know which source captured its frame, so it reaches an agent
        # only when that agent's binding covers every source; a narrower binding fails closed.
        source_unknown = frame_sources == {_FORCE_DESCRIBE_SOURCE}
```

SEARCH:
```python
            if frame_sources & bound_set:
                kept.append(aid)
        return kept
```
REPLACE:
```python
            if source_unknown:
                if bound_set >= PERCEPTION_SOURCES:
                    kept.append(aid)
            elif frame_sources & bound_set:
                kept.append(aid)
        return kept
```

Add one sentence to the method's docstring after the fused-frame sentence: "A forced describe (BF-1085) reaches an agent only when its binding covers every source in ``PERCEPTION_SOURCES``." Update the comment at `:754-759` to say the same in one line.

### Section 1 tests (append to `tests/test_ad746_source_binding.py`; reuse `_make_jpeg`, `_store` and the runtime construction of `test_bound_sources_restricts_episodic_anchor`, `:98-161`)

1. `test_bf1085_a_forced_describe_reaches_an_agent_with_the_default_binding` (async): profiles `legacy` = `PerceptionProfile()`, `counselor` = `["camera"]`, `ops` = `["screen"]`; all three registered as observers; a stored frame recorded with `consumer.record_uploaded_frame(sha, "s1", time.time())`; `await consumer.force_describe_current_frame("s1", timeout_s=5.0)` returns the stub description. Assert: `get_or_create_working_memory("legacy").latest().attachment_ref == sha`; the `counselor` and `ops` rings are empty; the one stored anchor episode has `set(agent_ids) == {"legacy"}`. Red on the base (legacy's ring is empty; the anchor's `agent_ids` is `[]`).
2. `test_bf1085_the_filter_keeps_only_full_bindings_for_a_forced_frame_and_is_unchanged_for_a_known_source` (sync, the filter only, `MagicMock` profile store as `:42-75`): `_filter_by_bound_sources(["counselor","ops","legacy","both"], ["force_describe"]) == ["legacy","both"]` where `both` = `PerceptionProfile(bound_sources=["screen","camera"])`; and with `["camera"]` the result is `["counselor","legacy","both"]` (the known-source rule unchanged).
3. `test_bf1085_with_no_profile_store_a_forced_frame_reaches_every_agent` (sync): `runtime.profile_store = None`; the filter returns its input for `["force_describe"]` (the pass-through at `:1277-1278`, unchanged).

The default-configuration pin: `test_default_bound_sources_is_both` (`tests/test_ad746_source_binding.py:32-39`) still asserts `["camera", "screen"]`; it must pass unchanged.

---

## Section 2 -- M: kill `active=None` with a runtime-driven test; record `del frame` as equivalent

### Problem

`runtime.py:3929-3932` builds the sampler with `active=lambda: not self._shutdown_started`. Mutant `active=None` survives: the runtime-level test (`tests/test_bf932_d2_loop_stall_sampler.py:217-233`) ends the thread through `rt.stop()`, whose AD-824 sweep cancels the heartbeat and joins the thread (`loop_stall.py:160-162`) whatever `active` is; the shutdown-while-reading test (`:351-372`) drives `active` directly on a bare sampler. `shutdown()` sets the flag first (`startup/shutdown.py:1048`) and returns at once when it is already set (`:1041-1047`).

### Solution

One test, no production change. Boot a runtime with the real sampler, set the flag shutdown sets, and require that the thread ends **while its heartbeat task is still running**: only `active` can end it then. Reset the flag before `rt.stop()` so the stop runs its teardown.

Append to `tests/test_bf932_d2_loop_stall_sampler.py` (reuses `_samplers` `:116`, `_until` `:120`, `_TASK_NAME` `:35`, the imports at `:26-28`):

```python
@pytest.mark.asyncio
async def test_d2_the_runtime_sampler_stops_watching_once_shutdown_begins_while_its_heartbeat_still_runs(
    bf932_live_loop_stall_sampler: None, tmp_path,
) -> None:
    # BF-1085 (#1876 M): kills ``active=None`` at runtime.py's sampler construction. The flag is the one shutdown()
    # sets first (startup/shutdown.py:1048); the heartbeat is still running, so only ``active`` can end the thread.
    before = set(threading.enumerate())
    rt = ProbOSRuntime(
        config=SystemConfig(system=SystemInfo(loop_stall_warn_seconds=0.2)),
        data_dir=tmp_path,
        episodic_memory=MockEpisodicMemory(relevance_threshold=0.3),
    )
    await rt.start()
    try:
        await _until(lambda: len(_samplers(before)) == 1)
        heartbeat = next(t for t in rt._background_tasks if t.get_name() == _TASK_NAME)
        rt._shutdown_started = True
        await _until(lambda: _samplers(before) == [])
        assert not heartbeat.done()  # premise: the AD-824 sweep has not run
    finally:
        rt._shutdown_started = False  # shutdown() returns at once while the flag is set (shutdown.py:1041)
        await rt.stop()
    assert _samplers(before) == []
```

**Equivalent mutant, recorded (no test):** `loop_stall.py:55` `del frame` -> `pass`. On the success path the local dies when `_innermost_frames` returns one statement later. On the failure path the raised error's traceback keeps `_innermost_frames`' frame, whose local `frame` keeps the loop thread's frame alive, but only until `_drop(error)` returns: `_drop` keeps the error's `repr` only (`:61-66`) and the `except` clause deletes the name, so after the call nothing holds it (`test_d2_a_failed_stack_read_keeps_no_frame_of_the_loop_alive`, `:476-493`, passes under the mutant). It is observable only inside `_drop`, by walking `error.__traceback__`'s `f_locals`; a test that did so would pin an internal of the traceback rather than a behaviour, so it is declined. The line stays as defence in depth.

---

## Section 3 -- T: one closing helper over the 39 connection sites

### Problem

`src/probos/threads/__init__.py` opens a connection per call with `with self._connect() as conn:` at 39 sites: 30 in `ChatThreadStore` (`_connect` `:271-275`) and 9 in `ProjectStore` (`_connect` `:1739-1743`); both stores share `chat_threads.db` (`runtime.py:805-813`). `sqlite3.Connection.__exit__` commits or rolls back and never closes (recorded by BF-849 at `infrastructure/backup.py:775-780`). In CPython each connection sits in a reference cycle through its statement cache, so it is freed only by the cyclic collector; until then Windows holds the file open (#1876 T's probe: locked after construction, `create_thread`, `append_message` and a read; released only after `gc.collect()`). Python 3.13 also emits a `ResourceWarning` for a connection that is not closed explicitly (CPython gh-105539).

### Solution

One module-level context manager that keeps the old block's commit-or-rollback and then closes, and a one-line replacement at each of the 39 sites. `_connect()` stays as it is (four test sites call it directly: `tests/test_ad1156_plan_execute_mode.py:107,114`, `tests/test_ad1156_plan_mode_containment.py:519`, `tests/test_ad794_auto_name.py:172`). No store-level `close()`: neither store keeps a connection between calls, so there is nothing for it to release. The precedent is BF-849's `contextlib.closing` (`backup.py:791-792`).

Rejected, heavier: a persistent connection per store with a `close()` (it changes threading: the stores are called from executor threads, and `sqlite3` connections are bound to their creating thread by default); `contextlib.closing` alone (it drops the `with conn:` rollback-on-exception; equivalent here only by argument, see mutant T-M2, so the helper keeps it literally).

**Production-compatibility note.**
- *Who calls.* Production builds one `ChatThreadStore` and one `ProjectStore` (`runtime.py:805`, `:811`); every caller uses their public methods; `src` calls `_connect()` only from inside the two classes (Absence A5).
- *A caller that held the connection.* None exists: no method returns or stores its `conn`, and every use of a cursor is inside its block (`cur.rowcount` at `:409`, `:1053`, `:1830`, `:1884`). Rows are read with `fetchone()` / `fetchall()`; a `sqlite3.Row` holds its values, so a row used after its block (the one such site: `maybe_auto_name`, `:1033-1039`) is valid after the connection is closed. Transactions are unchanged: every explicit `BEGIN IMMEDIATE` site commits or rolls back itself, and `with conn:` still runs before the close.
- *What a closed store does.* There is no closed store: each call opens and now closes its own connection, so the store stays usable for its whole life, as before. What changes for callers: the file is no longer held open between calls, so a rename, move or delete of `chat_threads.db` right after use works on Windows without a collection.

### Section 3a -- the helper

Imports (`:39-41`): add `from contextlib import contextmanager` and `Iterator` to the `typing` import.

After the module's helpers and before `class ChatThreadStore:` (`:246`):
```python
@contextmanager
def _closing_connection(connect: Callable[[], sqlite3.Connection]) -> Iterator[sqlite3.Connection]:
    """BF-1085 (#1876 T): one connection for one call: the old block's commit-or-rollback, then ``close()``.

    ``with sqlite3.connect(...)`` commits or rolls back and never closes; the connection then waits for the cyclic
    collector, and on Windows the open handle keeps ``chat_threads.db`` from being renamed or removed (BF-849).
    """
    conn = connect()
    try:
        with conn:
            yield conn
    finally:
        conn.close()
```

### Section 3b -- the 39 sites

Replace every `with self._connect() as conn:` in `src/probos/threads/__init__.py` with `with _closing_connection(self._connect) as conn:` (same indentation; 39 occurrences, the list in Verified V9). Nothing else in the blocks changes. After the edit, `rg -c "with self._connect\(\) as conn:" src/probos/threads/__init__.py` must print nothing (0) and `rg -c "_closing_connection\(self._connect\)" src/probos/threads/__init__.py` must print 39.

### Section 3 tests (new file `tests/test_bf1085_thread_store_handles.py`)

**Red-on-base gate.** Tests 1 and 2 must fail on the unmodified tree; record the failing output in the build report. If they pass on the base, stop: T's premise does not hold on this tree; report it and leave T out.

Each test that counts handles runs with `gc.disable()` and restores it in `finally` (an automatic collection would release leaked connections and make the count pass on the base). The live-count rule is BF-849's (`tests/test_bf849_backup_handle_release.py:79-112`): a `sqlite3.Connection` from `gc.get_objects()` counts as live when `execute("SELECT 1")` does not raise `sqlite3.ProgrammingError`.

1. `test_a_sweep_of_store_calls_leaves_no_live_connection` (any platform): build both stores over one `tmp_path / "chat_threads.db"`; count live connections; then call `create_thread`, `append_message`, `get_thread`, `list_threads`, `list_messages`, `maybe_auto_name` (its row-after-block site), `create_project`, `get_project`, `list_projects`, `touch`, `delete_thread`; count again; assert the count did not grow. Kills T-M1, T-M4.
2. `test_the_database_can_be_renamed_right_after_use_on_windows` (`skipif(sys.platform != "win32")`, as `tests/test_bf849_backup_handle_release.py:47-52`): premise first (a rename of an untouched file works), then the same calls, then `db.rename(...)` with no collection. Kills T-M1 on Windows.
3. `test_a_failure_inside_a_transaction_writes_nothing_and_leaves_the_connection_closed`: `with pytest.raises(RuntimeError)`, open `_closing_connection(store._connect)`, run `BEGIN IMMEDIATE` and an `INSERT INTO projects ...`, raise; afterwards the row is absent (read through a fresh store call) and the captured `conn.execute("SELECT 1")` raises `sqlite3.ProgrammingError`. Kills T-M4 (close only on success).
4. `test_every_connection_site_of_the_two_stores_uses_the_closing_helper` (an AST check of `src/probos/threads/__init__.py`): no `ast.With` item whose `context_expr` is a call of `self._connect`, and at least one call of `_closing_connection` in each of `ChatThreadStore` and `ProjectStore`. It pins the shape of the call, not the count, so a new method that uses the helper passes. Kills T-M3.
5. `test_a_row_read_inside_the_block_is_usable_after_it` : `maybe_auto_name` on a one-participant thread with one message returns `None` (it read `row["n"]` after its block) and on one with none returns a title (the existing auto-name contract, `tests/test_ad794_auto_name.py`).

### Consumers whose tests must stay green (focused set)

`tests/test_ad791_chat_threads.py`, `tests/test_ad791a_chat_threads_wiring.py`, `tests/test_ad794_auto_name.py`, `tests/test_ad1156_plan_execute_mode.py`, `tests/test_ad1156_plan_mode_containment.py`, `tests/test_project_crud.py`, `tests/test_project_pin.py`, `tests/test_project_touch.py`, `tests/test_bf698_thread_provenance.py`, `tests/test_ad1274_report_outbox.py`, `tests/test_ad913_participant_management.py`, `tests/test_ad1346_admission_store_writes.py`, `tests/test_ad1346_admission_store_census.py` (its census is keyed by scope, `tests/fixtures/ad1346_store_census.py:276-300`; the helper holds no SQL write text, so it adds no point), `tests/test_bf791_bf792_bypass_egress.py` (lists the module as the sink, `:351`, `:357`; unchanged), `tests/test_bf849_backup_handle_release.py` (the pattern's own tests).

---

## Section 4 -- B: the group episode binds the frame its prompt was composed with

### Problem

`_send_one_impl` composes each agent's prompt with `_render_agent_scene_block(runtime, agent_id)` (`routers/thread_fanout.py:743-745`), which renders that agent's ring (`:489-519`, after BF-617's shared-observation append at `:505-514`). The episode loop runs after `asyncio.gather` returns every reply (`:1065-1068`) and only then reads `get_or_create_working_memory(reply["agent_id"]).latest()` (`:1128`) into `visual_attachment_ref` / `visual_description` (`:1183-1184`). Any append to that ring while the reply is composed (an ambient frame, `consumer.py:765`; a DM's background refresh, BF-932) is bound to an episode whose prompt never saw it. The code itself records it as a residual (`thread_fanout.py:423-426`: "an observation that starts landing after dispatch can still reach the episode's late `latest()` read"). The binding is on at the vessel (`config/system.yaml:143`). No agent pipeline reads the vision ring after dispatch (Absence A2), so the frame read at dispatch is the frame the prompt saw.

### Reproduction gate (first step, before any production edit)

Write test B1 below and run it on the unmodified tree. Reading the code, it is red: the reply handler's append lands before `:1128`. **If it passes on the base, B is declined:** revert the test, record "not reproduced on <head>, B1 green on the base" with the run output in the build report, and skip the rest of Section 4 (the trackers then say B was declined with that evidence).

### Solution

Read the flag once, before dispatch, and take each speaking agent's latest observation right after its scene block is rendered; the episode loop binds that snapshot. When the flag is off nothing is read, as now.

Rejected, heavier: returning the observation from `_render_agent_scene_block` (it changes a helper signature that renders nothing when perception is off, while the binding must work with perception off: `test_visual_binding_captures_current_frame`, `tests/test_ad986a_987_group_memory_enrichment.py:193-208`, runs with no perception config); a per-observation sequence number in the ring (a ring-wide change for one reader).

### Section 4a -- `src/probos/routers/thread_fanout.py`

1. A module-level helper beside `_render_agent_scene_block` (moved from the episode loop, `:1124-1136`):
```python
def _dispatch_frame(agent_id: str) -> Any:
    """BF-1085 (#1876 B): ``agent_id``'s latest vision observation as its prompt is composed (AD-987's binding).

    Tier 2: a failed read binds nothing and logs at debug; the episode is still written.
    """
    try:
        from probos.perception.consumer import get_or_create_working_memory

        return get_or_create_working_memory(agent_id).latest()
    except Exception:
        logger.debug("AD-987: visual binding skipped for %s", agent_id, exc_info=True)
        return None
```
2. In `_fan_one_round`, immediately before `async def _send_one_impl(` (`:679`), read the flag once and hold the snapshots:
```python
    # BF-1085 (#1876 B): read once, before dispatch; the episode loop below uses the same value.
    _bind_visual = bool(getattr(getattr(getattr(runtime, "config", None), "memory", None), "episode_visual_binding_enabled", False))
    dispatch_frames: dict[str, Any] = {}  # agent_id -> the observation its prompt was composed with
```
3. In `_send_one_impl`, right after `_scene_block = _render_agent_scene_block(runtime, agent_id)` and its `if` (`:743-745`):
```python
        if _bind_visual:
            dispatch_frames[agent_id] = _dispatch_frame(agent_id)  # BF-1085: after BF-617's shared append
```
4. In the episode loop, delete the second read of the flag (`:1100`) and replace the block `:1123-1136` with:
```python
                if _bind_visual:
                    _obs = dispatch_frames.get(reply["agent_id"])
                    if _obs is not None and getattr(_obs, "attachment_ref", ""):
                        _visual_ref = _obs.attachment_ref
                        _visual_desc = getattr(_obs, "description", "") or ""
```
5. Update the comment at `:1116-1120` ("bind the frame the replying agent saw at capture") to say the frame is read as the prompt is composed (BF-1085), and replace the first residual in `_maybe_force_describe_frame`'s docstring (`:423-426`) with: "One residual stays: a refresh, or its storage write, that overruns the deadline is not waited for past it. An observation that lands after dispatch no longer reaches the episode: the episode binds the frame read as the prompt was composed (BF-1085, #1876 B)."

An agent speaks once per round (`speaking_order` comes from the facilitator or the candidate pool, `:594`, `:601`), so `agent_id` is a sufficient key.

### Section 4 tests (append to `tests/test_ad986a_987_group_memory_enrichment.py`)

Give `_build` (`:88-108`) two keywords: `handler_for=None` (a callable `agent_id -> handler`, default `_long_reply_handler`) and `perception=None` (a `PerceptionConfig`, attached as `runtime.config.perception` with `memory`). Existing callers are unchanged.

1. **B1 (the reproduction)** `test_bf1085_an_observation_that_lands_during_the_reply_is_not_bound_to_the_episode`: binding on; seed SCOUT's ring with `sha-plaid`; SCOUT's handler appends `VisionObservation(attachment_ref="sha-late", description="a late frame", ...)` to `get_or_create_working_memory(SCOUT)` (the consumer's own append, `consumer.py:765`) and then returns. Assert the scout episode binds `sha-plaid` and `"a plaid shirt and glasses"`. Red on the base (binds `sha-late`).
2. **B2** `test_bf1085_the_dispatch_frame_includes_the_shared_observation_the_prompt_rendered`: binding on, `perception=PerceptionConfig(enabled=True)`, `runtime.vision_consumer` a small object with `latest_shared_observation()` returning `sha-shared` (timestamp `time.time()`, later than the ring's, so it is inside `prompt_freshness_seconds` and renders as a scene, not the AD-1055 sentinel) and an async `force_describe_current_frame(timeout_s)` returning `None`; SCOUT's ring seeded with an older `sha-own`; SCOUT's handler records `intent.params["text"]`. Assert the episode binds `sha-shared` and its description appears in the recorded prompt. Kills B-M2 (a snapshot taken before the render).
3. **B3** `test_bf1085_with_binding_off_no_frame_is_read_at_dispatch`: binding off; monkeypatch `thread_fanout._dispatch_frame` to record calls; assert it was never called and the episode's `visual_attachment_ref == ""`. Kills B-M4.
4. **B4** `test_bf1085_a_failed_dispatch_read_still_writes_the_episode`: binding on; monkeypatch `probos.perception.consumer.get_or_create_working_memory` to raise; assert one episode per reply with `visual_attachment_ref == ""` (Tier 2).

Existing tests that pin the binding and must stay green: `test_visual_binding_captures_current_frame` (`:193-208`), `test_visual_binding_honest_degrade_no_frame` (`:211-220`), `test_visual_binding_disabled_ignores_frame` (`:223-234`), `test_disabled_is_byte_identical` (`:142-154`), and the BF-932 seam tests `test_w1_a_group_round_after_a_dm_binds_to_each_episode_the_frame_its_prompt_saw` and `test_w1c_...` (`tests/test_bf932_s1_scene_refresh_background.py:329`, `:402`; the prompt is composed after the refresh lands, so the dispatch frame is the new one). Also `tests/test_ad933a_group_episode.py`, `tests/test_ad914_group_chat_fanout.py`, `tests/test_ad978_group_perception.py`.

---

## Mutation table (each mutant tied to its killer)

| ID | Mutant | Killer |
|---|---|---|
| E2-M1 | remove the `source_unknown` branch (base behaviour) | Section 1 test 1 (legacy's ring empty), test 2 |
| E2-M2 | `source_unknown` keeps every agent (exempt) | test 2 (`counselor`, `ops` kept) |
| E2-M3 | `bound_set >= PERCEPTION_SOURCES` -> `bound_set & PERCEPTION_SOURCES` | test 2 (`counselor`, `ops` kept) |
| E2-M4 | the synthetic intent's source -> `"camera"` | test 2 is unaffected; test 1 (`counselor` receives the frame) |
| E2-M5 | `source_unknown` computed before the `profile_store is None` return and that return removed | test 3 |
| M-M1 | `runtime.py:3931` `active=None` | Section 2 test (the thread outlives the flag) |
| M-M2 | `active=lambda: True` | Section 2 test |
| M-M3 | `loop_stall.py:55` `del frame` -> `pass` | **equivalent, recorded** (Section 2) |
| T-M1 | helper without `conn.close()` | Section 3 test 1 (and test 2 on Windows) |
| T-M2 | helper without `with conn:` | **equivalent, recorded**: every connection is autocommit (`isolation_level=None`, `:272`, `:1740`), every explicit transaction commits or rolls back itself, and `close()` rolls back an open one; test 3 passes either way |
| T-M3 | one site left as `with self._connect() as conn:` | Section 3 test 4 |
| T-M4 | close only on the success path | Section 3 test 3 |
| B-M1 | the episode reads `.latest()` after the reply (base) | B1 |
| B-M2 | the snapshot taken before `_render_agent_scene_block` | B2 |
| B-M3 | the episode loop ignores `dispatch_frames` | `test_visual_binding_captures_current_frame` (`:193-208`) |
| B-M4 | the dispatch read not gated on the flag | B3 |
| B-M5 | the dispatch read not guarded (an exception escapes) | B4 |

## Focused command

```
d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad746_source_binding.py tests/test_ad733c1_force_describe.py tests/test_ad746a_force_describe_mirror.py tests/test_bf666_force_describe_cache_expiry.py tests/test_dm_camera_hook_deadline.py tests/test_ad978_group_perception.py tests/test_bf932_d2_loop_stall_sampler.py tests/test_bf1085_thread_store_handles.py tests/test_ad791_chat_threads.py tests/test_ad791a_chat_threads_wiring.py tests/test_ad794_auto_name.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1156_plan_mode_containment.py tests/test_project_crud.py tests/test_project_pin.py tests/test_project_touch.py tests/test_bf698_thread_provenance.py tests/test_ad1274_report_outbox.py tests/test_ad913_participant_management.py tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_store_census.py tests/test_bf791_bf792_bypass_egress.py tests/test_bf849_backup_handle_release.py tests/test_ad986a_987_group_memory_enrichment.py tests/test_bf932_s1_scene_refresh_background.py tests/test_ad933a_group_episode.py tests/test_ad914_group_chat_fanout.py tests/test_ad741_integration.py
```

Duration from `tests/fixtures/file_durations.json` (seconds per file): 746 0.0, 733c1 0.3, 746a 0.0, bf666 0.6, ad978 0.4, ad791 2.0, ad791a 1.2, ad794 0.9, ad1156 execute 2.3, ad1156 containment 6.9, project crud 0.9, pin 0.3, touch 0.3, bf698 0.4, ad1274 outbox 7.3, ad913 0.9, bf849 2.0, ad986a_987 0.4, ad933a 0.5, ad914 2.5: about 31 s measured. Not measured: `test_dm_camera_hook_deadline.py`, `test_bf932_d2_loop_stall_sampler.py`, `test_bf932_s1_scene_refresh_background.py`, `test_ad1346_admission_store_writes.py`, `test_ad1346_admission_store_census.py`, `test_bf791_bf792_bypass_egress.py`, `test_ad741_integration.py` and the new file.

## What the Captain sees

- **E2.** With perception on (the vessel), a forced describe (each DM's refresh and each group round's describe) now lands in the working memory of every crew member whose source binding is the default, so their next prompt carries that description, and its anchor episode is recalled by them. A crew member bound to one source only does not receive it (as today). With the model default (`perception.enabled` false, `tests/test_ad741_integration.py:83`) nothing changes.
- **M.** Nothing on screen; one more test.
- **T.** Nothing on screen. On Windows `chat_threads.db` is no longer held open between calls, so a backup, move or delete of it right after use works.
- **B.** A group-chat episode's visual binding and its `[saw: ...]` recall text name the frame the agent's prompt carried, never one that arrived while it replied. Episodes already stored are not rewritten. With `episode_visual_binding_enabled` false (the model default, pinned by `test_config_defaults_off`, `tests/test_ad986a_987_group_memory_enrichment.py:130-134`) the round reads nothing at dispatch and the episode is unchanged (`test_disabled_is_byte_identical`, `:142-154`). If B is declined at its gate, nothing changes and the trackers say so.

## What This Does NOT Change

- The latest-frame cache and `_LatestFrameCandidate` (E2's per-source tracking is deferred).
- `_process`'s signature and every test double of it.
- The same `with self._connect() as conn:` pattern in `artifacts/__init__.py` (12 sites), `task_sessions/__init__.py` (10) and `security/pairing/store.py` (12): same leak, other databases, outside #1876 T (see the answer to the orchestrator for its home).
- `loop_stall.py` and `runtime.py` (M is test-only).
- The 1:1 DM path's prompt (`routers/agents.py:3572-3585`) and any stored episode.
- #1876 boxes E1 (declined), G1 (done by PR #2110), G5 and L (moved; see the orchestrator's answer).

## Tracking (exact text; ASCII; insert at the top of `PROGRESS.md`, above whatever entry is first at build time, and at the top of `DECISIONS.md` Era V, above its first `###` entry)

`PROGRESS.md`:
```
**BF-1085 (2026-12-16), #1876 E2, M, T and B -- a forced describe reaches crew with the default source binding, the thread store releases its database after each call, and a group episode binds the frame its prompt carried.**
- **E2.** A forced describe carries no capture source, so the source filter dropped it for every crew member with a stored profile: no working-memory entry and an anchor no one could recall. It now reaches an agent whose binding covers every source (the default); a narrower binding still does not receive it. `PERCEPTION_SOURCES` names the set once (`crew_profile.py`).
- **M.** A runtime-driven test sets the flag shutdown sets and requires the sampler thread to end while its heartbeat still runs, which kills `active=None`. `del frame` in `loop_stall.py` is recorded as an equivalent mutant: it is observable only inside `_drop`.
- **T.** `ChatThreadStore` and `ProjectStore` open one connection per call through `_closing_connection`, which keeps the old commit-or-rollback and then releases the handle (39 sites, BF-849's rule). On Windows the database can be renamed right after use.
- **B.** The round reads the binding flag once before dispatch and keeps each agent's latest observation as its prompt is composed; the episode binds that one, so a frame that lands during the reply is no longer bound to it. [If declined: "B was not reproduced on <head>: its reproduction test passed on the base; no code."]
- **Tests.** 13 new cases; mutation: 15 of 17 rows killed by their named case, 2 recorded as equivalent (M-M3, T-M2). Contract `prompts/bf-1085-followup-1876-residuals.md`.
```

`DECISIONS.md` (Era V):
```
### BF-1085 -- a forced describe counts as every source; one closing helper per store call; the group episode binds the dispatch frame (2026-12-16, #1876)
- **The rule.** A forced describe whose capture source is unknown reaches an agent only when that agent's binding covers every known source; a narrower binding fails safe and does not receive it. Each call of the thread and project stores opens one connection and releases it when the call ends. A group round's episode binds the observation read as that agent's prompt was composed, not one read after the reply.
- **Why.** The forced frame's source is not in the latest-frame cache, and an agent bound to one source must never see another; the default binding covers both, so it loses nothing. A connection left to the cyclic collector holds the database file open on Windows. Visual provenance in an episode must match what the prompt saw.
- **Rejected.** Carrying the capture source through the latest-frame cache (a wider change than the defect needs; deferred); exempting forced frames from the filter; a persistent connection per store; returning the observation from the scene-block renderer.
```

Suggested commit subjects (no AD or BF token; each ends with the issue):
1. `Draft the build contract for the open residuals of the loop-stall wave follow-up (Refs #1876)`
2. `Forced describes reach default-bound crew, thread stores release their database, group episodes bind the dispatch frame (Refs #1876)`
3. `Record the follow-up residual work in PROGRESS and DECISIONS (Refs #1876)`

## Acceptance Criteria

- [ ] Section 1 tests 1 to 3 pass; test 1 fails on the base.
- [ ] Section 2's test passes, and fails with `active=None` at `runtime.py:3931` (run it once with the mutant and record the result).
- [ ] Section 3's red-on-base gate recorded; tests 1 to 5 pass; `rg -c "with self._connect\(\) as conn:" src/probos/threads/__init__.py` prints nothing.
- [ ] Section 4's reproduction gate recorded (B1 red on the base, or B declined with the output); if built, B1 to B4 pass.
- [ ] Every mutant in the table run against its named killer, or recorded as equivalent with the reason given here.
- [ ] The focused command above passes at `-n 0`.
- [ ] Tracker text as given, ASCII, inserted above the first entry at build time.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-16, tree `20678b2e`)

```
V1  rg -n '"source": "force_describe"' src/probos
    perception/consumer.py:957:                    "source": "force_describe",
V2  rg -n 'single_src = |sources_list = \[single_src\]' src/probos/perception/consumer.py
    611: single_src = str(msg.params.get("source", "camera") or "camera")   612: sources_list = [single_src]
V3  rg -n '_filter_by_bound_sources|wm.append\(obs\)|anchor_agent_ids = ' src/probos/perception/consumer.py
    760: fan_out_targets = self._filter_by_bound_sources(   765: wm.append(obs)   775: anchor_agent_ids = list(fan_out_targets)
    1261: def _filter_by_bound_sources(   1302: if frame_sources & bound_set:
V4  rg -n 'default_factory=lambda: \["camera", "screen"\]|_valid = |raw_sources = ' src/probos/crew_profile.py
    362: default_factory=lambda: ["camera", "screen"],   374: _valid = {"camera", "screen"}   390: raw_sources = data.get("bound_sources", ["camera", "screen"])
V5  rg -n '_LatestFrameCandidate = |candidate: _LatestFrameCandidate = |record_uploaded_frame\(' src/probos
    perception/consumer.py:42: _LatestFrameCandidate = tuple[str, float]   :464: candidate: _LatestFrameCandidate = (sha, normalized_captured_at)
    routers/perception.py:250: _vc.record_uploaded_frame(sha, session_id, captured_at)
V6  rg -n 'self.profile_store = ' src/probos      -> runtime.py:798: self.profile_store = ProfileStore(
V7  rg -n 'active=lambda: not self._shutdown_started' src/probos/runtime.py   -> 3931
    rg -n 'del frame' src/probos/utils/loop_stall.py                          -> 55
    rg -n '_shutdown_started = True|if getattr\(runtime, "_shutdown_started"' src/probos/startup/shutdown.py -> 1041, 1048
V8  rg -n 'def _connect|conn = sqlite3.connect' src/probos/threads/__init__.py -> 271-272 (ChatThreadStore), 1739-1740 (ProjectStore)
V9  rg -c 'with self._connect\(\) as conn:' src/probos/threads/__init__.py -> 39
    lines: 265 307 343 368 405 425 442 489 554 618 640 687 753 820 898 967 1033 1048 1071 1106 1131 1163 1185 1234 1308 1499 1584 1623 1635 1658 | 1736 1757 1783 1797 1826 1850 1900 1930 1967
V10 rg -n 'cur\.' src/probos/threads/__init__.py -> 409, 1053, 1830, 1884 (all inside their blocks)
V11 rg -n 'contextlib.closing\(sqlite3.connect' src/probos/infrastructure/backup.py -> 672, 791-792; BF-849 note 775-780
V12 rg -n 'ChatThreadStore\(|ProjectStore\(' src/probos -> runtime.py:805, runtime.py:811
V13 rg -n '_dispatch|await asyncio.gather|\.latest\(\)|visual_attachment_ref=|_bind_visual = ' src/probos/routers/thread_fanout.py
    743: _scene_block = _render_agent_scene_block(runtime, agent_id)   1064: await _maybe_force_describe_frame(runtime)
    1065: raw = await asyncio.gather(*[   1100: _bind_visual = bool(getattr(_mem_cfg, "episode_visual_binding_enabled", False))
    1128: _obs = get_or_create_working_memory(reply["agent_id"]).latest()   1183: visual_attachment_ref=_visual_ref,  # AD-987
    423-426: the BF-932 docstring residual ("an observation that starts landing after dispatch can still reach the episode's late latest() read")
V14 rg -n 'episode_visual_binding_enabled|^  enabled: true' config/system.yaml -> 143: episode_visual_binding_enabled: true; 1765-1766 perception: enabled: true
V15 rg -n 'episode_visual_binding_enabled: bool|dm_force_describe_enabled: bool' src/probos/config.py -> 1080 (False), 2316 (True)
V16 tests that pin each site:
    E2: tests/test_ad746_source_binding.py:32,42,78,99; tests/test_ad733c1_force_describe.py; tests/test_ad746a_force_describe_mirror.py; tests/test_bf666_force_describe_cache_expiry.py; tests/test_dm_camera_hook_deadline.py
    M:  tests/test_bf932_d2_loop_stall_sampler.py:217 (runtime), :351 (active on a bare sampler), :476 (failed stack read); tests/conftest.py:226-247 (the quiet-sampler autouse)
    T:  tests/test_ad791_chat_threads.py (14 refs), tests/test_ad791a_chat_threads_wiring.py, tests/test_ad794_auto_name.py, tests/test_project_*.py, tests/test_ad1346_admission_store_census.py:161-162; 107 test files construct or import the stores (rg -c 'ChatThreadStore\(|^from probos\.threads import' tests)
    B:  tests/test_ad986a_987_group_memory_enrichment.py:130,142,193,211,223; tests/test_bf932_s1_scene_refresh_background.py:240,314,329,402
```

## Absence Verified (2026-12-16)

```
A1 CLAIM: no other source in src carries "force_describe", and no other filter reads bound_sources at fan-out
   RUN:   rg -n '["'"'"']force_describe["'"'"']' src/probos ; rg -l bound_sources src/probos
   FOUND: consumer.py:957 only; bound_sources in crew_profile.py, perception/consumer.py, routers/perception.py (747-805: the profile read/write API, not a fan-out filter)
   HOLDS: yes
A2 CLAIM: nothing reads a vision ring's latest() after the group reply except the episode loop; no agent pipeline reads the ring
   RUN:   rg -n '\.latest\(\)' src/probos ; rg -l 'get_or_create_working_memory|VisionWorkingMemory' src/probos
   FOUND: consumer.py:299 (shared fallback), thread_fanout.py:512 (render, before dispatch), thread_fanout.py:1128 (the B site), agents.py:3585 (1:1 prompt build);
          files: types.py, thread_fanout.py, agents.py, wm_store.py, working_memory.py, consumer.py, config.py (no cognitive module)
   HOLDS: yes
A3 CLAIM: only the group fan-out writes visual_attachment_ref
   RUN:   rg -n 'visual_attachment_ref\s*=' src/probos     FOUND: thread_fanout.py:1183     HOLDS: yes
A4 CLAIM: none of the 39 sites closes its connection; the module has no close, closing( or context-manager API
   RUN:   rg -n '\.close\(\)|contextmanager|closing\(' src/probos/threads/__init__.py     FOUND: nothing     HOLDS: yes
A5 CLAIM: src calls the thread stores' _connect() only from inside the two classes
   RUN:   rg -n '(thread_store|project_store|store|threads|rooms|projects)\._connect\(' src tests ; rg -n '[a-z_]\._connect\(\)' src/probos
   FOUND: src: only `self._connect()` (threads/__init__.py 39; artifacts 12, task_sessions 10, pairing 12 are other classes' own); tests: test_ad1156_plan_execute_mode.py:107,114, test_ad1156_plan_mode_containment.py:519, test_ad794_auto_name.py:172
   HOLDS: yes
A6 CLAIM: no test patches or asserts the text `with self._connect() as conn:` of threads/__init__.py
   RUN:   rg -n 'self\._connect\(\)|threads/__init__\.py' tests
   FOUND: docstrings only (test_ad1346_admission_store_writes.py:14,23); path checks (test_ad933_group_chat_escalation.py:315,746,831; test_bf791_bf792_bypass_egress.py:351,357; test_ad1346_admission_store_census.py:161-162; test_ad791a_chat_threads_wiring.py:421, a module-docstring check)
   HOLDS: yes
A7 CLAIM: no test double of _process accepts a new keyword
   RUN:   rg -n 'async def _fake_process|async def _blocking_process|async def _process\(' tests
   FOUND: the three perception doubles accept only cache_candidate (test_ad746a:101, test_bf666:901, test_dm_camera_hook_deadline:225) -> the design adds no keyword
   HOLDS: yes
```

## Prior Art and Blind Spots

- Internal: BF-849 (`backup.py:775-792`, `tests/test_bf849_backup_handle_release.py`) is the same leak and the same repair; adopted, including its live-connection count (with `gc.disable()` added so a collection cannot mask the leak). BF-932's docstring (`thread_fanout.py:418-428`) already names B's residual; B repairs the first of its two. AD-746 (`consumer.py:1261-1275`) defines the any-source rule E2 extends.
- External: CPython's `sqlite3` context manager commits or rolls back and does not close; Python 3.13 warns on a connection that is not closed (gh-105539; https://docs.python.org/3/library/sqlite3.html, https://alexwlchan.net/til/2024/sqlite3-context-manager-doesnt-close-connections). Adopted as the reason for T. E2, M and B are ProbOS-specific plumbing; no outside analogue searched. `docs/research/reference-projects.md` not consulted for this bug-fix contract.
- Blind spots: (1) the same leak in `artifacts/__init__.py`, `task_sessions/__init__.py` and `security/pairing/store.py` (34 sites); considered, deferred (other databases, outside T). (2) B binds the latest observation even when it is older than `prompt_freshness_seconds`, so the prompt shows the no-data sentinel (AD-1055) while the episode binds a stale frame; pre-existing, considered, deferred. (3) E2 grows the number of anchor episodes on the vessel by one per forced describe for default-bound crew; that is AD-541b's intended behaviour, not new load.
