"""AD-1332 S2 (#1535): the per-turn net diff of the native build.

A turn is one ``AgenticLoop.run``. ``NativeBuilderHarness.run_build`` arms a :class:`TurnDiffTracker` on its loop
through ``AgenticLoop.turn_diff`` (a data descriptor, so the loop gains no method and no constructor keyword). Before
each ``write_file``, ``edit_file`` or ``apply_patch`` call runs, the loop asks ``tracks`` (a set test, on the event
loop) and hands only such a call to the tracker in a worker thread; the tracker asks the registered tool for the files
the call names and records each file it has not seen this turn as that file's baseline. After the call the loop hands
it the result: a result without an error marks the call's files succeeded; one with an error, one that cannot be read,
or a call whose invocation raised (``note_raised``) marks them failed. When the run ends, the harness runs ``finish`` in
a worker thread: it
reads each file again and compares it with its baseline. The disk is read again, not taken from the tools, because
``write_file`` and ``edit_file`` report no change of their own.

What enters the diff:
- A file is read only when ``read_file``'s read policy (``file_access.ReadFloor``) admits it, asked before the first
  read and again before the last. The policy is composed again for each call's first reads and again at the end, so a
  change of its roots during the turn applies. A path the policy refuses is listed as withheld: none of its content
  and no hash is read or recorded, whichever tool wrote it (``write_file`` and ``edit_file`` apply no read policy of
  their own). A policy that cannot be composed or asked withholds the path and makes the diff incomplete.
- Text is shown only for a file that a call returned without an error for and that no call naming it returned an
  error for. Each of the three tools succeeds only after its write rules let the path through, so a path those rules
  refuse never shows text. Any other change (a failed call that left bytes behind, whatever succeeded around it, or
  another writer) shows its two hashes only.
- Every string handed out (each path, hash, diff and note, the problems, the coverage sentence, the rendered text,
  and every note, problem and marker a bound adds) ends with a masking step, with the run's ``SecretMasker`` when it
  has one (rule 1: build the string first, mask it last, and check every mask). Every mask is checked settled (v6,
  R6-1): one more pass leaves its result unchanged, since a successful pass can build a value of its own next to the
  placeholder that replaced another. A string that is cut is masked before the cut too, so a cut never splits a value;
  a string built from masked parts (a shortened or numbered path, the rendered text) is masked again as its last step
  and must then be within its bound. The one exemption is a diff cut to its head in ``_bounded``, a head of masked
  text, which no join follows. A pass the masker reports failed
  (``MaskOutcome.failed``), a masker that raises, or a check that fails gives ``MASK_FAILED_TEXT`` in place of the
  string and makes the diff incomplete (``MASK_PROBLEM``); the constants of a failed masking, the status words and
  any empty diff hold no data, handed out as is. The masker is taken with its own protocol (``_TextMasker``), so no
  caller turns its answer into a plain string (round 4, R4-1). The absolute paths stay inside the tracker, and no log
  line carries a path, content or an exception's text: a failure is logged with a constant step label and the
  exception's type name (``_logged``).
- A file whose first read raised, its key computed, stays tracked with an unrecorded baseline: it is shown withheld,
  with no hash and no text, and a later call does not replace that baseline (rule 3, R5-1). A target whose key cannot
  be computed is a problem only.
- The diff is the disk's: a change another writer makes to a tracked file during the turn is part of it.
- ``finish`` drops every byte it read before it returns.

Form. One entry per changed file, sorted by its shown path, relative to the work directory (a path outside it is shown
whole): its status (added, deleted, modified, withheld), the SHA-256 of its bytes before and after, a unified diff of
its lines and notes. Lines are compared without their endings, so a CRLF file shows only the lines that changed; a
change of line endings, of a BOM or of the last line break is a note, and an added or deleted file notes a BOM, CRLF
or mixed endings and a missing last line break; the hashes show the bytes. A file that is not UTF-8 text, larger than
``MAX_TEXT_BYTES`` or longer than ``MAX_DIFF_LINES`` on either side, or past ``MAX_TURN_DIFF_LINES`` for the turn,
shows its hashes only. A file whose bytes are the same at the end as at its first touch has no entry, so a file changed
and changed back has none. A move is a deletion and an addition.

Bounds, so the hand-back fits the HXI's event stream (``ws_event_stream.py``): ``MAX_TRACKED_PATHS``,
``MAX_FILE_DIFF_CHARS``, ``MAX_TOTAL_DIFF_CHARS``, ``MAX_SHOWN_PATH_CHARS``, ``MAX_RENDER_CHARS`` and
``MAX_HANDBACK_BYTES``; every cut is flagged. A shortened path keeps the start of its whole path's SHA-256, every
shown path of a turn is unique (a later duplicate gets an ordinal, the numbered path masked again), and an entry whose
shown path differs from its relative path for any cause (shortened, numbered or changed by the mask) is flagged too.
``fit_handback`` fits a hand-back again into the bytes its carrier leaves (the build_generated event,
``routers/build.py``), in ``_fit``'s order: the text, then diffs from the last file, then files.

Not covered, and said as the last line of every rendering (``NOT_COVERED``), its room kept within every bound: a file
changed only by ``run_command`` or another writer, which no tracked call named.
No method of the tracker raises: a failure is logged, recorded as a problem and makes the diff incomplete. Each
``finish`` compares through its own ``_Comparison``; the tracker keeps the first touches, the outcomes and the
baselines' lifetime.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import logging
import os
import stat
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from probos.security.secret_masking import MaskOutcome

logger = logging.getLogger(__name__)

#: The tools whose calls are recorded; each id is also the name the model calls it by (``llm_function_name``).
TRACKED_TOOL_IDS = frozenset({"write_file", "edit_file", "apply_patch"})
#: The most files one turn tracks; a later file is not tracked and the diff says so.
MAX_TRACKED_PATHS = 64
#: A file larger than this on either side shows its hashes only; its bytes are hashed, not kept.
MAX_TEXT_BYTES = 1_048_576
#: The most lines on either side of one file that are compared; a longer file shows its hashes only. difflib's cost
#: grows with the product of the two sides (review round 1: 6.28 s for one file of 60,000 lines).
MAX_DIFF_LINES = 10_000
#: The most lines compared in one turn, both sides counted; a file past it shows its hashes only.
MAX_TURN_DIFF_LINES = 40_000
#: The most characters of one file's diff; a longer diff is cut at a line boundary.
MAX_FILE_DIFF_CHARS = 8_000
#: The most characters of diff text in one turn; a file past it shows its hashes only.
MAX_TOTAL_DIFF_CHARS = 24_000
#: The most characters of a shown path; a longer one keeps its start and its end around "...".
MAX_SHOWN_PATH_CHARS = 256
#: The most characters of the rendered text; a longer one is cut at a line break and says so.
MAX_RENDER_CHARS = 30_000
#: The most bytes of ``TurnDiff.to_dict()`` as UTF-8 JSON, measured as ``ws_event_stream._json_text`` measures a frame:
#: the bound of the harness's and the agent's result. The build_generated event fits it again into what that event's
#: own fields leave of the frame (``fit_handback``, called by ``routers/build.py``).
MAX_HANDBACK_BYTES = 98_304
NOT_COVERED = (
    "Files changed only by run_command or by another writer, and named by no write_file, edit_file or apply_patch "
    "call this turn, are not in this diff."
)
WITHHELD_NOTE = "read_file's read policy refuses this path, so none of its content and no hash is shown"
NOT_REGULAR_NOTE = "not a regular file, so it is not read"
UNCOMMITTED_NOTE = (
    "a write_file, edit_file or apply_patch call naming this file failed this turn, or none naming it succeeded, so "
    "only its hashes are shown"
)
POLICY_PROBLEM = "read_file's read policy could not be composed or asked; the files it was to judge are withheld"
OUTCOME_PROBLEM = "the result of one write call could not be read; its files show hashes only"
BUILD_PROBLEM = "the turn diff could not be built; its changes may be missing"
MASK_FAILED_TEXT = "withheld: this text could not be masked"
#: Round 3 (R3-7) and round 4 (R4-1): added once a masking pass failed or the masker raised. Not masked, as the
#: other constants of a failed masking are not (``MASK_FAILED_TEXT``, ``_FAILED_RENDER``, ``_FAILED_PATHS``): it
#: reports the mask's own failure and holds no path, content or exception text.
MASK_PROBLEM = "a string of the turn diff could not be masked; it is withheld"
#: Round 3 (R3-3): one target of a call could not be recorded; the call's other targets keep their keys.
RECORD_PROBLEM = "a file one write call names could not be recorded; its changes may be missing"
#: Round 3 (R3-4): an entry whose shown path an earlier entry already shows carries an ordinal.
RENAMED_NOTE = "another entry shows the same path, so this one carries an ordinal"
#: Rule 2 (v5, R5-3): the run's masking changed an entry's shown path, so the entry is flagged.
MASKED_PATH_NOTE = "the run's secret masking changed this path, so it is not shown as it is on disk"
#: Rule 3 (v5, R5-1): a file whose first read raised stays tracked, and nothing of it is shown.
UNRECORDED_NOTE = (
    "its bytes could not be read when a write call first named it, so none of its content and no hash is shown"
)
#: Rule 1 (v5): what a failed masking leaves, as constants that hold no path, content or exception text: the text
#: and its coverage line (``_rendered``), and a shown path when no masked ordinal is free (``_unique``).
_FAILED_RENDER = f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}"
_FAILED_PATHS = tuple(f"{MASK_FAILED_TEXT} [#{n}]" for n in range(1, MAX_TRACKED_PATHS + 2))
#: The most characters an ordinal adds to a shown path: ``_unique`` makes at most MAX_TRACKED_PATHS + 1 attempts.
_ORDINAL_CHARS = len(f" [#{MAX_TRACKED_PATHS + 2}]")
_BOM = b"\xef\xbb\xbf"
_CHUNK = 1_048_576


@dataclass(frozen=True)
class FileDiff:
    """One file of a turn's net change."""

    path: str
    status: str  # added | deleted | modified | withheld
    before_sha256: str | None
    after_sha256: str | None
    diff: str = ""
    notes: tuple[str, ...] = ()
    truncated: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "status": self.status,
            "before_sha256": self.before_sha256,
            "after_sha256": self.after_sha256,
            "diff": self.diff,
            "notes": list(self.notes),
            "truncated": self.truncated,
        }


