"""AD-1426 (#2074): the belief-revision shadow recorder.

When a check detects a contradiction, the recorder writes to the shadow ledger (``BeliefShadowStore``) the change
each existing revision hook would make, and applies nothing: no confidence, recall weight or trust value moves.
S1 records the AD-554 notebook divergence; AD-1426 S2 adds the AD-403 episode contradiction and S3 the AD-583f
observable-state mismatch, each as its own ``record_*`` method.

A divergence names neither side as wrong, so for each divergent pair the recorder writes both directions: the new
notebook contradicted by the peer's, and the peer's contradicted by the new one. Each row's figures are those of
one ``contradict_entry`` call on the tracker as it stands when the row is written; the recorder never sums rows.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.belief_shadow_store import (
    BELIEF_SHADOW_DB,
    TRIGGER_AD554_DIVERGENCE,
    BeliefShadowRow,
    BeliefShadowStore,
)

if TYPE_CHECKING:
    from probos.config import BeliefRevisionConfig
    from probos.knowledge.records_store import RecordsStore

logger = logging.getLogger(__name__)

HOOK_CONTRADICT_ENTRY = "records.contradict_entry"
"""The AD-444 hook a divergence row would call (``RecordsStore.contradict_entry``)."""

TARGET_RECORD = "record"
"""``target_kind`` of a Ship's Records path."""


class BeliefShadowRecorder:
    """Writes would-be changes to the shadow ledger (module docstring). Holds no trust network; changes no confidence."""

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
    logger.info("AD-1426: the belief shadow ledger records at %s; nothing it records is applied", path)
    return BeliefShadowRecorder(store=store, records_store=records_store)
