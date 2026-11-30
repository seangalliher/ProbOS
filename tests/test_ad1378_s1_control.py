"""AD-1378 S1 (#1935), H4: the hearing control: the Captain's mute, the listening indicator and the routes.

``HearingControl`` over a real ``ProfileStore`` on a temporary ``crew_profiles.db`` (the mute's home, 5a), and the
``/api/hearing`` routes on a minimal app over a stand-in runtime, called on the test's own loop through
``httpx.ASGITransport`` (never ``TestClient``). Nothing here opens a device or starts a process. R11 (the mute latch and
``finish_listen``) and R20 (the HXI's route shapes) are named below.

The two ``ad1378_hxi_hearing_*.json`` fixtures are copies of ``ui/src/__tests__/fixtures/ad1378/hearing-state.json`` and
``hearing-mute-200.json``, from the UI branch (UH1, ``feat/ad-1378-hxi-ui-20261129``). The test reads them from this
repository only.
"""

from __future__ import annotations

import ast
import contextlib
import json
import logging
import re
import sqlite3
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from probos.audio.hearing.control import (
    HearingControl,
    ListenTicket,
    MuteNotSavedError,
    ProfileMissingError,
    iso_z,
)
from probos.config import AuthConfig, SystemConfig
from probos.config_models import HearingConfig
from probos.crew_profile import CrewProfile, PerceptionProfile, ProfileStore
from probos.event_persistence import DECLARATIONS, Persistence, assert_complete
from probos.events import EventType
from probos.routers import hearing as hearing_routes

AGENT = "counselor-0"
OTHER = "counselor-1"
VISITOR = "visitor-0"
TOKEN = "hearing-test-token"
FIXTURES = Path(__file__).parent / "fixtures"
START = 1_700_000_000.0
MAX_MUTE_EPOCH_S = 32503680000.0  # 3000-01-01T00:00:00Z, the last mute time the profile reader keeps
ISO_Z = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
DEVICE_PROFILE = {
    "v": 1,
    "input": {"device": "Analog (3+4) (RME Babyface Pro)", "host_api": "wasapi", "channel": 1},
    "label": "Analog (3+4) (RME Babyface Pro)",
    "pitch": {"fmin_hz": 175.0, "fmax_hz": 1760.0},
}