@dataclass(frozen=True)
class TurnDiff:
    """A turn's net change on disk from its write_file, edit_file and apply_patch calls."""

    files: tuple[FileDiff, ...] = ()
    problems: tuple[str, ...] = ()
    text: str = ""  # the rendered text (``_assembled``), masked and bounded when it was made
    text_cut: bool = False  # whether that text was cut or left out
    not_covered: str = NOT_COVERED  # the coverage sentence, masked

    @property
    def complete(self) -> bool:
        return not self.problems

    @property
    def truncated(self) -> bool:
        """Whether an entry was cut; the text's own cut shows in ``to_dict()["truncated"]``."""
        return any(entry.truncated for entry in self.files)

    def render(self) -> str:
        """The text the review prompt and the hand-back carry."""
        return self.text

    def to_dict(self) -> dict[str, Any]:
        return {
            "files": [entry.to_dict() for entry in self.files],
            "complete": self.complete,
            "problems": list(self.problems),
            "truncated": self.truncated or self.text_cut,
            "not_covered": self.not_covered,
            "text": self.text,
        }


@dataclass(frozen=True)
class _Side:
    """A file as read at one moment: ``kind`` is present, absent, withheld, other (not a regular file) or unrecorded
    (its first read raised; rule 3, R5-1)."""

    kind: str
    sha256: str | None = None
    data: bytes | None = None


