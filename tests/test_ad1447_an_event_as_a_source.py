"""AD-1447 (#2320): a Ward Room reply can name an event of the EventLog as its source.

A real ``WardRoomService`` and a real ``EventLog`` in ``tmp_path``, a real tool registry, and the wiring that startup
uses. Who an agent is comes from one stand-in for the agent registry, the ontology and the trust network. One test starts
a ship. No model runs. Does not prove: how often a crew member names an event, or whether the event supports the claim.
"""

from __future__ import annotations

import importlib
import logging
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.llm_client import MockLLMClient
from probos.config import NatsConfig, SystemConfig
from probos.crew_profile import Rank
from probos.runtime import ProbOSRuntime
from probos.startup import communication
from probos.substrate.event_log import EventLog
from probos.tools.event_log_access import (
    EVENT_LOG_DEPARTMENTS,
    EVENT_LOG_RANK_PERMISSIONS,
    EventLogCaller,
    event_log_refusal,
)
from probos.tools.event_log_query_tool import GovernedEventLogRead
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from tests.test_ad1337_render_seam import _real_masker
from tests.test_ad1337_secret_masking import _no_builtin_env  # noqa: F401 -- autouse: no real value is known
from tests.test_ad1443_reply_source_and_edit_history import (
    CHAPEL,
    CLAIM,
    FORGE,
    LAFORGE,
    NONE_GIVEN,
    RECORD,
    UNSEEN,
    VALUE,
    _crew_says,
    _look,
    _reply,
    _rows,
    _run,
    _ship,
    _thread,
)

TOOL = "event_log_query"
SHOWN = f"Source text: {CLAIM}"
RANKS = {"ensign": 0.4, "lieutenant": 0.6, "commander": 0.75, "senior_officer": 0.9}
DEPARTMENTS = ("engineering", "science", "security", "medical", "operations", "bridge")


def _origins() -> Any:
    return importlib.import_module("probos.ward_room.origins")


class _Crew:
    """Who is aboard, as the agent registry, the ontology and the trust network would say it."""

    def __init__(self) -> None:
        self._known: dict[str, tuple[str, float]] = {}

    def add(self, agent_id: str, department: str, score: float) -> None:
        self._known[agent_id] = (department, score)

    def get(self, agent_id: str) -> Any:
        if agent_id not in self._known:
            return None
        return SimpleNamespace(id=agent_id, agent_type=f"type of {agent_id}", callsign="")

    def all(self) -> list[Any]:
        return []

    def get_agent_department(self, agent_type: str) -> str | None:
        for agent_id, (department, _) in self._known.items():
            if agent_type == f"type of {agent_id}":
                return department
        return None

    def get_score(self, agent_id: str) -> float:
        return self._known[agent_id][1]


def _crew() -> _Crew:
    """Two engineers who may read the EventLog, and a medical officer who may not."""
    crew = _Crew()
    crew.add(FORGE, "engineering", 0.6)
    crew.add(LAFORGE, "engineering", 0.6)
    crew.add(CHAPEL, "medical", 0.9)
    return crew


@asynccontextmanager
async def _log(tmp_path: Path, name: str = "events.db") -> AsyncIterator[EventLog]:
    log = EventLog(tmp_path / name)
    await log.start()
    try:
        yield log
    finally:
        await log.stop()


async def _happened(log: EventLog, **changes: Any) -> int:
    """An event in the log, and its id."""
    event = {"category": "system", "event": "relay_tripped", "agent_id": FORGE, "detail": CLAIM, **changes}
    event_id = await log.log(**event)
    assert event_id is not None, "premise: the event is stored"
    return event_id


def _wire(
    ward_room: Any, log: EventLog, crew: _Crew, *, permissions: ToolPermissionStore | None = None, tool: bool = True,
) -> ToolRegistry:
    """The tool and the reader of sources, registered and attached by startup's own functions. No Ship's Records."""
    tools = ToolRegistry()
    if permissions is not None:
        tools.set_permission_store(permissions)
    communication._register_event_log_query_tool(
        tool_registry=tools, enabled=tool, event_log_reader=log, event_log_audit_sink=log,
    )
    communication._attach_reply_sources(
        ward_room=ward_room, tool_registry=tools, event_log_reader=log, event_log_audit_sink=log, records_store=None,
        registry=crew, ontology=crew, trust_network=crew,
    )
    return tools


