"""AD-1378 S2 (#1935), L4b1, L4b2a, L4b2b1, L4b2b2, L4b2b3a, L4b2b3b1, L4b2b3b2, L4c1 and L5a: who may remove a recording, what the floor, the recording store,
the lesson service, the lesson port, the beats' pure module and the tools' shared lesson hook may import, what the Captain's routes may reach and import, and that the lesson port is the service's own
signature (contract D9, A38, A94, A111, A129, sections 8 and 15). Every use counts, nested and ``TYPE_CHECKING`` ones included: the scan reads the syntax tree, not what a
run happens to load. A scan that finds nothing proves nothing, so each test first shows its scan finding the forms it must catch in a sample, and
the real file it is about.
"""

from __future__ import annotations

import ast
import dataclasses
import inspect
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src" / "probos"
HXI_FIXTURES = REPO / "ui" / "src" / "__tests__" / "fixtures" / "ad1378"
LESSON = "skills/violin/lesson.py"
ROUTE = "routers/lessons.py"
NO_SKILL_OR_ROUTER = ("probos.skills", "probos.routers")


def _imported(source: str) -> set[str]:
    """Every module a source text imports; ``from a import b`` names ``a`` and ``a.b`` (b may be a submodule)."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports are not used here"
            module = node.module or ""
            names |= {module, *(f"{module}.{alias.name}" for alias in node.names)}
    return names


def _under(names: set[str], prefixes: tuple[str, ...]) -> list[str]:
    return sorted(name for name in names if any(name == prefix or name.startswith(prefix + ".") for prefix in prefixes))


def _uses(tree: ast.AST, name: str) -> list[ast.AST]:
    """Each use of ``name``: a call, a callable handed on (``run_in_executor(None, store.remove_by_captain)``), a bare name
    or a ``getattr`` string. A ``def`` of it is not a use."""
    return [
        node
        for node in ast.walk(tree)
        if (isinstance(node, ast.Attribute) and node.attr == name)
        or (isinstance(node, ast.Name) and node.id == name)
        or (isinstance(node, ast.Constant) and node.value == name)
    ]


def _functions_holding(tree: ast.AST, nodes: list[ast.AST]) -> set[str]:
    """The names of the functions that contain any of ``nodes``."""
    return {
        fn.name
        for fn in ast.walk(tree)
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(node in nodes for node in ast.walk(fn))
    }


def _trees() -> dict[str, ast.AST]:
    files = sorted(SRC.rglob("*.py"))
    assert len(files) > 500  # premise: the scan reads the real tree
    return {path.relative_to(SRC).as_posix(): ast.parse(path.read_text(encoding="utf-8")) for path in files}


def test_only_the_route_removes_recordings() -> None:
    sample = ast.parse(
        "store.remove_by_captain(x)\n"
        "async def f(self):\n    await self._store.remove_by_captain(x)\n"
        "loop.run_in_executor(None, store.remove_by_captain, x)\n"
        "getattr(store, 'remove_by_captain')\n"
        "def remove_by_captain(self): ...\n"
    )
    assert len(_uses(sample, "remove_by_captain")) == 4  # premise: every form of a call or a handed-on callable, and not a def

    trees = _trees()
    removers = {rel: _uses(tree, "remove_by_captain") for rel, tree in trees.items()}
    removers = {rel: uses for rel, uses in removers.items() if uses}
    assert set(removers) == {LESSON}  # the store defines it; only the lesson service calls it
    assert len(removers[LESSON]) == 1
    assert _functions_holding(trees[LESSON], removers[LESSON]) == {"remove_recordings"}  # not an expiry, not a reconcile, not a tool

    callers = {rel: _uses(tree, "remove_recordings") for rel, tree in trees.items()}
    callers = {rel: uses for rel, uses in callers.items() if uses}
    assert set(callers) == {LESSON, ROUTE}  # AD-1378 S2 L5a: the route exists now, so it must be the caller
    assert _functions_holding(trees[LESSON], callers[LESSON]) == {"remove_recordings"}  # the facade handing it to its history
    assert _functions_holding(trees[ROUTE], callers[ROUTE]) == {"delete_recordings"}  # and the Captain's removal is the one handler


def test_labels_pinned() -> None:
    """D17: how a recording is named wherever the HXI shows it. The strings are the Captain's, so they are written out here, and
    the HXI's fixture of the recordings carries them."""
    from probos.routers import lessons as lessons_routes
    from probos.skills.violin.lesson_record import CAPTAIN_LABEL, VOICE, agent_label

    assert CAPTAIN_LABEL == "The Captain's violin"
    assert VOICE == "playing a synthesizer voice"
    assert agent_label("Ezri") == "Ezri, playing a synthesizer voice"
    fixture = json.loads((HXI_FIXTURES / "lessons-recordings.json").read_text(encoding="utf-8"))  # a missing fixture fails here
    shown = [(group["callsign"], entry["label"]) for group in fixture["lessons"] for entry in group["recordings"]]
    assert {label for _, label in shown} == {CAPTAIN_LABEL, agent_label("Ezri"), agent_label("Odo")}  # premise: both forms are in it
    assert all(label in (CAPTAIN_LABEL, agent_label(callsign)) for callsign, label in shown)
    assert lessons_routes.UNLABELLED_RECORDING == "A lesson recording (its beat did not complete)"


