# AD-1446: the Captain finds Ward Room posts and threads by a text, to erase them by id

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect`, 2026-12-31, after review round 1 (Claude Code, Opus 5.6): a count of the statistics that began before an erase ended is not kept (2.10, S-3, one test, M31, M32 and M34 to M39), what is said of quotes agrees everywhere, and three fault cases are recorded for #2333 (section 9a).
**Revised by:** `claude-architect`, 2026-12-31, after review round 2 (Claude Code, Opus 5.6): a requested retention pass drops the kept count however it ends (2.10, S-3.5 to S-3.7, one new test, M37 to M43), and a hold in a test that ends too early fails that test (T-1, section 5).
**Status:** written by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2359. **This change ends it:** it is slice 2, after AD-1445.
**Dependencies:** AD-1445 (#2359, slice 1), whose merge must be in the base. **Read at:** commit `02a7932b00d5b334740c75a91440ac48501924fb`, tree `dfb1e9ad3ddddde7820dfeac95d1dc865672101c` (2026-12-31); commit `f34805d605ca1f5726c612f5fdb35528a221beab`, AD-1445's head and the base of the first candidate, has the same tree. **The builder records the tree id of the base it finds first.** That base is allowed if every existing path of C1 is the same there as at the commit above and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1446, given by the orchestrator (no commit subject, issue title or prompt file has AD-1446 to AD-1450).
**Kind:** one slice. One new source module, four changed source files, one new test file, no changed test file, no setting, no generated document. **Size:** 15 edit blocks in `src/`, 0 in `tests/`, 2 tracker blocks, 2 new files (one with 23 test functions, 44 cases).

Design: holds: the finder is a read with no lock and no bound on what it reads; only the list in the answer is cut, and the whole number is given beside it.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

AD-1445 lets the Captain erase one Ward Room reply or thread by its whole id. He knows what was said, not the id. The crew's `ward_room_lookup` takes an id too, and no route searches the replies, the earlier texts of an edited reply or the archive files.

One route does search a part: `GET /api/wardroom/dms/archive?q=` looks at the titles and opening posts of up to 200 threads in each DM channel, with the text in the URL (section 14). It does not see a reply, another channel or a file.

## 2. Decisions

### 2.1 The route

`POST /api/security/forget/ward-room/find` takes `{"text": "..."}` and nothing else. It has the three dependencies of the erase beside it: the guard `require_crew_scope`, the refusal of a number that is not finite or of half a surrogate pair, and the refusal of a name given twice. The text is in the body, so no URL holds it.

It never erases, and it hands nothing on: the Captain sends the id himself.

### 2.2 No setting

The guard is the erase's, and nothing is searched without a request. A setting that is off would only make him restart the ship before he can use his right.

### 2.3 What matches

The text is looked for as one phrase. Letter case is ignored, and any white space in it matches any white space in the record, so a line break does not hide a phrase. No character has a special meaning. It must have at least 3 characters that are not white space and at most 120 characters in all; otherwise the answer is 422. One function, `find_pattern`, owns these rules.

**Limit:** letters are compared as they are stored. An accented letter written as two characters does not match the same letter written as one.

### 2.4 Where it looks, and what one record is

- **The live store:** the title and opening text of every thread, the text of every reply, and what a reply said before each edit (`post_earlier_bodies`).
- **Every archive file,** to its end, newest month first, with the same fields.

**One record is listed once, with all its places:** `live`, and the name of each file that holds the text in it. One erase of its id reaches all of them (AD-1445). `found_in` says whether the text is in the title, the text or an earlier text, over all places together.

### 2.5 Nothing stops the search; the list alone is cut

I differ here from the consult, which expected a bound that stops the search. A bound on bytes, files or time would leave the older files out of reach for good, because the Captain has no way to go on from where it stopped. The erase reads every file too, for one record.

So every record and every file is read, and only the answer is bounded: 50 records, and for each an excerpt with at most 200 characters of the record and up to six more for the marks of a cut (`...` at either end). `found` is the number of all records that match and `listed` the number shown, so a cut list is seen as one. The way on is a longer text, or an erase and the same search again.

### 2.6 What could not be read is said

A line without a record's shape, a field that holds no text where the prune writes one, a file that cannot be read and an archive directory that is not known are each counted in `not_read`, and the first 20 are named. The search goes on with the next line or file. Then `complete` is `false`, so an empty list does not say that the files are clean.

A known archive path with no directory behind it is an empty archive, as it is for the erase: nothing was ever pruned. **Limit:** a live value that is no text is passed over and not counted (R2 of section 9a); the ship's own code writes texts there.

**The erase is stricter on purpose:** it refuses at the first such line (AD-1445). A preview that refused would hide what it did find.

The shape is the erase's own: `record_of` in `ward_room/erase.py`, which this change makes public, with the listing of the files, `archive_files`.

### 2.7 A read, shown to be one

The live store is read over a connection of the search's own, with `PRAGMA query_only=ON`: SQLite then refuses a write on it. The shared connection would hold up the Ward Room for the length of each query. The archive files are opened for reading, off the event loop.

**Limit:** the setting holds from the moment the connection is open. The open itself is the factory's ordinary one, so a database file that is missing at that moment would be made, empty (R1 of section 9a). The route answers 503 unless the Ward Room has that file open.

**No lock.** The live store is read first. The prune writes a thread to a file before it deletes the row, so a thread that moves meanwhile is found in one or both. (With `archive_enabled` off it is deleted and not moved, so nothing is left to find.) Two things can happen without the lock, and both are said by the answers: the last line of a file that the prune is writing at that moment can count as not read, and on Windows an erase at the same moment can find the file open, which its own waits and its 503 cover. Rejected: the prune's lock, because one search would wait for a prune of the whole backlog.

### 2.8 What the answer holds, and what the log holds

For each record: `kind`, `id`, `thread_id`, `channel`, `author`, `written_at`, `found_in`, `places` and `excerpt`. The author is named (the callsign, or the id where none is stored), because the Captain has to know whose words he erases. Beside the list: `found`, `listed`, `archive_files`, `complete`, `not_read` and four `notes` (the constant `FIND_NOTES`).

**The text and the excerpts are in the answer to the request and nowhere else.** The log line has four counts. The text is not a part of any SQL statement: the matching is done in Python. No event, no marker and no journal entry is written. A refused request is answered too: the framework's 422 can repeat the submitted text in its `input` field. That goes to the one who sent it, and not to a log (`test_no_text_reaches_the_log` sends such a request).

### 2.9 Who can reach the two routes (point 5 of the request; the older text had not traced it)

**While no crew-scope token is configured and the credential store can be read, some of an agent's tools can reach both routes, the erase and the finder. With a token, a caller needs it.** With no token and a keyring that cannot be read, every caller gets 403, the Captain too (`routers/auth.py`: `if crew_scope_locked(runtime):`). The two routes have the same guard, so the finder is no easier to reach than the erase.

| Tool | Reaches a loopback route? | Evidence |
|---|---|---|
| `http_fetch` | No. A loopback address is refused, by name too, and the connection goes to the address that was judged | `security/url_guard.py`, `_reject_address`, `class PinnedTarget`; `agents/http_fetch.py` |
| `browser` | It may, when it is enabled (off by default). A loopback address written as a number is refused, but `_check_domain` lets a name such as `localhost` pass when the two domain lists have their defaults. The app serves the framework's `/docs` page, whose forms can send a POST. Whether a later step stops it was not traced | `tools/browser/tool.py`, `_check_domain`: its comment that starts "BF-743, part 2"; `config.py`, `class BrowserToolConfig`: `enabled: bool = False`; `api.py`: `FastAPI(` without `docs_url` |
| `run_python` | Yes, when it is enabled (off by default): the proxy variables are a deterrent, and a raw socket ignores them | `execution/isolation.py`, `_BLACKHOLE_PROXY`; `config_models/operations.py`: `enabled: bool = False` |
| `run_command` | Yes: it runs a shell, and nothing in it looks at where a command connects. Its mesh descriptor declares consensus; that is a declaration, and this contract does not call it an approval before the command runs. A command policy applies only where one is configured | `agents/shell_command.py`, `requires_consensus=True`, `_run_command`, `_command_policy_refusal` |

**What the finder adds for such a caller is comfort, not reach.** The routes under `/api/wardroom` have no guard and already give every live thread and DM, and a shell can read the archive files. **Rejected:** a 403 while no token is configured, as the episode archive's routes answer. It would keep the Captain from his own search and would protect a text that the routes beside it give away. Setting a token is the remedy for both routes; it is the Captain's to decide.

No crew tool calls the finder: only the route does (section 5, `test_nothing_but_the_route_calls_the_finder`).

### 2.10 The three gaps of slice 1 are repaired here

They were recorded in AD-1445's section 2.10. This slice ends the issue, each repair is a few lines in a file that this slice reads or uses, and one of them is the finder's own: a record with an empty id could not be erased by it.

| # | Repair | Test |
|---|---|---|
| F5 | `record_of` asks for ids that are not empty, so a line without one refuses an erase and counts as not read by the finder | `test_an_archive_line_with_an_empty_id_refuses_an_erase` |
| F6 | `iter_archived_episodes` logs the type of the error, without the traceback that can quote a stored value | `test_an_episode_that_cannot_be_made_again_is_logged_without_its_value` |
| F7 | A finished erase drops the kept statistics, and the next reader counts them. It no longer counts them itself, so a failed count cannot answer 500 for an erase that is done | `test_a_failed_count_does_not_hide_a_finished_erase` |

**What F7 needs beside it (review round 1).** With nothing kept after an erase, an ordinary `GET /api/ward-room/stats` makes a new count. Such a count could read its numbers before the next erase and keep them after it, and the old numbers would then stay. So a count is kept only if no row went away while it was made:

- `_stats_version` is a number. `_drop_stats` raises it and empties the kept count. An erase calls it however it ended: done, done in part, refused, or no such record.
- `_build_stats` reads the number before its first `SELECT` and compares it when it is done. If it moved, the counts are returned to the caller who asked and are not kept.
- `_build_stats` is the only place that keeps a count. The two retention methods of the service assigned its result a second time; they now call it and leave the keeping to it.
- **Both retention methods call `_drop_stats` in a `finally` (review round 2):** when the pass returned, failed or was cancelled. A pass commits batch by batch, and a cancelled one first ends the batch at work, so rows can be gone when it raises. The drop has no `await` and no `return`: it cannot be interrupted, and the result or the error goes on as it was. They count again only after a success (`prune_old_threads` returned, `run_prune` says `completed`).

**A `held` or `unavailable` pass drops too, although it moved nothing.** That is not needed. It costs one later count, and the rule stays "however it ended", as for the erase, and does not depend on what each status means in `threads.py`.

**What a reader gets while nothing is kept:** `get_stats` counts again, as it does after a start. The status field `ward_room_stats` of `runtime.py` reads the kept count alone. It is empty after an erase, after a pass that did not complete, and after a count that failed or was outrun, until some caller runs `get_stats` or a requested pass completes. (`cognitive/captain_engagement.py` reads the kept count too, but asks it for `active_threads`, which it never holds, so its number is 0 either way.) No lock is needed: all of this runs on the event loop, with no `await` between the comparison and the assignment.

**Rejected:** a lock around the count (an erase would wait for a reader, or a reader for an erase of every archive file); counting inside the erase again (F7); a drop in an `except` alone (a second place that has to know how a pass can end).

**A simpler design exists, and is not taken here:** `get_stats` counts at every request and returns no kept count, so it needs no version. Its route already asks the store at each request (`count_pruneable`). It would leave `ward_room_stats` as the only reader of a kept count, with no promise about its age, and it changes how the statistics behave when nothing is erased. It is the smallest repair of R4 (section 9a). The version is kept because the ways to an old count are now few and named: three methods of the service remove threads or replies, each drops in a `finally`, and one line keeps a count. (A withdrawn vote removes a row too; like a new one, it does not drop the count: R4.) If a later review finds one more way, take the simpler design and do not add another drop.

**Not changed:** a kept count has no age limit, and the ship's own timed pass does not tell the service (R4 of section 9a).

### 2.11 Why it is one slice

It fits one gate: one new module, one route, fifteen source blocks, no table, no setting, no screen, no census that moves. **Rejected, each heavier than the issue needs:** a full-text index (it would hold the text once more, and the erase would have to reach it); a screen in the HXI (the erase has none); a search over episodes (they have their own erase, and AD-1445's answer lists those that name a record); erasing from the finder (the issue's rule: a text match never deletes).

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-5 and T-1, subject `AD-1446: the Captain finds Ward Room posts and threads by a text, to erase them by id (#2359)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2359.`

**No generated document changes in C1.** No setting, no table, no event type, no file write and no SQL write is added. If a check of section 7 says otherwise, stop and report which.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test that needs a change to pass; an import cycle; any run that would touch the vessel's live data.

### S-1: new file `src/probos/ward_room/find.py`

```python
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
```

### S-2: `src/probos/ward_room/erase.py` (3 blocks)

S-2.1 (base `:6`).

SEARCH:
```python
1. Read every archive file to its end. A line without a record's shape (``_record_of``) refuses the request, and nothing
```
REPLACE:
```python
1. Read every archive file to its end. A line without a record's shape (``record_of``) refuses the request, and nothing
```

S-2.2 (base `:130-151`). The two readers that the finder shares, made public, and F5.

SEARCH:
```python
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
```
REPLACE:
```python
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
```

S-2.3 (base `:183-195`).

SEARCH:
```python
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
```
REPLACE:
```python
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
```

### S-3: `src/probos/ward_room/service.py` (7 blocks)

S-3.1 and S-3.2 keep their labels; S-3.3 to S-3.7 are new after review round 1. Review round 2 rewrote S-3.5, S-3.6 and S-3.7 and added no label. No two SEARCH texts share a line, so the order does not matter.

S-3.1 (base `:25`).

SEARCH:
```python
from probos.ward_room.erase import EraseReport, empty_log
```
REPLACE:
```python
from probos.ward_room.erase import EraseReport, empty_log
from probos.ward_room.find import FindReport, find_in_ward_room
```

S-3.2 (base `:501-510`). F7, and the finder's method.

SEARCH:
```python
        ``EraseIncomplete`` when the live text is gone and the same request must do the rest. An error of the statistics
        that are counted last is raised as it is, with the erase done.
        """
        report = await self._threads.erase_record(kind, record_id)
        if report is not None:
            await empty_log(self._connection_factory, self.db_path)
            self._last_stats = await self._build_stats()
        return report

    async def prune_report(self) -> dict[str, Any]:
```
REPLACE:
```python
        ``EraseIncomplete`` when the live text is gone and the same request must do the rest.
        """
        try:
            report = await self._threads.erase_record(kind, record_id)
        finally:
            self._drop_stats()  # AD-1446: however it ended, and without counting here
        if report is not None:
            await empty_log(self._connection_factory, self.db_path)
        return report

    async def find_records_by_text(self, text: str) -> FindReport:
        """AD-1446 (#2359): the Captain's search for the ids that his erase takes, live and in every archive file.

        For his guarded route only: it asks nobody whether a reader may see a record. Reads only, over a connection of
        its own. ValueError for a text that ``find_pattern`` refuses.
        """
        return await find_in_ward_room(self._connection_factory, self.db_path, self._archive_dir, text)

    async def prune_report(self) -> dict[str, Any]:
```

S-3.3 (base `:81`, in `__init__`).

SEARCH:
```python
        self._last_stats: dict[str, Any] | None = None
```
REPLACE:
```python
        self._last_stats: dict[str, Any] | None = None
        self._stats_version = 0  # AD-1446: goes up when rows may have gone; see _drop_stats
```

S-3.4 (base `:250-251`, in `_build_stats`).

SEARCH:
```python
        import os
        stats: dict[str, Any] = {}
```
REPLACE:
```python
        import os
        began = self._stats_version  # AD-1446: read before the first count
        stats: dict[str, Any] = {}
```

S-3.5 (base `:270-271`, the end of `_build_stats`).

SEARCH:
```python
        self._last_stats = stats
        return stats
```
REPLACE:
```python
        if began == self._stats_version:  # AD-1446: else rows may have gone meanwhile, and these counts are older
            self._last_stats = stats
        return stats

    def _drop_stats(self) -> None:
        """AD-1446 (#2359): rows may have gone. The kept count goes, and a count that is under way will not be kept.

        The erase and both retention methods call it in a ``finally``, so it never waits.
        """
        self._stats_version += 1
        self._last_stats = None
```

S-3.6 (base `:471-475`, in `prune_old_threads`).

SEARCH:
```python
        result = await self._threads.prune_old_threads(
            retention_days, retention_days_endorsed, retention_days_captain, archive_path,
        )
        self._last_stats = await self._build_stats()
        return result
```
REPLACE:
```python
        try:
            result = await self._threads.prune_old_threads(
                retention_days, retention_days_endorsed, retention_days_captain, archive_path,
            )
        finally:
            self._drop_stats()  # AD-1446: however this pass ended, for its batches are committed one by one
        await self._build_stats()  # AD-1446: after this pass
        return result
```

S-3.7 (base `:492-494`, in `run_prune`).

SEARCH:
```python
        result = await self._threads.run_prune(approve_up_to=approve_up_to)
        if result["status"] == "completed":
            self._last_stats = await self._build_stats()
```
REPLACE:
```python
        try:
            result = await self._threads.run_prune(approve_up_to=approve_up_to)
        finally:
            self._drop_stats()  # AD-1446: however the pass ended, a held one too
        if result["status"] == "completed":
            await self._build_stats()  # AD-1446: after a completed pass
```

### S-4: `src/probos/routers/security.py` (4 blocks)

S-4.1 (base `:35`).

SEARCH:
```python
from probos.ward_room.erase import NOT_COVERED, EraseIncomplete, EraseRefused
```
REPLACE:
```python
from probos.ward_room.erase import NOT_COVERED, EraseIncomplete, EraseRefused
from probos.ward_room.find import FIND_NOTES, find_pattern
```

S-4.2 (base `:430`).

SEARCH:
```python
    For the Ward Room's erase only. It reads the body that the framework already cached. What was parsed from it no
```
REPLACE:
```python
    For the two Ward Room routes below. It reads the body that the framework already cached. What was parsed from it no
```

S-4.3 (base `:484`).

SEARCH:
```python
    500 (an error of the database, or of the statistics that are counted last) does not say what was done; the same
```
REPLACE:
```python
    500 (an error of the database) does not say what was done; the same
```

S-4.4 (base `:532-534`, the end of the file).

SEARCH:
```python
        "episodes": await _episodes_naming_the_record(runtime, kind, record_id, report.thread_id),
        "not_covered": list(NOT_COVERED),
    }
```
REPLACE:
```python
        "episodes": await _episodes_naming_the_record(runtime, kind, record_id, report.thread_id),
        "not_covered": list(NOT_COVERED),
    }


class FindWardRoomTextRequest(BaseModel):
    """AD-1446 (#2359): the text to look for. ``find_pattern`` owns its limits."""

    model_config = {"extra": "forbid"}  # AD-1446: another field is an error, never ignored

    text: str

    @model_validator(mode="after")
    def _validate_text(self) -> "FindWardRoomTextRequest":
        find_pattern(self.text)
        return self


@router.post(
    "/forget/ward-room/find",
    dependencies=[
        Depends(require_crew_scope),  # AD-1446: guarded as the erase is
        Depends(_refuse_non_finite_numbers),
        Depends(_refuse_a_repeated_member),  # AD-1446: as the erase
    ],
)
async def find_ward_room_text(
    request: FindWardRoomTextRequest,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1446 (#2359): the Ward Room replies and threads that hold a text, with the ids that the erase above takes.

    It erases nothing and writes nothing. The text is taken from the body, never from the URL, and the log has counts
    only. Every record and every archive file is read; the list is cut at a number, and ``found`` counts all. When
    ``complete`` is false, ``not_read`` names what could not be searched, so an empty list does not say that it is clean.
    """
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None or not ward_room.is_started:
        raise HTTPException(status_code=503, detail="ward_room_unavailable")
    report = await ward_room.find_records_by_text(request.text)
    logger.info(  # AD-1446: counts only, never the text or an excerpt
        "AD-1446: the Captain searched the Ward Room by a text: %d record(s) found, %d listed; %d archive file(s), "
        "%d place(s) not read",
        report.found, len(report.records), report.archive_files, report.unread,
    )
    return {
        "records": [
            {
                "kind": one.kind,
                "id": one.record_id,
                "thread_id": one.thread_id,
                "channel": one.channel,
                "author": one.author,
                "written_at": one.written_at,
                "found_in": one.found_in,
                "places": one.places,
                "excerpt": one.excerpt,
            }
            for one in report.records
        ],
        "found": report.found,
        "listed": len(report.records),
        "archive_files": report.archive_files,
        "complete": report.unread == 0,
        "not_read": {"count": report.unread, "first": list(report.unread_places)},
        "notes": list(FIND_NOTES),
    }
```

### S-5: `src/probos/cognitive/episodic.py` (1 block)

Base `:3274-3279`, in `iter_archived_episodes` (F6).

SEARCH:
```python
            except Exception:
                unrehydrated += 1
                logger.warning(
                    "AD-1340: archived episode %s could not be rehydrated; erasure cascades cannot match it",
                    record.episode_id, exc_info=True,
                )
```
REPLACE:
```python
            except Exception as exc:  # AD-1446 (#2359): no traceback, because a conversion error can quote a stored value
                unrehydrated += 1
                logger.warning(
                    "AD-1340: archived episode %s could not be rehydrated (%s); erasure cascades cannot match it",
                    record.episode_id, type(exc).__name__,
                )
```

### T-1: new file `tests/test_ad1446_ward_room_text_finder.py`

```python
"""AD-1446 (#2359): the Captain finds Ward Room replies and threads by a text, to erase them by their ids.

AD-1445's rig: a real ``WardRoomService`` over SQLite and its archive files in ``tmp_path``, asked through the real app's
route. Archive copies are written by the prune's own code, or by hand where a line must be wrong. The last tests hold the
three gaps of AD-1445 that this change repairs, and that a count of the statistics from before an erase or a requested
retention pass is not kept after it, however that ended. Does not prove: how long a search takes on a large archive, or
that no tool of an agent can reach the route while no token is configured (the contract's section 2.9 says which can).
"""

from __future__ import annotations

import asyncio
import importlib
import json
import os
import re
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos
from probos.cognitive.episode_archive import EpisodeArchiveIntegrityError
from tests.test_ad1340_s2a_lookup_route import _memory
from tests.test_ad1445_ward_room_erase import (
    EARLIER_MONTH,
    FIRST,
    FORGE,
    KEPT,
    MONTH,
    OTHER_ID,
    SECOND,
    THREAD_ID,
    TITLE,
    TOKEN,
    _archive,
    _archive_copy,
    _ask,
    _line,
    _reply,
    _rows,
    _run,
    _ship,
    _thread,
)

FINDER = "/api/security/forget/ward-room/find"
NOVEMBER = "ward_room_archive_2026-11.jsonl"


def _finder() -> Any:
    """The new module, looked up inside each test, so that a missing one is that test's own failure."""
    return importlib.import_module("probos.ward_room.find")


async def _find(ward_room: Any, tmp_path: Path, text: str) -> dict[str, Any]:
    answer = await _ask(ward_room, tmp_path, {"text": text}, path=FINDER)
    assert answer.status_code == 200, answer.text
    return dict(answer.json())


def _write(tmp_path: Path, **months: bytes) -> None:
    """Archive files by month, for example ``m2026_12=...``."""
    _archive(tmp_path).mkdir(parents=True, exist_ok=True)
    for month, content in months.items():
        (_archive(tmp_path) / f"ward_room_archive_{month[1:].replace('_', '-')}.jsonl").write_bytes(content)


def _record(**more: Any) -> bytes:
    """One archive line with the shape of a record; ``more`` puts a wrong value in."""
    whole = {"thread_id": OTHER_ID, "channel_id": "c", "title": "t", "body": KEPT, "posts": []}
    return (json.dumps({**whole, **more}) + "\n").encode()


# -- What is found, and where ---------------------------------------------------------------------------------------------


async def test_a_reply_is_found_by_its_text_and_is_gone_once_its_id_is_erased(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply, kept = await _reply(ward_room, thread.id, FIRST), await _reply(ward_room, thread.id, KEPT)
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        for name in (EARLIER_MONTH, MONTH):
            await _archive_copy(ward_room, _archive(tmp_path) / name)
        channel = await ward_room.get_channel_by_department("engineering")

        now = await _find(ward_room, tmp_path, "SPARE  coil was MOVED")
        earlier = await _find(ward_room, tmp_path, "hidden behind panel")

        record = {
            "kind": "post", "id": reply.id, "thread_id": thread.id, "channel": channel.name, "author": "Forge",
            "written_at": reply.created_at, "found_in": ["text"], "places": ["live", MONTH, EARLIER_MONTH],
            "excerpt": SECOND,
        }
        assert now["records"] == [record]
        assert earlier["records"] == [{**record, "found_in": ["earlier text"], "excerpt": FIRST}]
        for answer in (now, earlier):
            assert (answer["found"], answer["listed"], answer["archive_files"]) == (1, 1, 2)
            assert (answer["complete"], answer["not_read"]) == (True, {"count": 0, "first": []})
            assert "Nothing was erased" in " ".join(answer["notes"])

        erased = await _ask(ward_room, tmp_path, {f"{record['kind']}_id": record["id"]})

        assert erased.status_code == 200, erased.text
        for text in ("spare coil", "hidden behind panel"):
            again = await _find(ward_room, tmp_path, text)
            assert (again["records"], again["found"], again["complete"]) == ([], 0, True)
        assert [one["id"] for one in (await _find(ward_room, tmp_path, "93 percent"))["records"]] == [kept.id]


async def test_a_thread_is_found_by_its_title_and_its_opening_text_live_and_pruned(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        live = await _find(ward_room, tmp_path, "ARMOURY")
        await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
        await ward_room.prune_old_threads(archive_path=str(_archive(tmp_path) / MONTH))
        assert await _rows(ward_room, "SELECT id FROM threads") == [], "premise: pruned"

        pruned = await _find(ward_room, tmp_path, "ARMOURY")

        assert live["found"] == pruned["found"] == 1
        record = live["records"][0]
        assert (record["kind"], record["id"], record["thread_id"]) == ("thread", thread.id, thread.id)
        assert (record["found_in"], record["places"], record["excerpt"]) == (["title", "text"], ["live"], TITLE)
        assert pruned["records"] == [{**record, "places": [MONTH]}]


async def test_a_text_is_one_phrase_and_no_pattern(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        bolt = await _reply(ward_room, thread.id, "Bolt\n  twelve holds.")
        relay = await _reply(ward_room, thread.id, "Relay (4) is at 93.5 percent.")
        await _reply(ward_room, thread.id, "Relay 4 is at 9345 units.")
        for text, wanted in (("Bolt twelve", [bolt.id]), ("(4) is at", [relay.id]), ("93.5", [relay.id]), ("Relay percent", [])):
            answer = await _find(ward_room, tmp_path, text)
            assert [one["id"] for one in answer["records"]] == wanted, text


async def test_the_oldest_of_thirteen_archive_files_is_read(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        _write(tmp_path, m2024_12=_line(THREAD_ID, FIRST), **{f"m2025_{month:02d}": _line(OTHER_ID) for month in range(1, 13)})
        answer = await _find(ward_room, tmp_path, "spare coil")
        assert [(one["id"], one["places"]) for one in answer["records"]] == [
            (THREAD_ID, ["ward_room_archive_2024-12.jsonl"]),
        ]
        assert (answer["archive_files"], answer["complete"]) == (13, True)


# -- The answer has a length, and says so -----------------------------------------------------------------------------------


async def test_the_list_is_cut_and_the_number_is_not(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_finder(), "MAX_RECORDS_LISTED", 2)
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        replies = [await _reply(ward_room, thread.id, f"Crate {number} holds a flux valve.") for number in range(3)]
        for number, reply in enumerate(replies):
            await _run(ward_room, "UPDATE posts SET created_at = ? WHERE id = ?", 1000.0 + number, reply.id)
        await _archive_copy(ward_room, _archive(tmp_path) / MONTH)

        answer = await _find(ward_room, tmp_path, "flux valve")

        assert (answer["found"], answer["listed"], answer["complete"]) == (3, 2, True)
        assert [(one["id"], one["places"]) for one in answer["records"]] == [
            (reply.id, ["live", MONTH]) for reply in (replies[2], replies[1])
        ], "the newest first, and every place of a listed record"


async def test_an_excerpt_is_short_and_shows_where_it_is_cut(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        body = "a" * 100 + " panel nine " + "b" * 500
        await _reply(ward_room, (await _thread(ward_room)).id, body)
        answer = await _find(ward_room, tmp_path, "panel nine")
        assert [one["excerpt"] for one in answer["records"]] == ["..." + body[61:261] + "..."]


# -- What cannot be read is said --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(b'{"thread_id": "aaaa\n', id="cut-short"),
        pytest.param(_record(thread_id=""), id="an-empty-thread-id"),
        pytest.param(_record(posts=[{"id": "p"}]), id="a-reply-without-a-text"),
        pytest.param(_record(posts=[{"id": "p", "body": "b", "earlier_bodies": {"body": FIRST}}]), id="earlier-texts-in-no-list"),
    ],
)
async def test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched(tmp_path: Path, line: bytes) -> None:
    async with _ship(tmp_path) as ward_room:
        _write(tmp_path, m2026_12=line + _line(THREAD_ID, FIRST))
        answer = await _find(ward_room, tmp_path, "spare coil")
        assert [one["id"] for one in answer["records"]] == [THREAD_ID]
        assert (answer["complete"], answer["not_read"]) == (False, {"count": 1, "first": [f"{MONTH} line 1"]})


@pytest.mark.parametrize(
    ("case", "place"),
    [
        pytest.param("file", NOVEMBER, id="a-file-that-does-not-open"),
        pytest.param("directory", "ward_room_archive_unknown", id="no-archive-directory"),
    ],
)
async def test_an_archive_that_cannot_be_read_does_not_look_clean(tmp_path: Path, case: str, place: str) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        if case == "file":
            (_archive(tmp_path) / NOVEMBER).mkdir(parents=True)  # a directory of that name: opening it fails
        else:
            ward_room._archive_dir = None
        answer = await _find(ward_room, tmp_path, "spare coil")
        assert [(one["id"], one["places"]) for one in answer["records"]] == [(reply.id, ["live"])]
        assert (answer["complete"], answer["not_read"]) == (False, {"count": 1, "first": [place]})


async def test_the_list_of_unread_places_is_cut_and_their_number_is_not(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        _write(tmp_path, m2026_12=b"[]\n" * 25)
        answer = await _find(ward_room, tmp_path, "spare coil")
        assert answer["not_read"] == {"count": 25, "first": [f"{MONTH} line {number}" for number in range(1, 21)]}


async def test_a_line_that_was_edited_by_hand_does_not_break_the_answer(tmp_path: Path) -> None:
    """A time that is no number and half of a surrogate pair: JSON can hold both, and an answer cannot."""
    async with _ship(tmp_path) as ward_room:
        _write(tmp_path, m2026_12=_record(title="panel nine \ud800", created_at=float("nan")))
        answer = await _find(ward_room, tmp_path, "panel nine")
        assert [(one["excerpt"], one["written_at"]) for one in answer["records"]] == [("panel nine ?", None)]
        report = await ward_room.find_records_by_text("panel nine")  # the framework can turn such a time into null itself
        assert [one.written_at for one in report.records] == [None]


# -- A read, and a quiet one ------------------------------------------------------------------------------------------------


class _Watched:
    """The real factory. For each connection it gave, it notes at the end whether SQLite refused writes on it."""

    def __init__(self, real: Any) -> None:
        self._real = real
        self.query_only: list[int] = []

    async def connect(self, db_path: str) -> Any:
        db = await self._real.connect(db_path)
        ends = db.close

        async def notes_and_ends() -> None:
            async with db.execute("PRAGMA query_only") as cursor:
                self.query_only.append((await cursor.fetchone())[0])
            await ends()

        db.close = notes_and_ends
        return db


async def _state(ward_room: Any, tmp_path: Path) -> tuple[Any, ...]:
    """The bytes of the Ward Room's files (the -shm file is an index of the log) and SQLite's two counters of changes."""
    files = {
        path.name: path.read_bytes()
        for path in (tmp_path / "room").rglob("*")
        if path.is_file() and not path.name.endswith("-shm")
    }
    return files, await _rows(ward_room, "PRAGMA data_version"), ward_room._db.total_changes


async def test_a_search_changes_nothing(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        await _archive_copy(ward_room, _archive(tmp_path) / MONTH)
        watched = ward_room._connection_factory = _Watched(ward_room._connection_factory)
        before = await _state(ward_room, tmp_path)
        assert {"wr.db", "wr.db-wal", MONTH} <= set(before[0]), "premise: the files are there"

        answer = await _find(ward_room, tmp_path, "spare coil")

        assert answer["records"][0]["places"] == ["live", MONTH], "premise: both were read"
        assert await _state(ward_room, tmp_path) == before
        assert watched.query_only == [1]


async def test_no_text_reaches_the_log(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        await _archive_copy(ward_room, _archive(tmp_path) / EARLIER_MONTH)
        _write(tmp_path, m2026_12=b'{"thread_id": "' + FIRST.encode() + b"\n")
        caplog.set_level("DEBUG")
        caplog.clear()

        answer = await _find(ward_room, tmp_path, "hidden behind panel nine")
        refused = await _ask(ward_room, tmp_path, {"text": "hidden behind panel nine", "more": 1}, path=FINDER)

        assert (answer["found"], answer["complete"], refused.status_code) == (1, False, 422), "premise: found, and one line not read"
        assert "1 record(s) found, 1 listed; 2 archive file(s), 1 place(s) not read" in caplog.text
        for text in ("panel nine", "locker twelve", "spare coil"):
            assert text not in caplog.text, text


# -- What the route takes, and from whom ------------------------------------------------------------------------------------


@pytest.mark.parametrize(("text", "found"), [pytest.param("nin", 1, id="shortest"), pytest.param("x" * 120, 0, id="longest")])
async def test_the_shortest_and_the_longest_text_are_taken(tmp_path: Path, text: str, found: int) -> None:
    async with _ship(tmp_path) as ward_room:
        await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        assert (await _find(ward_room, tmp_path, text))["found"] == found


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"text": "ni"}, id="too-short"),
        pytest.param({"text": " n  i "}, id="too-short-without-its-spaces"),
        pytest.param({"text": "    "}, id="blank"),
        pytest.param({"text": "x" * 121}, id="too-long"),
        pytest.param({"text": ["panel nine"]}, id="a-list"),
        pytest.param({"text": "panel nine", "erase": True}, id="a-field-beside-it"),
        pytest.param({}, id="none"),
    ],
)
async def test_another_body_is_refused(tmp_path: Path, body: dict[str, Any]) -> None:
    async with _ship(tmp_path) as ward_room:
        answer = await _ask(ward_room, tmp_path, body, path=FINDER)
        assert answer.status_code == 422, answer.text


async def test_a_second_text_under_the_same_name_is_refused(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        twice = b'{"text": "panel nine", "text": "locker twelve"}'
        as_json = {"Content-Type": "application/json"}
        answer = await _ask(ward_room, tmp_path, None, path=FINDER, content=twice, headers=as_json)
        assert answer.status_code == 422, answer.text
        assert answer.json()["detail"] == "repeated_member_in_body"


async def test_a_configured_token_guards_the_finder(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        answers = [
            (await _ask(ward_room, tmp_path, {"text": "panel nine"}, path=FINDER, token=TOKEN, headers=headers)).status_code
            for headers in (None, {"Authorization": "Bearer wrong"}, {"Authorization": f"Bearer {TOKEN}"})
        ]
    assert answers == [401, 401, 200]


@pytest.mark.parametrize("case", ["none", "stopped"])
async def test_a_ward_room_that_is_not_open_says_so(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room:
        pass
    answer = await _ask(None if case == "none" else ward_room, tmp_path, {"text": "panel nine"}, path=FINDER)
    assert answer.status_code == 503, answer.text
    assert answer.json()["detail"] == "ward_room_unavailable"


async def test_nothing_but_the_route_calls_the_finder(tmp_path: Path) -> None:
    """The names of the finder in the whole package, so a tool that gains one is seen here. The crew's lookup takes ids."""
    root = Path(probos.__file__).parent
    names = re.compile(r"find_records_by_text|find_in_ward_room|ward_room\.find\b|ward-room/find")
    holding = {
        path.relative_to(root).as_posix() for path in root.rglob("*.py") if names.search(path.read_text(encoding="utf-8"))
    }
    assert holding == {"routers/security.py", "ward_room/find.py", "ward_room/service.py"}
    async with _ship(tmp_path) as ward_room:
        await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        looked = await ward_room.lookup_record(FORGE, "spare coil")
        assert (looked.outcome, looked.matches) == ("invalid_ref", ())


# -- The three gaps that AD-1445 recorded -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(_record(thread_id=""), id="thread"),
        pytest.param(_record(channel_id=""), id="channel"),
        pytest.param(_record(posts=[{"id": "", "body": "b"}]), id="reply"),
    ],
)
async def test_an_archive_line_with_an_empty_id_refuses_an_erase(tmp_path: Path, line: bytes) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        _write(tmp_path, m2026_12=line)
        answer = await _ask(ward_room, tmp_path, {"thread_id": thread.id})
        assert answer.status_code == 409, answer.text
        assert answer.json()["detail"]["where"] == f"{MONTH} line 1"
        assert await _rows(ward_room, "SELECT id FROM threads") == [(thread.id,)]


async def test_an_episode_that_cannot_be_made_again_is_logged_without_its_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    class Archive:
        """One archived row whose time is a sentence."""

        async def iter_records(self, *, page_size: int) -> Any:
            yield SimpleNamespace(episode_id="ep-000", document="d", metadata={"timestamp": FIRST})

    async with _memory(tmp_path / "memory", "archive") as rig:
        with monkeypatch.context() as patch:
            patch.setattr(rig.em, "_archive_or_none", Archive)
            with pytest.raises(EpisodeArchiveIntegrityError):
                _ = [episode async for episode in rig.em.iter_archived_episodes()]
    assert "ep-000" in caplog.text and "ValueError" in caplog.text, "premise: the row was met and is named"
    assert FIRST not in caplog.text


async def test_a_failed_count_does_not_hide_a_finished_erase(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fails() -> dict[str, Any]:
        raise RuntimeError("the statistics cannot be read")

    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        assert (await ward_room.get_stats())["total_threads"] == 1, "premise: a count is made, and kept"
        with monkeypatch.context() as patch:
            patch.setattr(ward_room, "_build_stats", fails)
            answer = await _ask(ward_room, tmp_path, {"thread_id": thread.id})
        assert answer.status_code == 200, answer.text
        assert (await ward_room.get_stats())["total_threads"] == 0, "the next reader counts again"


def _hold_a_count(ward_room: Any, monkeypatch: pytest.MonkeyPatch) -> tuple[threading.Event, threading.Event]:
    """Hold the next count where it asks for the file's size, after its last SELECT. Gives ``(counted, go_on)``.

    A hold that is not ended by ``go_on`` in time fails that count, and with it the test that awaits it.
    """
    counted, go_on, size_of = threading.Event(), threading.Event(), os.path.getsize

    def holds_the_first_count(path: Any) -> int:
        if path == ward_room.db_path and not counted.is_set():
            counted.set()
            assert go_on.wait(30), "premise: the count was held until it was let go"
        return size_of(path)

    monkeypatch.setattr(os.path, "getsize", holds_the_first_count)
    return counted, go_on


@pytest.mark.parametrize(
    ("counting", "meanwhile"),
    [
        pytest.param("get_stats", "erase", id="a-reader-and-an-erase"),
        pytest.param("get_stats", "erase-in-part", id="a-reader-and-an-erase-in-part"),
        pytest.param("get_stats", "pass", id="a-reader-and-a-pass"),
        pytest.param("prune_old_threads", "erase", id="a-pass-and-an-erase"),
        pytest.param("run_prune", "erase", id="a-completed-pass-and-an-erase"),
    ],
)
async def test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, counting: str, meanwhile: str,
) -> None:
    """``counting`` has asked its last SELECT and is held at the file's size, by events, until ``meanwhile`` has ended."""

    def refuses(*_args: Any) -> None:
        raise OSError("the disk went away")

    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        if meanwhile == "erase-in-part":
            await _archive_copy(ward_room, _archive(tmp_path) / MONTH)
            monkeypatch.setattr("probos.ward_room.erase.rewrite_archive", refuses)
        elif meanwhile == "pass":
            await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
        counted, go_on = _hold_a_count(ward_room, monkeypatch)
        count = asyncio.create_task(getattr(ward_room, counting)())
        try:
            assert await asyncio.to_thread(counted.wait, 30), "premise: the count was made, and is held"
            if meanwhile == "pass":
                assert (await ward_room.run_prune(approve_up_to=1))["threads_pruned"] == 1, "premise: a row went"
            else:
                answer = await _ask(ward_room, tmp_path, {"thread_id": thread.id})
                wanted = 503 if meanwhile == "erase-in-part" else 200
                assert answer.status_code == wanted, f"premise: the live row went: {answer.text}"
        finally:
            go_on.set()
            held = await count
        if counting == "get_stats":
            assert held["total_threads"] == 1, "premise: it was counted before the row went"

        assert (await ward_room.get_stats())["total_threads"] == 0, "the older count was kept"


@pytest.mark.parametrize("ending", ["cancelled", "failed"])
@pytest.mark.parametrize("retention", ["prune_old_threads", "run_prune"])
async def test_a_pass_that_deleted_and_then_broke_off_leaves_no_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, retention: str, ending: str,
) -> None:
    """One of two threads goes, then the pass is cancelled or cannot write its second batch.

    Before the pass one count is kept, and an older one is held, by events, until the pass has ended.
    """
    asked: dict[str, dict[str, Any]] = {
        "prune_old_threads": {"archive_path": str(_archive(tmp_path) / MONTH)},
        "run_prune": {"approve_up_to": 2},
    }
    raised = {"cancelled": asyncio.CancelledError, "failed": OSError}
    writing, may_write = threading.Event(), threading.Event()
    written: list[str] = []

    async with _ship(tmp_path) as ward_room:
        write = ward_room._threads._write_archive_sync

        def writes_one_batch(path: str, records: list[dict[str, Any]]) -> None:
            written.append(path)
            if len(written) == 2:
                raise OSError("the disk went away")
            writing.set()
            assert may_write.wait(30), "premise: the first write was held until it was let go"
            write(path, records)

        await _thread(ward_room)
        await _thread(ward_room, "The relay", KEPT)
        await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
        monkeypatch.setattr("probos.ward_room.threads.PRUNE_BATCH_THREADS", 1)
        monkeypatch.setattr(ward_room._threads, "_write_archive_sync", writes_one_batch)
        counted, go_on = _hold_a_count(ward_room, monkeypatch)
        older = asyncio.create_task(ward_room.get_stats())
        try:
            assert await asyncio.to_thread(counted.wait, 30), "premise: a count was made, and is held"
            assert (await ward_room.get_stats())["total_threads"] == 2, "premise: a second count was made"
            assert ward_room._last_stats is not None, "premise: and is kept"
            work = asyncio.create_task(getattr(ward_room, retention)(**asked[retention]))
            try:
                assert await asyncio.to_thread(writing.wait, 30), "premise: the first batch is being written"
                if ending == "cancelled":
                    work.cancel()  # the pass ends the batch at work first
            finally:
                may_write.set()
                [ended] = await asyncio.gather(work, return_exceptions=True)
            assert type(ended) is raised[ending], f"the pass must raise what stopped it: {ended!r}"
            assert len(await _rows(ward_room, "SELECT id FROM threads")) == 1, "premise: one thread went"
            assert ward_room._last_stats is None, "the count from before the pass stayed"
        finally:
            go_on.set()
            held = await older
        assert held["total_threads"] == 2, "premise: it was counted before the pass"

        assert (await ward_room.get_stats())["total_threads"] == 1, "the older count was kept"
```

**What the blocks of T-1 are after review round 2.** T-1 is one new file, so it has no SEARCH. Changed against the second candidate: its docstring, the hold of a count (moved into `_hold_a_count`, with the asserted wait), the function above that now uses it, and one new function at the end.

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1446 (YYYY-MM-DD), #2359 -- the Captain finds Ward Room posts and threads by a text, to erase them by id.** Slice 2; it ends #2359.
- **Why.** The erase of AD-1445 takes a whole id, and nothing gave the Captain the id of a reply from what it said.
- **Change.** `POST /api/security/forget/ward-room/find` takes a text and returns the records that hold it, live, in what a reply said before its edits, and in every archive file: the id, the places and a short excerpt. It erases nothing, writes nothing, and logs counts only.
- **Honest limits.** The list is cut at 50 records and the whole number is given. What could not be read is named, and `complete` is then `false`. Episodes, the journal, the chat transcripts, the logs and the backups are not searched.
- **Repaired with it.** Three gaps of AD-1445: an archive line with an empty id refuses an erase, an archived episode that cannot be made again is logged without its stored value, and a failed count of the statistics no longer hides a finished erase. A count that began before an erase ended is not kept after it.
- **Recorded.** Three fault cases of the finder, in #2333.
- **For the Captain.** While no crew-scope token is configured and the credential store can be read, an agent's shell command, and its `run_python` where that is enabled, can reach both routes; an enabled browser may.
- **Shown by.** `tests/test_ad1446_ward_room_text_finder.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1446 -- a text finds Ward Room records and never erases them, and only the list is cut (YYYY-MM-DD, #2359)

**Decision.** The Captain searches the Ward Room by a text and gets ids. Erasing stays a second act, by one id (AD-1445).

**No bound stops the search.** A bound on bytes, files or time would leave the older archive files out of reach, because there is no way to go on from it. Every record and file is read; the list in the answer is cut, and the whole number stands beside it.

**What cannot be read is named, and the search goes on.** The erase refuses at such a line; a preview that refused would hide what it found.

**A read by construction.** The live store is read over a connection that refuses writes, before the archive files and without the prune's lock: the prune writes a thread to a file before it deletes the row.

**Rejected.** A full-text index (one more copy of the text to erase); a refusal while no token is configured (the routes under `/api/wardroom` give the same texts without a guard); erasing from the finder.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1446_ward_room_text_finder.py -n 0 -q -rf` | 44 failed, 0 passed (section 5) |
| R2 | C1 | the same | 44 passed |
| R3 | C1 | `tests/test_ad1445_ward_room_erase.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false` (section 7).

**What each red case of R1 fails on first** (a reading, to be compared with the run; 42 + 1 + 1 = 44):

- **`AssertionError`, 42 cases:** all but the two below. The five cases of `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it` fail on their last line, 1 in place of 0: the base keeps every count when it is done, so the held one is kept last. The four cases of `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` fail on "the count from before the pass stayed": the base touches the kept count only after a pass that succeeded. 28 of the 42 fail on the answer's status, because the finder's route is not there. `test_nothing_but_the_route_calls_the_finder` fails on the set of files, which is empty. The three cases of `test_an_archive_line_with_an_empty_id_refuses_an_erase` get 200 in place of 409. `test_an_episode_that_cannot_be_made_again_is_logged_without_its_value` finds the sentence in the traceback of the log.
- **`ModuleNotFoundError`, no module `probos.ward_room.find`, 1 case:** `test_the_list_is_cut_and_the_number_is_not`.
- **`RuntimeError`, "the statistics cannot be read", 1 case:** `test_a_failed_count_does_not_hide_a_finished_erase`. The test's client raises an error of the app as it is.

A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | Point of the request |
|---|---|---|---|
| `test_a_reply_is_found_by_its_text_and_is_gone_once_its_id_is_erased` | 1 | **red** | the chain; 2, 3, 4 |
| `test_a_thread_is_found_by_its_title_and_its_opening_text_live_and_pruned` | 1 | **red** | 3, 4 |
| `test_a_text_is_one_phrase_and_no_pattern` | 1 | **red** | 2 |
| `test_the_oldest_of_thirteen_archive_files_is_read` | 1 | **red** | 2, 3 |
| `test_the_list_is_cut_and_the_number_is_not` | 1 | **red** | 2 |
| `test_an_excerpt_is_short_and_shows_where_it_is_cut` | 1 | **red** | 4 |
| `test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched` (`cut-short`, `an-empty-thread-id`, `a-reply-without-a-text`, `earlier-texts-in-no-list`) | 4 | **red** | 2 |
| `test_an_archive_that_cannot_be_read_does_not_look_clean` (`a-file-that-does-not-open`, `no-archive-directory`) | 2 | **red** | 2 |
| `test_the_list_of_unread_places_is_cut_and_their_number_is_not` | 1 | **red** | 2 |
| `test_a_line_that_was_edited_by_hand_does_not_break_the_answer` | 1 | **red** | 2 |
| `test_a_search_changes_nothing` | 1 | **red** | 1 |
| `test_no_text_reaches_the_log` | 1 | **red** | 4 |
| `test_the_shortest_and_the_longest_text_are_taken` (`shortest`, `longest`) | 2 | **red** | 2 |
| `test_another_body_is_refused` (`too-short`, `too-short-without-its-spaces`, `blank`, `too-long`, `a-list`, `a-field-beside-it`, `none`) | 7 | **red** | 1, 2 |
| `test_a_second_text_under_the_same_name_is_refused` | 1 | **red** | 1 |
| `test_a_configured_token_guards_the_finder` | 1 | **red** | 1 |
| `test_a_ward_room_that_is_not_open_says_so` (`none`, `stopped`) | 2 | **red** | 1 |
| `test_nothing_but_the_route_calls_the_finder` | 1 | **red** | 5 |
| `test_an_archive_line_with_an_empty_id_refuses_an_erase` (`thread`, `channel`, `reply`) | 3 | **red** | 7, F5 |
| `test_an_episode_that_cannot_be_made_again_is_logged_without_its_value` | 1 | **red** | 7, F6 |
| `test_a_failed_count_does_not_hide_a_finished_erase` | 1 | **red** | 7, F7 |
| `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it` (`a-reader-and-an-erase`, `a-reader-and-an-erase-in-part`, `a-reader-and-a-pass`, `a-pass-and-an-erase`, `a-completed-pass-and-an-erase`) | 5 | **red** | review round 1, DR1 |
| `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` (`prune_old_threads-cancelled`, `prune_old_threads-failed`, `run_prune-cancelled`, `run_prune-failed`) | 4 | **red** | review round 2, F1 |

Twenty-three functions, 44 cases, all red on the base. By reading, the function of DR1 is red on the first candidate too (tree `d71801f7593f2048fdce3ffa21226a2db213edfe`): it emptied the kept count and let the held one be kept afterwards. The function of F1 is red on the second (tree `3aaf410a54139e1c4fdab1cad22da0eb5426225d`): it dropped the count only after a pass that returned. **Today's behaviour of the erase is held by AD-1445's own file,** which this contract does not change (R3).

**How "it changes nothing" is shown.** The test compares the bytes of the database, its log and the archive file, and SQLite's two counters: `PRAGMA data_version` moves when another connection commits, and `total_changes` when the shared one writes. It also asks the finder's own connection whether it refused writes. The `-shm` file is left out: it is the log's index, and any reader may mark it.

**What the tests replace:** the list's length in one test, the connection factory by one that passes through, the archive of an episodic memory and the count of the statistics in one test each, and in the last two functions `os.path.getsize` (held for the first count of the Ward Room's file), `rewrite_archive` (one case), and the prune's batch size and its archive write (the new function; the write itself is the real one). No test sleeps.

**The waits for events, and what an expired one does.** Each ends after 30 seconds at the latest, and each result is asserted. If a hold of a count ends before it was let go, the count raises, nothing is kept from it, and the test fails when it awaits that count. If the hold of the archive write ends early, that write raises and its batch deletes nothing: the pass then ends with another error, or the premise "one thread went" fails. So a slow machine can fail these two functions, and cannot make them pass.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert: that run proves nothing, and the mutant is not counted as killed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/ward_room/find.py` | `for word in words), re.IGNORECASE)` | `for word in words))` | `test_a_reply_is_found_by_its_text_and_is_gone_once_its_id_is_erased`, `test_a_thread_is_found_by_its_title_and_its_opening_text_live_and_pruned` |
| M2 | `src/probos/ward_room/find.py` | `return re.compile(r"\s+".join(` | `return re.compile(" ".join(` | `test_a_text_is_one_phrase_and_no_pattern` |
| M3 | `src/probos/ward_room/find.py` | `.join(re.escape(word) for word in words)` | `.join(word for word in words)` | `test_a_text_is_one_phrase_and_no_pattern` |
| M4 | `src/probos/ward_room/find.py` | `if visible < MIN_TEXT_CHARS or len(text) > MAX_TEXT_CHARS:` | `if len(text) > MAX_TEXT_CHARS:` | `test_another_body_is_refused` (`too-short`, `too-short-without-its-spaces`, `blank`) |
| M5 | `src/probos/ward_room/find.py` | `if visible < MIN_TEXT_CHARS or len(text) > MAX_TEXT_CHARS:` | `if visible < MIN_TEXT_CHARS:` | `test_another_body_is_refused` (`too-long`) |
| M6 | `src/probos/ward_room/find.py` | `if visible < MIN_TEXT_CHARS or len(text) > MAX_TEXT_CHARS:` | `if visible <= MIN_TEXT_CHARS or len(text) >= MAX_TEXT_CHARS:` | `test_the_shortest_and_the_longest_text_are_taken` |
| M7 | `src/probos/ward_room/find.py` | `visible = sum(len(word) for word in words)` | `visible = len(text)` | `test_another_body_is_refused` (`too-short-without-its-spaces`, `blank`) |
| M8 | `src/probos/ward_room/find.py` | `if len(self._listed) >= MAX_RECORDS_LISTED:` | `if False:` | `test_the_list_is_cut_and_the_number_is_not` |
| M9 | `src/probos/ward_room/find.py` | `found=len(self._found),` | `found=len(self._listed),` | `test_the_list_is_cut_and_the_number_is_not` |
| M10 | `src/probos/ward_room/find.py` | `"FROM post_earlier_bodies e LEFT JOIN posts p ON p.id = e.post_id "` | `"FROM (SELECT * FROM post_earlier_bodies WHERE 0) e LEFT JOIN posts p ON p.id = e.post_id "` | `test_a_reply_is_found_by_its_text_and_is_gone_once_its_id_is_erased` |
| M11 | `src/probos/ward_room/find.py` | `texts = [(IN_TEXT, post.get("body")), *((IN_EARLIER, _body_of(one)) for one in earlier)]` | `texts = [(IN_TEXT, post.get("body"))]` | `test_a_reply_is_found_by_its_text_and_is_gone_once_its_id_is_erased`, `test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched` (`earlier-texts-in-no-list`) |
| M12 | `src/probos/ward_room/find.py` | `for path in reversed(paths):` | `for path in reversed(paths[-12:]):` | `test_the_oldest_of_thirteen_archive_files_is_read` |
| M13 | `src/probos/ward_room/find.py` | `search.not_read(f"{path.name} line {number}")` | `pass` | `test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched`, `test_the_list_of_unread_places_is_cut_and_their_number_is_not`, `test_no_text_reaches_the_log` |
| M14 | `src/probos/ward_room/find.py` | `if record is None or not _look_at_archived(search, path.name, record):` | `if record is None or _look_at_archived(search, path.name, record) is None:` | `test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched` (`a-reply-without-a-text`, `earlier-texts-in-no-list`) |
| M15 | `src/probos/ward_room/find.py` | `search.not_read(path.name)` | `pass` | `test_an_archive_that_cannot_be_read_does_not_look_clean` (`a-file-that-does-not-open`) |
| M16 | `src/probos/ward_room/find.py` | `search.not_read(ARCHIVE_UNKNOWN)` | `pass` | `test_an_archive_that_cannot_be_read_does_not_look_clean` (`no-archive-directory`) |
| M17 | `src/probos/ward_room/find.py` | `if len(self._unread_places) < MAX_UNREAD_LISTED:` | `if True:` | `test_the_list_of_unread_places_is_cut_and_their_number_is_not` |
| M18 | `src/probos/ward_room/find.py` | `await db.execute("PRAGMA query_only=ON")` | `await db.execute("PRAGMA query_only=OFF")` | `test_a_search_changes_nothing` |
| M19 | `src/probos/ward_room/find.py` | `start = max(0, match.start() - EXCERPT_LEAD)` | `start = 0` | `test_an_excerpt_is_short_and_shows_where_it_is_cut` |
| M20 | `src/probos/ward_room/find.py` | `end = min(len(text), start + EXCERPT_CHARS)` | `end = len(text)` | `test_an_excerpt_is_short_and_shows_where_it_is_cut` |
| M21 | `src/probos/ward_room/find.py` | `return value.encode("utf-8", "replace").decode("utf-8") if type(value) is str else ""` | `return value if type(value) is str else ""` | `test_a_line_that_was_edited_by_hand_does_not_break_the_answer` |
| M22 | `src/probos/ward_room/find.py` | `return value if type(value) is float and math.isfinite(value) else None` | `return value if type(value) is float else None` | `test_a_line_that_was_edited_by_hand_does_not_break_the_answer` |
| M23 | `src/probos/ward_room/find.py` | `if place not in record.places:` | `if not record.places:` | `test_a_reply_is_found_by_its_text_and_is_gone_once_its_id_is_erased`, `test_the_list_is_cut_and_the_number_is_not`, `test_a_search_changes_nothing` |
| M24 | `src/probos/ward_room/find.py` | `if part not in record.found_in:` | `if not record.found_in:` | `test_a_thread_is_found_by_its_title_and_its_opening_text_live_and_pruned` |
| M25 | `src/probos/routers/security.py` | `Depends(require_crew_scope),  # AD-1446: guarded as the erase is` | `Depends(get_runtime),` | `test_a_configured_token_guards_the_finder` |
| M26 | `src/probos/routers/security.py` | `Depends(_refuse_a_repeated_member),  # AD-1446: as the erase` | `Depends(get_runtime),` | `test_a_second_text_under_the_same_name_is_refused` |
| M27 | `src/probos/routers/security.py` | `model_config = {"extra": "forbid"}  # AD-1446: another field is an error, never ignored` | `model_config = {}` | `test_another_body_is_refused` (`a-field-beside-it`), `test_no_text_reaches_the_log` |
| M28 | `src/probos/routers/security.py` | `report = await ward_room.find_records_by_text(request.text)` | `report = await ward_room.find_records_by_text(request.text); logger.info("%s", request.text)` | `test_no_text_reaches_the_log` |
| M29 | `src/probos/routers/security.py` | `"complete": report.unread == 0,` | `"complete": True,` | `test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched`, `test_an_archive_that_cannot_be_read_does_not_look_clean`, `test_no_text_reaches_the_log` |
| M30 | `src/probos/ward_room/erase.py` | `return type(value) is str and value != ""` | `return type(value) is str` | `test_an_archive_line_with_an_empty_id_refuses_an_erase`, `test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched` (`an-empty-thread-id`) |
| M31 | `src/probos/ward_room/service.py` | `self._drop_stats()  # AD-1446: however it ended, and without counting here` | `pass` | `test_a_failed_count_does_not_hide_a_finished_erase`, `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it` (`a-reader-and-an-erase`, `a-reader-and-an-erase-in-part`, `a-pass-and-an-erase`, `a-completed-pass-and-an-erase`) |
| M32 | `src/probos/ward_room/service.py` | `self._drop_stats()  # AD-1446: however it ended, and without counting here` | `self._drop_stats(); await self._build_stats()` | `test_a_failed_count_does_not_hide_a_finished_erase` |
| M33 | `src/probos/cognitive/episodic.py` | `record.episode_id, type(exc).__name__,` | `record.episode_id, repr(exc),` | `test_an_episode_that_cannot_be_made_again_is_logged_without_its_value` |
| M34 | `src/probos/ward_room/service.py` | `if began == self._stats_version:` | `if True:` | `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it`, `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` |
| M35 | `src/probos/ward_room/service.py` | `self._stats_version += 1` | `pass` | `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it`, `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` |
| M36 | `src/probos/ward_room/service.py` | `self._drop_stats()  # AD-1446: however it ended, and without counting here` | `__import__("sys").exc_info()[0] or self._drop_stats()` | `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it` (`a-reader-and-an-erase-in-part`) |
| M37 | `src/probos/ward_room/service.py` | `self._drop_stats()  # AD-1446: however this pass ended, for its batches are committed one by one` | `pass` | `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` (`prune_old_threads-cancelled`, `prune_old_threads-failed`) |
| M38 | `src/probos/ward_room/service.py` | `self._drop_stats()  # AD-1446: however the pass ended, a held one too` | `pass` | `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` (`run_prune-cancelled`, `run_prune-failed`), `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it` (`a-reader-and-a-pass`) |
| M39 | `src/probos/ward_room/service.py` | `await self._build_stats()  # AD-1446: after this pass` | `self._last_stats = await self._build_stats()` | `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it` (`a-pass-and-an-erase`) |
| M40 | `src/probos/ward_room/service.py` | `await self._build_stats()  # AD-1446: after a completed pass` | `self._last_stats = await self._build_stats()` | `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it` (`a-completed-pass-and-an-erase`) |
| M41 | `src/probos/ward_room/service.py` | `self._drop_stats()  # AD-1446: however this pass ended, for its batches are committed one by one` | `__import__("sys").exc_info()[0] or self._drop_stats()` | `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` (`prune_old_threads-cancelled`, `prune_old_threads-failed`) |
| M42 | `src/probos/ward_room/service.py` | `self._drop_stats()  # AD-1446: however the pass ended, a held one too` | `__import__("sys").exc_info()[0] or self._drop_stats()` | `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` (`run_prune-cancelled`, `run_prune-failed`) |
| M43 | `src/probos/ward_room/service.py` | `self._last_stats = None` | `pass` | `test_a_failed_count_does_not_hide_a_finished_erase`, `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count` |
| control | `src/probos/ward_room/find.py` | `#: Records in one answer. All are counted.` | `#: Records in one answer.` | `none` |

Forty-three mutants and the control. M41 and M42 are the second candidate's defect: a drop only when the pass returned. Five rules have no mutant, because no test here can see them: that the live store is read before the files, that no lock is taken, that a file is read off the event loop, that a completed pass counts again (a reader would count for itself), and that a held pass drops the kept count. A sixth has none because it takes two lines: that `_build_stats` reads the number before its first `SELECT`. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the five source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command. **`PROBOS_NATS_ENABLED` is unset or `false` for every command of sections 4 and 7:** `tests/conftest.py` keeps a value that it finds, and some files of these groups start a whole ship.

| Group | Files |
|---|---|
| G1 the change and the Ward Room | `test_ad1446_ward_room_text_finder`, `test_ad1445_ward_room_erase`, `test_ad1443_reply_source_and_edit_history`, `test_ward_room`, `test_ward_room_dms`, `test_ward_room_identity_keys`, `test_ad1347_s4_ward_room_lookup`, `test_ad1347_s4_chain_lookup`, `test_ad1440_look_into_an_open_room`, `test_bf1020_s2_whole_post_lookup`, `test_bf1180_retention_counts_the_time_the_ship_ran`, `test_ad613_wardroom_performance`, `test_ad615_wardroom_db_hardening`, `test_bf903_ward_room_scope`, `test_api_wardroom` |
| G2 the erase of episodes, and the guard | `test_erasure_manager`, `test_bf868_erasure_declared_fields`, `test_bf905_erasure_live_scan`, `test_bf939_forget_route`, `test_bf939_shared_attachment_ownership`, `test_ad1340_s1_erasure`, `test_ad1340_s1b_erasure_reaches_the_knowledge_store`, `test_ad1340_s2a_lookup_route`, `test_ad1340_s2b_restore_route`, `test_ad1341_s3_erasure_cascade`, `test_ad1341_s4_exit_note_erasure`, `test_ad722b_1_crew_scope_auth`, `test_bf908_crew_scope_token`, `test_ad1025b_path_anchoring` |
| G3 the censuses of writes | `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_writes`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_service` |
| G4 the tests that read the changed files as text | `test_bf164_stale_unread_dm`, `test_bf984_recall_gate_coverage`, `test_bf984_rebuild_binding`, `test_ad1426_s2_episode_contradictions`, `test_ad541b_reconsolidation`, `test_ad593_pruning_acceleration`, `test_introspect_design`, `test_self_monitoring`, `test_bf903_seam_was_open`, `test_bf791_bf792_bypass_egress` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1256_store_registry`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad680_public_runtime_api`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/`.** (1) By name: `iter_archived_episodes`, `_last_stats`, `get_stats`, `_record_of`, `could not be rehydrated`. (2) By path: `ward_room/` with `threads`, `service`, `models`, `lookup` and `erase`, `routers/security`, `episodic.py`, and `read_text`, `getsource` and `ast.parse` on those files. **No census moves:** `find.py` opens files with `"rb"`, which the census of file writes does not count (its own synthetic case says so), and its SQL starts with `SELECT` and `PRAGMA`, which the census of SQL writes does not count. The same paths were searched in the `.yaml` baselines of `docs/development` (two dataclasses of `ward_room/models.py`, unchanged) and in `scripts` (`select_tests.py` lists `routers/security.py`). The search ran in the drafting worktree, which is older than the tip; every file that a block changes was read at the tip.

**What the two review rounds add to the files that the groups read:** in `service.py` one attribute, one local name, a comparison, one short method without SQL, and a `try` with a `finally` around the erase and around each retention pass; in T-1 two functions and one helper. The retention methods' own tests are in G1 already (`test_ward_room`, `test_bf1180_retention_counts_the_time_the_ship_ran`). No file joins or leaves C1, so the groups stay as they are. The name `_build_stats` is patched by no other test, and `_last_stats` is set by one, on a stand-in (`tests/test_combo_a_ad572b_engagement.py`).

**The selected gate:** `scripts/select_tests.py` lists `src/probos/routers/security.py` among the paths of security and authentication, so read what that list does before a selected run is planned.

**What it does not cover.** The groups are a choice, not the full set. The broad gate runs them all.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_config_reference.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document is out of date, stop and report which. The settings snapshot of the UI's end-to-end tests is left alone, as in AD-1445.

**Reviewer's checklist (properties to verify).** (a) No path of the finder writes to an open database or to a file; the open itself is R1 of section 9a. (b) The text and the excerpts reach the answer to the request only (a 422 can repeat the submitted text): no log call, no SQL statement, no event. (c) Every live row and every line of every archive file is searched, or counted as not read, but for R2 of section 9a. (d) A record is listed once, with every place, also when the list is cut. (e) `complete` is `true` only when nothing was counted as not read. (f) The route has the erase's three dependencies. (g) Nothing but the route calls the finder. (h) `record_of` and `archive_files` do for the erase what their older forms did, but for an empty id (F5). (i) A kept count did not begin before the end of an erase or of a retention pass that was asked of the service, whether that returned, failed or was cancelled; the ship's own timed pass is outside this (R4 of section 9a). The drop changes no result and no error of the erase or the pass. `_build_stats` is the only place that keeps one, and `_drop_stats` the only place that empties it after a start. (j) No text says that episodes or backups are searched. On quotes every text says the same: another record that repeats the words is found and listed with its own id; the finder never follows a quote and never erases one.

## 8. Pull request paragraph

> **The Captain can find Ward Room posts and threads by a text, to erase them by id.** The erase takes a whole id, and nothing gave him the id of a reply from what it said.
>
> `POST /api/security/forget/ward-room/find` takes a text in the request body. It returns each reply and thread that holds it: the id, the thread, the channel, the author, the time, a short excerpt, and every place that has it, live or in a monthly archive file. What a reply said before an edit is searched too. Another post that repeats the words is listed with its own id; the finder follows no quote. It erases nothing and writes nothing, and the log has counts only.
>
> Every record and every file is read. The list is cut at 50 records, and the whole number is given beside it. A line or a file that cannot be read is named, and the answer then says that the search is not complete.
>
> Three small gaps of the erase are repaired: an archive line with an empty id refuses it, an archived episode that cannot be made again is logged without its stored value, and a failed count of the statistics no longer hides a finished erase. A count that began before an erase or a requested retention pass ended is not kept after it, also when that failed or was cancelled.
>
> Three cases that need a damaged or hand-edited store are recorded in #2333 and not repaired here.
>
> The route has the same guard as the erase. While no crew-scope token is configured and the credential store can be read, some of an agent's tools can reach both routes; the contract lists which.
>
> AD-1446. Refs #2359.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **Slice 2 is in, and this issue ends.**
>
> - **Erase one post or one thread by its id: met** by slice 1 (AD-1445), live and in every archive file, with a marker and no text.
> - **"A rebuild brings forgotten text back": met for a record that is erased.** A rebuild still makes episodes of every Ward Room text that is not erased.
> - **`/forget` is guarded, and freed bytes are overwritten: met** by slice 1.
> - **Find a record by its text: met** by this slice. A text match never deletes.
> - **The three gaps that slice 1 recorded (F5, F6, F7): repaired** in this slice.
> - **Recorded in #2333, under "From AD-1446", and not repaired:** three cases that need a damaged or hand-edited store. A database file that is missing when the finder opens it would be made, empty (R1). A live value that is no text is passed over without a word in `not_read` (R2). An archived id that is not a whole Ward Room id is listed, and the erase refuses it (R3).
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **For the Captain. The finder shows, the erase acts, and when to erase is your decision.** Send `{"text": "<at least 3 characters>"}` to `POST /api/security/forget/ward-room/find`. Read `id` and `kind`, then send `{"post_id": "<id>"}` or `{"thread_id": "<id>"}` to `POST /api/security/forget/ward-room`. An erase cannot be undone.
>
> **Read three fields first.** `found` is the number of all records; when it is more than `listed`, the list is cut at 50. `complete` is `false` when something could not be read, and `not_read` names it: then an empty list does not say that the archive is clean. `places` names every copy that one erase reaches.
>
> **Limits of the finder.** It looks for one phrase, without letter case. An accented letter written as two characters does not match the same letter written as one. How long it takes on the live archive is not measured.
>
> **Quotes.** Another record that repeats the words is found and listed with its own id. The finder never follows a quote and never erases one: each is a decision of its own.
>
> **Not searched and not erased:** episodes (the erase's answer lists those that name the record, and `/forget` takes each), the journal, the chat transcripts, the logs, backups and the copies that a full reset keeps, and the disk's freed space. The list of the stores outside `/forget` is #2327's.
>
> **Who can reach the two routes.** While no crew-scope token is configured and the credential store can be read, an agent's shell command, and its `run_python` where that is enabled, can reach them; an enabled browser may; `http_fetch` cannot. With no token and a keyring that cannot be read, everyone gets 403. With a token, a caller needs it. The routes under `/api/wardroom` have no guard, with a token too, and give every live text. No code of the ship calls the two routes by itself. **The decision that is yours:** set the token, and a caller of these two routes needs it. What the open routes should do is R5 to R7 in #2333.

The orchestrator appends section 9a to #2333 first, then ends #2359.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why R1 to R3 are recorded and not repaired here.** None is a regression, and each needs a damaged or hand-edited store. R1: a read-only open is not in the `ConnectionFactory` protocol, so the repair is a decision about that protocol and its other factories. R2: the repair is short, but it also names live places in `not_read`, and the fourth note of the answer speaks of the erase and the archive when it explains that list. R3: the rule of an id's form stands in a router, and moving it down touches the erase's request. No repair is cheaper now than its record, once its test and another review of the delta are counted. R4 to R7 are older than this change.

```markdown
## From AD-1446 (#2359, the Captain finds Ward Room posts and threads by a text)

- [ ] **R1, P2, injected-only, in the new finder, by reading only: the search refuses writes only after it has opened the database, so a missing file would be made.** `find_in_ward_room` calls `factory.connect(db_path)` and then runs `PRAGMA query_only=ON` (`ward_room/find.py`, search `query_only=ON`). The default factory opens in SQLite's ordinary mode, which makes a missing file; its `read_only=True` does not, and is not part of the protocol (`storage/sqlite_factory.py`, search `read_only: bool = False`). Reach: the route answers 503 unless the Ward Room has the file open, so the file has to go away under a running ship. The search then fails at its first `SELECT` and leaves an empty file. Smallest repair: a read-only open of an existing file in the `ConnectionFactory` protocol, used by the finder, with `query_only` kept. Say with it what the adapter's own text says: a read-only open of a WAL database can make its `-wal` and `-shm` files, so "no file is written" holds for contents and not for those two. Case: call the finder with a path that does not exist, and assert that it raises and that the path still does not exist.
- [ ] **R2, P2, injected-only, in the new finder, by reading only: a live value that is no text is passed over, and the answer still says `complete: true`.** `_Search.look` returns False for such a value (`ward_room/find.py`, search `if type(value) is not str:`). The archive's caller counts that as not read; the live caller drops the result (search `search.look(SOURCE_LIVE`). The columns are `TEXT NOT NULL` in tables that are not STRICT (`ward_room/models.py`, search `body TEXT NOT NULL`), so SQLite can keep a BLOB there. Reach: a write by hand into the live database; that every writer of the ship passes a text was not enumerated. Smallest repair: count a False live result with `not_read`, naming the kind and the id, and let the note about `not_read` speak of live records too (search `When complete is false`). Case: store `CAST(? AS BLOB)` as a reply's body, search for its words, and assert `complete` false and the reply named.
- [ ] **R3, P2, injected-only, in the new finder, by reading only: the finder can list an id that the erase refuses.** The shape of an archive line asks for ids that are texts and not empty (`ward_room/erase.py`, search `def _is_id`), and the erase's request takes only a whole lower-case UUID (`routers/security.py`, search `_FULL_ID`). Reach: an archive line whose id was edited by hand; the ship makes its ids with `uuid.uuid4()`. The search is then complete and shows an id that the erase answers with 422. Smallest repair: one function for the form of an id beside `record_of`, used by the request and by the finder, which counts such a record as not read. Do not put it into `record_of`: one odd id would then refuse every erase. Case: an archive line with a reply id `p` that holds the text; assert that it is not listed and that its line is named in `not_read`.
- [ ] **R4, P3, ordinary reach, on the base and not caused by AD-1446, by reading only: the Ward Room's kept statistics have no age limit.** `get_stats` returns the kept count as long as there is one (`ward_room/service.py`, search `if self._last_stats:`). A new thread or post, or a vote given or withdrawn, does not drop it, and the ship's own timed pass calls the thread manager's `run_prune`, not the service's (`ward_room/threads.py`, search `self._log_prune(await self.run_prune())`), so it does not either. `GET /api/ward-room/stats` can therefore show old numbers until the next erase, requested pass or start. Smallest repair: count at each request, as the route already does for `pruneable_threads` (`routers/wardroom_admin.py`, search `count_pruneable`); then `get_stats` needs no kept count and no `_stats_version`, and what is left to decide is the status field `ward_room_stats` (`runtime.py`), which reads the kept count alone. Or keep the count for a set time. Case: read the statistics, add a thread, read them again, and assert the new number.
- [ ] **R5, P2, ordinary reach, on the base, by reading only, for the Captain: the routes under `/api/wardroom` have no guard, also when a crew-scope token is set.** `routers/wardroom.py` (search `router = APIRouter(`) sets no dependency, and `require_crew_scope` does not occur in that file. Any process that can reach the API port reads every live thread and DM there, while the erase and the finder ask for the token. Decision: whether these routes ask for the token too; the HXI uses them and would have to send it. Case: with a token set, ask for a channel's threads without it and assert 401.
- [ ] **R6, P3, ordinary reach, on the base, by reading only, for the Captain: `GET /api/wardroom/dms/archive?q=` puts the searched text into a URL.** `routers/wardroom.py`, search `async def search_dm_archive`. A server's access log can keep it; whether the ship's does was not checked. Decision: whether this search takes its text in a request body, as the finder does. Case: search for a sentence with the access log on, and assert that the sentence is not in the log.
- [ ] **R7, P2, ordinary reach, by reading only, for the Captain: while no crew-scope token is configured and the credential store can be read, some of an agent's tools can reach the erase and the finder.** An empty token lets every caller pass (`routers/auth.py`, search `auth disabled`); a keyring that cannot be read refuses every caller. A shell command can reach the port (`agents/shell_command.py`, search `_run_command`), `run_python` can where it is enabled (`execution/isolation.py`, search `_BLACKHOLE_PROXY`), and an enabled browser may (`tools/browser/tool.py`, search `_check_domain`); `http_fetch` refuses a loopback address. An erase cannot be undone. Decision: set the token, or have the erase refuse while there is none. Case for the second: with no token, ask for an erase and assert that it is refused and that the record is still there.
```

## 10. Acceptance criteria

- [ ] **The issue's lines 1 to 7** are met by AD-1445; this change alters only what section 2.10 says (R3, and T-1's last five functions).
- [ ] **A count of the statistics that an erase or a requested pass outran is not kept** (DR1; T-1: `test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it`), also when the pass failed or was cancelled after a batch was committed (F1 of review round 2; T-1: `test_a_pass_that_deleted_and_then_broke_off_leaves_no_count`), and a failed count does not hide an erase (T-1: `test_a_failed_count_does_not_hide_a_finished_erase`).
- [ ] **What is said of quotes is the same in sections 7 (j), 8, 9 and 15** (DR5; by reading): another record that repeats the words is found and listed with its own id; the finder never follows a quote and never erases one.
- [ ] #2333 holds the section "From AD-1446" with R1 to R7 (section 9a) before #2359 ends.
- [ ] **The issue's slice 2, a preview that returns ids** (T-1: `test_a_reply_is_found_by_its_text_and_is_gone_once_its_id_is_erased`, `test_a_thread_is_found_by_its_title_and_its_opening_text_live_and_pruned`, `test_a_text_is_one_phrase_and_no_pattern`).
- [ ] **A text match never deletes,** and the finder writes nothing (T-1: `test_a_search_changes_nothing`).
- [ ] **Every archive file is read, and what is cut or not read is said** (T-1: `test_the_oldest_of_thirteen_archive_files_is_read`, `test_the_list_is_cut_and_the_number_is_not`, `test_an_excerpt_is_short_and_shows_where_it_is_cut`, `test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched`, `test_an_archive_that_cannot_be_read_does_not_look_clean`, `test_the_list_of_unread_places_is_cut_and_their_number_is_not`, `test_a_line_that_was_edited_by_hand_does_not_break_the_answer`).
- [ ] **No text in the log** (T-1: `test_no_text_reaches_the_log`).
- [ ] **What the route takes, and its guard** (T-1: `test_the_shortest_and_the_longest_text_are_taken`, `test_another_body_is_refused`, `test_a_second_text_under_the_same_name_is_refused`, `test_a_configured_token_guards_the_finder`, `test_a_ward_room_that_is_not_open_says_so`).
- [ ] **No crew tool has the finder** (T-1: `test_nothing_but_the_route_calls_the_finder`).
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows seven paths: this contract, five under `src/`, one under `tests/`. `config/system.yaml` is not among them.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2359 ends with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 17 SEARCH/REPLACE blocks: 15 in `src/` (S-2 three, S-3 seven, S-4 four, S-5 one), 0 in `docs/`, 0 in `tests/` and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-1, T-1). Paths: seven in C1, four in C2, eleven in all. Generated files in C1: none. Date placeholders 2 in the tracker blocks. T-1 23 functions, 44 cases (44 red, 0 green on the base); mutants 43 (M1 to M43; every anchor is one line; M31, M32 and M36 share one, M37 and M41 share one, M38 and M42 share one), control 1, slow 0. Focused groups 6 (G1 to G6), with 15, 14, 6, 10, 13 and 1 files.

**Batching:** it can share a gate with an item that does not touch its files; it needs AD-1445 in the base.

## 11. What this does not change

What the erase and `/forget` erase; the prune, its retention and its archive format; what the statistics count, and how long a kept count stands when no erase and no pass is asked for; what a retention pass returns and raises; the crew's lookup and its limits; `GET /api/wardroom/dms/archive`; the guard and the token; `probos rebuild-episodic`; episodes and the knowledge store; events; the screens; tools; trust; `config/system.yaml`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `02a7932b00d5b334740c75a91440ac48501924fb`, tree `dfb1e9ad3ddddde7820dfeac95d1dc865672101c`)

The changed files, AD-1445's test file and the two censuses were read with `git show` at the tip. A search over all of `src/probos` or `tests`, and the tools of section 2.9, were read in the older worktree; `git diff --stat` from there to the tip shows no change under `agents/`, `execution/`, `integrations/`, `cognitive/swe_harness/`, in `api.py` or in `config_models/operations.py`, and two files under `security/` and `tools/` that section 2.9 does not name (`secret_masking.py`, `oracle_query_tool.py`).

| Claim | Evidence (file: search string) |
|---|---|
| The erase's readers and their rule | `ward_room/erase.py`: `def _record_of`, `def _records`, `paths = sorted(path for path in root.iterdir()` |
| `_record_of` is named four times there, and in no test | `erase.py:6`, `:130`, `:151`, `:183`; search in `tests/test_ad1445_ward_room_erase.py` for `_record_of`: none |
| The erase reaches every copy of an id | `ward_room/erase.py`: `for path in copies.files:`; `ward_room/models.py`: `mod_actions_erase_takes_the_text` |
| Columns and tables of the live store | `ward_room/models.py`: `CREATE TABLE IF NOT EXISTS threads`, `posts`, `post_earlier_bodies`, each text `NOT NULL` |
| The fields of an archive line | `ward_room/threads.py`: `_THREAD_COLUMNS`, `_POST_COLUMNS`, `setdefault("earlier_bodies", [])` |
| The prune archives before it deletes | `ward_room/threads.py`, `_prune_batch`: `self._write_archive_sync, archive_path, records` stands before `DELETE FROM threads` |
| The service knows the archive directory and the factory | `ward_room/service.py`: `self._archive_dir = archive_dir`, `await empty_log(self._connection_factory, self.db_path)`; `startup/communication.py`: `await ward_room.start_prune_loop(config.ward_room, archive_dir)` |
| A factory's `connect` takes a path | `storage/sqlite_factory.py`: `async def connect(self, db_path: str`; its `read_only` is not in the protocol, so it is not used |
| A kept count is read before a new one is made | `ward_room/service.py`, `get_stats`: `if self._last_stats:` |
| The file's size is asked after the last `SELECT` of a count, on another thread | `ward_room/service.py`, `_build_stats`: `None, lambda: os.path.getsize(self.db_path)` |
| The prune's lock is free while the service counts | `ward_room/threads.py`, `run_prune`: `async with self._prune_lock:` ends before the service's `run_prune` goes on |
| A pass commits batch by batch, and a cancel comes out only when the batch at work has ended | `ward_room/threads.py`, `_prune_selection`: `await await_result_task(asyncio.create_task(self._prune_batch(`; `_prune_batch`: `await self._db.commit()` in a `finally`; `execution/workspace_results.py`, `await_result_task`: `while not task.done():` before `raise` |
| A `held` or `unavailable` pass has deleted nothing | `ward_room/threads.py`, `run_prune`: both returns stand before `await self._prune_selection(selection, self._archive_file())` |
| What removes a thread, a reply or a vote in the Ward Room's modules | search for `DELETE FROM` in `ward_room/` `threads.py`, `messages.py`, `channels.py`, `service.py` and `models.py` at the second candidate: `threads.py` `:1167` (the prune), `models.py` `:182-186` and `:229-237` (the triggers of a deleted thread and of the erase), `messages.py` `:605` (a withdrawn vote) |
| Between the end of a pass and the drop nothing else runs | the lock's release and the return have no `await` that waits; the `finally` is the caller's next step |
| Who reads the kept count, and what it lacks | `runtime.py` `:2520`, `:2641`; `cognitive/captain_engagement.py` `:75`: `threads.get("active_threads", 0)`, a key that `_build_stats` does not set |
| Who asks for the statistics | `routers/wardroom_admin.py` `:23`, `cognitive/collective_tests.py` `:114` (searched in the older worktree, both read at the second candidate) |
| An erase can end in part, with the live row gone | `ward_room/erase.py`: `raise EraseIncomplete(ARCHIVE_LEFT) from exc` stands after `await db.commit()` |
| An unreadable keyring refuses every caller | `routers/auth.py`: `if crew_scope_locked(runtime):` stands before `return  # auth disabled` |
| F6: the traceback, and the conversion | `cognitive/episodic.py:3278`: `record.episode_id, exc_info=True,`; `:4765`: `float(metadata.get("timestamp", 0.0))` |
| No test asserts that log text | search in `tests/` for `could not be rehydrated`: none |
| Half a surrogate pair in a request is refused already | `routers/security.py`: `_UNPAIRED_SURROGATE_IN_BODY` |
| The crew's lookup takes the start of an id only | `ward_room/lookup.py`: `_REF_RE = re.compile(r"[0-9a-f]{8}[0-9a-f-]{0,28}")`; `LOOKUP_INVALID_REF` |
| The routes under `/api/wardroom` have no guard | `routers/wardroom.py`: search for `require_crew_scope`: none, and its `router = APIRouter(` has no `dependencies` |
| Without a token the guard passes | `routers/auth.py`: `return  # auth disabled` |
| The tools of section 2.9 | its evidence column |
| The censuses do not count a read | `tests/test_ad1346_admission_file_write_census.py`: `open(path, "rb")` in its synthetic module, which WF2 lists as no point; `tests/test_ad1346_admission_store_census.py`: `SELECT x FROM e`, the same |
| Each SEARCH stands once at the tip | `git show` of each file, with `grep -n` for its telling line |
| What overlaps with AD-1445 | S-2, S-3, S-4 change lines that AD-1445 wrote; T-1 imports its test helpers and changes none |

## 14. Absence Verified (2026-12-31)

| Claim | Run | Found | Holds |
|---|---|---|---|
| The names are free | search in `src`, `tests` and `ui` for `find_records_by_text`, `find_in_ward_room`, `FindReport`, `FoundRecord`, `find_pattern`, `ward-room/find` | none; AD-1445's diff adds none | yes |
| No route finds a reply, an earlier text or an archived record by its text | the routes of `routers/wardroom.py` and `routers/security.py` at the tip, `grep` for `@router` | `GET /api/wardroom/dms/archive?q=`: titles and opening posts of DM threads, live rows only | yes, with that one named |
| No crew tool finds a Ward Room record by its text | search in `src/probos` for `ward_room_lookup`; `ward_room/lookup.py` at the tip for `outcome` paths | the lookup by id and the look into a room by its name | yes, for the Ward Room's own tools; recall over episodes is another store |
| The number is free | `git log --all --oneline --grep=AD-1446` | no hit | yes |
| No app code logs a request's body or a refused one | search in `src/probos` for `exception_handler`, `RequestValidationError`, `@app.middleware` | two handlers in `api.py` for other errors, and two routers that catch their own | yes |
| No other code writes the service's kept count | `_last_stats` in every `.py` file of the drafting worktree, then `grep` on `ward_room/service.py`, `ward_room/threads.py`, `runtime.py` and `cognitive/captain_engagement.py` at the first candidate | written in `service.py` `:82` (the start), `:271` (`_build_stats`), `:475` (`prune_old_threads`), `:495` (`run_prune`), `:506` (`erase_record`); on the base `:81`, `:270`, `:474`, `:494`, `:507`. After the blocks three places write it: `__init__`, `_build_stats` and `_drop_stats`. Read in `service.py` `:241-242`, `runtime.py` `:2520` and `:2641`, `captain_engagement.py` `:72`. `threads.py` `:238` is an attribute of another class with the same name, set once and never read | yes |

**Not verified:** I ran nothing, so every result above is a reading. I read no live data: how large the archive is, how long a search takes, and whether an old line lacks a field that the finder needs, is not known; such a line would be named as not read. That SQLite refuses a write under `query_only` is its documented behaviour; the test asks for the setting, not for a refused write. Whether the live ship has a token was not looked at.

**Existing names that hold one of the letter groups this contract avoids:** `close` of a database connection (S-1, T-1), and pytest's type `LogCaptureFixture` (T-1).

## 15. Prior Art and Blind Spots

Two outside searches (read from the search results only). **SQLite's `query_only`** makes a connection refuse changes, and the connection itself can turn it off again ([a note on that](https://datasette-graphql-demo.datasette.io/github/issue_comments/997124280)). **Adopted** as a second line: the finder has no write statement either. **Microsoft Purview's search and purge** asks for a preview that shows the scope before a purge that cannot be undone ([search and purge](https://learn.microsoft.com/purview/ediscovery-data-spillage-search-and-purge), [preview](https://learn.microsoft.com/purview/ediscovery-preview-search-results)); its preview is a sample. **Adopted:** a preview and the act as two steps. **Not taken:** a sample; the list here is cut with the whole number beside it. From inside: AD-1445 (the readers), AD-1440 (a log of counts and no text), AD-1340 (a read without a token, considered in section 2.9). `docs/research/reference-projects.md` was not examined; considered, deferred.

- **A quote is found as a record of its own.** Another record that repeats the words is found and listed with its own id. The finder never follows a quote and never erases one; the Captain decides about each.
- **A search is not a lock.** A reply that is written after the live read is not in the answer. The same request finds it.
- **`GET /api/wardroom/dms/archive?q=` puts a searched text into a URL,** where a server's access log can keep it. The HXI uses it. It is older than this change; recorded as R6 of section 9a.
- **The routes under `/api/wardroom` have no guard,** also with a token set. Older than this change; recorded as R5 of section 9a, and said to the Captain in section 9.
