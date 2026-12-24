"""Ship's Records — Git-backed instance knowledge store (AD-434)."""

import asyncio
import fnmatch
import hashlib
import logging
import math
import os
import re
import subprocess
import threading
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from probos.cognitive.provenance import record_write_time
from probos.execution.command_env import trusted_command_env
from probos.utils.frontmatter import dump_frontmatter, load_frontmatter, split_frontmatter
from probos.utils.loop_yield import LoopYield  # BF-932

logger = logging.getLogger(__name__)

# BF-957: how many distinct git errors one store remembers so that each is logged once; past this the oldest is dropped.
_GIT_WARNED_MAX = 32
# BF-957: the git verbs that take the index lock. A zero exit of one forgets every remembered error.
_GIT_INDEX_VERBS = frozenset({"add", "commit"})
# BF-957: a commit with nothing staged exits non-zero and says so on stdout; it is not an error.
_GIT_NOTHING_STAGED = ("nothing to commit", "nothing added to commit")


def _git_error_line(stderr: str, stdout: str) -> str:
    """BF-957: the first non-empty line a failed git command printed. Two failures with the same line are one error."""
    for text in (stderr, stdout):
        for line in text.splitlines():
            if line.strip():
                return line.strip()[:300]
    return "(no output)"


# Directory structure per AD-434 design
_SUBDIRS = (
    "captains-log",
    "notebooks",
    "reports",
    "duty-logs",
    "operations",
    "manuals",
    "bills",          # AD-618a: Standard Operating Procedures (raw YAML, not markdown)
    "consultations",  # AD-594a: Session-scoped consultation workspaces (raw files; per-workspace subdirs)
    "_archived",
)

# AD-1140: frontmatter keys ``write_entry`` owns. A caller supplying one of
# these through ``extra_frontmatter`` is rejected rather than silently dropped —
# dropping would let the caller believe it stamped provenance that is not there.
_RESERVED_FRONTMATTER_KEYS = frozenset({
    "author",
    "classification",
    "status",
    "created",
    "updated",
    "revision",
    "department",
    "topic",
    "tags",
    "metrics",
})

# Classification hierarchy (higher index = broader access)
_CLASSIFICATION_LEVELS = {
    "private": 0,
    "department": 1,
    "ship": 2,
    "fleet": 3,
}

# AD-1157: the default classification for an agent notebook entry.
#
# The authority for this value is the records ontology — ``config/ontology/
# records.yaml``, document class ``notebook``, ``classification_default:
# private``, with the stated rule "Private by default — agent can explicitly
# publish entries". The code shipped ``department`` instead and the divergence
# went unnoticed for the life of the corpus: 2,453 of 2,453 notebook entries on
# the reference vessel were written at ``department``, none at ``private`` and
# none at ``ship``, because the ``[NOTEBOOK]`` action tag had no syntax for the
# choice and neither proactive write site passed one. The default was therefore
# the only classification any notebook could ever receive.
#
# Named rather than inlined so the ontology and the code have a single
# comparison point, and guarded by a test that parses ``records.yaml`` and
# asserts the two still agree — a silent redefinition here is the exact defect
# this constant exists to close, so a comment alone would be the same
# unenforced promise that produced it.
NOTEBOOK_DEFAULT_CLASSIFICATION = "private"

# BF-679: classifications whose visibility depends on *who is reading* rather
# than on the scope level alone. Mirrors the gate in :meth:`RecordsStore.read_entry`.
# Owned here (the store defines the rule); ``knowledge.semantic`` imports it so
# the ChromaDB filter and this predicate cannot drift apart.
_IDENTITY_GATED_CLASSIFICATIONS = frozenset({"private", "department"})

# BF-679: the one reader id with unrestricted read access (``read_entry``'s rule).
_UNRESTRICTED_READER = "captain"

#: BF-940 slice 4 (L19): the key an entry of ``RecordsStore.list_entries`` carries, set to ``True`` and only then, for a document whose
#: frontmatter did not load, so that a caller which acts on the document (the semantic backfill) can tell that it reads as ``{}``
#: because YAML refused its frontmatter and not because it holds none. Owned here; ``knowledge.semantic`` imports it, as it imports
#: ``_UNRESTRICTED_READER``.
FRONTMATTER_UNPARSED_KEY = "frontmatter_unparsed"


def effective_classification(value: object) -> str:
    """BF-966 (#1797): the classification the access rules apply to a stored ``value``. Never raises.

    ``value`` itself when it is exactly one of the four labels of ``_CLASSIFICATION_LEVELS`` (a ``str``, compared as
    written: no case-folding, no stripping); ``"private"`` for anything else (a misspelling, a case variant, a list, a
    mapping, a number, a bool, ``None``), as ``security.classification`` reads an unknown source label as the most
    restrictive. The caller applies its own default for a missing key first (``frontmatter.get("classification",
    "ship")``). ``knowledge.semantic`` imports it, so the index and the keyword readers apply one rule.
    """
    if type(value) is str and value in _CLASSIFICATION_LEVELS:
        return value
    return "private"


def _author_identity(value: object) -> str | None:
    """BF-969 (#1800): the reader id a record's ``author`` value admits. The value when it is a non-empty ``str``;
    otherwise ``None``, which equals no reader id (the anonymous ``""`` included), as :func:`_unparsed_gate`'s ``None``
    author does. Never raises."""
    if type(value) is str and value:
        return value
    return None


def _unparsed_gate(rel_path: str) -> dict[str, Any]:
    """BF-940 slice 4 (L19): the frontmatter the access rules read for a document whose own did not load.

    Its classification and its author are unknown, so it is private, and its author is nobody, except under
    ``notebooks/<callsign>/``, where the notebook's owner is the author. ``None`` equals no reader id (the anonymous ``""``
    included), so only the owner is its author; the Captain and a reader that named no identity pass the rules as they do for any
    private document (:func:`record_is_readable`, :meth:`RecordsStore.read_entry`). ``rel_path`` is the path the document resolves
    to in the repository, as ``read_entry`` resolves it, so a contained link takes its target's owner; BF-970 A2 (round 1 F1): the
    search names it so too (:func:`_resolved_rel_path`), not by the lexical path of its walk.
    """
    parts = rel_path.split("/")
    owner = parts[1] if len(parts) >= 3 and parts[0] == "notebooks" else None
    return {"classification": "private", "author": owner}


def record_is_readable(
    frontmatter: dict[str, Any],
    *,
    scope: str = "ship",
    reader_id: str | None = None,
    reader_department: str = "",
) -> bool:
    """BF-679: may this record be read at ``scope`` by this reader?

    The single source of truth for records admissibility on the *keyword*
    retrieval path. :func:`probos.knowledge.semantic.build_records_scope_filter`
    is its declarative twin — the same rule expressed as a ChromaDB ``where``
    clause so the semantic path enforces it at query time rather than by
    post-filtering. Both are exercised against each other by the BF-679 parity
    tests; change one and you must change the other.

    Two layers compose:

    * **Scope level** (always applied) — a record is admissible when
      ``level(classification) <= level(scope)``. BF-966 (#1797): a record
      classification that is not exactly one of the four labels (of any type)
      reads as ``private`` (:func:`effective_classification`), so it is
      identity-gated too; a missing one is ``ship``. An unrecognised ``scope``
      is level ``2``.
    * **Reader identity** — mirrors :meth:`RecordsStore.read_entry`:
      ``private`` needs authorship, ``department`` needs a matching department
      or authorship. Strictly stricter than the scope level, never looser.

    ``reader_id`` is deliberately tri-state, because "no reader was supplied"
    and "an anonymous reader asked" are different questions:

    * ``None`` — **identity not specified**. Scope level only; the pre-BF-679
      behaviour.
    * ``""`` — **anonymous reader**. The identity layer runs with an empty
      author, so identity-gated classifications are withheld. This is the
      fail-closed state the Oracle uses for a caller it cannot identify.
      BF-969 (#1800): an author that is empty or not a ``str`` is nobody
      (:func:`_author_identity`), so ``""`` is never a record's author.
    * ``"captain"`` — unrestricted, per ``read_entry``.
    * anything else — an author/department identity, matched against the
      record's ``author`` / ``department`` frontmatter.

    One deliberate departure from ``read_entry``: a ``department`` record that
    carries **no** ``department`` frontmatter is readable only by its author,
    not by every reader who also has no department. ``read_entry`` compares
    ``reader_department != doc_dept`` and so admits the empty-matches-empty
    case; ``build_records_scope_filter`` omits the department clause entirely
    when the reader has no department. Parity between the two Oracle retrieval
    paths is the BF-679 requirement, and of the two behaviours the closed one
    is the safe one to converge on.
    """
    # BF-966 (#1797): a classification that is not exactly one of the four labels
    # (a misspelling, a case variant, a list, a number, null) is read as private,
    # so it is identity-gated; a missing one is ship. The helper never raises, so
    # an unhashable value cannot end the scan.
    doc_class = effective_classification(frontmatter.get("classification", "ship"))
    if _CLASSIFICATION_LEVELS[doc_class] > _CLASSIFICATION_LEVELS.get(scope, 2):
        return False

    if reader_id is None or reader_id == _UNRESTRICTED_READER:
        return True
    if doc_class not in _IDENTITY_GATED_CLASSIFICATIONS:
        return True

    # BF-969 (#1800): an empty or non-str author is nobody, so it admits no reader, "" included.
    doc_author = _author_identity(frontmatter.get("author"))
    if reader_id == doc_author:
        return True
    if doc_class == "department":
        return bool(reader_department) and reader_department == frontmatter.get(
            "department", "",
        )
    return False


#: AD-1302 S1: the states of ``RecordsStore.current_revision``.
REVISION_PRESENT = "present"
REVISION_MISSING = "missing"
REVISION_WITHHELD = "withheld"
REVISION_UNREADABLE = "unreadable"
REVISION_OVER_BUDGET = "over_budget"
_MAX_RECORD_REVISION = 2**31 - 1  # the bound probos.knowledge.provo applies


@dataclass(frozen=True, slots=True)
class RecordRevision:
    """AD-1302 S1: a record's current revision for one reader. Only ``present`` carries a revision and a time."""

    state: str
    revision: int | None = None
    updated: str = ""


@dataclass(slots=True)
class RevisionBudget:
    """AD-1302 S1: what a run of ``current_revision`` calls may still read and parse on its caller's thread.

    ``file_chars`` bounds the text read, ``block_chars`` the frontmatter, and ``events`` its YAML events, which the time of
    a parse follows. What was spent stays spent, so the whole run is bounded and not only each record.
    """

    file_chars: int = 250_000
    block_chars: int = 16_000
    events: int = 600

    @property
    def spent(self) -> bool:
        """Whether nothing more may be read."""
        return min(self.file_chars, self.block_chars, self.events) <= 0

    def admits(self, raw: str) -> bool:
        """Charge ``raw`` and say whether its frontmatter may be loaded.

        The event stream is read lazily and stops at the budget. A merge key (``<<``) is refused: what it expands to is
        not bounded by its events.
        """
        block, _ = split_frontmatter(raw)
        self.file_chars -= len(raw)
        self.block_chars -= len(block or "")
        if min(self.file_chars, self.block_chars) < 0:
            return False
        try:
            for event in yaml.parse(block or "", Loader=yaml.SafeLoader):
                self.events -= 1
                if self.events < 0 or getattr(event, "value", None) == "<<":
                    return False
        except yaml.YAMLError:
            return True  # the load meets the same refusal and reads it as such
        return True


def parse_record_revision(frontmatter: dict[str, Any]) -> int | None:
    """AD-1302 S1: the store's revision rule: absent means 1; a bool, a non-int or an out-of-range value is unknown."""
    value = frontmatter.get("revision", 1)
    if type(value) is not int or not 1 <= value <= _MAX_RECORD_REVISION:
        return None
    return value


