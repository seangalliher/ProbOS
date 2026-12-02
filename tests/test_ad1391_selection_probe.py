"""AD-1391 S1b2 (#1968): the selection probe, on planted merges.

A synthetic repository holds 14 planted ``Merge pull request`` merges, one per
situation the probe's four columns must tell apart, and three commits the
listing must exclude: a direct commit on main, a ``Merge branch`` merge and a
pull request merged one second before ``--since``. The first planted merge is
committed at exactly ``--since``. Commits are built with plumbing
(``write-tree`` and ``commit-tree``) at fixed dates, so nothing is checked out.
Every git process the module starts, the probe's included, reads only the
module's own hostile configuration files and no inherited ``GIT_*`` variable.
"""

from __future__ import annotations

import importlib.util
import os
import stat
import subprocess
import sys
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
PROBE = REPO_ROOT / "scripts" / "selection_probe.py"
SINCE = int(datetime(2026, 11, 10, tzinfo=timezone.utc).timestamp())


def _load_probe() -> ModuleType:
    spec = importlib.util.spec_from_file_location("selection_probe", PROBE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def probe() -> ModuleType:
    return _load_probe()


#: Settings a user or a machine may hold, which the tests must override
#: (``init.defaultObjectFormat`` alone broke them before): ``_git`` passes
#: ``core.autocrlf=false`` and ``commit.gpgsign=false``, ``_build`` passes
#: ``--object-format=sha1``, and the probe passes ``--no-show-signature``.
HOSTILE_GLOBAL = (
    "[probos]\n\tisolation = global\n"
    "[init]\n\tdefaultObjectFormat = sha256\n"
    "[commit]\n\tgpgsign = true\n"
    "[gpg]\n\tprogram = probos-no-such-gpg\n"
    "[log]\n\tshowSignature = true\n"
)
HOSTILE_SYSTEM = "[probos]\n\tisolation = system\n[core]\n\tautocrlf = true\n"


@pytest.fixture(scope="module", autouse=True)
def hostile_git_configuration(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """For this module, git reads the two hostile files above as its global
    and system configuration, never the user's or the machine's, and no
    inherited ``GIT_*`` variable reaches git. The probe runs in this process
    (``probe.run``), so the variables are set here, not only in ``_git``."""
    folder = tmp_path_factory.mktemp("gitconfig")
    global_file = folder / "global"
    system_file = folder / "system"
    global_file.write_bytes(HOSTILE_GLOBAL.encode("ascii"))
    system_file.write_bytes(HOSTILE_SYSTEM.encode("ascii"))
    with pytest.MonkeyPatch.context() as patch:
        for key in [key for key in os.environ if key.startswith("GIT_")]:
            patch.delenv(key)
        patch.setenv("GIT_CONFIG_GLOBAL", str(global_file))
        patch.setenv("GIT_CONFIG_SYSTEM", str(system_file))
        yield


def _git(repo: Path, *arguments: str, when: int = SINCE) -> str:
    stamp = f"{when} +0000"
    env = dict(os.environ)  # hostile_git_configuration's: no inherited GIT_* variable
    env.update(
        GIT_AUTHOR_NAME="ProbOS Tests",
        GIT_AUTHOR_EMAIL="tests@probos.invalid",
        GIT_AUTHOR_DATE=stamp,
        GIT_COMMITTER_NAME="ProbOS Tests",
        GIT_COMMITTER_EMAIL="tests@probos.invalid",
        GIT_COMMITTER_DATE=stamp,
    )
    completed = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *arguments],
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def _write(repo: Path, change: dict[str, str | None]) -> None:
    for relative, text in change.items():
        target = repo / relative
        if text is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("ascii"))


def _commit(
    repo: Path, change: dict[str, str | None], parents: list[str], message: str, when: int
) -> str:
    _write(repo, change)
    _git(repo, "add", "-A")
    tree = _git(repo, "write-tree")
    arguments = ["commit-tree", tree, "-m", message]
    for parent in parents:
        arguments += ["-p", parent]
    return _git(repo, *arguments, when=when)


