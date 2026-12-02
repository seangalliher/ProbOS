"""AD-1391 S1b2 (#1968): replay past merges through the selector's rules.

For every first-parent ``Merge pull request #`` merge of a pinned tip since a
date, the probe classifies the merge's own change (first parent to merge) in
four columns and counts how many would run the full suite:

* ``ad1270f``: a frozen copy of the orchestrator's ``fallback_rate.py``
  "current path rules" (AD-1270f's patterns at ``53fb5cfd``). It reproduces
  that measurement, and ``--expect-ad1270f`` checks that it does.
* ``conservative``: S1's map-independent rules, with every map-dependent
  unknown counted against selection: a hub module, a data path only code
  names, a ``.py`` deleted or renamed inside ``tests/``, an added
  ``src/probos`` module and a changed ``tests/`` helper.
* ``optimistic``: S1's map-independent rules only.
* ``s2`` (AD-1391 S2a): the conservative column with rule 3 under S2's open
  tracking with child processes (``children_covered``): a data path that only
  code names is selectable, unless it is under ``tests/`` (rule 4).

The S1 columns call the selector's own functions (``select_tests.py``, loaded
by path from this directory), so the probe cannot drift from the rules it
projects. Open tracking is taken as present and empty (``data_readers={}``),
and a modified ``src/probos`` module as measured with contexts: the
import-time-only case needs a map.

Read-only, git objects only: the probe imports only the standard library,
never reads the working tree, and gives byte-identical output for the same
objects and tip. Git runs without the variables that point it at another
repository (``REPOSITORY_VARIABLES``), so ``--repo`` decides what is read. A
failed premise prints ``PREMISE FAILED: <reason>`` and exits 2, and no gate is
then printed. The gate (70%) reads PROCEED when the conservative figure is at
most 70%, STOP when the optimistic figure is above it, and INDETERMINATE
otherwise. The S2 gate (pre-registered by the Architect's reading of
2026-11-30) reads PROCEED when the ``s2`` figure is at most 70% and STOP
otherwise; STOP means S2's capture is not built.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Iterable, Mapping, Sequence


def _load_selector() -> ModuleType:
    """Load ``select_tests.py`` from this directory by path, as the selector
    loads ``_gate_timing``: ``python -P`` and a path-loaded test have no
    ``scripts/`` on ``sys.path``."""
    name = "select_tests"
    path = Path(__file__).resolve().with_name("select_tests.py")
    cached = sys.modules.get(name)
    cached_file = getattr(cached, "__file__", None)
    if cached is not None and cached_file and Path(cached_file).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"the selector cannot be loaded: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


selector = _load_selector()

#: AD-1270f's always-full patterns as ``fallback_rate.py`` applied them
#: (``git show 53fb5cfd:scripts/select_tests.py``, lines 217-233). Frozen on
#: purpose: this column reproduces that measurement and must not move with the
#: selector.
AD1270F_BLAST_RADIUS_PATTERNS: tuple[str, ...] = (
    "src/probos/runtime.py",
    "src/probos/startup/*",
    "src/probos/config.py",
    "src/probos/config_models/*.py",
    "src/probos/config_profiles.py",
    "config/profiles/*",
    "src/probos/types.py",
    "src/probos/*protocol*.py",
    "src/probos/*event*.py",
    "pyproject.toml",
    "requirements*.txt",
    "*conftest.py",
    "scripts/run_test_gate.py",
    "scripts/_gate_pytest_plugin.py",
    "scripts/_gate_process_supervisor.py",
)
#: The same file, lines 237-242.
AD1270F_SELECTOR_SELF_PATTERNS: tuple[str, ...] = (
    "scripts/select_tests.py",
    "tests/test_ad1270f_impact_selector.py",
    "docs/development/test-selection-shadow-ledger.jsonl",
    "logs/gates/testmap-*.json",
)

#: The five hub entries at the end of ``select_tests.BLAST_RADIUS_PATTERNS``.
#: When S1c deletes them from the selector, this tuple and
#: ``test_hub_patterns_are_the_selectors_last_five`` are the one place to change.
HUB_PATTERNS: tuple[str, ...] = (
    "src/probos/runtime.py",
    "src/probos/startup/*",
    "src/probos/types.py",
    "src/probos/*protocol*.py",
    "src/probos/*event*.py",
)
NON_HUB_PATTERNS: tuple[str, ...] = tuple(
    pattern
    for pattern in selector.BLAST_RADIUS_PATTERNS
    if pattern not in HUB_PATTERNS
)

#: S1's new tiers. Premise 4: at least one fires on the window's merges.
S1_TIER_RULES: frozenset[str] = frozenset(
    {"process-code", "storage-code", "data-read-by-code", "data-unmapped"}
)
THRESHOLD_PERCENT = 70
MERGE_PREFIX = "Merge pull request #"
SOURCE_PREFIX = "src/probos/"
_FULL_SHA = re.compile(r"[0-9a-f]{40}")

#: Variables that point git at another repository, object store, index or
#: configuration: ``git rev-parse --local-env-vars`` on git 2.53.0, plus
#: ``GIT_INTERNAL_SUPER_PREFIX``, which older gits list. An inherited one would
#: override ``-C <repo>`` (AD-1391 S2a, finding (a) of the S1 reviews).
REPOSITORY_VARIABLES: tuple[str, ...] = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIR",
    "GIT_GRAFT_FILE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_INTERNAL_SUPER_PREFIX",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_OBJECT_DIRECTORY",
    "GIT_PREFIX",
    "GIT_REPLACE_REF_BASE",
    "GIT_SHALLOW_FILE",
    "GIT_WORK_TREE",
)


def git_environment(environ: Mapping[str, str]) -> dict[str, str]:
    """``environ`` without :data:`REPOSITORY_VARIABLES`, for the probe's git."""
    return {
        key: value for key, value in environ.items() if key not in REPOSITORY_VARIABLES
    }


