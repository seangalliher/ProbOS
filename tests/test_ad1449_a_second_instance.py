"""AD-1449 (#1949, AD-1383 slice 2): a copy of the data from before a transfer, and a second instance that shows itself.

The registry, its identity.db, the key binding, the stop service, the backup service, the federation bridge and the Bridge
alert service are the real ones, on ``tmp_path``. A restore is what a person does: files are copied back while the ship is
stopped. The last test boots three real ships, one after the other, on one data directory. Nothing in production issues a
transfer yet, so the tests call ``issue_transfer_certificate`` themselves. The three texts that named the Captain for every
stop are read where they come out, on the rigs of AD-1343 and AD-1347.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import shutil
import sqlite3
from collections.abc import AsyncIterator
from functools import partial
from importlib import import_module
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath
from types import SimpleNamespace
from typing import Any

import pytest

from probos.agent_stop import LIFT_NOTE, SEAMS, AgentStopped, AgentStopService, active_stop
from probos.agent_work_tags import apply_agent_work_tags
from probos.bridge_alerts import AlertSeverity, BridgeAlert, BridgeAlertService
from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.config import AuthConfig, SystemConfig
from probos.crew_profile import Rank
from probos.identity import AgentBirthCertificate, AgentIdentityRegistry, generate_ship_did
from probos.identity_departure import IDENTITY_TRANSFER, IdentityDeparted, IdentityDeparture
from probos.identity_key_binding import IdentityKeyBinding
from probos.identity_key_store import KeyringKeyStore
from probos.identity_writer import IdentityUnitUnsettled
from probos.infrastructure.backup import BackupService
from probos.mobility import TransferCertificate
from probos.types import FederationMessage
from tests.test_ad479_federation_hardening import _make_single_bridge
from tests.test_ad1196_did_key_binding import _birth, _DuckKeyring, _FailingFactory, _registry
from tests.test_ad1197_signed_envelopes import _RecordingIntentBus, _Wire
from tests.test_ad1198_identity_continuity import _exchange, _exchange_bridge, _pinned_pair, _until
from tests.test_ad1200_instruction_file_access import _junction
from tests.test_ad1343_agent_stop import AGENT, STOPS, TOKEN, _bearer, _client, _service
from tests.test_ad1343_agent_stop_crew import _converge_session, _CountingLLM, _Judge, _owned_snapshot, _runtime, _verifier
from tests.test_ad1343_stop_crossing import _crew, _send, _ship
from tests.test_ad1347_s1_agent_work import _ship as _work_ship
from tests.test_ad1347_s3_execution import _pump, _request, _rig, _thread_in, _with_tool
from tests.test_ad1383_one_instance_acts import _DEPARTED, _OUTGOING, ALPHA, BRAVO, SHIP_B, SHIP_C, _departure
from tests.test_bf885_identity_db_units import _rows, _SharedFactory

_AWAY = "transferred to another ship"
_BEGUN = "unfinished transfer to another ship"
_SAID = {"departed": f"was {_AWAY}", "unfinished": f"has an {_BEGUN}"}


def _module() -> Any:
    return import_module("probos.identity_instances")


def _witness(data_dir: Path) -> Any:
    return _module().DepartureWitness.beside(data_dir)


def _held(data_dir: Path) -> dict[str, dict[str, Any]]:
    """What the witness holds on the disk, by DID."""
    path = _witness(data_dir).path
    return json.loads(path.read_text(encoding="utf-8"))["departures"] if path.exists() else {}


@contextlib.asynccontextmanager
async def _home(data_dir: Path, **kwargs: Any) -> AsyncIterator[AgentIdentityRegistry]:
    """A started registry with its witness, as the ship's start builds it; stopped at the end."""
    watch = _module().InstanceWatch(_witness(data_dir))
    async with _registry(data_dir, instance_watch=watch, **kwargs) as registry:
        yield registry


def _kinds(registry: Any) -> list[str]:
    return [finding.kind for finding in registry.instance_watch.findings()]


class _WardRoom:
    """A router that records the alerts it takes. ``answers`` are given first; after them each alert is taken.

    While ``gate`` is not set, a delivery that has ``begun`` waits.
    """

    def __init__(self, *answers: bool) -> None:
        self.taken: list[BridgeAlert] = []
        self.begun, self.asked, self.gate = asyncio.Event(), asyncio.Event(), asyncio.Event()
        self.gate.set()
        self._answers = list(answers)

    async def deliver_bridge_alert(self, alert: BridgeAlert) -> bool:
        self.begun.set()
        await self.gate.wait()
        answer = self._answers.pop(0) if self._answers else True
        if answer:
            self.taken.append(alert)
        self.asked.set()
        return answer


@contextlib.asynccontextmanager
async def _telling(registry: Any, room: _WardRoom) -> AsyncIterator[Any]:
    """The alerts of a ship whose opening round is over, with its real alert service; stopped at the end, as the ship does."""
    reporter = _module().start_instance_alerts(registry, alerts=BridgeAlertService(), router=room)
    assert reporter is not None
    opened, real_report = asyncio.Event(), reporter.report

    async def report() -> None:
        await real_report()
        opened.set()

    reporter.report = report  # in time: the start waits for nothing, so the worker has not had its turn
    try:
        await asyncio.wait_for(opened.wait(), 5)
        yield reporter
    finally:
        await reporter.stop()


async def _told(registry: Any, *answers: bool) -> list[BridgeAlert]:
    """What the Captain is told at this start."""
    room = _WardRoom(*answers)
    async with _telling(registry, room):
        return room.taken


