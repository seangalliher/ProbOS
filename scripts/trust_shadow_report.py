r"""AD-1461 (#2345): what other rules, or a recalibration, would make of each crew member's trust. No score is changed.

    python scripts/trust_shadow_report.py --data FOLDER [--without SOURCE ...] [--penalties-too] [--limit N]

FOLDER is the vessel's data folder: %LOCALAPPDATA%\ProbOS\data on Windows. The data folder of the repository is a decoy.
The ship may be running or stopped, but do not run this while it starts or stops. The last minute of a running ship may
be missing.

Two stores are read: trust.db (the scores, and the history of AD-1439) and identity.db (who is crew, and the callsigns).
No table, no row and no setting of a store is changed, and no new file is made in FOLDER while the ship is stopped or
running normally. For a running ship SQLite may refresh its index in trust.db-shm, as it does for every reader.

Table 1, other rules: the credits of the named sources count 0. That is an estimate: every other outcome counts as it
was recorded, its weight times its dampening, and a failure that the hard floor refused counts 0. In a real replay that
could have been otherwise. ``least`` and ``most`` are the bounds of a replay under the shipped settings, up to rounding.
What a member held at its newest history row that is no outcome cannot be split by source. It is the opaque share, and
nothing is left out of it.

Table 2, a recalibration: a record of more than N observations, the prior among them, is scaled to N with the ratio
kept. Table 3: what each source gave since the split begins.

Exit status: 0 with a report; 2 when a store is missing or cannot be read, when a score of a crew member or an outcome
since its split begins is no number to count with, or when an argument is refused.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import math
import sqlite3
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

_ROOT = Path(__file__).absolute().parents[1]
if str(_ROOT / "src") not in sys.path:  # the rules of this checkout, whatever the environment has installed
    sys.path.insert(0, str(_ROOT / "src"))

from probos.config import TRUST_COMMANDER, TRUST_LIEUTENANT, TRUST_SENIOR, TrustDampeningConfig  # noqa: E402
from probos.consensus.trust import TrustNetwork, TrustRecord  # noqa: E402
from probos.crew_profile import Rank  # noqa: E402

STORE = "trust.db"
IDENTITY = "identity.db"
#: The two credits that decision A of #2342 would turn off.
RULE = ("dream_consolidation", "proactive_think")
DEFAULT_LIMIT = 20.0
MIN_LIMIT = 4.0  # the prior alone
MAX_LIMIT = 1_000_000.0  # and the most of an alpha or a beta that is read: failures are counted one by one

_IN_A_RUN = TrustDampeningConfig()
_APART = TrustDampeningConfig(dampening_geometric_factors=(1.0,))
_LEAST = min(_IN_A_RUN.dampening_geometric_factors) * _IN_A_RUN.cascade_global_dampening
_EDGES = (TRUST_LIEUTENANT, TRUST_COMMANDER, TRUST_SENIOR)
_ON_AN_EDGE = 1e-9
_SAME = 1e-6
_RANKS = list(Rank)

_CREW = """
SELECT s.slot_id, c.callsign
FROM slot_mappings AS s
JOIN (
    SELECT agent_uuid, callsign FROM birth_certificates
    UNION SELECT agent_uuid, callsign FROM foreign_birth_certificates
) AS c ON c.agent_uuid = s.agent_uuid
ORDER BY c.callsign, s.slot_id
"""
_SCORES = "SELECT agent_id, alpha, beta FROM trust_scores"
_KNOWN = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'trust_history'"
_BEGINS = """
SELECT agent_id, kind, strftime('%Y-%m-%d', at, 'unixepoch'), alpha_after, beta_after
FROM trust_history
WHERE seq IN (SELECT MAX(seq) FROM trust_history WHERE kind <> 'outcome' GROUP BY agent_id)
"""
#: The second column counts the rows that hold no numbers to count with. SQLite sorts a text above every number.
_OUTCOMES = """
WITH begins AS (SELECT agent_id, MAX(seq) AS seq FROM trust_history WHERE kind <> 'outcome' GROUP BY agent_id)
SELECT h.agent_id,
       SUM((h.success IN (0, 1) AND h.weight BETWEEN 0 AND 1e6 AND h.dampening BETWEEN 0 AND 1) IS NOT 1),
       h.source,
       SUM(h.success = 1),
       SUM(CASE WHEN h.success = 1 THEN h.weight * h.dampening ELSE 0.0 END),
       SUM(CASE WHEN h.success = 1 THEN h.weight ELSE 0.0 END),
       SUM(h.success = 0 AND h.floor_hit = 0),
       SUM(CASE WHEN h.success = 0 AND h.floor_hit = 0 THEN h.weight * h.dampening ELSE 0.0 END),
       SUM(CASE WHEN h.success = 0 AND h.floor_hit = 0 THEN h.weight ELSE 0.0 END),
       SUM(h.success = 0 AND h.floor_hit <> 0),
       SUM(CASE WHEN h.success = 0 AND h.floor_hit <> 0 THEN h.weight ELSE 0.0 END)
