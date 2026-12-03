"""AD-1391 S6 (#1968): the historical BF mutation corpus (``scripts/bf_corpus.py``).

Pure tests pin the manifest rules, the walk, the classes, the edits, the case outcomes and the
verdict. Scratch-repository tests run the real thing: a planted repository under tmp_path, real
git, the real selector, real pytest witnesses (the nightly bisect's command) and the real gate lock.
Only the census of other pytest processes is replaced, because these tests run under pytest. Git
reads two empty configuration files and no inherited ``GIT_`` variable. An empty ``pytest.ini``
sits in tmp_path above every worktree, so the witness's ``--rootdir`` is observable (P2a's rule).
The two live tests read the committed manifest; they are xfail until M3 declares and pins it.
"""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bf = _load("ad1391_s6_bf_corpus", REPO_ROOT / "scripts" / "bf_corpus.py")
ng = bf.ng
selector = bf.selector


@pytest.fixture(autouse=True)
def hermetic_git(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path_factory.mktemp("gitconfig")
    for name in ("global", "system"):
        (folder / name).write_bytes(b"")
    for key in [key for key in os.environ if key.startswith("GIT_")]:
        monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(folder / "global"))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(folder / "system"))


class QuietRunner(ng.SystemRunner):
    """The real runner, except its census of other pytest processes: this test runs under pytest."""

    def pytest_processes(self) -> list[str]:
        return []


class BusyRunner(ng.SystemRunner):
    def pytest_processes(self) -> list[str]:
        return ["pytest (planted)"]


def _git(repo: Path, *arguments: str) -> str:
    env = dict(os.environ)
    env.update(
        GIT_AUTHOR_NAME="ProbOS Tests", GIT_AUTHOR_EMAIL="tests@probos.invalid",
        GIT_COMMITTER_NAME="ProbOS Tests", GIT_COMMITTER_EMAIL="tests@probos.invalid",
    )
    completed = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *arguments],
        cwd=repo, env=env, check=True, capture_output=True, text=True, encoding="utf-8",
    )
    return completed.stdout.strip()


def _commit(repo: Path, message: str, files: dict[str, str]) -> str:
    for relative, text in files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    _git(repo, "add", "--", *files)
    _git(repo, "commit", "--quiet", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


SOURCE = "def add(a, b):\n    return a + b\n\n\ndef mul(a, b):\n    return a * b\n"
FILES = {
    "src/probos/__init__.py": "",
    "src/probos/calc.py": SOURCE,
    "src/probos/other.py": "VALUE = 1\n",
    "tests/test_calc.py": (
        "from probos.calc import add, mul\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\n"
        "def test_mul():\n    assert mul(2, 3) == 6\n"
    ),
    # A computed module name: the import graph does not follow it (select_tests.py:1193-1194).
    "tests/test_other.py": (
        'import importlib\n\nNAME = "probos." + "calc"\n\n\ndef test_kill():\n'
        "    assert importlib.import_module(NAME).mul(2, 3) == 6\n"
    ),
    "tests/test_tool.py": (
        "import importlib.util\nfrom pathlib import Path\n\n"
        'TOOL = Path(__file__).resolve().parents[1] / "scripts" / "tool.py"\n\n\n'
        "def test_limit():\n"
        '    spec = importlib.util.spec_from_file_location("planted_tool", TOOL)\n'
        "    module = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(module)\n"
        "    assert module.LIMIT == 3\n"
    ),
    "scripts/tool.py": "LIMIT = 3\n",
    "docs/development/seams/p0-manifest.yaml": "seams: []\n",
}
N_ADD = "tests/test_calc.py::test_add"
N_MUL = "tests/test_calc.py::test_mul"
N_KILL = "tests/test_other.py::test_kill"
N_LIMIT = "tests/test_tool.py::test_limit"
COLLECTED = sorted([N_ADD, N_MUL, N_KILL, N_LIMIT])
# The planted map relates test_kill only to other.py: the selector cannot see that it runs calc.mul.
CONTEXTS = {
    "tests.test_calc.test_add": ["src/probos/calc.py"],
    "tests.test_calc.test_mul": ["src/probos/calc.py"],
    "tests.test_other.test_kill": ["src/probos/other.py"],
    "tests.test_tool.test_limit": ["src/probos/other.py"],
}
ADD = [{"path": "src/probos/calc.py", "search": "return a + b", "replace": "return a - b"}]
MUL = [{"path": "src/probos/calc.py", "search": "return a * b", "replace": "return a + b"}]
TOOL = [{"path": "scripts/tool.py", "search": "LIMIT = 3", "replace": "LIMIT = 4"}]
NOOP = [{"path": "src/probos/other.py", "search": "VALUE = 1", "replace": "VALUE = 2"}]
BASE40 = "a" * 40
CONTRACT_TEXT = "| M | Mutant | Killer |\n|---|---|---|\n| M1 | planted | planted |\n"


def _quotas(**counts: int) -> dict[str, int]:
    return {kind: counts.get(kind.replace("-", "_"), 0) for kind in bf.CLASSES}


def _manifest(entries: list[dict[str, Any]], quotas: dict[str, int], *, base: str | None, status: str = "declared") -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": 1, "corpus": bf.CORPUS_NAME, "version": "v1", "status": status,
        "quotas": quotas, "entries": entries,
    }
    if status == "declared":
        payload["declared_base"] = base
    return payload


def _draft(base: str, specs: list[tuple[Any, Any]], quotas: dict[str, int]) -> dict[str, Any]:
    entries = []
    for index, (edits, nodes) in enumerate(specs):
        number = len(specs) - index
        entry: dict[str, Any] = {"contract": f"prompts/bf-{number}.md", "bf": f"BF-{number}", "skipped_rows": {}}
        if edits is not None:
            # The entry owns copies: a test that breaks an entry in place never changes ADD, MUL, TOOL or NOOP.
            entry.update(
                row="M1", fix_commit=base, mutant=f"planted {number}",
                edits=json.loads(json.dumps(edits)), expected_nodes=list(nodes),
            )
        entries.append(entry)
    return _manifest(entries, quotas, base=None, status="draft")


def _declared(base: str, specs: list[tuple[Any, Any, Any]], quotas: dict[str, int]) -> dict[str, Any]:
    """A declared manifest whose outcomes and ids are the walk's (``walk`` has its own tests)."""
    accepted, _ = bf.walk([spec[0] for spec in specs], quotas)
    ids = {index: f"C{number:02d}" for number, index in enumerate(accepted, start=1)}
    entries = []
    for index, (kind, edits, nodes) in enumerate(specs):
        number = len(specs) - index
        entry: dict[str, Any] = {"contract": f"prompts/bf-{number}.md", "bf": f"BF-{number}", "skipped_rows": {}}
        if kind is None:
            entry["outcome"] = "no-eligible-row"
        else:
            entry.update({
                "row": "M1", "class": kind, "fix_commit": base, "mutant": f"planted {number}",
                # The entry owns copies (see _draft).
                "edits": json.loads(json.dumps(edits)), "expected_nodes": list(nodes),
                "witness": {"base": base, "without": "good", "with": "bad", "failed": sorted(nodes)},
                "outcome": "case" if index in ids else "quota-full",
            })
            if index in ids:
                entry["id"] = ids[index]
        entries.append(entry)
    return _manifest(entries, quotas, base=base)


def _valid() -> dict[str, Any]:
    """Every entry outcome once: no-eligible-row, case, quota-full, case."""
    return _declared(
        BASE40,
        [(None, None, None), ("src-body", ADD, [N_ADD]), ("src-body", MUL, [N_KILL]), ("tooling", TOOL, [N_LIMIT])],
        _quotas(src_body=1, tooling=1),
    )


# ---------------------------------------------------------------------------
# The manifest
# ---------------------------------------------------------------------------


def test_canonical_hash_ignores_key_order_layout_and_line_endings() -> None:
    payload = _valid()
    text = bf.render_manifest(payload)
    reordered = json.loads(text, object_pairs_hook=lambda pairs: dict(reversed(pairs)))
    assert list(reordered) != list(json.loads(text))
    assert bf.manifest_sha256(json.loads(text.replace("\n", "\r\n"))) == bf.manifest_sha256(payload)
    assert bf.manifest_sha256(reordered) == bf.manifest_sha256(payload)


