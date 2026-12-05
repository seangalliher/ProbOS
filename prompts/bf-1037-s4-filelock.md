# BF-1037 S4 (#2029): uv.lock moves filelock 4.2.1 -> V (4.3.0 today) for Dependabot alerts 524 to 553, a lock-only slice

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05, amendment 1 (F12 judging at 4.3.x; two cites); amendment 2 (the ledger heading rule: no DECISIONS heading or commit subject starts with `BF-1037`); amendment 3 (L4 text, the lock-file mode claim, the trigger statement)
**Status:** ready to build. The Builder's first pytest starts after the speech lane's broad gate ends (about 01:15Z on 2026-12-05, the orchestrator confirms).
**Base:** `origin/main` at `e569f745`, branch `feat/bf-1037-s4-filelock-20261205`. If main has moved, see section 2's preconditions.
**Dependencies:** none. The parent contract is `prompts/bf-1037-dependabot-alerts-ui-desktop.md` (S1 merged in PR 2037). This contract owns S4 only.
**Estimated tests:** 0 new. The checks are four existing test files, Windows ml-path rows, two Linux runs and the ledger trio.
**Shape:** two commits (C1 the lock, C2 the trackers), one Diff Reviewer round, one receipted broad gate, one PR with `Refs #2029`. No new AD or BF number: S4 is a slice of BF-1037, so `scripts/ad_ceiling.py` was not run.

## 1. Problem and decision (settled in consult b2filelock; not reopened here)

- **Alerts.** 524 to 553 (30, contiguous) on `uv.lock`, filelock 4.2.1. Ranges: `< 4.3.0` (26, first patched 4.3.0), `>= 4.2.1, <= 4.2.12` (3, first patched 4.3.0), `>= 3.13.2, <= 4.2.11` (1, first patched 4.2.12). 25 low, 5 medium. Source: #2029's body (edited 2026-12-05 00:22Z); the Builder re-reads the live list (row V0).
- **Lock.** `uv.lock:1029-1036` is the one `filelock` package entry (4.2.1). Its dependents are huggingface-hub 1.13.0 (`:1401-1402`, dependency at `:1405`) and torch 2.13.0 (`:4256-4257`, dependency at `:4262`). `pyproject.toml` does not name filelock (section 9), so no floor is added.
- **Decision.** `uv lock --upgrade-package filelock==<V>` with uv 0.10.9. Only the filelock entry changes. No change to `pyproject.toml`, `.github/dependabot.yml`, `scripts/ml_path_reference.json`, any workflow or any test. The Captain is not needed.
- **V's rule.** V is the lowest final, non-yanked filelock release on PyPI that lies outside every open filelock alert's vulnerable range on `uv.lock`, read at build time (row V0). With today's three ranges, V = **4.3.0**. If a newer advisory is open by then (4.3.3, released 2026-12-04, carries a Unix symlink security note; section 11), the rule moves V to the lowest release outside it. If V is not a `4.3.x` release, **stop** for the Architect.

**Heavier designs rejected:**
- `uv lock --upgrade-package filelock` (latest): takes 4.3.3 without an alert requiring it. The rule takes the lowest release outside the alerts, as batch E's D1 did (`DECISIONS.md:318`).
- A `filelock>=V` floor in `pyproject.toml`: filelock is transitive, and batch E set the precedent of no floor for it.
- Regenerating `ml_path_reference.json`: `check` compares rows and only prints `generated_with` (`scripts/ml_path_check.py:310-320`), and #2029's body keeps the file as it is.

## 2. Preconditions, roles and stops

**Preconditions** (the Builder records each one):
- `git rev-parse HEAD:uv.lock` = `3d8b59761d035071e02940314cd61b4e860ca1e1` and `HEAD:pyproject.toml` = `a2c977239a33efec22bdcc64914a93267546bbb0`. If either differs, **stop**: main changed the lock and section 3's expected diff must be re-read.
- `uv --version` prints `uv 0.10.9` (the pin at `tests/test_bf1008_c2_ci_workflows.py:34` and `.github/workflows/ml-path.yml:54`).
- `VIRTUAL_ENV` and `UV_PROJECT_ENVIRONMENT` are unset before row V1, and no `UV_*` variable other than the ones this contract sets is present (`Get-ChildItem env:UV_*`).
- The orchestrator has confirmed that the speech lane's gate has ended before any pytest.

**The Builder may:** run rows V0 to W6 and the focused files; create the scratch directory `G:\probos-scratch\bf-1037-s4` (it must not exist beforehand); edit `uv.lock` only through `uv lock`; apply P-T1 and P-T2 in section 6 when the orchestrator hands it the record; run the ledger trio; stage named paths.

