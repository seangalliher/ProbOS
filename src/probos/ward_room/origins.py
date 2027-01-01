"""AD-1443 (#2320): where the claim in a Ward Room reply comes from.

A reply can name one source: ``post:<id>`` (a reply, or a thread by its opening post), ``record:<path>`` with an
optional ``@<revision>`` (Ship's Records, the form of AD-1145) or ``event:<id>`` (the EventLog, AD-1447). This module
holds the forms, the tag a crew member puts into its ``[REPLY]`` block, the readers of records and events and the note
that teaches the tag. Whether a reader may see a source is decided by ``ward_room/lookup.py``, which asks the same
question when a reply is written and when it is read.

An event is read by the governed read of ``tools/event_log_query_tool.py``, for the caller that the agent's own
``event_log_query`` would see. Nothing here decides who may read the EventLog.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final, Protocol

if TYPE_CHECKING:
    from probos.tools.event_log_access import EventLogCaller, EventLogReadResult

logger = logging.getLogger(__name__)

#: The longest reference taken.
MAX_ORIGIN_CHARS: Final = 300
ORIGIN_POST: Final = "post"
ORIGIN_RECORD: Final = "record"
ORIGIN_EVENT: Final = "event"  # AD-1447

ORIGIN_NONE: Final = "none"  # no source was given
ORIGIN_SHOWN: Final = "shown"
ORIGIN_UNSEEN: Final = "unseen"  # one was given, and this reader sees none: hidden and gone are one state

#: One text for a hidden, a missing and a malformed source, so that a refusal tells nothing about what exists.
ORIGIN_REFUSED: Final = (
    "origin_ref names no post, record or event that this author can read; give post:<id>, record:<path> or event:<id>"
)
#: COMPOSE's note, while ``ward_room.reply_source_enabled`` is on.
REPLY_SOURCE_NOTE: Final = (
    "**Name your source.** If the claim in your reply comes from one post, thread, Ship's Records entry or event of the "
    "event log, put one line inside the [REPLY] block that names it: [SOURCE post:<id>] with the id of that post or "
    "thread (at least its first 8 characters), [SOURCE record:<path>] with the path, which ends in .md, or "
    "[SOURCE event:<id>] with the number that event_log_query gave you as the event's id. A reply without that line is "
    "shown as having no source, which is the honest answer when there is none."
)

_RECORD_RE = re.compile(r"record:\s*(?P<path>.+\.md)(?:@(?P<revision>[1-9][0-9]{0,9}))?", re.IGNORECASE)
#: AD-1447: an EventLog id as the log gives it. Eighteen digits stay below the largest id that SQLite can hold.
_EVENT_RE = re.compile(r"event:\s*(?P<id>[1-9][0-9]{0,17})", re.IGNORECASE)
_TAG_KINDS: Final = (ORIGIN_POST, ORIGIN_RECORD, ORIGIN_EVENT)
#: Only these forms are taken, so ``[source needed]`` stays in the text. Models wrap tags in backticks and asterisks
#: (BF-120), so those go with it.
_SOURCE_TAG_RE = re.compile(
    r"[`*]{0,3}\[SOURCE\s+((?:" + "|".join(_TAG_KINDS) + r"):[^\]\n]+)\][`*]{0,3}", re.IGNORECASE,
)


@dataclass(frozen=True)
class AskedOrigin:
    """A reference as it was given: its kind, the id or path, and the revision if one was named."""

    kind: str
    key: str
    revision: int | None = None


@dataclass(frozen=True)
class RecordOrigin:
    """A record as one reader may read it now."""

    path: str
    revision: int
    text: str


@dataclass(frozen=True)
class EventOrigin:
    """AD-1447: an event as one reader may read it now: ``name`` is its category and event, ``text`` detail and data."""

    name: str
    agent_id: str
    written_at: float
    text: str


@dataclass(frozen=True)
class OriginView:
    """What one reader sees of a reply's source. Only ``ORIGIN_SHOWN`` carries anything beside its state.

    ``ref`` is the reference with the whole id or the revision, as a reply stores it. ``cite`` is the id the reader may
    now cite in a post of its own, or "" for a record or an event (the content firewall asks about neither).
    """

    state: str
    ref: str = ""
    place: str = ""
    text: str = ""
    cite: str = ""


class RecordOriginReader(Protocol):
    """Reads what a reply can name outside the Ward Room, for one Ward Room id: one record, or one event (AD-1447).

    Each answers None when that id may not read it or it is not there.
    """

    async def read(self, reader_id: str, path: str) -> RecordOrigin | None: ...

    async def read_event(self, reader_id: str, event_id: int) -> EventOrigin | None: ...


def parse_origin(raw: object) -> AskedOrigin | None:
    """The reference ``raw`` names, or None when it has none of the forms. It does not say whether the source exists."""
    if type(raw) is not str:
        return None
    text = raw.strip()
    if not text or len(text) > MAX_ORIGIN_CHARS or not text.isprintable():
        return None
    record = _RECORD_RE.fullmatch(text)
    if record is not None:
        revision = record["revision"]
        return AskedOrigin(ORIGIN_RECORD, record["path"], int(revision) if revision else None)
    event = _EVENT_RE.fullmatch(text)
    if event is not None:
        return AskedOrigin(ORIGIN_EVENT, event["id"])
    kind, _, key = text.partition(":")
    if kind.lower() == ORIGIN_POST and key.strip():
        return AskedOrigin(ORIGIN_POST, key.strip())
    return None


def take_source(body: str) -> tuple[str, str | None]:
    """``body`` without its source tags, and the reference of the first one. A body without a tag comes back as it is."""
    found = _SOURCE_TAG_RE.search(body)
    if found is None:
        return body, None
    return _SOURCE_TAG_RE.sub("", body).strip(), found.group(1).strip()


def reply_source_enabled(runtime: Any) -> bool:
    """Whether COMPOSE teaches the source tag. Only a literal True counts; no runtime or setting is off."""
    config = getattr(getattr(runtime, "config", None), "ward_room", None)
    return getattr(config, "reply_source_enabled", False) is True


def _shown_fields(row: dict[str, Any]) -> EventOrigin:
    """AD-1447: what a reply's reader is shown of a row of the governed read."""
    texts = [row["detail"]] if row["detail"] else []
    if row["data"] is not None:
        texts.append(json.dumps(row["data"], ensure_ascii=False))
    return EventOrigin(
        name=f"{row['category']}/{row['event']}",
        agent_id=row["agent_id"] or "",
        written_at=datetime.fromisoformat(row["timestamp"]).timestamp(),
        text=" ".join(texts) or "(the event has no text)",
    )