def test_routes_call_the_store_through_three_methods_only() -> None:
    """The Captain's routes call the recording store through ``list_recordings``, ``total_bytes`` and ``audio_path`` only: they never
    reserve, commit, discard, reconcile, write a lesson record or order a removal (a removal goes through ``LessonService``, which
    announces it). A listing is not a pure read: it also finishes an unlink that an earlier removal left pending (``complete_unlink``,
    the store's own clean-up)."""
    from probos.audio.recordings import RecordingStore

    methods = sorted(name for name, member in vars(RecordingStore).items() if not name.startswith("_") and callable(member))
    assert {"reserve", "commit", "discard_uncommitted", "list_recordings", "audio_path", "audio_size", "remove_by_captain", "reconcile"} <= set(methods)
    assert {"total_bytes", "write_lesson", "read_lessons"} <= set(methods)  # premise: these are the protocol's methods
    allowed = {"list_recordings", "total_bytes", "audio_path"}
    sample = ast.parse(
        "await store.list_recordings()\nrun(store.total_bytes)\ngetattr(store, 'audio_path')\n"
        "await self._s.write_lesson(a, b)\nstore.commit(r)\nawait store.remove_by_captain(x)\n"
    )
    assert {name for name in methods if _uses(sample, name)} == allowed | {"write_lesson", "commit", "remove_by_captain"}  # premise: each form
    route = ast.parse((SRC / ROUTE).read_text(encoding="utf-8"))
    assert {name for name in methods if _uses(route, name)} == allowed  # the route finds exactly the three it calls


def test_routes_import_no_event_type() -> None:
    """The routes emit nothing: ``LessonService`` is the one owner of ``lesson_changed`` and ``lesson_recordings_removed``. They import
    no ``EventType`` and nothing of the admission service or of the expressive and hearing internals."""
    forbidden = ("probos.events", "probos.admission", "probos.audio.expressive", "probos.audio.hearing")
    sample_source = (
        "from probos.events import EventType\nimport probos.admission\nfrom probos.audio.expressive import host_client\n"
        "if TYPE_CHECKING:\n    from probos.audio.hearing.control import HearingControl\nfrom probos.audio import recordings\n"
    )
    assert _under(_imported(sample_source), forbidden) == [
        "probos.admission", "probos.audio.expressive", "probos.audio.expressive.host_client", "probos.audio.hearing.control",
        "probos.audio.hearing.control.HearingControl", "probos.events", "probos.events.EventType",
    ]  # premise: the scan sees each form of import, a type-only one too, and lets the recording store through
    sample = ast.parse("runtime.emit_event(EventType.X, {})\nself._emit(1)\nemit(2)\n")
    assert all(_uses(sample, name) for name in ("EventType", "emit_event", "_emit", "emit"))  # premise: and each way of naming an emit
    for rel in (ROUTE, "routers/audio.py"):
        path = SRC / rel
        assert path.is_file(), rel
        source = path.read_text(encoding="utf-8")
        assert "from fastapi import" in source  # premise: it is the right file, and the scan reads it
        assert _under(_imported(source), forbidden) == [], rel
        tree = ast.parse(source)
        assert [name for name in ("EventType", "emit_event", "_emit", "emit") if _uses(tree, name)] == [], rel


