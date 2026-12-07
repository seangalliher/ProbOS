#!/usr/bin/env python
"""Fail-broad impact selection in shadow mode (AD-1270f, slice 1 of N).

The canonical gate is ~15.4 minutes over 26,340 nodes. Running it after every
small issue caps throughput, but filename-only selection cannot see fixtures,
dynamic imports, indirect consumers or seam contracts, so it buys speed with
false confidence.

This script is an **acceleration tool with no release authority of its own.**
Only a validated success receipt from ``scripts/run_test_gate.py`` is release
authority, and this script has no preflight phase. The CLI's ``--select`` output
is advisory and no workflow may consume it as evidence. The gate itself calls
``select`` only under ``run_test_gate.py --select`` (AD-1391 S3b): every
fail-broad verdict runs the full suite there, and a selected run's receipt,
``<name>.selected.receipt.json``, authorizes only the push it was gated for and
is never full-suite evidence. Without ``--select`` the gate never reads it.

Promotion condition (write it here so it cannot be quietly dropped)
------------------------------------------------------------------
The selector may stop being shadow-only when **all** hold:

1. the enrollment series reaches 20 eligible rows with zero detected misses;
2. the historical BF mutation corpus is predeclared, hashed, and scores zero
   misses; and
3. a Captain-ratified decision records the change.

The Captain ratified the promotion on 2026-12-02 (#1968 comment 7354070651),
which meets condition 3. Nightly runs and PR CI replace condition 1: its series
is NOT complete and is not claimed. Condition 2 is kept as an acceptance test,
AD-1391 S6, NOT built when AD-1391 S5 merged. The selected gate is in effect
only while the ``Selected gate status`` line in
``.github/agents/orchestrator.agent.md`` says so, and that line needs #1967
closed and condition 2 met (AD-1391 S5).
Any text describing the series, the BF corpus, the p95 leaf-feedback figure, or
the "zero misses" acceptance as complete is false.

Usage::

    python scripts/select_tests.py --capture-map            # out of band, on demand
    python scripts/select_tests.py --select
    python scripts/select_tests.py --shadow
    python scripts/select_tests.py --declare-enrollment
    python scripts/select_tests.py --check
    python scripts/select_tests.py --gate-balance COLLECTION JUNIT

Fail broad on doubt
-------------------
Every rule in :data:`FAIL_BROAD_RULES` promotes the verdict to ``fail-broad``,
which means *run the whole suite*. Rules accumulate: one run reports every rule
that fired, never just the first. An empty measurement -- git unable to answer,
a map that will not parse, a collection artifact that will not load -- means
fail-broad, never "select nothing".

What this does NOT catch
------------------------
1.  **Parametrized tests collapse to one coverage context.** Measured on this
    tree: of 414 non-empty contexts, 0 carried a ``[param]`` suffix, and 4
    contexts fanned out to 8, 16 and 4 collected nodes. Fan-out is conservative
    -- one context selects every parameterisation -- so this is safety, not
    precision.
2.  **A test that executes no measured line produces no context.** Measured:
    466 tests executed, 441 nodes reachable from contexts, **25 tests had no
    context at all**. Those nodes are recorded in the map's
    ``uncontexted_tests`` census and are **unconditionally selected on every
    run**; a collected node that is in neither the resolved set nor that census
    fires ``uncontexted-test``. Scoping the rule to *unaccounted* nodes rather
    than to *uncontexted* ones is deliberate: the literal reading is
    permanently on against any real map, and a rule that never turns off is not
    a safety property, it is a broken selector that merely looks safe.
3.  **Context to node-ID translation is a translation, and translations rot.**
    Contexts render dotted (``tests.test_builder_agent.TestAct.test_x``) while
    the gate speaks node IDs (``tests/test_builder_agent.py::TestAct::test_x``).
    Verified against the live 26,340-node collection: 414 of 414 non-empty
    contexts resolved to at least one collected node, 0 unresolvable. A context
    that resolves to nothing fails broad; it is never silently dropped.
4.  **Static AST only, never regex over source text.** A dotted path inside a
    docstring or a ``#`` comment must not read as behaviour. Callees are
    canonicalised through a per-module import-alias map, because
    ``from importlib import import_module`` renders a bare name with no
    attribute node at all. A binding rebound at runtime, or a helper that wraps
    an import, is still not seen.
5.  **Untracked files are invisible by construction**, because the file index
    comes from ``git ls-files``. That is the point: the canonical gate
    materializes ``HEAD``, so anything satisfied by uncommitted work would pass
    locally and fail in the gate.
6.  **Coverage sees executed lines, not files opened.** A changed ``.yaml``,
    ``.md`` or ``.json`` that a test reads produces no context anywhere -- 101
    of this repository's 1,441 test files reference ``docs/``, ``config/`` or
    ``.yaml`` paths. So ``unknown-module`` is scoped **broader** than the
    program's literal wording: any changed path the map can neither measure nor
    resolve as a test file fails broad, and an empty selection for a non-empty
    change set fails broad by construction. Measured on the live tree: the
    three doc-only edits present during this build selected **0 of 26,340**
    nodes before that widening, which is the exact miss shape the ledger would
    have recorded as a clean ``selected`` verdict. AD-1391 S1b (#1968)
    replaces the widening for non-``.py`` paths with rule 3
    (:func:`classify_data_path`): the test files that open or name the path
    are selected; a path only code names fails broad (``data-read-by-code``)
    unless that evidence covered Python child processes (AD-1391 S2a); a path
    nothing names fails broad (``data-unmapped``) unless the map's
    open-tracking evidence shows nothing opens it, and then it is neutral,
    recorded in ``details``.
7.  **The 1.74x coverage multiplier is a 466-node subset figure**, not a
    suite-wide measurement. Coverage overhead scales with executed bytecode,
    not wall time.
8.  **``--gate-balance`` measures, it does not rebalance.** Under
    ``--dist=loadfile`` a file is never split across workers, so one file can
    set the critical path: ``test_experience.py`` did in every September gate
    (``docs/development/test-suite-optimization-plan.md`` section 3.2). Per-worker
    node counts alone understate the imbalance, so the report adds each
    worker's busy time (from the ``timing`` block of its ``gwN.json`` when
    present, otherwise from JUnit), the critical-path worker and that worker's
    dominant file. This slice changes no distribution.

Writes nothing in ``--select``, ``--check`` and ``--gate-balance``. ``--shadow``
writes exactly two artifacts of its own -- the bulky record under the ignored
``logs/gates/shadow/`` and one appended line in the tracked ledger -- and never
edits source, tests, or configuration. ``--capture-map`` runs an instrumented
suite out of band and writes its map, and with ``--census`` its census and each
pass's kept log beside that (AD-1391 S2b); it is never invoked by
``run_test_gate.py`` and must never be, because coverage instrumentation
measured **1.74x** on a 466-node subset, which extrapolates to roughly +11
minutes on release authority.
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Iterable, Mapping, Sequence

import yaml

_REPO_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_SEAMS_DIR = _REPO_ROOT / "docs" / "development" / "seams"
_DEFAULT_LEDGER = (
    _REPO_ROOT / "docs" / "development" / "test-selection-shadow-ledger.jsonl"
)
_DEFAULT_ARTIFACT_DIR = _REPO_ROOT / "logs" / "gates"


def _load_gate_timing() -> ModuleType:
    """Load the shared timing helper that sits beside this script, by path.

    ``python -P`` and a path-loaded test have no ``scripts/`` on ``sys.path``, so
    a plain import would depend on how this file was started.
    """
    name = "_gate_timing"
    path = Path(__file__).resolve().with_name("_gate_timing.py")
    cached = sys.modules.get(name)
    cached_file = getattr(cached, "__file__", None)
    if cached is not None and cached_file and Path(cached_file).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"gate timing helper cannot be loaded: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


_gate_timing = _load_gate_timing()

#: Bumped when the map payload shape changes. A drift fires ``map-schema``.
SCHEMA_VERSION = 1

#: Bumped when selection semantics change in a way that invalidates an existing
#: map. A map captured by a different selector cannot be trusted to mean the
#: same thing, so a mismatch fires ``map-schema`` rather than being tolerated.
#: ``ad-1391.1``: the change set is the change's own diff (AD-1391 S1a, #1968).
#: ``ad-1391.2``: a glob names exactly the paths it matches, and rule 3 reads
#: the map's ``data_readers_cover_children`` flag (AD-1391 S2a).
SELECTOR_VERSION = "ad-1391.2"

#: Bumped when the capture procedure changes (coverage configuration, context
#: mode, measured roots).
#: ``2``: two passes under pytest-cov's ``--cov-context=test``, coverage read by
#: the recorded file name, and the audit hook's open tracking (AD-1391 S2b).
MAP_VERSION = "2"

LEDGER_SCHEMA_VERSION = 1
SERIES_NAME = "selector-shadow-v1"
TARGET_RUNS = 20

#: Every fail-broad rule ID, the single source of truth. ``tests/
#: test_ad1270f_impact_selector.py`` asserts that this set equals the set of
#: IDs covered by firing tests, so adding a rule without a firing test fails
#: the suite.
#:
#: ``uncontexted-test`` covers the three ways the selector can fail to enumerate
#: the tests it is responsible for including: a collected node accounted for
#: neither by a resolved context nor by the map's uncontexted census; a map
#: context that resolves to no collected node; and a seam manifest whose
#: ``crossing_test`` values cannot be read. All three mean the same thing --
#: there are tests the selector cannot see -- so they share one ID.
#:
#: AD-1391 S1a (#1968) adds four: ``map-stale`` (an always-full or selector
#: path changed between the map's base and the change's merge base),
#: ``merge-base-unknown`` (the change's own diff cannot be measured), and
#: ``process-code`` and ``storage-code`` (a changed non-test module starts or
#: signals a process, or touches SQLite storage).
#:
#: AD-1391 S1b adds two for a changed non-``.py`` path (rules 3 and 4, see
#: :func:`classify_data_path`): ``data-read-by-code`` (no test file opens or
#: names it, but non-test code may read it) and ``data-unmapped`` (no test
#: file opens or names it, and the map cannot show that nothing does).
FAIL_BROAD_RULES: tuple[str, ...] = (
    "map-missing",
    "map-schema",
    "map-base-unknown",
    "map-not-ancestor",
    "map-tree-mismatch",
    "map-stale",
    "merge-base-unknown",
    "change-deleted",
    "change-renamed",
    "blast-radius",
    "unknown-module",
    "dynamic-import",
    "process-code",
    "storage-code",
    "data-read-by-code",
    "data-unmapped",
    "uncontexted-test",
    "selector-self-change",
)

#: ``fnmatch`` patterns over repo-relative POSIX paths: the always-full tier
#: (AD-1391 Q1 calls it UNSEEN). A change to any of them affects tests in ways
#: no coverage map can see -- dependencies, test configuration, the gate's own
#: tooling, configuration the runtime reads at boot, and security and
#: authentication code, where an escaped regression is a security failure -- so
#: it runs the whole suite. ``fnmatch`` ``*`` crosses ``/``, which is what makes
#: these globs the deliberately broader choice: ``config/*`` covers every file
#: under ``config/``, and ``src/probos/*protocol*.py`` covers
#: ``src/probos/protocols.py`` and every per-domain ``discovery/protocol.py``
#: alike. Any uncertainty selects more tests, never fewer. Root ``conftest.py``,
#: ``requirements*``, ``.gitattributes``, ``.coveragerc``, ``pytest.ini``,
#: ``setup.cfg`` and ``tox.ini`` do not exist on this tree today; they are listed
#: so one appearing later is caught without a code change.
#:
#: Keep this one literal tuple of string constants:
#: ``scripts/check_config_facade.py`` (``blast_radius_patterns``) reads it by
#: AST, and its tripwire fails when no entry covers ``config_models/``.
BLAST_RADIUS_PATTERNS: tuple[str, ...] = (
    # Dependencies and test configuration.
    "pyproject.toml",
    "uv.lock",
    "requirements*",
    "ui/package*.json",
    "*conftest.py",
    ".gitattributes",
    ".coveragerc",
    "pytest.ini",
    "setup.cfg",
    "tox.ini",
    # The gate and test tooling.
    "scripts/run_test_gate.py",
    "scripts/_gate_*",
    "scripts/_ci_*",
    "scripts/ci_*",
    # Configuration.
    "config/*",
    "src/probos/config.py",
    "src/probos/config_models/*.py",
    "src/probos/config_profiles.py",
    # Security and authentication.
    "src/probos/security/*",
    "src/probos/credential_store.py",
    "src/probos/approval_authority.py",
    "src/probos/clearance_grants.py",
    "src/probos/execution/authority.py",
    "src/probos/execution/command_gate.py",
    "src/probos/execution/command_policy.py",
    "src/probos/mesh/pre_intent_auth.py",
    "src/probos/routers/auth*.py",
    "src/probos/routers/security.py",
    "src/probos/routers/approval_authority.py",
    "src/probos/tools/permissions.py",
    "src/probos/tools/browser/credentials.py",
    "src/probos/integrations/mcp_bridge/mcp_oauth.py",
    "src/probos/integrations/m365_token_manager.py",
    "src/probos/cognitive/sandbox.py",
    "src/probos/cognitive/memory_security.py",
    "src/probos/cognitive/code_validator.py",
    "src/probos/extensions/sealed_core.py",
    # Hub modules. AD-1391 S1c deletes these five once the module-level rule
    # (one hop of importers) and the wide-reach rule replace them.
    "src/probos/runtime.py",
    "src/probos/startup/*",
    "src/probos/types.py",
    "src/probos/*protocol*.py",
    "src/probos/*event*.py",
)

#: Changing the selector, its map, its ledger, or its own tests invalidates any
#: claim the selector makes about that same tree.
SELECTOR_SELF_PATTERNS: tuple[str, ...] = (
    "scripts/select_tests.py",
    "tests/test_ad1270f_impact_selector.py",
    # AD-1391 S1b2 creates these two: the selection probe loads this module and
    # projects its rules over past merges.
    "scripts/selection_probe.py",
    "tests/test_ad1391_selection_probe.py",
    "docs/development/test-selection-shadow-ledger.jsonl",
    "logs/gates/testmap-*.json",
    # AD-1391 S2b: the capture's audit hook and plugin, the host store and
    # their tests decide what a map means.
    "scripts/_capture_audit.py",
    "scripts/_capture_pytest_plugin.py",
    "scripts/testmap_store.py",
    "tests/test_ad1391_map_capture.py",
)

#: Canonical dynamic-import callees, compared after alias canonicalisation.
DYNAMIC_IMPORT_CALLEES: frozenset[str] = frozenset(
    {"importlib.import_module", "__import__"}
)

#: Canonical name prefixes whose use marks a changed non-test module as process
#: code (``process-code``): it starts, signals or replaces an operating-system
#: process. Coverage does not follow the child, and a leaked or mistimed process
#: breaks tests the map does not relate to the change. Compared after alias
#: canonicalisation; ``os.kill`` also covers ``os.killpg``.
PROCESS_NAME_PREFIXES: tuple[str, ...] = (
    "subprocess.",
    "asyncio.create_subprocess_",
    "os.spawn",
    "os.posix_spawn",
    "os.exec",
    "os.kill",
    "os.system",
    "os.popen",
    "os.startfile",
)

#: Top-level modules whose import marks a changed non-test module as storage
#: code (``storage-code``), as does a class named ``*ConnectionFactory`` or with
#: a base of that name (the storage protocol, ``src/probos/protocols.py``).
STORAGE_MODULES: frozenset[str] = frozenset({"sqlite3", "aiosqlite"})
STORAGE_PROTOCOL = "ConnectionFactory"

#: The branch a change is measured against. ``select`` diffs the working tree
#: against ``git merge-base HEAD <ref>``: the change's own diff, never the map's
#: base (AD-1391 Q1). Diffing against the map's base put every merge since the
#: capture into every later change set.
DEFAULT_BASE_REF = "origin/main"

_MEASURED_SOURCE_PREFIX = "src/probos/"

#: Rule 3 (AD-1391 S1b): a string literal longer than this, or with a newline,
#: is prose, never a repository path.
_LITERAL_MAX_LENGTH = 260
#: A literal holding any of these, with a ``/`` before the first, is a glob: it
#: names exactly the paths ``fnmatch.fnmatchcase`` matches (AD-1391 S2a).
_GLOB_CHARACTERS = "*?["
#: A directory literal names the paths under it only from two segments up.
#: ``"docs"`` or ``"tests"`` alone appears in hundreds of files as a path
#: piece; as evidence it would let any of them stand in for the real reader.
_MIN_PREFIX_SEGMENTS = 2

#: AD-1391 S1c1 (#1968): test files every selected run includes. They load the
#: configuration and the event types, which a regression anywhere tends to
#: break first. ``tests/test_runtime.py`` stays out: it builds a real runtime
#: per test (about 180 s serial, measured 2026-12-02), and runtime and startup
#: edits already run full (the hub patterns in ``BLAST_RADIUS_PATTERNS``).
#: ``tests/test_ad1270f_impact_selector.py`` pins that there are at most ten
#: and that each is an existing test file.
SMOKE_TEST_FILES: tuple[str, ...] = (
    "tests/test_config.py",
    "tests/test_events.py",
)
#: AD-1391 S1c1: test files changed since the map's base (the drift set) are
#: always selected. Above this many, the map is too old to select from
#: (``map-stale``).
DRIFT_LIMIT = 150
#: AD-1391 S1c1: each dynamic-import callee's parameters, in order (the same
#: two callees as ``DYNAMIC_IMPORT_CALLEES``).
_DYNAMIC_IMPORT_PARAMETERS: dict[str, tuple[str, ...]] = {
    "importlib.import_module": ("name", "package"),
    "__import__": ("name", "globals", "locals", "fromlist", "level"),
}
#: AD-1391 S1c1: every spelling the import graph reads as a loader call, once
#: the call's head is resolved through the file's bindings
#: (``loader_bindings``), and the callee whose parameters it takes. The
#: builtin loader has three spellings; ``importlib.__import__`` is
#: ``importlib._bootstrap.__import__``, not the builtin object, and takes the
#: same parameters. Any other way to reach a loader is a blind spot of the
#: contract.
#: Graph-only: ``dynamic_import_sites`` keeps ``DYNAMIC_IMPORT_CALLEES``.
_GRAPH_LOADERS: dict[str, str] = {
    "importlib.import_module": "importlib.import_module",
    "__import__": "__import__",
    "builtins.__import__": "__import__",
    "importlib.__import__": "__import__",
}
#: AD-1391 S1c1: the modules that hold a loader, through which an assignment
#: may reach one (``module = importlib`` then ``module.import_module``).
_GRAPH_LOADER_HOSTS: frozenset[str] = frozenset({"importlib", "builtins"})

#: AD-1391 S2b (#1968): the capture's pytest overrides, the canonical gate's
#: (``run_test_gate._PYTEST_CONFIG_OVERRIDES``; a test pins the two equal), so
#: the capture collects the gate's node set.
CAPTURE_PYTEST_OVERRIDES: tuple[str, ...] = (
    "addopts=",
    "python_files=test_*.py *_test.py",
    "python_classes=Test*",
    "python_functions=test_*",
    "norecursedirs=",
    "junit_family=legacy",
)
#: AD-1391 S2b: the marker of the gate's serial pass; the capture's pass 2.
CAPTURE_SERIAL_MARKER = "process_timing"
#: AD-1391 S2b: the two passes, also the token each pass's root inherits.
CAPTURE_PASSES: tuple[str, str] = ("pass-1", "pass-2")
#: AD-1391 S2b: workers of pass 1 by the commit charge before the capture
#: (percent of the commit limit): the first bound it is at or below decides;
#: above every bound, or unreadable, the capture is refused. Frozen from the
#: measurement (S2b section 10, A14): the largest rise of the charge measured
#: at 8 workers was 31.013 points, and floor(90 - 31.013) = 58.
CAPTURE_WORKERS_BY_CHARGE: tuple[tuple[float, int], ...] = ((58.0, 8),)
#: AD-1391 S2b: stop rules, judged after each wait of up to
#: ``CAPTURE_POLL_SECONDS`` for a running pass to exit, and inside each
#: scratch walk (A7). Frozen from the measurement (S2b section 10, A14): the
#: capture of record took 3,628.1 s, and the largest scratch peak measured was
#: 187,328,180 bytes.
CAPTURE_TIMEOUT_SECONDS = 4500.0
CAPTURE_MAX_SCRATCH_BYTES = 400_000_000
CAPTURE_MAX_COMMIT_PERCENT = 92.0
CAPTURE_POLL_SECONDS = 10.0
#: AD-1391 S2b: a larger map is not stored. Frozen from the measurement (S2b
#: section 10, A14): twice the 26,341,910-byte map of record, rounded up to 1 MiB.
MAP_MAX_BYTES = 53_477_376
#: AD-1391 S2b: programs a captured process may start that are not Python, so
#: no child record is expected for them. A program not listed, including an
#: unknown one (``?``), must be matched by exactly one hooked child, or the map
#: does not claim child coverage. Frozen from the measurement's census of
#: spawned programs (S2b section 10, A14); shells and script runtimes (``cmd``,
#: ``powershell``, ``pwsh``, ``node``) stay out, because they can start Python.
NON_PYTHON_PROGRAMS: frozenset[str] = frozenset({"attrib", "git", "hostname", "rg", "taskkill"})
#: AD-1391 S2b: messages that start with these mean the capture refused to start
#: (the nightly records ``refused``) or a stop rule ended it (CLI exit 3).
CAPTURE_REFUSED_PREFIX = "capture refused: "
CAPTURE_STOPPED_PREFIX = "capture stopped: "
EXIT_CAPTURE_STOPPED = 3
EXIT_LOCK_HELD = 4
#: AD-1391 S2b: the wrapper's gate lock, in the git common directory
#: (``nightly_gate.GATE_LOCK_NAME``; a test pins the two equal).
GATE_LOCK_NAME = "probos-test-gate.lock"
#: AD-1391 S2b: the host store of vouched maps (``LOCALAPPDATA`` joined with
#: these), outside both repositories and the vessel's data.
MAP_STORE_PARTS: tuple[str, str] = ("ProbOS-gate", "maps")
VOUCH_NAME = "current.json"
VOUCH_SCHEMA_VERSION = 1
#: AD-1391 S2b: a vouched map is usable this long after its last vouch
#: (design decision 5, comment 7269153503).
MAP_FRESH_FOR = timedelta(hours=28)
#: AD-1391 S2b: stored map names, capture time first so name order is time order.
STORED_MAP_NAME = re.compile(r"testmap-\d{8}T\d{6}Z-[0-9a-f]{12}\.json")
_OBJECT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_SHA256_TEXT = re.compile(r"[0-9a-f]{64}")


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def node_digest(values: Sequence[str]) -> str:
    """Digest of a node sequence, byte-identical to the gate's ``_node_digest``.

    Same shape as ``_digest`` in ``scripts/_gate_pytest_plugin.py``: a JSON dump
    of the tuple with ``ensure_ascii=True`` and ``separators=(",", ":")``. This
    is what makes a later miss recomputable rather than merely assertable.
    """
    payload = json.dumps(
        tuple(values), ensure_ascii=True, separators=(",", ":")
    ).encode("utf-8")
    return _sha256(payload)


def _git(
    repo_root: Path, *arguments: str
) -> subprocess.CompletedProcess[str] | None:
    """Run git, returning ``None`` when it cannot be executed at all.

    ``check=False``: several callers treat a nonzero exit as the answer
    (``merge-base --is-ancestor`` exits 1 for "not an ancestor"), so raising
    would discard the measurement.
    """
    try:
        return subprocess.run(
            ["git", *arguments],
            cwd=repo_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError:
        return None


def _git_text(repo_root: Path, *arguments: str) -> str | None:
    completed = _git(repo_root, *arguments)
    if completed is None or completed.returncode != 0:
        return None
    return completed.stdout.strip()


def tracked_files(repo_root: Path, *patterns: str) -> list[str] | None:
    """Repo-relative POSIX names git tracks, or ``None`` when git cannot answer.

    ``None`` rather than ``[]`` so the caller degrades loudly. For this script
    an empty measurement must mean fail-broad; reading it as "nothing to
    select" is the worst available failure mode.
    """
    completed = _git(repo_root, "ls-files", "-z", "--", *patterns)
    if completed is None or completed.returncode != 0:
        return None
    return sorted(
        name.replace("\\", "/") for name in (completed.stdout or "").split("\0") if name
    )


def tree_fingerprint(repo_root: Path) -> str | None:
    """SHA-256 over canonical status lines plus the staged diff.

    The receipt idiom from ``run_test_gate.py``: it identifies *this tree*, not
    a timestamp, so a same-tree retry is detectable and cannot pad the sample.
    """
    status = _git(
        repo_root, "status", "--porcelain=v1", "--untracked-files=all"
    )
    staged = _git(repo_root, "diff", "--cached", "--binary", "--no-ext-diff")
    if status is None or status.returncode != 0:
        return None
    if staged is None or staged.returncode != 0:
        return None
    canonical = "\n".join((status.stdout or "").splitlines()).encode("utf-8")
    return _sha256(canonical + b"\0" + (staged.stdout or "").encode("utf-8"))


# ---------------------------------------------------------------------------
# Context <-> node-ID translation
# ---------------------------------------------------------------------------


def context_for_node(node_id: str) -> str | None:
    """Dotted coverage context for a pytest node ID, or ``None``.

    ``tests/test_builder_agent.py::TestAct::test_x[1]`` becomes
    ``tests.test_builder_agent.TestAct.test_x``. The ``[param]`` suffix is
    dropped because ``dynamic_context = test_function`` names the function, not
    the parameterisation -- so every parameterisation of a test shares one
    context and one context selects all of them.
    """
    path, separator, rest = node_id.replace("\\", "/").partition("::")
    if not separator or not path.endswith(".py") or not rest:
        return None
    dotted = path[: -len(".py")].replace("/", ".")
    tail = rest.split("[")[0].replace("::", ".")
    if not tail:
        return None
    return f"{dotted}.{tail}"


def build_context_index(nodes: Iterable[str]) -> dict[str, tuple[str, ...]]:
    """Map each context to every collected node that resolves to it (fan-out)."""
    index: dict[str, list[str]] = {}
    for node in nodes:
        context = context_for_node(node)
        if context is None:
            continue
        index.setdefault(context, []).append(node)
    return {context: tuple(sorted(found)) for context, found in index.items()}


# ---------------------------------------------------------------------------
# Change set
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChangeEntry:
    """One line of ``git diff --name-status --find-renames -M``."""

    status: str
    raw_status: str
    path: str
    old_path: str | None = None


def changed_entries(
    repo_root: Path, base: str
) -> tuple[tuple[ChangeEntry, ...], tuple[str, ...]]:
    """Changes between ``base`` and the working tree, plus any hard errors."""
    completed = _git(
        repo_root, "diff", "--name-status", "--find-renames", "-M", "-z", base
    )
    if completed is None or completed.returncode != 0:
        detail = "git is unavailable" if completed is None else completed.stderr.strip()
        return (), (f"git diff against {base} failed: {detail or 'unknown error'}",)

    return parse_name_status(completed.stdout or ""), ()


def parse_name_status(output: str) -> tuple[ChangeEntry, ...]:
    """Entries of ``git diff --name-status -M -z`` output, sorted by path.

    Shared with the AD-1391 S1b2 probe, which diffs two commits instead of the
    working tree.
    """
    fields = [item for item in output.split("\0") if item]
    entries: list[ChangeEntry] = []
    index = 0
    while index < len(fields):
        raw_status = fields[index]
        letter = raw_status[:1]
        index += 1
        if letter in {"R", "C"}:
            if index + 1 >= len(fields):
                break
            old_path = fields[index].replace("\\", "/")
            new_path = fields[index + 1].replace("\\", "/")
            index += 2
            entries.append(ChangeEntry(letter, raw_status, new_path, old_path))
        else:
            if index >= len(fields):
                break
            path = fields[index].replace("\\", "/")
            index += 1
            entries.append(ChangeEntry(letter, raw_status, path))
    return tuple(sorted(entries, key=lambda item: (item.path, item.status)))


def changed_paths(entries: Sequence[ChangeEntry]) -> tuple[str, ...]:
    """Every path a change touches, including the source side of a rename."""
    paths: set[str] = set()
    for entry in entries:
        paths.add(entry.path)
        if entry.old_path:
            paths.add(entry.old_path)
    return tuple(sorted(paths))


def matches_any(path: str, patterns: Sequence[str]) -> str | None:
    """The first pattern matching ``path``, or ``None``."""
    for pattern in patterns:
        if fnmatch.fnmatchcase(path, pattern):
            return pattern
    return None


# ---------------------------------------------------------------------------
# Dynamic-import detection (AST only)
# ---------------------------------------------------------------------------


def import_aliases(tree: ast.AST) -> dict[str, str]:
    """Map every imported binding to its canonical dotted name.

    Without this an attribute-only matcher is walked straight through by
    ordinary import style: ``from importlib import import_module`` renders a
    bare ``import_module`` with no attribute node at all. Collected in a
    pre-pass because a function-level import may sit below the call it binds.
    """
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                aliases[alias.asname or alias.name.split(".")[0]] = (
                    alias.name if alias.asname else alias.name.split(".")[0]
                )
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return aliases


def render_callee(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = render_callee(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def canonical_callee(rendered: str, aliases: dict[str, str]) -> str:
    """Rewrite through ``aliases`` so equivalent import styles compare equal."""
    if not rendered:
        return rendered
    head, _, tail = rendered.partition(".")
    target = aliases.get(head)
    if target is None:
        return rendered
    return f"{target}.{tail}" if tail else target


def dynamic_import_sites(source: str, path: str) -> list[str]:
    """Non-constant ``import_module`` / ``__import__`` call sites in ``source``.

    A constant argument is a static import the map already sees. A computed one
    is a dependency edge no static index can follow, which is precisely the
    class filename-only selection gets wrong.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        # An unparseable file is the ``compile`` preflight phase's failure to
        # report; duplicating it here would produce two errors for one defect.
        # Fail broad rather than silently treating it as clean.
        return [f"{path}: could not be parsed"]
    aliases = import_aliases(tree)
    findings: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        callee = canonical_callee(render_callee(node.func), aliases)
        if callee not in DYNAMIC_IMPORT_CALLEES:
            continue
        first = node.args[0] if node.args else None
        if first is None or not isinstance(first, ast.Constant):
            findings.append(f"{path}:{node.lineno}: {callee}(...) on a non-constant")
    return findings


