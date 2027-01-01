#!/usr/bin/env python
"""Report what changes a table in place, beside what each table is declared to be (AD-1448, #2327).

The principle is that nothing on the ship changes without a trace. A store declaration (AD-1256) says with
``table_records`` whether a table is a ``history``, a ``current-state`` or a ``working-record``. This script compares
that with the SQL of ``src/`` and writes ``docs/development/store-trace-report.md``.

**It runs in shadow.** A finding changes no exit code while ``SHADOW`` is True. ``--check`` exits 1 for one reason
only: the report no longer matches the tree.

Usage::

    python scripts/check_store_traces.py            # the counts
    python scripts/check_store_traces.py --write    # write the report
    python scripts/check_store_traces.py --check    # exit 1 when the report is out of date (writes nothing)

How a statement is found
------------------------
Each string of the source is read where it is written, passed to ``execute`` or not: as a constant, an f-string, a
``+``, a ``%`` or a ``.format``, with a placeholder in each gap. A constant that stands alone as a statement, as a
docstring does, is not read. A string is split at ``;`` without its ``--`` comments, and a statement counts when the
text begins with its verb. A trigger's body is read as changes that the trigger makes. What this misses is printed in
the report, by ``_unseen_lines``.

The tables and the declarations come from ``check_store_registry.py``, so the two scripts cannot disagree on what a
table is. ``probos`` is not imported, for the reasons that script gives.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import re
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

_ROOT = Path(__file__).absolute().parent.parent
_SRC = _ROOT / "src"
REPORT = _ROOT / "docs" / "development" / "store-trace-report.md"

#: While True, findings are reported and fail nothing. Slice 2 of #2327 sets it to False.
SHADOW = True

HISTORY = "history"
#: The same three as ``probos.storage.declarations.RECORD_KINDS``; a test holds the two equal.
RECORD_KINDS = (HISTORY, "current-state", "working-record")
UNDECLARED = "undeclared"

_DECLARATION_MODULE = "storage_declarations"
_EXECUTE = frozenset({"execute", "executemany", "executescript"})

#: A module without any of these words holds no change and no call that could make one.
_WORDS = re.compile(r"UPDATE|DELETE|REPLACE|DROP|execute", re.IGNORECASE)
_COMMENT = re.compile(r"--[^\n]*")
_HOLE = re.compile(r"\{[A-Za-z0-9_.]*\}")
_LEAD = re.compile(r"^(?:\s|\{\})+")
_TRIGGER = re.compile(
    r"CREATE\s+(?:TEMP\s+|TEMPORARY\s+)?TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>\w+).*?\bBEGIN\b",
    re.IGNORECASE | re.DOTALL,
)
_NAME = r"[\"'`\[]?(?P<table>(?:\{\}|[A-Za-z0-9_])+)"
_CHANGES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("delete", re.compile(r"DELETE\s+FROM\s+" + _NAME, re.IGNORECASE)),
    ("update", re.compile(r"UPDATE\s+(?:OR\s+[A-Za-z]+\s+)?" + _NAME + r"[\"'`\]]?\s+SET\b", re.IGNORECASE)),
    ("replace", re.compile(r"(?:INSERT\s+OR\s+)?REPLACE\s+INTO\s+" + _NAME, re.IGNORECASE)),
    ("upsert", re.compile(r"INSERT\s+INTO\s+" + _NAME + r".*?\bDO\s+UPDATE\b", re.IGNORECASE | re.DOTALL)),
    ("drop", re.compile(r"DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?" + _NAME, re.IGNORECASE)),
)


@dataclass(frozen=True, order=True)
class Change:
    """One statement that changes or removes rows, and where it is written."""

    table: str
    verb: str
    module: str
    where: str


@dataclass
class Scan:
    """What the source holds and what the declarations say."""

    stores: dict[str, tuple[str, ...]]
    owners: dict[str, str] = field(default_factory=dict)
    records: dict[tuple[str, str], tuple[str, str]] = field(default_factory=dict)
    changes: list[Change] = field(default_factory=list)
    unseen: list[Change] = field(default_factory=list)
    handed_over: Counter[str] = field(default_factory=Counter)
    mismatches: list[str] = field(default_factory=list)


# -- Reading ----------------------------------------------------------------------------------------------------------


def _registry_checker() -> ModuleType:
    """``check_store_registry.py`` by its path: the gate runs scripts with ``-P``, so a plain import finds nothing."""
    name = "_store_registry_of_traces"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, _ROOT / "scripts" / "check_store_registry.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module  # before it runs: its dataclasses look their module up here
        spec.loader.exec_module(module)
    return sys.modules[name]


def scan(src_root: Path) -> Scan:
    """Read the declarations and every module under ``src_root``. What the registry check refuses is left to it."""
    registry = _registry_checker()
    index = registry.build_symbol_index(src_root)
    found = Scan(stores=registry.detect_stores(index))
    names, _ = registry.read_declaration_modules(src_root)
    declarations, _ = registry.read_declarations(names, index, src_root)
    for declaration in declarations:
        _take_records(found, declaration)
    for module, source in index.sources.items():
        if module.rsplit(".", 1)[-1] != _DECLARATION_MODULE and _WORDS.search(source):
            _read_module(found, module, ast.parse(source))
    found.changes.sort()
    found.unseen.sort()
    return found


def _take_records(found: Scan, declaration: dict[str, Any]) -> None:
    """Take the kinds of one declaration, and note each record that does not match the code."""
    store = str(declaration.get("id"))
    companions = declaration.get("companion_schema_modules", ())
    modules = [str(declaration.get("owner_module")), *(companions if isinstance(companions, tuple) else ())]
    found.owners.update(dict.fromkeys(modules, store))
    records = declaration.get("table_records", ())
    if not isinstance(records, tuple):
        found.mismatches.append(f"{store}: table_records is not a literal tuple")
        return
    for record in records:
        if (
            not isinstance(record, tuple)
            or len(record) != 3
            or any(not isinstance(text, str) or not text.strip() for text in record)
        ):
            found.mismatches.append(f"{store}: {record!r} is not three texts that are not blank")
            continue
        table, kind, basis = record
        homes = [module for module in modules if table in found.stores.get(module, ())]
        if kind not in RECORD_KINDS:
            found.mismatches.append(f"{store}: {table} has the unknown kind {kind!r}")
        elif not homes:
            found.mismatches.append(f"{store}: no code of this store creates {table}")
        elif (homes[0], table) in found.records:
            found.mismatches.append(f"{store}: {table} is declared twice")
        else:
            found.records.update({(home, table): (kind, basis) for home in homes})


def _read_module(found: Scan, module: str, tree: ast.Module) -> None:
    for where, text in _texts(tree, ""):
        for statement, trigger in _statements(text):
            place = f"trigger {trigger}" if trigger else where or "module level"
            for verb, pattern in _CHANGES:
                match = pattern.match(statement)
                if match is not None:
                    change = Change(match["table"], verb, module, place)
                    (found.unseen if "{}" in change.table else found.changes).append(change)
                    break
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in _EXECUTE:
            if node.args and _render(node.args[0], []) is None:
                found.handed_over[module] += 1


def _texts(node: ast.AST, where: str) -> Iterator[tuple[str, str]]:
    """Each string under ``node`` once, whole, with the class and function that hold it. No lone constant."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant):
            continue
        holes: list[ast.AST] = []
        text = _render(child, holes)
        if text is not None:
            yield where, text
            for hole in holes:
                yield from _texts(hole, where)
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield from _texts(child, f"{where}.{child.name}" if where else child.name)
        else:
            yield from _texts(child, where)