def _merge(
    repo: Path, main: str, change: dict[str, str | None], subject: str, when: int
) -> str:
    side = _commit(repo, change, [main], "the change", when)
    tree = _git(repo, "rev-parse", f"{side}^{{tree}}")
    return _git(repo, "commit-tree", tree, "-p", main, "-p", side, "-m", subject, when=when)


def _build(
    repo: Path, base: dict[str, str | None], changes: list[dict[str, str | None]]
) -> tuple[str, list[str]]:
    """Main's first-parent history: ``base``; a pull request merged one second
    before ``--since``; then ``changes`` as pull requests #101 onwards (the
    first at exactly ``--since``), with a direct commit after the fifth and a
    ``Merge branch`` merge after the tenth. Returns the tip and the planted
    merges, oldest first."""
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "--object-format=sha1")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    main = _commit(repo, base, [], "initial", SINCE - 86400)
    main = _merge(
        repo, main, {"notes/older.txt": "older\n"},
        "Merge pull request #99 from probos/older", SINCE - 1,
    )
    planted: list[str] = []
    for number, change in enumerate(changes, start=1):
        when = SINCE + 60 * (number - 1)
        main = _merge(
            repo, main, change,
            f"Merge pull request #{100 + number} from probos/change-{number}", when,
        )
        planted.append(main)
        if number == 5:
            main = _commit(
                repo, {"notes/direct.txt": "direct\n"}, [main],
                "Direct commit on main", when + 30,
            )
        if number == 10:
            main = _merge(
                repo, main, {"notes/branch.txt": "branch\n"},
                "Merge branch 'side'", when + 30,
            )
    _git(repo, "update-ref", "refs/heads/main", main)
    return main, planted


SPAWNER = "import subprocess\n\n\ndef run(command):\n    return subprocess.run(command)\n"
STORE = "import sqlite3\n\n\nCONNECT = sqlite3.connect\n"
PLUGIN = (
    "from importlib import import_module\n\n\n"
    "def load(name):\n    return import_module(name)\n"
)

BASE: dict[str, str | None] = {
    "src/probos/alpha.py": "VALUE = 1\n",
    "src/probos/runtime.py": "RUNTIME = 1\n",
    "src/probos/loader.py": 'SETTINGS = "data/settings.json"\n',
    "data/catalog.json": "{}\n",
    "data/settings.json": "{}\n",
    "tests/test_catalog.py": (
        'CATALOG = "data/catalog.json"\n\n\ndef test_catalog():\n    assert CATALOG\n'
    ),
    "tests/test_old.py": "def test_old():\n    pass\n",
    "tests/fixtures/sample.json": "{}\n",
    "tests/fixtures/helper.py": "HELPER = 1\n",
    "PROGRESS.md": "# Progress\n",
    "notes/old.txt": "old\n",
    "scripts/select_tests.py": "SELECTOR = 1\n",
    "scripts/tool.py": "TOOL = 1\n",
    "uv.lock": "lock\n",
}

CHANGES: list[dict[str, str | None]] = [
    {"src/probos/alpha.py": "VALUE = 2\n"},  # 1: a measured module
    {"src/probos/spawner.py": SPAWNER},  # 2: added, process code
    {"src/probos/store.py": STORE},  # 3: added, storage code
    {"src/probos/plugin.py": PLUGIN},  # 4: added, dynamic import
    {"uv.lock": "lock 2\n"},  # 5: always-full since S1a
    {"src/probos/runtime.py": "RUNTIME = 2\n"},  # 6: a hub
    {"data/catalog.json": '{"items": 1}\n'},  # 7: a test names it
    {"data/settings.json": '{"mode": 1}\n'},  # 8: only code names it
    {"PROGRESS.md": "# Progress\n\n- one\n"},  # 9: nothing names it
    {  # 10: rule 4, and a tests/ helper
        "tests/fixtures/sample.json": '{"a": 1}\n',
        "tests/fixtures/helper.py": "HELPER = 2\n",
    },
    {"scripts/select_tests.py": "SELECTOR = 2\n"},  # 11: the selector itself
    {"tests/test_old.py": None},  # 12: a test file deleted
    {"notes/old.txt": None},  # 13: a data file deleted, named by nothing
    {"scripts/tool.py": "TOOL = 2\n"},  # 14: a script
]

