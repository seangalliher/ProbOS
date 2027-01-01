"""AD-1347 S4 (#1627): one Ward Room thread or post by id, live or in the prune archive.

Crew asked the Captain for reads such as "thread 51d91a7d" or "was that post deleted".
A thread older than ``ward_room.retention_days`` is pruned from the database into the
monthly ``ward_room_archive_<month>.jsonl`` files (AD-416), and nothing read them back.

``WardRoomRecordLookup`` is that read. It finds candidates by id prefix (the live
``threads`` and ``posts`` tables, then a bounded scan of the archive) and keeps only the
ones the asker may see (AD-1437, #2315). A record in a ship, department or custom channel is
open to anyone aboard, whatever the rank or department: a member of at least one channel that
is not a DM. A DM record is open to a member of that channel and to an author of the thread
or of a post in it (AD-485's Captain DM channels are created with no membership rows), and
to no one else. Reading makes nobody a member. A record the asker may not see is
reported exactly as one that does not exist. A blank asker, a visiting officer and a
sovereign id that resolves to no slot are refused: no one is assumed.

Bounds: an id of 8 to 36 characters; at most ``MAX_RAW_MATCHES`` raw matches from each
live table and from the archive scan, a safety bound that service-made uuid4 ids do not
reach; visibility is checked before anything is counted, and ``MAX_LISTED`` of the visible
matches are listed. The newest ``MAX_ARCHIVE_FILES`` files, ``MAX_ARCHIVE_BYTES`` read in
all and ``MAX_LINE_BYTES`` per record, its newline included; ``MAX_RENDER_CHARS`` of text.
A search that stops at a bound says so. Read-only: it writes nothing and emits no event, save at most one audit row in
the EventLog for a reply whose source is an event (AD-1447).

AD-1440 (#2338): ``list_room`` lists the newest live threads of one room by the room's name: id, author, times, reply
count and title, and no post text. A room is a channel that is neither a DM nor archived. ``_visible`` decides about
the room as it decides about a record in it. At most ``MAX_ROOM_THREADS`` are listed, and the rest are counted.

BF-1020 S2 (#1931): a found record's own text (a post's body, or a thread's opening post) is
shown as stored, in sections of ``SECTION_CHARS`` characters from an offset, each opened by a
line that gives its characters, the total and the offset of the next section. A thread's
replies are listed from the start only, each cut to ``MAX_BODY_CHARS`` and marked with the
first 8 characters of its id, so any one of them can be looked up whole. Text over
``MAX_RENDER_CHARS`` ends with a line that says it stops there. The offset only picks
characters of a record the visibility check already returned.
``lookup_grounding`` and ``LookupGrounding`` keep, in memory only, the ids a found answer gave
its reader, which ``WardRoomService`` adds to the content firewall's context for that reader's posts.

AD-1443 (#2320): a found reply shows its source above its text, and what it said before its edits below it. The source is
asked for as this reader, by the rules that guard a post or a record (``_origin_of``): one the reader may not see and one
that is gone give the same line. ``readable_origin`` is the same question for an author who names a source.

AD-1447 (#2320): a source can be an event. The EventLog's governed read decides, and it leaves at most one audit row in
the EventLog for each such read. An event later than the reply that names it is no source of it.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO, Protocol

from probos.visiting_officers import is_visiting_identity
from probos.ward_room.origins import (
    ORIGIN_EVENT,
    ORIGIN_NONE,
    ORIGIN_POST,
    ORIGIN_SHOWN,
    ORIGIN_UNSEEN,
    OriginView,
    RecordOriginReader,
    parse_origin,
)

logger = logging.getLogger(__name__)

ARCHIVE_GLOB = "ward_room_archive_*.jsonl"
MAX_REF_CHARS = 36
MAX_RAW_MATCHES = 32  # a safety bound that service-made uuid4 ids do not reach
MAX_LISTED = 4
#: AD-1440 (#2338): threads of a room one look lists; no caller can ask for more.
MAX_ROOM_THREADS = 12
#: AD-1440: characters of an author's name in that list. With 80 for the room's name and for each title, a full list
#: under COMPOSE's heading is at most 2,952 characters while no count in it has more than ten digits.
MAX_ROOM_AUTHOR_CHARS = 24
MAX_ARCHIVE_FILES = 12
MAX_ARCHIVE_BYTES = 256 * 1024 * 1024  # BF-1180 (#2337): 64 MiB, until the archive reached 62 MB before its backlog
MAX_LINE_BYTES = 4 * 1024 * 1024
MAX_POSTS_SHOWN = 12
MAX_BODY_CHARS = 400
#: BF-1020 S2: a section, a thread's header lines and 12 reply previews come to about 10,400 characters.
MAX_RENDER_CHARS = 12000
#: BF-1020 S2: characters of a record's own text per lookup; read_record's section size (a test holds the two equal).
SECTION_CHARS = 4000
#: BF-1020 S2: the largest offset taken, as read_record takes it.
MAX_OFFSET = 999_999_999
#: BF-1020 S2: seconds the ids of a found record stay grounded for its reader's posts (LookupGrounding).
GROUNDING_TTL_SECONDS = 3600.0
#: BF-1020 S2: the most ids LookupGrounding holds per reader; a found thread gives at most 1 + MAX_POSTS_SHOWN.
MAX_GROUNDED_PER_READER = 64

LOOKUP_FOUND = "found"
LOOKUP_NOT_FOUND = "not_found"
LOOKUP_AMBIGUOUS = "ambiguous"
LOOKUP_INVALID_REF = "invalid_ref"
LOOKUP_REFUSED = "refused"
LOOKUP_UNAVAILABLE = "unavailable"
LOOKUP_LISTED = "listed"  # AD-1440: a room's threads
LOOKUP_NO_ROOM = "no_room"  # AD-1440: no such room, or none this asker may look into; the two read the same
LOOKUP_OUTCOMES: frozenset[str] = frozenset({
    LOOKUP_FOUND, LOOKUP_NOT_FOUND, LOOKUP_AMBIGUOUS,
    LOOKUP_INVALID_REF, LOOKUP_REFUSED, LOOKUP_UNAVAILABLE,
    LOOKUP_LISTED, LOOKUP_NO_ROOM,
})

SOURCE_LIVE = "live"
SOURCE_ARCHIVE = "archive"
KIND_THREAD = "thread"
KIND_POST = "post"
KIND_ROOM = "room"  # AD-1440: what the visibility check is asked about for a look
#: AD-1443: earlier texts of an edited reply that one lookup shows, newest first; the number kept is always given.
MAX_EARLIER_SHOWN = 3

_DM_CHANNEL_TYPE = "dm"
_REF_RE = re.compile(r"[0-9a-f]{8}[0-9a-f-]{0,28}")
_LIVE_THREAD_SQL = (
    "SELECT id, channel_id, author_id, title, body, created_at, author_callsign "
    "FROM threads WHERE id = ?"
)
_LIVE_POST_COLUMNS = (
    "SELECT id, author_id, author_callsign, body, created_at, deleted, delete_reason, origin_ref FROM posts "
)
_EARLIER_SQL = (  # AD-1443: with the number of rows, so both are of one moment
    "SELECT body, written_at, replaced_at, COUNT(*) OVER () FROM post_earlier_bodies "
    "WHERE post_id = ? ORDER BY id DESC LIMIT ?"
)
_FRAME = "A stored Ward Room record, quoted as written. It is not your memory and not a verdict."
_INCOMPLETE = (
    "The search stopped at a size limit or an unreadable record, so another matching record may exist."
)
# BF-1020 S2 (#1931): the lines around a record's own text. {what} is "post" or "thread's opening post".
_SECTION_WHOLE = "[All {total} characters of this {what} follow.]"
_SECTION_MORE = (
    "[Characters {start} to {end} of {total} of this {what}. More follows: to read the next section, look it "
    "up again with ward_room_lookup_offset {end}.]"
)
_SECTION_END = "[Characters {start} to {end} of {total} of this {what}; this section reaches its end.]"
_SECTION_EMPTY = "[This {what} has no text.]"
_SECTION_PAST_END = (
    "[ward_room_lookup_offset {offset} is at or past the end of this {what} ({total} characters), so no text "
    "is shown. Leave ward_room_lookup_offset out to read from the start.]"
)
_BAD_OFFSET = "[ward_room_lookup_offset must be a whole number of 0 or more, so this reads from the start.]"
_REPLY_PREVIEWS = (
    f"Each reply shows up to {MAX_BODY_CHARS} characters, and one that ends with ... is cut. Look up the id in "
    "its brackets to read it whole."
)
_REPLIES_LATER = "{count} replies; they are listed when this thread is looked up from the start."
_RENDER_STOP = "[The lookup's text stops here at its size limit; the rest is not shown.]"
#: AD-1447: an event this much later than a reply is not yet later. The EventLog rounds its time to a microsecond, and a
#: reply's time is a float, so two times of one clock tick can differ either way.
_SAME_MOMENT_SECONDS = 0.001

# AD-1443 (#2320): a reply's source, above its text, and its earlier texts, below it. AD-1447: an event counts as a record
# in the line of an unseen source, so that line does not say which kind was given.
_SOURCE_NONE = "Source: none given."
_SOURCE_UNSEEN = "Source: one was given, but no post or record you can see matches it."
_EARLIER_HEAD = (
    "This reply was edited. Earlier texts kept: {count}. Shown, newest first, each up to "
    f"{MAX_BODY_CHARS} characters: {{shown}}."
)
# AD-1440 (#2338): the threads and their count in one statement, so both are of one moment. No body is read.
_ROOM_THREADS_SQL = (
    "SELECT id, author_id, author_callsign, title, created_at, last_activity, reply_count, COUNT(*) OVER () "
    "FROM threads WHERE channel_id = ? ORDER BY last_activity DESC, id LIMIT ?"
)
_ROOM_FRAME = "Threads of an open Ward Room channel, quoted as stored. They are not your memory and not a verdict."
_OFFSET_RE = re.compile(r"[0-9]{1,9}")


@dataclass(frozen=True)
class EarlierBody:
    """AD-1443 (#2320): what a post said before one of its edits, and from when to when."""

    body: str
    written_at: float | None
    replaced_at: float | None


@dataclass(frozen=True)
class LookupPost:
    """One post as the lookup shows it. A post archived before BF-1180 carries no deletion flag."""

    post_id: str
    author_id: str
    author_callsign: str
    body: str
    created_at: float | None
    deleted: bool = False
    delete_reason: str = ""
    origin_ref: str = ""  # AD-1443: as stored; never shown as it is, because this reader may not see what it names
    earlier: tuple[EarlierBody, ...] = ()  # AD-1443: newest first, at most ``MAX_EARLIER_SHOWN``
    earlier_count: int = 0


@dataclass(frozen=True)
class LookupCandidate:
    """A thread, or one post in it, whose id starts with the asked prefix; not yet checked for visibility."""

    kind: str
    source: str
    thread_id: str
    channel_id: str
    title: str
    author_id: str
    author_callsign: str
    body: str
    created_at: float | None
    posts: tuple[LookupPost, ...]
    participants: frozenset[str]
    post_count: int
    matched_post_id: str = ""
    pruned_at: float | None = None


@dataclass(frozen=True)
class LookupMatch:
    """A candidate the asker may see, with its channel's name."""

    candidate: LookupCandidate
    channel_name: str


@dataclass(frozen=True)
class RoomThread:
    """AD-1440 (#2338): one live thread as a look lists it, without any post text."""

    thread_id: str
    author_id: str
    author_callsign: str
    title: str
    created_at: float | None
    last_activity: float | None
    reply_count: int


@dataclass(frozen=True)
class RoomListing:
    """AD-1440: a room's newest threads, at most ``MAX_ROOM_THREADS``, and how many live threads the room holds."""

    channel_name: str
    threads: tuple[RoomThread, ...]
    total: int


@dataclass(frozen=True)
class LookupResult:
    """The typed answer: ``matches`` holds visible records only; ``complete`` is False when a scan stopped at a bound."""

    outcome: str
    ref: str
    matches: tuple[LookupMatch, ...] = ()
    complete: bool = True
    listing: RoomListing | None = None  # AD-1440: what a look into a room found
    origin: OriginView | None = None  # AD-1443: what this reader sees of a found reply's source

    def __post_init__(self) -> None:
        if self.outcome not in LOOKUP_OUTCOMES:
            raise ValueError(f"AD-1347: unknown lookup outcome {self.outcome!r}")
        if self.outcome == LOOKUP_FOUND and len(self.matches) != 1:
            raise ValueError("AD-1347: a found lookup holds exactly one match")
        if self.outcome == LOOKUP_AMBIGUOUS and len(self.matches) < 2:
            raise ValueError("AD-1347: an ambiguous lookup holds at least two matches")
        if self.outcome not in (LOOKUP_FOUND, LOOKUP_AMBIGUOUS) and self.matches:
            raise ValueError("AD-1347: only a found or ambiguous lookup holds matches")
        if (self.outcome == LOOKUP_LISTED) != (self.listing is not None):
            raise ValueError("AD-1440: a listed lookup, and no other, holds a listing")


class ChannelReader(Protocol):
    """``ChannelManager``'s two reads: a channel by id, or None; and the channels an agent is a member of."""

    async def get_channel(self, channel_id: str) -> Any: ...

    async def list_channels(self, agent_id: str | None = None) -> list[Any]: ...


class MemberReader(Protocol):
    """``MessageStore.get_channel_subscriber_ids``: AD-621's members of a channel."""

    async def get_channel_subscriber_ids(self, channel_id: str) -> set[str]: ...


def normalize_ref(ref: object) -> str | None:
    """The id prefix ``ref`` names, in lower case, or None when it is not 8 to 36 id characters."""
    if type(ref) is not str:
        return None
    text = ref.strip().lower().removeprefix("#")
    return text if _REF_RE.fullmatch(text) is not None else None


def parse_offset(raw: object) -> int | None:
    """BF-1020 S2: the section offset ANALYZE asked for, in characters, or None when it is not a whole number.

    None or a blank str is 0. An int (not a bool) of 0 to ``MAX_OFFSET``, a float with no fraction in that range, or
    a str of 1 to 9 digits after stripping is that number. Anything else is None. The rules are
    ``tools/read_record_tool._parse_offset``'s; a test holds the two equal.
    """
    if raw is None:
        return 0
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if 0 <= raw <= MAX_OFFSET else None
    if isinstance(raw, float):
        return int(raw) if raw.is_integer() and 0 <= raw <= MAX_OFFSET else None
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return 0
        if _OFFSET_RE.fullmatch(stripped):
            return int(stripped)
    return None


def _text(value: object) -> str:
    return value if type(value) is str else ""


def _number(value: object) -> float | None:
    if type(value) not in (int, float) or not math.isfinite(value):
        return None
    return float(value)


async def live_candidates(db: Any, ref: str) -> tuple[list[LookupCandidate], bool]:
    """Live threads, then live posts, whose id starts with ``ref``, unfiltered.

    The flag is False when either prefix query reached ``MAX_RAW_MATCHES`` rows: more may exist.
    """
    async with db.execute(
        "SELECT id FROM threads WHERE substr(id, 1, ?) = ? LIMIT ?", (len(ref), ref, MAX_RAW_MATCHES),
    ) as cursor:
        thread_ids = [row[0] async for row in cursor]
    async with db.execute(
        "SELECT id, thread_id FROM posts WHERE substr(id, 1, ?) = ? LIMIT ?", (len(ref), ref, MAX_RAW_MATCHES),
    ) as cursor:
        post_rows = [(row[0], row[1]) async for row in cursor]
    complete = len(thread_ids) < MAX_RAW_MATCHES and len(post_rows) < MAX_RAW_MATCHES
    candidates: list[LookupCandidate] = []
    for thread_id in thread_ids:
        candidate = await _live_candidate(db, thread_id, "")
        if candidate is not None:
            candidates.append(candidate)
    for post_id, thread_id in post_rows:
        candidate = await _live_candidate(db, thread_id, post_id)
        if candidate is not None:
            candidates.append(candidate)
    return candidates, complete


async def _live_candidate(db: Any, thread_id: str, matched_post_id: str) -> LookupCandidate | None:
    """The live thread ``thread_id`` with its last posts, or with only ``matched_post_id`` when one is named."""
    async with db.execute(_LIVE_THREAD_SQL, (thread_id,)) as cursor:
        row = await cursor.fetchone()
    if row is None:
        return None
    async with db.execute("SELECT DISTINCT author_id FROM posts WHERE thread_id = ?", (thread_id,)) as cursor:
        authors = [_text(author[0]) async for author in cursor]
    async with db.execute("SELECT COUNT(*) FROM posts WHERE thread_id = ?", (thread_id,)) as cursor:
        count_row = await cursor.fetchone()
    params: tuple[Any, ...]
    if matched_post_id:
        sql = _LIVE_POST_COLUMNS + "WHERE id = ?"
        params = (matched_post_id,)
    else:
        sql = _LIVE_POST_COLUMNS + "WHERE thread_id = ? ORDER BY created_at DESC LIMIT ?"
        params = (thread_id, MAX_POSTS_SHOWN)
    async with db.execute(sql, params) as cursor:
        posts = [_live_post(post_row) async for post_row in cursor]
    posts.reverse()
    if matched_post_id and posts:  # AD-1443: for a reply that is looked up; a thread's list of replies has none
        posts = [await _with_earlier(db, posts[0])]
    author_id = _text(row[2])
    return LookupCandidate(
        kind=KIND_POST if matched_post_id else KIND_THREAD,
        source=SOURCE_LIVE,
        thread_id=_text(row[0]),
        channel_id=_text(row[1]),
        title=_text(row[3]),
        author_id=author_id,
        author_callsign=_text(row[6]),
        body=_text(row[4]),
        created_at=_number(row[5]),
        posts=tuple(posts),
        participants=frozenset(a for a in (author_id, *authors) if a),
        post_count=int(count_row[0]) if count_row else 0,
        matched_post_id=matched_post_id,
    )


def _live_post(row: Any) -> LookupPost:
    return LookupPost(
        post_id=_text(row[0]),
        author_id=_text(row[1]),
        author_callsign=_text(row[2]),
        body=_text(row[3]),
        created_at=_number(row[4]),
        deleted=bool(row[5]),
        delete_reason=_text(row[6]),
        origin_ref=_text(row[7]),
    )


async def _with_earlier(db: Any, post: LookupPost) -> LookupPost:
    """AD-1443 (#2320): ``post`` with what it said before its edits, newest first, and how many such texts are kept."""
    async with db.execute(_EARLIER_SQL, (post.post_id, MAX_EARLIER_SHOWN)) as cursor:
        rows = [row async for row in cursor]
    if not rows:
        return post
    earlier = tuple(EarlierBody(_text(row[0]), _number(row[1]), _number(row[2])) for row in rows)
    return replace(post, earlier=earlier, earlier_count=int(rows[0][3]))


async def live_room_threads(db: Any, channel_id: str) -> tuple[tuple[RoomThread, ...], int]:
    """AD-1440 (#2338): a channel's threads with the newest activity, and how many it holds. No visibility check."""
    async with db.execute(_ROOM_THREADS_SQL, (channel_id, MAX_ROOM_THREADS)) as cursor:
        rows = [row async for row in cursor]
    threads = tuple(
        RoomThread(
            thread_id=_text(row[0]),
            author_id=_text(row[1]),
            author_callsign=_text(row[2]),
            title=_text(row[3]),
            created_at=_number(row[4]),
            last_activity=_number(row[5]),
            reply_count=int(row[6] or 0),
        )
        for row in rows
    )
    return threads, int(rows[0][7]) if rows else 0


def _room_name(text: str) -> str:
    """AD-1440: a channel's name as names are compared: no leading ``#``, single spaces, one letter case."""
    return " ".join(text.split()).lstrip("#").strip().casefold()


def _room_candidate(channel_id: str) -> LookupCandidate:
    """AD-1440: the room itself, as ``_visible`` is asked about it: a record in it that nobody wrote."""
    return LookupCandidate(
        kind=KIND_ROOM, source=SOURCE_LIVE, thread_id="", channel_id=channel_id, title="", author_id="",
        author_callsign="", body="", created_at=None, posts=(), participants=frozenset(), post_count=0,
    )


def room_listing_enabled(runtime: Any) -> bool:
    """AD-1440 (#2338): whether a think may look into a room. Only a literal True counts; no runtime or setting is off."""
    config = getattr(getattr(runtime, "config", None), "ward_room", None)
    return getattr(config, "room_listing_enabled", False) is True


def scan_archive(archive_dir: Any, ref: str) -> tuple[list[LookupCandidate], bool]:
    """Archived threads and posts whose id starts with ``ref``, newest month first. Synchronous; run it off the loop.

    Returns the candidates, before any visibility check, and whether every archive file was
    read to its end. A directory nothing was pruned into yet is an empty archive. No known
    directory, an unreadable file, a record over ``MAX_LINE_BYTES`` with its newline, an
    unterminated last line (the writer ends every record with a newline, so it is torn,
    whatever it holds), a line that is not a record, or ``MAX_RAW_MATCHES`` reached makes the
    scan incomplete. Termination and length are checked before the id prefilter, so
    completeness never depends on the id asked. Never raises ``OSError`` once the directory
    check has run.
    """
    if archive_dir is None:
        return [], False
    root = Path(archive_dir)
    if not root.is_dir():
        return [], True
    try:
        files = sorted((p for p in root.glob(ARCHIVE_GLOB) if p.is_file()), key=lambda p: p.name, reverse=True)
    except OSError:
        logger.warning("AD-1347: the Ward Room archive at %s could not be listed", root, exc_info=True)
        return [], False
    complete = len(files) <= MAX_ARCHIVE_FILES
    thread_marker = b'"thread_id": "' + ref.encode("ascii")
    post_marker = b'"id": "' + ref.encode("ascii")
    budget = MAX_ARCHIVE_BYTES
    found: list[LookupCandidate] = []
    for path in files[:MAX_ARCHIVE_FILES]:
        try:
            with open(path, "rb") as handle:
                while True:
                    if budget <= 0:
                        return found, False
                    line = handle.readline(MAX_LINE_BYTES + 1)
                    if not line:
                        break
                    budget -= len(line)
                    if not line.endswith(b"\n"):  # a torn tail, or the head of an over-cap record
                        complete = False
                        if len(line) > MAX_LINE_BYTES:  # the rest of an over-cap record is still unread
                            budget = _skip_rest_of_line(handle, budget)
                        continue
                    if len(line) > MAX_LINE_BYTES:  # the cap counts the record's newline
                        complete = False
                        continue
                    if thread_marker not in line and post_marker not in line:
                        continue
                    parsed = _archived_candidates(line, ref)
                    if parsed is None:
                        complete = False
                        continue
                    found.extend(parsed)
                    if len(found) >= MAX_RAW_MATCHES:
                        return found, False
        except OSError:
            logger.warning("AD-1347: the Ward Room archive file %s could not be read", path, exc_info=True)
            complete = False
    return found, complete


def _skip_rest_of_line(handle: BinaryIO, budget: int) -> int:
    """Read past the rest of an oversized record without holding it; returns the budget left."""
    while budget > 0:
        chunk = handle.readline(MAX_LINE_BYTES)
        budget -= len(chunk)
        if not chunk or chunk.endswith(b"\n"):
            break
    return budget


def _archived_candidates(line: bytes, ref: str) -> list[LookupCandidate] | None:
    """The thread and the posts in one archive record that match ``ref``; None for a line that is not a record."""
    try:
        record = json.loads(line)
    except MemoryError:
        raise
    except Exception:  # a torn tail during an append, or a hand edit: not a record, and never fatal
        return None
    if not isinstance(record, dict):
        return None
    thread_id = _text(record.get("thread_id"))
    channel_id = _text(record.get("channel_id"))
    if not thread_id or not channel_id:
        return None
    raw_posts = record.get("posts")
    listed = [_archived_post(p) for p in raw_posts if isinstance(p, dict)] if isinstance(raw_posts, list) else []
    posts = sorted(listed, key=lambda p: p.created_at or 0.0)
    author_id = _text(record.get("author_id"))
    participants = frozenset(a for a in (author_id, *(p.author_id for p in posts)) if a)

    def _candidate(kind: str, shown: tuple[LookupPost, ...], matched_post_id: str = "") -> LookupCandidate:
        return LookupCandidate(
            kind=kind,
            source=SOURCE_ARCHIVE,
            thread_id=thread_id,
            channel_id=channel_id,
            title=_text(record.get("title")),
            author_id=author_id,
            author_callsign=_text(record.get("author_callsign")),
            body=_text(record.get("body")),
            created_at=_number(record.get("created_at")),
            posts=shown,
            participants=participants,
            post_count=len(posts),
            matched_post_id=matched_post_id,
            pruned_at=_number(record.get("pruned_at")),
        )

    matched: list[LookupCandidate] = []
    if thread_id.startswith(ref):
        matched.append(_candidate(KIND_THREAD, tuple(posts[-MAX_POSTS_SHOWN:])))
    for post in posts:
        if post.post_id.startswith(ref):
            matched.append(_candidate(KIND_POST, (post,), post.post_id))
    return matched


def one_copy_each(candidates: list[LookupCandidate]) -> list[LookupCandidate]:
    """BF-1180 (#2337): one archived copy per thread or post, the one with the most posts, then the newest.

    An archived thread that the delete left in place is archived again, whole, by a later pass that takes it. The code
    before BF-1180 deleted posts and thread apart, so a later copy it left can list fewer posts.
    """
    best: dict[tuple[str, str], LookupCandidate] = {}
    for candidate in candidates:
        key = (candidate.thread_id, candidate.matched_post_id)
        held = best.get(key)
        if held is None or (candidate.post_count, candidate.pruned_at or 0.0) > (held.post_count, held.pruned_at or 0.0):
            best[key] = candidate
    return list(best.values())


def _archived_post(raw: dict) -> LookupPost:
    kept = raw.get("earlier_bodies")  # AD-1443: oldest first; a post without any has no such key
    earlier = tuple(
        EarlierBody(_text(one.get("body")), _number(one.get("written_at")), _number(one.get("replaced_at")))
        for one in (reversed(kept) if isinstance(kept, list) else ())
        if isinstance(one, dict)
    )
    return LookupPost(
        post_id=_text(raw.get("id")),
        author_id=_text(raw.get("author_id")),
        author_callsign=_text(raw.get("author_callsign")),
        body=_text(raw.get("body")),
        created_at=_number(raw.get("created_at")),
        deleted=bool(raw.get("deleted")),
        delete_reason=_text(raw.get("delete_reason")),
        origin_ref=_text(raw.get("origin_ref")),
        earlier=earlier[:MAX_EARLIER_SHOWN],
        earlier_count=len(earlier),
    )


def masked_lookup(result: LookupResult, mask: Callable[[str], str], asked: str) -> LookupResult:
    """AD-1337 S6 (#1754): ``result`` with the texts people wrote masked whole, for ``render_lookup`` to cut.

    Titles, bodies, callsigns, deletion reasons, channel names and author ids are masked. Thread and post ids are
    not: the Ward Room makes them, and a reader looks them up again. Of several matches only the first
    ``MAX_LISTED`` are masked, which are the ones ``render_lookup`` shows.

    ``asked`` is the reference as it was given, which some answers repeat. It is masked before it is shortened:
    ``result.ref`` of a malformed one is already cut.
    """

    def shown(text: str) -> str:
        return mask(text) if text else text

    whole = shown(asked)
    ref = shown(result.ref) if whole == asked else _clip(whole, MAX_REF_CHARS + 4)

    def masked(match: LookupMatch) -> LookupMatch:
        record = match.candidate
        posts = tuple(
            replace(
                post,
                author_id=shown(post.author_id),
                author_callsign=shown(post.author_callsign),
                body=shown(post.body),
                delete_reason=shown(post.delete_reason),
                earlier=tuple(replace(one, body=shown(one.body)) for one in post.earlier),
            )
            for post in record.posts
        )
        candidate = replace(
            record,
            title=shown(record.title),
            author_id=shown(record.author_id),
            author_callsign=shown(record.author_callsign),
            body=shown(record.body),
            posts=posts,
        )
        return replace(match, candidate=candidate, channel_name=shown(match.channel_name))

    listed = tuple(masked(match) for match in result.matches[:MAX_LISTED])
    listing = result.listing
    if listing is not None:  # AD-1440 (#2338): a room's name and its threads' titles and authors, by the same rule
        listing = replace(
            listing,
            channel_name=shown(listing.channel_name),
            threads=tuple(
                replace(
                    thread,
                    author_id=shown(thread.author_id),
                    author_callsign=shown(thread.author_callsign),
                    title=shown(thread.title),
                )
                for thread in listing.threads
            ),
        )
    origin = result.origin
    if origin is not None:  # AD-1443 (#2320): a source's text and place are people's words too
        origin = replace(origin, place=shown(origin.place), text=shown(origin.text))
    return replace(result, ref=ref, matches=listed + result.matches[MAX_LISTED:], listing=listing, origin=origin)


def render_lookup(result: LookupResult, offset: int | None = 0) -> str:
    """The chain's text for ``result``: the record, or one line saying why there is none.

    "Not found" reads the same whether the record is absent or not visible to the asker. BF-1020 S2: ``offset``, an
    int of 0 or more, picks the section of a found record's own text (see ``_section_lines``); None stands for an
    asked offset that ``parse_offset`` refused, and the section then reads from the start under a line that says so.
    Other outcomes show no section. Text longer than ``MAX_RENDER_CHARS`` ends with ``_RENDER_STOP`` in place of its
    rest, and an incomplete search still ends with ``_INCOMPLETE``.
    """
    if result.outcome == LOOKUP_FOUND:
        text = "\n".join([_FRAME, *_match_lines(result.matches[0], offset, result.origin)])
    elif result.outcome == LOOKUP_AMBIGUOUS:
        more = len(result.matches) - MAX_LISTED
        text = "\n".join([
            f"More than one Ward Room thread or post you can see starts with {result.ref}; "
            "look it up again with more of its id:",
            *(_summary_line(match) for match in result.matches[:MAX_LISTED]),
            *([f"- and {more} more you can see"] if more > 0 else []),
        ])
    elif result.outcome == LOOKUP_NOT_FOUND:
        text = f"No Ward Room thread or post with id {result.ref} that you can see is in the Ward Room or its archive."
    elif result.outcome == LOOKUP_INVALID_REF:
        text = f"'{result.ref}' is not a Ward Room id: give 8 to 36 characters of a thread or post id, such as 51d91a7d."
    elif result.outcome == LOOKUP_LISTED and result.listing is not None:
        text = "\n".join(_listing_lines(result.listing))
    elif result.outcome == LOOKUP_NO_ROOM:  # AD-1440: the same words for a DM, an archived room and a missing one
        text = (
            f"'{result.ref}' is neither a Ward Room id (8 to 36 characters, such as 51d91a7d) nor an open room you can "
            "look into, such as #Engineering."
        )
    elif result.outcome == LOOKUP_REFUSED:
        text = "The Ward Room lookup could not confirm who is asking, so it returned nothing."
    else:
        text = "The Ward Room is not available, so the lookup returned nothing."
    tail = "" if result.complete else "\n" + _INCOMPLETE
    room = MAX_RENDER_CHARS - len(tail)
    if len(text) > room:
        text = text[: room - len(_RENDER_STOP) - 1] + "\n" + _RENDER_STOP
    return text + tail


def _listing_lines(listing: RoomListing) -> list[str]:
    """AD-1440 (#2338): a room's threads, one line each: the id's first 8 characters, who, when, replies, title."""
    room = f"#{_clip(listing.channel_name, 80)}"
    if not listing.threads:
        return [_ROOM_FRAME, f"{room} has no live threads."]
    lines = [
        _ROOM_FRAME,
        f"Live threads in {room}: {listing.total}. Listed, newest activity first: {len(listing.threads)}.",
    ]
    for thread in listing.threads:
        author = _clip(_who(thread.author_callsign, thread.author_id), MAX_ROOM_AUTHOR_CHARS)
        lines.append(
            f"- [{thread.thread_id[:8]}] {author}, "
            f"opened {_utc(thread.created_at)}, last activity {_utc(thread.last_activity)}, "
            f"replies: {thread.reply_count}: {_clip(thread.title, 80)}"
        )
    more = listing.total - len(listing.threads)
    if more > 0:
        lines.append(f"Not listed: {more}.")
    return lines


def _match_lines(match: LookupMatch, offset: int | None, origin: OriginView | None) -> list[str]:
    found = match.candidate
    if found.source == SOURCE_LIVE:
        where = "the live Ward Room"
    elif found.pruned_at is not None:
        where = f"the Ward Room archive (pruned {_utc(found.pruned_at)})"
    else:
        where = "the Ward Room archive"
    if found.kind == KIND_POST:
        lines = [
            f"Post {found.matched_post_id} in thread {found.thread_id}, #{match.channel_name}, from {where}.",
            f"Thread title: {_clip(found.title, MAX_BODY_CHARS)}",
            *_origin_lines(origin),
        ]
        for post in found.posts:
            lines.extend(_whole_post_lines(post, offset))
            lines.extend(_earlier_lines(post, offset))
        return lines
    lines = [
        f"Thread {found.thread_id}, #{match.channel_name}, from {where}.",
        f"Title: {_clip(found.title, MAX_BODY_CHARS)}",
        f"Opened by {_who(found.author_callsign, found.author_id)} at {_utc(found.created_at)}:",
        *_section_lines(found.body, offset, "thread's opening post"),
    ]
    if offset:  # BF-1020 S2: a later section of the opening post; the replies are listed with the first one
        return [*lines, _REPLIES_LATER.format(count=found.post_count)]
    if found.post_count > len(found.posts):
        lines.append(f"{found.post_count} replies; the last {len(found.posts)}:")
    else:
        lines.append(f"{found.post_count} replies:")
    if found.posts:
        lines.append(_REPLY_PREVIEWS)
    return [*lines, *(_post_line(post) for post in found.posts)]


def _origin_lines(origin: OriginView | None) -> list[str]:
    """AD-1443 (#2320): a reply's source as this reader sees it; no line for a result that asked for none.

    They stand above the line that names the author, so the text of a post cannot pass for them.
    """
    if origin is None:
        return []
    if origin.state == ORIGIN_NONE:
        return [_SOURCE_NONE]
    if origin.state != ORIGIN_SHOWN:
        return [_SOURCE_UNSEEN]
    return [f"Source: {_clip(origin.place, MAX_BODY_CHARS)}", f"Source text: {_clip(origin.text, MAX_BODY_CHARS)}"]


def _earlier_lines(post: LookupPost, offset: int | None) -> list[str]:
    """AD-1443: what an edited reply said before, with its first section only. A deleted reply shows none."""
    if offset or post.deleted or not post.earlier_count:
        return []
    return [
        _EARLIER_HEAD.format(count=post.earlier_count, shown=len(post.earlier)),
        *(
            f"- written {_utc(one.written_at)}, replaced {_utc(one.replaced_at)}: {_clip(one.body, MAX_BODY_CHARS)}"
            for one in post.earlier
        ),
    ]


def _found_reply(result: LookupResult) -> LookupPost | None:
    """AD-1443: the one reply that ``result`` found, or None: a thread, or no single record."""
    if result.outcome != LOOKUP_FOUND:
        return None
    found = result.matches[0].candidate
    return found.posts[0] if found.kind == KIND_POST and found.posts else None


def _summary_line(match: LookupMatch) -> str:
    found = match.candidate
    record_id = found.matched_post_id or found.thread_id
    return f"- {found.kind} {record_id} in #{match.channel_name}: {_clip(found.title, 80)}"


def _post_line(post: LookupPost) -> str:
    """One reply in a list: the first 8 characters of its id in brackets (BF-1020 S2), who, when, and its body cut."""
    who = _who(post.author_callsign, post.author_id)
    mark = f"[{post.post_id[:8]}] " if post.post_id else ""
    if post.deleted:
        reason = f": {_clip(post.delete_reason, 120)}" if post.delete_reason else ""
        return f"- {mark}{who} at {_utc(post.created_at)}: [deleted{reason}]"
    return f"- {mark}{who} at {_utc(post.created_at)}: {_clip(post.body, MAX_BODY_CHARS)}"


def _whole_post_lines(post: LookupPost, offset: int | None) -> list[str]:
    """BF-1020 S2: the looked-up post: who wrote it and when, then one section of its body.

    A deleted post shows its flag line (``_post_line``) and no section.
    """
    if post.deleted:
        return [_post_line(post)]
    return [
        f"From {_who(post.author_callsign, post.author_id)} at {_utc(post.created_at)}:",
        *_section_lines(post.body, offset, "post"),
    ]


def _section_lines(text: str, offset: int | None, what: str) -> list[str]:
    """BF-1020 S2: the line that places one section of ``text``, then the section as stored (whitespace kept).

    The section is ``SECTION_CHARS`` characters from ``offset``, or fewer at the end. None reads from 0 after
    ``_BAD_OFFSET``. An empty ``text``, or an offset at or past its end, gives one line and no text. ``what`` names
    the text in the lines: "post" or "thread's opening post".
    """
    lead = [] if offset is not None else [_BAD_OFFSET]
    start = offset or 0
    total = len(text)
    if total == 0:
        return [*lead, _SECTION_EMPTY.format(what=what)]
    if start >= total:
        return [*lead, _SECTION_PAST_END.format(offset=start, what=what, total=total)]
    end = min(start + SECTION_CHARS, total)
    if start == 0 and end == total:
        place = _SECTION_WHOLE.format(total=total, what=what)
    elif end < total:
        place = _SECTION_MORE.format(start=start, end=end, total=total, what=what)
    else:
        place = _SECTION_END.format(start=start, end=end, total=total, what=what)
    return [*lead, place, text[start:end]]


def _who(callsign: str, author_id: str) -> str:
    return callsign or author_id[:8] or "unknown"


def _clip(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 3] + "..."


def _utc(value: float | None) -> str:
    if value is None:
        return "an unknown time"
    try:
        return datetime.fromtimestamp(value, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except (OverflowError, OSError, ValueError):
        return "an unknown time"


def lookup_grounding(result: LookupResult) -> tuple[str, ...]:
    """BF-1020 S2 (#1931): what a found answer gave its reader to cite, for the content firewall's context.

    ``thread <thread id>`` (so a ``thread <hex>`` citation is grounded as well as the id), the looked-up post's id
    and the ids of the replies listed with the record, each once. They are given at any offset, though a section past
    the first lists no replies: each is a record of the same thread that the visibility check returned. A look into a
    room gives the ids of the threads it listed (AD-1440). Every other outcome gives nothing, the ambiguous one included.
    """
    if result.listing is not None:
        return tuple(f"thread {thread.thread_id}" for thread in result.listing.threads)
    if result.outcome != LOOKUP_FOUND or not result.matches:
        return ()
    found = result.matches[0].candidate
    source = result.origin.cite if result.origin is not None else ""  # AD-1443: the source it was shown, "" for none
    ids = (f"thread {found.thread_id}", found.matched_post_id, *(post.post_id for post in found.posts), source)
    return tuple(dict.fromkeys(record_id for record_id in ids if record_id))


#: BF-1020 S3 (#1931): how many runs of a flagged body ``own_record_grounding`` asks the tables about; a run past it is
#: scanned as before.
MAX_OWN_RUNS_CHECKED = 8


async def own_record_grounding(db: Any, author_id: str, body: str) -> str:
    """BF-1020 S3 (#1931): the ids of the author's own posts and threads that ``body`` names.

    A recalled memory of the author's own post or thread names it by the first 8 characters of its id, on paths that
    offer no lookup too, and the content firewall's context (the destination's bodies or a new thread's title, and S2's
    ``LookupGrounding`` ids) need not hold it. ``MessageStore.create_post`` and ``ThreadManager.create_thread`` call
    this only after the firewall flagged a body, and scan again with its answer added.

    Each distinct run of six or more hex characters in ``body`` (``output_grounding.shown_hex_runs``) is asked about,
    runs with a letter a-f first, at most ``MAX_OWN_RUNS_CHECKED``, whether or not the context already holds it: the
    firewall's two id checks ground differently (the hex check accepts an id inside any run of the context, the phantom
    check needs the text ``thread <id>``), so a run the context holds as a bare id can still be the one a flag names.
    The answer is the ids of the posts and threads ``author_id`` wrote whose id starts with such a run, a thread also
    as ``thread <id>``, each once. Only that author's records are given: an invented id and another author's record are
    scanned as before, and the label tells the author nothing about a record it did not write. A record no longer in
    the tables (pruned to the archive) is not found. "" when the body holds no run, there is no author or no database,
    or a query fails (logged; the first scan then stands).
    """
    from probos.cognitive.output_grounding import shown_hex_runs  # at use, as _requester imports is_sovereign_identity_key

    if db is None or type(author_id) is not str or not author_id:
        return ""
    # stable: the body's order within each group
    runs = sorted(shown_hex_runs(body), key=str.isdigit)[:MAX_OWN_RUNS_CHECKED]
    if not runs:
        return ""
    found: dict[str, None] = {}
    try:
        for run in runs:
            async with db.execute(
                "SELECT id FROM posts WHERE author_id = ? AND substr(id, 1, ?) = ? LIMIT ?",
                (author_id, len(run), run, MAX_RAW_MATCHES),
            ) as cursor:
                rows = await cursor.fetchall()
            found.update((row[0], None) for row in rows)
            async with db.execute(
                "SELECT id FROM threads WHERE author_id = ? AND substr(id, 1, ?) = ? LIMIT ?",
                (author_id, len(run), run, MAX_RAW_MATCHES),
            ) as cursor:
                rows = await cursor.fetchall()
            found.update((f"thread {row[0]}", None) for row in rows)
    except Exception:
        logger.warning(
            "BF-1020 S3: own-record grounding for %s failed; the first scan stands", author_id[:8], exc_info=True,
        )
        return ""
    if found:
        logger.info(
            "BF-1020 S3: a post by %s names %d of its own records; they are added to the firewall's context",
            author_id[:8], len(found),
        )
    return " ".join(found)


class LookupGrounding:
    """BF-1020 S2 (#1931): the record ids each reader's found lookups returned, held in memory for the firewall.

    BF-922 grounds an id the chain cites on the text the lookup returned. The content firewall (AD-529) grounds a
    post on the destination thread's last 5 bodies, or a new thread's title, which hold no Ward Room ids.
    ``WardRoomService`` notes each found answer for the reader who asked and adds that reader's ids to the firewall's
    context when the same id posts. An id is held for ``GROUNDING_TTL_SECONDS``, at most ``MAX_GROUNDED_PER_READER``
    per reader, oldest dropped first; a restart forgets them, and a post that cites them after that is scanned as it
    was before this class.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._held: dict[str, deque[tuple[float, str]]] = {}

    def note(self, reader_id: str, ids: tuple[str, ...]) -> None:
        """Hold ``ids`` for ``reader_id``."""
        if not ids:  # every outcome but found (a refused blank asker included): nothing to hold, no entry made
            return
        now = self._clock()
        held = self._held.setdefault(reader_id, deque(maxlen=MAX_GROUNDED_PER_READER))
        held.extend((now, record_id) for record_id in ids)

    def grounding_text(self, reader_id: str) -> str:
        """The ids held for ``reader_id`` that were noted within ``GROUNDING_TTL_SECONDS``, space-separated, or ""."""
        held = self._held.get(reader_id)
        if not held:  # an author who has looked nothing up: every ordinary post
            return ""
        cutoff = self._clock() - GROUNDING_TTL_SECONDS
        while held and held[0][0] < cutoff:  # a post made more than the window after the lookup
            held.popleft()
        return " ".join(dict.fromkeys(record_id for _, record_id in held))


class WardRoomRecordLookup:
    """AD-1347 S4: the asker's view of one thread or post by id. ``WardRoomService.lookup_record`` builds one per call."""

    def __init__(
        self,
        *,
        db: Any,
        channels: ChannelReader | None,
        members: MemberReader | None,
        identity_registry: Any = None,
        records: RecordOriginReader | None = None,
    ) -> None:
        self._db = db
        self._channels = channels
        self._members = members
        self._identity_registry = identity_registry
        self._records = records  # AD-1443, AD-1447: None: no record and no event can be named or shown as a source

    async def lookup(self, requester_id: object, ref: object, *, archive_dir: Any = None) -> LookupResult:
        """The record ``ref`` names, if ``requester_id`` may see it. A bad input is a typed outcome, never a raise."""
        requester = self._requester(requester_id)
        normalized = normalize_ref(ref)
        if requester is None:
            result = LookupResult(LOOKUP_REFUSED, "")
        elif normalized is None:
            result = LookupResult(LOOKUP_INVALID_REF, _clip(ref if isinstance(ref, str) else "", MAX_REF_CHARS + 4))
        elif self._db is None or self._channels is None or self._members is None:
            result = LookupResult(LOOKUP_UNAVAILABLE, normalized)
        else:
            result = await self._find(requester, normalized, archive_dir)
            result = await self._with_origin(requester, result, archive_dir)
        logger.info(
            "AD-1347: Ward Room lookup by %s for %r: %s (%d visible)",
            requester or "<refused>", result.ref, result.outcome, len(result.matches),
        )
        return result

    async def list_room(self, requester_id: object, room: object) -> LookupResult:
        """AD-1440 (#2338): the newest live threads of the room ``room`` names, if ``requester_id`` may read them.

        It asks ``_visible``, the rule of ``lookup``, about the room. Four reads and no write: nobody becomes a member,
        no read position moves and nothing is emitted. A bad input is a typed outcome, never a raise.
        """
        asker = self._requester(requester_id)
        asked = room if isinstance(room, str) else ""
        ref = _clip(asked, MAX_REF_CHARS + 4)
        channel: Any = None
        if asker is None:
            result = LookupResult(LOOKUP_REFUSED, "")
        elif self._db is None or self._channels is None or self._members is None:
            result = LookupResult(LOOKUP_UNAVAILABLE, ref)
        else:
            channel = await self._open_room(asked)
            visible = await self._visible(asker, [_room_candidate(channel.id)]) if channel is not None else []
            if visible:
                threads, total = await live_room_threads(self._db, channel.id)
                result = LookupResult(LOOKUP_LISTED, ref, listing=RoomListing(visible[0].channel_name, threads, total))
            else:
                result = LookupResult(LOOKUP_NO_ROOM, ref)
        listing = result.listing
        # The one count of looks (#1972). It has the room's id and never the text that was asked for.
        logger.info(
            "AD-1440: Ward Room look by %s: %s (room %s, %d of %d threads listed)",
            asker or "<refused>", result.outcome, channel.id if listing is not None else "-",
            len(listing.threads) if listing is not None else 0, listing.total if listing is not None else 0,
        )
        return result

    async def _open_room(self, asked: str) -> Any | None:
        """The channel ``asked`` names, neither a DM nor archived; the oldest when two names compare equal."""
        name = _room_name(asked)
        if not name:
            return None
        for channel in await self._channels.list_channels():
            if channel.channel_type != _DM_CHANNEL_TYPE and not channel.archived and _room_name(channel.name) == name:
                return channel
        return None

    def _requester(self, requester_id: object) -> str | None:
        """The slot a lookup is asked for, or None: blank, a visiting officer, or an unresolved sovereign id."""
        if type(requester_id) is not str or not requester_id.strip():
            return None
        if is_visiting_identity(self._identity_registry, requester_id):
            return None
        from probos.identity import is_sovereign_identity_key  # at use, as visiting_officers imports it

        if not is_sovereign_identity_key(requester_id):
            return requester_id
        if self._identity_registry is None:
            return None
        slot = self._identity_registry.resolve_slot_id(requester_id)
        return slot if type(slot) is str and slot else None

    async def _find(self, requester: str, ref: str, archive_dir: Any) -> LookupResult:
        live, complete = await live_candidates(self._db, ref)
        visible = await self._visible(requester, live)
        if not visible:
            archived, archive_complete = await asyncio.to_thread(scan_archive, archive_dir, ref)
            visible = await self._visible(requester, one_copy_each(archived))
            complete = complete and archive_complete
        if len(visible) == 1:
            return LookupResult(LOOKUP_FOUND, ref, tuple(visible), complete)
        if visible:
            return LookupResult(LOOKUP_AMBIGUOUS, ref, tuple(visible), complete)
        return LookupResult(LOOKUP_NOT_FOUND, ref, (), complete)

    async def readable_origin(self, author_id: object, origin_ref: object, *, archive_dir: Any = None) -> str | None:
        """AD-1443 (#2320): ``origin_ref`` as a reply stores it, if ``author_id`` may read what it names; else None."""
        author = self._requester(author_id)
        if author is None:
            return None
        return (await self._origin_of(author, origin_ref, archive_dir)).ref or None

    async def _with_origin(self, requester: str, result: LookupResult, archive_dir: Any) -> LookupResult:
        """AD-1443: ``result`` with its reply's source as ``requester`` sees it. A thread or a deleted reply has none."""
        reply = _found_reply(result)
        if reply is None or reply.deleted:
            return result
        named_at = reply.created_at or 0.0  # AD-1447: without a time no event can be shown to be earlier
        return replace(result, origin=await self._origin_of(requester, reply.origin_ref, archive_dir, named_at))

    async def _origin_of(
        self, reader: str, origin_ref: object, archive_dir: Any, named_at: float = math.inf,
    ) -> OriginView:
        """What ``reader`` sees under ``origin_ref``. Hidden, gone and malformed are one answer.

        ``named_at`` is when the reply that holds it was written; a reply that is being written now gives none.
        """
        if not origin_ref:
            return OriginView(ORIGIN_NONE)
        asked = parse_origin(origin_ref)
        view: OriginView | None = None
        if asked is not None and asked.kind == ORIGIN_POST:
            view = await self._post_origin(reader, asked.key, archive_dir)
        elif asked is not None and asked.kind == ORIGIN_EVENT:
            view = await self._event_origin(reader, int(asked.key), named_at)
        elif asked is not None:
            view = await self._record_origin(reader, asked.key, asked.revision)
        return view if view is not None else OriginView(ORIGIN_UNSEEN)

    async def _post_origin(self, reader: str, key: str, archive_dir: Any) -> OriginView | None:
        """The post or thread whose id starts with ``key``, by the search and the visibility rule of ``lookup``."""
        ref = normalize_ref(key)
        if ref is None or self._db is None or self._channels is None or self._members is None:
            return None
        result = await self._find(reader, ref, archive_dir)
        if result.outcome != LOOKUP_FOUND:
            return None
        match = result.matches[0]
        found = match.candidate
        reply = _found_reply(result)
        if reply is not None:
            record_id, cite = reply.post_id, reply.post_id
            who, when = _who(reply.author_callsign, reply.author_id), reply.created_at
            text = "[deleted]" if reply.deleted else reply.body
        elif found.kind == KIND_THREAD:
            record_id, cite = found.thread_id, f"thread {found.thread_id}"
            who, when, text = _who(found.author_callsign, found.author_id), found.created_at, found.body
        else:
            return None
        return OriginView(
            ORIGIN_SHOWN,
            ref=f"{ORIGIN_POST}:{record_id}",
            place=(
                f"{found.kind} {record_id} by {_clip(who, 80)} at {_utc(when)}, #{_clip(match.channel_name, 80)}. "
                "Look up that id to read it whole."
            ),
            text=text,
            cite=cite,
        )

    async def _record_origin(self, reader: str, path: str, revision: int | None) -> OriginView | None:
        """The record at ``path`` as ``reader`` may read it now. A revision it has not reached is no source."""
        record = await self._records.read(reader, path) if self._records is not None else None
        if record is None or (revision is not None and revision > record.revision):
            return None
        cited = revision or record.revision
        place = f"record {path}, revision {cited}"
        if cited != record.revision:
            place += f" (it is now at revision {record.revision}, and the text below is the current one)"
        return OriginView(
            ORIGIN_SHOWN,
            ref=f"record:{path}@{cited}",
            place=place,
            text=record.text,
        )

    async def _event_origin(self, reader: str, event_id: int, named_at: float) -> OriginView | None:
        """AD-1447: the event with this id as ``reader`` may read it now, if it is not later than ``named_at``.

        A soft reset deletes the EventLog and keeps the Ward Room. The new log counts from 1 again, so an old reply's id
        can come to name another event, and that one is later than the reply.
        """
        event = await self._records.read_event(reader, event_id) if self._records is not None else None
        if event is None or event.written_at - named_at > _SAME_MOMENT_SECONDS:
            return None
        who = f", agent {event.agent_id}" if event.agent_id else ""
        return OriginView(
            ORIGIN_SHOWN,
            ref=f"{ORIGIN_EVENT}:{event_id}",
            # Nothing is cut here: ``masked_lookup`` masks the line first, and ``_origin_lines`` cuts it after that.
            place=(
                f"event {event_id} ({event.name}){who}, at {_utc(event.written_at)}. "
                "The event log has the whole row."
            ),
            text=event.text,
        )

    async def _visible(self, requester: str, candidates: list[LookupCandidate]) -> list[LookupMatch]:
        """AD-1437's rule for each candidate; an unknown channel is visible to no one."""
        visible: list[LookupMatch] = []
        aboard: bool | None = None  # asked at most once a call, and only for a record outside a DM
        for candidate in candidates:
            channel = await self._channels.get_channel(candidate.channel_id)
            if channel is None:
                continue
            if channel.channel_type == _DM_CHANNEL_TYPE:
                members = await self._members.get_channel_subscriber_ids(candidate.channel_id)
                allowed = requester in members or requester in candidate.participants
            else:
                if aboard is None:
                    aboard = await self._aboard(requester)
                allowed = aboard
            if allowed:
                visible.append(LookupMatch(candidate=candidate, channel_name=channel.name))
        return visible

    async def _aboard(self, requester: str) -> bool:
        """Whether ``requester`` is a member of any channel that is not a DM, as startup makes every crew agent.

        ``_requester`` accepts any string that is no sovereign id, so this is what keeps an id that belongs to nobody,
        and the word ``captain``, from reading the ship's channels.
        """
        channels = await self._channels.list_channels(requester)
        return any(channel.channel_type != _DM_CHANNEL_TYPE for channel in channels)
