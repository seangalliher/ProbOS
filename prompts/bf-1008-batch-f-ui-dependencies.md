# BF-1008 batch F — the `ui/` dependency updates: U1 (audit set), U3 (Monaco 0.58), U2 (transformers.js 4.3.2)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29

**One line.** Three lock slices in `ui/`, in the order U1 → U3 → U2, each a re-derived lock with every moved direct dependency pinned exactly, each checked package by package against a named set; U2 is accepted only on the 82-clip bench and a re-recorded progress stream, otherwise it is held at 3.8.1 and U1 and U3 ship alone.

| | |
|---|---|
| Status | Building (the HXI lane builds it while AD-1378 waits for the Captain's answers) |
| Issue | #1881 (stays open for batches A to H). Number: **BF-1008, batch F**. No new AD or BF is allocated (ceiling checked: AD-1378, `scripts/ad_ceiling.py`, 2026-11-29). |
| Ruling | The Architect's read-only ruling (session `4e0d3e88`), recorded as comment 7252888534 on #1881 (the scratch copy `prompts/_bf1008_batchf_ruling.md` is not in the repository). This contract supersedes it where §"Changes from the ruling" says so. |
| Base | `origin/main` = `acdf6f3f2245075794fc5a86eafa0576d8b8e004` (verified 2026-11-29). `ui/package.json` and `ui/package-lock.json` are unchanged since `3e286500` (`git log 3e286500..origin/main -- ui/package*.json` is empty). |
| Dependencies | None in code. The machine is shared with the main lane's gate: the bench (O1) never overlaps a gate. |
| Estimated tests | No new committed tests. Existing suites re-run per slice; one committed fixture is re-recorded (U2). Review aids live outside the repository. |
| Files touched | `ui/package.json`, `ui/package-lock.json` (each slice); `ui/src/components/workstation/MonacoSurface.tsx` (U3, one line); U2: 4 source comment lines, 1 test comment line, the fixture JSON and its loader's header comment; trackers: `PROGRESS.md`, `DECISIONS.md`, `THIRD_PARTY_LICENSES.md`, the ledger pair (generated), this contract. |

---

## Changes from the ruling (decided here)

| # | Ruling said | Now | Reason |
|---|---|---|---|
| C1 | U3: "Nothing else" moves; no code change | U3 also changes **one source line**: `MonacoSurface.tsx:10` imports the worker as `monaco-editor/editor/editor.worker?worker` | monaco 0.58's `package.json` `exports` is `"./*": "./esm/vs/*.js"` (0.55.1 has `"./*": "./*"`, `ui/node_modules/monaco-editor/package.json:44`). The current specifier `monaco-editor/esm/vs/editor/editor.worker` would map to `esm/vs/esm/vs/editor/editor.worker.js`, which does not exist; `esm/vs/editor/editor.worker.js` (293 B) does. `tsc -b` cannot catch it (the `?worker` module is typed by `vite/client`), only `vite build` can. |
| C2 | U2 lock moves: onnxruntime-node "plus its own dependencies" | Named: `onnxruntime-node` 1.21.0 → 1.30.0 swaps `tar ^7.0.1` for `adm-zip ^0.6.0` and takes `global-agent` ^3.0.0 → ^4.1.3 (a **major**), and its nested `onnxruntime-common` 1.21.0 → 1.30.0 | Registry `onnxruntime-node@1.30.0/package.json`; lock `:5140-5150`. The aid allows a major only when named or inside the Node-only subtrees (`onnxruntime-node`, `sharp`), which never reach `ui/dist`. |
| C3 | Bench gated against "the recorded figures" | Latency and WER are gated against a **same-window 3.8.1 baseline** (O1a), run back to back with U2 on the same machine; the #1898 figures are reported beside them | The BF-1011 numbers were measured on 2026-11-28 under unrecorded load (PR #1903: its gate ran 46 minutes against 23.6 on a quiet machine). A same-window A/B removes the load variable. |
| C4 | One push-to-talk session "through the built HXI" | O2 runs the **real seam, real worker and real library** in headless Chromium from the build worktree's dev server with a fake microphone; the built bundle is proven by the bench (it drives the built worker) and by the Captain's live check | Driving the built HXI to a voice surface needs a backend; the vessel is out of bounds and there is no stub backend for the profile surfaces. The dev-served seam covers what the bench does not (main-thread wiring with the real library). The gap (built main-thread chunk) is named in Risks. |
| C5 | The `THIRD_PARTY_LICENSES.md` entry is part of U2 | The entry ships **in either outcome**, with the version that ships | The register gap exists at 3.8.1 too: 3.8.1 also depends on `sharp ^0.34.1` with LGPL libvips (`package-lock.json:1044`, `:5796-5838`). |
| C6 | Five comment lines to update | Seven: also `transformersStt.ts:6` and `transformersWorker.ts:32`, plus the fixture JSON's `source` field | `Grep "3\.8\.1|v3"` in `ui/src` (Verified). |
| C7 | Captain: "rebuild `ui/dist`" | Captain: `npm ci` (with `ONNXRUNTIME_NODE_INSTALL_CUDA=skip`) **then** `npm run build` | The dependencies change, so the vessel checkout's `node_modules` must follow the lock. |
| C8 | Risk: what `onnxruntime-node` 1.30.0 downloads on Windows | Closed: with `ONNXRUNTIME_NODE_INSTALL_CUDA=skip` and `ONNXRUNTIME_NODE_INSTALL` unset, `script/install.js` exits 0 before any platform or feed logic | `unpkg.com/onnxruntime-node@1.30.0/script/install.js` (`if (INSTALL_FLAG === false) process.exit(0)`), with the ruling's `parseInstallFlag` reading. M3 still records the install log. |
| C9 | U1 set: re-run the dry run if main moved | `npm` was denied to me under the bridge, so I could not re-run it. **The inputs did not move** (no change to `ui/package*.json` since `3e286500`), so the ruling's 46 changed / 1 removed / 0 added stands as the oracle; only registry or advisory drift can change it. M0 re-runs the dry run and records it; M1 compares npm's own counts to it. |
| C10 | Node ≥ 20.9 on "the build and vessel machines" | Checked once in M0: they are the same machine (the vessel runs from `D:\ProbOS` on this host) | `node --version` must print v20.9.0 or later. |

Nothing here needs the Captain.

---

## Problem

#1881 batch F covers the `ui/` npm advisories. Their state on main (`acdf6f3f`):

- **Audit-fixable set (U1).** Bot PRs #1914 (protobufjs 7.6.0 → 7.6.6), #1915 (@babel/core 7.29.0 → 7.29.16), #1916 (undici 7.24.3 → 7.30.2), #1917 (vitest 4.1.0 → 4.1.11), #1918 (nanoid 3.3.11 → 3.3.20), #1919 (vite 6.4.1 → 6.4.6), #1921 (tar 7.5.15 → 7.5.24), and the non-major part of #1913 (dompurify 3.4.11 → 3.5.0, @xmldom/xmldom 0.8.15, baseline-browser-mapping 2.11.40, browserslist 4.29.6, fflate 0.8.3 and 0.6.11, postcss 8.5.34, source-map-js 1.2.4). Lock today: `package-lock.json:137` (@babel/core 7.29.0), `:3538` (dompurify 3.4.11), `:5030` (nanoid 3.3.11), `:5445` (protobufjs 7.6.0), `:6022` (tar 7.5.15), `:6331` (undici 7.24.3), `:6517` (vite 6.4.1), `:6592` (vitest 4.1.0).
- **#1913 is never merged.** Its `package.json` also moves `@huggingface/transformers` to ^4.3.2 and `monaco-editor` to ^0.58.0 without naming them (ruling §4); `.github/dependabot.yml:5-6` already says a bot PR is queue input.
- **Monaco (U3).** `monaco-editor` 0.55.1 (`:4995`) pins `dompurify` 3.2.7 exactly (nested, `:5005`). 0.58.0 pins 3.4.17 and adds `@vscode/diff` 0.0.2-145.
- **transformers.js and sharp (U2).** `@huggingface/transformers` 3.8.1 (`:1035-1045`) depends on `sharp ^0.34.1` (0.34.5, `:5796`), `onnxruntime-node 1.21.0` (`:5129`) and pins `onnxruntime-web 1.22.0-dev.20250409-89f8206ba4` (nested, `:1053`). sharp's advisory needs 0.35.x, which only transformers 4.3.x allows (`^0.35.4`).
- **The top-level `onnxruntime-web` 1.19.2** (`:5152`) is a separate direct dependency used by `silero-vad.ts:40` and `wakeWord.ts:279`. No slice may move it.

## Solution

Three slices, one batch, one canonical broad gate (ruling §5). Each slice:

1. regenerates the lock on top of the previous slice's commit (never a hand merge, never a bot's lock);
2. pins every direct dependency it moves exactly in `package.json` (`--save-exact`), equal to the lock; leaves unmoved carets alone; adds no `overrides`;
3. passes the **lock-diff aid** (below): every changed lock entry is listed, and the stop rules are executed, not eyeballed;
4. passes its focused checks and one Diff Reviewer round, then is committed locally by the orchestrator.

U2 goes last so that a failure holds U2 alone (the §"U2 decision tree").

**Rejected, one line each.**
- Merge the bot PRs: their locks come from Dependabot's own resolution, and #1913 hides two majors.
- `overrides` to force sharp 0.35 under transformers 3.8.1: hides a range conflict and must be removed later (ruling §1, option 3).
- `overrides` to a stable onnxruntime-web: pairs runtime JS and wasm that upstream never shipped (ruling §1).
- A committed lock-diff test: a review aid for one batch; the repository gains nothing from carrying it (follow-up F9 decides whether the bench harness should be committed).

---

## Roles, paths and placeholders

| Placeholder | Value |
|---|---|
| `$WT` | The build worktree, `D:\ProbOS-worktrees\bf1008f-ui` (created in M0). |
| `$S` | The HXI lane's session folder plus `files\hxi\bf1008f` (the orchestrator gives the Builder the absolute path). Outside every checkout. |
| `$AIDS` | `$S\aids\bf1008f_aids.py` — the review aid, text in Appendix A. **Not a repository file.** |
| `$RUN` | `$S\runs` — every recorded output (dry runs, audits, lock-diff tables, logs, bench raw output). |
| `$BENCH` | `$WT\ui\test-results\bf1008f-bench` — a disposable working copy of the BF-1011 bench harness and the two dist snapshots, ignored by git (`.gitignore:64` `ui/test-results/`). |
| `$PY` | `d:/ProbOS/.venv/Scripts/python.exe` (always with `-I` for the aid). |

| Who | Runs |
|---|---|
| **Builder** | Worktree setup, every `npm` install and audit, every edit, `npx tsc -b`, `npm run test` (full vitest, ~383 files), the named vitest files, `npm run build`, the two Playwright suites (`issue1369`, `issue1370`), the Monaco browser check, the aid (lock-diff, chunks, scan-dist, fixture-write, fixture-check, selftest), the focused pytest pair in M4 (only when the orchestrator confirms no gate runs), the mutation rows. Stages; does not commit. |
| **Orchestrator** | Diff Reviewer round per slice and the local commit after it; O1 (fixture re-record and the 82-clip bench) and O2 (the push-to-talk session) in a window with **no gate running on this machine from either lane**; the canonical broad gate once, after the last commit and a base merge; push, PR, bot-PR retirement comments, the follow-up issue. |
| **Captain** | After merge: `npm ci` + `npm run build` in the vessel checkout, hard-reload, the five-minute live check. No vessel restart. |

**Never** in this batch: `npm audit fix --force`; a build in `D:\ProbOS\ui\dist`; the default `playwright.config.ts` (it has no `outputDir`, so Playwright would empty `ui/test-results/` and delete `$BENCH`); `pytest` while a gate runs; `git stash` (shared stack; use the patch file in M3 instead).

Every `npm` command that can install runs with `ONNXRUNTIME_NODE_INSTALL_CUDA=skip` set, as CI does (`.github/workflows/ci.yml:184-187`). In PowerShell: `$env:ONNXRUNTIME_NODE_INSTALL_CUDA = 'skip'` once per shell, and `Remove-Item Env:ONNXRUNTIME_NODE_INSTALL -ErrorAction SilentlyContinue`.

---

## M0 — build setup and baseline (Builder; budget ≤ 60 tool calls)

