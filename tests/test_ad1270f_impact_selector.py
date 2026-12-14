"""AD-1270f — fail-broad impact selector in shadow mode.

Every rule in ``select_tests.FAIL_BROAD_RULES`` gets a firing test on a real
input and a non-firing test on a benign one. A rule permanently on is not a
safety property, it is a broken selector that merely looks safe, so the pair is
the acceptance property, not the firing half alone. ``FIRING_TESTS`` below binds
each ID to its firing test and ``test_every_fail_broad_rule_has_a_firing_test``
fails the suite when a rule is added without one.

Git-dependent rules run against synthetic temporary repositories: an
unrelated-history base or a genuine rename cannot be faked against the live
tree. Blast-radius patterns are additionally proven against the live tree so the
pattern list claims nothing that does not exist.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "select_tests.py"
LIVE_SEAMS_DIR = REPO_ROOT / "docs" / "development" / "seams"
LIVE_LEDGER = REPO_ROOT / "docs" / "development" / "test-selection-shadow-ledger.jsonl"
LIVE_GATE_DIR = REPO_ROOT / "logs" / "gates"


def _load_selector() -> ModuleType:
    spec = importlib.util.spec_from_file_location("select_tests", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def selector() -> ModuleType:
    return _load_selector()


#: Rule ID -> the name of the test that proves it fires on a real input.
FIRING_TESTS: dict[str, str] = {
    "map-missing": "test_map_missing_fails_broad",
    "map-schema": "test_map_schema_drift_fails_broad",
    "map-base-unknown": "test_map_base_unknown_fails_broad",
    "map-not-ancestor": "test_map_not_ancestor_fails_broad",
    "map-tree-mismatch": "test_map_tree_mismatch_fails_broad",
    "change-deleted": "test_change_deleted_fails_broad",
    "change-renamed": "test_change_renamed_fails_broad",
    "blast-radius": "test_blast_radius_fails_broad",
    "unknown-module": "test_unknown_module_fails_broad",
    "dynamic-import": "test_dynamic_import_fails_broad",
    "uncontexted-test": "test_unaccounted_collected_node_fails_broad",
    "selector-self-change": "test_selector_self_change_fails_broad",
    # AD-1391 S1a (#1968).
    "map-stale": "test_map_stale_fails_broad",
    "merge-base-unknown": "test_merge_base_unknown_fails_broad",
    "process-code": "test_process_code_fails_broad",
    "storage-code": "test_storage_code_fails_broad",
    # AD-1391 S1b (#1968).
    "data-read-by-code": "test_data_read_by_code_fails_broad",
    "data-unmapped": "test_data_unmapped_fails_broad",
}


# ---------------------------------------------------------------------------
# Synthetic repository fixture
# ---------------------------------------------------------------------------


def _git(repo: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True)


def _commit(repo: Path, message: str) -> str:
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        message,
    )
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


FULL_NODES = (
    "tests/test_alpha.py::test_one",
    "tests/test_alpha.py::test_three",
    "tests/test_alpha.py::test_two",
)


def _make_repo(tmp_path: Path) -> tuple[Path, str]:
    """A minimal repo whose layout mirrors the paths the selector reasons about."""
    repo = tmp_path / "repo"
    (repo / "src" / "probos" / "startup").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "scripts").mkdir()
    (repo / "docs" / "development" / "seams").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "src" / "probos" / "beta.py").write_text("VALUE = 2\n", encoding="utf-8")
    (repo / "src" / "probos" / "runtime.py").write_text("BOOT = 1\n", encoding="utf-8")
    (repo / "src" / "probos" / "movable.py").write_text(
        "MOVED = 'stable content so rename detection has something to match'\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_alpha.py").write_text(
        "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n\n\n"
        "def test_three():\n    pass\n",
        encoding="utf-8",
    )
    (repo / "scripts" / "select_tests.py").write_text("SELECTOR = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    head = _commit(repo, "initial")
    # AD-1391 S1a: the change set starts at git merge-base HEAD origin/main.
    # The initial commit stands for main, so later commits are the change.
    _git(repo, "update-ref", "refs/remotes/origin/main", head)
    return repo, head


def _tree_of(repo: Path, commit: str) -> str:
    return subprocess.run(
        ["git", "rev-parse", f"{commit}^{{tree}}"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _map(selector: ModuleType, repo: Path, base: str, **overrides: object):
    payload: dict[str, object] = {
        "schema_version": selector.SCHEMA_VERSION,
        "selector_version": selector.SELECTOR_VERSION,
        "map_version": selector.MAP_VERSION,
        "base_commit": base,
        "base_tree": _tree_of(repo, base),
        "contexts": {
            "tests.test_alpha.test_one": ("src/probos/alpha.py",),
            "tests.test_alpha.test_two": ("src/probos/beta.py",),
        },
        "measured_files": (
            "src/probos/alpha.py",
            "src/probos/beta.py",
            "src/probos/movable.py",
            "src/probos/runtime.py",
        ),
        "uncontexted_tests": ("tests/test_alpha.py::test_three",),
    }
    payload.update(overrides)
    return selector.TestMap(**payload)  # type: ignore[arg-type]


def _select(selector: ModuleType, repo: Path, test_map, **kwargs):
    return selector.select(
        repo_root=repo,
        test_map=test_map,
        map_errors=kwargs.pop("map_errors", []),
        full_nodes=kwargs.pop("full_nodes", FULL_NODES),
        seams_dir=kwargs.pop("seams_dir", repo / "docs" / "development" / "seams"),
        base=kwargs.pop("base", None),
        base_ref=kwargs.pop("base_ref", selector.DEFAULT_BASE_REF),
    )


#: The default map's contexts (``_map``), for tests that add their own.
BASE_CONTEXTS: dict[str, tuple[str, ...]] = {
    "tests.test_alpha.test_one": ("src/probos/alpha.py",),
    "tests.test_alpha.test_two": ("src/probos/beta.py",),
}


def _commit_main(repo: Path, files: dict[str, str | None]) -> str:
    """Write ``files`` (``None`` deletes one), commit, and move origin/main to
    the commit (AD-1391 S1c1's fixtures)."""
    for relative, text in files.items():
        target = repo / relative
        if text is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    commit = _commit(repo, "main advances")
    _git(repo, "update-ref", "refs/remotes/origin/main", commit)
    return commit


@pytest.fixture()
def benign(selector: ModuleType, tmp_path: Path):
    """A repo with one ordinary edit to a mapped, non-blast-radius module."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 99\n", encoding="utf-8")
    return repo, head, _select(selector, repo, _map(selector, repo, head))


# ---------------------------------------------------------------------------
# Firing tests -- one per rule ID, on a real input
# ---------------------------------------------------------------------------


def test_map_missing_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path)
    result = _select(selector, repo, None, map_errors=["no test map found"])
    assert result.verdict == "fail-broad"
    assert "map-missing" in result.reasons
    assert result.nodes == result.full_nodes


def test_map_schema_drift_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    result = _select(
        selector, repo, _map(selector, repo, head, selector_version="ad-1270f.0")
    )
    assert result.verdict == "fail-broad"
    assert "map-schema" in result.reasons


def test_map_base_unknown_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    absent = "0" * 40
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, base_commit=absent),
    )
    assert result.verdict == "fail-broad"
    assert "map-base-unknown" in result.reasons


def test_map_not_ancestor_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    """A sibling commit exists in the repo but is not reachable from HEAD."""
    repo, head = _make_repo(tmp_path)
    _git(repo, "checkout", "-q", "-b", "sibling", head)
    (repo / "src" / "probos" / "alpha.py").write_text("SIDE = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    sibling = _commit(repo, "sibling")
    _git(repo, "checkout", "-q", "main")
    (repo / "src" / "probos" / "beta.py").write_text("MAIN = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _commit(repo, "main advances")

    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", sibling, "HEAD"],
        cwd=repo,
        capture_output=True,
    )
    assert ancestor.returncode == 1, "premise: the sibling must not be an ancestor"

    result = _select(selector, repo, _map(selector, repo, sibling))
    assert result.verdict == "fail-broad"
    assert "map-not-ancestor" in result.reasons


def test_map_tree_mismatch_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    result = _select(selector, repo, _map(selector, repo, head, base_tree="1" * 40))
    assert result.verdict == "fail-broad"
    assert "map-tree-mismatch" in result.reasons


def test_change_deleted_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "beta.py").unlink()
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "change-deleted" in result.reasons
    assert any("src/probos/beta.py" in detail for detail in result.details)


def test_change_renamed_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    _git(repo, "mv", "src/probos/movable.py", "src/probos/relocated.py")
    _commit(repo, "rename")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "change-renamed" in result.reasons
    assert any("relocated.py" in detail for detail in result.details)


def test_blast_radius_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "runtime.py").write_text("BOOT = 2\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "blast-radius" in result.reasons


def test_unknown_module_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "gamma.py").write_text("NEW = 1\n", encoding="utf-8")
    _git(repo, "add", "src/probos/gamma.py")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "unknown-module" in result.reasons
    assert any("src/probos/gamma.py" in detail for detail in result.details)


def test_dynamic_import_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        "import importlib\n\n\ndef load(name):\n"
        "    return importlib.import_module(name)\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "dynamic-import" in result.reasons


def test_unaccounted_collected_node_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    """A node the map can neither resolve nor name in its uncontexted census."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 9\n", encoding="utf-8")
    result = _select(
        selector,
        repo,
        _map(selector, repo, head),
        full_nodes=(*FULL_NODES, "tests/test_alpha.py::test_brand_new"),
    )
    assert result.verdict == "fail-broad"
    assert "uncontexted-test" in result.reasons
    assert any("test_brand_new" in detail for detail in result.details)


