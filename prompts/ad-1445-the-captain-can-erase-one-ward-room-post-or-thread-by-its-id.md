# AD-1445: the Captain can erase one Ward Room post or thread by its id, live and in every archive file

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect`, 2026-12-31, after round 1 of the review and the first chain run (Claude Code, Opus 5.6)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31, after round 2 of the review: words only, no code, test or mutant. "This revision" below means the one after round 1.
**Status:** written by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. The first chain run bore out the first text's 33 cases and 29 mutants, and failed in one existing test (now T-7). What this revision adds (T-7, 4 cases, M30 to M32, new red cases for M1, M16, M21 and M28, new texts for M24 and M29) has not run. Section 4 is the orchestrator's to run. **Owning issue:** #2359. **This change does not end it:** it is slice 1; the text finder is slice 2 (section 2.9).
**Dependencies:** AD-1442 (#2336), AD-1443 (#2320) and AD-1444 (#2316), whose merges must be in the base. **Read at:** commit `e5c511c4e8b916926fbbc06e7ca55d382f36ea54`, tree `b8baf13dd9881345fb23753cc2bcc8f412d1a463` (2026-12-31). **The builder records the tree id of the base it finds first.** That base is allowed if every existing path of C1 is the same there as at the commit above and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1445, given by the orchestrator (`scripts/ad_ceiling.py`, ceiling AD-1444). A target that AD-754 never had, so an AD.
**Kind:** one slice. One new source module, five changed source files, one new test file, six changed test files, no setting, no generated document. **Size:** 12 edit blocks in `src/`, 7 in `tests/`, 2 tracker blocks, 2 new files (one with 21 test functions, 37 cases).

Design: holds: the marker's row and the erase of the live text are one SQL statement, every later step can be done again, and the same request repeated does what a failed step left, once the cause is gone.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

The Captain's right to erase (AD-754, `POST /api/security/forget`) reaches episodes, their archive and their attachments. It does not reach the Ward Room: not a post or a thread in `ward_room.db`, and not the monthly archive files that the prune writes and the lookup reads back.

So a text can come back. `probos rebuild-episodic` makes episodes of the Ward Room's threads and of its posts that are not marked deleted. Forget an episode, run the rebuild, and its text is an episode again. No code marks a post deleted, and no code removes one post.

`/forget` also has no guard dependency, while the two archive routes beside it have one.

## 2. Decisions

### 2.1 The route

`POST /api/security/forget/ward-room` takes exactly one whole `post_id` or `thread_id`, in the form that the Ward Room gives its ids. A shortened id, a list, a text, a second id and any other field are refused (422). It takes no reason, because a reason is free text and could repeat what is erased.

**A name given twice is refused (422, `repeated_member_in_body`).** `{"post_id": a, "post_id": b}` is legal to the framework's parser, which keeps the last value and says nothing, so the request's model never sees the first id. A dependency of this route alone, `_refuse_a_repeated_member`, reads the body that the framework has already cached and looks at the pairs. It reads the text once more, because the parsed body no longer has them; nothing is read from the network again. A name written with an escape counts as the same name. **Rejected:** the check inside `_refuse_non_finite_numbers` (it would change the two archive routes); a search in the raw text for the name (an escape passes it).

**An opening post is part of its thread's row,** so it is erased with its thread. A thread's id given as `post_id` is not found (404), and the answer says so.

**The guard.** The new route and `/forget` both depend on `require_crew_scope`. Without a configured token that dependency returns at once (`routers/auth.py`, `if not expected:`), and the tests of `/forget` that configure none stay as they are. **One case does change:** with no token configured and a keyring that cannot be read, `/forget` now answers 403 like the routes beside it (BF-908). Two existing tests send `/forget` without the token that their ship has; they now send it (T-6, T-7). Section 7 lists every test file that calls the route.

### 2.2 No setting

The issue wants none, and I found no reason for one. No code of the ship calls the route by itself, and each call is meant as the Captain's act (section 14 says what was not traced). A setting that is off would only make him restart the ship before he can use his right.

### 2.3 The order of the steps

| Step | What it does | If it fails |
|---|---|---|
| 1 | Read every archive file to its end | Refused (409). Nothing has changed |
| 2 | One row in `mod_actions`; its trigger takes the live text in the same statement | A plain 500, as for any error of the database. The statement is all or nothing. Whether a commit that failed holds is not known; the same request finds out |
| 3 | Write each archive file that holds the text again without it, through a draft, `fsync` and replace | 503. The live text is gone; the same request does the rest |
| 4 | Empty the write-ahead log | 503. The same request does the rest |

After step 4 the service counts its statistics again. A failure there is a plain 500 although the erase is done (section 2.10, F7).

**The live store comes before the archive files, unlike the order that the issue suggests.** Step 1 already finds an archive file that cannot be read and a line without the shape of section 2.5. It only reads, so it does not foresee a later failure: a draft that cannot be written, or a file that cannot be replaced, shows in step 3, after the live erase. After step 2 the marker is there, so a repeated request knows the id even when the thread's row is gone. The other order would lose that: an archived thread whose marker then failed would answer "not found" to the retry and leave no marker.

The prune's lock is held for steps 1 to 3, so no pass moves a thread from the live store to a file meanwhile. A cancel waits for the work at hand, as the prune's does.

### 2.4 Why a trigger takes the text

AD-1443's trigger copies the old text on any change of `posts.body`, so blanking a body copies the erased text into `post_earlier_bodies`. The copies must go after the update. All writers of this store share one connection and its commits, so another writer's commit could fall between two statements of the erase.

The new trigger `mod_actions_erase_takes_the_text` makes it one statement, as BF-1180 and AD-1443 do for the same reason. Inside a trigger the statements run in the order they are written: blank the body, then delete the copies. There is no marker without an erase and no erase without a marker. It fires only on a row whose action is `erase`.

**A reply** keeps its row: empty body, no `origin_ref`, `deleted` 1, `deleted_by` `captain`, and a set reason. Its id, author, times and votes stay, so the thread stays whole. **A thread's** row is deleted; the triggers of BF-1180 and AD-1443 take its replies, votes and earlier texts.

### 2.5 The archive files

- Every file is read, and a line may have any length: the lookup's limits of 12 files, 256 MiB and 4 MiB a line are not used.
- Every copy of a thread is handled. A reply is blanked in each copy as in the live store. A thread's lines are dropped. All other lines are written back as the same bytes.
- **A line without the shape of a record refuses the request,** and the answer names the file and the line. It could hold the text. The Captain then repairs or removes that line by hand. The shape is: JSON, one object, a text as `thread_id` and as `channel_id`, and a list of replies that each have a text as `id`. An empty text passes (section 2.10, F5).
- **A file that a lookup holds open** cannot be replaced on Windows. The replace is tried again after 0.1, 0.2, 0.4, 0.8, 1.6 and 3.2 seconds, then the answer is 503. A shared lock would make each lookup wait for a prune of the whole backlog; rejected.
- The draft's name does not match the lookup's pattern. A draft that a crash left behind holds only lines that its file holds too, and the next erase that writes that file writes over it.

### 2.6 Freed bytes, and the write-ahead log

`PRAGMA secure_delete=ON` is set when the Ward Room opens. **It is verified at each erase, not at the start.** The archives refuse to open without it. A Ward Room that does not open would silence the crew for a pragma that only an erase needs, so here the erase is refused (409) and the ship runs.

**The pragma is not enough, and the issue does not say so.** The database runs with a write-ahead log, and the log's older pages still hold the text after the commit. So step 4 moves the log into the database and empties it. It uses a connection of its own, which waits up to 5 seconds for readers; the shared one would answer "locked" at once while any read on it is open.

### 2.7 What the Captain is told, and where

In the answer to his request:

- `live`: threads, posts, earlier texts and votes removed, counted just before step 2. A reply that arrives in between is erased and not counted.
- `archive`: the files written again and the thread records changed or dropped.
- `episodes`: the ids of the episodes that name the reply, and of those that name its thread. They are not erased; `/forget` does that, one id at a time. This step reads every episode, so it can take a while on a full memory.
- `not_covered`: six lines, the constant `NOT_COVERED` in S-1.

Repeating a request is allowed. Each accepted request leaves one marker, and its counts say what was still there.

**A list that could not be made is `null`, never a short or an empty list.** There are two cases:

- **`episodes` is `null`** when a read failed, or when the ship has no episodic memory. The erase is done; the lists are missing. Without the memory nobody can say what it and its archive hold, so the knowledge store's copies alone would be a part that looks like the whole. **Rejected:** listing those copies then. A copy is written without the episode's anchors, which is where an episode names its thread and its reply, so that list would be empty for nearly every record.
- **`naming_the_thread` is `null`** when a reply's request is repeated and nothing says any more which thread the reply was in: no live row and no archived copy is left, only the reply's marker, which holds no thread id. The list of the reply is still made. Two ordinary ways lead there:
  - **The thread was erased by a request of its own.** That request can be repeated, and its answer has the list.
  - **Retention removed the thread while `WardRoomConfig.archive_enabled` was false** (it is true by default), so no archive file has it. No store and no marker knows the thread then, and a request for it answers 404 before any episode is read. This change has no other way to that list: only an earlier answer, from while the thread was still held, can have it. No route lists episodes by a thread's id (section 14), and slice 2 finds Ward Room records, not episodes. The episodes stay, and `/forget` takes each by its own id.

  **Ranking:** (1) this; (2) the thread's id in the marker's `reason`, with a set text in the trigger instead: no schema change, but the column would hold two meanings, for a list that is missing only when a request is repeated; (3) a new column: `CREATE TABLE IF NOT EXISTS` does not add one to an existing ship, so it needs a migration at start too.

**One limit stays, and the answer says it:** an episode that only the knowledge store holds is listed only if that store is open and the copy repeats the id in a field that it has.

### 2.8 What a source that was erased looks like (where I differ from the issue)

AD-1443's reader gives `unseen` for a source that is gone. **That holds for an erased thread. It does not hold for an erased reply:** its row stays, and `_post_origin` shows a deleted reply as a source with the text `[deleted]`, its author and its time. That is AD-1443's own answer for a deleted post, it shows no erased text, and it is what a lookup of that reply shows too. I keep it, add no code and test both.

### 2.9 What this slice leaves out, and why it is one slice

It fits one gate: 12 source blocks, one new module, no table, no setting, no screen. Left on the issue:

- **Slice 2, the text finder:** a preview that returns ids for this route. It ends the issue. A text match never deletes.

**Rejected, each heavier than the issue needs:** a transaction on a second connection for the live step (a second writer beside the shared connection, whose open reads could then fail to write); `VACUUM` after each erase (it writes the whole database again while the ship runs); following quotes or sources (another author's text); an event for the screens (no consumer knows an erase yet).

### 2.10 Recorded, not repaired

Round 1 of the review found three gaps that only an injected fault reaches. They go to #2359 with the comment of section 9, and no text of this contract claims what they break.

| # | The gap | Evidence | Smallest repair |
|---|---|---|---|
| F5 | An archive line with an empty text as its thread, channel or reply id passes step 1, although the lookup takes no line with an empty thread or channel id for a record. The prune writes no such line. A thread's erase does not see that a line without the thread's id belongs to it, so the line stays | S-1, `_record_of`; `ward_room/lookup.py:532-535`: `if not thread_id or not channel_id:` | Ask for ids that are not empty in `_record_of`, with a case each |
| F6 | An archived episode that cannot be made again is logged with its traceback, and a conversion error can quote a stored value. The reader is older than this change, and the erasures by agent use it too; the list of episodes uses it now | `cognitive/episodic.py:3273-3279`, `iter_archived_episodes`: `exc_info=True`; `:4765`: `float(metadata.get("timestamp", 0.0))` | Log the exception's type there, not the traceback |
| F7 | The statistics are counted again after a finished erase. If that read fails, the answer is a plain 500 although all is erased. The same request then answers 200 | S-4.3; `ward_room/service.py:241-268`, `_build_stats`: four reads and `os.path.getsize`, without a handler | Set `_last_stats` to None instead; `get_stats` then counts when it is asked |

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-6 and T-1 to T-7, subject `AD-1445: the Captain can erase one Ward Room post or thread by its id (#2359)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2359.`

**No generated document changes in C1.** No setting, no table and no event type is added, and the two oversized classes that grow are on record for the same triggers. If a check of section 7 says otherwise, stop and report which.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than those of T-2 to T-7, that needs a change to pass; an import cycle; any run that would touch the vessel's live data.

### S-1: new file `src/probos/ward_room/erase.py`

```python
"""AD-1445 (#2359): the Captain erases one Ward Room reply or one thread by its whole id.

``ThreadManager.erase_record`` calls ``erase_from_ward_room`` while it holds the prune's lock, so no thread moves from the
live store to an archive file meanwhile. The steps, in order:

1. Read every archive file to its end. A line without a record's shape (``_record_of``) refuses the request, and nothing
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


def _record_of(line: bytes) -> dict[str, Any] | None:
    """One archive line as its record, or None without the shape that the prune writes: an object, its ids, its replies.

    Each id must be a text. An empty one passes; the prune writes none.
    """
    try:
        record = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if type(record) is not dict or not all(type(record.get(key)) is str for key in ("thread_id", "channel_id")):
        return None
    posts = record.get("posts")
    if type(posts) is not list or not all(type(post) is dict and type(post.get("id")) is str for post in posts):
        return None
    return record


def _records(path: Path) -> Iterator[tuple[bytes, dict[str, Any]]]:
    """Each line of an archive file and its record. A line without that shape is refused, not skipped: it could hold the text."""
    with open(path, "rb") as handle:
        for number, line in enumerate(handle, 1):
            record = _record_of(line)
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
    that is not known, a file that cannot be read and a line without a record's shape (``_record_of``).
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
        paths = sorted(path for path in root.iterdir() if path.match(ARCHIVE_GLOB))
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
```

### S-2: `src/probos/ward_room/models.py` (1 block)

S-2.1 (base `:222-226`).

SEARCH:
```python
    moderator_id TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_threads_channel ON threads(channel_id);
```
REPLACE:
```python
    moderator_id TEXT NOT NULL,
    created_at REAL NOT NULL
);

-- AD-1445 (#2359): the Captain's erase. The marker's row takes the text in the same statement, because all writers share
-- one connection and its commits. The order matters: blanking a body makes posts_edit_keeps_the_earlier_body copy it, so
-- the copies go after it. A thread's delete takes its posts, votes and earlier texts by the triggers above.
CREATE TRIGGER IF NOT EXISTS mod_actions_erase_takes_the_text AFTER INSERT ON mod_actions
WHEN NEW.action = 'erase'
BEGIN
    UPDATE posts
        SET body = '', origin_ref = NULL, deleted = 1,
            deleted_by = NEW.moderator_id, delete_reason = NEW.reason
        WHERE NEW.target_type = 'post' AND id = NEW.target_id;
    DELETE FROM post_earlier_bodies WHERE NEW.target_type = 'post' AND post_id = NEW.target_id;
    DELETE FROM threads WHERE NEW.target_type = 'thread' AND id = NEW.target_id;
END;

CREATE INDEX IF NOT EXISTS idx_threads_channel ON threads(channel_id);
```

### S-3: `src/probos/ward_room/threads.py` (2 blocks)

S-3.1 (base `:17`).

SEARCH:
```python
from probos.ward_room.lookup import ARCHIVE_GLOB, MAX_ARCHIVE_BYTES, MAX_LINE_BYTES
```
REPLACE:
```python
from probos.ward_room.erase import EraseReport, erase_from_ward_room  # AD-1445 (#2359)
from probos.ward_room.lookup import ARCHIVE_GLOB, MAX_ARCHIVE_BYTES, MAX_LINE_BYTES
```

S-3.2 (base `:1267-1269`).

SEARCH:
```python
            return {"status": "completed", **result}

    def _archive_file(self) -> str | None:
```
REPLACE:
```python
            return {"status": "completed", **result}

    async def erase_record(self, kind: str, record_id: str) -> EraseReport | None:
        """AD-1445 (#2359): erase one reply or one thread, live and in every archive file. None: no such record.

        ``ward_room/erase.py`` has the steps and the errors. The lock is the prune's, so no pass moves a thread to a file
        meanwhile, and a cancel waits for the work at hand to end, as in ``_prune_selection``.
        """
        async with self._prune_lock:  # AD-1445: the erase and a retention pass, one at a time
            return await await_result_task(
                asyncio.create_task(erase_from_ward_room(self._db, self._archive_dir, kind, record_id)),
            )

    def _archive_file(self) -> str | None:
```

### S-4: `src/probos/ward_room/service.py` (3 blocks)

S-4.1 (base `:24`).

SEARCH:
```python
from probos.ward_room.channels import ChannelManager
```
REPLACE:
```python
from probos.ward_room.channels import ChannelManager
from probos.ward_room.erase import EraseReport, empty_log
```

S-4.2 (base `:115`).

SEARCH:
```python
            await self._db.execute("PRAGMA foreign_keys = ON")
```
REPLACE:
```python
            # AD-1445 (#2359): freed bytes are overwritten. An erase asks whether this holds, and is refused if not.
            await self._db.execute("PRAGMA secure_delete=ON")
            await self._db.execute("PRAGMA foreign_keys = ON")
```

S-4.3 (base `:494-495`).

SEARCH:
```python
    async def prune_report(self) -> dict[str, Any]:
        """BF-1180: what the next retention pass would move. Reads only."""
```
REPLACE:
```python
    async def erase_record(self, kind: str, record_id: str) -> EraseReport | None:
        """AD-1445 (#2359): the Captain's erase of one reply or one thread by its whole id. None: no such record.

        ``kind`` is ``lookup.KIND_POST`` or ``KIND_THREAD``. Raises ``EraseRefused`` when nothing was erased, and
        ``EraseIncomplete`` when the live text is gone and the same request must do the rest. An error of the statistics
        that are counted last is raised as it is, with the erase done.
        """
        report = await self._threads.erase_record(kind, record_id)
        if report is not None:
            await empty_log(self._connection_factory, self.db_path)
            self._last_stats = await self._build_stats()
        return report

    async def prune_report(self) -> dict[str, Any]:
        """BF-1180: what the next retention pass would move. Reads only."""
```

### S-5: `src/probos/knowledge/erasure.py` (2 blocks)

S-5.1 (base `:12`).

SEARCH:
```python
from collections.abc import AsyncIterator, Callable, Mapping
```
REPLACE:
```python
from collections.abc import AsyncIterator, Callable, Iterable, Mapping
```

S-5.2 (base `:151`).

SEARCH:
```python
async def _erase_copy(store: Any | None, episode_id: str) -> bool:
```
REPLACE:
```python
async def episodes_naming(
    memory: Any | None, knowledge_store: Any | None, record_ids: Iterable[str],
) -> dict[str, list[str]]:
    """AD-1445 (#2359): for each id, the episodes whose record holds it, live, archived or copied. Reads only.

    It reads every episode, as an erasure by agent does. A failed read is raised, and so is a missing memory, whose
    episodes and archive nobody can list then: a short list never passes for a whole one. A copy in the knowledge store
    is written without anchors, so it is matched by its other fields only. A module function, so ``ErasureManager`` stays
    within its 15-method SRP trigger.
    """
    found: dict[str, dict[str, None]] = {record_id: {} for record_id in record_ids}
    if memory is None:
        raise LookupError("no episodic memory: what it and its archive hold cannot be listed")
    for episodes in (_live_episodes(memory), memory.iter_archived_episodes(), _episode_copies(knowledge_store)):
        async for episode in episodes:
            record = dataclasses.asdict(episode) if dataclasses.is_dataclass(episode) else vars(episode)
            text = json.dumps(record, sort_keys=True, default=str)
            for record_id, ids in found.items():
                if record_id in text:
                    ids[str(episode.id)] = None
    return {record_id: list(ids) for record_id, ids in found.items()}


async def _erase_copy(store: Any | None, episode_id: str) -> bool:
```

### S-6: `src/probos/routers/security.py` (4 blocks)

S-6.1 (base `:29`).

SEARCH:
```python
from probos.knowledge.erasure import ExitNotesBlockErasure
```
REPLACE:
```python
from probos.knowledge.erasure import ExitNotesBlockErasure, episodes_naming
```

S-6.2 (base `:34`).

SEARCH:
```python
from probos.security.audit_log import AuditLog
```
REPLACE:
```python
from probos.security.audit_log import AuditLog
from probos.ward_room.erase import NOT_COVERED, EraseIncomplete, EraseRefused
from probos.ward_room.lookup import KIND_POST, KIND_THREAD
```

S-6.3 (base `:97`).

SEARCH:
```python
@router.post("/forget")
```
REPLACE:
```python
@router.post("/forget", dependencies=[Depends(require_crew_scope)])  # AD-1445: guarded as the archive routes are
```

S-6.4 (base `:399`, the end of the file).

SEARCH:
```python
    return {"episode_id": episode.id, "restored": True}
```
REPLACE:
```python
    return {"episode_id": episode.id, "restored": True}


#: AD-1445: a whole Ward Room id, as ``str(uuid.uuid4())`` makes it.
_FULL_ID = r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$"
_REPEATED_MEMBER_IN_BODY = "repeated_member_in_body"


class ForgetWardRoomRequest(BaseModel):
    """AD-1445 (#2359): one whole id. The start of an id, a list, a text and a reason are refused.

    A name given twice never reaches this model as two values; ``_refuse_a_repeated_member`` refuses that body.
    """

    model_config = {"extra": "forbid"}  # AD-1445: another field is an error, never ignored

    post_id: str | None = Field(default=None, pattern=_FULL_ID)
    thread_id: str | None = Field(default=None, pattern=_FULL_ID)

    @model_validator(mode="after")
    def _validate_target(self) -> "ForgetWardRoomRequest":
        if (self.post_id is None) == (self.thread_id is None):
            raise ValueError("exactly one of post_id/thread_id is required")
        return self


async def _refuse_a_repeated_member(request: Request) -> None:
    """AD-1445: 422 for a body that gives one name twice. The framework's parser keeps the last value and says nothing.

    For the Ward Room's erase only. It reads the body that the framework already cached. What was parsed from it no
    longer has the pairs, so the text is parsed once more. The answer does not repeat the body.
    """
    repeated: list[bool] = []

    def notes(pairs: list[tuple[str, Any]]) -> None:
        repeated.append(len(dict(pairs)) != len(pairs))

    try:
        json.loads(await request.body(), object_pairs_hook=notes)
    except ValueError:
        return  # AD-1445: a body that is no JSON is the framework's to refuse
    if any(repeated):
        raise HTTPException(status_code=422, detail=_REPEATED_MEMBER_IN_BODY)


async def _episodes_naming_the_record(
    runtime: Any, kind: str, record_id: str, thread_id: str,
) -> dict[str, list[str] | None] | None:
    """AD-1445: the episodes that name the erased record, and those that name its thread.

    None when they could not all be read. When only the marker of a reply is left, its thread is not known, and the
    thread's list alone is None: a list that could not be made is never an empty one.
    """
    copies = getattr(runtime, "_knowledge_store", None)
    names = {f"naming_the_{what}": one for what, one in ((KIND_THREAD, thread_id), (kind, record_id))}
    try:
        found = await episodes_naming(
            getattr(runtime, "episodic_memory", None),
            copies if isinstance(copies, KnowledgeStore) else None,
            [one for one in names.values() if one],
        )
    except Exception as exc:  # AD-1445: the erase is done; the answer says that the list is missing
        logger.warning("AD-1445: the episodes that name %s %s could not be read (%s)", kind, record_id, type(exc).__name__)
        return None
    return {label: found.get(one) for label, one in names.items()}


@router.post(
    "/forget/ward-room",  # AD-1445: guarded as /forget is
    dependencies=[Depends(require_crew_scope), Depends(_refuse_non_finite_numbers), Depends(_refuse_a_repeated_member)],
)
async def erase_ward_room_record(
    request: ForgetWardRoomRequest,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1445 (#2359): the Captain erases one Ward Room reply or one thread, live and in every archive file.

    It takes one whole id and follows no quote and no source. An opening post is erased with its thread. The answer says
    what was removed, which episodes name the record (``/forget`` erases those) and what is not covered. A list of episodes
    that could not be made is null, never empty.

    404: no such record. 409: refused, and nothing was erased (an archive line without a record's shape, for one;
    ``where`` names it). 503 with ``erased`` "in part": the live text is gone, and the same request does the rest. A plain
    500 (an error of the database, or of the statistics that are counted last) does not say what was done; the same
    request does what is left. A request can be repeated; each one that is accepted leaves one marker with ids, a time and
    a set reason.
    """
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None or not ward_room.is_started:
        raise HTTPException(status_code=503, detail="ward_room_unavailable")
    kind = KIND_POST if request.post_id else KIND_THREAD
    record_id = request.post_id or request.thread_id or ""
    try:
        report = await ward_room.erase_record(kind, record_id)
    except EraseRefused as exc:
        logger.warning("AD-1445: the erase of %s %s was refused: %s", kind, record_id, exc)
        raise HTTPException(
            status_code=409,
            detail={
                "error": exc.code,
                "where": exc.where,
                "erased": "nothing",
                "next": "set right what is named here, then send the same request again",
            },
        ) from exc
    except EraseIncomplete as exc:
        raise HTTPException(
            status_code=503,
            detail={"error": exc.code, "erased": "in part", "next": "send the same request again"},
        ) from exc
    if report is None:
        raise HTTPException(
            status_code=404,
            detail="no such Ward Room record; an opening post has its thread's id, so give that as thread_id",
        )
    logger.info(
        "AD-1445: the Captain erased %s %s: %d thread(s), %d post(s), %d earlier text(s) live; %d record(s) in %d "
        "archive file(s)",
        kind, record_id, report.threads, report.posts, report.earlier_texts, report.archive_records, report.archive_files,
    )
    return {
        "kind": kind,
        "id": record_id,
        "marker_id": report.marker_id,
        "live": {
            "threads": report.threads,
            "posts": report.posts,
            "earlier_texts": report.earlier_texts,
            "votes": report.votes,
        },
        "archive": {"files": report.archive_files, "records": report.archive_records},
        "episodes": await _episodes_naming_the_record(runtime, kind, record_id, report.thread_id),
        "not_covered": list(NOT_COVERED),
    }
```

### T-1: new file `tests/test_ad1445_ward_room_erase.py`

```python
"""AD-1445 (#2359): the Captain erases one Ward Room reply or thread by its id, live and in every archive file.

A real ``WardRoomService`` over SQLite and its archive files, both in ``tmp_path``, asked through the real app's route
(S2a's client). Archive copies are written by the prune's own code. Three tests have a real episodic memory, and one of
them a real knowledge store. A stand-in refuses to replace a file that is open where the system itself would not (not
Windows). Does not prove: that no byte of a text is left on the disk itself, or anything about the stores that the answer
lists as not covered.
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import os
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, BinaryIO

import httpx
import pytest

from probos.config import KnowledgeConfig
from probos.config_models.crew import WardRoomConfig
from probos.knowledge.store import KnowledgeStore
from probos.maintenance.rebuild_episodic import rebuild_from_wardroom
from probos.types import AnchorFrame, EpisodeStoreOutcome
from probos.ward_room.lookup import MAX_LINE_BYTES, render_lookup
from probos.ward_room.service import WardRoomService
from tests.test_ad1340_s2a_lookup_route import _client, _episode, _memory, _post, _runtime

ROUTE = "/api/security/forget/ward-room"
FORGET = "/api/security/forget"
FORGE = "forge-1"
LAFORGE = "laforge-1"
TITLE = "The armoury key"
OPENING = "Who keeps the key of the armoury?"
FIRST = "The spare coil is hidden behind panel nine."
SECOND = "The spare coil was moved to locker twelve."
KEPT = "Relay 4 is at 93 percent of its rated load."
MONTH = "ward_room_archive_2026-12.jsonl"
EARLIER_MONTH = "ward_room_archive_2026-10.jsonl"
NO_SUCH_ID = "00000000-0000-4000-8000-000000000000"
THREAD_ID = "aaaaaaaa-0000-4000-8000-000000000001"
OTHER_ID = "bbbbbbbb-0000-4000-8000-000000000002"
TOKEN = "ad1445-test-token"
UNSEEN = "Source: one was given, but no post or record you can see matches it."


def _erase() -> Any:
    """The new module, looked up inside each test, so that a missing one is that test's own failure."""
    return importlib.import_module("probos.ward_room.erase")


@asynccontextmanager
async def _ship(tmp_path: Path) -> AsyncIterator[Any]:
    """A started Ward Room that knows its archive directory. ``room`` holds its database and its archive, nothing else."""
    room = tmp_path / "room"
    room.mkdir()
    ward_room = WardRoomService(db_path=str(room / "wr.db"), emit_event=lambda *_args, **_kwargs: None)
    await ward_room.start()
    try:
        await ward_room.start_prune_loop(WardRoomConfig(enabled=True), room / "archive")
        await ward_room.stop_prune_loop()
        channel = await ward_room.get_channel_by_department("engineering")
        await ward_room.subscribe(FORGE, channel.id)
        yield ward_room
    finally:
        await ward_room.stop()


async def _thread(ward_room: Any, title: str = TITLE, body: str = OPENING) -> Any:
    channel = await ward_room.get_channel_by_department("engineering")
    return await ward_room.create_thread(channel.id, FORGE, title, body, author_callsign="Forge")


async def _reply(ward_room: Any, thread_id: str, body: str, **more: Any) -> Any:
    return await ward_room.create_post(thread_id, FORGE, body, author_callsign="Forge", **more)


async def _rows(ward_room: Any, sql: str, *params: Any) -> list[tuple[Any, ...]]:
    async with ward_room._db.execute(sql, params) as cursor:
        return [tuple(row) async for row in cursor]


async def _run(ward_room: Any, sql: str, *params: Any) -> None:
    await ward_room._db.execute(sql, params)
    await ward_room._db.commit()


def _archive(tmp_path: Path) -> Path:
    return tmp_path / "room" / "archive"


async def _archive_copy(ward_room: Any, path: Path, times: int = 1) -> None:
    """What the prune writes of every thread, without its delete: the state that a delete which failed leaves behind."""
    await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
    threads = ward_room._threads
    selection = await threads._select_pruneable(7, 30, 0)
    records, _ = await threads._archive_records(selection.ids, selection)
    assert records, "premise: there is something to archive"
    for _ in range(times):
        threads._write_archive_sync(str(path), records)


def _holding(tmp_path: Path, *texts: str) -> list[str]:
    """The names of the Ward Room's files whose bytes hold one of ``texts``. The -shm file is an index and holds none."""
    return sorted(
        path.name
        for path in (tmp_path / "room").rglob("*")
        if path.is_file() and not path.name.endswith("-shm") and any(text.encode() in path.read_bytes() for text in texts)
    )


async def _look(ward_room: Any, ref: str) -> str:
    return render_lookup(await ward_room.lookup_record(FORGE, ref))


async def _rebuilt(tmp_path: Path) -> str:
    """What ``probos rebuild-episodic`` would store as episodes, as one text."""
    stored: list[str] = []

    async def keep(kwargs: dict[str, Any]) -> None:
        stored.append(kwargs["user_input"])

    report = await rebuild_from_wardroom(
        wardroom_db=tmp_path / "room" / "wr.db", store_episode=keep, progress_every=0,
    )
    assert report.errors == []
    return "\n".join(stored)


async def _markers(ward_room: Any) -> list[tuple[Any, ...]]:
    return await _rows(
        ward_room, "SELECT target_id, target_type, action, reason, moderator_id, channel_id FROM mod_actions",
    )


async def _ask(
    ward_room: Any, tmp_path: Path, body: Any, *, path: str = ROUTE, memory: Any = None, token: str = "",
    headers: dict[str, str] | None = None, copies: KnowledgeStore | None = None, content: bytes | None = None,
) -> httpx.Response:
    """The Captain's request, through the real app. ``content`` is sent as it is, in place of ``body``."""
    runtime = _runtime(tmp_path, memory, token=token)
    runtime.ward_room = ward_room
    runtime._knowledge_store = copies
    async with _client(runtime) as client:
        return await _post(client, path, body, headers=headers, content=content)


def _line(thread_id: str, text: str = KEPT) -> bytes:
    """One archive line in the prune's shape."""
    return (json.dumps({"thread_id": thread_id, "channel_id": "c", "title": "t", "body": text, "posts": []}) + "\n").encode()


# -- Nothing of it is left ----------------------------------------------------------------------------------------------


async def test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back(tmp_path: Path) -> None:
    async with _memory(tmp_path / "memory", "archive") as rig, _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply, _kept = await _reply(ward_room, thread.id, FIRST), await _reply(ward_room, thread.id, KEPT)
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        await _archive_copy(ward_room, _archive(tmp_path) / EARLIER_MONTH, times=2)
        await _archive_copy(ward_room, _archive(tmp_path) / MONTH)
        anchors = (
            AnchorFrame(participants=["worf"], thread_id=thread.id, source_origin_id=f"wr-post:{reply.id}"),
            AnchorFrame(participants=["worf"], thread_id=thread.id),
            AnchorFrame(participants=["worf"]),
        )
        for number, anchor in enumerate(anchors):
            stored = await rig.em.store(dataclasses.replace(_episode(number), anchors=anchor))
            assert stored is EpisodeStoreOutcome.STORED
        for text in (FIRST, SECOND):
            held = _holding(tmp_path, text)
            assert {MONTH, EARLIER_MONTH} < set(held), "premise: the database and both files hold it"
        assert SECOND in await _rebuilt(tmp_path), "premise: a rebuild brings it back"

        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id}, memory=rig.em)

        assert answer.status_code == 200, answer.text
        body = answer.json()
        assert (body["kind"], body["id"]) == ("post", reply.id)
        assert body["live"] == {"threads": 0, "posts": 1, "earlier_texts": 1, "votes": 0}
        assert body["archive"] == {"files": 2, "records": 3}
        assert {label: sorted(ids) for label, ids in body["episodes"].items()} == {
            "naming_the_post": ["ep-000"], "naming_the_thread": ["ep-000", "ep-001"],
        }
        told = " ".join(body["not_covered"])
        assert all(word in told for word in ("Episodes", "Quotes", "Backups", "journal", "chat transcripts", "disk"))
        assert _holding(tmp_path, FIRST, SECOND) == []
        assert {MONTH, EARLIER_MONTH} < set(_holding(tmp_path, KEPT)), "the reply beside it stays"
        rebuilt = await _rebuilt(tmp_path)
        assert KEPT in rebuilt and FIRST not in rebuilt and SECOND not in rebuilt
        assert "[deleted: erased by the Captain]" in await _look(ward_room, reply.id)
        await _run(ward_room, "DELETE FROM threads")
        archived = await _look(ward_room, reply.id)
        assert "the Ward Room archive" in archived and "[deleted: erased by the Captain]" in archived
        assert await _markers(ward_room) == [
            (reply.id, "post", "erase", "erased by the Captain", "captain", thread.channel_id),
        ]


async def test_an_erased_thread_takes_its_replies_and_every_copy(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread, other = await _thread(ward_room), await _thread(ward_room, "The relay", KEPT)
        reply, _second = await _reply(ward_room, thread.id, FIRST), await _reply(ward_room, thread.id, "Noted.")
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        await ward_room.endorse(reply.id, "post", LAFORGE, "up")
        paths = [_archive(tmp_path) / name for name in (EARLIER_MONTH, MONTH)]
        await _archive_copy(ward_room, paths[0], times=2)
        await _archive_copy(ward_room, paths[1])
        others = [
            [line for line in path.read_bytes().splitlines(keepends=True) if other.id.encode() in line] for path in paths
        ]
        assert [len(lines) for lines in others] == [2, 1], "premise: the other thread is in both files"

        answer = await _ask(ward_room, tmp_path, {"thread_id": thread.id})

        assert answer.status_code == 200, answer.text
        assert answer.json()["live"] == {"threads": 1, "posts": 2, "earlier_texts": 1, "votes": 1}
        assert answer.json()["archive"] == {"files": 2, "records": 3}
        assert _holding(tmp_path, TITLE, OPENING, FIRST, SECOND) == []
        assert [path.read_bytes() for path in paths] == [b"".join(lines) for lines in others], "its lines stay as they were"
        assert await _rows(ward_room, "SELECT id FROM threads") == [(other.id,)]
        for table in ("posts", "post_earlier_bodies", "endorsements"):
            assert await _rows(ward_room, f"SELECT * FROM {table}") == [], table
        for ref in (thread.id, reply.id):
            assert (await ward_room.lookup_record(FORGE, ref)).outcome == "not_found"
        assert KEPT in await _rebuilt(tmp_path) and OPENING not in await _rebuilt(tmp_path)
        assert [row[:2] for row in await _markers(ward_room)] == [(thread.id, "thread")]


@pytest.mark.parametrize("kind", ["post", "thread"])
async def test_a_record_that_only_the_archive_holds_is_erased(tmp_path: Path, kind: str) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
        await ward_room.prune_old_threads(archive_path=str(_archive(tmp_path) / MONTH))
        assert await _rows(ward_room, "SELECT id FROM posts UNION ALL SELECT id FROM threads") == [], "premise: pruned"
        target = {"post": reply.id, "thread": thread.id}[kind]

        answer = await _ask(ward_room, tmp_path, {f"{kind}_id": target})

        assert answer.status_code == 200, answer.text
        assert set(answer.json()["live"].values()) == {0}
        assert answer.json()["archive"] == {"files": 1, "records": 1}
        assert _holding(tmp_path, FIRST) == []
        assert (_holding(tmp_path, OPENING) == [MONTH]) == (kind == "post"), "a reply's thread stays in the file"
        assert [(row[0], row[1], row[5]) for row in await _markers(ward_room)] == [(target, kind, thread.channel_id)]


@pytest.mark.parametrize("case", ["the-thirteenth-file", "a-line-over-the-lookups-limit"])
async def test_every_archive_file_and_line_is_read(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        path = _archive(tmp_path) / "ward_room_archive_2024-12.jsonl"
        await _archive_copy(ward_room, path)
        await _run(ward_room, "DELETE FROM threads")
        if case == "the-thirteenth-file":
            for month in range(1, 13):
                (_archive(tmp_path) / f"ward_room_archive_2025-{month:02d}.jsonl").write_bytes(_line(OTHER_ID))
        else:
            path.write_text(
                json.dumps({**json.loads(path.read_bytes()), "title": "x" * MAX_LINE_BYTES}) + "\n",
                encoding="ascii", newline="\n",
            )
        missed = await ward_room.lookup_record(FORGE, reply.id)
        assert (missed.outcome, missed.complete) == ("not_found", False), "premise: the lookup stops before it"

        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id})

        assert answer.status_code == 200, answer.text
        assert answer.json()["archive"] == {"files": 1, "records": 1}
        assert _holding(tmp_path, FIRST) == []


@pytest.mark.parametrize("kind", ["post", "thread"])
async def test_a_source_that_was_erased_shows_no_text(tmp_path: Path, kind: str) -> None:
    """A thread that is gone reads as a source nobody sees; a deleted reply reads as AD-1443 shows any deleted reply."""
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        source, text = (reply, FIRST) if kind == "post" else (thread, OPENING)
        elsewhere = await _thread(ward_room, "The relay", "Is it safe?")
        citing = await _reply(ward_room, elsewhere.id, "As I read it.", origin_ref=f"post:{source.id}")
        assert f"Source text: {text}" in await _look(ward_room, citing.id), "premise: the source is shown"

        answer = await _ask(ward_room, tmp_path, {f"{kind}_id": source.id})

        assert answer.status_code == 200, answer.text
        shown = await _look(ward_room, citing.id)
        assert text not in shown and "As I read it." in shown
        assert ("Source text: [deleted]" if kind == "post" else UNSEEN) in shown.split("\n")


# -- A failure, and the same request again --------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["post", "thread"])
async def test_a_failure_in_the_archive_step_is_finished_by_the_same_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        for name in (EARLIER_MONTH, MONTH):
            await _archive_copy(ward_room, _archive(tmp_path) / name)
        request = {f"{kind}_id": {"post": reply.id, "thread": thread.id}[kind]}
        real, drafts = os.replace, []

        def fails_on_the_second_file(source: Any, target: Any) -> None:
            if str(source).endswith(".erasing"):
                drafts.append(str(source))
                if len(drafts) == 2:
                    raise OSError("the disk went away")
            real(source, target)

        with monkeypatch.context() as patch:
            patch.setattr(os, "replace", fails_on_the_second_file)
            failed = await _ask(ward_room, tmp_path, request)

        assert failed.status_code == 503, failed.text
        assert failed.json()["detail"] == {
            "error": "ward_room_archive_not_rewritten", "erased": "in part", "next": "send the same request again",
        }
        assert await _rows(ward_room, "SELECT id FROM posts WHERE body = ?", FIRST) == [], "the live text went first"
        assert {EARLIER_MONTH, MONTH} & set(_holding(tmp_path, FIRST)) == {MONTH}, "one file is left"

        done = await _ask(ward_room, tmp_path, request)

        assert done.status_code == 200, done.text
        assert set(done.json()["live"].values()) == {0}
        assert done.json()["archive"] == {"files": 1, "records": 1}
        assert _holding(tmp_path, FIRST) == []
        assert len(await _markers(ward_room)) == 2, "one marker for each request"


async def test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The thread's row is gone after the first request and no file names it, so only the marker still knows the id."""
    monkeypatch.setattr(_erase(), "LOG_WAIT_MS", 0)
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reader = sqlite3.connect(str(tmp_path / "room" / "wr.db"))
        try:
            reader.execute("BEGIN")
            assert reader.execute("SELECT body FROM threads").fetchall() == [(OPENING,)], "premise: it reads the old state"
            held = await _ask(ward_room, tmp_path, {"thread_id": thread.id})
        finally:
            reader.close()
        assert held.status_code == 503, held.text
        assert held.json()["detail"]["error"] == "ward_room_log_not_emptied"
        assert await _rows(ward_room, "SELECT id FROM threads") == []

        done = await _ask(ward_room, tmp_path, {"thread_id": thread.id})

        assert done.status_code == 200, done.text
        assert _holding(tmp_path, OPENING) == []


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(b'{"thread_id": "aaaa', id="cut-short"),
        pytest.param(b"[]\n", id="not-a-record"),
        pytest.param(b'{"thread_id": "t", "channel_id": "c", "posts": [{"body": "b"}]}\n', id="a-reply-without-an-id"),
    ],
)
async def test_a_line_that_is_no_record_refuses_the_request_and_nothing_changes(tmp_path: Path, line: bytes) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        await _archive_copy(ward_room, _archive(tmp_path) / EARLIER_MONTH)
        (_archive(tmp_path) / "ward_room_archive_2026-11.jsonl").write_bytes(_line(OTHER_ID) + line)
        before = {path.name: path.read_bytes() for path in _archive(tmp_path).iterdir()}

        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id})

        assert answer.status_code == 409, answer.text
        detail = answer.json()["detail"]
        assert (detail["error"], detail["where"], detail["erased"]) == (
            "ward_room_archive_unreadable", "ward_room_archive_2026-11.jsonl line 2", "nothing",
        )
        assert {path.name: path.read_bytes() for path in _archive(tmp_path).iterdir()} == before
        assert await _rows(ward_room, "SELECT body, deleted FROM posts") == [(FIRST, 0)]
        assert await _markers(ward_room) == []


@pytest.mark.parametrize(
    ("case", "error"),
    [
        pytest.param("directory", "ward_room_archive_unknown", id="no-archive-directory"),
        pytest.param("pragma", "ward_room_secure_delete_off", id="secure-delete-off"),
    ],
)
async def test_it_refuses_what_it_could_not_finish(tmp_path: Path, case: str, error: str) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        if case == "directory":
            ward_room._threads._archive_dir = None
        else:
            await _run(ward_room, "PRAGMA secure_delete=OFF")
        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id})
        assert answer.status_code == 409, answer.text
        assert answer.json()["detail"]["error"] == error
        assert await _rows(ward_room, "SELECT body, deleted FROM posts") == [(FIRST, 0)]
        assert await _markers(ward_room) == []


# -- A file that a lookup holds open --------------------------------------------------------------------------------------


def _held_open(path: Path, monkeypatch: pytest.MonkeyPatch) -> BinaryIO:
    """A reader's open file. Windows itself refuses to replace it; elsewhere a stand-in refuses in the same way."""
    handle = open(path, "rb")
    if os.name != "nt":
        real = os.replace

        def refuses(source: Any, target: Any) -> None:
            if not handle.closed:
                raise PermissionError(13, "a reader has the file open", str(target))
            real(source, target)

        monkeypatch.setattr(os, "replace", refuses)
    return handle


def test_a_file_that_a_reader_holds_is_replaced_once_it_is_let_go(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    erase = _erase()
    path = tmp_path / MONTH
    path.write_bytes(_line(THREAD_ID, FIRST) + _line(OTHER_ID))
    handle, waits = _held_open(path, monkeypatch), []

    def lets_go(seconds: float) -> None:
        waits.append(seconds)
        handle.close()

    erase.rewrite_archive(path, "thread", THREAD_ID, pause=lets_go)
    assert waits == [erase.REPLACE_WAITS[0]]
    assert path.read_bytes() == _line(OTHER_ID)


def test_a_file_that_stays_held_is_left_whole_after_a_bounded_wait(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    erase = _erase()
    path = tmp_path / MONTH
    path.write_bytes(_line(THREAD_ID, FIRST))
    handle, waits = _held_open(path, monkeypatch), []
    try:
        with pytest.raises(PermissionError):
            erase.rewrite_archive(path, "thread", THREAD_ID, pause=waits.append)
    finally:
        handle.close()
    assert waits == list(erase.REPLACE_WAITS)
    assert path.read_bytes() == _line(THREAD_ID, FIRST)
    assert [one.name for one in tmp_path.iterdir()] == [MONTH], "no draft is left"


# -- One statement, one lock ----------------------------------------------------------------------------------------------


async def test_the_marker_and_the_erase_are_one_statement(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST, origin_ref=f"post:{thread.id}")
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        mark = "INSERT INTO mod_actions VALUES (?, 'c', ?, 'post', ?, 'erased by the Captain', 'captain', 1.0)"
        state = (
            "SELECT body, origin_ref, deleted, deleted_by, delete_reason, "
            "(SELECT COUNT(*) FROM post_earlier_bodies) FROM posts"
        )
        as_it_was = [(SECOND, f"post:{thread.id}", 0, "", "", 1)]
        await _run(ward_room, mark, "m-1", reply.id, "lock")
        assert await _rows(ward_room, state) == as_it_was, "another action erases nothing"

        await ward_room._db.execute(mark, ("m-2", reply.id, "erase"))

        assert await _rows(ward_room, state) == [("", None, 1, "captain", "erased by the Captain", 0)]
        other = sqlite3.connect(str(tmp_path / "room" / "wr.db"))
        try:
            assert other.execute(state).fetchall() == as_it_was, "nobody else sees half of it"
            assert other.execute("SELECT id FROM mod_actions").fetchall() == [("m-1",)]
        finally:
            other.close()
        await ward_room._db.rollback()
        assert await _rows(ward_room, state) == as_it_was


async def test_an_erase_holds_the_lock_of_the_prune(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _erase()
    held: list[bool] = []
    async with _ship(tmp_path) as ward_room:

        async def notes_the_lock(*_args: Any) -> None:
            held.append(ward_room._threads._prune_lock.locked())

        monkeypatch.setattr(importlib.import_module("probos.ward_room.threads"), "erase_from_ward_room", notes_the_lock)
        assert await ward_room.erase_record("post", NO_SUCH_ID) is None
    assert held == [True]


# -- What the route takes, and from whom ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"post_id": NO_SUCH_ID[:8]}, id="the-start-of-an-id"),
        pytest.param({"thread_id": THREAD_ID.upper()}, id="upper-case"),
        pytest.param({"post_id": NO_SUCH_ID + "\n"}, id="a-line-break-after-it"),
        pytest.param({"post_id": [NO_SUCH_ID]}, id="a-list"),
        pytest.param({"post_id": NO_SUCH_ID, "text": "coil"}, id="a-text-beside-it"),
        pytest.param({"post_id": NO_SUCH_ID, "thread_id": THREAD_ID}, id="both"),
        pytest.param({}, id="none"),
    ],
)
async def test_only_one_whole_id_is_taken(tmp_path: Path, body: dict[str, Any]) -> None:
    async with _ship(tmp_path) as ward_room:
        answer = await _ask(ward_room, tmp_path, body)
        assert answer.status_code == 422, answer.text


@pytest.mark.parametrize(
    ("kind", "again"),
    [
        pytest.param("post", "post_id", id="the-same-name"),
        pytest.param("thread", "thread\\u005fid", id="the-name-with-an-escape"),
    ],
)
async def test_a_second_id_under_the_same_name_is_refused(tmp_path: Path, kind: str, again: str) -> None:
    """Sent as raw text, because a dict cannot hold one name twice."""
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        target = {"post": reply.id, "thread": thread.id}[kind]
        twice = f'{{"{kind}_id": "{NO_SUCH_ID}", "{again}": "{target}"}}'
        assert json.loads(twice) == {f"{kind}_id": target}, "premise: a parser keeps the last one and says nothing"
        as_json = {"Content-Type": "application/json"}

        refused = await _ask(ward_room, tmp_path, None, content=twice.encode(), headers=as_json)

        assert refused.status_code == 422, refused.text
        assert refused.json()["detail"] == "repeated_member_in_body"
        assert await _rows(ward_room, "SELECT body, deleted FROM posts") == [(FIRST, 0)]
        assert await _markers(ward_room) == []
        once = json.dumps({f"{kind}_id": target}).encode()
        taken = await _ask(ward_room, tmp_path, None, content=once, headers=as_json)
        assert taken.status_code == 200, taken.text


async def test_an_unknown_id_and_an_opening_posts_id_as_a_reply_are_not_found(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        for body in ({"post_id": NO_SUCH_ID}, {"thread_id": NO_SUCH_ID}, {"post_id": thread.id}):
            answer = await _ask(ward_room, tmp_path, body)
            assert answer.status_code == 404, answer.text
            assert "give that as thread_id" in answer.json()["detail"]
        assert await _rows(ward_room, "SELECT body FROM threads") == [(OPENING,)]
        assert await _markers(ward_room) == []


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        pytest.param(FORGET, {"episode_id": "ep-000"}, 200, id="forget"),
        pytest.param(ROUTE, {"thread_id": NO_SUCH_ID}, 404, id="ward-room"),
    ],
)
async def test_a_configured_token_guards_both_routes(
    tmp_path: Path, path: str, body: dict[str, Any], status: int,
) -> None:
    async with _ship(tmp_path) as ward_room:
        answers = [
            (await _ask(ward_room, tmp_path, body, path=path, token=TOKEN, headers=headers)).status_code
            for headers in (None, {"Authorization": "Bearer wrong"}, {"Authorization": f"Bearer {TOKEN}"})
        ]
    assert answers == [401, 401, status]


async def test_an_episode_read_that_fails_is_said(tmp_path: Path) -> None:
    """The memory here has no read of its live episodes, so the list cannot be made."""
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id}, memory=object())
        assert answer.status_code == 200, answer.text
        assert answer.json()["episodes"] is None
        assert answer.json()["live"]["posts"] == 1, "the erase itself is done"


async def test_without_an_episodic_memory_the_list_is_missing_and_not_empty(tmp_path: Path) -> None:
    """The knowledge store can hold a copy that names the record, and what the memory held is not known."""
    copies = KnowledgeStore(KnowledgeConfig(enabled=True, repo_path=str(tmp_path / "knowledge"), auto_commit=False))
    await copies.initialize()
    async with _memory(tmp_path / "memory", "archive") as rig, _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        await copies.store_episode(dataclasses.replace(_episode(0), user_input=f"Read again: {thread.id}"))

        without = await _ask(ward_room, tmp_path, {"thread_id": thread.id}, copies=copies)
        having = await _ask(ward_room, tmp_path, {"thread_id": thread.id}, copies=copies, memory=rig.em)

        assert [answer.status_code for answer in (without, having)] == [200, 200], without.text
        assert without.json()["episodes"] is None
        assert having.json()["episodes"] == {"naming_the_thread": ["ep-000"]}, "with a memory, the copy is read and listed"


async def test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing(tmp_path: Path) -> None:
    """Both are erased, so only the reply's marker is left, and it does not hold the thread's id."""
    async with _memory(tmp_path / "memory", "archive") as rig, _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        anchors = (
            AnchorFrame(participants=["worf"], thread_id=thread.id, source_origin_id=f"wr-post:{reply.id}"),
            AnchorFrame(participants=["worf"], thread_id=thread.id),
        )
        for number, anchor in enumerate(anchors):
            stored = await rig.em.store(dataclasses.replace(_episode(number), anchors=anchor))
            assert stored is EpisodeStoreOutcome.STORED

        answers = [
            await _ask(ward_room, tmp_path, body, memory=rig.em)
            for body in ({"post_id": reply.id}, {"thread_id": thread.id}, {"post_id": reply.id})
        ]

        assert [answer.status_code for answer in answers] == [200, 200, 200], answers[-1].text
        first, second, again = (answer.json()["episodes"] for answer in answers)
        assert sorted(first["naming_the_thread"]) == ["ep-000", "ep-001"]
        assert sorted(second["naming_the_thread"]) == ["ep-000", "ep-001"], "the thread's own answer has the list"
        assert again == {"naming_the_thread": None, "naming_the_post": ["ep-000"]}


@pytest.mark.parametrize("case", ["none", "stopped"])
async def test_a_ward_room_that_is_not_open_says_so(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room:
        pass
    answer = await _ask(None if case == "none" else ward_room, tmp_path, {"post_id": NO_SUCH_ID})
    assert answer.status_code == 503, answer.text
    assert answer.json()["detail"] == "ward_room_unavailable"
```

### T-2: `tests/fixtures/ad1346_file_write_census.py` (1 block)

Base `:182`. The new module writes files, so the census of file writes names it.

SEARCH:
```python
    "src/probos/ward_room/threads.py": System(SHIP, "the Ward Room JSONL archive: prune_old_threads appends copies of the thread and post rows it prunes (D218)"),
```
REPLACE:
```python
    "src/probos/ward_room/threads.py": System(SHIP, "the Ward Room JSONL archive: prune_old_threads appends copies of the thread and post rows it prunes (D218)"),
    "src/probos/ward_room/erase.py": System(SHIP, "the Captain's erase (AD-1445): rewrite_archive writes a Ward Room archive file again without the text of one record"),
```

### T-3: `tests/test_ad1346_admission_file_write_census.py` (2 blocks)

T-3.1 (base `:167-169`).

SEARCH:
```python
    assert len(found) == 79, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file; BF-1017 S4 (#1909) adds bridge_alert_state.py; AD-1332 S1 (#1535) adds swe_harness/apply_patch.py
    kinds = Counter(_kind(cover) for cover in FILE_WRITE_FILES.values())
    assert kinds == {"Pending M3e4d": 3, "System": 74, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72; BF-1017 S4: 72 -> 73; AD-1332 S1: 73 -> 74
```
REPLACE:
```python
    # AD-1445 (#2359): ward_room/erase.py is one more file, the ship's (79 -> 80, System 74 -> 75).
    assert len(found) == 80, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file; BF-1017 S4 (#1909) adds bridge_alert_state.py; AD-1332 S1 (#1535) adds swe_harness/apply_patch.py
    kinds = Counter(_kind(cover) for cover in FILE_WRITE_FILES.values())
    assert kinds == {"Pending M3e4d": 3, "System": 75, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72; BF-1017 S4: 72 -> 73; AD-1332 S1: 73 -> 74
```

T-3.2 (base `:185-192`).

SEARCH:
```python
        "unlink": 76,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        "replace": 29,
        "rename": 2,
        "open": 25,
```
REPLACE:
```python
        # AD-1445 (#2359) (ward_room/erase.py): unlink, replace and open +1 each (rewrite_archive's draft).
        "unlink": 77,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        "replace": 30,
        "rename": 2,
        "open": 26,
```

### T-4: `tests/fixtures/ad1346_store_census.py` (1 block)

Base: the last row of the ship's stores. The new module holds one SQL write statement, the marker's.

SEARCH:
```python
    "src/probos/tools/work_permits.py": System(SHIP, "work permits"),
```
REPLACE:
```python
    "src/probos/tools/work_permits.py": System(SHIP, "work permits"),
    "src/probos/ward_room/erase.py": System(SHIP, "the marker of the Captain's erase in the Ward Room (AD-1445)"),
```

### T-5: `tests/test_ad1346_admission_store_census.py` (1 block)

Base `:112-113`.

SEARCH:
```python
    assert kinds == {"System": 70, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py; AD-628i: cognitive/drill_calendar_store.py; AD-1426: cognitive/belief_shadow_store.py; AD-1428: cognitive/deliberation_shadow_store.py
    assert len(found) == 83 and len(scoped) == 12, (len(found), sorted(scoped))
```
REPLACE:
```python
    # AD-1445 (#2359): ward_room/erase.py is one more file, the ship's (System 70 -> 71, files 83 -> 84).
    assert kinds == {"System": 71, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py; AD-628i: cognitive/drill_calendar_store.py; AD-1426: cognitive/belief_shadow_store.py; AD-1428: cognitive/deliberation_shadow_store.py
    assert len(found) == 84 and len(scoped) == 12, (len(found), sorted(scoped))
```

### T-6: `tests/test_ad1340_s2a_lookup_route.py` (1 block)

Base `:648`. This ship has a token, and `/forget` now asks for it.

SEARCH:
```python
            forgotten = await _post(client, _FORGET, {"episode_id": eid})  # the AD-754 route
```
REPLACE:
```python
            forgotten = await _post(client, _FORGET, {"episode_id": eid}, headers=_AUTH)  # the AD-754 route; AD-1445: guarded
```

### T-7: `tests/test_ad1340_s2b_restore_route.py` (1 block)

Base `:540`, in `test_seam_step12_lookup_restore_recall_forget`. As T-6: its ship has a token (`:521`), and the calls before this one send it. `_AUTH` is imported there already (`:44`).

SEARCH:
```python
            forgotten = await _post(client, _FORGET, {"episode_id": eid})  # the AD-754 route
```
REPLACE:
```python
            forgotten = await _post(client, _FORGET, {"episode_id": eid}, headers=_AUTH)  # the AD-754 route; AD-1445: guarded
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1445 (YYYY-MM-DD), #2359 -- the Captain can erase one Ward Room post or thread by its id, live and in every archive file.** Slice 1; #2359 stays open for the text finder.
- **Why.** `/forget` never reached the Ward Room, so `probos rebuild-episodic` could bring a forgotten text back.
- **Change.** `POST /api/security/forget/ward-room` takes one whole `post_id` or `thread_id`. A reply keeps an empty row marked deleted; a thread goes with its replies. Every monthly archive file is read and, where needed, written again. One `mod_actions` row with ids and a time is left, and no text. `/forget` now asks for the crew-scope token too, when one is configured.
- **Limits, also in each answer.** Episodes are listed and not erased, and a list that could not be made is `null`; quotes, backups, the journal, the chat transcripts and the disk's freed space are not covered.
- **Refused.** An archive file that cannot be read, or a line without the shape of a record, stops the request before anything is erased. A file that cannot be replaced shows only after the live erase; the answer says so, and the same request does the rest.
- **Consequence.** Forgetting an agent's memory leaves that agent's Ward Room posts in place.
- **Shown by.** `tests/test_ad1445_ward_room_erase.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1445 -- the Ward Room erases one record by its id, and the marker's own statement takes the text (YYYY-MM-DD, #2359)

**Decision.** The unit of the Captain's erase in the Ward Room is one reply or one thread, by its whole id. A text, an agent or the start of an id never deletes.

**One statement.** The marker is a `mod_actions` row, and its trigger takes the live text. All writers share one connection and its commits, so two statements could be committed apart.

**Live first, then the archive files, then the log.** Every archive file is read before anything changes, so a file that cannot be read, or a line without the shape of a record, refuses the erase with nothing changed. That reading does not foresee a later failure, such as a file that cannot be replaced. Each later step can be repeated, and the same request does what a failed step left, once the cause is gone.

**`secure_delete` is not enough with a write-ahead log.** The log's older pages hold the text until it is emptied, so the erase empties it.

**Rejected.** Erasing by agent or by text; following quotes and sources; refusing to open the Ward Room without `secure_delete`; `VACUUM` after each erase.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1445_ward_room_erase.py -n 0 -q -rf` | 37 failed, 0 passed (section 5) |
| R2 | C1 | the same | 37 passed |
| R3 | C1 | the files of T-3, T-5, T-6 and T-7, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false` (section 7).

**What each red case of R1 fails on first** (a reading, to be compared with the run; 33 + 4 = 37):

- **`AssertionError`, 33 cases:** all but the four below. 31 of them, with the four new cases of this revision, fail on the answer's status, because the route is not there or, for `test_a_configured_token_guards_both_routes` (`forget`), not guarded. `test_an_unknown_id_and_an_opening_posts_id_as_a_reply_are_not_found` fails on the answer's words, because a route that is not there answers 404 too. `test_the_marker_and_the_erase_are_one_statement` fails on the reply's row, because no trigger takes the text.
- **`ModuleNotFoundError`, no module `probos.ward_room.erase`, 4 cases:** `test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it`, `test_a_file_that_a_reader_holds_is_replaced_once_it_is_let_go`, `test_a_file_that_stays_held_is_left_whole_after_a_bounded_wait`, `test_an_erase_holds_the_lock_of_the_prune`. These show that the module is missing; the mutants show that its rules are held.

A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | Issue line |
|---|---|---|---|
| `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back` | 1 | **red** | the chain; 2, 4, 5, 6, 7 |
| `test_an_erased_thread_takes_its_replies_and_every_copy` | 1 | **red** | 3, 5 |
| `test_a_record_that_only_the_archive_holds_is_erased` (`post`, `thread`) | 2 | **red** | 4, 5 |
| `test_every_archive_file_and_line_is_read` (`the-thirteenth-file`, `a-line-over-the-lookups-limit`) | 2 | **red** | 5 |
| `test_a_source_that_was_erased_shows_no_text` (`post`, `thread`) | 2 | **red** | the source |
| `test_a_failure_in_the_archive_step_is_finished_by_the_same_request` (`post`, `thread`) | 2 | **red** | the failure between the steps |
| `test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it` | 1 | **red** | 6 |
| `test_a_line_that_is_no_record_refuses_the_request_and_nothing_changes` (`cut-short`, `not-a-record`, `a-reply-without-an-id`) | 3 | **red** | 5 |
| `test_it_refuses_what_it_could_not_finish` (`no-archive-directory`, `secure-delete-off`) | 2 | **red** | 5, 6 |
| `test_a_file_that_a_reader_holds_is_replaced_once_it_is_let_go` | 1 | **red** | the open file |
| `test_a_file_that_stays_held_is_left_whole_after_a_bounded_wait` | 1 | **red** | the open file |
| `test_the_marker_and_the_erase_are_one_statement` | 1 | **red** | 2, 4 |
| `test_an_erase_holds_the_lock_of_the_prune` | 1 | **red** | 5 |
| `test_only_one_whole_id_is_taken` (`the-start-of-an-id`, `upper-case`, `a-line-break-after-it`, `a-list`, `a-text-beside-it`, `both`, `none`) | 7 | **red** | 1 |
| `test_an_unknown_id_and_an_opening_posts_id_as_a_reply_are_not_found` | 1 | **red** | 1, 3 |
| `test_a_configured_token_guards_both_routes` (`forget`, `ward-room`) | 2 | **red** | 1 |
| `test_an_episode_read_that_fails_is_said` | 1 | **red** | 7 |
| `test_a_ward_room_that_is_not_open_says_so` (`none`, `stopped`) | 2 | **red** | 1 |
| `test_a_second_id_under_the_same_name_is_refused` (`the-same-name`, `the-name-with-an-escape`) | 2 | **red** | 1 |
| `test_without_an_episodic_memory_the_list_is_missing_and_not_empty` | 1 | **red** | 7 |
| `test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing` | 1 | **red** | 7 |

Twenty-one functions, 37 cases, all red on the base. The last three rows are new in this revision (F2, F4 and F3 of round 1). They are red there because the route does not exist: the first of them gets no 422, and the other two get no 200. **Today's behaviour without a token is held by tests that exist:** the files of G2 that send `/forget` without one, unchanged by this contract, and `test_http_auth_disabled_allows_through` for the dependency itself.

**How the copy trap of AD-1443 is shown.** The chain test edits the reply, so both texts are in the database. After the erase it searches the bytes of the database, its log and the archive files for both, and asks the lookup and the rebuild. `test_the_marker_and_the_erase_are_one_statement` counts the rows of `post_earlier_bodies` inside the open transaction.

**No test waits.** The retry of the replace takes its waiting function as an argument. The log's wait is set to 0 where a reader holds it.

**What the tests replace:** in one test, `os.replace` raises for the second archive file; outside Windows a stand-in refuses to replace an open file. Archive copies come from the prune's own functions, called without its delete.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert: that run proves nothing, and the mutant is not counted as killed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/ward_room/erase.py` | `if live is None and not copies.thread_id and asked is None:` | `if live is None and not copies.thread_id:` | `test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it`, `test_without_an_episodic_memory_the_list_is_missing_and_not_empty`, `test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing` |
| M2 | `src/probos/ward_room/erase.py` | `copies += _without(record, kind, record_id) is not record` | `copies += 1` | `test_a_failure_in_the_archive_step_is_finished_by_the_same_request` (`post`) |
| M3 | `src/probos/ward_room/erase.py` | `for path in paths:` | `for path in paths[-12:]:` | `test_every_archive_file_and_line_is_read` (`the-thirteenth-file`) |
| M4 | `src/probos/ward_room/erase.py` | `raise EraseRefused(ARCHIVE_UNREADABLE, f"{path.name} line {number}")` | `continue` | `test_a_line_that_is_no_record_refuses_the_request_and_nothing_changes` |
| M5 | `src/probos/ward_room/erase.py` | `pause(wait)` | `raise` | `test_a_file_that_a_reader_holds_is_replaced_once_it_is_let_go`, `test_a_file_that_stays_held_is_left_whole_after_a_bounded_wait` |
| M6 | `src/probos/ward_room/erase.py` | `if wait is None:` | `if wait == 0:` | `test_a_file_that_stays_held_is_left_whole_after_a_bounded_wait` |
| M7 | `src/probos/ward_room/erase.py` | `draft.unlink(missing_ok=True)` | `pass` | `test_a_file_that_stays_held_is_left_whole_after_a_bounded_wait` |
| M8 | `src/probos/ward_room/erase.py` | `if overwrites is None or overwrites[0] != 1:` | `if overwrites is None:` | `test_it_refuses_what_it_could_not_finish` (`secure-delete-off`) |
| M9 | `src/probos/ward_room/erase.py` | `raise EraseRefused(ARCHIVE_UNKNOWN)` | `return ArchiveCopies()` | `test_it_refuses_what_it_could_not_finish` (`no-archive-directory`) |
| M10 | `src/probos/ward_room/erase.py` | `if row is None or row[0] != 0:` | `if row is None:` | `test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it` |
| M11 | `src/probos/ward_room/erase.py` | `await loop.run_in_executor(None, rewrite_archive, path, kind, record_id)` | `pass` | `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back`, `test_an_erased_thread_takes_its_replies_and_every_copy`, `test_a_record_that_only_the_archive_holds_is_erased`, `test_every_archive_file_and_line_is_read`, `test_a_failure_in_the_archive_step_is_finished_by_the_same_request` |
| M12 | `src/probos/ward_room/erase.py` | `raise EraseIncomplete(ARCHIVE_LEFT) from exc` | `pass` | `test_a_failure_in_the_archive_step_is_finished_by_the_same_request` |
| M13 | `src/probos/ward_room/erase.py` | `kept = {key: value for key, value in post.items() if key != "earlier_bodies"}` | `kept = dict(post)` | `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back` |
| M14 | `src/probos/ward_room/erase.py` | `return None if record["thread_id"] == record_id else record` | `return record` | `test_an_erased_thread_takes_its_replies_and_every_copy`, `test_a_record_that_only_the_archive_holds_is_erased` (`thread`), `test_a_failure_in_the_archive_step_is_finished_by_the_same_request` (`thread`), `test_a_file_that_a_reader_holds_is_replaced_once_it_is_let_go` |
| M15 | `src/probos/ward_room/models.py` | `DELETE FROM post_earlier_bodies WHERE NEW.target_type = 'post' AND post_id = NEW.target_id;` | `SELECT 1;` | `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back`, `test_a_failure_in_the_archive_step_is_finished_by_the_same_request` (`post`), `test_the_marker_and_the_erase_are_one_statement` |
| M16 | `src/probos/ward_room/models.py` | `DELETE FROM threads WHERE NEW.target_type = 'thread' AND id = NEW.target_id;` | `SELECT 1;` | `test_an_erased_thread_takes_its_replies_and_every_copy`, `test_a_failure_in_the_archive_step_is_finished_by_the_same_request` (`thread`), `test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it`, `test_a_source_that_was_erased_shows_no_text` (`thread`), `test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing` |
| M17 | `src/probos/ward_room/models.py` | `WHEN NEW.action = 'erase'` | `WHEN 1` | `test_the_marker_and_the_erase_are_one_statement` |
| M18 | `src/probos/ward_room/models.py` | `SET body = '', origin_ref = NULL, deleted = 1,` | `SET body = '', deleted = 1,` | `test_the_marker_and_the_erase_are_one_statement` |
| M19 | `src/probos/ward_room/models.py` | `origin_ref = NULL, deleted = 1,` | `origin_ref = NULL, deleted = 0,` | `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back`, `test_the_marker_and_the_erase_are_one_statement`, `test_a_source_that_was_erased_shows_no_text` (`post`) |
| M20 | `src/probos/ward_room/service.py` | `await empty_log(self._connection_factory, self.db_path)` | `pass` | `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back`, `test_an_erased_thread_takes_its_replies_and_every_copy`, `test_a_record_that_only_the_archive_holds_is_erased`, `test_every_archive_file_and_line_is_read`, `test_a_failure_in_the_archive_step_is_finished_by_the_same_request`, `test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it` |
| M21 | `src/probos/ward_room/service.py` | `await self._db.execute("PRAGMA secure_delete=ON")` | `await self._db.execute("PRAGMA secure_delete=OFF")` | `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back`, `test_an_erased_thread_takes_its_replies_and_every_copy`, `test_a_record_that_only_the_archive_holds_is_erased`, `test_every_archive_file_and_line_is_read`, `test_a_source_that_was_erased_shows_no_text`, `test_a_failure_in_the_archive_step_is_finished_by_the_same_request`, `test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it`, `test_an_episode_read_that_fails_is_said`, `test_a_second_id_under_the_same_name_is_refused`, `test_without_an_episodic_memory_the_list_is_missing_and_not_empty`, `test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing` |
| M22 | `src/probos/ward_room/threads.py` | `async with self._prune_lock:  # AD-1445: the erase and a retention pass, one at a time` | `if True:` | `test_an_erase_holds_the_lock_of_the_prune` |
| M23 | `src/probos/routers/security.py` | `@router.post("/forget", dependencies=[Depends(require_crew_scope)])` | `@router.post("/forget")` | `test_a_configured_token_guards_both_routes` (`forget`) |
| M24 | `src/probos/routers/security.py` | `dependencies=[Depends(require_crew_scope), Depends(_refuse_non_finite_numbers), Depends(_refuse_a_repeated_member)],` | `dependencies=[Depends(_refuse_non_finite_numbers), Depends(_refuse_a_repeated_member)],` | `test_a_configured_token_guards_both_routes` (`ward-room`) |
| M25 | `src/probos/routers/security.py` | `_FULL_ID = r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$"` | `_FULL_ID = r"^[0-9a-f-]+$"` | `test_only_one_whole_id_is_taken` (`the-start-of-an-id`) |
| M26 | `src/probos/routers/security.py` | `if (self.post_id is None) == (self.thread_id is None):` | `if False:` | `test_only_one_whole_id_is_taken` (`both`, `none`) |
| M27 | `src/probos/routers/security.py` | `model_config = {"extra": "forbid"}  # AD-1445: another field is an error, never ignored` | `model_config = {}` | `test_only_one_whole_id_is_taken` (`a-text-beside-it`) |
| M28 | `src/probos/knowledge/erasure.py` | `if record_id in text:` | `if text:` | `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back`, `test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing` |
| M29 | `src/probos/routers/security.py` | `except Exception as exc:  # AD-1445: the erase is done; the answer says that the list is missing` | `except LookupError as exc:` | `test_an_episode_read_that_fails_is_said` |
| M30 | `src/probos/routers/security.py` | `Depends(_refuse_a_repeated_member)` | `Depends(_refuse_non_finite_numbers)` | `test_a_second_id_under_the_same_name_is_refused` |
| M31 | `src/probos/knowledge/erasure.py` | `raise LookupError("no episodic memory: what it and its archive hold cannot be listed")` | `return {record_id: [] for record_id in found}` | `test_without_an_episodic_memory_the_list_is_missing_and_not_empty` |
| M32 | `src/probos/routers/security.py` | `return {label: found.get(one) for label, one in names.items()}` | `return {label: found[one] for label, one in names.items() if one}` | `test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing` |
| control | `src/probos/ward_room/erase.py` | `#: Milliseconds the emptying of the log waits for readers of the database.` | `#: Milliseconds the emptying of the log waits for readers.` | `none` |

Thirty-two mutants and the control. M1 to M29 keep their numbers. M30 to M32 are new. M24 has a new Old and New text, and M29 a new New text (a missing memory now raises a `LookupError`, which `KeyError` would let through in every test without a memory). M1, M16, M21 and M28 redden the new tests too. M19's Old text is a part of M18's line, and M30's a part of M24's; each stands once too. Three rules have no mutant, because no test can see them: the `fsync` before the replace, the commit in the `finally` of step 2, and that a cancel waits. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the six source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command. **`PROBOS_NATS_ENABLED` is unset or `false` for every command of sections 4 and 7:** `tests/conftest.py` keeps a value that it finds, and some files of these groups start a whole ship.

| Group | Files |
|---|---|
| G1 the change and the Ward Room | `test_ad1445_ward_room_erase`, `test_ad1443_reply_source_and_edit_history`, `test_ward_room`, `test_ward_room_dms`, `test_ward_room_identity_keys`, `test_ad1347_s4_ward_room_lookup`, `test_ad1347_s4_chain_lookup`, `test_ad1437_crew_read_open_channels`, `test_ad1440_look_into_an_open_room`, `test_bf1020_s2_whole_post_lookup`, `test_bf1180_retention_counts_the_time_the_ship_ran`, `test_ad613_wardroom_performance`, `test_ad615_wardroom_db_hardening`, `test_ad1229_receipt_facts`, `test_ad1229_message_receipts`, `test_ad819_rebuild_episodic`, `test_bf984_rebuild_binding`, `test_bf903_ward_room_scope`, `test_api_wardroom` |
| G2 the erase of episodes, and the guard | `test_erasure_manager`, `test_bf868_erasure_declared_fields`, `test_bf905_erasure_live_scan`, `test_bf939_forget_route`, `test_ad1340_s1_erasure`, `test_ad1340_s1b_erasure_reaches_the_knowledge_store`, `test_ad1340_s2a_lookup_route`, `test_ad1340_s2b_restore_route`, `test_ad1341_s3_erasure_cascade`, `test_ad1341_s4_exit_note_erasure`, `test_ad1341_s5_continuous_promotion`, `test_ad722b_1_crew_scope_auth`, `test_bf908_crew_scope_token`, `test_ad1025b_path_anchoring` |
| G3 the censuses of writes | `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_writes`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_service` |
| G4 the tests that read the changed files as text, or make their tables | `test_bf164_stale_unread_dm`, `test_graduated_zones`, `test_bf903_seam_was_open`, `test_ad529_contagion_firewall`, `test_bf1021_content_firewall_ids`, `test_ad616_router_hot_path`, `test_bf791_bf792_bypass_egress`, `test_bf925_event_log_window`, `test_bf984_recall_gate_coverage` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1256_store_registry`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad680_public_runtime_api`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/`.** (1) By name: `security/forget`, `_FORGET`, `ErasureManager`, `prune_old_threads`, `mod_actions`, `post_earlier_bodies`, `secure_delete`, `_write_archive_sync`, `INSERT INTO` for `posts` and `threads`. (2) By path: `ward_room/` with `threads`, `service`, `models` and `lookup`, `routers/security`, `knowledge/erasure`, and `getsource(` of their classes. **The path search found the two censuses of T-2 to T-5; the search by name had missed them.** It also searched `docs/development` and `scripts` for the same paths: `store-baseline.yaml` lists tables, and none is added; `architecture-baseline.yaml` records `WardRoomService` and `ThreadManager` as over both size triggers already. The search ran in the drafting worktree, which is older than the tip; every file that a block changes was read at the tip.

**Who calls `/forget`: a third search, by the route's path.** The first text had put `test_ad1340_s2b_restore_route` into G2 by its name and had not read its call, so the first chain run found it. This search is for `/forget`, `_FORGET`, `forget_route`, `request_erasure` and `api/security` in all of `tests/`, in the drafting worktree; `git diff` of `tests/` from there to the tip adds no line with `forget` or `request_erasure`. The files that call the route are exactly these eight, all in G2:

| File | Its ship's token at the call | Needs the header |
|---|---|---|
| `test_ad1340_s1b_erasure_reaches_the_knowledge_store` | none (`_runtime(rig.root, rig.em)`) | no |
| `test_ad1340_s2a_lookup_route` (`:648`) | `_TOKEN` | **yes, T-6** |
| `test_ad1340_s2b_restore_route` (`:540`) | `_TOKEN` (`:521`) | **yes, T-7** |
| `test_ad1341_s3_erasure_cascade` | none | no |
| `test_ad1341_s4_exit_note_erasure` | none | no |
| `test_ad1341_s5_continuous_promotion` | none | no |
| `test_bf905_erasure_live_scan` | none (`create_app(_runtime(root, em))`) | no |
| `test_bf939_forget_route` | none | no |

`test_ad1340_s2b_restore` names another route of `/api/security` and does not call this one. No file of `ui/src`, `ui/e2e` or `scripts` calls it.

**What it does not cover.** The groups are a choice, not the full set. The broad gate runs them all.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_config_reference.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document is out of date, stop and report which. The settings snapshot of the UI's end-to-end tests is left alone, as in AD-1440.

**Reviewer's checklist (properties to verify).** (a) No path of the route deletes by anything but one whole id, and a name given twice is refused on this route only. (b) Every line of every archive file is read before anything changes, and a line without the shape of section 2.5 refuses the request; an empty id passes (F5). (c) After step 2 the same request does what a failed step left. A list of episodes that could not be made is `null`, never short or empty. An error of the database or of the statistics is a plain 500 (F7). (d) No copy of the text is left in `post_earlier_bodies`, in the database's log or in a file that the lookup reads. (e) No log call that this change adds, no error of it and no marker holds a text or a hash of one; the archive reader that the list of episodes uses can log a stored value (F6). (f) A line of another thread is written back as the same bytes. (g) Nothing but the route calls `erase_record`, and nothing but its marker fires the trigger. (h) Without a token, and with a keyring that can be read, `/forget` answers as before, and the two callers with a token are T-6 and T-7. (i) No text says that the issue is done, or that episodes, quotes or backups are erased.

## 8. Pull request paragraph

> **The Captain can erase one Ward Room post or thread by its id, live and in every archive file.** His right to erase reached episodes and never the Ward Room, so a rebuild of the episodic memory could bring a forgotten text back.
>
> `POST /api/security/forget/ward-room` takes exactly one whole `post_id` or `thread_id`. A reply keeps an empty row that is marked deleted, without its earlier texts; a thread goes with its replies. Every monthly archive file is read, and one that holds the text is written again. One marker stays, with ids and a time and no text. When an archive file or the log could not be finished, the answer says so, and the same request does the rest.
>
> The answer says what was removed, which episodes name the record, and what is not covered: those episodes, quotes, backups, the journal, the chat transcripts and the disk's freed space. A list of episodes that could not be made is `null`, never empty. An archive file that cannot be read, or a line without the shape of a record, refuses the request, and nothing is erased.
>
> `/forget` now asks for the crew-scope token when one is configured, as the archive routes beside it do. There is no setting: nothing is erased without a request.
>
> Two censuses of writes gain the new module, and two existing tests send their token. Three gaps that only an injected fault reaches are recorded on the issue and not repaired here.
>
> AD-1445. Refs #2359.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **Slice 1 is in. This issue stays open for slice 2, the text finder.**
>
> - **Erase one post or one thread by its id: met,** in the live store and in every archive file, with a marker and no text.
> - **"A rebuild brings forgotten text back": met for a record that is erased here.** A rebuild still makes episodes of every Ward Room text that is not erased.
> - **`/forget` is guarded: met.** One case changes without a token: a keyring that cannot be read now refuses it, as on the routes beside it.
> - **Freed bytes: met for the database from this version on.** `secure_delete` alone was not enough: the database's write-ahead log kept the text, so the erase empties it.
> - **One difference from the text above.** A source that names an erased thread reads as `unseen`. A source that names an erased reply reads as `[deleted]`, which is how AD-1443 shows any deleted reply. No erased text is shown in either.
> - **Not met, and not claimed:** finding a record by its text (slice 2).
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Limits.** Not covered: episodes (the answer lists those that name the record), quotes, backups and the copies that a full reset keeps, the journal, the chat transcripts, the logs, what a crew member is working on now, the disk's freed space, and a screen that is already open. An archive file that cannot be read, or a line without the shape of a record, refuses every erase until it is repaired by hand. The time that the list of episodes takes on the live memory is not measured. The screens show an erased reply as an empty message.
>
> **The list of episodes.** A list that could not be made is `null`, never empty. `episodes` is `null` when a read failed or when the ship has no episodic memory. `naming_the_thread` is `null` when a reply's request is repeated and nothing says any more which thread the reply was in. If you erased the thread by a request of its own, repeat that request for the list. If retention removed the thread while the Ward Room's archive was off (`archive_enabled: false`), a request for the thread answers 404 and there is no other way to the list: only an earlier answer, from while the thread was still held, can have it. No route lists episodes by a thread's id, and slice 2 will find Ward Room records, not episodes. Those episodes stay, and `/forget` takes each by its own id. An episode that only the knowledge store holds is listed only if that store is open and its copy repeats the id, because a copy is written without the episode's anchors.
>
> **Recorded, not repaired.** The review found three gaps that only an injected fault reaches. They stay on this issue:
>
> 1. **An empty id in an archive line passes the check** (`_record_of` in `ward_room/erase.py`), although the lookup takes no line with an empty thread or channel id for a record (`ward_room/lookup.py`, `_archived_candidates`). The prune writes no such line. Smallest repair: ask for ids that are not empty, with a case each.
> 2. **An archived episode that cannot be made again is logged with its traceback,** which can quote a stored value (`cognitive/episodic.py`, `iter_archived_episodes`, `exc_info=True`). The reader is older than this change, and the list of episodes uses it. Smallest repair: log the exception's type.
> 3. **The statistics are counted again after a finished erase** (`ward_room/service.py`, `erase_record`). If that fails, the answer is a plain 500 although all is erased, and the same request then answers 200. Smallest repair: drop the kept counts, so that the next reader counts.
>
> **For the Captain. When to erase is your decision; no code of the ship calls this route by itself, and an erase cannot be undone.** Whether an agent's tool could reach the route while no token is configured was not traced. Send `{"post_id": "<whole id>"}` or `{"thread_id": "<whole id>"}` to `POST /api/security/forget/ward-room`, then read `episodes` in the answer and use `/forget` for the ones you want gone. Forgetting an agent's memory leaves that agent's Ward Room posts in place.

The orchestrator then writes slice 2 at the top of #2359 and leaves the issue open.

## 10. Acceptance criteria

- [ ] **Issue line 1:** one route, one whole id, guarded, and `/forget` guarded too (T-1: `test_only_one_whole_id_is_taken`, `test_a_second_id_under_the_same_name_is_refused`, `test_an_unknown_id_and_an_opening_posts_id_as_a_reply_are_not_found`, `test_a_configured_token_guards_both_routes`, `test_a_ward_room_that_is_not_open_says_so`; without a token, the files of G2).
- [ ] **Issue line 2:** a reply is blanked and marked, and no earlier text is left (T-1: `test_the_marker_and_the_erase_are_one_statement`, `test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back`).
- [ ] **Issue line 3:** a thread goes with its replies, votes and earlier texts (T-1: `test_an_erased_thread_takes_its_replies_and_every_copy`).
- [ ] **Issue line 4:** one marker for each accepted request, without a text (T-1: the two tests of line 2, `test_a_record_that_only_the_archive_holds_is_erased`).
- [ ] **Issue line 5:** every archive file, every copy, the lock, and no line without a record's shape passed over (T-1: `test_every_archive_file_and_line_is_read`, `test_a_line_that_is_no_record_refuses_the_request_and_nothing_changes`, `test_an_erase_holds_the_lock_of_the_prune`, the two tests of a held file).
- [ ] **Issue line 6:** freed bytes are overwritten and the log is emptied (T-1: `test_it_refuses_what_it_could_not_finish`, `test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it`, the byte search of the chain test).
- [ ] **Issue line 7:** the answer gives the counts, the episodes and what is not covered, and says when a list could not be made (T-1: the chain test, `test_an_episode_read_that_fails_is_said`, `test_without_an_episodic_memory_the_list_is_missing_and_not_empty`, `test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing`).
- [ ] **The failure between two steps** is finished by the same request (T-1: `test_a_failure_in_the_archive_step_is_finished_by_the_same_request`).
- [ ] **The source:** `unseen` for a thread, `[deleted]` for a reply, and no text (T-1: `test_a_source_that_was_erased_shows_no_text`).
- [ ] **The text finder is not in this slice,** and no text says that it is.
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows fourteen paths: this contract, six under `src/`, seven under `tests/`. `config/system.yaml` is not among them.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2359 stays open, with the comment of section 9, which carries F5, F6 and F7 (section 2.10).
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 21 SEARCH/REPLACE blocks: 12 in `src/` (S-2 one, S-3 two, S-4 three, S-5 two, S-6 four), 0 in `docs/`, 7 in `tests/` (T-2 one, T-3 two, T-4 one, T-5 one, T-6 one, T-7 one) and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-1, T-1). Paths: fourteen in C1, four in C2, eighteen in all. Generated files in C1: none. Date placeholders 2 in the tracker blocks. T-1 21 functions, 37 cases (37 red, 0 green on the base); mutants 32 (M1 to M32; every anchor is one line), control 1, slow 0. Focused groups 6 (G1 to G6), with 19, 14, 6, 9, 13 and 1 files.

