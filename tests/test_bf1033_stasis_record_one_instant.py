"""BF-1033 (#1981): the stasis record's Duration, Shutdown and Resume come from one interval.

Phase 4 measures the interval once: the vessel clock's boot stasis or, when the clock cannot start,
the session record's shutdown time to one instant read there. Finalize renders the record from that
interval and reads no clock, so Duration is Resume minus Shutdown however long the boot runs after
Phase 4. Every store lives under tmp_path and every wall time is a constant epoch, so no test waits
on real time.
"""

from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.orientation import OrientationService, stasis_record_fields, stasis_recovery_announcement
from probos.config import SystemConfig
from probos.startup.cognitive_services import init_cognitive_services
from probos.startup.finalize import _orient_crew_after_stasis
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, StasisInterval, VesselClock

B0 = 1_800_000_000.0  # a constant wall epoch on a whole second, so every expected stamp is exact
_STAMP = "%Y-%m-%d %H:%M:%S"
_RECORD = re.compile(
    r"Duration: [^\n]*\((?P<seconds>\d+) s\)\n"
    r"  Shutdown: (?P<shutdown>[0-9-]+ [0-9:]+) UTC[^\n]*\n"
    r"  Resume: (?P<resume>[0-9-]+ [0-9:]+) UTC"
)


class _Wall:
    """A settable wall clock, read by the vessel clock and by Phase 4's own wall reads."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class _ClockThatCannotStart:
    """A vessel clock whose ledger cannot be opened: ``start()`` raises, as a database failure does."""

    async def start(self, *, previous_shutdown_wall: float | None = None) -> None:
        raise OSError("BF-1033 test: the ledger cannot be opened")

    async def stop(self) -> None:
        return None


class _CrewMember:
    """A crew agent as the warm-boot loop reads it (the shape tests/test_bf923_episodic_recall_callers.py uses)."""

    agent_type = "counselor"
    id = "counselor-0"
    sovereign_id = None
    callsign = "Troi"

    def __init__(self) -> None:
        self.orientation_text = ""

    def set_orientation(self, rendered: str, ctx: Any) -> None:
        self.orientation_text = rendered


def _stamp(wall_s: float) -> str:
    return datetime.fromtimestamp(wall_s, tz=timezone.utc).strftime(_STAMP) + " UTC"


def _epoch(stamp: str) -> float:
    return datetime.strptime(stamp, _STAMP).replace(tzinfo=timezone.utc).timestamp()


def _record_in(text: str) -> tuple[int, float, float]:
    """The rendered record's Duration in whole seconds, and its Shutdown and Resume as epoch seconds."""
    found = _RECORD.search(text)
    assert found is not None, text
    return int(found["seconds"]), _epoch(found["shutdown"]), _epoch(found["resume"])


async def _leave_mark(ledger: Path, at: float) -> None:
    """An earlier run of the vessel clock that persisted its last-alive mark at ``at``."""
    earlier = VesselClock(db_path=str(ledger), wall_fn=lambda: at)
    await earlier.start()
    await earlier.stop()


async def _phase_four(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clock: Any, wall: _Wall) -> Any:
    """Phase 4 alone, with the Ship's Archive off (the way tests/test_bf1018_vessel_clock.py runs it), its wall reads on ``wall``."""
    monkeypatch.setattr(
        "probos.startup.cognitive_services.time",
        SimpleNamespace(time=wall, perf_counter=time.perf_counter),
    )
    config = SystemConfig()
    for section in (
        config.self_mod, config.knowledge, config.records, config.orientation,
        config.social_verification, config.consultation, config.expertise, config.archive,
    ):
        section.enabled = False
    return await init_cognitive_services(
        config=config, data_dir=tmp_path, registry=object(), pools={}, llm_client=object(),
        trust_network=object(), hebbian_router=object(), episodic_memory=None, intent_bus=object(),
        working_memory=object(), event_log=object(), workflow_cache=object(), qa_reports={},
        submit_intent_with_consensus_fn=lambda *args, **kwargs: None,
        register_designed_agent_fn=lambda *args, **kwargs: None,
        unregister_designed_agent_fn=lambda *args, **kwargs: None,
        create_designed_pool_fn=lambda *args, **kwargs: None,
        set_probationary_trust_fn=lambda *args, **kwargs: None,
        add_skill_to_agents_fn=lambda *args, **kwargs: None,
        create_pool_fn=lambda *args, **kwargs: None,
        vessel_clock=clock,
    )


