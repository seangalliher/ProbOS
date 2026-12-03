# BF-1037 (#2029): ui/ locks cross-spawn 7.1.2 (alert 436); tar in desktop/ (alerts 437 to 454) is a recorded wait, because tar 8 breaks both of its parents

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (the title and P-S2-1's heading line name alerts 437 to 454, the tar alerts open when the build started, in the consult of 11:12Z; the orchestrator applied the text)
**Revised by:** the orchestrator, 2026-12-03 (review round 1 of the batch, two findings: P-S2-1 says the bot pull request #2024 "will be closed after the merge", because that action is still to come; P-S2-1 cites "the registry's version list" for "no 7.x release follows 7.5.24", with the `npm view tar versions --json` evidence added to section 14 and to section 9's re-check list)
**Status:** ready to build after AD-1391 batch B4a's capture window ends (no npm command or test runs while the host is held).
**Base:** `origin/main` at `374c7d61` (2026-12-02). Section 3 says what to do if main has moved.
**Dependencies:** none. Bot pull request #2024 is queue input and is retired in section 9.
**Estimated tests:** 0 new. The checks are the ui npm trio, `npm audit` reads and the AD ledger trio.
**Shape:** one batch with one broad gate and one PR. It holds two commits: S1, a three-line lock change, and S2, which records the tar wait in `PROGRESS.md` and regenerates the ledger pair. `desktop/` does not change.

## 1. Problem

| Alert | Package | Manifest | Advisory | Severity | Vulnerable | Patched |
|---|---|---|---|---|---|---|
| 436 | cross-spawn 7.0.6 | `ui/package-lock.json` | GHSA-ghv9-86vm-4v8m (command injection on Windows when spawning batch files) | critical | `>=7.0.0 <7.1.0`, `<6.0.7` | 7.1.0, 6.0.7 |
| 437 | tar 7.5.24 (optional, transitive) | `desktop/package-lock.json` | GHSA-25mm-r35j-6hgm (`UnpackSync` never completes after a failing entry) | high | `>=7.5.22 <8.0.0` | 8.0.0 |

- **ui.** `node_modules/cross-spawn` is locked at 7.0.6 (`ui/package-lock.json:3204-3207`). Its only requirer in the lock is `cross-env` 7.0.3, with `"cross-spawn": "^7.0.1"` (`:3186-3192`). `cross-env` is in turn required by `@react-three/drei` 10.7.7 (`:1874-1885`). 7.1.2 is inside `^7.0.1`. Its registry integrity is `sha512-8BPK2r+sKWC8sDinRwLwrFMq2lXTBBwzYYEB9LiCznfMurOi4FOvQflq3XOLGG+HPdMSVpe+k/s96+AtDEOgPg==`, its licence MIT, `engines.node` `>= 8`, and its dependencies are the same three ranges as 7.0.6 (`registry.npmjs.org/cross-spawn/7.1.2`). PR #2024 changes these three lines only (`gh pr diff 2024`): base blob `8ee73fc1a983761945128d0fab105aabd97bef55` (the same as `HEAD:ui/package-lock.json`), head blob `1ef80084ac7bc5f3e5612f737d4751ad9d0f4dfc` (`git ls-tree 6e10e0eb ui/package-lock.json`).
- **desktop.** tar 7.5.24 is locked with `"optional": true` (`desktop/package-lock.json:2870-2886`). It has two requirers: `@mapbox/node-pre-gyp` 2.0.3 (`"tar": "^7.4.0"`, `:866-879`) and `node-gyp` 13.1.0 (`"tar": "^7.5.7"`, `:2328-2341`). Both are optional dependencies of `get-windows` 10.0.0 (`:1894-1910`, `hasInstallScript: true`), whose install script is `node-pre-gyp install --fallback-to-build` (`unpkg.com/get-windows@10.0.0/package.json`).

## 2. Decision: S2's route (Architect, 2026-12-02)

**Ruling: (b), a recorded wait.** Alert 437 stays open. No lock or manifest in `desktop/` changes. The options, ranked by correctness, safety, compatibility, architectural fit, reversibility and validation cost:

1. **(b) A recorded wait, re-checked on a date.** This is correct because nothing changes, and safe because tar runs only at install time (section 9, exposure). Compatibility is unchanged, and it fits the standing rule that a Dependabot fix arrives through its parents' declared ranges. It is fully reversible. Its validation cost is the `npm audit` read in section 6. Its cost: #2029 stays open, and so do 437 and any other tar alert.
2. **(c1) Leave the lock alone and dismiss 437 on GitHub as "vulnerable code not used".** The premise is true for 437 alone: its trigger is synchronous extraction (`tar.x({sync: true})` without `file`, or `UnpackSync`). Neither parent's `lib/install.js` calls it (section 14). But a dismissal hides the alert from the open list, and it does not cover the other tar advisories, whose trigger is the asynchronous extraction both parents do use (section 16). It ranks below (b) because it removes audit visibility, which is the Captain's call, for no change in exposure.
3. **(a) `"overrides": {"tar": "^8.0.0"}` and a regenerated lock.** Incorrect. In tar 8, `extract()` is an async function that reads `opt.input` or `opt.file`. Without either it rejects with `TypeError('extract needs input or file')`, and it never returns a stream (`unpkg.com/tar@8.0.5/dist/commonjs/extract.js`; the 8.0 changelog: "Each command returns a promise"). Both parents pass the return value of `tar.extract({...})` with no `file` as a stream:
   - `@mapbox/node-pre-gyp` 2.0.3 `lib/install.js`: `dataStream.pipe(extract(targetDir, countExtractions))`, where `extract` returns `tar.extract({ cwd: to, strip: 1, onentry })`;
   - `node-gyp` 13.1.0 `lib/install.js`: `pipeline(res.body, new ShaSum(...), tar.extract({ strip: 1, cwd: tarExtractDir, filter: isValid, onwarn }))`.

   The names are still exported (`extract`, `x`, `create`, `list` in `dist/commonjs/server/index.d.ts`), so a check that names are exported would pass. The calls fail at run time. get-windows' install script would therefore fail on any `npm ci` that runs scripts: a developer's install, or the Captain's vessel checkout. CI's `desktop-tests` job installs with `--ignore-scripts` (`.github/workflows/ci.yml:175-177`), so CI would stay green over a broken install. The override would also force a version outside both requirers' declared ranges. Batch H rejected that pattern for minimatch (`prompts/bf-1008-batch-h-desktop.md:49`).
4. **(c2) Override tar to 7.5.21, below 437's range.** Rejected. Every tar advisory published on 2026-12-02 that we read lists only 8.x as patched: GHSA-mpg7-vg3p-wc3m (`<8.0.0`) and GHSA-7c32-79xj-j3jp (`<8.0.2`). So any 7.x keeps the open alerts and drops the fixes in 7.5.22 to 7.5.24. Its range also differs from the parents' resolution.
5. **(c3) Remove `get-windows` (the OS activity watcher's lazy source, `desktop/src/main/osActivityWatcher.ts:92`).** This removes tar entirely, but it removes a feature, which is a product change outside this issue. Considered, deferred.

**Heavier designs rejected:**
- `patch-package` patches to both parents: a new dependency and an unmaintained fork of two install tools, to remove an install-time-only exposure.
- A vendored prebuilt get-windows binary: a new supply path the lock cannot audit.

**Captain condition (classification).** Waiting on 437 alone is in the envelope: its trigger is not on either parent's code path, and nothing is weakened. Tar alerts for the 2026-12-02 advisories are different, because their trigger, asynchronous extraction of a hostile archive, is on the parents' path. Holding any such alert open with only 8.x patched is "accepting unresolved Critical/High risk" (`.github/agents/orchestrator.agent.md:151`). The orchestrator parks that part with the decision text in section 9 and continues; S1 does not wait for it.

## 3. Preconditions, roles, stops

**Preconditions** (the Builder records each one):
- B4a's capture window has ended, as the orchestrator confirms.
- The batch worktree has been created from `origin/main`.
- `git rev-parse HEAD:ui/package-lock.json` is `8ee73fc1a983761945128d0fab105aabd97bef55`. If it differs, **stop**: main changed the ui lock, P-S1-1 is void and the Architect re-rules.
- `git rev-parse HEAD:desktop/package-lock.json` is `c1e8ab864b32e5503c13b2090bebc11794cf8d85` and `HEAD:desktop/package.json` is `e4356fed7b91f763265c18d4f855280cf1909be4`. If either differs, **stop**: the tar facts in sections 1 and 2 must be re-read.
- Node `v24.14.0` and npm `11.9.0`, with npm's path recorded.
- No `npm_config_*` variable is set.
- `npm config get registry` returns `https://registry.npmjs.org/`.

**The Builder may:**
- apply P-S1-1 and P-S2-1;
- in the worktree's `ui/`, run `npm ci`, `npm ls cross-spawn`, `npm run test`, `npm run build` and `npm audit --package-lock-only`;
- in `desktop/`, run `npm audit --package-lock-only` only;
- run the ledger trio;
- create a second worktree at the base commit, only to classify a red check;
- stage the named paths.

**The Builder may not:**
- edit any file other than `ui/package-lock.json`, `PROGRESS.md`, `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`;
- run `npm install`, `npm update`, `npm ci` or any script in `desktop/`;
- add an `overrides`, `resolutions` or `engines` entry anywhere;
- comment on, close or merge #2024;
- dismiss or otherwise change any alert;
- run the broad gate;
- commit (the orchestrator commits);
- stage with `git add -A`.

**Hard stops** (the Builder keeps its files and reports): any precondition above fails, or any **hard** row in section 6 fails.

## 4. S1: cross-spawn 7.0.6 -> 7.1.2 (`ui/package-lock.json`)

**P-S1-1** (`ui/package-lock.json`; the SEARCH matches once, since `"node_modules/cross-spawn"` occurs once)

SEARCH:
```
    },
    "node_modules/cross-spawn": {
      "version": "7.0.6",
      "resolved": "https://registry.npmjs.org/cross-spawn/-/cross-spawn-7.0.6.tgz",
      "integrity": "sha512-uV2QOWP2nWzsy2aMp8aRibhi9dlzF5Hgh5SHaB9OiTGEyDTiJJyx0uy51QXdyWbtAHNua4XJzUKca3OzKUd3vA==",
      "license": "MIT",
```
REPLACE:
```
    },
    "node_modules/cross-spawn": {
      "version": "7.1.2",
      "resolved": "https://registry.npmjs.org/cross-spawn/-/cross-spawn-7.1.2.tgz",
      "integrity": "sha512-8BPK2r+sKWC8sDinRwLwrFMq2lXTBBwzYYEB9LiCznfMurOi4FOvQflq3XOLGG+HPdMSVpe+k/s96+AtDEOgPg==",
      "license": "MIT",
```

**The oracle check:** after `git add ui/package-lock.json`, the command `git ls-files -s ui/package-lock.json` shows blob `1ef80084ac7bc5f3e5612f737d4751ad9d0f4dfc`, which is #2024's head blob, and `git diff --cached --numstat` shows exactly `3	3	ui/package-lock.json`. This is the S1 lock proof. Do not regenerate the lock with npm. A hand-applied block whose blob equals the bot's is stronger evidence than an npm run on a newer npm.

## 5. S2: the tar wait, recorded (`PROGRESS.md`, ledger pair)

**P-S2-1** (`PROGRESS.md`). Insert the entry above the newest entry at build time. On the expected base, that is AD-1378 S2a's entry. If main has moved, use the newest entry's first line as the SEARCH's third line and repeat it in REPLACE. Replace `<build-date>` with the commit date; it is the only placeholder.

SEARCH:
```
# ProbOS Progress

**AD-1378 S2a (2026-12-02), #1935 -- the lesson loop: Captain-started four-beat Suzuki rounds over `play_synth_phrase` and `listen_to_sound`, one audio floor over phrases, captures and speech playback, a per-lesson record under `creative/` with measured errors, recordings kept indefinitely under the data directory (Captain-only deletion, figures kept), and progress across sessions; built and off by default; the Captain's live checks wait for his go; #1935 stays open for S2b, SP and the live checks.**
```
REPLACE:
```
# ProbOS Progress

**BF-1037 (<build-date>), #2029 -- ui/ locks cross-spawn 7.1.2 for Dependabot alert 436 (critical, GHSA-ghv9-86vm-4v8m); tar in desktop/ (alerts 437 to 454) waits for its parents, because tar 8 removed the streaming extract both of them call; #2029 stays open for tar.**
- **S1, cross-spawn 7.0.6 -> 7.1.2.** The advisory (command injection on Windows when spawning batch files) affects `>=7.0.0 <7.1.0` and is patched in 7.1.0 (advisory page). The lock's one requirer, `cross-env` 7.0.3 (`^7.0.1`), admits 7.1.2. Three lines of `ui/package-lock.json`; the staged blob equals that of Dependabot pull request #2024 (`1ef80084...4dfc`), which will be closed after the merge with a comment naming this pull request.
- **S2, tar: a recorded wait, no change.** tar 7.5.24 is required by node-gyp 13.1.0 (`^7.5.7`) and @mapbox/node-pre-gyp 2.0.3 (`^7.4.0`), the latest release of each (registry metadata), both optional dependencies of get-windows 10.0.0; no 7.x release follows 7.5.24 (the registry's version list). In tar 8, `extract()` returns a promise and needs `file` or `input` (`dist/commonjs/extract.js`), and both parents pass the value of `tar.extract({...})` as a stream, so an `overrides` entry would break get-windows' install script wherever install scripts run; CI's `desktop-tests` job installs with `--ignore-scripts` and would not see it. Alert 437's trigger is synchronous extraction, which neither parent's `lib/install.js` uses. The re-check date and the resume condition are on #2029 (contract, section 9).
- **Not claimed.** No alert counts as cleared until GitHub reports it after the merge. The ui checks ran on Node 24.14.0; CI's `ui-tests` job is the Node 22 witness. Contract `prompts/bf-1037-dependabot-alerts-ui-desktop.md`.

**AD-1378 S2a (2026-12-02), #1935 -- the lesson loop: Captain-started four-beat Suzuki rounds over `play_synth_phrase` and `listen_to_sound`, one audio floor over phrases, captures and speech playback, a per-lesson record under `creative/` with measured errors, recordings kept indefinitely under the data directory (Captain-only deletion, figures kept), and progress across sessions; built and off by default; the Captain's live checks wait for his go; #1935 stays open for S2b, SP and the live checks.**
```

**Ledger pair** (in the same commit as P-S2-1). The entry moves every later `PROGRESS.md` line, and `open-ads-report.md` cites those lines:
1. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`. Stage `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` exactly as the tool writes them.
2. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check`: exit 0.
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`: green.

## 6. Focused checks (Builder; paste every output line that is named)

In PowerShell, once per shell and before any npm command in `ui/`, do as CI does (`ci.yml:266-270`): `$env:ONNXRUNTIME_NODE_INSTALL_CUDA = 'skip'`, then `Remove-Item Env:ONNXRUNTIME_NODE_INSTALL -ErrorAction SilentlyContinue`. CI's ui job runs `npm ci` **with** install scripts. Do not add `--ignore-scripts` in `ui/`: the check should install the way CI does.

| # | Where | Command | Expect | Kind |
|---|---|---|---|---|
| U1 | `ui/` after P-S1-1 | `npm ci` | exit 0; record the summary line. npm checks each tarball against the lock's `integrity`, so this proves 7.1.2's bytes. | hard |
| U2 | repo | `git status --porcelain -- ui` | only `M  ui/package-lock.json` (staged) or ` M ui/package-lock.json`; npm 11 rewrote nothing | hard |
| U3 | `ui/` | `npm ls cross-spawn --all` | every `cross-spawn` line reads `7.1.2`, under `cross-env@7.0.3` | hard |
| U4 | `ui/` | `npm run test` | green; record `Test Files N passed` and `Tests M passed \| K skipped` exactly | hard |
| U5 | `ui/` | `npm run build` | exit 0 | hard |
| U6 | `ui/` | `npm audit --package-lock-only` | no `cross-spawn` entry; list every other finding verbatim | hard for cross-spawn, report for the rest |
| U7 | `ui/` | `Get-ChildItem -Recurse -File dist \| Select-String -Pattern 'cross-spawn' -SimpleMatch -List \| Measure-Object` | report the count. 0 means the served bundle does not carry it and the vessel needs no rebuild for this change. | report |
| D1 | `desktop/` (no install) | `npm audit --package-lock-only --json` | report every advisory id, severity and range listed under `tar`. This list goes into the #2029 record (section 9). | report |
| L1-L3 | repo | the ledger trio (section 5) | as stated | hard |

**A red U1, U4 or U5.** Before any classification, run the same command at the base in a second worktree, `git worktree add <scratch> 374c7d61` (or the build's base), with the same environment.
- Red at the base too: the cause is this host or Node 24, not the change. Report it and let CI's `ui-tests` decide.
- Green at the base: stop. The Architect triages.

**Node 24 here, Node 22 in CI.**
- U1 and U2: npm 11.9.0 against CI's npm. Both read `lockfileVersion` 3, and `npm ci` never writes the lock (U2 proves it here).
- U3 and U6 read the lock and do not depend on the Node version.
- U4 and U5: a green here does not prove a green on Node 22. CI's `ui-tests` job on the batch PR is that witness, and the merge waits for it.
- No check executes cross-spawn: nothing in `ui/`'s scripts calls `cross-env`. Its runtime change, the quoting of batch-file arguments on Windows (advisory page), has no caller to break here.

## 7. Commits (the orchestrator, after review)

Run the pre-commit deletion check on each: `git diff --cached --stat`, and stop on any unexpected file with more than 200 deletions. Stage by explicit path.
1. **C1, S1:** `ui/package-lock.json` only. Subject: `BF-1037 S1: ui/ locks cross-spawn 7.1.2 for alert 436 (Refs #2029)`.
2. **C2, S2:** `PROGRESS.md`, `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`. Subject: `BF-1037 S2: record the tar wait for alert 437 (Refs #2029)`.

## 8. Reviewer properties (one Diff Reviewer round on the two commits; the consumers are CI's `ui-tests` job and the AD ledger test)

1. C1 changes exactly three lines of `ui/package-lock.json`, and the resulting blob is `1ef80084ac7bc5f3e5612f737d4751ad9d0f4dfc`.
2. Across the batch, `git diff <base> HEAD -- desktop/ ui/package.json .github/` is empty, and no `"overrides"` key exists in `ui/package.json` or `desktop/package.json`.
3. Each claim in the BF-1037 entry traces to a source cited in this contract's sections 1, 2 and 14. The entry claims no alert as cleared.
4. C2's ledger files are the tool's own output: `--check` exits 0 on the committed tree.

## 9. Gate, PR, merge and the alerts (orchestrator)

**Gate.** Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1037 --receipt logs/gates/bf-1037.receipt.json` once, on the committed batch, after merging the base.
- **What it can show.** The wrapper runs only Python (`scripts/run_test_gate.py` has no `npm`, `vitest` or `package-lock` reference). It proves the ledger hunk and every Python test on the merged tree. No Python test reads either lock's content. The four test files that name a lock path use it as a path string, a manifest map entry, a protected-path entry, or a file in their own temporary repository (section 15).
- **What it cannot show.** It cannot show that the ui lock installs, tests or builds. U1 to U5 show that on Node 24, and CI's `ui-tests` job shows it on Node 22.

**PR.** One PR, titled `BF-1037: ui/ locks cross-spawn 7.1.2; tar in desktop/ waits for its parents`. The body contains:
- `Refs #2029` (not `Closes`);
- the alert table;
- the S2 ruling in three lines;
- U4's counts;
- the gate receipt;
- the D1 advisory list.

Merge only on a green gate and green CI. Both `ui-tests` and `desktop-tests` must be green; `desktop-tests` runs on an unchanged `desktop/`.

**After the merge:**
1. **Alert 436.** Dependabot rescans the default branch after a push. Run `gh api repos/seangalliher/ProbOS/dependabot/alerts/436 --jq '.state + " " + (.fixed_at // "-")'` and expect `fixed <timestamp>`. If it still reads `open` 24 hours after the merge, report it on #2029 and re-consult the Architect. Do not dismiss the alert.
2. **Every open desktop alert.** Run `gh api "repos/seangalliher/ProbOS/dependabot/alerts?state=open&manifest=desktop/package-lock.json&per_page=100" --paginate --jq '.[] | [.number, .dependency.package.name, .security_advisory.ghsa_id, .security_advisory.severity, .security_vulnerability.vulnerable_version_range, (.security_vulnerability.first_patched_version.identifier // "-")] | @tsv'`. Expect 437 and possibly new tar alerts.
   - **Filing.** Every tar alert in `desktop/` belongs to #2029: the same package, manifest and blocker. File no new issue.
   - **Re-consult.** If any tar alert's patched version is a 7.x release above 7.5.24, re-consult the Architect: an in-range lock bump would then exist.
3. **#2024.** If it is still open, run `gh pr close 2024 --comment "Superseded by #<batch PR>, which took this lock change into BF-1037 S1 (#2029) with the same three lines. A Dependabot pull request is queue input and is not merged on its own."` If Dependabot has already closed it, post the same text with `gh pr comment 2024 --body "..."`. Never merge it.
4. **#2029: the wait record** (one comment; the issue stays open; S1 is checked off). The comment states:
   - **Held.** The open tar alert list from step 2, verbatim.
   - **Why no fix.** Use section 2's option (a) evidence in three lines: tar 8's `extract()` returns a promise, both parents pass it as a stream, and both parents' latest releases still declare `^7` (node-gyp 13.1.0 `^7.5.7`; @mapbox/node-pre-gyp 2.0.3 `^7.4.0`). No 7.x release follows 7.5.24.
   - **Exposure.**
     - tar runs only inside get-windows' install script (`node-pre-gyp install --fallback-to-build`) during an `npm ci` in `desktop/` that runs scripts. It extracts the get-windows prebuilt binary from `github.com/sindresorhus/get-windows/releases` or, in the fallback build, Node headers through node-gyp.
     - CI never runs it, because `desktop-tests` uses `--ignore-scripts`.
     - The desktop host never imports it: `desktop/src` imports only `get-windows`, lazily (`osActivityWatcher.ts:92`).
     - An actor who can substitute those archives already supplies the native binary that the host loads.
   - **Re-check:** on 2026-12-16, then every 14 days, and at once on any new `desktop/` tar alert. Run `npm view node-gyp@latest dependencies.tar engines.node`, `npm view @mapbox/node-pre-gyp@latest dependencies.tar`, `npm view get-windows@latest optionalDependencies scripts.install`, `npm view tar dist-tags` and `npm view tar versions --json` (the last 7.x entry must still be 7.5.24; dist-tags alone cannot show that no later 7.x release exists). Record the five outputs and the date on #2029.
   - **Resume condition.** Either every tar requirer reachable from `desktop/package-lock.json` has a release that accepts a tar version outside every open alert's range, or tar publishes a 7.x release patched for every open alert. Then the Architect drafts the slice. Its validation must include an `npm ci` that runs scripts, on a scratch copy of `desktop/` outside the repository, and a check that the get-windows binding was placed under `node_modules/get-windows/lib/binding/`. CI cannot witness tar.
   - **Captain decision** (only if step 2 lists a tar alert other than 437): "Accept the listed tar alerts open against `desktop/package-lock.json` until the resume condition, re-checked every 14 days: yes or no." The Architect recommends **yes**, for the exposure above. Alternatives, ranked lower:
     - dismiss the alerts as tolerable risk, which loses visibility;
     - remove get-windows, which removes the OS activity watcher's source and is a product change.

## 10. Licence posture

- **cross-spawn 7.1.2:** MIT (registry `license`), the same licence as 7.0.6. A transitive lock change with no new package.
- **tar:** unchanged. tar 8.0.5's licence is `BlueOak-1.0.0` (`unpkg.com/tar@8.0.5/package.json`), the same as 7.5.24 (`desktop/package-lock.json:2874`). It is moot here and is recorded for the resume slice.
- `THIRD_PARTY_LICENSES.md` names neither package (section 15), and this batch adds no entry.

## 11. What this does not change

- Everything under `desktop/`.
- `ui/package.json`.
- `.github/dependabot.yml` and its test.
- `.github/workflows/ci.yml`, including the `--ignore-scripts` on `desktop-tests`.
- The four chromadb alerts, which stay with #1994.
- The npm CLI's own bundled tar on the Captain's host. It is not a repository dependency; see section 16.
- The vessel's `ui/dist`. U7 says whether a rebuild matters; no Captain action is planned.

## 12. Tracking

- **`PROGRESS.md`:** P-S2-1, plus the ledger pair.
- **`docs/development/roadmap.md`:** no row. Its Bug Tracker has no BF-9xx or BF-10xx rows (section 15).
- **`DECISIONS.md`:** none. The route ruling is recorded on #2029 and in this contract.

## 13. Acceptance criteria

- [ ] Every precondition is recorded, and the three base blob hashes match.
- [ ] C1 stages blob `1ef80084ac7bc5f3e5612f737d4751ad9d0f4dfc` with numstat `3 3`.
- [ ] U1 to U6 and L1 to L3 meet their hard expectations. U4's counts and D1's list appear in the report.
- [ ] Nothing under `desktop/` changed, and no `overrides` key exists.
- [ ] The Diff Reviewer round found no unresolved Critical or High finding.
- [ ] One canonical gate receipt exists for the batch head. CI's `ui-tests` and `desktop-tests` are green on the PR.
- [ ] After the merge: alert 436 reads `fixed`, #2024 is closed or commented with the batch PR named, and #2029 carries the wait record and stays open.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-02, worktree at `374c7d61`)

```
Read ui/package-lock.json:3186-3216
  3187 "version": "7.0.3" (cross-env) | 3192 "cross-spawn": "^7.0.1"
  3204 "node_modules/cross-spawn": { | 3205 "version": "7.0.6" | 3207 integrity sha512-uV2QOWP2...vA==
Grep "cross-spawn" ui/package-lock.json      -> 3192, 3204, 3206 only (one requirer, one path)
Read ui/package-lock.json:1874-1885          -> @react-three/drei 10.7.7 "cross-env": "^7.0.3"
gh pr diff 2024                              -> index 8ee73fc1a..1ef80084a, the three lines of P-S1-1
git rev-parse HEAD:ui/package-lock.json      -> 8ee73fc1a983761945128d0fab105aabd97bef55
git ls-tree 6e10e0eb... ui/package-lock.json -> blob 1ef80084ac7bc5f3e5612f737d4751ad9d0f4dfc
git rev-parse HEAD:desktop/package-lock.json -> c1e8ab864b32e5503c13b2090bebc11794cf8d85
git rev-parse HEAD:desktop/package.json      -> e4356fed7b91f763265c18d4f855280cf1909be4
Read desktop/package-lock.json:866-886, 1894-1919, 2328-2352, 2870-2886
  879 "tar": "^7.4.0" | 1898 "hasInstallScript": true | 1907-1909 optionalDependencies
  2341 "tar": "^7.5.7" | 2350 node-gyp engines "^22.22.2 || ^24.15.0 || >=26.0.0"
  2871 "version": "7.5.24" | 2874 "license": "BlueOak-1.0.0" | 2875 "optional": true
Read desktop/package.json:9-10,19-20         -> engines.node ">=22.12.0"; "get-windows": "^10.0.0"
Read .github/workflows/ci.yml:175-177        -> desktop-tests: working-directory desktop, npm ci --ignore-scripts
Read .github/workflows/ci.yml:257-278        -> ui-tests: Node '22', ONNXRUNTIME_NODE_INSTALL_CUDA: skip, npm ci (scripts run), test, build
Read .github/dependabot.yml:21-40            -> ui and desktop groups, security updates, minor and patch
Grep get-windows desktop/src                 -> osActivityWatcher.ts:92 const mod = await import("get-windows");
Read PROGRESS.md:1-3                         -> "# ProbOS Progress", blank, AD-1378 S2a entry (P-S2-1's SEARCH)
Glob scripts/gen_ad_ledger.py, tests/test_ad1184_ad_ledger.py, docs/development/{open-ads-report.md,ad-ledger-snapshot.json} -> all present
gh issue view 2029                           -> "BF-1037: Dependabot alerts opened after the BF-1008 wave ..." OPEN
```

External, read on 2026-12-02 (WebFetch; line numbers are approximate, so the phrases are pinned):

```
registry.npmjs.org/cross-spawn/7.1.2         -> integrity sha512-8BPK2r+...OPg==, MIT, engines ">= 8"
github.com/advisories/GHSA-ghv9-86vm-4v8m    -> >=7.0.0 <7.1.0 and <6.0.7; patched 7.1.0 / 6.0.7; critical; Windows only
github.com/advisories/GHSA-25mm-r35j-6hgm    -> >=7.5.22 <8.0.0; patched 8.0.0; trigger tar.x({sync:true}) without file / UnpackSync; DoS only
registry.npmjs.org/node-gyp/latest           -> 13.1.0, tar "^7.5.7"
registry.npmjs.org/@mapbox%2fnode-pre-gyp/latest -> 2.0.3, tar "^7.4.0"
registry.npmjs.org/get-windows/latest        -> 10.0.0; install "node-pre-gyp install --fallback-to-build"
registry.npmjs.org/-/package/tar/dist-tags   -> latest 8.0.5; v3/v4/v5-legacy only (no v7 line); tar/7.5.25 -> 404
npm view tar versions --json (2026-12-03)    -> 35 releases of 7.x; the last three are 7.5.22, 7.5.23, 7.5.24; nothing above 7.5.24 (dist-tags and the 404 alone cannot show that)
unpkg.com/tar@8.0.5/package.json             -> type module; main ./dist/commonjs/server/index.min.js; engines >=22; BlueOak-1.0.0; no dependencies
unpkg.com/tar@8.0.5/dist/commonjs/extract.js -> source = opt.input ?? (opt.file ? readFile(...) : undefined); if (!source) throw noInput();
                                                noInput = () => new TypeError('extract needs input or file'); returns no stream
unpkg.com/tar@8.0.5/dist/commonjs/server/index.d.ts -> export declare const extract: (...) => Promise<void>; export { ... extract as x ... }
unpkg.com/@mapbox/node-pre-gyp@2.0.3/lib/install.js -> const tar = require('tar'); dataStream.pipe(extract(targetDir, countExtractions));
                                                function extract(to, onentry) { return tar.extract({ cwd: to, strip: 1, onentry }); }
unpkg.com/node-gyp@13.1.0/lib/install.js     -> const tar = require('tar'); await pipeline(res.body, new ShaSum(...), tar.extract({ strip: 1, cwd: tarExtractDir, filter: isValid, onwarn }))
```

## 15. Absence Verified (2026-12-02)

```
CLAIM: no other lock in the repository holds tar
RUN:   Grep '"node_modules/[^"]*tar"|"tar": "' glob **/package-lock.json
FOUND: desktop/package-lock.json:879, 2341, 2870 only
HOLDS: yes

CLAIM: no Python test reads a lock's content; the gate wrapper has no npm step
RUN:   Grep 'package-lock|cross-spawn|"tar"' tests/ ; Grep 'npm|vitest|package-lock' scripts/run_test_gate.py (count)
FOUND: test_ad1270f_impact_selector.py:3578 (path string), test_bf1008_dependabot_config.py:29-30 (manifest map),
       test_bf943_captain_document_write_refusal.py:44 (protected path), test_wave_close_precheck.py:92,118,198 (writes "{}" to its own tmp repo); run_test_gate.py: 0
HOLDS: yes

CLAIM: desktop/src imports neither tar nor the parents
RUN:   Grep "from ['\"](tar|get-windows|@mapbox|node-gyp)|require\(['\"](tar|get-windows)" desktop (excluding node_modules), then Grep 'get-windows|tar\b' desktop/*.{ts,mts,js,mjs}
FOUND: only the dynamic import("get-windows") at osActivityWatcher.ts:92 and test mocks
HOLDS: yes

CLAIM: THIRD_PARTY_LICENSES.md names neither package; the roadmap Bug Tracker has no BF-9xx/10xx rows
RUN:   Grep 'cross-spawn|BlueOak' THIRD_PARTY*; Grep '^\| BF-(9[0-9][0-9]|10[0-9][0-9]) ' roadmap.md (count)
FOUND: none; 0
HOLDS: yes

CLAIM: no ui script calls cross-env
RUN:   Grep scripts in ui/package.json; Grep 'cross-env' ui/{*.ts,*.json,*.js,*.mjs}
FOUND: scripts dev/build/preview/test/test:watch/test:e2e/test:e2e:ui, none with cross-env; cross-env only in ui/package-lock.json
HOLDS: yes
```

Not verified here: the bridge denied `gh api` for the live alert list. The orchestrator's step 2 (section 9) and D1 supply it.

## 16. Prior Art and Blind Spots

This is a dependency bug fix, not a design AD. The external review was limited to the registry, the advisories and the parents' published sources, all cited in section 14. `docs/research/reference-projects.md` was not examined, because no design is in question.

- **The CI blind spot, adopted.** `desktop-tests` installs with `--ignore-scripts`, so no CI run executes tar or get-windows' install. Option (a) would have merged green and broken every scripted install. The resume slice must validate with a scripted install (section 9).
- **The advisory flood, adopted.** GitHub's advisory list shows 17 tar advisories published on 2026-12-02 (GHSA-wpwg-r92p-fjjh, GHSA-rgjp-p5j7-w36x, GHSA-mpg7-vg3p-wc3m, GHSA-7c32-79xj-j3jp, GHSA-mhqm-9wj8-w7r4 and others). The two that were read list only 8.x as patched. Dependabot may open more alerts against 7.5.24, and they fold into #2029 (section 9 step 2).
- **node-gyp's engines, recorded.** node-gyp 13.1.0 declares `^22.22.2 || ^24.15.0 || >=26.0.0` (`desktop/package-lock.json:2350`). This host's Node 24.14.0 is outside that range. It matters for the resume slice's scripted install and for the Captain's own `desktop/` installs, not for this batch.
- **The host's npm, considered and deferred.** GHSA-mpg7-vg3p-wc3m describes a Windows RCE through npm's own bundled tar during `npm install` of a malicious package. That is the Captain's Node and npm installation, not a repository lock. It belongs to host maintenance, not this issue.
- **Dependabot and a transitive major, recorded.** No Dependabot pull request for desktop's tar exists (`gh pr list --search "tar in:title author:app/dependabot"` shows only #1921, for `/ui`). None is expected while both parents declare `^7`. The comment at `.github/dependabot.yml:3-4`, that a major fix "arrives as its own pull request", describes a direct dependency.
