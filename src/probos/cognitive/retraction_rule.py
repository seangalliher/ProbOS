"""AD-1427 S2b1 (#2075): the retraction rule and the settlement log for held belief conflicts.

The crew tool ``belief_conflicts`` (``tools/belief_conflicts_tool.py``) settles a conflict held in an agent's
working memory (AD-1427 S1). ``RetractionRule.judge`` decides, source by source, whether each source cited for
adopting the other claim counts, and ``RetractionRule.record`` writes one EventLog row for each settle call the tool
makes with a held entry while the rule is not off. The rule checks that a source is of a counted kind, exists and
is the agent's to read. Whether a counted source supports the claim takes no part in that judgement; the support
reader (below, AD-1427 S4) records in the row whether a counted source's text holds the adopted claim's figures.

The conditions, stated here once:

- **Modes** (``belief_revision.retraction_rule``). ``off``: the tool settles nothing. ``shadow``: a settlement
  applies whatever the judgement, and its row records the judgement. ``enforce``: adopting the other claim with no
  counted source is refused, the entry stays held, and the row records the refusal. Keeping one's own claim is not
  judged in either mode.
- **A source** is a string that starts with a tag: ``episode:<id>``, ``record:<path>`` or ``event:<row id>``. Any
  other string reads ``unclassified``; a tag with nothing after it reads ``malformed``. Neither counts.
- **An episode** counts when ``EpisodicMemory.get_by_ids(..., for_evidence=True)`` returns it, its ``agent_ids``
  hold one of the calling agent's ids, it has no message anchor and its ``source`` label is ``direct``,
  ``ship_records``, ``briefing`` or ``reflection``. An episode with trigger agent ``captain`` on the ``dm`` or
  ``feedback`` channel is Captain-labelled: the runtime wrote that label, and no check authenticates the sender. It
  counts while ``captain_counts`` is true and reads ``captain_not_counted`` otherwise. Any other episode on the
  ``dm``, ``ward_room`` or ``chat`` channel, or with trigger type ``direct_message``, records who said something,
  and reads ``message``. A ``secondhand`` label reads ``secondhand``, ``unknown`` reads ``no_source_recorded`` and
  any other label ``unrecognised_label``. An episode of another agent reads ``not_found``, as a missing one does.
- **A record** is judged by the file its path reaches. A path that starts with ``/`` or holds ``:`` (a backslash
  read as ``/``) reads ``not_found``. Otherwise the path is taken under ``RecordsStore.repo_path`` through
  ``os.path.realpath``, following links, and reads ``not_found`` when it reaches no file or a file outside that
  tree. A file whose first directory under the tree is the directory ``notebooks`` names there reads ``notebook``
  (a notebook entry records what a crew member wrote), whatever spelling the given path used: the two directories
  are compared by device and file id (``os.path.samestat``), so on a case-folding filesystem ``NoteBooks`` is that
  directory and on a case-sensitive one it is another. The identity is the path, not the content: a copy or a hard
  link of a notebook file under another directory is judged as that other file. A failure to read either
  directory's identity, other than a notebooks directory that does not exist, reads ``lookup_failed`` and is
  logged at WARNING. Otherwise the record counts when
  ``RecordsStore.read_entry`` returns it, read by its canonical path relative to the tree, to the agent's records
  reader, and ``record_is_readable`` admits its frontmatter. A record the agent may not read reads ``not_found``,
  as a missing one does. A reader that cannot be named, or that names the unrestricted reader, reads as the
  anonymous reader.
- **An event** counts when an EventLog row has that id and the row's category is not ``SETTLEMENT_CATEGORY``: a
  settlement row and a hold row (below) read ``settlement_row``.
- **A lookup** that is not wired reads ``lookup_unavailable``; one that raises reads ``lookup_failed`` and is logged
  at WARNING. Neither counts.
- **The row** (category ``SETTLEMENT_CATEGORY``, event ``SETTLEMENT_EVENT``) carries the agent id, the conflict id,
  the mode, the side kept, the outcome, the judgement, the number of counted sources and each source as given, cut
  to ``MAX_LOGGED_ID_CHARS`` characters, with its kind and reason. It is measured as the governed query hands it
  on: each value through ``bounded_json_payload`` (that query's redaction and string cap), then as UTF-8 JSON. While
  that measure exceeds ``MAX_ROW_BYTES``, the text of the last source still shown is replaced by ``""``; every
  source keeps its kind and reason. It carries no claim value and no topic. A row the EventLog does not write (the
  call raises or returns no row id) is logged at WARNING once, and the outcome stands (BF-1100).
- **The support reader** (AD-1427 S4). ``record`` adds the key ``support`` to the row when ``kept`` is ``other``,
  the judgement looked its sources up (``judged``), at least one source counted, and the caller passes the adopted
  claim's value as a ``str`` (``claim``). ``support`` holds one value per source, in the order of ``sources``: a
  source that did not count, or a counted one whose text could not be prepared, reads ``not_read``; any other
  counted one reads ``support(claim, text)``. A claim's figures (``figures``) are its runs of ASCII digits, each with
  at most one decimal point followed by more digits, read left to right and compared as written: ``3.5`` is not
  ``3.50``, ``1,234`` reads as ``1`` and ``234``, and a number written in words is no figure, so a source that gives
  the claim's figure another way reads ``lacks`` (#2200, N5: no normalisation here; S4b's model reader is the later
  remedy). A claim with no figure reads ``no_figure``; one each of whose
  figures is a figure of the source's text reads ``contains``; any other reads ``lacks``. The text is, for an
  episode, its ``user_input`` and ``reflection``; for a record, the ``content`` that ``RecordsStore.read_entry``
  returned; for an event, the row's ``detail`` and its ``data`` as JSON; the parts joined by a line break. A text
  longer than ``MAX_READ_CHARS`` characters is cut to that many, and the run of digits and points at the end of what
  remains is dropped: a figure that occurs only past the cut, or only in the dropped run, reads as absent, and every
  figure read is a figure of the whole text. The whole text is built before the cut: ``MAX_READ_CHARS`` bounds what
  is kept and scanned, not what is built. The text comes from the lookup ``judge`` makes and is kept on the verdict
  in memory; the support reader writes it to no row and no log line. ``support`` changes no judgement, no outcome
  and no answer to the agent, in either mode. A text that cannot be prepared is logged at WARNING with the source's
  kind and the exception's class; a failure to compute ``support`` is logged at WARNING with the conflict's id and
  the exception's class, and the row is written without ``support``. Neither line carries the exception's message
  or traceback.
- **The hold row** (AD-1427 S2b2; the same category, event ``HOLD_EVENT``). ``record_hold`` writes it for each
  hold call of the tool that ``HeldConflicts.hold`` answers, whatever the mode: the agent id, the conflict id, the
  outcome ``hold`` returned and the number of source ids of each claim. It carries no claim value, no topic and no
  source text. A row the EventLog does not write (the call raises or returns no row id) is logged at WARNING; the
  store's outcome stands, and the tool's answer says the row was not written.
- **Citable episodes** (AD-1427 S2b3). While ``citations_shown`` is true for ``belief_revision``
  (``open_conflicts_enabled`` is True and ``retraction_rule`` is ``shadow`` or ``enforce``), the two recall builders
  of an agent's own episodes (``CognitiveAgent._recall_relevant_memories`` and
  ``ProactiveCognitiveLoop._gather_context``) set ``EPISODE_CITATION_KEY`` on a recalled episode to
  ``episode_citation``'s value: ``episode:<id>`` when "An episode" above reads it ``counted`` for that agent's ids at
  recall time under ``captain_counts_as_source``, and its id is 1 to 64 ASCII letters, digits, ``_`` or ``-``; no
  key otherwise. The ids the episode writers give (``Episode``'s default uuid4 hex, dreaming's ``reflection-`` and
  16 hex digits, the memory probes' ``_qtest_<name>_<n>``) have that form; an id of another form comes only from a
  store written another way (#2200, N4). ``CognitiveAgent._format_memory_section`` shows a value
  ``is_episode_citation`` accepts in that
  episode's header line, ``[direct | verified | episode:<id>]``, and ``EPISODE_CITATION_LEGEND`` once after the marker
  lines of a section that shows one; with no such value the section is as before. The settlement is judged by
  ``judge`` on the stores as they are at settle time, so an episode removed or marked in between reads as it reads
  then. The AD-979d peer recall sets no citation.
- **Readers of the rows.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
  recalled episode verified when the agent's newest EventLog row other than an ``intended_actions`` row lies within
  120 s of it, whatever that row records: a settlement or hold row and the executor's ``tool_started`` and
  ``tool_invoked`` rows of any tool call alike. This module does not change that reader.
- **Failure lines** (#2200, N1, accepted). The WARNING lines for a lookup, an episode judgement, a citation judgement
  or a records reader that raised, and for a settlement or hold row whose write raised, carry the exception's text
  and traceback, as do ``belief_conflicts``'s lines for a hold the store refused and for sources that were not
  judged, and S2a's line for a divergence that was not held: they serve diagnosing a store failure, and that text is
  whatever the store's exception says. The support reader's two lines log the class alone, because the text they
  handle is a source's content.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.knowledge.records_store import record_is_readable
from probos.substrate.event_log import bounded_json_payload
from probos.types import MemorySource, normalize_episode_source

if TYPE_CHECKING:
    from probos.cognitive.episodic import EpisodicMemory
    from probos.knowledge.records_store import RecordsStore
    from probos.substrate.event_log import EventLog

logger = logging.getLogger(__name__)

SETTLEMENT_CATEGORY = "belief_revision"
SETTLEMENT_EVENT = "held_conflict_settle"
HOLD_EVENT = "held_conflict_hold"  # AD-1427 S2b2: the hold row (module docstring)
MODES = ("off", "shadow", "enforce")
MAX_LOGGED_ID_CHARS = 96
MAX_ROW_BYTES = 3_840  # the governed query keeps a row whole up to 4,096 bytes (event_log.py:36); 256 for the log's columns
MAX_READ_CHARS = 65_536  # AD-1427 S4: the characters of a counted source's text the support reader reads (docstring)
_FIGURE = re.compile(r"[0-9]+(?:\.[0-9]+)?")  # AD-1427 S4: one figure (docstring, "The support reader")
NOTEBOOKS_DIR = "notebooks"  # RecordsStore.write_notebook writes notebooks/{callsign}/{topic_slug}.md
EPISODE_TAG = "episode:"
RECORD_TAG = "record:"
EVENT_TAG = "event:"
_COUNTED_LABELS = frozenset({
    MemorySource.DIRECT.value, MemorySource.SHIP_RECORDS.value, MemorySource.BRIEFING.value,
    MemorySource.REFLECTION.value,
})
_CAPTAIN_CHANNELS = frozenset({"dm", "feedback"})
_MESSAGE_CHANNELS = frozenset({"dm", "ward_room", "chat"})
_UNRESTRICTED_READER = "captain"  # records_store._UNRESTRICTED_READER: read_entry applies no gate to it
_MAX_EVENT_DIGITS = 18
# AD-1427 S2b3: the recall memory key the own-episode builders set, the line a memory section shows once when an
# episode in it carries a citation, the form of an id shown, and the modes that settle (docstring, "Citable episodes").
EPISODE_CITATION_KEY = "episode_citation"
EPISODE_CITATION_LEGEND = "episode:<id> = that memory's id, to cite as a source when you settle a belief conflict."
_CITABLE_ID = re.compile(r"[0-9A-Za-z_-]{1,64}")
_CITING_MODES = ("shadow", "enforce")


class SourceKind(StrEnum):
    EPISODE = "episode"
    RECORD = "record"
    EVENT = "event"
    UNCLASSIFIED = "unclassified"


class Reason(StrEnum):
    COUNTED = "counted"
    NOT_FOUND = "not_found"
    SECONDHAND = "secondhand"
    NO_SOURCE_RECORDED = "no_source_recorded"
    UNRECOGNISED_LABEL = "unrecognised_label"
    MESSAGE = "message"
    CAPTAIN_NOT_COUNTED = "captain_not_counted"
    NOTEBOOK = "notebook"
    SETTLEMENT_ROW = "settlement_row"
    MALFORMED = "malformed"
    UNCLASSIFIED = "unclassified"
    LOOKUP_UNAVAILABLE = "lookup_unavailable"
    LOOKUP_FAILED = "lookup_failed"
    NOT_JUDGED = "not_judged"


class Support(StrEnum):
    """AD-1427 S4: what the support reader records for one source (the module docstring's "The support reader")."""

    CONTAINS = "contains"
    LACKS = "lacks"
    NO_FIGURE = "no_figure"
    NOT_READ = "not_read"


@dataclass(frozen=True)
class SourceVerdict:
    """One source as given, its kind and the reason it counts or does not. ``text`` is a counted source's text for the
    support reader, None when that text could not be prepared, "" for any other source; it takes no part in equality
    or ``repr``, and ``record`` does not write it."""

    source_id: str
    kind: SourceKind
    reason: Reason
    text: str | None = field(default="", compare=False, repr=False)


@dataclass(frozen=True)
class Judgement:
    """The verdict of each source, in the order given; ``judged`` is False when the rule looked none up."""

    verdicts: tuple[SourceVerdict, ...] = ()
    judged: bool = True

    @property
    def counted(self) -> int:
        return sum(1 for verdict in self.verdicts if verdict.reason is Reason.COUNTED)

    @property
    def label(self) -> str:
        if not self.judged:
            return "not_judged"
        return "counted" if self.counted else "no_counted_source"


def classify(source_id: str) -> tuple[SourceKind, str]:
    """The kind a source's tag names and the text after the tag, stripped; ``UNCLASSIFIED`` and the source itself
    when it starts with no known tag."""
    for kind, tag in ((SourceKind.EPISODE, EPISODE_TAG), (SourceKind.RECORD, RECORD_TAG), (SourceKind.EVENT, EVENT_TAG)):
        if source_id.startswith(tag):
            return kind, source_id[len(tag):].strip()
    return SourceKind.UNCLASSIFIED, source_id


def not_judged(source_ids: Iterable[str]) -> Judgement:
    """A judgement that looked nothing up: each source with its kind and ``NOT_JUDGED``."""
    return Judgement(
        tuple(SourceVerdict(source_id, classify(source_id)[0], Reason.NOT_JUDGED) for source_id in source_ids),
        judged=False,
    )


def figures(text: str) -> frozenset[str]:
    """AD-1427 S4: the figures of ``text`` as written (the module docstring's "The support reader"); none for a value
    that is not a ``str``."""
    return frozenset(_FIGURE.findall(text)) if type(text) is str else frozenset()


def support(claim: str, text: str) -> Support:
    """AD-1427 S4: ``NO_FIGURE`` when ``claim`` has no figure; ``CONTAINS`` when each of its figures is a figure of
    ``text``; ``LACKS`` otherwise. A value that is not a ``str`` has no figure."""
    wanted = figures(claim)
    if not wanted:
        return Support.NO_FIGURE
    return Support.CONTAINS if wanted <= figures(text) else Support.LACKS


def _joined(*parts: Any) -> str:
    """The ``str`` parts joined by a line break (a part of any other type is left out). A text longer than
    ``MAX_READ_CHARS`` is cut to that many characters and the run of digits and points it then ends in is dropped, so
    no figure the cut shortened is read (the module docstring's "The support reader")."""
    text = "\n".join(part for part in parts if type(part) is str)
    return text if len(text) <= MAX_READ_CHARS else text[:MAX_READ_CHARS].rstrip("0123456789.")


def _text_of(kind: SourceKind, make: Callable[[Any], str], value: Any) -> str | None:
    """AD-1427 S4: ``make(value)``, a counted source's text for the support reader; None when ``make`` raises, with one
    WARNING that names the source's kind and the exception's class only (no message, no traceback)."""
    try:
        return make(value)
    except Exception as error:
        logger.warning(
            "AD-1427: the support reader could not prepare the text of a counted %s source (%s)",
            kind.value, type(error).__name__[:64],
        )
        return None


def _record_text(entry: Mapping[str, Any]) -> str:
    """AD-1427 S4: a record's text for the support reader: the ``content`` that ``read_entry`` returned."""
    return _joined(entry.get("content"))


def _episode_text(episode: Any) -> str:
    """AD-1427 S4: an episode's text for the support reader: its ``user_input`` and ``reflection``."""
    return _joined(getattr(episode, "user_input", None), getattr(episode, "reflection", None))


def _event_text(row: Mapping[str, Any]) -> str:
    """AD-1427 S4: an event row's text for the support reader: its ``detail`` and its ``data`` as JSON (sorted keys,
    no ASCII escaping); data that cannot be written as JSON is left out."""
    data = row.get("data")
    try:
        shown = None if data is None else json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)
    except (TypeError, ValueError):
        shown = None
    return _joined(row.get("detail"), shown)


