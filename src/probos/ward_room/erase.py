"""AD-1445 (#2359): the Captain erases one Ward Room reply or one thread by its whole id.

``ThreadManager.erase_record`` calls ``erase_from_ward_room`` while it holds the prune's lock, so no thread moves from the
live store to an archive file meanwhile. The steps, in order:

1. Read every archive file to its end. A line without a record's shape (``record_of``) refuses the request, and nothing
   has changed.
2. Write one row in ``mod_actions``. The trigger ``mod_actions_erase_takes_the_text`` (``models.py``) takes the live text in
   the same statement, so no other writer's commit falls between the marker and the erase.
3. Write each archive file that holds the text again without it.
4. Empty the write-ahead log, whose older pages still hold the text (``empty_log``, called by ``WardRoomService``).

A failure in step 3 or 4 raises ``EraseIncomplete``: the live text is gone, and the same request does what is left. The
marker holds ids, the time and a set reason, never a text or a hash of one.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sqlite3
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from probos.protocols import ConnectionFactory
from probos.ward_room.lookup import ARCHIVE_GLOB, KIND_POST, KIND_THREAD

logger = logging.getLogger(__name__)

#: The action of the marker's row; the trigger names the same word.
ERASE_ACTION: Final = "erase"
ERASED_BY: Final = "captain"
ERASE_REASON: Final = "erased by the Captain"

ARCHIVE_UNKNOWN: Final = "ward_room_archive_unknown"
ARCHIVE_UNREADABLE: Final = "ward_room_archive_unreadable"
OVERWRITE_OFF: Final = "ward_room_secure_delete_off"
ARCHIVE_LEFT: Final = "ward_room_archive_not_rewritten"
LOG_LEFT: Final = "ward_room_log_not_emptied"

#: Seconds before each new try to replace a file. Windows refuses while a lookup has the file open.
REPLACE_WAITS: Final = (0.1, 0.2, 0.4, 0.8, 1.6, 3.2)
#: Milliseconds the emptying of the log waits for readers of the database.
LOG_WAIT_MS = 5000
#: The end of a draft's name. ``ARCHIVE_GLOB`` does not match it, so no lookup reads a draft.
DRAFT_ENDING: Final = ".erasing"

#: What an erase leaves, as the Captain is told it in the answer.
NOT_COVERED: Final = (
    "Episodes: those that name this record are listed here and are not erased. POST /api/security/forget with an "
    "episode_id erases one. A list that is null could not be made. An episode that only the knowledge store holds is "
    "listed only if that store is open and its copy repeats the id.",
    "Quotes: a post, a title or a note that repeats the text is a record of its own.",
    "Backups of the ship, and the copies of ward_room.db that a full reset keeps.",
    "The journal of model calls, the chat transcripts, the logs, and what a crew member is working on at this moment.",
    "The disk: the space of the old archive file, and what the database freed before this route existed, is given back "
    "and not overwritten.",
    "A screen that is open now keeps the text until it is loaded again.",
)

_LIVE_SQL: Final = {
    KIND_THREAD: (
        "SELECT t.id, t.channel_id, 1, (SELECT COUNT(*) FROM posts WHERE thread_id = t.id), "
        "(SELECT COUNT(*) FROM post_earlier_bodies WHERE post_id IN (SELECT id FROM posts WHERE thread_id = t.id)), "
        "(SELECT COUNT(*) FROM endorsements WHERE target_id = t.id "
        " OR target_id IN (SELECT id FROM posts WHERE thread_id = t.id)) "
        "FROM threads t WHERE t.id = ?"
    ),
    KIND_POST: (
        "SELECT p.thread_id, t.channel_id, 0, p.body != '', "
        "(SELECT COUNT(*) FROM post_earlier_bodies WHERE post_id = p.id), 0 "
        "FROM posts p JOIN threads t ON t.id = p.thread_id WHERE p.id = ?"
    ),
}
_ASKED_BEFORE_SQL: Final = (
    "SELECT channel_id FROM mod_actions WHERE action = ? AND target_type = ? AND target_id = ? LIMIT 1"
)


class EraseRefused(Exception):
    """Nothing was erased. ``where`` names the archive file, and the line if it is one, or is empty."""

    def __init__(self, code: str, where: str = "") -> None:
        super().__init__(f"{code}: {where}" if where else code)
        self.code = code
        self.where = where


class EraseIncomplete(Exception):
    """The live text is gone and something is left. The same request does the rest."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ArchiveCopies:
    """What the archive files hold of one record: ``files`` and ``records`` count its text, the ids come from any copy."""

    files: tuple[Path, ...] = ()
    records: int = 0
    thread_id: str = ""
    channel_id: str = ""


