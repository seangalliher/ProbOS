"""AD-1455 (#2327): every table has a kind, in the declaration of its store or in the baseline of the registry.

The small trees are those of AD-1448's tests, with one store that no declaration names. Nothing here opens a database.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

import pytest
import yaml

from tests.test_ad1448_store_trace_report import _BASELINE, READ, SCHEMA, _build, _module, _real, _script, _traces

_SRC = Path(__file__).absolute().parent.parent / "src"
_STRAYS = SCHEMA.replace("entries", "strays")
_STRAY = ("probos.stray", "strays")

_ADDED = ("history", "Rows are added. No SQL statement changes or removes one.")
_REMOVED = ("history", "Rows are added and removed. No SQL statement rewrites one.")
_STATE = ("current-state", "No history is named.")
_SAMPLE = ("working-record", "A sample of telemetry. Only the newest rows are kept.")
_SHADOW = ("working-record", "A shadow measurement. A write removes the rows past their age.")

#: What a reader decided: the tables that only lose rows, AD-1451's table, each history that is named, and the text
#: index ``entities_fts``, where ``INSERT OR REPLACE`` meets no unique key and adds a row.
_BY_READING: dict[str, tuple[str, str]] = {
    **dict.fromkeys(
        (
            "episode_access_log", "archive_access", "chat_thread_messages", "booking_journals", "booking_timestamps",
            "artifacts", "archive",
        ),
        _REMOVED,
    ),
    **dict.fromkeys(
        (
            "assignment_members", "procedure_lineage_parents", "hebbian_weights", "paired_users", "pending_pairings",
            "vision_observations", "episode_participants", "episode_fts", "crew_model_checks", "entities_fts",
        ),
        _STATE,
    ),
    **dict.fromkeys(("shadow_samples", "shadow_disagreements", "ticket_samples", "ticket_missing_samples"), _SAMPLE),
    **dict.fromkeys(
        (
            "belief_shadow_event", "deliberation_shadow_event", "retraction_shadow_event", "independence_shadow_event",
        ),
        _SHADOW,
    ),
    "lifecycle": ("current-state", "From lifecycle_transitions."),
    "effect_operations": ("current-state", "From effect_transitions."),
    "effect_attempts": ("current-state", "From effect_transitions."),
    "completion_calibration_stats": ("current-state", "From completion_calibration_outcomes."),
    "bookings": ("current-state", "From booking_timestamps."),
    "command_approvals": ("current-state", "From command_approval_uses."),
    "trust_scores": ("current-state", "From trust_history."),
}

#: Files that the loader gives no document for: it refuses them as YAML, or they are no mapping.
_NO_DOCUMENT = [
    pytest.param(b"{", id="no-yaml"),
    pytest.param(b"- a row", id="no-mapping"),
    pytest.param(b"review: {}\nreview: {}", id="key-twice"),
    pytest.param(b"tables: {<<: {strays: '', strays: history}}", id="merge-key"),
]


def _baseline(src: Path) -> Path:
    return src.parent / "docs" / "development" / "store-baseline.yaml"


def _tree(root: Path, tables: str, module: str = "probos.stray") -> Path:
    """A small ``src`` with a store that no declaration names, and a baseline with one row, for ``module``."""
    src = _build(root, more={"stray.py": _module(READ, _STRAYS)})
    _baseline(src).parent.mkdir(parents=True)
    row = f"undeclared_stores:\n- module: {module}\n  tables: {tables}"
    _baseline(src).write_text(_BASELINE.replace("undeclared_stores: []", row), encoding="utf-8")
    return src


def _registry(mode: str, src: Path) -> int:
    script = _script("check_store_registry")
    return script.main([mode, "--src-root", str(src), "--baseline", str(_baseline(src))])


def _verbs() -> dict[tuple[str, str], set[str]]:
    """How the statements of ``src/`` change each table, by module and table."""
    verbs: dict[tuple[str, str], set[str]] = defaultdict(set)
    for change in _real().changes:
        for home in _traces()._homes(_real(), change):
            verbs[(home, change.table)].add(change.verb)
    return verbs


# -- The baseline ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "record"),
    [
        pytest.param("history", _ADDED, id="history"),
        pytest.param("history with removals", _REMOVED, id="with-removals"),
        pytest.param("current-state", _STATE, id="current-state"),
        pytest.param("current-state from entries", ("current-state", "From entries."), id="from-a-history"),
    ],
)
def test_a_baseline_row_gives_its_table_a_kind(tmp_path: Path, text: str, record: tuple[str, str]) -> None:
    traces = _traces()
    src = _tree(tmp_path, f"{{strays: {text}}}")
    found = traces.scan(src)
    assert found.records.get(_STRAY) == record
    assert found.mismatches == []
    assert traces.bare_tables(found) == []
    assert f"\n| strays | {record[0]} | probos.stray | none | {record[1]} |\n" in traces.render(found)
    assert _registry("--check", src) == 0


@pytest.mark.parametrize(
    "tables",
    [
        pytest.param("{strays: ''}", id="blank"),
        pytest.param("{strays: }", id="null"),
        pytest.param("{strays: for-ever}", id="unknown"),
        pytest.param("{strays: working-record}", id="needs-a-reason"),
        pytest.param("{strays: current-state from}", id="no-name"),
        pytest.param("[strays]", id="old-list"),
        pytest.param("[]", id="empty-list"),
        pytest.param("null", id="null-tables"),
    ],
)
def test_a_row_without_a_kind_fails_the_registry_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], tables: str,
) -> None:
    traces = _traces()
    src = _tree(tmp_path, tables)
    assert _registry("--check", src) == 1
    said = capsys.readouterr().err
    assert "[baseline-schema]" in said
    assert "its kind" in said
    assert traces.bare_tables(traces.scan(src)) == [_STRAY]


@pytest.mark.parametrize(
    ("tables", "message"),
    [
        pytest.param("{strays: '', strays: history}", "found the key 'strays' twice", id="table"),
        pytest.param("{<<: {strays: '', strays: history}}", "found a key that is no text", id="merge-key"),
        pytest.param(
            "{strays: history}\n- module: probos.stray\n  tables: {strays: current-state}",
            "duplicate row for module 'probos.stray'",
            id="module",
        ),
    ],
)
def test_a_name_given_twice_fails_the_registry_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], tables: str, message: str,
) -> None:
    assert _registry("--check", _tree(tmp_path, tables)) == 1
    said = capsys.readouterr().err
    assert "[baseline-schema]" in said
    assert message in said


@pytest.mark.parametrize("content", _NO_DOCUMENT)
def test_the_update_leaves_a_baseline_without_a_document(tmp_path: Path, content: bytes) -> None:
    """It does not parse or is no mapping: a new file would lose the kinds and the review block."""
    src = _tree(tmp_path, "{strays: history}")
    _baseline(src).write_bytes(content)
    assert _registry("--update-baseline", src) == 1
    assert _baseline(src).read_bytes() == content


def test_the_update_keeps_a_kind_and_gives_a_new_table_a_blank(tmp_path: Path) -> None:
    src = _tree(tmp_path, "{strays: current-state from entries}")
    two = f"{_STRAYS}\n{SCHEMA.replace('entries', 'visits')}"
    (src / "probos" / "stray.py").write_text(_module(READ, two), encoding="utf-8")
    assert _registry("--update-baseline", src) == 0
    rows = yaml.safe_load(_baseline(src).read_text(encoding="utf-8"))["undeclared_stores"]
    assert rows == [{"module": "probos.stray", "tables": {"strays": "current-state from entries", "visits": ""}}]
    assert _registry("--check", src) == 1


@pytest.mark.parametrize(
    ("tables", "module"),
    [
        pytest.param("{strays: history, pages: history}", "probos.stray", id="no-such-table"),
        pytest.param("{entries: current-state}", "probos.logbook", id="declared-module"),
    ],
)
def test_a_row_that_does_not_match_is_reported(tmp_path: Path, tables: str, module: str) -> None:
    """And a declaration wins over a row for its own table."""
    found = _traces().scan(_tree(tmp_path, tables, module))
    assert len(found.mismatches) == 1
    assert found.records[("probos.logbook", "entries")] == ("history", "one row for each entry")


@pytest.mark.parametrize("content", [*_NO_DOCUMENT, pytest.param(b"\xff", id="no-utf-8")])
def test_a_baseline_that_cannot_be_read_ends_the_run(tmp_path: Path, content: bytes) -> None:
    src = _tree(tmp_path, "{strays: history}")
    _baseline(src).write_bytes(content)
    report = tmp_path / "report.md"
    assert _traces().main(["--write", "--src-root", str(src), "--report", str(report)]) == 2
    assert not report.exists()


def test_a_folder_in_the_place_of_the_baseline_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Something is there and it is no file: the scan writes no report, and the registry check fails."""
    src = _tree(tmp_path, "{strays: history}")
    _baseline(src).unlink()
    _baseline(src).mkdir()
    report = tmp_path / "report.md"
    assert _traces().main(["--write", "--src-root", str(src), "--report", str(report)]) == 2
    assert not report.exists()
    capsys.readouterr()
    assert _registry("--check", src) == 1
    assert "store-baseline.yaml does not exist or is no file" in capsys.readouterr().err