class EventOrigins:
    """AD-1447 (#2320): one event of the EventLog for a Ward Room id.

    ``caller_of`` says who that id is to the EventLog, or None for one that is no agent. ``read`` is
    ``GovernedEventLogRead.read_event``: it applies the access rule and gives no event without a committed audit row.
    """

    def __init__(
        self,
        *,
        read: Callable[..., Awaitable[EventLogReadResult]],
        caller_of: Callable[[str], EventLogCaller | None],
    ) -> None:
        self._read = read
        self._caller_of = caller_of

    async def read_event(self, reader_id: str, event_id: int) -> EventOrigin | None:
        """The event as ``reader_id`` may read it. An exception is logged by its type alone and reads as no event."""
        try:
            caller = self._caller_of(reader_id)
            if caller is None:
                return None
            result = await self._read(event_id, caller=caller)
            row: Any = result.output["event"] if result.output is not None else None
            return _shown_fields(row) if row is not None else None
        except Exception as exc:
            logger.warning(
                "AD-1447: the event %s could not be read as a source for %s (%s)",
                event_id, reader_id, type(exc).__name__,
            )
            return None


class RecordOrigins:
    """``RecordOriginReader`` over Ship's Records: the store's own rules, for the reader that BF-679 gives an id.

    AD-1447: ``events`` reads the other kind. A vessel can have either without the other: ``records`` or ``events`` is
    then None, and nothing of that kind is there.
    """

    def __init__(
        self, *, records: Any, reader_of: Callable[[str], tuple[str, str]], events: EventOrigins | None = None,
    ) -> None:
        self._records = records
        self._reader_of = reader_of
        self._events = events

    async def read_event(self, reader_id: str, event_id: int) -> EventOrigin | None:
        """AD-1447: the event as ``reader_id`` may read it, or None."""
        return await self._events.read_event(reader_id, event_id) if self._events is not None else None

    async def read(self, reader_id: str, path: str) -> RecordOrigin | None:
        """The record at ``path`` as ``reader_id`` may read it. A failure is logged and reads as no record."""
        from probos.knowledge.records_store import REVISION_PRESENT
        from probos.tools.read_record_tool import record_path_accepted

        if self._records is None or not record_path_accepted(path):
            return None
        try:
            name, department = self._reader_of(reader_id)
            if name == "captain":  # an author id is a claim, and that name reads every record: it is read as nobody
                name, department = "", ""
            current = self._records.current_revision(
                path, reader_id=name,
                reader_department=department, scope="fleet",
            )
            if current.state != REVISION_PRESENT or current.revision is None:
                return None
            entry = await self._records.read_entry(path, name, department)
        except Exception:
            logger.warning("AD-1443: the record %s could not be read as a source for %s", path, reader_id, exc_info=True)
            return None
        if entry is None:
            return None
        return RecordOrigin(path=path, revision=current.revision, text=str(entry["content"]))
