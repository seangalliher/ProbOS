"""AD-1456 (#2327): a change of a history needs an answer, and one without fails the build.

The small trees are those of AD-1448's tests. Nothing here turns the switch, and nothing opens a database.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from probos.storage import declarations as model
from tests.test_ad1448_store_trace_report import (
    _BASELINE,
    DELETE,
    READ,
    SCHEMA,
    _build,
    _declaration,
    _module,
    _real,
    _records,
    _script,
    _traces,
)

_ROOT = Path(__file__).absolute().parent.parent
_PLACE = "probos.logbook:Logbook.change"
_REASON = "Rows past their age go."
_ANSWER = ("entries", "delete", _PLACE, 1, _REASON)
_STRAYS = SCHEMA.replace("entries", "strays")
_STRAY_CHANGE = {
    "table": "strays", "verb": "delete", "place": "probos.stray:Logbook.change", "statements": 1, "reason": _REASON,
}


def _answers(changes: Any, kind: str = "history") -> str:
    """The records of the small store with ``changes`` as its answers, as the text of its declaration."""
    return f"{_records(kind)},\n        declared_changes={changes!r}"


def _run(src: Path, *mode: str) -> int:
    return _traces().main([*mode, "--src-root", str(src), "--report", str(src.parent / "report.md")])


def _registry(src: Path, mode: str = "--check") -> int:
    script = _script("check_store_registry")
    return script.main([mode, "--src-root", str(src), "--baseline", str(_baseline_path(src))])


def _baseline_path(src: Path) -> Path:
    return src.parent / "docs" / "development" / "store-baseline.yaml"


def _write_baseline(src: Path, *rows: dict[str, Any]) -> None:
    path = _baseline_path(src)
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {**yaml.safe_load(_BASELINE), "undeclared_stores": list(rows)}
    path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")


# -- What fails the build ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "plan", "said"),
    [
        pytest.param(DELETE, {}, "NO ANSWER: delete of entries in probos.logbook:Logbook.change", id="delete"),
        pytest.param(
            "db.execute('UPDATE entries SET body = 1')", {},
            "NO ANSWER: update of entries in probos.logbook:Logbook.change", id="update",
        ),
        pytest.param(
            READ, {"more": {"stray.py": _module(READ, _STRAYS)}}, "NO KIND: probos.stray creates strays", id="new-table",
        ),
        pytest.param("db.execute('DELETE FROM ' + table)", {}, "NO ANSWER: delete of {} in", id="table-in-a-variable"),
        pytest.param("db.execute('DROP TABLE entries_old')", {}, "NO ANSWER: drop of entries_old in", id="no-such-table"),
        pytest.param(
            READ, {"records": "(('entries', 'history', 'why'), ('pages', 'history', 'why'))"},
            "NO MATCH: layer.logbook: no code of this store creates pages", id="record-that-does-not-match",
        ),
    ],
)
def test_an_unanswered_finding_fails_the_build(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], body: str, plan: dict[str, Any], said: str,
) -> None:
    """With the switch as it is committed, in each mode."""
    src = _build(tmp_path, body, **plan)
    for mode in (["--write"], ["--check"], []):
        capsys.readouterr()
        assert _run(src, *mode) == 1
        assert said in capsys.readouterr().err


def test_a_tree_without_findings_passes(tmp_path: Path) -> None:
    src = _build(tmp_path)
    assert [_run(src, "--write"), _run(src, "--check"), _run(src)] == [0, 0, 0]


# -- What an answer does -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "table", "verb"),
    [
        pytest.param(DELETE, "entries", "delete", id="history"),
        pytest.param("db.execute('DROP TABLE entries_old')", "entries_old", "drop", id="no-such-table"),
        pytest.param("db.execute('DELETE FROM ' + table)", "{}", "delete", id="table-in-a-variable"),
    ],
)
def test_an_answer_lets_a_change_stand(tmp_path: Path, body: str, table: str, verb: str) -> None:
    src = _build(tmp_path, body, records=_answers(((table, verb, _PLACE, 1, _REASON),)))
    assert _run(src, "--write") == 0
    row = f"\n| {table} | {verb} | probos.logbook | Logbook.change | 1 | {_REASON} |\n"
    assert row in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_a_filed_loss_is_counted_as_one(tmp_path: Path) -> None:
    """It passes, and the report does not count it as a change with a reason."""
    counts = []
    for name, reason in (("reason", _REASON), ("filed", "Filed in #2333: no marker stays.")):
        src = _build(tmp_path / name, DELETE, records=_answers(((*_ANSWER[:4], reason),)))
        assert _run(src, "--write") == 0
        report = (tmp_path / name / "report.md").read_text(encoding="utf-8")
        counts.append(re.findall(r"\| of these, filed as a loss \| (\d+) \|", report))
    assert counts == [["0"], ["1"]]


def test_a_change_with_answers_of_both_sorts_counts_as_filed(tmp_path: Path) -> None:
    """Two stores have to answer for one statement: one gives a reason, and the other names a loss."""
    place = "probos.route:Logbook.change"
    src = _build(
        tmp_path, records=_answers((("entries", "delete", place, 1, _REASON),)),
        more={"stray.py": _module(READ), "route.py": _module(DELETE, schema="SELECT 1;")},
    )
    filed = {**_STRAY_CHANGE, "table": "entries", "place": place, "reason": "Filed in #2333: no marker stays."}
    _write_baseline(src, {"module": "probos.stray", "tables": {"entries": "history"}, "changes": [filed]})
    assert _run(src, "--write") == 0
    assert "\n| of these, filed as a loss | 1 |\n" in (tmp_path / "report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("body", "answer", "kind"),
    [
        pytest.param(DELETE, ("entries", "delete", _PLACE, 2, _REASON), "history", id="too-many"),
        pytest.param(f"{DELETE}; {DELETE}", _ANSWER, "history", id="one-more"),
        pytest.param(DELETE, ("entries", "delete", "probos.logbook:Logbook.wipe", 1, _REASON), "history", id="place"),
        pytest.param(DELETE, ("entries", "update", _PLACE, 1, _REASON), "history", id="verb"),
        pytest.param(DELETE, ("pages", "delete", _PLACE, 1, _REASON), "history", id="table"),
        pytest.param(DELETE, _ANSWER, "current-state", id="needs-none"),
    ],
)
def test_an_answer_that_fits_no_change_fails_too(tmp_path: Path, body: str, answer: Any, kind: str) -> None:
    src = _build(tmp_path, body, records=_answers((answer,), kind))
    assert _run(src) == 1
    found = _traces().scan(src)
    assert len(found.mismatches) == 1
    assert found.answers == {}


def test_each_store_that_a_change_may_mean_has_to_answer(tmp_path: Path) -> None:
    """A module that creates no table deletes from one that two stores have as a history."""
    place = "probos.route:Logbook.change"
    src = _build(
        tmp_path, records=_answers((("entries", "delete", place, 1, _REASON),)),
        more={"stray.py": _module(READ), "route.py": _module(DELETE, schema="SELECT 1;")},
    )
    row = {"module": "probos.stray", "tables": {"entries": "history"}}
    _write_baseline(src, row)
    assert _run(src) == 1
    _write_baseline(src, {**row, "changes": [{**_STRAY_CHANGE, "table": "entries", "place": place}]})
    assert _run(src) == 0


def test_a_row_of_the_baseline_answers_for_its_store(tmp_path: Path) -> None:
    """And ``--update-baseline`` keeps the answer."""
    src = _build(tmp_path, more={"stray.py": _module(DELETE.replace("entries", "strays"), _STRAYS)})
    row = {
        "module": "probos.stray", "tables": {"strays": "history with removals"}, "changes": [_STRAY_CHANGE],
    }
    _write_baseline(src, row)
    assert _run(src) == 0
    assert _registry(src) == 0
    assert _registry(src, "--update-baseline") == 0
    assert yaml.safe_load(_baseline_path(src).read_text(encoding="utf-8"))["undeclared_stores"] == [row]


# -- The form of a record and of an answer -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param("entries", id="not-a-tuple"),
        pytest.param((_ANSWER[:4],), id="four-fields"),
        pytest.param(((*_ANSWER[:4], " "),), id="blank-reason"),
        pytest.param((("entries", "erase", _PLACE, 1, _REASON),), id="unknown-verb"),
        pytest.param((("entries", "delete", "Logbook.change", 1, _REASON),), id="no-module"),
        pytest.param((("entries", "delete", _PLACE, 0, _REASON),), id="zero"),
        pytest.param((("entries", "delete", _PLACE, True, _REASON),), id="no-number"),
        pytest.param((_ANSWER, _ANSWER), id="twice"),
    ],
)
def test_each_reader_refuses_a_malformed_answer(tmp_path: Path, changes: Any) -> None:
    """The model, the registry step and the scan."""
    assert len(model.declaration_errors(_declaration(declared_changes=changes))) == 1
    assert len(_script("check_store_registry").change_errors(changes)) == 1
    src = _build(tmp_path, DELETE, records=_answers(changes))
    _write_baseline(src)
    assert _registry(src) == 1
    assert _run(src) == 1


@pytest.mark.parametrize("fault", ["no-reason", "unknown-verb"])
def test_a_malformed_answer_in_the_baseline_fails_the_registry_step(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], fault: str,
) -> None:
    change = dict(_STRAY_CHANGE)
    if fault == "no-reason":
        del change["reason"]
    else:
        change["verb"] = "erase"
    src = _build(tmp_path, more={"stray.py": _module(DELETE.replace("entries", "strays"), _STRAYS)})
    _write_baseline(
        src, {"module": "probos.stray", "tables": {"strays": "history with removals"}, "changes": [change]},
    )
    assert _registry(src) == 1
    assert "[baseline-schema] store-baseline.yaml[probos.stray]: " in capsys.readouterr().err


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        pytest.param(None, 1, id="null"),
        pytest.param(False, 1, id="false"),
        pytest.param(0, 1, id="zero"),
        pytest.param({}, 1, id="mapping"),
        pytest.param("", 1, id="text"),
        pytest.param([], 0, id="empty-list"),
    ],
)
def test_what_a_row_has_under_changes_is_a_list(tmp_path: Path, changes: Any, code: int) -> None:
    """No statement of this tree needs an answer, so that no other finding stands in for this one."""
    src = _build(tmp_path, more={"stray.py": _module(READ, _STRAYS)})
    row = {"module": "probos.stray", "tables": {"strays": "history"}, "changes": changes}
    _write_baseline(src, row)
    assert _run(src) == code
    assert _registry(src) == code
    assert _registry(src, "--update-baseline") == 0  # which hides nothing: what stood there stands there still
    assert yaml.safe_load(_baseline_path(src).read_text(encoding="utf-8"))["undeclared_stores"] == [row]


@pytest.mark.parametrize(
    "records",
    [
        pytest.param("entries", id="not-a-tuple"),
        pytest.param((("entries", "history"),), id="two-fields"),
        pytest.param((("entries", "for-ever", "why"),), id="unknown-kind"),
        pytest.param((("entries", "history", "why"), ("entries", "current-state", "why")), id="twice"),
    ],
)
def test_the_registry_step_refuses_a_malformed_record(tmp_path: Path, records: Any) -> None:
    """The rules of the model (AD-1448), which the registry's script did not have."""
    assert len(_script("check_store_registry").record_errors(records)) == 1
    assert len(model.declaration_errors(_declaration(table_records=records))) == 1
    src = _build(tmp_path, records=repr(records))
    _write_baseline(src)
    assert _registry(src) == 1


