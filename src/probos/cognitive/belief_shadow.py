"""AD-1426 (#2074): the belief-revision shadow recorder.

When a check detects a contradiction, the recorder writes to the shadow ledger (``BeliefShadowStore``) the change
an existing revision hook would make; no confidence, recall weight or trust value moves. ``record_divergence`` (S1)
records the AD-554 notebook divergence and applies nothing. ``record_episode_contradictions`` (S2) takes the AD-403
contradictions a dream finds: it writes the AD-871 ``contradicted_by`` link on the older episode
(``EpisodicMemory.link_contradiction``, a metadata key no recall score reads) and one row for each link it wrote.
S3 adds the AD-583f observable-state mismatch as its own ``record_*`` method.

A divergence names neither side as wrong, so for each divergent pair the recorder writes both directions: the new
notebook contradicted by the peer's, and the peer's contradicted by the new one. Each row's figures are those of
one ``contradict_entry`` call on the tracker as it stands when the row is written; the recorder never sums rows.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.belief_shadow_store import (
    BELIEF_SHADOW_DB,
    TRIGGER_AD403_CONTRADICTION,
    TRIGGER_AD554_DIVERGENCE,
    BeliefShadowRow,
    BeliefShadowStore,
)
from probos.utils.loop_yield import LoopYield  # BF-932

if TYPE_CHECKING:
    from probos.cognitive.contradiction_detector import Contradiction
    from probos.cognitive.episodic import EpisodicMemory
    from probos.config import BeliefRevisionConfig
    from probos.knowledge.records_store import RecordsStore

logger = logging.getLogger(__name__)

HOOK_CONTRADICT_ENTRY = "records.contradict_entry"
"""The AD-444 hook a divergence row would call (``RecordsStore.contradict_entry``)."""

TARGET_RECORD = "record"
"""``target_kind`` of a Ship's Records path."""

HOOK_MARK_CONTRADICTED = "episode.mark_contradicted"
"""The AD-871 hook an AD-403 row records (``probos.types.mark_contradicted``, written by ``link_contradiction``)."""

TARGET_EPISODE = "episode"
"""``target_kind`` of an episode id."""

# AD-1426 S2: each link is synchronous ChromaDB work (two reads and one write), so ``record_episode_contradictions``
# gives the event loop a turn after every this many links (a count, not a time; BF-932's LoopYield).
_LINKS_PER_YIELD = 4


