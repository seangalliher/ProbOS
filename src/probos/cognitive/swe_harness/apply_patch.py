"""AD-1332 S1 (#1535): the engine of the native ``apply_patch`` tool. It parses a multi-file patch, matches every hunk
against byte snapshots of the files, then writes all of the patch or none of it.

The format is the one OpenAI Codex documents for its own apply_patch tool (that repository is licensed Apache-2.0).
This module is written from the public format description; no code is copied. ``tools.ApplyPatchTool`` is its one
caller: it passes the root every path must lie below, a callable for the three write rules ``WriteFileTool`` applies
and a callable for the read policy ``ReadFileTool`` applies.

Order of work. The whole patch is parsed; patch text that is not UTF-8 text (it holds a surrogate code point) is
refused there, so no added or hunk line can carry one to a write. Every path is checked: no component may end in a
space or a dot (Windows drops those characters from the last component and keeps them in an inner one, so a text
comparison and the file system would disagree), then the caller's write rules on the absolute path, then this
module's own rules (below the root, no link or reparse point below the root, no alternate data stream); every path
and move destination of the patch passes these checks before any file is read. Every file the patch updates, moves
or deletes must then pass the caller's read policy before a byte of it is read; it is read once into a byte snapshot
with its SHA-256, and every hunk is matched against its snapshot. On Windows a file the patch would delete or move
away must not be read-only: Windows does not remove a read-only file, and this module never changes the mode of a
file that existed before the patch, so such a patch is refused before anything is written. Only then is anything
written. Each added, updated or moved file is written to a new temporary file in its own directory, named
``.apply_patch-<hex>.tmp`` whatever the target's name, and moved over its name with ``os.replace``. The deletes, a
moved file's old name among them, go last. Just before each write or delete the path is walked again and the file is
hashed again; a file that changed since it was matched stops the run. A failure at any write or delete undoes what
was already done, last first, from the snapshots, each path walked again first: an undo never writes or removes
through a link or reparse point that appeared after the write, and lists that file as left changed instead. An undo
changes no file's mode.

What an undo cannot restore, so no caller assumes more:
- a change another process makes to a file between that last hash check and its replace;
- a directory created for an added file, which stays;
- the identity of a written file: ``os.replace`` installs a new file, so another hard link to the old file, its
  alternate data streams, its owner and its access-control entries are not carried over (its permission bits are),
  on a successful write as on an undo;
- a process killed while the patch is written, which can leave a temporary file and part of the patch on disk.
An undo that itself fails, a path that can no longer be walked, or a failed write's temporary file that cannot be
removed raises :class:`PatchRestoreError`, which names every such file.

Bytes. Every file the patch updates, moves or deletes must be UTF-8 text. A file is matched and written as UTF-8 text with its own line endings: an untouched line keeps its ending, a
context line keeps the file's own text, and an added line takes the ending most lines of the file use (LF on a tie
and in a file with no line break). A BOM and the presence or absence of a last line break are kept. A file that is
not UTF-8 is refused by name. An added file is written as LF text with no BOM. The patch text's own line endings do
not matter.

Matching. A hunk's context and removed lines must equal the file's lines exactly, or else with trailing whitespace
ignored on both sides; nothing looser. A hunk that matches in more than one place, at the first level that matches at
all, fails, and so does an ``@@`` line that names more than one line.
"""

from __future__ import annotations

import hashlib
import os
import stat
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

BEGIN = "*** Begin Patch"
END = "*** End Patch"
ADD = "*** Add File: "
DELETE = "*** Delete File: "
UPDATE = "*** Update File: "
MOVE = "*** Move to: "
END_OF_FILE = "*** End of File"
_HEADERS = (ADD, DELETE, UPDATE, MOVE)
#: The longest patch text the tool takes, in characters.
MAX_PATCH_CHARS = 262_144
#: The most files one patch may name; a move names two.
MAX_FILES = 64
#: The largest file a patch may update, move or delete, in bytes. Each is held twice in memory while a patch runs.
MAX_FILE_BYTES = 8_388_608
#: The two match levels, in the order they are tried.
EXACT = "exact"
TRAILING_WHITESPACE = "trailing-whitespace"
_BOM = b"\xef\xbb\xbf"
#: The reparse-point bit of ``st_file_attributes``, read through ``getattr`` so the walk runs where lstat has no such
#: field.
_REPARSE_POINT = 0x400