@pytest.mark.parametrize("step", ["exists", "read_text"])
def test_a_baseline_that_the_disk_refuses_ends_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str,
) -> None:
    """When it is looked for, and when it is read. Each other file is read as before."""
    src = _tree(tmp_path, "{strays: history}")
    report = tmp_path / "report.md"
    refused, real = _baseline(src), getattr(Path, step)

    def refuses(path: Path, *args: object, **options: object) -> object:
        if path == refused:
            raise PermissionError(f"no access to {path.name}")
        return real(path, *args, **options)

    monkeypatch.setattr(Path, step, refuses)
    assert _traces().main(["--write", "--src-root", str(src), "--report", str(report)]) == 2
    assert not report.exists()


# -- The committed tree ------------------------------------------------------------------------------------------------


def test_every_table_has_a_kind() -> None:
    """The first "Done when" line of #2327. A new table without one fails here from now on."""
    assert _traces().bare_tables(_real()) == []
    assert _real().mismatches == []


def test_the_kind_of_a_table_agrees_with_its_statements() -> None:
    """By the words of the statements: none of a history is an UPDATE, a REPLACE or an upsert, and a table without any
    change is nothing else. A REPLACE that meets no unique key only adds rows; such a table is not called a history
    either, and a reader decides what it is.
    """
    verbs = _verbs()
    kinds = {where: kind for where, (kind, _) in _real().records.items()}
    assert [where for where, kind in kinds.items() if kind == "history" and verbs[where] - {"delete"}] == []
    assert [where for where, kind in kinds.items() if kind != "history" and not verbs[where]] == []