@dataclass(frozen=True)
class EraseReport:
    """What one request removed. The counts are of the moment before the erase; no field holds a text.

    ``thread_id`` is empty when only the marker of an earlier request is left: a marker does not hold a reply's thread.
    """

    marker_id: str
    thread_id: str
    threads: int
    posts: int
    earlier_texts: int
    votes: int
    archive_files: int
    archive_records: int


def _is_id(value: Any) -> bool:
    return type(value) is str and value != ""


def record_of(line: bytes) -> dict[str, Any] | None:
    """One archive line as its record, or None without the shape that the prune writes: an object, its ids, its replies.

    Each id must be a text that is not empty, as the prune writes it (AD-1446). The finder reads by this rule too.
    """
    try:
        record = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if type(record) is not dict or not all(_is_id(record.get(key)) for key in ("thread_id", "channel_id")):
        return None
    posts = record.get("posts")
    if type(posts) is not list or not all(type(post) is dict and _is_id(post.get("id")) for post in posts):
        return None
    return record


def archive_files(root: Path) -> list[Path]:
    """Every monthly archive file of ``root``, oldest first. ``OSError`` when it cannot be listed."""
    return sorted(path for path in root.iterdir() if path.match(ARCHIVE_GLOB))


def _records(path: Path) -> Iterator[tuple[bytes, dict[str, Any]]]:
    """Each line of an archive file and its record. A line without that shape is refused, not skipped: it could hold the text."""
    with open(path, "rb") as handle:
        for number, line in enumerate(handle, 1):
            record = record_of(line)
            if record is None:
                raise EraseRefused(ARCHIVE_UNREADABLE, f"{path.name} line {number}")
            yield line, record


def _names(record: dict[str, Any], kind: str, record_id: str) -> bool:
    if kind == KIND_THREAD:
        return bool(record["thread_id"] == record_id)
    return any(post["id"] == record_id for post in record["posts"])


def _blank(post: dict[str, Any]) -> dict[str, Any]:
    """An archived reply as the trigger leaves a live one: who and when stay, what it said and its source go."""
    kept = {key: value for key, value in post.items() if key != "earlier_bodies"}
    return {
        **kept, "body": "", "origin_ref": None, "deleted": 1, "deleted_by": ERASED_BY, "delete_reason": ERASE_REASON,
    }


def _without(record: dict[str, Any], kind: str, record_id: str) -> dict[str, Any] | None:
    """``record`` without the text: None when all of it goes, and ``record`` itself when it holds none of it."""
    if kind == KIND_THREAD:
        return None if record["thread_id"] == record_id else record
    posts = [_blank(post) if post["id"] == record_id else post for post in record["posts"]]
    return {**record, "posts": posts} if posts != record["posts"] else record


def read_archive(archive_dir: Any, kind: str, record_id: str) -> ArchiveCopies:
    """What the archive holds of one record, every file read to its end. Synchronous; run it off the loop.

    The lookup's limits on files, bytes and the length of a line do not apply. Raises ``EraseRefused`` for a directory
    that is not known, a file that cannot be read and a line without a record's shape (``record_of``).
    """
    if archive_dir is None:
        raise EraseRefused(ARCHIVE_UNKNOWN)
    root = Path(archive_dir)
    if not root.exists():  # nothing was ever pruned
        return ArchiveCopies()
    files: list[Path] = []
    copies = 0
    thread_id = channel_id = ""
    where = root.name
    try:
        paths = archive_files(root)
        for path in paths:
            where, before = path.name, copies
            for _line, record in _records(path):
                if _names(record, kind, record_id):
                    thread_id, channel_id = record["thread_id"], record["channel_id"]
                    copies += _without(record, kind, record_id) is not record
            if copies > before:
                files.append(path)
    except OSError as exc:
        raise EraseRefused(ARCHIVE_UNREADABLE, where) from exc
    return ArchiveCopies(tuple(files), copies, thread_id, channel_id)


