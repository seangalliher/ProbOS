"""AD-1378 S2b L6b1 (#1935): the skill nature ledger: the skills a crew member proved, kept for the crew that follows (D23, P19).

``<data_dir>/skill-nature/ledger.jsonl`` holds one JSON line per passed by-ear qualification: the slot (her agent id), the skill, the level
she reached, the lesson and take ids that proved it, the model she ran on and the row it replaces; never her notes, her words or a
recording. Only ``probos reset --clean-slate`` removes it; no reset tier touches it, and nothing here ever reads it back into the reset.

* **Append-only.** ``append`` adds a line. The module has no call that rewrites, truncates, replaces, renames or deletes (a test reads
  its source to say so). A torn last line (a crash mid-append) is ended by the next append's newline and never repaired.
* **Total over content.** A line that is not a valid row (bytes, JSON, shape or size) is skipped and counted; one WARNING per read gives
  the counts and at most ten line numbers, never a line's content. A read raises only ``OSError``; ``append`` raises ``ValueError`` for a
  row the reader would not accept.
* **No links.** A link, a junction or the wrong kind of node at the directory or the file is refused with ``OSError`` and never
  followed. The rule is the reset's own, the same two clauses carried here (AD-1341 S6 A4): a symlink by its mode, a junction by its
  reparse tag; ``None`` only for absence, every other ``OSError`` raised, nothing resolved. It is not imported from
  ``probos.knowledge.records_snapshot``, which S6's census keeps to the command line, so this module is stdlib only.
* **One lock per ledger.** The I/O is synchronous, run in a worker thread (``asyncio.to_thread``), and each call, ``append`` and ``rows``
  alike, takes the ledger's ``threading.Lock`` inside the thread and holds it to its end (a read's parse and its WARNING included), so
  calls are serialised and none needs closing. A caller cancelled while its worker runs leaves the call to finish whole (an append's row
  may still land, a read may still run to its end) and the next call waits for it; one cancelled before its worker started does nothing.
  Keep one ledger object per data directory: the lock belongs to the object.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import re
import secrets
import stat
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

SKILL_NATURE_DIR = "skill-nature"
LEDGER_FILE = "ledger.jsonl"
FORMAT = "probos.skill.nature"
VERSION = 1
#: The longest line, its newline included: ``append`` refuses a longer row and a read skips a longer line.
MAX_LINE_BYTES = 16384
ROW_KINDS = ("proven", "requalified")
#: ``nat-YYYYMMDDTHHMMSSZ-<8 hex>``; match with ``fullmatch``.
ROW_ID_RE = re.compile(r"nat-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}")

#: ``skill_framework.ProficiencyLevel``'s seven levels, FOLLOW to SHAPE; this module imports none of the skill machinery.
_LEVELS = range(1, 8)
_ROW_KEYS = frozenset(
    ("format", "v", "row_id", "kind", "skill_id", "agent_type", "slot_id", "proficiency", "proven", "model", "supersedes")
)
_PROVEN_KEYS = ("agent_id", "callsign", "timeline_id", "qualification", "score", "lesson_id", "take_ids", "at")
_PROVEN_TEXTS = ("agent_id", "callsign", "timeline_id", "qualification", "lesson_id", "at")
_MODEL_KEYS = ("provider", "name")
_REPORTED_LINES = 10
# A junction's reparse tag: IO_REPARSE_TAG_MOUNT_POINT's documented value (MS-FSCC 2.1.2.1). The ``stat`` module has that name on Windows builds
# only. This module carries the reset's own link rule, ``probos.knowledge.records_snapshot.is_link_status`` (AD-1341 S6 A4), as
# ``cognitive/builder_paths.py`` does, and does not import it: S6's census keeps every service out of that module. Searching for
# ``records_snapshot`` finds every copy of the rule.
_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003


def new_row_id(now: float) -> str:
    """``nat-<UTC stamp of now>-<8 hex>``, which ``ROW_ID_RE`` matches."""
    return f"nat-{datetime.fromtimestamp(now, UTC):%Y%m%dT%H%M%SZ}-{secrets.token_hex(4)}"


def _is_row_id(value: object) -> bool:
    return isinstance(value, str) and ROW_ID_RE.fullmatch(value) is not None


def _text(mapping: Mapping[str, Any], key: str) -> str:
    value = mapping[key]
    if not isinstance(value, str) or not value:
        raise ValueError(f"{key} is a non-empty string")
    return value


def _is_finite_number(value: object) -> bool:
    """An ``int`` or ``float`` that is not a ``bool`` and converts to a finite float (an ``int`` beyond float range does not)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _plain(value: Any) -> Any:
    """``value`` with every mapping a ``dict`` and every list or tuple a ``list``, copied, so a row's own containers are never lent out."""
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _checked_proven(proven: object) -> dict[str, Any]:
    if not isinstance(proven, dict) or proven.keys() != set(_PROVEN_KEYS):
        raise ValueError(f"proven holds exactly {', '.join(_PROVEN_KEYS)}")
    for key in _PROVEN_TEXTS:
        _text(proven, key)
    if not _is_finite_number(proven["score"]):
        raise ValueError("proven.score is a finite number")
    take_ids = proven["take_ids"]
    if not isinstance(take_ids, list) or any(not isinstance(item, str) or not item for item in take_ids):
        raise ValueError("proven.take_ids is a list of non-empty strings")
    return {key: list(proven[key]) if key == "take_ids" else proven[key] for key in _PROVEN_KEYS}