def _leaf_paths(node: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """The key path of every scalar in ``node``."""
    if isinstance(node, dict):
        return [leaf for key, value in node.items() for leaf in _leaf_paths(value, (*path, key))]
    if isinstance(node, list):
        return [leaf for index, value in enumerate(node) for leaf in _leaf_paths(value, (*path, index))]
    return [path]


def test_canonical_hash_changes_with_any_field() -> None:
    payload = _valid()
    digest = bf.manifest_sha256(payload)
    paths = _leaf_paths(payload)
    # Provenance and metadata are leaves too, not only the cases' edits and nodes.
    assert {
        ("declared_base",), ("version",), ("quotas", "src-body"), ("entries", 1, "fix_commit"),
        ("entries", 1, "witness", "base"), ("entries", 0, "outcome"),
    } <= set(paths)
    for path in paths:
        changed = json.loads(json.dumps(payload))
        holder = changed
        for key in path[:-1]:
            holder = holder[key]
        value = holder[path[-1]]
        holder[path[-1]] = value + 1 if type(value) is int else f"{value}-changed"
        assert bf.manifest_sha256(changed) != digest, path


def test_a_valid_declared_manifest_has_no_problems() -> None:
    assert bf.manifest_problems(_valid()) == []


def _broken(change: str) -> dict[str, Any]:
    payload = _valid()
    entries = payload["entries"]
    if change == "draft-with-outcomes":
        payload["status"] = "draft"
        del payload["declared_base"]
    elif change == "edit-under-tests":
        entries[1]["edits"][0]["path"] = "tests/test_calc.py"
    elif change == "edit-climbs-out":
        entries[1]["edits"][0]["path"] = "../calc.py"
    elif change == "unknown-row-reason":
        entries[0]["skipped_rows"] = {"M1": "too-hard"}
    elif change == "node-outside-tests":
        entries[1]["expected_nodes"] = ["test_calc.py::test_add"]
    elif change == "witness-base":
        entries[1]["witness"]["base"] = "b" * 40
    elif change == "witness-failed-set":
        entries[1]["witness"]["failed"] = []
    elif change == "case-marked-quota-full":
        entries[1]["outcome"] = "quota-full"
    elif change == "wrong-id":
        entries[3]["id"] = "C03"
    elif change == "walked-past-stop":
        extra = json.loads(json.dumps(entries[3]))
        extra.update(contract="prompts/bf-0.md", bf="BF-0", outcome="quota-full")
        del extra["id"]
        entries.append(extra)
    elif change == "quotas-missing-class":
        del payload["quotas"]["data"]
    elif change == "search-equals-replace":
        entries[1]["edits"][0]["replace"] = entries[1]["edits"][0]["search"]
    elif change == "version-not-a-string":
        payload["version"] = []
    elif change == "schema-version-not-an-int":
        payload["schema_version"] = True
    return payload


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("draft-with-outcomes", "a draft entry has no outcome, id or witness"),
        ("edit-under-tests", "a test file (mutant-in-tests)"),
        ("edit-climbs-out", "is not a plain repository path"),
        ("unknown-row-reason", "skipped_rows holds a reason outside"),
        ("node-outside-tests", "is not a tests/ node id"),
        ("witness-base", "the witness is not a passing witness"),
        ("witness-failed-set", "the witness is not a passing witness"),
        ("case-marked-quota-full", "outcome 'quota-full', the walk gives 'case'"),
        ("wrong-id", "id 'C03', the walk gives 'C02'"),
        ("walked-past-stop", "walked past the stop"),
        ("quotas-missing-class", "quotas must name exactly the classes"),
        ("search-equals-replace", "changes nothing"),
        ("version-not-a-string", "version must be one of"),
        ("schema-version-not-an-int", "schema_version must be 1"),
    ],
)
def test_manifest_problems_name_each_broken_rule(change: str, message: str) -> None:
    problems = bf.manifest_problems(_broken(change))
    assert any(message in problem for problem in problems), problems


def test_walk_fills_quotas_in_order_and_stops_at_the_total() -> None:
    classes = ["src-body", "src-body", "tooling", None, "src-body"]
    assert bf.walk(classes, _quotas(src_body=1, tooling=1)) == ([0, 2], 2)


def test_walk_fills_from_passed_entries_when_the_candidates_run_out() -> None:
    classes = ["src-body", None, "src-body", "src-body"]
    assert bf.walk(classes, _quotas(src_body=1, data=2)) == ([0, 2, 3], None)


# ---------------------------------------------------------------------------
# Classes and edits
# ---------------------------------------------------------------------------

CLASS_SOURCE = '"""Doc."""\n\n\n@staticmethod\ndef f(a, b=1):\n    return a + b\n\n\nLIMIT = 3\n'
CLASS_TEXTS = {
    "src/probos/x.py": CLASS_SOURCE,
    "config/a.yaml": "k: 1\n",
    "uv.lock": "x\n",
    "requirements-dev.txt": "x\n",
    "scripts/t.py": "T = 1\n",
}


@pytest.mark.parametrize(
    ("edits", "expected"),
    [
        ([bf.Edit("src/probos/x.py", "return a + b", "return a - b")], "src-body"),
        ([bf.Edit("src/probos/x.py", "b=1", "b=2")], "src-module"),
        ([bf.Edit("src/probos/x.py", "LIMIT = 3", "LIMIT = 4")], "src-module"),
        ([bf.Edit("config/a.yaml", "k: 1", "k: 2")], "data"),
        ([bf.Edit("uv.lock", "x", "y")], "tooling"),
        ([bf.Edit("requirements-dev.txt", "x", "y")], "tooling"),
        ([bf.Edit("config/a.yaml", "k: 1", "k: 2"), bf.Edit("scripts/t.py", "T = 1", "T = 2")], "tooling"),
    ],
    ids=["body", "signature", "module", "data", "lock", "requirements", "tooling-over-data"],
)
def test_case_class_reads_path_and_position(edits: list[Any], expected: str) -> None:
    assert bf.case_class(edits, CLASS_TEXTS.get) == (expected, "")


@pytest.mark.parametrize(
    "edit",
    [
        bf.Edit("src/probos/x.py", "missing", "x"),
        bf.Edit("src/probos/x.py", "a", "x"),
        bf.Edit("src/probos/gone.py", "x", "y"),
    ],
    ids=["absent", "twice", "no-file"],
)
def test_case_class_refuses_an_edit_not_found_once(edit: Any) -> None:
    kind, why = bf.case_class([edit], CLASS_TEXTS.get)
    assert kind is None and why


def test_apply_edit_text_needs_exactly_one_match() -> None:
    assert bf.apply_edit_text("a = 1\n", bf.Edit("p", "1", "2")) == "a = 2\n"
    assert bf.apply_edit_text("x x\n", bf.Edit("p", "x", "y")) is None
    assert bf.apply_edit_text("a\n", bf.Edit("p", "b", "c")) is None
    assert bf.apply_edit_text("a\n", bf.Edit("p", "", "c")) is None


def test_apply_mutant_keeps_line_endings_and_restore_puts_the_bytes_back(tmp_path: Path) -> None:
    (tmp_path / "crlf.py").write_bytes(b"a = 1\r\nb = 2\r\n")
    (tmp_path / "lf.py").write_bytes(b"c = 1\n")
    edits = [bf.Edit("crlf.py", "b = 2", "b = 3"), bf.Edit("lf.py", "c = 1", "c = 2")]
    originals = bf.apply_mutant(tmp_path, edits)
    assert originals is not None
    assert (tmp_path / "crlf.py").read_bytes() == b"a = 1\r\nb = 3\r\n"
    assert (tmp_path / "lf.py").read_bytes() == b"c = 2\n"
    bf.restore_mutant(tmp_path, originals)
    assert (tmp_path / "crlf.py").read_bytes() == b"a = 1\r\nb = 2\r\n"
    assert (tmp_path / "lf.py").read_bytes() == b"c = 1\n"


def test_apply_mutant_writes_nothing_when_an_edit_does_not_apply(tmp_path: Path) -> None:
    (tmp_path / "m.py").write_bytes(b"a = 1\nb = 2\n")
    edits = [bf.Edit("m.py", "a = 1", "a = 9"), bf.Edit("m.py", "missing", "x")]
    assert bf.apply_mutant(tmp_path, edits) is None
    assert (tmp_path / "m.py").read_bytes() == b"a = 1\nb = 2\n"


