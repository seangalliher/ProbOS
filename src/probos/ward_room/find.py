"""AD-1446 (#2359): the Captain finds Ward Room records by a text, to get the ids that his erase takes.

A read. The live store is asked over a connection of its own that refuses writes, then every archive file is read to its
end, line by line, as the erase reads it (``erase.record_of``). No bound stops the search. Only the lists in the answer
are cut, and the whole numbers stand beside them. The live store comes first: the prune writes a thread to a file before
it deletes the row, so a thread that moves meanwhile is found in one or both.

A record that is found in several places is listed once, with the places: one erase of its id reaches all of them. What
could not be read is counted and named, never passed over. Nothing here logs, and the text is not a part of any SQL
statement.
"""

from __future__ import annotations

import asyncio
import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from probos.protocols import ConnectionFactory
from probos.ward_room.erase import ARCHIVE_UNKNOWN, archive_files, record_of
from probos.ward_room.lookup import KIND_POST, KIND_THREAD, SOURCE_LIVE

#: Characters of the text that are not white space, at least; with fewer it would list most of the room.
MIN_TEXT_CHARS: Final = 3
MAX_TEXT_CHARS: Final = 120
#: Records in one answer. All are counted.
MAX_RECORDS_LISTED = 50
#: Places in one answer that could not be read. All are counted.
MAX_UNREAD_LISTED: Final = 20
#: Characters of a record in its excerpt, and how many of them stand before the text that was found.
EXCERPT_CHARS: Final = 200
EXCERPT_LEAD: Final = 40

IN_TITLE: Final = "title"
IN_TEXT: Final = "text"
IN_EARLIER: Final = "earlier text"

#: What the Captain is told with every answer.
FIND_NOTES: Final = (
    "Nothing was erased. To erase a record, send its id as post_id (kind post) or as thread_id (kind thread) to "
    "POST /api/security/forget/ward-room. That reaches every place listed for it. A thread goes with its replies.",
    "Searched: the titles and texts of threads and replies, and what a reply said before its edits, live and in every "
    "archive file. When found is more than listed, the list is cut: use a longer text, or erase and search again.",
    "Not searched: episodes, the journal of model calls, the chat transcripts, the logs and the backups.",
    "When complete is false, the places in not_read were not searched, and nothing is known about them. An erase can be "
    "refused because of them until they are set right by hand.",
)

_LIVE_SQL: Final = (
    (KIND_THREAD, (IN_TITLE, IN_TEXT), (
        "SELECT t.id, t.id, COALESCE(c.name, t.channel_name), COALESCE(NULLIF(t.author_callsign, ''), t.author_id), "
        "t.created_at, t.title, t.body "
        "FROM threads t LEFT JOIN channels c ON c.id = t.channel_id ORDER BY t.created_at DESC, t.id"
    )),
    (KIND_POST, (IN_TEXT,), (
        "SELECT p.id, p.thread_id, COALESCE(c.name, t.channel_name), COALESCE(NULLIF(p.author_callsign, ''), p.author_id), "
        "p.created_at, p.body "
        "FROM posts p LEFT JOIN threads t ON t.id = p.thread_id LEFT JOIN channels c ON c.id = t.channel_id "
        "ORDER BY p.created_at DESC, p.id"
    )),
    (KIND_POST, (IN_EARLIER,), (
        "SELECT e.post_id, p.thread_id, COALESCE(c.name, t.channel_name), "
        "COALESCE(NULLIF(p.author_callsign, ''), p.author_id), p.created_at, e.body "
        "FROM post_earlier_bodies e LEFT JOIN posts p ON p.id = e.post_id "
        "LEFT JOIN threads t ON t.id = p.thread_id LEFT JOIN channels c ON c.id = t.channel_id ORDER BY e.id DESC"
    )),
)


@dataclass
class FoundRecord:
    """One reply or thread that holds the text: the id its erase takes, and every place that holds the text in it."""

    kind: str
    record_id: str
    thread_id: str
    channel: str
    author: str
    written_at: float | None
    excerpt: str
    found_in: list[str] = field(default_factory=list)
    places: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FindReport:
    """One search. ``found`` and ``unread`` count everything; ``records`` and ``unread_places`` are cut to a length."""

    records: tuple[FoundRecord, ...]
    found: int
    archive_files: int
    unread: int
    unread_places: tuple[str, ...]


def find_pattern(text: str) -> re.Pattern[str]:
    """``text`` as one phrase, without letter case, any white space for any other. ValueError: too short or too long."""
    words = text.split()
    visible = sum(len(word) for word in words)
    if visible < MIN_TEXT_CHARS or len(text) > MAX_TEXT_CHARS:
        raise ValueError(
            f"text must have {MIN_TEXT_CHARS} characters that are not white space, and {MAX_TEXT_CHARS} at most in all"
        )
    return re.compile(r"\s+".join(re.escape(word) for word in words), re.IGNORECASE)