def test_floor_and_recordings_import_no_skill_or_router() -> None:
    assert _under(_imported("from probos.skills.violin import lesson\nimport probos.routers.lessons\n"), NO_SKILL_OR_ROUTER) == [
        "probos.routers.lessons", "probos.skills.violin", "probos.skills.violin.lesson",
    ]  # premise: the scan sees both forms of import
    assert _under(_imported("def f():\n    from probos.skills import violin\n"), NO_SKILL_OR_ROUTER) == [
        "probos.skills", "probos.skills.violin",
    ]  # and one inside a function
    for name in ("floor.py", "recordings.py"):
        path = SRC / "audio" / name
        assert path.is_file(), name
        assert _under(_imported(path.read_text(encoding="utf-8")), NO_SKILL_OR_ROUTER) == [], name


def test_skill_lesson_imports_no_router() -> None:
    assert _under(_imported("if TYPE_CHECKING:\n    from probos.routers import lessons\n"), ("probos.routers",)) == [
        "probos.routers", "probos.routers.lessons",
    ]  # premise: a type-only import counts too
    imported = _imported((SRC / LESSON).read_text(encoding="utf-8"))
    assert "probos.audio.recordings" in imported  # premise: it is the right file, and it reaches the store through its module
    assert _under(imported, ("probos.routers",)) == []


def test_lesson_port_imports_no_skill() -> None:
    """The hearing and synth tools may not import ``probos.skills.violin`` (S1's boundary), so the types they share with the
    lesson service live in a module that imports no skill, no router and nothing outside the standard library but the recording
    store, which itself imports only the standard library (A38, A77)."""
    stdlib = set(sys.stdlib_module_names)
    sample = _imported("import numpy\nfrom dataclasses import dataclass\nfrom probos.skills.violin import lesson\n")
    assert {name.split(".")[0] for name in sample} - stdlib == {"numpy", "probos"}  # premise: the scan finds what is not the stdlib's
    assert _under(sample, NO_SKILL_OR_ROUTER) == ["probos.skills.violin", "probos.skills.violin.lesson"]

    path = SRC / "tools" / "lesson_port.py"
    assert path.is_file()
    imported = _imported(path.read_text(encoding="utf-8"))
    assert "dataclasses.dataclass" in imported  # premise: it is the right file, and the scan reads it
    assert _under(imported, NO_SKILL_OR_ROUTER) == []
    # AD-1378 S2 A38 (revision 2j, A77): the one module of this repository the port may import is the recording store's, for the
    # ``Reservation`` a beat ticket holds; nothing else of probos, and nothing that is not the standard library's.
    def not_allowed(names: set[str]) -> set[str]:
        return {
            name for name in names if name.split(".")[0] not in stdlib and not (name + ".").startswith("probos.audio.recordings.")
        }

    assert not_allowed(_imported("from probos.audio.recordings import Reservation\nimport probos.audio.floor\nimport numpy\n")) == {
        "probos.audio.floor", "numpy",
    }  # premise: the rule lets the store through and catches the rest
    assert "probos.audio.recordings" in imported  # premise: the allowance is the one the port uses
    assert not_allowed(imported) == set()
    store = _imported((SRC / "audio" / "recordings.py").read_text(encoding="utf-8"))
    assert "asyncio" in store  # premise: it is the right file, and the scan reads it
    assert {name.split(".")[0] for name in store} <= stdlib  # so the port still reaches no skill, no router and no tool