_ABSENT = _Side("absent")
_WITHHELD = _Side("withheld")
_OTHER = _Side("other")
_UNRECORDED = _Side("unrecorded")


@dataclass
class _Entry:
    """A tracked file: its absolute path (never handed out), its first-touch baseline, and whether a call naming it
    returned without an error (``succeeded``) or with one (``failed``)."""

    path: str
    baseline: _Side
    succeeded: bool = False
    failed: bool = False


def _read_side(path: str) -> _Side:
    """The file at the absolute ``path`` (a link is followed): its SHA-256, and its bytes up to ``MAX_TEXT_BYTES``.
    Round 4 (R4-2): the size ``os.stat`` reports only chooses a fast path; the bytes actually read decide. A file the
    stat reports small is read at most ``MAX_TEXT_BYTES + 1`` bytes at once; when more than ``MAX_TEXT_BYTES`` came
    back (another writer grew it after the stat), those bytes are not kept and the rest is hashed in ``_CHUNK`` pieces.
    No read here is unbounded. A path under a regular file is absent too (POSIX raises ``NotADirectoryError`` for it,
    Windows ``FileNotFoundError``), so the same turn gives the same hand-back on both."""
    try:
        info = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return _ABSENT
    if not stat.S_ISREG(info.st_mode):
        return _OTHER
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        if info.st_size <= MAX_TEXT_BYTES:  # a fast path only: the bytes actually read decide (round 4, R4-2)
            data = handle.read(MAX_TEXT_BYTES + 1)
            if len(data) <= MAX_TEXT_BYTES:
                return _Side("present", hashlib.sha256(data).hexdigest(), data)
            digest.update(data)  # the file grew past the limit after the stat: its bytes are not kept
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
    return _Side("present", digest.hexdigest(), None)


def _decoded(data: bytes) -> tuple[bool, str] | None:
    """Whether ``data`` starts with a UTF-8 BOM, and its text after the BOM; None when it is not UTF-8 text."""
    bom = data.startswith(_BOM)
    try:
        text = (data[len(_BOM):] if bom else data).decode("utf-8")
    except UnicodeDecodeError:
        return None
    return bom, text


def _split(text: str) -> tuple[list[str], list[str]]:
    """The lines of ``text`` without their endings, and each line's ending: CRLF, LF or "" for an unbroken last line."""
    if not text:
        return [], []
    parts = text.split("\n")
    unbroken = parts.pop()  # the text after the last LF; "" when the text ends with one
    lines: list[str] = []
    endings: list[str] = []
    for part in parts:
        if part.endswith("\r"):
            lines.append(part[:-1])
            endings.append("\r\n")
        else:
            lines.append(part)
            endings.append("\n")
    if unbroken:
        lines.append(unbroken)
        endings.append("")
    return lines, endings


def _style(endings: list[str]) -> str:
    crlf = endings.count("\r\n")
    lf = endings.count("\n")
    if crlf and lf:
        return "mixed"
    return "crlf" if crlf else "lf" if lf else "none"


def _text_diff(path: str, before: tuple[bool, str] | None, after: tuple[bool, str] | None) -> tuple[str, list[str]]:
    """The unified diff of two sides (None for an absent one), lines compared without their endings, and the notes
    for what that leaves out: the BOM, the line-ending style and the last line break."""
    old_lines, old_endings = _split(before[1]) if before is not None else ([], [])
    new_lines, new_endings = _split(after[1]) if after is not None else ([], [])
    diff = "\n".join(difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile=f"a/{path}" if before is not None else "/dev/null",
        tofile=f"b/{path}" if after is not None else "/dev/null",
        lineterm="",
    ))
    notes: list[str] = []
    if before is not None and after is not None:
        if before[0] != after[0]:
            notes.append("a BOM was added" if after[0] else "the BOM was removed")
        old_style, new_style = _style(old_endings), _style(new_endings)
        if "none" not in (old_style, new_style) and old_style != new_style:
            notes.append(f"line endings: {old_style} -> {new_style}")
        old_broken = bool(old_endings) and old_endings[-1] != ""
        new_broken = bool(new_endings) and new_endings[-1] != ""
        if old_lines and new_lines and old_broken != new_broken:
            notes.append("a last line break was added" if new_broken else "the last line break was removed")
        if not diff and not notes:
            notes.append("the bytes differ only in line endings")
    elif after is not None:
        notes.extend(_one_side_notes("the added file", after, new_endings))
    elif before is not None:
        notes.extend(_one_side_notes("the deleted file", before, old_endings))
    return diff, notes


def _one_side_notes(label: str, side: tuple[bool, str], endings: list[str]) -> list[str]:
    """The notes for an added or deleted file (``label`` says which): what its lines without endings leave out."""
    notes: list[str] = []
    if side[0]:
        notes.append(f"{label} starts with a BOM")
    style = _style(endings)
    if style in ("crlf", "mixed"):
        notes.append(f"{label} has {style} line endings")
    if endings and endings[-1] == "":
        notes.append(f"{label} has no last line break")
    return notes


def _line_count(text: str) -> int:
    """The lines of ``text``, a last line without a break counted."""
    return text.count("\n") + (1 if text and not text.endswith("\n") else 0)


def _shortened(path: str) -> tuple[str, str | None]:
    """``path`` cut to ``MAX_SHOWN_PATH_CHARS``, and the note that says so: its start and its end (the file name) kept
    around ``...[ID]...``, where ID is the first 16 hex digits of the SHA-256 of the whole ``path``, so two files whose
    shortened paths would otherwise be the same stay apart (round 2, R2-2). The path is masked before this, so a cut
    never splits a secret the mask would catch, and ID is a hash of the masked path, not of any secret. The shortened
    path is masked again after it (``_Comparison.compared``, rule 1, v5), because the cut and the mark can make a value
    the whole path did not hold."""
    if len(path) <= MAX_SHOWN_PATH_CHARS:
        return path, None
    mark = f"...[{hashlib.sha256(path.encode('utf-8', 'surrogatepass')).hexdigest()[:16]}]..."
    head = (MAX_SHOWN_PATH_CHARS - len(mark)) // 2
    tail = MAX_SHOWN_PATH_CHARS - len(mark) - head
    return f"{path[:head]}{mark}{path[-tail:]}", f"path shortened from {len(path):,} characters"


