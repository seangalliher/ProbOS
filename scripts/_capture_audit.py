"""AD-1391 S2b (#1968): the map capture's audit hook.

The capture (``scripts/select_tests.py --capture-map``) copies this file into
its scratch directory as ``_probos_capture_audit.py`` beside a generated
``sitecustomize.py`` and puts that directory first on ``PYTHONPATH``. Every
Python process of the capture that keeps that environment, and is not started
with ``-I``, ``-E`` or ``-S``, imports it at start and calls :func:`install`.

Standard library only. Each record is one JSON line written with one
``os.write`` on a descriptor opened before the hook is added: an open is
recorded before it happens, and a killed process keeps every record it wrote.
Records: ``start`` (this process's token ``t``, the token it inherited ``p``),
``open`` (a repository path that is not Python source ``f``, and the test file
reading it ``r``, or ``""``: doubt), ``spawn`` (a process-creation event ``e``
and its program ``prog``), ``error`` (the hook failed, or could not be
installed; the capture then has no open-tracking evidence). A process whose
hook cannot be installed, or does not answer ``INSTALLED_EVENT`` after its
registration (S2b P-23c), does not run on: it exits with
``INSTALL_FAILED_EXIT`` before any code of its own (S2b P-19c).
"""

from __future__ import annotations

import json
import ntpath
import os
import sys
import threading

RECORDS_VARIABLE = "PROBOS_CAPTURE_RECORDS"
ROOT_VARIABLE = "PROBOS_CAPTURE_ROOT"
TOKEN_VARIABLE = "PROBOS_CAPTURE_TOKEN"
CONTEXT_VARIABLE = "PROBOS_CAPTURE_CONTEXT"
#: Every enclosing capture, a JSON list of ``[records directory, token]``
#: pairs (S2b D6): the inner root writes one start record into each, naming
#: that token, then drops the variable.
OUTER_VARIABLE = "PROBOS_CAPTURE_OUTER"
#: The audit events that start a process. ``subprocess.Popen`` is not one: on
#: Windows it raises ``_winapi.CreateProcess`` as well, which is counted.
SPAWN_EVENTS: frozenset[str] = frozenset(
    {
        "_winapi.CreateProcess",
        "os.system",
        "os.spawn",
        "os.exec",
        "os.startfile",
        "os.posix_spawn",
    }
)
#: Context phases whose opens belong to the running test; every other phase,
#: and no context, is doubt.
READER_PHASES: frozenset[str] = frozenset({"setup", "run"})
UNKNOWN_PROGRAM = "?"
#: The exit status of a process whose hook could not be installed (S2b P-19c):
#: it ends before running any code of its own, so it opens nothing unrecorded.
INSTALL_FAILED_EXIT = 86
#: The audit event ``install`` raises right after adding the hook; only this
#: hook answers it (S2b P-23c, D19). An earlier audit hook can refuse the
#: registration without ``sys.addaudithook`` raising, so the answer, not the
#: absence of an exception, shows the hook was added.
INSTALLED_EVENT = "probos.capture.installed"
#: Not counted (not in ``SPAWN_EVENTS``) and never recorded: it names the
#: program of the ``_winapi.CreateProcess`` event that the same frame raises
#: next on the same thread (S2b D15). ``subprocess`` raises it with the final
#: executable and command line, then passes those to ``_winapi.CreateProcess``
#: (CPython 3.12.13 ``Lib/subprocess.py:1534``, ``:1538``); ``multiprocessing``
#: calls ``_winapi.CreateProcess`` directly, with the interpreter's path as the
#: application name (``Lib/multiprocessing/popen_spawn_win32.py:75-77``).
POPEN_EVENT = "subprocess.Popen"
_SKIPPED_SUFFIXES = (".py", ".pyc", ".pyo", ".pyd", ".pth")
_SKIPPED_PARTS = frozenset({".git", "__pycache__"})
_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND | getattr(os, "O_BINARY", 0)