class ProbeError(Exception):
    """A premise the run cannot go on without (1 or 6): no row can be trusted."""


# ---------------------------------------------------------------------------
# Git objects (read-only)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tree:
    """One commit's tracked paths, and the blob sha of each file."""

    paths: tuple[str, ...]
    blobs: dict[str, str]


class GitObjects:
    """Reads one repository's objects through git. Never the working tree."""

    def __init__(self, repo: Path) -> None:
        self.repo = repo

    def run(self, *arguments: str, stdin: bytes | None = None) -> bytes:
        try:
            completed = subprocess.run(
                ["git", "-C", str(self.repo), *arguments],
                input=stdin,
                capture_output=True,
                check=False,
                env=git_environment(os.environ),
            )
        except OSError as exc:
            raise ProbeError(f"git cannot be run: {type(exc).__name__}") from exc
        if completed.returncode != 0:
            raise ProbeError(f"git {arguments[0]} exited {completed.returncode}")
        return completed.stdout

    def text(self, *arguments: str) -> str:
        """Output decoded as the selector decodes git output."""
        return self.run(*arguments).decode("utf-8", "replace")

    def tree(self, revision: str) -> Tree:
        paths: list[str] = []
        blobs: dict[str, str] = {}
        listing = self.run("ls-tree", "-r", "-z", "--full-tree", revision)
        for record in listing.split(b"\0"):
            if not record:
                continue
            meta, _, name = record.partition(b"\t")
            fields = meta.decode("ascii", "replace").split()
            path = name.decode("utf-8", "replace")
            paths.append(path)
            if len(fields) == 3 and fields[1] == "blob":
                blobs[path] = fields[2]
        return Tree(tuple(sorted(paths)), blobs)

    def blobs(self, shas: Sequence[str]) -> dict[str, bytes]:
        """The contents of ``shas`` through one ``git cat-file --batch``. A
        ``missing`` reply fails premise 6."""
        if not shas:
            return {}
        request = "".join(f"{sha}\n" for sha in shas).encode("ascii")
        output = self.run("cat-file", "--batch", stdin=request)
        found: dict[str, bytes] = {}
        position = 0
        for sha in shas:
            end = output.find(b"\n", position)
            header = (
                output[position:end].decode("ascii", "replace").split()
                if end >= 0
                else []
            )
            if header == [sha, "missing"]:
                raise ProbeError(f"git cat-file --batch printed missing for {sha}")
            if len(header) != 3 or header[0] != sha or not header[2].isdigit():
                raise ProbeError(f"git cat-file --batch returned no object for {sha}")
            size = int(header[2])
            found[sha] = output[end + 1 : end + 1 + size]
            position = end + 2 + size
        return found