APPLY_PATCH_DESCRIPTION = (
    "Add, update, move or delete several files in one call, all or nothing: every hunk is matched before any file "
    "is written, and a failure leaves every file as it was. Prefer one apply_patch call per logical change over "
    "many single edits. Paths are relative to the project root, the directory that holds src/ and tests/. "
    "Format:\n"
    "*** Begin Patch\n"
    "*** Add File: <path>\n"
    "+<each line of the new file>\n"
    "*** Update File: <path>\n"
    "@@ <a line just above the change>\n"
    " <unchanged context line>\n"
    "-<line to remove>\n"
    "+<line to add>\n"
    "*** Delete File: <path>\n"
    "*** End Patch\n"
    "The @@ line may be left out or bare. Put *** Move to: <new path> right after an *** Update File: line to "
    "rename that file. Give about three context lines around each change; a hunk must match the file exactly, or "
    "with only trailing whitespace differing, in exactly one place. Put *** End of File after a hunk that ends at "
    "the last line. Line endings, a BOM and a missing last line break are kept. UTF-8 text files only.\n"
    f"A patch holds at most {MAX_PATCH_CHARS:,} characters.\n"
    "Example:\n"
    "*** Begin Patch\n"
    "*** Update File: src/app.py\n"
    "@@ def main():\n"
    "     print(\"start\")\n"
    "-    return 1\n"
    "+    return 0\n"
    "*** Add File: src/util.py\n"
    "+VALUE = 1\n"
    "*** End Patch"
)


class PatchInvalid(Exception):
    """The patch text, or a hunk of it against its file, is wrong: the caller's input. Nothing was written."""


class PatchRefused(Exception):
    """A path is one the write rules or this module's path rules refuse, the read policy refuses to read a file the
    patch reads, or a file is not UTF-8 text or is over the size bound. Nothing was written."""


class PatchFailed(Exception):
    """A write or delete failed, or a file changed on disk; every change already made was undone."""


class PatchRestoreError(Exception):
    """A write or delete failed and undoing the changes already made failed too; ``left_changed`` names the files."""

    def __init__(self, message: str, left_changed: list[str]) -> None:
        super().__init__(message)
        self.left_changed = left_changed


class TemporaryFileLeft(Exception):
    """A write failed and the temporary file it created could not be removed; ``path`` names that file."""

    def __init__(self, path: Path, cause: BaseException, cleanup: OSError) -> None:
        super().__init__(
            f"{type(cause).__name__}: {cause}; its temporary file {path.name} could not be removed "
            f"({type(cleanup).__name__}: {cleanup})"
        )
        self.path = path


@dataclass(frozen=True)
class _Hunk:
    """One hunk of an update: its number in its file, its ``@@`` anchor, its (mark, text) lines, and whether it ends
    the file."""

    number: int
    anchor: str | None
    lines: tuple[tuple[str, str], ...]
    end_of_file: bool


@dataclass(frozen=True)
class _Operation:
    kind: str
    path: str
    move_to: str | None = None
    added: tuple[str, ...] = ()
    hunks: tuple[_Hunk, ...] = ()


@dataclass(frozen=True)
class FileChange:
    """One file of an applied patch, as the tool reports it."""

    action: str
    path: str
    move_to: str | None = None
    endings: str = ""
    bom: bool = False
    hunks: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Write:
    target: Path
    display: str
    data: bytes
    before: bytes | None
    before_sha: bytes | None
    mode: int | None