# ---------------------------------------------------------------------------
# Outcomes and the verdict
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("verdict", "selected", "witness", "failed", "expected"),
    [
        ("fail-broad", [], "bad", ["tests/test_a.py::kill"], ("hit-fallback", ())),
        ("selected", ["tests/test_a.py::other"], "bad", ["tests/test_a.py::kill"], ("hit-selected", ())),
        ("selected", ["tests/test_b.py::x"], "bad", ["tests/test_a.py::kill"], ("miss", ("tests/test_a.py::kill",))),
        ("selected", ["tests/test_a.py::kill"], "good", [], ("oracle-lost", ())),
        ("selected", ["tests/test_a.py::kill"], "unclear", [], ("error", ())),
    ],
    ids=["fallback", "same-file", "miss", "oracle-lost", "unclear"],
)
def test_case_outcome(verdict: str, selected: list[str], witness: str, failed: list[str], expected: tuple[Any, Any]) -> None:
    assert bf.case_outcome(verdict, selected, witness, failed) == expected


@pytest.mark.parametrize(
    ("outcomes", "verdict"),
    [
        (["miss", "error"], "FAIL"),
        (["error"] + ["hit-selected"] * 19, "INSUFFICIENT"),
        ([], "INSUFFICIENT"),
        (["hit-selected"] * 5 + ["hit-fallback"] * 11 + ["oracle-lost"] * 4, "PASS"),
        (["hit-selected"] * 5 + ["hit-fallback"] * 10 + ["oracle-lost"] * 5, "INSUFFICIENT"),
        (["hit-selected"] * 4 + ["hit-fallback"] * 16, "INSUFFICIENT"),
    ],
    ids=["miss-dominates", "error", "empty", "both-floors-exact", "scored-floor", "selected-floor"],
)
def test_summarize(outcomes: list[str], verdict: str) -> None:
    assert bf.summarize(outcomes)["verdict"] == verdict


# ---------------------------------------------------------------------------
# Candidates and history
# ---------------------------------------------------------------------------


def test_candidate_contracts_order_newest_first_with_both_row_forms() -> None:
    texts = {
        "prompts/bf-9-a.md": "| M1 | x |\n",
        "prompts/bf-1000-b.md": "| S6-M3 | y |\n",
        "prompts/bf-950-c.md": "| M2 | z |\n",
        "prompts/bf-950-b.md": "| M2 | z |\n",
        "prompts/bf-20-none.md": "no rows here\n",
        "prompts/ad-1-x.md": "| M1 | x |\n",
    }
    assert bf.candidate_contracts(list(texts), texts.get) == [
        "prompts/bf-1000-b.md", "prompts/bf-950-b.md", "prompts/bf-950-c.md", "prompts/bf-9-a.md",
    ]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("clean", None),
        ("class", "class 'src-module' recorded, 'src-body'"),
        ("order", "not the candidate list"),
        ("skipped-candidate", "not the candidate list"),
        ("fix-not-ancestor", "is not an ancestor of"),
        ("row-not-in-contract", "is not a row of"),
    ],
)
def test_history_problems(change: str, message: str | None) -> None:
    payload = _valid()
    listed = ["prompts/bf-4.md", "prompts/bf-3.md", "prompts/bf-2.md", "prompts/bf-1.md"]
    contract_text = CONTRACT_TEXT
    ancestor = True
    if change == "class":
        payload["entries"][1]["class"] = "src-module"
    elif change == "order":
        listed[0], listed[1] = listed[1], listed[0]
    elif change == "skipped-candidate":
        listed.insert(0, "prompts/bf-5.md")
    elif change == "fix-not-ancestor":
        ancestor = False

    def read(commit: str, path: str) -> str | None:
        assert commit == BASE40
        if path.startswith("prompts/"):
            return contract_text.replace("| M1 |", "| M9 |") if change == "row-not-in-contract" else contract_text
        return FILES.get(path)

    problems = bf.history_problems(
        payload, read=read, is_ancestor=lambda ancestor_id, base: ancestor, candidates=lambda commit: listed,
    )
    if message is None:
        assert problems == []
    else:
        assert any(message in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# The check, the witness, the pins and the command line
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("pinned", None),
        ("pin-differs", "does not match its pin"),
        ("not-pinned", "is declared but not pinned"),
        ("draft-pinned", "is a draft"),
        ("quotas", "are not"),
    ],
)
def test_check_manifest(tmp_path: Path, case: str, message: str | None) -> None:
    quotas = _quotas(src_body=1, tooling=1)
    payload = _valid() if case != "draft-pinned" else _draft(BASE40, [(ADD, [N_ADD])], quotas)
    path = tmp_path / bf.MANIFEST_PATHS["v1"]
    path.parent.mkdir(parents=True)
    path.write_text(bf.render_manifest(payload), encoding="utf-8")
    pins = {
        "pinned": {"v1": bf.manifest_sha256(payload)},
        "pin-differs": {"v1": "0" * 64},
        "not-pinned": {},
        "draft-pinned": {"v1": "0" * 64},
        "quotas": {"v1": bf.manifest_sha256(payload)},
    }[case]
    problems = bf.check_manifest(tmp_path, "v1", pins, bf.QUOTAS if case == "quotas" else quotas)
    if message is None:
        assert problems == []
    else:
        assert any(message in problem for problem in problems), problems


class _WitnessRunner:
    """Writes a JUnit report in which test_add failed; the census is empty before the run and
    ``after`` once it has run."""

    def __init__(self, after: list[str]) -> None:
        self.ran = False
        self.after = after

    def pytest_processes(self) -> list[str]:
        return self.after if self.ran else []

    def run_pytest(self, argv: list[str], cwd: Path, env: Any, log: Path, timeout: float) -> int:
        junit = Path(next(arg for arg in argv if arg.startswith("--junitxml="))[len("--junitxml="):])
        junit.write_text(
            '<testsuite><testcase classname="tests.test_calc" name="test_add">'
            '<failure message="x"/></testcase></testsuite>',
            encoding="utf-8",
        )
        self.ran = True
        return 1


@pytest.mark.parametrize(("after", "verdict"), [([], "bad"), (["pytest (other)"], "unclear")])
def test_run_witness_reads_the_targets_and_is_unclear_beside_another_pytest(
    tmp_path: Path, after: list[str], verdict: str
) -> None:
    (tmp_path / "logs").mkdir()
    witness = bf.run_witness(
        _WitnessRunner(after), scratch=tmp_path, python=Path(sys.executable),
        nodes=[N_ADD], log_dir=tmp_path / "logs", stem="w", timeout=5.0,
    )
    assert witness.verdict == verdict
    assert witness.failed == (N_ADD,)


def test_pins_name_known_versions_and_hashes() -> None:
    for version, digest in bf.PINNED_MANIFESTS.items():
        assert version in bf.MANIFEST_PATHS
        assert len(digest) == 64 and set(digest) <= set("0123456789abcdef")


def test_main_refuses_an_unknown_version() -> None:
    assert bf.main(["--check", "--version", "v9"]) == bf.EXIT_REFUSED


def test_main_score_needs_a_collection() -> None:
    assert bf.main(["--score"]) == bf.EXIT_REFUSED


@pytest.mark.xfail(strict=True, reason="AD-1391 S6 M3 declares and pins v1")
def test_live_manifest_is_declared_pinned_and_whole() -> None:
    assert bf.check_manifest(REPO_ROOT, "v1", bf.PINNED_MANIFESTS) == []


@pytest.mark.xfail(strict=True, reason="AD-1391 S6 M3 declares v1 at its base")
def test_live_manifest_holds_at_its_declared_base() -> None:
    shallow = subprocess.run(
        ["git", "rev-parse", "--is-shallow-repository"], cwd=REPO_ROOT,
        capture_output=True, text=True, check=False,
    )
    if shallow.stdout.strip() == "true":
        pytest.skip("a shallow clone (PR CI's checkout) has no declared base; the Windows gate runs this")
    assert bf.history_check(REPO_ROOT, "v1", ng.SystemRunner()) == []


# ---------------------------------------------------------------------------
# Scratch repositories: real git, the real selector, real witnesses
# ---------------------------------------------------------------------------


def _plant(tmp_path: Path, extra: dict[str, str] | None = None) -> tuple[Path, str]:
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8", newline="\n")
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "--quiet")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    first = _commit(repo, "planted code", {**FILES, **(extra or {})})
    _git(repo, "update-ref", "refs/remotes/origin/main", first)
    return repo, first


def _with_manifest(repo: Path, payload: dict[str, Any]) -> str:
    commit = _commit(repo, "planted manifest", {bf.MANIFEST_PATHS["v1"]: bf.render_manifest(payload)})
    _git(repo, "update-ref", "refs/remotes/origin/main", commit)
    return commit


