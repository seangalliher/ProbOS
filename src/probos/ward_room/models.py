"""Ward Room data models — dataclasses, schema, and utility functions."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from probos.callsign_grammar import WORD_MENTION_PATTERN, find_mentions


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class WardRoomChannel:
    id: str
    name: str
    channel_type: str  # "ship" | "department" | "custom" | "dm"
    department: str     # For department channels, empty otherwise
    created_by: str     # agent_id of creator
    created_at: float
    archived: bool = False
    description: str = ""


@dataclass
class WardRoomThread:
    id: str
    channel_id: str
    author_id: str
    title: str
    body: str
    created_at: float
    last_activity: float
    pinned: bool = False
    locked: bool = False
    thread_mode: str = "discuss"  # AD-424: "inform" | "discuss" | "action"
    max_responders: int = 0       # AD-424: 0 = unlimited, >0 = cap
    reply_count: int = 0
    net_score: int = 0
    # ViewMeta denormalization (Aether pattern)
    author_callsign: str = ""
    channel_name: str = ""


@dataclass
class WardRoomPost:
    id: str
    thread_id: str
    parent_id: str | None  # None = direct reply to thread, str = nested reply
    author_id: str
    body: str
    created_at: float
    edited_at: float | None = None
    deleted: bool = False
    delete_reason: str = ""
    deleted_by: str = ""
    net_score: int = 0
    author_callsign: str = ""
    origin_ref: str | None = None  # AD-1443 (#2320): where its claim comes from; None: no source was given


@dataclass
class WardRoomEndorsement:
    id: str
    target_id: str        # thread_id or post_id
    target_type: str      # "thread" | "post"
    voter_id: str
    direction: str        # "up" | "down"
    created_at: float


@dataclass
class ChannelMembership:
    agent_id: str
    channel_id: str
    subscribed_at: float
    last_seen: float = 0.0
    notify: bool = True
    role: str = "member"  # "member" | "moderator"


@dataclass
class WardRoomCredibility:
    agent_id: str
    total_posts: int = 0
    total_endorsements: int = 0  # Net lifetime
    credibility_score: float = 0.5  # Rolling weighted [0, 1]
    restrictions: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# SQLite schema
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS channels (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    channel_type TEXT NOT NULL,
    department TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL,
    created_at REAL NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS threads (
    id TEXT PRIMARY KEY,
    channel_id TEXT NOT NULL,
    author_id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at REAL NOT NULL,
    last_activity REAL NOT NULL,
    pinned INTEGER NOT NULL DEFAULT 0,
    locked INTEGER NOT NULL DEFAULT 0,
    thread_mode TEXT NOT NULL DEFAULT 'discuss',
    max_responders INTEGER NOT NULL DEFAULT 0,
    reply_count INTEGER NOT NULL DEFAULT 0,
    net_score INTEGER NOT NULL DEFAULT 0,
    author_callsign TEXT NOT NULL DEFAULT '',
    channel_name TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (channel_id) REFERENCES channels(id)
);

CREATE TABLE IF NOT EXISTS posts (
    id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    parent_id TEXT,
    author_id TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at REAL NOT NULL,
    edited_at REAL,
    deleted INTEGER NOT NULL DEFAULT 0,
    delete_reason TEXT NOT NULL DEFAULT '',
    deleted_by TEXT NOT NULL DEFAULT '',
    net_score INTEGER NOT NULL DEFAULT 0,
    author_callsign TEXT NOT NULL DEFAULT '',
    origin_ref TEXT,
    FOREIGN KEY (thread_id) REFERENCES threads(id)
);

CREATE TABLE IF NOT EXISTS endorsements (
    id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL,
    target_type TEXT NOT NULL,
    voter_id TEXT NOT NULL,
    direction TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_endorsement_unique
    ON endorsements(target_id, voter_id);

CREATE TABLE IF NOT EXISTS memberships (
    agent_id TEXT NOT NULL,
    channel_id TEXT NOT NULL,
    subscribed_at REAL NOT NULL,
    last_seen REAL NOT NULL DEFAULT 0.0,
    notify INTEGER NOT NULL DEFAULT 1,
    role TEXT NOT NULL DEFAULT 'member',
    PRIMARY KEY (agent_id, channel_id)
);

CREATE TABLE IF NOT EXISTS credibility (
    agent_id TEXT PRIMARY KEY,
    total_posts INTEGER NOT NULL DEFAULT 0,
    total_endorsements INTEGER NOT NULL DEFAULT 0,
    credibility_score REAL NOT NULL DEFAULT 0.5,
    restrictions TEXT NOT NULL DEFAULT '[]'
);

-- BF-1180 (#2337): when the last retention pass completed. No row: none has, and the first waits for the Captain.
CREATE TABLE IF NOT EXISTS prune_state (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    last_completed_at REAL NOT NULL
);

-- BF-1180: one statement deletes a thread with its posts and their votes. All writers share one connection and its
-- commits, so three statements could be committed apart and leave half a thread.
CREATE TRIGGER IF NOT EXISTS threads_delete_takes_posts_and_votes BEFORE DELETE ON threads
BEGIN
    DELETE FROM endorsements
        WHERE target_id = OLD.id OR target_id IN (SELECT id FROM posts WHERE thread_id = OLD.id);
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

CREATE TABLE IF NOT EXISTS mod_actions (
    id TEXT PRIMARY KEY,
    channel_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    target_type TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT NOT NULL,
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
CREATE INDEX IF NOT EXISTS idx_posts_thread ON posts(thread_id);
CREATE INDEX IF NOT EXISTS idx_posts_author ON posts(author_id);
CREATE INDEX IF NOT EXISTS idx_mod_actions_channel ON mod_actions(channel_id);
-- AD-613: Composite indexes for Ward Room query patterns
CREATE INDEX IF NOT EXISTS idx_threads_channel_activity ON threads(channel_id, pinned, last_activity);
CREATE INDEX IF NOT EXISTS idx_posts_thread_created ON posts(thread_id, created_at);
"""


_MENTION_PATTERN = WORD_MENTION_PATTERN  # BF-1057 slice 2a (D2): the one grammar's @word pattern, under its public name


def extract_mentions(text: str, known_callsigns: Iterable[str] | None = None) -> list[str]:
    """Extract @callsign mentions from text, in the order they appear, each as written.

    BF-1057 (#2142, D1-D2): with ``known_callsigns`` (the callsign registry's callsigns), each ``@`` first tries those
    callsigns, longest first and ignoring case, and takes one only when a non-word character or the end of the text
    follows it: ``@O'Brien`` and ``@Number One`` name those callsigns, ``@Tucker's`` names Tucker, and ``@Tuckerman``
    does not. Where none matches, and with no ``known_callsigns``, ``@word`` is read (``@captain``, a name the registry
    does not know). Slice 2a: read by the one grammar, ``probos.callsign_grammar``.
    """
    return find_mentions(text, known_callsigns)
