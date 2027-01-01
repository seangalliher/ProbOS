#!/usr/bin/env python
"""Report what changes a table in place, beside what each table is declared to be (AD-1448, #2327).

The principle is that nothing on the ship changes without a trace. A store declaration (AD-1256) says with
``table_records`` whether a table is a ``history``, a ``current-state`` or a ``working-record``. This script compares
that with the SQL of ``src/`` and writes ``docs/development/store-trace-report.md``.

A store without a declaration has the kinds of its tables in ``docs/development/store-baseline.yaml``, in the set words
that ``baseline_record`` of ``check_store_registry.py`` reads (AD-1455). The file is looked for beside ``src``.

**It runs in shadow.** A finding changes no exit code while ``SHADOW`` is True. ``--check`` exits 1 for one reason
only: the report no longer matches the tree.

Source that the run finds it cannot read ends it with 2, whatever ``SHADOW`` says: no counts are shown, and no report is
written (AD-1452). What it cannot find out is in ``_unseen_lines``.

Usage::

    python scripts/check_store_traces.py            # the counts
    python scripts/check_store_traces.py --write    # write the report
    python scripts/check_store_traces.py --check    # exit 1 when the report is out of date (writes nothing)

How a statement is found
------------------------
Each string of the source is read where it is written, passed to ``execute`` or not: as a constant, an f-string, a
``+``, a ``%`` or a ``.format``, with a placeholder in each gap. A constant that stands alone as a statement, as a
docstring does, is not read. Comments are taken out, and a string is split at each ``;`` that is not inside quotes. A
statement counts when the text begins with its verb, or with ``WITH`` and then its verb. Words inside quotes are no words
of a statement. A trigger's body is read as changes that the trigger makes. What this misses is printed in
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

#: While True, findings are reported and fail nothing. Slice 4 of #2327 sets it to False.
SHADOW = True

HISTORY = "history"
#: The same three as ``probos.storage.declarations.RECORD_KINDS``; a test holds the two equal.
RECORD_KINDS = (HISTORY, "current-state", "working-record")
UNDECLARED = "undeclared"

_DECLARATION_MODULE = "storage_declarations"
_EXECUTE = frozenset({"execute", "executemany", "executescript"})

#: Quoted texts and names, and both sorts of comment. Whichever begins first holds the other, as in SQL.
_QUOTED = r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|\[[^\]\n]*\]"
_COMMENT = r"--[^\n]*|/\*.*?(?:\*/|\Z)"
_PARTS = re.compile(_QUOTED + "|" + _COMMENT, re.DOTALL)
#: A gap: a field of ``.format``, with others inside it or not, or a form of ``%``. Comments are taken out before.
_FIELD = r"\{[^{}\n]*(?:\{[^{}\n]*\}[^{}\n]*)*\}"
_PERCENT = r"%(?:\([^()\n]*\))?[#0 +.*\d-]*[A-Za-z]"
_HOLE = re.compile(_FIELD + "|" + _PERCENT)
#: Where a word of SQL begins and ends. A name can hold ``$``, and that of a parameter follows ``:``, ``@`` or ``$``.
_WORD_STARTS = r"(?<![\w$:@])"
_WORD_ENDS = r"(?![\w$])"
#: A verb, and the space that each pattern of ``_CHANGES`` needs after it.
_VERB = r"(?:DELETE|INSERT|UPDATE|REPLACE\s+INTO)\s"
#: SQLite takes only a SELECT inside a WITH, so the first verb that is a word of its own is the statement's.
_WITH = r"(?:WITH\b.*?" + _WORD_STARTS + r"(?=" + _VERB + r"))?"
#: What stands before the verb of a statement.
_LEAD = re.compile(r"^(?:\s|\{\})*" + _WITH, re.IGNORECASE | re.DOTALL)
#: One name, to its end quote if it has one.
_ONE = r"(?:\"(?:[^\"]|\"\")+\"|'(?:[^']|'')+'|`[^`]+`|\[[^\]]+\]|(?:\{\}|[\w$])++)"
#: The table of a statement. A database in front is not the table.
_NAME = r"(?:" + _ONE + r"\s*\.\s*)?(?P<table>" + _ONE + r")"
_OR = r"(?:OR\s+\w+\s+)?"
_ALIAS = r"(?:\s+AS\s+" + _ONE + r")?"
_INDEX = r"(?:\s+INDEXED\s+BY\s+" + _ONE + r")?(?:\s+NOT\s+INDEXED)?"
_TRIGGER = re.compile(
    r"CREATE\s+(?:TEMP\s+|TEMPORARY\s+)?TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    + _NAME + r".*?" + _WORD_STARTS + r"BEGIN" + _WORD_ENDS,
    re.IGNORECASE | re.DOTALL,
)
_CHANGES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("delete", re.compile(r"DELETE\s+FROM\s+" + _NAME, re.IGNORECASE)),
    ("update", re.compile(r"UPDATE\s+" + _OR + _NAME + _ALIAS + _INDEX + r"\s+SET\b", re.IGNORECASE)),
    ("replace", re.compile(r"(?:INSERT\s+OR\s+)?REPLACE\s+INTO\s+" + _NAME, re.IGNORECASE)),
    (
        "upsert",
        re.compile(
            r"INSERT\s+" + _OR + r"INTO\s+" + _NAME + r".*?\bDO\s+UPDATE" + _WORD_ENDS,
            re.IGNORECASE | re.DOTALL,
        ),
    ),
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
    unread: list[str] = field(default_factory=list)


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
    """Read the declarations and every module under ``src_root``.

    ``unread`` names what could not be read. With an entry there the other counts are of a part of the source only.
    Without one they still are when a part was lost in a way that ``_unseen_lines`` names.
    """
    registry = _registry_checker()
    index = registry.build_symbol_index(src_root)
    found = Scan(stores=registry.detect_stores(index))
    names, registry_problems = registry.read_declaration_modules(src_root)
    declarations, declaration_problems = registry.read_declarations(names, index, src_root)
    if not index.sources:
        found.unread.append(f"no module was read under {src_root}")
    found.unread += [*index.unread, *registry_problems, *declaration_problems]
    for declaration in declarations:
        _take_records(found, declaration)
    _take_baseline(found, registry, src_root)
    for module, source in index.sources.items():
        if module.rsplit(".", 1)[-1] != _DECLARATION_MODULE:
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


def _take_baseline(found: Scan, registry: ModuleType, src_root: Path) -> None:
    """Take the kinds of the stores without a declaration, and note each row that does not match the code (AD-1455)."""
    path = src_root.parent / "docs" / "development" / "store-baseline.yaml"
    try:
        if not path.exists():
            return  # its tables show without a kind, and the registry check refuses the tree
        document, problems = registry.load_baseline(path)
    except (OSError, UnicodeDecodeError) as exc:
        found.unread.append(f"{path.as_posix()} cannot be read: {exc}")
        return
    if document is None:
        found.unread += problems
        return
    declared = set(found.owners)
    for (module, table), text in registry.baseline_kinds(document).items():
        record = registry.baseline_record(text)
        if record is None:
            found.mismatches.append(f"baseline of {module}: {table} has the unknown kind {text!r}")
        elif module in declared or table not in found.stores.get(module, ()):
            found.mismatches.append(f"baseline of {module}: {table} is in a declared module, or no code there creates it")
        else:
            found.owners[module] = module
            found.records[(module, table)] = record


def _read_module(found: Scan, module: str, tree: ast.Module) -> None:
    for where, text in _texts(tree, ""):
        for statement, words, trigger in _statements(text):
            place = f"trigger {trigger}" if trigger else where or "module level"
            for verb, pattern in _CHANGES:
                match = pattern.match(words)
                if match is not None:
                    change = Change(_named(statement, match), verb, module, place)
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
        return text
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        text = _render(node.func.value, holes)
        if text is not None:
            holes.extend([*node.args, *(keyword.value for keyword in node.keywords)])
        return text
    return None


def _plain(part: re.Match[str]) -> str:
    """One space for a comment. A quoted text stays as it is, apart from the words beside it."""
    text = part[0]
    return " " if text.startswith(("--", "/*")) else f" {text} "


def _covered(part: re.Match[str]) -> str:
    """What ``_plain`` gives, with an ``x`` for each sign between the quotes."""
    text = _plain(part)
    return text if text == " " else f"{text[:2]}{'x' * (len(text) - 4)}{text[-2:]}"


def _readings(sql: str) -> tuple[str, str]:
    """``sql`` without comments and with ``{}`` for each gap, and the same with the quoted texts covered.

    Both have one length, so a place in one is that place in the other. Words are looked for in the covered one, where
    a quoted text cannot pass for a word of the statement; names are read from the other.
    """
    text, cover = _PARTS.sub(_plain, sql), _PARTS.sub(_covered, sql)
    for gap in reversed(list(_HOLE.finditer(text))):  # from the end, so that the places before it stay true
        text = text[:gap.start()] + "{}" + text[gap.end():]
        cover = cover[:gap.start()] + "{}" + cover[gap.end():]
    return text, cover


def _named(text: str, found: re.Match[str]) -> str:
    """The name that ``found`` points at in ``text``, without its quotes."""
    name = text[found.start("table"):found.end("table")]
    quoted = name[0] in "\"'`["
    return name[1:-1] if quoted else name


def _statements(sql: str) -> Iterator[tuple[str, str, str]]:
    """Each statement of ``sql`` from its verb on, the same covered, and the trigger whose body holds it, or ''."""
    text, cover = _readings(sql)
    trigger, start = "", 0
    for part in cover.split(";"):
        end = start + len(part)
        words = _LEAD.sub("", part)
        opened = _TRIGGER.match(words)
        if opened is not None:
            trigger = _named(text[end - len(words):end], opened)
            words = _LEAD.sub("", words[opened.end():])
        elif words.strip().upper() == "END":
            trigger = ""
        yield text[end - len(words):end], words, trigger
        start = end + 1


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
        "**Not counted, and not seen, as far as it is known:**",
        "",
        "- a statement whose verb is in a variable, or whose words are joined from a list;",
        "- a statement that is put together by separate assignments, as with `+=`: each string is read on its own, so "
        "a table or a SET that comes with a later one is missed;",
        "- an UPDATE whose SET is in a variable, or follows an alias without AS;",
        "- a statement that is filled in by a field with `--` or `/*` in it, as `%(a--b)s` or `{day:%Y--%m}`: from "
        "there on it is read as a comment, unless the sign stands in square brackets;",
        "- the first change in the body of a trigger that names a column `begin` without quotes: the body is read from "
        "that name on;",
        "- a parameter written as `$name(text)` whose text holds words of a statement: they are read as such words;",
        "- the kind of a table whose quoted name holds a sign other than a letter, a digit or `_`: the registry reads "
        "such a name up to that sign, so a change of it shows for a table that no code creates;",
        "- source that is lost without a refusal: a tracked file that is missing from the disk, and a member of "
        "`DECLARATION_MODULES` or a field of a declaration that is no literal (such a `table_records` shows as a "
        "record that does not match);",
        "- the statements of a `.sql` file: only the tables that it creates are known, and nothing of one that cannot "
        "be read;",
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
        "there for what is the case now (however a statement writes it), a `working-record` is disposable. A store "
        "without a declaration has the kinds of its tables in `store-baseline.yaml`.",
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
        "Some bases are set texts. \"Rows are added\", with what the statements do to them, comes from the statements "
        "alone and does not say what one row is. \"No history is named\" does not say that there is none. \"From\" "
        "names a history of the same module that gets rows about changes of this table; it does not say that each "
        "change has one. A store without a declaration is shown by its module.",
        "",
        "Changes are counted by the words of the statement. A `replace` rewrites a row where a unique key meets the new "
        "one; in a table without such a key, as an FTS5 index can be, it adds one.",
        "",
        "A basis speaks of SQL statements: `probos reset` can delete the whole file, and a restore can replace it. "
        "\"One row for each\" says what a row is, and not that each such thing has one. "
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
    if found.unread:
        for reason in found.unread:
            print(f"UNREAD: {reason}", file=sys.stderr)
        print(
            "store traces: the source was not read whole, so no counts are shown and no report was written",
            file=sys.stderr,
        )
        return 2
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
