"""BF-1030 (#1967): the gate flake record, the tests that failed and passed on one tested tree.

``--check`` reads the canonical gate manifests in ``logs/gates/`` (or the manifests named on the
command line) and the record, ``docs/development/gate-flake-record.json``. It lists every failure
of a node that a green run of the same ``tested_tree`` contradicts, unless the record already holds
that failure as evidence, and exits 1 when it lists one, 0 when it lists none and 2 when the record
itself is invalid. ``--write`` adds what ``--check`` lists: a node the record does not hold becomes
an ``open`` entry for the Architect to classify, and a listed node gains the pair as evidence. It
writes only when it adds something, and exits 0 (2 for an invalid record).

A run passes a node only when it is a green full gate (``wrapper_exit_code`` 0, not preflight-only)
and its controller's ``<stem>.passed.jsonl`` lists that node. The exit code shows that no node
failed, not that this node ran and passed: it may have been skipped, xfailed or xpassed. A green run
whose passed file is missing or unreadable passes no node (no evidence, never a false pair), and a
pair names the earliest green run of the tree that passed the node. Skipped without an
error: a preflight-only run, a manifest written before BF-1030 (no ``tested_tree``), one whose
``tested_tree`` is null, and one that carries a ``selection`` (a name reserved for AD-1391's
selected gate, which runs a subset). Reported, then skipped, without stopping the check: a manifest
that cannot be read or contradicts itself; JSON nested too deep to parse is unreadable too. Output
escapes a character the console's encoding lacks; the record is always written as UTF-8. Standard
library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
RECORD_PATH = REPO_ROOT / "docs" / "development" / "gate-flake-record.json"
GATES_DIR = REPO_ROOT / "logs" / "gates"
SCHEMA_VERSION = 1
STATUSES = frozenset({"open", "fixed", "watch"})
CLASSES = frozenset({"A", "B", "C", "R"})
# scripts/_gate_pytest_plugin.py writes the controller's failures, and the nodes it saw pass, beside the
# manifest under these suffixes.
FAILURES_SUFFIX = ".failures.jsonl"
PASSED_SUFFIX = ".passed.jsonl"
NEW_ENTRY_MECHANISM = "unclassified: added by scripts/gate_flake_record.py --write; the Architect classifies it"
_OBJECT_ID = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MESSAGE_LIMIT = 500
_NOT_MANIFESTS = (".receipt.json", ".collection.json")


@dataclass(frozen=True)
class Run:
    """One canonical gate run, as the flake record needs it."""

    manifest: str
    label: str
    started_at: str
    head: str
    workers: int | None
    tested_tree: str
    green: bool
    failed: tuple[str, ...]
    messages: dict[str, str] = field(default_factory=dict)
    # The controller's record of the nodes it saw pass; read only for a tree with a failure (find_pairs).
    passed_file: Path | None = None

    def side(self) -> dict[str, Any]:
        """The run as one side of an evidence pair."""
        return {
            "manifest": self.manifest,
            "label": self.label,
            "started_at": self.started_at,
            "head": self.head,
            "workers": self.workers,
        }


@dataclass
class Loaded:
    """The manifests read: the usable runs, the skipped file names and the unreadable ones with why."""

    runs: list[Run] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)


def expected_status(entry_class: str, marked: bool) -> str:
    """The status an entry's class and mark imply: R is open; otherwise watch when marked, else fixed."""
    if entry_class == "R":
        return "open"
    return "watch" if marked else "fixed"


def _side_problems(where: str, side: object, *, failed: bool) -> list[str]:
    if not isinstance(side, dict):
        return [f"{where} is not an object"]
    problems: list[str] = []
    for key in ("manifest", "label", "started_at"):
        if not isinstance(side.get(key), str) or not side[key]:
            problems.append(f"{where}.{key} is not a non-empty string")
    head = side.get("head")
    if not isinstance(head, str) or not _OBJECT_ID.match(head):
        problems.append(f"{where}.head is not a commit id")
    workers = side.get("workers")
    if workers is not None and (type(workers) is not int or workers < 1):
        problems.append(f"{where}.workers is not a positive integer or null")
    if failed and not isinstance(side.get("message"), str):
        problems.append(f"{where}.message is not a string")
    return problems