def test_the_scripts_and_the_model_know_the_same_kinds_and_verbs() -> None:
    registry = _script("check_store_registry")
    assert set(registry.RECORD_KINDS) == model.RECORD_KINDS
    assert set(registry.CHANGE_VERBS) == model.CHANGE_VERBS
    assert {verb for verb, _ in _traces()._CHANGES} == model.CHANGE_VERBS


# -- The three limits of AD-1452 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("db.execute('DELETE FROM %(a--b)s' % {'a--b': table})", id="percent"),
        pytest.param("db.execute('DELETE FROM %(a/*b)s' % {'a/*b': table})", id="percent-and-slash"),
        pytest.param("db.execute('DELETE FROM {day:%Y--%m}'.format(day=table))", id="format"),
    ],
)
def test_a_gap_that_holds_a_comment_sign_is_listed(tmp_path: Path, body: str) -> None:
    """R6: the statement was cut off at the sign, and was then neither a change nor unseen."""
    traces = _traces()
    found = traces.scan(_build(tmp_path, body))
    assert found.changes == []
    assert found.unseen == [traces.Change("{}", "delete", "probos.logbook", "Logbook.change")]


@pytest.mark.parametrize(
    ("sql", "changes"),
    [
        pytest.param("/* { */ DELETE FROM entries /* } */", 1, id="brace-to-brace"),
        pytest.param("-- {a\nDELETE FROM entries -- }", 1, id="open-brace"),
        pytest.param("/* 5 % */ DELETE FROM entries", 1, id="percent"),
        pytest.param("SELECT 5 % -- b; DELETE FROM entries\n", 0, id="division"),
    ],
)
def test_a_comment_holds_what_looks_like_a_gap(tmp_path: Path, sql: str, changes: int) -> None:
    found = _traces().scan(_build(tmp_path, f"db.execute({sql!r})"))
    assert len(found.changes) == changes
    assert found.unseen == []