@dataclass(frozen=True)
class Merge:
    sha: str
    parent: str
    pr: str


def list_merges(git: GitObjects, tip: str, since: int) -> list[Merge]:
    """First-parent ``Merge pull request #`` merges of ``tip`` committed at or
    after ``since`` (epoch seconds), oldest first. Filtered here on ``%ct``,
    never with ``git log --since``, which fills a bare date with the current
    time of day."""
    merges: list[Merge] = []
    log = git.text(
        "log",
        "--no-show-signature",
        "--first-parent",
        "--format=%H%x09%P%x09%ct%x09%s",
        tip,
    )
    for line in log.split("\n"):
        if not line:
            continue
        fields = line.split("\t", 3)
        if len(fields) != 4 or not fields[2].isdigit():
            raise ProbeError("git log printed a line the probe cannot read")
        sha, parents, stamp, subject = fields
        if not subject.startswith(MERGE_PREFIX) or not parents or int(stamp) < since:
            continue
        pr = subject[len(MERGE_PREFIX) :].split(" ", 1)[0]
        merges.append(Merge(sha, parents.split(" ")[0], pr))
    merges.reverse()
    return merges


# ---------------------------------------------------------------------------
# Contents, read as the selector reads files
# ---------------------------------------------------------------------------


def _source(content: bytes) -> str:
    """``content`` as the selector reads a file (``Path.read_text``): UTF-8
    with universal newlines. Raises ``UnicodeDecodeError``."""
    return content.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _path_names(content: bytes) -> selector.PathNames | None:
    try:
        return selector.path_names(_source(content))
    except UnicodeDecodeError:
        return None  # unreadable: it may name anything, as in build_name_index


def name_index_at(
    git: GitObjects,
    tree: Tree,
    cache: dict[str, selector.PathNames | None],
    also: Iterable[str] = (),
) -> tuple[selector.NameIndex, dict[str, bytes]]:
    """The selector's name index of ``tree``, built from blobs.

    ``cache`` holds each ``.py`` blob's names by sha, so a blob is parsed once
    per run. ``also`` names more blobs to fetch; the fetched contents are
    returned with the index.
    """
    python = {path: blob for path, blob in tree.blobs.items() if path.endswith(".py")}
    wanted = sorted({blob for blob in python.values() if blob not in cache} | set(also))
    contents = git.blobs(wanted)
    for blob in wanted:
        if blob not in cache:
            cache[blob] = _path_names(contents[blob])
    files = {path: cache[blob] for path, blob in python.items()}
    return selector.name_index(tree.paths, files), contents


# ---------------------------------------------------------------------------
# The four columns
# ---------------------------------------------------------------------------


def ad1270f_reasons(
    entries: Sequence[selector.ChangeEntry], measured: frozenset[str]
) -> tuple[str, ...]:
    """``fallback_rate.py``'s "current path rules" for one merge, unchanged.

    Every deletion and rename fires. The new-side path is checked against
    AD-1270f's patterns, and is ``unknown-module`` unless it is a
    ``src/probos`` ``.py`` tracked at the tip or a ``tests/`` ``.py``.
    """
    reasons: set[str] = set()
    for entry in entries:
        if entry.status == "D":
            reasons.add("change-deleted")
        if entry.status in {"R", "C"}:
            reasons.add("change-renamed")
        if selector.matches_any(entry.path, AD1270F_BLAST_RADIUS_PATTERNS) is not None:
            reasons.add("blast-radius")
        if selector.matches_any(entry.path, AD1270F_SELECTOR_SELF_PATTERNS) is not None:
            reasons.add("selector-self-change")
        relatable = entry.path in measured or (
            entry.path.startswith("tests/") and entry.path.endswith(".py")
        )
        if not relatable:
            reasons.add("unknown-module")
    return tuple(sorted(reasons))