def process_code_sites(source: str, path: str) -> list[str]:
    """Every use of a process API in ``source``, as ``path:line: name``.

    AST only. A reference counts, not only a call: ``runner=subprocess.run``
    hands the API on without calling it here. An import alone does not count,
    and neither does a name inside a string, a comment or a docstring. A file
    that cannot be parsed is a finding: doubt fails broad.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return [f"{path}: could not be parsed"]
    aliases = import_aliases(tree)
    findings: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Attribute, ast.Name)):
            continue
        name = canonical_callee(render_callee(node), aliases)
        if name.startswith(PROCESS_NAME_PREFIXES):
            findings.add(f"{path}:{node.lineno}: {name}")
    return sorted(findings)


def storage_code_sites(source: str, path: str) -> list[str]:
    """Every SQLite import or storage-protocol class in ``source`` (AST only).

    A base is compared after alias canonicalisation, as process names are:
    ``CF`` bound by ``from ... import ConnectionFactory as CF`` is the protocol.
    A file that cannot be parsed is a finding: doubt fails broad.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return [f"{path}: could not be parsed"]
    aliases = import_aliases(tree)
    findings: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in STORAGE_MODULES:
                    findings.add(f"{path}:{node.lineno}: import {alias.name}")
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            if node.module.split(".")[0] in STORAGE_MODULES:
                findings.add(f"{path}:{node.lineno}: from {node.module} import")
        elif isinstance(node, ast.ClassDef):
            bases = [
                canonical_callee(render_callee(base), aliases).rsplit(".", 1)[-1]
                for base in node.bases
            ]
            if node.name.endswith(STORAGE_PROTOCOL) or STORAGE_PROTOCOL in bases:
                findings.add(
                    f"{path}:{node.lineno}: class {node.name} implements "
                    f"{STORAGE_PROTOCOL}"
                )
    return sorted(findings)


def code_findings(
    path: str, source: str | None, error: str = ""
) -> list[tuple[str, str]]:
    """``(rule, detail)`` pairs for one changed ``.py`` file's content.

    ``dynamic-import`` reads every file. ``process-code`` and ``storage-code``
    read non-test modules only: about 270 test files use a process or SQLite
    API for their own fixtures (git, temporary databases), and a changed test
    file already selects its own nodes. ``source`` ``None`` means the file
    could not be read, and doubt fires every rule that applies. Shared by
    :func:`select` and the AD-1391 S1b2 probe.
    """
    code_rules = not path.startswith("tests/")
    if source is None:
        unread = (
            ("dynamic-import", "process-code", "storage-code")
            if code_rules
            else ("dynamic-import",)
        )
        return [(rule, f"{path} could not be read: {error}") for rule in unread]
    findings = [
        ("dynamic-import", found) for found in dynamic_import_sites(source, path)
    ]
    if code_rules:
        findings.extend(
            ("process-code", found) for found in process_code_sites(source, path)
        )
        findings.extend(
            ("storage-code", found) for found in storage_code_sites(source, path)
        )
    return findings


def change_findings(entry: ChangeEntry) -> list[tuple[str, str]]:
    """``change-deleted`` or ``change-renamed`` when either side is ``.py``.

    AD-1391 S1b (#1968): a deleted or renamed non-``.py`` path goes through
    rule 3 on both sides instead (:func:`classify_data_path`), so a test that
    names it is selected and doubt still fails broad.
    """
    if not (entry.path.endswith(".py") or (entry.old_path or "").endswith(".py")):
        return []
    if entry.status == "D":
        return [("change-deleted", entry.path)]
    if entry.status in {"R", "C"}:
        return [
            (
                "change-renamed",
                f"{entry.old_path} -> {entry.path} ({entry.raw_status})",
            )
        ]
    return []


# ---------------------------------------------------------------------------
# Data paths: rules 3 and 4 (AD-1391 S1b, #1968)
# ---------------------------------------------------------------------------


def is_test_file(path: str) -> bool:
    """A ``.py`` under ``tests/`` with a pytest default name.

    Every other tracked ``.py`` file, ``tests/`` helpers and fixtures included,
    is code: a path it names is read by code, not by a test.
    """
    name = path.rsplit("/", 1)[-1]
    return path.startswith("tests/") and (
        fnmatch.fnmatchcase(name, "test_*.py") or fnmatch.fnmatchcase(name, "*_test.py")
    )


@dataclass(frozen=True)
class PathNames:
    """The string literals of one ``.py`` file that can name a path."""

    literals: frozenset[str]
    #: AD-1391 S2a: each glob literal whole (a wildcard with a ``/`` before it).
    globs: frozenset[str]


