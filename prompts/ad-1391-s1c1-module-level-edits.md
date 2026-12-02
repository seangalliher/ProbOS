# AD-1391 S1c1 (#1968): changed modules and test-side files hop once to their importers; the drift set and the smoke set

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (P-11's anchor after S2a's round 1; the base is R; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (the smoke set drops `tests/test_runtime.py` after the smoke-timing hard stop; row C23; the campaign rule; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (S2a's round 2: the anchor summaries name P-11's and P-12's dependence on S2a, the chain to C0c, and the scope check against the commit's own parent; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (S1c1's review round 1: F1 to F5 repaired, F6 recorded; body-only narrowing removed; the base is main after B3a; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (S1c1's review round 2: loader recognition is a closed list with a may-analysis of bindings, a wildcard is an edge to every direct submodule, `package` deleted from `dynamic_import_names`; F4 recorded for S2b; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (S1c1's review round 3 and the brake: a wildcard is doubt, a name the graph cannot place is no target, the loader-identity and edge-containment wording corrected, executed Python rows for every import-system statement, blind spots 10 to 12, item S1c1-R2; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (S1c1's review round 4 and the second brake: `ImportGraph.ambiguous`, global doubt while any tracked file is ambiguous, blind spot 12 closed, PY-16 and PY-17, the campaign rule after round 4, round 5's stop rule; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (the third brake after S1c1's review round 5: R5-F1's sentences narrowed to what PY-17 shows, PY-18, blind spot 13, the narrowed guarantee; no code, test or tracker change; section 17)

**File in the repository:** `prompts/ad-1391-s1c1-module-level-edits.md`. Batch **B3b** of AD-1391 part 1. B3 was split on 2026-12-02: B3a (the record commit R, the prompt-only C0b and C0c, and S2a's commit `74fa1b4c`) is gated and merged alone; S1c1 follows in its own batch on `main` after B3a merges, **only if S2a's S2 gate read PROCEED** (S2a, section 8). B3b's broad gate and completion are this prompt's section 9.
**Status:** ready to build after B3a merges. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, and never use a release word. **Number:** none allocated.
**What it builds:** the first half of S1c (design answer, decision 1; S1 contract `prompts/ad-1391-s1-selector-v2-rules.md:80`; the probe reading, decision 4): one hop of importers for every changed module and test-side file, `SMOKE_TEST_FILES`, and the drift set. **Body-only narrowing is not built** (removed after round 1, section 2; deferred until a capture keeps import-time lines). **S1c2** (deleting the hub patterns together with the wide-reach rule that replaces them, and the narrowed deletion and rename rules) is not built here and is not a Done-when line (the closure list, "Not Done-when lines").
**Base:** `main` after B3a merges. That main's tree equals S2a's commit tree (`c68cfa33`), so the pairs apply to S2a's blobs: `scripts/select_tests.py` `b1f62f8028d64dcfe85c8dcc8e951d97ff49add7`, `tests/test_ad1270f_impact_selector.py` `2c8ec0c10e8484a48f6d0b3b2d757265d03aa21d`, `PROGRESS.md` `f32c2a437e196191313393630e72fe2499885964` and `DECISIONS.md` `3e0b3a185deaf195376cbac67a27b2704c3ee272`. **S1c1's commit's parent is that main**, or a prompt-only commit on it that carries this revision of the prompt (a prompt-only commit changes none of the four blobs). If any of the four blobs on that main differs from these (another merge since B3a), the oracle re-applies the pairs there before the build, and a SEARCH that does not occur once is a hard stop for the Architect. Before S2a, at R = `282d867e16dc4543a5b1141da0b1363815d62e72` and at C0c, the blobs were `scripts/select_tests.py` `4c4f6ff904ee33427941b4fa38bb249026606e38` and the test file `70734539785c8430c3cf120c0a132b069a96f446`, as at the draft's `6df942d8`, and `PROGRESS.md` `2f557e6d7409405e45429da0b3f94d22390edc01` and `DECISIONS.md` `8fd8630fe862d64f976f38fbfc7360190fbc6274`. **Each SEARCH depends on S2a in one of three ways (section 14):** P-1 to P-3 and P-5 to P-10 occur once at `6df942d8`, R and C0c and overlap no region S2a changes, so each matches once on S2a's tree too; **P-11's SEARCH is the bullet S2a's P-35 adds**, so it occurs nowhere before S2a (0 times at `6df942d8`, R and C0c) and once on S2a's tree; P-12's SEARCH, the `- *Shadow-only.*` line, is also S2a's P-36 SEARCH, and P-36 re-emits it once as its last line, so it occurs once before and after S2a. **P-4 is withdrawn** (round 1: it kept each changed file's text for the body-only check, which is removed). Apply S1c1 on S2a's tree only.
**Estimated tests:** `tests/test_ad1270f_impact_selector.py` gains 35 functions, **74 collected** (revised after round 4, from 33 and 71; after round 3, from 30 and 65; after round 2, from 25 and 44). No existing test changes.
**Line endings:** both edited code files are `i/lf w/crlf`; the blocks are LF, so match after normalising. ASCII only.

---

## 1. Problem

The map (`capture_map`, `scripts/select_tests.py:1592-1719`) records, per test context, the `src/probos` files whose lines the test executed. Three cases it cannot see make the selector fall back, or select too little:

1. **Import-time code.** A change to a constant, a class body, a decorator or a default runs when the module is imported, which no test context records (coverage gives import-time lines an empty context: `:1680-1683` keeps only non-empty ones). Today a changed measured module selects its map contexts only (`:1494-1495`), so a module-level edit misses the tests that import the module. A module the map does not measure (added since the capture, or run by no test) fires `unknown-module` (`:1395-1397`).
2. **Test-side code.** The map measures `src/probos` only (`:1673-1677`). A changed `tests/` helper has no context and no node of its own, so it resolves to zero tests and fails broad (the invariant, `:1505-1527`). A changed test file selects only its own nodes (`:1496-1497`), not the test files that import it.
3. **Drift since the capture.** A test file added or changed after the capture has collected nodes the map cannot account for, and `uncontexted-test` fires (`:1445`, `:1453-1459`). A deleted test file leaves contexts that resolve to nothing (`:1440-1452`). Either one makes every run full until the next map.

The issue's Tests line asks that "a change to one module selects that module's tests and the smoke set"; no smoke set exists (grep, section 14).

## 2. Solution

**Every changed module hops once (revised after round 1).** An added or modified `.py` file under `src/probos/` (measured or not) or under `tests/` keeps its own evidence (the map's contexts, or a test file's own nodes) and adds one hop of importers. The draft narrowed a function-body-only edit (the AST with every function body blanked unchanged) to the map's contexts. Round 1 (F3) showed that this is unsound: a module may call its own function at import (`RULES_SHA256 = hashlib.sha256(canonical_json(RULES_V1)).hexdigest()`, `src/probos/skills/violin/performer.py:112`, calls `canonical_json` from `:106`), an importer may call it at its own import, and coverage records import-time lines under the empty context, which the capture drops (`if context:`, `select_tests.py:1720` on S2a's tree). The AST can over-approximate which bodies run at import only by names, with holes (computed names, decorators and metaclasses defined elsewhere, callbacks), so the shortcut is removed, not patched. Body-only narrowing can return exactly once a capture keeps each measured file's import-time lines (section 16, deferred). Every hop builds the import graph, which reads every tracked `.py` file once (about 20 s on the real tree, measured by the round-1 reviewer); the draft's `git show` of the old text is gone.

**One hop of importers.** `import_graph` reads every tracked `.py` file's imports by AST:
- `import a.b` and `from a import b`, with relative imports resolved as Python resolves them (`resolve_relative`; a level above the top-level package imports nothing);
- loader calls whose name is a constant (`dynamic_import_names`): positional or `name=`; a relative `import_module` name with a constant `package`; `__import__` with level 0 and a constant `fromlist`, each listed name an edge to the submodule it may load;
- a wildcard, `from a import *` (absolute or relative) or `"*"` anywhere in a constant `fromlist`, makes its file **doubt** (revised after round 3). What it loads is what `a.__all__` names at run time, which may be a deeper module (`__all__ = ["deep.leaf"]` loads `a.deep.leaf` in the same call: PY-2), or nothing beyond `a` when `a` is not a package (PY-4, PY-10). The AST cannot bound that, and round 3 disproved both bounds of round 2's edge rule (R3-F1: the target need not be a package; R3-F2: `__all__` may be dotted). The static check runs before `resolve_relative`, so a relative wildcard above the top-level package is doubt too. The tree holds 0 wildcards (section 15), so no real hop changes.

**Which calls are loader calls (revised after round 2: a closed list).** The graph does not reuse the probe-facing detector's flat alias table (`import_aliases`, `canonical_callee`, `DYNAMIC_IMPORT_CALLEES`): that table keeps one target per name, the last one `ast.walk` meets in any scope, so a function-local `from math import floor as load` hides a module-level loader `load` (round 2, F3), and it knows two spellings (F2). The graph runs its own **may-analysis** (`loader_bindings`), which leaves those shared helpers and the probe untouched:
- **Spellings** (`_GRAPH_LOADERS`): `importlib.import_module`; the builtin loader as `__import__`, `builtins.__import__` or `importlib.__import__`. `importlib.__import__` is `importlib._bootstrap.__import__`, a Python function, not the builtin object; it takes the same five parameters (`name, globals=None, locals=None, fromlist=(), level=0`), so the graph reads it with the builtin's parameter list (PY-1, PY-12; corrected after round 3, R3-F4).
- **Binding sources**, every scope at once, a name keeping every target it may have: `import a.b` (binds `a`) and `import a.b as c`; an absolute `from m import n [as c]`; `NAME = <dotted reference>`, `NAME: T = <dotted reference>` and `(NAME := <dotted reference>)` whose reference may be a loader or a loader's module (`importlib`, `builtins`), followed through each other to a fixpoint. A head is also always read as written, so a builtin shadowed in one scope stays the builtin elsewhere. `from m import *` is no longer a binding source (revised after round 3): its file is doubt, so what it binds cannot change the graph.
- **A call is a loader call** when any spelling its head may stand for is in `_GRAPH_LOADERS`; each loader kind it may be is resolved, and any unresolvable one makes the file doubt. **Over-approximation adds edges or makes a file doubt** (corrected after round 3, R3-F3): a newly recognised call that cannot be resolved exactly makes its file doubt, which drops that file's other edges and fails every hop broad, so the graph's edges do not contain round 2's on every input. **An edge Python does not take is false evidence:** the selector reads any importer as evidence, so a false edge can turn a fail-broad into a narrow `selected` run that leaves out failing tests (R3-F1). A false edge is allowed only inside a named blind spot with a census in the tree: a non-loader called through a name that may be a loader (blind spot 10, 0 today). (Blind spot 12, an ambiguous file's relative imports, is closed after round 4: while any tracked file is ambiguous, every hop is doubt.) **The guarantee (narrowed at the third brake, after round 5):** one hop where the graph can place and read every name; every known incompleteness is a named blind spot with a census (section 16), and the nightly is the backstop.
- **Not recognised (blind spot 8, section 16):** a loader reached any other way: passed as an argument (`functools.partial`, `map`), through `getattr` or a subscript, a tuple target, a parameter, a re-export from another module, `__builtins__`, private loaders such as `importlib._bootstrap._gcd_import`. The tree holds 5 such references today, all save-and-wrap of `builtins.__import__` in tests, each passing a computed name on, so the graph would not follow them even if it saw them (section 14). Making each one doubt would make the test files holding them unreadable and so every hop full (option C of round 2, rejected).

A loader call with a constant name that the graph cannot resolve exactly (a computed `package`, `fromlist` or `level`, an unpacked argument, an unknown keyword) makes its file doubt, like a file that cannot be read or parsed: it may import anything, so every hop fails broad. **A computed name is not followed** (blind spot 6, section 16). No static graph can follow it, and a changed file holding one already fires `dynamic-import` (`select_tests.py:624-649`) when the call is spelled `import_module` or `__import__` (that rule keeps its two spellings; blind spot 8). Counting such files as importers of every module would make every hop the whole suite, because `tests/conftest.py:30` imports `tests/fixtures/abortive_self_pipe.py`, whose `:97` is one (22 such call sites today, section 14).

Importing `a.b.c` runs `a` and `a.b` too (PY-14), so every prefix that is a tracked module is an edge. `module_name` maps a path to the name Python imports it by from the two source roots the graph models, the repository root and `src/`: `src/` dropped, `__init__` naming its package. A part need not be an identifier (`importlib.import_module("tests.test_support-lib")` imports `tests/test_support-lib.py`), but a part holding a dot cannot be named, though such a file may still be imported by name from another source root (blind spot 13, PY-18).

**A name the graph cannot place is no target, and makes every hop doubt (added after round 3; revised after round 4).** `import_graph` groups the tracked files by `module_name`. A dotted name is **ambiguous** when:
- two or more tracked files map to it (`pkg/a.py` and `src/pkg/a.py` are both `pkg.a`; Python loads one file for the name, decided by `sys.path`, which the graph does not model: PY-11 shows `pkg/a.py` with only the root on the path); or
- a proper prefix of it is the name of a tracked file that is not an `__init__.py`. Beside `plain/child.py` with no `plain/__init__.py`, `plain.py` is a module, not a package: `from plain import child` loads no `plain/child.py` (PY-3, PY-13), and `from plain import *` loads no child (PY-4). Beside `plain/__init__.py`, the package wins over `plain.py` (PY-5), `from probos.plain.child import VALUE` loads `plain/child.py` (PY-16), and the name `plain` then has two owners anyway.

`import_graph` computes the set of ambiguous names once. `modules`, the map from a dotted name to its target file, keeps only the names not in it, so `importers` holds no edge to an ambiguous file (no first-owner false edge, R3-F1's class). **Every file whose name is ambiguous is listed in `ImportGraph.ambiguous` (sorted), and while any tracked file is ambiguous, every hop is doubt (`unknown-module`), whatever other evidence a path has** (revised after round 4; `select`'s `elif graph.ambiguous:`, P-6, after `graph is None` and `elif graph.unreadable:`, so a tree with both reports one `unknown-module` detail). Round 3's amendment rested the guarantee on the missing edge instead, and on the selector's invariant (`resolved to zero tests`), which fires only when a changed path has no evidence at all. A measured ambiguous file keeps its map contexts, so its change read `selected` and left out a test that imports its constant (round 4, R4-F1). The doubt is a reason, returned before any evidence is counted; nothing decides what an ambiguous name means. The rule replaces round 2's `modules.setdefault(name, path)` over sorted paths, which kept `plain.py` for the name `plain` (`.` sorts before `/`) and so gave the module file the package's importers. `package`, the anchor for a file's own relative imports, is computed as before from the file's own name, ambiguous or not; any edge that reading gets wrong exists only while the global doubt holds (blind spot 12, closed). The real tree holds 0 ambiguous files (3168 tracked `.py`, 3168 distinct names, none without a name: the orchestrator's census, section 15), so `ambiguous` is `()` and no real hop changes.

`importer_nodes` adds, for each importer:
- a test file: all its collected nodes;
- a `conftest.py`: every collected node under its directory;
- a `tests/` helper: the helper is followed to the files that import it (it is test-side code, not a hop of its own). A helper from which no test file, `conftest.py` or other non-helper importer can be reached through helpers cannot be related: nothing imports it, or only helpers that lead nowhere (a closed import cycle), so it may be run by path, as the `fake_*_worker.py` fixtures are;
- a module the map measures: its map contexts;
- anything else (a script, an unmeasured module): it cannot be related.

Any importer that cannot be related, any tracked `.py` file that is doubt, or (after round 4) any tracked `.py` file whose name is ambiguous, fails the run broad with `unknown-module`. Two hops are not followed (design answer, decision 1); the nightly is the backstop.

**The drift set.** `drift_test_files(repo, map_base)` lists the test files changed between the map's base and the working tree (`git diff --name-only --no-renames -z <map base>`), which covers merges since the capture and the change itself. Their collected nodes are always selected and are never "unaccounted". A map context that resolves to nothing is dropped instead of firing `uncontexted-test` only when its owner is a drift file: `context_owner` finds the one test file, among the collected ones and the drift set, whose dotted name prefixes the context. A context two files could own (`tests/test_group.py` and `tests/test_group.test_nested.py` both prefix `tests.test_group.test_nested.test_x`) has no owner and still fires (round 1, F2). More than `DRIFT_LIMIT` (150) drift files, or a failed listing, fires `map-stale`. Both are existing rule ids, so `FAIL_BROAD_RULES` and `FIRING_TESTS` do not change.

**The smoke set.** `SMOKE_TEST_FILES` = `tests/test_config.py`, `tests/test_events.py` (50 test functions together, 17 + 33, 101 collected; none marked `process_timing`, none starting a process, none building a `ProbOSRuntime`: grep, section 14; about 4 s serial, measured). Their collected nodes join every selected run. `tests/test_runtime.py` is not in the set (revised 2026-12-02): it builds a real `ProbOSRuntime` per test and was about 98% of a measured 205 s serial three-file run, over the 120 s limit of section 8; edits to `src/probos/runtime.py` and `src/probos/startup/*` already run full (`select_tests.py:295-296`), and a chain two hops from the runtime is the nightly's. A smoke file that is not collected adds nothing. A live test pins that there are at most ten and that each is an existing test file; that each is tracked is not pinned (item S1c1-R1, recorded, section 9).

**What S1c1 leaves for S1c2, and why the selector stays correct.** S1c2 holds three items:
- **The hub patterns** (`runtime.py`, `startup/*`, `types.py`, `*protocol*.py`, `*event*.py`, `:293-299`) stay in `BLAST_RADIUS_PATTERNS`, so those edits stay full.
- **No `wide-reach` rule**, so a hop that reaches most of the suite (for example a module that `tests/conftest.py` imports, `tests/conftest.py:27-33`) reads `selected` with a superset of the tests, never fewer.
- **`change-deleted` and `change-renamed` still fire for every `.py`** (`:739-757`), tests included, so those changes stay full.

Each item only runs more tests than S1c2 would; none runs fewer. The selector stays shadow-only (no gate, receipt or standing order reads it; `DECISIONS.md` *Shadow-only*).

**`SELECTOR_VERSION` stays `ad-1391.2`.** The map's fields keep their meaning; S1c1 reads the same contexts, measured files and census differently. **The probe does not change.** S1c1 edits no function the probe calls (`parse_name_status`, `matches_any`, `change_findings`, `changed_paths`, `code_findings`, `data_paths`, `classify_data_path`, `is_test_file`, `name_index`, `path_names`), so the probe's output on the pinned window must be **byte-identical** to S2a's (section 8). The probe's conservative column keeps counting an added module and a `tests/` helper as map-dependent: it has no map.

**Size.** About 360 source lines and 820 test lines (revised after round 4, from 345 and 730: one field, the ambiguous set and its tuple, one `elif` with its detail, about 15 source lines; one test parameter, two test assertions and two select-level tests, about 90 test lines; still one Builder milestone, all inside P-2, P-6 and P-10; revised after round 3, from 340 and 670; after round 2, from 260 and 490; round 1 had raised them from 230 and 330), within one Builder milestone: round 2 adds two pure helpers, two constants and five pure-function or synthetic-repo tests, all inside P-1, P-2 and P-10; round 3's repair deletes the `children` map, the wildcard block and the star binding (leftovers once a wildcard is doubt), adds two star checks and the ambiguity rule (about 15 lines), and changes three tests and adds three, all inside the same pairs. It is not split: the hop, the drift set and the smoke set meet in the one selection loop, and `files_nodes` (P-5) feeds all three. A forced split would cut S1c1a = the graph and the hop (P-2 without `drift_test_files` and `context_owner`, P-3, P-6, P-8, with `files_nodes` moved into it) from S1c1b = drift and smoke (P-1, P-5, P-7); the oracle would need two pair lists applied in order on the same base. Not recommended.

**Heavier designs rejected:**
- *Line-level contexts in the map (which lines each test ran), to tell a changed function from its neighbours.* The map stores files per context (`:1678-1686`); changing that is S2b's capture.
- *Name-based import-time reachability (a changed function counts as module-level when the import-time code of its module or of an importer names it, closed over function bodies), to keep body-only narrowing.* A heuristic with holes, each a likely review finding; the exact answer is the capture's import-time lines (section 16).
- *Counting every file with a computed dynamic-import name as an importer of every module.* Every hop would be the whole suite (`tests/conftest.py:30`, `tests/fixtures/abortive_self_pipe.py:97`).
- *Following imports transitively.* One hop is the design's bound; transitive closure over `src/probos` would reach most of the suite from any core module.
- *Scope-exact name resolution (a symbol table per function, class and comprehension, with `global`, `nonlocal` and flow order) for loader bindings (round 2).* Exact where the may-analysis over-approximates, at several times the code. The over-approximation can add a false edge (blind spot 10; corrected after round 3, which disproved "only adds edges"), but the tree holds no name bound to two targets of which one is a loader (section 14), so the cost buys nothing today.
- *Reading `__all__` by AST to bound a wildcard (round 3).* `__all__` may be computed or dotted (PY-2), and the target may not be a package (PY-4, PY-10); doubt is exact about what the graph knows and costs nothing today (0 wildcards).
- *Modelling `sys.path` to choose between two files with one name (round 3).* It needs the run's path order, which differs between pytest, scripts and installed packages; 0 ambiguous names today.
- *Per-path doubt: doubt only when a hopping path is itself ambiguous (round 4 brake, option B).* More `select` logic, and it leaves blind spot 12 open: an ambiguous importer's relative imports are read against a name Python may not import it under (PY-3), so an edge to an unambiguous changed path can be wrong.
- *Keep round 3's exclusion as the guarantee (round 4 brake, option C).* A missing edge is not doubt: a measured ambiguous file keeps its map contexts and reads `selected` without its importers (R4-F1), while global doubt costs nothing today (0 ambiguous of 3168 files).
- *Fixing round 2 in the shared helpers (`import_aliases`, `canonical_callee`, `DYNAMIC_IMPORT_CALLEES`).* `dynamic_import_sites` and the probe call them, so the probe's output and campaign would be at stake.
- *Reading the importers from the name index's parse.* `build_name_index` keeps string literals only; sharing one parse would change `PathNames`, which the probe calls (and would rerun its campaign).

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On main after B3a (S2a's tree), apply P-1 to P-3 and P-5 to P-10 (P-4 is withdrawn). Each SEARCH occurs once (section 14). |
| 2 | Builder | Run the focused command (section 6). Record the sha256 of `scripts/select_tests.py` and the test file, then run the mutation campaign (section 7: after round 4, M0 and the 10 rows of the rerun (5) and new (5) lists; the stand list stands by section 7's proofs; the void list is not run). |
| 3 | Builder | Run S2a's real-tip probe command (S2a, section 8, step 1) and compare the sha256 with S2a's recorded value: **it must be identical** (section 8). Run the smoke timing and the real-tree graph check (section 8). |
| 4 | Builder | Apply P-11 and P-12, regenerate the AD ledger pair (S2a, section 10), and commit with explicit paths: `AD-1391 S1c1: changed modules hop once to their importers; drift and smoke sets (Refs #1968)`. Run `git diff --cached --stat` first. |
| 5 | Orchestrator | One focused check on the frozen candidate (section 6), then the Diff Reviewer (section 11), then B3b's gate (section 9). |

## 4. Builder: may and may not

**May:** wrap lines; adjust comments and docstrings keeping their facts; order the new tests.
**May not:** edit `scripts/selection_probe.py`, its test file, or any function the probe calls (section 2); change `SELECTOR_VERSION`, `BLAST_RADIUS_PATTERNS`, `SELECTOR_SELF_PATTERNS`, `FAIL_BROAD_RULES` or `gate_balance`; change an existing test; stage with `git add -A`. A SEARCH that does not match once, a probe sha256 that differs from S2a's, or a real-tree graph with a doubt file (section 8) is a hard stop for the Architect.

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
```

### Section 2: the import graph and the drift set (`scripts/select_tests.py`)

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

**P-4** withdrawn after round 1 (it kept each changed file's new text for the body-only check, which is removed). No pair.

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
```

## 6. Tests (named) and the focused command

**On S2a's code (the parent),** every new test fails or is a control: most call a name S1c1 adds; the select-level ones get today's answer (a module-level edit selects no importer; an added module fires `unknown-module`; a changed helper resolves to zero tests; a changed test file selects only itself; drift fires `uncontexted-test`; no smoke node).

**On the unrepaired candidate (the first build, round 1; test-file blob `0676237586e7e5e50eecc68b5017f4f7ed06683c`, selector `5422b06d6004adfc6cbced234baff40bde4d87b2`), each repaired behaviour has at least one test that fails for the semantic reason**, not a missing name. The orchestrator checks each test in the "Unrepaired candidate" column against the first candidate's selector before the review: "fails" means an assertion fails for the reason stated; "control" means it passes there, and is the killer of the row named. Only `test_context_owner` fails there by a missing name (`context_owner` is new); the F2 behaviour is discriminated by `test_a_context_another_test_file_may_own_is_not_dropped`.

| Test | Property | Unrepaired candidate | Kills (at least) |
|---|---|---|---|
| `test_an_edit_to_a_measured_module_hops_to_the_test_files_that_import_it` (3) | every edit to a measured module hops | `[function-body]`, `[called-at-import]` fail: body-only, no hop, `USER_NODE` missing (F3); `[constant]` control | C11 |
| `test_an_added_module_is_related_by_the_test_files_that_import_it` | an unmeasured module is hopped, not `unknown-module`; drift covers the new test | control | C11, C16, C18 |
| `test_a_changed_helper_selects_the_test_files_that_import_it` | test-side files hop | control | C10 |
| `test_a_changed_test_file_hops_to_the_test_files_that_import_it` | a test file's importers | control | C10 |
| `test_a_dynamic_importer_with_a_keyword_name_is_selected` | `name=` is followed through the hop | fails: `tests/test_dyn.py::test_dyn` missing (F1) | C10, C33 |
| `test_a_test_file_with_a_hyphen_hops_to_its_dynamic_importer` | a hyphenated file has a module name | fails: `USER_NODE` missing (F5) | C10, C31 |
| `test_a_conftest_importer_selects_every_test_under_its_directory` | conftest scope | control | C6, C11 |
| `test_an_importer_that_cannot_be_related_fails_broad` (3) | script, unimported helper, unmeasured module | control | C7, C8, C9 |
| `test_helpers_that_only_import_each_other_fail_broad` | a closed helper cycle is unrelatable | fails: reads `selected` (F4) | C7, C27 |
| `test_a_helper_chain_that_reaches_a_test_file_is_related` | a helper reaching a test through a helper leads | control | C28 |
| `test_a_file_that_cannot_be_parsed_makes_the_importers_unknown` | doubt, and its detail | fails on the detail's wording only (renamed) | C12 |
| `test_the_import_graph_follows_every_import_form` | relative, prefix, constant `import_module`, prose ignored, beyond the top level, unreadable | fails: `tests/sub/test_beyond.py` becomes an importer of alpha (off by one level) | C13, C14, C15, C24, C25, C26 |
| `test_the_import_graph_resolves_constant_dynamic_imports` (4) | `name=`, relative with a constant `package`, `fromlist`, level 0 | `[keyword-name]`, `[relative-with-package]`, `[dunder-fromlist]` fail: no edge (F1); `[dunder-level-zero]` control | C15, C33, C34, C35, C37 |
| `test_an_unresolvable_constant_dynamic_import_is_doubt` (5) | constant name, unresolvable call: doubt | all five fail: not doubt (F1) | C36, C38, C39, C40, C42 |
| `test_a_computed_dynamic_import_name_is_not_followed` | the blind spot: no edge, no doubt | control | C41 |
| `test_the_import_graph_recognises_every_loader_spelling` (8) **(round 2; `[star-from-importlib]` moved to the wildcard doubt test after round 3)** | the closed list: three builtin spellings, every binding form, the fixpoint | **round-2 candidate:** all but `[module-level-alias]` fail: no edge (F2); `[module-level-alias]` control. **Round-3 candidate:** control (all eight) | C49, C50, C51, C45, C46, C47, C48 |
| `test_a_binding_in_another_scope_does_not_hide_a_loader` (3) **(round 2)** | the may-analysis: a binding elsewhere neither hides a loader nor a builtin | **round-2 candidate:** `[module-loader-function-other]`, `[builtin-shadowed-in-a-function]` fail: no edge (F3); `[function-loader-module-other]` control | C43, C52, C53 |
| `test_a_wildcard_import_makes_its_file_doubt` (6) **(round 3, replaces `test_a_wildcard_import_may_load_every_direct_submodule`)** | every wildcard form is doubt: `[static-absolute]`, `[static-relative]`, `[relative-above-the-top]` (the check precedes `resolve_relative`), `[dynamic-wildcard]`, `[dynamic-wildcard-with-names]`, `[star-from-importlib]` | **round-3 candidate:** all six fail: `unreadable == ()` (the first five read edges, the last a loader edge) | C59, C60, C63 |
| `test_a_wildcard_importer_fails_broad` **(round 3, the moved `[wildcard]` case)** | the chain: a wildcard importer makes a changed helper's hop full through `select` | **round-3 candidate:** fails: reads `selected` | C59 |
| `test_a_name_the_graph_cannot_place_is_no_target` (3) **(round 3; round 4 adds the `ambiguous` expectation and `[package-alone]`)** | no edge targets an ambiguous name's files, and they are listed in `ambiguous`: `[module-beside-directory]` (a prefix owned by a regular module), `[module-beside-package]` (two owners); `[package-alone]` (control: nothing ambiguous, the child has its importer) | **round-3 candidate:** the first two fail: `[module-beside-directory]` gives `plain/child.py` an importer; `[module-beside-package]` gives `plain.py` one (`setdefault`). **Round-4 candidate:** all three fail only on the missing attribute (`'ImportGraph' object has no attribute 'ambiguous'`, after the importer assertions pass) | C61, C62, C64, C65, C67, C68, C70 |
| `test_a_change_to_a_file_under_a_same_named_module_fails_broad` **(round 3; detail changed after round 4)** | the chain: a change to the ambiguous child fails broad by doubt, the ambiguous detail | **round-3 candidate:** fails: reads `selected`. **Round-4 candidate:** fails on behaviour: the detail is the invariant's `resolved to zero tests`, not the ambiguous one | C62, C65, C66, C67, C68 |
| `test_a_measured_file_under_an_ambiguous_name_fails_broad` **(round 4)** | R4-F1: a measured child beside `plain.py` and `plain/__init__.py`, with a map context and an importer of its constant: `fail-broad`, `unknown-module`, the full nodes, the ambiguous detail (`first=src/probos/plain.py`, count 3) | **round-4 candidate:** fails on behaviour: reads `selected` without `tests/test_plain.py::test_constant` | C61, C66, C67, C68 |
| `test_an_ambiguous_name_elsewhere_makes_every_hop_doubt` **(round 4)** | global doubt: an ambiguous name in `tests/fixtures/` makes the hop of an unrelated measured module full | **round-4 candidate:** fails on behaviour: reads `selected` | C62, C65, C66, C67, C68, C69 |
| `test_a_loader_alias_importer_is_selected` (2) **(round 2; renamed after round 3 from `test_a_loader_alias_or_wildcard_importer_is_selected`, `[wildcard]` moved out, `tests/fixtures/__init__.py` emptied)** | the chain: a changed helper selects an importer of each new loader form through `select` | **round-2 candidate:** both fail: `tests/test_dyn.py::test_dyn` missing (the reviewer's F2, F3). **Round-3 candidate:** control (both) | C49, C52 |
| `test_a_loader_reference_that_is_not_a_call_head_is_not_followed` (4) **(round 2)** | blind spot 8: no edge, no doubt; the tree's save-and-wrap shape stays readable | **round-2 candidate:** control (all four) | C41 (`[save-and-wrap]`) |
| `test_module_name_is_the_name_python_imports` (6) | the name map | the `tests/ablation/sigma-x.py` row fails: `None` (F5); the other five control | C24, C25, C31, C32 |
| `test_a_test_added_since_the_capture_is_selected_not_unaccounted` | drift nodes selected, not unaccounted | control | C18, C19 |
| `test_contexts_of_a_test_file_deleted_since_the_capture_are_dropped` | a context its drift file alone owns is dropped | control | C17 |
| `test_a_context_another_test_file_may_own_is_not_dropped` | a context two files could own still fires | fails: reads `selected` (F2) | C29, C30 |
| `test_context_owner` (3) | exactly one owner | fails by a missing name | C29 |
| `test_the_drift_limit` (2) | above the limit is `map-stale`; at it is not | control | C20 |
| `test_an_unreadable_drift_listing_is_map_stale` | doubt | control | C21 |
| `test_drift_test_files_reports_a_failed_listing` | the listing's error text | control | (unit) |
| `test_the_smoke_set_joins_every_selected_run` | smoke nodes selected | control | C22 |
| `test_the_smoke_set_is_small_and_names_existing_test_files` | at most ten, sorted, existing test files | control (renamed; F6 recorded) | C23 |

Counts: **35 functions, 74 collected** (3+1+1+1+1+1+1+3+1+1+1+1+4+5+1+8+3+6+1+3+1+1+1+2+4+6+1+1+1+3+2+1+1+1+1; revised after round 4 from 33 and 71: the ambiguity graph test gains `[package-alone]` (2 to 3) and two functions are added, 71 + 1 + 2 = 74; revised after round 3 from 30 and 65: the spelling test loses one case (9 to 8), the wildcard graph test is replaced (2 to 6), the alias select test loses one (3 to 2), and three functions are added (1 + 2 + 1); 65 - 1 + 4 - 1 + 4 = 71).

**On the round-2 candidate (selector `dbafdbce`, test file `ec7b6ed7`; added after round 2).** The orchestrator runs each round-2 test against that selector before the review. Every round-2 test calls only `import_graph` or `select`, which that candidate has, so none fails by a missing name: "fails" is an assertion failure for the reason in the table, and "control" passes there. The 25 earlier functions are unchanged, and their column above still describes the first build. Expected on `dbafdbce`: 8 + 2 + 2 + 3 = **15 fail**, 1 + 1 + 4 = **6 controls**.

**On the round-3 candidate (selector `2b0ebe17c844614443365dee71c71772d1973ffc`, test file `7c8ee68e052b3e603049fbcdd9e4c86c29c862ff`; added after round 3).** The orchestrator runs each test round 3's repair adds or changes against that selector before the review. Each calls only `import_graph` or `select`, which that candidate has, so none fails by a missing name. Expected: **10 fail** (the wildcard doubt test 6, the wildcard select test 1, the ambiguity graph test 2, the ambiguity select test 1), **10 controls** (the spelling test 8, the alias select test 2). Every other test is byte-identical to the round-3 candidate's.

**On the round-4 candidate (selector `4c41ef39`, test file `092f123f`; added after round 4).** The orchestrator runs each test round 4's repair changes or adds (6 collected) against that selector before the review. Expected: **3 fail on behaviour** (the ambiguity select test: the invariant's detail, not the ambiguous one; the measured-child test and the global-doubt test: `selected`), **3 fail only on the missing attribute** (the ambiguity graph test's three cases: `graph.ambiguous` is read after the importer and `unreadable` assertions, which pass there), **0 controls**. The behaviour witnesses are the three select-level tests; `[package-alone]`'s importer assertions pass there, as a control of the importer half. Every other test is byte-identical to the round-4 candidate's, including `test_the_import_graph_follows_every_import_form`.

**Focused command:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270f_impact_selector.py tests/test_ad1391_selection_probe.py tests/test_ad1391_gate_balance_serial.py tests/test_ad1270e1_config_facade.py -q -n 0 -p no:randomly
```
Expected: all pass. Every existing selector test passes unchanged: `_make_repo`'s files import nothing (`tests/test_ad1270f_impact_selector.py:111-137`), so their edits hop to no importer; no existing test commits a module with a function and then edits only its body (its `_commit(` sites commit constant-only modules or non-module files, section 14), so removing the body-only shortcut adds no hop the first candidate did not make; their maps' bases already hold their test files, so their drift is empty or covers the test they change.

## 7. Mutation rows

Not run by the Architect. Run M0 first; mutate in place (keep a `.mutbak`), run `tests/test_ad1270f_impact_selector.py -q -n 0 -p no:randomly`, restore. **One campaign of record, on the repaired candidate:** record the sha256 of `scripts/select_tests.py` and the test file first. The probe's campaign is S2a's and is not rerun here: S1c1 changes no function the probe calls, and the probe's output stays byte-identical (section 8). Killed by at least the named tests.

**Campaign rule after round 1 (2026-12-02).** The first campaign (M0 and C1 to C25, all KILLED on the first candidate) does not carry over, and **no row stands unrerun**. The proof a row would need is that its mutated function, its killing test and the code on its kill path are all unchanged, and that fails for every row: `select` changes (P-5's owner check, P-6's hop list and detail), so every select-level kill path changes; `imported_names`, `importer_nodes` and `module_name` change, and `blank_bodies`, `body_only_edit` and `previous_source` are removed; and the test file changes (rows C1 to C4 lose their tests, and C23's killer is renamed). Run M0 and every row below once on the repaired candidate. Rows C1 to C4 are withdrawn (their functions are removed); C7, C10, C11, C15 and C17 keep their ids with new mutants; C26 to C42 are new.

**Campaign rule after round 2 (2026-12-02).** The campaign on the round-2 candidate (selector `dbafdbce`, test file `ec7b6ed7`; M0 and C5 to C42) is the campaign of record for the rows below that **stand**; the rest **rerun** on the repaired candidate, once, after M0 there.
- **Stand (C5 to C13, C16 to C32), if they were KILLED on `dbafdbce`,** by this proof, which the orchestrator checks before the review and records: (1) the mutated function's text is identical in `dbafdbce` and the repaired selector (`module_name`, `resolve_relative`, `importer_nodes`, `drift_test_files`, `context_owner`, the `SMOKE_TEST_FILES` tuple and `select`'s P-3, P-5 to P-8 hunks: round 2 changes none of them; compare by `ast.dump` of each, or the P-2 and P-3 to P-8 text in this file); (2) the 25 earlier test functions are unchanged (round 2 only adds functions after `test_a_computed_dynamic_import_name_is_not_followed`); (3) the functions round 2 changes (`dynamic_import_names`, `imported_names`, `import_graph`) sit on those rows' kill paths, but return the same graph on every fixture of the 25 earlier tests, because round 2 changes the graph only for a wildcard, a loader spelling or binding outside the round-1 table, or a name with two bindings, and those fixtures hold none (section 14, grep of P-10's earlier text: no `import *`, `"*"`, `builtins`, `importlib.__import__`, `:=` or loader assignment; their `= importlib.import_module(` hits are calls). If any check fails for a row, rerun that row. A row that SURVIVED on `dbafdbce` is a finding of the round-2 campaign and is handled first.
- **Rerun on the repaired candidate:** M0; C14 (`import_graph` changes); C15 and C33 to C42 (`dynamic_import_names` and `imported_names` change; C41 also gains the `[save-and-wrap]` killer); and the new rows C43 to C58. 28 rows plus M0.

**Campaign rule after round 3 (2026-12-02, the brake's rule).** The round-3 campaign (selector `2b0ebe17`, test file `7c8ee68e`; M0 `278 passed, 2 skipped`; C14, C15 and C33 to C58 all KILLED, `campaign-b3c-results.md`) is the campaign of record for the rows it ran that **stand**. A row of it stands only when, in the round-4 candidate, (1) the mutated function's (or constant's) statement text is byte-identical to round 3's, and (2) every test it records as a killer is byte-identical (name, parameter list, body). The three tests round 3's repair rewrites (`test_the_import_graph_recognises_every_loader_spelling`, whose parameter list loses a case; the wildcard graph test, replaced; the alias select test, renamed) fail (2) for every row that names them. A row whose mutated line the repair deletes, or whose mutant the repair makes equivalent, is **void** (not run; the hunk is named).
- **Stand:** C5 to C13 and C16 to C32, on the round-2 campaign by the round-2 proof above, extended: (3') round 3's repair changes the graph only for a file holding a wildcard (now doubt) or a file whose name is ambiguous (now no target), and the fixtures of the 25 earlier test functions hold neither (section 15). C43, on the round-3 campaign: `_spellings` is unchanged and its killer `test_a_binding_in_another_scope_does_not_hide_a_loader[builtin-shadowed-in-a-function]` is byte-identical (its fixture holds neither a wildcard nor an ambiguous name).
- **Void:** C1 to C4 (withdrawn after round 1); C44 (P-2's `loader_bindings` hunk deletes the star branch); C54, C55 and C58 (P-2's `import_graph` hunk deletes the `children` map and the wildcard block); C56 and C57 (their mutants filter `"*"` from lines no `"*"` reaches after the star checks in `imported_names` and `dynamic_import_names`; C59 and C60 replace them).
- **Rerun on the round-4 candidate:** C14 and C15; C33 to C42 (the new `return None` paths change what reaches them; C39's anchor text is unchanged, the star check is a statement of its own); C45 to C53 except C44 (C45 to C48, C52 and C53 mutate `loader_bindings`, whose text changes; C49 and C50 name a killer in the spelling test, and C49 also one in the renamed alias test; C51 mutates `imported_names`). 21 rows.
- **New:** C59 to C65 (R4-a to R4-d as C59 to C62; C63 to C65 pin the order of the static check and the two bounds of the ambiguity rule). 7 rows.
- **M0** reruns on the round-4 tree first. Expected on the whole file: `284 passed, 2 skipped` (286 collected; round 3's 280 minus 65 plus 71), if the two skips are the same.
- **Campaign of record:** one, on the round-4 candidate, with its base tree and the sha256 of `scripts/select_tests.py` and `tests/test_ad1270f_impact_selector.py`; a later candidate whose two files match those sha256 values does not rerun it. 28 rows plus M0.

**Campaign rule after round 4 (2026-12-02, the second brake's rule).** The round-4 campaign (selector `4c41ef39`, test file `092f123f`, HEAD `f24d3263`; M0 `284 passed, 2 skipped`; C14, C15, C33 to C42, C45 to C53 and C59 to C65 all KILLED, `campaign-b3d-results.md`) is the campaign of record for the rows it ran that **stand**. A row stands only if all four hold: (1) its mutated function is byte-identical in the round-5 candidate; (2) every killer test it records is byte-identical, parameters included; (3) no killer's fixture holds an ambiguous name, so `select`'s new `elif graph.ambiguous:` cannot be taken; (4) round 4 recorded it KILLED. Round 5 changes `ImportGraph`, `import_graph` and `select`'s hop block (one `elif` after `elif graph.unreadable:`), and two tests (the ambiguity graph test's parameters and assertion, the ambiguity select test's detail); it adds two tests.
- **Stand, round-4 campaign:** C15 and C33 to C42 (`imported_names` and `dynamic_import_names` are unchanged; every recorded killer is unchanged; none of their fixtures holds an ambiguous name, and ambiguity depends on the tracked paths only, never on a mutant of those two functions, so `import_graph` returns round 4's `importers` and `unreadable` with `ambiguous == ()` on every killer fixture); C45 to C53, C59, C60 and C63 (the brake's list, by the same proof: `loader_bindings`, `_GRAPH_LOADERS` and `imported_names` unchanged, killers unchanged, fixtures `tests/fixtures/__init__.py`, `tests/fixtures/helper.py` and test files only). Per row: C15 stands; C33 stands; C34 stands; C35 stands; C36 stands; C37 stands; C38 stands; C39 stands; C40 stands; C41 stands; C42 stands.
- **Stand, earlier campaigns:** C5 to C13 and C16 to C32 (round-2 campaign) and C43 (round-3 campaign), by their proofs above, extended once more: (3'') round 5 changes `select` only by a branch taken when `graph.ambiguous` is non-empty, and `import_graph` only by computing that tuple from the same predicate that already excluded names from `modules`; the fixtures of the 25 earlier test functions and of C43's killer hold no ambiguous name (section 15), so every graph and every `select` path those rows' killers reach is round 4's. Each row's mutated statement text (`elif graph.unreadable:` for C12 included) is unchanged.
- **Void:** C1 to C4, C44, C54 to C58, as after round 3. None new.
- **Rerun on the round-5 candidate:** C14 (`import_graph` changes; same anchor and mutant); C61, C62 and C65 (rewritten against `ambiguous_names`, same intent: two owners not ambiguous; no prefix check; the parent prefix not checked); C64 (`import_graph` changes; same anchor and mutant). 5 rows.
- **New:** C66 to C70 (the brake's N1 to N5). 5 rows.
- **M0** reruns on the round-5 tree first. Expected on the whole file: `287 passed, 2 skipped` (289 collected; round 4's 286 plus 3), if the two skips are the same.
- **Campaign of record:** one, on the round-5 candidate, with its base tree and both sha256 values. 10 rows plus M0. A survivor of round 4 was reported as none; any survivor in a standing row is handled before the review.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| S1c1-M0 | none | all pass (74 new) |
| S1c1-C1 to C4 | withdrawn (`blank_bodies` and `body_only_edit` are removed) | none |
| S1c1-C5 | in `importer_nodes`, `nodes.update(nodes_by_file.get(importer, ()))` becomes `pass` | measured-module hop test |
| S1c1-C6 | `elif importer.rsplit("/", 1)[-1] == "conftest.py":` becomes `elif False:` | conftest test (the conftest becomes a helper nothing imports) |
| S1c1-C7 | `unrelated.update(set(helpers) - leading)` deleted | `[a-helper-nothing-imports]`, helper-cycle test |
| S1c1-C8 | `elif importer in measured:` becomes `elif True:` | `[an-unmeasured-module]`, `[a-script]` |
| S1c1-C9 | the final `else: unrelated.add(importer)` becomes `else: pass` | `[a-script]` |
| S1c1-C10 | in the `hopping` list, `entry.path.startswith(("tests/", _MEASURED_SOURCE_PREFIX))` becomes `entry.path.startswith(_MEASURED_SOURCE_PREFIX)` | helper test, test-file hop test, keyword-name test, hyphen test |
| S1c1-C11 | the same expression becomes `entry.path.startswith("tests/")` | measured-module hop test (3), added-module test, conftest test |
| S1c1-C12 | `elif graph.unreadable:` becomes `elif False:` | unparseable test |
| S1c1-C13 | in `resolve_relative`, `kept = parts[: len(parts) - (level - 1)]` becomes `kept = parts` | graph test (`..alpha` resolves to `probos.pkg.alpha`) |
| S1c1-C14 | `for count in range(1, len(parts) + 1):` becomes `for count in (len(parts),):` | graph test (`__init__` importers) |
| S1c1-C15 | in `imported_names`, `found.update(names)` becomes `pass` | graph test (`tests/test_dynamic.py`), `[dunder-level-zero]` |
| S1c1-C16 | `if path.startswith(("tests/", _MEASURED_SOURCE_PREFIX)):` (P-3) becomes `if path.startswith("tests/"):` | added-module test |
| S1c1-C17 | `if context_owner(context, owners) not in drift_set:` becomes `if True:` | deleted-since-capture test |
| S1c1-C18 | `- drift_nodes` deleted from `unaccounted` | added-since-capture test, added-module test |
| S1c1-C19 | `selected.update(drift_nodes)` deleted | added-since-capture test (`new in result.nodes`) |
| S1c1-C20 | `len(drift) > DRIFT_LIMIT` becomes `len(drift) >= DRIFT_LIMIT` | `test_the_drift_limit[2-False]` |
| S1c1-C21 | `if drift_error:` becomes `if False:` | unreadable-drift test |
| S1c1-C22 | the `for name in SMOKE_TEST_FILES:` loop body becomes `pass` | smoke-joins test |
| S1c1-C23 | `SMOKE_TEST_FILES` gains nine more tracked test files, sorted (11) | smoke-size test |
| S1c1-C24 | in `module_name`, `if parts[0] == "src":` becomes `if False:` | graph test, `module_name` table |
| S1c1-C25 | `if parts and parts[-1] == "__init__":` becomes `if False:` | graph test, `module_name` table |
| S1c1-C26 | in `resolve_relative`, `if level > len(parts):` becomes `if level - 1 > len(parts):` (the first candidate's bound) | graph test (`tests/sub/test_beyond.py` becomes an importer) |
| S1c1-C27 | in the `leading` loop, `any(up in leading or up not in helpers for up in ups)` becomes `bool(ups)` (any importer leads: the first candidate's rule) | helper-cycle test |
| S1c1-C28 | `up in leading or ` deleted from that condition | helper-chain test |
| S1c1-C29 | in `context_owner`, `return owners[0] if len(owners) == 1 else None` becomes `return owners[0] if owners else None` (first match, the first candidate's prefix rule) | two-owner select test, `test_context_owner[two-owners]` |
| S1c1-C30 | `owners = sorted(set(files_nodes) \| drift_set)` becomes `owners = sorted(drift_set)` | two-owner select test |
| S1c1-C31 | in `module_name`, `any(not part or "." in part for part in parts)` becomes `not all(part.isidentifier() for part in parts)` (the first candidate's rule) | `module_name` hyphen row, hyphen test |
| S1c1-C32 | `not part or "." in part` becomes `not part` | `module_name` dotted-stem row |
| S1c1-C33 | in `dynamic_import_names`, the `bound.update(...)` statement becomes `pass` | `[keyword-name]`, `[dunder-fromlist]`, keyword-name test |
| S1c1-C34 | `if not name.value.startswith("."):` becomes `if True:` | `[relative-with-package]` |
| S1c1-C35 | the final `return {name.value, *(...)}` becomes `return {name.value}` | `[dunder-fromlist]` |
| S1c1-C36 | `if level is not None and not (isinstance(level, ast.Constant) and level.value == 0):` becomes `if False:` | `[dunder-level-one]` |
| S1c1-C37 | the same condition becomes `if level is not None:` | `[dunder-level-zero]` |
| S1c1-C38 | the `return None` under the `package` check becomes `return set()` | `[relative-computed-package]` |
| S1c1-C39 | the `return None` under `if elements is None or len(items) != len(elements):` becomes `return {name.value}` | `[dunder-computed-fromlist]` |
| S1c1-C40 | `keyword.arg not in parameters for keyword in call.keywords` becomes `False for keyword in call.keywords` | `[unpacked-keywords]` |
| S1c1-C41 | the computed-name `return set()` becomes `return None` | computed-name test, `[save-and-wrap]` (round 2) |
| S1c1-C42 | `isinstance(argument, ast.Starred) for argument in call.args` becomes `False for argument in call.args` | `[unpacked-arguments]` |
| S1c1-C43 | in `_spellings`, `for target in {head, *bindings.get(head, ())}` becomes `for target in (set(bindings.get(head, ())) or {head})` (a bound head loses its as-written spelling) | `[builtin-shadowed-in-a-function]` |
| S1c1-C44 | **void after round 3** (was: in `loader_bindings`, the star branch's `bindings.setdefault(attribute, set()).add(spelling)` becomes `pass`; the branch is deleted) | none |
| S1c1-C45 | the `assigned.extend(...)` statement becomes `pass` | `[assignment-alias]`, `[annotated-alias]`, `[walrus-alias]`, `[chained-alias]` |
| S1c1-C46 | `isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr))` becomes `isinstance(node, ast.Assign)` | `[annotated-alias]`, `[walrus-alias]` |
| S1c1-C47 | the `grew = True` under `if relevant and ...` becomes `pass` (one pass, no fixpoint) | `[chained-alias]` |
| S1c1-C48 | `relevant = spelling in _GRAPH_LOADERS or spelling in _GRAPH_LOADER_HOSTS` becomes `relevant = spelling in _GRAPH_LOADERS` | `[chained-alias]` |
| S1c1-C49 | `_GRAPH_LOADERS` loses `"builtins.__import__": "__import__",` | `[builtins-import-alias]`, `[builtins-attribute]`, `test_a_loader_alias_importer_is_selected[builtin-loader-alias]` |
| S1c1-C50 | `_GRAPH_LOADERS` loses `"importlib.__import__": "__import__",` | `[importlib-dunder]` |
| S1c1-C51 | in `imported_names`, `spellings = _spellings(render_callee(node.func), bindings)` becomes `spellings = {render_callee(node.func)}` | `[module-level-alias]` and every alias case |
| S1c1-C52 | in `loader_bindings`' `from` branch, `bindings.setdefault(alias.asname or alias.name, set()).add(f"{node.module}.{alias.name}")` becomes `bindings[alias.asname or alias.name] = {f"{node.module}.{alias.name}"}` (last binding wins: the round-2 candidate's flat table) | `[module-loader-function-other]`, `test_a_loader_alias_importer_is_selected[scope-local-alias]` |
| S1c1-C53 | the same statement becomes `bindings.setdefault(alias.asname or alias.name, {f"{node.module}.{alias.name}"})` (first binding wins) | `[function-loader-module-other]` |
| S1c1-C54 to C58 | **void after round 3** (C54, C55, C58 mutated the `children` map and the wildcard block, which P-2's `import_graph` hunk deletes; C56 and C57 added a `"*"` filter to lines no `"*"` reaches once the star checks return `None`) | none |
| S1c1-C59 (R4-a) | in `imported_names`, `if any(alias.name == "*" for alias in node.names):` becomes `if False:` | `test_a_wildcard_import_makes_its_file_doubt[static-absolute]`, `[static-relative]`, `[relative-above-the-top]`, `[star-from-importlib]`; `test_a_wildcard_importer_fails_broad` |
| S1c1-C60 (R4-b) | in `dynamic_import_names`, `if "*" in items:` becomes `if False:` | `[dynamic-wildcard]`, `[dynamic-wildcard-with-names]` |
| S1c1-C61 (R4-c; rewritten after round 4) | in `import_graph`'s `ambiguous_names`, `if len(paths) > 1` becomes `if len(paths) > 2` (a name with two owners is not ambiguous and keeps the first sorted path, round 3's `setdefault`) | `test_a_name_the_graph_cannot_place_is_no_target[module-beside-package]` (`plain.py` gains an importer; `ambiguous` lacks two files); the measured-child test (count 1, `first=src/probos/plain/child.py`) |
| S1c1-C62 (R4-d; rewritten after round 4) | in `ambiguous_names`, the `or any(".".join(name.split(".")[:count]) in regular for count in range(1, name.count(".") + 1))` clause is deleted (no prefix check) | `[module-beside-directory]`, `[module-beside-package]` (`plain/child.py` gains an importer); `test_a_change_to_a_file_under_a_same_named_module_fails_broad` and the global-doubt test (`selected`) |
| S1c1-C63 | the two lines `if any(alias.name == "*" for alias in node.names):` / `return None` move below `if not base:` / `continue` (the star check after `resolve_relative`) | `[relative-above-the-top]` |
| S1c1-C64 | in `regular`, `if any(not path.endswith("/__init__.py") for path in paths)` becomes `if paths` (a package's name also counts as a regular module's) | `test_the_import_graph_follows_every_import_form` (`src/probos/alpha.py` and `src/probos/pkg/inner.py` lose their importers: `probos` is a prefix), `[module-beside-directory]` (`plain.py` loses its importer) |
| S1c1-C65 (rewritten after round 4: the same text, now in `ambiguous_names`) | `range(1, name.count(".") + 1)` becomes `range(1, name.count("."))` (the parent prefix is not checked) | `[module-beside-directory]`, `[module-beside-package]` (`plain/child.py` gains an importer); the ambiguity select test and the global-doubt test (`selected`) |
| S1c1-C66 (N1) | in `select`, `elif graph.ambiguous:` becomes `elif False:` | the ambiguity select test (the invariant's detail), the measured-child test and the global-doubt test (`selected`) |
| S1c1-C67 (N2) | in `import_graph`'s return, `ambiguous=ambiguous,` becomes `ambiguous=(),` | `[module-beside-directory]`, `[module-beside-package]` (`ambiguous == ()`); the three select-level ambiguity tests |
| S1c1-C68 (N3) | in the `ambiguous = tuple(...)` statement, `for name in ambiguous_names` becomes `for name in ambiguous_names if len(owners[name]) > 1` (only the two-owner clause lists files; `modules` keeps its exclusion) | `[module-beside-directory]` (`ambiguous == ()`); the ambiguity select test (the invariant's detail); the measured-child test (count 2); the global-doubt test (`selected`) |
| S1c1-C69 (N4) | `elif graph.ambiguous:` becomes `elif any(path in graph.ambiguous for path in hopping):` (per-path doubt, option B) | the global-doubt test (`selected`) |
| S1c1-C70 (N5) | in `modules`, the line `if name not in ambiguous_names` is deleted (every name keeps its first sorted path; `ambiguous` unchanged) | `[module-beside-directory]` (`plain/child.py` gains an importer), `[module-beside-package]` (`plain.py` and `plain/child.py` gain importers) |

## 8. The probe stays byte-identical, the smoke timing, and the real-tree graph

- **The probe (Builder step 3; the orchestrator again after B3b's gate).** Run S2a's real-tip command (S2a, section 8, step 1) on S1c1's candidate. **Accept:** exit 0 and a sha256 identical to the one S2a's Builder recorded and the orchestrator reproduced. A difference means S1c1 changed a projected rule. That is a hard stop for the Architect, with both outputs. Its reading cannot differ from S2a's.
- **The smoke timing (Builder step 3, recorded in the build report):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_config.py tests/test_events.py -q -n 0 -p no:randomly`, with its wall seconds. **Accept:** all pass. The design's target is about 60 s for the set; a serial wall time over 120 s is a hard stop for the Architect (the set is then resized, not this rule).
- **The real-tree graph (Builder step 3, read-only, recorded in the build report; added after round 1).** From the worktree root: `d:/ProbOS/.venv/Scripts/python.exe -c "import importlib.util,sys;from pathlib import Path;s=importlib.util.spec_from_file_location('st',sys.argv[1]);m=importlib.util.module_from_spec(s);sys.modules['st']=m;s.loader.exec_module(m);g=m.build_import_graph(Path(sys.argv[2]));print('GRAPH','none' if g is None else len(g.importers),'unreadable='+('?' if g is None else ','.join(g.unreadable)),'ambiguous='+('?' if g is None else ','.join(g.ambiguous)))" scripts/select_tests.py .`. **Accept:** `GRAPH <n> unreadable= ambiguous=` with nothing after either `=` (revised after round 4: a listed ambiguous file would also make every real hop full; the orchestrator's census found 0, section 15). A listed file would make every real hop full (a file that cannot be parsed, or a constant-name dynamic import the graph cannot resolve, of which section 15 found none): hard stop for the Architect with the list. After round 2 this also checks the may-analysis on the real tree: it newly reads the three assignment aliases of `builtins.__import__` (`tests/test_ad1270a_capability_truth.py:971`, `tests/test_bf771_intent_authorization.py:304`, `tests/test_dotenv.py:26`) as loaders, and each is called only as `real_import(name, *args, **kwargs)` or `original_import(name, *args, **kwargs)` with a computed `name`, which adds no edge and no doubt (section 14); any other new doubt is the same hard stop. **After round 3:** the repair changes the real graph only for a wildcard import (0 in the tree, section 15) or an ambiguous name (0, the orchestrator's census, section 15), so the printed importer count must equal the same command's count on the round-3 candidate's selector (`2b0ebe17`, run by the orchestrator beside it); a difference is a hard stop for the Architect with both outputs. **After round 4:** `modules` keeps the same names (the same predicate), so the count must also equal the round-4 candidate's (`4c41ef39`; there run without the `ambiguous=` part, which that candidate lacks; the round-4 reviewer measured one real build: 36.069 s, 3,168 source reads, 23,346 edges, identical to round 3).

## 9. Gate and completion

- **B3b's broad gate**, once, on S1c1's commit with `main` merged in first: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-b3b --receipt logs/gates/ad-1391-b3b.receipt.json`, **unflagged** (no `--serial-process-timing`), with no live night, workers by the commit-charge rule (as S2a, section 9). **Accept** only exit 0, the manifest's `failed_nodeids == []`, `tested_tree` equal to `git rev-parse HEAD^{tree}`, and a valid receipt. Then the orchestrator reruns section 8's probe on the gated head (read-only) and compares the sha256.
- **The selector's own rule on this change:** `scripts/select_tests.py` and `tests/test_ad1270f_impact_selector.py` match `SELECTOR_SELF_PATTERNS` (`select_tests.py:307` on S2a's tree), so `selector-self-change` sends the change to the full suite.
- **Scope check:** `git diff --name-only <S1c1's commit>^ <S1c1's commit>` (the commit against its own parent: main after B3a, or the prompt-only commit on it that carries this revision; a later merge of the base for B3b's gate does not change it) lists exactly `DECISIONS.md`, `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`, `scripts/select_tests.py` and `tests/test_ad1270f_impact_selector.py`.
- **#1968, when B3b merges:** the orchestrator records S1c1 under the S1c item, with S1c2 named as not a Done-when line (closure list), and adds these items: **S1c1-R1 (recorded, not repaired; round 1 F6, P3, injected-only, not a regression):** `test_the_smoke_set_is_small_and_names_existing_test_files` checks that each smoke file exists, not that git tracks it; both files are tracked today (section 14), so only an untracked entry added later would pass it; carry to the next slice that edits `SMOKE_TEST_FILES`. **S1c1-D1 (deferred design):** body-only narrowing returns once a capture keeps each measured file's import-time lines (section 16). **S1c1-F4, for S2b (recorded after round 2; P2, ordinary reach, pre-existing, not a regression, outside this slice):** on Windows, `capture_map` normalises coverage's file names (`src\probos\alpha.py` to `src/probos/alpha.py`) before it queries `contexts_by_lineno`, which knows only the raw name, so every context is lost and every collected test is uncontexted (reproduced first-hand by the orchestrator with coverage 7.13.5; a Linux capture, where the separator is `/`, is unaffected). Repair in S2b, which owns the capture: query coverage by the raw name and normalise only what is serialised, with a test that fails on a backslash name. No S2b contract exists yet, so this #1968 item is the pointer its drafting reads. It costs narrowing, not safety: a test without a context is either listed as uncontexted, and then selected on every run (`selected: set[str] = set(known_uncontexted & full_set)`, P-7's SEARCH), or fires `uncontexted-test`. **S1c1-R2 (recorded after round 3; P3, contrived reach, not a regression, not repaired):** two over-approximations of the graph that can add an edge Python does not take, each with a real-tree census of 0, named as blind spots 10 and 11 (section 16): (10) a name bound to a loader in one scope and to a non-loader in another, called with a constant string that names a tracked module; (11) a package `__init__` that binds a name `n` without importing its own `n.py`, so `from pkg import n` loads no `pkg.n` (PY-6) while the graph gives `pkg/n.py` that importer. Blind spot 12 (an ambiguous file's relative imports) was the same kind, census 0, and is closed after round 4: any ambiguous file makes every hop doubt. Repairing 10 needs a second closed list of non-loader binding forms and reverses round 2's F3 tests; repairing 11 needs the graph to read what each `__init__` binds. Carry to the next slice that edits the import graph; recount both censuses then. Wording findings of round 4 outside the lines its repair edits are carried here too. After round 5 (the third brake) the item also holds (13) a path the graph does not name because a directory part holds a dot, which Python can import by name from another source root (blind spot 13, PY-18, census 0, not worse than the parent), and the wording of `module_name`'s docstring in `scripts/select_tests.py` ("The dotted name a tracked ``.py`` path is imported as"; "which no dotted name can reach"), which holds for the repository root and `src/` as source roots and is to say so.

## 10. Tracking

**P-11** (`PROGRESS.md`; the SEARCH is S2a's bullet, the one S2a's P-35 adds at the end of AD-1391's entry, which main holds after B3a. Its last sentence names S2a's contract file, which no other line of `PROGRESS.md` names, so it occurs once on S2a's tree, and this bullet follows S2a's inside AD-1391's entry. Revised after S2a's round 1: the draft anchored on the `#1905 F5` heading, which PR #2009 moved; the REPLACE's S1c1 bullet revised after S1c1's round 1)

SEARCH:
```
- **S2a, exact globs, rule 3 under open tracking with child processes, and the probe's S2 column (shadow-only).** A string literal with a wildcard after a `/` now names exactly the paths `fnmatch` matches, not every path under its directory, so the label `"prompts/ad-*.md filenames"` in `scripts/ad_ceiling.py` names no prompt. A map whose open tracking covered Python child processes (the new optional key `data_readers_cover_children`, which S2b's capture is to set) makes a data path that only non-test code names neutral, recorded with that code first, unless it is under `tests/`; without the flag it stays `data-read-by-code`. `SELECTOR_VERSION` is `ad-1391.2`. `scripts/selection_probe.py` adds the `s2` column and its pre-registered gate (`S2-GATE threshold 70%`: above 70% of merges full means S2's capture is not built), and runs git without inherited repository-redirection variables. New tests pin the naming rule's 260-character bound, the git configuration files the probe's tests read, the restoration of their environment, and a counted serial worker without parallel evidence in `--gate-balance`. Contract `prompts/ad-1391-s2a-probe-column-and-exact-globs.md`.
```
REPLACE:
```
- **S2a, exact globs, rule 3 under open tracking with child processes, and the probe's S2 column (shadow-only).** A string literal with a wildcard after a `/` now names exactly the paths `fnmatch` matches, not every path under its directory, so the label `"prompts/ad-*.md filenames"` in `scripts/ad_ceiling.py` names no prompt. A map whose open tracking covered Python child processes (the new optional key `data_readers_cover_children`, which S2b's capture is to set) makes a data path that only non-test code names neutral, recorded with that code first, unless it is under `tests/`; without the flag it stays `data-read-by-code`. `SELECTOR_VERSION` is `ad-1391.2`. `scripts/selection_probe.py` adds the `s2` column and its pre-registered gate (`S2-GATE threshold 70%`: above 70% of merges full means S2's capture is not built), and runs git without inherited repository-redirection variables. New tests pin the naming rule's 260-character bound, the git configuration files the probe's tests read, the restoration of their environment, and a counted serial worker without parallel evidence in `--gate-balance`. Contract `prompts/ad-1391-s2a-probe-column-and-exact-globs.md`.
- **S1c1, changed modules and test-side files hop once to their importers; the drift and smoke sets (shadow-only).** An added or modified `src/probos` module, measured or not, and every changed test file or `tests/` helper keep their own evidence and add one hop of importers: the test files that import it, every test under a `conftest.py` that imports it, the map's tests of a measured module that imports it; a `tests/` helper is followed to its own importers. An edit inside function bodies hops too: a module may call its own functions at import, and the map keeps no import-time lines, so body-only narrowing waits for a capture that keeps them. The import graph follows `import`, `from` (relative ones resolved as Python does) and loader calls with a constant name (`name=`, a relative name with a constant `package`, a constant `fromlist`): `import_module` and the builtin loader under any of its three spellings, through every binding a name has in any scope (imports and assignments of a loader); a wildcard import (`from m import *`, or `"*"` in a `fromlist`), a constant-name call it cannot resolve exactly, or a file it cannot parse, makes every hop full, and a computed name or a loader passed around as a value is not followed. A file whose dotted name is ambiguous (two tracked files share it, or a proper prefix of it names a tracked file that is not an `__init__.py`, as `plain/child.py` beside `plain.py`) is no target and is listed in `ambiguous`; while any tracked file is ambiguous, every hop is doubt (`unknown-module`), whatever other evidence a path has. An importer that cannot be related (a script, an unmeasured module, a helper from which no test file, `conftest.py` or measured module is reachable, as in a closed import cycle) makes the run full. Test files changed since the map's base are always selected, and a stale context is dropped only when exactly one test file owns it and that file changed (above 150 changed, `map-stale`); `tests/test_config.py` and `tests/test_events.py` join every selected run. The hub patterns, `wide-reach` and the narrowed deletion and rename rules (S1c2) are not built; each only keeps runs fuller. Contract `prompts/ad-1391-s1c1-module-level-edits.md`.
```

**P-12** (`DECISIONS.md`; the same anchor as S2a's P-36)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S1c1: every changed module hops once.* An added or modified `src/probos` module, and every changed test file or `tests/` helper, adds the files that import it, one hop. Code that runs at import time is recorded under no test context (the capture keeps non-empty contexts only), and the AST cannot show which function bodies run then (`RULES_SHA256` in `src/probos/skills/violin/performer.py` calls the module's own `canonical_json` at import), so an edit inside function bodies hops too. Body-only narrowing waits for a capture that keeps import-time lines. Two hops are not followed; the nightly is the backstop.
- *S1c1: what the import graph cannot resolve is doubt.* A tracked `.py` file that cannot be parsed, or that calls `import_module` or `__import__` with a constant name the graph cannot resolve exactly, makes every hop full; so does an importer the map cannot relate (a script, a module the map does not measure, a `tests/` helper from which no test file, `conftest.py` or measured module is reachable). A computed name is not followed: a changed file holding one fires `dynamic-import` when it is spelled as that rule knows it, and counting every such file as an importer of every module would make every hop the whole suite (`tests/conftest.py` imports one). Which calls are loader calls is a closed list, read as a may-analysis: `import_module` and the builtin loader's three spellings, through every binding a name has in any scope, so a binding in a function that never runs cannot hide a loader. A wildcard import is doubt too: it loads what its target's `__all__` names, which may be a deeper module, or nothing more when the target is not a package. A dotted name that two tracked files share, or whose proper prefix names a tracked file that is not an `__init__.py`, is ambiguous: the graph does not decide what Python loads for it, so the name is no target and its files are listed in `ambiguous`; while any tracked file is ambiguous, every hop is doubt (`unknown-module`), whatever other evidence a path has. A missing edge is not doubt: a measured ambiguous file keeps its map contexts, and resting the run on the missing edge left out a failing test (round 4). An edge Python does not take is false evidence, allowed only inside a named blind spot with a census. A loader passed around as a value is not followed (five save-and-wrap references in tests today, each passing a computed name on).
- *S1c1: drift since the capture is selected, not fatal.* Test files changed since the map's base are always selected, and a context that no longer resolves is dropped only when exactly one test file's dotted name prefixes it and that file changed, so a test added after the capture no longer makes every run full until the next map. Above 150 such files the map is `map-stale`.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

Then regenerate the AD ledger pair as S2a's section 10 says.

## 11. Diff Reviewer: properties to verify

Do not review the probe: it is unchanged by construction, and section 8 proves it.
- **(a) Every changed module hops.** Every added or modified `.py` under `tests/` or `src/probos/` is in the hop list; no edit kind narrows it (no body-only shortcut, no `git show` of the old text).
- **(b) The graph.** Static imports and relative imports resolve as Python resolves them; a constant-name loader call is either resolved exactly (positional or `name=`, a relative name with a constant `package`, level 0 with a constant `fromlist`) or makes its file doubt; a computed name adds no edge and no doubt; `module_name` accepts every part without a dot.
- **(b2) Loader recognition (round 2).** A call is a loader call exactly when its head, read as written or through any binding of any scope, may stand for a spelling in `_GRAPH_LOADERS`; the binding forms are exactly section 2's closed list; a name bound in two scopes keeps both targets; the shared `import_aliases`, `canonical_callee`, `render_callee`, `DYNAMIC_IMPORT_CALLEES` and `dynamic_import_sites` are unchanged; `dynamic_import_names` has no unused parameter. Anything else that reaches a loader is section 16's blind spot 8, not a finding, unless it is valid code the closed list claims to cover.
- **(b3) Wildcards and ambiguous names (round 3).** Every `from m import *`, absolute or relative (above the top-level package included), and every `"*"` anywhere in a constant `fromlist` makes its file doubt; no code builds an edge from a wildcard (no `children` map, no wildcard block, no star branch in `loader_bindings`). A dotted name with two or more tracked owners, or with a proper prefix that names a tracked file other than an `__init__.py`, is ambiguous (revised after round 4): it is absent from `modules`, so `importers` holds no edge to its files, and its files are listed in `ImportGraph.ambiguous`, sorted, computed once from the same set as `modules`. While any tracked file is ambiguous, every hop is doubt: `select` adds `unknown-module` with the ambiguous detail, after `graph is None` and `elif graph.unreadable:`, whatever contexts, own nodes or importers a changed path has. A module beside a directory and a module beside a package each leave no false edge; a package alone is not ambiguous. `package` is computed as before.
- **(b4) Edge soundness wording (round 3).** The graph's edges are not claimed to contain round 2's: a newly recognised unresolvable call makes its file doubt (R3-F3). An edge Python does not take is false evidence, allowed only inside blind spots 10 and 11, each with a census (blind spot 12 is closed after round 4).
- **(b5) Every Python statement has a row (round 3).** Every statement about Python's import system in the lines round 3's amendment adds or changes, and in every comment or docstring of the round-4 and round-5 deltas, maps to a section 14 Python row (PY-1 to PY-18, each run) whose command you may rerun. A statement without a row is a finding.
- **(c) The hop.** Exactly one hop from the changed file, except through `tests/` helpers; each importer kind maps as section 2 says; a helper that reaches no non-helper importer through helpers (a closed cycle included) is unrelatable; an unrelatable importer or a doubt file adds `unknown-module` with its detail; rules still accumulate (the hop runs even when another rule already fired).
- **(d) Drift.** Drift files are test files changed between the map's base and the working tree; their nodes are selected and excluded from "unaccounted"; an unresolved context is dropped only when exactly one collected or drift test file prefixes it and that file is a drift file; a failed listing or more than `DRIFT_LIMIT` is `map-stale`.
- **(e) The invariant holds.** Drift and smoke nodes never count as a changed path's evidence; a path whose own nodes, contexts and hop are empty still fails broad.
- **(f) Scope.** No change to the probe or any function it calls, `SELECTOR_VERSION`, the tiers, `FAIL_BROAD_RULES`, `capture_map` or `gate_balance`; no existing test changed.

Consumers that must accept it: `run_shadow` and the shadow ledger (the report's keys are unchanged); S3b's `--select` (it reads `nodes`); the probe (byte-identical).

**Round 4's stop rule (the brake of 2026-12-02 06:23Z; put in the reviewer's brief verbatim).** Round 4 is the last round the brake grants. Review `git diff --cached refs/tmp/b3b-r3-candidate`, limited to: `dynamic_import_names`, `imported_names`, `loader_bindings`, `import_graph`, the `_GRAPH_LOADERS` comment, the replaced and added tests, the amended contract lines (sections 2, 7, 14, 16), and the mutation rows added or rerun. Verify that: R3-F1 to R3-F4 are closed; the ambiguous-name rule leaves no false edge for a module beside a directory or a package; every statement about Python's import system in the amended text has a section 14 row whose command you may rerun (property (b5)). A finding blocks this round only if it is a P1, a P2 with ordinary reach in a line this repair edits or adds, or a false sentence this repair adds. Behaviour inside named blind spots 1 to 12 is not a finding. Report any other finding with its severity, reach and regression flag; it does not change the verdict on the repair; the orchestrator records it and brings it to a new brake decision if convergence requires a repair. Wording findings outside the repair are carried to S1c1-R2. (The brake named blind spots 1 to 11; blind spot 12, the ambiguous file's relative imports, was named by this amendment with census 0, and a reviewer may contest that naming as a finding of this round.)

**(g) Round 5's stop rule (the second brake of 2026-12-02 07:28Z; put in the reviewer's brief verbatim).**

> Round 5 is the last round the second brake grants. Review `git diff --cached <round-4 candidate ref>`, limited to: `ImportGraph`, `import_graph`, `select`'s hop block, the changed and added tests, the four rewritten sentences, blind spots 2 and 12, property (b3), PY-16 and the mutation rows added or rerun. Verify that:
> - R4-F1 is closed: the reviewer's measured-child probe now reads `fail-broad` with `unknown-module`.
> - Any ambiguous tracked file makes every hop doubt, whatever contexts a path has.
> - `importers` holds no edge to an ambiguous file.
> - Every statement about Python's import system in the delta has a section 14 row.
>
> A finding blocks this round only if it is a P1, a P2 with ordinary reach in a line this repair edits or adds, or a false sentence this repair adds. Behaviour inside named blind spots 1 to 11 is not a finding (12 is closed). Report any other finding with its severity, reach and regression flag; it does not change the verdict. Wording findings outside the repair are carried to S1c1-R2.

(The four rewritten sentences are listed in section 17's round-4 entry; PY-17 backs blind spot 2's new clause. If round 5 is also BLOCKED, no further repair is drafted: the second brake's pre-stated decision for a third brake is in section 17.)

## 12. What this does NOT change

The hub patterns, `wide-reach` and the narrowed `change-deleted`/`change-renamed` (S1c2); body-only narrowing (deferred, S1c1-D1); the map's schema, the capture and `SELECTOR_VERSION`; the probe and its tests; rule 3 and S2a's flag; the `dynamic-import` rule and the shared AST helpers it uses (`import_aliases`, `render_callee`, `canonical_callee`, `DYNAMIC_IMPORT_CALLEES`, `dynamic_import_sites`); `capture_map` (round 2's F4 goes to S2b, section 9); `--gate-balance`; any gate, receipt or standing order.

## 13. Acceptance criteria

1. P-1 to P-3 and P-5 to P-12 each match once on main after B3a (S2a's tree), in order; P-4 is withdrawn. P-11 matches only there: its SEARCH is the bullet S2a's P-35 adds, so it matches 0 times at `6df942d8`, R and C0c by design.
2. The focused command passes; the selector file gains 74 collected.
3. The campaign of section 7 kills every row as stated, on the committed files, with both sha256 values recorded; no row of the first campaign is carried over; a row of the round-2, round-3 or round-4 campaign stands only by section 7's recorded proofs (the stand lists after round 4), the void list is not run, and the rerun (5) and new (5) lists run after M0 (`287 passed, 2 skipped`).
4. Section 8: the probe's sha256 equals S2a's; the smoke set passes in at most 120 s serially (wall seconds recorded); the real-tree graph prints `unreadable= ambiguous=` with nothing after either.
5. Before the review, the orchestrator records, for each test in section 6's "Unrepaired candidate" column marked "fails", that it fails on the first candidate's selector for the reason stated, and for each round-2 test, that it fails or passes on the round-2 candidate's selector (`dbafdbce`) as section 6 states (15 fail, 6 controls), and for each test round 3's repair adds or changes, that it fails or passes on the round-3 candidate's selector (`2b0ebe17`) as section 6 states (10 fail, 10 controls), and for each test round 4's repair adds or changes, that it fails on the round-4 candidate's selector (`4c41ef39`) as section 6 states (3 on behaviour, 3 only on the missing attribute, 0 controls). Before the build, the orchestrator runs section 14's rows PY-12 to PY-15 (and, after round 4, PY-16 and PY-17, and after round 5 PY-18: run 2026-12-02) and records each output; a row whose output differs deletes its statement (or the Architect rewrites it).
6. `gen_ad_ledger.py --check` exits 0 and `tests/test_ad1184_ad_ledger.py` passes.
7. The scope check of section 9 (the S1c1 commit against its own parent) lists exactly the six paths named there.
8. Section 11's properties hold.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-01, at `6df942d8`; rows marked 2026-12-02 read on S2a's commit `74fa1b4c` with `git show 74fa1b4c:<path>`, or in the worktree at C0c `568d83e5`)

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
| the smoke files (revised 2026-12-02, at R) | `git ls-files tests/test_config.py tests/test_events.py` | both tracked |
| their size and marks (revised 2026-12-02, at R) | Grep count `^\s*(async )?def test_` in each; Grep `ProbOSRuntime\|subprocess\|sleep\(\|process_timing` in each | 17 + 33 = 50 functions; 0 hits |
| no smoke-file literal in the selector tests (2026-12-02) | Grep `test_events\.py\|test_runtime\.py\|test_config\.py` in `tests/test_ad1270f_impact_selector.py` (at R) and in P-10's text | none in either |
| the smoke timing, three files (2026-12-02, orchestrator's request, not re-derived) | section 8's command with `tests/test_runtime.py` added, serial, `-n 0`, busy host (about seven other pytest processes) | Builder `130 passed`, 201.40 s wall; orchestrator `130 passed in 204.21s`, wall 205.1 s, process CPU 73.0 s; `tests/test_runtime.py` alone was about 98% of the cost |
| the smoke timing, two files (2026-12-02 02:21Z, orchestrator's request, not re-derived) | section 8's command, same worktree, 14 pytest-like processes active | `101 passed in 3.23s`, wall 3.9 s, process CPU 3.9 s (68 nodes in `test_config.py`, 33 in `test_events.py`; slowest setup 0.74 s): far below the 60 s target and the 120 s limit, which stay |
| root conftest imports | grep `^(from\|import) (probos\|tests)` in `tests/conftest.py` | `:27-33` (registry, spawner, config, four fixtures) |
| helpers are imported as `tests.` | grep `^\s*(from\|import) (tests\.fixtures\|fixtures)\b` in `tests/` | 164 occurrences in 112 files |
| synthetic repo | read `tests/test_ad1270f_impact_selector.py:79-191` | `_git`, `_commit`, `_make_repo`, `_map(contexts=...)`, `_select`, `benign` |
| tests that edit modules with no importers | read `:198-330`, `:356-505`, `:620-669`, `:1141-1174`, `:1328-1342`, `:2563-2587` | unchanged under S1c1 (section 6) |
| the dynamic-import callees (2026-12-02) | `git show 74fa1b4c:scripts/select_tests.py`, grep `DYNAMIC_IMPORT_CALLEES` | `:319-321`, `{"importlib.import_module", "__import__"}`; used at `:644` |
| a changed file with a computed name fires `dynamic-import` (2026-12-02) | same file, read `:624-649`, `:709-739` | `dynamic_import_sites`: a non-constant first argument is a finding; `code_findings` reads every changed file for it |
| the capture drops import-time lines (2026-12-02) | same file, read `:1711-1720` | `for found in data.contexts_by_lineno(name).values():` then `if context:` |
| context naming and the uncontexted detail (2026-12-02) | same file, read `:472-505`; grep `resolve to no collected node` | `context_for_node`: `path[: -len(".py")].replace("/", ".")` plus the `::` tail; detail at `:1488` |
| `Iterable`, `SELECTOR_VERSION`, `SELECTOR_SELF_PATTERNS` (2026-12-02) | same file, grep | `:136` `from typing import Any, Iterable, Sequence`; `:184` `"ad-1391.2"`; `:307` |
| a module calls its own function at import (F3; 2026-12-02) | Grep `canonical_json\|RULES_SHA256` in `src/probos/skills/violin/` | `performer.py:106` `def canonical_json`; `:112` `RULES_SHA256 = hashlib.sha256(canonical_json(RULES_V1)).hexdigest()` |
| the root conftest imports a computed-name helper (2026-12-02) | read `tests/conftest.py:27-33`; read `tests/fixtures/abortive_self_pipe.py:95-99` | `:30` imports `install_abortive_self_pipe`; `:97` `importlib.import_module(module_name)` |
| every dynamic-import call site (2026-12-02) | Grep `import_module\(\|__import__\(` in `*.py` (the worktree; S2a changes none outside the selector files) | computed names (22 sites, 21 files): `tests/fixtures/abortive_self_pipe.py:97`, `approval_ui_bridge.py:78`, `consulted_evidence_bridge.py:482`, `runtime_lifecycle.py:358`; `src/probos/maturity/report.py:95`, `maturity/registry.py:76`, `storage/registry.py:132`; tests `test_ad1196:1990`, `test_ad1197:408,410`, `test_ad1248_slice_b:543`, `test_ad1248_slice_c_one_shape:208`, `test_ad1270a_startup_receipts:127`, `test_ad1284:190`, `test_ad1328_s2b:800`, `test_bf906:594`, `test_bf924:105`, `test_bf927:527`, `test_bf934_s1:30`, `test_bf934_s2:41`, `test_bf934_s3:37`, `test_bf986:315`. Every constant-name site is a positional name with at most a constant `fromlist` list (for example `tests/test_ad1127_crew_session_lifecycle_recovery.py:2877-2879`, `tests/test_knowledge_store.py:290`, `tests/test_ad1323_continue_extension_permits.py:259`); the remaining hits are inside string literals |
| Python's relative resolution (2026-12-02) | WebFetch CPython 3.12 `Lib/importlib/_bootstrap.py` | `_resolve_name`: `bits = package.rsplit('.', level - 1)`, `len(bits) < level` raises "beyond top-level package"; `_sanity_check` refuses a relative import with no package; `__import__` level 0 imports `name`, and a `fromlist` goes through `_handle_fromlist` |
| a hyphenated name imports (F5) | the round-1 reviewer's execution, `logs/architect/inputs/review-s1c1-r1.md` F5 | `tests.test_support-lib` imported; not re-run (no Python in a drafting call) |
| no existing test makes a body-only edit (2026-12-02) | `git show 74fa1b4c:tests/test_ad1270f_impact_selector.py`, grep `_commit\(repo\|_commit_main\(` and read each site | `:133`, `:233`, `:237`, `:343` (`_advance_main`), `:481`, `:1225` commit constant-only modules; `:270`, `:840`, `:858` renames |
| no git-tracked check in the selector tests (F6; 2026-12-02) | same file, grep `tracked_files\(REPO_ROOT` | none; `REPO_ROOT` at `:28` |
| round 2's F1 to F3, F5 on the round-2 candidate (2026-12-02, round 2) | read `logs/architect/inputs/candidate-select_tests.py` (selector `dbafdbce`): Grep `import_aliases\(\|canonical_callee\(\|DYNAMIC_IMPORT_CALLEES`; the orchestrator's `probe-s1c1-r2.out.txt` | the graph reuses the shared table (`:1123` `aliases = import_aliases(tree)`, `:1137-1138`); `import_aliases` keeps one target per name, last met (`:613-623`); `DYNAMIC_IMPORT_CALLEES` is two spellings (`:319-321`); probe: wildcard fromlist, static star, six loader spellings, the scope-local alias all REPRODUCED with passing controls; `package` has 0 loads |
| the shared helpers' other callers (2026-12-02, round 2) | same file, Grep as above | `dynamic_import_sites` (`:660`, `:665-666`) and two more AST checks (`:686-691`, `:708-720`) call `import_aliases` and `canonical_callee`; so the graph gets its own tables, and these stay unchanged |
| `importlib` exports `importlib._bootstrap.__import__` under the name `__import__` (2026-12-02, round 2; **corrected after round 3, R3-F4**: it is not the builtin object, PY-1) | Grep in the venv's base `Lib/importlib/__init__.py` (CPython 3.12, `d:/ProbOS/.venv/pyvenv.cfg` home) | `:2` `__all__ = ['__import__', 'import_module', 'invalidate_caches', 'reload']`; `:62` `from ._bootstrap import __import__` |
| the tree's non-callee loader references (2026-12-02, round 2) | the orchestrator's `reach-s1c1-r2.out.txt` (3168 parsed, 57 loader call sites); Grep `builtins\.__import__` in `tests/` with 6 lines after | 5 references, 3 assignment aliases: `test_ad1270a_capability_truth.py:971` and `test_bf771_intent_authorization.py:304` `real_import = builtins.__import__`, called at `:976`, `:309` as `real_import(name, *args, **kwargs)`; `test_dotenv.py:26` `original_import = ...`, called at `:31` as `original_import(name, *args, **kwargs)`; `test_ad1124_crew_session_contract.py:1824` passes it as an argument (`_ImportRecorder(builtins.__import__)`). A fifth reference is likely `tests/test_federation_nats.py:307` (`__builtins__.__import__ if hasattr(...) else __import__`), not confirmed against the census |
| no other assignment of a loader or a loader's module (2026-12-02, round 2) | `grep -rEn --include=*.py "(=\|:=)[[:space:]]*(importlib\|builtins)(\.(import_module\|__import__))?[[:space:]]*(#.*)?$" src tests scripts` | the three aliases above only |
| no loader re-export (2026-12-02, round 2) | `grep -rEn --include=*.py "^[[:space:]]*from [^ ]+ import .*(import_module\|__import__)" src tests scripts` | four `from importlib import import_module` (`maturity/registry.py:17`, `maturity/report.py:28`, `storage/registry.py:41`, `tests/test_ad654d_internal_emitters.py:18`); no other module re-exports a loader |
| no static wildcard; runpy, `find_spec`, `importorskip`, `__builtins__` (2026-12-02, round 2) | `grep -rEn --include=*.py "importorskip\(\|run_module\(\|run_path\(\|resolve_name\(\|find_spec\(\|__builtins__\|^[[:space:]]*from [^ ]+ import \*" src tests scripts` | no `from ... import *` line; `pkgutil.resolve_name` 0; `runpy.run_module` 1 (`tests/test_ad1137_quickstart_chain.py:60`, `"probos"`); `pytest.importorskip` 11, all third-party; `find_spec` with a constant `probos` name about 10 in tests; `__builtins__.__import__` only at `tests/test_federation_nats.py:307` and in strings |
| patch targets named by string (2026-12-02, round 2) | `grep -rEo --include=*.py "patch\([[:space:]]*[\"'](probos\|tests)\." src tests scripts \| wc -l`, the same with `-l`; the same with `setattr\(` | 540 single-line `patch("probos.…")`/`patch("tests.…")` targets in 97 files; 121 `setattr("probos.…")` targets (multi-line spellings not counted) |
| the earlier S1c1 fixtures hold none of round 2's forms (2026-12-02) | Grep `import \*\|'\*'\|"\*"\|builtins\|importlib\.__import__\|:=\|= importlib\|__import__ =\|as load\|load =` in this file before round 2 | only P-2's two `"*"` filters (now removed) and five `= importlib.import_module(` calls in fixtures (calls, not references) |

Round 2's row "a wildcard imports direct submodules only" is **deleted after round 3**: `_handle_fromlist` builds `f'{module.__name__}.{x}'` for each `x` in `__all__`, but `x` may itself be dotted (PY-2), so the premise was false (R3-F2).

**Python rows (added after round 3; the class control).** Every statement about Python's import system that round 3's amendment adds or changes, in this file or in a comment or docstring of the round-4 delta, maps to one of these rows; a statement without a row is deleted. **PY-1 to PY-11 were run** by the orchestrator, 2026-12-02, with `d:/ProbOS/.venv/Scripts/python.exe logs/architect/inputs/python_rows_s1c1_r4.py` (Python 3.12.13; each row a fresh `python -I -B` with a temporary directory inserted first on `sys.path`; output `python-semantics-rows-s1c1-r4.out.txt`, `rows: 11 mismatches: []`). Quoted as each row's code and output:

| Row | Files and code | Output |
|---|---|---|
| PY-1 | no files; `importlib.__import__ is builtins.__import__`; the two types; `inspect.signature(importlib.__import__)`; `importlib.__import__ is importlib._bootstrap.__import__` | `same object: False`; `types: function / builtin_function_or_method`; `importlib signature: (name, globals=None, locals=None, fromlist=(), level=0)`; `importlib.__import__ is importlib._bootstrap.__import__: True` |
| PY-2 | `pkg/__init__.py` `__all__ = ["deep.leaf"]`, `pkg/deep/__init__.py`, `pkg/deep/leaf.py`; `__import__('pkg', fromlist=['*'])`, then (modules cleared) `exec('from pkg import *')` | `dynamic: pkg.deep.leaf loaded: True`; `static raised: AttributeError`; `static: pkg.deep.leaf loaded: True` |
| PY-3 | `plain.py` `X = 1`, `plain/child.py`; `__import__('plain', fromlist=['child'])`; `from plain import child`; `import plain.child` | `plain.child loaded: False \| has __path__: False`; `from plain import child: ImportError`; `import plain.child: ModuleNotFoundError - No module named 'plain.child'; 'plain' is not a package` |
| PY-4 | `plain.py`, `plain/child.py`; `exec('from plain import *')` | `plain.child loaded: False \| plain is the file: True` |
| PY-5 | `plain.py` `WHO = 'file'`, `plain/__init__.py` `WHO = 'package'`, `plain/child.py`; `import plain`; `import plain.child` | `plain.WHO: package \| is a package: True`; `plain.child loads: True` |
| PY-6 | `pkg/__init__.py` `def n(): return 'bound'`, `pkg/n.py` `RAN = True`; `from pkg import n`; `import pkg` | `n is the function: True \| pkg.n loaded: False`; `pkg.n attribute is the function: True` |
| PY-7 | `pkg/__init__.py` `__all__ = ["helper"]`, `pkg/helper.py`; `exec('from pkg import *')` | `pkg.helper loaded: True` |
| PY-8 | `pkg/__init__.py` `__all__ = ["other"]`, `pkg/helper.py`, `pkg/other.py`; `__import__('pkg', fromlist=['helper', '*'])` | `helper: True \| other: True` |
| PY-9 | `pkg/__init__.py` `__all__ = ["helper"]`, `pkg/helper.py`, `pkg/user.py` `from . import *`; `import pkg.user` | `pkg.helper loaded: True` |
| PY-10 | `ns/child.py` (no `__init__.py`); `exec('from ns import *')`; `import ns` | `ns.child loaded: False \| ns has __all__: False \| __path__ type: _NamespacePath` |
| PY-11 | `pkg/__init__.py`, `pkg/a.py` `WHO = 'top'`, `src/pkg/a.py` `WHO = 'src'` (only the root on `sys.path`); `import pkg.a` | `pkg.a.WHO: top` |

**PY-12 to PY-15** were listed after round 3 for the orchestrator to run before the build (no Python in a drafting call); a mismatch deletes or rewrites its statement. The round-4 reviewer reran them (below).

| Row | Command | Expected output |
|---|---|---|
| PY-12 (the builtin takes the five parameters by name) | `d:/ProbOS/.venv/Scripts/python.exe -I -c "m = __import__(name='json', globals=None, locals=None, fromlist=(), level=0); print('builtin keywords:', m.__name__)"` | `builtin keywords: json` |
| PY-13 (a bound attribute of a regular module: `from plain import child` loads no `plain/child.py`) | `d:/ProbOS/.venv/Scripts/python.exe -I -B -c "import sys,tempfile,pathlib; d=pathlib.Path(tempfile.mkdtemp()); (d/'plain').mkdir(); (d/'plain.py').write_text('child = 1\n'); (d/'plain'/'child.py').write_text('RAN = 1\n'); sys.path.insert(0,str(d)); from plain import child; print('child:', child, '\| plain.child loaded:', 'plain.child' in sys.modules)"` | `child: 1 \| plain.child loaded: False` |
| PY-14 (importing `a.b.c` runs `a` and `a.b`) | `d:/ProbOS/.venv/Scripts/python.exe -I -B -c "import sys,tempfile,pathlib; d=pathlib.Path(tempfile.mkdtemp()); (d/'a'/'b').mkdir(parents=True); [(d/p).write_text('') for p in ('a/__init__.py','a/b/__init__.py','a/b/c.py')]; sys.path.insert(0,str(d)); import a.b.c; print(sorted(k for k in sys.modules if k=='a' or k.startswith('a.')))"` | `['a', 'a.b', 'a.b.c']` |
| PY-15 (a relative import above the top-level package is refused; P-11's "as Python does") | `d:/ProbOS/.venv/Scripts/python.exe -I -B -c "import sys,tempfile,pathlib; d=pathlib.Path(tempfile.mkdtemp()); (d/'top').mkdir(); (d/'top'/'__init__.py').write_text(''); (d/'top'/'m.py').write_text('from ... import x\n'); sys.path.insert(0,str(d)); exec('try:\n    import top.m\nexcept ImportError as e:\n    print(type(e).__name__, e)')"` | `ImportError attempted relative import beyond top-level package` |

(The round-4 reviewer reran PY-1 to PY-15: all matched, `review-s1c1-r4.md`.)

**PY-16 and PY-17 (added after round 4; run 2026-12-02 by the orchestrator** with the venv's Python 3.12.13, through the same literal runner as PY-12 to PY-15; each printed its expected output):

| Row | Command | Expected output |
|---|---|---|
| PY-16 (with `plain.py` beside `plain/__init__.py`, `from probos.plain.child import VALUE` loads `plain/child.py`: the package wins) | `d:/ProbOS/.venv/Scripts/python.exe -I -B -c "import sys,tempfile,pathlib; d=pathlib.Path(tempfile.mkdtemp()); (d/'probos'/'plain').mkdir(parents=True); [(d/p).write_text('') for p in ('probos/__init__.py','probos/plain/__init__.py')]; (d/'probos'/'plain.py').write_text('WHO = 1\n'); (d/'probos'/'plain'/'child.py').write_text('VALUE = 1\n'); sys.path.insert(0,str(d)); from probos.plain.child import VALUE; print('VALUE:', VALUE, '\| plain is a package:', hasattr(sys.modules['probos.plain'], '__path__'), '\| plain.child loaded:', 'probos.plain.child' in sys.modules)"` | `VALUE: 1 \| plain is a package: True \| plain.child loaded: True` |
| PY-17 (a file whose base name holds a dot, `a.b.py`, is not found by the dotted name `a.b` with its directory on `sys.path`, and loads by path) | `d:/ProbOS/.venv/Scripts/python.exe -I -B -c "import sys,tempfile,pathlib,importlib.util as u; d=pathlib.Path(tempfile.mkdtemp()); (d/'a.b.py').write_text('X = 1\n'); sys.path.insert(0,str(d)); s=u.spec_from_file_location('m', d/'a.b.py'); m=u.module_from_spec(s); s.loader.exec_module(m); exec('try:\n    import a.b\nexcept ImportError as e:\n    print(type(e).__name__, end=chr(32))'); print('by path:', m.X)"` | `ModuleNotFoundError by path: 1` |
| PY-18 (a file under a dotted directory is imported by an ordinary name from that directory as a source root; added after round 5) | `d:/ProbOS/.venv/Scripts/python.exe -I -B -c "import sys,tempfile,pathlib,importlib; d=pathlib.Path(tempfile.mkdtemp())/'source.v1'; d.mkdir(); (d/'ordinary_module.py').write_text('X = 1\n'); sys.path.insert(0,str(d)); m=importlib.import_module('ordinary_module'); print('by name:', m.__name__, m.X, '\| file in source.v1:', pathlib.Path(m.__file__).parent.name == 'source.v1', '\| loader:', type(m.__spec__.loader).__name__)"` | `by name: ordinary_module 1 \| file in source.v1: True \| loader: SourceFileLoader` |

(In the three tables, `\|` is a literal `|` escaped for the table; type `|` in the command.)

**Statement to row map (round 3's amendment):**

| Statement | Where | Row |
|---|---|---|
| `importlib.__import__` is `importlib._bootstrap.__import__`, not the builtin object, and takes the same parameters | section 2 Spellings; P-1's `_GRAPH_LOADERS` comment | PY-1, PY-12 |
| a wildcard loads what the target's `__all__` names, which may be a deeper module | section 2; `dynamic_import_names` and `imported_names` docstrings; the doubt test's docstring; P-12 | PY-2, PY-7, PY-8, PY-9 |
| a wildcard of a target that is not a package loads nothing more | section 2; `imported_names` docstring; the doubt test's docstring; P-12 | PY-4 (regular module), PY-10 (namespace package) |
| `plain.py` beside `plain/child.py` is a module, not a package; `from plain import child` loads no `plain/child.py` | section 2 (the ambiguity bullet; option B's rejection); the ambiguity graph and select tests' docstrings | PY-3, PY-13 (after round 4 the `import_graph` docstring's example and P-11's are a definition, not a claim) |
| a package wins over a same-named module file | section 2; the ambiguity graph test's and the measured-child test's docstrings | PY-5 |
| with `plain.py` beside `plain/__init__.py`, `from probos.plain.child import VALUE` loads `plain/child.py` (round 4) | section 2's ambiguity bullet; the ambiguity graph test's and the measured-child test's docstrings | PY-16 (and PY-5's `import plain.child`) |
| a file whose base name holds a dot (`a.b.py`) is not found by the dotted name `a.b` and loads by path (round 4; narrowed after round 5 to the base name the row tests) | section 16, blind spot 2 | PY-17 |
| a file under a directory whose name holds a dot is imported by an ordinary name when that directory is on `sys.path` (after round 5) | section 2's naming paragraph; section 16, blind spot 13 | PY-18 |
| two files can map to one name; Python loads one of them | section 2 | PY-11 (the graph's own `module_name` maps both; which one loads is not modelled). After round 4 the `import_graph` docstring, P-12, the `ImportGraph` docstring, the `select` comment and the detail say only that the graph does not decide what Python loads, which is about the graph |
| a package binding `n` without importing `n.py`: `from pkg import n` loads no `pkg.n` | section 9 S1c1-R2; section 16 blind spot 11 | PY-6 |
| importing `a.b.c` runs `a` and `a.b` | section 2; `import_graph` docstring (kept, the docstring is edited) | PY-14 |
| relative imports resolved as Python does; above the top-level package refused | P-11; section 2's static-check sentence | PY-15; section 14's CPython source row |

**Each SEARCH of P-1 to P-3 and P-5 to P-10 occurs once at `6df942d8` (and so at R and C0c), and S2a does not touch it:** P-1 `select_tests.py:357-360` (S2a's P-2 ends at `:356`); P-2 `:984-986`; P-3 `:1393-1401`; P-5 `:1435-1445`; P-6 `:1466-1470` (`if reasons:` once at `:1470`); P-7 `:1482-1485` (`files_to_contexts = test_map.files_to_contexts()` once at `:1483`); P-8 `:1496-1497`; P-9 `tests/test_ad1270f_impact_selector.py:185-186`; P-10 `:1038-1041` (S2a's P-32 inserts after `:1024`). P-4 is withdrawn; it did not overlap P-5 (it edited the `code_findings` loop, `:1403-1412`), so P-5 still matches once. **P-11 and P-12 depend on S2a** (revised 2026-12-02, at R; qualified after S2a's round 2): P-11's SEARCH is S2a's P-35 bullet, which occurs nowhere at `6df942d8`, R or C0c (`grep -c "ad-1391-s2a-probe-column-and-exact-globs" PROGRESS.md` is 0 at R; the orchestrator's oracle reports 0 matches at `6df942d8` and R), so P-11 cannot be applied before S2a, and once after S2a's P-35, at `PROGRESS.md:35` right after S4c's bullet (`:34`) and before the `#1905 C1` heading, so S1c1's bullet lands at `:36`, the end of AD-1391's entry. P-12's SEARCH is `- *Shadow-only.*` (`DECISIONS.md:103` at R, once), the last bullet of AD-1391's decisions, which S2a's P-36 keeps once and last, so S1c1's decisions follow S2a's inside the entry. The two code and test files S1c1 edits hold the same blobs at `6df942d8`, R and C0c, so the line numbers above stand there; on S2a's tree (main after B3a) they shift, because S2a edits both files, while each SEARCH still occurs once (the orchestrator's oracle applied P-1 to P-10 on S2a's tree in round 1; P-1 to P-3 and P-5 to P-10 keep those SEARCH texts unchanged).

## 15. Absence Verified (2026-12-01; rows marked 2026-12-02 added after round 1)

| Claim | Run | Found | Holds |
|---|---|---|---|
| no smoke set, drift limit, import graph or body-only helper exists | grep `SMOKE\|DRIFT\|import_graph\|body_only\|module_name` in `scripts/select_tests.py` | none | yes |
| no existing test asserts the removed detail `is absent from the map` | grep in `tests/` | none (only `resolved to zero tests` at `:647`, `:773`, `:795`, `:1157`) | yes |
| the probe calls nothing S1c1 changes | the call list in section 14 against P-1 to P-8 | `select` is not called by the probe; `resolve_relative`, `dynamic_import_names`, `context_owner` and (round 2) `_spellings` and `loader_bindings` are new; round 2 calls the shared `render_callee` and edits none of the shared helpers | yes |
| round 2's names are new (2026-12-02) | `git show 74fa1b4c:scripts/select_tests.py \| grep -cE "loader_bindings\|_GRAPH_LOADER\|_spellings"` | 0 | yes |
| nothing else imports the selector | `test_no_runtime_module_imports_the_selector` (`:2481`) | the guard exists | yes |
| no tracked file holds a constant-name dynamic import the graph cannot resolve exactly (2026-12-02) | the call-site enumeration of section 14 | none (no `name=`, no relative name, no `level`, no unpacked argument; every `fromlist` a constant list); agrees with the orchestrator's reach scan | yes |
| no tracked test file has a dotted stem, and no tracked `.py` a hyphen (2026-12-02) | Glob `tests/**/*.*.py`; Glob `{src,tests,scripts}/**/*-*.py` | none; none | yes |
| no `tests/` helper sits in a closed import component without an exit (2026-12-02) | the orchestrator's reach scan (`logs/architect/inputs/reach-s1c1-r1.md`, F4), not re-derived | 0 of 60 helpers | yes, as measured |

| no tracked file holds a wildcard import, a call spelled `builtins.__import__` or `importlib.__import__`, or a name bound to two targets of which one is a loader (2026-12-02, round 2) | the orchestrator's `reach-s1c1-r2.out.txt` over 3168 parsed files; my grep of section 14 for the static wildcard | 0 each (the static wildcard re-confirmed by grep) | yes: round 2's forms are ordinary reach with 0 occurrences, and the may-analysis adds no edge or doubt on the tree beyond the three computed-name aliases |
| no tracked `.py` holds a wildcard import, static or in a `fromlist` (2026-12-02, round 3; the worktree at C0e `2254e51a`, whose tree outside `prompts/` is main `8e8a2ee8`'s) | Grep `^\s*from\s+\S+\s+import\s+\*\|fromlist\s*=\s*[\[\(][^\]\)]*['"]\*['"]` in `*.py`; then Grep `import\s+\*\|['"]\*['"]\s*[\]\),]` in `*.py` and read every hit | 0 for the first; the second's hits are all `"*"` arguments to `rglob`, `glob`, `nargs`, `domain=`, `field_validator`, `allow_methods` and similar, none an import | yes: the doubt rule turns no real file into doubt |
| no tracked dotted name is ambiguous (2026-12-02, round 3) | the orchestrator's `census_s1c1_r4.py` (`census-s1c1-r4.out.txt`), not re-derived; premise: 3168 tracked `.py`, 3168 distinct names, 100 `__init__.py`; the probe fires on a planted repository (one duplicate name, one name under a regular module, three files left out) | names claimed by two or more files 0; names with a proper prefix that is a tracked regular module 0; files the rule leaves out of the targets 0; regular modules with a same-named directory of tracked files 0 | yes, as measured: the ambiguity rule changes no real edge, and blind spot 12 has 0 cases |
| no tracked `.py` file is ambiguous or nameless, so `ambiguous` is `()` on the real tree (2026-12-02, after round 4) | the orchestrator's census on the round-4 tree with the venv's Python 3.12.13 (not re-derived here), with the earlier census above; premise: `module_name("src/a.b/c.py")` and `module_name("a.b.py")` are `None` (the probe fires) | 3168 tracked `.py` files, 3168 names, 3168 distinct; `module_name` `None` for 0; duplicate names 0; with the earlier census, names under a regular module 0 | yes, as measured: global doubt costs nothing today, and blind spot 2's nameless files are 0 |
| no test constructs `ImportGraph` (2026-12-02, after round 4: the new field needs no default) | Grep `ImportGraph\(\|\.ambiguous\|ambiguous=` in the round-4 candidate's two files (`logs/architect/inputs/r4-*.py`); the orchestrator's `git grep` of the round-4 tree | one hit: `r4-select_tests.py:1296`, `return ImportGraph(` in `import_graph`; the orchestrator: only `select_tests.py` and the tests through `selector.import_graph(...)` | yes |
| the killer fixtures of the standing rows hold no ambiguous name (2026-12-02, after round 4) | Grep `"[A-Za-z0-9_./-]+\.py"` (only the match) over this file's P-10 text | the only `X.py` beside a path under `X/` are the `plain` fixtures of the four ambiguity tests (round 3's two, round 4's two), killers of no standing row; no two paths with one `module_name` (`tests/test_group.test_nested.py`, `tests/test_a.test_nested.py` have no name; `tests/fixtures/__init__.py` and `src/probos/pkg/__init__.py` own their package names alone) | yes |
| no package binds a submodule's name without importing it (blind spot 11; 2026-12-02, round 3) | the same census, part (b); the probe fires on a planted `pkg/__init__.py` defining `n` beside `pkg/n.py` | 3124 (package, submodule) pairs over 100 packages: 0 such pairs; 0 tracked importers of `from <package> import <such a name>` | yes, as measured |
| no name is bound to a loader in one scope and a non-loader in another (blind spot 10; 2026-12-02) | the orchestrator's `reach-s1c1-r2.out.txt` (round 2's row above: "a name bound to two targets of which one is a loader") | 0 | yes, as measured |
| the earlier S1c1 fixtures hold no ambiguous name (2026-12-02, round 3) | Grep `"(src\|tests\|scripts)/[A-Za-z0-9_./-]+\.py"` (only the match) in this file before round 3's tests were added; `tests/test_ad1270f_impact_selector.py:119-131` (`_make_repo`) | no path `X.py` beside a path under `X/`, and no two paths with one `module_name` (`tests/test_group.test_nested.py` and `tests/test_a.test_nested.py` have no name: a part holds a dot) | yes |

**Not verified:** that the tests pass and the rows die (no pytest in a drafting call); the smoke set's wall time and the real-tree graph (section 8 measures both); the live hop's cost beyond the reviewer's measurement (about 20 s per hopping run). After round 3: Python rows PY-12 to PY-15 (section 14 gives each command and expected output; the orchestrator runs them before the build); the round-3-candidate column of section 6 (the orchestrator runs it); the two ambiguity censuses and the blind-spot-11 census were run by the orchestrator, not re-derived here. After round 4: the round-5 tests and rows C66 to C70 (not run in a drafting call); the round-4-candidate column of section 6 (the orchestrator runs it); PY-16, PY-17 and the nameless-file census were run by the orchestrator, not re-derived here. After round 5: PY-18, the dotted-path census and the comparison with the parent selector (`probe-r5f1.out.txt`, `probe-r5f1-select.out.txt`) were run by the orchestrator, not re-derived here.

## 16. Prior Art and Blind Spots

Date used: 2026-12-01, re-checked 2026-12-02; `docs/research/reference-projects.md` lists no test-selection project, so no overdue row applies. The round-1 repair added no external search: it repairs review findings, and the one external fact it needs (Python's relative-import rule) is cited from CPython's source (section 14). Round 2 added none either: it read two external facts from CPython 3.12's own `Lib/importlib` on this host, and **round 3 showed both stated wrongly** (R3-F4: `importlib.__import__` is not the builtin object; R3-F2: `__all__` may name a deeper module). Reading the source was not evidence of behaviour. Since round 3, every statement about Python's import system has an executed row (section 14, PY-1 to PY-17 after round 4, PY-1 to PY-18 after round 5). Round 3 added no external search: the repair is to treat what the AST cannot bound as doubt. A may-analysis of bindings (every target any scope may give a name) is the standard flow-insensitive over-approximation; scope-exact resolution was rejected (section 2).
- **pytest-testmon** fingerprints executed code by method and treats a change that alters a method's signature as a change to its class and module, so every user of the module reruns ([PyPI](https://pypi.org/project/pytest-testmon)). **Deferred (revised after round 1):** the draft adapted this as body-only versus module-level, decided by AST because the map holds files, not blocks. Round 1 showed that the AST cannot tell which bodies run at import; testmon's split rests on line data, which our capture drops for import time. S1c1-D1 carries it.
- **Bazel/Buck-style reverse dependencies** are transitive. **Rejected** for the one-hop bound (section 2, rejected designs).

**Blind spots:**
1. **Two hops.** A module `A` that re-exports `B`'s constant at import time, used by tests of `C` that import only `A`, is two hops from `B`. The nightly is the backstop (design answer, decision 1).
2. **Path-run code.** A module loaded by path (`spec_from_file_location`, the scripts the tests load) has no import edge. A `scripts/` file is still `unknown-module` when it changes (P-3 keeps that), and a script that imports a changed module makes the hop doubt. A path the graph does not name (`module_name` is `None` because a part holds a dot) is no target in the graph. A dotted base name such as `a.b.py` is not found by the dotted name `a.b` and loads by path (PY-17); a dotted directory part is blind spot 13. Census 0 (3168 names for 3168 tracked `.py` files, section 15; added after round 4, narrowed after round 5).
3. **A wide hop reads `selected`.** A module-level edit to anything `tests/conftest.py` imports selects every test under `tests/`. That is correct and equals the full suite; S1c2's `wide-reach` is to label it full. Now that every edit hops, this happens for function-body edits too.
4. **A helper both imported and run by path** is followed only through its importers. The tests that run it by path are missed unless they also import it or the map relates them; the nightly is the backstop.
5. **Untracked files** neither import nor drift (git lists tracked files only), as the selector's docstring already states (`:76-79`).
6. **Computed dynamic-import names (added after round 1).** `importlib.import_module(name)` with a computed `name` adds no edge. 22 call sites today (section 14). A test that reaches a module only that way and depends only on its import-time state is missed; a test that runs the module's functions is in the module's map contexts anyway. Treating each site as an importer of every module would make every hop the whole suite (`tests/conftest.py:30`). The nightly is the backstop. Since round 2 a computed name passed to any recognised spelling (section 2) is followed no further either.
7. **Body-only narrowing (S1c1-D1, deferred).** An exact rule needs each measured file's import-time line numbers (coverage's empty context, dropped at `select_tests.py:1720`), so that an edit is body-only only when none of its changed lines ran at import. That is a capture change (S2b's domain); considered, deferred.
8. **A loader reached other than by a recognised call head (added after round 2).** Section 2 lists the spellings and binding forms the graph reads; anything else is not followed: a loader passed as an argument (`functools.partial(importlib.import_module, ...)`, `map(importlib.import_module, ...)`), through `getattr` or a subscript, as a tuple target or a parameter, re-exported by another module, `__builtins__.__import__` (in an imported module `__builtins__` is usually the builtins dict), or a private loader (`importlib._bootstrap._gcd_import`). Today: 5 non-callee references to `builtins.__import__`, all save-and-wrap in tests that pass a computed name on (section 14), 0 re-exports. Doubt on each would make those test files unreadable and every hop full. A changed file holding such a call may also escape `dynamic-import`, which knows its two spellings only; that rule is probe-facing and unchanged. The nightly is the backstop.
9. **Module names in strings passed to other APIs (added after round 2).** `unittest.mock.patch("probos.x.y.f")` and `monkeypatch.setattr("probos.x.y.f", ...)` import `probos.x.y` when the test runs, `importlib.util.find_spec("probos.x.y")` imports the parent package `probos.x`, `runpy.run_module` runs a module, `pkgutil.resolve_name` imports one. Counted 2026-12-02 (section 14): 540 single-line `patch` targets in 97 files and 121 `setattr` targets naming `probos.` or `tests.`; about 10 constant `find_spec` names; 1 `runpy.run_module("probos")`; 0 `resolve_name`; 11 `importorskip`, all third-party. Such a call runs inside a test, so a first import there is recorded under that test's context; the miss is a test that reaches a module only by a string, after another file imported it at collection. Most such files also import the module (not counted). **Considered, deferred:** following them needs a per-API rule for which part of the string is a module; the nightly is the backstop.
10. **A name bound to a loader in one scope and to a non-loader in another (added after round 3; item S1c1-R2).** The may-analysis keeps both targets, so a call of the non-loader with a constant string naming a tracked module adds an edge Python does not take (false evidence: it can make a change to that module read `selected`). Detecting it would need a second closed list of non-loader binding forms (`def`, parameters, `for`, `with`, `except`) and would reverse round 2's F3 tests. Census: 0 such names in the tree (section 15). P3, contrived, not a regression.
11. **A package that binds a name without importing its own submodule (added after round 3; item S1c1-R2).** If `pkg/__init__.py` binds `n` and does not import `pkg/n.py`, `from pkg import n` returns the bound object and loads no `pkg.n` (PY-6), but the graph gives `pkg/n.py` that importer. Census: 0 of 3124 (package, submodule) pairs, 0 importers (section 15). P3, contrived, not a regression.
12. **An ambiguous file's relative imports (added after round 3; closed (round 4 brake)).** Closed: while any tracked file is ambiguous, every hop is doubt (`ImportGraph.ambiguous`, section 2), so no edge read from an ambiguous file's relative imports can narrow a run. The number is kept because the stop rules cite it. The text as recorded after round 3: a file whose name is ambiguous is no target, but as an importer its relative imports are read against its own name (section 2). If Python cannot import it under that name (`plain/child.py` beside `plain.py`, PY-3), those edges may be false. Census: 0 ambiguous files (section 15). Making such a file doubt would turn every hop full whenever one exists; dropping its edges would lose real ones when it runs by path.
13. **A path the graph does not name, imported from another source root (added after round 5, R5-F1; item S1c1-R2).** The graph names files from two source roots only, the repository root and `src/`. A file under a directory whose name holds a dot (`source.v1/ordinary_module.py`) has no `module_name`, so it is no target. Yet Python imports it by an ordinary name when that directory is on `sys.path` (PY-18), so its importers give no hop. A change to such a file under `src/probos` reads as it did in the parent: unmeasured, `fail-broad` (`unknown-module`); measured, `selected` on its map contexts (the orchestrator's `probe-r5f1-select.out.txt`). The class is the same as a module imported under a name other than its repo-relative one (blind spot 2; the rejected `sys.path` design, section 2). Census 0: no tracked `.py` file has a dotted directory part or a dotted base name (`probe-r5f1.out.txt`, 3168 files). P3, not worse than the parent.

## 17. Review history (append-only)

- **Draft (2026-12-01, about 19:30Z).** Drafted by `claude-architect` (headless) at `6df942d8`, slice 2 of batch B3, to build after S2a on PROCEED. Not run: pytest, the mutation rows, the probe, the smoke timing.
- **Revision (2026-12-02, after S2a's round 1).** P-11 now anchors on S2a's P-35 bullet, so S1c1's bullet follows S2a's at the end of AD-1391's entry (the draft's `#1905 F5` anchor had moved under PR #2009's `#1905 C1` entry: S2a finding 2). P-12 unchanged (its anchor is inside AD-1391's entry). Base restated as R. No code or test pair changed.
- **Revision (2026-12-02, about 02:21Z, after the smoke-timing hard stop).** **The stop:** section 8's three-file smoke timing ran over the 120 s limit, twice, serial `-n 0` on a busy host (about seven other pytest processes): Builder `130 passed` in 201.40 s wall; orchestrator `130 passed in 204.21s`, wall 205.1 s, process CPU 73.0 s. **Decision (B), Architect consult of 02:16Z:** drop `tests/test_runtime.py` from `SMOKE_TEST_FILES`. It builds a real `ProbOSRuntime` per test (about 180 of the 205 s), and its CPU alone exceeds the 60 s target, so a quiet host would not bring the set under it. Runtime and startup edits already run full (`select_tests.py:295-296`); a two-hop chain is the nightly's. **Rejected:** (A) rerun on a quiet host: the CPU stays over the target, so it only delays the resize; (C) substitute another file: its timing could not be measured read-only; (D) select single nodes: rewrites P-7 and adds rows for a shadow-only set; (E) raise the limit: section 8 forbids changing the rule, and every selected run would carry about 200 s of runtime boots. **Measured after (B)** (02:21Z, same worktree, 14 pytest-like processes active): `101 passed in 3.23s`, wall 3.9 s, process CPU 3.9 s (68 + 33 nodes; slowest setup 0.74 s), so `tests/test_runtime.py` alone was about 98% of the three-file cost; the 60 s target and 120 s limit stay. **Changed:** P-1 (the tuple and its comment; the orchestrator's request called this P-2), section 2's smoke paragraph, P-11's bullet (two files), section 8's timing command, section 14's smoke rows (17 + 33 = 50 functions, re-verified at R; the timings), row C23 (nine more files, sorted, so the tuple reaches 11; with two files "eight more" makes 10 and survives `<= 10`), and section 7's campaign rule (M0 and C23 rerun; the rest stand on the AST and literal checks). C22 unchanged (its test reads `SMOKE_TEST_FILES[0]`, still `tests/test_config.py`). P-12 and section 3 do not name the files and are unchanged. **Blobs:** this revision changes the blob of `scripts/select_tests.py` after P-8 (the tuple and its comment only); the test file's blob after P-10 stays `0676237586e7e5e50eecc68b5017f4f7ed06683c` (P-9 and P-10 unchanged; neither names a smoke file).
- **Revision (2026-12-02, after 02:35Z, after S2a's round 2; `logs/architect/inputs/review-s2a-r2.md`).** **Finding 2 of S2a's round 2** (P3, ordinary reach, a regression of the first revision, no size finding): the Base paragraph ("No SEARCH below overlaps a region S2a changes") and section 14's summary ("Each SEARCH occurs once at `6df942d8`, and S2a does not touch it") were false for P-11, whose SEARCH is S2a's P-35 bullet (the orchestrator's oracle: 0 matches at `6df942d8` and R, once on S2a's staged tree). The Base sentence was also false for P-12, whose SEARCH is P-36's own (P-36 re-emits it once), though section 14 already said so correctly. **Repaired:** both summaries now cover P-1 to P-10 only and state how P-11 and P-12 depend on S2a; acceptance 1 says P-11 matches only on S2a's commit. **Chain sweep** (S2a's finding 1 is the same class): Base names C0c as S2a's parent and states that R's blobs are C0c's; section 9's scope check is the S1c1 commit against its own parent (the earlier `<S2a's commit>..HEAD` would also list the base's paths once the base is merged in for B3's gate), and acceptance 6 matches; section 14's last sentence said "five" files (S2a's count): S1c1 edits two, whose line numbers stand at `6df942d8`, R and C0c and shift on S2a's commit. Checked and true as written: section 3 step 1 ("On S2a's commit"), P-11's label ("once on S2a's tree"), the smoke rows "at R", the `PROGRESS.md:35`/`:36` and `DECISIONS.md:103` line numbers (re-read at R first-hand; prompt-only commits leave both files). No SEARCH or REPLACE text changed: every oracle blob stands.
- **Revision (2026-12-02, about 03:30Z, after S1c1's review round 1; `logs/architect/inputs/review-s1c1-r1.md`, reach `logs/architect/inputs/reach-s1c1-r1.md`).** **Findings:** BLOCKED on staged tree `80095808`. F1 (P2): constant dynamic-import forms dropped (`name=`, a relative name with `package`, `__import__` `fromlist` submodules). F2 (P2): drift ownership by a dotted string prefix exempts another file's context. F3 (P2): blanked-AST equality does not prove import-time effects unchanged (`SNAPSHOT = snapshot()`; production `performer.py:112`). F4 (P2): closed helper cycles treated as relatable. F5 (P2): `isidentifier()` rejects names Python imports (`tests.test_support-lib`). F6 (P3, injected-only): the smoke-set test does not check tracked-ness. **Design: suspect.** The five P2s are one pattern, not five edge cases: each place where the graph or the classification met what it could not resolve read it as "nothing there" (a dropped edge, an exempt context, an assumed-safe body, a cycle without an exit, an unnamed file). The repair keeps the mechanism and inverts those defaults (doubt selects more), and removes the one shortcut whose safety cannot be decided from the AST. **Triage** (the convergence rule; reach classed by the repository's convention that ordinary means reachable by valid code a contributor may write, not only by code present today, since the selector must stay correct on the next change): F1, F2, F4 and F5 are ordinary reach with 0 occurrences today (valid Python each; F1 and F2 also regressions of the parent, which went broad): **repaired**. F3 is ordinary reach with real occurrences (at most 41 of 1122 `src/probos` modules): **repaired**. F6 is injected-only, P3, not a regression: **recorded** as S1c1-R1 (section 9), with the false word "tracked" removed from P-1's comment, section 2 and the test's name. **Repairs:** F3: body-only narrowing removed (`blank_bodies`, `body_only_edit`, `previous_source` and P-4 withdrawn), every added or modified `.py` under `tests/` or `src/probos/` hops (P-6), deferred as S1c1-D1 (section 16, blind spot 7). Name-based reachability was rejected as a heuristic with holes (section 2). F1: `dynamic_import_names` and `resolve_relative` (P-2) resolve the constant forms exactly as CPython does; any other constant-name call is doubt (its file joins `unreadable`, the P-6 detail now says "cannot be read, parsed or resolved"); computed names stay unfollowed (blind spot 6, with its reach); `_DYNAMIC_IMPORT_PARAMETERS` (P-1). `resolve_relative` also corrects the first candidate's off-by-one level bound (C26). F2: `context_owner` (P-2) and the owner check over collected and drift files (P-5). F4: helpers are unrelatable unless they reach a non-helper importer through helpers (the `leading` fixpoint in `importer_nodes`, P-2). F5: `module_name` accepts every part without a dot (P-2). **Tests:** 18 functions / 36 collected become 25 / 44 (removed: the body-only select test and `test_body_only_edit` (12); merged: the module-level test into a 3-case hop test; added: keyword-name, hyphen, helper-cycle, helper-chain, two-owner, `test_context_owner` (3), constant resolutions (4), doubt (5), computed-name control; changed: the `module_name` table (hyphen now named, dotted stem added), the graph test (`tests/sub/test_beyond.py`), the unparseable detail, the smoke test's name). Section 6 now names, per test, what it shows on the unrepaired candidate. **Rows:** C1 to C4 withdrawn; C7, C10, C11, C15, C17 new mutants; C26 to C42 added; the first campaign does not carry over (section 7). **Size:** about 260 source and 490 test lines, one milestone. **Chain sweep (B3 split, base = main after B3a):** header line, Status, Base (parent = main after B3a or a prompt-only commit on it; the four oracle blobs equal S2a's tree; a re-check if main moved), section 3 steps 1 and 5, section 4, section 8 (B3b's gate), section 9 (B3b's own gate command, label `ad-1391-b3b`, the scope check against the commit's own parent with the new parent named), section 10 P-11's label, section 13 items 1 and 7, section 14's summary (P-4 withdrawn, P-5 unaffected; "S2a's tree (main after B3a)"). Checked and true as written: P-11's and P-12's SEARCH dependence on S2a (unchanged SEARCH texts), the `6df942d8`/R/C0c line numbers, section 2's probe paragraph. **Blobs:** both code files' blobs after P-10 change; the oracle computes them.
- **Revision (2026-12-02, about 05:30Z, after S1c1's review round 2; `logs/architect/inputs/review-s1c1-r2.md`, the orchestrator's probe `probe-s1c1-r2.out.txt` and reach `reach-s1c1-r2.out.txt`).** **Findings:** BLOCKED on staged tree `624356d3` (selector `dbafdbce`, test file `ec7b6ed7`). F1 (P2): `"*"` in a constant `fromlist` dropped (the static `from pkg import *` has the same hole, found by the orchestrator). F2 (P2): `from builtins import __import__ as load` not a loader (and five more spellings: `builtins.__import__`, `importlib.__import__`, an assignment alias, `functools.partial`, `map`). F3 (P2): the flat alias table lets a binding in an unrelated scope overwrite a loader alias. F4 (P2, pre-existing): `capture_map` queries coverage by the normalised name on Windows and loses every context. F5 (P3, size): `dynamic_import_names` never reads `package`. All five reproduced first-hand by the orchestrator, each with a passing control. **Design: suspect** (the recognition layer, not the graph): the graph decided that a call is a loader call through the probe-facing detector's must-style table (one target per name, the last met; two spellings), so "unrecognised reads as not a loader" is round 1's fail-open default one layer down. **Options ranked:** (A, chosen, refined) a graph-local closed list (`_GRAPH_LOADERS`, `_GRAPH_LOADER_HOSTS`) and a may-analysis of bindings (`loader_bindings`, `_spellings`), wildcard as an edge to every direct submodule; the shared helpers and the probe untouched. (B) the reviewer's three point fixes: closes the three reported spellings, leaves assignment aliases, `from importlib import *` and other binding forms for round 3 (the instance-by-instance pattern). (C) doubt on any loader reference outside the recognised forms: the tree's 5 save-and-wrap references would make their test files unreadable and every real hop full (section 8 forbids). (D) scope-exact resolution: exact, several times the code, no case in the tree that the may-analysis gets wrong. **Wildcard: edges, not doubt.** `_handle_fromlist` imports only `f'{module.__name__}.{x}'` for `x` in `__all__`, so every tracked direct submodule is an exact superset; doubt would make a valid `from pkg import *` turn every hop full for no safety gain (0 wildcards either way). **Triage** (convergence rule; reach by the round-1 convention): F1, F2, F3 ordinary reach with 0 occurrences, regressions of the parent: **repaired** as one root cause with the static twin and the spelling class. F4 pre-existing, outside the slice (`capture_map` is S2b's, section 11 (f)): **recorded** as #1968 item S1c1-F4 for S2b (section 9); no S2b contract exists to amend. F5 a leftover this change made (AD-1359): **deleted**. R1-F6 stays recorded (S1c1-R1). **Repairs:** P-1 adds `_GRAPH_LOADERS` and `_GRAPH_LOADER_HOSTS`; P-2's `dynamic_import_names` loses `package` and keeps `"*"` as `name.*`; `_spellings` and `loader_bindings` are new; `imported_names` reads loader calls through them and keeps `base.*`; `import_graph` expands `a.*` to direct submodules. **Tests:** 5 functions / 21 collected added (30 / 65): every loader spelling and binding form (9), bindings in other scopes (3), wildcards (2), the three gaps through `select` (3), blind spot 8 as no edge and no doubt (4); 15 fail and 6 pass on `dbafdbce`, none by a missing name. **Rows:** C41 gains a killer; C43 to C58 added; the campaign rule (section 7) keeps C5 to C13 and C16 to C32 from the round-2 campaign by a recorded proof and reruns M0, C14, C15, C33 to C58. **Blind spots:** 8 (a loader not reached by a recognised call head; 5 today) and 9 (module names in strings passed to `patch`, `setattr`, `find_spec`, `runpy`; counted); 6 notes the new spellings. **Size:** about 340 source and 670 test lines, one milestone. **Chain sweep:** header (Revised by, Estimated tests), section 2 (graph bullets, the closed list, the `dynamic-import` sentence, size, two rejected designs), section 3 step 2, section 6 (rows, counts, the round-2 paragraph), section 7, section 8 (the real-tree check now covers the three aliases), section 9 (S1c1-F4), P-11, P-12, section 11 (b2), section 12, section 13 items 2, 3, 5, sections 14 to 16. Checked and true as written: the base (`HEAD` `c821abfb` on main `8e8a2ee8`; the four blobs equal the Base paragraph's), every SEARCH text (round 2 edits REPLACE texts only, so section 14's once-only summary stands), `SELECTOR_VERSION`, the tiers and the probe's call list. **Blobs:** both code files' blobs after P-10 change again; the oracle computes them.
- **Revision (2026-12-02, about 06:40Z, after S1c1's review round 3 and the round-three brake; `logs/architect/inputs/review-s1c1-r3.md`, `probe-s1c1-r3.out.txt`, `arch-brake-s1c1-r3.console.txt`, `census-s1c1-r4.out.txt`, `python-semantics-rows-s1c1-r4.out.txt`, `campaign-b3c-results.md`).** **Findings:** BLOCKED on reviewed tree `151360da` (selector `2b0ebe17`, test file `7c8ee68e`). R3-F1 (P2, ordinary, regression against the parent and round 2): a wildcard of a regular module `plain.py` gave `plain/child.py` a false importer, so `select` read `selected` (3 nodes) where the parent read `fail-broad` (17), leaving out a failing path-loading test. R3-F2 (P2, ordinary, regression against the parent): `__all__ = ["deep.leaf"]` loads `pkg.deep.leaf` in the wildcard call itself; round 2's direct-only premise was false. R3-F3 (P3): edge containment over round 2 is disproved (a newly recognised unresolvable call makes its file doubt). R3-F4 (P3): `importlib.__import__` is not the builtin object. The orchestrator reproduced all four in real Python. **Design line (the brake, 06:23Z):** `Design: suspect`: the contract treated an edge that over-approximates what Python imports as safe, and twice built an edge set from what the AST cannot read; the selector reads any importer as evidence, so a false edge turns a fail-broad into a narrow run. **Decision:** continue (round 4), narrow scope; no Captain condition. **Repairs (the brake's scope rows 1 to 6):** (1) a wildcard is doubt: `imported_names` returns `None` for any `from m import *` before `resolve_relative`; `dynamic_import_names` returns `None` for `"*"` anywhere in a constant `fromlist`; the `children` map, the wildcard block and `loader_bindings`' star branch are deleted as leftovers; four docstrings updated. (2) The ambiguity rule in `import_graph`: `owners` by name, `regular` names (an owner that is not an `__init__.py`), `modules` keeps a name only with one owner and no proper prefix in `regular`; `package` unchanged. (3) R3-F3: section 2 says "adds edges or makes a file doubt; an edge Python does not take is false evidence, allowed only inside a named blind spot with a census" (also P-12 and property (b4)). (4) R3-F4: P-1's comment, section 2 and section 14's `importlib` row. (5) The class control: Python rows PY-1 to PY-11 quoted as run, PY-12 to PY-15 listed for the orchestrator to run, and a statement-to-row map (section 14; property (b5)); round 2's direct-only row deleted. (6) Blind spots 10 and 11 recorded as item S1c1-R2 (section 9) with their censuses (0 and 0); blind spot 12 (an ambiguous file's relative imports, census 0) named by this amendment. **Tests:** 30 / 65 become 33 / 71: the wildcard graph test is replaced by `test_a_wildcard_import_makes_its_file_doubt` (6, including `[star-from-importlib]` moved from the spelling test and `[relative-above-the-top]` for the order); the alias select test is renamed `test_a_loader_alias_importer_is_selected` (2; `[wildcard]` moved to `test_a_wildcard_importer_fails_broad`); added `test_a_name_the_graph_cannot_place_is_no_target` (2) and `test_a_change_to_a_file_under_a_same_named_module_fails_broad`. On the round-3 candidate: 10 fail, 10 controls, none by a missing name. **Campaign (section 7):** stand C5 to C13, C16 to C32 (round-2 proof, extended) and C43; void C44, C54 to C58; rerun C14, C15, C33 to C42, C45 to C53 except C44 (21); new C59 to C65 (7); M0 expected `284 passed, 2 skipped`. **Size:** about 345 source and 730 test lines, one Builder milestone. **Stop rule:** section 11, for the reviewer's brief. **Chain sweep:** header (Revised by, Estimated tests), section 2 (the wildcard bullet, Spellings, Binding sources, the over-approximation sentence, the PY-14 reference, the ambiguity paragraph, Size, two rejected designs and the corrected scope-exact one), section 3 step 2, P-1, P-2, P-10, section 6 (rows, counts, the round-3 paragraph), section 7, section 8 (the importer count against round 3's), section 9 (S1c1-R2; "adds these items"), P-11, P-12, section 11 ((b2) trimmed, (b3) to (b5), the stop rule), section 13 items 2, 3, 5, sections 14 to 16. Checked and true as written: every SEARCH text (round 3 edits REPLACE texts only); the base (C0e `2254e51a` on main `8e8a2ee8`); `SELECTOR_VERSION`, the probe and every function it calls, `import_aliases`, `canonical_callee`, `render_callee`, `DYNAMIC_IMPORT_CALLEES`, `dynamic_import_sites`, the tiers, `capture_map` and `gate_balance` (no pair touches them); section 12. **Blobs:** both code files' blobs after P-10 change again, and `PROGRESS.md` and `DECISIONS.md` after P-11 and P-12; the oracle computes them.
- **Revision (2026-12-02, about 07:45Z, after S1c1's review round 4 and the second brake; `logs/architect/inputs/review-s1c1-r4.md`, `probe_s1c1_r4.py`, `probe-s1c1-r4.out.txt`, `arch-brake2-s1c1-r4.console.txt`, `campaign-b3d-results.md`; #1968 comment `7338309157`).** **Finding:** BLOCKED on reviewed tree `5947bd6f` (selector `4c41ef39`, test file `092f123f`). R4-F1 (P2, ordinary reach, regression against round 3, not worse than the parent): round 3's amendment removed ambiguous names from `modules` without signalling doubt, and rested "a change to such a file fails broad" on the invariant, which fires only when a path has no evidence. A measured `src/probos/plain/child.py` beside `plain.py` and `plain/__init__.py` (valid code: the package wins, PY-16) keeps its map contexts, so its constant edit read `selected` and left out a test that imports the constant. **The orchestrator's reproduction** (`probe-s1c1-r4.out.txt`): real Python loads the child (`VALUE 1 \| plain is a package: True \| child loaded: True`); round 3 `selected`, 3 nodes with `test_constant`; round 4 `selected`, 2 nodes without it; `REPRODUCED`. **Design line (the second brake, 07:28Z):** `Design: suspect`: the amendment handled a name the graph cannot place by deleting edges and rested the guarantee on the zero-evidence invariant; the hop and evidence structure holds (the reviewer reran R3-F1, R3-F2 and PY-1 to PY-15, all matched). **Decision:** continue (round 5, the last), option (A) global doubt with two overrides: a required `ambiguous` field on `ImportGraph`, not `unreadable` (whose detail would be a false sentence for an ambiguous file); the exclusion from `modules` kept, so `importers` holds no first-owner false edge. No Captain condition: the repair only makes the selector more conservative. **Repair:** P-2: `ImportGraph.ambiguous` (required; the one constructor is `import_graph`'s, section 15) and its docstring; `import_graph` computes `ambiguous_names` once from round 3's predicate and builds `modules` (names not in it) and `ambiguous` (every owner path, sorted) from it; the `regular` set, `package` and the importer loop are unchanged. P-6: `elif graph.ambiguous:` after `elif graph.unreadable:`, adding `unknown-module` with a detail true of both clauses ("have an ambiguous dotted name (two files share it, or a proper prefix of it names a file that is not an __init__.py), so every hop is doubt, including {hopping[0]}, first={ambiguous[0]}"; the brake's suggested "share a dotted name" is false for the prefix clause and was not used). P-10: the ambiguity graph test asserts `ambiguous` and gains `[package-alone]`; the ambiguity select test asserts the ambiguous detail; added `test_a_measured_file_under_an_ambiguous_name_fails_broad` (the reviewer's scenario) and `test_an_ambiguous_name_elsewhere_makes_every_hop_doubt` (global). **The sentences the repair makes false, rewritten:** (1) `import_graph`'s docstring, "The graph cannot tell which file Python loads for such a name, so the file gets no importers and a change to it fails broad. As an importer it is read as before ... (the contract's blind spot 12)"; (2) the ambiguity graph test's docstring, "a file whose name is ambiguous has no importers"; (3) the ambiguity select test's docstring, "The child is no target and has no other evidence, so its change runs full"; (4) section 2's paragraph after the ambiguity bullets, "An ambiguous file therefore gets no importers, and a change to it has no hop evidence and fails broad by the selector's invariant" (round 3's contract line 53), and its "(blind spot 12)" sentence; (5) P-11's sentence, "has no importers in the graph, so a change to it runs full" (`PROGRESS.md:36`); (6) P-12's sentence, "the graph cannot tell which file Python loads for it, so a change to that file has no evidence and runs full" (`DECISIONS.md:107`); (7) section 2's over-approximation bullet ("an ambiguous file's relative imports (blind spot 12, 0 today)"), property (b3) ("so its file has no importers"), property (b4) ("blind spots 10 to 12") and section 9's S1c1-R2 sentence on blind spot 12. **Tests:** 33 / 71 become 35 / 74; on the round-4 candidate 3 fail on behaviour, 3 only on the missing attribute, 0 controls (section 6). **Campaign (section 7):** stand C5 to C13, C16 to C32, C43 (earlier proofs, extended by (3'')), C15, C33 to C42, C45 to C53, C59, C60, C63 (the four-part stand rule, applied row by row to `campaign-b3d-results.md`); void C1 to C4, C44, C54 to C58; rerun C14, C61, C62, C64, C65 (5); new C66 to C70 (5); M0 expected `287 passed, 2 skipped`. **Python rows:** PY-16 (backs section 2's ambiguity bullet and two test docstrings) and PY-17 (backs blind spot 2's new clause), run by the orchestrator 2026-12-02; the statement-to-row map gains both. **Census:** 3168 tracked `.py`, 3168 distinct names, none nameless, 0 ambiguous: `ambiguous == ()` on the real tree (section 15); section 8's real-tree check now prints `ambiguous=` and must print nothing after it. **Blind spots:** 12 closed (number kept); 2 gains the nameless-file clause. **Size:** about 360 source and 820 test lines, one Builder milestone. **Stop rule for round 5:** section 11 (g), verbatim, quoted here:

  > Round 5 is the last round the second brake grants. Review `git diff --cached <round-4 candidate ref>`, limited to: `ImportGraph`, `import_graph`, `select`'s hop block, the changed and added tests, the four rewritten sentences, blind spots 2 and 12, property (b3), PY-16 and the mutation rows added or rerun. Verify that:
  > - R4-F1 is closed: the reviewer's measured-child probe now reads `fail-broad` with `unknown-module`.
  > - Any ambiguous tracked file makes every hop doubt, whatever contexts a path has.
  > - `importers` holds no edge to an ambiguous file.
  > - Every statement about Python's import system in the delta has a section 14 row.
  >
  > A finding blocks this round only if it is a P1, a P2 with ordinary reach in a line this repair edits or adds, or a false sentence this repair adds. Behaviour inside named blind spots 1 to 11 is not a finding (12 is closed). Report any other finding with its severity, reach and regression flag; it does not change the verdict. Wording findings outside the repair are carried to S1c1-R2.

  **If round 5 is also BLOCKED** (the brake's pre-stated decision): no further repair; a third brake with the finding's real-tree census and whether it is worse than the parent. Census 0 and not worse than the parent: rescope the claim with no code change ("one hop where the graph can place and read every name; every known incompleteness is a named blind spot with a census"), the finding becomes blind spot 13. Otherwise: park S1c1 at the last approved state and escalate (a known regression of the parent in a selector S3b's `--select` will consume is a Captain condition). **Chain sweep:** header (Revised by, Estimated tests), section 2 (the over-approximation bullet, the ambiguity heading, bullet and paragraph, Size, rejected designs B and C), section 3 step 2, P-2, P-6, P-10, section 6 (rows, counts, the round-4 paragraph), section 7 (the rule after round 4, rows M0, C61, C62, C65, C66 to C70), section 8 (`ambiguous=`, the round-4 count), section 9 (S1c1-R2), P-11, P-12, section 11 ((b3), (b4), (b5), (g)), section 13 items 2 to 5, sections 14 to 16. Checked and true as written: every SEARCH text (round 5 edits REPLACE texts only, so section 14's once-only summary stands); the base (C0f `f24d3263` on main `8e8a2ee8`); `SELECTOR_VERSION`, the probe and every function it calls, the tiers, `capture_map` and `gate_balance` (no pair touches them); section 12; `test_the_import_graph_follows_every_import_form` unchanged. **Blobs:** both code files' blobs after P-10 change again, and `PROGRESS.md` and `DECISIONS.md` after P-11 and P-12; the oracle computes them. Tracking hunks still need the ledger regeneration (section 10).
- **Revision (2026-12-02, about 08:37Z, the third brake after S1c1's review round 5; `logs/architect/inputs/review-s1c1-r5.md`, `probe-r5f1.out.txt`, `probe-r5f1-select.out.txt`).** **Finding:** BLOCKED on staged tree `7817b01b` solely by R5-F1 (P3, ordinary reach, a wording regression against round 4). Lines 2196 and 2237 said that a file with a part holding a dot "can be loaded by path only". That is false for a dotted directory part, which Python imports by name from that directory as a source root; PY-17 tests a dotted base name only. R4-F1 was closed by the reviewer's execution. **Design line:** `Design: holds` (the measured-child probe 5 of 5 nodes; 12 doubt combinations fail broad; 8 controls match round 4). **Decision:** rescope, the second brake's pre-stated branch. Census 0 (3168 tracked `.py`, 0 dotted directory parts, 0 dotted base names; the reviewer agrees). Not worse than the parent (`select` on `src/probos/source.v1/x.py`: unmeasured `fail-broad` in both; measured `selected` with the same test in both; the control improves). No code change and no sixth round. **Changed (prompt only):** the two sentences narrowed to what PY-17 shows; PY-17's label; PY-18 added (run by the orchestrator, output as stated); line 48's naming sentence; the narrowed guarantee (section 2); blind spot 13; S1c1-R2 gains blind spot 13 and the `module_name` docstring's wording. **Unchanged:** every SEARCH and REPLACE text, the six staged paths' blobs, the trackers and the ledger. Every campaign result, the standing-rows proof and the real-tip probe stand. No Diff Reviewer pass: the commit changes no source.
