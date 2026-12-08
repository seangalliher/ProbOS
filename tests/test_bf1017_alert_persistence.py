"""BF-1017 S4 (#1909): the Bridge Alert state survives a restart.

``BridgeAlertService`` writes AD-580's suppression and the standing divergence advisories to
``bridge_alert_state.json`` in wall-clock times (``probos.bridge_alert_state``). A second service over the same file
reads them back into its own monotonic times: each restart below builds one whose monotonic clock starts at 50.0
(the first starts at 1000.0) and advances the shared wall clock by the downtime.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import logging
import os
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.bridge_alerts import BridgeAlertService
from tests.test_bf1017_divergence_standing import KEY_AK, KEY_AM, _Clock, _detection
from tests.test_bf1017_thread_ownership import (
    TITLE,
    UPDATE_FROM_013,
    _captain_posts,
    _loop,
    _real_ward_room,
    _router,
    _ship_threads,
)

STATE_FILENAME = "bridge_alert_state.json"  # pinned: the live data directory holds a file of this name
STATE_LOGGER = "probos.bridge_alert_state"
WALL_START = 1_765_000_000.0  # test value
OTHER_KEY = "vitals:test-pool"  # a key of another producer; test value


def _service(path: Path, mono: _Clock, wall: _Clock, **kwargs: Any) -> BridgeAlertService:
    kwargs.setdefault("cooldown_seconds", 1.0)
    return BridgeAlertService(clock=mono, wall_clock=wall, state_path=path, **kwargs)


def _restart(path: Path, wall: _Clock, downtime: float, **kwargs: Any) -> tuple[BridgeAlertService, _Clock]:
    """A new service over ``path`` after ``downtime`` wall seconds; its monotonic clock starts at 50.0."""
    wall.advance(downtime)
    mono = _Clock(50.0)
    return _service(path, mono, wall, **kwargs), mono


def _tick(seconds: float, *clocks: _Clock) -> None:
    for clock in clocks:
        clock.advance(seconds)


def _file(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _ak(similarity: float) -> dict[str, Any]:
    return _detection(("Anvil", "Keiko"), similarity)


def _am(similarity: float) -> dict[str, Any]:
    return _detection(("Anvil", "Meridian"), similarity)


def _state_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == STATE_LOGGER]


class _Os:
    """``probos.bridge_alert_state``'s ``os`` in a test: the real module, with the functions given by name replaced."""

    def __init__(self, **replaced: Any) -> None:
        self._replaced = replaced

    def __getattr__(self, name: str) -> Any:
        return self._replaced[name] if name in self._replaced else getattr(os, name)


# ---------------------------------------------------------------- AD-580 state across a restart