@dataclass(frozen=True)
class _Delete:
    target: Path
    display: str
    before: bytes
    before_sha: bytes
    mode: int


def patch_paths(text: str) -> list[str]:
    """Every path a header line of ``text`` names (add, update, delete, move), read line by line without checking the
    rest of the format, so a caller can screen a patch that does not parse."""
    found: list[str] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        for header in _HEADERS:
            if line.startswith(header):
                found.append(line[len(header):].strip())
    return found


def parse_patch(text: str) -> list[_Operation]:
    """The operations of ``text`` in order; :class:`PatchInvalid` naming the patch line for text outside the format,
    or the character for text that is not UTF-8 text. Every path, added line, hunk line and anchor is a part of
    ``text``, so once ``text`` encodes, none of them can fail to encode at a write."""
    if len(text) > MAX_PATCH_CHARS:
        raise PatchInvalid(f"the patch is {len(text)} characters; this tool takes at most {MAX_PATCH_CHARS}")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise PatchInvalid(
            f"the patch text is not UTF-8 text: it holds a surrogate code point at character {exc.start}"
        ) from None
    lines = text.replace("\r\n", "\n").split("\n")
    first = 0
    while first < len(lines) and not lines[first].strip():
        first += 1
    if first >= len(lines) or lines[first].strip() != BEGIN:
        raise PatchInvalid(f"the first line must be {BEGIN!r}")
    last = len(lines) - 1
    while last > first and not lines[last].strip():
        last -= 1
    if last == first or lines[last].strip() != END:
        raise PatchInvalid(f"the last line must be {END!r}")
    operations: list[_Operation] = []
    index = first + 1
    while index < last:
        line = lines[index]
        number = index + 1
        if not line.strip():
            index += 1
        elif line.startswith(ADD):
            path = _header_path(line, ADD, number)
            index, added = _added_lines(lines, index + 1, last)
            operations.append(_Operation("add", path, added=added))
        elif line.startswith(DELETE):
            operations.append(_Operation("delete", _header_path(line, DELETE, number)))
            index += 1
        elif line.startswith(UPDATE):
            path = _header_path(line, UPDATE, number)
            index += 1
            move_to = None
            if index < last and lines[index].startswith(MOVE):
                move_to = _header_path(lines[index], MOVE, index + 1)
                index += 1
            index, hunks = _hunks(lines, index, last)
            if not hunks and move_to is None:
                raise PatchInvalid(f"line {number}: {path} has no hunk and no {MOVE.strip()!r} line")
            operations.append(_Operation("update", path, move_to=move_to, hunks=hunks))
        else:
            raise PatchInvalid(
                f"line {number}: expected {ADD.strip()!r}, {DELETE.strip()!r}, {UPDATE.strip()!r} or {END!r}, "
                f"found {line[:80]!r}"
            )
    if not operations:
        raise PatchInvalid("the patch names no file")
    return operations


def _header_path(line: str, header: str, number: int) -> str:
    path = line[len(header):].strip()
    if not path:
        raise PatchInvalid(f"line {number}: {header.strip()!r} names no path")
    return path


def _blank_run_ends_section(lines: list[str], index: int, last: int) -> bool:
    """Whether the blank lines from ``index`` run to the end of the patch or to a file header."""
    while index < last and not lines[index].strip():
        index += 1
    return index == last or (lines[index].startswith("*** ") and lines[index].strip() != END_OF_FILE)


def _added_lines(lines: list[str], index: int, last: int) -> tuple[int, tuple[str, ...]]:
    added: list[str] = []
    while index < last and not lines[index].startswith("*** "):
        line = lines[index]
        if not line.strip() and _blank_run_ends_section(lines, index, last):
            break
        if not line.startswith("+"):
            raise PatchInvalid(f"line {index + 1}: each line of an added file starts with '+'")
        added.append(line[1:])
        index += 1
    return index, tuple(added)