def _map(repo: Path, base: str) -> Any:
    payload = {
        "schema_version": selector.SCHEMA_VERSION, "selector_version": selector.SELECTOR_VERSION,
        "map_version": selector.MAP_VERSION, "base_commit": base,
        "base_tree": _git(repo, "rev-parse", f"{base}^{{tree}}"), "contexts": CONTEXTS,
        "measured_files": ["src/probos/__init__.py", "src/probos/calc.py", "src/probos/other.py"],
        "uncontexted_tests": [],
    }
    test_map, errors = selector.parse_map(json.dumps(payload).encode("utf-8"), repo / "planted-map.json")
    assert test_map is not None and errors == []
    return test_map


def _inputs(tmp_path: Path, repo: Path, test_map: Any, pins: dict[str, str]) -> Any:
    collection = tmp_path / "collection.json"
    collection.write_text(json.dumps({"collected_nodeids": COLLECTED}), encoding="utf-8")
    return bf.ScoreInputs(
        repo_root=repo, scratch=tmp_path / "repo-corpus", python=Path(sys.executable),
        test_map=test_map, map_source="explicit", map_path=None, collection=collection,
        log_dir=tmp_path / "logs", version="v1", pins=pins,
    )


def _scored(tmp_path: Path, specs: list[tuple[Any, Any, Any]], quotas: dict[str, int], runner: Any = None,
            pins: dict[str, str] | None = None, map_at_first: bool = False) -> tuple[int, dict[str, Any], Path]:
    repo, first = _plant(tmp_path)
    payload = _declared(first, specs, quotas)
    base = _with_manifest(repo, payload)
    test_map = _map(repo, first if map_at_first else base)
    pins = {"v1": bf.manifest_sha256(payload)} if pins is None else pins
    code, report = bf.score(_inputs(tmp_path, repo, test_map, pins), runner or QuietRunner())
    return code, report, repo


def test_scoring_a_planted_corpus_finds_each_outcome(tmp_path: Path) -> None:
    code, report, _ = _scored(
        tmp_path,
        [("src-body", ADD, [N_ADD]), ("src-body", MUL, [N_KILL]), ("tooling", TOOL, [N_LIMIT]), ("src-module", NOOP, [N_ADD])],
        _quotas(src_body=2, src_module=1, tooling=1),
    )
    assert [case["outcome"] for case in report["cases"]] == ["hit-selected", "miss", "hit-fallback", "oracle-lost"]
    assert report["cases"][1]["missed_nodes"] == [N_KILL]
    assert report["cases"][2]["selection"]["verdict"] == "fail-broad"
    assert (code, report["summary"]["verdict"]) == (bf.EXIT_FAIL, "FAIL")
    assert "map_source=explicit repo=other" in report["closing_line"]
    assert not (tmp_path / "repo-corpus").exists()


def test_scoring_passes_a_corpus_with_no_miss(tmp_path: Path) -> None:
    code, report, _ = _scored(
        tmp_path, [("src-body", ADD, [N_ADD]), ("tooling", TOOL, [N_LIMIT])], _quotas(src_body=1, tooling=1),
    )
    assert code == bf.EXIT_PASS
    assert "hit_selected=1 hit_fallback=1 miss=0" in report["closing_line"]
    assert report["closing_line"].endswith("verdict=PASS")


def test_score_refuses_a_version_without_a_pin(tmp_path: Path) -> None:
    code, report, _ = _scored(tmp_path, [("src-body", ADD, [N_ADD])], _quotas(src_body=1), pins={})
    assert code == bf.EXIT_REFUSED and report["problems"][0].startswith("not-pinned")


def test_score_refuses_a_manifest_whose_hash_is_not_the_pin(tmp_path: Path) -> None:
    code, report, _ = _scored(tmp_path, [("src-body", ADD, [N_ADD])], _quotas(src_body=1), pins={"v1": "0" * 64})
    assert code == bf.EXIT_REFUSED and report["problems"][0].startswith("manifest-hash")


def test_score_refuses_a_map_base_without_the_manifest(tmp_path: Path) -> None:
    code, report, _ = _scored(tmp_path, [("src-body", ADD, [N_ADD])], _quotas(src_body=1), map_at_first=True)
    assert code == bf.EXIT_REFUSED and report["problems"][0].startswith("manifest-not-at-base")


def test_score_reads_the_manifest_from_the_map_base(tmp_path: Path) -> None:
    repo, first = _plant(tmp_path)
    payload = _declared(first, [("src-body", ADD, [N_ADD])], _quotas(src_body=1))
    base = _with_manifest(repo, payload)
    (repo / bf.MANIFEST_PATHS["v1"]).unlink()
    code, report = bf.score(
        _inputs(tmp_path, repo, _map(repo, base), {"v1": bf.manifest_sha256(payload)}), BusyRunner()
    )
    assert code == bf.EXIT_BUSY, report["problems"]


def test_score_refuses_scripts_that_differ_from_the_map_base(tmp_path: Path) -> None:
    repo, first = _plant(tmp_path)
    payload = _declared(first, [("src-body", ADD, [N_ADD])], _quotas(src_body=1))
    base = _with_manifest(repo, payload)
    (repo / "scripts" / "tool.py").write_text("LIMIT = 5\n", encoding="utf-8", newline="\n")
    code, report = bf.score(
        _inputs(tmp_path, repo, _map(repo, base), {"v1": bf.manifest_sha256(payload)}), BusyRunner()
    )
    assert code == bf.EXIT_REFUSED and report["problems"][0].startswith("scripts-not-at-base")


def test_score_is_busy_while_another_pytest_runs(tmp_path: Path) -> None:
    code, report, _ = _scored(tmp_path, [("src-body", ADD, [N_ADD])], _quotas(src_body=1), runner=BusyRunner())
    assert code == bf.EXIT_BUSY and "another pytest is running" in report["problems"][0]
    assert not (tmp_path / "repo-corpus").exists()


def test_score_is_busy_while_the_gate_lock_is_held(tmp_path: Path) -> None:
    repo, first = _plant(tmp_path)
    payload = _declared(first, [("src-body", ADD, [N_ADD])], _quotas(src_body=1))
    base = _with_manifest(repo, payload)
    runner = QuietRunner()
    with runner.gate_lock(ng.gate_lock_path(runner, repo)):
        code, report = bf.score(_inputs(tmp_path, repo, _map(repo, base), {"v1": bf.manifest_sha256(payload)}), runner)
    assert code == bf.EXIT_BUSY and "the gate lock is held" in report["problems"][0]


