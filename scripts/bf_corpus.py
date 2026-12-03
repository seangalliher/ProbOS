#!/usr/bin/env python
"""AD-1391 S6 (#1968): the historical BF mutation corpus.

The selector's promotion condition 2 (``scripts/select_tests.py``, module
docstring) and the platform maturity program's acceptance line ("Zero misses
over the predeclared historical BF mutation corpus") need a corpus that is
fixed before it is scored. The Captain kept it as an acceptance test when he
approved the promotion (#1968 comment 7354070651). This script declares,
checks and scores it.

A case
------
One mutation row of a merged BF contract (``prompts/bf-*.md``): the row's
mutant re-injects the historical defect, written as exact edits (a search text
found exactly once, and its replacement), and the row's killer tests are the
case's expected nodes. The witness proves the oracle: at the declared base the
expected nodes pass without the mutant and every one fails with it. The
manifest pins the contract, the row, the fix commit, the edits, the expected
nodes and the witness; the sha256 of its canonical form is pinned in
``PINNED_MANIFESTS``, and a pinned version is never edited.

Which rows: the candidates are the tracked ``prompts/bf-*.md`` files that hold
a mutation row, newest BF number first (``--candidates``). Each contract gives
its first eligible row or none; a row is skipped only for a reason in
``ROW_REASONS``. ``walk`` takes the entries in order while their class's quota
in ``QUOTAS`` has room and stops at the last place; when the candidates run out
first it fills the remaining places from the entries it passed over, in order.
Nobody picks a case.

Scoring
-------
``--score`` scores the vouched map's base commit B. The manifest is read from
B, so it was on main before the map that scores it existed; it must hash to
the pin, and ``scripts/`` must equal B's. In a scratch worktree at B, under the
gate lock and with no other pytest running, each case's edits are applied,
``select_tests.select`` runs with ``base=B``, the expected nodes' files run
serially under the mutant (the nightly bisect's command), and the tree is
restored. A case is ``hit-selected`` (the selection's files hold every expected
node that failed), ``hit-fallback`` (the selector failed broad), ``miss`` (a
selected run leaves out a failing expected node's file), ``oracle-lost`` (no
expected node fails under the mutant at B), ``unappliable`` (an edit's file is
not in B or not UTF-8 text, or its search text is not in it exactly once) or
``error`` (the tool could not measure it, a mutant it could not write included).

The verdict is FAIL with any miss; else INSUFFICIENT with any error, with a
problem the run recorded (a case's restore or the scratch's removal that
failed), with no case, when fewer than 80% of the cases are scored (hit or
miss), or when fewer than 25% are ``hit-selected``, because zero misses
reached by falling back is no evidence; else PASS.

The scratch worktree is the corpus's own: its name ends with ``-corpus`` and a
worktree git lists there is detached (``scratch_problem``). Any other path is
refused, because the bisect's helpers remove any other registered worktree
they are given.

What it does not show
---------------------
1. It re-introduces defects a test already catches. A new defect's test does
   not exist when the defect lands; the nightly is that backstop.
2. The map's base is the change's base, the most favourable case: no drift and
   no stale paths. Live changes meet older maps.
3. It scores ``select``, not the gate: S3b's ``selection-too-wide`` and
   ``selection-empty`` rules are not applied, which can only turn a miss here
   into a fall-back there.
4. The class split is by path and by whether an edit lies inside a function
   body, not by which selector rule the edit meets.

Usage::

    python scripts/bf_corpus.py --candidates [--at COMMIT]
    python scripts/bf_corpus.py --witness        # a draft's witnesses; writes nothing
    python scripts/bf_corpus.py --declare        # witnesses, walks, writes the declared manifest
    python scripts/bf_corpus.py --hash
    python scripts/bf_corpus.py --check [--history]
    python scripts/bf_corpus.py --score --collection PATH [--map-store DIR | --map PATH]

Exit codes: 0 pass or a clean check; 1 fail (a miss, or a check or
declaration problem); 2 refused (a premise failed); 3 insufficient, or a run
whose report could not be written (it is then printed whole on stdout); 4 busy
(the gate lock is held or another pytest runs). Nothing here writes GitHub
state; only ``--declare`` writes a tracked file (``write_manifest``), and only a
draft that is not pinned and fills every quota. Every other write goes to a new
or empty log directory and to a report created exclusively, and
``output_problems`` checks them as one set, with the scratch, the checkout and
the inputs, before any write. Every path a run hands to git or pytest is
absolute (``path_problems``), and every manifest string is one its consumer can
take (``manifest_problems``).
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import fnmatch
import hashlib
import importlib.util
import itertools
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

_SCRIPTS = Path(__file__).resolve().parent
_REPO_ROOT = _SCRIPTS.parent


def _load(name: str, path: Path) -> ModuleType:
    """A sibling script loaded by path, once per process: ``python -P`` and a
    path-loaded test have no ``scripts/`` on ``sys.path``."""
    cached = sys.modules.get(name)
    cached_file = getattr(cached, "__file__", None)
    if cached is not None and cached_file and Path(cached_file).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


selector = _load("_bf_corpus_select_tests", _SCRIPTS / "select_tests.py")
ng = _load("_bf_corpus_nightly_gate", _SCRIPTS / "nightly_gate.py")
nb = ng.nb

SCHEMA_VERSION = 1
CORPUS_NAME = "bf-mutation-corpus"
#: Every manifest version and its tracked path. A later version is a new file.
MANIFEST_PATHS: dict[str, str] = {"v1": "docs/development/bf-mutation-corpus-v1.json"}
#: The canonical sha256 (``manifest_sha256``) of each declared version. The pin
#: is the declaration: ``--declare`` refuses a pinned version and ``--score``
#: refuses one without a pin. A pin never changes.
PINNED_MANIFESTS: dict[str, str] = {"v1": "e3c0e0a2f3e0c7de5650783c5d07eab4d7a1b77e5cee9f6b04626414a9392b49"}
#: Places per class (section 2.4 of the S6 contract); the walk's total is 20.
QUOTAS: dict[str, int] = {"src-body": 9, "src-module": 5, "data": 4, "tooling": 2}
CLASSES: tuple[str, ...] = tuple(QUOTAS)
STATUSES: tuple[str, ...] = ("draft", "declared")
ROW_REASONS: tuple[str, ...] = (
    "no-pytest-oracle",
    "mutant-in-tests",
    "not-applicable",
    "witness-failed",
)
CASE_OUTCOMES: tuple[str, ...] = (
    "hit-selected",
    "hit-fallback",
    "miss",
    "oracle-lost",
    "unappliable",
    "error",
)
EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_REFUSED = 2
EXIT_INSUFFICIENT = 3
EXIT_BUSY = 4
_VERDICT_EXIT = {"PASS": EXIT_PASS, "FAIL": EXIT_FAIL, "INSUFFICIENT": EXIT_INSUFFICIENT}
#: One serial run of a case's test files; a run past it is unclear.
WITNESS_TIMEOUT_SECONDS = 900.0
#: The scratch worktree's name ends with this (the default is ``<checkout>-corpus``).
SCRATCH_SUFFIX = "-corpus"
DEPENDENCY_MANIFESTS: tuple[str, ...] = (
    "pyproject.toml",
    "uv.lock",
    "requirements*.txt",
    "ui/package.json",
    "ui/package-lock.json",
)
CANDIDATE_GLOB = "prompts/bf-*.md"
#: A mutation row: a table row whose first cell is ``M<n>`` or ``<PREFIX>-M<n>``.
ROW_PATTERN = re.compile(r"^\| *(?:M\d+|[A-Z0-9-]+-M\d+) *\|", re.MULTILINE)
MAIN_REF = "origin/main"
_SEAMS_PARTS = ("docs", "development", "seams")
_BF_NUMBER = re.compile(r"prompts/bf-(\d+)")
_BF_ID = re.compile(r"BF-\d+")
_NODE = re.compile(r"tests/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.py::\S+")
_OBJECT_ID = re.compile(r"[0-9a-f]{40}")
_EDIT_KEYS = frozenset({"path", "search", "replace"})
_ROW_FIELDS = ("class", "fix_commit", "mutant", "edits", "expected_nodes", "witness")


class Busy(Exception):
    """The gate lock is held or another pytest runs (exit 4)."""


class Refused(Exception):
    """A premise failed (exit 2)."""


@dataclass(frozen=True)
class Edit:
    path: str
    search: str
    replace: str


@dataclass(frozen=True)
class Witness:
    """One serial run of a case's test files: ``classify_run``'s verdict."""

    verdict: str
    failed: tuple[str, ...]
    exit_code: int | None
    detail: str


@dataclass(frozen=True)
class ScoreInputs:
    repo_root: Path
    scratch: Path
    python: Path
    test_map: Any
    map_source: str
    map_path: Path | None
    collection: Path
    log_dir: Path
    version: str
    pins: Mapping[str, str]


# ---------------------------------------------------------------------------
# The manifest
# ---------------------------------------------------------------------------


def canonical_bytes(payload: Any) -> bytes:
    """The hashed form: sorted keys, ASCII, no whitespace."""
    return json.dumps(
        payload, sort_keys=True, ensure_ascii=True, separators=(",", ":")
    ).encode("ascii")


def manifest_sha256(payload: Any) -> str:
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()


def render_manifest(payload: Any) -> str:
    """The file's form: sorted keys, ASCII, two-space indent, one final newline."""
    return json.dumps(payload, sort_keys=True, ensure_ascii=True, indent=2) + "\n"


