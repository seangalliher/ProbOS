"""AD-1449 (#1949, AD-1383 slice 2): a second instance of a crew identity, as far as one ship can see it.

``probos.identity_departure`` holds the invariant. This module holds what slice 1 left out:

- ``DepartureWitness``: the departures once more, in a file BESIDE the data directory. A snapshot of ProbOS holds ``*.db``
  files only, and a person who puts an older data directory back replaces that directory, so neither takes this file back
  in time. It holds ids, times and hashes: no name, no text, no key.
- ``InstanceWatch``: the identity registry tells it of each transfer and asks it at each start what identity.db has lost.
  It keeps what the Captain is to be told.
- ``InstanceAlerts``: tells him, through the Bridge alerts (AD-410), from one task that the ship's stop ends.

A certificate that another ship presents comes here only while ``federation.peer_admission_enabled`` is armed, and only
after ``IdentityExchange.import_transfer_from`` has let it through. One that this ship itself issued does not get through.

The order of a transfer is in ``AgentIdentityRegistry.issue_transfer_certificate``: the witness first, marked
``unfinished``; then the signature, the certificate and the departure in one transaction; then the mark is taken off. A
process that ends in between leaves an entry that refuses.

Nothing here deletes an identity, a memory or a certificate, and no entry of a complete departure is ever taken out.

What one ship cannot see is listed in ``probos.identity_departure``. What this module does not promise (#2333, "From
AD-1449"; each takes a fault to reach):

- A transfer that failed is taken to have been rolled back. When the rollback itself failed, or an earlier attempt with the
  same hash is still unfinished, the entry is taken out all the same.
- When a start cannot bring the witness up to date and its alert is not delivered either, the next start may have nothing
  to tell. The refusal stays.
- A value of a wrong kind in a witness that parses is used as it is, or ends the start with its own error.
- Two complete records of one identity that differ, one in the witness and one in identity.db, are not compared. The
  identity is refused by identity.db's, and nothing tells of the difference.
- The bytes of the file are on the disk before it takes the old one's place. Its new name is not flushed: after a power cut
  the old file may be there.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections.abc import Awaitable, Callable, Collection, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Any, Final, Protocol

from probos.identity_departure import IdentityDeparture

if TYPE_CHECKING:
    from probos.bridge_alerts import BridgeAlert

logger = logging.getLogger(__name__)

WITNESS_VERSION: Final = 1
STOP_WAIT_S: Final = 5.0  # how long the ship's stop waits for the task of the alerts, as its own sweep of tasks does (AD-824)
_TASK_NAME: Final = "ad1449-instance-alerts"

RESTORED: Final = "restored"  # the witness held a departure that identity.db had lost
UNFINISHED: Final = "unfinished"  # a transfer was begun and no certificate of it is known here
PRESENTED: Final = "presented"  # another ship presented a certificate for an identity born here
UNREADABLE: Final = "unreadable"  # the witness cannot be read, or has no place

_TITLES: Final[dict[str, str]] = {
    RESTORED: "A Transferred Crew Member Came Back With Older Data",
    UNFINISHED: "A Transfer Was Begun And Not Finished",
    PRESENTED: "A Crew Member Of This Ship Was Presented By Another Ship",
    UNREADABLE: "The Record Of Departures Cannot Be Read",
}
_DETAILS: Final[dict[str, str]] = {
    RESTORED: (
        "{did} was transferred to another ship at {since} (certificate {certificate}), and this ship's data did not know "
        "it any more: it is probably a copy from before the transfer. The identity is refused here again, so that it does "
        "not act in two places. Nothing was deleted. GET /api/stops lists it. Whether a second instance is wanted is the "
        "Captain's decision."
    ),
    UNFINISHED: (
        "A transfer of {did} to another ship was begun at {since} (certificate {certificate}), and this ship's data holds "
        "no certificate of it. Either the ship stopped in the middle, or the data is a copy from before the transfer. The "
        "identity does not act here until the Captain decides. If that certificate reached no other ship, "
        "POST /api/stops/{did}/lift with a reason lets it act again. If it may have, leave it as it is."
    ),
    PRESENTED: (
        "Another ship presented a transfer certificate for {did} at {since} (certificate {certificate}). This identity was "
        "born on this ship, so the certificate was refused and nothing was imported. Either a second instance of it acts "
        "elsewhere, or the certificate is false: this ship cannot tell which. Further ones for the same identity are "
        "refused without another alert while the ship runs."
    ),
    UNREADABLE: (
        "The record of departures of crew members, a file beside the data directory, cannot be read, or there is no place "
        "for it; the log says which. Who left according to identity.db stays refused, and no transfer is issued. A copy of "
        "the data from before a transfer would not be noticed until this changes. ProbOS does not change or delete a file "
        "that it cannot read."
    ),
}


def witness_place(home: PurePath) -> PurePath | None:
    """Where the witness of the data directory ``home`` lies: beside it. None for a root, which has nothing beside it."""
    return home.with_name(f"{home.name}.departures.json") if home.name else None


@dataclass(frozen=True, slots=True)
class InstanceFinding:
    """One thing the Captain is to be told: a kind, and the identity, the time and the certificate it is about."""

    kind: str
    did: str = ""
    at: float = 0.0
    certificate_hash: str = ""

    @property
    def title(self) -> str:
        """The alert's title."""
        return _TITLES[self.kind]

    @property
    def detail(self) -> str:
        """The alert's text: ids, a time and what to do."""
        since = datetime.fromtimestamp(self.at, tz=timezone.utc).isoformat(timespec="seconds")
        return _DETAILS[self.kind].format(did=self.did, since=since, certificate=self.certificate_hash[:16])


