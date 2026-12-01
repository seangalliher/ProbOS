"""BF-1030 (#1967): every ``process_timing`` mark names its bound, and the marks BF-1030 placed stay placed.

``@pytest.mark.process_timing(reason="...")`` marks a test whose verdict depends on the host's scheduler: a real
child process that must start, or work that must finish, inside a wall-clock bound. scripts/run_test_gate.py, called
with --serial-process-timing (the AD-1391 nightly is to pass it), runs the marked tests in a serial pass after its
parallel run, on one worker (AD-1391 S3a, #1968); a per-change gate without the flag runs them in its parallel run.
A mark without a reason, with an empty
or computed one, or with a positional argument says nothing about what it waits on, so this guard refuses it.
"""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TESTS = REPO_ROOT / "tests"
MARKER = "process_timing"

# (file, scope): "<module>" for a pytestmark, otherwise the marked test function.
PLACED = {
    ("tests/test_bf893_process_tree.py", "<module>"),
    ("tests/test_ad1198_cluster_gate.py", "<module>"),
    ("tests/test_ad1246_long_run_promotion.py", "test_m2_bf733_cancel_kills_the_long_child_and_the_report_is_true"),
    ("tests/test_ad822b_hnsw_validation.py", "test_validate_healthy_dir_meets_the_criterion_7_budget"),
    ("tests/test_bf874_dm_callsign_and_fail_closed.py", "test_dm_patterns_stay_linear_on_a_long_whitespace_run"),
    ("tests/test_bf874_dm_callsign_and_fail_closed.py", "test_dm_scanner_stays_linear_on_long_tag_runs"),
}


def _is_marker(node: ast.AST) -> bool:
    return isinstance(node, ast.Attribute) and node.attr == MARKER


def _reason_problem(call: ast.Call) -> str | None:
    if call.args:
        return "takes no positional argument"
    if any(keyword.arg != "reason" for keyword in call.keywords):
        return "takes only reason="
    reasons = [keyword.value for keyword in call.keywords]
    if len(reasons) != 1:
        return "has no reason="
    value = reasons[0]
    if not isinstance(value, ast.Constant) or not isinstance(value.value, str) or not value.value.strip():
        return "has an empty or non-literal reason"
    return None


def scan(source: str | bytes, filename: str) -> tuple[set[str], list[str]]:
    """The scopes of ``source`` that carry the mark ("<module>" or a function name), and every malformed mark.

    Bytes go to the parser as they are, so a PEP 263 encoding declaration is honoured. A source Python cannot parse
    has no mark to check: a test file like that fails collection on its own, and a helper that only names the marker
    (in a comment, say) must not turn this guard red.
    """
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError:
        return set(), []
    called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    problems: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _is_marker(node.func):
            problem = _reason_problem(node)
            if problem is not None:
                problems.append(f"{filename}:{node.lineno}: {MARKER} {problem}")
        elif _is_marker(node) and id(node) not in called:
            problems.append(f"{filename}:{node.lineno}: {MARKER} is used without (reason=...)")
    scopes: set[str] = set()
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "pytestmark" for target in node.targets)
            and any(_is_marker(sub) for sub in ast.walk(node.value))
        ):
            scopes.add("<module>")
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
            _is_marker(sub) for decorator in node.decorator_list for sub in ast.walk(decorator)
        ):
            scopes.add(node.name)
    return scopes, problems


def _marked_files(root: Path = TESTS) -> dict[str, bytes]:
    """Every ``.py`` file under ``root`` whose bytes name the marker, relative path to bytes (the parser decodes them)."""
    found: dict[str, bytes] = {}
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        data = path.read_bytes()
        if MARKER.encode() in data:
            found[path.relative_to(root.parent).as_posix()] = data
    return found


def test_every_process_timing_mark_names_its_bound() -> None:
    files = _marked_files()
    assert len(files) >= len({name for name, _ in PLACED}), "premise: the scan sees the marked files"

    problems = [problem for name, data in files.items() for problem in scan(data, name)[1]]

    assert problems == []


def test_the_marks_bf1030_placed_stay_placed() -> None:
    found = {(name, scope) for name, data in _marked_files().items() for scope in scan(data, name)[0]}

    assert PLACED <= found, sorted(PLACED - found)


def test_the_marker_is_registered_with_pytest() -> None:
    config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    markers = config["tool"]["pytest"]["ini_options"]["markers"]

    assert [line for line in markers if line.split(":", 1)[0].split("(", 1)[0].strip() == MARKER] != []
    assert config["tool"]["pytest"]["ini_options"]["addopts"] == "-n 16 --dist=loadfile", "addopts is untouched"


_PLANTED = {
    "named": ("@pytest.mark.process_timing(reason='a 3 s window')\ndef test_a():\n    pass\n", {"test_a"}, []),
    "bare": ("@pytest.mark.process_timing\ndef test_a():\n    pass\n", {"test_a"}, ["used without"]),
    "no-reason": ("@pytest.mark.process_timing()\ndef test_a():\n    pass\n", {"test_a"}, ["has no reason="]),
    "blank-reason": (
        "@pytest.mark.process_timing(reason='  ')\ndef test_a():\n    pass\n", {"test_a"}, ["empty or non-literal"],
    ),
    "positional": ("@pytest.mark.process_timing('a window')\ndef test_a():\n    pass\n", {"test_a"}, ["positional"]),
    "computed-module": ("pytestmark = [pytest.mark.process_timing(reason=REASON)]\n", {"<module>"}, ["non-literal"]),
    "other-keyword": (
        "@pytest.mark.process_timing(reason='x', strict=True)\ndef test_a():\n    pass\n", {"test_a"}, ["only reason="],
    ),
}


@pytest.mark.parametrize("name", sorted(_PLANTED))
def test_the_guard_reads_each_planted_mark(name: str) -> None:
    body, scopes, needles = _PLANTED[name]

    found_scopes, problems = scan("import pytest\n\n" + body, "planted.py")

    assert found_scopes == scopes
    assert len(problems) == len(needles), problems
    assert all(needle in problem for problem, needle in zip(problems, needles)), problems


def test_the_scan_of_a_tree_reads_declared_encodings_and_skips_what_python_cannot_parse(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "helper.py").write_text("# process_timing\ndef broken(:\n", encoding="utf-8")
    legacy = (
        "# -*- coding: cp1252 -*-\n# process_timing\ncaf\u00e9 = 1\n"
        "@pytest.mark.process_timing(reason='x')\ndef test_a():\n    pass\n"
    )
    (tests / "legacy.py").write_bytes(legacy.encode("cp1252"))

    found = _marked_files(tests)

    assert sorted(found) == ["tests/helper.py", "tests/legacy.py"], "premise: both files name the marker"
    assert scan(found["tests/helper.py"], "tests/helper.py") == (set(), [])
    assert scan(found["tests/legacy.py"], "tests/legacy.py") == ({"test_a"}, [])