@pytest.mark.parametrize(
    ("sql", "changed", "unseen"),
    [
        pytest.param("SELECT '{'; DELETE FROM entries; SELECT '}'", ["entries"], [], id="two-braces"),
        pytest.param('DELETE FROM "%s"', [], ["{}"], id="gap-in-quotes"),
        pytest.param("SELECT 5 %('a) b'); DELETE FROM entries; SELECT 'x'", ["entries"], [], id="quotes-after-percent"),
        pytest.param(
            "SELECT 5 %([a) b'c]); DELETE FROM entries; SELECT 'x'", ["entries"], [], id="brackets-after-percent",
        ),
        pytest.param("DELETE FROM %(a[)s", [], ["{}"], id="open-bracket-in-name"),
        pytest.param("SELECT {m['}']}; DELETE FROM entries; SELECT 'x'", ["entries"], [], id="brace-in-index"),
        pytest.param("SELECT {a:[>3}; DELETE FROM entries; SELECT [b]", ["entries"], [], id="bracket-in-spec"),
        pytest.param("DELETE FROM {a:{b[{}]}}", [], ["{}"], id="braces-in-spec"),
    ],
)
def test_no_gap_reaches_over_the_end_of_a_quoted_text(
    tmp_path: Path, sql: str, changed: list[str], unseen: list[str],
) -> None:
    """One inside such a text ends there, and a division by one is none. A field ends where Python ends it."""
    found = _traces().scan(_build(tmp_path, f"db.execute({sql!r})"))
    assert [change.table for change in found.changes] == changed
    assert [change.table for change in found.unseen] == unseen


