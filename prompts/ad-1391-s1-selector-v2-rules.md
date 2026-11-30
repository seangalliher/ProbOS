# AD-1391 S1a (#1968): the selector measures the change's own diff, and its fall-back tiers grow code rules

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30

**File in the repository:** `prompts/ad-1391-s1-selector-v2-rules.md`. It holds slice **S1a** of AD-1391 part 1's S1, "selector v2 rules". S1 is split in three (section 2, *Slicing*); S1b and S1c get their own prompts later.
**Status:** ready to build. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`.
**Decision this prompt carries out:** the AD-1391 design consult of 2026-11-30, recorded on #1968 (comment `IC_kwDORgp-xs8AAAABsUZ63w`). Its Q1 (fall-back tiers), Q3 (map validity) and Q6 (slices) are in `logs/architect/inputs/ad1391-design-answer.md` (gitignored), lines 17-50, 96-132 and 193-215.
**Base:** main `53fb5cfd68514e87c90a8b603abb086890e17078` (tree `61663c76931b98bdc6ce803d4c8a6ae7d6d9b6e3`), the merge of #1983 (BF-1030). Blobs at the base:
- `scripts/select_tests.py` `63580e668094d1ca298e2455a2b1e08373ea4274` (1,904 lines)
- `tests/test_ad1270f_impact_selector.py` `0523ff0dc994b594bb56b6f9510ec6212a364922` (1,917 lines)
- `PROGRESS.md` `dd5fd8962aff78891c79136cdbcc4842dc8931dc`
- `DECISIONS.md` `511598e6e1503102d06bd85b55882b132d8c64c3`

**Number:** AD-1391 is #1968's own number. Nothing new is allocated.
**Dependencies:** none. BF-1031 (#1970) and BF-1030 S1b (#1967) may land first: they touch `PROGRESS.md` and `DECISIONS.md` in other places, and section 9's anchors are chosen to survive that.
**Estimated tests:** `tests/test_ad1270f_impact_selector.py` gains 14 tests plus 4 parametrized tests (28 cases), and its live-pattern check is rewritten (11 cases become 19). Net +36 collected cases in that file (+33 before the round 1 amendment, section 16). No other test file changes.
**Scope:** `scripts/select_tests.py` and its test file, plus the tracker entries. The selector stays **shadow-only**: no gate, receipt, map capture, serial pass, `--select` consumer, nightly or standing order changes. Nothing under `src/probos` changes, so the vessel needs no restart.
**Line endings:** the four working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf`). The blocks below are LF, so match after normalising. All text is ASCII.

---

## 1. Problem

`scripts/select_tests.py` is AD-1270f's shadow-mode impact selector. Against the 77 merges since 2026-11-10 its path rules send **77 of 77** to the full suite (design answer, line 10, from the orchestrator's probe `logs/architect/inputs/fallback_rate.py`). The design consult found three defects behind that. S1a fixes the first and builds the fall-back tiers the other two need:

1. **The change set accumulates.** `select()` diffs the working tree against the map's base: `base_ref = base or test_map.base_commit` (`select_tests.py:793`), then `changed_entries(repo_root, base_ref)` (`:798`). So every merge to main since the capture lands in every later change set, and a `pyproject.toml` merged at 09:00 fires `blast-radius` on every change for the rest of the day.
2. **The map cannot see import-time code** (`dynamic_context = test_function`, `:1049`). One symptom is live today. A measured module whose changed code runs only at import has no context, so it contributes no test. Yet `select()` refuses only an empty selection for the whole change set (`if paths and not selected:`, `:918`). A change to such a module **plus** any mapped module reads as `selected`, and the first path contributes nothing. That is a path read as neutral without evidence. (S1c adds the import-aware rules; S1a closes the hole.)
3. **The fall-back tiers are path globs only.** `BLAST_RADIUS_PATTERNS` (`:217-233`) mixes the paths no map can see (dependencies, gate tooling, configuration) with hub-module name globs (`*event*`, `*protocol*`). Code that starts processes or opens SQLite is not distinguished at all.

## 2. Solution

**Diff base.** The change set becomes the working tree against `resolve_diff_base()`:
- `--base COMMIT` if given;
- otherwise `git merge-base HEAD <base_ref>`, where `base_ref` defaults to `origin/main` (`DEFAULT_BASE_REF`, new `--base-ref`).

No merge base means a new rule, `merge-base-unknown`, and fail-broad. The selector never falls back to the map's base.

Moving the diff base must not open a hole, so two checks relate the map to it instead:
- **`map-not-ancestor`:** the map's base must be an ancestor of the **diff base**, not only of HEAD (`validate_map` gains `descendant`). A map captured after the change's merge base describes code the change does not have.
- **`map-stale`** (new): any path changed between the map's base and the diff base that matches `BLAST_RADIUS_PATTERNS` or `SELECTOR_SELF_PATTERNS` fails broad. This catches a `conftest.py` merged since the capture, which is no longer in the change set. A failed listing is doubt, so it fails broad too. (Q3's 28 h vouch age joins this rule in S2.)

