"""BF-1015 S1 (#1904): ``read_record``, one Ship's Records entry read whole, by path, in bounded sections.

A crew member in a DM could search Ship's Records (``oracle_query``) but could not read an entry whole: the search shows
the first characters of each entry, and no agentic tool read a record by path (#1904; Ezri, 2026-11-28).

DD-1 Access is ``RecordsStore.read_entry``'s: its containment (``_safe_path``), classification rules, reader scope and
BF-970's rule for a frontmatter that did not load apply unchanged. The tool then applies ``record_is_readable`` (BF-679),
the records search's rule, to the frontmatter it got back. That rule is never looser than ``read_entry`` and closes the
one case where ``read_entry`` is looser: a ``department`` document with no ``department`` field, read by a reader with no
department. The tool reads nothing ``read_entry`` refuses.

DD-2 The reader is the calling agent as BF-679's resolver names it: its callsign and ontology department, as
``oracle_query``'s records tier and ``publish_finding`` resolve it. An agent the resolver cannot name, and one it names
``captain`` (``read_entry``'s unrestricted reader, which no crew member is), read as the anonymous reader: ship and fleet
documents only. The department never comes from the call.

DD-3 One answer for no record: a path naming no file, a document the reader may not read, and a path whose target on disk
fails the shape rules again or lies outside the records tree all get :data:`NO_RECORD`, so the tool does not tell an agent
whether another agent's private entry exists. A path of the wrong shape is refused before the store is asked
(:func:`_record_path`), and the same rules run a second time on the canonical target the OS resolves the path to
(:meth:`ReadRecordTool._canonical_target`): the first pass guards the spelling, the second the file, because a trailing dot,
an 8.3 name or a link leads to the file the plain spelling would. Marks (``tools/protocol.py``): :data:`NO_RECORD` is a policy
answer (``read_record refused: ``), the caller-input errors start ``read_record_invalid:``, so neither counts as a tool
defect. A read that raised, a store with no ``repo_path`` and a path the OS cannot resolve are the tool's own failures: they
get :data:`READ_FAULT`, unmarked, so a broken store stays visible to the defect detector. Recorded limit: that answer shows
only that something at that path failed to read. One raise is an answer: ENAMETOOLONG from the store's read says that no file
can carry the name, so it gets :data:`NO_RECORD` and no warning (Linux caps one part of a path at 255 bytes, NAME_MAX, and
``Path.exists`` lets the error through).

DD-4 Bounded and stated, as ``read_page`` (BF-889): the text after the frontmatter comes in sections of
:data:`SECTION_CHARS`; each answer opens with the characters it holds, the total, and the next call or the end. An answer
is at most :data:`MAX_OUTPUT_CHARS`, below the agentic loop's shipped per-result bound (6,000), so the loop does not cut it.
BF-1139 (#1754): the whole text is masked before it is cut, and every offset and total counts the masked text. So no edge
splits a known value, and the executor's later masking changes no section. It can still lengthen the header, when the
record's own path holds a known value.
``_parse_offset`` mirrors ``agents/utility/web_agents._parse_offset`` (the tools layer does not import the agents layer).

DD-5 Every string this module authors is checked against ``decomposer._CAPABILITY_GAP_RE`` in the tests.

DD-6 Read-only: ``ToolPermission.READ``; no write path.
"""

from __future__ import annotations

import errno
import logging
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from probos.knowledge.records_store import record_is_readable
from probos.security.secret_masking import MASKING_FAILED_TEXT, PreMaskedResult, SecretMasker, mask_before_cut
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params

logger = logging.getLogger(__name__)

TOOL_ID = "read_record"
#: Characters of record text per answer. With the longest header it fits MAX_OUTPUT_CHARS (a test computes it).
SECTION_CHARS = 4000
#: An answer at most. Below ``agentic_loop.tool_result_max_chars`` as shipped (6,000; a test reads system.yaml).
MAX_OUTPUT_CHARS = 5000
MAX_PATH_CHARS = 256
_MAX_OFFSET = 999_999_999
_OFFSET_RE = re.compile(r"[0-9]{1,9}")
#: ``read_entry``'s unrestricted reader id (``records_store._UNRESTRICTED_READER``; a test holds the two equal).
_UNRESTRICTED_READER = "captain"
_ANONYMOUS: tuple[str, str] = ("", "")

ReaderResolver = Callable[[str], tuple[str, str]]

_HEADER_WHOLE = "[read_record: characters 0 to {total} of {total} of the record at {path}. This is the whole record.]"
_HEADER_MORE = (
    "[read_record: characters {start} to {end} of {total} of the record at {path}. More follows: call read_record "
    "again with the same path and offset={end} to read the next section.]"
)
_HEADER_END = (
    "[read_record: characters {start} to {end} of {total} of the record at {path}. This section reaches the end of "
    "the record.]"
)
_HEADER_EMPTY = "[read_record: the record at {path} has no text after its frontmatter (0 characters).]"

