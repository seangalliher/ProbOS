"""AD-1391 P2a (#1968): the nightly bisect's search, as pure functions.

After a red night, ``scripts/nightly_gate.py`` asks which merge on main's first-parent line first
made the red night's failing tests fail. This module holds what needs no process, file or clock:
the range and the targets from the nightly ledger's rows (``choose_range``), the test files to run
(``target_files``), what one run answered from pytest's exit code and its JUnit report
(``classify_run``), and the search over an injected probe (``search``). ``nightly_gate.py`` owns
the worktree, the gate lock, the runs and the record. Standard library only.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: What a bisect can find; ``nightly_status.BISECT_OUTCOMES`` holds the same words (a test pins it).
OUTCOMES: tuple[str, ...] = (
    "culprit",
    "not-reproduced",
    "good-fails",
    "unstable",
    "inconclusive",
    "out-of-budget",
    "no-range",
    "no-targets",
    "flake-listed",
    "error",
)
#: Why a commit was asked: the red commit, the green commit, the search, the repeat.
PHASES: tuple[str, ...] = ("reproduce", "baseline", "search", "confirm")
#: What a commit answered; ``stopped`` is the time budget, not an answer.
VERDICTS: tuple[str, ...] = ("good", "bad", "unclear", "stopped")
#: The pytest exit codes the search reads (``_pytest/config/__init__.py:107-117``, pytest 9.0.3):
#: all passed, tests failed, interrupted (a collection error gives it), nothing collected.
EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INTERRUPTED = 2
EXIT_NO_TESTS = 5
_TEST_FILE = re.compile(r"tests/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.py")


@dataclass(frozen=True)
class Answer:
    """What one probe of a commit answered; ``exit_code`` None: no run, or a timeout."""

    verdict: str
    exit_code: int | None = None
    seconds: float = 0.0
    failed: tuple[str, ...] = ()
    detail: str = ""


@dataclass(frozen=True)
class Step:
    """One question the search asked."""

    commit: str
    phase: str
    answer: Answer


@dataclass(frozen=True)
class Plan:
    """A bisect to run: ``good`` passed a green night, ``bad`` is the red night's commit."""

    red_run_id: str | None
    good: str
    bad: str
    targets: tuple[str, ...]


@dataclass(frozen=True)
class Refusal:
    """Why no bisect runs: ``outcome`` is ``no-range``, ``no-targets`` or ``flake-listed``."""

    outcome: str
    detail: str
    red_run_id: str | None = None
    good: str | None = None
    bad: str | None = None
    targets: tuple[str, ...] = ()


@dataclass(frozen=True)
class Result:
    """What the search found; ``culprit`` only for the ``culprit`` outcome."""

    outcome: str
    culprit: str | None
    suspects: tuple[str, ...]
    steps: tuple[Step, ...]
    detail: str


def target_files(nodeids: Sequence[str]) -> list[str]:
    """The test files of ``nodeids``, each once, in first-seen order.

    Only a repository-relative ``tests/**.py`` path counts: an absolute path, a backslash, a
    ``.`` or ``..`` part, or a path outside ``tests/`` is dropped.
    """
    files: list[str] = []
    for nodeid in nodeids:
        path = nodeid.split("::", 1)[0]
        parts = set(path.split("/"))
        if _TEST_FILE.fullmatch(path) and not parts & {".", ".."} and path not in files:
            files.append(path)
    return files


def junit_key(nodeid: str) -> tuple[str, str]:
    """The ``(classname, name)`` pytest's JUnit report gives ``nodeid``.

    The steps of pytest's ``mangle_test_address`` (``_pytest/junitxml.py:447-455``, pytest 9.0.3),
    joined as its ``record_testreport`` joins them (``:123-124``); a test pins it to that function.
    """
    path, bracket, params = nodeid.partition("[")
    names = path.split("::")
    names[0] = re.sub(r"\.py$", "", names[0].replace("/", "."))
    names[-1] += bracket + params
    return ".".join(names[:-1]), names[-1]


def junit_failures(report: bytes, targets: Sequence[str]) -> list[str] | None:
    """The targets the report shows failed, in ``targets``' order; None when it cannot be parsed.

    A testcase failed when it has a ``failure`` or ``error`` child. A target whose file did not
    collect (its file's own testcase failed) counts as failed.
    """
    try:
        root = ET.fromstring(report)
    except (ET.ParseError, ValueError):
        return None
    failed = {
        (case.get("classname", ""), case.get("name", ""))
        for case in root.iter("testcase")
        if any(child.tag in ("failure", "error") for child in case)
    }
    return [
        nodeid
        for nodeid in targets
        if junit_key(nodeid) in failed or junit_key(nodeid.split("::", 1)[0]) in failed
    ]


def classify_run(
    exit_code: int | None, report: bytes | None, targets: Sequence[str]
) -> tuple[str, tuple[str, ...], str]:
    """One run's verdict, the targets it shows failed, and why.

    0 (all passed) and 5 (nothing collected) are good from the exit code alone: no test failed,
    so the report is not read. 1 (tests failed) and 2 (interrupted, which a collection error
    gives) are bad when the report shows a target, or its file, failed; 1 without one is good
    (another test in those files failed) and 2 without one is unclear; 1 or 2 with a missing or
    unreadable report is unclear. Any other code or a timeout (None) is unclear: a host fault
    never answers.
    """
    if exit_code in (EXIT_OK, EXIT_NO_TESTS):
        return "good", (), f"pytest exited {exit_code}"
    if exit_code in (EXIT_FAILED, EXIT_INTERRUPTED):
        failed = junit_failures(report, targets) if report is not None else None
        if failed is None:
            return "unclear", (), f"pytest exited {exit_code} and left no readable JUnit report"
        if failed:
            return "bad", tuple(failed), f"pytest exited {exit_code}; {len(failed)} target(s) failed"
        if exit_code == EXIT_FAILED:
            return "good", (), "pytest exited 1, but no target failed"
        return "unclear", (), "pytest exited 2 and no target failed"
    if exit_code is None:
        return "unclear", (), "the run timed out"
    return "unclear", (), f"pytest exited {exit_code}"