**The always-full tier (Q1's UNSEEN) keeps the name `BLAST_RADIUS_PATTERNS` and the rule id `blast-radius`.**
- It gains: `uv.lock`; `requirements*`; `ui/package*.json`; `.gitattributes`, `.coveragerc`, `pytest.ini`, `setup.cfg`, `tox.ini`; `scripts/_gate_*`, `scripts/_ci_*` and `scripts/ci_*` (in place of the two literal gate scripts); `config/*` (in place of `config/profiles/*`); and 19 security and authentication paths.
- The five hub patterns stay, marked for deletion in S1c, the slice that brings their replacement (one hop of importers, wide reach).
- **Why not rename it to `UNSEEN_PATTERNS`, as the design text says.** The tuple has consumers that the name and shape must keep working for:
  - `scripts/check_config_facade.py:1144-1187` reads it **by AST as one literal tuple** for its config-models tripwire;
  - ten test files assert config paths are in it (nine `test_ad1270e2*_models.py` files, e.g. `test_ad1270e2_config_models.py:320`, and `test_ad1185_config_profiles.py:1276`);
  - `test_ad1270e1_config_facade.py:940-946` parses the live literal.

  A rename buys a word and costs eleven consumer edits.

**Code rules (AST, non-test `.py` only).**
- **`process-code`:** any reference, not only a call, whose alias-canonical name starts with `subprocess.`, `asyncio.create_subprocess_`, `os.spawn`, `os.posix_spawn`, `os.exec`, `os.kill`, `os.system`, `os.popen` or `os.startfile`.
- **`storage-code`:** an import of `sqlite3` or `aiosqlite`, or a class named `*ConnectionFactory` or with a base of that name (the protocol is `src/probos/protocols.py:362`; the SQLite implementation `storage/sqlite_factory.py:12` is structural, with no base).
- **Scope.** Both rules reuse the existing `import_aliases`/`render_callee`/`canonical_callee` machinery (`:460-498`). They skip files under `tests/`, because about 270 test files use these APIs for their own fixtures (grep, section 12), and a changed test file already selects its own nodes. 66 of 1,102 `src/probos` files match today (section 12).
- **Doubt.** A changed module that cannot be read fires all three code rules (`dynamic-import`, `process-code`, `storage-code`); one that cannot be parsed fires each through its own detector. Doubt fails broad.

**The invariant: no changed path reads as neutral without evidence.**
- The selection loop now tracks, per path, the nodes that path contributes (map contexts, or a test file's own nodes).
- Any path that contributes none fails broad with `unknown-module: <path> resolved to zero tests`, even when the rest of the change selects something. This replaces the change-set-level guard at `:918`, which it subsumes.
- S1b adds the one permitted neutral disposition (a non-`.py` path with open-tracking evidence that nothing opens or names). It is recorded, never silent.

**Reporting.** `SelectionResult.base_commit` now always holds the **map's** base, which is what `run_shadow` already labels it (`"map_base_commit"`, `:1502`). A new `diff_base` field carries the diff base into `to_report()` and the shadow record. The tracked ledger row's keys are unchanged.

**`SELECTOR_VERSION` becomes `ad-1391.1`.** The semantics changed, so a map stamped `ad-1270f.1` fires `map-schema`, as the version comment (`:171-173`) requires.

**Heavier designs rejected:**
- *Compute the merge base inside `changed_entries` with `git diff A...HEAD`.* The three-dot form diffs commits only, but the selector measures the working tree (`:406`), which the gate's materialized root is. A resolved merge base keeps one code path.
- *Make every rule a pure classifier over `(path, old_source, new_source)` now, for the S1b probe.* S1a's detectors already take `(source, path)`. The per-path refactor belongs with S1b's rules, which need old contents.
- *A separate `tests/test_ad1391_selection_rules.py` (design Q6).* The firing-test pin resolves names in `test_ad1270f_impact_selector.py` (`:530-536`), and the synthetic-repo helpers live there (`:71-170`). A second file would duplicate the helpers or import a test module, and it would need a `SELECTOR_SELF_PATTERNS` entry. S1's tests stay in the one file.

### Slicing (the size decision)

S1 as the consult scoped it is about 1,500 changed lines with tests, well over one Builder milestone (about 600). It splits into three slices. Each leaves the selector green and shadow-only:

| Slice | Contents | Approx. lines |
|---|---|---|
| **S1a** (this prompt) | Diff base (`merge-base-unknown`, `map-stale`, ancestry against the merge base); UNSEEN additions; `process-code`, `storage-code`; the per-path evidence invariant; `SELECTOR_VERSION`. | ~230 source, ~260 tests |
| **S1b** | Measured rules 3 and 4 (non-`.py` paths): the string-literal name index over tracked `.py` files (exact path, directory prefix, distinctive basename); an optional open-tracking map input (section 2, *Rule 3 before S2*); `data-read-by-code`, `data-unmapped`; deleted or renamed **non-`.py`** paths go through rule 3 instead of `change-deleted`/`change-renamed`. Also the probe script, its test, and the **77-merge rerun with the 70% decision gate** (section 2, *The probe*). | ~250 source + ~200 probe, ~300 tests |
| **S1c** | Measured rules 1, 2 and 5: body-only versus module-level (AST with bodies blanked, old content from `git show <diff_base>:<path>`); one hop of importers from a static import graph at HEAD; test files that import the module; selection at test-file granularity; `wide-reach` (more than 60% of tracked test files); the hub patterns deleted from `BLAST_RADIUS_PATTERNS`. Also `SMOKE_TEST_FILES` (at most 10 files, always selected); the **drift set** (test files changed between the map's base and the merge base are always selected, and contexts of deleted ones dropped, so a test added since the capture no longer forces a full run all day; above 150 drift files, `map-stale`); `change-deleted`/`change-renamed` narrowed to `.py` outside `tests/`. | ~350 source, ~300 tests |

The probe runs at the end of S1b, so the 70% decision comes before S1c and S2 are built. S1a and S1b each fall back more, never less, than the selector at the base. One exception, by design: S1a no longer fires on merges since the capture, and `map-stale` covers those that matter.

### Rule 3 before S2 (decided now, built in S1b)

Rule 3 selects "test files that opened [the path] during capture". S2's audit hook fills that. S1b adds an optional `TestMap` field, `data_readers: dict[str, tuple[str, ...]] | None`, which defaults to `None`, and `load_map` reads it when present.
- **`None` (every v1 map):** a non-`.py` path that no test file names is **`data-unmapped`, full**. No evidence is full, never neutral.
- **Present:** the same path, with no reader and no name, is **neutral**. That is recorded as a disposition in `details`, and the S1a invariant test is extended with its one permitted exception.

So S1b ships the rule with name matching live and opening as an input S2 fills. Until S2 lands, the live selector fails broad on such paths, which is the conservative reading.

### The probe (decided now, built and run in S1b)

**What the Builder commits in S1b:**
- `scripts/selection_probe.py`. It is stdlib only, loads `select_tests.py` by path (as `_load_gate_timing` does, `:141-163`), and is read-only: it reads git objects only (`git log --first-parent`, `git diff --name-status -M -z <m>^1 <m>`, `git show <rev>:<path>`, `git ls-tree`) and never the working tree.
- It is added to `SELECTOR_SELF_PATTERNS`.
- Its test is `tests/test_ad1391_selection_probe.py`, also in `SELECTOR_SELF_PATTERNS`. It builds a synthetic repository with planted merges, one per rule plus selectable controls, and asserts each merge's exact classification and the exact summary counts. That makes it deterministic.

**How it classifies.** For each first-parent `Merge pull request #N` of `--tip` (a **pinned sha**, never `origin/main`) since `--since`, it applies S1's path and AST rules to that merge's own diff, with file contents taken from the merge and its first parent. The map-dependent rules cannot be projected without a map, so it reports two figures:
- **conservative:** every change to a file the S1c-deleted hub patterns match counts as full (hubs assumed wide);
- **optimistic:** hubs are measured.

Open-tracking evidence is taken as present and empty. That moves only the selection size, not the fall-back count: an opened-but-unnamed path is selected, not full.

**Premises.** Each one exits 2 with the reason when it fails:
- at least 30 merges;
- the AD-1270f column (the base rules, reimplemented as in `fallback_rate.py`) reproduces the earlier figure for the same window and tip, so the probe reads the same merges;
- at least one merge falls back for an S1 tier reason (the rules fire on real data);
- at least one merge is selectable under the conservative figure (the probe discriminates);
- every needed blob was read (no silent skip).

**Output:** one line per merge (sha, file count, reasons), then:
```
AD-1270f rules: full N/M
S1 conservative (hubs full): full X/M (P%)
S1 optimistic (hubs measured): full Y/M (Q%)
DECISION-GATE threshold 70%: PROCEED | STOP | INDETERMINATE
```
- PROCEED when P <= 70;
- STOP when Q > 70;
- INDETERMINATE otherwise. Hub handling decides that case, and only a real map can measure it.

**Who runs it.**
- The Builder runs it once at the pinned tip against `D:/ProbOS` and pastes the output in its report.
- The orchestrator reruns it on the frozen candidate. The output must be byte-identical (compare sha256), because the probe is deterministic. The orchestrator then posts the summary block on #1968.
- `fallback_rate.py` stays an orchestrator tool outside the repository.

**If it reads STOP:**
- S1a and S1b still go through review and the gate, and merge. They are shadow-only and fail broad more, never less.
- S1c and S2 are not started.
- The orchestrator brings the per-reason table to the Architect. The design's default is to ship only the nightly and the serial pass (design answer, line 46).

**If it reads INDETERMINATE,** the orchestrator brings the table to the Architect before S1c.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On `53fb5cfd`, record the base collected count: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270f_impact_selector.py --collect-only -q -n 0`. Apply section 5's pairs in order: P-1 to P-12 (`scripts/select_tests.py`), then P-13 to P-17 (`tests/test_ad1270f_impact_selector.py`). Run the focused command (section 6). Run the mutation campaign (section 7). Apply section 9's pairs P-18 and P-19, then regenerate the AD ledger pair (section 9). Commit: `AD-1391 S1a: the selector measures the change's own diff and grows code rules (Refs #1968)`. |
| 2 | Orchestrator | Run one consolidated focused check on the frozen candidate (section 6), then the Diff Reviewer (section 10). |
| 3 | Orchestrator | No gate for S1a alone: it rides the S1 batch gate (section 8). |

## 4. Builder: may and may not

**May:**
- wrap long lines and adjust comment wording, keeping every substring a test asserts (section 6) and every fact the comments state;
- order the new tests within the inserted block.

**May not:**
- turn `BLAST_RADIUS_PATTERNS` into anything but one literal tuple of string constants (`check_config_facade.py` reads it by AST), rename it, or rename the rule id `blast-radius`;
- change the module docstring, including the promotion condition at `:16-29`, or `capture_map`, `run_test_gate.py`, `check_config_facade.py`, or any test file other than `tests/test_ad1270f_impact_selector.py`;
- add a dependency, or an import other than what section 5 shows (none);
- run `select_tests.py --shadow` without `--dry-run` (it appends to the tracked ledger) or `--declare-enrollment`;
- fall back to the map's base anywhere when the merge base is unknown;
- commit a mutant, a `.mutbak` file or a probe output.

A SEARCH that does not match exactly once is a hard stop. Report it to the Architect and do not improvise.

## 5. Implementation

### Section 1: version, rule ids and the always-full tier (`scripts/select_tests.py`)

**P-1** (`scripts/select_tests.py`, the selector version)

SEARCH:
```
#: map. A map captured by a different selector cannot be trusted to mean the
#: same thing, so a mismatch fires ``map-schema`` rather than being tolerated.
SELECTOR_VERSION = "ad-1270f.1"
```
REPLACE:
```
#: map. A map captured by a different selector cannot be trusted to mean the
#: same thing, so a mismatch fires ``map-schema`` rather than being tolerated.
#: ``ad-1391.1``: the change set is the change's own diff (AD-1391 S1a, #1968).
SELECTOR_VERSION = "ad-1391.1"
```

**P-2** (`scripts/select_tests.py`, `FAIL_BROAD_RULES`)

SEARCH:
```
#: there are tests the selector cannot see -- so they share one ID.
FAIL_BROAD_RULES: tuple[str, ...] = (
    "map-missing",
    "map-schema",
    "map-base-unknown",
    "map-not-ancestor",
    "map-tree-mismatch",
    "change-deleted",
    "change-renamed",
    "blast-radius",
    "unknown-module",
    "dynamic-import",
    "uncontexted-test",
    "selector-self-change",
)
```
REPLACE:
```
#: there are tests the selector cannot see -- so they share one ID.
#:
#: AD-1391 S1a (#1968) adds four: ``map-stale`` (an always-full or selector
#: path changed between the map's base and the change's merge base),
#: ``merge-base-unknown`` (the change's own diff cannot be measured), and
#: ``process-code`` and ``storage-code`` (a changed non-test module starts or
#: signals a process, or touches SQLite storage).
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
    "uncontexted-test",
    "selector-self-change",
)
```

**P-3** (`scripts/select_tests.py`, `BLAST_RADIUS_PATTERNS`)

SEARCH:
```
#: ``fnmatch`` patterns over repo-relative POSIX paths. ``fnmatch`` ``*``
#: crosses ``/``, which is what makes these globs the deliberately broader
#: choice: ``src/probos/*protocol*.py`` covers ``src/probos/protocols.py`` and
#: every per-domain ``discovery/protocol.py`` alike. Any uncertainty selects
#: more tests, never fewer. Root ``conftest.py`` and ``requirements*.txt`` do
#: not exist on this tree today; they are globs rather than literals so one
#: appearing later is caught without a code change.
BLAST_RADIUS_PATTERNS: tuple[str, ...] = (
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
```
REPLACE:
```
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
```

**P-4** (`scripts/select_tests.py`, code-rule constants and the default base ref)

SEARCH:
```
DYNAMIC_IMPORT_CALLEES: frozenset[str] = frozenset(
    {"importlib.import_module", "__import__"}
)

_MEASURED_SOURCE_PREFIX = "src/probos/"
```
REPLACE:
```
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
```

### Section 2: the code-rule detectors (`scripts/select_tests.py`)

**P-5** (`scripts/select_tests.py`, after `dynamic_import_sites`)

SEARCH:
```
        if first is None or not isinstance(first, ast.Constant):
            findings.append(f"{path}:{node.lineno}: {callee}(...) on a non-constant")
    return findings
```
REPLACE:
```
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
```

### Section 3: the map is related to the diff base (`scripts/select_tests.py`)

**P-6** (`scripts/select_tests.py`, `validate_map` signature)

SEARCH:
```
def validate_map(
    test_map: TestMap, repo_root: Path
) -> list[tuple[str, str]]:
    """Rule/detail pairs for every way ``test_map`` cannot be related to HEAD.
```
REPLACE:
```
def validate_map(
    test_map: TestMap, repo_root: Path, descendant: str = "HEAD"
) -> list[tuple[str, str]]:
    """Rule/detail pairs for every way ``test_map`` cannot be related to HEAD.

    ``descendant`` is the commit the map's base must be an ancestor of.
    ``select`` passes the change's merge base (AD-1391 S1a): a map captured
    after it describes code the change does not have.
```

**P-7** (`scripts/select_tests.py`, `validate_map` ancestry)

SEARCH:
```
    ancestor = _git(repo_root, "merge-base", "--is-ancestor", base, "HEAD")
    if ancestor is None or ancestor.returncode != 0:
        problems.append(
            (
                "map-not-ancestor",
                f"base commit {base} is not an ancestor of HEAD "
                "(rebased or unrelated history)",
            )
        )
```
REPLACE:
```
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
```

### Section 4: the result carries both bases (`scripts/select_tests.py`)

**P-8** (`scripts/select_tests.py`, `SelectionResult` fields)

SEARCH:
```
    changed: tuple[ChangeEntry, ...] = ()
    base_commit: str = ""

    @property
    def changed_paths(self) -> tuple[str, ...]:
```
REPLACE:
```
    changed: tuple[ChangeEntry, ...] = ()
    #: The map's base commit (empty without a map).
    base_commit: str = ""
    #: The commit the change set was measured from: ``--base``, or the merge
    #: base of HEAD and the base ref (AD-1391 S1a). Empty when unknown.
    diff_base: str = ""

    @property
    def changed_paths(self) -> tuple[str, ...]:
```

**P-9** (`scripts/select_tests.py`, `to_report`)

SEARCH:
```
            "base_commit": self.base_commit,
            "changed_path_count": len(self.changed_paths),
```
REPLACE:
```
            "base_commit": self.base_commit,
            "diff_base": self.diff_base,
            "changed_path_count": len(self.changed_paths),
```

### Section 5: `select()` (`scripts/select_tests.py`)

**P-10** (`scripts/select_tests.py`, the diff base, the stale check and the change set; two new functions before `select`)

SEARCH:
```
def select(
    *,
    repo_root: Path,
    test_map: TestMap | None,
    map_errors: Sequence[str],
    full_nodes: Sequence[str],
    seams_dir: Path,
    base: str | None = None,
) -> SelectionResult:
    """Select tests for the current tree, accumulating every fail-broad reason."""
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
            base_commit=base or "",
        )

    for rule, detail in validate_map(test_map, repo_root):
        reasons.add(rule)
        details.append(f"{rule}: {detail}")

    base_ref = base or test_map.base_commit
    entries: tuple[ChangeEntry, ...] = ()
    if "map-base-unknown" in reasons:
        details.append("change set not computed: the map's base commit is unknown")
    else:
        entries, diff_errors = changed_entries(repo_root, base_ref)
        if diff_errors:
            # An empty measurement must not read as "nothing changed".
            reasons.update({"change-deleted", "change-renamed"})
            details.extend(diff_errors)
```
REPLACE:
```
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
```

**P-11** (`scripts/select_tests.py`, the code rules in `select`)

SEARCH:
```
    for entry in entries:
        if entry.status == "D" or not entry.path.endswith(".py"):
            continue
        source_path = repo_root / entry.path
        try:
            source = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            reasons.add("dynamic-import")
            details.append(f"dynamic-import: {entry.path} could not be read: {exc}")
            continue
        for finding in dynamic_import_sites(source, entry.path):
            reasons.add("dynamic-import")
            details.append(f"dynamic-import: {finding}")
```
REPLACE:
```
    for entry in entries:
        if entry.status == "D" or not entry.path.endswith(".py"):
            continue
        # The code rules read non-test modules only: about 270 test files use a
        # process or SQLite API for their own fixtures (git, temporary
        # databases), and a changed test file already selects its own nodes.
        code_rules = not entry.path.startswith("tests/")
        source_path = repo_root / entry.path
        try:
            source = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            unread = (
                ("dynamic-import", "process-code", "storage-code")
                if code_rules
                else ("dynamic-import",)
            )
            for rule in unread:
                reasons.add(rule)
                details.append(f"{rule}: {entry.path} could not be read: {exc}")
            continue
        for finding in dynamic_import_sites(source, entry.path):
            reasons.add("dynamic-import")
            details.append(f"dynamic-import: {finding}")
        if not code_rules:
            continue
        for finding in process_code_sites(source, entry.path):
            reasons.add("process-code")
            details.append(f"process-code: {finding}")
        for finding in storage_code_sites(source, entry.path):
            reasons.add("storage-code")
            details.append(f"storage-code: {finding}")
```

**P-12a** (`scripts/select_tests.py`, the per-path evidence invariant and both bases on every result)

SEARCH:
```
    if reasons:
        return SelectionResult(
            verdict="fail-broad",
            reasons=tuple(sorted(reasons)),
            details=tuple(details),
            nodes=full,
            full_nodes=full,
            changed=entries,
            base_commit=base_ref,
        )

    full_set = set(full)
    files_to_contexts = test_map.files_to_contexts()
    selected: set[str] = set(known_uncontexted & full_set)
    selected.update(node for node in crossing if node in full_set)
    for path in paths:
        for context in files_to_contexts.get(path, ()):
            selected.update(context_index.get(context, ()))
        if path.endswith(".py"):
            selected.update(
                node for node in full if node.split("::", 1)[0] == path
            )

    if paths and not selected:
        # A real change that resolves to no test at all is not a fast run, it is
        # a selector that decided the change needs no evidence. Structurally
        # refuse to emit that shape.
        return SelectionResult(
            verdict="fail-broad",
            reasons=("unknown-module",),
            details=(
                *details,
                "unknown-module: "
                f"{len(paths)} changed path(s) resolved to zero tests; an empty "
                "selection for a non-empty change set is fail-broad by construction",
            ),
            nodes=full,
            full_nodes=full,
            changed=entries,
            base_commit=base_ref,
        )

    return SelectionResult(
        verdict="selected",
        reasons=(),
        details=tuple(details),
        nodes=tuple(sorted(selected)),
        full_nodes=full,
        changed=entries,
        base_commit=base_ref,
    )
```
REPLACE:
```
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
    files_to_contexts = test_map.files_to_contexts()
    selected: set[str] = set(known_uncontexted & full_set)
    selected.update(node for node in crossing if node in full_set)
    unrelated: list[str] = []
    for path in paths:
        found: set[str] = set()
        for context in files_to_contexts.get(path, ()):
            found.update(context_index.get(context, ()))
        if path.endswith(".py"):
            found.update(node for node in full if node.split("::", 1)[0] == path)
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
```

**P-12b** (`scripts/select_tests.py`, the shadow record carries the diff base)

SEARCH:
```
        "base_commit": result.base_commit,
        "changed_paths": list(result.changed_paths),
```
REPLACE:
```
        "base_commit": result.base_commit,
        "diff_base": result.diff_base,
        "changed_paths": list(result.changed_paths),
```

**P-12c** (`scripts/select_tests.py`, the CLI's `--base` and `--base-ref`)

SEARCH:
```
    parser.add_argument("--base", metavar="COMMIT", help="override the map's base commit")
```
REPLACE:
```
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
```

**P-12d** (`scripts/select_tests.py`, `main` passes the base ref)

SEARCH:
```
        seams_dir=Path(args.seams_dir),
        base=args.base,
    )
```
REPLACE:
```
        seams_dir=Path(args.seams_dir),
        base=args.base,
        base_ref=args.base_ref,
    )
```

### Section 6: the tests (`tests/test_ad1270f_impact_selector.py`)

**P-13** (`tests/test_ad1270f_impact_selector.py`, the rule-id pin)

SEARCH:
```
    "uncontexted-test": "test_unaccounted_collected_node_fails_broad",
    "selector-self-change": "test_selector_self_change_fails_broad",
}
```
REPLACE:
```
    "uncontexted-test": "test_unaccounted_collected_node_fails_broad",
    "selector-self-change": "test_selector_self_change_fails_broad",
    # AD-1391 S1a (#1968).
    "map-stale": "test_map_stale_fails_broad",
    "merge-base-unknown": "test_merge_base_unknown_fails_broad",
    "process-code": "test_process_code_fails_broad",
    "storage-code": "test_storage_code_fails_broad",
}
```

**P-14** (`tests/test_ad1270f_impact_selector.py`, `_make_repo` publishes `origin/main`)

SEARCH:
```
    _git(repo, "add", "-A")
    head = _commit(repo, "initial")
    return repo, head
```
REPLACE:
```
    _git(repo, "add", "-A")
    head = _commit(repo, "initial")
    # AD-1391 S1a: the change set starts at git merge-base HEAD origin/main.
    # The initial commit stands for main, so later commits are the change.
    _git(repo, "update-ref", "refs/remotes/origin/main", head)
    return repo, head
```

**P-15** (`tests/test_ad1270f_impact_selector.py`, `_select` passes the base ref)

SEARCH:
```
        base=kwargs.pop("base", None),
    )
```
REPLACE:
```
        base=kwargs.pop("base", None),
        base_ref=kwargs.pop("base_ref", selector.DEFAULT_BASE_REF),
    )
```

**P-16** (`tests/test_ad1270f_impact_selector.py`, the new firing and discriminating tests, after the last firing test)

SEARCH:
```
    (repo / "scripts" / "select_tests.py").write_text("SELECTOR = 2\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "selector-self-change" in result.reasons
```
REPLACE:
```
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
```

**P-17** (`tests/test_ad1270f_impact_selector.py`, the live check of the always-full tier)

SEARCH:
```
@pytest.mark.parametrize(
    "pattern",
    [
        "src/probos/runtime.py",
        "src/probos/startup/*",
        "src/probos/config.py",
        "src/probos/types.py",
        "src/probos/*protocol*.py",
        "src/probos/*event*.py",
        "pyproject.toml",
        "*conftest.py",
        "scripts/run_test_gate.py",
        "scripts/_gate_pytest_plugin.py",
        "scripts/_gate_process_supervisor.py",
    ],
)
def test_blast_radius_pattern_matches_a_real_tracked_file(
    selector: ModuleType, pattern: str
) -> None:
    assert pattern in selector.BLAST_RADIUS_PATTERNS
    tracked = _tracked("*")
    assert any(
        selector.matches_any(name, (pattern,)) for name in tracked
    ), f"{pattern} matches nothing on the live tree"
```
REPLACE:
```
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
```

`test_conftest_pattern_is_a_glob_not_a_hardcoded_pair`, `test_protocol_and_event_globs_cover_per_domain_modules` and `test_requirements_glob_is_forward_looking` (`:1625-1650`) stay unchanged and keep passing. Their patterns are still in the tuple, and `requirements.txt` matches `requirements*`. S1c deletes or rewrites the protocol and event test with the hub patterns.

## 6. Tests (named) and the focused command

| Test | Property | Fails at the base? |
|---|---|---|
| `test_map_stale_fails_broad` (2 cases) | A path merged since the capture fires `map-stale`, not `blast-radius` or `selector-self-change`; the change set is the change alone. `always-full`: `pyproject.toml`. `selector-only`: `scripts/select_tests.py`, which matches only `SELECTOR_SELF_PATTERNS` (the test asserts the premise), so it is the only drift; the detail ends `it matches scripts/select_tests.py`. | yes |
| `test_merge_base_unknown_fails_broad` | No merge base: fail-broad, empty change set, no fall-back. | yes |
| `test_process_code_fails_broad` | `subprocess.run` in a changed `src` module; the exact detail. | yes |
| `test_storage_code_fails_broad` | `import aiosqlite`; the exact detail. | yes |
| `test_the_change_set_is_the_changes_own_diff_not_the_maps_base` | A merge since the capture is not in the change set; `base_commit` is the map's base and `diff_base` the merge base. | yes |
| `test_merge_base_unknown_absent_when_the_base_ref_resolves` | Non-firing control; `diff_base` is the merge base. | yes (no `diff_base`) |
| `test_map_stale_absent_when_nothing_unseen_changed_since_the_capture` | Non-firing control. | no (control) |
| `test_an_unmeasurable_drift_is_map_stale` | A failed drift listing is doubt. | yes |
| `test_a_map_newer_than_the_merge_base_is_not_an_ancestor` | Ancestry is checked against the merge base. | yes |
| `test_process_code_sees_ordinary_styles` (5 cases) | from-import alias, asyncio, `os.kill`, `os.spawnv`, a reference that is not a call. | yes |
| `test_process_code_ignores_a_name_in_prose` | AST only. | no (control) |
| `test_storage_code_ignores_a_name_in_prose` | AST only: `sqlite3`, `aiosqlite` and `ConnectionFactory` in a docstring, comments and strings fire no `storage-code` reason or detail. | no (control) |
| `test_code_rules_skip_test_files` | `tests/` is exempt from both code rules. | no (control) |
| `test_storage_code_sees_imports_and_the_protocol` (5 cases) | Both imports, a factory by name, by dotted base and by aliased base (`from probos.protocols import ConnectionFactory as CF`; the import itself is not a storage module, so only the canonicalised base fires). | yes |
| `test_process_code_absent_for_an_ordinary_module`, `test_storage_code_absent_for_an_ordinary_module` | Non-firing controls on `benign`. | no (controls) |
| `test_an_unparseable_or_unreadable_module_fails_every_code_rule` (2 cases) | Doubt fires every code rule. | yes |
| `test_no_changed_path_reads_as_neutral_without_evidence` | **The review invariant**: a path with no contributing test fails broad even when other paths select. | yes |
| `test_every_blast_radius_pattern_matches_a_tracked_file` | Every non-forward pattern exists on the tree. | no (live check) |
| `test_forward_looking_patterns_match_nothing_tracked_yet` | The forward set is honest. | yes (`.gitattributes` and `pytest.ini` are not matched at the base) |
| `test_the_always_full_tier_covers_tooling_config_and_security` (17 cases) | UNSEEN coverage by tracked path. | yes for `uv.lock`, `ui/...`, `_gate_timing`, `_ci_*`, `ci_shards`, `config/system.yaml`, `config/standing_orders/ship.md` and the three security paths |
| `test_every_fail_broad_rule_has_a_firing_test` (existing pin) | The four new ids have firing tests. | updated in this change (P-13) |

Existing tests that must still pass unchanged, and why:
- `test_an_empty_selection_for_a_real_change_fails_broad` (`:411-428`): its detail substring `resolved to zero tests` is kept.
- `test_a_diff_failure_forces_fail_broad` (`:1739-1747`): an explicit nonexistent `--base` still fires `change-deleted` and `change-renamed`; it now also fires `map-not-ancestor` and `map-stale`, and the test asserts a subset.
- `test_map_not_ancestor_fails_broad`: the sibling is not an ancestor of the merge base either.
- `test_change_renamed_fails_broad`: the rename commit sits after `origin/main`.

**Focused command** (Builder after section 5, and orchestrator on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270f_impact_selector.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py tests/test_ad1270e2_config_models.py tests/test_ad1270e2b_cognition_models.py tests/test_ad1270e2c_experience_models.py tests/test_ad1270e2d_integrations_models.py tests/test_ad1270e2e_operations_models.py tests/test_ad1270e2f_knowledge_models.py tests/test_ad1270e2g_crew_models.py tests/test_ad1270e2h_emergence_models.py tests/test_ad1270e2i_agentic_models.py -q -n 0 -p no:randomly
```
Expected: all pass. `tests/test_ad1270f_impact_selector.py` collects **base + 36** (the Builder records both numbers). Derivation: P-16 adds 28 collected cases (14 plain tests, plus `test_map_stale_fails_broad` 2, `test_process_code_sees_ordinary_styles` 5, `test_storage_code_sees_imports_and_the_protocol` 5 and `test_an_unparseable_or_unreadable_module_fails_every_code_rule` 2); P-17 removes 11 cases and adds 19 (+8). Round 1's amendment moved it from +33: one `map-stale` case, one storage case and the storage prose control. Also run `d:/ProbOS/.venv/Scripts/python.exe scripts/select_tests.py --check`. It is read-only and must exit 0: the ledger is untouched.

## 7. Mutation rows

These were not executed by the Architect (drafting call, no pytest). They are the Builder's targeted campaign, per Testing Standards:
- baseline first;
- single-line anchors, mutated in place with `.mutbak`, restored after each row;
- `git diff --stat` shows only section 5 at the end.

**One campaign of record.** The Builder records each mutated file's sha256 first. If the committed files match, the orchestrator does not repeat it.

| Row | Mutant | Expected |
|---|---|---|
| S1a-M0 | none | Focused command passes. |
| S1a-M1 | In `select`, after `diff_base, base_error = resolve_diff_base(...)`, insert `    diff_base = test_map.base_commit` (the old accumulating base). | Killed by `test_the_change_set_is_the_changes_own_diff_not_the_maps_base` (beta.py is in the change set) and `test_map_stale_fails_broad` (`diff_base != merged`). |
| S1a-M2 | In `select`, the `if diff_base is None:` block becomes `diff_base = test_map.base_commit` (a fall-back). | Killed by `test_merge_base_unknown_fails_broad`. |
| S1a-M3 | The `validate_map(` call drops `descendant=diff_base or "HEAD"`. | Killed by `test_a_map_newer_than_the_merge_base_is_not_an_ancestor`. |
| S1a-M4 | `stale_map_paths`: first line of the body `return [], ""`. | Killed by `test_map_stale_fails_broad` and `test_an_unmeasurable_drift_is_map_stale`. |
| S1a-M5 | In `select`, delete the `if stale_error:` block (three lines). | Killed by `test_an_unmeasurable_drift_is_map_stale`. |
| S1a-M6 | `process_code_sites`: first line of the body `return []`. | Killed by `test_process_code_fails_broad` and every `test_process_code_sees_ordinary_styles` case. |
| S1a-M7 | `process_code_sites`: `(ast.Attribute, ast.Name)` becomes `(ast.Attribute,)`. | Killed by the `from-import-alias` case. |
| S1a-M8 | `process_code_sites`: the test becomes `if name in {"subprocess.run", "subprocess.Popen"}:`. | Killed by the `asyncio`, `os-kill` and `os-spawn` cases. |
| S1a-M9 | `process_code_sites` body replaced by `return [path] if "subprocess." in source or "os.kill" in source else []` (a text scan). | Killed by `test_process_code_ignores_a_name_in_prose`. |
| S1a-M10 | `code_rules = not entry.path.startswith("tests/")` becomes `code_rules = True`. | Killed by `test_code_rules_skip_test_files`. |
| S1a-M11 | `storage_code_sites`: the `elif isinstance(node, ast.ClassDef):` branch's test becomes `elif False:`. | Killed by the `factory-by-name`, `factory-by-base` and (round 1) `factory-by-aliased-base` cases. |
| S1a-M12 | The unread branch's `unread = (...)` becomes `unread = ("dynamic-import",)`. | Killed by the `unreadable` case. |
| S1a-M13 | `if unrelated:` becomes `if paths and not selected:`. | Killed by `test_no_changed_path_reads_as_neutral_without_evidence`. |
| S1a-M14 | Delete the `"config/*",` line from `BLAST_RADIUS_PATTERNS`. | Killed by the `config/system.yaml` and `config/standing_orders/ship.md` cases. |
| S1a-M15 (round 1) | `storage_code_sites`: the line `canonical_callee(render_callee(base), aliases).rsplit(".", 1)[-1]` becomes `render_callee(base).rsplit(".", 1)[-1]` (bases not canonicalised). | Killed by the `factory-by-aliased-base` case only; `factory-by-base` survives it by design (its last segment is already `ConnectionFactory`). |
| S1a-M16 (round 1) | `stale_map_paths`: the line `path, SELECTOR_SELF_PATTERNS` becomes `path, ()` (selector paths ignored). | Killed by the `selector-only` case of `test_map_stale_fails_broad` (verdict `selected`); the `always-full` case survives it by design. |
| S1a-M17 (round 1) | `storage_code_sites`: the line `tree = ast.parse(source)` becomes `return [path] if "sqlite" in source or STORAGE_PROTOCOL in source else []` (a text scan; the rest of the body is dead). | Killed by `test_storage_code_ignores_a_name_in_prose`. |

**Round 1 amendment, which rows to run.** `scripts/select_tests.py` and the test file both change, so the campaign of record (its sha256 pins) is retaken on the repaired files. Run S1a-M0 (the new count), S1a-M15, S1a-M16 and S1a-M17. Rerun S1a-M11 (same function; it must now also die in `factory-by-aliased-base`), S1a-M4 and S1a-M1 (their killing test `test_map_stale_fails_broad` is now parametrized; each must die in both cases). The other rows (S1a-M2, M3, M5 to M10, M12 to M14 and S1a-C1) carry over: neither the mutated line nor the killing test changed, and the amendment adds no line they read. The Builder records the carry-over and the new sha256 pins.
| S1a-C1 (consumer control) | `BLAST_RADIUS_PATTERNS` is written as `_UNSEEN + _HUBS`, two literal tuples of the same strings. | Killed by `tests/test_ad1270e1_config_facade.py::test_blast_radius_patterns_parses_the_literal_tuple`. It proves the literal-tuple constraint (section 4) is live. |

## 8. Gate and completion

- **Gate.** S1a, S1b and S1c are one batch with one canonical gate (at most three coupled slices):
  - command: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s1 --receipt logs/gates/ad-1391-s1.receipt.json`;
  - workers: the default 12;
  - when: after all three slices' reviews have converged and the base is merged in.

  Accept it only with exit 0, `failed_nodeids == []` and the manifest's `tested_tree` equal to `git rev-parse HEAD^{tree}`.
- **If the S1b probe reads STOP:** the batch is S1a and S1b only, under the same label (section 2, *The probe*).
- **#1968.** It stays open: S1 is one of part 1's six slices (S1, S2, S3a, S3b, S4, S5), and part 2 follows. The orchestrator ticks S1a on #1968's checklist when the batch merges.

## 9. Tracking

Two pairs, applied after section 5 and in this order. Each SEARCH occurs exactly once at `53fb5cfd`. Both anchors survive BF-1031 or BF-1030 S1b landing first: neither touches the `# ProbOS Progress` title line, nor the `### BF-1030 --` heading text.

**P-18** (`PROGRESS.md`, a new AD-1391 entry under the title)

SEARCH:
```
# ProbOS Progress

```
REPLACE:
```
# ProbOS Progress

**AD-1391 (2026-11-30), #1968 -- faster gates: impact selection v2, a nightly full run and a serial pass (part 1, in progress).**
- **S1a, the selector's diff base and fall-back tiers (shadow-only).** `scripts/select_tests.py` measures a change from `git merge-base HEAD origin/main`, not from the map's base, so merges since the capture no longer pile into every change set. An always-full path merged since the capture fires `map-stale`, a map newer than the merge base fires `map-not-ancestor`, and a missing merge base fires `merge-base-unknown`. `BLAST_RADIUS_PATTERNS` adds the lock files, the gate and CI tooling, all of `config/` and 19 security and authentication paths; its five hub patterns stay until S1c. New AST rules `process-code` and `storage-code` cover non-test modules. Every changed path must resolve to a test or fail broad. No gate, receipt or standing order changes. Contract `prompts/ad-1391-s1-selector-v2-rules.md`.

```

**P-19** (`DECISIONS.md`, a new AD-1391 entry above the BF-1030 entry)

SEARCH:
```
### BF-1030 -- the gate's flaky tests are made deterministic or marked, and a flake record lists same-tree flakes (2026-11-30, #1967)
```
REPLACE:
```
### AD-1391 -- faster gates: impact selection v2, a nightly full run and a serial pass (in progress, #1968)

- *S1a: the change set is the change's own diff.* `select_tests.py` measures a change from `git merge-base HEAD origin/main`, never from the map's base, which put every merge since the capture into every later change set. An always-full path merged since the capture still invalidates the map (`map-stale`), and the map's base must be an ancestor of the merge base, not only of HEAD. A missing merge base fails broad; it never falls back to the map's base.
- *S1a: the always-full tier keeps its name.* The design's UNSEEN tier is `BLAST_RADIUS_PATTERNS` with the rule id `blast-radius`, extended. Keeping the name leaves `scripts/check_config_facade.py`'s AST tripwire and ten config-model tests unchanged. The five hub patterns stay until S1c replaces them with the one-hop importer and wide-reach rules.
- *S1a: code rules read non-test modules only.* About 270 test files use a process or SQLite API for their own fixtures, and a changed test file already selects its own nodes.
- *S1a: no path is neutral without evidence.* A changed path that resolves to no test fails broad, even when the rest of the change selects something. S1b adds the one recorded exception: a non-`.py` path that open-tracking evidence shows nothing reads.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.

### BF-1030 -- the gate's flaky tests are made deterministic or marked, and a flake record lists same-tree flakes (2026-11-30, #1967)
```

**The AD ledger pair** (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`) is regenerated by the Builder, never hand-edited:
1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`;
2. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, which must exit 0;
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`.

Expected to move:
- AD-1391's row (it gains a `PROGRESS.md` reference);
- the `PROGRESS.md:<line>` references that P-18's three added lines shift;
- the snapshot's `captured_at`, `head` and `subject_count`.

Anything else that moves is a hard stop for the Architect.

`docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

Scope: the S1a diff of `scripts/select_tests.py` and `tests/test_ad1270f_impact_selector.py`, and the tracker hunks. Properties:
- **(a) No path reads as neutral without evidence.** On every path to a `selected` verdict, each changed path contributed at least one node; otherwise the verdict is `fail-broad`.
- **(b) The change set is the change's own diff, and failure never falls back.** No code path measures from the map's base, including when `git merge-base` fails, `base_ref` is missing, or `--base` is set.
- **(c) Moving the diff base opens no hole.** A merge since the capture that touches an always-full or selector path fails broad (`map-stale`), and a failed listing fails broad. A map newer than the merge base fails broad.
- **(d) The code rules are AST only and fail broad on doubt.** Non-test `.py` only; unreadable or unparseable files fire every applicable rule; no text scan. Both detectors compare names after alias canonicalisation, including a class's bases (`Store(CF)` after `import ConnectionFactory as CF`), and both ignore names in strings, comments and docstrings (round 1).
- **(e) The consumers accept it:**
  - `BLAST_RADIUS_PATTERNS` is still one literal tuple (`check_config_facade.py:1144-1153` reads it by AST);
  - the config-models tripwire (`:1175-1187`) and the ten config tests stay green;
  - `run_shadow`'s ledger row keys are unchanged (only the bulky record gains `diff_base`), and `check_ledger` passes on the live ledger.
- **(f) Shadow-only.** `run_test_gate.py` still does not mention `select_tests` (`test_the_selector_is_absent_from_the_gate_wrapper`, `:1705-1708`), and no new consumer reads a verdict.
- **(g)** No change outside the two files and the four tracker files.

The consumers that must accept the change:
- `scripts/check_config_facade.py` (AST reader);
- `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1185_config_profiles.py` and the nine `tests/test_ad1270e2*_models.py`;
- `select_tests.py --shadow` and `--check` and the tracked ledger;
- S1b's probe, which imports the detectors by name;
- Linux CI (`.github/workflows/ci.yml`), which runs the synthetic-repository tests with git.

## 11. What this does NOT change

- `scripts/run_test_gate.py`, the receipt and its readers, `capture_map` and the map format (`MAP_VERSION` stays `"1"`), the shadow ledger's rows, schema and enrollment header, and `SELECTOR_SELF_PATTERNS`.
- The module docstring, including the promotion condition (`:16-29`). The selector stays advisory, and the Captain's pending AD-1270f promotion decision is untouched.
- The serial pass (S3a), `--select` in the gate (S3b), the nightly (S4) and the standing orders (S5).
- Rules 1 to 5 of the measured tier, the smoke set, drift and wide reach (S1b, S1c).
- `change-deleted` and `change-renamed` still fire for every deleted or renamed path (narrowed in S1b and S1c).
- Anything under `src/probos`, `config/` or `pyproject.toml`. No vessel restart.

## 12. Acceptance criteria

1. On `53fb5cfd`, P-1 to P-17 applied in order, each SEARCH matching once; then P-18 and P-19; then the ledger regeneration with `--check` exit 0, and `tests/test_ad1184_ad_ledger.py` passes. The pair moved only as section 9 says.
2. The focused command passes, and `tests/test_ad1270f_impact_selector.py` collects base + 36. `select_tests.py --check` exits 0.
3. S1a-M1 to S1a-M17 are killed as section 7 says, and S1a-C1 is killed by its consumer test.
4. `FAIL_BROAD_RULES` has 16 ids, each with a firing test in `FIRING_TESTS`.
5. No file outside `scripts/select_tests.py`, `tests/test_ad1270f_impact_selector.py`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` changes. No `.mutbak` file is left in the worktree.
6. The Diff Reviewer's properties (a) to (g) hold.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-11-30, at `53fb5cfd`)

| Claim | Command | Hit |
|---|---|---|
| base | `git rev-parse HEAD` | `53fb5cfd68514e87c90a8b603abb086890e17078` |
| blobs and tree | `git rev-parse HEAD:scripts/select_tests.py HEAD:tests/test_ad1270f_impact_selector.py HEAD:PROGRESS.md HEAD:DECISIONS.md HEAD^{tree}` | `63580e66...`, `0523ff0d...`, `dd5fd896...`, `511598e6...`, `61663c76...` |
| line endings | `git ls-files --eol ...` | `i/lf w/crlf` for all four |
| the accumulating diff | read `select_tests.py:793-798` | `base_ref = base or test_map.base_commit` ... `changed_entries(repo_root, base_ref)` |
| the working-tree diff | read `:403-412` | `"""Changes between ``base`` and the working tree...` / `"diff", "--name-status", "--find-renames", "-M", "-z", base` |
| change-set-level guard only | read `:910-935` | `if paths and not selected:` |
| measured files pass the relatedness rule | read `:833-835` | `if path in measured: continue` |
| contexts are test-function only | grep `dynamic_context` | `:1049` (design answer, line 14; not re-read) |
| `BLAST_RADIUS_PATTERNS` and the rule | read `:217-233`, `:815-819` | 15 patterns; `reasons.add("blast-radius")` |
| rule ids | read `:195-208` | 12 ids |
| the pin | read `tests/...:49-63`, `:528-536` | `FIRING_TESTS`; `set(selector.FAIL_BROAD_RULES) == set(FIRING_TESTS)` |
| alias machinery | read `:460-498` | `import_aliases`, `render_callee`, `canonical_callee` |
| `validate_map` ancestry | read `:675-683` | `"merge-base", "--is-ancestor", base, "HEAD"` |
| `SelectionResult` | read `:706-739` | `base_commit: str = ""`; `"base_commit": self.base_commit,` |
| shadow labels | read `:1442`, `:1502` | `"base_commit": result.base_commit,`; `"map_base_commit": result.base_commit,` |
| CLI | read `:1766`, `:1858-1865` | `--base ... override the map's base commit`; `base=args.base,` |
| `_git_text` returns None on failure | read `:313-317` | `if completed is None or completed.returncode != 0: return None` |
| facade reads the literal tuple | read `check_config_facade.py:1144-1187` | `_module_assignment(source, "BLAST_RADIUS_PATTERNS")`; probe `config_models/example.py` |
| facade live-literal test | read `tests/test_ad1270e1_config_facade.py:940-946` | `assert "src/probos/config.py" in patterns` |
| ten config consumers | grep `BLAST_RADIUS_PATTERNS` in `tests/` | nine `test_ad1270e2*_models.py` (e.g. `test_ad1270e2_config_models.py:320`), `test_ad1185_config_profiles.py:1276` |
| `ConnectionFactory` | grep `class \w*ConnectionFactory` | `protocols.py:362: class ConnectionFactory(Protocol):`; `storage/sqlite_factory.py:12: class SQLiteConnectionFactory:` |
| src incidence | grep (process or storage API) in `src/probos` | 66 files; `git ls-files "src/probos/*.py" \| wc -l` = 1102 |
| tests incidence | the same grep in `tests/` | 272 files (one is a `.json` fixture) |
| always-full targets tracked | `git ls-files pyproject.toml uv.lock "requirements*" "ui/package*.json" "*conftest.py" .gitattributes .coveragerc pytest.ini setup.cfg tox.ini "scripts/_gate_*" "scripts/_ci_*" "scripts/ci_*" ...` | `pyproject.toml`, `uv.lock`, `ui/package.json`, `ui/package-lock.json`, `tests/conftest.py`, `tests/ablation/conftest.py`, `scripts/_gate_{process_supervisor,pytest_plugin,timing}.py`, `scripts/_ci_shard_pytest_plugin.py`, `scripts/ci_shards.py`; none of the forward six |
| `config/` tracked | `git ls-files config` | `config/system.yaml`, `config/standing_orders/ship.md`, ... |
| security paths | Glob `src/probos/**/*{secur,auth,credential,...}*` and `{code_validator,command_gate,command_policy,sealed*}.py` | all 19 patterns match a tracked file (listed in P-3) |
| `origin/main` resolves here | `git rev-parse --verify --quiet origin/main` | `53fb5cfd...` |
| tracker anchors once | grep `^# ProbOS Progress` in `PROGRESS.md`; `^### BF-1030 -- the gate's flaky` in `DECISIONS.md` | 1 each (`PROGRESS.md:1`, `DECISIONS.md:13`) |
| ledger generator | Glob `scripts/gen_ad_ledger.py` | exists |

**Each SEARCH occurs exactly once at the base** (grep with line numbers. CRLF hides `$`, so the anchors were checked by unique first lines and read context):
- P-1: `SELECTOR_VERSION = ` occurs only at `:174`.
- P-2: `FAIL_BROAD_RULES: tuple` occurs only at `:195`.
- P-3: `BLAST_RADIUS_PATTERNS: tuple` occurs only at `:217`.
- P-4: `^_MEASURED_SOURCE_PREFIX` occurs only at `:249`.
- P-5: `on a non-constant")` occurs only at `:525`; `^    return findings` only at `:526`.
- P-6: `^def validate_map` occurs only at `:639`.
- P-7: `"--is-ancestor", base, "HEAD"` occurs only at `:675`.
- P-8: `^    base_commit: str = ""` occurs only at `:714`.
- P-9: `"base_commit": self.base_commit` occurs only at `:728`.
- P-10: `^def select\(` occurs only at `:763`.
- P-11: `for entry in entries:` occurs at `:440`, `:804` and `:846`. Only `:846` is followed by `if entry.status == "D" or not entry.path.endswith(".py"):`.
- P-12a: `^    if reasons:` occurs only at `:895`; `base_commit=base_ref` at `:903`, `:934` and `:944`, all inside this block.
- P-12b: `"base_commit": result.base_commit` occurs only at `:1442`.
- P-12c: `override the map's base commit` occurs only at `:1766`.
- P-12d: `base=args.base,` occurs only at `:1864`.
- P-13: `"uncontexted-test": "test_unaccounted` occurs only at `:61`.
- P-14: `head = _commit(repo, "initial")` occurs only at `:125`.
- P-15: `base=kwargs.pop("base", None)` occurs only at `:169`.
- P-16: `"SELECTOR = 2\n"` occurs only at `:314`.
- P-17: `def test_blast_radius_pattern_matches_a_real_tracked_file` occurs only at `:1615`.

**Round 1 amendment, verified 2026-11-30 at `83d6261d`** (the oracle's base; P-5's SEARCH and every other SEARCH are unchanged):
- `git show 83d6261d:scripts/select_tests.py | grep -n` finds `def import_aliases` at `:460`, `def render_callee` at `:481`, `def canonical_callee` at `:490`, and `on a non-constant")` at `:525`: both helpers P-5 now calls are defined above its insertion point, with the signatures it uses (`import_aliases(tree)`, `canonical_callee(rendered, aliases)`).
- The staged candidate (old pairs) has `bases = [render_callee(base).rsplit(".", 1)[-1] for base in node.bases]` at `:654`, the line P-5 replaces.
- `scripts/select_tests.py` matches no `BLAST_RADIUS_PATTERNS` entry (read `:238-287` of the candidate: the `scripts/` entries are `run_test_gate.py`, `_gate_*`, `_ci_*` and `ci_*`) and matches `SELECTOR_SELF_PATTERNS` (`:292`). `_make_repo` tracks `scripts/select_tests.py` (test file `:128`), and `selector-self-change` reads only the change set (`select_tests.py:1031-1040`), so in the `selector-only` case neither `blast-radius` nor `selector-self-change` can fire.
- P-16's new text contains no other pair's SEARCH: P-17's SEARCH starts with `@pytest.mark.parametrize(` followed by `"pattern",`, and the new `map-stale` parametrize names `("relative", "text")`.

## 14. Absence Verified (2026-11-30)

| Claim | Run | Found | Holds |
|---|---|---|---|
| no smoke set exists yet (S1c adds `SMOKE_TEST_FILES`) | grep `SMOKE\|smoke` in `scripts/select_tests.py` | no hit (only `merge-base` lines matched the combined pattern) | yes |
| nothing else calls `select`, `validate_map` or `changed_entries` | grep `validate_map\(\|changed_entries\(` in `scripts/`, `tests/`; grep `select_tests` in `*.py` | `select_tests.py:789`, `:798` only; the 16 other files that name `select_tests` load it for `BLAST_RADIUS_PATTERNS`, `node_digest` or docs, never `select` | yes |
| no test pins `ad-1270f.1` or reads `.base_commit` of a selection | grep `ad-1270f\.1\|base_commit ==\|\.base_commit\|diff_base` in `tests/` | only `selector.SELECTOR_VERSION` (`:142`) and unrelated `RepairCandidate.base_commit` | yes |
| the rule id `blast-radius` has no reader outside the selector and its test | grep `BLAST_RADIUS\|blast.radius` in `scripts/`, `tests/` | `check_config_facade.py` has its own id `facade-tripwire-selector-blast-radius` and reads the tuple, not the id | yes |
| the forward six are untracked | `git ls-files` (row above) | none listed | yes |
| no live test map in this worktree | Glob `logs/gates/testmap-*.json` | none | yes. The `ad-1391.1` bump invalidates no map here. The Captain's checkout was not read (section 16). |

## 15. Prior Art and Blind Spots

Date used: 2026-11-30. The design consult (`2920a9ec`) did the external review for AD-1391 (pytest-cov contexts, Ekstazi, arXiv 2509.10279; design answer, lines 264-271). `docs/research/reference-projects.md` has no test-selection row, so no row is overdue for this problem and no row update is needed. Two targeted searches for S1a:

- **Merge-base change sets.** Bazel's CI script computes the changed files from the common ancestor of the base branch and the current commit, then queries the targets. bazel-diff and target-determinator do the same between two revisions ([Debian `ci.sh`](https://sources.debian.org/src/bazel-bootstrap/4.2.3%2Bds-9/scripts/ci/ci.sh), [bazel-diff](https://github.com/publish-to-bcr-dev/bazel-diff)). **Adopted:** the same base. Its counterpart here is `map-stale`, because ProbOS's map is captured at a different commit than the merge base.
- **Missing selector data.** The VirtusLab Bazel book says deletions, renames or missing selector data must not produce an empty selection ([CI at scale](https://bazel.virtuslab.com/book/6~5/)). **Adopted** and tightened to per path: the invariant.
- **pytest-testmon** tracks executed code through coverage.py and handles data files and libraries as separate change categories ([PyPI](https://pypi.org/project/pytest-testmon)). The search did not reach its fingerprinting details. **Considered, deferred to S1c:** its per-method checksums are the analogue of rule 1 (body-only).

**Blind spots (named, not fixed here):**
1. **The shadow series spans two selector versions.** The live enrollment header (`docs/development/test-selection-shadow-ledger.jsonl:1`) names `ad-1270f.1`. Rows written after S1a say `ad-1391.1`. The series has one row, which is ineligible (`:2`), so nothing is mixed yet. Whether the 20-row series restarts under `ad-1391` belongs to the Captain's pending AD-1270f promotion decision; the orchestrator carries it there.
2. **`origin/main` must be current where the selector runs.** A stale remote ref gives an old merge base, so a larger change set, which is conservative. S3b must fetch or pass `--base-ref` in the gate's materialized root.
3. **Process APIs the AST cannot resolve.** `loop.subprocess_exec`, `multiprocessing`, a wrapper that hides `subprocess`, and `importlib.import_module("sqlite3")` are not seen. Rule 2's importer hop (S1c) and the nightly are the backstop. `multiprocessing` is a candidate prefix if a miss shows it (Testing Standards: add a fall-back pattern after a miss).
4. **The security list is by name.** A new security module outside these 19 patterns is not always-full until it is added. The S1c wide-reach and importer rules still apply to it.
5. **A `--base` override with a merge commit** measures from that commit exactly. That is intended for the probe and for manual use, and is documented in `--help`.

## 16. Review history (append-only)

- **Draft (2026-11-30).** Drafted by `claude-architect` (headless). S1 split into S1a, S1b and S1c (section 2); this prompt is S1a. Not run: pytest, any script, the mutation rows. Not read: the orchestrator's `fallback-rate.txt` (the 77/77 figure is quoted from the design answer, line 10), and the Captain's checkout's `logs/gates/` (whether a live test map exists).
- **Round 1 (2026-11-30, Diff Reviewer gpt-6.1-sol): BLOCKED, two P2 findings, both omissions of the contract (the candidate matched the oracle's emission at `83d6261d`).** (1) `storage_code_sites` compared class bases without alias canonicalisation, so `Store(CF)` after `from x import ConnectionFactory as CF` read `selected`; the orchestrator reproduced it. (2) No test pinned selector-only drift in `stale_map_paths`, and no test pinned that storage detection ignores prose. Everything else the reviewer checked held.
- **Round 1 amendment (2026-11-30, `claude-architect`, headless).** No design change. P-5: `storage_code_sites` computes `aliases = import_aliases(tree)` and canonicalises each base through `canonical_callee` before taking its last segment, as `process_code_sites` does; the docstring says so; every detail text is unchanged. P-16: `test_map_stale_fails_broad` is parametrized (`always-full`, `selector-only`) with a premise assertion and a `selector-self-change` absence; `test_storage_code_sees_imports_and_the_protocol` gains the case `factory-by-aliased-base`; new control `test_storage_code_ignores_a_name_in_prose`. Count +33 becomes +36 (section 6). Mutation rows S1a-M15 to M17 added, with the rerun list (section 7). Section 10 (d) and section 12 updated. Not run: pytest, the mutation rows, the oracle.