def _record_manifest_writes(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Record each call of ``declare``'s one tracked write, which still writes."""
    writes: list[Path] = []
    real = bf.write_manifest

    def write_manifest(path: Path, payload: Any) -> None:
        writes.append(path)
        real(path, payload)

    monkeypatch.setattr(bf, "write_manifest", write_manifest)
    return writes


def test_declare_witnesses_walks_and_writes_the_declared_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, first = _plant(tmp_path)
    path = repo / bf.MANIFEST_PATHS["v1"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        bf.render_manifest(_draft(first, [(ADD, [N_ADD]), (TOOL, [N_LIMIT])], _quotas(src_body=1, tooling=1))),
        encoding="utf-8",
    )
    writes = _record_manifest_writes(monkeypatch)
    code, report = bf.declare(
        repo, scratch=tmp_path / "repo-corpus", python=Path(sys.executable), version="v1", pins={},
        log_dir=tmp_path / "logs", runner=QuietRunner(), write=True, quotas=_quotas(src_body=1, tooling=1),
    )
    assert code == bf.EXIT_PASS, report["problems"]
    assert writes == [path]  # the one tracked write goes through write_manifest
    written = json.loads(path.read_text(encoding="utf-8"))
    assert (written["status"], written["declared_base"]) == ("declared", first)
    assert [(e["id"], e["class"], e["witness"]["failed"]) for e in written["entries"]] == [
        ("C01", "src-body", [N_ADD]), ("C02", "tooling", [N_LIMIT]),
    ]
    assert bf.manifest_problems(written) == []
    assert report["manifest_sha256"] == bf.manifest_sha256(written)
    assert not (tmp_path / "repo-corpus").exists()


def test_declare_refuses_a_witness_that_does_not_hold_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    red = "from probos.calc import add\n\n\ndef test_red():\n    assert add(2, 2) == 5\n"
    repo, first = _plant(tmp_path, {"tests/test_red.py": red})
    path = repo / bf.MANIFEST_PATHS["v1"]
    path.parent.mkdir(parents=True, exist_ok=True)
    # Bytes: LF on every host, so the comparison below does not rest on a line ending.
    path.write_bytes(
        bf.render_manifest(_draft(first, [(ADD, ["tests/test_red.py::test_red"])], _quotas(src_body=1))).encode("ascii")
    )
    before = path.read_bytes()
    writes = _record_manifest_writes(monkeypatch)
    code, report = bf.declare(
        repo, scratch=tmp_path / "repo-corpus", python=Path(sys.executable), version="v1", pins={},
        log_dir=tmp_path / "logs", runner=QuietRunner(), write=True, quotas=_quotas(src_body=1),
    )
    assert code == bf.EXIT_FAIL
    assert (writes, path.read_bytes()) == ([], before)
    assert any("without the mutant" in problem for problem in report["problems"]), report["problems"]


def test_declare_refuses_a_pinned_version(tmp_path: Path) -> None:
    code, report = bf.declare(
        tmp_path, scratch=tmp_path / "s", python=Path(sys.executable), version="v1",
        pins={"v1": "a" * 64}, log_dir=tmp_path / "logs", runner=QuietRunner(), write=True,
    )
    assert code == bf.EXIT_REFUSED and "is pinned" in report["problems"][0]


# ---------------------------------------------------------------------------
# Amendment 2: the scratch's owner, paths, outputs, the declaration's floor,
# recorded problems, and input Python cannot hold
# ---------------------------------------------------------------------------


def _scratch_at(repo: Path, scratch: Path, commit: str, tmp_path: Path, notes: list[str]) -> Any:
    return bf.scratch_at(
        QuietRunner(), repo_root=repo, scratch=scratch, python=Path(sys.executable),
        log_dir=tmp_path / "logs", commit=commit, notes=notes,
    )


@pytest.mark.parametrize(
    ("change", "message"),
    [("named-otherwise", "is not named <name>-corpus"), ("on-a-branch", "is a worktree on a branch")],
)
def test_scratch_at_refuses_a_worktree_the_corpus_does_not_own(tmp_path: Path, change: str, message: str) -> None:
    repo, first = _plant(tmp_path)
    if change == "named-otherwise":
        other = tmp_path / "nightly"  # the nightly worktree's name, detached as the nightly's is
        _git(repo, "worktree", "add", "--detach", str(other), first)
    else:
        other = tmp_path / "side-corpus"
        _git(repo, "worktree", "add", "-b", "side", str(other), first)
    (other / "notes.txt").write_text("keep\n", encoding="utf-8")
    notes: list[str] = []
    with pytest.raises(bf.Refused, match=message):
        with _scratch_at(repo, other, first, tmp_path, notes):
            pytest.fail("the corpus entered a worktree it does not own")
    assert (other / "notes.txt").read_text(encoding="utf-8") == "keep\n"


def test_scratch_at_removes_a_leftover_corpus_worktree(tmp_path: Path) -> None:
    repo, first = _plant(tmp_path)
    leftover = tmp_path / "repo-corpus"  # a crashed run's: detached, a mutant still applied
    _git(repo, "worktree", "add", "--detach", str(leftover), first)
    (leftover / "src" / "probos" / "calc.py").write_text("planted mutant\n", encoding="utf-8")
    notes: list[str] = []
    with _scratch_at(repo, leftover, first, tmp_path, notes):
        assert (leftover / "src" / "probos" / "calc.py").read_text(encoding="utf-8") == SOURCE
    assert notes == [] and not leftover.exists()


@pytest.mark.parametrize("name", ["scratch", "python", "log_dir"])
def test_run_witness_refuses_a_relative_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "logs").mkdir()
    paths = {"scratch": tmp_path, "python": Path(sys.executable), "log_dir": tmp_path / "logs"}
    paths[name] = {"scratch": Path("."), "python": Path("python.exe"), "log_dir": Path("logs")}[name]
    runner = _WitnessRunner([])
    witness = bf.run_witness(runner, nodes=[N_ADD], stem="w", timeout=5.0, **paths)
    assert (witness.verdict, runner.ran) == ("unclear", False)
    assert "not an absolute path" in witness.detail


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("declare-relative", "scratch repo-corpus is not an absolute path"),
        ("declare-missing-python", "is not a file"),
        ("score-relative", "log_dir logs is not an absolute path"),
    ],
)
def test_declare_and_score_refuse_a_path_they_cannot_hand_on(tmp_path: Path, case: str, message: str) -> None:
    python = tmp_path / "missing-python.exe" if case == "declare-missing-python" else Path(sys.executable)
    if case.startswith("declare"):
        scratch = Path("repo-corpus") if case == "declare-relative" else tmp_path / "repo-corpus"
        code, report = bf.declare(
            tmp_path, scratch=scratch, python=python, version="v1", pins={},
            log_dir=tmp_path / "logs", runner=QuietRunner(), write=True,
        )
    else:
        inputs = bf.ScoreInputs(
            repo_root=tmp_path, scratch=tmp_path / "repo-corpus", python=python, test_map=None,
            map_source="explicit", map_path=None, collection=tmp_path / "collection.json",
            log_dir=Path("logs"), version="v1", pins={},
        )
        code, report = bf.score(inputs, QuietRunner())
    assert code == bf.EXIT_REFUSED
    assert any(message in problem for problem in report["problems"]), report["problems"]


class _PlantedMap:
    base_commit = BASE40


@pytest.mark.parametrize("mode", ["witness", "score"])
def test_main_hands_absolute_paths_to_the_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    monkeypatch.chdir(tmp_path)
    seen: dict[str, Any] = {}

    def declare(repo_root: Path, **kwargs: Any) -> tuple[int, dict[str, Any]]:
        seen.update(kwargs)
        return bf.EXIT_FAIL, {"problems": []}

    def load_map(path: Path) -> tuple[Any, list[str]]:
        seen["map"] = path
        return _PlantedMap(), []

    def score(inputs: Any, runner: Any) -> tuple[int, dict[str, Any]]:
        seen.update(
            scratch=inputs.scratch, python=inputs.python, log_dir=inputs.log_dir,
            collection=inputs.collection, map_path=inputs.map_path,
        )
        return bf.EXIT_REFUSED, {"problems": [], "cases": []}

    monkeypatch.setattr(bf, "declare", declare)
    monkeypatch.setattr(bf, "score", score)
    monkeypatch.setattr(bf.selector, "load_map", load_map)
    common = ["--scratch", "x-corpus", "--python", "py.exe", "--log-dir", "logs"]
    want = {"scratch": "x-corpus", "python": "py.exe", "log_dir": "logs"}
    if mode == "witness":
        assert bf.main(["--witness", *common]) == bf.EXIT_FAIL
        report = tmp_path / "logs" / "witness.json"
    else:
        argv = ["--score", "--collection", "c.json", "--map", "m.json", "--json", "r.json", *common]
        assert bf.main(argv) == bf.EXIT_REFUSED
        report = tmp_path / "r.json"
        want.update(collection="c.json", map="m.json", map_path="m.json")
    assert {name: seen[name] for name in want} == {name: tmp_path / value for name, value in want.items()}
    assert report.is_file()