def _pair_problems(where: str, pair: object) -> list[str]:
    if not isinstance(pair, dict):
        return [f"{where} is not an object"]
    problems: list[str] = []
    tree = pair.get("tree")
    if not isinstance(tree, str) or not _OBJECT_ID.match(tree):
        problems.append(f"{where}.tree is not a tree id")
    problems.extend(_side_problems(f"{where}.failed", pair.get("failed"), failed=True))
    problems.extend(_side_problems(f"{where}.passed", pair.get("passed"), failed=False))
    return problems


def _entry_problems(where: str, entry: object, seen: set[str]) -> list[str]:
    if not isinstance(entry, dict):
        return [f"{where} is not an object"]
    problems: list[str] = []
    nodeid = entry.get("nodeid")
    if not isinstance(nodeid, str) or "::" not in nodeid:
        problems.append(f"{where}.nodeid is not a pytest node id")
    elif nodeid in seen:
        problems.append(f"{where}.nodeid repeats {nodeid}")
    else:
        seen.add(nodeid)
    entry_class, marked, status = entry.get("class"), entry.get("marked"), entry.get("status")
    # The record is edited by hand, so a value may be a list or an object, which a set-membership test would
    # refuse with TypeError instead of a diagnostic: only a string is tested for membership, once, here.
    class_ok = isinstance(entry_class, str) and entry_class in CLASSES
    status_ok = isinstance(status, str) and status in STATUSES
    if not class_ok:
        problems.append(f"{where}.class is not one of {sorted(CLASSES)}")
    if type(marked) is not bool:
        problems.append(f"{where}.marked is not true or false")
    if not status_ok:
        problems.append(f"{where}.status is not one of {sorted(STATUSES)}")
    if class_ok and type(marked) is bool:
        implied = expected_status(entry_class, marked)
        if entry_class == "B" and not marked:
            problems.append(f"{where}: a class B entry is marked process_timing")
        elif status_ok and status != implied:
            problems.append(f"{where}.status is {status!r}; class {entry_class} with marked={marked} is {implied!r}")
    mechanism = entry.get("mechanism")
    if not isinstance(mechanism, str) or not mechanism.strip():
        problems.append(f"{where}.mechanism is not a non-empty string")
    repaired = entry.get("repaired_by")
    if not isinstance(repaired, list) or not all(isinstance(item, str) and item.strip() for item in repaired):
        problems.append(f"{where}.repaired_by is not a list of non-empty strings")
    elif class_ok and entry_class in {"A", "C"} and not repaired:
        problems.append(f"{where}: a class {entry_class} entry names its repair in repaired_by")
    issue = entry.get("issue")
    if issue is not None and (type(issue) is not int or issue < 1):
        problems.append(f"{where}.issue is not an issue number or null")
    evidence = entry.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        problems.append(f"{where}.evidence is not a non-empty list")
        return problems
    for number, pair in enumerate(evidence):
        problems.extend(_pair_problems(f"{where}.evidence[{number}]", pair))
    return problems


def _watch_problems(watch: object) -> list[str]:
    if watch is None:
        return []
    if not isinstance(watch, dict):
        return ["watch is not an object"]
    problems: list[str] = []
    if type(watch.get("issue")) is not int:
        problems.append("watch.issue is not an issue number")
    runs = watch.get("required_consecutive_runs")
    if type(runs) is not int or runs < 1:
        problems.append("watch.required_consecutive_runs is not a positive integer")
    after = watch.get("after_commit")
    if after is not None and (not isinstance(after, str) or not _OBJECT_ID.match(after)):
        problems.append("watch.after_commit is not a commit id or null")
    if not isinstance(watch.get("rule"), str) or not watch["rule"].strip():
        problems.append("watch.rule is not a non-empty string")
    return problems


def validate_record(record: object) -> list[str]:
    """Every way ``record`` breaks schema version 1; an empty list when it is valid."""
    if not isinstance(record, dict):
        return ["the record is not a JSON object"]
    problems: list[str] = []
    if record.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version is not {SCHEMA_VERSION}")
    reviewed = record.get("last_reviewed")
    if not isinstance(reviewed, str) or not _DATE.match(reviewed):
        problems.append("last_reviewed is not a YYYY-MM-DD date")
    problems.extend(_watch_problems(record.get("watch")))
    entries = record.get("entries")
    if not isinstance(entries, list):
        problems.append("entries is not a list")
        return problems
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        problems.extend(_entry_problems(f"entries[{index}]", entry, seen))
    return problems