# tools/protocol.py: a result that starts with ``read_record_invalid:`` (the caller's input was wrong) or
# ``read_record refused: `` (the policy answered as designed) is not counted as a tool defect. READ_FAULT has neither mark.
NO_RECORD = (
    "read_record refused: no record at {path} is open to you. The path is relative to Ship's Records, as an "
    "oracle_query entry names it (for example notebooks/<callsign>/<topic>.md). Check it, or search with oracle_query."
)
INVALID_PATH = (
    "read_record_invalid: path must name one Ship's Records entry relative to the records root: parts joined by /, "
    "ending in .md, with no ':' and no part that starts with a dot, and nothing under _archived. For example "
    "notebooks/<callsign>/<topic>.md, as an oracle_query entry names it."
)
INVALID_OFFSET = "read_record_invalid: offset must be a whole number of 0 or more. Leave it out to read from the start."
UNKNOWN_PARAMETER = "read_record_invalid: this tool takes only path and offset; remove any other parameter."
PAST_END = (
    "read_record_invalid: offset={offset} is at or past the end of the record at {path} ({total} characters). Use an "
    "offset from the last section's header, or leave it out to read from the start."
)
READ_FAULT = "read_record: Ship's Records could not read {path} just now; this is a fault, not an answer about the record."


def _record_path(raw: object) -> str | None:
    """The records-relative path ``raw`` names, or None when its shape is refused (DD-3)."""
    if type(raw) is not str:
        return None
    path = raw.strip()
    if not path or len(path) > MAX_PATH_CHARS or not path.isprintable():
        return None
    if "\\" in path or ":" in path:
        return None
    parts = path.split("/")
    if any(not part or part.startswith(".") for part in parts):
        return None
    if parts[0].lower() == "_archived" or not path.lower().endswith(".md"):
        return None
    return path


def record_path_accepted(raw: object) -> bool:
    """BF-1015 S2 (#1904): True when this tool accepts ``raw``, exactly as given, as its ``path`` (DD-3).

    oracle_query's cut notice names read_record only for such a path, so the call it suggests is not refused for
    the path's shape. A path accepted only after stripping is refused here: the notice prints it unstripped.
    """
    return type(raw) is str and _record_path(raw) == raw


def _parse_offset(raw: object) -> int | None:
    """``offset`` in characters, >= 0; absent or blank is 0; anything else that is not a whole number is None."""
    if raw is None:
        return 0
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if 0 <= raw <= _MAX_OFFSET else None
    if isinstance(raw, float):
        return int(raw) if raw.is_integer() and 0 <= raw <= _MAX_OFFSET else None
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return 0
        if _OFFSET_RE.fullmatch(stripped):
            return int(stripped)
    return None


def _header(path: str, start: int, end: int, total: int) -> str:
    if total == 0:
        return _HEADER_EMPTY.format(path=path)
    if start == 0 and end >= total:
        return _HEADER_WHOLE.format(path=path, total=total)
    if end < total:
        return _HEADER_MORE.format(path=path, start=start, end=end, total=total)
    return _HEADER_END.format(path=path, start=start, end=end, total=total)


def _elapsed(started: float) -> float:
    return (time.monotonic() - started) * 1000.0


class _ReadFault(Exception):
    """The tool's own reading failed, which is not an answer about the record: the caller gets READ_FAULT (DD-3)."""