def _wire_bytes(value: object) -> int:
    """The UTF-8 size of ``value`` as JSON, written as ``ws_event_stream._json_text`` writes a frame."""
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _logged(operation: str, exc: BaseException) -> None:
    """Rule 1, the masking boundary (round 3, R3-1): a failure is logged with a constant step label (``operation``, a
    literal at every call) and the exception's type name, never its text or its traceback (no exception info): an
    exception's message can hold a path or file content (an ``OSError`` names its file), and those leave this module
    only through the run's mask. The one logger call of this module (T46 holds it so)."""
    logger.warning("AD-1332 S2: the turn diff's %s step failed (%s)", operation, type(exc).__name__)


class _TextMasker(Protocol):
    """Round 4 (R4-1; rule 1, the seam's type): the masker's own protocol, ``SecretMasker.mask_text``
    (``secret_masking.py``), whose answer says whether its pass failed. The tracker and ``fit_handback`` take it as it
    is; no adapter turns the answer into a plain string, so a failed pass cannot reach this module as a success."""

    def mask_text(self, text: str) -> MaskOutcome: ...


class _FailedMaskPass(Exception):
    """Round 4 (R4-1): the masker reported a failed pass (``MaskOutcome.failed``). Raised and caught inside
    ``_Masking.__call__`` only, so a failed pass and a masker that raises take one branch: one flag, one log line
    (``_logged``, which names this type), one withheld text. Also raised when a mask is not settled (v6, R6-1: on
    every mask) or a built string is past its bound (v5)."""


class _Masking:
    """Rule 1, the masking boundary (round 3, R3-7; round 4, R4-1): the run's masker, applied to every string built
    from private input that is handed out (class A of contract section 2e; its class K texts are not masked), and
    whether it failed. A pass the masker reports failed and a masker that raises each give ``MASK_FAILED_TEXT`` in
    place of the string (round 2's withheld text), are logged (``_logged``) and set ``failed``, so :meth:`problems`
    adds ``MASK_PROBLEM`` and the result is incomplete. One instance per ``finish`` and per ``fit_handback``, carried
    through ``_bounded``, ``_unique``, ``_rendered``, ``_assembled`` and ``_fit``. v5: the last step of every such
    string (section 2c of the contract: build the string first, mask it last). v6 (R6-1): every mask is checked
    settled here, so the module's one entry to the masker checks each such string."""

    def __init__(self, masker: _TextMasker | None) -> None:
        self._masker = masker
        self.failed = False

    def __call__(self, text: str, bound: int | None = None) -> str:
        """``text`` masked and checked settled: one more pass of the masker leaves the result unchanged and does not
        fail (v6, R6-1: every mask, since a successful pass can build a value of its own). With ``bound`` (v5, R5-2:
        the last mask of a string built after masking, a shortened or numbered path or a rendered text), the masked
        string must also be at most ``bound`` characters; ``bound`` adds that length check only."""
        if self._masker is None or not text:
            return text
        try:
            outcome = self._masker.mask_text(text)
            if outcome.failed:  # round 4 (R4-1): the masker's own report of a failed pass
                raise _FailedMaskPass()
            again = self._masker.mask_text(outcome.text)  # v6 (R6-1): every mask is checked settled
            if again.failed or again.text != outcome.text:
                raise _FailedMaskPass()
            if bound is not None and len(outcome.text) > bound:  # v5 (R5-2): a built string's bound
                raise _FailedMaskPass()
            return outcome.text
        except Exception as exc:
            self.failed = True
            _logged("mask", exc)
            return MASK_FAILED_TEXT

    def problems(self, problems: tuple[str, ...]) -> tuple[str, ...]:
        """``problems`` with ``MASK_PROBLEM`` once a mask failed. ``MASK_PROBLEM`` is not masked, like the other
        constants of a failed masking: it reports the mask's own failure, and it is a constant of this module holding
        no path, content or exception text."""
        if not self.failed or MASK_PROBLEM in problems:
            return problems
        return problems + (MASK_PROBLEM,)


def _unique(files: tuple[FileDiff, ...], masking: _Masking) -> tuple[FileDiff, ...]:
    """Rule 2, path identity (round 3, R3-4; v5, R5-2): every shown path of a turn is unique by construction. The
    whole set is checked, literal and shortened paths alike; each later entry whose path an earlier one already shows
    gets the first ordinal `` [#n]`` (n from 2) whose numbered path, masked as its last step and checked (within the
    path bound plus ``_ORDINAL_CHARS``, and settled), no entry shows; with it ``RENAMED_NOTE`` and its ``truncated``
    flag. The search is bounded: at most ``MAX_TRACKED_PATHS + 1`` attempts, since at most ``MAX_TRACKED_PATHS``
    paths are taken; past them the entry shows the first free constant of ``_FAILED_PATHS`` and the masking is marked
    failed (``MASK_PROBLEM``). Uniqueness is tested on the masked paths, the ones handed out. The order is kept
    (``_finished`` sorted the entries)."""
    taken = {entry.path for entry in files}
    seen: set[str] = set()
    kept: list[FileDiff] = []
    for entry in files:
        if entry.path in seen:
            path: str | None = None
            for ordinal in range(2, MAX_TRACKED_PATHS + 3):  # a bounded search: MAX_TRACKED_PATHS + 1 attempts
                candidate = masking(f"{entry.path} [#{ordinal}]", MAX_SHOWN_PATH_CHARS + _ORDINAL_CHARS)
                if candidate != MASK_FAILED_TEXT and candidate not in taken:
                    path = candidate
                    break
            if path is None:  # no masked ordinal is free: a constant of a failed masking
                masking.failed = True
                path = next(item for item in _FAILED_PATHS if item not in taken)
            taken.add(path)
            notes = entry.notes + (masking(RENAMED_NOTE),)
            entry = FileDiff(path, entry.status, entry.before_sha256, entry.after_sha256, entry.diff, notes, True)
        seen.add(entry.path)
        kept.append(entry)
    return tuple(kept)


