"""AD-1452 (#2327): the trace scan reads the forms it missed, and refuses source that it cannot read whole.

The small trees are those of AD-1448's tests, with one planted statement each. Nothing here opens a database.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.test_ad1448_store_trace_report import (
    _BASELINE,
    READ,
    SCHEMA,
    _build,
    _module,
    _real,
    _records,
    _script,
    _traces,
)

_SRC = Path(__file__).absolute().parent.parent / "src"
_NOT_CHANGED = "No SQL statement changes or removes one"
_REFUSED = "triggers refuse it"
_UPSERT = "INTO entries (id, body) VALUES (1, 'x') ON CONFLICT(id) DO UPDATE SET body = 'y'"

#: The tables of a declared store that no statement changes, by store.
_APPENDED = {
    "acm.agent-capital": ("identity_mapping", "lifecycle_transitions"),
    "admission.shadow-decisions": ("schema_version",),
    "cognitive.drill-calendar": ("drill_event", "drill_notice"),
    "cognitive.elastic-teams": (
        "elastic_team_specs", "elastic_worker_slots", "elastic_worker_attempts", "elastic_attempt_outcomes",
    ),
    "cognitive.eviction-audit": ("eviction_audit",),
    "cognitive.procedure-challenges": ("procedure_comparisons", "procedure_challenge_cycles"),
    "cognitive.profile-qualifications": (
        "execution_profiles", "profile_evaluations", "profile_invalidations", "profile_outcomes",
    ),
    "cognitive.qualification": ("drift_check_run", "qualification_session_trace"),
    "cognitive.repair-evidence": ("repair_evidence_first_digests", "repair_evidence_digest_changes"),
    "execution.command-approvals": ("command_approval_uses",),
    "execution.protected-authority": ("execution_manifests", "manifest_sources", "effect_transitions"),
    "identity.key-binding": ("identity_key_events", "identity_signatures", "transfer_marks"),
    "substrate.vessel-clock": ("stasis_interval",),
    "workforce.work-items": (
        "owned_steps_journal", "owned_steps_observations", "owned_steps_retired_children", "agent_work_watchers",
        "agent_work_notices", "completion_value_resolutions", "completion_calibration_outcomes",
        "completion_calibration_spends",
    ),
}


def _execute(sql: str) -> str:
    """One call of ``execute`` as source text."""
    return f"db.execute({sql!r})"


# -- The forms of SQL --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sql", "verb"),
    [
        pytest.param("/* why */ DELETE FROM entries", "delete", id="comment-in-front"),
        pytest.param("DELETE /* why */ FROM entries", "delete", id="comment-between"),
        pytest.param(f"INSERT {_UPSERT.replace('x', '--')}", "upsert", id="dashes-in-quotes"),
        pytest.param(f"INSERT {_UPSERT.replace('x', ';')}", "upsert", id="semicolon-in-quotes"),
        pytest.param(f"INSERT OR IGNORE {_UPSERT}", "upsert", id="or-ignore"),
        pytest.param(f"INSERT OR ABORT {_UPSERT}", "upsert", id="or-abort"),
        pytest.param(f"INSERT OR FAIL {_UPSERT}", "upsert", id="or-fail"),
        pytest.param(f"INSERT OR ROLLBACK {_UPSERT}", "upsert", id="or-rollback"),
        pytest.param("UPDATE entries AS e SET body = 1", "update", id="alias"),
        pytest.param("UPDATE entries INDEXED BY by_body SET body = 1", "update", id="indexed-by"),
        pytest.param("UPDATE entries NOT INDEXED SET body = 1", "update", id="not-indexed"),
        pytest.param("UPDATE main.entries SET body = 1", "update", id="update-database"),
        pytest.param('UPDATE "main"."entries" SET body = 1', "update", id="quoted-names"),
        pytest.param("DELETE FROM main.entries", "delete", id="delete-database"),
        pytest.param("REPLACE INTO main.entries (id) VALUES (1)", "replace", id="replace-database"),
        pytest.param(f"INSERT {_UPSERT.replace('INTO ', 'INTO main.')}", "upsert", id="upsert-database"),
        pytest.param("DROP TABLE main.entries", "drop", id="drop-database"),
        pytest.param(
            "WITH old AS (SELECT 1 AS id) DELETE FROM entries WHERE id IN (SELECT id FROM old)", "delete",
            id="after-with",
        ),
        pytest.param(
            "WITH c AS (SELECT replace(body, 'DELETE FROM notes', '') AS id FROM entries) UPDATE entries SET body = 1",
            "update", id="after-with-and-quotes",
        ),
        pytest.param(
            "WITH c AS (SELECT :update) UPDATE entries SET body = 1", "update", id="after-with-and-parameter",
        ),
        pytest.param(
            "WITH c AS (SELECT @update AS id) UPDATE entries SET body = 1", "update",
            id="after-with-and-named-parameter",
        ),
        pytest.param(
            "WITH c AS (SELECT update$mark FROM entries) UPDATE entries SET body = 1", "update",
            id="after-with-and-dollar",
        ),
    ],
)
def test_each_form_of_a_change_is_read(tmp_path: Path, sql: str, verb: str) -> None:
    """Reported for a history, and read without a report for a current state."""
    traces = _traces()
    change = traces.Change("entries", verb, "probos.logbook", "Logbook.change")
    history = traces.scan(_build(tmp_path / "history", _execute(sql)))
    state = traces.scan(_build(tmp_path / "state", _execute(sql), records=_records("current-state")))
    assert traces.history_changes(history) == [change]
    assert history.unseen == []
    assert state.changes == [change]
    assert not any(traces.findings(state).values())


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("db.execute('DELETE FROM %(name)s' % {'name': table})", id="percent-name"),
        pytest.param("db.execute('DELETE FROM %r' % table)", id="percent-repr"),
        pytest.param("db.execute('DELETE FROM %-8s' % table)", id="percent-width"),
        pytest.param("sql = 'DELETE FROM %s'; db.execute(sql % table)", id="named-percent"),
        pytest.param("db.execute('DELETE FROM {name!s}'.format(name=table))", id="conversion"),
        pytest.param("db.execute('DELETE FROM {name:>8}'.format(name=table))", id="format"),
        pytest.param("db.execute('DELETE FROM {name:{rest}}'.format(name=table, rest=rest))", id="nested-format"),
        pytest.param("db.execute('DELETE FROM {name[0]}'.format(name=[table]))", id="index"),
        pytest.param("db.execute('DELETE FROM {tables[--]}'.format(tables={'--': table}))", id="index-with-dashes"),
        pytest.param("db.execute('DELETE FROM \"{name!s}\"'.format(name=table))", id="quoted-gap"),
    ],
)
def test_each_form_of_a_gap_is_listed_as_unseen(tmp_path: Path, body: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, body))
    assert found.changes == []
    assert found.unseen == [traces.Change("{}", "delete", "probos.logbook", "Logbook.change")]


def test_a_database_in_front_is_not_taken_for_a_table_of_its_name(tmp_path: Path) -> None:
    traces = _traces()
    other = _module(READ, SCHEMA.replace("entries", "main"))
    found = traces.scan(_build(tmp_path, _execute("DELETE FROM main.entries"), more={"other.py": other}))
    assert ("probos.other", "main") in traces.bare_tables(found)  # premise: a table has the database's name
    assert found.changes == [traces.Change("entries", "delete", "probos.logbook", "Logbook.change")]


@pytest.mark.parametrize("name", ["old entries", "old;entries"], ids=["space", "semicolon"])
def test_a_quoted_name_is_read_to_its_end(tmp_path: Path, name: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, _execute(f'UPDATE "{name}" SET body = 1')))
    assert [change.table for change in traces.orphan_changes(found)] == [name]


def test_the_first_change_of_a_trigger_with_a_quoted_name_is_read(tmp_path: Path) -> None:
    traces = _traces()
    schema = f'{SCHEMA}\nCREATE TRIGGER "entries go" AFTER DELETE ON notes\nBEGIN\n    DELETE FROM entries;\nEND;'
    found = traces.scan(_build(tmp_path, schema=schema))
    assert [(change.verb, change.where) for change in traces.history_changes(found)] == [
        ("delete", "trigger entries go"),
    ]


def test_a_begin_inside_quotes_does_not_open_the_body_of_a_trigger(tmp_path: Path) -> None:
    traces = _traces()
    schema = (
        f"{SCHEMA}\nCREATE TRIGGER entries_go AFTER DELETE ON notes\n"
        "WHEN OLD.body = 'BEGIN DELETE FROM other;'\nBEGIN\n    DELETE FROM entries;\nEND;"
    )
    found = traces.scan(_build(tmp_path, schema=schema))
    assert found.changes == [traces.Change("entries", "delete", "probos.logbook", "trigger entries_go")]


def test_a_begin_in_a_longer_name_does_not_open_the_body_of_a_trigger(tmp_path: Path) -> None:
    traces = _traces()
    schema = (
        f"{SCHEMA}\nCREATE TRIGGER entries_go AFTER DELETE ON notes\n"
        "WHEN OLD.begin$at > OLD.soft$begin\nBEGIN\n    DELETE FROM entries;\nEND;"
    )
    found = traces.scan(_build(tmp_path, schema=schema))
    assert found.changes == [traces.Change("entries", "delete", "probos.logbook", "trigger entries_go")]


def test_a_change_put_together_from_parts_of_words_is_read(tmp_path: Path) -> None:
    """In a module that holds none of the words whole, and hands the text to a function of its own."""
    traces = _traces()
    route = "def change(run):\n    run('DEL' + 'ETE FROM entries')\n"
    found = traces.scan(_build(tmp_path, more={"route.py": route}))
    assert traces.history_changes(found) == [traces.Change("entries", "delete", "probos.route", "change")]


@pytest.mark.parametrize(
    "sql",
    [
        pytest.param("INSERT INTO entries (body) VALUES ('x; DELETE FROM entries')", id="after-a-semicolon"),
        pytest.param("INSERT INTO entries (body) VALUES ('x DO UPDATE')", id="do-update"),
        pytest.param("INSERT INTO entries (body) VALUES ('x; DO UPDATE')", id="do-update-after-a-semicolon"),
        pytest.param("WITH c AS (SELECT 'DELETE FROM entries') SELECT * FROM c", id="verb-after-with"),
        pytest.param("WITH c AS (SELECT 1) SELECT soft_delete FROM entries", id="part-of-a-name"),
        pytest.param("WITH c AS (SELECT 1) SELECT soft$delete FROM entries", id="dollar-in-a-name"),
        pytest.param("WITH c AS (SELECT :delete FROM entries) SELECT * FROM c", id="parameter-after-with"),
        pytest.param("INSERT INTO entries (body) SELECT :do update$mark FROM notes", id="do-update-in-a-name"),
    ],
)
def test_a_statement_inside_a_quoted_text_is_no_change(tmp_path: Path, sql: str) -> None:
    """Nor is a verb that is a part of a longer name, or the name of a parameter."""
    found = _traces().scan(_build(tmp_path, _execute(sql)))
    assert found.changes == []
    assert found.unseen == []


# -- Source that cannot be read ----------------------------------------------------------------------------------------


def _refusals(
    src: Path, report: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> list[str]:
    """What each run says. Every mode ends with 2, with the switch on and off, and the report stays as it was."""
    traces = _traces()
    report.write_text("as it was", encoding="utf-8")
    said: list[str] = []
    for shadow in (True, False):
        monkeypatch.setattr(traces, "SHADOW", shadow)
        for mode in (["--write"], ["--check"], []):
            capsys.readouterr()
            assert traces.main([*mode, "--src-root", str(src), "--report", str(report)]) == 2
            said.append(capsys.readouterr().err)
    assert report.read_text(encoding="utf-8") == "as it was"
    return said


@pytest.mark.parametrize(
    ("name", "content", "reason"),
    [
        pytest.param("stray.py", b"def (", "stray.py: ", id="module-that-does-not-parse"),
        pytest.param("stray.py", b"text = '\xff'", "stray.py: ", id="module-that-is-not-utf-8"),
        pytest.param(
            "storage_declarations.py", b"STORE_DECLARATIONS = (", "storage_declarations.py: ",
            id="declaration-that-does-not-parse",
        ),
        pytest.param(
            "storage_declarations.py", b"STORE_DECLARATIONS = make()", "must be a literal tuple",
            id="declaration-that-is-no-literal",
        ),
        pytest.param("storage/registry.py", None, "registry.py does not exist", id="no-registry"),
    ],
)
def test_a_file_that_cannot_be_read_ends_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    name: str, content: bytes | None, reason: str,
) -> None:
    src = _build(tmp_path)
    target = src / "probos" / name
    if content is None:
        target.unlink()
    else:
        target.write_bytes(content)
    said = _refusals(src, tmp_path / "report.md", monkeypatch, capsys)
    assert [text for text in said if reason not in text] == []


@pytest.mark.parametrize("made", [False, True], ids=["no-such-folder", "empty-folder"])
def test_a_source_root_without_a_module_ends_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], made: bool,
) -> None:
    src = tmp_path / "src"
    if made:
        src.mkdir()
    said = _refusals(src, tmp_path / "report.md", monkeypatch, capsys)
    assert [text for text in said if "no module was read under" not in text] == []


def test_the_registry_check_still_passes_over_such_a_file(tmp_path: Path) -> None:
    """It is the ``compile`` step's to report. The registry only remembers it for the scan."""
    registry = _script("check_store_registry")
    baseline = tmp_path / "baseline.yaml"
    baseline.write_text(_BASELINE, encoding="utf-8")
    src = _build(tmp_path, more={"stray.py": "def ("})
    assert registry.main(["--check", "--src-root", str(src), "--baseline", str(baseline)]) == 0
    unread = registry.build_symbol_index(src).unread
    assert len(unread) == 1
    assert "stray.py: " in unread[0]