def rewrite_archive(path: Path, kind: str, record_id: str, *, pause: Callable[[float], None] = time.sleep) -> None:
    """Write one archive file again without the text of the record, and replace the old one. Run it off the loop.

    A replace that is refused is tried again after each of ``REPLACE_WAITS``; then the refusal is raised and the old file
    is still whole.
    """
    draft = path.with_name(path.name + DRAFT_ENDING)
    try:
        with open(draft, "wb") as target:
            for line, record in _records(path):
                kept = _without(record, kind, record_id)
                if kept is record:
                    target.write(line)
                elif kept is not None:
                    target.write((json.dumps(kept) + "\n").encode("ascii"))
            target.flush()
            os.fsync(target.fileno())  # on disk before it takes the old file's place
        for wait in (*REPLACE_WAITS, None):
            try:
                os.replace(draft, path)
                return
            except PermissionError:  # Windows, while a lookup reads the file
                if wait is None:
                    raise
                pause(wait)
    finally:
        draft.unlink(missing_ok=True)


async def _one(db: Any, sql: str, *params: Any) -> Any:
    async with db.execute(sql, params) as cursor:
        return await cursor.fetchone()


async def erase_from_ward_room(db: Any, archive_dir: Any, kind: str, record_id: str) -> EraseReport | None:
    """Steps 1 to 3 for one reply (``KIND_POST``) or one thread (``KIND_THREAD``). None: no store ever held that id.

    The caller holds the prune's lock. Raises ``EraseRefused`` before anything changes and ``EraseIncomplete`` after.
    """
    loop = asyncio.get_running_loop()
    copies = await loop.run_in_executor(None, read_archive, archive_dir, kind, record_id)
    live = await _one(db, _LIVE_SQL[kind], record_id)
    asked = await _one(db, _ASKED_BEFORE_SQL, ERASE_ACTION, kind, record_id)
    if live is None and not copies.thread_id and asked is None:
        return None
    overwrites = await _one(db, "PRAGMA secure_delete")
    if overwrites is None or overwrites[0] != 1:
        raise EraseRefused(OVERWRITE_OFF)
    if live is None:
        live = (copies.thread_id, copies.channel_id or (asked[0] if asked is not None else ""), 0, 0, 0, 0)
    thread_id, channel_id, threads, posts, earlier_texts, votes = live
    marker_id = str(uuid.uuid4())
    try:
        await db.execute(
            "INSERT INTO mod_actions (id, channel_id, target_id, target_type, action, reason, moderator_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (marker_id, channel_id, record_id, kind, ERASE_ACTION, ERASE_REASON, ERASED_BY, time.time()),
        )
    finally:
        await db.commit()  # as the prune does: never a rollback under another writer of this connection
    try:
        for path in copies.files:
            await loop.run_in_executor(None, rewrite_archive, path, kind, record_id)
    except (OSError, EraseRefused) as exc:
        logger.error(
            "AD-1445: %s %s is erased from the live Ward Room, but an archive file could not be written again (%s); "
            "the same request does the rest", kind, record_id, exc,
        )
        raise EraseIncomplete(ARCHIVE_LEFT) from exc
    return EraseReport(
        marker_id=marker_id,
        thread_id=thread_id,
        threads=int(threads),
        posts=int(posts),
        earlier_texts=int(earlier_texts),
        votes=int(votes),
        archive_files=len(copies.files),
        archive_records=copies.records,
    )


async def empty_log(factory: ConnectionFactory, db_path: str) -> None:
    """Step 4: move the write-ahead log into the database and empty it. Raises ``EraseIncomplete`` when it could not.

    It has a connection of its own, which waits for readers. The shared one is refused at once while a read on it is open.
    """
    row: Any = None
    try:
        db = await factory.connect(db_path)
        try:
            await db.execute(f"PRAGMA busy_timeout={LOG_WAIT_MS}")
            row = await _one(db, "PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            await db.close()
    except sqlite3.Error as exc:
        logger.error("AD-1445: the Ward Room's write-ahead log could not be emptied", exc_info=True)
        raise EraseIncomplete(LOG_LEFT) from exc
    if row is None or row[0] != 0:
        logger.error("AD-1445: a reader held the Ward Room's write-ahead log, so it was not emptied")
        raise EraseIncomplete(LOG_LEFT)