def _hunks(lines: list[str], index: int, last: int) -> tuple[int, tuple[_Hunk, ...]]:
    hunks: list[_Hunk] = []
    anchor: str | None = None
    body: list[tuple[str, str]] = []
    opened = False

    def finish(end_of_file: bool, at: int) -> None:
        if not body:
            raise PatchInvalid(f"line {at}: hunk {len(hunks) + 1} has no lines")
        hunks.append(_Hunk(len(hunks) + 1, anchor, tuple(body), end_of_file))

    while index < last:
        line = lines[index]
        # A directive line starts with its own "*": a line led by a space, "-" or "+" is a hunk line whatever its text.
        if line.rstrip() == END_OF_FILE:
            if not opened:
                raise PatchInvalid(f"line {index + 1}: {END_OF_FILE!r} follows no hunk line")
            finish(True, index + 1)
            anchor, body, opened = None, [], False
            index += 1
            continue
        if line.startswith("*** "):
            break
        if not line.strip() and _blank_run_ends_section(lines, index, last):
            break
        if line == "@@" or line.startswith("@@ "):
            if opened:
                finish(False, index + 1)
            anchor, body, opened = (line[3:] if line != "@@" else None), [], True
        elif line[:1] in (" ", "-", "+"):
            body.append((line[0], line[1:]))
            opened = True
        elif line == "":
            body.append((" ", ""))
            opened = True
        else:
            raise PatchInvalid(f"line {index + 1}: a hunk line starts with ' ', '-' or '+', found {line[:80]!r}")
        index += 1
    if opened:
        finish(False, index)
    return index, tuple(hunks)


def _checked(root: Path, path_text: str, refuse: Callable[[str], str | None]) -> Path:
    """The absolute path ``path_text`` names (relative to ``root``) once every path rule lets it through."""
    if "\x00" in path_text:
        raise PatchRefused(f"{path_text!r} holds a NUL character")
    if ":" in os.path.splitdrive(path_text)[1]:
        raise PatchRefused(f"{path_text!r} holds ':' after its drive, which names an alternate data stream on Windows")
    parts = os.path.splitdrive(path_text)[1].replace("\\", "/").split("/")
    if any(part not in (".", "..") and part != part.rstrip(" .") for part in parts):
        raise PatchRefused(
            f"{path_text!r} has a path component that ends in a space or a dot, which Windows does not keep"
        )
    candidate = Path(path_text)
    target = Path(os.path.abspath(candidate if candidate.is_absolute() else root / candidate))
    refused = refuse(str(target))
    if refused is not None:
        raise PatchRefused(refused)
    base = Path(os.path.abspath(root))
    if target == base or not target.is_relative_to(base):
        raise PatchRefused(f"{path_text!r} is outside the project tree")
    _check_components(base, target, path_text)
    return target


def _check_components(base: Path, target: Path, path_text: str) -> None:
    """:class:`PatchRefused` when a component of ``target`` below ``base`` is a link or reparse point, and
    :class:`PatchInvalid` when one above the last is not a directory. The walk ends at the first that does not
    exist."""
    parts = target.relative_to(base).parts
    current = base
    for position, part in enumerate(parts, start=1):
        current = current / part
        try:
            info = os.lstat(current)
        except (FileNotFoundError, NotADirectoryError):
            return
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & _REPARSE_POINT:
            raise PatchRefused(f"{path_text!r} goes through a link or reparse point at {current}")
        if position < len(parts) and not stat.S_ISDIR(info.st_mode):
            raise PatchInvalid(f"{path_text}: {current} is not a directory")


def _snapshot(target: Path, display: str) -> tuple[bytes, int]:
    """The bytes and permission bits of the regular file ``target``."""
    try:
        info = os.lstat(target)
    except FileNotFoundError:
        raise PatchInvalid(f"{display} does not exist") from None
    if not stat.S_ISREG(info.st_mode):
        raise PatchInvalid(f"{display} is not a regular file")
    if info.st_size > MAX_FILE_BYTES:
        raise PatchRefused(f"{display} is {info.st_size} bytes; this tool changes files of at most {MAX_FILE_BYTES} bytes")
    return target.read_bytes(), stat.S_IMODE(info.st_mode)


