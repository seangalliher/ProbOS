"""BF-1018 slice 2 (#1927): a stasis that no vessel clock saw can be added to its ledger.

On 2026-12-18 an older build, which has no vessel clock, started first after a 17-day stop. The clock never
recorded that stop, counted it as active time, and the dream's Step 12 archived memories in a burst. Each test
builds a ledger of that shape with the real clock under tmp_path; no test reads or writes the vessel's data
directory. The new names are reached through the module, so every test runs, and fails, without the change.
"""

from __future__ import annotations

import asyncio
import sqlite3
import subprocess
import sys
from pathlib import Path
from subprocess import Popen as _Popen
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos import __main__ as cli
from probos import pidfile_guard
from probos.cognitive.activation_tracker import ActivationTracker
from probos.storage.sqlite_factory import default_factory
from probos.substrate import vessel_clock as vc
from probos.types import Episode

HOUR = 3600.0
DAY = 86400.0
STOP = 1_700_000_000.0  # 2023-11-14T22:13:20Z: the crew's last session ends
RESUME = STOP + 17 * DAY  # the older build starts; nothing records the stop
OLD_STOP = RESUME + 300.0  # the older build ends and leaves a new session record
BOOT = OLD_STOP + 138.0  # the clock's first boot
LAST = BOOT + HOUR  # its clean stop: the last-alive mark
NOW = LAST + 6 * DAY  # the vessel is down
STOP_TEXT, RESUME_TEXT = "2023-11-14T22:13:20Z", "2023-12-01T22:13:20Z"


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


async def _boot(ledger: Path, wall: _Wall, previous_shutdown: float | None = None) -> vc.VesselClock:
    clock = vc.VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock.start(previous_shutdown_wall=previous_shutdown)
    return clock


async def _live_shape(ledger: Path) -> None:
    """The ledger of 2026-12-18: one short row, and nothing about the 17 days before it."""
    wall = _Wall(BOOT)
    clock = await _boot(ledger, wall, OLD_STOP)
    wall.t = LAST
    await clock.stop()
    assert _walls(ledger) == [(OLD_STOP, BOOT)]  # premise


