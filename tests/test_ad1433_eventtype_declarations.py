"""AD-1433 (#1991): the per-domain declarations EventType is composed from.

``probos.event_registry`` holds one plain class per module; ``probos.events`` composes them,
in the order of ``_DECLARATIONS``, with ``_member_pairs``. These tests pin that each declaration
module is composed once, what ``_member_pairs`` accepts and refuses, and the import boundary
of the package: only ``probos/events.py`` names it, and its modules import nothing.
"""

from __future__ import annotations

import ast
import importlib
import pkgutil
from pathlib import Path

import pytest

import probos
import probos.event_registry
from probos import events

SRC = Path(probos.__file__).parent
REGISTRY = "event_registry"

_FORMS = (
    "import probos.event_registry\n"
    "from probos.event_registry import crew\n"
    "from probos import event_registry\n"
    "from .event_registry.crew import CrewNames\n"
    "from . import event_registry\n"
    "importlib.import_module('probos.event_registry.crew')\n"
)


def _names_the_registry(tree: ast.AST) -> list[int]:
    """Line numbers of each import of the declaration package, in any form, and of a dotted-name string of it."""
    hits: list[int] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            hits += [node.lineno for alias in node.names if alias.name.split(".")[:2] == ["probos", REGISTRY]]
        elif isinstance(node, ast.ImportFrom):
            parts = (node.module or "").split(".")
            by_alias = any(alias.name == REGISTRY for alias in node.names) and (parts == ["probos"] or node.level > 0)
            if REGISTRY in parts or by_alias:
                hits.append(node.lineno)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith(f"probos.{REGISTRY}"):
            hits.append(node.lineno)
    return hits


def test_every_declaration_module_is_composed_exactly_once() -> None:
    declared: list[type] = []
    for info in pkgutil.iter_modules(probos.event_registry.__path__):
        module = importlib.import_module(f"probos.event_registry.{info.name}")
        classes = [
            value for name, value in vars(module).items()
            if isinstance(value, type) and not name.startswith("_") and value.__module__ == module.__name__
        ]
        assert len(classes) == 1, info.name
        declared.append(classes[0])
    assert declared  # premise: the package holds declaration modules
    assert len(events._DECLARATIONS) == len(set(events._DECLARATIONS))
    assert set(events._DECLARATIONS) == set(declared)


def test_member_pairs_reads_upper_case_str_attributes_in_definition_order() -> None:
    class _TwoNames:
        """A docstring is not a member."""

        SECOND = "second"
        FIRST = "first"
        _helper = 3

    assert events._member_pairs((_TwoNames,)) == [("SECOND", "second"), ("FIRST", "first")]


@pytest.mark.parametrize(("attribute", "value"), [("lower_case", "x"), ("NOT_A_STR", 1)])
def test_member_pairs_refuses_an_attribute_that_is_not_a_member_declaration(attribute: str, value: object) -> None:
    stray = type("_StrayNames", (), {"GOOD": "good", attribute: value})
    with pytest.raises(TypeError, match=f"AD-1433: _StrayNames.{attribute} is not an event member declaration"):
        events._member_pairs((stray,))


def test_only_probos_events_names_the_declaration_package() -> None:
    assert len(_names_the_registry(ast.parse(_FORMS))) == 6  # premise: the scan sees each form
    files = sorted(SRC.rglob("*.py"))
    assert len(files) > 500  # premise: the scan reads the real tree
    naming = {
        path.relative_to(SRC).as_posix()
        for path in files
        if _names_the_registry(ast.parse(path.read_text(encoding="utf-8")))
    }
    assert naming == {"events.py"}


def test_the_declaration_modules_import_nothing() -> None:
    files = sorted((SRC / REGISTRY).glob("*.py"))
    assert len(files) >= 2  # premise: __init__ and at least one declaration module
    importing = {
        path.name
        for path in files
        if any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))))
    }
    assert importing == set()