def test_a_muted_key_stays_muted_across_restarts(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    _service(path, mono, wall).mute_alert(KEY_AK)
    second, _ = _restart(path, wall, 600.0)
    assert second.is_suppressed(KEY_AK)
    assert second.check_divergence(_ak(0.13)) == []
    assert {"dedup_key": KEY_AK, "mode": "muted"} in second.list_suppressed()
    second.unmute_alert(KEY_AK)
    third, _ = _restart(path, wall, 60.0)
    assert not third.is_suppressed(KEY_AK)


@pytest.mark.parametrize("downtime, suppressed", [(300.0, True), (1_001.0, False)], ids=["remaining", "expired"])
def test_a_dismissal_keeps_its_wall_clock_expiry_across_a_restart(
    tmp_path: Path, downtime: float, suppressed: bool
) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    _service(path, mono, wall).dismiss_alert(KEY_AK, 1_000.0)
    second, mono2 = _restart(path, wall, downtime)
    assert second.is_suppressed(KEY_AK) is suppressed
    if suppressed:
        assert second.list_suppressed() == [{"dedup_key": KEY_AK, "mode": "dismissed", "remaining_seconds": 700.0}]
        mono2.advance(699.0)
        assert second.is_suppressed(KEY_AK)
        mono2.advance(2.0)
        assert not second.is_suppressed(KEY_AK)
    else:
        assert second.list_suppressed() == []
        assert len(second.check_divergence(_ak(0.13))) == 1


@pytest.mark.parametrize("downtime, raises", [(1_000.0, False), (3_600.0, True)], ids=["running", "elapsed"])
def test_a_key_marked_done_keeps_its_clean_period_across_a_restart(
    tmp_path: Path, downtime: float, raises: bool
) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    first = _service(path, mono, wall, resolve_clean_period=3_600.0)
    assert len(first.check_divergence(_ak(0.13))) == 1
    first.resolve_alert(KEY_AK)
    _tick(3_000.0, mono, wall)
    assert first.check_divergence(_ak(0.13)) == []  # suppressed; this detection is written (3000 s >= 60 s)
    second, _ = _restart(path, wall, downtime)
    alerts = second.check_divergence(_ak(0.13))
    assert len(alerts) == int(raises)  # the gap runs from the stored detection, not from the time marked done
    if raises:
        assert "[update" not in alerts[0].detail


def test_a_stored_time_after_the_wall_clock_reads_as_now(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    _service(path, mono, wall, resolve_clean_period=3_600.0).resolve_alert(KEY_AK)
    second, mono2 = _restart(path, wall, -7_200.0, resolve_clean_period=3_600.0)  # the wall clock was set back
    [entry] = second.list_suppressed()
    assert entry["clean_gap_seconds"] == 0.0
    mono2.advance(3_599.0)
    assert second.is_suppressed(KEY_AK)
    mono2.advance(1.0)
    assert not second.is_suppressed(KEY_AK)


# ---------------------------------------------------------------- standing advisories across a restart


async def test_a_standing_advisory_keeps_its_thread_across_a_restart(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    async with _real_ward_room(tmp_path) as ward_room:
        mono, wall = _Clock(1_000.0), _Clock(WALL_START)
        router, _, _ = _router(ward_room)
        first = _service(path, mono, wall, cooldown_seconds=300.0)
        await _loop(first, router)._emit_divergence_bridge_alert(_ak(0.13))
        [thread] = await _ship_threads(ward_room)
        assert thread.title == TITLE
        assert _file(path)["divergence_standing"][KEY_AK]["thread_id"] == thread.id

        second, mono2 = _restart(path, wall, 600.0, cooldown_seconds=300.0)
        assert second.find_matching_keys(KEY_AK) == [KEY_AK]
        router2, _, _ = _router(ward_room)
        loop2 = _loop(second, router2)
        await loop2._emit_divergence_bridge_alert(_ak(0.13))  # held by the stored record
        assert [t.id for t in await _ship_threads(ward_room)] == [thread.id]
        assert await _captain_posts(ward_room, thread.id) == []
        mono2.advance(400.0)
        await loop2._emit_divergence_bridge_alert(_ak(0.40))  # the similarity moved: an update in the stored thread
        assert [t.id for t in await _ship_threads(ward_room)] == [thread.id]
        [body] = await _captain_posts(ward_room, thread.id)
        assert body.endswith(UPDATE_FROM_013)


def test_a_raise_whose_post_is_unreported_is_written_as_the_record_it_replaced(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    first = _service(path, mono, wall)
    [posted] = first.check_divergence(_ak(0.13))
    first.record_divergence_post(posted, "thread-1")
    assert len(first.check_divergence(_am(0.15))) == 1  # AM's first raise: unreported
    _tick(10.0, mono, wall)
    assert len(first.check_divergence(_ak(0.40))) == 1  # AK's update: unreported
    assert len(first.check_divergence(_am(0.40))) == 1  # AM's update of its unreported raise: unreported
    first.mute_alert(OTHER_KEY)  # a write while three posts are awaited
    standing = _file(path)["divergence_standing"]
    assert set(standing) == {KEY_AK}
    assert (standing[KEY_AK]["similarity"], standing[KEY_AK]["thread_id"]) == (0.13, "thread-1")
    second, _ = _restart(path, wall, 60.0)
    [ak] = second.check_divergence(_ak(0.40))
    assert ak.thread_id == "thread-1" and ak.detail.endswith(UPDATE_FROM_013)
    [am] = second.check_divergence(_am(0.40))
    assert am.thread_id is None and "[update" not in am.detail


def test_a_failed_post_of_a_replaced_raise_leaves_the_reported_record_in_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from probos import bridge_alert_state

    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    first = _service(path, mono, wall)
    [posted] = first.check_divergence(_ak(0.13))
    first.record_divergence_post(posted, "thread-1")  # written: AK at 0.13 in thread-1
    _tick(10.0, mono, wall)
    [update_1] = first.check_divergence(_ak(0.40))  # unreported; it replaced the 0.13 record
    _tick(10.0, mono, wall)
    [update_2] = first.check_divergence(_ak(0.70))  # unreported; it replaced update_1's record
    assert update_2.thread_id == "thread-1"
    saves: list[Path] = []
    real_save = bridge_alert_state.save

    def recording_save(target: Path, document: dict[str, Any]) -> bool:
        saves.append(target)
        return real_save(target, document)

    monkeypatch.setattr(bridge_alert_state, "save", recording_save)
    first.record_divergence_post(update_1, None)  # update_2's entry now names the 0.13 record
    assert saves == []  # D5: a report of None writes nothing
    first.mute_alert(OTHER_KEY)  # a write while update_2's post is awaited
    assert saves == [path]
    record = _file(path)["divergence_standing"][KEY_AK]
    assert (record["similarity"], record["thread_id"]) == (0.13, "thread-1")
    second, _ = _restart(path, wall, 60.0)
    [ak] = second.check_divergence(_ak(0.40))
    assert ak.thread_id == "thread-1" and ak.detail.endswith(UPDATE_FROM_013)


def test_a_lapsed_standing_record_is_pruned_at_a_write(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    svc = _service(path, mono, wall, divergence_standing_period=1_000.0, resolve_clean_period=5_000.0)
    for detection, thread in ((_ak(0.13), "thread-1"), (_am(0.15), "thread-2")):
        [alert] = svc.check_divergence(detection)
        svc.record_divergence_post(alert, thread)
    svc.mute_alert(KEY_AK)
    svc.dismiss_alert("dismissed:key", 5_000.0)
    svc.resolve_alert("done:key")
    _tick(600.0, mono, wall)
    assert svc.check_divergence(_am(0.15)) == []  # held: AM's last detection moves to 1600
    _tick(401.0, mono, wall)  # AK: 1001 s since its last detection; AM: 401 s
    svc.save_state()
    assert set(svc._divergence_standing) == {KEY_AM}
    on_disk = _file(path)
    assert set(on_disk["divergence_standing"]) == {KEY_AM}
    assert (on_disk["muted"], set(on_disk["dismissed"]), set(on_disk["resolved"])) == (
        [KEY_AK],
        {"dismissed:key"},
        {"done:key"},
    )
    svc.unmute_alert(KEY_AK)
    [after] = svc.check_divergence(_ak(0.13))
    assert after.thread_id is None and "[update" not in after.detail  # what the lapsed record gives


# ---------------------------------------------------------------- the file


_UNREADABLE = {
    "not_json": b"{not json",
    "not_utf8": b"\xff\xfe\x00",
    "root_not_object": b"[]",
    "section_of_wrong_type": json.dumps({"version": 1, "muted": {KEY_AK: True}}).encode(),
    "version_2": json.dumps({"version": 2, "muted": [KEY_AK]}).encode(),
    "version_string": json.dumps({"version": "1", "muted": [KEY_AK]}).encode(),
    "version_bool": json.dumps({"version": True, "muted": [KEY_AK]}).encode(),
    "no_version": json.dumps({"muted": [KEY_AK]}).encode(),
}


@pytest.mark.parametrize("content", list(_UNREADABLE.values()), ids=list(_UNREADABLE))
def test_an_unreadable_file_is_kept_aside_and_alerts_are_raised(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: bytes
) -> None:
    path = tmp_path / STATE_FILENAME
    path.write_bytes(content)
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert [r.levelno for r in _state_records(caplog)] == [logging.ERROR]
    assert (tmp_path / (STATE_FILENAME + ".corrupt")).read_bytes() == content
    assert not path.exists()
    assert not svc.is_suppressed(KEY_AK)
    assert len(svc.check_divergence(_ak(0.13))) == 1
    svc.mute_alert(OTHER_KEY)
    assert (_file(path)["version"], _file(path)["muted"]) == (1, [OTHER_KEY])


def test_a_second_unreadable_file_takes_the_next_free_name(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    (tmp_path / (STATE_FILENAME + ".corrupt")).write_bytes(b"older")
    path.write_bytes(b"{not json")
    _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert (tmp_path / (STATE_FILENAME + ".corrupt")).read_bytes() == b"older"
    assert (tmp_path / (STATE_FILENAME + ".corrupt.1")).read_bytes() == b"{not json"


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


def test_a_missing_file_is_an_empty_state_and_the_first_change_writes_version_1(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert _state_records(caplog) == []
    assert not path.exists() and svc.list_suppressed() == []
    svc.mute_alert(KEY_AK)
    assert _file(path) == {
        "version": 1,
        "written_at": WALL_START,
        "dismissed": {},
        "resolved": {},
        "muted": [KEY_AK],
        "last_detected": {},
        "divergence_standing": {},
    }
    assert [p.name for p in tmp_path.iterdir()] == [STATE_FILENAME]


def test_without_a_state_path_the_file_module_is_not_called(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr("probos.bridge_alert_state.load", lambda *a, **k: calls.append("load"))
    monkeypatch.setattr("probos.bridge_alert_state.save", lambda *a, **k: calls.append("save"))
    clock = _Clock()
    svc = BridgeAlertService(cooldown_seconds=1.0, clock=clock)
    svc.mute_alert(KEY_AK)
    svc.unmute_alert(KEY_AK)
    svc.dismiss_alert(KEY_AK, 10.0)
    svc.resolve_alert(KEY_AK)
    clock.advance(4_000.0)
    [alert] = svc.check_divergence(_ak(0.13))
    svc.record_divergence_post(alert, "thread-1")
    svc.save_state()
    assert calls == []


def test_a_record_with_a_bad_field_is_dropped_and_the_rest_are_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    good = {
        "departments": ["engineering", "science"],
        "similarity": 0.13,
        "raised_at": WALL_START,
        "last_detected": WALL_START,
        "thread_id": "thread-1",
    }
    document = {
        "version": 1,
        "dismissed": {"dismissed:good": WALL_START + 100.0, "dismissed:bad": "soon"},
        "resolved": {"done:good": WALL_START, "done:bad": None, "done:nan": float("nan")},
        "muted": [KEY_AK, 7],
        "last_detected": {"done:good": WALL_START, "detected:bad": True},
        "divergence_standing": {
            KEY_AM: good,
            "divergence:no-similarity": {k: v for k, v in good.items() if k != "similarity"},
            "divergence:bad-departments": {**good, "departments": "engineering"},
            "divergence:bad-thread": {**good, "thread_id": 7},
        },
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    [record] = _state_records(caplog)
    assert record.levelno == logging.WARNING and "8 record(s)" in record.getMessage()
    assert path.exists() and not (tmp_path / (STATE_FILENAME + ".corrupt")).exists()
    assert svc.is_suppressed("dismissed:good") and svc.is_suppressed(KEY_AK)
    assert {e["dedup_key"] for e in svc.list_suppressed() if e["mode"] == "resolved"} == {"done:good"}
    assert set(svc._divergence_standing) == {KEY_AM}
    assert svc.check_divergence(_am(0.13)) == []  # held by the loaded record


def test_a_detection_of_a_key_in_the_file_is_written_once_per_interval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from probos import bridge_alert_state

    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    svc = _service(path, mono, wall, resolve_clean_period=3_600.0, state_write_interval=60.0)
    writes: list[dict[str, Any]] = []
    real_save = bridge_alert_state.save

    def recording_save(target: Path, document: dict[str, Any]) -> bool:
        writes.append(document)
        return real_save(target, document)

    monkeypatch.setattr(bridge_alert_state, "save", recording_save)
    svc.resolve_alert(KEY_AK)  # a transition: written
    assert len(writes) == 1 and KEY_AK not in writes[0]["last_detected"]
    _tick(30.0, mono, wall)
    assert svc.check_divergence(_ak(0.13)) == []  # 30 s after the last write: held back
    assert len(writes) == 1
    _tick(30.0, mono, wall)
    assert svc.check_divergence(_ak(0.13)) == []  # 60 s after it: written, with this detection
    assert len(writes) == 2
    assert writes[1]["last_detected"][KEY_AK] == WALL_START + 60.0
    _tick(100.0, mono, wall)
    assert len(svc.check_divergence(_am(0.15))) == 1  # a detection of a key not in the file, and a raise
    assert len(writes) == 2


def test_a_failed_write_raises_nothing_and_the_next_change_writes_the_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))

    def refuse(src: str, dst: Path) -> None:
        raise PermissionError("the file is held by another process")  # test value

    monkeypatch.setattr("probos.bridge_alert_state.os", _Os(replace=refuse))
    with caplog.at_level(logging.WARNING, logger=STATE_LOGGER):
        svc.mute_alert(KEY_AK)  # a mutator
        [alert] = svc.check_divergence(_am(0.15))
        svc.record_divergence_post(alert, "thread-1")  # the producer's report
    assert [r.levelno for r in _state_records(caplog)] == [logging.WARNING, logging.WARNING]
    assert list(tmp_path.iterdir()) == []  # nothing written; the temporary files were deleted
    assert svc.is_suppressed(KEY_AK)
    monkeypatch.undo()
    svc.unmute_alert(OTHER_KEY)  # the next change
    on_disk = _file(path)
    assert on_disk["muted"] == [KEY_AK]
    assert on_disk["divergence_standing"][KEY_AM]["thread_id"] == "thread-1"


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


@pytest.mark.parametrize("rollback", [False, True], ids=["shutdown", "rollback"])
async def test_shutdown_writes_the_state_and_a_rollback_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rollback: bool
) -> None:
    from probos import bridge_alert_state
    from probos.config import MemoryConfig, SystemConfig
    from probos.startup import shutdown as shutdown_module
    from tests.fixtures.runtime_lifecycle import BareRuntime

    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    svc = _service(path, mono, wall, resolve_clean_period=3_600.0)
    svc.resolve_alert(KEY_AK)  # written
    _tick(10.0, mono, wall)
    [alert] = svc.check_divergence(_am(0.15))  # raised; its post is reported while the proactive loop stops
    saves: list[Path] = []
    real_save = bridge_alert_state.save

    def recording_save(target: Path, document: dict[str, Any]) -> bool:
        saves.append(target)
        return real_save(target, document)

    monkeypatch.setattr(bridge_alert_state, "save", recording_save)

    async def producer_stop() -> None:  # shutdown() awaits the proactive loop's stop; its producer reports meanwhile
        svc.record_divergence_post(alert, "thread-2")  # written
        _tick(5.0, mono, wall)
        svc.check_divergence(_ak(0.13))  # suppressed; 5 s after that write: held back by the interval

    config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
    runtime = BareRuntime(tmp_path / "data", config=config, started=not rollback)
    runtime.bridge_alerts = svc
    runtime.proactive_loop = SimpleNamespace(stop=producer_stop)
    await shutdown_module.shutdown(runtime, reason="test", rollback=rollback)  # type: ignore[arg-type]
    on_disk = _file(path)
    assert on_disk["divergence_standing"][KEY_AM]["thread_id"] == "thread-2"  # the producer's write stands
    assert len(saves) == (1 if rollback else 2)  # a rollback adds no write of its own
    assert on_disk["last_detected"].get(KEY_AK) == (None if rollback else WALL_START + 15.0)


async def test_a_stop_runs_on_past_a_service_without_save_state(tmp_path: Path) -> None:
    from probos.config import MemoryConfig, SystemConfig
    from probos.startup import shutdown as shutdown_module
    from tests.fixtures.runtime_lifecycle import BareRuntime, RecordedService

    config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
    runtime = BareRuntime(tmp_path / "data", config=config)
    runtime.bridge_alerts = SimpleNamespace()  # the class of a vessel booted before this slice: no save_state
    runtime.watch_manager = RecordedService(runtime.calls, "watch_manager")  # the step after the state write
    await shutdown_module.shutdown(runtime, reason="test")  # type: ignore[arg-type]
    assert {"watch_manager.stop", "event_log.stop", "llm_client.close"} <= set(runtime.calls)


# ---------------------------------------------------------------- the reset


def test_the_state_file_is_in_reset_tier_3_only() -> None:
    from probos.__main__ import RESET_TIERS, _file_purpose

    assert [tier for tier, tier_def in RESET_TIERS.items() if STATE_FILENAME in tier_def.get("files", [])] == [3]
    assert _file_purpose(STATE_FILENAME) == "Bridge Alert state"
    from probos.bridge_alert_state import STATE_FILENAME as MODULE_FILENAME

    assert MODULE_FILENAME == STATE_FILENAME  # premise: the reset's name is the name the module writes


def test_a_full_reset_deletes_the_state_file_and_the_lower_tiers_keep_it(tmp_path: Path) -> None:
    from tests.test_reset_integration import _run_reset

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    state = data_dir / STATE_FILENAME
    state.write_text(json.dumps({"version": 1, "muted": [KEY_AK]}), encoding="utf-8")
    for flags, kept in (({"soft": True}, True), ({}, True), ({"full": True}, False)):  # tiers 1, 2 and 3
        (data_dir / "events.db").write_bytes(b"")  # a tier 1 target: when it is gone, the reset ran
        _run_reset(data_dir, tmp_path, **flags)
        assert not (data_dir / "events.db").exists()
        assert state.exists() is kept, flags
