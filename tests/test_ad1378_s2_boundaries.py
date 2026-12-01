"""AD-1378 S2 (#1935), L4b1, L4b2a, L4b2b1 and L4b2b2: who may remove a recording, and what the floor, the recording store, the lesson
service, the lesson port and the listen beat's pure module may import (contract D9, A38, A94, sections 8 and 15). Every use counts,
nested and ``TYPE_CHECKING`` ones included: the scan reads the syntax tree, not what a run happens to load. A scan that finds
nothing proves nothing, so each test first shows its scan finding the forms it must catch in a sample, and the real file it is about.
"""

from __future__ import annotations

import ast
import dataclasses
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src" / "probos"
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
    assert set(callers) <= {LESSON, ROUTE}  # the Captain's route (L5) is the one caller outside the service's own delegation
    assert _functions_holding(trees[LESSON], callers[LESSON]) == {"remove_recordings"}  # the facade handing it to its history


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


def test_lesson_beats_imports_no_lesson_service_or_router_and_only_the_machine_and_s1s_types() -> None:
    """The pure module of the listen beat (A94) holds what a finished listen means for the record. It imports the machine and S1's
    types for typing, never the service that uses it and never a router, so the service can be tested without it and it without
    the service."""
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
    allowed = (
        "probos.skills.violin.lesson_state", "probos.audio.hearing.features", "probos.audio.hearing.listener", "probos.audio.floor",
    )
    stdlib = set(sys.stdlib_module_names)
    others = {name for name in imported if name.split(".")[0] not in stdlib and not _under({name}, allowed)}
    assert others == set()  # nothing but the standard library, the machine and S1's types (and FloorGrant)
    assert {name for name in _imported("import numpy\nfrom probos.tools import hearing_tool\n") if name.split(".")[0] not in stdlib and not _under({name}, allowed)} == {
        "numpy", "probos.tools", "probos.tools.hearing_tool",
    }  # premise: the rule lets S1's types through and catches the rest

    def runtime_audio_imports(tree: ast.Module) -> set[str]:
        """The ``probos.audio`` modules a module imports outside an ``if TYPE_CHECKING:`` block."""
        nested = {id(node) for block in ast.walk(tree) if isinstance(block, ast.If) and ast.unparse(block.test) == "TYPE_CHECKING" for node in ast.walk(block)}
        return {
            module
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom)) and id(node) not in nested
            for module in ([alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""])
            if module.startswith("probos.audio")
        }

    assert runtime_audio_imports(ast.parse("from probos.audio.floor import FloorGrant\nif TYPE_CHECKING:\n    from probos.audio.hearing.listener import X\n")) == {
        "probos.audio.floor",
    }  # premise: the scan tells a runtime import from a typing one
    assert runtime_audio_imports(ast.parse(source)) == set()  # S1's types and FloorGrant are imported for typing only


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
    assert [field.name for field in dataclasses.fields(feedback)] == ["next_sentence", "recorded"]
    assert [field.name for field in dataclasses.fields(fields)] == ["round", "session", "measured", "recording"]
    assert (fields.round["beat"], fields.session, fields.measured, fields.recording) == ("attempt", lesson_id, None, {"recording_id": "rec"})
    for value, name, other in ((ticket, "beat", "retry"), (feedback, "recorded", True), (fields, "session", "other"), (reservation, "kind", "agent_synth")):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(value, name, other)

    # The ``lesson`` block of D12 and D22-2: exactly these four fields, and ``recorded`` is this call's, in this block only (A86).
    assert feedback.as_result() == {"next": "Listen first.", "records_audio": True, "recorded": False, "recording_note": LESSON_OPEN_NOTE}
    assert LessonFeedback("Now play.", recorded=True).as_result()["recorded"] is True
    assert feedback.as_result() is not feedback.as_result()  # a fresh block for each result: one tool's change cannot reach another's