def record_updated_text(value: Any) -> str:
    """AD-1302 S1: ``updated`` as text. A timestamp YAML loaded gives what the semantic index's sidecar holds for it
    (``json.dumps(..., default=str)``), so the two readings of one record compare equal. "" for anything else."""
    if type(value) is str:
        return value
    if isinstance(value, date):
        return str(value)  # as the index sidecar writes it
    return ""


def _jaccard_similarity(text_a: str, text_b: str) -> float:
    """Word-level Jaccard similarity between two texts."""
    words_a = set(text_a.lower().split())
    words_b = set(text_b.lower().split())
    if not words_a or not words_b:
        return 0.0
    intersection = words_a & words_b
    union = words_a | words_b
    return len(intersection) / len(union)


# BF-952: the keyword axis of Ship's Records search (``RecordsStore.search``).
#
# The base scored a record by the fraction of query words found as substrings of the raw file,
# YAML keys included, and broke ties by path: ``i`` matched "ship", ``status`` matched every
# record, and a conversational question matched the whole repository at one score, so the paths
# that sort first won. A record is now matched on whole words of its body and of the frontmatter
# values in ``_SEARCH_FIELD_WEIGHTS``, and ranked by term rarity: BM25 with field weights, the
# shape BF-625 uses in ``cognitive/transcript_grounding.py``.
_SEARCH_TOKEN_RE = re.compile(r"\w+(?:[-.]\w+)*")
_SEARCH_PART_RE = re.compile(r"\w+")
_SEARCH_STOPWORDS: frozenset[str] = frozenset(
    (
        "a about above after again against all also am an and any are as at be because been before being "
        "below between both but by can could did do does doing down during each few for from further had has "
        "have having he her here hers herself him himself his how i if in into is it its itself just me may "
        "might more most must my myself no nor not now of off on once only or other our ours ourselves out "
        "over own same shall she should so some such than that the their theirs them themselves then there "
        "these they this those through to too under until up us very was we were what when where which while "
        "who whom why will with would you your yours yourself yourselves "
        # what the tokeniser leaves of a contraction: I'd, we'll, I'm, they're, it's, don't, I've
        "d ll m re s t ve"
    ).split()
)
#: Frontmatter fields whose *values* are scored, each weighted against one body occurrence (1.0).
#: Keys, ``classification``, ``status``, the timestamps and ``revision`` are never scored.
#: ``department`` is here because the self-monitoring pull searches by department name.
_SEARCH_FIELD_WEIGHTS: dict[str, float] = {
    "title": 3.0,
    "topic": 3.0,
    "tags": 3.0,
    "department": 2.0,
    "author": 2.0,
}
_SEARCH_BM25_K1 = 1.5
_SEARCH_BM25_B = 0.75
_SEARCH_LIMIT = 20
#: BF-1015 S2 (#1904): a search result's snippet is the first SEARCH_SNIPPET_CHARS characters of its record's body
#: (the keyword search here; the semantic index in knowledge/semantic.py uses the same width). CONTENT_CHARS_KEY
#: holds the body's whole length, so a reader of the result can say when the snippet is a cut.
SEARCH_SNIPPET_CHARS = 200
CONTENT_CHARS_KEY = "content_chars"


def snippet_cut_text(shown: object, total: object) -> str:
    """BF-1015 S2 (#1904): how much of a record a shown snippet is, or ``""`` when it is the whole body.

    ``total`` is the body's length as the search counted it: an int of 0 or more; anything else (None, a bool)
    is unknown. A known total longer than the snippet gives ``"200 of 1,251 characters"``. An unknown total with
    a snippet of exactly SEARCH_SNIPPET_CHARS characters, the width a cut leaves, gives
    ``"the first 200 characters; the record may be longer"``. Every other case is not a cut and gives ``""``.
    """
    if type(shown) is not str:
        return ""
    count = len(shown)
    if type(total) is int and total >= 0:
        return f"{count:,} of {total:,} characters" if total > count else ""
    if count == SEARCH_SNIPPET_CHARS:
        return f"the first {count:,} characters; the record may be longer"
    return ""
#: BF-952: the search loads frontmatter with libyaml when it is installed (it parses every record on
#: each call, and PyYAML's pure-Python scanner was about a third of that cost). Every other reader
#: loads as the base did, with ``yaml.SafeLoader`` (A5, round 5). BF-970 (#1801): every reader loads through
#: :func:`probos.utils.frontmatter.load_frontmatter`, which reads a block holding ``FRONTMATTER_DEPTH_LIMIT`` (64)
#: collections open at once or more as unparsed, with either loader; the search reads with PyYAML a block libyaml
#: cannot build or reads as nothing (A4). This replaces A5's separate search limit of 100.
_RECORDS_YAML_LOADER: Any = yaml.CSafeLoader if getattr(yaml, "__with_libyaml__", False) else yaml.SafeLoader

# BF-932 (#1670): a default-mode listing gives the event loop a turn every this many files (a count, not a time).
_LIST_FILES_PER_YIELD = 16


def _search_query_terms(query: str) -> list[str]:
    """BF-952: the distinct compound tokens of ``query``, in order, without stopwords.

    A query made only of stopwords keeps them all rather than finding nothing.
    """
    terms = list(dict.fromkeys(match.group() for match in _SEARCH_TOKEN_RE.finditer(query.lower())))
    kept = [term for term in terms if term not in _SEARCH_STOPWORDS]
    return kept or terms


def _search_field_text(value: Any) -> str:
    """BF-952: a frontmatter value as the text to score: a string, a number, or the strings and numbers of a list.

    A boolean is not text, alone or in a list (A1, finding 2).
    """
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and type(value) is not bool:
        return str(value)
    if isinstance(value, (list, tuple)):
        return " ".join(
            str(item) for item in value
            if isinstance(item, (str, int, float)) and type(item) is not bool
        )
    return ""


def _load_document(raw: str) -> tuple[Any, str, bool]:
    """BF-970 (#1801): a document as every reader but the search's first pass reads it: ``(frontmatter, body, unparsed)``.

    The framing every reader shares (:func:`probos.utils.frontmatter.split_frontmatter`) and the one load
    (:func:`probos.utils.frontmatter.load_frontmatter` with ``yaml.SafeLoader``: ``yaml.safe_load``'s reading below the
    nesting limit). A document with no frontmatter block (no opener, or no closing line: L18) is ``({}, raw, False)``. A block
    YAML refuses, or one holding ``FRONTMATTER_DEPTH_LIMIT`` collections open at once or more, is ``({}, body, True)``, and the
    access rules read :func:`_unparsed_gate` for it. BF-940 A1 is gone: the base's cut of the text is never read in the block's
    place. A constructor's error (``updated: 2026-13-05``) propagates, as from ``yaml.safe_load``.
    """
    block, rest = split_frontmatter(raw)
    if block is None:  # no frontmatter block (L18): there is none to refuse
        return {}, raw, False
    frontmatter, unparsed = load_frontmatter(block)
    return frontmatter, rest.strip(), unparsed


def _search_read_frontmatter(block: str) -> tuple[Any, bool]:
    """BF-952 A4, A5; BF-970 (#1801): a frontmatter block as the search's first pass reads it: ``(frontmatter, unparsed)``.

    With libyaml installed, libyaml's reading (:func:`probos.utils.frontmatter.load_frontmatter` with ``_RECORDS_YAML_LOADER``)
    stands where it holds something: RK8's one admitted difference (BF-940 slice 4, L11). A block libyaml cannot build, for any
    reason (A4), reads as nothing, or holds ``FRONTMATTER_DEPTH_LIMIT`` collections open at once or more is read as ``read_entry``
    reads it: PyYAML's value, ``({}, True)`` for a block it refuses or one that deep, or its constructor's error (A6).
    """
    if _RECORDS_YAML_LOADER is not yaml.SafeLoader:
        try:
            frontmatter, _ = load_frontmatter(block, _RECORDS_YAML_LOADER)
        except Exception:  # A4: libyaml cannot build the block, for any reason, so PyYAML's reading decides
            frontmatter = None
        if frontmatter:
            return frontmatter, False
    return load_frontmatter(block)


def _search_read_document(raw: str) -> tuple[Any, str, str | None, bool]:
    """BF-952 A5; BF-970 (#1801): a document as the search's first pass reads it: ``(frontmatter, body, block, unparsed)``.

    The framing every reader shares (BF-940: :func:`probos.utils.frontmatter.split_frontmatter`) and the search's load
    (:func:`_search_read_frontmatter`). The block (``None`` for a document with no frontmatter) lets the search check a record
    it would return against ``read_entry``'s reading (:func:`_base_reading_admits`). ``unparsed`` is True where the reading is
    ``{}`` because YAML refused the block or it nests too deep; the walk then applies :func:`_unparsed_gate`. BF-940 A1 is gone:
    the base's cut of the text is never read in the block's place.
    """
    block, rest = split_frontmatter(raw)
    if block is None:
        return {}, raw, None, False
    frontmatter, unparsed = _search_read_frontmatter(block)
    return frontmatter, rest.strip(), block, unparsed


def _base_reading_admits(
    block: str, *, scope: str, reader_id: str | None, reader_department: str, path: str | None,
) -> bool:
    """BF-952 A5: whether ``read_entry``'s reading of a frontmatter block admits this reader at ``scope``.

    That reading is :func:`probos.utils.frontmatter.load_frontmatter` with ``yaml.SafeLoader``, ``read_entry``'s and the
    semantic index's. The search returns a record only where it admits the reader too, so no difference between libyaml's
    reading and PyYAML's, known (RK8) or not, can show a reader a record ``read_entry`` withholds (RK15; BF-679). BF-940 slice 4
    (L19), BF-970 (#1801): where the block is unparsed (YAML refuses it, or it holds ``FRONTMATTER_DEPTH_LIMIT`` collections open
    at once or more) the rules read the document's stand-in (:func:`_unparsed_gate` of ``path``, the path the document resolves
    to in the repository), as ``read_entry`` does. BF-940 A1 is gone: the base's cut is never read. BF-970 A2 (round 1 F1): a
    ``path`` of ``None`` (the search could not resolve it) names no owner, so an unparsed block is withheld (fail closed); a
    parsed one does not read ``path``.
    """
    try:
        frontmatter, unparsed = load_frontmatter(block)  # read_entry's reading (yaml.SafeLoader)
    except Exception:  # A5: read_entry raises on this block (a constructor error)
        logger.debug("BF-952: withholding a record the base's reading cannot build", exc_info=True)
        return False  # A5: the search withholds what read_entry raises on
    if unparsed:  # BF-940 slice 4 (L19), BF-970: the same document read_entry withholds
        if path is None:  # BF-970 A2 (round 1 F1): no owner can be named, so the document is withheld (fail closed)
            return False
        frontmatter = _unparsed_gate(path)
    return type(frontmatter) is dict and record_is_readable(
        frontmatter, scope=scope, reader_id=reader_id, reader_department=reader_department,
    )


def _search_record_counts(
    frontmatter: dict[str, Any], body: str, terms: list[str],
) -> tuple[dict[str, float], int]:
    """BF-952: each query term's weighted count in a record, and the record's length in words.

    A body occurrence counts 1 and a field of ``_SEARCH_FIELD_WEIGHTS`` its weight. A plain
    term counts each word (``\\w+``) equal to it, so ``952`` is found inside ``bf-952``; a term
    holding ``-`` or ``.`` counts each whole compound equal to it. The length counts words,
    whatever their weight. A record whose scored text holds no term even as a substring is
    only measured: a term counted as a word is always such a substring, so nothing is lost.
    """
    scored = [(body.lower(), 1.0)]
    scored.extend(
        (_search_field_text(frontmatter.get(name)).lower(), weight)
        for name, weight in _SEARCH_FIELD_WEIGHTS.items()
    )
    words = [_SEARCH_PART_RE.findall(text) for text, _ in scored]
    length = sum(len(found) for found in words)
    weights: dict[str, float] = {}
    if not any(term in text for text, _ in scored for term in terms):
        return weights, length
    compound_terms = [term for term in terms if "-" in term or "." in term]
    for (text, weight), found in zip(scored, words):
        if not found:
            continue
        word_counts = Counter(found)
        compound_counts = Counter(_SEARCH_TOKEN_RE.findall(text)) if compound_terms else word_counts
        for term in terms:
            count = compound_counts[term] if term in compound_terms else word_counts[term]
            if count:
                weights[term] = weights.get(term, 0.0) + weight * count
    return weights, length


