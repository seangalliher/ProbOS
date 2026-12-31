"""AD-1442 (#2336): the Captain's must-know list is a declared setting, and code says which threads are on it.

The rules are asked about plain items, and about threads that the ship's own posters write into a real
``WardRoomService`` over SQLite in ``tmp_path``. The trace is run on a real audit store, and once through two whole
starts of a ship with the mock model. Does not prove: that a post under the Captain's name is the Captain's (#2322), or
anything about what later work does with the list.
"""

from __future__ import annotations

import ast
import importlib
import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

import probos
import tests.test_new_crew_auto_welcome as welcome
from probos.agent_onboarding import AgentOnboardingService
from probos.bridge_alerts import AlertSeverity, BridgeAlert
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.ready_room.sessions import ReadyRoomSessionManager
from probos.config import NatsConfig, SystemConfig, load_config
from probos.config_models import crew
from probos.experience.commands.commands_procedure import _announce_approval, _announce_rejection
from probos.runtime import ProbOSRuntime
from probos.runtime_config_service import RuntimeConfigService
from probos.security.audit import AuditLog, AuditLogPersistence
from probos.security.file_access import protected_write_refusal
from probos.startup import finalize
from probos.storage.sqlite_factory import SQLiteConnectionFactory
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter
from tests.test_ad741_config_api import _build_runtime, _client

_SRC = Path(probos.__file__).parent
DECLARED = ("alert", "all_hands", "captain_announcement", "arrival", "departure", "major_decision")
FORGE = "forge-1"

ALL_HANDS = {"channel_name": "All Hands", "channel_type": "ship"}
ALERT = {
    "author_id": "captain", "author_callsign": "Ship's Computer", "title": "[ALERT] Pool down", "thread_mode": "inform",
}
ORDER = {"author_id": "captain", "author_callsign": "Captain", "title": "Drill at noon"}
JOINED = {
    "author_id": "system", "author_callsign": "Ship's Computer", "title": "Welcome Aboard \u2014 Kira",
    "thread_mode": "announce",
}

DEFAULT_ENTRY = {"kinds": list(DECLARED), "source": "default"}
ALERTS_ENTRY = {"kinds": ["alert", "arrival"], "source": "file"}
ALERTS_FILE = "ward_room:\n  must_know_kinds: [alert, arrival]\n"


def _must_know() -> Any:
    """The classifier's module, looked up when a test runs, so that on the base each case fails by itself."""
    return importlib.import_module("probos.ward_room.must_know")


def _item(**changes: str) -> Any:
    """A crew member's thread in a department, with ``changes``."""
    fields = {
        "author_id": FORGE, "author_callsign": "Forge", "title": "Coolant loop", "thread_mode": "discuss",
        "channel_name": "Engineering", "channel_type": "department",
    }
    return _must_know().MustKnowItem(**{**fields, **changes})


def _grid() -> list[Any]:
    """Every mix of the values that the posters write, and of some that they do not."""
    channels = (
        ("All Hands", "ship"), ("Recreation", "ship"), ("Engineering", "department"), ("dm-captain-forge-1", "dm"),
    )
    titles = (
        "[ALERT] Pool down", "[ADVISORY] Trust drop", "Welcome Aboard \u2014 Kira", "New Crew Aboard",
        "[DECISION] We sail at noon", "Kira has left the ship", "Farewell, Kira", "",
    )
    return [
        _item(
            author_id=author, author_callsign=callsign, title=title, thread_mode=mode, channel_name=name,
            channel_type=kind,
        )
        for author, callsign, title, mode, (name, kind) in product(
            ("captain", "system", FORGE, ""), ("Captain", "captain", "Ship's Computer", ""), titles,
            ("inform", "discuss", "action", "announce", "multi_agent", "memory_query"), channels,
        )
    ]


def _loaded(tmp_path: Path, text: str) -> SystemConfig:
    """What the ship loads from a config file with this text."""
    path = tmp_path / "system.yaml"
    path.write_text(text, encoding="utf-8")
    return load_config(path)