def test_lesson_hook_imports_only_the_floor_and_the_port() -> None:
    """What the two tools share for their lesson hooks (L4c1) is read by tools that may not import ``probos.skills.violin`` or
    ``probos.audio.expressive`` (S1's boundary), so it reaches the service through the port only, and the floor for its hold: nothing
    of this repository but those two, and nothing outside the standard library."""
    stdlib = set(sys.stdlib_module_names)
    allowed = ("probos.audio.floor", "probos.tools.lesson_port")

    def not_allowed(names: set[str]) -> set[str]:
        return {
            name
            for name in names
            if name.split(".")[0] not in stdlib and not any(name == item or name.startswith(item + ".") for item in allowed)
        }

    sample = (
        "import asyncio\nimport numpy\nfrom probos.audio.floor import AudioFloor\nfrom probos.tools.lesson_port import BeatTicket\n"
        "from probos.skills.violin import lesson\nif TYPE_CHECKING:\n    from probos.audio.expressive import host_client\n"
    )
    assert not_allowed(_imported(sample)) == {
        "numpy", "probos.skills.violin", "probos.skills.violin.lesson", "probos.audio.expressive", "probos.audio.expressive.host_client",
    }  # premise: the rule lets the floor, the port and the standard library through and catches the rest, a type-only import too

    path = SRC / "tools" / "lesson_hook.py"
    assert path.is_file()
    imported = _imported(path.read_text(encoding="utf-8"))
    assert {"asyncio", "probos.audio.floor"} <= imported  # premise: it is the right file, and the scan reads it
    assert not_allowed(imported) == set()
    assert _under(imported, NO_SKILL_OR_ROUTER) == []


