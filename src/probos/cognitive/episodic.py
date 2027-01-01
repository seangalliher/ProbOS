"""Episodic memory — long-term storage and recall of past operations.

Uses ChromaDB for persistence and semantic similarity search via ONNX
MiniLM embeddings.  Replaces the previous SQLite + keyword-overlap
implementation (Phase 14b).
"""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import heapq
import json
import logging
import math
import re
import time
from collections.abc import AsyncIterator, Callable, Mapping
from pathlib import Path
from typing import Any

from probos.admission.seam import check_at
from probos.admission.taxonomy import EFFECT_STORE_WRITE
from probos.cycle_trace import CycleIdResolver, judge_correlation_id  # AD-1360 (#1828)
from probos.cognitive.importance_scorer import compute_importance
from probos.cognitive.affect_scorer import score_affect
from probos.cognitive.similarity import jaccard_similarity
from probos.cognitive.temporal_context import serialize_tcm_vector, deserialize_tcm_vector
from probos.cognitive.episode_archive import (
    ARCHIVE_FILENAME,
    EVICTION_MODES,
    LOOKUP_DEFAULT_LIMIT,
    ArchiveLookupResult,
    ArchiveRecord,
    EpisodeArchive,
    EpisodeArchiveConflict,
    EpisodeArchiveError,
    EpisodeArchiveIntegrityError,
    EpisodeArchiveLookups,
    EpisodeArchiveNotFound,
    EpisodeArchiveUnavailable,
    EpisodeErasureIncomplete,
    encode_payload,
    primary_agent_id,
    resolve_disposition,
)
from probos.cognitive.eviction_audit import (
    DISPOSITION_ARCHIVED,
    DISPOSITION_ERASED,
)
from probos.types import (
    AnchorFrame,
    Episode,
    EpisodeDuplicatePolicy,
    EpisodeStoreOutcome,
    EvictionDisposition,
    MemorySource,
    RecallScore,
    episode_is_self_contradicted,
    mark_contradicted,
    normalize_episode_source,
    resolve_provenance,
)
from probos.types import EBBINGHAUS_DEFAULT_STABILITY_SECONDS
from probos.substrate.vessel_clock import VesselClock, active_age
from probos.utils.loop_yield import LoopYield  # BF-932

logger = logging.getLogger(__name__)

# BF-932 (#1670): the AD-873 decay sweep gives the event loop a turn every this many episodes (a count, not a time).
_DECAY_EPISODES_PER_YIELD = 8

# AD-1340: at most one "episode archive unavailable" warning per interval.
_ARCHIVE_WARN_INTERVAL_S = 300.0
# AD-1340 R3: how long ERASE waits for an in-flight store() tail (FTS and participant inserts) before it reports
# the erase incomplete. A tail is two local SQLite writes; the bound only stops a stuck tail from hanging erasure.
_ERASE_STORE_TAIL_WAIT_S = 10.0

# AD-1340 R1: the FTS5 sidecar file, beside ``db_path``; ERASE reaches it by this name.
_FTS_FILENAME = "episode_fts.db"
# BF-902: rows the start-up FTS reconciliation reads, checks against the live collection and deletes per page.
_FTS_RECONCILE_PAGE = 500
# AD-1340 S2b (a): the most ids one capacity or dream eviction removes inside one hold of the store write lock, so a
# large eviction never holds the lock across the whole batch and a store() waits for one chunk at most.
_EVICTION_LOCK_CHUNK = 100
# AD-1340 S2b: the accessor a restore records when its caller names none (internal and test callers).
_RESTORE_DEFAULT_ACCESSOR = "episodic_memory"


@dataclasses.dataclass(frozen=True)
class RecallConfidence:
    """AD-979a: a Feeling-of-Knowing signal derived from the recall query.

    The cognitive-science framing (Hart 1965; Koriat's accessibility
    hypothesis 1993): a Feeling-of-Knowing is *computed from the accessibility*
    of partial retrieved information — not self-reported. ``recall()`` already
    computes ``similarity = 1.0 - distance`` for every candidate and then throws
    it away (a silent ``continue`` below ``relevance_threshold``). This carries
    that distribution out so a "0 returned" can be distinguished from "the best
    match was 0.65, just under the bar" (the *invisible miss*).

    Fields:
      * ``band`` — ``"strong"`` (confident recall, == what ``recall()`` returns),
        ``"weak"`` (something relevant is present but below the confident-recall
        bar — the invisible miss), or ``"none"`` (nothing usefully near).
      * ``best_similarity`` — max cosine similarity over the returned candidates
        (0.0 when none). The accessibility quantity the band is derived from.
      * ``candidate_count`` — how many candidates the vector store returned.
        ``0`` is *fast-absence* ("I have nothing on this"); ``> 0`` with a
        sub-threshold ``best_similarity`` is a *slow-gap* (a possible
        vocabulary-mismatch miss — the AD-979c hybrid-retrieval case).
      * ``query`` — the (truncated) query text, for logging/telemetry.
      * ``recall_type`` — AD-979f Tulving remember/know type for this recall
        (``"remember"`` | ``"know"`` | ``"none"``). Default ``""`` means typing
        is OFF (byte-identical); set only when ``remember_know_typing_enabled``
        and classified via :func:`classify_remember_know`.
    """

    band: str
    best_similarity: float
    candidate_count: int
    query: str
    recall_type: str = ""


def classify_recall_confidence(
    best_similarity: float,
    candidate_count: int,
    *,
    relevance_threshold: float,
    weak_floor: float,
) -> str:
    """AD-979a: pure band classifier for the recall-confidence signal.

    Accessibility-derived (Koriat) — the band is a function of the actual
    similarity distribution the store returned, never a self-report:

      * ``candidate_count <= 0``           -> ``"none"`` (fast-absence)
      * ``best_similarity >= relevance``   -> ``"strong"`` (confident recall)
      * ``best_similarity >= weak_floor``  -> ``"weak"`` (the invisible miss)
      * otherwise                          -> ``"none"`` (candidates too distant)

    Pure (no I/O); independently unit-tested.
    """
    if candidate_count <= 0:
        return "none"
    if best_similarity >= relevance_threshold:
        return "strong"
    if best_similarity >= weak_floor:
        return "weak"
    return "none"


def classify_remember_know(band: str, top_episode: Episode | None) -> str:
    """AD-979f: Tulving remember/know type for a recall (pure).

    'remember' = strong band + episodic grounding (a populated anchor frame) + not a
    reflection/semantic synthesis; 'know' = familiarity without episodic context;
    'none' = no recall. Empty inputs degrade to 'none'.
    """
    if band == "none" or top_episode is None:
        return "none"
    anchors = top_episode.anchors
    grounded = bool(
        anchors
        and (
            anchors.channel
            or anchors.participants
            or anchors.trigger_agent
            or anchors.source_timestamp
        )
    )
    if band == "strong" and grounded and top_episode.source != "reflection":
        return "remember"
    return "know"


def remember_know_phrase(recall_type: str) -> str:
    """AD-979f: short human phrase for a recall_type ('' -> '')."""
    if recall_type == "remember":
        return "I recall the specifics"
    if recall_type == "know":
        return "this feels familiar but I can't place the specifics"
    if recall_type == "none":
        return "I have no memory of this"
    return ""


_FTS_TOKEN_RE = re.compile(r"[a-z0-9]+")


def fts_or_query(query: str, *, min_token_len: int = 2) -> str:
    """AD-979c: turn a natural query into a FTS5 OR-of-keywords MATCH string.

    The dense (cosine) axis misses a memory when it was encoded under different
    vocabulary than the query (the vocabulary-mismatch gap). The sparse axis
    should surface it by ANY shared keyword, so a natural query is lowercased,
    split into alphanumeric tokens, deduped (order-preserving), and joined with
    ``OR`` (each token quoted so FTS5 treats it as a literal term, never an
    operator). Returns ``""`` when no usable token remains (the caller then
    skips the sparse axis). Pure (no I/O); independently unit-tested.
    """
    tokens = _FTS_TOKEN_RE.findall(query.lower())
    seen: set[str] = set()
    uniq: list[str] = []
    for t in tokens:
        if len(t) >= min_token_len and t not in seen:
            seen.add(t)
            uniq.append(t)
    if not uniq:
        return ""
    return " OR ".join(f'"{t}"' for t in uniq)


# AD-979e: per-episode FIFO cap on additive recall access paths. Bounds the
# reconsol_access_paths_json envelope so a hot (or adversarially re-queried)
# episode cannot grow its metadata without limit — poison-resistance via a hard
# ceiling, not a guard call.
_RECONSOL_MAX_PATHS = 8

_RECONSOL_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


def _normalize_access_terms(query: str) -> list[str]:
    """AD-979e: normalize a recall query into deduped access-path terms.

    Lowercases, extracts ``[a-z0-9]{2,}`` tokens, and dedups order-stably. The
    result is the canonical "which query reached this episode" key used both for
    de-dup (an identical normalized query is a no-op) and as the stored access
    path's ``q``. Returns ``[]`` when no usable token remains (the caller then
    refuses the capture). Pure (no I/O).
    """
    seen: set[str] = set()
    uniq: list[str] = []
    for t in _RECONSOL_TOKEN_RE.findall(query.lower()):
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


def reciprocal_rank_fusion(
    rankings: list[list[str]], *, k: int = 60
) -> list[tuple[str, float]]:
    """AD-979c: Reciprocal Rank Fusion of several ranked id lists.

    ``score(d) = sum over rankings r of 1 / (k + rank_r(d))`` with 1-based
    ranks. Rank-based (not score-based), so it fuses a cosine ranking and a
    BM25/FTS ranking without any score-scale calibration. Returns
    ``[(id, score), ...]`` sorted by score descending, ties broken by
    first-appearance order (stable). With a SINGLE ranking the output preserves
    that ranking's order exactly (``1/(k+1) > 1/(k+2) > ...``), so a disabled or
    empty sparse axis leaves the dense order byte-identical. Pure (no I/O).
    """
    scores: dict[str, float] = {}
    first_seen: dict[str, int] = {}
    seq = 0
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
            if item not in first_seen:
                first_seen[item] = seq
                seq += 1
    return sorted(scores.items(), key=lambda kv: (-kv[1], first_seen[kv[0]]))


def decide_recall_control(band: str) -> str:
    """AD-979b: pure metacognitive control policy (Nelson & Narens 1990).

    The monitor signal (the AD-979a Feeling-of-Knowing ``band``) drives a
    control action:

      * ``"strong"`` -> ``"accept"``  — confident recall, use it as-is.
      * ``"weak"``   -> ``"expand"``  — the invisible miss; something relevant
        is likely present but the query phrasing under-retrieved it, so
        re-query with reformulated/expanded variants before settling.
      * ``"none"``   -> ``"abstain"`` — genuine absence (or candidates too
        distant); expansion would only manufacture noise, so abstain honestly.

    Only ``weak`` triggers work, so the control loop adds zero cost on the happy
    path (``strong``) and on genuine absence (``none``). Pure; unit-tested.
    """
    if band == "strong":
        return "accept"
    if band == "weak":
        return "expand"
    return "abstain"


def recall_expansion_variants(query: str, *, max_n: int = 2) -> list[str]:
    """AD-979b: bounded query-expansion variants for the ``expand`` control move.

    Two complementary, cheap reformulations that bridge a query-side vocabulary
    gap (AD-979c bridges the stored side), highest-value first:
      1. a content-word "soup" — the query stripped of scaffolding/stopwords to
         its alphanumeric content tokens, which often embeds closer to a terse
         stored episode than a verbose question does, and
      2. the AD-584 question->declarative reformulation (helps Q->A recall).
    The AD-584 ``reformulate_query`` also yields a punctuation-stripped copy of
    the original; that is near-identical to the query (low expansion value), so
    only its genuinely-reformulated variant is used here. Order-preserving,
    deduped, excludes the original query, capped at ``max_n``. Pure (no I/O);
    unit-tested.
    """
    variants: list[str] = []
    original_norm = query.strip().lower()

    def _add(candidate: str) -> None:
        cand = candidate.strip()
        if cand and cand.lower() != original_norm and cand not in variants:
            variants.append(cand)

    # 1. content-word soup (lowercased, scaffolding removed) — most distinct.
    tokens = _FTS_TOKEN_RE.findall(query.lower())
    soup = " ".join(t for t in tokens if len(t) >= 2)
    _add(soup)

    # 2. the question->declarative reformulation, when it differs. reformulate_
    #    query returns [stripped] or [stripped, reformulated]; the last element
    #    is the genuine reformulation (the first is just the de-punctuated query).
    try:
        from probos.knowledge.embeddings import reformulate_query
        rq = reformulate_query(query)
        if len(rq) >= 2:
            _add(rq[-1])
    except Exception:
        logger.debug("AD-979b: reformulate_query unavailable for expansion", exc_info=True)

    return variants[:max_n]


def _episode_validity_check(episode: Episode, at_time: float) -> bool:
    """AD-579b: Check if an episode is temporally valid at a given time."""
    if episode.valid_until > 0 and episode.valid_until < at_time:
        return False
    if episode.valid_from > 0 and episode.valid_from > at_time:
        return False
    return True


@dataclasses.dataclass(frozen=True)
class _AnchorQueryView:
    """AD-607c: lightweight anchor-query shim for the recall anomaly gate.

    Mirrors the AnchorFrame attribute shape so ``score_anchor_mismatch`` can
    compare query anchors against ``Episode.anchors`` without coupling to the
    full AnchorFrame type.
    """
    watch_section: str = ""
    channel: str = ""
    department: str = ""
    trigger_agent: str = ""
    trigger_type: str = ""
    thread_id: str = ""
    # Backward-compatible dimension attrs (used by tests/helpers that pass
    # generic dimension names rather than AnchorFrame attribute names).
    temporal: str = ""
    spatial: str = ""
    social: str = ""
    causal: str = ""
    evidential: str = ""

# BF-289: ChromaDB 1.5.8 caps single-call batch size at 5461. All
# full-collection migration writes MUST chunk through this constant.
# 2000 keeps a generous safety margin and survives Chroma version
# bumps that might lower the cap further.
_MIGRATION_BATCH_SIZE = 2000


async def _iter_collection_pages(
    collection: Any,  # ChromaDB Collection
    *,
    include: list[str],
    page_size: int | None = None,
) -> "AsyncIterator[dict[str, Any]]":
    """AD-818a: stream a ChromaDB collection one bounded page at a time.

    Each page is fetched via ``asyncio.to_thread`` so (1) only one page is
    resident in memory at a time (problem #2) and (2) the event loop yields
    between pages, letting ``asyncio.wait_for`` cancel a long migration at a
    page boundary (problem #3).

    Yields the raw ChromaDB ``get`` result dict for each non-empty page
    (keys: ``ids`` plus whatever was requested in ``include``). Stops when a
    page returns fewer than the effective page size ids (the last page) or
    zero ids.

    R1: ``page_size`` defaults to ``None`` and the module global
    ``_MIGRATION_BATCH_SIZE`` is read INSIDE the body (call time), NOT bound as
    a default-argument value (def time). This is what lets tests monkeypatch
    ``episodic._MIGRATION_BATCH_SIZE`` to a small value and actually force
    multi-page behavior. Do NOT write ``page_size: int = _MIGRATION_BATCH_SIZE``.

    Rec2 — OFFSET-STABILITY PRECONDITION: this design writes page k before
    reading page k+1 (the old code read everything first). That is only safe
    because the three callers either ``upsert`` existing ids IN PLACE (no add,
    no delete, no reorder of the row set being paginated) or write to a
    separate sidecar. ChromaDB does not formally contract ``.get()`` ordering,
    so any future caller that ADDS or DELETES collection rows mid-iteration
    would make ``offset`` skip/double-read and must NOT use this helper.
    """
    effective = page_size if page_size is not None else _MIGRATION_BATCH_SIZE
    offset = 0
    while True:
        page = await asyncio.to_thread(
            collection.get, include=include, limit=effective, offset=offset
        )
        ids = (page or {}).get("ids") or []
        if not ids:
            return
        yield page
        # Rec3: at an exact multiple (e.g. 2N rows, page_size N) this does one
        # final get(offset=2N) returning zero ids before the `if not ids`
        # return above — correct (no dup, no infinite loop). Do NOT "optimize"
        # this `len(ids) < effective` early-return away.
        if len(ids) < effective:
            return
        offset += effective


# ---------------------------------------------------------------------------
# AD-873: Ebbinghaus episode decay helpers (pure; no I/O)
# ---------------------------------------------------------------------------

# Each unit of positive ACT-R activation (AD-567d recency+frequency
# reinforcement signal) grows an episode's stability by this fraction, so
# frequently/recently recalled memories accrue stability and decay slower
# (spaced repetition). Conservative so a single recall does not over-cement.
_STABILITY_REINFORCEMENT_GAIN: float = 0.25


def decayed_strength(strength: float, stability: float, delta_seconds: float) -> float:
    """AD-873: Ebbinghaus retention curve ``S(t) = S0 * e^(-dt/stability)``.

    ``strength`` is the baseline retention ``S0`` (1.0 = freshly encoded),
    ``stability`` is the decay time-constant in seconds, and ``delta_seconds``
    is the elapsed time ``dt`` since encoding/last reinforcement. Larger
    stability => slower decay. Pure (no I/O).

    Guards: a non-positive ``stability`` has no usable decay constant, and a
    non-positive ``delta_seconds`` means no elapsed time — both return
    ``strength`` unchanged.
    """
    if stability <= 0.0:
        return strength
    if delta_seconds <= 0.0:
        return strength
    return strength * math.exp(-delta_seconds / stability)


def reinforced_stability(stability: float, activation: float) -> float:
    """AD-873: Grow ``stability`` from the AD-567d reinforcement signal.

    Frequently/recently recalled episodes have higher ACT-R ``activation``
    (``ln(sum age^-d)``) and accrue stability, so they decay slower (spaced
    repetition). Monotonic non-decreasing in ``activation``. Never shrinks:
    a non-finite or non-positive ``activation`` (stale or never-accessed —
    the tracker returns ``-inf``) returns ``stability`` unchanged. Pure (no
    I/O).
    """
    if stability <= 0.0:
        return stability
    if not math.isfinite(activation) or activation <= 0.0:
        return stability
    return stability * (1.0 + _STABILITY_REINFORCEMENT_GAIN * activation)


# ---------------------------------------------------------------------------
# BF-103: Sovereign ID resolution helpers (DRY — one place for all callers)
# ---------------------------------------------------------------------------

def resolve_sovereign_id(agent: Any) -> str:
    """Resolve an agent's sovereign_id, falling back to agent.id if unavailable.

    This is the ONLY correct way to get an agent ID for episode storage.
    All episode agent_ids_json entries MUST use sovereign_id.
    """
    return getattr(agent, 'sovereign_id', None) or getattr(agent, 'id', str(agent))


def resolve_sovereign_id_from_slot(slot_id: str, identity_registry: Any) -> str:
    """Resolve a slot ID to a sovereign ID via the identity registry.

    Used during episode storage when only a slot_id string is available
    (not an agent object). Returns slot_id unchanged if no mapping found.
    """
    if not identity_registry:
        return slot_id
    cert = identity_registry.get_by_slot(slot_id)
    if cert:
        return cert.agent_uuid
    return slot_id


def resolve_sovereign_id_from_registry(agent_id: str, registry: Any) -> str:
    """BF-992: the id an agent's episodes carry, for a caller that holds a slot id and the agent registry.

    The registry is keyed by slot id; the agent it returns answers through ``resolve_sovereign_id``
    (its sovereign id, else its slot id). An id the registry does not hold, such as one that is
    already a sovereign id, and a missing registry return the id unchanged.
    """
    agent = registry.get(agent_id) if registry is not None else None
    if agent is None:
        return agent_id
    return resolve_sovereign_id(agent)


async def migrate_episode_agent_ids(
    episodic_memory: "EpisodicMemory",
    identity_registry: Any,
) -> int:
    """Migrate episode agent_ids from slot IDs to sovereign IDs.

    Scans all episodes in ChromaDB. For each agent_id in agent_ids_json,
    checks if it's a slot ID with a known sovereign_id mapping. If so,
    replaces the slot ID with the sovereign_id.

    Returns the number of episodes updated.
    """
    if not episodic_memory or not episodic_memory._collection:
        return 0
    if not identity_registry:
        return 0

    t0 = time.time()
    migrated = 0

    try:
        async for page in _iter_collection_pages(
            episodic_memory._collection, include=["metadatas", "documents"]
        ):
            ids_list = page.get("ids") or []
            metadatas = page.get("metadatas", [])
            documents = page.get("documents", [])

            # Collect batch for single upsert (BF-134: avoid per-episode round-trips)
            batch_ids: list[str] = []
            batch_metas: list[dict] = []
            batch_docs: list[str] = []

            for i, ep_id in enumerate(ids_list):
                meta = metadatas[i] if i < len(metadatas) else {}
                agent_ids_json = meta.get("agent_ids_json", "[]")
                try:
                    agent_ids = json.loads(agent_ids_json)
                except (json.JSONDecodeError, TypeError):
                    continue

                changed = False
                new_ids: list[str] = []
                for aid in agent_ids:
                    resolved = resolve_sovereign_id_from_slot(aid, identity_registry)
                    new_ids.append(resolved)
                    if resolved != aid:
                        changed = True

                if changed:
                    meta["agent_ids_json"] = json.dumps(new_ids)
                    doc = documents[i] if i < len(documents) else ""
                    # Recompute content hash after agent ID migration (AD-541e)
                    ep = EpisodicMemory._metadata_to_episode(ep_id, doc or "", meta)
                    meta["content_hash"] = compute_episode_hash(ep)
                    batch_ids.append(ep_id)
                    batch_metas.append(meta)
                    batch_docs.append(doc or "")

            # AD-818a: write this page's batch before fetching the next page so
            # only one page is resident at a time (problem #2) and the loop
            # yields between pages (problem #3). BF-289: page_size (2000) is
            # already <= ChromaDB's per-call cap (5461 in 1.5.8), so each page
            # is a single upsert. Per-page failure is logged but does NOT abort
            # the migration — committed pages persist so a re-run only needs to
            # redo the failed slice.
            if batch_ids:
                try:
                    await asyncio.to_thread(
                        episodic_memory._collection.upsert,
                        ids=batch_ids,
                        metadatas=batch_metas,
                        documents=batch_docs,
                    )
                    migrated += len(batch_ids)
                except Exception:
                    logger.warning(
                        "BF-103: page upsert of %d candidates failed during "
                        "sovereign-ID migration; continuing with remaining pages",
                        len(batch_ids),
                        exc_info=True,
                    )
                    continue

        elapsed = time.time() - t0
        if migrated > 0:
            logger.info(
                "BF-103: Migrated %d episodes from slot IDs to sovereign IDs (%.1fs)",
                migrated, elapsed,
            )
        else:
            logger.debug("BF-103: No episodes needed migration (%.1fs)", elapsed)
    except Exception:
        logger.warning("BF-103: Episode ID migration failed", exc_info=True)

    return migrated


async def migrate_anchor_metadata(episodic_memory: "EpisodicMemory") -> int:
    """AD-570: Promote anchor fields to top-level metadata for ChromaDB filtering.

    One-time startup migration. Scans all episodes. For each episode that has
    anchors_json but is missing anchor_department, extracts key anchor fields
    and writes them as top-level metadata via upsert.

    Follows BF-103 migration pattern. Returns count of episodes updated.
    """
    if not episodic_memory or not episodic_memory._collection:
        return 0

    t0 = time.time()
    migrated = 0

    try:
        async for page in _iter_collection_pages(
            episodic_memory._collection, include=["metadatas", "documents"]
        ):
            ids_list = page.get("ids") or []
            metadatas = page.get("metadatas", [])
            documents = page.get("documents", [])

            # Collect batch for single upsert (BF-134: avoid per-episode round-trips)
            batch_ids: list[str] = []
            batch_metas: list[dict] = []
            batch_docs: list[str] = []

            for i, ep_id in enumerate(ids_list):
                meta = metadatas[i] if i < len(metadatas) else {}
                # BF-134: Check for the newest promoted field, not just any promoted field.
                # Episodes migrated by AD-570 have anchor_department but lack anchor_watch_section.
                if "anchor_watch_section" in meta:
                    continue  # Already has all promoted fields

                anchors_json = meta.get("anchors_json", "")
                anchor_department = ""
                anchor_channel = ""
                anchor_trigger_type = ""
                anchor_trigger_agent = ""
                anchor_watch_section = ""

                if anchors_json:
                    try:
                        anchors_data = json.loads(anchors_json)
                        anchor_department = anchors_data.get("department", "") or ""
                        anchor_channel = anchors_data.get("channel", "") or ""
                        anchor_trigger_type = anchors_data.get("trigger_type", "") or ""
                        anchor_trigger_agent = anchors_data.get("trigger_agent", "") or ""
                        anchor_watch_section = anchors_data.get("watch_section", "") or ""
                    except (json.JSONDecodeError, TypeError):
                        pass

                meta["anchor_department"] = anchor_department
                meta["anchor_channel"] = anchor_channel
                meta["anchor_trigger_type"] = anchor_trigger_type
                meta["anchor_trigger_agent"] = anchor_trigger_agent
                meta["anchor_watch_section"] = anchor_watch_section

                batch_ids.append(ep_id)
                batch_metas.append(meta)
                batch_docs.append(documents[i] if i < len(documents) else "")

            # AD-818a: write this page's batch before fetching the next page.
            # BF-289: page_size (2000) is already <= ChromaDB's per-call cap, so
            # each page is a single upsert. Per-page failure is logged but does
            # NOT abort the migration.
            if batch_ids:
                docs_clean = [d or "" for d in batch_docs]
                try:
                    await asyncio.to_thread(
                        episodic_memory._collection.upsert,
                        ids=batch_ids,
                        metadatas=batch_metas,
                        documents=docs_clean,
                    )
                    migrated += len(batch_ids)
                except Exception:
                    logger.warning(
                        "AD-570: page upsert of %d candidates failed during "
                        "anchor metadata migration; continuing with remaining pages",
                        len(batch_ids),
                        exc_info=True,
                    )
                    continue

        elapsed = time.time() - t0
        if migrated > 0:
            logger.info(
                "AD-570: Promoted anchor metadata for %d episodes (%.1fs)",
                migrated, elapsed,
            )
        else:
            logger.debug("AD-570: No episodes needed anchor metadata migration (%.1fs)", elapsed)
    except Exception:
        logger.warning("AD-570: Anchor metadata migration failed", exc_info=True)

    return migrated


