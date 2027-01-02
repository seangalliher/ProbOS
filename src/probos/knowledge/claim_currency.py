"""AD-1302 S1 (#1355): the currency of borrowed Ship's Records claims in an agent's working context, in shadow.

The Oracle's renderers offer the ledger each Ship's Records entry they turn into text: the text itself, the record's
stable identity (its path and the store revision, ``record:{path}@{revision}``, as ``probos.knowledge.provo`` names it)
and the reader it was retrieved for. An offer becomes a held claim when a model endpoint accepts a request whose messages
carry that whole text; an entry dropped or cut on the way stays an offer. At the tool sink the monitor compares each held
revision with the store's current one on disk for that reader. It counts and logs, and changes nothing: no call is
refused, no text changes, no event goes out and no memory is touched. The agent's memory of having read a revision is
never rewritten.

``records.claim_currency_shadow_enabled`` decides it. Off (the default), the runtime builds no monitor, so no ledger is
held and nothing is offered, held or counted.

The ledger is a mutable object in ``CURRENT_CLAIM_LEDGER``. Tasks created inside ``claim_ledger_scope`` copy the context
and so share the object: a claim held in a child task is seen at the parent's sink.

A path holds words its author chose, and an exception's text can hold a record's content, so no log line carries either:
a record is named by a digest of its path, an exception by its type.

AD-1458 (#2316): the same monitor checks a second kind of claim: what a context showed of a Ward Room thread, held as the
time at which it was read. Two kinds of reply are checked, directly before the attempt to post them: the answer to a
notice, and a reply block. The check asks the Ward Room how many newer posts of others the thread has, and writes a row to
the cognitive journal. It changes no reply and holds none back. ``ward_room.reply_check`` decides it, apart from the
setting above; with both off there is no monitor.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Final, Protocol

from probos.cycle_trace import current_cycle_id
from probos.knowledge.records_store import (
    REVISION_MISSING,
    REVISION_OVER_BUDGET,
    REVISION_PRESENT,
    REVISION_UNREADABLE,
    REVISION_WITHHELD,
    RecordRevision,
    RecordsStore,
    RevisionBudget,
    parse_record_revision,
    record_updated_text,
)

logger = logging.getLogger(__name__)

MAX_LEDGER_REFS: Final = 64
MAX_CHECKS_PER_SINK: Final = 16

VIA_QUERY_FORMATTED: Final = "oracle.query_formatted"
VIA_ORACLE_QUERY_TOOL: Final = "oracle_query_tool"

#: AD-1458 (#2316): the effect under which a reply in the Ward Room is counted.
EFFECT_REPLY: Final = "ward_room_reply"
#: For how many notices the monitor remembers when their thread was read; the oldest goes first.
MAX_CONTEXT_READS: Final = 1024

FRESH: Final = "fresh"
STALE: Final = "stale"
REGRESSED: Final = "regressed"
CHANGED_SAME_REVISION: Final = "changed_same_revision"
MISSING: Final = "missing"
WITHHELD: Final = "withheld"
UNKNOWN: Final = "unknown"
UNKNOWN_IDENTITY: Final = "unknown_identity"
NO_LEDGER: Final = "no_ledger"
EMPTY_LEDGER: Final = "empty_ledger"
NOT_SHOWN: Final = "not_shown"
UNCHECKED: Final = "unchecked"

_NOT_READ: Final = RecordRevision(REVISION_UNREADABLE)


@dataclass(frozen=True, slots=True)
class ClaimRef:
    """One Records claim as it was shown: its identity (path, revision), its time, the reader, and the renderer."""

    path: str
    revision: int | None
    updated: str
    reader_id: str
    reader_department: str
    via: str


def _claim_key(ref: ClaimRef) -> tuple[str, int | None, str, str]:
    return ref.path, ref.revision, ref.reader_id, ref.reader_department


class ContextClaimLedger:
    """The claims one intent's context was shown, one for each (path, revision, reader), and the entries rendered for it
    that no model request has carried whole yet. Both are bounded."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._offered: dict[str, ClaimRef] = {}
        self._refs: dict[tuple[str, int | None, str, str], ClaimRef] = {}
        self._reported: set[tuple[str, int | None, str]] = set()
        self._dropped = 0
        self._ended = False

    def offer(self, text: str, ref: ClaimRef) -> bool:
        """Keep ``ref`` until a model request carries ``text``, its whole entry; the last ``ref`` of one text stands.
        False when ended, already held or over the cap (counted in ``dropped``)."""
        key = _claim_key(ref)
        with self._lock:
            if self._ended or key in self._refs:
                return False
            if text not in self._offered and len(self._offered) >= MAX_LEDGER_REFS:
                self._dropped += 1
                return False
            self._offered[text] = ref
            return True

    def show(self, texts: Sequence[str]) -> int:
        """Hold each offered claim whose whole entry stands in one of ``texts``; returns how many were added."""
        added = 0
        with self._lock:
            found = [text for text in self._offered if any(text in sent for sent in texts)]
            for text in found:
                ref = self._offered.pop(text)
                key = _claim_key(ref)
                if key in self._refs:
                    continue
                if len(self._refs) >= MAX_LEDGER_REFS:
                    self._dropped += 1
                    continue
                self._refs[key] = ref
                added += 1
        return added

    def entries(self) -> tuple[ClaimRef, ...]:
        """The claims held, in the order they were shown."""
        with self._lock:
            return tuple(self._refs.values())

    def first_report(self, ref: ClaimRef, disposition: str) -> bool:
        """True the first time this ledger reports ``disposition`` for this claim, so one finding logs once."""
        key = (ref.path, ref.revision, disposition)
        with self._lock:
            if key in self._reported:
                return False
            self._reported.add(key)
            return True

    def end(self) -> None:
        """Hold nothing more: the unit of work is over."""
        with self._lock:
            self._ended = True
            self._offered.clear()

    @property
    def waiting(self) -> int:
        """How many offered entries no model request has carried whole."""
        return len(self._offered)

    @property
    def dropped(self) -> int:
        """How many offers and claims the caps turned away."""
        return self._dropped