def write_manifest(path: Path, payload: Any) -> None:
    """``--declare``'s one tracked write: the declared form replaces the draft, LF on every host."""
    path.write_text(render_manifest(payload), encoding="utf-8", newline="\n")


def read_manifest_file(path: Path) -> tuple[Any, list[str]]:
    """The file's JSON, or why not. ``ValueError`` covers bad UTF-8, bad JSON and an
    integer past Python's digit limit; nesting past the recursion limit is
    ``RecursionError``."""
    try:
        return json.loads(path.read_text(encoding="utf-8")), []
    except (OSError, ValueError, RecursionError) as exc:
        return None, [f"{path.as_posix()}: unreadable manifest: {exc}"]


def _is_object_id(value: object) -> bool:
    return isinstance(value, str) and bool(_OBJECT_ID.fullmatch(value))


def edits_of(entry: Mapping[str, Any]) -> tuple[Edit, ...]:
    return tuple(
        Edit(item["path"], item["search"], item["replace"]) for item in entry.get("edits") or ()
    )


def walk(classes: Sequence[str | None], quotas: Mapping[str, int]) -> tuple[list[int], int | None]:
    """The accepted entries' indexes and the index the walk stopped at.

    Pass 1 takes the entries in order while their class's quota has room and
    stops at the total. When it ends short, pass 2 takes the entries it passed
    over, in order, until the total. ``None`` classes are entries with no
    eligible row. The stop is ``None`` when pass 1 did not reach the total.
    """
    total = sum(quotas.values())
    taken = dict.fromkeys(quotas, 0)
    accepted: list[int] = []
    for index, kind in enumerate(classes):
        if kind is None or taken.get(kind, 0) >= quotas.get(kind, 0):
            continue
        taken[kind] += 1
        accepted.append(index)
        if len(accepted) == total:
            return accepted, index
    for index, kind in enumerate(classes):
        if len(accepted) >= total:
            break
        if kind is not None and index not in accepted:
            accepted.append(index)
    return sorted(accepted), None


def _edit_problems(where: str, edits: Any, problems: list[str]) -> None:
    if not isinstance(edits, list) or not edits:
        problems.append(f"{where}: edits must be a non-empty list")
        return
    for index, edit in enumerate(edits, start=1):
        if not (
            isinstance(edit, dict)
            and set(edit) == _EDIT_KEYS
            and all(isinstance(edit[key], str) for key in _EDIT_KEYS)
        ):
            problems.append(f"{where}: edit {index} must hold exactly path, search and replace strings")
            continue
        path = edit["path"]
        parts = path.split("/")
        if (
            not path
            or "\\" in path
            or ":" in path
            or path.startswith("/")
            or any(part in ("", ".", "..") for part in parts)
        ):
            problems.append(f"{where}: edit {index} path {path!r} is not a plain repository path")
        elif parts[0] == "tests" or parts[-1] == "conftest.py":
            problems.append(f"{where}: edit {index} changes {path}, a test file (mutant-in-tests)")
        if not edit["search"]:
            problems.append(f"{where}: edit {index} has an empty search text")
        elif edit["search"] == edit["replace"]:
            problems.append(f"{where}: edit {index} changes nothing")


def _entry_problems(
    number: int, entry: Any, declared: bool, base: Any, problems: list[str]
) -> str | None:
    """Append ``entry``'s problems; its class, or None when it has no row."""
    where = f"entry {number}"
    if not isinstance(entry, dict):
        problems.append(f"{where}: not a JSON object")
        return None
    contract = entry.get("contract")
    if not (isinstance(contract, str) and fnmatch.fnmatchcase(contract, CANDIDATE_GLOB)):
        problems.append(f"{where}: contract must be a {CANDIDATE_GLOB} path")
    if not (isinstance(entry.get("bf"), str) and _BF_ID.fullmatch(entry["bf"])):
        problems.append(f"{where}: bf must read BF-<number>")
    skipped = entry.get("skipped_rows")
    if not (
        isinstance(skipped, dict)
        and all(isinstance(row, str) and reason in ROW_REASONS for row, reason in skipped.items())
    ):
        problems.append(f"{where}: skipped_rows holds a reason outside {ROW_REASONS}")
        skipped = {}
    if not declared and any(key in entry for key in ("outcome", "id", "witness")):
        problems.append(f"{where}: a draft entry has no outcome, id or witness")
    row = entry.get("row")
    if row is None:
        extra = [key for key in _ROW_FIELDS if key in entry]
        if extra:
            problems.append(f"{where}: an entry without a row has no {extra[0]}")
        return None
    if not isinstance(row, str) or not row or row in skipped:
        problems.append(f"{where}: row must be a row id that is not also skipped")
    kind = entry.get("class")
    if (declared or kind is not None) and kind not in CLASSES:
        problems.append(f"{where}: class must be one of {CLASSES}")
    if not _is_object_id(entry.get("fix_commit")):
        problems.append(f"{where}: fix_commit must be a full commit id")
    mutant = entry.get("mutant")
    if not (isinstance(mutant, str) and mutant.strip()):
        problems.append(f"{where}: mutant must quote the row's mutant")
    _edit_problems(where, entry.get("edits"), problems)
    nodes = entry.get("expected_nodes")
    if not (isinstance(nodes, list) and nodes and len({str(node) for node in nodes}) == len(nodes)):
        problems.append(f"{where}: expected_nodes must be a non-empty list without repeats")
        nodes = []
    for node in nodes:
        if not (isinstance(node, str) and _NODE.fullmatch(node)):
            problems.append(f"{where}: expected node {node!r} is not a tests/ node id")
    if declared:
        witness = entry.get("witness")
        if not (
            nodes
            and isinstance(witness, dict)
            and witness.get("base") == base
            and witness.get("without") == "good"
            and witness.get("with") == "bad"
            and isinstance(witness.get("failed"), list)
            and sorted(str(node) for node in witness["failed"]) == sorted(str(node) for node in nodes)
        ):
            problems.append(f"{where}: the witness is not a passing witness at the declared base")
    return kind if kind in CLASSES else None


#: The manifest's source texts: an edit's search and replace texts and the row's
#: quoted mutant. They reach a file as UTF-8, so they may hold any text UTF-8
#: encodes. Every other string, key or value, is a name the tool hands to git,
#: the file system, pytest or the console, so it is printable ASCII: a NUL ends a
#: path at the file system and in a process's arguments.
_FREE_TEXT_KEYS = frozenset({"search", "replace", "mutant"})
_PRINTABLE = re.compile(r"[ -~]*")


def _pointer_token(text: str) -> str:
    """``text`` as a JSON pointer token (RFC 6901), escaped to ASCII for the console."""
    return json.dumps(text.replace("~", "~0").replace("/", "~1"))[1:-1]