def _check_removable(display: str, mode: int) -> None:
    """:class:`PatchRefused` on Windows when the file a delete or a move would remove is read-only: Windows does not
    remove a read-only file, so the step would fail after the writes, and this module never changes the mode of a
    file that existed before the patch. On POSIX removing a file needs only a writable directory: nothing is refused."""
    if os.name == "nt" and not mode & stat.S_IWRITE:
        raise PatchRefused(f"{display} is read-only; Windows cannot remove it, so this tool does not delete or move it")


def _split(text: str) -> list[tuple[str, str]]:
    """``text`` as (line, ending) pairs; the ending is CRLF, LF, or empty for a last line with no break."""
    lines: list[tuple[str, str]] = []
    start = 0
    while start < len(text):
        stop = text.find("\n", start)
        if stop < 0:
            lines.append((text[start:], ""))
            break
        if stop > start and text[stop - 1] == "\r":
            lines.append((text[start:stop - 1], "\r\n"))
        else:
            lines.append((text[start:stop], "\n"))
        start = stop + 1
    return lines


def _counts(lines: list[tuple[str, str]]) -> tuple[int, int]:
    """How many lines end with CRLF and how many with LF."""
    return sum(1 for _body, end in lines if end == "\r\n"), sum(1 for _body, end in lines if end == "\n")


def _new_ending(lines: list[tuple[str, str]]) -> str:
    """The ending an added line takes: the one most lines use, LF on a tie or with no line break."""
    crlf, lf = _counts(lines)
    return "\r\n" if crlf > lf else "\n"


def _style(lines: list[tuple[str, str]]) -> str:
    """``lf``, ``crlf``, ``mixed`` or ``none`` (no line break) for ``lines``."""
    crlf, lf = _counts(lines)
    if crlf and lf:
        return "mixed"
    return "crlf" if crlf else "lf" if lf else "none"


def _as_is(text: str) -> str:
    return text


def _find(
    display: str, bodies: list[str], wanted: list[str], start: int, hunk: _Hunk, total: int, what: str,
    *, end_of_file: bool = False,
) -> tuple[int, str]:
    """Where ``wanted`` lies in ``bodies`` at or after ``start`` (at the very end with ``end_of_file``), and the level
    that found it; :class:`PatchInvalid` when no level finds it or the first level that finds it finds it twice."""
    span = len(wanted)
    last = len(bodies) - span
    candidates = ([last] if last >= start else []) if end_of_file else list(range(start, last + 1))
    for level, norm in ((EXACT, _as_is), (TRAILING_WHITESPACE, str.rstrip)):
        normed = [norm(body) for body in bodies]
        want = [norm(text) for text in wanted]
        hits = [at for at in candidates if normed[at:at + span] == want]
        if len(hits) == 1:
            return hits[0], level
        if hits:
            places = ", ".join(str(at + 1) for at in hits[:5])
            raise PatchInvalid(
                f"{display} hunk {hunk.number} of {total}: its {what} matches at lines {places} ({level}); "
                "give more context lines or an @@ line so that it names one place"
            )
    where = "at the end of the file" if end_of_file else f"at or after line {start + 1}"
    raise PatchInvalid(f"{display} hunk {hunk.number} of {total}: its {what} is not in the file {where}")


def _locate(display: str, bodies: list[str], hunk: _Hunk, cursor: int, total: int) -> tuple[int, str]:
    """Where ``hunk`` applies, searching from ``cursor`` (after its ``@@`` line when it names one), and how it
    matched."""
    start = cursor
    if hunk.anchor is not None:
        at, _level = _find(display, bodies, [hunk.anchor], start, hunk, total, "@@ line")
        start = at + 1
    old = [text for mark, text in hunk.lines if mark != "+"]
    if not old:
        return (len(bodies) if hunk.end_of_file else start), EXACT
    return _find(display, bodies, old, start, hunk, total, "context", end_of_file=hunk.end_of_file)