@asynccontextmanager
async def _ward_room(tmp_path: Path) -> AsyncIterator[WardRoomService]:
    ward_room = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=lambda *args, **kwargs: None)
    await ward_room.start()
    try:
        yield ward_room
    finally:
        await ward_room.stop()


async def _stored_kinds(ward_room: WardRoomService) -> dict[str, frozenset[str]]:
    """The kinds of every stored thread, by its title, read from its own columns and its channel's."""
    must_know = _must_know()
    found: dict[str, frozenset[str]] = {}
    for channel in await ward_room.list_channels():
        for thread in await ward_room.list_threads(channel.id):
            found[thread.title] = must_know.must_know_kinds_of(must_know.MustKnowItem(
                author_id=thread.author_id, author_callsign=thread.author_callsign, title=thread.title,
                thread_mode=thread.thread_mode, channel_name=channel.name, channel_type=channel.channel_type,
            ))
    return found


async def _noted(data_dir: Path) -> list[dict[str, Any]]:
    """The must-know entries in the audit store of ``data_dir``, oldest first."""
    store = AuditLogPersistence(
        db_path=str(data_dir / "audit_log.db"), connection_factory=SQLiteConnectionFactory(),
    )
    await store.start()
    try:
        return [json.loads(entry.detail) for entry in await store.load_entries() if entry.category == "must_know_list"]
    finally:
        await store.stop()


async def _start(tmp_path: Path, text: str) -> list[dict[str, Any]]:
    """Load the file, run one life of the audit log around the trace, and return the entries on disk after it."""
    config = _loaded(tmp_path, text)
    store = AuditLogPersistence(
        db_path=str(tmp_path / "audit_log.db"), connection_factory=SQLiteConnectionFactory(),
    )
    await store.start()
    try:
        log = AuditLog()
        earlier = await store.load_entries()
        if earlier:
            log.entries.extend(earlier)
            log.mark_persisted_through(earlier[-1].sequence)
        log.attach_persistence(store)
        finalize._record_must_know_list(runtime=SimpleNamespace(audit_log=log), config=config)
        log.append(category="another_record", detail="{}")
        assert await log.drain() == 0, "premise: every entry reached the store"
    finally:
        await store.stop()
    return await _noted(tmp_path)


# ---------------------------------------------------------------------------
# The setting
# ---------------------------------------------------------------------------


def test_the_default_is_the_declared_vocabulary() -> None:
    assert crew.MUST_KNOW_KINDS == DECLARED
    ward_room = SystemConfig().ward_room
    assert ward_room.must_know_kinds == DECLARED
    assert "must_know_kinds" not in ward_room.model_fields_set


@pytest.mark.parametrize(
    "value", ["[alert, weather]", "[alert, alert]", "alert", ""], ids=["unknown", "repeated", "bare-string", "no-value"],
)
def test_a_list_the_vocabulary_does_not_allow_stops_the_load(tmp_path: Path, value: str) -> None:
    with pytest.raises(ValidationError, match="must_know_kinds"):
        _loaded(tmp_path, f"ward_room:\n  must_know_kinds: {value}\n")


@pytest.mark.parametrize(
    ("value", "expected"), [("[arrival, alert]", ("arrival", "alert")), ("[]", ())], ids=["two", "empty"],
)
def test_the_file_sets_the_list_and_it_may_be_empty(tmp_path: Path, value: str, expected: tuple[str, ...]) -> None:
    ward_room = _loaded(tmp_path, f"ward_room:\n  must_know_kinds: {value}\n").ward_room
    assert ward_room.must_know_kinds == expected
    assert "must_know_kinds" in ward_room.model_fields_set