def _alert_tasks() -> list[Any]:
    """The tasks of instance alerts that have not ended."""
    return [task for task in asyncio.all_tasks() if task.get_name() == "ad1449-instance-alerts"]


def _listening(monkeypatch: pytest.MonkeyPatch, watch: Any) -> list[bool]:
    """Each time from now on that somebody begins (True) or ends (False) to listen to ``watch``."""
    seen: list[bool] = []
    real_listen = watch.listen

    def listen(wake: Any) -> None:
        seen.append(wake is not None)
        real_listen(wake)

    monkeypatch.setattr(watch, "listen", listen)
    return seen


def _said_of_a_failed_transfer(caplog: Any) -> list[str]:
    return [line for line in (record.getMessage() for record in caplog.records) if "AD-1449: the transfer of" in line]


def _put_back(database: Path, data_dir: Path) -> None:
    """A person restores one database of a stopped ship."""
    for tail in ("-wal", "-shm"):
        (data_dir / f"identity.db{tail}").unlink(missing_ok=True)
    shutil.copy2(database, data_dir / "identity.db")


async def _restored(data_dir: Path, how: str) -> tuple[AgentBirthCertificate, TransferCertificate]:
    """Alpha and Bravo are born, a copy is made, Alpha is transferred, and the copy is put back."""
    kept = data_dir.parent / "kept"
    async with _home(data_dir) as registry:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
    if how == "snapshot":
        made = BackupService(data_dir=data_dir, backup_root=kept).snapshot()
        assert made.succeeded, made.error
    else:
        shutil.copytree(data_dir, kept)
    async with _home(data_dir) as registry:
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    assert len(_rows(data_dir / "identity.db", _DEPARTED)) == 1  # premise
    if how == "snapshot":
        _put_back(Path(made.snapshot_dir) / "data" / "identity.db", data_dir)
    else:
        shutil.rmtree(data_dir)
        shutil.copytree(kept, data_dir)
    assert _rows(data_dir / "identity.db", _DEPARTED) == []  # premise: the copy does not know that she left
    return alpha, xfer


class _Crash(BaseException):
    """The process ends here: no handler of the ship's code runs after it."""


async def _crashed(data_dir: Path, monkeypatch: pytest.MonkeyPatch, step: str) -> AgentBirthCertificate:
    """Alpha and Bravo are born, and the process ends at ``step`` of Alpha's transfer."""

    def ends(*_args: Any, **_kwargs: Any) -> None:
        raise _Crash

    async with _home(data_dir) as registry:
        alpha = await _birth(registry, "Alpha")
        await _birth(registry, "Bravo")
        with monkeypatch.context() as patched:
            if step == "before-the-witness":
                patched.setattr(registry.instance_watch, "leaving", ends)
            elif step == "before-the-row":  # the certificate is put in its signed form after the witness and before the rows
                patched.setattr(TransferCertificate, "to_verifiable_credential", ends)
            else:
                patched.setattr(registry.instance_watch, "left", ends)
            with pytest.raises(_Crash):
                await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    return alpha


@pytest.mark.parametrize("how", ["snapshot", "whole-directory"])
async def test_a_copy_from_before_a_transfer_brings_the_departure_back(tmp_path: Path, how: str) -> None:
    data_dir = tmp_path / "a"
    alpha, xfer = await _restored(data_dir, how)
    left = _departure(xfer)
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        record = stops.stop_for(ALPHA)
        assert record is not None and record.issued_by == IDENTITY_TRANSFER
        assert [active_stop(stops, ALPHA, seam) for seam in sorted(SEAMS)] == [record] * len(SEAMS)
        assert stops.stop_for(BRAVO) is None  # nobody else is refused
        assert registry.departed_slots() == {ALPHA: left}
        with pytest.raises(IdentityDeparted):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)
        with pytest.raises(ValueError, match=_AWAY):
            await stops.lift_stop(ALPHA, reason="a departure is not lifted")
        with pytest.raises(ValueError, match="no unfinished transfer"):
            registry.end_unfinished(ALPHA)
        kept = registry.get_by_slot(ALPHA)
        assert kept is not None and kept.did == alpha.did  # her record stays
        assert registry.departure_of(alpha.did) == left and _kinds(registry) == ["restored"]
    db_path = data_dir / "identity.db"
    assert _rows(db_path, _DEPARTED) == [(alpha.did, alpha.agent_uuid, left.departed_at, SHIP_B, xfer.certificate_hash)]
    assert _rows(db_path, _OUTGOING) == []  # no certificate is made up


@pytest.mark.parametrize("kind", ["restored", "unfinished"])
async def test_the_alert_is_raised_once_and_names_ids_and_times_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    data_dir = tmp_path / "a"
    if kind == "restored":
        alpha, _ = await _restored(data_dir, "snapshot")
    else:
        alpha = await _crashed(data_dir, monkeypatch, "before-the-row")
    certificate = _held(data_dir)[alpha.did]["certificate_hash"]
    async with _home(data_dir) as registry:
        assert await _told(registry, False) == []  # the Ward Room did not take it: it is still owed
    async with _home(data_dir) as registry:
        (alert,) = await _told(registry)
    async with _home(data_dir) as registry:
        assert registry.departure_of(alpha.did) is not None  # premise: the state lasts
        assert await _told(registry) == []
    assert (alert.severity, alert.alert_type) == (AlertSeverity.ALERT, f"second_instance_{kind}")
    text = f"{alert.title}\n{alert.detail}"
    assert alpha.did in text and certificate[:16] in text and "/api/stops" in text
    assert "Alpha" not in text and str(tmp_path) not in text