def test_selector_self_change_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "scripts" / "select_tests.py").write_text("SELECTOR = 2\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "selector-self-change" in result.reasons


# ---------------------------------------------------------------------------
# AD-1391 S1a (#1968): the change's own diff, the code rules, the invariant
# ---------------------------------------------------------------------------


def _advance_main(repo: Path, relative: str, text: str) -> str:
    """Commit one file and move origin/main to it: a merge since the capture."""
    target = repo / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    commit = _commit(repo, f"main advances: {relative}")
    _git(repo, "update-ref", "refs/remotes/origin/main", commit)
    return commit


@pytest.mark.parametrize(
    ("relative", "text"),
    [
        ("pyproject.toml", "[project]\nname = 'x'\n"),
        ("scripts/select_tests.py", "SELECTOR = 3\n"),
    ],
    ids=["always-full", "selector-only"],
)
def test_map_stale_fails_broad(
    selector: ModuleType, tmp_path: Path, relative: str, text: str
) -> None:
    """An always-full or selector path merged since the capture still
    invalidates the map, though it is no longer part of the change set.

    ``scripts/select_tests.py`` matches ``SELECTOR_SELF_PATTERNS`` and no
    always-full pattern, so in that case the selector path is the only drift.
    """
    repo, head = _make_repo(tmp_path)
    assert (relative == "pyproject.toml") == (
        selector.matches_any(relative, selector.BLAST_RADIUS_PATTERNS) is not None
    ), "premise: only the always-full case matches an always-full pattern"
    merged = _advance_main(repo, relative, text)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 5\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.diff_base == merged
    assert result.changed_paths == ("src/probos/alpha.py",)
    assert result.verdict == "fail-broad"
    assert "map-stale" in result.reasons
    assert "blast-radius" not in result.reasons
    assert "selector-self-change" not in result.reasons
    assert any(
        detail.startswith(f"map-stale: {relative} changed")
        and detail.endswith(f"it matches {relative}")
        for detail in result.details
    )


def test_merge_base_unknown_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    """No merge base means no change set, never a fall-back to the map's base."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 6\n", encoding="utf-8")
    result = _select(
        selector,
        repo,
        _map(selector, repo, head),
        base_ref="refs/remotes/origin/absent",
    )
    assert result.verdict == "fail-broad"
    assert "merge-base-unknown" in result.reasons
    assert result.diff_base == ""
    assert result.changed == ()
    assert result.nodes == result.full_nodes


def test_process_code_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        "import subprocess\n\n\ndef run():\n"
        "    return subprocess.run(['git', 'status'])\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "process-code" in result.reasons
    assert "process-code: src/probos/alpha.py:5: subprocess.run" in result.details


def test_storage_code_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        "import aiosqlite\n\nVALUE = 1\n", encoding="utf-8"
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "storage-code" in result.reasons
    assert "storage-code: src/probos/alpha.py:1: import aiosqlite" in result.details


def test_the_change_set_is_the_changes_own_diff_not_the_maps_base(
    selector: ModuleType, tmp_path: Path
) -> None:
    """A merge since the capture is not part of the next change (AD-1391 Q1).

    Diffing against the map's base put every merge since the capture into
    every later change set, so path rules fired on other people's merges.
    """
    repo, head = _make_repo(tmp_path)
    merged = _advance_main(repo, "src/probos/beta.py", "VALUE = 20\n")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 21\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.changed_paths == ("src/probos/alpha.py",)
    assert result.verdict == "selected"
    assert "tests/test_alpha.py::test_two" not in result.nodes
    assert "map-stale" not in result.reasons
    report = result.to_report()
    assert (report["base_commit"], report["diff_base"]) == (head, merged)


def test_merge_base_unknown_absent_when_the_base_ref_resolves(benign) -> None:
    _, head, result = benign
    assert "merge-base-unknown" not in result.reasons
    assert result.diff_base == head


def test_map_stale_absent_when_nothing_unseen_changed_since_the_capture(
    benign,
) -> None:
    assert "map-stale" not in benign[2].reasons


def test_an_unmeasurable_drift_is_map_stale(
    selector: ModuleType, tmp_path: Path
) -> None:
    """A failed listing of the changes since the capture is doubt, not 'none'."""
    repo, head = _make_repo(tmp_path)
    result = _select(
        selector, repo, _map(selector, repo, head), base="refs/heads/does-not-exist"
    )
    assert result.verdict == "fail-broad"
    assert "map-stale" in result.reasons
    assert any(
        detail.startswith("map-stale: git diff") and "failed" in detail
        for detail in result.details
    )


def test_a_map_newer_than_the_merge_base_is_not_an_ancestor(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The map's base must be an ancestor of the merge base, not only of HEAD."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "beta.py").write_text("VALUE = 30\n", encoding="utf-8")
    _git(repo, "add", "-A")
    newer = _commit(repo, "a commit the merge base does not have")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 31\n", encoding="utf-8")
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", newer, "HEAD"],
        cwd=repo,
        capture_output=True,
    )
    assert ancestor.returncode == 0, "premise: the map's base is an ancestor of HEAD"
    result = _select(selector, repo, _map(selector, repo, newer))
    assert result.diff_base == head
    assert result.verdict == "fail-broad"
    assert "map-not-ancestor" in result.reasons


@pytest.mark.parametrize(
    "source",
    [
        "from subprocess import Popen as P\n\n\ndef go():\n    return P(['git'])\n",
        "import asyncio\n\n\nasync def go():\n"
        "    return await asyncio.create_subprocess_exec('git')\n",
        "import os\n\n\ndef stop(pid):\n    os.kill(pid, 9)\n",
        "import os\n\n\ndef go():\n    return os.spawnv(os.P_WAIT, 'git', ['git'])\n",
        "import subprocess\n\n\ndef go(runner=subprocess.run):\n"
        "    return runner(['git'])\n",
    ],
    ids=["from-import-alias", "asyncio", "os-kill", "os-spawn", "reference-not-call"],
)
def test_process_code_sees_ordinary_styles(
    selector: ModuleType, tmp_path: Path, source: str
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(source, encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "process-code" in result.reasons


def test_process_code_ignores_a_name_in_prose(
    selector: ModuleType, tmp_path: Path
) -> None:
    """AST only: a process API named in a docstring, comment or string is not use."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        '"""Never call subprocess.run here."""\n'
        "# os.kill(pid, 9)\n"
        "TEXT = 'subprocess.Popen'\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert "process-code" not in result.reasons
    assert result.verdict == "selected"


def test_storage_code_ignores_a_name_in_prose(
    selector: ModuleType, tmp_path: Path
) -> None:
    """AST only: SQLite or the storage protocol named in prose is not storage."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        '"""Never import sqlite3 here; implement ConnectionFactory instead."""\n'
        "# import aiosqlite\n"
        "# class Store(ConnectionFactory): pass\n"
        "TEXT = 'from aiosqlite import connect'\n"
        "NOTE = 'class SQLiteConnectionFactory(ConnectionFactory):'\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert "storage-code" not in result.reasons
    assert not any(detail.startswith("storage-code") for detail in result.details)
    assert result.verdict == "selected"


def test_code_rules_skip_test_files(selector: ModuleType, tmp_path: Path) -> None:
    """A test's own fixtures may spawn git or open SQLite; its nodes are selected."""
    repo, head = _make_repo(tmp_path)
    (repo / "tests" / "test_alpha.py").write_text(
        "import sqlite3\nimport subprocess\n\n\n"
        "def test_one():\n    subprocess.run(['git', '--version'])\n\n\n"
        "def test_two():\n    sqlite3.connect(':memory:').close()\n\n\n"
        "def test_three():\n    pass\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert "process-code" not in result.reasons
    assert "storage-code" not in result.reasons
    assert result.verdict == "selected"


@pytest.mark.parametrize(
    "source",
    [
        "import sqlite3\n",
        "from aiosqlite import connect\n",
        "class SQLiteConnectionFactory:\n    pass\n",
        "from probos import protocols\n\n\n"
        "class Store(protocols.ConnectionFactory):\n    pass\n",
        "from probos.protocols import ConnectionFactory as CF\n\n\n"
        "class Store(CF):\n    pass\n",
    ],
    ids=[
        "import-sqlite3",
        "from-aiosqlite",
        "factory-by-name",
        "factory-by-base",
        "factory-by-aliased-base",
    ],
)
def test_storage_code_sees_imports_and_the_protocol(
    selector: ModuleType, tmp_path: Path, source: str
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(source, encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "storage-code" in result.reasons


def test_process_code_absent_for_an_ordinary_module(benign) -> None:
    assert "process-code" not in benign[2].reasons


def test_storage_code_absent_for_an_ordinary_module(benign) -> None:
    assert "storage-code" not in benign[2].reasons


@pytest.mark.parametrize(
    "content", [b"def (\n", b"\xff\xfe\x00broken\n"], ids=["unparseable", "unreadable"]
)
def test_an_unparseable_or_unreadable_module_fails_every_code_rule(
    selector: ModuleType, tmp_path: Path, content: bytes
) -> None:
    """Doubt fails broad under each rule, not only under the first to look."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_bytes(content)
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert {"dynamic-import", "process-code", "storage-code"} <= set(result.reasons)


def test_no_changed_path_reads_as_neutral_without_evidence(
    selector: ModuleType, tmp_path: Path
) -> None:
    """AD-1391's review property: every changed path selects at least one test,
    or the run fails broad.

    ``movable.py`` is measured but carries no context (its code runs only at
    import). At the base, the selection guard looked only at the whole change
    set, so ``alpha.py``'s tests made this change read ``selected`` and
    ``movable.py`` contributed nothing.

    The one recorded exception (AD-1391 S1b): a non-``.py`` path that the
    map's open-tracking evidence shows nothing opens, and that no tracked
    ``.py`` file names, is neutral. It appears in ``details`` as ``neutral:``,
    never silently, and only with that evidence: without it the same path is
    ``data-unmapped``. AD-1391 S2b (S2a-C3): only for a path present at the
    map's base; a path added after it is ``data-unmapped`` even with that
    evidence, because the capture could not have seen a test open it.
    """
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 40\n", encoding="utf-8")
    (repo / "src" / "probos" / "movable.py").write_text(
        "MOVED = 'stable content so rename detection has something to match!'\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert any(
        detail.startswith("unknown-module: src/probos/movable.py resolved to zero tests")
        for detail in result.details
    )
    assert not any("src/probos/alpha.py resolved" in d for d in result.details)
    assert result.nodes == result.full_nodes

    # The one recorded exception (AD-1391 S1b). AD-1391 S2b (S2a-C3): the path
    # is in the map's base (main gained it before the capture), and the change
    # edits it.
    _git(repo, "checkout", "--", "src/probos/alpha.py", "src/probos/movable.py")
    planned = _advance_main(repo, "notes/plan.txt", "plan\n")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 40\n", encoding="utf-8")
    (repo / "notes" / "plan.txt").write_text("plan, revised\n", encoding="utf-8")
    with_evidence = _select(
        selector, repo, _map(selector, repo, planned, data_readers={})
    )
    assert with_evidence.changed_paths == ("notes/plan.txt", "src/probos/alpha.py")
    assert with_evidence.verdict == "selected"
    assert [d for d in with_evidence.details if d.startswith("neutral: ")] == [
        "neutral: notes/plan.txt: open-tracking evidence shows no test opens it "
        "and no tracked .py file names it"
    ]
    without_evidence = _select(selector, repo, _map(selector, repo, planned))
    assert without_evidence.verdict == "fail-broad"
    assert without_evidence.reasons == ("data-unmapped",)

    # AD-1391 S2b (S2a-C3): a path added after the map's base is never
    # neutral, even with the evidence; the path present at the base still is.
    (repo / "notes" / "fresh.txt").write_text("fresh\n", encoding="utf-8")
    _git(repo, "add", "notes/fresh.txt")
    added = _select(selector, repo, _map(selector, repo, planned, data_readers={}))
    assert added.changed_paths == (
        "notes/fresh.txt",
        "notes/plan.txt",
        "src/probos/alpha.py",
    )
    assert added.verdict == "fail-broad"
    assert added.reasons == ("data-unmapped",)
    assert [d for d in added.details if d.startswith("data-unmapped: ")] == [
        "data-unmapped: notes/fresh.txt: absent at the map's base, so its open "
        "tracking cannot show that no test opens it"
    ]
    assert [d for d in added.details if d.startswith("neutral: ")] == [
        "neutral: notes/plan.txt: open-tracking evidence shows no test opens it "
        "and no tracked .py file names it"
    ]


# ---------------------------------------------------------------------------
# AD-1391 S1b (#1968): rules 3 and 4, changed non-.py paths
# ---------------------------------------------------------------------------


def _make_data_repo(tmp_path: Path, *, test_names_it: bool) -> tuple[Path, str]:
    """``_make_repo`` plus a data file a module names, committed as main.

    ``src/probos/loader.py`` names ``data/catalog.json``; with
    ``test_names_it`` the test file names it too. ``docs/guide.md`` is named
    by nothing.
    """
    repo, _ = _make_repo(tmp_path)
    (repo / "data").mkdir()
    (repo / "data" / "catalog.json").write_text('{"catalog": 1}\n', encoding="utf-8")
    (repo / "src" / "probos" / "loader.py").write_text(
        'CATALOG = "data/catalog.json"\n', encoding="utf-8"
    )
    if test_names_it:
        (repo / "tests" / "test_alpha.py").write_text(
            'FIXTURE = "data/catalog.json"\n\n\n'
            "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n\n\n"
            "def test_three():\n    pass\n",
            encoding="utf-8",
        )
    head = _advance_main(repo, "docs/guide.md", "# guide\n")
    return repo, head


def test_data_read_by_code_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    """Only non-test code names the path. The tests that reach it through that
    code are unknown until S2's open tracking, so the run is full."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-read-by-code",)
    assert (
        "data-read-by-code: data/catalog.json: no test file opens or names it, "
        "and non-test code may read it, first=src/probos/loader.py"
    ) in result.details


def test_data_unmapped_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    """Nothing names the path and the map has no open-tracking evidence (every
    v1 map): no evidence is full, never neutral."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "docs" / "guide.md").write_text("# guide, revised\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-unmapped",)
    assert (
        "data-unmapped: docs/guide.md: no test file names it and the map has no "
        "open-tracking evidence"
    ) in result.details


def test_a_test_that_names_a_data_path_selects_its_file(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The control for both data rules: a test file names the path, so its
    nodes are selected, though code names it too (the design's rule 3)."""
    repo, head = _make_data_repo(tmp_path, test_names_it=True)
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "selected"
    assert result.reasons == ()
    assert result.nodes == FULL_NODES


def test_open_tracking_evidence_selects_the_test_files_that_opened_the_path(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "docs" / "guide.md").write_text("# guide, revised\n", encoding="utf-8")
    readers = {"docs/guide.md": ("tests/test_alpha.py",)}
    result = _select(
        selector, repo, _map(selector, repo, head, data_readers=readers)
    )
    assert result.verdict == "selected"
    assert result.reasons == ()
    assert result.nodes == FULL_NODES


def test_naming_evidence_without_a_collected_node_falls_to_the_invariant(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Property (b): a test file names the path but collects no node. The path
    resolves to zero tests, so the S1a invariant fails the run broad, though
    ``alpha.py``'s change selects nodes of its own."""
    repo, _ = _make_data_repo(tmp_path, test_names_it=False)
    head = _advance_main(
        repo, "tests/test_gamma.py", 'FIXTURE = "data/catalog.json"\n'
    )
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 40\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.changed_paths == ("data/catalog.json", "src/probos/alpha.py")
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert result.details == (
        "unknown-module: data/catalog.json resolved to zero tests; a changed "
        "path with no evidence is fail-broad, never neutral",
    )
    assert result.nodes == result.full_nodes


def test_opening_evidence_without_a_collected_node_falls_to_the_invariant(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Property (b) for open-tracking evidence: the map records a test file
    that opened the path, but no collected node belongs to that file."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "docs" / "guide.md").write_text("# guide, revised\n", encoding="utf-8")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 40\n", encoding="utf-8")
    readers = {"docs/guide.md": ("tests/test_gone.py",)}
    result = _select(
        selector, repo, _map(selector, repo, head, data_readers=readers)
    )
    assert result.changed_paths == ("docs/guide.md", "src/probos/alpha.py")
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert result.details == (
        "unknown-module: docs/guide.md resolved to zero tests; a changed path "
        "with no evidence is fail-broad, never neutral",
    )
    assert result.nodes == result.full_nodes


def test_an_unnamed_file_under_tests_is_data_unmapped_despite_evidence(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Rule 4: a non-.py file under tests/ that nothing opens or names is full,
    even when the map carries open-tracking evidence."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "tests" / "fixtures").mkdir()
    (repo / "tests" / "fixtures" / "sample.json").write_text("{}\n", encoding="utf-8")
    _git(repo, "add", "tests/fixtures/sample.json")
    result = _select(selector, repo, _map(selector, repo, head, data_readers={}))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-unmapped",)
    assert (
        "data-unmapped: tests/fixtures/sample.json: under tests/, and no test "
        "file opens or names it"
    ) in result.details


def test_a_deleted_data_file_goes_through_rule_3_not_change_deleted(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_data_repo(tmp_path, test_names_it=True)
    (repo / "data" / "catalog.json").unlink()
    result = _select(selector, repo, _map(selector, repo, head))
    assert [(entry.status, entry.path) for entry in result.changed] == [
        ("D", "data/catalog.json")
    ]
    assert "change-deleted" not in result.reasons
    assert result.verdict == "selected"
    assert result.nodes == FULL_NODES


def test_a_renamed_data_file_goes_through_rule_3_on_both_sides(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The test names the old path and nothing names the new one: with
    open-tracking evidence the new side is neutral, never ``change-renamed``.

    AD-1391 S2b (S2a-C3): the new side is neutral only when it is in the
    map's base. The map is captured while main holds ``data/catalog-v2.json``;
    main then removes it, and the change renames the catalog onto it. Against
    a map captured after the removal the same rename fails broad with
    ``data-unmapped``, still never ``change-renamed``."""
    repo, _ = _make_data_repo(tmp_path, test_names_it=True)
    captured = _advance_main(repo, "data/catalog-v2.json", '{"catalog": 0}\n')
    (repo / "data" / "catalog-v2.json").unlink()
    _git(repo, "add", "-A")
    removed = _commit(repo, "main removes the old v2 catalog")
    _git(repo, "update-ref", "refs/remotes/origin/main", removed)
    _git(repo, "mv", "data/catalog.json", "data/catalog-v2.json")
    _commit(repo, "rename the catalog")
    result = _select(
        selector, repo, _map(selector, repo, captured, data_readers={})
    )
    assert [
        (entry.status, entry.old_path, entry.path) for entry in result.changed
    ] == [("R", "data/catalog.json", "data/catalog-v2.json")]
    assert "change-renamed" not in result.reasons
    assert result.verdict == "selected"
    assert (
        "neutral: data/catalog-v2.json: open-tracking evidence shows no test "
        "opens it and no tracked .py file names it"
    ) in result.details

    # AD-1391 S2b (S2a-C3): absent at the map's base, the new side is
    # data-unmapped; the rename still goes through rule 3.
    absent = _select(selector, repo, _map(selector, repo, removed, data_readers={}))
    assert [
        (entry.status, entry.old_path, entry.path) for entry in absent.changed
    ] == [("R", "data/catalog.json", "data/catalog-v2.json")]
    assert absent.verdict == "fail-broad"
    assert absent.reasons == ("data-unmapped",)
    assert (
        "data-unmapped: data/catalog-v2.json: absent at the map's base, so its "
        "open tracking cannot show that no test opens it"
    ) in absent.details


def test_a_python_file_renamed_to_data_still_fires_change_renamed(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    _git(repo, "mv", "src/probos/movable.py", "src/probos/movable.txt")
    _commit(repo, "rename to data")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "change-renamed" in result.reasons
    assert any(
        detail.startswith(
            "change-renamed: src/probos/movable.py -> src/probos/movable.txt"
        )
        for detail in result.details
    )


def test_a_python_file_that_cannot_be_parsed_may_name_any_path(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Doubt: an unparseable tracked .py file could name the changed path, so
    while it exists no path is neutral and no test-less path is selectable."""
    repo, _ = _make_repo(tmp_path)
    (repo / "scripts" / "broken.py").write_text("def (\n", encoding="utf-8")
    head = _advance_main(repo, "docs/guide.md", "# guide\n")
    (repo / "docs" / "guide.md").write_text("# guide, revised\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head, data_readers={}))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-read-by-code",)
    assert (
        "data-read-by-code: docs/guide.md: no test file opens or names it, and "
        "non-test code may read it, first=scripts/broken.py"
    ) in result.details


def test_open_tracking_with_children_makes_a_path_only_code_names_neutral(
    selector: ModuleType, tmp_path: Path
) -> None:
    """AD-1391 S2a, decision 2: with the coverage flag, a path only non-test
    code names, and no test opened, is neutral, recorded with the naming code
    first. Without the flag the same path stays data-read-by-code."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    covered = _select(
        selector,
        repo,
        _map(selector, repo, head, data_readers={}, data_readers_cover_children=True),
    )
    assert covered.verdict == "selected"
    assert covered.reasons == ()
    assert [d for d in covered.details if d.startswith("neutral: ")] == [
        "neutral: data/catalog.json: open tracking with child processes shows no "
        "test opens it; non-test code names it, first=src/probos/loader.py"
    ]
    uncovered = _select(selector, repo, _map(selector, repo, head, data_readers={}))
    assert uncovered.verdict == "fail-broad"
    assert uncovered.reasons == ("data-read-by-code",)


def test_open_tracking_with_children_still_selects_the_openers(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    readers = {"data/catalog.json": ("tests/test_alpha.py",)}
    result = _select(
        selector,
        repo,
        _map(
            selector, repo, head, data_readers=readers, data_readers_cover_children=True
        ),
    )
    assert result.verdict == "selected"
    assert result.nodes == FULL_NODES


@pytest.mark.parametrize(
    ("path", "readers", "covered", "rule"),
    [
        pytest.param("data/catalog.json", None, True, "data-read-by-code", id="flag-without-evidence"),
        pytest.param("data/catalog.json", {}, False, "data-read-by-code", id="evidence-without-flag"),
        pytest.param("tests/fixtures/sample.json", {}, True, "data-unmapped", id="under-tests"),
        pytest.param("data/catalog.json", {}, True, "", id="covered"),
    ],
)
def test_rule_3_clears_code_naming_only_under_open_tracking_with_children(
    selector: ModuleType,
    path: str,
    readers: dict[str, tuple[str, ...]] | None,
    covered: bool,
    rule: str,
) -> None:
    reader = "src/probos/loader.py"
    index = selector.name_index(
        (path, reader), {reader: selector.path_names(f'P = "{path}"\n')}
    )
    disposition = selector.classify_data_path(
        path, index, readers, children_covered=covered
    )
    assert disposition.rule == rule
    assert disposition.neutral is (rule == "")


#: Finding (b): the naming rule's 260-character bound, on the normalised literal.
LONG_260 = "data/" + "x" * 251 + ".txt"
LONG_261 = "data/" + "x" * 252 + ".txt"


@pytest.mark.parametrize(
    ("source", "path", "others", "named"),
    [
        pytest.param(
            'P = "docs/development/seams/a.yaml"\n',
            "docs/development/seams/a.yaml",
            (),
            True,
            id="exact-path",
        ),
        pytest.param(
            r'P = ".\\docs\\development\\seams\\a.yaml"' + "\n",
            "docs/development/seams/a.yaml",
            (),
            True,
            id="windows-separators",
        ),
        pytest.param(
            'ROOT = "docs/development"\n',
            "docs/development/seams/a.yaml",
            (),
            True,
            id="two-segment-directory",
        ),
        pytest.param(
            'ROOT = "docs"\n',
            "docs/development/seams/a.yaml",
            (),
            False,
            id="one-segment-directory",
        ),
        pytest.param(
            'P = f"docs/development/seams/{name}"\n',
            "docs/development/seams/a.yaml",
            (),
            True,
            id="f-string-part",
        ),
        pytest.param(
            'GLOB = "prompts/*.md"\n', "prompts/ad-1-x.md", (), True, id="glob-directory"
        ),
        pytest.param('GLOB = "*.md"\n', "prompts/ad-1-x.md", (), False, id="bare-glob"),
        pytest.param(
            'NAME = "a.yaml"\n',
            "docs/development/seams/a.yaml",
            (),
            True,
            id="distinctive-basename",
        ),
        pytest.param(
            'NAME = "a.yaml"\n',
            "docs/development/seams/a.yaml",
            ("config/a.yaml",),
            False,
            id="shared-basename",
        ),
        pytest.param(
            "X = 1  # docs/development/seams/a.yaml\n",
            "docs/development/seams/a.yaml",
            (),
            False,
            id="comment",
        ),
        pytest.param(
            'MESSAGE = "see docs/development/seams/a.yaml"\n',
            "docs/development/seams/a.yaml",
            (),
            False,
            id="prose",
        ),
        pytest.param(
            'P = "\\ndocs/development/seams/a.yaml"\n',
            "docs/development/seams/a.yaml",
            (),
            False,
            id="leading-newline",
        ),
        pytest.param(
            'P = "docs/development/seams/a.yaml\\n"\n',
            "docs/development/seams/a.yaml",
            (),
            False,
            id="trailing-newline",
        ),
        # AD-1391 S2a: a glob with a "/" before its first wildcard names
        # exactly the paths fnmatch matches (the probe reading, decision 1).
        pytest.param(
            'GLOB = "prompts/ad-*.md"\n', "prompts/ad-1.md", (), True, id="exact-glob-match"
        ),
        pytest.param(
            'GLOB = "prompts/ad-*.md"\n', "prompts/bf-1.md", (), False, id="exact-glob-miss"
        ),
        pytest.param(
            'LABEL = "prompts/ad-*.md filenames"\n',
            "prompts/ad-1.md",
            (),
            False,
            id="label-names-nothing",
        ),
        pytest.param(
            'GLOB = "data/v?.json"\n', "data/v1.json", (), True, id="question-mark-match"
        ),
        pytest.param(
            'GLOB = "data/v?.json"\n', "data/v10.json", (), False, id="question-mark-miss"
        ),
        # Finding (b): 260 names, a padded 260 (267 raw) names, 261 does not.
        pytest.param(f'P = "{LONG_260}"\n', LONG_260, (), True, id="length-260"),
        pytest.param(
            f'P = "  ./{LONG_260}/  "\n', LONG_260, (), True, id="length-260-padded"
        ),
        pytest.param(f'P = "{LONG_261}"\n', LONG_261, (), False, id="length-261"),
    ],
)
def test_the_name_index_matches_as_rule_3_defines(
    selector: ModuleType,
    source: str,
    path: str,
    others: tuple[str, ...],
    named: bool,
) -> None:
    reader = "tests/test_reader.py"
    index = selector.name_index(
        (path, reader, *others), {reader: selector.path_names(source)}
    )
    assert index.namers(path) == ((reader,) if named else ())


def test_path_names_reads_nothing_from_an_unparseable_file(
    selector: ModuleType,
) -> None:
    assert selector.path_names("def (\n") is None
    assert selector.path_names("X = 1\n") == selector.PathNames(
        frozenset(), frozenset()
    )


def test_path_names_keeps_a_glob_whole(selector: ModuleType) -> None:
    names = selector.path_names(
        'A = "prompts/ad-*.md"\nB = "*.md"\nC = "docs/guide.md"\n'
    )
    assert names.globs == frozenset({"prompts/ad-*.md"})
    assert names.literals == frozenset({"prompts/ad-*.md", "*.md", "docs/guide.md"})


def test_the_ad_ceiling_label_names_no_prompt(selector: ModuleType) -> None:
    """AD-1391 S2a: the label "prompts/ad-*.md filenames" in the live
    scripts/ad_ceiling.py named every prompt under the directory reduction
    (72 of the probe's 73 conservative fall-backs). It names none now."""
    reader = "scripts/ad_ceiling.py"
    source = (REPO_ROOT / reader).read_text(encoding="utf-8")
    prompts = ("prompts/ad-1391-s1-selector-v2-rules.md", "prompts/bf-1.md")
    index = selector.name_index((*prompts, reader), {reader: selector.path_names(source)})
    assert [index.namers(path) for path in prompts] == [(), ()]


def test_the_selector_version_names_the_s2a_semantics(selector: ModuleType) -> None:
    # A map from before exact globs and the coverage flag fires map-schema.
    assert selector.SELECTOR_VERSION == "ad-1391.2"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param(
            {"docs/guide.md": ["tests\\test_alpha.py"]},
            {"docs/guide.md": ("tests/test_alpha.py",)},
            id="present",
        ),
        pytest.param(None, None, id="absent"),
        pytest.param(
            {"docs/guide.md": "tests/test_alpha.py"}, None, id="value-not-a-list"
        ),
        pytest.param(["docs/guide.md"], None, id="not-a-mapping"),
    ],
)
def test_load_map_reads_open_tracking_evidence(
    selector: ModuleType, tmp_path: Path, raw: object, expected: object
) -> None:
    """Anything but a mapping of lists is absent (``None``): no path can then
    be neutral."""
    payload: dict[str, object] = {"contexts": {}}
    if raw is not None:
        payload["data_readers"] = raw
    path = tmp_path / "map.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    test_map, errors = selector.load_map(path)
    assert errors == []
    assert test_map.data_readers == expected


@pytest.mark.parametrize(
    ("readers", "flag", "expected"),
    [
        pytest.param({"docs/guide.md": []}, True, True, id="true-with-evidence"),
        pytest.param(None, True, False, id="true-without-evidence"),
        pytest.param({}, "yes", False, id="not-a-boolean"),
        pytest.param({}, 1, False, id="one-is-not-true"),
        pytest.param({}, None, False, id="absent"),
    ],
)
def test_load_map_reads_the_child_coverage_flag(
    selector: ModuleType, tmp_path: Path, readers: object, flag: object, expected: bool
) -> None:
    """AD-1391 S2a: only JSON true beside readable evidence is coverage."""
    payload: dict[str, object] = {"contexts": {}}
    if readers is not None:
        payload["data_readers"] = readers
    if flag is not None:
        payload["data_readers_cover_children"] = flag
    path = tmp_path / "map.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    test_map, errors = selector.load_map(path)
    assert errors == []
    assert test_map.data_readers_cover_children is expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("tests/test_alpha.py", True),
        ("tests/unit/test_beta.py", True),
        ("tests/gamma_test.py", True),
        ("tests/conftest.py", False),
        ("tests/fixtures/helper.py", False),
        ("src/probos/test_widget.py", False),
    ],
)
def test_a_test_file_is_a_pytest_default_name_under_tests(
    selector: ModuleType, path: str, expected: bool
) -> None:
    assert selector.is_test_file(path) is expected


# ---------------------------------------------------------------------------
# AD-1391 S1c1 (#1968): one hop of importers, the drift and smoke sets
# ---------------------------------------------------------------------------

ALPHA_WITH_BODY = (
    "VALUE = 1\n\n\ndef value():\n    return VALUE\n\n\n"
    "def other():\n    return VALUE\n\n\nSNAPSHOT = value()\n"
)
USER_TEST = "from probos.alpha import VALUE\n\n\ndef test_user():\n    assert VALUE\n"
USER_NODE = "tests/test_user.py::test_user"
USER_CONTEXTS = {**BASE_CONTEXTS, "tests.test_user.test_user": ("src/probos/beta.py",)}


def _user_repo(selector: ModuleType, tmp_path: Path):
    """A repo where tests/test_user.py imports src/probos/alpha.py, whose
    import-time code calls ``value()``; the map's base is that commit."""
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo, {"src/probos/alpha.py": ALPHA_WITH_BODY, "tests/test_user.py": USER_TEST}
    )
    return repo, _map(selector, repo, head, contexts=USER_CONTEXTS)


@pytest.mark.parametrize(
    "alpha",
    [
        pytest.param(
            "VALUE = 1\n\n\ndef value():\n    return VALUE\n\n\n"
            "def other():\n    return VALUE + 0\n\n\nSNAPSHOT = value()\n",
            id="function-body",
        ),
        pytest.param(
            "VALUE = 1\n\n\ndef value():\n    return VALUE + 1\n\n\n"
            "def other():\n    return VALUE\n\n\nSNAPSHOT = value()\n",
            id="called-at-import",
        ),
        pytest.param(
            "VALUE = 2\n\n\ndef value():\n    return VALUE\n\n\n"
            "def other():\n    return VALUE\n\n\nSNAPSHOT = value()\n",
            id="constant",
        ),
    ],
)
def test_an_edit_to_a_measured_module_hops_to_the_test_files_that_import_it(
    selector: ModuleType, tmp_path: Path, alpha: str
) -> None:
    repo, test_map = _user_repo(selector, tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(alpha, encoding="utf-8")
    result = _select(selector, repo, test_map, full_nodes=(*FULL_NODES, USER_NODE))
    assert result.verdict == "selected"
    assert result.nodes == (
        "tests/test_alpha.py::test_one",
        "tests/test_alpha.py::test_three",
        USER_NODE,
    )


def test_an_added_module_is_related_by_the_test_files_that_import_it(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "gamma.py").write_text("NEW = 1\n", encoding="utf-8")
    (repo / "tests" / "test_gamma.py").write_text(
        "from probos.gamma import NEW\n\n\ndef test_new():\n    assert NEW\n",
        encoding="utf-8",
    )
    _git(repo, "add", "src/probos/gamma.py", "tests/test_gamma.py")
    new = "tests/test_gamma.py::test_new"
    result = _select(
        selector, repo, _map(selector, repo, head), full_nodes=(*FULL_NODES, new)
    )
    assert result.verdict == "selected"
    assert result.reasons == ()
    assert new in result.nodes


def test_a_changed_helper_selects_the_test_files_that_import_it(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/fixtures/helper.py": "HELP = 1\n",
            "tests/test_user.py": (
                "from tests.fixtures.helper import HELP\n\n\n"
                "def test_user():\n    assert HELP\n"
            ),
        },
    )
    (repo / "tests" / "fixtures" / "helper.py").write_text("HELP = 2\n", encoding="utf-8")
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=USER_CONTEXTS),
        full_nodes=(*FULL_NODES, USER_NODE),
    )
    assert result.verdict == "selected"
    assert result.nodes == ("tests/test_alpha.py::test_three", USER_NODE)


def test_a_changed_test_file_hops_to_the_test_files_that_import_it(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/test_lib.py": (
                "def helper():\n    return 1\n\n\ndef test_lib():\n    assert helper()\n"
            ),
            "tests/test_user.py": (
                "from tests.test_lib import helper\n\n\n"
                "def test_user():\n    assert helper()\n"
            ),
        },
    )
    (repo / "tests" / "test_lib.py").write_text(
        "def helper():\n    return 2\n\n\ndef test_lib():\n    assert helper()\n",
        encoding="utf-8",
    )
    contexts = {**USER_CONTEXTS, "tests.test_lib.test_lib": ("src/probos/beta.py",)}
    lib = "tests/test_lib.py::test_lib"
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, lib, USER_NODE),
    )
    assert result.verdict == "selected"
    assert result.nodes == ("tests/test_alpha.py::test_three", lib, USER_NODE)