def _rendered(head: str, not_covered: str, masking: _Masking) -> tuple[str, str]:
    """Rule 1 and rule 4 (v5, R5-2): the rendered text, ``head`` and then the coverage sentence ``not_covered`` (both
    masked already), joined first and masked last, checked (within ``MAX_RENDER_CHARS``, or the joined length when a
    caller's head is longer, and settled); and the coverage sentence the result carries. The text is kept only when it
    still ends with that sentence. Else the masking is marked failed and the constants of a failed masking come back:
    ``_FAILED_RENDER`` and ``MASK_FAILED_TEXT`` as the sentence, so the text still ends with its coverage line. One
    place for ``_assembled``, ``_fit`` and ``finish``'s fallback."""
    joined = f"{head}\n{not_covered}"
    text = masking(joined, max(MAX_RENDER_CHARS, len(joined)))
    if text.endswith(f"\n{not_covered}"):
        return text, not_covered
    masking.failed = True
    return _FAILED_RENDER, MASK_FAILED_TEXT


def _assembled(files: tuple[FileDiff, ...], problems: tuple[str, ...], masking: _Masking) -> TurnDiff:
    """The turn diff of ``files`` and ``problems`` (both masked already) with its rendered text: a header, each
    problem, each entry's header, notes and diff, and last the coverage sentence. The shown paths are made unique
    first (``_unique``, rule 2). The body is masked as one string (its frame words included) before it is cut at a
    line break, so that the whole text, the cut marker and the coverage sentence included, is at most
    ``MAX_RENDER_CHARS`` (rule 4: every rendering ends with the masked coverage sentence, its room reserved before the
    cut). v5 (rule 1, R5-2): the cut body, its marker and the sentence are then joined and masked once more as the
    last step, and checked (``_rendered``). A mask that failed so far adds ``MASK_PROBLEM`` (rule 1)."""
    files = _unique(files, masking)
    not_covered = masking(NOT_COVERED)  # the coverage sentence, a field of its own
    closing = f"\n{not_covered}"  # rule 4: every rendering ends with the coverage sentence
    lines = [f"Net change on disk this turn: {len(files)} file(s)."]
    lines.extend(f"Incomplete: {problem}" for problem in problems)
    for entry in files:
        lines.append(
            f"== {entry.path} ({entry.status}) before {entry.before_sha256 or '-'} "
            f"after {entry.after_sha256 or '-'}"
        )
        lines.extend(f"note: {note}" for note in entry.notes)
        if entry.diff:
            lines.append(entry.diff)
    # Masked before the cut, so the cut never splits a value the mask would catch; masked again in _rendered.
    body = masking("\n".join(lines))
    cut = len(body) + len(closing) > MAX_RENDER_CHARS
    if cut:
        marker = f"[text cut at {MAX_RENDER_CHARS:,} characters]"
        room = max(0, MAX_RENDER_CHARS - len(marker) - 1 - len(closing))
        at = body.rfind("\n", 0, room + 1)
        body = f"{body[:at] if at > 0 else body[:room]}\n{marker}"
    text, not_covered = _rendered(body, not_covered, masking)
    return TurnDiff(files, masking.problems(problems), text, cut, not_covered)


def _fit(diff: TurnDiff, max_bytes: int, reason: str, masking: _Masking) -> tuple[TurnDiff, bool]:
    """The first form of ``diff`` whose ``to_dict()`` is at most ``max_bytes`` of JSON (``_wire_bytes``), and whether
    one fits. The order (round 2, R2-1): ``diff`` as it is; then its text left out; then the last file that still has a
    diff loses it, one file at a time; then the last file is left out, one at a time, with a problem that counts them,
    down to no file (returned with False when even that does not fit). ``reason`` ends every added note, problem and
    text, and each is masked with ``masking``; every form after the first is flagged ``truncated``. Round 3: the
    left-out text ends with the diff's masked coverage sentence (rule 4), so its bytes are inside every measure, and
    each form carries ``MASK_PROBLEM`` before it is measured once a mask failed (rule 1). v5: the left-out text is
    built first and masked last (``_rendered``)."""
    if _wire_bytes(diff.to_dict()) <= max_bytes:
        return diff, True
    files = list(diff.files)
    left_out = 0
    note = masking(f"diff left out: {reason}")
    text, not_covered = _rendered(f"[text left out: {reason}]", diff.not_covered, masking)
    while True:
        extra = (masking(f"{left_out} changed file(s) left out: {reason}"),) if left_out else ()
        found = TurnDiff(tuple(files), masking.problems(diff.problems + extra), text, True, not_covered)
        if _wire_bytes(found.to_dict()) <= max_bytes:
            return found, True
        index = next((i for i in range(len(files) - 1, -1, -1) if files[i].diff), None)
        if index is not None:
            entry = files[index]
            notes = entry.notes + (note,)
            files[index] = FileDiff(entry.path, entry.status, entry.before_sha256, entry.after_sha256, "", notes, True)
        elif files:
            files.pop()
            left_out += 1
        else:
            return found, False