def _search_records(
    search_path: Path,
    root: Path,
    terms: list[str],
    *,
    scope: str,
    reader_id: str | None,
    reader_department: str,
) -> list[dict]:
    """BF-952: the walk, parse and ranking of :meth:`RecordsStore.search`, run in a worker thread.

    It reads files under ``search_path`` and touches no store state, so it is safe off the
    event loop. Every record is parsed, not only those that match, because a term's rarity
    is counted over what this reader may read and over nothing else (A4). BF-958: the walk is
    the default listing's (:func:`_markdown_files`), and a file that resolves outside the
    repository is skipped before it is read, as :meth:`RecordsStore.list_entries` skips it.
    """
    repo = root.resolve()  # BF-958: root is the repository, resolved or as configured
    # BF-970 A2 (round 1 F1): each entry carries its file, so the second reading names an unparsed document's owner by the path
    # it resolves to; ``rel_path``, the walk's lexical path, stays the result's ``path`` and the ranking's last key.
    readable: list[tuple[str, dict[str, Any], str, dict[str, float], int, str | None, Path]] = []
    for md_file in sorted(_markdown_files(search_path, strict=False)):
        rel_path = str(md_file.relative_to(root)).replace("\\", "/")
        if rel_path.startswith("_archived/"):
            continue
        try:
            if not _resolves_inside(md_file, repo):  # BF-958: read_entry's rule, before the search reads
                logger.warning(
                    "BF-958: Ship's Records search skipped %s: it resolves outside the records repository (a link), "
                    "so it is not read; read_entry refuses it too",
                    rel_path,
                )
                continue
            raw = md_file.read_text(encoding="utf-8")
        except Exception:
            logger.debug("Skipping unreadable file", exc_info=True)
            continue
        try:
            frontmatter, content_text, block, unparsed = _search_read_document(raw)
        except Exception:
            # A1, A5: YAML accepted the frontmatter and its constructor raised (``updated: 2026-13-05``
            # is a ``ValueError``, not a ``YAMLError``). ``read_entry`` raises for such a record; the search
            # withholds it rather than end every search or read it as ``{}``. BF-970: a block nesting too deep
            # is unparsed, so no ``RecursionError`` comes from the nesting.
            logger.debug("BF-952: skipping %s, whose frontmatter cannot be constructed", rel_path, exc_info=True)
            continue
        if type(frontmatter) is not dict:
            # A non-empty YAML list or a truthy scalar names no classification; the record is
            # withheld rather than read at a default level (it raised on the base). A falsy one
            # (``[]``, ``false``, ``0``, ``''``) is ``{}``, as every reader has read it.
            logger.debug("BF-952: skipping %s, whose frontmatter is not a mapping", rel_path)
            continue
        # Classification scope + reader-identity check (BF-679). BF-940 slice 4 (L19): where this pass reads a document whose frontmatter
        # did not load as {} it applies the stand-in, private to the owner of its notebook directory, so a record only the Captain may
        # read is not found for another reader and cannot move the scores that reader is shown (BF-952 A4). Where it reads the document
        # as something else, the ordinary rules decide on that reading and nothing more is specified for it (L11). The second reading
        # withholds more and never gives more (L11). BF-970: the verdict is the first pass's own, from inside the try above.
        # BF-970 A2 (round 1 F1): the stand-in's owner comes from the path the document resolves to, as read_entry's does, so a
        # contained link under notebooks/bob/ to alice's unparsed note is alice's here too; resolved only where an owner is needed.
        gate = frontmatter
        if unparsed:  # BF-970 A2 (round 1 F1): only an unparsed document needs an owner
            resolved = _resolved_rel_path(md_file, repo)
            if resolved is None:  # BF-970 A2 (round 1 F1): no owner can be named, so the document is withheld (fail closed)
                continue
            gate = _unparsed_gate(resolved)
        if not record_is_readable(
            gate,
            scope=scope,
            reader_id=reader_id,
            reader_department=reader_department,
        ):
            continue
        weights, length = _search_record_counts(frontmatter, content_text, terms)
        readable.append((rel_path, frontmatter, content_text, weights, length, block, md_file))
    if not readable:
        return []

    count = len(readable)
    average_length = sum(entry[4] for entry in readable) / count
    rarity: dict[str, float] = {}
    for term in terms:
        holders = sum(1 for entry in readable if term in entry[3])
        rarity[term] = math.log(1.0 + (count - holders + 0.5) / (holders + 0.5))
    total_rarity = sum(rarity[term] for term in terms)

    ranked: list[tuple[tuple[Any, ...], dict[str, Any], str | None, Path]] = []
    for rel_path, frontmatter, content_text, weights, length, block, md_file in readable:
        matched = [term for term in terms if term in weights]
        if not matched:
            continue
        coverage = min(1.0, sum(rarity[term] for term in matched) / total_rarity)
        norm = 1.0 - _SEARCH_BM25_B + _SEARCH_BM25_B * (length / average_length if average_length else 0.0)
        relevance = sum(
            rarity[term] * weights[term] * (_SEARCH_BM25_K1 + 1.0)
            / (weights[term] + _SEARCH_BM25_K1 * norm)
            for term in matched
        )
        written = record_write_time(frontmatter)
        key = (-coverage, -relevance, written is None, -(written or 0.0), rel_path)
        ranked.append((key, {
            "path": rel_path,
            "frontmatter": frontmatter,
            "score": coverage,
            "snippet": content_text[:SEARCH_SNIPPET_CHARS],
            CONTENT_CHARS_KEY: len(content_text),  # BF-1015 S2: the whole body's length, for the cut notice
        }, block, md_file))
    ranked.sort(key=lambda pair: pair[0])
    results: list[dict] = []
    for _, result, block, md_file in ranked:
        # A5 (round 5): a record is returned only where the base's reading of it, read_entry's and the
        # semantic index's, admits this reader too. A record with no frontmatter reads as {} for both.
        # BF-970 A2 (round 1 F1): its stand-in's owner comes from the path it resolves to (None: withheld if unparsed).
        if block is not None and not _base_reading_admits(
            block, scope=scope, reader_id=reader_id, reader_department=reader_department,
            path=_resolved_rel_path(md_file, repo),
        ):
            continue
        results.append(result)
        if len(results) == _SEARCH_LIMIT:
            break
    return results


def _resolves_inside(path: Path, repo: Path) -> bool:
    """BF-958: whether ``path`` resolves inside ``repo`` (the resolved repository), :meth:`RecordsStore._safe_path`'s
    rule, which the listing and the search apply to each file their walk returns before reading it. A link loop
    resolves nowhere (``Path.resolve`` raises ``RuntimeError``), so it is not inside; an ``OSError`` propagates."""
    try:
        return path.resolve().is_relative_to(repo)
    except RuntimeError:
        return False  # Path.resolve raised RuntimeError: a link loop resolves nowhere, so it is outside


def _resolved_rel_path(md_file: Path, repo: Path) -> str | None:
    """BF-970 A2 (round 1 F1): the path ``md_file`` resolves to, relative to ``repo`` (the resolved repository) with ``/``:
    the path ``read_entry`` names a document by (:meth:`RecordsStore._safe_path`), so the search's stand-in for an unparsed
    document (:func:`_unparsed_gate`) names the owner ``read_entry``'s does, and a contained link under ``notebooks/bob/`` to
    alice's note is alice's. ``None`` where it does not resolve inside ``repo`` now (a link loop, an ``OSError``, or a link moved
    outside since the walk checked it); the caller withholds an unparsed document then. Never raises."""
    try:
        return md_file.resolve().relative_to(repo).as_posix()
    except (OSError, RuntimeError, ValueError):  # fail closed: no owner can be named
        logger.debug("BF-970: the search cannot resolve %s inside the records repository", md_file, exc_info=True)
        return None


def _contained(path: Path, repo: Path, rel_path: str, reader: str) -> bool:
    """BF-959: whether a reader that lists or reads ``path`` itself may use it: it resolves inside ``repo`` (the
    resolved repository), :func:`_resolves_inside`'s rule. Never raises. A path outside, or in a link loop, is logged
    at WARNING by ``rel_path`` and not used; one whose resolution raises ``OSError`` is logged at DEBUG and not used
    either, as ``list_entries`` skips an unreadable file in its default mode."""
    try:
        inside = _resolves_inside(path, repo)
    except OSError:  # BF-959: a path whose resolution fails is not used, and is no error of the reader
        logger.debug(
            "BF-959: Ship's Records %s skipped %s: its path could not be resolved", reader, rel_path, exc_info=True,
        )
        return False  # BF-959: fail closed
    if not inside:
        logger.warning(
            "BF-959: Ship's Records %s skipped %s: it resolves outside the records repository (a link); "
            "read_entry refuses it too",
            reader, rel_path,
        )
    return inside


def _holds_every_tag(stored: Any, wanted: list[str]) -> bool:
    """BF-940 A1 (F1): whether a document's ``tags`` value, as its frontmatter loaded it, holds every tag in ``wanted``.

    Membership is by equality over the stored elements, so no element is hashed. ``set(stored)`` raised ``TypeError`` for a
    nested list, mapping or set (``write_entry`` accepts one; a JSON client of the notebook route can send a list or a
    mapping, not a set) and for a number, a date or nothing on disk, out of the whole listing, because the filter stands
    outside the per-file ``try``. A
    value that is not a collection holds no tag, as a document without ``tags`` holds none. Where
    ``set(wanted).issubset(set(stored))`` could be computed, this gives its answer, so no listing that returned changes (a
    string is read by character and a mapping by key, as that call read them; ``write_entry`` refuses both now).
    """
    try:
        held = list(stored)
    except TypeError:  # a number, a date or nothing is no collection: it holds no tag
        return False
    return all(tag in held for tag in wanted)