def test_a_dynamic_importer_with_a_keyword_name_is_selected(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/fixtures/helper.py": "HELP = 1\n",
            "tests/test_user.py": (
                "from tests.fixtures.helper import HELP\n\n\n"
                "def test_user():\n    assert HELP\n"
            ),
            "tests/test_dyn.py": (
                "import importlib\n\n"
                'MOD = importlib.import_module(name="tests.fixtures.helper")\n\n\n'
                "def test_dyn():\n    assert MOD.HELP\n"
            ),
        },
    )
    (repo / "tests" / "fixtures" / "helper.py").write_text("HELP = 2\n", encoding="utf-8")
    dyn = "tests/test_dyn.py::test_dyn"
    contexts = {**USER_CONTEXTS, "tests.test_dyn.test_dyn": ("src/probos/beta.py",)}
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, dyn, USER_NODE),
    )
    assert result.verdict == "selected"
    assert result.nodes == ("tests/test_alpha.py::test_three", dyn, USER_NODE)


def test_a_test_file_with_a_hyphen_hops_to_its_dynamic_importer(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/test_support-lib.py": (
                "def helper():\n    return 1\n\n\ndef test_lib():\n    assert helper()\n"
            ),
            "tests/test_user.py": (
                "import importlib\n\n"
                'LIB = importlib.import_module("tests.test_support-lib")\n\n\n'
                "def test_user():\n    assert LIB.helper()\n"
            ),
        },
    )
    (repo / "tests" / "test_support-lib.py").write_text(
        "def helper():\n    return 2\n\n\ndef test_lib():\n    assert helper()\n",
        encoding="utf-8",
    )
    lib = "tests/test_support-lib.py::test_lib"
    contexts = {**USER_CONTEXTS, "tests.test_support-lib.test_lib": ("src/probos/beta.py",)}
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, lib, USER_NODE),
    )
    assert result.verdict == "selected"
    assert result.nodes == ("tests/test_alpha.py::test_three", lib, USER_NODE)


def test_a_conftest_importer_selects_every_test_under_its_directory(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/sub/conftest.py": "from probos.alpha import VALUE\n",
            "tests/sub/test_sub.py": "def test_sub():\n    pass\n",
        },
    )
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 3\n", encoding="utf-8")
    contexts = {**BASE_CONTEXTS, "tests.sub.test_sub.test_sub": ("src/probos/beta.py",)}
    sub = "tests/sub/test_sub.py::test_sub"
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, sub),
    )
    assert result.verdict == "selected"
    assert result.nodes == (
        sub,
        "tests/test_alpha.py::test_one",
        "tests/test_alpha.py::test_three",
    )


@pytest.mark.parametrize(
    "importer",
    [
        pytest.param("scripts/tool.py", id="a-script"),
        pytest.param("tests/fixtures/worker.py", id="a-helper-nothing-imports"),
        pytest.param("src/probos/unmapped.py", id="an-unmeasured-module"),
    ],
)
def test_an_importer_that_cannot_be_related_fails_broad(
    selector: ModuleType, tmp_path: Path, importer: str
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(repo, {importer: "from probos.alpha import VALUE\n"})
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 7\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert (
        "unknown-module: src/probos/alpha.py needs one hop of importers, and 1 "
        f"cannot be related to tests, first={importer}"
    ) in result.details


def test_helpers_that_only_import_each_other_fail_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/fixtures/worker_a.py": (
                "from probos.alpha import VALUE\nimport tests.fixtures.worker_b\n"
            ),
            "tests/fixtures/worker_b.py": "import tests.fixtures.worker_a\n",
        },
    )
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 14\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert (
        "unknown-module: src/probos/alpha.py needs one hop of importers, and 2 "
        "cannot be related to tests, first=tests/fixtures/worker_a.py"
    ) in result.details


def test_a_helper_chain_that_reaches_a_test_file_is_related(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/fixtures/worker_a.py": "from probos.alpha import VALUE\n",
            "tests/fixtures/worker_b.py": "import tests.fixtures.worker_a\n",
            "tests/test_user.py": (
                "import tests.fixtures.worker_b\n\n\ndef test_user():\n    pass\n"
            ),
        },
    )
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 16\n", encoding="utf-8")
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=USER_CONTEXTS),
        full_nodes=(*FULL_NODES, USER_NODE),
    )
    assert result.verdict == "selected"
    assert result.reasons == ()
    assert USER_NODE in result.nodes