def _inside_tests(entry: selector.ChangeEntry) -> bool:
    """Both sides of the entry are under ``tests/`` (S1c's drift set)."""
    return entry.path.startswith("tests/") and (
        entry.old_path or entry.path
    ).startswith("tests/")


def s1_reasons(
    entries: Sequence[selector.ChangeEntry],
    sources: dict[str, tuple[str | None, str]],
    index: selector.NameIndex,
    *,
    optimistic: bool,
    children: bool = False,
) -> tuple[str, ...]:
    """S1's reason ids for one merge, from the selector's own functions.

    ``sources`` maps each changed, non-deleted ``.py`` path to its new content
    (``None`` and the error when it cannot be decoded); ``index`` is the
    merge's name index. The conservative column counts every map-dependent
    unknown as full, the optimistic one none (module docstring). ``hub`` is
    the probe's own id for a hub pattern, not a selector rule id.
    ``children`` reads rule 3 under open tracking with child processes (the
    ``s2`` column, AD-1391 S2a).
    """
    reasons: set[str] = set()
    for entry in entries:
        if optimistic and _inside_tests(entry):
            continue  # S1c's drift set relates it
        reasons.update(rule for rule, _ in selector.change_findings(entry))
    added = {entry.path for entry in entries if entry.status in {"A", "R", "C"}}
    present = {entry.path for entry in entries if entry.status != "D"}
    paths = selector.changed_paths(entries)
    for path in paths:
        if selector.matches_any(path, NON_HUB_PATTERNS) is not None:
            reasons.add("blast-radius")
        if not optimistic and selector.matches_any(path, HUB_PATTERNS) is not None:
            reasons.add("hub")
        if selector.matches_any(path, selector.SELECTOR_SELF_PATTERNS) is not None:
            reasons.add("selector-self-change")
        if not path.endswith(".py"):
            continue
        if path.startswith(SOURCE_PREFIX):
            if not optimistic and path in added:
                reasons.add("unknown-module")  # S1c's module-level rule
        elif path.startswith("tests/"):
            if not optimistic and path in present and not selector.is_test_file(path):
                reasons.add("unknown-module")  # S1c's importer hop
        else:
            reasons.add("unknown-module")
    for path, (source, error) in sorted(sources.items()):
        reasons.update(rule for rule, _ in selector.code_findings(path, source, error))
    for path in selector.data_paths(paths):
        rule = selector.classify_data_path(
            path, index, {}, children_covered=children
        ).rule
        if optimistic and rule == "data-read-by-code":
            continue  # S2's open tracking relates it
        if rule:
            reasons.add(rule)
    return tuple(sorted(reasons))


@dataclass(frozen=True)
class Row:
    merge: Merge
    files: int
    ad1270f: tuple[str, ...]
    conservative: tuple[str, ...]
    optimistic: tuple[str, ...]
    s2: tuple[str, ...]


