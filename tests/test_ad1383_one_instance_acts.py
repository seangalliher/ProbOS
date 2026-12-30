"""AD-1383 slice 1 (#1949): a crew identity that was transferred to another ship no longer acts at its origin.

The registry, its identity.db, the key binding and the stop service are the real ones, on ``tmp_path``; keys live in a
stand-in keyring. The last test boots two real ships, one after the other, on one data directory. Nothing in production
issues a transfer yet, so the tests call ``issue_transfer_certificate`` themselves.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.admission.checks import check_agent_stop
from probos.admission.tickets import TicketBudget, TicketRegistry, TicketScope
from probos.agent_stop import (
    CAPTAIN,
    LIFT_NOTE,
    SEAM_AGENTIC_RUN,
    SEAM_INTENT,
    SEAM_TOOL,
    SEAMS,
    STOP_METADATA_KEY,
    STOP_REASON_CODE,
    StopRecord,
    active_stop,
    standing_stop,
)
from probos.api import create_app
from probos.config import AuthConfig, SystemConfig
from probos.identity import generate_ship_did
from probos.identity_departure import IDENTITY_TRANSFER, IdentityDeparted, IdentityDeparture
from probos.mobility import TransferCertificate
from tests.test_ad1196_did_key_binding import _armed, _birth, _DuckKeyring, _FailingFactory, _registry
from tests.test_ad1198_peer_reset import _joined
from tests.test_ad1343_agent_stop import STOPS, TOKEN, UNKNOWN_TOOL, _bearer, _client, _service
from tests.test_ad1343_stop_crossing import _calling, _count_llm_requests_for_the_dm, _crew, _send, _ship
from tests.test_bf885_identity_db_units import _rows, _SharedFactory

SHIP_B = generate_ship_did("ship-b")
SHIP_C = generate_ship_did("ship-c")
ALPHA, BRAVO = "slot-Alpha", "slot-Bravo"  # the slots ``_birth`` gives them
_DEPARTED = "SELECT did, agent_uuid, departed_at, target_instance_did, certificate_hash FROM identity_departures"
_OUTGOING = "SELECT certificate_hash FROM transfer_certificates WHERE direction = 'outgoing'"
_FOREIGN = "SELECT did FROM foreign_birth_certificates"
_AWAY = "transferred to another ship"


def _departure(xfer: TransferCertificate) -> IdentityDeparture:
    """The departure that ``xfer`` makes at its origin."""
    return IdentityDeparture(
        xfer.did, xfer.agent_uuid, xfer.transfer_timestamp, xfer.target_instance_did, xfer.certificate_hash,
    )


def _warned(caplog: Any) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING and "AD-1383" in r.getMessage()]


@pytest.mark.parametrize("signed", [False, True])
async def test_the_departure_is_written_with_the_certificate(tmp_path: Path, signed: bool) -> None:
    async with contextlib.AsyncExitStack() as stack:
        if signed:
            registry, _ = await stack.enter_async_context(_armed(tmp_path / "a", _DuckKeyring()))
        else:
            registry = await stack.enter_async_context(_registry(tmp_path / "a"))
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        before = (registry.departure_of(alpha.did), registry.departure_at(ALPHA), registry.departed_slots())
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        left = _departure(xfer)
        assert (registry.departure_of(alpha.did), registry.departure_at(ALPHA)) == (left, left)
        assert registry.departed_slots() == {ALPHA: left}
        assert (registry.departure_of(bravo.did), registry.departure_at(BRAVO)) == (None, None)
        assert registry.departure_at("a slot nobody holds") is None
        kept = registry.get_by_slot(ALPHA)
        assert kept is not None and kept.did == alpha.did  # the certificate and its slot stay
    assert before == (None, None, {})
    assert xfer.target_instance_did == SHIP_B
    db_path = tmp_path / "a" / "identity.db"
    assert _rows(db_path, _DEPARTED) == [
        (alpha.did, alpha.agent_uuid, xfer.transfer_timestamp, SHIP_B, xfer.certificate_hash),
    ]
    assert _rows(db_path, _OUTGOING) == [(xfer.certificate_hash,)]


async def test_a_departure_that_cannot_be_written_leaves_no_certificate(tmp_path: Path) -> None:
    factory = _FailingFactory("INSERT INTO identity_departures")
    db_path = tmp_path / "a" / "identity.db"
    async with _armed(tmp_path / "a", _DuckKeyring(), connection_factory=factory) as (registry, _):
        alpha = await _birth(registry, "Alpha")
        chain = await registry.export_chain()
        factory.arm()
        with pytest.raises(sqlite3.OperationalError, match="injected write failure"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert registry.departure_of(alpha.did) is None and registry.departed_slots() == {}
        assert await registry.export_chain() == chain  # no block and no signature
        assert _rows(db_path, _OUTGOING) == [] and _rows(db_path, _DEPARTED) == []
        assert factory.connection is not None
        factory.connection.armed = False
        retried = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert registry.departure_of(alpha.did) == _departure(retried)
    assert _rows(db_path, _OUTGOING) == [(retried.certificate_hash,)]


async def test_an_identity_is_transferred_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _armed(tmp_path / "a", _DuckKeyring()) as (registry, binding):
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        first = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        chain = await registry.export_chain()
        signatures: list[str] = []
        real_sign = binding.sign_record_locked

        async def counted(credential: dict[str, Any], **kwargs: Any) -> Any:
            signatures.append("signed")
            return await real_sign(credential, **kwargs)

        monkeypatch.setattr(binding, "sign_record_locked", counted)
        for target in (SHIP_C, SHIP_B):  # another ship, and the same one again
            with pytest.raises(IdentityDeparted, match=f"was transferred to {SHIP_B}"):
                await registry.issue_transfer_certificate(alpha.agent_uuid, target)
        assert signatures == []  # refused before the ship's key signs
        assert await registry.export_chain() == chain
        assert registry.departure_of(alpha.did) == _departure(first)
        await registry.issue_transfer_certificate(bravo.agent_uuid, SHIP_C)  # control: another identity is signed and leaves
        assert len(signatures) == 1
    assert len(_rows(tmp_path / "a" / "identity.db", _OUTGOING)) == 2


async def test_two_transfers_at_once_leave_one(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry:
        alpha = await _birth(registry, "Alpha")
        outcomes = await asyncio.gather(
            registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B),
            registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_C),
            return_exceptions=True,
        )
        assert sorted(type(outcome).__name__ for outcome in outcomes) == ["IdentityDeparted", "TransferCertificate"]
        (issued,) = [outcome for outcome in outcomes if isinstance(outcome, TransferCertificate)]
        assert registry.departure_of(alpha.did) == _departure(issued)
    assert _rows(tmp_path / "a" / "identity.db", _OUTGOING) == [(issued.certificate_hash,)]


async def test_a_restart_keeps_a_departure(tmp_path: Path, caplog: Any) -> None:
    caplog.set_level(logging.WARNING, logger="probos.identity")
    async with _registry(tmp_path / "a") as registry:
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    assert _warned(caplog) == []  # nobody was away when the ship first started
    async with _registry(tmp_path / "a") as again:
        assert again.departed_slots() == {ALPHA: _departure(xfer)}
        assert again.departure_at(ALPHA) == _departure(xfer) and again.departure_at(BRAVO) is None
        with pytest.raises(IdentityDeparted):
            await again.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)
        assert again.departure_of(bravo.did) is None
    assert _warned(caplog) == [
        f"AD-1383: 1 crew member(s) were transferred to another ship and do not act on this one: {alpha.did}",
    ]


async def test_a_certificate_older_than_the_record_stops_nobody(
    tmp_path: Path, caplog: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.WARNING, logger="probos.identity")
    async with _registry(tmp_path / "a") as registry:
        alpha = await _birth(registry, "Alpha")
        old = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        async with vars(registry)["_writer"].unit() as db:  # what the code before AD-1383 left: the certificate, no table
            await db.execute("DROP TABLE identity_departures")
    async with _registry(tmp_path / "a") as again:
        assert _rows(tmp_path / "a" / "identity.db", _OUTGOING) == [(old.certificate_hash,)]  # premise
        assert again.departure_of(alpha.did) is None and again.departed_slots() == {}
        with monkeypatch.context() as patched:  # the row's key holds the time: a second later, whatever the real clock's tick
            patched.setattr("probos.identity.time", SimpleNamespace(time=lambda: old.transfer_timestamp + 1.0))
            xfer = await again.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)  # the table is there again, and is used
        assert xfer.transfer_timestamp > old.transfer_timestamp  # premise: one identity, two certificates, two keys
        assert again.departure_at(ALPHA) == _departure(xfer)
    assert _warned(caplog) == []


async def test_a_departed_identity_gets_no_post_and_its_post_can_be_filled(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry:
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        refused, why = await registry.reassign_slot(alpha.agent_uuid, "slot-New")
        assert refused is False and alpha.did in why and SHIP_B in why
        assert registry.get_by_slot("slot-New") is None
        assert registry.departure_at(ALPHA) is not None  # premise: the post is empty in effect
        filled, message = await registry.reassign_slot(bravo.agent_uuid, ALPHA)
        assert filled is True, message
        assert registry.departure_at(ALPHA) is None and registry.departed_slots() == {}  # the identity left, not the post
        assert registry.departure_of(alpha.did) is not None


async def test_a_certificate_is_not_read_before_its_departure_commits(tmp_path: Path) -> None:
    factory = _SharedFactory()
    async with _registry(tmp_path / "a", connection_factory=factory) as registry:
        alpha = await _birth(registry, "Alpha")
        gate = factory.shared.hold = asyncio.Event()
        factory.shared.fail_held = True  # the transfer's COMMIT waits for the gate, then fails: its rows are rolled back
        leaving = asyncio.create_task(registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B))
        reading: asyncio.Task[list[dict[str, Any]]] | None = None
        try:
            await asyncio.wait_for(factory.held.wait(), 5)  # the certificate and its departure are written, not committed
            reading = asyncio.create_task(registry.get_transfer_certificates_for(alpha.did))
            await asyncio.wait({reading}, timeout=0.3)
            waited = not reading.done()
        finally:
            gate.set()
            await _joined(leaving, reading)
        assert isinstance(leaving.exception(), sqlite3.OperationalError), "premise: the transfer did not commit"
        assert (waited, reading.result()) == (True, [])  # a certificate without its departure is never shown
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        stored = await registry.get_transfer_certificates_for(alpha.did)
    assert [(row["direction"], row["certificate_hash"]) for row in stored] == [("outgoing", xfer.certificate_hash)]


async def test_a_post_asked_for_while_a_transfer_commits_is_refused(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry:
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        async with vars(registry)["_writer"].read():  # the writer is busy: both calls wait for it, the transfer first
            leaving = asyncio.create_task(registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B))
            posting = asyncio.create_task(registry.reassign_slot(alpha.agent_uuid, BRAVO))
            await asyncio.wait({leaving, posting}, timeout=0.3)
            early = (leaving.done(), posting.done(), registry.departure_of(alpha.did))
        await _joined(leaving, posting)
        assert early == (False, False, None), "premise: the post was asked for before the departure committed"
        assert leaving.result().target_instance_did == SHIP_B
        assert posting.result() == (False, f"{alpha.did} was transferred to {SHIP_B} and gets no post here")
        held = registry.get_by_slot(BRAVO)
        assert held is not None and held.did == bravo.did and registry.departure_at(BRAVO) is None
    mapped = _rows(tmp_path / "a" / "identity.db", f"SELECT agent_uuid FROM slot_mappings WHERE slot_id = '{BRAVO}'")
    assert mapped == [(bravo.agent_uuid,)]


@pytest.mark.parametrize("who", ["departed", "present", "renumbered"])
async def test_an_identity_born_here_is_not_imported(tmp_path: Path, who: str) -> None:
    async with _registry(tmp_path / "a") as home, _registry(tmp_path / "b", instance_id="ship-b") as away:
        alpha, bravo = await _birth(home, "Alpha"), await _birth(home, "Bravo")
        cert = await home.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        if who != "departed":  # a certificate that this ship never issued, for somebody who is here
            number = bravo.agent_uuid if who == "present" else "a uuid that is not the DID's"
            cert = TransferCertificate.from_dict(
                {**cert.to_dict(), "did": bravo.did, "agent_uuid": number, "callsign": "Bravo"},
            )
            cert.certificate_hash = cert.compute_hash()
        chain = await home.export_chain()
        assert (await home.import_chain(chain))[0], "premise: only the birth stands in the way"
        accepted, why = await home.import_transfer_certificate(cert)
        assert (accepted, why) == (False, f"Certificate subject {cert.did} was born on this ship and is not imported")
        assert (home.departure_of(alpha.did) is None, home.departure_of(bravo.did)) == (False, None)  # no departure ends
        assert (await away.import_chain(chain))[0] and (await away.import_transfer_certificate(cert))[0]  # control
        assert (await away.reassign_slot(cert.agent_uuid, "slot-Guest"))[0]
        assert away.departure_at("slot-Guest") is None  # the destination has the person, and she acts there
    assert _rows(tmp_path / "a" / "identity.db", _FOREIGN) == []


async def test_every_stop_seam_refuses_a_departed_identity(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry, _service(tmp_path / "stops", departures=registry) as stops:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
        assert active_stop(stops, ALPHA, SEAM_INTENT) is None  # premise
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        record = standing_stop(stops, ALPHA)
        assert type(record) is StopRecord
        assert (record.agent_id, record.issued_by, record.issued_at) == (ALPHA, IDENTITY_TRANSFER, xfer.transfer_timestamp)
        assert record.reason == f"{alpha.did} was transferred to {SHIP_B} (certificate {xfer.certificate_hash})"
        assert [active_stop(stops, ALPHA, seam) for seam in sorted(SEAMS)] == [record] * len(SEAMS)
        assert stops.refused_counts(record.stop_id) == dict.fromkeys(SEAMS, 1)
        for text in (record.sender_text(), record.notice("Alpha")):
            assert _AWAY in text and record.stop_id in text
            assert "Captain" not in text and "lifted" not in text and SHIP_B not in text
        assert record.sender_detail()["code"] == STOP_REASON_CODE
        assert stops.active() == (record,)
        assert active_stop(stops, BRAVO, SEAM_INTENT) is None and standing_stop(stops, BRAVO) is None


async def test_a_captains_order_stands_above_a_departure(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry, _service(tmp_path / "stops", departures=registry) as stops:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        left = stops.stop_for(ALPHA)
        assert left is not None and left.issued_by == IDENTITY_TRANSFER  # premise
        order = (await stops.issue_stop(ALPHA, reason="the Captain's own reason")).record
        other = (await stops.issue_stop(BRAVO, reason="another order")).record
        assert order.issued_by == CAPTAIN and stops.stop_for(ALPHA) == order and stops.stop_for(BRAVO) == other
        assert sorted(record.stop_id for record in stops.active()) == sorted([order.stop_id, other.stop_id])
        assert (await stops.lift_stop(ALPHA, reason="lifted")).record == order
        assert stops.stop_for(ALPHA) == left  # she is still on the other ship
        with pytest.raises(ValueError, match=_AWAY):
            await stops.lift_stop(ALPHA, reason="lifted again")
        assert stops.stop_for(ALPHA) == left
        await stops.lift_stop(BRAVO, reason="lifted")
        assert stops.stop_for(BRAVO) is None


async def test_a_lift_over_a_departure_does_not_say_dispatch_is_restored(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry, _service(tmp_path / "stops", departures=registry) as stops:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        runtime = SimpleNamespace(
            agent_stops=stops, config=SystemConfig(auth=AuthConfig(crew_scope_token=TOKEN)), identity_registry=registry,
        )
        notes: dict[str, str] = {}
        async with _client(runtime) as client:
            for slot in (ALPHA, BRAVO):
                await stops.issue_stop(slot, reason="an order")
                lifted = await client.post(f"{STOPS}/{slot}/lift", json={"reason": "x"}, headers=_bearer())
                assert lifted.status_code == 200, lifted.text
                notes[slot] = lifted.json()["note"]
        assert stops.stop_for(ALPHA) is not None and stops.stop_for(BRAVO) is None  # premise: only the departure remains
    assert _AWAY in notes[ALPHA] and "Dispatch is restored" not in notes[ALPHA]
    assert notes[BRAVO] == LIFT_NOTE


async def test_an_admission_finding_does_not_name_the_captain_for_a_departure(tmp_path: Path) -> None:
    async with _registry(tmp_path / "a") as registry, _service(tmp_path / "stops", departures=registry) as stops:
        alpha = await _birth(registry, "Alpha")
        tickets = TicketRegistry(stops, max_depth=1)
        ticket = tickets.issue(
            principal_key=ALPHA, work_kind="agentic_run", seam=SEAM_AGENTIC_RUN,
            scope=TicketScope(frozenset({SEAM_TOOL})), budget=TicketBudget(),
        ).ticket
        assert ticket is not None and tickets.check(ticket, effect=SEAM_TOOL).code == "ticket_live"  # premise
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        left = stops.stop_for(ALPHA)
        assert left is not None and left.issued_by == IDENTITY_TRANSFER  # premise
        found = [tickets.check(ticket, effect=SEAM_TOOL) for _ in range(2)]  # the departure itself, then the ticket's own mark
        principal: Any = SimpleNamespace(ref=SimpleNamespace(slot_id=ALPHA))
        verdict = check_agent_stop(principal, stops)
    assert [(finding.code, finding.stop_id) for finding in found] == [("ticket_revoked", left.stop_id)] * 2
    assert verdict is not None and verdict.stop_id == left.stop_id
    for cause in (found[0].cause, found[1].cause, verdict.cause):
        assert left.stop_id in cause and "Captain" not in cause


@pytest.mark.parametrize("source", ["none", "nobody left", "a stand-in"])
async def test_no_departure_changes_no_answer(tmp_path: Path, source: str) -> None:
    async with _registry(tmp_path / "a") as registry:
        await _birth(registry, "Alpha")
        departures: Any = {"none": None, "nobody left": registry, "a stand-in": MagicMock()}[source]
        async with _service(tmp_path / "stops", departures=departures) as stops:
            assert stops.stop_for(ALPHA) is None and stops.active() == ()
            assert active_stop(stops, ALPHA, SEAM_INTENT) is None
            order = (await stops.issue_stop(ALPHA, reason="an order")).record
            assert stops.stop_for(ALPHA) == order and stops.active() == (order,)
            assert "stopped by the Captain's order" in order.sender_text()
            assert "stopped by the Captain's order" in order.notice("Alpha")
            await stops.lift_stop(ALPHA, reason="lifted")
            assert stops.stop_for(ALPHA) is None and stops.active() == ()


async def test_a_transferred_crew_member_stops_acting_on_a_real_ship(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _ship(tmp_path / "data") as rt:
        monkeypatch.setattr(rt.config.auth, "crew_scope_token", TOKEN)
        crew = _crew(rt)
        other = _crew(rt, not_this=crew.id)
        assert rt.identity_registry is not None
        born = rt.identity_registry.get_by_slot(crew.id)
        assert born is not None and rt.agent_stops.stop_for(crew.id) is None  # premise
        reached = _count_llm_requests_for_the_dm(rt, monkeypatch)
        await _send(rt, crew.id)
        assert reached, "premise: before the transfer her DM reaches the model"
        reached.clear()

        await rt.identity_registry.issue_transfer_certificate(born.agent_uuid, SHIP_B)

        refused = await _send(rt, crew.id)
        assert refused is not None and refused.success is False and _AWAY in str(refused.error)
        tool = await rt.tool_registry.check_and_invoke(crew.id, UNKNOWN_TOOL, {})
        assert _AWAY in str(tool.error)
        assert reached == []  # no model call was made for her
        async with _calling(create_app(rt)) as client:
            listed = await client.get(STOPS, headers=_bearer())
            lifted = await client.post(f"{STOPS}/{crew.id}/lift", json={"reason": "x"}, headers=_bearer())
        assert listed.status_code == 200, listed.text
        (shown,) = listed.json()["stops"]
        assert (shown["agent_id"], shown["issued_by"]) == (crew.id, IDENTITY_TRANSFER)
        assert born.did in shown["reason"] and SHIP_B in shown["reason"]
        assert lifted.status_code == 422 and _AWAY in lifted.json()["detail"]
        beside = await _send(rt, other.id)
        assert beside is not None and STOP_METADATA_KEY not in (beside.metadata or {})  # nobody else is refused

    async with _ship(tmp_path / "data") as rt2:
        assert rt2.identity_registry is not None and rt2.registry.get(crew.id) is not None  # premise: the slot is manned
        kept = rt2.identity_registry.get_by_slot(crew.id)
        assert kept is not None and kept.did == born.did  # her record stays
        reached2 = _count_llm_requests_for_the_dm(rt2, monkeypatch)
        again = await _send(rt2, crew.id)
        assert again is not None and again.success is False and _AWAY in str(again.error)
        assert reached2 == []
        assert rt2.agent_stops.stop_for(other.id) is None