def _checked_model(model: object) -> dict[str, str] | None:
    if model is None:
        return None
    if not isinstance(model, dict) or model.keys() != set(_MODEL_KEYS):
        raise ValueError(f"model is null or holds exactly {', '.join(_MODEL_KEYS)}")
    return {key: _text(model, key) for key in _MODEL_KEYS}


@dataclass(frozen=True)
class NatureRow:
    """One proven skill (v1): ``skill_id`` proven at ``proficiency`` in ``slot_id``'s lineage, a ``proven`` first or ``requalified`` row.

    ``proven`` holds exactly ``agent_id``, ``callsign``, ``timeline_id``, ``qualification``, ``score``, ``lesson_id``, ``take_ids`` and
    ``at``. ``model`` is the ``{"provider", "name"}`` she ran on, or ``None`` when it was not recorded (a successor then re-qualifies).
    ``supersedes`` is the row id a ``requalified`` row replaces; no row is ever rewritten, the ledger only grows. The object is not
    validated on construction: ``from_dict`` and ``SkillNatureLedger.append`` are the two places a row is checked.
    """

    row_id: str
    kind: str
    skill_id: str
    agent_type: str
    slot_id: str
    proficiency: int
    proven: Mapping[str, Any]
    model: Mapping[str, str] | None
    supersedes: str | None

    @classmethod
    def from_dict(cls, obj: object) -> NatureRow:
        """The row a parsed JSON object holds, copied. ``ValueError`` unless it is exactly a v1 row; the message names a key, never a value."""
        if not isinstance(obj, dict):
            raise ValueError("a nature row is a JSON object")
        if obj.get("format") != FORMAT or type(obj.get("v")) is not int or obj["v"] != VERSION:
            raise ValueError(f"a nature row is {FORMAT} v{VERSION}")
        if obj.keys() != _ROW_KEYS:
            raise ValueError("a v1 nature row holds exactly its keys")
        if not _is_row_id(obj["row_id"]):
            raise ValueError("row_id is a nat-<stamp>-<8 hex> id")
        if obj["supersedes"] is not None and not _is_row_id(obj["supersedes"]):
            raise ValueError("supersedes is a row id or null")
        if obj["kind"] not in ROW_KINDS:
            raise ValueError(f"kind is one of {', '.join(ROW_KINDS)}")
        proficiency = obj["proficiency"]
        if not isinstance(proficiency, int) or isinstance(proficiency, bool) or proficiency not in _LEVELS:
            raise ValueError("proficiency is an int from 1 to 7")
        return cls(
            row_id=obj["row_id"],
            kind=obj["kind"],
            skill_id=_text(obj, "skill_id"),
            agent_type=_text(obj, "agent_type"),
            slot_id=_text(obj, "slot_id"),
            proficiency=proficiency,
            proven=_checked_proven(obj["proven"]),
            model=_checked_model(obj["model"]),
            supersedes=obj["supersedes"],
        )

    def as_dict(self) -> dict[str, Any]:
        """The JSON object a line holds, ``format`` and ``v`` first; fresh containers, whatever the row holds (``append`` validates)."""
        return {
            "format": FORMAT,
            "v": VERSION,
            "row_id": self.row_id,
            "kind": self.kind,
            "skill_id": self.skill_id,
            "agent_type": self.agent_type,
            "slot_id": self.slot_id,
            "proficiency": self.proficiency,
            "proven": _plain(self.proven),
            "model": _plain(self.model),
            "supersedes": self.supersedes,
        }


def _parse_line(segment: bytes) -> NatureRow:
    """The row on one line (its newline not included). ``ValueError`` for anything else: over the cap, not UTF-8, not JSON, not a v1 row."""
    if len(segment) + 1 > MAX_LINE_BYTES:
        raise ValueError("a line is at most MAX_LINE_BYTES")
    try:
        obj = json.loads(segment.decode("utf-8"))
    except RecursionError as exc:  # nested deeper than the interpreter reads: bytes, not a row
        raise ValueError("JSON nested too deeply") from exc
    return NatureRow.from_dict(obj)