**The Builder may not:** edit any other file; run `uv sync`, `uv pip` or `pip` against `D:\ProbOS\.venv`; touch `%USERPROFILE%\.cache\huggingface`, `%USERPROFILE%\.cache\torch` or `%LOCALAPPDATA%\ProbOS\data`; push, open a PR, comment on GitHub or dismiss an alert; run the broad gate; commit (the orchestrator commits); `git add -A`.

**Hard stops** (the Builder keeps its files and reports): any precondition fails; V is not `4.3.x`; any **hard** row in section 4 fails; row W6 shows a write to a real cache or to the data directory.

## 3. C1: the lock change (`uv.lock`)

From the worktree root, in PowerShell:
```
uv lock --upgrade-package filelock==<V>
uv lock --check
git diff --numstat -- uv.lock
git diff --stat
git diff -U0 -- uv.lock
```
**Expected** (V = 4.3.0): `uv lock --check` exits 0; numstat exactly `3	3	uv.lock`; `--stat` lists `uv.lock` alone; the `-U0` hunks touch only `uv.lock:1031`, `:1033` and `:1035`, which become:
```
version = "4.3.0"
sdist = { url = "https://files.pythonhosted.org/packages/6c/bf/a895b0b8e83d0a64d134f658e393e83998abfc22bbb8b58181ce55268706/filelock-4.3.0.tar.gz", hash = "sha256:143407310acf479e82d88068e3b9a6486f45fb410c0ed8729fe7359eaabeb6f1", size = 742199, upload-time = "2026-11-22T02:15:03.187Z" }
    { url = "https://files.pythonhosted.org/packages/68/66/870b527908a06c7ec0e91239bd2c4d0bb22921efd4f915428b4e47d461a6/filelock-4.3.0-py3-none-any.whl", hash = "sha256:f933f39f7e01249a4a49b9abab30edc6d4b874624c3de5dd0b0d137aa8adb979", size = 244553, upload-time = "2026-11-22T02:15:01.667Z" },
```
The url, hash and size come from `https://pypi.org/pypi/filelock/4.3.0/json` (read 2026-12-04); the upload times are PyPI's (`2026-11-22T02:15:03.187174Z`, `02:15:01.667618Z`) written to milliseconds as uv writes the 4.2.1 entry. If V is another 4.3.x, the Builder reads `https://pypi.org/pypi/filelock/<V>/json` and checks each url, sha256 and size against it the same way.

**If anything else moves** (another package, a `dependencies = [...]` block added to the filelock entry, `revision`, a marker, more than three changed lines): **hard stop**. Do not hand-edit the lock, do not try another uv command. Keep the file and report the full `git diff -U0 -- uv.lock`.

## 4. Builder rows (paste every named output line)

Set up once per PowerShell session (the scratch root must not exist before):
```
$S = 'G:\probos-scratch\bf-1037-s4'
New-Item -ItemType Directory "$S\venv", "$S\ml-cache\huggingface", "$S\ml-cache\torch" | Out-Null
Remove-Item Env:HF_HUB_CACHE, Env:HUGGINGFACE_HUB_CACHE, Env:TRANSFORMERS_CACHE, Env:SENTENCE_TRANSFORMERS_HOME, Env:HF_HUB_OFFLINE, Env:PROBOS_EMBEDDINGS, Env:XDG_CACHE_HOME, Env:VIRTUAL_ENV -ErrorAction SilentlyContinue
$env:UV_PROJECT_ENVIRONMENT = "$S\venv"
$env:HF_HOME = "$S\ml-cache\huggingface"
$env:TORCH_HOME = "$S\ml-cache\torch"
$G = "$S\venv\Scripts\python.exe"
```