# -- The committed tree ------------------------------------------------------------------------------------------------


def test_the_committed_tree_is_read_whole() -> None:
    """As far as the scan can tell. It reads no statement of a ``.sql`` file, so there is to be none."""
    assert _real().unread == []
    assert list(_SRC.rglob("*.sql")) == []


def test_the_tables_that_no_statement_changes_are_histories() -> None:
    found = _real()
    declared = {table: (found.owners[module], kind) for (module, table), (kind, _) in found.records.items()}
    expected = {table: (store, "history") for store, tables in _APPENDED.items() for table in tables}
    assert len(expected) == 36
    assert {table: declared.get(table) for table in expected} == expected
    assert found.mismatches == []


def test_a_history_says_whether_a_statement_changes_it() -> None:
    """For each history of the tree, in both directions, so that a new change of one fails on the day it is written."""
    traces = _traces()
    found = _real()
    changed = {(home, change.table) for change in found.changes for home in traces._homes(found, change)}
    wrong = [
        where for where, (kind, basis) in found.records.items()
        if kind == "history" and (_NOT_CHANGED in basis) == (where in changed)
    ]
    assert wrong == [], f"a basis says {_NOT_CHANGED!r} exactly when no statement of src/ does: {wrong}"


def test_the_tables_whose_triggers_refuse_a_change_say_so() -> None:
    refusal = re.compile(r"BEFORE\s+DELETE\s+ON\s+(\w+)\s+BEGIN\s+SELECT\s+RAISE\(ABORT")
    guarded = {table for path in _SRC.rglob("*.py") for table in refusal.findall(path.read_text(encoding="utf-8"))}
    said = {table for (_, table), (_, basis) in _real().records.items() if _REFUSED in basis}
    assert guarded  # premise
    assert said == guarded
