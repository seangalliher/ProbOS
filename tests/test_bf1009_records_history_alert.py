"""BF-1009 (#1895): a stalled Ship's Records history reaches the Captain.

Every repository here is a temporary one, made by ``RecordsStore.initialize`` under ``tmp_path`` (or by ``git init``
for the no-commit case), with git isolated from the host's configuration by BF-957's ``_isolate_git``. No test reads
or writes ``%LOCALAPPDATA%\\ProbOS\\data``: the one runtime is given ``tmp_path``, and the conftest's
``PROBOS_DATA_DIR`` covers the rest. Nothing here needs the network.
"""

from __future__ import annotations

import ast
import asyncio
import logging
import re
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from rich.markup import escape

import probos.__main__ as cli
import probos.knowledge.records_git_reading as reading_mod
from probos.bridge_alerts import (
    RECORDS_HISTORY_KEYS,
    RECORDS_OPERATOR_STEPS_URL,
    AlertSeverity,
    BridgeAlert,
    BridgeAlertService,
)
from probos.config import RecordsConfig, SystemConfig
from probos.doctor import iter_checks
from probos.doctor.protocol import CheckOutcome, DoctorContext
from probos.events import EventType
from probos.knowledge.records_git_reading import (
    LEVEL_FAIL,
    LEVEL_OK,
    LEVEL_WARN,
    SKIP_ABSENT,
    SKIP_DISABLED,
    SKIP_NO_AUTO_COMMIT,
    SKIP_NOT_A_DIRECTORY,
    SKIP_NOT_A_REPOSITORY,
    RecordsGitPart,
    RecordsGitReading,
    locate_records_repo,
    read_records_git,
)
from probos.knowledge.records_store import RecordsStore
from probos.records_history_watch import RecordsHistoryWatch, start_records_history_watch
from probos.ward_room import WardRoomService
from probos.ward_room_router import WardRoomRouter
from tests.test_bf957_records_git_signal import _git, _isolate_git, _plant_lock

STOPPED = RECORDS_HISTORY_KEYS[LEVEL_FAIL]
ATTENTION = RECORDS_HISTORY_KEYS[LEVEL_WARN]
_OLD = "2001-01-01T00:00:00+00:00"
_OLD_EPOCH = 978_307_200
_WATCH_LOGGER = "probos.records_history_watch"


