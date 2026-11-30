# BF-1008 batch H (#1881): desktop/ declares Node 22.12 or newer and drops electron-builder, then get-windows 10.0.0 and electron 45.5.0, one major version per slice, then vite 6.4.6 in the lock

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Corrected by:** the orchestrator, 2026-11-29: section 3 filled from rehearsal h1 (every `<...>` in it except `<build-date>`); the diff script's placement and the diff-hash and file-hash commands written out in 6.2; the six-package W0 list, the npm output rule and the recount severities written from the rehearsal; the comment in P-H4-2 re-wrapped; the orchestrator's re-run of the electron-builder absence check added to section 15.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29: H5 added (vite 6.4.4 -> 6.4.6 in the lock, for alert 435, which opened after batch G merged); W7, W8 and a new W8b; the orchestrator applied the text.
**Corrected by:** the orchestrator, 2026-11-29, after review round 1 (two findings, both confirmed first-hand): (1) the commit step's stop at 200 deletions now exempts `desktop/package-lock.json`, whose H2, H3 and H4 slices delete 2,577, 1,484 and 710 lines by design (measured; the section 3 hashes pin the change); (2) the H4 compatibility record now names 42.0's macOS notifications entry, which applies to the host's `Notification` (`notifications.ts:30,40`), after the enumeration behind it was re-run twice, from the entries and from the host's imports (section 15). P-T1 and P-T2 carry the correction; no lock, manifest, doc or CI line changed.
**Status:** ready to build (H1 to H4 built; H5 added by the revision). **Owning issue:** #1881 (BF-1008), which stays open. No commit or PR ends it.
**Base:** main after batch G merges. `desktop/package.json` and `desktop/package-lock.json` must be at G's P5 and L5 (section 3), and `ci.yml:147-152` must be as in P-H4-2's SEARCH. Otherwise the Architect re-rules. **Number:** BF-1008. No AD.
**Estimated tests:** 0 new, 0 changed. Validation:
- the lock oracle (five slices);
- the section 7 rows;
- the PR's `desktop-tests` run;
- one canonical gate;
- the Captain's launch smoke before the merge (section 10).

**Line endings:** every file edited is `i/lf w/crlf`; hashes are sha256 of the LF form. New text is ASCII, apart from the era heading's em dash in P-T2. P-H1-4's SEARCH holds that file's existing em dash; its REPLACE drops it.
**Scope:** H1 to H5 in that order; nine commits (the contract, its H5 revision, its review-round-1 corrections, H1 to H5, the trackers); one review round; one gate. `ui/` and `.github/dependabot.yml` are not touched.

## 1. Problem