def _decoded(display: str, before: bytes) -> tuple[bool, str]:
    """Whether ``before`` starts with a BOM, and its text after the BOM; :class:`PatchRefused` naming the offset in the
    file (the BOM counted) when it is not UTF-8."""
    bom = before.startswith(_BOM)
    raw = before[len(_BOM):] if bom else before
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        offset = exc.start + (len(_BOM) if bom else 0)
        raise PatchRefused(f"{display} is not UTF-8 text (byte {offset}); this tool changes UTF-8 text files only") from None
    return bom, text


def _updated(display: str, before: bytes, hunks: tuple[_Hunk, ...]) -> tuple[bytes, str, bool, tuple[str, ...]]:
    """The bytes after ``hunks``, the file's endings, whether it has a BOM, and how each hunk matched."""
    bom, text = _decoded(display, before)
    lines = _split(text)
    bodies = [body for body, _end in lines]
    ending = _new_ending(lines)
    trailing = not lines or lines[-1][1] != ""
    out: list[tuple[str, str]] = []
    reports: list[str] = []
    cursor = 0
    for hunk in hunks:
        at, level = _locate(display, bodies, hunk, cursor, len(hunks))
        out.extend(lines[cursor:at])
        taken = 0
        for mark, body in hunk.lines:
            if mark == "+":
                out.append((body, ending))
                continue
            original = lines[at + taken]
            taken += 1
            if mark == " ":
                out.append(original)
        cursor = at + taken
        reports.append(f"hunk {hunk.number} {level} at line {at + 1}")
    out.extend(lines[cursor:])
    settled = [(body, end or ending) for body, end in out]
    if settled and not trailing:
        settled[-1] = (settled[-1][0], "")
    data = "".join(body + end for body, end in settled).encode("utf-8")
    return (_BOM + data if bom else data), _style(settled), bom, tuple(reports)


def _plan(
    operations: list[_Operation], root: Path, refuse: Callable[[str], str | None],
    refuse_read: Callable[[str], str | None],
) -> tuple[list[FileChange], list[_Write], list[_Delete]]:
    """Every check and every match of the patch, and the writes and deletes it needs; nothing touches the disk but
    reads. Every path and move destination is checked and claimed before any file is read; every file it reads
    passes ``refuse_read`` before a byte of it is read."""
    seen: dict[str, str] = {}
    changes: list[FileChange] = []
    writes: list[_Write] = []
    deletes: list[_Delete] = []

    def claim(path_text: str) -> Path:
        target = _checked(root, path_text, refuse)
        key = os.path.normcase(str(target))
        if key in seen:
            raise PatchInvalid(f"{path_text} is named twice in the patch (also as {seen[key]}); give each file one operation")
        for other, other_text in seen.items():
            if key.startswith(other + os.sep) or other.startswith(key + os.sep):
                raise PatchInvalid(f"{path_text} and {other_text} cannot both be files: one would be the other's directory")
        if len(seen) >= MAX_FILES:
            raise PatchInvalid(f"the patch names more than {MAX_FILES} files")
        seen[key] = path_text
        return target

    def claim_both(operation: _Operation) -> tuple[_Operation, Path, tuple[str, Path] | None]:
        """An operation's path, then its move destination (with its text), checked and claimed."""
        target = claim(operation.path)
        return operation, target, None if operation.move_to is None else (operation.move_to, claim(operation.move_to))

    claimed = [claim_both(operation) for operation in operations]  # every path claimed before any file is read
    for operation, target, move in claimed:
        if operation.kind == "add":
            if os.path.lexists(target):
                raise PatchInvalid(f"{operation.path} already exists; change it with {UPDATE.strip()!r}")
            data = "".join(line + "\n" for line in operation.added).encode("utf-8")
            writes.append(_Write(target, operation.path, data, None, None, None))
            changes.append(FileChange("add", operation.path, endings="lf" if operation.added else "none"))
            continue
        unreadable = refuse_read(str(target))  # the read policy, before a byte of the file is read
        if unreadable is not None:
            raise PatchRefused(f"{operation.path}: {unreadable}")
        before, mode = _snapshot(target, operation.path)
        if operation.kind == "delete" or move is not None:
            _check_removable(operation.path, mode)  # a delete's file or a move's source
        bom, text = _decoded(operation.path, before)  # every file the patch reads, a delete's too
        digest = hashlib.sha256(before).digest()
        if operation.kind == "delete":
            deletes.append(_Delete(target, operation.path, before, digest, mode))
            changes.append(FileChange("delete", operation.path))
            continue
        if operation.hunks:
            data, endings, bom, reports = _updated(operation.path, before, operation.hunks)
        else:
            data, endings, reports = before, _style(_split(text)), ()
        if move is None:
            writes.append(_Write(target, operation.path, data, before, digest, mode))
            changes.append(FileChange("update", operation.path, endings=endings, bom=bom, hunks=reports))
            continue
        move_to, destination = move
        if os.path.lexists(destination):
            raise PatchInvalid(f"{move_to} already exists; a move needs a new path")
        writes.append(_Write(destination, move_to, data, None, None, mode))
        deletes.append(_Delete(target, operation.path, before, digest, mode))
        changes.append(FileChange("move", operation.path, move_to=move_to, endings=endings, bom=bom, hunks=reports))
    return changes, writes, deletes