def _workers(command: object) -> int | None:
    if not isinstance(command, list) or "-n" not in command:
        return None
    index = command.index("-n") + 1
    if index >= len(command):
        return None
    try:
        workers = int(command[index])
    except (TypeError, ValueError):
        return None
    return workers if workers >= 1 else None


def _messages(path: Path) -> dict[str, str]:
    """Each failed node's crash text from the controller's failures file; empty when it is gone or unreadable."""
    found: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return found
    for line in lines:
        try:
            record = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(record, dict) and isinstance(record.get("nodeid"), str) and isinstance(record.get("message"), str):
            found.setdefault(record["nodeid"], record["message"][:_MESSAGE_LIMIT])
    return found


def read_passed(path: Path) -> frozenset[str] | None:
    """The node ids the controller saw pass, from its passed file; None when it is gone or unreadable.

    None is "no evidence", never "nothing passed": a run without a readable file passes no node.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return None
    nodes: set[str] = set()
    for line in lines:
        try:
            node = json.loads(line)
        except (ValueError, RecursionError):
            return None
        if not isinstance(node, str):
            return None
        nodes.add(node)
    return frozenset(nodes)


def load_run(path: Path) -> Run | None:
    """The run ``path`` records, or None for a manifest the record skips. Raises ValueError when it is unusable."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise ValueError(f"unreadable: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("not a JSON object")
    tree = payload.get("tested_tree")
    # AD-1391 S3b (#1968): a selected run's manifest carries "selection" and never counts, whatever the key holds
    # (fail-closed). A --select run that fell back to the full suite carries "selection_fallback" instead and counts.
    if tree is None or payload.get("preflight_only") is not False or "selection" in payload:
        return None
    if not isinstance(tree, str) or not _OBJECT_ID.match(tree):
        raise ValueError("tested_tree is not a tree id")
    failed = payload.get("failed_nodeids")
    if failed is not None and (not isinstance(failed, list) or not all(isinstance(node, str) for node in failed)):
        raise ValueError("failed_nodeids is not a list of node ids")
    green = payload.get("wrapper_exit_code") == 0
    if green and failed:
        raise ValueError("a green run records failed nodes")
    snapshot = payload.get("snapshot_before")
    head = snapshot.get("head") if isinstance(snapshot, dict) else None
    if not isinstance(head, str) or not _OBJECT_ID.match(head):
        raise ValueError("snapshot_before.head is not a commit id")
    label, started_at = payload.get("label"), payload.get("started_at")
    if not isinstance(label, str) or not isinstance(started_at, str):
        raise ValueError("label or started_at is not a string")
    nodes = tuple(sorted(set(failed or ())))
    return Run(
        manifest=path.name,
        label=label,
        started_at=started_at,
        head=head,
        workers=_workers(payload.get("command")),
        tested_tree=tree,
        green=green,
        failed=nodes,
        messages=_messages(path.with_suffix(FAILURES_SUFFIX)) if nodes else {},
        passed_file=path.with_suffix(PASSED_SUFFIX),
    )


def manifest_paths(gates_dir: Path) -> list[Path]:
    """The gate manifests in ``gates_dir``: every ``*.json`` that is not a receipt or a collection artifact."""
    if not gates_dir.is_dir():
        return []
    return sorted(path for path in gates_dir.glob("*.json") if not path.name.endswith(_NOT_MANIFESTS))


def load_runs(paths: Sequence[Path]) -> Loaded:
    loaded = Loaded()
    for path in paths:
        try:
            run = load_run(path)
        except ValueError as exc:
            loaded.unreadable.append(f"{path.name}: {exc}")
            continue
        if run is None:
            loaded.skipped.append(path.name)
        else:
            loaded.runs.append(run)
    return loaded


