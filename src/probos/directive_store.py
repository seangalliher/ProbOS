"""AD-386: Runtime Directive Overlays — evolvable chain-of-command instructions."""

from __future__ import annotations

import json
import re
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum
from typing import Any

from probos.crew_profile import Rank


class DirectiveType(str, Enum):
    CAPTAIN_ORDER = "captain_order"          # Human Captain → any agent
    CHIEF_DIRECTIVE = "chief_directive"      # Department chief → subordinates
    COUNSELOR_GUIDANCE = "counselor_guidance" # Bridge officer → any agent (advisory)
    LEARNED_LESSON = "learned_lesson"        # Self → self (via dream/self-mod)
    PEER_SUGGESTION = "peer_suggestion"      # Peer → peer (must be accepted)


class DirectiveStatus(str, Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
    SUPERSEDED = "superseded"
    PENDING_APPROVAL = "pending_approval"   # For learned_lesson from low-trust agents


@dataclass
class RuntimeDirective:
    """A runtime instruction overlay issued through the chain of command."""
    id: str                              # uuid
    target_agent_type: str               # e.g., "builder", "diagnostician", "*" for broadcast
    target_department: str | None        # scope limiter — "engineering", "medical", None=any
    directive_type: DirectiveType
    content: str                         # the actual instruction text (natural language)
    issued_by: str                       # agent_type or "captain" (human)
    issued_by_department: str | None
    authority: float                     # trust score of issuer at time of issuance
    priority: int = 3                    # 1-5, higher priority applied later (overrides)
    status: DirectiveStatus = DirectiveStatus.ACTIVE
    created_at: float = field(default_factory=time.time)
    expires_at: float | None = None      # None = permanent until revoked
    revoked_by: str | None = None
    revoked_at: float | None = None
    reason: str = ""                     # AD-1382: why it was issued; "" = nobody has said
    review: str = ""                     # AD-1382: YYYY-MM-DD or "permanent"; "" = nobody has said

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "target_agent_type": self.target_agent_type,
            "target_department": self.target_department,
            "directive_type": self.directive_type.value,
            "content": self.content,
            "issued_by": self.issued_by,
            "issued_by_department": self.issued_by_department,
            "authority": self.authority,
            "priority": self.priority,
            "status": self.status.value,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "revoked_by": self.revoked_by,
            "revoked_at": self.revoked_at,
            "reason": self.reason,
            "review": self.review,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> RuntimeDirective:
        return cls(
            id=d["id"],
            target_agent_type=d["target_agent_type"],
            target_department=d.get("target_department"),
            directive_type=DirectiveType(d["directive_type"]),
            content=d["content"],
            issued_by=d["issued_by"],
            issued_by_department=d.get("issued_by_department"),
            authority=d.get("authority", 1.0),
            priority=d.get("priority", 3),
            status=DirectiveStatus(d.get("status", "active")),
            created_at=d.get("created_at", 0.0),
            expires_at=d.get("expires_at"),
            revoked_by=d.get("revoked_by"),
            revoked_at=d.get("revoked_at"),
            reason=d.get("reason", ""),
            review=d.get("review", ""),
        )


#: AD-1382 (#1948): the review value of an order that somebody chose to keep without a date.
PERMANENT = "permanent"

_DIRECTIVE_ID = re.compile(r"[0-9a-fA-F-]{8,36}")  # AD-1382: a directive's id, or at least its first eight characters


def is_review(value: object) -> bool:
    """AD-1382: whether ``value`` is ``PERMANENT`` or a date written YYYY-MM-DD."""
    if type(value) is not str:
        return False
    if value == PERMANENT:
        return True
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def review_after(days: int) -> str:
    """AD-1382: the review date ``days`` from today, for a directive that code issues."""
    return (date.today() + timedelta(days=days)).isoformat()


@dataclass(frozen=True)
class OrderFlag:
    """AD-1382: an agent says that an order's premise seems gone. It has no effect on the order."""

    order_key: str
    agent_type: str
    why: str
    created_at: float


def authorize_directive(
    issuer_type: str,
    issuer_department: str | None,
    issuer_rank: Rank,
    target_agent_type: str,
    target_department: str | None,
    directive_type: DirectiveType,
) -> tuple[bool, str]:
    """Check if the issuer is authorized to create this directive.

    Returns (authorized: bool, reason: str).

    Authorization rules:
    - captain_order: issuer_type must be "captain" (human). Always authorized.
    - counselor_guidance: issuer_type must be "counselor" or "architect" (bridge officers). Any target.
    - chief_directive: issuer must be COMMANDER+ rank AND same department as target. Cannot target "*".
    - learned_lesson: issuer_type must equal target_agent_type (self only).
      Rank >= LIEUTENANT: auto-approved (status=ACTIVE).
      Rank < LIEUTENANT (ENSIGN): created with status=PENDING_APPROVAL.
    - peer_suggestion: issuer_rank must be >= LIEUTENANT. Any target.
      Created with status=PENDING_APPROVAL (target must accept).
    """
    if directive_type == DirectiveType.CAPTAIN_ORDER:
        if issuer_type != "captain":
            return False, "Only the Captain can issue captain_order directives"
        return True, "Captain authority"

    if directive_type == DirectiveType.COUNSELOR_GUIDANCE:
        if issuer_type not in ("counselor", "architect"):
            return False, "Only bridge officers (counselor, architect) can issue counselor_guidance"
        return True, "Bridge officer authority"

    if directive_type == DirectiveType.CHIEF_DIRECTIVE:
        if issuer_rank.value not in (Rank.COMMANDER.value, Rank.SENIOR.value):
            return False, f"Chief directives require COMMANDER+ rank, issuer is {issuer_rank.value}"
        if target_agent_type == "*":
            return False, "Chief directives cannot target all agents (*)"
        if issuer_department != target_department and target_department is not None:
            return False, f"Chief can only direct subordinates in own department ({issuer_department}), not {target_department}"
        return True, f"Chief authority in {issuer_department}"

    if directive_type == DirectiveType.LEARNED_LESSON:
        if issuer_type != target_agent_type:
            return False, "Learned lessons can only target self"
        return True, "Self-directed learning"

    if directive_type == DirectiveType.PEER_SUGGESTION:
        if issuer_rank.value not in (Rank.LIEUTENANT.value, Rank.COMMANDER.value, Rank.SENIOR.value):
            return False, f"Peer suggestions require LIEUTENANT+ rank, issuer is {issuer_rank.value}"
        return True, "Peer collaboration"

    return False, f"Unknown directive type: {directive_type}"


class DirectiveStore:
    """SQLite-backed persistent store for runtime directives."""

    def __init__(self, db_path: str = "data/directives.db") -> None:
        self._db_path = db_path
        self._conn = sqlite3.connect(self._db_path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS directives ("
            "  id TEXT PRIMARY KEY,"
            "  data TEXT NOT NULL,"
            "  target_agent_type TEXT,"
            "  target_department TEXT,"
            "  status TEXT,"
            "  created_at REAL"
            ")"
        )
        self._conn.execute(  # AD-1382: one flag for each order and agent type
            "CREATE TABLE IF NOT EXISTS order_flags ("
            "  order_key TEXT NOT NULL,"
            "  agent_type TEXT NOT NULL,"
            "  why TEXT NOT NULL,"
            "  created_at REAL NOT NULL,"
            "  settled_at REAL,"
            "  PRIMARY KEY (order_key, agent_type)"
            ")"
        )
        self._conn.commit()

    def close(self) -> None:
        """Close the SQLite connection."""
        self._conn.close()

    def add(self, directive: RuntimeDirective) -> None:
        """Persist a new directive."""
        self._conn.execute(
            "INSERT OR REPLACE INTO directives (id, data, target_agent_type, target_department, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (directive.id, json.dumps(directive.to_dict()), directive.target_agent_type,
             directive.target_department, directive.status.value, directive.created_at),
        )
        self._conn.commit()

    def revoke(self, directive_id: str, revoked_by: str) -> bool:
        """Revoke a directive. Returns True if found and revoked."""
        row = self._conn.execute("SELECT data FROM directives WHERE id = ?", (directive_id,)).fetchone()
        if not row:
            # Try prefix match (short ID)
            row = self._conn.execute(
                "SELECT data FROM directives WHERE id LIKE ?", (directive_id + "%",)
            ).fetchone()
        if not row:
            return False
        directive = RuntimeDirective.from_dict(json.loads(row[0]))
        directive.status = DirectiveStatus.REVOKED
        directive.revoked_by = revoked_by
        directive.revoked_at = time.time()
        self.add(directive)  # re-persist with updated status
        return True

    def amend(self, directive_id: str, new_content: str, amended_by: str) -> RuntimeDirective | None:
        """Amend (FRAGO) — replace the content of an existing directive in place.

        Returns the amended directive, or None if not found or not active.
        """
        row = self._conn.execute("SELECT data FROM directives WHERE id = ?", (directive_id,)).fetchone()
        if not row:
            # Try prefix match (short ID)
            row = self._conn.execute(
                "SELECT data FROM directives WHERE id LIKE ?", (directive_id + "%",)
            ).fetchone()
        if not row:
            return None
        directive = RuntimeDirective.from_dict(json.loads(row[0]))
        if directive.status not in (DirectiveStatus.ACTIVE, DirectiveStatus.PENDING_APPROVAL):
            return None
        directive.content = new_content
        self.add(directive)
        return directive

    def get(self, directive_id: str) -> RuntimeDirective | None:
        """Look up a directive by full or prefix ID."""
        row = self._conn.execute("SELECT data FROM directives WHERE id = ?", (directive_id,)).fetchone()
        if not row:
            row = self._conn.execute(
                "SELECT data FROM directives WHERE id LIKE ?", (directive_id + "%",)
            ).fetchone()
        if not row:
            return None
        return RuntimeDirective.from_dict(json.loads(row[0]))

    def explain(self, directive_id: str, reason: str, review: str) -> RuntimeDirective | None:
        """AD-1382: record why a directive exists and when it is next reviewed. Its content and status stay.

        ``ValueError`` for an empty ``reason`` or a ``review`` that ``is_review`` refuses. None, and nothing written,
        when ``directive_id`` is not the id of one directive or its first eight characters or more, or when that
        directive is neither active nor pending.
        """
        if not reason.strip() or not is_review(review):
            raise ValueError("directive_reason_invalid")
        if not _DIRECTIVE_ID.fullmatch(directive_id):
            return None
        rows = self._conn.execute(
            "SELECT data FROM directives WHERE substr(id, 1, ?) = ? LIMIT 2", (len(directive_id), directive_id),
        ).fetchall()
        if len(rows) != 1:
            return None
        directive = RuntimeDirective.from_dict(json.loads(rows[0][0]))
        if directive.status not in (DirectiveStatus.ACTIVE, DirectiveStatus.PENDING_APPROVAL):
            return None
        directive.reason = reason.strip()
        directive.review = review
        self.add(directive)
        return directive

    def add_flag(self, order_key: str, agent_type: str, why: str) -> None:
        """AD-1382: record that ``agent_type`` questions an order. While its flag is open, another one replaces the words
        and keeps the time. After the flag was settled, the next one is a new flag."""
        self._conn.execute(
            "INSERT INTO order_flags (order_key, agent_type, why, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (order_key, agent_type) DO UPDATE SET why = excluded.why, settled_at = NULL, "
            "created_at = CASE WHEN settled_at IS NULL THEN created_at ELSE excluded.created_at END",
            (order_key, agent_type, why, time.time()),
        )
        self._conn.commit()

    def open_flags(self) -> list[OrderFlag]:
        """AD-1382: the flags that nobody has settled, oldest first."""
        rows = self._conn.execute(
            "SELECT order_key, agent_type, why, created_at FROM order_flags WHERE settled_at IS NULL ORDER BY created_at"
        ).fetchall()
        return [OrderFlag(*row) for row in rows]

    def settle_flags(self, order_key: str) -> int:
        """AD-1382: mark an order's open flags as looked at, and return how many there were. The rows stay."""
        settled = self._conn.execute(
            "UPDATE order_flags SET settled_at = ? WHERE order_key = ? AND settled_at IS NULL",
            (time.time(), order_key),
        )
        self._conn.commit()
        return settled.rowcount

    def approve(self, directive_id: str) -> bool:
        """Approve a pending directive. Returns True if found and approved."""
        row = self._conn.execute("SELECT data FROM directives WHERE id = ?", (directive_id,)).fetchone()
        if not row:
            return False
        directive = RuntimeDirective.from_dict(json.loads(row[0]))
        if directive.status != DirectiveStatus.PENDING_APPROVAL:
            return False
        directive.status = DirectiveStatus.ACTIVE
        self.add(directive)
        return True

    def get_active_for_agent(self, agent_type: str, department: str | None = None) -> list[RuntimeDirective]:
        """Get all active directives applicable to an agent.

        Matches directives where:
        - status = "active"
        - not expired (expires_at is None or > now)
        - target_agent_type matches agent_type OR is "*"
        - target_department matches department OR is None

        Returns sorted by priority (ascending, so highest priority is last/overrides).
        """
        now = time.time()
        rows = self._conn.execute(
            "SELECT data FROM directives WHERE status = 'active'"
        ).fetchall()
        results: list[RuntimeDirective] = []
        for (data_json,) in rows:
            d = RuntimeDirective.from_dict(json.loads(data_json))
            # Check expiry
            if d.expires_at is not None and d.expires_at <= now:
                # Auto-expire
                d.status = DirectiveStatus.EXPIRED
                self.add(d)
                continue
            # Check target match
            if d.target_agent_type != "*" and d.target_agent_type != agent_type:
                continue
            if d.target_department is not None and d.target_department != department:
                continue
            results.append(d)
        results.sort(key=lambda x: x.priority)
        return results

    def all_directives(self, include_inactive: bool = False) -> list[RuntimeDirective]:
        """Return all directives, optionally including inactive ones."""
        if include_inactive:
            rows = self._conn.execute("SELECT data FROM directives ORDER BY created_at DESC").fetchall()
        else:
            rows = self._conn.execute(
                "SELECT data FROM directives WHERE status IN ('active', 'pending_approval') ORDER BY created_at DESC"
            ).fetchall()
        return [RuntimeDirective.from_dict(json.loads(row[0])) for row in rows]

    def list_directives_bounded(
        self,
        *,
        include_inactive: bool = False,
        limit: int,
    ) -> list[RuntimeDirective]:
        """Return at most ``limit + 1`` directives as an overflow sentinel."""
        if type(limit) is not int or limit < 1:
            raise ValueError("directive_list_limit_invalid")
        if include_inactive:
            rows = self._conn.execute(
                "SELECT data FROM directives ORDER BY created_at DESC LIMIT ?",
                (limit + 1,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT data FROM directives WHERE status IN ('active', 'pending_approval') "
                "ORDER BY created_at DESC LIMIT ?",
                (limit + 1,),
            ).fetchall()
        return [RuntimeDirective.from_dict(json.loads(row[0])) for row in rows]

    def create_directive(
        self,
        *,
        issuer_type: str,
        issuer_department: str | None,
        issuer_rank: Rank,
        target_agent_type: str,
        target_department: str | None,
        directive_type: DirectiveType,
        content: str,
        authority: float = 1.0,
        priority: int = 3,
        expires_at: float | None = None,
        reason: str = "",
        review: str = "",
    ) -> tuple[RuntimeDirective | None, str]:
        """Authorize and create a directive in one step.

        Returns (directive, reason). directive is None if authorization failed.
        For learned_lesson from ENSIGN rank: creates with PENDING_APPROVAL status.
        For peer_suggestion: creates with PENDING_APPROVAL status.
        """
        why = reason  # AD-1382: the caller's; the name below is the answer of the authorization
        authorized, reason = authorize_directive(
            issuer_type, issuer_department, issuer_rank,
            target_agent_type, target_department, directive_type,
        )
        if not authorized:
            return None, reason

        # Check for duplicate — same content, target, and type already active
        existing = self._conn.execute(
            "SELECT data FROM directives WHERE status IN ('active', 'pending_approval')"
        ).fetchall()
        for (data_json,) in existing:
            d = RuntimeDirective.from_dict(json.loads(data_json))
            if (d.content == content
                    and d.target_agent_type == target_agent_type
                    and d.directive_type == directive_type):
                return None, f"Duplicate — this order is already in effect (ID: {d.id[:8]})"

        # Determine initial status
        status = DirectiveStatus.ACTIVE
        if directive_type == DirectiveType.PEER_SUGGESTION:
            status = DirectiveStatus.PENDING_APPROVAL
        elif directive_type == DirectiveType.LEARNED_LESSON:
            if issuer_rank == Rank.ENSIGN:
                status = DirectiveStatus.PENDING_APPROVAL

        directive = RuntimeDirective(
            id=str(uuid.uuid4()),
            target_agent_type=target_agent_type,
            target_department=target_department,
            directive_type=directive_type,
            content=content,
            issued_by=issuer_type,
            issued_by_department=issuer_department,
            authority=authority,
            priority=priority,
            status=status,
            expires_at=expires_at,
            reason=why,
            review=review,
        )
        self.add(directive)
        return directive, reason