@dataclass(frozen=True, slots=True)
class WitnessEntry:
    """One identity in the witness. ``owed``: the Captain has not had the alert about it yet."""

    departure: IdentityDeparture
    owed: bool


class WitnessUnreadable(RuntimeError):
    """The witness has no place, or it exists and cannot be read as what it is; then it is left as it is."""


class DepartureWitness:
    """The file. It is read and written whole; one process, the ship, writes it. ``None``: there is no place for it."""

    def __init__(self, path: Path | None) -> None:
        self._path = path

    @classmethod
    def beside(cls, data_dir: Path) -> DepartureWitness:
        """The witness of the ship whose data is in ``data_dir``: ``<data_dir>.departures.json``, outside of it.

        Beside the directory itself: a link or a relative path is followed first. A root has no place for one.
        """
        home = Path(os.path.realpath(data_dir))
        place = witness_place(home)
        return cls(None if place is None else Path(place))

    @property
    def path(self) -> Path | None:
        """Where the file is, or will be at the first departure; None when there is no place for it."""
        return self._path

    def _file(self) -> Path:
        if self._path is None:
            raise WitnessUnreadable("the data directory is the root of a drive or file system, and nothing lies beside it")
        return self._path

    def entries(self) -> dict[str, WitnessEntry]:
        """What it holds, by DID; empty when there is no file. Raises ``WitnessUnreadable``."""
        path = self._file()
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return {}
        except OSError as exc:
            raise WitnessUnreadable(f"{path} cannot be read ({type(exc).__name__})") from exc
        try:
            document = json.loads(raw.decode("utf-8"))
            if document["version"] != WITNESS_VERSION:
                raise ValueError("another version")
            return {
                did: WitnessEntry(
                    IdentityDeparture(
                        did=did,
                        agent_uuid=str(held["agent_uuid"]),
                        departed_at=float(held["departed_at"]),
                        target_instance_did=str(held["target_instance_did"]),
                        certificate_hash=str(held["certificate_hash"]),
                        unfinished=bool(held["unfinished"]),
                    ),
                    owed=bool(held["owed"]),
                )
                for did, held in document["departures"].items()
            }
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise WitnessUnreadable(f"{path} is not a record of departures ({type(exc).__name__})") from exc

    def write(self, entries: Mapping[str, WitnessEntry]) -> None:
        """Put ``entries`` in the file's place, their bytes on the disk first. Raises ``OSError``; the old file stays."""
        path = self._file()
        document: dict[str, Any] = {
            "version": WITNESS_VERSION,
            "departures": {did: {**asdict(entry.departure), "owed": entry.owed} for did, entry in entries.items()},
        }
        draft = path.with_name(f"{path.name}.tmp")  # one name: a draft that stays is written over
        with open(draft, "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(draft, path)


class InstanceWatch:
    """What the identity registry tells of its transfers, and what the Captain is to be told. One per registry."""

    def __init__(self, witness: DepartureWitness, *, clock: Callable[[], float] = time.time) -> None:
        self._witness = witness
        self._clock = clock
        self._findings: dict[tuple[str, str], InstanceFinding] = {}
        self._told: set[tuple[str, str]] = set()
        self._wake: Callable[[], None] | None = None

    def reconcile(
        self, departures: Mapping[str, IdentityDeparture], born: Collection[str],
    ) -> list[IdentityDeparture]:
        """What the witness knows and identity.db does not, of the identities ``born`` here.

        The registry refuses each of them. One that is not ``unfinished`` is a departure, and the registry writes its row
        again. The witness is brought up to date, and the findings are kept until ``told``. A witness that cannot be read or
        written is logged and ends nothing.
        """
        try:
            found = self._witness.entries()
        except WitnessUnreadable as exc:
            logger.error(
                "AD-1449: there is no readable witness of departures (%s). Nothing is changed there; a copy of the data from "
                "before a transfer is not noticed, and no transfer is issued, until there is one", exc, exc_info=True,
            )
            self._findings[(UNREADABLE, "")] = InstanceFinding(UNREADABLE)
            return []
        kept = dict(found)
        for did, departure in departures.items():
            entry = found.get(did)
            if entry is None or entry.departure.unfinished:
                kept[did] = WitnessEntry(departure, owed=False)
        missing = [entry.departure for did, entry in found.items() if did in born and did not in departures]
        for left in missing:
            if not left.unfinished:
                kept[left.did] = WitnessEntry(left, owed=True)
            logger.warning(
                "AD-1449: %s does not act on this ship: the witness says that it %s to %s (certificate %s), and "
                "identity.db did not hold it", left.did, left.how, left.target_instance_did, left.certificate_hash,
            )
        if kept != found:
            try:
                self._witness.write(kept)
            except OSError:
                logger.error(
                    "AD-1449: the witness of departures %s was not brought up to date. The next start tries again, but an "
                    "alert of this start that is not delivered now may not be raised then", self._witness.path, exc_info=True,
                )
        for did, entry in kept.items():
            if entry.owed and did in born:
                kind = UNFINISHED if entry.departure.unfinished else RESTORED
                self._findings[(kind, did)] = InstanceFinding(
                    kind, did, entry.departure.departed_at, entry.departure.certificate_hash,
                )
        return missing

    def leaving(self, departure: IdentityDeparture) -> None:
        """A transfer begins: the entry is written before anything is signed. Raises when it cannot be."""
        entries = self._witness.entries()
        entries[departure.did] = WitnessEntry(replace(departure, unfinished=True), owed=True)
        self._witness.write(entries)

    def left(self, departure: IdentityDeparture) -> None:
        """The transfer has committed: the mark goes. A witness that fails is logged, and the next start tries again.

        The row in identity.db refuses the identity, whatever becomes of the mark.
        """
        try:
            entries = self._witness.entries()
            entries[departure.did] = WitnessEntry(departure, owed=False)
            self._witness.write(entries)
        except (OSError, WitnessUnreadable):
            logger.error(
                "AD-1449: %s left, and its entry in the witness %s was not marked as complete; the next start tries again, and "
                "identity.db refuses the identity in any case",
                departure.did, self._witness.path, exc_info=True,
            )

    def stayed(self, departure: IdentityDeparture) -> None:
        """The transfer failed and is taken to have been rolled back: its entry goes. A witness that fails is logged.

        The log says that an entry is there only when it was read: a transfer that failed because there is no readable
        witness may have left none, and then nothing refuses the identity.
        """
        try:
            self.withdraw(departure)
        except WitnessUnreadable as exc:
            logger.error(
                "AD-1449: the transfer of %s failed, and the witness could not be searched for an entry of it (%s). An "
                "unfinished entry, if one remains there, refuses the identity from the next start until the Captain lifts it",
                departure.did, exc, exc_info=True,
            )
        except OSError:
            logger.error(
                "AD-1449: the transfer of %s failed, and its unfinished entry is still in the witness %s: from the next "
                "start on the identity is refused until the Captain lifts it",
                departure.did, self._witness.path, exc_info=True,
            )

    def withdraw(self, departure: IdentityDeparture) -> None:
        """Take out the unfinished entry of this transfer, and no other. Raises when the file cannot be written."""
        entries = self._witness.entries()
        entry = entries.get(departure.did)
        if entry is not None and entry.departure.unfinished and entry.departure.certificate_hash == departure.certificate_hash:
            del entries[departure.did]
            self._witness.write(entries)
            self._findings.pop((UNFINISHED, departure.did), None)

    def presented(self, did: str, certificate_hash: str) -> None:
        """A certificate for ``did``, born on this ship, arrived and is refused. The first is kept; the listener is woken.

        Both arguments are this ship's own: the DID of its birth record, and the hash that it computed.
        """
        self._findings.setdefault((PRESENTED, did), InstanceFinding(PRESENTED, did, self._clock(), certificate_hash))
        if self._wake is not None:
            self._wake()

    def listen(self, wake: Callable[[], None] | None) -> None:
        """Call ``wake`` from now on when a certificate is presented; None: nobody. It must return at once."""
        self._wake = wake

    def findings(self) -> list[InstanceFinding]:
        """What the Captain has not been told yet."""
        return [finding for key, finding in self._findings.items() if key not in self._told]

    def told(self, finding: InstanceFinding) -> None:
        """The Captain has the alert: not again in this run, and for an entry of the witness not after a restart either."""
        self._told.add((finding.kind, finding.did))
        if finding.kind not in (RESTORED, UNFINISHED):
            return
        try:
            entries = self._witness.entries()
            entry = entries.get(finding.did)
            if entry is not None:
                entries[finding.did] = replace(entry, owed=False)
                self._witness.write(entries)
        except (OSError, WitnessUnreadable):
            logger.warning(
                "AD-1449: the witness %s does not say that the Captain was told of %s; a later start may tell it again",
                self._witness.path, finding.did, exc_info=True,
            )


class SecondInstanceAlerts(Protocol):
    """The ``BridgeAlertService`` method that the alerts call."""

    def check_second_instance(self, finding: InstanceFinding) -> list[BridgeAlert]: ...


class InstanceAlerts:
    """Delivers the findings of one watch, from ``start`` to ``stop``, in one task of its own.

    A finding counts as told when the Ward Room has taken its alert. A wake only sets a flag: certificates that arrive while
    a delivery is under way are one more round of that task, however many they are.

    The task is held before it delivers or listens: ``start`` waits for nothing, and the task itself begins with what the
    ship's start found. It listens while it runs, and no longer, however it ends.
    """

    def __init__(
        self,
        watch: InstanceWatch,
        *,
        alerts: SecondInstanceAlerts,
        deliver: Callable[[BridgeAlert], Awaitable[bool]],
    ) -> None:
        self._watch = watch
        self._alerts = alerts
        self._deliver = deliver
        self._woken = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._stopped = False

    def start(self) -> None:
        """Begin the task, and wait for nothing. A second call does nothing, and neither does one after ``stop``."""
        if self._stopped or self._task is not None:
            return
        self._task = asyncio.create_task(self._work(), name=_TASK_NAME)

    async def stop(self) -> None:
        """End the task, in the middle of a delivery too, for good. What was not told stays in the watch.

        A second call does nothing. Before ``start``: that one begins nothing then.
        """
        self._stopped = True
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        await asyncio.wait({task}, timeout=STOP_WAIT_S)
        if not task.done():
            logger.warning("AD-1449: the task of the instance alerts did not end within %g s and is left", STOP_WAIT_S)

    def wake(self) -> None:
        """Ask for one more round. It returns at once: an import does not wait for the Ward Room."""
        self._woken.set()

    async def _work(self) -> None:
        self._watch.listen(self.wake)
        try:
            while True:
                await self.report()
                await self._woken.wait()
                self._woken.clear()
        finally:
            self._watch.listen(None)

    async def report(self) -> None:
        """One alert for each finding that is not told yet. Logs a failure and goes on; the next report asks again."""
        for finding in self._watch.findings():
            try:
                for alert in self._alerts.check_second_instance(finding):
                    if await self._deliver(alert) is True:
                        self._watch.told(finding)
            except Exception:
                logger.warning(
                    "AD-1449: the alert %s for %s was not delivered", finding.kind, finding.did or "the witness",
                    exc_info=True,
                )


def start_instance_alerts(
    registry: object, *, alerts: SecondInstanceAlerts | None, router: Any,
) -> InstanceAlerts | None:
    """Begin to tell what the start found, and what arrives. The caller keeps what it returns, and stops it with the ship.

    It waits for nothing: the caller has it before the first alert is sent, and cannot be cancelled in between.
    None, and the log has it alone, without Bridge alerts or a Ward Room router. ``registry`` is the ship's identity
    registry; a test double without a real watch is passed over.
    """
    watch = getattr(registry, "instance_watch", None)
    if not isinstance(watch, InstanceWatch) or alerts is None or router is None:
        return None
    reporter = InstanceAlerts(watch, alerts=alerts, deliver=router.deliver_bridge_alert)
    reporter.start()
    return reporter