async def migrate_embedding_model(
    episodic_memory: "EpisodicMemory",
    model_name: str,
    active_backend_id: str,
) -> int:
    """AD-584: Re-embed all episodes when the embedding model changes.

    Checks collection metadata for stored model name. If missing or different
    from the active model, deletes and recreates the collection with the new
    embedding function, re-adding all existing documents in batches.

    Must run AFTER collection creation, BEFORE any queries.
    Returns count of re-embedded episodes (0 if no migration needed).
    """
    if not episodic_memory or not episodic_memory._collection:
        return 0
    if not episodic_memory._client:
        return 0

    collection = episodic_memory._collection
    stored_model = ""
    stored_backend_id = ""
    try:
        meta = collection.metadata or {}
        stored_model = meta.get("embedding_model", "")
        stored_backend_id = meta.get("embedding_backend_id", "")
    except Exception:
        pass

    if stored_model == model_name and stored_backend_id == active_backend_id:
        logger.debug(
            "AD-584: Embedding backend unchanged (%s, %s), skipping migration",
            model_name,
            active_backend_id,
        )
        return 0

    t0 = time.time()
    migrated = 0

    try:
        # Read all existing documents. A conflicted source was opened with an
        # explicit None EF in start(), so only raw count/get operations occur.
        existing = collection.get(include=["documents", "metadatas"])
        ids = existing.get("ids") or []
        documents = existing.get("documents") or []
        metadatas = existing.get("metadatas") or []

        # Keep the source conflict-qualified until a fully rebuilt active
        # collection has been populated and verified by successful adds.
        source_meta = {
            key: value
            for key, value in (collection.metadata or {}).items()
            if not key.startswith("hnsw:")
        }
        collection.modify(
            metadata={
                **source_meta,
                "embedding_model": "__ef_conflict__",
                "embedding_backend_id": "__ef_conflict__",
            }
        )

        from probos.knowledge.embeddings import get_collection_embedding_function

        episodic_memory._client.delete_collection("episodes")
        ef = get_collection_embedding_function()
        episodic_memory._collection = episodic_memory._client.get_or_create_collection(
            name="episodes",
            embedding_function=ef,
            metadata={
                "hnsw:space": "cosine",
                "embedding_model": "__ef_conflict__",
                "embedding_backend_id": "__ef_conflict__",
                "hnsw:sync_threshold": int(episodic_memory._hnsw_sync_threshold),
                "hnsw:batch_size": int(episodic_memory._hnsw_batch_size),
            },
        )

        # Re-add in batches of 100. An add failure propagates to the startup
        # wrapper; the recreated collection remains conflict-qualified.
        batch_size = 100
        for start in range(0, len(ids), batch_size):
            end = min(start + batch_size, len(ids))
            batch_ids = ids[start:end]
            batch_docs = [d or "" for d in documents[start:end]]
            batch_metas = metadatas[start:end]
            episodic_memory._collection.add(
                ids=batch_ids,
                documents=batch_docs,
                metadatas=batch_metas,
            )

        rebuilt_meta = {
            key: value
            for key, value in (episodic_memory._collection.metadata or {}).items()
            if not key.startswith("hnsw:")
        }
        episodic_memory._collection.modify(
            metadata={
                **rebuilt_meta,
                "embedding_model": model_name,
                "embedding_backend_id": active_backend_id,
            }
        )
        episodic_memory._embedding_conflict_detected = False

        migrated = len(ids)
        elapsed = time.time() - t0
        logger.info(
            "AD-584: Re-embedded %d episodes with model=%s backend=%s (%.1fs)",
            migrated,
            model_name,
            active_backend_id,
            elapsed,
        )
    except Exception:
        logger.exception(
            "AD-584: embedding migration failed; collection remains conflict-qualified "
            "and the startup wrapper will retry without recording success"
        )
        raise

    return migrated


async def migrate_participant_index(
    episodic_memory: "EpisodicMemory",
) -> int:
    """AD-570b: Backfill participant index from existing episodes.

    Reads agent_ids_json and anchors_json from all episodes,
    populates the participant index sidecar.
    """
    if not episodic_memory or not episodic_memory._collection:
        return 0
    if not episodic_memory._participant_index:
        return 0

    t0 = time.time()
    migrated = 0
    async for page in _iter_collection_pages(
        episodic_memory._collection, include=["metadatas"]
    ):
        ids = page.get("ids") or []
        metas = page.get("metadatas") or []

        page_batch = []
        for ep_id, meta in zip(ids, metas):
            # Parse agent_ids
            try:
                agent_ids = json.loads(meta.get("agent_ids_json", "[]"))
            except (json.JSONDecodeError, TypeError):
                agent_ids = []

            # Parse participants from anchors
            participants: list[str] = []
            anchors_raw = meta.get("anchors_json", "")
            if anchors_raw:
                try:
                    anchors_dict = json.loads(anchors_raw)
                    participants = anchors_dict.get("participants", [])
                except (json.JSONDecodeError, TypeError):
                    pass

            if agent_ids or participants:
                page_batch.append((ep_id, agent_ids, participants))

        # AD-818a: write this page's batch before fetching the next page.
        # record_episode_batch is already async, so no to_thread. R2: NO new
        # try/except — a failure here propagates to _run_one_migration's
        # honest-degrade wrapper exactly as today (wrapping it would hide a
        # failure that currently aborts the migration).
        if page_batch:
            await episodic_memory._participant_index.record_episode_batch(page_batch)
        # R3: accumulate the count of participating episodes across pages and
        # return that total — do NOT return record_episode_batch's return value.
        migrated += len(page_batch)

    elapsed = time.time() - t0
    logger.info("AD-570b: Participant index populated for %d episodes in %.1fs", migrated, elapsed)
    return migrated


async def migrate_enriched_embedding(
    episodic_memory: "EpisodicMemory",
) -> int:
    """AD-605: Re-embed all episodes with enriched document text.

    Reads all episodes, rebuilds documents via _prepare_document(), and
    re-adds with enriched text. Also populates the user_input metadata
    field for backward compatibility.

    AD-818a-2: streamed one bounded page at a time via
    ``_iter_collection_pages`` so only one page is resident in memory and the
    event loop yields between pages (lets ``_run_one_migration``'s
    ``asyncio.wait_for`` cancel at a page boundary). Each page is re-embedded
    with ONE batched in-place ``collection.update`` (offset-stable: update
    rewrites rows in place, so the pagination offset stays valid).

    Must run AFTER collection creation, BEFORE any queries.
    Returns count of re-embedded episodes (0 if no migration needed).
    """
    if not episodic_memory or not episodic_memory._collection:
        return 0

    collection = episodic_memory._collection
    meta = collection.metadata or {}
    version = meta.get("enriched_embedding_version", 0)

    if version >= 1:
        logger.debug("AD-605: Enriched embedding already applied (v%d), skipping", version)
        return 0

    t0 = time.time()
    migrated = 0

    try:
        async for page in _iter_collection_pages(
            collection, include=["documents", "metadatas"]
        ):
            ids = page.get("ids") or []
            documents = page.get("documents") or []
            metadatas = page.get("metadatas") or []

            page_ids: list[str] = []
            page_docs: list[str] = []
            page_metas: list[dict] = []

            for i, ep_id in enumerate(ids):
                ep_meta = metadatas[i] or {}
                original_doc = documents[i] or ""

                # Store original user_input if not already present
                if "user_input" not in ep_meta:
                    ep_meta["user_input"] = original_doc

                # Reconstruct minimal Episode for _prepare_document
                anchors_raw = ep_meta.get("anchors_json", "")
                anchors = AnchorFrame(**json.loads(anchors_raw)) if anchors_raw else None
                enriched_doc = EpisodicMemory._prepare_document(
                    Episode(
                        id=ep_id,
                        timestamp=float(ep_meta.get("timestamp", 0.0)),
                        user_input=original_doc,
                        dag_summary={},
                        outcomes=[],
                        agent_ids=[],
                        duration_ms=0.0,
                        anchors=anchors,
                    )
                )
                page_ids.append(ep_id)
                page_docs.append(enriched_doc)
                page_metas.append(ep_meta)

            # AD-818a-2: ONE batched in-place update per page (not per episode).
            # to_thread keeps the event loop responsive between pages so the
            # _run_one_migration wait_for can cancel at a page boundary.
            if page_ids:
                await asyncio.to_thread(
                    collection.update,
                    ids=page_ids,
                    documents=page_docs,
                    metadatas=page_metas,
                )
                migrated += len(page_ids)

        # Mark migration complete UNCONDITIONALLY (also covers the empty
        # collection: the async-for yields nothing and migrated stays 0).
        # Filter out ChromaDB internal keys (hnsw:space etc.) to avoid
        # "Changing the distance function" ValueError on modify().
        safe_meta = {k: v for k, v in meta.items() if not k.startswith("hnsw:")}
        collection.modify(metadata={**safe_meta, "enriched_embedding_version": 1})
        elapsed = time.time() - t0
        logger.info("AD-605: Re-embedded %d episodes with enriched text (%.1fs)", migrated, elapsed)
    except Exception:
        logger.warning("AD-605: Enriched embedding migration failed (non-fatal)", exc_info=True)

    return migrated


async def sweep_hash_integrity(
    episodic_memory: "EpisodicMemory",
    max_episodes: int = 200,
) -> int:
    """BF-207: Proactive hash integrity sweep on startup.

    Scans the most recent episodes and auto-heals any content hash
    mismatches left by an unclean shutdown. Runs AFTER all other
    migrations (BF-103, AD-570, AD-584, AD-605) which may change
    metadata that affects the hash.

    max_episodes=200 covers approximately 10 minutes of busy session
    activity. Crashed shutdowns typically only leave the last few
    episodes stale, but the generous budget costs little (sub-second
    for 200 episodes).

    AD-818a-2: streamed one bounded page at a time via
    ``_iter_collection_pages`` (problem #2). ChromaDB's .get() returns rows
    in INSERTION order, not timestamp order, so we cannot simply take the
    first page — every page is scanned and a bounded size-``max_episodes``
    min-heap retains only the newest episodes by timestamp. The heap is
    drained newest-first so the batched update lists episodes in descending
    (timestamp, seq) order, matching the pre-pagination sweep. Honest-degrade
    is owned by the _run_one_migration wrapper at the call site, so this
    function no longer swallows exceptions internally.

    Returns the number of episodes healed.
    """
    if not episodic_memory or not episodic_memory._collection:
        return 0

    collection = episodic_memory._collection

    # AD-818a-2: bounded min-heap keeps only the newest `max_episodes` episodes
    # resident while streaming. Heap entry: (timestamp, seq, ep_id, meta, doc).
    # `seq` is a monotonic int tiebreaker so heap comparison never falls through
    # to comparing dicts/None when timestamps are equal.
    heap: list[tuple[float, int, str, dict, str]] = []
    seq = 0
    async for page in _iter_collection_pages(
        collection, include=["metadatas", "documents"]
    ):
        ids_list = page.get("ids") or []
        metadatas = page.get("metadatas") or []
        documents = page.get("documents") or []
        for i, ep_id in enumerate(ids_list):
            meta = metadatas[i] if i < len(metadatas) else None
            doc = documents[i] if i < len(documents) else ""
            ts = float(meta.get("timestamp", 0)) if meta else 0.0
            heapq.heappush(heap, (ts, seq, ep_id, meta, doc))
            seq += 1
            if len(heap) > max_episodes:
                heapq.heappop(heap)  # evict oldest

    # Drain newest-first so the batched update lists episodes in descending
    # (timestamp, seq) order — REQUIRED for parity with the pre-pagination sweep.
    ordered = sorted(heap, key=lambda t: (t[0], t[1]), reverse=True)

    batch_ids: list[str] = []
    batch_metas: list[dict] = []

    for _ts, _seq, ep_id, meta, doc in ordered:
        if not meta:
            continue
        stored_hash = meta.get("content_hash", "")
        if not stored_hash:
            continue  # Legacy episode — no hash to verify

        ep = EpisodicMemory._metadata_to_episode(ep_id, doc or "", meta)
        recomputed = compute_episode_hash(ep)

        if recomputed != stored_hash:
            updated_meta = dict(meta)
            updated_meta["content_hash"] = recomputed
            updated_meta["_hash_v"] = _HASH_VERSION
            batch_ids.append(ep_id)
            batch_metas.append(updated_meta)

    # Batch update — ChromaDB's .update() accepts arrays natively
    healed = 0
    if batch_ids:
        collection.update(
            ids=batch_ids,
            metadatas=batch_metas,
        )
        healed = len(batch_ids)

    return healed


# ---------------------------------------------------------------------------
# AD-541e: Episode content hashing — cryptographic tamper detection
# ---------------------------------------------------------------------------

def compute_episode_hash(episode: Episode) -> str:
    """Compute SHA-256 content hash for an episode.

    Uses canonical JSON serialization (sorted keys, compact separators)
    following the Identity Ledger pattern (identity.py:135-148).

    Includes all content fields. Excludes:
    - id (document key, not content)
    - embedding (computed by ChromaDB, not original content)

    Values are normalized to match _episode_to_metadata storage coercions
    so the hash survives the ChromaDB round-trip.
    """
    content = {
        "timestamp": round(float(episode.timestamp or 0.0), 6),
        "user_input": episode.user_input,
        "dag_summary": episode.dag_summary,
        "outcomes": episode.outcomes,
        "reflection": episode.reflection or "",
        "agent_ids": episode.agent_ids,
        "duration_ms": float(episode.duration_ms),
        "shapley_values": episode.shapley_values,
        "trust_deltas": episode.trust_deltas,
        # BF-1043 (#2072): the label the store writes, so a source that names nothing hashes as "unknown".
        "source": normalize_episode_source(episode.source),
    }
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _is_expected_reflection_replay(existing: Episode, incoming: Episode) -> bool:
    """Return whether two episodes are the same deterministic AD-599 reflection."""
    try:
        if existing.id != incoming.id:
            return False
        reflection_id = re.fullmatch(r"reflection-[0-9a-f]{16}", existing.id)
        if reflection_id is None:
            return False

        for episode in (existing, incoming):
            expected_suffix = hashlib.sha256(
                episode.user_input.encode("utf-8")
            ).hexdigest()[:16]
            if episode.id != f"reflection-{expected_suffix}":
                return False
            if episode.reflection != episode.user_input:
                return False
            if episode.source != MemorySource.REFLECTION.value:
                return False
            if episode.anchors is None:
                return False
            if episode.anchors.trigger_type != "dream_consolidation":
                return False
            if episode.dag_summary.get("type") != "reflection":
                return False
            if episode.dag_summary.get("source") != "dream_consolidation":
                return False
            if episode.outcomes != []:
                return False
            if episode.duration_ms != 0.0:
                return False
            if episode.shapley_values != {}:
                return False
            if episode.trust_deltas != []:
                return False

        if existing.user_input != incoming.user_input:
            return False
        if existing.reflection != incoming.reflection:
            return False
        existing_fingerprint = compute_episode_hash(
            dataclasses.replace(existing, timestamp=0.0)
        )
        incoming_fingerprint = compute_episode_hash(
            dataclasses.replace(incoming, timestamp=0.0)
        )
        return existing_fingerprint == incoming_fingerprint
    except (AttributeError, TypeError, ValueError):
        return False


_HASH_VERSION = 2  # Current hash normalization version


def _verify_episode_hash(
    episode: Episode,
    stored_hash: str,
    metadata: dict | None = None,
    collection: Any = None,
) -> bool:
    """Verify an episode's content matches its stored hash.

    Returns True if hash matches or no hash stored (legacy episode).
    Returns False only on hash mismatch (potential tampering).

    If collection is provided and the episode was stored with an older
    hash version (_hash_v < _HASH_VERSION), auto-heals the stale hash.
    """
    if not stored_hash:
        return True  # Legacy episode — no hash to verify
    recomputed = compute_episode_hash(episode)
    if recomputed != stored_hash:
        stored_v = metadata.get("_hash_v", 0) if metadata else 0
        # Auto-heal: update stale hash from version upgrade OR shutdown race (BF-207).
        # Shutdown can leave ChromaDB in a state where metadata doesn't match
        # the hash computed at store time. The data in ChromaDB is authoritative
        # (it's what will be used), so recompute the hash to match.
        if collection and metadata:
            try:
                updated_meta = dict(metadata)
                updated_meta["content_hash"] = recomputed
                updated_meta["_hash_v"] = _HASH_VERSION
                collection.update(
                    ids=[episode.id],
                    metadatas=[updated_meta],
                )
                if stored_v < _HASH_VERSION:
                    logger.info(
                        "AD-541e: Auto-healed hash v%d->v%d for episode %s",
                        stored_v, _HASH_VERSION, episode.id[:8],
                    )
                else:
                    logger.warning(
                        "BF-207: Repaired hash mismatch for episode %s "
                        "(likely shutdown race — stored=%s recomputed=%s)",
                        episode.id[:8], stored_hash[:12], recomputed[:12],
                    )
                return True
            except Exception:
                logger.debug("Auto-heal failed for %s", episode.id[:8], exc_info=True)
        # No collection available — can't heal, log warning only
        logger.warning(
            "Episode %s hash mismatch (v%d): stored=%s recomputed=%s",
            episode.id[:8] if episode.id else "unknown",
            stored_v, stored_hash[:12], recomputed[:12],
        )
        return False
    return True