@pytest.mark.parametrize(
    ("records", "more", "said"),
    [
        pytest.param("RECORDS", {}, "table_records is no literal: RECORDS", id="name"),
        pytest.param("kinds.ALL", {}, "table_records is no literal: kinds.ALL", id="attribute"),
        pytest.param(
            None, {"storage/registry.py": 'DECLARATION_MODULES = ("probos.storage_declarations", MORE)\n'},
            "a member of DECLARATION_MODULES is no text: MORE", id="member",
        ),
    ],
)
def test_a_declaration_that_is_no_literal_ends_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], records: str | None, more: dict[str, str], said: str,
) -> None:
    """R7."""
    src = _build(tmp_path, records=records, more=more)
    assert _run(src, "--write") == 2
    assert said in capsys.readouterr().err
    assert not (tmp_path / "report.md").exists()


def test_a_tracked_file_that_is_missing_ends_the_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """R8, in a small git tree: outside one the files of the disk are all there is to know."""
    src = _build(tmp_path, more={"stray.py": "LIMIT = 1\n"})
    for command in (["init", "-q"], ["add", "."]):
        subprocess.run(["git", *command], cwd=tmp_path, check=True, capture_output=True)
    assert _run(src) == 0  # premise
    (src / "probos" / "stray.py").unlink()
    assert _run(src) == 2
    assert "stray.py: tracked, and not on the disk" in capsys.readouterr().err


def test_a_statement_of_a_sql_file_is_read(tmp_path: Path) -> None:
    traces = _traces()
    src = _build(tmp_path, more={"purge.sql": "-- each year\nDELETE FROM entries;\n"})
    assert traces.history_changes(traces.scan(src)) == [traces.Change("entries", "delete", "probos", "purge.sql")]
    assert _run(src) == 1