def _query(ledger: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(ledger), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def _walls(ledger: Path) -> list[tuple]:
    return _query(ledger, "SELECT start_wall, end_wall FROM stasis_interval ORDER BY start_wall")


async def _record(ledger: Path, start: float, end: float, *, dry_run: bool = False) -> Any:
    return await vc.record_past_stasis(str(ledger), start, end, dry_run=dry_run, wall_fn=_Wall(NOW))


# --- the ledger and the clock ------------------------------------------------------------------------


async def test_the_added_row_takes_the_missing_days_out_of_every_age(tmp_path: Path) -> None:
    """T1."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    formed = STOP - 2 * HOUR
    clock = await _boot(ledger, _Wall(LAST))
    before = clock.active_elapsed(formed, LAST)
    await clock.stop()
    assert before == 2 * HOUR + 17 * DAY + 300.0 + HOUR  # premise: the stop counts as active time

    result = await _record(ledger, STOP, RESUME)

    assert (result.added, result.already_recorded) == (True, False)
    assert [(iv.start_wall, iv.end_wall) for iv in result.rows] == [(STOP, RESUME), (OLD_STOP, BOOT)]
    columns = "start_wall, end_wall, source, heartbeat_wall, session_shutdown_wall, recorded_at"
    assert _query(ledger, f"SELECT {columns} FROM stasis_interval ORDER BY id") == [
        (OLD_STOP, BOOT, "session_record", None, OLD_STOP, BOOT),
        (STOP, RESUME, "operator", None, None, NOW),
    ]
    clock = await _boot(ledger, _Wall(LAST))
    try:
        assert clock.active_elapsed(formed, LAST) == before - 17 * DAY
        assert clock.to_active(formed) == formed  # a time before the stop maps to itself
        assert clock.wall_cutoff(24 * HOUR, LAST) < formed  # younger than the standard tier's 24 hours
    finally:
        await clock.stop()


async def _step_12_reasons(ledger: Path, log: Path, formed: float) -> list[str]:
    """One dream at ``LAST`` over the ledger; the reasons Step 12 gave for evicting the memory formed at ``formed``.

    The engine, the tracker, the clock and the ledger are real. The episode store is a stand-in that answers which
    ids are older than a cutoff and records what it is asked to evict.
    """
    from probos.cognitive.dreaming import DreamingEngine
    from probos.config import DreamingConfig

    clock = await _boot(ledger, _Wall(LAST))
    tracker = ActivationTracker(db_path=str(log), clock=clock)
    await tracker.start()
    router = MagicMock()
    router.all_weights.return_value = {}
    router.get_weight.return_value = 0.5
    router.strengthen.return_value = None
    router.weaken.return_value = None
    trust = MagicMock()
    trust.raw_scores.return_value = {}
    trust.consolidate = AsyncMock(return_value=[])

    async def older_than(cutoff: float) -> list[str]:
        return ["ep-before-the-stop"] if formed < cutoff else []

    replayed = Episode(
        user_input="after the stop", timestamp=LAST - 60.0, agent_ids=["agent-001"],
        source="direct", outcomes=[{"intent": "test_intent", "success": True}],
    )
    memory = AsyncMock()
    memory._collection = None  # no pool count and no importance map: the plain activation rule
    memory.recent = AsyncMock(return_value=[replayed])
    memory.get_stats = AsyncMock(return_value={"total": 1})
    memory.evict_by_ids = AsyncMock(return_value=1)
    memory.get_episode_ids_older_than = AsyncMock(side_effect=older_than)
    engine = DreamingEngine(
        router=router, trust_network=trust, episodic_memory=memory,
        config=DreamingConfig(activation_enabled=True, aggressive_prune_enabled=True), activation_tracker=tracker,
    )
    try:
        await engine.dream_cycle()
    finally:
        await tracker.stop()
        await clock.stop()
    assert memory.get_episode_ids_older_than.await_count == 2  # premise: Step 12 asked for both tiers
    calls = memory.evict_by_ids.await_args_list
    return [call.kwargs["reason"] for call in calls if call.args[0] == ["ep-before-the-stop"]]


async def test_step_12_archives_a_memory_from_before_the_stop_until_the_row_is_added(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T2, the burst in miniature."""
    monkeypatch.setattr("probos.cognitive.activation_tracker.time", SimpleNamespace(time=lambda: LAST))
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    formed = STOP - 2 * HOUR

    before = await _step_12_reasons(ledger, tmp_path / "before.db", formed)
    assert before == ["activation_decay", "activation_decay_aggressive"]  # the defect

    assert (await _record(ledger, STOP, RESUME)).added
    assert await _step_12_reasons(ledger, tmp_path / "after.db", formed) == []


@pytest.mark.parametrize(
    ("start", "end", "words"),
    [
        pytest.param(float("nan"), RESUME, "finite", id="not_finite"),
        pytest.param(20231114.0, RESUME, "no wall time", id="compact_date"),
        pytest.param(STOP, STOP, "before its end", id="zero_length"),
        pytest.param(RESUME, STOP, "before its end", id="reversed"),
        pytest.param(LAST, NOW + 1.0, "in the future", id="future"),
        pytest.param(STOP, OLD_STOP + 1.0, "overlaps", id="overlap_tail"),
        pytest.param(OLD_STOP + 10.0, BOOT - 10.0, "overlaps", id="overlap_inside"),
        pytest.param(STOP, BOOT + 10.0, "overlaps", id="overlap_around"),
        pytest.param(BOOT + 10.0, LAST + 1.0, "after the last-alive mark", id="after_the_mark"),
    ],
)
async def test_a_stasis_that_cannot_be_true_is_refused_and_nothing_is_written(
    tmp_path: Path, start: float, end: float, words: str,
) -> None:
    """T3."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    for dry_run in (False, True):
        with pytest.raises(vc.PastStasisRefused, match=words):
            await _record(ledger, start, end, dry_run=dry_run)
    assert _walls(ledger) == [(OLD_STOP, BOOT)]


async def test_a_stasis_may_end_where_a_recorded_one_starts(tmp_path: Path) -> None:
    """T4."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)

    assert (await _record(ledger, STOP, OLD_STOP)).added

    clock = await _boot(ledger, _Wall(LAST))
    try:
        assert clock.to_active(OLD_STOP) == STOP and clock.to_active(BOOT) == STOP  # one unbroken stasis
        assert clock.active_elapsed(STOP, LAST) == HOUR
    finally:
        await clock.stop()


async def test_a_ledger_no_vessel_has_run_on_is_refused(tmp_path: Path) -> None:
    """T5."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    conn = sqlite3.connect(str(ledger))
    conn.execute("DELETE FROM vessel_alive")  # arrange: the mark was lost
    conn.commit()
    conn.close()

    with pytest.raises(vc.PastStasisRefused, match="no last-alive mark"):
        await _record(ledger, STOP, RESUME)

    assert _walls(ledger) == [(OLD_STOP, BOOT)]


async def test_a_second_run_adds_nothing(tmp_path: Path) -> None:
    """T6."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    first = await _record(ledger, STOP, RESUME)
    stored = _query(ledger, "SELECT * FROM stasis_interval ORDER BY id")

    second = await _record(ledger, STOP, RESUME)

    assert (first.added, second.added, second.already_recorded) == (True, False, True)
    assert second.rows == first.rows
    assert _query(ledger, "SELECT * FROM stasis_interval ORDER BY id") == stored


async def test_a_dry_run_leaves_the_ledger_byte_for_byte(tmp_path: Path) -> None:
    """T7."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    content = ledger.read_bytes()

    result = await _record(ledger, STOP, RESUME, dry_run=True)

    assert (result.added, result.already_recorded, len(result.rows)) == (False, False, 1)
    assert (result.interval.start_wall, result.interval.end_wall) == (STOP, RESUME)
    assert ledger.read_bytes() == content


async def test_the_next_start_records_its_own_stop_beside_the_added_row(tmp_path: Path) -> None:
    """T8."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    await _record(ledger, STOP, RESUME)

    clock = await _boot(ledger, _Wall(NOW), LAST)
    try:
        assert clock.boot_stasis is not None
        assert (clock.boot_stasis.start_wall, clock.boot_stasis.end_wall) == (LAST, NOW)
        assert clock.active_elapsed(STOP, NOW) == 300.0 + HOUR  # the two runs, and no stop
    finally:
        await clock.stop()
    assert _walls(ledger) == [(STOP, RESUME), (OLD_STOP, BOOT), (LAST, NOW)]


async def test_a_supplied_factory_is_asked_through_its_protocol(tmp_path: Path) -> None:
    """T9. ``ConnectionFactory.connect`` takes the path alone; a dry run still writes nothing."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    asked: list[str] = []

    class _Factory:
        async def connect(self, db_path: str) -> Any:
            asked.append(db_path)
            return await default_factory.connect(db_path)

    result = await vc.record_past_stasis(
        str(ledger), STOP, RESUME, dry_run=True, connection_factory=_Factory(), wall_fn=_Wall(NOW),
    )

    assert asked == [str(ledger)]
    assert (result.added, len(result.rows)) == (False, 1)
    assert _walls(ledger) == [(OLD_STOP, BOOT)]


# --- the command, through the real main --------------------------------------------------------------


def _run_main(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> Any:
    """Run the real ``main`` on ``argv``; return its exit code. The platform data directory is never selected."""

    def _no_platform_directory() -> Path:
        pytest.fail("the platform data directory was selected")

    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)  # no repository .env into the worker
    monkeypatch.setattr(asyncio, "set_event_loop_policy", lambda policy: None)  # main sets one on Windows
    monkeypatch.setattr(cli, "_default_data_dir", _no_platform_directory)
    monkeypatch.setattr("sys.argv", ["probos", *argv])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    return exited.value.code


def _data_dir(tmp_path: Path) -> tuple[Path, Path]:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    ledger = data_dir / vc.VESSEL_CLOCK_DB
    asyncio.run(_live_shape(ledger))
    return data_dir, ledger


@pytest.mark.parametrize("leading", [True, False], ids=["options-first", "options-last"])
def test_the_command_adds_the_row_once_and_releases_the_pidfile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], leading: bool,
) -> None:
    """C1."""
    data_dir, ledger = _data_dir(tmp_path)
    named = ["--data-dir", str(data_dir)]
    command = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT]
    argv = [*named, *command] if leading else [*command, *named]

    assert _run_main(monkeypatch, argv) == 0

    said = capsys.readouterr().out
    assert f"Added: {STOP_TEXT} to {RESUME_TEXT}  408.00 h  operator" in said
    assert "The ledger holds 2 row(s):" in said
    stored = _query(ledger, "SELECT start_wall, end_wall, source FROM stasis_interval ORDER BY start_wall")
    assert stored == [(STOP, RESUME, "operator"), (OLD_STOP, BOOT, "session_record")]

    assert _run_main(monkeypatch, argv) == 0

    assert "Already recorded; nothing was added." in capsys.readouterr().out
    assert _walls(ledger) == [(STOP, RESUME), (OLD_STOP, BOOT)]
    assert not (data_dir / "probos.pid").exists()


def test_the_command_shows_a_dry_run_and_takes_wall_seconds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C2."""
    data_dir, ledger = _data_dir(tmp_path)
    content = ledger.read_bytes()
    argv = ["record-stasis", "--start", str(STOP), "--end", str(RESUME), "--dry-run", "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 0

    said = capsys.readouterr().out
    assert f"Would add: {STOP_TEXT} to {RESUME_TEXT}" in said and "The ledger holds 1 row(s):" in said
    assert ledger.read_bytes() == content
    assert [path.name for path in data_dir.iterdir()] == [vc.VESSEL_CLOCK_DB]


@pytest.mark.parametrize("extra", [[], ["--dry-run"]], ids=["write", "dry-run"])
def test_the_command_refuses_while_a_vessel_runs_on_the_data_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], extra: list[str],
) -> None:
    """C3. The owner is a live process that imports nothing from probos (the model is tests/test_bf916_*.py)."""
    data_dir, ledger = _data_dir(tmp_path)
    owner = _Popen([sys.executable, "-I", "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
    try:
        (data_dir / "probos.pid").write_text(str(owner.pid), encoding="utf-8")
        argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir), *extra]
        code = _run_main(monkeypatch, argv)
    finally:
        assert owner.stdin is not None
        owner.stdin.close()
        try:
            owner.wait(timeout=30)
        except subprocess.TimeoutExpired:
            owner.kill()
            owner.wait(timeout=30)

    assert code == 2
    assert "with the vessel down" in capsys.readouterr().out
    assert _walls(ledger) == [(OLD_STOP, BOOT)]
    assert (data_dir / "probos.pid").read_text(encoding="utf-8") == str(owner.pid)  # the vessel's, left alone