def _bounded(entries: list[FileDiff], masking: _Masking) -> tuple[FileDiff, ...]:
    """Each diff cut to ``MAX_FILE_DIFF_CHARS`` at a line boundary; once the turn's diffs reach
    ``MAX_TOTAL_DIFF_CHARS``, each later file shows its hashes only. Every cut is noted (masked) and flagged, and a
    flag already set (a shortened path, rule 2) stays set. The head cut of a diff is the one exemption of rule 1 (v5):
    the diff was masked as its last step in ``compared``, and a head of masked text, which no join follows, is handed
    out as it is."""
    kept: list[FileDiff] = []
    total = 0
    for entry in entries:
        diff, notes, truncated = entry.diff, list(entry.notes), entry.truncated  # rule 2: a flag already set stays set
        if len(diff) > MAX_FILE_DIFF_CHARS:
            cut = diff.rfind("\n", 0, MAX_FILE_DIFF_CHARS + 1)
            diff = diff[:cut] if cut > 0 else diff[:MAX_FILE_DIFF_CHARS]
            notes.append(masking(f"diff cut at {MAX_FILE_DIFF_CHARS:,} characters"))
            truncated = True
        if diff and total + len(diff) > MAX_TOTAL_DIFF_CHARS:
            diff = ""
            notes.append(masking(f"diff left out: the turn's {MAX_TOTAL_DIFF_CHARS:,}-character bound was reached"))
            truncated = True
        total += len(diff)
        kept.append(FileDiff(entry.path, entry.status, entry.before_sha256, entry.after_sha256, diff, tuple(notes),
                             truncated))
    return tuple(kept)


class TurnDiffTracker:
    """Records the files a turn's write calls name and builds the turn's :class:`TurnDiff` (module docstring).

    ``targets_of(tool_id, params)`` gives the absolute files a call names (``write_targets`` in production);
    ``read_policy()`` composes the predicate on an absolute path that ``read_file``'s policy applies, called again
    for each phase; ``display_root`` is the directory paths are shown relative to (one whose real path cannot be found is
    logged and dropped, so paths are shown whole); ``masker`` (the run's masker,
    taken with its own protocol, ``_TextMasker``; round 4) masks a handed-out string.
    ``note_call`` and ``finish`` read files: production calls them in a worker thread, one call at a time. The tracker
    keeps the first touches, the outcomes and the baselines' lifetime; each ``finish`` compares through its own
    :class:`_Comparison` (rule 5, size: 13 direct methods here, ``check_architecture_principles.py`` allows 15).
    """

    def __init__(
        self,
        *,
        targets_of: Callable[[str, Any], Iterable[Path]],
        read_policy: Callable[[], Callable[[str], bool]],
        display_root: Path | None = None,
        masker: _TextMasker | None = None,
    ) -> None:
        self._targets_of = targets_of
        self._read_policy = read_policy
        self._root: str | None = None
        if display_root is not None:
            try:
                self._root = os.path.realpath(display_root)
            except Exception as exc:  # POSIX raises ValueError for a NUL character, Windows does not: paths show whole
                _logged("root", exc)
        self._masker = masker
        self._entries: dict[str, _Entry] = {}
        self._problems: list[str] = []
        self._touched = False

    @property
    def touched(self) -> bool:
        """Whether the turn called a tracked write tool."""
        return self._touched

    def tracks(self, tool_id: object) -> bool:
        """Whether a call of ``tool_id`` is recorded (``TRACKED_TOOL_IDS``). A set test that reads nothing, so the loop
        asks it on the event loop and hands only a tracked call to a worker thread (round 2, R2-5)."""
        return isinstance(tool_id, str) and tool_id in TRACKED_TOOL_IDS

    def note_call(self, tool_id: str, params: Any) -> tuple[str, ...] | None:
        """Before a call runs: record the baseline of each file it names that this turn has not seen. Each target is
        recorded on its own (rule 3; round 3, R3-3): one that cannot be recorded is logged, makes the diff incomplete
        (``RECORD_PROBLEM``), and the other targets' keys still come back for :meth:`note_outcome`. v5 (R5-1): a target
        whose key was computed but whose first read raised stays tracked as a tombstone (an unrecorded baseline), its
        key comes back too, a later call does not replace it, and it counts toward ``MAX_TRACKED_PATHS``; ``compared``
        shows it withheld. A target whose key cannot be computed is a problem only (the same target gives the same
        failure again). None for a call of another tool, when the call's targets cannot be named, or when it named
        targets and no key could be computed for any."""
        if tool_id not in TRACKED_TOOL_IDS:
            return None
        self._touched = True
        try:
            targets = tuple(self._targets_of(tool_id, params))
        except Exception as exc:
            _logged("targets", exc)
            self._problem(f"the files of one {tool_id} call could not be recorded; its changes may be missing")
            return None
        keys: list[str] = []
        missed = 0
        permits: Callable[[str], bool] | None = None
        composed = False
        for target in targets:
            key: str | None = None
            try:
                path = os.path.realpath(target)
                key = os.path.normcase(path)
                if key not in self._entries:
                    if len(self._entries) >= MAX_TRACKED_PATHS:
                        self._problem(
                            f"more than {MAX_TRACKED_PATHS} files were written this turn; the later ones are not tracked"
                        )
                        continue
                    if not composed:  # read_file's policy, composed again for this call: its roots may have changed
                        permits, composed = self._policy(), True
                    self._entries[key] = _Entry(path, self._snapshot(path, permits))
                keys.append(key)
            except Exception as exc:
                _logged("record", exc)
                self._problem(RECORD_PROBLEM)
                if key is None:
                    missed += 1  # rule 3: its key could not be computed, so it is a problem only
                    continue
                self._entries.setdefault(key, _Entry(path, _UNRECORDED))  # R5-1: the read raised, so a tombstone
                keys.append(key)
        return tuple(keys) if keys or not missed else None

    def note_outcome(self, keys: tuple[str, ...], result: Any) -> None:
        """After the call: a result without an error marks the files the call named succeeded; a result with an error
        marks them failed, and so does a result that cannot be read, which is also a problem (round 2, R2-4)."""
        try:
            failed = bool(result.error)
        except Exception as exc:
            _logged("outcome", exc)
            self._problem(OUTCOME_PROBLEM)
            failed = True  # an outcome that cannot be read is no success
        self._mark(keys, failed)

    def note_raised(self, keys: tuple[str, ...]) -> None:
        """After a call whose invocation raised (the loop gives the model an error result): the files it named are
        marked failed. Not a problem: the failure is known. The baseline stays the first touch (round 2, R2-3)."""
        self._mark(keys, True)

    def _mark(self, keys: tuple[str, ...], failed: bool) -> None:
        for key in keys:
            entry = self._entries.get(key)
            if entry is None:
                continue
            if failed:
                entry.failed = True
            else:
                entry.succeeded = True

    def finish(self) -> TurnDiff:
        """After the run: each tracked file compared with its baseline, masked, sorted and bounded (module
        docstring). Never raises; every recorded baseline is dropped before it returns. One masking for the whole
        call (rule 1); the fallback, too, ends with the coverage sentence (rule 4), its text masked last
        (``_rendered``), and its problems carry ``MASK_PROBLEM`` when its own masking failed (v5, R5-4)."""
        masking = _Masking(self._masker)
        try:
            return self._finished(masking)
        except Exception as exc:
            _logged("finish", exc)
            problem = masking(BUILD_PROBLEM)
            text, covered = _rendered(problem, masking(NOT_COVERED), masking)
            return TurnDiff(problems=masking.problems((problem,)), text=text, not_covered=covered)
        finally:
            self._entries.clear()

    def _finished(self, masking: _Masking) -> TurnDiff:
        permits = self._policy()
        comparison = _Comparison(
            root=self._root, masking=masking, snapshot=lambda path: self._snapshot(path, permits),
            lines=MAX_TURN_DIFF_LINES,
        )
        found: list[FileDiff] = []
        failed = 0
        for entry in self._entries.values():
            try:
                compared = comparison.compared(entry)
            except Exception as exc:
                _logged("compare", exc)
                failed += 1
                continue
            if compared is not None:
                found.append(compared)
        if failed:
            self._problem(f"{failed} file(s) could not be compared; their changes may be missing")
        found.sort(key=lambda item: item.path)
        problems = tuple(masking(problem) for problem in self._problems)
        reason = f"the hand-back's {MAX_HANDBACK_BYTES:,}-byte bound was reached"
        return _fit(_assembled(_bounded(found, masking), problems, masking), MAX_HANDBACK_BYTES, reason, masking)[0]

    def _problem(self, text: str) -> None:
        if text not in self._problems:
            self._problems.append(text)

    def _policy(self) -> Callable[[str], bool] | None:
        """read_file's policy composed now; None (every path withheld, and a problem) when it cannot be composed."""
        try:
            return self._read_policy()
        except Exception as exc:
            _logged("policy", exc)
            self._problem(POLICY_PROBLEM)  # it could not be composed
            return None

    def _permitted(self, path: str, permits: Callable[[str], bool] | None) -> bool:
        """Whether read_file's policy admits ``path``; False, and a problem, when it cannot be composed or asked."""
        if permits is None:
            return False  # a path the policy was not asked about is never read
        try:
            return bool(permits(path))
        except Exception as exc:
            _logged("policy check", exc)
            self._problem(POLICY_PROBLEM)  # it raised when asked
            return False

    def _snapshot(self, path: str, permits: Callable[[str], bool] | None) -> _Side:
        """The file at ``path`` now, or withheld when read_file's policy refuses it (nothing of it is read)."""
        if not self._permitted(path, permits):
            return _WITHHELD
        return _read_side(path)