FROM trust_history AS h
JOIN begins AS b ON b.agent_id = h.agent_id AND h.seq > b.seq
WHERE h.kind = 'outcome'
GROUP BY h.agent_id, h.source
ORDER BY h.agent_id, h.source
"""


@dataclass(frozen=True, slots=True)
class SourceSum:
    """What one source gave one member since the split begins. A weight is the sum before the dampening."""

    source: str
    credits: int
    alpha: float
    alpha_weight: float
    penalties: int
    beta: float
    beta_weight: float
    refused: int  # failures at the hard floor, which moved nothing
    refused_weight: float


@dataclass(frozen=True, slots=True)
class Member:
    """One crew member: the record now, and where its split by source begins."""

    name: str
    record: TrustRecord
    begin: str  # the kind of that history row; none: no row; unmatched: the rows do not lead to the score
    since: str | None  # a UTC date
    start: tuple[float, float]  # the alpha and beta stored in that row; without a split, those of the record
    opaque: float  # the share of the record that cannot be split
    outcomes: tuple[SourceSum, ...]


@dataclass(frozen=True, slots=True)
class Estimate:
    score: float
    low: float
    high: float


def _sources_report() -> ModuleType:
    """``trust_sources_report.py`` by its path, for its ``store_uri``: with ``-P`` a plain import does not find it."""
    name = "_trust_sources_of_the_shadow_report"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, _ROOT / "scripts" / "trust_sources_report.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module  # before it runs: its dataclasses look their module up here
        spec.loader.exec_module(module)
    return sys.modules[name]


def _usable(*values: object) -> bool:
    """Whether these can be an alpha and a beta. A store can hold a zero, an infinity, a text or nothing there."""
    return all(isinstance(value, (int, float)) and 0 < value <= MAX_LIMIT for value in values)


def _shown(text: str) -> str:
    """A name in ASCII and on one line. What is escaped can be read back, so two names never become one.

    A slash and a comma are escaped too: a bare one in a printed name or list is put there by this report.
    """
    return text.encode("unicode_escape").decode().replace("/", r"\x2f").replace(",", r"\x2c")


def _member(
    name: str, record: TrustRecord, begin: tuple[str, str | None, Any, Any] | None, outcomes: tuple[SourceSum, ...],
) -> Member:
    now = (record.alpha, record.beta)
    if begin is None:
        return Member(name, record, "none", None, now, 1.0, ())
    kind, at, alpha, beta = begin
    if not _usable(alpha, beta) or not (
        math.isclose(alpha + math.fsum(s.alpha for s in outcomes), record.alpha, abs_tol=_SAME)
        and math.isclose(beta + math.fsum(s.beta for s in outcomes), record.beta, abs_tol=_SAME)
    ):
        return Member(name, record, "unmatched", None, now, 1.0, ())
    opaque = 0.0 if kind == "created" else (alpha + beta) / (record.alpha + record.beta)
    return Member(name, record, kind, at, (alpha, beta), opaque, outcomes)


def read_members(data: Path) -> tuple[list[Member], list[str]]:
    """The crew members with a trust record, by callsign, and the callsigns of those without one.

    trust.db keeps a WAL, so it is opened as AD-1441's report opens it. identity.db keeps none: a read-only reader makes
    no file there, and waits while the ship writes. Raises ``sqlite3.DataError`` for a score of a crew member, or an
    outcome since its split begins, that is no number to count with.
    """
    address = f"{(data / IDENTITY).absolute().as_uri()}?mode=ro"
    with contextlib.closing(sqlite3.connect(address, uri=True)) as identity:
        crew = dict(identity.execute(_CREW).fetchall())
    outcomes: dict[str, list[SourceSum]] = {}
    with contextlib.closing(sqlite3.connect(_sources_report().store_uri(data / STORE), uri=True)) as trust:
        trust.execute("BEGIN")  # a running ship saves: the scores and the rows that explain them are of one moment
        scores = {agent_id: (alpha, beta) for agent_id, alpha, beta in trust.execute(_SCORES)}
        recorded = trust.execute(_KNOWN).fetchone() is not None
        begins = {agent_id: tuple(rest) for agent_id, *rest in trust.execute(_BEGINS)} if recorded else {}
        for agent_id, malformed, *sums in trust.execute(_OUTCOMES) if recorded else ():
            if malformed and agent_id in crew:
                raise sqlite3.DataError(f"an outcome of {agent_id} in trust_history holds no usable numbers")
            outcomes.setdefault(agent_id, []).append(SourceSum(*sums))
    names = Counter(callsign.strip() for callsign in crew.values())
    members: list[Member] = []
    without_record: list[str] = []
    for agent_id, callsign in crew.items():
        key = callsign.strip()
        name = _shown(key) if key and names[key] == 1 else f"{_shown(key)}/{_shown(agent_id)}"  # or with the slot
        if agent_id in scores:
            if not _usable(*scores[agent_id]):
                raise sqlite3.DataError(f"the alpha and beta of {agent_id} in trust_scores are no usable numbers")
            record = TrustRecord(agent_id, *scores[agent_id])
            members.append(_member(name, record, begins.get(agent_id), tuple(outcomes.get(agent_id, ()))))
        else:
            without_record.append(name)
    return members, without_record


def without(member: Member, sources: Sequence[str], penalties_too: bool) -> Estimate:
    """The score if the credits of ``sources``, and with ``penalties_too`` their failures, had counted nothing.

    A refused failure moved nothing and still broke a run, so leaving one out can change what the others count. One that
    stays can count in a replay, and a failure that counted can be refused once a replay gets down to the floor.
    """
    named = [s for s in member.outcomes if s.source in sources]
    if not any(s.credits or (penalties_too and (s.penalties or s.refused)) for s in named):
        return Estimate(member.record.score, member.record.score, member.record.score)
    good = [s for s in member.outcomes if s.source not in sources]
    bad = good if penalties_too else member.outcomes
    alpha, beta = member.start  # as stored: the record less its outcomes is not it to the last bit

    def score(more_alpha: float, more_beta: float) -> float:
        return TrustRecord(member.record.agent_id, alpha + more_alpha, beta + more_beta).score

    credits, penalties = math.fsum(s.alpha_weight for s in good), math.fsum(s.beta_weight for s in bad)
    refused = math.fsum(s.refused_weight for s in bad)
    lowest = score(0.0, penalties + refused)  # that a replay can get to on its way
    sunk = lowest <= _IN_A_RUN.hard_trust_floor + _ON_AN_EDGE
    return Estimate(
        score(math.fsum(s.alpha for s in good), math.fsum(s.beta for s in bad)),
        low=score(credits * _LEAST, penalties + refused),
        high=score(credits, penalties * (0.0 if sunk else _LEAST)),
    )


def recalibrated(alpha: float, beta: float, limit: float) -> tuple[float, float]:
    """The pair scaled to ``limit`` observations, the prior among them; a pair that is no heavier is returned as it is.

    The ratio is kept up to rounding, and rounding can move a score that is a threshold of a rank.
    """
    total = alpha + beta
    if total <= limit:
        return alpha, beta
    return alpha * limit / total, beta * limit / total


def failures_to_lose_rank(record: TrustRecord, settings: TrustDampeningConfig) -> int | None:
    """How many failures of full weight, one directly after the other, cost the rank. ``None`` for the lowest rank."""
    rank = Rank.from_trust(record.score)
    if rank is Rank.ENSIGN:
        return None
    network = TrustNetwork(dampening_config=settings)  # without a store, and nobody else in it: no breaker trips
    network.create_with_prior(record.agent_id, record.alpha, record.beta)
    count = 0
    while Rank.from_trust(network.get_score(record.agent_id)) is rank:
        network.record_outcome(record.agent_id, False)
        count += 1
    return count


def _failures(record: TrustRecord, settings: TrustDampeningConfig) -> str:
    count = failures_to_lose_rank(record, settings)
    return "-" if count is None else str(count)


def _another_rank(now: float, estimate: Estimate) -> str:
    """The rank now against the ranks over the range: not among them, one of them, or the only one."""
    if estimate.low == now == estimate.high:
        return "-"
    bounds = (estimate.low - _ON_AN_EDGE, estimate.high + _ON_AN_EDGE)  # rounding may have moved each of them
    rank, low, high = (_RANKS.index(Rank.from_trust(score)) for score in (now, *bounds))
    if low == rank == high:
        return "-"
    return "possible" if low <= rank <= high else "certain"


def _note(record: TrustRecord, then: TrustRecord) -> str:
    notes = ["untouched"] if (then.alpha, then.beta) == (record.alpha, record.beta) else []
    if any(abs(record.score - edge) <= _ON_AN_EDGE for edge in _EDGES):
        notes.append("edge")
    if Rank.from_trust(then.score) is not Rank.from_trust(record.score):
        notes.append("MOVES")
    return ",".join(notes) or "-"


def _table(rows: list[tuple[str, ...]]) -> list[str]:
    widths = [max(map(len, cells)) for cells in zip(*rows, strict=True)]
    return ["  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip() for row in rows]


def render(
    data: Path, members: list[Member], without_record: list[str], sources: Sequence[str], penalties_too: bool,
    limit: float,
) -> str:
    """The report as text."""
    rules = [(
        "member", "score", "rank", "without", "least", "most", "rank then", "another", "opaque", "split from", "since",
    )]
    lighter = [("member", "total", "then", "+-", "then", "apart", "then", "in a run", "then", "note")]
    given = [("member", "source", "credits", "to alpha", "penalties", "to beta", "refused", "left out")]
    named = [_shown(source) for source in sources]
    for member in members:
        record = member.record
        estimate = without(member, sources, penalties_too)
        opaque = f"{math.floor(member.opaque * 1000) / 10:.1f}%"  # down: a small split part does not read 100.0%
        rules.append((
            member.name, f"{record.score:.4f}", Rank.from_trust(record.score).value, f"{estimate.score:.4f}",
            f"{estimate.low:.4f}", f"{estimate.high:.4f}", Rank.from_trust(estimate.score).value,
            _another_rank(record.score, estimate), opaque, member.begin, member.since or "-",
        ))
        then = TrustRecord(record.agent_id, *recalibrated(record.alpha, record.beta, limit))
        lighter.append((
            member.name, f"{record.alpha + record.beta:.1f}", f"{then.alpha + then.beta:.1f}",
            f"{record.uncertainty:.4f}", f"{then.uncertainty:.4f}",
            *(_failures(pair, settings) for settings in (_APART, _IN_A_RUN) for pair in (record, then)),
            _note(record, then),
        ))
        for s in member.outcomes:
            left_out = "-" if s.source not in sources else "both" if penalties_too else "credits"
            given.append((
                member.name, _shown(s.source), str(s.credits), f"{s.alpha:.3f}", str(s.penalties), f"{s.beta:.3f}",
                str(s.refused), left_out,
            ))
    what = "credits and penalties" if penalties_too else "credits"
    lines = [
        f"trust report of {data}; times are UTC",
        "",
        f"1. The score now, and without the {what} of {', '.join(named)} (an estimate)",
        *_table(rules),
        "Every number is printed rounded. A rank or a mark goes by the number before that.",
        "without: every other outcome counts as it was recorded, its weight times its dampening. In a replay the",
        "dampening could have been another one, and the history does not hold what a replay needs.",
        f"least, most: the bounds of a replay under the shipped settings. An outcome counts {_LEAST:g} to 1 times its",
        "weight, a failure that the hard floor refused can count, and one that counted can be refused.",
        f"another: the rank now against the ranks of least to most, {_ON_AN_EDGE:g} wider at each end for rounding.",
        "certain: it is not among them. possible: it is, and another one too. -: no other is, or the score stays.",
        "opaque: the share of the record that cannot be split by source, rounded down. Nothing is left out of it. At",
        "100.0% the score without is the score now. A record split from created has 0.0%: its prior is not counted.",
        r"member: the callsign. Another letter than ASCII, a backslash, a slash or a comma is an escape such as \xeb,",
        "in a source too. A callsign that is blank or that two members have is followed by / and the slot.",
        "",
        f"2. After a recalibration to at most {limit:g} observations, the prior among them",
        *_table(lighter),
        "then: after it. apart: how many failures of full weight, more than five minutes apart, cost the rank.",
        "in a run: how many within five minutes. untouched: no heavier than that already. edge: the score is within",
        f"{_ON_AN_EDGE:g} of a threshold of a rank. MOVES: rounding alone would move the rank.",
        "",
        "3. What each source gave since the split begins (refused: failures at the hard floor, which moved nothing)",
        *(_table(given) if len(given) > 1 else ["No outcome to split yet: each score of table 1 is the score now."]),
    ]
    absent = [source for source in named if all(row[1] != source for row in given[1:])]
    if absent:
        lines.append(f"Nothing to leave out by: {', '.join(absent)}.")
    if without_record:
        lines.append(f"No trust record: {', '.join(without_record)}.")
    return "\n".join(lines)


def _limit(text: str) -> float:
    limit = float(text)
    if not MIN_LIMIT < limit <= MAX_LIMIT:
        raise argparse.ArgumentTypeError(f"must be above {MIN_LIMIT:g} and at most {MAX_LIMIT:g}")
    return limit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AD-1461: crew trust under other rules and after a recalibration; no score is changed",
    )
    parser.add_argument(
        "--data", required=True, type=Path, metavar="FOLDER",
        help=r"the data folder of the vessel: %%LOCALAPPDATA%%\ProbOS\data on Windows; the repository's own data "
             "folder is a decoy. Do not run this while the ship starts or stops",
    )
    parser.add_argument(
        "--without", action="append", metavar="SOURCE",
        help=f"a source whose credits count 0; may be given more than once (default: {', '.join(RULE)})",
    )
    parser.add_argument("--penalties-too", action="store_true", help="the failures of those sources count 0 too")
    parser.add_argument(
        "--limit", type=_limit, default=DEFAULT_LIMIT, metavar="N",
        help="how many observations the past counts as after a recalibration, at most (default: %(default)g)",
    )
    args = parser.parse_args(argv)
    for name in (STORE, IDENTITY):
        if not (args.data / name).is_file():
            print(f"trust_shadow_report: there is no {name} in {args.data}", file=sys.stderr)
            return 2
    try:
        members, without_record = read_members(args.data)
    except (OSError, sqlite3.Error) as exc:
        print(f"trust_shadow_report: a store in {args.data} could not be read: {exc}", file=sys.stderr)
        return 2
    text = render(args.data, members, without_record, args.without or RULE, args.penalties_too, args.limit)
    print(text.encode("ascii", "backslashreplace").decode())  # a pipe may not carry every letter of FOLDER
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
