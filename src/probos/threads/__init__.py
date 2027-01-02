"""AD-791: chat-threads substrate.

Threads are the unit of multi-turn conversation in ProbOS. Every chat
exchange — DM with an agent, all-hands huddle, a project-scoped
backlog discussion — belongs to a thread. Until AD-791, /api/agent/
{id}/chat treated each agent as having a single implicit "default
1:1 thread" with the Captain. AD-791 makes threads first-class:

* Persistent SQLite-backed `chat_threads` table with title,
  participants (agent IDs), optional project_id / task_id linkage,
  pinned + archived flags, personality_override (AD-809),
  workspace_root (AD-799).
* Append-only `chat_thread_messages` table for the turn log.
* REST CRUD via ``probos.routers.threads``.
* AD-791a adds ``IntentMessage.thread_id`` so chat-routed intents carry
  conversation provenance through the bus; non-chat intents leave it
  ``None``. (The earlier docstring referenced ``activation/task_event.py``
  which is a different ``TaskEvent.thread_id`` namespace.)

What v1 deliberately does NOT do:
* Refactor /api/agent/{id}/chat to require a thread_id — that's a
  follow-up wiring AD; v1 keeps the legacy implicit-thread path.
* Migrate historical episodic memory into threads.
* Rename / merge / split threads.

Forward markers: AD-791a (back-compat shim), AD-791b (search +
fulltext), AD-791c (archival lifecycle policy).
"""

from __future__ import annotations

import json
import logging
import math
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Iterable, Iterator

if TYPE_CHECKING:
    from probos.cognitive.chat_facilitator import ConvergenceEvidence
    from probos.threads.agent_mode import AgentModeTransition