class _Comparison:
    """One ``finish``'s comparison (rule 5, size; round 3, R3-2): each tracked file read again and judged against its
    baseline, every string of its entry but its status ending with a masking step in ``compared`` (rule 1). Built per
    ``finish`` with the display root, the run's masking, the snapshot under that phase's read policy and the turn's
    line budget; the tracker keeps the first touches, the outcomes and the baselines' lifetime."""

    def __init__(
        self, *, root: str | None, masking: _Masking, snapshot: Callable[[str], _Side], lines: int,
    ) -> None:
        self._root = root
        self._masking = masking
        self._snapshot = snapshot
        self._lines_left = lines

    def _shown(self, path: str) -> str:
        """``path`` relative to the work directory with forward slashes, or whole when it lies outside it."""
        if self._root is not None:
            try:
                return Path(path).relative_to(self._root).as_posix()
            except ValueError:
                pass
        return Path(path).as_posix()

    def compared(self, entry: _Entry) -> FileDiff | None:
        """``entry``'s file now against its baseline (``_judged``); None only when both sides were read and its bytes
        are the same, or it is absent both times; a side withheld, unrecorded or irregular gives a withheld entry,
        whatever its bytes. Every string but the status word ends with a masking step (rule 1): the shown path is
        masked whole, shortened, and masked again as its last step, checked within ``MAX_SHOWN_PATH_CHARS`` (R5-2);
        the hashes, the diff and every note are masked before ``_bounded`` cuts any of them (round 2, R2-6). Each
        mask is checked settled (v6, R6-1): a string one more pass would change is withheld. An entry whose shown
        path differs from its relative path is flagged (rule 2), with ``MASKED_PATH_NOTE`` when a mask changed it."""
        raw = self._shown(entry.path)
        full = self._masking(raw)  # masked before the cut, so the cut never splits a value the mask would catch
        cut, path_note = _shortened(full)
        shown = self._masking(cut, MAX_SHOWN_PATH_CHARS)  # rule 1 (v5): the last step, checked within the bound
        judged = self._judged(entry, shown)
        if judged is None:
            return None
        status, before_sha256, after_sha256, diff, notes = judged
        masked = (MASKED_PATH_NOTE,) if full != raw or shown != cut else ()
        notes = ((path_note,) if path_note else ()) + masked + notes
        before = before_sha256 and self._masking(before_sha256)
        after = after_sha256 and self._masking(after_sha256)
        masked_notes = tuple(self._masking(note) for note in notes)
        # rule 2 (R5-3): any change to the shown path flags the entry
        return FileDiff(shown, status, before, after, self._masking(diff), masked_notes, shown != raw)

    def _judged(
        self, entry: _Entry, shown: str,
    ) -> tuple[str, str | None, str | None, str, tuple[str, ...]] | None:
        """The status, the hashes, the diff and the notes of ``entry``'s file now against its baseline; ``compared``
        masks all but the status, a K word. None only when both sides were read and its bytes are the same, or it is
        absent both times. v5 (R5-1): a tombstone (its first read raised) is withheld with ``UNRECORDED_NOTE``."""
        before = entry.baseline
        if before.kind == "unrecorded":  # rule 3 (R5-1): its first read raised; nothing of it is shown
            return "withheld", None, None, "", (UNRECORDED_NOTE,)
        after = self._snapshot(entry.path)
        if before.kind == "withheld" or after.kind == "withheld":
            return "withheld", None, None, "", (WITHHELD_NOTE,)
        if before.kind == "other" or after.kind == "other":
            return "withheld", None, None, "", (NOT_REGULAR_NOTE,)
        if before.sha256 == after.sha256:
            return None
        status = "added" if before.kind == "absent" else "deleted" if after.kind == "absent" else "modified"
        if entry.failed or not entry.succeeded:
            return status, before.sha256, after.sha256, "", (UNCOMMITTED_NOTE,)
        texts: list[tuple[bool, str] | None] = []
        for side in (before, after):
            if side.kind == "absent":
                texts.append(None)
            elif side.data is None:
                note = f"larger than {MAX_TEXT_BYTES:,} bytes, so only its hashes are shown"
                return status, before.sha256, after.sha256, "", (note,)
            else:
                decoded = _decoded(side.data)
                if decoded is None:
                    note = "not UTF-8 text, so only its hashes are shown"
                    return status, before.sha256, after.sha256, "", (note,)
                texts.append(decoded)
        counts = [0 if text is None else _line_count(text[1]) for text in texts]
        if max(counts) > MAX_DIFF_LINES:
            note = f"more than {MAX_DIFF_LINES:,} lines on a side, so only its hashes are shown"
            return status, before.sha256, after.sha256, "", (note,)
        if sum(counts) > self._lines_left:
            note = f"the turn's {MAX_TURN_DIFF_LINES:,}-line comparison bound was reached, so only its hashes are shown"
            return status, before.sha256, after.sha256, "", (note,)
        self._lines_left -= sum(counts)
        diff, notes = _text_diff(shown, texts[0], texts[1])
        return status, before.sha256, after.sha256, diff, tuple(notes)