def find_pairs(runs: Sequence[Run]) -> list[tuple[str, dict[str, Any]]]:
    """(node id, evidence pair) for each failure of a node that a green run of the same tested tree passed.

    A green run passes a node only when its controller's passed file lists it (``read_passed``): the
    exit code shows that no node failed, not that this node ran and passed. The pair names the
    earliest green run of that tree that passed the node, as the seed does. Passed files are read only
    for a tree with a failure, one tree at a time.
    """
    by_tree: dict[str, list[Run]] = {}
    for run in runs:
        by_tree.setdefault(run.tested_tree, []).append(run)
    pairs: list[tuple[str, dict[str, Any]]] = []
    for tree in sorted(by_tree):
        group = sorted(by_tree[tree], key=lambda run: (run.started_at, run.manifest))
        failures = [(run, nodeid) for run in group for nodeid in run.failed]
        if not failures:
            continue
        passes = [
            (run, read_passed(run.passed_file)) for run in group if run.green and run.passed_file is not None
        ]
        for run, nodeid in failures:
            witness = next((green for green, passed in passes if passed is not None and nodeid in passed), None)
            if witness is None:
                continue
            pairs.append(
                (
                    nodeid,
                    {
                        "tree": tree,
                        "failed": {**run.side(), "message": run.messages.get(nodeid, "")},
                        "passed": witness.side(),
                    },
                )
            )
    return pairs


def new_pairs(
    record: dict[str, Any], pairs: Sequence[tuple[str, dict[str, Any]]]
) -> list[tuple[str, dict[str, Any]]]:
    """The pairs whose failure the record does not already hold as evidence for that node."""
    known = {
        (entry["nodeid"], pair["failed"]["manifest"]) for entry in record["entries"] for pair in entry["evidence"]
    }
    return [(nodeid, pair) for nodeid, pair in pairs if (nodeid, pair["failed"]["manifest"]) not in known]


def add_pairs(record: dict[str, Any], pairs: Sequence[tuple[str, dict[str, Any]]]) -> None:
    """Add each pair to its node's entry, creating an open entry for a node the record does not hold."""
    entries = {entry["nodeid"]: entry for entry in record["entries"]}
    for nodeid, pair in pairs:
        entry = entries.get(nodeid)
        if entry is None:
            entry = {
                "nodeid": nodeid,
                "status": "open",
                "class": "R",
                "marked": False,
                "repaired_by": [],
                "issue": None,
                "mechanism": NEW_ENTRY_MECHANISM,
                "evidence": [],
            }
            record["entries"].append(entry)
            entries[nodeid] = entry
        entry["evidence"].append(pair)
    record["entries"].sort(key=lambda entry: entry["nodeid"])


def _say(line: str) -> None:
    """Print ``line``, writing a character the console's encoding lacks as an escape instead of raising.

    A Windows console without UTF-8 mode is cp1252, and a node id may hold any character.
    """
    encoding = sys.stdout.encoding or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding))


def _report(loaded: Loaded, pairs: Sequence[tuple[str, dict[str, Any]]], record: dict[str, Any]) -> None:
    statuses = {entry["nodeid"]: entry["status"] for entry in record["entries"]}
    _say(
        f"gate flake record: {len(loaded.runs)} run(s) with a tested tree, {len(loaded.skipped)} skipped, "
        f"{len(loaded.unreadable)} unreadable; {len(pairs)} new pair(s)"
    )
    for problem in loaded.unreadable:
        _say(f"UNREADABLE {problem}")
    for nodeid, pair in pairs:
        state = f"LISTED ({statuses[nodeid]})" if nodeid in statuses else "NEW"
        _say(
            f"{state} {nodeid} tree={pair['tree']} "
            f"failed={pair['failed']['manifest']} passed={pair['passed']['manifest']}"
        )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BF-1030: the gate flake record (tests that failed and passed on one tree)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="list new same-tree evidence; exit 1 when there is some")
    mode.add_argument("--write", action="store_true", help="add new same-tree evidence to the record")
    parser.add_argument("--record", type=Path, default=RECORD_PATH)
    parser.add_argument("--gates-dir", type=Path, default=GATES_DIR)
    parser.add_argument("manifests", nargs="*", type=Path, help="manifests to read instead of --gates-dir")
    args = parser.parse_args(arguments)
    try:
        record = json.loads(args.record.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        _say(f"FLAKE RECORD INVALID: {args.record}: {exc}")
        return 2
    problems = validate_record(record)
    if problems:
        for problem in problems:
            _say(f"FLAKE RECORD INVALID: {problem}")
        return 2
    loaded = load_runs(args.manifests or manifest_paths(args.gates_dir))
    pairs = new_pairs(record, find_pairs(loaded.runs))
    _report(loaded, pairs, record)
    if args.check:
        return 1 if pairs else 0
    if pairs:
        add_pairs(record, pairs)
        args.record.write_text(
            json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        _say(f"wrote {len(pairs)} pair(s) to {args.record}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