@pytest.mark.parametrize(
    ("case", "code", "message"),
    [
        ("short", bf.EXIT_FAIL, "insufficient-corpus: the walk accepts 1 of 2 places"),
        ("witness-short", bf.EXIT_PASS, None),
        ("other-quotas", bf.EXIT_FAIL, "the draft's quotas"),
    ],
)
def test_declare_writes_only_a_manifest_its_check_accepts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, code: int, message: str | None
) -> None:
    repo, first = _plant(tmp_path)
    draft_quotas = _quotas(src_body=1) if case == "other-quotas" else _quotas(src_body=1, tooling=1)
    path = repo / bf.MANIFEST_PATHS["v1"]
    path.parent.mkdir(parents=True, exist_ok=True)
    # Bytes: LF on every host, so the comparison below does not rest on a line ending.
    path.write_bytes(bf.render_manifest(_draft(first, [(ADD, [N_ADD])], draft_quotas)).encode("ascii"))
    before = path.read_bytes()
    writes = _record_manifest_writes(monkeypatch)
    got, report = bf.declare(
        repo, scratch=tmp_path / "repo-corpus", python=Path(sys.executable), version="v1", pins={},
        log_dir=tmp_path / "logs", runner=QuietRunner(), write=case != "witness-short",
        quotas=bf.QUOTAS if case == "other-quotas" else draft_quotas,
    )
    assert got == code, report["problems"]
    assert (writes, path.read_bytes()) == ([], before)
    if message is None:
        assert report["result"] == "witnessed"
    else:
        assert any(message in problem for problem in report["problems"]), report["problems"]
        assert report["entries"] == [] and not (tmp_path / "repo-corpus").exists()


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("fresh", None),
        ("empty-log-dir", None),
        ("default-report", None),
        ("log-dir-not-empty", "exists and is not empty"),
        ("log-dir-is-a-file", "exists and is not empty"),
        ("report-exists", "exists; give a new path"),
        ("relative", "is not an absolute path"),
        ("report-is-the-log-dir", "is the log directory or above it"),
        ("report-above-the-log-dir", "is the log directory or above it"),
        ("report-a-generated-name", "is not a .json file directly in it"),
        ("report-below-the-log-dir", "is not a .json file directly in it"),
        ("report-in-the-scratch", "overlaps the scratch worktree"),
        ("log-dir-in-the-scratch", "overlaps the scratch worktree"),
        ("scratch-in-the-log-dir", "overlaps the scratch worktree"),
        ("report-in-an-input", "is inside the map store"),
        ("input-in-the-scratch", "is inside the scratch worktree"),
        ("checkout-in-the-scratch", "the checkout"),
        ("log-dir-beneath-a-file", "which is not a directory"),
        ("report-beneath-a-file", "which is not a directory"),
        ("scratch-beneath-a-file", "which is not a directory"),
    ],
)
def test_output_problems(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, message: str | None) -> None:
    monkeypatch.chdir(tmp_path)
    log_dir, report = tmp_path / "logs", tmp_path / "score.json"
    scratch, checkout = tmp_path / "x-corpus", tmp_path / "repo"
    inputs: dict[str, Path | None] = {
        "python": Path(sys.executable), "collection": tmp_path / "c.json", "map": None, "map store": tmp_path / "maps",
    }
    if case == "empty-log-dir":
        log_dir.mkdir()
    elif case == "default-report":
        report = log_dir / "score.json"
    elif case == "log-dir-not-empty":
        log_dir.mkdir()
        (log_dir / "e01-with.junit.xml").write_text("", encoding="utf-8")
    elif case == "log-dir-is-a-file":
        log_dir.write_text("", encoding="utf-8")
    elif case == "report-exists":
        report.write_text("tracked\n", encoding="utf-8")
    elif case == "relative":
        log_dir = Path("logs")
    elif case == "report-is-the-log-dir":
        report = log_dir
    elif case == "report-above-the-log-dir":
        log_dir, report = tmp_path / "out" / "logs", tmp_path / "out"
    elif case == "report-a-generated-name":
        report = log_dir / "C01-with.junit.xml"
    elif case == "report-below-the-log-dir":
        report = log_dir / "C01-with.log" / "score.json"
    elif case == "report-in-the-scratch":
        report = scratch / "score.json"
    elif case == "log-dir-in-the-scratch":
        log_dir = scratch / "logs"
    elif case == "scratch-in-the-log-dir":
        scratch = log_dir / "x-corpus"
    elif case == "report-in-an-input":
        report = tmp_path / "maps" / "score.json"
    elif case == "input-in-the-scratch":
        inputs["collection"] = scratch / "c.json"
    elif case == "checkout-in-the-scratch":
        checkout = scratch / "repo"
    elif case == "log-dir-beneath-a-file":
        log_dir = tmp_path / "blocker" / "a" / "logs"  # two levels down: the nearest existing ancestor decides
    elif case == "report-beneath-a-file":
        report = tmp_path / "blocker" / "score.json"
    elif case == "scratch-beneath-a-file":
        scratch = tmp_path / "blocker" / "x-corpus"
    if case.endswith("-beneath-a-file"):
        (tmp_path / "blocker").write_text("", encoding="utf-8")
        assert (tmp_path / "blocker").is_file()  # the premise: a file stands where a directory must be
    problems = bf.output_problems(log_dir, report, scratch=scratch, checkout=checkout, inputs=inputs)
    if message is None:
        assert problems == []
    else:
        assert any(message in problem for problem in problems), problems


@pytest.mark.parametrize(
    "case", ["report-exists", "report-is-the-log-dir", "report-in-the-scratch", "collection-in-the-scratch"]
)
def test_main_refuses_an_output_it_cannot_keep_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    tracked = tmp_path / "tool.py"
    tracked.write_text("LIMIT = 3\n", encoding="utf-8")
    logs, scratch = tmp_path / "logs", tmp_path / "x-corpus"
    report = {
        "report-exists": tracked, "report-is-the-log-dir": logs,
        "report-in-the-scratch": scratch / "score.json", "collection-in-the-scratch": tmp_path / "score.json",
    }[case]
    collection = scratch / "c.json" if case == "collection-in-the-scratch" else tmp_path / "c.json"
    calls: list[Any] = []

    def score(inputs: Any, runner: Any) -> tuple[int, dict[str, Any]]:
        calls.append(inputs)
        return bf.EXIT_REFUSED, {"problems": ["planted"], "cases": []}

    monkeypatch.setattr(bf.selector, "load_map", lambda path: (_PlantedMap(), []))
    monkeypatch.setattr(bf, "score", score)
    code = bf.main([
        "--score", "--collection", str(collection), "--map", str(tmp_path / "m.json"),
        "--scratch", str(scratch), "--log-dir", str(logs), "--json", str(report),
    ])
    assert (code, calls) == (bf.EXIT_REFUSED, [])
    assert tracked.read_text(encoding="utf-8") == "LIMIT = 3\n"
    assert not logs.exists() and not scratch.exists()


@pytest.mark.parametrize(
    ("outcomes", "verdict"),
    [(["hit-selected"] * 5 + ["hit-fallback"] * 15, "INSUFFICIENT"), (["miss"] + ["hit-selected"] * 19, "FAIL")],
    ids=["problem-bars-pass", "miss-still-fails"],
)
def test_summarize_a_recorded_problem_bars_pass(outcomes: list[str], verdict: str) -> None:
    assert bf.summarize(outcomes)["verdict"] == ("PASS" if verdict == "INSUFFICIENT" else "FAIL")
    assert bf.summarize(outcomes, ["restore: planted"])["verdict"] == verdict


class _FaultRunner(QuietRunner):
    """QuietRunner with one git step failing: the scratch's status after a case reads
    dirty (``restore``), or the scratch's removal fails (``removal``)."""

    def __init__(self, fault: str) -> None:
        super().__init__()
        self.fault = fault

    def git(self, cwd: Path, args: Any) -> str:
        if self.fault == "restore" and list(args[:1]) == ["status"]:
            return " M src/probos/other.py\n"
        if self.fault == "removal" and list(args[:2]) == ["worktree", "remove"]:
            raise RuntimeError("planted: the scratch could not be removed")
        return super().git(cwd, args)


@pytest.mark.parametrize(
    ("fault", "message"),
    [
        ("none", None),
        ("restore", "restore: the scratch worktree is not clean after a case"),
        ("removal", "the bisect worktree was not removed"),
    ],
)
def test_a_restore_or_removal_failure_bars_pass(tmp_path: Path, fault: str, message: str | None) -> None:
    code, report, _ = _scored(
        tmp_path, [("src-body", ADD, [N_ADD])], _quotas(src_body=1), runner=_FaultRunner(fault)
    )
    assert [case["outcome"] for case in report["cases"]] == ["hit-selected"]
    if message is None:  # the premise: the same corpus passes when nothing fails
        assert (code, report["summary"]["verdict"], report["problems"]) == (bf.EXIT_PASS, "PASS", [])
    else:
        assert (code, report["summary"]["verdict"]) == (bf.EXIT_INSUFFICIENT, "INSUFFICIENT")
        assert any(message in problem for problem in report["problems"]), report["problems"]


@pytest.mark.parametrize("text", ["[" * 100_000, "1" * 5_000], ids=["deep", "long-int"])
def test_read_manifest_file_reports_json_python_cannot_hold(tmp_path: Path, text: str) -> None:
    limit = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(4_300)  # CPython's default, whatever the host set: long-int's premise
    try:
        path = tmp_path / "manifest.json"
        path.write_text(text, encoding="ascii")
        payload, problems = bf.read_manifest_file(path)
    finally:
        sys.set_int_max_str_digits(limit)
    assert payload is None and "unreadable manifest" in problems[0]