def test_lesson_beats_imports_no_lesson_service_or_router_and_only_the_machine_and_s1s_types() -> None:
    """The pure module of the listen beat (A94) holds what a finished beat means for the record. It imports the machine, S1's types
    for typing and the standard-library-only modules that measure and judge at runtime (A111: ``probos.audio.hearing.compare`` and
    ``.features``, ``probos.skills.violin.progress`` and, for the level under which a play is silent, S0's
    ``probos.audio.expressive.protocol``), never the service that uses it and never a router, so the service can be tested without
    it and it without the service."""
    service_or_router = ("probos.skills.violin.lesson", "probos.routers")
    sample = _imported("from probos.skills.violin.lesson import _LessonBeats\nimport probos.routers.lessons\n")
    assert _under(sample, service_or_router) == [
        "probos.routers.lessons", "probos.skills.violin.lesson", "probos.skills.violin.lesson._LessonBeats",
    ]  # premise: the scan sees both forms of import
    assert _under(_imported("from probos.skills.violin.lesson_state import Event\n"), service_or_router) == []  # and not its sibling modules

    path = SRC / "skills" / "violin" / "lesson_beats.py"
    assert path.is_file()
    source = path.read_text(encoding="utf-8")
    imported = _imported(source)
    assert "probos.skills.violin.lesson_state.Event" in imported  # premise: it is the right file, and the scan reads it
    assert _under(imported, service_or_router) == []
    # A111 (L4b2b3a): the measuring needs ``compare_attempt``, ``HeardNote``, ``HeardPhrase`` and ``lesson_stats``, so the allowed set
    # gains the two audio modules that hold them and ``progress``; ``listener`` and ``floor`` stay typing-only (below).
    # A111 (L4b2b3b1): ``play_event`` takes S0's own silence level, ``SILENT_DBFS``, from ``probos.audio.expressive.protocol`` (standard
    # library only, and it imports only ``expressive.phrase``) at runtime, and names ``PlayOutcome`` (``expressive.host_client``) in
    # annotations only; so the allowed set gains both modules, and the exact runtime set below gains the protocol module alone.
    allowed = (
        "probos.skills.violin.lesson_state", "probos.skills.violin.progress", "probos.audio.hearing.features",
        "probos.audio.hearing.compare", "probos.audio.hearing.listener", "probos.audio.floor",
        "probos.audio.expressive.protocol", "probos.audio.expressive.host_client",
    )
    stdlib = set(sys.stdlib_module_names)
    others = {name for name in imported if name.split(".")[0] not in stdlib and not _under({name}, allowed)}
    assert others == set()  # nothing but the standard library, the machine, S1's types and the modules that measure
    assert {name for name in _imported("import numpy\nfrom probos.tools import hearing_tool\n") if name.split(".")[0] not in stdlib and not _under({name}, allowed)} == {
        "numpy", "probos.tools", "probos.tools.hearing_tool",
    }  # premise: the rule lets S1's types through and catches the rest
    sample = "from probos.audio.expressive.protocol import SILENT_DBFS\nfrom probos.audio.expressive import phrase\n"
    assert {name for name in _imported(sample) if name.split(".")[0] not in stdlib and not _under({name}, allowed)} == {
        "probos.audio.expressive", "probos.audio.expressive.phrase",
    }  # premise: S0's protocol module is let through, and the rest of its package is not

    def runtime_imports(tree: ast.Module, prefix: str) -> set[str]:
        """The modules under ``prefix`` that a module imports outside an ``if TYPE_CHECKING:`` block."""
        nested = {id(node) for block in ast.walk(tree) if isinstance(block, ast.If) and ast.unparse(block.test) == "TYPE_CHECKING" for node in ast.walk(block)}
        return {
            module
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom)) and id(node) not in nested
            for module in ([alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""])
            if module.startswith(prefix)
        }

    assert runtime_imports(ast.parse("from probos.audio.floor import FloorGrant\nif TYPE_CHECKING:\n    from probos.audio.hearing.listener import X\n"), "probos.audio") == {
        "probos.audio.floor",
    }  # premise: the scan tells a runtime import from a typing one
    # The exact runtime set (A111): the comparison, S1's heard types and S0's protocol module (``SILENT_DBFS``, L4b2b3b1), and nothing
    # else of the audio package. The listener, the floor grant and S0's ``PlayOutcome`` are named in annotations only, so the module
    # reads no clock, mute or file through them.
    assert runtime_imports(ast.parse(source), "probos.audio") == {
        "probos.audio.hearing.compare", "probos.audio.hearing.features", "probos.audio.expressive.protocol",
    }
    assert runtime_imports(ast.parse(source), "probos.skills") == {"probos.skills.violin.lesson_state", "probos.skills.violin.progress"}
    assert runtime_imports(ast.parse(source), "probos.tools") == set()  # and not the lesson port or a tool


def test_a_lesson_refusal_is_frozen_and_carries_a_code_and_a_message() -> None:
    from probos.tools.lesson_port import LessonRefusal

    refusal = LessonRefusal("hearing_muted", "Hearing is muted for Ezri.")

    assert [field.name for field in dataclasses.fields(refusal)] == ["code", "message"]
    assert (refusal.code, refusal.message) == ("hearing_muted", "Hearing is muted for Ezri.")
    assert refusal == LessonRefusal("hearing_muted", "Hearing is muted for Ezri.") and refusal != LessonRefusal("lesson_not_found", refusal.message)
    with pytest.raises(dataclasses.FrozenInstanceError):
        refusal.code = "lesson_not_found"  # type: ignore[misc]