def _finite(value: Any) -> float | None:
    """``value`` as a float when it is a finite number; None for a NaN, an infinity, an integer too large for a
    float, or a value ``float()`` refuses."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


class BeliefShadowRecorder:
    """Writes ledger rows and AD-403 episode links (module docstring). Holds no trust network; changes no confidence."""

    def __init__(
        self,
        *,
        store: BeliefShadowStore,
        records_store: RecordsStore | None,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        self._store = store
        self._records = records_store
        self._wall_fn = wall_fn

    async def record_divergence(
        self, conv_result: Mapping[str, Any], *, anchor_path: str, anchor_holder: str,
    ) -> int:
        """Record what ``contradict_entry`` would do for each divergent pair of one AD-554 scan.

        ``conv_result`` is ``RecordsStore.check_cross_agent_convergence``'s result; ``anchor_path`` is the path
        ``write_notebook`` returned for the new entry and ``anchor_holder`` its author's callsign. A match whose
        ``path`` is not a non-empty string, or is the anchor's own path, is skipped. Returns the rows written: 0
        when the scan reports no divergence. Raises no ``Exception``: a failure is logged as a warning and gives 0.
        """
        if not conv_result.get("divergence_detected"):
            return 0
        try:
            now = self._wall_fn()
            topic = str(conv_result.get("divergence_topic") or "")
            rows: list[BeliefShadowRow] = []
            for match in conv_result.get("divergence_matches") or ():
                path = match.get("path")
                if not isinstance(path, str) or not path or path == anchor_path:
                    continue
                detail = {"topic": topic, "pair_similarity": float(match.get("similarity") or 0.0)}
                rows.append(self._contradict_row(now, anchor_path, anchor_holder, path, detail))
                rows.append(self._contradict_row(now, path, str(match.get("callsign") or ""), anchor_path, detail))
            return await self._store.append(rows)
        except Exception:
            logger.warning(
                "AD-1426: the divergence on %s was not recorded in the belief shadow ledger", anchor_path,
                exc_info=True,
            )
            return 0

    def _contradict_row(
        self, now: float, target: str, holder: str, evidence: str, detail: dict[str, Any],
    ) -> BeliefShadowRow:
        preview = None if self._records is None else self._records.preview_confidence_change(target, contradict=True)
        before, after, supersede = preview if preview is not None else (None, None, None)
        return BeliefShadowRow(
            recorded_wall=now,
            trigger_kind=TRIGGER_AD554_DIVERGENCE,
            hook=HOOK_CONTRADICT_ENTRY,
            target_kind=TARGET_RECORD,
            target_id=target,
            holder=holder,
            confidence_before=before,
            confidence_would_be=after,
            would_auto_supersede=supersede,
            evidence_ids=(evidence,),
            detail=dict(detail),
        )

    async def record_episode_contradictions(
        self, contradictions: Sequence[Contradiction], *, episodic_memory: EpisodicMemory,
    ) -> int:
        """Link and record the AD-403 contradictions of one dream (``detect_contradictions``'s result).

        A ``Contradiction`` whose two episode ids are not two different non-empty ``str`` is skipped. The rest are
        grouped by ``Contradiction.id`` in the order given (one pair of episodes gives one per shared intent and
        agent). For each group ``episodic_memory.link_contradiction(older, newer)`` is called once, and one row is
        written for each call that returned True, all in one ``append``. Returns the rows written. Raises no
        ``Exception``: a failure is logged as a warning and gives 0. After every ``_LINKS_PER_YIELD``-th link the
        loop awaits ``asyncio.sleep(0)``: between two links, never inside one. A link written before a failure,
        before an ``append`` that fails (it logs and returns 0), or before a cancellation at that ``await``
        (``CancelledError`` is not an ``Exception``, so it propagates) stays without its row.
        """
        try:
            now = self._wall_fn()
            pairs: dict[str, list[Contradiction]] = {}
            for item in contradictions:
                older, newer = item.older_episode_id, item.newer_episode_id
                if not isinstance(older, str) or not isinstance(newer, str) or not older or not newer or older == newer:
                    continue
                pairs.setdefault(item.id, []).append(item)
            rows: list[BeliefShadowRow] = []
            pacer = LoopYield(_LINKS_PER_YIELD)
            for group in pairs.values():
                first = group[0]
                if await episodic_memory.link_contradiction(first.older_episode_id, first.newer_episode_id):
                    rows.append(self._episode_row(now, group))
                if pacer.due():
                    await asyncio.sleep(0)  # between two links, never inside one
            return await self._store.append(rows)
        except Exception:
            logger.warning(
                "AD-1426: the AD-403 contradictions of this dream were not recorded in the belief shadow ledger",
                exc_info=True,
            )
            return 0

    def _episode_row(self, now: float, group: Sequence[Contradiction]) -> BeliefShadowRow:
        """One row for one pair: the older episode is the target, the newer the evidence; the holder is the smallest
        agent id of the group; ``detail`` holds each distinct (intent, agent id, older outcome, newer outcome),
        sorted, and the pair's similarity when it is a finite number. No episode text."""
        first = group[0]
        keys = sorted({(str(c.intent), str(c.agent_id), str(c.older_outcome), str(c.newer_outcome)) for c in group})
        return BeliefShadowRow(
            recorded_wall=now,
            trigger_kind=TRIGGER_AD403_CONTRADICTION,
            hook=HOOK_MARK_CONTRADICTED,
            target_kind=TARGET_EPISODE,
            target_id=first.older_episode_id,
            holder=min(str(c.agent_id) for c in group),
            confidence_before=None,
            confidence_would_be=None,
            would_auto_supersede=None,
            evidence_ids=(first.newer_episode_id,),
            detail={"keys": [list(key) for key in keys], "similarity": _finite(first.similarity)},
        )


async def build_belief_shadow(
    config: BeliefRevisionConfig, *, data_dir: Path, records_store: RecordsStore | None,
) -> BeliefShadowRecorder | None:
    """AD-1426: the runtime's recorder, or None.

    None, building nothing and creating no file, unless ``config.enabled is True``; None also when the store
    refuses to start (``BeliefShadowStore.start`` returns False and logs why), so nothing is recorded.
    """
    if config.enabled is not True:
        return None
    path = data_dir / BELIEF_SHADOW_DB
    store = BeliefShadowStore(db_path=str(path), retention_days=config.shadow_retention_days)
    if not await store.start():
        return None
    logger.info(
        "AD-1426: the belief shadow ledger records at %s; no confidence, recall weight or trust value is changed", path,
    )
    return BeliefShadowRecorder(store=store, records_store=records_store)