| # | Command | Expect | Kind |
|---|---|---|---|
| V0 | `gh api "repos/seangalliher/ProbOS/dependabot/alerts?state=open&ecosystem=pip&package=filelock&per_page=100" --paginate --jq '.[] \| [.number, .dependency.manifest_path, .security_advisory.ghsa_id, .security_advisory.severity, .security_vulnerability.vulnerable_version_range, (.security_vulnerability.first_patched_version.identifier // "-")] \| @tsv'` | every row's manifest is `uv.lock`; V derived by section 1's rule and written down with the ranges it clears | hard (V must be `4.3.x`) |
| W0 | before anything below: for each of `$env:USERPROFILE\.cache\huggingface`, `$env:USERPROFILE\.cache\torch`, `$env:LOCALAPPDATA\ProbOS\data`: `Get-ChildItem -Recurse -File <dir> -ErrorAction SilentlyContinue \| Measure-Object -Property LastWriteTimeUtc -Maximum` and the `Count` | record the three maxima and counts | report |
| C1 | section 3 | as section 3 | hard |
| V1 | `uv sync --locked --python 3.12 --group dev --extra discovery --extra browser` (CI's shard install, `ci.yml:68`, with `--python 3.12` added to pin the scratch venv's interpreter; into `$S\venv`) | exit 0; record `& $G -VV` | hard |
| W1 | `& $G -I -c "import filelock, importlib.metadata as m; print(m.version('filelock'), filelock.__file__)"` | `<V>` and a path under `$S\venv` | hard |
| W2 | `& $G -I -c "import importlib.metadata as m; fs=[str(f) for f in m.files('filelock')]; print(len(fs)); print([f for f in fs if not f.startswith(('filelock/', 'filelock-')) or f.endswith(('.pth', '.pyd', '.dll', '.so'))])"` | a count and `[]` (pure Python, no `.pth`, nothing outside the package and its dist-info) | hard |
| F1 | `& $G -m pytest tests/test_bf1008_c2_ml_path.py tests/test_bf1008_c2_ci_workflows.py tests/test_bf1008_c3_pinned_installs.py tests/test_bf1008_dependabot_config.py -q -n 0` | green; record the summary line | hard |
| W3 | `& $G scripts/ml_path_check.py fetch --cache-root "$S\ml-cache"` | exit 0; lines `lock: downloaded config.json at <rev> into an empty cache ...`, `cache: <N> bytes under ...`, `fetch: ok` | hard |
| W4 | `$env:HF_HUB_OFFLINE = '1'; & $G scripts/ml_path_check.py check --out "$S\vectors.json"; Remove-Item Env:HF_HUB_OFFLINE` | exit 0; seven row lines ending `ok`; `reference made with: ... filelock 4.2.1 ...` (the reference is unchanged); `check: 7 of 7 rows ok` | hard |
| W5 | `Get-ChildItem -Recurse -Directory "$S\ml-cache\huggingface" -Filter .locks` | at least one `.locks` directory under the scratch cache | report |
| W6 | W0 again | identical maxima and counts | hard |
| L1-L3 | the ledger trio (section 6), after P-T1 and P-T2 | as stated | hard |

**A red F1, W3 or W4.** Before classifying, run the same row at the base: a second worktree at `e569f745` (`git worktree add <scratch> e569f745`), a second venv in a new empty directory under `$S` synced the same way (it must report filelock 4.2.1), and a second empty `ml-cache`. Red at the base too: the cause is the host or the network, not V; report and let the Linux runs (section 5) decide. Green at the base: **stop**, the Architect triages.

Afterwards: `Remove-Item Env:UV_PROJECT_ENVIRONMENT, Env:HF_HOME, Env:TORCH_HOME`. Keep `$S` until the PR merges (the gate uses `$S\venv`, section 7).

## 5. Linux evidence (orchestrator, after C1 is committed locally and before C2)