@pytest.mark.parametrize(
    ("name", "content", "said"),
    [
        pytest.param("probos/purge.sql", b"-- \xff\nDELETE FROM entries;", "purge.sql: ", id="not-utf-8"),
        pytest.param("purge.sql", b"DELETE FROM entries;", "purge.sql: it is in no package", id="no-package"),
    ],
)
def test_a_sql_file_that_is_lost_ends_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, content: bytes, said: str,
) -> None:
    src = _build(tmp_path)
    (src / name).write_bytes(content)
    assert _run(src) == 2
    assert said in capsys.readouterr().err


def test_a_sql_file_that_only_the_second_read_loses_ends_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """The first read is for the tables of the file, and the second for its statements."""
    src = _build(tmp_path, more={"purge.sql": "DELETE FROM entries;\n"})
    read_text = Path.read_text
    reads: list[Path] = []

    def read(path: Path, *args: Any, **kwargs: Any) -> str:
        if path.name == "purge.sql":
            reads.append(path)
            if len(reads) == 2:
                raise OSError("it went between the two")
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    assert _run(src, "--write") == 2
    assert "purge.sql: it went between the two" in capsys.readouterr().err
    assert not (tmp_path / "report.md").exists()


# -- The committed tree ------------------------------------------------------------------------------------------------


def test_the_committed_tree_passes() -> None:
    """What the gate asks of each change from now on. What to do stands in the lines that the run prints."""
    traces = _traces()
    assert traces.SHADOW is False
    assert traces.main([]) == 0


def test_the_gate_runs_the_scan() -> None:
    gate = (_ROOT / "scripts" / "run_test_gate.py").read_text(encoding="utf-8")
    assert '[python, "-P", "scripts/check_store_traces.py", "--check"]' in gate


def test_the_losses_on_record_are_these() -> None:
    """One that is repaired leaves this list, and one with a new table or function has to come in.

    The module and the verb are not compared (#2333, AD-1456 R7).
    """
    filed = {
        (change.table, change.where): reason
        for (_, change), reason in _real().answers.items() if _traces()._FILED.match(reason)
    }
    pruned = ("journal", "chain_traces", "causal_templates", "cycle_causes", "cycle_posts", "ward_room_reads")
    without = {
        **{(table, "CognitiveJournal.prune"): "AD-1452 R5" for table in pruned},
        ("artifacts", "ArtifactStore.delete"): "AD-1456 R1",
        ("booking_timestamps", "WorkItemStore.delete_work_item"): "AD-1456 R2",
        ("booking_journals", "WorkItemStore.delete_work_item"): "AD-1456 R2",
        ("chat_thread_messages", "ChatThreadStore.delete_thread"): "AD-1456 R3",
        ("chat_thread_messages", "ProjectStore.delete_project"): "AD-1456 R3",
        ("events", "EventLog.wipe"): "AD-1456 R4",
        ("journal", "CognitiveJournal.wipe"): "AD-1456 R4",
    }
    at_times = {  # a marker that a setting or a failed write can take away
        ("archive_access", "EpisodeArchive.erase"): "AD-1456 R5",
        ("post_earlier_bodies", "trigger posts_delete_takes_earlier_bodies"): "AD-1456 R6",
    }
    assert filed == {
        **{place: f"Filed in #2333: {item}, no marker stays." for place, item in without.items()},
        **{place: f"Filed in #2333: {item}, a marker is not certain." for place, item in at_times.items()},
    }


def test_the_table_in_a_variable_is_one_of_two_current_states() -> None:
    """What the answer for it says: if the line changes, somebody reads the answer again."""
    found = _real()
    assert _traces().unanswered(found, found.unseen) == []
    assert [(change.table, change.where) for change in found.unseen] == [("{}", "MessageStore.endorse")]
    source = (_ROOT / "src" / "probos" / "ward_room" / "messages.py").read_text(encoding="utf-8")
    assert '        table = "threads" if target_type == "thread" else "posts"\n' in source
    kinds = {table: kind for (_, table), (kind, _) in found.records.items()}
    assert (kinds["threads"], kinds["posts"]) == ("current-state", "current-state")