def test_a_beat_ticket_the_feedback_block_and_the_take_fields_are_frozen_and_carry_their_fields() -> None:
    from probos.audio.recordings import Reservation
    from probos.tools.lesson_port import LESSON_OPEN_NOTE, BeatTicket, LessonFeedback, TakeLessonFields

    lesson_id = "lesson-20261201T030000Z-bbbbbbbb"
    reservation = Reservation("rec-20261201T030000Z-aaaaaaaa", lesson_id, "captain_instrument", Path("rec.wav"))
    ticket = BeatTicket(lesson_id, 1, "phrase", "listen", reservation)
    feedback = LessonFeedback("Listen first.", recorded=False)
    fields = TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": "attempt"}, lesson_id, None, {"recording_id": "rec"})

    assert [field.name for field in dataclasses.fields(ticket)] == ["lesson_id", "round", "beat", "kind", "reservation"]
    assert (ticket.lesson_id, ticket.round, ticket.beat, ticket.kind, ticket.reservation) == (lesson_id, 1, "phrase", "listen", reservation)
    assert [field.name for field in dataclasses.fields(feedback)] == ["next_sentence", "recorded", "measured"]  # A110: the third field
    assert feedback.measured is None  # and it defaults to none, so every call that measures nothing builds its feedback as before
    assert [field.name for field in dataclasses.fields(fields)] == ["round", "session", "measured", "recording"]
    assert (fields.round["beat"], fields.session, fields.measured, fields.recording) == ("attempt", lesson_id, None, {"recording_id": "rec"})
    for value, name, other in ((ticket, "beat", "retry"), (feedback, "recorded", True), (fields, "session", "other"), (reservation, "kind", "agent_synth")):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(value, name, other)

    # The ``lesson`` block of D12 and D22-2: exactly these four fields, and ``recorded`` is this call's, in this block only (A86). A
    # feedback with no measured block is the same four fields as before the third field existed (A110).
    assert feedback.as_result() == {"next": "Listen first.", "records_audio": True, "recorded": False, "recording_note": LESSON_OPEN_NOTE}
    assert list(feedback.as_result()) == ["next", "records_audio", "recorded", "recording_note"]
    assert LessonFeedback("Now play.", recorded=True).as_result()["recorded"] is True
    assert feedback.as_result() is not feedback.as_result()  # a fresh block for each result: one tool's change cannot reach another's
    # With a measured block the result gains ``measured``, last, as a deep copy of the whole block (its ``note`` included).
    figures = {"against": {"round": 1}, "method": "probos.audio.hearing.compare v1", "stats": {"note_errors": 0}, "note": "Her notes are exact pitches."}
    measuring = LessonFeedback("Now play.", recorded=True, measured=figures)
    assert list(measuring.as_result()) == ["next", "records_audio", "recorded", "recording_note", "measured"]
    assert measuring.as_result()["measured"] == figures and measuring.as_result()["measured"] is not figures
    measuring.as_result()["measured"]["stats"]["note_errors"] = 9
    assert figures["stats"]["note_errors"] == 0 and measuring.measured == figures  # a result changed by its reader changes nothing held
    assert LessonFeedback("Now play.", recorded=True, measured=None).as_result() == LessonFeedback("Now play.", recorded=True).as_result()


def _call_shape(function: Any) -> tuple[bool, list[tuple[str, str, Any]]]:
    """What a caller of a method depends on: whether it is a coroutine function and, for each parameter after ``self``, its name,
    its kind (positional, keyword-only, ...) and its default. Annotations are left out: the port types what it may not import ``Any``."""
    parameters = list(inspect.signature(function).parameters.values())
    assert parameters[0].name == "self"
    return inspect.iscoroutinefunction(function), [(item.name, item.kind.name, item.default) for item in parameters[1:]]