def _attach(ward_room: Any, log: EventLog, caller_of: Callable[[str], Any]) -> None:
    """The reader of sources with a given answer to who is asking."""
    origins = _origins()
    ward_room.attach_record_origins(
        origins.RecordOrigins(
            records=None, reader_of=lambda _id: ("", ""),
            events=origins.EventOrigins(
                read=GovernedEventLogRead(reader=log, audit_sink=log).read_event, caller_of=caller_of,
            ),
        ),
    )


async def _audits(log: EventLog) -> list[dict[str, Any]]:
    """What the log recorded about governed reads of itself."""
    return [row["data"] for row in await log.query_structured(category="audit", event=TOOL, limit=500)]


def _window() -> dict[str, object]:
    """A request of the tool for the events of ``_happened``, an hour either way."""
    now = datetime.now(timezone.utc)
    start, end = ((now + timedelta(hours=hours)).isoformat().replace("+00:00", "Z") for hours in (-1, 1))
    return {"start_time": start, "end_time": end, "category": "system", "event": "relay_tripped"}


# -- A reply names an event ------------------------------------------------------------------------------------------------


async def test_a_reply_names_an_event_and_the_next_reader_sees_it(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log, data={"load": 93})
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
        assert citing.origin_ref == f"event:{event_id}"
        lines = (await _look(ward_room, LAFORGE, citing.id)).split("\n")
        [place] = [line for line in lines if line.startswith("Source: ")]
        assert place.startswith(f"Source: event {event_id} (system/relay_tripped), agent {FORGE}, at ")
        assert re.search(r", at \d{4}-\d\d-\d\d \d\d:\d\d UTC\. The event log has the whole row\.$", place)
        assert f'{SHOWN} {{"load": 93}}' in lines
        assert lines[-1] == "It tripped.", "the reply's own text stays last"


async def test_a_crew_reply_names_an_event_and_another_reader_sees_it(tmp_path: Path) -> None:
    """The whole path: the crew member's text, the stored reply, the next reader's lookup."""
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        await _crew_says(
            ward_room, LAFORGE, f"[REPLY {medical.id}]\nIt tripped, so keep clear.\n[SOURCE event:{event_id}]\n[/REPLY]",
        )
        [(reply_id, body, origin_ref)] = await _rows(
            ward_room, "SELECT id, body, origin_ref FROM posts WHERE thread_id = ?", medical.id,
        )
        assert (body, origin_ref) == ("It tripped, so keep clear.", f"event:{event_id}")
        assert SHOWN in (await _look(ward_room, FORGE, reply_id)).split("\n")


# -- Who may name one, and who may see one ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("department", "rank", "held", "word"),
    [
        pytest.param("medical", "commander", ToolPermission.READ, "department", id="department"),
        pytest.param("engineering", "captain", ToolPermission.READ, "rank", id="rank"),
        pytest.param("engineering", "ensign", ToolPermission.NONE, "permission", id="permission"),
    ],
)
async def test_a_reader_whom_the_rule_refuses_sees_none_and_names_none(
    tmp_path: Path, department: str, rank: str, held: ToolPermission, word: str,
) -> None:
    refusal = event_log_refusal(department, rank, held)
    assert refusal is not None and refusal.startswith(f"{word}: "), "premise: this is the rule that refuses"
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
        caller = EventLogCaller(actor_id=LAFORGE, department=department, rank=rank, held=held)
        _attach(ward_room, log, lambda _id: caller)
        text = await _look(ward_room, LAFORGE, citing.id)
        assert UNSEEN in text.split("\n")
        for told in (CLAIM, "relay_tripped", f"event {event_id}", f"event:{event_id}"):
            assert told not in text, told
        with pytest.raises(ValueError) as refused:
            await _reply(ward_room, thread.id, "So I hear.", LAFORGE, origin_ref=f"event:{event_id}")
        assert str(refused.value) == _origins().ORIGIN_REFUSED
        audits = await _audits(log)
        assert sorted(audit["outcome"] for audit in audits) == ["denied", "denied", "success"]
        assert all(audit["parameter_names"] == ["event_id"] for audit in audits)


