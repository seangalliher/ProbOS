"""AD-1448 (#2327): each table says whether it is a history, and a shadow scan reports what changes one.

The scan is asked about small trees that hold one planted statement each, and about the committed tree. Nothing here
opens a database.
"""

from __future__ import annotations

import functools
import importlib.util
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from probos.storage import declarations as model

_ROOT = Path(__file__).absolute().parent.parent
_SRC = _ROOT / "src"

SCHEMA = "CREATE TABLE IF NOT EXISTS entries (id INTEGER PRIMARY KEY, body TEXT);"
DELETE = "db.execute('DELETE FROM entries')"
READ = "db.execute('SELECT body FROM entries')"

_DECLARATION = """\
STORE_DECLARATIONS = (
    StoreDeclaration(
        id="layer.logbook",
        title="Logbook",
        owner_module="probos.logbook",
        owner_symbol="Logbook",
        canonical_path="logbook.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="unowned",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        table_records={records},
    ),
)
"""

_BASELINE = """\
schema_version: 1
baseline_id: test
tracking_issue: 1302
review:
  owner: AD-1448
  rationale: a small tree
  review_by: when it is empty
undeclared_stores: []
"""


@functools.lru_cache(maxsize=None)
def _script(name: str) -> types.ModuleType:
    """A script by its path: ``scripts/`` is no package, and its dataclasses look their module up by name."""
    spec = importlib.util.spec_from_file_location(f"ad1448_{name}", _ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _traces() -> types.ModuleType:
    return _script("check_store_traces")


@functools.lru_cache(maxsize=None)
def _real() -> Any:
    """The committed tree, read once for all tests of this file."""
    return _traces().scan(_SRC)


def _records(kind: str = "history") -> str:
    return repr((("entries", kind, "one row for each entry"),))


def _module(body: str, schema: str = SCHEMA) -> str:
    return (
        f'_SCHEMA = """\n{schema}\n"""\n\n\n'
        "class Logbook:\n"
        "    def change(self, db, table, rest):\n"
        f"        {body}\n"
    )


def _build(
    root: Path, body: str = READ, *, records: str | None = None, schema: str = SCHEMA, more: dict[str, str] | None = None,
) -> Path:
    """A small ``src``: one declared store, ``probos.logbook``, with ``body`` as its one method."""
    package = root / "src" / "probos"
    (package / "storage").mkdir(parents=True)
    sources = {
        "__init__.py": "",
        "storage/__init__.py": "",
        "storage/declarations.py": (_SRC / "probos" / "storage" / "declarations.py").read_text(encoding="utf-8"),
        "storage/registry.py": 'DECLARATION_MODULES = ("probos.storage_declarations",)\n',
        "storage_declarations.py": _DECLARATION.format(records=_records() if records is None else records),
        "logbook.py": _module(body, schema),
        **(more or {}),
    }
    for name, source in sources.items():
        (package / name).write_text(source, encoding="utf-8")
    return root / "src"


def _declaration(**more: Any) -> model.StoreDeclaration:
    return model.StoreDeclaration(
        id="layer.logbook",
        title="Logbook",
        owner_module="probos.logbook",
        owner_symbol="Logbook",
        canonical_path="logbook.db",
        criticality=model.StoreCriticality.OPTIONAL,
        lifecycle_owner=model.UNOWNED_LIFECYCLE,
        retention=model.StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        **more,
    )


# -- The declaration ---------------------------------------------------------------------------------------------------


def test_a_declaration_carries_its_table_records() -> None:
    declared = _declaration(table_records=(("entries", "history", "why"), ("totals", "current-state", "No history.")))
    assert model.declaration_errors(declared) == ()
    assert declared.to_dict()["table_records"] == [
        ["entries", "history", "why"], ["totals", "current-state", "No history."],
    ]
    assert "table_records" not in _declaration().to_dict()


@pytest.mark.parametrize(
    "records",
    [
        pytest.param("entries", id="not-a-tuple"),
        pytest.param((("entries", "history"),), id="two-fields"),
        pytest.param(((" ", "history", "why"),), id="blank-table"),
        pytest.param((("entries", "history", ""),), id="blank-basis"),
        pytest.param((("entries", "for-ever", "why"),), id="unknown-kind"),
        pytest.param((("entries", "history", "why"), ("entries", "current-state", "why")), id="twice"),
    ],
)
def test_the_model_refuses_a_bad_record(records: Any) -> None:
    problems = model.declaration_errors(_declaration(table_records=records))
    assert len(problems) == 1
    assert "table" in problems[0]


# -- What the scan reads -----------------------------------------------------------------------------------------------


def test_the_scan_reads_the_kind_of_a_table(tmp_path: Path) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path))
    assert found.records == {("probos.logbook", "entries"): ("history", "one row for each entry")}
    assert found.mismatches == []
    assert set(traces.RECORD_KINDS) == model.RECORD_KINDS