def resolve_recall_tier_params(
    tier: str,
    tier_config: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Resolve recall parameters for a given tier (AD-462c).

    Returns dict with keys: k, context_budget, anchor_confidence_gate,
    use_salience_weights, cross_department_anchors.
    Falls back to 'enhanced' tier defaults if tier not found.
    """
    defaults: dict[str, dict[str, Any]] = {
        "basic": {"k": 3, "context_budget": 1500, "anchor_confidence_gate": 0.0, "use_salience_weights": False, "cross_department_anchors": False},
        "enhanced": {"k": 5, "context_budget": 4000, "anchor_confidence_gate": 0.3, "use_salience_weights": True, "cross_department_anchors": False},
        "full": {"k": 8, "context_budget": 6000, "anchor_confidence_gate": 0.3, "use_salience_weights": True, "cross_department_anchors": True},
        "oracle": {"k": 10, "context_budget": 8000, "anchor_confidence_gate": 0.2, "use_salience_weights": True, "cross_department_anchors": True},
    }
    source = tier_config if tier_config else defaults
    return source.get(tier, source.get("enhanced", defaults["enhanced"]))


def _metadata_by_id(ids: list[str], metadatas: Any) -> dict[str, dict]:
    metas = list(metadatas or [])
    return {eid: (dict(metas[i] or {}) if i < len(metas) else {}) for i, eid in enumerate(ids)}


async def _delete_fts_rows(db: Any, ids: list[str]) -> bool:
    """AD-1340 R1: delete each id's FTS row independently; True only if every one and the commit succeeded.

    BF-902: a failure is reported once at WARNING with the count of ids left uncleaned; the start-up
    FTS reconciliation removes rows that name no live episode.
    """
    uncleaned = 0
    for eid in ids:
        try:
            await db.execute("DELETE FROM episode_fts WHERE episode_id = ?", (eid,))
        except Exception:
            logger.debug("AD-567b: FTS5 cleanup failed for %s", eid[:8], exc_info=True)
            uncleaned += 1  # keep sweeping the remaining ids
    committed = True
    try:
        await db.commit()
    except Exception:
        logger.debug("AD-567b: FTS5 cleanup commit failed", exc_info=True)
        committed = False  # a failed commit is a failure even when there were no ids
        uncleaned = len(ids)  # nothing this sweep deleted is durable
    if uncleaned or not committed:
        logger.warning(
            "BF-902: FTS5 cleanup could not clear %d of %d episode id(s); "
            "the start-up FTS reconciliation removes rows that name no live episode",
            uncleaned, len(ids),
        )
    return committed and uncleaned == 0


async def _store_tails_finished(events: list[asyncio.Event]) -> bool:
    """AD-1340 R3: wait (bounded) for in-flight store() tails; False if one did not finish in time."""
    try:
        await asyncio.wait_for(
            asyncio.gather(*(event.wait() for event in events)), timeout=_ERASE_STORE_TAIL_WAIT_S,
        )
    except asyncio.TimeoutError:
        logger.error(
            "AD-1340: %d store tail(s) of an erased episode did not finish within %.1fs; the erase is incomplete",
            len(events), _ERASE_STORE_TAIL_WAIT_S,
        )
        return False
    return True


def _unchanged_since_archived(
    collection: Any, ids: list[str], archived: Mapping[str, ArchiveRecord],
) -> list[str]:
    """AD-1340 S2b (c): the ids whose live record still encodes to exactly the payload just archived.

    Synchronous on purpose: the caller deletes on its next statement, with no await in between, so no metadata
    update can land between this re-read and the delete. An id whose document or metadata changed after the
    archive snapshot stays live, and its next eviction archives the current payload (the R1 upsert). An id no
    longer live is not deleted again. A failed re-read keeps every id live: growth, never loss.
    """
    try:
        current = collection.get(ids=list(ids), include=["documents", "metadatas"])
    except Exception as exc:
        logger.warning(
            "AD-1340 S2b: the re-read before an eviction delete failed (%s); %d archived episode(s) stay live",
            type(exc).__name__, len(ids),
        )
        return []
    got_ids = list((current or {}).get("ids") or [])
    docs = list((current or {}).get("documents") or [])
    metas = _metadata_by_id(got_ids, (current or {}).get("metadatas"))
    unchanged: set[str] = set()
    for i, eid in enumerate(got_ids):
        snapshot = archived.get(eid)
        live = ArchiveRecord(episode_id=eid, document=(docs[i] if i < len(docs) else "") or "", metadata=metas[eid])
        try:
            same = snapshot is not None and encode_payload(live) == encode_payload(snapshot)
        except (TypeError, ValueError):
            same = False  # AD-1340 S2b (c): a record that no longer encodes is not the one archived
        if same:
            unchanged.add(eid)
    changed = len(set(got_ids) - unchanged)
    if changed:
        logger.warning(
            "AD-1340 S2b: %d episode(s) changed after their archive snapshot and stay live; "
            "their next eviction archives the change", changed,
        )
    return [eid for eid in ids if eid in unchanged]


def _require_same_collection(current: Any, bound: Any) -> None:
    """AD-1340 S2b: a restore bound to one live collection stops, typed, once stop() (or a restart) replaced it."""
    if current is not bound:
        raise EpisodeArchiveUnavailable("episode_restore_interrupted_by_stop")


def _restore_add_may_have_landed(collection: Any, episode_id: str) -> bool:
    """AD-1340 S2b A1: after a live add raised, whether the id may be live; a store that cannot answer counts as may."""
    try:
        found = collection.get(ids=[episode_id], include=[])
    except Exception:
        return True
    return bool(found and found.get("ids"))


async def _erase_store_file(kind: str, path: str | None, ids: list[str]) -> bool:
    """AD-1340 R1: ERASE through the sidecar's own class when no open handle is wired.

    Never creates the file: an undeclared path or a missing file means nothing
    was ever written there. A file that cannot be opened or cleared returns False.
    """
    if not path or not Path(path).exists():
        return True  # undeclared, or no file: nothing was ever written there
    store: Any = None
    try:
        if kind == "activation":
            from probos.cognitive.activation_tracker import ActivationTracker
            store = ActivationTracker(db_path=path)
            await store.start()
            await store.delete_episode_accesses(ids)
        else:
            from probos.cognitive.participant_index import ParticipantIndex
            store = ParticipantIndex(db_path=path)
            await store.start()
            await store.delete_episodes(ids)
    except Exception:
        logger.error(
            "AD-1340: erasure could not open or clear the unwired %s store at %s; "
            "the erase will report it incomplete", kind, path, exc_info=True,
        )
        return False  # the store file holds rows ERASE could not clear
    finally:
        if store is not None:
            try:
                await store.stop()
            except Exception:
                logger.debug("AD-1340: closing the erasure handle on %s failed", path, exc_info=True)
    return True


def _sole_agent_id(episode: Episode) -> str | None:
    """AD-1346 M3e4b (D232): the id ``store`` presents to its store-write check: the episode's one agent id, else None.

    An episode that names no agent, or more than one, presents None, so the check compares no principal. It reads
    ``agent_ids`` with ``getattr`` and a default, as D127 reads a request's ``agent_id``.
    """
    ids = getattr(episode, "agent_ids", None)
    return ids[0] if type(ids) is list and len(ids) == 1 and type(ids[0]) is str and ids[0] else None


# AD-1390 S1 (#1966): the whole-collection reads. EpisodicMemory._scan runs each one in a worker thread, on a reference
# it was given: they read rows and count, and touch no other state. The number of rows is that of the same read.


def _in_shard(metadata: dict, agent_id: str) -> bool:
    """Whether an episode's metadata names ``agent_id``; a list that cannot be read names nobody."""
    try:
        agent_ids = json.loads(metadata.get("agent_ids_json", "[]"))
    except (json.JSONDecodeError, TypeError):
        agent_ids = []
    return agent_id in agent_ids


def _all_rows(collection: Any) -> list[tuple[str, dict, str]]:
    """Every episode as (id, metadata, document), in the collection's order."""
    result = collection.get(include=["metadatas", "documents"])
    if not result or not result["ids"]:
        return []
    return list(zip(result["ids"], result["metadatas"], result["documents"]))


def _newest(rows: list[tuple[str, dict, str]], k: int) -> list[tuple[str, dict, str]]:
    """The ``k`` newest rows, newest first; rows with the same time keep their order."""
    return sorted(rows, key=lambda row: row[1].get("timestamp", 0), reverse=True)[:k]


def _newest_rows(collection: Any, k: int) -> list[tuple[str, dict, str]]:
    return _newest(_all_rows(collection), k)


def _newest_shard_rows(collection: Any, agent_id: str, k: int) -> list[tuple[str, dict, str]]:
    return _newest([row for row in _all_rows(collection) if _in_shard(row[1], agent_id)], k)


def _shard_size(collection: Any, agent_id: str) -> int:
    result = collection.get(include=["metadatas"])
    if not result or not result["metadatas"]:
        return 0
    return sum(1 for metadata in result["metadatas"] if _in_shard(metadata, agent_id))


def _store_stats(collection: Any) -> dict[str, Any]:
    """What ``EpisodicMemory.get_stats`` returns."""
    result = collection.get(include=["metadatas"])
    if not result or not result["metadatas"]:
        return {"total": len(result["ids"]) if result else 0}

    from collections import Counter
    intent_counts: Counter[str] = Counter()
    agent_counts: Counter[str] = Counter()
    success_total = 0
    outcome_total = 0

    for metadata in result["metadatas"]:
        outcomes = json.loads(metadata.get("outcomes_json", "[]"))
        agents = json.loads(metadata.get("agent_ids_json", "[]"))
        for o in outcomes:
            intent_counts[o.get("intent", "unknown")] += 1
            outcome_total += 1
            if o.get("success"):
                success_total += 1
        for a in agents:
            agent_counts[a] += 1

    return {
        "total": len(result["ids"]),
        "intent_distribution": dict(intent_counts.most_common(10)),
        "avg_success_rate": (
            success_total / outcome_total if outcome_total else 0.0
        ),
        "most_used_agents": dict(agent_counts.most_common(5)),
    }


class EpisodicMemory:
    """ChromaDB-backed episodic memory with semantic similarity recall."""

    # BF-039: Throttling & deduplication constants
    MAX_EPISODES_PER_HOUR = 20  # per agent, rolling window
    SIMILARITY_WINDOW_MINUTES = 30
    SIMILARITY_THRESHOLD = 0.8  # Jaccard word-level

    _admission: object = None  # AD-1346 M3e4b (D233, set_admission): None checks nothing
    # AD-1375: the runtime's vessel clock (set_vessel_clock); None reads wall time. A class
    # default, so a double built with __new__ reads None.
    _vessel_clock: VesselClock | None = None

    def __init__(
        self,
        db_path: str | Path,
        max_episodes: int = 100_000,
        relevance_threshold: float = 0.7,
        verify_content_hash: bool = True,
        eviction_audit: Any = None,
        agent_recall_threshold: float = 0.25,
        fts_keyword_floor: float = 0.2,
        query_reformulation_enabled: bool = True,
        hnsw_sync_threshold: int = 64,
        hnsw_batch_size: int = 32,
        recall_rerank_enabled: bool = False,
        recall_rerank_weights: dict[str, float] | None = None,
        recall_confidence_weak_floor: float = 0.45,
        hybrid_recall_enabled: bool = False,
        hybrid_rrf_k: int = 60,
        recall_fok_logging_enabled: bool = False,
        remember_know_typing_enabled: bool = False,
        reconsolidation_enabled: bool = False,
        affect_capture_enabled: bool = False,
        self_contradiction_recall_enabled: bool = True,
        eviction_disposition: str = "archive",  # AD-1340
        archive_connection_factory: Any = None,  # AD-1340: ConnectionFactory for episode_archive.db
    ) -> None:
        self.db_path = str(db_path)
        self.max_episodes = max_episodes
        self.relevance_threshold = relevance_threshold
        # AD-979a: lower bound of the "weak" Feeling-of-Knowing band. A best
        # similarity in [weak_floor, relevance_threshold) is the *invisible
        # miss* (relevant-ish but under the confident-recall bar); below it is
        # "none". Default 0.45 (above the AD-655 contrastive band's 0.4 floor).
        self._recall_confidence_weak_floor = float(recall_confidence_weak_floor)
        # AD-979c: hybrid dense+sparse retrieval (off by default -> byte-identical).
        # When enabled, recall fuses the cosine ranking with the FTS5 keyword
        # ranking via Reciprocal Rank Fusion so a vocabulary-mismatched episode
        # (below the cosine threshold but keyword-present) is still surfaced.
        self._hybrid_recall_enabled = bool(hybrid_recall_enabled)
        self._hybrid_rrf_k = max(1, int(hybrid_rrf_k))
        # AD-981a: when set, recall_for_agent emits the agent-scoped AD-979a
        # Feeling-of-Knowing band per call (a calibration signal). Off by
        # default -> no extra log and byte-identical recalled episodes.
        self._recall_fok_logging = bool(recall_fok_logging_enabled)
        # AD-979f: Remember/Know typing — classify each recall's RecallConfidence
        # as a Tulving remember/know/none type. Off by default -> recall_type
        # stays "" and the recalled episodes + confidence are byte-identical.
        self._remember_know_typing = bool(remember_know_typing_enabled)
        # AD-979e: self-healing reconsolidation — capture/persist recall access
        # paths as ADDITIVE episode metadata (slice 1 = capture-only; no recall
        # READ of the paths, no canonical-content mutation). Off by default ->
        # record_recall_access_path() returns False and no metadata is written
        # (byte-identical).
        self._reconsolidation_enabled = bool(reconsolidation_enabled)
        self._affect_capture_enabled = bool(affect_capture_enabled)  # AD-1037: store-time affect capture
        # AD-1293 (#1200): exclude self-contradicted episodes from EVIDENCE
        # recall. Default ON -- a safety control, not a capability (#13(a)).
        # Off restores pre-AD-1293 recall exactly.
        self._self_contradiction_recall_enabled = bool(self_contradiction_recall_enabled)
        self._verify_on_recall = verify_content_hash
        self._eviction_audit = eviction_audit
        # AD-1340: archive-or-delete for dream and capacity eviction; erasure
        # always erases. The archive is an owned sidecar, opened in start().
        if eviction_disposition not in EVICTION_MODES:
            raise ValueError("eviction_disposition_invalid")
        self._eviction_disposition_mode = eviction_disposition
        self._archive_connection_factory = archive_connection_factory
        self._episode_archive: EpisodeArchive | None = None
        self._archive_state = "absent"  # "absent" | "open" | "failed"
        self._archive_warned_at = float("-inf")
        self._agent_recall_threshold = agent_recall_threshold  # BF-134
        self._fts_keyword_floor = fts_keyword_floor  # BF-134
        self._query_reformulation_enabled = query_reformulation_enabled  # AD-584
        # AD-821: cap batch_size at threshold//2 to keep batches strictly smaller
        # than the flush window (prevents batch-equals-window pathology where
        # every batch triggers a flush, defeating Chroma's batched-write path).
        self._hnsw_sync_threshold = int(hnsw_sync_threshold)
        self._hnsw_batch_size = max(1, min(int(hnsw_batch_size), self._hnsw_sync_threshold // 2))
        # AD-873: composite recall reranking (off + neutral by default).
        self._recall_rerank_enabled = bool(recall_rerank_enabled)
        self._recall_rerank_weights: dict[str, float] = dict(recall_rerank_weights or {})
        self._client: Any = None
        self._collection: Any = None
        self._embedding_conflict_detected = False
        self._fts_db: Any = None  # AD-567b: FTS5 sidecar
        self._activation_tracker: Any = None  # AD-567d: ACT-R activation tracker
        self._reconsolidation_scheduler: Any = None  # AD-574: spaced review scheduling
        self._storage_gate: Any = None  # AD-610: utility-based storage gate
        self._retroactive_evolver: Any = None  # AD-608: store-time metadata evolution
        self._anomaly_window_manager: Any = None  # AD-673: episode anomaly window stamping
        self._participant_index: Any = None  # AD-570b: Participant index sidecar
        # AD-1340 R1: the sidecar files ERASE clears when no open handle is wired,
        # declared by the lifecycle owner whether or not the store starts.
        self._activation_db_path: str | None = None
        self._participant_index_db_path: str | None = None
        self._tcm: Any = None  # AD-601: Temporal Context Model engine
        self._tcm_weight: float = 0.0             # AD-601: set by set_tcm() when wired
        self._tcm_fallback_watch_weight: float = 0.0   # AD-601: set by set_tcm() when wired
        self._security_config: Any = None  # AD-607: memory security config (validates recall)
        self._security_gate: Any = None  # AD-607h: store-time prompt-injection gate
        self._security_event_emitter: Any = None  # AD-607: emit hook for security events
        self._cycle_registry: CycleIdResolver | None = None  # AD-1360 (#1828): bound by set_cycle_registry
        self._store_write_lock = asyncio.Lock()
        self._store_tails: dict[str, list[asyncio.Event]] = {}  # AD-1340 R3: see _get_store_tails
        self._scan_lock: asyncio.Lock | None = None  # AD-1390 (#1966): made by _get_scan_lock

    @property
    def is_available(self) -> bool:
        """Whether the primary collection is open, including an empty collection."""
        return self._collection is not None

    def set_activation_tracker(self, tracker: Any) -> None:
        """AD-567d: Wire the activation tracker after construction."""
        self._activation_tracker = tracker

    def set_vessel_clock(self, clock: VesselClock | None) -> None:
        """AD-1375 (#1932): recall recency and AD-873 strength age leave out each recorded stasis."""
        self._vessel_clock = clock

    def set_reconsolidation_scheduler(self, scheduler: Any) -> None:
        """AD-574: Wire the reconsolidation scheduler after construction."""
        self._reconsolidation_scheduler = scheduler

    def set_storage_gate(self, gate: Any) -> None:
        """AD-610: Wire the storage gate for write-time validation."""
        self._storage_gate = gate

    def set_security_config(self, config: Any) -> None:
        """AD-607: Wire the memory security config (validates recall + emits anomaly events)."""
        self._security_config = config

    def set_security_gate(self, gate: Any) -> None:
        """AD-607h: Wire the memory security gate for store-time validation."""
        self._security_gate = gate

    def set_security_event_emitter(self, emitter: Any) -> None:
        """AD-607: Wire emit hook for memory security events.

        ``emitter`` is a callable ``(event_type, payload) -> None``. Failures
        are swallowed so security-event emission never breaks the memory path.
        """
        self._security_event_emitter = emitter

    def set_cycle_registry(self, registry: CycleIdResolver | None) -> None:
        """AD-1360 (#1828): the registry ``store()`` checks an episode's AD-492 correlation id against."""
        self._cycle_registry = registry

    def _emit_security_event(self, event_type: Any, payload: dict) -> None:
        """AD-607: emit a security event through the wired emitter (if any).

        Tier-1 swallow — security event emission must not break the memory
        path. Logged at debug level for diagnostics.
        """
        emit = getattr(self, "_security_event_emitter", None)
        if emit is None:
            return
        try:
            emit(event_type, payload)
        except Exception:
            logger.debug(
                "AD-607: security event emit failed for %s",
                event_type,
                exc_info=True,
            )

    def _security_anomaly_drop(
        self,
        episode: Episode,
        *,
        query: str = "",
        anchor_query: Any = None,
    ) -> bool:
        """AD-607a/b/c: recall-time anomaly gate. Returns True if caller
        should drop the episode under enforcement; emits the appropriate
        EventType when an anomaly fires (observational mode).
        """
        config = getattr(self, "_security_config", None)
        if config is None:
            return False
        try:
            from probos.cognitive.memory_security import (
                validate_recall_result,
                validate_provenance,
            )
            from probos.events import EventType

            validation = validate_recall_result(
                episode, query=query, anchor_query=anchor_query, config=config,
            )
            if not validation.anomalies:
                return False

            self._emit_security_event(EventType.MEMORY_RECALL_ANOMALY, {
                "episode_id": getattr(episode, "id", ""),
                "anomalies": list(validation.anomalies),
                "score": float(validation.score),
            })
            # Provenance-specific event (separate audit channel). AD-1360 (#1828): judged with the cutoff the verdict
            # above used, so the event names the reason that fired.
            from probos.cognitive.memory_security import configured_correlation_cutoff

            ok, reason = validate_provenance(episode, correlation_cutoff=configured_correlation_cutoff(config))
            if not ok:
                self._emit_security_event(EventType.MEMORY_PROVENANCE_GAP, {
                    "episode_id": getattr(episode, "id", ""),
                    "reason": reason,
                })
                if bool(getattr(config, "enforce_provenance", False)):
                    return True
            # Anchor-specific event when relevant
            if "anchor_mismatch" in validation.anomalies:
                self._emit_security_event(EventType.MEMORY_ANCHOR_MISMATCH, {
                    "episode_id": getattr(episode, "id", ""),
                    "score": float(validation.score),
                })

            if bool(getattr(config, "enforce_recall", False)):
                return True
            return False
        except Exception:
            logger.debug("AD-607: recall anomaly gate failed", exc_info=True)
            return False

    def _drop_security_anomalies(
        self,
        episodes: list[Episode],
        *,
        query: str = "",
        anchor_query: Any = None,
    ) -> list[Episode]:
        """BF-984 (#1830): AD-607's recall verdict over the episodes a read is about to return.

        The shared filter of the public reads that build their result without the per-candidate verdict
        (``recall_for_agent_with_confidence``, ``recent_for_agent``, ``recent``, ``recall_by_intent``,
        ``retrieve_contrastive_episodes`` and ``get_by_ids(for_evidence=True)``). Applied to the final list, after
        AD-1293's exclusion, so it checks only what the read returns, and an enforced drop shortens the result rather
        than promoting another episode. Unbound (no config) the list is returned unchanged; with every ``enforce_*``
        flag false every episode is kept and an anomaly is reported. The public reads that return episodes without
        the verdict, and why, are listed in tests/test_bf984_recall_gate_coverage.py, which fails on any public read
        that is neither gated nor listed. ``getattr``: test modules build an EpisodicMemory with ``__new__``.
        """
        if getattr(self, "_security_config", None) is None:
            return episodes
        return [
            episode for episode in episodes
            if not self._security_anomaly_drop(episode, query=query, anchor_query=anchor_query)
        ]

    def set_retroactive_evolver(self, evolver: Any) -> None:
        """AD-608: Wire the retroactive evolver for store-time evolution."""
        self._retroactive_evolver = evolver

    def set_anomaly_window_manager(self, manager: Any) -> None:
        """AD-673: Wire anomaly window manager for episode stamping."""
        self._anomaly_window_manager = manager

    def set_admission(self, service: object) -> None:
        """AD-1346 M3e4b (D233): the service ``store`` hands ``check_at``; None checks nothing."""
        self._admission = service

    def set_participant_index(self, index: Any) -> None:
        """AD-570b: Wire the participant index after construction."""
        self._participant_index = index

    def set_erasure_sidecar_paths(
        self, *, activation_db_path: str | None, participant_index_db_path: str | None,
    ) -> None:
        """AD-1340 R1: the sidecar files ERASE clears when no open handle is wired."""
        self._activation_db_path = activation_db_path
        self._participant_index_db_path = participant_index_db_path

    @property
    def eviction_disposition_mode(self) -> str:
        """AD-1340: ``"archive"`` or ``"delete"``."""
        return self._eviction_disposition_mode

    @property
    def archive_available(self) -> bool:
        """AD-1340: True when the episode archive is open."""
        return self._archive_state == "open" and self._episode_archive is not None

    def set_tcm(self, tcm: Any) -> None:
        """AD-601: Wire the Temporal Context Model after construction.

        Reads scoring weights from the TCM's public config property (single source of truth).
        """
        self._tcm = tcm
        if tcm is not None:
            self._tcm_weight = tcm.config.weight
            self._tcm_fallback_watch_weight = tcm.config.fallback_watch_weight

    def embedding_migration_required(
        self,
        active_model_name: str,
        active_backend_id: str,
    ) -> bool:
        """Return whether the episodic collection needs an embedding rebuild."""
        if self._collection is None:
            return False
        if self._embedding_conflict_detected:
            return True
        try:
            metadata = self._collection.metadata or {}
            stored_model = metadata.get("embedding_model", "")
            stored_backend_id = metadata.get("embedding_backend_id", "")
        except Exception:
            logger.warning(
                "BF-662: episodic embedding metadata could not be read; "
                "forcing AD-584 so the collection is retried safely",
                exc_info=True,
            )
            return True
        return (
            not stored_model
            or not stored_backend_id
            or stored_model == "__ef_conflict__"
            or stored_backend_id == "__ef_conflict__"
            or stored_model != active_model_name
            or stored_backend_id != active_backend_id
        )

    async def start(self) -> None:
        import chromadb
        from probos.knowledge.embeddings import (
            get_active_embedding_backend_id,
            get_active_embedding_model_name,
            get_collection_embedding_function,
        )

        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

        self._client = chromadb.PersistentClient(path=str(db_dir))
        self._embedding_conflict_detected = False
        ef = get_collection_embedding_function()
        model_name = get_active_embedding_model_name()
        backend_id = get_active_embedding_backend_id()
        try:
            self._collection = self._client.get_or_create_collection(
                name="episodes",
                embedding_function=ef,
                metadata={
                    "hnsw:space": "cosine",
                    "embedding_model": model_name,
                    "embedding_backend_id": backend_id,
                    "hnsw:sync_threshold": int(self._hnsw_sync_threshold),
                    "hnsw:batch_size": int(self._hnsw_batch_size),
                },
            )
        except ValueError as exc:
            if "Embedding function conflict" in str(exc):
                self._embedding_conflict_detected = True
                # AD-584: Embedding function type changed (e.g. default → sentence_transformer).
                # Open WITHOUT embedding function so migration can read and re-embed.
                logger.warning("AD-584: Embedding function conflict detected — opening collection without EF for migration")
                self._collection = self._client.get_collection(
                    name="episodes",
                    embedding_function=None,
                )
                # Keep the raw source readable while making the recovery need
                # explicit even if the qualified sidecar already matches.
                try:
                    safe_meta = {
                        key: value
                        for key, value in (self._collection.metadata or {}).items()
                        if not key.startswith("hnsw:")
                    }
                    self._collection.modify(
                        metadata={
                            **safe_meta,
                            "embedding_model": "__ef_conflict__",
                            "embedding_backend_id": "__ef_conflict__",
                        }
                    )
                except Exception:
                    logger.warning(
                        "BF-662: failed to mark episodic EF conflict metadata; "
                        "the public migration guard will force a safe retry",
                        exc_info=True,
                    )
            else:
                raise

        # AD-567b: FTS5 keyword search sidecar
        try:
            import aiosqlite
            fts_path = str(db_dir / _FTS_FILENAME)
            self._fts_db = await aiosqlite.connect(fts_path)
            await self._fts_db.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS episode_fts USING fts5("
                "episode_id UNINDEXED, content, tokenize='porter unicode61')"
            )
            await self._fts_db.commit()
        except Exception:
            logger.debug("AD-567b: FTS5 sidecar init failed — keyword search disabled", exc_info=True)
            self._fts_db = None

        # AD-1340: episode archive (cold, never read by recall)
        await self._start_episode_archive(db_dir)

        await self._reconcile_fts_index()  # BF-902: before any seed or store(); warm boot seeds after start returns

    async def stop(self) -> None:
        self._collection = None
        # AD-567b: Close FTS5 sidecar
        if self._fts_db is not None:
            try:
                await self._fts_db.close()
            except Exception:
                pass
            self._fts_db = None
        # AD-570b: Close participant index
        if self._participant_index is not None:
            try:
                await self._participant_index.stop()
            except Exception:
                pass
            self._participant_index = None
        # AD-1340: close the episode archive
        if self._episode_archive is not None:
            try:
                await self._episode_archive.stop()
            except Exception:
                logger.debug("AD-1340: episode archive close failed", exc_info=True)
            self._episode_archive = None
        self._archive_state = "absent"
        if self._client is not None:
            try:
                async with self._get_scan_lock():  # AD-1390: after the scan that is running
                    self._client.close()
            except Exception:
                pass  # Teardown cleanup — errors expected and harmless
        self._collection = None
        self._client = None

    async def _reconcile_fts_index(self) -> int:
        """BF-902: delete FTS rows whose episode id is not in the live collection; returns the rows deleted.

        Runs once from start(), before warm boot seeds and before any store(). The
        collection is the source of truth. An id that is only in the AD-1340 archive
        is stale here too (eviction removed its FTS row; S2's archive text index is
        another file), so the archive is never read.

        Bounded: keyset pages of ``_FTS_RECONCILE_PAGE`` rows by rowid, one collection
        read of at most that many ids and one commit per page. Each page runs inside
        the store write lock, so no store() add or restore can make an id live between
        the live check and the delete. A row is deleted only by its (rowid, episode_id)
        pair, so a row written after the page was read is never matched. A missing
        collection, a failing read, or an answer without an id list deletes nothing
        from that page on (WARNING). Pages already committed stay deleted, and the next
        start resumes (idempotent). Never rolls back: the FTS connection is shared with
        store() tails (F-133). Never raises (log-and-degrade: the index is derived).
        """
        db = self._fts_db
        if db is None:
            return 0  # BF-902: no FTS sidecar is open, so there is nothing to reconcile
        removed = 0
        checked = 0
        last_rowid = -(2**63)
        try:
            lock = self._get_store_write_lock()
            while True:
                async with lock:  # BF-902: no store() or restore add lands between the live check and the delete
                    collection = self._collection
                    if collection is None:
                        logger.warning(
                            "BF-902: FTS reconciliation skipped: the episode collection is unavailable; "
                            "nothing was deleted"
                        )
                        return removed
                    cursor = await db.execute(
                        "SELECT rowid, episode_id FROM episode_fts WHERE rowid > ? ORDER BY rowid LIMIT ?",
                        (last_rowid, _FTS_RECONCILE_PAGE),
                    )
                    rows = list(await cursor.fetchall())
                    if not rows:
                        break
                    last_rowid = rows[-1][0]
                    checked += len(rows)
                    candidates = dict.fromkeys(eid for _rowid, eid in rows if isinstance(eid, str) and eid)
                    result = collection.get(ids=list(candidates), include=[]) if candidates else {"ids": []}
                    found = result.get("ids") if isinstance(result, Mapping) else None
                    if not isinstance(found, list):
                        raise TypeError("BF-902: the episode collection answered without an id list")
                    live = set(found)
                    stale = [(rowid, eid) for rowid, eid in rows if eid in candidates and eid not in live]
                    if stale:
                        await db.executemany("DELETE FROM episode_fts WHERE rowid = ? AND episode_id = ?", stale)
                        await db.commit()  # BF-902: one commit per page
                        removed += len(stale)
                    if len(rows) < _FTS_RECONCILE_PAGE:
                        break
        except Exception:
            logger.warning(
                "BF-902: FTS reconciliation stopped after removing %d row(s); "
                "the remaining rows are kept and the next start resumes",
                removed, exc_info=True,
            )
            return removed
        logger.info(
            "BF-902: FTS reconciliation removed %d of %d row(s) that named no live episode", removed, checked,
        )
        return removed

    # ---- seeding (warm boot) -----------------------------------------

    async def seed(self, episodes: list[Episode]) -> int:
        """Bulk-restore episodes preserving original IDs and timestamps.

        Used for warm boot — does NOT trigger normal store() flow (no
        knowledge store hooks, no eviction). Skips episodes whose IDs
        already exist in the collection and, from BF-1018 slice 3 (#1927), those the
        AD-1340 archive holds: only ``restore_from_archive`` makes an archived episode
        live again. When the archive cannot be read, nothing is seeded.  Returns count
        of episodes seeded.
        """
        if not self._collection or not episodes:
            return 0

        seeded = 0
        # Batch add for efficiency — ChromaDB handles duplicates via upsert
        batch_ids: list[str] = []
        batch_docs: list[str] = []
        batch_metas: list[dict] = []

        all_ids = [ep.id for ep in episodes]
        async with self._get_store_write_lock():  # BF-1018 slice 3: nothing is archived between the lookup and the add
            # BF-1018 slice 3 (#1927): an archived episode stays archived. The knowledge store keeps a copy of it, and
            # warm boot offers those copies at every start.
            archived_ids: set[str] = set()
            try:
                archive = self._archive_or_none()
                if archive is not None:  # BF-1018 slice 3: None is delete mode without an archive file
                    archived_ids = {key[0] for key in await archive.archived_keys(all_ids)}
            except Exception:
                logger.warning(
                    "BF-1018: the episode archive could not be read; none of the %d offered episode(s) was seeded",
                    len(episodes), exc_info=True,
                )
                return 0  # BF-1018 slice 3: an archived id must not pass for a new one

            # Check which IDs already exist
            existing_ids: set[str] = set()
            try:
                result = self._collection.get(ids=all_ids)
                if result and result["ids"]:
                    existing_ids = set(result["ids"])
            except Exception:
                logger.debug("Checking existing episode IDs failed", exc_info=True)

            archived_ids -= existing_ids  # a restored episode is live and keeps its archive row: it counts as live
            episodes = [ep for ep in episodes if ep.id not in archived_ids]
            for ep in episodes:
                if ep.id in existing_ids:
                    continue
                batch_ids.append(ep.id)
                batch_docs.append(self._prepare_document(ep))
                batch_metas.append(self._episode_to_metadata(ep))
                seeded += 1

            if batch_ids:
                try:
                    self._collection.add(
                        ids=batch_ids,
                        documents=batch_docs,
                        metadatas=batch_metas,
                    )
                except Exception as e:
                    logger.warning("Seed batch add failed: %s", e)
                    seeded = 0
        logger.info("BF-1018: episode seed added %d, skipped %d archived and %d already live", seeded, len(archived_ids), len(existing_ids))

        # AD-567b: Populate FTS5 sidecar for seeded episodes
        if seeded > 0 and self._fts_db is not None:
            try:
                for i, ep in enumerate(episodes):
                    if ep.id in existing_ids:
                        continue
                    fts_content = (ep.user_input or "") + " " + (ep.reflection or "")
                    await self._fts_db.execute(
                        "INSERT OR IGNORE INTO episode_fts(episode_id, content) VALUES (?, ?)",
                        (ep.id, fts_content),
                    )
                await self._fts_db.commit()
            except Exception:
                logger.debug("AD-567b: FTS5 seed failed", exc_info=True)

        # AD-570b: Populate participant index for seeded episodes
        if seeded > 0 and self._participant_index is not None:
            try:
                batch = []
                for ep in episodes:
                    if ep.id in existing_ids:
                        continue
                    participants = ep.anchors.participants if ep.anchors else []
                    batch.append((ep.id, ep.agent_ids, participants))
                if batch:
                    await self._participant_index.record_episode_batch(batch)
            except Exception:
                logger.debug("AD-570b: Participant index seed failed", exc_info=True)

        return seeded

    # ---- selective encoding gate ------------------------------------

    @staticmethod
    def should_store(episode: Episode) -> bool:
        """Selective Encoding Gate — biologically-inspired memory filter.

        Not every experience merits a memory. Skip noise; store signal.
        The brain encodes experiences with significance, novelty, or goal relevance.
        """
        text = episode.user_input or ""
        outcomes = episode.outcomes or []

        # Always store Captain-initiated interactions (high significance)
        if text.startswith("[1:1 with"):
            return True

        # Always store Ward Room posts (intentional social communication)
        # BF-039: WR episodes now pass through this gate; they should store
        # unless the content is explicitly filtered below (e.g. SystemQA noise)
        if "[Ward Room]" in text or "[Ward Room reply]" in text:
            # Still filter SystemQA noise posted to Ward Room
            if "[SystemQA]" in text:
                for o in outcomes:
                    if isinstance(o, dict) and not o.get("success", True):
                        return True
                return False
            return True

        # Always store failures (learning opportunities)
        for o in outcomes:
            if isinstance(o, dict) and not o.get("success", True):
                return True

        # Skip proactive no-response episodes (highest-volume noise)
        if "[Proactive thought" in text and "no response" in text.lower():
            return False

        # Skip QA routine passes (mechanical, no insight)
        if text.startswith("[SystemQA]"):
            for o in outcomes:
                if isinstance(o, dict) and not o.get("success", True):
                    return True  # QA failures ARE signal
            return False  # QA passes are noise

        # Skip episodes with no meaningful content
        for o in outcomes:
            if isinstance(o, dict):
                response = o.get("response", "")
                if isinstance(response, str) and response.strip() in ("", "[NO_RESPONSE]"):
                    continue
                return True  # Has a real response → store
        # No outcomes with real responses and not caught above
        if not outcomes:
            return True  # No outcomes metadata → store conservatively
        return False

    # ---- storage --------------------------------------------------

    def _get_store_write_lock(self) -> asyncio.Lock:
        """Return the runtime-local lock for the normal primary-write decision."""
        lock = getattr(self, "_store_write_lock", None)
        if lock is None:
            lock = asyncio.Lock()
            self._store_write_lock = lock
        if not isinstance(lock, asyncio.Lock):
            raise TypeError("_store_write_lock must be an asyncio.Lock")
        return lock

    def _get_scan_lock(self) -> asyncio.Lock:
        """AD-1390 (#1966): the lock of the whole-collection reads; made here, as tests build this class with ``__new__``."""
        lock = getattr(self, "_scan_lock", None)
        if lock is None:
            lock = self._scan_lock = asyncio.Lock()
        return lock

    async def _scan(self, read: Callable[..., Any], *args: Any, empty: Any) -> Any:
        """AD-1390 (#1966): ``read(collection, *args)`` in a worker thread, so the event loop keeps running meanwhile.

        ``read`` converts every row, about 0.5 s for 3,000 episodes, most of it without the interpreter lock. One scan
        runs at a time, in the order asked for. The lock does not order scans against ``store`` or eviction: one read
        sees a row or does not, as if it ran just before or after the write. The collection is taken under the lock, so
        a scan that waited past ``stop`` returns ``empty``. A cancelled caller frees the lock while its thread ends on
        its own; what that thread read is dropped.
        """
        async with self._get_scan_lock():  # AD-1390: one whole-collection read at a time
            collection = self._collection
            if not collection:  # AD-1390: stopped while this scan waited
                return empty
            return await asyncio.to_thread(read, collection, *args)

    def _episode_of_scanned_row(self, doc_id: str, document: str, metadata: dict) -> Episode:
        """AD-1390 (#1966): the row's episode, its AD-541e content hash verified and repaired as before.

        A repair writes the row's whole metadata back, and the loop ran since the worker read it. So a row whose hash
        does not match is read again here, and the repair starts from the row as it is now.
        """
        ep = self._metadata_to_episode(doc_id, document, metadata)
        stored_hash = metadata.get("content_hash", "")
        if not self._verify_on_recall or not self._collection or not stored_hash or compute_episode_hash(ep) == stored_hash:
            return ep
        now = self._collection.get(ids=[doc_id], include=["metadatas", "documents"])
        if not now or not now["ids"]:
            return ep  # removed since the scan: there is no row to repair
        metadata, document = now["metadatas"][0], now["documents"][0]
        ep = self._metadata_to_episode(doc_id, document, metadata)
        _verify_episode_hash(ep, metadata.get("content_hash", ""), metadata, self._collection)
        return ep

    def _get_store_tails(self) -> dict[str, list[asyncio.Event]]:
        """AD-1340 R3: episode ids whose store() tail (FTS and participant inserts) has not finished."""
        tails = getattr(self, "_store_tails", None)
        if tails is None:
            tails = {}
            self._store_tails = tails
        return tails

    def _finish_store_tail(self, episode_id: str, done: asyncio.Event) -> None:
        """AD-1340 R3: the store tail for ``episode_id`` finished, failed or was cancelled."""
        tails = self._get_store_tails()
        pending = tails.get(episode_id)
        if pending is not None:
            if done in pending:
                pending.remove(done)
            if not pending:
                del tails[episode_id]
        done.set()  # wake an ERASE waiting for this tail

    async def store(
        self,
        episode: Episode,
        *,
        duplicate_policy: EpisodeDuplicatePolicy = EpisodeDuplicatePolicy.UNEXPECTED,
    ) -> EpisodeStoreOutcome:
        """Persist one authoritative episode and report the primary-store outcome."""
        if not isinstance(duplicate_policy, EpisodeDuplicatePolicy):
            raise TypeError("duplicate_policy must be an EpisodeDuplicatePolicy")
        check_at(self._admission, effect=EFFECT_STORE_WRITE, presented_id=_sole_agent_id(episode))  # AD-1346 M3e4b (D232): the episode's store-write check, in shadow, after the policy check; it blocks nothing
        if not self._collection:
            logger.debug(
                "Episode %s was not persisted because the primary collection is unavailable",
                episode.id,
            )
            return EpisodeStoreOutcome.SKIPPED

        write_lock = self._get_store_write_lock()
        async with write_lock:
            # BF-669: same-ID authority precedes every stateful admission gate.
            existing = self._collection.get(
                ids=[episode.id], include=["metadatas", "documents"]
            )
            if existing and existing.get("ids"):
                existing_metadata = (
                    existing.get("metadatas") or [{}]
                )[0] or {}
                existing_document = (
                    existing.get("documents") or [""]
                )[0] or ""
                existing_episode: Episode | None = None
                try:
                    existing_episode = self._metadata_to_episode(
                        existing["ids"][0], existing_document, existing_metadata
                    )
                except Exception:
                    existing_episode = None

                incoming_hash = compute_episode_hash(episode)[:12]
                if existing_episode is not None:
                    existing_hash = compute_episode_hash(existing_episode)[:12]
                else:
                    stored_hash = existing_metadata.get("content_hash", "")
                    existing_hash = (
                        stored_hash[:12]
                        if isinstance(stored_hash, str) and stored_hash
                        else "unavailable"
                    )

                if (
                    duplicate_policy
                    is EpisodeDuplicatePolicy.EXPECT_SAME_REFLECTION
                    and existing_episode is not None
                    and _is_expected_reflection_replay(existing_episode, episode)
                ):
                    logger.debug(
                        "Episode duplicate id=%s policy=%s "
                        "equivalence=timestamp_neutral incoming_hash=%s "
                        "existing_hash=%s; existing write remains authoritative "
                        "(write-once)",
                        episode.id,
                        duplicate_policy.value,
                        incoming_hash,
                        existing_hash,
                    )
                else:
                    reason = (
                        "unexpected_duplicate"
                        if duplicate_policy is EpisodeDuplicatePolicy.UNEXPECTED
                        else "content_conflict"
                    )
                    logger.warning(
                        "Episode duplicate id=%s policy=%s reason=%s "
                        "incoming_hash=%s existing_hash=%s; existing write "
                        "remains authoritative (write-once)",
                        episode.id,
                        duplicate_policy.value,
                        reason,
                        incoming_hash,
                        existing_hash,
                    )
                return EpisodeStoreOutcome.DUPLICATE

            # AD-610: Utility-based storage gating
            _storage_gate = getattr(self, "_storage_gate", None)
            if _storage_gate is not None:
                try:
                    decision = _storage_gate.evaluate(episode)
                    if decision.action == "REJECT":
                        logger.debug(
                            "AD-610: Episode %s rejected by storage gate: %s; skipping persistence",
                            episode.id,
                            decision.reason,
                        )
                        return EpisodeStoreOutcome.SKIPPED
                    if decision.action == "MERGE":
                        logger.debug(
                            "AD-610: Episode %s merge suggested with %s; merge path is deferred",
                            episode.id,
                            decision.duplicate_of,
                        )
                        return EpisodeStoreOutcome.SKIPPED
                except Exception:
                    logger.debug(
                        "AD-610: Storage gate evaluation failed for %s; allowing episode to preserve memory continuity",
                        episode.id,
                        exc_info=True,
                    )

            # AD-607h: store-time prompt-injection detection
            _security_gate = getattr(self, "_security_gate", None)
            if _security_gate is not None:
                try:
                    from probos.events import EventType
                    decision = _security_gate.evaluate_store(episode)
                    if decision.matched_pattern:
                        self._emit_security_event(EventType.MEMORY_INJECTION_SUSPECTED, {
                            "episode_id": episode.id,
                            "pattern": decision.matched_pattern,
                            "reason": decision.reason,
                        })
                        if decision.action == "REJECT":
                            logger.warning(
                                "AD-607h: Episode %s rejected by memory security gate: %s; skipping persistence",
                                episode.id,
                                decision.matched_pattern,
                            )
                            return EpisodeStoreOutcome.SKIPPED
                except Exception:
                    logger.debug(
                        "AD-607h: Memory security gate evaluation failed for %s; allowing episode",
                        episode.id,
                        exc_info=True,
                    )

            # BF-039: Per-agent rate limit
            if self._is_rate_limited(episode):
                logger.debug("Episode rate-limited for agent %s", episode.agent_ids)
                return EpisodeStoreOutcome.SKIPPED

            # BF-039: Content similarity dedup
            if self._is_duplicate_content(episode):
                logger.debug("Episode deduplicated (similar content) for agent %s", episode.agent_ids)
                return EpisodeStoreOutcome.SKIPPED

            # AD-598: Compute importance score at encoding time
            if episode.importance == 5:  # Only score if not already set (default)
                _importance = compute_importance(episode)
                if _importance != 5:
                    # AD-871: Reconstruct frozen Episode via dataclasses.replace so
                    # every carried field (incl. the provenance envelope:
                    # source_type/confidence/verification_count/contradicted_by) is
                    # preserved. A field-by-field copy silently drops new fields.
                    episode = dataclasses.replace(episode, importance=_importance)

            # AD-1037: affect-salience capture at encoding (default-OFF -> byte-identical).
            # Deterministic, no LLM/network (store() is hot). Respects a caller-set value.
            # getattr default mirrors store()'s optional-subsystem idiom so __new__-based
            # tests (which bypass __init__) stay byte-identical without the flag.
            if getattr(self, "_affect_capture_enabled", False) and episode.affect_salience == 0.0:
                _affect = score_affect(episode)
                if _affect > 0.0:
                    episode = dataclasses.replace(episode, affect_salience=_affect)

            anomaly_window_manager = getattr(self, "_anomaly_window_manager", None)
            if anomaly_window_manager is not None:
                try:
                    active_window = anomaly_window_manager.get_active_window()
                except Exception:
                    logger.debug(
                        "AD-673: Failed to query anomaly window before storing episode %s; storing without stamp",
                        episode.id,
                        exc_info=True,
                    )
                    active_window = None
                if active_window and episode.anchors is not None:
                    new_anchors = dataclasses.replace(
                        episode.anchors,
                        anomaly_window_id=active_window,
                    )
                    episode = dataclasses.replace(episode, anchors=new_anchors)
                    anomaly_window_manager.record_episode_stamped()

            # AD-1360 (#1828): the record AD-607b's correlation rule reads, written here and nowhere else; whatever the
            # producer set is replaced. The id is checked once, now, against the bound cycle-id registry ("unchecked"
            # when none is bound, so a missing binding shows on the record instead of passing).
            episode = dataclasses.replace(
                episode,
                stored_at=time.time(),
                correlation_verdict=judge_correlation_id(
                    episode.correlation_id, getattr(self, "_cycle_registry", None),
                ),
            )
            metadata = self._episode_to_metadata(episode)
            document = self._prepare_document(episode)

            # AD-601: Capture TCM context vector snapshot at encoding time.
            # Placed AFTER all admission gates so context only drifts on primary
            # write attempts. Duplicate and skipped episodes never shift it.
            _tcm_vector: list[float] | None = None
            if getattr(self, '_tcm', None) is not None:
                try:
                    _tcm_vector = self._tcm.update(
                        episode.user_input or "",
                        timestamp=episode.timestamp,
                    )
                except Exception:
                    logger.debug("AD-601: TCM update failed", exc_info=True)

            # AD-601: Inject TCM vector into metadata after admission gates
            if _tcm_vector is not None:
                metadata["tcm_vector_json"] = serialize_tcm_vector(_tcm_vector)
            else:
                metadata["tcm_vector_json"] = ""

            self._collection.add(
                ids=[episode.id],
                documents=[document],
                metadatas=[metadata],
            )
            # AD-1340 R3: register the tail inside the lock (synchronously, no await), so an ERASE that runs after
            # this add waits for the FTS and participant inserts below before it sweeps. BF-669's release is unchanged.
            tail_done = asyncio.Event()
            self._get_store_tails().setdefault(episode.id, []).append(tail_done)

        try:
            # BF-669: the primary lock is released before every secondary await and
            # before reconsolidation, evolution, and eviction work.
            # AD-567b: FTS5 dual-write
            if self._fts_db is not None:
                try:
                    fts_content = (episode.user_input or "") + " " + (episode.reflection or "")
                    await self._fts_db.execute(
                        "INSERT INTO episode_fts(episode_id, content) VALUES (?, ?)",
                        (episode.id, fts_content),
                    )
                    await self._fts_db.commit()
                except Exception:
                    logger.debug("AD-567b: FTS5 insert failed for %s", episode.id[:8], exc_info=True)

            # AD-570b: Participant index dual-write
            if self._participant_index is not None:
                try:
                    participants = episode.anchors.participants if episode.anchors else []
                    await self._participant_index.record_episode(
                        episode.id, episode.agent_ids, participants,
                    )
                except Exception:
                    logger.debug("AD-570b: Participant index insert failed for %s", episode.id[:8], exc_info=True)
        finally:
            self._finish_store_tail(episode.id, tail_done)  # AD-1340 R3: also on failure and cancellation

        reconsolidation_scheduler = getattr(self, "_reconsolidation_scheduler", None)
        if reconsolidation_scheduler is not None and episode.importance >= 7:
            try:
                reconsolidation_scheduler.schedule_review(episode.id, episode.importance)
            except Exception:
                logger.debug(
                    "AD-574: Failed to schedule reconsolidation for episode %s",
                    episode.id,
                    exc_info=True,
                )

        retroactive_evolver = getattr(self, "_retroactive_evolver", None)
        if retroactive_evolver is not None:
            try:
                await retroactive_evolver.evolve_on_store(episode)
            except Exception:
                logger.debug(
                    "AD-608: Retroactive evolution failed for episode %s",
                    episode.id,
                    exc_info=True,
                )

        # Evict oldest beyond budget
        await self._evict()
        return EpisodeStoreOutcome.STORED

    async def get_episode_metadata(
        self,
        episode_id: str,
    ) -> dict[str, Any] | None:
        """AD-608: Retrieve metadata for a single episode."""
        if not self._collection:
            return None

        try:
            result = self._collection.get(ids=[episode_id], include=["metadatas"])
            if not result or not result.get("ids"):
                return None
            return result["metadatas"][0] if result.get("metadatas") else None
        except Exception:
            logger.debug(
                "AD-608: Failed to get metadata for episode %s",
                episode_id,
                exc_info=True,
            )
            return None

    async def list_episodes(self, *, limit: int | None = None) -> list[Episode]:
        """AD-689: Return episodes ordered by timestamp DESC.

        Used by EdgeBackfillService.backfill_episodes to walk the full
        collection once. Returns [] if the collection is unavailable.
        ``limit=None`` returns all rows; pass a non-negative int to cap
        the slice. Missing/malformed rows are silently skipped.
        """
        if not self._collection:
            return []
        try:
            result = self._collection.get(include=["metadatas", "documents"])
        except Exception:
            logger.debug("AD-689: list_episodes ChromaDB query failed", exc_info=True)
            return []
        if not result or not result.get("ids"):
            return []
        ids = result["ids"]
        metas = result.get("metadatas") or [{} for _ in ids]
        docs = result.get("documents") or ["" for _ in ids]
        paired = list(zip(ids, metas, docs))
        paired.sort(key=lambda x: (x[1] or {}).get("timestamp", 0), reverse=True)
        if limit is not None and limit >= 0:
            paired = paired[:limit]
        out: list[Episode] = []
        for ep_id, meta, doc in paired:
            try:
                out.append(self._metadata_to_episode(ep_id, doc or "", meta or {}))
            except Exception:
                logger.debug("AD-689: failed to reconstruct episode %s", ep_id, exc_info=True)
                continue
        return out

    async def iter_live_episodes(self, *, page_size: int = 500) -> AsyncIterator[Episode]:
        """BF-905: every live episode, rehydrated (erasure cascades). Fails closed, unlike ``list_episodes``.

        A service read, not a recall surface, and unfiltered: a marked episode must stay erasable (AD-1293).
        ``list_episodes`` stays AD-689's best-effort read for the edge backfill; erasure no longer uses it.

        - No collection (stopped or never started) raises ``erasure_live_store_unavailable``, as ERASE by id does.
        - A ChromaDB read failure propagates, unwrapped.
        - The ids are read once, then the rows are fetched by id in pages of ``page_size``. Offset paging
          (``_iter_collection_pages``) is not used: a row deleted mid-scan would shift the offsets and skip a live
          row unseen. A row that left the store between the two reads is no longer live; if it was archived, the
          archive scan, which the cascade runs after this one, sees it.
        - A row that cannot be rehydrated is logged at WARNING with its id and exception type only (never content,
          and no traceback, which can echo a metadata value) and skipped; after the scan,
          ``erasure_live_rows_unrehydratable:<count>`` is raised, so a cascade never silently leaves a live row out.
        - Not sorted: a cascade needs every row, not an order.
        """
        if page_size < 1:
            raise ValueError("erasure_live_page_size_invalid")
        collection = self._collection  # BF-905: bound once, so a stop() mid-scan is the client's error, never None
        if collection is None:
            raise EpisodeErasureIncomplete("erasure_live_store_unavailable")  # BF-905: a stopped store is never an empty scan
        ids = list(collection.get(include=[])["ids"] or [])
        unreadable_rows = 0
        for start in range(0, len(ids), page_size):
            page = collection.get(ids=ids[start:start + page_size], include=["metadatas", "documents"])
            page_ids = list(page["ids"] or [])
            metas = page.get("metadatas") or [{} for _ in page_ids]
            docs = page.get("documents") or ["" for _ in page_ids]
            for episode_id, meta, doc in zip(page_ids, metas, docs, strict=True):
                try:
                    episode = self._metadata_to_episode(episode_id, doc or "", meta or {})
                except Exception as exc:
                    unreadable_rows += 1
                    logger.warning("BF-905: live episode %s could not be rehydrated (%s); erasure cascades cannot match it", episode_id, type(exc).__name__)
                    continue
                yield episode
        if unreadable_rows:
            raise EpisodeErasureIncomplete(f"erasure_live_rows_unrehydratable:{unreadable_rows}")

    async def get_by_ids(
        self,
        episode_ids: list[str],
        *,
        for_evidence: bool = False,
    ) -> list[Episode]:
        """AD-657: Fetch full Episode objects by ID, preserving input order.

        Missing IDs (e.g., evicted by AD-593 activation pruning) are silently
        omitted — caller treats absence as graceful degradation, not error.

        AD-1293 (#1200): id rehydration is HISTORY by default and stays
        unfiltered — erasure resolves an episode through this method, so
        filtering by default would make a marked episode un-erasable.
        But the CALL SITE decides, not the method: a caller that feeds the
        result into an LLM prompt is an evidence producer and passes
        ``for_evidence=True``. Named for the caller's role rather than
        mirroring the recall surfaces' ``include_self_contradicted``, so that
        the bare call reads as what it is — unfiltered.
        """
        if not self._collection or not episode_ids:
            return []
        try:
            result = self._collection.get(
                ids=list(episode_ids),
                include=["metadatas", "documents"],
            )
        except Exception:
            logger.debug("AD-657: get_by_ids ChromaDB query failed", exc_info=True)
            return []
        if not result or not result.get("ids"):
            return []

        by_id: dict[str, Episode] = {}
        result_ids = result["ids"]
        result_metas = result.get("metadatas") or [{} for _ in result_ids]
        result_docs = result.get("documents") or ["" for _ in result_ids]
        for i, doc_id in enumerate(result_ids):
            try:
                meta = result_metas[i] if i < len(result_metas) else {}
                doc = result_docs[i] if i < len(result_docs) else ""
                by_id[doc_id] = self._metadata_to_episode(doc_id, doc or "", meta or {})
            except Exception:
                logger.debug(
                    "AD-657: failed to reconstruct episode %s", doc_id, exc_info=True,
                )
                continue
        ordered = [by_id[eid] for eid in episode_ids if eid in by_id]
        if not for_evidence:
            return ordered
        # BF-984 (#1830): an evidence caller also gets AD-607's recall verdict. The bare call stays unfiltered
        # (history: erasure resolves through it, and the fusion tails gate what they hydrate).
        return self._drop_security_anomalies(self._drop_self_contradicted(ordered, False))  # AD-1293 (#1200)

    async def update_episode_metadata(
        self,
        episode_id: str,
        metadata_updates: dict[str, Any],
    ) -> bool:
        """AD-608: Update metadata fields on an existing episode."""
        if not self._collection:
            return False

        try:
            result = self._collection.get(ids=[episode_id], include=["metadatas"])
            if not result or not result.get("ids"):
                logger.warning(
                    "AD-608: Episode %s not found; cannot update metadata and relation propagation will skip it",
                    episode_id,
                )
                return False

            existing_meta = result["metadatas"][0] if result.get("metadatas") else {}
            merged = {**existing_meta, **metadata_updates}

            self._collection.update(ids=[episode_id], metadatas=[merged])
            return True
        except Exception:
            logger.debug(
                "AD-608: Failed to update metadata for episode %s",
                episode_id,
                exc_info=True,
            )
            return False

    async def link_contradiction(self, older_id: str, newer_id: str) -> bool:
        """AD-1426 S2 (#2074): append ``newer_id`` to the older episode's ``contradicted_by`` (AD-871).

        Reads the older episode with the unfiltered ``get_by_ids``, applies ``mark_contradicted`` and writes back the
        one key ``contradicted_by_json`` through ``update_episode_metadata``: no document is passed, so nothing is
        re-embedded. Returns True when this call wrote the link. Returns False, writing nothing, when either id is
        not a non-empty ``str``, the two ids are equal, ``get_by_ids`` returns no episode for ``older_id``, or the
        link is already present; otherwise returns what ``update_episode_metadata`` returns. ``get_by_ids`` returns
        [] when its ChromaDB read fails and ``update_episode_metadata`` returns False on any failure.
        """
        if not isinstance(older_id, str) or not isinstance(newer_id, str) or not older_id or not newer_id or older_id == newer_id:
            return False
        contradicted = await self.get_by_ids([older_id])
        if not contradicted:
            return False
        linked = mark_contradicted(contradicted[0], newer_id)
        if linked is contradicted[0]:
            return False
        return await self.update_episode_metadata(
            older_id, {"contradicted_by_json": json.dumps(linked.contradicted_by)},
        )

    async def record_recall_access_path(
        self,
        episode_id: str,
        *,
        query: str,
        bridge: str,
        source: str = MemorySource.DIRECT.value,
    ) -> bool:
        """AD-979e: capture an additive, capped, provenance-tagged recall access path.

        Slice 1 is CAPTURE-ONLY. When an old episode is successfully reached via
        a query its original encoding did not surface, record *which query
        reached it* (and via which bridge) as ADDITIVE episode metadata under
        ``reconsol_access_paths_json``. This NEVER touches the canonical content:
        it routes through :meth:`update_episode_metadata` (metadata-only, no
        ``documents=`` -> no re-embed), so the AD-541b write-once invariant on the
        document/embedding/user_input/reflection is preserved. There is NO recall
        READ of these paths this slice — they are inert until a later slice.

        Poison-resistance is structural, not a guard call: (1) default-OFF, (2) a
        per-episode FIFO cap (``_RECONSOL_MAX_PATHS``), (3) de-dup of an identical
        normalized query, and (5) a DIRECT-only whitelist (never reconsolidate
        from a SECONDHAND/peer/reflection fragment). Honest-degrade: a metadata
        read failure, unknown id, or malformed envelope returns ``False`` without
        raising.

        Returns ``True`` only when a new access path was appended and persisted.
        """
        # (1) default-OFF -> byte-identical when disabled (no read, no write).
        if not self._reconsolidation_enabled:
            return False
        # (5) DIRECT-only: never re-encode an access path from hearsay (a
        # SECONDHAND/peer/reflection fragment). Refuse and log.
        if source != MemorySource.DIRECT.value:
            logger.info(
                "AD-979e: refusing reconsolidation access-path for episode %s "
                "from non-DIRECT source %r; capture is DIRECT-only",
                episode_id[:12], source,
            )
            return False
        terms = _normalize_access_terms(query)
        if not terms:
            return False
        if not self._collection:
            return False
        # Read existing metadata — honest-degrade on read failure / unknown id.
        try:
            result = self._collection.get(ids=[episode_id], include=["metadatas"])
        except Exception:
            logger.debug(
                "AD-979e: metadata read failed for episode %s; skipping "
                "access-path capture",
                episode_id, exc_info=True,
            )
            return False
        if not result or not result.get("ids"):
            logger.debug(
                "AD-979e: episode %s absent from store; skipping access-path capture",
                episode_id,
            )
            return False
        existing_meta = result["metadatas"][0] if result.get("metadatas") else {}
        raw = (existing_meta or {}).get("reconsol_access_paths_json", "")
        try:
            paths = json.loads(raw) if raw else []
            if not isinstance(paths, list):
                paths = []
        except (json.JSONDecodeError, TypeError):
            paths = []
        sorted_terms = sorted(terms)
        # (3) de-dup: an identical normalized query is a no-op (repeat-poison
        # resistance — the same access path cannot be appended twice).
        for entry in paths:
            if isinstance(entry, dict) and entry.get("q") == sorted_terms:
                return False
        paths.append({
            "q": sorted_terms,
            "bridge": bridge,
            "ts": time.time(),
            "src": source,
        })
        # (2) per-episode FIFO cap -> bounded growth, oldest evicted first.
        if len(paths) > _RECONSOL_MAX_PATHS:
            paths = paths[-_RECONSOL_MAX_PATHS:]
        # Metadata-only persistence (no documents= -> no re-embed; AD-541b intact).
        ok = await self.update_episode_metadata(
            episode_id, {"reconsol_access_paths_json": json.dumps(paths)}
        )
        if ok:
            logger.info(
                "AD-979e: recorded recall access-path for episode %s "
                "(bridge=%s, %d path(s) stored)",
                episode_id[:12], bridge, len(paths),
            )
        return ok

    async def sweep_episode_decay(
        self,
        activation_tracker: Any = None,
        *,
        limit: int = 500,
    ) -> dict[str, int]:
        """AD-873: Idle-time Ebbinghaus decay pass over a bounded page of episodes.

        Recomputes each episode's ``stability`` and ``strength`` and writes them
        back to ChromaDB metadata. Stability is recomputed IDEMPOTENTLY from the
        default baseline reinforced by the AD-567d ACT-R activation signal (so
        frequently/recently recalled episodes accrue stability and decay slower
        — spaced repetition), then ``strength = decayed_strength(1.0,
        stability, age)``. Recomputing from the baseline (rather than
        compounding the stored stability) means repeated sweeps converge instead
        of drifting.

        Bounded: only the first ``limit`` episodes are visited per call — never a
        full-collection rewrite. Honest-degrade: a failure on any single episode
        is logged and skipped, and a top-level failure returns the partial
        counts. Decay must NEVER abort the dream cycle.

        Returns ``{"swept": N, "reinforced": M}`` where ``swept`` is the number
        of episodes successfully written and ``reinforced`` is how many had a
        positive activation signal that grew their stability.
        """
        counts = {"swept": 0, "reinforced": 0}
        if not self._collection:
            return counts

        try:
            page = await asyncio.to_thread(
                self._collection.get,
                include=["metadatas"],
                limit=limit,
                offset=0,
            )
        except Exception:
            logger.debug("AD-873: episode decay sweep page read failed", exc_info=True)
            return counts

        ids = (page or {}).get("ids") or []
        if not ids:
            return counts
        metas = page.get("metadatas") or [{} for _ in ids]

        # AD-567d: batch the reinforcement signal so revisited memories decay
        # slower. Missing tracker / failure => neutral (-inf) activation for all.
        activations: dict[str, float] = {}
        if activation_tracker is not None:
            try:
                # BF-633: get_activations_batch is async — it MUST be awaited.
                # Without await it returns a coroutine (truthy, so `or {}` never
                # fires); every episode then hit AttributeError on `.get(...)`
                # and decay/reinforcement silently no-op'd each dream cycle.
                activations = await activation_tracker.get_activations_batch(list(ids)) or {}
            except Exception:
                logger.debug("AD-873: activation batch query failed", exc_info=True)
                activations = {}

        now = time.time()
        # BF-932 (#1670): each episode is a synchronous Chroma read and write, so the page held the event loop for the
        # whole sweep; give the loop a turn every _DECAY_EPISODES_PER_YIELD episodes.
        pacer = LoopYield(_DECAY_EPISODES_PER_YIELD)
        for i, ep_id in enumerate(ids):
            if pacer.due():
                await asyncio.sleep(0)
            try:
                meta = metas[i] if i < len(metas) else {}
                ep = self._metadata_to_episode(ep_id, "", meta or {})
                activation = activations.get(ep_id, float("-inf"))
                new_stability = reinforced_stability(
                    EBBINGHAUS_DEFAULT_STABILITY_SECONDS, activation
                )
                age = max(0.0, active_age(self._vessel_clock, float(ep.timestamp or now), now))  # AD-1375
                new_strength = decayed_strength(1.0, new_stability, age)
                ok = await self.update_episode_metadata(
                    ep_id,
                    {"strength": float(new_strength), "stability": float(new_stability)},
                )
                if ok:
                    counts["swept"] += 1
                    if math.isfinite(activation) and activation > 0.0:
                        counts["reinforced"] += 1
            except Exception:
                logger.debug(
                    "AD-873: episode decay failed for %s; skipping", ep_id, exc_info=True
                )
                continue

        return counts

    async def update_episode_validity(self, episode_id: str, valid_until: float) -> bool:
        """AD-579c: Update valid_until metadata for an existing episode."""
        if not self._collection:
            return False

        try:
            result = self._collection.get(ids=[episode_id], include=["metadatas"])
        except Exception:
            logger.debug("AD-579c: Failed to load episode %s for validity update", episode_id[:8], exc_info=True)
            return False

        if not result or not result.get("ids"):
            return False

        metadatas = result.get("metadatas") or []
        if not metadatas or metadatas[0] is None:
            return False

        metadata = dict(metadatas[0])
        metadata["valid_until"] = float(valid_until)

        try:
            self._collection.update(ids=[episode_id], metadatas=[metadata])
        except Exception:
            logger.debug("AD-579c: Failed to update validity for episode %s", episode_id[:8], exc_info=True)
            return False
        return True

    def _force_update(self, episode: Episode) -> None:
        """Bypass write-once for migration only. Do not call from normal code paths."""
        if not self._collection:
            return
        # AD-541f: Log the overwrite (best-effort, sync path)
        if self._eviction_audit:
            agent_id = episode.agent_ids[0] if episode.agent_ids else "unknown"
            try:
                import asyncio
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(self._eviction_audit.record_eviction(
                        episode_id=episode.id,
                        agent_id=agent_id,
                        reason="force_update",
                        process="_force_update",
                        details="migration overwrite",
                        episode_timestamp=episode.timestamp,
                    ))
            except Exception:
                pass  # Best-effort audit for sync path
        metadata = self._episode_to_metadata(episode)
        self._collection.upsert(
            ids=[episode.id],
            documents=[self._prepare_document(episode)],
            metadatas=[metadata],
        )

    async def _start_episode_archive(self, db_dir: Path) -> None:
        """AD-1340: open the archive. Delete mode never creates the file.

        In delete mode the archive is opened only if a file from earlier
        archive mode exists, so that erasure can still clear it; eviction
        never writes to it in that mode.
        """
        path = db_dir / ARCHIVE_FILENAME
        if self._eviction_disposition_mode == "delete" and not path.exists():
            self._archive_state = "absent"
            return
        archive = EpisodeArchive(str(path), connection_factory=self._archive_connection_factory)
        try:
            await archive.start()
        except Exception:
            logger.warning(
                "AD-1340: episode archive failed to open at %s; archive-mode eviction keeps "
                "episodes live and erasure refuses until it opens",
                path, exc_info=True,
            )
            self._archive_state = "failed"
            return
        self._episode_archive = archive
        self._archive_state = "open"

    def _archive_or_none(self) -> EpisodeArchive | None:
        """The open archive; None if there is none to read; raise if it failed to open."""
        if self._archive_state == "open" and self._episode_archive is not None:
            return self._episode_archive
        if self._archive_state == "failed":
            raise EpisodeArchiveUnavailable("episode_archive_unavailable_for_erase")
        return None

    def _warn_archive_unavailable(self, count: int) -> None:
        now = time.monotonic()
        if now - self._archive_warned_at < _ARCHIVE_WARN_INTERVAL_S:
            return
        self._archive_warned_at = now
        logger.warning(
            "AD-1340: episode archive unavailable; %d episode(s) kept live instead of archived "
            "(the store may exceed max_episodes until the archive opens)",
            count,
        )

    async def _archive_records(self, ids: list[str], reason: str) -> dict[str, ArchiveRecord]:
        """Archive these live ids; return ``{id: the record archived}`` for the committed ones.

        AD-1340 S2b: every caller holds the store write lock, so no ERASE, restore or store() add runs between this
        live snapshot and ``archive()`` (S1 R3 condition (d) by construction), and ``_remove_from_live`` compares the
        live record with the returned snapshot just before it deletes (prerequisite (c)).
        """
        archive = self._episode_archive
        if self._archive_state != "open" or archive is None:
            self._warn_archive_unavailable(len(ids))
            return {}
        try:
            result = self._collection.get(ids=list(ids), include=["documents", "metadatas"])
            got_ids = list((result or {}).get("ids") or [])
            docs = list((result or {}).get("documents") or [])
            metas = _metadata_by_id(got_ids, (result or {}).get("metadatas"))
            records = [
                ArchiveRecord(
                    episode_id=eid,
                    document=(docs[i] if i < len(docs) else "") or "",
                    metadata=metas[eid],
                )
                for i, eid in enumerate(got_ids)
            ]
            committed = await archive.archive(records, reason=reason)
        except Exception:
            logger.warning(
                "AD-1340: archive write failed; %d episode(s) stay live", len(ids), exc_info=True,
            )
            return {}
        return {record.episode_id: record for record in records if record.episode_id in committed}

    async def _erase_fts_file(self, ids: list[str]) -> bool:
        """AD-1340 R1: clear the FTS file through the ConnectionFactory when no FTS handle is open.

        Never creates the file. True when there is nothing to clear or it was cleared.
        """
        path = Path(self.db_path).parent / _FTS_FILENAME
        if not path.exists():
            return True  # no FTS file: nothing was ever written there
        from probos.storage.sqlite_factory import default_factory
        db: Any = None
        try:
            db = await default_factory.connect(str(path))
            cursor = await db.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'episode_fts'"
            )
            if not await cursor.fetchone():
                return True  # the FTS table was never created: nothing to clear
            return await _delete_fts_rows(db, ids)
        except Exception:
            logger.error(
                "AD-1340: erasure could not open or clear the FTS file at %s; "
                "the erase will report it incomplete", path, exc_info=True,
            )
            return False  # the FTS file holds text ERASE could not clear
        finally:
            if db is not None:
                try:
                    await db.close()
                except Exception:
                    logger.debug("AD-1340: closing the FTS erasure handle failed", exc_info=True)

    async def _cleanup_sidecars(self, ids: list[str], *, strict: bool = False) -> None:
        """FTS5, activation and participant cleanup (AD-567b/d, AD-570b).

        Best-effort for archive/delete eviction, as before AD-1340. With
        ``strict`` (ERASE) a failure raises after every cleanup was attempted,
        and a store with no open handle (the feature off, a failed start, a
        stopped handle) is cleared through its own file; only a missing file
        counts as nothing to clear (AD-1340 R1).
        """
        failures: list[str] = []
        if self._fts_db is not None:
            if not await _delete_fts_rows(self._fts_db, ids):
                failures.append("episode_fts")
        elif strict and not await self._erase_fts_file(ids):
            failures.append("episode_fts")
        tracker = self._activation_tracker
        if tracker is not None and (not strict or tracker.is_open):
            try:
                await tracker.delete_episode_accesses(ids)
            except Exception:
                logger.debug("AD-567d: Activation cleanup failed", exc_info=True)
                failures.append("activation")
        elif strict and not await _erase_store_file("activation", self._activation_db_path, ids):
            failures.append("activation")
        index = self._participant_index
        if index is not None and (not strict or index.is_open):
            try:
                await index.delete_episodes(ids)
            except Exception:
                logger.debug("AD-570b: Participant index eviction cleanup failed", exc_info=True)
                failures.append("participant_index")
        elif strict and not await _erase_store_file("participant_index", self._participant_index_db_path, ids):
            failures.append("participant_index")
        if strict and failures:
            logger.error(
                "AD-1340: erasure could not clear %s for %d episode(s)", ", ".join(failures), len(ids),
            )
            raise EpisodeErasureIncomplete("erasure_sidecar_cleanup_failed:" + ",".join(failures))

    async def _remove_from_live(
        self,
        candidate_ids: list[str],
        metadata_by_id: dict[str, dict],
        *,
        reason: str,
        process: str,
        details: str,
        outcome: str,
    ) -> list[str]:
        """AD-1340: the one removal sequence for capacity, dream and erase evictions.

        Archive mode: archive and commit, then audit, then delete from ChromaDB
        ONLY the ids whose archive row committed, then clean the sidecars.
        Delete and erase: the same sequence without the archive step. Erase
        leaves the sidecars to ``_erase_ids``, which sweeps every requested id.
        AD-1340 S2b: every caller holds the store write lock. Archive and delete
        skip an id whose store() tail is still writing its index rows (it stays
        live this round). Archive mode re-reads the records just before the
        delete and deletes only those still equal to the payload archived
        (prerequisite (c)). A stop() inside the sequence keeps the ids live;
        under ERASE it raises.
        """
        ids = list(candidate_ids)
        archive_refs: dict[str, str] = {}
        committed: dict[str, ArchiveRecord] = {}
        if outcome != DISPOSITION_ERASED:  # AD-1340 S2b (a): ERASE waits for store tails itself (R3)
            pending_tails = self._get_store_tails()
            ids = [eid for eid in ids if eid not in pending_tails]  # AD-1340 S2b (a): a store() still indexing an id keeps it live
            if not ids:
                return []
        if outcome == DISPOSITION_ARCHIVED:
            committed = await self._archive_records(ids, reason)
            ids = [eid for eid in ids if eid in committed]
            if not ids:
                return []
            archive_refs = {eid: record.archive_ref for eid, record in committed.items()}
        if self._eviction_audit:
            records = []
            for eid in ids:
                meta = metadata_by_id.get(eid) or {}
                records.append({
                    "episode_id": eid,
                    "agent_id": primary_agent_id(meta),
                    "content_hash": meta.get("content_hash", ""),
                    "episode_timestamp": meta.get("timestamp", 0.0),
                    "archive_ref": archive_refs.get(eid, ""),
                })
            try:
                await self._eviction_audit.record_batch_eviction(
                    records,
                    reason=reason,
                    process=process,
                    details=details,
                    disposition=outcome,
                )
            except Exception as exc:
                logger.warning("Eviction audit failed: %s", exc)
        collection = self._collection  # AD-1340 S2b: re-read after the awaits above; a stop() clears it
        if collection is None:  # AD-1340 S2b: a stop() inside an eviction or an erase
            if outcome == DISPOSITION_ERASED:
                raise EpisodeErasureIncomplete("erasure_live_store_unavailable")  # AD-1340 S2b: a stop() inside the erase
            logger.warning(
                "AD-1340 S2b: the live store stopped during eviction; %d episode(s) stay live", len(ids),
            )
            return []
        if outcome == DISPOSITION_ARCHIVED:
            ids = _unchanged_since_archived(collection, ids, committed)  # AD-1340 S2b (c): no await between this re-read and the delete
            if not ids:
                return []  # AD-1340 S2b (c): never a delete with no ids
        collection.delete(ids=list(ids))
        if outcome != DISPOSITION_ERASED:  # ERASE: _erase_ids sweeps every requested id, strictly
            await self._cleanup_sidecars(ids)
        return ids

    async def _erase_ids(self, episode_ids: list[str], reason: str) -> int:
        """AD-1340: ERASE removes every copy -- live row, sidecars, archive rows.

        Unlike archive/delete eviction this propagates: an erasure that
        silently leaves a copy behind is the worse failure (BF-868). Every phase
        (the live delete, the archive audit and erase, the sidecar sweep of every
        requested id) is attempted; the first failure is raised after the last,
        so one failed phase never spares another copy and a retry can finish.
        AD-1340 R2: the live and archive phases run inside the store write lock
        (the sweep after release), so a concurrent restore of an id is wholly before
        or wholly after them.
        AD-1340 R3: before the sweep it waits (bounded) for any store() of these ids whose index inserts were still running, and raises `erasure_store_tail_pending` if one does not finish.
        """
        requested = list(dict.fromkeys(eid for eid in episode_ids if eid))
        if not requested:
            return 0
        errors: list[Exception] = []
        live_ids: list[str] = []
        only_ids: list[str] = []
        tail_events: list[asyncio.Event] = []
        # AD-1340 R2: restore_from_archive holds this lock from its archive read to its last sidecar insert, so a
        # restore is wholly before these two phases (and erased by them) or wholly after (it finds no archived
        # record). On success the sweep below needs no lock: no restore can re-create a copy for these ids.
        async with self._get_store_write_lock():  # AD-1340 R2: restore cannot interleave the live and archive phases
            try:
                if not self._collection:
                    raise EpisodeErasureIncomplete("erasure_live_store_unavailable")  # stopped or never started
                result = self._collection.get(ids=requested, include=["metadatas"])
                if result and result["ids"]:
                    live_ids = list(result["ids"])
                    await self._remove_from_live(
                        live_ids,
                        _metadata_by_id(live_ids, result["metadatas"]),
                        reason=reason,
                        process="evict_by_ids",
                        details=f"batch of {len(live_ids)}, reason={reason}",
                        outcome=DISPOSITION_ERASED,
                    )
            except Exception as exc:
                errors.append(exc)  # live phase: the archive and the sweep still run
            live_set = set(live_ids)
            try:
                archive = self._archive_or_none()
                if archive is not None:
                    archived_keys = await archive.archived_keys(requested)
                    archive_only = [key for key in archived_keys if key[0] not in live_set]
                    only_ids = list(dict.fromkeys(key[0] for key in archive_only))
                    if only_ids:
                        if self._eviction_audit:
                            records = [
                                {"episode_id": eid, "agent_id": agent_id, "content_hash": content_hash,
                                 "episode_timestamp": episode_ts, "archive_ref": ""}
                                for eid, content_hash, agent_id, episode_ts in archive_only
                            ]
                            try:
                                await self._eviction_audit.record_batch_eviction(
                                    records,
                                    reason=reason,
                                    process="evict_by_ids",
                                    details=f"archive-only batch of {len(only_ids)}, reason={reason}",
                                    disposition=DISPOSITION_ERASED,
                                )
                            except Exception as exc:
                                logger.warning("Eviction audit failed: %s", exc)
                    await archive.erase(requested)
            except Exception as exc:
                errors.append(exc)  # archive phase: raised after the sweep
            # AD-1340 R3: a store() whose add ran before this lock was taken may still be in its FTS and participant
            # inserts (BF-669 releases the lock before them). Snapshot those tails here, inside the lock, so a store
            # that starts after this erase is not waited for; wait for them below, outside the lock.
            tail_events = [event for eid in requested for event in self._get_store_tails().get(eid, ())]
        if tail_events and not await _store_tails_finished(tail_events):
            errors.append(EpisodeErasureIncomplete("erasure_store_tail_pending"))  # a late insert may follow the sweep
        # Keyed on the REQUEST, not on what was found: a retry after a failure that
        # already deleted the live row finds no copy, and only this sweep still
        # clears the FTS text and index rows that failure left.
        try:
            await self._cleanup_sidecars(requested, strict=True)
        except EpisodeErasureIncomplete as exc:
            errors.append(exc)
        if errors:
            for extra in errors[1:]:
                logger.error(
                    "AD-1340: erasure also failed: %r; the first failure is raised once every phase was attempted",
                    extra,
                )
            raise errors[0]
        return len(live_set | set(only_ids))

    async def get_archived_metadata_versions(self, episode_id: str) -> list[dict[str, Any]]:
        """AD-1340 R1: raw metadata of EVERY archived version of an episode (erasure's attachment lookup).

        ERASE deletes every archive row for the id, so every version's attachments
        are in scope. A service read, not a recall surface. An archive that failed
        to open yields no versions: ERASE raises `episode_archive_unavailable_for_erase`
        after every other phase, so the live copy is still erased and a retry finds
        the archived versions once the archive opens. Raises if a row cannot be decoded.
        """
        try:
            archive = self._archive_or_none()
        except EpisodeArchiveUnavailable:
            logger.warning("AD-1340: the archive is unavailable; archived attachment ids cannot be read", exc_info=True)
            return []  # the archive failed to open: ERASE reports it after every other phase
        if archive is None:
            return []
        return [dict(r.metadata) for r in await archive.get_versions([episode_id])]

    async def iter_archived_episodes(self, *, page_size: int = 500) -> AsyncIterator[Episode]:
        """AD-1340: every archived episode, rehydrated (erasure cascades).

        A service read, not a recall surface. Raises if the archive failed to open.
        A record that cannot be rehydrated is logged and skipped; after the scan,
        ``EpisodeArchiveIntegrityError`` reports how many (AD-1340 R1), so a cascade
        never silently leaves a record out.
        """
        archive = self._archive_or_none()
        if archive is None:
            return
        unrehydrated = 0
        async for record in archive.iter_records(page_size=page_size):
            try:
                episode = self._metadata_to_episode(record.episode_id, record.document, dict(record.metadata))
            except Exception as exc:  # AD-1446 (#2359): no traceback, because a conversion error can quote a stored value
                unrehydrated += 1
                logger.warning(
                    "AD-1340: archived episode %s could not be rehydrated (%s); erasure cascades cannot match it",
                    record.episode_id, type(exc).__name__,
                )
                continue
            yield episode
        if unrehydrated:
            raise EpisodeArchiveIntegrityError(f"episode_archive_rows_unrehydratable:{unrehydrated}")

    def _archive_for_lookup(self) -> EpisodeArchiveLookups:
        """AD-1340 S2a: the open archive for a deliberate lookup, else a typed error (never an empty result)."""
        archive = self._episode_archive
        if self._archive_state == "open" and archive is not None:
            return archive.lookups
        if self._archive_state == "failed":
            raise EpisodeArchiveUnavailable("episode_archive_failed_to_open")
        raise EpisodeArchiveUnavailable("episode_archive_not_open")  # AD-1340 S2a: no archive is never an empty result

    async def lookup_archived_by_id(self, episode_id: str, *, accessor: str) -> ArchiveLookupResult:
        """AD-1340 S2a: the Captain's audited read of one archived episode (``EpisodeArchiveLookups.lookup_by_id``).

        Not a recall surface. Takes no lock and never reads the live store or any sidecar.
        """
        return await self._archive_for_lookup().lookup_by_id(episode_id, accessor=accessor)

    async def lookup_archived_by_agent(
        self,
        agent_id: str,
        *,
        since: float | None = None,
        until: float | None = None,
        limit: int = LOOKUP_DEFAULT_LIMIT,
        accessor: str,
    ) -> ArchiveLookupResult:
        """AD-1340 S2a: the Captain's audited read by primary agent and time (``EpisodeArchiveLookups.lookup_by_agent``).

        Not a recall surface. Takes no lock and never reads the live store or any sidecar.
        """
        return await self._archive_for_lookup().lookup_by_agent(
            agent_id, since=since, until=until, limit=limit, accessor=accessor,
        )

    async def restore_from_archive(
        self, episode_id: str, *, accessor: str = _RESTORE_DEFAULT_ACCESSOR,
    ) -> Episode:
        """AD-1340: put one archived episode back in the live store, byte-equal.

        Never goes through store(): the rate limits, dedup and write-once guard would refuse or alter it.
        Restores the latest archived version, the one an S2a lookup shows (``get_records``). Refuses an id that
        is already live and, AD-1340 S2b (b), a live store already at ``max_episodes``. The archive row is kept;
        re-eviction stores the current payload when metadata changed after the restore. Activation restarts from
        this one access, so the next Step 12 may prune the episode again (re-archived, never lost).
        ``accessor`` names the caller in the ``archive_access`` row.
        AD-1340 R2: the store write lock is held from the archive read to the live add, so a concurrent ERASE of
        the id is wholly before or wholly after.
        AD-1340 S2b: all or nothing. The access row, then every sidecar row, then the live add LAST, with no await
        between the final stop() check and the add. A failed sidecar insert raises
        ``episode_archive_restore_incomplete:<store>`` (``live_add`` for the add itself); a stop() at any await raises
        ``EpisodeArchiveUnavailable``. Either way the sidecar rows are undone and nothing is live, except after an add
        that raised while the live store may hold the id: its rows are kept (``episode_archive_restore_unconfirmed``).
        """
        if not isinstance(accessor, str) or not accessor.strip():
            raise ValueError("episode_archive_restore_accessor_invalid")
        archive = self._episode_archive
        collection = self._collection  # AD-1340 S2b: bound once; a stop() replaces self._collection, never this
        if self._archive_state != "open" or archive is None or collection is None:
            raise EpisodeArchiveUnavailable("episode_archive_unavailable")
        # AD-1340 R2: ERASE holds this lock across its live and archive phases. The archive read, the live-id check,
        # the access row, the add and the sidecar inserts are one critical section (unlike store(), BF-669), so an
        # erase of this id is wholly before the restore (no record) or wholly after it (every copy removed).
        async with self._get_store_write_lock():  # AD-1340 R2: read, check, add and index in one critical section with ERASE
            records = await archive.get_records([episode_id])
            _require_same_collection(self._collection, collection)  # AD-1340 S2b: a stop() during the archive read
            if not records:
                raise EpisodeArchiveNotFound("episode_archive_not_found")
            record = records[0]
            episode = self._metadata_to_episode(record.episode_id, record.document, dict(record.metadata))
            live = collection.get(ids=[record.episode_id], include=[])
            if live and live.get("ids"):
                raise EpisodeArchiveConflict("episode_archive_restore_live_id")
            if collection.count() >= self.max_episodes:  # AD-1340 S2b (b): a restore never takes the store over budget
                raise EpisodeArchiveConflict("episode_archive_restore_over_capacity")
            # Audit before action: an access that cannot be recorded stops the restore before anything changed.
            await archive.record_access(record.episode_id, accessor=accessor, purpose="restore")
            await self._write_restore_sidecars(collection, episode, record)  # AD-1340 S2b A1: ends with the live add
        return episode

    async def _write_restore_sidecars(self, collection: Any, episode: Episode, record: ArchiveRecord) -> None:
        """AD-1340 S2b: the restored id's FTS, participant and activation rows, then the live add as the commit point.

        ``restore_from_archive`` calls this inside the store write lock. Stale rows for the id (it is not live, so
        any row is stale) are cleared first; a store with no open handle is skipped, as store() skips it. A re-check
        that no stop() replaced ``collection`` is followed by the live add with no await between. On a failed insert,
        a failed add, a stop() or a cancellation the rows written are cleared, reaching a store stop() closed through
        its file, and the error propagates: a stop() as ``EpisodeArchiveUnavailable``, a failed insert or add as
        ``episode_archive_restore_incomplete:<store>``, a cancellation as itself. AD-1340 S2b A1: an add that raised
        while the live store may hold the id keeps the rows and raises ``episode_archive_restore_unconfirmed``.
        """
        ids = [episode.id]
        await self._cleanup_sidecars(ids)  # AD-1340 S2b: no stale row is carried into the restored episode
        stage = "episode_fts"
        try:
            fts_db = self._fts_db
            if fts_db is not None:
                fts_content = (episode.user_input or "") + " " + (episode.reflection or "")
                await fts_db.execute(
                    "INSERT INTO episode_fts(episode_id, content) VALUES (?, ?)", (episode.id, fts_content),
                )
                await fts_db.commit()
            stage = "participant_index"
            index = self._participant_index
            if index is not None:
                participants = episode.anchors.participants if episode.anchors else []
                await index.record_episode(episode.id, episode.agent_ids, participants)
            stage = "activation"
            tracker = self._activation_tracker
            if tracker is not None:
                await tracker.record_access(episode.id, access_type="archive_restore")
            _require_same_collection(self._collection, collection)  # AD-1340 S2b: the last check; the live add follows with no await
            stage = "live_add"
            collection.add(ids=[record.episode_id], documents=[record.document], metadatas=[dict(record.metadata)])
        except BaseException as exc:
            kept = stage == "live_add" and _restore_add_may_have_landed(collection, episode.id)
            if kept:  # AD-1340 S2b A1: never clear the rows of an id the live store may hold
                logger.warning(
                    "AD-1340 S2b: the live add of %s raised but the id may be live (%s); its index rows are kept",
                    episode.id[:8], type(exc).__name__,
                )
            else:
                try:
                    await self._cleanup_sidecars(ids, strict=True)  # AD-1340 S2b: undo, reaching a store stop() closed through its file
                except EpisodeErasureIncomplete:
                    logger.warning(
                        "AD-1340 S2b: a failed restore of %s left index rows it could not clear; an ERASE of the id "
                        "clears them", episode.id[:8],
                    )
            if not isinstance(exc, Exception):  # AD-1340 S2b: a cancellation is undone, then keeps its type
                raise
            if kept:
                raise EpisodeArchiveError("episode_archive_restore_unconfirmed") from exc
            _require_same_collection(self._collection, collection)  # AD-1340 S2b: a stop() caused the failure
            logger.warning(
                "AD-1340 S2b: restore of %s could not write its %s row (%s); nothing was made live",
                episode.id[:8], stage, type(exc).__name__,
            )
            raise EpisodeArchiveError(f"episode_archive_restore_incomplete:{stage}") from exc

    async def _evict(self) -> None:
        """Capacity eviction: archive (or delete) the oldest live episodes beyond ``max_episodes``.

        AD-1340 S2b (a): the victims are chosen outside the store write lock, then removed in chunks of at most
        ``_EVICTION_LOCK_CHUNK`` ids, each inside the lock from its archive snapshot to its sidecar cleanup, so no
        restore, ERASE or store() add interleaves a chunk and a store() waits for one chunk at most. store() calls
        this after its own locked section, so the non-reentrant lock is free here. A victim that left the live
        store before its chunk ran is not found again.
        """
        collection = self._collection
        if collection is None:  # AD-1340 S2b: a stopped memory evicts nothing
            return
        count = collection.count()
        if count > self.max_episodes:
            excess = count - self.max_episodes
            # Get oldest episodes by timestamp
            result = collection.get(
                include=["metadatas"],
            )
            if result and result["ids"] and result["metadatas"]:
                # Sort by timestamp ascending (oldest first)
                paired = list(zip(result["ids"], result["metadatas"]))
                paired.sort(key=lambda x: x[1].get("timestamp", 0))
                to_evict = paired[:excess]
                ids_to_delete = [p[0] for p in to_evict]
                metadata_by_id = {eid: dict(meta or {}) for eid, meta in to_evict}
                outcome = resolve_disposition("capacity", None, self._eviction_disposition_mode)
                lock = self._get_store_write_lock()
                for start in range(0, len(ids_to_delete), _EVICTION_LOCK_CHUNK):
                    chunk = ids_to_delete[start:start + _EVICTION_LOCK_CHUNK]
                    async with lock:  # AD-1340 S2b (a): capacity eviction holds the store lock for one chunk
                        # AD-1340: archive (or delete) through the one removal sequence.
                        await self._remove_from_live(
                            chunk,
                            {eid: metadata_by_id[eid] for eid in chunk},
                            reason="capacity",
                            process="_evict",
                            details=f"batch of {len(chunk)}, budget={self.max_episodes}",
                            outcome=outcome,
                        )

    async def evict_by_ids(
        self,
        episode_ids: list[str],
        reason: str = "activation_pruning",
        *,
        disposition: EvictionDisposition | None = None,
    ) -> int:
        """AD-567d / AD-1340: evict specific episodes by id.

        Dream Step 12, erasure and test cleanup call this. The disposition is
        decided once, by :func:`resolve_disposition`: an explicit
        ``EvictionDisposition.ERASE`` erases every copy (only the AD-754
        erasure manager and qualification-test cleanup pass it); anything else
        archives (``memory.eviction_disposition: archive``) or deletes
        (``delete``). No reason string ever erases.

        Returns the count of episodes removed from the live store; for ERASE,
        removed from the live store or the archive. ERASE propagates failures.
        AD-1340 S2b: the non-ERASE path holds the store write lock per chunk of `_EVICTION_LOCK_CHUNK` ids; never call it while holding that lock.
        """
        outcome = resolve_disposition(reason, disposition, self._eviction_disposition_mode)
        if not episode_ids:
            return 0
        if outcome == DISPOSITION_ERASED:
            return await self._erase_ids(list(episode_ids), reason)
        if not self._collection:
            return 0

        evicted = 0
        ids = list(episode_ids)
        lock = self._get_store_write_lock()
        try:
            for start in range(0, len(ids), _EVICTION_LOCK_CHUNK):
                chunk = ids[start:start + _EVICTION_LOCK_CHUNK]
                async with lock:  # AD-1340 S2b (a): a dream eviction holds the store lock for one chunk
                    result = self._collection.get(ids=chunk, include=["metadatas"])
                    if not result or not result["ids"]:
                        continue
                    valid_ids = result["ids"]
                    removed = await self._remove_from_live(
                        valid_ids,
                        _metadata_by_id(valid_ids, result["metadatas"]),
                        reason=reason,
                        process="evict_by_ids",
                        details=f"batch of {len(valid_ids)}, reason={reason}",
                        outcome=outcome,
                    )
                    evicted += len(removed)
        except Exception as e:
            logger.debug("evict_by_ids failed: %s", e)

        return evicted

    async def get_episode_ids_older_than(self, cutoff_timestamp: float) -> list[str]:
        """AD-567d: Return IDs of episodes with timestamp < cutoff_timestamp.

        Used by dream Step 12 to identify candidates for activation-based pruning.
        Only episodes older than the cutoff are eligible for pruning — never prune
        episodes less than 24 hours old.
        """
        if not self._collection:
            return []
        try:
            result = self._collection.get(
                where={"timestamp": {"$lt": cutoff_timestamp}},
                include=[],  # Only need IDs
            )
            return result["ids"] if result and result["ids"] else []
        except Exception:
            logger.debug("AD-567d: get_episode_ids_older_than failed", exc_info=True)
            return []

    def _is_rate_limited(self, episode: Episode) -> bool:
        """BF-039/BF-048: Check if agent has exceeded episode rate limit in the last hour."""
        if not episode.agent_ids:
            return False
        agent_id = episode.agent_ids[0]
        one_hour_ago = time.time() - 3600
        try:
            # Use get() with where filter for timestamp range
            recent = self._collection.get(
                where={"timestamp": {"$gte": one_hour_ago}},
                include=["metadatas"],
            )
        except Exception as exc:
            # BF-048: Fail CLOSED on query error — assume rate limited to prevent flooding
            logger.debug("Rate limit query failed (fail-closed): %s", exc)
            return True
        count = 0
        for meta in (recent.get("metadatas") or []):
            try:
                _ids = json.loads(meta.get("agent_ids_json", "[]"))
            except (json.JSONDecodeError, TypeError):
                _ids = []
            if agent_id in _ids:
                count += 1
        return count >= self.MAX_EPISODES_PER_HOUR

    def _is_duplicate_content(self, episode: Episode) -> bool:
        """BF-039: Check if a very similar episode was stored recently for same agent."""
        if not episode.agent_ids or not episode.user_input:
            return False
        agent_id = episode.agent_ids[0]
        window_start = time.time() - (self.SIMILARITY_WINDOW_MINUTES * 60)
        try:
            recent = self._collection.get(
                where={"timestamp": {"$gte": window_start}},
                include=["metadatas", "documents"],
            )
        except Exception:
            logger.debug("Episodic memory operation failed", exc_info=True)
            return False
        episode_words = set(episode.user_input.lower().split())
        for i, meta in enumerate(recent.get("metadatas") or []):
            try:
                _ids = json.loads(meta.get("agent_ids_json", "[]"))
            except (json.JSONDecodeError, TypeError):
                _ids = []
            if agent_id not in _ids:
                continue
            doc = (recent.get("documents") or [None])[i]
            if not doc:
                continue
            existing_words = set(doc.lower().split())
            if jaccard_similarity(episode_words, existing_words) >= self.SIMILARITY_THRESHOLD:
                return True
        return False

    # ---- recall ---------------------------------------------------

    @staticmethod
    def _composite_recall_score(
        similarity: float,
        episode: Episode,
        weights: dict[str, float],
        now: float,
        *,
        clock: VesselClock | None = None,
    ) -> float:
        """AD-873: Multiplicative composite recall score for reranking.

        Combines semantic ``similarity`` with per-episode ``strength``,
        ``recency`` (Ebbinghaus-style ``exp(-age_hours/168)``), ``importance``
        (1-10 normalized to [0,1]) and optionally AD-871 ``confidence``, each
        normalized to [0,1] and raised to its configured weight. A weight of
        ``0.0`` neutralizes its factor (``x**0 == 1``), so all-zero weights
        reduce the score to ``similarity`` — reproducing today's semantic-only
        ordering. Pure (no I/O).
        """
        def _clamp01(x: float) -> float:
            if x < 0.0:
                return 0.0
            if x > 1.0:
                return 1.0
            return x

        score = _clamp01(similarity)
        w_s = float(weights.get("strength", 0.0))
        if w_s:
            score *= _clamp01(episode.strength) ** w_s
        w_r = float(weights.get("recency", 0.0))
        if w_r:
            # AD-1375: vessel-active age with a clock, so a recorded stasis does not lower recency.
            age_hours = max(0.0, active_age(clock, float(episode.timestamp or now), now) / 3600.0)
            score *= _clamp01(math.exp(-age_hours / 168.0)) ** w_r
        w_i = float(weights.get("importance", 0.0))
        if w_i:
            score *= _clamp01(float(episode.importance) / 10.0) ** w_i
        w_c = float(weights.get("confidence", 0.0))
        if w_c:
            score *= _clamp01(episode.confidence) ** w_c
        # AD-979f: affective-salience term. Default weight 0.0 -> skipped
        # (x**0 == 1 idiom; identical to absence), so byte-identical OFF.
        w_a = float(weights.get("affect", 0.0))
        if w_a:
            score *= _clamp01(episode.affect_salience) ** w_a
        return score

    def _drop_self_contradicted(
        self,
        episodes: list[Episode],
        include_self_contradicted: bool,
    ) -> list[Episode]:
        """AD-1293 (#1200): remove episodes their own act-record contradicts.

        The single shared exclusion used by every EVIDENCE surface, so they
        cannot drift apart -- filtering some paths and not others is what
        reverted the first #1200 attempt at ``a16c6c53``.

        Applied at the END of a surface, after every fusion/merge, because a
        fusion step re-hydrates ids via ``get_by_ids`` (unfiltered by default,
        so history stays reachable) and would otherwise reinstate an episode
        an earlier filter had removed.

        Classification is by CALL SITE, not by method. HISTORY callers
        (erasure, backfill, decay/hash sweeps) never reach here: a suppressed
        record must stay auditable and erasable. An evidence caller that
        rehydrates by id opts in with ``get_by_ids(..., for_evidence=True)``.
        This repo supersedes; it does not rewrite.

        ``getattr`` rather than a direct read: 27 test modules build an
        ``EpisodicMemory`` via ``__new__`` to bypass ``__init__``, and recall
        must not raise on a partially-constructed store. Defaults to ON, the
        safe direction for a safety control (#13(a)).
        """
        if include_self_contradicted or not getattr(
            self, "_self_contradiction_recall_enabled", True
        ):
            return episodes
        return [ep for ep in episodes if not episode_is_self_contradicted(ep)]

    async def recall(
        self,
        query: str,
        k: int = 5,
        *,
        include_self_contradicted: bool = False,
    ) -> list[Episode]:
        """Semantic search — return top-k episodes by embedding similarity.

        AD-873: when composite reranking is enabled the full candidate pool is
        scored by ``strength * similarity * recency * importance`` and the top-k
        are returned; otherwise behaviour is unchanged (semantic-only).

        AD-979a: thin shim over :meth:`recall_with_confidence` (which is the
        single source of truth for the query+filter+rerank path). Callers that
        want the Feeling-of-Knowing signal call ``recall_with_confidence``
        directly; ``recall`` stays a drop-in returning just the episodes.
        """
        episodes, _confidence = await self.recall_with_confidence(
            query, k, include_self_contradicted=include_self_contradicted
        )
        return episodes

    async def recall_with_confidence(
        self,
        query: str,
        k: int = 5,
        *,
        include_self_contradicted: bool = False,
    ) -> tuple[list[Episode], RecallConfidence]:
        """AD-979a: semantic recall PLUS a Feeling-of-Knowing confidence signal.

        Same query/filter/rerank path as the historical ``recall()`` (which now
        delegates here), but it also surfaces the similarity distribution
        ``recall()`` used to discard: the best candidate similarity and the
        candidate count, classified into a ``strong``/``weak``/``none`` band
        (see :class:`RecallConfidence`). The episode list returned is exactly
        what ``recall()`` returns (byte-identical) — the only addition is the
        signal, so the *invisible miss* (best match just under the bar) becomes
        visible to the caller (AD-979b acts on it).

        The vector store returns candidates in similarity-descending order, so
        the best similarity is the first candidate's — no extra scan needed.
        """
        _none = RecallConfidence(
            band="none", best_similarity=0.0, candidate_count=0, query=query[:200],
        )
        if not self._collection:
            return [], _none

        if not query.strip():
            return [], _none

        count = self._collection.count()
        if count == 0:
            return [], _none

        rerank = self._recall_rerank_enabled
        # AD-873: widen the candidate pool when reranking so the composite
        # score has material to reorder; otherwise keep the historical window.
        n_results = min(k * (10 if rerank else 3), count)
        result = self._collection.query(
            query_texts=[query],
            n_results=n_results,
            include=["metadatas", "documents", "distances"],
        )

        if not result or not result["ids"] or not result["ids"][0]:
            return [], _none

        # AD-979a: the FoK signal is derived from the raw similarity
        # distribution (Koriat accessibility), BEFORE the relevance-threshold /
        # security filters below. Candidates come back similarity-descending, so
        # the first is the most accessible; candidate_count distinguishes
        # fast-absence (0) from a slow-gap (candidates present, best < bar).
        distances0 = result["distances"][0] if result["distances"] else []
        candidate_count = len(result["ids"][0])
        best_similarity = (1.0 - distances0[0]) if distances0 else 0.0
        confidence = RecallConfidence(
            band=classify_recall_confidence(
                best_similarity,
                candidate_count,
                relevance_threshold=self.relevance_threshold,
                weak_floor=self._recall_confidence_weak_floor,
            ),
            best_similarity=best_similarity,
            candidate_count=candidate_count,
            query=query[:200],
        )

        episodes: list[Episode] = []
        scored: list[tuple[Episode, float]] = []  # AD-873: (episode, composite)
        now = time.time()
        for i, doc_id in enumerate(result["ids"][0]):
            # ChromaDB cosine distance: distance = 1 - similarity
            distance = result["distances"][0][i] if result["distances"] else 0.0
            similarity = 1.0 - distance

            if similarity < self.relevance_threshold:
                continue

            metadata = result["metadatas"][0][i] if result["metadatas"] else {}
            document = result["documents"][0][i] if result["documents"] else ""
            ep = self._metadata_to_episode(doc_id, document, metadata)

            # AD-607a: recall-time anomaly gate (observational by default)
            if self._security_anomaly_drop(ep, query=query, anchor_query=None):
                continue

            if rerank:
                # AD-873: collect the FULL pool (no early break) for reranking.
                composite = self._composite_recall_score(
                    similarity, ep, self._recall_rerank_weights, now, clock=self._vessel_clock,
                )
                scored.append((ep, composite))
                continue

            episodes.append(ep)

            if len(episodes) >= k:
                break

        if rerank:
            # Stable sort by composite desc. ChromaDB returned candidates in
            # similarity-desc order, so neutral (all-zero) weights make the
            # composite equal to similarity and preserve semantic-only order.
            scored.sort(key=lambda t: t[1], reverse=True)
            dense_episodes = [ep for ep, _ in scored[:k]]
        else:
            dense_episodes = episodes

        # AD-979c: optional hybrid fusion with the FTS5 sparse axis. Off by
        # default and a no-op when the sparse axis returns nothing, so the
        # dense order is byte-identical unless a keyword hit actually adds/raises
        # an episode. The confidence signal above is intentionally left as the
        # DENSE Feeling-of-Knowing (AD-979a) — hybrid changes WHICH episodes are
        # returned, not how confident the cosine recall was.
        if self._hybrid_recall_enabled and self._fts_db is not None:
            dense_episodes = await self._fuse_dense_sparse(query, dense_episodes, k)

        # AD-1293 (#1200): exclude self-contradicted episodes from evidence.
        # AFTER fusion -- ``_fuse_dense_sparse`` hydrates sparse-only ids via the
        # deliberately-unfiltered ``get_by_ids``, so filtering earlier would be
        # undone here (the a16c6c53 failure). The band is recomputed only when
        # exclusion actually empties a non-empty result, so an emptied recall
        # cannot still report ``strong`` and suppress cross-agent recovery.
        _pre_exclusion = dense_episodes
        dense_episodes = self._drop_self_contradicted(
            dense_episodes, include_self_contradicted
        )
        if _pre_exclusion and not dense_episodes:
            confidence = dataclasses.replace(confidence, band="none")

        # AD-979f: classify the recall's remember/know type (off by default ->
        # recall_type stays "" -> byte-identical). Uses the final top episode.
        if self._remember_know_typing:
            _top = dense_episodes[0] if dense_episodes else None
            confidence = dataclasses.replace(
                confidence, recall_type=classify_remember_know(confidence.band, _top)
            )

        return dense_episodes, confidence

    async def _fuse_dense_sparse(
        self, query: str, dense_episodes: list[Episode], k: int
    ) -> list[Episode]:
        """AD-979c: fuse the dense episode ranking with the FTS5 keyword ranking.

        The dense list (already threshold-filtered + ordered) is the cosine
        ranking; ``keyword_search`` over an OR-of-keywords query is the sparse
        ranking. :func:`reciprocal_rank_fusion` unions them so a
        vocabulary-mismatched episode present only in the sparse ranking is
        surfaced, while a confident dense hit not matched by keyword is retained.
        Sparse-only ids are hydrated via ``get_by_ids``. Tier-2 honest-degrade:
        an empty/failed sparse axis returns the dense list unchanged
        (byte-identical to AD-979a recall).
        """
        try:
            # BF-630: keyword_search OR-expands the natural-language query
            # internally now (it was pre-expanded here); pass the raw query so
            # the NL->FTS translation lives in one place. Behaviour identical.
            sparse_hits = await self.keyword_search(query, k=k * 3)
            sparse_ids = [eid for eid, _rank in sparse_hits]
            if not sparse_ids:
                return dense_episodes
            dense_ids = [e.id for e in dense_episodes]
            fused = reciprocal_rank_fusion(
                [dense_ids, sparse_ids], k=self._hybrid_rrf_k
            )
            fused_ids = [eid for eid, _score in fused][:k]
            # Reuse the dense Episodes we already have; hydrate sparse-only ids.
            have: dict[str, Episode] = {e.id: e for e in dense_episodes}
            missing = [eid for eid in fused_ids if eid not in have]
            if missing:
                for ep in await self.get_by_ids(missing):
                    # BF-938 (#1680): get_by_ids is unfiltered, so an episode the dense loop's AD-607 gate dropped came
                    # back here whenever it matched a keyword. Each hydrated episode passes the same gate.
                    if self._security_anomaly_drop(ep, query=query):  # BF-938: the AD-607 gate, as the dense loop applies it
                        continue
                    have[ep.id] = ep
            return [have[eid] for eid in fused_ids if eid in have]
        except Exception:
            logger.debug(
                "AD-979c: hybrid fusion failed; returning dense recall", exc_info=True,
            )
            return dense_episodes

    async def recall_with_control(
        self, query: str, k: int = 5, *, max_expansions: int = 1,
        include_self_contradicted: bool = False,
    ) -> tuple[list[Episode], RecallConfidence, list[str]]:
        """AD-979b: recall with a bounded metacognitive control loop.

        Nelson & Narens (1990): the monitor signal drives a control action.
        First a normal :meth:`recall_with_confidence` (the monitor). Then
        :func:`decide_recall_control` maps the band to an action:

          * ``accept`` (strong) / ``abstain`` (none) -> return immediately, NO
            extra work — zero cost on the happy path and on genuine absence.
          * ``expand`` (weak — the invisible miss) -> issue at most
            ``max_expansions`` reformulated/expanded re-queries
            (:func:`recall_expansion_variants`); adopt a variant's result only
            when it is strictly MORE accessible (higher best similarity), and
            stop early once a variant reaches ``strong``.

        Returns ``(episodes, confidence, actions)`` where ``actions`` is the
        audit trail (e.g. ``["expand", "requery:weak", "requery:strong"]``) so
        the caller can report honestly (AD-592): a still-``weak``/``none`` final
        band means "I looked, expanded, and remain uncertain" — never a
        fabricated answer. The returned confidence is the BEST one found.
        """
        episodes, confidence = await self.recall_with_confidence(
            query, k, include_self_contradicted=include_self_contradicted
        )
        action = decide_recall_control(confidence.band)
        actions: list[str] = [action]
        if action != "expand" or max_expansions <= 0:
            return episodes, confidence, actions

        for variant in recall_expansion_variants(query, max_n=max_expansions):
            v_eps, v_conf = await self.recall_with_confidence(
                variant, k, include_self_contradicted=include_self_contradicted
            )
            actions.append(f"requery:{v_conf.band}")
            if v_conf.best_similarity > confidence.best_similarity:
                episodes, confidence = v_eps, v_conf
            if confidence.band == "strong":
                break
        return episodes, confidence, actions

    async def retrieve_contrastive_episodes(
        self, query: str, k: int = 2, *, include_self_contradicted: bool = False,
    ) -> list[Episode]:
        """AD-655: return mid-band-similarity episodes (NOT top-k).

        Definition: episodes whose semantic similarity to the query is in
        the [0.4, 0.65] band -- relevant enough to be on-topic, distant
        enough to potentially carry contrasting outcome signal. Band
        thresholds are v1 defaults; AD-655b will introduce a Pydantic
        config knob.
        """
        if not self._collection:
            return []
        if not query.strip():
            return []
        count = self._collection.count()
        if count == 0:
            return []

        n_results = min(k * 5, count)
        result = self._collection.query(
            query_texts=[query],
            n_results=n_results,
            include=["metadatas", "documents", "distances"],
        )
        if not result or not result["ids"] or not result["ids"][0]:
            return []

        # AD-655 mid-band thresholds (similarity = 1 - distance)
        _MID_BAND_LOW = 0.4
        _MID_BAND_HIGH = 0.65

        contrastive: list[Episode] = []
        for i, doc_id in enumerate(result["ids"][0]):
            distance = result["distances"][0][i] if result["distances"] else 0.0
            similarity = 1.0 - distance
            if not (_MID_BAND_LOW <= similarity <= _MID_BAND_HIGH):
                continue
            metadata = result["metadatas"][0][i] if result["metadatas"] else {}
            document = result["documents"][0][i] if result["documents"] else ""
            ep = self._metadata_to_episode(doc_id, document, metadata)
            contrastive.append(ep)
            if len(contrastive) >= k:
                break

        # AD-1293 (#1200): contrastive hits feed decision-making, so they are
        # EVIDENCE and are excluded on the same predicate as every other.
        contrastive = self._drop_self_contradicted(
            contrastive, include_self_contradicted
        )
        # BF-984 (#1830): AD-607's recall verdict, before the CONTRASTIVE_RECALL report, which names what is returned.
        contrastive = self._drop_security_anomalies(contrastive, query=query)

        # AD-655: emit CONTRASTIVE_RECALL when an emit hook is wired
        emit = getattr(self, "_emit_event", None)
        if emit is not None and contrastive:
            try:
                from probos.events import EventType
                emit(
                    EventType.CONTRASTIVE_RECALL,
                    {
                        "query_len": len(query),
                        "episode_ids": [ep.id for ep in contrastive],
                    },
                )
            except Exception:
                logger.debug("AD-655: CONTRASTIVE_RECALL emit failed", exc_info=True)
        return contrastive

    async def recall_by_anchor_scored(
        self,
        *,
        agent_id: str = "",
        department: str = "",
        channel: str = "",
        trigger_type: str = "",
        trigger_agent: str = "",
        watch_section: str = "",
        participants: list[str] | None = None,
        time_range: tuple[float, float] | None = None,
        semantic_query: str = "",
        limit: int = 50,
        trust_network: Any = None,
        hebbian_router: Any = None,
        intent_type: str = "",
        weights: dict[str, float] | None = None,
        convergence_bonus: float = 0.10,
        query_watch_section: str = "",
        temporal_match_weight: float = 0.10,
        temporal_mismatch_penalty: float = 0.15,
        anchor_bonus: float = 0.08,
        include_self_contradicted: bool = False,  # AD-1293 (#1200)
    ) -> list[RecallScore]:
        """AD-603: Anchor recall with full composite scoring."""
        raw_episodes = await self.recall_by_anchor(
            department=department,
            channel=channel,
            trigger_type=trigger_type,
            trigger_agent=trigger_agent,
            watch_section=watch_section,
            agent_id=agent_id,
            participants=participants,
            time_range=time_range,
            semantic_query=semantic_query,
            limit=limit,
            include_self_contradicted=include_self_contradicted,
        )

        if not raw_episodes:
            return []

        ep_similarities: dict[str, float] = {}
        collection = getattr(self, "_collection", None)
        if semantic_query and collection:
            try:
                count = collection.count()
                if count > 0:
                    from probos.knowledge.embeddings import reformulate_query

                    query_variants = (
                        reformulate_query(semantic_query)
                        if getattr(self, "_query_reformulation_enabled", True)
                        else [semantic_query]
                    )
                    n_results = min(limit * 3, count)
                    result = collection.query(
                        query_texts=query_variants,
                        n_results=n_results,
                        include=["distances"],
                    )
                    if result and result.get("ids"):
                        distances = result.get("distances") or []
                        for query_index, ids_for_query in enumerate(result["ids"]):
                            for result_index, doc_id in enumerate(ids_for_query):
                                distance = (
                                    distances[query_index][result_index]
                                    if distances and query_index < len(distances)
                                    and result_index < len(distances[query_index])
                                    else 0.0
                                )
                                similarity = 1.0 - distance
                                if doc_id not in ep_similarities or similarity > ep_similarities[doc_id]:
                                    ep_similarities[doc_id] = similarity
            except Exception:
                logger.debug("AD-603: Semantic similarity lookup for anchor episodes failed", exc_info=True)

        keyword_map: dict[str, int] = {}
        if semantic_query:
            try:
                kw_results = await self.keyword_search(semantic_query, k=limit * 3)
                for ep_id, _rank in kw_results:
                    keyword_map[ep_id] = keyword_map.get(ep_id, 0) + 1
            except Exception:
                logger.debug("AD-603: Keyword search for anchor episodes failed", exc_info=True)

        now = time.time()
        results: list[RecallScore] = []
        for ep in raw_episodes:
            semantic_similarity = ep_similarities.get(ep.id, 0.0)

            trust_weight = 0.5
            if trust_network is not None and agent_id:
                try:
                    trust_weight = trust_network.get_score(agent_id)
                except Exception:
                    trust_weight = 0.5

            hebbian_weight = 0.5
            if hebbian_router is not None and intent_type:
                try:
                    hebbian_weight = hebbian_router.get_weight(intent_type, agent_id, rel_type="intent")
                except Exception:
                    hebbian_weight = 0.5

            age_hours = (  # AD-1375: vessel-active age
                active_age(self._vessel_clock, ep.timestamp, now) / 3600.0 if ep.timestamp > 0 else 168.0 * 4
            )
            recency_weight = math.exp(-age_hours / 168.0)
            keyword_hits = keyword_map.get(ep.id, 0)
            temporal_match = bool(
                query_watch_section
                and getattr(ep, "anchors", None)
                and getattr(ep.anchors, "watch_section", "") == query_watch_section
            )

            recall_score = self.score_recall(
                episode=ep,
                semantic_similarity=semantic_similarity,
                keyword_hits=keyword_hits,
                trust_weight=trust_weight,
                hebbian_weight=hebbian_weight,
                recency_weight=recency_weight,
                weights=weights,
                convergence_bonus=convergence_bonus,
                temporal_match=temporal_match,
                temporal_match_weight=temporal_match_weight,
                temporal_mismatch_penalty=temporal_mismatch_penalty,
                query_has_temporal_intent=bool(query_watch_section),
                importance=ep.importance,
                importance_weight=0.05,
            )
            results.append(
                RecallScore(
                    episode=recall_score.episode,
                    semantic_similarity=recall_score.semantic_similarity,
                    keyword_hits=recall_score.keyword_hits,
                    trust_weight=recall_score.trust_weight,
                    hebbian_weight=recall_score.hebbian_weight,
                    recency_weight=recall_score.recency_weight,
                    anchor_confidence=recall_score.anchor_confidence,
                    tcm_similarity=recall_score.tcm_similarity,
                    composite_score=recall_score.composite_score + max(0.0, anchor_bonus),
                )
            )

        results.sort(key=lambda result: result.composite_score, reverse=True)
        return results

    async def recall_for_agent(
        self, agent_id: str, query: str, k: int = 5,
        *, include_self_contradicted: bool = False,
    ) -> list[Episode]:
        """Recall episodes scoped to a specific agent. Sovereign memory — only this agent's experiences (AD-397).

        AD-981a: a thin byte-identical shim over
        :meth:`recall_for_agent_with_confidence` (the single source of truth for
        the sovereign query+filter path). Callers that want the agent-scoped
        Feeling-of-Knowing band call that method directly; this returns just the
        episodes, so every existing caller is unchanged.
        """
        episodes, _confidence = await self.recall_for_agent_with_confidence(
            agent_id, query, k, include_self_contradicted=include_self_contradicted
        )
        return episodes

    async def recall_for_agent_with_confidence(
        self, agent_id: str, query: str, k: int = 5,
        *, include_self_contradicted: bool = False,
    ) -> tuple[list[Episode], RecallConfidence]:
        """AD-981a: sovereign agent recall PLUS the AD-979a agent-scoped
        Feeling-of-Knowing signal.

        Same sovereign query / relaxed-threshold / shard path as the historical
        ``recall_for_agent`` (which now delegates here, byte-identical), but it
        also surfaces the similarity distribution over THIS AGENT'S OWN
        candidates: the best agent-owned similarity and how many of the agent's
        episodes the query reached, classified into a ``strong``/``weak``/``none``
        band. Where :meth:`recall_with_confidence` measures GLOBAL accessibility,
        this answers "how accessible is *this agent's* memory for this query" —
        the right signal for the sovereign path and for recall calibration.

        The band is derived from the agent-owned distribution BEFORE the relaxed
        relevance cut (Koriat accessibility) and classified against the GENERAL
        ``relevance_threshold`` / ``weak_floor`` (not the relaxed agent-return
        threshold), so it is directly comparable to the global AD-979a band and
        the *invisible miss* (a relevant-ish owned memory under the confident-
        recall bar) becomes visible instead of silently dropped. When
        ``recall_fok_logging`` is enabled the band is logged per call, turning a
        live multi-agent session into a recall-calibration tool. The returned
        episode list is exactly what ``recall_for_agent`` returns.
        """
        _none = RecallConfidence(
            band="none", best_similarity=0.0, candidate_count=0, query=query[:200],
        )
        if not self._collection:
            return [], _none
        count = self._collection.count()
        if count == 0:
            return [], _none

        n_results = min(k * 5, count)
        result = self._collection.query(
            query_texts=[query],
            n_results=n_results,
            include=["metadatas", "documents", "distances"],
        )
        if not result or not result["ids"] or not result["ids"][0]:
            return [], _none

        # BF-027: relaxed threshold for agent-scoped recall. The sovereign shard
        # filter (agent_ids) already constrains results, and conversational
        # Captain queries ("what did you post?") are semantically distant from
        # stored episode text — 0.7 filters too aggressively.
        agent_recall_threshold = min(self.relevance_threshold, self._agent_recall_threshold)
        # AD-981a: agent-scoped Feeling-of-Knowing accumulators, tallied over the
        # agent's OWN candidates BEFORE the relevance cut so the invisible miss
        # (owned-but-sub-threshold) is captured. Read-only — never affects which
        # episodes are returned.
        agent_best_sim = 0.0
        agent_candidate_count = 0

        episodes: list[Episode] = []
        for i, doc_id in enumerate(result["ids"][0]):
            distance = result["distances"][0][i] if result["distances"] else 0.0
            similarity = 1.0 - distance
            metadata = result["metadatas"][0][i] if result["metadatas"] else {}

            # Sovereign shard filter — only this agent's memories.
            agent_ids_json = metadata.get("agent_ids_json", "[]")
            try:
                agent_ids = json.loads(agent_ids_json)
            except (json.JSONDecodeError, TypeError):
                agent_ids = []
            is_owned = agent_id in agent_ids

            # AD-981a: tally the agent-scoped accessibility distribution (owned
            # candidates, pre-threshold). Order of the threshold/shard filters
            # below is unchanged for the RETURNED set — both are pure `continue`
            # guards, so their intersection (and the k-cap) is identical.
            if is_owned:
                agent_candidate_count += 1
                if similarity > agent_best_sim:
                    agent_best_sim = similarity

            if similarity < agent_recall_threshold:
                continue
            if not is_owned:
                continue

            document = result["documents"][0][i] if result["documents"] else ""
            ep = self._metadata_to_episode(doc_id, document, metadata)
            # AD-541e: Content hash verification
            if self._verify_on_recall:
                stored_hash = metadata.get("content_hash", "")
                _verify_episode_hash(ep, stored_hash, metadata, self._collection)
            episodes.append(ep)
            if len(episodes) >= k:
                break

        confidence = RecallConfidence(
            band=classify_recall_confidence(
                agent_best_sim,
                agent_candidate_count,
                relevance_threshold=self.relevance_threshold,
                weak_floor=self._recall_confidence_weak_floor,
            ),
            best_similarity=agent_best_sim,
            candidate_count=agent_candidate_count,
            query=query[:200],
        )

        # AD-981a: surface the band as a calibration signal when enabled. Tier-2
        # — logging must never break recall.
        if self._recall_fok_logging:
            logger.info(
                "AD-981a recall FoK: agent=%s band=%s best_sim=%.3f "
                "owned_candidates=%d returned=%d query=%r",
                agent_id,
                confidence.band,
                confidence.best_similarity,
                confidence.candidate_count,
                len(episodes),
                query[:80],
            )

        # AD-567d: Record deliberate recall access for activation tracking
        if episodes and self._activation_tracker:
            try:
                await self._activation_tracker.record_batch_access(
                    [ep.id for ep in episodes], access_type="recall"
                )
            except Exception:
                logger.debug("AD-567d: Activation tracking failed", exc_info=True)

        # AD-981c: optional hybrid fusion with the FTS5 sparse axis, shard-
        # filtered to THIS agent's own episodes (sovereign isolation, AD-397).
        # Mirrors the global recall_with_confidence tail; the AD-981a FoK band
        # and logging above are intentionally left as the DENSE distribution —
        # hybrid changes WHICH owned episodes return, not the cosine confidence.
        # Honest-degrade: an empty/failed sparse axis returns the dense list.
        if self._hybrid_recall_enabled and self._fts_db is not None:
            episodes = await self._fuse_dense_sparse_for_agent(
                agent_id, query, episodes, k
            )

        # AD-1293 (#1200): exclude after sovereign fusion, for the same reason
        # as the global path -- the fusion tail re-hydrates ids via get_by_ids.
        # BF-984 (#1830): AD-607's recall verdict at the same point, for the same reason (it also covers the
        # sparse-hydrated ids), and before the band reset, so an enforced drop that empties the recall reports "none".
        _pre_exclusion = episodes
        episodes = self._drop_self_contradicted(episodes, include_self_contradicted)
        episodes = self._drop_security_anomalies(episodes, query=query)
        if _pre_exclusion and not episodes:
            confidence = dataclasses.replace(confidence, band="none")

        # AD-979f: classify the sovereign recall's remember/know type (off by
        # default -> recall_type stays "" -> byte-identical). Uses the final top.
        if self._remember_know_typing:
            _top = episodes[0] if episodes else None
            confidence = dataclasses.replace(
                confidence, recall_type=classify_remember_know(confidence.band, _top)
            )

        return episodes, confidence

    async def _fuse_dense_sparse_for_agent(
        self, agent_id: str, query: str, dense_episodes: list[Episode], k: int
    ) -> list[Episode]:
        """AD-981c: sovereign (shard-filtered) variant of :meth:`_fuse_dense_sparse`.

        Fuses the agent's dense (cosine) ranking with the FTS5 keyword ranking
        via Reciprocal Rank Fusion so a memory the agent owns but encoded under
        different vocabulary than the query (the cross-session "dog" miss) is
        surfaced. Unlike the global helper, the sparse axis (``keyword_search``)
        runs over the GLOBAL FTS index and ``get_by_ids`` is not shard-scoped,
        so a blind fusion would pull OTHER agents' episodes into this agent's
        sovereign recall — an AD-397 isolation breach. Every fused episode is
        therefore POST-FILTERED to ones this agent owns
        (``agent_id in episode.agent_ids``) BEFORE the k-cap: the load-bearing
        guard that keeps the sovereign shard intact. Tier-2 honest-degrade: an
        empty/failed sparse axis returns the dense list unchanged (byte-identical
        to the AD-981a dense recall).
        """
        try:
            # BF-630: keyword_search OR-expands the natural-language query
            # internally now (it was pre-expanded here); pass the raw query so
            # the NL->FTS translation lives in one place. Behaviour identical.
            sparse_hits = await self.keyword_search(query, k=k * 3)
            sparse_ids = [eid for eid, _rank in sparse_hits]
            if not sparse_ids:
                return dense_episodes
            dense_ids = [e.id for e in dense_episodes]
            fused = reciprocal_rank_fusion(
                [dense_ids, sparse_ids], k=self._hybrid_rrf_k
            )
            fused_ids = [eid for eid, _score in fused]
            # Reuse the dense Episodes we already have; hydrate sparse-only ids.
            have: dict[str, Episode] = {e.id: e for e in dense_episodes}
            missing = [eid for eid in fused_ids if eid not in have]
            if missing:
                for ep in await self.get_by_ids(missing):
                    have[ep.id] = ep
            # SOVEREIGN-LEAK GUARD (AD-397): keep only episodes this agent owns,
            # THEN cap at k. Filtering BEFORE the cap is required — capping the
            # fused ids first could discard owned episodes that sit just below a
            # non-owned keyword hit and silently under-return the agent's own
            # memories. The dense episodes are already owned (the dense loop's
            # ``is_owned`` gate), so this only ever drops sparse-hydrated hits
            # belonging to another agent's shard.
            owned: list[Episode] = []
            for eid in fused_ids:
                ep = have.get(eid)
                if ep is None or agent_id not in ep.agent_ids:
                    continue
                owned.append(ep)
                if len(owned) >= k:
                    break
            return owned
        except Exception:
            logger.debug(
                "AD-981c: sovereign hybrid fusion failed; returning dense recall",
                exc_info=True,
            )
            return dense_episodes

    async def recent_for_agent(
        self, agent_id: str, k: int = 5, *, include_self_contradicted: bool = False,
    ) -> list[Episode]:
        """BF-027: Return the k most recent episodes for a specific agent.

        Timestamp-based fallback when semantic recall returns nothing.
        No relevance threshold — just the most recent experiences.
        Does NOT record activation access (fallback scan, not deliberate recall).
        """
        if not self._collection:
            return []
        episodes = [
            self._episode_of_scanned_row(doc_id, document, metadata)
            for doc_id, metadata, document in await self._scan(_newest_shard_rows, agent_id, k, empty=[])
        ]
        # AD-1293 (#1200): after the k-cap, so an excluded episode shortens the
        # result rather than promoting an older one -- the safe direction, and
        # it keeps the single-pass scan this fallback exists to be.
        # BF-984 (#1830): AD-607's recall verdict, after the exclusion and for the same reason. No query or anchor
        # view: a recency read is judged on provenance.
        return self._drop_security_anomalies(
            self._drop_self_contradicted(episodes, include_self_contradicted)
        )

    async def recall_by_intent(
        self, intent_type: str, k: int = 5,
        *, include_self_contradicted: bool = False,
    ) -> list[Episode]:
        """Filter by intent type, then rank by recency."""
        if not self._collection:
            return []

        # Use ChromaDB where filter on intent metadata
        count = self._collection.count()
        if count == 0:
            return []

        # Query with intent filter — get all matching, limited by k
        try:
            result = self._collection.get(
                where={"intent_type": intent_type},
                include=["metadatas", "documents"],
            )
        except Exception:
            logger.debug("Episodic memory operation failed", exc_info=True)
            # Fallback: get all and filter manually
            result = self._collection.get(include=["metadatas", "documents"])

        if not result or not result["ids"]:
            return []

        # Sort by timestamp descending (most recent first)
        paired = list(zip(result["ids"], result["metadatas"], result["documents"]))
        paired.sort(key=lambda x: x[1].get("timestamp", 0), reverse=True)

        episodes: list[Episode] = []
        for doc_id, metadata, document in paired[:k]:
            # Double-check intent filter for manual fallback
            if metadata.get("intent_type") != intent_type:
                continue
            ep = self._metadata_to_episode(doc_id, document, metadata)
            episodes.append(ep)
            if len(episodes) >= k:
                break

        # BF-984 (#1830): AD-607's recall verdict, after the exclusion; no anchor view (provenance only).
        return self._drop_security_anomalies(
            self._drop_self_contradicted(episodes, include_self_contradicted)  # AD-1293
        )

    async def recent(
        self, k: int = 10, *, include_self_contradicted: bool = False,
    ) -> list[Episode]:
        """Return the k most recent episodes."""
        if not self._collection:
            return []
        rows = await self._scan(_newest_rows, k, empty=[])

        return self._drop_security_anomalies(  # BF-984 (#1830): AD-607's recall verdict, after the exclusion
            self._drop_self_contradicted(  # AD-1293 (#1200)
                [
                    self._metadata_to_episode(doc_id, document, metadata)
                    for doc_id, metadata, document in rows
                ],
                include_self_contradicted,
            )
        )

    async def get_embeddings(self, episode_ids: list[str]) -> dict[str, list[float]]:
        """Retrieve stored embeddings for the given episode IDs.

        Returns a dict mapping episode_id -> embedding vector.
        Episodes without embeddings (or if ChromaDB is unavailable) are omitted.
        Used by AD-531 episode clustering during dream cycles.
        """
        if not self._collection or not episode_ids:
            return {}

        try:
            result = self._collection.get(
                ids=episode_ids,
                include=["embeddings"],
            )
            if not result or not result["ids"] or result["embeddings"] is None:
                return {}

            embeddings: dict[str, list[float]] = {}
            for i, doc_id in enumerate(result["ids"]):
                emb = result["embeddings"][i]
                if emb is not None and len(emb) > 0:
                    embeddings[doc_id] = list(emb)
            return embeddings

        except Exception:
            logger.debug("Failed to retrieve embeddings", exc_info=True)
            return {}

    async def count_for_agent(self, agent_id: str) -> int:
        """BF-033: Return the total episode count for a specific agent."""
        if not self._collection:
            return 0
        return await self._scan(_shard_size, agent_id, empty=0)

    async def get_stats(self) -> dict[str, Any]:
        """Total episodes, intent distribution, average success rate, most-used agents."""
        if not self._collection:
            return {"total": 0}
        return await self._scan(_store_stats, empty={"total": 0})

    # ---- helpers --------------------------------------------------

    @staticmethod
    def _episode_to_metadata(ep: Episode) -> dict:
        """Convert an Episode to a ChromaDB-compatible metadata dict.

        ChromaDB metadata values must be str, int, float, or bool.
        Complex types are serialized to JSON strings.
        """
        # Extract primary intent type from outcomes
        intent_type = ""
        outcomes = ep.outcomes or []
        if outcomes:
            intent_type = outcomes[0].get("intent", "") if isinstance(outcomes[0], dict) else ""

        # Normalize timestamp before hashing — use the same value in both
        # Round to 6 decimal places (microsecond precision) — IEEE 754
        # double has ~15-16 significant digits; 10-digit epoch + 7 decimals
        # = 17 digits, which exceeds reliable precision and causes ChromaDB
        # (SQLite) to truncate, breaking the content hash on recall.
        ts = round(float(ep.timestamp or time.time()), 6)
        dur = float(ep.duration_ms)
        # BF-1043 (#2072): a source that names nothing is stored as "unknown" (normalize_episode_source).
        source_label = normalize_episode_source(ep.source)
        # Build normalized Episode for hashing so hash matches stored values
        from dataclasses import replace
        normalized = replace(ep, timestamp=ts, duration_ms=dur, source=source_label, anchors=None)

        # AD-871: Resolve graded provenance (back-fill source_type from the
        # legacy source tag; derive confidence from source_type when graded).
        _source_type, _confidence = resolve_provenance(
            source_label, ep.source_type, ep.confidence
        )

        metadata = {
            "timestamp": ts,
            "intent_type": intent_type,
            "dag_summary_json": json.dumps(ep.dag_summary),
            "outcomes_json": json.dumps(ep.outcomes),
            "reflection": ep.reflection or "",
            "agent_ids_json": json.dumps(ep.agent_ids),
            "duration_ms": dur,
            "shapley_values_json": json.dumps(ep.shapley_values),
            "trust_deltas_json": json.dumps(ep.trust_deltas),
            "source": source_label,
            "anchors_json": json.dumps(dataclasses.asdict(ep.anchors)) if ep.anchors else "",
            "content_hash": compute_episode_hash(normalized),
            "user_input": ep.user_input or "",  # AD-605: preserve original for recall
            # BF-740: producers set this (turn_promotion pairs an outcome episode
            # to its acknowledgement by work item) and it was dropped here, so the
            # link AD-1166 documented never existed. Deliberately NOT in
            # compute_episode_hash: adding a field there would invalidate every
            # stored episode's hash and trigger a mass auto-heal for a pairing key.
            "correlation_id": ep.correlation_id or "",
            "_hash_v": 2,  # Hash normalization version (round(ts,6) + float coercion)
            "importance": int(ep.importance),  # AD-598: importance score (1-10)
            "valid_from": float(ep.valid_from),
            "valid_until": float(ep.valid_until),
            # AD-871: Provenance-aware memory envelope (graded belief)
            "source_type": _source_type,
            "confidence": float(_confidence),
            "verification_count": int(ep.verification_count),
            "contradicted_by_json": json.dumps(ep.contradicted_by or []),
            # AD-1293 (#1200): the turn's own act-record verdict, stamped at
            # encode time. Scalar-only metadata, so a JSON string matches the
            # contradicted_by_json convention directly above.
            "self_contradicted_json": json.dumps(ep.self_contradicted_channels or []),
            # BF-795 (#1259): AD-1248 disclosure facts, scalar metadata only.
            # The count is stored beside the names because it is not derivable
            # from them -- two failed calls to one tool are two failures and
            # one name.
            "failed_tool_names_json": json.dumps(ep.failed_tool_names or []),
            "failed_tool_call_count": int(ep.failed_tool_call_count),
            # AD-873: Ebbinghaus memory decay (strength derived from age+stability)
            "strength": float(ep.strength),
            "stability": float(ep.stability),
            # AD-979f: affective-salience retrieval slot (0.0 = neutral)
            "affect_salience": float(ep.affect_salience),
            # AD-1360 (#1828): the store-time record (store() writes it; seed() and _force_update keep what the
            # episode carries). Not in compute_episode_hash, so no stored hash changes.
            "stored_at": float(ep.stored_at),
            "correlation_verdict": ep.correlation_verdict or "",
        }
        # AD-570: Promote key anchor fields for ChromaDB where-clause filtering
        if ep.anchors:
            metadata["anchor_department"] = ep.anchors.department or ""
            metadata["anchor_channel"] = ep.anchors.channel or ""
            metadata["anchor_trigger_type"] = ep.anchors.trigger_type or ""
            metadata["anchor_trigger_agent"] = ep.anchors.trigger_agent or ""
            metadata["anchor_watch_section"] = ep.anchors.watch_section or ""
        else:
            metadata["anchor_department"] = ""
            metadata["anchor_channel"] = ""
            metadata["anchor_trigger_type"] = ""
            metadata["anchor_trigger_agent"] = ""
            metadata["anchor_watch_section"] = ""
        return metadata

    @staticmethod
    def _prepare_document(episode: "Episode") -> str:
        """AD-584d: Build enriched document text for ChromaDB embedding.

        Concatenates anchor metadata, user_input, reflection, and heuristic
        question seeds into the document text. This aligns the embedding with
        FTS5 (which already indexes user_input + reflection) and adds
        elaborative encoding via question seeding (Craik & Tulving 1975).

        The output is embedding-only — never displayed to users or
        reconstructed back to Episode. Content order (anchors → user_input →
        reflection → questions) ensures structural context survives if the
        embedding model truncates long documents.
        """
        parts: list[str] = []

        # Structural context (AD-605)
        if episode.anchors:
            if episode.anchors.department:
                parts.append(f"[{episode.anchors.department}]")
            if episode.anchors.channel:
                parts.append(f"[{episode.anchors.channel}]")
            if episode.anchors.watch_section:
                parts.append(f"[{episode.anchors.watch_section}]")
            if episode.anchors.trigger_type:
                parts.append(f"[{episode.anchors.trigger_type}]")

        # Core content — user_input + reflection (AD-584d)
        if episode.user_input:
            parts.append(episode.user_input)
        if episode.reflection:
            parts.append(episode.reflection)

        # AD-987: integrated recall — index the bound visual co-occurrence so
        # "what was I seeing when X happened" is recall-searchable, tying the
        # conversational and visual streams at the embedding level. Only present
        # when episode_visual_binding_enabled bound a frame at capture (else "").
        if episode.anchors and getattr(episode.anchors, "visual_description", ""):
            parts.append(f"[saw: {episode.anchors.visual_description}]")

        # Question seeds — heuristic elaborative encoding (AD-584d)
        questions = EpisodicMemory._generate_question_seeds(episode)
        if questions:
            parts.append("[Questions: " + " | ".join(questions) + "]")

        return " ".join(parts)

    @staticmethod
    def _generate_question_seeds(episode: "Episode") -> list[str]:
        """AD-584d: Generate heuristic questions this episode could answer.

        Elaborative encoding — deeper processing at write time improves
        retrieval at recall time. Questions bridge the Q→A gap so that
        query-like recall prompts have direct semantic overlap with the
        stored document.

        Returns 0-3 questions based on available metadata. No LLM call.

        Note: Reflection content is NOT templated into questions — it's
        already in the embedding via Section 1, and templating it produces
        grammatically broken questions that hurt embedding quality.
        """
        questions: list[str] = []

        # Intent-based question
        intent_type = ""
        if episode.dag_summary:
            intent_type = episode.dag_summary.get("intent", "") or episode.dag_summary.get("intent_type", "")
        if intent_type:
            questions.append(f"What happened when {intent_type} was executed?")

        # Outcome-based question (references specific result, not intent)
        if episode.outcomes:
            first_result = episode.outcomes[0].get("result", "")
            if first_result:
                questions.append(f"What was the outcome of {first_result}?")

        # Department-based question (if no intent question generated)
        if not intent_type and episode.anchors and episode.anchors.department:
            questions.append(f"What did {episode.anchors.department} observe?")

        return questions[:3]  # Cap at 3

    @staticmethod
    def _metadata_to_episode(
        doc_id: str, document: str, metadata: dict
    ) -> Episode:
        """Convert ChromaDB result back to an Episode."""
        anchors_raw = metadata.get("anchors_json", "")
        anchors = AnchorFrame(**json.loads(anchors_raw)) if anchors_raw else None
        # AD-871: Decode provenance envelope with honest-degrade fallbacks.
        # Pre-AD-871 episodes lack these keys → safe defaults (empty
        # source_type, confidence 1.0, 0 verifications, no contradictions).
        source_type = metadata.get("source_type", "") or ""
        try:
            confidence = float(metadata.get("confidence", 1.0))
        except (TypeError, ValueError):
            confidence = 1.0
        try:
            verification_count = int(metadata.get("verification_count", 0))
        except (TypeError, ValueError):
            verification_count = 0
        contradicted_raw = metadata.get("contradicted_by_json", "")
        try:
            contradicted_by = json.loads(contradicted_raw) if contradicted_raw else []
            if not isinstance(contradicted_by, list):
                contradicted_by = []
        except (json.JSONDecodeError, TypeError):
            contradicted_by = []
        # AD-1293 (#1200): pre-AD-1293 episodes lack the key -> [] (never marked).
        self_contradicted_raw = metadata.get("self_contradicted_json", "")
        try:
            self_contradicted = (
                json.loads(self_contradicted_raw) if self_contradicted_raw else []
            )
            if not isinstance(self_contradicted, list):
                self_contradicted = []
        except (json.JSONDecodeError, TypeError):
            self_contradicted = []
        # BF-795 (#1259): pre-BF-795 episodes lack both keys -> [] / 0, which
        # reads as "this turn disclosed no tool failure" and is what the reply
        # said too.
        failed_tool_raw = metadata.get("failed_tool_names_json", "")
        try:
            failed_tool_names = json.loads(failed_tool_raw) if failed_tool_raw else []
            if not isinstance(failed_tool_names, list):
                failed_tool_names = []
        except (json.JSONDecodeError, TypeError):
            failed_tool_names = []
        try:
            failed_tool_call_count = int(metadata.get("failed_tool_call_count", 0))
        except (TypeError, ValueError):
            failed_tool_call_count = 0
        # AD-873: Ebbinghaus decay fields (pre-AD-873 episodes default cleanly).
        try:
            strength = float(metadata.get("strength", 1.0))
        except (TypeError, ValueError):
            strength = 1.0
        try:
            stability = float(metadata.get("stability", EBBINGHAUS_DEFAULT_STABILITY_SECONDS))
        except (TypeError, ValueError):
            stability = EBBINGHAUS_DEFAULT_STABILITY_SECONDS
        # AD-979f: affective-salience slot (pre-979f episodes lack the key -> 0.0).
        try:
            affect_salience = float(metadata.get("affect_salience", 0.0))
        except (TypeError, ValueError):
            affect_salience = 0.0
        # AD-1360 (#1828): the store-time record. A row stored before AD-1360 lacks both keys and reads (0.0, ""),
        # which AD-607b never judges.
        try:
            stored_at = float(metadata.get("stored_at", 0.0) or 0.0)
        except (TypeError, ValueError):
            stored_at = 0.0
        correlation_verdict = metadata.get("correlation_verdict", "")
        if not isinstance(correlation_verdict, str):
            correlation_verdict = ""
        return Episode(
            id=doc_id,
            timestamp=round(float(metadata.get("timestamp", 0.0)), 6),
            user_input=metadata.get("user_input", document),  # AD-605: prefer stored original
            dag_summary=json.loads(metadata.get("dag_summary_json", "{}")),
            outcomes=json.loads(metadata.get("outcomes_json", "[]")),
            reflection=metadata.get("reflection", None) or None,
            agent_ids=json.loads(metadata.get("agent_ids_json", "[]")),
            duration_ms=float(metadata.get("duration_ms", 0.0)),
            embedding=[],  # ChromaDB manages embeddings internally
            shapley_values=json.loads(metadata.get("shapley_values_json", "{}")),
            trust_deltas=json.loads(metadata.get("trust_deltas_json", "[]")),
            # BF-1043 (#2072): a row with no source, or a stored value that names none, reads as "unknown"; any
            # other stored label reads as stored. source_type and confidence are read above, as before.
            source=normalize_episode_source(metadata.get("source")),
            anchors=anchors,
            correlation_id=metadata.get("correlation_id", "") or "",  # BF-740
            importance=int(metadata.get("importance", 5)),
            valid_from=float(metadata.get("valid_from", 0.0)),
            valid_until=float(metadata.get("valid_until", 0.0)),
            # AD-871: Provenance-aware memory envelope
            source_type=source_type,
            confidence=confidence,
            verification_count=verification_count,
            contradicted_by=contradicted_by,
            self_contradicted_channels=self_contradicted,  # AD-1293 (#1200)
            failed_tool_names=failed_tool_names,  # BF-795 (#1259)
            failed_tool_call_count=failed_tool_call_count,  # BF-795 (#1259)
            # AD-873: Ebbinghaus memory decay
            strength=strength,
            stability=stability,
            # AD-979f: affective-salience retrieval slot
            affect_salience=affect_salience,
            stored_at=stored_at,  # AD-1360 (#1828)
            correlation_verdict=correlation_verdict,  # AD-1360 (#1828)
        )

    # ---- AD-567b: Salience-weighted recall pipeline --------------------

    async def keyword_search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        """FTS5 keyword search. Returns [(episode_id, rank_score), ...].

        AD-567b: Secondary retrieval channel alongside ChromaDB vector search.

        BF-630: the natural-language ``query`` is OR-expanded into an FTS5
        MATCH expression via :func:`fts_or_query` before the MATCH runs.
        Passing a raw conversational string straight to FTS5 (the pre-BF-630
        behaviour) made it a *phrase* query -- or a hard ``fts5: syntax error``
        on punctuation such as ``?`` -- so the keyword axis silently returned
        nothing for real user questions like "What do you know about my dogs?".
        OR-of-keywords matching is a strict superset of the old phrase/AND
        behaviour, so every episode the raw query would have found is still
        found. Centralising the translation here fixes every caller
        (``recall_weighted``, the AD-603 anchor merge, and the hybrid fusers)
        at once instead of each call site having to remember to pre-expand.
        """
        if self._fts_db is None or not query.strip():
            return []
        match_query = fts_or_query(query)
        if not match_query:
            return []
        try:
            cursor = await self._fts_db.execute(
                "SELECT episode_id, rank FROM episode_fts WHERE episode_fts MATCH ? ORDER BY rank LIMIT ?",
                (match_query, k),
            )
            rows = await cursor.fetchall()
            return [(row[0], float(row[1])) for row in rows]
        except Exception:
            logger.debug("AD-567b: FTS5 keyword search failed", exc_info=True)
            return []

    async def recall_for_agent_scored(
        self, agent_id: str, query: str, k: int = 5,
        *, include_self_contradicted: bool = False,
    ) -> list[tuple[Episode, float]]:
        """Like recall_for_agent but returns (episode, similarity) tuples.

        AD-567b: Exposes cosine similarity scores for composite re-ranking.
        AD-584: Embeds query variants (original + reformulated) and takes
        the best (lowest distance) per episode for Q->A bridging.
        """
        if not self._collection:
            return []
        count = self._collection.count()
        if count == 0:
            return []

        # AD-584: Query reformulation — embed original + declarative template
        from probos.knowledge.embeddings import reformulate_query
        query_variants = reformulate_query(query) if self._query_reformulation_enabled else [query]

        n_results = min(k * 5, count)
        result = self._collection.query(
            query_texts=query_variants,
            n_results=n_results,
            include=["metadatas", "documents", "distances"],
        )
        if not result or not result["ids"]:
            return []

        # AD-584: Merge results across query variants — keep best (lowest) distance per episode
        best_distance: dict[str, float] = {}
        best_meta: dict[str, dict] = {}
        best_doc: dict[str, str] = {}
        for q_idx in range(len(result["ids"])):
            if not result["ids"][q_idx]:
                continue
            for i, doc_id in enumerate(result["ids"][q_idx]):
                distance = result["distances"][q_idx][i] if result["distances"] else 0.0
                if doc_id not in best_distance or distance < best_distance[doc_id]:
                    best_distance[doc_id] = distance
                    best_meta[doc_id] = result["metadatas"][q_idx][i] if result["metadatas"] else {}
                    best_doc[doc_id] = result["documents"][q_idx][i] if result["documents"] else ""

        scored: list[tuple[Episode, float]] = []
        agent_recall_threshold = min(self.relevance_threshold, self._agent_recall_threshold)

        # Sort by distance ascending (best matches first)
        for doc_id, distance in sorted(best_distance.items(), key=lambda x: x[1]):
            similarity = 1.0 - distance
            if similarity < agent_recall_threshold:
                continue
            metadata = best_meta[doc_id]
            agent_ids_json = metadata.get("agent_ids_json", "[]")
            try:
                agent_ids = json.loads(agent_ids_json)
            except (json.JSONDecodeError, TypeError):
                agent_ids = []
            if agent_id not in agent_ids:
                continue
            document = best_doc[doc_id]
            ep = self._metadata_to_episode(doc_id, document, metadata)
            if self._verify_on_recall:
                stored_hash = metadata.get("content_hash", "")
                _verify_episode_hash(ep, stored_hash, metadata, self._collection)
            scored.append((ep, similarity))
            if len(scored) >= k:
                break

        # AD-567d: Record deliberate recall access for activation tracking
        if scored and self._activation_tracker:
            try:
                await self._activation_tracker.record_batch_access(
                    [ep.id for ep, _ in scored], access_type="recall"
                )
            except Exception:
                logger.debug("AD-567d: Activation tracking failed", exc_info=True)

        # AD-1293 (#1200): same predicate, applied to the tuple surface. Kept
        # here rather than in ``recall_weighted`` alone because that caller
        # merges a SECOND, keyword-only channel that this filter cannot see.
        if not include_self_contradicted and getattr(
            self, "_self_contradiction_recall_enabled", True
        ):
            scored = [
                (ep, sim) for ep, sim in scored
                if not episode_is_self_contradicted(ep)
            ]

        return scored

    @staticmethod
    def score_recall(
        episode: Episode,
        semantic_similarity: float,
        keyword_hits: int = 0,
        trust_weight: float = 0.5,
        hebbian_weight: float = 0.5,
        recency_weight: float = 0.0,
        weights: dict[str, float] | None = None,
        convergence_bonus: float = 0.10,
        temporal_match: bool = False,          # BF-147: query temporal cue matches episode anchor
        temporal_match_weight: float = 0.10,   # BF-147: bonus when temporal cue matches
        temporal_mismatch_penalty: float = 0.15,  # BF-155: penalty when query watch differs from episode watch
        query_has_temporal_intent: bool = False,   # BF-155: True when query_watch_section is non-empty
        importance: int = 5,               # AD-598: episode importance (1-10)
        importance_weight: float = 0.0,    # AD-598: weight in composite (0.0 = disabled)
        tcm_similarity: float = 0.0,       # AD-601: TCM temporal context similarity (0.0–1.0)
        tcm_weight: float = 0.0,           # AD-601: weight in composite (0.0 = disabled)
        tcm_fallback_watch_weight: float = 0.05,  # AD-601: residual watch_section weight when TCM active
    ) -> RecallScore:
        """Compute composite salience score for a recalled episode (AD-567b/c, AD-584c).

        Weights default to the AD-584c rebalanced formula:
          0.35*semantic + 0.20*keyword + 0.10*trust + 0.05*hebbian + 0.15*recency + 0.15*anchor
        AD-567c: anchor_confidence uses Johnson-weighted dimension scoring.
        AD-584c: convergence bonus (+0.10 default) for episodes found by both
        semantic AND keyword channels (spreading activation).
        """
        from probos.cognitive.anchor_quality import compute_anchor_confidence

        w = weights or {
            "semantic": 0.35, "keyword": 0.20, "trust": 0.10,
            "hebbian": 0.05, "recency": 0.15, "anchor": 0.15,
        }

        # AD-567c: Johnson-weighted anchor confidence (replaces simple field count)
        anchor_confidence = compute_anchor_confidence(episode.anchors)

        keyword_norm = min(keyword_hits / 3.0, 1.0) if keyword_hits > 0 else 0.0

        composite = (
            w.get("semantic", 0.35) * semantic_similarity
            + w.get("keyword", 0.20) * keyword_norm
            + w.get("trust", 0.10) * trust_weight
            + w.get("hebbian", 0.05) * hebbian_weight
            + w.get("recency", 0.15) * recency_weight
            + w.get("anchor", 0.15) * anchor_confidence
        )

        # AD-598: Importance contribution — normalized 1-10 to 0.0-1.0
        if importance_weight > 0:
            importance_norm = (max(1, min(10, importance)) - 1) / 9.0
            composite += importance_weight * importance_norm

        # AD-584c: Convergence bonus — multi-pathway evidence accumulation.
        # Episodes found by BOTH semantic AND keyword channels get a bonus.
        if semantic_similarity > 0.0 and keyword_hits > 0:
            composite += max(0.0, convergence_bonus)

        # AD-601: TCM temporal context gradient (replaces binary watch_section matching)
        if tcm_weight > 0.0 and tcm_similarity > 0.0:
            # TCM provides smooth temporal proximity — primary temporal signal
            composite += tcm_weight * tcm_similarity
            # Residual watch_section match — small discrete bonus on top of TCM
            if temporal_match:
                composite += max(0.0, tcm_fallback_watch_weight)
        else:
            # Fallback: no TCM vector available (legacy episodes) — use original BF-147/BF-155 logic
            if temporal_match:
                composite += max(0.0, temporal_match_weight)
            elif query_has_temporal_intent and not temporal_match:
                _ep_watch = (
                    getattr(episode, "anchors", None)
                    and getattr(episode.anchors, "watch_section", "")
                )
                if _ep_watch:
                    composite -= min(temporal_mismatch_penalty, composite)

        return RecallScore(
            episode=episode,
            semantic_similarity=semantic_similarity,
            keyword_hits=keyword_hits,
            trust_weight=trust_weight,
            hebbian_weight=hebbian_weight,
            recency_weight=recency_weight,
            anchor_confidence=anchor_confidence,
            tcm_similarity=tcm_similarity,
            composite_score=composite,
        )

    async def recall_weighted(
        self,
        agent_id: str,
        query: str,
        *,
        trust_network: Any = None,
        hebbian_router: Any = None,
        intent_type: str = "",
        k: int = 5,
        context_budget: int = 4000,
        weights: dict[str, float] | None = None,
        anchor_confidence_gate: float = 0.0,
        composite_score_floor: float = 0.0,
        max_recall_episodes: int = 0,
        recall_quality_floor: float = 0.0,
        convergence_bonus: float = 0.10,
        query_watch_section: str = "",           # BF-147: temporal cue from query
        temporal_match_weight: float = 0.10,     # BF-147: bonus when temporal cue matches
        temporal_mismatch_penalty: float = 0.15,  # BF-155: penalty for temporal contradiction
        valid_at: float = 0.0,  # AD-579b: when non-zero, exclude expired episodes
        include_self_contradicted: bool = False,  # AD-1293 (#1200)
    ) -> list[RecallScore]:
        """Salience-weighted recall combining semantic + keyword + trust + Hebbian + recency + anchor (AD-567b/c).

        Over-fetches from ChromaDB, merges FTS5 keyword hits, scores each
        candidate with ``score_recall()``, and enforces context budget.
        AD-567c: applies RPMS confidence gating — episodes below anchor_confidence_gate
        are filtered from results (still accessible via recall_for_agent).
        AD-590: applies composite score floor — episodes below composite_score_floor
        are filtered from results after scoring, reducing noise from marginal candidates.
        AD-591: quality-aware budget enforcement — stops adding episodes when the
        next one would drop mean composite below recall_quality_floor, and enforces
        max_recall_episodes hard cap. 0 = disabled (backward compatible).
        """
        # 1. Semantic retrieval — over-fetch for re-ranking headroom
        scored_eps = await self.recall_for_agent_scored(
            agent_id, query, k=k * 3,
            include_self_contradicted=include_self_contradicted,
        )
        ep_map: dict[str, tuple[Episode, float]] = {
            ep.id: (ep, sim) for ep, sim in scored_eps
        }
        # AD-601: Batch-fetch metadata for TCM vector access (single ChromaDB round-trip).
        # Avoids N+1 queries inside the scoring loop.
        _meta_by_id: dict[str, dict] = {}
        if getattr(self, '_tcm', None) is not None:
            try:
                _all_ids = list(ep_map.keys())
                _bulk = self._collection.get(ids=_all_ids, include=["metadatas"])
                if _bulk and _bulk["ids"] and _bulk["metadatas"]:
                    _meta_by_id = {
                        _bulk["ids"][i]: _bulk["metadatas"][i] or {}
                        for i in range(len(_bulk["ids"]))
                    }
            except Exception:
                logger.debug("AD-601: Batch metadata fetch failed", exc_info=True)

        # 2. Keyword retrieval — merge any new episodes
        keyword_map: dict[str, int] = {}
        kw_results = await self.keyword_search(query, k=k * 3)
        for ep_id, _rank in kw_results:
            # Count keyword hits per episode
            keyword_map[ep_id] = keyword_map.get(ep_id, 0) + 1
            if ep_id not in ep_map:
                # Fetch this episode from ChromaDB
                try:
                    result = self._collection.get(ids=[ep_id], include=["metadatas", "documents"])
                    if result and result["ids"]:
                        metadata = result["metadatas"][0] if result["metadatas"] else {}
                        # Sovereign shard filter
                        agent_ids_json = metadata.get("agent_ids_json", "[]")
                        try:
                            agent_ids = json.loads(agent_ids_json)
                        except (json.JSONDecodeError, TypeError):
                            agent_ids = []
                        if agent_id in agent_ids:
                            document = result["documents"][0] if result["documents"] else ""
                            ep = self._metadata_to_episode(ep_id, document, metadata)
                            ep_map[ep_id] = (ep, self._fts_keyword_floor)  # BF-134: keyword presence implies baseline relevance
                except Exception:
                    pass

        # AD-1293 (#1200): the keyword merge above hydrates episodes the
        # semantic filter never saw, so the exclusion is re-applied over the
        # MERGED pool. Filtering only the delegate at step 1 would let a
        # keyword-only hit through -- the fusion-reinstatement failure of
        # a16c6c53, in a second shape.
        if not include_self_contradicted and getattr(
            self, "_self_contradiction_recall_enabled", True
        ):
            ep_map = {
                ep_id: pair for ep_id, pair in ep_map.items()
                if not episode_is_self_contradicted(pair[0])
            }

        # 3. Score each candidate
        now = time.time()
        results: list[RecallScore] = []
        for ep_id, (ep, sim) in ep_map.items():
            # Trust weight
            tw = 0.5
            if trust_network is not None:
                try:
                    tw = trust_network.get_score(agent_id)
                except Exception:
                    tw = 0.5

            # Hebbian weight
            hw = 0.5
            if hebbian_router is not None and intent_type:
                try:
                    hw = hebbian_router.get_weight(intent_type, agent_id, rel_type="intent")
                except Exception:
                    hw = 0.5

            # Recency weight: exp(-age_hours / 168); AD-1375: the age is vessel-active time
            age_hours = (
                active_age(self._vessel_clock, ep.timestamp, now) / 3600.0 if ep.timestamp > 0 else 168.0 * 4
            )
            rw = math.exp(-age_hours / 168.0)

            kw_hits = keyword_map.get(ep_id, 0)

            # BF-147: check temporal match between query and episode anchor
            _temporal_match = bool(
                query_watch_section
                and getattr(ep, "anchors", None)
                and getattr(ep.anchors, "watch_section", "") == query_watch_section
            )

            # AD-601: TCM temporal context similarity
            _tcm_sim = 0.0
            _tcm_wt = 0.0
            _tcm_fallback_watch_wt = 0.05
            if getattr(self, '_tcm', None) is not None:
                _tcm_wt = getattr(self, '_tcm_weight', 0.0)
                _tcm_fallback_watch_wt = getattr(self, '_tcm_fallback_watch_weight', 0.05)
                # Get stored TCM vector from pre-fetched metadata
                _ep_meta = _meta_by_id.get(ep_id, {})
                _tcm_raw = _ep_meta.get("tcm_vector_json", "")
                if _tcm_raw:
                    _stored_vec = deserialize_tcm_vector(_tcm_raw)
                    if _stored_vec:
                        _tcm_sim = self._tcm.compute_similarity(_stored_vec)

            rs = self.score_recall(
                episode=ep,
                semantic_similarity=sim,
                keyword_hits=kw_hits,
                trust_weight=tw,
                hebbian_weight=hw,
                recency_weight=rw,
                weights=weights,
                convergence_bonus=convergence_bonus,
                temporal_match=_temporal_match,
                temporal_match_weight=temporal_match_weight,
                temporal_mismatch_penalty=temporal_mismatch_penalty,      # BF-155
                query_has_temporal_intent=bool(query_watch_section),       # BF-155
                importance=ep.importance,       # AD-598
                importance_weight=0.05,         # AD-598: modest tiebreaker
                tcm_similarity=_tcm_sim,
                tcm_weight=_tcm_wt,
                tcm_fallback_watch_weight=_tcm_fallback_watch_wt,
            )
            results.append(rs)

        # AD-579b: Temporal validity filtering
        if valid_at > 0:
            results = [
                rs for rs in results
                if _episode_validity_check(rs.episode, valid_at)
            ]

        # 3b. AD-567c: RPMS confidence gating — filter low-confidence episodes
        if anchor_confidence_gate > 0.0:
            results = [rs for rs in results if rs.anchor_confidence >= anchor_confidence_gate]

        # 3c. AD-590: Composite score floor — filter marginal episodes
        if composite_score_floor > 0.0:
            results = [rs for rs in results if rs.composite_score >= composite_score_floor]

        # 4. Sort by composite score descending
        results.sort(key=lambda r: r.composite_score, reverse=True)

        # 5. Budget enforcement — quality-aware (AD-591)
        # Three stop conditions: (a) character budget, (b) max episodes, (c) quality degradation
        _effective_max = max_recall_episodes if max_recall_episodes > 0 else k * 2
        budgeted: list[RecallScore] = []
        total_chars = 0
        _running_score_sum = 0.0
        for rs in results:
            char_len = len(rs.episode.user_input) if rs.episode.user_input else 0

            # (a) Character budget
            if total_chars + char_len > context_budget and budgeted:
                break

            # (b) AD-591: Max episodes cap
            if len(budgeted) >= _effective_max:
                break

            # (c) AD-591: Quality degradation stop
            if recall_quality_floor > 0.0 and budgeted:
                _new_mean = (_running_score_sum + rs.composite_score) / (len(budgeted) + 1)
                if _new_mean < recall_quality_floor:
                    break

            budgeted.append(rs)
            total_chars += char_len
            _running_score_sum += rs.composite_score

        # AD-567d: Record deliberate recall access for activation tracking
        if budgeted and self._activation_tracker:
            try:
                await self._activation_tracker.record_batch_access(
                    [rs.episode.id for rs in budgeted], access_type="recall"
                )
            except Exception:
                logger.debug("AD-567d: Activation tracking failed", exc_info=True)

        # AD-607a/c: anchor-aware recall anomaly gate over scored results
        if getattr(self, "_security_config", None) is not None and budgeted:
            # BF-938 (#1680): the view is built from this method's own cues; it named recall_by_anchor's parameters,
            # so any bound config raised NameError here. ``agent_id`` is the recalling agent's sovereign id, not who
            # drove an episode (an episode's trigger_agent is a callsign, "captain" or an author id): never compared.
            _aq = _AnchorQueryView(watch_section=query_watch_section, trigger_type=intent_type)
            filtered_rs: list[RecallScore] = []
            for rs in budgeted:
                if self._security_anomaly_drop(
                    rs.episode, query=query, anchor_query=_aq,
                ):
                    continue
                filtered_rs.append(rs)
            budgeted = filtered_rs

        return budgeted

    async def recall_valid_at(
        self,
        timestamp: float,
        agent_id: str,
        query: str,
        **kwargs: Any,
    ) -> list[RecallScore]:
        """AD-579b: Recall weighted memories valid at a specific timestamp."""
        return await self.recall_weighted(
            agent_id,
            query,
            valid_at=timestamp,
            **kwargs,
        )

    # ---- AD-570: Anchor-indexed recall ------------------------------------

    async def recall_by_anchor(
        self,
        *,
        department: str = "",
        channel: str = "",
        trigger_type: str = "",
        trigger_agent: str = "",
        watch_section: str = "",
        agent_id: str = "",
        participants: list[str] | None = None,
        time_range: tuple[float, float] | None = None,
        semantic_query: str = "",
        limit: int = 50,
        include_self_contradicted: bool = False,  # AD-1293 (#1200)
    ) -> list[Episode]:
        """AD-570: Structured anchor-field recall with optional semantic re-ranking.

        Two retrieval modes:
        1. **Enumeration** (no semantic_query): Uses ChromaDB .get() with where
           filters. Returns ALL matching episodes up to limit. No embedding needed.
        2. **Top-k with re-ranking** (semantic_query provided): Uses ChromaDB
           .query() with where filters + semantic similarity. Returns top-k
           matches that satisfy BOTH structural constraints and semantic relevance.

        Args:
            department: Filter by anchor_department (exact match).
            channel: Filter by anchor_channel (exact match).
            trigger_type: Filter by anchor_trigger_type (exact match).
            trigger_agent: Filter by anchor_trigger_agent (exact match).
            agent_id: Filter by agent_ids_json (post-retrieval Python filter).
            participants: AD-570b: Filter by episode participants (callsigns).
                If provided and participant_index is available, pre-filters
                episode IDs via the sidecar index.
            time_range: Filter by timestamp range (start, end) inclusive.
            semantic_query: If provided, uses .query() for semantic re-ranking.
                If empty, uses .get() for pure structured enumeration.
            limit: Max results to return.

        Returns:
            List of Episode objects matching the filters, sorted by:
            - Semantic similarity (descending) if semantic_query provided
            - Timestamp (descending) if enumeration mode
        """
        if not self._collection:
            return []

        # AD-570b: Pre-filter by participant using sidecar index
        candidate_ids: list[str] | None = None
        if participants and self._participant_index:
            try:
                candidate_ids = await self._participant_index.get_episode_ids_for_participants(
                    participants, require_all=True,
                )
                if not candidate_ids:
                    return []  # No episodes match the participant filter
            except Exception:
                logger.debug("AD-570b: Participant index query failed, falling back", exc_info=True)
                candidate_ids = None

        # Build ChromaDB where filter from non-empty params
        conditions: list[dict] = []
        if department:
            conditions.append({"anchor_department": department})
        if channel:
            conditions.append({"anchor_channel": channel})
        if trigger_type:
            conditions.append({"anchor_trigger_type": trigger_type})
        if trigger_agent:
            conditions.append({"anchor_trigger_agent": trigger_agent})
        if watch_section:
            conditions.append({"anchor_watch_section": watch_section})
        if time_range:
            conditions.append({"timestamp": {"$gte": time_range[0]}})
            conditions.append({"timestamp": {"$lte": time_range[1]}})

        where: dict | None = None
        if len(conditions) == 1:
            where = conditions[0]
        elif len(conditions) > 1:
            where = {"$and": conditions}

        # No filters + no query + no participant pre-filter = refuse to dump entire collection
        if not where and not semantic_query and candidate_ids is None:
            return []

        episodes: list[Episode] = []

        if not semantic_query:
            # Mode 1: Enumeration — use .get() with where filters
            try:
                get_kwargs: dict[str, Any] = {"include": ["metadatas", "documents"]}
                if candidate_ids is not None:
                    get_kwargs["ids"] = candidate_ids
                if where:
                    get_kwargs["where"] = where
                result = self._collection.get(**get_kwargs)
            except Exception:
                logger.debug("AD-570: recall_by_anchor enumeration failed", exc_info=True)
                return []

            if not result or not result.get("ids"):
                return []

            for i, doc_id in enumerate(result["ids"]):
                metadata = result["metadatas"][i] if result.get("metadatas") and i < len(result["metadatas"]) else {}
                document = result["documents"][i] if result.get("documents") and i < len(result["documents"]) else ""
                # Post-retrieval agent_id filter
                if agent_id:
                    agent_ids_json = metadata.get("agent_ids_json", "[]")
                    try:
                        agent_ids = json.loads(agent_ids_json)
                    except (json.JSONDecodeError, TypeError):
                        agent_ids = []
                    if agent_id not in agent_ids:
                        continue
                ep = self._metadata_to_episode(doc_id, document, metadata)
                if self._verify_on_recall:
                    stored_hash = metadata.get("content_hash", "")
                    _verify_episode_hash(ep, stored_hash, metadata, self._collection)
                episodes.append(ep)

            # Sort by timestamp descending
            episodes.sort(key=lambda e: e.timestamp, reverse=True)
            episodes = episodes[:limit]
        else:
            # Mode 2: Top-k with semantic re-ranking
            count = self._collection.count()
            if count == 0:
                return []

            n_results = min(limit * 3, count)
            kwargs: dict[str, Any] = {
                "query_texts": [semantic_query],
                "n_results": n_results,
                "include": ["metadatas", "documents", "distances"],
            }
            if where:
                kwargs["where"] = where

            try:
                result = self._collection.query(**kwargs)
            except Exception:
                logger.debug("AD-570: recall_by_anchor semantic query failed", exc_info=True)
                return []

            if not result or not result.get("ids") or not result["ids"][0]:
                return []

            candidate_set = set(candidate_ids) if candidate_ids is not None else None
            for i, doc_id in enumerate(result["ids"][0]):
                # AD-570b: Post-filter by participant index candidate_ids
                if candidate_set is not None and doc_id not in candidate_set:
                    continue
                metadata = result["metadatas"][0][i] if result.get("metadatas") and result["metadatas"] else {}
                document = result["documents"][0][i] if result.get("documents") and result["documents"] else ""
                # Post-retrieval agent_id filter
                if agent_id:
                    agent_ids_json = metadata.get("agent_ids_json", "[]")
                    try:
                        agent_ids = json.loads(agent_ids_json)
                    except (json.JSONDecodeError, TypeError):
                        agent_ids = []
                    if agent_id not in agent_ids:
                        continue
                ep = self._metadata_to_episode(doc_id, document, metadata)
                if self._verify_on_recall:
                    stored_hash = metadata.get("content_hash", "")
                    _verify_episode_hash(ep, stored_hash, metadata, self._collection)
                episodes.append(ep)
                if len(episodes) >= limit:
                    break

        # AD-1293 (#1200): one filter for BOTH branches above (enumeration
        # mode and semantic-rerank mode) -- they converge on this list, so a
        # per-branch filter would be two places to drift.
        episodes = self._drop_self_contradicted(episodes, include_self_contradicted)

        # AD-567d: Record deliberate recall access for activation tracking
        if episodes and self._activation_tracker:
            try:
                await self._activation_tracker.record_batch_access(
                    [ep.id for ep in episodes], access_type="recall"
                )
            except Exception:
                logger.debug("AD-567d: Activation tracking failed", exc_info=True)

        # AD-607a/c: anchor-aware recall anomaly gate
        if getattr(self, "_security_config", None) is not None and episodes:
            _aq = _AnchorQueryView(
                watch_section=watch_section,
                channel=channel,
                department=department,
                trigger_agent=trigger_agent,  # BF-938: never the recalling agent's sovereign id (see recall_weighted)
                trigger_type=trigger_type,
            )
            filtered: list[Episode] = []
            for ep in episodes:
                if self._security_anomaly_drop(
                    ep, query=semantic_query, anchor_query=_aq,
                ):
                    continue
                filtered.append(ep)
            episodes = filtered

        return episodes
