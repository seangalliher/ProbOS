#!/usr/bin/env python
"""Report what changes a table in place, beside what each table is declared to be (AD-1448, #2327).

The principle is that nothing on the ship changes without a trace. A store declaration (AD-1256) says with
``table_records`` whether a table is a ``history``, a ``current-state`` or a ``working-record``. This script compares
that with the SQL of ``src/`` and writes ``docs/development/store-trace-report.md``.

A store without a declaration has the kinds of its tables in ``docs/development/store-baseline.yaml``, in the set words
that ``baseline_record`` of ``check_store_registry.py`` reads (AD-1455). The file is looked for beside ``src``.

**A finding ends every run with 1** (AD-1456), and so does a report that no longer matches the tree with ``--check``,
which is how the gate's preflight runs it. A change of a history, of a table that no code creates or of one whose name
is in a variable is no finding when its store answers for it: in ``declared_changes`` of its declaration, or under
``changes`` in its row of the baseline. An answer that begins with ``Filed in #N: `` names a loss that is on record.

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

#: While True, findings are reported and fail nothing. AD-1456 turned it off, and a test holds it there.
SHADOW = False

HISTORY = "history"
#: The same three as ``probos.storage.declarations.RECORD_KINDS``; a test holds the two equal.
RECORD_KINDS = (HISTORY, "current-state", "working-record")
UNDECLARED = "undeclared"

_DECLARATION_MODULE = "storage_declarations"
_EXECUTE = frozenset({"execute", "executemany", "executescript"})

#: Quoted texts and names, and both sorts of comment.
_TEXT = r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`"
_QUOTED = _TEXT + r"|\[[^\]\n]*\]"
_COMMENT = r"--[^\n]*|/\*.*?(?:\*/|\Z)"
#: A gap is a field of ``.format`` or a form of ``%``. A field ends where the parser of ``str.format`` ends it: in the
#: name, ``[`` takes all up to the next ``]``, a brace too; after ``:`` or ``!`` only braces count, here two deep.
#: ``{{x}}`` is a gap as well: a text can be filled in twice.
_INNER = r"\{[^{}\n]*+\}"
_FIELD_NAME = r"(?:\[[^\]\n]*+\]|[^\[{}:!\n]|" + _INNER + r")*+"
_FIELD_SPEC = r"(?:[^{}\n]|\{(?:[^{}\n]|" + _INNER + r")*+\})*+"
_FIELD = r"\{" + _FIELD_NAME + r"(?:[:!]" + _FIELD_SPEC + r")?\}"
#: The name in ``%(name)s`` takes quoted texts whole, and names in brackets up to the first ``[`` that has no ``]`` on
#: its line. To look again from each later ``[`` of that line finds none and makes a long line slow. Two dashes after
#: ``%`` are no part of the gap, but the comment after a division.
_PERCENT = (
    r"%(?:\((?:" + _QUOTED + r"|[^()\[\n])*+(?:\[(?:" + _TEXT + r"|[^()\n])*+)?\))?"
    r"(?:[#0 +.*\d]|-(?!-))*[A-Za-z]"
)
_HOLE = re.compile(_FIELD + "|" + _PERCENT)
#: Of a gap, a quoted text and a comment, whichever begins first holds the others, so that a comment sign inside a gap
#: opens no comment (AD-1456).
_PARTS = re.compile(_HOLE.pattern + "|" + _QUOTED + "|" + _COMMENT, re.DOTALL)
#: How the answer begins that names a loss on record.
_FILED = re.compile(r"Filed in #\d+: \S")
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
    #: What each store says of changes, as it is written there, and then each answer that fits, by store and change.
    asked: list[tuple[str, Any]] = field(default_factory=list)
    answers: dict[tuple[str, Change], str] = field(default_factory=dict)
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
    names, registry_problems = registry.read_declaration_modules(src_root, index.unread)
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
    for package, name, text in registry.read_sql_files(src_root, found.unread):
        _read_text(found, package, name, text)
    found.changes.sort()
    found.unseen.sort()
    for store, answers in found.asked:
        _take_answers(found, registry, store, answers)
    return found


def _take_records(found: Scan, declaration: dict[str, Any]) -> None:
    """Take the kinds of one declaration, and note each record that does not match the code."""
    store = str(declaration.get("id"))
    companions = declaration.get("companion_schema_modules", ())
    modules = [str(declaration.get("owner_module")), *(companions if isinstance(companions, tuple) else ())]
    found.owners.update(dict.fromkeys(modules, store))
    found.asked.append((store, declaration.get("declared_changes", ())))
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
    found.asked += registry.baseline_changes(document).items()


def _take_answers(found: Scan, registry: ModuleType, store: str, answers: Any) -> None:
    """Take what ``store`` says of changes, and note each answer that fits none (AD-1456).

    An answer is for as many statements as it names, so that one more in the same place has none.
    """
    problems = registry.change_errors(answers)
    found.mismatches += [f"{store}: {problem}" for problem in problems]
    if problems:
        return  # then none of its answers counts
    counted = Counter([*found.changes, *found.unseen])
    for table, verb, place, statements, reason in answers:
        module, _, where = place.partition(":")
        change = Change(table, verb, module, where)
        if counted[change] != statements:
            found.mismatches.append(
                f"{store}: {verb} of {table} in {place} is answered for {statements} and stands there {counted[change]} "
                "times"
            )
        elif not _may_answer(found, store, change):
            found.mismatches.append(f"{store}: {verb} of {table} in {place} needs no answer of this store")
        else:
            found.answers[(store, change)] = reason


def _read_text(found: Scan, module: str, where: str, text: str) -> None:
    """Take each change that ``text`` makes."""
    for statement, words, trigger in _statements(text):
        place = f"trigger {trigger}" if trigger else where or "module level"
        for verb, pattern in _CHANGES:
            match = pattern.match(words)
            if match is not None:
                change = Change(_named(statement, match), verb, module, place)
                (found.unseen if "{}" in change.table else found.changes).append(change)
                break


def _read_module(found: Scan, module: str, tree: ast.Module) -> None:
    for where, text in _texts(tree, ""):
        _read_text(found, module, where, text)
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
    """One space for a comment and ``{}`` for a gap. A quoted text keeps its words, apart from those beside it.

    A gap inside it is marked here, so that none reaches from one quoted text into the next.
    """
    text = part[0]
    if text[0] in "{%":
        return "{}"
    return " " if text.startswith(("--", "/*")) else " " + _HOLE.sub("{}", text) + " "


def _covered(part: re.Match[str]) -> str:
    """What ``_plain`` gives, with an ``x`` for each sign between the quotes."""
    text = _plain(part)
    return text if text in (" ", "{}") else f"{text[:2]}{'x' * (len(text) - 4)}{text[-2:]}"


def _readings(sql: str) -> tuple[str, str]:
    """``sql`` without comments and with ``{}`` for each gap, and the same with the quoted texts covered.

    Both have one length, so a place in one is that place in the other. Words are looked for in the covered one, where
    a quoted text cannot pass for a word of the statement; names are read from the other.
    """
    return _PARTS.sub(_plain, sql), _PARTS.sub(_covered, sql)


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


def _asked_stores(found: Scan, change: Change) -> set[str]:
    """The stores that have the table of ``change`` as a history: each of them has to answer."""
    return {
        found.owners[home]
        for home in _homes(found, change)
        if found.records.get((home, change.table), (UNDECLARED, ""))[0] == HISTORY
    }


def _may_answer(found: Scan, store: str, change: Change) -> bool:
    """A history is its store's to answer for. A table that no code creates, or that is in a variable, is anyone's."""
    return store in _asked_stores(found, change) if _homes(found, change) else True


def _answered(found: Scan, change: Change) -> bool:
    given = {store for store, about in found.answers if about == change}
    asked = _asked_stores(found, change)
    return asked <= given if asked else bool(given)


def unanswered(found: Scan, changes: list[Change]) -> list[Change]:
    """Those of ``changes`` for which a store that has to answer does not."""
    return [change for change in changes if not _answered(found, change)]


def _asking(found: Scan) -> list[Change]:
    """Each change that needs an answer, once for each statement."""
    return [*history_changes(found), *orphan_changes(found), *found.unseen]


def losses(found: Scan) -> int:
    """How many statements have an answer that names a loss on record.

    One is enough, also where another store that has to answer gives a reason for the same statement.
    """
    filed = {change for (_, change), reason in found.answers.items() if _FILED.match(reason)}
    return sum(change in filed for change in _asking(found))


def findings(found: Scan) -> dict[str, int]:
    """How many findings each class has. ``_complaints`` has a line for each place of them, and fails the run."""
    return {
        "tables without a kind": len(bare_tables(found)),
        "changes of a history without an answer": len(unanswered(found, history_changes(found))),
        "changes of a table that no code creates without an answer": len(unanswered(found, orphan_changes(found))),
        "changes whose table is in a variable without an answer": len(unanswered(found, found.unseen)),
        "records that do not match the code": len(found.mismatches),
    }


def _complaints(found: Scan) -> list[str]:
    """What each finding is and what it needs, for the one who reads the failed run."""
    return [
        *(
            f"NO KIND: {module} creates {table}. Say what it is in table_records of its store, or in its row of "
            "store-baseline.yaml"
            for module, table in bare_tables(found)
        ),
        *(
            f"NO ANSWER: {change.verb} of {change.table} in {change.module}:{change.where}, {count} statement(s). Leave "
            "a trace instead, or answer in declared_changes of its store or under changes in its row of "
            "store-baseline.yaml"
            for change, count in sorted(Counter(unanswered(found, _asking(found))).items())
        ),
        *(f"NO MATCH: {line}" for line in found.mismatches),
    ]


# -- The report -------------------------------------------------------------------------------------------------------


def _row(*cells: object) -> str:
    return "| " + " | ".join(str(cell).replace("|", "\\|") for cell in cells) + " |"


def _table(header: tuple[str, ...], rows: list[tuple[object, ...]]) -> list[str]:
    if not rows:
        return ["None.", ""]
    return [_row(*header), "|" + "---|" * len(header), *(_row(*row) for row in rows), ""]


#: The head of each table of changes.
_ANSWERED = ("Table", "Change", "Module", "Where", "Statements", "Answer")


def _counted(found: Scan, changes: list[Change]) -> list[tuple[object, ...]]:
    return [
        (change.table, change.verb, change.module, change.where, count, _answer(found, change))
        for change, count in sorted(Counter(changes).items())
    ]


def _answer(found: Scan, change: Change) -> str:
    given = sorted({reason for (_, about), reason in found.answers.items() if about == change})
    return " ".join(given) if _answered(found, change) else "**none**"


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
        *_table(_ANSWERED, _counted(found, found.unseen)),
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
        "- a statement with one of these placeholders in it, and what follows it in the same string: one with a line "
        "break in it, a field with braces more than two deep after its `:`, `%(name)s` with a parenthesis, or with an "
        "unpaired quote or `[`, in the name, and a field inside quotes that holds the same quote unpaired;",
        "- the first change in the body of a trigger that names a column `begin` without quotes: the body is read from "
        "that name on;",
        "- a parameter written as `$name(text)` whose text holds words of a statement: they are read as such words;",
        "- the kind of a table whose quoted name holds a sign other than a letter, a digit or `_`: the registry reads "
        "such a name up to that sign, so a change of it shows for a table that no code creates;",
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
                ("changes of a history", len(history_changes(found))),
                ("changes of a table that no code creates", len(orphan_changes(found))),
                ("changes whose table is in a variable", len(found.unseen)),
                ("of these, filed as a loss", losses(found)),
                *findings(found).items(),
            ],
        ),
        "## Changes of a history",
        "",
        "Each needs an answer of its store: why it is meant to be there, or `Filed in #N` for a loss that is on record "
        "and not repaired. An answer approves no loss. It stands in `declared_changes` of the store's declaration, or "
        "under `changes` in its row of `store-baseline.yaml`, and is for the number of statements that it names. A "
        "statement with one filed answer counts as filed, also where another store gives a reason for it.",
        "",
        *_table(_ANSWERED, _counted(found, history_changes(found))),
        "## Changes of a table that no code creates",
        "",
        *_table(_ANSWERED, _counted(found, orphan_changes(found))),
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
    parser = argparse.ArgumentParser(description="Report what changes a history, and fail on a change without an answer")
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
    failed = [] if SHADOW else _complaints(found)
    if args.check and (not report.is_file() or report.read_text(encoding="utf-8") != text):
        failed.append(f"STALE: {report} is out of date. Run: python scripts/check_store_traces.py --write")
    for line in failed:
        print(line, file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