# ---------------------------------------------------------------------------
# The rules
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("changes", "kinds"), [
    pytest.param(ALERT, {"alert"}, id="alert"),
    pytest.param({**ALERT, "title": "[ADVISORY] Trust drop"}, {"alert"}, id="advisory"),
    pytest.param({**ALERT, "title": "[INFO] Pool grew"}, set(), id="info"),
    pytest.param({**ALERT, "title": "Re: [ALERT] Pool down"}, set(), id="alert-tag-later"),
    pytest.param({**ALERT, "author_id": "system"}, set(), id="alert-by-another-author"),
    pytest.param({**ALERT, "author_callsign": "Captain"}, set(), id="alert-tag-by-the-captain"),
    pytest.param({**ALERT, **ALL_HANDS}, {"alert", "all_hands"}, id="alert-in-all-hands"),
    pytest.param({**ORDER, **ALL_HANDS}, {"captain_announcement", "all_hands"}, id="captain-in-all-hands"),
    pytest.param({**ORDER, "thread_mode": "announce"}, {"captain_announcement"}, id="captain-announces-in-a-department"),
    pytest.param(ORDER, set(), id="captain-in-a-department"),
    pytest.param(
        {**ORDER, "thread_mode": "announce", "channel_name": "dm-captain-forge-1", "channel_type": "dm"}, set(),
        id="captain-announces-in-a-dm",
    ),
    pytest.param({**ORDER, **ALL_HANDS, "author_callsign": "captain"}, {"all_hands"}, id="code-as-the-captain"),
    pytest.param({**ORDER, **ALL_HANDS, "author_id": FORGE}, {"all_hands"}, id="crew-called-captain"),
    pytest.param(
        {
            **ORDER, "title": "[Challenge] Captain challenges Forge to chess!", "channel_name": "Recreation",
            "channel_type": "ship",
        },
        set(), id="challenge",
    ),
    pytest.param({"channel_name": "Improvement Proposals", "channel_type": "ship"}, set(), id="improvement-proposals"),
    pytest.param({"channel_name": "Creative", "channel_type": "ship"}, set(), id="creative"),
    pytest.param({**JOINED, **ALL_HANDS}, {"arrival", "all_hands"}, id="joined"),
    pytest.param(
        {**JOINED, **ALL_HANDS, "title": "New Crew Aboard", "thread_mode": "discuss"}, {"arrival", "all_hands"},
        id="joined-at-a-start",
    ),
    pytest.param({**JOINED, **ALL_HANDS, "author_id": FORGE}, {"all_hands"}, id="joined-by-a-crew-author"),
    pytest.param({**JOINED, **ALL_HANDS, "title": "New Crew Aboard soon"}, {"all_hands"}, id="longer-title"),
    pytest.param({**JOINED, **ALL_HANDS, "title": "Welcome Aboard"}, {"all_hands"}, id="welcome-without-a-name"),
    pytest.param({**JOINED, **ALL_HANDS, "title": "Fresh Start \u2014 New Crew"}, {"all_hands"}, id="fresh-start"),
    pytest.param(ALL_HANDS, {"all_hands"}, id="crew-in-all-hands"),
    pytest.param({}, set(), id="crew-in-a-department"),
])
def test_each_rule_reads_what_its_poster_writes(changes: dict[str, str], kinds: set[str]) -> None:
    assert _must_know().must_know_kinds_of(_item(**changes)) == kinds


def test_departure_and_major_decision_are_declared_and_never_returned() -> None:
    """No record says that a thread is one. A source for either changes this test, and the Captain names it first."""
    must_know = _must_know()
    returned = frozenset().union(*(must_know.must_know_kinds_of(item) for item in _grid()))
    assert returned == {"alert", "all_hands", "captain_announcement", "arrival"}
    assert set(crew.MUST_KNOW_KINDS) - returned == {"departure", "major_decision"}


def test_an_item_on_the_list_is_whole_ship_and_one_off_it_is_not() -> None:
    must_know = _must_know()
    both = _item(**ALERT, **ALL_HANDS)
    lists = ((), ("arrival",), ("alert",), ("all_hands",), DECLARED)
    assert [must_know.is_whole_ship(both, listed) for listed in lists] == [False, False, True, True, True]
    for item in _grid():
        kinds = must_know.must_know_kinds_of(item)
        assert must_know.is_whole_ship(item, DECLARED) is bool(kinds)
        for kind in DECLARED:  # leaving a kind out changes only the items that are nothing else
            rest = tuple(other for other in DECLARED if other != kind)
            assert must_know.is_whole_ship(item, rest) is bool(kinds - {kind})


