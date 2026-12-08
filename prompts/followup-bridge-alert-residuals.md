# #2089 slice 2: a cancelled divergence post is reported, and the Bridge Alert state file reserves its aside name and holds no descriptor after a failed write

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (wr2), saved by the orchestrator
**Status:** Ready to build on main after BF-1047 and slice 1 (`prompts/followup-ward-room-write-receipt.md`) land; drafted at `29328ad3`. Built and reviewed as the second commit of one batch with slice 1; one broad gate for both. Re-verify the anchors in section 12 at the build base.
**Number:** none. The work is under #2089 (the BF-1017 and BF-1024 follow-up). This item allocates no number.
**Dependencies:** BF-1017 slices 2 to 4 (#1909), merged; slice 1 of #1969 and #2089 (same batch).
**Items:** #2089 A4, A5 (no code), B1, B2, D1, D2, D3 (an accepted limit, stated). #2089 can end after this slice.
**Estimated tests:** 6 new test functions (12 cases): 2 functions (8 cases) in the new `tests/test_issue2089_divergence_report.py`, 4 functions (4 cases) in `tests/test_bf1017_alert_persistence.py`; 3 test functions changed in `tests/test_bf1017_alert_persistence.py`; the counts of one test changed in `tests/test_ad1346_admission_file_write_census.py`.

---

## 1. Problem

- `ProactiveCognitiveLoop._emit_divergence_bridge_alert` (`src/probos/proactive.py:4118-4137`) catches `Exception` only. When the post is cancelled, `record_divergence_post` is not called: the raise stays in `_divergence_in_flight` (`src/probos/bridge_alerts.py:929`) and its record stays the key's record, so a later detection that the record holds raises nothing, though the post may not have been made (#2089 A4).
- `record_divergence_post` iterates a copy of `_divergence_in_flight` (`bridge_alerts.py:959`). The loop changes values of existing keys only, so the copy serves no purpose. The two-order test (`tests/test_bf1017_thread_ownership.py:413-428`) is the only test of the loop (#2089 B2).
- No test checks that `init_communication` passes `divergence_similarity_band` and `divergence_standing_period` to `BridgeAlertService` (`src/probos/startup/communication.py:634-635`). Deleting either keyword passes every test (#2089 B1).
- `bridge_alert_state._set_aside` (`src/probos/bridge_alert_state.py:176-189`) checks a name with `Path.exists` and then calls `os.replace`, which overwrites. A name another runtime creates between the check and the rename loses that runtime's file (#2089 D1).
- `bridge_alert_state.save` (`:227-249`) passes the `mkstemp` descriptor to `os.fdopen`. A failure inside `FileIO` leaves the descriptor open, and on Windows the temporary file then cannot be deleted. A failure after `FileIO` wrapped the descriptor makes `io.open` release it itself (CPython 3.12 `_pyio.py:234-280`, `result.close()` at `:279`), so an unconditional `os.close(fd)` on that path would release a free number, or one another thread has reused (#2089 D2).
- The database backup finds `*.db` files only (`src/probos/infrastructure/backup_inventory.py:272`), so no snapshot holds `bridge_alert_state.json` (#2089 D3).

## 2. Solution

- **A4.** A `CancelledError` from `post_bridge_alert` reports None to `record_divergence_post` and propagates. The in-flight entry is removed and the replaced record is put back.
- **B2.** The loop iterates the dict itself. A new test checks all six report orders of three unposted updates.
- **B1.** A test builds the service through the real `init_communication` with non-default band and period. A recording subclass of `BridgeAlertService` is patched into `probos.bridge_alerts`, and the test asserts that both keywords arrive. The startup test's setup becomes a shared helper.
- **D1.** `_set_aside` reserves each name with `os.open(O_CREAT | O_EXCL | O_WRONLY)` and releases the descriptor at once. On `FileExistsError` it tries the next number; then `os.replace` moves the file onto its own empty reservation. A reservation whose rename failed is deleted. The names `.corrupt`, `.corrupt.1`, ... are unchanged.
- **D2.** `save` releases the `mkstemp` descriptor at once and opens the temporary file by name, so `io.open` owns every descriptor it creates.
- **D3.** Both module docstrings state the limit.

Rejected, one line each:
- A `finally` that reports the thread id on cancellation: no id is known at that point.
- Writing in-flight raises to the state file: this adds a section and a format version for an event that happens only at shutdown.
- A no-clobber rename: the standard library has none that holds on both Windows and POSIX (`os.rename` overwrites on POSIX).
- A lock file for the aside name: a second file with its own stale-lock rule.
- `os.close(fd)` after a failed `os.fdopen`: it can release the same descriptor twice (Problem).
- `tempfile.NamedTemporaryFile(delete=False)`: its write is not a point of the AD-1346 file-write scan, and a test cannot make its open fail without patching tempfile internals.
- Backing up named JSON state files: that widens AD-1265's inventory for every owner, which is out of this item's scope.

## 3. Decisions

- **D1 (cancellation, A4).** A cancelled post is reported as not made, under BF-1009's rule that an outcome not known is reported as not posted. The post may already be stored (a commit can complete before the cancellation arrives). The next raise of the key then posts the advisory a second time; it is never counted as posted when it was not stored.
- **D2 (A5).** No change: nothing archives a channel that a Bridge alert posts to (section 11, Ab4).
- **D3 (aside name, D1).** An exclusive create reserves the name. The remaining race is a runtime that stalls between its reservation and its rename until the other runtime has written a new state file. It moves that new file onto its reserved name: both files are kept, and the state path is absent until either runtime writes again. This is stated in the module docstring.
- **D4 (descriptor, D2).** The open by name runs after the descriptor is released. The name was created by `mkstemp` in the vessel's own data directory, so the window between release and open is reachable only by a same-user process (the same reach as the state file itself).
- **D5 (backup, D3).** Accepted limit. A data directory restored without the file starts as at first boot: no suppression and no standing advisory, so alerts are raised again.

## 4. Consumers

- `record_divergence_post`: called by `_emit_divergence_bridge_alert` (`proactive.py:4137`) and by tests. A cancellation now adds a report of None; nothing else changes.
- `bridge_alert_state.load` (through `BridgeAlertService._load_state`, `bridge_alerts.py:408-410`): same return values. Aside names are taken in the same order.
- `bridge_alert_state.save` (through `_write_state`, `bridge_alerts.py:368-405`, and `save_state` at shutdown, `startup/shutdown.py:1702-1704`): same return values and logs.
- The AD-1346 file-write census (`tests/test_ad1346_admission_file_write_census.py`): counts `open` 24, `unlink` 73, `fdopen` 10; files 78.
- `init_communication`: unchanged; the B1 test reads it.

## 5. Tests

New file `tests/test_issue2089_divergence_report.py`, 2 functions, 8 cases:

- N1 `test_a_cancelled_post_puts_back_the_record_its_raise_replaced` (2 cases: first_raise, update). Uses the real loop, `WardRoomRouter`, `WardRoomService` (database under `tmp_path`) and service. The test cancels the task while `create_thread` / `create_post` waits on an event. The cancellation reaches the test; a later detection raises again (a new thread, or one update post in the first thread).
- N2 `test_three_unposted_updates_put_back_the_posted_record_in_every_report_order` (6 cases). After each report order, a retry is an update into `thread-1` from similarity 0.13.

New in `tests/test_bf1017_alert_persistence.py`, 4 functions, 4 cases:

- N3 `test_an_aside_name_created_before_its_reservation_is_skipped` (1). Another runtime's `.corrupt` is byte-equal afterwards; the undecodable file is at `.corrupt.1`.
- N4 `test_a_failed_rename_deletes_its_reservation_and_leaves_the_file` (1).
- N5 `test_a_failed_open_of_the_temporary_file_leaves_no_descriptor_and_no_file` (1). `save` returns False and the directory is empty. The `mkstemp` descriptor either raises on `os.fstat` or now names another file.
- N6 `test_init_communication_passes_the_divergence_settings_to_the_service` (1).

Changed in `tests/test_bf1017_alert_persistence.py`:
- `test_a_failed_check_of_an_aside_name_leaves_the_file_and_raises_nothing`: the refusal moves from `Path.exists` to the reservation (`os.open`).
- `test_a_failed_write_raises_nothing_and_the_next_change_writes_the_state`: the module's `os` is the `_Os` proxy (real functions, `replace` refused).
- `test_init_communication_loads_and_writes_the_state_file`: runs through the shared helpers `_communication_config` / `_communication`; assertions unchanged.

Changed in `tests/test_ad1346_admission_file_write_census.py`: the counts `unlink`, `open` and `fdopen`, and one comment.

No test sleeps on a clock. N1 bounds its one wait with `asyncio.wait_for` (`_GATE_WAIT`, 5 s).

Focused check:
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_issue2089_divergence_report.py tests/test_bf1017_alert_persistence.py tests/test_bf1017_thread_ownership.py tests/test_bf1017_divergence_standing.py tests/test_ad576_llm_unavailability.py tests/test_bridge_alerts.py tests/test_ad580_alert_feedback.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1265_backup_coverage.py tests/test_ad1187_agent_work_pull.py tests/test_ad1270e2h_emergence_models.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py
```

How the set was built: ripgrep over `tests/` for `_emit_divergence_bridge_alert|record_divergence_post|_divergence_in_flight|bridge_alert_state|init_communication\(|divergence_similarity_band|divergence_standing_period|backup_inventory`. The set keeps the files that drive the producer, the service or the state file, the two callers of `init_communication`, the file-write census, the backup coverage test (it reads every `src` file for `*.db` literals) and the emergence config models. Limit: `test_ad1265_retention.py`, `test_ad1265_snapshot_integrity.py`, `test_ad1265_backup_scheduler.py`, `test_ad1340_s1_restore_reset.py`, `test_ad1296_working_dir_ownership.py`, `test_ad1326_procedure_ledger.py`, `test_ad1152_agentic_correlation.py` and `test_ad1270e1_config_facade.py` match on words this slice changes only in docstrings, and they run in the broad gate.

## 6. Implementation

### Section 1: `src/probos/proactive.py`

**P-PR-1**

SEARCH:
```python
        BF-1017 S3 (#1909): ``post_bridge_alert`` returns a thread id, the empty string (no readable id) or None.
        ``record_divergence_post`` gets that value, or None for an ``Exception``; a ``CancelledError`` gets no call.
        """
```
REPLACE:
```python
        BF-1017 S3 (#1909): ``post_bridge_alert`` returns a thread id, the empty string (no readable id) or None.
        ``record_divergence_post`` gets that value, or None for an ``Exception``. #2089 A4: a ``CancelledError`` also
        reports None, which removes the raise's in-flight entry and puts back the record it replaced, and then
        propagates. The cancelled post may be stored (its commit can complete before the cancellation arrives); the
        next raise of the key then posts the advisory a second time, as after a failed post (BF-1009's rule).
        """
```

**P-PR-2**

SEARCH:
```python
            try:
                thread_id = await rt.ward_room_router.post_bridge_alert(alert)
            except Exception:  # BF-1017 S3: log and degrade; record_divergence_post then gets None (D6)
```
REPLACE:
```python
            try:
                thread_id = await rt.ward_room_router.post_bridge_alert(alert)
            except asyncio.CancelledError:  # #2089 A4: report the post as not made, then let the cancellation through
                rt.bridge_alerts.record_divergence_post(alert, None)
                raise
            except Exception:  # BF-1017 S3: log and degrade; record_divergence_post then gets None (D6)
```

### Section 2: `src/probos/bridge_alerts.py`

**P-BA-1** (the docstring of `record_divergence_post`)

SEARCH:
```python
        ``thread_id`` is what ``WardRoomRouter.post_bridge_alert`` returned, None also when it raised. A string (the
        id of the thread it counts the alert as posted in, or the empty string): the raise's
```
REPLACE:
```python
        ``thread_id`` is what ``WardRoomRouter.post_bridge_alert`` returned, None also when it raised or was cancelled
        (#2089 A4). A string (the id of the thread it counts the alert as posted in, or the empty string): the raise's
```

**P-BA-2** (B2)

SEARCH:
```python
        # BF-1017 S3 r1: entries whose predecessor is this unposted raise take this raise's predecessor
        for other_id, (pending, predecessor) in list(self._divergence_in_flight.items()):
```
REPLACE:
```python
        # BF-1017 S3 r1: entries whose predecessor is this unposted raise take this raise's predecessor. #2089 B2: the
        # loop replaces values of keys it iterates and adds or removes no key, so it iterates the dict itself.
        for other_id, (pending, predecessor) in self._divergence_in_flight.items():
```

### Section 3: `src/probos/bridge_alert_state.py`

**P-ST-1** (module docstring)

SEARCH:
```python
Failures. ``load`` returns an empty state for a missing file and raises nothing. It logs at ERROR a file it cannot
read, and a file it cannot decode as version 1, which it tries to rename to the first name of ``<name>.corrupt``,
``<name>.corrupt.1``, and on, that does not exist when checked; when that fails the file stays in place. It drops a
record with a bad field and logs the count at WARNING. ``save`` logs a failed write at WARNING and tries to delete its
temporary file; a delete that fails leaves that file. A failure of ``os.fdopen`` can leave its descriptor open; while
it is open, the delete fails on Windows (the file stays) and removes the name on POSIX.
"""
```
REPLACE:
```python
Failures. ``load`` returns an empty state for a missing file and raises nothing. It logs at ERROR a file it cannot
read, and a file it cannot decode as version 1, which it tries to move aside (``_set_aside``): it reserves the first of
``<name>.corrupt``, ``<name>.corrupt.1``, and on, that it can create as a new file (``os.O_EXCL``), and renames the file
onto that name; when the rename fails it deletes the name it reserved, and the file stays in place. It drops a record
with a bad field and logs the count at WARNING. ``save`` logs a failed write at WARNING and tries to delete its
temporary file; a delete that fails leaves that file. ``save`` releases the descriptor of ``tempfile.mkstemp`` before
it opens the temporary file by name, so no failure leaves a descriptor that holds the file (#2089 D2).

Two runtimes on one data directory (the interactive shell takes no pidfile; F-286 on #1523) that both find the file
undecodable each reserve their own name, and the second rename finds no file and is logged. A runtime that stalls
between its reservation and its rename until the other has written a new state file moves that new file onto its
reserved name: both files are kept, and the state path is absent until the next write of either runtime (#2089 D1).

Backup (#2089 D3, an accepted limit). The database backup (AD-466, AD-1265; ``infrastructure/backup_inventory.py``)
copies ``*.db`` files only, so no snapshot holds this file. A data directory restored without it starts with the state
of a first boot: no suppression and no standing advisory, so alerts are raised again.
"""
```

**P-ST-2** (D1)

SEARCH:
```python
def _set_aside(path: Path) -> Path | None:
    """Rename ``path`` to the first of ``<name>.corrupt``, ``<name>.corrupt.1``, ... that does not exist when checked
    (``os.replace`` overwrites a name created after the check); None when a check or the rename fails (``path`` stays)."""
    try:
        aside = path.with_name(path.name + ".corrupt")
        number = 0
        while aside.exists():
            number += 1
            aside = path.with_name(f"{path.name}.corrupt.{number}")
        os.replace(path, aside)
    except OSError:
        logger.error("BF-1017 S4: the undecodable state file %s could not be renamed", path, exc_info=True)
        return None
    return aside
```
REPLACE:
```python
def _set_aside(path: Path) -> Path | None:
    """Rename ``path`` onto the first of ``<name>.corrupt``, ``<name>.corrupt.1``, ... that this call reserves.

    #2089 D1: a name is reserved by creating it with ``os.O_CREAT | os.O_EXCL``, which raises ``FileExistsError`` when
    the name exists, also when another process created it a moment before; the next number is then tried, and
    ``os.replace`` moves ``path`` onto the empty file this call created. Returns None when a reservation raises another
    ``OSError`` or the rename fails (``path`` stays); a name reserved for a rename that failed is deleted, and a delete
    that fails leaves that empty file.
    """
    aside = path.with_name(path.name + ".corrupt")
    reserved = False
    try:
        number = 0
        while True:
            try:
                os.close(os.open(aside, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                break
            except FileExistsError:
                number += 1
                aside = path.with_name(f"{path.name}.corrupt.{number}")
        reserved = True
        os.replace(path, aside)
    except OSError:
        logger.error("BF-1017 S4: the undecodable state file %s could not be renamed", path, exc_info=True)
        if reserved:
            with contextlib.suppress(OSError):
                os.unlink(aside)
        return None
    return aside
```

**P-ST-3** (D2)

SEARCH:
```python
    Returns True when the file was replaced. On a failure it logs a WARNING, tries to delete the temporary file and
    returns False. A delete that fails leaves the temporary file. A failure of ``os.fdopen`` can leave the descriptor
    open; while it is open, the delete fails on Windows (the file stays) and removes the name on POSIX.
    """
    tmp: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(document, handle, sort_keys=True)
```
REPLACE:
```python
    Returns True when the file was replaced. On a failure it logs a WARNING, tries to delete the temporary file and
    returns False. A delete that fails leaves the temporary file. #2089 D2: the descriptor ``tempfile.mkstemp`` returns
    is released at once and the temporary file is opened by name, so ``open`` owns the only descriptor this write
    holds, and a failed open holds none.
    """
    tmp: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent))
        os.close(fd)  # #2089 D2: the name is reserved; the open below owns its own descriptor
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(document, handle, sort_keys=True)
```

### Section 4: `src/probos/infrastructure/backup_inventory.py`

**P-BI-1** (D3)

SEARCH:
```python
Pruning ``backup_root`` is unconditional and deliberately NOT a config
field: a typo must not be able to re-arm recursive self-inclusion.
"""
```
REPLACE:
```python
Pruning ``backup_root`` is unconditional and deliberately NOT a config
field: a typo must not be able to re-arm recursive self-inclusion.

**Only databases are backed up** (#2089 D3, an accepted limit). Discovery
finds ``*.db`` files, so a JSON state file in the data directory, such as
``bridge_alert_state.json`` (BF-1017 S4) or ``image_budget.json``
(AD-730-2-1), is in no snapshot. A data directory restored without such a
file starts its owner from the state of a first boot.
"""
```

### Section 5: `tests/test_bf1017_alert_persistence.py`

**P-TP-1** (imports)

SEARCH:
```python
import asyncio
import dataclasses
import json
import logging
import os
from pathlib import Path
```
REPLACE:
```python
import asyncio
import contextlib
import dataclasses
import json
import logging
import os
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path
```

**P-TP-2** (the `os` proxy)

SEARCH:
```python
def _state_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == STATE_LOGGER]
```
REPLACE:
```python
def _state_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == STATE_LOGGER]


class _Os:
    """``probos.bridge_alert_state``'s ``os`` in a test: the real module, with the functions given by name replaced."""

    def __init__(self, **replaced: Any) -> None:
        self._replaced = replaced

    def __getattr__(self, name: str) -> Any:
        return self._replaced[name] if name in self._replaced else getattr(os, name)
```

**P-TP-3** (the reservation is the check; N3 and N4)

SEARCH:
```python
def test_a_failed_check_of_an_aside_name_leaves_the_file_and_raises_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    path.write_bytes(b"{not json")
    real_exists = Path.exists

    def exists(self: Path, *args: Any, **kwargs: Any) -> bool:
        if self.name.startswith(STATE_FILENAME + ".corrupt"):
            raise PermissionError("the aside name cannot be checked")  # test value
        return real_exists(self, *args, **kwargs)

    monkeypatch.setattr(Path, "exists", exists)
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert [r.levelno for r in _state_records(caplog)] == [logging.ERROR, logging.ERROR]
    assert path.read_bytes() == b"{not json"
    assert [p.name for p in tmp_path.iterdir()] == [STATE_FILENAME]
    assert svc.list_suppressed() == []
```
REPLACE:
```python
def test_a_failed_check_of_an_aside_name_leaves_the_file_and_raises_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    path.write_bytes(b"{not json")

    def refuse(target: Any, flags: int, *args: Any) -> int:
        raise PermissionError("the aside name cannot be created")  # test value

    monkeypatch.setattr("probos.bridge_alert_state.os", _Os(open=refuse))  # #2089 D1: the reservation is the check
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert [r.levelno for r in _state_records(caplog)] == [logging.ERROR, logging.ERROR]
    assert path.read_bytes() == b"{not json"
    assert [p.name for p in tmp_path.iterdir()] == [STATE_FILENAME]
    assert svc.list_suppressed() == []


def test_an_aside_name_created_before_its_reservation_is_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    path.write_bytes(b"{not json")
    first_aside = tmp_path / (STATE_FILENAME + ".corrupt")

    def open_after_another_runtime(target: Any, flags: int, *args: Any) -> int:
        if Path(target) == first_aside and not first_aside.exists():
            first_aside.write_bytes(b"another runtime's copy")  # test value: it takes the name first
        return os.open(target, flags, *args)

    monkeypatch.setattr("probos.bridge_alert_state.os", _Os(open=open_after_another_runtime))
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert [r.levelno for r in _state_records(caplog)] == [logging.ERROR]  # the undecodable file, once
    assert first_aside.read_bytes() == b"another runtime's copy"
    assert (tmp_path / (STATE_FILENAME + ".corrupt.1")).read_bytes() == b"{not json"
    assert not path.exists()


def test_a_failed_rename_deletes_its_reservation_and_leaves_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    path.write_bytes(b"{not json")

    def refuse(src: Any, dst: Any) -> None:
        raise PermissionError("the file is held by another process")  # test value

    monkeypatch.setattr("probos.bridge_alert_state.os", _Os(replace=refuse))
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert [r.levelno for r in _state_records(caplog)] == [logging.ERROR, logging.ERROR]
    assert [p.name for p in tmp_path.iterdir()] == [STATE_FILENAME]  # the reserved name is deleted
    assert path.read_bytes() == b"{not json"
    assert svc.list_suppressed() == []
```

**P-TP-4** (the failed-write test reads the proxy)

SEARCH:
```python
    monkeypatch.setattr(
        "probos.bridge_alert_state.os", SimpleNamespace(fdopen=os.fdopen, replace=refuse, unlink=os.unlink)
    )
```
REPLACE:
```python
    monkeypatch.setattr("probos.bridge_alert_state.os", _Os(replace=refuse))
```

**P-TP-5** (N5; the startup helpers; N6)

SEARCH:
```python
# ---------------------------------------------------------------- startup and shutdown


async def test_init_communication_loads_and_writes_the_state_file(tmp_path: Path) -> None:
    from probos.config import SystemConfig
    from probos.startup.communication import init_communication
    from probos.substrate.registry import AgentRegistry

    path = tmp_path / STATE_FILENAME
    path.write_text(json.dumps({"version": 1, "muted": [KEY_AK]}), encoding="utf-8")
    config = SystemConfig()
    config.bridge_alerts.enabled = True
    config.ward_room.enabled = True
    for section in ("workforce", "persistent_tasks", "assignments", "cognitive_journal", "knowledge_edges", "skill_requests"):
        getattr(config, section).enabled = False
    tasks: list[asyncio.Task[Any]] = []

    async def unused(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unrelated startup activity must stay disabled")

    comm = await init_communication(
        config=config,
        data_dir=tmp_path,
        checkpoint_dir=tmp_path / "checkpoints",
        registry=AgentRegistry(),
        identity_registry=None,
        episodic_memory=None,
        hebbian_router=None,
        emit_event_fn=lambda *a, **k: None,
        process_natural_language_fn=unused,
        register_workforce_resources_fn=unused,
        journal_prune_loop_fn=unused,
        event_log_reader=None,
        event_log_audit_sink=None,
        background_register=tasks.append,
    )
    try:
        assert comm.bridge_alerts is not None
        assert comm.bridge_alerts.list_suppressed() == [{"dedup_key": KEY_AK, "mode": "muted"}]
        comm.bridge_alerts.mute_alert(OTHER_KEY)
        assert _file(path)["muted"] == sorted([KEY_AK, OTHER_KEY])
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await comm.ward_room.stop_prune_loop()
        for item in reversed(dataclasses.fields(comm)):
            stop = getattr(getattr(comm, item.name), "stop", None)
            if callable(stop):
                await stop()
```
REPLACE:
```python
def test_a_failed_open_of_the_temporary_file_leaves_no_descriptor_and_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from probos import bridge_alert_state

    made: list[tuple[int, tuple[int, int]]] = []
    real_mkstemp = tempfile.mkstemp

    def mkstemp(*args: Any, **kwargs: Any) -> tuple[int, str]:
        fd, name = real_mkstemp(*args, **kwargs)
        held = os.fstat(fd)
        made.append((fd, (held.st_dev, held.st_ino)))
        return fd, name

    def refuse_open(*args: Any, **kwargs: Any) -> Any:
        raise OSError("the temporary file cannot be opened")  # test value

    monkeypatch.setattr(tempfile, "mkstemp", mkstemp)
    monkeypatch.setattr(bridge_alert_state, "open", refuse_open, raising=False)  # the module's open, not the builtin
    with caplog.at_level(logging.WARNING, logger=STATE_LOGGER):
        assert bridge_alert_state.save(tmp_path / STATE_FILENAME, {"version": 1}) is False
    [(fd, identity)] = made
    assert [r.levelno for r in _state_records(caplog)] == [logging.WARNING]
    assert list(tmp_path.iterdir()) == []  # deleted; on Windows a descriptor still held would keep the file
    with contextlib.suppress(OSError):  # an OSError: the descriptor is released
        reused = os.fstat(fd)
        assert (reused.st_dev, reused.st_ino) != identity  # the number now names another file


# ---------------------------------------------------------------- startup and shutdown


def _communication_config() -> Any:
    """A ``SystemConfig`` with the Ward Room and Bridge Alerts on and every unrelated startup activity off."""
    from probos.config import SystemConfig

    config = SystemConfig()
    config.bridge_alerts.enabled = True
    config.ward_room.enabled = True
    for section in ("workforce", "persistent_tasks", "assignments", "cognitive_journal", "knowledge_edges", "skill_requests"):
        getattr(config, section).enabled = False
    return config


@contextlib.asynccontextmanager
async def _communication(config: Any, data_dir: Path) -> AsyncIterator[Any]:
    """The real ``init_communication`` over ``data_dir``; afterwards its tasks are cancelled and its services stopped."""
    from probos.startup.communication import init_communication
    from probos.substrate.registry import AgentRegistry

    tasks: list[asyncio.Task[Any]] = []

    async def unused(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unrelated startup activity must stay disabled")

    comm = await init_communication(
        config=config,
        data_dir=data_dir,
        checkpoint_dir=data_dir / "checkpoints",
        registry=AgentRegistry(),
        identity_registry=None,
        episodic_memory=None,
        hebbian_router=None,
        emit_event_fn=lambda *a, **k: None,
        process_natural_language_fn=unused,
        register_workforce_resources_fn=unused,
        journal_prune_loop_fn=unused,
        event_log_reader=None,
        event_log_audit_sink=None,
        background_register=tasks.append,
    )
    try:
        yield comm
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await comm.ward_room.stop_prune_loop()
        for item in reversed(dataclasses.fields(comm)):
            stop = getattr(getattr(comm, item.name), "stop", None)
            if callable(stop):
                await stop()


async def test_init_communication_loads_and_writes_the_state_file(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    path.write_text(json.dumps({"version": 1, "muted": [KEY_AK]}), encoding="utf-8")
    async with _communication(_communication_config(), tmp_path) as comm:
        assert comm.bridge_alerts is not None
        assert comm.bridge_alerts.list_suppressed() == [{"dedup_key": KEY_AK, "mode": "muted"}]
        comm.bridge_alerts.mute_alert(OTHER_KEY)
        assert _file(path)["muted"] == sorted([KEY_AK, OTHER_KEY])


async def test_init_communication_passes_the_divergence_settings_to_the_service(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    received: list[dict[str, Any]] = []

    class _Recorded(BridgeAlertService):
        """The real service; it keeps the keyword arguments it was built with."""

        def __init__(self, **kwargs: Any) -> None:
            received.append(kwargs)
            super().__init__(**kwargs)

    monkeypatch.setattr("probos.bridge_alerts.BridgeAlertService", _Recorded)  # read by init_communication's import
    config = _communication_config()
    config.bridge_alerts.divergence_similarity_band = 0.4  # test values; the defaults are 0.15 and 86400.0
    config.bridge_alerts.divergence_standing_period = 1_234.0
    async with _communication(config, tmp_path) as comm:
        assert type(comm.bridge_alerts) is _Recorded  # premise: init_communication built the service it imports
    [kwargs] = received
    assert (kwargs.get("divergence_similarity_band"), kwargs.get("divergence_standing_period")) == (0.4, 1_234.0)
```

### Section 6: `tests/test_ad1346_admission_file_write_census.py`

**P-TC-1**

SEARCH:
```python
        # BF-1017 S4 (#1909) (bridge_alert_state.py): unlink +1 (the temporary file), replace +2 (save, _set_aside), fdopen +1.
        "unlink": 72,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        "replace": 28,
        "rename": 2,
        "open": 22,
        "fdopen": 11,
```
REPLACE:
```python
        # BF-1017 S4 (#1909) (bridge_alert_state.py): unlink +1 (the temporary file), replace +2 (save, _set_aside), fdopen +1.
        # #2089 D1 and D2 (bridge_alert_state.py): open +2 (_set_aside's exclusive create, save's open by name), unlink +1
        # (_set_aside deletes a reservation whose rename failed), fdopen -1 (save opens its temporary file by name).
        "unlink": 73,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        "replace": 28,
        "rename": 2,
        "open": 24,
        "fdopen": 10,
```

### Section 7: `tests/fixtures/ad1346_file_write_census.py`

**P-TF-1**

SEARCH:
```python
    "src/probos/bridge_alert_state.py": System(SHIP, "save writes the suppression state and standing divergence advisories of BridgeAlertService: dedup keys, wall-clock times, similarities, department names and Ward Room thread ids, with no author id (D239), through a temporary file it tries to delete after a failed write; load tries to rename an undecodable file aside"),
```
REPLACE:
```python
    "src/probos/bridge_alert_state.py": System(SHIP, "save writes the suppression state and standing divergence advisories of BridgeAlertService: dedup keys, wall-clock times, similarities, department names and Ward Room thread ids, with no author id (D239), through a temporary file it opens by name and tries to delete after a failed write; load reserves an aside name with an exclusive create, renames an undecodable file onto it, and deletes the reservation when the rename fails"),
```

### Section 8: `tests/test_issue2089_divergence_report.py` (new file, full)

**P-T-1** (`tests/test_issue2089_divergence_report.py`), CREATE:
```python
"""#2089 (the BF-1017 follow-up), A4 and B2: the divergence producer's report of each post it started.

``ProactiveCognitiveLoop._emit_divergence_bridge_alert`` reports a cancelled post to
``BridgeAlertService.record_divergence_post`` as not made (None) and lets the cancellation through, so the record the
raise replaced is the key's record again (A4). ``record_divergence_post`` re-points the in-flight entries of a raise
reported as not made while it iterates its map (B2): three unposted updates leave the posted record in every report
order. N1 runs the real loop, router, Ward Room (on a database under ``tmp_path``) and service; no test waits on a
clock.
"""

from __future__ import annotations

import asyncio
import itertools
from pathlib import Path
from typing import Any

import pytest

from probos.bridge_alerts import BridgeAlertService
from tests.test_bf1017_divergence_standing import _Clock
from tests.test_bf1017_thread_ownership import (
    TITLE,
    UPDATE_FROM_013,
    _GATE_WAIT,
    _ak,
    _captain_posts,
    _loop,
    _raise,
    _real_ward_room,
    _router,
    _ship_threads,
)

ORDERS = list(itertools.permutations(range(3)))  # the report orders of three updates


@pytest.mark.parametrize("held", ["create_thread", "create_post"], ids=["first_raise", "update"])
async def test_a_cancelled_post_puts_back_the_record_its_raise_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, held: str
) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, _, _ = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)
        if held == "create_post":
            await loop._emit_divergence_bridge_alert(_ak(0.13))  # the advisory's thread, raised at 0.13
            clock.advance(400.0)
        real = getattr(ward_room, held)
        entered, gate = asyncio.Event(), asyncio.Event()

        async def _held(*args: Any, **kwargs: Any) -> Any:
            entered.set()
            await gate.wait()  # never set: the task is cancelled while it waits here, before the write
            return await real(*args, **kwargs)

        monkeypatch.setattr(ward_room, held, _held)
        task = asyncio.create_task(loop._emit_divergence_bridge_alert(_ak(0.40)))
        await asyncio.wait_for(entered.wait(), timeout=_GATE_WAIT)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        monkeypatch.setattr(ward_room, held, real)
        clock.advance(400.0)

        await loop._emit_divergence_bridge_alert(_ak(0.40))  # the cancelled raise's record, had it stayed, holds this

        [thread] = await _ship_threads(ward_room)
        bodies = await _captain_posts(ward_room, thread.id)
        assert thread.title == TITLE
        if held == "create_post":
            assert len(bodies) == 1 and bodies[0].endswith(UPDATE_FROM_013)
        else:
            assert "[update" not in thread.body and bodies == []


@pytest.mark.parametrize("order", ORDERS, ids=["-".join(map(str, order)) for order in ORDERS])
def test_three_unposted_updates_put_back_the_posted_record_in_every_report_order(order: tuple[int, ...]) -> None:
    clock = _Clock()
    service = BridgeAlertService(cooldown_seconds=1.0, clock=clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    updates: list[Any] = []
    for similarity in (0.40, 0.70, 0.40):  # each moves more than the 0.15 band from the raise before it
        clock.advance(10.0)
        updates.append(_raise(service, _ak(similarity)))
    for index in order:
        service.record_divergence_post(updates[index], None)
    clock.advance(10.0)

    retry = _raise(service, _ak(0.40))

    assert (retry.thread_id, retry.detail.endswith(UPDATE_FROM_013)) == ("thread-1", True)
```

### Section 9: `PROGRESS.md`

**P-PG-1** (the entry directly under the title line, which occurs once; above slice 1's entry)

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**#2089 slice 2 (2026-12-08) -- a cancelled divergence post is reported as not made, and the Bridge Alert state file reserves its aside name and holds no descriptor after a failed write.**
- **Cause.** `ProactiveCognitiveLoop._emit_divergence_bridge_alert` caught `Exception` only, so a cancellation left the raise in flight and its record standing, and a later detection that the record held raised nothing (A4). `bridge_alert_state._set_aside` checked a name and then renamed onto it, so a name taken in between was overwritten (D1). `save` handed the `mkstemp` descriptor to `os.fdopen`, and a failure there could leave it open, which kept the temporary file on Windows (D2).
- **Change.** A cancellation reports None to `record_divergence_post` and propagates. `_set_aside` reserves each aside name with an exclusive create, takes the next number when the name exists, and deletes a reservation whose rename failed. `save` releases the `mkstemp` descriptor at once and opens the temporary file by name. `record_divergence_post` iterates its in-flight map without a copy (B2). A test checks that `init_communication` passes both divergence settings (B1). A5 needs no change: nothing archives a channel a Bridge alert posts to.
- **Accepted limits.** A cancelled post may be stored; the advisory is then posted a second time, as after a failed post. A runtime that stalls between its reservation and its rename can move another runtime's new state file aside (both files are kept). No backup snapshot holds the state file (D3). The module docstrings state all three.
- **Tests.** `tests/test_issue2089_divergence_report.py` (2 functions, 8 cases); 4 new and 3 changed tests in `tests/test_bf1017_alert_persistence.py`; the AD-1346 file-write counts (open 24, unlink 73, fdopen 10). Contract `prompts/followup-bridge-alert-residuals.md`.
```

### Section 10: `DECISIONS.md`

**P-DC-1** (the decision directly under the Era V heading; the SEARCH is the ASCII part of the heading line, which occurs once; above slice 1's decision)

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2089 slice 2 -- a cancelled divergence post is reported, and the Bridge Alert state file owns its names and descriptors (2026-12-08)

- **Cancellation (A4).** `_emit_divergence_bridge_alert` reports a cancelled post as None and re-raises. The cancelled post may be stored, so BF-1009's rule (an outcome that is not known is reported as not posted) applies, and the worst outcome is a second post. Rejected: a `finally` that reports a thread id (none is known at cancellation); writing in-flight raises to the state file (a new section for an event of shutdown).
- **Archived channels (A5).** No change. `archive_channel` has two callers, both in `assignment.py`, each archiving the custom channel its assignment created; Bridge alerts post to the ship channel or a department channel, whose lookups skip archived channels.
- **Aside name (D1).** An exclusive create (`os.O_CREAT | os.O_EXCL`) reserves the name, and the rename replaces the empty reservation. Rejected: a no-clobber rename (the standard library has none that holds on both Windows and POSIX); a lock file (a second file with its own stale rule).
- **Descriptor (D2).** The `mkstemp` descriptor is released at once and the file is opened by name. Rejected: `os.close(fd)` after a failed `os.fdopen`, because `io.open` releases the descriptor itself when the failure comes after it wrapped it, so a second release hits a free number or one another thread reused (CPython met both halves: bpo-21058, bpo-39318); `NamedTemporaryFile(delete=False)` (its write is no point of the AD-1346 file-write scan).
- **Backup (D3).** Accepted limit: the database backup copies `*.db` files only, and a data directory restored without `bridge_alert_state.json` starts as at first boot. Covering named state files is a question for the backup inventory (AD-1265), not this item.
```

After P-PG-1 and P-DC-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

Each mutant is applied alone to the tree after both slices are built, and the focused check is run. N1 to N6 are the new functions of section 5.

| # | Mutant | Killed by |
|---|---|---|
| M1 | P-PR-2: the `except asyncio.CancelledError` branch deleted | N1 first_raise, update |
| M2 | P-PR-2: the `raise` in that branch deleted | N1 first_raise, update (the task returns; no `CancelledError` reaches the test) |
| M3 | P-PR-2: that branch reports `""` instead of None | N1 first_raise, update |
| M4 | P-BA-2: the re-pointing loop deleted | N2 orders 0-1-2, 0-2-1, 1-0-2, 1-2-0, 2-0-1; test_bf1017_thread_ownership `test_service_two_unposted_updates_put_back_the_posted_record_in_either_report_order[earlier_first]` |
| M5 | P-BA-2: `list(...)` put back | none: an equivalent mutant (the loop adds and removes no key) |
| M6 | P-ST-2: `os.O_EXCL` removed from the reservation | N3 |
| M7 | P-ST-2: `os.unlink(aside)` after a failed rename deleted | N4 |
| M8 | P-ST-2: `_set_aside` as at `29328ad3` (`Path.exists` check, then `os.replace`) | N3; `test_a_failed_check_of_an_aside_name_leaves_the_file_and_raises_nothing` |
| M9 | P-ST-3: `os.close(fd)` deleted | N5 (Windows: the temporary file stays; POSIX: `os.fstat(fd)` names the same file) |
| M10 | `src/probos/startup/communication.py:635`: the `divergence_standing_period=` keyword deleted | N6 |
| M11 | `src/probos/startup/communication.py:634`: the `divergence_similarity_band=` keyword deleted | N6 |

## 8. What This Does NOT Change

- `WardRoomRouter`, `ThreadManager`, `MessageStore` (slice 1); the other Bridge alert producers in `proactive.py` (`_emit_convergence_bridge_alert`, `_emit_wrong_convergence_bridge_alert`), which report nothing to the service.
- The state file's format, version and name, the aside names and their order, `load`'s return values and log levels.
- The backup inventory's behaviour (docstring only); `image_budget.json` and its owner.
- The shell's missing pidfile (F-286 on #1523).
- Registry counts: architecture `srp-size=93` (`ProactiveCognitiveLoop` and `BridgeAlertService` already carry both triggers, `docs/development/architecture-baseline.yaml:870`, `:348`; `bridge_alert_state.py` has no class over a trigger), `layer-import=0`, `db-connect=30`, `unowned-task=13` (no `create_task` in `src`); store registry `declarations=29, store modules=75, undeclared=46, baselined=46` (no table). The AD-1346 file-write census keeps 78 files and its kinds; its name counts change as in P-TC-1.

## 9. Acceptance Criteria

1. Every block of section 6 applies byte for byte at the build base (after slice 1); every `.py` parses.
2. The focused check (section 5) passes, with N1 to N6 (12 cases) passing.
3. M1 to M4 and M6 to M11 are each killed by the tests named in section 7; M5 is equivalent.
4. `scripts/check_architecture_principles.py` reports the counts of section 8.
5. One broad gate with a receipt, shared with slice 1 (the orchestrator's).
6. After the merge, the live check in section 12 holds.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

Properties for the Diff Reviewer:
1. In `_emit_divergence_bridge_alert`, a `CancelledError` from `post_bridge_alert` leads to exactly one `record_divergence_post(alert, None)` and then the same exception propagates; the `Exception` path and the return path are as at the base.
2. The loop of `record_divergence_post` assigns only to keys it iterates and adds or removes none.
3. Every name `_set_aside` passes to `os.replace` was created by the same call with `O_CREAT | O_EXCL`. `FileExistsError` moves to the next number; any other `OSError` returns None with `path` in place; a name reserved for a rename that failed is unlinked; the aside names and their order are as at the base.
4. In `save`, no path leaves the `mkstemp` descriptor held and no path releases a descriptor twice; every failure after `mkstemp` tries to delete the temporary file.
5. The tests cross the real code: N1 the real loop, router, Ward Room and service; N6 the real `init_communication`; N3 to N5 the real `_set_aside` / `save` with only an `os` function or the module's `open` replaced.
6. Docstrings, comments and tracker lines state only what the code does; the counts in `test_ad1346_admission_file_write_census.py` equal the scan's.
7. No new task, connection, cross-layer import or class over a size trigger.

PR body (the orchestrator ends #2089 by hand after the live check, with the A5 comment):
```
#2089 slice 2: ProactiveCognitiveLoop._emit_divergence_bridge_alert reports a cancelled post to record_divergence_post as not made and lets the cancellation through (A4); record_divergence_post iterates its in-flight map without a copy (B2); a test checks that init_communication passes both divergence settings to BridgeAlertService (B1). bridge_alert_state reserves each aside name with an exclusive create and deletes a reservation whose rename failed (D1), and save releases the mkstemp descriptor before it opens the temporary file by name (D2). The backup limit (D3) is stated in the bridge_alert_state and backup_inventory docstrings; A5 needs no code.

Refs #2089
```

Tracking: `PROGRESS.md` (P-PG-1), `DECISIONS.md` (P-DC-1), the AD/BF ledger pair regenerated.

## 10. Verified Against Codebase (2026-12-08, base `29328ad3`)

- `src/probos/proactive.py`: `import asyncio` `:5`; `_emit_divergence_bridge_alert` 4118-4137 (docstring 4121-4122, post `:4134`, `except Exception` 4135-4136, report `:4137`).
- `src/probos/bridge_alerts.py`: `raise_reason` 76-88 (band `:82`); `update_note` 90-98; `__init__` 143-157 (keyword-only band and period 150-153); `_divergence_in_flight` `:184`; `_settled_standing` 355-366; `check_divergence` 875-932 (one alert at most; ADVISORY, `department=None` 917-926; in-flight `:929`); `record_divergence_post` 934-967 (docstring `:937`, loop comment `:958`, loop 959-961).
- `src/probos/bridge_alert_state.py`: docstring 1-17; imports 21-30 (`contextlib` `:21`, `os` `:25`, `tempfile` `:26`); `_set_aside` 176-189; `load` 192-224 (`_set_aside` `:209`); `save` 227-249 (`mkstemp` `:237`, `fdopen` `:238`, `replace` `:240`, `unlink` `:248`).
- `src/probos/startup/communication.py:623-637` (the import inside the function `:626`; the two keywords 634-635).
- `src/probos/config_models/emergence.py:117-130` (defaults 0.15 and 86400.0).
- `src/probos/ward_room_router.py:1236-1244` (channel choice), `:1249-1250` (update path).
- `src/probos/ward_room/channels.py`: `archive_channel` 303-311; `get_channel_by_department` 330-337 (archived filter `:336`); `get_channel_by_type` 348-355 (`:354`). `src/probos/ward_room/service.py:327-330`.
- `src/probos/assignment.py`: custom channel 189-195; `complete_assignment` `:375` (archive `:396`); `dissolve_assignment` `:411` (archive `:430`).
- `src/probos/ward_room/threads.py:832-855`: `archive_dm_messages` (DM channels only).
- `src/probos/infrastructure/backup_inventory.py`: docstring 1-34; `discover` `:250`, `rglob("*.db")` `:272`. `docs/development/config-reference.md:1991` (`image_budget.json` in the data directory).
- Tests read: `tests/test_bf1017_alert_persistence.py` 1-75, 255-571; `tests/test_bf1017_thread_ownership.py` 1-176, 300-599; `tests/test_bf1017_divergence_standing.py` 22-73; `tests/test_ad1346_admission_file_write_census.py` 1-200; `tests/fixtures/ad1346_file_write_census.py` 1-16, 38-54, 85-101, 236-238; `tests/test_ad1265_backup_coverage.py` 49-74 (the `*.db` literal pattern needs a quote; the new docstrings quote none).
- CPython 3.12.13 (`d:/ProbOS/.venv/pyvenv.cfg`): `Lib/_pyio.py` 234-280 (`result.close()` `:279`); `Lib/tempfile.py` 577-584 (`NamedTemporaryFile` hands its descriptor to `io.open` through `opener`).
- `PROGRESS.md:1`, `DECISIONS.md:11`: each anchor once.

## 11. Absence Verified (2026-12-08)

- **Ab1. CLAIM:** no test asserts that a cancelled divergence post gets no report.
  - RUN: ripgrep `CancelledError` over `src/probos/proactive.py`, `src/probos/bridge_alerts.py`, `tests/test_bf1017*.py`, `tests/test_bridge_alerts.py`.
  - FOUND: `proactive.py:753`, `:1093`, `:1107` (other loops), `:4122` (the docstring this slice changes); none in those tests.
  - HOLDS: yes.
- **Ab2. CLAIM:** no test checks more than two report orders (the outline's six-order test does not exist).
  - RUN: ripgrep `order|permutations` over `tests/test_bf1017*.py`.
  - FOUND: `test_bf1017_thread_ownership.py:413`, `:414`, `:422` only.
  - HOLDS: yes (N2 adds it).
- **Ab3. CLAIM:** no backup page exists under `docs/`.
  - RUN: Glob `docs/**/*backup*`; ripgrep `[Bb]ackup` over `docs/getting-started`, `docs/guide`, `docs/operations`, `docs/architecture`, `docs/reference`.
  - FOUND: none; `docs/development/config-reference.md:199-200`, `:1465-1472` list config fields only.
  - HOLDS: yes (the limit goes into the two module docstrings).
- **Ab4. CLAIM:** nothing archives a ship or department channel.
  - RUN: ripgrep `archive_channel` over `src`, `tests`; ripgrep `UPDATE channels` over `src`.
  - FOUND: `assignment.py:396`, `:430`; `service.py:327`, `:330`; `channels.py:303`; `tests/fixtures/ad1346_store_census.py:315`; `UPDATE channels` at `channels.py:308` only.
  - HOLDS: yes.
- **Ab5. CLAIM:** only `test_bf1017_alert_persistence.py` replaces the module's `os`, and no test reads the source of the changed functions.
  - RUN: ripgrep `bridge_alert_state` over `tests`; ripgrep `getsource\(.*(_emit_divergence|record_divergence_post|_set_aside|bridge_alert_state)` over `tests`.
  - FOUND: the census module `:238`, the census test `:167`, `:178`, and `test_bf1017_alert_persistence.py` (`:426` the `os` namespace); no `getsource` match.
  - HOLDS: yes.
- **Ab6. CLAIM:** `init_communication` is called by two test files.
  - RUN: grep `-rlE "init_communication\("` over `tests`.
  - FOUND: `test_ad1187_agent_work_pull.py`, `test_bf1017_alert_persistence.py`.
  - HOLDS: yes (both in the focused check).

## 12. Check again at build time

- Each SEARCH occurs exactly once on the tree after slice 1, in particular `# ProbOS Progress`, `Civilization (Phases 31-36)`, the two `proactive.py` blocks and P-TC-1.
- The census counts at the build base are `unlink` 72, `open` 22, `fdopen` 11. If BF-1047 changed them, recount the scan and carry its numbers into P-TC-1 (the deltas stay +1, +2, -1).
- `scripts/check_architecture_principles.py` counts after the build equal section 8.

Live check (the Captain, after deploy and restart; data in `%LOCALAPPDATA%\ProbOS\data`):
1. Before the restart, note any `bridge_alert_state.json.corrupt*` files and their sizes. After it, each is byte-equal (same size and time), and no new one appears.
2. After the restart, change a suppression (`/alert mute <key>`), then list `%LOCALAPPDATA%\ProbOS\data` for files whose names start with `tmp` and were created after the restart. Expected: none.
3. Search `%LOCALAPPDATA%\ProbOS\data\logs\probos.log` for `could not be renamed` and `Bridge Alert state file` with `was not written`. Expected: no lines.
4. Restart again; `/alert list` shows the mute (BF-1017 S4 behaviour, unchanged).

Counts as repaired: 1 to 4 hold. The cancellation (A4) and the injected file faults (D1, D2) are not reachable on demand on the live vessel; N1 to N5 carry them.

## 13. Prior Art and Blind Spots

- External: CPython met both halves of D2 in `tempfile`: bpo-21058 (a descriptor left open when `fdopen` failed, https://www.python.org/pipermail/python-checkins/2014-March/129144.html) and bpo-39318 (a double release when the release ran after the file object owned the descriptor, https://bugs.python.org/issue39318). Adopted: the descriptor's owner is never in doubt (release at once, open by name), which is the effect `tempfile` gets with its `opener` (`Lib/tempfile.py:577-584`). The exclusive create is the standard POSIX reservation idiom (`mkstemp` uses it); adopted for D1. `docs/research/reference-projects.md` was not examined: the item is plumbing in two modules.
- Blind spots, one line each:
  - A reservation whose `os.open` succeeds and whose `os.close` raises leaves an empty aside file (not deleted: `reserved` is still False); considered, accepted (no reach).
  - A directory with an aside name: `os.open` raises `FileExistsError` on POSIX (the next number is tried) and may raise `PermissionError` on Windows (the file stays in place and is logged); accepted.
  - The window between releasing the `mkstemp` descriptor and opening the file by name is reachable only by a same-user process in the vessel's data directory (D4).
  - In-flight entries no longer grow through cancelled posts (A4), which was the growth B2's finding named; direct callers of `check_divergence` without a report still add entries (out of scope).
  - `image_budget.json` has the same backup limit; it is named in the backup docstring and not changed.