logger = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_threads (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    participants TEXT NOT NULL,           -- JSON list[str]
    project_id TEXT,
    task_id TEXT,
    pinned INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    personality_override TEXT,            -- AD-809
    workspace_root TEXT,                  -- AD-799
    created_at REAL NOT NULL,
    last_active_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_threads_project ON chat_threads (project_id);
CREATE INDEX IF NOT EXISTS idx_threads_last_active ON chat_threads (last_active_at);
CREATE INDEX IF NOT EXISTS idx_threads_archived ON chat_threads (archived);

CREATE TABLE IF NOT EXISTS chat_thread_messages (
    id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    author_id TEXT NOT NULL,
    role TEXT NOT NULL,                   -- "captain" | "agent" | "system"
    body TEXT NOT NULL,
    created_at REAL NOT NULL,
    metadata TEXT,                        -- JSON dict
    FOREIGN KEY (thread_id) REFERENCES chat_threads (id)
);
CREATE INDEX IF NOT EXISTS idx_messages_thread ON chat_thread_messages (thread_id, created_at);

-- AD-793 (Wave 196): projects substrate — long-lived context groups
-- that own N chat threads + pinned attachment refs. The threads side
-- already carries the FK column (chat_threads.project_id, AD-791a).
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',          -- injected as preamble; empty allowed
    pinned_attachment_ids TEXT NOT NULL DEFAULT '[]', -- JSON list[str] of SHA-256 refs
    archived INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    last_active_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_projects_archived ON projects (archived);
CREATE INDEX IF NOT EXISTS idx_projects_last_active ON projects (last_active_at);

-- AD-986d: transcript-purge tombstones. When the retention reaper hard-deletes
-- a room's recording, it leaves a tiny tombstone here (no message bodies) so a
-- participant who still holds a subjective memory of the room can be honestly
-- told "the recording was purged" instead of silently falling back to its lossy
-- recollection. Manual delete_thread() does NOT tombstone (deliberate removal).
CREATE TABLE IF NOT EXISTS chat_thread_tombstones (
    id TEXT PRIMARY KEY,                  -- the purged thread's id
    title TEXT NOT NULL,
    participants TEXT NOT NULL,           -- JSON list[str], the purged room's roster
    last_active_at REAL NOT NULL,         -- the room's final activity (pre-purge)
    purged_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tombstones_purged ON chat_thread_tombstones (purged_at);
"""

# AD-791g (#792): fixed per-instance system-thread sentinels. Hyphenated (not
# ``uuid4().hex``) so they are collision-safe against generated thread ids and
# human-greppable in the DB. ``MAIN_CHAT_THREAD_ID`` is the single shared thread
# the multi-mention fan-out (routers/chat.py) seeds + appends every Captain turn
# and agent reply into; ``COMPUTER_THREAD_ID`` is the Captain↔Ship's-Computer
# vision / Captain-only thread. Membership is implicit (``participants`` stays
# ``[]`` — there is exactly one Captain per instance and every on-duty agent is
# reachable), so neither thread does a participants read-modify-write.
# ``metadata.kind="system"`` tags them without a schema change.
MAIN_CHAT_THREAD_ID: str = "system-main-chat"
COMPUTER_THREAD_ID: str = "system-ships-computer"
_CREW_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_CREW_SESSION_SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def thread_includes_agent(thread: ChatThread, agent_id: str) -> bool:
    """Whether ``agent_id`` is in ``thread``: on its roster, or the main chat, whose roster is empty by design."""
    if type(agent_id) is not str or not agent_id:
        return False
    if getattr(thread, "id", None) == MAIN_CHAT_THREAD_ID:
        return True
    participants = getattr(thread, "participants", None)
    return isinstance(participants, (list, tuple)) and agent_id in participants


def _crew_session_json_equal(left: object, right: object) -> bool:
    try:
        return json.dumps(
            left,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ) == json.dumps(
            right,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError, OverflowError, RecursionError):
        return False


@dataclass
class ChatThread:
    id: str
    title: str
    participants: list[str]
    created_at: float
    last_active_at: float
    project_id: str | None = None
    task_id: str | None = None
    pinned: bool = False
    archived: bool = False
    personality_override: str | None = None
    workspace_root: str | None = None
    # AD-791a: additive columns absorbed from huggingface/chat-ui shape.
    # ``preprompt`` is an OVERLAY on the agent's birth-certificate
    # instructions, not a replacement (see AD-791a Section 0). ``model``
    # is an optional per-thread LLM tier override (e.g. "deep");
    # NULL = use the agent's natural routing tier. ``metadata`` is a
    # JSON-shaped dict for flexible per-thread tags (is_default,
    # last-summarized timestamp, archive reason, etc.).
    preprompt: str | None = None
    model: str | None = None
    metadata: dict = field(default_factory=dict)
    # AD-1156: False when the stored column is not a JSON object; not serialized.
    metadata_readable: bool = True

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "participants": list(self.participants),
            "project_id": self.project_id,
            "task_id": self.task_id,
            "pinned": self.pinned,
            "archived": self.archived,
            "personality_override": self.personality_override,
            "workspace_root": self.workspace_root,
            "created_at": self.created_at,
            "last_active_at": self.last_active_at,
            "preprompt": self.preprompt,
            "model": self.model,
            "metadata": dict(self.metadata),
        }


@dataclass
class ChatThreadMessage:
    id: str
    thread_id: str
    author_id: str
    role: str
    body: str
    created_at: float
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "thread_id": self.thread_id,
            "author_id": self.author_id,
            "role": self.role,
            "body": self.body,
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }


@dataclass
class ChatThreadTombstone:
    """AD-986d: the durable trace of a purged room's recording.

    Written by the retention reaper when a transcript is hard-deleted. Carries
    no message bodies — only enough to honestly tell a participant "the
    recording for this room was purged" (and when), so a still-held subjective
    memory is not silently treated as the whole picture.
    """

    id: str
    title: str
    participants: list[str]
    last_active_at: float
    purged_at: float

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "participants": list(self.participants),
            "last_active_at": self.last_active_at,
            "purged_at": self.purged_at,
        }


@contextmanager
def _closing_connection(connect: Callable[[], sqlite3.Connection]) -> Iterator[sqlite3.Connection]:
    """BF-1085 (#1876 T): one connection per scope: the old block's commit-or-rollback, then the handle is released.

    ``with sqlite3.connect(...)`` commits or rolls back and never releases the handle; the connection then waits for the
    cyclic collector, and on Windows the open handle keeps ``chat_threads.db`` from being renamed or removed (BF-849).
    """
    conn = connect()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


class ChatThreadStore:
    """SQLite-backed thread + message store.

    All methods synchronous — callers from async code should wrap in
    ``loop.run_in_executor`` per the substrate-store convention.
    """

    def __init__(
        self,
        db_path: Path,
        *,
        clock: Callable[[], float] = time.time,
        id_factory: Callable[[], str] = lambda: uuid.uuid4().hex,
    ) -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._id_factory = id_factory
        self._message_committed_callback: Callable[[ChatThreadMessage], None] | None = None
        with _closing_connection(self._connect) as conn:
            conn.executescript(_SCHEMA)
            # AD-791a: idempotent additive-column migration. SQLite has no
            # ``ADD COLUMN IF NOT EXISTS``, so we PRAGMA-introspect first.
            _migrate_v2(conn)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path), isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    _admission: object = None  # AD-1346 M3e4d3 (D300, set_admission): None checks nothing

    def set_admission(self, service: object) -> None:
        """AD-1346 M3e4d3 (D300): the service ``create_thread`` and ``append_message_once`` hand ``check_at``; None checks nothing."""
        self._admission = service

    # ---------- threads ----------

    def create_thread(
        self,
        *,
        title: str,
        participants: Iterable[str],
        project_id: str | None = None,
        task_id: str | None = None,
        personality_override: str | None = None,
        workspace_root: str | None = None,
        metadata: dict | None = None,
    ) -> ChatThread:
        thread_id = self._id_factory()
        now = self._clock()
        parts = list(participants)
        # AD-918: optional creation metadata (e.g. {"created_by_agent": <id>}).
        # None preserves the pre-AD-918 read shape — NULL and "{}" both
        # decode to {} via _row_to_thread, so existing callers are unaffected.
        meta = dict(metadata or {})
        from probos.admission.seam import check_at  # AD-1346 M3e4d3 (D299): imported here, as compose_bypass_reply is in append_message_once
        from probos.admission.taxonomy import EFFECT_STORE_WRITE

        check_at(self._admission, effect=EFFECT_STORE_WRITE, presented_id=meta.get("created_by_agent"))  # AD-1346 M3e4d3 (D299): the thread's store-write check, in shadow, before the write; it blocks nothing
        with _closing_connection(self._connect) as conn:
            conn.execute(
                "INSERT INTO chat_threads (id, title, participants, project_id, task_id, "
                "pinned, archived, personality_override, workspace_root, "
                "created_at, last_active_at, metadata) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    thread_id,
                    title,
                    json.dumps(parts),
                    project_id,
                    task_id,
                    0,
                    0,
                    personality_override,
                    workspace_root,
                    now,
                    now,
                    json.dumps(meta),
                ),
            )
        return ChatThread(
            id=thread_id,
            title=title,
            participants=parts,
            project_id=project_id,
            task_id=task_id,
            pinned=False,
            archived=False,
            personality_override=personality_override,
            workspace_root=workspace_root,
            created_at=now,
            last_active_at=now,
            metadata=meta,
        )

    def get_thread(self, thread_id: str) -> ChatThread | None:
        with _closing_connection(self._connect) as conn:
            row = conn.execute(
                "SELECT * FROM chat_threads WHERE id = ?", (thread_id,)
            ).fetchone()
        return _row_to_thread(row) if row else None

    def list_threads(
        self,
        *,
        include_archived: bool = False,
        project_id: str | None = None,
        task_id: str | None = None,
        limit: int = 100,
    ) -> list[ChatThread]:
        clauses: list[str] = []
        params: list = []
        if not include_archived:
            clauses.append("archived = 0")
        if project_id is not None:
            clauses.append("project_id = ?")
            params.append(project_id)
        if task_id is not None:  # AD-925: idempotency lookup for the task room
            clauses.append("task_id = ?")
            params.append(task_id)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                f"SELECT * FROM chat_threads {where} "
                "ORDER BY pinned DESC, last_active_at DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
        return [_row_to_thread(r) for r in rows]

    def update_thread(
        self,
        thread_id: str,
        *,
        title: str | None = None,
        pinned: bool | None = None,
        archived: bool | None = None,
        personality_override: str | None = None,
        workspace_root: str | None = None,
        project_id: str | None = None,
        task_id: str | None = None,
    ) -> ChatThread | None:
        sets: list[str] = []
        params: list = []
        for col, val in (
            ("title", title),
            ("pinned", None if pinned is None else int(pinned)),
            ("archived", None if archived is None else int(archived)),
            ("personality_override", personality_override),
            ("workspace_root", workspace_root),
            ("project_id", project_id),
            ("task_id", task_id),
        ):
            if val is not None:
                sets.append(f"{col} = ?")
                params.append(val)
        if not sets:
            return self.get_thread(thread_id)
        params.append(thread_id)
        with _closing_connection(self._connect) as conn:
            cur = conn.execute(
                f"UPDATE chat_threads SET {', '.join(sets)} WHERE id = ?", params
            )
            if cur.rowcount == 0:
                return None
        return self.get_thread(thread_id)

    # ---------- AD-794 / AD-809: title-lock + personality helpers ----------

    def set_personality_override(
        self, thread_id: str, *, override: str | None
    ) -> None:
        """AD-809: update ``chat_threads.personality_override``.

        Pass ``override=None`` to clear; pass a non-empty string to set.
        Silent no-op when the thread row is missing (caller is the
        ``/personality`` slash command which has already resolved the
        thread for the current turn).
        """
        with _closing_connection(self._connect) as conn:
            conn.execute(
                "UPDATE chat_threads SET personality_override = ? WHERE id = ?",
                (override, thread_id),
            )

    def set_title(
        self, thread_id: str, title: str, *, lock: bool = False
    ) -> None:
        """AD-794: update the thread title.

        When ``lock=True``, also writes ``metadata.title_locked = true``
        atomically so subsequent first-turn auto-naming attempts skip
        this thread. The read-modify-write of the JSON ``metadata``
        column uses ``BEGIN IMMEDIATE`` for race safety, matching the
        AD-791a ``get_or_create_default_for_agent`` pattern.
        """
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if lock:
                    row = conn.execute(
                        "SELECT metadata FROM chat_threads WHERE id = ?",
                        (thread_id,),
                    ).fetchone()
                    existing: dict = {}
                    if row and row["metadata"]:
                        try:
                            existing = json.loads(row["metadata"]) or {}
                        except (json.JSONDecodeError, TypeError):
                            existing = {}
                    existing["title_locked"] = True
                    conn.execute(
                        "UPDATE chat_threads SET title = ?, metadata = ? "
                        "WHERE id = ?",
                        (title, json.dumps(existing), thread_id),
                    )
                else:
                    conn.execute(
                        "UPDATE chat_threads SET title = ? WHERE id = ?",
                        (title, thread_id),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

    def set_meeting_active(
        self, thread_id: str, active: bool
    ) -> "ChatThread | None":
        """AD-920: set/clear ``metadata.meeting_active`` on a thread.

        A meeting is a live MODE of a group chat — the thread stays the
        transcript; this flag is what the UI gallery and (future) voice
        path read to know the meeting is open. Scoped writer (NOT a
        generic metadata PATCH) so callers cannot clobber sibling keys
        such as ``created_by_agent`` (AD-918) or ``title_locked``
        (AD-794). ``active=True`` sets the flag; ``active=False`` removes
        the key entirely (clean "not in a meeting"). BF-1028 S2 (#1963):
        ``meeting_started_after`` comes and goes with it: the row number of
        the thread's newest message at Start. The read-modify-
        write of the JSON ``metadata`` column uses ``BEGIN IMMEDIATE``
        for race safety, matching ``set_title(lock=True)``.

        Returns the updated thread, or ``None`` when the row is missing.
        """
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT metadata FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if row is None:
                    conn.execute("ROLLBACK")
                    return None
                existing: dict = {}
                if row["metadata"]:
                    try:
                        existing = json.loads(row["metadata"]) or {}
                    except (json.JSONDecodeError, TypeError):
                        existing = {}
                if active:
                    if existing.get("meeting_active") is not True:  # BF-1028 S2: a Start on a running call keeps its start
                        # The thread's newest message, by row number. Rows are only added, and removed only with their
                        # thread, so every later message has a larger number, whatever the clock says. It has to be this
                        # thread's own: SQLite can give the numbers of another thread's deleted rows out again.
                        existing["meeting_started_after"] = conn.execute(
                            "SELECT COALESCE(MAX(rowid), 0) FROM chat_thread_messages WHERE thread_id = ?",
                            (thread_id,),
                        ).fetchone()[0]
                    existing["meeting_active"] = True
                else:
                    existing.pop("meeting_active", None)
                    existing.pop("meeting_started_after", None)
                conn.execute(
                    "UPDATE chat_threads SET metadata = ? WHERE id = ?",
                    (json.dumps(existing), thread_id),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return self.get_thread(thread_id)

    def set_agent_mode(
        self, thread_id: str, mode: str, *, changed_by: str,
        expected_participant: str | None = None,
    ) -> AgentModeTransition | None:
        """AD-1156: record an explicit plan/execute mode change on a thread.

        The one writer of ``metadata.agent_mode`` (schema:
        :mod:`probos.threads.agent_mode`). A scoped read-modify-write under
        ``BEGIN IMMEDIATE``, like :meth:`set_meeting_active`, so sibling keys
        survive and two concurrent commands cannot both advance the same
        revision. Requesting the current mode writes nothing and returns the
        existing record with ``changed=False``. A stored record that does not
        parse is replaced by a fresh one at revision 1, with a WARNING.

        Returns ``None`` when the thread row is missing. Raises ``ValueError``
        (:class:`~probos.threads.agent_mode.AgentModeRecordError`) for an
        unknown mode or an empty ``changed_by``, and writes nothing. Raises
        :class:`~probos.threads.agent_mode.AgentModeNotOneToOneError`, and writes
        nothing, when the thread does not have exactly one participant (A-6): a
        record governs only a one-to-one thread, and the caller's copy of the
        thread can predate a change to its participants. With ``expected_participant``
        (A-7) it also raises, and writes nothing, when that one participant is not the
        named agent: a participant replaced after the caller read the thread cannot
        take a mode addressed to another agent. The record names the agent it is set for
        (A-8): the agent named, or without one the thread's one participant; a record set
        for another agent is not continued, and the new one starts at revision 1.
        """
        from probos.threads.agent_mode import (
            AGENT_MODE_METADATA_KEY,
            AgentModeNotOneToOneError,
            AgentModeRecordError,
            advance_agent_mode,
            parse_agent_mode_record,
        )

        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT metadata, participants FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if row is None:
                    conn.execute("ROLLBACK")
                    return None
                participants = json.loads(row["participants"]) if row["participants"] else []
                if type(participants) is not list or len(participants) != 1:
                    raise AgentModeNotOneToOneError("agent_mode_thread_not_one_to_one")
                # A-7: the one participant is the agent the caller addressed, checked inside the transaction
                if expected_participant is not None and participants != [expected_participant]:
                    raise AgentModeNotOneToOneError("agent_mode_thread_not_with_agent")
                existing: dict = {}
                if row["metadata"]:
                    try:
                        existing = json.loads(row["metadata"]) or {}
                    except (json.JSONDecodeError, TypeError):
                        existing = {}
                if type(existing) is not dict:
                    existing = {}
                current = None
                if existing.get(AGENT_MODE_METADATA_KEY) is not None:
                    try:
                        current = parse_agent_mode_record(
                            existing[AGENT_MODE_METADATA_KEY]
                        )
                    except AgentModeRecordError:
                        logger.warning(
                            "AD-1156: thread %s carried an unreadable mode record; "
                            "replacing it with a fresh record at revision 1",
                            thread_id,
                        )
                # A-8: the record names the agent it is set for, the one the caller addressed
                agent_id = expected_participant if expected_participant is not None else participants[0]
                transition = advance_agent_mode(
                    current, mode, changed_by=changed_by, changed_at=self._clock(),
                    agent_id=agent_id,
                )
                if not transition.changed:
                    conn.execute("ROLLBACK")
                    return transition
                existing[AGENT_MODE_METADATA_KEY] = transition.record.to_dict()
                conn.execute(
                    "UPDATE chat_threads SET metadata = ? WHERE id = ?",
                    (json.dumps(existing), thread_id),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return transition

    def agent_authors(self, thread_id: str) -> set[str]:
        """AD-1460 (#2343): the agents that have a message in the thread, over all of its messages."""
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                "SELECT DISTINCT author_id FROM chat_thread_messages WHERE thread_id = ? AND role = 'agent'",
                (thread_id,),
            ).fetchall()
        return {row["author_id"] for row in rows}

    def claim_invitations(self, thread_id: str, asked: int) -> bool:
        """AD-1460 (#2343): take the one invitation round of a thread for ``asked`` members.

        True for the first claim, which puts the number in ``metadata.invitations`` (no name). False when the thread had
        its round, or is gone. A scoped read-modify-write under ``BEGIN IMMEDIATE``, like :meth:`set_meeting_active`.
        """
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute("SELECT metadata FROM chat_threads WHERE id = ?", (thread_id,)).fetchone()
                existing: dict = {}
                if row is not None and row["metadata"]:
                    try:
                        existing = json.loads(row["metadata"]) or {}
                    except (json.JSONDecodeError, TypeError):
                        existing = {}
                if row is None or "invitations" in existing:
                    conn.execute("ROLLBACK")
                    return False
                existing["invitations"] = asked
                conn.execute(
                    "UPDATE chat_threads SET metadata = ? WHERE id = ?", (json.dumps(existing), thread_id),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return True

    def invitation_totals(self) -> dict[str, int]:
        """AD-1460 (#2343): over the threads that are here now: ``threads`` that had an invitation round, members
        ``asked`` in them, and invited replies ``added``. It names no thread and no member."""
        with _closing_connection(self._connect) as conn:
            threads, asked = conn.execute(
                "SELECT COUNT(asked), COALESCE(SUM(asked), 0) FROM (SELECT CASE WHEN json_valid(metadata) "
                "THEN json_extract(metadata, '$.invitations') END AS asked FROM chat_threads)"
            ).fetchone()
            added = conn.execute(
                "SELECT COUNT(*) FROM chat_thread_messages WHERE role = 'agent' AND CASE WHEN json_valid(metadata) "
                "THEN json_extract(metadata, '$.invited') END = 1"
            ).fetchone()[0]
        return {"threads": threads, "asked": asked, "added": added}

    def is_title_locked(self, thread_id: str) -> bool:
        """AD-794: True when ``metadata.title_locked`` is set.

        Defensive against malformed JSON (architect R2): any decode or
        type error degrades to ``False`` rather than raising — auto-
        naming will be a no-op on the next call instead of bringing
        down the chat turn.
        """
        with _closing_connection(self._connect) as conn:
            row = conn.execute(
                "SELECT metadata FROM chat_threads WHERE id = ?", (thread_id,)
            ).fetchone()
        if not row or not row["metadata"]:
            return False
        try:
            return bool(json.loads(row["metadata"]).get("title_locked"))
        except (json.JSONDecodeError, TypeError, AttributeError):
            return False

    # ---------- AD-913: participant management ----------

    def add_participant(self, thread_id: str, agent_id: str) -> ChatThread | None:
        """AD-913: add an agent to a thread's participant set (idempotent).

        Returns the updated ``ChatThread``, or ``None`` when the thread row
        is missing. Adding an agent already present is a no-op (no
        duplicate, no ``last_active_at`` bump). The read-modify-write of the
        JSON ``participants`` column runs under ``BEGIN IMMEDIATE`` for race
        safety, matching the ``set_title(lock=True)`` pattern.
        """
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT participants FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if row is None:
                    conn.execute("COMMIT")
                    return None
                current = json.loads(row["participants"]) if row["participants"] else []
                if agent_id not in current:
                    current.append(agent_id)
                    conn.execute(
                        "UPDATE chat_threads SET participants = ?, last_active_at = ? "
                        "WHERE id = ?",
                        (json.dumps(current), self._clock(), thread_id),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return self.get_thread(thread_id)

    def add_crew_session_participants(
        self,
        thread_id: str,
        *,
        task_id: str,
        participant_ids: tuple[str, ...],
    ) -> ChatThread | None:
        """Union exact CrewSession owners into one task-linked room."""
        if (
            type(thread_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(thread_id) is None
            or type(task_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(task_id) is None
            or type(participant_ids) is not tuple
            or not 1 <= len(participant_ids) <= 16
            or len(set(participant_ids)) != len(participant_ids)
            or any(
                type(participant_id) is not str
                or _CREW_SESSION_ID_RE.fullmatch(participant_id) is None
                for participant_id in participant_ids
            )
        ):
            raise ValueError("crew_session_participants_invalid")
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT task_id, participants FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if row is None:
                    conn.execute("COMMIT")
                    return None
                if row["task_id"] != task_id:
                    raise ValueError("crew_session_thread_task_mismatch")
                raw = json.loads(row["participants"] or "[]")
                if (
                    type(raw) is not list
                    or any(
                        type(value) is not str
                        or _CREW_SESSION_ID_RE.fullmatch(value) is None
                        for value in raw
                    )
                    or len(set(raw)) != len(raw)
                ):
                    raise ValueError("crew_session_thread_participants_invalid")
                merged = list(raw)
                for participant_id in participant_ids:
                    if participant_id not in merged:
                        merged.append(participant_id)
                if merged != raw:
                    conn.execute(
                        "UPDATE chat_threads SET participants = ?, last_active_at = ? "
                        "WHERE id = ?",
                        (json.dumps(merged), self._clock(), thread_id),
                    )
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
        return self.get_thread(thread_id)

    def compare_and_set_task_link(
        self,
        thread_id: str,
        *,
        expected_task_id: str | None,
        new_task_id: str | None,
    ) -> ChatThread | None:
        """Compare-and-set one exact room task link under a write lock."""
        if (
            type(thread_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(thread_id) is None
            or (
                expected_task_id is not None
                and (
                    type(expected_task_id) is not str
                    or _CREW_SESSION_ID_RE.fullmatch(expected_task_id) is None
                )
            )
            or (
                new_task_id is not None
                and (
                    type(new_task_id) is not str
                    or _CREW_SESSION_ID_RE.fullmatch(new_task_id) is None
                )
            )
        ):
            raise ValueError("crew_session_task_link_invalid")
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT task_id FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if row is None or row["task_id"] != expected_task_id:
                    conn.execute("COMMIT")
                    return None
                conn.execute(
                    "UPDATE chat_threads SET task_id = ? WHERE id = ?",
                    (new_task_id, thread_id),
                )
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
        return self.get_thread(thread_id)

    def create_crew_session_thread(
        self,
        *,
        thread_id: str,
        title: str,
        participants: tuple[str, ...],
        task_id: str,
        provision_id: str,
        created_by: str,
    ) -> ChatThread:
        """Create or exactly reconcile one server-owned CrewSession room."""
        if (
            type(thread_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(thread_id) is None
            or type(title) is not str
            or not 1 <= len(title) <= 200
            or "\x00" in title
            or type(participants) is not tuple
            or not 1 <= len(participants) <= 16
            or len(set(participants)) != len(participants)
            or any(
                type(participant) is not str
                or _CREW_SESSION_ID_RE.fullmatch(participant) is None
                for participant in participants
            )
            or type(task_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(task_id) is None
            or type(provision_id) is not str
            or _CREW_SESSION_SHA_RE.fullmatch(provision_id) is None
            or type(created_by) is not str
            or _CREW_SESSION_ID_RE.fullmatch(created_by) is None
        ):
            raise ValueError("crew_session_thread_create_invalid")
        try:
            title.encode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise ValueError("crew_session_thread_create_invalid") from exc
        metadata = {
            "crew_provisioning": {
                "version": 1,
                "provision_id": provision_id,
                "created_by": created_by,
                "title": title,
                "participants": list(participants),
            },
        }
        now = self._clock()
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing = conn.execute(
                    "SELECT * FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if existing is not None:
                    current = _row_to_thread(existing)
                    exact = (
                        current.title == title
                        and current.participants == list(participants)
                        and current.project_id is None
                        and current.task_id == task_id
                        and current.pinned is False
                        and current.archived is False
                        and current.personality_override is None
                        and current.workspace_root is None
                        and current.preprompt is None
                        and current.model is None
                        and _crew_session_json_equal(current.metadata, metadata)
                    )
                    message_count = conn.execute(
                        "SELECT COUNT(*) AS n FROM chat_thread_messages "
                        "WHERE thread_id = ?",
                        (thread_id,),
                    ).fetchone()
                    exact = (
                        exact
                        and current.created_at == current.last_active_at
                        and int(message_count["n"] if message_count else 0) == 0
                    )
                    if not exact:
                        raise ValueError("crew_session_thread_create_conflict")
                    conn.execute("COMMIT")
                    return current
                conn.execute(
                    "INSERT INTO chat_threads "
                    "(id, title, participants, project_id, task_id, pinned, "
                    "archived, personality_override, workspace_root, created_at, "
                    "last_active_at, preprompt, model, metadata) "
                    "VALUES (?,?,?,NULL,?,0,0,NULL,NULL,?,?,NULL,NULL,?)",
                    (
                        thread_id,
                        title,
                        json.dumps(list(participants)),
                        task_id,
                        now,
                        now,
                        json.dumps(metadata, sort_keys=True, separators=(",", ":")),
                    ),
                )
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
        created = self.get_thread(thread_id)
        if created is None:
            raise ValueError("crew_session_thread_create_failed")
        return created

    def delete_untouched_crew_session_thread(
        self,
        thread_id: str,
        *,
        task_id: str,
        provision_id: str,
    ) -> bool:
        """Delete only an unchanged marker-owned room with no transcript."""
        if (
            type(thread_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(thread_id) is None
            or type(task_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(task_id) is None
            or type(provision_id) is not str
            or _CREW_SESSION_SHA_RE.fullmatch(provision_id) is None
        ):
            raise ValueError("crew_session_thread_delete_invalid")
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT * FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if row is None:
                    conn.execute("COMMIT")
                    return False
                thread = _row_to_thread(row)
                marker = thread.metadata.get("crew_provisioning")
                message_count = conn.execute(
                    "SELECT COUNT(*) AS n FROM chat_thread_messages WHERE thread_id = ?",
                    (thread_id,),
                ).fetchone()
                untouched = (
                    thread.id == f"crew-room-{provision_id}"
                    and thread.task_id == task_id
                    and thread.project_id is None
                    and thread.pinned is False
                    and thread.archived is False
                    and thread.personality_override is None
                    and thread.workspace_root is None
                    and thread.preprompt is None
                    and thread.model is None
                    and thread.created_at == thread.last_active_at
                    and int(message_count["n"] if message_count else 0) == 0
                    and set(thread.metadata) == {"crew_provisioning"}
                    and type(marker) is dict
                    and set(marker) == {
                        "version",
                        "provision_id",
                        "created_by",
                        "title",
                        "participants",
                    }
                    and type(marker.get("version")) is int
                    and marker["version"] == 1
                    and marker.get("provision_id") == provision_id
                    and type(marker.get("created_by")) is str
                    and _CREW_SESSION_ID_RE.fullmatch(marker["created_by"]) is not None
                    and type(marker.get("title")) is str
                    and thread.title == marker["title"]
                    and type(marker.get("participants")) is list
                    and thread.participants == marker["participants"]
                )
                if not untouched:
                    conn.execute("COMMIT")
                    return False
                conn.execute(
                    "DELETE FROM chat_threads WHERE id = ?",
                    (thread_id,),
                )
                conn.execute("COMMIT")
                return True
            except BaseException:
                conn.execute("ROLLBACK")
                raise

    def remove_participant(self, thread_id: str, agent_id: str) -> ChatThread | None:
        """AD-913: remove an agent from a thread's participant set (idempotent).

        Returns the updated ``ChatThread``, or ``None`` when the thread row
        is missing. Removing an agent that is not present is a no-op (no
        write, no ``last_active_at`` bump). Removes every copy defensively
        in case a pre-existing duplicate slipped in. ``BEGIN IMMEDIATE``
        read-modify-write per ``set_title(lock=True)``.
        """
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT participants FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if row is None:
                    conn.execute("COMMIT")
                    return None
                current = json.loads(row["participants"]) if row["participants"] else []
                if agent_id in current:
                    current = [p for p in current if p != agent_id]
                    conn.execute(
                        "UPDATE chat_threads SET participants = ?, last_active_at = ? "
                        "WHERE id = ?",
                        (json.dumps(current), self._clock(), thread_id),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return self.get_thread(thread_id)

    def maybe_auto_name(
        self, thread_id: str, body: str, *, force: bool = False
    ) -> "ChatThread | None":
        """AD-794: idempotent auto-name from a message body.

        Returns the renamed thread when naming fired; ``None`` when
        conditions weren't met.

        ``force=False`` (default — used by the first-turn auto-trigger
        wired in ``agent_chat``): the thread must have no prior
        messages (first-turn only), be single-participant, and have
        an unlocked title. Subsequent turns naturally accumulate
        messages, so a second auto-name attempt on the same thread
        no-ops without needing a per-thread "already renamed" flag.

        ``force=True`` (used by ``POST /api/threads/{id}/auto-name`` to
        preserve its pre-AD-794 always-rename behavior): only the
        title-lock check applies; any other state is renamed.

        Both modes respect the title_locked flag — manual operator
        rename via PATCH is always authoritative.
        """
        from probos.threads.naming import suggest_title

        thread = self.get_thread(thread_id)
        if thread is None:
            return None
        if self.is_title_locked(thread_id):
            return None

        suggested = suggest_title(body)
        if not suggested or suggested == "New thread":
            return None

        if not force:
            # First-turn auto-trigger pre-conditions: single-
            # participant + zero prior messages (anything else means
            # the thread has been used and its title — whether the
            # callsign default or an operator-chosen name — should be
            # left alone).
            if len(thread.participants) != 1:
                return None
            with _closing_connection(self._connect) as conn:
                row = conn.execute(
                    "SELECT COUNT(*) AS n FROM chat_thread_messages "
                    "WHERE thread_id = ?",
                    (thread_id,),
                ).fetchone()
            if row and int(row["n"]) > 0:
                return None

        if suggested == thread.title:
            return None
        self.set_title(thread_id, suggested, lock=False)
        return self.get_thread(thread_id)

    def delete_thread(self, thread_id: str) -> bool:
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")  # BF-1023: the messages and the thread go together
            conn.execute(
                "DELETE FROM chat_thread_messages WHERE thread_id = ?", (thread_id,)
            )
            cur = conn.execute("DELETE FROM chat_threads WHERE id = ?", (thread_id,))
            return cur.rowcount > 0

    # ---------- AD-986d: retention purge + tombstones ----------

    def purge_thread(self, thread_id: str) -> bool:
        """Hard-delete a room's recording, leaving an AD-986d tombstone.

        Unlike :meth:`delete_thread` (a deliberate Captain removal, no trace),
        this is the *automatic retention* path: the thread row + every message
        body are deleted, but a tiny :class:`ChatThreadTombstone` (id, title,
        participants, last_active_at, purged_at) is written first so a
        participant who still holds a subjective memory of the room can be told
        the recording is gone. Returns ``True`` if a thread was purged.
        """
        thread = self.get_thread(thread_id)
        if thread is None:
            return False
        now = self._clock()
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")  # BF-1023: tombstone, messages and thread, all or nothing
            # Tombstone first (so a crash mid-purge never deletes without a trace).
            conn.execute(
                "INSERT OR REPLACE INTO chat_thread_tombstones "
                "(id, title, participants, last_active_at, purged_at) "
                "VALUES (?,?,?,?,?)",
                (
                    thread.id,
                    thread.title,
                    json.dumps(list(thread.participants)),
                    thread.last_active_at,
                    now,
                ),
            )
            conn.execute(
                "DELETE FROM chat_thread_messages WHERE thread_id = ?", (thread_id,)
            )
            conn.execute("DELETE FROM chat_threads WHERE id = ?", (thread_id,))
        return True

    def purge_threads_older_than(
        self, cutoff_ts: float, *, exclude_pinned: bool = True, limit: int = 500
    ) -> list[str]:
        """Purge non-pinned rooms whose last activity predates ``cutoff_ts``.

        The retention reaper's workhorse. Selects candidate ids inside a bounded
        window (oldest-first), then purges each via :meth:`purge_thread` (so each
        gets a tombstone). Pinned rooms are exempt by default. Archived rooms ARE
        eligible — an archived-and-stale room is the prime purge candidate.
        Returns the list of purged thread ids.
        """
        clauses = ["last_active_at < ?"]
        params: list = [cutoff_ts]
        if exclude_pinned:
            clauses.append("pinned = 0")
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                f"SELECT id FROM chat_threads WHERE {' AND '.join(clauses)} "
                "ORDER BY last_active_at ASC LIMIT ?",
                (*params, max(1, limit)),
            ).fetchall()
        purged: list[str] = []
        for r in rows:
            if self.purge_thread(r["id"]):
                purged.append(r["id"])
        return purged

    def tombstones_for_participant(
        self, agent_ids: Iterable[str], *, limit: int = 8
    ) -> list[ChatThreadTombstone]:
        """AD-986d: purge tombstones for rooms ANY of ``agent_ids`` took part in,
        most-recently-purged first.

        Sovereign scope mirrors :meth:`threads_for_participant` — a crew agent is
        only ever told about the purge of a room it actually participated in.
        Bounded scan of a recent window.
        """
        ids = {a for a in (agent_ids or ()) if a}
        if not ids:
            return []
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                "SELECT * FROM chat_thread_tombstones "
                "ORDER BY purged_at DESC LIMIT ?",
                (200,),
            ).fetchall()
        out: list[ChatThreadTombstone] = []
        for r in rows:
            t = _row_to_tombstone(r)
            if set(t.participants) & ids:
                out.append(t)
                if len(out) >= max(1, limit):
                    break
        return out


    # ---------- AD-791a: implicit default-thread helpers ----------

    def find_default_for_agent(self, agent_id: str) -> ChatThread | None:
        """Find the implicit default 1:1 thread for an agent.

        Convention (AD-791a Section 5.1): a default thread is the oldest
        non-archived, non-project-bound row whose sole participant is the
        given ``agent_id``. The Captain is implicit \u2014 there is only ever
        one Captain per ProbOS instance, so ``participants = [agent_id]``
        uniquely identifies the Captain-to-agent 1:1 thread.

        Returns ``None`` if no such thread exists. Callers should use
        ``get_or_create_default_for_agent`` instead unless they want
        explicit no-create semantics.
        """
        participants_json = json.dumps([agent_id])
        with _closing_connection(self._connect) as conn:
            row = conn.execute(
                "SELECT * FROM chat_threads "
                "WHERE participants = ? AND archived = 0 AND project_id IS NULL "
                "ORDER BY created_at ASC LIMIT 1",
                (participants_json,),
            ).fetchone()
        return _row_to_thread(row) if row else None

    def create_default_for_agent(
        self, agent_id: str, agent_callsign: str
    ) -> ChatThread:
        """Create the default 1:1 thread for an agent with ``metadata.is_default=True``.

        Title defaults to the agent's callsign (e.g. ``"Ezri"``). Not
        race-safe on its own \u2014 callers handling concurrent first-turn
        requests should use ``get_or_create_default_for_agent``.
        """
        thread_id = self._id_factory()
        now = self._clock()
        metadata = {"is_default": True}
        meta_json = json.dumps(metadata)
        with _closing_connection(self._connect) as conn:
            conn.execute(
                "INSERT INTO chat_threads "
                "(id, title, participants, project_id, task_id, pinned, archived, "
                " personality_override, workspace_root, created_at, last_active_at, "
                " preprompt, model, metadata) "
                "VALUES (?,?,?,NULL,NULL,0,0,NULL,NULL,?,?,NULL,NULL,?)",
                (
                    thread_id,
                    agent_callsign,
                    json.dumps([agent_id]),
                    now,
                    now,
                    meta_json,
                ),
            )
        return ChatThread(
            id=thread_id,
            title=agent_callsign,
            participants=[agent_id],
            project_id=None,
            task_id=None,
            pinned=False,
            archived=False,
            personality_override=None,
            workspace_root=None,
            created_at=now,
            last_active_at=now,
            preprompt=None,
            model=None,
            metadata=metadata,
        )

    def get_or_create_default_for_agent(
        self, agent_id: str, agent_callsign: str
    ) -> ChatThread:
        """Atomic find-or-create: returns the implicit default 1:1 thread.

        Wraps the lookup-then-insert in ``BEGIN IMMEDIATE`` so two
        concurrent first-turn requests for the same ``agent_id`` cannot
        both insert. The second transaction blocks on the RESERVED lock
        held by the first, then on retry finds the row inserted by the
        first transaction and returns it.

        AD-791a Section 5.3: race-safe shim entry point. The 1:1 chat
        router (``routers/agents.py::agent_chat``) MUST use this rather
        than the bare ``find`` + ``create`` pair.
        """
        participants_json = json.dumps([agent_id])
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT * FROM chat_threads "
                    "WHERE participants = ? AND archived = 0 "
                    "AND project_id IS NULL "
                    "ORDER BY created_at ASC LIMIT 1",
                    (participants_json,),
                ).fetchone()
                if row is not None:
                    conn.execute("COMMIT")
                    return _row_to_thread(row)
                thread_id = self._id_factory()
                now = self._clock()
                metadata = {"is_default": True}
                meta_json = json.dumps(metadata)
                conn.execute(
                    "INSERT INTO chat_threads "
                    "(id, title, participants, project_id, task_id, pinned, "
                    " archived, personality_override, workspace_root, "
                    " created_at, last_active_at, preprompt, model, metadata) "
                    "VALUES (?,?,?,NULL,NULL,0,0,NULL,NULL,?,?,NULL,NULL,?)",
                    (
                        thread_id,
                        agent_callsign,
                        participants_json,
                        now,
                        now,
                        meta_json,
                    ),
                )
                conn.execute("COMMIT")
                return ChatThread(
                    id=thread_id,
                    title=agent_callsign,
                    participants=[agent_id],
                    project_id=None,
                    task_id=None,
                    pinned=False,
                    archived=False,
                    personality_override=None,
                    workspace_root=None,
                    created_at=now,
                    last_active_at=now,
                    preprompt=None,
                    model=None,
                    metadata=metadata,
                )
            except Exception:
                conn.execute("ROLLBACK")
                raise

    def get_or_create_system_thread(
        self, thread_id: str, *, title: str
    ) -> ChatThread:
        """Atomic find-or-create for a FIXED-id system thread (AD-791g).

        Unlike ``create_thread`` (which mints its own ``uuid4`` id) this
        inserts the CALLER-SUPPLIED ``thread_id`` — used for the per-instance
        sentinel threads ``MAIN_CHAT_THREAD_ID`` / ``COMPUTER_THREAD_ID``.
        Wraps the lookup-then-insert in ``BEGIN IMMEDIATE`` so two concurrent
        first-turn requests cannot both insert; the second blocks on the
        RESERVED lock held by the first, then on retry finds the row the first
        inserted and returns it. Idempotent + self-healing: if the row already
        exists it is returned unchanged (no upsert of title/metadata).

        ``participants`` is the empty list (implicit membership — the Captain
        plus every on-duty agent; no roster read-modify-write, so the AD-791
        write-skew class does not apply here). ``project_id`` is NULL
        (per-instance, not project-scoped — AD-793 per-project keying is a
        forward compose). ``metadata.kind="system"`` tags the row without a
        schema migration.
        """
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT * FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if row is not None:
                    conn.execute("COMMIT")
                    return _row_to_thread(row)
                now = self._clock()
                metadata = {"kind": "system"}
                meta_json = json.dumps(metadata)
                conn.execute(
                    "INSERT INTO chat_threads "
                    "(id, title, participants, project_id, task_id, pinned, "
                    " archived, personality_override, workspace_root, "
                    " created_at, last_active_at, preprompt, model, metadata) "
                    "VALUES (?,?,?,NULL,NULL,0,0,NULL,NULL,?,?,NULL,NULL,?)",
                    (
                        thread_id,
                        title,
                        json.dumps([]),
                        now,
                        now,
                        meta_json,
                    ),
                )
                conn.execute("COMMIT")
                return ChatThread(
                    id=thread_id,
                    title=title,
                    participants=[],
                    project_id=None,
                    task_id=None,
                    pinned=False,
                    archived=False,
                    personality_override=None,
                    workspace_root=None,
                    created_at=now,
                    last_active_at=now,
                    preprompt=None,
                    model=None,
                    metadata=metadata,
                )
            except Exception:
                conn.execute("ROLLBACK")
                raise

    # ---------- messages ----------

    def set_message_committed_callback(
        self,
        callback: Callable[[ChatThreadMessage], None] | None,
    ) -> None:
        self._message_committed_callback = callback

    def _notify_message_committed(self, message: ChatThreadMessage) -> None:
        callback = self._message_committed_callback
        if callback is None:
            return
        try:
            callback(message)
        except Exception:
            logger.warning(
                "Chat message %s committed but its live-refresh callback failed; "
                "clients will repair on reconnect",
                message.id,
                exc_info=True,
            )

    def append_message(
        self,
        thread_id: str,
        *,
        author_id: str,
        role: str,
        body: str,
        metadata: dict | None = None,
        convergence_evidence: ConvergenceEvidence | None = None,
    ) -> ChatThreadMessage | None:
        return self.append_message_once(
            thread_id,
            message_id=self._id_factory(),
            author_id=author_id,
            role=role,
            body=body,
            created_at=self._clock(),
            metadata=metadata,
            convergence_evidence=convergence_evidence,
        )

    def append_message_once(
        self,
        thread_id: str,
        *,
        message_id: str,
        author_id: str,
        role: str,
        body: str,
        created_at: float,
        metadata: dict | None = None,
        convergence_evidence: ConvergenceEvidence | None = None,
    ) -> ChatThreadMessage | None:
        if (
            type(thread_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(thread_id) is None
            or type(message_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(message_id) is None
            or type(author_id) is not str
            or _CREW_SESSION_ID_RE.fullmatch(author_id) is None
            or role not in {"captain", "agent", "system"}
            or type(body) is not str
            or type(created_at) not in {int, float}
            or not math.isfinite(created_at)
            or created_at < 0
            or metadata is not None
            and type(metadata) is not dict
        ):
            raise ValueError("chat_thread_message_invalid")
        timestamp = float(created_at)
        substantive_body: str | None = None
        if convergence_evidence is not None:
            from probos.cognitive.chat_facilitator import (
                capture_convergence_evidence,
                project_convergence_body,
                validate_convergence_evidence,
            )

            if role != "agent" or not validate_convergence_evidence(body, convergence_evidence):
                raise ValueError("chat_thread_convergence_evidence_invalid")
            substantive_body = project_convergence_body(body, convergence_evidence)

        # AD-1275 (BF-806): the model-authored egress contract is enforced here
        # because this is the only INSERT into chat_thread_messages, and `role`
        # is a required, closed-set, validated argument -- so the store reads the
        # author's role rather than inferring provenance from the body. A
        # `captain` or `system` row is stored byte-identically even when it looks
        # like protocol framing; sniffing the body is what would corrupt text the
        # Captain actually typed. Per-producer composition is the option that
        # already failed three times (BF-702, BF-791, BF-792).
        #
        # Function-scope import on purpose: this module's declared dependencies
        # are stdlib-only, and a module-scope edge would make persistence import
        # cognitive and pull `a2ui` into every process that opens a thread store.
        # Same idiom as `suggest_title` above. No try/except -- a failure here is
        # a programming error, and degrading to "store it raw" would reinstate
        # the defect while every producer's own `except Exception` hid it.
        if role == "agent" and body:
            from probos.cognitive.dm.bypass_egress import (
                EMPTY_AFTER_COMPOSITION_NOTE,
                compose_bypass_reply,
            )

            composed = compose_bypass_reply(body)
            if substantive_body is not None:
                substantive_body = compose_bypass_reply(substantive_body)
            if not composed:
                logger.warning(
                    "AD-1275: agent %s posted a body to thread %s that was "
                    "nothing but protocol markers; storing the placeholder note "
                    "rather than a blank message",
                    author_id,
                    thread_id,
                )
                composed = EMPTY_AFTER_COMPOSITION_NOTE
            body = composed

        message_metadata = dict(metadata or {})
        message_metadata.pop("ad1305_convergence", None)
        if substantive_body is not None:
            rebased_evidence = capture_convergence_evidence(body, substantive_body)
            if rebased_evidence is None:
                raise ValueError("chat_thread_convergence_evidence_unmappable")
            message_metadata["ad1305_convergence"] = asdict(rebased_evidence)
        try:
            metadata_json = json.dumps(
                message_metadata,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            raise ValueError("chat_thread_message_invalid") from exc

        from probos.admission.seam import check_at  # AD-1346 M3e4d3 (D299): imported here, as compose_bypass_reply is above
        from probos.admission.taxonomy import EFFECT_STORE_WRITE

        inserted = False
        check_at(self._admission, effect=EFFECT_STORE_WRITE, presented_id=author_id)  # AD-1346 M3e4d3 (D299): the message's store-write check, in shadow, before the transaction; it blocks nothing
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                thread = conn.execute(
                    "SELECT id FROM chat_threads WHERE id = ?",
                    (thread_id,),
                ).fetchone()
                if thread is None:
                    conn.execute("COMMIT")
                    return None
                existing = conn.execute(
                    "SELECT * FROM chat_thread_messages WHERE id = ?",
                    (message_id,),
                ).fetchone()
                if existing is not None:
                    current = _row_to_message(existing)
                    exact = (
                        current.id == message_id
                        and current.thread_id == thread_id
                        and current.author_id == author_id
                        and current.role == role
                        and current.body == body
                        and type(current.created_at) is float
                        and current.created_at == timestamp
                        and _crew_session_json_equal(
                            current.metadata,
                            message_metadata,
                        )
                    )
                    if not exact:
                        raise ValueError("chat_thread_message_conflict")
                    conn.execute("COMMIT")
                    return current
                conn.execute(
                    "INSERT INTO chat_thread_messages "
                    "(id, thread_id, author_id, role, body, created_at, metadata) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (
                        message_id,
                        thread_id,
                        author_id,
                        role,
                        body,
                        timestamp,
                        metadata_json,
                    ),
                )
                conn.execute(
                    "UPDATE chat_threads SET last_active_at = "
                    "CASE WHEN last_active_at < ? THEN ? ELSE last_active_at END "
                    "WHERE id = ?",
                    (timestamp, timestamp, thread_id),
                )
                conn.execute("COMMIT")
                inserted = True
            except BaseException:
                conn.execute("ROLLBACK")
                raise
        message = ChatThreadMessage(
            id=message_id,
            thread_id=thread_id,
            author_id=author_id,
            role=role,
            body=body,
            created_at=timestamp,
            metadata=message_metadata,
        )
        if inserted:
            self._notify_message_committed(message)
        return message

    def list_messages(
        self,
        thread_id: str,
        *,
        limit: int = 200,
        before: float | None = None,
        newest: bool = False,
    ) -> list[ChatThreadMessage]:
        clauses = ["thread_id = ?"]
        params: list = [thread_id]
        if before is not None:
            clauses.append("created_at < ?")
            params.append(before)
        where = " AND ".join(clauses)
        with _closing_connection(self._connect) as conn:
            if newest:
                # AD-1063: return the most-recent ``limit`` rows, sorted
                # chronologically (ASC) for display. A bare ``ORDER BY
                # created_at ASC LIMIT N`` returns the OLDEST N, which silently
                # truncates the most recent turns once a thread grows past
                # ``limit`` (the "chat history jumped back to this morning" bug:
                # a transcript past 200 messages showed only the opening 200).
                # Select the newest N first, then re-sort ASC for the UI. The
                # default (newest=False) keeps the OLDEST-N contract that the
                # AD-914 fan-out tail-slice + AD-794 first-message auto-name rely
                # on — do not change it globally.
                rows = conn.execute(
                    f"SELECT * FROM (SELECT * FROM chat_thread_messages "
                    f"WHERE {where} ORDER BY created_at DESC LIMIT ?) "
                    "ORDER BY created_at ASC",
                    (*params, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT * FROM chat_thread_messages WHERE {where} "
                    "ORDER BY created_at ASC LIMIT ?",
                    (*params, limit),
                ).fetchall()
        return [_row_to_message(r) for r in rows]

    def messages_after(self, thread_id: str, after: int, *, role: str, through: str) -> list[ChatThreadMessage]:
        """BF-1028 S2 (#1963): the messages of ``role`` stored after row ``after``, up to and including message ``through``.

        In the order they were stored; none if that message is gone. ``after`` is ``metadata.meeting_started_after`` of a
        running call. No date is read here, so a clock that was set back moves no message and leaves none out. Every one
        between the two is returned: a limit here would count work items too.
        """
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                "SELECT * FROM chat_thread_messages WHERE thread_id = ? "
                "AND rowid <= (SELECT rowid FROM chat_thread_messages WHERE id = ?) "
                "AND role = ? AND rowid > ? ORDER BY rowid",
                (thread_id, through, role, after),
            ).fetchall()
        return [_row_to_message(r) for r in rows]

    def count_messages(self, thread_id: str, *, role: str) -> int:
        """BF-1023 (#1956): how many messages of ``role`` the thread holds; 0 for a thread that does not exist.

        Messages are only added, and they are removed only together with their thread, in one transaction. So in a
        thread that exists a larger count means a new message, whatever the clock says and however many rows of other
        authors came after it.
        """
        with _closing_connection(self._connect) as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM chat_thread_messages WHERE thread_id = ? AND role = ?",
                (thread_id, role),
            ).fetchone()
        return int(row["n"])

    # AD-792: search + recents helpers for the sidebar.

    def search_threads(self, query: str, *, limit: int = 50) -> list[ChatThread]:
        """Case-insensitive LIKE search over thread title.

        v1 keeps it simple; AD-791b adds an FTS5 index covering both
        titles and message bodies. Empty query returns no rows so the
        UI can keep the input live without flooding the list.
        """
        q = query.strip()
        if not q:
            return []
        pat = f"%{q}%"
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                "SELECT * FROM chat_threads WHERE title LIKE ? COLLATE NOCASE "
                "ORDER BY pinned DESC, last_active_at DESC LIMIT ?",
                (pat, max(1, min(limit, 200))),
            ).fetchall()
        return [_row_to_thread(r) for r in rows]

    def recents(self, *, limit: int = 20) -> list[ChatThread]:
        """Most-recently active non-archived threads, regardless of pin
        state. Used by the sidebar's "Recents" group below the pins.
        """
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                "SELECT * FROM chat_threads WHERE archived = 0 "
                "ORDER BY last_active_at DESC LIMIT ?",
                (max(1, min(limit, 200)),),
            ).fetchall()
        return [_row_to_thread(r) for r in rows]

    def threads_for_participant(
        self, agent_ids: Iterable[str], *, limit: int = 8
    ) -> list[ChatThread]:
        """AD-986b: non-archived threads where ANY of ``agent_ids`` is a
        participant, most-recently-active first.

        Sovereign scope for transcript-grounded recall — an agent may only
        consult transcripts of rooms it took part in. ``agent_ids`` is the set
        of the agent's OWN identifiers (id / sovereign_id); membership is the
        same id space stored in ``participants``. Bounded: scans a recent window
        and returns at most ``limit`` matches.
        """
        ids = {a for a in (agent_ids or ()) if a}
        if not ids:
            return []
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                "SELECT * FROM chat_threads WHERE archived = 0 "
                "ORDER BY last_active_at DESC LIMIT ?",
                (200,),
            ).fetchall()
        out: list[ChatThread] = []
        for r in rows:
            t = _row_to_thread(r)
            if set(t.participants) & ids:
                out.append(t)
                if len(out) >= max(1, limit):
                    break
        return out



# ──────────────────────────────────────────────────────────────────────────
# AD-793 (Wave 196): Project substrate.
# ──────────────────────────────────────────────────────────────────────────


@dataclass
class Project:
    """AD-793: long-lived context group owning N chat threads + pinned files.

    The ``description`` is the project's defining contribution: a plain-
    prose "what this project is about" written by the Captain that
    injects as a system-message preamble on every chat turn inside
    threads belonging to the project (see ``routers/agents.py`` AD-793
    block — order is ``visual → project → recall → user``).
    """

    id: str
    name: str
    created_at: float
    last_active_at: float
    description: str = ""
    pinned_attachment_ids: list[str] = field(default_factory=list)
    archived: bool = False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "pinned_attachment_ids": list(self.pinned_attachment_ids),
            "archived": self.archived,
            "created_at": self.created_at,
            "last_active_at": self.last_active_at,
        }


class ProjectStore:
    """SQLite-backed Project store. Decoupled from ``ChatThreadStore``
    but shares the same db_path so cascade/unparent operations can
    touch chat_threads in the same database file via a single
    connection.

    Synchronous API — callers from async code should wrap in
    ``loop.run_in_executor`` per the substrate-store convention.
    """

    def __init__(
        self,
        db_path: Path,
        *,
        clock: Callable[[], float] = time.time,
        id_factory: Callable[[], str] = lambda: uuid.uuid4().hex,
    ) -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._id_factory = id_factory
        # Schema is shipped in ChatThreadStore's _SCHEMA; running it
        # again is idempotent (CREATE TABLE IF NOT EXISTS) and means
        # ProjectStore is self-sufficient even if instantiated before
        # ChatThreadStore in tests.
        with _closing_connection(self._connect) as conn:
            conn.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path), isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    # ---------- CRUD ----------

    def create_project(
        self,
        *,
        name: str,
        description: str = "",
        pinned_attachment_ids: list[str] | None = None,
    ) -> Project:
        project_id = self._id_factory()
        now = self._clock()
        pins = list(pinned_attachment_ids or [])
        with _closing_connection(self._connect) as conn:
            conn.execute(
                "INSERT INTO projects (id, name, description, "
                "pinned_attachment_ids, archived, created_at, "
                "last_active_at) VALUES (?,?,?,?,?,?,?)",
                (
                    project_id,
                    name,
                    description,
                    json.dumps(pins),
                    0,
                    now,
                    now,  # last_active_at == created_at at creation (spec)
                ),
            )
        return Project(
            id=project_id,
            name=name,
            description=description,
            pinned_attachment_ids=pins,
            archived=False,
            created_at=now,
            last_active_at=now,
        )

    def get_project(self, project_id: str) -> Project | None:
        with _closing_connection(self._connect) as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE id = ?", (project_id,)
            ).fetchone()
        return _row_to_project(row) if row else None

    def list_projects(
        self, *, include_archived: bool = False, limit: int = 100
    ) -> list[Project]:
        clauses: list[str] = []
        params: list = []
        if not include_archived:
            clauses.append("archived = 0")
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                f"SELECT * FROM projects {where} "
                "ORDER BY last_active_at DESC LIMIT ?",
                (*params, max(1, min(limit, 500))),
            ).fetchall()
        return [_row_to_project(r) for r in rows]

    def update_project(
        self,
        project_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        archived: bool | None = None,
    ) -> Project | None:
        sets: list[str] = []
        params: list = []
        for col, val in (
            ("name", name),
            ("description", description),
            ("archived", None if archived is None else int(archived)),
        ):
            if val is not None:
                sets.append(f"{col} = ?")
                params.append(val)
        if not sets:
            return self.get_project(project_id)
        params.append(project_id)
        with _closing_connection(self._connect) as conn:
            cur = conn.execute(
                f"UPDATE projects SET {', '.join(sets)} WHERE id = ?", params
            )
            if cur.rowcount == 0:
                return None
        return self.get_project(project_id)

    def delete_project(
        self, project_id: str, *, cascade: bool = False
    ) -> tuple[bool, int]:
        """Delete a project. Returns ``(deleted, affected_threads)``.

        Default (``cascade=False``): set ``project_id=NULL`` on contained
        threads (unparent), then delete the project row.

        ``cascade=True``: delete contained threads + their messages
        (matches ``ChatThreadStore.delete_thread`` cascade pattern),
        then delete the project row.

        Episodes / AD-541b anchors are preserved in BOTH paths — this
        store only touches the chat_threads + chat_thread_messages +
        projects tables.
        """
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                # Confirm the project exists first so we return a clean
                # (False, 0) when the row is already gone.
                row = conn.execute(
                    "SELECT id FROM projects WHERE id = ?", (project_id,)
                ).fetchone()
                if row is None:
                    conn.execute("COMMIT")
                    return False, 0

                if cascade:
                    thread_rows = conn.execute(
                        "SELECT id FROM chat_threads WHERE project_id = ?",
                        (project_id,),
                    ).fetchall()
                    affected = len(thread_rows)
                    for tr in thread_rows:
                        conn.execute(
                            "DELETE FROM chat_thread_messages "
                            "WHERE thread_id = ?",
                            (tr["id"],),
                        )
                    conn.execute(
                        "DELETE FROM chat_threads WHERE project_id = ?",
                        (project_id,),
                    )
                else:
                    cur = conn.execute(
                        "UPDATE chat_threads SET project_id = NULL "
                        "WHERE project_id = ?",
                        (project_id,),
                    )
                    affected = cur.rowcount

                conn.execute(
                    "DELETE FROM projects WHERE id = ?", (project_id,)
                )
                conn.execute("COMMIT")
                return True, affected
            except Exception:
                conn.execute("ROLLBACK")
                raise

    # ---------- Pin/unpin ----------

    def pin_attachment(
        self, project_id: str, attachment_id: str
    ) -> Project | None:
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT pinned_attachment_ids FROM projects WHERE id = ?",
                    (project_id,),
                ).fetchone()
                if row is None:
                    conn.execute("COMMIT")
                    return None
                try:
                    pins = json.loads(row["pinned_attachment_ids"]) or []
                except (json.JSONDecodeError, TypeError):
                    pins = []
                if attachment_id not in pins:
                    pins.append(attachment_id)
                    conn.execute(
                        "UPDATE projects SET pinned_attachment_ids = ? "
                        "WHERE id = ?",
                        (json.dumps(pins), project_id),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return self.get_project(project_id)

    def unpin_attachment(
        self, project_id: str, attachment_id: str
    ) -> Project | None:
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT pinned_attachment_ids FROM projects WHERE id = ?",
                    (project_id,),
                ).fetchone()
                if row is None:
                    conn.execute("COMMIT")
                    return None
                try:
                    pins = json.loads(row["pinned_attachment_ids"]) or []
                except (json.JSONDecodeError, TypeError):
                    pins = []
                if attachment_id in pins:
                    pins = [a for a in pins if a != attachment_id]
                    conn.execute(
                        "UPDATE projects SET pinned_attachment_ids = ? "
                        "WHERE id = ?",
                        (json.dumps(pins), project_id),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return self.get_project(project_id)

    # ---------- touch ----------

    def touch(self, project_id: str, *, now: float | None = None) -> None:
        """AD-793: bump ``last_active_at`` for a project.

        Called from the router-layer message-append handler in
        ``routers/threads.py`` so the threads substrate stays decoupled
        from the projects layer. Honest-degrade: missing row no-ops.
        """
        ts = now if now is not None else self._clock()
        with _closing_connection(self._connect) as conn:
            conn.execute(
                "UPDATE projects SET last_active_at = ? WHERE id = ?",
                (ts, project_id),
            )


def _row_to_project(row: sqlite3.Row) -> Project:
    try:
        pins = json.loads(row["pinned_attachment_ids"]) or []
    except (json.JSONDecodeError, TypeError):
        pins = []
    return Project(
        id=row["id"],
        name=row["name"],
        description=row["description"] or "",
        pinned_attachment_ids=list(pins),
        archived=bool(row["archived"]),
        created_at=row["created_at"],
        last_active_at=row["last_active_at"],
    )


def _row_to_thread(row: sqlite3.Row) -> ChatThread:
    # AD-791a: read the additive v2 columns defensively. ``PRAGMA
    # table_info``-driven migration guarantees they exist post-init,
    # but row access via column name fails with KeyError if a stale
    # connection was opened before migration ran in another process —
    # so we use ``row.keys()`` membership before indexing.
    keys = set(row.keys())
    preprompt = row["preprompt"] if "preprompt" in keys else None
    model = row["model"] if "model" in keys else None
    raw_meta = row["metadata"] if "metadata" in keys else None
    readable = True
    try:
        metadata = json.loads(raw_meta) if raw_meta else {}
    except (json.JSONDecodeError, TypeError):
        metadata, readable = {}, False
    return ChatThread(
        id=row["id"],
        title=row["title"],
        participants=json.loads(row["participants"]) if row["participants"] else [],
        project_id=row["project_id"],
        task_id=row["task_id"],
        pinned=bool(row["pinned"]),
        archived=bool(row["archived"]),
        personality_override=row["personality_override"],
        workspace_root=row["workspace_root"],
        created_at=row["created_at"],
        last_active_at=row["last_active_at"],
        preprompt=preprompt,
        model=model,
        metadata=metadata,
        metadata_readable=readable and type(metadata) is dict,
    )


def _migrate_v2(conn: sqlite3.Connection) -> None:
    """AD-791a: idempotently add v2 columns to chat_threads / chat_thread_messages.

    SQLite has no ``ALTER TABLE ... ADD COLUMN IF NOT EXISTS``, so we
    enumerate existing columns via ``PRAGMA table_info`` and only emit
    DDL for columns that are missing. Safe to call on every
    ``ChatThreadStore.__init__`` — first boot adds the columns, every
    subsequent boot is a no-op.

    Pattern absorbed from ``substrate/event_log.py`` lines 86-124
    (translated from ``aiosqlite`` async to sync ``sqlite3``).
    """
    threads_cols = {row[1] for row in conn.execute("PRAGMA table_info(chat_threads)")}
    messages_cols = {
        row[1] for row in conn.execute("PRAGMA table_info(chat_thread_messages)")
    }

    threads_additions = {
        "preprompt": "ALTER TABLE chat_threads ADD COLUMN preprompt TEXT",
        "model": "ALTER TABLE chat_threads ADD COLUMN model TEXT",
        "metadata": "ALTER TABLE chat_threads ADD COLUMN metadata TEXT",
    }
    for col, ddl in threads_additions.items():
        if col not in threads_cols:
            conn.execute(ddl)

    messages_additions = {
        "parent_message_id": (
            "ALTER TABLE chat_thread_messages ADD COLUMN parent_message_id TEXT"
        ),
        "branch_ordinal": (
            "ALTER TABLE chat_thread_messages ADD COLUMN branch_ordinal "
            "INTEGER NOT NULL DEFAULT 0"
        ),
        "score": (
            "ALTER TABLE chat_thread_messages ADD COLUMN score "
            "INTEGER NOT NULL DEFAULT 0"
        ),
        "interrupted": (
            "ALTER TABLE chat_thread_messages ADD COLUMN interrupted "
            "INTEGER NOT NULL DEFAULT 0"
        ),
    }
    for col, ddl in messages_additions.items():
        if col not in messages_cols:
            conn.execute(ddl)

    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_branch "
        "ON chat_thread_messages (thread_id, parent_message_id)"
    )


def _row_to_message(row: sqlite3.Row) -> ChatThreadMessage:
    try:
        meta = json.loads(row["metadata"]) if row["metadata"] else {}
    except (json.JSONDecodeError, TypeError):
        meta = {}
    return ChatThreadMessage(
        id=row["id"],
        thread_id=row["thread_id"],
        author_id=row["author_id"],
        role=row["role"],
        body=row["body"],
        created_at=row["created_at"],
        metadata=meta,
    )


def _row_to_tombstone(row: sqlite3.Row) -> ChatThreadTombstone:
    """AD-986d: hydrate a :class:`ChatThreadTombstone` from a tombstone row."""
    try:
        parts = json.loads(row["participants"]) if row["participants"] else []
    except (json.JSONDecodeError, TypeError):
        parts = []
    return ChatThreadTombstone(
        id=row["id"],
        title=row["title"],
        participants=list(parts) if isinstance(parts, list) else [],
        last_active_at=row["last_active_at"],
        purged_at=row["purged_at"],
    )