**Batching:** it stands alone, one gate and one pull request, after the merges of AD-1442, AD-1443 and AD-1444.

## 11. What this does not change

What `/forget` erases; the prune, its retention and its archive format; the lookup and its limits; AD-1443's rules for a source; `probos rebuild-episodic`; episodes, their archive and the knowledge store; backups; events; the screens; tools; trust; `config/system.yaml`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `e5c511c4e8b916926fbbc06e7ca55d382f36ea54`, tree `b8baf13dd9881345fb23753cc2bcc8f412d1a463`)

The changed files, the tests of T-3, T-5, T-6 and T-7 and the censuses were read with `git show` at the tip. A search over all of `src/probos` or `tests` ran in the older worktree.

| Claim | Evidence (file: search string) |
|---|---|
| `/forget` has no guard; the routes beside it have one | `routers/security.py`: `@router.post("/forget")`; `dependencies=[Depends(require_crew_scope), Depends(_refuse_non_finite_numbers)]` twice |
| Without a token the guard passes, and a keyring that cannot be read refuses | `routers/auth.py`: `if crew_scope_locked(runtime):`, `if not expected:`; `credential_store.py`: `def crew_scope_locked` |
| Two existing tests send `/forget` without their ship's token | `tests/test_ad1340_s2a_lookup_route.py:648` and `tests/test_ad1340_s2b_restore_route.py:540`: `forgotten = await _post(` under a `_runtime(` with `token=_TOKEN`; the other six files of section 7's table use the default `token: str = ""` |
| The framework keeps the last of two equal names, and parses before the dependencies run | `fastapi/routing.py:409-425` (`body_bytes = await request.body()`, `json_body = await request.json()`), then `:457` `solve_dependencies(`; `starlette/requests.py:265`: `self._json = json.loads(body)` |
| The raw body is cached, so a second reading takes nothing from the network | `starlette/requests.py:255-260`: `if not hasattr(self, "_body"):`, `return self._body` |
| A body without a JSON content type is not parsed, so the raw-text test must send the header | `fastapi/routing.py:412-426`: `body = body_bytes` |
| A ship can run without an episodic memory and with a knowledge store | `runtime.py:1116`: `self.episodic_memory = episodic_memory  # None = disabled`; `startup/cognitive_services.py:592`: `if config.knowledge.enabled:` |
| A copy in the knowledge store has no anchors | `knowledge/store.py:165-178`, `store_episode`: eight fields from `id` to `duration_ms`; the file's search for `anchors` finds only the reads in `load_episodes` |
| A reply's marker holds no thread id | `ward_room/models.py:215-224`: the columns of `mod_actions`; S-1's `INSERT` gives the reply as `target_id` |
| Retention can remove a thread without an archive file | `config_models/crew.py:331`: `archive_enabled: bool = True`; `ward_room/threads.py:1271-1272`, `_archive_file`: `if not self._prune_config.archive_enabled:`, `return None`; `:1265`, `run_prune`; `:1160`, `_prune_batch`: `if archive_path and records:`, with the `DELETE FROM threads` at `:1166` outside that condition |
| F5, F6 and F7 | the evidence column of section 2.10, each read at the tip |
| A rebuild takes every thread and every post that is not deleted | `maintenance/rebuild_episodic.py`: `def _iter_wardroom_rows`, `WHERE deleted = 0` |
| A change of a body copies the old one | `ward_room/models.py`: `CREATE TRIGGER IF NOT EXISTS posts_edit_keeps_the_earlier_body AFTER UPDATE OF body ON posts` |
| A thread's delete takes posts and votes; a post's delete takes its earlier texts | `ward_room/models.py`: `threads_delete_takes_posts_and_votes`, `posts_delete_takes_earlier_bodies` |
| All writers share one connection and its commits | `ward_room/models.py`: `All writers share one connection and its`; `ward_room/service.py`: `db=self._db,` in `start` |
| An opening post is the thread's row | `ward_room/models.py`: `CREATE TABLE IF NOT EXISTS threads` with `body TEXT NOT NULL` |
| Ids are `str(uuid.uuid4())` | `ward_room/messages.py`: `id=str(uuid.uuid4()), thread_id=thread_id`; `ward_room/threads.py`: `import uuid` |
| The prune's lock, its writer and its line | `ward_room/threads.py`: `self._prune_lock = asyncio.Lock()`, `def _write_archive_sync`, `def _archive_lines` |
| The service hands the archive directory to the threads | `ward_room/threads.py`: `self._archive_dir = archive_dir`; `startup/communication.py`: `await ward_room.start_prune_loop(config.ward_room, archive_dir)` |
| The lookup's limits | `ward_room/lookup.py`: `MAX_ARCHIVE_FILES = 12`, `MAX_ARCHIVE_BYTES = 256 * 1024 * 1024`, `MAX_LINE_BYTES = 4 * 1024 * 1024` |
| A deleted source is shown as `[deleted]`, not as `unseen` | `ward_room/lookup.py`: `text = "[deleted]" if reply.deleted else reply.body` in `_post_origin` |
| The archives set the pragma and refuse to open without it | `cognitive/episode_archive.py`: `episode_archive_secure_delete_unavailable`; `knowledge/archive_store.py`: `secure_delete is unavailable`; `knowledge/archive_ledger.py`: `PRAGMA secure_delete=ON`, without a check |
| The Ward Room runs with a write-ahead log | `ward_room/service.py`: `PRAGMA journal_mode=WAL` |
| A test reads `service.py` line by line for its pragmas, so the wait for the log stands in `erase.py` | `tests/test_ad615_wardroom_db_hardening.py`: `if "busy_timeout=5000" in line:` |
| `ErasureManager` is at its method limit | `knowledge/erasure.py`: `stays within the SRP review trigger of 15 direct methods` |
| Episodes keep the thread's id and the reply's | `ward_room/messages.py`: `source_origin_id=f"wr-post:{post.id}"`; `cognitive/episodic.py`: `AnchorFrame(**json.loads(anchors_raw))` |
| A copy in the knowledge store is no dataclass | `knowledge/store.py`: `copy = SimpleNamespace(` |
| Each SEARCH stands once at the tip | `git show` of each file, with `grep -n -F` for its telling line |
| What overlaps with AD-1443 | `git diff --stat 34bf935ce484adff7811d84cba7010b65c24816e` to the tip: `ward_room/models.py`, `service.py`, `threads.py` and `lookup.py`. The blocks here stand on its trigger, its column and its table; no block changes a line of it |
| What overlaps with AD-1442 and AD-1444 | the same command: the trackers and the ledger pair only |