@pytest.mark.parametrize(
    "records",
    [
        pytest.param("'entries'", id="not-a-tuple"),
        pytest.param("(('entries', 'history'),)", id="two-fields"),
        pytest.param("(('entries', 'history', ' '),)", id="blank-basis"),
        pytest.param("(('entries', 'for-ever', 'why'),)", id="unknown-kind"),
        pytest.param("(('pages', 'history', 'why'),)", id="no-such-table"),
        pytest.param("(('entries', 'history', 'why'), ('entries', 'working-record', 'why'))", id="twice"),
    ],
)
def test_the_scan_reports_a_bad_record(tmp_path: Path, records: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, records=records))
    assert len(found.mismatches) == 1
    assert traces.findings(found)["records that do not match the code"] == 1
    assert found.mismatches[0] in traces.render(found)


def test_a_table_without_a_kind_is_reported(tmp_path: Path) -> None:
    """In a store that is declared without kinds, and in a module that no declaration names."""
    traces = _traces()
    stray = _module(DELETE.replace("entries", "strays"), SCHEMA.replace("entries", "strays"))
    found = traces.scan(_build(tmp_path, records="()", more={"stray.py": stray}))
    assert traces.bare_tables(found) == [("probos.logbook", "entries"), ("probos.stray", "strays")]
    text = traces.render(found)
    assert "| entries | probos.logbook | layer.logbook | none |" in text
    assert "| strays | probos.stray | not declared | delete 1 |" in text


@pytest.mark.parametrize(
    ("body", "verb"),
    [
        pytest.param("db.execute('UPDATE entries SET body = ? WHERE id = ?', (1, 2))", "update", id="update"),
        pytest.param(DELETE, "delete", id="delete"),
        pytest.param("db.execute('INSERT OR REPLACE INTO entries (id) VALUES (1)')", "replace", id="replace"),
        pytest.param(
            "db.execute('INSERT INTO entries (id) VALUES (1) ON CONFLICT(id) DO UPDATE SET body = 1')", "upsert",
            id="upsert",
        ),
        pytest.param("db.execute('DROP TABLE IF EXISTS entries')", "drop", id="drop"),
        pytest.param("db.execute(f'UPDATE entries SET {rest} WHERE id = 1')", "update", id="f-string"),
        pytest.param("db.execute('DELETE FROM entries WHERE ' + rest)", "delete", id="joined"),
        pytest.param("sql = 'delete from entries'; db.execute(sql)", "delete", id="named-lower-case"),
    ],
)
def test_a_change_of_a_history_is_reported(tmp_path: Path, body: str, verb: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, body))
    assert traces.history_changes(found) == [traces.Change("entries", verb, "probos.logbook", "Logbook.change")]
    assert f"| entries | {verb} | probos.logbook | Logbook.change | 1 |" in traces.render(found)


@pytest.mark.parametrize("kind", ["current-state", "working-record"])
@pytest.mark.parametrize("body", [DELETE, "db.execute('UPDATE entries SET body = 1')"], ids=["delete", "update"])
def test_the_same_change_of_another_kind_is_not_reported(tmp_path: Path, body: str, kind: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, body, records=_records(kind)))
    assert len(found.changes) == 1  # premise: the statement was read
    assert not any(traces.findings(found).values())