def test_the_kinds_that_a_reader_decided() -> None:
    said = {table: record for (_, table), record in _real().records.items()}
    assert len(_BY_READING) == 32
    assert {table: said.get(table) for table in _BY_READING} == _BY_READING


def test_a_named_history_is_one_of_the_same_module() -> None:
    records = _real().records
    named = {
        (module, match[1]) for (module, _), (_, basis) in records.items() if (match := re.fullmatch(r"From (\w+)\.", basis))
    }
    assert named == {
        ("probos.acm", "lifecycle_transitions"),
        ("probos.consensus.trust", "trust_history"),
        ("probos.economic_calibration", "completion_calibration_outcomes"),
        ("probos.execution.authority", "effect_transitions"),
        ("probos.execution.command_approvals", "command_approval_uses"),
        ("probos.workforce", "booking_timestamps"),
    }
    assert {records[where][0] for where in named} == {"history"}


def test_a_set_text_says_what_the_statements_do() -> None:
    """Rows of such a history are added by some statement, and removed by one if the text says so."""
    verbs = _verbs()
    source = "\n".join(path.read_text(encoding="utf-8") for path in _SRC.rglob("*.py"))
    records = _real().records
    histories = [where for where, record in records.items() if record in (_ADDED, _REMOVED)]
    assert histories
    assert [table for _, table in histories if not re.search(rf"INTO\s+{table}\b", source)] == []
    assert [where for where in histories if records[where] == _REMOVED and verbs[where] != {"delete"}] == []