async def test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it(tmp_path: Path) -> None:
    """Each department with each rank and each word of the Captain, through the real registry and the real tool."""
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        permissions = ToolPermissionStore()
        await permissions.start()
        try:
            crew = _crew()
            tools = _wire(ward_room, log, crew, permissions=permissions)
            event_id = await _happened(log)
            thread = await _thread(ward_room, body="Status?")
            citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
            given = 0
            for department, rank, captain in product(DEPARTMENTS, RANKS, ("says nothing", "grants", "turns off")):
                reader = f"{department}/{rank}/{captain}"
                crew.add(reader, department, RANKS[rank])
                await ward_room.subscribe(reader, thread.channel_id)
                if captain == "grants":
                    await permissions.issue_grant(reader, TOOL, ToolPermission.READ)
                elif captain == "turns off":
                    await permissions.issue_grant(reader, TOOL, ToolPermission.NONE, is_restriction=True)
                try:
                    answer = await tools.check_and_invoke(
                        reader, TOOL, _window(), agent_department=department, agent_rank=rank,
                    )
                    assert answer.error is None, reader
                    own = [row["id"] for row in answer.output["rows"]] == [event_id]
                except ToolPermissionDenied:
                    own = False
                lines = (await _look(ward_room, reader, citing.id)).split("\n")
                assert (SHOWN in lines, UNSEEN in lines) == (own, not own), reader
                given += own
            assert given == 21, "premise: three departments, each with four ranks by grant and three by default"
        finally:
            await permissions.stop()


async def test_one_event_is_refused_and_answered_as_a_window_is(tmp_path: Path) -> None:
    """The rule's own inputs, the ones that no registered agent has included: one answer for both reads."""
    async with _log(tmp_path) as log:
        event_id = await _happened(log, data={"load": 93, "path": ["a", {"b": 1}]})
        sink = SimpleNamespace(audit_governed_query=AsyncMock(return_value=True))
        governed = GovernedEventLogRead(reader=log, audit_sink=sink)
        answered = 0
        for department, rank, held in product(
            (*EVENT_LOG_DEPARTMENTS, "medical", ""),
            (*EVENT_LOG_RANK_PERMISSIONS, "captain", ""),
            (*ToolPermission, None),
        ):
            caller = EventLogCaller(actor_id=FORGE, department=department, rank=rank, held=held)
            window = await governed.read(_window(), caller=caller)
            one = await governed.read_event(event_id, caller=caller)
            assert (one.status, one.code, one.reason) == (window.status, window.code, window.reason), caller
            if window.output is not None:
                assert one.output == {"event": window.output["rows"][0]}
                answered += 1
            else:
                assert one.output is None
        assert answered == 36, "premise: three departments, four ranks, and read, write or full"


async def test_a_name_that_is_no_agent_reads_no_event(tmp_path: Path) -> None:
    """An author id is a claim: the word captain reads no event by it."""
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        for name in ("captain", "nobody-1"):
            assert await ward_room.readable_origin(name, f"event:{event_id}") is None, name
        assert await _audits(log) == []
        assert await ward_room.readable_origin(FORGE, f"event:{event_id}") == f"event:{event_id}"


@pytest.mark.parametrize("case", ["hidden", "missing"])
async def test_an_author_gets_one_text_for_a_hidden_and_a_missing_event(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        author, asked = (CHAPEL, event_id) if case == "hidden" else (FORGE, event_id + 1000)
        thread = await _thread(ward_room)
        with pytest.raises(ValueError) as refused:
            await _reply(ward_room, thread.id, "So I hear.", author, origin_ref=f"event:{asked}")
        assert str(refused.value) == _origins().ORIGIN_REFUSED
        assert await _rows(ward_room, "SELECT id FROM posts") == [], "nothing is stored"


@pytest.mark.parametrize(
    "origin_ref",
    [
        pytest.param("event:", id="empty"),
        pytest.param("event:relay", id="a-word"),
        pytest.param("event:0", id="zero"),
        pytest.param("event:007", id="leading-zero"),
        pytest.param("event:12 13", id="two-numbers"),
        pytest.param("event:" + "9" * 19, id="nineteen-digits"),
    ],
)
async def test_a_reference_that_is_no_event_id_is_refused_before_any_read(tmp_path: Path, origin_ref: str) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        thread = await _thread(ward_room)
        with pytest.raises(ValueError) as refused:
            await _reply(ward_room, thread.id, "So I hear.", origin_ref=origin_ref)
        assert str(refused.value) == _origins().ORIGIN_REFUSED
        assert await _audits(log) == [], "no audit row is written"


async def test_without_the_tool_no_event_is_named_and_none_is_read(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew(), tool=False)
        event_id = await _happened(log)
        assert await ward_room.readable_origin(FORGE, f"event:{event_id}") is None
        assert await _audits(log) == []


# -- An event that is gone ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["pruned", "wiped", "log-not-open"])
async def test_a_gone_event_reads_as_a_hidden_one(tmp_path: Path, how: str) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
        assert SHOWN in (await _look(ward_room, FORGE, citing.id)).split("\n"), "premise: it is there"
        hidden = await _look(ward_room, CHAPEL, citing.id)
        assert UNSEEN in hidden.split("\n"), "premise: a medical officer may not read it"
        if how == "pruned":
            await _happened(log, event="later")
            assert await log.prune(retention_days=0, max_rows=1) > 0, "premise: the prune took it"
        elif how == "wiped":
            await log.wipe()
        else:
            await log.stop()
        assert await _look(ward_room, FORGE, citing.id) == hidden
        if how != "log-not-open":
            assert await _happened(log) > event_id, "within one file no id is used twice"


async def test_an_event_of_a_later_log_is_not_the_source(tmp_path: Path) -> None:
    """A soft reset deletes the EventLog's file and keeps the Ward Room; the new log counts from 1."""
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room, body="Status?")
        async with _log(tmp_path) as log:
            _wire(ward_room, log, _crew())
            event_id = await _happened(log)
            citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
            assert SHOWN in (await _look(ward_room, LAFORGE, citing.id)).split("\n")
        # A minute passes before the reset, so that no clock tick decides this test.
        await _run(ward_room, "UPDATE posts SET created_at = created_at - 60 WHERE id = ?", citing.id)
        async with _log(tmp_path, "after_the_reset.db") as log:
            _wire(ward_room, log, _crew())
            assert await _happened(log, detail="Another matter.") == event_id, "premise: the same id again"
            text = await _look(ward_room, LAFORGE, citing.id)
            assert UNSEEN in text.split("\n") and "Another matter." not in text
            later = await _reply(ward_room, thread.id, "That one.", origin_ref=f"event:{event_id}")
            [event] = (await log.query_governed_event(event_id)).rows
            same_moment = event.timestamp.timestamp() - 0.0005
            await _run(ward_room, "UPDATE posts SET created_at = ? WHERE id = ?", same_moment, later.id)
            assert "Source text: Another matter." in (await _look(ward_room, LAFORGE, later.id)).split("\n")