def _markdown_files(search_path: Path, *, strict: bool, pattern: str = "*.md") -> list[Path]:
    """AD-1341 S4 (A4, A5), BF-958, BF-959: every file named ``pattern`` (default ``*.md``) under ``search_path`` by a
    walk that descends no directory link; with ``strict``, or the ``OSError`` that hid one.

    A5 (round 3 R3-M1-1): ``os.walk`` filed an entry whose type it could not read as a file and never descended into
    it, as ``Path.rglob`` passed over a directory it could not list (A4): each standard walker absorbs some error. So
    this walk is explicit, and each filesystem operation it makes has one disposition (the AD-1341 S4 contract's 7.3a
    table, with BF-958's OJ row and default column):

    - O1 ``os.scandir(search_path)``: ``FileNotFoundError`` or ``NotADirectoryError`` lists nothing, since nothing
      was written under a directory that is not there. Any other ``OSError``: ``strict`` raises; the default lists
      nothing.
    - O2 ``os.scandir`` of a directory a listing reported: ``strict`` raises any ``OSError``, ``FileNotFoundError``
      included (gone since, or unaddressable, it is not proved empty; a strict caller refuses and is retried). The
      default passes over that directory, as ``rglob`` did.
    - O3 each step of a listing: any ``OSError`` raises, in both modes, as ``rglob``'s descent (``Path.walk``)
      raised one. ``rglob`` also matched each directory in a separate scan that swallowed one, so the base outlived
      a one-shot fault that hit that scan, losing that directory's own documents (BF-958 contract L10).
    - OJ ``entry.is_junction()`` (BF-958): a directory junction is not descended, and a WARNING names it, in both
      modes. ``is_dir(follow_symlinks=False)`` is true for a junction, so before BF-958 this walk descended one.
    - O4 ``entry.is_dir(follow_symlinks=False)``: the type comes from the listing record, so a symbolic link is not
      descended, as ``rglob`` descends none.

    An ``OSError`` from OJ or O4 raises with ``strict``, and the entry is never taken for a file; the default takes
    the entry for no directory, as ``rglob``'s walk did. Only a successful listing proves a document absent. A
    directory named ``*.md`` is no document and is not returned; the suffix matches with the platform's case rule
    (``fnmatch``), as ``rglob``'s does. Whether a returned file resolves inside the repository is the caller's
    check (:func:`_resolves_inside`).
    """
    found: list[Path] = []
    pending: list[Path] = [search_path]
    while pending:
        directory = pending.pop()
        try:
            listing = os.scandir(directory)  # O1 for search_path, O2 below it
        except (FileNotFoundError, NotADirectoryError):
            if strict and directory is not search_path:
                raise  # O2 (A5): a directory a listing reported is never "no documents"
            continue  # O1: search_path does not exist, so nothing was written under it; O2 in the default mode
        except OSError:
            if strict:  # O1, O2: the strict walk raises what it cannot list
                raise
            logger.debug("Skipping a records directory that cannot be listed: %s", directory, exc_info=True)
            continue  # O1, O2 in the default mode, as rglob passed over it
        with listing:
            for entry in listing:  # O3: an OSError while listing propagates, in both modes
                path = Path(directory, entry.name)
                try:
                    if entry.is_junction():  # OJ (BF-958): never descended; it may lead out of the repository
                        logger.warning(
                            "BF-958: Ship's Records did not descend %s: it is a directory junction, which may lead "
                            "out of the records repository; the records behind it are not listed or searched there",
                            path,
                        )
                        continue
                    is_dir = entry.is_dir(follow_symlinks=False)  # O4
                except OSError:
                    if strict:  # OJ, O4: the strict walk never reads an unknown entry as a file
                        raise
                    is_dir = False  # BF-958: the default walk reads it as rglob's walk did, as no directory
                if is_dir:
                    pending.append(path)
                elif fnmatch.fnmatch(entry.name, pattern):  # BF-959
                    found.append(path)
    return found


