"""AD-1382 (#1948): which orders somebody should look at again.

An order outlives the situation it was written for. ``config/standing_orders/order_reviews.yaml`` says for each ``## ``
section of the standing orders why it exists, who owns it and when it is next reviewed; a runtime directive carries the
same in its own fields. ``OrderReviews.findings`` compares both with the ship as it is now, in four kinds (``KINDS``):

- ``premise``: a file, a setting or an agent type that the order rests on does not exist;
- ``due``: its review date has come;
- ``flagged``: an agent says that its premise seems gone;
- ``missing``: nobody has written why it exists.

The list is computed at each read. After each full dream it is also compared with what was reported since the start, and
new findings raise one Bridge alert. Nothing here changes an order.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Awaitable, Callable, Collection, Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Protocol

import yaml

from probos.cognitive import standing_orders
from probos.directive_store import PERMANENT, DirectiveStatus, is_review

if TYPE_CHECKING:
    from probos.bridge_alerts import BridgeAlert
    from probos.directive_store import OrderFlag, RuntimeDirective

logger = logging.getLogger(__name__)

ROWS_FILE: Final = "order_reviews.yaml"
KINDS: Final = ("premise", "due", "flagged", "missing")
NOTHING: Final = "No order is due, flagged, without a reason or resting on something that is gone."
CAPTAIN: Final = "captain"

_PREMISE_KINDS: Final = ("file", "setting", "agent")
_SECTION: Final = re.compile(r"^## +(.+?) *$", re.MULTILINE)
_MIN_CHARS: Final = 12  # characters of a directive's text that name it


@dataclass(frozen=True)
class OrderRow:
    """Why one section exists, who owns it, when it is next reviewed, and what it rests on."""

    key: str
    why: str
    owner: str
    review: str
    premise: tuple[str, ...]


@dataclass(frozen=True)
class Finding:
    """One order to look at. ``kind`` is one of ``KINDS``. ``mark`` tells two findings of one order and kind apart when
    they are reported: the premise that is gone, or the flag's agent type and time."""

    key: str
    kind: str
    owner: str
    detail: str
    mark: str = ""


class OrderStore(Protocol):
    """The ``DirectiveStore`` methods that this list, the flag tool and the shell command call."""

    def all_directives(self, include_inactive: bool = False) -> list[RuntimeDirective]: ...

    def explain(self, directive_id: str, reason: str, review: str) -> RuntimeDirective | None: ...

    def add_flag(self, order_key: str, agent_type: str, why: str) -> None: ...

    def open_flags(self) -> list[OrderFlag]: ...

    def settle_flags(self, order_key: str) -> int: ...


class OrderAlerts(Protocol):
    """The ``BridgeAlertService`` method the check calls."""

    def check_order_reviews(self, lines: list[str]) -> list[BridgeAlert]: ...


def load_rows(orders_dir: Path) -> dict[str, OrderRow]:
    """The rows of ``ROWS_FILE`` by key (``<file>#<heading>``). A section's own values go before its file's."""
    document = yaml.safe_load((orders_dir / ROWS_FILE).read_text(encoding="utf-8"))
    rows: dict[str, OrderRow] = {}
    for name, entry in document["files"].items():
        for title, given in entry["sections"].items():
            own = {**entry, **(given if isinstance(given, dict) else {"why": given})}
            row = OrderRow(
                key=f"{name}#{title}",
                why=str(own["why"] or "").strip(),
                owner=str(own["owner"]),
                review=str(own["review"]),  # YAML reads an unquoted date as a date
                premise=tuple(own.get("premise", ())),
            )
            known = all(premise.partition(":")[0] in _PREMISE_KINDS for premise in row.premise)
            if not row.why or not is_review(row.review) or not known:
                raise ValueError(f"{ROWS_FILE}: {row.key} needs a reason, a review date and known premises")
            rows[row.key] = row
    return rows


def section_keys(orders_dir: Path) -> list[str]:
    """The key of each ``## `` section of the standing orders, file by file."""
    return [
        f"{name}.md#{title}"
        for name in standing_orders.standing_order_names(orders_dir)
        for title in _SECTION.findall((orders_dir / f"{name}.md").read_text(encoding="utf-8"))
    ]


