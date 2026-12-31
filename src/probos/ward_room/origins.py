"""AD-1443 (#2320): where the claim in a Ward Room reply comes from.

A reply can name one source: ``post:<id>`` (a reply, or a thread by its opening post) or ``record:<path>`` with an
optional ``@<revision>`` (Ship's Records, the form of AD-1145). This module holds the forms, the tag a crew member puts
into its ``[REPLY]`` block, the reader of records and the note that teaches the tag. Whether a reader may see a source is
decided by ``ward_room/lookup.py``, which asks the same question when a reply is written and when it is read.

An event is no source yet: no governed read gives one event by its id.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final, Protocol

logger = logging.getLogger(__name__)

#: The longest reference taken.
MAX_ORIGIN_CHARS: Final = 300
ORIGIN_POST: Final = "post"
ORIGIN_RECORD: Final = "record"

ORIGIN_NONE: Final = "none"  # no source was given
ORIGIN_SHOWN: Final = "shown"
ORIGIN_UNSEEN: Final = "unseen"  # one was given, and this reader sees none: hidden and gone are one state

#: One text for a hidden, a missing and a malformed source, so that a refusal tells nothing about what exists.
ORIGIN_REFUSED: Final = (
    "origin_ref names no post or record that this author can read; give post:<id> or record:<path>"
)
#: COMPOSE's note, while ``ward_room.reply_source_enabled`` is on.
REPLY_SOURCE_NOTE: Final = (
    "**Name your source.** If the claim in your reply comes from one post, thread or Ship's Records entry, put one line "
    "inside the [REPLY] block that names it: [SOURCE post:<id>] with the id of that post or thread (at least its first 8 "
    "characters), or [SOURCE record:<path>] with the path, which ends in .md. A reply without that line is shown as "
    "having no source, which is the honest answer when there is none."
)

_RECORD_RE = re.compile(r"record:\s*(?P<path>.+\.md)(?:@(?P<revision>[1-9][0-9]{0,9}))?", re.IGNORECASE)
#: Only the two forms are taken, so ``[source needed]`` and a tag for an event stay in the text. Models wrap tags in
#: backticks and asterisks (BF-120), so those go with it.
_SOURCE_TAG_RE = re.compile(r"[`*]{0,3}\[SOURCE\s+((?:post|record):[^\]\n]+)\][`*]{0,3}", re.IGNORECASE)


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
class OriginView:
    """What one reader sees of a reply's source. Only ``ORIGIN_SHOWN`` carries anything beside its state.

    ``ref`` is the reference with the whole id or the revision, as a reply stores it. ``cite`` is the id the reader may
    now cite in a post of its own, or "" for a record.
    """

    state: str
    ref: str = ""
    place: str = ""
    text: str = ""
    cite: str = ""


class RecordOriginReader(Protocol):
    """Reads one record for one Ward Room id, or answers None when that id may not read it or it is not there."""

    async def read(self, reader_id: str, path: str) -> RecordOrigin | None: ...


def parse_origin(raw: object) -> AskedOrigin | None:
    """The reference ``raw`` names, or None when it has neither form. It does not say whether the source exists."""
    if type(raw) is not str:
        return None
    text = raw.strip()
    if not text or len(text) > MAX_ORIGIN_CHARS or not text.isprintable():
        return None
    record = _RECORD_RE.fullmatch(text)
    if record is not None:
        revision = record["revision"]
        return AskedOrigin(ORIGIN_RECORD, record["path"], int(revision) if revision else None)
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


class RecordOrigins:
    """``RecordOriginReader`` over Ship's Records: the store's own rules, for the reader that BF-679 gives an id."""

    def __init__(self, *, records: Any, reader_of: Callable[[str], tuple[str, str]]) -> None:
        self._records = records
        self._reader_of = reader_of

    async def read(self, reader_id: str, path: str) -> RecordOrigin | None:
        """The record at ``path`` as ``reader_id`` may read it. A failure is logged and reads as no record."""
        from probos.knowledge.records_store import REVISION_PRESENT
        from probos.tools.read_record_tool import record_path_accepted

        if not record_path_accepted(path):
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