## 14. Absence Verified (2026-12-31)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing sets `posts.deleted`, and nothing writes `mod_actions` | search in `src/probos` for `mod_actions` | the table and its index in `ward_room/models.py` | yes; the consult's `SET deleted` and `deleted = 1` gave no more |
| No code path removes one post | `git show` of `threads.py` and `messages.py`, both read for `DELETE FROM` | `_prune_batch` only, which deletes threads | yes |
| `/forget` has no guard | `git show` of `routers/security.py`, `grep -n -F '@router.post("/forget")'` | one line, without `dependencies` | yes |
| `secure_delete` is not set under `ward_room/` | search for `secure_delete` in all `*.py` | the two archives, the ledger, a declaration, the command line and tests | yes |
| No other caller runs the prune outside its lock | search for `prune_old_threads` in `src/probos` | its definition and the service's delegate; the ship's passes use `run_prune` | yes |
| No screen reads a post's deleted flag | search in `ui/src` for `.deleted` | the skill library and a sidebar of chats | yes |
| The number and the module are free | `git log --all --oneline --grep=AD-1445`; `git show` of the tip's `ward_room/` listing in the diff | no hit | yes |
| No other test file calls `/forget` | search in `tests/` for `/forget`, `_FORGET`, `forget_route`, `request_erasure` and for `api/security`; `git diff` of `tests/` to the tip, `grep` for added lines with `forget`, `FORGET` or `request_erasure` | the eight files of section 7's table, and `test_ad1340_s2b_restore`, which does not call it; no added line | yes |
| No shared helper refuses a repeated name | search in `src/` for `object_pairs_hook` | five private ones: `audio/expressive/protocol.py`, `audio/hearing/protocol.py`, `cognitive/crew_verifier.py`, `cognitive/repair_candidate.py`, `work_item_steps.py` | yes; none is public, so the route has its own three lines |
| No route lists episodes by a thread's id | search in `src/probos/routers` for `episodic_memory` (the older worktree); `git show` of the tip's `routers/security.py`, `memory_graph.py` and `perception.py`, `grep` for their parameters and their use of the memory | reads: `/archive/lookup` (an episode's id, or an agent and a time), the memory graph (an agent; it groups by thread and takes no thread id), `agents.py` (an agent); `/forget` takes an id and lists nothing; the others store an episode or show the memory's state | yes, for the routers; tools and the command line were not searched |

**Not verified:** I ran nothing, so every result above is a reading. That SQLite leaves no byte of the text in a page that it reorganized is what the byte search of the chain test asks of this build of SQLite; no general claim is made. I read no live data: how large the archive is, whether it holds a line that is no record, and whether an id there has another form, is not known. Whether an agent's tool can reach this route without a token was not traced; `/forget` is in the same position today.

**Existing names that hold one of the letter groups this contract avoids:** `close` and `closed` of a connection and of an open file (S-1, T-1), and the directory `tests/fixtures/` (T-2, T-4).

## 15. Prior Art and Blind Spots

Two outside searches. SQLite's documentation on [write-ahead logging](https://www2.sqlite.org/wal.html) and a note on [secure delete in SQLite](https://antonz.org/sqlite-secure-delete/) (both read from the search results only): with a write-ahead log, old content can stay in the log after `secure_delete`, until the log is moved and emptied. **Adopted:** step 4. **Not taken:** a `VACUUM` around it. Matrix's redaction keeps an event and drops its content ([the fields a redacted event keeps](https://docs.rs/ruma-events/0.33.0/src/ruma_events/room/redaction.rs.html)); [SYN-216](https://matrix.org/jira/browse/SYN-216) asked that the media which an event points to go too (both from the search results only). **Adopted:** the row of a reply stays without its text, and the answer lists what it does not reach. From inside: AD-754 (the right to erase), AD-1341 (a marker without content), BF-1180 (one statement for one thread), AD-1443 (the earlier texts). `docs/research/reference-projects.md` was not examined; considered, deferred.

- **An archive file that cannot be read, or one line without the shape of section 2.5, refuses every erase** until it is repaired by hand. That is the issue's rule and the safe one. A line with an empty id passes (F5). How to repair a line is not part of this slice; considered, deferred.
- **An author can edit an erased reply.** `edit_post` does not look at the deleted flag. The new text is a new act of that author, the lookup still shows the reply as deleted, and the same request erases it again.
- **Readers that do not look at the deleted flag** get an empty text: the thread view, the author's own posts, the flat list of a thread. None of them can show what is gone.
- **A thread's erase does not tell the router.** Its counters for that thread stay in memory until a restart. They hold ids and numbers.
- **A copy in the knowledge store has no anchors.** An episode that only that store holds is therefore rarely listed, and the next start makes it live without them. That is older than this change; considered, deferred.
- **The archive files hold deleted lines on the disk.** A replaced file's space is given back, not overwritten. The answer says so.
- **A ship that deletes a lot now writes more,** because freed bytes are overwritten. The cost for a prune is not measured.