def choose_range(rows: Sequence[Mapping[str, Any]], red_run_id: str | None = None) -> Plan | Refusal:
    """The bisect a red night asks for, from the nightly ledger's valid rows in file order.

    The red row is the one whose ``run_id`` is ``red_run_id``, or the newest red row. ``bad`` is its
    commit and ``good`` the commit of the newest green row before it; the targets are its failed
    nodes that are not flake-listed.
    """
    index = None
    for position in range(len(rows) - 1, -1, -1):
        row = rows[position]
        if row.get("verdict") == "red" and red_run_id in (None, row.get("run_id")):
            index = position
            break
    if index is None:
        return Refusal("no-range", "the ledger holds no such red night", red_run_id=red_run_id)
    red = rows[index]
    run_id, bad = red.get("run_id"), red.get("commit")
    failed = red.get("failed_nodeids") or []
    if not failed:
        return Refusal("no-targets", "the red night names no failed node", red_run_id=run_id, bad=bad)
    listed = set(red.get("flake_listed") or [])
    targets = tuple(node for node in failed if node not in listed)
    if not targets:
        return Refusal(
            "flake-listed",
            "every failed node of the red night is flake-listed",
            red_run_id=run_id,
            bad=bad,
            targets=tuple(failed),
        )
    good = None
    for position in range(index - 1, -1, -1):
        if rows[position].get("verdict") == "green":
            good = rows[position].get("commit")
            break
    if good is None:
        return Refusal(
            "no-range", "no green night came before the red one", red_run_id=run_id, bad=bad,
            targets=targets,
        )
    if good == bad:
        return Refusal(
            "no-range", "the red night's commit had a green night before it", red_run_id=run_id,
            good=good, bad=bad, targets=targets,
        )
    return Plan(run_id, good, bad, targets)


def _next_index(low: int, high: int, skipped: set[int]) -> int | None:
    """The middle of (low, high), or the nearest index to it not skipped; None when none is left."""
    middle = (low + high) // 2
    for distance in range(high - low):
        for index in (middle - distance, middle + distance):
            if low < index < high and index not in skipped:
                return index
    return None


def search(good: str, candidates: Sequence[str], probe: Callable[[str, str], Answer]) -> Result:
    """The first commit of ``candidates`` at which the targets fail.

    ``candidates`` is main's first-parent line after ``good``, oldest first, ending at the red
    commit. The red commit is asked first (``reproduce``) and ``good`` second (``baseline``); then
    a binary search that skips a commit giving no answer; then the culprit and the commit before it
    are asked once more (``confirm``), so a culprit whose answers do not repeat is ``unstable`` and
    never named. A ``stopped`` answer ends the search with the commits still in doubt.
    """
    steps: list[Step] = []

    def ask(commit: str, phase: str) -> Answer:
        answer = probe(commit, phase)
        steps.append(Step(commit, phase, answer))
        return answer

    def end(outcome: str, suspects: Sequence[str], detail: str, culprit: str | None = None) -> Result:
        return Result(outcome, culprit, tuple(suspects), tuple(steps), detail)

    if not candidates:
        return end("no-range", (), "no commit between the green night and the red one")
    first = ask(candidates[-1], "reproduce")
    if first.verdict == "stopped":
        return end("out-of-budget", candidates, first.detail)
    if first.verdict == "good":
        return end("not-reproduced", (), "the targets passed at the red commit")
    if first.verdict == "unclear":
        return end("inconclusive", candidates, f"the red commit gave no answer: {first.detail}")
    base = ask(good, "baseline")
    if base.verdict == "stopped":
        return end("out-of-budget", candidates, base.detail)
    if base.verdict == "bad":
        return end("good-fails", (), "the targets fail at the green night's commit too")
    if base.verdict == "unclear":
        return end("inconclusive", candidates, f"the green commit gave no answer: {base.detail}")
    low, high = -1, len(candidates) - 1
    skipped: set[int] = set()
    while high - low > 1:
        index = _next_index(low, high, skipped)
        if index is None:
            return end(
                "inconclusive", candidates[low + 1 : high + 1],
                "every commit left in the range gave no answer",
            )
        answer = ask(candidates[index], "search")
        if answer.verdict == "stopped":
            return end("out-of-budget", candidates[low + 1 : high + 1], answer.detail)
        if answer.verdict == "bad":
            high = index
        elif answer.verdict == "good":
            low = index
        else:
            skipped.add(index)
    culprit = candidates[high]
    parent = good if low < 0 else candidates[low]
    for commit, expected in ((culprit, "bad"), (parent, "good")):
        answer = ask(commit, "confirm")
        if answer.verdict == "stopped":
            return end("out-of-budget", (culprit,), answer.detail)
        if answer.verdict == "unclear":
            return end("inconclusive", (culprit,), f"a confirmation gave no answer: {answer.detail}")
        if answer.verdict != expected:
            return end("unstable", (culprit,), f"{commit[:12]} answered {answer.verdict} on its second run")
    return end("culprit", (culprit,), "", culprit=culprit)