class TurnDiffSlot:
    """``AgenticLoop.turn_diff`` as a data descriptor: a :class:`TurnDiffTracker`, or None (the default: nothing is
    recorded). Anything else raises ``TypeError``. Assigned after construction, as ``secret_masker`` is, so the loop
    gains neither a method (``test_ad1324_srp_layout.py`` holds it at 13) nor a constructor keyword (the AD-1152
    golden pins them)."""

    def __set_name__(self, owner: type, name: str) -> None:
        self._name = f"_{name}"

    def __get__(self, instance: object | None, owner: type | None = None) -> Any:
        if instance is None:
            return self
        return instance.__dict__.get(self._name)

    def __set__(self, instance: object, value: object) -> None:
        if value is not None and not isinstance(value, TurnDiffTracker):
            raise TypeError("turn_diff must be a TurnDiffTracker or None")
        instance.__dict__[self._name] = value


def write_targets(registry: Any, tool_id: str, params: Any) -> tuple[Path, ...]:
    """The absolute files a ``write_file``, ``edit_file`` or ``apply_patch`` call names, as the registered tool itself
    makes them absolute: ``ApplyPatchTool.effect_targets``, or the effect-target path method the two older tools
    already have. Nothing is checked or read here."""
    tool = registry.get_tool(tool_id)
    if tool is None or not isinstance(params, dict):
        return ()
    if tool_id == "apply_patch":
        return tuple(tool.effect_targets(params))
    path = params.get("path")
    return (tool.resolve_effect_target(str(path)),) if path else ()  # write_file and edit_file take str(path)


def _from_dict(value: dict[str, Any]) -> TurnDiff:
    """The :class:`TurnDiff` a hand-back (``TurnDiff.to_dict()``) holds, its text and its strings kept as they are.
    A value of another shape raises (``KeyError``, ``TypeError``); ``fit_handback`` catches it."""
    files = tuple(
        FileDiff(item["path"], item["status"], item["before_sha256"], item["after_sha256"], item["diff"],
                 tuple(item["notes"]), item["truncated"])
        for item in value["files"]
    )
    return TurnDiff(files, tuple(value["problems"]), value["text"], bool(value["truncated"]), value["not_covered"])


def fit_handback(
    handback: Any, max_bytes: int, *, reason: str, masker: _TextMasker | None = None,
) -> dict[str, Any] | None:
    """AD-1332 S2 (#1535), round 2 (R2-1): the largest form of the hand-back ``handback`` (a ``TurnDiff.to_dict()``)
    that is at most ``max_bytes`` of JSON as the HXI's event stream measures it (``_wire_bytes``): ``handback`` itself
    (the same object) when it fits; else the first form in ``_fit``'s order that does (the text left out, then diffs
    from the last file, then files, down to none), every added sentence ending with ``reason`` and masked with
    ``masker`` (the caller's masker as it is, ``_TextMasker``; round 4). None when no form fits (a ``max_bytes`` below
    zero among them) or when ``handback`` does not fit and is not a hand-back of this module's shape. Never raises: the
    caller leaves the key out on None. Round 3 and round 4: a pass the masker reports failed, or a masker that raises,
    makes the fitted form incomplete (rule 1), and its text ends with the hand-back's coverage sentence (rule 4), or
    with ``MASK_FAILED_TEXT`` when its last mask fails (v5)."""
    try:
        if _wire_bytes(handback) <= max_bytes:
            return handback
        fitted, fits = _fit(_from_dict(handback), max_bytes, reason, _Masking(masker))
        return fitted.to_dict() if fits else None
    except Exception as exc:
        _logged("fit", exc)
        return None