| Item | Evidence | Defect |
|---|---|---|
| 59 alerts open after G (0 critical, 22 high, 29 medium, 8 low) | alert list after `a787a618`; G contract section 3 | electron 30.5.1 (44), tar 6.2.1 (8), extract-zip 2.0.1 (2, no patched release), minimatch 9.0.9 (1), glob 10.5.0 (1), app-builder-lib 24.13.3 (1), builder-util-runtime 9.2.4 (1), vite 6.4.4 (1, alert 435) |
| Alert 435 | alert list (created 18:15:23Z, 13 s after G's merge); GHSA-8g5g-mxqh-grgj (advisory page) | vite `= 6.4.4`, medium, first patched 6.4.5: `server.fs.deny` bypassed with queries on a dev server exposed to the network. G's D4 installed exactly 6.4.4, although 6.4.5 (2026-10-21) and 6.4.6 (2026-11-09) preceded its `--before`; the old lock's vite 5.4.21 did not match, so it surfaced only after the merge |
| Requirers in L5 | lock | tar: @mapbox/node-pre-gyp 1.0.11, node-gyp 10.3.1 and cacache 18.0.4 (all under get-windows 9.3.0), plus app-builder-lib 24.13.3. glob 10.5.0 and minimatch 9.0.9: under cacache, node-gyp and config-file-ts. extract-zip: electron 30.5.1 only |
| Docs say Node.js 20+ for `desktop/` | `desktop.md:59`, `installation.md:11`, `contributing.md:200` | electron 45.5.0 declares `>= 22.12.0` and get-windows 10.0.0 `>=22` (registry) |

## 2. Solution

- **H1, the floor.** P-H1-1 adds `engines.node >=22.12.0`; `npm install --package-lock-only` writes it into the lock root. P-H1-2 to P-H1-4 update the docs.
- **H2, remove electron-builder.** Nothing runs it (section 15). Its newest releases keep the minimatch alert open:
  - GHSA-g3hv-75wg-m249 affects minimatch `>=7.0.0 <11.0.1` and is patched only in 11.0.1;
  - app-builder-lib 26.18.0 (`latest`) and 26.18.1 (`v26`) require `minimatch ^10.2.5` and pin `@electron/universal` 2.0.3, which requires `^9.0.3` (registry).

  AD-759b's installer adds a packager when it is built.
- **H3, get-windows `^10.0.0`.**
  - Node `>=22`, ESM; the host imports it dynamically (`osActivityWatcher.ts:92`).
  - `undefined` where 9.x returned `null`; `!result` at `:64` treats both as no window.
  - Its optional `node-gyp ^13.0.2` and `@mapbox/node-pre-gyp ^2.0.3` replace node-gyp 10 and node-pre-gyp 1, so tar 6.2.1, cacache 18 and the remaining glob 10.5.0 and minimatch 9.0.9 copies leave.
- **H4, electron `^45.5.0`.**
  - P-H4-1 adds `npx electron --version` to the run steps: Electron 42 and newer fetch their binary on first run (Electron breaking changes, 42.0), and electron-vite 3.1.0's `getElectronPath` throws without `path.txt`.
  - P-H4-2 updates the `desktop-tests` comment.
- **H5, vite 6.4.6 in the lock (alert 435).** GHSA-8g5g-mxqh-grgj affects vite `= 6.4.4`, which batch G's D4 installed; first patched 6.4.5. `npm update vite` moves the lock to 6.4.6, the newest 6.x before `--before` and the version `ui/` locks (`ui/package-lock.json:6457`); `package.json` keeps `^6.4.4`. It comes last so H1 to H4 keep their verified hashes.

Rejected designs:
- **electron 42.11.16 (#1912):** the same dependencies and engine as 45.5.0 (registry), and line 42 reached end of life on 2026-10-20 (endoflife.date).
- **electron 43 or 44:** the breaking changes for 43.0 to 45.0 name no API the host calls except the 45.0 preload change, which section 15 covers; 42.0's macOS notifications change (section 15) applies to every line from 42 on, so neither avoids it. Take the newest line.
- **electron-builder 26.18.0:** it clears 2 alerts and leaves minimatch open. It adds 27 paths, eight with Node ranges excluding Node 20.0 (rehearsal g1), for a tool nothing runs.
- **npm `overrides` forcing minimatch 11:** it overrides its requirers' declared ranges.
- **electron-vite 4 to 6:** not needed. 3.1.0 builds for majors above 35 with its Electron 35 targets, `node22.14` and `chrome134` (`lib-DyJQBCfr.mjs:137-194`), and 5.0.0 deprecates `externalizeDepsPlugin`.
- **`@types/node ^24`:** no alert, and no step type-checks. It moves with the typecheck follow-up.
- **A CI entry at Node 22.12.0, or `engine-strict`:** CI's `'22'` runs the newest 22.x, and W0 checks the ranges. Follow-up note.
- **`npm install vite@6.4.6` with `^6.4.6` (probe h5, variant A):** the same lock content, but it changes `package.json`, which section 11 leaves alone. The lock is what Dependabot and `npm ci` read, and `^6.4.4` resolves to 6.4.6 without a lock.
- **vite 6.4.5:** the lowest patched release. 6.4.6 declares the same dependencies, peers and engines (registry), is what `npm update` picks, and matches `ui/`.
- **H5 first, or a separate PR before H:** either changes L0 or every H lock hash, and a separate PR costs a second gate, to clear a medium, dev-server-only alert sooner while H waits for the Captain's smoke.
- **vite 7:** a major version the advisory does not need.

## 3. The lock oracle (node v24.14.0, npm 11.9.0; LF sha256)

| Input | Value |
|---|---|
| `--before` | `2026-11-29T00:00:00Z` (as G). The rehearsal confirms with `npm view electron time` and `npm view get-windows time` that 45.5.0 and 10.0.0 precede it |
| base P0 / L0 (G's P5 / L5) | `22eb58cbe9f2a3c4fabba4a239eae497c1b5f5c22e6237d4c5c3433d191a994a` / `72709e0f3e29c1eea3679c4e0015dae2c70c7d579d52c2c7655872f896e9cdb2` |
| after H1 | `b5858b8a93323c048b86ea066430d275514d3a91dc282509de9cbc8f3808169f` / `4f471941b9c0aed4b1da6ff9472b42dbcbd40e5754866e63cf188163768f4dca` |
| after H2 | `de456db5b13ec15e5188de35dc89d43b87f10c9d18a32333f3ff2f25e87f9142` / `add730d3cccda0f8667e81ec4dc4963b70ebac2c000163261e376754972931a5` |
| after H3 | `4ffc8884437763ceb6ee802ec36c9f84647c4a165f30fd8fb29c085468e55743` / `de345d57e4f2b23e42a580f19dd5cd72185e2ec620d22ec7ba2c796fd3bdddf2` |
| after H4 | `ad69e9345f80e4f3c6c1d9d9e4dc8a3242be15177eddc9856c4e479bb50b1129` / `d30360ab4427ab562e2e49d37d1ff8efd0e2aa328ca26123d4beaec5f0f668e1` |
| after H5 | `ad69e9345f80e4f3c6c1d9d9e4dc8a3242be15177eddc9856c4e479bb50b1129` (P5 equals P4) / `ec5527d10a0345781a260f476185c5e4a31105b7b19738735376b76ec24f8ca1` (probe h5, variant B) |
| `npm_lockdiff.py` | `0d82f4e682854af5c9512bc812e7f64e69b8814e01a216bbd86f2e6617484f3b` (G's text, placed at `%TEMP%\bf1008h\npm_lockdiff.py`) |
| diff-script output | H1 `e0b3bcbc8cb77a5e3a8b0eb719569fda7f86c5638378dd107eeb9a0d3e43409a`, H2 `92cafde652778b5c5a523700e69ff6ddd5e299ac287ccace18216c34dfdbcf5d`, H3 `2cf6b61be8a2496497565e569df62a263cd409e396bb0d0f5d894c153d2229a6`, H4 `02f3f821598e2ea2941cc87221b24d69703fe0490fccaca919c948a3a6776fe3`, H5 `2018c6dbad5a10bc00889168b24a90977268821aad21ccd162c502530363cff3` (sha256 of its stdout as LF text with one final newline: 6.2, step 3) |
| npm `warn` lines allowed, H1 to H5 | none: the rehearsal (H1 to H4) and probe h5 printed no `warn` line, and each slice's output was a blank line and one `up to date in ...` line |
| W0 list (excludes 22.12.0) | the six packages listed below this table; each is `"optional": true` in L4 |
| CI npm / base test count | `10.9.9` / `85` (10 files) |

**W0 list** (rehearsal h1: `node lock_engines.js before-H1.package-lock.json after-H4.package-lock.json --node 22.12.0`). All six are `"optional": true` in L4: `node-gyp` 13.1.0 is get-windows 10.0.0's optional dependency, and its subtree carries the rest.
```
node_modules/node-gyp 13.1.0 node ^22.22.2 || ^24.15.0 || >=26.0.0 excludes 22.12.0
node_modules/node-gyp/node_modules/abbrev 5.0.0 node ^22.22.2 || ^24.15.0 || >=26.0.0 excludes 22.12.0
node_modules/node-gyp/node_modules/nopt 10.0.1 node ^22.22.2 || ^24.15.0 || >=26.0.0 excludes 22.12.0
node_modules/proc-log 7.0.0 node ^22.22.2 || ^24.15.0 || >=26.0.0 excludes 22.12.0
node_modules/undici 8.14.0 node >=22.19.0 excludes 22.12.0
node_modules/which 7.0.0 node ^22.22.2 || ^24.15.0 || >=26.0.0 excludes 22.12.0
moved packages: 31; with an engines.node range: 29; excluding a listed Node version: 6; versions tested: 22.12.0
```
With `--node 24.14.0` the list is the same without `undici` (5 packages: this host's Node 24.14.0 is below `node-gyp` 13.1.0's `^24.15.0`).

MAJOR lines of rehearsal h1, pasted verbatim. H1 and H2 have none.

H3:
```
changed  node_modules/@mapbox/node-pre-gyp 1.0.11 -> 2.0.3  MAJOR
changed  node_modules/@mapbox/node-pre-gyp/node_modules/nopt 5.0.0 -> 8.1.0  MAJOR
changed  node_modules/agent-base 6.0.2 -> 7.1.4  MAJOR
changed  node_modules/chownr 2.0.0 -> 3.0.0  MAJOR
changed  node_modules/get-windows 9.3.0 -> 10.0.0  MAJOR
changed  node_modules/https-proxy-agent 5.0.1 -> 7.0.6  MAJOR
changed  node_modules/isexe 2.0.0 -> 4.0.0  MAJOR
changed  node_modules/minipass 5.0.0 -> 7.1.3  MAJOR
changed  node_modules/minizlib 2.1.2 -> 3.1.0  MAJOR
changed  node_modules/node-gyp 10.3.1 -> 13.1.0  MAJOR
changed  node_modules/node-gyp/node_modules/abbrev 2.0.0 -> 5.0.0  MAJOR
changed  node_modules/node-gyp/node_modules/nopt 7.2.1 -> 10.0.1  MAJOR
changed  node_modules/proc-log 4.2.0 -> 7.0.0  MAJOR
changed  node_modules/tar 6.2.1 -> 7.5.24  MAJOR
changed  node_modules/tar/node_modules/yallist 4.0.0 -> 5.0.0  MAJOR
changed  node_modules/which 2.0.2 -> 7.0.0  MAJOR
```
H4:
```
changed  node_modules/@electron/get 2.0.3 -> 5.1.0  MAJOR
changed  node_modules/electron 30.5.1 -> 45.5.0  MAJOR
```

**The rehearsal must also show:**
- **H1:** no package line; `paths: N -> N`; `MAJOR moves 0`; `root equal: False`. L1's root holds `"engines": {"node": ">=22.12.0"}`.
- **H2:** only `removed` lines; `MAJOR moves 0`. electron-builder, app-builder-lib, builder-util-runtime and config-file-ts are among them.
- **H3:** `get-windows 9.3.0 -> 10.0.0  MAJOR`. In L3 there is no tar 6.x, no cacache, no node-gyp 10.x and no @mapbox/node-pre-gyp 1.x; no glob path at `>=9.0.0 <=14.0.1`; and no minimatch path at `>=7.0.0 <11.0.1`.
- **H4:** `electron 30.5.1 -> 45.5.0  MAJOR`; `removed node_modules/extract-zip`; `@electron-internal/extract-zip` added.
- **H5 (probe h5):** exactly `changed  node_modules/vite 6.4.4 -> 6.4.6` and `paths: 234 -> 234; MAJOR moves 0; lockfileVersion 3 -> 3; root equal: True`. L5 has one vite path, at 6.4.6.
- **Explained MAJORs (H3, H4).** Any MAJOR line other than the named package needs `lock_requirers.js` to list at least one requirer marked `added` or `changed` in the same slice. That requirer's range in the after lock must accept the new version and exclude the old one, ending with `unexplained: 0`. Downward MAJORs follow the same rule and are listed separately in the PR. Anything else is a re-slice stop for the Architect.
- **Platform entries (G's rule).** In L4 and L5, for every locked esbuild and rollup version, the `@esbuild/linux-x64`, `@esbuild/win32-x64`, `@rollup/rollup-linux-x64-gnu` and `@rollup/rollup-win32-x64-msvc` entries.

**Recount** (`npm_alert_clear.py`, against the 59-alert list; its control is L0, which leaves all 59 open). A mismatch means the Architect re-rules before the build:

| Lock | Expected clear | Still open |
|---|---|---|
| L1 | 0 | 59 |
| L2 | 2 (0/2/0/0): app-builder-lib 1, builder-util-runtime 1 | 57 |
| L3 | 10 (0/6/4/0): tar 8, glob 1, minimatch 1 | 47 |
| L4 | 46 (0/14/24/8): electron 44, extract-zip 2 | 1 (alert 435, vite 6.4.4) |
| L5 | 1 (0/0/1/0): vite 1 | 0 |

0/2/0/0, 0/6/4/0, 0/14/24/8 and 0/0/1/0 add to 0/22/29/8. In all, 59 clear (0/22/29/8).

**The Builder hard-stops if:** a placeholder other than `<build-date>` remains, or any hash differs. It does not commit and keeps its files. The orchestrator diffs the two locks, and the Architect rules.

## 4. Operation order and commits

Every commit body ends with `Refs #1881.` Stage explicit paths only.

1. **The orchestrator commits this contract.** Subject: `Build prompt for Dependabot security updates batch H (desktop/: Node 22.12 floor, electron-builder removed, get-windows 10.0.0, electron 45.5.0)`.
   Then it commits the H5 revision. Subject: `Build prompt for Dependabot security updates batch H: H5, vite 6.4.6 in the desktop lock`.
   Then, after review round 1, it commits these corrections. Subject: `Build prompt for Dependabot security updates batch H: review round 1 corrections`.
2. **The Builder works in this order:**
   - the preconditions (6.2);
   - P-H1-1, then LOCK-H1;
   - P-H1-2 to P-H1-4; then it copies `docs/getting-started/desktop.md` to `%TEMP%\bf1008h\after-H1.desktop.md`;
   - LOCK-H2 to LOCK-H5;
   - P-H4-1, P-H4-2;
   - rows B1 to B3;
   - P-T1, P-T2;
   - `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`, then the same command with `--check`.

   It stages these ten paths:
   - `desktop/package.json`, `desktop/package-lock.json`;
   - `docs/getting-started/desktop.md`, `docs/getting-started/installation.md`, `docs/development/contributing.md`;
   - `.github/workflows/ci.yml`;
   - `PROGRESS.md`, `DECISIONS.md`;
   - `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.

   It records `git write-tree` as `T_review` and stops without committing. A Builder resuming after the H5 revision, with H1 to H4 built, runs LOCK-H5 on its staged L4, then P-T1, P-T2 and the two ledger commands again, re-stages the ten paths and records the new `T_review`.
3. **One review round** (section 9). After a repair, re-stage and record a new `T_review`.
4. **The orchestrator commits** each slice with `git commit -m ... -- PATHS`, then `git show --stat HEAD`. Stop on an unexpected file, or on more than 200 deletions in any file other than `desktop/package-lock.json`: H2, H3 and H4 remove packages, so the lock deletes 2,577, 1,484 and 710 lines there by design (`git diff --no-index --numstat` on the slice's before and after copies), and the section 3 hashes pin its change.
   - **H1:** copy `after-H1.*` (P1, L1) and `after-H1.desktop.md` into place. The other two docs come from `T_review`. Paths: the two desktop files and the three docs. Subject: `Desktop: declare Node 22.12 or newer, in package.json and the docs`.
   - **H2:** `after-H2.*` (P2, L2). Subject: `Desktop: remove electron-builder, which no script runs`.
   - **H3:** `after-H3.*` (P3, L3). Subject: `Desktop: get-windows 10.0.0, a major version alone`.
   - **H4:** copy `after-H4.*` (P4, L4) into place; restore `desktop.md` and `ci.yml` from `T_review`. Paths: the two desktop files, `desktop.md` and `ci.yml`. Subject: `Desktop: electron 45.5.0, a major version alone`.
   - **H5:** restore `desktop/package-lock.json` from `T_review` (L5; `package.json` is already P5, equal to P4). Paths: `desktop/package-lock.json`. Subject: `Desktop: vite 6.4.6 in the lock, inside the declared ^6.4.4 range`.
   - **Trackers:** the four tracker paths. Subject: `Trackers: Dependabot security updates batch H`.
   - **Then:** `HEAD^{tree}` must equal `T_review`, and `git status --porcelain` must list none of the ten paths.
5. **The gate** (section 8). Push and open the PR (section 10). The Captain's smoke comes before the merge.

**Banned in BF-1008 text** (trackers, subjects, PR body), as in G section 4:
- the substrings fix, clos and resolv, in any case. Never write `--save-prefix` or "suffix" there;
- the ledger words RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED and LANDED, in any case.

## 5. Builder: may and may not

As in G section 5, with these differences.
- **May:** apply the P-* pairs; run 6.2's five commands. LOCK-H5's `npm update vite --no-audit FLAGS` is the only `npm update` allowed; G section 5 bans it otherwise.
- **May not:**
  - run `npm ci`, `npm run`, `npx`, `npm exec`, `npm audit` or `npm pkg`;
  - create `desktop/node_modules`;
  - start Electron in any way;
  - touch `ui/`, `src/`, `tests/`, `.github/dependabot.yml`, or `ci.yml` outside P-H4-2.
- **Hard stops:** as in G, plus any npm output line other than the blank line, one `up to date in ...` line and a `deprecated` line.

## 6. Implementation

### 6.1 H1: the floor

**P-H1-1** (`desktop/package.json`)

SEARCH:
```
  "type": "module",
  "main": "out/main/index.js",
  "scripts": {
```
REPLACE:
```
  "type": "module",
  "main": "out/main/index.js",
  "engines": {
    "node": ">=22.12.0"
  },
  "scripts": {
```

**P-H1-2** (`docs/getting-started/desktop.md`)

SEARCH:
```
## Run from source

Prerequisites: Node.js 20+, npm.
```
REPLACE:
```
## Run from source

Prerequisites: Node.js 22.12 or newer (the `engines` field in `desktop/package.json`), npm.
```

**P-H1-3** (`docs/getting-started/installation.md`)

SEARCH:
```
- [uv](https://docs.astral.sh/uv/) (recommended) or pip
- Room for the dependencies: the core install includes PyTorch, ChromaDB and sentence-transformers
- Node.js 20+ to build the HXI web interface or run the desktop host (optional)
```
REPLACE:
```
- [uv](https://docs.astral.sh/uv/) (recommended) or pip
- Room for the dependencies: the core install includes PyTorch, ChromaDB and sentence-transformers
- Node.js 20+ to build the HXI web interface, or Node.js 22.12+ to run the desktop host (optional)
```

**P-H1-4** (`docs/development/contributing.md`)

SEARCH:
```
- **Node.js 20+** — for the HXI (`ui/`) and the desktop host (`desktop/`)

### Shell Setup
```
REPLACE:
```
- **Node.js 20+** for the HXI (`ui/`), and **Node.js 22.12+** for the desktop host (`desktop/`)

### Shell Setup
```

### 6.2 LOCK slices

**Preconditions**, in `desktop/` (G's 6.2 list):
- node `v24.14.0` and npm `11.9.0`, with npm's path recorded;
- no `npm_config_*` variables;
- `npm config get` gives `registry` = `https://registry.npmjs.org/`, `save-exact` = `false`, `legacy-peer-deps` = `false`, `strict-peer-deps` = `false` and `install-strategy` = `hoisted`;
- no `node_modules`;
- the base hashes equal P0 and L0;
- the diff script's hash is section 3's (run it with `-I`; do not rewrite it).

**FLAGS:** `--package-lock-only --ignore-scripts --no-fund --before=2026-11-29T00:00:00Z --registry=https://registry.npmjs.org/`

**Each slice** (N is 1 to 5):
1. Copy both files to `%TEMP%\bf1008h\before-HN.*`. For H1 this is before P-H1-1.
2. Run the slice's command.
3. Run `d:/ProbOS/.venv/Scripts/python.exe -I %TEMP%\bf1008h\npm_lockdiff.py %TEMP%\bf1008h\before-HN.package-lock.json package-lock.json` and hash its output with the first block below.
4. Hash both files with the second block below (the sha256 of the LF form).
5. Copy both to `%TEMP%\bf1008h\after-HN.*`.

| Slice | Command | `package.json` must change by | Diff |
|---|---|---|---|
| LOCK-H1 | P-H1-1, then `npm install --no-audit FLAGS` | P-H1-1 only | the summary line only (`MAJOR moves 0`, `root equal: False`), sha256 `e0b3bcbc8cb77a5e3a8b0eb719569fda7f86c5638378dd107eeb9a0d3e43409a` |
| LOCK-H2 | `npm uninstall --save-dev --no-audit electron-builder FLAGS` | exactly `    "electron-builder": "^24.13.3",` removed | 184 `removed` lines and the summary line (`MAJOR moves 0`), sha256 `92cafde652778b5c5a523700e69ff6ddd5e299ac287ccace18216c34dfdbcf5d` |
| LOCK-H3 | `npm install --save-prod --save-prefix=^ --no-audit get-windows@10.0.0 FLAGS` | `"get-windows": "^9.2.0"` -> `"get-windows": "^10.0.0"` | the 16 MAJOR lines of section 3 (H3), sha256 `2cf6b61be8a2496497565e569df62a263cd409e396bb0d0f5d894c153d2229a6` |
| LOCK-H4 | `npm install --save-dev --save-prefix=^ --no-audit electron@45.5.0 FLAGS` | `"electron": "^30.0.0",` -> `"electron": "^45.5.0",` | the 2 MAJOR lines of section 3 (H4), sha256 `02f3f821598e2ea2941cc87221b24d69703fe0490fccaca919c948a3a6776fe3` |
| LOCK-H5 | `npm update vite --no-audit FLAGS` | nothing: no changed line; P5 equals P4 (`ad69e9345f80e4f3c6c1d9d9e4dc8a3242be15177eddc9856c4e479bb50b1129`) | `changed  node_modules/vite 6.4.4 -> 6.4.6` and the summary line (`MAJOR moves 0`, `root equal: True`), sha256 `2018c6dbad5a10bc00889168b24a90977268821aad21ccd162c502530363cff3` |

Every command must exit 0. Paste each slice's npm output, diff output and hashes verbatim into the build report.

The hash of a diff output (PowerShell; the method that wrote section 3's values):
```
$d = & d:/ProbOS/.venv/Scripts/python.exe -I $env:TEMP\bf1008h\npm_lockdiff.py $env:TEMP\bf1008h\before-HN.package-lock.json package-lock.json
$t = ($d -join "`n") + "`n"
$h = [System.Security.Cryptography.SHA256]::Create().ComputeHash([System.Text.Encoding]::UTF8.GetBytes($t))
-join ($h | ForEach-Object { $_.ToString('x2') })
```
The hash of a file (PowerShell; `$path` is `package.json` or `package-lock.json`):
```
$s = [System.Text.Encoding]::UTF8.GetString([System.IO.File]::ReadAllBytes($path)) -replace "`r`n", "`n"
$h = [System.Security.Cryptography.SHA256]::Create().ComputeHash([System.Text.Encoding]::UTF8.GetBytes($s))
-join ($h | ForEach-Object { $_.ToString('x2') })
```

### 6.3 H4: run step and CI comment

**P-H4-1** (`docs/getting-started/desktop.md`)

SEARCH:
```
cd desktop
npm install
npm run dev
```
REPLACE:
```
cd desktop
npm install
npx electron --version  # Electron 42 and newer fetch their binary on first run, not during npm install
npm run dev
```

**P-H4-2** (`.github/workflows/ci.yml`)

SEARCH:
```
  # BF-1008 (#1881): the desktop tray host (desktop/, AD-759) had no CI job. This one installs its committed lock and
  # runs its vitest files and its electron-vite build. --ignore-scripts skips electron's binary download and
  # get-windows' native install: the tests mock both modules, the build does not load them, and an install script
  # that downloads from a GitHub release once stopped ui-tests (BF-938). python-tests does not wait for this job;
  # it checks the Python shards' evidence only.
  desktop-tests:
```
REPLACE:
```
  # BF-1008 (#1881): the desktop tray host (desktop/, AD-759) had no CI job. This one installs its committed lock and
  # runs its vitest files and its electron-vite build. --ignore-scripts skips get-windows' native install, and electron
  # 42 and newer fetch their binary only when first run, which this job never does. The tests mock both modules, the
  # build does not load them, and an install script that downloads from a GitHub release once stopped ui-tests
  # (BF-938). python-tests does not wait for this job; it checks the Python shards' evidence only.
  desktop-tests:
```

### 6.4 Trackers

**P-T1** (`PROGRESS.md`). Insert above the newest entry at build time; on the expected base that is batch G's. If main has moved, use the newest entry's first line as the SEARCH's third line and repeat it in REPLACE. The orchestrator has written out the abbreviations (the first 8 and last 4 hex characters of the lock hashes).

SEARCH:
```
# ProbOS Progress

**BF-1008 batch G (2026-11-29), #1881 -- desktop/: a CI job for its tests and build, then four lock slices: npm's in-range audit updates, electron-vite 2.3.0 -> 3.1.0, vite 5.4.21 -> 6.4.4 and vitest 1.6.1 -> 4.1.12, each major version alone; #1881 stays open.**
```
REPLACE:
```
# ProbOS Progress

**BF-1008 batch H (<build-date>), #1881 -- desktop/: Node 22.12 or newer declared, electron-builder removed, then get-windows 9.3.0 -> 10.0.0 and electron 30.5.1 -> 45.5.0, each major version alone, then vite 6.4.4 -> 6.4.6 in the lock; #1881 stays open.**
- **H1, Node floor.** `desktop/package.json` declares `engines.node` `>=22.12.0`, the range electron 45.5.0 declares; get-windows 10.0.0 declares `>=22` (registry metadata). The three Node lines in `docs/` say 22.12 or newer for `desktop/` and keep Node.js 20+ for `ui/`. No package moved (diff script); lock sha256 (LF) `4f471941...4dca`.
- **H2, electron-builder removed.** No script, config file or doc in the repository runs it (contract, section 15). app-builder-lib 26.18.0 and 26.18.1 require `minimatch ^10.2.5` and `@electron/universal` 2.0.3, which requires `minimatch ^9.0.3` (registry metadata), and GHSA-g3hv-75wg-m249 affects minimatch `>=7.0.0 <11.0.1` (advisory page), so 26.x would keep that alert open. Only removed paths (diff script); lock `add730d3...31a5`.
- **H3, get-windows 10.0.0.** It requires Node 22 and returns `undefined` where 9.x returned `null` (release notes); `mapActiveWindowToPayload` treats both as no window (`osActivityWatcher.ts:64`), and the host imports it dynamically (`osActivityWatcher.ts:92`). tar 6.2.1, node-gyp 10.3.1 and cacache 18.0.4 left the lock (diff script); lock `de345d57...ddf2`.
- **H4, electron 45.5.0, not 42.11.16 (#1912).** Both declare the same dependencies and Node range (registry metadata), and Electron 42 reached end of life on 2026-10-20 (endoflife.date). Electron 42 and newer fetch their binary on first run (Electron breaking changes, 42.0), so the run-from-source steps add `npx electron --version` and the `desktop-tests` comment says so. 42.0 also moved macOS notifications to an API that shows them only from a code-signed app; that applies to the host's `Notification` (`notifications.ts:30,40`) on macOS only, and no macOS check ran (DECISIONS). extract-zip left the lock (diff script); lock `d30360ab...68e1`.
- **H5, vite 6.4.6.** GHSA-8g5g-mxqh-grgj (`server.fs.deny` bypassed with queries, on a dev server exposed to the network) affects vite `= 6.4.4` and is patched from 6.4.5 (advisory page). `npm update vite` moved the lock to 6.4.6, the newest 6.x and the version `ui/` locks, and left `^6.4.4` in `desktop/package.json`; vite 6.4.4, 6.4.5 and 6.4.6 declare the same dependencies, peer dependencies and Node range (registry metadata). One changed path, no major (diff script); lock `ec5527d1...8ca1`.
- **Checks.** On Windows under Node v24.14.0 the base and every slice passed `npm ci --ignore-scripts`, `npm run test` (10 files, 85 tests) and `npm run build`; `npm ci --ignore-scripts` passed under npm 10.9.9 on the final lock, `npx electron --version` printed `v45.5.0`, and `npm audit --package-lock-only` reported no advisory on the final lock (orchestrator rows). No check started the tray host; the Captain's launch smoke on Windows comes before the merge and its result is on the pull request.
- **Expected effect, per the alert-range recount on each slice's lock.** H2 2, H3 10, H4 46 and H5 1: 59 (0 critical, 22 high, 29 medium, 8 low) should clear once main's lock changes, and the recount leaves none open; no alert is dismissed. After batch G merged, GitHub showed 59 open, the 58 its recount covered plus alert 435: GHSA-8g5g-mxqh-grgj affects only vite 6.4.4, the version G's vite slice installed, so it matched no lock until main's moved from vite 5.4.21 to 6.4.4 (alert list, advisory page). The orchestrator counts them after the merge. Contract `prompts/bf-1008-batch-h-desktop.md`.

**BF-1008 batch G (2026-11-29), #1881 -- desktop/: a CI job for its tests and build, then four lock slices: npm's in-range audit updates, electron-vite 2.3.0 -> 3.1.0, vite 5.4.21 -> 6.4.4 and vitest 1.6.1 -> 4.1.12, each major version alone; #1881 stays open.**
```

**P-T2** (`DECISIONS.md`). The same rule for the third line.

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch G -- desktop/: a CI job, then electron-vite 3.1.0, vite 6.4.4 and vitest 4.1.12, one major version per slice (2026-11-29, #1881)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch H -- desktop/: Node 22.12 or newer, electron-builder removed, then get-windows 10.0.0 and electron 45.5.0, one major version per slice, and vite 6.4.6 (<build-date>, #1881)

- *Scope.* `desktop/package.json` (an `engines` field, one removal, two ranges), `desktop/package-lock.json` in five slices, three Node lines in `docs/`, one run step in `docs/getting-started/desktop.md` and one comment in `.github/workflows/ci.yml`. Contract `prompts/bf-1008-batch-h-desktop.md`.
- *H1, the floor first.* electron 45.5.0 declares Node `>= 22.12.0` and get-windows 10.0.0 `>=22` (registry metadata), so the floor moves before either. The HXI's Node.js 20+ text is unchanged. `desktop-tests` uses `node-version: '22'`, the newest 22.x (setup-node). get-windows 10.0.0's optional `node-gyp` (`^13.0.2`; the rehearsal lock holds 13.1.0) declares `^22.22.2 || ^24.15.0 || >=26.0.0` (lock entry), which the floor does not cover; get-windows' install script runs it only when the prebuilt download fails (`node-pre-gyp install --fallback-to-build`).
- *H2, removal rather than 26.18.0.* No script, config file or doc runs electron-builder (contract, section 15); `package` runs `electron-vite build` and an echo (`desktop/package.json`). Its 26.x releases keep minimatch inside GHSA-g3hv-75wg-m249's range (registry metadata, advisory page), and 26.18.0 would add 27 lock paths, eight of them declaring Node ranges that exclude Node 20.0 (rehearsal g1). AD-759b's installer (`prompts/archive/ad-759-yeo-native-desktop-tray-app.md:48`) adds a packager when it is built.
- *H3, get-windows 10.0.0.* Its optional `node-gyp ^13.0.2` and `@mapbox/node-pre-gyp ^2.0.3` (registry metadata) replace the 9.x tree that held tar 6.2.1, cacache and the glob 10.5.0 and minimatch 9.0.9 copies (diff script, recount). It returns `undefined` for no window; the host's check at `osActivityWatcher.ts:64` accepts it.
- *H4, electron 45.5.0 rather than 42.11.16, 43 or 44.* 42 reached end of life on 2026-10-20 and 45 is the newest supported line (endoflife.date). Of the 82 entries in Electron's breaking changes for 31.0 to 45.0 (`docs/breaking-changes.md`, v45.5.0 tag), the host's code is touched by 45.0's two sandboxed-preload entries and by 42.0's macOS notifications entry, and its build by 42.0's no-postinstall entry (below); every other entry names a symbol or platform the host does not use (each entry's symbols tested against the host's sources, and the names the host imports from `electron` tested against each entry; contract section 15). The preload imports only `contextBridge` and `ipcRenderer` (`preload/index.ts:8`), uses `ipcRenderer.invoke`, `.on` and `.removeListener`, which the native EventEmitter of 45.0 keeps with the same behavior, and its build requires only `electron` (row W2). **Notifications on macOS:** 42.0 moved them to the `UNNotification` API, which shows a notification only from a code-signed app; from an unsigned one the `Notification` emits `failed`. The host creates one at `notifications.ts:30`, shows it at `:40`, listens for `click` only, and the OSS ships unsigned binaries (`docs/getting-started/desktop.md`), so a macOS build would show no notification. Every line from 42.0 on carries the change and the lines below 42 are past end of life, so no supported choice avoids it; the entry names macOS only. electron-vite 3.1.0's target table ends at Electron 35, `node22.14` and `chrome134`, and it uses that entry for later majors (its `getElectronNodeTarget`, read in the rehearsal copy). electron-vite 3.1.0's dev command reads `node_modules/electron/path.txt`, which Electron 45 writes on first run, hence `npx electron --version` in the run steps.
- *H5, vite 6.4.6 last, in the lock only.* After batch G merged, GitHub showed 59 open desktop alerts, the 58 G's recount covered plus alert 435 (alert list): GHSA-8g5g-mxqh-grgj affects only vite 6.4.4 and is patched from 6.4.5 (advisory page), and G's vite slice installed exactly 6.4.4 although 6.4.5 and 6.4.6 preceded its `--before` date (registry metadata). `npm update vite` keeps `^6.4.4` in `package.json` and moves the lock to 6.4.6, the newest 6.x, with the same dependencies as 6.4.4 and 6.4.5 (registry metadata) and the version `ui/` locks (`ui/package-lock.json`). Placed last, it leaves the H1 to H4 lock hashes as verified. Each slice's lock now also gets `npm audit --package-lock-only` before the PR (orchestrator rows W8 and W8b).
- *Not claimed.* No alert counts as cleared until GitHub reports it after the merge. The checks started no tray host; macOS (where 42.0's notification change applies), Linux with install scripts and Node 22.12.0 itself were not run. `@types/node` stays `^20.11.0` while electron 45.5.0 depends on `^24.9.0` (registry metadata); no step type-checks `desktop/`.
- *Reversal.* H5 reverts alone (vite 6.4.4 returns with alert 435); H4 and H3 revert alone; H2 reverts alone (electron-builder 24.13.3 returns with its two alerts); H1 reverts only after H3 and H4, which require Node 22.

### BF-1008 batch G -- desktop/: a CI job, then electron-vite 3.1.0, vite 6.4.4 and vitest 4.1.12, one major version per slice (2026-11-29, #1881)
```

## 7. Checks

| Who | Row | Command | Pass | Kind |
|---|---|---|---|---|
| Builder | B1 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ci_shards.py tests/test_bf1008_dependabot_config.py tests/test_ad1137_quickstart_chain.py -q -n 0` | green | hard |
| Builder | B2 | 6.2 for H1 to H5 | every hash and diff sha256 as in section 3 | hard |
| Builder | B3 | `gen_ad_ledger.py --check` | exit 0 | hard |
| Orch. | W0 | `node lock_engines.js before-H1.package-lock.json after-H4.package-lock.json --node 22.12.0`, then again with `--node 24.14.0` | 22.12.0: exactly the six lines of section 3's W0 list, each `"optional": true` in L4. 24.14.0: the same without `undici` (5), reported | hard / report |
| Orch. | W1 | For L0 and each `after-HN` pair (H1 to H5), in a fresh copy under Node v24.14.0: `npm ci --ignore-scripts`, `npm run test`, `npm run build` | exit 0; `Test Files 10 passed (10)`; `Tests 85 passed (85)` | hard |
| Orch. | W2 | After each W1 build | G's W2 structure checks (hard). The sha256 of `out/main/index.js`, `out/preload/index.js` and `out/renderer/index.html` for H1 to H3 and H5 equal L0's build (hard; a difference is an Architect stop). H4's sizes and hashes against L0 (G: 41,245 / 1,389 / 554 bytes; rows h: equal) | hard / report |
| Orch. | W3 | L0, H4 and H5 copies: `npm exec --yes --package=npm@10.9.9 -- npm ci --ignore-scripts` | prints `10.9.9`; exit 0; lock unchanged | hard |
| Orch. | W4 | L0, H4 and H5 copies on Windows: `npm ci` (scripts on) | Each exits 0 (hard). In H4 and H5: no `node_modules/electron/path.txt`, the `node_modules/get-windows/lib/binding` listing, and any `EBADENGINE` lines, all reported | hard / report |
| Orch. | W5 | WSL or `node:22` container | this host has neither: record `no Linux host` | record |
| Orch. | W6 | H4 and H5 copies after W4: `npx electron --version`, then `Test-Path node_modules/electron/path.txt` | `v45.5.0`; `True` | hard |
| Orch. | W6b | Set `$env:ELECTRON_RUN_AS_NODE='1'`, run `npx electron -e "import('get-windows').then(m => console.log(process.versions.electron, typeof m.activeWindow))"`, then remove the variable. Then `node --input-type=module -e "const m = await import('get-windows'); console.log(typeof m.activeWindow)"` | `45.5.0 function`; `function` | report |
| Orch. | W7 | the recount on L0 to L5 against the 59-alert list | section 3's table; L0 to L4 each leave alert 435 open (the parser reads `= 6.4.4`) | hard |
| Orch. | W8 | H5 copy: `npm audit --package-lock-only --json`; again on the PR head's lock just before the merge | `metadata.vulnerabilities.total` is 0 both times; otherwise paste the advisories for the Architect | hard |
| Orch. | W8b | L0 to L4 copies: the same command | each lock's total and advisory IDs. L4 lists only GHSA-8g5g-mxqh-grgj (rows h: total 1, moderate 1). Any advisory on a version a slice adds or changes is named in the PR | report |
| CI | W9 | the PR's `desktop-tests` on the head | green; the log shows a Node 22.x at or above 22.12.0, and `10.9.9` | hard |
| Captain | S1-S8 | section 10 | each passes | merge condition |

**Stop rules:**
- No row may run `npm run dev`, `npm run preview`, `npx electron .`, or anything else that loads `out/main/index.js`.
- A red row where L0 is green, or a test count other than 85, is a hard stop for the Architect. Do not repair it by editing tests or config.
- W9 red after W1 to W8 were green: do not merge.

## 8. The gate (main session only)

1. Merge the base into the candidate.
2. `python scripts/run_test_gate.py --label bf-1008-h --receipt logs/gates/bf-1008-h.receipt.json` under the orchestrator's scratch interpreter. Do not pass `--workers`.
3. A red in `tests/test_ci_shards.py` is an Architect stop. Any other red is triaged under the Gate workers order.

## 9. Review (one round, `git diff --cached`)

The Copilot Diff Reviewer (`gpt-6.1-sol`), briefed with these properties:
1. **The index** holds exactly the ten section 4 paths.
2. **`ci.yml`** differs by P-H4-2 only, a comment. Every job's steps are byte-equal to the base.
3. **`desktop/package.json`** differs from the base by the `engines` block, the removed electron-builder line, get-windows `^10.0.0` and electron `^45.5.0`. H5 leaves it unchanged (P5 equals P4); vite stays `^6.4.4`.
4. **The lock:**
   - hash L5, with the intermediate hashes L1 to L4 as in section 3;
   - lockfileVersion 3;
   - every MAJOR line listed under H3 and H4 in section 3;
   - no electron-builder, extract-zip, tar 6.x or node-gyp 10.x path, and one vite path, at 6.4.6;
   - the platform entries present.
5. **The docs** change only the three Node lines and the one run step. The HXI's "Node.js 20+" text is unchanged.
6. **Consumers that must accept the change:**
   - `electron.vite.config.ts` (`externalizeDepsPlugin`; the CJS preload at `:20-28`) under an Electron 45 install;
   - `osActivityWatcher.ts:64,89-94` under get-windows 10;
   - `preload/index.ts` under 45.0's sandboxed-preload change;
   - `notifications.ts:30,40` under 42.0's macOS notifications change (named for macOS only; the Captain's S5 shows a notification on Windows);
   - `npm ci` under npm 10.9.9 in CI;
   - vite's requirers in the lock (electron-vite 3.1.0 `^4.0.0 || ^5.0.0 || ^6.0.0`; vitest 4.1.12 and its peers `^6.0.0 || ^7.0.0 || ^8.0.0`) under 6.4.6.

   Check each against W1 to W8 and the DECISIONS lines.
7. **Trackers:**
   - ASCII apart from the era heading;
   - counts and hashes as in section 3;
   - each sentence names its source and claims no more than it shows;
   - no banned substring or ledger word;
   - `gen_ad_ledger.py --check` passes.

**Stop rules:** as in G section 9. A request to keep electron-builder, to move `@types/node`, or to add a typecheck step goes to the follow-up note.

## 10. PR body (one PR; #1881 stays open)

- `Refs #1881`, BF-1008 batch H. #1912, #1911 and the other `/desktop` bot PRs are not merged; the orchestrator compares their update lists with main after this merge.
- Base and head SHAs; `node --version`, `npm --version` and npm's path; `2026-11-29T00:00:00Z`; every hash; `T_review` equal to `HEAD^{tree}`.
- For each LOCK slice: the command, npm's output and the diff-script output. For H3 and H4, the `lock_requirers.js` output.
- W0 to W9 output, the recount table, the gate (command, receipt, totals, `workers_lost`) and the review (rounds, findings, `Size findings: N`).
- Expected alerts cleared: 59 (0 critical, 22 high, 29 medium, 8 low), per the recount: the 58 batch G's contract expected plus alert 435 (GHSA-8g5g-mxqh-grgj, vite 6.4.4, which G's vite slice installed). GitHub's count after the merge is the evidence. W8's run on the head just before the merge is pasted here.
- **Captain: the Electron launch smoke, before the merge.** Run it on a Windows desktop session with `probos serve` running, and post each step's result and the terminal lines:
  - **S1.** `gh pr checkout <PR>`; `cd desktop`; `node --version` (v22.12.0 or newer); `npm ci`: exit 0. Paste any `EBADENGINE` line.
  - **S2.** `npx electron --version` prints `v45.5.0`. Its first run downloads Electron.
  - **S3.** `npm run dev`: the terminal shows `AD-759: tray initialized`, the amber tray icon appears, and the window shows the HXI (or the setup screen on a first run).
  - **S4.** Right-click the tray icon: the menu shows the status line, `Connection diagnostics...`, `Open chat` and the other items, ending with `Quit`. `Open chat` shows the chat.
  - **S5.** Stop `probos serve`. In the tray, `Open chat`: the disconnected page appears. Start `probos serve`, then click `Retry`: a "Runtime reconnected." notification appears and the HXI loads.
  - **S6.** In a second terminal in `desktop/`, run `npx electron .`: it returns within seconds, no second tray icon appears, and the first window comes to the front.
  - **S7.** `Start-Process "probos://chat"`: the dev terminal logs `AD-759: deep-link accepted; routing` and the window shows the chat.
  - **S8.** Tray `Quit`: the icon disappears and `Get-Process electron -ErrorAction SilentlyContinue` prints nothing. Stop the dev server with Ctrl+C.

  Any failing step blocks the merge. A step that fails the same way on main (`git switch main`, `npm ci`, then repeat) is pre-existing: it gets its own BF and does not block. If something appears after the merge, revert H4 (and H3 if get-windows is implicated) through the workflow.
- **After the merge, to run from source:** `git pull`, `npm ci`, `npx electron --version` once, then `npm run dev`.

## 11. What this does not change

- `ui/`, `ui-tests`, `.github/dependabot.yml`, and the repository's Dependabot, secret-scanning and push-protection settings.
- `desktop/src/`, `electron.vite.config.ts`, `vitest.config.ts`, the tests, the `package.json` scripts, typescript, `@types/node`, `license-checker`, electron-vite and vitest, and vite's declared range `^6.4.4` (H5 moves only its locked version, 6.4.4 -> 6.4.6).
- Branch protection.

## 12. Tracking

- P-T1, P-T2 and the regenerated ledger pair. `roadmap.md`: no row.
- After the merge, the orchestrator posts the recount and GitHub's count on #1881; 59 are expected to clear, alert 435 among them.
- Follow-up note:
  - a `desktop/` typecheck step together with `@types/node ^24`;
  - a CI entry at Node 22.12.0;
  - W5's Linux result;
  - get-windows' optional node-gyp 13 Node range (`^22.22.2 || ^24.15.0`);
  - AD-759b re-adds a packager;
  - macOS notifications: from Electron 42 a notification shows only from a code-signed app, and an unsigned app's `Notification` emits `failed`, which the host does not handle (`notifications.ts:34` registers `click` only), while the OSS ships unsigned binaries: AD-759-1 (macOS menubar parity) and AD-759d (signing) decide what the host does on `failed`;
  - Node 22 reaches end of life on 2027-04-30;
  - every later npm batch audits each slice's lock and its final lock before its PR, as W8 and W8b do here (alert 435 opened only after G merged).

## 13. Acceptance criteria

1. `package.json` and the lock match section 3 at every slice, with no unexplained major.
2. B1 to B3, W0 to W4 and W6 to W9 pass, W8 including its run on the head just before the merge; W5 and W8b are recorded.
3. One review round; one canonical gate, green, with its receipt.
4. The Captain's S1 to S8 pass before the merge.
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (the Architect, 2026-11-29; G's candidate `D:\ProbOS-worktrees\bf1008g`, main `3ac56582` for the docs)

```
desktop/package.json 7 "type": "module"; 8 main; 12 package = electron-vite build && echo; 17 get-windows ^9.2.0;
  20 @types/node ^20.11.0; 21 electron ^30.0.0; 22 electron-builder ^24.13.3; no engines, no build key
.github/workflows/ci.yml (G) 147-152 desktop-tests comment and header
desktop/src/main/osActivityWatcher.ts 64 `!result` honest-degrade; 89-94 dynamic import("get-windows"), activeWindow()
desktop/src/preload/index.ts 8 import { contextBridge, ipcRenderer } from "electron"; 80-83 on/removeListener
desktop/src/main/index.ts 342-353 sandbox true, contextIsolation; 373-376 "Runtime reconnected." notify; 422 single instance;
  428-436 setAsDefaultProtocolClient("probos"); 166/173 Retry -> window.probos.retryConnect()
desktop/src/main/trayMenu.ts 88 "Connection diagnostics…", 94 "Open chat", 157 "Quit"; deepLink.test.ts 10 probos://chat ok
desktop/src/main/logger.ts 23 "AD-759:" prefix; electron.vite.config.ts 6,15 externalizeDepsPlugin; 24-27 preload cjs
docs/getting-started/desktop.md 57-64; installation.md 9-11; contributing.md 200-202
tests/test_ad1137_quickstart_chain.py 357 reads installation.md (asserts _FROM_SETUP, not the Node line)
electron-vite dist lib-DyJQBCfr.mjs (G scratch) 98-109 version from electron/package.json; 118-136 path.txt or throw
  "Electron uninstall"; 137-194 node/chrome tables end at '35' ('22.14', '134'); fallback reverse()[0]
rehearsal g1 after-D6 lock 729/764 @electron/universal minimatch ^9.0.3 -> 9.0.9; 2487 app-builder-lib minimatch ^10.2.5;
  5417 minimatch 10.2.6; 3786 extract-zip only under electron 30.5.1; summary: D6 paths 574 -> 601
Registry (fetched 2026-11-29): electron 42.11.16, 42.11.18, 45.5.0: deps @types/node ^24.9.0, @electron/get ^5.0.0,
  @electron-internal/extract-zip ^1.0.1; engines >= 22.12.0; no scripts; bin electron, install-electron.
  get-windows 10.0.0: type module, engines >=22, optional node-gyp ^13.0.2, node-addon-api ^8.9.2, @mapbox/node-pre-gyp ^2.0.3,
  install "node-pre-gyp install --fallback-to-build". node-gyp 13.0.2 engines ^22.22.2||^24.15.0||>=26.0.0, no cacache;
  which 7.0.0 same; undici 8.4.1 >=22.19.0; @mapbox/node-pre-gyp 2.0.3 tar ^7.4.0, engines >=18.
  app-builder-lib 26.18.0/26.18.1 minimatch ^10.2.5, @electron/universal 2.0.3; dist-tags latest 26.18.0, v26 26.18.1
Advisories: GHSA-g3hv-75wg-m249 minimatch >=7.0.0 <11.0.1, patched 11.0.1, moderate;
  GHSA-3g3m-2fjr-6pw4 glob >=9.0.0 <=14.0.1, patched 14.0.2, moderate
endoflife.date: 42 eol 2026-10-20; 45 latest 45.5.0 (2026-11-24), eol 2027-04-27
H5 revision (claude-architect, 2026-11-29; bf1008h at c795afbc with the Builder's staged L4):
  desktop/package-lock.json 3038-3040 one vite path, 6.4.4, no hasInstallScript; requirers 1353, 3138, 3162 ^6||^7||^8; 1703 ^4||^5||^6
  ui/package-lock.json 6456-6457 node_modules/vite 6.4.6
  GHSA-8g5g-mxqh-grgj (advisory page, fetched 2026-11-29): vite = 6.4.4, patched 6.4.5, moderate, CVSS 6.9; dev server exposed to the network
  probe h5: vite 6.4.4/6.4.5/6.4.6 identical dependencies, peerDependencies, engines; npm update: one changed path, root equal True, audit total 0
  rows h rows-summary.txt:117 W8 on L4: total 1, moderate 1; :82-84 H4 bundle equal to L0
  prompts/bf-1008-batch-g-desktop.md:184 G section 5 bans npm update (section 5's exception)
Electron breaking changes (G:\tmp\electron-breaking.md) 887-928 (42.0 no postinstall); 209-233 (45.0 sandboxed preload)
Electron breaking changes at the v45.5.0 tag (docs/breaking-changes.md, 3,606 lines) 17-258 (45.0; its two preload entries at 19 and 44), 679-758 (42.0), 681-687 (macOS notifications now use UNNotification)
  desktop/src/main/notifications.ts 22-41: 23 isSupported, 30 new Notification, 34 click listener (the only one), 40 show; no failed listener
  desktop/src/main/index.ts 348-350 sandbox true, contextIsolation true, nodeIntegration false; docs/getting-started/desktop.md (base) 33-36 and 52-54 unsigned binaries, notarization deferred to AD-759d; rows 112 (AD-759d) and 114 (AD-759-1, macOS menubar parity)
```

## 15. Absence Verified (2026-11-29)

```
CLAIM: nothing in the repository runs electron-builder
RUN:   Grep 'electron-builder|app-builder|@electron/rebuild' (bf1008g, all but package-lock.json);
       Glob desktop/{electron-builder*,builder*,*.yml,*.yaml,*.json5,build/**}
FOUND: desktop/package.json, PROGRESS.md, DECISIONS.md, prompts (G contract, archive ad-759:48); no config file
HOLDS: yes

CLAIM (re-run by the orchestrator, 2026-11-29): nothing in the repository runs electron-builder
RUN:   git grep -n -i -E 'electron-builder|electron_builder|app-builder-lib|electron builder' in G's tree (bf1008g), outside the lock, the trackers, the ledger and prompts/
FOUND: desktop/package.json:22 only; the positive control (grep '"electron-builder"' in that file) printed the same line; the file has no top-level `build` key (JSON parse; `scripts.build` is electron-vite's)
HOLDS: yes

CLAIM: of the breaking changes for 31.0 to 45.0, the host's code is touched by 45.0's two sandboxed-preload entries and by 42.0's macOS notifications entry, and its build by 42.0's no-postinstall entry (the Architect's first grep missed `Notification`; re-run after review round 1)
RUN:   (1) the Architect's Grep 'commandLine|clipboard|console-message|safeStorage|dialog\.|toBitmap|protocol\.|Buffer|setImmediate|require\(|
       utilityProcess|window\.open' desktop/src (no test files);
       (2) the orchestrator, 2026-11-29: docs/breaking-changes.md at the v45.5.0 tag (3,606 lines) and its 82 `### ` entries under the 45.0 to 31.0 headings. (a) Each entry's backticked symbols (heading and first 12 body lines), split at dots, tested as identifiers against the host's 14 non-test sources under desktop/src (1,489 identifiers). (b) From the other side: the names the host imports from `electron` (BrowserWindow, Menu, MenuItemConstructorOptions, Notification, Tray, app, contextBridge, ipcMain, ipcRenderer, nativeImage, shell) tested against the whole body of every entry. Positive controls: `Notification` is found in the host, and (b) reports the 42.0 macOS entry
FOUND: (1) a comment (osActivityWatcher.ts:11); setAsDefaultProtocolClient (index.ts:430,435), not a protocol.* API.
       (2b) 16 entries name a host-imported symbol, each read: 45.0 shims and globals (line 19) and native EventEmitter (line 44), both in the sandboxed preload, which keeps the same instance API (`on`, `removeListener`; the static helpers are not used); 44.0 `select-client-certificate`, Unity (`app.setBadgeCount`, `BrowserWindow.setProgressBar`), login items (`app.setLoginItemSettings`) and clipboard (the word is in a comment); 43.0 Linux rounded corners (appearance); 42.0 `nativeImage.createFromNamedImage`; 37.0 `IsVisibleOnAllWorkspaces`; 36.0 `app.commandLine` (two entries); 33.0 custom protocol URLs and the `login` event; 32.0 `userData` `databases`; 31.0 `nativeImage.toDataURL`. A grep of those member names over desktop/src (no test files) finds nothing (positive control: `new Notification` finds notifications.ts:30). The host's window has `sandbox` true and `nodeIntegration` false (index.ts:348-350), so 45.0's unsandboxed-window entries do not apply.
       42.0 macOS notifications: `new Notification` (notifications.ts:30), `show` (:40), a `click` listener only (:34), no `failed` listener; the OSS ships unsigned binaries (docs/getting-started/desktop.md).
HOLDS: yes for the preload, and for Windows and Linux as read (the Captain's S1 to S8 are the runtime evidence; S5 shows a notification on Windows). NO for an unsigned macOS app: 42.0 shows no notification from it. No macOS host is available here; the DECISIONS H4 and Not claimed lines and the follow-up note (section 12) record it

CLAIM: no tested module imports electron unmocked (with Electron 45 such an import would download the binary)
RUN:   G contract section 15 (same desktop/src tree)
HOLDS: yes, per that record; not re-run
```

## 16. Prior Art and Blind Spots

- **Prior art:** dependency maintenance. Vendor sources only: Electron's breaking changes, endoflife.date, registry metadata, GitHub advisories, electron-vite's source. `docs/research/reference-projects.md` was not consulted (not capability work).
- **Blind spots covered:**
  - `npm run dev` failing without `path.txt` (P-H4-1, W6, S2-S3);
  - optional node-gyp 13's Node range (W0, DECISIONS);
  - advisories on newly added packages, which the recount cannot see (W8), on any version a slice installs (W8b; alert 435 is the case G missed), and any published while the PR waits for the smoke (W8's run before the merge);
  - the build target change (W2);
  - the 45.0 sandboxed preload (S5, W2);
  - Node 24.14.0 on this host (W0, W4);
  - removal re-placing nodes (H2: only `removed` lines);
  - registry drift (`--before`, hashes).
- **Considered, deferred:** a typecheck step with `@types/node ^24`; a CI entry at the floor; electron-vite 5's replacement for `externalizeDepsPlugin`.