1. `git fetch origin` then `git worktree add D:\ProbOS-worktrees\bf1008f-ui -b fix/bf-1008-batch-f-ui-20261129 origin/main`. Record `git -C $WT rev-parse HEAD` as **BASE**. If BASE is not `acdf6f3f`, run `git -C $WT log --oneline acdf6f3f..HEAD -- ui/package.json ui/package-lock.json`: a non-empty result is a **stop** (the oracle in C9 no longer holds; return to the Architect for a re-derive).
2. Copy this contract into `$WT\prompts\` (it is committed in C4). Create `$S\aids`, `$RUN`; write Appendix A to `$AIDS` byte for byte.
3. `$PY -I $AIDS selftest` → expected last line `selftest: 14 of 14 passed`, exit 0. (Mutation row MR1.)
4. `node --version` → v20.9.0 or later (sharp 0.35.6's `engines`). Record it. Below 20.9 is a stop for U2 only.
5. In `$WT\ui`: `npm ci` → exit 0. Record the summary line.
6. Baseline, each recorded in `$RUN\m0-*.txt`:
   - `npm run test` → record `Test Files N passed (N)` and `Tests M passed | K skipped (…)` exactly. These are **the counts every later slice must equal** (no new tests are added; any change in either count is a stop to explain).
   - `npx tsc -b` → exit 0, no output.
   - `npx playwright test --config playwright.issue1369.config.ts` → all passed; record the count.
   - `npx playwright test --config playwright.issue1370.config.ts` → all passed (desktop and mobile projects); record the count.
   - `npm run build` → exit 0. Then `$PY -I $AIDS chunks --dist $WT\ui\dist --write $RUN\chunks-base.txt` and `$PY -I $AIDS scan-dist --dist $WT\ui\dist` → `sharp markers: 0`, one `transformersWorker-*.js` listed (record its sha256), exit 0.
   - Mutation row MR5: `$PY -I $AIDS scan-dist --dist $WT\ui\dist --expect-ort-template` → **exit 1** (the 3.8.1 worker loads its wasm from `@huggingface/transformers@3.8.1/dist/`, not from an `onnxruntime-web@` URL). This proves the U2 check discriminates. If it exits 0 (the string occurs elsewhere in the 3.8.1 bundle), record that; M3's template check then counts only together with O1b's request log showing the wasm fetched from `cdn.jsdelivr.net/npm/onnxruntime-web@1.31.0-dev`.
   - Checker sanity: save the current fixture, `git -C $WT show BASE:ui/src/__tests__/fixtures/bf1011_progress_stream_whisper_small.json`, as `$RUN\fixture-3.8.1.json` (shell redirection), then `$PY -I $AIDS fixture-check --file $RUN\fixture-3.8.1.json` → **exit 0** (the known-good 3.8.1 stream passes). Exit 1 is a stop: the checker is wrong; return to the Architect.
   - Snapshot for the bench: copy `$WT\ui\dist` to `$BENCH\dist-base` (`Copy-Item -Recurse`).
   - `npm audit --json` → save as `$RUN\m0-audit.json`. Record each entry of `vulnerabilities` as name, severity, `isDirect`, `via` (names or advisory URLs), `fixAvailable`. **Confirm** (ruling §1): `@huggingface/transformers` has `via` containing `"sharp"`; `monaco-editor` has `via` containing `"dompurify"`. If either is not so, record it; it is not a stop.
   - `npm audit fix --dry-run --json` → save as `$RUN\m0-dryrun.json`. Expected `added 0, removed 1, changed 46` (the ruling's set, C9). A different count is recorded with its cause (registry drift: a newer patch published since 2026-11-29 08:00 UTC, or a new advisory) and is not by itself a stop; M1 compares npm's real run against **this** record.
   - `git -C $WT status --porcelain` → empty (the dry run and audits write nothing).
7. Bench harness copy: `Copy-Item -Recurse <session>\files\hxi\bf1011\bench $BENCH\harness` (the BF-1011 harness, referenced as `files/hxi/bf1011/bench` on #1898, comment "BF-1011 measurement table"). It lives under `ui/` so that its imports resolve to `ui/node_modules` (Playwright). Prove it is ignored: `git -C $WT check-ignore -v ui/test-results/bf1008f-bench/harness/run_bench.mjs` → prints `.gitignore:64:ui/test-results/` and the path. `git -C $WT status --porcelain` → still empty.

**M0 output:** BASE, node version, the vitest and Playwright counts, the residual audit set, the dry-run counts, the worker sha256, MR1 and MR5 results.

---

## M1 — U1, the audit-fix set (Builder; budget ≤ 90 tool calls)

1. In `$WT\ui`: `npm audit fix --json` (never `--force`) → save `$RUN\m1-auditfix.json`.
2. **Oracle:** npm's `added`/`removed`/`changed` in `m1-auditfix.json` must equal `m0-dryrun.json` (the aid does this with `--npm-oracle`/`--npm-actual`; if npm's JSON lacks the three keys, the aid says so and the Builder compares the printed summaries and records both).
3. For each **direct** dependency whose lock version moved (expected candidates: `dompurify`, `vite`, `vitest`; read `npm ls --depth=0` to confirm), pin it exactly at the lock's version in one command, e.g. `npm install --save-exact dompurify@3.5.0 vite@6.4.6 vitest@4.1.11` (use the versions the lock holds, which may be newer patches than the bots').
4. `npm ci` (proves the lock installs as written).
5. Lock-diff: `$PY -I $AIDS lockdiff --repo $WT --base BASE --slice U1 --audit-before $RUN\m0-audit.json --npm-oracle $RUN\m0-dryrun.json --npm-actual $RUN\m1-auditfix.json` → save as `$RUN\m1-lockdiff.md`. **Exit 0 required.** The table is the slice's deliverable (it goes in the PR).
6. Bot comparison: the aid prints a `BOT` line per bot package. For each, record ours vs the bot's target (Problem list). Every difference gets one line of cause (usually "a newer patch exists" or "already satisfied"); a bot package we did not move at all gets its cause too.
7. Checks, each recorded:
   - `npm run test` → counts equal M0's.
   - `npx tsc -b` → exit 0.
   - `npx playwright test --config playwright.issue1369.config.ts` → equal to M0.
   - `npm run build` → exit 0; `$PY -I $AIDS chunks --dist $WT\ui\dist --expect $RUN\chunks-base.txt` → exit 0 (the chunk-name set is unchanged); `scan-dist` → `sharp markers: 0`.
   - `npm audit --json` → `$RUN\m1-audit.json`. **Expected residual:** exactly the M0 entries that `npm audit fix` could not fix without `--force`: `@huggingface/transformers`, `sharp`, `monaco-editor` (and its nested `dompurify` node, if reported as its own entry). Any other residual entry is a stop; an entry that cleared but was not expected to is a note.
8. Stage `ui/package.json` and `ui/package-lock.json` only. `git diff --cached --stat`: two files. Hand over to the orchestrator for the review round and commit **C1** (subject below).

---

## M2 — U3, Monaco 0.58.0 (Builder; budget ≤ 100 tool calls)

Base: C1 (`git rev-parse HEAD` → **C1**).

1. `npm install --save-exact monaco-editor@0.58.0` → `package.json:24` becomes `"monaco-editor": "0.58.0"`.
2. `npm ci`.
3. Evidence for C1-change (and mutation row MR2): **before** editing the source, `npm run build` → expected **failure** resolving `monaco-editor/esm/vs/editor/editor.worker` (record the error text). If it builds, record that and still make the edit below (the new specifier is the one 0.58's `exports` supports), then re-run.
4. Edit `ui/src/components/workstation/MonacoSurface.tsx`:

   ```
   <<<<<<< SEARCH
   import * as monaco from 'monaco-editor';
   import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker';

   // eslint-disable-next-line @typescript-eslint/no-explicit-any
   =======
   import * as monaco from 'monaco-editor';
   // monaco-editor 0.56+ exports "./*" as "./esm/vs/*.js", so the worker is "monaco-editor/editor/editor.worker".
   import EditorWorker from 'monaco-editor/editor/editor.worker?worker';

   // eslint-disable-next-line @typescript-eslint/no-explicit-any
   >>>>>>> REPLACE
   ```

   Nothing else in the file changes. If the build then fails on any other monaco import, that is a stop: hold U3 (§"Holding U3").
5. Lock-diff: `$PY -I $AIDS lockdiff --repo $WT --base C1 --slice U3 --audit-before $RUN\m1-audit.json` → `$RUN\m2-lockdiff.md`, **exit 0**. Expected rows, exactly: `node_modules/monaco-editor` 0.55.1 → 0.58.0; `node_modules/monaco-editor/node_modules/dompurify` 3.2.7 → 3.4.17; `node_modules/@vscode/diff` added 0.0.2-145. `marked` stays 14.0.0.
6. Checks:
   - `npm run test` → equal to M0; `npx tsc -b` → exit 0.
   - `npx playwright test --config playwright.issue1370.config.ts` → equal to M0 (`agent-telemetry.spec.ts:149-160` admits only same-origin `/monaco-editor/` `.js` workers; `:177-180` aborts `.wasm`).
   - `npm run build` → exit 0. `chunks --dist … --write $RUN\chunks-u3.txt`, then compare by hand with `chunks-base.txt`: a new or renamed chunk is recorded (expected at most an editor-worker rename); a vanished `monaco-vendor` chunk is a stop. `scan-dist` → record any `.wasm` it lists. If a `.wasm` is emitted (from `@vscode/diff`), run `$PY -c "import mimetypes;print(mimetypes.guess_type('a.wasm'))"` → must print `('application/wasm', None)`, because `api.py:405-438` serves `ui/dist` through `StaticFiles`.
   - **Monaco in a browser** (vitest mocks the editor: `CodeWorkstation.test.tsx:7`, `WorkstationPanel.test.tsx:21-26`). Throwaway harness under `$BENCH\monaco\` (ignored): an `index.html` and `main.tsx` that render the real `MonacoSurface` (`import MonacoSurface from '../../../src/components/workstation/MonacoSurface'`) with `value="const x: number = 1;\n"`, `language="typescript"`, `readOnly={false}`, `onChange={(v) => { (window as any).__value = v; }}` in a 800×600 box; build it with `npx vite build --config $BENCH\monaco\vite.config.ts` (root `$BENCH\monaco`, `plugins: [react()]`, `outDir` `$BENCH\monaco\dist`), serve it with `npx vite preview --config $BENCH\monaco\vite.config.ts --port 5191 --strictPort`, and drive it with a one-file Playwright script (headless Chromium). **Pass:** `.monaco-editor` is visible; at least two distinct `mtk*` token classes appear in `.view-lines` (highlighting); after clicking into the editor and typing `abc`, `window.__value` contains `abc`; exactly one or more `Worker` is created and every worker URL has the page's origin; no request leaves the origin (route `**/*` and record non-origin URLs: must be none); no `console` error and no `pageerror`. Record the worker URL and the console log.
   - `npm audit --json` → `$RUN\m2-audit.json`. **Expected residual:** M1's residual minus `monaco-editor` (and its nested `dompurify` node): only `@huggingface/transformers` and `sharp` (and their `@img/*` nodes if listed). Anything else is a stop.
7. Stage `ui/package.json`, `ui/package-lock.json`, `MonacoSurface.tsx`. Hand over for review and **C2**.

---

## M3 — U2, transformers.js 4.3.2: install and edits (Builder; budget ≤ 120 tool calls)

Base: C2 (`git rev-parse HEAD` → **C2**).

1. `npm install --save-exact @huggingface/transformers@4.3.2` → save the full console output as `$RUN\m3-install.log`. Confirm in the log that `onnxruntime-node`'s postinstall ran and downloaded nothing (no URL, no "Downloading"). An install failure triggers H1 (decision tree).
2. `npm ci` → log `$RUN\m3-ci.log`.
3. Confirm the resolution: `npm ls @huggingface/transformers onnxruntime-web onnxruntime-common onnxruntime-node sharp` → transformers 4.3.2; nested `onnxruntime-web@1.31.0-dev.20260914-8d85527a0`; top-level `onnxruntime-web@1.19.2` **unchanged**; `onnxruntime-node@1.30.0`; `sharp@0.35.x` (expect 0.35.6).
4. Lock-diff: `$PY -I $AIDS lockdiff --repo $WT --base C2 --slice U2 --audit-before $RUN\m2-audit.json` → `$RUN\m3-lockdiff.md`, **exit 0**. Expected rows (names; versions as resolved):
   - `@huggingface/transformers` 3.8.1 → 4.3.2 (direct, major, named);
   - nested `@huggingface/transformers/node_modules/onnxruntime-web` → 1.31.0-dev.20260914-8d85527a0, nested `…/onnxruntime-common` → the 1.31.0-dev it pins (#1913 resolved 1.31.0-dev.20260911-2a43ec07e), and any nested ORT-web dependency that moves (e.g. `flatbuffers`);
   - `onnxruntime-node` 1.21.0 → 1.30.0; its nested `onnxruntime-common` 1.21.0 → 1.30.0;
   - `global-agent` 3.x → 4.x (major, Node-only) and any of its own dependencies; `adm-zip` added; `tar` removed if nothing else needs it;
   - `@huggingface/jinja` 0.5.9 → ≥ 0.5.10; `@huggingface/tokenizers` 0.2.x added;
   - `sharp` 0.34.5 → 0.35.x; every `@img/sharp-*` to the same 0.35.x (added or removed platform packages allowed); `@img/sharp-libvips-*` 1.2.4 → 1.3.x; sharp's `@img/colour`, `detect-libc`, `semver` if they move.
   - **Stops the aid enforces:** top-level `onnxruntime-web` / `onnxruntime-common`, `monaco-editor` or top-level `dompurify` moved; any change outside `@huggingface/transformers`' dependency subtree; any change to a package that another direct dependency also reaches; a major that is neither named nor inside the `onnxruntime-node` / `sharp` subtrees; any new install script; a non-registry URL; an integrity change without a version change. A U2 lock-diff stop triggers H1.
5. Edits (comments only; no logic). Each SEARCH is unique in its file.

   `ui/src/audio/transformersStt.ts`:
   ```
   <<<<<<< SEARCH
    * deleted, CDN dead, npm package incomplete). Uses ``@huggingface/transformers``
    * v3 ``pipeline('automatic-speech-recognition', 'Xenova/whisper-tiny.en')``
   =======
    * deleted, CDN dead, npm package incomplete). Uses ``@huggingface/transformers``
    * v4 ``pipeline('automatic-speech-recognition', 'Xenova/whisper-tiny.en')``
   >>>>>>> REPLACE
   ```
   ```
   <<<<<<< SEARCH
   // BF-1011 R1: copied from isValidHfModelId in @huggingface/transformers 3.8.1 (src/utils/hub.js);
   =======
   // BF-1011 R1: copied from isValidHfModelId in @huggingface/transformers 3.8.1 (src/utils/hub.js),
   // unchanged in 4.3.2 (src/utils/hub/constants.js and src/utils/hub/utils.js);
   >>>>>>> REPLACE
   ```

   `ui/src/audio/transformersWorker.ts`:
   ```
   <<<<<<< SEARCH
    * Self-contained Web Worker that owns the @huggingface/transformers v3
   =======
    * Self-contained Web Worker that owns the @huggingface/transformers v4
   >>>>>>> REPLACE
   ```
   ```
   <<<<<<< SEARCH
   // transformers.js v3 `pipeline()` has heavily overloaded signatures that
   =======
   // transformers.js v4 `pipeline()` has heavily overloaded signatures that
   >>>>>>> REPLACE
   ```

   `ui/src/audio/whisperLoader.ts`:
   ```
   <<<<<<< SEARCH
    * ``./transformersWorker.ts`` (@huggingface/transformers v3). This file
   =======
    * ``./transformersWorker.ts`` (@huggingface/transformers v4). This file
   >>>>>>> REPLACE
   ```

   `ui/src/__tests__/transformersStt.bf1011.test.tsx`:
   ```
   <<<<<<< SEARCH
       // BF-1011 R1: transformers.js 3.8.1 isValidHfModelId rejects these; they must not reach pipeline().
   =======
       // BF-1011 R1: transformers.js isValidHfModelId (3.8.1, unchanged in 4.3.2) rejects these; they must not reach pipeline().
   >>>>>>> REPLACE
   ```

   The fixture loader's header (`ui/src/__tests__/fixtures/bf1011ProgressStream.ts:1`) and the fixture JSON change in M4, with the re-recorded stream.
6. If `npx tsc -b` fails on a transformers type: a **type-only** fix inside `transformersWorker.ts` (the `_AsrPipelineFactory` cast at `:32-43` or the options cast at `:167`) is in scope and is the only one. Any other type failure, or one that needs a runtime change, triggers H1.
7. Checks with the **old** fixture (it is producer data replayed into a mocked library, so it stays valid until M4 replaces it):
   - `npm run test` → equal to M0.
   - `npx tsc -b` → exit 0.
   - `npx playwright test --config playwright.issue1369.config.ts` → equal to M0.
   - `npm run build` → exit 0. `chunks … --write $RUN\chunks-u2.txt` and compare with `chunks-u3.txt` (record differences; the worker is built separately, so the main-thread chunk set is expected to be unchanged). `$PY -I $AIDS scan-dist --dist $WT\ui\dist --expect-ort-template` → **exit 0**: `sharp markers: 0`, and the `transformersWorker-*.js` bundle contains `onnxruntime-web@` and `cdn.jsdelivr.net`. Record the worker's sha256 and size.
   - Copy `$WT\ui\dist` to `$BENCH\dist-u2`.
   - `npm audit --json` → `$RUN\m3-audit.json`. **Expected residual:** the M0 set minus every U1, U3 and U2 target, i.e. no entry for `@huggingface/transformers`, `sharp`, `monaco-editor` or any U1 package. Any entry left is a stop (H1 if it is a transformers/sharp entry; otherwise a note for the follow-up issue).
8. Save the candidate outside the repository: `git -C $WT diff > $S\u2-candidate.patch` (the shell's redirection; this is the record and the restore point, instead of a stash). Do **not** stage yet. Hand over to the orchestrator for O1 and O2.

---

## O1 and O2 — orchestrator acceptance runs (gate-free window)

Run only when no `scripts/run_test_gate.py` (either lane) and no other CPU-heavy job runs on this machine. Raw output to `$RUN\bench\`. Nothing here edits `$WT`'s tracked files.

### O1a — same-window 3.8.1 baseline
The harness at `$BENCH\harness`, exactly as the BF-1011 `-5301` runs were invoked (non-isolated, single-threaded: no COOP/COEP), pointed at `$BENCH\dist-base`. **Warm** only (models cached), tiny.en, base.en, small.en: the 82 clips once and the latency set as BF-1011 ran it (six ~3 s clips × three passes). Record per model: failed count, aggregate WER, median and p90 latency.

### O1b — U2 cold, then warm
Same harness, pointed at `$BENCH\dist-u2`.
- **Cold:** a fresh browser profile (empty Cache API). Load tiny.en, base.en, small.en; record first-load bytes and time per model, separately for the new ONNX Runtime wasm download (about 25 MB, from `cdn.jsdelivr.net/npm/onnxruntime-web@1.31.0-dev…/dist/`). During the small.en cold load, **record the raw progress stream** exactly as BF-1011 recorded `bf1011_progress_stream_whisper_small.json` (the worker's `progress` messages with `t`, ending with the worker's own `ready`), and save it as `$RUN\bench\u2-small-cold-progress.raw.json` (a JSON array or `{ "events": [...] }`).
- **Warm:** the same as O1a.

### O1c — medium.en (record, not a requirement for success)
One cold load and the 82 clips. Record whether it transcribes. If any job fails, **every** failing job's final worker message must be `{"type":"complete","outcome":"error","reason":"inference"}` (the BF-1011 contract the HXI turns into `inference-failed` and a worker retirement). A failing job without `reason:'inference'` triggers H1.

### O1 pass rule (all of these, per model tiny.en, base.en, small.en)
1. U2 warm `failed` = 0.
2. U2 warm WER ≤ O1a WER + 1.0 point (absolute).
3. No clip that O1a transcribed to non-empty text is empty under U2.
4. U2 warm median and p90 ≤ 1.15 × O1a's. Between 1.15 and 1.30: rerun U2 warm once; still above 1.15 fails. Above 1.30 fails.
5. U2 cold load completes for each model, and in the recorded stream the HXI's load fraction (as `_trackLoad` computes it: the M4 fixture-check and suites prove it) rises monotonically, stays ≤ 0.99 until the worker's `ready`, then is `ready`. Cold time is recorded, not gated.
6. Report O1a beside the #1898 figures (tiny 1.5 s / 7.7 %, base 3.0 s / 6.1 %, small 10.2 s / 3.2 %). If O1a's latency is above 1.15 × those figures, the machine was loaded: record it; the gate is still U2 vs O1a.

Fail → H2.

### O2 — one real push-to-talk session (real seam, real worker, real library)
- Server: `npx vite --config vite.issue1369.config.ts` in `$WT\ui` with `PROBOS_ISSUE1369_PORT=5192` (a plain dev config: `vite.issue1369.config.ts:9-18`).
- Browser: Playwright headless Chromium with `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream --use-file-for-fake-audio-capture=<clip>.wav` (a ~3 s clip from the bench corpus whose reference text is known; the WAV must be 16-bit PCM). Fresh profile.
- Page script: follow the pattern of `ui/e2e/meeting-avatars.spec.ts:81-145` (route `**/api/**`; `import('/src/audio/voiceActivity.ts')` and `import('/src/audio/transformersStt.ts')`), with three differences: **no** `_setTransformersWorkerOverride` (the real worker from `transformersStt.ts:316-320`), **no** Silero route stub (the real VAD), and `/api/voice/health` answering `{"engine":"transformers","model":"Xenova/whisper-base.en"}` (`_classifyHealth`, `transformersStt.ts:338-346`), so the configured-model path is exercised, not the default. The script is throwaway, under `$BENCH\ptt\`, run with its own config (`testDir` there, `outputDir` `$BENCH\ptt\out`).
- **Pass:** status goes `resolving` → `loading` (fraction non-null, non-decreasing, ≤ 0.99) → `ready` with `model: 'Xenova/whisper-base.en'`; one final transcript, non-empty, with WER on that clip no worse than O1b's warm result for it; disarm; re-arm: `ready` again with no model file fetched over the network (served from the Cache API); a second transcript. Every worker URL is same-origin; non-origin requests are only `GET`s to the Hugging Face hub and `cdn.jsdelivr.net` (no request body: the privacy invariant, `transformersWorker.ts:21-24`); no `pageerror`. Save the console log and the request list.

Fail → H3.

---

## M4 — U2 acceptance: fixture, suites, trackers (Builder; budget ≤ 110 tool calls)

Only after O1 and O2 pass. Base: the M3 working tree on C2.

1. Fixture: `$PY -I $AIDS fixture-write --raw $RUN\bench\u2-small-cold-progress.raw.json --old $RUN\fixture-3.8.1.json --out $WT\ui\src\__tests__\fixtures\bf1011_progress_stream_whisper_small.json --source "transformers.js 4.3.2 (@huggingface/transformers) progress_callback events, model Xenova/whisper-small.en, recorded in Chromium by the shipped worker, decimated"`. It keeps the old `note`, keeps every event whose status is not `progress` or `progress_total`, and decimates those two per file (first, last, each 5 % step).
2. `$PY -I $AIDS fixture-check --file <the new fixture>` → exit 0. It verifies the ruling's §3 properties: statuses ⊆ {initiate, download, progress, done, ready, progress_total} and include initiate, progress, done, ready; `progress` in 0..100; `loaded`/`total` non-negative numbers, ONNX totals ≥ 1 MB (bytes, not percent); every ONNX file's first event has `loaded < total` and a constant `total`; non-ONNX `progress` events have `loaded == total`; exactly two ONNX files; the last two events are the library's `ready` (with `task` and `model`, **no** `name`) and the worker's `ready` (with `name`). Exit 1 triggers H4.
3. Edit `ui/src/__tests__/fixtures/bf1011ProgressStream.ts`:
   ```
   <<<<<<< SEARCH
   // BF-1011 A2: the recorded transformers.js 3.8.1 load of Xenova/whisper-small.en (producer values).
   =======
   // BF-1011 A2: the recorded transformers.js 4.3.2 load of Xenova/whisper-small.en (producer values).
   >>>>>>> REPLACE
   ```
4. Focused vitest with the new fixture: `npx vitest run src/__tests__/transformersStt.bf1011.test.tsx src/__tests__/transformersStt.bf301.test.tsx src/__tests__/ProfileChatTab.bf301.test.tsx src/__tests__/voiceE2E.smoke.test.tsx src/components/perception/__tests__/CameraLiveIndicator.bf1011.test.tsx` → all pass, **no test file changed except the one comment line in M3**. Then `npm run test` → equal to M0. Failure triggers H4.
5. Mutation row MR3: in the new fixture, add `"name": "Xenova/whisper-small.en"` to the second-last event (the library's `ready`); run `npx vitest run src/__tests__/transformersStt.bf1011.test.tsx` → **must fail** (the `0.99` assertion at `transformersStt.bf1011.test.tsx:520`); restore with `$PY -I $AIDS fixture-write …` again (same command as step 1) and re-run → pass. Record both.
6. Mutation row MR4: `fixture-check` on a copy of the new fixture (outside the repo, `$RUN\mr4.json`) with one ONNX `progress` set to 150 → exit 1. Record.
7. `npx tsc -b` → exit 0; `npm run build` → exit 0; `scan-dist --expect-ort-template` → exit 0.
8. Stage U2: `ui/package.json`, `ui/package-lock.json`, `transformersStt.ts`, `transformersWorker.ts`, `whisperLoader.ts`, `transformersStt.bf1011.test.tsx`, `bf1011ProgressStream.ts`, `bf1011_progress_stream_whisper_small.json`. `git diff --cached --stat`: the lock is the only file that may exceed 200 deletions (expected: the sharp platform packages); any other file over 200 deletions is a stop. Hand over for review and **C3**.
9. Trackers (§Tracking), staged after C3 is committed, for review and **C4**: `PROGRESS.md`, `DECISIONS.md`, `THIRD_PARTY_LICENSES.md`, `prompts/bf-1008-batch-f-ui-dependencies.md`, then the ledger: `$PY -P scripts/gen_ad_ledger.py`, then `$PY -P scripts/gen_ad_ledger.py --check` → exit 0; stage `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` as generated (never edited by hand). Focused pytest, **only after the orchestrator confirms no gate runs**: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad705a_offline_stt_config.py tests/test_ad1184_ad_ledger.py -q -n 0` → all pass.

Then the orchestrator: merge `origin/main` into the branch if it moved (regenerate the ledger after the merge, never resolve it by hand), run the canonical broad gate once — `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1008-batch-f --receipt logs/gates/bf-1008-batch-f.receipt.json` — and push after it is green.

---

## U2 decision tree (no question needed)

| Trigger | When | Action |
|---|---|---|
| **H1** | M3: install fails; lock-diff exits 1; a non-type-only `tsc` failure; the old-fixture suites fail; `scan-dist --expect-ort-template` exits 1; a transformers/sharp entry stays in `npm audit`. O1c: a failing medium.en job lacks `reason:'inference'`. | Hold U2. |
| **H2** | O1 pass rule fails (after the one permitted latency rerun). | Hold U2. |
| **H3** | O2 fails. | Hold U2. |
| **H4** | M4: `fixture-check` exits 1, or a BF-1011/BF-301/voice suite fails with the new fixture (so `_validProgress`, `_trackLoad` or `MODEL_ID_PATTERN` would need a code change). | Hold U2. |

**Holding U2, exactly:**
1. In `$WT`: `git checkout C2 -- ui/package.json ui/package-lock.json ui/src` (C2 is U3's commit; this discards every U2 edit, which stays recorded in `$S\u2-candidate.patch`). `git status --porcelain` → empty.
2. `npm ci`; `npm run test` → equal to M0; `npx tsc -b` → exit 0; `npm run build` → exit 0. (U1 + U3 are now the candidate.)
3. Record in `$RUN\u2-held.md`: the trigger (H1–H4), the evidence (numbers, the failing test or stop line), and the residual `npm audit` set on C2.
4. Trackers are written in their **held** form (§Tracking), and the `THIRD_PARTY_LICENSES.md` entry names transformers.js **3.8.1** and sharp **0.34.5** (C5).
5. The PR reads "U2 held" (§PR text). The two alerts (transformers via sharp; sharp) **stay open, not dismissed**, with the reason: sharp is used only by transformers.js's Node build, which ProbOS never runs; `ui/dist` has no libvips or `@img/sharp` code (M0 and M3 `scan-dist`, 0 markers).
6. The follow-up issue gets an item "re-attempt transformers.js 4.x" with the trigger and the evidence. No new BF number is needed for it now.

**U1 and U3 still ship.** They are committed before U2 starts and nothing in U2 changes them.

**Holding U3** (only if M2's build fails on a monaco import other than the worker line, or the Monaco browser check fails): `git checkout C1 -- ui/package.json ui/package-lock.json ui/src`; `npm ci`; U2 then runs on C1 instead of C2 (every "C2" above reads "C1"); the monaco alert stays open with the failure recorded; the PR says "U3 held".

---

## Tests (what runs, what must not change)

- **No test logic changes.** The only test-file edits are the comment at `transformersStt.bf1011.test.tsx:309` (U2) and the re-recorded fixture with its loader's header comment (U2).
- Per slice: full vitest (`npm run test`) with counts equal to M0's; `npx tsc -b`; `npm run build`; issue1369 (U1, U2); issue1370 (U3).
- U2 focused vitest files: `transformersStt.bf1011.test.tsx`, `transformersStt.bf301.test.tsx`, `ProfileChatTab.bf301.test.tsx`, `voiceE2E.smoke.test.tsx`, `CameraLiveIndicator.bf1011.test.tsx`.
- Browser proofs: the Monaco check (M2), O2 (U2), the bench (O1).
- Focused pytest in M4: `tests/test_ad705a_offline_stt_config.py` (its `whisper.cpp` and `OpenAI Whisper` windows, `:47-65`) and `tests/test_ad1184_ad_ledger.py`.

### Mutation rows (dependency slices have few)

A version bump has no production line to mutate; what replaces mutants is (a) the aid's self-test with planted lock defects, (b) discrimination checks run against known-bad inputs, and (c) a fixture mutant that proves the re-recorded stream still feeds the BF-1011 assertions.

| Row | Mutation | Run | Expected |
|---|---|---|---|
| MR1 | 11 planted defects in the aid (Appendix A `CASES`): unnamed major, caret pin, non-registry URL, integrity-only change, new install script, added `overrides`, a frozen path in U1 and in U2, an unnamed U3 row, a change outside the transformers subtree, an unnamed U2 major (each must STOP); plus 3 clean cases, one per slice (each must not) | `selftest` (M0) | 14 of 14 |
| MR1b | The known-good 3.8.1 fixture | `fixture-check` (M0) | exit 0 |
| MR2 | Old worker specifier at `MonacoSurface.tsx:10` | `npm run build` (M2 step 3) | build fails resolving `editor.worker` |
| MR3 | `name` added to the library `ready` in the new fixture | bf1011 test file (M4) | fails at `:520`; passes after restore |
| MR4 | ONNX `progress` = 150 in a copy of the new fixture | `fixture-check` (M4) | exit 1 |
| MR5 | The 3.8.1 dist checked with `--expect-ort-template` | `scan-dist` (M0) | exit 1 |

The Builder's run is the campaign of record (BASE, C1, C2 SHAs and the aid's sha256 recorded in `$RUN`); a reviewer whose files match does not repeat it.

---

## Section audit (Builder fills the last column)

| § | Requirement | Milestone | Evidence file |
|---|---|---|---|
| M0.1 | BASE and no `ui/package*.json` drift | M0 | `$RUN\m0-base.txt` |
| M0.3 | aid self-test 14/14 | M0 | `m0-selftest.txt` |
| M0.4 | Node ≥ 20.9 | M0 | `m0-node.txt` |
| M0.6 | vitest, tsc, issue1369, issue1370, build, chunks, scan, audit, dry run, clean status | M0 | `m0-*.txt/json` |
| M0.7 | harness copied and ignored | M0 | `m0-ignore.txt` |
| M1 | npm counts = dry run; exact pins; lock-diff exit 0; bot comparison; checks; residual | M1 | `m1-*` |
| M2 | MR2; one-line edit; lock-diff exit 0 (3 rows); checks; wasm MIME if any; browser check | M2 | `m2-*` |
| M3 | install log (no download); `npm ls`; lock-diff exit 0; 6 comment edits; checks; scan with template; residual; patch saved | M3 | `m3-*`, `u2-candidate.patch` |
| O1/O2 | baseline, cold/warm, medium, pass rule; PTT | orchestrator | `$RUN\bench\*` |
| M4 | fixture-write/check; header; suites; MR3, MR4; tsc/build/scan; staging; trackers; ledger; pytest pair | M4 | `m4-*` |

---

## What this does NOT change

- `desktop/` (its own lock; batch scope elsewhere), the Python lock, CI (`ci.yml:186`'s deprecated `ONNXRUNTIME_NODE_INSTALL_CUDA` stays: it still yields skip), `.github/dependabot.yml`.
- The top-level `onnxruntime-web` 1.19.2 (VAD and wake word).
- Any STT behaviour: model choice, default model, VAD, `chunk_callback` (follow-up F1), COOP/COEP, WebGPU. `_validProgress` already drops `progress_total` (`transformersStt.ts:572`).
- Monaco features and options (`MonacoSurface.tsx:23-36`).
- The License policy (`THIRD_PARTY_LICENSES.md:53-61`); only the register gains an entry.
- `docs/`: no document names a transformers.js or Monaco version (Absence Verified).
- `docs/development/roadmap.md`: no row (bugs are GitHub issues; batch A did the same).

---

## Tracking

All text avoids, in the first 120 characters of a `BF-1008` head line, the words retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed and open (`scripts/gen_ad_ledger.py:126-132`, case-insensitive, read as status).

### `PROGRESS.md` (insert above line 3, the BF-1012 entry)

Shipped form (fill the bracketed values from `$RUN`):

```
**BF-1008 batch F (2026-11-29), #1881 -- the ui dependency slices: the audit-fix set, Monaco 0.58.0 and transformers.js 4.3.2, each lock re-derived and every moved direct dependency pinned exactly; #1881 stays open for the other batches.**
- **U1, audit fix.** `npm audit fix` without `--force`: [N] changed, [N] removed (`@protobufjs/inquire`), 0 added, equal to the dry run. Pinned exactly: [dompurify 3.5.0, vite 6.4.x, vitest 4.1.x]. Compared with Dependabot #1914-#1919, #1921 and #1913's minor part: [differences and why]. #1913 is not merged: it also moved transformers.js and Monaco without naming them.
- **U3, Monaco 0.58.0.** Adds `@vscode/diff` 0.0.2-145 and moves Monaco's own DOMPurify to 3.4.17. `MonacoSurface.tsx` imports the editor worker as `monaco-editor/editor/editor.worker`, the path 0.58's package exports allow. Checked in a browser (editor, highlighting, typing, same-origin worker, no CDN request) and by the issue1370 suite.
- **U2, transformers.js 4.3.2.** Clears the sharp advisory (sharp 0.35.[x], libvips 1.3.[x]); onnxruntime-node 1.30.0; ONNX Runtime Web 1.31.0-dev (3.8.1 already pinned a dev build). The first voice arm downloads the new ONNX Runtime wasm (about 25 MB) once; cached model weights are reused. 82-clip bench against a same-window 3.8.1 run: tiny.en [WER, median], base.en [...], small.en [...]; medium.en [result]. The progress-stream fixture is re-recorded from 4.3.2; no test logic changed. The new `progress_total` event is ignored by the existing status filter.
- **Captain.** In the vessel checkout: `ONNXRUNTIME_NODE_INSTALL_CUDA=skip`, `npm ci`, `npm run build`, hard-reload. No vessel restart. Node 20.9 or later. Contract `prompts/bf-1008-batch-f-ui-dependencies.md`.
```

Held form: the head line ends "…the audit-fix set and Monaco 0.58.0, each pinned exactly; transformers.js held at 3.8.1; #1881 stays open for the other batches." and the U2 bullet reads "**U2 held at 3.8.1.** [Trigger H1-H4 and evidence.] The transformers.js and sharp alerts stay open, not dismissed: sharp is used only by transformers.js's Node build, and `ui/dist` contains no libvips or `@img/sharp` code. A follow-up re-attempts 4.x."

### `DECISIONS.md` (insert above line 13, the BF-1012 entry, under "Era V")

```
### BF-1008 batch F -- ui dependency slices: re-derived locks, exact pins for moved direct dependencies, and transformers.js accepted by measurement (2026-11-29, #1881)

- *Scope.* `ui/package.json`, `ui/package-lock.json` (three slices); `ui/src/components/workstation/MonacoSurface.tsx` (the worker import); comments in `ui/src/audio/transformersStt.ts`, `transformersWorker.ts`, `whisperLoader.ts`; the re-recorded fixture `ui/src/__tests__/fixtures/bf1011_progress_stream_whisper_small.json`; `THIRD_PARTY_LICENSES.md`. Contract `prompts/bf-1008-batch-f-ui-dependencies.md`.
- *D1, pins.* A direct dependency a slice moves is pinned exactly, equal to the lock; unmoved direct dependencies keep their carets; transitive packages are pinned by the lock; no `overrides`. A 0.x minor counts as a major.
- *D2, re-derived, never a bot's lock.* Each slice's lock is regenerated on the previous slice's commit and checked entry by entry: no unnamed major, no unnamed added or removed package, every `resolved` on registry.npmjs.org, no integrity change without a version change, no new install script. Dependabot #1913 is not merged because its lock moved transformers.js, Monaco and nanoid beyond its own table.
- *D3, Monaco's worker path.* monaco-editor 0.56+ exports `./*` as `./esm/vs/*.js`, so the worker is imported as `monaco-editor/editor/editor.worker`. Only `vite build` and a browser prove it (vitest mocks the editor).
- *D4, transformers.js by measurement.* 4.3.2 is taken only if the 82-clip bench (no failures, WER within 1.0 point, median and p90 within 1.15x of a same-window 3.8.1 run) and a re-recorded progress stream match. The dev build of ONNX Runtime Web is the status quo: every stable transformers.js release pins one. The top-level onnxruntime-web 1.19.2 (VAD, wake word) does not move.
- *D5, sharp.* sharp and its LGPL-3.0-or-later libvips binaries are Node-only dependencies of transformers.js; the browser build does not import them and `ui/dist` is checked to contain none. Unmodified npm dependency, allowed by the License policy; recorded in `THIRD_PARTY_LICENSES.md`.
- *Reversal.* Revert the slice's commit and run `npm ci`. No persisted format changes; the browser's model cache key (`transformers-cache`) is the same in 3.8.1 and 4.3.2.
```

Held form: D4 reads "*D4, transformers.js held.* 4.3.2 was measured and held at 3.8.1: [trigger, evidence]. The alerts stay open; D5 applies to 3.8.1's sharp 0.34.5 too."

### `THIRD_PARTY_LICENSES.md` (insert after line 33, before "## Picovoice Porcupine")

Must not contain the strings `whisper.cpp` or `OpenAI Whisper` (they would move the windows `tests/test_ad705a_offline_stt_config.py:52-65` reads). Version as shipped (4.3.2, or 3.8.1 if held; sharp 0.35.x or 0.34.5).

```
## transformers.js (BF-301, BF-1008 batch F)

- Project: <https://github.com/huggingface/transformers.js> (`@huggingface/transformers` 4.3.2 on npm, pinned exactly)
- Author: Hugging Face
- License: Apache-2.0
- Used by: `ui/src/audio/transformersWorker.ts` (browser speech-to-text in a Web Worker); bundled into `ui/dist` by `npm run build`.
- Runtime downloads: model weights from the Hugging Face hub and the ONNX Runtime Web wasm from `cdn.jsdelivr.net`, both cached in the browser. Audio never leaves the browser.
- Node-only dependencies, not in `ui/dist`: `sharp` (Apache-2.0) with its prebuilt libvips binaries `@img/sharp-libvips-*` (LGPL-3.0-or-later), and `onnxruntime-node` (MIT). The browser build (`dist/transformers.web.js`) does not import them. They are installed unmodified in `ui/node_modules` only, as the License policy below allows for weak copyleft.
```

### Ledger
Generated only: `$PY -P scripts/gen_ad_ledger.py`, then `--check`. After any base merge, regenerate.

---

## PR text (the orchestrator applies it)

- **Subject** (no `AD-`/`BF-` token; none of the words close, fix, resolve in any form): shipped — `ui dependencies: the audit-fix set, Monaco 0.58.0 and transformers.js 4.3.2, each pinned exactly`; held — `ui dependencies: the audit-fix set and Monaco 0.58.0, each pinned exactly; transformers.js held at 3.8.1`.
- **Body** starts with `Refs #1881.` and references no other issue with a keyword. Sections: What changes (per slice, with its lock-diff table from `m1/m2/m3-lockdiff.md`: every moved, added and removed package with from, to, direct/transitive, class and advisory); the bot comparison; Measurement (O1 table beside #1898's; O2 result; medium.en); What the Captain does; Tests and mutation rows; Review; Gate; Not changed; Follow-ups (the new issue's link).
- **What the Captain does** (verbatim): "In the vessel checkout, after the merge: `cd ui`, `$env:ONNXRUNTIME_NODE_INSTALL_CUDA = 'skip'`, `npm ci`, `npm run build`; then hard-reload the HXI tab (Ctrl+Shift+R). No vessel restart. Node 20.9 or later (checked on this machine: [version]). The first voice arm downloads about 25 MB of ONNX Runtime once; your cached Whisper model is reused." (Held form: drop the 25 MB sentence.)
- **After merge, by comment (no `@dependabot` commands):** on each of #1914, #1915, #1916, #1917, #1918, #1919, #1921: "Superseded by #[PR] (#1881 batch F), which moved [package] to [version] in a lock re-derived from main. Dependabot PRs are queue input and are never merged as is (`.github/dependabot.yml:5`)." Then close it if Dependabot has not. On #1913: the same, plus "This group PR also moved `@huggingface/transformers` to ^4.3.2, `monaco-editor` to ^0.58.0 and `nanoid` without naming them" (held form adds: "transformers.js stays at 3.8.1 for now: [trigger]; the sharp alert stays open").

---

## Review brief (paste to the Diff Reviewer; one per slice, adjust the slice line)

> **Change.** #1881 batch F, slice [U1 | U3 | U2 | trackers], on branch `fix/bf-1008-batch-f-ui-20261129`, base [SHA]. Contract `prompts/bf-1008-batch-f-ui-dependencies.md`. The lock-diff table is `[path]\m[1|2|3]-lockdiff.md` from the review aid (outside the repository; text in the contract's Appendix A).
>
> **Verify these properties.**
> 1. Every lock entry that changed (moved, added, removed) appears in the table, and the table matches `git diff` of `ui/package-lock.json` (count the `"version"` changes yourself).
> 2. No major or 0.x minor moved unless the contract names it (U3: monaco-editor; U2: transformers, sharp, `@img/sharp-*`, global-agent, or inside the onnxruntime-node / sharp subtrees).
> 3. No package was added or removed that the contract does not name (U1: only `@protobufjs/inquire` removed; U3: only `@vscode/diff` added; U2: within transformers' subtree).
> 4. Every `resolved` URL is `https://registry.npmjs.org/`; no integrity changed without a version change; no new `hasInstallScript`.
> 5. `ui/package.json` changes only the named lines, each an exact version equal to the lock; no `overrides`, no script or engines change; the lock's root entry mirrors `package.json`.
> 6. The top-level `onnxruntime-web` 1.19.2 and `onnxruntime-common` 1.19.2 did not move (`silero-vad.ts:40`, `wakeWord.ts:279` use them).
> 7. `ui/dist` (the slice's build) contains no `libvips`, `@img/sharp` or `require("sharp")`; for U2 the `transformersWorker-*.js` bundle contains the `onnxruntime-web@` CDN template.
> 8. U3: `MonacoSurface.tsx` changes only the worker import line and its comment; the new specifier resolves through monaco 0.58's `exports` (`"./*": "./esm/vs/*.js"`) to `esm/vs/editor/editor.worker.js`.
> 9. U2: the BF-1011 and BF-301 suites pass **unchanged** except for the comment at `transformersStt.bf1011.test.tsx:309` and the re-recorded fixture; the fixture's last two events are the library's `ready` (no `name`) and the worker's `ready` (with `name`); `_validProgress`, `_trackLoad`, `MODEL_ID_PATTERN` and the worker's message protocol are byte-identical.
> 10. Trackers: no status word (closed, open, shipped, staged, landed, deferred…) in the first 120 characters of a `BF-1008` head line; the ledger pair is generated (`gen_ad_ledger.py --check` passes); the license entry has no `whisper.cpp` / `OpenAI Whisper` string.
>
> **Consumers that must accept the change.** Vite build and its `manualChunks` (`vite.config.ts:21-47`: `stt-vendor`, `monaco-vendor`); `tsc -b`; the vessel's static mount of `ui/dist` (`api.py:405-438`, `.wasm` MIME if one is emitted); CI's `ui-tests` (`npm ci` with `ONNXRUNTIME_NODE_INSTALL_CUDA: skip`, `npm run test`, `npm run build`, Node 22); the HXI's STT seam (`transformersStt.ts`) and Monaco wrapper; the Captain's `npm ci` on Node ≥ 20.9.
>
> **Tests that must not change** (logic): every vitest file; `ui/e2e/*.spec.ts`; the Python tests.
>
> **You may probe:** read anything; run `npm ls`, `npm audit --json`, `npx tsc -b`, single vitest files, the review aid. **Out of bounds:** the vessel (`D:\ProbOS`, its data, port 18900), any install into `D:\ProbOS\ui`, and **any pytest while a gate runs** (ask the orchestrator first). Do not run the default Playwright config.

---

## The Captain's live check (about five minutes, after he rebuilds `ui/dist`)

1. Hard-reload the HXI tab (Ctrl+Shift+R). No vessel restart.
2. Open a crew member's profile chat and press the microphone once. The first arm after the update downloads about 25 MB of ONNX Runtime once (the tooltip shows loading; your cached Whisper model is reused, so no model download). Wait for the tooltip to name your configured model.
3. Say "a neutral sample line, please". The transcript appears and is right; the tooltip still names the model.
4. Press again (warm): it answers without any loading.
5. Open the Workstation's Code surface, type a few characters: the editor shows them, with syntax colour.

He does **not** need: a vessel restart, a config change, clearing the browser cache, or re-downloading the model.

---

## Follow-ups (one consolidated issue, filed by the orchestrator with this evidence)

- **F1. `chunk_callback` is dead.** `transformersWorker.ts:162-166` passes `chunk_callback`, which neither 3.8.1 nor 4.3.2 implements (ruling §1), so `isPartial: true` is never sent. `transformersStt.ts:662-663` drops partials for scoped captures anyway; unscoped subscribers (`IntentSurface.tsx:12`, `conversationController.ts:52`, `useMeetingMic.ts:23`) never receive one. Decide: delete the option and the partial branch, or implement partials with the library's streamer API (verify it exists in 4.x first).
- **F2. `whisperLoader.ts` was "retained for one ProbOS release cycle"** (`whisperLoader.ts:4-9`, BF-301) and is still imported by `whisperStt.ts`. Hygiene deletion.
- **F3. The ONNX Runtime Web register entry is stale.** `THIRD_PARTY_LICENSES.md:31` says "`wakeWord.ts` (lazy-loaded; optional dependency)"; it is a real dependency (BF-306) used by `silero-vad.ts:40` too.
- **F4. No committed check proves Monaco's worker resolves in a production build** (vitest mocks it; issue1370 runs the dev server). Promote the M2 throwaway check to a committed Playwright config like `playwright.issue1370.config.ts`.
- **F5. Residual `ui` alerts after batch F** (from `m3-audit.json`, or `u2-held.md`): list them with their batch.
- **F6. medium.en under ONNX Runtime 1.31-dev** (O1c result): record whether it now transcribes; no default changes.
- **F7. The default `playwright.config.ts` has no `outputDir`**, so a plain `npx playwright test` empties `ui/test-results/`, where agent scratch lives. One line.
- **F8. CI uses the deprecated `ONNXRUNTIME_NODE_INSTALL_CUDA`** (`ci.yml:186`); check the replacement flag's semantics before changing it.
- **F9. The bench harness lives only in a session folder** (`files/hxi/bf1011/bench`). Decide whether to commit it (e.g. under `ui/bench/`, without the corpus) so STT changes can be re-measured by anyone.
- (Held form only) **F10. Re-attempt transformers.js 4.x**, with the trigger and evidence.

---

## Acceptance criteria

1. C1, C2, C3 (or the held set), C4 committed locally, one per slice, each after one Diff Reviewer round with no unresolved finding.
2. Every lock-diff run exits 0; the tables are in the PR.
3. vitest counts equal M0's at every slice; `tsc -b` and `npm run build` pass at every slice; issue1369 and issue1370 pass as specified.
4. `ui/dist` has 0 sharp markers at every slice.
5. U3: the Monaco browser check passes. U2 (if shipped): O1 and O2 pass, `fixture-check` exits 0, the U2 suites pass with no test-logic change, MR3 and MR4 behave as specified.
6. The residual `npm audit` set after the last slice is exactly the expected one.
7. `gen_ad_ledger.py --check` exits 0; the focused pytest pair passes.
8. The canonical broad gate passes once on the final head, with a receipt.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## Risks not closed

- The built main-thread STT chunk is exercised only by the Captain's live check (C4). Mitigation: the bench drives the built worker, O2 the real seam; U2 reverts with one commit.
- The 4.3.2 asyncify runtime's speed is unknown until O1 (ruling).
- 4.x type names: `tsc -b` gates them; only a type-only fix in `transformersWorker.ts` is in scope.
- The U1 set could drift from 46/1/0 through registry or advisory changes after 2026-11-29 08:00 UTC; M0 records the drift and M1 compares npm against M0, not against the ruling.
- The bench harness's exact invocation and the BF-1011 decimation rule were not readable from this worktree (the harness is in the lane's session folder). The orchestrator invokes it as for BF-1011; `fixture-write` defines a deterministic decimation, and the BF-1011 test derives its oracle from whatever events the fixture holds (`transformersStt.bf1011.test.tsx:459-487`).
- I did not open the two later sharp advisories that reportedly need ≥ 0.35.4 / 0.35.5 (ruling); the M3 residual audit is the check.
- A U2 lock-diff stop on a package shared with another direct dependency (for example a re-placed `semver` or `long`) holds U2 under H1 even if it is harmless. Accepted: it is the conservative reading, and the follow-up can re-attempt with that row named.

---

## Prior Art and Blind Spots

Dependency triage, not a design AD: no internal research applies, and `docs/research/reference-projects.md` was not consulted (no project there covers npm lock review; considered, not applicable). External facts came from the npm registry and project changelogs (Sources). Blind spots added by this contract: Monaco 0.58's `exports` change (C1); onnxruntime-node 1.30.0's dependency swap and the `global-agent` major (C2); same-window benchmarking (C3); the Captain's `npm ci` (C7); Playwright's default `outputDir` deleting scratch (F7); the license-test windows (Tracking).

---

## Verified Against Codebase (2026-11-29, `origin/main` = `acdf6f3f2245075794fc5a86eafa0576d8b8e004`)

```
git rev-parse HEAD origin/main
  acdf6f3f2245075794fc5a86eafa0576d8b8e004 (both)
git log --oneline 3e286500..origin/main -- ui/package.json ui/package-lock.json
  (empty)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1378, NEXT: AD-1379 (no allocation made; BF-1008 reused)
Read ui/package.json
  16 "@huggingface/transformers": "^3.8.1"; 22 "dompurify": "^3.4.11"; 24 "monaco-editor": "^0.55.1";
  25 "onnxruntime-web": "^1.19.2"; 45 "vite": "^6.0.0"; 46 "vitest": "^4.1.0"; no "engines", no "overrides"
Grep/Read ui/package-lock.json
  4 "lockfileVersion": 3
  137 @babel/core 7.29.0; 1026-1027 @huggingface/jinja 0.5.9
  1035-1045 @huggingface/transformers 3.8.1: jinja ^0.5.3, onnxruntime-node 1.21.0, onnxruntime-web 1.22.0-dev.20250409-89f8206ba4, sharp ^0.34.1
  1047 / 1053 nested onnxruntime-common / onnxruntime-web 1.22.0-dev.20250409-89f8206ba4
  1609-1621 @monaco-editor/react 4.7.0, peer monaco-editor ">= 0.25.0 < 1"
  1826 @protobufjs/inquire 1.1.2; 3538 dompurify 3.4.11; 4323 marked 14.0.0
  4995 monaco-editor 0.55.1; 5005 monaco-editor/node_modules/dompurify 3.2.7; 5030 nanoid 3.3.11
  5123 onnxruntime-common 1.19.2; 5129-5144 onnxruntime-node 1.21.0 hasInstallScript, deps global-agent ^3.0.0, onnxruntime-common 1.21.0, tar ^7.0.1
  5146 onnxruntime-node/node_modules/onnxruntime-common 1.21.0; 5152 onnxruntime-web 1.19.2
  5445 protobufjs 7.6.0 (hasInstallScript); 5796-5838 sharp 0.34.5 hasInstallScript, @img/sharp-* 0.34.5, @img/sharp-libvips-* 1.2.4
  6022 tar 7.5.15; 6331 undici 7.24.3; 6517 vite 6.4.1; 6592 vitest 4.1.0
Grep ui/node_modules/monaco-editor/package.json
  38-44 "exports": { ".": {...}, "./*": "./*" }   (0.55.1 installed)
Read ui/src/components/workstation/MonacoSurface.tsx
  9 import * as monaco from 'monaco-editor'; 10 import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'; 13-14 MonacoEnvironment, loader.config
Read ui/vite.config.ts
  18 sourcemap: false; 21-31 stt-vendor (transformers, onnxruntime-web, transformersStt/Worker); 43-47 monaco-vendor
Grep/Read ui/src/audio/transformersStt.ts
  6 " * v3 ``pipeline(...)``"; 74 "BF-1011 R1: copied from isValidHfModelId in @huggingface/transformers 3.8.1 (src/utils/hub.js);"; 76 MODEL_ID_PATTERN
  316-320 new Worker(new URL('./transformersWorker.ts', import.meta.url), { type: 'module' }); 323-326 fetch('/api/voice/health')
  338-346 _classifyHealth (engine/model); 569-576 _validProgress status whitelist; 593-600 _trackLoad ready-by-name; 662-663 isPartial handling
Grep/Read ui/src/audio/transformersWorker.ts
  4 "owns the @huggingface/transformers v3"; 21-24 privacy invariant; 32 "transformers.js v3 `pipeline()`"; 36-43 cast; 157-167 asr(..., chunk_callback ...)
Read ui/src/audio/whisperLoader.ts:4-9   "DEPRECATED in BF-301", ":7 (@huggingface/transformers v3)", "retained for one ProbOS release cycle"
Read ui/src/__tests__/fixtures/bf1011ProgressStream.ts:1   "the recorded transformers.js 3.8.1 load"
Read ui/src/__tests__/fixtures/bf1011_progress_stream_whisper_small.json
  2 "source": "transformers.js 3.8.1 ..."; 3 "note": ...; 1022-1032 library ready {status, task, model} then worker ready {status, name}
  Grep counts: 93 "progress" events, 66 ONNX-file lines, 32 other statuses; wc: 1033 lines, 20230 bytes
Read ui/src/__tests__/transformersStt.bf1011.test.tsx
  309 the 3.8.1 comment; 453-521 recorded-load test (ONNX first event loaded<total, constant total, non-ONNX loaded==total, 2 ONNX files, :520 0.99 before the worker ready)
Grep ui/src/audio/silero-vad.ts:40 / wakeWord.ts:279   await import('onnxruntime-web')
Grep ui/src/components/artifacts/ArtifactViewer.tsx:16, :90   DOMPurify default sanitize (no SAFE_FOR_TEMPLATES / IN_PLACE)
Grep ui/src/**/*.test.*: CodeWorkstation.test.tsx:7,16 and WorkstationPanel.test.tsx:21-26 mock MonacoSurface; transformersStt.bf301.test.tsx:32 mocks transformers
Read ui/e2e/agent-telemetry.spec.ts:149-160 (same-origin /monaco-editor/ .js workers only), :177-180 (aborts .wasm)
Read ui/playwright.issue1369.config.ts:11,17,34-38; ui/playwright.issue1370.config.ts:5,11,29-33; Grep ui/playwright.config.ts outputDir -> none
Read ui/vite.issue1369.config.ts:9-18 (plain dev config, PROBOS_ISSUE1369_PORT)
Grep ui/e2e/meeting-avatars.spec.ts:9, :81, :133-134 (fake media flags, /api route, dynamic imports of the seam)
Grep .github/workflows/ci.yml: 176 node-version '22'; 184-187 ONNXRUNTIME_NODE_INSTALL_CUDA: skip, npm ci; 190-195 npm run test, npm run build
Read .github/dependabot.yml:5-6 "A Dependabot pull request is queue input, never merged as is"
Read THIRD_PARTY_LICENSES.md: 26-33 ONNX Runtime Web; 53-61 License policy (weak copyleft as unmodified dependency); 142 whisper.cpp; 151 OpenAI Whisper
Read tests/test_ad705a_offline_stt_config.py:47-65 (500-char windows after the first "whisper.cpp" / "OpenAI Whisper")
Grep src/probos/api.py: 405 _CacheAwareStaticFiles(StaticFiles); 438 app.mount("/", ... ui_dist ...)
Grep .gitignore:64 ui/test-results/ ; ui/.gitignore: node_modules/, dist/, .vite/, *.tsbuildinfo
Read scripts/gen_ad_ledger.py:113 _TOKEN_RE; 126-132 status words, IGNORECASE
Read PROGRESS.md:3,5-9 (BF-1012, BF-1008 batch A entries); DECISIONS.md:11,13,22 (Era V, BF-1012, batch A)
gh pr list --author app/dependabot --state open   #1913-#1919, #1921 titles as in Problem
gh pr view 1913 --json body   the 8-update table (dompurify 3.5.0 ... sharp 0.35.6, source-map-js 1.2.4)
gh pr view 1903 --json body / gh issue view 1898 --comments   harness and raw runs in "files/hxi/bf1011/bench"; the measurement table
git ls-files ui/src | grep -c test   383 test files
```

Registry facts (WebFetch, 2026-11-29): `monaco-editor@0.58.0/package.json` exports `"./*": "./esm/vs/*.js"`, deps `marked 14.0.0`, `dompurify 3.4.17`, `@vscode/diff 0.0.2-145`, no install hooks; `monaco-editor@0.58.0/esm/vs/editor/` has `editor.worker.js`; Monaco CHANGELOG 0.56–0.58 (ESM path changes in 0.56; `@vscode/diff` in 0.58); `onnxruntime-node@1.30.0/package.json` deps `adm-zip ^0.6.0`, `global-agent ^4.1.3`, `onnxruntime-common 1.30.0`, `postinstall: node ./script/install`; `script/install.js` exits 0 when the install flag is false; `@huggingface/transformers@4.3.2/package.json` deps jinja ^0.5.10, tokenizers ^0.2.0, onnxruntime-node 1.30.0, onnxruntime-web 1.31.0-dev.20260914-8d85527a0, sharp ^0.35.4, no install hooks.

### Absence Verified (2026-11-29)

```
CLAIM: no document under docs/ names a transformers.js version
RUN:   Grep "3\.8\.1|transformers@|transformers\.js v3|@huggingface/transformers v" docs/
FOUND: 0
HOLDS: yes