#: Created at module level, as the ``contextvars`` documentation asks.
CURRENT_CLAIM_LEDGER: Final[ContextVar[ContextClaimLedger | None]] = ContextVar("probos_claim_ledger", default=None)
#: AD-1458 (#2316): when the context of the reply under way was read; None outside a reply and where nobody noted it.
CURRENT_CONTEXT_READ: Final[ContextVar[float | None]] = ContextVar("probos_context_read", default=None)


class ReplyThreads(Protocol):
    """What the reply check asks of the Ward Room."""

    async def count_newer_posts(self, thread_id: str, after: float, *, not_by: tuple[str, str]) -> int | None: ...


class ReplyCheckLog(Protocol):
    """Where the reply check keeps what it found."""

    async def record_reply_check(
        self, *, at: float, agent_id: str, cycle_id: str, outcome: str, newer: int, read_at: float | None,
    ) -> bool: ...


def _error_name(exc: Exception) -> str:
    """An exception as a log line names it: by its type, because its text can hold a record's content."""
    return type(exc).__name__


def offer_claims(items: Iterable[tuple[object, object, object, str]], *, via: str) -> int:
    """Offer the current ledger each rendered ``(source_tier, metadata, reader, text)`` of tier ``records``; returns how
    many it took. ``reader`` is the retrieval's ``(reader_id, reader_department)`` and ``text`` the whole entry.

    A revision is known only when the result's frontmatter is a non-empty dict with a usable ``updated``: an empty index
    sidecar would otherwise read as revision 1. A result with no usable path or no reader is not offered. Without a
    ledger ``items`` is not iterated. Never raises: the renderer's text stands.
    """
    ledger = CURRENT_CLAIM_LEDGER.get()
    if ledger is None:
        return 0
    offered = 0
    try:
        for tier, metadata, reader, text in items:
            if tier != "records" or type(metadata) is not dict:
                continue
            path = metadata.get("path")
            if type(path) is not str or not path or type(reader) is not tuple or not text.strip():
                continue
            reader_id, reader_department = reader
            frontmatter = metadata.get("frontmatter")
            updated = record_updated_text(frontmatter.get("updated")) if type(frontmatter) is dict else ""
            offered += ledger.offer(text.strip(), ClaimRef(
                path=path, revision=parse_record_revision(frontmatter) if updated else None, updated=updated,
                reader_id=reader_id, reader_department=reader_department, via=via,
            ))
    except Exception as exc:  # the renderer's text stands
        logger.debug("AD-1302 S1: offering rendered records raised %s; the rest are not counted", _error_name(exc))
    return offered


