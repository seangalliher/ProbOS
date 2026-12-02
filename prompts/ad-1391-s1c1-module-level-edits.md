# AD-1391 S1c1 (#1968): module-level edits hop once to their importers; the drift set and the smoke set

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (P-11's anchor after S2a's round 1; the base is R; section 17)

**File in the repository:** `prompts/ad-1391-s1c1-module-level-edits.md`. Slice 2 of 2 of batch **B3** of AD-1391 part 1, built after S2a (`prompts/ad-1391-s2a-probe-column-and-exact-globs.md`) **only if S2a's S2 gate reads PROCEED** (S2a, section 8). B3's broad gate and completion are S2a's section 9.
**Status:** ready to build after S2a's commit. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, and never use a release word. **Number:** none allocated.
**What it builds:** the first half of S1c (design answer, decision 1; S1 contract `prompts/ad-1391-s1-selector-v2-rules.md:80`; the probe reading, decision 4): body-only versus module-level edits, one hop of importers for a module-level edit, `SMOKE_TEST_FILES`, and the drift set. **S1c2** (deleting the hub patterns together with the wide-reach rule that replaces them, and the narrowed deletion and rename rules) is not built here and is not a Done-when line (the closure list, "Not Done-when lines").
**Base:** S2a's commit, on S2a's base R = `282d867e16dc4543a5b1141da0b1363815d62e72` (S2a's header). At R the blobs are `scripts/select_tests.py` `4c4f6ff904ee33427941b4fa38bb249026606e38` (P-1 to P-8) and `tests/test_ad1270f_impact_selector.py` `70734539785c8430c3cf120c0a132b069a96f446` (P-9, P-10), as at the draft's `6df942d8`, and `PROGRESS.md` `2f557e6d7409405e45429da0b3f94d22390edc01` and `DECISIONS.md` `8fd8630fe862d64f976f38fbfc7360190fbc6274` before S2a; P-11 and P-12 match those two as S2a's P-35 and P-36 leave them. **No SEARCH below overlaps a region S2a changes** (section 14), so each matches once on S2a's commit too.
**Estimated tests:** `tests/test_ad1270f_impact_selector.py` gains 18 functions, **36 collected**. No existing test changes.
**Line endings:** both edited code files are `i/lf w/crlf`; the blocks are LF, so match after normalising. ASCII only.

---

## 1. Problem

The map (`capture_map`, `scripts/select_tests.py:1592-1719`) records, per test context, the `src/probos` files whose lines the test executed. Three cases it cannot see make the selector fall back, or select too little:

1. **Import-time code.** A change to a constant, a class body, a decorator or a default runs when the module is imported, which no test context records (coverage gives import-time lines an empty context: `:1680-1683` keeps only non-empty ones). Today a changed measured module selects its map contexts only (`:1494-1495`), so a module-level edit misses the tests that import the module. A module the map does not measure (added since the capture, or run by no test) fires `unknown-module` (`:1395-1397`).
2. **Test-side code.** The map measures `src/probos` only (`:1673-1677`). A changed `tests/` helper has no context and no node of its own, so it resolves to zero tests and fails broad (the invariant, `:1505-1527`). A changed test file selects only its own nodes (`:1496-1497`), not the test files that import it.
3. **Drift since the capture.** A test file added or changed after the capture has collected nodes the map cannot account for, and `uncontexted-test` fires (`:1445`, `:1453-1459`). A deleted test file leaves contexts that resolve to nothing (`:1440-1452`). Either one makes every run full until the next map.

The issue's Tests line asks that "a change to one module selects that module's tests and the smoke set"; no smoke set exists (grep, section 14).

## 2. Solution

**Body-only or module-level.** For a modified, measured `src/probos` module, `body_only_edit(old, new)` compares the two ASTs with every function body replaced by `pass`, dumped without positions. If they are equal, only function bodies changed, and the map's contexts for the file are the answer. Otherwise, and for an added or unmeasured module, the edit is module-level. The old text comes from `git show <diff base>:<path>`; a side that is missing or cannot be parsed counts as module-level (doubt selects more).

**One hop of importers.** `import_graph` reads every tracked `.py` file's imports by AST: `import a.b`, `from a import b`, relative imports resolved against the file's package, and `import_module` or `__import__` with a constant string. Importing `a.b.c` runs `a` and `a.b` too, so every prefix that is a tracked module is an edge. `module_name` maps a path to the name Python imports: `src/` dropped, `__init__` naming its package. `importer_nodes` adds, for each importer:
- a test file: all its collected nodes;
- a `conftest.py`: every collected node under its directory;
- a `tests/` helper: the helper is followed to the files that import it (it is test-side code, not a hop of its own). A helper nothing imports cannot be related: it may be run by path, as the `fake_*_worker.py` fixtures are;
- a module the map measures: its map contexts;
- anything else (a script, an unmeasured module): it cannot be related.

Any importer that cannot be related, or any tracked `.py` file that cannot be parsed (it may import anything), fails the run broad with `unknown-module`. A **changed test-side file** (a test file or a `tests/` helper) always hops, because the map has no contexts for it. A changed `src/probos` module hops unless its edit is body-only and the map measures it. Two hops are not followed (design answer, decision 1); the nightly is the backstop.

**The drift set.** `drift_test_files(repo, map_base)` lists the test files changed between the map's base and the working tree (`git diff --name-only --no-renames -z <map base>`), which covers merges since the capture and the change itself. Their collected nodes are always selected, are never "unaccounted", and a map context of theirs that resolves to nothing is dropped instead of firing `uncontexted-test`. More than `DRIFT_LIMIT` (150) drift files, or a failed listing, fires `map-stale`. Both are existing rule ids, so `FAIL_BROAD_RULES` and `FIRING_TESTS` do not change.

**The smoke set.** `SMOKE_TEST_FILES` = `tests/test_config.py`, `tests/test_events.py`, `tests/test_runtime.py` (79 test functions together, none marked `process_timing`, none starting a process: grep, section 14). Their collected nodes join every selected run. A smoke file that is not collected adds nothing; a live test pins that each is a tracked test file and that there are at most ten.

**What S1c1 leaves for S1c2, and why the selector stays correct.** S1c2 holds three items:
- **The hub patterns** (`runtime.py`, `startup/*`, `types.py`, `*protocol*.py`, `*event*.py`, `:293-299`) stay in `BLAST_RADIUS_PATTERNS`, so those edits stay full.
- **No `wide-reach` rule**, so a hop that reaches most of the suite (for example a module that `tests/conftest.py` imports, `tests/conftest.py:27-29`) reads `selected` with a superset of the tests, never fewer.
- **`change-deleted` and `change-renamed` still fire for every `.py`** (`:739-757`), tests included, so those changes stay full.

Each item only runs more tests than S1c2 would; none runs fewer. The selector stays shadow-only (no gate, receipt or standing order reads it; `DECISIONS.md` *Shadow-only*).

**`SELECTOR_VERSION` stays `ad-1391.2`.** The map's fields keep their meaning; S1c1 reads the same contexts, measured files and census differently. **The probe does not change.** S1c1 edits no function the probe calls (`parse_name_status`, `matches_any`, `change_findings`, `changed_paths`, `code_findings`, `data_paths`, `classify_data_path`, `is_test_file`, `name_index`, `path_names`), so the probe's output on the pinned window must be **byte-identical** to S2a's (section 8). The probe's conservative column keeps counting an added module and a `tests/` helper as map-dependent: it has no map.

**Size.** About 230 source lines and 330 test lines, within one Builder milestone. It is not split: the hop, the drift set and the smoke set meet in the one selection loop.

**Heavier designs rejected:**
- *Line-level contexts in the map (which lines each test ran), to tell a changed function from its neighbours.* The map stores files per context (`:1678-1686`); changing that is S2b's capture, and a body-only edit already narrows to the file's tests.
- *Following imports transitively.* One hop is the design's bound; transitive closure over `src/probos` would reach most of the suite from any core module.
- *Reading the importers from the name index's parse.* `build_name_index` keeps string literals only; sharing one parse would change `PathNames`, which the probe calls (and would rerun its campaign).

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On S2a's commit, apply P-1 to P-10. Each SEARCH occurs once (section 14). |
| 2 | Builder | Run the focused command (section 6). Record the sha256 of `scripts/select_tests.py` and the test file, then run the mutation campaign (section 7). |
| 3 | Builder | Run S2a's real-tip probe command (S2a, section 8, step 1) and compare the sha256 with S2a's recorded value: **it must be identical** (section 8). Run the smoke timing (section 8). |
| 4 | Builder | Apply P-11 and P-12, regenerate the AD ledger pair (S2a, section 10), and commit with explicit paths: `AD-1391 S1c1: module-level edits hop to their importers; drift and smoke sets (Refs #1968)`. Run `git diff --cached --stat` first. |
| 5 | Orchestrator | One focused check on the frozen candidate (section 6), then the Diff Reviewer (section 11), then B3's gate (S2a, section 9). |

## 4. Builder: may and may not

**May:** wrap lines; adjust comments and docstrings keeping their facts; order the new tests.
**May not:** edit `scripts/selection_probe.py`, its test file, or any function the probe calls (section 2); change `SELECTOR_VERSION`, `BLAST_RADIUS_PATTERNS`, `SELECTOR_SELF_PATTERNS`, `FAIL_BROAD_RULES` or `gate_balance`; change an existing test; stage with `git add -A`. A SEARCH that does not match once, or a probe sha256 that differs from S2a's, is a hard stop for the Architect.

## 5. Implementation

### Section 1: the constants (`scripts/select_tests.py`)

**P-1** (`scripts/select_tests.py`, after `_MIN_PREFIX_SEGMENTS`)

SEARCH:
```
#: A directory literal names the paths under it only from two segments up.
#: ``"docs"`` or ``"tests"`` alone appears in hundreds of files as a path
#: piece; as evidence it would let any of them stand in for the real reader.
_MIN_PREFIX_SEGMENTS = 2
```
REPLACE:
```
#: A directory literal names the paths under it only from two segments up.
#: ``"docs"`` or ``"tests"`` alone appears in hundreds of files as a path
#: piece; as evidence it would let any of them stand in for the real reader.
_MIN_PREFIX_SEGMENTS = 2

#: AD-1391 S1c1 (#1968): test files every selected run includes. They load the
#: configuration, the event types and the runtime, which a regression anywhere
#: tends to break first. ``tests/test_ad1270f_impact_selector.py`` pins that
#: there are at most ten and that each is a tracked test file.
SMOKE_TEST_FILES: tuple[str, ...] = (
    "tests/test_config.py",
    "tests/test_events.py",
    "tests/test_runtime.py",
)
#: AD-1391 S1c1: test files changed since the map's base (the drift set) are
#: always selected. Above this many, the map is too old to select from
#: (``map-stale``).
DRIFT_LIMIT = 150
```

### Section 2: the edit kind, the import graph and the drift set (`scripts/select_tests.py`)

**P-2** (`scripts/select_tests.py`, new functions before the seam section)

SEARCH:
```
# ---------------------------------------------------------------------------
# Seam manifest input
# ---------------------------------------------------------------------------
```
REPLACE:
```
# ---------------------------------------------------------------------------
# Module-level edits, one hop of importers, the drift set (AD-1391 S1c1)
# ---------------------------------------------------------------------------


def blank_bodies(source: str) -> str | None:
    """``source``'s AST with every function body replaced by ``pass``, dumped
    without positions; ``None`` when it cannot be parsed.

    What is left is what runs when the module is imported: imports,
    constants, class bodies, decorators, signatures and defaults.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node.body = [ast.Pass()]
    return ast.dump(tree, include_attributes=False)


def body_only_edit(old: str | None, new: str | None) -> bool:
    """True when ``old`` and ``new`` differ only inside function bodies.

    A missing side (an added or unreadable file) or one that cannot be parsed
    is a module-level edit: doubt selects more.
    """
    if old is None or new is None:
        return False
    before = blank_bodies(old)
    return before is not None and before == blank_bodies(new)


def previous_source(repo_root: Path, revision: str, path: str) -> str | None:
    """``path``'s text at ``revision`` (``git show``), or ``None``."""
    completed = _git(repo_root, "show", f"{revision}:{path}")
    if completed is None or completed.returncode != 0:
        return None
    return completed.stdout


def module_name(path: str) -> str | None:
    """The dotted name Python imports a tracked ``.py`` path as: ``src/``
    dropped, ``__init__`` naming its package. ``None`` when a part is not an
    identifier, so the file cannot be imported by name."""
    if not path.endswith(".py"):
        return None
    parts = path[: -len(".py")].split("/")
    if parts[0] == "src":
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    if not parts or not all(part.isidentifier() for part in parts):
        return None
    return ".".join(parts)


def imported_names(source: str, package: str) -> set[str] | None:
    """Every dotted name ``source`` imports, by AST: ``import``, ``from``
    (relative ones resolved against ``package``), and ``import_module`` or
    ``__import__`` with a constant string. ``None`` when it cannot be parsed.
    A name in a string, a comment or a docstring is never an import."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    aliases = import_aliases(tree)
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".") if package else []
                if node.level - 1 > len(parts):
                    continue
                kept = parts[: len(parts) - (node.level - 1)]
                base = ".".join([*kept, base] if base else kept)
            if not base:
                continue
            found.add(base)
            found.update(
                f"{base}.{alias.name}" for alias in node.names if alias.name != "*"
            )
        elif isinstance(node, ast.Call):
            callee = canonical_callee(render_callee(node.func), aliases)
            first = node.args[0] if node.args else None
            if (
                callee in DYNAMIC_IMPORT_CALLEES
                and isinstance(first, ast.Constant)
                and isinstance(first.value, str)
            ):
                found.add(first.value)
    return found


@dataclass(frozen=True)
class ImportGraph:
    """Which tracked ``.py`` files import which (AD-1391 S1c1).

    ``importers`` maps a file to the files that import it, or a module under
    it; ``unreadable`` lists the files that could not be read or parsed,
    which may import anything.
    """

    importers: dict[str, tuple[str, ...]]
    unreadable: tuple[str, ...]


def import_graph(files: dict[str, str | None]) -> ImportGraph:
    """An :class:`ImportGraph` from each tracked ``.py`` file's text (``None``
    when unreadable). Pure: :func:`build_import_graph` feeds it the working
    tree. Importing ``a.b.c`` runs ``a`` and ``a.b`` too, so every prefix that
    is a tracked module is an edge."""
    modules: dict[str, str] = {}
    for path in sorted(files):
        name = module_name(path)
        if name is not None:
            modules.setdefault(name, path)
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
    helper is followed to the files that import it; one that nothing imports
    cannot be related (it may be run by path). Any other importer (a script,
    a module the map does not measure) cannot be related.
    """
    nodes: set[str] = set()
    unrelated: set[str] = set()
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
            further = graph.importers.get(importer, ())
            if not further:
                unrelated.add(importer)
            pending.extend(further)
        elif importer in measured:
            for context in files_to_contexts.get(importer, ()):
                nodes.update(context_index.get(context, ()))
        else:
            unrelated.add(importer)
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


# ---------------------------------------------------------------------------
# Seam manifest input
# ---------------------------------------------------------------------------
```

### Section 3: the selection (`scripts/select_tests.py`)

**P-3** (`scripts/select_tests.py`, `select`: an unmeasured module is left to the hop)

SEARCH:
```
        if path.startswith("tests/") and path.endswith(".py"):
            continue
        reasons.add("unknown-module")
        if path.startswith(_MEASURED_SOURCE_PREFIX) and path.endswith(".py"):
            details.append(f"unknown-module: {path} is absent from the map")
        else:
            details.append(
                f"unknown-module: {path} cannot be related to any test by the map"
            )
```
REPLACE:
```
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
```

**P-4** (`scripts/select_tests.py`, `select`: keep each changed file's new text)

SEARCH:
```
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
```
REPLACE:
```
    #: AD-1391 S1c1: each changed .py file's new text (``None``: unreadable).
    sources: dict[str, str | None] = {}
    for entry in entries:
        if entry.status == "D" or not entry.path.endswith(".py"):
            continue
        source_path = repo_root / entry.path
        try:
            source = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            sources[entry.path] = None
            findings = code_findings(entry.path, None, str(exc))
        else:
            sources[entry.path] = source
            findings = code_findings(entry.path, source)
```

**P-5** (`scripts/select_tests.py`, `select`: the drift set before the accounting)

SEARCH:
```
    context_index = build_context_index(full)
    resolved: set[str] = set()
    unresolvable: list[str] = []
    for context in sorted(test_map.contexts):
        nodes = context_index.get(context)
        if not nodes:
            unresolvable.append(context)
        else:
            resolved.update(nodes)
    known_uncontexted = set(test_map.uncontexted_tests)
    unaccounted = sorted(set(full) - resolved - known_uncontexted)
```
REPLACE:
```
    context_index = build_context_index(full)
    grouped: dict[str, list[str]] = {}
    for node in full:
        grouped.setdefault(node.split("::", 1)[0], []).append(node)
    files_nodes = {name: tuple(found) for name, found in grouped.items()}

    # AD-1391 S1c1: the drift set. A test file changed since the map's base has
    # nodes the map cannot know and contexts that may no longer resolve: its
    # nodes are always selected, and its contexts are not evidence.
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
    drift_prefixes = tuple(
        f"{name[: -len('.py')].replace('/', '.')}." for name in drift
    )
    drift_nodes = {node for name in drift for node in files_nodes.get(name, ())}

    resolved: set[str] = set()
    unresolvable: list[str] = []
    for context in sorted(test_map.contexts):
        nodes = context_index.get(context)
        if not nodes:
            if not context.startswith(drift_prefixes):
                unresolvable.append(context)
        else:
            resolved.update(nodes)
    known_uncontexted = set(test_map.uncontexted_tests)
    unaccounted = sorted(set(full) - resolved - known_uncontexted - drift_nodes)
```

**P-6** (`scripts/select_tests.py`, `select`: one hop of importers, before the fail-broad return)

SEARCH:
```
        details.extend(
            f"uncontexted-test: seam manifest: {problem}" for problem in seam_errors
        )

    if reasons:
```
REPLACE:
```
        details.extend(
            f"uncontexted-test: seam manifest: {problem}" for problem in seam_errors
        )

    # AD-1391 S1c1: one hop of importers. A changed test-side file always hops
    # (the map measures src/probos only); a changed module hops unless its
    # edit is body-only and the map measures it.
    files_to_contexts = test_map.files_to_contexts()
    hopping: list[str] = []
    for entry in entries:
        if entry.status not in {"A", "M"} or not entry.path.endswith(".py"):
            continue
        if entry.path.startswith("tests/"):
            hopping.append(entry.path)
        elif entry.path.startswith(_MEASURED_SOURCE_PREFIX):
            old = (
                previous_source(repo_root, diff_base, entry.path)
                if entry.status == "M" and entry.path in measured and diff_base
                else None
            )
            if not body_only_edit(old, sources.get(entry.path)):
                hopping.append(entry.path)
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
                f"cannot be parsed and may import {hopping[0]}, "
                f"first={graph.unreadable[0]}"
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
```

**P-7** (`scripts/select_tests.py`, `select`: the drift set and the smoke set join the selection)

SEARCH:
```
    full_set = set(full)
    files_to_contexts = test_map.files_to_contexts()
    selected: set[str] = set(known_uncontexted & full_set)
    selected.update(node for node in crossing if node in full_set)
```
REPLACE:
```
    full_set = set(full)
    selected: set[str] = set(known_uncontexted & full_set)
    selected.update(node for node in crossing if node in full_set)
    # AD-1391 S1c1: the drift set and the smoke set join every selected run.
    # Neither counts as evidence for a changed path (the invariant below).
    selected.update(drift_nodes)
    for name in SMOKE_TEST_FILES:
        selected.update(files_nodes.get(name, ()))
```

**P-8** (`scripts/select_tests.py`, `select`: a changed `.py` path adds its hop)

SEARCH:
```
        if path.endswith(".py"):
            found.update(node for node in full if node.split("::", 1)[0] == path)
```
REPLACE:
```
        if path.endswith(".py"):
            found.update(files_nodes.get(path, ()))
            found.update(hop_nodes.get(path, ()))
```

### Section 4: the tests (`tests/test_ad1270f_impact_selector.py`)

**P-9** (`tests/test_ad1270f_impact_selector.py`, helpers after `_select`)

SEARCH:
```
@pytest.fixture()
def benign(selector: ModuleType, tmp_path: Path):
```
REPLACE:
```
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
```

**P-10** (`tests/test_ad1270f_impact_selector.py`, the S1c1 tests after the test-file-name table)

SEARCH:
```
def test_a_test_file_is_a_pytest_default_name_under_tests(
    selector: ModuleType, path: str, expected: bool
) -> None:
    assert selector.is_test_file(path) is expected
```
REPLACE:
```
def test_a_test_file_is_a_pytest_default_name_under_tests(
    selector: ModuleType, path: str, expected: bool
) -> None:
    assert selector.is_test_file(path) is expected


# ---------------------------------------------------------------------------
# AD-1391 S1c1 (#1968): module-level edits, one hop, the drift and smoke sets
# ---------------------------------------------------------------------------

ALPHA_WITH_BODY = "VALUE = 1\n\n\ndef value():\n    return VALUE\n"
USER_TEST = "from probos.alpha import VALUE\n\n\ndef test_user():\n    assert VALUE\n"
USER_NODE = "tests/test_user.py::test_user"
USER_CONTEXTS = {**BASE_CONTEXTS, "tests.test_user.test_user": ("src/probos/beta.py",)}


def _user_repo(selector: ModuleType, tmp_path: Path):
    """A repo where tests/test_user.py imports src/probos/alpha.py, which has
    a function body; the map's base is that commit."""
    repo, _ = _make_repo(tmp_path)
    head = _commit_main(
        repo, {"src/probos/alpha.py": ALPHA_WITH_BODY, "tests/test_user.py": USER_TEST}
    )
    return repo, _map(selector, repo, head, contexts=USER_CONTEXTS)


def test_a_body_only_edit_selects_the_maps_tests_and_no_importer(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, test_map = _user_repo(selector, tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        "VALUE = 1\n\n\ndef value():\n    return VALUE + 0\n", encoding="utf-8"
    )
    result = _select(selector, repo, test_map, full_nodes=(*FULL_NODES, USER_NODE))
    assert result.verdict == "selected"
    assert result.nodes == (
        "tests/test_alpha.py::test_one",
        "tests/test_alpha.py::test_three",
    )


def test_a_module_level_edit_adds_the_test_files_that_import_it(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, test_map = _user_repo(selector, tmp_path)
    (repo / "src" / "probos" / "alpha.py").write_text(
        "VALUE = 2\n\n\ndef value():\n    return VALUE\n", encoding="utf-8"
    )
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
        "unknown-module: 1 tracked .py file(s) cannot be parsed and may import "
        "src/probos/alpha.py, first=scripts/broken.py"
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
    ("path", "name"),
    [
        ("src/probos/alpha.py", "probos.alpha"),
        ("src/probos/pkg/__init__.py", "probos.pkg"),
        ("tests/fixtures/helper.py", "tests.fixtures.helper"),
        ("tests/ablation/sigma-x.py", None),
        ("README.md", None),
    ],
)
def test_module_name_is_the_name_python_imports(
    selector: ModuleType, path: str, name: str | None
) -> None:
    assert selector.module_name(path) == name


@pytest.mark.parametrize(
    ("old", "new", "body_only"),
    [
        pytest.param(
            "def f():\n    return 1\n", "def f():\n    return 2\n", True, id="function-body"
        ),
        pytest.param("X = 1\n", "X = 1  # note\n", True, id="comment"),
        pytest.param(
            'def f():\n    """A."""\n', 'def f():\n    """B."""\n', True, id="function-docstring"
        ),
        pytest.param(
            "class C:\n    def m(self):\n        return 1\n",
            "class C:\n    def m(self):\n        return 2\n",
            True,
            id="method-body",
        ),
        pytest.param(
            "def f():\n    return 1\n\n\ndef g():\n    return 2\n",
            "def f():\n    x = 1\n    return x\n\n\ndef g():\n    return 2\n",
            True,
            id="shifted-lines",
        ),
        pytest.param("X = 1\n", "X = 2\n", False, id="constant"),
        pytest.param("def f(a=1):\n    pass\n", "def f(a=2):\n    pass\n", False, id="default"),
        pytest.param("@d\ndef f():\n    pass\n", "@e\ndef f():\n    pass\n", False, id="decorator"),
        pytest.param("class C:\n    A = 1\n", "class C:\n    A = 2\n", False, id="class-body"),
        pytest.param("def f(:\n", "def f():\n    pass\n", False, id="old-unparseable"),
        pytest.param(None, "X = 1\n", False, id="added"),
        pytest.param("X = 1\n", None, False, id="new-unreadable"),
    ],
)
def test_body_only_edit(
    selector: ModuleType, old: str | None, new: str | None, body_only: bool
) -> None:
    assert selector.body_only_edit(old, new) is body_only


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


def test_the_smoke_set_is_small_and_names_tracked_test_files(
    selector: ModuleType,
) -> None:
    files = selector.SMOKE_TEST_FILES
    assert 1 <= len(files) <= 10
    assert list(files) == sorted(set(files))
    for name in files:
        assert selector.is_test_file(name), name
        assert (REPO_ROOT / name).is_file(), name
```

## 6. Tests (named) and the focused command

Every new test fails on S2a's code, by reading: each one calls a name S1c1 adds (`SMOKE_TEST_FILES`, `DRIFT_LIMIT`, `drift_test_files`, `import_graph`, `module_name`, `body_only_edit`), or gets today's answer. Today a module-level edit selects no importer; an added module fires `unknown-module`; a changed helper resolves to zero tests; a changed test file selects only itself; an unrelatable importer or an unparseable file changes nothing; a test added or deleted since the capture fires `uncontexted-test`; and a smoke node is not selected. **One test is a control that passes today:** `test_a_body_only_edit_selects_the_maps_tests_and_no_importer`. Its "unrepaired code" is mutant C11, which hops on every edit.

| Test | Property | Kills (at least) |
|---|---|---|
| `test_a_body_only_edit_selects_the_maps_tests_and_no_importer` | body-only: the map's tests, no hop | C1, C11 |
| `test_a_module_level_edit_adds_the_test_files_that_import_it` | module-level: plus the importing test file | C5 |
| `test_an_added_module_is_related_by_the_test_files_that_import_it` | an unmeasured module is hopped, not `unknown-module`; drift covers the new test | C16, C18 |
| `test_a_changed_helper_selects_the_test_files_that_import_it` | test-side files hop | C10 |
| `test_a_changed_test_file_hops_to_the_test_files_that_import_it` | a test file's importers | C10 |
| `test_a_conftest_importer_selects_every_test_under_its_directory` | conftest scope | C6 |
| `test_an_importer_that_cannot_be_related_fails_broad` (3) | script, unimported helper, unmeasured module | C7, C8, C9 |
| `test_a_file_that_cannot_be_parsed_makes_the_importers_unknown` | doubt | C12 |
| `test_the_import_graph_follows_every_import_form` | relative, prefix, constant `import_module`, prose ignored, unreadable | C13, C14, C15, C24, C25 |
| `test_module_name_is_the_name_python_imports` (5) | the name map | C24, C25 |
| `test_body_only_edit` (12) | the blanked comparison | C1 to C4 |
| `test_a_test_added_since_the_capture_is_selected_not_unaccounted` | drift nodes selected, not unaccounted | C18, C19 |
| `test_contexts_of_a_test_file_deleted_since_the_capture_are_dropped` | drift contexts dropped | C17 |
| `test_the_drift_limit` (2) | above the limit is `map-stale`; at it is not | C20 |
| `test_an_unreadable_drift_listing_is_map_stale` | doubt | C21 |
| `test_drift_test_files_reports_a_failed_listing` | the listing's error text | (unit) |
| `test_the_smoke_set_joins_every_selected_run` | smoke nodes selected | C22 |
| `test_the_smoke_set_is_small_and_names_tracked_test_files` | at most ten, sorted, tracked test files | C23 |

Counts: **18 functions, 36 collected** (1+1+1+1+1+1+3+1+1+5+12+1+1+2+1+1+1+1).

**Focused command:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270f_impact_selector.py tests/test_ad1391_selection_probe.py tests/test_ad1391_gate_balance_serial.py tests/test_ad1270e1_config_facade.py -q -n 0 -p no:randomly
```
Expected: all pass. Every existing selector test passes unchanged: `_make_repo`'s files import nothing (`tests/test_ad1270f_impact_selector.py:111-137`), so their module-level edits hop to no importer; their maps' bases already hold their test files, so their drift is empty or covers the test they change.

## 7. Mutation rows

Not run by the Architect. Run M0 first; mutate in place (keep a `.mutbak`), run `tests/test_ad1270f_impact_selector.py -q -n 0 -p no:randomly`, restore. **One campaign of record:** record the sha256 of `scripts/select_tests.py` and the test file first. The probe's campaign is S2a's and is not rerun here: S1c1 changes no function the probe calls, and the probe's output stays byte-identical (section 8). Killed by at least the named tests.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| S1c1-M0 | none | all pass (36 new) |
| S1c1-C1 | `body_only_edit` returns `False` (last line `return False`) | body-only test; `test_body_only_edit` True rows |
| S1c1-C2 | in `blank_bodies`, `node.body = [ast.Pass()]` becomes `pass` | `function-body`, `method-body` |
| S1c1-C3 | `(ast.FunctionDef, ast.AsyncFunctionDef)` becomes `(ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)` | `class-body` |
| S1c1-C4 | `include_attributes=False` becomes `include_attributes=True` | `shifted-lines` |
| S1c1-C5 | in `importer_nodes`, `nodes.update(nodes_by_file.get(importer, ()))` becomes `pass` | module-level test |
| S1c1-C6 | `elif importer.rsplit("/", 1)[-1] == "conftest.py":` becomes `elif False:` | conftest test (the conftest becomes a helper nothing imports) |
| S1c1-C7 | delete `if not further:` and `unrelated.add(importer)` under it | `[a-helper-nothing-imports]` |
| S1c1-C8 | `elif importer in measured:` becomes `elif True:` | `[an-unmeasured-module]`, `[a-script]` |
| S1c1-C9 | the final `else: unrelated.add(importer)` becomes `else: pass` | `[a-script]` |
| S1c1-C10 | in `select`, `if entry.path.startswith("tests/"):` (the hop loop) becomes `if False:` | helper test, test-file hop test |
| S1c1-C11 | `if not body_only_edit(old, sources.get(entry.path)):` becomes `if True:` | body-only test |
| S1c1-C12 | `elif graph.unreadable:` becomes `elif False:` | unparseable test |
| S1c1-C13 | `kept = parts[: len(parts) - (node.level - 1)]` becomes `kept = parts` | graph test (`..alpha` resolves to `probos.pkg.alpha`) |
| S1c1-C14 | `for count in range(1, len(parts) + 1):` becomes `for count in (len(parts),):` | graph test (`__init__` importers) |
| S1c1-C15 | `found.add(first.value)` (constant `import_module`) becomes `pass` | graph test (`tests/test_dynamic.py`) |
| S1c1-C16 | `if path.startswith(("tests/", _MEASURED_SOURCE_PREFIX)):` becomes `if path.startswith("tests/"):` | added-module test |
| S1c1-C17 | `if not context.startswith(drift_prefixes):` becomes `if True:` | deleted-since-capture test |
| S1c1-C18 | `- drift_nodes` deleted from `unaccounted` | added-since-capture test, added-module test |
| S1c1-C19 | `selected.update(drift_nodes)` deleted | added-since-capture test (`new in result.nodes`) |
| S1c1-C20 | `len(drift) > DRIFT_LIMIT` becomes `len(drift) >= DRIFT_LIMIT` | `test_the_drift_limit[2-False]` |
| S1c1-C21 | `if drift_error:` becomes `if False:` | unreadable-drift test |
| S1c1-C22 | the `for name in SMOKE_TEST_FILES:` loop body becomes `pass` | smoke-joins test |
| S1c1-C23 | `SMOKE_TEST_FILES` gains eight more tracked test files (11) | smoke-size test |
| S1c1-C24 | in `module_name`, `if parts[0] == "src":` becomes `if False:` | graph test, `module_name` table |
| S1c1-C25 | `if parts and parts[-1] == "__init__":` becomes `if False:` | graph test, `module_name` table |

## 8. The probe stays byte-identical, and the smoke timing

- **The probe (Builder step 3; the orchestrator again after B3's gate).** Run S2a's real-tip command (S2a, section 8, step 1) on S1c1's candidate. **Accept:** exit 0 and a sha256 identical to the one S2a's Builder recorded and the orchestrator reproduced. A difference means S1c1 changed a projected rule. That is a hard stop for the Architect, with both outputs. This rerun is the S2 gate's evidence on the batch head; its reading cannot differ from S2a's.
- **The smoke timing (Builder step 3, recorded in the build report):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_config.py tests/test_events.py tests/test_runtime.py -q -n 0 -p no:randomly`, with its wall seconds. **Accept:** all pass. The design's target is about 60 s for the set; a serial wall time over 120 s is a hard stop for the Architect (the set is then resized, not this rule).

## 9. Gate and completion

B3's broad gate, its acceptance, the selector's own rule on this change, and the probe rerun after the gate are S2a's section 9. **Scope check** for this slice: `git diff --name-only <S2a's commit>..HEAD` lists exactly `DECISIONS.md`, `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`, `scripts/select_tests.py` and `tests/test_ad1270f_impact_selector.py`. **#1968, when B3 merges:** the orchestrator records S1c1 under the S1c item, with S1c2 named as not a Done-when line (closure list).

## 10. Tracking

**P-11** (`PROGRESS.md`; the SEARCH is S2a's bullet, the one S2a's P-35 adds at the end of AD-1391's entry. Its last sentence names S2a's contract file, which no other line of `PROGRESS.md` names, so it occurs once on S2a's tree, and this bullet follows S2a's inside AD-1391's entry. Revised after S2a's round 1: the draft anchored on the `#1905 F5` heading, which PR #2009 moved)

SEARCH:
```
- **S2a, exact globs, rule 3 under open tracking with child processes, and the probe's S2 column (shadow-only).** A string literal with a wildcard after a `/` now names exactly the paths `fnmatch` matches, not every path under its directory, so the label `"prompts/ad-*.md filenames"` in `scripts/ad_ceiling.py` names no prompt. A map whose open tracking covered Python child processes (the new optional key `data_readers_cover_children`, which S2b's capture is to set) makes a data path that only non-test code names neutral, recorded with that code first, unless it is under `tests/`; without the flag it stays `data-read-by-code`. `SELECTOR_VERSION` is `ad-1391.2`. `scripts/selection_probe.py` adds the `s2` column and its pre-registered gate (`S2-GATE threshold 70%`: above 70% of merges full means S2's capture is not built), and runs git without inherited repository-redirection variables. New tests pin the naming rule's 260-character bound, the git configuration files the probe's tests read, the restoration of their environment, and a counted serial worker without parallel evidence in `--gate-balance`. Contract `prompts/ad-1391-s2a-probe-column-and-exact-globs.md`.
```
REPLACE:
```
- **S2a, exact globs, rule 3 under open tracking with child processes, and the probe's S2 column (shadow-only).** A string literal with a wildcard after a `/` now names exactly the paths `fnmatch` matches, not every path under its directory, so the label `"prompts/ad-*.md filenames"` in `scripts/ad_ceiling.py` names no prompt. A map whose open tracking covered Python child processes (the new optional key `data_readers_cover_children`, which S2b's capture is to set) makes a data path that only non-test code names neutral, recorded with that code first, unless it is under `tests/`; without the flag it stays `data-read-by-code`. `SELECTOR_VERSION` is `ad-1391.2`. `scripts/selection_probe.py` adds the `s2` column and its pre-registered gate (`S2-GATE threshold 70%`: above 70% of merges full means S2's capture is not built), and runs git without inherited repository-redirection variables. New tests pin the naming rule's 260-character bound, the git configuration files the probe's tests read, the restoration of their environment, and a counted serial worker without parallel evidence in `--gate-balance`. Contract `prompts/ad-1391-s2a-probe-column-and-exact-globs.md`.
- **S1c1, module-level edits hop to their importers; the drift and smoke sets (shadow-only).** A changed module whose edit stays inside function bodies (its AST with every body blanked is unchanged) selects the map's tests for it. Any other edit, or an added or unmeasured module, also selects one hop of importers: the test files that import it, every test under a `conftest.py` that imports it, the map's tests of a measured module that imports it; a `tests/` helper is followed to its own importers. An importer that cannot be related (a script, an unmeasured module, a helper nothing imports) or a tracked `.py` file that cannot be parsed makes the run full. A changed test file or helper always hops. Test files changed since the map's base are always selected and their stale contexts dropped (above 150, `map-stale`), and `tests/test_config.py`, `tests/test_events.py` and `tests/test_runtime.py` join every selected run. The hub patterns, `wide-reach` and the narrowed deletion and rename rules (S1c2) are not built; each only keeps runs fuller. Contract `prompts/ad-1391-s1c1-module-level-edits.md`.
```

**P-12** (`DECISIONS.md`; the same anchor as S2a's P-36)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S1c1: a module-level edit hops once.* An edit is body-only when the module's AST with every function body blanked is unchanged; then the map's contexts for the file suffice. Any other edit runs code at import time, which no test context records, so the files that import the module are added, one hop. Two hops are not followed; the nightly is the backstop.
- *S1c1: an importer the map cannot relate is doubt.* A script, a module the map does not measure, or a `tests/` helper that nothing imports (it may be run by path) makes the run full, as does a tracked `.py` file that cannot be parsed. Test-side files always hop, because the map measures `src/probos` only.
- *S1c1: drift since the capture is selected, not fatal.* Test files changed since the map's base are always selected and their stale contexts are not evidence, so a test added after the capture no longer makes every run full until the next map. Above 150 such files the map is `map-stale`.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

Then regenerate the AD ledger pair as S2a's section 10 says.

## 11. Diff Reviewer: properties to verify

Do not review the probe: it is unchanged by construction, and section 8 proves it.
- **(a) Body-only.** True only when the blanked ASTs are equal; any missing or unparseable side, an added file, or an unmeasured module is module-level.
- **(b) The hop.** Exactly one hop from the changed file, except through `tests/` helpers; each importer kind maps as section 2 says; an unrelatable importer or an unparseable tracked file adds `unknown-module` with its detail; rules still accumulate (the hop runs even when another rule already fired).
- **(c) Drift.** Drift files are test files changed between the map's base and the working tree; their nodes are selected and excluded from "unaccounted"; only their own unresolved contexts are dropped; a failed listing or more than `DRIFT_LIMIT` is `map-stale`.
- **(d) The invariant holds.** Drift and smoke nodes never count as a changed path's evidence; a path whose own nodes, contexts and hop are empty still fails broad.
- **(e) Scope.** No change to the probe or any function it calls, `SELECTOR_VERSION`, the tiers, `FAIL_BROAD_RULES`, `capture_map` or `gate_balance`; no existing test changed.

Consumers that must accept it: `run_shadow` and the shadow ledger (the report's keys are unchanged); S3b's `--select` (it reads `nodes`); the probe (byte-identical).

## 12. What this does NOT change

The hub patterns, `wide-reach` and the narrowed `change-deleted`/`change-renamed` (S1c2); the map's schema and `SELECTOR_VERSION`; the probe and its tests; rule 3 and S2a's flag; `--gate-balance`; any gate, receipt or standing order.

## 13. Acceptance criteria

1. P-1 to P-12 each match once on S2a's commit.
2. The focused command passes; the selector file gains 36 collected.
3. The campaign of section 7 kills every row as stated, on the committed files, with both sha256 values recorded.
4. Section 8: the probe's sha256 equals S2a's, and the smoke set passes in at most 120 s serially (wall seconds recorded).
5. `gen_ad_ledger.py --check` exits 0 and `tests/test_ad1184_ad_ledger.py` passes.
6. The scope check of section 9 lists exactly the six paths named there.
7. Section 11's properties hold.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-01, at `6df942d8`)

| Claim | Command | Hit |
|---|---|---|
| blobs and line endings | `git rev-parse HEAD:<file>`; `git ls-files --eol` | as in the header; `i/lf w/crlf` |
| the map stores files per context | read `scripts/select_tests.py:1671-1719` | `contexts_by_lineno`, non-empty contexts only; `measured` filtered to `src/probos/` |
| unmeasured modules today | read `:1386-1401` | `unknown-module: {path} is absent from the map` |
| a path's evidence today | read `:1482-1503` | contexts, or a test file's own nodes; data readers |
| the invariant | read `:1505-1527` | `resolved to zero tests` |
| unaccounted and unresolvable | read `:1435-1459` | `uncontexted-test` both ways |
| rules accumulate | read `:40-46` | "one run reports every rule that fired" |
| AST helpers to reuse | read `:580-618`, `:316-318` | `import_aliases`, `render_callee`, `canonical_callee`, `DYNAMIC_IMPORT_CALLEES` |
| `_git`, `tracked_files` | read `:401-443` | `check=False`; `None` on failure |
| change kinds | read `:739-757` | `.py` delete or rename fires broad |
| hub patterns | read `:293-299` | five, marked for S1c |
| probe's selector calls | read `scripts/selection_probe.py:253-369` | `path_names`, `name_index`, `matches_any`, `change_findings`, `changed_paths`, `code_findings`, `data_paths`, `classify_data_path`, `is_test_file`, `parse_name_status` |
| no smoke set or drift limit | grep `SMOKE\|DRIFT` in `scripts/select_tests.py` | none |
| the smoke files | `git ls-files tests/test_config.py tests/test_events.py tests/test_runtime.py` | all tracked |
| their size and marks | grep `def test_` count; grep `process_timing\|subprocess\|sleep(` | 17 + 33 + 29 functions; none |
| root conftest imports | grep `^(from\|import) (probos\|tests)` in `tests/conftest.py` | `:27-33` (registry, spawner, config, four fixtures) |
| helpers are imported as `tests.` | grep `^\s*(from\|import) (tests\.fixtures\|fixtures)\b` in `tests/` | 164 occurrences in 112 files |
| synthetic repo | read `tests/test_ad1270f_impact_selector.py:79-191` | `_git`, `_commit`, `_make_repo`, `_map(contexts=...)`, `_select`, `benign` |
| tests that edit modules with no importers | read `:198-330`, `:356-505`, `:620-669`, `:1141-1174`, `:1328-1342`, `:2563-2587` | unchanged under S1c1 (section 6) |

**Each SEARCH occurs once at `6df942d8`, and S2a does not touch it:** P-1 `select_tests.py:357-360` (S2a's P-2 ends at `:356`); P-2 `:984-986`; P-3 `:1393-1401`; P-4 `:1403-1412` (`source_path = repo_root / entry.path` once at `:1406`); P-5 `:1435-1445`; P-6 `:1466-1470` (`if reasons:` once at `:1470`); P-7 `:1482-1485` (`files_to_contexts = test_map.files_to_contexts()` once at `:1483`); P-8 `:1496-1497`; P-9 `tests/test_ad1270f_impact_selector.py:185-186`; P-10 `:1038-1041` (S2a's P-32 inserts after `:1024`); P-11 and P-12 (revised 2026-12-02, at R): P-11's SEARCH is S2a's P-35 bullet, which occurs nowhere at R (`grep -c "ad-1391-s2a-probe-column-and-exact-globs" PROGRESS.md` is 0) and once after S2a's P-35, at `PROGRESS.md:35` right after S4c's bullet (`:34`) and before the `#1905 C1` heading, so S1c1's bullet lands at `:36`, the end of AD-1391's entry. P-12's SEARCH is `- *Shadow-only.*` (`DECISIONS.md:103` at R, once), the last bullet of AD-1391's decisions, which S2a's P-36 keeps once and last, so S1c1's decisions follow S2a's inside the entry. The five code and test blobs are unchanged from `6df942d8`, so the line numbers above stand.

## 15. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| no smoke set, drift limit, import graph or body-only helper exists | grep `SMOKE\|DRIFT\|import_graph\|body_only\|module_name` in `scripts/select_tests.py` | none | yes |
| no existing test asserts the removed detail `is absent from the map` | grep in `tests/` | none (only `resolved to zero tests` at `:647`, `:773`, `:795`, `:1157`) | yes |
| the probe calls nothing S1c1 changes | the call list in section 14 against P-1 to P-8 | `select` is not called by the probe | yes |
| nothing else imports the selector | `test_no_runtime_module_imports_the_selector` (`:2481`) | the guard exists | yes |

**Not verified:** that the tests pass and the rows die (no pytest in a drafting call); the smoke set's wall time (section 8 measures it); the live hop's cost (reading and parsing every tracked `.py` file once per hopping run, as `build_name_index` already does for data paths).

## 16. Prior Art and Blind Spots

Date used: 2026-12-01; `docs/research/reference-projects.md` lists no test-selection project, so no overdue row applies.
- **pytest-testmon** fingerprints executed code by method and treats a change that alters a method's signature as a change to its class and module, so every user of the module reruns ([PyPI](https://pypi.org/project/pytest-testmon)). **Adapted:** body-only versus module-level is the same split, decided by AST because the map holds files, not blocks.
- **Bazel/Buck-style reverse dependencies** are transitive. **Rejected** for the one-hop bound (section 2, rejected designs).

**Blind spots:**
1. **Two hops.** A module `A` that re-exports `B`'s constant at import time, used by tests of `C` that import only `A`, is two hops from `B`. The nightly is the backstop (design answer, decision 1).
2. **Path-run code.** A module loaded by path (`spec_from_file_location`, the scripts the tests load) has no import edge. A `scripts/` file is still `unknown-module` when it changes (P-3 keeps that), and a script that imports a changed module makes the hop doubt.
3. **A wide hop reads `selected`.** A module-level edit to anything `tests/conftest.py` imports selects every test under `tests/`. That is correct and equals the full suite; S1c2's `wide-reach` is to label it full.
4. **A helper both imported and run by path** is followed only through its importers. The tests that run it by path are missed unless they also import it or the map relates them; the nightly is the backstop.
5. **Untracked files** neither import nor drift (git lists tracked files only), as the selector's docstring already states (`:76-79`).

## 17. Review history (append-only)

- **Draft (2026-12-01, about 19:30Z).** Drafted by `claude-architect` (headless) at `6df942d8`, slice 2 of batch B3, to build after S2a on PROCEED. Not run: pytest, the mutation rows, the probe, the smoke timing.
- **Revision (2026-12-02, after S2a's round 1).** P-11 now anchors on S2a's P-35 bullet, so S1c1's bullet follows S2a's at the end of AD-1391's entry (the draft's `#1905 F5` anchor had moved under PR #2009's `#1905 C1` entry: S2a finding 2). P-12 unchanged (its anchor is inside AD-1391's entry). Base restated as R. No code or test pair changed.