CLAIM: no Python test reads the files U2/U3 edit (MonacoSurface, transformersWorker, the fixture)
RUN:   Grep "package(-lock)?\.json|MonacoSurface|transformersWorker|bf1011_progress" tests/
FOUND: test_bf1008_dependabot_config.py:29-30, test_bf943_captain_document_write_refusal.py:44, test_wave_close_precheck.py:91-92,118,198 (lock paths only)
HOLDS: yes

CLAIM: no .npmrc / .nvmrc, so engine checks only warn
RUN:   Glob {ui/.npmrc,.npmrc,ui/.nvmrc,.nvmrc}; Grep "engines" ui/package.json
FOUND: 0; 0
HOLDS: yes

CLAIM: nothing outside the worker sends isPartial: true
RUN:   Grep "isPartial" ui/src (non-test)
FOUND: transformersWorker.ts:164 (inside the dead chunk_callback), :171 (false); transformersStt.ts:113, 564, 662, 663
HOLDS: yes

CLAIM: no other vite config aliases monaco or transformers
RUN:   Grep "monaco|transformers|optimizeDeps|worker:" ui/{vite.*.config.ts,vitest.config.ts}
FOUND: 0
HOLDS: yes
```

**Not verified (denied under the bridge):** `npm audit fix --dry-run`, `npm audit --json`, `npm ls` in `ui/` (C9; M0 runs them); listing the lane's session folder (the harness's invocation, F9).

### Sources
- https://unpkg.com/onnxruntime-node@1.30.0/package.json
- https://unpkg.com/onnxruntime-node@1.30.0/script/install.js
- https://unpkg.com/@huggingface/transformers@4.3.2/package.json
- https://cdn.jsdelivr.net/npm/monaco-editor@0.58.0/package.json
- https://cdn.jsdelivr.net/npm/monaco-editor@0.58.0/esm/vs/editor/
- https://github.com/microsoft/monaco-editor/blob/main/CHANGELOG.md
- The ruling's sources (the Architect's ruling of 2026-11-29, #1881 comment 7252888534, Sources).

---

## Amendments (build)

Added by the orchestrator at build time. The text above is the Architect's; where an amendment disagrees with it, the amendment governs.

### A1. Paths, branch and what M0 already holds
- `$WT` is `D:\ProbOS-worktrees\speech-batchf` (this lane's worktree naming), branch `fix/bf-1008-batch-f-20261129`, created from `acdf6f3f`. It was installed with `npm ci` (`ONNXRUNTIME_NODE_INSTALL_CUDA=skip`) before M0, and `npx tsc -b` (exit 0) and `npm audit` (19 vulnerable: 1 critical, 11 high, 6 moderate, 1 low) were taken there. M0 steps 1 and 5 are therefore done; BASE is `acdf6f3f`.
- `$S` is `C:\Users\seang\.copilot\session-state\d5af8105-c812-4695-bee9-ff4e8613e784\files\hxi\bf1008f`. `$AIDS` is already written there byte for byte (`selftest: 14 of 14 passed`: mutation row MR1).
- This contract is committed first (the contract alone), not in C4.

### A2. Who runs the heavy checks (supersedes the Roles table where it differs)
The machine is shared with the main lane's canonical gates, and this lane's standing rule is that nothing CPU-heavy runs beside a gate. So **the orchestrator, not the Builder, runs**: the full vitest suite (in six shards), both Playwright suites, `npm run build` with the chunk and dist scans, the Monaco browser run, and the O1 and O2 runs. They go through a gate-aware runner that waits for a gate-free window and retries when a gate starts. **The Builder runs only** installs and audits, edits, `npx tsc -b`, the aid, `npm ci` and light file checks, and hands over the staged tree with the list of heavy checks still to run; a milestone is complete when the orchestrator has recorded those results beside the Builder's. Heavy checks that a step names inside a Builder milestone (full `npm run test`, Playwright, `npm run build`, `chunks`, `scan-dist`, the Monaco harness run) are therefore the orchestrator's, and the Builder writes the harness files only.

### A3. Architect ruling 2026-11-29 (U3 worker mapping)
Found by the harness and confirmed by the reviewer: `MonacoSurface`'s worker factory hands every worker label the generic editor worker, so Monaco's worker-backed language services (TypeScript, JavaScript, JSON, CSS, HTML) fail with uncaught `Missing requestHandler or method` page errors. The defect is pre-existing (AD-1021's factory, not the bump). The ruling fixes it inside U3 with five `setModeConfiguration` calls (and their comment) at module load, before `loader.config`, in Monaco 0.58's top-level namespaces (`monaco.typescript`, `monaco.css`, `monaco.html`, `monaco.json`; JSON keeps `{ tokens: true }`). It supersedes:
- **M2 step 4** ("Nothing else in the file changes"), the "Files touched" row at the top ("`MonacoSurface.tsx` (U3, one line)") and the M2 row of the Section audit ("one-line edit"): the file also gains that comment and those five calls, and the change list gains the new test file below.
- **Review brief, property 8**: the file changes only in the worker import line and its comment, plus the five `setModeConfiguration` calls and their comment, in the top-level namespaces above.
- **Tests**, "No test logic changes": except the new file `ui/src/components/workstation/MonacoSurface.bf1008.test.tsx` (two tests: the five calls with their arguments, and their order before `loader.config`).
- **Mutation rows** (unit level, joining the table): MR-U3a, `monaco.json.jsonDefaults.setModeConfiguration({ tokens: true })` becomes `({})`; MR-U3b, the `monaco.typescript.typescriptDefaults.setModeConfiguration({})` line is deleted. The new test must fail on each; both were killed (`$RUN\m2b-mutants.md`).
- **Acceptance criterion 5**: the Monaco browser run becomes the five-language harness (`typescript`, `javascript`, `json`, `css`, `html`), each run typed into ("abc", after the editor shows its tokens) and then with no console error and no pageerror after a 3 s settle; only the `typescript` run also asserts that the typed text reaches `onChange`.
- **Test counts** (M2 step 6, "Tests", acceptance criterion 3 and every later comparison with M0): from U3 on, the full vitest run expects M0's counts plus the new file and its two tests, that is 384 files, 4,483 passed and 1 skipped, with every existing case and skip unchanged. U1's comparison stays equal to M0 (383 files, 4,481 passed, 1 skipped).
- **What this does NOT change**, "Monaco features and options (`MonacoSurface.tsx:23-36`)": the `Editor` component and its options are unchanged, and so is highlighting (JSON keeps its tokenizer). The worker-backed language-service features (diagnostics, completions, inlay hints, outline, folding ranges, colours and links from the language workers) are switched off; none could succeed, because the generic editor worker has none of their methods.
- **Tracking, PR text, the Captain's live check and follow-ups** take the wording of the Architect's ruling (`$S\arch-u3-answer.txt`, section 3): PROGRESS and DECISIONS (D3a), the PR's U3 paragraph, step 5 of the live check, follow-up F4 (the five-language runs) and the new F11 (about 9.4 MB of unused language workers ship in `ui/dist`).

The delta goes to review round 2 as a delta review.

### A4. Architect ruling 2026-11-29 (U2, H4 on the oracle, not the product)
Under transformers.js 4.3.2, `tokenizer.json` sends a content-length: 38 progress events, a constant total of 2,128,494, and a first event of 54,386 of 2,128,494. `_trackLoad`'s sized rule counts it unchanged, and O2 verified the fraction through the real store. H4's purpose ("would need a code change") is not met. Instead of holding: the BF-1011 recorded-stream oracle's sized set becomes the two ONNX files plus `tokenizer.json`, selected by name (`totals.size` 3, `truth` over those three). The test title says "sized-file bytes". The aid's `fixture_stops` requires `tokenizer.json` to be sized, and `fixture-write` takes `--note`. The review aid's `fixture-check` is no longer the check of the 3.8.1 shape: the 3.8.1 fixture now fails it (MR4b).
- **`## Tests`, "No test logic changes":** add "and the BF-1011 recorded-stream oracle's sized set (A4)".
- **M4 steps 1 and 5:** add `--note "<A4 note>"` to `fixture-write`.
- **MR3:** adding `name` to the library's ready makes the test fail in the `secondOnnx..last` loop, where `fractionAt` throws `state ready at event <last-1>` (event 108 on the 4.3.2 fixture; event 123 on the 3.8.1 fixture with the original test: control run `m4b-mr3-control-base.txt`); the contract's "fails at the 0.99 assertion" was a prediction; the restore passes.
- **New row MR4b:** the amended aid on `$RUN\fixture-3.8.1.json` must exit 1, and every stop names `tokenizer.json`.
- **M4 step 8, deletion stop:** the re-recorded fixture is the second expected file over 200 deletions (558 deletions and 1,059 additions: a wholesale re-recording, byte for byte what `fixture-write` produces from `$RUN\bench\u2-small-cold-progress.raw.json`); the lock (308) is the other. The stop does not apply to either, and the orchestrator's pre-commit deletion check expects both; any other file over 200 deletions is still a stop.