def test_the_classifier_imports_no_service_and_no_model() -> None:
    tree = ast.parse((_SRC / "ward_room" / "must_know.py").read_text(encoding="utf-8"))
    assert not any(isinstance(node, ast.Import) for node in ast.walk(tree))
    assert {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)} == {
        "__future__", "collections.abc", "dataclasses", "probos.config_models.crew",
    }


# ---------------------------------------------------------------------------
# The rules, on what the posters store
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("severity", "department", "room", "kinds"), [
    pytest.param("alert", "engineering", "All Hands", {"alert", "all_hands"}, id="alert"),
    pytest.param("advisory", "engineering", "All Hands", {"alert", "all_hands"}, id="advisory"),
    pytest.param("info", "engineering", "Engineering", set(), id="info"),
    pytest.param("info", None, "All Hands", {"all_hands"}, id="info-without-department"),
])
async def test_a_bridge_alert_is_classed_as_the_router_stores_it(
    tmp_path: Path, severity: str, department: str | None, room: str, kinds: set[str],
) -> None:
    alert = BridgeAlert(
        id="a1", severity=AlertSeverity(severity), source="vitals", alert_type="pool_health", title="Pool down",
        detail="One pool is down.", department=department, dedup_key="pool-down",
    )
    async with _ward_room(tmp_path) as ward_room:
        router = SimpleNamespace(_ward_room=ward_room, _notify_fn=None, _event_log=SimpleNamespace(log=AsyncMock()))
        posted = await WardRoomRouter.post_bridge_alert(router, alert)
        channel = await ward_room.get_channel_by_name(room)
        threads = await ward_room.list_threads(channel.id)
        assert [thread.id for thread in threads] == [posted], f"premise: the router posted the alert in {room}"
        stored = await _stored_kinds(ward_room)
    assert stored == {f"[{severity.upper()}] Pool down": kinds}


async def test_a_notice_that_code_writes_as_the_captain_is_no_announcement(tmp_path: Path) -> None:
    procedure = SimpleNamespace(name="Purge the loop", origin_agent_ids=[FORGE])
    async with _ward_room(tmp_path) as ward_room:
        store = SimpleNamespace(get=AsyncMock(return_value=procedure))
        runtime = SimpleNamespace(ward_room=ward_room, procedure_store=store)
        await _announce_approval(runtime, procedure, "directive-1")
        await _announce_rejection(runtime, "proc-0001", "Purge the loop", "No trial run")
        all_hands = await ward_room.get_channel_by_name("All Hands")
        sessions = ReadyRoomSessionManager(runtime=runtime, wardroom_channel_id=all_hands.id)
        await sessions.start_session(topic="Coolant loop", participants=["Forge"])
        stored = await _stored_kinds(ward_room)
    assert stored == {
        "[Promotion Approved] Purge the loop": {"all_hands"}, "Promotion Rejected: Purge the loop": frozenset(),
        "Ready Room: Coolant loop": {"all_hands"},
    }


async def test_a_new_crew_member_is_an_arrival_as_onboarding_announces_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("probos.agent_onboarding.is_crew_agent", lambda *args, **kwargs: True)
    identity, callsigns = MagicMock(), MagicMock()
    identity.get_by_slot.return_value = None  # no birth certificate: a new individual
    callsigns.get_callsign.return_value = "Rahda"
    async with _ward_room(tmp_path) as ward_room:
        service = AgentOnboardingService(
            config=welcome._make_config(), identity_registry=identity, callsign_registry=callsigns,
            capability_registry=MagicMock(), gossip=MagicMock(), intent_bus=MagicMock(), trust_network=MagicMock(),
            event_log=AsyncMock(), ontology=None, event_emitter=MagicMock(), llm_client=None, registry=MagicMock(),
            ward_room=ward_room, acm=None,
        )
        service.run_naming_ceremony = AsyncMock(return_value="Kira")
        await service.wire_agent(welcome._make_fake_agent())
        stored = await _stored_kinds(ward_room)
    assert stored == {"Welcome Aboard \u2014 Kira": {"arrival", "all_hands"}}