@pytest.mark.parametrize(("broken", "prefix"), [("manifest", "manifest-invalid"), ("collection", "collection:")])
def test_score_refuses_a_manifest_or_collection_it_cannot_read(tmp_path: Path, broken: str, prefix: str) -> None:
    repo, first = _plant(tmp_path)
    payload = _declared(first, [("src-body", ADD, [N_ADD])], _quotas(src_body=1))
    if broken == "manifest":
        base = _commit(repo, "planted manifest", {bf.MANIFEST_PATHS["v1"]: "[" * 100_000})
    else:
        base = _with_manifest(repo, payload)
    inputs = _inputs(tmp_path, repo, _map(repo, base), {"v1": bf.manifest_sha256(payload)})
    if broken == "collection":
        inputs.collection.write_bytes(b"\xff\xfe{")
    code, report = bf.score(inputs, BusyRunner())
    assert code == bf.EXIT_REFUSED and report["problems"][0].startswith(prefix), report["problems"]


def test_history_check_reports_a_base_git_cannot_read(tmp_path: Path) -> None:
    repo, _ = _plant(tmp_path)
    path = repo / bf.MANIFEST_PATHS["v1"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(bf.render_manifest(_valid()), encoding="utf-8")  # declared at BASE40, not in repo
    problems = bf.history_check(repo, "v1", QuietRunner())
    assert any("git could not read the declared base" in problem for problem in problems), problems


@pytest.mark.parametrize("case", ["candidates-missing", "candidates-forbidden-word", "map"])
def test_main_refuses_what_git_or_the_map_cannot_give(tmp_path: Path, case: str) -> None:
    if case == "map":
        test_map = tmp_path / "map.json"
        test_map.write_text("[" * 100_000, encoding="ascii")
        argv = [
            "--score", "--collection", str(tmp_path / "c.json"), "--map", str(test_map),
            "--log-dir", str(tmp_path / "logs"),
        ]
    else:
        argv = ["--candidates", "--at", "0" * 40 if case == "candidates-missing" else "config"]
    assert bf.main(argv) == bf.EXIT_REFUSED


# ---------------------------------------------------------------------------
# Amendment 3: the outputs as one set, manifest strings, mutant writes that fail
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["witness", "score"])
def test_main_keeps_a_report_it_cannot_create(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], mode: str
) -> None:
    report_path = tmp_path / "logs" / f"{mode}.json"
    planted = b"another writer's file\n"
    closing = "corpus=v1 planted verdict=PASS"

    def plant() -> None:
        assert not os.path.lexists(report_path)  # the premise: output_problems saw nothing there
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_bytes(planted)

    def declare(repo_root: Path, **kwargs: Any) -> tuple[int, dict[str, Any]]:
        plant()
        return bf.EXIT_PASS, {
            "problems": [], "result": "witnessed", "manifest_sha256": "0" * 64, "declared_base": BASE40,
        }

    def score(inputs: Any, runner: Any) -> tuple[int, dict[str, Any]]:
        plant()
        return bf.EXIT_PASS, {"problems": [], "cases": [], "closing_line": closing}

    monkeypatch.setattr(bf, "declare", declare)
    monkeypatch.setattr(bf, "score", score)
    monkeypatch.setattr(bf.selector, "load_map", lambda path: (_PlantedMap(), []))
    common = ["--scratch", str(tmp_path / "x-corpus"), "--log-dir", str(tmp_path / "logs")]
    if mode == "witness":
        argv = ["--witness", *common]
    else:
        argv = ["--score", "--collection", str(tmp_path / "c.json"), "--map", str(tmp_path / "m.json"), *common]
    assert bf.main(argv) == bf.EXIT_INSUFFICIENT
    assert report_path.read_bytes() == planted
    shown = json.loads(capsys.readouterr().out)  # stdout holds the report and nothing else
    assert "could not be written" in shown["problems"][-1]
    assert shown.get("closing_line") == (closing if mode == "score" else None)


def _unrepresentable(change: str) -> dict[str, Any]:
    payload = _valid()
    entries = payload["entries"]
    if change == "nul-in-a-path":
        entries[1]["edits"][0]["path"] = "src/probos/ca\x00lc.py"
    elif change == "non-ascii-contract":
        entries[1]["contract"] = "prompts/bf-3" + chr(0xE9) + ".md"
    elif change == "surrogate-in-a-replacement":
        entries[1]["edits"][0]["replace"] = "return a " + chr(0xD800) + " b"
    elif change == "unprintable-key":
        entries[0][chr(1)] = "x"
    elif change == "nul-in-a-node":
        entries[1]["expected_nodes"] = [N_ADD + "\x00"]
    elif change == "free-text-keeps-unicode":
        entries[1]["mutant"] = "planted " + chr(0x2192) + " a - b"
        entries[1]["edits"][0]["replace"] = "return a - b\t# " + chr(0x2192) + "\n"
    return payload


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ("nul-in-a-path", "/entries/1/edits/0/path: the string must be printable ASCII"),
        ("non-ascii-contract", "/entries/1/contract: the string must be printable ASCII"),
        ("surrogate-in-a-replacement", "/entries/1/edits/0/replace: the string must be text UTF-8 can encode"),
        ("unprintable-key", "/entries/0/" + "\\" + "u0001: a key must be printable ASCII"),
        ("nul-in-a-node", "/entries/1/expected_nodes/0: the string must be printable ASCII"),
        ("free-text-keeps-unicode", None),
    ],
)
def test_manifest_problems_refuse_strings_their_consumers_cannot_take(change: str, problem: str | None) -> None:
    assert bf.manifest_problems(_unrepresentable(change)) == ([] if problem is None else [problem])


def test_declare_refuses_an_unrepresentable_path_before_git_or_the_scratch(tmp_path: Path) -> None:
    repo, first = _plant(tmp_path)
    nul = [{"path": "src/probos/ca\x00lc.py", "search": "return a + b", "replace": "return a - b"}]
    path = repo / bf.MANIFEST_PATHS["v1"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bf.render_manifest(_draft(first, [(nul, [N_ADD])], _quotas(src_body=1))).encode("ascii"))
    assert "\x00" in json.loads(path.read_bytes())["entries"][0]["edits"][0]["path"]  # the premise
    code, report = bf.declare(
        repo, scratch=tmp_path / "repo-corpus", python=Path(sys.executable), version="v1", pins={},
        log_dir=tmp_path / "logs", runner=QuietRunner(), write=False, quotas=_quotas(src_body=1),
    )
    assert (code, report["problems"]) == (
        bf.EXIT_FAIL, ["/entries/0/edits/0/path: the string must be printable ASCII"]
    )
    assert not (tmp_path / "logs").exists() and not (tmp_path / "repo-corpus").exists()