Both runs use one scratch branch, `scratch/bf-1037-s4-linux`: C1 plus the two files of row F12-R1, never opened as a PR, never merged, deleted afterwards. As in C3 (`prompts/bf-1008-c3-chain-poll-pinned-installs-model-register.md:1375`), it carries no `src/` or `tests/` change and is not the work branch, so the gate receipt does not govern its push. No workflow's `push` or `pull_request` trigger matches `scratch/bf-1037-s4-linux`: `ci.yml:4-7` push and pull_request `[main]`; `ml-path.yml:10-18` pull_request and push `[main]`; `cowork-image.yml:10-17` pull_request `[main]`, push `[main, 'scratch/cowork-image/**']`; `docs.yml:4-5` push `[main]`. So the push runs the row's workflow alone; the run list of 2026-12-05 showed exactly one run for that push.

**Files.** Copy the workflow (`...c3...md:1400-1442`) and the row script (`:1445-1547`) exactly, with only these substitutions:
- the workflow's `name:` → `F12 flock row, BF-1037 S4 (scratch, never merged)`; its push branch → `'scratch/bf-1037-s4-linux'`;
- the script's `EXPECTED` → `{"filelock": "<V>", "huggingface-hub": "1.13.0"}`;
- the script's docstring and the workflow's leading comment may name BF-1037 S4; nothing else changes.

**Commands** (from a clean worktree):
```
git worktree add <scratch-worktree> -b scratch/bf-1037-s4-linux <C1 commit>
# write the two files, then
git add .github/workflows/f12-flock-row.yml scratch-f12/f12_flock_row.py
git diff --cached --stat                 # exactly these two files, both new
git commit -m "BF-1037 S4: scratch Linux evidence for filelock <V>, never merged (Refs #2029)"
git rev-parse HEAD                       # record
git push origin scratch/bf-1037-s4-linux
gh workflow run ml-path.yml --ref scratch/bf-1037-s4-linux
gh run list --branch scratch/bf-1037-s4-linux --limit 5 --json databaseId,workflowName,event,headSha,status,conclusion,url
gh run watch <id> --exit-status         # once for each of the two runs
gh run view <id> --log                   # once for each
git push origin --delete scratch/bf-1037-s4-linux
git ls-remote origin scratch/bf-1037-s4-linux    # prints nothing
git worktree remove <scratch-worktree>
git branch -D scratch/bf-1037-s4-linux
```
Pick the runs whose `headSha` is the recorded commit: one `F12 flock row ...` run (event `push`) and one `ML path` run (event `workflow_dispatch`, which `ml-path.yml:26` allows; it runs `ml-path.yml` as it is on that ref, which equals main's).

**Judging.**
- **ML path (dispatch):** green, with `fetch: ok` and `check: 7 of 7 rows ok` in the log. Red: **stop** for the Architect with the failing step's last 40 lines.
- **F12 row:** C3's outcome table (`...c3...md:1551-1558`), restated for 4.3.x, because 4.3.0 reworked the soft fallback (section 11). At 4.3.0 the lock keeps its Unix type during the fallback: `filelock/__init__.py:89-107` binds `FileLock` to `UnixFileLock` with no class swap anywhere in the wheel; `filelock/_native/_unix.py:147-150` acquires through a temporary `SoftFileLock` that shares the lock's state (`:124-133`); `_fallback_to_soft_lock` (`:287-292`) warns and sets `soft_fallback` (release note, PR 1000). So `enosys` prints `lock_class` `UnixFileLock`, where 4.2.1 printed `SoftFileLock`. The property F12 protects is that `enosys` acquires without an error through filelock's own fallback, and that huggingface-hub's text-keyed branch is not reached. So: **A** if `enosys` has no error, `held_file` is true, no `hub_log` line holds `Falling back to SoftFileLock` and `hub_text_hits` is 0; `lock_class`, `warnings` and `after_file` are recorded verbatim and not judged. **B** if `enosys` has no error but `held_file` is not true, or a `hub_log` line holds `Falling back to SoftFileLock`, or `hub_text_hits` is not 0. **C** if `enosys` has an `error` (any exception). **B** or **C**: post the record on #2029 and **stop** before C2 for one Architect consult. **D**: C3's stop rules (one rerun for a runner-side failure; a second failure is a stop).

**The evidence comment** (one comment on #2029, posted before C2; record its id): V and the V0 table; C1's commit and numstat; W1, W2, F1's summary, W3's three lines, W4's last two lines, W6 "unchanged"; the scratch commit, both run URLs, the row script's sha256 as the log prints it, the `packages:` line, the `filelock python files` line, the three `row` lines, the outcome letter, the ML path run's `fetch:` and `check:` lines; and the branch's deletion (`git ls-remote` printed nothing).

## 6. C2: the trackers (`PROGRESS.md`, `DECISIONS.md`, the ledger pair)

Fill `<date>` (the commit date), `<V>`, `<comment>` (section 5's comment id), `<rowrun>` and `<mlrun>` (the two run ids) and `<outcome>`; no other placeholder exists. The entries name `BF-1037`, `BF-1008` and issue numbers. In a body line those tokens are harmless, but a `DECISIONS.md` heading must not start with an `AD-` or `BF-` token: the ledger reads such a heading as that number's shipping record (`gen_ad_ledger.py:207-220`). A commit subject that starts with one counts as shipped too (`:331-335`, `:452`).

**P-T1** (`PROGRESS.md`; SEARCH is lines 1-3 at the base; if main moved, use the newest entry's first line and repeat it in REPLACE):

SEARCH:
```
# ProbOS Progress

**#1905 C4 batch 2 (2026-12-04), BF-1008 residual findings F16, F17 and F18 -- the cowork image's Chromium launches for the image's own user, lxml moves to 6.1.0, and the image's components are in the licence register.**
```
REPLACE:
```
# ProbOS Progress

**BF-1037 S4 (<date>), #2029 -- uv.lock moves filelock 4.2.1 -> <V> for Dependabot alerts 524 to 553 (25 low, 5 medium); a lock-only slice; #2029 stays open for tar and dompurify.**
- **The change.** `uv lock --upgrade-package filelock==<V>` with uv 0.10.9: three lines of the one filelock entry (version, sdist, wheel). <V> is the lowest release outside every open filelock alert's range (alert list at build time). No floor: `pyproject.toml` does not name filelock; huggingface-hub and torch are its dependants in the lock.
- **Evidence** (#2029 comment <comment>). On Windows, in a scratch venv synced from the new lock with HF_HOME and TORCH_HOME in a scratch directory: `ml_path_check.py fetch` into an empty cache (the download takes huggingface-hub's lock) and `check` (7 of 7 rows match the unchanged reference). On Linux, from a scratch branch never merged: the ML path workflow (run <mlrun>) and #1905's F12 row at <V> (run <rowrun>, outcome <outcome>).
- **Not claimed.** No alert counts as cleared until GitHub reports it after the merge. The vessel's `.venv` keeps filelock 4.2.1 until the Captain re-syncs it. Contract `prompts/bf-1037-s4-filelock.md`.

**#1905 C4 batch 2 (2026-12-04), BF-1008 residual findings F16, F17 and F18 -- the cowork image's Chromium launches for the image's own user, lxml moves to 6.1.0, and the image's components are in the licence register.**
```

**P-T2** (`DECISIONS.md`; SEARCH is lines 11-13 at the base, with the same rule if main moved):

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### #1905 C4 batch 2 -- BF-1008 residual findings F16, F17 and F18: the cowork image's Chromium path, lxml 6.1.0 and its register entries (2026-12-04, #1905)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### #2029 S4 -- BF-1037: filelock <V> in uv.lock, a lock-only slice (<date>, #2029)

- *Scope.* Three lines of `uv.lock`. Contract `prompts/bf-1037-s4-filelock.md`.
- *Version.* The lowest release outside every open filelock alert's range, as batch E of BF-1008 chose 4.2.1. Not the latest: nothing the alerts require. No floor, because filelock is transitive.
- *Compatibility.* huggingface-hub's `WeakFileLock` passes `mode=0o664` explicitly (`_fixes.py:90`), so it does not rely on filelock's default permissions. For an omitted mode, 4.3.0 still creates lock files as 0o666 filtered through the umask and default ACLs (`_core/_state.py:310-312`); it removes group and other write at creation only when its probe of the directory finds no `flock` or cannot tell (`_native/_unix.py:226-233`). `src/` does not import filelock. The F12 row ran again at <V> on Linux (outcome <outcome>, #2029 comment <comment>).
- *Reversal.* Revert the lock commit; nothing else depends on it.

### #1905 C4 batch 2 -- BF-1008 residual findings F16, F17 and F18: the cowork image's Chromium path, lxml 6.1.0 and its register entries (2026-12-04, #1905)
```

**Ledger pair** (same commit):
1. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`; stage `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` as written.
2. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check`: exit 0.
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`: green.
4. `git diff -- docs/development/open-ads-report.md`: only line-number shifts and the report's own provenance line (`open-ads-report.md:38`: the snapshot's captured_at, head and subject count, rendered by `gen_ad_ledger.py:598-603`); the `BF-1037` row (`open-ads-report.md:110` at the base) keeps its status text; the BF counts 12 and 649 are unchanged. It keeps it only because P-T2's heading starts with `#2029`: a `DECISIONS.md` heading that starts with `BF-1037` and has no status keyword is labelled `shipped` (`gen_ad_ledger.py:187-224`), and `classify` rule 3 (`:452`) then ranks BF-1037 shipped while #2029 is still open.

**Commits** (orchestrator; `git diff --cached --stat` before each, stop on an unexpected file with more than 200 deletions):
- **C1:** `uv.lock` only. `#2029 S4: uv.lock moves filelock 4.2.1 to <V> for alerts 524 to 553 (Refs #2029)`.
- **C2:** `PROGRESS.md`, `DECISIONS.md`, the ledger pair. `#2029 S4: the trackers and the ledger pair (Refs #2029)`.

## 7. Review, gate, PR and merge (orchestrator)

**Diff Reviewer, one round on C1 and C2.** Consumers: `uv sync --locked` in CI and in `ml-path.yml`, and the AD ledger test. Properties to verify:
1. Across the batch, the only file under the repository root that changes outside the trackers and the ledger pair is `uv.lock`, with numstat `3 3`.
2. The changed lines are the version, sdist and wheel lines of the one `name = "filelock"` entry, and each url, sha256 and size equals PyPI's JSON for <V>.
3. `git diff <base> HEAD -- pyproject.toml .github/ scripts/ tests/ src/` is empty.
4. Every claim in P-T1 and P-T2 traces to section 5's comment or to this contract's section 8; neither claims an alert as cleared.
5. `gen_ad_ledger.py --check` exits 0 on the committed tree, and the hunks add no `AD-` token.

**Gate.** Merge the base into the branch first. `& $G scripts/run_test_gate.py --label bf-1037-s4 --preflight-only` must exit 0 with its `probos import:` line inside the materialized tree. Then `& $G scripts/run_test_gate.py --label bf-1037-s4 --receipt logs/gates/bf-1037-s4.receipt.json` (worker count per **Gate workers**; `--select` only if **Selected gate status** reads in effect). It runs under `$S\venv` so the gate imports <V>. **Window:** start it only if the time left before 07:15Z on 2026-12-05 exceeds the last canonical receipt's duration plus 20 minutes; otherwise wait until the nightly (08:00Z) has run. A red that names filelock, huggingface_hub or a lock path is a stop for the Architect; any other red is triaged under **Gate workers**.

**PR.** `BF-1037 S4: uv.lock moves filelock to <V> (alerts 524 to 553)`; body: `Refs #2029`, the V0 table, section 3's numstat, the evidence comment's link, the receipt. Merge only when `CI` and the PR's own `ML path` run (triggered by `uv.lock`, `ml-path.yml:12-13`) are green and `scripts/nightly_status.py --check-merge` allows it.

## 8. Acceptance criteria

- [ ] Preconditions recorded; the base blobs match; uv 0.10.9.
- [ ] V0 recorded and V derived by the rule; C1 numstat `3 3`, only the filelock entry, values equal PyPI's.
- [ ] V1, W1 to W4, W6 and F1 meet their hard expectations; W6 shows no write to the real caches or the data directory.
- [ ] Section 5: both Linux runs recorded on #2029 before C2; ML path green; F12 outcome A; the scratch branch deleted.
- [ ] L1 to L3 green; the Diff Reviewer round leaves no unresolved Critical or High finding.
- [ ] One canonical receipt for the batch head; the PR's `CI` and `ML path` runs green.
- [ ] **After the merge:**
  - V0's command returns no row, and `gh api repos/seangalliher/ProbOS/dependabot/alerts/<n> --jq '.state'` reads `fixed` for 524 to 553. Any still open 24 hours after the merge: report on #2029 and re-consult the Architect. Dismiss nothing.
  - The next Dependabot security job for `uv` (`gh run list --event dynamic --limit 20 --json databaseId,displayTitle,conclusion,createdAt`) is recorded on #2029 with its conclusion. A job that still names filelock is a fact to record, not a merge failure.
  - The `ML path` and `CI` push runs on main for the merge commit are green; their URLs go on #2029 (one closing comment for S4; the issue stays open for S2 and S3).
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**What this does not change:** `pyproject.toml`; `.github/dependabot.yml` and every workflow; `scripts/ml_path_check.py` and `scripts/ml_path_reference.json`; every test; `src/`; the vessel's `.venv` and caches; S2 (tar) and S3 (dompurify); the four chromadb alerts (#1994).

**Tracking:** `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair. `docs/development/roadmap.md`: no row (its Bug Tracker has no BF-9xx or BF-10xx rows, parent contract section 15).

## 9. Verified Against Codebase (2026-12-04, worktree at `e569f745`)

```
git log --oneline -1                          -> e569f745 Merge pull request #2055 ...
git rev-parse HEAD:uv.lock HEAD:pyproject.toml HEAD:scripts/ml_path_reference.json
                                              -> 3d8b5976..., a2c97723..., eb28e403...
Read uv.lock:1029-1036                        -> [[package]] name = "filelock" / version = "4.2.1" / sdist .../filelock-4.2.1.tar.gz / wheel ...-py3-none-any.whl
Grep '^name = "(huggingface-hub|torch)"' uv.lock -A1 -> 1401-1402 huggingface-hub 1.13.0; 4256-4257 torch 2.13.0
Grep filelock (repo, prompts/ excluded)       -> uv.lock:1030,1033,1035,1405,4262; ml_path_reference.json:8 "filelock": "4.2.1";
                                                 ml_path_check.py:9,83,251; pidfile_guard.py:142 (comment); DECISIONS/PROGRESS prose
Grep '^version = 1|^revision|^requires-python' uv.lock -> 1 version = 1; 2 revision = 3; 3 requires-python = ">=3.12"
Read scripts/ml_path_check.py:247-332         -> lock_problem downloads config.json into a fresh cache and requires .locks; _fetch prints
                                                 "fetch: ok"; _check prints "reference made with:" from generated_with and "check: N of M rows ok"
Read scripts/ml_path_check.py:205-217         -> load_models: get_embedding_function(), IdentityResolver._load_models()
Grep 'add_argument' scripts/ml_path_check.py  -> 366 --cache-root; 368 --out; 369 --reference
Read scripts/ml_path_reference.json:1-17,1177-2012 -> generated_with.packages filelock 4.2.1; rows embedding:0-2, face:onet, face:pnet, face:resnet, face:rnet (7)
Read .github/workflows/ml-path.yml            -> 10-23 pull_request/push on [main] with paths uv.lock etc.; 26 workflow_dispatch;
                                                 41-42 HF_HOME/TORCH_HOME; 54 version "0.10.9"; 62 uv sync --locked; 74 fetch --cache-root; 79-80 HF_HUB_OFFLINE check
Grep 'uv sync|branches' .github/workflows/ci.yml -> 5,7 branches [main]; 68 uv sync --locked --group dev --extra discovery --extra browser
Grep 0.10.9 tests/test_bf1008_c2_ci_workflows.py -> 34 UV_PIN = "0.10.9"
Grep tests/test_bf1008_* 'uv.lock|filelock'   -> c2_ml_path.py:25 PATHS; dependabot_config.py:27,168-188 (chromadb only); no filelock
Grep pyproject.toml '^\['                     -> extras dev, discord, slack, copilot, browser, discovery, crew-tools; [dependency-groups] dev
Grep scripts/run_test_gate.py --preflight-only -> 2753; nightly_status.py --check-merge -> 18, 787
Read PROGRESS.md:1-3, DECISIONS.md:11-13     -> P-T1 and P-T2 SEARCH text
Grep BF-1037 open-ads-report.md               -> 110 | `BF-1037` | — | mentioned by an authority, no code and no closure |
Read DECISIONS.md:315-333                     -> batch E: D1 filelock, "lowest release outside the ranges", no floor; WeakFileLock mode=0o664
Read prompts/bf-1008-c3-...md:1371-1564       -> F12-R1 commands, workflow, script, outcome table, record (run 46950236267, outcome A)
gh issue view 2029                            -> OPEN; S4 paragraph; alerts 524 to 553, ranges and patched versions as section 1
```

External, read 2026-12-04 (WebFetch):
```
pypi.org/pypi/filelock/4.3.0/json            -> wheel .../68/66/870b.../filelock-4.3.0-py3-none-any.whl sha256 f933f39f...b979 size 244553 2026-11-22T02:15:01.667618Z;
                                                sdist .../6c/bf/a895.../filelock-4.3.0.tar.gz sha256 14340731...b6f1 size 742199 2026-11-22T02:15:03.187174Z;
                                                requires_python >=3.11; license_expression MIT; yanked false
pypi.org/pypi/filelock/json (info)            -> latest 4.3.3, requires_python >=3.11, requires_dist null
github.com/tox-dev/filelock/releases/tag/4.3.0 -> 22 Nov; sections Features, Bug fixes (~66), Documentation, Security (8), Performance; no "Breaking" section.
   Quoted: "If native locking works there, new lock files exclude group and other writes by default." "Set `mode=0o660` for group sharing."
           "On Windows, `SoftFileLock` treats a symlink as an occupied marker and leaves its target untouched"
           "Unix locks can use the soft fallback when the directory denies the temporary probe and atomic exchange is unavailable."
           "On Windows, `FileLock` treats a pending oplock break as contention until the acquire deadline." "`acquire(blocking=False)` raises `Timeout` immediately."
github.com/tox-dev/filelock/releases          -> 4.3.3 (04 Dec): "On Unix, when creating the lock file is denied, `FileLock` no longer follows a symlink at the lock path";
                                                4.3.1, 4.3.2 (blobfuse2 EIO fix); 4.2.12: PermissionError for another account's file under a sticky parent
docs.astral.sh/uv/concepts/projects/sync      -> "`uv lock --upgrade-package <package>==<version>`"; other packages: not stated for the == form
```

**Not verified:**
- The 4.3.0 wheel's file list (inspector.pypi.io did not render). Row W2 checks it on the installed wheel.
- Whether 4.3.0 declares dependencies (`requires_dist` was read for 4.3.3 only, null). Section 3's numstat stop catches a new `dependencies` block.
- The live alert list (the bridge allows no `gh api`). Row V0 reads it.
- Whether an advisory now covers 4.3.0 (for example for 4.3.3's symlink fix). V's rule handles it.
- That `uv lock --upgrade-package filelock==4.3.0` moves nothing else (uv's docs are silent on the `==` form). Section 3's stop handles it.

## 10. Absence Verified (2026-12-04)

```
CLAIM: pyproject.toml, src/ (code), tests/ and the workflows do not name filelock
RUN:   Grep 'filelock' over the worktree, prompts/ excluded (ripgrep honours .gitignore, so .venv is excluded)
FOUND: uv.lock (5 lines), scripts/ml_path_reference.json:8, scripts/ml_path_check.py:9,83,251, src/probos/pidfile_guard.py:142 (a comment), DECISIONS.md, PROGRESS.md
HOLDS: yes; no pyproject, test or workflow hit, and the one src hit is a comment

CLAIM: `check` does not compare package versions with the reference, so the unchanged reference is correct
RUN:   Read scripts/ml_path_check.py:296-332; Grep 'generated_with' scripts/ml_path_check.py
FOUND: generated_with is read at :316 and only printed (:317-320); rows are compared at :310
HOLDS: yes

CLAIM: uv.lock holds one filelock entry
RUN:   Grep '^name = "filelock"' uv.lock
FOUND: 1030 only
HOLDS: yes

CLAIM: a tracker entry that names BF-1037 does not change the ledger
RUN:   the Builder's L1 to L4 with P-T2's first heading (`### BF-1037 S4 -- filelock ...`); Read scripts/gen_ad_ledger.py:187-224, :282-335, :444-455
FOUND: the DECISIONS heading flips BF-1037 to shipped (heading probe :210, no status -> "shipped" :217-220, rule 3 :452; open-ads-report.md lines 49, 53 and 150 moved: BF allocated-open 12 -> 11, shipped 649 -> 650). The PROGRESS bold line `**BF-1037 S4 (<date>), #2029 -- ...**` yields only "mentioned", as S1's line does. A commit subject that starts with BF-1037 would also count as shipped on the next write (:331-335); C1 was committed as `#2029 S4: ...` (b11aaa78)
HOLDS: no for the first heading; yes for the amended heading `### #2029 S4 -- BF-1037: ...` and the `#2029 S4:` commit subjects, by the rule at :210 (the orchestrator re-runs L1 to L4 after this amendment; not yet run)

CLAIM: 4.3.0 changed the default mode of every new lock file (no group or other write)
RUN:   Read in the 4.3.0 wheel filelock/_core/_lock.py:105, :375-380; _core/_state.py:310-312; _native/_unix.py:176-179, :226-233 (_probed_create_mode), :314 (_apply_explicit_mode); huggingface_hub/utils/_fixes.py:90
FOUND: no; an omitted mode still opens with 0o666 through the umask and default ACLs (_open_mode, _state.py:310-312; 0o664 under umask 002); only the no-flock or unknown-probe case (`missing is not False`) strips group and other write at creation; an explicit mode is applied by os.fchmod after the native lock (:314); huggingface-hub passes mode=0o664
HOLDS: no (the first text of P-T2 and of section 11 said it)
```

## 11. Prior Art and Blind Spots

A dependency bump, not a design AD: the external review was the release notes, PyPI and uv's docs (section 9). `docs/research/reference-projects.md` was not examined, because no design is in question.

Record on #2029 or in the trackers; file nothing:
- **4.3.0's lock-file mode.** The default is unchanged: an omitted mode creates the file as 0o666 through the umask and default ACLs (`_core/_state.py:310-312`); group and other write are removed at creation only when the directory probe finds no `flock` or cannot tell (`_native/_unix.py:226-233`). huggingface-hub passes `mode=0o664` (`DECISIONS.md:318`) and ProbOS does not call filelock, so nothing changes for the vessel. Recorded in P-T2.
- **4.3.0's soft-fallback rework.** The lock keeps its `UnixFileLock` type during the fallback (PR 1000). This is why the F12 row runs again and why its class, warning text and `after_file` are recorded, not judged (section 5).
- **4.3.3's Unix symlink fix (2026-12-04).** If an advisory follows, its alerts on `uv.lock` belong to #2029, and a later S4-style slice applies V's rule again. The Captain's host is Windows, and its caches' ACLs list only SYSTEM, Administrators and the one enabled local account (#2029's Reach, `icacls` 2026-12-05).
- **The vessel's `.venv`** keeps 4.2.1 until the Captain re-syncs. That is ordinary maintenance, not a decision, and is recorded in P-T1's "Not claimed".
- **Dependabot's grouped `uv` job** failed with `all_versions_ignored` (run 47451772716). It is already on #2029; the post-merge job is recorded (section 8).