async def test_the_captains_threads_are_classed_from_their_stored_columns(tmp_path: Path) -> None:
    async with _ward_room(tmp_path) as ward_room:
        engineering = await ward_room.get_channel_by_department("engineering")
        all_hands = await ward_room.get_channel_by_name("All Hands")
        recreation = await ward_room.get_channel_by_name("Recreation")
        direct = await ward_room.get_or_create_dm_channel("captain", FORGE, "Captain", "Forge")
        for channel, title, mode in (
            (all_hands, "Drill at noon", "discuss"), (engineering, "New watch bill", "announce"),
            (recreation, "Chess tonight", "discuss"), (direct, "A word with you", "announce"),
        ):
            await ward_room.create_thread(
                channel.id, "captain", title, f"About: {title}.", author_callsign="Captain", thread_mode=mode,
            )
        stored = await _stored_kinds(ward_room)
    assert stored == {
        "Drill at noon": {"captain_announcement", "all_hands"}, "New watch bill": {"captain_announcement"},
        "Chess tonight": frozenset(), "A word with you": frozenset(),
    }


# ---------------------------------------------------------------------------
# Who can change the list
# ---------------------------------------------------------------------------


def _post_patch(runtime: Any, patch: dict[str, Any]) -> Any:
    # The app makes its model directories under the runtime's data directory, and a bare mock would put them in the repo.
    runtime._data_dir = Path(runtime.config_path).parent / "data"
    client = _client(runtime)
    csrf = client.get("/api/config").json()["csrf_token"]
    return client.post("/api/config", json={"patch": patch}, headers={"X-Probos-CSRF": csrf})


@pytest.mark.parametrize("section", [
    {"must_know_kinds": ["alert"]}, {"must_know_kinds": list(DECLARED)}, {"must_know_kinds": None},
    {"must_know_kinds": []}, {"must_know_kinds": ["alert"], "max_thread_posts": 60},
], ids=["shorter", "same-list", "null", "empty", "with-another-field"])
def test_the_settings_route_refuses_the_list_and_leaves_the_file(tmp_path: Path, section: dict[str, Any]) -> None:
    runtime = _build_runtime(tmp_path)
    before = Path(runtime.config_path).read_bytes()
    answer = _post_patch(runtime, {"ward_room": section})
    assert (answer.status_code, answer.json()) == (
        400, {"error": "file_only_field", "blocked": ["ward_room.must_know_kinds"]},
    )
    assert Path(runtime.config_path).read_bytes() == before
    assert runtime.config == SystemConfig()


def test_a_patch_of_both_file_only_fields_names_both(tmp_path: Path) -> None:
    answer = _post_patch(_build_runtime(tmp_path), {
        "ward_room": {"must_know_kinds": ["alert"]}, "model_routing": {"crew_model_profiles": {}},
    })
    assert (answer.status_code, answer.json()["blocked"]) == (
        400, ["model_routing.crew_model_profiles", "ward_room.must_know_kinds"],
    )


def test_a_null_ward_room_section_is_refused_and_leaves_the_file(tmp_path: Path) -> None:
    runtime = _build_runtime(tmp_path)
    before = Path(runtime.config_path).read_bytes()
    assert _post_patch(runtime, {"ward_room": None}).status_code == 422
    assert Path(runtime.config_path).read_bytes() == before


def test_an_agents_file_tools_and_the_config_command_cannot_set_the_list(tmp_path: Path) -> None:
    config_file = tmp_path / "system.yaml"
    config_file.write_text("{}\n", encoding="utf-8")
    refusal = protected_write_refusal(str(config_file), runtime=SimpleNamespace(config_path=str(config_file)))
    assert refusal is not None and "BF-911" in refusal
    command = RuntimeConfigService(store_path=tmp_path / "overrides.json")
    assert command.set("ward_room.must_know_kinds", "alert") == (False, "unknown field: ward_room.must_know_kinds")