def test_reads_comments_and_prose_are_no_changes(tmp_path: Path) -> None:
    body = (
        "'''DELETE FROM entries'''\n"
        "        db.execute('SELECT body FROM entries')\n"
        "        db.execute('INSERT INTO entries (id) VALUES (1)')\n"
        "        return 'an UPDATE entries SET is not made here'"
    )
    found = _traces().scan(_build(tmp_path, body, schema="-- kept; DELETE FROM entries; is not used\n" + SCHEMA))
    assert found.changes == []
    assert found.unseen == []


def test_a_trigger_is_read_as_the_changes_it_makes(tmp_path: Path) -> None:
    traces = _traces()
    schema = (
        f"{SCHEMA}\n"
        "CREATE TRIGGER IF NOT EXISTS entries_go AFTER DELETE ON notes\n"
        "WHEN OLD.id > 0\n"
        "BEGIN\n"
        "    UPDATE entries SET body = '';\n"
        "    DELETE FROM entries WHERE id = OLD.id;\n"
        "END;\n"
        "DROP TABLE entries;"
    )
    found = traces.scan(_build(tmp_path, schema=schema))
    assert [(change.verb, change.where) for change in traces.history_changes(found)] == [
        ("delete", "trigger entries_go"), ("drop", "module level"), ("update", "trigger entries_go"),
    ]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("db.execute(f'DELETE FROM {table} WHERE id = 1')", id="f-string"),
        pytest.param("db.execute('DELETE FROM ' + table)", id="joined"),
        pytest.param("db.execute('DELETE FROM %s' % table)", id="percent"),
        pytest.param("db.execute('DELETE FROM {name}'.format(name=table))", id="format"),
    ],
)
def test_a_table_in_a_variable_is_listed_as_unseen(tmp_path: Path, body: str) -> None:
    """Listed, and not passed over as if the store were clean."""
    traces = _traces()
    found = traces.scan(_build(tmp_path, body))
    assert found.changes == []
    assert found.unseen == [traces.Change("{}", "delete", "probos.logbook", "Logbook.change")]
    unseen = traces.render(found).partition("## What this report cannot see")[2]
    assert "The table is in a variable: 1." in unseen
    assert "| {} | delete | probos.logbook | Logbook.change | 1 |" in unseen


def test_a_table_name_of_two_stores_is_read_in_its_own_module(tmp_path: Path) -> None:
    """A module that creates the table means its own; one that creates none may mean the history."""
    traces = _traces()
    found = traces.scan(
        _build(tmp_path, more={"other.py": _module(DELETE), "route.py": _module(DELETE, schema="SELECT 1;")})
    )
    assert len(found.changes) == 2  # premise
    assert [change.module for change in traces.history_changes(found)] == ["probos.route"]


def test_a_change_of_a_table_that_no_code_creates_is_reported(tmp_path: Path) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, "db.execute('DROP TABLE entries_old')"))
    assert [change.table for change in traces.orphan_changes(found)] == ["entries_old"]
    assert traces.history_changes(found) == []


# -- The run -----------------------------------------------------------------------------------------------------------


def test_findings_do_not_fail_the_run_until_the_switch_is_turned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    traces = _traces()
    trees = [_build(tmp_path / "found", DELETE), _build(tmp_path / "none")]

    def run() -> list[int]:
        return [
            traces.main(["--write", "--src-root", str(src), "--report", str(src.parent / "report.md")]) for src in trees
        ]

    monkeypatch.setattr(traces, "SHADOW", True)  # AD-1456: it is off in the committed script
    assert run() == [0, 0]
    assert "| changes of a history | 1 |" in (tmp_path / "found" / "report.md").read_text(encoding="utf-8")
    monkeypatch.setattr(traces, "SHADOW", False)
    assert run() == [1, 0]


