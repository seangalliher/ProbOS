"""#1905 C2a (BF-1008 F10): scripts/junit_require_all_ran.py fails the discord job on a skip or an empty run.

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_junit_require_all_ran.py -q -n 0
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = REPO_ROOT / "scripts" / "junit_require_all_ran.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_c2a_junit_require_all_ran", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # a dataclass resolves its module through sys.modules
    spec.loader.exec_module(module)
    return module


junit = _load()


def _report(tmp_path: Path, *suites: tuple[int | str, int | str]) -> Path:
    body = "".join(
        f'<testsuite name="pytest" tests="{tests}" skipped="{skipped}" failures="0" errors="0"></testsuite>'
        for tests, skipped in suites
    )
    path = tmp_path / "report.xml"
    path.write_text(f'<?xml version="1.0" encoding="utf-8"?><testsuites>{body}</testsuites>', encoding="utf-8")
    return path


def test_junit_gate_accepts_a_run_where_every_test_ran(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert junit.main([str(_report(tmp_path, (154, 0)))]) == 0
    assert "junit: 154 tests, 0 skipped, 0 failures, 0 errors" in capsys.readouterr().out


def test_junit_gate_refuses_a_skip(tmp_path: Path) -> None:
    assert junit.main([str(_report(tmp_path, (154, 1)))]) == 1


def test_junit_gate_refuses_an_empty_run(tmp_path: Path) -> None:
    assert junit.main([str(_report(tmp_path, (0, 0)))]) == 1


def test_junit_gate_sums_every_testsuite(tmp_path: Path) -> None:
    path = _report(tmp_path, (100, 0), (54, 1))

    assert junit.read_totals(path) == junit.JunitTotals(154, 1, 0, 0)
    assert junit.main([str(path)]) == 1


_ONE_SUITE = '<testsuite name="pytest" tests="1" skipped="0" failures="0" errors="0"></testsuite>'


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(None, id="missing"),
        pytest.param("not xml <", id="malformed"),
        pytest.param(
            '<?xml version="1.0" encoding="c2a-unknown-encoding"?><testsuites></testsuites>', id="unknown-encoding"
        ),
        pytest.param(f"<report>{_ONE_SUITE}</report>", id="root-not-junit"),
        pytest.param("<testsuites></testsuites>", id="no-testsuite"),
        pytest.param(
            '<testsuites><testsuite name="pytest" tests="5" failures="0" errors="0"></testsuite></testsuites>',
            id="absent-counter",
        ),
    ],
)
def test_junit_gate_reports_an_unreadable_report(tmp_path: Path, content: str | None) -> None:
    path = tmp_path / "report.xml"
    if content is not None:
        path.write_text(content, encoding="utf-8")

    assert junit.main([str(path)]) == 2


@pytest.mark.parametrize(
    ("suites", "key"),
    [
        pytest.param([("-1", 0)], "tests", id="negative-tests"),
        pytest.param([("-5", 0), (10, 0)], "tests", id="balanced-negative-pair"),
        pytest.param([(5, "-1")], "skipped", id="negative-skipped"),
        pytest.param([("", 0)], "tests", id="empty"),
        pytest.param([(" 5 ", 0)], "tests", id="whitespace"),
        pytest.param([("+5", 0)], "tests", id="plus-sign"),
        pytest.param([("1_0", 0)], "tests", id="underscore"),
        pytest.param([("abc", 0)], "tests", id="not-an-integer"),
        pytest.param([(chr(0xFF15), 0)], "tests", id="non-ascii-digit"),  # FULLWIDTH DIGIT FIVE
    ],
)
def test_junit_gate_refuses_a_counter_that_is_not_a_count(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    suites: list[tuple[int | str, int | str]],
    key: str,
) -> None:
    # Each case breaks the digit rule in its first testsuite only; the balanced pair sums to 5, so a check on the
    # total alone would pass it.
    path = _report(tmp_path, *suites)

    assert junit.main([str(path)]) == 2
    assert f"junit: {path}: testsuite 1 has {key}=" in capsys.readouterr().err