class _Clock:
    """The alert service's clock, advanced exactly (BF-691/BF-712)."""

    def __init__(self, start: float = 1_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _Delivered(list):
    """The watch's ``deliver``, shaped like ``WardRoomRouter.deliver_bridge_alert``.

    It suspends once, as the router's Ward Room calls do (#1969 F7). Keeps each accepted alert, sets ``accepted`` and
    returns True. ``refuse_next`` returns False once (the router logged a failed post), and ``fail_next`` raises once
    (a failure before the post).
    """

    def __init__(self) -> None:
        super().__init__()
        self.fail_next = False
        self.refuse_next = False
        self.accepted = asyncio.Event()

    async def __call__(self, alert: BridgeAlert) -> bool:
        await asyncio.sleep(0)  # a scheduler yield, not a clock wait
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("the Ward Room is unavailable")
        if self.refuse_next:
            self.refuse_next = False
            return False
        self.append(alert)
        self.accepted.set()
        return True


@pytest.fixture(autouse=True)
def _hermetic_git(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate_git(monkeypatch, tmp_path_factory.mktemp("bf1009-git-home"))


@pytest.fixture
def frozen_now(monkeypatch: pytest.MonkeyPatch) -> float:
    """One wall-clock instant for every age the reading computes, so two readings render the same lines."""
    now = time.time()
    monkeypatch.setattr(reading_mod, "time", SimpleNamespace(time=lambda: now))
    return now


def _records(tmp_path: Path, **overrides: Any) -> RecordsConfig:
    return RecordsConfig(repo_path=str(tmp_path / "ship-records"), **overrides)


async def _store(tmp_path: Path) -> RecordsStore:
    store = RecordsStore(_records(tmp_path))
    await store.initialize()
    return store


def _loose(repo: Path, count: int) -> None:
    for i in range(count):
        (repo / "reports" / f"loose-{i}.md").write_text("x", encoding="utf-8")


def _old_commit(repo: Path) -> None:
    _git(repo, "commit", "--allow-empty", "-m", "old", GIT_COMMITTER_DATE=_OLD, GIT_AUTHOR_DATE=_OLD)


def _doctor() -> Any:
    return next(c for c in iter_checks() if c.name == "records_git")


def _ctx(tmp_path: Path, records: RecordsConfig) -> DoctorContext:
    config = SystemConfig().model_copy(update={"records": records})
    return DoctorContext(config=config, home_dir=tmp_path, data_dir=tmp_path, config_path=None)


def _watch(
    tmp_path: Path, records: RecordsConfig, clock: _Clock, delivered: _Delivered | None = None, **kwargs: Any
) -> tuple[RecordsHistoryWatch, BridgeAlertService, _Delivered]:
    service = BridgeAlertService(cooldown_seconds=300.0, resolve_clean_period=3600.0, clock=clock)
    delivered = delivered if delivered is not None else _Delivered()
    return RecordsHistoryWatch(records, tmp_path, alerts=service, deliver=delivered, **kwargs), service, delivered


def _snapshot(repo: Path) -> dict[str, tuple[int, int]]:
    return {p.relative_to(repo).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns) for p in repo.rglob("*") if p.is_file()}


def _modes(service: BridgeAlertService) -> dict[str, str]:
    return {entry["dedup_key"]: entry["mode"] for entry in service.list_suppressed()}


class _WardRoom:
    """The Ward Room behind a real ``WardRoomRouter``: ``locked`` makes ``create_thread`` raise, as SQLite does."""

    def __init__(self) -> None:
        self.threads: list[dict[str, Any]] = []
        self.locked = False

    async def get_channel_by_type(self, channel_type: str) -> Any:
        return SimpleNamespace(id=f"{channel_type}-channel")

    async def get_channel_by_department(self, department: str) -> Any:
        return SimpleNamespace(id=f"{department}-channel")

    async def create_thread(self, **kwargs: Any) -> Any:
        if self.locked:
            raise RuntimeError("database is locked")
        self.threads.append({**kwargs, "created_at": time.time()})
        return SimpleNamespace(id=f"thread-{len(self.threads)}")


class _EventLog:
    """The router's audit log: ``broken`` makes ``log`` raise, after the thread is posted."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.broken = False

    async def log(self, **kwargs: Any) -> None:
        if self.broken:
            raise RuntimeError("events.db is locked")
        self.rows.append(kwargs)


def _real_router(
    ward_room: _WardRoom | WardRoomService, event_log: _EventLog, notified: list[dict[str, Any]]
) -> WardRoomRouter:
    return WardRoomRouter(
        ward_room=ward_room,
        registry=MagicMock(),
        intent_bus=MagicMock(),
        trust_network=MagicMock(),
        ontology=None,
        callsign_registry=MagicMock(),
        episodic_memory=None,
        event_emitter=MagicMock(),
        event_log=event_log,
        config=SystemConfig(),
        notify_fn=lambda **kwargs: notified.append(kwargs),
    )


# ---------------------------------------------------------------- the one reading


async def test_the_reading_holds_the_raw_numbers_beside_the_doctor_lines(tmp_path, frozen_now):
    repo = (await _store(tmp_path)).repo_path
    _old_commit(repo)
    _plant_lock(repo, age_minutes=120.0)
    _loose(repo, 3)

    reading = read_records_git(repo, _records(tmp_path))

    assert reading.repo == repo
    assert reading.lock_age_min is not None and 119.0 < reading.lock_age_min < 121.0
    assert reading.pending == 3
    assert reading.last_commit_at == _OLD_EPOCH
    assert reading.last_commit_age_h is not None and reading.last_commit_age_h > 24.0
    assert (reading.level, reading.alert_level, reading.complete) == (LEVEL_FAIL, LEVEL_FAIL, True)
    assert [part.level for part in reading.parts] == [LEVEL_FAIL, LEVEL_OK, LEVEL_WARN]
    assert reading.detail.splitlines()[0].startswith("index.lock: present for 120 min (threshold 10 min)")


_HEADLINES = {
    "clean": "Ship's Records git: history is being kept",
    "stale lock": "Ship's Records git: history has stopped",
    "over the bound": "Ship's Records git: needs attention",
    "old commit with pending": "Ship's Records git: needs attention",
    "no git": "Ship's Records git: needs attention",
    "no commit yet": "Ship's Records git: needs attention",
}


@pytest.mark.parametrize("case", list(_HEADLINES))
async def test_the_doctor_reports_the_reading_unchanged(tmp_path, frozen_now, monkeypatch, case):
    records = _records(tmp_path, git_uncommitted_warn_paths=2)
    if case == "no commit yet":
        repo = tmp_path / "ship-records"
        repo.mkdir()
        _git(repo, "init")
    else:
        repo = (await _store(tmp_path)).repo_path
    if case == "stale lock":
        _plant_lock(repo)
    elif case == "over the bound":
        _loose(repo, 3)
    elif case == "old commit with pending":
        _old_commit(repo)
        _loose(repo, 1)
    elif case == "no git":
        monkeypatch.setattr("probos.knowledge.records_git_reading.shutil.which", lambda name: None)

    reading = read_records_git(repo, records)
    result = await _doctor().run(_ctx(tmp_path, records))

    assert (result.outcome, result.message, result.detail, result.remediation) == (
        CheckOutcome(reading.level), reading.message, reading.detail, reading.remediation,
    )
    assert result.message == f"{_HEADLINES[case]} ({repo})"
    expected = CheckOutcome.OK if case == "clean" else CheckOutcome.FAIL if case == "stale lock" else CheckOutcome.WARN
    assert result.outcome == expected


_SKIPS = {
    "records disabled": SKIP_DISABLED,
    "auto_commit off": SKIP_NO_AUTO_COMMIT,
    "no directory": SKIP_ABSENT,
    "a file": SKIP_NOT_A_DIRECTORY,
    "not a repository": SKIP_NOT_A_REPOSITORY,
}


@pytest.mark.parametrize("case", list(_SKIPS))
async def test_a_repository_that_is_not_read_gives_no_reading_and_no_alert(tmp_path, case):
    repo = tmp_path / "ship-records"
    overrides: dict[str, Any] = {}
    if case in ("records disabled", "auto_commit off"):
        await _store(tmp_path)
        _plant_lock(repo)
        overrides = {"enabled": False} if case == "records disabled" else {"auto_commit": False}
    elif case == "a file":
        repo.write_text("not a directory", encoding="utf-8")
    elif case == "not a repository":
        repo.mkdir()
    records = _records(tmp_path, **overrides)
    watch, service, delivered = _watch(tmp_path, records, _Clock())

    where = locate_records_repo(records, tmp_path)

    assert (where.repo, where.skip) == (repo, _SKIPS[case])
    assert await watch.recheck() is None
    assert (watch.last_reading, watch.read_failed, watch.raised_key, list(delivered)) == (None, False, None, [])
    assert service.get_recent_alerts() == []


# ---------------------------------------------------------------- the alert


async def test_a_stale_lock_raises_one_alert_that_stays_raised_across_rechecks(tmp_path, frozen_now):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    records = _records(tmp_path)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, records, clock)

    for _ in range(3):
        await watch.recheck()
        clock.advance(600.0)  # each recheck is past the 300 s cooldown

    assert len(delivered) == 1
    alert = delivered[0]
    assert (alert.severity, alert.dedup_key, alert.source, alert.department) == (
        AlertSeverity.ALERT, STOPPED, "records_history_watch", "engineering",
    )
    assert alert.title == "Ship's Records git: history has stopped"
    lines = alert.detail.splitlines()
    assert lines[0] == f"Repository: {repo}"
    assert lines[1].startswith("index.lock: present for 120 min (threshold 10 min)")
    assert lines[2] == "uncommitted: 0 path(s)"
    assert lines[3].startswith("last commit: ")
    assert re.fullmatch(r"Last commit date: \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC", lines[4])
    assert "ProbOS does not remove it." in alert.detail and RECORDS_OPERATOR_STEPS_URL in alert.detail
    assert (watch.raised_key, _modes(service), service.get_recent_alerts()) == (STOPPED, {}, [alert])

    result = await _doctor().run(_ctx(tmp_path, records))  # the same repository, read by probos doctor
    assert result.outcome == CheckOutcome.FAIL and result.detail in alert.detail


@pytest.mark.parametrize("case", ["over the bound", "old commit with pending"])
async def test_a_warn_reading_raises_an_advisory(tmp_path, case):
    repo = (await _store(tmp_path)).repo_path
    if case == "over the bound":
        _loose(repo, 3)
    else:
        _old_commit(repo)
        _loose(repo, 1)
    watch, service, delivered = _watch(tmp_path, _records(tmp_path, git_uncommitted_warn_paths=2), _Clock())

    await watch.recheck()

    assert [(a.severity, a.dedup_key, a.title) for a in delivered] == [
        (AlertSeverity.ADVISORY, ATTENTION, "Ship's Records git: needs attention"),
    ]
    if case == "old commit with pending":
        assert "Last commit date: 2001-01-01 00:00 UTC" in delivered[0].detail


async def test_a_worse_reading_resolves_the_old_level_and_raises_the_new_one(tmp_path):
    repo = (await _store(tmp_path)).repo_path
    _loose(repo, 3)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path, git_uncommitted_warn_paths=2), clock)

    await watch.recheck()
    _plant_lock(repo)
    clock.advance(600.0)
    await watch.recheck()

    assert [(a.dedup_key, a.severity) for a in delivered] == [
        (ATTENTION, AlertSeverity.ADVISORY), (STOPPED, AlertSeverity.ALERT),
    ]
    assert (watch.raised_key, _modes(service)) == (STOPPED, {ATTENTION: "resolved"})


async def test_the_alert_resolves_after_the_lock_is_removed_and_a_commit_succeeds(tmp_path):
    store = await _store(tmp_path)
    repo = store.repo_path
    lock = _plant_lock(repo)
    await store.write_entry("bones", "reports/one.md", "First.", "first")  # its git add fails behind the lock
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    await watch.recheck()
    assert [a.dedup_key for a in delivered] == [STOPPED]

    lock.unlink()  # the operator's step; no path of BF-1009 takes it
    head = _git(repo, "rev-parse", "HEAD")
    await store.write_entry("bones", "reports/two.md", "Second.", "second")
    assert _git(repo, "rev-parse", "HEAD") != head, "premise: the store's commit succeeded"
    clock.advance(600.0)
    reading = await watch.recheck()

    assert reading is not None and (reading.alert_level, reading.complete) == (LEVEL_OK, True)
    assert (watch.raised_key, _modes(service), len(delivered)) == (None, {STOPPED: "resolved"}, 1)


async def test_a_recurrence_waits_out_the_clean_period_then_is_raised_again(tmp_path):
    repo = (await _store(tmp_path)).repo_path
    lock = _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)

    await watch.recheck()  # t0: raised
    lock.unlink()
    clock.advance(600.0)
    await watch.recheck()  # t0 + 600: resolved
    _plant_lock(repo)
    clock.advance(600.0)
    await watch.recheck()  # t0 + 1200: AD-580's clean period holds it, and no detection is recorded
    assert ([a.dedup_key for a in delivered], watch.raised_key) == ([STOPPED], None)

    clock.advance(2400.0)
    await watch.recheck()  # t0 + 3600: one clean period after the raise

    assert [a.dedup_key for a in delivered] == [STOPPED, STOPPED]
    assert watch.raised_key == STOPPED


@pytest.mark.parametrize("mode", ["mute", "dismiss"])
async def test_the_captain_s_mute_or_dismissal_holds_and_records_no_detection(tmp_path, mode):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    if mode == "mute":
        service.mute_alert(STOPPED)
    else:
        service.dismiss_alert(STOPPED, 1800.0)

    await watch.recheck()
    clock.advance(600.0)
    await watch.recheck()
    assert (list(delivered), watch.raised_key) == ([], None)
    assert STOPPED not in service._last_detected

    if mode == "mute":
        service.unmute_alert(STOPPED)
    else:
        clock.advance(1200.0)  # the dismissal has expired
    await watch.recheck()

    assert [a.dedup_key for a in delivered] == [STOPPED]


async def test_a_part_that_could_not_be_read_raises_and_resolves_nothing(tmp_path, monkeypatch):
    repo = (await _store(tmp_path)).repo_path
    lock = _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    await watch.recheck()
    assert watch.raised_key == STOPPED

    lock.unlink()
    monkeypatch.setattr("probos.knowledge.records_git_reading.shutil.which", lambda name: None)
    clock.advance(600.0)
    reading = await watch.recheck()

    assert reading is not None
    assert (reading.level, reading.alert_level, reading.complete) == (LEVEL_WARN, LEVEL_OK, False)
    assert (watch.raised_key, _modes(service), len(delivered)) == (STOPPED, {}, 1)

    fresh, fresh_service, fresh_delivered = _watch(tmp_path, _records(tmp_path), _Clock())
    await fresh.recheck()
    assert (list(fresh_delivered), fresh_service.get_recent_alerts()) == ([], [])


async def test_without_git_a_stale_lock_still_raises_the_alert(tmp_path, monkeypatch):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    monkeypatch.setattr("probos.knowledge.records_git_reading.shutil.which", lambda name: None)
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), _Clock())

    await watch.recheck()

    assert [(a.dedup_key, a.severity) for a in delivered] == [(STOPPED, AlertSeverity.ALERT)]
    assert "git: not found on PATH" in delivered[0].detail
    assert "Last commit date: not read" in delivered[0].detail


async def test_an_incomplete_reading_never_lowers_the_raised_level(tmp_path, monkeypatch):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    await watch.recheck()
    assert watch.raised_key == STOPPED

    lock_unread = RecordsGitReading(
        repo=repo,
        parts=(
            RecordsGitPart(LEVEL_WARN, "index.lock: present, but its age could not be read", read=False),
            RecordsGitPart(LEVEL_WARN, "uncommitted: 3 path(s) (threshold 2)"),
            RecordsGitPart(LEVEL_OK, "last commit: 0.0 h ago"),
        ),
    )
    assert (lock_unread.alert_level, lock_unread.complete) == (LEVEL_WARN, False), "premise: review round 1's reading"
    real = read_records_git
    monkeypatch.setattr("probos.records_history_watch.read_records_git", lambda repo, records: lock_unread)
    clock.advance(600.0)
    await watch.recheck()
    assert (watch.raised_key, _modes(service), [a.dedup_key for a in delivered]) == (STOPPED, {}, [STOPPED])

    monkeypatch.setattr("probos.records_history_watch.read_records_git", real)
    clock.advance(600.0)
    await watch.recheck()  # the lock is still stale: still raised, nothing resolved, nothing sent again

    assert (watch.raised_key, _modes(service), [a.dedup_key for a in delivered]) == (STOPPED, {}, [STOPPED])


_UNSHOWABLE = {"overflow": OverflowError, "oserror": OSError, "valueerror": ValueError}


@pytest.mark.parametrize("error", list(_UNSHOWABLE))
async def test_a_commit_date_the_host_cannot_show_still_builds_the_alert(tmp_path, monkeypatch, error):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    reading = read_records_git(repo, _records(tmp_path))
    assert reading.last_commit_at is not None, "premise: the last commit's date was read"

    def unshowable(seconds: float) -> time.struct_time:  # win32's gmtime raises OSError for 3101-01-01 (#1895)
        raise _UNSHOWABLE[error](f"cannot show {seconds}")

    monkeypatch.setattr("probos.bridge_alerts.time", SimpleNamespace(gmtime=unshowable, strftime=time.strftime))
    alerts = BridgeAlertService().check_records_history(reading)

    assert [a.dedup_key for a in alerts] == [STOPPED]
    assert f"Last commit date: timestamp {reading.last_commit_at}, not a date this host can show" in alerts[0].detail


async def test_a_reading_that_raises_is_unavailable_keeps_the_alert_and_is_logged_once(tmp_path, monkeypatch, caplog):
    repo = (await _store(tmp_path)).repo_path
    lock = _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    await watch.recheck()
    assert watch.raised_key == STOPPED
    lock.unlink()

    def broken(repo: Path, records: Any) -> Any:
        raise OSError("the disk went away")

    monkeypatch.setattr("probos.records_history_watch.read_records_git", broken)
    caplog.set_level(logging.WARNING, logger=_WATCH_LOGGER)
    for _ in range(2):
        clock.advance(600.0)
        assert await watch.recheck() is None

    assert (watch.read_failed, watch.last_reading) == (True, None)
    assert (watch.raised_key, _modes(service), len(delivered)) == (STOPPED, {}, 1)
    unread = [r for r in caplog.records if r.name == _WATCH_LOGGER and "could not be read" in r.getMessage()]
    assert len(unread) == 1


async def test_a_reading_over_its_time_bound_is_unavailable(tmp_path, monkeypatch):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)

    def slow(repo: Path, records: Any) -> Any:
        time.sleep(0.5)
        return read_records_git(repo, records)

    monkeypatch.setattr("probos.records_history_watch.read_records_git", slow)
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), _Clock(), read_bound_seconds=0.05)

    assert await watch.recheck() is None
    assert (watch.read_failed, watch.raised_key, list(delivered)) == (True, None, [])


@pytest.mark.parametrize("failure", ["refused", "raised"])
async def test_a_delivery_not_accepted_is_asked_again_and_logged_once(tmp_path, caplog, failure):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    caplog.set_level(logging.WARNING, logger=_WATCH_LOGGER)

    for _ in range(2):  # the router logged a failed post and returned False, or raised before posting
        if failure == "refused":
            delivered.refuse_next = True
        else:
            delivered.fail_next = True
        await watch.recheck()
        assert (watch.raised_key, list(delivered)) == (None, [])
        clock.advance(600.0)  # past the 300 s cooldown
    await watch.recheck()

    assert ([a.dedup_key for a in delivered], watch.raised_key) == ([STOPPED], STOPPED)
    unposted = [r for r in caplog.records if r.name == _WATCH_LOGGER and "was not posted" in r.getMessage()]
    assert len(unposted) == 1


@pytest.mark.parametrize("failure", ["post", "audit row"])
async def test_through_the_real_router_the_alert_is_posted_exactly_once(tmp_path, failure):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    ward_room, event_log = _WardRoom(), _EventLog()
    notified: list[dict[str, Any]] = []
    clock = _Clock()
    service = BridgeAlertService(cooldown_seconds=300.0, resolve_clean_period=3600.0, clock=clock)
    router = _real_router(ward_room, event_log, notified)
    watch = RecordsHistoryWatch(_records(tmp_path), tmp_path, alerts=service, deliver=router.deliver_bridge_alert)
    ward_room.locked = failure == "post"
    event_log.broken = failure == "audit row"

    await watch.recheck()
    if failure == "post":  # the router logged the failed post and returned False: nothing is raised yet
        assert (ward_room.threads, notified, watch.raised_key) == ([], [], None)
        ward_room.locked = False
    for _ in range(2):
        clock.advance(600.0)
        await watch.recheck()

    assert [t["title"] for t in ward_room.threads] == ["[ALERT] Ship's Records git: history has stopped"]
    assert [n["notification_type"] for n in notified] == ["action_required"]
    assert (watch.raised_key, len(event_log.rows)) == (STOPPED, 1 if failure == "post" else 0)


async def test_a_post_that_raises_after_its_commit_is_posted_once_through_the_real_ward_room(tmp_path):
    """The real Ward Room stores the thread, then its thread-created event raises: raised at once, posted once."""
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)

    def emit(event_type: Any, data: dict[str, Any]) -> None:
        if event_type == EventType.WARD_ROOM_THREAD_CREATED:
            raise RuntimeError("the thread-created listener failed")

    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"), emit_event=emit)
    await ward_room.start()
    try:
        event_log, clock = _EventLog(), _Clock()
        notified: list[dict[str, Any]] = []
        service = BridgeAlertService(cooldown_seconds=300.0, resolve_clean_period=3600.0, clock=clock)
        router = _real_router(ward_room, event_log, notified)
        watch = RecordsHistoryWatch(_records(tmp_path), tmp_path, alerts=service, deliver=router.deliver_bridge_alert)

        await watch.recheck()
        assert watch.raised_key == STOPPED  # the event raised after the commit; create_thread returned the thread
        for _ in range(2):
            clock.advance(600.0)  # past the 300 s cooldown
            await watch.recheck()

        ship = await ward_room.get_channel_by_type("ship")
        assert ship is not None
        threads = await ward_room.list_threads(ship.id)
        assert [(t.author_id, t.title) for t in threads] == [("captain", "[ALERT] Ship's Records git: history has stopped")]
        assert ([n["notification_type"] for n in notified], len(event_log.rows)) == (["action_required"], 1)
    finally:
        await ward_room.stop()


async def test_no_path_of_the_change_removes_the_lock_or_commits(tmp_path):
    repo = (await _store(tmp_path)).repo_path
    lock = _plant_lock(repo)
    _loose(repo, 3)
    records = _records(tmp_path, git_uncommitted_warn_paths=2)
    head = _git(repo, "rev-parse", "HEAD")
    before = _snapshot(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, records, clock)

    await watch.recheck()
    await _doctor().run(_ctx(tmp_path, records))
    cli._render_records_history(watch.last_reading, watch.read_failed, True)
    clock.advance(600.0)
    await watch.recheck()

    assert lock.is_file()
    assert _snapshot(repo) == before
    assert _git(repo, "rev-parse", "HEAD") == head
    assert [a.dedup_key for a in delivered] == [STOPPED]


def test_is_suppressed_answers_without_recording_a_detection():
    clock = _Clock()
    service = BridgeAlertService(resolve_clean_period=30.0, clock=clock)
    service.resolve_alert("k")

    assert service.is_suppressed("k") is True
    assert "k" not in service._last_detected
    clock.advance(31.0)
    assert service.is_suppressed("k") is False
    assert service.list_suppressed() == []


async def test_a_healthy_reading_builds_no_alert(tmp_path):
    repo = (await _store(tmp_path)).repo_path
    service = BridgeAlertService()

    assert service.check_records_history(read_records_git(repo, _records(tmp_path))) == []
    assert service.find_matching_keys("records_history") == []


def test_the_alert_keys_follow_the_reading_levels():
    assert RECORDS_HISTORY_KEYS == {LEVEL_WARN: "records_history:attention", LEVEL_FAIL: "records_history:stopped"}


# ---------------------------------------------------------------- the boot summary


@pytest.mark.parametrize("verbose", [False, True])
async def test_the_boot_summary_names_a_stopped_history(tmp_path, verbose):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    reading = read_records_git(repo, _records(tmp_path))

    lines = cli._render_records_history(reading, False, verbose)

    assert lines[0] == f"  [red]\u2717[/red] {escape(reading.alert_message)}"
    assert lines[1].startswith("      index.lock: present for 120 min")
    assert lines[2] == f"      Run probos doctor for the readings; operator steps: {RECORDS_OPERATOR_STEPS_URL}"
    assert len(lines) == 3


@pytest.mark.parametrize("verbose", [False, True])
async def test_a_kept_history_shows_only_with_verbose(tmp_path, verbose):
    repo = (await _store(tmp_path)).repo_path
    reading = read_records_git(repo, _records(tmp_path))

    lines = cli._render_records_history(reading, False, verbose)

    assert lines == ([f"  [green]\u2713[/green] {escape(reading.message)}"] if verbose else [])


def test_an_unread_or_absent_reading_at_boot():
    assert cli._render_records_history(None, False, True) == []
    assert cli._render_records_history(None, True, False) == [
        "  [yellow]![/yellow] Ship's Records git: not read at boot; the log has the error, and probos doctor reads it",
    ]


class _BrokenWatch:
    async def wait_first_reading(self, timeout: float) -> bool:
        raise RuntimeError("the watch is broken")


async def test_the_boot_lines_wait_a_bounded_time_and_never_raise(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(cli, "_BOOT_RECORDS_WAIT_S", 0.05)
    unstarted = SimpleNamespace(records_history_watch=RecordsHistoryWatch(_records(tmp_path), tmp_path))

    assert await cli._records_history_boot_lines(SimpleNamespace(records_history_watch=None), True) == []
    assert await cli._records_history_boot_lines(unstarted, False) == []
    assert await cli._records_history_boot_lines(unstarted, True) == [
        "  [dim]Ship's Records git: still being read at boot; the watch keeps reading[/dim]",
    ]
    caplog.set_level(logging.WARNING, logger="probos.__main__")
    assert await cli._records_history_boot_lines(SimpleNamespace(records_history_watch=_BrokenWatch()), True) == []
    assert any("records-history line failed" in r.getMessage() for r in caplog.records)


async def test_the_boot_lines_come_from_the_watch_s_first_reading(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_BOOT_RECORDS_WAIT_S", 60.0)
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    watch = RecordsHistoryWatch(_records(tmp_path), tmp_path)
    await watch.start()
    try:
        lines = await cli._records_history_boot_lines(SimpleNamespace(records_history_watch=watch), False)
    finally:
        await watch.stop()

    assert lines[0].startswith("  [red]\u2717[/red] Ship's Records git: history has stopped")


@pytest.mark.parametrize("verbose", [False, True])
async def test_the_boot_lines_show_a_reading_whose_alert_is_still_on_its_way(tmp_path, monkeypatch, verbose):
    monkeypatch.setattr(cli, "_BOOT_RECORDS_WAIT_S", 0.5)
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    started, release = asyncio.Event(), asyncio.Event()

    async def slow_post(alert: BridgeAlert) -> bool:  # the Ward Room is slow to take the post
        started.set()
        await release.wait()
        return True

    watch = RecordsHistoryWatch(_records(tmp_path), tmp_path, alerts=BridgeAlertService(), deliver=slow_post)
    await watch.start()
    try:
        await asyncio.wait_for(started.wait(), 60.0)  # the reading is stored and its alert is on its way
        lines = await cli._records_history_boot_lines(SimpleNamespace(records_history_watch=watch), verbose)
        assert watch.raised_key is None, "premise: the delivery has not returned"
    finally:
        release.set()
        await watch.stop()

    assert lines[0].startswith("  [red]\u2717[/red] Ship's Records git: history has stopped")


def test_the_boot_prints_the_records_history_lines_after_the_summary_and_before_ready():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    boot = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "_boot_runtime")
    order: list[str] = []
    for stmt in boot.body:
        if isinstance(stmt, ast.For) and isinstance(stmt.iter, ast.Call) and getattr(stmt.iter.func, "id", "") == "_render_boot_summary":
            order.append("summary")
        elif (
            isinstance(stmt, ast.For)
            and isinstance(stmt.iter, ast.Await)
            and isinstance(stmt.iter.value, ast.Call)
            and getattr(stmt.iter.value.func, "id", "") == "_records_history_boot_lines"
        ):
            order.append("records")
        elif "ProbOS ready." in ast.unparse(stmt):
            order.append("ready")

    assert order == ["summary", "records", "ready"]


# ---------------------------------------------------------------- the runtime


@pytest.mark.parametrize("case", ["records disabled", "auto_commit off"])
async def test_no_history_starts_no_watch(tmp_path, case):
    records = _records(tmp_path, **({"enabled": False} if case == "records disabled" else {"auto_commit": False}))

    watch = await start_records_history_watch(
        records, tmp_path, alerts=BridgeAlertService(), router=SimpleNamespace(deliver_bridge_alert=_Delivered()),
    )

    assert watch is None


@pytest.mark.parametrize(("alerts_on", "router_on"), [(True, True), (True, False), (False, True)])
async def test_the_watch_alerts_only_with_both_the_service_and_the_router(tmp_path, alerts_on, router_on):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    delivered = _Delivered()

    watch = await start_records_history_watch(
        _records(tmp_path),
        tmp_path,
        alerts=BridgeAlertService() if alerts_on else None,
        router=SimpleNamespace(deliver_bridge_alert=delivered) if router_on else None,
    )

    assert watch is not None
    try:
        assert watch.running
        assert await watch.wait_first_reading(60.0)
        assert watch.last_reading is not None and watch.last_reading.alert_level == LEVEL_FAIL
        if alerts_on and router_on:  # #1969 F7: the first reading is signalled before its delivery; wait for it
            await asyncio.wait_for(delivered.accepted.wait(), 60.0)
    finally:
        await watch.stop()
    assert not watch.running
    assert [a.dedup_key for a in delivered] == ([STOPPED] if alerts_on and router_on else [])


async def test_a_real_runtime_starts_the_watch_at_boot_and_stops_it(tmp_path):
    from probos.runtime import ProbOSRuntime

    rt = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path)
    watch: RecordsHistoryWatch | None = None
    try:
        await rt.start()
        watch = rt.records_history_watch
        assert isinstance(watch, RecordsHistoryWatch) and watch.running
        assert await watch.wait_first_reading(60.0)
        assert watch.last_reading is not None and watch.last_reading.repo == tmp_path / "ship-records"
        assert watch.raised_key is None
    finally:
        await rt.stop()

    assert rt.records_history_watch is None
    assert watch is not None and not watch.running
