# AD-1443: a Ward Room reply names its source, and an edit keeps the earlier text

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31, after code-review round 1: a crew reply outlives a source that goes away before the write (S-7, a new test), the red-before reasons are given per case, equal time is stated as not promised, and what a record source shows is said exactly.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31, after code-review round 2, in words only: the lookup reads a post or a thread in sections (2.5, 9, 13), and the timing limit no longer says how little the time could tell or that other reads tell it already (2.4, 2.8, 15). No block, test, mutant or count changed.
**Status:** drafted by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2320 (part of the epic #2310). **This change does not end it:** a source that is an event is left open (2.7, section 9).
**Dependencies:** AD-1442 (#2336), whose merge must be in the base. **Base:** commit `0371e38c3b420b9159c355b501cd9d1cb71eeb43`, tree `c52fd240dccef49aadf0f0dc4cbe7b306d6ca812` (2026-12-31), which is AD-1442's change on `d18492278a50d09eea7c22e1fa998422c5fd9860`. **The builder verifies first that the base it builds on has that tree id.** A later base is allowed if every path of C1 is the same there and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1443, from `scripts/ad_ceiling.py` at 16:27Z (ceiling AD-1442). An enhancement, so an AD.
**Kind:** one slice. One new source module, eleven changed source files, one hand-edited document, three generated documents, one new test file, five changed test files, one setting (off). **Size:** 53 edit blocks in `src/`, 4 in `docs/`, 5 in existing tests, 2 tracker blocks, 2 new files (one with 24 test functions, 41 cases).

Design: holds: the lookup that already decides what a reader may see decides about a source too, at the write and at each read, and the database itself keeps the earlier text, so no writer can skip it.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

A crew member writes "relay 4 is at 93 percent" in the Ward Room. The next reader cannot tell whether that was read in a post, found in a record or made up, and a third reader who repeats it makes it look like two sources. The posts table has no place for "where I have this from". It also has none for what a post said before it was edited: `edit_post` overwrites the text.

## 2. Decisions

### 2.1 Is the premise true

| Statement of the issue | True? | Evidence |
|---|---|---|
| A post holds no reference to its source | yes | the `posts` table has twelve columns, none of them a source (section 14) |
| An edit loses the earlier text | yes, in `edit_post`; **nothing in production calls it today** | defined once, wrapped once, no caller (section 14). The history protects a future path |
| A post, a record and an event can each be named | posts and records: yes. Events: not yet | 2.7 |

### 2.2 What is stored

1. `posts.origin_ref`, nullable text, the last column. None means that no source was given.
2. A table `post_earlier_bodies`: the post's id, the text, when that text was written and when it was replaced. Rows are only added while the post exists.

**The database keeps the earlier text, not the caller.** A trigger on an update of `posts.body` adds the row. Every writer of this store shares one connection and its commits (BF-1180's reason for its own trigger), so two statements in Python could be committed apart; a statement and its trigger cannot. It also covers a writer that is not written yet. The same text again adds no row.

**A second trigger takes the earlier texts when a reply is deleted.** I do not edit BF-1180's trigger, which my consult had suggested: it is made with `IF NOT EXISTS`, so a vessel that already has it would keep the old one. The prune deletes a thread, BF-1180's trigger deletes its posts, and that delete fires the new trigger.

**The migration** asks `PRAGMA table_info(posts)` and adds the column only if it is missing. The older ones in that function catch every `OperationalError`, which would hide a disk error as well.

**Store registry:** the table belongs to the store `ward-room.threads`, which is declared already, in the same file with the same retention. So no declaration changes, and the generated baseline gains one line (as for BF-1180's `prune_state`).

### 2.3 What a source looks like

| Form | Meaning | Stored as |
|---|---|---|
| `post:<id>` | a reply, or a thread by its opening post; at least 8 characters of the id | `post:<whole id>` |
| `record:<path>` or `record:<path>@<revision>` | an entry of Ship's Records (the form of AD-1145) | `record:<path>@<revision>`, with the current revision if none was given |

At most 300 characters. Anything else is no source: another scheme, an `event:` reference and a malformed one included.

### 2.4 Who may name a source, and who may see it

**One rule, asked twice.** The lookup answers "what does this reader see under this reference?" at the write for the author and at each read for the reader. `readable_origin` and the shown source are the same function, `_origin_of`.

- **Posts:** the rule of `WardRoomRecordLookup._visible` (AD-1437), through `_find`: an open channel to everyone aboard, a direct message to its members and authors.
- **Records:** `RecordsStore.current_revision` and `read_entry`, for the reader that BF-679's identity helper gives. A Ward Room author id is a claim, so a reader who comes out as `captain` is read as nobody and sees ship and fleet records only.
- **No new visibility level.** The issue speaks of a level. The guards above already protect these reads, and AD-679's router, which would bring a number per post, has no caller (section 14).

**At the write,** a source that the author cannot read is refused, in one text for hidden, missing and malformed. The API answers 400. A crew reply is posted without the source and a log line says so: the reply is worth more than the tag. The same holds when the source goes away between the extractor's check and the one in `create_post`: the extractor knows that refusal by its text and posts once more without the source. After any other failure it does not try again. The agent is not told (limit).

**At the read,** a source that this reader cannot see and one that is gone give the same line, and the reference itself is not shown.

**Equal in answer, status and log, not in time (limit).** A hidden source costs a few more reads than a missing one: a live post is loaded before `_visible` refuses it, and a private record is opened and parsed before it is withheld. Nothing evens this out, and no text may claim it. What is new: from the time, the reader of a reply could tell a hidden source from one that is gone, whether or not `read_record` is offered to that reader. The answer itself does not say which it is, or what the source was. No bound on what the time could tell is claimed. The limit is accepted because the answer, the status and the log are equal, and equal time would change the reads of every lookup and of `RecordsStore` (2.8).

### 2.5 What the reader sees

`ward_room_lookup` of one reply shows, above the line that says who wrote it:

| State | Line |
|---|---|
| no source | `Source: none given.` |
| hidden from this reader, or gone | `Source: one was given, but no post or record you can see matches it.` |
| readable | `Source: post <id> by Forge at <time>, #Engineering. Look up that id to read it whole.` and `Source text: <up to 400 characters>` |

These lines stand above the text of the post, so a post cannot imitate them. A record that has moved on is shown with its current text, and the line gives both revisions; older revisions are in the git history, which is not read here.

**Reading more than those 400 characters.** For a post or a thread, a lookup of its id does it, in sections: up to 4,000 characters of the post, or of the thread's opening post, under a line that says which characters they are and how many there are. A longer text needs further lookups of the same id at an offset (`ward_room_lookup_offset`); while more follows, that line gives the next one. The source's line says "Look up that id to read it whole", as the lookup says today of the replies it lists; it does not say how many lookups that takes. For a record a lookup does not do it: the lookup takes no path, and the line offers none. A crew member reads the record whole, as it is now, with `read_record` and the path. That tool is offered in runs with tools only, to the ranks and departments it is granted to, and only where `agentic_tools.oracle_query_enabled` is on (it is in `config/system.yaml`; the code's default is off).

If the reply was edited, its newest three earlier texts follow its own text, each cut to 400 characters, with the number that is kept. They are shown with the first section only.

**This text changes for every reply that is looked up, whatever the setting says.** Only the crew's instruction is behind the setting (2.6).

A deleted reply shows neither. A thread's list of replies shows no sources (limit). `get_post`, `get_thread` and the other reads do not return the reference, because they do not ask who is reading.

### 2.6 The producer, and the setting

A crew member puts `[SOURCE post:<id>]` or `[SOURCE record:<path>]` inside its `[REPLY]` block. The tag is taken off before anything reads the reply, so neither the similarity check nor the content firewall sees it. `CreatePostRequest.origin_ref` is the same for the API.

`ward_room.reply_source_enabled`, off by default, adds one paragraph to the COMPOSE prompt of a proactive think that has decided to reply. Off, the prompt is byte-identical (T-1: `test_the_prompt_names_sources_only_where_a_tag_is_read`). Taking a tag off needs no setting: no prompt teaches one while it is off.

**Only the proactive mode is taught.** In the mode that answers a Ward Room message the text itself is posted, with no `[REPLY]` block to hold a tag. The single-call path is not taught either.

### 2.7 What this slice leaves out, and why it is one slice

Posts and records fit one gate: one table, one module, one reader. **Events do not.** `event_log_refusal` needs the reader's department, rank and tool permission; the governed query has no filter by id (its allowed keys are listed in `event_log_query_tool.py`); and the one read by id, `get_event_chain`, has no access rule. An `event:` source needs a governed read by id with its masking, bounds and audit entry first. So #2320 stays open for it. An `event:` reference is refused by the API, and a `[SOURCE event:...]` tag stays in the text of the reply.

### 2.8 Rejected, each heavier than the issue needs

- **Two writes in `edit_post`:** can be committed apart, and a second writer would forget it.
- **A table of sources:** one reply has one source; a column holds it.
- **A number per post for who may see it,** or AD-679's router: a second rule beside the one in force.
- **An attribute inside the `[REPLY ...]` tag:** changes the pattern that every crew reply goes through.
- **A plain `Source:` line in the reply:** models write such lines unasked, so ordinary text would be taken for a reference.
- **Events now:** 2.7.
- **Equal work for a hidden and a missing source:** changes the reads of every lookup and of `RecordsStore`. The answer, the status and the log are equal without it; the time is not, and that limit is stated (2.4).
- **A screen:** the HXI lane owns `ui/`.

### 2.9 The Captain's right to erase (AD-754)

`knowledge/erasure.py` forgets episodes, resources and an agent's memory. It does not reach the Ward Room at all: no post can be erased by it today. This slice guarantees what a later erase needs: deleting a reply's row deletes its earlier texts with it. The monthly archive files keep what was pruned, the earlier texts and the reference included, for as long as they keep the post. An erase that reaches the Ward Room and its archive is a limit of today and not made worse here; section 9 says it to the Captain.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-12, D-1, T-1 to T-6 and the three generated documents, subject `AD-1443: a Ward Room reply names its source, and an edit keeps the earlier text (#2320)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2320.`

**Generated documents, after the blocks of C1:** `PY scripts/gen_config_reference.py`, `PY scripts/check_config_facade.py --update-baseline`, `PY scripts/check_store_registry.py --update-baseline`. Expected: one new row in the reference; in the facade baseline one new field, the digests of `WardRoomConfig` and `SystemConfig`, `field_definitions` 1947 to 1948, `canonical_dump_leaves` 1949 to 1950 and `canonical_dump_sha256`; in `docs/development/store-baseline.yaml` one line, `post_earlier_bodies`, in the row of `probos.ward_room.models`. Anything else in those diffs is a stop.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than those of T-2 to T-6, that needs a change to pass; an import cycle.

### S-1: `src/probos/ward_room/models.py` (3 blocks)

S-1.1, the field (base `:58-64`).

SEARCH:
```python
    deleted_by: str = ""
    net_score: int = 0
    author_callsign: str = ""


@dataclass
class WardRoomEndorsement:
```
REPLACE:
```python
    deleted_by: str = ""
    net_score: int = 0
    author_callsign: str = ""
    origin_ref: str | None = None  # AD-1443 (#2320): where its claim comes from; None: no source was given


@dataclass
class WardRoomEndorsement:
```

S-1.2, the column (base `:139-141`).

SEARCH:
```sql
    author_callsign TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (thread_id) REFERENCES threads(id)
);
```
REPLACE:
```sql
    author_callsign TEXT NOT NULL DEFAULT '',
    origin_ref TEXT,
    FOREIGN KEY (thread_id) REFERENCES threads(id)
);
```

S-1.3, the table and the two triggers (base `:184-185`).

SEARCH:
```sql
    DELETE FROM posts WHERE thread_id = OLD.id;
END;
```
REPLACE:
```sql
    DELETE FROM posts WHERE thread_id = OLD.id;
END;

-- AD-1443 (#2320): what a post said before each edit. The trigger writes the row, so whoever changes a body keeps the
-- earlier one in the same statement: all writers share one connection and its commits. The same text adds no row.
CREATE TABLE IF NOT EXISTS post_earlier_bodies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id TEXT NOT NULL,
    body TEXT NOT NULL,
    written_at REAL NOT NULL,
    replaced_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_post_earlier_bodies_post ON post_earlier_bodies(post_id);
CREATE TRIGGER IF NOT EXISTS posts_edit_keeps_the_earlier_body AFTER UPDATE OF body ON posts
WHEN OLD.body IS NOT NEW.body
BEGIN
    INSERT INTO post_earlier_bodies (post_id, body, written_at, replaced_at)
        VALUES (
            OLD.id, OLD.body,
            COALESCE(OLD.edited_at, OLD.created_at),
            COALESCE(NEW.edited_at, OLD.created_at)
        );
END;
-- AD-1443: a trigger of its own, because an existing vessel keeps the trigger above as it was first made.
CREATE TRIGGER IF NOT EXISTS posts_delete_takes_earlier_bodies AFTER DELETE ON posts
BEGIN
    DELETE FROM post_earlier_bodies WHERE post_id = OLD.id;
END;
```

### S-2: new file `src/probos/ward_room/origins.py`

```python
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
```

### S-3: `src/probos/ward_room/lookup.py` (25 blocks)

S-3.1, the module's text.

SEARCH:
```python
its reader, which ``WardRoomService`` adds to the content firewall's context for that reader's posts.
```
REPLACE:
```python
its reader, which ``WardRoomService`` adds to the content firewall's context for that reader's posts.

AD-1443 (#2320): a found reply shows its source above its text, and what it said before its edits below it. The source is
asked for as this reader, by the rules that guard a post or a record (``_origin_of``): one the reader may not see and one
that is gone give the same line. ``readable_origin`` is the same question for an author who names a source.
```

S-3.2, the import.

SEARCH:
```python
from probos.visiting_officers import is_visiting_identity
```
REPLACE:
```python
from probos.visiting_officers import is_visiting_identity
from probos.ward_room.origins import (
    ORIGIN_NONE,
    ORIGIN_POST,
    ORIGIN_SHOWN,
    ORIGIN_UNSEEN,
    OriginView,
    RecordOriginReader,
    parse_origin,
)
```

S-3.3, a bound.

SEARCH:
```python
KIND_ROOM = "room"  # AD-1440: what the visibility check is asked about for a look
```
REPLACE:
```python
KIND_ROOM = "room"  # AD-1440: what the visibility check is asked about for a look
#: AD-1443: earlier texts of an edited reply that one lookup shows, newest first; the number kept is always given.
MAX_EARLIER_SHOWN = 3
```

S-3.4, the statements.

SEARCH:
```python
    "SELECT id, author_id, author_callsign, body, created_at, deleted, delete_reason FROM posts "
)
```
REPLACE:
```python
    "SELECT id, author_id, author_callsign, body, created_at, deleted, delete_reason, origin_ref FROM posts "
)
_EARLIER_SQL = (  # AD-1443: with the number of rows, so both are of one moment
    "SELECT body, written_at, replaced_at, COUNT(*) OVER () FROM post_earlier_bodies "
    "WHERE post_id = ? ORDER BY id DESC LIMIT ?"
)
```

S-3.5, the lines.

SEARCH:
```python
_RENDER_STOP = "[The lookup's text stops here at its size limit; the rest is not shown.]"
```
REPLACE:
```python
_RENDER_STOP = "[The lookup's text stops here at its size limit; the rest is not shown.]"
# AD-1443 (#2320): a reply's source, above its text, and its earlier texts, below it.
_SOURCE_NONE = "Source: none given."
_SOURCE_UNSEEN = "Source: one was given, but no post or record you can see matches it."
_EARLIER_HEAD = (
    "This reply was edited. Earlier texts kept: {count}. Shown, newest first, each up to "
    f"{MAX_BODY_CHARS} characters: {{shown}}."
)
```

S-3.6, an earlier text.

SEARCH:
```python
@dataclass(frozen=True)
class LookupPost:
```
REPLACE:
```python
@dataclass(frozen=True)
class EarlierBody:
    """AD-1443 (#2320): what a post said before one of its edits, and from when to when."""

    body: str
    written_at: float | None
    replaced_at: float | None


@dataclass(frozen=True)
class LookupPost:
```

S-3.7, the post's new fields.

SEARCH:
```python
    delete_reason: str = ""
```
REPLACE:
```python
    delete_reason: str = ""
    origin_ref: str = ""  # AD-1443: as stored; never shown as it is, because this reader may not see what it names
    earlier: tuple[EarlierBody, ...] = ()  # AD-1443: newest first, at most ``MAX_EARLIER_SHOWN``
    earlier_count: int = 0
```

S-3.8, the result's new field.

SEARCH:
```python
    listing: RoomListing | None = None  # AD-1440: what a look into a room found
```
REPLACE:
```python
    listing: RoomListing | None = None  # AD-1440: what a look into a room found
    origin: OriginView | None = None  # AD-1443: what this reader sees of a found reply's source
```

S-3.9, a live reply's earlier texts.

SEARCH:
```python
    posts.reverse()
```
REPLACE:
```python
    posts.reverse()
    if matched_post_id and posts:  # AD-1443: for a reply that is looked up; a thread's list of replies has none
        posts = [await _with_earlier(db, posts[0])]
```

S-3.10, a live reply's source.

SEARCH:
```python
        delete_reason=_text(row[6]),
```
REPLACE:
```python
        delete_reason=_text(row[6]),
        origin_ref=_text(row[7]),
```

S-3.11, the read of the earlier texts.

SEARCH:
```python
async def live_room_threads(db: Any, channel_id: str) -> tuple[tuple[RoomThread, ...], int]:
```
REPLACE:
```python
async def _with_earlier(db: Any, post: LookupPost) -> LookupPost:
    """AD-1443 (#2320): ``post`` with what it said before its edits, newest first, and how many such texts are kept."""
    async with db.execute(_EARLIER_SQL, (post.post_id, MAX_EARLIER_SHOWN)) as cursor:
        rows = [row async for row in cursor]
    if not rows:
        return post
    earlier = tuple(EarlierBody(_text(row[0]), _number(row[1]), _number(row[2])) for row in rows)
    return replace(post, earlier=earlier, earlier_count=int(rows[0][3]))


async def live_room_threads(db: Any, channel_id: str) -> tuple[tuple[RoomThread, ...], int]:
```

S-3.12, the archive's earlier texts.

SEARCH:
```python
def _archived_post(raw: dict) -> LookupPost:
    return LookupPost(
```
REPLACE:
```python
def _archived_post(raw: dict) -> LookupPost:
    kept = raw.get("earlier_bodies")  # AD-1443: oldest first; a post without any has no such key
    earlier = tuple(
        EarlierBody(_text(one.get("body")), _number(one.get("written_at")), _number(one.get("replaced_at")))
        for one in (reversed(kept) if isinstance(kept, list) else ())
        if isinstance(one, dict)
    )
    return LookupPost(
```

S-3.13, the archive's source.

SEARCH:
```python
        delete_reason=_text(raw.get("delete_reason")),
```
REPLACE:
```python
        delete_reason=_text(raw.get("delete_reason")),
        origin_ref=_text(raw.get("origin_ref")),
        earlier=earlier[:MAX_EARLIER_SHOWN],
        earlier_count=len(earlier),
```

S-3.14, the mask over earlier texts.

SEARCH:
```python
                delete_reason=shown(post.delete_reason),
```
REPLACE:
```python
                delete_reason=shown(post.delete_reason),
                earlier=tuple(replace(one, body=shown(one.body)) for one in post.earlier),
```

S-3.15, the mask over the source.

SEARCH:
```python
    return replace(result, ref=ref, matches=listed + result.matches[MAX_LISTED:], listing=listing)
```
REPLACE:
```python
    origin = result.origin
    if origin is not None:  # AD-1443 (#2320): a source's text and place are people's words too
        origin = replace(origin, place=shown(origin.place), text=shown(origin.text))
    return replace(result, ref=ref, matches=listed + result.matches[MAX_LISTED:], listing=listing, origin=origin)
```

S-3.16, the source reaches the lines.

SEARCH:
```python
        text = "\n".join([_FRAME, *_match_lines(result.matches[0], offset)])
```
REPLACE:
```python
        text = "\n".join([_FRAME, *_match_lines(result.matches[0], offset, result.origin)])
```

S-3.17.

SEARCH:
```python
def _match_lines(match: LookupMatch, offset: int | None) -> list[str]:
```
REPLACE:
```python
def _match_lines(match: LookupMatch, offset: int | None, origin: OriginView | None) -> list[str]:
```

S-3.18, above the reply.

SEARCH:
```python
            f"Thread title: {_clip(found.title, MAX_BODY_CHARS)}",
```
REPLACE:
```python
            f"Thread title: {_clip(found.title, MAX_BODY_CHARS)}",
            *_origin_lines(origin),
```

S-3.19, below the reply.

SEARCH:
```python
            lines.extend(_whole_post_lines(post, offset))
```
REPLACE:
```python
            lines.extend(_whole_post_lines(post, offset))
            lines.extend(_earlier_lines(post, offset))
```

S-3.20, the two groups of lines and the looked-up reply.

SEARCH:
```python
def _summary_line(match: LookupMatch) -> str:
```
REPLACE:
```python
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
```

S-3.21, the id of a shown source may be cited.

SEARCH:
```python
    ids = (f"thread {found.thread_id}", found.matched_post_id, *(post.post_id for post in found.posts))
```
REPLACE:
```python
    source = result.origin.cite if result.origin is not None else ""  # AD-1443: the source it was shown, "" for none
    ids = (f"thread {found.thread_id}", found.matched_post_id, *(post.post_id for post in found.posts), source)
```

S-3.22, the reader of records.

SEARCH:
```python
        identity_registry: Any = None,
```
REPLACE:
```python
        identity_registry: Any = None,
        records: RecordOriginReader | None = None,
```

S-3.23, the same.

SEARCH:
```python
        self._identity_registry = identity_registry
```
REPLACE:
```python
        self._identity_registry = identity_registry
        self._records = records  # AD-1443: None: no record can be named or shown as a source
```

S-3.24, the lookup asks for the source.

SEARCH:
```python
            result = await self._find(requester, normalized, archive_dir)
```
REPLACE:
```python
            result = await self._find(requester, normalized, archive_dir)
            result = await self._with_origin(requester, result, archive_dir)
```

S-3.25, the methods, above `_visible`.

SEARCH:
```python
    async def _visible(self, requester: str, candidates: list[LookupCandidate]) -> list[LookupMatch]:
```
REPLACE:
```python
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
        return replace(result, origin=await self._origin_of(requester, reply.origin_ref, archive_dir))

    async def _origin_of(self, reader: str, origin_ref: object, archive_dir: Any) -> OriginView:
        """What ``reader`` sees under ``origin_ref``. Hidden, gone and malformed are one answer."""
        if not origin_ref:
            return OriginView(ORIGIN_NONE)
        asked = parse_origin(origin_ref)
        view: OriginView | None = None
        if asked is not None and asked.kind == ORIGIN_POST:
            view = await self._post_origin(reader, asked.key, archive_dir)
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

    async def _visible(self, requester: str, candidates: list[LookupCandidate]) -> list[LookupMatch]:
```

### S-4: `src/probos/ward_room/service.py` (6 blocks)

S-4.1, the import (base `:25`).

SEARCH:
```python
from probos.ward_room.lookup import LookupGrounding, LookupResult, WardRoomRecordLookup, lookup_grounding
```
REPLACE:
```python
from probos.ward_room.lookup import LookupGrounding, LookupResult, WardRoomRecordLookup, lookup_grounding
from probos.ward_room.origins import ORIGIN_REFUSED, RecordOriginReader
```

S-4.2, the attribute (base `:83`).

SEARCH:
```python
        self._lookup_grounding = LookupGrounding()  # BF-1020 S2: the ids each reader's found lookups returned
```
REPLACE:
```python
        self._lookup_grounding = LookupGrounding()  # BF-1020 S2: the ids each reader's found lookups returned
        self._record_origins: RecordOriginReader | None = None  # AD-1443: see attach_record_origins
```

S-4.3, the migration (base `:126`; the commit after the next `ALTER` covers it).

SEARCH:
```python
            # AD-485: archived flag for DM message archival
```
REPLACE:
```python
            # AD-1443 (#2320): a reply's source, for a table made before it. Asked for first, so a failed ALTER is raised.
            async with self._db.execute("PRAGMA table_info(posts)") as cursor:
                post_columns = {row[1] async for row in cursor}
            if "origin_ref" not in post_columns:
                await self._db.execute("ALTER TABLE posts ADD COLUMN origin_ref TEXT")
            # AD-485: archived flag for DM message archival
```

S-4.4, the lookup and what the service offers (base `:505-507`).

SEARCH:
```python
            db=self._db, channels=self._channels, members=self._messages,
            identity_registry=self._identity_registry,
        )
```
REPLACE:
```python
            db=self._db, channels=self._channels, members=self._messages,
            identity_registry=self._identity_registry,
            records=self._record_origins,
        )

    def attach_record_origins(self, records: RecordOriginReader | None) -> None:
        """AD-1443 (#2320): let a reply name a Ship's Records entry as its source. Without it none can be named or shown."""
        self._record_origins = records

    async def readable_origin(self, author_id: str, origin_ref: str) -> str | None:
        """AD-1443: ``origin_ref`` as a reply by ``author_id`` stores it, or None when that author cannot read it."""
        return await self._record_lookup().readable_origin(author_id, origin_ref, archive_dir=self._archive_dir)

    async def _checked_origin(self, author_id: str, origin_ref: str | None) -> str | None:
        """AD-1443: the source to store. None or "" is none given; one the author cannot read raises ``ValueError``."""
        if not origin_ref:
            return None
        readable = await self.readable_origin(author_id, origin_ref)
        if readable is None:
            logger.info("AD-1443: a reply by %s names a source it cannot read; it is refused", author_id)
            raise ValueError(ORIGIN_REFUSED)
        return readable
```

S-4.5, the parameter (base `:516`). **No docstring:** `tests/test_ad1346_admission_store_writes.py` reads the first statements of this method by position.

SEARCH:
```python
        *, wakes_crew: bool = True,  # BF-1131: MessageStore.create_post says what it does
```
REPLACE:
```python
        *, wakes_crew: bool = True,  # BF-1131: MessageStore.create_post says what it does
        origin_ref: str | None = None,  # AD-1443: post:<id> or record:<path>; ValueError if the author cannot read it
```

S-4.6, the hand-off (base `:522`).

SEARCH:
```python
            grounding=self._lookup_grounding.grounding_text(author_id), wakes_crew=wakes_crew,
```
REPLACE:
```python
            grounding=self._lookup_grounding.grounding_text(author_id), wakes_crew=wakes_crew,
            origin_ref=await self._checked_origin(author_id, origin_ref),
```

### S-5: `src/probos/ward_room/messages.py` (6 blocks)

S-5.1, the parameter (base `:166`).

SEARCH:
```python
        *, grounding: str = "", wakes_crew: bool = True,
```
REPLACE:
```python
        *, grounding: str = "", wakes_crew: bool = True, origin_ref: str | None = None,
```

S-5.2 (base `:173`).

SEARCH:
```python
        The mark is in the event because the event is sent before this returns, so the caller cannot name the post.
```
REPLACE:
```python
        The mark is in the event because the event is sent before this returns, so the caller cannot name the post.
        AD-1443 (#2320): ``origin_ref`` is stored as given; ``WardRoomService`` has asked whether the author may read it.
```

S-5.3, the insert (base `:245-252`).

SEARCH:
```python
            author_callsign=author_callsign,
        )
        await self._db.execute(
            "INSERT INTO posts (id, thread_id, parent_id, author_id, body, created_at, author_callsign) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (post.id, post.thread_id, post.parent_id, post.author_id,
             post.body, post.created_at, post.author_callsign),
        )
```
REPLACE:
```python
            author_callsign=author_callsign, origin_ref=origin_ref,
        )
        await self._db.execute(
            "INSERT INTO posts (id, thread_id, parent_id, author_id, body, created_at, author_callsign, origin_ref) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (post.id, post.thread_id, post.parent_id, post.author_id,
             post.body, post.created_at, post.author_callsign, post.origin_ref),
        )
```

S-5.4 (base `:515`).

SEARCH:
```python
        """Edit own post. Only original author can edit."""
```
REPLACE:
```python
        """Edit own post. Only original author can edit.

        AD-1443 (#2320): the table's own trigger keeps the earlier text, in the same statement as the update.
        """
```

S-5.5 (base `:521`).

SEARCH:
```python
            "deleted, delete_reason, deleted_by, net_score, author_callsign "
            "FROM posts WHERE id = ?", (post_id,)
```
REPLACE:
```python
            "deleted, delete_reason, deleted_by, net_score, author_callsign, origin_ref "
            "FROM posts WHERE id = ?", (post_id,)
```

S-5.6 (base `:541`).

SEARCH:
```python
            net_score=row[10], author_callsign=row[11],
```
REPLACE:
```python
            net_score=row[10], author_callsign=row[11], origin_ref=row[12],
```

### S-6: `src/probos/ward_room/threads.py` (5 blocks)

S-6.1, the archived columns (base `:38-39`).

SEARCH:
```python
    "delete_reason", "deleted_by", "net_score",
)
```
REPLACE:
```python
    "delete_reason", "deleted_by", "net_score", "origin_ref",
)
```

S-6.2, the read of the earlier texts (base `:59`).

SEARCH:
```python
_ENDORSEMENTS_SQL = "SELECT id, " + ", ".join(_ENDORSEMENT_COLUMNS) + " FROM endorsements WHERE target_id IN ({ids})"
```
REPLACE:
```python
_ENDORSEMENTS_SQL = "SELECT id, " + ", ".join(_ENDORSEMENT_COLUMNS) + " FROM endorsements WHERE target_id IN ({ids})"
_EARLIER_BODY_COLUMNS = ("body", "written_at", "replaced_at")
#: AD-1443 (#2320): what the posts said before their edits, oldest first. An edit moves ``_THREAD_STATE`` by its time.
_EARLIER_BODIES_SQL = (
    "SELECT post_id, " + ", ".join(_EARLIER_BODY_COLUMNS)
    + " FROM post_earlier_bodies WHERE post_id IN ({ids}) ORDER BY post_id, id"
)
```

S-6.3 (base `:1125`).

SEARCH:
```python
        thread_of = {thread_id: thread_id for thread_id in records}  # an endorsement's target -> its thread
```
REPLACE:
```python
        thread_of = {thread_id: thread_id for thread_id in records}  # an endorsement's target -> its thread
        post_of: dict[str, dict[str, Any]] = {}  # AD-1443: a post's id -> its archive entry
```

S-6.4 (base `:1129`).

SEARCH:
```python
            thread_of[post["id"]] = row[0]
```
REPLACE:
```python
            thread_of[post["id"]] = row[0]
            post_of[post["id"]] = post
```

S-6.5 (base `:1130`).

SEARCH:
```python
        for row in await self._rows_in(_ENDORSEMENTS_SQL, list(thread_of)):
```
REPLACE:
```python
        for row in await self._rows_in(_EARLIER_BODIES_SQL, list(post_of)):  # AD-1443: a post without any has no key
            earlier = dict(zip(_EARLIER_BODY_COLUMNS, row[1:]))
            post_of[row[0]].setdefault("earlier_bodies", []).append(earlier)
        for row in await self._rows_in(_ENDORSEMENTS_SQL, list(thread_of)):
```

### S-7: `src/probos/proactive.py` (3 blocks)

S-7.1, the import (base `:42`).

SEARCH:
```python
from probos.ward_room.unread import (  # BF-1174 (#2312)
```
REPLACE:
```python
from probos.ward_room.origins import ORIGIN_REFUSED, take_source  # AD-1443 (#2320)
from probos.ward_room.unread import (  # BF-1174 (#2312)
```

S-7.2, the tag comes off first (base `:4411`).

SEARCH:
```python
            reply_body = match.group(2).strip()
```
REPLACE:
```python
            # AD-1443 (#2320): the source tag comes off before anything below reads the reply.
            reply_body, source = take_source(match.group(2).strip())
```

S-7.3, the reply carries it (base `:4511-4516`, the whole call).

SEARCH:
```python
                await rt.ward_room.create_post(
                    thread_id=thread_id,
                    author_id=agent.id,
                    body=reply_body,
                    author_callsign=callsign or agent.agent_type,
                )
```
REPLACE:
```python
                origin = await rt.ward_room.readable_origin(agent.id, source) if source else None
                unsourced = (
                    "AD-1443: a reply by %s to thread %s names a source it cannot read; it is posted without one"
                )
                if source and origin is None:  # AD-1443: the reply is worth more than its tag, so it is posted
                    logger.info(unsourced, agent.id, thread_id[:8])
                try:
                    await rt.ward_room.create_post(
                        thread_id=thread_id,
                        author_id=agent.id,
                        body=reply_body,
                        **({"origin_ref": origin} if origin else {}),
                        author_callsign=callsign or agent.agent_type,
                    )
                except ValueError as refused:
                    # AD-1443: create_post asks again, and the source can be gone by then. Only that refusal is
                    # answered with a post without it; any other failure is the reply's own.
                    if str(refused) != ORIGIN_REFUSED:
                        raise
                    logger.info(unsourced, agent.id, thread_id[:8])
                    await rt.ward_room.create_post(
                        thread_id=thread_id,
                        author_id=agent.id,
                        body=reply_body,
                        author_callsign=callsign or agent.agent_type,
                    )
```

### S-8: `src/probos/api_models.py` (1 block)

SEARCH:
```python
class CreatePostRequest(BaseModel):
    author_id: str
    body: str
    parent_id: str | None = None
    author_callsign: str = ""
```
REPLACE:
```python
class CreatePostRequest(BaseModel):
    author_id: str
    body: str
    parent_id: str | None = None
    author_callsign: str = ""
    origin_ref: str | None = None  # AD-1443 (#2320): post:<id> or record:<path>; 400 if the author cannot read it
```

### S-9: `src/probos/routers/wardroom.py` (1 block)

Base `:358-359`.

SEARCH:
```python
                body=req.body, parent_id=req.parent_id,
                author_callsign=author_callsign,
```
REPLACE:
```python
                body=req.body, parent_id=req.parent_id,
                author_callsign=author_callsign,
                origin_ref=req.origin_ref,
```

### S-10: `src/probos/cognitive/sub_tasks/compose.py` (1 block)

Base `:710`.

SEARCH:
```python
                system_prompt += f"\n\n{agent_work_block}"
```
REPLACE:
```python
                system_prompt += f"\n\n{agent_work_block}"
        # AD-1443 (#2320): how to name a source, only for a proactive think that decided to reply: its [REPLY] block is
        # where the tag is read. Byte-identical while ward_room.reply_source_enabled is off.
        if mode_key == "proactive_observation" and "ward_room_reply" in decided_actions(prior_results):
            from probos.ward_room.origins import REPLY_SOURCE_NOTE, reply_source_enabled

            if reply_source_enabled(self._runtime):
                system_prompt += f"\n\n{REPLY_SOURCE_NOTE}"
```

### S-11: `src/probos/config_models/crew.py` (1 block)

Base `:351`, between AD-1440's and AD-1442's fields.

SEARCH:
```python
    must_know_kinds: tuple[MustKnowKind, ...] = Field(
```
REPLACE:
```python
    reply_source_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1443: when on, a crew member whose proactive think decided to reply in the Ward Room is told how to name "
            "the post or record its claim comes from. It adds one paragraph to that one prompt and no model call. Off: "
            "that prompt is unchanged. The lookup of a reply shows its source, or that none was given, either way."
        ),
    )
    must_know_kinds: tuple[MustKnowKind, ...] = Field(
```

### S-12: `src/probos/startup/communication.py` (1 block)

Base `:914-916`, after the records tool is registered, so the ontology exists.

SEARCH:
```python
    _register_publish_finding_tool(
        tool_registry=tool_registry,
        enabled=config.agentic_tools.publish_finding_enabled,
```
REPLACE:
```python
    if ward_room is not None and records_store is not None and ontology is not None:
        # AD-1443 (#2320): a reply can name a record as its source, read under BF-679's reader identity.
        from probos.cognitive.oracle_service import make_reader_identity_resolver
        from probos.ward_room.origins import RecordOrigins

        ward_room.attach_record_origins(
            RecordOrigins(
                records=records_store,
                reader_of=make_reader_identity_resolver(registry=registry, ontology=ontology),
            ),
        )
    _register_publish_finding_tool(
        tool_registry=tool_registry,
        enabled=config.agentic_tools.publish_finding_enabled,
```

### D-1: `docs/development/config-profiles.yaml` (4 blocks, by hand)

D-1.1 (base `:15-17`).

SEARCH:
```yaml
  measured_at_commit: AD-1440 (issue 2338) adds ward_room.room_listing_enabled, off by default and
    armed nowhere, to the counts of BF-1170 (issue 2314); every other count is unchanged (that entry
    measured 468, 248, 220, 85 and 163)
```
REPLACE:
```yaml
  measured_at_commit: AD-1443 (issue 2320) adds ward_room.reply_source_enabled, off by default and
    armed nowhere, to the counts of AD-1440 (issue 2338); every other count is unchanged (that entry
    measured 469, 249, 220, 85 and 164)
```

D-1.2 (base `:21-22`).

SEARCH:
```yaml
  boolean_fields_reachable: 469
  default_false: 249
```
REPLACE:
```yaml
  boolean_fields_reachable: 470
  default_false: 250
```

D-1.3 (base `:25`).

SEARCH:
```yaml
  default_false_never_armed: 164
```
REPLACE:
```yaml
  default_false_never_armed: 165
```

D-1.4 (base `:574`, after the row of `ward_room.room_listing_enabled`).

SEARCH:
```yaml
- path: music.enabled
```
REPLACE:
```yaml
- path: ward_room.reply_source_enabled
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it adds a paragraph to the prompt of a
    proactive think that decided to reply, and whether the crew then names true sources is a
    measurement on the running ship, which the Captain reads on issue 2320.
    tests/test_ad1443_reply_source_and_edit_history.py shows that the prompt is unchanged while it
    is off and that a named source reaches the next reader.
  external_dependency: null
  requires:
  - ward_room.enabled
  conflicts_with: []
- path: music.enabled
```

### T-1: new file `tests/test_ad1443_reply_source_and_edit_history.py`

```python
"""AD-1443 (#2320): a Ward Room reply names its source, and an edit keeps the earlier text.

A real ``WardRoomService`` over SQLite and a real ``RecordsStore``, both in ``tmp_path``, asked through the QUERY step's
own function. The crew's reply goes through the real reply extractor, with stand-ins for its similarity, cooldown and
command helpers. One test starts a ship. No model runs. Does not prove: how often a crew member names a source, or
whether the source it names supports its claim.
"""

from __future__ import annotations

import importlib
import json
import logging
import re
import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from probos.api_models import CreatePostRequest
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.sub_task import SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks import ComposeHandler
from probos.cognitive.sub_tasks.compose import _build_proactive_compose_prompt, _build_ward_room_compose_prompt
from probos.cognitive.sub_tasks.query import _query_ward_room_lookup
from probos.config import NatsConfig, SystemConfig
from probos.config_models.crew import WardRoomConfig
from probos.config_models.knowledge import RecordsConfig
from probos.knowledge.records_store import RecordsStore
from probos.proactive import ProactiveCognitiveLoop
from probos.routers.wardroom import wardroom_create_post
from probos.runtime import ProbOSRuntime
from probos.types import LLMResponse
from probos.ward_room.lookup import lookup_grounding
from probos.ward_room.service import WardRoomService
from tests.test_ad1337_render_seam import _real_masker
from tests.test_ad1337_secret_masking import _no_builtin_env  # noqa: F401 -- autouse: no real value is known

FORGE = "forge-1"  # Engineering
LAFORGE = "laforge-1"  # Engineering
CHAPEL = "chapel-1"  # Medical
READERS = {FORGE: ("Forge", "engineering"), LAFORGE: ("LaForge", "engineering"), CHAPEL: ("Chapel", "medical")}
CLAIM = "Relay 4 is at 93 percent of its rated load."
SECRET = "The spare coil is hidden behind panel nine."
VALUE = "tok-R5x8Wm2Qz6Lp4Kd9"
RECORD = "reports/relay.md"
PRIVATE_RECORD = "notebooks/Forge/relay.md"
NO_POST = "post:00000000-0000-4000-8000-000000000000"
NONE_GIVEN = "Source: none given."
UNSEEN = "Source: one was given, but no post or record you can see matches it."
_SPEC = SubTaskSpec(sub_task_type=SubTaskType.QUERY, name="lookup", context_keys=("ward_room_lookup",))


def _origins() -> Any:
    """The new module, looked up inside each test, so that a missing one is that test's own failure."""
    return importlib.import_module("probos.ward_room.origins")


@asynccontextmanager
async def _ship(tmp_path: Path) -> AsyncIterator[Any]:
    """A started Ward Room with two engineers and one medical officer aboard."""
    ward_room = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=lambda *_args, **_kwargs: None)
    await ward_room.start()
    try:
        for agent_id, (_, department) in READERS.items():
            channel = await ward_room.get_channel_by_department(department)
            await ward_room.subscribe(agent_id, channel.id)
        yield ward_room
    finally:
        await ward_room.stop()


async def _records(tmp_path: Path, ward_room: Any) -> RecordsStore:
    """Ship's Records with one open record and one private to Forge, attached to the Ward Room."""
    store = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False))
    await store.initialize()
    await store.write_entry("Forge", RECORD, CLAIM, "a test record")
    await store.write_entry("Forge", PRIVATE_RECORD, SECRET, "a private one", classification="private")
    origins = _origins()  # before the attachment, so that a missing module is what fails
    ward_room.attach_record_origins(
        origins.RecordOrigins(records=store, reader_of=lambda agent_id: READERS.get(agent_id, ("", ""))),
    )
    return store


async def _thread(ward_room: Any, department: str = "engineering", body: str = CLAIM) -> Any:
    """A new thread by FORGE in a department's channel."""
    channel = await ward_room.get_channel_by_department(department)
    return await ward_room.create_thread(channel.id, FORGE, "Plasma relay", body, author_callsign="Forge")


async def _private_thread(ward_room: Any) -> Any:
    """A direct message of FORGE to LAFORGE."""
    channel = await ward_room.get_or_create_dm_channel(FORGE, LAFORGE, "Forge", "LaForge")
    return await ward_room.create_thread(channel.id, FORGE, "Between us", SECRET, author_callsign="Forge")


async def _reply(ward_room: Any, thread_id: str, body: str, author: str = FORGE, **more: Any) -> Any:
    return await ward_room.create_post(thread_id, author, body, author_callsign=READERS[author][0], **more)


async def _look(ward_room: Any, reader: str, ref: str, *, masker: Any = None, offset: object = None) -> str:
    """What the chain's lookup step shows ``reader`` of a record that it finds."""
    answer = await _query_ward_room_lookup(
        SimpleNamespace(ward_room=ward_room, secret_masker=masker), _SPEC,
        {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": offset, "_agent_id": reader},
    )
    assert answer["ward_room_lookup_outcome"] == "found", answer["ward_room_lookup"]
    return answer["ward_room_lookup"]


async def _rows(ward_room: Any, sql: str, *params: Any) -> list[tuple[Any, ...]]:
    async with ward_room._db.execute(sql, params) as cursor:
        return [tuple(row) async for row in cursor]


async def _run(ward_room: Any, sql: str, *params: Any) -> None:
    await ward_room._db.execute(sql, params)
    await ward_room._db.commit()


async def _crew_says(ward_room: Any, author: str, text: str) -> None:
    """``author``'s proactive output ``text``, through the real reply extractor."""
    runtime = MagicMock()
    runtime.ward_room = ward_room
    runtime.boot_camp = None
    runtime.config.ward_room = SimpleNamespace(max_thread_posts=50)
    runtime.callsign_registry.get_callsign.return_value = READERS[author][0]
    loop: Any = ProactiveCognitiveLoop.__new__(ProactiveCognitiveLoop)
    loop._runtime = runtime
    loop._reply_cooldowns = {}
    loop._is_similar_to_recent_posts = AsyncMock(return_value=False)
    loop._get_comm_gate_overrides = MagicMock(return_value=None)
    loop._extract_commands_from_reply = AsyncMock(side_effect=lambda _agent, body, _callsign: (body, []))
    loop._maybe_suggest_escalation = MagicMock()
    agent = SimpleNamespace(id=author, agent_type="builder", callsign=READERS[author][0])
    await loop._extract_and_execute_replies(agent, text)


# -- A reply names its source -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["reply", "opening-post"])
async def test_a_reply_names_a_post_and_the_next_reader_gets_the_original(tmp_path: Path, kind: str) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room, body=CLAIM if kind == "opening-post" else "Status?")
        source = thread if kind == "opening-post" else await _reply(ward_room, thread.id, CLAIM)
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        citing = await _reply(ward_room, medical.id, "It runs hot.", LAFORGE, origin_ref=f"post:{source.id[:8]}")
        assert citing.origin_ref == f"post:{source.id}", "the whole id is stored"
        lines = (await _look(ward_room, CHAPEL, citing.id)).split("\n")
        what = "thread" if kind == "opening-post" else "post"
        [place] = [line for line in lines if line.startswith("Source: ")]
        assert place.startswith(f"Source: {what} {source.id} by Forge at ")
        assert place.endswith(", #Engineering. Look up that id to read it whole.")
        assert f"Source text: {CLAIM}" in lines
        assert lines[-1] == "It runs hot.", "the reply's own text stays last"
        assert CLAIM in await _look(ward_room, CHAPEL, source.id), "the original is one lookup away"


async def test_a_reply_names_a_record_and_its_revision(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        store = await _records(tmp_path, ward_room)
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "As recorded.", origin_ref=f"record:{RECORD}")
        assert citing.origin_ref == f"record:{RECORD}@1"
        lines = (await _look(ward_room, CHAPEL, citing.id)).split("\n")
        assert f"Source: record {RECORD}, revision 1" in lines
        assert f"Source text: {CLAIM}" in lines
        await store.write_entry("Forge", RECORD, "Relay 4 was replaced.", "a later text")
        lines = (await _look(ward_room, CHAPEL, citing.id)).split("\n")
        assert (
            f"Source: record {RECORD}, revision 1 (it is now at revision 2, and the text below is the current one)"
        ) in lines
        assert "Source text: Relay 4 was replaced." in lines


async def test_a_crew_reply_names_its_source_and_another_reader_sees_it(tmp_path: Path) -> None:
    """The whole path: the crew member's text, the stored reply, the next reader's lookup."""
    async with _ship(tmp_path) as ward_room:
        source = await _reply(ward_room, (await _thread(ward_room, body="Status?")).id, CLAIM)
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        await _crew_says(
            ward_room, LAFORGE,
            f"[REPLY {medical.id}]\nIt runs hot, so keep clear.\n[SOURCE post:{source.id[:8]}]\n[/REPLY]",
        )
        [(reply_id, body, origin_ref)] = await _rows(
            ward_room, "SELECT id, body, origin_ref FROM posts WHERE thread_id = ?", medical.id,
        )
        assert (body, origin_ref) == ("It runs hot, so keep clear.", f"post:{source.id}")
        assert f"Source text: {CLAIM}" in (await _look(ward_room, CHAPEL, reply_id)).split("\n")


async def test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    async with _ship(tmp_path) as ward_room:
        private = await _private_thread(ward_room)
        medical = await _thread(ward_room, "medical", "Where is the spare coil?")
        with caplog.at_level(logging.INFO, logger="probos.proactive"):
            await _crew_says(
                ward_room, CHAPEL,
                f"[REPLY {medical.id}]I am told it is behind a panel. [SOURCE post:{private.id}][/REPLY]",
            )
        [(reply_id, body, origin_ref)] = await _rows(
            ward_room, "SELECT id, body, origin_ref FROM posts WHERE thread_id = ?", medical.id,
        )
        assert (body, origin_ref) == ("I am told it is behind a panel.", None)
        assert NONE_GIVEN in (await _look(ward_room, FORGE, reply_id)).split("\n")
        said = [record.getMessage() for record in caplog.records if record.getMessage().startswith("AD-1443: ")]
        assert len(said) == 1 and private.id[:8] not in said[0], "the log names the reply, not what it asked for"


@pytest.mark.parametrize("change", ["source-gone", "thread-locked"])
async def test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, change: str,
) -> None:
    """The change comes after the extractor's check and before the write. Only the source's refusal is tried again."""
    async with _ship(tmp_path) as ward_room:
        source = await _reply(ward_room, (await _thread(ward_room, body="Status?")).id, CLAIM)
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        write = ward_room.create_post
        asked: list[str | None] = []

        async def write_after_the_change(**named: Any) -> Any:
            if not asked and change == "source-gone":
                await _run(ward_room, "DELETE FROM posts WHERE id = ?", source.id)
            elif not asked:
                await _run(ward_room, "UPDATE threads SET locked = 1 WHERE id = ?", medical.id)
            asked.append(named.get("origin_ref"))
            return await write(**named)

        monkeypatch.setattr(ward_room, "create_post", write_after_the_change)
        with caplog.at_level(logging.INFO, logger="probos.proactive"):
            await _crew_says(
                ward_room, LAFORGE,
                f"[REPLY {medical.id}]It runs hot, so keep clear. [SOURCE post:{source.id}][/REPLY]",
            )
        named_once = [f"post:{source.id}"]  # the extractor's own check found it readable
        assert asked == (named_once + [None] if change == "source-gone" else named_once)
        stored = await _rows(ward_room, "SELECT body, origin_ref FROM posts WHERE thread_id = ?", medical.id)
        said = [
            record.getMessage() for record in caplog.records
            if record.name == "probos.proactive" and record.getMessage().startswith("AD-1443: ")
        ]
        if change == "source-gone":
            assert stored == [("It runs hot, so keep clear.", None)]
            assert len(said) == 1 and source.id[:8] not in said[0]
        else:
            assert (stored, said) == ([], [])


@pytest.mark.parametrize(
    ("text", "body", "source"),
    [
        pytest.param("It runs hot.\n[SOURCE post:51d91a7d]", "It runs hot.", "post:51d91a7d", id="one"),
        pytest.param(f"It runs hot. `[source record:{RECORD}]`", "It runs hot.", f"record:{RECORD}", id="in-backticks"),
        pytest.param(
            "It runs hot.\n[SOURCE post:51d91a7d]\n[SOURCE post:61d91a7d]", "It runs hot.", "post:51d91a7d", id="two",
        ),
        pytest.param("It runs hot. [SOURCE event:42]", "It runs hot. [SOURCE event:42]", None, id="event"),
        pytest.param("It runs hot [source needed].", "It runs hot [source needed].", None, id="ordinary-text"),
    ],
)
def test_the_tag_comes_off_and_other_brackets_stay(text: str, body: str, source: str | None) -> None:
    assert _origins().take_source(text) == (body, source)


# -- Who may name a source, and who may see it ----------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["direct-message", "private-record"])
async def test_a_hidden_source_reads_exactly_as_one_that_is_gone(tmp_path: Path, kind: str) -> None:
    async with _ship(tmp_path) as ward_room:
        await _records(tmp_path, ward_room)
        private = await _private_thread(ward_room)
        origin_ref = f"post:{private.id}" if kind == "direct-message" else f"record:{PRIVATE_RECORD}"
        thread = await _thread(ward_room, body="Where is the spare coil?")
        citing = await _reply(ward_room, thread.id, "I know where it is.", origin_ref=origin_ref)
        assert f"Source text: {SECRET}" in (await _look(ward_room, FORGE, citing.id)).split("\n")
        hidden = await _look(ward_room, CHAPEL, citing.id)
        assert UNSEEN in hidden.split("\n")
        for told in (SECRET, private.id[:8], PRIVATE_RECORD, "Between us"):
            assert told not in hidden, told
        if kind == "direct-message":
            await _run(ward_room, "DELETE FROM threads WHERE id = ?", private.id)
        else:
            (tmp_path / "ship-records" / PRIVATE_RECORD).unlink()
        assert await _look(ward_room, CHAPEL, citing.id) == hidden
        assert UNSEEN in (await _look(ward_room, FORGE, citing.id)).split("\n"), "premise: it is gone for its author too"


@pytest.mark.parametrize(
    "case",
    ["hidden", "missing", "malformed", "event", "no-scheme", "later-revision", "private-record", "too-long"],
)
async def test_a_source_the_author_cannot_read_is_refused_in_one_text(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room:
        await _records(tmp_path, ward_room)
        private = await _private_thread(ward_room)
        thread = await _thread(ward_room)
        origin_ref = {
            "hidden": f"post:{private.id}",
            "missing": NO_POST,
            "malformed": "post:relay four",
            "event": "event:42",
            "no-scheme": thread.id,
            "later-revision": f"record:{RECORD}@9",
            "private-record": f"record:{PRIVATE_RECORD}",
            "too-long": "record:" + "a" * 300 + ".md",
        }[case]
        with pytest.raises(ValueError) as refused:
            await _reply(ward_room, thread.id, "So I hear.", CHAPEL, origin_ref=origin_ref)
        assert str(refused.value) == _origins().ORIGIN_REFUSED
        assert await _rows(ward_room, "SELECT id FROM posts") == [], "nothing is stored"


async def test_the_name_captain_reads_records_as_nobody(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        store = await _records(tmp_path, ward_room)
        reader = _origins().RecordOrigins(records=store, reader_of=lambda _agent_id: ("captain", ""))
        assert (await reader.read("anyone", RECORD)).text.strip() == CLAIM, "premise: a ship record is open"
        assert await reader.read("anyone", PRIVATE_RECORD) is None


async def test_the_route_takes_a_source_and_answers_400_for_one_it_cannot_read(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        runtime = SimpleNamespace(
            ward_room=ward_room, cycle_registry=None, callsign_registry=None, registry=MagicMock(),
        )

        def request(origin_ref: str) -> CreatePostRequest:
            return CreatePostRequest(
                author_id=LAFORGE, body="As Forge wrote.", author_callsign="LaForge", origin_ref=origin_ref,
            )

        answer = await wardroom_create_post(thread.id, request(f"post:{thread.id[:8]}"), runtime)
        assert answer.get("origin_ref") == f"post:{thread.id}"
        with pytest.raises(HTTPException) as refused:
            await wardroom_create_post(thread.id, request("event:42"), runtime)
        assert (refused.value.status_code, refused.value.detail) == (400, _origins().ORIGIN_REFUSED)


async def test_no_source_is_a_normal_state_and_is_said(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, "Noted.")
        text = await _look(ward_room, CHAPEL, reply.id)
        assert NONE_GIVEN in text.split("\n") and text.endswith("\nNoted.")
        assert "Source: " not in await _look(ward_room, CHAPEL, thread.id), "a thread's lookup shows no sources"


async def test_the_other_reads_of_a_reply_do_not_return_the_reference(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        source = await _reply(ward_room, (await _thread(ward_room)).id, "Checked twice.")
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        citing = await _reply(ward_room, medical.id, "It runs hot.", LAFORGE, origin_ref=f"post:{source.id}")
        reads = json.dumps([
            await ward_room.get_post(citing.id),
            await ward_room.get_thread(medical.id),
            await ward_room.get_recent_activity(medical.channel_id, limit=10, since=0.0),
        ], default=str)
        assert "It runs hot." in reads, "premise: the reply is in them"
        assert source.id not in reads and "origin_ref" not in reads


async def test_a_reader_may_cite_the_source_it_was_shown(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        source = await _reply(ward_room, thread.id, "Checked twice.")
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        by_post = await _reply(ward_room, medical.id, "It runs hot.", LAFORGE, origin_ref=f"post:{source.id}")
        by_thread = await _reply(ward_room, medical.id, "It does.", LAFORGE, origin_ref=f"post:{thread.id}")
        assert source.id in lookup_grounding(await ward_room.lookup_record(CHAPEL, by_post.id))
        assert f"thread {thread.id}" in lookup_grounding(await ward_room.lookup_record(CHAPEL, by_thread.id))


async def test_a_sources_text_and_an_earlier_text_are_masked(tmp_path: Path) -> None:
    masker = _real_masker(tmp_path / "masker", gate=VALUE)
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room, body=f"The gate opens with {VALUE} today.")
        citing = await _reply(ward_room, thread.id, f"Use {VALUE} then.", origin_ref=f"post:{thread.id}")
        await ward_room.edit_post(citing.id, FORGE, "Ask the chief for it.")
        assert (await _look(ward_room, CHAPEL, citing.id)).count(VALUE) == 2, "premise: both texts hold it"
        text = await _look(ward_room, CHAPEL, citing.id, masker=masker)
        assert VALUE not in text
        assert "Source text: The gate opens with " in text and "Earlier texts kept: 1." in text


# -- An edit keeps the earlier text -------------------------------------------------------------------------------------


async def test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, "draft 0")
        edits = [(await ward_room.edit_post(reply.id, FORGE, f"draft {n}")).edited_at for n in range(1, 5)]
        times = [reply.created_at, *edits]
        assert await _rows(
            ward_room, "SELECT post_id, body, written_at, replaced_at FROM post_earlier_bodies ORDER BY id",
        ) == [(reply.id, f"draft {n}", times[n], times[n + 1]) for n in range(4)]
        text = await _look(ward_room, CHAPEL, reply.id)
        head, _, earlier = text.partition("\nThis reply was edited. ")
        assert head.endswith("\ndraft 4"), "the text as it is now comes first"
        lines = earlier.split("\n")
        assert lines[0] == "Earlier texts kept: 4. Shown, newest first, each up to 400 characters: 3."
        assert [line.rsplit(": ", 1)[1] for line in lines[1:]] == ["draft 3", "draft 2", "draft 1"]
        assert all(re.match(r"- written \d{4}-.* UTC, replaced \d{4}-.* UTC: ", line) for line in lines[1:])
        assert "This reply was edited" not in await _look(ward_room, CHAPEL, reply.id, offset="3")


async def test_the_same_text_again_adds_no_earlier_text(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, "as it was")
        await ward_room.edit_post(reply.id, FORGE, "as it was")
        assert await _rows(ward_room, "SELECT body FROM post_earlier_bodies") == []


async def test_the_new_text_and_the_earlier_one_are_committed_together(tmp_path: Path) -> None:
    """Any statement that changes a body keeps the earlier one, and one commit holds both."""
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, "first")
        texts = "SELECT body FROM posts UNION ALL SELECT body FROM post_earlier_bodies"
        await ward_room._db.execute("UPDATE posts SET body = 'second' WHERE id = ?", (reply.id,))
        assert await _rows(ward_room, texts) == [("second",), ("first",)]
        other = sqlite3.connect(str(tmp_path / "wr.db"))
        try:
            assert other.execute(texts).fetchall() == [("first",)], "nobody else sees half of it"
        finally:
            other.close()
        await ward_room._db.rollback()
        assert await _rows(ward_room, texts) == [("first",)]


async def test_deleting_a_reply_takes_its_earlier_texts(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        kept, gone = [await _reply(ward_room, thread.id, f"reply {n}") for n in range(2)]
        for reply in (kept, gone):
            await ward_room.edit_post(reply.id, FORGE, "edited")
        await _run(ward_room, "DELETE FROM posts WHERE id = ?", gone.id)
        assert await _rows(ward_room, "SELECT post_id, body FROM post_earlier_bodies") == [(kept.id, "reply 0")]


async def test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    month = archive / "ward_room_archive_2026-12.jsonl"
    async with _ship(tmp_path) as ward_room:
        await ward_room.start_prune_loop(WardRoomConfig(enabled=True), archive)
        await ward_room.stop_prune_loop()
        thread = await _thread(ward_room)
        citing = await _reply(ward_room, thread.id, "draft 0", LAFORGE, origin_ref=f"post:{thread.id}")
        plain = await _reply(ward_room, thread.id, "never edited", CHAPEL)
        for n in range(1, 3):
            await ward_room.edit_post(citing.id, LAFORGE, f"draft {n}")
        await _run(ward_room, "UPDATE threads SET last_activity = ?", time.time() - 40 * 86400)
        await ward_room.prune_old_threads(retention_days=7, archive_path=str(month))
        for table in ("threads", "posts", "post_earlier_bodies"):
            assert await _rows(ward_room, f"SELECT COUNT(*) FROM {table}") == [(0,)], table
        posts = {post["id"]: post for post in json.loads(month.read_text(encoding="utf-8"))["posts"]}
        assert posts[citing.id]["origin_ref"] == f"post:{thread.id}"
        assert [one["body"] for one in posts[citing.id]["earlier_bodies"]] == ["draft 0", "draft 1"]
        assert posts[plain.id]["origin_ref"] is None and "earlier_bodies" not in posts[plain.id]
        text = await _look(ward_room, CHAPEL, citing.id)
        assert "from the Ward Room archive (pruned " in text and f"Source text: {CLAIM}" in text.split("\n")
        assert "Earlier texts kept: 2." in text
        assert [line.rsplit(": ", 1)[1] for line in text.split("\n")[-2:]] == ["draft 1", "draft 0"]


# -- A vessel that is older than this change ----------------------------------------------------------------------------

OLD_SCHEMA = """
CREATE TABLE channels (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, channel_type TEXT NOT NULL, department TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL, created_at REAL NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE threads (
    id TEXT PRIMARY KEY, channel_id TEXT NOT NULL, author_id TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
    created_at REAL NOT NULL, last_activity REAL NOT NULL, pinned INTEGER NOT NULL DEFAULT 0,
    locked INTEGER NOT NULL DEFAULT 0, thread_mode TEXT NOT NULL DEFAULT 'discuss',
    max_responders INTEGER NOT NULL DEFAULT 0, reply_count INTEGER NOT NULL DEFAULT 0,
    net_score INTEGER NOT NULL DEFAULT 0, author_callsign TEXT NOT NULL DEFAULT '',
    channel_name TEXT NOT NULL DEFAULT '', archived INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (channel_id) REFERENCES channels(id)
);
CREATE TABLE posts (
    id TEXT PRIMARY KEY, thread_id TEXT NOT NULL, parent_id TEXT, author_id TEXT NOT NULL, body TEXT NOT NULL,
    created_at REAL NOT NULL, edited_at REAL, deleted INTEGER NOT NULL DEFAULT 0,
    delete_reason TEXT NOT NULL DEFAULT '', deleted_by TEXT NOT NULL DEFAULT '',
    net_score INTEGER NOT NULL DEFAULT 0, author_callsign TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (thread_id) REFERENCES threads(id)
);
CREATE TABLE endorsements (
    id TEXT PRIMARY KEY, target_id TEXT NOT NULL, target_type TEXT NOT NULL, voter_id TEXT NOT NULL,
    direction TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TRIGGER threads_delete_takes_posts_and_votes BEFORE DELETE ON threads
BEGIN
    DELETE FROM endorsements
        WHERE target_id = OLD.id OR target_id IN (SELECT id FROM posts WHERE thread_id = OLD.id);
    DELETE FROM posts WHERE thread_id = OLD.id;
END;
INSERT INTO channels (id, name, channel_type, created_by, created_at)
    VALUES ('ch-old', 'Old Deck', 'custom', 'system', 1000.0);
INSERT INTO threads (id, channel_id, author_id, title, body, created_at, last_activity, reply_count, author_callsign)
    VALUES ('aaaaaaaa-0000-4000-8000-000000000001', 'ch-old', 'forge-1', 'Old', 'opened', 1000.0, 1001.0, 1, 'Forge');
INSERT INTO posts (id, thread_id, author_id, body, created_at, author_callsign)
    VALUES ('bbbbbbbb-0000-4000-8000-000000000001', 'aaaaaaaa-0000-4000-8000-000000000001', 'forge-1', 'an old reply',
            1001.0, 'Forge');
"""


async def test_an_older_vessel_keeps_its_posts_and_gains_both(tmp_path: Path) -> None:
    """The tables and the trigger as the base makes them, started twice with this change."""
    old_reply = "bbbbbbbb-0000-4000-8000-000000000001"
    old_columns = (
        "SELECT id, thread_id, parent_id, author_id, body, created_at, edited_at, deleted, delete_reason, deleted_by, "
        "net_score, author_callsign FROM posts"
    )
    other = sqlite3.connect(str(tmp_path / "wr.db"))
    try:
        other.executescript(OLD_SCHEMA)
        before = other.execute(old_columns).fetchall()
    finally:
        other.close()
    for _ in range(2):
        async with _ship(tmp_path) as ward_room:
            assert await _rows(ward_room, old_columns) == before
            assert NONE_GIVEN in (await _look(ward_room, FORGE, old_reply)).split("\n")
    async with _ship(tmp_path) as ward_room:
        await ward_room.edit_post(old_reply, FORGE, "a new text")
        assert await _rows(ward_room, "SELECT body, written_at FROM post_earlier_bodies") == [("an old reply", 1001.0)]
        await _run(ward_room, "DELETE FROM threads WHERE channel_id = 'ch-old'")
        assert await _rows(ward_room, "SELECT body FROM post_earlier_bodies") == []


# -- The setting --------------------------------------------------------------------------------------------------------


class _Capture:
    """A model client that keeps each request."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(content="ok", tokens_used=1)


@pytest.mark.parametrize(
    ("setting", "mode", "action"),
    [
        pytest.param(True, "proactive_observation", "ward_room_reply", id="on"),
        pytest.param(False, "proactive_observation", "ward_room_reply", id="off"),
        pytest.param(True, "proactive_observation", "endorse", id="no-reply-decided"),
        pytest.param(True, "ward_room_response", "ward_room_reply", id="response-mode"),
    ],
)
async def test_the_prompt_names_sources_only_where_a_tag_is_read(setting: bool, mode: str, action: str) -> None:
    """Without the note, the system prompt is exactly what the mode's own builder makes."""
    builder = {
        "proactive_observation": _build_proactive_compose_prompt, "ward_room_response": _build_ward_room_compose_prompt,
    }[mode]
    context = {"_agent_type": "builder", "_callsign": "Forge", "_department": "engineering"}
    analysis = SubTaskResult(
        sub_task_type=SubTaskType.ANALYZE, name="analyze", result={"intended_actions": [action]}, success=True,
    )
    expected, _ = builder(dict(context), [analysis], "Forge", "engineering")
    if (setting, mode, action) == (True, "proactive_observation", "ward_room_reply"):
        expected += "\n\n" + _origins().REPLY_SOURCE_NOTE
    config = SystemConfig.model_validate({"ward_room": {"reply_source_enabled": setting}})
    llm = _Capture()
    handler = ComposeHandler(llm_client=llm, runtime=SimpleNamespace(agent_work=None, config=config))
    spec = SubTaskSpec(sub_task_type=SubTaskType.COMPOSE, name="compose", prompt_template=mode)
    result = await handler(spec, dict(context), [analysis])
    assert result.success, result.error
    assert llm.requests[0].system_prompt == expected


def test_the_setting_is_off_and_takes_only_a_boolean() -> None:
    assert WardRoomConfig().reply_source_enabled is False
    for value in (1, "yes", None):
        with pytest.raises(ValidationError):
            WardRoomConfig(reply_source_enabled=value)


def test_the_note_teaches_only_forms_that_are_taken() -> None:
    origins = _origins()
    forms = re.findall(r"\[SOURCE [^\]]+\]", origins.REPLY_SOURCE_NOTE)
    assert len(forms) == 2
    for form in forms:
        tag = form.replace("<id>", "51d91a7d").replace("<path>", RECORD)
        body, source = origins.take_source(f"Relay 4 is down.\n{tag}")
        assert body == "Relay 4 is down." and origins.parse_origin(source) is not None, form


async def test_a_started_ship_takes_a_record_as_a_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    config = SystemConfig()
    config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
    config.ward_room.enabled = True
    config.onboarding.naming_ceremony = False
    config.proactive_cognitive.enabled = False
    config.qa.enabled = False
    assert config.nats.enabled is False, "premise: this start contacts no broker"
    runtime = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient())
    try:
        await runtime.start()
        await runtime.records_store.write_entry("Forge", RECORD, CLAIM, "a test record")
        channel = await runtime.ward_room.get_channel_by_name("All Hands")
        thread = await runtime.ward_room.create_thread(channel.id, "captain", "Relay", "Status?")
        post = await runtime.ward_room.create_post(
            thread.id, "captain", "As recorded.", origin_ref=f"record:{RECORD}",
        )
        assert post.origin_ref == f"record:{RECORD}@1"
    finally:
        await runtime.stop()
```

### T-2: `tests/test_ad1270e1_config_facade.py` (1 block)

Base `:1621`.

SEARCH:
```python
    assert counts["field_definitions"] == 1947  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1443 (#2320) adds WardRoomConfig.reply_source_enabled (1947 -> 1948).
    assert counts["field_definitions"] == 1948  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1152_agentic_correlation.py` (1 block)

Base `:299`.

SEARCH:
```python
    # AD-1442 (#2336) adds the Captain's must-know list after this capture. Nothing acts on it.
```
REPLACE:
```python
    # AD-1443 (#2320) adds the switch that teaches the crew to name a source, off, after this capture.
    assert config["ward_room"].pop("reply_source_enabled") is False
    # AD-1442 (#2336) adds the Captain's must-know list after this capture. Nothing acts on it.
```

### T-4: `tests/test_ad1270e2g_crew_models.py` (1 block)

Base `:244`.

SEARCH:
```python
                          'room_listing_enabled': False,
```
REPLACE:
```python
                          'room_listing_enabled': False,
                          'reply_source_enabled': False,
```

### T-5: `tests/test_ad529_contagion_firewall.py` (1 block)

Base `:592-602`, the second hand-made `posts` table of the file: `MessageStore` now writes one more column into it. The first one needs no change: its reply is refused before the insert.

SEARCH:
```python
                author_callsign TEXT DEFAULT ''
            );
            CREATE TABLE credibility (
                agent_id TEXT PRIMARY KEY, total_posts INTEGER DEFAULT 0,
                restrictions TEXT NOT NULL DEFAULT '[]'
            );
        """)
        await db.execute(
            "INSERT INTO threads (id, locked, channel_id) VALUES ('t1', 0, 'ch1')"
        )
        await db.commit()
```
REPLACE:
```python
                author_callsign TEXT DEFAULT '', origin_ref TEXT
            );
            CREATE TABLE credibility (
                agent_id TEXT PRIMARY KEY, total_posts INTEGER DEFAULT 0,
                restrictions TEXT NOT NULL DEFAULT '[]'
            );
        """)
        await db.execute(
            "INSERT INTO threads (id, locked, channel_id) VALUES ('t1', 0, 'ch1')"
        )
        await db.commit()
```

### T-6: `tests/test_bf1021_content_firewall_ids.py` (1 block)

Base `:38`, for the same reason.

SEARCH:
```python
        author_callsign TEXT DEFAULT ''
```
REPLACE:
```python
        author_callsign TEXT DEFAULT '', origin_ref TEXT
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

**AD-1443 (YYYY-MM-DD), #2320 -- a Ward Room reply can name its source, and an edit keeps the earlier text.** #2320 stays open for a source that is an event.
- **Why.** A reader could not tell a claim that was read somewhere from one that was made up, and an edit overwrote what a reply had said.
- **Change.** `posts.origin_ref` holds `post:<id>` or `record:<path>@<revision>`. `ward_room_lookup` of a reply shows the source and its text, or that none was given. The table `post_earlier_bodies` keeps what a reply said before each edit; a trigger writes it with the edit, and another removes it with the reply. The prune archives both.
- **Who sees a source.** The rules that guard the post or the record itself, asked for the author at the write and for the reader at each read. A hidden source reads as one that is gone.
- **The crew's part.** `[SOURCE post:<id>]` or `[SOURCE record:<path>]` inside a `[REPLY]` block. `ward_room.reply_source_enabled`, off by default, teaches it to a proactive think that decided to reply.
- **Limits.** Replies only, not a thread's opening post. Nothing in production edits a post yet. No screen shows a source. The Captain's erase (AD-754) does not reach the Ward Room.
- **Shown by.** `tests/test_ad1443_reply_source_and_edit_history.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1443 -- a reply's source is guarded by the rules of what it names, and the database keeps an earlier text (YYYY-MM-DD, #2320)

**Decision.** A Ward Room reply stores at most one source, `post:<id>` or `record:<path>@<revision>`. `WardRoomRecordLookup` answers what a reader sees under a reference, for the author when the reply is written and for each reader afterwards. There is no visibility number on a post, and AD-679's router stays unused.

**Hidden and gone are one answer.** A reader is told that a source was given and that no post or record it can see matches, and never the reference. The reads that do not ask who is reading do not return it. At the write, one text refuses a hidden, a missing and a malformed source. The answer, the status and the log are equal; the time is not, and is not claimed to be.

**No source is a normal state,** and the lookup says so.

**A trigger keeps the earlier text.** All writers of the Ward Room share one connection and its commits, so two statements can be committed apart; a statement and its trigger cannot. The trigger that removes the earlier texts is a second one, because a vessel keeps a trigger that was made with IF NOT EXISTS as it first was.

**Rejected.** Two writes in `edit_post`; a table of sources; an attribute in the `[REPLY]` tag; a plain `Source:` line in the reply. **Left open:** a source that is an event needs a governed read of one event by its id.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1443_reply_source_and_edit_history.py -n 0 -q -rf` | 38 failed, 3 passed (section 5) |
| R2 | C1 | the same | 41 passed |
| R3 | C1 | the five files of T-2 to T-6, `tests/test_ad1185_config_profiles.py`, `tests/test_ad1256_store_registry.py` and `tests/test_ad1346_admission_store_writes.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false` (section 7).

**What each red case of R1 fails on first** (a reading, to be compared with the run; 19 + 7 + 2 + 4 + 5 + 1 = 38):

- **`ModuleNotFoundError`, no module `probos.ward_room.origins`, 19 cases.** In the helper `_records`: `test_a_reply_names_a_record_and_its_revision`, `test_a_hidden_source_reads_exactly_as_one_that_is_gone` (2), `test_a_source_the_author_cannot_read_is_refused_in_one_text` (8), `test_the_name_captain_reads_records_as_nobody`. In the test itself: `test_the_tag_comes_off_and_other_brackets_stay` (5), `test_the_prompt_names_sources_only_where_a_tag_is_read` (`on`), `test_the_note_teaches_only_forms_that_are_taken`. These show that the module is missing and nothing about visibility; the mutants show that.
- **`TypeError`, `create_post()` got an unexpected keyword argument `origin_ref`, 7 cases:** `test_a_reply_names_a_post_and_the_next_reader_gets_the_original` (2), `test_the_other_reads_of_a_reply_do_not_return_the_reference`, `test_a_reader_may_cite_the_source_it_was_shown`, `test_a_sources_text_and_an_earlier_text_are_masked`, `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind`, `test_a_started_ship_takes_a_record_as_a_source`.
- **`sqlite3.OperationalError`, no such column `origin_ref`, 2 cases,** in the first query after the reply: `test_a_crew_reply_names_its_source_and_another_reader_sees_it`, `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one`.
- **`sqlite3.OperationalError`, no such table `post_earlier_bodies`, 4 cases:** `test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest`, `test_the_same_text_again_adds_no_earlier_text`, `test_the_new_text_and_the_earlier_one_are_committed_together`, `test_deleting_a_reply_takes_its_earlier_texts`.
- **`AssertionError`, 5 cases.** `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` (2): the reply is written with no source named, so `asked` is `[None]`. `test_the_route_takes_a_source_and_answers_400_for_one_it_cannot_read`: None in place of the reference. `test_no_source_is_a_normal_state_and_is_said` and `test_an_older_vessel_keeps_its_posts_and_gains_both`: the line "Source: none given." is missing.
- **`AttributeError`, no `reply_source_enabled` on `WardRoomConfig`, 1 case:** `test_the_setting_is_off_and_takes_only_a_boolean`.

A first failure other than the one named here, an error while the file is imported, or a failure on a line marked "premise" says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | Issue line |
|---|---|---|---|
| `test_a_reply_names_a_post_and_the_next_reader_gets_the_original` (`reply`, `opening-post`) | 2 | **red** | 1 |
| `test_a_reply_names_a_record_and_its_revision` | 1 | **red** | 1 |
| `test_a_crew_reply_names_its_source_and_another_reader_sees_it` | 1 | **red** | 1 |
| `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one` | 1 | **red** | 3 |
| `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` (`source-gone`, `thread-locked`) | 2 | **red** | 3 |
| `test_the_tag_comes_off_and_other_brackets_stay` (`one`, `in-backticks`, `two`, `event`, `ordinary-text`) | 5 | **red** | 1 |
| `test_a_hidden_source_reads_exactly_as_one_that_is_gone` (`direct-message`, `private-record`) | 2 | **red** | 3 |
| `test_a_source_the_author_cannot_read_is_refused_in_one_text` (`hidden`, `missing`, `malformed`, `event`, `no-scheme`, `later-revision`, `private-record`, `too-long`) | 8 | **red** | 3 |
| `test_the_name_captain_reads_records_as_nobody` | 1 | **red** | 3 |
| `test_the_route_takes_a_source_and_answers_400_for_one_it_cannot_read` | 1 | **red** | 1, 3 |
| `test_no_source_is_a_normal_state_and_is_said` | 1 | **red** | the Captain's comment |
| `test_the_other_reads_of_a_reply_do_not_return_the_reference` | 1 | **red** | 3 |
| `test_a_reader_may_cite_the_source_it_was_shown` | 1 | **red** | 1 |
| `test_a_sources_text_and_an_earlier_text_are_masked` | 1 | **red** | 1, 2 |
| `test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest` | 1 | **red** | 2 |
| `test_the_same_text_again_adds_no_earlier_text` | 1 | **red** | 2 |
| `test_the_new_text_and_the_earlier_one_are_committed_together` | 1 | **red** | 2 |
| `test_deleting_a_reply_takes_its_earlier_texts` | 1 | **red** | the Captain's comment |
| `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind` | 1 | **red** | the Captain's comment |
| `test_an_older_vessel_keeps_its_posts_and_gains_both` | 1 | **red** | 4 |
| `test_the_prompt_names_sources_only_where_a_tag_is_read` (`on`) | 1 | **red** | the setting |
| the same (`off`, `no-reply-decided`, `response-mode`) | 3 | green | the setting |
| `test_the_setting_is_off_and_takes_only_a_boolean` | 1 | **red** | the setting |
| `test_the_note_teaches_only_forms_that_are_taken` | 1 | **red** | the setting |
| `test_a_started_ship_takes_a_record_as_a_source` | 1 | **red** | 1 |

Twenty-four functions, 41 cases: 38 red and 3 green on the base. The three green ones pin the prompt as it is today.

**The change between the two checks.** `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` puts a function in front of the service's `create_post`. On its first call it deletes the cited post (`source-gone`) or locks the thread (`thread-locked`), then calls the real one. So the extractor's check has passed and the write's has not begun, with no waiting. The second case holds the other half: a failure that is not the source's is not tried again.

**The chain crosses in one test.** `test_a_crew_reply_names_its_source_and_another_reader_sees_it` goes from the crew member's text through the extractor and the stored row to another reader's lookup. `test_a_started_ship_takes_a_record_as_a_source` shows that a start attaches the records; it is the one test of the file that starts a ship, and it takes AD-1442's care not to contact a NATS broker.

**Not covered here:** a record over the size that `current_revision` reads (it is then no source, and the text says so as for a hidden one); a visiting officer as the author, whom `_requester` refuses before any reading.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert: that run proves nothing, and the mutant is not counted as killed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/ward_room/models.py` | `WHEN OLD.body IS NOT NEW.body` | `WHEN 1` | `test_the_same_text_again_adds_no_earlier_text` |
| M2 | `src/probos/ward_room/models.py` | `posts_edit_keeps_the_earlier_body AFTER UPDATE OF body ON posts` | `posts_edit_keeps_the_earlier_body AFTER UPDATE OF author_id ON posts` | `test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest`, `test_the_new_text_and_the_earlier_one_are_committed_together`, `test_deleting_a_reply_takes_its_earlier_texts`, `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind`, `test_an_older_vessel_keeps_its_posts_and_gains_both`, `test_a_sources_text_and_an_earlier_text_are_masked` |
| M3 | `src/probos/ward_room/models.py` | `COALESCE(OLD.edited_at, OLD.created_at),` | `OLD.created_at,` | `test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest` |
| M4 | `src/probos/ward_room/models.py` | `DELETE FROM post_earlier_bodies WHERE post_id = OLD.id;` | `SELECT 1;` | `test_deleting_a_reply_takes_its_earlier_texts`, `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind`, `test_an_older_vessel_keeps_its_posts_and_gains_both` |
| M5 | `src/probos/ward_room/origins.py` | `if name == "captain":` | `if False:` | `test_the_name_captain_reads_records_as_nobody` |
| M6 | `src/probos/ward_room/origins.py` | `reader_department=department, scope="fleet",` | `reader_department=department, scope="department",` | `test_a_reply_names_a_record_and_its_revision`, `test_the_name_captain_reads_records_as_nobody`, `test_a_started_ship_takes_a_record_as_a_source` |
| M7 | `src/probos/ward_room/origins.py` | `return _SOURCE_TAG_RE.sub("", body).strip(), found.group(1).strip()` | `return body, found.group(1).strip()` | `test_the_tag_comes_off_and_other_brackets_stay` (`one`, `in-backticks`, `two`), `test_a_crew_reply_names_its_source_and_another_reader_sees_it`, `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one`, `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` (`source-gone`), `test_the_note_teaches_only_forms_that_are_taken` |
| M8 | `src/probos/ward_room/origins.py` | `return getattr(config, "reply_source_enabled", False) is True` | `return True` | `test_the_prompt_names_sources_only_where_a_tag_is_read` (`off`) |
| M9 | `src/probos/ward_room/lookup.py` | `return view if view is not None else OriginView(ORIGIN_UNSEEN)` | `return view if view is not None else OriginView(ORIGIN_NONE)` | `test_a_hidden_source_reads_exactly_as_one_that_is_gone` |
| M10 | `src/probos/ward_room/lookup.py` | `result = await self._with_origin(requester, result, archive_dir)` | `pass` | `test_a_reply_names_a_post_and_the_next_reader_gets_the_original`, `test_a_reply_names_a_record_and_its_revision`, `test_a_crew_reply_names_its_source_and_another_reader_sees_it`, `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one`, `test_a_hidden_source_reads_exactly_as_one_that_is_gone`, `test_no_source_is_a_normal_state_and_is_said`, `test_a_reader_may_cite_the_source_it_was_shown`, `test_a_sources_text_and_an_earlier_text_are_masked`, `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind`, `test_an_older_vessel_keeps_its_posts_and_gains_both` |
| M11 | `src/probos/ward_room/lookup.py` | `result = await self._find(reader, ref, archive_dir)` | `result = LookupResult(LOOKUP_FOUND, ref, tuple(LookupMatch(one, "x") for one in (await live_candidates(self._db, ref))[0][:1]))` | `test_a_source_the_author_cannot_read_is_refused_in_one_text` (`hidden`, `missing`), `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one`, `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` (`source-gone`), `test_a_hidden_source_reads_exactly_as_one_that_is_gone` (`direct-message`), `test_a_reply_names_a_post_and_the_next_reader_gets_the_original`, `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind` |
| M12 | `src/probos/ward_room/lookup.py` | `if record is None or (revision is not None and revision > record.revision):` | `if record is None:` | `test_a_source_the_author_cannot_read_is_refused_in_one_text` (`later-revision`) |
| M13 | `src/probos/ward_room/lookup.py` | `if cited != record.revision:` | `if False:` | `test_a_reply_names_a_record_and_its_revision` |
| M14 | `src/probos/ward_room/lookup.py` | `ref=f"record:{path}@{cited}",` | `ref=f"record:{path}",` | `test_a_reply_names_a_record_and_its_revision`, `test_a_started_ship_takes_a_record_as_a_source` |
| M15 | `src/probos/ward_room/lookup.py` | `if origin.state == ORIGIN_NONE:` | `if False:` | `test_no_source_is_a_normal_state_and_is_said`, `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one`, `test_an_older_vessel_keeps_its_posts_and_gains_both` |
| M16 | `src/probos/ward_room/lookup.py` | `if offset or post.deleted or not post.earlier_count:` | `if post.deleted or not post.earlier_count:` | `test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest` |
| M17 | `src/probos/ward_room/lookup.py` | `"WHERE post_id = ? ORDER BY id DESC LIMIT ?"` | `"WHERE post_id = ? ORDER BY id LIMIT ?"` | `test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest` |
| M18 | `src/probos/ward_room/lookup.py` | `earlier=tuple(replace(one, body=shown(one.body)) for one in post.earlier),` | `earlier=post.earlier,` | `test_a_sources_text_and_an_earlier_text_are_masked` |
| M19 | `src/probos/ward_room/lookup.py` | `origin = replace(origin, place=shown(origin.place), text=shown(origin.text))` | `pass` | `test_a_sources_text_and_an_earlier_text_are_masked` |
| M20 | `src/probos/ward_room/lookup.py` | `source = result.origin.cite if result.origin is not None else ""` | `source = ""` | `test_a_reader_may_cite_the_source_it_was_shown` |
| M21 | `src/probos/ward_room/lookup.py` | `origin_ref=_text(raw.get("origin_ref")),` | `origin_ref="",` | `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind` |
| M22 | `src/probos/ward_room/lookup.py` | `for one in (reversed(kept) if isinstance(kept, list) else ())` | `for one in (kept if isinstance(kept, list) else ())` | `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind` |
| M23 | `src/probos/ward_room/service.py` | `raise ValueError(ORIGIN_REFUSED)` | `return None` | `test_a_source_the_author_cannot_read_is_refused_in_one_text`, `test_the_route_takes_a_source_and_answers_400_for_one_it_cannot_read`, `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` (`source-gone`) |
| M24 | `src/probos/ward_room/service.py` | `if "origin_ref" not in post_columns:` | `if False:` | `test_an_older_vessel_keeps_its_posts_and_gains_both` |
| M25 | `src/probos/ward_room/service.py` | `records=self._record_origins,` | `records=None,` | `test_a_reply_names_a_record_and_its_revision`, `test_a_hidden_source_reads_exactly_as_one_that_is_gone` (`private-record`), `test_a_started_ship_takes_a_record_as_a_source` |
| M26 | `src/probos/ward_room/messages.py` | `post.body, post.created_at, post.author_callsign, post.origin_ref),` | `post.body, post.created_at, post.author_callsign, None),` | `test_a_reply_names_a_post_and_the_next_reader_gets_the_original`, `test_a_reply_names_a_record_and_its_revision`, `test_a_crew_reply_names_its_source_and_another_reader_sees_it`, `test_a_hidden_source_reads_exactly_as_one_that_is_gone`, `test_a_reader_may_cite_the_source_it_was_shown`, `test_a_sources_text_and_an_earlier_text_are_masked`, `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind` |
| M27 | `src/probos/ward_room/threads.py` | `"delete_reason", "deleted_by", "net_score", "origin_ref",` | `"delete_reason", "deleted_by", "net_score",` | `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind` |
| M28 | `src/probos/ward_room/threads.py` | `post_of[row[0]].setdefault("earlier_bodies", []).append(earlier)` | `pass` | `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind` |
| M29 | `src/probos/proactive.py` | `reply_body, source = take_source(match.group(2).strip())` | `reply_body, source = match.group(2).strip(), None` | `test_a_crew_reply_names_its_source_and_another_reader_sees_it`, `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one`, `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` |
| M30 | `src/probos/proactive.py` | `**({"origin_ref": origin} if origin else {}),` | `**({"origin_ref": source} if source else {}),` | `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one` |
| M31 | `src/probos/routers/wardroom.py` | `origin_ref=req.origin_ref,` | `origin_ref=None,` | `test_the_route_takes_a_source_and_answers_400_for_one_it_cannot_read` |
| M32 | `src/probos/cognitive/sub_tasks/compose.py` | `if mode_key == "proactive_observation" and "ward_room_reply" in decided_actions(prior_results):` | `if "ward_room_reply" in decided_actions(prior_results):` | `test_the_prompt_names_sources_only_where_a_tag_is_read` (`response-mode`) |
| M33 | `src/probos/cognitive/sub_tasks/compose.py` | `if mode_key == "proactive_observation" and "ward_room_reply" in decided_actions(prior_results):` | `if mode_key == "proactive_observation":` | `test_the_prompt_names_sources_only_where_a_tag_is_read` (`no-reply-decided`) |
| M34 | `src/probos/startup/communication.py` | `ward_room.attach_record_origins(` | `str(` | `test_a_started_ship_takes_a_record_as_a_source` |
| M35 | `src/probos/proactive.py` | `if str(refused) != ORIGIN_REFUSED:` | `if True:` | `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` (`source-gone`) |
| M36 | `src/probos/proactive.py` | `if str(refused) != ORIGIN_REFUSED:` | `if False:` | `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply` (`thread-locked`) |
| control | `src/probos/ward_room/origins.py` | `#: The longest reference taken.` | `#: The longest reference that is taken.` | `none` |

Thirty-six mutants and the control (M32 and M33 share an anchor, and so do M35 and M36); none is slow beyond the one start that T-1's file has. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the twelve source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command. **`PROBOS_NATS_ENABLED` is unset or `false` for every command of sections 4 and 7:** `tests/conftest.py` keeps a value that it finds, and some files of these groups start a whole ship.

| Group | Files |
|---|---|
| G1 the change and the Ward Room | `test_ad1443_reply_source_and_edit_history`, `test_ward_room`, `test_ad1347_s4_ward_room_lookup`, `test_ad1347_s4_chain_lookup`, `test_bf1020_s2_whole_post_lookup`, `test_bf1020_s3_episode_sources`, `test_ad1440_look_into_an_open_room`, `test_bf1180_retention_counts_the_time_the_ship_ran`, `test_ad529_contagion_firewall`, `test_bf1021_content_firewall_ids`, `test_ad1442_must_know_list`, `test_bf903_ward_room_scope`, `test_ad615_wardroom_db_hardening`, `test_ad630_leadership_feedback`, `test_bf164_stale_unread_dm`, `test_ad1337_s6_guidance_evidence_and_inner_prompts`, `test_bf922_output_grounding`, `test_ad819_rebuild_episodic`, `test_bf984_rebuild_binding` |
| G2 the setting and the store registry | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1270e2g_crew_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers`, `test_ad1256_store_registry` |
| G3 the crew's reply, the route, the prompt and a start | `test_ad437_action_space`, `test_bf237_pipeline_post_budget`, `test_ad1360_s2b_entry_chains`, `test_ad1316_real_effect_routes`, `test_ad1207_fault_visibility`, `test_ad632d_compose_handler`, `test_ad1347_s2_chain_tags`, `test_ad1187_agent_work_pull`, `test_bf1017_alert_persistence`, `test_bf906_crew_enrollment_boot` |
| G4 the tests that read the changed files as text or as a tree | `test_ad616_router_hot_path`, `test_ad1195_durable_producers`, `test_ad1346_admission_service`, `test_ad1346_admission_store_writes`, `test_ad1346_admission_store_census`, `test_bf791_bf792_bypass_egress`, `test_bf925_event_log_window` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1346_admission_file_write_census`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad680_public_runtime_api`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_store_family_census` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/`.** (1) By name: `render_lookup`, `LookupPost(`, `_archived_post`, `create_post`, `edit_post`, `CreatePostRequest`, `_extract_and_execute_replies`, `ComposeHandler`, `init_communication`, `WardRoomConfig`. (2) By path: `proactive.py`, `ward_room/`, `models.py`, `messages.py`, `threads.py`, `service.py`, `lookup.py`, `api_models.py`, `wardroom.py`, `compose.py`, `communication.py`, and `getsource(` of their classes. (3) By table: `CREATE TABLE` and `INSERT INTO` for `posts`, which found the two tables of T-5 and T-6.

**What it does not cover.** The groups are a choice, not the full set: many more files name `create_post` on a mock, and a call without a source is the call of today. The broad gate runs them all.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_config_reference.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`; `gen_ad_ledger.py --check` (C2). If another generated document is out of date, stop and report which. The settings snapshot of the UI's end-to-end tests is left alone, as in AD-1440.

**Reviewer's checklist (properties to verify).** (a) `readable_origin` and the shown source go through `_origin_of`, and nothing else decides about a source. (b) No answer, status code, log line at INFO or error text tells a reader or an author whether a hidden source exists. Equal time is not a property of this change, and no text claims it (2.4). (c) No read but the lookup returns `origin_ref`, except the answer to the author who wrote or edited the reply. (d) Each statement that changes `posts.body` keeps the earlier text in the same transaction. (e) A delete of a post or its thread leaves no row in `post_earlier_bodies`, on a new and on an older database. (f) The archive record is unchanged for a post without edits except for its `origin_ref`. (g) A reply without a tag reaches `create_post` once, with today's arguments; a second call follows only the refusal of a source. (h) With the setting off each COMPOSE prompt is unchanged. (i) No text says that events work, that production edits posts, or that the erase reaches the Ward Room.

## 8. Pull request paragraph

> **A Ward Room reply can name its source, and an edit keeps the earlier text.** A reply stores `post:<id>` or `record:<path>@<revision>`, and `ward_room_lookup` shows the source with up to 400 characters of its text (a record's as it is now), or that none was given. The rules that guard the post or the record itself decide, for the author at the write and for the reader at each read. A source that a reader may not see gives the same text as one that is gone; the time the two take is not made equal. A crew reply whose source is refused is posted without it.
>
> A crew member names its source with a `[SOURCE ...]` tag inside its `[REPLY]` block, the API with `origin_ref`. `ward_room.reply_source_enabled` teaches the tag to a proactive think that decided to reply. It is off by default, and the prompt is then byte-identical. The lookup's text gains its source line either way.
>
> The new table `post_earlier_bodies` keeps what a reply said before each edit. A trigger writes it in the statement of the edit, and a second one removes it with the reply. The retention pass archives both. Nothing in production edits a post yet.
>
> Two tests that make their own `posts` table gain the new column, and three gain the new setting. A source that is an event is not in this change, so the issue stays open for it.
>
> AD-1443. Refs #2320.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **The four acceptance lines are met for sources that are posts and records. This issue stays open for a source that is an event.**
>
> - **A post can carry an origin reference, and reading it returns the original:** for replies. `post:<id>` or `record:<path>`, stored with the whole id or the revision. For a post or a thread, the lookup of the reply shows who wrote it, where, and up to 400 characters of it; a lookup of its id reads the text in sections of up to 4,000 characters, with further lookups at an offset when it is longer. For a record it shows up to 400 characters of the text as it is now, with the revision that was cited; an older revision's text is not shown. A crew member can read the current record whole with `read_record` and its path, in a run with tools that offers it.
> - **An edited post keeps its earlier bodies.** The database itself writes them with the edit. **Nothing in production edits a post today,** so this protects a path that is still to come. The lookup shows the newest three, 400 characters each, and says how many are kept.
> - **A reference above the reader's level is refused.** There is no new level. The rules that already guard a direct message or a record are asked for the author at the write and for each reader after it. A hidden source and one that is gone read the same.
> - **Existing posts and the migration are unaffected.** An older database gains the column and the table; its posts are unchanged and read "Source: none given."
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Left on this issue: events.** The event log's rule needs the reader's department, rank and tool permission, and no governed read gives one event by its id. That read comes first; until then an `event:` reference is refused.
>
> **Limits.** A thread's opening post cannot name a source, only replies. A thread's list of replies does not show sources; the lookup of one reply does. A source is not checked for whether it supports the claim. A crew member whose source was refused is not told; its reply is posted without the source. A hidden source and one that is gone give the same answer and the same log line, but not in equal time. No screen shows any of this.
>
> **The right to erase (AD-754).** Earlier texts follow the post: they are archived with it, and deleting the reply deletes them. The erase of today does not reach the Ward Room at all, neither a post nor the monthly archive files. That was so before this change, and it needs an issue of its own.
>
> **For the Captain: one setting, not urgent.** `ward_room.reply_source_enabled: true` in `config/system.yaml`, then a restart, tells the crew how to name a source when they reply on their own. Until then a crew reply reads "Source: none given."

The orchestrator then writes the remaining line (a source that is an event, with the governed read by id before it) at the top of #2320, leaves the issue open, and files the erase of Ward Room content as an issue under AD-754 if none exists.

## 10. Acceptance criteria

- [ ] **Issue line 1, for posts and records:** a reply carries an origin reference, and reading it returns the original (T-1: `test_a_reply_names_a_post_and_the_next_reader_gets_the_original`, `test_a_reply_names_a_record_and_its_revision`, `test_a_crew_reply_names_its_source_and_another_reader_sees_it`). For a record that is its current text beside the cited revision (2.5). Events are left open.
- [ ] **Issue line 2:** an edited reply keeps its earlier texts (T-1: `test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest`, `test_the_new_text_and_the_earlier_one_are_committed_together`).
- [ ] **Issue line 3:** a reference that the author or the reader may not see is refused (T-1: `test_a_source_the_author_cannot_read_is_refused_in_one_text`, `test_a_hidden_source_reads_exactly_as_one_that_is_gone`), equal in answer, status and log, not in time (2.4).
- [ ] A refused source does not cost the crew its reply, at either check (T-1: `test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one`, `test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply`).
- [ ] **Issue line 4:** existing posts and the migration are unaffected (T-1: `test_an_older_vessel_keeps_its_posts_and_gains_both`).
- [ ] The earlier texts follow the retention of their post (T-1: `test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind`).
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows twenty-three paths: this contract, twelve under `src/`, four under `docs/`, six under `tests/`. `config/system.yaml` is not among them.
- [ ] The three generated documents changed as section 3 says and in nothing else.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2320 stays open, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 64 SEARCH/REPLACE blocks: 53 in `src/` (S-1 three, S-3 twenty-five, S-4 six, S-5 six, S-6 five, S-7 three, S-8 one, S-9 one, S-10 one, S-11 one, S-12 one), 4 in `docs/` (D-1), 5 in `tests/` (T-2 to T-6, one each) and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-2, T-1). Paths: twenty-three in C1, four in C2, twenty-seven in all. Generated files in C1: three (`docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`, `docs/development/store-baseline.yaml`). Date placeholders 2 in the tracker blocks. T-1 24 functions, 41 cases (38 red, 3 green on the base); mutants 36 (M1 to M36; every anchor is one line), control 1, slow 0. Focused groups 6 (G1 to G6).

**Batching:** it stands alone, one gate and one pull request, after AD-1442's merge.

## 11. What this does not change

The opening posts of threads; who may read or write what in the Ward Room; the event log and its tools; the pattern of the `[REPLY]` tag; the prompts of the other modes and of the single-call path; the content firewall's rules; trust; the screens; retention times; `config/system.yaml`. AD-1427 and AD-1400 keep their own forms of reference.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `0371e38c3b420b9159c355b501cd9d1cb71eeb43`, tree `c52fd240dccef49aadf0f0dc4cbe7b306d6ca812`)

Files that differ between the worktree (`106281711`) and the tip were read with `git show` at the tip. For the others the worktree file was read, after `git diff --stat` between the two commits showed no change to it.

| Claim | Evidence (file: search string) |
|---|---|
| The columns of `posts`; BF-1180's trigger and its reason | `ward_room/models.py`: `CREATE TABLE IF NOT EXISTS posts (`, `threads_delete_takes_posts_and_votes`, `All writers share one connection` |
| The schema runs before the older columns are added | `ward_room/service.py`: `executescript(_SCHEMA)`, then `ALTER TABLE threads ADD COLUMN` three times, each under `except sqlite3.OperationalError` |
| One insert of posts in `src` | `grep -rn "INTO posts" src/probos`: `ward_room/messages.py` only |
| What the prune archives, and what it compares before the delete | `ward_room/threads.py`: `_POST_COLUMNS = (`, `_THREAD_STATE = (` (`MAX(edited_at)`), `async def _archive_records` |
| An archived post must hold each column but its thread | `tests/test_bf1180_retention_counts_the_time_the_ship_ran.py`: `not_in_the_record` |
| Who may see a post | `ward_room/lookup.py`: `async def _visible`, `async def _aboard`, `def _requester` |
| A found post's text ends with its body in existing tests | `tests/test_bf1020_s2_whole_post_lookup.py`: `"\n".join(lines[start + 1:]) == body`, `.split("\n")[-1]` |
| Who may read a record | `knowledge/records_store.py`: `def record_is_readable`, `def current_revision`, `async def read_entry` (`if reader_id != "captain":`) |
| The record's path rule, and the form with a revision | `tools/read_record_tool.py`: `def record_path_accepted`; `knowledge/provo.py`: the `@` form of AD-1145 |
| A Ward Room id becomes a records reader | `cognitive/oracle_service.py`: `def make_reader_identity_resolver`; `startup/communication.py`: `reader_resolver=make_reader_identity_resolver(` |
| The reply pattern and the order of its checks | `proactive.py`: `async def _extract_and_execute_replies`, `reply_body = match.group(2).strip()` |
| The prompt's additions, and the decided actions | `cognitive/sub_tasks/compose.py`: `agent_work_block = agent_work_instructions`; `cognitive/sub_task.py`: `def decided_actions` |
| The first statements of the service's `create_post` are read by position | `tests/test_ad1346_admission_store_writes.py`: `return await self._messages.create_post(` |
| The route answers 400 for a `ValueError` | `routers/wardroom.py`: `except ValueError as e:` under `wardroom_create_post` |
| What `create_post` raises beside the refusal of a source | `ward_room/messages.py`: `raise ValueError("Thread is locked")` and three more, each with its own text |
| What a hidden source costs beyond a missing one | `ward_room/lookup.py`: `async def _live_candidate`, then `async def _visible`; `knowledge/records_store.py`: `return RecordRevision(REVISION_MISSING)` before the file is opened, `return RecordRevision(REVISION_WITHHELD)` after it is parsed |
| A lookup shows a post's or an opening post's text in sections, the next one at an offset | `ward_room/lookup.py`: `SECTION_CHARS = 4000`, `end = min(start + SECTION_CHARS, total)`, `_SECTION_MORE = (`; the words "to read it whole" today: `_REPLY_PREVIEWS = (` |
| The chain's lookup takes Ward Room ids and room names, no record path | `cognitive/sub_tasks/query.py`: `async def _query_ward_room_lookup` |
| A crew member can read a record whole by its path | `tools/read_record_tool.py`: `class ReadRecordTool`; `startup/communication.py`: `def _register_read_record_tool` (six departments, from ensign up); `cognitive/agentic_dispatch.py`: `read_record_ids = ["read_record"]`; `config/system.yaml`: `oracle_query_enabled: true`; `config_models/agentic.py`: its default is False |
| The event log's rule, its filters and the one read by id | `tools/event_log_access.py`: `def event_log_refusal`; `tools/event_log_query_tool.py`: `_ALLOWED_KEYS`; `substrate/event_log.py`: `get_event_chain` |
| The counts of the facade, the profiles and the store baseline | `config-facade-baseline.yaml:50-51` (1949, 1947); `config-profiles.yaml:21-25` (469, 249, 220, 85, 164); `store-baseline.yaml:185-194` |
| The table's store is declared already | `ward_room/storage_declarations.py`: `ward-room.threads` |
| Class sizes stay within the limits | `scripts/check_architecture_principles.py`: `SRP_MAX_DIRECT_METHODS = 15`; `WardRoomRecordLookup` goes from 8 to 13 methods |
| What AD-1442 changes among these files | `git diff --stat d18492278a50d09eea7c22e1fa998422c5fd9860` to the tip: `config_models/crew.py`, the two configuration documents, the tests of T-2 to T-4, the trackers and the ledger pair |

## 14. Absence Verified (2026-12-31)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in production edits a post | `grep -rn "edit_post" src/probos` | the definition in `ward_room/messages.py` and the wrapper in `ward_room/service.py` | yes; `grep -rnE "UPDATE posts"` finds the one statement in `edit_post` |
| No column or table of sources, and none of earlier texts | `grep -rn` for `origin_ref` and `earlier_bodies` in `src/probos` | no hit | yes |
| AD-679's router and the classification gate have no caller | `grep -rnE "filter_permitted` or `check_disclosure` or `DisclosureRouter\("` in `src/probos` | two definitions, one construction, and texts that say "built, not invoked" (`startup/finalize.py`) | yes |
| The erase does not reach the Ward Room | `grep -l ward_room` over `knowledge/erasure.py` and `src/probos/security` | `classification.py`, `contagion.py` and `permission_card.py`, none of them an erase | yes for `ErasureManager`; I did not search for an erase under another name |
| No other test makes a `posts` table that `MessageStore` writes to | `grep -rnE "CREATE TABLE (IF NOT EXISTS )?posts"` and `INTO posts VALUES` in `tests` | seven tables in six files, each read. Two need the column (T-5, T-6). One is used only by a refused reply. `test_ad630` and `test_bf164` insert by named columns. `test_ad819` fills its own table, which `test_bf984` borrows. `test_ward_room` starts the service over its old table | yes |
| The number is free | `git log --all --oneline --grep=AD-1443` | no hit | yes |

**Not verified:** I ran nothing, so every result above is a reading. I read no live data: how many replies a week could name a source is not known. That a default start gives both a records store and an ontology is a reading of `startup/cognitive_services.py` and `startup/communication.py`; `test_a_started_ship_takes_a_record_as_a_source` settles it.

**Existing names that hold one of the letter groups this contract avoids:** `make_reader_identity_resolver` (S-12, section 13) and its argument `reader_resolver`; `pytest.LogCaptureFixture` and `sqlite3`'s `other.close()` in T-1; `check_disclosure` and `DisclosureRouter` in this section, which are the names searched for.

## 15. Prior Art and Blind Spots

Two outside searches. Matrix sends an edit as an event of its own that points at the original, and only the original's sender may replace it ([event replacements](https://github.com/matrix-org/matrix-spec/blob/3abe913f5d4e4bd486f5456d94b86d54272e8f4d/content/client-server-api/modules/event_replacements.md)). **Adopted:** the earlier text stays, and the reader gets the newest first. **Rejected:** edits as posts, because every reader of `posts` would have to learn to join them. Recent preprints measure how unsupported claims grow as they pass between agents, and advise to tell first-hand evidence from repeated relaying ([arXiv 2611.26957](https://arxiv.org/pdf/2611.26957), [arXiv 2608.03421](https://arxiv.org/pdf/2608.03421); read from the search results only). **Adopted:** the source is a field that code checks and not a sentence that a model writes. **Considered, deferred:** following a source to its own source, and counting claims by source, which is #2318. From inside: AD-1145 (the record form), AD-1437 (who sees a post), BF-679 (who reads a record), BF-1180 (the trigger). `docs/research/reference-projects.md`: judged at 2026-12-31, no listed project was examined; considered, deferred.

- **A true reference can still not support the claim.** Code checks that the author can read the source, not that the reply follows from it.
- **An author could name a source to look careful.** The next reader sees the text of the source beside the claim, which is the control.
- **"One was given" tells a reader that something exists.** That is wanted: the claim has a source, and this reader cannot check it.
- **A source can be edited after it was named.** The reader sees its text as it is now; its own lookup shows the earlier ones.
- **A record that is removed and written anew** starts at revision 1 again, so an older reference to a higher revision reads as gone.
- **Time:** a source that is not in the live tables costs one more bounded read of the archive, in a worker thread, for a hidden one and a missing one alike. The other reads are not alike (2.4). A crew reply that names one its author can read reads it twice: once to decide whether to keep the tag, and once in `create_post`.
- **Between those two reads the source could vanish** (a prune, a record made private). The reply is then posted without it. The service logs its own refusal as well, and its admission check, which is in shadow, sees two writes for that one reply.
- **A post under the author id `captain`** cannot name a post of a ship channel: the lookup does not take that word for someone aboard (AD-1437). It can name an open record.