async def _rendered_record(result: Any) -> str:
    """Finalize's warm-boot orientation for one crew member, from the fields Phase 4 gives the runtime."""
    crew = _CrewMember()
    runtime = SimpleNamespace(
        _orientation_service=OrientationService(config=SystemConfig()),
        registry=SimpleNamespace(all=lambda: [crew]),
        ontology=None,
        episodic_memory=None,
        trust_network=None,
        callsign_registry=None,
        _lifecycle_state=result.lifecycle_state,
        _previous_session=result.previous_session,
        _stasis_duration=result.stasis_duration,
        _stasis_interval=result.stasis_interval,
    )
    assert await _orient_crew_after_stasis(runtime=runtime) == 1
    return crew.orientation_text


def test_the_record_fields_come_from_one_interval_and_agree_to_the_second() -> None:
    seconds, shutdown, resume = stasis_record_fields(StasisInterval(B0 + 0.9, B0 + 62.2, "heartbeat"))
    assert (shutdown, resume) == (_stamp(B0), _stamp(B0 + 62))
    assert seconds == 62.0  # the two stamps' difference; the interval itself is 61.3 s


def test_with_no_interval_the_record_says_not_measured_and_shows_no_stamps() -> None:
    assert stasis_record_fields(None) == (0.0, "", "")
    service = OrientationService(config=SystemConfig())
    agent = SimpleNamespace(callsign="Troi", agent_type="counselor", rank="Lieutenant", _birth_timestamp=None)
    text = service.render_warm_boot_orientation(service.build_orientation(agent, lifecycle_state="stasis_recovery"))
    assert "  Duration: not measured" in text
    assert "Shutdown:" not in text and "Resume:" not in text


