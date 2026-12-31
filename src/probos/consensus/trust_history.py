"""AD-1439 (#2344): what the durable history of trust changes holds, and what the scoring rules meant.

``TrustNetwork`` owns the scores and ``trust.db``, and writes these rows in the transaction that saves the scores, so a
score and the rows that explain it reach the disk together. This module holds no SQL.

Every row has the raw Beta parameters before and after it, and the rows of one agent form a chain: each starts where the
one before it ended. One exception: after a merge whose outcome is not known the next row has no values before it, and
it is ``unexplained``. ``settle`` compares every score with the end of its chain, at the start and in each save, and
writes a row for a difference, so a score that moved past every recorded path is still explained as far as it can be.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, Any, Literal

from probos.types import AgentID

if TYPE_CHECKING:
    from probos.consensus.trust import TrustEvent

logger = logging.getLogger(__name__)

#: The source of an outcome whose caller names none. No caller in src/probos leaves it (the credit census holds that).
UNNAMED_SOURCE = "unnamed"

#: The highest key SQLite can hold, so the highest ``seq`` to page from.
MAX_HISTORY_SEQ = 2**63 - 1

#: Raise this whenever a default weight, a source or the formula changes, and add a line to TRUST_RULES. Lines stay.
#: tests/test_ad1428_s2_credit_census.py pins the shipped weights, the calls and worked examples of each version. It
#: does not see how a caller works out the weight it passes: raise the version by hand when that changes.
TRUST_RULES_VERSION = 1
TRUST_RULES: dict[int, str] = {
    1: (
        "The rules when the history began. An accepted outcome adds its weight, times the dampening, to alpha or to "
        "beta. A dream counts an episode once for each agent, group replies included, at 0.1. A proactive think that "
        "posts earns 0.1, and 0.1 more for a duty. A vote on a post moves its author by 0.05. The hard floor is 0.05."
    ),
}

ScorePair = tuple[float, float]
#: baseline: the score as the first run found it, history unknown before this. created: a record at its prior.
#: outcome: an accepted outcome, or one that the hard floor refused (floor_hit). restored: another score from the
#: Knowledge Store's copy. merged: evidence moved in from another record. removed: the record is gone.
#: unexplained: the score is not where the last row left it, or that is not known, and no path said why.
TrustChangeKind = Literal["baseline", "created", "outcome", "restored", "merged", "removed", "unexplained"]


@dataclass(frozen=True, slots=True)
class TrustHistoryRow:
    """One change of one agent's trust. ``None`` before: no record, or not known. ``None`` after: no record."""

    seq: int
    at: float  # wall time; a reader converts to operating time with the vessel clock (BF-1018)
    agent_id: AgentID
    kind: str
    source: str
    intent_type: str
    success: bool | None
    weight: float | None
    dampening: float | None
    floor_hit: bool
    alpha_before: float | None
    beta_before: float | None
    alpha_after: float | None
    beta_after: float | None
    reference_ids: str  # a JSON list of ids, or empty; never any text of a message
    verifier_id: str
    rules_version: int

    @classmethod
    def from_stored(cls, values: Sequence[Any]) -> TrustHistoryRow:
        """The row whose columns, in the order of ``HISTORY_COLUMNS``, are ``values``."""
        row = dict(zip(HISTORY_COLUMNS, values, strict=True))
        row["success"] = None if row["success"] is None else bool(row["success"])
        row["floor_hit"] = bool(row["floor_hit"])
        return cls(**row)


HISTORY_COLUMNS: tuple[str, ...] = tuple(column.name for column in fields(TrustHistoryRow))


