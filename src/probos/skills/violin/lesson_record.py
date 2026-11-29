"""AD-1378 S2 — the lesson record: render, parse and recording refs (pure, standard library only).

A lesson record is one Markdown entry: a heading, a framing line, a table of rounds and one fenced ``json`` block,
which is the authority. ``render_lesson`` writes it from the lesson's state and is idempotent; ``parse_lesson``
reads the block back, or says plainly why it cannot; ``recording_ref`` is the only way a recording enters the record,
and it holds ids and figures, never a path. Contract: section 5 of ``prompts/ad-1378-s2-the-lesson-loop.md``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone, tzinfo
from typing import Any

FORMAT = "probos.music.lesson"
VERSION = 1
LABEL = "creative/music"
SKILL = "violin_by_ear"
VOICE = "playing a synthesizer voice"
CAPTAIN_LABEL = "The Captain's violin"
NOT_ATTRIBUTED = "not attributed"
REASON_MAX = 300  # the wire's cap on a worker's write-error detail

_FENCE = re.compile(r"^```json[ \t]*\r?\n(.*?)\r?\n```[ \t]*\r?$", re.MULTILINE | re.DOTALL)
# A worker's write error can name the file it failed on, so every kind of path is replaced before it is kept.
_PATHS = (
    # a quoted name with a separator, as an OSError prints it; the quotes stay
    (re.compile(r"""(['"])[^'"]*[\\/][^'"]*\1"""), r"\1<path>\1"),
    (re.compile(r"(?:[A-Za-z]:[\\/]|\\\\)\S*"), "<path>"),  # a drive or UNC path
    (re.compile(r"(?<![\w.:/\\])/(?:[^\s/]+/)*[^\s/]+"), "<path>"),  # an absolute POSIX path
    # last: any token still holding a separator (a relative path, or the rest of a path with spaces in it)
    (re.compile(r"\S*[\\/]\S*"), "<path>"),
)
_REQUIRED_TEXT = ("lesson_id", "agent_id", "phrase_key", "started_at")
_TABLE_HEAD = (
    "| Round | Attempt note errors | Retry note errors | Median onset error (ms) | Verdict |",
    "|---|---|---|---|---|",
)


@dataclass(frozen=True)
class RecordProblem:
    """Why a lesson record cannot be read: a short ``reason`` code and a plain ``detail`` sentence."""

    reason: str
    detail: str


def agent_label(callsign: str) -> str:
    """How her synthesizer is named wherever it is shown: she plays a synthesizer voice, not a violin."""
    return f"{callsign}, {VOICE}"


def render_lesson(state: Mapping[str, Any], *, tz: tzinfo | None = None) -> str:
    """The Markdown record for a lesson's state; ``state`` is the record's JSON object.

    The same state always renders the same text, and the state is not changed. The constant header fields
    (``format``, ``v``, ``label``, ``skill``, ``framing``) are written by this function. ``tz`` is the zone the
    heading's date is local to (the machine's own when ``None``). Raises ``ValueError`` for a state without its
    ``callsign``, ``phrase_label`` or ``started_at``, or whose JSON cannot be written.
    """
    for key in ("callsign", "phrase_label", "started_at"):
        if not (isinstance(state.get(key), str) and state[key]):
            raise ValueError(f"a lesson record needs its {key}")
    header = {
        "format": FORMAT,
        "v": VERSION,
        "label": LABEL,
        "skill": SKILL,
        "framing": agent_label(state["callsign"]),
    }
    record = {**header, **{key: value for key, value in state.items() if key not in header}}
    date = _local_date(state["started_at"], tz)
    heading = f"# {agent_label(state['callsign'])}: lesson {date}, {state['phrase_label']}"
    timeline_id = state.get("timeline_id")
    timeline = timeline_id[:8] if isinstance(timeline_id, str) and timeline_id else NOT_ATTRIBUTED
    framing = f"A lesson record of the crew of timeline {timeline}: a record, not a memory."
    block = json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False)
    lines = [_one_line(heading), "", _one_line(framing), "", *_table(state.get("rounds") or []), ""]
    return "\n".join([*lines, "```json", block, "```", ""])


def parse_lesson(text: str) -> dict[str, Any] | RecordProblem:
    """The record's JSON object, or a ``RecordProblem`` saying why the text is not a lesson record we can read."""
    if not isinstance(text, str):
        return RecordProblem("not_text", "A lesson record is text.")
    blocks = _FENCE.findall(text)
    if not blocks:
        return RecordProblem("no_json_block", "The record has no fenced json block.")
    if len(blocks) > 1:
        return RecordProblem("several_json_blocks", f"The record has {len(blocks)} json blocks; it holds exactly one.")
    try:
        data = json.loads(blocks[0])
    except ValueError as error:
        return RecordProblem("invalid_json", f"The record's json block does not parse: {error}.")
    if not isinstance(data, dict):
        return RecordProblem("not_an_object", "The record's json block is not an object.")
    if data.get("format") != FORMAT:
        return RecordProblem("wrong_format", f"The record's format is {data.get('format')!r}, not {FORMAT!r}.")
    version = data.get("v")
    if type(version) is not int or version != VERSION:
        return RecordProblem("unsupported_version", f"The record is version {version!r}; this reader knows {VERSION}.")
    for key in _REQUIRED_TEXT:
        if not (isinstance(data.get(key), str) and data[key]):
            return RecordProblem("missing_field", f"The record has no {key}.")
    if data.get("status") not in ("open", "closed"):
        return RecordProblem("missing_field", "The record's status is neither open nor closed.")
    if not isinstance(data.get("rounds"), list):
        return RecordProblem("missing_field", "The record has no list of rounds.")
    return data