async def test_a_slow_boot_after_phase_four_does_not_move_the_record_and_it_agrees_with_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": B0 + 0.9}))
    wall = _Wall(B0 + 62.2)
    clock = VesselClock(db_path=str(tmp_path / VESSEL_CLOCK_DB), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        wall.t += 600.0  # the boot runs ten more minutes before finalize orients the crew
        text = await _rendered_record(result)
    finally:
        await clock.stop()
    assert result.lifecycle_state == "stasis_recovery"
    assert result.stasis_interval == StasisInterval(B0 + 0.9, B0 + 62.2, "session_record")
    assert result.stasis_duration == pytest.approx(61.3)
    seconds, shutdown, resume = _record_in(text)
    assert (shutdown, resume) == (B0, B0 + 62)  # Phase 4's instant, not one read later in the boot
    assert seconds == resume - shutdown == 62


async def test_the_record_starts_at_the_clocks_last_mark_when_a_clean_stop_wrote_it_after_the_session_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """shutdown() writes session_last.json first and the clock's final mark last."""
    ledger = tmp_path / VESSEL_CLOCK_DB
    await _leave_mark(ledger, B0 + 10.8)
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": B0 + 3.0}))
    wall = _Wall(B0 + 70.3)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        text = await _rendered_record(result)
    finally:
        await clock.stop()
    assert result.stasis_interval == StasisInterval(B0 + 10.8, B0 + 70.3, "heartbeat")
    seconds, shutdown, resume = _record_in(text)
    assert (shutdown, resume) == (B0 + 10, B0 + 70)  # not the session record's B0 + 3
    assert seconds == resume - shutdown == 60


async def test_a_clock_that_cannot_start_leaves_a_record_from_the_session_record_to_one_instant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": B0 + 0.9}))
    wall = _Wall(B0 + 62.2)
    result = await _phase_four(tmp_path, monkeypatch, _ClockThatCannotStart(), wall)
    wall.t += 600.0
    text = await _rendered_record(result)
    assert result.lifecycle_state == "stasis_recovery"
    assert result.stasis_interval == StasisInterval(B0 + 0.9, B0 + 62.2, "session_record")
    seconds, shutdown, resume = _record_in(text)
    assert (shutdown, resume, seconds) == (B0, B0 + 62, 62)


@pytest.mark.parametrize(
    ("shutdown", "clock_starts", "earlier_mark", "lifecycle"),
    [
        pytest.param(B0 + 100.0, True, None, "stasis_recovery", id="record-after-the-boot"),
        pytest.param(B0 + 1.0, True, B0 + 100.0, "stasis_recovery", id="clock-mark-after-the-boot"),
        pytest.param(B0 + 100.0, False, None, "stasis_recovery", id="record-after-the-boot-no-clock"),
        pytest.param(-math.inf, False, None, "stasis_recovery", id="record-at-minus-infinity-no-clock"),
        pytest.param(None, False, None, "first_boot", id="no-record-no-clock"),
        pytest.param("yesterday", True, None, "first_boot", id="record-time-not-a-number"),
        pytest.param(str(int(B0 - 60)), True, None, "first_boot", id="record-time-a-numeric-string"),
        pytest.param(10**400, True, None, "first_boot", id="record-time-too-large-for-a-float"),
    ],
)
async def test_no_measurable_stasis_leaves_no_interval_and_a_zero_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    shutdown: Any, clock_starts: bool, earlier_mark: float | None, lifecycle: str,
) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    if earlier_mark is not None:
        await _leave_mark(ledger, earlier_mark)
    if shutdown is not None:
        (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": shutdown}))
    wall = _Wall(B0 + 50.0)
    clock: Any = VesselClock(db_path=str(ledger), wall_fn=wall) if clock_starts else _ClockThatCannotStart()
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
    finally:
        await clock.stop()
    assert result.lifecycle_state == lifecycle
    assert result.stasis_interval is None
    assert result.stasis_duration == 0.0


async def test_a_first_boot_reports_no_stasis_even_when_the_clock_recorded_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    await _leave_mark(ledger, B0 + 5.0)  # a run that never wrote a session record
    wall = _Wall(B0 + 100.0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        assert clock.boot_stasis == StasisInterval(B0 + 5.0, B0 + 100.0, "heartbeat")  # premise: the ledger has one
    finally:
        await clock.stop()
    assert result.lifecycle_state == "first_boot"
    assert result.stasis_interval is None
    assert result.stasis_duration == 0.0


def test_the_all_hands_post_shows_the_same_interval_as_the_record() -> None:
    body = stasis_recovery_announcement(StasisInterval(B0 + 0.9, B0 + 62.2, "heartbeat"))
    assert "Stasis duration: 1m 2s." in body
    assert f"Stasis began: {_stamp(B0)}; ended: {_stamp(B0 + 62)}." in body
    unmeasured = stasis_recovery_announcement(None)
    assert "Stasis duration: not measured." in unmeasured
    assert "Stasis began: unknown; ended: unknown." in unmeasured


def test_an_interval_inside_one_whole_second_is_a_measured_zero_in_the_record_and_the_post() -> None:
    interval = StasisInterval(B0 + 0.1, B0 + 0.8, "heartbeat")
    seconds, shutdown, resume = stasis_record_fields(interval)
    assert (seconds, shutdown, resume) == (0.0, _stamp(B0), _stamp(B0))  # premise: measured, inside one second
    service = OrientationService(config=SystemConfig())
    agent = SimpleNamespace(callsign="Troi", agent_type="counselor", rank="Lieutenant", _birth_timestamp=None)
    ctx = service.build_orientation(
        agent, lifecycle_state="stasis_recovery",
        stasis_duration=seconds, stasis_shutdown_utc=shutdown, stasis_resume_utc=resume,
    )
    text = service.render_warm_boot_orientation(ctx)
    assert f"  Duration: 0s (0 s)\n  Shutdown: {shutdown}" in text
    assert "not measured" not in text
    assert "Stasis duration: 0s." in stasis_recovery_announcement(interval)