@pytest.mark.parametrize(
    "stored", [pytest.param("event:12", id="nothing-attached"), pytest.param("event:relay four", id="malformed")],
)
async def test_a_stored_event_reference_never_breaks_a_lookup(tmp_path: Path, stored: str) -> None:
    """On a vessel that reads no events the reference reads as unseen. This held before the change too."""
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, "It tripped.")
        await _run(ward_room, "UPDATE posts SET origin_ref = ? WHERE id = ?", stored, reply.id)
        assert UNSEEN in (await _look(ward_room, FORGE, reply.id)).split("\n")


# -- What is recorded, and what is not ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["no-audit", "who-asks-fails"])
async def test_a_read_that_goes_wrong_shows_none_and_logs_no_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, how: str,
) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
        if how == "no-audit":
            monkeypatch.setattr(log, "audit_governed_query", AsyncMock(return_value=False))
        else:
            def fails(_id: str) -> Any:
                raise RuntimeError(CLAIM)

            _attach(ward_room, log, fails)
        with caplog.at_level(logging.DEBUG, logger="probos"):
            text = await _look(ward_room, FORGE, citing.id)
        assert UNSEEN in text.split("\n") and CLAIM not in text
        assert CLAIM not in caplog.text
        assert any(record.levelno == logging.WARNING for record in caplog.records), "the failure is said"


async def test_neither_the_post_nor_the_log_holds_the_event(tmp_path: Path, caplog: Any) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        with caplog.at_level(logging.DEBUG, logger="probos"):
            thread = await _thread(ward_room, body="Status?")
            citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
            assert SHOWN in (await _look(ward_room, LAFORGE, citing.id)).split("\n")
        stored = repr(await _rows(ward_room, "SELECT * FROM posts"))
        assert f"'event:{event_id}'" in stored
        audits = await _audits(log)
        assert [audit["outcome"] for audit in audits] == ["success", "success"], "the write and the lookup"
        for told in (CLAIM, "relay_tripped"):
            assert told not in stored and told not in caplog.text and told not in repr(audits), told


async def test_a_known_secret_in_an_event_is_masked(tmp_path: Path) -> None:
    masker = _real_masker(tmp_path / "masker", gate=VALUE)
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log, detail=f"The gate opens with {VALUE} today.", data={"gate": VALUE})
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It opened.", origin_ref=f"event:{event_id}")
        assert (await _look(ward_room, LAFORGE, citing.id)).count(VALUE) == 2, "premise: detail and data hold it"
        text = await _look(ward_room, LAFORGE, citing.id, masker=masker)
        assert VALUE not in text and "Source text: The gate opens with " in text