@pytest.mark.parametrize("step", ["before-the-witness", "before-the-row", "after-the-commit"])
async def test_a_crash_at_each_step_refuses_or_leaves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str,
) -> None:
    data_dir = tmp_path / "a"
    alpha = await _crashed(data_dir, monkeypatch, step)
    began, written = step != "before-the-witness", step == "after-the-commit"
    assert [entry["unfinished"] for entry in _held(data_dir).values()] == [True] * began
    db_path = data_dir / "identity.db"
    assert (len(_rows(db_path, _DEPARTED)), len(_rows(db_path, _OUTGOING))) == (written, written)
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        assert (stops.stop_for(ALPHA) is not None) is began  # refused as soon as the witness has it
        assert stops.stop_for(BRAVO) is None
        left = registry.departure_of(alpha.did)
        assert (left is not None and left.unfinished) is (began and not written)
        assert _kinds(registry) == (["unfinished"] if began and not written else [])
    assert [entry["unfinished"] for entry in _held(data_dir).values()] == [not written] * began
    assert len(_rows(db_path, _DEPARTED)) == written  # an unfinished transfer is no departure: no row is made


async def test_the_witness_is_written_before_the_key_signs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = tmp_path / "a"
    binding = IdentityKeyBinding(KeyringKeyStore(backend=_DuckKeyring()), recovery_public_key="")
    async with _home(data_dir, key_binding=binding) as registry:
        alpha = await _birth(registry, "Alpha")
        chain = await registry.export_chain()
        seen: list[bool] = []
        real_sign = binding.sign_record_locked

        async def watched(credential: dict[str, Any], **kwargs: Any) -> Any:
            seen.append(_held(data_dir)[alpha.did]["unfinished"])
            return await real_sign(credential, **kwargs)

        monkeypatch.setattr(binding, "sign_record_locked", watched)
        path = _witness(data_dir).path
        in_the_way = path.with_name(f"{path.name}.tmp")
        in_the_way.mkdir()  # the witness cannot be written
        with pytest.raises(OSError):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert seen == [] and await registry.export_chain() == chain
        assert registry.departure_of(alpha.did) is None and _held(data_dir) == {}
        assert _rows(data_dir / "identity.db", _OUTGOING) == []
        in_the_way.rmdir()
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert seen == [True]  # one signature, and the witness had the entry by then
        assert registry.departure_of(alpha.did) == _departure(xfer)
        assert _held(data_dir)[alpha.did]["unfinished"] is False