def _encodes(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:  # a lone surrogate, which a JSON escape can give
        return False
    return True


def _string_problems(payload: Any) -> list[str]:
    """Each string in ``payload``, key or value, that its consumer cannot take,
    named by its JSON pointer. Iterative: a parsed payload nests as deep as the
    parser allowed."""
    problems: list[str] = []
    pending: list[tuple[str, Any, bool]] = [("", payload, False)]
    while pending:
        pointer, value, free = pending.pop()
        if isinstance(value, dict):
            for key, item in value.items():
                where = f"{pointer}/{_pointer_token(key)}"
                if not _PRINTABLE.fullmatch(key):
                    problems.append(f"{where}: a key must be printable ASCII")
                pending.append((where, item, key in _FREE_TEXT_KEYS))
        elif isinstance(value, list):
            pending.extend((f"{pointer}/{index}", item, free) for index, item in enumerate(value))
        elif isinstance(value, str) and not (_encodes(value) if free else _PRINTABLE.fullmatch(value)):
            rule = "text UTF-8 can encode" if free else "printable ASCII"
            problems.append(f"{pointer or '/'}: the string must be {rule}")
    return sorted(problems)


def manifest_problems(payload: Any) -> list[str]:
    """Every way ``payload`` is not a well-formed manifest; empty when it is.

    A draft holds candidate entries. A declared manifest adds its base, each
    eligible entry's class and witness, and the walk's outcome and id, which
    must be what ``walk`` gives. Every manifest that is checked, scored or
    declared passes here, so its strings are checked here first. ``--hash``
    prints the hash of the file it reads and judges nothing; ``--check`` judges.
    """
    if not isinstance(payload, dict):
        return ["the manifest is not a JSON object"]
    strings = _string_problems(payload)
    if strings:
        return strings
    problems: list[str] = []
    # JSON gives true where 1 is meant and a list or object where a string is: each
    # type is tested before its value, and before a lookup that hashes it.
    schema = payload.get("schema_version")
    if not (type(schema) is int and schema == SCHEMA_VERSION):
        problems.append(f"schema_version must be {SCHEMA_VERSION}")
    if payload.get("corpus") != CORPUS_NAME:
        problems.append(f"corpus must be {CORPUS_NAME!r}")
    version = payload.get("version")
    if not (isinstance(version, str) and version in MANIFEST_PATHS):
        problems.append(f"version must be one of {sorted(MANIFEST_PATHS)}")
    status = payload.get("status")
    if status not in STATUSES:
        return [*problems, f"status must be one of {STATUSES}"]
    declared = status == "declared"
    base = payload.get("declared_base")
    if declared and not _is_object_id(base):
        problems.append("a declared manifest names its declared_base (a full commit id)")
    if not declared and "declared_base" in payload:
        problems.append("a draft has no declared_base")
    quotas = payload.get("quotas")
    if not (
        isinstance(quotas, dict)
        and set(quotas) == set(CLASSES)
        and all(type(count) is int and count >= 0 for count in quotas.values())
        and sum(quotas.values()) > 0
    ):
        return [*problems, f"quotas must name exactly the classes {CLASSES}, with one count above 0"]
    entries = payload.get("entries")
    if not isinstance(entries, list) or not entries:
        return [*problems, "the manifest has no entries"]
    classes = [
        _entry_problems(number, entry, declared, base, problems)
        for number, entry in enumerate(entries, start=1)
    ]
    if problems or not declared:
        return problems
    accepted, stop = walk(classes, quotas)
    if stop is not None and stop != len(entries) - 1:
        problems.append(
            f"the walk filled every quota at entry {stop + 1}; the entries after it "
            "were walked past the stop"
        )
    ids = {index: f"C{number:02d}" for number, index in enumerate(accepted, start=1)}
    for index, entry in enumerate(entries):
        want = "case" if index in ids else ("quota-full" if classes[index] else "no-eligible-row")
        if entry.get("outcome") != want:
            problems.append(f"entry {index + 1}: outcome {entry.get('outcome')!r}, the walk gives {want!r}")
        if entry.get("id") != ids.get(index):
            problems.append(f"entry {index + 1}: id {entry.get('id')!r}, the walk gives {ids.get(index)!r}")
    return problems


def check_manifest(
    repo_root: Path, version: str, pins: Mapping[str, str], quotas: Mapping[str, int] = QUOTAS
) -> list[str]:
    """The working tree's manifest of ``version`` against its pin and ``quotas``."""
    if version not in MANIFEST_PATHS:
        return [f"unknown version {version!r}"]
    payload, errors = read_manifest_file(repo_root / MANIFEST_PATHS[version])
    if errors:
        return errors
    problems = manifest_problems(payload)
    if problems:
        return problems
    if payload["version"] != version:
        return [f"{MANIFEST_PATHS[version]} declares version {payload['version']!r}"]
    pinned = pins.get(version)
    if payload["status"] == "draft":
        if pinned is not None:
            problems.append(f"{version} is pinned but {MANIFEST_PATHS[version]} is a draft")
        return problems
    if pinned is None:
        problems.append(f"{version} is declared but not pinned in PINNED_MANIFESTS")
    elif manifest_sha256(payload) != pinned:
        problems.append(f"{MANIFEST_PATHS[version]} does not match its pin {pinned}")
    if dict(payload["quotas"]) != dict(quotas):
        problems.append(f"quotas {payload['quotas']} are not {dict(quotas)}")
    cases = sum(1 for entry in payload["entries"] if entry.get("outcome") == "case")
    if cases != sum(quotas.values()):
        problems.append(f"{cases} cases; the quotas give {sum(quotas.values())}")
    return problems


# ---------------------------------------------------------------------------
# Classes and edits
# ---------------------------------------------------------------------------


def _in_function_body(tree: ast.AST, first: int, last: int) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            start = node.body[0].lineno
            end = node.end_lineno or start
            if start <= first and last <= end:
                return True
    return False


def path_kind(path: str) -> str:
    """``src`` (a ``src/probos`` module), ``tooling`` or ``data``."""
    if path.endswith(".py"):
        return "src" if path.startswith("src/probos/") else "tooling"
    if any(fnmatch.fnmatchcase(path, pattern) for pattern in DEPENDENCY_MANIFESTS):
        return "tooling"
    return "data"


def apply_edit_text(text: str, edit: Edit) -> str | None:
    """``text`` with the edit applied, or None unless the search text is in it exactly once."""
    if not edit.search or text.count(edit.search) != 1:
        return None
    return text.replace(edit.search, edit.replace, 1)


def case_class(
    edits: Sequence[Edit], read: Callable[[str], str | None]
) -> tuple[str | None, str]:
    """The case's class from the edits, applied in order to the texts ``read``
    gives (line endings normalised), or None and why an edit does not apply."""
    texts: dict[str, str] = {}
    kinds: set[str] = set()
    module_level = False
    for edit in edits:
        if edit.path not in texts:
            found = read(edit.path)
            if found is None:
                return None, f"{edit.path} is not in the base"
            texts[edit.path] = found.replace("\r\n", "\n")
        text = texts[edit.path]
        changed = apply_edit_text(text, edit)
        if changed is None:
            return None, f"{edit.path}: the search text is not in the file exactly once"
        kind = path_kind(edit.path)
        kinds.add(kind)
        if kind == "src":
            index = text.index(edit.search)
            first = text.count("\n", 0, index) + 1
            last = text.count("\n", 0, index + len(edit.search) - 1) + 1
            try:
                tree = ast.parse(text)
            except (SyntaxError, ValueError):
                module_level = True
            else:
                if not _in_function_body(tree, first, last):
                    module_level = True
        texts[edit.path] = changed
    if "tooling" in kinds:
        return "tooling", ""
    if "data" in kinds:
        return "data", ""
    return ("src-module" if module_level else "src-body"), ""


def apply_mutant(root: Path, edits: Sequence[Edit]) -> dict[str, bytes] | None:
    """Apply ``edits`` under ``root``; the original bytes of each file, or None
    when an edit does not apply: its file is not there or not UTF-8 text, or its
    search text is not in it exactly once (nothing is then written). A file
    keeps CRLF line endings when it had them. Any other ``OSError`` propagates;
    when a write fails, every file this call began to write is put back first,
    the failing one included, so the caller records an ``error``, not an edit
    that does not apply."""
    originals: dict[str, bytes] = {}
    texts: dict[str, str] = {}
    for edit in edits:
        if edit.path not in originals:
            try:
                data = (root / edit.path).read_bytes()
                texts[edit.path] = data.decode("utf-8").replace("\r\n", "\n")
            except (FileNotFoundError, UnicodeDecodeError):
                return None
            originals[edit.path] = data
        changed = apply_edit_text(texts[edit.path], edit)
        if changed is None:
            return None
        texts[edit.path] = changed
    begun: dict[str, bytes] = {}
    try:
        for path, text in texts.items():
            body = text.replace("\n", "\r\n") if b"\r\n" in originals[path] else text
            begun[path] = originals[path]  # before the write: a write that fails may leave part of it
            (root / path).write_bytes(body.encode("utf-8"))
    except OSError:
        restore_mutant(root, begun)
        raise
    return originals


def restore_mutant(root: Path, originals: Mapping[str, bytes]) -> None:
    """Write each file's original bytes back. Every file is attempted; the
    first ``OSError`` is raised after the rest, so one failure leaves no other
    file mutated."""
    failure: OSError | None = None
    for path, data in originals.items():
        try:
            (root / path).write_bytes(data)
        except OSError as exc:
            failure = failure or exc
    if failure is not None:
        raise failure


# ---------------------------------------------------------------------------
# Git, candidates and history
# ---------------------------------------------------------------------------


def _show(runner: Any, repo_root: Path, commit: str, path: str) -> str | None:
    try:
        return runner.git(repo_root, ["show", f"{commit}:{path}"])
    except RuntimeError:
        return None


def _is_ancestor(runner: Any, repo_root: Path, ancestor: str, descendant: str) -> bool:
    try:
        runner.git(repo_root, ["merge-base", "--is-ancestor", ancestor, descendant])
    except RuntimeError:
        return False
    return True


def candidate_contracts(paths: Iterable[str], read: Callable[[str], str | None]) -> list[str]:
    """The ``prompts/bf-*.md`` paths whose text holds a mutation row, newest BF number first."""
    chosen: list[str] = []
    for path in paths:
        if not fnmatch.fnmatchcase(path, CANDIDATE_GLOB):
            continue
        text = read(path)
        if text is not None and ROW_PATTERN.search(text):
            chosen.append(path)

    def order(path: str) -> tuple[int, str]:
        match = _BF_NUMBER.match(path)
        return (-int(match.group(1)) if match else 0, path)

    return sorted(chosen, key=order)


def candidates_at(runner: Any, repo_root: Path, commit: str) -> list[str]:
    listing = runner.git(repo_root, ["ls-tree", "-r", "--name-only", commit, "--", "prompts/"])
    paths = [line.strip() for line in listing.splitlines() if line.strip()]
    return candidate_contracts(paths, lambda path: _show(runner, repo_root, commit, path))


def history_problems(
    payload: Mapping[str, Any],
    *,
    read: Callable[[str, str], str | None],
    is_ancestor: Callable[[str, str], bool],
    candidates: Callable[[str], list[str]],
) -> list[str]:
    """What a declared manifest claims about its base, checked at that base:
    the candidate list, each row, each class and each fix commit."""
    base = payload["declared_base"]
    entries = payload["entries"]
    problems: list[str] = []
    listed = candidates(base)
    contracts = [entry["contract"] for entry in entries]
    classes = [entry.get("class") if entry.get("row") is not None else None for entry in entries]
    _, stop = walk(classes, payload["quotas"])
    expected = listed[: len(contracts)] if stop is not None else listed
    if contracts != expected:
        first = next(
            (
                number
                for number, (got, want) in enumerate(itertools.zip_longest(contracts, expected), start=1)
                if got != want
            ),
            0,
        )
        problems.append(
            f"the entries' contracts are not the candidate list at {base}: first difference at entry {first}"
        )
    for number, entry in enumerate(entries, start=1):
        row = entry.get("row")
        if row is None:
            continue
        text = read(base, entry["contract"]) or ""
        if not re.search(rf"^\| *{re.escape(row)} *\|", text, re.MULTILINE):
            problems.append(f"entry {number}: row {row!r} is not a row of {entry['contract']} at {base}")
        kind, why = case_class(edits_of(entry), lambda path: read(base, path))
        if kind is None:
            problems.append(f"entry {number}: {why} at {base}")
        elif kind != entry.get("class"):
            problems.append(f"entry {number}: class {entry.get('class')!r} recorded, {kind!r} at {base}")
        if not is_ancestor(entry["fix_commit"], base):
            problems.append(f"entry {number}: fix commit {entry['fix_commit']} is not an ancestor of {base}")
    return problems


def history_check(repo_root: Path, version: str, runner: Any) -> list[str]:
    payload, errors = read_manifest_file(repo_root / MANIFEST_PATHS[version])
    if errors:
        return errors
    problems = manifest_problems(payload)
    if problems:
        return problems
    if payload["status"] != "declared":
        return ["only a declared manifest has a history to check"]
    try:
        return history_problems(
            payload,
            read=lambda commit, path: _show(runner, repo_root, commit, path),
            is_ancestor=lambda ancestor, descendant: _is_ancestor(runner, repo_root, ancestor, descendant),
            candidates=lambda commit: candidates_at(runner, repo_root, commit),
        )
    except RuntimeError as exc:  # git cannot list the base's tree (a commit this clone lacks)
        return [f"git could not read the declared base: {exc}"]


# ---------------------------------------------------------------------------
# Witnesses, the scratch worktree and outcomes
# ---------------------------------------------------------------------------


def path_problems(python: Path, **paths: Path | None) -> list[str]:
    """Why the paths a run hands to git and pytest cannot cross that boundary: each
    must be absolute, because git and pytest run in another directory, and
    ``python`` must be a file. ``None`` (no explicit map) is skipped."""
    problems = [
        f"{name} {path} is not an absolute path"
        for name, path in {"python": python, **paths}.items()
        if path is not None and not path.is_absolute()
    ]
    if python.is_absolute() and not python.is_file():
        problems.append(f"python {python} is not a file")
    return problems


def run_witness(
    runner: Any,
    *,
    scratch: Path,
    python: Path,
    nodes: Sequence[str],
    log_dir: Path,
    stem: str,
    timeout: float = WITNESS_TIMEOUT_SECONDS,
) -> Witness:
    """Run the files of ``nodes`` serially in ``scratch`` (the nightly bisect's
    command and environment) and read which of ``nodes`` failed. A run that
    another pytest overlapped is unclear, and so is one given a relative path:
    pytest would resolve it in ``scratch``, not here."""
    relative = [
        name for name, path in (("scratch", scratch), ("python", python), ("log_dir", log_dir))
        if not path.is_absolute()
    ]
    if relative:
        return Witness("unclear", (), None, f"{', '.join(relative)}: not an absolute path")
    files = nb.target_files(nodes)
    if not files or len(files) != len({node.split("::", 1)[0] for node in nodes}):
        return Witness("unclear", (), None, "an expected node is not in a tests/ file")
    if runner.pytest_processes():
        return Witness("unclear", (), None, "another pytest was running before the run")
    junit = log_dir / f"{stem}.junit.xml"
    junit.unlink(missing_ok=True)
    argv = ng.bisect_command(python, scratch, files, junit)
    env = ng.bisect_environment(scratch, python)
    code = runner.run_pytest(argv, scratch, env, log_dir / f"{stem}.log", timeout)
    report = junit.read_bytes() if junit.is_file() else None
    verdict, failed, detail = nb.classify_run(code, report, list(nodes))
    if runner.pytest_processes():
        return Witness("unclear", tuple(failed), code, f"another pytest ran beside the run; {detail}")
    return Witness(verdict, tuple(failed), code, detail)


def restore_and_check(runner: Any, scratch: Path, originals: Mapping[str, bytes]) -> str:
    """Put the original bytes back; "" when the scratch tree is clean, else why not."""
    try:
        restore_mutant(scratch, originals)
        status = runner.git(scratch, ["status", "--porcelain", "--untracked-files=no"])
    except (OSError, RuntimeError) as exc:
        return f"the scratch worktree could not be restored: {exc}"
    if status.strip():
        return f"the scratch worktree is not clean after a case: {status.strip().splitlines()[0]}"
    return ""


def _worktree_entry(porcelain: str, path: Path) -> list[str] | None:
    """The lines of ``git worktree list --porcelain``'s entry for ``path``, or None."""
    target = os.path.normcase(str(path.resolve()))
    for block in porcelain.replace("\r\n", "\n").split("\n\n"):
        lines = [line for line in block.splitlines() if line]
        if (
            lines
            and lines[0].startswith("worktree ")
            and os.path.normcase(str(Path(lines[0][len("worktree "):]).resolve())) == target
        ):
            return lines
    return None


def scratch_problem(runner: Any, repo_root: Path, scratch: Path) -> str:
    """Why ``scratch`` is not a path the corpus owns, or "".

    ``claim_bisect_worktree`` protects only the checkout it runs from, the main
    checkout and the git directory, and removes any other worktree git lists at
    the path it is given. The corpus owns a path whose resolved name ends with
    ``SCRATCH_SUFFIX``; when git lists a worktree there, it must be detached, as
    a crashed run's leftover is. The nightly worktree and the lanes' and
    reviews' checkouts are never so named, and a branch checkout is refused."""
    if not scratch.is_absolute():
        return f"{scratch} is not an absolute path"
    if not scratch.resolve().name.endswith(SCRATCH_SUFFIX):
        return f"{scratch} is not named <name>{SCRATCH_SUFFIX}; the corpus removes only its own scratch worktree"
    entry = _worktree_entry(runner.git(repo_root, ["worktree", "list", "--porcelain"]), scratch)
    if entry is not None and "detached" not in entry:
        return f"{scratch} is a worktree on a branch; the corpus's scratch worktree is always detached"
    return ""


@contextlib.contextmanager
def scratch_at(
    runner: Any,
    *,
    repo_root: Path,
    scratch: Path,
    python: Path,
    log_dir: Path,
    commit: str,
    notes: list[str],
) -> Iterator[None]:
    """The gate lock, no other pytest, and a scratch worktree at ``commit``
    (the bisect's helpers), removed after; a removal problem goes to ``notes``."""
    try:
        lock_path = ng.gate_lock_path(runner, repo_root)
    except RuntimeError as exc:
        raise Refused(f"git could not name the gate lock: {exc}") from exc
    lock = runner.gate_lock(lock_path)
    try:
        lock.__enter__()
    except RuntimeError as exc:
        raise Busy(f"the gate lock is held: {exc}") from exc
    try:
        others = runner.pytest_processes()
        if others:
            raise Busy(f"another pytest is running: {others[0]}")
        try:
            problem = scratch_problem(runner, repo_root, scratch)
        except RuntimeError as exc:
            raise Refused(f"scratch: git could not list the worktrees: {exc}") from exc
        if problem:
            raise Refused(f"scratch: {problem}")
        options = ng.BisectOptions(
            state_root=log_dir,
            worktree=repo_root,
            bisect_worktree=scratch,
            python=python,
            trigger="bf-corpus",
            deadline=datetime.now(timezone.utc),
        )
        try:
            ng.claim_bisect_worktree(runner, options)
        except RuntimeError as exc:
            raise Refused(f"scratch: {exc}") from exc
        try:
            try:
                ng.open_bisect_worktree(runner, options, commit)
            except RuntimeError as exc:
                raise Refused(f"scratch: could not create {scratch} at {commit}: {exc}") from exc
            yield
        finally:
            problem = ng.close_bisect_worktree(runner, options)
            if problem:
                notes.append(problem)
    finally:
        lock.__exit__(None, None, None)


def case_outcome(
    verdict: str, selected: Iterable[str], witness_verdict: str, failed: Iterable[str]
) -> tuple[str, tuple[str, ...]]:
    """A scored case's outcome and the failing expected nodes it missed (by file)."""
    if witness_verdict == "good":
        return "oracle-lost", ()
    if witness_verdict != "bad":
        return "error", ()
    if verdict == "fail-broad":
        return "hit-fallback", ()
    if verdict != "selected":
        return "error", ()
    files = {node.split("::", 1)[0] for node in selected}
    missed = tuple(node for node in failed if node.split("::", 1)[0] not in files)
    return ("miss", missed) if missed else ("hit-selected", ())


def summarize(outcomes: Sequence[str], problems: Sequence[str] = ()) -> dict[str, Any]:
    """The counts and the verdict over the case outcomes. A problem the run
    recorded (a case's restore or the scratch's removal that failed) bars PASS;
    a miss is still FAIL."""
    counts = {name: sum(1 for outcome in outcomes if outcome == name) for name in CASE_OUTCOMES}
    cases = len(outcomes)
    scored = counts["hit-selected"] + counts["hit-fallback"] + counts["miss"]
    if counts["miss"]:
        verdict = "FAIL"
    elif cases == 0 or counts["error"] or problems:
        verdict = "INSUFFICIENT"
    elif 5 * scored < 4 * cases or 4 * counts["hit-selected"] < cases:
        verdict = "INSUFFICIENT"
    else:
        verdict = "PASS"
    return {"cases": cases, "scored": scored, **counts, "verdict": verdict}


def _repo_label(repo_root: Path) -> str:
    same = os.path.normcase(str(repo_root.resolve())) == os.path.normcase(str(_REPO_ROOT))
    return "own" if same else "other"


def closing_line(
    version: str, digest: str, base: str, map_source: str, repo: str, summary: Mapping[str, Any]
) -> str:
    return (
        f"corpus={version} sha256={digest} map_base={base} map_source={map_source} repo={repo} "
        f"cases={summary['cases']} hit_selected={summary['hit-selected']} "
        f"hit_fallback={summary['hit-fallback']} miss={summary['miss']} "
        f"oracle_lost={summary['oracle-lost']} unappliable={summary['unappliable']} "
        f"error={summary['error']} verdict={summary['verdict']}"
    )


def _case_record(
    entry: Mapping[str, Any],
    outcome: str,
    *,
    result: Any = None,
    witness: Witness | None = None,
    missed: Sequence[str] = (),
    detail: str = "",
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "id": entry.get("id"),
        "bf": entry.get("bf"),
        "contract": entry.get("contract"),
        "row": entry.get("row"),
        "class": entry.get("class"),
        "outcome": outcome,
        "expected_nodes": list(entry.get("expected_nodes") or ()),
        "missed_nodes": list(missed),
        "detail": detail,
    }
    if result is not None:
        record["selection"] = {
            "verdict": result.verdict,
            "reasons": list(result.reasons),
            "node_count": len(result.nodes),
            "file_count": len({node.split("::", 1)[0] for node in result.nodes}),
            "nodes_sha256": selector.node_digest(result.nodes),
        }
    if witness is not None:
        record["witness"] = {
            "verdict": witness.verdict,
            "failed": list(witness.failed),
            "exit_code": witness.exit_code,
            "detail": witness.detail,
        }
    return record


def _score_case(
    entry: Mapping[str, Any],
    inputs: ScoreInputs,
    runner: Any,
    base: str,
    full_nodes: Sequence[str],
) -> tuple[dict[str, Any], str]:
    """One case's record, and why the run must stop ("" to go on)."""
    try:
        originals = apply_mutant(inputs.scratch, edits_of(entry))
    except OSError as exc:
        # apply_mutant put back what it began to write; the scratch's status decides whether the run goes on.
        return _case_record(
            entry, "error", detail=f"the mutant could not be written: {type(exc).__name__}: {exc}"
        ), restore_and_check(runner, inputs.scratch, {})
    if originals is None:
        return _case_record(
            entry, "unappliable",
            detail=f"an edit does not apply at {base}: its file is not there or not UTF-8, "
            "or its search text is not in it exactly once",
        ), ""
    record: dict[str, Any]
    stop = ""
    try:
        result = selector.select(
            repo_root=inputs.scratch,
            test_map=inputs.test_map,
            map_errors=[],
            full_nodes=full_nodes,
            seams_dir=inputs.scratch.joinpath(*_SEAMS_PARTS),
            base=base,
        )
        witness = run_witness(
            runner,
            scratch=inputs.scratch,
            python=inputs.python,
            nodes=list(entry["expected_nodes"]),
            log_dir=inputs.log_dir,
            stem=f"{entry['id']}-with",
        )
    except (OSError, RuntimeError, ValueError) as exc:
        record = _case_record(entry, "error", detail=f"{type(exc).__name__}: {exc}")
    else:
        outcome, missed = case_outcome(result.verdict, result.nodes, witness.verdict, witness.failed)
        record = _case_record(entry, outcome, result=result, witness=witness, missed=missed)
    finally:
        stop = restore_and_check(runner, inputs.scratch, originals)
    return record, stop


def score(inputs: ScoreInputs, runner: Any) -> tuple[int, dict[str, Any]]:
    """Score the pinned manifest in the map's base against that map; the exit
    code and the report (written by the caller)."""
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": "bf-corpus-score",
        "version": inputs.version,
        "started_utc": _utc_now(),
        "problems": [],
        "cases": [],
    }

    def refused(problem: str) -> tuple[int, dict[str, Any]]:
        report["problems"].append(problem)
        report["result"] = "refused"
        return EXIT_REFUSED, report

    path_errors = path_problems(
        inputs.python, repo_root=inputs.repo_root, scratch=inputs.scratch,
        collection=inputs.collection, log_dir=inputs.log_dir, map_path=inputs.map_path,
    )
    if path_errors:
        return refused("paths: " + "; ".join(path_errors))
    pinned = inputs.pins.get(inputs.version)
    if inputs.version not in MANIFEST_PATHS or pinned is None:
        return refused(
            f"not-pinned: {inputs.version} has no pin in PINNED_MANIFESTS; only a declared "
            "manifest is scored"
        )
    base = str(getattr(inputs.test_map, "base_commit", ""))
    if not _is_object_id(base):
        return refused("map-base: the map names no full base commit")
    report["map"] = {
        "source": inputs.map_source,
        "path": inputs.map_path.as_posix() if inputs.map_path else None,
        "base_commit": base,
        "base_tree": getattr(inputs.test_map, "base_tree", ""),
    }
    text = _show(runner, inputs.repo_root, base, MANIFEST_PATHS[inputs.version])
    if text is None:
        return refused(
            f"manifest-not-at-base: {MANIFEST_PATHS[inputs.version]} is not in the map's base {base}"
        )
    try:
        payload = json.loads(text)
    except (ValueError, RecursionError) as exc:  # as read_manifest_file
        return refused(f"manifest-invalid: {exc}")
    problems = manifest_problems(payload)
    if problems:
        return refused("manifest-invalid: " + "; ".join(problems))
    if payload["status"] != "declared" or payload["version"] != inputs.version:
        return refused(f"manifest-invalid: {MANIFEST_PATHS[inputs.version]} at {base} is not the declared {inputs.version}")
    digest = manifest_sha256(payload)
    report["manifest_sha256"] = digest
    if digest != pinned:
        return refused(f"manifest-hash: the manifest at {base} hashes to {digest}, not the pin {pinned}")
    try:
        runner.git(inputs.repo_root, ["diff", "--quiet", base, "--", "scripts/"])
    except RuntimeError:
        return refused(
            f"scripts-not-at-base: scripts/ differs from the map's base {base}; run from a checkout of {base}"
        )
    try:
        full_nodes, collection_errors = selector.load_collection(inputs.collection)
    except (ValueError, RecursionError) as exc:
        # load_collection catches OSError and JSONDecodeError only (select_tests.py:1806-1809).
        return refused(f"collection: {inputs.collection.as_posix()}: unreadable collection artifact: {exc}")
    if collection_errors:
        return refused("collection: " + "; ".join(collection_errors))
    report["collection"] = {
        "path": inputs.collection.as_posix(),
        "sha256": hashlib.sha256(inputs.collection.read_bytes()).hexdigest(),
        "node_count": len(full_nodes),
    }
    problem = _make_log_dir(inputs.log_dir)
    if problem:
        return refused(problem)
    outcomes: list[str] = []
    try:
        with scratch_at(
            runner,
            repo_root=inputs.repo_root,
            scratch=inputs.scratch,
            python=inputs.python,
            log_dir=inputs.log_dir,
            commit=base,
            notes=report["problems"],
        ):
            stopped = ""
            for entry in payload["entries"]:
                if entry.get("outcome") != "case":
                    continue
                if stopped:
                    record = _case_record(entry, "error", detail=stopped)
                else:
                    record, stopped = _score_case(entry, inputs, runner, base, full_nodes)
                    if stopped:
                        # Recorded once: the later cases are error, and the last case has none.
                        report["problems"].append(f"restore: {stopped}")
                outcomes.append(record["outcome"])
                report["cases"].append(record)
    except Busy as exc:
        report["problems"].append(f"busy: {exc}")
        report["result"] = "busy"
        return EXIT_BUSY, report
    except Refused as exc:
        return refused(str(exc))
    # Every premise refusal returned before the scratch: the problems here are the run's own.
    summary = summarize(outcomes, report["problems"])
    report.update(summary=summary, result=summary["verdict"], finished_utc=_utc_now())
    report["closing_line"] = closing_line(
        inputs.version, digest, base, inputs.map_source, _repo_label(inputs.repo_root), summary
    )
    return _VERDICT_EXIT[summary["verdict"]], report


