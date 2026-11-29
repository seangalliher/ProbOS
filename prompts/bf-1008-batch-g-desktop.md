# BF-1008 batch G (#1881): desktop/ gains a CI job; then npm's in-range audit updates, electron-vite 3.1.0, vite 6.4.4 and vitest 4.1.12, one major version per slice

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29, after the orchestrator's rehearsal: electron-builder 26.18.0 moves to batch H (its tree needs Node 22.12), D2's lock is placed by the orchestrator and checked by hash, and the extra-MAJOR rule uses the lock's own dependency ranges.
**Corrected by:** the orchestrator, 2026-11-29: section 3 filled from rehearsal g1; the descriptive placeholders written out; the diff script placed by the orchestrator, with its hash; the `package.json` citation, the section reference for the absence record, the python-tests line range, the sentence on the new job's npm cache, the scope of the npm 10 check, vitest 5.1.2's Node range and the holders of the remaining tar, glob and minimatch copies narrowed to what was measured; row W0 and the requirers evidence added; after review round 1 (one finding): the line citation of the BF-938 comment in the prescribed DECISIONS text, which named the base file's lines (`180-182`) and now names the lines after D1 inserts the new job (`213-215`).
**Status:** ready to build; section 3's values come from rehearsal g1 (2026-11-29T14:19Z, on `desktop/` at main `9ae5c29a`). **Owning issue:** #1881 (BF-1008), which stays open for batch H. No commit or PR ends it.
**Base:** main after batch E merges. E touches neither `desktop/` nor `.github/`. **Number:** BF-1008. No AD.
**Estimated tests:** 0 new, 0 changed. Validation:
- the lock oracle for four slices;
- the section 7 rows on the base and on every slice;
- the PR's `desktop-tests` run;
- one canonical gate.

**Line endings:** every file this batch edits is `i/lf w/crlf`. Hashes are sha256 of the LF form. New text is ASCII, apart from the em dash in P-T2's SEARCH and REPLACE.
**Scope:**
- one CI slice (D1) and four lock slices (D2 to D5), in that order;
- six commits, one review round, one canonical gate;
- `desktop/` and `ui-tests` are otherwise untouched, and `ui/` is not touched at all.

## 1. Problem

| Item | Evidence | Defect |
|---|---|---|
| No CI job installs, tests or builds `desktop/` | `ci.yml` jobs: `python-tests-shard`, `python-tests`, `ui-tests` (`:16,116,147`) | a broken desktop lock or test reaches main unseen |
| 104 alerts on `desktop/package-lock.json` (3 critical, 42 high, 49 medium, 10 low) | alert list | `package.json:22,23,26,27` ranges electron-builder `^24.13.3`, electron-vite `^2.2.0`, vite `^5.2.0` and vitest `^1.6.0` lock electron-builder 24.13.3, electron-vite 2.3.0, vite 5.4.21 and vitest 1.6.1 (with tinypool 0.8.4) |

## 2. Solution

- **D1:** a `desktop-tests` job (P-D1-1). It runs on ubuntu-latest with Node 22, the same runner and Node as `ui-tests`, and runs `npm ci --ignore-scripts`, `npm run test` and `npm run build`. Install scripts are skipped for three reasons:
  - the tests mock `electron` and `get-windows` (`notifications.test.ts:9`, `osActivityWatcher.test.ts:24`);
  - no module the tests reach imports electron unmocked (section 15);
  - an install-script download from a GitHub release once stopped `ui-tests` (BF-938, `ci.yml:180-182` at the base, `ci.yml:213-215` after D1).
- **D2:** npm's audit update in lock-only mode, run once in the rehearsal; the orchestrator places its lock and the Builder checks it by hash (6.2). In-range updates only; `package.json` is unchanged.
- **D3:** electron-vite `^3.1.0`. Its vite range `^4||^5||^6` admits both 5 and 6.
- **D4:** vite `^6.4.4`. It needs D3.
- **D5:** vitest `^4.1.12`. It needs D4 (peer vite `^6||^7||^8`). 4.x has no tinypool; 3.2.6 keeps `tinypool ^1.1.1`, inside the critical ranges.
- **Batch H**, not this batch: electron, get-windows 10, electron-builder 26.18.0 and the Node 22.12 floor. Eight packages under electron-builder 26.18.0 declare Node ranges that exclude Node 20.0, two of them all of Node 20 (rehearsal lock engines), so it moves with the floor.

Heavier designs I rejected:
- **vitest 3.2.6:** it leaves the 2 tinypool criticals open.
- **vitest 5.1.2:** it requires Node `^22.12.0 || ^24.0.0 || >=26.0.0`, which would raise the floor in G.
- **electron-vite 4 to 6:**
  - 4.0.0 raises Node to 20.19/22.12;
  - 5.0.0 deprecates `externalizeDepsPlugin` (`electron.vite.config.ts:6,15`);
  - 6.0.0 brings vite 8 and rolldown.
- **One slice for electron-vite and vite:** two majors in one commit, when 3.1.0 accepts vite 5.
- **A separate PR and gate for D1:** pushing before the gate is not allowed. The local rows prove the base, and the PR run proves Linux.
- **`ELECTRON_SKIP_BINARY_DOWNLOAD` only:** get-windows' Linux install (a release download, then a node-gyp build) would still run.
- **A test that pins the job's steps:** it would pin shipped text as the contract.
- **electron-builder 26.18.0 in G:** `npm install` on the documented Node 20 would warn, or fail under `engine-strict`; it clears two high alerts in a tool no script runs.

## 3. The lock oracle (node v24.14.0, npm 11.9.0; LF sha256)