class ReadRecordTool:
    """Read-only, sectioned read of one Ship's Records entry. Satisfies the AD-423a ``Tool`` protocol structurally.

    Constructed with the records store and BF-679's reader resolver (constructor injection), as ``PublishFindingTool``.
    """

    def __init__(
        self,
        *,
        records_store: Any,
        reader_resolver: ReaderResolver,
        secret_masker_fn: Callable[[], SecretMasker | None] | None = None,
    ) -> None:
        self._records = records_store
        self._resolve_reader = reader_resolver
        # BF-1139: asked at each call, because the runtime builds its masker after this tool. None masks nothing.
        self._secret_masker_fn = secret_masker_fn

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Read Record"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        return (
            "Read one Ship's Records entry whole, by its path relative to the records root, for example "
            "notebooks/<callsign>/<topic>.md. An oracle_query entry from Ship's Records names its path. Read-only. "
            f"Text comes back in sections of {SECTION_CHARS:,} characters; each section opens with a line giving the "
            "characters it holds and the total, and either the call for the next section or that it is the end. "
            "You read what Ship's Records lets you read: your own entries, your department's, and the ship's."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["path"],
            "properties": {
                "path": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_PATH_CHARS,
                    "description": "The entry's path relative to Ship's Records, e.g. notebooks/<callsign>/<topic>.md.",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Where to start, in characters of the entry's text; take it from the last header.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {
            "type": "string",
            "description": "A header line giving the section's characters and the total, then the section's text.",
        }

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        started = time.monotonic()
        if refuse_undeclared_params(self, params) is not None:
            return ToolResult(error=UNKNOWN_PARAMETER, duration_ms=_elapsed(started))
        raw = params if type(params) is dict else {}
        path = _record_path(raw.get("path"))
        if path is None:
            return ToolResult(error=INVALID_PATH, duration_ms=_elapsed(started))
        offset = _parse_offset(raw.get("offset"))
        if offset is None:
            return ToolResult(error=INVALID_OFFSET, duration_ms=_elapsed(started))
        reader_id, reader_department = self._reader(context)
        try:
            found = await self._readable_text(path, reader_id, reader_department)
        except _ReadFault:
            return ToolResult(error=READ_FAULT.format(path=path), duration_ms=_elapsed(started))
        if found is None:
            return ToolResult(error=NO_RECORD.format(path=path), duration_ms=_elapsed(started))
        canonical, text = found
        masker = self._secret_masker_fn() if self._secret_masker_fn is not None else None
        masked = await mask_before_cut(masker, text)  # BF-1139: every offset below counts the masked text
        if masked.failed:
            return PreMaskedResult(error=MASKING_FAILED_TEXT, duration_ms=_elapsed(started), masking_failed=True)
        text = masked.text
        total = len(text)
        if offset > 0 and offset >= total:
            return PreMaskedResult(
                error=PAST_END.format(offset=offset, path=canonical, total=total), duration_ms=_elapsed(started),
                masked_names=masked.names,
            )
        end = min(offset + SECTION_CHARS, total)
        header = _header(canonical, offset, end, total)
        output = f"{header}\n\n{text[offset:end]}" if total else header
        return PreMaskedResult(
            output=output, duration_ms=_elapsed(started), metadata={"start": offset, "end": end, "total": total},
            masked_names=masked.names,
        )

    def _reader(self, context: Any) -> tuple[str, str]:
        """DD-2: (reader_id, reader_department) for the calling agent; the anonymous reader when it cannot be named."""
        agent_id = context.get("agent_id") if type(context) is dict else None
        if type(agent_id) is not str or not agent_id:
            return _ANONYMOUS
        try:
            resolved = self._resolve_reader(agent_id)
        except Exception:
            logger.warning(
                "BF-1015: records reader resolution raised for agent %s; read_record reads as the anonymous reader",
                agent_id, exc_info=True,
            )
            return _ANONYMOUS
        if type(resolved) is not tuple or len(resolved) != 2:
            return _ANONYMOUS
        reader_id, reader_department = resolved
        if type(reader_id) is not str or type(reader_department) is not str or not reader_id:
            return _ANONYMOUS
        if reader_id == _UNRESTRICTED_READER:
            logger.warning(
                "BF-1015: agent %s resolved to the unrestricted records reader; read_record reads as the anonymous "
                "reader", agent_id,
            )
            return _ANONYMOUS
        return reader_id, reader_department

    def _canonical_target(self, path: str) -> str | None:
        """DD-3: the records-relative path ``path`` leads to on disk, or None when that target lies outside the records
        tree or fails the shape rules. The rules run on the canonical path as it is: they trim outer whitespace, and a
        trimmed path would name another file. Raises :class:`_ReadFault` when the store names no root or the path cannot
        be resolved."""
        try:
            root = getattr(self._records, "repo_path", None)
        except Exception:
            logger.warning("BF-1015: read_record could not read the records store's repo_path", exc_info=True)
            raise _ReadFault from None
        if root is None:
            logger.warning("BF-1015: the records store names no repo_path; read_record cannot tell where %s leads", path)
            raise _ReadFault
        try:
            base = Path(root).resolve()
            resolved = (base / path).resolve()
        except Exception:
            logger.warning("BF-1015: read_record could not resolve %s", path, exc_info=True)
            raise _ReadFault from None
        try:
            relative = resolved.relative_to(base)
        except ValueError:
            return None
        canonical = relative.as_posix()
        return canonical if _record_path(canonical) == canonical else None

    async def _readable_text(self, path: str, reader_id: str, reader_department: str) -> tuple[str, str] | None:
        """DD-1, DD-3: (canonical path, text) when this reader may read the entry, else None (one answer for every
        refusal). Raises :class:`_ReadFault` when the tool's own reading fails."""
        target = self._canonical_target(path)
        if target is None:
            return None
        try:
            entry = await self._records.read_entry(target, reader_id, reader_department)
        except Exception as exc:
            if isinstance(exc, OSError) and exc.errno == errno.ENAMETOOLONG:
                return None  # no file can carry a name this long here, so there is no such record
            logger.warning(
                "BF-1015: read_record could not read %s for reader %r; answered with a fault", target, reader_id,
                exc_info=True,
            )
            raise _ReadFault from None
        if type(entry) is not dict:
            return None
        frontmatter = entry.get("frontmatter")
        content = entry.get("content")
        if not isinstance(frontmatter, dict) or type(content) is not str:
            return None
        if not record_is_readable(
            frontmatter, scope="fleet", reader_id=reader_id, reader_department=reader_department,
        ):
            return None
        return target, content