def premise_holds(premise: str, *, root: Path, config: Any, agent_types: Collection[str]) -> bool:
    """Whether the thing ``premise`` names exists: ``file:<path>`` under ``root``, ``setting:<dotted path>`` or
    ``agent:<type>``."""
    kind, _, name = premise.partition(":")
    if kind == "file":
        return (root / name).exists()
    if kind == "agent":
        return name in agent_types
    node = config
    for part in name.split("."):
        if part not in getattr(type(node), "model_fields", {}):
            return False
        node = getattr(node, part)
    return True


def directive_key(directive: RuntimeDirective) -> str:
    """The key a directive has on the list."""
    return f"directive:{directive.id[:8]}"


def review_lines(findings: list[Finding]) -> list[str]:
    """The findings as text: a line of counts, then one line each."""
    if not findings:
        return [NOTHING]
    counts = ", ".join(f"{kind} {sum(finding.kind == kind for finding in findings)}" for kind in KINDS)
    return [
        f"Orders to look at: {len(findings)} ({counts}).",
        *(f"- {finding.kind}: {finding.key} (owner {finding.owner}): {finding.detail}" for finding in findings),
    ]


def _due(review: str, day: str) -> bool:
    return review != PERMANENT and review <= day


class OrderReviews:
    """The standing orders and the directives of one ship, as a list of what to look at."""

    def __init__(
        self,
        *,
        store: OrderStore,
        config: Any,
        agent_types: Callable[[], Collection[str]],
        alerts: OrderAlerts | None = None,
        deliver: Callable[[BridgeAlert], Awaitable[bool]] | None = None,
        orders_dir: Path | None = None,
        now: Callable[[], float] = time.time,
    ) -> None:
        self._store = store
        self._config = config
        self._agent_types = agent_types
        self._alerts = alerts
        self._deliver = deliver
        self._given_dir = orders_dir
        self._now = now
        self._told: set[tuple[str, str, str]] = set()
        self._ended = False

    def end(self) -> None:
        """From now on ``on_event`` does nothing: an event bus may hold the listener longer than the store is open."""
        self._ended = True

    @property
    def store(self) -> OrderStore:
        """The store of the directives and the flags."""
        return self._store

    def findings(self) -> list[Finding]:
        """Every order to look at, by kind and key. Reads the files, the config and the store."""
        rows, keys, found = self._orders()
        found += self._order_findings(rows, keys)
        directives = self._directives()
        found += self._directive_findings(directives)
        owners = {key: CAPTAIN for key in keys} | {key: row.owner for key, row in rows.items()}
        owners |= {directive_key(directive): directive.issued_by for directive in directives}
        found += [
            Finding(
                flag.order_key, "flagged", owners[flag.order_key], f"{flag.agent_type} says: {flag.why}",
                mark=f"{flag.agent_type} {flag.created_at}",
            )
            for flag in self._store.open_flags() if flag.order_key in owners
        ]
        return sorted(found, key=lambda finding: (KINDS.index(finding.kind), finding.key))

    def match(self, said: str, agent_type: str) -> list[tuple[str, str]]:
        """The orders ``said`` names, as (key, owner): a key, the heading of a section that ``agent_type`` reads, or at
        least ``_MIN_CHARS`` characters of a directive in force for it."""
        wanted = " ".join(said.split()).lstrip("# ").casefold()
        department = standing_orders.get_department(agent_type)
        own = {standing_orders.CONSTITUTION_FILENAME, "ship.md", f"{department}.md", f"{agent_type}.md"}
        rows, keys, _problems = self._orders()
        named: list[tuple[str, str]] = []
        for key in keys:
            name, _, title = key.partition("#")
            if name in own and wanted == title.casefold() or wanted == key.casefold():
                named.append((key, rows[key].owner if key in rows else CAPTAIN))
        # The rule of DirectiveStore.get_active_for_agent, which is not called: it writes the expiry of what has lapsed.
        for directive in self._directives():
            if directive.status != DirectiveStatus.ACTIVE or directive.target_agent_type not in ("*", agent_type):
                continue
            if directive.target_department not in (None, department):
                continue
            key = directive_key(directive)
            text = " ".join(directive.content.split()).casefold()
            if wanted == key or len(wanted) >= _MIN_CHARS and wanted in text:
                named.append((key, directive.issued_by))
        return named

    async def on_event(self, event: dict[str, Any]) -> None:
        """After a full dream: one Bridge alert when there is a finding that was not reported since the start."""
        if self._ended:
            return
        data = event.get("data") or {}
        if data.get("dream_type") != "full":
            return
        try:
            await self._report()
        except Exception:
            logger.warning("AD-1382: the orders were not checked after this dream; the next one checks again", exc_info=True)

    async def _report(self) -> None:
        findings = [finding for finding in self.findings() if finding.kind != "missing"]
        keys = {(finding.key, finding.kind, finding.mark) for finding in findings}
        if not keys - self._told:
            self._told = keys  # one that is gone from the list is reported when it comes back
            return
        logger.info("AD-1382: %d order(s) to look at; /orders review lists them", len(findings))
        if self._alerts is None or self._deliver is None:
            return
        for alert in self._alerts.check_order_reviews(review_lines(findings)):
            if await self._deliver(alert) is True:
                self._told = keys

    def _orders(self) -> tuple[dict[str, OrderRow], list[str], list[Finding]]:
        """The rows, the sections, and what kept the rows from being read."""
        orders_dir = self._orders_dir()
        keys = section_keys(orders_dir)
        try:
            return load_rows(orders_dir), keys, []
        except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as error:
            logger.warning("AD-1382: %s could not be read; no section shows a reason until it can", ROWS_FILE, exc_info=True)
            return {}, keys, [Finding(ROWS_FILE, "missing", CAPTAIN, f"it could not be read ({type(error).__name__})")]

    def _orders_dir(self) -> Path:
        return self._given_dir or standing_orders.standing_orders_dir()

    def _day(self) -> str:
        return date.fromtimestamp(self._now()).isoformat()

    def _gone(self, premises: Iterable[str]) -> list[str]:
        root, types = self._orders_dir().parents[1], self._agent_types()
        return [
            premise for premise in premises
            if not premise_holds(premise, root=root, config=self._config, agent_types=types)
        ]

    def _order_findings(self, rows: dict[str, OrderRow], keys: list[str]) -> list[Finding]:
        day = self._day()
        found: list[Finding] = []
        for key in keys:
            if key not in rows:
                found.append(Finding(key, "missing", CAPTAIN, f"it has no row in {ROWS_FILE}"))
                continue
            row = rows[key]
            for premise in self._gone(row.premise):
                detail = f"{premise} does not exist. It is there because: {row.why}"
                found.append(Finding(key, "premise", row.owner, detail, mark=premise))
            if _due(row.review, day):
                found.append(Finding(key, "due", row.owner, f"review was set for {row.review}. It is there because: {row.why}"))
        for key in sorted(set(rows) - set(keys)):
            found.append(Finding(key, "premise", rows[key].owner, "its section is not in the file any more"))
        return found

    def _directives(self) -> list[RuntimeDirective]:
        """The directives in force or waiting for approval."""
        now = self._now()
        held: list[RuntimeDirective] = []
        for directive in self._store.all_directives():
            if directive.expires_at is not None and directive.expires_at <= now:
                continue
            held.append(directive)
        return held

    def _directive_findings(self, directives: list[RuntimeDirective]) -> list[Finding]:
        day = self._day()
        found: list[Finding] = []
        for directive in directives:
            key, owner, target = directive_key(directive), directive.issued_by, directive.target_agent_type
            text = f"It says: {directive.content}"
            if target != "*" and self._gone([f"agent:{target}"]):
                found.append(Finding(key, "premise", owner, f"agent type {target} does not exist. {text}"))
            if directive.review and _due(directive.review, day):
                found.append(Finding(key, "due", owner, f"review was set for {directive.review}. {text}"))
            if not directive.reason or not (directive.review or directive.expires_at):
                found.append(Finding(key, "missing", owner, f"it has no reason or no review date. {text}"))
        return found