#: (files, ad1270f, conservative, optimistic, s2) per planted merge, in order.
#: s2 (AD-1391 S2a) is the conservative column, except merge 8: only code
#: names data/settings.json, and open tracking with children clears that.
EXPECTED: tuple[tuple[int, str, str, str, str], ...] = (
    (1, "selectable", "selectable", "selectable", "selectable"),
    (
        1,
        "selectable",
        "process-code,unknown-module",
        "process-code",
        "process-code,unknown-module",
    ),
    (
        1,
        "selectable",
        "storage-code,unknown-module",
        "storage-code",
        "storage-code,unknown-module",
    ),
    (
        1,
        "selectable",
        "dynamic-import,unknown-module",
        "dynamic-import",
        "dynamic-import,unknown-module",
    ),
    (1, "unknown-module", "blast-radius", "blast-radius", "blast-radius"),
    (1, "blast-radius", "hub", "selectable", "hub"),
    (1, "unknown-module", "selectable", "selectable", "selectable"),
    (1, "unknown-module", "data-read-by-code", "selectable", "selectable"),
    (1, "unknown-module", "selectable", "selectable", "selectable"),
    (
        2,
        "unknown-module",
        "data-unmapped,unknown-module",
        "data-unmapped",
        "data-unmapped,unknown-module",
    ),
    (
        1,
        "selector-self-change,unknown-module",
        "selector-self-change,unknown-module",
        "selector-self-change,unknown-module",
        "selector-self-change,unknown-module",
    ),
    (1, "change-deleted", "change-deleted", "selectable", "change-deleted"),
    (1, "change-deleted,unknown-module", "selectable", "selectable", "selectable"),
    (1, "unknown-module", "unknown-module", "unknown-module", "unknown-module"),
)

SUMMARY: tuple[str, ...] = (
    "unparsed .py files at tip: 0",
    "reasons ad1270f: blast-radius=1 change-deleted=2 selector-self-change=1 "
    "unknown-module=8",
    "reasons conservative: blast-radius=1 change-deleted=1 data-read-by-code=1 "
    "data-unmapped=1 dynamic-import=1 hub=1 process-code=1 "
    "selector-self-change=1 storage-code=1 unknown-module=6",
    "reasons optimistic: blast-radius=1 data-unmapped=1 dynamic-import=1 "
    "process-code=1 selector-self-change=1 storage-code=1 unknown-module=2",
    "reasons s2: blast-radius=1 change-deleted=1 data-unmapped=1 "
    "dynamic-import=1 hub=1 process-code=1 selector-self-change=1 "
    "storage-code=1 unknown-module=6",
    "AD-1270f rules: full 10/14",
    "S1 conservative (hubs full): full 10/14 (71.4%)",
    "S1 optimistic (hubs measured): full 7/14 (50.0%)",
    "S2 projection (open tracking with children): full 9/14 (64.3%)",
)


def _argv(repo: Path, tip: str, *, expect: str = "10/14", min_merges: int = 5) -> list[str]:
    return [
        "--repo", str(repo),
        "--tip", tip,
        "--since", "2026-11-10",
        "--expect-ad1270f", expect,
        "--min-merges", str(min_merges),
    ]


def _lines(output: bytes) -> list[str]:
    return output.decode("ascii").split("\n")


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str, list[str]]:
    repo = tmp_path_factory.mktemp("planted")
    tip, merges = _build(repo, BASE, CHANGES)
    return repo, tip, merges


@pytest.fixture(scope="module")
def planted_run(probe: ModuleType, planted: tuple[Path, str, list[str]]) -> tuple[bytes, int]:
    repo, tip, _ = planted
    return probe.run(_argv(repo, tip))


def test_the_probe_reads_every_planted_merge_exactly(
    probe: ModuleType, planted: tuple[Path, str, list[str]], planted_run: tuple[bytes, int]
) -> None:
    _, tip, merges = planted
    assert len(merges) == len(EXPECTED) == 14
    rows = [
        f"{sha} pr=#{100 + number} files={files} ad1270f={ad1270f} "
        f"conservative={conservative} optimistic={optimistic} s2={s2}"
        for number, (sha, (files, ad1270f, conservative, optimistic, s2)) in enumerate(
            zip(merges, EXPECTED), start=1
        )
    ]
    expected = [
        f"selection-probe {probe.selector.SELECTOR_VERSION} tip={tip} "
        "since=2026-11-10 merges=14",
        *rows,
        *SUMMARY,
        "DECISION-GATE threshold 70%: INDETERMINATE",
        "S2-GATE threshold 70%: PROCEED",
    ]
    assert planted_run == (("\n".join(expected) + "\n").encode("ascii"), 0)