def _shown(value: Any) -> str:
    """A stored text as an answer can hold it. Half of a surrogate pair, which only a hand edit writes, becomes ``?``."""
    return value.encode("utf-8", "replace").decode("utf-8") if type(value) is str else ""


def _time(value: Any) -> float | None:
    return value if type(value) is float and math.isfinite(value) else None


def _excerpt(text: str, match: re.Match[str]) -> str:
    """A part of ``text`` around the match, with ``...`` where it is cut."""
    start = max(0, match.start() - EXCERPT_LEAD)
    end = min(len(text), start + EXCERPT_CHARS)
    return _shown(f"{'...' if start else ''}{text[start:end]}{'...' if end < len(text) else ''}")


class _Search:
    """One search as it goes: what it found so far, and what it could not read."""

    def __init__(self, pattern: re.Pattern[str]) -> None:
        self._pattern = pattern
        self._found: set[tuple[str, str]] = set()
        self._listed: dict[tuple[str, str], FoundRecord] = {}
        self._unread = 0
        self._unread_places: list[str] = []
        self.files = 0

    def look(self, place: str, kind: str, row: Sequence[Any], texts: Iterable[tuple[str, Any]]) -> bool:
        """Look into the ``texts`` of one record. False: one of them is no text, so it could not be searched.

        ``row`` is the record's id, its thread's id, its channel, its author and its time.
        """
        whole = True
        for part, value in texts:
            if type(value) is not str:
                whole = False
                continue
            match = self._pattern.search(value)
            if match is None:
                continue
            record_id, thread_id, channel, author, written_at = row
            key = (kind, record_id)
            self._found.add(key)
            record = self._listed.get(key)
            if record is None:
                if len(self._listed) >= MAX_RECORDS_LISTED:
                    continue
                record = self._listed[key] = FoundRecord(
                    kind, _shown(record_id), _shown(thread_id), _shown(channel), _shown(author), _time(written_at),
                    _excerpt(value, match),
                )
            if part not in record.found_in:
                record.found_in.append(part)
            if place not in record.places:
                record.places.append(place)
        return whole

    def not_read(self, place: str) -> None:
        self._unread += 1
        if len(self._unread_places) < MAX_UNREAD_LISTED:
            self._unread_places.append(place)

    def report(self) -> FindReport:
        return FindReport(
            records=tuple(self._listed.values()),
            found=len(self._found),
            archive_files=self.files,
            unread=self._unread,
            unread_places=tuple(self._unread_places),
        )


def _body_of(earlier: Any) -> Any:
    return earlier.get("body") if type(earlier) is dict else None


def _look_at_archived(search: _Search, place: str, record: dict[str, Any]) -> bool:
    """One archived thread and its replies. False when a field that should hold a text does not."""
    thread_id = record["thread_id"]
    channel = record.get("channel_name") or record["channel_id"]
    row = (thread_id, thread_id, channel, record.get("author_callsign") or record.get("author_id"), record.get("created_at"))
    whole = search.look(place, KIND_THREAD, row, ((IN_TITLE, record.get("title")), (IN_TEXT, record.get("body"))))
    for post in record["posts"]:
        kept = post.get("earlier_bodies", [])  # a reply that was never edited has no such key
        earlier = kept if type(kept) is list else [None]
        texts = [(IN_TEXT, post.get("body")), *((IN_EARLIER, _body_of(one)) for one in earlier)]
        author = post.get("author_callsign") or post.get("author_id")
        if not search.look(place, KIND_POST, (post["id"], thread_id, channel, author, post.get("created_at")), texts):
            whole = False
    return whole


def _read_archive(search: _Search, archive_dir: Any) -> None:
    """Every archive file, newest month first. What cannot be read is noted, and the next one is read."""
    if archive_dir is None:
        search.not_read(ARCHIVE_UNKNOWN)
        return
    root = Path(archive_dir)
    try:
        paths = archive_files(root) if root.exists() else []  # no directory: nothing was ever pruned
    except OSError:
        search.not_read(root.name)
        return
    for path in reversed(paths):
        search.files += 1
        try:
            with open(path, "rb") as handle:
                for number, line in enumerate(handle, 1):
                    record = record_of(line)
                    if record is None or not _look_at_archived(search, path.name, record):
                        search.not_read(f"{path.name} line {number}")
        except OSError:
            search.not_read(path.name)


async def find_in_ward_room(factory: ConnectionFactory, db_path: str, archive_dir: Any, text: str) -> FindReport:
    """Every reply and thread that holds ``text``, live and in every archive file. Reads only.

    ValueError for a text that ``find_pattern`` refuses. An error of the database is raised as it is.
    """
    search = _Search(find_pattern(text))
    db = await factory.connect(db_path)
    try:
        await db.execute("PRAGMA query_only=ON")
        for kind, parts, sql in _LIVE_SQL:
            async with db.execute(sql) as cursor:
                async for row in cursor:
                    search.look(SOURCE_LIVE, kind, row[:5], zip(parts, row[5:]))
    finally:
        await db.close()
    await asyncio.to_thread(_read_archive, search, archive_dir)
    return search.report()