def _still_as_matched(base: Path, path: Path, display: str, before_sha: bytes | None) -> None:
    """Just before a write or delete: the path rules again, and the file as it was matched (absent for a new one)."""
    _check_components(base, path, display)
    if before_sha is None:
        if os.path.lexists(path):
            raise PatchFailed(f"{display} appeared on disk after the patch was matched")
        return
    if hashlib.sha256(path.read_bytes()).digest() != before_sha:
        raise PatchFailed(f"{display} changed on disk after the patch was matched; read it again and send the patch again")


def write_atomic(target: Path, data: bytes, mode: int | None) -> None:
    """Write ``data`` to a new temporary file beside ``target``, give it ``mode`` when one is given, then move it over
    ``target`` with ``os.replace``. The temporary name is ``.apply_patch-<hex>.tmp``, 49 characters whatever the
    target's name, so any valid target name can be written. When a later step fails, the temporary file this call
    created is made writable again (``mode`` may have made it read-only, and Windows does not remove a read-only file)
    and removed; when it cannot be removed, :class:`TemporaryFileLeft` names it. The permission bits of ``target``
    itself are never changed."""
    temporary = target.with_name(f".apply_patch-{uuid.uuid4().hex}.tmp")
    created = False
    try:
        with open(temporary, "xb") as handle:
            created = True
            handle.write(data)
        if mode is not None:
            os.chmod(temporary, mode)
        os.replace(temporary, target)
    except BaseException as exc:
        if created:
            try:
                os.chmod(temporary, stat.S_IREAD | stat.S_IWRITE)  # this call's own temporary file
                remove_file(temporary)
            except FileNotFoundError:
                pass
            except OSError as cleanup:
                if isinstance(exc, Exception):
                    raise TemporaryFileLeft(temporary, exc, cleanup) from exc
        raise


def remove_file(path: Path) -> None:
    """Remove one file: a delete of the patch, an added file being undone, or a temporary file."""
    os.unlink(path)


def _shown(base: Path, path: Path) -> str:
    """``path`` relative to ``base``, with forward slashes, as the tool reports a file."""
    return path.relative_to(base).as_posix()