def recording_ref(
    meta: Any, *, error: Mapping[str, Any] | str | None = None, tz: tzinfo | None = None
) -> dict[str, Any]:
    """The record's reference to one recording: ids and figures, never a path.

    ``meta`` is the recording's sidecar, as a mapping or an object with the same fields, or ``None`` when no
    recording was kept; ``error`` (the worker's ``{"error", "detail"}`` or a string) is the reason it was not
    kept, read only when ``meta`` is ``None``, with any path in it replaced by ``<path>``. A removed recording keeps
    its figures and says "removed by the Captain on <local date>"; one whose file is still to be unlinked says
    ``pending_unlink``.
    """
    if meta is None:
        return _ref(None, None, None, None, "not_kept", _reason(error), None, None)
    removed_at = _field(meta, "removed_by_captain_at")
    if not removed_at:
        status, stamp, note = "kept", None, None
    else:
        status = "pending_unlink" if _field(meta, "pending_unlink") else "removed"
        stamp = removed_at if isinstance(removed_at, str) else _utc_stamp(removed_at)
        note = f"removed by the Captain on {_local_date(removed_at, tz)}"
    return _ref(
        _field(meta, "recording_id"),
        _field(meta, "kind"),
        _field(meta, "seconds"),
        _field(meta, "sha256"),
        status,
        None,
        stamp,
        note,
    )


def _ref(
    recording_id: Any,
    kind: Any,
    seconds: Any,
    sha256: Any,
    status: str,
    reason: str | None,
    removed_at: str | None,
    removed_note: str | None,
) -> dict[str, Any]:
    return {
        "recording_id": recording_id,
        "kind": kind,
        "seconds": seconds,
        "sha256": sha256,
        "status": status,
        "reason": reason,
        "removed_by_captain_at": removed_at,
        "removed_note": removed_note,
    }


def _reason(error: Mapping[str, Any] | str | None) -> str | None:
    if error is None:
        return None
    if isinstance(error, Mapping):
        parts = [str(error[key]) for key in ("error", "detail") if error.get(key)]
        text = ": ".join(parts)
    else:
        text = str(error)
    text = _one_line(text)
    for pattern, replacement in _PATHS:
        text = pattern.sub(replacement, text)
    return text[:REASON_MAX] or None


def _table(rounds: Any) -> list[str]:
    rows = [
        "| {} | {} | {} | {} | {} |".format(
            _cell(_dig(item, "round")),
            _cell(_dig(item, "attempt", "measured", "stats", "note_errors")),
            _cell(_dig(item, "retry", "measured", "stats", "note_errors")),
            _cell(_dig(item, "attempt", "measured", "stats", "median_abs_onset_ms")),
            _cell(_dig(item, "verdict", "status")),
        )
        for item in rounds
    ]
    return [*_TABLE_HEAD, *rows]


def _cell(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.0f}"
    return _one_line(str(value)).replace("|", "/")


def _dig(item: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(item, Mapping):
            return None
        item = item.get(key)
    return item


def _field(meta: Any, name: str) -> Any:
    return meta.get(name) if isinstance(meta, Mapping) else getattr(meta, name, None)


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _moment(value: Any) -> datetime:
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        moment = datetime.fromtimestamp(value, tz=timezone.utc)
    else:
        moment = datetime.fromisoformat(str(value))
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def _local_date(value: Any, tz: tzinfo | None) -> str:
    return _moment(value).astimezone(tz).date().isoformat()


def _utc_stamp(value: Any) -> str:
    return _moment(value).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