def path_names(source: str) -> PathNames | None:
    """Every ``str`` constant in ``source``, normalised as a repo-relative path.

    AST only: a name in a comment is never seen, and a docstring or a message
    never equals a path, because a literal names a path only as a whole. A
    glob such as ``prompts/ad-*.md``, with a ``/`` before its first wildcard,
    is also kept whole in ``globs``: it names exactly the paths
    ``fnmatch.fnmatchcase`` matches (AD-1391 S2a). ``None`` when ``source``
    cannot be parsed: the caller treats the file as code that may name
    anything.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    literals: set[str] = set()
    globs: set[str] = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        value = node.value.strip().replace("\\", "/")
        while value.startswith("./"):
            value = value[2:]
        value = value.rstrip("/")
        if not value or "\n" in node.value or len(value) > _LITERAL_MAX_LENGTH:
            continue
        literals.add(value)
        cut = min(
            (value.find(mark) for mark in _GLOB_CHARACTERS if mark in value),
            default=-1,
        )
        if cut >= 0 and "/" in value[:cut]:
            globs.add(value)
    return PathNames(frozenset(literals), frozenset(globs))


@dataclass(frozen=True)
class NameIndex:
    """Which tracked ``.py`` files name a path in a string literal.

    ``files`` holds every tracked ``.py`` file's :class:`PathNames`, or ``None``
    when it could not be read or parsed. ``owners`` maps each basename to the
    tracked paths carrying it, so a basename names a path only when no other
    tracked path carries it.
    """

    files: dict[str, PathNames | None]
    owners: dict[str, tuple[str, ...]]

    def namers(self, path: str) -> tuple[str, ...]:
        """Files with a literal naming ``path``: the exact path, a directory
        prefix of at least two segments, a glob that matches it
        (``fnmatch.fnmatchcase``; AD-1391 S2a), or a distinctive basename."""
        parts = path.split("/")
        candidates = {path}
        candidates.update(
            "/".join(parts[:count])
            for count in range(_MIN_PREFIX_SEGMENTS, len(parts))
        )
        if set(self.owners.get(parts[-1], ())) <= {path}:
            candidates.add(parts[-1])
        found = [
            name
            for name, names in self.files.items()
            if names is not None
            and (
                names.literals & candidates
                or any(fnmatch.fnmatchcase(path, glob) for glob in names.globs)
            )
        ]
        return tuple(sorted(found))

    def unreadable(self) -> tuple[str, ...]:
        """Tracked ``.py`` files that could not be read or parsed."""
        return tuple(sorted(name for name, names in self.files.items() if names is None))


def name_index(tracked: Iterable[str], files: dict[str, PathNames | None]) -> NameIndex:
    """A :class:`NameIndex` from the tracked paths and the ``.py`` files' names.

    Pure: the selector feeds it the working tree, the S1b2 probe git blobs.
    """
    owners: dict[str, list[str]] = {}
    for path in tracked:
        owners.setdefault(path.rsplit("/", 1)[-1], []).append(path)
    return NameIndex(
        files=dict(files),
        owners={name: tuple(sorted(found)) for name, found in owners.items()},
    )


def build_name_index(repo_root: Path) -> NameIndex | None:
    """The name index of the working tree's tracked files, or ``None`` when git
    cannot list them. Reads every tracked ``.py`` file, so :func:`select` builds
    it only when the change has a path for rule 3."""
    tracked = tracked_files(repo_root)
    if tracked is None:
        return None
    files: dict[str, PathNames | None] = {}
    for name in tracked:
        if not name.endswith(".py"):
            continue
        target = repo_root / name
        if not target.is_file():
            continue  # deleted in the working tree: it names nothing there
        try:
            files[name] = path_names(target.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            files[name] = None
    return name_index(tracked, files)


@dataclass(frozen=True)
class DataDisposition:
    """How rules 3 and 4 relate one changed non-``.py`` path to tests.

    ``rule`` is a fail-broad rule id, or empty. With no rule, ``evidence`` lists
    the test files to select, or ``neutral`` is true: the one neutral
    disposition, which the caller records in ``details``.
    """

    path: str
    rule: str
    detail: str
    evidence: tuple[str, ...] = ()
    neutral: bool = False


def classify_data_path(
    path: str,
    index: NameIndex | None,
    data_readers: dict[str, tuple[str, ...]] | None,
    *,
    children_covered: bool = False,
    doubted: bool = False,
    at_base: bool = True,
) -> DataDisposition:
    """Rules 3 and 4 of AD-1391 (#1968) for one changed non-``.py`` path.

    1. Test files open it (``data_readers``) or name it: select them.
    2. Otherwise non-test code names it, or a ``.py`` file that cannot be
       parsed might: ``data-read-by-code``, unless ``children_covered`` and
       ``data_readers`` is present (AD-1391 S2a): the open tracking then
       covered Python child processes and saw no test open the path, so code
       that names it is no evidence that a test reads it.
    3. Otherwise it is under ``tests/`` (rule 4), or the map has no
       open-tracking evidence (every v1 map): ``data-unmapped``.
    4. Otherwise neutral: the evidence shows nothing opens it, and the
       detail names the first file of code that names it, if any.

    AD-1391 S2b: ``doubted`` (the capture saw the path opened outside any
    test's setup or call, S2a-C2) is ``data-unmapped`` before every other
    rule; ``at_base`` false (the path is not in the map's base commit, S2a-C3)
    is ``data-unmapped`` wherever the result would be neutral.
    """
    if index is None:
        return DataDisposition(
            path, "data-unmapped", f"{path}: the name index could not be built"
        )
    if doubted:
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: the capture saw it opened outside any test's setup or call "
            "(collection, a wider fixture, a teardown or no test)",
        )
    readers = data_readers.get(path, ()) if data_readers is not None else ()
    namers = index.namers(path)
    tests = sorted({*readers, *(name for name in namers if is_test_file(name))})
    if tests:
        return DataDisposition(
            path,
            "",
            f"{path} is opened or named by {len(tests)} test file(s), "
            f"first={tests[0]}",
            evidence=tuple(tests),
        )
    code = sorted(
        {*(name for name in namers if not is_test_file(name)), *index.unreadable()}
    )
    if code and not (children_covered and data_readers is not None):
        return DataDisposition(
            path,
            "data-read-by-code",
            f"{path}: no test file opens or names it, and non-test code may "
            f"read it, first={code[0]}",
        )
    if path.startswith("tests/"):
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: under tests/, and no test file opens or names it",
        )
    if data_readers is None:
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: no test file names it and the map has no open-tracking "
            "evidence",
        )
    if not at_base:
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: absent at the map's base, so its open tracking cannot show "
            "that no test opens it",
        )
    if code:
        return DataDisposition(
            path,
            "",
            f"{path}: open tracking with child processes shows no test opens "
            f"it; non-test code names it, first={code[0]}",
            neutral=True,
        )
    return DataDisposition(
        path,
        "",
        f"{path}: open-tracking evidence shows no test opens it and no tracked "
        ".py file names it",
        neutral=True,
    )


def data_paths(paths: Iterable[str]) -> tuple[str, ...]:
    """The changed paths rule 3 classifies: not ``.py``, and not already sent
    to the full suite by the always-full or selector tier."""
    return tuple(
        path
        for path in paths
        if not path.endswith(".py")
        and matches_any(path, BLAST_RADIUS_PATTERNS) is None
        and matches_any(path, SELECTOR_SELF_PATTERNS) is None
    )


# ---------------------------------------------------------------------------
# One hop of importers, the drift set (AD-1391 S1c1)
# ---------------------------------------------------------------------------


def module_name(path: str) -> str | None:
    """The dotted name a tracked ``.py`` path is imported as: ``src/``
    dropped, ``__init__`` naming its package. A part need not be an
    identifier (``import_module("tests.test_support-lib")`` imports
    ``tests/test_support-lib.py``); ``None`` when a part is empty or holds a
    dot, which no dotted name can reach."""
    if not path.endswith(".py"):
        return None
    parts = path[: -len(".py")].split("/")
    if parts[0] == "src":
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    if not parts or any(not part or "." in part for part in parts):
        return None
    return ".".join(parts)


def resolve_relative(module: str, level: int, package: str) -> str | None:
    """The absolute name of ``module`` imported ``level`` dots up from
    ``package``, as Python resolves it (``level`` 0: ``module`` itself).
    ``None`` when the import climbs above the top-level package, or has no
    package to climb from, which Python refuses."""
    if not level:
        return module
    parts = package.split(".") if package else []
    if level > len(parts):
        return None
    kept = parts[: len(parts) - (level - 1)]
    return ".".join([*kept, module] if module else kept)


def dynamic_import_names(call: ast.Call, callee: str) -> set[str] | None:
    """The dotted names one loader call imports; ``callee`` is a value of
    ``_GRAPH_LOADERS``.

    Empty when the name is computed: no static graph can follow it (the
    contract's blind spot 6). ``None`` when the name is a constant but the
    call cannot be resolved exactly (an unpacked argument, an unknown
    keyword, or a computed ``package``, ``fromlist`` or ``level``), or when
    a constant ``fromlist`` holds ``"*"``: a wildcard loads what the
    package's ``__all__`` names, which may be a deeper module. The file may
    then import anything.
    """
    parameters = _DYNAMIC_IMPORT_PARAMETERS[callee]
    bound: dict[str, ast.expr] = dict(zip(parameters, call.args))
    bound.update(
        (keyword.arg, keyword.value) for keyword in call.keywords if keyword.arg
    )
    name = bound.get("name")
    if not (isinstance(name, ast.Constant) and isinstance(name.value, str)):
        return set()
    if any(isinstance(argument, ast.Starred) for argument in call.args) or any(
        keyword.arg not in parameters for keyword in call.keywords
    ):
        return None
    if callee == "importlib.import_module":
        if not name.value.startswith("."):
            return {name.value}
        anchor = bound.get("package")
        if not (isinstance(anchor, ast.Constant) and isinstance(anchor.value, str)):
            return None
        module = name.value.lstrip(".")
        resolved = resolve_relative(module, len(name.value) - len(module), anchor.value)
        return None if resolved is None else {resolved}
    level = bound.get("level")
    if level is not None and not (isinstance(level, ast.Constant) and level.value == 0):
        return None
    listed = bound.get("fromlist")
    if listed is None or (isinstance(listed, ast.Constant) and listed.value is None):
        return {name.value}
    elements = listed.elts if isinstance(listed, (ast.List, ast.Tuple)) else None
    items = [
        item.value
        for item in elements or ()
        if isinstance(item, ast.Constant) and isinstance(item.value, str)
    ]
    if elements is None or len(items) != len(elements):
        return None
    if "*" in items:
        return None
    return {name.value, *(f"{name.value}.{item}" for item in items)}


def _spellings(rendered: str, bindings: dict[str, set[str]]) -> set[str]:
    """Every dotted name the rendered reference ``rendered`` may stand for:
    as written (a builtin, or a scope without a binding) and through each
    binding of its head."""
    head, _, tail = rendered.partition(".")
    return {
        f"{target}.{tail}" if tail else target
        for target in {head, *bindings.get(head, ())}
    }


def loader_bindings(tree: ast.AST) -> dict[str, set[str]]:
    """Every target each name in ``tree`` may be bound to, in any scope
    (AD-1391 S1c1). A may-analysis: a name bound in two scopes keeps both,
    so a binding in a function that never runs cannot hide a loader.

    The binding forms, a closed list: ``import a.b`` (binds ``a``) and
    ``import a.b as c``; an absolute ``from m import n [as c]``; and
    ``NAME = ref``, ``NAME: T = ref`` and ``(NAME := ref)`` with a dotted
    ``ref`` that may be a loader or a loader's module
    (``_GRAPH_LOADER_HOSTS``), followed through each other to a fixpoint.
    ``from m import *`` binds nothing a call head can name (its entry is
    ``"*"``), and :func:`imported_names` makes its file doubt. Any other way
    to reach a loader (an argument, ``getattr``, a tuple target, a
    parameter, a re-export) is a blind spot of the contract.
    """
    bindings: dict[str, set[str]] = {}
    assigned: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".")[0]
                bindings.setdefault(local, set()).add(
                    alias.name if alias.asname else local
                )
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                bindings.setdefault(alias.asname or alias.name, set()).add(
                    f"{node.module}.{alias.name}"
                )
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            rendered = "" if node.value is None else render_callee(node.value)
            if rendered:
                assigned.extend(
                    (target.id, rendered)
                    for target in targets
                    if isinstance(target, ast.Name)
                )
    # Each pass adds a loader or a loader's module to some name, a finite set,
    # so the fixpoint ends.
    grew = True
    while grew:
        grew = False
        for local, rendered in assigned:
            for spelling in _spellings(rendered, bindings):
                relevant = spelling in _GRAPH_LOADERS or spelling in _GRAPH_LOADER_HOSTS
                if relevant and spelling not in bindings.get(local, ()):
                    bindings.setdefault(local, set()).add(spelling)
                    grew = True
    return bindings


def imported_names(source: str, package: str) -> set[str] | None:
    """Every dotted name ``source`` imports, by AST: ``import``, ``from``
    (relative ones resolved against ``package``), and loader calls: a call
    whose head may stand for a spelling in ``_GRAPH_LOADERS`` through any
    binding :func:`loader_bindings` finds (:func:`dynamic_import_names`).
    ``None`` when it cannot be parsed, when it holds a wildcard import
    (``from m import *``, absolute or relative: it loads what ``m``'s
    ``__all__`` names, which may be a deeper module, or nothing more when
    ``m`` is not a package), or when a loader call with a constant name
    cannot be resolved exactly: the file may then import anything. A name in
    a string, a comment or a docstring is never an import."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    bindings = loader_bindings(tree)
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if any(alias.name == "*" for alias in node.names):
                return None
            base = resolve_relative(node.module or "", node.level, package)
            if not base:
                continue
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Call):
            spellings = _spellings(render_callee(node.func), bindings)
            callees = {_GRAPH_LOADERS[s] for s in spellings if s in _GRAPH_LOADERS}
            for callee in sorted(callees):
                names = dynamic_import_names(node, callee)
                if names is None:
                    return None
                found.update(names)
    return found


@dataclass(frozen=True)
class ImportGraph:
    """Which tracked ``.py`` files import which (AD-1391 S1c1).

    ``importers`` maps a file to the files that import it, or a module under
    it; ``unreadable`` lists the files that could not be read or parsed, or
    that call ``import_module`` or ``__import__`` with a constant name the
    graph cannot resolve exactly. Each of those may import anything.
    ``ambiguous`` lists the files whose dotted name is ambiguous
    (:func:`import_graph`): no edge targets them, and :func:`select` makes
    every hop doubt while any is listed.
    """

    importers: dict[str, tuple[str, ...]]
    unreadable: tuple[str, ...]
    ambiguous: tuple[str, ...]


def import_graph(files: dict[str, str | None]) -> ImportGraph:
    """An :class:`ImportGraph` from each tracked ``.py`` file's text (``None``
    when unreadable). Pure: :func:`build_import_graph` feeds it the working
    tree. Importing ``a.b.c`` runs ``a`` and ``a.b`` too, so every prefix that
    is a tracked module is an edge.

    A dotted name is ambiguous when two or more tracked files have it, or
    when a proper prefix of it is the name of a tracked file that is not an
    ``__init__.py`` (``plain/child.py`` beside ``plain.py``). The graph does
    not decide what Python loads for such a name: the name is no target,
    and every file that has it is listed in ``ambiguous``, so :func:`select`
    makes every hop doubt while any is listed, whatever other evidence a
    path has. As an importer such a file is read as before, its relative
    imports against its own name; the global doubt covers any edge that
    reading gets wrong."""
    owners: dict[str, list[str]] = {}
    for path in sorted(files):
        name = module_name(path)
        if name is not None:
            owners.setdefault(name, []).append(path)
    regular = {
        name
        for name, paths in owners.items()
        if any(not path.endswith("/__init__.py") for path in paths)
    }
    ambiguous_names = {
        name
        for name, paths in owners.items()
        if len(paths) > 1
        or any(
            ".".join(name.split(".")[:count]) in regular
            for count in range(1, name.count(".") + 1)
        )
    }
    modules = {
        name: paths[0]
        for name, paths in owners.items()
        if name not in ambiguous_names
    }
    ambiguous = tuple(
        sorted(path for name in ambiguous_names for path in owners[name])
    )
    edges: dict[str, set[str]] = {}
    unreadable: list[str] = []
    for path in sorted(files):
        source = files[path]
        name = module_name(path) or ""
        package = name if path.endswith("/__init__.py") else name.rpartition(".")[0]
        names = None if source is None else imported_names(source, package)
        if names is None:
            unreadable.append(path)
            continue
        for dotted in names:
            parts = dotted.split(".")
            for count in range(1, len(parts) + 1):
                target = modules.get(".".join(parts[:count]))
                if target is not None and target != path:
                    edges.setdefault(target, set()).add(path)
    return ImportGraph(
        importers={target: tuple(sorted(found)) for target, found in edges.items()},
        unreadable=tuple(unreadable),
        ambiguous=ambiguous,
    )


def build_import_graph(repo_root: Path) -> ImportGraph | None:
    """The import graph of the working tree's tracked ``.py`` files, or
    ``None`` when git cannot list them. Reads every tracked ``.py`` file, so
    :func:`select` builds it only when a change needs a hop."""
    tracked = tracked_files(repo_root)
    if tracked is None:
        return None
    files: dict[str, str | None] = {}
    for name in tracked:
        if not name.endswith(".py"):
            continue
        target = repo_root / name
        if not target.is_file():
            continue  # deleted in the working tree: it imports nothing there
        try:
            files[name] = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            files[name] = None
    return import_graph(files)


def importer_nodes(
    path: str,
    graph: ImportGraph,
    *,
    measured: set[str],
    files_to_contexts: dict[str, tuple[str, ...]],
    context_index: dict[str, tuple[str, ...]],
    nodes_by_file: dict[str, tuple[str, ...]],
) -> tuple[set[str], tuple[str, ...]]:
    """The nodes one hop of importers of ``path`` selects, and the importers
    that cannot be related to tests.

    A test file selects its own nodes; a ``conftest.py`` every node under its
    directory; a module the map measures its map contexts. A ``tests/``
    helper is followed to the files that import it. A helper from which no
    importer other than a helper can be reached through helpers (nothing
    imports it, or only helpers that lead nowhere, as in a closed import
    cycle) cannot be related: it may be run by path. Any other importer (a
    script, a module the map does not measure) cannot be related.
    """
    nodes: set[str] = set()
    unrelated: set[str] = set()
    helpers: dict[str, tuple[str, ...]] = {}
    seen = {path}
    pending = list(graph.importers.get(path, ()))
    while pending:
        importer = pending.pop()
        if importer in seen:
            continue
        seen.add(importer)
        if is_test_file(importer):
            nodes.update(nodes_by_file.get(importer, ()))
        elif importer.rsplit("/", 1)[-1] == "conftest.py":
            folder = importer.rpartition("/")[0]
            prefix = f"{folder}/" if folder else ""
            for name, found in nodes_by_file.items():
                if name.startswith(prefix):
                    nodes.update(found)
        elif importer.startswith("tests/"):
            helpers[importer] = graph.importers.get(importer, ())
            pending.extend(helpers[importer])
        elif importer in measured:
            for context in files_to_contexts.get(importer, ()):
                nodes.update(context_index.get(context, ()))
        else:
            unrelated.add(importer)
    # A helper leads somewhere when one of its importers is not a helper, or
    # is a helper that leads somewhere; the rest may only be run by path.
    leading: set[str] = set()
    grew = True
    while grew:
        grew = False
        for helper, ups in helpers.items():
            if helper not in leading and any(
                up in leading or up not in helpers for up in ups
            ):
                leading.add(helper)
                grew = True
    unrelated.update(set(helpers) - leading)
    return nodes, tuple(sorted(unrelated))


def drift_test_files(repo_root: Path, map_base: str) -> tuple[tuple[str, ...], str]:
    """Test files changed between the map's base and the working tree (the
    drift set), and an error. An error is doubt, never "no drift"."""
    completed = _git(repo_root, "diff", "--name-only", "--no-renames", "-z", map_base)
    if completed is None or completed.returncode != 0:
        detail = "git is unavailable" if completed is None else completed.stderr.strip()
        return (), f"git diff {map_base} failed: {detail or 'unknown error'}"
    names = {
        name.replace("\\", "/")
        for name in (completed.stdout or "").split("\0")
        if name
    }
    return tuple(sorted(name for name in names if is_test_file(name))), ""


def context_owner(context: str, test_files: Iterable[str]) -> str | None:
    """The one file of ``test_files`` whose dotted name (as
    :func:`context_for_node` writes it) prefixes ``context``, or ``None`` when
    none does or several do: ``tests/test_a.py`` and ``tests/test_a.b.py``
    both prefix ``tests.test_a.b.test_x``, so its owner is unknown."""
    owners = [
        name
        for name in test_files
        if context.startswith(f"{name[: -len('.py')].replace('/', '.')}.")
    ]
    return owners[0] if len(owners) == 1 else None


# ---------------------------------------------------------------------------
# Seam manifest input
# ---------------------------------------------------------------------------


def seam_crossing_tests(seams_dir: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Every non-null ``crossing_test`` node ID, plus any read errors.

    On this tree the input is empty by design -- all 8 ``crossing_test`` values
    in ``docs/development/seams/p0-manifest.yaml`` are ``null`` because
    AD-1270b slice 3 has not shipped. A rule whose input is empty looks
    identical to a rule that works, so the union path is proven against a
    fixture manifest carrying non-null values, not against the live one.
    """
    if not seams_dir.is_dir():
        return (), (f"{seams_dir.as_posix()}: seams directory does not exist",)
    found: set[str] = set()
    errors: list[str] = []
    for path in sorted(seams_dir.glob("*.yaml")):
        try:
            document = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            errors.append(f"{path.name}: unreadable seam manifest: {exc}")
            continue
        if not isinstance(document, dict):
            errors.append(f"{path.name}: seam manifest is not a mapping")
            continue
        entries = document.get("seams")
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            crossing = entry.get("crossing_test")
            if isinstance(crossing, str) and crossing.strip():
                found.add(crossing.strip())
            elif crossing is not None and not isinstance(crossing, str):
                errors.append(
                    f"{path.name}: crossing_test is not a string: {crossing!r}"
                )
    return tuple(sorted(found)), tuple(errors)


# ---------------------------------------------------------------------------
# The per-test map
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TestMap:
    """A captured coverage map, bound to the tree identity it was captured on."""

    schema_version: int
    selector_version: str
    map_version: str
    base_commit: str
    base_tree: str
    contexts: dict[str, tuple[str, ...]]
    measured_files: tuple[str, ...]
    uncontexted_tests: tuple[str, ...]
    #: AD-1391 S1b (#1968): data path -> the test files that opened it during
    #: the capture. ``None`` means no open-tracking evidence, so no path can be
    #: neutral. S2b's audit hook fills it; ``MAP_VERSION`` became ``"2"`` with
    #: that capture (S2b D8), and a map of another version fires ``map-schema``.
    data_readers: dict[str, tuple[str, ...]] | None = None
    #: AD-1391 S2a: true only when that open tracking also covered every Python
    #: child process of the capture (map key ``data_readers_cover_children``,
    #: JSON ``true`` exactly, beside readable ``data_readers``). Then a path that
    #: only non-test code names, and no test opened, is neutral instead of
    #: ``data-read-by-code``. S2b's capture sets it.
    data_readers_cover_children: bool = False
    #: AD-1391 S2b: data paths the capture saw opened outside any test's setup
    #: or call (map key ``data_doubt``); rule 3 sends each to ``data-unmapped``.
    data_doubt: tuple[str, ...] = ()

    def files_to_contexts(self) -> dict[str, tuple[str, ...]]:
        reverse: dict[str, list[str]] = {}
        for context, files in self.contexts.items():
            for name in files:
                reverse.setdefault(name, []).append(context)
        return {name: tuple(sorted(found)) for name, found in reverse.items()}


def load_map(path: Path) -> tuple[TestMap | None, list[str]]:
    """Parse a map file. Any failure is a ``map-missing`` input, never a crash."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        return None, [f"{path.as_posix()}: unreadable test map: {exc}"]
    return parse_map(data, path)


def parse_map(data: bytes, path: Path) -> tuple[TestMap | None, list[str]]:
    """Parse a map's bytes, read from ``path`` (named in the messages).

    AD-1391 S2b P-22a (D21): a caller that has checked the bytes against a
    digest parses those same bytes, never the file again. Any failure, bytes
    that are not UTF-8 included, is a ``map-missing`` input, never a crash."""
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, [f"{path.as_posix()}: unreadable test map: {exc}"]
    if not isinstance(payload, dict):
        return None, [f"{path.as_posix()}: test map is not a JSON object"]
    contexts_raw = payload.get("contexts")
    if not isinstance(contexts_raw, dict):
        return None, [f"{path.as_posix()}: test map has no contexts mapping"]
    contexts = {
        str(context): tuple(
            sorted(str(name).replace("\\", "/") for name in files)
        )
        for context, files in contexts_raw.items()
        if isinstance(files, list)
    }
    measured = payload.get("measured_files")
    uncontexted = payload.get("uncontexted_tests")
    # AD-1391 S1b: optional open-tracking evidence. Anything but a mapping of
    # lists reads as absent (``None``): without evidence no path is neutral,
    # though a path a test names is still selected.
    readers_raw = payload.get("data_readers")
    data_readers: dict[str, tuple[str, ...]] | None = None
    if isinstance(readers_raw, dict) and all(
        isinstance(files, list) for files in readers_raw.values()
    ):
        data_readers = {
            str(name).replace("\\", "/"): tuple(
                sorted(str(found).replace("\\", "/") for found in files)
            )
            for name, files in readers_raw.items()
        }
    # AD-1391 S2b: doubt is a list of strings or absent (none). Anything else
    # voids the open-tracking evidence, so no path can be neutral.
    doubt_raw = payload.get("data_doubt", [])
    data_doubt: tuple[str, ...] = ()
    if isinstance(doubt_raw, list) and all(isinstance(name, str) for name in doubt_raw):
        data_doubt = tuple(sorted(name.replace("\\", "/") for name in doubt_raw))
    else:
        data_readers = None
    # AD-1391 S2a: the coverage flag counts only as JSON ``true`` beside
    # readable evidence; anything else is no coverage.
    cover_children = (
        data_readers is not None
        and payload.get("data_readers_cover_children") is True
    )
    return (
        TestMap(
            schema_version=payload.get("schema_version"),
            selector_version=str(payload.get("selector_version", "")),
            map_version=str(payload.get("map_version", "")),
            base_commit=str(payload.get("base_commit", "")),
            base_tree=str(payload.get("base_tree", "")),
            contexts=contexts,
            measured_files=tuple(
                sorted(str(name).replace("\\", "/") for name in measured)
            )
            if isinstance(measured, list)
            else (),
            uncontexted_tests=tuple(sorted(str(node) for node in uncontexted))
            if isinstance(uncontexted, list)
            else (),
            data_readers=data_readers,
            data_readers_cover_children=cover_children,
            data_doubt=data_doubt,
        ),
        [],
    )


def validate_map(
    test_map: TestMap, repo_root: Path, descendant: str = "HEAD"
) -> list[tuple[str, str]]:
    """Rule/detail pairs for every way ``test_map`` cannot be related to HEAD.

    ``descendant`` is the commit the map's base must be an ancestor of.
    ``select`` passes the change's merge base (AD-1391 S1a): a map captured
    after it describes code the change does not have.

    A difference between ``base_tree`` and the current tree is **not** staleness
    -- it is the normal case and exactly what the selector is for. Staleness
    means the map cannot be *related* to this tree at all.
    """
    problems: list[tuple[str, str]] = []
    if (
        test_map.schema_version != SCHEMA_VERSION
        or test_map.selector_version != SELECTOR_VERSION
        or test_map.map_version != MAP_VERSION
    ):
        problems.append(
            (
                "map-schema",
                "map header drift: "
                f"schema={test_map.schema_version!r} (want {SCHEMA_VERSION!r}), "
                f"selector={test_map.selector_version!r} (want {SELECTOR_VERSION!r}), "
                f"map={test_map.map_version!r} (want {MAP_VERSION!r})",
            )
        )
    base = test_map.base_commit
    if not base:
        problems.append(("map-base-unknown", "map declares no base_commit"))
        return problems

    exists = _git(repo_root, "cat-file", "-e", f"{base}^{{commit}}")
    if exists is None or exists.returncode != 0:
        problems.append(
            ("map-base-unknown", f"base commit {base} is not present in this repository")
        )
        return problems

    ancestor = _git(repo_root, "merge-base", "--is-ancestor", base, descendant)
    if ancestor is None or ancestor.returncode != 0:
        problems.append(
            (
                "map-not-ancestor",
                f"base commit {base} is not an ancestor of {descendant} "
                "(rebased or unrelated history, or a map newer than the "
                "change's merge base)",
            )
        )

    declared = _git_text(repo_root, "rev-parse", f"{base}^{{tree}}")
    if declared is None:
        problems.append(
            ("map-tree-mismatch", f"could not resolve the tree of base commit {base}")
        )
    elif declared != test_map.base_tree:
        problems.append(
            (
                "map-tree-mismatch",
                f"base commit {base} has tree {declared}, map declares "
                f"{test_map.base_tree or '<empty>'}",
            )
        )
    return problems


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SelectionResult:
    verdict: str
    reasons: tuple[str, ...]
    details: tuple[str, ...]
    nodes: tuple[str, ...]
    full_nodes: tuple[str, ...]
    changed: tuple[ChangeEntry, ...] = ()
    #: The map's base commit (empty without a map).
    base_commit: str = ""
    #: The commit the change set was measured from: ``--base``, or the merge
    #: base of HEAD and the base ref (AD-1391 S1a). Empty when unknown.
    diff_base: str = ""

    @property
    def changed_paths(self) -> tuple[str, ...]:
        return changed_paths(self.changed)

    def to_report(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "selector_version": SELECTOR_VERSION,
            "map_version": MAP_VERSION,
            "verdict": self.verdict,
            "reasons": list(self.reasons),
            "details": list(self.details),
            "base_commit": self.base_commit,
            "diff_base": self.diff_base,
            "changed_path_count": len(self.changed_paths),
            "changed_paths": list(self.changed_paths),
            "selected": {
                "node_count": len(self.nodes),
                "nodes_sha256": node_digest(self.nodes),
            },
            "full": {
                "node_count": len(self.full_nodes),
                "nodes_sha256": node_digest(self.full_nodes),
            },
        }


def load_collection(path: Path) -> tuple[tuple[str, ...], list[str]]:
    """Collected node IDs from a shipped gate collection artifact."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return (), [f"{path.as_posix()}: unreadable collection artifact: {exc}"]
    if isinstance(payload, dict) and "selection" in payload:
        # AD-1391 S3b (#1968): a selected gate's artefact lists only its selection, never the full node set.
        return (), [f"{path.as_posix()}: a selected gate's collection artifact is not the full node set"]
    nodes = payload.get("collected_nodeids") if isinstance(payload, dict) else None
    if not isinstance(nodes, list) or not all(isinstance(node, str) for node in nodes):
        return (), [f"{path.as_posix()}: collection artifact has no collected_nodeids"]
    return tuple(sorted(nodes)), []


def latest_artifact(directory: Path, suffix: str) -> Path | None:
    """Newest artifact by name. Names are timestamp-prefixed, so name order is
    time order and the choice is deterministic without stat calls."""
    if not directory.is_dir():
        return None
    candidates = sorted(directory.glob(f"*{suffix}"))
    return candidates[-1] if candidates else None


def resolve_diff_base(
    repo_root: Path, *, base: str | None, base_ref: str
) -> tuple[str | None, str]:
    """The commit a change is measured from, or ``None`` and why.

    ``base`` is an explicit override (``--base``). Otherwise the change's own
    diff starts at ``git merge-base HEAD <base_ref>``. Never the map's base:
    every merge to ``base_ref`` since the capture would land in every later
    change set, so path rules fired on other people's merges all day.
    """
    if base:
        return base, ""
    found = _git_text(repo_root, "merge-base", "HEAD", base_ref)
    if found:
        return found, ""
    return None, f"git merge-base HEAD {base_ref} found no common commit"


def stale_map_paths(
    repo_root: Path, map_base: str, diff_base: str
) -> tuple[list[tuple[str, str]], str]:
    """Always-full or selector paths changed between the map's base and the diff base.

    The change set no longer includes merges since the capture, so such a merge
    must still invalidate the map. ``--no-renames`` lists both sides of a
    rename. Returns ``(path, pattern)`` pairs and an error; an error is doubt,
    never "nothing changed".
    """
    completed = _git(
        repo_root, "diff", "--name-only", "--no-renames", "-z", map_base, diff_base
    )
    if completed is None or completed.returncode != 0:
        detail = "git is unavailable" if completed is None else completed.stderr.strip()
        return [], (
            f"git diff {map_base} {diff_base} failed: {detail or 'unknown error'}"
        )
    found: list[tuple[str, str]] = []
    for name in sorted(item for item in (completed.stdout or "").split("\0") if item):
        path = name.replace("\\", "/")
        pattern = matches_any(path, BLAST_RADIUS_PATTERNS) or matches_any(
            path, SELECTOR_SELF_PATTERNS
        )
        if pattern is not None:
            found.append((path, pattern))
    return found, ""


def present_at(repo_root: Path, commit: str, path: str) -> bool:
    """Whether ``path`` is in ``commit`` (AD-1391 S2a-C3). Any failure reads as
    absent, so the map's open tracking cannot clear the path."""
    completed = _git(repo_root, "cat-file", "-e", f"{commit}:{path}")
    return completed is not None and completed.returncode == 0


def select(
    *,
    repo_root: Path,
    test_map: TestMap | None,
    map_errors: Sequence[str],
    full_nodes: Sequence[str],
    seams_dir: Path,
    base: str | None = None,
    base_ref: str = DEFAULT_BASE_REF,
) -> SelectionResult:
    """Select tests for the current tree, accumulating every fail-broad reason.

    The change set is the working tree against :func:`resolve_diff_base`: the
    change's own diff (AD-1391 S1a). ``base`` overrides it with a commit.
    """
    reasons: set[str] = set()
    details: list[str] = []
    full = tuple(sorted(full_nodes))

    if test_map is None:
        reasons.add("map-missing")
        details.extend(map_errors or ["no usable test map"])
        return SelectionResult(
            verdict="fail-broad",
            reasons=tuple(sorted(reasons)),
            details=tuple(details),
            nodes=full,
            full_nodes=full,
            diff_base=base or "",
        )

    diff_base, base_error = resolve_diff_base(repo_root, base=base, base_ref=base_ref)
    if diff_base is None:
        # No merge base means no change set. It never falls back to the map's
        # base: that is the accumulating diff this rule replaced.
        reasons.add("merge-base-unknown")
        details.append(f"merge-base-unknown: {base_error}")

    for rule, detail in validate_map(
        test_map, repo_root, descendant=diff_base or "HEAD"
    ):
        reasons.add(rule)
        details.append(f"{rule}: {detail}")

    if diff_base is not None and "map-base-unknown" not in reasons:
        stale, stale_error = stale_map_paths(
            repo_root, test_map.base_commit, diff_base
        )
        if stale_error:
            reasons.add("map-stale")
            details.append(f"map-stale: {stale_error}")
        for path, pattern in stale:
            reasons.add("map-stale")
            details.append(
                f"map-stale: {path} changed between the map's base "
                f"{test_map.base_commit} and the diff base {diff_base}; "
                f"it matches {pattern}"
            )

    entries: tuple[ChangeEntry, ...] = ()
    if diff_base is not None:
        entries, diff_errors = changed_entries(repo_root, diff_base)
        if diff_errors:
            # An empty measurement must not read as "nothing changed".
            reasons.update({"change-deleted", "change-renamed"})
            details.extend(diff_errors)

    for entry in entries:
        for rule, detail in change_findings(entry):
            reasons.add(rule)
            details.append(f"{rule}: {detail}")

    paths = changed_paths(entries)
    for path in paths:
        pattern = matches_any(path, BLAST_RADIUS_PATTERNS)
        if pattern is not None:
            reasons.add("blast-radius")
            details.append(f"blast-radius: {path} matches {pattern}")
        self_pattern = matches_any(path, SELECTOR_SELF_PATTERNS)
        if self_pattern is not None:
            reasons.add("selector-self-change")
            details.append(f"selector-self-change: {path} matches {self_pattern}")

    measured = set(test_map.measured_files)
    # Broader than the program's literal wording ("a changed src/probos/**.py
    # module absent from the measured set"), deliberately. Coverage measures
    # executed lines, not files opened, so a changed `.yaml` or `.md` that 101
    # of this repository's test files read is invisible to every context -- and
    # the observable result would be a "selected" verdict with zero nodes, the
    # worst shape this tool can emit. A changed path is relatable only when the
    # map measures it, or when it is a test file whose own nodes are selectable.
    for path in paths:
        if not path.endswith(".py"):
            # AD-1391 S1b: rule 3 below relates a non-.py path, or fails broad
            # with ``data-read-by-code`` or ``data-unmapped``.
            continue
        if path in measured:
            continue
        if path.startswith(("tests/", _MEASURED_SOURCE_PREFIX)):
            # AD-1391 S1c1: a test-side file, or a module the map does not
            # measure (added, or run by no test at the capture), is related by
            # one hop of importers below; with none it resolves to zero tests
            # and the invariant fails the run broad.
            continue
        reasons.add("unknown-module")
        details.append(
            f"unknown-module: {path} cannot be related to any test by the map"
        )

    for entry in entries:
        if entry.status == "D" or not entry.path.endswith(".py"):
            continue
        source_path = repo_root / entry.path
        try:
            source = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings = code_findings(entry.path, None, str(exc))
        else:
            findings = code_findings(entry.path, source)
        for rule, detail in findings:
            reasons.add(rule)
            details.append(f"{rule}: {detail}")

    # AD-1391 S1b, rules 3 and 4: a changed non-.py path is related to tests by
    # the test files that open it (the map's open-tracking evidence) or name it.
    data_evidence: dict[str, tuple[str, ...]] = {}
    neutral: set[str] = set()
    pending = data_paths(paths)
    if pending:
        names = build_name_index(repo_root)
        for path in pending:
            disposition = classify_data_path(
                path,
                names,
                test_map.data_readers,
                children_covered=test_map.data_readers_cover_children,
                doubted=path in test_map.data_doubt,
                at_base=test_map.data_readers is None
                or present_at(repo_root, test_map.base_commit, path),
            )
            if disposition.rule:
                reasons.add(disposition.rule)
                details.append(f"{disposition.rule}: {disposition.detail}")
            elif disposition.neutral:
                neutral.add(path)
                details.append(f"neutral: {disposition.detail}")
            else:
                data_evidence[path] = disposition.evidence

    context_index = build_context_index(full)
    grouped: dict[str, list[str]] = {}
    for node in full:
        grouped.setdefault(node.split("::", 1)[0], []).append(node)
    files_nodes = {name: tuple(found) for name, found in grouped.items()}

    # AD-1391 S1c1: the drift set. A test file changed since the map's base has
    # nodes the map cannot know and contexts that may no longer resolve: its
    # nodes are always selected, and a context it alone owns is not evidence.
    drift: tuple[str, ...] = ()
    if "map-base-unknown" not in reasons:
        drift, drift_error = drift_test_files(repo_root, test_map.base_commit)
        if drift_error:
            reasons.add("map-stale")
            details.append(f"map-stale: {drift_error}")
        elif len(drift) > DRIFT_LIMIT:
            reasons.add("map-stale")
            details.append(
                f"map-stale: {len(drift)} test files changed since the map's base "
                f"{test_map.base_commit}, more than {DRIFT_LIMIT}; first={drift[0]}"
            )
    drift_set = set(drift)
    owners = sorted(set(files_nodes) | drift_set)
    drift_nodes = {node for name in drift for node in files_nodes.get(name, ())}

    resolved: set[str] = set()
    unresolvable: list[str] = []
    for context in sorted(test_map.contexts):
        nodes = context_index.get(context)
        if not nodes:
            if context_owner(context, owners) not in drift_set:
                unresolvable.append(context)
        else:
            resolved.update(nodes)
    known_uncontexted = set(test_map.uncontexted_tests)
    unaccounted = sorted(set(full) - resolved - known_uncontexted - drift_nodes)
    if unresolvable:
        reasons.add("uncontexted-test")
        details.append(
            "uncontexted-test: "
            f"{len(unresolvable)} map context(s) resolve to no collected node, "
            f"first={unresolvable[0]}"
        )
    if unaccounted:
        reasons.add("uncontexted-test")
        details.append(
            "uncontexted-test: "
            f"{len(unaccounted)} collected node(s) are in neither the resolved set "
            f"nor the map's uncontexted census, first={unaccounted[0]}"
        )

    crossing, seam_errors = seam_crossing_tests(seams_dir)
    if seam_errors:
        # Unreadable crossing tests are tests the selector cannot enumerate,
        # which is the same failure the rule already covers in two directions.
        reasons.add("uncontexted-test")
        details.extend(
            f"uncontexted-test: seam manifest: {problem}" for problem in seam_errors
        )

    # AD-1391 S1c1: one hop of importers. Every added or modified test-side
    # file and src/probos module hops: the map measures src/probos only, and
    # code that runs at import time, which may call any function, is recorded
    # under no test context.
    files_to_contexts = test_map.files_to_contexts()
    hopping = [
        entry.path
        for entry in entries
        if entry.status in {"A", "M"}
        and entry.path.endswith(".py")
        and entry.path.startswith(("tests/", _MEASURED_SOURCE_PREFIX))
    ]
    hop_nodes: dict[str, set[str]] = {}
    if hopping:
        graph = build_import_graph(repo_root)
        if graph is None:
            reasons.add("unknown-module")
            details.append(
                "unknown-module: git could not list the tracked files, so the "
                f"importers of {hopping[0]} are unknown"
            )
        elif graph.unreadable:
            reasons.add("unknown-module")
            details.append(
                f"unknown-module: {len(graph.unreadable)} tracked .py file(s) "
                f"cannot be read, parsed or resolved and may import {hopping[0]}, "
                f"first={graph.unreadable[0]}"
            )
        elif graph.ambiguous:
            # A name the graph does not place leaves no hop vouched for: doubt,
            # whatever contexts a changed path has (round 4, R4-F1).
            reasons.add("unknown-module")
            details.append(
                f"unknown-module: {len(graph.ambiguous)} tracked .py file(s) "
                "have an ambiguous dotted name (two files share it, or a proper "
                "prefix of it names a file that is not an __init__.py), so every "
                f"hop is doubt, including {hopping[0]}, first={graph.ambiguous[0]}"
            )
        else:
            for path in hopping:
                found, unrelatable = importer_nodes(
                    path,
                    graph,
                    measured=measured,
                    files_to_contexts=files_to_contexts,
                    context_index=context_index,
                    nodes_by_file=files_nodes,
                )
                hop_nodes[path] = found
                if unrelatable:
                    reasons.add("unknown-module")
                    details.append(
                        f"unknown-module: {path} needs one hop of importers, and "
                        f"{len(unrelatable)} cannot be related to tests, "
                        f"first={unrelatable[0]}"
                    )

    if reasons:
        return SelectionResult(
            verdict="fail-broad",
            reasons=tuple(sorted(reasons)),
            details=tuple(details),
            nodes=full,
            full_nodes=full,
            changed=entries,
            base_commit=test_map.base_commit,
            diff_base=diff_base or "",
        )

    full_set = set(full)
    selected: set[str] = set(known_uncontexted & full_set)
    selected.update(node for node in crossing if node in full_set)
    # AD-1391 S1c1: the drift set and the smoke set join every selected run.
    # Neither counts as evidence for a changed path (the invariant below).
    selected.update(drift_nodes)
    for name in SMOKE_TEST_FILES:
        selected.update(files_nodes.get(name, ()))
    unrelated: list[str] = []
    for path in paths:
        if path in neutral:
            # The one neutral disposition (AD-1391 S1b): open-tracking evidence
            # shows nothing opens it and no tracked .py file names it. It is in
            # ``details`` already, never silent.
            continue
        found: set[str] = set()
        for context in files_to_contexts.get(path, ()):
            found.update(context_index.get(context, ()))
        if path.endswith(".py"):
            found.update(files_nodes.get(path, ()))
            found.update(hop_nodes.get(path, ()))
        else:
            readers = set(data_evidence.get(path, ()))
            found.update(node for node in full if node.split("::", 1)[0] in readers)
        if not found:
            unrelated.append(path)
        selected.update(found)

    if unrelated:
        # AD-1391's invariant: no changed path reads as neutral without
        # evidence. A path that resolves to no test is not a fast run; it is a
        # selector deciding that this path needs no evidence -- even when other
        # paths of the same change select something. A measured module whose
        # changed code runs only at import time has no context at all.
        return SelectionResult(
            verdict="fail-broad",
            reasons=("unknown-module",),
            details=(
                *details,
                *(
                    f"unknown-module: {path} resolved to zero tests; a changed "
                    "path with no evidence is fail-broad, never neutral"
                    for path in unrelated
                ),
            ),
            nodes=full,
            full_nodes=full,
            changed=entries,
            base_commit=test_map.base_commit,
            diff_base=diff_base or "",
        )

    return SelectionResult(
        verdict="selected",
        reasons=(),
        details=tuple(details),
        nodes=tuple(sorted(selected)),
        full_nodes=full,
        changed=entries,
        base_commit=test_map.base_commit,
        diff_base=diff_base or "",
    )


# ---------------------------------------------------------------------------
# Map capture (out of band; never on the gate path)
# ---------------------------------------------------------------------------


#: AD-1391 S2b: the two files the capture copies into its scratch directory,
#: and the module names they take there (``sitecustomize`` imports the hook by
#: the first; ``-p`` names the plugin by the second).
_CAPTURE_AUDIT_SOURCE = Path(__file__).resolve().with_name("_capture_audit.py")
_CAPTURE_PLUGIN_SOURCE = Path(__file__).resolve().with_name("_capture_pytest_plugin.py")
CAPTURE_AUDIT_MODULE = "_probos_capture_audit"
CAPTURE_PLUGIN_MODULE = "_probos_capture_plugin"
#: AD-1391 S2b: environment a capture never passes on: hidden pytest options,
#: an outer pytest's or xdist's identity, and coverage's own child measurement.
_CAPTURE_DROPPED_VARIABLES = frozenset(
    {"PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_CURRENT_TEST", "COVERAGE_PROCESS_START"}
)
_CAPTURE_DROPPED_PREFIXES = ("PYTEST_XDIST_", "COV_CORE_")


def _load_sibling(name: str, filename: str) -> ModuleType:
    """A script beside this one, loaded by path under ``name`` (as
    :func:`_load_gate_timing` does), reused when already loaded from there."""
    path = Path(__file__).resolve().with_name(filename)
    cached = sys.modules.get(name)
    cached_file = getattr(cached, "__file__", None)
    if cached is not None and cached_file and Path(cached_file).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"{filename} cannot be loaded: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def capture_audit_module() -> ModuleType:
    """``scripts/_capture_audit.py``, for its variable names. Loading it installs
    nothing: only its ``install()`` does."""
    return _load_sibling("_capture_audit", "_capture_audit.py")


@dataclass(frozen=True)
class CaptureLimits:
    """AD-1391 S2b: the stop rules of one capture. A running pass is judged
    after each wait of up to ``poll_seconds`` for it to exit, so two
    judgements are that wait plus one judgement's own time apart (A7: a
    judgement walks the scratch directory, ``directory_bytes``)."""

    timeout_seconds: float = CAPTURE_TIMEOUT_SECONDS
    max_scratch_bytes: int = CAPTURE_MAX_SCRATCH_BYTES
    max_commit_percent: float = CAPTURE_MAX_COMMIT_PERCENT
    poll_seconds: float = CAPTURE_POLL_SECONDS


@dataclass(frozen=True)
class AuditEvidence:
    """AD-1391 S2b: what the audit hook's records show (:func:`read_audit_records`).

    ``data_readers`` is ``None`` and ``data_doubt`` empty when any record is
    unreadable or reports a hook failure: then there is no open-tracking evidence.
    """

    data_readers: dict[str, tuple[str, ...]] | None
    data_doubt: tuple[str, ...]
    cover_children: bool
    collected: tuple[str, ...]
    deselected: tuple[str, ...]
    census: dict[str, Any]


def head_identity(repo_root: Path) -> tuple[str | None, str | None]:
    """HEAD's commit and tree in ``repo_root``; ``None`` for what git cannot resolve."""
    return (
        _git_text(repo_root, "rev-parse", "HEAD"),
        _git_text(repo_root, "rev-parse", "HEAD^{tree}"),
    )


def gate_lock_path(repo_root: Path) -> Path | None:
    """The wrapper's gate lock, ``<git common dir>/probos-test-gate.lock``, or
    ``None`` when git cannot name the common directory."""
    raw = _git_text(repo_root, "rev-parse", "--git-common-dir")
    if not raw:
        return None
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root / path
    return path.resolve() / GATE_LOCK_NAME


def commit_charge_percent() -> float | None:
    """The host's commit charge as a percent of its commit limit, or ``None``
    off Windows or when Windows does not answer (``GetPerformanceInfo``)."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    class _PerformanceInformation(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("CommitTotal", ctypes.c_size_t),
            ("CommitLimit", ctypes.c_size_t),
            ("CommitPeak", ctypes.c_size_t),
            ("PhysicalTotal", ctypes.c_size_t),
            ("PhysicalAvailable", ctypes.c_size_t),
            ("SystemCache", ctypes.c_size_t),
            ("KernelTotal", ctypes.c_size_t),
            ("KernelPaged", ctypes.c_size_t),
            ("KernelNonpaged", ctypes.c_size_t),
            ("PageSize", ctypes.c_size_t),
            ("HandleCount", wintypes.DWORD),
            ("ProcessCount", wintypes.DWORD),
            ("ThreadCount", wintypes.DWORD),
        ]

    info = _PerformanceInformation()
    info.cb = ctypes.sizeof(info)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(info), info.cb):
        return None
    if not info.CommitLimit:
        return None
    return 100.0 * info.CommitTotal / info.CommitLimit


def capture_workers(charge: float | None) -> int | None:
    """Workers for pass 1 at commit charge ``charge``; ``None`` refuses."""
    if charge is None:
        return None
    for bound, workers in CAPTURE_WORKERS_BY_CHARGE:
        if charge <= bound:
            return workers
    return None


#: AD-1391 S2b P-21a, A7: the scratch walk calls its check once whenever its
#: count of directory entries (files and directories alike) has reached the
#: next multiple of this, so at most this many files are measured between two
#: calls. The work it cannot interrupt between them (each directory's listing
#: and the metadata reads on its subdirectories) is bounded in the docstring
#: of ``directory_bytes``.
SCRATCH_WALK_CHECK_ENTRIES = 1_000


def directory_bytes(path: Path, check: Callable[[], str] | None = None) -> tuple[int, str]:
    """The bytes of every file under ``path`` and ``""``; or, when ``check``
    returns a reason during the walk, the bytes counted so far and that reason.

    AD-1391 S2b P-21a, P-25a: ``os.walk`` top down, without following links,
    so a directory that cannot be listed, at its start or part-way, is skipped
    as ``os.walk`` skips it. Each file's size is read fresh with ``os.lstat``:
    a file removed during the walk is skipped (it no longer takes space), and a
    link to a file is counted as itself. Junctions are pruned, because
    ``os.walk`` descends them on 3.12 (its no-follow test is
    ``os.path.islink``, which a junction fails): a link or a junction to a
    directory is neither followed nor counted. ``check`` is called once
    whenever the count of entries (file names and directory names alike) has
    reached the next multiple of ``SCRATCH_WALK_CHECK_ENTRIES`` (one call,
    however many multiples the count passed): after a directory's
    subdirectory names are counted, and in the loop over its files, before
    each file is measured.

    The bound (A7; CPython 3.12 ``Lib/os.py:346-432``). Between two calls the
    walk measures at most ``SCRATCH_WALK_CHECK_ENTRIES`` files and counts at
    most ``SCRATCH_WALK_CHECK_ENTRIES`` entries plus the subdirectory names of
    one directory (the one whose count makes the second call). Besides those
    it does work no call can interrupt, because ``os.walk`` does it between
    two of its yields, or the prune does it before the call: ``os.walk``
    lists each directory whole before it yields it (one ``DirEntry.is_dir()``
    per entry, which follows a link); the prune tests each subdirectory name
    for a junction (``os.path.isjunction``: one ``os.lstat`` on Windows);
    when it resumes after a directory, ``os.walk`` tests each subdirectory
    the prune kept for a link (``os.path.islink``) before it lists the next
    directory, so the link tests of the directory being walked at a call
    come after that call; and it skips a directory it cannot list after one
    attempt (the open, or the listing up to its error) and goes straight on
    to the next. So the work between two calls grows with the widths of the
    directories reached and with the number of pending directories that
    cannot be listed, not only with the count.

    Cost: the fresh ``lstat`` takes about 1.8 s per 30,000 files on this host
    (measured 2026-12-02 on one directory of 30,000 files; the listing's
    cached sizes took about 0.03 s but counted a removed file)."""
    every = SCRATCH_WALK_CHECK_ENTRIES
    total = 0
    entries = 0
    due = every
    for root, directories, files in os.walk(path, followlinks=False):
        entries += len(directories)
        directories[:] = [
            name for name in directories if not os.path.isjunction(os.path.join(root, name))
        ]
        if check is not None and entries >= due:
            due = (entries // every + 1) * every
            reason = check()
            if reason:
                return total, reason
        for name in files:
            entries += 1
            if check is not None and entries >= due:
                due = (entries // every + 1) * every
                reason = check()
                if reason:
                    return total, reason
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                continue
    return total, ""


def write_capture_hook(directory: Path) -> None:
    """The scratch directory every captured Python process finds first on
    ``PYTHONPATH``: ``sitecustomize.py`` and copies of the hook and the plugin."""
    audit = capture_audit_module()
    directory.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_CAPTURE_AUDIT_SOURCE, directory / f"{CAPTURE_AUDIT_MODULE}.py")
    shutil.copyfile(_CAPTURE_PLUGIN_SOURCE, directory / f"{CAPTURE_PLUGIN_MODULE}.py")
    (directory / "sitecustomize.py").write_text(
        '"""AD-1391 S2b: written by scripts/select_tests.py --capture-map."""\n'
        "import os\n"
        f"if os.environ.get({audit.RECORDS_VARIABLE!r}):\n"
        f"    import {CAPTURE_AUDIT_MODULE}\n"
        f"    {CAPTURE_AUDIT_MODULE}.install()\n",
        encoding="utf-8",
    )


def capture_environment(
    base: Mapping[str, str],
    *,
    hook_dir: Path,
    records: Path,
    repo_root: Path,
    pass_name: str,
) -> dict[str, str]:
    """The environment of one pass's root process.

    An outer capture's records directory and token, when ``base`` holds them,
    are passed on so the inner root reports itself to the outer capture too
    (S2b D6): a test that runs a capture does not read as an unhooked child.

    ``PYTHONPATH`` is the hook directory, then ``<repo_root>/src``, then the
    caller's own entries, as the gate's pytest environment puts the checkout's
    ``src`` on it (``run_test_gate._pytest_subprocess_env``): the passes import
    the checkout they measure, not the one the shared venv's editable install
    names (S2b D13).
    """
    audit = capture_audit_module()
    environment = {
        name: value
        for name, value in base.items()
        if name not in _CAPTURE_DROPPED_VARIABLES
        and not name.startswith(_CAPTURE_DROPPED_PREFIXES)
    }
    try:
        outers = json.loads(base.get(audit.OUTER_VARIABLE, "") or "[]")
    except json.JSONDecodeError:
        outers = []
    if not isinstance(outers, list):
        outers = []
    outer_records = base.get(audit.RECORDS_VARIABLE, "")
    outer_token = base.get(audit.TOKEN_VARIABLE, "")
    if outer_records and outer_token:
        outers.append([outer_records, outer_token])
    if outers:
        environment[audit.OUTER_VARIABLE] = json.dumps(outers)
    existing = environment.get("PYTHONPATH", "")
    entries = [str(hook_dir), str((repo_root / "src").resolve())]
    environment["PYTHONPATH"] = os.pathsep.join(entries + ([existing] if existing else []))
    environment[audit.RECORDS_VARIABLE] = str(records)
    environment[audit.ROOT_VARIABLE] = str(repo_root.resolve())
    environment[audit.TOKEN_VARIABLE] = pass_name
    environment.pop(audit.CONTEXT_VARIABLE, None)
    return environment


def console_interpreter(executable: str | Path) -> Path:
    """``python.exe`` beside ``executable`` when its name is ``pythonw.exe`` (any
    case), else ``executable``. BF-1045: a process started under ``pythonw.exe``
    may have no console, and a pass run under it spawns ``pythonw.exe`` wherever
    a test spawns ``sys.executable``. ``nightly_gate.default_python`` applies the
    same rule (a test pins the two together); this module does not load
    ``nightly_gate``."""
    path = Path(executable)
    return path.with_name("python.exe") if path.name.lower() == "pythonw.exe" else path


def capture_command(
    *,
    targets: Sequence[str],
    rc_file: Path,
    workers: int | None,
    marker: str,
    python: Path | str | None = None,
) -> list[str]:
    """One capture pass. ``workers`` ``None`` runs it in one process (pass 2).
    ``-o addopts=`` is mandatory: ``pyproject.toml`` sets ``-n 16``.

    BF-1045: pytest runs under ``python`` as given; ``None`` gives
    :func:`console_interpreter` of ``sys.executable``."""
    interpreter = console_interpreter(sys.executable) if python is None else python
    command = [
        str(interpreter),
        "-m",
        "pytest",
        *targets,
        "-q",
        "-p",
        "no:randomly",
        "-p",
        "no:cacheprovider",
        "-p",
        CAPTURE_PLUGIN_MODULE,
        "-m",
        marker,
        f"--cov={_MEASURED_SOURCE_PREFIX.rstrip('/')}",
        f"--cov-config={rc_file}",
        "--cov-context=test",
        "--cov-report=",
    ]
    command += ["-n", "0"] if workers is None else ["-n", str(workers), "--dist=loadfile"]
    for override in CAPTURE_PYTEST_OVERRIDES:
        command += ["-o", override]
    return command


def end_pass_tree(process: subprocess.Popen[Any], guard: Any | None) -> None:
    """End every process of a pass and reap its root, on every return (S2b P-18c).

    ``guard`` is the gate's ``_ProcessTreeGuard``, built before the root (the
    gate's supervisor) was released to start the pass. On Windows closing it
    closes a Job object that kills every process still in it, the pass's
    descendants included, whether or not the root has already exited. On POSIX
    it signals the supervisor's session (SIGTERM, SIGKILL after 5 s); the
    supervisor ends its child's session on that signal and whenever its child
    exits. ``guard`` ``None`` means the root was never released and started
    nothing, so killing the root is enough."""
    if guard is not None:
        guard.close()
    elif process.poll() is None:
        process.kill()
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=30)


@dataclass
class _Watch:
    """The stop rules of one capture and the peaks they saw."""

    deadline: float
    limits: CaptureLimits
    scratch: Path
    charge: Callable[[], float | None]
    charge_peak: float | None = None
    scratch_peak: int = 0

    def _time_or_charge(self) -> str:
        """The deadline's or the commit charge's reason to stop, or ``""``; the
        charge read is kept as a peak (S2b P-21b)."""
        charge = self.charge()
        if charge is not None:
            self.charge_peak = max(self.charge_peak or 0.0, charge)
        if time.monotonic() >= self.deadline:
            return f"the capture ran past {self.limits.timeout_seconds:.0f} s"
        if charge is not None and charge >= self.limits.max_commit_percent:
            return (
                f"the commit charge reached {charge:.1f}% of the limit, at or over "
                f"{self.limits.max_commit_percent:.1f}%"
            )
        return ""

    def stop_reason(self) -> str:
        # S2b P-18d, P-21b, P-25a, A7: the deadline and the commit charge are
        # judged before the scratch directory is walked and again at each call
        # ``directory_bytes`` makes, so a crossing during a walk is judged
        # within at most ``SCRATCH_WALK_CHECK_ENTRIES`` file measurements plus
        # the listings and metadata reads the walk cannot interrupt (the bound
        # is stated in the docstring of ``directory_bytes``). A walk stopped
        # early still records the bytes it counted, a lower bound, as the peak.
        reason = self._time_or_charge()
        if reason:
            return reason
        size, reason = directory_bytes(self.scratch, self._time_or_charge)
        self.scratch_peak = max(self.scratch_peak, size)
        if reason:
            return reason
        if size > self.limits.max_scratch_bytes:
            return (
                f"the scratch directory holds {size} bytes, over "
                f"{self.limits.max_scratch_bytes}"
            )
        return ""


def run_capture_pass(
    command: Sequence[str],
    *,
    cwd: Path,
    environment: Mapping[str, str],
    log: Path,
    watch: _Watch,
) -> tuple[int | None, str]:
    """Run one pass under the stop rules: its exit code and ``""``, or ``None``
    and the rule that stopped it.

    AD-1391 S2b P-18e: the rules are read before the pass starts, at every poll
    and once more after it exits, so a pass that ends between two polls is
    judged too. The pass runs under the gate's process supervisor
    (``scripts/_gate_process_supervisor.py``), which waits until
    ``run_test_gate._ProcessTreeGuard`` has contained it (on Windows, a Job
    object) before it starts the command, so every process of the pass is
    contained from its start. The supervisor runs on the base interpreter
    (``sys._base_executable``, as ``multiprocessing`` does on Windows), so no
    venv launcher starts a process before the containment, and with ``-I``, so
    the capture's hook does not load in it and it writes no record (its child
    inherits the capture's environment unchanged). Every return, a green one
    included, ends the pass's whole tree (:func:`end_pass_tree`).

    BF-1045: the supervisor runs on :func:`console_interpreter` of the base
    interpreter. On Windows it starts with ``CREATE_NO_WINDOW`` as well as
    ``CREATE_NEW_PROCESS_GROUP``, so it gets a console without a window, and
    the command it starts without creation flags attaches to that console."""
    gate = _load_sibling("_select_tests_run_test_gate", "run_test_gate.py")
    supervisor = Path(__file__).resolve().with_name("_gate_process_supervisor.py")
    interpreter = str(console_interpreter(getattr(sys, "_base_executable", "") or sys.executable))
    extra: dict[str, Any] = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    with log.open("w", encoding="utf-8") as output:
        reason = watch.stop_reason()
        if reason:
            return None, reason
        process = subprocess.Popen(
            [interpreter, "-I", str(supervisor), "--parent-pid", str(os.getpid()), "--", *command],
            cwd=cwd,
            env=dict(environment),
            stdin=subprocess.PIPE,
            stdout=output,
            stderr=subprocess.STDOUT,
            encoding="ascii",
            **extra,
        )
        guard: Any | None = None
        try:
            guard = gate._ProcessTreeGuard(process)
            guard.release()
            while True:
                try:
                    code = process.wait(timeout=watch.limits.poll_seconds)
                except subprocess.TimeoutExpired:
                    reason = watch.stop_reason()
                    if reason:
                        return None, reason
                    continue
                reason = watch.stop_reason()
                return (None, reason) if reason else (code, "")
        finally:
            end_pass_tree(process, guard)


def collected_nodes(records: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Node ids the capture's processes collected, and those deselected and
    never collected (the plugin's ``collected-*.txt``: ``+`` and ``-`` lines)."""
    collected: set[str] = set()
    deselected: set[str] = set()
    for path in sorted(records.glob("collected-*.txt")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("+"):
                collected.add(line[1:])
            elif line.startswith("-"):
                deselected.add(line[1:])
    return tuple(sorted(collected)), tuple(sorted(deselected - collected))


def read_audit_records(
    records: Path, *, passes: Sequence[str], tracked: Iterable[str], windows: bool
) -> AuditEvidence:
    """The open tracking and the child coverage the hook's records show.

    Each ``<token>.jsonl`` is one process. Its first record is ``start``
    (``p``: the token it inherited); a line that is not a record of that
    process, a late ``start`` or an ``error`` record voids the evidence. The
    flag needs Windows, no void, one root per pass, every process's children
    equal to its spawns of programs outside ``NON_PYTHON_PROGRAMS``, and no
    unknown parent (S2a-C1). An open resolves to a tracked data path exactly,
    or on Windows case-insensitively; a case-insensitive name that matches
    several is doubt for each. Reader ``""`` is doubt (S2a-C2).
    """
    starts: dict[str, str] = {}
    expected: dict[str, int] = {}
    programs: dict[str, int] = {}
    opens: list[tuple[str, str]] = []
    problems: list[str] = []
    empty = 0
    for path in sorted(records.glob("*.jsonl")):
        token = path.stem
        try:
            lines = path.read_bytes().decode("ascii").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            problems.append(f"{path.name}: unreadable: {exc}")
            continue
        if not lines:
            # The process died between creating its file and its first write,
            # before its hook was added: it recorded nothing and opened nothing.
            empty += 1
            continue
        for number, line in enumerate(lines, 1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                record = None
            if not isinstance(record, dict) or record.get("t") != token:
                problems.append(f"{path.name}:{number}: not a record of this process")
                continue
            kind = record.get("k")
            if number == 1:
                if kind == "start" and isinstance(record.get("p"), str):
                    starts[token] = record["p"]
                else:
                    problems.append(f"{path.name}:1: the first record is not a start")
            elif kind == "open" and isinstance(record.get("r"), str) and isinstance(
                record.get("f"), str
            ):
                opens.append((record["r"], record["f"]))
            elif kind == "spawn" and isinstance(record.get("prog"), str):
                program = record["prog"]
                programs[program] = programs.get(program, 0) + 1
                if program not in NON_PYTHON_PROGRAMS:
                    expected[token] = expected.get(token, 0) + 1
            elif kind == "error":
                problems.append(f"{path.name}:{number}: the audit hook failed: {record.get('x')!r}")
            else:
                problems.append(f"{path.name}:{number}: an unexpected record")
    children: dict[str, int] = {}
    for parent in starts.values():
        children[parent] = children.get(parent, 0) + 1
    deficits = sorted(t for t in starts if children.get(t, 0) < expected.get(t, 0))
    surpluses = sorted(t for t in starts if children.get(t, 0) > expected.get(t, 0))
    roots = {name: children.get(name, 0) for name in passes}
    orphans = sorted(p for p in children if p not in starts and p not in passes)
    cover = (
        windows
        and not problems
        and all(count == 1 for count in roots.values())
        and not deficits
        and not surpluses
        and not orphans
    )
    data = set(data_paths(tracked))
    folded: dict[str, list[str]] = {}
    if windows:
        for name in data:
            folded.setdefault(name.casefold(), []).append(name)
    readers: dict[str, set[str]] = {}
    doubt: set[str] = set()
    unresolved = ambiguous = 0
    for reader, relative in opens:
        if relative in data:
            names = [relative]
        elif windows:
            names = folded.get(relative.casefold(), [])
        else:
            names = []
        if not names:
            unresolved += 1
            continue
        if len(names) > 1:
            ambiguous += 1
            doubt.update(names)
            continue
        if reader:
            readers.setdefault(names[0], set()).add(reader)
        else:
            doubt.add(names[0])
    collected, deselected = collected_nodes(records)
    void = bool(problems)
    census = {
        "record_files": len(list(records.glob("*.jsonl"))),
        "empty_record_files": empty,
        "starts": len(starts),
        "opens": len(opens),
        "unresolved_opens": unresolved,
        "ambiguous_opens": ambiguous,
        "spawns": sum(programs.values()),
        "programs": dict(sorted(programs.items())),
        "roots": roots,
        "deficit_tokens": len(deficits),
        "surplus_tokens": len(surpluses),
        "orphan_parents": len(orphans),
        "problem_count": len(problems),
        "problems": problems[:20],
        "cover_children": cover,
        "collected": len(collected),
        "deselected_never_run": len(deselected),
    }
    return AuditEvidence(
        data_readers=None
        if void
        else {path: tuple(sorted(found)) for path, found in sorted(readers.items())},
        data_doubt=() if void else tuple(sorted(doubt)),
        cover_children=cover,
        collected=collected,
        deselected=deselected,
        census=census,
    )


def contexts_from_coverage(
    data_file: Path, repo_root: Path
) -> tuple[dict[str, set[str]], set[str]]:
    """A pass's contexts (dotted test names) and its measured ``src/probos`` files.

    Coverage is asked by the file name it recorded; only the name written into
    the map is normalised (AD-1391 S1c1-F4: on Windows the recorded name holds
    ``\\``, and coverage finds a name by exact key). A context is
    ``<node id>|<phase>`` (``--cov-context=test``); the empty context, import
    time, names no test and is dropped.
    """
    import coverage

    data = coverage.CoverageData(basename=str(data_file))
    data.read()
    root = repo_root.resolve()
    contexts: dict[str, set[str]] = {}
    measured: set[str] = set()
    for raw in data.measured_files():
        name = raw.replace("\\", "/")
        if Path(raw).is_absolute():
            try:
                name = Path(raw).resolve().relative_to(root).as_posix()
            except ValueError:
                continue
        if not name.startswith(_MEASURED_SOURCE_PREFIX):
            continue
        measured.add(name)
        for found in (data.contexts_by_lineno(raw) or {}).values():
            for context in found:
                node, separator, _phase = context.rpartition("|")
                dotted = context_for_node(node) if separator else None
                if dotted is not None:
                    contexts.setdefault(dotted, set()).add(name)
    return contexts, measured


def _capture_pass(
    name: str,
    *,
    targets: Sequence[str],
    workers: int | None,
    marker: str,
    scratch: Path,
    hook_dir: Path,
    records: Path,
    repo_root: Path,
    watch: _Watch,
    python: Path | str | None,
) -> dict[str, Any]:
    """Run one pass; its figures, with its coverage data file under ``data_file``.
    BF-1045: ``python`` goes to :func:`capture_command`."""
    data_file = scratch / f"{name}.coverage"
    rc_file = scratch / f"{name}.coveragerc"
    rc_file.write_text(
        "[run]\n"
        "branch = False\n"
        "relative_files = True\n"
        f"data_file = {data_file.as_posix()}\n",
        encoding="utf-8",
    )
    begun = time.monotonic()
    code, stopped = run_capture_pass(
        capture_command(
            targets=targets, rc_file=rc_file, workers=workers, marker=marker, python=python
        ),
        cwd=repo_root,
        environment=capture_environment(
            os.environ, hook_dir=hook_dir, records=records, repo_root=repo_root, pass_name=name
        ),
        log=scratch / f"{name}.log",
        watch=watch,
    )
    return {
        "name": name,
        "workers": workers,
        "targets": len(targets),
        "exit_code": code,
        "stopped": stopped,
        "seconds": round(time.monotonic() - begun, 1),
        "data_file": data_file.as_posix(),
    }


def _pass_problem(figures: Mapping[str, Any]) -> str:
    if figures["stopped"]:
        return f"{CAPTURE_STOPPED_PREFIX}{figures['name']}: {figures['stopped']}"
    if figures["exit_code"] != 0:
        return (
            f"instrumented run exited {figures['exit_code']} in {figures['name']}; "
            "a map captured from a red tree is not usable"
        )
    return ""


#: AD-1391 S2b P-16: a pass's log is kept beside the census, whole up to this
#: many bytes; a longer log keeps its first ``PASS_LOG_HEAD_BYTES`` and its last
#: bytes up to the bound, where pytest's short test summary names every failed
#: node. Diagnostic only: no figure is read from it.
PASS_LOG_KEPT_BYTES = 262_144
PASS_LOG_HEAD_BYTES = 16_384


def keep_pass_log(log: Path, kept: Path) -> str | None:
    """Copy ``log`` to ``kept``, cut to ``PASS_LOG_KEPT_BYTES``: the kept path,
    or ``None`` when it could not be kept (an ``OSError``, reported on stderr;
    the capture's outcome never depends on it)."""
    try:
        with log.open("rb") as source:
            size = source.seek(0, os.SEEK_END)
            source.seek(0)
            if size <= PASS_LOG_KEPT_BYTES:
                body = source.read()
            else:
                head = source.read(PASS_LOG_HEAD_BYTES)
                tail_bytes = PASS_LOG_KEPT_BYTES - PASS_LOG_HEAD_BYTES
                source.seek(size - tail_bytes)
                omitted = size - PASS_LOG_KEPT_BYTES
                body = head + f"\n[... {omitted} bytes omitted ...]\n".encode("ascii") + source.read()
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(body)
    except OSError as exc:
        print(f"select_tests: the pass log {log} was not kept at {kept}: {exc}", file=sys.stderr)
        return None
    return kept.as_posix()


def checkout_change(repo_root: Path, *, head: str, tree: str) -> str:
    """Why ``repo_root`` is no longer the checkout a capture began on, or ``""``.

    AD-1391 S2b P-18f: a map declares ``head`` as its base, and every staleness
    rule trusts that, so a capture after which HEAD has moved, or a tracked file
    differs from HEAD, writes no map. A change made and undone while the
    capture ran is not seen (S2b-R4)."""
    now_head, now_tree = head_identity(repo_root)
    if (now_head, now_tree) != (head, tree):
        return (
            f"the checkout moved during the capture: HEAD was {head[:12]} and is now "
            f"{(now_head or 'unresolvable')[:12]}; a map would declare the wrong base"
        )
    dirty = _git(repo_root, "status", "--porcelain=v1", "--untracked-files=no")
    if dirty is None or dirty.returncode != 0:
        return "the checkout could not be rechecked after the capture: git could not report worktree status"
    if dirty.stdout.strip():
        first = dirty.stdout.strip().splitlines()[0].strip()
        return (
            f"the checkout changed during the capture: git status reports {first!r}; "
            "a map would describe content no commit holds"
        )
    return ""


def capture_map(
    *,
    repo_root: Path,
    targets: Sequence[str],
    output: Path | None,
    census: Path | None = None,
    workers: int | None = None,
    limits: CaptureLimits | None = None,
    charge: Callable[[], float | None] = commit_charge_percent,
    python: Path | str | None = None,
) -> tuple[Path | None, list[str]]:
    """Run the instrumented suite out of band, in two passes, and write a map.

    **Never invoked by ``run_test_gate.py``.** Coverage instrumentation measured
    1.74x on a 466-node subset, which extrapolates to roughly +11 minutes on
    release authority; putting an acceleration tool on the critical path of the
    frozen gate is the exact boundary AD-1270f draws.

    AD-1391 S2b (#1968): pass 1 runs every test not marked ``process_timing``
    on ``workers`` xdist workers (without a count, :func:`capture_workers` reads
    the commit charge); pass 2 runs the marked tests in one process, as the
    gate's serial pass does. Both run under ``--cov-context=test`` with the
    audit hook in every Python process that keeps the capture's environment,
    and under the stop rules of ``limits``. ``census``, when given, receives
    the capture's figures on every outcome (S2b section 9), and each pass that
    ran leaves its log beside it as ``<census stem>-<pass>.log``, cut by
    :func:`keep_pass_log` (S2b P-16): a red or stopped pass names its nodes.
    BF-1045: both passes run pytest under ``python`` (:func:`capture_command`).
    """
    limits = limits or CaptureLimits()
    started = time.monotonic()
    figures: dict[str, Any] = {"started_at": _utc_now(), "targets": list(targets)}
    watches: list[_Watch] = []

    def finish(destination: Path | None, errors: list[str]) -> tuple[Path | None, list[str]]:
        figures["seconds_total"] = round(time.monotonic() - started, 1)
        if watches:
            figures["charge_peak"] = watches[0].charge_peak
            figures["scratch_peak_bytes"] = watches[0].scratch_peak
        figures["errors"] = list(errors)
        figures["map"] = None if destination is None else destination.as_posix()
        if census is not None:
            census.parent.mkdir(parents=True, exist_ok=True)
            census.write_text(json.dumps(figures, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return destination, errors

    try:
        import coverage  # noqa: F401
    except ImportError:
        return finish(None, [f"{CAPTURE_REFUSED_PREFIX}coverage is not installed"])
    head, head_tree = head_identity(repo_root)
    if head is None or head_tree is None:
        return finish(None, [f"{CAPTURE_REFUSED_PREFIX}git could not resolve HEAD"])
    # The map is measured against the working tree but declares HEAD as its
    # base, and every staleness rule trusts that binding. Capturing on a dirty
    # tree would produce a map that passes validation while describing content
    # no commit contains -- undetectable afterwards, so it is refused here.
    dirty = _git(repo_root, "status", "--porcelain=v1", "--untracked-files=no")
    if dirty is None or dirty.returncode != 0:
        return finish(None, [f"{CAPTURE_REFUSED_PREFIX}git could not report worktree status"])
    if dirty.stdout.strip():
        return finish(
            None,
            [
                f"{CAPTURE_REFUSED_PREFIX}a map captured on a dirty tree would declare "
                f"base_commit {head[:12]} while measuring uncommitted content. "
                "Capture at a known-green commit."
            ],
        )
    tracked = tracked_files(repo_root)
    if tracked is None:
        return finish(None, [f"{CAPTURE_REFUSED_PREFIX}git could not list the tracked files"])
    before = charge()
    chosen = workers if workers is not None else capture_workers(before)
    figures.update(commit=head, tree=head_tree, charge_before=before, workers=chosen)
    if chosen is None:
        return finish(
            None,
            [
                f"{CAPTURE_REFUSED_PREFIX}the commit charge before the capture is "
                f"{'unreadable' if before is None else f'{before:.1f}%'}, above every "
                "bound of CAPTURE_WORKERS_BY_CHARGE"
            ],
        )
    with tempfile.TemporaryDirectory(
        prefix="probos-testmap-", ignore_cleanup_errors=True
    ) as scratch:
        scratch_dir = Path(scratch)
        hook_dir = scratch_dir / "hook"
        records = scratch_dir / "records"
        records.mkdir()
        write_capture_hook(hook_dir)
        watch = _Watch(
            deadline=started + limits.timeout_seconds,
            limits=limits,
            scratch=scratch_dir,
            charge=charge,
        )
        watches.append(watch)
        shared = {
            "scratch": scratch_dir,
            "hook_dir": hook_dir,
            "records": records,
            "repo_root": repo_root,
            "watch": watch,
            "python": python,
        }
        def kept(item: dict[str, Any]) -> dict[str, Any]:
            # S2b P-16: the log ``_capture_pass`` wrote to ``<scratch>/<name>.log``
            # is copied beside the census on every outcome, before the scratch
            # directory is deleted; after the pass's figures are taken.
            item["log"] = (
                None
                if census is None
                else keep_pass_log(
                    scratch_dir / f"{item['name']}.log",
                    census.with_name(f"{census.stem}-{item['name']}.log"),
                )
            )
            return item

        passes = [
            kept(
                _capture_pass(
                    CAPTURE_PASSES[0],
                    targets=list(targets),
                    workers=chosen,
                    marker=f"not {CAPTURE_SERIAL_MARKER}",
                    **shared,
                )
            )
        ]
        figures["passes"] = passes
        problem = _pass_problem(passes[-1])
        if problem:
            return finish(None, [problem])
        _, marked = collected_nodes(records)
        marked_files = sorted({node.split("::", 1)[0] for node in marked})
        if marked_files:
            passes.append(
                kept(
                    _capture_pass(
                        CAPTURE_PASSES[1],
                        targets=marked_files,
                        workers=None,
                        marker=CAPTURE_SERIAL_MARKER,
                        **shared,
                    )
                )
            )
            problem = _pass_problem(passes[-1])
            if problem:
                return finish(None, [problem])
        contexts: dict[str, set[str]] = {}
        measured: set[str] = set()
        for item in passes:
            found, names = contexts_from_coverage(Path(item["data_file"]), repo_root)
            measured |= names
            for context, files in found.items():
                contexts.setdefault(context, set()).update(files)
        evidence = read_audit_records(
            records,
            passes=[item["name"] for item in passes],
            tracked=tracked,
            windows=sys.platform == "win32",
        )
        figures["audit"] = evidence.census
        # S2b P-18g, P-21c: the stop rules hold through the analysis too (it
        # runs in this process and cannot be interrupted, so a capture past a
        # limit here writes no map). They are judged here, right after the
        # analysis and before the scratch directory is deleted, so the scratch
        # rule walks the directory the passes filled and no rule is read
        # during its deletion.
        late = watch.stop_reason()
        if late:
            return finish(None, [f"{CAPTURE_STOPPED_PREFIX}after the analysis: {late}"])
    # The checkout must still be the one the passes measured; this needs no
    # scratch directory.
    moved = checkout_change(repo_root, head=head, tree=head_tree)
    if moved:
        return finish(None, [moved])
    if not evidence.collected:
        return finish(None, ["the capture collected no test node"])
    if not contexts:
        return finish(None, ["the capture recorded no test context: no test ran a measured line"])
    uncontexted = sorted(
        node for node in evidence.collected if (context_for_node(node) or "") not in contexts
    )
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "selector_version": SELECTOR_VERSION,
        "map_version": MAP_VERSION,
        "base_commit": head,
        "base_tree": head_tree,
        "targets": list(targets),
        "measured_files": sorted(measured),
        "contexts": {context: sorted(files) for context, files in sorted(contexts.items())},
        "uncontexted_tests": uncontexted,
        "data_doubt": list(evidence.data_doubt),
        "data_readers_cover_children": evidence.cover_children,
    }
    if evidence.data_readers is not None:
        payload["data_readers"] = {
            path: list(files) for path, files in evidence.data_readers.items()
        }
    destination = output or (_DEFAULT_ARTIFACT_DIR / f"testmap-{head_tree[:12]}.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    figures["map_bytes"] = destination.stat().st_size
    figures["counts"] = {
        "contexts": len(contexts),
        "measured_files": len(measured),
        "collected": len(evidence.collected),
        "uncontexted_tests": len(uncontexted),
        "data_readers_paths": len(evidence.data_readers or {}),
        "data_reader_pairs": sum(len(files) for files in (evidence.data_readers or {}).values()),
        "data_doubt_paths": len(evidence.data_doubt),
    }
    return finish(destination, [])


# ---------------------------------------------------------------------------
# The host store, read through its vouch (AD-1391 S2b)
# ---------------------------------------------------------------------------


def default_map_store(environ: Mapping[str, str]) -> Path | None:
    """``%LOCALAPPDATA%/ProbOS-gate/maps``; ``None`` when ``LOCALAPPDATA`` is unset."""
    local = environ.get("LOCALAPPDATA")
    return Path(local).joinpath(*MAP_STORE_PARTS) if local else None


def _is_zero(value: object) -> bool:
    return type(value) is int and value == 0


def receipt_problems(receipt: Path, *, commit: str, tree: str) -> list[str]:
    """Why ``receipt`` is not a green full-gate receipt of ``commit`` and ``tree``
    (``run_test_gate._write_success_receipt``'s schema 1); ``[]`` when it is."""
    try:
        data = receipt.read_bytes()
    except OSError as exc:
        return [f"{receipt}: unreadable receipt: {exc}"]
    return receipt_bytes_problems(data, receipt=receipt, commit=commit, tree=tree)


def receipt_bytes_problems(data: bytes, *, receipt: Path, commit: str, tree: str) -> list[str]:
    """:func:`receipt_problems` for bytes already read from ``receipt`` (S2b
    P-22b, D21): a caller that hashes a receipt judges the same bytes."""
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"{receipt}: unreadable receipt: {exc}"]
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        return [f"{receipt}: not a schema-1 full-gate receipt"]
    status = payload.get("status")
    identity = payload.get("tree")
    if not isinstance(status, dict) or not isinstance(identity, dict):
        return [f"{receipt}: the receipt has no status or tree block"]
    problems: list[str] = []
    if not (_is_zero(status.get("wrapper_exit_code")) and _is_zero(status.get("pytest_exit_code"))):
        problems.append(f"{receipt}: the receipt is not green")
    if status.get("preflight_only") is not False:
        problems.append(f"{receipt}: the receipt is preflight-only")
    if identity.get("head") != commit:
        problems.append(f"{receipt}: the receipt is for commit {identity.get('head')!r}, not {commit}")
    if identity.get("head_tree") != tree:
        problems.append(f"{receipt}: the receipt is for tree {identity.get('head_tree')!r}, not {tree}")
    return problems


def _is_moment(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


#: The vouch's fields and what each must be.
_VOUCH_FIELDS: dict[str, Callable[[object], bool]] = {
    "schema_version": lambda value: type(value) is int and value == VOUCH_SCHEMA_VERSION,
    "map": lambda value: isinstance(value, str) and bool(STORED_MAP_NAME.fullmatch(value)),
    "map_sha256": lambda value: isinstance(value, str) and bool(_SHA256_TEXT.fullmatch(value)),
    "commit": lambda value: isinstance(value, str) and bool(_OBJECT_ID.fullmatch(value)),
    "tree": lambda value: isinstance(value, str) and bool(_OBJECT_ID.fullmatch(value)),
    "receipt": lambda value: isinstance(value, str) and Path(value).is_absolute(),
    "receipt_sha256": lambda value: isinstance(value, str) and bool(_SHA256_TEXT.fullmatch(value)),
    "captured_at": _is_moment,
    "vouched_at": _is_moment,
}


def read_vouch(store: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """The store's vouch and every field that is missing or invalid."""
    path = store / VOUCH_NAME
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, [f"{path}: no readable vouch: {exc}"]
    if not isinstance(payload, dict):
        return None, [f"{path}: the vouch is not a JSON object"]
    problems = [
        f"{path}: {name} is missing or invalid"
        for name, valid in _VOUCH_FIELDS.items()
        if not valid(payload.get(name))
    ]
    return payload, problems


def vouched_map_bytes(store: Path, vouch: Mapping[str, Any]) -> tuple[bytes | None, list[str]]:
    """The vouched map's bytes, and why they or the vouched receipt no longer
    match the vouch, or the receipt is no longer a green receipt of the
    vouched commit and tree; the bytes are ``None`` when the map cannot be read.

    AD-1391 S2b P-22c (D21): each file is read once. The map's digest is taken
    from the bytes returned, which the caller parses; the receipt's digest and
    its verdict are taken from one read too. So the bytes used are the bytes
    checked, whatever replaces either file meanwhile."""
    problems: list[str] = []
    map_path = store / vouch["map"]
    map_data: bytes | None = None
    try:
        map_data = map_path.read_bytes()
    except OSError as exc:
        problems.append(f"{map_path}: unreadable map: {exc}")
    else:
        if _sha256(map_data) != vouch["map_sha256"]:
            problems.append(f"{map_path}: the map is not the vouched one")
    receipt = Path(vouch["receipt"])
    try:
        receipt_data = receipt.read_bytes()
    except OSError as exc:
        problems.append(f"{receipt}: unreadable receipt: {exc}")
    else:
        if _sha256(receipt_data) != vouch["receipt_sha256"]:
            problems.append(f"{receipt}: the receipt is not the vouched one")
        problems.extend(
            receipt_bytes_problems(
                receipt_data, receipt=receipt, commit=vouch["commit"], tree=vouch["tree"]
            )
        )
    return map_data, problems


def vouch_problems(store: Path, vouch: Mapping[str, Any]) -> list[str]:
    """Whether the vouched map and receipt are still the bytes the vouch names,
    and the receipt still a green receipt of the vouched commit and tree."""
    return vouched_map_bytes(store, vouch)[1]


def load_vouched_map(
    store: Path, *, now: datetime
) -> tuple[TestMap | None, list[str], Path | None]:
    """The store's vouched map, with the problems that refuse it and its path.

    Every binding is checked again: the map's and the receipt's bytes, the
    receipt's verdict and identity, the map's own base, and the vouch's age:
    a vouch older than ``MAP_FRESH_FOR``, or later than ``now``, is refused.
    """
    vouch, problems = read_vouch(store)
    if vouch is None or problems:
        return None, problems, None
    map_path = store / vouch["map"]
    # S2b P-22d (D21): the map is read once; its digest is checked and the
    # same bytes are parsed, so a file replaced after the check is never read.
    map_data, problems = vouched_map_bytes(store, vouch)
    vouched_at = datetime.fromisoformat(vouch["vouched_at"])
    age = now - vouched_at
    if age < timedelta(0):
        problems.append(f"{map_path}: vouched at {vouch['vouched_at']}, after now")
    elif age > MAP_FRESH_FOR:
        problems.append(
            f"{map_path}: last vouched at {vouch['vouched_at']}, more than "
            f"{MAP_FRESH_FOR.total_seconds() / 3600:g} h ago"
        )
    if problems or map_data is None:
        return None, problems, map_path
    test_map, errors = parse_map(map_data, map_path)
    if test_map is None:
        return None, errors, map_path
    if (test_map.base_commit, test_map.base_tree) != (vouch["commit"], vouch["tree"]):
        return (
            None,
            [f"{map_path}: the map's base {test_map.base_commit} is not the vouched commit {vouch['commit']}"],
            map_path,
        )
    return test_map, [], map_path


# ---------------------------------------------------------------------------
# The shadow ledger
# ---------------------------------------------------------------------------


def verify_append(before: bytes, after: bytes) -> None:
    """Raise unless ``after`` is ``before`` plus new bytes.

    The ledger is append-only and a tool that reads the same file it writes
    invites a rewrite bug, so every write is checked against the prior bytes
    rather than trusted. Truncation and in-place rewrites both fail here.
    """
    if len(after) < len(before):
        raise RuntimeError(
            "refusing a ledger write that shortens the file: "
            f"{len(before)} -> {len(after)} bytes"
        )
    if not after.startswith(before):
        raise RuntimeError(
            "refusing a ledger write that rewrites existing bytes; the ledger is "
            "append-only and extending, restarting or excluding a series requires "
            "a Captain-ratified decision recorded before the replacement series runs"
        )
    if len(after) == len(before):
        raise RuntimeError("ledger write added no bytes")


def read_ledger(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse the ledger into records, accumulating every malformed line."""
    if not path.is_file():
        return [], []
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name}:{number}: unparseable ledger line: {exc}")
            continue
        if not isinstance(payload, dict):
            errors.append(f"{path.name}:{number}: ledger line is not a JSON object")
            continue
        records.append(payload)
    return records, errors


def ledger_lines(path: Path) -> list[str]:
    """Every non-blank raw line, exactly as stored.

    The hash chain is over stored bytes, so it cannot be verified from parsed
    records: re-serialising a record would recompute the digest from the value
    rather than from what is on disk, which is the one thing the chain exists to
    check.
    """
    if not path.is_file():
        return []
    return [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def line_digest(line: str) -> str:
    """SHA-256 of one stored ledger line."""
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


def _append_ledger(path: Path, payload: dict[str, Any]) -> None:
    before = path.read_bytes() if path.is_file() else b""
    if before and not before.endswith(b"\n"):
        raise RuntimeError("refusing to append to a ledger whose last line is partial")
    existing = ledger_lines(path)
    # Chain to the previous stored line. Append-only is otherwise unenforceable:
    # review demonstrated two valid rows being swapped with no problem reported,
    # because every row validated fine in isolation.
    payload = dict(payload)
    payload["prev_sha256"] = line_digest(existing[-1]) if existing else ""
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(line + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    verify_append(before, path.read_bytes())


def declare_enrollment(
    path: Path, *, repo_root: Path, target_runs: int = TARGET_RUNS
) -> tuple[bool, str]:
    """Write the fixed-enrollment header, once.

    The cutoff is recorded *before* any observation so the sample cannot be
    chosen after the fact. A second call is refused.
    """
    records, errors = read_ledger(path)
    if errors:
        return False, "; ".join(errors)
    if any(record.get("kind") == "enrollment" for record in records):
        return False, (
            "an enrollment header already exists; extending, restarting or "
            "excluding a series requires a Captain-ratified decision recorded "
            "before the replacement series runs"
        )
    if records:
        return False, "the ledger already has rows but no enrollment header"
    head = _git_text(repo_root, "rev-parse", "HEAD") or ""
    now = _utc_now()
    _append_ledger(
        path,
        {
            "schema_version": LEDGER_SCHEMA_VERSION,
            "kind": "enrollment",
            "series": SERIES_NAME,
            "target_runs": target_runs,
            "cutoff_utc": now,
            "enrollment_commit": head,
            "declared_at_utc": now,
            "selector_version": SELECTOR_VERSION,
            "note": (
                "Fixed enrollment declared before observation. The series is "
                "NOT complete and no promotion claim may cite it until it "
                f"holds {target_runs} eligible rows with zero detected misses."
            ),
        },
    )
    return True, f"declared enrollment series {SERIES_NAME} in {path.as_posix()}"


def ledger_status(path: Path) -> dict[str, Any]:
    records, errors = read_ledger(path)
    header = next((r for r in records if r.get("kind") == "enrollment"), None)
    rows = [r for r in records if r.get("kind") == "run"]
    eligible = [r for r in rows if r.get("eligible") is True]
    misses = [r for r in eligible if (r.get("miss") or {}).get("detected") is True]
    target = int(header.get("target_runs", TARGET_RUNS)) if header else TARGET_RUNS
    return {
        "path": path.as_posix(),
        "errors": errors,
        "has_header": header is not None,
        "series": header.get("series") if header else None,
        "cutoff_utc": header.get("cutoff_utc") if header else None,
        "target_runs": target,
        "row_count": len(rows),
        "eligible_count": len(eligible),
        "detected_misses": len(misses),
        "series_complete": False,
        "series_status": (
            f"{len(eligible)}/{target} eligible rows; the series is NOT complete "
            "and no promotion claim may cite it"
        ),
    }


def _chain_problems(path: Path) -> list[str]:
    """Verify each row's ``prev_sha256`` against the line actually before it.

    This is what makes the ledger append-only in fact rather than by convention.
    Rows written before the chain existed carry no ``prev_sha256``; those are
    reported as unchained rather than as breaks, so the historical record is not
    retroactively condemned for a field it could not have had.
    """
    problems: list[str] = []
    lines = ledger_lines(path)
    for index, line in enumerate(lines[1:], start=2):
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue  # already reported by read_ledger
        if not isinstance(payload, dict) or payload.get("kind") != "run":
            continue
        recorded = payload.get("prev_sha256")
        if recorded is None:
            problems.append(
                f"{path.name}:{index}: row predates the hash chain (no prev_sha256); "
                "it cannot be proven to sit where it was written"
            )
            continue
        expected = line_digest(lines[index - 2])
        if recorded != expected:
            problems.append(
                f"{path.name}:{index}: prev_sha256 {recorded!r} does not match the "
                f"preceding line ({expected!r}); rows were reordered, rewritten, "
                "or removed"
            )
    return problems


def check_ledger(path: Path) -> list[str]:
    """Structural problems with the ledger. Writes nothing."""
    problems: list[str] = []
    records, errors = read_ledger(path)
    problems.extend(errors)
    problems.extend(_chain_problems(path))
    if not records:
        if path.is_file():
            problems.append(f"{path.name}: ledger has no records")
        else:
            problems.append(f"{path.as_posix()}: ledger does not exist")
        return problems
    if records[0].get("kind") != "enrollment":
        problems.append(f"{path.name}: the first record is not the enrollment header")
    headers = [r for r in records if r.get("kind") == "enrollment"]
    if len(headers) > 1:
        problems.append(f"{path.name}: {len(headers)} enrollment headers; expected 1")
    for index, record in enumerate(records[1:], start=2):
        if record.get("kind") != "run":
            problems.append(f"{path.name}:{index}: unexpected record kind")
    cutoff = headers[0].get("cutoff_utc") if headers else None
    seen: set[str] = set()
    for index, record in enumerate(records, start=1):
        if record.get("kind") != "run":
            continue
        fingerprint = record.get("tree_fingerprint")
        eligible = record.get("eligible")
        expected = bool(
            isinstance(fingerprint, str)
            and fingerprint
            and fingerprint not in seen
            and record.get("changed_path_count")
            and cutoff
            and str(record.get("recorded_at_utc", "")) > str(cutoff)
        )
        if eligible is not expected:
            problems.append(
                f"{path.name}:{index}: eligible={eligible!r} disagrees with the "
                f"recomputed value {expected!r}"
            )
        if isinstance(fingerprint, str):
            seen.add(fingerprint)
        selector = record.get("selector") or {}
        nodes = record.get("selected_nodes")
        if isinstance(nodes, list) and selector.get("nodes_sha256") != node_digest(
            [str(node) for node in nodes]
        ):
            problems.append(f"{path.name}:{index}: selected nodes_sha256 disagrees")
    return problems


# ---------------------------------------------------------------------------
# Shadow run
# ---------------------------------------------------------------------------


def run_shadow(
    *,
    repo_root: Path,
    result: SelectionResult,
    collection_path: Path,
    ledger_path: Path,
    record_dir: Path,
    dry_run: bool = False,
) -> tuple[dict[str, Any], list[str]]:
    """Record one shadow observation: bulky record on disk, digest row in git.

    The record holds the full node lists; the ledger row holds only hashes, so a
    later claim that the selector "would have caught it" is recomputable rather
    than believed. ``logs/gates/`` is git-ignored and the gate's janitor sweeps
    materialized worktrees, so evidence for a fixed-enrollment series cannot
    live there alone.
    """
    problems: list[str] = []
    head = _git_text(repo_root, "rev-parse", "HEAD") or ""
    head_tree = _git_text(repo_root, "rev-parse", "HEAD^{tree}") or ""
    fingerprint = tree_fingerprint(repo_root)
    if fingerprint is None:
        problems.append("git could not fingerprint the tree; row marked ineligible")

    records, ledger_errors = read_ledger(ledger_path)
    problems.extend(ledger_errors)
    if ledger_errors:
        # Refuse to extend a ledger that is already structurally broken. Review
        # showed the append succeeding while the corruption was merely reported,
        # which lets rows pile onto a record whose integrity nobody can restate.
        problems.append(
            "refusing to append: repair the existing ledger first "
            "(python scripts/select_tests.py --check)"
        )
        return {"kind": "shadow", "appended": False, "problems": list(problems)}, problems
    header = next((r for r in records if r.get("kind") == "enrollment"), None)
    if header is None:
        problems.append(
            "no enrollment header; run --declare-enrollment before recording rows"
        )
    seen = {
        record.get("tree_fingerprint")
        for record in records
        if record.get("kind") == "run"
    }
    recorded_at = _utc_now()
    cutoff = str(header.get("cutoff_utc", "")) if header else ""
    eligible = bool(
        fingerprint
        and fingerprint not in seen
        and result.changed_paths
        and cutoff
        and recorded_at > cutoff
    )

    selected_missing = sorted(set(result.full_nodes) - set(result.nodes))
    miss_detected = result.verdict == "selected" and bool(selected_missing)

    record_payload = {
        "schema_version": SCHEMA_VERSION,
        "kind": "shadow-record",
        "recorded_at_utc": recorded_at,
        "head": head,
        "head_tree": head_tree,
        "tree_fingerprint": fingerprint,
        "base_commit": result.base_commit,
        "diff_base": result.diff_base,
        "changed_paths": list(result.changed_paths),
        "verdict": result.verdict,
        "reasons": list(result.reasons),
        "details": list(result.details),
        "selected_nodes": list(result.nodes),
        "collected_nodes": list(result.full_nodes),
        "not_selected_nodes": selected_missing,
        "note": (
            "Shadow observation only. This record has no release authority and "
            "the enrollment series is not complete."
        ),
    }

    if dry_run:
        return {
            "record": None,
            "ledger_row": None,
            "eligible": eligible,
            "problems": problems,
        }, problems

    record_dir.mkdir(parents=True, exist_ok=True)
    record_path = record_dir / (
        f"{_utc_stamp()}-{(head_tree or 'unknown')[:12]}-p{os.getpid()}.shadow.json"
    )
    record_path.write_text(
        json.dumps(record_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    row = {
        "schema_version": LEDGER_SCHEMA_VERSION,
        "kind": "run",
        "recorded_at_utc": recorded_at,
        "head": head,
        "head_tree": head_tree,
        "tree_fingerprint": fingerprint,
        "eligible": eligible,
        "changed_path_count": len(result.changed_paths),
        "changed_paths": list(result.changed_paths),
        "selector": {
            "verdict": result.verdict,
            "reasons": list(result.reasons),
            "node_count": len(result.nodes),
            "nodes_sha256": node_digest(result.nodes),
        },
        "full": {
            "node_count": len(result.full_nodes),
            "nodes_sha256": node_digest(result.full_nodes),
            "source": collection_path.as_posix(),
        },
        "miss": {
            "detected": miss_detected,
            "missed_node_count": len(selected_missing) if miss_detected else 0,
            "missed_nodes_sha256": (
                node_digest(selected_missing) if miss_detected else None
            ),
        },
        "selector_version": SELECTOR_VERSION,
        "map_version": MAP_VERSION,
        "map_base_commit": result.base_commit,
        "record": {
            "path": _relative_posix(record_path, repo_root),
            "sha256": _sha256_file(record_path),
        },
    }
    _append_ledger(ledger_path, row)
    return {
        "record": _relative_posix(record_path, repo_root),
        "ledger_row": row,
        "eligible": eligible,
        "problems": problems,
    }, problems


def _relative_posix(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


# ---------------------------------------------------------------------------
# Balance measurement (measurement only; changes no distribution)
# ---------------------------------------------------------------------------


#: The shared helper owns node-ID reconstruction, so the gate wrapper's duration
#: budget and this report rebuild node IDs from JUnit identically.
junit_node_id = _gate_timing.junit_node_id

#: AD-1391 S3a2 (#1968): the collection artifact's count key for the serial
#: process_timing pass's one worker (``run_test_gate._SERIAL_WORKER_KEY``; a test
#: pins the two together). Its worker file is the serial pass's own
#: ``<stem>-serial.collection-workers/gw0.json``.
GATE_SERIAL_WORKER_KEY = "serial:gw0"


def _serial_workers_dir(collection_path: Path) -> Path:
    """AD-1391 S3a2 (#1968): where the wrapper keeps the serial pass's worker file.

    The wrapper names it from the run's stem, beside ``<stem>.collection-workers``,
    so it is found from the collection artifact whatever ``workers_dir`` is passed.
    """
    parallel = _gate_timing.default_workers_dir(collection_path)
    stem = parallel.name[: -len(".collection-workers")]
    return parallel.with_name(f"{stem}-serial.collection-workers")


def gate_balance(
    collection_path: Path,
    junit_path: Path,
    *,
    workers_dir: Path | None = None,
) -> dict[str, Any]:
    """Per-worker counts and busy time, per-node durations, union equality, duplicates.

    Reports the imbalance; it does **not** change the distribution. Under
    ``--dist=loadfile`` a file is never split across workers, so one file can set
    the critical path and per-worker node counts alone understate the imbalance.
    ``busy`` therefore adds each worker's busy time (the ``timing`` block of its
    ``gwN.json`` when valid, otherwise the JUnit ``time`` of its executed nodes),
    the critical-path worker and that worker's dominant file.

    ``workers_dir`` defaults to the ``<stem>.collection-workers`` directory the
    gate keeps beside ``<stem>.collection.json``. A gate that kept none yields
    ``busy: None`` and a warning. An unreadable or invalid ``gw*.json``, or
    evidence that does not match the collection artifact (other workers, a
    non-zero exit status, a node executed twice or not at all, a different count),
    is an error and also leaves ``busy`` empty.

    AD-1391 S3a2 (#1968): a gate run with ``--serial-process-timing`` counts its
    serial pass's one worker as ``GATE_SERIAL_WORKER_KEY``. That worker's file is
    read from ``<stem>-serial.collection-workers`` and checked with the parallel
    workers, so the run is one whole gate; ``busy`` and the worker spread describe
    the parallel workers, and ``serial_pass`` reports the serial one (None when the
    artifact counts no serial worker).
    """
    workers_path = (
        workers_dir
        if workers_dir is not None
        else _gate_timing.default_workers_dir(collection_path)
    )
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "collection": collection_path.as_posix(),
        "junit": junit_path.as_posix(),
        "errors": [],
        "workers_dir": workers_path.as_posix(),
        "warnings": [],
        "busy": None,
        "serial_pass": None,
    }
    try:
        payload = json.loads(collection_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        report["errors"].append(f"unreadable collection artifact: {exc}")
        return report
    collected = payload.get("collected_nodeids")
    if not isinstance(collected, list):
        report["errors"].append("collection artifact has no collected_nodeids")
        return report
    collected_strings = [str(node) for node in collected]
    duplicate_collected = sorted(
        {node for node in collected_strings if collected_strings.count(node) > 1}
    ) if len(collected_strings) != len(set(collected_strings)) else []

    worker_counts = payload.get("worker_execution_counts")
    counts = (
        {str(key): int(value) for key, value in worker_counts.items()}
        if isinstance(worker_counts, dict)
        else {}
    )
    # AD-1391 S3a2 (#1968): the balance describes the parallel workers. A serial pass's
    # one worker ran after them, so it counts in the total but not in the spread.
    parallel_counts = {
        key: value for key, value in counts.items() if key != GATE_SERIAL_WORKER_KEY
    }

    try:
        junit = _gate_timing.read_junit_times(junit_path)
    except (ET.ParseError, OSError) as exc:
        report["errors"].append(f"unreadable JUnit report: {exc}")
        return report
    junit_nodes = list(junit.nodes)
    durations = junit.node_seconds
    file_durations = junit.file_seconds
    unresolved = junit.unresolved

    duplicate_junit = sorted({node for node in junit_nodes if junit_nodes.count(node) > 1}) if len(junit_nodes) != len(set(junit_nodes)) else []
    collected_set = set(collected_strings)
    junit_set = set(junit_nodes)
    only_collected = sorted(collected_set - junit_set)
    only_junit = sorted(junit_set - collected_set)

    slowest_files = sorted(
        file_durations.items(), key=lambda item: (-item[1], item[0])
    )[:10]
    report.update(
        {
            "collected_node_count": len(collected_strings),
            "junit_testcase_count": junit.testcase_count,
            "junit_node_count": len(junit_nodes),
            "junit_unresolved_testcases": unresolved,
            "union_equal": not only_collected and not only_junit and unresolved == 0,
            "only_in_collection": only_collected[:12],
            "only_in_junit": only_junit[:12],
            "only_in_collection_count": len(only_collected),
            "only_in_junit_count": len(only_junit),
            "duplicate_collected_nodes": duplicate_collected[:12],
            "duplicate_junit_nodes": duplicate_junit[:12],
            "worker_execution_counts": dict(sorted(counts.items())),
            "worker_count": len(parallel_counts),
            "worker_min": min(parallel_counts.values()) if parallel_counts else None,
            "worker_max": max(parallel_counts.values()) if parallel_counts else None,
            "worker_spread_ratio": (
                round(max(parallel_counts.values()) / min(parallel_counts.values()), 2)
                if parallel_counts and min(parallel_counts.values()) > 0
                else None
            ),
            "worker_total": sum(counts.values()) if counts else 0,
            "worker_total_matches_collection": (
                sum(counts.values()) == len(collected_strings) if counts else False
            ),
            "total_duration_seconds": round(sum(durations.values()), 3),
            "slowest_files": [
                {"file": name, "seconds": round(seconds, 3)}
                for name, seconds in slowest_files
            ],
            "note": (
                "Measurement only. --dist=loadfile never splits a file, so one "
                "file can set the critical path; busy holds each worker's busy "
                "time, the critical-path worker and its dominant file. This "
                "slice changes no distribution."
            ),
        }
    )
    _attach_busy(
        report,
        counts,
        collected_strings,
        junit,
        workers_path,
        _serial_workers_dir(collection_path),
    )
    return report


def _attach_busy(
    report: dict[str, Any],
    counts: dict[str, int],
    collected: list[str],
    junit: _gate_timing.JUnitTimes,
    workers_path: Path,
    serial_dir: Path,
) -> None:
    """Fill ``busy`` from per-worker evidence that stands for the whole gate.

    No per-worker directory is a warning, because gates that predate it exist.
    Evidence that is there but unreadable, invalid, incomplete or at odds with the
    collection artifact is an error and leaves ``busy`` empty: a critical path
    drawn from some of the workers would name the wrong one. AD-1391 S3a2: when the
    artifact counts ``GATE_SERIAL_WORKER_KEY``, that worker's file joins the check,
    and ``busy`` is still drawn from the parallel workers only. A counted serial
    worker is checked even without parallel evidence: only a wrapper that also writes
    that evidence counts it, so its absence is a damaged artifact, and the check then
    reports the missing parallel workers as an error.
    """
    load = _gate_timing.load_worker_evidence(workers_path)
    report["warnings"].extend(load.warnings)
    report["errors"].extend(load.errors)
    if load.errors or not (load.workers or GATE_SERIAL_WORKER_KEY in counts):
        return
    workers = list(load.workers)
    serial: _gate_timing.WorkerEvidence | None = None
    if GATE_SERIAL_WORKER_KEY in counts:
        serial = _serial_worker(report, serial_dir)
        if serial is None:
            return
        workers.append(serial)
    problems = _gate_timing.evidence_problems(workers, counts, collected)
    if problems:
        report["errors"].extend(problems)
        return
    report["busy"] = _gate_timing.compute_busy(load.workers, junit)
    if serial is not None:
        report["serial_pass"] = {
            "worker": GATE_SERIAL_WORKER_KEY,
            "workers_dir": serial_dir.as_posix(),
            "executed_count": len(serial.executed_nodeids),
            "junit_seconds": round(
                sum(junit.node_seconds.get(node, 0.0) for node in serial.executed_nodeids), 3
            ),
        }


def _serial_worker(
    report: dict[str, Any], serial_dir: Path
) -> _gate_timing.WorkerEvidence | None:
    """AD-1391 S3a2 (#1968): the serial pass's worker under its count key; None after an error.

    The artifact counts this worker, so a missing directory is an error here, not the
    warning a gate that predates per-worker evidence gets. Any worker file other than
    ``gw0.json`` is an error too, refused as the wrapper's own proof refuses it
    (``run_test_gate._validate_serial_pass``).
    """
    if not serial_dir.is_dir():
        report["errors"].append(
            f"the collection artifact counts {GATE_SERIAL_WORKER_KEY} but there is no "
            f"serial pass evidence at {serial_dir.as_posix()}"
        )
        return None
    others = sorted(
        path.name for path in serial_dir.glob("gw*.json") if path.name != "gw0.json"
    )
    if others:
        report["errors"].append(f"serial pass evidence has unexpected workers: {others}")
        return None
    load = _gate_timing.load_worker_evidence(serial_dir, ["gw0"])
    report["warnings"].extend(f"serial pass: {warning}" for warning in load.warnings)
    report["errors"].extend(f"serial pass: {error}" for error in load.errors)
    if load.errors:
        return None
    (worker,) = load.workers
    return _gate_timing.WorkerEvidence(
        worker=GATE_SERIAL_WORKER_KEY,
        index=worker.index,
        exitstatus=worker.exitstatus,
        executed_nodeids=worker.executed_nodeids,
        timing=worker.timing,
    )


def _critical_path_line(busy: dict[str, Any] | None) -> str:
    if busy is None:
        return "critical path: unavailable (no per-worker evidence for this gate)"
    critical = busy["critical_path"]
    where = (
        f" at {critical['file']} ({critical['file_seconds']:.1f}s)"
        if critical["file"] is not None
        else ""
    )
    return (
        f"critical path: {critical['worker']} busy={critical['busy_seconds']:.1f}s"
        f"{where}; mean={busy['mean_seconds']:.1f}s "
        f"min={busy['min_seconds']:.1f}s max={busy['max_seconds']:.1f}s "
        f"source={busy['source']}"
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _resolve_inputs(
    args: argparse.Namespace, repo_root: Path
) -> tuple[Path | None, Path | None]:
    # AD-1391 S2b: without --map the map comes from the host store, through
    # its vouch (main); a newest file under logs/gates is no longer evidence.
    map_path = Path(args.map) if args.map else None
    collection_path = (
        Path(args.collection)
        if args.collection
        else latest_artifact(_DEFAULT_ARTIFACT_DIR, ".collection.json")
    )
    return map_path, collection_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fail-broad impact selection in shadow mode. This tool has no "
            "release authority: only a validated receipt from "
            "scripts/run_test_gate.py authorizes a release."
        )
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--select", action="store_true", help="select and report (read-only)")
    mode.add_argument(
        "--shadow",
        action="store_true",
        help="select, write a shadow record, and append one ledger row",
    )
    mode.add_argument(
        "--capture-map",
        action="store_true",
        help="run the instrumented suite out of band and write a test map",
    )
    mode.add_argument(
        "--declare-enrollment",
        action="store_true",
        help="write the fixed-enrollment ledger header once (refused if present)",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="validate the shadow ledger and exit non-zero on any problem (writes nothing)",
    )
    mode.add_argument(
        "--gate-balance",
        nargs=2,
        metavar=("COLLECTION", "JUNIT"),
        help=(
            "report per-worker counts and busy time, the critical-path file and "
            "per-node durations for a shipped gate"
        ),
    )
    parser.add_argument("--map", metavar="PATH", help="test map to select against")
    parser.add_argument(
        "--collection", metavar="PATH", help="gate collection artifact for the full set"
    )
    parser.add_argument(
        "--ledger", metavar="PATH", default=str(_DEFAULT_LEDGER)
    )
    parser.add_argument(
        "--seams-dir", metavar="PATH", default=str(_DEFAULT_SEAMS_DIR)
    )
    parser.add_argument(
        "--base",
        metavar="COMMIT",
        help="measure the change from this commit instead of the merge base",
    )
    parser.add_argument(
        "--base-ref",
        metavar="REF",
        default=DEFAULT_BASE_REF,
        help=(
            "the change set starts at git merge-base HEAD REF "
            f"(default {DEFAULT_BASE_REF}); never at the map's base"
        ),
    )
    parser.add_argument(
        "--target",
        action="append",
        metavar="PATH",
        help="pytest target for --capture-map (repeatable; defaults to tests)",
    )
    parser.add_argument("--output", metavar="PATH", help="--capture-map destination")
    parser.add_argument(
        "--census", metavar="PATH", help="--capture-map: write the capture's figures here"
    )
    parser.add_argument(
        "--capture-workers",
        type=int,
        metavar="N",
        help="--capture-map: pass-1 workers (default: by the commit charge)",
    )
    parser.add_argument(
        "--map-store",
        metavar="PATH",
        help="vouched map store for --select (default %%LOCALAPPDATA%%/ProbOS-gate/maps)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="with --shadow, compute everything and write nothing",
    )
    parser.add_argument("--json", metavar="PATH", help="also write the report as JSON")
    args = parser.parse_args(argv)

    repo_root = _REPO_ROOT
    ledger_path = Path(args.ledger)
    report: dict[str, Any]

    if args.gate_balance:
        report = gate_balance(Path(args.gate_balance[0]), Path(args.gate_balance[1]))
        _emit(report, args.json)
        if report["errors"]:
            for problem in report["errors"]:
                print(f"  - {problem}", file=sys.stderr)
            return 1
        for warning in report["warnings"]:
            print(f"  - warning: {warning}", file=sys.stderr)
        print(
            "gate balance: "
            f"{report['collected_node_count']} collected, union_equal="
            f"{report['union_equal']}, workers={report['worker_count']}, "
            f"min={report['worker_min']}, max={report['worker_max']}, "
            f"spread={report['worker_spread_ratio']}x"
        )
        print(_critical_path_line(report["busy"]))
        serial = report["serial_pass"]
        if serial is not None:
            print(
                f"serial pass: {serial['executed_count']} node(s) on {serial['worker']}, "
                f"{serial['junit_seconds']:.1f}s JUnit time, run after the parallel workers "
                "(not in the critical path)"
            )
        return 0

    if args.check:
        problems = check_ledger(ledger_path)
        report = {"kind": "check", "ledger": ledger_status(ledger_path), "problems": problems}
        _emit(report, args.json)
        if problems:
            print(
                f"shadow ledger check failed with {len(problems)} problem(s):",
                file=sys.stderr,
            )
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            return 1
        print(f"shadow ledger check passed; {report['ledger']['series_status']}")
        return 0

    if args.declare_enrollment:
        written, message = declare_enrollment(ledger_path, repo_root=repo_root)
        print(message, file=sys.stdout if written else sys.stderr)
        return 0 if written else 1

    if args.capture_map:
        targets = args.target or ["tests"]
        lock_path = gate_lock_path(repo_root)
        if lock_path is None:
            print("  - git could not name the gate lock; refusing to capture", file=sys.stderr)
            return 1
        # AD-1391 S2b: a capture is a full instrumented run; it holds the gate
        # lock so no gate starts beside it.
        gate_lock = _load_sibling("_select_tests_run_test_gate", "run_test_gate.py").GateLock(
            lock_path
        )
        try:
            gate_lock.__enter__()
        except RuntimeError as exc:
            print(f"  - the gate lock is held: {exc}", file=sys.stderr)
            return EXIT_LOCK_HELD
        try:
            destination, errors = capture_map(
                repo_root=repo_root,
                targets=targets,
                output=Path(args.output) if args.output else None,
                census=Path(args.census) if args.census else None,
                workers=args.capture_workers,
            )
        finally:
            gate_lock.__exit__(None, None, None)
        for problem in errors:
            print(f"  - {problem}", file=sys.stderr)
        if destination is None:
            stopped = bool(errors) and errors[0].startswith(CAPTURE_STOPPED_PREFIX)
            return EXIT_CAPTURE_STOPPED if stopped else 1
        print(f"wrote {_relative_posix(destination, repo_root)}")
        return 0

    map_path, collection_path = _resolve_inputs(args, repo_root)
    if collection_path is None or not collection_path.is_file():
        print(
            "no gate collection artifact available; selection cannot enumerate the "
            "full node set. Pass --collection PATH.",
            file=sys.stderr,
        )
        return 1
    full_nodes, collection_errors = load_collection(collection_path)
    if collection_errors:
        for problem in collection_errors:
            print(f"  - {problem}", file=sys.stderr)
        return 1

    test_map: TestMap | None = None
    map_errors: list[str] = []
    if map_path is not None:
        test_map, map_errors = load_map(map_path)
    else:
        store = Path(args.map_store) if args.map_store else default_map_store(os.environ)
        if store is None:
            map_errors = ["no test map: LOCALAPPDATA is not set; pass --map-store or --map"]
        else:
            test_map, map_errors, map_path = load_vouched_map(
                store, now=datetime.now(timezone.utc)
            )

    result = select(
        repo_root=repo_root,
        test_map=test_map,
        map_errors=map_errors,
        full_nodes=full_nodes,
        seams_dir=Path(args.seams_dir),
        base=args.base,
        base_ref=args.base_ref,
    )
    report = result.to_report()
    report["map"] = map_path.as_posix() if map_path else None
    report["collection"] = collection_path.as_posix()

    if args.shadow:
        shadow, _ = run_shadow(
            repo_root=repo_root,
            result=result,
            collection_path=collection_path,
            ledger_path=ledger_path,
            record_dir=_DEFAULT_ARTIFACT_DIR / "shadow",
            dry_run=args.dry_run,
        )
        report["shadow"] = shadow
        report["ledger"] = ledger_status(ledger_path)

    _emit(report, args.json)
    for detail in result.details:
        print(f"  - {detail}", file=sys.stderr)
    print(
        f"verdict={result.verdict} selected={len(result.nodes)}/"
        f"{len(result.full_nodes)} reasons={','.join(result.reasons) or 'none'}"
    )
    print(
        "advisory only: this output is not release authority and the shadow "
        "series is not complete"
    )
    return 0


def _emit(report: dict[str, Any], json_path: str | None) -> None:
    if json_path:
        Path(json_path).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    raise SystemExit(main())