def measure_merge(
    git: GitObjects,
    merge: Merge,
    measured: frozenset[str],
    cache: dict[str, selector.PathNames | None],
) -> Row:
    """One merge's row: its first-parent diff, classified in four columns."""
    entries = selector.parse_name_status(
        git.text("diff", "--name-status", "-M", "-z", merge.parent, merge.sha)
    )
    tree = git.tree(merge.sha)
    changed = sorted(
        {
            entry.path
            for entry in entries
            if entry.status != "D" and entry.path.endswith(".py")
        }
    )
    if any(path not in tree.blobs for path in changed):
        raise ProbeError(f"the diff of {merge.sha} names a .py file its tree does not hold")
    index, contents = name_index_at(
        git, tree, cache, [tree.blobs[path] for path in changed]
    )
    sources: dict[str, tuple[str | None, str]] = {}
    for path in changed:
        try:
            sources[path] = (_source(contents[tree.blobs[path]]), "")
        except UnicodeDecodeError as exc:
            sources[path] = (None, str(exc))
    return Row(
        merge,
        len(entries),
        ad1270f_reasons(entries, measured),
        s1_reasons(entries, sources, index, optimistic=False),
        s1_reasons(entries, sources, index, optimistic=True),
        s1_reasons(entries, sources, index, optimistic=False, children=True),
    )


# ---------------------------------------------------------------------------
# Figures, premises and the decision gate
# ---------------------------------------------------------------------------


def percent(full: int, merges: int) -> str:
    """``full`` of ``merges`` as a percentage, rounded half up to one decimal,
    in integer arithmetic."""
    if merges == 0:
        return "0.0%"
    tenths = (2000 * full + merges) // (2 * merges)
    return f"{tenths // 10}.{tenths % 10}%"


def decision(conservative_full: int, optimistic_full: int, merges: int) -> str:
    """The 70% gate, compared in integers."""
    if 100 * conservative_full <= THRESHOLD_PERCENT * merges:
        return "PROCEED"
    if 100 * optimistic_full > THRESHOLD_PERCENT * merges:
        return "STOP"
    return "INDETERMINATE"


def s2_decision(full: int, merges: int) -> str:
    """The pre-registered S2 gate (AD-1391 S2a), compared in integers: at or
    below 70% of the merges full, S2's capture is built; above it, it is not."""
    return "PROCEED" if 100 * full <= THRESHOLD_PERCENT * merges else "STOP"


def _ids(reasons: tuple[str, ...]) -> str:
    return ",".join(reasons) or "selectable"


def _reasons_line(column: str, columns: Sequence[tuple[str, ...]]) -> str:
    counts = Counter(rule for reasons in columns for rule in reasons)
    body = " ".join(f"{rule}={counts[rule]}" for rule in sorted(counts))
    return f"reasons {column}: {body or 'none'}"