def _restore(base: Path, done: list[tuple[Path, str, bytes | None, int | None]]) -> list[str]:
    """Undo ``done``, last first, each path walked again first; the files that could not be restored. A path that
    now goes through a link or reparse point is not followed: it is listed, as is a temporary file left behind. An
    undo changes no file's mode: a path another process has swapped for a link to some other file is never made
    writable, and a file that cannot be removed is listed."""
    left: list[str] = []
    for target, display, before, mode in reversed(done):
        try:
            _check_components(base, target, display)  # an undo never follows a link swapped in
            if before is None:
                remove_file(target)
            else:
                write_atomic(target, before, mode)
        except TemporaryFileLeft as exc:
            left.extend([display, _shown(base, exc.path)])
        except Exception:
            left.append(display)
    return left


def _apply(root: Path, writes: list[_Write], deletes: list[_Delete]) -> None:
    """The writes in patch order, then the deletes; any failure undoes what was done."""
    base = Path(os.path.abspath(root))
    done: list[tuple[Path, str, bytes | None, int | None]] = []
    current = ""
    try:
        for write in writes:
            current = write.display
            _still_as_matched(base, write.target, write.display, write.before_sha)
            write.target.parent.mkdir(parents=True, exist_ok=True)
            write_atomic(write.target, write.data, write.mode)
            done.append((write.target, write.display, write.before, write.mode))
        for delete in deletes:
            current = delete.display
            _still_as_matched(base, delete.target, delete.display, delete.before_sha)
            remove_file(delete.target)
            done.append((delete.target, delete.display, delete.before, delete.mode))
    except Exception as exc:
        known = isinstance(exc, (PatchFailed, PatchRefused, PatchInvalid, TemporaryFileLeft))
        reason = str(exc) if known else f"{type(exc).__name__}: {exc}"
        left = _restore(base, done)
        if isinstance(exc, TemporaryFileLeft):
            left.insert(0, _shown(base, exc.path))
        if left:
            raise PatchRestoreError(
                f"{current}: {reason}; these files could not be restored and are left changed: {', '.join(left)}", left,
            ) from exc
        undone = f"the {len(done)} change(s) already made were undone" if done else "no file had been changed yet"
        raise PatchFailed(f"{current}: {reason}; {undone}, so every file is as it was") from exc


def apply_patch_text(
    text: str, *, root: Path, refuse: Callable[[str], str | None], refuse_read: Callable[[str], str | None],
) -> list[FileChange]:
    """Apply the patch ``text`` to files below ``root``, all or nothing (module docstring). ``refuse`` gives the reason
    a write rule refuses an absolute path, or None; ``refuse_read`` gives the reason the read policy refuses to read
    one, or None, and is asked for every file the patch reads (an update's, a move's source, a delete's) before a byte
    of it is read. An add's path and a move's destination are written, not read: ``refuse`` judges them.

    Raises :class:`PatchInvalid` or :class:`PatchRefused` (nothing written), :class:`PatchFailed` (every change
    already made undone) or :class:`PatchRestoreError` (names the files left changed)."""
    operations = parse_patch(text)
    changes, writes, deletes = _plan(operations, root, refuse, refuse_read)
    _apply(root, writes, deletes)
    return changes


def render_changes(changes: list[FileChange]) -> str:
    """The tool's success text: one line per file with its action, its line endings and how each hunk matched."""
    lines = [f"apply_patch applied {len(changes)} file change(s), all of them:"]
    for change in changes:
        if change.action == "add":
            lines.append(f"added {change.path} (endings: {change.endings})")
        elif change.action == "delete":
            lines.append(f"deleted {change.path}")
        else:
            name = change.path if change.move_to is None else f"{change.path} -> {change.move_to}"
            verb = "updated" if change.move_to is None else "moved"
            bom = ", BOM kept" if change.bom else ""
            hunks = "; ".join(change.hunks) if change.hunks else "content unchanged"
            lines.append(f"{verb} {name} (endings: {change.endings}{bom}): {hunks}")
    return "\n".join(lines)