def _render(node: ast.AST, holes: list[ast.AST]) -> str | None:
    """The text of a string expression with ``{}`` for each part that is no text, or None when none of it is text.

    The parts that became ``{}`` are added to ``holes``, so that a string inside one of them is read as well.
    """
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else None
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for piece in node.values:
            text = _render(piece, holes)
            if text is None:
                holes.append(piece)
            parts.append("{}" if text is None else text)
        return "".join(parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        sides = [(side, _render(side, holes)) for side in (node.left, node.right)]
        if all(text is None for _, text in sides):
            return None
        holes.extend(side for side, text in sides if text is None)
        return "".join("{}" if text is None else text for _, text in sides)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        text = _render(node.left, holes)
        if text is None:
            return None
        holes.append(node.right)
        return text.replace("%s", "{}")
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        text = _render(node.func.value, holes)
        if text is not None:
            holes.extend([*node.args, *(keyword.value for keyword in node.keywords)])
        return text
    return None


def _statements(sql: str) -> Iterator[tuple[str, str]]:
    """Each statement of ``sql`` from its first word on, with the name of the trigger whose body holds it, or ''."""
    trigger = ""
    for part in _HOLE.sub("{}", _COMMENT.sub(" ", sql)).split(";"):
        statement = _LEAD.sub("", part)
        opened = _TRIGGER.match(statement)
        if opened is not None:
            trigger = opened["name"]
            statement = _LEAD.sub("", statement[opened.end():])
        elif statement.strip().upper() == "END":
            trigger = ""
        yield statement, trigger


# -- Comparing --------------------------------------------------------------------------------------------------------


def _homes(found: Scan, change: Change) -> list[str]:
    """The modules whose table ``change`` means: its own if that one creates the table, else each that does."""
    homes = [module for module, tables in found.stores.items() if change.table in tables]
    return [change.module] if change.module in homes else homes


def kinds_of(found: Scan, change: Change) -> set[str]:
    """The kinds of the table that ``change`` means; empty when no code creates it."""
    return {found.records.get((home, change.table), (UNDECLARED, ""))[0] for home in _homes(found, change)}


def history_changes(found: Scan) -> list[Change]:
    """Changes of a table declared as a history."""
    return [change for change in found.changes if HISTORY in kinds_of(found, change)]


def orphan_changes(found: Scan) -> list[Change]:
    """Changes of a table that no code creates."""
    return [change for change in found.changes if not kinds_of(found, change)]


def bare_tables(found: Scan) -> list[tuple[str, str]]:
    """``(module, table)`` of each table without a kind."""
    return sorted(
        (module, table)
        for module, tables in found.stores.items()
        for table in tables
        if (module, table) not in found.records
    )


def findings(found: Scan) -> dict[str, int]:
    """How many findings each class has. These are what fails a run once ``SHADOW`` is False."""
    return {
        "tables without a kind": len(bare_tables(found)),
        "changes of a history": len(history_changes(found)),
        "changes of a table that no code creates": len(orphan_changes(found)),
        "records that do not match the code": len(found.mismatches),
    }


# -- The report -------------------------------------------------------------------------------------------------------


def _row(*cells: object) -> str:
    return "| " + " | ".join(str(cell).replace("|", "\\|") for cell in cells) + " |"


def _table(header: tuple[str, ...], rows: list[tuple[object, ...]]) -> list[str]:
    if not rows:
        return ["None.", ""]
    return [_row(*header), "|" + "---|" * len(header), *(_row(*row) for row in rows), ""]


def _counted(changes: list[Change]) -> list[tuple[object, ...]]:
    return [
        (change.table, change.verb, change.module, change.where, count)
        for change, count in sorted(Counter(changes).items())
    ]


def _verbs(found: Scan, module: str, table: str) -> str:
    verbs = Counter(
        change.verb for change in found.changes if change.table == table and module in _homes(found, change)
    )
    return ", ".join(f"{verb} {count}" for verb, count in sorted(verbs.items())) or "none"


def _unseen_lines(found: Scan) -> list[str]:
    """What this scan misses, with the counts it can take."""
    return [
        f"**The table is in a variable: {len(found.unseen)}.** Each of these changes some table, and the scan does not "
        "know which.",
        "",
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(found.unseen)),
        f"**The statement is handed over in a name or by an expression: {found.handed_over.total()} calls of execute, "
        f"executemany or executescript, in {len(found.handed_over)} modules.** Some are no database calls. A statement "
        "that is a string of this source is read where it is written, so it is in the tables above. One that comes "
        "from a file, a database or a person is not.",
        "",
        "**Not counted, and not seen:**",
        "",
        "- a statement whose verb is in a variable, whose words are joined from a list, or that follows WITH;",
        "- an UPDATE whose SET does not follow the table's name at once: after an alias, INDEXED BY, NOT INDEXED, a "
        "database in front, or a quoted name with a space or another sign;",
        "- the table of any other change that names its database in front: the scan takes the database for the table, "
        "so the change shows for a table that no code creates, or for one that has the database's name;",
        "- a statement with a `/* */` comment before or between its first words; the rest of a line after a `--` "
        "inside a quoted text; a DO UPDATE after a `;` inside one;",
        "- a table that is filled in by `%(name)s` or another form than `%s`, or by a `.format` field with a "
        "conversion, a format or an index;",
        "- an INSERT OR IGNORE, OR ABORT, OR FAIL or OR ROLLBACK that ends in DO UPDATE;",
        "- the first change in the body of a trigger whose name is quoted;",
        "- a change put together from parts of words, in a module that holds none of UPDATE, DELETE, REPLACE, DROP and "
        "execute;",
        "- a constant string that stands alone as a statement: nothing receives it, except a docstring through "
        "`__doc__`;",
        "- rows that a foreign key removes;",
        "- a file that is deleted or replaced as a whole, as `probos reset` and a restore do;",
        "- scripts and tools outside `src/`;",
        "- stores that are no SQLite table: JSON and JSONL files, and ChromaDB.",
        "",
        "ALTER TABLE is not looked at. The scan does not know whether a statement is ever run, nor whether a removal "
        "leaves a marker. A sentence in a string that begins with the words of a statement is taken for one.",
        "",
    ]