_state = threading.local()
_fd: int | None = None
_token = ""
_root = ""
_seen: set[tuple[str, str]] = set()


def first_word(command_line: str) -> str:
    """The program of a Windows command line: a leading quoted run, else the
    text before the first blank."""
    text = command_line.lstrip()
    if text.startswith('"'):
        end = text.find('"', 1)
        return text[1:] if end < 0 else text[1:end]
    return text.split(None, 1)[0] if text else ""


def program_name(event: str, args: tuple[object, ...]) -> str:
    """The lower-case base name, without ``.exe``, of the program a spawn event
    or ``subprocess.Popen`` names; ``?`` when the event does not say.

    ``_winapi.CreateProcess`` is named by its application name only, never by
    its command-line argument: on CPython 3.12.13 that argument is not the
    command line (``Modules/_winapi.c:1240``, ``:1255-1256``; S2b D15)."""
    raw: object = None
    if event == "_winapi.CreateProcess":
        raw = args[0] if args and isinstance(args[0], str) else None
    elif event == POPEN_EVENT:
        executable = args[0] if args else None
        command = args[1] if len(args) > 1 else None
        if executable is not None:
            raw = executable
        elif isinstance(command, str):
            raw = first_word(command)
        elif isinstance(command, (list, tuple)) and command:
            raw = command[0]
    elif event == "os.system":
        raw = "cmd"
    elif event == "os.spawn":
        raw = args[1] if len(args) > 1 else None
    elif args:
        raw = args[0]
    try:
        text = os.fsdecode(raw) if raw is not None else ""
    except TypeError:
        text = ""
    name = ntpath.basename(text.strip()).lower()
    if name.endswith(".exe"):
        name = name[: -len(".exe")]
    return name or UNKNOWN_PROGRAM


def spawn_program(event: str, args: tuple[object, ...], caller: object) -> str | None:
    """The program a spawn event records, or ``None`` for ``subprocess.Popen``,
    which records nothing and leaves ``(caller, name)`` on this thread.

    The next ``_winapi.CreateProcess`` of the thread always clears it, and
    takes its name only when its own caller is that same frame object: a
    ``Popen`` whose process never starts leaves a name no other caller can
    take. ``caller`` ``None`` (no Python frame) never leaves a name."""
    if event == POPEN_EVENT:
        _state.pending = None if caller is None else (caller, program_name(event, args))
        return None
    name = program_name(event, args)
    if event == "_winapi.CreateProcess":
        pending = getattr(_state, "pending", None)
        _state.pending = None
        if pending is not None and pending[0] is caller:
            name = pending[1]
    return name


def reader_of(context: str) -> str:
    """The test file reading during ``context`` (``<node id>|<phase>``), or
    ``""`` (doubt) outside a test's setup or call."""
    node, separator, phase = context.rpartition("|")
    if not separator or phase not in READER_PHASES:
        return ""
    path, separator, _rest = node.partition("::")
    if not separator or not path:
        return ""
    return path.replace("\\", "/")


def relative_path(path: object, root: str) -> str | None:
    """``path`` relative to ``root`` in POSIX form, when it is under ``root``
    and is not Python source, a ``.git`` or a ``__pycache__`` entry."""
    if path is None or isinstance(path, int):
        return None
    text = os.fsdecode(path)  # type: ignore[arg-type]
    if text.startswith("\\\\?\\"):
        text = text[4:]
    full = os.path.abspath(text)
    prefix = os.path.normcase(os.path.abspath(root)) + os.sep
    if not os.path.normcase(full).startswith(prefix):
        return None
    relative = full[len(prefix) :].replace("\\", "/")
    if not relative or _SKIPPED_PARTS.intersection(relative.split("/")):
        return None
    if relative.lower().endswith(_SKIPPED_SUFFIXES):
        return None
    return relative