def _message_texts(messages: Iterable[Mapping[str, Any]]) -> list[str]:
    """The text a model request's messages carry: each string content, and each text block of a list content."""
    texts: list[str] = []
    for message in messages:
        content = message.get("content")
        if type(content) is str:
            texts.append(content)
        elif isinstance(content, list):
            texts.extend(
                block["text"] for block in content if isinstance(block, dict) and type(block.get("text")) is str
            )
    return texts


def mark_shown(messages: Iterable[Mapping[str, Any]]) -> None:
    """Hold the offered claims that ``messages``, the history a model endpoint accepted, carries whole. It searches only
    while an offer waits. Never raises: the model's answer stands."""
    ledger = CURRENT_CLAIM_LEDGER.get()
    if ledger is None or not ledger.waiting:
        return
    try:
        ledger.show(_message_texts(messages))
    except Exception as exc:  # the model's answer stands
        logger.debug("AD-1302 S1: marking shown records raised %s; these are not counted", _error_name(exc))


def classify(ref: ClaimRef, current: RecordRevision) -> str:
    """The disposition of one held claim against the store's current revision for its reader."""
    if ref.revision is None:
        return UNKNOWN_IDENTITY
    if current.state == REVISION_OVER_BUDGET:
        return UNCHECKED
    if current.state == REVISION_MISSING:
        return MISSING
    if current.state == REVISION_WITHHELD:
        return WITHHELD
    if current.state != REVISION_PRESENT or current.revision is None:
        return UNKNOWN
    if current.revision > ref.revision:
        return STALE
    if current.revision < ref.revision:
        return REGRESSED
    return FRESH if current.updated == ref.updated else CHANGED_SAME_REVISION


def _record_label(path: str) -> str:
    """A record's name in a log line. ``backslashreplace``: a POSIX file name that is not UTF-8 holds surrogates."""
    return hashlib.sha256(path.encode("utf-8", "backslashreplace")).hexdigest()[:12]