def test_two_runs_on_the_same_objects_are_byte_identical(
    probe: ModuleType, planted: tuple[Path, str, list[str]], planted_run: tuple[bytes, int]
) -> None:
    repo, tip, _ = planted
    assert probe.run(_argv(repo, tip)) == planted_run


@pytest.mark.parametrize(
    ("conservative", "optimistic", "merges", "reading"),
    [
        (7, 7, 10, "PROCEED"),  # exactly 70% conservative
        (8, 8, 10, "STOP"),
        (8, 7, 10, "INDETERMINATE"),  # exactly 70% optimistic is not STOP
        (7, 8, 10, "PROCEED"),
    ],
)
def test_the_decision_gate_compares_integers(
    probe: ModuleType, conservative: int, optimistic: int, merges: int, reading: str
) -> None:
    assert probe.decision(conservative, optimistic, merges) == reading


@pytest.mark.parametrize(
    ("full", "merges", "text"),
    [
        (10, 14, "71.4%"),
        (7, 14, "50.0%"),
        (1, 16, "6.3%"),  # 6.25 rounds half up
        (79, 79, "100.0%"),
        (0, 0, "0.0%"),
    ],
)
def test_percent_rounds_half_up_in_integers(
    probe: ModuleType, full: int, merges: int, text: str
) -> None:
    assert probe.percent(full, merges) == text


def test_too_few_merges_fails_premise_two(
    probe: ModuleType, planted: tuple[Path, str, list[str]]
) -> None:
    repo, tip, _ = planted
    output, code = probe.run(_argv(repo, tip, min_merges=15))
    lines = _lines(output)
    assert code == 2
    assert lines[-3:] == [
        "S2 projection (open tracking with children): full 9/14 (64.3%)",
        "PREMISE FAILED: 14 merges since 2026-11-10, fewer than --min-merges 15",
        "",
    ]
    assert not any(line.startswith(("DECISION-GATE", "S2-GATE")) for line in lines)


def test_a_wrong_ad1270f_figure_fails_premise_three(
    probe: ModuleType, planted: tuple[Path, str, list[str]]
) -> None:
    repo, tip, _ = planted
    output, code = probe.run(_argv(repo, tip, expect="9/14"))
    lines = _lines(output)
    assert code == 2
    assert lines[-2:] == [
        "PREMISE FAILED: the ad1270f column reads full 10/14, expected 9/14",
        "",
    ]
    assert not any(line.startswith("DECISION-GATE") for line in lines)


def test_a_ref_or_a_tree_as_tip_fails_premise_one(
    probe: ModuleType, planted: tuple[Path, str, list[str]]
) -> None:
    repo, tip, _ = planted
    assert probe.run(_argv(repo, "main")) == (
        b"PREMISE FAILED: tip main is not a full 40-hex commit sha\n",
        2,
    )
    tree = _git(repo, "rev-parse", f"{tip}^{{tree}}")
    assert probe.run(_argv(repo, tree)) == (
        f"PREMISE FAILED: tip {tree} is not a commit\n".encode("ascii"),
        2,
    )