def _line(record: dict[str, object]) -> bytes:
    return (json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n").encode("ascii")


def _write(record: dict[str, object]) -> None:
    if _fd is not None:
        os.write(_fd, _line(record))


def _hook(event: str, args: tuple[object, ...]) -> None:
    if event != "open" and event != POPEN_EVENT and event not in SPAWN_EVENTS:
        if event == INSTALLED_EVENT and len(args) == 1 and isinstance(args[0], list):
            # S2b P-23b: the answer ``install`` waits for (D19).
            args[0].append(_token)
        return
    if getattr(_state, "busy", False):
        return
    _state.busy = True
    try:
        if event == "open":
            relative = relative_path(args[0] if args else None, _root)
            if relative is not None:
                reader = reader_of(os.environ.get(CONTEXT_VARIABLE, ""))
                key = (reader, relative)
                if key not in _seen:
                    _seen.add(key)
                    _write({"k": "open", "t": _token, "r": reader, "f": relative})
        else:
            # The audit machinery calls the hook directly, so frame 1 is the
            # Python code that raised the event.
            try:
                caller: object = sys._getframe(1)
            except ValueError:
                caller = None
            program = spawn_program(event, args, caller)
            if program is not None:
                _write({"k": "spawn", "t": _token, "e": event, "prog": program})
    except Exception as exc:
        # Log-and-degrade: the error record voids the capture's open tracking.
        # If even that write fails, the exception propagates into the audited
        # call, the test fails and the capture is red: never a silent loss.
        _write({"k": "error", "t": _token, "x": f"{type(exc).__name__}: {exc}"[:200]})
    finally:
        _state.busy = False


def install() -> None:
    """Start recording, once per process, when the capture's variables are set."""
    global _fd, _token, _root
    records = os.environ.get(RECORDS_VARIABLE, "")
    root = os.environ.get(ROOT_VARIABLE, "")
    if _fd is not None or not records or not root:
        return
    try:
        parent = os.environ.get(TOKEN_VARIABLE, "")
        token = os.urandom(16).hex()
        _fd = os.open(os.path.join(records, f"{token}.jsonl"), _FLAGS)
        _token, _root = token, os.path.abspath(root)
        os.environ[TOKEN_VARIABLE] = token
        _write({"k": "start", "t": token, "p": parent, "pid": os.getpid()})
        try:
            outers = json.loads(os.environ.pop(OUTER_VARIABLE, "") or "[]")
        except json.JSONDecodeError:
            outers = []  # every enclosing capture then sees a deficit: its flag is false
        for pair in outers if isinstance(outers, list) else []:
            if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(v, str) for v in pair)):
                continue
            outer = os.open(os.path.join(pair[0], f"{token}.jsonl"), _FLAGS)
            try:
                os.write(outer, _line({"k": "start", "t": token, "p": pair[1], "pid": os.getpid()}))
            finally:
                os.close(outer)
        sys.addaudithook(_hook)
        # S2b P-23c (D19): ``sys.addaudithook`` returns without adding the hook
        # when an earlier audit hook refuses it with an exception CPython
        # suppresses, so no exception is no proof. The hook must answer this
        # event, or the process ends below like any other failed install.
        heard: list[str] = []
        sys.audit(INSTALLED_EVENT, heard)
        if heard != [token]:
            raise RuntimeError(
                "sys.addaudithook did not add the hook: an earlier audit hook refused it"
            )
    except Exception as exc:
        # S2b P-19c: fail closed. ``site`` catches an exception from
        # ``sitecustomize`` and runs the program on, which would leave a
        # ``start`` standing for a hook that was never added. So: an ``error``
        # record if the descriptor is open (it voids the capture's open
        # tracking), a line on stderr, and exit before any of this process's
        # own code runs. Both writes are best effort: the exit is the signal.
        detail = f"install: {type(exc).__name__}: {exc}"[:200]
        try:
            _write({"k": "error", "t": _token, "x": detail})
        except Exception:
            pass
        try:
            sys.stderr.write(f"probos capture: the audit hook was not installed ({detail})\n")
            sys.stderr.flush()
        except Exception:
            pass
        os._exit(INSTALL_FAILED_EXIT)