class ClaimCurrencyMonitor:
    """Ship's Computer observer: at an effect point, the currency of the claims the caller's context holds.

    With ``records`` it checks Ship's Records claims (AD-1302); after ``watch_replies`` it checks replies (AD-1458).
    """

    def __init__(self, records: RecordsStore | None = None) -> None:
        self._records = records
        self._replies: tuple[ReplyThreads, ReplyCheckLog] | None = None
        self._context_reads: OrderedDict[str, float] = OrderedDict()
        self._warned: set[str] = set()
        self._lock = threading.Lock()
        self._tally: dict[tuple[str, str], int] = {}
        self._failures = 0

    def check(self, *, effect: str, tool_id: str, agent_id: str) -> None:
        """Count each held claim's disposition and log the first finding of each that is not fresh; refuse nothing.

        It reads ``CURRENT_CLAIM_LEDGER`` in the caller's context and awaits nothing. One ``RevisionBudget`` bounds what
        the whole check reads and parses; a claim past it, or past ``MAX_CHECKS_PER_SINK``, is ``unchecked``. No
        ``Exception`` leaves it: one is counted in ``failures`` and logged by type, at WARNING the first time and at
        DEBUG after.
        """
        try:
            ledger = CURRENT_CLAIM_LEDGER.get()
            if ledger is None or self._records is None:
                self._count(effect, NO_LEDGER)
                return
            refs, waiting = ledger.entries(), ledger.waiting
            if waiting:
                self._count(effect, NOT_SHOWN, waiting)
            if not refs:
                if not waiting:
                    self._count(effect, EMPTY_LEDGER)
                return
            budget = RevisionBudget()
            for ref in refs[:MAX_CHECKS_PER_SINK]:
                current = _NOT_READ if ref.revision is None else self._records.current_revision(
                    ref.path, reader_id=ref.reader_id, reader_department=ref.reader_department, budget=budget,
                )
                disposition = classify(ref, current)
                self._count(effect, disposition)
                if disposition not in (FRESH, UNCHECKED) and ledger.first_report(ref, disposition):
                    logger.info(
                        "AD-1302 S1 claim currency (shadow; nothing refused): agent=%s tool=%s record=%s "
                        "shown_revision=%s current_revision=%s disposition=%s via=%s",
                        agent_id, tool_id, _record_label(ref.path), ref.revision, current.revision, disposition, ref.via,
                    )
            if len(refs) > MAX_CHECKS_PER_SINK:
                self._count(effect, UNCHECKED, len(refs) - MAX_CHECKS_PER_SINK)
        except Exception as exc:  # the tool call goes on
            self._contain(
                exc, "AD-1302 S1: a claim currency check raised %s; the tool call goes on and this check is not counted",
            )

    def _contain(self, exc: Exception, message: str) -> None:
        """Count a failed check and log it by type: each ``message`` at WARNING the first time and at DEBUG after."""
        with self._lock:
            self._failures += 1
            first = message not in self._warned
            self._warned.add(message)
        logger.log(logging.WARNING if first else logging.DEBUG, message, _error_name(exc))

    def _count(self, effect: str, disposition: str, n: int = 1) -> None:
        with self._lock:
            key = (effect, disposition)
            self._tally[key] = self._tally.get(key, 0) + n

    def tally(self) -> dict[tuple[str, str], int]:
        """Counts by (effect, disposition) since this monitor was built; a copy."""
        with self._lock:
            return dict(self._tally)

    @property
    def failures(self) -> int:
        """How many checks raised."""
        return self._failures

    @property
    def watches_records(self) -> bool:
        """True when it was built with the records store; only then is a claim ledger held."""
        return self._records is not None

    @property
    def watches_replies(self) -> bool:
        """AD-1458: True after ``watch_replies``."""
        return self._replies is not None

    def watch_replies(self, *, ward_room: ReplyThreads, journal: ReplyCheckLog) -> None:
        """AD-1458 (#2316): from now on ``check_reply`` asks ``ward_room`` and writes what it found to ``journal``."""
        self._replies = (ward_room, journal)

    def note_context_read(self, intent_id: str, at: float) -> None:
        """AD-1458: the thread of the notice ``intent_id`` was read at ``at``. The last ``MAX_CONTEXT_READS`` are kept."""
        with self._lock:
            self._context_reads[intent_id] = at
            while len(self._context_reads) > MAX_CONTEXT_READS:
                self._context_reads.popitem(last=False)

    def context_read_at(self, intent_id: str) -> float | None:
        """AD-1458: the time noted for ``intent_id``, or None."""
        with self._lock:
            return self._context_reads.get(intent_id)

    async def check_reply(self, *, thread_id: str, agent_id: str, sovereign_id: str) -> None:
        """AD-1458 (#2316): did the thread get newer posts of others since this reply's context was read?

        ``agent_id`` (the slot's) and ``sovereign_id`` are one agent: a post under either is its own. It reads
        ``CURRENT_CONTEXT_READ`` in the caller's context. ``fresh`` is none and ``stale`` one or more; ``missing`` is a
        thread that is not there, or a Ward Room that is not open; ``unknown`` a reply for whose context nobody noted a
        time. One row goes to the journal, and a stale reply logs one line. That is before the attempt to post, so a row
        does not say that the reply was posted. No ``Exception`` leaves this method, so the check holds no reply back. A
        cancellation does leave it.
        """
        if self._replies is None:
            return
        ward_room, journal = self._replies
        try:
            read_at = CURRENT_CONTEXT_READ.get()
            newer: int | None = 0
            disposition = UNKNOWN
            if read_at is not None:
                newer = await ward_room.count_newer_posts(thread_id, read_at, not_by=(agent_id, sovereign_id))
                disposition = MISSING if newer is None else STALE if newer else FRESH
            now = time.time()
            self._count(EFFECT_REPLY, disposition)
            if newer and read_at is not None:
                logger.info(
                    "AD-1458 reply currency (shadow; the reply is as it was): agent=%s thread=%s took=%.1fs newer_posts=%d",
                    agent_id, thread_id[:8], now - read_at, newer,
                )
            kept = await journal.record_reply_check(
                at=now, agent_id=agent_id, cycle_id=current_cycle_id(), outcome=disposition,
                newer=newer or 0, read_at=read_at,
            )
            if not kept:
                raise RuntimeError("the journal did not confirm the row")
        except Exception as exc:  # the check holds no reply back
            self._contain(
                exc, "AD-1458: a reply check raised %s; the reply is not held back, and no row of this check is confirmed",
            )