| Input | Value |
|---|---|
| `--before` | `2026-11-29T00:00:00Z`: an ISO UTC time after every target's publish time (`npm view PKG time`) and before the rehearsal |
| `package.json` before / after D2 | `e23d77bee4e028644488a6e8988d563faecb37ed0e270d8fd055743743eb9512` (D2 leaves it unchanged) |
| `package-lock.json` before D2 | `6155e8b3a86d418fcb7bd7d27956a5ecd8dd2bd8a75d476249c22d6ecc315618` |
| after D2 | `dc9bee40c7311066815a1407bf612dcde274839beb15bf7fd424f98c9c21cf5c` |
| after D3 | `2abea63b87ff287caa1054458f6a9fc637c0fa53a13a112707745bdbf1d3fd8e` / `88954382537212460d9807ceb1e328b8ce26ad93fe41398a215217e394d37430` |
| after D4 | `1dfc0231dffab7760910262313bcf54405f988a4149335c7c2e2417362cae3a8` / `eaed756832658aa5f16abad750201af906872fb4eabdf6632bafb5853abbad80` |
| after D5 | `22eb58cbe9f2a3c4fabba4a239eae497c1b5f5c22e6237d4c5c3433d191a994a` / `72709e0f3e29c1eea3679c4e0015dae2c70c7d579d52c2c7655872f896e9cdb2` |
| `npm_lockdiff.py` (6.2) | `0d82f4e682854af5c9512bc812e7f64e69b8814e01a216bbd86f2e6617484f3b` (LF, one final newline) |
| diff-script output, D2 to D5 | D2 `5f9a5cd2b14ae2a21b69846b743b557150b7446c90a5ffa4c94c80d90072db06`, D3 `66f6b9d0a321f32af777db5cfd82b92ff1daa0c21e5f61a36fd7c8a52c11cdca`, D4 `35356594a3e7d69f9b842b7eb4f85d01a332bfa5756bd620bfbe0c3edae22545`, D5 `84d51dd62be98445dd5f9b3d5551f361099ae0ddf67f4ecc9fc94866e72c13dc` (sha256 of its stdout as LF text with one final newline: 6.2, step 3) |
| allowed MAJOR lines, D3 to D5 | the rehearsal's MAJOR lines, pasted verbatim below the table |
| CI npm | `10.9.9`: the `npm` field of the newest `v22` entry in `https://nodejs.org/dist/index.json` (v22.23.5, 2026-11-11) |
| base test count | `85` (vitest's `Tests 85 passed`; `Test Files 10 passed (10)`; row W1 on the base) |

**MAJOR lines of rehearsal g1** (the diff script's lines; D2 has none):

D3 (1 line):
```
changed  node_modules/electron-vite 2.3.0 -> 3.1.0  MAJOR
```

D4 (25 lines):
```
changed  node_modules/@esbuild/aix-ppc64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/android-arm 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/android-arm64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/android-x64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/darwin-arm64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/darwin-x64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/freebsd-arm64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/freebsd-x64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-arm 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-arm64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-ia32 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-loong64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-mips64el 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-ppc64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-riscv64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-s390x 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/linux-x64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/netbsd-x64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/openbsd-x64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/sunos-x64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/win32-arm64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/win32-ia32 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/@esbuild/win32-x64 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/esbuild 0.21.5 -> 0.25.12  MAJOR
changed  node_modules/vite 5.4.21 -> 6.4.4  MAJOR
```

D5 (10 lines):
```
changed  node_modules/@vitest/expect 1.6.1 -> 4.1.12  MAJOR
changed  node_modules/@vitest/runner 1.6.1 -> 4.1.12  MAJOR
changed  node_modules/@vitest/snapshot 1.6.1 -> 4.1.12  MAJOR
changed  node_modules/@vitest/spy 1.6.1 -> 4.1.12  MAJOR
changed  node_modules/@vitest/utils 1.6.1 -> 4.1.12  MAJOR
changed  node_modules/assertion-error 1.1.0 -> 2.0.1  MAJOR
changed  node_modules/chai 4.5.0 -> 6.3.0  MAJOR
changed  node_modules/pathe 1.1.2 -> 2.0.3  MAJOR
changed  node_modules/std-env 3.10.0 -> 4.3.0  MAJOR
changed  node_modules/vitest 1.6.1 -> 4.1.12  MAJOR
```

**Each value comes from the orchestrator's rehearsal (g1)** in a fresh copy of `desktop/` with no `node_modules`, using 6.2's commands; D2 was run once and its lock is placed for the Builder. The orchestrator keeps the rehearsal's files and posts their summary in the PR.

**The rehearsal must also show:**
- D2: `MAJOR moves 0` and root equal True.
- D3 to D5: the named package's MAJOR line. Any other MAJOR line is allowed only if a package that moved in the same slice declares, in the after lock, a range that accepts the new version and excludes the old one (`lock_requirers.js`, the orchestrator's tool; its output for D3 to D5 is pasted into the PR). Any other major is a re-slice stop for the Architect.
- In L5: for every locked esbuild and rollup version, the `@esbuild/linux-x64`, `@esbuild/win32-x64`, `@rollup/rollup-linux-x64-gnu` and `@rollup/rollup-win32-x64-msvc` entries at that version.

**The recount** (the orchestrator's alert-range tool) must match these counts, or the Architect re-rules before the build:

| Lock | Expected clear | Expected still open |
|---|---|---|
| L2 | 34 (0/19/14/1) | 70 |
| L3, L4 | 0 each | 70 |
| L5 | 12 (3/1/7/1): vitest 1, tinypool 2, vite 8, esbuild 1 | 58 (0/22/28/8): electron 44, tar 8, extract-zip 2, glob 1, minimatch 1, app-builder-lib 1, builder-util-runtime 1 |

Total cleared across D2 to D5: 46 (3/20/21/2); 58 stay open. Measured in rehearsal g1 with `npm_alert_clear.py`; its control, the unchanged base lock, leaves all 104 open.

**The Builder hard-stops if:**
- an angle-bracket placeholder other than `<build-date>` remains;
- any hash differs from this table. It does not commit and keeps its files. The orchestrator diffs the Builder's lock against the rehearsal lock (6.2's script), and the Architect rules. A Builder never accepts a differing lock.

## 4. Operation order and commits

Every commit body ends with `Refs #1881.` Stage explicit paths only; never `git add -A`.

1. **The orchestrator commits this contract.** Subject: `Build prompt for Dependabot security updates batch G (desktop/: CI job, electron-vite 3.1.0, vite 6.4.4, vitest 4.1.12)`. Path: `prompts/bf-1008-batch-g-desktop.md`.
2. **The Builder builds, in this order:**
   - the preconditions (6.2);
   - P-D1-1;
   - LOCK-D2 to LOCK-D5;
   - the Builder rows (section 7);
   - P-T1 and P-T2;
   - `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`, then the same command with `--check`.

   It stages:
   - `.github/workflows/ci.yml`;
   - `desktop/package.json`, `desktop/package-lock.json`;
   - `PROGRESS.md`, `DECISIONS.md`;
   - `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.

   It records `git write-tree` as `T_review`, keeps the `%TEMP%\bf1008g\after-DN.*` copies (N is 2 to 5), and stops without committing.
3. **One Diff Reviewer round** (section 9). After any repair, re-stage and record a new `T_review`.
4. **Commits, by the orchestrator.** Each is `git commit -m ... -- PATHS` (the slice's paths), then `git show --stat HEAD`. Stop on an unexpected file or more than 200 deletions.
   - **D1:** subject `CI: a desktop-tests job runs desktop/'s tests and build`. Path: `.github/workflows/ci.yml`.
   - **D2:** `desktop/package-lock.json` holds the placed lock (hash L2, section 3), then `git add` it. Subject: `Desktop lock: npm's in-range audit updates, no major version`.
   - **D3 and D4:** copy both `after-DN` files into place (hashes P3 and L3 for D3, P4 and L4 for D4; section 3), then `git add` both. Subjects:
     - D3: `Desktop: electron-vite 3.1.0, a major version alone`
     - D4: `Desktop: vite 6.4.4, a major version alone`
   - **D5:** restore both files from `T_review` (LF; hashes P5 and L5, section 3). Subject: `Desktop: vitest 4.1.12, a major version alone`.
   - **Trackers:** subject `Trackers: Dependabot security updates batch G`. The four tracker paths.
   - **Then:** `git rev-parse HEAD^{tree}` must equal `T_review`, and `git status --porcelain` must list none of the seven paths.
5. **The main session runs section 8.**
6. **The PR** (section 10).

**Banned in BF-1008 text** (trackers, subjects, PR body):
- the substrings fix, clos and resolv, in any case. Write the audit command as "npm's audit update in lock-only mode". Write "shutdown", never the c-word method name;
- the ledger words RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED and LANDED, in any case (`scripts/gen_ad_ledger.py:126-131`).

## 5. Builder: may and may not

- **May:**
  - apply P-D1-1, P-T1 and P-T2;
  - run 6.2's D3 to D5 commands, the hash command, the diff script and the section 7 Builder rows;
  - run the ledger generator, `git diff --check`, `git diff --stat` and `git write-tree`.
- **May not:**
  - run `npm ci`, `npm install` without `--package-lock-only`, `npm update`, `npm run`, `npx` or `npm exec`;
  - run `npm audit` or `npm audit fix`;
  - create `desktop/node_modules`;
  - edit `package.json` or the lock by hand;
  - touch `ui/`, `src/`, `tests/`, `.github/dependabot.yml`, or any `ci.yml` line outside P-D1-1;
  - take anything from #1885 or comment on it;
  - run the section 7 orchestrator rows or the gate;
  - commit or push;
  - add an AD or BF number.
- **Hard stop (report to the Architect):**
  - a SEARCH that does not match after normalising line endings;
  - a placeholder left (section 3);
  - a precondition other than 6.2's;
  - npm printing an `ERESOLVE`, `ERR!` or `warn` line other than a `deprecated` line in D3 to D5, or a D3 to D5 command exiting non-zero;
  - diff-script output whose sha256 is not section 3's;
  - a hash other than section 3's;
  - a Builder row red;
  - `gen_ad_ledger.py --check` failing.

## 6. Implementation

### 6.1 The CI job

**P-D1-1** (`.github/workflows/ci.yml`; unique: the only `--shard-count 3` line followed by `ui-tests:`)

SEARCH:
```
      - name: Verify every test ran exactly once across the shards
        run: python scripts/ci_shards.py verify --evidence-root "${{ runner.temp }}/ci-shard-evidence" --shard-count 3

  ui-tests:
    runs-on: ubuntu-latest
```
REPLACE:
```
      - name: Verify every test ran exactly once across the shards
        run: python scripts/ci_shards.py verify --evidence-root "${{ runner.temp }}/ci-shard-evidence" --shard-count 3

  # BF-1008 (#1881): the desktop tray host (desktop/, AD-759) had no CI job. This one installs its committed lock and
  # runs its vitest files and its electron-vite build. --ignore-scripts skips electron's binary download and
  # get-windows' native install: the tests mock both modules, the build does not load them, and an install script
  # that downloads from a GitHub release once stopped ui-tests (BF-938). python-tests does not wait for this job;
  # it checks the Python shards' evidence only.
  desktop-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 10

    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-node@v7
        with:
          node-version: '22'
          cache: 'npm'
          cache-dependency-path: desktop/package-lock.json

      - name: Show the Node and npm versions
        run: node --version && npm --version

      - name: Install dependencies
        working-directory: desktop
        run: npm ci --ignore-scripts

      - name: Run tests
        working-directory: desktop
        run: npm run test

      - name: Build
        working-directory: desktop
        run: npm run build

  ui-tests:
    runs-on: ubuntu-latest
```

### 6.2 The LOCK slices

**Diff script.** The orchestrator has placed it at `%TEMP%\bf1008g\npm_lockdiff.py` (sha256 in section 3: LF, one final newline). Check the hash and run it with `-I`; do not rewrite it. Its text:
```
import json, sys

def load(path):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return data, {key: entry.get("version") for key, entry in data["packages"].items() if key}

def major(version):
    parts = version.split("-")[0].split(".")
    if parts[0] != "0":
        return parts[0]
    return "0." + parts[1] if parts[1] != "0" else version

old_data, old = load(sys.argv[1])
new_data, new = load(sys.argv[2])
moves = 0
for key in sorted(set(old) | set(new)):
    a, b = old.get(key), new.get(key)
    if a == b:
        continue
    if a is None:
        print(f"added    {key} {b}")
    elif b is None:
        print(f"removed  {key} {a}")
    else:
        flag = major(a) != major(b)
        moves += flag
        print(f"changed  {key} {a} -> {b}" + ("  MAJOR" if flag else ""))
print(f"paths: {len(old)} -> {len(new)}; MAJOR moves {moves}; "
      f"lockfileVersion {old_data['lockfileVersion']} -> {new_data['lockfileVersion']}; "
      f"root equal: {old_data['packages'][''] == new_data['packages']['']}")
```

**Preconditions**, run in `desktop/`:
- `node --version` is `v24.14.0` and `npm --version` is `11.9.0`. Record `(Get-Command npm).Source`.
- `Get-ChildItem env:npm_config_*` shows nothing.
- `npm config get` gives:
  - `registry` = `https://registry.npmjs.org/`
  - `save-exact` = `false`
  - `legacy-peer-deps` = `false`
  - `strict-peer-deps` = `false`
  - `install-strategy` = `hoisted`
- `Test-Path node_modules` is False.
- The base hashes equal P0 and L0 (section 3).

**Flags**, written FLAGS below: `--package-lock-only --ignore-scripts --no-fund --before=2026-11-29T00:00:00Z --registry=https://registry.npmjs.org/`

**Each slice** (N is the slice number, 2 to 5):
1. Copy both files to `%TEMP%\bf1008g\before-DN.*`.
2. Run the slice's command (D2: place the lock, see its row).
3. Run `d:/ProbOS/.venv/Scripts/python.exe -I %TEMP%\bf1008g\npm_lockdiff.py %TEMP%\bf1008g\before-DN.package-lock.json package-lock.json`, and hash its output as the block below shows.
4. Hash both files (batch A's hash command).
5. Copy both to `%TEMP%\bf1008g\after-DN.*` (D2: only `package.json`; `after-D2.package-lock.json` is the placed lock).

| Slice | Command | `package.json` must change by | Diff output |
|---|---|---|---|
| LOCK-D2 | none: copy `%TEMP%\bf1008g\after-D2.package-lock.json`, placed by the orchestrator from rehearsal g1, over `package-lock.json` after checking that its hash is L2 | nothing (`git diff --quiet desktop/package.json`) | `MAJOR moves 0`, `root equal: True`, sha256 D2's (section 3) |
| LOCK-D3 | `npm install --save-dev --save-prefix=^ --no-audit electron-vite@3.1.0 FLAGS` | exactly `"electron-vite": "^2.2.0",` -> `"electron-vite": "^3.1.0",` | the one MAJOR line of section 3, sha256 D3's (section 3) |
| LOCK-D4 | `npm install --save-dev --save-prefix=^ --no-audit vite@6.4.4 FLAGS` | `"vite": "^5.2.0",` -> `"vite": "^6.4.4",` | the MAJOR lines of section 3 (D4), sha256 D4's |
| LOCK-D5 | `npm install --save-dev --save-prefix=^ --no-audit vitest@4.1.12 FLAGS` | `"vitest": "^1.6.0"` -> `"vitest": "^4.1.12"` | the MAJOR lines of section 3 (D5), sha256 D5's |

D2 is not re-run: npm's audit reads the registry's current advisories, and `before` limits only the versions installed (npm documentation). The rehearsal ran it once: exit 1, npm reporting the vulnerabilities left, with no `ERESOLVE`, `ERR!` or `warn` line (`npm-D2.txt`, kept by the orchestrator). The exit-code stop applies to D3 to D5 only.

- `git diff -U0` between each slice's before and after `package.json` must show exactly one changed line (none for D2), with every key and dependency order unchanged.
- Paste each slice's npm output, diff output and hashes into the build report verbatim.

The hash of a diff output (PowerShell; the method that wrote section 3's values):
```
$d = & d:/ProbOS/.venv/Scripts/python.exe -I $env:TEMP\bf1008g\npm_lockdiff.py $env:TEMP\bf1008g\before-DN.package-lock.json package-lock.json
$t = ($d -join "`n") + "`n"
$h = [System.Security.Cryptography.SHA256]::Create().ComputeHash([System.Text.Encoding]::UTF8.GetBytes($t))
-join ($h | ForEach-Object { $_.ToString('x2') })
```

### 6.3 Trackers

**P-T1** (`PROGRESS.md`). Insert above the newest entry at build time; on the expected base that is batch E's.
- If main has moved, use the newest entry's first line as the SEARCH's third line, and repeat it in REPLACE.
- Replace `<build-date>` with the UTC build date.
- The orchestrator has written out the abbreviations (the first 8 and last 4 hex characters of the lock hashes) and the counts.

SEARCH:
```
# ProbOS Progress

**BF-1008 batch E (2026-11-29), #1881 -- filelock 3.29.0 -> 4.2.1, a major version alone; torch 2.12.0 -> 2.13.0 (torchvision, triton and cuda-toolkit with it) with the core floor raised to `torch>=2.13.0`; then setuptools 81.0.0 -> 84.1.0, a major version alone; #1881 stays open for batches F to H.**
```
REPLACE:
```
# ProbOS Progress

**BF-1008 batch G (<build-date>), #1881 -- desktop/: a CI job for its tests and build, then four lock slices: npm's in-range audit updates, electron-vite 2.3.0 -> 3.1.0, vite 5.4.21 -> 6.4.4 and vitest 1.6.1 -> 4.1.12, each major version alone; #1881 stays open.**
- **D1, CI.** A `desktop-tests` job (ubuntu-latest, Node 22) runs `npm ci --ignore-scripts`, `npm run test` and `npm run build` in `desktop/`; before it, no CI job installed or tested `desktop/` (`ci.yml`). The tests mock `electron` and `get-windows` (`notifications.test.ts:9`, `osActivityWatcher.test.ts:24`), and the build passed without install scripts in the rehearsal.
- **D2, lock.** node v24.14.0, npm 11.9.0, npm's audit update in lock-only mode with the registry read as of 2026-11-29T00:00:00Z, run once in the rehearsal and taken by hash, as its advisory data is live. No major version moved and `package.json` is unchanged (diff script); lock sha256 (LF) `dc9bee40...cf5c`.
- **D3 to D5, one major each.** electron-vite 3.1.0 (`88954382...7430`), vite 6.4.4 (`eaed7568...ad80`) and vitest 4.1.12 (`72709e0f...cdb2`), each by `npm install --package-lock-only` at the exact version, written as a caret range. Each other major version that moved (24 in D4, 9 in D5) is required by a package that moved in the same slice, by a range that excludes the old version (the after lock's dependency ranges, listed in the PR). vitest 4 has no tinypool dependency (registry metadata); tinypool and vite-node leave the lock in D5 (diff script). electron-builder stays at 24.13.3 for batch H: eight packages under 26.18.0 declare Node ranges that exclude Node 20.0 (rehearsal lock engines).
- **Checks.** On Windows under Node v24.14.0, the base and every slice passed `npm ci --ignore-scripts`, `npm run test` (10 files, 85 tests, as on the base) and `npm run build`; `npm ci --ignore-scripts` also passed under npm 10.9.9 on the base and on the final lock (rehearsal). No Electron window was opened.
- **Expected effect, per the alert-range recount on each slice's lock.** D2 34 (0 critical, 19 high, 14 medium, 1 low) and D5 12 (3, 1, 7, 1); 46 (3, 20, 21, 2) in all should clear once main's lock changes, and 58 stay open for batch H. extract-zip has no patched release (alert list); no alert is dismissed. The orchestrator counts them after the merge. Contract `prompts/bf-1008-batch-g-desktop.md`.

**BF-1008 batch E (2026-11-29), #1881 -- filelock 3.29.0 -> 4.2.1, a major version alone; torch 2.12.0 -> 2.13.0 (torchvision, triton and cuda-toolkit with it) with the core floor raised to `torch>=2.13.0`; then setuptools 81.0.0 -> 84.1.0, a major version alone; #1881 stays open for batches F to H.**
```

**P-T2** (`DECISIONS.md`). Insert under the era heading, above the newest entry at build time, with the same rule for the third line.

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch E -- filelock 4.2.1, torch 2.13.0 and setuptools 84.1.0 in three lock slices (2026-11-29, #1881)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch G -- desktop/: a CI job, then electron-vite 3.1.0, vite 6.4.4 and vitest 4.1.12, one major version per slice (<build-date>, #1881)

- *Scope.* One new job in `.github/workflows/ci.yml`, three version ranges in `desktop/package.json`, and `desktop/package-lock.json` in four slices. Contract `prompts/bf-1008-batch-g-desktop.md`.
- *D1, the CI job.* No CI job installed or tested `desktop/` before this batch (`ci.yml`). `desktop-tests` uses the runner and Node version of `ui-tests` and its npm cache setup, keyed on `desktop/package-lock.json`, and runs `npm ci --ignore-scripts`, `npm run test` and `npm run build`. Install scripts are skipped: the tests mock `electron` and `get-windows` (`notifications.test.ts:9`, `osActivityWatcher.test.ts:24`), the build passed without them (rehearsal), and an install-script download from a GitHub release once stopped `ui-tests` (BF-938, `ci.yml:213-215`). `python-tests` does not wait for it, as that job checks the Python shards' evidence only (`ci.yml:116-145`). No test pins the job's steps; its run on each pull request is the evidence.
- *D2, in-range updates first.* npm's audit update in lock-only mode moved no major version and left `package.json` unchanged (diff script), so each later slice's diff shows only its own major. Every npm command passed `--before=2026-11-29T00:00:00Z`, which limits npm to versions published by then (npm documentation, `before`). npm's audit reads the registry's current advisories, which the `before` description does not cover, so D2 ran once in the rehearsal (npm exited 1, reporting the vulnerabilities left) and the build took its lock by hash; the Builder re-ran D3 to D5 and they matched.
- *D3 and D4, electron-vite before vite.* electron-vite 3.1.0 declares vite `^4 || ^5 || ^6` and Node `^18 || >=20` (registry metadata), so it moves alone and vite follows. Its 4.0.0 notes raise Node to 20.19 or 22.12, and 5.0.0 deprecates `externalizeDepsPlugin`, which `electron.vite.config.ts` uses (electron-vite changelog). vite 6.4.4 is the highest first patched version among the vite alerts (alert list).
- *D5, vitest 4.1.12 rather than 3.2.6.* vitest 3.2.6 requires `tinypool ^1.1.1` (registry metadata), below tinypool's first patched versions 2.1.1 and 2.1.2 (alert list), so its two critical alerts would stay open. vitest 4 has no tinypool dependency and requires vite 6 or newer (registry metadata; Vitest 4 migration guide, "Pool Rework"). vitest 5.1.2 requires Node `^22.12.0 || ^24.0.0 || >=26.0.0` (registry metadata). The 10 test files gave the base's test count (rehearsal).
- *electron-builder 26.18.0 goes to batch H.* In the rehearsal, eight packages under it declare Node ranges that exclude Node 20.0: `@electron/rebuild` 4.2.1 and `node-abi` 4.43.0 (`>=22.12.0`), five nested under `@electron/rebuild` (`^20.17.0 || >=22.9.0`), and `which` 5.0.0 under `app-builder-lib` (`^18.17.0 || >=20.5.0`) (registry engines in the lock). It moves with H's Node 22.12 floor; its two high alerts stay open until then, in a tool no `desktop/` script runs (`package.json:9-15`).
- *D7, Node.* Every package D2 to D5 adds or moves declares no engine range or one that admits Node 20.0.0 and 20.19.0 (registry engines in the lock, row W0), so the Node floor docs (`docs/getting-started/desktop.md:59`, `docs/getting-started/installation.md:11`, `docs/development/contributing.md:200`) keep "Node.js 20+". Node 20 was not run: the rehearsal used Node v24.14.0 and CI uses Node 22.
- *Left for batch H.* 58 stay open after D5 (alert-range recount): electron 30.5.1 (44) and extract-zip (2, no patched release); tar 6.2.1 (8; the lock's requirers are `@mapbox/node-pre-gyp`, `node-gyp`, `cacache` and app-builder-lib 24.13.3); glob 10.5.0 and minimatch 9.0.9 (1 each; copies under `cacache`, `config-file-ts` and `node-gyp`); and electron-builder 24.13.3's app-builder-lib and builder-util-runtime (1 each). None is dismissed.
- *Not claimed.* No alert counts as cleared until GitHub reports it after the merge. No Electron window was opened, electron-builder was not run, and macOS, Node 20 and a Linux install with scripts were not run.
- *Reversal.* Revert D5, D4 and D3 in that order (vitest 4 requires vite 6 or newer; electron-vite 2.3.0 declares vite `^4 || ^5`, registry metadata); D2 and D1 revert alone.

### BF-1008 batch E -- filelock 4.2.1, torch 2.13.0 and setuptools 84.1.0 in three lock slices (2026-11-29, #1881)
```

## 7. Checks

| Who | Row | Command | Pass | Kind |
|---|---|---|---|---|
| Builder | B1 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ci_shards.py tests/test_bf1008_dependabot_config.py -q -n 0` | green | hard |
| Builder | B2 | 6.2 for D2 to D5 | every hash and diff sha256 as in section 3 | hard |
| Builder | B3 | `gen_ad_ledger.py --check` | exit 0 | hard |
| Orchestrator | W0 | before the freeze: `node lock_engines.js before-D2.package-lock.json after-D5.package-lock.json --node 20.0.0,20.19.0` (the orchestrator's tool: the packages D2 to D5 add or move whose `engines.node` range excludes a listed Node version) | no package listed (rehearsal g1: 88 moved, 66 with a range, 0 excluding) | hard |
| Orchestrator | W1 | for the base and for each `after-DN` pair (N is 2 to 5), in a fresh scratch copy of `desktop/` under Node v24.14.0: `npm ci --ignore-scripts`, `npm run test`, `npm run build` | all exit 0; `Test Files 10 passed (10)`; `Tests 85 passed (85)` | hard |
| Orchestrator | W2 | after W1's build in each copy | `out/main/index.js`, `out/preload/index.js` and `out/renderer/index.html` exist; `out/preload/index.js` contains `require("electron")` and no line starting `import `; `out/main/index.js` contains the specifier `"get-windows"` in a dynamic import and no get-windows source | hard |
| Orchestrator | W3 | base and D5 copies: `npm exec --yes --package=npm@10.9.9 -- npm --version`, then `npm exec --yes --package=npm@10.9.9 -- npm ci --ignore-scripts` | prints `10.9.9`; exit 0; lock hash unchanged | hard |
| Orchestrator | W4 | base and D5 copies on Windows: `npm ci` (scripts on) | if the base passes, D5 passes (D2 may move get-windows' installer) | hard |
| Orchestrator | W5 | in WSL or a `node:22` container, if the host has one (this host has neither: record `no Linux host`): W1 for the base and D5; then `npm ci` with scripts | the W1 part is hard if it runs; the scripts part is report-only (for batch H) | see Pass |
| Orchestrator | W6 | D5 copy after W4: `npx electron --version`, and `node --input-type=module -e "const m = await import('get-windows'); console.log(typeof m.activeWindow)"` | records `v30.5.1` and `function` | report-only |
| Orchestrator | W7 | the recount on L2 to L5 | section 3's counts | hard |
| CI | W8 | the PR's `desktop-tests` run on the head | green; the log shows Node 22 and `10.9.9` | hard |

**Stop rules:**
- A W1, W2, W3, W4 or W5 red on a slice where the base is green, or a test count other than 85, is a hard stop for the Architect. Paste the failing output. Do not repair it by editing tests or config.
- If W1 fails on the base, the batch stops before the build.
- If W1's build fails only without install scripts, the Architect rules on D1's install command; do not change it on your own.
- A W8 red after W1 to W5 were green is a hard stop: do not merge.

## 8. The gate (main session only)

1. Merge the base into the candidate.
2. `python scripts/run_test_gate.py --label bf-1008-g --receipt logs/gates/bf-1008-g.receipt.json`, under the orchestrator's scratch interpreter. Do not pass `--workers`.
3. A red in `tests/test_ci_shards.py` is a hard stop for the Architect. Any other red is triaged under the Gate workers order.

## 9. Review (one round, `git diff --cached`, after the Builder stops)

The Copilot Diff Reviewer (`gpt-6.1-sol`), briefed with these properties:
1. **The index holds exactly the seven section 4 paths.**
2. **`ci.yml` changes only by P-D1-1.**
   - The new job is valid YAML at the same indent as `ui-tests`.
   - `ui-tests`, `python-tests` and the shard job are byte-equal to the base.
   - The job uses `--ignore-scripts`, `node-version: '22'`, and `cache-dependency-path: desktop/package-lock.json`.
3. **`desktop/package.json`** differs from the base in exactly three lines: electron-vite `^3.1.0`, vite `^6.4.4` and vitest `^4.1.12`.
4. **The lock:**
   - hash L5 (section 3);
   - the intermediate hashes match section 3;
   - lockfileVersion stays 3;
   - every MAJOR line is in section 3's lists;
   - the platform entries listed in section 3 are present.
5. **Consumers that must accept the change:**
   - `electron.vite.config.ts` (`externalizeDepsPlugin`, the CommonJS preload at `:20-26`) under electron-vite 3.1.0 and vite 6.4.4;
   - `vitest.config.ts` and the 10 test files under vitest 4.1.12;
   - `npm ci` under npm 10 in CI.

   Check each against W1 to W3 and the DECISIONS lines.
6. **Trackers:**
   - ASCII, apart from the era heading;
   - the counts and hashes match section 3;
   - each sentence names its source and claims no more than it shows;
   - no banned substring or ledger word (section 4);
   - `gen_ad_ledger.py --check` passes.

**Stop rule.**
- A lock finding is either "differs from section 3", which is a hard stop for the Architect rather than a repair, or it is out of scope.
- A finding that names a call broken by a moved package, with release-note or run evidence, is a hard stop for the Architect.
- Tracker text that claims more than was verified is a tracker repair, with a delta review of that text only.
- Requests for a typecheck step, an `npm audit` step, an `engines` field or a Node floor change go to batch H or the follow-up note.
- Convergence and the round-three brake apply unchanged. One round is expected.

## 10. PR body (one PR; #1881 stays open)

- `Refs #1881` (never a keyword that ends the issue). BF-1008 batch G. #1885 and the other `/desktop` bot PRs are not merged; the orchestrator compares their update lists with main after this merge.
- Base and head SHAs; `node --version`, `npm --version` and npm's path; `2026-11-29T00:00:00Z`.
- Hashes: the two base files, every `after-DN` file, and `T_review` equal to `HEAD^{tree}`.
- For each LOCK slice: the command, npm's output, the diff-script output, and for every MAJOR line that is not the named package, the requirers line (`lock_requirers.js`). D2: the rehearsal's command, exit code and output.
- W1 to W7 output: test totals per slice, the W2 file checks, the W3 npm version, W4, W5 (or "no Linux host"), W6 as report-only, and the recount table.
- The `desktop-tests` run URL and its Node and npm lines.
- The gate: command, receipt path and totals (passed, failed, skipped, workers, `workers_lost`) at the head SHA.
- The review: rounds, findings with severity and reach, and `Size findings: N`.
- Expected alerts cleared: 46 (3 critical, 20 high, 21 medium, 2 low), per the recount; GitHub's count after the merge is the evidence.
- **Captain action after the merge:** none is required for the vessel; `desktop/` is not part of it. To run the tray host from source: `git pull`, then `npm ci` in `desktop/`, then `npm run dev`. The launch smoke is batch H's.

## 11. What this does not change

- `ui/`, `ui-tests`, `.github/dependabot.yml`, and the repository's Dependabot, secret-scanning and push-protection settings.
- electron 30.5.1, electron-builder 24.13.3, get-windows 9.3.0, typescript, `@types/node`, `license-checker` and the `package.json` scripts.
- `desktop/src/`, `electron.vite.config.ts`, `vitest.config.ts`, `tests/`, and the Node floor docs (`docs/getting-started/desktop.md:59`, `docs/getting-started/installation.md:11`, `docs/development/contributing.md:200`).
- Branch protection: whether `desktop-tests` becomes a required check is the Captain's setting.

## 12. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2) and the regenerated ledger pair.
- `docs/development/roadmap.md`: no row (tracked as a GitHub issue, as in batches A to E).
- After the merge, the orchestrator posts a #1881 comment with the recount and GitHub's count. A follow-up note lists:
  - a `desktop/` typecheck step (`npm run build` runs no `tsc`);
  - W5's Linux result;
  - a required-check suggestion for the Captain.
  - batch H takes electron-builder 26.18.0 with the Node 22.12 floor, and with it the xmldom note: 26.18.0's plist 3.1.0 (3.1.1 before) requires `@xmldom/xmldom ^0.8.8`, so xmldom moves from 0.9.12 (after D2) to 0.8.15, a downward move that the diff script marks MAJOR because the 0.x minor changed; no xmldom alert is open at either version (rehearsal g1, alert-range recount).

## 13. Acceptance criteria

1. `ci.yml` differs from the base by P-D1-1 only.
2. `package.json` and the lock match section 3 at every slice, with no unnamed major version.
3. B1 to B3 are green.
4. W0, W1 to W4 and W7 pass; W5 passes or there is no Linux host; W6 is recorded.
5. W8 is green.
6. One review round, with findings handled under section 9.
7. One canonical gate, green, with its receipt.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (the Architect, 2026-11-29, worktree `D:\ProbOS-worktrees\bf1008d`, main after D `7ab5b295`; re-verified by the orchestrator at main `9ae5c29a`: the `ci.yml`, `package.json`, test, config and docs lines below)

```
.github/workflows/ci.yml 3-7 triggers; 16, 116, 147 jobs; 112-145 python-tests (needs shard only); 144-145 SEARCH anchor;
  147-195 ui-tests (setup-node@v7, '22', cache npm, :180-187 BF-938 ONNXRUNTIME_NODE_INSTALL_CUDA)
.github/workflows: ci.yml, docs.yml only. .github/dependabot.yml 31-39 npm /desktop, desktop-security group
tests/test_ci_shards.py 1521-1522 SHARD_JOB/SUMMARY_JOB; 1581-1597 shard checks; 1593 comment (ui-tests has no test)
desktop/package.json 9-15 scripts (build electron-vite build; test vitest run; package: build + echo); 17 get-windows ^9.2.0;
  21-27 electron ^30.0.0, electron-builder ^24.13.3, electron-vite ^2.2.0, vite ^5.2.0, vitest ^1.6.0
desktop/electron.vite.config.ts 1, 6, 15 externalizeDepsPlugin; 20-26 preload cjs; vitest.config.ts 5-7 node, include, globals
desktop/package-lock.json 854 @esbuild/linux-x64; 956 @esbuild/win32-x64; 1603 @rollup/rollup-linux-x64-gnu; 1701 win32-x64-msvc;
  3506-3523 electron 30.5.1 (hasInstallScript, extract-zip ^2.0.1); 4256-4280 get-windows 9.3.0 (hasInstallScript,
  optional @mapbox/node-pre-gyp ^1.0.11, node-gyp ^10.2.0); 7190 tinypool 0.8.4; 7434 vite 5.4.21; 7517 vitest 1.6.1
desktop/src/main/notifications.test.ts 9-29 vi.mock("electron") with a class; osActivityWatcher.test.ts 24 vi.mock("get-windows");
  osActivityWatcher.ts 92-93 import("get-windows"), activeWindow(); 10 test files
docs/getting-started/desktop.md 59 "Node.js 20+"; docs/development/contributing.md 200 Node.js 20+ for ui/ and desktop/
docs/getting-started/installation.md 11 "Node.js 20+ ... run the desktop host"
PROGRESS.md 3; DECISIONS.md 11 era heading; git ls-files --eol: all seven paths i/lf w/crlf
get-windows@9.3.0 package.json: install "node-pre-gyp install --fallback-to-build"; binding.gyp sources only for OS=='win'
electron@30.5.1 install.js: exits early on ELECTRON_SKIP_BINARY_DOWNLOAD
electron-vite CHANGELOG 3.0.0 vite 6; 4.0.0 node 20.19+/22.12+; 5.0.0 externalizeDepsPlugin deprecated
Vitest 4 migration guide: prerequisites Vite >=6, Node >=20; "Pool Rework" removes tinypool
Registry (orchestrator, 2026-11-29): electron-vite@3.1.0 peer vite ^4||^5||^6, engines ^18||>=20; electron-vite@2.3.0 peer vite ^4||^5; vitest@3.2.6 dependencies tinypool ^1.1.1;
  vitest@4.1.12 dependencies and peer vite ^6||^7||^8, no tinypool, engines ^20||^22||>=24; vitest@5.1.2 engines ^22.12||^24||>=26; vite@6.4.4 engines ^18||^20||>=22
Alert list (orchestrator, 2026-11-29): tinypool c2 first patched 2.1.1, 2.1.2; vitest c1 3.2.6; vite c0 h1 m6 l1 first patched 6.4.2, 6.4.3, 6.4.4; extract-zip h2 none; esbuild m1 0.25.0
```

## 15. Absence Verified (2026-11-29)

```
CLAIM: nothing in the repository runs electron-builder
RUN:   Grep 'electron-builder' (all files but package-lock.json); Glob desktop/{electron-builder*,builder*,*.yml,*.yaml,*.json5}
FOUND: desktop/package.json:22, a PROGRESS.md line, prompts/archive/ad-759-*.md:48; no config file
HOLDS: yes

CLAIM: no module the tests reach imports electron or get-windows unmocked
RUN:   Grep 'from "\./' in the 10 tested modules; Grep 'get-windows|from "electron"' desktop/src; Grep '^import' logger.ts
FOUND: electron only in notifications.ts (mocked), main/index.ts and preload/index.ts (no test imports either); get-windows dynamic only
HOLDS: yes

CLAIM: the desktop tests use none of the APIs the Vitest 4 guide changes
RUN:   Grep 'invocationCallOrder|getMockName|restoreAllMocks|}, { timeout|toMatchSnapshot' desktop/src
FOUND: none (three hits were application call arguments)
HOLDS: as read; W1's test count is the evidence

CLAIM: no project .npmrc or .nvmrc; no other workflow runs desktop/
RUN:   Glob {.npmrc,desktop/.npmrc,.nvmrc,desktop/.nvmrc}; Glob .github/workflows/*
FOUND: none; ci.yml and docs.yml
HOLDS: yes

CLAIM: every package D2 to D5 adds or moves declares no engine range or one that admits Node 20.0.0 and 20.19.0
RUN:   orchestrator, 2026-11-29: lock_engines.js before-D2 after-D5 (positive control: the same tool over D2 to D6 lists the eight packages under electron-builder 26.18.0)
FOUND: 88 moved, 66 with an engines.node range, 0 excluding a listed version
HOLDS: for the ranges in the lock (registry engines); Node 20 was not run
```

## 16. Prior Art and Blind Spots

- **Prior art:** this is dependency maintenance, so I limited the review to vendor sources: npm's `before` setting, the electron-vite changelog, the Vitest 4 migration guide, endoflife.date for Electron, and the package files of get-windows 9.3.0 and electron 30.5.1. I did not consult `docs/research/reference-projects.md`, which is for new capability work.
- **Blind spots covered:**
  - registry drift between the rehearsal and the build (`--before`, hashes);
  - a lock written on Windows without Linux platform packages (section 3's entry check, W5, W8);
  - npm 10 reading an npm 11 lock (W3, W8);
  - the CommonJS preload silently lost (W2);
  - get-windows bundled instead of kept external (W2);
  - a GitHub release download stopping CI (BF-938, `--ignore-scripts`);
  - vitest 3.2.6 looking sufficient while it keeps tinypool (D5).
  - a moved package's engine range excluding the documented Node floor (W0; electron-builder 26 goes to H);
  - audit advisory drift between rehearsal and build (D2 by hash).
- **Considered, and left to H or the follow-up note:**
  - a typecheck step;
  - an `npm audit` step;
  - electron-vite 3.1.0's build target for Electron 45 (an H check);
  - Node 22's end of support on 2027-04-30.