def test_a_stale_report_fails_only_when_asked(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    traces = _traces()
    report = tmp_path / "report.md"
    where = ["--src-root", str(_build(tmp_path)), "--report", str(report)]
    assert traces.main(["--check", *where]) == 1  # none yet
    assert not report.exists()
    assert traces.main(["--write", *where]) == 0
    assert traces.main(["--check", *where]) == 0
    report.write_text(report.read_text(encoding="utf-8") + "more\n", encoding="utf-8")
    capsys.readouterr()
    assert traces.main(where) == 0
    assert traces.main(["--check", *where]) == 1
    assert "check_store_traces.py --write" in capsys.readouterr().err


def test_the_report_is_stable_and_ascii(tmp_path: Path) -> None:
    traces = _traces()
    report = tmp_path / "report.md"
    records = "(('entries', 'history', 'caf\u00e9 | bar'),)"
    args = ["--write", "--src-root", str(_build(tmp_path, records=records)), "--report", str(report)]
    written = []
    for _ in range(2):
        assert traces.main(args) == 0
        written.append(report.read_bytes())
    assert written[0] == written[1]
    assert written[0].isascii()
    assert b"\r" not in written[0]
    assert rb"caf\xe9 \| bar" in written[0]


def test_the_registry_check_passes_a_tree_with_findings(tmp_path: Path) -> None:
    """The step of the gate reads the same declarations. Kinds and changes alter nothing there."""
    baseline = tmp_path / "baseline.yaml"
    baseline.write_text(_BASELINE, encoding="utf-8")
    src = _build(tmp_path, DELETE)
    assert _script("check_store_registry").main(["--check", "--src-root", str(src), "--baseline", str(baseline)]) == 0


# -- The committed tree ------------------------------------------------------------------------------------------------


def test_the_committed_report_is_current() -> None:
    traces = _traces()
    assert traces.REPORT == _ROOT / "docs" / "development" / "store-trace-report.md"
    assert traces.REPORT.read_text(encoding="utf-8") == traces.render(_real()), (
        "docs/development/store-trace-report.md is out of date: a table, a declaration or a statement changed. "
        "Run: python scripts/check_store_traces.py --write"
    )


def test_the_epics_tables_are_declared() -> None:
    """Events, threads, posts, memberships and the journal, each with the other tables of its store."""
    history, current, working = "history", "current-state", "working-record"
    found = _real()
    assert found.mismatches == []
    kinds = {table: kind for (_, table), (kind, _) in found.records.items()}
    expected = {
        "events": history,
        "events_truncation_anchor": current,
        "channels": current,
        "threads": current,
        "posts": current,
        "endorsements": current,
        "memberships": current,
        "credibility": current,
        "prune_state": current,
        "post_earlier_bodies": history,
        "mod_actions": history,
        "journal": history,
        "chain_traces": history,
        "causal_templates": history,
        "optimization_proposals": current,
        "optimization_decisions": history,
        "cycle_causes": history,
        "cycle_posts": history,
        "crew_attention_shadow": working,
        "ward_room_reads": history,
    }
    assert {table: kinds.get(table) for table in expected} == expected


def test_the_committed_tree_shows_its_known_cases() -> None:
    """Removals that are known to be there are found, and none for two tables whose basis says that there is none."""
    traces = _traces()
    found = _real()
    changed = {(change.table, change.verb, change.where) for change in traces.history_changes(found)}
    assert changed >= {
        ("events", "delete", "EventLog._delete_head"),
        ("events", "delete", "EventLog.wipe"),
        ("journal", "delete", "CognitiveJournal.wipe"),
        ("post_earlier_bodies", "delete", "trigger posts_delete_takes_earlier_bodies"),
        ("post_earlier_bodies", "delete", "trigger mod_actions_erase_takes_the_text"),
    }
    assert {"mod_actions", "optimization_decisions"} & {change.table for change in found.changes} == set()


def test_every_table_of_the_registry_is_in_the_report() -> None:
    text = _traces().render(_real())
    registry = _script("check_store_registry")
    stores = registry.detect_stores(registry.build_symbol_index(_SRC))
    tables = {table for names in stores.values() for table in names}
    assert len(tables) > 100  # premise
    assert [table for table in sorted(tables) if f"\n| {table} | " not in text] == []


def test_no_table_named_and_is_listed_for_workforce() -> None:
    """The registry's reader took a comment in the schema of ``work_items`` for a table. Only that row is refused."""
    assert "and" not in _real().stores.get("probos.workforce", ()), (
        "a SQL comment of probos.workforce says CREATE TABLE and then the word `and`: reword the comment"
    )
