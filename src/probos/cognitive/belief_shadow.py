"""AD-1426 (#2074): the belief-revision shadow recorder.

When a check detects a contradiction, the recorder writes to the shadow ledger (``BeliefShadowStore``) the change
an existing revision hook would make; no confidence, recall weight or trust value moves. ``record_divergence`` (S1)
records the AD-554 notebook divergence and applies nothing. ``record_episode_contradictions`` (S2) takes the AD-403
contradictions a dream finds: it writes the AD-871 ``contradicted_by`` link on the older episode
(``EpisodicMemory.link_contradiction``, a metadata key no recall score reads) and one row for each link it wrote.
``record_observable_mismatch`` (S3) takes the AD-583f mismatches of one Ward Room echo trace: a row for each post
and state provider that found the post's claim false. No revision hook takes a Ward Room post, so its hook is ``none``.

A divergence names neither side as wrong, so for each divergent pair the recorder writes both directions: the new
notebook contradicted by the peer's, and the peer's contradicted by the new one. Each row's figures are those of
one ``contradict_entry`` call on the tracker as it stands when the row is written; the recorder never sums rows.
"""

from __future__ import annotations

import asyncio
import hashlib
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
    TRIGGER_AD583F_MISMATCH,
    BeliefShadowRow,
    BeliefShadowStore,
)
from probos.utils.loop_yield import LoopYield  # BF-932

if TYPE_CHECKING:
    from probos.cognitive.contradiction_detector import Contradiction
    from probos.cognitive.episodic import EpisodicMemory
    from probos.cognitive.observable_state import VerificationResult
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

HOOK_NONE = "none"
"""The hook of an AD-583f row: no revision hook takes a Ward Room post (AD-444's take Records paths, AD-871's an
episode id, and a post's episode is stored after the echo trace, under a random id)."""

TARGET_WARD_ROOM_POST = "ward_room_post"
"""``target_kind`` of a Ward Room post id (a thread's first post has the thread's id)."""

# AD-1426 S3: the AD-583f keys this recorder has written, oldest first; past this many the oldest is forgotten.
_SEEN_MISMATCH_CAP = 4096

# AD-1426 S2: each link is synchronous ChromaDB work (two reads and one write), so ``record_episode_contradictions``
# gives the event loop a turn after every this many links (a count, not a time; BF-932's LoopYield).
_LINKS_PER_YIELD = 4


def _finite(value: Any) -> float | None:
    """``value`` as a float when it is a finite ``int`` or ``float``; None for anything else: a ``bool``, a string
    or bytes (numeric or not), None, a NaN, an infinity or an integer too large for a float (AD-1426 S3)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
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
        self._seen_mismatches: dict[tuple[str, str, str], None] = {}  # AD-1426 S3: written keys, oldest first
        self._mismatch_lock = asyncio.Lock()  # AD-1426 S3: held from the key check until the keys are kept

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
        ``Exception``: an exception that reaches it is logged as a warning and gives 0. A link that returns False
        gives no row for that pair; ``EpisodicMemory`` returns False, logging only at DEBUG, also when its
        collection read or write raises (``get_by_ids``, ``update_episode_metadata``). After every
        ``_LINKS_PER_YIELD``-th link the loop awaits ``asyncio.sleep(0)``: between two links, never inside one. A
        link written before a failure,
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

    async def record_observable_mismatch(
        self,
        results: Sequence[VerificationResult],
        *,
        thread_id: str,
        claim_posts: Sequence[tuple[str, str, str]],
    ) -> int:
        """Record the AD-583f mismatches of one Ward Room echo trace (``ObservableStateVerifier.verify_claims``).

        ``claim_posts`` holds ``(post id, author agent id, claim)`` for each claim the trace verified; an entry is
        kept when its post id is a non-empty ``str`` and its claim a ``str`` (an author id that is not a ``str`` is
        stored as ""). A result is used when its ``verified`` is False, its ``provider_name`` a non-empty ``str``
        and its ``claim_text`` a ``str``; it gives one row for each kept entry whose claim equals that text, so a
        call writes at most one row per kept entry and provider name, however few results the verifier returned.
        A row's key is (post id, provider name, the first 16 hex digits of the claim's SHA-256); a key already used
        in this call, or written earlier by this recorder and still among its last ``_SEEN_MISMATCH_CAP`` keys,
        gives no row. All rows go in one ``append``; the call's keys are kept only when it wrote every row. A call
        holds ``_mismatch_lock`` from that check until its keys are kept, so a call that overlaps it waits for that
        ``append`` and then checks its keys. A call whose write fails, or that is cancelled at its ``append`` (the
        ``CancelledError`` propagates), keeps no key, so the next sighting gives the row again (a second row if the
        cancelled write had committed). The lock is an ``asyncio.Lock``, bound to the first event loop on which a
        call waits for it; a call that waits for it on another loop raises inside and gives the warning and 0.
        Returns the rows written. Raises no ``Exception``: an exception that reaches it is logged as a warning and
        gives 0. No claim text and no ground-truth summary is stored.
        """
        try:
            now = self._wall_fn()
            thread = thread_id if isinstance(thread_id, str) else ""
            holders: dict[str, list[tuple[str, str]]] = {}
            for post_id, author_id, claim in claim_posts:
                if isinstance(post_id, str) and post_id and isinstance(claim, str):
                    holders.setdefault(claim, []).append((post_id, author_id if isinstance(author_id, str) else ""))
            async with self._mismatch_lock:
                rows: list[BeliefShadowRow] = []
                keys: dict[tuple[str, str, str], None] = {}
                for result in results:
                    provider, claim = result.provider_name, result.claim_text
                    if result.verified is not False or not isinstance(provider, str) or not provider or not isinstance(claim, str):
                        continue
                    digest = hashlib.sha256(claim.encode("utf-8", "surrogatepass")).hexdigest()[:16]
                    for post_id, author_id in holders.get(claim, ()):
                        key = (post_id, provider, digest)
                        if key in keys or key in self._seen_mismatches:
                            continue
                        keys[key] = None
                        rows.append(BeliefShadowRow(
                            recorded_wall=now,
                            trigger_kind=TRIGGER_AD583F_MISMATCH,
                            hook=HOOK_NONE,
                            target_kind=TARGET_WARD_ROOM_POST,
                            target_id=post_id,
                            holder=author_id,
                            confidence_before=None,
                            confidence_would_be=None,
                            would_auto_supersede=None,
                            evidence_ids=(provider,),
                            detail={
                                "thread_id": thread, "claim_digest": digest,
                                "provider_confidence": _finite(result.confidence),
                            },
                        ))
                written = await self._store.append(rows)
                if rows and written == len(rows):
                    self._seen_mismatches.update(keys)
                    while len(self._seen_mismatches) > _SEEN_MISMATCH_CAP:
                        del self._seen_mismatches[next(iter(self._seen_mismatches))]
                return written
        except Exception:
            logger.warning(
                "AD-1426: the AD-583f mismatches of one echo trace were not recorded in the belief shadow ledger",
                exc_info=True,
            )
            return 0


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