def test_the_command_never_creates_a_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C4."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 3

    assert "no vessel clock ledger" in capsys.readouterr().out
    assert list(data_dir.iterdir()) == []


def test_the_command_names_a_refusal_and_releases_the_pidfile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C5."""
    data_dir, ledger = _data_dir(tmp_path)
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", str(OLD_STOP + 1.0), "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 1

    assert "overlaps the recorded one" in capsys.readouterr().out
    assert _walls(ledger) == [(OLD_STOP, BOOT)]
    assert not (data_dir / "probos.pid").exists()


@pytest.mark.parametrize(
    ("text", "words"),
    [
        pytest.param("2023-11-14T22:13:20", "names no UTC offset", id="no_offset"),
        pytest.param("yesterday", "neither wall seconds nor an ISO 8601 instant", id="no_instant"),
    ],
)
def test_the_command_refuses_an_instant_it_would_have_to_guess(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], text: str, words: str,
) -> None:
    """C6."""
    data_dir, ledger = _data_dir(tmp_path)
    argv = ["record-stasis", "--start", text, "--end", RESUME_TEXT, "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 2

    assert words in capsys.readouterr().err
    assert _walls(ledger) == [(OLD_STOP, BOOT)]


def test_the_command_says_when_the_file_is_no_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C7."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    ledger = data_dir / vc.VESSEL_CLOCK_DB
    content = b"this is no database. " * 100
    ledger.write_bytes(content)
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 1

    assert "cannot be used" in capsys.readouterr().out
    assert ledger.read_bytes() == content


@pytest.mark.parametrize("extra", [[], ["--dry-run"]], ids=["write", "dry-run"])
def test_the_command_does_not_recreate_a_ledger_that_a_reset_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], extra: list[str],
) -> None:
    """C8. A ``probos reset`` ends after the command's first look at the ledger and before its guard answers."""
    data_dir, ledger = _data_dir(tmp_path)
    name = "assert_no_other_instance" if extra else "acquire_pidfile"
    guard = getattr(pidfile_guard, name)

    def after_a_reset(directory: Path) -> Any:
        ledger.unlink()
        return guard(directory)

    monkeypatch.setattr(pidfile_guard, name, after_a_reset)
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir), *extra]

    assert _run_main(monkeypatch, argv) == 3

    assert "no vessel clock ledger" in capsys.readouterr().out
    assert not ledger.exists()
    assert not (data_dir / "probos.pid").exists()


class _SilentAfterCommit:
    """A real connection on which every statement after a commit fails."""

    def __init__(self, db: Any) -> None:
        self._db = db
        self._committed = False

    async def execute(self, sql: str, *parameters: Any) -> Any:
        if self._committed:
            raise sqlite3.OperationalError("no statement is served after the commit")
        return await self._db.execute(sql, *parameters)

    async def commit(self) -> None:
        await self._db.commit()
        self._committed = True

    async def close(self) -> None:
        await self._db.close()


def test_the_command_reports_a_committed_row_when_every_later_statement_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C9."""
    data_dir, ledger = _data_dir(tmp_path)
    connect = default_factory.connect

    async def silent_after_commit(db_path: str, *, read_only: bool = False) -> Any:
        return _SilentAfterCommit(await connect(db_path, read_only=read_only))

    monkeypatch.setattr(default_factory, "connect", silent_after_commit)
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 0

    said = capsys.readouterr().out
    assert "Added:" in said and "The ledger holds 2 row(s):" in said and "Nothing was changed" not in said
    assert _walls(ledger) == [(STOP, RESUME), (OLD_STOP, BOOT)]