def test_a_file_that_cannot_be_parsed_makes_the_importers_unknown(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(repo, {"scripts/broken.py": "def (\n"})
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 8\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert (
        "unknown-module: 1 tracked .py file(s) cannot be read, parsed or resolved "
        "and may import src/probos/alpha.py, first=scripts/broken.py"
    ) in result.details


def test_the_import_graph_follows_every_import_form(selector: ModuleType) -> None:
    graph = selector.import_graph(
        {
            "src/probos/__init__.py": "",
            "src/probos/alpha.py": "VALUE = 1\n",
            "src/probos/pkg/__init__.py": "from . import inner\n",
            "src/probos/pkg/inner.py": "from ..alpha import VALUE\n",
            "tests/test_dynamic.py": (
                "import importlib\n\nMOD = importlib.import_module('probos.alpha')\n"
            ),
            "tests/test_plain.py": "import probos.pkg.inner\n",
            "tests/test_from.py": "from probos import alpha\n",
            "tests/test_prose.py": "TEXT = 'import probos.alpha'\n",
            "tests/sub/test_beyond.py": "from ...probos.alpha import VALUE\n",
            "scripts/broken.py": "def (\n",
        }
    )
    assert graph.importers["src/probos/alpha.py"] == (
        "src/probos/pkg/inner.py",
        "tests/test_dynamic.py",
        "tests/test_from.py",
    )
    assert graph.importers["src/probos/pkg/inner.py"] == (
        "src/probos/pkg/__init__.py",
        "tests/test_plain.py",
    )
    assert graph.importers["src/probos/pkg/__init__.py"] == ("tests/test_plain.py",)
    assert graph.importers["src/probos/__init__.py"] == (
        "src/probos/pkg/__init__.py",
        "src/probos/pkg/inner.py",
        "tests/test_dynamic.py",
        "tests/test_from.py",
        "tests/test_plain.py",
    )
    assert graph.unreadable == ("scripts/broken.py",)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            "import importlib\n\nMOD = importlib.import_module(name='probos.alpha')\n",
            id="keyword-name",
        ),
        pytest.param(
            "import importlib\n\nMOD = importlib.import_module('.alpha', package='probos')\n",
            id="relative-with-package",
        ),
        pytest.param("MOD = __import__('probos', fromlist=['alpha'])\n", id="dunder-fromlist"),
        pytest.param(
            "MOD = __import__('probos.alpha', None, None, (), 0)\n", id="dunder-level-zero"
        ),
    ],
)
def test_the_import_graph_resolves_constant_dynamic_imports(
    selector: ModuleType, source: str
) -> None:
    graph = selector.import_graph(
        {"src/probos/alpha.py": "VALUE = 1\n", "tests/test_dynamic.py": source}
    )
    assert graph.importers.get("src/probos/alpha.py", ()) == ("tests/test_dynamic.py",)
    assert graph.unreadable == ()


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            "import importlib\n\nMOD = importlib.import_module('.alpha', package=__package__)\n",
            id="relative-computed-package",
        ),
        pytest.param(
            "MOD = __import__('alpha', globals(), None, (), 1)\n", id="dunder-level-one"
        ),
        pytest.param(
            "NAMES = ['alpha']\nMOD = __import__('probos', fromlist=NAMES)\n",
            id="dunder-computed-fromlist",
        ),
        pytest.param(
            "import importlib\n\nOPTIONS = {}\n"
            "MOD = importlib.import_module('probos.alpha', **OPTIONS)\n",
            id="unpacked-keywords",
        ),
        pytest.param(
            "ARGS = ()\nMOD = __import__('probos.alpha', *ARGS)\n", id="unpacked-arguments"
        ),
    ],
)
def test_an_unresolvable_constant_dynamic_import_is_doubt(
    selector: ModuleType, source: str
) -> None:
    graph = selector.import_graph(
        {"src/probos/alpha.py": "VALUE = 1\n", "tests/test_dynamic.py": source}
    )
    assert graph.unreadable == ("tests/test_dynamic.py",)


def test_a_computed_dynamic_import_name_is_not_followed(selector: ModuleType) -> None:
    """A computed name is the documented blind spot (the contract's section 16):
    as doubt it would make every real hop full, through tests/conftest.py."""
    graph = selector.import_graph(
        {
            "src/probos/alpha.py": "VALUE = 1\n",
            "tests/test_dynamic.py": (
                "import importlib\n\n\ndef load(name):\n"
                "    return importlib.import_module(name)\n"
            ),
        }
    )
    assert "src/probos/alpha.py" not in graph.importers
    assert graph.unreadable == ()


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            "from importlib import import_module as load\n\nMOD = load('probos.alpha')\n",
            id="module-level-alias",
        ),
        pytest.param(
            "from builtins import __import__ as load\n\nMOD = load('probos.alpha')\n",
            id="builtins-import-alias",
        ),
        pytest.param(
            "import builtins\n\nMOD = builtins.__import__('probos.alpha')\n",
            id="builtins-attribute",
        ),
        pytest.param(
            "import importlib\n\nMOD = importlib.__import__('probos.alpha')\n",
            id="importlib-dunder",
        ),
        pytest.param(
            "import importlib\n\nload = importlib.import_module\nMOD = load('probos.alpha')\n",
            id="assignment-alias",
        ),
        pytest.param(
            "import importlib\nfrom typing import Callable\n\n"
            "load: Callable[..., object] = importlib.import_module\n"
            "MOD = load('probos.alpha')\n",
            id="annotated-alias",
        ),
        pytest.param(
            "import importlib\n\nif (load := importlib.import_module):\n"
            "    MOD = load('probos.alpha')\n",
            id="walrus-alias",
        ),
        pytest.param(
            "import importlib\n\n\ndef setup():\n    global module\n"
            "    module = importlib\n\n\nsetup()\nload = module.import_module\n"
            "MOD = load('probos.alpha')\n",
            id="chained-alias",
        ),
    ],
)
def test_the_import_graph_recognises_every_loader_spelling(
    selector: ModuleType, source: str
) -> None:
    """The closed list of the contract's section 2: three spellings of the
    builtin loader, and every binding form, followed to a fixpoint."""
    graph = selector.import_graph(
        {"src/probos/alpha.py": "VALUE = 1\n", "tests/test_dynamic.py": source}
    )
    assert graph.importers.get("src/probos/alpha.py", ()) == ("tests/test_dynamic.py",)
    assert graph.unreadable == ()


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            "from importlib import import_module as load\n\nMOD = load('probos.alpha')\n"
            "\n\ndef unused():\n    from math import floor as load\n    return load(1.5)\n",
            id="module-loader-function-other",
        ),
        pytest.param(
            "from math import floor as load\n\nVALUE = load(1.5)\n\n\ndef read():\n"
            "    from importlib import import_module as load\n"
            "    return load('probos.alpha')\n",
            id="function-loader-module-other",
        ),
        pytest.param(
            "MOD = __import__('probos.alpha')\n\n\ndef unused():\n"
            "    from math import floor as __import__\n    return __import__(1.5)\n",
            id="builtin-shadowed-in-a-function",
        ),
    ],
)
def test_a_binding_in_another_scope_does_not_hide_a_loader(
    selector: ModuleType, source: str
) -> None:
    graph = selector.import_graph(
        {"src/probos/alpha.py": "VALUE = 1\n", "tests/test_dynamic.py": source}
    )
    assert graph.importers.get("src/probos/alpha.py", ()) == ("tests/test_dynamic.py",)
    assert graph.unreadable == ()


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from probos.pkg import *\n", id="static-absolute"),
        pytest.param("from . import *\n", id="static-relative"),
        pytest.param("from ... import *\n", id="relative-above-the-top"),
        pytest.param("MOD = __import__('probos.pkg', fromlist=['*'])\n", id="dynamic-wildcard"),
        pytest.param(
            "MOD = __import__('probos.pkg', fromlist=['helper', '*'])\n",
            id="dynamic-wildcard-with-names",
        ),
        pytest.param(
            "from importlib import *\n\nMOD = import_module('probos.alpha')\n",
            id="star-from-importlib",
        ),
    ],
)
def test_a_wildcard_import_makes_its_file_doubt(selector: ModuleType, source: str) -> None:
    """A wildcard loads what the target's ``__all__`` names, which may be a
    deeper module, or nothing more when the target is not a package (the
    contract's section 14, PY-2 and PY-4): the file may import anything."""
    graph = selector.import_graph(
        {
            "src/probos/__init__.py": "",
            "src/probos/alpha.py": "VALUE = 1\n",
            "src/probos/pkg/__init__.py": "__all__ = ['helper']\n",
            "src/probos/pkg/helper.py": "VALUE = 2\n",
            "tests/test_star.py": source,
        }
    )
    assert graph.unreadable == ("tests/test_star.py",)


def test_a_wildcard_importer_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    """A wildcard is doubt through ``select`` too: the hop of a changed
    helper cannot be bounded, so the run is full (round 3, R3-F1, R3-F2)."""
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/fixtures/__init__.py": "__all__ = ['helper']\n",
            "tests/fixtures/helper.py": "HELP = 1\n",
            "tests/test_user.py": (
                "from tests.fixtures.helper import HELP\n\n\n"
                "def test_user():\n    assert HELP\n"
            ),
            "tests/test_dyn.py": (
                "from tests.fixtures import *\n\n\ndef test_dyn():\n    assert helper.HELP\n"
            ),
        },
    )
    (repo / "tests" / "fixtures" / "helper.py").write_text("HELP = 2\n", encoding="utf-8")
    dyn = "tests/test_dyn.py::test_dyn"
    contexts = {**USER_CONTEXTS, "tests.test_dyn.test_dyn": ("src/probos/beta.py",)}
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, dyn, USER_NODE),
    )
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert (
        "unknown-module: 1 tracked .py file(s) cannot be read, parsed or resolved "
        "and may import tests/fixtures/helper.py, first=tests/test_dyn.py"
    ) in result.details


@pytest.mark.parametrize(
    ("extra", "ambiguous", "kept"),
    [
        pytest.param(
            {"src/probos/plain.py": "child = 1\n"},
            ("src/probos/plain/child.py",),
            ("src/probos/plain.py",),
            id="module-beside-directory",
        ),
        pytest.param(
            {"src/probos/plain.py": "child = 1\n", "src/probos/plain/__init__.py": ""},
            (
                "src/probos/plain.py",
                "src/probos/plain/__init__.py",
                "src/probos/plain/child.py",
            ),
            (),
            id="module-beside-package",
        ),
        pytest.param(
            {"src/probos/plain/__init__.py": ""},
            (),
            ("src/probos/plain/__init__.py", "src/probos/plain/child.py"),
            id="package-alone",
        ),
    ],
)
def test_a_name_the_graph_cannot_place_is_no_target(
    selector: ModuleType,
    extra: dict[str, str],
    ambiguous: tuple[str, ...],
    kept: tuple[str, ...],
) -> None:
    """Beside a directory, ``plain.py`` is a module and ``child`` its
    attribute, so ``plain/child.py`` is not loaded (PY-3, PY-13); beside a
    package, the package is loaded, not ``plain.py``, and ``plain/child.py``
    loads as its submodule (PY-5, PY-16). The graph does not decide either:
    an ambiguous name is no target, and its files are listed in
    ``ambiguous``. A package alone is not ambiguous (the control)."""
    graph = selector.import_graph(
        {
            "src/probos/__init__.py": "",
            "src/probos/plain/child.py": "VALUE = 1\n",
            **extra,
            "tests/test_plain.py": "from probos.plain import child\n",
        }
    )
    for target in ambiguous:
        assert target not in graph.importers
    for target in kept:
        assert graph.importers[target] == ("tests/test_plain.py",)
    assert graph.unreadable == ()
    assert graph.ambiguous == ambiguous


def test_a_change_to_a_file_under_a_same_named_module_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    """``tests/fixtures/plain.py`` is not a package, so its importer loads no
    ``plain/child.py`` (PY-3, PY-13). The child's name is ambiguous, so the
    run is full by doubt, the ambiguous detail, not by the invariant (round
    3, R3-F1's static twin; round 4 brake)."""
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/fixtures/plain.py": "child = 1\n",
            "tests/fixtures/plain/child.py": "VALUE = 1\n",
            "tests/test_plain.py": (
                "from tests.fixtures.plain import child\n\n\n"
                "def test_plain():\n    assert child\n"
            ),
        },
    )
    (repo / "tests" / "fixtures" / "plain" / "child.py").write_text(
        "VALUE = 2\n", encoding="utf-8"
    )
    plain = "tests/test_plain.py::test_plain"
    contexts = {**BASE_CONTEXTS, "tests.test_plain.test_plain": ("src/probos/beta.py",)}
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, plain),
    )
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert (
        "unknown-module: 1 tracked .py file(s) have an ambiguous dotted name "
        "(two files share it, or a proper prefix of it names a file that is not "
        "an __init__.py), so every hop is doubt, including "
        "tests/fixtures/plain/child.py, first=tests/fixtures/plain/child.py"
    ) in result.details


def test_a_measured_file_under_an_ambiguous_name_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    """``plain/child.py`` beside ``plain.py`` and ``plain/__init__.py``: the
    package wins, so ``from probos.plain.child import VALUE`` loads the child
    (PY-5, PY-16), and ``test_constant`` depends on it. The child's map
    context is evidence, but not all of it: while any tracked file is
    ambiguous every hop is doubt, so the run is full (round 4, R4-F1, the
    reviewer's scenario)."""
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "src/probos/__init__.py": "",
            "src/probos/plain.py": "WHO = 'file'\n",
            "src/probos/plain/__init__.py": "",
            "src/probos/plain/child.py": "VALUE = 1\n",
            "tests/test_plainfn.py": "def test_fn():\n    pass\n",
            "tests/test_plain.py": (
                "from probos.plain.child import VALUE\n\n\n"
                "def test_constant():\n    assert VALUE == 1\n"
            ),
        },
    )
    (repo / "src" / "probos" / "plain" / "child.py").write_text(
        "VALUE = 2\n", encoding="utf-8"
    )
    contexts = {
        **BASE_CONTEXTS,
        "tests.test_plainfn.test_fn": ("src/probos/plain/child.py",),
        "tests.test_plain.test_constant": ("src/probos/beta.py",),
    }
    measured = (
        "src/probos/alpha.py",
        "src/probos/beta.py",
        "src/probos/movable.py",
        "src/probos/runtime.py",
        "src/probos/plain/child.py",
    )
    full = (
        *FULL_NODES,
        "tests/test_plainfn.py::test_fn",
        "tests/test_plain.py::test_constant",
    )
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts, measured_files=measured),
        full_nodes=full,
    )
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert result.nodes == tuple(sorted(full))
    assert (
        "unknown-module: 3 tracked .py file(s) have an ambiguous dotted name "
        "(two files share it, or a proper prefix of it names a file that is not "
        "an __init__.py), so every hop is doubt, including "
        "src/probos/plain/child.py, first=src/probos/plain.py"
    ) in result.details


