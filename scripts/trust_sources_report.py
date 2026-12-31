r"""AD-1441 (#2342): how many outcomes each source gave each agent, counted from the trust history.

    python scripts/trust_sources_report.py --data FOLDER [--days N]

FOLDER is the vessel's data folder: %LOCALAPPDATA%\ProbOS\data on Windows. The data folder of the repository is a decoy.

One store is read, trust.db, and in it the ``outcome`` rows of ``trust_history`` (AD-1439). For each agent and source:
how many successes and what they added to alpha, how many failures and what they added to beta (weight times dampening),
and how many failures the hard floor refused, which moved nothing. An agent id can be a device's or a peer ship's. No
reference, no verifier and no text is read.

The ship may be running or stopped, but do not run this while it starts or stops. A running ship writes its newest
outcomes with its next save, so the last minute may be missing. The period is wall time: a stop of the ship counts as
time.

No table, no row and no setting of the store is changed, and no new file is made while the ship is stopped or running
normally. For a running ship SQLite may refresh its index in trust.db-shm, as it does for every reader.

Exit status: 0 with a report; 1 when the store has no trust history yet; 2 when the store cannot be read, is a link, or
an argument is refused.
"""

from __future__ import annotations

import argparse
import contextlib
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

STORE = "trust.db"
DEFAULT_DAYS = 7.0
MAX_DAYS = 3650.0
ALL_AGENTS = "(all)"
_SECONDS_IN_A_DAY = 86_400
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)

_KNOWN = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'trust_history'"
_COUNTS = """
SELECT agent_id, source,
       SUM(success IS 1 AND floor_hit = 0),
       SUM(CASE WHEN success = 1 AND floor_hit = 0 THEN weight * dampening ELSE 0.0 END),
       SUM(success IS 0 AND floor_hit = 0),
       SUM(CASE WHEN success = 0 AND floor_hit = 0 THEN weight * dampening ELSE 0.0 END),
       SUM(floor_hit)
FROM trust_history
WHERE kind = 'outcome' AND at >= ?
GROUP BY agent_id, source
ORDER BY agent_id, source
"""


@dataclass(frozen=True, slots=True)
class SourceCount:
    """What one source gave one agent in the period."""

    agent_id: str
    source: str
    successes: int
    alpha_added: float
    failures: int
    beta_added: float
    refused: int


def store_uri(store: Path) -> str:
    """The SQLite address that reads ``store`` and changes no table, no row and no setting of it.

    A reader of a WAL store may make its ``-wal`` and ``-shm`` files when they are absent (BF-906). ``immutable=1``
    prevents that, and is safe only while nobody writes. A ship that has started has a ``-wal`` file, so it is used
    without one. With one, SQLite may refresh its index in the ``-shm`` file, as it does for every reader. The files are
    looked for before SQLite opens the store, so the address does not hold while the ship starts or stops.

    Raises ``FileNotFoundError`` for a ``-wal`` file without its ``-shm`` file (half a copy), and ``OSError`` for a
    link: SQLite puts these files beside the link's target on Linux and beside the link on Windows.
    """
    if store.is_symlink():
        raise OSError(f"{store.name} is a link, and its -wal file can be beside either name")
    address = store.absolute().as_uri()
    wal, shm = (store.with_name(store.name + ending) for ending in ("-wal", "-shm"))
    if not wal.exists():
        return f"{address}?mode=ro&immutable=1"
    if not shm.exists():
        raise FileNotFoundError(f"{shm.name} is not beside {wal.name}: copy the three files together")
    return f"{address}?mode=ro"


def read_counts(store: Path, since: float) -> tuple[float | None, list[SourceCount]] | None:
    """The time of the oldest row and the counts from ``since`` on; ``None`` when there is no trust history yet."""
    with contextlib.closing(sqlite3.connect(store_uri(store), uri=True)) as connection:
        known = connection.execute(_KNOWN).fetchone()
        if known is None:
            return None
        oldest = connection.execute("SELECT MIN(at) FROM trust_history").fetchone()[0]
        rows = connection.execute(_COUNTS, (since,)).fetchall()
    return oldest, [SourceCount(*row) for row in rows]


def totals(counts: list[SourceCount]) -> list[SourceCount]:
    """The same counts over all agents, one for each source."""
    by_source: dict[str, SourceCount] = {}
    for count in counts:
        held = by_source.get(count.source, SourceCount(ALL_AGENTS, count.source, 0, 0.0, 0, 0.0, 0))
        by_source[count.source] = SourceCount(
            agent_id=ALL_AGENTS,
            source=count.source,
            successes=held.successes + count.successes,
            alpha_added=held.alpha_added + count.alpha_added,
            failures=held.failures + count.failures,
            beta_added=held.beta_added + count.beta_added,
            refused=held.refused + count.refused,
        )
    return [by_source[source] for source in sorted(by_source)]


def _when(at: float) -> str:
    return (_EPOCH + timedelta(seconds=at)).strftime("%Y-%m-%d %H:%M UTC")


def render(store: Path, days: float, since: float, oldest: float | None, counts: list[SourceCount]) -> str:
    """The report as text."""
    lines = [
        f"trust sources in {store}",
        f"the last {days:g} days of wall time, from {_when(since)}",
        f"the trust history begins at {_when(oldest)}" if oldest is not None else "the trust history has no row yet",
        "",
    ]
    if not counts:
        lines.append("no outcome in this period")
        return "\n".join(lines)
    lines.append(
        f"{'agent':<44} {'source':<26} {'successes':>9} {'to alpha':>9} {'failures':>9} {'to beta':>9} {'refused':>8}"
    )
    for count in [*counts, *totals(counts)]:
        lines.append(
            f"{count.agent_id:<44} {count.source:<26} {count.successes:>9} {count.alpha_added:>9.3f} "
            f"{count.failures:>9} {count.beta_added:>9.3f} {count.refused:>8}"
        )
    return "\n".join(lines)


def _days(text: str) -> float:
    days = float(text)
    if not 0 < days <= MAX_DAYS:
        raise argparse.ArgumentTypeError(f"must be above 0 and at most {MAX_DAYS:g}")
    return days


def main(argv: list[str] | None = None, *, now: float | None = None) -> int:
    parser = argparse.ArgumentParser(description="AD-1441: count what gave each agent its trust; no row is changed")
    parser.add_argument(
        "--data", required=True, type=Path, metavar="FOLDER",
        help=r"the data folder of the vessel: %%LOCALAPPDATA%%\ProbOS\data on Windows; the repository's own data "
             "folder is a decoy",
    )
    parser.add_argument(
        "--days", type=_days, default=DEFAULT_DAYS, metavar="N",
        help="how far back to count, in days of wall time (default: %(default)g). Do not run this while the ship "
             "starts or stops; the last minute of a running ship may be missing",
    )
    args = parser.parse_args(argv)
    store = args.data / STORE
    if not store.is_file():
        print(f"trust_sources_report: there is no {STORE} in {args.data}; no file was made", file=sys.stderr)
        return 2
    since = (time.time() if now is None else now) - args.days * _SECONDS_IN_A_DAY
    try:
        found = read_counts(store, since)
    except (OSError, sqlite3.Error) as exc:
        print(f"trust_sources_report: {store} could not be read: {exc}", file=sys.stderr)
        return 2
    if found is None:
        print(f"{store} holds no trust history yet: it begins with the ship's first start on a version with AD-1439")
        return 1
    oldest, counts = found
    print(render(store, args.days, since, oldest, counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