def test_a_missing_blob_fails_premise_six(probe: ModuleType, tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    tip, _ = _build(
        repo,
        {"src/probos/alpha.py": "VALUE = 1\n", "src/probos/beta.py": "BETA = 1\n"},
        [{"src/probos/alpha.py": "VALUE = 2\n"}],
    )
    blob = _git(repo, "rev-parse", f"{tip}:src/probos/beta.py")
    loose = repo / ".git" / "objects" / blob[:2] / blob[2:]
    os.chmod(loose, stat.S_IREAD | stat.S_IWRITE)  # Windows: loose objects are read-only
    loose.unlink()
    assert probe.run(_argv(repo, tip, expect="0/1", min_merges=1)) == (
        f"PREMISE FAILED: git cat-file --batch printed missing for {blob}\n".encode("ascii"),
        2,
    )


def test_premises_four_and_five_fail_in_order(probe: ModuleType, tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    tip, _ = _build(repo, {"scripts/tool.py": "TOOL = 1\n"}, [{"scripts/tool.py": "TOOL = 2\n"}])
    output, code = probe.run(_argv(repo, tip, expect="1/1", min_merges=1))
    assert code == 2
    assert _lines(output)[-7:] == [
        "AD-1270f rules: full 1/1",
        "S1 conservative (hubs full): full 1/1 (100.0%)",
        "S1 optimistic (hubs measured): full 1/1 (100.0%)",
        "S2 projection (open tracking with children): full 1/1 (100.0%)",
        "PREMISE FAILED: no merge's conservative reasons hold process-code, "
        "storage-code, data-read-by-code or data-unmapped",
        "PREMISE FAILED: no merge is selectable under the optimistic figure",
        "",
    ]


def test_premise_five_reads_the_optimistic_column(probe: ModuleType, tmp_path: Path) -> None:
    # Every merge is full under the conservative figure and one is selectable
    # under the optimistic one: a legitimate reading, so the run prints it.
    repo = tmp_path / "repo"
    tip, merges = _build(
        repo,
        {
            "src/probos/loader.py": 'SETTINGS = "data/settings.json"\n',
            "data/settings.json": "{}\n",
            "scripts/tool.py": "TOOL = 1\n",
        },
        [
            {"data/settings.json": '{"mode": 1}\n'},  # only code names it
            {"scripts/tool.py": "TOOL = 2\n"},  # a script
        ],
    )
    expected = [
        f"selection-probe {probe.selector.SELECTOR_VERSION} tip={tip} "
        "since=2026-11-10 merges=2",
        f"{merges[0]} pr=#101 files=1 ad1270f=unknown-module "
        "conservative=data-read-by-code optimistic=selectable s2=selectable",
        f"{merges[1]} pr=#102 files=1 ad1270f=unknown-module "
        "conservative=unknown-module optimistic=unknown-module s2=unknown-module",
        "unparsed .py files at tip: 0",
        "reasons ad1270f: unknown-module=2",
        "reasons conservative: data-read-by-code=1 unknown-module=1",
        "reasons optimistic: unknown-module=1",
        "reasons s2: unknown-module=1",
        "AD-1270f rules: full 2/2",
        "S1 conservative (hubs full): full 2/2 (100.0%)",
        "S1 optimistic (hubs measured): full 1/2 (50.0%)",
        "S2 projection (open tracking with children): full 1/2 (50.0%)",
        "DECISION-GATE threshold 70%: INDETERMINATE",
        "S2-GATE threshold 70%: PROCEED",
    ]
    assert probe.run(_argv(repo, tip, expect="2/2", min_merges=2)) == (
        ("\n".join(expected) + "\n").encode("ascii"),
        0,
    )


def test_git_reads_only_the_modules_hostile_configuration(tmp_path: Path) -> None:
    # Dropping either variable from hostile_git_configuration lets the user's
    # or the machine's file in, and the marker is not found.
    assert _git(tmp_path, "config", "--global", "--get", "probos.isolation") == "global"
    assert _git(tmp_path, "config", "--system", "--get", "probos.isolation") == "system"
    inherited = sorted(key for key in os.environ if key.startswith("GIT_"))
    assert inherited == ["GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"]


def test_hub_patterns_are_the_selectors_last_five(probe: ModuleType) -> None:
    # S1c deletes the hubs from the selector; this test and HUB_PATTERNS change then.
    patterns = probe.selector.BLAST_RADIUS_PATTERNS
    assert probe.HUB_PATTERNS == patterns[-5:]
    assert probe.NON_HUB_PATTERNS + probe.HUB_PATTERNS == patterns


@pytest.mark.parametrize(
    "path", ["scripts/selection_probe.py", "tests/test_ad1391_selection_probe.py"]
)
def test_the_selector_treats_the_probe_and_its_tests_as_itself(
    probe: ModuleType, path: str
) -> None:
    patterns = probe.selector.SELECTOR_SELF_PATTERNS
    assert probe.selector.matches_any(path, patterns) == path


# ---------------------------------------------------------------------------
# AD-1391 S2a (#1968): the S2 gate and the four recorded probe findings
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("full", "merges", "reading"),
    [
        (7, 10, "PROCEED"),  # exactly 70% is at or below the line
        (8, 10, "STOP"),
        (55, 79, "PROCEED"),  # the pinned window: 69.6%
        (56, 79, "STOP"),  # 70.9%
        (0, 1, "PROCEED"),
    ],
)
def test_the_s2_gate_compares_integers(
    probe: ModuleType, full: int, merges: int, reading: str
) -> None:
    assert probe.s2_decision(full, merges) == reading


def test_repository_variables_cover_every_one_git_lists(
    probe: ModuleType, planted: tuple[Path, str, list[str]]
) -> None:
    # Finding (a): a subset, so a git that lists fewer (or the older
    # GIT_INTERNAL_SUPER_PREFIX) passes, and one that adds a variable fails.
    listed = _git(planted[0], "rev-parse", "--local-env-vars").split()
    assert listed, "premise: git lists its repository-local variables"
    assert set(listed) <= set(probe.REPOSITORY_VARIABLES)


def test_git_environment_drops_only_the_repository_variables(probe: ModuleType) -> None:
    environ = {name: "x" for name in probe.REPOSITORY_VARIABLES}
    environ.update(PATH="p", GIT_CONFIG_GLOBAL="g", GIT_CONFIG_SYSTEM="s")
    assert probe.git_environment(environ) == {
        "PATH": "p",
        "GIT_CONFIG_GLOBAL": "g",
        "GIT_CONFIG_SYSTEM": "s",
    }


@pytest.mark.parametrize(
    ("variable", "target"),
    [
        ("GIT_DIR", ".git"),
        ("GIT_COMMON_DIR", ".git"),
        ("GIT_OBJECT_DIRECTORY", ".git/objects"),
    ],
)
def test_an_inherited_repository_variable_does_not_redirect_the_probe(
    probe: ModuleType,
    planted: tuple[Path, str, list[str]],
    planted_run: tuple[bytes, int],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    target: str,
) -> None:
    # Finding (a): without the probe's own environment, git -C <repo> reads
    # the other repository and the tip is not a commit there.
    other = tmp_path / "other"
    other.mkdir()
    _git(other, "init", "-q", "--object-format=sha1")
    repo, tip, _ = planted
    monkeypatch.setenv(variable, str(other / target))
    assert probe.run(_argv(repo, tip)) == planted_run


def test_git_reads_no_configuration_file_but_the_modules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Finding (c): the marker test shows the two files are read; this shows
    # nothing else is (Git for Windows before 2.24.0 also read
    # %PROGRAMDATA%\Git\config). The ceiling keeps git out of any repository
    # above tmp_path, so no local configuration is listed.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    listing = _git(tmp_path, "config", "--list", "--show-origin", "-z")
    origins = [item for item in listing.split("\0")[0::2] if item]
    assert origins, "premise: the module's files hold settings"
    assert all(origin.startswith(("file:", "command line:")) for origin in origins)
    files = {
        Path(origin[len("file:") :]).resolve()
        for origin in origins
        if origin.startswith("file:")
    }
    assert files == {
        Path(os.environ["GIT_CONFIG_GLOBAL"]).resolve(),
        Path(os.environ["GIT_CONFIG_SYSTEM"]).resolve(),
    }


def test_the_module_configuration_is_undone_after_the_module(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Finding (d): the fixture's teardown restores the environment it found,
    # a GIT_ variable it removed included.
    monkeypatch.setenv("GIT_PROBOS_SENTINEL", "outer")
    before = dict(os.environ)
    fixture = hostile_git_configuration.__wrapped__(tmp_path_factory)
    next(fixture)
    inside = dict(os.environ)
    assert "GIT_PROBOS_SENTINEL" not in inside
    assert inside["GIT_CONFIG_GLOBAL"] != before["GIT_CONFIG_GLOBAL"]
    with pytest.raises(StopIteration):
        next(fixture)
    assert dict(os.environ) == before
