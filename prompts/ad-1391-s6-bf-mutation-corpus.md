# AD-1391 S6 (#1968): the historical BF mutation corpus

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03
**Revised by:** the orchestrator, applying the Architect's decision (**Amendment 1**, 2026-12-03): the test helpers `_draft` and `_declared` store copies of the edits and node lists, and the two unused constants `ENTRY_OUTCOMES` and `VERDICTS` are retired. The decision is `claude-architect`'s (headless, read-only consult, session `1bf4f6a8`); section 21 records it.
**Revised by:** the orchestrator, applying the Architect's decision (**Amendment 2**, 2026-12-03): the repairs of M1's review round 1 (R1 to R8) and of the Architect's desk-check; section 21 records it.
**Revised by:** the orchestrator, applying the Architect's decision (**Amendment 3**, 2026-12-03): the repairs of M1's review round 2 (N1 to N4) and of the Architect's desk-check; section 21 records it.

**File in the repository:** `prompts/ad-1391-s6-bf-mutation-corpus.md`. The slice that builds the selector's promotion condition 2, the one condition no slice has built. S5's activation precondition 4 cites it by this name.
**Status:** ready to build. M1 can start now (section 3); M2 and M3 need the host's gate lock for their witness runs; S6's gate comes after B4b merges. **Owning issue:** #1968. Commit and PR text say `Refs #1968`, no `Closes` or `Fixes`. **Number:** none allocated (a slice of AD-1391; no new AD or BF is needed).
**Design this builds:** the selector's promotion condition 2 (`scripts/select_tests.py:16-23`: "the historical BF mutation corpus is predeclared, hashed, and scores zero misses"), the platform maturity program's evidence line (`docs/development/platform-maturity-program.md:441`: "a representative historical BF corpus is predeclared before scoring and pins each change/commit, expected affected test nodes, and content hash") and acceptance line (`:474-475`), and the Captain's approval of 2026-12-02 (#1968 comment 7354070651: "The historical BF mutation corpus is kept as an S2 acceptance test").
**Base:** `origin/main` `54505c33355d9db1f8d1e3b436f3c5b17b94e777`. B4b (S3b and S5) merges before S6's gate, and S6 edits none of B4b's files (section 3). Files: `scripts/bf_corpus.py` (new), `tests/test_ad1391_s6_bf_corpus.py` (new), `docs/development/bf-mutation-corpus-v1.json` (new, written by `--declare`), `PROGRESS.md`, `DECISIONS.md`, `.github/agents/orchestrator.agent.md` (P-7 and P-8, at M3), and the AD ledger pair (regenerated).
**Estimated tests:** `tests/test_ad1391_s6_bf_corpus.py` 58 functions, **149 collected** (2 xfail-strict until M3 removes the marks).
**Line endings:** LF in new files; ASCII only. Existing files may be checked out with CRLF: every SEARCH matches after normalising line endings, and an edited file keeps the line endings it had.

---

## 1. Problem

The selector may stop being shadow-only when three conditions hold (`scripts/select_tests.py:16-27`). The Captain's approval met condition 3 and replaced condition 1 with nightly runs and PR CI. Condition 2, "the historical BF mutation corpus is predeclared, hashed, and scores zero misses", was kept "as an S2 acceptance test", but no slice built it. No manifest, scoring code or test exists (section 19). S5's activation line needs "the historical BF mutation corpus ... scores zero misses" recorded on #1968 before selection takes effect (S5 draft, `prompts/ad-1391-s5-standing-orders-and-activation.md:107` in the B4b worktree; its open item O3). Until S6 is built and scored, selection cannot be activated.

The program says what the corpus must pin: "each change/commit, expected affected test nodes, and content hash", "predeclared before scoring" (`platform-maturity-program.md:441`). It does not say what a case is, how one is chosen, which map scores it, or what "zero misses" means when the selector may always fall back. The shadow ledger's `miss` cannot stand in. `run_shadow` sets `miss_detected` when a selected run leaves any collected node out (`select_tests.py:3654-3655`). That is selection size, not a missed failure, because the shadow run has no oracle.

## 2. Solution and decisions

### 2.1 What a case is

**A case is one mutation row of a merged BF contract, re-applied at the scoring base.** The tracked `prompts/bf-*.md` contracts pair mutants with the tests that kill them (v1 reads only the rows `ROW_PATTERN` sees: 2.2 and Amendment 8), for example `prompts/bf-992-episode-owner-id.md:598`, "`boot_camp.py` count reverts to `count_for_agent(agent_id)`", killed by "File 1, case 1". Most of those mutants re-inject the defect the BF fixed. Their killers are the tests the row names. Each row was written by its BF's own review, to prove that BF's fix. No case is chosen by hand: the row definition and the walk were fixed in M1 before curation, each candidate contract gives its first eligible row (section 6, rule 2), the walk takes the entries in order under the quotas, and nothing is scored before the declaration (rule 1). The sample is blind because of that procedure, not because of the rows' age (Amendment 12).

A case pins:

| Field | Meaning |
|---|---|
| `contract`, `bf`, `row` | the BF contract, its BF id and the row's id (`M3`, `S6-M1`) |
| `fix_commit` | the commit that landed the fixed code the mutant reverts (provenance; must be an ancestor of the declared base) |
| `mutant` | the row's mutant text, quoted |
| `edits` | the mutant as exact edits: `path`, a `search` text found exactly once in the file, and its `replace` |
| `expected_nodes` | the row's killer tests as pytest node ids |
| `class` | `src-body`, `src-module`, `data` or `tooling` (2.4), computed by the tool |
| `witness` | proof at the declared base: the expected nodes pass without the mutant and every one fails with it |

**"Expected affected test nodes" for an old fix whose files have changed.** The expected nodes are the row's killers as they exist at the declared base, and the witness proves them there. At scoring the witness runs again under the mutant at the map's base. The case's oracle is then the expected nodes that still fail (2.3). The 20 cases are declared from the current tree, so the original fix commit's files and tests matter only as provenance. Two things can go wrong at scoring. An edit whose search text has gone from the scoring base makes the case `unappliable`. An oracle that no longer fails makes it `oracle-lost`. Neither counts as a hit or a miss, and the floors in 2.3 limit how many such cases a result may hold. A case never goes back to an old commit. Scoring an old commit is not possible: the map's base must be an ancestor of the diff base, or every case fails broad with `map-not-ancestor` (`select_tests.py:1731-1740`).

**No new capture.** The tool uses what exists:
- `select_tests.select` on a working-tree change (`select_tests.py:1879-1893`; `changed_entries` diffs the working tree, `:630-641`, and reads changed source from `repo_root`, `:1991-1993`);
- the vouched map (`load_vouched_map`, `:3312`), or an explicit one (`load_map`, `:1606`);
- the gate's collection artefact (`load_collection`, `:1804`), which a green night archives beside its receipt (`scripts/nightly_gate.py:14-16`, `:762-768`);
- the nightly bisect's worktree, its serial command and how its runs are read (`nightly_gate.py:875-962`; `nightly_bisect.py:98-173`).

`--shadow` and `--declare-enrollment` stay as they are. They write the 20-row enrollment ledger, which nightly runs and PR CI replaced, and S6 writes nothing to it.

### 2.2 Predeclaration and the hash

- **The manifest** is `docs/development/bf-mutation-corpus-v1.json`, beside the shadow ledger. It is written by `--declare` as sorted-key JSON with 2-space indentation and ASCII escapes, and is never edited by hand once declared.
- **The content hash** is the sha256 of the canonical form: `json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"))`. Layout and line endings cannot change it. The repository has no `.gitattributes` (section 19), so a Windows checkout may hold the file as CRLF.
- **The hash is recorded in three places.** (1) `PINNED_MANIFESTS["v1"]` in `scripts/bf_corpus.py`. The pin is the declaration: `--declare` refuses a pinned version and `--score` refuses an unpinned one. (2) The PROGRESS bullet (section 7). (3) The orchestrator's predeclaration comment on #1968, posted when S6 merges and before any scoring run. It holds the version, the hash, the declared base and the case table.
- **Closed vocabularies.** Row skip reasons (`ROW_REASONS`): `no-pytest-oracle` (the row gives no pytest killer for its mutant: a milestone, work-plan, control or retired row, a vitest, CI or manual killer, or an expected survivor; section 6, rule 2), `mutant-in-tests` (the mutant edits `tests/` or a `conftest.py`), `not-applicable` (the code the row names cannot be found exactly once at the declared base), `witness-failed`. Entry outcomes: `case`, `quota-full`, `no-eligible-row`. Case outcomes: `hit-selected`, `hit-fallback`, `miss`, `oracle-lost`, `unappliable`, `error`. Verdicts: `PASS`, `FAIL`, `INSUFFICIENT`.
- **No case is chosen by hand (the walk).** The candidates are the tracked `prompts/bf-*.md` files that hold a row `ROW_PATTERN` matches, ordered by BF number, newest first, then by path (`--candidates`). In v1 a row is a table row whose first cell is `M<n>` or `<PREFIX>-M<n>`, and only such rows are read. A row is named by that id alone (`row` and the keys of `skipped_rows`), so where a contract repeats an id, the id means its first occurrence in the file. A later row with the same id is shadowed: it is not read, takes no reason in `skipped_rows`, and joins the v1 limitation (O5's v2 qualifies an id by its table). `--check --history` only checks that some line of the contract begins with the id, which the first occurrence satisfies. That regex also matches the milestone tables of most older contracts (no mutant, no killer: `no-pytest-oracle`), and it does not see mutation tables whose ids are numbers or other prefixes (`1`, `NRM-1`, `R1`, `M4-1`, `T1`). At `54505c33` it matches 62 contracts; curation found an eligible row in 22 of them, and in at least 29 of the other 40 a mutation table it cannot see (Amendment 8). v1 keeps this definition; a widened one belongs to a v2 (section 16, O5). For each candidate in order, the Builder records its first eligible row, or `no-eligible-row`, and the reason for each skipped row. `walk` then accepts entries in order while their class's quota has room and stops at the twentieth. Entries after the stop are refused. If the candidates run out first, the remaining places are filled, in order, from the entries passed over (`quota-full`). `--check --history` recomputes the candidate list at the declared base and every class there, and requires the entries to be exactly the list's prefix (or the whole list). Skipping a candidate silently, or reordering them, fails the check.
- **Nobody scores before the hash is committed.** `--score` reads the manifest from the map's base commit, not from the working tree, and requires it to hash to the pin. The first scoring run can therefore only come after S6 merges and a night captures a map at a commit that contains it. The Builder never runs `select_tests.py --select`, `--shadow` or `bf_corpus.py --score` while curating (section 6, rule 1).
- **Who ratifies the manifest.** The Architect's decision: not the Captain. The approval decided that the corpus is kept, and the cases follow from a procedure the review checks mechanically. The Captain sees the predeclaration comment before the first scoring run and may object then. That is the audit the Watchman principle asks for: the corpus is not judged by the selector's author. Section 16 records this as an informed default, not a Captain item.
- **Later versions.** A declared version is never edited, and its pin never changes. A later version (`v2`) is a new file with its own pin. If it keeps every case of the previous version unchanged and only adds cases, it is in the Architect's envelope: it can add misses but cannot hide one. One that removes or changes a case needs a Captain-ratified decision recorded before it is scored, as for extending, restarting or excluding a series (`platform-maturity-program.md:460-461`). A natural source of additions is the BFs filed for week-one escapes (S5's stop rules); section 16 lists this as deferred work.

### 2.3 Scoring

`python scripts/bf_corpus.py --score --collection <the night's archived collection artefact>`, run by the orchestrator from a checkout whose `scripts/` equals the vouched map's base commit B. It runs in this order:

1. **Premises** (refused, exit 2): every path is absolute and the interpreter is a file (`path_problems`), and the outputs pass `output_problems` as one set, checked before any write (section 10, property 7); the version is pinned; the manifest is in B and hashes to the pin; it is a valid declared manifest; `scripts/` in the checkout equals B's (`git diff --quiet B -- scripts/`), so the selector that scores is the one the map was captured for; the collection loads.
2. **Host** (busy, exit 4): the gate lock is taken for the whole run (the lanes' gates and the nightly take the same lock, `nightly_gate.py:392-398`). The run refuses if any other pytest is running (`run_test_gate.running_pytest_processes`).
3. **Scratch.** A worktree at B beside the checkout (`<checkout>-corpus`), claimed, created and removed by the bisect's own helpers (`claim_bisect_worktree`, `open_bisect_worktree`, `close_bisect_worktree`, `nightly_gate.py:911-962`). Those refuse the checkout the tool runs from, the main checkout, the git directory and any path that is not this repository's worktree, and they remove any other worktree git lists at the path (`nightly_gate.py:919-935`). So the tool first refuses a path it does not own (`scratch_problem`): the path's name must end with `-corpus`, and a worktree git lists there must be detached, as a crashed run's leftover is. The nightly worktree and every lane or review checkout are refused by name.
4. **Per case.** Apply the edits to the scratch's working tree (no edit is written unless every edit applies; a write that fails puts back every file it began, makes the case `error` and is followed by the status check below), then run `select(repo_root=scratch, base=B, ...)`. Next, run the expected nodes' files serially under the mutant with the bisect's command and environment (`bisect_command`, `bisect_environment`, `nightly_gate.py:875-891`), and read the result with `classify_run` (`nightly_bisect.py:148-173`). A census before and after each run turns a contested run into `error`. Finally, write the original bytes back and require `git status --porcelain --untracked-files=no` to be empty. A scratch tree that will not come clean stops the run, and each later case is `error`.

| Witness under the mutant at B | Selector verdict | Case outcome |
|---|---|---|
| no expected node fails (`good`) | any | `oracle-lost` |
| unclear, contested or timed out | any | `error` |
| some fail (`bad`) | `fail-broad` | `hit-fallback` |
| some fail | `selected`, every failing node's **file** among the selected nodes' files | `hit-selected` |
| some fail | `selected`, a failing node's file left out | `miss` (the missed nodes are recorded) |
| (an edit's file is not at B or not UTF-8, or its search text is not there exactly once) | not run | `unappliable` |
| (a mutant write fails) | not run | `error` (its files put back, the status checked) |

The comparison is by file because the selected gate runs whole files (S3b: "the targets are the files of the selected nodes"). The selector itself is scored, not the gate. S3b's gate rules (`selection-too-wide`, `selection-empty`) are not applied, which can only turn a miss here into a fall-back there.

**Verdict** (`summarize`):

- `FAIL` (exit 1): any miss.
- `INSUFFICIENT` (exit 3), when there is no miss but any of these holds:
  - any `error`;
  - a problem the run recorded: a case's restore or the scratch's removal failed (`summarize`'s `problems`);
  - no case;
  - fewer than 80% of cases scored (`5 * scored < 4 * cases`, where scored is hit-selected plus hit-fallback plus miss);
  - fewer than 25% `hit-selected` (`4 * hit_selected < cases`). Zero misses reached by falling back is no evidence of selection.
- `PASS` (exit 0): otherwise.

The fall-back share is printed next to the miss count.

**What "scores zero misses" means for S5's precondition 4:** a `--score` run whose closing line reads `verdict=PASS map_source=vouched repo=own`, over the newest pinned version, against the vouched map of a main commit that contains S6. It is recorded on #1968 by a comment that quotes that closing line and the case table, and gives the sha256 of the score report JSON. S5's activation line cites that comment as `corpus: #1968 comment <id>`. A `FAIL` blocks activation, and its misses are filed as BFs that add the missed pattern to the selector's rules, as an escape would be. `INSUFFICIENT` goes to the Architect: rerun, or a `v2` that adds cases. Lowering a floor needs the Captain.

### 2.4 Size and representativeness

- **20 cases.** The program fixes no size for this corpus. Twenty matches the program's other fixed samples (`:451-456`), and 20 rows are enough to cover the classes below. The 20-case corpus at `:453-454` is the leaf-feedback p95 corpus, a different measurement that S6 does not build (section 16, O3).
- **Quotas by class** (`QUOTAS`), assigned by path and AST position:

| Class | Quota | What it is |
|---|---:|---|
| `src-body` | 9 | `src/probos/**.py` only, every edit inside a function body |
| `src-module` | 5 | `src/probos/**.py` only, some edit outside every function body (constant, default, signature, decorator, class attribute) |
| `data` | 4 | some non-`.py` path other than a dependency manifest (config, standing orders, docs, workflow YAML a test reads) |
| `tooling` | 2 | some `.py` outside `src/probos` (scripts), or a dependency manifest (`pyproject.toml`, `uv.lock`, `requirements*.txt`, `ui/package*.json`) |

- **Why these quotas.** `src/probos` changes are the selector's main work, so they get 14 places. Module-level edits get their own quota because code that runs at import time is recorded under no test context (DECISIONS, S1c1). `data` exercises rules 3 and 4. `tooling` cases always fall back today (a `scripts/` path is `unknown-module`, `select_tests.py:1977-1986`). Two places keep that rule honest without crowding out selection evidence.
- **The class is the tool's, not the Builder's.** An edit inside a function body is one whose first and last lines lie between that function's first body statement and its end (`_in_function_body`). An edit to a signature or decorator is module-level.

### 2.5 Decisions taken here (in the envelope; none widens authority or weakens a control)

1. **Rows, not reverted fix commits.** Reverting fix commits mechanically fails on history: BF commits are milestone-shaped (M1 tests, M2 fix, M3 trackers) only since November, and earlier fixes conflict with the current tree. Rows carry an oracle written for them.
2. **Re-applied at the scoring base, never at the fix commit.** At an old commit the map's ancestry rule fails every case.
3. **A witness at declaration and at scoring.** This follows Defects4J's rule for a triggering test: it fails with the bug and passes without it. Without the scoring witness, a dead oracle could count as a hit. Re-witnessing costs one serial run per case, about 20 minutes in all.
4. **Floors on the verdict.** A corpus that always falls back proves nothing about selection.
5. **One gate-lock session for the whole score.** This is simpler than P2a's per-run lock. A score is a manual run of about 20 to 30 minutes in a window the orchestrator chooses, not a nightly job.
6. **No change to the selector, the gate or the nightly, and none to the standing orders beyond P-7 and P-8.** S6 is read-only toward the selector, the gate and the nightly. It reuses public names only and loads them by path, as `selection_probe.py` does (`selection_probe.py:53-73`).

**Heavier designs rejected:**
- *Scoring inside the nightly after each capture.* It would edit `nightly_gate.py` (B4b-adjacent) and add about 20 minutes to every night. Deferred (section 16, O1).
- *Scoring the gate (`run_test_gate.py --select`) per case.* That is a full wrapper run per case, about 30 minutes each, to measure two extra rules that can only add fall-backs.
- *Machine-learned selection or historical failure data* (Machalica et al.). The selector is rule-based by design. That paper's change-level recall measure is adopted (section 20).
- *A Captain-ratified manifest.* That would be a second approval of a procedure the Captain already decided to keep. The predeclaration comment gives him the audit instead.

## 3. Shape, milestones and sequencing

| Milestone | Work | Tool calls | Builder hours | Commit |
|---|---|---:|---:|---|
| **M1** | P-1 `scripts/bf_corpus.py`, P-2 the test file (live tests xfail-strict); focused tests green | ~150 | 3.5 | `AD-1391 S6 M1: the BF mutation corpus tool and its tests, the live manifest xfail until declared (#1968)` |
| **M2** | Curation, part 1 (section 6): `--candidates`, the draft with the first entries until about 10 are accepted, `--witness` on them | ~150 | 3 | `AD-1391 S6 M2: the v1 draft, entries 1 to N (#1968)` (status `draft`; no pin) |
| **M3** | Curation, part 2: entries until the walk stops, `--witness`, `--declare`, P-3 pin, P-4 xfail removal, `--check --history`, P-5 and P-6 trackers, P-7 (S5's precondition 4), P-8 (the base-move bullet), ledger regenerated | ~130 | 3 | `AD-1391 S6 M3: v1 declared and pinned (sha256 <8 hex>), trackers, base-move bullet (#1968)` |

**Review:** Diff Reviewer on M1, about 1 h plus repairs. **M1 repair (Amendment 2):** about 2.5 h Builder and ~100 tool calls, including the 61-row campaign, then a delta review of about 1 h. On M2 and M3 together (the manifest), about 1.5 to 2 h: each of the 20 cases against its row, and a sample of skipped rows. **Gate:** one full broad gate, about 30 to 35 minutes at 8 workers. **The live scoring run** (section 11): about 20 to 30 minutes, after merge and a green night. **Total:** Builder about 12 h, review about 4 to 5 h with two repair rounds, gate about 0.6 h, and the scoring run about 0.5 h.

**What can start while B4b is in review or its gate runs.** M1 can start at once on a branch from `54505c33`. It touches no B4b file: `scripts/bf_corpus.py` and the test file are new, and `select_tests.py`, `run_test_gate.py`, `nightly_gate.py`, `nightly_bisect.py`, `SELECTOR_VERSION`, `MAP_VERSION` and every standing order are untouched. M1's review can proceed meanwhile. Two limits apply:

- **The gate lock.** M2 and M3 run `--witness` and `--declare`, which take the gate lock and refuse while any other pytest runs (exit 4). Run them only while B4b's gate is not running. While a Builder's focused pytest is running, a lane's gate refuses admission. That rule already exists.
- **Trackers and the merge.** The tracker hunks (P-5, P-6), P-7 (one sentence of S5's precondition 4 in `.github/agents/orchestrator.agent.md`) and P-8 (one new bullet in the same file) land in M3, after B4b merges, and B4b's merge is merged into S6's branch before S6's gate.

**Operation order:** M1 → M1 review and repair → (after B4b merges) merge main into the branch → M2 → M3 → M2+M3 review and repair → S6 gate (`ad-1391-s6`) → PR → merge → the orchestrator's predeclaration comment → the first green night with a map at a commit containing S6 (the nightly task is not registered yet, the Captain's action; `nightly_gate.py --now` gives a manual night) → the scoring run (section 11) → the result comment.

The witness runs depend only on the tree, not on B4b's code, so M2 may also start before B4b merges. If it does, `declared_base` is the merge base at `--declare` time, so run `--declare` (M3) after merging main into the branch. That way the declared base is a commit that contains B4b.

## 4. Section 1: the tool (M1)

**P-1** (`scripts/bf_corpus.py`, new, one Write)

~~~python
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
PINNED_MANIFESTS: dict[str, str] = {}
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
~~~

## 5. Section 2: the tests (M1)

**P-2** (`tests/test_ad1391_s6_bf_corpus.py`, new, one Write)

~~~python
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
~~~

## 6. Section 3: curating v1 (M2 and M3)

**Rules for the whole curation:**
1. **Never score while curating.** Do not run `select_tests.py --select`, `--shadow`, `--capture-map` or `bf_corpus.py --score`, and do not read the host's map store. A case is chosen by the walk, before any selection is seen.
2. **One row per contract, the first eligible one, in table order.** The rows are read in file order, by id: a row whose id an earlier row of the same file already holds is shadowed and passed over (2.2), and "the contract's next row" (M2 step 4) means the next row that is not shadowed. A row is eligible when all four hold:
   - it gives a pytest killer for its mutant (else `no-pytest-oracle`);
   - its mutant's files are outside `tests/` and are no `conftest.py` (else `mutant-in-tests`);
   - the mutant can be written as edits whose search texts occur exactly once at the base (else `not-applicable`);
   - the witness holds (else `witness-failed`).
   The four conditions are tested in the order listed, and a skipped row's reason is the first one that fails (Amendment 12). The first condition asks whether the row gives a pytest killer for its mutant: a pytest test, test file or selector that fails under the mutant, as the row, read with its table's header, says. The row may name the killer or refer to it by a label, number or description (for example "File 1, case 1", "T10", "ad541d test 24", "the seam test", "new file", or the failing assertion of a test the contract defines); rule 4 turns it into node ids. A row fails it (`no-pytest-oracle`) when it gives no mutant killed by a test (a milestone or work-plan row, even one that lists tests to run; a control row whose mutant is `none`; a retired row), when its killer is not a pytest test (a vitest case, CI, a manual check), or when it declares its mutant an expected survivor, even if it adds a run under which the mutant dies (entry 10's M4: "none under command 1 ... expected survivor ... killed under command 2 by the basetemp's own dashes"). A row that fails it is `no-pytest-oracle` even when its mutant's files are also in `tests/`. Record every skipped row in `skipped_rows` with its reason. A contract with no eligible row is an entry without `row`.
3. **The edits realise the row's mutant as written.** A search text is the shortest exact text that is unique in its file (one line where possible). The replacement is what the row says, and `mutant` quotes the row's mutant cell. When the row's wording allows more than one edit, choose the smallest edit that has the effect the row names, and say so in `mutant` after the quote ("; edit: <which>").
4. **`expected_nodes`** are the row's killers as node ids, keeping only those that fail under the mutant. A killer the row gives by a label, number or description is resolved to its nodes through the contract. If none fail, the row is `witness-failed`.
   **Run bound (Amendment 11).** Every kept node's file must end its witness run, with and without the mutant, within half of `WITNESS_TIMEOUT_SECONDS` (450 s): wall time from the run's start to its pytest summary line. The scoring witness runs the same files under the full 900 s limit at a later base, and one `error` makes the score `INSUFFICIENT`; the bound keeps a factor of two before that. A run that has not ended at 450 s may be stopped by hand after that point, with its start and stop times recorded; a stopped or timed-out run is not read. A killer whose file's run does not end within the bound is dropped with every node in that file, the remaining killers are witnessed again without that file (the `--declare` witness does this), and if none remain the row is `witness-failed`. The drop is recorded at the end of `mutant`. Dropping a killer makes the case weaker: a hit then needs fewer files selected. The predeclaration names each such case. There is no per-case cost judgement. Hard stop (section 15): the declared cases' with-mutant run times sum to more than 60 min.
5. **`fix_commit`** is the oldest commit that put the search text's first line into the file: `git log --format=%H --reverse -S"<first line of search>" <base> -- <path>`, first line of output. For a multi-file mutant, use the first edit.
6. **Each eligible draft entry** holds `contract`, `bf`, `skipped_rows`, `row`, `fix_commit`, `mutant`, `edits` and `expected_nodes`. It has no `class`, `outcome`, `id` or `witness`; `--declare` adds them.
7. **A duplicate is kept (Amendment 7).** A row whose edits equal an earlier entry's (one mutant that stands in the tables of two contracts) is still its contract's first eligible row, and the walk takes it. Skipping it by hand would be a choice, and no skip reason names it. M3 step 3 lists such groups.

**M2 steps:**
1. `d:/ProbOS/.venv/Scripts/python.exe scripts/bf_corpus.py --candidates > logs/corpus/candidates-v1.txt`. If the shell refuses the redirection, keep the printed list in the build report. It is the walk's order. Section 18 records 62 candidate contracts at `54505c33`, by the row regex; not every candidate holds an eligible row (Amendment 8).
2. Create the draft: `{"schema_version": 1, "corpus": "bf-mutation-corpus", "version": "v1", "status": "draft", "quotas": {"data": 4, "src-body": 9, "src-module": 5, "tooling": 2}, "entries": []}` at `docs/development/bf-mutation-corpus-v1.json`.
3. Walk the candidates in order, adding one entry per contract (rules 2 to 6).
4. After about 10 entries, run `--witness`. It needs the gate lock and no other pytest, so retry later on exit 4. For each `witness-failed` problem, move that row into `skipped_rows` with `witness-failed`, take the contract's next row (rule 2), and run `--witness` again.
5. Commit the draft (status `draft`). `check_manifest` accepts an unpinned draft, and the live tests stay xfail.

**M3 steps:**
1. Merge main into the branch if B4b has merged since M2.
2. Continue the walk until `--witness` prints `walk: 20/20 accepted, stop=<last index>`. If the draft holds entries after the stop, delete them; the tool refuses them. If the candidates run out first, a pass-2 fill is legitimate, but fewer than 20 eligible entries in all is a hard stop (section 15).
3. `d:/ProbOS/.venv/Scripts/python.exe scripts/bf_corpus.py --declare`. It prints `declared v1 sha256=<sha> base=<declared base>`. Then list the duplicates (Amendment 7): every group of declared cases whose `edits` are equal as sorted `(path, search, replace)` tuples is one mutant taken from the tables of two contracts. Give each group's case ids, contracts, rows and class, say whether their `expected_nodes` are also equal, and give the number of distinct mutants overall and per class, in the build report. Neither the procedure nor the tool picks between the members of a group, so this check changes nothing in the manifest. Cases that share `expected_nodes` but differ in `edits` are not duplicates.
4. **P-3:** pin the hash.
5. **P-4:** remove the two xfail marks.
6. `d:/ProbOS/.venv/Scripts/python.exe scripts/bf_corpus.py --check --history` must exit 0.
7. Section 7's trackers, with `<V1_SHA256>` and `<DECLARED_BASE>` replaced by the printed values.

**P-3** (`scripts/bf_corpus.py`)

SEARCH:
~~~
PINNED_MANIFESTS: dict[str, str] = {}
~~~
REPLACE (the 64-hex value `--declare` printed):
~~~
PINNED_MANIFESTS: dict[str, str] = {"v1": "<V1_SHA256>"}
~~~

**P-4a** (`tests/test_ad1391_s6_bf_corpus.py`)

SEARCH:
~~~
@pytest.mark.xfail(strict=True, reason="AD-1391 S6 M3 declares and pins v1")
def test_live_manifest_is_declared_pinned_and_whole() -> None:
~~~
REPLACE:
~~~
def test_live_manifest_is_declared_pinned_and_whole() -> None:
~~~

**P-4b** (`tests/test_ad1391_s6_bf_corpus.py`)

SEARCH:
~~~
@pytest.mark.xfail(strict=True, reason="AD-1391 S6 M3 declares v1 at its base")
def test_live_manifest_holds_at_its_declared_base() -> None:
~~~
REPLACE:
~~~
def test_live_manifest_holds_at_its_declared_base() -> None:
~~~

## 7. Section 4: trackers (M3)

**P-5** (`PROGRESS.md`, the AD-1391 entry; anchored on P2a's last sentences, which exist once at the base and after B4b, so S6's bullet lands directly after P2a's)

SEARCH:
~~~
A scratch-repository test finds a planted failing merge with real git and pytest. Contract `prompts/ad-1391-p2a-nightly-bisect.md`.
~~~
REPLACE:
~~~
A scratch-repository test finds a planted failing merge with real git and pytest. Contract `prompts/ad-1391-p2a-nightly-bisect.md`.
- **S6, the historical BF mutation corpus (the selector's promotion condition 2; declared, not yet scored).** `scripts/bf_corpus.py` declares, checks and scores it. A case is one mutation row of a merged BF contract, re-applied as exact edits, and its oracle is the row's killer tests, witnessed: they pass without the mutant and fail with it. The candidates are the `prompts/bf-*.md` contracts that hold a table row whose first cell `ROW_PATTERN` matches, newest first, and each gives its first eligible row or none. v1 reads only `M<n>` and `<PREFIX>-M<n>` rows, so contracts whose mutation tables use other ids gave no case and some classes fell short of their quotas; a later version widens the row definition and only adds cases (the contract's O5). A walk takes the entries in order while their class's quota (src-body 9, src-module 5, data 4, tooling 2) has room, and when the candidates run out with places left it fills them, in order, from the entries it passed over, so no case is picked and a class can hold more than its quota. `docs/development/bf-mutation-corpus-v1.json` holds 20 cases, declared at `<DECLARED_BASE>`, sha256 `<V1_SHA256>`, pinned in `PINNED_MANIFESTS`; a pinned version is never edited. `--score` reads the manifest from the vouched map's base, and in a scratch worktree there, under the gate lock, applies each case, runs `select_tests.select` and the killers serially: `hit-selected`, `hit-fallback`, `miss`, `oracle-lost`, `unappliable` or `error`. PASS needs zero misses, no error, at least 80% of cases scored and at least 25% hit-selected. The first scoring run, after a green night captures a map at a commit that holds this, is the result S5's activation cites. Contract `prompts/ad-1391-s6-bf-mutation-corpus.md`.
~~~

**P-6** (`DECISIONS.md`, the AD-1391 section; anchored on P2a's last bullet's last sentence)

SEARCH:
~~~
The search is a pure function over main's first-parent line with an injected probe; the record is its own ledger, because ledger lines are never rewritten and the night is recorded first.
~~~
REPLACE:
~~~
The search is a pure function over main's first-parent line with an injected probe; the record is its own ledger, because ledger lines are never rewritten and the night is recorded first.
- *S6: a corpus case is a BF contract's mutation row, re-applied at the scoring base.* Each row was written by its BF's own review to prove that BF's fix, and its killers are the tests that review named; no case is chosen by hand (next bullet). Re-applying them at the map's base is the only way to score: at an old fix commit the map's ancestry rule sends every case to the full suite. A witness at declaration and again at scoring proves the oracle (Defects4J's triggering-test rule), so a dead oracle never counts as a hit.
- *S6: nobody picks a case.* The candidates are ordered by BF number, each gives its first eligible row, rows are skipped only for four named reasons, and a walk takes them in order while their class's quota has room, then fills any places left, in order, from the entries it passed over. `--check --history` recomputes the candidate list and every class at the declared base.
- *S6: v1 reads the rows `ROW_PATTERN` sees, and is declared as the procedure yields.* The row definition was fixed before curation; contracts whose mutation tables use other ids give no case, so v1 lacks the class spread its quotas intended. Widening it inside v1 after curation was rejected: it would reopen a reviewed tool for a coverage gap that cannot hide a miss, because every case is a witnessed historical defect and any miss fails the run. A v2 that widens the definition and only adds cases is the Architect's (Amendment 8 of the S6 contract, 2026-12-03).
- *S6: the corpus is scored from the map's base.* The manifest is read from the vouched map's base commit and must hash to its pin, so the first scoring run comes after the manifest was on main; `scripts/` must equal that base, so the selector that scores is the one the map was captured for.
- *S6: zero misses must come with evidence.* PASS also needs no error, at least 80% of cases scored and at least 25% `hit-selected`; zero misses reached by falling back proves nothing about selection. A miss is judged by file, because the selected gate runs whole files. Lowering a floor needs the Captain.
- *S6: a declared version is never edited.* A later version is a new file and pin. One that keeps every case and only adds is the Architect's; one that removes or changes a case needs a Captain-ratified decision before it is scored.
~~~

**P-7** (`.github/agents/orchestrator.agent.md`, **Selected gate**, S5's precondition 4; applied at M3 after B4b is merged into S6's branch; the SEARCH exists once in B4b's text at `a4655ce8`, line 164, and nothing in `tests/test_ad1391_s5_standing_orders.py` pins it. `closing_line` orders its fields `map_source`, `repo`, ..., `verdict`, so the sentence names the three fields, not one substring.)

SEARCH:
~~~
which the approval keeps as an acceptance test, scores zero misses; and the nightly task is registered
~~~
REPLACE:
~~~
which the approval keeps as an acceptance test, scores zero misses (a `scripts/bf_corpus.py --score` closing line with `verdict=PASS`, `map_source=vouched` and `repo=own`, so the corpus's floors hold too; AD-1391 S6); and the nightly task is registered
~~~

**P-8** (`.github/agents/orchestrator.agent.md`, **Gate, Batch and Push**, the **Base move after a gate** bullet that the Architect's ruling of 2026-12-03 asked for (#1968 comment 7388360795). It records the base-move rulings of 2026-11-27, 2026-11-30 and 2026-12-03, adds no rule, and records Amendment 6's withdrawal of one clause of the third. Applied at M3 after B4b is merged into S6's branch. The SEARCH is the tail of the **Broad-gate currency** bullet, which exists once in the profile at `4089fb44`, line 158. The new bullet follows it with no blank line, as lines 157 to 160 have none. No test pins it: `tests/test_standing_orders_layout.py` (no sentence duplicated, pointer paths exist) and `tests/test_ad1391_s5_standing_orders.py` (each promotion rule once, the status line, the titles) read the file, and the bullet holds none of their pinned texts.)

SEARCH:
~~~
Shared-contract and other high-risk changes may warrant an earlier broad gate; use one when the blast radius justifies it. None of this weakens coverage, boundary testing, final full-suite validation, or review requirements.
~~~
REPLACE:
~~~
Shared-contract and other high-risk changes may warrant an earlier broad gate; use one when the blast radius justifies it. None of this weakens coverage, boundary testing, final full-suite validation, or review requirements.
- **Base move after a gate (Architect rulings of 2026-11-27, 2026-11-30 and 2026-12-03; the Captain can overrule them)**: This records how **Broad-gate currency** and the canonical wrapper's receipt rule below apply when main moves after a broad gate began, and adds no rule of its own. The receipt binds the commit that is pushed, and a merge commit made after the gate has no receipt of its own. A clean move, during the gate or after the push, that touches no file of the batch and nothing under `src/`, `tests/`, `scripts/`, the CI files or the dependency files leaves the gate standing: push the gated head unchanged and let GitHub's merge ref combine it with main, provided the merged tree differs from the gated tree by exactly the moved paths, the tests that read a moved file pass on the merged tree, `scripts/gen_ad_ledger.py --check` reports it current, and CI on the merge ref is green before the merge (2026-11-27, #1820 comment 7210904892; 2026-11-30; 2026-12-03). Any other move means gating the merged head again: a move under those paths, or into a file of the batch, the trackers included (2026-11-27; on 2026-11-30 a tracker conflict forced a new merge commit with no receipt of its own, #1968 comment 7287546265); and a move that touches a source or test file the batch also changes, where the Diff Reviewer also reads every hunk settled by hand (2026-12-03, #1968 comment 7388360795). A running gate does not reserve main: it finishes and is the batch's own evidence, and a red one is triaged on the unmerged head first. After it, merge `origin/main` into the branch, regenerate the ledger pair with `--check` passing, run the tracker-merge verifier and keep its output, re-freeze, run preflight, commit, gate once more with the same flags and push that head unchanged (2026-12-03). A second move while the merged head is prepared is merged in too and gated once; a tracker overlap after a green re-gate means a third gate, and its cost goes into the report (2026-11-30, 2026-12-03). The 2026-12-03 ruling's clause that let a clean, non-overlapping move of a source file keep the gate is withdrawn (Architect, 2026-12-03, recorded in section 21 of `prompts/ad-1391-s6-bf-mutation-corpus.md`), because it contradicted the 2026-11-27 boundary and **Broad-gate currency**. A narrowing that would keep a green gate after a move outside those paths that overlaps the batch only in `PROGRESS.md`, `DECISIONS.md` and the ledger pair, under five conditions, was put to the Captain on #1968 (comments 7287546265, 7351053762 and 7388360795); it is proposed and not in effect, and until he answers such a move is gated again.
~~~

**The AD ledger pair** is regenerated, never hand-edited: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; then `--check` (exit 0); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Only the `PROGRESS.md:<line>` references should move, plus the snapshot's `captured_at`, `head` and `subject_count`. Anything else is a hard stop. `docs/development/roadmap.md`: none (no BF).

## 8. Named tests and mutation rows

| # | Test | Collected | Pins |
|---|---|---:|---|
| T1 | `test_canonical_hash_ignores_key_order_layout_and_line_endings` | 1 | the hash is over the canonical form |
| T2 | `test_canonical_hash_changes_with_any_field` | 1 | every leaf of the valid manifest, provenance included, changes the hash |
| T3 | `test_a_valid_declared_manifest_has_no_problems` | 1 | the baseline has every entry outcome |
| T4 | `test_manifest_problems_name_each_broken_rule` | 14 | one rule each; a version that is not a string, a schema_version that is not an int |
| T5 | `test_walk_fills_quotas_in_order_and_stops_at_the_total` | 1 | pass 1 |
| T6 | `test_walk_fills_from_passed_entries_when_the_candidates_run_out` | 1 | pass 2 |
| T7 | `test_case_class_reads_path_and_position` | 7 | the four classes |
| T8 | `test_case_class_refuses_an_edit_not_found_once` | 3 | exactly once |
| T9 | `test_apply_edit_text_needs_exactly_one_match` | 1 | exactly once |
| T10 | `test_apply_mutant_keeps_line_endings_and_restore_puts_the_bytes_back` | 1 | CRLF kept, bytes restored |
| T11 | `test_apply_mutant_writes_nothing_when_an_edit_does_not_apply` | 1 | all or nothing |
| T12 | `test_case_outcome` | 5 | the outcome table |
| T13 | `test_summarize` | 6 | the verdict and both floors at their boundary |
| T14 | `test_candidate_contracts_order_newest_first_with_both_row_forms` | 1 | the candidate list |
| T15 | `test_history_problems` | 6 | the history check |
| T16 | `test_check_manifest` | 5 | pin, draft, quotas |
| T17 | `test_run_witness_reads_the_targets_and_is_unclear_beside_another_pytest` | 2 | the census after the run |
| T18 | `test_pins_name_known_versions_and_hashes` | 1 | the pin table |
| T19 | `test_main_refuses_an_unknown_version` | 1 | CLI |
| T20 | `test_main_score_needs_a_collection` | 1 | CLI |
| T21 | `test_live_manifest_is_declared_pinned_and_whole` | 1 | the committed v1 (xfail until M3) |
| T22 | `test_live_manifest_holds_at_its_declared_base` | 1 | v1's history (xfail until M3; skipped on a shallow clone) |
| T23 | `test_scoring_a_planted_corpus_finds_each_outcome` | 1 | the chain: apply, select, witness, restore (FAIL) |
| T24 | `test_scoring_passes_a_corpus_with_no_miss` | 1 | the chain to PASS |
| T25 | `test_score_refuses_a_version_without_a_pin` | 1 | premise |
| T26 | `test_score_refuses_a_manifest_whose_hash_is_not_the_pin` | 1 | premise |
| T27 | `test_score_refuses_a_map_base_without_the_manifest` | 1 | premise |
| T28 | `test_score_reads_the_manifest_from_the_map_base` | 1 | the manifest's source |
| T29 | `test_score_refuses_scripts_that_differ_from_the_map_base` | 1 | premise |
| T30 | `test_score_is_busy_while_another_pytest_runs` | 1 | host |
| T31 | `test_score_is_busy_while_the_gate_lock_is_held` | 1 | host |
| T32 | `test_declare_witnesses_walks_and_writes_the_declared_manifest` | 1 | the declaration chain; its one write goes through `write_manifest` |
| T33 | `test_declare_refuses_a_witness_that_does_not_hold_and_writes_nothing` | 1 | witness without the mutant; `write_manifest` never called, bytes unchanged (LF setup on every host) |
| T34 | `test_declare_refuses_a_pinned_version` | 1 | immutability |
| T35 | `test_scratch_at_refuses_a_worktree_the_corpus_does_not_own` | 2 | R1: another name, a branch checkout; its untracked file survives |
| T36 | `test_scratch_at_removes_a_leftover_corpus_worktree` | 1 | R1: a crashed run's leftover is still cleaned up |
| T37 | `test_run_witness_refuses_a_relative_path` | 3 | R2: no run with a relative scratch, python or log_dir |
| T38 | `test_declare_and_score_refuse_a_path_they_cannot_hand_on` | 3 | R2: relative paths, a python that is not a file |
| T39 | `test_main_hands_absolute_paths_to_the_run` | 2 | R2: every path option made absolute |
| T40 | `test_declare_writes_only_a_manifest_its_check_accepts` | 3 | R3: short walk, other quotas; `--witness` of a partial draft; no `write_manifest` call |
| T41 | `test_output_problems` | 20 | R4, N1, N6: the outputs as one set: new or empty log dir; nothing at the report path; the report not the log dir or above it, and in it only as a direct `.json`; no overlap with the scratch; no output inside an input; no input or checkout inside the scratch; nothing beneath a file (the log dir two levels down, the report, the scratch) |
| T42 | `test_main_refuses_an_output_it_cannot_keep_and_writes_nothing` | 4 | R4, N1: a refusal writes nothing; `main` passes the score inputs |
| T43 | `test_summarize_a_recorded_problem_bars_pass` | 2 | R6/R7: a problem bars PASS; a miss is still FAIL |
| T44 | `test_a_restore_or_removal_failure_bars_pass` | 3 | R6/R7 through `score` (premise: PASS without a fault) |
| T45 | `test_read_manifest_file_reports_json_python_cannot_hold` | 2 | R5: deep nesting, an integer past the digit limit (the test sets the limit to 4300) |
| T46 | `test_score_refuses_a_manifest_or_collection_it_cannot_read` | 2 | R5: the scored manifest and the collection |
| T47 | `test_history_check_reports_a_base_git_cannot_read` | 1 | git failure is a problem, not a traceback |
| T48 | `test_main_refuses_what_git_or_the_map_cannot_give` | 3 | `--candidates` git failures; a map Python cannot hold |
| T49 | `test_main_keeps_a_report_it_cannot_create` | 2 | N1: an existing report is never overwritten; the report goes to stdout; a pass exits 3 |
| T50 | `test_manifest_problems_refuse_strings_their_consumers_cannot_take` | 6 | N2: names printable ASCII, source text UTF-8, by JSON pointer; source text keeps Unicode |
| T51 | `test_declare_refuses_an_unrepresentable_path_before_git_or_the_scratch` | 1 | N2 through `declare` (the `--witness` path) |
| T52 | `test_apply_mutant_puts_back_every_file_it_began_to_write` | 2 | N3: a failed write; a failed restore still restores the rest |
| T53 | `test_apply_mutant_tells_an_edit_that_does_not_apply_from_a_file_it_cannot_read` | 3 | N3: missing and non-UTF-8 do not apply; another read error raises |
| T54 | `test_a_mutant_write_that_fails_is_an_error_and_its_restore_is_checked` | 3 | N3 through `score` (error; a dirty restore bars PASS) and `declare` |
| T55 | `test_every_stdout_line_goes_through_say` | 1 | N5: every `print` outside `_say` writes to stderr, and nothing else touches `sys.stdout` (premise: the census sees the prints) |
| T56 | `test_main_prints_a_report_path_the_console_cannot_encode` | 1 | N5 through `main` on a cp1252 stream (premise: it refuses U+2192): exit 0, the report kept, the path escaped; N9: `_say` takes a writer with no `encoding` attribute (premise: it has none) |
| T57 | `test_a_log_directory_that_cannot_be_created_is_a_refusal` | 2 | N6 through `declare` and `score`: a refusal, no scratch (premise: `mkdir` beneath a file raises) |
| T58 | `test_main_checks_every_path_the_mode_reads` | 3 | N7: the inputs `main` hands `output_problems` per mode; the manifest for `--witness` and `--declare` |

Total: 58 functions, 149 collected.

**Mutation rows** (each a one-line change to `scripts/bf_corpus.py` at M1; each must fail at least the named killer):

| Row | Mutant | Killer |
|---|---|---|
| S6-M1 | `canonical_bytes` drops `sort_keys=True` | T1 |
| S6-M2 | `apply_edit_text`: `text.count(edit.search) != 1` -> `< 1` | T9, T8 `twice` |
| S6-M3 | `apply_mutant` writes `text` without the CRLF branch | T10 |
| S6-M4 | `apply_mutant` writes each file as soon as its edit applies (no all-or-nothing) | T11 |
| S6-M5 | `_in_function_body`: `start = node.body[0].lineno` -> `start = node.lineno` | T7 `signature` |
| S6-M6 | `case_class` checks `"data" in kinds` before `"tooling"` | T7 `tooling-over-data` |
| S6-M7 | `walk` loses its pass 2 (returns after pass 1) | T6 |
| S6-M8 | `walk` pass 1 ignores the quota check | T5 |
| S6-M9 | `manifest_problems` drops the walked-past-stop check | T4 `walked-past-stop` |
| S6-M10 | `_edit_problems` drops the `tests`/`conftest.py` branch | T4 `edit-under-tests` |
| S6-M11 | `_entry_problems` drops the `witness.get("base") == base` clause | T4 `witness-base` |
| S6-M12 | `case_outcome`: `if verdict == "fail-broad"` returns `"miss"` | T12 `fallback`, T23 |
| S6-M13 | `case_outcome` compares node ids instead of files | T12 `same-file` |
| S6-M14 | `summarize`: the `counts["miss"]` branch moves below the `error` branch | T13 `miss-dominates` |
| S6-M15 | `summarize` drops `cases == 0 or` | T13 `empty` |
| S6-M16 | `summarize`: `5 * scored < 4 * cases` -> `<=` | T13 `both-floors-exact` |
| S6-M17 | `score` reads the manifest from `inputs.repo_root / MANIFEST_PATHS[...]` instead of `_show(..., base, ...)` | T28, T27 |
| S6-M18 | `score` drops the `digest != pinned` check | T26 |
| S6-M19 | `score` drops the `git diff --quiet` premise | T29 |
| S6-M20 | `scratch_at` drops the census before the run | T30 |
| S6-M21 | `_score_case` drops `restore_and_check` (no restore) | T23 (C04 then sees C01-C03's mutants) |
| S6-M22 | `run_witness` drops the census after the run | T17 `unclear` |
| S6-M23 | `declare` writes before checking `report["problems"]` after the witnesses | T33 (the `write_manifest` recorder) |
| S6-M24 | `declare` skips the `without.verdict != "good"` check | T33 |
| S6-M25 | `history_problems` drops the class comparison | T15 `class` |
| S6-M26 | `history_problems` drops the candidate-list comparison | T15 `order`, `skipped-candidate` |
| S6-M27 | `candidate_contracts` sorts ascending | T14 |
| S6-M28 | `ROW_PATTERN` loses the `[A-Z0-9-]+-M\d+` alternative | T14 |
| S6-M29 | `check_manifest` drops the draft-with-a-pin problem | T16 `draft-pinned` |
| S6-M30 | `declare` drops the `version in pins` refusal | T34 |
| S6-M31 | `scratch_at` raises nothing when `lock.__enter__` fails (catches and continues) | T31 |
| S6-M32 | `scratch_problem` drops the `SCRATCH_SUFFIX` name check | T35 `named-otherwise` |
| S6-M33 | `scratch_problem` drops the `"detached" not in entry` clause | T35 `on-a-branch` |
| S6-M34 | `scratch_problem` refuses every worktree git lists (`if entry is not None:`) | T36 |
| S6-M35 | `scratch_at` drops its `scratch_problem` call | T35 (both) |
| S6-M36 | `main` keeps `Path(args.scratch)` | T39 (both) |
| S6-M37 | `main` builds the collection input with `Path(args.collection)` | T39 `score` |
| S6-M38 | `run_witness` drops its relative-path check | T37 (all three) |
| S6-M39 | `path_problems` drops the `python.is_file()` check | T38 `declare-missing-python` |
| S6-M40 | `declare` drops its `path_problems` call | T38 `declare-relative`, `declare-missing-python` |
| S6-M41 | `score` drops its `path_problems` call | T38 `score-relative` |
| S6-M42 | `declare` drops the `insufficient-corpus` check | T40 `short` |
| S6-M43 | the `insufficient-corpus` check drops `write and` | T40 `witness-short` |
| S6-M44 | `declare` drops the quotas comparison | T40 `other-quotas` |
| S6-M45 | `output_problems` drops the `os.path.lexists(report)` check | T41 `report-exists`, T42 `report-exists` |
| S6-M46 | `output_problems` drops `and not any(log_dir.iterdir())` | T41 `log-dir-not-empty` |
| S6-M47 | `main` drops the `output_errors` refusal | T42 (all four) |
| S6-M48 | `summarize` drops `or problems` | T43 `problem-bars-pass`, T44 `removal` |
| S6-M49 | `summarize` tests `problems` before the miss branch | T43 `miss-still-fails` |
| S6-M50 | `score` drops `report["problems"].append(f"restore: {stopped}")` | T44 `restore` |
| S6-M51 | `score` calls `summarize(outcomes)` | T44 `restore`, `removal` |
| S6-M52 | `manifest_problems` tests `payload.get("version") not in MANIFEST_PATHS` | T4 `version-not-a-string` |
| S6-M53 | `manifest_problems` drops `type(schema) is int and` | T4 `schema-version-not-an-int` |
| S6-M54 | `read_manifest_file` catches `(OSError, UnicodeDecodeError, json.JSONDecodeError)` | T45 (both) |
| S6-M55 | `score` catches `json.JSONDecodeError` only around the manifest | T46 `manifest` |
| S6-M56 | `score` calls `load_collection` without its `try` | T46 `collection` |
| S6-M57 | `history_check` drops its `try` | T47 |
| S6-M58 | `--candidates` catches `RuntimeError` only | T48 `candidates-forbidden-word` |
| S6-M59 | `--candidates` drops its `try` | T48 `candidates-missing`, `candidates-forbidden-word` |
| S6-M60 | `main` loads the map without its `try` | T48 `map` |
| S6-M61 | `manifest_sha256` hashes the payload without `declared_base` | T2 |
| S6-M62 | `output_problems` drops the `_within(log_dir, report)` branch (its `elif` becomes `if`) | T41 `report-is-the-log-dir`, `report-above-the-log-dir` |
| S6-M63 | `output_problems` drops `report.suffix == ".json" and` | T41 `report-a-generated-name` |
| S6-M64 | `output_problems` drops `and report.resolve().parent == log_dir.resolve()` | T41 `report-below-the-log-dir` |
| S6-M65 | `output_problems` drops `or _within(scratch, path)` | T41 `scratch-in-the-log-dir` |
| S6-M66 | `output_problems` drops `_within(path, scratch) or` | T41 `report-in-the-scratch`, `log-dir-in-the-scratch`; T42 `report-in-the-scratch` |
| S6-M67 | `output_problems` drops the outputs-inside-an-input check | T41 `report-in-an-input` |
| S6-M68 | `output_problems` drops the inputs-and-checkout-inside-the-scratch check | T41 `input-in-the-scratch`, `checkout-in-the-scratch` |
| S6-M69 | `main` passes `inputs={"python": python}` only | T42 `collection-in-the-scratch` |
| S6-M70 | `_write_json` opens the report with `"w"` | T49 (both) |
| S6-M71 | `_emit_report` returns the run's code when the write fails | T49 (both) |
| S6-M72 | `_emit_report` does not print the report it could not write | T49 (both) |
| S6-M73 | `manifest_problems` drops its `_string_problems` call | T50 (the five refusing cases), T51 |
| S6-M74 | `_string_problems` holds every string to the source-text rule | T50 `nul-in-a-path`, `non-ascii-contract`, `nul-in-a-node` |
| S6-M75 | `_string_problems` holds every string to the name rule (`key in _FREE_TEXT_KEYS` -> `False`) | T50 `free-text-keeps-unicode` |
| S6-M76 | `_string_problems` drops the key check | T50 `unprintable-key` |
| S6-M77 | `apply_mutant` records `begun[path]` after the write | T52 `write` |
| S6-M78 | `apply_mutant` returns None after a failed write (no raise) | T52 `write`, T54 `score-write` |
| S6-M79 | `restore_mutant` raises at its first failure | T52 `restore` |
| S6-M80 | `apply_mutant` catches every `OSError` on read | T53 `unreadable` |
| S6-M81 | `apply_mutant` drops `FileNotFoundError` from its read `except` | T53 `missing` |
| S6-M82 | `apply_mutant` drops `UnicodeDecodeError` from its read `except` | T53 `not-utf8` |
| S6-M83 | `_score_case` returns `""` after a failed write (no status check) | T54 `score-write-and-restore` |
| S6-M84 | `declare` drops its `except OSError` around `apply_mutant` | T54 `declare-write` |
| S6-M85 | `declare` writes with `path.write_text(render_manifest(declared), ...)`, not `write_manifest` | T32 |
| S6-M86 | `_say` prints `line` unescaped | T56 |
| S6-M87 | `main` prints the `report=` line with `print`, not `_say` | T55, T56 |
| S6-M88 | `_emit_report` prints the unwritten report with `print`, not `_say` | T55 |
| S6-M89 | `output_problems` drops the not-a-directory-above loop | T41 `log-dir-beneath-a-file`, `report-beneath-a-file`, `scratch-beneath-a-file` |
| S6-M90 | `_not_a_directory_above` looks at `path.parent` only | T41 `log-dir-beneath-a-file` |
| S6-M91 | the not-a-directory-above loop drops the scratch | T41 `scratch-beneath-a-file` |
| S6-M92 | `score` calls `inputs.log_dir.mkdir(parents=True, exist_ok=True)`, not `_make_log_dir` | T57 `score` |
| S6-M93 | `declare` calls `log_dir.mkdir(parents=True, exist_ok=True)`, not `_make_log_dir` | T57 `declare` |
| S6-M94 | `_make_log_dir` returns `""` when `mkdir` fails | T57 (both) |
| S6-M95 | `main` adds no `manifest` input | T58 `witness`, `declare` |
| S6-M96 | `main` adds the manifest input for `--witness` only | T58 `declare` |
| S6-M97 | `_say` reads `sys.stdout.encoding` with no `getattr` | T56 |

**Campaign of record:** the Builder runs the rows once, at the repaired M1 commit (Amendment 4), against the exact files `scripts/bf_corpus.py` and `tests/test_ad1391_s6_bf_corpus.py`. It records that commit and each file's sha256. If Amendment 3's campaign (the baseline and 46 rows at `3c2b5d93`) recorded its file hashes, it and the campaign it built on stand for the rows Amendment 4 does not touch. Amendment 4 then reruns the 39 rows whose anchor function or killer test changed (S6-M9, M17, M18, M19, M23, M24, M30, M36, M37, M40, M41, M42, M43, M44, M45, M46, M47, M50, M51, M52, M53, M55, M56, M58, M59, M60, M62, M63, M64, M65, M66, M67, M68, M69, M71, M72, M73, M84, M85) and runs the 11 new rows (S6-M86 to S6-M96): the baseline and 50 rows. Amendment 5 (the round-four repair of N9 and N12: one line and the docstring of `_say`, one block in T56, a comment in T55) reruns the baseline and the two rows whose killer T56 changed (S6-M86, S6-M87), runs the new row S6-M97, and leaves every other row at Amendment 4's campaign: the baseline and 3 rows. Otherwise it runs all 97 rows. The round-1 campaign at `1529fc91` (31 rows) stays superseded. P-3 and P-4 change only the pin line and two decorators, so the campaign stands for M3. In a later repair, rerun every row whose anchor function or killer test changed.

## 9. Focused commands

- M1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_s6_bf_corpus.py -q -n 0` gives 147 passed and 2 xfailed. Also run `d:/ProbOS/.venv/Scripts/python.exe scripts/bf_corpus.py --check`, which exits 1 ("unreadable manifest", expected before M2).
- M2: `--candidates`, `--witness`, and the focused file (still 147 passed, 2 xfailed). `--witness` needs a new or empty `--log-dir` (the default is new per run). Every name in the draft is printable ASCII; `search`, `replace` and `mutant` may hold any UTF-8 text.
- M3: `--declare`, then `--check --history` (exit 0). The focused file must give 149 passed, or 148 passed and 1 skipped on a shallow clone. After P-7 and P-8, run `tests/test_standing_orders_layout.py` and `tests/test_ad1391_s5_standing_orders.py` with `-q -n 0`. Finish with the ledger commands in section 7.
- The consolidated focused check on the frozen candidate (the orchestrator): the focused file and `tests/test_ad1184_ad_ledger.py`, and after P-7 and P-8 the two files M3 names.

## 10. Reviewer properties

Brief the reviewer with these properties; the consumer that must accept the change is S5's activation clause and the orchestrator's scoring run.

1. **The cases follow from the procedure.** `--check --history` exits 0. Spot-check 5 skipped rows and 5 `no-eligible-row` entries against their contracts, by v1's row definition (Amendment 8): a row is a table row whose first cell `ROW_PATTERN` matches. A mutation table under ids it does not match is the recorded v1 limitation, not a finding, and so is a matched row shadowed by an earlier row of the same contract with the same id (2.2); "matched row" below means the first row with its id. For BF-989 (entry 19), check that the case is M4 and that `skipped_rows` holds M1 to M3 as its milestone rows (`no-pytest-oracle`). A finding is a matched row recorded with a wrong reason (the first of rule 2's conditions, in its listed order, that the row fails; Amendment 12), a matched row that was eligible but skipped, a matched row missing from `skipped_rows`, or a case whose `row` is not a full `M<n>` or `<PREFIX>-M<n>` id (`--check --history` accepts any id that begins a table row, so check this by hand for all 20 cases). Recompute the duplicate groups from the manifest's `edits` (equal as sorted `(path, search, replace)` tuples) and check them against the Builder's list and the case table of the predeclaration comment (Amendment 7).
2. **Each case realises its row.** For all 20 cases, compare `mutant` (the row's text) with `edits`, and `expected_nodes` with the pytest tests the row gives as its killers, named or referred to (rule 2), less those rule 4 does not keep (a drop under its run bound is named at the end of `mutant`).
3. **Nothing was scored before the declaration.** The branch holds no `logs/corpus/*score*` artefact, and no commit before M3 has a pin.
4. **The score's outcomes match section 2.3's table.** In particular, a fall-back is never a miss, and a miss is judged by file.
5. **The manifest that is scored is the one at the map's base, and it hashes to the pin.**
6. **The scratch worktree** is never the main checkout, the nightly worktree, a branch checkout or any path whose name does not end with `-corpus`. It is always removed, and every case's restore is checked; a failed restore or removal makes the verdict `INSUFFICIENT`. A mutant write that fails is an `error`: every file it began is put back and the status is checked, as after any case.
7. **Writes.** No mode writes a tracked file except `--declare` on an unpinned draft whose walk accepts every place, pass 2 included (`write_manifest`), and no mode overwrites an existing file except that manifest. `output_problems` checks the outputs as one set before the lock or any write: the log directory is new or empty and nothing is at the report path; the report is not the log directory or above it, and inside it only as a `.json` file directly in it; neither output overlaps the scratch or lies inside an input; no input and not the checkout lies inside the scratch. The inputs are every other path the mode reads or writes: the interpreter; the working manifest for `--witness` and `--declare`; the collection, the map and the map store for `--score`, which reads the manifest from git. The nearest existing ancestor of the log directory, the report and the scratch is a directory, and a log directory that cannot be created is a refusal (`_make_log_dir`). The report is created exclusively. A report that cannot be written is printed whole on stdout, without the closing line or `report=`, and a pass exits 3. Every stdout line a mode writes goes through `_say`, which writes a character the stream cannot encode as an escape and takes a writer with no `encoding` attribute as UTF-8; stderr escapes already. argparse's own `--help` text is the one exception: argparse writes it, it holds only ASCII and the program name, and the census (T55) does not cover it.
8. **Scope.** S6 edits no file of B4b's (`select_tests.py`, `run_test_gate.py`, `nightly_gate.py`, `nightly_bisect.py`, `nightly_status.py`, `.github/agents/orchestrator.agent.md`, `docs/development/nightly-gate.md`), except P-7 and P-8 in `.github/agents/orchestrator.agent.md`, both applied at M3 after B4b is merged into S6's branch: P-7 changes one sentence (S5's precondition 4), and P-8 adds one bullet after **Broad-gate currency**. P-8 adds no rule: each of its sentences must be backed by the ruling it cites (#1820 comment 7210904892; #1968 comments 7287546265 and 7388360795) or by Amendment 6's withdrawal (section 21), and it must say the Captain's narrowing is not in effect.
9. **Tests are hermetic:** git config is isolated, and no test writes outside tmp_path except the live tests, which only read.
10. **Manifest strings.** Every manifest that is checked (`--check`, `--check --history`), scored or declared passes `manifest_problems` (`--hash` prints the hash of the file it reads and judges nothing), which first refuses, by JSON pointer, a name (any string outside `search`, `replace` and `mutant`, keys included) that is not printable ASCII and source text that UTF-8 cannot encode.

## 11. Gate plan and the scoring run

- **Gate.** S6 is its own batch and gate, after B4b merges and after main is merged into the branch: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s6 --receipt logs/gates/ad-1391-s6.receipt.json`, at the count **Gate workers** sets. Run it full, without `--select`: S6 itself changes `scripts/`, and S5's status line will still read "not in effect".
- **At merge (the orchestrator).** Post the predeclaration comment on #1968:
  - the version and the sha256 `<V1_SHA256>`;
  - the declared base;
  - the case table: id, BF, class and contract row, with each duplicate group marked "one mutant, <n> contracts" (Amendment 7);
  - the number of distinct mutants, overall and per class, and any class whose cases are one mutant said to be so;
  - the counts of `quota-full` and `no-eligible-row` entries;
  - the v1 row-definition limitation and the class shortfall against the quotas, and that O5's v2 will add cases (Amendment 8);
  - the repeated-id rule (2.2), in this sentence: "v1 names a row by its id, and a repeated id means its first occurrence: BF-989's case is M4, because M1 to M3 of its mutation table share their ids with its milestone table and are not read in v1.";
  - each case that is weaker than its row under rule 4's run bound, with the dropped node and the bound (Amendment 11), for example: "Case <id> (BF-985 S-M1) is weaker than its row: rule 4's run bound (450 s) dropped the killer in tests/test_issue1419_failed_start_rollback.py, whose with-mutant run had not ended 593 s in. A hit needs only tests/test_bf960_knowledge_flush_race.py among the selected files.";
  - the sum of the declared cases' with-mutant run times, from the logs of the run that witnessed the declared manifest (Amendment 11);
  - the line "Scored only after a green night's map at a commit that contains this; any objection before then goes here".
- **The scoring run** is the orchestrator's, after a green night (scheduled, or `nightly_gate.py --now`) whose map is vouched at a commit that contains S6:
  1. Read the vouch: `%LOCALAPPDATA%\ProbOS-gate\maps\current.json`, its `commit` B and `receipt`.
  2. The collection artefact is the `*.collection.json` file that the night's archived manifest names, in the same archive directory as the vouched receipt.
  3. From a checkout at B (for example `git worktree add --detach D:\ProbOS-worktrees\corpus-score B`), run `d:/ProbOS/.venv/Scripts/python.exe scripts/bf_corpus.py --score --collection <that file>`. It takes the gate lock for about 20 to 30 minutes (an estimate: the predeclaration gives the measured sum of the declared cases' with-mutant run times, Amendment 11), so start it when no gate is due.
  4. Post the closing line, the case table and the report's sha256 on #1968, with both floors recomputed over distinct mutants (scored at least 80%, hit-selected at least 25%), each duplicate group counting once, by its weakest member if its members' outcomes differ (Amendment 7).
  5. The verdict decides the next step. `PASS` with `map_source=vouched repo=own` meets S5's precondition 4, unless a floor fails over distinct mutants: then S5's precondition 4 is not cited as met until the Architect rules (Amendment 7). `FAIL`: file a BF for each miss. `INSUFFICIENT`: consult the Architect.
- **A live result is the only way to learn three things:**
  - how many cases select rather than fall back on the real map (the selected floor);
  - how many oracles still fail at B (rot between the declared base and B);
  - whether a real map relates each killer.
  The unit tests prove the rules on a planted map. They cannot predict these.

## 12. What this does NOT change

The selector's rules, `SELECTOR_VERSION` and `MAP_VERSION`; `scripts/run_test_gate.py`; the nightly (`nightly_gate.py`, `nightly_bisect.py`, `nightly_status.py`); the shadow ledger and `--shadow`/`--declare-enrollment`; the selector's module docstring (S5 rewrites its promotion paragraph; a pointer to S6 waits for the next slice that edits the selector); every standing order except P-7's one sentence and P-8's one bullet, and `docs/development/nightly-gate.md`; S5's status line; PR CI; the vessel.

## 13. Tracking

`PROGRESS.md` (P-5), `DECISIONS.md` (P-6), `.github/agents/orchestrator.agent.md` (P-7, one sentence of S5's precondition 4; P-8, the base-move bullet), the AD ledger pair (regenerated), `docs/development/roadmap.md`: none. On #1968, when Amendment 6 is applied (the orchestrator): record that the Architect withdrew the source-file clause of the 2026-12-03 base-move ruling (section 21). On #1968, once S6 merges (the orchestrator): post the predeclaration comment (section 11), and add "S6 corpus scored (PASS)" to the closure list as S5's precondition 4.

## 14. Acceptance criteria

1. `scripts/bf_corpus.py` and the tests are as in P-1 and P-2, with the repairs a review asked for. The focused file is green (149 passed).
2. `docs/development/bf-mutation-corpus-v1.json` was written by `--declare`. It holds the 20 cases the walk accepts under `QUOTAS`, pass 2 included, its hash is pinned, and `--check --history` exits 0.
3. Every mutation row in section 8 is killed by its named test (the campaign of record).
4. The trackers, P-7 and P-8 in the profile, and the ledger pair are as in section 7, with the hash and declared base filled in.
5. The S6 gate is green with a receipt, and the PR is merged.
6. The predeclaration comment is posted before any scoring run.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

The scoring run's result is not an acceptance criterion of S6. It is S5's precondition 4.

## 15. Hard stops (to the Architect)

1. The walk cannot accept 20 entries from all candidates (fewer than 20 eligible rows under `ROW_PATTERN`), including when a witness failure leaves a contract with no eligible row. The remedy is a widened row definition (section 16, O5), never a smaller corpus. Quotas left short are not a hard stop: pass 2 fills them, and the predeclaration comment states the shortfall (Amendment 8).
2. T23 does not report `miss` for C02 (the selector related `test_kill` to `calc.py`), or C01 reports `oracle-lost` (the witness imported the venv's `probos`, not the scratch's `src`).
3. A reused name has gone or changed signature at the build base: `select`, `load_collection`, `load_map`, `load_vouched_map`, `default_map_store`, `parse_map`, `node_digest` (`select_tests.py`); `SystemRunner`, `BisectOptions`, `gate_lock_path`, `claim_bisect_worktree`, `open_bisect_worktree`, `close_bisect_worktree`, `bisect_command`, `bisect_environment`, `default_python`, `nb` (`nightly_gate.py`); `target_files`, `classify_run` (`nightly_bisect.py`).
4. Any edit to a B4b file other than P-7's sentence and P-8's bullet, or to the selector's rules or a version constant, seems necessary; or P-7's or P-8's SEARCH does not match exactly once after B4b is merged.
5. `--check --history` fails at M3 for a reason other than a typo in the draft.
6. A witness passes serially but its killer is known to fail only under xdist. Record the row as `witness-failed` and report it; do not change the witness command.
7. The ledger regeneration moves anything other than section 7's expected fields.
8. The declared cases' with-mutant run times sum to more than 60 minutes, or a kept node's file does not end its witness run within the run bound of rule 4 and no killer remains to drop it to (Amendment 11).

## 16. Open items and Captain items

**Captain items: none required to build or score S6.** For his information:
- **The manifest is not put to him for ratification.** The Architect's decision: the approval decided to keep the corpus, and the cases follow from a mechanically checked procedure. The predeclaration comment lets him object before scoring.
- **Lowering a floor**, or a version that removes or changes a case, would need his decision.

**Open items:**
- **O1, considered and deferred.** Score the corpus after each night's capture, or after each change to the selector's rules, so that a rules change cannot quietly introduce misses after activation. This belongs to a later slice that may edit `nightly_gate.py`.
- **O2, considered and deferred.** The BF filed for each week-one escape adds its case to a `v2` that keeps every `v1` case.
- **O3, for the orchestrator's #1968 closure review.** The leaf-feedback p95 corpus (`platform-maturity-program.md:453-454`, `:476-478`) is not built by S6 and is not in the selector's promotion condition, and the Captain's approval does not mention it. Confirm on #1968 whether AD-1391's done-when needs it. S6 does not.
- **O4, taken by P-7 (Amendment 4).** S6 amends S5's precondition 4 itself, at M3 after B4b is merged, so that its meaning includes the floors (section 2.3). P-7 names the three fields `verdict=PASS`, `map_source=vouched` and `repo=own`, because `closing_line` does not print them as one substring.
- **O5, follow-up slice (Amendment 8), not an activation gate.** A v2 that widens the row definition to mutation tables (a table whose header names a mutant and a killer; the row id is its first cell, qualified by its table where ids repeat) and adds cases only, filling first the classes v1 left short (src-module, data, and a distinct tooling mutant). v1's `--check --history` must keep recomputing candidates with `ROW_PATTERN`, so the row definition becomes per version. If v2 is declared before the first score, that score uses it (2.3, newest pinned version).

## 17. License posture

No new dependency: the standard library and existing ProbOS scripts only. Defects4J (MIT) and the papers in section 20 are design references; no code is copied.

## 18. Verified Against Codebase (2026-12-03, at `54505c33`)

```
Read scripts/select_tests.py:16-29
  16-23: Promotion condition ... "2. the historical BF mutation corpus is predeclared, hashed, and scores zero misses; and"
  25: **None of those are met.**
grep -n "^SELECTOR_VERSION\|^MAP_VERSION\|^EXIT_LOCK_HELD\|^GATE_LOCK_NAME" scripts/select_tests.py
  188: SELECTOR_VERSION = "ad-1391.2"   194: MAP_VERSION = "2"   461: EXIT_LOCK_HELD = 4   464: GATE_LOCK_NAME = "probos-test-gate.lock"
grep -n "^def node_digest\|^def changed_entries\|^def load_map\|^def parse_map\|^def validate_map\|^def load_collection\|^def select(\|^def default_map_store\|^def load_vouched_map\|^def run_shadow\|^def declare_enrollment" scripts/select_tests.py
  504 node_digest; 630 changed_entries (diffs the working tree, :633-636); 1606 load_map; 1615 parse_map; 1691 validate_map;
  1804 load_collection; 1879 select(*, repo_root, test_map, map_errors, full_nodes, seams_dir, base=None, base_ref=...);
  3186 default_map_store; 3312 load_vouched_map(store, *, now); 3442 declare_enrollment; 3599 run_shadow
Read scripts/select_tests.py:1731-1740   map-not-ancestor when the map's base is not an ancestor of the diff base
Read scripts/select_tests.py:1977-1986   a .py outside tests/ and src/probos not measured -> unknown-module
Read scripts/select_tests.py:1991-1993   changed source read from repo_root's working tree
Read scripts/select_tests.py:1193-1194   a computed loader name -> set() (not followed, not doubt)
Read scripts/select_tests.py:3654-3655   shadow miss_detected = selected verdict and any unselected collected node
Read scripts/select_tests.py:1537-1538   a missing seams directory is an error (the planted repo holds one)
grep -n "^class NightlyRunner\|^class SystemRunner\|^FORBIDDEN_GIT_WORDS\|^def default_python\|^def gate_lock_path\|^class BisectOptions\|^def bisect_command\|^def bisect_environment\|^def claim_bisect_worktree\|^def open_bisect_worktree\|^def close_bisect_worktree\|^nb = " scripts/nightly_gate.py
  86 nb = _load(...nightly_bisect.py); 114 FORBIDDEN_GIT_WORDS {"push","remote","credential","config"}; 136 NightlyRunner;
  226 SystemRunner (git :229, gate_lock :291, pytest_processes :294, run_pytest :297); 323 default_python; 392 gate_lock_path;
  845 BisectOptions(state_root, worktree, bisect_worktree, python, trigger, deadline, ...); 875 bisect_command; 886 bisect_environment;
  911 claim_bisect_worktree; 938 open_bisect_worktree; 949 close_bisect_worktree -> str
Read scripts/nightly_gate.py:14-16, 762-768   a green night archives the collection artefact beside the receipt
grep -n "^def target_files\|^def junit_failures\|^def classify_run" scripts/nightly_bisect.py
  98 target_files; 126 junit_failures; 148 classify_run(exit_code, report, targets) -> (verdict, failed, detail)
grep -n "^class GateLock\|^PYTEST_CONFIG_OVERRIDES\|^def subprocess_env\|^def running_pytest_processes" scripts/run_test_gate.py
  239 GateLock; 2370 PYTEST_CONFIG_OVERRIDES; 2373 subprocess_env; 2379 running_pytest_processes
Read scripts/run_test_gate.py:1635-1643   the collection artefact holds collected_nodeids
Read scripts/selection_probe.py:53-73     the selector loaded by path (pattern reused)
Read docs/development/platform-maturity-program.md:441, 449-461, 474-478, 810
Grep '^\| *(M\d+|[A-Z0-9-]+-M\d+) *\|' prompts/bf-*.md (count)   645 rows in 62 files (regex hits, not mutation rows: most are milestone rows; Amendment 8)
Amendment 8 (2026-12-03, at 16fe1bc6): Grep '^\|.*\b(Killed by|Killer|killer)\b.*\|' prompts/bf-*.md (count)   197 lines in 107 of 128 tracked files (a table line naming a killer; not a count of mutation tables, and some row-bearing contracts use other headers)
Read prompts/bf-992-episode-owner-id.md:596-603   | Row | Mutant | Killer | ... | M1 | `boot_camp.py` count reverts ... | File 1, case 1 |
git log --no-merges -E --grep=^BF-[0-9]+ origin/main --since=2026-09-01 | wc -l   506 (milestone-shaped since November: M1 tests, M2 fix, M3 trackers)
Read .gitignore:121   /logs/*
Read PROGRESS.md:53, 66   the AD-1391 entry; P2a's bullet ends "... Contract `prompts/ad-1391-p2a-nightly-bisect.md`."
Read DECISIONS.md:124, 159   the AD-1391 section; P2a's last bullet ends "... and the night is recorded first."
Read tests/test_ad1391_nightly_bisect_scratch.py:55-117   hermetic git fixture, QuietRunner, planted pytest.ini, _git/_commit (patterns reused)
Read logs/s5-context/c7354070651-captain-approval-ad1270f-2026-12-02.md:5-9   "The historical BF mutation corpus is kept as an S2 acceptance test."
Read (B4b worktree) prompts/ad-1391-s5-standing-orders-and-activation.md:107   precondition: "the historical BF mutation corpus ... scores zero misses"; ":579-583" T7 asserts the docstring keeps "Condition 2 is kept as an acceptance test"
Read (B4b worktree) prompts/ad-1391-s3b-selected-gate.md:33, 748   targets are the files of the selected nodes; the 60% rule is S3b's gate rule
Amendment 2 (2026-12-03, at 1529fc91 in D:\ProbOS-worktrees\ad1391-s6-rv1):
Read scripts/nightly_gate.py:911-935   claim refuses only options.worktree, common.parent and paths in common; removes any other listed path (:934-935)
Read scripts/nightly_gate.py:949-962   close removes with one --force; a removal problem is returned, not raised
Read scripts/nightly_gate.py:1263-1270   _registered compares resolved, normcased "worktree " lines
Read scripts/nightly_gate.py:1273-1279   the nightly worktree is checked out detached (so "detached" alone does not protect it)
Read scripts/nightly_gate.py:219-247   refuse_unsafe_git raises ValueError; SystemRunner.git raises RuntimeError on a nonzero exit
Read scripts/nightly_gate.py:875-891   bisect_command puts --rootdir and --junitxml as given; bisect_environment puts <worktree>/src on PYTHONPATH
Read scripts/nightly_bisect.py:148-173   classify_run: 0/5 good; 1/2 with a target failed bad; no report unclear
Read scripts/select_tests.py:1621-1624   parse_map catches UnicodeDecodeError and JSONDecodeError only
Read scripts/select_tests.py:1806-1809   load_collection catches OSError and JSONDecodeError only
Amendment 3 (2026-12-03, at ce3864a8 in D:\ProbOS-worktrees\ad1391-s6-consult):
Read scripts/nightly_gate.py:297-306   run_pytest makes the log's parent and opens the log "ab": a log is appended, never replaced
Read scripts/nightly_gate.py:911-962   claim, open and close never write under BisectOptions.state_root (bf_corpus passes the log directory)
Read scripts/nightly_bisect.py:98-110, 126-145   target_files keeps ASCII tests/ files only; junit_failures catches ParseError and ValueError
Read P-1 at contract 1442-1467, 1543-1618   main wrote the report with write_text after score() removed the scratch (N1)
Read P-1 at contract 698-725, 1099-1103   apply_mutant recorded a file after its write; _score_case returned before restore_and_check on None (N3)
Read pyproject.toml:9   requires-python >=3.12 (Path.is_relative_to)
```

## 19. Absence Verified (2026-12-03, at `54505c33`)

```
CLAIM: no corpus manifest, scoring code or test exists
RUN:   Grep 'mutation corpus|BF corpus|historical BF' over scripts/**, tests/**, docs/**; Glob '**/*bf*corpus*'
FOUND: scripts/select_tests.py:21, :28 (the promotion condition); docs/development/platform-maturity-program.md:441, :474; no file
HOLDS: yes

CLAIM: the repository has no .gitattributes (a checkout may convert line endings)
RUN:   Glob '.gitattributes'; git ls-files .gitattributes
FOUND: nothing
HOLDS: yes

CLAIM: PR CI checks out shallow (no fetch-depth set), so a history test must skip there
RUN:   Grep 'fetch-depth' .github/workflows; Grep 'actions/checkout' .github/workflows
FOUND: no fetch-depth; checkout@v7 at ci.yml:50, :138, :164, :200, :243 (default depth 1)
HOLDS: yes

CLAIM: select() applies no 60% selection-share rule (S3b adds it in the gate)
RUN:   Grep '60 ?%|0\.6\b|SELECTION_LIMIT|over 60' scripts/select_tests.py
FOUND: none
HOLDS: yes

CLAIM: no tracked symlink can carry an edit outside the scratch (Amendment 2, 2026-12-03)
RUN:   git ls-files -s | grep -c "^120000"   (at cf87ede8, M1's parent)
FOUND: 0
HOLDS: yes; a declared case's paths are also read with git show, which does not follow a link

CLAIM: no other JSON-derived value is hashed or type-confused in manifest_problems (Amendment 2)
RUN:   Read P-1 manifest_problems, _entry_problems, walk, check_manifest, history_problems (every `in`, `.get`, `==` on payload values)
FOUND: ROW_REASONS, CLASSES, STATUSES are tuples (equality, no hash); `row in skipped` guarded by isinstance(row, str); quota keys are JSON strings; walk's keys are validated classes
HOLDS: yes, apart from version (hashed) and schema_version (true == 1), both repaired

CLAIM: no except in bf_corpus.py turns an I/O failure into an outcome that can reach PASS (Amendment 3)
RUN:   Grep 'except ' scripts/bf_corpus.py at ce3864a8   (25 hits)
FOUND: apply_mutant's read (any OSError -> unappliable) and write (OSError -> None -> unappliable), both repaired; the rest refuse, record a problem that bars PASS, mark the case error, raise Busy or Refused, or class an unparseable source as src-module (class only)
HOLDS: yes, after the repair

CLAIM: every tracked path is printable ASCII, so the name rule refuses no real edit path (Amendment 3)
RUN:   git ls-files | grep -v -E "^[A-Za-z0-9_./-]+$"   (at ce3864a8)
FOUND: desktop/resources/tray-icon@2x.png
HOLDS: yes ("@" is printable ASCII)

CLAIM: the 62 contracts ROW_PATTERN matches are the contracts that hold mutation rows (2.1, section 6, section 18) (Amendment 8)
RUN:   the curation of all 62 candidates (M2/M3 draft, each row-less entry with the curator's notes); Grep killer table lines over prompts/bf-*.md
FOUND: 22 of 62 hold an eligible row, 40 none; in at least 29 of the 40 the curators recorded a mutation table under ids ROW_PATTERN does not match (numbered, NRM-1, LFM-1, BM-1, MX-1, R-1, U1, M4-1, T1, H1); 107 of 128 tracked contracts hold a table line naming a killer
HOLDS: no. Corrected in 2.1, 2.2, section 6 and section 15; v1 keeps the definition and v2 widens it (O5)
```

**Not verified (the orchestrator's commands):**
- Whether a vouched map exists on the host today. The bridge refused `ls` on `%LOCALAPPDATA%\ProbOS-gate`. The design does not depend on it: `--score` refuses an unpinned manifest and one absent at the map's base. To check, run `ls $LOCALAPPDATA/ProbOS-gate/maps`.
- The exact name of the night's archived collection artefact. To find it, read the archived manifest's `collection_path` under `%LOCALAPPDATA%\ProbOS-gate\nightly\<date>\` after a green night.

## 20. Prior Art and Blind Spots

**Internal.**
- The P2a bisect gives S6 its worktree, its serial witness command and how a run is read: absorbed by reuse, not copied.
- The S1b2 probe gives the path-loading pattern and its pinned-window discipline.
- The shadow ledger's enrollment shows the predeclaration pattern, cutoff first. Its `miss` is selection size, not a missed failure, so S6 does not reuse it.
- `docs/research/` holds nothing on test selection. Searched for "test selection", "mutation" and "regression test" under `docs/research/`.

**External** (four searches; date used 2026-12-03):
- **Defects4J** ([rjust/defects4j](https://github.com/rjust/defects4j)). A triggering test "failed before the fix and passes after the fix"; broken and flaky tests are excluded; bugs that no longer reproduce become "deprecated", not deleted. **Adopted:** the witness at declaration and scoring, and `oracle-lost`/`unappliable` kept in the manifest, never removed. **Noted:** its finding that 77% of triggering tests carry knowledge of the bug is the same limit as blind spot 1 below ([arXiv 2310.19139](https://arxiv.org/html/2310.19139v3)).
- **Predictive Test Selection** ([Machalica et al., arXiv 1810.05286](https://arxiv.org/pdf/1810.05286.pdf)). It reports two numbers: individual test failures caught and faulty changes caught, the latter at "over 99.9%". **Adopted:** the miss is counted per case (per change), with the missed nodes listed. **Rejected:** a learned model, because the selector is rule-based by design.
- **RTSCheck** ([Zhu et al. 2019](https://cs.cornell.edu/~legunsen/pubs/ZhuETAL19RTSCheck.pdf)). It found 27 bugs in three regression test selection tools by running them on program variants. **Adopted:** re-applied mutants are a fair safety probe for a selector. **Deferred:** generated variants.
- **Liu et al. ISSTA 2023** ([par.nsf.gov 10467385](https://par.nsf.gov/biblio/10467385)) claim fewer tests with "no loss in safety". **Noted only:** precision work, not needed here.

**`docs/research/reference-projects.md`:** no listed project covers test selection, so no row was examined and none is updated. Overdue rows were considered and deferred as unrelated: AG-UI (never), MCP Apps (2026-04-08), Hermes Agent and AgentSkills.io (2026-06-06).

**Blind spots named.**
1. **It measures re-introduced defects only.** A new defect has no test when it lands, so the nightly is that backstop (stated in the tool's docstring).
2. **The scoring map sits exactly at the change's base.** Live changes meet maps up to 28 h older, with drift and stale paths. Week one's escape count measures that, not S6.
3. **Killers that only fail under parallel load** cannot be witnessed serially. Such a row is `witness-failed` (hard stop 6).
4. **Rows chosen by earlier reviewers** cluster where reviews were thorough (recent tooling). The quotas limit that.
5. **The walk prefers newer contracts**, whose code is still present; older defects are less represented. That is accepted, because a corpus of mostly `unappliable` cases measures nothing.
6. **A score runs once at activation.** Later changes to the selector's rules are not re-scored until O1 is built.
7. **v1 reads only the rows `ROW_PATTERN` sees** (Amendment 8). Contracts whose mutation tables use other ids give no case, so pass 2 filled the places the short classes left (src-module and data) with function-body cases; the predeclaration comment gives the declared counts. Any miss still fails the run; what v1 cannot show is the class spread 2.4 intended. O5 widens the definition in a v2 that only adds cases.

## 21. Review history (append-only)

- **Draft (2026-12-03).** Drafted by `claude-architect` at `54505c33`. Not run before the Builder: P-1, P-2.
- **Amendment 1 (2026-12-03).** Decided by `claude-architect` (headless, read-only); applied by the orchestrator. A Builder hard stop at M1, confirmed by the orchestrator: `_draft` and `_declared` stored the module-level `ADD` list in each entry. `_broken`'s `edit-under-tests`, `edit-climbs-out` and `search-equals-replace` cases changed `ADD[0]` in place, and 19 later tests failed (51 passed, 2 xfailed). With the three cases deselected: 67 passed, 2 xfailed. **Decision A:** both helpers store `json.loads(json.dumps(edits))` and `list(nodes)`. **Rejected:** B, a copy in `_broken` alone, which leaves the other helpers' callers exposed; C, planted lists rebuilt by functions, which needs more edits for the same effect. `ENTRY_OUTCOMES` and `VERDICTS` are deleted because nothing reads them: entry outcomes are fixed by the walk comparison in `manifest_problems`, and verdicts are the keys of `_VERDICT_EXIT`. Counts are unchanged at 34 functions and 72 collected. Not run: the amended blocks. The orchestrator's oracle and the Builder's rerun follow.
- **Amendment 2 (2026-12-03).** Decided by `claude-architect` (headless, read-only); applied by the orchestrator. Diff Reviewer round 1 on M1 (`gpt-6.1-sol`, commit `1529fc91`) found it NOT READY (R1 to R8). The orchestrator reproduced R1, R3 and R5 with planted probes (`G:\tmp\s6verify\test_probe_findings.py`, 3 passed) and read R2, R4, R6, R7 and R8 at the named lines. **The design holds:** each finding is a missing check at the tool's edge. The one contract choice involved (R1: reusing the bisect's helpers, which protect only the checkout they run from) is kept and guarded, and section 2.3's claim that they "refuse the nightly worktree" is corrected. **R1:** `scratch_problem` runs before the claim: the resolved name must end with `-corpus`, and a worktree git lists there must be detached. Rejected: refusing every existing path (a crashed run's leftover would need removing by hand); detached-and-clean alone (the nightly worktree is a detached checkout); a marker or `git worktree lock` (the reused close helper removes with one `--force`, which a locked worktree refuses). What remains: a detached worktree named `<x>-corpus` beside a checkout `<x>`. **R2:** `_cli_path` (`os.path.abspath`, links kept for a venv interpreter) for every path option; `path_problems` in `declare` and `score` refuses a relative path and an interpreter that is not a file; `run_witness` answers `unclear` for a relative path. **R3:** `declare(write=True)` refuses a walk short of its quotas (`insufficient-corpus`, hard stop 1), and quotas other than `QUOTAS` (the same class: an artefact `check_manifest` refuses); `--witness` still runs a partial draft. **R4, the orchestrator's leaning (outside the repository or git-ignored) overruled:** it protects only the invoking checkout, R1's flaw again, and ignored files are often the Captain's own. Instead, `output_problems` requires the log directory to be new or empty and nothing at the report path, checked before the lock and any write; a refusal writes nothing. **R5:** each type is tested before its value and before a lookup (`version`, `schema_version`); the scan of every other JSON-derived membership test found none of the same class (section 19). **R6 and R7, fixed now:** `summarize(outcomes, problems)`; a restore problem is recorded once; any recorded problem bars PASS, and a miss is still FAIL. **R8, fixed now:** T2 changes every leaf of `_valid()`. **Desk-check, folded in (same classes):** JSON Python cannot hold (the integer digit limit's `ValueError`, `RecursionError`) in `read_manifest_file`, the scored manifest, the collection and the map; git failures in `history_check` and `--candidates`, including `refuse_unsafe_git`'s `ValueError` for `--at config`. Tests: T35 to T48 new, T4 two more cases, T2 rewritten, T32 and T33 pass `quotas=`, for 48 functions and 108 collected. Mutation rows S6-M32 to S6-M61; the campaign of record reruns all 61 on the repaired files. Not run: the amended blocks.
- **Amendment 3 (2026-12-03).** Decided by `claude-architect` (headless, read-only); applied by the orchestrator. Diff Reviewer round 2 on M1's repair (`gpt-6.1-sol`, `1529fc91..ce3864a8`) found it NOT READY (N1 to N4). It closed R1, R2, R3, R7 and R8; the residuals of R4 and R6 are N1 and N3. The orchestrator reproduced all four against the committed tool (`probe_s6_n.py`). **The design holds:** the findings trace to two checks that judged one item at a time (`output_problems` judged each path alone; `manifest_problems` judged each field's type, not whether its consumer can take it) and to one exit of `apply_mutant`, not to a contract choice. The repair turns the per-item checks into checks over the whole set. **N1:** `output_problems(log_dir, report, *, scratch, checkout, inputs)` checks the outputs as one set, links resolved: the report is not the log directory or above it, and inside it only as a `.json` file directly in it (the run writes only `.junit.xml` and `.log` names there); neither output overlaps the scratch or lies inside an input (interpreter, collection, map, map store); no input and not the checkout lies inside the scratch. The orchestrator's leaning (an explicit `--json` wholly outside the log directory) is overruled: one rule serves the default and an explicit path alike. `_write_json` creates the report exclusively. `_emit_report` prints a report it cannot write whole on stdout, withholds the closing line and `report=`, and turns a pass into exit 3, because section 11 posts the file's sha256. Rejected: reserving the report at preflight, because an early refusal would leave an empty report. `declare`'s manifest write replaces the draft by design, so it is not exclusive; it moves into `write_manifest`. **N2:** one iterative scan in `manifest_problems`, which every read, scored and declared manifest passes: every string, keys included, is printable ASCII, except `search`, `replace` and `mutant`, which must encode as UTF-8; each problem names its JSON pointer. Rejected: a path-only NUL check, which leaves node ids, keys and the console. **N3:** `apply_mutant` records each file before its write; on a write failure it restores every file it began, then raises. A read error other than a missing or non-UTF-8 file raises too (the desk-check found the read side of the same class). `restore_mutant` attempts every file and raises the first error. `_score_case` records the failure as `error` and runs the status check; `declare` records it and stops. **N4:** `write_manifest` is the one tracked write; T32 asserts one call, and T33 and T40 assert none, with drafts written as bytes. **Desk-check, folded in:** T45 sets the digit limit itself. Checked and unchanged: `--at` reaches only `ls-tree` and `show`; I/O errors in `run_witness` (in `declare`) and `write_manifest` propagate, with no write and no PASS. Tests: T49 to T54 new; T32, T33, T40, T41 (6 to 17), T42 (1 to 4, renamed) and T45 changed; 54 functions, 139 collected. Rows S6-M62 to S6-M85; the campaign reruns 22 rows and runs the 24 new ones. Not run: the amended blocks.
- **Amendment 4 (2026-12-03).** Decided by `claude-architect` (headless, read-only) at the round-three brake; applied by the orchestrator. Diff Reviewer round 3 on M1's second repair (`gpt-6.1-sol`, `ce3864a8..3c2b5d93`) found it NOT READY (N5 to N8) and confirmed N1 to N4 fixed; the orchestrator reproduced all four (`probe_s6_n5.py`). **Decision: continue; round four is the last full review.** After it, only a P1, a regression or a finding that breaks the next run gets a delta fix; anything else goes to the wave's follow-up. **The design holds:** each finding is a member missing from a set the code lists (stdout as a consumer, a destination's ancestor, the manifest among the inputs), not a contract choice. Each set is now enumerated by a test. **N5:** `_say` writes every stdout line, escaping a character the stream's encoding lacks (`nightly_status._say`'s rule); T55 parses the tool and refuses any other stdout writer. Rejected: `sys.stdout.reconfigure` in `main` (a global stream in in-process callers), and refusing an unencodable path (one line, not the stream). Nothing parses `report=` (grep: only `bf_corpus.py:1631`). **N6:** `output_problems` refuses a log directory, report or scratch whose nearest existing ancestor is not a directory; `_make_log_dir` turns a failed `mkdir` in `score` and `declare` into a refusal; `_write_json`'s `mkdir` stays inside its `except OSError`. A scratch beneath a file was refused before only by `git worktree add` inside `scratch_at`. **N7:** `--witness` and `--declare` add the working manifest to the inputs (read before the claim, written by `--declare` after the scratch is removed). `--score` reads it with `git show` at the map's base, so its inputs are unchanged. **N8:** "checked, scored or declared", in the docstring and property 10. **Desk-check (grep at `3c2b5d93`):** 20 `print(` calls, 9 to stdout, now all through `_say`. Writes at `:256`, `:634`, `:648`, `:809`, `:1137`, `:1264`, `:1383-1384` and the witness's junit and log files go to the log directory, report, manifest and scratch, each now in `output_problems`' set or ancestor rule. The seven `_cli_path` options (`:1516-1558`) and the manifest are each in the set. Manifest strings: an `expected_nodes` part `..` passes `_NODE` (`:188`), but `nb.target_files` drops it, so `run_witness` answers `unclear` (`:803-805`), which `declare` refuses and `case_outcome` records as `error`. Each of the 30 `except` clauses refuses, records a problem or a non-scoring outcome, re-raises, or turns PASS into exit 3. Recorded, not fixed: a `write_manifest` failure mid-write leaves a partial draft, which git restores (the draft is committed at M2). **O4:** P-7, in S6's pull request at M3 after B4b is merged; property 8, section 12 and hard stop 4 make the one exception. Tests: T55 to T58 new, T41 three more cases (17 to 20); 58 functions, 149 collected. Rows S6-M86 to S6-M96; the campaign reruns 39 rows and runs the 11 new ones. Not run: the amended blocks.
- **Amendment 5 (2026-12-03).** Applied by the orchestrator under the round-three brake's rule: after round four a regression gets a delta fix and a delta-only re-review, and everything else goes to the wave's follow-up; there is no design choice in it. Diff Reviewer round 4 on M1's third repair (`gpt-6.1-sol`, `3c2b5d93..24b4bd2f`) found it NOT READY and confirmed N5 to N8 closed. **N9** (P2, reached only by a writer with no `encoding` attribute, **regression**; the orchestrator reproduced it with `probe_s6_n9.py`: the round-3 file prints the hash on such a writer, the candidate raises `AttributeError`): `_say` read `sys.stdout.encoding` directly (as `nightly_status._say` does, which this change leaves alone), so a writer an ordinary `print` takes made every successful command of an in-process caller raise. `_say` now reads `getattr(sys.stdout, "encoding", None) or "utf-8"`, and T56 gains a write-only writer (the premise asserted: it has no `encoding`). Row S6-M97. **N12** (P3, a claim wider than the code, regression): "every stdout line goes through `_say`" left out argparse's `--help`, which argparse writes itself (1,653 characters with `_say` called 0 times; reproduced). The docstring and property 7 now name it as the one exception, and T55 carries a comment. **Recorded, not repaired (reached only by an injected fault, not regressions; the wave's follow-up; reproduced by the reviewer):** N10 (P2): the scratch can delete a vouched map's receipt when the receipt lies inside a registered, detached leftover scratch and the map store lies outside it, because `output_problems` protects the store directory and not the receipt the vouch names; N11 (P2): a failed git read of a listed candidate contract is taken as absent (`_show` turns the `RuntimeError` into `None` for a path `ls-tree` just listed), so `--candidates` and `--check --history` count one candidate fewer and a pinned 20-entry manifest can pass. Tests: no new function (58 functions, 149 collected). Rows: S6-M97 new; the campaign reruns the baseline, S6-M86 and S6-M87 and runs S6-M97. Not run: the amended blocks.
- **Amendment 6 (2026-12-03).** Decided by `claude-architect` (headless, read-only); applied by the orchestrator. The base-move ruling of 2026-12-03 (#1968 comment 7388360795) asked for a **Base move after a gate** bullet in M3. P-8 is that bullet, after **Broad-gate currency**. It records the rulings of 2026-11-27 (#1820 comment 7210904892), 2026-11-30 (#1968 comment 7287546265) and 2026-12-03 and adds no rule; the Captain's narrowing is recorded as proposed and not in effect. **Withdrawn while drafting it:** the 2026-12-03 clause that a clean, non-overlapping move of a source file lets the gated head be pushed unchanged. It contradicted the 2026-11-27 boundary (a move touching `src/`, `tests/`, `scripts/`, the CI files or the dependency files needs a re-gate), **Broad-gate currency**, and the 2026-12-03 ruling's own reason that CI on the merge ref is not the Windows host the receipt certifies. Withdrawing it restores the earlier, stricter rule, and no push used the clause. The `ui/` half stands where the 2026-11-27 boundary allows it. The word "expected" from summaries of the 2026-11-27 ruling is left out, because the ruling's record does not use it. No pinned test: the bullet changes no rule, and a pin would edit a B4b test file or M1's reviewed file. Sections 2.5, 3, 9, 10 (property 8), 12, 13, 14 and 15 now name P-8 with P-7, and the header's file list names the profile. No code, test or count changes (58 functions, 149 collected). Not run: the amended blocks.
- **Amendment 7 (2026-12-03).** Decided by `claude-architect` (headless, read-only, session `b8e9793e`); applied by the orchestrator. M2's draft showed that entries 2 and 3 are the same mutant, taken from two contracts of BF-1030 (`prompts/bf-1030-flaky-tests-and-flake-record.md` row S1-M1 and `prompts/bf-1030-s3-shutdown-dump-crash.md` row S3-M1): the same edit to `scripts/_ci_shard_pytest_plugin.py`, the same expected node and the same `fix_commit` (`8823e15e`); the orchestrator compared the two entries field by field in the draft. The walk takes both, because each is its contract's first eligible row. **Decision A: keep both and disclose.** Dropping one by hand would be the hand-picking the design forbids; a duplicate cannot hide a miss, because a miss on it fails the run either way; and the tool has no uniqueness check and numbers cases by position (`bf_corpus.py:497`, `:1342`), so it accepts the pair. **What a duplicate costs:** the file is `tooling` (`bf_corpus.py:556`) and the tooling quota is 2 (`:147`), so if both are accepted the whole tooling class is one distinct mutant, which is a gap in coverage and not an error (a distinct tooling case belongs to a v2, which only adds cases, and is the Architect's call); and with 19 distinct mutants the floors need 16 scored and 5 hit-selected, so a hit-selected duplicate supplies 2 of those 5. **Rejected:** B, a new skip reason `duplicate-mutant` (a change to M1's reviewed tool, tests and rows and a delta review, for a case that costs the verdict one count); C, the walk taking the next eligible row of a contract whose first eligible row duplicates an earlier entry (a change to rule 2 and to `--check --history`, so also a tool change). **Applied:** rule 7 of section 6 keeps a duplicate; M3 step 3 lists the duplicate groups and the distinct counts, and changes nothing in the manifest; property 1 recomputes the groups; the predeclaration comment marks each group and states the distinct count overall and per class; the result comment recomputes both floors over distinct mutants and holds back S5's precondition 4 if one fails until the Architect rules. No code, test or count changes (58 functions, 149 collected). The Architect wrote no blocks (decision A), so the orchestrator wrote these.
- **Amendment 8 (2026-12-03).** Decided by `claude-architect` (headless, read-only); applied by the orchestrator. Curating all 62 candidates gave 22 contracts with an eligible row and 40 with none. The cause is the row definition: `ROW_PATTERN` matches the milestone tables of most older contracts (no mutant, no killer) and does not see their mutation tables, whose ids are numbered or carry other prefixes (`1`, `NRM-1`, `LFM-1`, `BM-1`, `MX-1`, `R1`, `U1`, `M4-1`, `T1`, `H1`); the curators recorded such a table in at least 29 of the 40. Section 18's "645 rows in 62 files" counted regex hits as mutation rows, an unverified premise of the draft. The walk, simulated with the tool's `case_class` and `walk`, accepts 20 of 20 with `stop=None`: pass 1 takes 15 (entries 1-6, 8, 9, 11, 14, 15, 17, 18, 19, 61) and pass 2 takes 5 passed-over src-body entries (21, 23, 48, 57, 58); 59 and 60 stay `quota-full`. By class: src-body 14, src-module 2, data 2, tooling 2 (one mutant, Amendment 7): 19 distinct mutants. **Decision A: declare v1 as the procedure yields, and disclose.** The sample stays predeclared and blind (the definition was fixed in M1 before curation, and nothing was scored), and every case is a witnessed historical defect, so a PASS is real evidence of zero misses; what v1 lacks is the class spread of 2.4, which the predeclaration comment states. **Rejected:** B, widening the definition in v1 now: a table reader in M1's reviewed tool after "round four = last full review", for a coverage defect that is not a P1, plus a re-walk from entry 11, where bf-1006 (two contracts) and bf-1001 would enter. **Applied:** 2.1, 2.2, section 6 M2 step 1, hard stop 1, section 18, section 19, blind spot 7, O5, property 1 and section 11. No code, test or count changes (58 functions, 149 collected). Because the walk ends with `stop=None`, `--check --history` requires every one of the 62 entries, so none is deleted.
- **Amendment 9 (2026-12-03).** Decided by `claude-architect` (headless, read-only, session `843765ab`); applied by the orchestrator. Amendment 8 corrected the contract's account of the candidates and the walk but left five sentences saying more than the declared corpus shows: P-5 ("contracts with mutation rows", "a walk fills fixed quotas in order") and P-6 (the second bullet's "a walk over fixed class quotas takes them in order"), property 7 ("fills every quota"), acceptance criterion 2 ("20 cases under the quotas") and blind spot 7 (class counts the witness can still change). **A9-1 and A9-2** reword P-5 and P-6: the candidates are the contracts that hold a row `ROW_PATTERN` matches; the walk takes entries in order while their class's quota has room and then fills the places left, in order, from the entries it passed over, so a class can hold more than its quota; v1 reads only `M<n>` and `<PREFIX>-M<n>` rows and a later version widens the row definition and only adds cases (O5). **A9-3** adds one DECISIONS.md bullet recording decision A (v1 is declared as the procedure yields; widening the definition inside v1 after curation was rejected because the tool is reviewed and a coverage gap cannot hide a miss), so a reader of the decisions log does not need this section. **A9-4 to A9-6** reword property 7, acceptance criterion 2 and blind spot 7 without class counts. The trackers state no class numbers; the predeclaration comment gives the declared counts. Not changed in S6, and left to the O5 follow-up: the tool's own wording (`scripts/bf_corpus.py` lines 13, 23, 82, 182, 677 and 1200 say "mutation row" or "fills every quota" where they mean a row `ROW_PATTERN` matches or "accepts every place"; the message at line 1263 says "fills every quota", and T40 matches only its "insufficient-corpus: the walk accepts" part), because M1 is reviewed and pinned. The pull request body and the predeclaration comment state the v1 limit in these three sentences: "v1 reads only the mutation rows whose id `ROW_PATTERN` matches (`M<n>` or `<PREFIX>-M<n>`), and many older BF contracts number their mutation tables otherwise, so most candidate contracts gave no case and the walk's second pass filled the short classes' places with src-body cases. The sample is still predeclared and blind, and every case is a witnessed historical defect, so a PASS is real evidence of zero misses; what v1 does not show is the class spread its quotas intended. A v2 that widens the row definition and only adds cases is the follow-up (O5 in the contract), not a condition of S5's activation." The predeclaration comment follows them with the counts section 11 requires (distinct mutants overall and per class, and the `quota-full` and `no-eligible-row` counts); the pull request body adds "per-class counts: see the predeclaration comment on #1968".
- **Amendment 10 (2026-12-03).** Decided by `claude-architect` (headless, read-only, session `0ea4d5d3`); applied by the orchestrator. While checking the curated draft against the contracts the orchestrator found that the tool names a row by its id alone (`row`, the keys of `skipped_rows`, and the check in `--check --history` that some line of the contract begins with the id) and that the curators had read a repeated id as its first occurrence, a rule this contract did not state. A scan of the 62 candidates at `4089fb44` found 6 contracts that repeat an id and one whose outcome it changes: `prompts/bf-989-guided-reminiscence-agent-recall.md` (entry 19) repeats M1 to M3 of its milestone table (lines 19 to 21) in its mutation table (lines 1350 to 1368), so its case is M4 (line 1353) and the mutation table's own M1 to M3 are not read. The other five (BF-1012, BF-992, BF-994, BF-993, BF-952) change no outcome, and `skipped_rows` is complete under the convention for all 62 entries (no missing id, no extra id, no chosen row listed). **Decision A: a row is named by its id; a repeated id means its first occurrence; a later row with that id is shadowed and joins the v1 limitation** (O5's v2 qualifies an id by its table). **Rejected:** B, re-curating BF-989 to the mutation table's M1 (a reader looking up M1 reaches the milestone row at line 19, and `skipped_rows` already holds M1 under that id, so the chosen row would also be a skipped row); and having the tool refuse a repeated id (a tool change after Amendment 9, and it would remove the BF-1012 and BF-992 cases, whose first occurrences are valid). **Applied:** A10-1 (2.2: the convention), A10-2 (rule 2: rows are read in file order by id, and "the next row" is the next one that is not shadowed), A10-3 (property 1: a shadowed row is the recorded limitation, not a finding; check BF-989's case M4 and its skipped M1 to M3), A10-4 (the predeclaration comment states the repeated-id rule and names BF-989). No code, test or count changes (58 functions, 149 collected); the tool's docstring at line 175 ("first eligible row") needs no change.
- **Amendment 11 (2026-12-03).** Decided by `claude-architect` (headless, read-only; consults `s6e21` and `s6e21b`, sessions `f2443e2c` and `650f1c0f`); applied by the orchestrator, who wrote the blocks from the Architect's text. Witness run w1 over the 62-entry draft (22:07Z to 22:43Z, at `4089fb44`) witnessed every eligible entry but 21 good without the mutant and bad with it, with failed sets equal to `expected_nodes`; `walk: 20/20 accepted, stop=None`. Entry 21 (BF-985 S-M1: `timer.cancel()  # bf-985 F3 ...` becomes `pass` in `src/probos/knowledge/store.py`) has three killers in two files: the `[absent]` and `[present]` parameters in `tests/test_bf960_knowledge_flush_race.py`, and the seam test in `tests/test_issue1419_failed_start_rollback.py` (a file of 291 tests that boots real runtimes). That seam test sets `commit_debounce_seconds=600.0` (line 2659) and asserts the rollback cancelled the armed timer (line 2676); the mutant leaves that timer armed. Without the mutant both files passed in 339 s (291 passed). With the mutant the run started at 22:28:22Z and was stopped by hand at 22:38:15Z, 593 s in, with no summary line and no junit report: the log showed `FF` early, dots, one `F` at 98% and one more dot; the process's CPU time was 99.9 s at 22:32:30Z, 144.6 s at 22:35:29Z, 144.7 s at 22:37:21Z and 144.7 s at 22:37:29Z, with 134 threads and one child process (`tests/fixtures/failed_start_child.py`), so it used no CPU for somewhere between about 2.7 and 5.7 minutes before the stop. Whether it would have ended inside 900 s was not observed and is not claimed. The consult request that first described this said "about 9 minutes idle"; that was wrong (9 minutes was the run's age at the stop), and the Architect re-ruled on the figures above. **Decision (a), on a bound the Architect corrected:** every kept node's file must end its witness run, with and without the mutant, within 450 s, half of `WITNESS_TIMEOUT_SECONDS`, because scoring re-runs the same files under the 900 s limit at a later base and one `error` makes the score `INSUFFICIENT`. The Architect chose 450 s after seeing the 593 s figure and says so; the factor of two comes from scoring's error rule, the 339 s without-run passes the bound (a cost rule aimed at this file would have dropped it), and the bound binds every entry alike. The earlier 900 s bound was withdrawn as the defect, because it would have kept a node whose file ends at, say, 870 s and made every score a coin flip on that case. **Rejected:** (b) cost alone (the 20 to 30 minutes of section 11 is an estimate, not a rule, and a per-case cost drop is the hand pick the walk forbids); (c) observing the run to its end (the outcome under the 450 s bound is already fixed). Entry 21's seam node is dropped: `expected_nodes` are the two bf960 nodes, and its `mutant` ends with the Architect's suffix (`; oracle: ... dropped (rule 4 run bound: its file's with-mutant run had not ended 593 s in; bound 450 s)`). The case is weaker than its row: a hit needs only `tests/test_bf960_knowledge_flush_race.py` among the selected files. **Applied:** A11-1 (rule 4: the run bound, the drop, the record in `mutant`, the 60-minute hard stop), A11-2 (the predeclaration names each weaker case and gives the sum of the with-mutant run times), A11-3 (the scoring estimate is the measured sum, not 20 to 30 minutes), A11-4 (hard stop 8). **Standing rule:** a killer file does not end when its run has no summary line 450 s after it started (a run that ended later, or a hand stop recorded after 450 s); a hand stop before 450 s proves nothing, so rerun the entry; each drop is named in `mutant` and in the predeclaration; there is no separate cost test. The durations on every other w1 run's summary line were read: the longest, apart from entry 21's, were 116 s (entry 11) and 92 s (entry 3), and the with-mutant runs of the 21 witnessed entries sum to 593.8 s. The declare run's witness of entry 21 runs only `tests/test_bf960_knowledge_flush_race.py`; if entry 21 is not good without and bad with, with a failed set equal to the two bf960 nodes, the declare stops and goes back to the Architect (no fallback to S-M2 by hand). No code, test or count changes.
- **Amendment 12 (2026-12-03).** Decided by `claude-architect` (headless, read-only; consults `s6a1`, `s6b1`, `s6a12w` and `s6a12x`, sessions `b0e0aa8f`, `e5e15e51`, `8a22f641` and `c58c9d9f`); applied by the orchestrator, who wrote the blocks from the Architect's text and the entry from its answers. Diff Reviewer round 1 on M3 (`906a89e3`, both reviewers `gpt-6.1-sol`): reviewer A found A1 (P3), and reviewer B found B1 (P2) and B2 to B4 (P3), all ordinary reach. The orchestrator checked each finding first-hand, and all five are fixed in this round. **A1:** reviewer A read entry 10's skipped row M4, recorded `no-pytest-oracle`, as `mutant-in-tests`. **Decision: the record stands, and rule 2's order and its reading of a row's killer are stated.** The four conditions are tested in the order listed, and a skipped row's reason is the first that fails. The first condition asks whether the row gives a pytest killer for its mutant, by name or by a label, number or description that the contract resolves, and M4 declares its mutant an expected survivor ("none under command 1 ... expected survivor ..."), even though it adds a run (command 2) under which the mutant dies. The curators applied that order throughout (consult `s6a1`, corrected by consults `s6a12w` and `s6a12x`: all 9 `mutant-in-tests` rows give a pytest killer that their row says kills the mutant (named tests, the contract's selectors S3 and S4, or the new test file, which BF-993's M6 gives as "new file"); the 20 cases give theirs by a test's name, by the contract's labels or numbers, or by a description; the one recorded row that declares an expected survivor, entry 10's M4, is `no-pytest-oracle`; the manifest holds no `not-applicable` or `witness-failed` row; and BF-993's M4b, whose Expected cell reads "SURVIVES by design", is not a row v1 reads). Rewriting one row would make it the exception, change the manifest and its pin, and need a new declaration. **Rejected:** relabelling M4 and declaring again; a reading by the Expected cell alone (BF-993's M6 names its killer in its Selectors cell, "new file"); a reading that counts any command's test list (M4's own row names command 2, which runs a pytest node that fails under it, yet declares the mutant an expected survivor). **Applied:** A12-1 (rule 2) and A12-2 (property 1), and with R2-1's repair A12-5 (rule 2's first bullet), A12-6 (rule 4), A12-7 (property 2) and A12-8 (2.1's vocabulary). **B1:** 2.1 and P-6 said that the rows and their killers were written before the selector existed. Measured with `git log --diff-filter=A` (the orchestrator's table, one line per case): `scripts/select_tests.py` was first committed at `d45ae9c3` (2026-09-02, AD-1270f), and every one of the 20 cases has a contract or killer file added after that commit. AD-1391's first change to that file is `bbf52ca0` (2026-11-30, slice S1a), and 5 of the 20 cases (BF-1035 BF1035-M1, BF-1030 S3-M1, BF-1008 C1-M1, BF-1008 C2-M1, BF-985 S-M1) have such a file added after it. **Decision:** independence rests on the procedure alone. Each row was written by its BF's own review to prove that BF's fix and names its killers. The row definition and the walk were fixed in M1 before curation, no case is chosen by hand, and nothing is scored before the declaration. "Their killers are the BF's regression tests" becomes "the tests the row names", because some killer nodes live in test files older than their BF (for example `tests/test_dreaming.py` for BF-1002). **Rejected:** a dated claim that excepts the 5 cases (an argument that needs exceptions does not hold); a statement that no row was written with the selector in mind (an intent that no record shows); and dates in P-6 or in the predeclaration comment (the procedure already settles what they would show). **Applied:** A12-3 (2.1) and A12-4 (P-6, and the same bullet in `DECISIONS.md`). **Errata (B2 to B4), recorded here because this history is append-only:** Amendment 11 calls `tests/test_issue1419_failed_start_rollback.py` "a file of 291 tests". The file has 271 tests; 291 is the two-file run's total (271 plus 20 in `tests/test_bf960_knowledge_flush_race.py`, from run w1's `e21-without.junit.xml`), and that entry's "291 passed" is right. Amendment 10 cites "the tool's docstring at line 175 ("first eligible row")". The wording is at `scripts/bf_corpus.py` line 24 ("its first eligible row or none"), and line 175 is `"pyproject.toml",`. The conclusion (no change to the tool) stands. Amendment 11 summarises A11-3 as "the scoring estimate is the measured sum, not 20 to 30 minutes". A11-3 as applied (section 11, step 3) keeps "about 20 to 30 minutes" as an estimate and adds that the predeclaration gives the measured sum of the declared cases' with-mutant run times. That sum is a witness figure, not a scoring duration. No code, test, manifest, pin or count changes (58 functions, 149 collected). **Round 2 (reviewer C, `gpt-6.1-sol`, on `1d268d16`).** **R2-1** (P2, ordinary reach, a regression of this amendment): A12-1 as first applied passed a row only when its Killed by, Killer, Selectors, Expected or Command cells named a pytest test, a test file or one of the contract's selectors or commands, so it rejected the declared cases C02 and C03, whose Expected cells describe the failing assertion and name no test, and, read strictly, every case whose killer cell gives a label, number or description instead of a test's name (C12 "File 1, case 1", C18 "T10"). That reading by named cells was too narrow: the curators resolved each such reference to its nodes through the contract, and `--declare` witnessed those nodes; the wording had been tested against the skipped rows only (consult `s6a12w`), not against the 20 cases. Rule 2 now asks whether the row gives a pytest killer for its mutant, named or referred to, and rule 2's first bullet, rule 4, property 2 and 2.1's vocabulary say the same (A12-5 to A12-8). The record was then checked against the final wording, and all 217 skipped rows are placed as recorded. Of the 208 `no-pytest-oracle` rows, 56 sit under a header that names a killer, a selector, an expectation, a failure or a command: BF-1000's M1 to M26 (their killers are vitest cases of `ui/src/store/__tests__/useSettingsStore.bf1000.test.tsx`), BF-999's S-M1 to S-M20 (header "Killer (vitest)"), the four control rows whose mutant is `none` (BF1035-M0, C1-M0, C2-M0 and S-M0), BF-994's retired A3-M18, BF-889's M0 to M3 (work-plan rows with the commands to run) and entry 10's M4; the other 152 sit in milestone, work-plan or budget tables that hold no mutant. **R2-2** (P3, size): this entry repeated its B1 paragraph and errata; it now holds them once. Still no code, test, manifest, pin or count changes.