def test_an_ambiguous_name_elsewhere_makes_every_hop_doubt(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The doubt is global: an ambiguous name anywhere in the tree (here
    ``tests/fixtures/plain/child.py`` under the module file
    ``tests/fixtures/plain.py``) makes the hop of an unrelated, unambiguous
    measured module full (round 4 brake; blind spot 12 closed). Without the
    two fixture files the same edit reads ``selected``
    (``test_an_edit_to_a_measured_module_hops_to_the_test_files_that_import_it``
    ``[constant]``)."""
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "src/probos/alpha.py": ALPHA_WITH_BODY,
            "tests/test_user.py": USER_TEST,
            "tests/fixtures/plain.py": "child = 1\n",
            "tests/fixtures/plain/child.py": "VALUE = 1\n",
        },
    )
    (repo / "src" / "probos" / "alpha.py").write_text(
        "VALUE = 2\n\n\ndef value():\n    return VALUE\n\n\n"
        "def other():\n    return VALUE\n\n\nSNAPSHOT = value()\n",
        encoding="utf-8",
    )
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=USER_CONTEXTS),
        full_nodes=(*FULL_NODES, USER_NODE),
    )
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert (
        "unknown-module: 1 tracked .py file(s) have an ambiguous dotted name "
        "(two files share it, or a proper prefix of it names a file that is not "
        "an __init__.py), so every hop is doubt, including src/probos/alpha.py, "
        "first=tests/fixtures/plain/child.py"
    ) in result.details


@pytest.mark.parametrize(
    "importer",
    [
        pytest.param(
            "from builtins import __import__ as load\n\n"
            "MOD = load('tests.fixtures.helper', fromlist=['HELP'])\n\n\n"
            "def test_dyn():\n    assert MOD.HELP\n",
            id="builtin-loader-alias",
        ),
        pytest.param(
            "from importlib import import_module as load\n\n"
            "MOD = load('tests.fixtures.helper')\n\n\n"
            "def unused():\n    from math import floor as load\n    return load(1.5)\n\n\n"
            "def test_dyn():\n    assert MOD.HELP\n",
            id="scope-local-alias",
        ),
    ],
)
def test_a_loader_alias_importer_is_selected(
    selector: ModuleType, tmp_path: Path, importer: str
) -> None:
    """Round 2's two loader gaps, through ``select``: each importer is
    selected. (Round 2's wildcard case is now doubt: the wildcard select
    test above.)"""
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo,
        {
            "tests/fixtures/__init__.py": "",
            "tests/fixtures/helper.py": "HELP = 1\n",
            "tests/test_user.py": (
                "from tests.fixtures.helper import HELP\n\n\n"
                "def test_user():\n    assert HELP\n"
            ),
            "tests/test_dyn.py": importer,
        },
    )
    (repo / "tests" / "fixtures" / "helper.py").write_text("HELP = 2\n", encoding="utf-8")
    dyn = "tests/test_dyn.py::test_dyn"
    contexts = {**USER_CONTEXTS, "tests.test_dyn.test_dyn": ("src/probos/beta.py",)}
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, dyn, USER_NODE),
    )
    assert result.verdict == "selected"
    assert result.nodes == ("tests/test_alpha.py::test_three", dyn, USER_NODE)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            "import functools\nimport importlib\n\n"
            "MOD = functools.partial(importlib.import_module, 'probos.alpha')()\n",
            id="partial",
        ),
        pytest.param(
            "import importlib\n\nMODS = list(map(importlib.import_module, ['probos.alpha']))\n",
            id="map",
        ),
        pytest.param(
            "import importlib\n\nMOD = getattr(importlib, 'import_module')('probos.alpha')\n",
            id="getattr",
        ),
        pytest.param(
            "import builtins\n\nreal_import = builtins.__import__\n\n\n"
            "def fake(name, *args, **kwargs):\n    return real_import(name, *args, **kwargs)\n",
            id="save-and-wrap",
        ),
    ],
)
def test_a_loader_reference_that_is_not_a_call_head_is_not_followed(
    selector: ModuleType, source: str
) -> None:
    """The contract's blind spot 8: no edge and no doubt. ``save-and-wrap`` is
    the shape of the tree's five such references; as doubt they would make
    every real hop full."""
    graph = selector.import_graph(
        {"src/probos/alpha.py": "VALUE = 1\n", "tests/test_dynamic.py": source}
    )
    assert "src/probos/alpha.py" not in graph.importers
    assert graph.unreadable == ()


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("src/probos/alpha.py", "probos.alpha"),
        ("src/probos/pkg/__init__.py", "probos.pkg"),
        ("tests/fixtures/helper.py", "tests.fixtures.helper"),
        ("tests/ablation/sigma-x.py", "tests.ablation.sigma-x"),
        ("tests/test_group.test_nested.py", None),
        ("README.md", None),
    ],
)
def test_module_name_is_the_name_python_imports(
    selector: ModuleType, path: str, name: str | None
) -> None:
    assert selector.module_name(path) == name


def test_a_test_added_since_the_capture_is_selected_not_unaccounted(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    _commit_main(repo, {"tests/test_new.py": "def test_new():\n    pass\n"})
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 9\n", encoding="utf-8")
    new = "tests/test_new.py::test_new"
    result = _select(
        selector, repo, _map(selector, repo, head), full_nodes=(*FULL_NODES, new)
    )
    assert result.verdict == "selected"
    assert result.reasons == ()
    assert new in result.nodes


def test_contexts_of_a_test_file_deleted_since_the_capture_are_dropped(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(repo, {"tests/test_gone.py": "def test_vanished():\n    pass\n"})
    _commit_main(repo, {"tests/test_gone.py": None})
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 10\n", encoding="utf-8")
    contexts = {**BASE_CONTEXTS, "tests.test_gone.test_vanished": ("src/probos/alpha.py",)}
    result = _select(selector, repo, _map(selector, repo, head, contexts=contexts))
    assert result.verdict == "selected"
    assert "uncontexted-test" not in result.reasons


def test_a_context_another_test_file_may_own_is_not_dropped(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    _commit_main(repo, {"tests/test_group.py": "def test_group():\n    pass\n"})
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 15\n", encoding="utf-8")
    group = "tests/test_group.py::test_group"
    kept = "tests/test_group.test_nested.py::test_kept"
    contexts = {
        **BASE_CONTEXTS,
        "tests.test_group.test_nested.test_kept": ("src/probos/beta.py",),
        "tests.test_group.test_nested.test_optional": ("src/probos/beta.py",),
    }
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, group, kept),
    )
    assert result.verdict == "fail-broad"
    assert result.reasons == ("uncontexted-test",)
    assert (
        "uncontexted-test: 1 map context(s) resolve to no collected node, "
        "first=tests.test_group.test_nested.test_optional"
    ) in result.details


@pytest.mark.parametrize(
    ("context", "owner"),
    [
        pytest.param("tests.test_a.test_x", "tests/test_a.py", id="one-owner"),
        pytest.param("tests.test_a.test_nested.test_x", None, id="two-owners"),
        pytest.param("tests.test_b.test_x", None, id="no-owner"),
    ],
)
def test_context_owner(selector: ModuleType, context: str, owner: str | None) -> None:
    files = ("tests/test_a.py", "tests/test_a.test_nested.py")
    assert selector.context_owner(context, files) == owner


@pytest.mark.parametrize(("limit", "stale"), [(1, True), (2, False)])
def test_the_drift_limit(
    selector: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    limit: int,
    stale: bool,
) -> None:
    repo, head = _make_repo(tmp_path)
    _commit_main(
        repo,
        {
            "tests/test_new_a.py": "def test_a():\n    pass\n",
            "tests/test_new_b.py": "def test_b():\n    pass\n",
        },
    )
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 11\n", encoding="utf-8")
    monkeypatch.setattr(selector, "DRIFT_LIMIT", limit)
    nodes = ("tests/test_new_a.py::test_a", "tests/test_new_b.py::test_b")
    result = _select(
        selector, repo, _map(selector, repo, head), full_nodes=(*FULL_NODES, *nodes)
    )
    if stale:
        assert result.reasons == ("map-stale",)
        assert (
            f"map-stale: 2 test files changed since the map's base {head}, more "
            "than 1; first=tests/test_new_a.py"
        ) in result.details
    else:
        assert result.verdict == "selected"
        assert set(nodes) <= set(result.nodes)


def test_an_unreadable_drift_listing_is_map_stale(
    selector: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 12\n", encoding="utf-8")
    monkeypatch.setattr(
        selector,
        "drift_test_files",
        lambda repo_root, map_base: ((), "git diff boom failed: refused"),
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.reasons == ("map-stale",)
    assert "map-stale: git diff boom failed: refused" in result.details


def test_drift_test_files_reports_a_failed_listing(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    missing = "0" * 40
    files, error = selector.drift_test_files(repo, missing)
    assert files == ()
    assert error.startswith(f"git diff {missing} failed: ")


def test_the_smoke_set_joins_every_selected_run(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 13\n", encoding="utf-8")
    first = selector.SMOKE_TEST_FILES[0]
    smoke = f"{first}::test_smoke"
    context = f"{first[: -len('.py')].replace('/', '.')}.test_smoke"
    contexts = {**BASE_CONTEXTS, context: ("src/probos/beta.py",)}
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, contexts=contexts),
        full_nodes=(*FULL_NODES, smoke),
    )
    assert result.verdict == "selected"
    assert smoke in result.nodes


def test_the_smoke_set_is_small_and_names_existing_test_files(
    selector: ModuleType,
) -> None:
    files = selector.SMOKE_TEST_FILES
    assert 1 <= len(files) <= 10
    assert list(files) == sorted(set(files))
    for name in files:
        assert selector.is_test_file(name), name
        assert (REPO_ROOT / name).is_file(), name


# ---------------------------------------------------------------------------
# Non-firing tests -- one per rule ID, on a discriminating benign input
# ---------------------------------------------------------------------------


def test_benign_change_selects_rather_than_failing_broad(benign) -> None:
    _, _, result = benign
    assert result.verdict == "selected"
    assert result.reasons == ()
    assert len(result.nodes) < len(result.full_nodes)


def test_map_missing_absent_when_a_map_is_present(benign) -> None:
    assert "map-missing" not in benign[2].reasons


def test_map_schema_absent_when_versions_match(benign) -> None:
    assert "map-schema" not in benign[2].reasons


def test_map_base_unknown_absent_when_base_exists(benign) -> None:
    assert "map-base-unknown" not in benign[2].reasons


def test_map_not_ancestor_absent_when_base_is_an_ancestor(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The base is a real ancestor two commits back, not merely HEAD itself."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 5\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _commit(repo, "advance")
    result = _select(selector, repo, _map(selector, repo, head))
    assert "map-not-ancestor" not in result.reasons


def test_map_tree_mismatch_absent_when_declared_tree_matches(benign) -> None:
    assert "map-tree-mismatch" not in benign[2].reasons


def test_change_deleted_absent_for_a_modification(benign) -> None:
    _, _, result = benign
    assert "change-deleted" not in result.reasons
    assert [entry.status for entry in result.changed] == ["M"]


def test_change_renamed_absent_for_a_modification(benign) -> None:
    assert "change-renamed" not in benign[2].reasons


def test_blast_radius_absent_for_an_ordinary_module(benign) -> None:
    _, _, result = benign
    assert "blast-radius" not in result.reasons
    assert result.changed_paths == ("src/probos/alpha.py",)


def test_unknown_module_absent_when_the_module_is_measured(benign) -> None:
    assert "unknown-module" not in benign[2].reasons


def test_a_changed_data_file_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Coverage sees executed lines, not files opened.

    A changed YAML that tests read produces no context anywhere, so the
    pre-widening behaviour was a ``selected`` verdict with zero nodes -- the
    worst shape this tool can emit. Measured on the live tree during the build:
    three doc-only edits selected 0 of 26,340 nodes.
    """
    repo, head = _make_repo(tmp_path)
    (repo / "config").mkdir()
    (repo / "config" / "system.yaml").write_text("value: 1\n", encoding="utf-8")
    _git(repo, "add", "config/system.yaml")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    # AD-1391: config/ is in the always-full tier (S1a), and a non-.py path goes
    # through rule 3, not unknown-module (S1b). Rule 3 skips a path the
    # always-full tier already sends to the full suite.
    assert "blast-radius: config/system.yaml matches config/*" in result.details
    assert "unknown-module" not in result.reasons
    assert "data-unmapped" not in result.reasons


def test_a_changed_markdown_file_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    """AD-1391 S1b: no test opens or names it, and a v1 map has no
    open-tracking evidence, so it is ``data-unmapped``, never neutral."""
    repo, head = _make_repo(tmp_path)
    (repo / "README.md").write_text("# docs\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-unmapped",)


def test_an_empty_selection_for_a_real_change_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    """A change that resolves to no test is not a fast run; it is a miss."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "movable.py").write_text("X = 2\n", encoding="utf-8")
    # movable.py is measured but carries no context, and the map's uncontexted
    # census is empty here, so nothing at all resolves.
    result = _select(
        selector,
        repo,
        _map(selector, repo, head, uncontexted_tests=()),
        full_nodes=("tests/test_alpha.py::test_one", "tests/test_alpha.py::test_two"),
    )
    assert result.verdict == "fail-broad"
    assert "unknown-module" in result.reasons
    assert any("resolved to zero tests" in detail for detail in result.details)
    assert result.nodes == result.full_nodes


def test_a_changed_test_file_alone_does_not_fire_unknown_module(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Editing a test is the commonest change; its own nodes are selectable."""
    repo, head = _make_repo(tmp_path)
    (repo / "tests" / "test_alpha.py").write_text(
        "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n\n\n"
        "def test_three():\n    assert 1\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert "unknown-module" not in result.reasons
    assert result.verdict == "selected"


def test_dynamic_import_absent_for_a_constant_argument(
    selector: ModuleType, tmp_path: Path
) -> None:
    """A literal module name is a static edge the map already sees."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        "import importlib\n\n\ndef load():\n"
        "    return importlib.import_module('probos.beta')\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert "dynamic-import" not in result.reasons
    assert result.verdict == "selected"


@pytest.mark.parametrize(
    "source",
    [
        "import importlib as il\n\n\ndef load(n):\n    return il.import_module(n)\n",
        "from importlib import import_module\n\n\ndef load(n):\n"
        "    return import_module(n)\n",
        "from importlib import import_module as _load\n\n\ndef load(n):\n"
        "    return _load(n)\n",
        "def load(n):\n    return __import__(n)\n",
    ],
    ids=["module-alias", "from-import", "from-import-alias", "builtin"],
)
def test_dynamic_import_sees_ordinary_import_styles(
    selector: ModuleType, tmp_path: Path, source: str
) -> None:
    """An attribute-only matcher is walked straight through by normal style.

    ``from importlib import import_module`` renders a bare name with no
    attribute node at all; adversarial review found exactly this class in
    AD-1270b slice 2, so each form is proven rather than assumed.
    """
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(source, encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "dynamic-import" in result.reasons


def test_dynamic_import_ignores_a_matching_name_in_a_comment_or_docstring(
    selector: ModuleType, tmp_path: Path
) -> None:
    """AST only: a dotted path in prose must not read as behaviour."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        '"""Never call importlib.import_module(name) here."""\n'
        "# importlib.import_module(name)\n"
        "TEXT = 'importlib.import_module(name)'\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert "dynamic-import" not in result.reasons
    assert result.verdict == "selected"


def test_an_unparseable_changed_file_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("def (\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "dynamic-import" in result.reasons


def test_uncontexted_test_absent_when_every_node_is_accounted_for(benign) -> None:
    assert "uncontexted-test" not in benign[2].reasons


def test_selector_self_change_absent_for_an_ordinary_path(benign) -> None:
    assert "selector-self-change" not in benign[2].reasons


# ---------------------------------------------------------------------------
# Completeness
# ---------------------------------------------------------------------------


def test_every_fail_broad_rule_has_a_firing_test(selector: ModuleType) -> None:
    """Adding a rule without a firing test fails the suite here."""
    module = sys.modules[__name__]
    assert set(selector.FAIL_BROAD_RULES) == set(FIRING_TESTS)
    assert len(selector.FAIL_BROAD_RULES) == len(set(selector.FAIL_BROAD_RULES))
    missing = [
        name for name in FIRING_TESTS.values() if not callable(getattr(module, name, None))
    ]
    assert missing == [], f"firing tests named but not defined: {missing}"


def test_fail_broad_rules_is_the_only_source_of_reason_ids(
    selector: ModuleType, tmp_path: Path
) -> None:
    """No run may emit a reason outside the declared set."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "runtime.py").write_text("BOOT = 3\n", encoding="utf-8")
    (repo / "src" / "probos" / "beta.py").unlink()
    result = _select(selector, repo, _map(selector, repo, head, base_tree="2" * 40))
    assert result.reasons
    assert set(result.reasons) <= set(selector.FAIL_BROAD_RULES)


# ---------------------------------------------------------------------------
# Context <-> node-ID translation
# ---------------------------------------------------------------------------


def test_context_for_a_module_level_test(selector: ModuleType) -> None:
    assert (
        selector.context_for_node("tests/test_alpha.py::test_one")
        == "tests.test_alpha.test_one"
    )


def test_context_for_a_class_method(selector: ModuleType) -> None:
    assert (
        selector.context_for_node(
            "tests/test_builder_agent.py::TestAct::test_act_parses_file_blocks"
        )
        == "tests.test_builder_agent.TestAct.test_act_parses_file_blocks"
    )


def test_context_strips_the_parametrisation_suffix(selector: ModuleType) -> None:
    assert (
        selector.context_for_node("tests/test_alpha.py::test_one[case-2]")
        == "tests.test_alpha.test_one"
    )


def test_parametrised_nodes_fan_out_from_one_context(selector: ModuleType) -> None:
    """One context selects every parameterisation -- conservative, not precise."""
    index = selector.build_context_index(
        [
            "tests/test_alpha.py::test_one[a]",
            "tests/test_alpha.py::test_one[b]",
            "tests/test_alpha.py::test_one[c]",
            "tests/test_alpha.py::test_two",
        ]
    )
    assert len(index["tests.test_alpha.test_one"]) == 3
    assert index["tests.test_alpha.test_two"] == ("tests/test_alpha.py::test_two",)


def test_a_node_without_a_separator_has_no_context(selector: ModuleType) -> None:
    assert selector.context_for_node("tests/test_alpha.py") is None
    assert selector.context_for_node("not-a-node") is None


def test_an_unresolvable_map_context_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    """A context that resolves to no collected node is never silently dropped."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 4\n", encoding="utf-8")
    contexts = {
        "tests.test_alpha.test_one": ("src/probos/alpha.py",),
        "tests.test_alpha.test_two": ("src/probos/beta.py",),
        "tests.test_gone.test_vanished": ("src/probos/alpha.py",),
    }
    result = _select(selector, repo, _map(selector, repo, head, contexts=contexts))
    assert result.verdict == "fail-broad"
    assert "uncontexted-test" in result.reasons
    assert any("resolve to no collected node" in detail for detail in result.details)


@pytest.mark.skipif(
    not list(LIVE_GATE_DIR.glob("*.collection.json")),
    reason="no shipped gate collection artifact on this machine",
)
def test_translation_resolves_every_live_collected_node(selector: ModuleType) -> None:
    """Risk 3: translations rot. Assert the rate against the live collection."""
    artifact = sorted(LIVE_GATE_DIR.glob("*.collection.json"))[-1]
    nodes, errors = selector.load_collection(artifact)
    assert errors == []
    assert len(nodes) > 1000
    unresolvable = [node for node in nodes if selector.context_for_node(node) is None]
    assert unresolvable == [], f"{len(unresolvable)} node(s) produced no context"
    index = selector.build_context_index(nodes)
    assert sum(len(found) for found in index.values()) == len(nodes)
    assert any(len(found) > 1 for found in index.values()), "expected fan-out"


# ---------------------------------------------------------------------------
# Seam manifest union
# ---------------------------------------------------------------------------


def _write_seams(directory: Path, entries: list[dict[str, object]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "fixture-manifest.yaml").write_text(
        json.dumps({"schema_version": 1, "seams": entries, "tombstones": []}),
        encoding="utf-8",
    )


def test_fixture_manifest_yields_its_non_null_crossing_tests(
    selector: ModuleType, tmp_path: Path
) -> None:
    _write_seams(
        tmp_path / "seams",
        [
            {"id": "TA-P0-001-a", "crossing_test": "tests/test_alpha.py::test_one"},
            {"id": "TA-P0-002-b", "crossing_test": "tests/test_alpha.py::test_two"},
        ],
    )
    found, errors = selector.seam_crossing_tests(tmp_path / "seams")
    assert errors == ()
    assert found == (
        "tests/test_alpha.py::test_one",
        "tests/test_alpha.py::test_two",
    )


def test_fixture_manifest_ignores_null_and_blank_crossing_tests(
    selector: ModuleType, tmp_path: Path
) -> None:
    _write_seams(
        tmp_path / "seams",
        [
            {"id": "TA-P0-001-a", "crossing_test": None},
            {"id": "TA-P0-002-b", "crossing_test": "   "},
            {"id": "TA-P0-003-c", "crossing_test": "tests/test_alpha.py::test_two"},
        ],
    )
    found, errors = selector.seam_crossing_tests(tmp_path / "seams")
    assert errors == ()
    assert found == ("tests/test_alpha.py::test_two",)


def test_fixture_manifest_reports_a_non_string_crossing_test(
    selector: ModuleType, tmp_path: Path
) -> None:
    _write_seams(tmp_path / "seams", [{"id": "TA-P0-001-a", "crossing_test": 17}])
    found, errors = selector.seam_crossing_tests(tmp_path / "seams")
    assert found == ()
    assert any("crossing_test is not a string" in problem for problem in errors)


def test_seam_crossing_tests_are_unioned_into_a_selection(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The union path, proven with non-null values the live manifest lacks."""
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 7\n", encoding="utf-8")
    seams = repo / "docs" / "development" / "seams"
    without = _select(selector, repo, _map(selector, repo, head), seams_dir=seams)
    assert without.verdict == "selected"
    assert "tests/test_alpha.py::test_two" not in without.nodes

    _write_seams(seams, [{"id": "TA-P0-001-a", "crossing_test": "tests/test_alpha.py::test_two"}])
    with_seam = _select(selector, repo, _map(selector, repo, head), seams_dir=seams)
    assert with_seam.verdict == "selected"
    assert "tests/test_alpha.py::test_two" in with_seam.nodes
    assert set(without.nodes) < set(with_seam.nodes)


def test_a_missing_seams_directory_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 8\n", encoding="utf-8")
    result = _select(
        selector, repo, _map(selector, repo, head), seams_dir=repo / "no-such-dir"
    )
    assert result.verdict == "fail-broad"
    assert "uncontexted-test" in result.reasons


def test_the_live_seam_manifest_contributes_nothing_today(
    selector: ModuleType,
) -> None:
    """AD-1270b slice 3 has not shipped: all 8 crossing_test values are null.

    An empty input looks identical to a rule that works, which is why the union
    above is proven with a fixture rather than with this.
    """
    found, errors = selector.seam_crossing_tests(LIVE_SEAMS_DIR)
    assert errors == ()
    assert found == ()


# ---------------------------------------------------------------------------
# Ledger
# ---------------------------------------------------------------------------


def test_declare_enrollment_writes_the_header_once(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    ledger = tmp_path / "ledger.jsonl"
    written, message = selector.declare_enrollment(ledger, repo_root=repo)
    assert written, message
    records, errors = selector.read_ledger(ledger)
    assert errors == []
    assert len(records) == 1
    assert records[0]["kind"] == "enrollment"
    assert records[0]["target_runs"] == selector.TARGET_RUNS
    assert records[0]["cutoff_utc"]


def test_a_second_declare_enrollment_is_refused(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, _ = _make_repo(tmp_path)
    ledger = tmp_path / "ledger.jsonl"
    assert selector.declare_enrollment(ledger, repo_root=repo)[0]
    before = ledger.read_bytes()
    written, message = selector.declare_enrollment(ledger, repo_root=repo)
    assert not written
    assert "already exists" in message
    assert ledger.read_bytes() == before


def test_verify_append_refuses_truncation(selector: ModuleType) -> None:
    with pytest.raises(RuntimeError, match="shortens the file"):
        selector.verify_append(b'{"a":1}\n{"b":2}\n', b'{"a":1}\n')


def test_verify_append_refuses_a_rewrite_of_existing_bytes(
    selector: ModuleType,
) -> None:
    with pytest.raises(RuntimeError, match="append-only"):
        selector.verify_append(b'{"a":1}\n', b'{"a":2}\n{"b":3}\n')


def test_verify_append_refuses_a_no_op_write(selector: ModuleType) -> None:
    with pytest.raises(RuntimeError, match="added no bytes"):
        selector.verify_append(b'{"a":1}\n', b'{"a":1}\n')


def test_append_refuses_a_ledger_whose_last_line_is_partial(
    selector: ModuleType, tmp_path: Path
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text('{"kind":"enrollment"}\n{"kind":"run"', encoding="utf-8")
    with pytest.raises(RuntimeError, match="partial"):
        selector._append_ledger(ledger, {"kind": "run"})


def test_a_same_tree_retry_is_recorded_but_marked_ineligible(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 3\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"
    assert selector.declare_enrollment(ledger, repo_root=repo)[0]
    result = _select(selector, repo, _map(selector, repo, head))
    collection = tmp_path / "collection.json"
    collection.write_text(json.dumps({"collected_nodeids": list(FULL_NODES)}), "utf-8")

    first, _ = selector.run_shadow(
        repo_root=repo,
        result=result,
        collection_path=collection,
        ledger_path=ledger,
        record_dir=tmp_path / "shadow",
    )
    second, _ = selector.run_shadow(
        repo_root=repo,
        result=result,
        collection_path=collection,
        ledger_path=ledger,
        record_dir=tmp_path / "shadow",
    )
    assert first["eligible"] is True
    assert second["eligible"] is False, "a same-tree retry cannot pad the sample"
    rows = [r for r in selector.read_ledger(ledger)[0] if r["kind"] == "run"]
    assert len(rows) == 2, "the retry is still recorded, and remains visible as cost"
    assert selector.check_ledger(ledger) == []


def test_check_ledger_detects_a_tampered_node_digest(
    selector: ModuleType, tmp_path: Path
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text(
        json.dumps(
            {
                "kind": "enrollment",
                "schema_version": 1,
                "cutoff_utc": "2026-01-01T00:00:00+00:00",
            }
        )
        + "\n"
        + json.dumps(
            {
                "kind": "run",
                "schema_version": 1,
                "recorded_at_utc": "2026-02-01T00:00:00+00:00",
                "tree_fingerprint": "abc",
                "eligible": True,
                "changed_path_count": 1,
                "selected_nodes": ["tests/test_alpha.py::test_one"],
                "selector": {"nodes_sha256": "0" * 64},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    problems = selector.check_ledger(ledger)
    assert any("nodes_sha256 disagrees" in problem for problem in problems)


def test_check_ledger_requires_the_header_first(
    selector: ModuleType, tmp_path: Path
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text(json.dumps({"kind": "run", "schema_version": 1}) + "\n", "utf-8")
    problems = selector.check_ledger(ledger)
    assert any("first record is not the enrollment header" in p for p in problems)


def test_the_ledger_survives_crlf_and_mixed_line_endings(
    selector: ModuleType, tmp_path: Path
) -> None:
    """``core.autocrlf=true`` here and there is no ``.gitattributes``.

    A fresh checkout hands back CRLF while appends are written LF, so the file
    is legitimately mixed. Reading must not depend on which, and an append onto
    CRLF must still satisfy the prefix check.
    """
    repo, _ = _make_repo(tmp_path)
    ledger = tmp_path / "ledger.jsonl"
    assert selector.declare_enrollment(ledger, repo_root=repo)[0]
    ledger.write_bytes(ledger.read_bytes().replace(b"\n", b"\r\n"))
    records, errors = selector.read_ledger(ledger)
    assert errors == []
    assert len(records) == 1 and records[0]["kind"] == "enrollment"

    selector._append_ledger(ledger, {"kind": "run", "schema_version": 1})
    raw = ledger.read_bytes()
    assert b"\r\n" in raw and raw.endswith(b"}\n")
    mixed, errors = selector.read_ledger(ledger)
    assert errors == []
    assert [record["kind"] for record in mixed] == ["enrollment", "run"]


def test_ledger_status_never_claims_the_series_is_complete(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The 20-run series cannot complete in one session; nothing may imply it has."""
    repo, _ = _make_repo(tmp_path)
    ledger = tmp_path / "ledger.jsonl"
    selector.declare_enrollment(ledger, repo_root=repo)
    status = selector.ledger_status(ledger)
    assert status["series_complete"] is False
    assert "NOT complete" in status["series_status"]
    assert status["eligible_count"] < status["target_runs"]


def test_the_live_ledger_is_structurally_sound_and_incomplete(
    selector: ModuleType,
) -> None:
    """Pins the durable invariants, not a transient row count.

    At the AD-1270f slice-1 commit the ledger holds exactly one run row, and
    that is verified by inspection rather than asserted here: hard-coding the
    count would fail the moment the series legitimately accrues its second row,
    which is the whole point of the enrollment.
    """
    records, errors = selector.read_ledger(LIVE_LEDGER)
    assert errors == []
    assert records and records[0]["kind"] == "enrollment"
    assert records[0]["series"] == selector.SERIES_NAME
    assert records[0]["target_runs"] == selector.TARGET_RUNS
    assert selector.check_ledger(LIVE_LEDGER) == []
    status = selector.ledger_status(LIVE_LEDGER)
    assert status["series_complete"] is False
    assert status["eligible_count"] < status["target_runs"]
    assert status["detected_misses"] == 0


# ---------------------------------------------------------------------------
# Balance measurement
# ---------------------------------------------------------------------------


def _write_balance_pair(
    tmp_path: Path,
    *,
    nodes: list[str],
    junit_nodes: list[tuple[str, str, str, float]],
    workers: dict[str, int],
) -> tuple[Path, Path]:
    collection = tmp_path / "collection.json"
    collection.write_text(
        json.dumps({"collected_nodeids": nodes, "worker_execution_counts": workers}),
        encoding="utf-8",
    )
    cases = "".join(
        f'<testcase classname="{classname}" name="{name}" file="{file}" time="{time}"/>'
        for file, classname, name, time in junit_nodes
    )
    junit = tmp_path / "junit.xml"
    junit.write_text(
        f'<?xml version="1.0"?><testsuites><testsuite name="pytest" tests="'
        f'{len(junit_nodes)}">{cases}</testsuite></testsuites>',
        encoding="utf-8",
    )
    return collection, junit


def test_gate_balance_reports_union_equality(
    selector: ModuleType, tmp_path: Path
) -> None:
    collection, junit = _write_balance_pair(
        tmp_path,
        nodes=["tests/test_a.py::test_one", "tests/test_a.py::TestB::test_two"],
        junit_nodes=[
            ("tests/test_a.py", "tests.test_a", "test_one", 0.5),
            ("tests\\test_a.py", "tests.test_a.TestB", "test_two", 1.5),
        ],
        workers={"gw0": 1, "gw1": 1},
    )
    report = selector.gate_balance(collection, junit)
    assert report["errors"] == []
    assert report["union_equal"] is True
    assert report["only_in_collection_count"] == 0
    assert report["only_in_junit_count"] == 0
    assert report["total_duration_seconds"] == 2.0


def test_gate_balance_reports_a_union_mismatch(
    selector: ModuleType, tmp_path: Path
) -> None:
    collection, junit = _write_balance_pair(
        tmp_path,
        nodes=["tests/test_a.py::test_one", "tests/test_a.py::test_missing"],
        junit_nodes=[("tests/test_a.py", "tests.test_a", "test_one", 0.1)],
        workers={"gw0": 2},
    )
    report = selector.gate_balance(collection, junit)
    assert report["union_equal"] is False
    assert report["only_in_collection"] == ["tests/test_a.py::test_missing"]


def test_gate_balance_detects_duplicates(selector: ModuleType, tmp_path: Path) -> None:
    collection, junit = _write_balance_pair(
        tmp_path,
        nodes=["tests/test_a.py::test_one", "tests/test_a.py::test_one"],
        junit_nodes=[
            ("tests/test_a.py", "tests.test_a", "test_one", 0.1),
            ("tests/test_a.py", "tests.test_a", "test_one", 0.2),
        ],
        workers={"gw0": 2},
    )
    report = selector.gate_balance(collection, junit)
    assert report["duplicate_collected_nodes"] == ["tests/test_a.py::test_one"]
    assert report["duplicate_junit_nodes"] == ["tests/test_a.py::test_one"]


def test_gate_balance_reports_per_worker_counts_and_spread(
    selector: ModuleType, tmp_path: Path
) -> None:
    collection, junit = _write_balance_pair(
        tmp_path,
        nodes=["tests/test_a.py::test_one"],
        junit_nodes=[("tests/test_a.py", "tests.test_a", "test_one", 0.25)],
        workers={"gw0": 100, "gw1": 400},
    )
    report = selector.gate_balance(collection, junit)
    assert report["worker_count"] == 2
    assert report["worker_min"] == 100
    assert report["worker_max"] == 400
    assert report["worker_spread_ratio"] == 4.0
    assert report["worker_total_matches_collection"] is False


def test_junit_node_id_reconstruction(selector: ModuleType) -> None:
    assert (
        selector.junit_node_id(
            {
                "file": "tests\\test_knowledge_store.py",
                "classname": "tests.test_knowledge_store.TestKnowledgeConfig",
                "name": "test_defaults",
            }
        )
        == "tests/test_knowledge_store.py::TestKnowledgeConfig::test_defaults"
    )
    assert (
        selector.junit_node_id(
            {"file": "tests/test_a.py", "classname": "tests.test_a", "name": "test_x[1]"}
        )
        == "tests/test_a.py::test_x[1]"
    )
    assert (
        selector.junit_node_id(
            {"file": "tests/test_a.py", "classname": "unrelated", "name": "test_x"}
        )
        is None
    )


@pytest.mark.skipif(
    not list(LIVE_GATE_DIR.glob("*.collection.json"))
    or not list(LIVE_GATE_DIR.glob("*.xml")),
    reason="no shipped gate artifacts on this machine",
)
def test_gate_balance_against_the_live_shipped_gate(selector: ModuleType) -> None:
    """Measurement only: the imbalance is real and this slice changes nothing."""
    collection = sorted(LIVE_GATE_DIR.glob("*.collection.json"))[-1]
    junit = collection.with_name(collection.name.replace(".collection.json", ".xml"))
    if not junit.is_file():
        pytest.skip("the newest collection artifact has no paired JUnit report")
    report = selector.gate_balance(collection, junit)
    assert report["errors"] == []
    assert report["union_equal"] is True
    assert report["junit_unresolved_testcases"] == 0
    assert report["worker_total_matches_collection"] is True
    assert report["worker_spread_ratio"] > 1.0


# ---------------------------------------------------------------------------
# Balance measurement: per-worker busy time and the critical path (P0.5)
# ---------------------------------------------------------------------------

#: Every key ``gate_balance`` reported before P0.5; each must keep its meaning.
PRE_P05_REPORT_KEYS = {
    "schema_version",
    "collection",
    "junit",
    "errors",
    "collected_node_count",
    "junit_testcase_count",
    "junit_node_count",
    "junit_unresolved_testcases",
    "union_equal",
    "only_in_collection",
    "only_in_junit",
    "only_in_collection_count",
    "only_in_junit_count",
    "duplicate_collected_nodes",
    "duplicate_junit_nodes",
    "worker_execution_counts",
    "worker_count",
    "worker_min",
    "worker_max",
    "worker_spread_ratio",
    "worker_total",
    "worker_total_matches_collection",
    "total_duration_seconds",
    "slowest_files",
    "note",
}

#: file -> per-test seconds, and which worker ran it.
BALANCE_FILES: dict[str, list[float]] = {
    "tests/test_a.py": [10.0, 10.0, 10.0],
    "tests/test_b.py": [5.0, 7.0],
    "tests/test_c.py": [8.0],
}
BALANCE_ASSIGNMENT = {"gw0": ["tests/test_a.py"], "gw1": ["tests/test_b.py", "tests/test_c.py"]}


def _balance_stamp(monotonic: float) -> dict[str, float]:
    return {"monotonic": monotonic, "wall": 1_800_000_000.0 + monotonic}


def _balance_timing(files: dict[str, tuple[float, int]]) -> dict[str, object]:
    return {
        "version": 1,
        "events": {
            "plugin_loaded": _balance_stamp(100.0),
            "session_start": _balance_stamp(101.0),
            "collection_finished": _balance_stamp(171.0),
            "first_test_start": _balance_stamp(181.5),
            "last_test_end": _balance_stamp(231.5),
            "session_finish": _balance_stamp(232.0),
        },
        "files": {
            name: {
                "first_start": _balance_stamp(181.5),
                "last_end": _balance_stamp(231.5),
                "duration_seconds": seconds,
                "node_count": count,
            }
            for name, (seconds, count) in files.items()
        },
    }


def _balance_nodes(file: str) -> list[str]:
    return [f"{file}::test_{index}" for index in range(len(BALANCE_FILES[file]))]


def _write_balance_run(
    tmp_path: Path,
    *,
    timing_seconds: dict[str, float] | None = None,
    write_workers: bool = True,
) -> tuple[Path, Path, Path]:
    """A gate artifact trio named the way the wrapper names it.

    ``timing_seconds`` maps a file to the duration its worker's timing block
    claims; ``None`` writes workers with no timing block at all.
    """
    stem = "20260101T000000.000000Z-run-abc-p1-deadbeef"
    tmp_path.mkdir(parents=True, exist_ok=True)
    cases = [
        (file, file.removesuffix(".py").replace("/", "."), f"test_{index}", seconds)
        for file, times in BALANCE_FILES.items()
        for index, seconds in enumerate(times)
    ]
    nodes = [node for file in BALANCE_FILES for node in _balance_nodes(file)]
    collection = tmp_path / f"{stem}.collection.json"
    collection.write_text(
        json.dumps(
            {
                "collected_nodeids": sorted(nodes),
                "worker_execution_counts": {
                    worker: sum(len(BALANCE_FILES[file]) for file in files)
                    for worker, files in BALANCE_ASSIGNMENT.items()
                },
            }
        ),
        encoding="utf-8",
    )
    body = "".join(
        f'<testcase classname="{classname}" name="{name}" file="{file}" time="{seconds}"/>'
        for file, classname, name, seconds in cases
    )
    junit = tmp_path / f"{stem}.xml"
    junit.write_text(
        f'<?xml version="1.0"?><testsuites><testsuite name="pytest" '
        f'tests="{len(cases)}">{body}</testsuite></testsuites>',
        encoding="utf-8",
    )
    workers_dir = tmp_path / f"{stem}.collection-workers"
    if write_workers:
        workers_dir.mkdir()
        for worker, files in BALANCE_ASSIGNMENT.items():
            payload: dict[str, object] = {
                "schema_version": 1,
                "worker_id": worker,
                "exitstatus": 0,
                "executed_nodeids": sorted(
                    node for file in files for node in _balance_nodes(file)
                ),
            }
            if timing_seconds is not None:
                payload["timing"] = _balance_timing(
                    {
                        file: (timing_seconds[file], len(BALANCE_FILES[file]))
                        for file in files
                    }
                )
            (workers_dir / f"{worker}.json").write_text(
                json.dumps(payload), encoding="utf-8"
            )
    return collection, junit, workers_dir


def test_gate_balance_reports_busy_time_from_timestamps(
    selector: ModuleType, tmp_path: Path
) -> None:
    collection, junit, workers_dir = _write_balance_run(
        tmp_path,
        timing_seconds={"tests/test_a.py": 31.0, "tests/test_b.py": 12.0, "tests/test_c.py": 8.0},
    )
    assert sorted(path.name for path in workers_dir.glob("gw*.json")) == [
        "gw0.json",
        "gw1.json",
    ], "premise: both worker files exist beside the collection artifact"

    report = selector.gate_balance(collection, junit)

    assert report["errors"] == [] and report["warnings"] == []
    assert report["workers_dir"] == workers_dir.as_posix()
    busy = report["busy"]
    assert busy["source"] == "timestamps"
    first, second = busy["workers"]
    assert (first["worker"], first["busy_seconds"], first["junit_busy_seconds"]) == (
        "gw0",
        31.0,
        30.0,
    )
    assert first["busy_source"] == "timestamps"
    assert (second["worker"], second["busy_seconds"], second["junit_busy_seconds"]) == (
        "gw1",
        20.0,
        20.0,
    )
    assert (first["executed_count"], first["file_count"]) == (3, 1)
    assert (second["executed_count"], second["file_count"]) == (3, 2)
    assert (second["dominant_file"], second["dominant_file_seconds"]) == ("tests/test_b.py", 12.0)
    assert first["collection_seconds"] == 70.0
    assert first["start_wait_seconds"] == 10.5
    assert first["active_span_seconds"] == 50.0
    assert first["in_span_gap_seconds"] == 19.0
    assert first["tail_seconds"] == 0.5
    assert first["first_test_start_wall"] == 1_800_000_181.5
    assert first["last_test_end_wall"] == 1_800_000_231.5
    assert (busy["mean_seconds"], busy["max_seconds"], busy["min_seconds"]) == (
        25.5,
        31.0,
        20.0,
    )
    assert busy["critical_path"] == {
        "worker": "gw0",
        "busy_seconds": 31.0,
        "file": "tests/test_a.py",
        "file_seconds": 31.0,
    }
    assert busy["unattributed_junit_seconds"] == 0.0


def test_gate_balance_keeps_every_existing_key_and_value(
    selector: ModuleType, tmp_path: Path
) -> None:
    collection, junit, _ = _write_balance_run(
        tmp_path,
        timing_seconds={"tests/test_a.py": 30.0, "tests/test_b.py": 12.0, "tests/test_c.py": 8.0},
    )

    report = selector.gate_balance(collection, junit)

    assert PRE_P05_REPORT_KEYS <= set(report), "premise: no pre-P0.5 key vanished"
    # AD-1391 S3a2 (#1968) adds "serial_pass" (None unless the gate ran a serial pass).
    assert set(report) - PRE_P05_REPORT_KEYS == {"workers_dir", "warnings", "busy", "serial_pass"}
    assert report["union_equal"] is True
    assert report["worker_execution_counts"] == {"gw0": 3, "gw1": 3}
    assert (report["worker_min"], report["worker_max"]) == (3, 3)
    assert report["worker_spread_ratio"] == 1.0
    assert report["total_duration_seconds"] == 50.0
    assert report["slowest_files"][0] == {"file": "tests/test_a.py", "seconds": 30.0}
    assert report["junit_testcase_count"] == 6 and report["junit_node_count"] == 6


def test_gate_balance_falls_back_to_junit_busy_time_without_a_timing_block(
    selector: ModuleType, tmp_path: Path
) -> None:
    collection, junit, workers_dir = _write_balance_run(tmp_path, timing_seconds=None)
    assert all(
        "timing" not in json.loads(path.read_text(encoding="utf-8"))
        for path in workers_dir.glob("gw*.json")
    ), "premise: the evidence carries no timing block"

    report = selector.gate_balance(collection, junit)

    assert report["errors"] == [] and report["warnings"] == []
    busy = report["busy"]
    assert busy["source"] == "junit"
    assert [(w["worker"], w["busy_seconds"], w["busy_source"]) for w in busy["workers"]] == [
        ("gw0", 30.0, "junit"),
        ("gw1", 20.0, "junit"),
    ]
    assert busy["critical_path"] == {
        "worker": "gw0",
        "busy_seconds": 30.0,
        "file": "tests/test_a.py",
        "file_seconds": 30.0,
    }
    assert all(
        entry[field] is None
        for entry in busy["workers"]
        for field in (
            "collection_seconds",
            "start_wait_seconds",
            "active_span_seconds",
            "in_span_gap_seconds",
            "tail_seconds",
            "first_test_start_wall",
            "last_test_end_wall",
        )
    )


def test_gate_balance_timestamps_and_junit_agree_on_the_same_run(
    selector: ModuleType, tmp_path: Path
) -> None:
    exact = {"tests/test_a.py": 30.0, "tests/test_b.py": 12.0, "tests/test_c.py": 8.0}
    with_timing = selector.gate_balance(*_write_balance_run(tmp_path / "t", timing_seconds=exact)[:2])
    without = selector.gate_balance(*_write_balance_run(tmp_path / "j", timing_seconds=None)[:2])

    assert with_timing["busy"]["source"] == "timestamps"
    assert without["busy"]["source"] == "junit"
    for stamped, derived in zip(with_timing["busy"]["workers"], without["busy"]["workers"]):
        assert abs(stamped["busy_seconds"] - derived["busy_seconds"]) <= 0.001
        assert stamped["dominant_file"] == derived["dominant_file"]
    assert with_timing["busy"]["critical_path"] == without["busy"]["critical_path"]


def test_gate_balance_without_per_worker_files_reports_no_busy_time_and_warns(
    selector: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    collection, junit, workers_dir = _write_balance_run(
        tmp_path, timing_seconds=None, write_workers=False
    )
    assert not workers_dir.exists(), "premise: an older gate kept no per-worker files"

    report = selector.gate_balance(collection, junit)
    code = selector.main(["--gate-balance", str(collection), str(junit)])
    captured = capsys.readouterr()

    assert report["busy"] is None and report["errors"] == []
    assert len(report["warnings"]) == 1
    assert "no per-worker evidence directory" in report["warnings"][0]
    assert report["union_equal"] is True and report["worker_count"] == 2
    assert code == 0
    assert captured.out.splitlines()[-1].startswith("critical path: unavailable")
    assert "warning: no per-worker evidence directory" in captured.err


def test_gate_balance_with_an_invalid_worker_file_is_an_error(
    selector: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    collection, junit, workers_dir = _write_balance_run(tmp_path, timing_seconds=None)
    assert selector.gate_balance(collection, junit)["errors"] == [], "premise: a valid control"
    (workers_dir / "gw1.json").write_text("{not json", encoding="utf-8")

    report = selector.gate_balance(collection, junit)
    code = selector.main(["--gate-balance", str(collection), str(junit)])
    captured = capsys.readouterr()

    assert len(report["errors"]) == 1 and "gw1.json" in report["errors"][0]
    assert report["busy"] is None
    assert code == 1
    assert "gw1.json" in captured.err and "gate balance:" not in captured.out


def test_gate_balance_errors_when_a_workers_file_is_missing(
    selector: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The reviewer's case: gw0.json alone would name gw0 the critical path of a
    two-worker gate whose gw1 ran something else."""
    collection, junit, workers_dir = _write_balance_run(tmp_path, timing_seconds=None)
    control = selector.gate_balance(collection, junit)
    assert control["errors"] == [] and control["busy"] is not None, "premise: complete"
    (workers_dir / "gw1.json").unlink()
    assert [path.name for path in workers_dir.glob("gw*.json")] == ["gw0.json"]

    report = selector.gate_balance(collection, junit)
    code = selector.main(["--gate-balance", str(collection), str(junit)])
    captured = capsys.readouterr()

    assert report["busy"] is None
    assert any("missing ['gw1']" in problem for problem in report["errors"]), report["errors"]
    assert code == 1
    assert "missing ['gw1']" in captured.err and "gate balance:" not in captured.out


@pytest.mark.parametrize(
    ("case", "needle"),
    [
        ("extra-worker-file", "unexpected ['gw2']"),
        ("non-zero-exit", "exit status 1"),
        ("count-differs", "records 4"),
        ("node-executed-twice", "more than one worker"),
        ("node-never-executed", "1 missing"),
        ("evidence-from-another-run", "differ from the collection"),
    ],
    ids=[
        "extra-worker-file",
        "non-zero-exit",
        "count-differs",
        "node-executed-twice",
        "node-never-executed",
        "evidence-from-another-run",
    ],
)
def test_gate_balance_errors_when_the_evidence_does_not_match_the_collection(
    selector: ModuleType, tmp_path: Path, case: str, needle: str
) -> None:
    collection, junit, workers_dir = _write_balance_run(tmp_path, timing_seconds=None)
    control = selector.gate_balance(collection, junit)
    assert control["errors"] == [] and control["busy"] is not None, "premise: a control"

    def worker(name: str) -> dict[str, object]:
        return json.loads((workers_dir / f"{name}.json").read_text(encoding="utf-8"))

    def save(name: str, payload: dict[str, object]) -> None:
        (workers_dir / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")

    if case == "extra-worker-file":
        extra = worker("gw1")
        extra["worker_id"] = "gw2"
        extra["executed_nodeids"] = []
        save("gw2", extra)
    elif case == "non-zero-exit":
        payload = worker("gw1")
        payload["exitstatus"] = 1
        save("gw1", payload)
    elif case == "count-differs":
        recorded = json.loads(collection.read_text(encoding="utf-8"))
        recorded["worker_execution_counts"]["gw0"] = 4
        collection.write_text(json.dumps(recorded), encoding="utf-8")
    elif case == "node-executed-twice":
        payload = worker("gw1")
        payload["executed_nodeids"] = payload["executed_nodeids"] + [worker("gw0")["executed_nodeids"][0]]
        save("gw1", payload)
        recorded = json.loads(collection.read_text(encoding="utf-8"))
        recorded["worker_execution_counts"]["gw1"] = 4
        collection.write_text(json.dumps(recorded), encoding="utf-8")
    elif case == "node-never-executed":
        payload = worker("gw1")
        payload["executed_nodeids"] = payload["executed_nodeids"][:-1]
        save("gw1", payload)
        recorded = json.loads(collection.read_text(encoding="utf-8"))
        recorded["worker_execution_counts"]["gw1"] = 2
        collection.write_text(json.dumps(recorded), encoding="utf-8")
    else:
        # The directory belongs to another run: the same files, but the collection
        # artifact records a different set of nodes.
        recorded = json.loads(collection.read_text(encoding="utf-8"))
        recorded["collected_nodeids"] = ["tests/test_other.py::test_one"]
        collection.write_text(json.dumps(recorded), encoding="utf-8")

    report = selector.gate_balance(collection, junit)

    assert report["busy"] is None
    assert any(needle in problem for problem in report["errors"]), report["errors"]


@pytest.mark.parametrize(
    ("case", "needle"),
    [
        ("reversed-stamps", "precedes"),
        ("unexecuted-file", "did not execute"),
        ("nan-duration", "bad duration"),
    ],
    ids=["reversed-stamps", "unexecuted-file", "nan-duration"],
)
def test_gate_balance_does_not_trust_a_timing_block_that_contradicts_the_worker(
    selector: ModuleType, tmp_path: Path, case: str, needle: str
) -> None:
    exact = {"tests/test_a.py": 30.0, "tests/test_b.py": 12.0, "tests/test_c.py": 8.0}
    collection, junit, workers_dir = _write_balance_run(tmp_path, timing_seconds=exact)
    control = selector.gate_balance(collection, junit)
    assert control["warnings"] == [] and control["busy"]["source"] == "timestamps", "premise"
    path = workers_dir / "gw0.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    block = payload["timing"]
    if case == "reversed-stamps":
        block["events"]["session_start"] = _balance_stamp(500.0)
    elif case == "unexecuted-file":
        block["files"]["tests/test_ghost.py"] = dict(block["files"]["tests/test_a.py"])
    else:
        block["files"]["tests/test_a.py"]["duration_seconds"] = float("nan")
    path.write_text(json.dumps(payload), encoding="utf-8")

    report = selector.gate_balance(collection, junit)

    assert report["errors"] == []
    assert len(report["warnings"]) == 1 and needle in report["warnings"][0]
    assert report["busy"]["workers"][0]["busy_source"] == "junit"
    assert report["busy"]["workers"][0]["busy_seconds"] == 30.0
    assert report["busy"]["source"] == "mixed"


def test_gate_balance_honours_an_explicit_workers_dir(
    selector: ModuleType, tmp_path: Path
) -> None:
    collection, junit, workers_dir = _write_balance_run(tmp_path, timing_seconds=None)
    moved = tmp_path / "elsewhere"
    workers_dir.rename(moved)
    assert selector.gate_balance(collection, junit)["busy"] is None, "premise"

    report = selector.gate_balance(collection, junit, workers_dir=moved)

    assert report["workers_dir"] == moved.as_posix()
    assert report["busy"]["critical_path"]["worker"] == "gw0"


def test_gate_balance_cli_prints_the_balance_line_then_the_critical_path_line(
    selector: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    collection, junit, _ = _write_balance_run(
        tmp_path,
        timing_seconds={"tests/test_a.py": 31.0, "tests/test_b.py": 12.0, "tests/test_c.py": 8.0},
    )

    code = selector.main(["--gate-balance", str(collection), str(junit)])
    captured = capsys.readouterr()

    assert code == 0
    assert captured.out.splitlines() == [
        "gate balance: 6 collected, union_equal=True, workers=2, min=3, max=3, spread=1.0x",
        "critical path: gw0 busy=31.0s at tests/test_a.py (31.0s); "
        "mean=25.5s min=20.0s max=31.0s source=timestamps",
    ]


def test_gate_balance_cli_works_as_a_script(tmp_path: Path) -> None:
    """Script mode puts scripts/ first on sys.path; the sibling helper still loads."""
    selector = _load_selector()
    collection, junit, _ = _write_balance_run(tmp_path, timing_seconds=None)
    assert selector.gate_balance(collection, junit)["busy"] is not None, "premise"

    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--gate-balance", str(collection), str(junit)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.splitlines()[0].startswith("gate balance: 6 collected")
    assert completed.stdout.splitlines()[1].startswith("critical path: gw0 busy=30.0s")


def test_junit_node_id_is_re_exported_from_the_shared_timing_helper(
    selector: ModuleType,
) -> None:
    helper = sys.modules["_gate_timing"]

    assert selector._gate_timing is helper
    assert selector.junit_node_id is helper.junit_node_id
    assert Path(helper.junit_node_id.__code__.co_filename).name == "_gate_timing.py"
    attributes = {
        "file": "tests\\test_k.py",
        "classname": "tests.test_k.TestK",
        "name": "test_d[1]",
    }
    assert selector.junit_node_id(attributes) == "tests/test_k.py::TestK::test_d[1]"


def test_the_stale_single_large_file_claim_is_gone_and_replaced_accurately(
    selector: ModuleType, tmp_path: Path
) -> None:
    collection, junit, _ = _write_balance_run(tmp_path, timing_seconds=None)
    note = selector.gate_balance(collection, junit)["note"]
    source = SCRIPT.read_text(encoding="utf-8")
    module_doc = " ".join((selector.__doc__ or "").split())
    function_doc = " ".join((selector.gate_balance.__doc__ or "").split())

    for text in (module_doc, function_doc, note, source):
        assert "not of any single large file" not in text
        assert "single large file" not in text
    assert "never split across workers, so one file can set the critical path" in module_doc
    assert "never split across workers, so one file can set the critical path" in function_doc
    assert "never splits a file, so one file can set the critical path" in note


# ---------------------------------------------------------------------------
# Blast-radius patterns against the live tree
# ---------------------------------------------------------------------------


def _tracked(*patterns: str) -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files", "-z", "--", *patterns],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [name.replace("\\", "/") for name in completed.stdout.split("\0") if name]


#: Always-full patterns that match nothing tracked today, listed so a file
#: appearing later is caught without a code change. Every other pattern must
#: match a tracked file, so the list claims nothing that does not exist.
FORWARD_LOOKING_PATTERNS = frozenset(
    {"requirements*", ".gitattributes", ".coveragerc", "pytest.ini", "setup.cfg", "tox.ini"}
)


def test_every_blast_radius_pattern_matches_a_tracked_file(
    selector: ModuleType,
) -> None:
    tracked = _tracked("*")
    assert FORWARD_LOOKING_PATTERNS <= set(selector.BLAST_RADIUS_PATTERNS)
    unmatched = [
        pattern
        for pattern in selector.BLAST_RADIUS_PATTERNS
        if pattern not in FORWARD_LOOKING_PATTERNS
        and not any(selector.matches_any(name, (pattern,)) for name in tracked)
    ]
    assert unmatched == [], f"patterns matching nothing on the live tree: {unmatched}"


def test_forward_looking_patterns_match_nothing_tracked_yet(
    selector: ModuleType,
) -> None:
    """When one starts to match, move it out of the forward-looking set."""
    tracked = _tracked("*")
    for pattern in sorted(FORWARD_LOOKING_PATTERNS):
        assert not any(
            selector.matches_any(name, (pattern,)) for name in tracked
        ), pattern
    for name in ("requirements.txt", "requirements-dev.in", ".gitattributes", "pytest.ini"):
        assert selector.matches_any(name, selector.BLAST_RADIUS_PATTERNS), name


@pytest.mark.parametrize(
    "path",
    [
        "pyproject.toml",
        "uv.lock",
        "ui/package-lock.json",
        "tests/conftest.py",
        "scripts/run_test_gate.py",
        "scripts/_gate_timing.py",
        "scripts/_gate_process_supervisor.py",
        "scripts/_ci_shard_pytest_plugin.py",
        "scripts/ci_shards.py",
        "config/system.yaml",
        "config/standing_orders/ship.md",
        "src/probos/config.py",
        "src/probos/config_models/core.py",
        "src/probos/security/permission_model.py",
        "src/probos/credential_store.py",
        "src/probos/routers/auth.py",
        "src/probos/cognitive/code_validator.py",
    ],
)
def test_the_always_full_tier_covers_tooling_config_and_security(
    selector: ModuleType, path: str
) -> None:
    """AD-1391 Q1's UNSEEN tier, by representative tracked path."""
    assert path in _tracked(path), f"premise: {path} is tracked"
    assert selector.matches_any(path, selector.BLAST_RADIUS_PATTERNS), path


def test_conftest_pattern_is_a_glob_not_a_hardcoded_pair(selector: ModuleType) -> None:
    """Root conftest.py does not exist today; a glob catches one appearing later."""
    assert set(_tracked("*conftest.py")) == {
        "tests/ablation/conftest.py",
        "tests/conftest.py",
    }
    assert selector.matches_any("conftest.py", selector.BLAST_RADIUS_PATTERNS)
    assert selector.matches_any(
        "tests/ablation/conftest.py", selector.BLAST_RADIUS_PATTERNS
    )


def test_protocol_and_event_globs_cover_per_domain_modules(
    selector: ModuleType,
) -> None:
    """The broader glob is deliberate: uncertainty selects more, never fewer."""
    for name in ("src/probos/discovery/protocol.py", "src/probos/avatars/events.py"):
        assert Path(REPO_ROOT / name).is_file(), f"premise: {name} must exist"
        assert selector.matches_any(name, selector.BLAST_RADIUS_PATTERNS)


def test_requirements_glob_is_forward_looking(selector: ModuleType) -> None:
    """No requirements.txt here -- the manifest is pyproject.toml -- but one
    appearing later must be caught without a code change."""
    assert _tracked("requirements*.txt") == []
    assert selector.matches_any("requirements.txt", selector.BLAST_RADIUS_PATTERNS)


# ---------------------------------------------------------------------------
# Structure, read-only guarantees, and the release-authority boundary
# ---------------------------------------------------------------------------


def test_main_returns_an_integer_and_requires_a_mode(selector: ModuleType) -> None:
    with pytest.raises(SystemExit):
        selector.main([])
    assert selector.main(["--check", "--ledger", str(LIVE_LEDGER)]) == 0


def test_check_mode_writes_nothing_into_the_repository(
    selector: ModuleType,
) -> None:
    before = subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert selector.main(["--check", "--ledger", str(LIVE_LEDGER)]) == 0
    after = subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert before == after


def test_shadow_dry_run_writes_nothing(selector: ModuleType, tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 2\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"
    selector.declare_enrollment(ledger, repo_root=repo)
    before = ledger.read_bytes()
    result = _select(selector, repo, _map(selector, repo, head))
    payload, _ = selector.run_shadow(
        repo_root=repo,
        result=result,
        collection_path=tmp_path / "collection.json",
        ledger_path=ledger,
        record_dir=tmp_path / "shadow",
        dry_run=True,
    )
    assert payload["record"] is None
    assert ledger.read_bytes() == before
    assert not (tmp_path / "shadow").exists()


def test_the_gate_wrapper_reaches_the_selector_only_through_its_select_plan() -> None:
    """No path by which selection authorizes release, and no preflight phase.

    Until AD-1391 S3b (#1968) this test asserted that ``select_tests`` was absent from the wrapper's text. S3b's
    ``--select`` loads the selector by path, so the absence ended. What still holds is pinned here on the wrapper's
    syntax tree (comments are not in it; docstrings are skipped): no import names the selector; only
    ``_load_selector`` (the file it loads) and ``_parse_args`` (the ``--select`` help) hold its name in a string;
    only ``_plan_selection`` calls ``_load_selector``; and ``main`` calls ``_plan_selection`` once, inside
    ``if args.select:``, so neither a preflight phase nor a run without ``--select`` reaches it. The release half is
    behaviour, pinned in tests/test_ad1391_selected_gate.py: a selected run never writes the full receipt (T2) and a
    run without ``--select`` never loads the selector (T6). The preflight list is pinned exactly by
    tests/test_run_test_gate.py::test_preflight_contains_import_origin_generated_and_compile_checks.
    """
    import ast
    from collections.abc import Callable

    tree = ast.parse((REPO_ROOT / "scripts" / "run_test_gate.py").read_text(encoding="utf-8"))
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
        and isinstance(node.body[0].value.value, str)
    }

    def owners(matches: Callable[[ast.AST], bool]) -> set[str]:
        """The top-level statements holding a matching node: a def's or class's name, else ``<module>``."""
        return {
            getattr(top, "name", "<module>")
            for top in tree.body
            for node in ast.walk(top)
            if matches(node)
        }

    def calls(name: str) -> Callable[[ast.AST], bool]:
        return lambda node: (
            isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name
        )

    def selector_imports(module: ast.AST) -> list[str]:
        """The names in ``module``'s imports that hold ``select_tests``: a module path or an imported name."""
        found: list[str] = []
        for node in ast.walk(module):
            if isinstance(node, ast.Import):
                found += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                found += [node.module or ""] + [alias.name for alias in node.names]
        return [name for name in found if "select_tests" in name]

    planted = {
        "import select_tests": True,
        "import scripts.select_tests as selector": True,
        "from scripts import select_tests": True,
        "from . import select_tests": True,
        "from scripts.select_tests import select": True,
        "from scripts import (run_test_gate, select_tests as selector)": True,
        "from scripts import run_test_gate": False,
    }
    seen = {source: bool(selector_imports(ast.parse(source))) for source in planted}
    assert seen == planted, "premise: the import check sees every import form that names the selector, and no other"
    assert selector_imports(tree) == []
    named = owners(
        lambda node: isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "select_tests" in node.value
        and id(node) not in docstrings
    )
    assert named == {"_load_selector", "_parse_args"}
    assert owners(calls("_load_selector")) == {"_plan_selection"}
    assert owners(calls("_plan_selection")) == {"main"}

    main = next(top for top in tree.body if isinstance(top, ast.FunctionDef) and top.name == "main")
    under_select = {
        id(node)
        for branch in ast.walk(main)
        if isinstance(branch, ast.If)
        and isinstance(branch.test, ast.Attribute)
        and branch.test.attr == "select"
        and isinstance(branch.test.value, ast.Name)
        and branch.test.value.id == "args"
        for statement in branch.body
        for node in ast.walk(statement)
    }
    plans = [node for node in ast.walk(main) if calls("_plan_selection")(node)]
    assert len(plans) == 1 and id(plans[0]) in under_select


def test_no_runtime_module_imports_the_selector() -> None:
    """AD-1270a D6: the direction is checker -> data, never runtime -> tool."""
    offenders = [
        name
        for name in _tracked("src/probos/*.py")
        if "select_tests" in (REPO_ROOT / name).read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_the_module_docstring_states_the_promotion_condition(
    selector: ModuleType,
) -> None:
    doc = selector.__doc__ or ""
    assert "no release authority" in doc
    assert "20 eligible rows" in doc
    assert "NOT" in doc and "complete" in doc


def test_tracked_files_returns_none_when_git_cannot_answer(
    selector: ModuleType, tmp_path: Path
) -> None:
    """An empty measurement must degrade loudly, never read as 'nothing to do'."""
    outside = tmp_path / "not-a-repo"
    outside.mkdir()
    assert selector.tracked_files(outside, "*.py") is None


def test_a_diff_failure_forces_fail_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    result = _select(
        selector, repo, _map(selector, repo, head), base="refs/heads/does-not-exist"
    )
    assert result.verdict == "fail-broad"
    assert {"change-deleted", "change-renamed"} <= set(result.reasons)


def test_node_digest_matches_the_gate_digest_shape(selector: ModuleType) -> None:
    """The ledger's hashes must be recomputable against the gate's own artifacts."""
    import hashlib

    values = ["tests/test_a.py::test_one", "tests/test_b.py::test_two"]
    expected = hashlib.sha256(
        json.dumps(tuple(values), ensure_ascii=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    assert selector.node_digest(values) == expected


def test_capture_map_refuses_a_dirty_tree(
    selector: ModuleType, tmp_path: Path
) -> None:
    """A map declaring a base it did not measure would pass every staleness rule."""
    repo, _ = _make_repo(tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text("DIRTY = 1\n", encoding="utf-8")
    destination, errors = selector.capture_map(
        repo_root=repo, targets=["tests"], output=tmp_path / "map.json"
    )
    assert destination is None
    assert any("dirty tree" in problem for problem in errors)
    assert not (tmp_path / "map.json").exists()


def test_capture_map_accepts_a_clean_tree_far_enough_to_run(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The dirty-tree guard is a real gate, not a permanent refusal."""
    repo, _ = _make_repo(tmp_path)
    destination, errors = selector.capture_map(
        repo_root=repo,
        targets=["tests"],
        output=tmp_path / "map.json",
        workers=1,
        # A steady charge, as in test_ad1391_map_capture.py: the host's own
        # load must not stop the capture before the refusal this test expects.
        charge=lambda: 10.0,
    )
    assert not any("dirty tree" in problem for problem in errors), errors
    if destination is None:
        # AD-1391 S2b: the synthetic repo's tests run no line under
        # src/probos, so the capture runs and then refuses for lack of
        # contexts (or its run fails) -- a later refusal, which proves the
        # guard let the clean tree through.
        assert any(
            "instrumented run exited" in problem or "no test context" in problem
            for problem in errors
        ), errors


def test_selected_nodes_are_sorted_and_deterministic(benign) -> None:
    _, _, result = benign
    assert list(result.nodes) == sorted(result.nodes)
    assert list(result.full_nodes) == sorted(result.full_nodes)


def test_known_uncontexted_tests_are_always_selected(benign) -> None:
    """The 25-test invisible class is included on every run, never dropped."""
    _, _, result = benign
    assert "tests/test_alpha.py::test_three" in result.nodes


def test_a_changed_test_file_selects_all_of_its_nodes(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "tests" / "test_alpha.py").write_text(
        "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n\n\n"
        "def test_three():\n    assert True\n",
        encoding="utf-8",
    )
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "selected"
    assert set(result.nodes) == set(FULL_NODES)


def test_a_report_round_trips_as_json(benign) -> None:
    _, _, result = benign
    report = result.to_report()
    assert json.loads(json.dumps(report)) == report
    assert report["verdict"] == "selected"
    assert report["selected"]["node_count"] == len(result.nodes)

# ---------------------------------------------------------------------------
# adversarial-review regressions (2026-09-02) -- ledger integrity
# ---------------------------------------------------------------------------


def _chained_ledger(selector: ModuleType, path: Path, rows: int = 2) -> None:
    header = {
        "kind": "enrollment",
        "cutoff_utc": "2026-01-01T00:00:00Z",
        "target": 20,
    }
    path.write_text(
        json.dumps(header, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for index in range(1, rows + 1):
        selector._append_ledger(
            path,
            {
                "kind": "run",
                "tree_fingerprint": f"fingerprint-{index}",
                "changed_path_count": 1,
                "eligible": True,
                "recorded_at_utc": f"2026-09-02T0{index}:00:00Z",
            },
        )


def test_reordering_two_valid_rows_is_detected(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Append-only must be a fact, not a convention.

    Review swapped two individually valid rows and the checker reported nothing,
    because every row validated fine in isolation. Each row now carries the
    SHA-256 of the line stored before it.
    """
    ledger = tmp_path / "ledger.jsonl"
    _chained_ledger(selector, ledger)
    assert selector.check_ledger(ledger) == []

    lines = [l for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    ledger.write_text(
        "\n".join([lines[0], lines[2], lines[1]]) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    problems = selector.check_ledger(ledger)
    assert any("reordered" in problem for problem in problems)


def test_rewriting_a_row_in_place_is_detected(
    selector: ModuleType, tmp_path: Path
) -> None:
    """A row edited after the fact breaks the chain for every row after it."""
    ledger = tmp_path / "ledger.jsonl"
    _chained_ledger(selector, ledger)
    lines = [l for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    tampered = json.loads(lines[1])
    tampered["tree_fingerprint"] = "tampered-after-the-fact"
    lines[1] = json.dumps(
        tampered, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    )
    ledger.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    problems = selector.check_ledger(ledger)
    assert any("reordered, rewritten, or removed" in problem for problem in problems)


def test_a_row_without_prev_sha256_is_reported_not_silently_accepted(
    selector: ModuleType, tmp_path: Path
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    _chained_ledger(selector, ledger, rows=1)
    lines = [l for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    row = json.loads(lines[1])
    row.pop("prev_sha256")
    lines[1] = json.dumps(row, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    ledger.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    problems = selector.check_ledger(ledger)
    assert any("predates the hash chain" in problem for problem in problems)


def test_the_live_ledger_is_chained_from_its_first_row(
    selector: ModuleType,
) -> None:
    """The shipped ledger must itself satisfy the chain it declares."""
    assert selector._chain_problems(LIVE_LEDGER) == []