async def test_a_transfer_that_fails_leaves_no_entry(tmp_path: Path) -> None:
    data_dir = tmp_path / "a"
    factory = _FailingFactory("INSERT INTO identity_departures")
    async with _home(data_dir, connection_factory=factory) as registry:
        alpha = await _birth(registry, "Alpha")
        factory.arm()
        with pytest.raises(sqlite3.OperationalError, match="injected write failure"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert _held(data_dir) == {} and registry.departure_of(alpha.did) is None  # she stays, also after a restart
        assert factory.connection is not None
        factory.connection.armed = False
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    async with _home(data_dir) as again:
        assert again.departure_of(alpha.did) == _departure(xfer)
        assert _kinds(again) == []  # an ordinary departure is no alert


async def test_an_entry_that_stays_after_a_failed_transfer_is_named_in_the_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    data_dir = tmp_path / "a"
    factory = _FailingFactory("INSERT INTO identity_departures")
    async with _home(data_dir, connection_factory=factory) as registry:
        alpha = await _birth(registry, "Alpha")
        path = _witness(data_dir).path
        in_the_way, real_leaving = path.with_name(f"{path.name}.tmp"), registry.instance_watch.leaving

        def leaving(departure: IdentityDeparture) -> None:
            real_leaving(departure)
            in_the_way.mkdir()  # from here on the witness can be read and not written

        monkeypatch.setattr(registry.instance_watch, "leaving", leaving)
        factory.arm()
        with pytest.raises(sqlite3.OperationalError, match="injected write failure"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        (said,) = _said_of_a_failed_transfer(caplog)
        assert alpha.did in said and "still in the witness" in said and "if one remains" not in said
        assert registry.departure_of(alpha.did) is None  # not before the next start
    in_the_way.rmdir()
    async with _home(data_dir) as again:
        left = again.departure_of(alpha.did)
        assert left is not None and left.unfinished  # the log was right


async def test_an_unknown_outcome_keeps_the_entry_until_it_is_known(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    data_dir = tmp_path / "a"
    factory = _SharedFactory()
    async with _home(data_dir, connection_factory=factory) as registry:
        alpha = await _birth(registry, "Alpha")
        gate = factory.shared.hold = asyncio.Event()  # the transfer's COMMIT waits for the gate
        ended, real_left = asyncio.Event(), registry.instance_watch.left

        def left(departure: IdentityDeparture) -> None:  # the last thing that the unit does once it has committed
            real_left(departure)
            ended.set()

        monkeypatch.setattr(registry.instance_watch, "left", left)
        monkeypatch.setattr("probos.identity_writer.IDENTITY_UNIT_SETTLE_S", 0.2)
        try:
            with pytest.raises(IdentityUnitUnsettled):
                await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
            during = {did: entry["unfinished"] for did, entry in _held(data_dir).items()}
        finally:
            gate.set()
        await asyncio.wait_for(ended.wait(), 10)
        assert during == {alpha.did: True} and registry.departure_of(alpha.did) is not None
        assert _held(data_dir)[alpha.did]["unfinished"] is False  # it did commit, and the mark went with it


async def test_a_failed_attempt_takes_out_its_own_entry_only(tmp_path: Path) -> None:
    data_dir = tmp_path / "a"
    watch = _module().InstanceWatch(_witness(data_dir))
    first = IdentityDeparture("did:probos:ship-a:1", "1", 1_790_000_000.0, SHIP_B, "a" * 64)
    later = IdentityDeparture("did:probos:ship-a:1", "1", 1_790_000_001.0, SHIP_C, "b" * 64)
    watch.leaving(first)
    watch.stayed(first)
    assert _held(data_dir) == {}
    watch.leaving(later)
    watch.stayed(first)  # the first attempt is told late that it failed
    assert _held(data_dir)[later.did]["certificate_hash"] == later.certificate_hash
    watch.left(later)
    watch.stayed(later)  # a second attempt inside one tick of the clock has the same hash and is refused
    assert _held(data_dir)[later.did]["unfinished"] is False


async def test_the_captain_ends_an_unfinished_transfer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = tmp_path / "a"
    alpha = await _crashed(data_dir, monkeypatch, "before-the-row")
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        record = stops.stop_for(ALPHA)
        assert record is not None and SHIP_B in record.reason and "Lift it only if" in record.reason
        for text in (record.sender_text(), record.notice("Alpha")):
            assert _BEGUN in text and "Captain" not in text and SHIP_B not in text
        with pytest.raises(IdentityDeparted, match="unfinished transfer"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)
        assert list(_held(data_dir)) == [alpha.did] and _kinds(registry) == ["unfinished"]  # a refused attempt takes nothing out
        posted, why = await registry.reassign_slot(alpha.agent_uuid, "slot-New")
        assert posted is False and "unfinished transfer" in why
        runtime = SimpleNamespace(
            agent_stops=stops, config=SystemConfig(auth=AuthConfig(crew_scope_token=TOKEN)), identity_registry=registry,
        )
        async with _client(runtime) as client:
            unasked = await client.post(f"{STOPS}/{ALPHA}/lift", json={"reason": "it never left"})
            assert unasked.status_code == 401 and stops.stop_for(ALPHA) == record
            lifted = await client.post(f"{STOPS}/{ALPHA}/lift", json={"reason": "it never left"}, headers=_bearer())
        assert lifted.status_code == 200, lifted.text
        assert lifted.json()["note"] == LIFT_NOTE and lifted.json()["stop"]["stop_id"] == record.stop_id
        assert stops.stop_for(ALPHA) is None and registry.departure_of(alpha.did) is None
        assert _kinds(registry) == []
    assert _held(data_dir) == {}
    async with _home(data_dir) as again:
        assert again.departure_of(alpha.did) is None and _kinds(again) == []
        xfer = await again.issue_transfer_certificate(alpha.agent_uuid, SHIP_C)
        assert again.departure_of(alpha.did) == _departure(xfer)


async def test_a_captains_order_over_an_unfinished_transfer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = tmp_path / "a"
    await _crashed(data_dir, monkeypatch, "before-the-row")
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        begun = stops.stop_for(ALPHA)
        assert begun is not None and begun.issued_by == IDENTITY_TRANSFER  # premise
        order = (await stops.issue_stop(ALPHA, reason="an order")).record
        runtime = SimpleNamespace(
            agent_stops=stops, config=SystemConfig(auth=AuthConfig(crew_scope_token=TOKEN)), identity_registry=registry,
        )
        notes: list[str] = []
        async with _client(runtime) as client:
            for standing in (order, begun):  # the order first, then what was under it
                assert stops.stop_for(ALPHA) == standing
                lifted = await client.post(f"{STOPS}/{ALPHA}/lift", json={"reason": "x"}, headers=_bearer())
                assert lifted.status_code == 200, lifted.text
                notes.append(lifted.json()["note"])
        assert stops.stop_for(ALPHA) is None
    assert _BEGUN in notes[0] and "Dispatch is restored" not in notes[0]
    assert notes[1] == LIFT_NOTE


async def test_an_entry_that_cannot_be_taken_out_keeps_the_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    data_dir = tmp_path / "a"
    alpha = await _crashed(data_dir, monkeypatch, "before-the-row")
    async with _home(data_dir) as registry, _service(tmp_path / "stops", departures=registry) as stops:
        record = stops.stop_for(ALPHA)
        assert record is not None  # premise
        path = _witness(data_dir).path
        path.with_name(f"{path.name}.tmp").mkdir()  # the witness cannot be written
        runtime = SimpleNamespace(
            agent_stops=stops, config=SystemConfig(auth=AuthConfig(crew_scope_token=TOKEN)), identity_registry=registry,
        )
        async with _client(runtime) as client:
            lifted = await client.post(f"{STOPS}/{ALPHA}/lift", json={"reason": "x"}, headers=_bearer())
        assert lifted.status_code == 503
        assert stops.stop_for(ALPHA) == record
    assert list(_held(data_dir)) == [alpha.did]


@pytest.mark.parametrize("who", ["departed", "present", "renamed"])
async def test_an_identity_born_here_that_arrives_raises_one_alert(
    tmp_path: Path, caplog: Any, who: str,
) -> None:
    async with _home(tmp_path / "a") as home:
        alpha, bravo = await _birth(home, "Alpha"), await _birth(home, "Bravo")
        cert = await home.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        born = alpha
        if who != "departed":  # a certificate that this ship never issued, for somebody who is here
            born = bravo
            did = bravo.did if who == "present" else "did:probos:elsewhere:please-read-this"
            cert = TransferCertificate.from_dict({**cert.to_dict(), "did": did, "agent_uuid": bravo.agent_uuid})
            cert.certificate_hash = cert.compute_hash()
        chain = await home.export_chain()
        room = _WardRoom()
        bridge = _make_single_bridge(identity_registry=home)  # wired by hand: the ship's own way is the next test's
        answers: list[FederationMessage] = []

        async def _sent(_peer: str, message: FederationMessage) -> None:
            answers.append(message)

        bridge._transport.send_to_peer = _sent
        async with _telling(home, room):
            assert room.taken == []  # premise
            with caplog.at_level(logging.WARNING):
                for number in range(3):
                    await bridge.handle_inbound(FederationMessage(
                        type="transfer_request", source_node="node-b", message_id=f"ad1449-{number}",
                        payload={"cert_dict": cert.to_dict(), "chain_blocks": chain}, timestamp=1.0,
                    ))
                    await asyncio.wait_for(room.asked.wait(), 5)
        assert [answer.payload["accepted"] for answer in answers] == [False] * 3
        assert "was born on this ship" in answers[0].payload["message"]
        (alert,) = room.taken
        assert alert.alert_type == "second_instance_presented"
        assert born.did in alert.detail and cert.certificate_hash[:16] in alert.detail
        assert "please-read-this" not in f"{alert.title}\n{alert.detail}"
        logged = [record.getMessage() for record in caplog.records]
        assert len([line for line in logged if "was born on this ship" in line and born.did in line]) == 3
        assert not any("please-read-this" in line for line in logged)  # no word of the other ship
        assert home.instance_watch is not None and home.instance_watch.findings() == []
        assert home.departure_of(bravo.did) is None  # who is here goes on acting


@pytest.mark.parametrize("case", ["armed", "armed-own-certificate", "unarmed"])
async def test_what_reaches_the_alert_through_the_federation_bridge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """The bridge has what ``organize_fleet`` gives it: no registry, and an identity exchange only with peer admission."""

    def watched(data_dir: Path, **kwargs: Any) -> AgentIdentityRegistry:  # each ship with its witness
        return AgentIdentityRegistry(
            data_dir=data_dir, instance_watch=_module().InstanceWatch(_witness(data_dir)), **kwargs,
        )

    monkeypatch.setattr("tests.test_ad1196_did_key_binding.AgentIdentityRegistry", watched)
    wire, room = _Wire(), _WardRoom()
    async with contextlib.AsyncExitStack() as stack:
        peer, home, pin, _ = await _pinned_pair(stack, wire, tmp_path)  # ship-a and ship-b, each pinned by the other
        exchange = _exchange(home, {"node-a": pin})
        stack.push_async_callback(exchange.stop)
        there = await _exchange_bridge(stack, peer, None, _RecordingIntentBus("node-a"), peer="node-b")
        await _exchange_bridge(
            stack, home, None if case == "unarmed" else exchange, _RecordingIntentBus("node-b"), peer="node-a",
        )
        alpha = await _birth(peer.registry, "Alpha")
        born = await _birth(home.registry, "Bravo", instance_id="ship-b")
        if case == "armed-own-certificate":  # what this ship gave her when she left comes back
            cert = await home.registry.issue_transfer_certificate(born.agent_uuid, generate_ship_did("ship-a"))
        else:  # the peer's own certificate, with somebody of this ship put into it: no code of ProbOS makes such a one
            cert = await peer.registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
            cert = TransferCertificate.from_dict({**cert.to_dict(), "did": born.did, "agent_uuid": born.agent_uuid})
            cert.certificate_hash = cert.compute_hash()
        async with _telling(home.registry, room):
            answer = await there.request_transfer("node-b", cert, await peer.registry.export_chain())
            if case == "armed":
                await asyncio.wait_for(room.asked.wait(), 5)
            assert home.registry.instance_watch.findings() == []
        assert answer == (False, {
            "armed": f"Certificate subject {born.did} was born on this ship and is not imported",
            "armed-own-certificate": "identity exchange refused (not the sender's ship)",
            "unarmed": "identity_registry not wired",
        }[case])
        assert exchange.refusal_counts == ({"not the sender's ship": 1} if case == "armed-own-certificate" else {})
        assert [alert.alert_type for alert in room.taken] == ["second_instance_presented"] * (case == "armed")
        assert all(born.did in alert.detail and cert.certificate_hash[:16] in alert.detail for alert in room.taken)


async def test_no_backup_holds_the_witness(tmp_path: Path) -> None:
    data_dir, kept = tmp_path / "a", tmp_path / "kept"
    async with _home(data_dir) as registry:
        alpha = await _birth(registry, "Alpha")
        await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    made = BackupService(data_dir=data_dir, backup_root=kept).snapshot()
    assert made.succeeded, made.error
    names = {path.name for path in kept.rglob("*")}
    assert "identity.db" in names and not any("departures" in name for name in names)
    path = _witness(data_dir).path
    assert path == Path(os.path.realpath(data_dir)).parent / "a.departures.json" and path.is_file()
    assert set(_held(data_dir)[alpha.did]) == {
        "did", "agent_uuid", "departed_at", "target_instance_did", "certificate_hash", "unfinished", "owed",
    }
    assert "Alpha" not in path.read_text(encoding="utf-8")


async def test_a_ship_without_a_departure_writes_nothing(tmp_path: Path, caplog: Any) -> None:
    caplog.set_level(logging.WARNING)
    data_dir = tmp_path / "a"
    for start in range(2):
        async with _home(data_dir) as registry:
            if start == 0:
                await _birth(registry, "Alpha")
            assert registry.departed_slots() == {} and _kinds(registry) == []
            assert await _told(registry) == []
    assert [path.name for path in tmp_path.iterdir()] == ["a"]
    assert _rows(data_dir / "identity.db", _DEPARTED) == []
    assert [record.getMessage() for record in caplog.records if "AD-1449" in record.getMessage()] == []


async def test_a_departure_from_before_the_witness_gets_its_entry(tmp_path: Path) -> None:
    data_dir = tmp_path / "a"
    async with _registry(data_dir) as registry:  # the code of slice 1: no witness
        alpha = await _birth(registry, "Alpha")
        xfer = await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
    assert _held(data_dir) == {}  # premise
    async with _home(data_dir) as again:
        assert again.departure_of(alpha.did) == _departure(xfer) and _kinds(again) == []
    entry = _held(data_dir)[alpha.did]
    assert (entry["certificate_hash"], entry["unfinished"], entry["owed"]) == (xfer.certificate_hash, False, False)


async def test_an_entry_of_somebody_not_born_here_refuses_nobody(tmp_path: Path) -> None:
    data_dir = tmp_path / "a"
    other = IdentityDeparture("did:probos:an-older-ship:1", "1", 1_790_000_000.0, SHIP_B, "a" * 64)
    _witness(data_dir).write({other.did: _module().WitnessEntry(other, owed=True)})  # the ship before a reset
    before = _held(data_dir)
    async with _home(data_dir) as registry:
        await _birth(registry, "Alpha")
        assert registry.departure_of(other.did) is None and _kinds(registry) == []
    assert _held(data_dir) == before
    assert _rows(data_dir / "identity.db", _DEPARTED) == []


@pytest.mark.parametrize("content", [b"{not json", b'{"version": 2, "departures": {}}'], ids=["not-json", "other-version"])
async def test_an_unreadable_witness_is_told_and_no_transfer_leaves(tmp_path: Path, content: bytes) -> None:
    data_dir = tmp_path / "a"
    async with _home(data_dir) as registry:
        alpha, bravo = await _birth(registry, "Alpha"), await _birth(registry, "Bravo")
        await registry.issue_transfer_certificate(bravo.agent_uuid, SHIP_B)
    path = _witness(data_dir).path
    path.write_bytes(content)
    async with _home(data_dir) as registry:
        assert list(registry.departed_slots()) == [BRAVO]  # identity.db still knows her
        with pytest.raises(_module().WitnessUnreadable):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert registry.departure_of(alpha.did) is None
        (alert,) = await _told(registry)
    assert alert.alert_type == "second_instance_unreadable" and str(tmp_path) not in alert.detail
    assert path.read_bytes() == content  # left as it is
    assert len(_rows(data_dir / "identity.db", _OUTGOING)) == 1


@pytest.mark.parametrize("how", ["link", "relative"])
def test_the_witness_lies_beside_the_directory_itself(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str) -> None:
    home = Path(os.path.realpath(tmp_path)) / "ship" / "data"
    home.mkdir(parents=True)
    if how == "link":
        named = tmp_path / "link"
        _junction(named, home)
    else:
        monkeypatch.chdir(home.parent)
        named = Path("data")
    assert _witness(named).path == home.parent / "data.departures.json"


@pytest.mark.parametrize(
    ("home", "place"),
    [
        (PureWindowsPath("D:/ship/data"), PureWindowsPath("D:/ship/data.departures.json")),
        (PureWindowsPath("D:/data"), PureWindowsPath("D:/data.departures.json")),
        (PureWindowsPath("D:/"), None),
        (PureWindowsPath("//server/share/"), None),
        (PurePosixPath("/data"), PurePosixPath("/data.departures.json")),
        (PurePosixPath("/"), None),
    ],
    ids=["windows", "windows-top", "windows-root", "windows-share", "posix-top", "posix-root"],
)
def test_a_root_has_nothing_beside_it(home: PurePath, place: PurePath | None) -> None:
    assert _module().witness_place(home) == place


async def test_a_ship_with_nothing_beside_its_data_is_told_and_no_transfer_leaves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    data_dir = tmp_path / "a"
    module = _module()
    with monkeypatch.context() as patched:  # as if the data directory were the root of its drive; no root is touched
        patched.setattr(os.path, "realpath", lambda path, **_kwargs: Path(path).anchor)
        witness = module.DepartureWitness.beside(data_dir)
    assert witness.path is None
    async with _registry(data_dir, instance_watch=module.InstanceWatch(witness)) as registry:
        alpha = await _birth(registry, "Alpha")
        with pytest.raises(module.WitnessUnreadable, match="nothing lies beside it"):
            await registry.issue_transfer_certificate(alpha.agent_uuid, SHIP_B)
        assert registry.departure_of(alpha.did) is None
        (said,) = _said_of_a_failed_transfer(caplog)
        assert "if one remains" in said and "still in the witness" not in said  # no stop is named that is not there
        (alert,) = await _told(registry)
    assert alert.alert_type == "second_instance_unreadable"
    assert _rows(data_dir / "identity.db", _OUTGOING) == []  # refused before the certificate
    assert [path.name for path in tmp_path.iterdir()] == ["a"]


async def test_a_burst_makes_one_task_and_one_alert(tmp_path: Path) -> None:
    watch, room = _module().InstanceWatch(_witness(tmp_path / "a")), _WardRoom()
    first, second = "did:probos:ship-a:1", "did:probos:ship-a:2"
    room.gate.clear()  # the Ward Room is slow
    async with _telling(SimpleNamespace(instance_watch=watch), room):
        for _ in range(50):
            watch.presented(first, "a" * 64)
        await asyncio.wait_for(room.begun.wait(), 5)
        for _ in range(50):
            watch.presented(first, "a" * 64)  # while the delivery waits
        assert len(_alert_tasks()) == 1
        room.gate.set()
        await asyncio.wait_for(room.asked.wait(), 5)
        room.asked.clear()
        watch.presented(second, "b" * 64)  # the same task goes on, and has told everything before this by then
        await asyncio.wait_for(room.asked.wait(), 5)
        assert len(_alert_tasks()) == 1
        assert [first in alert.detail for alert in room.taken] == [True, False] and watch.findings() == []


async def test_nothing_is_delivered_after_the_alerts_stopped(tmp_path: Path) -> None:
    watch, room = _module().InstanceWatch(_witness(tmp_path / "a")), _WardRoom()
    first, second = "did:probos:ship-a:1", "did:probos:ship-a:2"
    room.gate.clear()
    async with _telling(SimpleNamespace(instance_watch=watch), room) as reporter:
        watch.presented(first, "a" * 64)
        await asyncio.wait_for(room.begun.wait(), 5)
        await reporter.stop()  # the ship stops in the middle of a delivery
        assert _alert_tasks() == []
        room.gate.set()
        watch.presented(second, "b" * 64)  # a certificate that arrives all the same wakes nobody
        await reporter.stop()  # again: nothing
        assert _alert_tasks() == [] and room.taken == []
        assert [finding.did for finding in watch.findings()] == [first, second]  # not told


async def test_a_second_start_makes_no_second_task(tmp_path: Path) -> None:
    watch = _module().InstanceWatch(_witness(tmp_path / "a"))
    async with _telling(SimpleNamespace(instance_watch=watch), _WardRoom()) as reporter:
        reporter.start()
        assert len(_alert_tasks()) == 1
        await reporter.stop()
        assert _alert_tasks() == []


@pytest.mark.parametrize("moment", ["before-it-ran", "in-the-opening-alert", "ship-start-cancelled"])
async def test_a_stop_before_the_opening_alert_is_out_ends_the_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, moment: str,
) -> None:
    watch, room = _module().InstanceWatch(_witness(tmp_path / "a")), _WardRoom()
    first, second = "did:probos:ship-a:1", "did:probos:ship-a:2"
    watch.presented(first, "a" * 64)  # stands for what the ship's start found
    room.gate.clear()
    listening = _listening(monkeypatch, watch)
    ship, rest = SimpleNamespace(), asyncio.Event()

    async def starts() -> None:  # the statement of ``finalize_startup``, then the rest of the ship's start
        ship.instance_alerts = _module().start_instance_alerts(
            SimpleNamespace(instance_watch=watch), alerts=BridgeAlertService(), router=room,
        )
        await rest.wait()

    if moment == "before-it-ran":
        rest.set()
        await starts()  # it waits for nothing, so the worker has not had its turn
        assert not room.begun.is_set()
    else:
        starting = asyncio.create_task(starts())
        await asyncio.wait_for(room.begun.wait(), 5)
        if moment == "ship-start-cancelled":
            starting.cancel()
        rest.set()
        await asyncio.wait({starting}, timeout=5)
        assert starting.cancelled() is (moment == "ship-start-cancelled")
    await ship.instance_alerts.stop()  # as ``shutdown()`` does: the handle is there in each case
    ship.instance_alerts.start()  # too late
    assert _alert_tasks() == [] and listening == ([] if moment == "before-it-ran" else [True, False])
    room.gate.set()
    watch.presented(second, "b" * 64)  # nobody listens
    assert _alert_tasks() == [] and room.taken == []
    assert [finding.did for finding in watch.findings()] == [first, second]


async def test_a_stop_before_a_start_is_honoured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    watch, room = _module().InstanceWatch(_witness(tmp_path / "a")), _WardRoom()
    listening = _listening(monkeypatch, watch)
    reporter = _module().InstanceAlerts(watch, alerts=BridgeAlertService(), deliver=room.deliver_bridge_alert)
    await reporter.stop()
    reporter.start()
    assert _alert_tasks() == [] and listening == []


class _Away:
    """What the stop service asks the identity registry: nobody left until ``leaves`` is called."""

    def __init__(self, kind: str) -> None:
        mark = {"unfinished": True} if kind == "unfinished" else {}
        self._departure = IdentityDeparture("did:probos:ship-a:1", "1", 1_790_000_000.0, SHIP_B, "a" * 64, **mark)
        self._slots: dict[str, IdentityDeparture] = {}

    def leaves(self, slot_id: str) -> None:
        self._slots[slot_id] = self._departure

    def departure_at(self, slot_id: str) -> IdentityDeparture | None:
        return self._slots.get(slot_id)

    def departed_slots(self) -> dict[str, IdentityDeparture]:
        return dict(self._slots)

    def end_unfinished(self, slot_id: str) -> None:
        raise AssertionError(f"nobody lifts anything here: {slot_id}")


@pytest.mark.parametrize("kind", ["departed", "unfinished"])
async def test_a_chief_is_told_that_the_colleague_left(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    away = _Away(kind)
    monkeypatch.setattr("tests.test_ad1347_s1_agent_work.AgentStopService", partial(AgentStopService, departures=away))
    reply = (
        "[REQUEST_WORK]\nTitle: Read the EventLog window\nReason: the thread cannot show it\n"
        "Tool: event_log_query\nAssignee: @forge-1\n[/REQUEST_WORK]"
    )
    async with _work_ship(tmp_path) as ship:

        async def posted() -> str:
            text, actions = await apply_agent_work_tags(
                reply, runtime=SimpleNamespace(agent_work=ship.service), actor="laforge-1", rank=Rank.LIEUTENANT,
                thread_id="51d91a7d",
            )
            assert [action["outcome"] for action in actions] == ["refused:assignee_stopped"]
            return text

        away.leaves("forge-1")
        assert await posted() == f"(Ship's Computer: agent work was not filed: the colleague {_SAID[kind]}.)"
        await ship.stops.issue_stop("forge-1", reason="a private reason")  # an order comes first while it stands
        assert await posted() == (
            "(Ship's Computer: agent work was not filed: the colleague is stopped by the Captain's order.)"
        )


@pytest.mark.parametrize("kind", ["departed", "unfinished"])
async def test_a_released_request_says_that_the_claimant_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    away = _Away(kind)
    monkeypatch.setattr("tests.test_ad1347_s3_execution.AgentStopService", partial(AgentStopService, departures=away))
    real_run = WorkItemAgenticExecutor.run

    async def leaves_first(self: Any, **kwargs: Any) -> Any:  # after the runner's own question, before the run's entry
        away.leaves("forge-1")
        return await real_run(self, **kwargs)

    monkeypatch.setattr(WorkItemAgenticExecutor, "run", leaves_first)
    reasons: list[str] = []
    async with _rig(tmp_path, []) as rig:
        real_release = rig.store.unassign_work_item

        async def released(work_item_id: str, reason: str = "") -> bool:
            reasons.append(reason)
            return await real_release(work_item_id, reason=reason)

        monkeypatch.setattr(rig.store, "unassign_work_item", released)
        thread = await _thread_in(rig, "medical", "bones-1")
        item_id = await _request(rig, "pulaski-1", thread.id)
        await _pump(rig)
        await _with_tool(rig, "forge-1", "claim_work_item", {"work_item_id": item_id})
        await _pump(rig)
        item = await rig.store.get_work_item(item_id)
        assert item is not None and (item.status, item.assigned_to) == ("open", None)
        assert rig.llm.requests == []  # refused at the run's entry
    assert reasons == [f"the claimant {_SAID[kind]}"]


@pytest.mark.parametrize("kind", ["departed", "unfinished"])
async def test_a_correction_that_does_not_run_says_that_its_producer_left(
    tmp_path: Path, caplog: Any, kind: str,
) -> None:
    away = _Away(kind)

    class _Port:
        """The owned-steps port: the producer leaves while her correction is admitted."""

        async def admit_correction(self, *_args: Any, **_kwargs: Any) -> Any:
            away.leaves(AGENT)
            return SimpleNamespace(permit="ad1449-permit", disposition="new")

        def correction_execution_lease(self, snapshot: Any) -> Any:
            return SimpleNamespace(snapshot=snapshot)

    async with _service(tmp_path / "stops", departures=away) as stops:
        verifier = _verifier(_runtime(stops), _Judge(), WorkItemAgenticExecutor(llm_client=_CountingLLM()))
        verifier.bind_owned_steps_correction_port(_Port())
        with caplog.at_level(logging.WARNING), pytest.raises(AgentStopped):
            await _converge_session(verifier, snapshot=_owned_snapshot())
    (said,) = [record.getMessage() for record in caplog.records if "admitted but not executed" in record.getMessage()]
    assert said.endswith(f"its producer {AGENT} {_SAID[kind]}")


async def test_a_copy_on_a_real_ship_is_refused_and_the_captain_is_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")  # each of the three boots reads it, whatever the shell has set
    data_dir, kept = tmp_path / "data", tmp_path / "kept.db"

    def _alerts(rt: Any) -> list[str]:
        assert rt.config.nats.enabled is False  # premise: no bus outside this process
        assert rt.bridge_alerts is not None and rt.ward_room_router is not None  # premise: both are on by the ship's config
        return [alert.alert_type for alert in rt.bridge_alerts.get_recent_alerts(200) if alert.source == "identity_instances"]

    async with _ship(data_dir) as rt:
        crew = _crew(rt)
        assert rt.identity_registry is not None
        born = rt.identity_registry.get_by_slot(crew.id)
        assert born is not None
        _rows(data_dir / "identity.db", f"VACUUM INTO '{kept.as_posix()}'")  # a copy from before the transfer
        await rt.identity_registry.issue_transfer_certificate(born.agent_uuid, SHIP_B)
        assert _alerts(rt) == []
    _put_back(kept, data_dir)
    assert _rows(data_dir / "identity.db", _DEPARTED) == []  # premise

    async with _ship(data_dir) as rt2:
        refused = await _send(rt2, crew.id)
        assert refused is not None and refused.success is False and _AWAY in str(refused.error)
        other = _crew(rt2, not_this=crew.id)
        assert rt2.agent_stops.stop_for(other.id) is None
        watch = rt2.identity_registry.instance_watch
        await _until(lambda: watch.findings() == [], what="the opening alert")  # the ship's start does not wait for it
        assert _alerts(rt2) == ["second_instance_restored"]
        assert len(_alert_tasks()) == 1  # this ship's; the first ship took its own along
    assert rt2.instance_alerts is None and _alert_tasks() == []
    assert _held(data_dir)[born.did]["owed"] is False  # the real Ward Room took it

    async with _ship(data_dir) as rt3:
        assert rt3.agent_stops.stop_for(crew.id) is not None
        assert rt3.identity_registry.instance_watch.findings() == [] and _alerts(rt3) == []  # nothing told, nothing to tell