def test_the_lesson_port_names_the_calls_the_service_implements_with_the_parameters_the_service_takes() -> None:
    """A tool is written against ``LessonPort`` and run against ``LessonService`` (contract section 9, A77, A129): a tool that hands a
    completion its outcome by keyword must find the service taking it by keyword, and the call the port says is synchronous
    (``offer_note``) must not need an ``await``."""
    from probos.skills.violin.lesson import LessonService
    from probos.tools.lesson_port import LessonPort

    class Reference:
        async def complete(self, ticket: Any, *, outcome: Any, floor: Any = None) -> Any: ...

    class Same:
        async def complete(self, ticket: Any, *, outcome: Any, floor: Any = None) -> Any: ...

    class Positional:  # a keyword-only parameter that became positional-or-keyword
        async def complete(self, ticket: Any, outcome: Any, floor: Any = None) -> Any: ...

    class Renamed:
        async def complete(self, ticket: Any, *, result: Any, floor: Any = None) -> Any: ...

    class Defaulted:
        async def complete(self, ticket: Any, *, outcome: Any, floor: Any = 1) -> Any: ...

    class Short:  # a parameter fewer
        async def complete(self, ticket: Any, *, outcome: Any) -> Any: ...

    class Blocking:  # no longer a coroutine function
        def complete(self, ticket: Any, *, outcome: Any, floor: Any = None) -> Any: ...

    reference = _call_shape(Reference.complete)
    assert _call_shape(Same.complete) == reference  # premise: the comparison holds for what is the same, and
    assert [_call_shape(drifted.complete) == reference for drifted in (Positional, Renamed, Defaulted, Short, Blocking)] == [False] * 5

    calls = ("begin_beat", "observe_muted", "offer_note", "complete_listen", "complete_play")
    named = sorted(name for name, member in vars(LessonPort).items() if not name.startswith("_") and inspect.isfunction(member))
    assert named == sorted(calls)  # the port names these five calls and no other
    for name in calls:
        assert _call_shape(getattr(LessonService, name)) == _call_shape(getattr(LessonPort, name)), name

    # premise: the real classes hold what the comparison tells apart, so the loop above can fail: one call is not a coroutine, the
    # completions take everything but their ticket by keyword and the listen's floor has a default.
    assert [name for name in calls if not inspect.iscoroutinefunction(LessonPort.__dict__[name])] == ["offer_note"]
    kinds = {name: [kind for _, kind, _ in _call_shape(LessonPort.__dict__[name])[1]] for name in ("complete_listen", "complete_play")}
    assert kinds == {
        "complete_listen": ["POSITIONAL_OR_KEYWORD", "KEYWORD_ONLY", "KEYWORD_ONLY", "KEYWORD_ONLY", "KEYWORD_ONLY"],
        "complete_play": ["POSITIONAL_OR_KEYWORD", "KEYWORD_ONLY", "KEYWORD_ONLY", "KEYWORD_ONLY"],
    }
    assert [item[0] for item in _call_shape(LessonPort.__dict__["complete_play"])[1]] == ["ticket", "take", "phrase", "outcome"]
    assert _call_shape(LessonPort.__dict__["complete_listen"])[1][-1] == ("floor", "KEYWORD_ONLY", None)


def test_the_take_record_markers_record_path_is_synchronous_and_takes_the_take_as_s0s_service_does() -> None:
    """The lesson names the path of a take's record before the take is closed (A63, A76), so the marker's ``record_path`` is a plain
    call: a coroutine would hand the lesson something it has to await."""
    from probos.skills.violin.lesson import TakeRecordMarker
    from probos.skills.violin.practice_record import PracticeRecordService

    class Awaited:  # premise: a call that has to be awaited is not the same shape
        async def record_path(self, take: Any) -> str: ...

    shape = _call_shape(PracticeRecordService.record_path)
    assert shape == (False, [("take", "POSITIONAL_OR_KEYWORD", inspect.Parameter.empty)])
    assert _call_shape(TakeRecordMarker.record_path) == shape
    assert _call_shape(Awaited.record_path) != shape