# ---------------------------------------------------------------------------
# Declaration
# ---------------------------------------------------------------------------


def declare(
    repo_root: Path,
    *,
    scratch: Path,
    python: Path,
    version: str,
    pins: Mapping[str, str],
    log_dir: Path,
    runner: Any,
    write: bool,
    quotas: Mapping[str, int] = QUOTAS,
) -> tuple[int, dict[str, Any]]:
    """Witness a draft at ``git merge-base HEAD origin/main``, walk it, and
    (``write``) replace it with the declared manifest. Nothing is written
    unless every eligible entry applies there and its witness holds, and, for
    ``write``, the draft's quotas are ``quotas`` and the walk fills them all:
    ``check_manifest`` refuses anything less. ``--witness`` runs a partial draft."""
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": "bf-corpus-declare" if write else "bf-corpus-witness",
        "version": version,
        "problems": [],
        "entries": [],
    }

    def refused(problem: str) -> tuple[int, dict[str, Any]]:
        report["problems"].append(problem)
        report["result"] = "refused"
        return EXIT_REFUSED, report

    path_errors = path_problems(python, repo_root=repo_root, scratch=scratch, log_dir=log_dir)
    if path_errors:
        return refused("paths: " + "; ".join(path_errors))
    if version not in MANIFEST_PATHS:
        return refused(f"unknown version {version!r}")
    if version in pins:
        return refused(
            f"{version} is pinned: a declared manifest is never edited; declare the next version in a new file"
        )
    path = repo_root / MANIFEST_PATHS[version]
    payload, errors = read_manifest_file(path)
    if errors:
        return refused("; ".join(errors))
    problems = manifest_problems(payload)
    if not problems and (payload["status"] != "draft" or payload["version"] != version):
        problems.append(f"only a draft of {version} is declared")
    if problems:
        report["problems"].extend(problems)
        return EXIT_FAIL, report
    try:
        base = runner.git(repo_root, ["merge-base", "HEAD", MAIN_REF]).strip()
    except RuntimeError as exc:
        return refused(f"git merge-base HEAD {MAIN_REF} failed: {exc}")
    report["declared_base"] = base
    entries = payload["entries"]
    classes: list[str | None] = []
    for number, entry in enumerate(entries, start=1):
        if entry.get("row") is None:
            classes.append(None)
            continue
        kind, why = case_class(edits_of(entry), lambda name: _show(runner, repo_root, base, name))
        if kind is None:
            report["problems"].append(
                f"entry {number} ({entry['contract']} {entry['row']}): not-applicable at {base}: {why}"
            )
        classes.append(kind)
    accepted, stop = walk(classes, payload["quotas"])
    if stop is not None and stop != len(entries) - 1:
        report["problems"].append(
            f"the walk filled every quota at entry {stop + 1}; remove the entries after it"
        )
    total = sum(payload["quotas"].values())
    report["walk"] = {"accepted": len(accepted), "total": total, "stop": stop}
    if write and dict(payload["quotas"]) != dict(quotas):
        report["problems"].append(f"the draft's quotas {payload['quotas']} are not {dict(quotas)}")
    if write and len(accepted) != total:
        report["problems"].append(
            f"insufficient-corpus: the walk accepts {len(accepted)} of {total} places; a declared "
            "manifest fills every quota (hard stop 1 of the S6 contract); --witness runs a partial draft"
        )
    if report["problems"]:
        return EXIT_FAIL, report
    problem = _make_log_dir(log_dir)
    if problem:
        return refused(problem)
    witnesses: dict[int, Witness] = {}
    try:
        with scratch_at(
            runner,
            repo_root=repo_root,
            scratch=scratch,
            python=python,
            log_dir=log_dir,
            commit=base,
            notes=report["problems"],
        ):
            for index, entry in enumerate(entries):
                if classes[index] is None:
                    continue
                number = index + 1
                where = f"entry {number} ({entry['contract']} {entry['row']})"
                nodes = list(entry["expected_nodes"])
                without = run_witness(
                    runner, scratch=scratch, python=python, nodes=nodes, log_dir=log_dir,
                    stem=f"e{number:02d}-without",
                )
                try:
                    originals = apply_mutant(scratch, edits_of(entry))
                except OSError as exc:
                    # apply_mutant put back what it began to write; scratch_at removes the scratch.
                    report["problems"].append(f"{where}: the mutant could not be written: {exc}")
                    break
                if originals is None:
                    report["problems"].append(f"{where}: the edits do not apply in the scratch worktree")
                    continue
                stop_reason = ""
                try:
                    with_mutant = run_witness(
                        runner, scratch=scratch, python=python, nodes=nodes, log_dir=log_dir,
                        stem=f"e{number:02d}-with",
                    )
                finally:
                    stop_reason = restore_and_check(runner, scratch, originals)
                report["entries"].append(
                    {
                        "entry": number,
                        "class": classes[index],
                        "without": without.verdict,
                        "with": with_mutant.verdict,
                        "failed": list(with_mutant.failed),
                    }
                )
                if without.verdict != "good":
                    report["problems"].append(
                        f"{where}: witness-failed: without the mutant the expected nodes answer "
                        f"{without.verdict} ({without.detail})"
                    )
                if with_mutant.verdict != "bad" or set(with_mutant.failed) != set(nodes):
                    report["problems"].append(
                        f"{where}: witness-failed: with the mutant the run answers {with_mutant.verdict}, "
                        f"failed {sorted(with_mutant.failed)}, expected {sorted(nodes)}"
                    )
                witnesses[index] = with_mutant
                if stop_reason:
                    report["problems"].append(stop_reason)
                    break
    except Busy as exc:
        report["problems"].append(f"busy: {exc}")
        report["result"] = "busy"
        return EXIT_BUSY, report
    except Refused as exc:
        return refused(str(exc))
    if report["problems"]:
        return EXIT_FAIL, report
    declared = json.loads(json.dumps(payload))
    declared["status"] = "declared"
    declared["declared_base"] = base
    ids = {index: f"C{number:02d}" for number, index in enumerate(accepted, start=1)}
    for index, entry in enumerate(declared["entries"]):
        kind = classes[index]
        if kind is None:
            entry["outcome"] = "no-eligible-row"
            continue
        entry["class"] = kind
        entry["witness"] = {
            "base": base,
            "without": "good",
            "with": "bad",
            "failed": sorted(witnesses[index].failed),
        }
        entry["outcome"] = "case" if index in ids else "quota-full"
        if index in ids:
            entry["id"] = ids[index]
    problems = manifest_problems(declared)
    if problems:
        report["problems"].extend(f"the declared form is invalid: {problem}" for problem in problems)
        return EXIT_FAIL, report
    report["manifest_sha256"] = manifest_sha256(declared)
    report["result"] = "declared" if write else "witnessed"
    if write:
        write_manifest(path, declared)
    return EXIT_PASS, report


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _say(line: str) -> None:
    """Print ``line`` on stdout, a character the stream's encoding lacks written
    as an escape instead of raised (``nightly_status._say``): a command-line path
    may hold any character, and a redirected stream on Windows is cp1252. A writer
    with no ``encoding`` attribute (an in-process caller's) is taken as UTF-8.
    Every line a mode writes to stdout goes through here; argparse's own ``--help``
    text is the one exception, written by argparse. Stderr escapes already
    (``backslashreplace``)."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding))


def _make_log_dir(log_dir: Path) -> str:
    """Create the log directory: "" or why not. ``output_problems`` refused one
    beneath a file; this refuses what it cannot see (a permission, a file put
    there since)."""
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return f"the log directory {log_dir} could not be created: {exc}"
    return ""


def _write_json(path: Path, payload: Mapping[str, Any]) -> str:
    """Create the report and write it; "" or why not. The file is created
    exclusively: ``output_problems`` refused every path the run itself fills,
    and this refuses one that anything else filled since."""
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    except OSError as exc:
        return f"the report {path} could not be written: {exc}"
    return ""


def _emit_report(path: Path, report: dict[str, Any], code: int) -> tuple[int, bool]:
    """Write the report: the exit code and whether the report is on disk. One
    that cannot be written is printed whole on stdout, so a finished measurement
    is never lost, and a pass becomes exit 3: a run whose report is not on disk
    cannot be cited (the scoring run posts the file's sha256)."""
    problem = _write_json(path, report)
    if not problem:
        return code, True
    report["problems"].append(f"report: {problem}; the report follows on stdout")
    _say(json.dumps(report, indent=2, sort_keys=True))
    return (EXIT_INSUFFICIENT if code == EXIT_PASS else code), False


def _cli_path(value: str) -> Path:
    """A command-line path made absolute against the working directory, links
    kept: a venv's interpreter may be a link to the base interpreter."""
    return Path(os.path.abspath(value))


def _within(inner: Path, outer: Path) -> bool:
    """``inner`` is ``outer`` or lies inside it, links resolved (``OSError`` or
    ``RuntimeError`` when a path cannot be resolved)."""
    return inner.resolve().is_relative_to(outer.resolve())


def _not_a_directory_above(path: Path) -> Path | None:
    """The nearest existing ancestor of ``path`` when it is not a directory
    (links followed), so nothing can be created at ``path``; None otherwise."""
    for ancestor in path.parents:
        if os.path.lexists(ancestor):
            return None if ancestor.is_dir() else ancestor
    return None


def output_problems(
    log_dir: Path,
    report: Path,
    *,
    scratch: Path,
    checkout: Path,
    inputs: Mapping[str, Path | None],
) -> list[str]:
    """Why a run may not write its logs and its report, checked as one set
    before the lock, the scratch or any write, so a refusal writes nothing.

    Both are absolute. The log directory is new or empty: the run writes its
    ``<stem>.junit.xml`` and ``<stem>.log`` files there. Nothing (file, link or
    directory) is at the report's path. The report is not the log directory or
    above it, and inside it only as a ``.json`` file directly in it (the
    default, a name the run never generates). Neither output overlaps the
    scratch worktree, which the run creates and removes, or lies inside an input
    (``inputs``, every other path the mode reads or writes: the interpreter; the
    manifest for ``--witness`` and ``--declare``; the collection, the map and the
    map store for ``--score``). No input and not the checkout lies inside the
    scratch, which the claim of a leftover removes. The nearest existing ancestor
    of the log directory, the report and the scratch is a directory. Links are
    resolved. ``_write_json`` creates the report exclusively, and
    ``_make_log_dir`` refuses a log directory it cannot create, for what this
    cannot see.
    """
    problems = [
        f"{name} {path} is not an absolute path"
        for name, path in (("the log directory", log_dir), ("the report", report))
        if not path.is_absolute()
    ]
    if problems:
        return problems
    try:
        if os.path.lexists(log_dir) and not (log_dir.is_dir() and not any(log_dir.iterdir())):
            problems.append(f"the log directory {log_dir} exists and is not empty; give a new one")
        if os.path.lexists(report):
            problems.append(f"the report {report} exists; give a new path")
        destinations = (("the log directory", log_dir), ("the report", report), ("the scratch worktree", scratch))
        for name, path in destinations:
            blocker = _not_a_directory_above(path)
            if blocker is not None:
                problems.append(f"{name} {path} is beneath {blocker}, which is not a directory")
        if _within(log_dir, report):
            problems.append(f"the report {report} is the log directory or above it")
        elif _within(report, log_dir) and not (
            report.suffix == ".json" and report.resolve().parent == log_dir.resolve()
        ):
            problems.append(
                f"the report {report} is inside the log directory but is not a .json file directly in it; "
                "the run's .junit.xml and .log files go there"
            )
        for name, path in (("the log directory", log_dir), ("the report", report)):
            if _within(path, scratch) or _within(scratch, path):
                problems.append(f"{name} {path} overlaps the scratch worktree {scratch}")
            problems.extend(
                f"{name} {path} is inside the {other} {source}"
                for other, source in inputs.items()
                if source is not None and _within(path, source)
            )
        problems.extend(
            f"the {other} {source} is inside the scratch worktree {scratch}, which the run removes"
            for other, source in {"checkout": checkout, **inputs}.items()
            if source is not None and _within(source, scratch)
        )
    except (OSError, RuntimeError) as exc:
        problems.append(f"the outputs could not be checked: {exc}")
    return problems


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--candidates", action="store_true", help="list the candidate contracts in walk order")
    mode.add_argument("--witness", action="store_true", help="run a draft's witnesses; write nothing")
    mode.add_argument("--declare", action="store_true", help="witness, walk and write the declared manifest")
    mode.add_argument("--hash", action="store_true", help="print the working manifest's canonical sha256")
    mode.add_argument("--check", action="store_true", help="check the working manifest against its pin")
    mode.add_argument("--score", action="store_true", help="score the pinned manifest at the map's base")
    parser.add_argument("--version", default="v1")
    parser.add_argument("--history", action="store_true", help="--check: also check at the declared base")
    parser.add_argument("--at", metavar="COMMIT", help="--candidates: the commit (default: merge base with origin/main)")
    parser.add_argument("--collection", metavar="PATH", help="--score: the night's archived collection artefact")
    parser.add_argument("--map", metavar="PATH", help="--score: an explicit map (diagnostic; not citable)")
    parser.add_argument("--map-store", metavar="DIR", help="--score: the vouched map store")
    parser.add_argument("--scratch", metavar="PATH", help="the scratch worktree (default: <checkout>-corpus)")
    parser.add_argument("--python", metavar="PATH", help="the interpreter for witness runs")
    parser.add_argument(
        "--log-dir", metavar="PATH", help="logs and reports, a new or empty directory (default: logs/corpus/<stamp>-...)"
    )
    parser.add_argument(
        "--json", metavar="PATH", help="--score: the report, a path where nothing exists (default: <log dir>/score.json)"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    version = args.version
    if version not in MANIFEST_PATHS:
        print(f"unknown version {version!r}; known: {sorted(MANIFEST_PATHS)}", file=sys.stderr)
        return EXIT_REFUSED
    if args.score and not args.collection:
        print("--score needs --collection (the night's archived collection artefact)", file=sys.stderr)
        return EXIT_REFUSED
    repo_root = _REPO_ROOT
    runner = ng.SystemRunner()
    mode = next(name for name in ("candidates", "witness", "declare", "hash", "check", "score") if getattr(args, name))
    # Every path is absolute before it reaches git or pytest, which run in other directories.
    log_dir = _cli_path(args.log_dir) if args.log_dir else repo_root / "logs" / "corpus" / f"{_stamp()}-{version}-{mode}"
    python = _cli_path(args.python) if args.python else ng.default_python(sys.executable)
    scratch = _cli_path(args.scratch) if args.scratch else repo_root.with_name(f"{repo_root.name}{SCRATCH_SUFFIX}")

    if args.hash:
        payload, errors = read_manifest_file(repo_root / MANIFEST_PATHS[version])
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return EXIT_REFUSED
        _say(manifest_sha256(payload))
        return EXIT_PASS

    if args.candidates:
        try:
            commit = args.at or runner.git(repo_root, ["merge-base", "HEAD", MAIN_REF]).strip()
            listed = candidates_at(runner, repo_root, commit)
        except (RuntimeError, ValueError) as exc:  # ValueError: refuse_unsafe_git (``--at config``)
            print(f"git could not list the candidates: {exc}", file=sys.stderr)
            return EXIT_REFUSED
        for path in listed:
            _say(path)
        return EXIT_PASS

    if args.check:
        problems = check_manifest(repo_root, version, PINNED_MANIFESTS)
        if not problems and args.history:
            problems = history_check(repo_root, version, runner)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        if problems:
            return EXIT_FAIL
        _say(f"check passed: {MANIFEST_PATHS[version]}" + (" (history too)" if args.history else ""))
        return EXIT_PASS

    report_path = (
        (_cli_path(args.json) if args.json else log_dir / "score.json") if args.score else log_dir / f"{mode}.json"
    )
    # Every path the mode reads or writes besides its outputs and the scratch (output_problems' inputs).
    inputs: dict[str, Path | None] = {"python": python}
    if args.witness or args.declare:
        # Read before the claim of a leftover scratch; --declare writes it after the scratch is removed.
        inputs["manifest"] = repo_root / MANIFEST_PATHS[version]
    if args.score:
        inputs["collection"] = _cli_path(args.collection)
        inputs["map"] = _cli_path(args.map) if args.map else None
        inputs["map store"] = None if args.map else (
            _cli_path(args.map_store) if args.map_store else selector.default_map_store(os.environ)
        )
    # Checked as one set before the lock, the scratch or any write: a refusal writes nothing.
    output_errors = output_problems(log_dir, report_path, scratch=scratch, checkout=repo_root, inputs=inputs)
    if output_errors:
        for problem in output_errors:
            print(f"  - {problem}", file=sys.stderr)
        return EXIT_REFUSED

    if args.witness or args.declare:
        code, report = declare(
            repo_root,
            scratch=scratch,
            python=python,
            version=version,
            pins=PINNED_MANIFESTS,
            log_dir=log_dir,
            runner=runner,
            write=args.declare,
        )
        code, _ = _emit_report(report_path, report, code)
        for problem in report["problems"]:
            print(f"  - {problem}", file=sys.stderr)
        walked = report.get("walk")
        if walked:
            _say(f"walk: {walked['accepted']}/{walked['total']} accepted, stop={walked['stop']}")
        if code == EXIT_PASS:
            _say(f"{report['result']} {version} sha256={report['manifest_sha256']} base={report['declared_base']}")
        return code

    try:
        if args.map:
            map_path: Path | None = inputs["map"]
            test_map, map_errors = selector.load_map(map_path)
            source = "explicit"
        else:
            store = inputs["map store"]
            if store is None:
                print("no map store: LOCALAPPDATA is not set; pass --map-store", file=sys.stderr)
                return EXIT_REFUSED
            test_map, map_errors, map_path = selector.load_vouched_map(store, now=datetime.now(timezone.utc))
            source = "vouched"
    except (ValueError, RecursionError) as exc:
        # parse_map catches UnicodeDecodeError and JSONDecodeError only (select_tests.py:1621-1624).
        print(f"  - the test map could not be read: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    if test_map is None or map_errors:
        for problem in map_errors or ["no usable test map"]:
            print(f"  - {problem}", file=sys.stderr)
        return EXIT_REFUSED
    code, report = score(
        ScoreInputs(
            repo_root=repo_root,
            scratch=scratch,
            python=python,
            test_map=test_map,
            map_source=source,
            map_path=map_path,
            collection=inputs["collection"],
            log_dir=log_dir,
            version=version,
            pins=PINNED_MANIFESTS,
        ),
        runner,
    )
    code, written = _emit_report(report_path, report, code)
    for problem in report["problems"]:
        print(f"  - {problem}", file=sys.stderr)
    for case in report["cases"]:
        _say(f"{case['id']} {case['bf']} {case['class']} {case['outcome']}")
    if written:  # the closing line only with its report on disk: the scoring run posts the file's sha256
        if "closing_line" in report:
            _say(report["closing_line"])
        _say(f"report={report_path.as_posix()}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