class RecordsStore:
    """Git-backed institutional knowledge store for a ProbOS instance.

    Every document has YAML frontmatter with author, classification, status,
    department, topic, tags. Every write is a git commit. Git log = audit trail.
    """

    def __init__(self, config: Any, ontology: Any = None):
        self._config = config
        self._repo_path = Path(config.repo_path)
        self._ontology = ontology
        self._commit_lock = asyncio.Lock()
        # BF-957: one git child of this store at a time, held from launch until the child has exited.
        self._git_lock = threading.Lock()
        # BF-957: the git errors already logged, oldest first; read and written only under _git_warned_lock.
        self._git_warned: dict[tuple[str, str], None] = {}
        self._git_warned_lock = threading.Lock()
        self._pending_commits: list[str] = []
        self._commit_task: asyncio.Task | None = None
        self._confidence_tracker: Any = None
        self._semantic_indexer: Any = None  # AD-1138

    @property
    def repo_path(self) -> Path:
        return self._repo_path

    async def initialize(self) -> None:
        """Initialize the records repository. Creates dir + git init if needed."""
        self._repo_path.mkdir(parents=True, exist_ok=True)

        # Create subdirectories
        for subdir in _SUBDIRS:
            (self._repo_path / subdir).mkdir(exist_ok=True)

        # Git init if not already a repo
        git_dir = self._repo_path / ".git"
        if not git_dir.exists():
            await self._git("init")
            # Configure local git identity for this repo
            await self._git("config", "user.email", "records@probos.local")
            await self._git("config", "user.name", "Ship Records")
            # Create .shiprecords.yaml config
            await self._write_config()
            await self._git("add", ".shiprecords.yaml")
            await self._git("commit", "-m", "Ship's Records initialized")
            logger.info("Ship's Records initialized: %s", self._repo_path)
        else:
            logger.info("Ship's Records loaded: %s", self._repo_path)

    async def write_entry(
        self,
        author: str,
        path: str,
        content: str,
        message: str,
        *,
        classification: str = "ship",
        status: str = "draft",
        department: str = "",
        topic: str = "",
        tags: list[str] | None = None,
        metrics: dict[str, Any] | None = None,  # AD-553
        extra_frontmatter: dict[str, Any] | None = None,  # AD-1140
        preserve_classification_on_update: bool = False,  # AD-1157a
    ) -> str:
        """Write a document to Ship's Records.

        Generates YAML frontmatter, writes file, git add + commit.
        Returns the relative path of the created file.

        AD-1140: ``extra_frontmatter`` merges caller-owned envelope fields into
        the frontmatter **before** the dump. They round-trip through
        ``_parse_document`` when every value is one YAML's safe loader builds
        (a string, number, boolean, date, or a list or mapping of them), a
        value holding ``---`` included: the frontmatter ends at a line of its
        own (BF-940, #1686). The text is written by
        :func:`probos.utils.frontmatter.dump_frontmatter` (BF-940 slice 2,
        L24): a tuple is written as a list, and a value no reader loads (any
        other Python object: ``yaml.dump`` wrote it with a ``!!python/`` tag,
        so the document read as ``{}``, at the default ``ship`` classification,
        whoever its author) raises ``ValueError`` naming the key, before any
        file is touched. ``tags`` must be a list or a tuple (L27); its elements are written as given, the index joins them as
        text and ``list_entries`` matches them by equality (BF-940 A1, F1). The AD-1138
        ``frontmatter_json`` sidecar holds them whole only within
        ``semantic.py``'s 4,000-character cap (``_RECORD_FRONTMATTER_CHARS``);
        past it the index stores ``{}``. Any key in
        :data:`_RESERVED_FRONTMATTER_KEYS` raises
        ``ValueError`` — this is the fail-fast tier, because silently dropping a
        reserved key would let a caller believe it stamped provenance that is
        not there. ``None`` (the default) leaves the written bytes identical.

        AD-1157a: ``preserve_classification_on_update`` keeps an existing
        document's classification when rewriting it, for callers that supplied
        no preference of their own. Update-in-place otherwise re-stamps every
        rewrite with the caller's default, so a routine AD-550 revision
        silently reclassifies a document nobody asked to reclassify — and
        because the write path is the same for a first draft and a revision,
        that default is applied to documents authored long before it existed.
        Ignored on create, where there is nothing to preserve.

        BF-940 slice 4 (L19), BF-970: an update-in-place of a document whose frontmatter did not load (YAML refused it, or it nests 64 collections deep or more) proceeds as before and
        replaces it, since the store's own writers and ``seed_manuals`` overwrite by design; its ``created`` time and ``revision``
        cannot be carried and restart, so a WARNING names the path (the replaced version stays in git history).
        """
        # Validate classification
        if classification not in _CLASSIFICATION_LEVELS:
            raise ValueError(f"Invalid classification: {classification}")

        if extra_frontmatter is not None:
            if type(extra_frontmatter) is not dict:
                raise ValueError("extra_frontmatter must be a dict")
            collisions = sorted(
                key for key in extra_frontmatter
                if key in _RESERVED_FRONTMATTER_KEYS
            )
            if collisions:
                raise ValueError(
                    "extra_frontmatter may not set store-owned keys: "
                    + ", ".join(collisions)
                )
        if tags and not isinstance(tags, (list, tuple)):  # BF-940 slice 2 (L27): the readers iterate tags and the index joins them
            raise ValueError("tags must be a list")

        # Build frontmatter
        now = datetime.now(timezone.utc).isoformat()
        frontmatter: dict[str, Any] = {
            "author": author,
            "classification": classification,
            "status": status,
            "created": now,
            "updated": now,
        }

        # AD-550: Update-in-place — preserve created timestamp + track revision
        file_path = self._safe_path(path)
        if file_path.exists():
            try:
                existing_raw = file_path.read_text(encoding="utf-8")
                existing_fm, _, existing_unparsed = _load_document(existing_raw)  # BF-970: the reading and its verdict, one load
                if existing_unparsed:  # BF-940 slice 4 (L19): said, not refused (seed_manuals overwrites)
                    logger.warning(
                        "BF-940 slice 4 (L19): %s is rewritten in place and its frontmatter did not load: its created time and revision "
                        "are not carried, and the replaced version stays in git history", path,
                    )
                if "created" in existing_fm:
                    frontmatter["created"] = existing_fm["created"]
                existing_rev = existing_fm.get("revision", 1)
                frontmatter["revision"] = existing_rev + 1
                # AD-1157a: the caller expressed no preference, so the author's
                # standing choice on this document outranks the caller default.
                # An unrecognised stored value is left to the default rather
                # than carried forward — it would fail the write validation
                # that already ran, turning a revision into a hard error.
                if preserve_classification_on_update:
                    existing_class = existing_fm.get("classification")
                    if existing_class in _CLASSIFICATION_LEVELS:
                        frontmatter["classification"] = existing_class
            except Exception:
                logger.debug("AD-550: Could not read existing frontmatter for update-in-place", exc_info=True)

        if department:
            frontmatter["department"] = department
        if topic:
            frontmatter["topic"] = topic
        if tags:
            frontmatter["tags"] = tags

        # AD-553: Attach metrics snapshot
        if metrics:
            frontmatter["metrics"] = metrics

        # AD-1140: caller-owned envelope fields. Reserved-key collisions were
        # already rejected above, so this can only add keys the store does not
        # own.
        if extra_frontmatter:
            frontmatter.update(extra_frontmatter)

        # Compose full document
        fm_yaml = dump_frontmatter(frontmatter)  # BF-940 slice 2 (L24): a tuple is a list; an unreadable value raises
        full_content = f"---\n{fm_yaml}---\n\n{content}"

        # Write file
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(full_content, encoding="utf-8")

        # Git add + commit
        if self._config.auto_commit:
            await self._git("add", path)
            await self._commit(f"[records] {message} — by {author}")

        if self._confidence_tracker is not None:
            self._confidence_tracker.initialize_entry(path)

        # AD-1138: keep the semantic index current so a newly written record is
        # discoverable immediately rather than at the next backfill. Never let
        # indexing fail a write — the record is on disk and committed, and
        # keyword search already covers it.
        if self._semantic_indexer is not None:
            try:
                await self._semantic_indexer.index_record(
                    path=path,
                    content=content,
                    classification=frontmatter["classification"],
                    author=author,
                    department=department,
                    topic=topic,
                    tags=tags,
                    frontmatter=frontmatter,
                )
            except Exception:
                logger.warning(
                    "AD-1138: semantic indexing failed for %s; the record is written "
                    "and stays keyword-searchable until its next write or backfill",
                    path, exc_info=True,
                )

        logger.info("Record written: %s by %s (%s)", path, author, frontmatter["classification"])
        return path

    def set_semantic_indexer(self, indexer: Any) -> None:
        """AD-1138: Late-bind the semantic record indexer.

        Mirrors :meth:`set_confidence_tracker` (AD-444). Needed because the
        ``SemanticKnowledgeLayer`` is built in the structural-services startup
        phase, after the cognitive phase that constructs this store. The
        indexer is duck-typed on a single awaitable ``index_record(...)``
        method. ``None`` (the default) leaves ``write_entry`` byte-identical.
        """
        self._semantic_indexer = indexer

    def set_confidence_tracker(self, tracker: Any) -> None:
        """AD-444: Late-bind confidence tracker."""
        self._confidence_tracker = tracker

    async def confirm_entry(self, entry_path: str) -> float | None:
        """AD-444: Confirm an entry, increasing its confidence score."""
        if self._confidence_tracker is not None:
            return self._confidence_tracker.confirm(entry_path)
        return None

    async def contradict_entry(self, entry_path: str) -> float | None:
        """AD-444: Contradict an entry, decreasing its confidence score."""
        if self._confidence_tracker is not None:
            return self._confidence_tracker.contradict(entry_path)
        return None

    def preview_confidence_change(self, entry_path: str, *, contradict: bool) -> tuple[float, float, bool] | None:
        """AD-1426: what ``contradict_entry`` (``contradict=True``) or ``confirm_entry`` would do. Changes nothing.

        Returns ``(current confidence, confidence after one call, whether that is below the auto-supersede
        threshold)``, or None when no confidence tracker is bound, the case in which both hooks return None.
        """
        tracker = self._confidence_tracker
        if tracker is None:
            return None
        after = tracker.preview_contradict(entry_path) if contradict else tracker.preview_confirm(entry_path)
        return tracker.get_confidence(entry_path), after, tracker.would_auto_supersede(after)

    async def seed_manuals(self, source_dir: Path) -> int:
        """Seed manuals from source directory into ship-records/manuals/.

        BF-084: Copies markdown files from config/manuals/ to manuals/ with
        ship-classified frontmatter. Overwrites existing (shipyard-managed).
        Returns count of seeded manuals.
        """
        if not source_dir.is_dir():
            logger.info("BF-084: Manual source dir %s not found, skipping", source_dir)
            return 0

        count = 0
        for md_file in sorted(source_dir.glob("*.md")):
            content = md_file.read_text(encoding="utf-8")
            path = f"manuals/{md_file.name}"
            await self.write_entry(
                author="shipyard",
                path=path,
                content=content,
                message=f"Seed manual: {md_file.stem}",
                classification="ship",
                status="published",
                topic=md_file.stem,
                tags=["manual"],
            )
            count += 1

        if count:
            logger.info("BF-084: Seeded %d manual(s) into Ship's Records", count)
        return count

    async def append_captains_log(self, content: str, message: str = "") -> str:
        """Append an entry to the Captain's Log.

        Append-only, daily files, always ship-classified.
        """
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        path = f"captains-log/{today}.md"
        file_path = self._repo_path / path

        timestamp = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
        entry = f"\n### {timestamp}\n\n{content}\n"

        if file_path.exists():
            # Append to existing daily file
            existing = file_path.read_text(encoding="utf-8")
            file_path.write_text(existing + entry, encoding="utf-8")
        else:
            # New daily file with frontmatter
            frontmatter = {
                "author": "captain",
                "classification": "ship",
                "status": "published",
                "created": datetime.now(timezone.utc).isoformat(),
            }
            fm_yaml = dump_frontmatter(frontmatter)  # BF-940 slice 2 (L24): the one writer function
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(f"---\n{fm_yaml}---\n\n# Captain's Log — {today}\n{entry}", encoding="utf-8")

        if self._config.auto_commit:
            await self._git("add", path)
            await self._commit(message or f"[captains-log] Entry for {today}")

        logger.info("Captain's Log entry appended: %s", path)
        return path

    async def write_notebook(
        self,
        callsign: str,
        topic_slug: str,
        content: str,
        *,
        department: str = "",
        tags: list[str] | None = None,
        classification: str | None = None,
        metrics: dict[str, Any] | None = None,  # AD-553
        extra_frontmatter: dict[str, Any] | None = None,  # AD-1140
    ) -> str:
        """Write to an agent's notebook.

        Creates or updates notebooks/{callsign}/{topic_slug}.md

        AD-1140: ``extra_frontmatter`` is passed straight through to
        :meth:`write_entry`; see its docstring for the reserved-key contract.

        AD-1157: ``classification`` of ``None`` means *the author expressed no
        preference*, and is not the same as passing the default explicitly. A
        new entry takes :data:`NOTEBOOK_DEFAULT_CLASSIFICATION` (``private``),
        matching the records ontology; an existing entry keeps whatever it
        already has. A concrete value is the author's own choice and is applied
        either way — an agent that tags ``[NOTEBOOK slug ship]`` on a note it
        wrote last week means to widen that note, and an agent that tags it
        ``private`` means to pull it back.

        A notebook is an agent's own working surface; the governed route into
        the shared commons is ``publish_finding`` (AD-1140), which writes at
        ``ship`` and always passes its classification explicitly.

        Note that ``private`` binds on the *query* path only (BF-679). The
        AD-550 dedup gate and the AD-554 cross-agent convergence scan both read
        notebook files directly off disk and are unaffected, so curation and
        convergence continue to see the full corpus.
        """
        if not callsign or not callsign.strip():  # BF-218: guard against empty callsign
            raise ValueError("callsign must not be empty for notebook writes")
        path = f"notebooks/{callsign}/{topic_slug}.md"
        self._safe_path(path)  # Validate before delegating to write_entry
        return await self.write_entry(
            author=callsign,
            path=path,
            content=content,
            message=f"{callsign} notebook: {topic_slug}",
            classification=(
                NOTEBOOK_DEFAULT_CLASSIFICATION
                if classification is None
                else classification
            ),
            preserve_classification_on_update=(classification is None),
            status="draft",
            department=department,
            topic=topic_slug,
            tags=tags,
            metrics=metrics,
            extra_frontmatter=extra_frontmatter,
        )

    async def write_bill(
        self,
        bill_id: str,
        content: str,
        author: str = "captain",
        *,
        version: int = 1,
    ) -> str:
        """Write a Bill YAML file to Ship's Records (AD-618a).

        Bypasses write_entry() — bills are raw YAML, not markdown with
        frontmatter. write_entry() wraps content in ``---\\nfrontmatter\\n---``
        which would corrupt the bill YAML and make it unparseable by
        parse_bill_file(). Uses _safe_path() for traversal prevention,
        writes directly, then git add + commit.

        Args:
            bill_id: Unique bill identifier (slug, e.g. "research-consultation").
            content: Full YAML content of the bill. Not validated against the
                bill schema — callers should use parse_bill() first if they
                want pre-write validation. Raw write supports drafts and
                authoring workflows.
            author: Who authored this bill.
            version: Bill version number.

        Returns:
            Relative path of the created file.
        """
        filename = f"{bill_id}.bill.yaml"
        rel_path = f"bills/{filename}"

        file_path = self._safe_path(rel_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")

        if self._config.auto_commit:
            await self._git("add", rel_path)
            await self._commit(
                f"[records] [bill] {bill_id} v{version} — authored by {author}"
            )

        logger.info("Bill written: %s by %s", rel_path, author)
        return rel_path

    async def list_bills(self) -> list[dict]:
        """List all Bill files in Ship's Records (AD-618a).

        Bypasses list_entries() — bills are .bill.yaml files, not .md.
        list_entries() lists only *.md files, so it would never find them.

        Returns:
            List of dicts with 'path' and 'bill_id' keys for each bill.
        """
        bills_dir = self._safe_path("bills")
        if not bills_dir.exists():
            return []

        results = []
        # BF-949 R1: bills_dir comes from _safe_path, which resolves, so its paths are taken against the resolved root
        root = self._repo_path.resolve()
        for yaml_file in sorted(_markdown_files(bills_dir, strict=False, pattern="*.bill.yaml")):  # BF-959
            rel_path = str(yaml_file.relative_to(root)).replace("\\", "/")
            if not _contained(yaml_file, root, rel_path, "bill listing"):  # BF-959
                continue
            # Extract bill_id from filename (e.g. "research-consultation.bill.yaml" → "research-consultation")
            bill_id = yaml_file.name.removesuffix(".bill.yaml")
            results.append({"path": rel_path, "bill_id": bill_id})

        return results

    async def check_notebook_similarity(
        self,
        callsign: str,
        topic_slug: str,
        new_content: str,
        *,
        similarity_threshold: float = 0.8,
        staleness_hours: float = 72.0,
        max_scan_entries: int = 20,
    ) -> dict:
        """AD-550: Check if a notebook write is redundant.

        Returns:
            {
                "action": "write" | "update" | "suppress",
                "reason": str,
                "existing_path": str | None,
                "existing_content": str | None,
                "similarity": float,
            }
        """
        no_match: dict[str, Any] = {
            "action": "write",
            "reason": "no_existing_entry",
            "existing_path": None,
            "existing_content": None,
            "similarity": 0.0,
            # AD-552: Frequency metadata
            "revision": 0,
            "created_iso": None,
            "updated_iso": None,
            # AD-553: Previous metrics for baseline delta
            "existing_metrics": {},
        }

        now = datetime.now(timezone.utc)
        staleness_cutoff = now.timestamp() - (staleness_hours * 3600)

        # --- Layer 2: Exact topic match ---
        exact_path = f"notebooks/{callsign}/{topic_slug}.md"
        exact_file = self._safe_path(exact_path)
        if exact_file.exists():
            try:
                raw = exact_file.read_text(encoding="utf-8")
                fm, existing_content = self._parse_document(raw)
                updated_str = fm.get("updated", "")
                entry_ts = 0.0
                if updated_str:
                    try:
                        entry_ts = datetime.fromisoformat(updated_str).timestamp()
                    except (ValueError, TypeError):
                        pass

                similarity = _jaccard_similarity(new_content, existing_content)

                # AD-552: Extract frequency metadata from frontmatter
                _revision = fm.get("revision", 1)
                _created_iso = fm.get("created", None)
                _updated_iso = fm.get("updated", None)
                # AD-553: Extract existing metrics for baseline delta
                _existing_metrics = fm.get("metrics", {})

                if entry_ts > staleness_cutoff and similarity >= similarity_threshold:
                    return {
                        "action": "suppress",
                        "reason": "content unchanged from recent entry",
                        "existing_path": exact_path,
                        "existing_content": existing_content,
                        "similarity": similarity,
                        "revision": _revision,
                        "created_iso": _created_iso,
                        "updated_iso": _updated_iso,
                        "existing_metrics": _existing_metrics,
                    }

                if entry_ts <= staleness_cutoff:
                    return {
                        "action": "update",
                        "reason": "stale entry, refreshing",
                        "existing_path": exact_path,
                        "existing_content": existing_content,
                        "similarity": similarity,
                        "revision": _revision,
                        "created_iso": _created_iso,
                        "updated_iso": _updated_iso,
                        "existing_metrics": _existing_metrics,
                    }

                # Fresh but different content → update
                return {
                    "action": "update",
                    "reason": "different content for same topic",
                    "existing_path": exact_path,
                    "existing_content": existing_content,
                    "similarity": similarity,
                    "revision": _revision,
                    "created_iso": _created_iso,
                    "updated_iso": _updated_iso,
                    "existing_metrics": _existing_metrics,
                }
            except Exception:
                logger.debug("AD-550: Error reading existing notebook entry", exc_info=True)

        # --- Layer 3: Cross-topic scan ---
        notebook_dir = self._repo_path / "notebooks" / callsign
        if notebook_dir.is_dir():
            try:
                entries: list[tuple[float, Path]] = []
                repo = self._repo_path.resolve()  # BF-959: layer 3 compares resolved paths
                for md_file in notebook_dir.glob("*.md"):
                    if md_file.name == f"{topic_slug}.md":
                        continue  # Already checked above
                    try:
                        rel_path = f"notebooks/{callsign}/{md_file.name}"
                        if not _contained(md_file, repo, rel_path, "notebook similarity check"):  # BF-959
                            continue
                        raw = md_file.read_text(encoding="utf-8")
                        fm, _ = self._parse_document(raw)
                        updated_str = fm.get("updated", "")
                        entry_ts = 0.0
                        if updated_str:
                            try:
                                entry_ts = datetime.fromisoformat(updated_str).timestamp()
                            except (ValueError, TypeError):
                                pass
                        if entry_ts > staleness_cutoff:
                            entries.append((entry_ts, md_file))
                    except Exception:
                        continue

                # Sort by recency, cap scan
                entries.sort(key=lambda x: x[0], reverse=True)
                for _, md_file in entries[:max_scan_entries]:
                    try:
                        raw = md_file.read_text(encoding="utf-8")
                        _, existing_content = self._parse_document(raw)
                        similarity = _jaccard_similarity(new_content, existing_content)
                        if similarity >= similarity_threshold:
                            matched_path = f"notebooks/{callsign}/{md_file.name}"
                            return {
                                "action": "suppress",
                                "reason": f"similar content exists at {matched_path}",
                                "existing_path": matched_path,
                                "existing_content": existing_content,
                                "similarity": similarity,
                            }
                    except Exception:
                        continue
            except Exception:
                logger.debug("AD-550: Cross-topic scan failed", exc_info=True)

        return no_match

    async def check_cross_agent_convergence(
        self,
        anchor_callsign: str,
        anchor_department: str,
        anchor_topic_slug: str,
        anchor_content: str,
        *,
        convergence_threshold: float = 0.5,
        divergence_threshold: float = 0.3,
        staleness_hours: float = 72.0,
        max_scan_per_agent: int = 5,
        min_convergence_agents: int = 2,
        min_convergence_departments: int = 2,
    ) -> dict[str, Any]:
        """AD-554: Incremental cross-agent convergence/divergence scan.

        Anchored on a just-written entry, scans recent notebooks from OTHER
        agents in OTHER departments for convergent or divergent conclusions.
        """
        result: dict[str, Any] = {
            "convergence_detected": False,
            "convergence_agents": [],
            "convergence_departments": [],
            "convergence_coherence": 0.0,
            "convergence_topic": "",
            "convergence_matches": [],
            "convergence_independence_score": 0.0,  # AD-583
            "convergence_is_independent": True,      # AD-583
            "divergence_detected": False,
            "divergence_agents": [],
            "divergence_departments": [],
            "divergence_topic": "",
            "divergence_similarity": 1.0,
            "divergence_matches": [],
        }

        notebooks_dir = self._repo_path / "notebooks"
        if not notebooks_dir.is_dir():
            return result

        now = datetime.now(timezone.utc)
        staleness_cutoff = now.timestamp() - (staleness_hours * 3600)

        convergence_matches: list[dict[str, Any]] = []
        divergence_matches: list[dict[str, Any]] = []

        # Scan other agents' notebook directories
        try:
            repo = self._repo_path.resolve()  # BF-959: the scan compares resolved paths
            for agent_dir in sorted(notebooks_dir.iterdir()):
                if not agent_dir.is_dir():
                    continue
                other_callsign = agent_dir.name
                if other_callsign == anchor_callsign:
                    continue  # Skip self
                if agent_dir.is_junction() or agent_dir.is_symlink():  # BF-959: a directory link is never scanned
                    logger.warning(
                        "BF-959: Ship's Records convergence scan did not scan notebooks/%s: it is a directory link "
                        "(a junction or a symbolic link), which may lead out of the records repository; the "
                        "notebooks behind it are not read",
                        other_callsign,
                    )
                    continue

                # Collect recent entries for this agent
                entries: list[tuple[float, Path, str, str]] = []  # (ts, path, topic, dept)
                for md_file in agent_dir.glob("*.md"):
                    try:
                        rel_path = f"notebooks/{other_callsign}/{md_file.name}"
                        if not _contained(md_file, repo, rel_path, "convergence scan"):  # BF-959
                            continue
                        raw = md_file.read_text(encoding="utf-8")
                        fm, content = self._parse_document(raw)
                        updated_str = fm.get("updated", "")
                        entry_ts = 0.0
                        if updated_str:
                            try:
                                entry_ts = datetime.fromisoformat(updated_str).timestamp()
                            except (ValueError, TypeError):
                                pass
                        if entry_ts <= staleness_cutoff:
                            continue
                        dept = fm.get("department", "")
                        topic = fm.get("topic", md_file.stem)
                        entries.append((entry_ts, md_file, topic, dept))
                    except Exception:
                        continue

                # Sort by recency, cap scan
                entries.sort(key=lambda x: x[0], reverse=True)
                for _, md_file, topic, dept in entries[:max_scan_per_agent]:
                    try:
                        raw = md_file.read_text(encoding="utf-8")
                        fm, content = self._parse_document(raw)
                        similarity = _jaccard_similarity(anchor_content, content)
                        rel_path = f"notebooks/{other_callsign}/{md_file.name}"
                        match_info = {
                            "callsign": other_callsign,
                            "department": dept,
                            "topic_slug": topic,
                            "similarity": similarity,
                            "path": rel_path,
                            "content": content,
                            "frontmatter": fm,  # AD-583: preserved for anchor independence
                        }

                        # Convergence: high similarity from different department
                        if similarity >= convergence_threshold and dept and dept != anchor_department:
                            convergence_matches.append(match_info)

                        # Divergence: same topic, low similarity, different department
                        if (
                            topic == anchor_topic_slug
                            and similarity < divergence_threshold
                            and dept
                            and dept != anchor_department
                        ):
                            divergence_matches.append(match_info)
                    except Exception:
                        continue
        except Exception:
            logger.debug("AD-554: Cross-agent scan error", exc_info=True)
            return result

        # Evaluate convergence
        if convergence_matches:
            conv_agents = {anchor_callsign}
            conv_depts = {anchor_department}
            for m in convergence_matches:
                conv_agents.add(m["callsign"])
                conv_depts.add(m["department"])

            if len(conv_agents) >= min_convergence_agents and len(conv_depts) >= min_convergence_departments:
                # Compute coherence (average pairwise similarity among converging entries)
                similarities = [m["similarity"] for m in convergence_matches]
                coherence = sum(similarities) / len(similarities) if similarities else 0.0

                # Infer topic from common words
                from collections import Counter as _Counter
                all_words: list[str] = []
                all_words.extend(anchor_content.lower().split()[:50])
                for m in convergence_matches:
                    all_words.extend(m.get("content", "").lower().split()[:50])
                common = _Counter(all_words).most_common(3)
                topic = "-".join(w for w, _ in common) if common else anchor_topic_slug

                result["convergence_detected"] = True
                result["convergence_agents"] = sorted(conv_agents)
                result["convergence_departments"] = sorted(conv_depts)
                result["convergence_coherence"] = coherence
                result["convergence_topic"] = topic
                result["convergence_matches"] = [
                    {k: v for k, v in m.items() if k not in ("content", "frontmatter")}
                    for m in convergence_matches
                ]

                # AD-583: Compute anchor independence for converging entries
                try:
                    from types import SimpleNamespace
                    from probos.cognitive.social_verification import compute_anchor_independence

                    independence_threshold = convergence_threshold  # reuse param as fallback
                    try:
                        # Try to get config threshold
                        from probos.config import RecordsConfig as _RC583
                        _rc = _RC583()
                        independence_threshold = _rc.convergence_independence_threshold
                    except Exception:
                        independence_threshold = 0.3

                    episodes = []
                    for m in convergence_matches:
                        fm = m.get("frontmatter", {})
                        anchors = SimpleNamespace(
                            duty_cycle_id=fm.get("duty_cycle_id", ""),
                            channel_id=fm.get("channel_id", ""),
                            thread_id=fm.get("thread_id", ""),
                        )
                        ts = 0.0
                        updated_str = fm.get("updated", "")
                        if updated_str:
                            try:
                                ts = datetime.fromisoformat(updated_str).timestamp()
                            except (ValueError, TypeError):
                                pass
                        episodes.append(SimpleNamespace(anchors=anchors, timestamp=ts))

                    independence_score = compute_anchor_independence(episodes)
                    # BF-1092 (#2207): one match leaves no pair to score (the anchor's own entry is not in
                    # the list). The result keeps its not-assessed defaults, as when no convergence is
                    # found, so a single match is neither scored nor escalated.
                    if independence_score is not None:
                        result["convergence_independence_score"] = independence_score
                        result["convergence_is_independent"] = independence_score >= independence_threshold
                except Exception:
                    # Non-critical — default to conservative (potentially pathological)
                    result["convergence_independence_score"] = 0.0
                    result["convergence_is_independent"] = False

        # Evaluate divergence
        if divergence_matches:
            div_agents = {anchor_callsign}
            div_depts = {anchor_department}
            lowest_sim = 1.0
            for m in divergence_matches:
                div_agents.add(m["callsign"])
                div_depts.add(m["department"])
                if m["similarity"] < lowest_sim:
                    lowest_sim = m["similarity"]

            result["divergence_detected"] = True
            result["divergence_agents"] = sorted(div_agents)
            result["divergence_departments"] = sorted(div_depts)
            result["divergence_topic"] = anchor_topic_slug
            result["divergence_similarity"] = lowest_sim
            result["divergence_matches"] = [
                {k: v for k, v in m.items() if k != "content"} for m in divergence_matches
            ]

        return result

    async def read_entry(
        self,
        path: str,
        reader_id: str,
        reader_department: str = "",
    ) -> dict | None:
        """Read a document, enforcing classification access control.

        Returns {"frontmatter": {...}, "content": "..."} or None if denied.

        BF-940 slice 4 (L19), BF-970: a document whose frontmatter did not load (YAML refused it, or it nests 64 collections deep or more) reads as ``{}`` and is private to the owner of
        its ``notebooks/<callsign>/`` directory: it is returned to that owner and to the Captain, and denied to every other reader, the
        anonymous ``""`` included. ``RecordsStore.list_entries`` marks its entry (:data:`FRONTMATTER_UNPARSED_KEY`); this mapping is
        unchanged.
        """
        file_path = self._safe_path(path)
        if not file_path.exists():
            return None

        raw = file_path.read_text(encoding="utf-8")
        frontmatter, content, unparsed = _load_document(raw)  # BF-970: the reading and its verdict, one load

        # Classification check — Captain has unrestricted read access
        if reader_id != "captain":
            # BF-940 slice 4 (L19), BF-970: a frontmatter that did not load, or nests too deep, names no classification, so the
            # document is private to its owner
            gate = (
                _unparsed_gate(file_path.relative_to(self._repo_path.resolve()).as_posix())
                if unparsed else frontmatter
            )
            # BF-966 (#1797): a classification that is not exactly one of the four labels is private.
            doc_class = effective_classification(gate.get("classification", "ship"))
            doc_author = _author_identity(gate.get("author"))  # BF-969 (#1800): an empty or non-str author is nobody
            doc_dept = gate.get("department", "")

            if doc_class == "private" and reader_id != doc_author:
                return None
            if doc_class == "department" and reader_department != doc_dept and reader_id != doc_author:
                return None
            # ship and fleet are readable by all crew

        return {"frontmatter": frontmatter, "content": content, "path": path}

    async def entry_fingerprint(self, path: str) -> str | None:
        """BF-932 (#1670): the sha256 hex digest of a record file's bytes, or None when the file does not exist.

        Dream Step 7g takes it just before it reads a note and again just before it writes or archives that note, and
        acts only when the two are equal: any write, rename or deletion between them changes the result. No
        classification gate: the digest tells a caller only whether the bytes equal those of an earlier digest, and
        Step 7g keeps one only for a note that passed ``read_entry``'s gate. No await (as in ``read_entry``), so a
        caller that writes right after it gives the event loop no turn between the check and the write. Raises what
        ``_safe_path`` and the file read raise.
        """
        file_path = self._safe_path(path)
        if not file_path.exists():
            return None
        return hashlib.sha256(file_path.read_bytes()).hexdigest()

    def current_revision(
        self, path: str, *, reader_id: str, reader_department: str = "", scope: str = "ship",
        budget: RevisionBudget | None = None,
    ) -> RecordRevision:
        """AD-1302 S1: the revision on disk of the record at ``path``, for this reader.

        Synchronous: it does only the local file read ``read_entry`` does, so the tool sink awaits nothing. It reads the
        file, never the semantic index, whose sidecar can lag. It applies :func:`record_is_readable`, so a record
        reclassified past this reader is ``withheld`` with no revision. It never raises: a path outside the store, a
        file that cannot be read and a frontmatter that does not load are ``unreadable``. ``budget`` is shared by the
        calls of one check (None: one record's own); a record it does not admit is ``over_budget``. A read that fails
        once the file is open spends all the file text the budget had left.
        """
        if type(path) is not str or not path:
            return RecordRevision(REVISION_UNREADABLE)
        if path.startswith("_archived/"):
            return RecordRevision(REVISION_MISSING)
        budget = RevisionBudget() if budget is None else budget
        if budget.spent:
            return RecordRevision(REVISION_OVER_BUDGET)
        try:
            file_path = self._safe_path(path)
            if not file_path.is_file():
                return RecordRevision(REVISION_MISSING)
            with file_path.open(encoding="utf-8") as handle:
                allowed, budget.file_chars = budget.file_chars, 0  # a read that fails does not say how much it read
                raw = handle.read(allowed + 1)
            budget.file_chars = allowed
            if not budget.admits(raw):
                return RecordRevision(REVISION_OVER_BUDGET)
            frontmatter, _ = self._parse_document(raw)
        except Exception:  # AD-1302 S1: an answer, never raised to the sink
            return RecordRevision(REVISION_UNREADABLE)
        if type(frontmatter) is not dict or not frontmatter:
            return RecordRevision(REVISION_UNREADABLE)
        may_read = record_is_readable(
            frontmatter, scope=scope, reader_id=reader_id, reader_department=reader_department,
        )
        if not may_read:
            return RecordRevision(REVISION_WITHHELD)
        return RecordRevision(
            REVISION_PRESENT, parse_record_revision(frontmatter), record_updated_text(frontmatter.get("updated")),
        )

    async def list_entries(
        self,
        directory: str = "",
        *,
        author: str = "",
        status: str = "",
        tags: list[str] | None = None,
        classification: str = "",
        strict: bool = False,
    ) -> list[dict]:
        """List documents with optional filters.

        Returns list of {"path": ..., "frontmatter": {...}} dicts.

        A file that cannot be read is skipped and logged at debug. AD-1341 S4 (A2): ``strict=True`` re-raises an
        ``OSError`` reading a listed regular file instead (a sharing violation, a permission, an I/O error: the file
        exists but cannot be read now), for a caller that must not take an unreadable document for an absent one (the
        AD-754 erasure's read of pending exit notes, and the stand-down). Bytes that are not UTF-8 are still skipped:
        that is a property of the file, not of the moment. ``False`` (the default) keeps every other caller unchanged.
        A4, A5: ``strict=True`` walks with ``_markdown_files(strict=True)``, which raises every ``OSError`` that could
        leave a document unseen (a directory it cannot open, a listing step that fails, an entry whose type it cannot
        read) and reads only a missing ``directory`` as empty. A listed file whose read fails raises for any
        ``OSError``, with no second look at whether it is still a file (A5).

        BF-958: in both modes the walk does not descend a directory junction, and a listed file that resolves outside
        the repository (a link; :meth:`read_entry` refuses it) is skipped. Each is logged at WARNING; neither raises.

        BF-940 A1 (F1): ``tags`` is matched by equality over the document's own ``tags`` value (:func:`_holds_every_tag`), so a
        document whose ``tags`` hold a nested list, mapping or set, or are a number or nothing, is listed or not by the tags it
        holds and never aborts the listing.

        BF-940 slice 4 (L19), BF-970: the entry of a document whose frontmatter did not load (YAML refused it, or it nests 64 collections deep or more) reads ``{}`` and carries
        :data:`FRONTMATTER_UNPARSED_KEY` set to ``True``; no other entry has the key. The listing is not reader-scoped, so it lists such
        a document for every caller, as it lists a private one.
        """
        search_path = self._safe_path(directory) if directory else self._repo_path
        # BF-949 R1: _safe_path resolves, so a directory's paths are taken against the resolved root
        root = self._repo_path.resolve() if directory else self._repo_path
        repo = self._repo_path.resolve()  # BF-958: the containment rule compares resolved paths
        results = []
        # AD-1341 S4 (A4), BF-958: one walk for both modes; only the strict mode raises what hid a document
        found = _markdown_files(search_path, strict=strict)
        # BF-932 (#1670): each file is read and parsed without an await, so a large directory held the event loop for
        # the whole listing. The default mode gives the loop a turn every _LIST_FILES_PER_YIELD files; the strict mode
        # (the stand-down's and the archive promotion's reads) keeps its one uninterrupted pass.
        pacer = None if strict else LoopYield(_LIST_FILES_PER_YIELD)

        for md_file in sorted(found):
            if pacer is not None and pacer.due():
                await asyncio.sleep(0)
            rel_path = str(md_file.relative_to(root)).replace("\\", "/")
            # Skip archived
            if rel_path.startswith("_archived/"):
                continue
            try:
                if not _resolves_inside(md_file, repo):  # BF-958: read_entry's rule, before the listing reads
                    logger.warning(
                        "BF-958: Ship's Records listing skipped %s: it resolves outside the records repository "
                        "(a link), so it is not listed; read_entry refuses it too",
                        rel_path,
                    )
                    continue
                raw = md_file.read_text(encoding="utf-8")
                fm, _, unparsed = _load_document(raw)  # BF-940 slice 4 (L19), BF-970: the reading and its verdict, one load
            except OSError:
                if strict:  # A5 (O5): a file the walk listed is never "no document", whatever the read's error
                    raise  # AD-1341 S4 (A2): a file that exists but cannot be read now is never "no document"
                logger.debug("Skipping unreadable file", exc_info=True)
                continue
            except Exception:
                logger.debug("Skipping unreadable file", exc_info=True)
                continue

            # Apply filters
            if author and fm.get("author") != author:
                continue
            if status and fm.get("status") != status:
                continue
            if classification and fm.get("classification") != classification:
                continue
            if tags and not _holds_every_tag(fm.get("tags"), tags):  # BF-940 A1 (F1): by equality, so no stored element is hashed
                continue

            entry: dict[str, Any] = {"path": rel_path, "frontmatter": fm}
            if unparsed:
                entry[FRONTMATTER_UNPARSED_KEY] = True  # BF-940 slice 4 (L19): the one entry that has the key
            results.append(entry)

        return results

    async def get_history(self, path: str, limit: int = 20) -> list[dict]:
        """Get git log for a specific file.

        BF-957 A5, A7: one ``git log`` with ``--encoding=UTF-8``, which overrides an operator's
        ``i18n.logOutputEncoding``. Git outputs an unlabelled commit's subject as stored and converts a labelled
        commit's subject from its encoding label to UTF-8. The store's own commits carry no label: ``_git_sync``
        runs every ``git commit`` with ``i18n.commitEncoding=UTF-8`` (A7), because an operator's setting would
        label the store's UTF-8 messages without converting them. A commit an older store labelled that way is
        read as git converts it (contract L15). Fields are separated by NUL (A6).
        """
        self._safe_path(path)  # Validate — raises ValueError if traversal
        try:
            result = await self._git(
                "log", f"--max-count={limit}",
                "--encoding=UTF-8", "--format=%H%x00%aI%x00%s",  # BF-957 A5, A7: one read, UTF-8 output
                "--follow", "--", path
            )
            entries = []
            for line in result.strip().split("\n"):
                if not line.strip():
                    continue
                parts = line.split("\x00", 2)
                if len(parts) == 3:
                    entries.append({"commit": parts[0], "timestamp": parts[1], "message": parts[2]})
            return entries
        except Exception:
            logger.debug("Git query failed", exc_info=True)
            return []

    async def publish(self, path: str, author: str) -> None:
        """Promote a document from draft to published status.

        BF-940 slice 4 (L19), BF-970: a document whose frontmatter did not load (YAML refused it, or it nests 64 collections deep or more) is not published. ``publish`` writes back what
        it read, which for such a document is ``{}``, so it would replace the author, the classification and the times with a status
        and the note would read ``ship``. It raises ``ValueError`` naming the path, for the Captain too, and writes nothing.
        """
        file_path = self._safe_path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"Record not found: {path}")

        raw = file_path.read_text(encoding="utf-8")
        fm, content, unparsed = _load_document(raw)  # BF-970: the reading and its verdict, one load

        if unparsed:
            raise ValueError(f"The frontmatter of {path} does not load, so it is not published: fix the file first")

        if fm.get("author") != author and author != "captain":
            raise PermissionError("Only the author or Captain can publish")

        fm["status"] = "published"
        fm["updated"] = datetime.now(timezone.utc).isoformat()

        fm_yaml = dump_frontmatter(fm)  # BF-940 slice 2 (L24): what safe_load built (an !!omap is a list of tuples) is written readably
        file_path.write_text(f"---\n{fm_yaml}---\n\n{content}", encoding="utf-8")

        if self._config.auto_commit:
            await self._git("add", path)
            await self._commit(f"[records] Published: {path} — by {author}")

    async def search(
        self,
        query: str,
        scope: str = "ship",
        *,
        reader_id: str | None = None,
        reader_department: str = "",
        directory: str = "",
    ) -> list[dict]:
        """Keyword search across records.

        BF-952: a record matches on whole words of its body and of the values of
        its ``title``, ``topic``, ``tags``, ``department`` and ``author``
        frontmatter, never on a YAML key or on part of a word. The query's
        stopwords are dropped; a query made only of stopwords keeps them all, and
        a query with no words finds nothing. Records rank by how much of the
        query's rarity they hold, then by BM25 relevance with title, topic and tag
        hits weighted above body hits, then by the newer ``updated`` (else
        ``created``), then by path. ``score`` is the first of these: the summed
        rarity (IDF) of the query terms the record holds over that of all of them,
        between 0 and 1, and it never rises down the list. Rarity is counted only
        over the records this reader may read, so a record withheld from the
        reader cannot move the scores it is shown (one that only the second
        reading withholds can: L7). A record whose frontmatter is a non-empty YAML list or a truthy
        scalar, or one YAML's constructor cannot build (``updated: 2026-13-05``),
        is skipped; one whose frontmatter does not parse, or nests 64 collections
        deep or more (``read_entry`` reads it as ``{}``; the base's cut is never
        read: BF-970, #1801), is private to the owner of its
        ``notebooks/<callsign>/`` directory (BF-940 slice 4, L19). At any
        ``scope``, with either loader, no reader but that owner, the Captain and a
        reader that named no identity finds it, and no reader that named an
        identity is shown a note ``read_entry`` withholds from her. The search reads the
        block of such a record twice and a reader finds it only where both readings
        admit her: the first pass reads it with the search's own loader (libyaml
        where BF-952 admits it) and decides what counts toward a term's rarity, the
        second reading is ``read_entry``'s. Where the first pass reads the note as
        ``{}`` too, those three find it at every ``scope``, as they find any private
        note; where it reads something else, nothing more is specified for it
        (L11). A number in ``title``, ``topic``, ``tags``,
        ``department`` or ``author`` is
        scored as text; a boolean is not. At most 20 results. The walk, parse and
        ranking (:func:`_search_records`) run in a worker thread, so a search does
        not block the event loop; ``scope`` and ``directory`` are checked first, here.

        BF-679: ``reader_id`` / ``reader_department`` add the identity layer
        :meth:`read_entry` applies, so a caller that knows who is asking no
        longer receives another crew member's ``private`` or out-of-department
        records. The default ``reader_id=None`` means *identity not specified*
        and applies the scope level only; see :func:`record_is_readable` for the
        full tri-state contract.

        BF-949: ``scope`` is one of the four classification labels; any other
        value raises ``ValueError``. ``directory`` confines the walk to that
        directory of the repository, validated as :meth:`list_entries` validates
        it (a path that leaves the repository raises ``ValueError``); ``""`` walks
        the whole repository.
        """
        if type(scope) is not str or scope not in _CLASSIFICATION_LEVELS:
            raise ValueError(
                "Unknown records scope; expected one of: "
                + ", ".join(_CLASSIFICATION_LEVELS)
            )
        search_path = self._safe_path(directory) if directory else self._repo_path
        # BF-949 R1: _safe_path resolves, so a directory's paths are taken against the resolved root
        root = self._repo_path.resolve() if directory else self._repo_path
        terms = _search_query_terms(query)
        if not terms:
            return []
        # BF-952: the walk parses every readable record (A4), most of a second on a ship's
        # corpus, so it runs in a worker thread and the event loop stays free meanwhile.
        return await asyncio.to_thread(
            _search_records,
            search_path,
            root,
            terms,
            scope=scope,
            reader_id=reader_id,
            reader_department=reader_department,
        )

    async def get_stats(self) -> dict:
        """Get repository statistics.

        BF-959: one walk of the repository (:func:`_markdown_files`, which descends no directory junction) counts the
        ``*.md`` files that resolve inside it, ``_archived`` included; a file that resolves outside (a link) is logged
        at WARNING and not counted. Each directory's count is taken from that list by the file's first path component.
        """
        repo = self._repo_path.resolve()  # BF-959: the statistics compare resolved paths
        counted: list[Path] = []  # BF-959: the repository-relative path of each file counted
        for md_file in _markdown_files(self._repo_path, strict=False):
            rel = md_file.relative_to(self._repo_path)
            if _contained(md_file, repo, rel.as_posix(), "statistics"):  # BF-959
                counted.append(rel)
        doc_count = len(counted)
        try:
            commit_count_str = await self._git("rev-list", "--count", "HEAD")
            commit_count = int(commit_count_str.strip())
        except Exception:
            logger.debug("Git query failed", exc_info=True)
            commit_count = 0

        # Count by directory
        dir_counts: dict[str, int] = {}
        for subdir in _SUBDIRS:
            if subdir.startswith("_"):
                continue
            if (self._repo_path / subdir).exists():
                dir_counts[subdir] = sum(1 for p in counted if p.parts[0] == subdir)  # BF-959

        return {
            "total_documents": doc_count,
            "total_commits": commit_count,
            "repo_path": str(self._repo_path),
            "directories": dir_counts,
        }

    # --- Internal helpers ---

    # ------------------------------------------------------------------
    # AD-594a: Raw-file surfaces (no frontmatter coercion)
    # Used by ConsultationWorkspace for manifest.yaml / journal.md / plan files /
    # work-item YAML / per-advisory artifacts. Reuses _safe_path for traversal
    # protection and _commit for the git plumbing. Never raises path-traversal
    # errors silently — _safe_path raises ValueError; callers (WorkspaceRegistry)
    # treat that as a programmer error.
    # ------------------------------------------------------------------
    async def write_workspace_file(
        self,
        author: str,
        path: str,
        content: str,
        message: str,
    ) -> str:
        """AD-594a: Write a raw text file (no YAML frontmatter wrapper).

        Args:
            author: Author identity for the git commit.
            path: Repo-relative path (e.g. ``consultations/<id>/manifest.yaml``).
            content: Raw text to write (UTF-8). For binary use, encode upstream.
            message: Commit message body.

        Returns the relative path of the written file.
        """
        file_path = self._safe_path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        if self._config.auto_commit:
            await self._git("add", path)
            await self._commit(f"[records] {message} — by {author}")
        logger.debug("AD-594a: workspace file written: %s by %s", path, author)
        return path

    async def read_workspace_file(self, path: str) -> str | None:
        """AD-594a: Read a raw text file. Returns None if missing."""
        file_path = self._safe_path(path)
        if not file_path.exists():
            return None
        return file_path.read_text(encoding="utf-8")

    async def append_workspace_file(
        self,
        author: str,
        path: str,
        content: str,
        message: str,
    ) -> str:
        """AD-594a: Append text to a raw file (e.g. journal.md). Creates if absent."""
        file_path = self._safe_path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with file_path.open("a", encoding="utf-8") as fh:
            fh.write(content)
        if self._config.auto_commit:
            await self._git("add", path)
            await self._commit(f"[records] {message} — by {author}")
        logger.debug("AD-594a: workspace file appended: %s by %s", path, author)
        return path

    def _parse_document(self, raw: str) -> tuple[dict, str]:
        """Parse YAML frontmatter + content from a markdown document.

        BF-940 (#1686): the frontmatter ends at the first later line of only hyphens, so a value holding ``---``
        stays whole (:func:`probos.utils.frontmatter.split_frontmatter`). BF-970 (#1801): the document is read by
        :func:`_load_document`, every reader's one reading; a block YAML refuses, or one nesting 64 collections deep or
        more, reads as ``{}``, and the base's cut of the text is never read in its place (BF-940 A1 is gone). The callers
        that must know whether ``{}`` means unparsed (``read_entry``, ``list_entries``, ``publish``, update-in-place) call
        :func:`_load_document` itself; the scans call this.
        """
        frontmatter, body, _ = _load_document(raw)
        return frontmatter, body

    def _safe_path(self, user_path: str) -> Path:
        """Validate and resolve a user-supplied path, preventing traversal.

        Raises ValueError if the resolved path escapes the records repo.
        """
        resolved = (self._repo_path / user_path).resolve()
        repo_resolved = self._repo_path.resolve()

        if not resolved.is_relative_to(repo_resolved):
            raise ValueError(f"Path traversal denied: {user_path!r}")

        return resolved

    async def _write_config(self) -> None:
        """Write the .shiprecords.yaml configuration file."""
        config = {
            "version": "1.0",
            "retention_policies": {
                "captains_log": "permanent",
                "published_reports": "permanent",
                "active_notebooks": "archive_90_days_inactive",
                "draft_notebooks": "archive_365_days",
                "operations": "until_superseded",
            },
            "classification_default": "department",
        }
        config_path = self._repo_path / ".shiprecords.yaml"
        config_path.write_text(
            yaml.dump(config, default_flow_style=False, sort_keys=False),
            encoding="utf-8",
        )

    async def _git(self, *args: str) -> str:
        """Run a git command in the records repo."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._git_sync, args)

    def _git_sync(self, args: tuple[str, ...]) -> str:
        """Synchronous git execution.

        BF-957: at most one git child of this store runs at a time (``_git_lock``, held until the child has
        exited and its result is classified), so the store's own commands never meet at the index lock, and the
        once-per-error memory changes in the order the children ran. A non-zero exit is logged at WARNING once
        per distinct error, with git's first output line only, and its stdout is returned as before; a commit
        with nothing staged is not an error. A command that outlives the timeout is stopped by
        ``subprocess.run``; this logs a WARNING, because what it changed is not known and a lock it held may
        remain, and re-raises the same exception. A4: the WARNING is emitted after this call releases
        ``_git_lock``, so a log handler that reads git through this store does not wait on this call; it can
        still wait for a command another thread is running (contract L14). Git's output is decoded as UTF-8
        with replacement, so a locale codec (cp1252) that cannot decode it no longer turns it into ``None``.
        Git re-encodes a commit subject for a configured encoding, so ``get_history`` asks for UTF-8 output. A7:
        ``git commit`` alone runs with ``-c i18n.commitEncoding=UTF-8`` (``pin``), so an operator's setting cannot
        label the store's UTF-8 messages without converting them; no other command's argv changes.
        """
        verb = args[0] if args else ""
        # BF-957 A7: the store writes UTF-8; an operator's i18n.commitEncoding would label it without converting
        pin = ("-c", "i18n.commitEncoding=UTF-8") if verb == "commit" else ()
        due: tuple[object, ...] = ()  # BF-957 A4: the WARNING, emitted once _git_lock is released
        try:
            with self._git_lock:
                try:
                    result = subprocess.run(
                        ["git", *pin, *args],
                        env=trusted_command_env(),
                        cwd=str(self._repo_path),
                        capture_output=True,
                        encoding="utf-8",  # BF-957 A4: the locale's codec (cp1252) lost output; A5: see get_history
                        errors="replace",
                        timeout=30,
                    )
                except subprocess.TimeoutExpired:
                    if self._remember_git_warning((verb, "timeout")):
                        due = (
                            "Ship's Records: git %s did not finish in 30 s and was stopped. What it changed is "
                            "not known, and a lock file it held may remain in %s. `probos doctor` reports the "
                            "repository's state.",
                            verb,
                            self._repo_path / ".git",
                        )
                    raise
                # BF-957 A3: classified under the lock, so a later child's warning is never cleared by an earlier success.
                if result.returncode == 0:
                    if verb in _GIT_INDEX_VERBS:
                        self._forget_git_warnings()
                    return result.stdout
                if any(phrase in result.stdout for phrase in _GIT_NOTHING_STAGED):
                    return result.stdout
                error = _git_error_line(result.stderr, result.stdout)
                if self._remember_git_warning((verb, error)):
                    due = (
                        "Ship's Records: git %s failed (exit %d): %s. Records are still written to disk, but a "
                        "failed add or commit leaves them out of the records history. This error is logged once "
                        "until a git add or commit succeeds; `probos doctor` reports the repository's state.",
                        verb,
                        result.returncode,
                        error,  # BF-957 A3: git's first line only; the rest may advise removing a lock without the precondition
                    )
                return result.stdout
        finally:
            if due:  # BF-957 A4: after _git_lock is released; a log handler may read git through this store
                logger.warning(*due)

    def _remember_git_warning(self, key: tuple[str, str]) -> bool:
        """BF-957 A4: remember ``key``; True when it was not logged since the last successful git add or commit.

        At most ``_GIT_WARNED_MAX`` keys are remembered; past that the oldest is dropped and may be logged again.
        The caller logs when this returns True; ``_git_sync`` does so after releasing ``_git_lock``.
        """
        with self._git_warned_lock:
            if key in self._git_warned:
                return False
            if len(self._git_warned) >= _GIT_WARNED_MAX:
                self._git_warned.pop(next(iter(self._git_warned)))
            self._git_warned[key] = None
            return True

    def _warn_git_once(self, key: tuple[str, str], msg: str, *args: object) -> None:
        """BF-957: log ``msg`` at WARNING unless ``key`` was logged since the last successful git add or commit."""
        if self._remember_git_warning(key):
            logger.warning(msg, *args)

    def _forget_git_warnings(self) -> None:
        """BF-957: a git add or commit succeeded, so any earlier error that recurs is logged again."""
        with self._git_warned_lock:
            self._git_warned.clear()

    async def _commit(self, message: str) -> None:
        """Debounced git commit.

        BF-957: an ``Exception`` other than a timeout (for example, git is missing) is logged at WARNING once per
        exception type until a git add or commit succeeds, without a claim about whether git ran: it may come from
        before the launch or after it. A timeout is not logged again: ``_git_sync`` has logged it, and what the
        stopped commit changed is not known. Neither is raised, as before; cancellation (``CancelledError``, not an
        ``Exception``) still propagates, as before. Here the warning memory is updated without ``_git_lock``.
        """
        if not self._config.auto_commit:
            return
        async with self._commit_lock:
            try:
                await self._git("commit", "-m", message, "--allow-empty-message")
            except Exception as e:
                if isinstance(e, subprocess.TimeoutExpired):
                    return  # BF-957 A3: _git_sync logged it once per verb; "did not run" would be false
                self._warn_git_once(
                    ("commit", type(e).__name__),
                    "Ship's Records: git commit raised %s: %s. The record is written to disk; whether it reached "
                    "the records history is not known. Logged once until a git add or commit succeeds.",
                    type(e).__name__,
                    e,
                )