def _failing_writes(monkeypatch: pytest.MonkeyPatch, fail: dict[str, set[int]]) -> dict[str, int]:
    """``Path.write_bytes`` fails the listed calls (1-based, per file name): a failing call writes
    half its bytes, then raises. Returns the calls per name, so a test can assert each fault fired."""
    calls: dict[str, int] = {}
    real = Path.write_bytes

    def write_bytes(self: Path, data: bytes) -> int:
        calls[self.name] = calls.get(self.name, 0) + 1
        if calls[self.name] in fail.get(self.name, set()):
            real(self, data[: len(data) // 2])
            raise OSError(f"planted: write {calls[self.name]} of {self.name} failed")
        return real(self, data)

    monkeypatch.setattr(Path, "write_bytes", write_bytes)
    return calls


@pytest.mark.parametrize("fail", [{"b.py": {1}}, {"b.py": {1}, "a.py": {2}}], ids=["write", "restore"])
def test_apply_mutant_puts_back_every_file_it_began_to_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail: dict[str, set[int]]
) -> None:
    a, b = b"a = 1\r\n", b"b = 1\n" + b"#\n" * 64
    (tmp_path / "a.py").write_bytes(a)
    (tmp_path / "b.py").write_bytes(b)
    calls = _failing_writes(monkeypatch, fail)
    with pytest.raises(OSError, match="planted"):
        bf.apply_mutant(tmp_path, [bf.Edit("a.py", "a = 1", "a = 2"), bf.Edit("b.py", "b = 1", "b = 2")])
    assert calls == {"a.py": 2, "b.py": 2}  # each file written, then put back (or tried)
    assert (tmp_path / "b.py").read_bytes() == b
    if "a.py" not in fail:
        assert (tmp_path / "a.py").read_bytes() == a


@pytest.mark.parametrize("case", ["missing", "not-utf8", "unreadable"])
def test_apply_mutant_tells_an_edit_that_does_not_apply_from_a_file_it_cannot_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    (tmp_path / "a.py").write_bytes(b"a = 1\n")
    edits = [bf.Edit("a.py", "a = 1", "a = 2"), bf.Edit("b.py", "b = 1", "b = 2")]
    if case == "not-utf8":
        (tmp_path / "b.py").write_bytes(b"b = 1\n\xff\n")
    elif case == "unreadable":
        (tmp_path / "b.py").write_bytes(b"b = 1\n")
        real = Path.read_bytes

        def read_bytes(self: Path) -> bytes:
            if self.name == "b.py":
                raise PermissionError("planted: b.py cannot be read")
            return real(self)

        monkeypatch.setattr(Path, "read_bytes", read_bytes)
    if case == "unreadable":
        with pytest.raises(PermissionError, match="planted"):
            bf.apply_mutant(tmp_path, edits)
    else:
        assert bf.apply_mutant(tmp_path, edits) is None
    assert (tmp_path / "a.py").read_bytes() == b"a = 1\n"  # nothing is written before every file is read


@pytest.mark.parametrize(
    ("mode", "fail"),
    [("score", {"calc.py": {1}}), ("score", {"calc.py": {1, 2}}), ("declare", {"calc.py": {1}})],
    ids=["score-write", "score-write-and-restore", "declare-write"],
)
def test_a_mutant_write_that_fails_is_an_error_and_its_restore_is_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, fail: dict[str, set[int]]
) -> None:
    if mode == "declare":
        repo, first = _plant(tmp_path)
        path = repo / bf.MANIFEST_PATHS["v1"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bf.render_manifest(_draft(first, [(ADD, [N_ADD])], _quotas(src_body=1))).encode("ascii"))
        before = path.read_bytes()
        writes = _record_manifest_writes(monkeypatch)
        calls = _failing_writes(monkeypatch, fail)
        code, report = bf.declare(
            repo, scratch=tmp_path / "repo-corpus", python=Path(sys.executable), version="v1", pins={},
            log_dir=tmp_path / "logs", runner=QuietRunner(), write=True, quotas=_quotas(src_body=1),
        )
        assert calls["calc.py"] == 2  # the fault fired: the failed write, then the restore
        assert code == bf.EXIT_FAIL
        assert any("the mutant could not be written" in problem for problem in report["problems"]), report["problems"]
        assert (writes, path.read_bytes()) == ([], before)
        assert not (tmp_path / "repo-corpus").exists()
        return
    calls = _failing_writes(monkeypatch, fail)
    code, report, _ = _scored(tmp_path, [("src-body", ADD, [N_ADD])], _quotas(src_body=1))
    assert calls["calc.py"] == 2  # the fault fired: the failed write, then the restore
    assert [case["outcome"] for case in report["cases"]] == ["error"]
    assert "the mutant could not be written" in report["cases"][0]["detail"]
    assert (code, report["summary"]["verdict"]) == (bf.EXIT_INSUFFICIENT, "INSUFFICIENT")
    restore = [problem for problem in report["problems"] if problem.startswith("restore:")]
    assert len(restore) == (1 if len(fail["calc.py"]) == 2 else 0), report["problems"]


# ---------------------------------------------------------------------------
# Amendment 4: the console, the destinations' ancestors, the paths each mode reads
# ---------------------------------------------------------------------------


def test_every_stdout_line_goes_through_say() -> None:
    # The census covers the tool's own writers; argparse writes its --help itself.
    tree = ast.parse((REPO_ROOT / "scripts" / "bf_corpus.py").read_text(encoding="utf-8"))
    prints = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print"
    ]
    assert len(prints) >= 10, "the premise: the census sees the tool's print calls"
    say = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_say"]
    assert len(say) == 1, "one function writes stdout"
    inside = {id(node) for node in ast.walk(say[0])}
    to_stdout = [
        node.lineno for node in prints
        if id(node) not in inside
        and not any(word.arg == "file" and ast.unparse(word.value) == "sys.stderr" for word in node.keywords)
    ]
    stdout_uses = [
        node.lineno for node in ast.walk(tree)
        if id(node) not in inside and isinstance(node, ast.Attribute) and ast.unparse(node) == "sys.stdout"
    ]
    assert (to_stdout, stdout_uses) == ([], [])


def test_main_prints_a_report_path_the_console_cannot_encode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(UnicodeEncodeError):  # the premise: a cp1252 stream cannot take the path
        io.TextIOWrapper(io.BytesIO(), encoding="cp1252").write("\u2192")
    report = tmp_path / "score\u2192.json"
    closing = "corpus=v1 planted verdict=PASS"
    stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")

    def score(inputs: Any, runner: Any) -> tuple[int, dict[str, Any]]:
        return bf.EXIT_PASS, {"problems": [], "cases": [], "closing_line": closing}

    monkeypatch.setattr(bf, "score", score)
    monkeypatch.setattr(bf.selector, "load_map", lambda path: (_PlantedMap(), []))
    monkeypatch.setattr(sys, "stdout", stream)
    code = bf.main([
        "--score", "--collection", str(tmp_path / "c.json"), "--map", str(tmp_path / "m.json"),
        "--scratch", str(tmp_path / "x-corpus"), "--log-dir", str(tmp_path / "logs"), "--json", str(report),
    ])
    stream.flush()
    shown = stream.buffer.getvalue().decode("cp1252").splitlines()
    assert (code, report.is_file()) == (bf.EXIT_PASS, True)
    escaped = ("report=" + report.as_posix()).encode("cp1252", "backslashreplace").decode("cp1252")
    assert shown == [closing, escaped]

    class WriteOnly:  # an in-process caller's writer: no ``encoding`` attribute
        def __init__(self) -> None:
            self.text = ""

        def write(self, text: str) -> int:
            self.text += text
            return len(text)

        def flush(self) -> None:
            return None

    only = WriteOnly()
    assert not hasattr(only, "encoding"), "the premise: this writer has no encoding attribute"
    monkeypatch.setattr(sys, "stdout", only)
    bf._say("path \u2192")
    assert only.text == "path \u2192\n"


@pytest.mark.parametrize("mode", ["declare", "score"])
def test_a_log_directory_that_cannot_be_created_is_a_refusal(tmp_path: Path, mode: str) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("", encoding="utf-8")
    log_dir = blocker / "logs"
    with pytest.raises(OSError):  # the premise: nothing can be created beneath a file
        log_dir.mkdir(parents=True, exist_ok=True)
    repo, first = _plant(tmp_path)
    if mode == "declare":
        path = repo / bf.MANIFEST_PATHS["v1"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bf.render_manifest(_draft(first, [(ADD, [N_ADD])], _quotas(src_body=1))).encode("ascii"))
        code, report = bf.declare(
            repo, scratch=tmp_path / "repo-corpus", python=Path(sys.executable), version="v1", pins={},
            log_dir=log_dir, runner=QuietRunner(), write=False, quotas=_quotas(src_body=1),
        )
    else:
        payload = _declared(first, [("src-body", ADD, [N_ADD])], _quotas(src_body=1))
        base = _with_manifest(repo, payload)
        planted = _inputs(tmp_path, repo, _map(repo, base), {"v1": bf.manifest_sha256(payload)})
        code, report = bf.score(bf.ScoreInputs(**{**vars(planted), "log_dir": log_dir}), QuietRunner())
    assert code == bf.EXIT_REFUSED, report["problems"]
    assert any("could not be created" in problem for problem in report["problems"]), report["problems"]
    assert not (tmp_path / "repo-corpus").exists()


@pytest.mark.parametrize(
    ("mode", "names"),
    [
        ("witness", {"python", "manifest"}),
        ("declare", {"python", "manifest"}),
        ("score", {"python", "collection", "map", "map store"}),
    ],
)
def test_main_checks_every_path_the_mode_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, names: set[str]
) -> None:
    seen: dict[str, Path | None] = {}

    def output_problems(log_dir: Path, report: Path, **kwargs: Any) -> list[str]:
        seen.update(kwargs["inputs"])
        return ["planted"]

    def ran(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("main ran past the refusal")

    monkeypatch.setattr(bf, "output_problems", output_problems)
    monkeypatch.setattr(bf, "declare", ran)
    monkeypatch.setattr(bf, "score", ran)
    monkeypatch.setattr(bf.selector, "load_map", ran)
    argv = [f"--{mode}", "--log-dir", str(tmp_path / "logs")]
    if mode == "score":
        argv += ["--collection", str(tmp_path / "c.json"), "--map", str(tmp_path / "m.json")]
    assert bf.main(argv) == bf.EXIT_REFUSED
    assert seen, "the premise: main handed its paths to output_problems"
    assert set(seen) == names
    if mode != "score":
        assert seen["manifest"] == REPO_ROOT / bf.MANIFEST_PATHS["v1"]