class TrustHistory:
    """The end of each agent's chain, and the rows that wait for the next save. Without a store it keeps nothing."""

    def __init__(self) -> None:
        self.pending: list[TrustHistoryRow] = []
        self.first_run = False
        self._recording = False
        #: The score each chain ends at. ``None``: there is a chain, and where it ends in the file is not known.
        self._last: dict[AgentID, ScorePair | None] = {}
        self._next_seq = 1

    def begin(self, newest: Iterable[tuple[int, AgentID, float | None, float | None]]) -> None:
        """Go on after the stored rows; ``newest`` is the last one of each agent. None at all is the first run."""
        self.pending.clear()
        self._last.clear()
        self._next_seq = 1
        for seq, agent_id, alpha, beta in newest:
            self._next_seq = max(self._next_seq, seq + 1)
            if alpha is not None and beta is not None:
                self._last[agent_id] = (alpha, beta)
        self.first_run = self._next_seq == 1
        self._recording = True

    def end(self) -> None:
        self._recording = False

    def draft(
        self,
        agent_id: AgentID,
        kind: TrustChangeKind,
        before: ScorePair,
        after: ScorePair | None,
        event: TrustEvent | None = None,
        reference_ids: Sequence[str] = (),
    ) -> tuple[TrustHistoryRow, ...]:
        """The rows of one change, with one in front when ``before`` is not where the chain ends. Nothing is kept."""
        if not self._recording:
            return ()
        rows: list[TrustHistoryRow] = []
        last = self._last.get(agent_id)
        if last != before:
            rows.append(self._row(agent_id, "unexplained" if agent_id in self._last else "created", last, before))
        rows.append(self._row(agent_id, kind, before, after, event, reference_ids))
        return tuple(rows)

    def accept(self, rows: Iterable[TrustHistoryRow]) -> None:
        """These changes happened: the chains end at them now."""
        for row in rows:
            if row.alpha_after is None or row.beta_after is None:
                self._last.pop(row.agent_id, None)
            else:
                self._last[row.agent_id] = (row.alpha_after, row.beta_after)

    def forget(self, agent_ids: Iterable[AgentID]) -> None:
        """It is not known where these chains end in the file: the next ``settle`` writes the scores as they are."""
        self._last.update(dict.fromkeys(agent_ids))

    def change(self, agent_id: AgentID, kind: TrustChangeKind, after: ScorePair | None) -> None:
        """Keep one change that is no outcome for the next save."""
        if self._recording:
            row = self._row(agent_id, kind, self._last.get(agent_id), after)
            self.pending.append(row)
            self.accept((row,))

    def settle(self, scores: Mapping[AgentID, Mapping[str, float]], unseen: TrustChangeKind = "created") -> None:
        """Give every score that is not at the end of its chain a row: ``unseen`` for an agent that has no chain."""
        if not self._recording:
            return
        moved: list[AgentID] = []
        for agent_id, raw in scores.items():
            pair = (raw["alpha"], raw["beta"])
            if agent_id not in self._last:
                self.change(agent_id, unseen, pair)
            elif self._last[agent_id] != pair:
                self.change(agent_id, "unexplained", pair)
                moved.append(agent_id)
        for agent_id in [known for known in self._last if known not in scores]:
            self.change(agent_id, "removed", None)
        if moved:
            logger.warning(
                "AD-1439: the trust of %d agent(s) moved without a recorded reason (first: %s); the history has the "
                "scores as they are now, marked unexplained",
                len(moved), moved[0],
            )

    def _row(
        self,
        agent_id: AgentID,
        kind: TrustChangeKind,
        before: ScorePair | None,
        after: ScorePair | None,
        event: TrustEvent | None = None,
        reference_ids: Sequence[str] = (),
    ) -> TrustHistoryRow:
        seq = self._next_seq
        self._next_seq += 1  # a number is never used twice, so a row that is written again is known by it
        return TrustHistoryRow(
            seq=seq,
            at=time.time(),
            agent_id=agent_id,
            kind=kind,
            source=event.source if event else "",
            intent_type=event.intent_type if event else "",
            success=event.success if event else None,
            weight=event.weight if event else None,
            dampening=event.dampening_factor if event else None,
            floor_hit=event.floor_hit if event else False,
            alpha_before=before[0] if before else None,
            beta_before=before[1] if before else None,
            alpha_after=after[0] if after else None,
            beta_after=after[1] if after else None,
            reference_ids=json.dumps(list(reference_ids)) if reference_ids else "",
            verifier_id=event.verifier_id if event else "",
            rules_version=TRUST_RULES_VERSION,
        )