def test_only_these_files_name_the_setting() -> None:
    """A new name here is a new reader or writer: say in the change why it does not let an agent change the list."""
    named = {
        path.relative_to(_SRC).as_posix() for path in _SRC.rglob("*.py")
        if re.search(r"\bmust_know_kinds\b", path.read_text(encoding="utf-8"))
    }
    assert named == {"config_models/crew.py", "routers/config.py", "startup/finalize.py", "ward_room/must_know.py"}


# ---------------------------------------------------------------------------
# The trace
# ---------------------------------------------------------------------------


async def test_an_unchanged_list_is_noted_once_and_a_changed_one_once_more(tmp_path: Path) -> None:
    assert await _start(tmp_path, "{}\n") == [DEFAULT_ENTRY]
    assert await _start(tmp_path, "{}\n") == [DEFAULT_ENTRY]
    assert await _start(tmp_path, ALERTS_FILE) == [DEFAULT_ENTRY, ALERTS_ENTRY]
    turned = "ward_room:\n  must_know_kinds: [arrival, alert]\n"  # the same kinds in another order
    assert await _start(tmp_path, turned) == [DEFAULT_ENTRY, ALERTS_ENTRY]
    assert await _start(tmp_path, "{}\n") == [DEFAULT_ENTRY, ALERTS_ENTRY, DEFAULT_ENTRY]


async def test_writing_the_recommended_list_into_the_file_is_noted(tmp_path: Path) -> None:
    await _start(tmp_path, "{}\n")
    written = f"ward_room:\n  must_know_kinds: [{', '.join(DECLARED)}]\n"
    assert await _start(tmp_path, written) == [DEFAULT_ENTRY, {**DEFAULT_ENTRY, "source": "file"}]


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [(r.levelname, r.getMessage()) for r in caplog.records if "AD-1442" in r.getMessage()]


def test_without_an_audit_log_the_start_goes_on_and_says_so(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        finalize._record_must_know_list(runtime=SimpleNamespace(audit_log=None), config=SystemConfig())
    [(level, text)] = _said(caplog)
    assert level == "WARNING" and "the audit log is off" in text


def test_a_failing_audit_log_does_not_stop_the_start(caplog: pytest.LogCaptureFixture) -> None:
    broken = MagicMock(entries=[])
    broken.append.side_effect = RuntimeError("disk gone")
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        finalize._record_must_know_list(runtime=SimpleNamespace(audit_log=broken), config=SystemConfig())
    [(level, text)] = _said(caplog)
    assert level == "WARNING" and "could not be noted" in text


def test_without_a_store_the_entry_is_in_memory_and_the_start_says_so(caplog: pytest.LogCaptureFixture) -> None:
    log = AuditLog()
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        finalize._record_must_know_list(runtime=SimpleNamespace(audit_log=log), config=SystemConfig())
    assert [json.loads(entry.detail) for entry in log.entries] == [DEFAULT_ENTRY]
    said = _said(caplog)
    assert [level for level, _ in said] == ["WARNING", "INFO"] and "in memory only" in said[0][1]


async def test_a_started_ship_notes_its_list_and_a_change_at_the_next_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole path twice over one data directory: the file, the start, the audit store, the stop."""
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    data_dir = tmp_path / "data"
    noted: list[list[dict[str, Any]]] = []
    for text in ("{}\n", ALERTS_FILE):
        config = _loaded(tmp_path, text)
        config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
        config.onboarding.naming_ceremony = False
        config.proactive_cognitive.enabled = False
        config.qa.enabled = False
        assert config.nats.enabled is False, "premise: this start contacts no broker"
        runtime = ProbOSRuntime(config=config, data_dir=data_dir, llm_client=MockLLMClient())
        try:
            await runtime.start()
        finally:
            await runtime.stop()
        noted.append(await _noted(data_dir))
    assert noted == [[DEFAULT_ENTRY], [DEFAULT_ENTRY, ALERTS_ENTRY]]