### A5. Orchestrator measurement 2026-11-29 (the ONNX Runtime wasm size, and two wordings)
- The ONNX Runtime wasm the first voice arm downloads is about 5.6 MB over the wire (26.9 MB uncompressed), not "about 25 MB". It supersedes every "25 MB" sentence in `## Tracking`, `## PR text` and `## The Captain's live check`; the O1 figures are in `$RUN\bench\o1-compare.md`.
- The U2 oracle change (A4) makes "no test logic changes" untrue for U2 in the PROGRESS bullet only: that bullet takes the Architect's sentence (`$S\arch-h4-answer.txt`, section 5) in its place.
- The live check's step for U3 reads as the Architect gave it (`$S\arch-u3-answer.txt`, section 3, "Captain's live check, step 5").

## Appendix A — the review aid (`$AIDS`, not a repository file)

Write byte for byte. Python 3.10+, standard library only. Run with `-I`.

```python
#!/usr/bin/env python3
"""BF-1008 batch F review aid. NOT a repository file: keep it outside every checkout.

  lockdiff      --repo WT --base REF --slice U1|U2|U3 [--head REF|WORKTREE]
                [--audit-before FILE] [--npm-oracle FILE --npm-actual FILE]
  chunks        --dist DIR [--write FILE] [--expect FILE]
  scan-dist     --dist DIR [--expect-ort-template]
  fixture-write --raw FILE --old FILE --out FILE --source TEXT
  fixture-check --file FILE
  selftest

Exit 0: no STOP. Exit 1: at least one STOP. Exit 2: usage or I/O error.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REGISTRY = "https://registry.npmjs.org/"
LOCK = "ui/package-lock.json"
PKG = "ui/package.json"
SECTIONS = ("dependencies", "devDependencies", "optionalDependencies")

FROZEN = {
    "U1": {"node_modules/sharp", "node_modules/@huggingface/transformers", "node_modules/monaco-editor",
           "node_modules/onnxruntime-web", "node_modules/onnxruntime-common"},
    "U3": {"node_modules/sharp", "node_modules/@huggingface/transformers",
           "node_modules/onnxruntime-web", "node_modules/onnxruntime-common", "node_modules/dompurify"},
    "U2": {"node_modules/onnxruntime-web", "node_modules/onnxruntime-common",
           "node_modules/monaco-editor", "node_modules/dompurify"},
}
PKG_EXPECT = {"U3": {"monaco-editor": "0.58.0"}, "U2": {"@huggingface/transformers": "4.3.2"}}
U3_ALLOWED = {
    "node_modules/monaco-editor": ("0.55.1", "0.58.0"),
    "node_modules/monaco-editor/node_modules/dompurify": ("3.2.7", "3.4.17"),
    "node_modules/@vscode/diff": (None, "0.0.2-145"),
}
U2_NAMED_MAJOR = re.compile(r"^(@huggingface/transformers|sharp|@img/sharp-[a-z0-9-]+|global-agent)$")
BOTS = ("protobufjs", "@babel/core", "undici", "vitest", "nanoid", "vite", "tar", "dompurify",
        "@xmldom/xmldom", "baseline-browser-mapping", "browserslist", "fflate", "postcss", "source-map-js")
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


def fail(msg: str) -> None:
    print(f"ERROR {msg}", file=sys.stderr)
    sys.exit(2)


def load(repo: str, ref: str, rel: str) -> dict:
    if ref == "WORKTREE":
        try:
            return json.loads((Path(repo) / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            fail(f"cannot read {rel}: {exc}")
    proc = subprocess.run(["git", "-C", repo, "show", f"{ref}:{rel}"], capture_output=True)
    if proc.returncode:
        fail(f"git show {ref}:{rel}: {proc.stderr.decode(errors='replace').strip()}")
    return json.loads(proc.stdout.decode("utf-8"))


def name_of(path: str) -> str:
    return path.rsplit("node_modules/", 1)[-1]


def vkey(v):
    m = SEMVER.match(v or "")
    return None if not m else (int(m[1]), int(m[2]), int(m[3]), m[4])


def vclass(a, b) -> str:
    ka, kb = vkey(a), vkey(b)
    if ka is None or kb is None:
        return "unparsed"
    if ka == kb:
        return "same"
    if ka[0] != kb[0]:
        c = "major"
    elif ka[0] == 0 and ka[1] != kb[1]:
        c = "major (0.x minor)"
    elif ka[1] != kb[1]:
        c = "minor"
    elif ka[2] != kb[2]:
        c = "patch"
    else:
        c = "prerelease"
    return f"downgrade {c}" if ka[:3] > kb[:3] else c


def direct_names(pkg: dict) -> dict:
    out: dict = {}
    for sec in SECTIONS:
        out.update(pkg.get(sec) or {})
    return out


def deps_of(entry: dict) -> dict:
    out: dict = {}
    for sec in ("dependencies", "optionalDependencies"):
        out.update(entry.get(sec) or {})
    return out


def resolve(pkgs: dict, parent: str, dep: str):
    base = parent
    while True:
        cand = f"{base}/node_modules/{dep}" if base else f"node_modules/{dep}"
        if cand in pkgs:
            return cand
        if not base:
            return None
        i = base.rfind("/node_modules/")
        base = base[:i] if i != -1 else ""


def closure(pkgs: dict, roots) -> set:
    seen: set = set()
    todo = [r for r in roots if r and r in pkgs]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        for d in deps_of(pkgs[p]):
            r = resolve(pkgs, p, d)
            if r and r not in seen:
                todo.append(r)
    return seen


def subtree_sets(pkgs: dict, pkg: dict):
    names = set(direct_names(pkg))
    t_root = [resolve(pkgs, "", "@huggingface/transformers")]
    t = closure(pkgs, t_root)
    o = closure(pkgs, [resolve(pkgs, "", n) for n in sorted(names - {"@huggingface/transformers"})])
    node_roots = [resolve(pkgs, r, d) for r in t_root if r for d in ("onnxruntime-node", "sharp")]
    return t, o, closure(pkgs, node_roots)


def diff(po: dict, pn: dict):
    rows = []
    for path in sorted(set(po) | set(pn)):
        if path == "":
            continue
        a, b = po.get(path), pn.get(path)
        if a and b:
            if a.get("version") == b.get("version"):
                if a.get("integrity") != b.get("integrity"):
                    rows.append(("integrity", path, a, b))
                elif a != b:
                    rows.append(("meta", path, a, b))
                continue
            rows.append(("moved", path, a, b))
        elif b:
            rows.append(("added", path, None, b))
        else:
            rows.append(("removed", path, a, None))
    return rows


def advisory(audit, name: str) -> str:
    if not audit:
        return ""
    v = (audit.get("vulnerabilities") or {}).get(name)
    if not v:
        return ""
    parts = []
    for via in v.get("via") or []:
        parts.append((via.get("url") or via.get("title") or "?") if isinstance(via, dict) else f"via {via}")
    return f"{v.get('severity', '?')}: " + ", ".join(parts)


def check(slice_: str, old: dict, new: dict, pkg_old: dict, pkg_new: dict,
          audit=None, npm_oracle=None, npm_actual=None):
    stops: list = []
    notes: list = []
    table: list = []
    po, pn = old["packages"], new["packages"]
    if old.get("lockfileVersion") != new.get("lockfileVersion"):
        stops.append("lockfileVersion changed")
    for path, e in pn.items():
        r = e.get("resolved")
        if path and r is not None and not r.startswith(REGISTRY):
            stops.append(f"resolved not on registry.npmjs.org: {path} -> {r}")
    other = (set(pkg_old) | set(pkg_new)) - set(SECTIONS)
    for k in sorted(other):
        if pkg_old.get(k) != pkg_new.get(k):
            stops.append(f"package.json key '{k}' changed")
    for sec in SECTIONS:
        if set(pkg_old.get(sec) or {}) != set(pkg_new.get(sec) or {}):
            stops.append(f"package.json {sec}: the set of names changed")
        if (pn.get("", {}).get(sec) or {}) != (pkg_new.get(sec) or {}):
            stops.append(f"lock root {sec} does not mirror package.json")
    dj_old, dj_new = direct_names(pkg_old), direct_names(pkg_new)
    got = {k: dj_new.get(k) for k in set(dj_old) | set(dj_new) if dj_old.get(k) != dj_new.get(k)}
    if slice_ == "U1":
        expect = {}
        for name in dj_new:
            a, b = po.get(f"node_modules/{name}"), pn.get(f"node_modules/{name}")
            if a and b and a.get("version") != b.get("version"):
                expect[name] = b["version"]
    else:
        expect = PKG_EXPECT[slice_]
        for name, ver in expect.items():
            if (pn.get(f"node_modules/{name}") or {}).get("version") != ver:
                stops.append(f"lock does not hold {name} {ver}")
    if got != expect:
        stops.append(f"package.json changed {got}, expected exactly {expect}")
    t = o = n = set()
    if slice_ == "U2":
        t1, o1, n1 = subtree_sets(po, pkg_old)
        t2, o2, n2 = subtree_sets(pn, pkg_new)
        t, o, n = t1 | t2, o1 | o2, n1 | n2
    direct = set(dj_old) | set(dj_new)
    counted = {"moved": 0, "added": 0, "removed": 0}
    seen_paths = set()
    for kind, path, a, b in diff(po, pn):
        name = name_of(path)
        va, vb = (a or {}).get("version"), (b or {}).get("version")
        cls = vclass(va, vb) if (va and vb) else kind
        if kind == "meta":
            notes.append(f"metadata-only change, not counted: {path}")
            continue
        seen_paths.add(path)
        if kind == "integrity":
            stops.append(f"integrity changed without a version change: {path}")
        else:
            counted[kind] += 1
        if b and (b.get("resolved") is None or not b.get("integrity")) and not b.get("inBundle"):
            stops.append(f"no resolved/integrity: {path}")
        if b and b.get("hasInstallScript") and not (a and a.get("hasInstallScript")):
            stops.append(f"new install script: {path}")
        if path in FROZEN[slice_]:
            stops.append(f"frozen path changed: {path}")
        major = cls.startswith("major") or cls.startswith("downgrade")
        if slice_ == "U1":
            if kind == "added":
                stops.append(f"U1 added a package: {path}")
            if major:
                stops.append(f"U1 major, 0.x minor or downgrade: {path} {va} -> {vb}")
        elif slice_ == "U3":
            if U3_ALLOWED.get(path) != (va, vb):
                stops.append(f"U3 unnamed change: {path} {va} -> {vb}")
        else:
            if path not in t:
                stops.append(f"U2 change outside the transformers subtree: {path}")
            elif path in o:
                stops.append(f"U2 change to a package another direct dependency reaches: {path}")
            elif major and not (U2_NAMED_MAJOR.match(name) or path in n):
                stops.append(f"U2 unnamed major outside the Node-only subtrees: {path} {va} -> {vb}")
        is_direct = path == f"node_modules/{name}" and name in direct
        table.append((path, va or "-", vb or "-", cls, "direct" if is_direct else "transitive",
                      advisory(audit, name)))
    if slice_ == "U3":
        for path in U3_ALLOWED:
            if path not in seen_paths:
                stops.append(f"U3 expected change missing: {path}")
    if slice_ == "U2" and "node_modules/@huggingface/transformers" not in seen_paths:
        stops.append("U2 expected change missing: node_modules/@huggingface/transformers")
    if npm_oracle is not None and npm_actual is not None:
        keys = ("added", "removed", "changed")
        if all(k in npm_oracle and k in npm_actual for k in keys):
            if any(npm_oracle[k] != npm_actual[k] for k in keys):
                stops.append("npm counts differ from the M0 dry run: "
                             f"{ {k: npm_oracle[k] for k in keys} } vs { {k: npm_actual[k] for k in keys} }")
        else:
            notes.append("npm JSON lacks added/removed/changed; compare the printed summaries by hand")
    notes.append(f"counted: moved {counted['moved']}, added {counted['added']}, removed {counted['removed']}")
    return stops, notes, table


def render(table, notes, stops) -> None:
    print("| path | from | to | class | direct/transitive | advisory (before-audit) |")
    print("|---|---|---|---|---|---|")
    for row in table:
        print("| " + " | ".join(str(c) for c in row) + " |")
    for x in notes:
        print(f"NOTE  {x}")
    for x in stops:
        print(f"STOP  {x}")
    print(f"result: {'STOP' if stops else 'ok'} ({len(stops)} stop(s), {len(table)} row(s))")


def cmd_lockdiff(a) -> int:
    old, new = load(a.repo, a.base, LOCK), load(a.repo, a.head, LOCK)
    pkg_old, pkg_new = load(a.repo, a.base, PKG), load(a.repo, a.head, PKG)
    rd = lambda f: json.loads(Path(f).read_text(encoding="utf-8")) if f else None
    stops, notes, table = check(a.slice, old, new, pkg_old, pkg_new,
                                rd(a.audit_before), rd(a.npm_oracle), rd(a.npm_actual))
    render(table, notes, stops)
    if a.slice == "U1":
        for bot in BOTS:
            hits = [f"{p}={e.get('version')}" for p, e in new["packages"].items() if p and name_of(p) == bot]
            print(f"BOT  {bot}: " + (", ".join(hits) or "absent"))
    return 1 if stops else 0


HASH = re.compile(r"-[A-Za-z0-9_-]{8}(?=\.[A-Za-z0-9]+$)")


def cmd_chunks(a) -> int:
    assets = Path(a.dist) / "assets"
    if not assets.is_dir():
        fail(f"no assets directory: {assets}")
    names = sorted({HASH.sub("", p.name) for p in assets.iterdir() if p.is_file()})
    for x in names:
        print(x)
    if a.write:
        Path(a.write).write_text("\n".join(names) + "\n", encoding="utf-8")
    if a.expect:
        exp = set(Path(a.expect).read_text(encoding="utf-8").split())
        added, gone = sorted(set(names) - exp), sorted(exp - set(names))
        for x in added:
            print(f"STOP  new chunk name: {x}")
        for x in gone:
            print(f"STOP  vanished chunk name: {x}")
        return 1 if (added or gone) else 0
    return 0


MARKERS = (b"libvips", b"@img/sharp", b'require("sharp")', b"require('sharp')")


def cmd_scan(a) -> int:
    dist = Path(a.dist)
    if not dist.is_dir():
        fail(f"no dist directory: {dist}")
    stops = []
    hits = 0
    workers = 0
    for p in sorted(dist.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(dist).as_posix()
        data = p.read_bytes()
        for m in MARKERS:
            if m in data:
                hits += 1
                stops.append(f"sharp marker {m.decode()} in {rel}")
        if p.suffix == ".wasm":
            print(f"WASM  {rel} {len(data)} bytes")
        if p.name.startswith("transformersWorker") and p.suffix == ".js":
            workers += 1
            tmpl, cdn = b"onnxruntime-web@" in data, b"cdn.jsdelivr.net" in data
            print(f"WORKER {rel} {len(data)} bytes sha256 {hashlib.sha256(data).hexdigest()} "
                  f"onnxruntime-web@={tmpl} jsdelivr={cdn}")
            if a.expect_ort_template and not (tmpl and cdn):
                stops.append(f"{rel} lacks the onnxruntime-web@ CDN template")
    if workers == 0:
        stops.append("no transformersWorker-*.js in dist")
    print(f"sharp markers: {hits}")
    for x in stops:
        print(f"STOP  {x}")
    return 1 if stops else 0


def _events(doc):
    return doc["events"] if isinstance(doc, dict) else doc


def decimate(events: list) -> list:
    keep: set = set()
    step_of: dict = {}
    last_of: dict = {}
    for i, e in enumerate(events):
        st = e.get("status")
        if st not in ("progress", "progress_total"):
            keep.add(i)
            continue
        key = (st, e.get("file") if st == "progress" else "*")
        pct = e.get("progress")
        step = int(pct // 5) if isinstance(pct, (int, float)) else None
        if key not in step_of:
            keep.add(i)
            step_of[key] = step
        elif step is not None and (step_of[key] is None or step > step_of[key]):
            keep.add(i)
            step_of[key] = step
        last_of[key] = i
    keep.update(last_of.values())
    return [events[i] for i in sorted(keep)]


def cmd_fixture_write(a) -> int:
    raw = _events(json.loads(Path(a.raw).read_text(encoding="utf-8")))
    note = json.loads(Path(a.old).read_text(encoding="utf-8")).get("note")
    doc = {"source": a.source, "note": note, "events": decimate(raw)}
    Path(a.out).write_text(json.dumps(doc, indent=0, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(doc['events'])} of {len(raw)} events to {a.out}")
    return 0


def fixture_stops(events: list) -> list:
    stops = []
    allowed = {"initiate", "download", "progress", "done", "ready", "progress_total"}
    sts = {e.get("status") for e in events}
    if not sts <= allowed:
        stops.append(f"statuses outside the 3.8.1 set plus progress_total: {sorted(map(str, sts - allowed))}")
    for need in ("initiate", "progress", "done", "ready"):
        if need not in sts:
            stops.append(f"missing status {need}")
    totals: dict = {}
    for i, e in enumerate(events):
        if e.get("status") != "progress":
            continue
        vals = {k: e.get(k) for k in ("loaded", "total", "progress")}
        if not all(isinstance(v, (int, float)) and v >= 0 for v in vals.values()):
            stops.append(f"event {i}: loaded/total/progress not all non-negative numbers")
            continue
        if vals["progress"] > 100:
            stops.append(f"event {i}: progress {vals['progress']} > 100")
        f = str(e.get("file"))
        if f.endswith(".onnx"):
            if f not in totals:
                if not vals["loaded"] < vals["total"]:
                    stops.append(f"event {i}: first ONNX event has loaded >= total")
                totals[f] = vals["total"]
            elif vals["total"] != totals[f]:
                stops.append(f"event {i}: ONNX total changed")
        elif vals["loaded"] != vals["total"]:
            stops.append(f"event {i}: non-ONNX progress has loaded != total")
    if len(totals) != 2:
        stops.append(f"{len(totals)} ONNX files; the BF-1011 test expects 2")
    for f, tot in totals.items():
        if tot < 1_000_000:
            stops.append(f"{f}: total {tot} is not a byte count")
    readies = [i for i, e in enumerate(events) if e.get("status") == "ready"]
    if readies[-2:] != [len(events) - 2, len(events) - 1]:
        stops.append("the last two events are not the two ready events")
    else:
        lib, wk = events[-2], events[-1]
        if "name" in lib:
            stops.append("the library's ready carries a name")
        if lib.get("task") != "automatic-speech-recognition" or not isinstance(lib.get("model"), str):
            stops.append("the library's ready lacks task/model")
        if not isinstance(wk.get("name"), str):
            stops.append("the worker's ready lacks a name")
    return stops


def cmd_fixture_check(a) -> int:
    stops = fixture_stops(_events(json.loads(Path(a.file).read_text(encoding="utf-8"))))
    for x in stops:
        print(f"STOP  {x}")
    print(f"result: {'STOP' if stops else 'ok'} ({len(stops)} stop(s))")
    return 1 if stops else 0


# ---- selftest -------------------------------------------------------------

def _entry(path: str, ver: str, **extra) -> dict:
    name = name_of(path)
    e = {"version": ver, "resolved": f"{REGISTRY}{name}/-/{name.split('/')[-1]}-{ver}.tgz",
         "integrity": "sha512-" + hashlib.sha256(f"{path}@{ver}".encode()).hexdigest()}
    e.update(extra)
    return e


def _base() -> dict:
    p = {
        "": {"name": "x", "dependencies": {"@huggingface/transformers": "^3.8.1", "monaco-editor": "^0.55.1",
                                           "onnxruntime-web": "^1.19.2"},
             "devDependencies": {"vite": "^6.0.0"}},
        "node_modules/@huggingface/transformers": _entry(
            "node_modules/@huggingface/transformers", "3.8.1",
            dependencies={"@huggingface/jinja": "^0.5.3", "onnxruntime-node": "1.21.0", "sharp": "^0.34.1"}),
        "node_modules/@huggingface/jinja": _entry("node_modules/@huggingface/jinja", "0.5.9"),
        "node_modules/sharp": _entry("node_modules/sharp", "0.34.5", hasInstallScript=True,
                                     dependencies={"detect-libc": "^2.1.2"}),
        "node_modules/detect-libc": _entry("node_modules/detect-libc", "2.1.2"),
        "node_modules/onnxruntime-node": _entry("node_modules/onnxruntime-node", "1.21.0", hasInstallScript=True,
                                                dependencies={"tar": "^7.0.1"}),
        "node_modules/tar": _entry("node_modules/tar", "7.5.15"),
        "node_modules/monaco-editor": _entry("node_modules/monaco-editor", "0.55.1",
                                             dependencies={"dompurify": "3.2.7"}),
        "node_modules/monaco-editor/node_modules/dompurify": _entry(
            "node_modules/monaco-editor/node_modules/dompurify", "3.2.7"),
        "node_modules/onnxruntime-web": _entry("node_modules/onnxruntime-web", "1.19.2",
                                               dependencies={"long": "^5.2.3"}),
        "node_modules/long": _entry("node_modules/long", "5.2.3"),
        "node_modules/vite": _entry("node_modules/vite", "6.4.1", dev=True),
    }
    return {"name": "x", "lockfileVersion": 3, "packages": p}


def _pkg(lock: dict) -> dict:
    root = lock["packages"][""]
    return {"name": "x", **{s: dict(root[s]) for s in SECTIONS if s in root}}


def _mv(lock: dict, path: str, ver: str, **extra) -> None:
    old = lock["packages"].get(path, {})
    keep = {k: v for k, v in old.items() if k not in ("version", "resolved", "integrity")}
    keep.update(extra)
    lock["packages"][path] = _entry(path, ver, **keep)


def _u1(n: dict) -> None:
    _mv(n, "node_modules/vite", "6.4.6")
    n["packages"][""]["devDependencies"]["vite"] = "6.4.6"
    _mv(n, "node_modules/tar", "7.5.24")


def _u3(n: dict) -> None:
    _mv(n, "node_modules/monaco-editor", "0.58.0",
        dependencies={"dompurify": "3.4.17", "@vscode/diff": "0.0.2-145"})
    _mv(n, "node_modules/monaco-editor/node_modules/dompurify", "3.4.17")
    n["packages"]["node_modules/@vscode/diff"] = _entry("node_modules/@vscode/diff", "0.0.2-145")
    n["packages"][""]["dependencies"]["monaco-editor"] = "0.58.0"


def _u2(n: dict) -> None:
    _mv(n, "node_modules/@huggingface/transformers", "4.3.2",
        dependencies={"@huggingface/jinja": "^0.5.10", "onnxruntime-node": "1.30.0", "sharp": "^0.35.4"})
    _mv(n, "node_modules/@huggingface/jinja", "0.5.10")
    _mv(n, "node_modules/sharp", "0.35.6")
    _mv(n, "node_modules/onnxruntime-node", "1.30.0", dependencies={"adm-zip": "^0.6.0"})
    del n["packages"]["node_modules/tar"]
    n["packages"]["node_modules/adm-zip"] = _entry("node_modules/adm-zip", "0.6.0")
    n["packages"][""]["dependencies"]["@huggingface/transformers"] = "4.3.2"


def _set(path: str, key: str, value):
    return lambda n: n["packages"][path].__setitem__(key, value)


CASES = [
    ("U1 clean", "U1", [_u1], None, False),
    ("U1 unnamed major", "U1", [_u1, lambda n: _mv(n, "node_modules/long", "6.0.0")], None, True),
    ("U1 caret pin", "U1", [_u1, lambda n: n["packages"][""]["devDependencies"].__setitem__("vite", "^6.4.6")],
     None, True),
    ("U1 off-registry URL", "U1", [_u1, _set("node_modules/tar", "resolved", "https://evil.example/tar.tgz")],
     None, True),
    ("U1 integrity only", "U1", [_u1, _set("node_modules/long", "integrity", "sha512-x")], None, True),
    ("U1 new install script", "U1", [_u1, _set("node_modules/tar", "hasInstallScript", True)], None, True),
    ("U1 overrides added", "U1", [_u1], lambda p: p.__setitem__("overrides", {"sharp": "0.35.6"}), True),
    ("U1 frozen sharp", "U1", [_u1, lambda n: _mv(n, "node_modules/sharp", "0.34.6")], None, True),
    ("U3 clean", "U3", [_u3], None, False),
    ("U3 unnamed row", "U3", [_u3, lambda n: _mv(n, "node_modules/tar", "7.5.24")], None, True),
    ("U2 clean", "U2", [_u2], None, False),
    ("U2 frozen top-level ORT web", "U2", [_u2, lambda n: _mv(n, "node_modules/onnxruntime-web", "1.20.0")],
     None, True),
    ("U2 outside the subtree", "U2", [_u2, lambda n: _mv(n, "node_modules/long", "5.3.0")], None, True),
    ("U2 unnamed major", "U2", [_u2, lambda n: _mv(n, "node_modules/@huggingface/jinja", "1.0.0")], None, True),
]


def cmd_selftest(_a) -> int:
    bad = 0
    for title, sl, muts, pkg_mut, want_stop in CASES:
        old = _base()
        new = copy.deepcopy(old)
        for m in muts:
            m(new)
        pkg_old, pkg_new = _pkg(old), _pkg(new)
        if pkg_mut:
            pkg_mut(pkg_new)
        stops, _notes, _table = check(sl, old, new, pkg_old, pkg_new)
        ok = bool(stops) == want_stop
        bad += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'}  {title}: {len(stops)} stop(s)" + ("" if ok else f" {stops!r}"))
    print(f"selftest: {len(CASES) - bad} of {len(CASES)} passed")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lockdiff")
    s.add_argument("--repo", required=True)
    s.add_argument("--base", required=True)
    s.add_argument("--head", default="WORKTREE")
    s.add_argument("--slice", required=True, choices=("U1", "U2", "U3"))
    s.add_argument("--audit-before")
    s.add_argument("--npm-oracle")
    s.add_argument("--npm-actual")
    s = sub.add_parser("chunks")
    s.add_argument("--dist", required=True)
    s.add_argument("--write")
    s.add_argument("--expect")
    s = sub.add_parser("scan-dist")
    s.add_argument("--dist", required=True)
    s.add_argument("--expect-ort-template", action="store_true")
    s = sub.add_parser("fixture-write")
    s.add_argument("--raw", required=True)
    s.add_argument("--old", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--source", required=True)
    s = sub.add_parser("fixture-check")
    s.add_argument("--file", required=True)
    sub.add_parser("selftest")
    a = ap.parse_args(argv)
    return {"lockdiff": cmd_lockdiff, "chunks": cmd_chunks, "scan-dist": cmd_scan,
            "fixture-write": cmd_fixture_write, "fixture-check": cmd_fixture_check,
            "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
```

Notes on the aid: `chunks` strips an 8-character hash before the extension, so a name such as `ort-wasm-simd-threaded.wasm` is shortened the same way on both sides and still compares correctly. `fixture-write --old` reads only the `note` field, from the saved 3.8.1 copy `$RUN\fixture-3.8.1.json` (M0), so the MR3 restore can rerun the same command.