def report(
    repo: Path, tip: str, since: date, expect: tuple[int, int], min_merges: int
) -> tuple[list[str], int]:
    """The probe's output lines and exit code (module docstring)."""
    if not _FULL_SHA.fullmatch(tip):
        return [f"PREMISE FAILED: tip {tip} is not a full 40-hex commit sha"], 2
    git = GitObjects(repo)
    try:
        git.run("rev-parse", "--verify", "--quiet", f"{tip}^{{commit}}")
    except ProbeError:
        return [f"PREMISE FAILED: tip {tip} is not a commit"], 2
    start = int(
        datetime(since.year, since.month, since.day, tzinfo=timezone.utc).timestamp()
    )
    cache: dict[str, selector.PathNames | None] = {}
    try:
        tip_tree = git.tree(tip)
        measured = frozenset(
            path
            for path in tip_tree.paths
            if path.startswith(SOURCE_PREFIX) and path.endswith(".py")
        )
        rows = [
            measure_merge(git, merge, measured, cache)
            for merge in list_merges(git, tip, start)
        ]
        unparsed = len(name_index_at(git, tip_tree, cache)[0].unreadable())
    except ProbeError as exc:
        return [f"PREMISE FAILED: {exc}"], 2

    count = len(rows)
    full_ad1270f = sum(1 for row in rows if row.ad1270f)
    full_conservative = sum(1 for row in rows if row.conservative)
    full_optimistic = sum(1 for row in rows if row.optimistic)
    full_s2 = sum(1 for row in rows if row.s2)
    lines = [
        f"selection-probe {selector.SELECTOR_VERSION} tip={tip} "
        f"since={since.isoformat()} merges={count}"
    ]
    lines.extend(
        f"{row.merge.sha} pr=#{row.merge.pr} files={row.files} "
        f"ad1270f={_ids(row.ad1270f)} conservative={_ids(row.conservative)} "
        f"optimistic={_ids(row.optimistic)} s2={_ids(row.s2)}"
        for row in rows
    )
    lines.append(f"unparsed .py files at tip: {unparsed}")
    lines.append(_reasons_line("ad1270f", [row.ad1270f for row in rows]))
    lines.append(_reasons_line("conservative", [row.conservative for row in rows]))
    lines.append(_reasons_line("optimistic", [row.optimistic for row in rows]))
    lines.append(_reasons_line("s2", [row.s2 for row in rows]))
    lines.append(f"AD-1270f rules: full {full_ad1270f}/{count}")
    lines.append(
        f"S1 conservative (hubs full): full {full_conservative}/{count} "
        f"({percent(full_conservative, count)})"
    )
    lines.append(
        f"S1 optimistic (hubs measured): full {full_optimistic}/{count} "
        f"({percent(full_optimistic, count)})"
    )
    lines.append(
        f"S2 projection (open tracking with children): full {full_s2}/{count} "
        f"({percent(full_s2, count)})"
    )

    failed: list[str] = []
    if count < min_merges:
        failed.append(
            f"{count} merges since {since.isoformat()}, fewer than "
            f"--min-merges {min_merges}"
        )
    if (full_ad1270f, count) != expect:
        failed.append(
            f"the ad1270f column reads full {full_ad1270f}/{count}, "
            f"expected {expect[0]}/{expect[1]}"
        )
    if not any(S1_TIER_RULES.intersection(row.conservative) for row in rows):
        failed.append(
            "no merge's conservative reasons hold process-code, storage-code, "
            "data-read-by-code or data-unmapped"
        )
    if not any(not row.optimistic for row in rows):
        failed.append("no merge is selectable under the optimistic figure")
    if failed:
        lines.extend(f"PREMISE FAILED: {reason}" for reason in failed)
        return lines, 2
    lines.append(
        f"DECISION-GATE threshold {THRESHOLD_PERCENT}%: "
        f"{decision(full_conservative, full_optimistic, count)}"
    )
    lines.append(
        f"S2-GATE threshold {THRESHOLD_PERCENT}%: {s2_decision(full_s2, count)}"
    )
    return lines, 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def _date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DD, got {value!r}") from exc


def _figure(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)/(\d+)", value)
    if match is None:
        raise argparse.ArgumentTypeError(f"expected F/M, got {value!r}")
    return int(match.group(1)), int(match.group(2))


def _at_least_one(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected an integer, got {value!r}") from exc
    if number < 1:
        raise argparse.ArgumentTypeError(f"expected at least 1, got {number}")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "AD-1391 S1b2: replay past merges through the selector's rules "
            "(read-only)."
        )
    )
    parser.add_argument("--repo", required=True, help="the repository to read")
    parser.add_argument(
        "--tip", required=True, help="a full 40-hex commit sha, never a ref"
    )
    parser.add_argument(
        "--since", required=True, type=_date, help="YYYY-MM-DD, from 00:00:00 UTC"
    )
    parser.add_argument(
        "--expect-ad1270f",
        required=True,
        type=_figure,
        help="F/M: fallback_rate.py's figure for the same tip and window",
    )
    parser.add_argument("--min-merges", type=_at_least_one, default=30)
    return parser


def run(argv: Sequence[str]) -> tuple[bytes, int]:
    """The output (ASCII bytes, newline line ends) and the exit code."""
    arguments = _parser().parse_args(list(argv))
    lines, code = report(
        Path(arguments.repo),
        arguments.tip,
        arguments.since,
        arguments.expect_ad1270f,
        arguments.min_merges,
    )
    return ("\n".join(lines) + "\n").encode("ascii", "backslashreplace"), code


def main(argv: Sequence[str] | None = None) -> int:
    output, code = run(sys.argv[1:] if argv is None else argv)
    sys.stdout.buffer.write(output)
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
