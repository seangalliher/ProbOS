"""Oracle Service -- Cross-Tier Unified Memory Query (AD-462e).

Searches across all three knowledge tiers:
  - Tier 1 (Episodic): ChromaDB vector + salience-weighted recall
  - Tier 2 (Records): Ship's Records keyword search
  - Tier 3 (Operational): KnowledgeStore file-based lookup

Results are merged, scored, and provenance-tagged so the consumer
knows which knowledge tier each result came from.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, Callable

from probos.cognitive.episodic import reciprocal_rank_fusion  # AD-979c / BF-684
from probos.knowledge import claim_currency  # AD-1302 S1
from probos.knowledge.archive_store import LABEL_THIS_CREW, inheritance_label  # AD-1341 S2
from probos.knowledge.records_store import (  # BF-1015 S2 (#1904)
    CONTENT_CHARS_KEY,
    SEARCH_SNIPPET_CHARS,  # BF-1175 (#2313)
    record_is_readable,  # round 2: the keyword search's admission rule, applied to each semantic hit's read
    snippet_cut_text,
)
from probos.security.secret_masking import MASKING_FAILED_TEXT, SecretMasker  # BF-1175 (#2313)
from probos.tools.event_log_access import EventLogCaller, EventLogRead, EventLogReadResult  # AD-1400 slice A
from probos.tools.protocol import ToolResult  # BF-1175: what the masker walks
from probos.types import (  # AD-462f (types.py has no reverse dep on oracle_service)
    MemoryRef,
    dominant_match_reason,  # AD-988
)
from probos.utils.step_timing import mark_stage  # AD-1390 (#1966): log-only, counted during a Captain DM's recall

logger = logging.getLogger(__name__)

# BF-265: Oracle is a privileged system service with full graph access.
# Used as requester_agent_id so the classification gate grants ORACLE tier
# instead of relying on an empty-string bypass.
ORACLE_SYSTEM_AGENT_ID = "__oracle_service__"


@dataclass(frozen=True)
class OracleResult:
    """A single result from the Oracle Service."""

    source_tier: str  # "episodic" | "records" | "operational"
    content: str  # The text content
    score: float  # Normalized relevance score (0.0-1.0)
    metadata: dict[str, Any]  # Tier-specific metadata
    provenance: str  # Human-readable provenance tag
    # AD-988: per-fragment retrieval-reason (the dominant recall signal).
    # Default-OFF: only populated for the episodic tier when the Oracle's
    # match_reason gate is enabled; "" everywhere else (byte-identical).
    match_reason: str = ""
    # AD-1302 S1: the (reader_id, reader_department) a records result was retrieved for, while a claim ledger is held.
    records_reader: tuple[str, str] | None = field(default=None, repr=False, compare=False)
    # BF-1175 (#2313): the labels of the values masked in this result, and whether its text was withheld instead. Never
    # printed: the direct-message lookup shows a result by its repr().
    masked_names: frozenset[str] = field(default=frozenset(), repr=False, compare=False)
    masking_failed: bool = field(default=False, repr=False, compare=False)


#: BF-1175: ``SemanticKnowledgeLayer.index_agent`` ends a row with a line break and at most this much of the source.
_AGENT_SAMPLE_CHARS = 200

#: BF-1175: stands between texts that are read as one. Half a surrogate pair has no UTF-8 form, and the masker encodes
#: every value it holds, so no held value can contain it and none is found across two texts. NUL could be in a value.
_BETWEEN_TEXTS = "\ud800"


def _content_is_cut(result: OracleResult) -> bool:
    """BF-1175: whether this content has the width that a store's cut leaves, so that its end may be half a value: a
    record's snippet, or the sample of its source that ends a designed agent's index row.

    A complete text of that width counts too, because nothing here tells the two apart: ``content_chars`` is the
    record's length now, and an index row can be older than its record.
    """
    text = result.content
    if result.source_tier == "records":
        return len(text) == SEARCH_SNIPPET_CHARS
    return (
        result.source_tier == "semantic"
        and result.metadata.get("type") == "agent"
        and text[-_AGENT_SAMPLE_CHARS - 1:-_AGENT_SAMPLE_CHARS] == "\n"
    )


def _texts_in(metadata: object) -> list[str] | None:
    """BF-1175: every text in a result's metadata, the names in its dictionaries included. None when it holds a value
    of a type that no store gives, whose text is not known here.

    Numbers, dates and bytes count as the text they are shown as. Each object is read once, and nothing recurses, so
    the aliases and cycles that YAML allows cost no more than what the record holds.
    """
    texts: list[str] = []
    waiting: list[object] = [metadata]
    seen: set[int] = set()
    while waiting:
        item = waiting.pop()
        if item is None or id(item) in seen:
            continue
        seen.add(id(item))
        if isinstance(item, str):
            texts.append(item)
        elif isinstance(item, dict):
            waiting += (*item, *item.values())
        elif isinstance(item, (list, tuple, set, frozenset)):
            waiting += item
        elif isinstance(item, bytes):
            texts.append(item.decode("utf-8", "replace"))
        elif isinstance(item, (int, float, date)):
            try:
                texts.append(str(item))
            except ValueError:  # an integer of more than 4,300 digits: Python writes it for no caller either
                continue
        else:
            return None  # BF-1175: an unknown type
    return texts


def _known_values_in(masker: SecretMasker, result: OracleResult, *, cut: bool) -> frozenset[str] | None:
    """BF-1175: the labels of the held values in all that ``result`` shows, read in one pass; None when its metadata
    cannot be read. The content stands last, so that ``cut`` is about its end. ``RuntimeError`` when the pass fails."""
    texts = _texts_in(result.metadata)
    if texts is None:
        return None
    shown = _BETWEEN_TEXTS.join((*texts, result.provenance, result.match_reason, result.content))
    outcome = masker.mask_text(shown, cut=cut)
    if outcome.failed:
        raise RuntimeError("a secret masking pass failed")
    return outcome.names


def _withheld(result: OracleResult, names: frozenset[str]) -> OracleResult:
    """BF-1175: what stands in for a result that cannot be shown masked: its tier, its score, and no stored text."""
    return replace(
        result, content=MASKING_FAILED_TEXT, metadata={}, provenance=f"[{result.source_tier}]", match_reason="",
        masked_names=names, masking_failed=True,
    )


def _masked_results(masker: SecretMasker, results: list[OracleResult]) -> list[OracleResult]:
    """BF-1175 (#2313): ``results`` with every known credential value replaced in all that they show.

    A result in which none is found is the same object. A masked one is read again, and withheld when a value is still
    found: one that a placeholder and the text around it form, or one where ``mask_result`` does not write (a name in a
    dictionary, a number, bytes, a set, or past its bounds). So is one whose metadata cannot be read. ``RuntimeError``
    when a pass of the masker fails: the held values are then not known, and the caller withholds every result.
    """
    shown: list[OracleResult] = []
    for result in results:
        cut = _content_is_cut(result)
        found = _known_values_in(masker, result, cut=cut)
        if found is None:
            shown.append(_withheld(result, frozenset()))
            continue
        if not found:
            shown.append(result)
            continue
        content = masker.mask_text(result.content, cut=cut)
        rest = masker.mask_result(ToolResult(output=(result.provenance, result.match_reason, result.metadata)))
        if content.failed or rest.failed:
            raise RuntimeError("a secret masking pass failed")
        provenance, match_reason, metadata = rest.result.output
        masked = replace(
            result, content=content.text,
            provenance=provenance, match_reason=match_reason, metadata=metadata, masked_names=content.names | rest.names,
        )
        left = _known_values_in(masker, masked, cut=cut)
        shown.append(masked if left == frozenset() else _withheld(result, found))
    return shown


# AD-688: Tier 6 (graph) tunables — inline caps, NOT config (escalate to
# config only if v1 adoption signals justify it).
_GRAPH_DIRECT_LIMIT = 10        # find_edges(limit=…) per direction per token
_GRAPH_TRAVERSE_LIMIT = 5       # 2-hop edges per direct match
_GRAPH_EXPANSION_PER_PARENT = 5 # 1-hop neighbors per top-K parent
_GRAPH_HOP_PROXIMITY_DIRECT = 1.0
_GRAPH_HOP_PROXIMITY_TWO_HOP = 0.6
_GRAPH_EXPANSION_DISCOUNT = 0.7  # parent_score × this × edge.weight × edge.confidence
_GRAPH_MIN_TOKEN_LEN = 3

# AD-462f: Memory-ref projection tunables — inline caps, NOT config (AD-462f DLog #10).
_MEMORY_REF_CACHE_SIZE = 256          # OracleService instance-scoped LRU bound
_MEMORY_REF_SNIPPET_CHARS = 200       # MemoryRef.snippet cap
_FORMAT_REFS_DEFAULT_LINES = 10       # default cap for format_refs() output
_FORMAT_REFS_LINE_CHAR_CAP = 120      # per-line cap inside format_refs()

# AD-1138: scope Tier 2 queries Ship's Records under. Shared by the keyword and
# semantic paths so both admit exactly the same classifications.
_RECORDS_QUERY_SCOPE = "ship"

# BF-679: the reader identity used when the Oracle cannot establish who is
# asking. Empty string = *anonymous*, not *unspecified* — both records paths
# then run their identity layer with an empty author, so ``private`` and
# out-of-department ``department`` records are withheld. Fail closed: an
# identity-less caller sees the commons, never another crew member's notebook.
_RECORDS_ANONYMOUS_READER = ""

# BF-679: reader id that reads Ship's Records unrestricted, per
# ``RecordsStore.read_entry``. Recognised without a registry lookup so the
# Captain's surfaces (``GET /oracle?agent_id=captain``) keep their reach even
# when no identity resolver is attached.
_RECORDS_UNRESTRICTED_READER = "captain"


def make_reader_identity_resolver(
    *, registry: Any, ontology: Any,
) -> "Callable[[str], tuple[str, str]]":
    """BF-679: build the ``agent_id -> (reader_id, reader_department)`` resolver.

    Ship's Records are authored under an agent's **callsign** (``write_notebook``
    sets ``author=callsign``; ``proactive`` reads them back with
    ``reader_id=callsign``), while the Oracle is handed the agent *id*. Without
    this translation an agent could never match the ``author`` clause and would
    lose its own records, so resolution mirrors the write side exactly:
    ``agent.callsign or agent.agent_type``, and the department comes from the
    ontology the way :func:`probos.cognitive.agentic_dispatch._resolve_agentic_identity`
    resolves it.

    Args:
        registry: duck-typed ``AgentRegistry`` — needs ``get(agent_id)`` and
            ``all()``.
        ontology: duck-typed ontology — needs ``get_agent_department(agent_type)``.

    Returns:
        A callable returning ``("", "")`` for any agent it cannot resolve, which
        the Oracle treats as the anonymous (fail-closed) reader.
    """

    def _resolve(agent_id: str) -> tuple[str, str]:
        agent = registry.get(agent_id)
        if agent is None:
            # AD-441: episodic-facing callers pass ``sovereign_id or id``; the
            # registry is keyed on ``id`` alone, so fall back to a scan rather
            # than silently demoting a known agent to anonymous.
            for candidate in registry.all():
                if getattr(candidate, "sovereign_id", "") == agent_id:
                    agent = candidate
                    break
        if agent is None:
            return "", ""

        agent_type = getattr(agent, "agent_type", "")
        callsign = getattr(agent, "callsign", "") or agent_type
        if type(callsign) is not str or not callsign:
            return "", ""

        department = ""
        if type(agent_type) is str and agent_type:
            resolved = ontology.get_agent_department(agent_type)
            if type(resolved) is str:
                department = resolved
        return callsign, department

    return _resolve


def records_reader_for(runtime: Any, agent_id: str) -> tuple[str, str]:
    """BF-949, AD-1358: the Ship's Records reader an agent reads as.

    The agent resolved as the Oracle resolves its callers (``make_reader_identity_resolver``):
    its callsign and its ontology department. A runtime without a registry or an ontology, an
    agent id that is empty or not a string, an agent the resolver does not find, and a resolver
    that raises all give ``("", "")``, BF-679's anonymous reader (``record_is_readable``).
    """
    registry = getattr(runtime, "registry", None)
    ontology = getattr(runtime, "ontology", None)
    if registry is None or ontology is None or type(agent_id) is not str or not agent_id:
        return "", ""
    try:
        return make_reader_identity_resolver(registry=registry, ontology=ontology)(agent_id)
    except Exception:
        logger.warning(
            "BF-949: records reader resolution failed for agent=%s; Ship's Records "
            "are read as the anonymous reader",
            agent_id, exc_info=True,
        )
        return "", ""


def _decode_record_frontmatter(raw: Any) -> dict[str, Any]:
    """AD-1138: rehydrate the frontmatter sidecar stored in ChromaDB metadata.

    ChromaDB metadata values are flat scalars, so ``index_record`` serialises
    frontmatter to JSON. A missing, malformed, or non-object payload degrades
    to ``{}`` — Tier 2 promises a dict under ``metadata["frontmatter"]``.
    """
    if not raw or not isinstance(raw, str):
        return {}
    try:
        decoded = json.loads(raw)
    except (TypeError, ValueError):
        logger.debug("AD-1138: unparseable frontmatter sidecar; using {}", exc_info=True)
        return {}
    return decoded if isinstance(decoded, dict) else {}


def _fuse_record_results(
    semantic: list[OracleResult],
    keyword: list[OracleResult],
    *,
    k: int,
) -> list[OracleResult]:
    """BF-684: merge the two records retrieval axes by reciprocal rank.

    Dense similarity and keyword matching disagree usefully — one finds
    paraphrase, the other finds exact identifiers — so the union ranked by
    AD-979c reciprocal rank fusion beats either alone. RRF is rank-based, which
    is what makes it valid here: the two axes' scores are on different scales
    (cosine similarity vs a ``/10`` keyword heuristic) and were never
    calibrated against each other.

    Two properties are deliberate:

    * **Deduplicated by ``path``**, which is the records identity. The same
      record found on both axes is one result that ranks *higher* for the
      agreement, not two competing entries.
    * **The emitted score is the maximum source score, never the RRF score.**
      Fusion orders; the score field keeps the meaning downstream already
      relies on. AD-1141's Sigma-context floor defaults to 0.35 and a
      rank-1-in-both RRF score is about 0.033, so emitting fused scores would
      filter out every record while appearing to work.

    Degenerate inputs are the common case on a fresh vessel and must be exact:
    with one empty axis this returns the other axis's own order unchanged
    (RRF over a single ranking is order-preserving), so nothing regresses when
    the semantic index is disabled, empty, or failed.
    """
    if not semantic:
        return keyword[:k]
    if not keyword:
        return semantic[:k]

    by_path: dict[str, OracleResult] = {}
    best_score: dict[str, float] = {}
    known_chars: dict[str, int] = {}  # BF-1015 S2: a body length an axis counted, by path
    rankings: list[list[str]] = []

    for axis in (semantic, keyword):
        ranking: list[str] = []
        for result in axis:
            path = str((result.metadata or {}).get("path", "") or "")
            if not path:
                continue
            if path not in ranking:  # an axis must not vote twice for one path
                ranking.append(path)
            prior = best_score.get(path)
            if prior is None or result.score > prior:
                best_score[path] = result.score
            # First writer wins the payload: the semantic axis carries the
            # frontmatter sidecar, which is richer than the keyword snippet.
            by_path.setdefault(path, result)
            # BF-1015 S2 (#1904): keep a body length either axis counted for this path. The keyword axis is read
            # second, so its count wins when both counted; each is the record's length at this query.
            counted = _body_chars((result.metadata or {}).get(CONTENT_CHARS_KEY))
            if counted is not None:
                known_chars[path] = counted
        rankings.append(ranking)

    fused: list[OracleResult] = []
    for path, _rrf in reciprocal_rank_fusion(rankings):
        source = by_path.get(path)
        if source is None:
            continue
        metadata = source.metadata
        counted = known_chars.get(path)
        if (
            counted is not None
            and isinstance(metadata, dict)
            and _body_chars(metadata.get(CONTENT_CHARS_KEY)) != counted
        ):
            # BF-1015 S2: the payload's axis did not count the body, or counted it differently. A copy carries the
            # count, so the input result is not changed.
            metadata = {**metadata, CONTENT_CHARS_KEY: counted}
        fused.append(OracleResult(
            source_tier=source.source_tier,
            content=source.content,
            score=best_score.get(path, source.score),
            metadata=metadata,
            provenance=source.provenance,
        ))
        if len(fused) >= k:
            break
    return fused


def _body_chars(value: Any) -> int | None:
    """BF-1015 S2 (#1904): a record body's length as its search counted it, or None when it was not counted."""
    return value if type(value) is int and value >= 0 else None


async def _semantic_hit_body(
    records_store: Any,
    path: Any,
    *,
    reader_id: str,
    reader_department: str,
) -> tuple[bool, int | None]:
    """BF-1015 S2 (#1904): whether a semantic hit is shown, and its record body's length for the cut notice.

    The index row holds neither, and it can be stale: its best-effort update can fail after the record is
    rewritten (a narrower classification, a longer body). So each hit is read once, as this reader, through
    ``read_entry``. ``read_entry`` giving None (the reader may not read the record now, or it is gone) drops the
    hit: ``(False, None)``. Round 2: so does a read whose frontmatter is not a mapping, or whose frontmatter, as
    ``read_entry`` loaded it, ``record_is_readable`` refuses at ``_RECORDS_QUERY_SCOPE`` for this reader: the rule
    the keyword search applies to the frontmatter it loads, stricter than ``read_entry`` for a department record
    with no department field and for a fleet record. Round 3: this does not make the two searches agree where
    their YAML loaders read a frontmatter differently (BF-940 L11), and a kept hit is not checked against
    read_record's path rule. A read that raises keeps the hit with no total and logs a WARNING. A hit with no
    store or no usable path, or a read that is not a dict (a test double), is kept with no total. Otherwise
    ``(True, len(content))``. The row's text is shown as indexed; it is not refreshed.
    """
    if records_store is None or type(path) is not str or not path:
        return True, None
    try:
        entry = await records_store.read_entry(path, reader_id=reader_id, reader_department=reader_department)
    except Exception:
        logger.warning(
            "BF-1015 S2: could not read record %s to count its length; its cut notice gives no total",
            path, exc_info=True,
        )
        return True, None
    if entry is None:
        return False, None
    if type(entry) is not dict:
        return True, None  # not a store's answer (a test double): kept with no total, as before round 2
    frontmatter = entry.get("frontmatter")
    # Round 2 (R2-F1): the keyword search's own admission rule, applied to the frontmatter read_entry loaded, for
    # this reader at the Oracle's scope (records_store._search_records applies it to the frontmatter it loads).
    # It is stricter than read_entry for a department note with no department field and for a fleet note, and a
    # frontmatter that is not a mapping is withheld there too.
    if type(frontmatter) is not dict or not record_is_readable(
        frontmatter, scope=_RECORDS_QUERY_SCOPE, reader_id=reader_id, reader_department=reader_department,
    ):
        return False, None
    content = entry.get("content")
    return True, (len(content) if type(content) is str else None)

# Small inline stopword set — keeps _extract_entity_tokens self-contained
# (no nltk / no external corpus). Lowercase only.
_GRAPH_STOPWORDS = frozenset({
    "the", "and", "for", "are", "but", "not", "you", "all", "can", "had",
    "her", "was", "one", "our", "out", "day", "get", "has", "him", "his",
    "how", "man", "new", "now", "old", "see", "two", "way", "who", "boy",
    "did", "its", "let", "put", "say", "she", "too", "use", "what", "with",
    "from", "this", "that", "they", "have", "been", "were", "their", "would",
    "there", "could", "about", "into",
})


def _extract_entity_tokens(text: str) -> list[str]:
    """AD-688: Heuristic token extractor for v1 graph entity matching.

    Strategy: lowercase + split-on-whitespace, drop tokens shorter than
    ``_GRAPH_MIN_TOKEN_LEN``, drop stopwords, dedupe preserving order.
    Returns at most 16 tokens (v1 ceiling — keeps per-query graph load
    bounded). Strips trailing punctuation ``.,!?;:`` from each token before
    filtering.

    NOT named-entity recognition. AD-691 will add NL-to-graph with
    embedding-based fuzzy matching; v1 deliberately stays simple so the
    Oracle integration can be exercised end-to-end with predictable inputs.
    """
    if not text:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in text.lower().split():
        token = raw.strip(".,!?;:'\"()[]{}")
        if len(token) < _GRAPH_MIN_TOKEN_LEN:
            continue
        if token in _GRAPH_STOPWORDS:
            continue
        if token in seen:
            continue
        seen.add(token)
        out.append(token)
        if len(out) >= 16:
            break
    return out


def _expansion_text(result: OracleResult) -> str:
    """AD-1341 S2 (A2): the text AD-688's graph expansion reads tokens from.

    An archive result's first line is its inheritance label (``_query_archive``), there for the reading agent and not
    knowledge about the entry. Expansion reads the entry without it, so an archive parent's tokens, lookups and edges
    are those of the archived text alone.
    """
    if result.source_tier == "archive":
        return result.content.partition("\n")[2]
    return result.content


def _record_graph_hit(
    scored: dict[str, tuple[float, Any, float, str, str]],
    edge: Any,
    hop_proximity: float,
    source_token: str,
    source_dir: str,
) -> None:
    """AD-688: Insert-or-replace a graph hit by edge.id, keeping the
    highest-scoring instance. Score = weight × confidence × hop_proximity.
    """
    score = float(edge.weight) * float(edge.confidence) * hop_proximity
    existing = scored.get(edge.id)
    if existing is None or score > existing[0]:
        scored[edge.id] = (score, edge, hop_proximity, source_token, source_dir)


def _format_age(timestamp: float) -> str:
    """Format a timestamp as a human-readable age string."""
    delta = time.time() - timestamp
    if delta < 3600:
        return f"{int(delta / 60)}m ago"
    if delta < 86400:
        return f"{int(delta / 3600)}h ago"
    return f"{int(delta / 86400)}d ago"


def _derive_ref_id(result: OracleResult, fallback_index: int) -> str:
    """AD-462f: Derive a stable ``ref_id`` from a tier result's metadata.

    Format: ``f"{tier}:{stable_key}"``. Per AD-462f DLog #3, each tier
    has a designated metadata key. Empty/missing keys fall back to
    ``f"{tier}:idx{fallback_index}"`` so collisions within a single
    ``query_refs()`` call are avoided.
    """
    md = result.metadata or {}
    tier = result.source_tier
    if tier == "episodic":
        key = md.get("episode_id", "")
    elif tier in ("records", "operational"):
        key = md.get("path", "")
    elif tier == "archive":
        key = md.get("archive_id") or md.get("path", "")
    elif tier == "semantic":
        coll = md.get("collection", "?")
        sid = md.get("id", "")
        key = f"{coll}:{sid}" if sid else ""
    elif tier == "graph":
        key = md.get("edge_id", "")
    elif tier == "health":
        key = md.get("snapshot_key", "")
    else:
        key = ""
    if not key:
        key = f"idx{fallback_index}"
    return f"{tier}:{key}"


class OracleService:
    """Cross-tier unified memory query service (AD-462e).

    Dependency-injected, stateless query aggregator. Searches across
    episodic memory, ship's records, and knowledge store in parallel,
    then merges and ranks results.
    """

    def __init__(
        self,
        *,
        episodic_memory: Any = None,
        records_store: Any = None,
        knowledge_store: Any = None,
        archive_store: Any = None,  # AD-524
        trust_network: Any = None,
        hebbian_router: Any = None,
        semantic_layer: Any = None,  # AD-686 (Tier 5)
        knowledge_graph: Any = None,  # AD-688 (Tier 6)
        health_provider: Any = None,  # AD-695 (Tier 7)
        match_reason_enabled: bool = False,  # AD-988 (default-OFF)
        records_semantic_enabled: bool = False,  # AD-1138 (default-OFF)
        secret_masker_fn: "Callable[[], SecretMasker | None] | None" = None,  # BF-1175 (#2313)
        reader_identity_resolver: "Callable[[str], tuple[str, str]] | None" = None,  # BF-679
    ) -> None:
        self._episodic_memory = episodic_memory
        self._records_store = records_store
        self._knowledge_store = knowledge_store
        self._archive_store = archive_store
        self._trust_network = trust_network
        self._hebbian_router = hebbian_router
        self._semantic_layer = semantic_layer  # AD-686 (Tier 5)
        self._knowledge_graph = knowledge_graph  # AD-688 (Tier 6)
        self._health_provider = health_provider  # AD-695 (Tier 7)
        # AD-988: gate for per-fragment retrieval-reason transparency.
        # When False (default) the episodic projection sets no match_reason
        # and query_formatted renders byte-identically to pre-AD-988.
        self._match_reason_enabled = match_reason_enabled
        # AD-1138: gate for semantic retrieval over Ship's Records (Tier 2).
        # When False (default) Tier 2 runs the keyword path verbatim.
        self._records_semantic_enabled = records_semantic_enabled
        # BF-1175: asked at each query, because the runtime builds its masker after this service (``_masked``).
        self._secret_masker_fn = secret_masker_fn
        # BF-679: agent_id -> (reader_id, reader_department) for Tier 2. None
        # (the default) means every caller is anonymous to the records tier,
        # which is the fail-closed state — see _resolve_records_reader.
        self._reader_identity_resolver = reader_identity_resolver
        self._callsign_registry: Any = None  # BF-264 (callsign→agent_type expansion)
        # AD-1341 S2 (D5): this crew's timeline (the ship's instance id), so an archive entry this crew archived is
        # labelled as its own record and every other entry as inherited. "" until the runtime attaches it.
        self._current_timeline = ""
        self._event_log_read: EventLogRead | None = None  # AD-1400 slice A: not a tier; see read_event_log
        # AD-462f: Instance-scoped LRU for resolve_ref(). Bounded by
        # _MEMORY_REF_CACHE_SIZE; OrderedDict eviction (oldest first).
        self._ref_cache: OrderedDict[str, OracleResult] = OrderedDict()

    def attach_semantic_layer(self, semantic_layer: Any) -> None:
        """AD-686: Late-bind the SemanticKnowledgeLayer.

        Used by the runtime because `SemanticKnowledgeLayer` is constructed
        in the structural-services phase (after the cognitive phase that
        builds `OracleService`). Idempotent — last write wins.
        """
        self._semantic_layer = semantic_layer

    def semantic_stats(self) -> dict[str, Any]:
        """AD-686c: public stats accessor over the attached SemanticKnowledgeLayer.

        Returns the layer's ``stats()`` payload when attached, or
        ``{"enabled": False}`` otherwise. Lets callers (e.g. the runtime
        ``status()`` panel and ``/system`` shell command) read semantic
        statistics without reaching into ``runtime._semantic_layer``.
        """
        layer = self._semantic_layer
        if layer is None:
            return {"enabled": False}
        try:
            stats = layer.stats()
        except Exception:
            return {"enabled": True, "error": "stats_unavailable"}
        return stats if isinstance(stats, dict) else {"enabled": True}

    def attach_knowledge_graph(self, knowledge_graph: Any) -> None:
        """AD-688: Late-bind the KnowledgeEdgeStorage.

        Used by the runtime because `SQLiteKnowledgeEdgeStore` is constructed
        in the communication phase (after the cognitive phase that builds
        `OracleService`). Idempotent — last write wins. Mirrors
        `attach_semantic_layer` shape exactly.
        """
        self._knowledge_graph = knowledge_graph

    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-264: Late-bind the CallsignRegistry.

        Used to expand query tokens from callsigns (e.g., "wesley") to
        agent_types (e.g., "scout") so Tier 6 graph queries match edges
        which are keyed by agent_type. Idempotent — last write wins.
        """
        self._callsign_registry = callsign_registry

    def attach_reader_identity_resolver(
        self, resolver: "Callable[[str], tuple[str, str]] | None",
    ) -> None:
        """BF-679: Late-bind the Tier 2 reader-identity resolver.

        Used by the runtime because the agent registry and the ontology are
        both wired after the cognitive phase that builds OracleService.
        Idempotent — last write wins. Mirrors ``attach_callsign_registry``
        shape exactly. Until this is attached every caller is anonymous to the
        records tier, so identity-gated records are withheld rather than
        disclosed.
        """
        self._reader_identity_resolver = resolver

    def attach_current_timeline(self, timeline_id: str) -> None:
        """AD-1341 S2: Late-bind this crew's timeline, the ship's instance id (``ontology/instance_id``).

        Used by the runtime because the ontology, which loads the instance id, is built after the cognitive phase
        that builds OracleService. Idempotent — last write wins. Until it is attached no archive entry is labelled
        as this crew's own: every entry reads as inherited, the safe direction (D5).
        """
        if type(timeline_id) is not str:
            raise TypeError("AD-1341 S2: the current timeline is the ship's instance id, a string")
        self._current_timeline = timeline_id.strip()

    def _resolve_records_reader(self, agent_id: str) -> tuple[str, str]:
        """BF-679: map the calling ``agent_id`` onto a Ship's Records reader.

        Returns ``(reader_id, reader_department)`` for
        :func:`probos.knowledge.records_store.record_is_readable` and
        :func:`probos.knowledge.semantic.build_records_scope_filter`.

        **An unresolvable caller is anonymous, not privileged.** The Oracle
        deliberately fails closed here: an empty ``agent_id``, a missing
        resolver, or a resolver that raises all yield
        :data:`_RECORDS_ANONYMOUS_READER`, which withholds ``private`` and
        out-of-department ``department`` records while leaving ``ship`` records
        untouched. Choosing "system sees everything" instead would mean any
        future caller that forgets to pass identity silently re-opens BF-679;
        this way forgetting narrows disclosure, which is safe and visible.

        ``"captain"`` is honoured without a registry lookup so the Captain's
        surfaces keep the unrestricted read ``RecordsStore.read_entry`` already
        grants them, even before the resolver is attached.
        """
        if type(agent_id) is not str or not agent_id:
            return _RECORDS_ANONYMOUS_READER, ""
        if agent_id == _RECORDS_UNRESTRICTED_READER:
            return _RECORDS_UNRESTRICTED_READER, ""

        resolver = self._reader_identity_resolver
        if resolver is None:
            logger.debug(
                "BF-679: no reader-identity resolver attached; Tier 2 treats "
                "agent %s as anonymous and withholds identity-gated records",
                agent_id,
            )
            return _RECORDS_ANONYMOUS_READER, ""

        try:
            resolved = resolver(agent_id)
        except Exception:
            logger.warning(
                "BF-679: reader-identity resolution failed for agent %s; Tier 2 "
                "falls back to the anonymous reader, so identity-gated records "
                "are withheld for this query",
                agent_id, exc_info=True,
            )
            return _RECORDS_ANONYMOUS_READER, ""

        if (
            type(resolved) is not tuple
            or len(resolved) != 2
            or type(resolved[0]) is not str
            or type(resolved[1]) is not str
        ):
            logger.warning(
                "BF-679: reader-identity resolver returned %r for agent %s "
                "instead of (reader_id, reader_department); Tier 2 falls back "
                "to the anonymous reader",
                resolved, agent_id,
            )
            return _RECORDS_ANONYMOUS_READER, ""
        return resolved

    def attach_event_log_read(self, read: EventLogRead) -> None:
        """AD-1400 slice A: Late-bind the governed EventLog read. Last write wins, as for the other stores.

        The communication phase attaches it, where the ``event_log_query`` tool is registered and under its flag.
        """
        self._event_log_read = read

    async def read_event_log(self, request: object, *, caller: EventLogCaller) -> EventLogReadResult:
        """AD-1400 slice A (#1982): one structured, bounded EventLog read for ``caller``.

        ``request`` is a mapping: a window (``start_time``, ``end_time``), at least one filter (``category``,
        ``event``, ``correlation_id``, ``agent_id``) and optionally ``limit``, ``order`` and ``aggregate``. There is
        no free text, so this is not a tier: ``query()`` never runs it and it runs no tier. The result says whether
        the read was answered, refused (with the reason) or failed (with the reason); only an answer has rows.
        """
        if self._event_log_read is None:
            return EventLogReadResult.failed("unavailable", "no EventLog read is attached to the Oracle")
        return await self._event_log_read(request, caller=caller)

    def attach_health_provider(self, health_provider: Any) -> None:
        """AD-695: Late-bind the runtime health provider.

        Health provider is duck-typed against ``runtime``: must expose
        ``spawner.pools``, ``attention``, ``degradation_manager``, and
        optionally ``observability_bridge``. Used because spawner / attention /
        degradation manager are wired in the structural-services phase
        AFTER the cognitive phase that builds OracleService. Idempotent —
        last write wins.
        """
        self._health_provider = health_provider
    # ------------------------------------------------------------------
    # AD-686b: write_semantic — Oracle owns the semantic write feed
    # ------------------------------------------------------------------
    async def write_semantic(self, kind: str, /, **fields: Any) -> bool:
        """AD-686b: Write a record to SemanticKnowledgeLayer through the Oracle.

        Five supported kinds: ``"agent"`` / ``"skill"`` / ``"workflow"`` /
        ``"qa_report"`` / ``"event"``. Tier-2 log-and-degrade: returns
        ``False`` (and logs) if the layer is not attached, the kind is
        unknown, or delegation raises. Returns ``True`` only when the
        underlying ``layer.index_<kind>(**fields)`` completes successfully.
        Mirrors the existing read-path Tier 5 (``_query_semantic``) shape.
        """
        layer = self._semantic_layer
        if layer is None:
            logger.debug(
                "Oracle: write_semantic(%s) — no semantic layer attached; dropping", kind,
            )
            return False
        method = getattr(layer, f"index_{kind}", None)
        if method is None:
            logger.warning(
                "Oracle: write_semantic(%s) — unknown kind (no layer.index_%s)",
                kind, kind,
            )
            return False
        try:
            await method(**fields)
            return True
        except Exception:
            logger.warning(
                "Oracle: write_semantic(%s) — delegation failed", kind, exc_info=True,
            )
            return False
    async def query(
        self,
        query_text: str,
        *,
        agent_id: str = "",
        intent_type: str = "",
        k_per_tier: int = 5,
        tiers: list[str] | None = None,
        caller_sovereign_id: str = "",
        access_policy: Any = None,
    ) -> list[OracleResult]:
        """Query across all configured knowledge tiers.

        Args:
            query_text: The search query.
            agent_id: The agent whose own memories Tier 1 searches. Without one,
                Tier 1 returns nothing (BF-1169); the shared tiers still answer.
            intent_type: Optional intent type for recall weighting.
            k_per_tier: Max results per tier.
            tiers: Tier filter list (None = all available tiers).
            caller_sovereign_id: AD-607e — sovereign id of the caller used for
                cross-shard access policy enforcement. Empty (default)
                disables filtering even when ``access_policy`` is set.
            access_policy: AD-607e — ``MemoryAccessPolicy`` controlling
                cross-shard episode visibility. ``None`` (default) =
                PERMISSIVE, preserving the AD-462c cross-shard recall
                behavior verbatim.

        Returns:
            Merged, score-sorted list of OracleResult, with every credential
            value that ProbOS holds masked (BF-1175, ``_masked``).
        """
        if not query_text:
            return []

        active_tiers = tiers or [
            "episodic", "records", "operational", "archive", "semantic", "graph", "health",
        ]
        all_results: list[OracleResult] = []

        # Tier 1: Episodic Memory
        if self._episodic_memory and "episodic" in active_tiers:
            try:
                tier_results = await self._query_episodic(
                    query_text, agent_id=agent_id, intent_type=intent_type,
                    k=k_per_tier,
                )
                all_results.extend(tier_results)
            except Exception:
                logger.debug("Oracle: Tier 1 (episodic) query failed", exc_info=True)
            mark_stage("oracle_episodic")

        # Tier 2: Ship's Records
        if self._records_store and "records" in active_tiers:
            try:
                # BF-679: classification is reader-relative. Resolve who is
                # asking once and hand the same identity to both retrieval
                # paths so neither can be looser than the other.
                reader_id, reader_department = self._resolve_records_reader(agent_id)
                tier_results = await self._query_records(
                    query_text, k=k_per_tier,
                    reader_id=reader_id, reader_department=reader_department,
                )
                if claim_currency.CURRENT_CLAIM_LEDGER.get() is not None:
                    # AD-1302 S1: each result keeps the reader it was retrieved for, so no renderer looks it up again.
                    tier_results = [
                        replace(r, records_reader=(reader_id, reader_department)) for r in tier_results
                    ]
                all_results.extend(tier_results)
            except Exception:
                logger.debug("Oracle: Tier 2 (records) query failed", exc_info=True)
            mark_stage("oracle_records")

        # Tier 3: Operational / KnowledgeStore
        if self._knowledge_store and "operational" in active_tiers:
            try:
                tier_results = await self._query_operational(query_text, k=k_per_tier)
                all_results.extend(tier_results)
            except Exception:
                logger.debug("Oracle: Tier 3 (operational) query failed", exc_info=True)
            mark_stage("oracle_operational")

        # Tier 4: Ship's Archive (AD-524) — cross-reset knowledge
        if self._archive_store and "archive" in active_tiers:
            try:
                tier_results = await self._query_archive(query_text, k=k_per_tier)
                all_results.extend(tier_results)
            except Exception:
                logger.debug("Oracle: Tier 4 (archive) query failed", exc_info=True)
            mark_stage("oracle_archive")

        # Tier 5: Semantic Knowledge Layer (AD-686) — non-episode ChromaDB collections
        if "semantic" in active_tiers:
            try:
                tier_results = await self._query_semantic(query_text, k=k_per_tier)
                all_results.extend(tier_results)
            except Exception:
                logger.debug("Oracle: Tier 5 (semantic) query failed", exc_info=True)
            mark_stage("oracle_semantic")

        # Tier 6: Knowledge Graph (AD-688/692) — typed-triple traversal,
        # classification-gated when ``agent_id`` is supplied.
        if "graph" in active_tiers:
            try:
                # BF-265: Oracle is a privileged system service — it
                # curates context before delivering to agents, so
                # double-gating through classification is redundant.
                # Pass ORACLE_SYSTEM_AGENT_ID so the classification gate
                # grants ORACLE tier (full access) via the tier resolver.
                tier_results = await self._query_graph(
                    query_text, k=k_per_tier,
                    requester_agent_id=ORACLE_SYSTEM_AGENT_ID,
                )
                all_results.extend(tier_results)
            except Exception:
                logger.warning("BF-265: Tier 6 (graph) query FAILED", exc_info=True)
            mark_stage("oracle_graph")

        # Tier 7: Ship Health (AD-695) — observable runtime telemetry
        # (vitals, pools, attention, degradation) as queryable OracleResults.
        if "health" in active_tiers:
            try:
                tier_results = await self._query_health(query_text, k=k_per_tier)
                all_results.extend(tier_results)
            except Exception:
                logger.debug("Oracle: Tier 7 (health) query failed", exc_info=True)
            mark_stage("oracle_health")

        # AD-688: Post-merge graph expansion — 1-hop enrichment of top-K
        # results from all tiers. Runs BEFORE the final sort/truncate so
        # expansion results compete on score in the merged ranking.
        try:
            expansion_results = await self._expand_via_graph(all_results, top_k=5)
            all_results.extend(expansion_results)
        except Exception:
            logger.debug("Oracle: graph expansion failed", exc_info=True)
        mark_stage("oracle_expand")

        # Merge & sort by score descending
        all_results.sort(key=lambda r: r.score, reverse=True)
        max_results = k_per_tier * len(active_tiers)

        # AD-607e: Cross-shard access policy filter (default PERMISSIVE = no-op).
        if access_policy is not None and caller_sovereign_id:
            all_results = self._apply_access_policy(
                all_results, caller_sovereign_id, access_policy,
            )

        # BF-1175 (#2313): last, so that graph expansion has read the stored text, and every later cut, preview and
        # kept reference is made of masked text.
        return await self._masked(all_results[:max_results])

    async def _masked(self, results: list[OracleResult]) -> list[OracleResult]:
        """BF-1175 (#2313): ``results`` as they may leave the Oracle, masked by the runtime's one masker (AD-1337).

        In a worker thread, because a stored text has no length bound. An Oracle built without a masker getter (a test
        rig) returns ``results`` itself. While the getter answers None, because startup has not built the masker yet,
        and when anything in the pass raises, every result is withheld; a cancellation goes on to the caller. One
        WARNING per query, with labels only.
        """
        if self._secret_masker_fn is None or not results:
            return results
        try:
            masker = self._secret_masker_fn()
            if masker is None:  # BF-1175: what to mask is not known yet, so nothing is shown (as BF-1117)
                raise LookupError("startup has not built the secret masker yet")
            shown = await asyncio.to_thread(_masked_results, masker, results)
        except Exception as exc:  # BF-1175: withhold; log the type only, a message can hold stored text
            logger.error(
                "BF-1175: route=oracle the masking pass failed (%s); every result is withheld", type(exc).__name__,
            )
            shown = [_withheld(result, frozenset()) for result in results]
        names = sorted(frozenset().union(*(result.masked_names for result in shown)))
        withheld = sum(result.masking_failed for result in shown)
        if names or withheld:
            logger.warning(
                "BF-1175: route=oracle masked names=%s; %d of %d results withheld", names, withheld, len(shown),
            )
        return shown

    async def query_formatted(
        self,
        query_text: str,
        *,
        agent_id: str = "",
        intent_type: str = "",
        k_per_tier: int = 3,
        tiers: list[str] | None = None,
        max_chars: int = 4000,
        sources_out: list[tuple[str, str]] | None = None,
    ) -> str:
        """Query and return formatted string with provenance tags.

        Budget enforcement: accumulates content lengths, stops at max_chars.

        AD-1357: when ``sources_out`` is a list, the ``(source_tier, path)`` of each
        rendered result is appended to it in rendered order (``path`` is ``""`` for
        a result whose metadata has none). The returned text is the same either way.
        """
        results = await self.query(
            query_text, agent_id=agent_id, intent_type=intent_type,
            k_per_tier=k_per_tier, tiers=tiers,
        )
        if not results:
            return ""

        lines = ["=== ORACLE QUERY RESULTS ==="]
        char_count = len(lines[0])
        rendered: list[tuple[OracleResult, str]] = []  # AD-1302 S1: each result shown here, with its line

        for r in results:
            meta_parts = []
            if "timestamp" in r.metadata:
                meta_parts.append(_format_age(r.metadata["timestamp"]))
            # AD-1294 (#1090): the author was attached by _query_records_semantic
            # and dropped here, leaving the agent to infer a byline from a path
            # like ``notebooks/Anvil/x.md`` -- a guess it is not obliged to get
            # right. isinstance is required: tiers that do not set the key at
            # all, and the archive path, put a non-dict here.
            fm = r.metadata.get("frontmatter")
            if isinstance(fm, dict):
                author = str(fm.get("author") or "").strip()
                if author:
                    meta_parts.append(f"by {author}")
            if "path" in r.metadata and r.metadata["path"]:
                meta_parts.append(r.metadata["path"])
            meta_str = ", ".join(meta_parts)

            content_preview = r.content[:300] if r.content else ""
            line = f"{r.provenance} (score: {r.score:.2f}"
            if meta_str:
                line += f", {meta_str}"
            # AD-988: surface the retrieval reason only when the gate is ON
            # and the result carries one (episodic tier). OFF (default) or an
            # empty reason ⇒ byte-identical to pre-AD-988 rendering.
            if self._match_reason_enabled and r.match_reason:
                line += f", why: {r.match_reason}"
            line += f") {content_preview}"
            # BF-1015 S2 (#1904): a records snippet cut from a longer record says so, with the shown and total
            # length; the path is in the parentheses above. No tool is named: this section also reaches turns that
            # cannot call one (proactive, Ward Room and single-pass replies).
            if r.source_tier == "records":
                cut = snippet_cut_text(content_preview, r.metadata.get(CONTENT_CHARS_KEY))
                if cut:
                    line += f" [snippet: {cut}]"

            if char_count + len(line) + 1 > max_chars:
                break
            lines.append(line)
            rendered.append((r, line))
            char_count += len(line) + 1
            if sources_out is not None:
                sources_out.append((r.source_tier, str(r.metadata.get("path") or "")))

        # AD-1302 S1: a generator, so nothing is computed without a claim ledger; it never raises here.
        claim_currency.offer_claims(
            ((r.source_tier, r.metadata, r.records_reader, line) for r, line in rendered),
            via=claim_currency.VIA_QUERY_FORMATTED,
        )
        lines.append("=== END ORACLE RESULTS ===")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # AD-462f: Retrieval-as-pointers — lightweight projection layer.
    # ------------------------------------------------------------------
    async def query_refs(
        self,
        query_text: str,
        *,
        agent_id: str = "",
        intent_type: str = "",
        k_per_tier: int = 3,
        tiers: list[str] | None = None,
    ) -> list["MemoryRef"]:
        """AD-462f: Query and return lightweight ``MemoryRef`` projections.

        Calls the existing :meth:`query` pipeline and projects each
        ``OracleResult`` to a ``MemoryRef`` (id + tier + score + snippet
        + provenance + metadata). Populates the instance LRU so
        :meth:`resolve_ref` can later return the full result. Empty input
        short-circuits to ``[]``.
        """
        if not query_text:
            return []

        results = await self.query(
            query_text, agent_id=agent_id, intent_type=intent_type,
            k_per_tier=k_per_tier, tiers=tiers,
        )
        if not results:
            return []

        refs: list[MemoryRef] = []
        for i, r in enumerate(results):
            ref_id = _derive_ref_id(r, i)
            snippet = (r.content or "")[:_MEMORY_REF_SNIPPET_CHARS]
            timestamp = float(r.metadata.get("timestamp", 0.0) or 0.0)
            ref_metadata = {
                k: v for k, v in (r.metadata or {}).items()
                if k in ("episode_id", "path", "edge_id", "collection", "id",
                         "archive_id", "snapshot_key", "agent_scope")
            }
            refs.append(MemoryRef(
                ref_id=ref_id,
                tier=r.source_tier,
                score=float(r.score),
                snippet=snippet,
                provenance=r.provenance,
                timestamp=timestamp,
                metadata=ref_metadata,
            ))
            # LRU populate (most-recent first)
            self._ref_cache[ref_id] = r
            self._ref_cache.move_to_end(ref_id)
            while len(self._ref_cache) > _MEMORY_REF_CACHE_SIZE:
                self._ref_cache.popitem(last=False)

        return refs

    def resolve_ref(self, ref_id: str) -> OracleResult | None:
        """AD-462f: Re-hydrate a ``MemoryRef`` to its full ``OracleResult``.

        Cache lookup over the instance-scoped LRU populated by
        :meth:`query_refs`. Cache miss returns ``None`` (Tier-2
        log-and-degrade per AD-462f DLog #5). LRU updates on hit so
        repeatedly-resolved refs stay warm.
        """
        if not ref_id:
            return None
        result = self._ref_cache.get(ref_id)
        if result is None:
            logger.debug("AD-462f: resolve_ref miss — ref_id=%s", ref_id)
            return None
        self._ref_cache.move_to_end(ref_id)
        return result

    @staticmethod
    def format_refs(
        refs: list["MemoryRef"], *, max_lines: int = _FORMAT_REFS_DEFAULT_LINES,
    ) -> str:
        """AD-462f: Render ``MemoryRef`` list as a short prompt-ready block.

        Each line: ``[tier] ref_id (score: 0.NN) snippet``. Hard caps per
        AD-462f DLog #6 — ``max_lines`` lines, ``_FORMAT_REFS_LINE_CHAR_CAP``
        chars per line. Returns empty string for empty input.
        """
        if not refs:
            return ""
        out = ["=== MEMORY REFS ==="]
        for ref in refs[:max_lines]:
            line = f"[{ref.tier}] {ref.ref_id} (score: {ref.score:.2f}) {ref.snippet}"
            if len(line) > _FORMAT_REFS_LINE_CHAR_CAP:
                line = line[: _FORMAT_REFS_LINE_CHAR_CAP - 1] + "…"
            out.append(line)
        out.append("=== END MEMORY REFS ===")
        return "\n".join(out)

    def _apply_access_policy(
        self,
        results: list[OracleResult],
        caller_sovereign_id: str,
        access_policy: Any,
    ) -> list[OracleResult]:
        """AD-607e: filter results to caller's shard per MemoryAccessPolicy.

        Non-episodic results (records, semantic, graph, health) pass through
        unchanged because they are not associated with a sovereign shard.
        ``MemoryAccessPolicy.PERMISSIVE`` (or any unrecognized policy) returns
        the input list unchanged.
        """
        try:
            from probos.cognitive.memory_security import MemoryAccessPolicy
        except Exception:
            return results

        if access_policy == MemoryAccessPolicy.PERMISSIVE:
            return results
        if access_policy not in (
            MemoryAccessPolicy.OWN_SHARD_ONLY,
            MemoryAccessPolicy.OWN_SHARD_PLUS_PUBLIC,
        ):
            return results

        filtered: list[OracleResult] = []
        for r in results:
            if r.source_tier != "episodic":
                # Non-episodic tiers don't carry sovereign provenance.
                filtered.append(r)
                continue
            agent_ids = r.metadata.get("agent_ids", []) or []
            owns = caller_sovereign_id in agent_ids
            if access_policy == MemoryAccessPolicy.OWN_SHARD_ONLY:
                if owns:
                    filtered.append(r)
                continue
            if access_policy == MemoryAccessPolicy.OWN_SHARD_PLUS_PUBLIC:
                classification = (r.metadata.get("classification") or "private")
                if owns or classification in {"ship", "fleet"}:
                    filtered.append(r)
                continue
        return filtered

    # -- Private tier query methods --

    async def _query_episodic(
        self,
        query_text: str,
        *,
        agent_id: str,
        intent_type: str,
        k: int,
    ) -> list[OracleResult]:
        """Tier 1: the memories of ``agent_id`` and of no one else.

        BF-1169 (#2313): memories are private to their agent (AD-397), so a query
        that names nobody gets none, and neither does a store that cannot search
        by agent. There is no ship-wide read here.
        """
        if not agent_id:
            logger.debug("BF-1169: Oracle query without an agent id; no episodic results")
            return []
        em = self._episodic_memory
        if not hasattr(em, "recall_weighted"):
            logger.warning(
                "BF-1169: the episodic store %s cannot search by agent; no episodic results",
                type(em).__name__,
            )
            return []

        results: list[OracleResult] = []
        scored = await em.recall_weighted(
            agent_id, query_text,
            trust_network=self._trust_network,
            hebbian_router=self._hebbian_router,
            intent_type=intent_type,
            k=k,
            context_budget=999999,
        )
        for rs in scored:
            ep = rs.episode
            # AD-988: project the dominant recall signal only when the
            # gate is ON; OFF (default) keeps match_reason="" so the
            # OracleResult is byte-identical to pre-AD-988.
            reason = (
                dominant_match_reason(rs)
                if self._match_reason_enabled
                else ""
            )
            results.append(OracleResult(
                source_tier="episodic",
                content=ep.user_input or "",
                score=rs.composite_score,
                metadata={
                    "episode_id": getattr(ep, "id", ""),
                    "timestamp": getattr(ep, "timestamp", 0),
                    "agent_ids": getattr(ep, "agent_ids", []),
                    "source": getattr(ep, "source", ""),
                    "agent_scope": agent_id,
                },
                provenance="[episodic memory]",
                match_reason=reason,
            ))
        results.sort(key=lambda result: result.score, reverse=True)
        return results[:k]

    async def _query_records(
        self,
        query_text: str,
        *,
        k: int,
        reader_id: str = _RECORDS_ANONYMOUS_READER,
        reader_department: str = "",
    ) -> list[OracleResult]:
        """Tier 2: Ship's Records.

        AD-1138 ran semantic retrieval and treated the keyword path as a
        *fallback*, entered only when semantic raised or returned nothing.

        BF-684: that made the keyword index dead code in practice. The three
        seeded ``ship``-classified manuals match essentially any query, so the
        semantic result was never empty, so the fallback never ran — and
        because the semantic collection only held whatever the bounded backfill
        had reached, enabling AD-1138 *reduced* reachable recall from the whole
        repository to the indexed subset.

        The two paths are different retrieval axes, not alternatives: dense
        embedding similarity finds paraphrase and concept, keyword/BM25 finds
        exact identifiers, callsigns and rare terms. Both now run and are
        merged with the AD-979c :func:`reciprocal_rank_fusion`, which is
        rank-based and therefore needs no score-scale calibration between two
        differently-scaled axes.

        **The reported score stays the source score, not the RRF score.**
        Fusion decides *order*; the score field keeps its existing meaning
        because downstream consumers threshold on it — AD-1141's Sigma-context
        floor defaults to 0.35, while a rank-1-in-both RRF score is ~0.033, so
        emitting fused scores would silently filter out every record.

        BF-679: ``reader_id`` / ``reader_department`` are applied identically
        on both paths, so fusing them cannot disclose more than either path
        alone. The default is the anonymous reader, which withholds the
        identity-gated classifications.
        """
        semantic_results: list[OracleResult] = []
        if self._records_semantic_enabled and self._semantic_layer is not None:
            try:
                semantic_results = await self._query_records_semantic(
                    query_text, k=k,
                    reader_id=reader_id, reader_department=reader_department,
                )
            except Exception:
                logger.warning(
                    "AD-1138: semantic records retrieval failed; this query is "
                    "served by the keyword path alone",
                    exc_info=True,
                )
                semantic_results = []

        try:
            keyword_results = await self._query_records_keyword(
                query_text, k=k,
                reader_id=reader_id, reader_department=reader_department,
            )
        except Exception:
            if not semantic_results:
                raise
            logger.warning(
                "BF-684: keyword records retrieval failed; this query is served "
                "by the semantic path alone",
                exc_info=True,
            )
            keyword_results = []

        return _fuse_record_results(semantic_results, keyword_results, k=k)

    async def _query_records_keyword(
        self,
        query_text: str,
        *,
        k: int,
        reader_id: str = _RECORDS_ANONYMOUS_READER,
        reader_department: str = "",
    ) -> list[OracleResult]:
        raw = await self._records_store.search(
            query_text,
            scope=_RECORDS_QUERY_SCOPE,
            reader_id=reader_id,
            reader_department=reader_department,
        )
        results: list[OracleResult] = []
        for r in raw[:k]:
            score = min(r.get("score", 0) / 10.0, 1.0)
            results.append(OracleResult(
                source_tier="records",
                content=r.get("snippet", "") or r.get("content", ""),
                score=score,
                metadata={
                    "path": r.get("path", ""),
                    "frontmatter": r.get("frontmatter", {}),
                    CONTENT_CHARS_KEY: _body_chars(r.get(CONTENT_CHARS_KEY)),  # BF-1015 S2
                },
                provenance="[ship's records]",
            ))
        return results

    async def _query_records_semantic(
        self,
        query_text: str,
        *,
        k: int,
        reader_id: str = _RECORDS_ANONYMOUS_READER,
        reader_department: str = "",
    ) -> list[OracleResult]:
        """AD-1138: semantic retrieval over the records collection.

        ``records_scope`` matches the scope the keyword path has always used,
        so the set of admissible classifications is the same on both paths —
        semantic retrieval is not a way around ``RecordsStore.search``'s
        enforcement.

        BF-679: reader identity is now applied here too, and on the keyword
        path, from the same resolved pair. Tier 2 previously passed no reader,
        which handed every agent's ``private`` and out-of-department records to
        every other agent. An agent still sees its own records at any
        classification — the identity layer admits authorship — so closing the
        hole does not hide an agent's own department notebooks from it.
        """
        raw = await self._semantic_layer.search(
            query_text,
            types=["records"],
            limit=k,
            include_episodes=False,
            records_scope=_RECORDS_QUERY_SCOPE,
            reader_id=reader_id,
            reader_department=reader_department,
        )
        results: list[OracleResult] = []
        for r in raw[:k]:
            metadata = r.get("metadata") or {}
            score = float(r.get("score", 0.0) or 0.0)
            content = metadata.get("snippet", "") or (r.get("document", "") or "")
            # BF-1015 S2 (#1904): the reader's current access decision and the body's length. The index row holds
            # neither and may be stale, so a hit the reader may not read now (or whose record is gone) is not shown.
            shown, body_chars = await _semantic_hit_body(
                self._records_store, metadata.get("path", ""),
                reader_id=reader_id, reader_department=reader_department,
            )
            if not shown:
                continue
            results.append(OracleResult(
                source_tier="records",
                content=content,
                score=max(0.0, min(score, 1.0)),
                metadata={
                    "path": metadata.get("path", ""),
                    "frontmatter": _decode_record_frontmatter(
                        metadata.get("frontmatter_json", ""),
                    ),
                    CONTENT_CHARS_KEY: body_chars,
                },
                provenance="[ship's records]",
            ))
        return results

    async def _query_operational(self, query_text: str, *, k: int) -> list[OracleResult]:
        episodes = await self._knowledge_store.load_episodes(limit=k)
        query_words = set(query_text.lower().split())
        results: list[OracleResult] = []

        for ep in episodes:
            content = getattr(ep, "user_input", "") or ""
            reflection = getattr(ep, "reflection", "") or ""
            combined = f"{content} {reflection}".lower()
            matches = sum(1 for w in query_words if w in combined)
            if matches == 0:
                continue
            score = min(matches / 5.0, 1.0)
            results.append(OracleResult(
                source_tier="operational",
                content=content,
                score=score,
                metadata={"timestamp": getattr(ep, "timestamp", 0)},
                provenance="[operational state]",
            ))

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:k]

    async def _query_archive(
        self, query_text: str, *, k: int = 5,
    ) -> list[OracleResult]:
        """Query the Ship's Archive for cross-reset knowledge (AD-524).

        AD-1341 S2 (#1569): every result's content opens with its inheritance label (``inheritance_label``), so
        each renderer of an Oracle result, and every cap that keeps the head of the text, hands the agent the label
        before the archived knowledge. This is the one path from the archive to an agent (D2). The score and the
        provenance are unchanged (D7).
        """
        entries = await self._archive_store.search(query_text, limit=k)
        results: list[OracleResult] = []
        for entry in entries:
            age_days = max(1, (time.time() - entry.archived_at) / 86400)
            score = min(1.0, 1.0 / (1.0 + age_days * 0.01))
            label = inheritance_label(entry, current_timeline=self._current_timeline)

            results.append(OracleResult(
                source_tier="archive",
                content=f"{label}\n[{entry.category}] {entry.title}\n{entry.content}",
                score=score,
                metadata={
                    "archive_id": entry.id,
                    "timeline_id": entry.timeline_id,
                    "category": entry.category,
                    "author": entry.author_callsign or entry.author_agent_type,
                    "archived_at": entry.archived_at,
                    "generation": entry.generation,
                    "inherited": label != LABEL_THIS_CREW,
                },
                provenance=f"Archive/{entry.category} (timeline {entry.timeline_id[:8]}...)",
            ))
        return results

    async def _query_semantic(
        self,
        query_text: str,
        *,
        k: int,
        types: list[str] | None = None,
    ) -> list[OracleResult]:
        """AD-686: Query SemanticKnowledgeLayer (Tier 5).

        Delegates to the existing async `SemanticKnowledgeLayer.search()` and
        normalises each result dict into an `OracleResult` so the merged feed
        is uniform with the other tiers. When the layer is not attached
        (test/legacy bootstrap), returns `[]` and logs at debug.

        BF-675: episodes are excluded at the source (``include_episodes=False``).
        The layer recalls episodes globally, with no sovereign-shard filter, so
        surfacing them here labelled ``"semantic"`` bypassed the AD-607e shard
        policy entirely. Episode content reaches agents through Tier 1
        (``_query_episodic``), which is agent-scoped. Any episode-typed row that
        still arrives is relabelled ``"episodic"`` below so AD-607e can act on
        it — defence in depth for future paths that re-enable episodes.
        """
        layer = self._semantic_layer
        if layer is None:
            logger.debug("Oracle: Tier 5 (semantic) — no layer attached; returning []")
            return []

        raw = await layer.search(
            query_text, types=types, limit=k, include_episodes=False,
        )
        results: list[OracleResult] = []
        for r in raw:
            doc_type = r.get("type", "semantic")
            metadata = r.get("metadata") or {}
            # BF-675 DD-3: episode-derived rows carry sovereign provenance, and
            # "episodic" is the only tier label _apply_access_policy inspects.
            is_episode = doc_type == "episode" or metadata.get("type") == "episode"
            results.append(OracleResult(
                source_tier="episodic" if is_episode else "semantic",
                content=r.get("document", "") or "",
                score=float(r.get("score", 0.0) or 0.0),
                metadata={
                    "id": r.get("id", ""),
                    "type": doc_type,
                    **metadata,
                },
                provenance=(
                    "[episodic memory]" if is_episode else f"[semantic: {doc_type}]"
                ),
            ))
        return results

    async def _query_graph(
        self,
        query_text: str,
        *,
        k: int,
        requester_agent_id: str = "",
    ) -> list[OracleResult]:
        """AD-688: Query KnowledgeEdgeStorage (Tier 6).

        AD-692: When ``requester_agent_id`` is non-empty, the wrapper
        (``ClassificationGatedKnowledgeEdgeStore``) filters edges by
        clearance. Empty string preserves the Wave 38 behavior (no
        filtering) so legacy callers and tests stay green.

        Extracts candidate entity tokens from the query (v1: token-substring
        match, see ``_extract_entity_tokens``), looks up direct edges via
        ``find_edges(source_id=token)`` and ``find_edges(target_id=token)``
        (1-hop, hop_proximity=1.0), and traverses one extra hop from each
        direct match (2-hop, hop_proximity=0.6). Edges are deduped by
        ``edge.id`` keeping the highest-scoring instance.

        Score = edge.weight × edge.confidence × hop_proximity.

        When the graph is not attached (test/legacy bootstrap), returns
        ``[]`` and logs at debug — mirrors the AD-686 Tier-5 unattached
        path.
        """
        graph = self._knowledge_graph
        if graph is None:
            logger.debug("Oracle: Tier 6 (graph) — no graph attached; returning []")
            return []

        tokens = _extract_entity_tokens(query_text)
        if not tokens:
            logger.debug("Oracle graph: no tokens from: %s", query_text[:80])
            return []

        # BF-264: Expand callsign tokens → agent_type equivalents.
        # Graph edges use agent_type as identifiers (e.g., "scout"), but user
        # queries use callsigns (e.g., "Wesley"). Resolve via CallsignRegistry
        # so "Who does Wesley report to?" matches edges keyed by "scout".
        reg = self._callsign_registry
        if reg is not None:
            expanded: list[str] = []
            seen = set(tokens)
            for token in tokens:
                expanded.append(token)
                # callsign → agent_type  (e.g., "wesley" → "scout")
                agent_type = getattr(reg, '_callsign_to_type', {}).get(token, "")
                if agent_type and agent_type not in seen:
                    expanded.append(agent_type)
                    seen.add(agent_type)
                # agent_type → callsign  (e.g., "scout" → "wesley")
                callsign = getattr(reg, '_type_to_callsign', {}).get(token, "")
                if callsign:
                    cs_lower = callsign.lower()
                    if cs_lower not in seen:
                        expanded.append(cs_lower)
                        seen.add(cs_lower)
            tokens = expanded

        logger.debug("Oracle graph: tokens=%s for query=%s", tokens, query_text[:60])

        # edge.id -> (best_score, edge, hop_proximity, source_token, source_dir)
        scored: dict[str, tuple[float, Any, float, str, str]] = {}

        for token in tokens:
            # Direct: source_id matches
            try:
                src_hits = await self._graph_find_edges(
                    graph, source_id=token, limit=_GRAPH_DIRECT_LIMIT,
                    requester_agent_id=requester_agent_id,
                )
            except Exception:
                logger.debug("Oracle Tier 6: find_edges(source_id=%r) failed", token, exc_info=True)
                src_hits = []
            for edge in src_hits:
                _record_graph_hit(scored, edge, _GRAPH_HOP_PROXIMITY_DIRECT, token, "source")

            # Direct: target_id matches
            try:
                tgt_hits = await self._graph_find_edges(
                    graph, target_id=token, limit=_GRAPH_DIRECT_LIMIT,
                    requester_agent_id=requester_agent_id,
                )
            except Exception:
                logger.debug("Oracle Tier 6: find_edges(target_id=%r) failed", token, exc_info=True)
                tgt_hits = []
            for edge in tgt_hits:
                _record_graph_hit(scored, edge, _GRAPH_HOP_PROXIMITY_DIRECT, token, "target")

            # 2-hop: traverse one extra step from each direct match's target
            for edge in (*src_hits, *tgt_hits):
                try:
                    paths = await self._graph_traverse(
                        graph,
                        source_type=edge.target_type,
                        source_id=edge.target_id,
                        max_hops=1,
                        requester_agent_id=requester_agent_id,
                    )
                except Exception:
                    logger.debug(
                        "Oracle Tier 6: traverse(source_id=%r) failed",
                        edge.target_id, exc_info=True,
                    )
                    continue
                for path in paths[:_GRAPH_TRAVERSE_LIMIT]:
                    for hop_edge in path:
                        if hop_edge.id == edge.id:
                            continue  # don't double-count the seed edge
                        _record_graph_hit(
                            scored, hop_edge,
                            _GRAPH_HOP_PROXIMITY_TWO_HOP, token, "traverse",
                        )

        if not scored:
            logger.debug("Oracle graph: 0 edges for tokens=%s", tokens)
            return []

        logger.debug("Oracle graph: %d edges for tokens=%s", len(scored), tokens)

        results: list[OracleResult] = []
        for edge_id, (score, edge, hop_prox, source_token, source_dir) in scored.items():
            # BF-265: Format graph relationships as natural language so LLMs
            # can connect them to conversational queries.  Fall back to
            # machine-readable triple notation when no natural phrasing exists.
            content = self._format_graph_content(edge, reg)

            results.append(OracleResult(
                source_tier="graph",
                content=content,
                score=score,
                metadata={
                    "edge_id": edge_id,
                    "relation": edge.relation.value,
                    "source_type": edge.source_type.value,
                    "source_id": edge.source_id,
                    "target_type": edge.target_type.value,
                    "target_id": edge.target_id,
                    "weight": edge.weight,
                    "confidence": edge.confidence,
                    "hop_proximity": hop_prox,
                    "matched_token": source_token,
                    "matched_direction": source_dir,
                },
                provenance="[knowledge graph]",
            ))

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:k]

    @staticmethod
    def _format_graph_content(edge: Any, callsign_registry: Any) -> str:
        """BF-265: Format a graph edge as natural language.

        Translates ``agent:scout --[reports_to]--> agent:architect`` into
        ``Wesley (scout) reports to Meridian (architect)`` so the LLM can
        connect structured graph triples to conversational questions like
        "Who does Wesley report to?".
        """
        reg = callsign_registry

        def _label(entity_type: str, entity_id: str) -> str:
            """Return 'Callsign (type)' if available, else 'type:id'."""
            if reg is not None and entity_type == "agent":
                cs = getattr(reg, '_type_to_callsign', {}).get(entity_id, "")
                if cs:
                    return f"{cs} ({entity_id})"
            return f"{entity_type}:{entity_id}"

        src = _label(edge.source_type.value, edge.source_id)
        tgt = _label(edge.target_type.value, edge.target_id)
        rel = edge.relation.value

        # Natural-language phrasing for common relations
        _NL = {
            "reports_to": f"FACT: {src} reports to {tgt}",
            "member_of": f"FACT: {src} is a member of {tgt}",
            "commands": f"FACT: {src} commands {tgt}",
            "competent_in": f"FACT: {src} is competent in {tgt}",
            "trusts": f"FACT: {src} trusts {tgt}",
            "collaborates_with": f"FACT: {src} collaborates with {tgt}",
            "mentors": f"FACT: {src} mentors {tgt}",
            "assigned_to": f"FACT: {src} is assigned to {tgt}",
        }
        return _NL.get(rel, f"FACT: {src} --[{rel}]--> {tgt}")

    async def _graph_find_edges(
        self,
        graph: Any,
        *,
        source_id: str | None = None,
        target_id: str | None = None,
        limit: int,
        requester_agent_id: str,
    ) -> list[Any]:
        """AD-692: Pass ``requester_agent_id`` only when the underlying
        store accepts it (the AD-692 wrapper does; the bare AD-687 store
        does not). Keeps Tier 6 compatible with both."""
        kwargs: dict[str, Any] = {"limit": limit}
        if source_id is not None:
            kwargs["source_id"] = source_id
        if target_id is not None:
            kwargs["target_id"] = target_id
        if requester_agent_id:
            kwargs["requester_agent_id"] = requester_agent_id
            try:
                return await graph.find_edges(**kwargs)
            except TypeError:
                kwargs.pop("requester_agent_id", None)
        return await graph.find_edges(**kwargs)

    async def _graph_traverse(
        self,
        graph: Any,
        *,
        source_type: Any,
        source_id: str,
        max_hops: int,
        requester_agent_id: str,
    ) -> list[list[Any]]:
        """AD-692: Mirror of ``_graph_find_edges`` for ``traverse``."""
        kwargs: dict[str, Any] = {
            "source_type": source_type,
            "source_id": source_id,
            "max_hops": max_hops,
        }
        if requester_agent_id:
            kwargs["requester_agent_id"] = requester_agent_id
            try:
                return await graph.traverse(**kwargs)
            except TypeError:
                kwargs.pop("requester_agent_id", None)
        return await graph.traverse(**kwargs)

    async def _expand_via_graph(
        self,
        merged_results: list[OracleResult],
        *,
        top_k: int = 5,
    ) -> list[OracleResult]:
        """AD-688: 1-hop graph enrichment on the top-K merged tier results.

        For each parent in the top-K (by score), extracts candidate tokens
        from ``parent.content`` via ``_extract_entity_tokens``, fetches up to
        ``_GRAPH_EXPANSION_PER_PARENT`` neighbor edges via
        ``find_edges(source_id=token)``, and emits an OracleResult per
        neighbor. Skips parents whose ``source_tier == "graph"``.
        """
        graph = self._knowledge_graph
        if graph is None or top_k <= 0 or not merged_results:
            return []

        ordered = sorted(merged_results, key=lambda r: r.score, reverse=True)
        parents = [p for p in ordered if p.source_tier != "graph"][:top_k]
        if not parents:
            return []

        seen_edges: set[str] = set()
        expansion: list[OracleResult] = []

        for parent in parents:
            # AD-1341 S2 (A2): an archive parent's tokens come from its text, not from its label's words.
            tokens = _extract_entity_tokens(_expansion_text(parent))
            if not tokens:
                continue
            per_parent_emitted = 0
            for token in tokens:
                if per_parent_emitted >= _GRAPH_EXPANSION_PER_PARENT:
                    break
                try:
                    edges = await graph.find_edges(
                        source_id=token, limit=_GRAPH_EXPANSION_PER_PARENT,
                    )
                except Exception:
                    logger.debug(
                        "Oracle expansion: find_edges(source_id=%r) failed",
                        token, exc_info=True,
                    )
                    continue
                for edge in edges:
                    if per_parent_emitted >= _GRAPH_EXPANSION_PER_PARENT:
                        break
                    if edge.id in seen_edges:
                        continue
                    seen_edges.add(edge.id)
                    score = (
                        parent.score
                        * _GRAPH_EXPANSION_DISCOUNT
                        * edge.weight
                        * edge.confidence
                    )
                    content = (
                        f"{edge.source_type.value}:{edge.source_id} "
                        f"--[{edge.relation.value}]--> "
                        f"{edge.target_type.value}:{edge.target_id}"
                    )
                    expansion.append(OracleResult(
                        source_tier="graph",
                        content=content,
                        score=score,
                        metadata={
                            "edge_id": edge.id,
                            "relation": edge.relation.value,
                            "source_type": edge.source_type.value,
                            "source_id": edge.source_id,
                            "target_type": edge.target_type.value,
                            "target_id": edge.target_id,
                            "weight": edge.weight,
                            "confidence": edge.confidence,
                            "expansion_source": parent.provenance,
                            "expansion_parent_tier": parent.source_tier,
                            "matched_token": token,
                        },
                        provenance=f"[graph expansion: {parent.provenance}]",
                    ))
                    per_parent_emitted += 1
        return expansion

    async def _query_health(
        self,
        query_text: str,
        *,
        k: int,
    ) -> list[OracleResult]:
        """AD-695: Tier 7 — runtime telemetry as queryable OracleResults.

        Reads the same surfaces the ObservabilityBridge collects (pool stats,
        attention queue, degradation status), plus an optional vitals_summary
        if observability_bridge is wired. Each metric becomes one OracleResult
        with score = simple keyword overlap against query_text. Returns at
        most ``k`` results, sorted by score desc.
        """
        provider = self._health_provider
        if provider is None:
            logger.debug("Oracle: Tier 7 (health) — no health_provider attached; returning []")
            return []

        query_tokens = {
            tok for tok in query_text.lower().replace("_", " ").split() if len(tok) >= 3
        }

        def _score(content: str) -> float:
            if not query_tokens:
                return 0.5  # uniform when query has no scoreable tokens
            content_tokens = {
                tok for tok in content.lower().replace("_", " ").split() if len(tok) >= 3
            }
            if not content_tokens:
                return 0.0
            overlap = len(query_tokens & content_tokens)
            return overlap / max(1, len(query_tokens))

        results: list[OracleResult] = []

        # Pool stats
        spawner = getattr(provider, "spawner", None)
        pools = getattr(spawner, "pools", None) if spawner is not None else None
        if isinstance(pools, dict):
            for name, pool in pools.items():
                current = getattr(pool, "current_size", 0) or 0
                target = getattr(pool, "target_size", 0) or 0
                content = (
                    f"pool {name} size={current}/{target}"
                )
                score = _score(content)
                if score > 0.0 or not query_tokens:
                    results.append(OracleResult(
                        source_tier="health",
                        content=content,
                        score=score,
                        metadata={"metric": "pool", "pool": str(name),
                                  "current_size": int(current),
                                  "target_size": int(target)},
                        provenance="[health: pool]",
                    ))

        # Attention queue
        attn = getattr(provider, "attention", None)
        if attn is not None:
            depth = int(getattr(attn, "queue_size", 0) or 0)
            content = f"attention queue depth={depth}"
            score = _score(content)
            if score > 0.0 or not query_tokens:
                results.append(OracleResult(
                    source_tier="health",
                    content=content,
                    score=score,
                    metadata={"metric": "attention", "queue_depth": depth},
                    provenance="[health: attention]",
                ))

        # Degradation
        dm = getattr(provider, "degradation_manager", None)
        if dm is not None:
            try:
                status = dm.status()
            except Exception:
                status = None
            if status is not None:
                level = getattr(getattr(status, "stress_level", None), "value", "unknown")
                shed = list(getattr(status, "shed_services", []) or [])
                content = (
                    f"degradation stress_level={level} shed_services={len(shed)}"
                )
                score = _score(content)
                if score > 0.0 or not query_tokens:
                    results.append(OracleResult(
                        source_tier="health",
                        content=content,
                        score=score,
                        metadata={"metric": "degradation",
                                  "stress_level": str(level),
                                  "shed_count": len(shed)},
                        provenance="[health: degradation]",
                    ))

        # Vitals (optional, via observability_bridge.take_snapshot)
        bridge = getattr(provider, "observability_bridge", None)
        if bridge is not None:
            try:
                snap = await bridge.take_snapshot()
            except Exception:
                snap = None
            vitals = dict(getattr(snap, "vitals_summary", {}) or {}) if snap else {}
            if vitals:
                content = "vitals " + " ".join(
                    f"{k_}={v_}" for k_, v_ in vitals.items()
                )
                score = _score(content)
                if score > 0.0 or not query_tokens:
                    results.append(OracleResult(
                        source_tier="health",
                        content=content,
                        score=score,
                        metadata={"metric": "vitals", **vitals},
                        provenance="[health: vitals]",
                    ))

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:k]