def _encode(row: NatureRow) -> bytes:
    """The line ``row`` is written as, newline included. ``ValueError`` unless the reader accepts exactly these bytes."""
    try:
        text = json.dumps(row.as_dict(), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        line = (text + "\n").encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError(f"the row cannot be written as a JSON line ({type(exc).__name__})") from exc
    _parse_line(line[:-1])
    return line


def _lstat_or_none(path: Path) -> os.stat_result | None:
    """``os.lstat(path)``, never following a link; None only when nothing is there.

    Any other ``OSError`` propagates: a path that cannot be inspected is never taken for a missing one (AD-1341 S6 A-F1).
    """
    try:
        return os.lstat(path)
    except FileNotFoundError:
        return None


def _is_a_link(status: os.stat_result) -> bool:
    """Whether an ``os.lstat`` result is that of a symlink or, on Windows, of a junction (a mount point): a name a path can go through to somewhere else.

    It names nothing a POSIX build's ``stat`` lacks: a POSIX status has no ``st_reparse_tag`` and is judged by its mode.
    """
    return stat.S_ISLNK(status.st_mode) or getattr(status, "st_reparse_tag", 0) == _IO_REPARSE_TAG_MOUNT_POINT


def _checked(path: Path, *, want_directory: bool) -> os.stat_result | None:
    """``lstat`` of ``path``, never followed: None when nothing is there; ``OSError`` for a link, a junction or the wrong kind of node."""
    status = _lstat_or_none(path)
    if status is None:
        return None
    if _is_a_link(status):
        raise OSError(f"{path} is a link or junction; the skill nature ledger is never read or written through one")
    if not (stat.S_ISDIR if want_directory else stat.S_ISREG)(status.st_mode):
        raise OSError(f"{path} is not {'a directory' if want_directory else 'a regular file'}; the skill nature ledger refuses it")
    return status


def _ends_with_newline(path: Path) -> bool:
    """Whether the last byte of the non-empty file at ``path`` is a newline."""
    with open(path, "rb") as handle:
        handle.seek(-1, os.SEEK_END)
        return handle.read(1) == b"\n"


def _append(lock: threading.Lock, path: Path, line: bytes) -> None:
    """Write ``line`` after the ledger's last line, ending a torn last line first; flushed and fsynced before it returns."""
    with lock:
        directory = path.parent
        if _checked(directory, want_directory=True) is None:
            directory.mkdir(exist_ok=True)  # no parents: the data directory is the vessel's
        status = _checked(path, want_directory=False)
        ended = status is None or status.st_size == 0 or _ends_with_newline(path)
        with open(path, "ab") as handle:
            handle.write(line if ended else b"\n" + line)
            handle.flush()
            os.fsync(handle.fileno())


def _read(lock: threading.Lock, path: Path, skill_id: str | None) -> list[NatureRow]:
    """Every valid row in file order (those of ``skill_id`` when given); the invalid lines are counted, reported once and skipped."""
    with lock:  # the whole read, its parse and its WARNING included: a caller cancelled mid-read leaves it to finish and the next call waits
        if _checked(path.parent, want_directory=True) is None or _checked(path, want_directory=False) is None:
            return []
        data = path.read_bytes()
        rows: list[NatureRow] = []
        malformed: list[int] = []
        torn: list[int] = []
        segments = data.split(b"\n")
        for number, segment in enumerate(segments, start=1):
            last = number == len(segments)
            if last and not segment:  # the file ends with a newline, or is empty
                break
            try:
                rows.append(_parse_line(segment))
            except ValueError:
                (torn if last else malformed).append(number)
        if malformed or torn:
            reported = ", ".join(str(number) for number in sorted([*malformed, *torn])[:_REPORTED_LINES])
            logger.warning(
                "AD-1378 S2b: the skill nature ledger %s holds %d malformed line(s) and %d torn last line(s); they are skipped and never "
                "rewritten (line numbers, at most %d: %s)",
                path, len(malformed), len(torn), _REPORTED_LINES, reported,
            )
        return [row for row in rows if skill_id is None or row.skill_id == skill_id]


class SkillNatureLedger:
    """The append-only ledger over ``path`` (``<data_dir>/skill-nature/ledger.jsonl``). Constructing it touches no file."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()

    async def append(self, row: NatureRow) -> None:
        """Add ``row`` as the ledger's last line, flushed and fsynced. ``ValueError``, with nothing written (not even the directory),
        unless the reader would accept the row's line; ``OSError`` for a link, a junction or the wrong kind of node at the directory or
        the file, and for a failed write or sync (the row may then be in the file, whole or torn, so the writer does not retry)."""
        line = _encode(row)
        await asyncio.to_thread(_append, self._lock, self._path, line)

    async def rows(self, *, skill_id: str | None = None) -> list[NatureRow]:
        """Every valid row in file order, those of ``skill_id`` when given: ``[]`` when there is no ledger (nothing is created). A line
        that is not a valid row is skipped and reported (one WARNING); ``OSError`` for a link, a junction, the wrong kind of node or a
        failed read."""
        return await asyncio.to_thread(_read, self._lock, self._path, skill_id)

    async def latest(self, *, slot_id: str, skill_id: str) -> NatureRow | None:
        """The last valid row in file order for ``slot_id`` and ``skill_id``, or ``None``; the failures of ``rows``."""
        for row in reversed(await self.rows(skill_id=skill_id)):
            if row.slot_id == slot_id:
                return row
        return None