def _row_bytes(agent_id: str, detail: str, data: Mapping[str, Any]) -> int:
    """The UTF-8 bytes of the row's JSON as the governed query hands it on: ``data`` as the event log stores and
    decodes it (``event_log.py:659`` and ``:281``: two surrogate halves side by side come back as one character), each
    value through ``bounded_json_payload`` (``event_log.py:269-271``: the redaction and string cap ``query_governed``
    applies before its byte cap), then measured as that query measures a row (``event_log.py:319-327``: sorted keys, no
    ASCII escaping, compact), less the columns the event log adds (id, timestamp and four empty ones)."""
    read = json.loads(json.dumps(data, sort_keys=True, default=str))
    row = {"agent_id": agent_id, "category": SETTLEMENT_CATEGORY, "data": read, "detail": detail, "event": SETTLEMENT_EVENT}
    shown = {key: bounded_json_payload(value)[0] for key, value in row.items()}
    text = json.dumps(shown, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return len(text.encode("utf-8", "surrogatepass"))


def _in_notebooks(target: Path, root: Path) -> bool:
    """True when the first directory of ``target`` under ``root`` is the directory ``root / NOTEBOOKS_DIR`` names,
    compared by device and file id. Both paths are canonical (``realpath``), so no link lies between them. A notebooks
    directory that does not exist (``FileNotFoundError``, ``NotADirectoryError``) holds no file; any other failure to
    read either identity raises ``OSError`` for the caller to read as a failed lookup."""
    parts = target.relative_to(root).parts
    if len(parts) < 2:
        return False
    first = os.stat(root / parts[0])  # target lies under it, so any OSError here is a failed lookup
    try:
        notebooks = os.stat(root / NOTEBOOKS_DIR)
    except (FileNotFoundError, NotADirectoryError):  # no notebooks directory under the tree: no file is in it
        return False
    return os.path.samestat(first, notebooks)


def _episode_reason(episode: Any, own_ids: frozenset[str], captain_counts: bool) -> Reason:
    """The module docstring's "An episode", for an episode ``get_by_ids`` returned."""
    if own_ids.isdisjoint(getattr(episode, "agent_ids", None) or ()):
        return Reason.NOT_FOUND
    anchors = getattr(episode, "anchors", None)
    channel = getattr(anchors, "channel", "")
    trigger_type = getattr(anchors, "trigger_type", "")
    if channel in _CAPTAIN_CHANNELS and getattr(anchors, "trigger_agent", "") == "captain":
        return Reason.COUNTED if captain_counts else Reason.CAPTAIN_NOT_COUNTED
    if channel in _MESSAGE_CHANNELS or trigger_type == "direct_message":
        return Reason.MESSAGE
    label = normalize_episode_source(getattr(episode, "source", None))
    if label == MemorySource.SECONDHAND.value:
        return Reason.SECONDHAND
    if label == MemorySource.UNKNOWN.value:
        return Reason.NO_SOURCE_RECORDED
    return Reason.COUNTED if label in _COUNTED_LABELS else Reason.UNRECOGNISED_LABEL


def citations_shown(belief_revision: Any) -> bool:
    """AD-1427 S2b3: True when ``belief_revision.open_conflicts_enabled`` is True and its ``retraction_rule`` is the
    str ``shadow`` or ``enforce``; False for any other value, for None and for an object without those attributes."""
    mode = getattr(belief_revision, "retraction_rule", None)
    return (
        getattr(belief_revision, "open_conflicts_enabled", None) is True
        and type(mode) is str
        and mode in _CITING_MODES
    )


def episode_citation(episode: Any, own_ids: Iterable[str], *, captain_counts: bool) -> str:
    """AD-1427 S2b3: ``episode:<id>`` when ``_episode_reason`` reads ``episode`` counted for the non-empty str items of
    ``own_ids`` with ``captain_counts is True`` and the id has ``_CITABLE_ID``'s form; "" otherwise. A failure to judge
    the episode is logged at WARNING and gives ""."""
    try:
        episode_id = getattr(episode, "id", None)
        if type(episode_id) is not str or _CITABLE_ID.fullmatch(episode_id) is None:
            return ""
        own = frozenset(item for item in own_ids if isinstance(item, str) and item)
        if _episode_reason(episode, own, captain_counts is True) is not Reason.COUNTED:
            return ""
    except Exception:
        logger.warning("AD-1427: a recalled episode could not be judged for its citation; no id is shown", exc_info=True)
        return ""
    return EPISODE_TAG + episode_id


def is_episode_citation(value: Any) -> bool:
    """AD-1427 S2b3: True for a ``str`` (exactly) made of ``EPISODE_TAG`` and an id of ``_CITABLE_ID``'s form."""
    return (
        type(value) is str
        and value.startswith(EPISODE_TAG)
        and _CITABLE_ID.fullmatch(value[len(EPISODE_TAG):]) is not None
    )


class RetractionRule:
    """Judges the sources of a settlement and records it; the module docstring states the conditions."""

    def __init__(
        self,
        *,
        mode: str,
        captain_counts: bool,
        episodic_memory: EpisodicMemory | None,
        records_store: RecordsStore | None,
        reader: Callable[[str], tuple[str, str]] | None,
        event_log: EventLog | None,
    ) -> None:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {', '.join(MODES)}")
        self.mode = mode
        self.captain_counts = captain_counts is True
        self._episodes = episodic_memory
        self._records = records_store
        self._reader = reader
        self._event_log = event_log

    async def judge(self, agent_id: str, own_ids: Iterable[str], source_ids: Iterable[str]) -> Judgement:
        """Each source's verdict, in the order given. ``own_ids`` are the ids the agent's episodes may carry. A counted
        source's verdict carries its text (the module docstring's "The support reader")."""
        own = frozenset(item for item in own_ids if isinstance(item, str) and item)
        classified = [(source_id, *classify(source_id)) for source_id in source_ids]
        found = await self._fetch_episodes([body for _, kind, body in classified if kind is SourceKind.EPISODE and body])
        verdicts: list[SourceVerdict] = []
        for source_id, kind, body in classified:
            reason, text = await self._reason(agent_id, own, kind, body, found)
            verdicts.append(SourceVerdict(source_id, kind, reason, text))
        return Judgement(tuple(verdicts))

    async def _fetch_episodes(self, ids: list[str]) -> Mapping[str, Any] | None:
        """One ``get_by_ids`` call for every episode source; None when it raised."""
        if not ids or self._episodes is None:
            return {}
        try:
            episodes = await self._episodes.get_by_ids(list(dict.fromkeys(ids)), for_evidence=True)
            return {episode.id: episode for episode in episodes}
        except Exception:
            logger.warning("AD-1427: the episode lookup for a settlement failed", exc_info=True)
            return None

    async def _reason(
        self, agent_id: str, own: frozenset[str], kind: SourceKind, body: str, found: Mapping[str, Any] | None,
    ) -> tuple[Reason, str | None]:
        """The source's reason, and its text when the reason is ``COUNTED`` (None if it could not be prepared; ""
        for any other reason)."""
        if kind is SourceKind.UNCLASSIFIED:
            return Reason.UNCLASSIFIED, ""
        if not body:
            return Reason.MALFORMED, ""
        if kind is SourceKind.EPISODE:
            if self._episodes is None:
                return Reason.LOOKUP_UNAVAILABLE, ""
            if found is None:
                return Reason.LOOKUP_FAILED, ""
            episode = found.get(body)
            if episode is None:
                return Reason.NOT_FOUND, ""
            try:
                reason = _episode_reason(episode, own, self.captain_counts)
            except Exception:
                logger.warning("AD-1427: episode %s could not be judged", body[:MAX_LOGGED_ID_CHARS], exc_info=True)
                return Reason.LOOKUP_FAILED, ""
            return reason, _text_of(kind, _episode_text, episode) if reason is Reason.COUNTED else ""
        if kind is SourceKind.RECORD:
            return await self._record_reason(agent_id, body)
        return await self._event_reason(body)

    def _reader_for(self, agent_id: str) -> tuple[str, str]:
        """The agent's records reader, or the anonymous reader ("", "") (the module docstring's "A record")."""
        try:
            reader = self._reader(agent_id) if self._reader is not None else None
        except Exception:
            logger.warning("AD-1427: no records reader for agent %s", agent_id[:64], exc_info=True)
            reader = None
        if (
            type(reader) is not tuple or len(reader) != 2 or not all(type(part) is str for part in reader)
            or reader[0] == _UNRESTRICTED_READER
        ):
            return "", ""
        return reader[0], reader[1]

    async def _record_reason(self, agent_id: str, body: str) -> tuple[Reason, str | None]:
        if self._records is None:
            return Reason.LOOKUP_UNAVAILABLE, ""
        path = body.replace("\\", "/")
        if path.startswith("/") or ":" in path:
            return Reason.NOT_FOUND, ""
        try:
            root = Path(os.path.realpath(self._records.repo_path))
        except Exception:
            logger.warning("AD-1427: the records tree could not be located for a settlement", exc_info=True)
            return Reason.LOOKUP_FAILED, ""
        try:
            target = Path(os.path.realpath(root / path))  # links followed; on Windows case, trailing dots, 8.3 names folded
        except (OSError, RuntimeError, ValueError):  # a name the filesystem refuses (a NUL), a link loop
            return Reason.NOT_FOUND, ""
        if not target.is_relative_to(root) or not target.is_file():
            return Reason.NOT_FOUND, ""
        canonical = target.relative_to(root).as_posix()
        try:
            in_notebooks = _in_notebooks(target, root)
        except OSError:
            logger.warning(
                "AD-1427: whether record %s is a notebook could not be read for a settlement",
                canonical[:MAX_LOGGED_ID_CHARS], exc_info=True,
            )
            return Reason.LOOKUP_FAILED, ""
        if in_notebooks:
            return Reason.NOTEBOOK, ""
        reader_id, department = self._reader_for(agent_id)
        try:
            entry = await self._records.read_entry(canonical, reader_id, department)
        except Exception:
            logger.warning("AD-1427: record %s could not be read for a settlement", canonical[:MAX_LOGGED_ID_CHARS], exc_info=True)
            return Reason.LOOKUP_FAILED, ""
        frontmatter = entry.get("frontmatter") if type(entry) is dict else None
        if not isinstance(frontmatter, dict) or not record_is_readable(
            frontmatter, scope="fleet", reader_id=reader_id, reader_department=department,
        ):
            return Reason.NOT_FOUND, ""
        return Reason.COUNTED, _text_of(SourceKind.RECORD, _record_text, entry)

    async def _event_reason(self, body: str) -> tuple[Reason, str | None]:
        if self._event_log is None:
            return Reason.LOOKUP_UNAVAILABLE, ""
        if not (body.isascii() and body.isdigit()) or len(body) > _MAX_EVENT_DIGITS:
            return Reason.MALFORMED, ""
        try:
            rows = await self._event_log.get_event_chain(int(body), max_depth=1)
        except Exception:
            logger.warning("AD-1427: event %s could not be read for a settlement", body, exc_info=True)
            return Reason.LOOKUP_FAILED, ""
        if not rows:
            return Reason.NOT_FOUND, ""
        if rows[-1].get("category") == SETTLEMENT_CATEGORY:
            return Reason.SETTLEMENT_ROW, ""
        return Reason.COUNTED, _text_of(SourceKind.EVENT, _event_text, rows[-1])

    async def record(
        self, *, agent_id: str, conflict_id: str, kept: str, outcome: str, judgement: Judgement, claim: str | None = None,
    ) -> bool:
        """Write the settlement row (the module docstring's "The row" and "The support reader"). True when the EventLog
        returned a row id; False, logged at WARNING once, when the call raised or returned none; False, writing
        nothing, without an EventLog. ``claim`` is the adopted claim's value; without it the support reader reads
        nothing."""
        if self._event_log is None:
            return False
        sources = [
            [verdict.source_id[:MAX_LOGGED_ID_CHARS], verdict.kind.value, verdict.reason.value]
            for verdict in judgement.verdicts
        ]
        data: dict[str, Any] = {
            "conflict_id": conflict_id,
            "mode": self.mode,
            "kept": kept,
            "outcome": outcome,
            "judgement": judgement.label,
            "counted": judgement.counted,
            "sources": sources,
        }
        if kept == "other" and judgement.judged and judgement.counted and type(claim) is str:
            try:
                data["support"] = [
                    support(claim, verdict.text).value
                    if verdict.reason is Reason.COUNTED and type(verdict.text) is str else Support.NOT_READ.value
                    for verdict in judgement.verdicts
                ]
            except Exception as error:
                logger.warning(
                    "AD-1427: the support of the sources for %s was not read (%s); the row is written without it",
                    conflict_id[:64], type(error).__name__[:64],
                )
        detail = f"{outcome} {kept} {judgement.label} {judgement.counted}/{len(judgement.verdicts)}"
        error: Exception | None = None
        try:
            shown = len(sources)
            while shown and _row_bytes(agent_id, detail, data) > MAX_ROW_BYTES:
                shown -= 1
                sources[shown][0] = ""
            row = await self._event_log.log(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, agent_id, detail=detail, data=data)
        except Exception as exc:
            row, error = None, exc
        if row is None:  # BF-1100 (#2200): no row id is logged as a raised write is, without a traceback
            logger.warning("AD-1427: the settlement row for %s was not written", conflict_id[:64], exc_info=error)
            return False
        return True

    async def record_hold(
        self, *, agent_id: str, conflict_id: str, outcome: str, own_sources: int, other_sources: int,
    ) -> bool:
        """Write the hold row (the module docstring's "The hold row"). True when the EventLog returned a row id; False,
        logged at WARNING once, when the call raised or returned none; False, writing nothing, without an EventLog."""
        if self._event_log is None:
            return False
        data = {"conflict_id": conflict_id, "outcome": outcome, "own_sources": own_sources, "other_sources": other_sources}
        error: Exception | None = None
        try:
            row = await self._event_log.log(
                SETTLEMENT_CATEGORY, HOLD_EVENT, agent_id,
                detail=f"hold {outcome} {own_sources}/{other_sources}", data=data,
            )
        except Exception as exc:
            row, error = None, exc
        if row is None:
            logger.warning(
                "AD-1427: the hold row for %s (outcome %s) was not written; that outcome stands and the tool tells "
                "the caller the row is missing", conflict_id[:64], outcome[:16], exc_info=error,
            )
            return False
        return True