@pytest.mark.parametrize(
    ("label", "before"), [pytest.param("agent_id", 70, id="agent"), pytest.param("event", 103, id="name")],
)
async def test_a_known_secret_is_masked_before_a_long_label_is_shown(tmp_path: Path, label: str, before: int) -> None:
    """A cut of the agent at 80 characters, or of ``system/`` and the event at 120, would fall inside the secret."""
    masker = _real_masker(tmp_path / "masker", gate=VALUE)
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log, **{label: "a" * before + VALUE})
        [row] = (await log.query_governed_event(event_id)).rows
        assert VALUE in f"{row.event} {row.agent_id}", "premise: the governed read gives the label whole"
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It happened.", origin_ref=f"event:{event_id}")
        text = await _look(ward_room, LAFORGE, citing.id, masker=masker)
        assert VALUE[:4] not in text, "no first part of the secret is left at a cut"
        [place] = [line for line in text.split("\n") if line.startswith("Source: ")]
        assert "a" * before + "<secret:gate>" in place
        assert place.endswith(" UTC. The event log has the whole row.")


async def test_other_sources_ask_the_event_log_nothing(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        thread = await _thread(ward_room)
        plain = await _reply(ward_room, thread.id, "Noted.")
        citing = await _reply(ward_room, thread.id, "It runs hot.", origin_ref=f"post:{thread.id}")
        assert NONE_GIVEN in (await _look(ward_room, FORGE, plain.id)).split("\n")
        assert SHOWN in (await _look(ward_room, FORGE, citing.id)).split("\n")
        assert await _audits(log) == []


async def test_a_vessel_without_records_refuses_a_record_quietly(tmp_path: Path, caplog: Any) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        with caplog.at_level(logging.WARNING, logger="probos.ward_room.origins"):
            assert await ward_room.readable_origin(FORGE, f"record:{RECORD}") is None
        assert [record for record in caplog.records if record.name == "probos.ward_room.origins"] == []


async def test_the_store_gives_one_event_by_a_whole_id_only(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        event_id = await _happened(log)
        assert [row.id for row in (await log.query_governed_event(event_id)).rows] == [event_id]
        missing = await log.query_governed_event(event_id + 1)
        assert (missing.available, missing.rows) == (True, ())
        for no_id in (0, -1, True, 2**63, str(event_id)):
            with pytest.raises(ValueError, match="event_log_query_invalid:event_id"):
                await log.query_governed_event(no_id)  # type: ignore[arg-type]
    assert (await log.query_governed_event(event_id)).available is False


# -- The start -----------------------------------------------------------------------------------------------------------------


async def test_a_started_ship_takes_an_event_as_a_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The start hands its own log, agents and trust to the wiring.

    A default start registers no EventLog tool, so the tool is registered here and the same wiring runs once more with
    what the start gave it.
    """
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    wire = communication._attach_reply_sources
    given: list[dict[str, Any]] = []

    def watched(**services: Any) -> None:
        given.append(services)
        wire(**services)

    monkeypatch.setattr(communication, "_attach_reply_sources", watched)
    config = SystemConfig()
    config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
    config.ward_room.enabled = True
    config.onboarding.naming_ceremony = False
    config.proactive_cognitive.enabled = False
    config.qa.enabled = False
    assert config.nats.enabled is False, "premise: this start contacts no broker"
    runtime = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient())
    try:
        await runtime.start()
        [services] = given
        assert services["trust_network"] is runtime.trust_network
        assert services["event_log_reader"] is runtime.event_log and services["registry"] is runtime.registry
        tools = services["tool_registry"]
        communication._register_event_log_query_tool(
            tool_registry=tools, enabled=True,
            event_log_reader=runtime.event_log, event_log_audit_sink=runtime.event_log,
        )
        wire(**services)
        readers = [
            agent.id for agent in runtime.registry.all()
            if tools.resolve_permission(
                agent.id, TOOL, agent_department=services["ontology"].get_agent_department(agent.agent_type),
                agent_rank=Rank.from_trust(runtime.trust_network.get_score(agent.id)).value,
            ) is ToolPermission.READ
        ]
        assert readers, "premise: someone aboard may read the event log"
        event_id = await _happened(runtime.event_log)
        channel = await runtime.ward_room.get_channel_by_name("All Hands")
        thread = await runtime.ward_room.create_thread(channel.id, "captain", "Relay", "Status?")
        post = await runtime.ward_room.create_post(
            thread.id, readers[0], "It tripped.", origin_ref=f"event:{event_id}",
        )
        assert post.origin_ref == f"event:{event_id}"
    finally:
        await runtime.stop()