class _Clock:
    """A wall clock that moves one second per read, so each change has its own time."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> float:
        self.now += 1.0
        return self.now


class _Events:
    def __init__(self) -> None:
        self.rows: list[tuple[EventType, dict[str, Any]]] = []

    def __call__(self, event: EventType, data: dict[str, Any]) -> None:
        self.rows.append((event, data))

    def listening(self) -> list[dict[str, Any]]:
        return [data for event, data in self.rows if event is EventType.HEARING_LISTENING_CHANGED]

    def mutes(self) -> list[dict[str, Any]]:
        return [data for event, data in self.rows if event is EventType.HEARING_MUTE_CHANGED]


class _Killer:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, reason: str) -> None:
        self.calls.append(reason)


class _Flaky:
    """A profile store whose writes fail on demand; reads go to the real store."""

    def __init__(self, inner: ProfileStore) -> None:
        self.inner = inner
        self.fail = False

    def get(self, agent_id: str) -> CrewProfile | None:
        return self.inner.get(agent_id)

    def update(self, profile: CrewProfile) -> None:
        if self.fail:
            raise sqlite3.OperationalError("disk I/O error")
        self.inner.update(profile)


def _store(tmp_path: Path, *agent_ids: str) -> ProfileStore:
    store = ProfileStore(str(tmp_path / "crew_profiles.db"))
    for agent_id in agent_ids:
        store.get_or_create(agent_id, agent_type="counselor", callsign="Ezri")
    return store


def _control(tmp_path: Path, *agent_ids: str) -> tuple[HearingControl, _Events, _Flaky]:
    events, flaky = _Events(), _Flaky(_store(tmp_path, *(agent_ids or (AGENT,))))
    return HearingControl(events, profiles=flaky, clock=_Clock()), events, flaky


def _begin(control: HearingControl, agent_id: str = AGENT) -> tuple[ListenTicket, _Killer]:
    killer = _Killer()
    ticket = control.begin_listen(agent_id, killer=killer)
    assert isinstance(ticket, ListenTicket)  # premise: nothing muted and nothing in flight
    return ticket, killer


def _hear(control: HearingControl, ticket: ListenTicket) -> None:
    control.mark_listening(ticket.listen_id, input_label="the Captain's violin", channel=1, started_at=START + 0.5)


# ---- the config (4a) ---------------------------------------------------------------------------------------------


def test_hearing_config_is_off_by_default_and_refuses_what_music_refuses() -> None:
    off = HearingConfig()
    assert (off.enabled, off.crew_allowlist, off.max_listen_seconds) == (False, [], 30.0)
    assert (off.python_path, off.profile_path) == ("tools/hearing/venv/Scripts/python", "tools/hearing/hearing.json")
    assert HearingConfig(crew_allowlist=["counselor", "ops_1"]).crew_allowlist == ["counselor", "ops_1"]
    assert SystemConfig().hearing == off  # the section is on SystemConfig, off, with no one named
    for bad in (
        {"python_path": "  "}, {"profile_path": "a\x00b"}, {"crew_allowlist": ["Counselor"]}, {"crew_allowlist": ["api_key_holder"]},
        {"crew_allowlist": ["counselor", "counselor"]}, {"max_listen_seconds": 0.5}, {"max_listen_seconds": 61},
        {"max_listen_seconds": float("nan")},
    ):
        with pytest.raises(ValueError):
            HearingConfig(**bad)


# ---- the profile fields (4g, 5a-1) -------------------------------------------------------------------------------


def test_on_by_default_for_a_legacy_profile(tmp_path: Path) -> None:
    legacy = {"agent_id": AGENT, "agent_type": "counselor", "perception": {"engagement_enabled": True, "initial_mode": "ambient"}}
    assert CrewProfile.from_dict(legacy).perception.hearing_muted is False
    assert CrewProfile.from_dict(legacy).perception.hearing_mute_changed_at == 0.0
    assert CrewProfile.from_dict({"agent_id": AGENT}).perception == PerceptionProfile()  # no perception block at all
    db = tmp_path / "crew_profiles.db"
    store = ProfileStore(str(db))
    with contextlib.closing(sqlite3.connect(db)) as conn:
        conn.execute("INSERT INTO crew_profiles (agent_id, data) VALUES (?, ?)", (AGENT, json.dumps(legacy)))
        conn.commit()
    store.close()
    reloaded_store = ProfileStore(str(db))
    reloaded = reloaded_store.get(AGENT)
    reloaded_store.close()
    assert reloaded is not None and reloaded.perception.hearing_muted is False


@pytest.mark.parametrize("raw", [True, "false", 1, None, 0, "", [], {}])
def test_mute_value_parse_fails_closed(raw: object, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="probos.crew_profile"):
        profile = CrewProfile.from_dict({"agent_id": AGENT, "perception": {"hearing_muted": raw}})
    assert profile.perception.hearing_muted is True
    warned = [r.getMessage() for r in caplog.records if r.name == "probos.crew_profile"]
    assert bool(warned) == (raw is not True)  # exactly True is a plain mute; any other present value is a corrupt one
    assert all(AGENT in message for message in warned)


def test_a_false_mute_reads_as_on_and_a_corrupt_time_never_fails_the_load(caplog: pytest.LogCaptureFixture) -> None:
    on = CrewProfile.from_dict({"agent_id": AGENT, "perception": {"hearing_muted": False, "hearing_mute_changed_at": "yesterday"}})
    assert (on.perception.hearing_muted, on.perception.hearing_mute_changed_at) == (False, 0.0)
    kept = CrewProfile.from_dict({"agent_id": AGENT, "perception": {"hearing_muted": True, "hearing_mute_changed_at": 12.5}})
    assert (kept.perception.hearing_muted, kept.perception.hearing_mute_changed_at) == (True, 12.5)
    assert not caplog.records  # False and True are well-formed


_PAST_THE_BOUND = [10**400, -(10**400), 1e100, 253402300799, MAX_MUTE_EPOCH_S + 1, float("nan"), float("inf"), -1.0, True, "x"]


@pytest.mark.parametrize(
    "raw",
    _PAST_THE_BOUND,
    ids=["10**400", "-(10**400)", "1e100", "year-9999", "bound+1", "nan", "inf", "-1.0", "True", "str"],
)
def test_an_unusable_mute_time_reads_as_zero_and_keeps_the_profile(raw: object) -> None:
    # AD-1378 S1 (#1935): the time is a display value; it must never cost the profile its mute or its other fields.
    profile = CrewProfile.from_dict(
        {"agent_id": AGENT, "perception": {"camera_device_id": "cam-7", "hearing_muted": True, "hearing_mute_changed_at": raw}}
    )
    assert (profile.perception.hearing_muted, profile.perception.camera_device_id) == (True, "cam-7")
    assert profile.perception.hearing_mute_changed_at == 0.0


@pytest.mark.parametrize("raw", [0.0, 1.5, MAX_MUTE_EPOCH_S])
def test_a_mute_time_inside_the_bound_is_kept(raw: float) -> None:
    profile = CrewProfile.from_dict({"agent_id": AGENT, "perception": {"hearing_muted": True, "hearing_mute_changed_at": raw}})
    assert profile.perception.hearing_mute_changed_at == raw
    iso_z(profile.perception.hearing_mute_changed_at)  # every kept value formats


def _write_row(db: Path, agent_id: str, perception: dict[str, Any]) -> None:
    row = json.dumps({"agent_id": agent_id, "agent_type": "counselor", "callsign": "Ezri", "perception": perception})
    with contextlib.closing(sqlite3.connect(db)) as conn:
        conn.execute("INSERT OR REPLACE INTO crew_profiles (agent_id, data) VALUES (?, ?)", (agent_id, row))
        conn.commit()


# ---- the mute (5a-2, 5a-6, 5a-7) ---------------------------------------------------------------------------------


def test_missing_profile_reads_as_muted_and_unmute_is_404(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    control, events, _ = _control(tmp_path)
    with caplog.at_level(logging.WARNING, logger="probos.audio.hearing.control"):
        assert control.muted("ghost-0") is True
        assert control.muted("ghost-0") is True
    assert len([r for r in caplog.records if "ghost-0" in r.getMessage()]) == 1  # one WARNING, not one per read
    state = control.state("ghost-0")
    assert (state.muted, state.problem, state.listening) == (True, "profile_missing", False)
    with pytest.raises(ProfileMissingError):
        control.set_muted("ghost-0", False)
    outcome = control.set_muted("ghost-0", True)
    assert (outcome.changed, outcome.durable, outcome.changed_at) == (False, False, 0.0)
    assert events.rows == []
    assert control.begin_listen("ghost-0", killer=_Killer()) == "muted"


def test_mute_persists_across_a_new_profile_store(tmp_path: Path) -> None:
    control, _, flaky = _control(tmp_path)
    muted_at = control.set_muted(AGENT, True).changed_at
    flaky.inner.close()
    second_store = ProfileStore(str(tmp_path / "crew_profiles.db"))
    second = HearingControl(_Events(), profiles=second_store)
    assert second.muted(AGENT) is True  # a restart: the mute is in memory before anything runs
    assert second.state(AGENT).mute_changed_at == muted_at
    second.set_muted(AGENT, False)
    second_store.close()
    third_store = ProfileStore(str(tmp_path / "crew_profiles.db"))
    assert HearingControl(_Events(), profiles=third_store).muted(AGENT) is False
    third_store.close()


def test_mute_and_unmute_emit_once_each_and_repeat_is_silent(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path)
    assert control.muted(AGENT) is False
    first = control.set_muted(AGENT, True)
    again = control.set_muted(AGENT, True)
    assert (first.changed, first.durable, again.changed, again.durable) == (True, True, False, True)
    assert again.changed_at == first.changed_at
    assert [(row["muted"], row["durable"]) for row in events.mutes()] == [(True, True)]
    off = control.set_muted(AGENT, False)
    off_again = control.set_muted(AGENT, False)
    assert (off.changed, off_again.changed) == (True, False)
    assert [row["muted"] for row in events.mutes()] == [True, False]
    for row in events.mutes():
        assert set(row) == {"agent_id", "muted", "changed_at", "durable"}
        assert row["agent_id"] == AGENT and ISO_Z.fullmatch(row["changed_at"])
    assert [event for event, _ in events.rows] == [EventType.HEARING_MUTE_CHANGED] * 2
    assert events.mutes()[0]["changed_at"] == iso_z(first.changed_at)


def test_mute_write_failure_stays_muted_and_reports_not_durable(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    control, events, flaky = _control(tmp_path)
    flaky.fail = True
    with caplog.at_level(logging.ERROR, logger="probos.audio.hearing.control"):
        outcome = control.set_muted(AGENT, True)
    assert (outcome.changed, outcome.durable) == (True, False)
    assert control.muted(AGENT) is True and control.begin_listen(AGENT, killer=_Killer()) == "muted"
    assert control.state(AGENT).mute_durable is False
    assert [(row["muted"], row["durable"]) for row in events.mutes()] == [(True, False)]
    assert any(r.levelno == logging.ERROR and AGENT in r.getMessage() for r in caplog.records)


def test_unmute_write_failure_stays_muted_and_emits_nothing(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    control, events, flaky = _control(tmp_path)
    control.set_muted(AGENT, True)
    before = list(events.rows)
    flaky.fail = True
    with caplog.at_level(logging.ERROR, logger="probos.audio.hearing.control"), pytest.raises(MuteNotSavedError):
        control.set_muted(AGENT, False)
    assert control.muted(AGENT) is True  # the flag went back to muted before anything else could read it
    assert control.begin_listen(AGENT, killer=_Killer()) == "muted"
    assert events.rows == before
    assert any(r.levelno == logging.ERROR for r in caplog.records)
    flaky.fail = False
    assert control.set_muted(AGENT, False).changed is True  # and a later unmute still works
    assert control.muted(AGENT) is False


def test_a_refused_unmute_commit_does_not_become_durable_later(tmp_path: Path) -> None:
    # AD-1378 S1 (#1935): a real commit-stage failure, no mock: a second connection's open SELECT holds a SHARED lock,
    # so the store's INSERT runs and its COMMIT raises "database is locked".
    store = _store(tmp_path, AGENT, OTHER)
    control = HearingControl(_Events(), profiles=store, clock=_Clock())
    first = control.set_muted(AGENT, True)
    assert store._conn is not None
    store._conn.execute("PRAGMA busy_timeout=0")
    with contextlib.closing(sqlite3.connect(tmp_path / "crew_profiles.db")) as reader:
        cursor = reader.execute("SELECT agent_id FROM crew_profiles")
        cursor.fetchone()
        with pytest.raises(MuteNotSavedError) as refused:
            control.set_muted(AGENT, False)
        cursor.close()
    assert isinstance(refused.value.__cause__, sqlite3.OperationalError)  # premise: the store's own commit refused it
    assert "locked" in str(refused.value.__cause__)
    assert control.muted(AGENT) is True
    assert control.state(AGENT).mute_changed_at == first.changed_at  # the failed unmute's time is not kept
    assert store._conn.in_transaction is False
    other = store.get(OTHER)
    assert other is not None
    store.update(other)  # another agent's ordinary update
    store.close()
    reopened = ProfileStore(str(tmp_path / "crew_profiles.db"))
    try:
        persisted = reopened.get(AGENT)
        assert persisted is not None
        assert (persisted.perception.hearing_muted, persisted.perception.hearing_mute_changed_at) == (True, first.changed_at)
    finally:
        reopened.close()


def test_a_refused_unmute_keeps_the_first_mutes_time(tmp_path: Path) -> None:
    control, _, flaky = _control(tmp_path)
    first = control.set_muted(AGENT, True)
    flaky.fail = True
    with pytest.raises(MuteNotSavedError):
        control.set_muted(AGENT, False)
    assert control.state(AGENT).mute_changed_at == first.changed_at
    assert control.set_muted(AGENT, True).changed_at == first.changed_at  # still the first mute, not a new one


def test_begin_listen_refuses_while_muted(tmp_path: Path) -> None:
    control, _, _ = _control(tmp_path)
    control.set_muted(AGENT, True)
    assert control.begin_listen(AGENT, killer=_Killer()) == "muted"
    control.set_muted(AGENT, False)
    assert isinstance(control.begin_listen(AGENT, killer=_Killer()), ListenTicket)  # premise: the refusal was the mute


# ---- the listening indicator (D11) -------------------------------------------------------------------------------


def test_listening_true_then_false_once_each(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path)
    ticket, _ = _begin(control)
    assert events.rows == [] and control.state(AGENT).listening is False  # a ticket is not yet a listen
    _hear(control, ticket)
    _hear(control, ticket)
    assert control.state(AGENT).listening is True
    control.end_listen(ticket.listen_id, "phrase_end")
    control.end_listen(ticket.listen_id, "max_seconds")
    assert events.listening() == [
        {"agent_id": AGENT, "listen_id": ticket.listen_id, "listening": True, "input_label": "the Captain's violin",
         "channel": 1, "started_at": iso_z(START + 0.5), "ended_by": None},
        {"agent_id": AGENT, "listen_id": ticket.listen_id, "listening": False, "input_label": "the Captain's violin",
         "channel": 1, "started_at": iso_z(START + 0.5), "ended_by": "phrase_end"},
    ]
    assert control.state(AGENT).listening is False


def test_listening_after_end_is_ignored(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path)
    ticket, _ = _begin(control)
    control.end_listen(ticket.listen_id, "failed")
    _hear(control, ticket)
    control.mark_listening("no-such-listen", input_label="x", channel=1, started_at=START)
    assert events.rows == [] and control.state(AGENT).listening is False


def test_killed_before_listening_emits_nothing(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path)
    ticket, killer = _begin(control)
    control.set_muted(AGENT, True)
    _hear(control, ticket)  # the worker's line was already on its way when the mute landed
    control.end_listen(ticket.listen_id, "muted")
    assert killer.calls == ["muted"]
    assert events.listening() == []  # the input was never reported open, so no indicator ever lit
    assert [row["muted"] for row in events.mutes()] == [True]
    assert control.finish_listen(ticket.listen_id) is True


def test_mute_kills_listen_in_flight_and_ends_it_once(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path)
    ticket, killer = _begin(control)
    _hear(control, ticket)
    control.set_muted(AGENT, True)
    control.set_muted(AGENT, True)
    control.end_listen(ticket.listen_id, "failed")  # the tool's own end, later: nothing more to say
    assert killer.calls == ["muted"]
    assert [event for event, _ in events.rows] == [
        EventType.HEARING_LISTENING_CHANGED, EventType.HEARING_LISTENING_CHANGED, EventType.HEARING_MUTE_CHANGED,
    ]
    assert [(row["listening"], row["ended_by"]) for row in events.listening()] == [(True, None), (False, "muted")]


def test_close_ends_listen_with_shutdown_and_keeps_the_mute(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path, AGENT, OTHER)
    ticket, killer = _begin(control)
    _hear(control, ticket)
    control.set_muted(OTHER, True)
    control.close()
    assert killer.calls == ["shutdown"]
    rows = list(events.rows)
    control.close()  # idempotent: no second indicator event, whatever the killer is told again
    assert set(killer.calls) == {"shutdown"} and events.rows == rows
    assert [(row["listening"], row["ended_by"]) for row in events.listening()] == [(True, None), (False, "shutdown")]
    assert (control.muted(AGENT), control.muted(OTHER)) == (False, True)  # a shutdown never changes a mute


# ---- R11: the ticket outlives the listening state, and a mute latches it ------------------------------------------


def test_mute_after_captured_latches_and_kills_the_analysis(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path)
    ticket, killer = _begin(control)
    _hear(control, ticket)
    control.end_listen(ticket.listen_id, "phrase_end")  # `captured`: the device is closed, the analysis runs
    control.set_muted(AGENT, True)
    assert killer.calls == ["muted"]
    assert [(row["listening"], row["ended_by"]) for row in events.listening()] == [(True, None), (False, "phrase_end")]
    assert control.finish_listen(ticket.listen_id) is True


def test_mute_then_unmute_during_a_listen_still_discards(tmp_path: Path) -> None:
    control, _, _ = _control(tmp_path)
    ticket, _ = _begin(control)
    _hear(control, ticket)
    control.set_muted(AGENT, True)
    control.set_muted(AGENT, False)
    assert control.muted(AGENT) is False  # premise: he has unmuted already
    assert control.finish_listen(ticket.listen_id) is True  # and the numbers still do not come back


def test_finish_listen_without_a_mute_is_false(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path)
    ticket, killer = _begin(control)
    _hear(control, ticket)
    control.end_listen(ticket.listen_id, "phrase_end")
    rows = len(events.rows)
    assert control.finish_listen(ticket.listen_id) is False
    assert len(events.rows) == rows and killer.calls == []  # finishing emits nothing and kills nothing


def test_busy_until_finish_listen_then_free_and_idempotent(tmp_path: Path) -> None:
    control, _, _ = _control(tmp_path)
    ticket, killer = _begin(control)
    assert control.begin_listen(AGENT, killer=_Killer()) == "busy"
    _hear(control, ticket)
    control.end_listen(ticket.listen_id, "phrase_end")
    assert control.begin_listen(AGENT, killer=_Killer()) == "busy"  # ended, but the ticket lives through the analysis
    control.set_muted(AGENT, True)
    assert killer.calls == ["muted"]  # its killer was still registered
    control.set_muted(AGENT, False)
    assert control.finish_listen(ticket.listen_id) is True
    assert control.finish_listen(ticket.listen_id) is False and control.finish_listen("unknown") is False
    assert isinstance(control.begin_listen(AGENT, killer=_Killer()), ListenTicket)


def test_close_kills_a_ticket_whose_listening_already_ended(tmp_path: Path) -> None:
    control, events, _ = _control(tmp_path)
    ticket, killer = _begin(control)
    _hear(control, ticket)
    control.end_listen(ticket.listen_id, "phrase_end")
    rows = len(events.rows)
    control.close()
    assert killer.calls == ["shutdown"]
    assert len(events.rows) == rows  # the listening state had ended already: nothing more to say
    assert control.finish_listen(ticket.listen_id) is False


# ---- the routes (4d, 4e, R17, R18, R20) --------------------------------------------------------------------------


class _Registry:
    def __init__(self, *agents: SimpleNamespace) -> None:
        self._agents = {agent.id: agent for agent in agents}

    def get(self, agent_id: str) -> SimpleNamespace | None:
        return self._agents.get(agent_id)

    def all(self) -> list[SimpleNamespace]:
        return list(self._agents.values())


class _Ontology:
    def get_crew_agent_types(self) -> set[str]:
        return {"counselor"}


class _Identities:
    def __init__(self, slots: dict[str, str]) -> None:
        self._slots = slots

    def resolve_slot_id(self, identity: str) -> str | None:
        return self._slots.get(identity)


def _agent(agent_id: str, agent_type: str, callsign: str) -> SimpleNamespace:
    return SimpleNamespace(id=agent_id, agent_type=agent_type, callsign=callsign)


@contextlib.asynccontextmanager
async def _routes(
    tmp_path: Path,
    *,
    control: bool = True,
    allowlist: tuple[str, ...] = ("counselor",),
    profile: dict[str, Any] | str | None = DEVICE_PROFILE,
    profiled: tuple[str, ...] = (AGENT,),
) -> AsyncIterator[SimpleNamespace]:
    """The hearing router over a stand-in runtime: a real control and profile store, a crew of two and a visitor."""
    profile_path = tmp_path / "hearing.json"
    if profile is not None:
        profile_path.write_text(profile if isinstance(profile, str) else json.dumps(profile), encoding="utf-8")
    events, route_events = _Events(), []
    flaky = _Flaky(_store(tmp_path, *profiled))
    hearing_control = HearingControl(events, profiles=flaky, clock=_Clock())
    runtime = SimpleNamespace(
        config=SystemConfig(
            auth=AuthConfig(crew_scope_token=TOKEN),
            hearing=HearingConfig(enabled=True, crew_allowlist=list(allowlist), profile_path=str(profile_path)),
        ),
        registry=_Registry(_agent(AGENT, "counselor", "Ezri"), _agent(OTHER, "counselor", "Neelix"), _agent(VISITOR, "visitor", "Guest")),
        ontology=_Ontology(),
        identity_registry=_Identities({"7f0c2f4e-3d0a-4d3e-9f57-0c5f1d6b2a11": AGENT}),
        emit_event=lambda *args: route_events.append(args),
    )
    if control:
        runtime.hearing_control = hearing_control
    app = FastAPI()
    app.include_router(hearing_routes.router)
    app.state.runtime = runtime
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            yield SimpleNamespace(client=client, control=hearing_control, events=events, route_events=route_events, flaky=flaky)
    finally:
        flaky.inner.close()


_AUTH = {"Authorization": f"Bearer {TOKEN}"}


async def test_routes_require_crew_scope(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        for method, path in (("GET", "/api/hearing/state"), ("POST", f"/api/hearing/{AGENT}/mute"), ("POST", f"/api/hearing/{AGENT}/unmute")):
            assert (await rig.client.request(method, path)).status_code == 401
            assert (await rig.client.request(method, path, headers={"Authorization": "Bearer wrong"})).status_code == 401
        assert rig.control.muted(AGENT) is False and rig.events.rows == []  # a refused request changed nothing
        assert (await rig.client.get("/api/hearing/state", headers=_AUTH)).status_code == 200
        assert (await rig.client.post(f"/api/hearing/{AGENT}/mute", headers=_AUTH)).status_code == 200


async def test_route_404_422_503(tmp_path: Path) -> None:
    async with _routes(tmp_path, control=False) as rig:
        for method, path in (("GET", "/api/hearing/state"), ("POST", f"/api/hearing/{AGENT}/mute"), ("POST", f"/api/hearing/{AGENT}/unmute")):
            answer = await rig.client.request(method, path, headers=_AUTH)
            assert (answer.status_code, answer.json()) == (503, {"detail": "hearing_unavailable"})  # disabled: no control wired
    async with _routes(tmp_path, profiled=(AGENT, VISITOR)) as rig:
        for verb in ("mute", "unmute"):
            missing = await rig.client.post(f"/api/hearing/no-such-agent/{verb}", headers=_AUTH)
            assert (missing.status_code, missing.json()) == (404, {"detail": "agent_not_found"})
            refused = await rig.client.post(f"/api/hearing/{VISITOR}/{verb}", headers=_AUTH)
            assert (refused.status_code, refused.json()) == (422, {"detail": "not_enabled_for_agent"})
        by_certificate = await rig.client.post("/api/hearing/7f0c2f4e-3d0a-4d3e-9f57-0c5f1d6b2a11/mute", headers=_AUTH)
        assert by_certificate.status_code == 200 and by_certificate.json()["agent_id"] == AGENT  # R18: the runtime id, never the UUID
        no_profile = await rig.client.post(f"/api/hearing/{OTHER}/unmute", headers=_AUTH)
        assert (no_profile.status_code, no_profile.json()) == (404, {"detail": "profile_not_found"})
        mute_no_profile = await rig.client.post(f"/api/hearing/{OTHER}/mute", headers=_AUTH)
        assert mute_no_profile.status_code == 200 and mute_no_profile.json()["changed"] is False
        rig.flaky.fail = True
        unmute_failed = await rig.client.post(f"/api/hearing/{AGENT}/unmute", headers=_AUTH)
        assert (unmute_failed.status_code, unmute_failed.json()) == (503, {"detail": "mute_store_write_failed"})  # R17: a bare code
        assert rig.control.muted(AGENT) is True  # the mute applied above is still in force
        rig.flaky.fail = False
        await rig.client.post(f"/api/hearing/{AGENT}/unmute", headers=_AUTH)
        rig.flaky.fail = True
        not_durable = await rig.client.post(f"/api/hearing/{AGENT}/mute", headers=_AUTH)
        assert (not_durable.status_code, not_durable.json()) == (
            503, {"detail": {"code": "mute_not_durable", "applied_until_restart": True}},  # R17: a code with fields
        )
        assert rig.control.muted(AGENT) is True and rig.events.mutes()[-1]["durable"] is False


async def test_single_emission_owner(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        await rig.client.get("/api/hearing/state", headers=_AUTH)
        await rig.client.post(f"/api/hearing/{AGENT}/mute", headers=_AUTH)
        await rig.client.post(f"/api/hearing/{AGENT}/mute", headers=_AUTH)
        await rig.client.post(f"/api/hearing/{AGENT}/unmute", headers=_AUTH)
        assert rig.route_events == []  # the routes never reach the runtime's emitter
        assert [row["muted"] for row in rig.events.mutes()] == [True, False]  # the control emitted each change once
    tree = ast.parse(Path(hearing_routes.__file__).read_text(encoding="utf-8"))
    emitters = [
        node.lineno for node in ast.walk(tree)
        if isinstance(node, ast.Call) and "emit" in (getattr(node.func, "attr", "") or getattr(node.func, "id", "")).lower()
    ]
    assert emitters == []
    assert not any(isinstance(node, ast.Attribute) and node.attr in ("HEARING_MUTE_CHANGED", "HEARING_LISTENING_CHANGED") for node in ast.walk(tree))


def test_hearing_events_declared_durable() -> None:
    assert DECLARATIONS["HEARING_MUTE_CHANGED"] is Persistence.DURABLE
    assert DECLARATIONS["HEARING_LISTENING_CHANGED"] is Persistence.DURABLE
    assert (EventType.HEARING_MUTE_CHANGED.value, EventType.HEARING_LISTENING_CHANGED.value) == (
        "hearing_mute_changed", "hearing_listening_changed",
    )
    assert assert_complete(EventType.__members__) is None  # the import-time declaration check, run again


async def test_get_state_matches_the_last_events(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        async def entry() -> dict[str, Any]:
            answer = await rig.client.get("/api/hearing/state", headers=_AUTH)
            assert answer.status_code == 200
            assert [row["agent_id"] for row in answer.json()["agents"]] == [AGENT, OTHER]  # the allowlisted crew, in id order
            return answer.json()["agents"][0]

        idle = await entry()
        assert (idle["hearing"], idle["muted"], idle["mute_changed_at"], idle["listening"], idle["listen_id"]) == ("on", False, None, False, None)
        assert (idle["agent_type"], idle["callsign"], idle["mute_durable"], idle["problem"]) == ("counselor", "Ezri", True, None)
        ticket, _ = _begin(rig.control)
        _hear(rig.control, ticket)
        live = await entry()
        last = rig.events.listening()[-1]
        assert (live["listening"], live["listen_id"], live["listen_started_at"]) == (True, last["listen_id"], last["started_at"])
        rig.control.end_listen(ticket.listen_id, "phrase_end")
        rig.control.finish_listen(ticket.listen_id)
        assert (await entry())["listening"] is False
        await rig.client.post(f"/api/hearing/{AGENT}/mute", headers=_AUTH)
        muted = await entry()
        assert (muted["hearing"], muted["muted"], muted["mute_changed_at"]) == ("muted", True, rig.events.mutes()[-1]["changed_at"])
        await rig.client.post(f"/api/hearing/{AGENT}/unmute", headers=_AUTH)
        assert (await entry())["hearing"] == "on"
        other = (await rig.client.get("/api/hearing/state", headers=_AUTH)).json()["agents"][1]
        assert (other["agent_id"], other["hearing"], other["problem"]) == (OTHER, "muted", "profile_missing")  # no profile: closed


async def test_get_reports_input_without_opening_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the state route must not start a process")

    monkeypatch.setattr("subprocess.Popen", refuse)
    sys.modules.pop("sounddevice", None)
    async with _routes(tmp_path) as rig:
        body = (await rig.client.get("/api/hearing/state", headers=_AUTH)).json()
        assert body["input"] == {"label": DEVICE_PROFILE["label"], "device": DEVICE_PROFILE["input"]["device"], "channel": 1}
        assert "input_problem" not in body
    clip = {**DEVICE_PROFILE, "input": {"clip": "clips/open-a.wav"}}
    async with _routes(tmp_path, profile=clip) as rig:
        body = (await rig.client.get("/api/hearing/state", headers=_AUTH)).json()
        assert body["input"] == {"label": DEVICE_PROFILE["label"], "clip": "clips/open-a.wav", "channel": 1}
    for broken in (None, "{not json", json.dumps({"v": 1, "label": "x"}), json.dumps({**DEVICE_PROFILE, "input": {"device": 3}})):
        (tmp_path / "hearing.json").unlink(missing_ok=True)
        async with _routes(tmp_path, profile=broken) as rig:
            body = (await rig.client.get("/api/hearing/state", headers=_AUTH)).json()
            assert body["input"] is None and isinstance(body["input_problem"], str) and body["input_problem"]
    assert "sounddevice" not in sys.modules


async def test_state_shape_matches_the_hxi_fixture(tmp_path: Path) -> None:
    state_fixture = json.loads((FIXTURES / "ad1378_hxi_hearing_state.json").read_text(encoding="utf-8"))
    mute_fixture = json.loads((FIXTURES / "ad1378_hxi_hearing_mute_200.json").read_text(encoding="utf-8"))
    async with _routes(tmp_path) as rig:
        state = (await rig.client.get("/api/hearing/state", headers=_AUTH)).json()
        muted = await rig.client.post(f"/api/hearing/{AGENT}/mute", headers=_AUTH)
    assert set(state) == set(state_fixture)
    assert set(state["agents"][0]) == set(state_fixture["agents"][0])
    assert set(state["input"]) == set(state_fixture["input"])
    assert muted.status_code == 200 and set(muted.json()) == set(mute_fixture)
    assert muted.json()["changed_at"] and ISO_Z.fullmatch(muted.json()["changed_at"])


async def test_a_stored_mute_time_past_the_bound_neither_drops_the_profile_nor_breaks_state(tmp_path: Path) -> None:
    # AD-1378 S1 (#1935): the store's reload, then the route over the reloaded profile.
    seed = _store(tmp_path, AGENT)
    seed.close()
    _write_row(tmp_path / "crew_profiles.db", AGENT, {"camera_device_id": "cam-7", "hearing_muted": True, "hearing_mute_changed_at": 10**400})
    reloaded = ProfileStore(str(tmp_path / "crew_profiles.db"))
    try:
        profile = reloaded.get(AGENT)
        assert profile is not None
        assert (profile.perception.hearing_muted, profile.perception.camera_device_id) == (True, "cam-7")
    finally:
        reloaded.close()
    _write_row(tmp_path / "crew_profiles.db", AGENT, {"camera_device_id": "cam-7", "hearing_muted": True, "hearing_mute_changed_at": 1e100})
    async with _routes(tmp_path, profiled=()) as rig:
        answer = await rig.client.get("/api/hearing/state", headers=_AUTH)
        assert answer.status_code == 200
        entry = answer.json()["agents"][0]
        assert (entry["agent_id"], entry["muted"], entry["mute_changed_at"]) == (AGENT, True, None)


async def test_a_refused_unmute_shows_the_first_mutes_time_on_the_route(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        first = rig.control.set_muted(AGENT, True)
        rig.flaky.fail = True
        refused = await rig.client.post(f"/api/hearing/{AGENT}/unmute", headers=_AUTH)
        assert refused.status_code == 503  # premise: the unmute was refused
        entry = (await rig.client.get("/api/hearing/state", headers=_AUTH)).json()["agents"][0]
        assert (entry["muted"], entry["mute_changed_at"]) == (True, iso_z(first.changed_at))
        with contextlib.closing(ProfileStore(str(tmp_path / "crew_profiles.db"))) as fresh:
            persisted = fresh.get(AGENT)
            assert persisted is not None
            assert (persisted.perception.hearing_muted, persisted.perception.hearing_mute_changed_at) == (True, first.changed_at)