def render(found: Scan) -> str:
    """The report as ASCII text. No line numbers and no date, so that only a change of its subject changes it."""
    tables = sum(len(names) for names in found.stores.values())
    declared = sorted((table, module, *record) for (module, table), record in found.records.items())
    lines = [
        "# Store trace report",
        "",
        "Generated by `python scripts/check_store_traces.py --write` (AD-1448, #2327). Do not edit it by hand.",
        "",
        "Each table of the ship is to be declared as one of three kinds, with `table_records` in the "
        "`storage_declarations.py` beside its owner: a `history` is appended and not rewritten, a `current-state` is "
        "updated in place, a `working-record` is disposable.",
        "",
        "**This is a shadow report: its findings fail nothing.**" if SHADOW else "**Its findings fail the check.**",
        "",
        "## Counts",
        "",
        *_table(
            ("What", "Count"),
            [
                ("modules that create a table", len(found.stores)),
                ("tables", tables),
                ("tables with a kind", len(declared)),
                *findings(found).items(),
                ("changes whose table is in a variable", len(found.unseen)),
            ],
        ),
        "## Changes of a history",
        "",
        "Each needs an answer: a removal that is meant to be there, or a repair.",
        "",
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(history_changes(found))),
        "## Changes of a table that no code creates",
        "",
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(orphan_changes(found))),
        "## Records that do not match the code",
        "",
        *([f"- {line}" for line in found.mismatches] or ["None."]),
        "",
        "## Tables with a kind",
        "",
        "A basis speaks of SQL statements: `probos reset` can delete the whole file, and a restore can replace it. "
        "\"No history\" means that no table keeps one; an event of the same change may be emitted, or archived "
        "elsewhere.",
        "",
        *_table(
            ("Table", "Kind", "Store", "Changes in code", "Basis"),
            [
                (table, kind, found.owners[module], _verbs(found, module, table), basis)
                for table, module, kind, basis in declared
            ],
        ),
        "## Tables without a kind",
        "",
        *_table(
            ("Table", "Module", "Store", "Changes in code"),
            [
                (table, module, found.owners.get(module, "not declared"), _verbs(found, module, table))
                for module, table in bare_tables(found)
            ],
        ),
        "## What this report cannot see",
        "",
        *_unseen_lines(found),
    ]
    text = "\n".join(lines).rstrip("\n") + "\n"
    return text.encode("ascii", "backslashreplace").decode("ascii")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report what changes a table in place (shadow)")
    parser.add_argument("--write", action="store_true", help="write the report")
    parser.add_argument("--check", action="store_true", help="exit 1 when the report is out of date (writes nothing)")
    parser.add_argument("--src-root", metavar="PATH", default=str(_SRC))
    parser.add_argument("--report", metavar="PATH", default=str(REPORT))
    args = parser.parse_args(argv)

    report = Path(args.report)
    found = scan(Path(args.src_root))
    text = render(found)
    counts = findings(found)
    if args.write:
        report.write_text(text, encoding="ascii", newline="\n")
    print("store traces: " + ", ".join(f"{count} {name}" for name, count in counts.items()))
    if args.check and (not report.is_file() or report.read_text(encoding="utf-8") != text):
        print(f"STALE: {report} is out of date. Run: python scripts/check_store_traces.py --write", file=sys.stderr)
        return 1
    if any(counts.values()) and not SHADOW:
        print("store traces: a finding has no answer; see the report", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