@contextmanager
def claim_ledger_scope(monitor: object) -> Iterator[ContextClaimLedger | None]:
    """Hold a fresh ledger for one unit of work, and on every exit end it and put back what the variable held before.

    Without the runtime's monitor (the switch is off) there is nothing to read a ledger, so none is held: yields None.
    An ``Exception`` from the ledger's own ending is logged by type and replaces nothing.
    """
    if type(monitor) is not ClaimCurrencyMonitor or not monitor.watches_records:
        yield None
        return
    ledger = ContextClaimLedger()
    token = CURRENT_CLAIM_LEDGER.set(ledger)
    try:
        yield ledger
    finally:
        try:
            ledger.end()
        except Exception as exc:  # the unit's own outcome stands
            logger.debug("AD-1302 S1: ending a claim ledger raised %s; the outer one is put back", _error_name(exc))
        finally:
            CURRENT_CLAIM_LEDGER.reset(token)


def currency_at(monitor: object, *, effect: str, tool_id: str, agent_id: object) -> None:
    """The claim currency check of one effect point, in shadow: ``check`` for an exact monitor, else nothing."""
    if type(monitor) is ClaimCurrencyMonitor:
        monitor.check(effect=effect, tool_id=tool_id, agent_id=agent_id if type(agent_id) is str else "")


def _reply_monitor(monitor: object) -> ClaimCurrencyMonitor | None:
    """AD-1458 (#2316): the runtime's monitor while it checks replies, else None; a stand-in for it is not one."""
    return monitor if type(monitor) is ClaimCurrencyMonitor and monitor.watches_replies else None


def context_read_now(monitor: object) -> float | None:
    """AD-1458: the time, to be taken before a context is read; None while replies are not checked."""
    return None if _reply_monitor(monitor) is None else time.time()


def note_context_read(monitor: object, intent_id: str, at: float | None) -> None:
    """AD-1458: keep ``at`` for the notice ``intent_id`` while replies are checked. The intent itself is not touched."""
    watching = _reply_monitor(monitor)
    if watching is not None and at is not None:
        watching.note_context_read(intent_id, at)


def context_read_of(monitor: object, intent_id: str) -> float | None:
    """AD-1458: when the thread of the notice ``intent_id`` was read; None when that is not known."""
    watching = _reply_monitor(monitor)
    return None if watching is None else watching.context_read_at(intent_id)


@contextmanager
def context_read_scope(read_at: float | None) -> Iterator[None]:
    """AD-1458: the replies in this block answer a context that was read at ``read_at``; None says that it is not known,
    and hides what an outer context holds. On every exit the value before it is put back."""
    token = CURRENT_CONTEXT_READ.set(read_at)
    try:
        yield
    finally:
        CURRENT_CONTEXT_READ.reset(token)


async def reply_currency_at(monitor: object, *, thread_id: str, agent_id: str, sovereign_id: str) -> None:
    """AD-1458: the check directly before the attempt to post a reply, in shadow; nothing while replies are not checked.

    ``sovereign_id`` is the agent's other id, or its slot's again when it has none."""
    watching = _reply_monitor(monitor)
    if watching is not None:
        await watching.check_reply(thread_id=thread_id, agent_id=agent_id, sovereign_id=sovereign_id)
