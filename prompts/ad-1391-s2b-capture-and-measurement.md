# AD-1391 S2b (#1968): the map capture, its audit hook, host storage and vouching, the nightly's map hook, and the quiet-window capture measurement

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02. **Revised by:** the orchestrator, 2026-12-02 (two pinned CPython line numbers; see section 17). **Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (T-2 to T-4; see section 17).
**Revised by:** claude-architect, 2026-12-02 (capture environment, measurement carry rule)
**Revised by:** claude-architect, 2026-12-02 (spawn program names, pass logs, the Builder's readings)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (round-1 review repairs: stop rules, pass containment, checkout recheck, hook install, stated store premise, stale text; P-18a to P-20a, tests 46 to 50, rows M60 to M69)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (round-2 review repairs: interruptible scratch walk, after-analysis check inside the scratch, acknowledged hook registration, one read per stored file and write-once names, corrected S2b-R3; P-21a to P-24d, tests 51 to 58, rows M70 to M84)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (A5, test-only: the M3 campaign's three attribution findings; tests 4, 21, 46 and rows M4, M25, M61; no production block changed)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (A6, round-3 review repairs: the scratch walk back on `os.walk` with fresh sizes and pruned junctions, clocks held, `process_timing` markers, the sibling sweep; P-25a, P-25b, P-26a to P-26j, tests 59 to 61, rows M85 to M88)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (A7, round-4 review repairs: the walk's stop-latency bound stated truly in comments, docstrings and contract with the walk's code unchanged, test 43's helper without its 30 s deadline, file links recorded in D16, the two sweep tables; P-27a to P-27g, test 62, rows M89 and M90)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (A8, round-5 review repairs, text only: R5-1 and R5-2, and the sweep of the absence, invariance and no-change sentences A6 and A7 added; this file only)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (A10, S2b-T: `process_timing` marks on two timing tests, P-28a and P-28b; the carry list and the scope check)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (A12, S2b-T round 3: a tracer-aware budget in the BF-850 test and the provisional capture limit at 4500 s, P-29a to P-29d, row M91, and the text that limit makes false)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (A14, S2b-F: the constants frozen from measurement run 3b, the task's 8-hour limit and its pins, P-30a to P-30h; the F11 ruling)

**File in the repository:** `prompts/ad-1391-s2b-capture-and-measurement.md`. Slice 1 of 2 of batch **B4a** of AD-1391 part 1 (the Architect's ruling of 2026-12-02, `consult-next`): S2b (this prompt), then P2a (its own prompt), then one unflagged broad gate `ad-1391-b4a`. S2b does not need the AD-1270f promotion (only S3b does: #1968 comment 7293813809 row 2; comment 7269153503 decision 7).
**Status:** ready to build with **provisional constants**. It is **frozen** only after the quiet-window capture measurement (section 9) and the freeze amendment that sets the constants from it (section 10). **Owning issue:** #1968. Commit and PR text say `Refs #1968` and never hold `fix`, `close` or `resolve`, even inside another word (`fixture`, `prefix`, `closed`). **Number:** none allocated (a slice of AD-1391); no new AD or BF.
**What it builds:** row 2's "S2b (capture, audit hook, host storage, vouching, `default_map_hook`)" and row 3's "the map hook in S2b" (comment 7293813809); the carried requirements **S2a-C1 to S2a-C4** (`prompts/ad-1391-s2a-probe-column-and-exact-globs.md:1662-1665`); the carried item **S1c1-F4** (`prompts/ad-1391-s1c1-module-level-edits.md:2023`).
**Base:** `origin/main` `6b30f771c9f0f73b2c056ce3fa791ed83b01539f` (tree `ad827379371c8d4fa467d824171f51be9d629d0a`), after B3a (#2023) and B3b (#2025). Batch C2 (#1905) is in its gate and touches none of these files. Blobs at the base (`git rev-parse 6b30f771:<path>`):
- `scripts/select_tests.py` `d69bd7d159a9e54c6d8868359a8ad39facc04acd` (P-1 to P-14d; then P-15a, P-15b and P-16a to P-16c, applied with the tests, section 3 step 2)
- `scripts/nightly_gate.py` `68323b94ee8282970d92f271fc7b454929756e9b` (G-1 to G-3)
- `tests/test_ad1270f_impact_selector.py` `54ba0a26e3f675d841f03a5b07da1c38166210f7` (T-1 to T-4)
- `docs/development/nightly-gate.md` `e37ab4d6d793063fc382228c8cf8d5f9bd82fc0e` (D-1, D-2; then P-16d, applied with the tests)
- `PROGRESS.md` `c5eb677030b3a5667ffbd89c15a28a4074710f46` (R-1), `DECISIONS.md` `7e8a6c3dd1d187ad5bcb27535c3dd8516881a2c6` (R-2)
- new: `scripts/_capture_audit.py` (N-1; then P-17a to P-17e, applied with the tests), `scripts/_capture_pytest_plugin.py` (N-2), `scripts/testmap_store.py` (N-3), `tests/test_ad1391_map_capture.py` (section 6)

**Line endings:** every edited file is `i/lf w/crlf` (`git ls-files --eol`). The blocks are LF: match after normalising. ASCII only.
**Estimated tests:** `tests/test_ad1391_map_capture.py` new, 62 functions after the round-4 repairs (166 collected: M5's 164 plus test 62's two cases; M5's 164 were M4's 160, plus tests 59 to 61 and test 53's [directories]; the file runs 144 nodes in a capture's pass 1 and 22 in pass 2; seven run a planted capture of a few seconds each, test 50 three times; tests 6, 7, 24, 26, 27, 40, 42, 44 to 46, 48 to 52 carry `process_timing`); `tests/test_ad1270f_impact_selector.py` three tests rewritten (T-1, the capture test; T-2 and T-3, the neutral test; T-4, the rename test), none added; no other test file changes.

---

## 1. Problem

The selector can read a map's open-tracking evidence (`data_readers`, S1b) and its child-coverage flag (`data_readers_cover_children`, S2a), but nothing writes either, and the capture that exists cannot produce a usable map on this host:

1. **The capture is serial, single-process and per-function.** `capture_map` runs `coverage run ... -m pytest` with `dynamic_context = test_function` and `-n 0` (`scripts/select_tests.py:2186-2213`, `:2100-2110`). The full suite at `-n 0` is far past any nightly window (75.4 min at 3 workers, `.github/agents/orchestrator.agent.md:160`), and the design calls for `pytest -n 12 --cov-context=test` (comment 7269153503, decision 5).
2. **On Windows it loses every context (S1c1-F4).** It normalises coverage's file names before it asks for their contexts (`:2223-2233`); coverage looks a name up by exact key (`coverage/sqldata.py:444-451`, `:1076-1078` at coverage 7.13.5), so `src\probos\alpha.py` asked as `src/probos/alpha.py` answers `{}` and every test is uncontexted (`prompts/ad-1391-s1c1-module-level-edits.md:2023`).
3. **No open tracking.** Nothing records which test opened which data file, so `data_readers` is absent in every map and no data path can be neutral (`:1007-1013`).
4. **No storage, binding or freshness.** A map is written to `logs/gates/testmap-<tree>.json` (`:2246-2248`) and `--select` takes the newest such file (`:2944-2948`). Nothing binds a map to a green full receipt, and no reader refuses an old one. The design keeps maps on the host at `%LOCALAPPDATA%\ProbOS-gate\maps`, valid 28 h, bound to a green full receipt (decision 5).
5. **The nightly never captures.** `default_map_hook()` returns `NoMapHook` (`scripts/nightly_gate.py:166-168`), so every green night records `map = not-built` (`scripts/nightly_status.py:106`).
6. **Three carried requirements have no implementation.** S2a-C1 (write the flag only when the hook ran in every Python child), S2a-C2 (an open outside any test's context is doubt, never dropped), S2a-C3 (a data path absent at the map's base is never neutral) (`prompts/ad-1391-s2a-probe-column-and-exact-globs.md:1662-1664`).

The S2 gate read **PROCEED** (comment 7334848330: probe column 51/79 = 64.6%, `100 x 51 = 5100 <= 70 x 79 = 5530`), so S2's capture is built. That projection assumed the flag can be true on the real suite; only this slice's capture can show whether it is (section 9, figure F11).

## 2. Solution and decisions

**D1. Two passes under `--cov-context=test`.** Pass 1 runs `-m "not process_timing"` on W xdist workers (`--dist=loadfile`); pass 2 runs the files holding the marked tests, `-m process_timing`, at `-n 0`, as the gate's serial pass does (decision 4; BF-1030's marker). Both use pytest-cov with `--cov=src/probos`, a per-pass rc file (`relative_files = True`, its own `data_file`) and `--cov-report=` (none). The context of a line is `<node id>|setup`, `|run` or `|teardown` (pytest-cov 7.0.0, `src/pytest_cov/plugin.py:445-447`); the capture turns each into the dotted name `context_for_node` gives, so the selector's context index (`:511-538`) is unchanged. Empty-context lines (import time) are dropped, as today.

**D2. Coverage is read by the recorded name (S1c1-F4).** `contexts_from_coverage` asks `contexts_by_lineno(raw)` and normalises only the name it writes into the map.

**D3. The audit hook, installed at interpreter start in every captured Python process.** The capture writes a scratch directory holding a generated `sitecustomize.py` and copies of `scripts/_capture_audit.py` (as `_probos_capture_audit.py`) and `scripts/_capture_pytest_plugin.py` (as `_probos_capture_plugin.py`), and puts it first on `PYTHONPATH`. `site` imports `sitecustomize` at start (CPython 3.12.13 `Lib/site.py:564-568`, `:629`), so every Python process that keeps the capture's environment and is not started with `-I`, `-E` or `-S` installs the hook. Each process writes its own record file: `start` (its token, its parent's token), `open` (repository path, reader), `spawn` (event, program), `error`. One `os.write` per record on a descriptor opened before the hook is added, so a record exists before the open it reports (the `open` event fires before the OS call: CPython v3.12.13 `Modules/_io/fileio.c:366`), and a killed process keeps what it wrote.

**D4. Attribution (S2a-C2).** The plugin sets `PROBOS_CAPTURE_CONTEXT` to `<node id>|setup`, `|run` or `|teardown`, to `""` after each test, and to `""` while a fixture wider than a function sets up. An open is read by the test file of the node id only in `setup` and `run`; everything else (collection and import time, a session/package/module/class fixture's setup, every teardown, between tests) records reader `""`: **doubt**. A doubted path goes to the map's new key `data_doubt`; rule 3 sends it to `data-unmapped` even when a test names it. Children inherit the variable, so a child's opens belong to the test that was running when it started.

**D5. The child-coverage flag (S2a-C1).** Each `start` names the token it inherited; each process counts the process-creation audit events it raised (`_winapi.CreateProcess`, `os.system`, `os.spawn`, `os.exec`, `os.startfile`, `os.posix_spawn`; `subprocess.Popen` is not counted, because on Windows it raises `_winapi.CreateProcess` too: CPython 3.12.13 `Lib/subprocess.py:1534-1538`; `_winapi.CreateProcess` raises its own event: `Modules/_winapi.c:1255-1256` at v3.12.13). A spawn of a program in the closed list `NON_PYTHON_PROGRAMS` expects no child record; every other spawn, including an unknown program, expects exactly one. `data_readers_cover_children` is `true` only when: the platform is Windows; no record is unreadable and no `error` record exists; each pass has exactly one root; every process's children equal its expected count (no deficit and no surplus); and no `start` names an unknown parent. Anything else writes `false`, which is safe (rule 3 then keeps `data-read-by-code`). Off Windows the flag is always `false` (the capture runs on this host only).

**D6. A capture inside a capture.** A test that runs the capture (this slice's own tests, `test_capture_map_*`) starts Python under a second capture's environment. `capture_environment` passes every enclosing capture on in `PROBOS_CAPTURE_OUTER`, a JSON list of `[records directory, token]` pairs (the base's own list, plus the base's records directory and token when it has them); the inner root, on start, writes one `start` into each listed directory naming that pair's token, then drops the variable. So every enclosing capture counts the inner root as the hooked child it is, and the nightly's own capture can still read `true`. A malformed list is ignored: the enclosing capture then sees a deficit and writes `false` (safe).

**D7. Absent at the map's base (S2a-C3).** `select` asks `git cat-file -e <map base>:<path>` for each changed data path when the map has open-tracking evidence; any failure reads as absent. `classify_data_path(..., at_base=False)` returns `data-unmapped` wherever it would have returned neutral.

**D8. Map schema.** `MAP_VERSION` becomes `"2"` (the capture procedure changed: contexts, passes, open tracking), so any older map fires `map-schema`. New optional key `data_doubt` (a list of strings; absent means none; anything else voids `data_readers`). `SELECTOR_VERSION` stays `ad-1391.2`: the selector's new behaviour applies only to maps that carry evidence, which only a version-2 map can, and the probe's output stays byte-identical (section 8).

**D9. Host storage.** `%LOCALAPPDATA%\ProbOS-gate\maps` (`select_tests.default_map_store`), outside both repositories and the vessel's data. Immutable map files `testmap-<UTC yyyymmddThhmmssZ>-<commit12>.json` (name order is time order) and one vouch, `current.json`, written last and atomically. The store keeps the newest `MAPS_KEPT` maps and never removes the vouched one.

**D10. Vouching and freshness.** The vouch binds the map (name, sha256) to its commit and tree and to the green full receipt of that commit (absolute path, sha256), with `captured_at` and `vouched_at`. `load_vouched_map` (selector side) re-checks every binding, re-reads the receipt (schema 1, wrapper and pytest exit 0 as integers, not preflight-only, `tree.head` and `tree.head_tree` equal to the vouch), and refuses a vouch older than `MAP_FRESH_FOR` (28 h) or later than now. A selected receipt (S3b, no `schema_version`) is refused by the schema check. `--select` without `--map` reads the store through the vouch; `--map PATH` keeps today's unvouched read for out-of-band use.

**D11. The nightly's map hook.** `default_map_hook()` returns `testmap_store.CaptureHook`, built with this script's own checkout (the launcher put it on the night's commit), the default store, `nightly_status.MapOutcome` (injected, so `_map_outcome`'s `isinstance` check holds: `scripts/nightly_gate.py:484-491`) and the wrapper's `GateLock`. `capture` refuses unless the checkout's HEAD and tree are the night's and the receipt is their green receipt, takes the gate lock (held: `refused`), captures, publishes (`captured`). `revouch` renews the vouch of the map already captured on that commit and receipt (none: `refused`). A failed capture is `error`. The verdict never changes (`:477-492`).

**D12. Stop rules and the workers rule, built in.** Every capture (the nightly's and the CLI's) stops at `CAPTURE_TIMEOUT_SECONDS`, at `CAPTURE_MAX_SCRATCH_BYTES` in its scratch directory, or at `CAPTURE_MAX_COMMIT_PERCENT` of the commit limit, judged after each wait of up to 10 s (`CAPTURE_POLL_SECONDS`) for a running pass to exit, so two judgements are that wait plus one judgement's own time apart, and inside each scratch walk (D16; A7 corrected "checked every 10 s"); it kills the pass's process tree and returns no map. Without an explicit worker count it reads the commit charge first: at or below 58% it uses 8 workers; above that (or unreadable) it refuses. The 8 is the standing order's first lower count (`.github/agents/orchestrator.agent.md:162`); the 58% bound is frozen from the measurement (section 10, A14). `--capture-map` holds the gate lock for the whole capture.

**D13. The capture imports the checkout it runs in.** The shared venv's editable install (`d:/ProbOS/.venv/Lib/site-packages/__editable__.probos-0.1.0.pth`, one line `D:\ProbOS\src`) names the main checkout; nothing in `pyproject.toml` (no `pythonpath` key) or in either `conftest.py` under `tests/` puts a checkout's `src` on `sys.path`; the gate's pytest sets it (`scripts/run_test_gate.py:879-882`). `capture_environment` puts the hook directory, then `<repo_root>/src`, then the caller's entries on `PYTHONPATH` (P-15a, P-15b). Without it a capture run from a worktree imports the main checkout, `--cov=src/probos` measures no file under the worktree (`contexts_from_coverage` keeps only files under the checkout), and the run ends after a full instrumented pass, red or with `no test context`: less evidence, never a wrong map, but an hour lost. The nightly (main checkout) is unchanged in effect: the entry names the directory the editable install already names. Rejected: a documentation-only rule (leaves every worktree capture wrong, and every orchestrator capture runs in a worktree); an `import probos` refusal before pass 1 (it guards what P-15 removes by construction; the only entry ahead of `PYTHONPATH` is the working directory, which holds no `probos` package, and any residual ends in an existing refusal).

**D14. Pass logs kept (P-16).** Each pass's log (`<scratch>/<pass>.log`) is deleted with the scratch directory, so a red or stopped capture named no failing node. When `census` is given, every pass that returns from `_capture_pass` (green, red or stopped) is copied beside it as `<census stem>-<pass>.log` by `keep_pass_log`: whole up to `PASS_LOG_KEPT_BYTES` (256 KiB), else its first 16 KiB, one marker line and its last 240 KiB (pytest's short summary, `FAILED <node>`, is at the end). `passes[].log` names the kept file or `None`. An `OSError` is reported on stderr and changes neither the return value nor the errors (log-and-degrade). No figure is read from a log. Rejected: the whole log unbounded; node ids parsed into the census (duplicates pytest's own summary). A run stopped by hand (Ctrl+C) returns no census and no log: section 9's log holder covers the measurement.

**D15. Naming a spawned program (P-17).** The audit argument the draft relied on is wrong on this interpreter: CPython 3.12.13 declares `_winapi.CreateProcess`'s `command_line` a `PyObject *` (`Modules/_winapi.c:1240`) and audits it with the `u` format (`:1255-1256`, `"uuu"`), so the event's second argument is not the command line (measured: `'\x02'` for every ordinary spawn, application name `None`); the application name and current directory are declared `const Py_UNICODE *` (`:1239`, `:1243`) and arrive correctly (measured: `shell=True` gives `C:\WINDOWS\system32\cmd.exe`). So the hook never reads `_winapi.CreateProcess`'s command line, on any version. It names a spawn, in this order: (1) for `_winapi.CreateProcess`, the name left by the `subprocess.Popen` event that **the same frame** raised just before on **the same thread** (`subprocess` raises it with the final executable and command line and passes those same values to `_winapi.CreateProcess`: `Lib/subprocess.py:1534`, `:1538`); (2) the event's application name when it is a string (`multiprocessing` passes the interpreter's path: `Lib/multiprocessing/popen_spawn_win32.py:59`, `:64`, `:75-77`); (3) for the other events, as before; (4) otherwise `?`, which expects one hooked child. `subprocess.Popen` is still not counted and writes no record: it leaves `(frame, name)` in thread-local state, which the next `_winapi.CreateProcess` of that thread always clears and uses only when its caller is that frame object; a `Popen` whose process never starts leaves a name no other caller can take (the frame object is held until the thread's next `Popen` or `_winapi.CreateProcess` event). **Safety:** a wrong name is unsafe only if it lands in `NON_PYTHON_PROGRAMS` for a spawn whose child is an unhooked Python; a name comes only from the arguments the spawn itself was given, so that needs the program to be misnamed by its own caller. **Rejected:** pairing a `Popen` name with the next `_winapi.CreateProcess` of the thread without the frame check (a failed `Popen`, e.g. an argument the C conversion refuses before the audit, would hand its name to a later direct caller such as `multiprocessing`); trusting the command line when it "looks usable" (a heuristic over memory contents; and no fixed version is verified); count-only without names (the flag could never be true on a suite that runs `git`, and the freeze could not set `NON_PYTHON_PROGRAMS` from the census).

**D16. Stop rules read at every boundary (round-1 finding 1, P-18d, P-18e, P-18g).** `_Watch.stop_reason` judges the deadline and the commit charge before it walks the scratch directory and, since round 2 (P-21a, P-21b), again inside the walk, whenever its count of entries has reached the next multiple of `SCRATCH_WALK_CHECK_ENTRIES` (1,000), so a limit crossed during a walk is judged at the walk's next check (round 1's "the walk never delays either" was false: a crossing during the walk waited for its end; round-2 finding 1 measured 2.9 s past the deadline with 30,000 files). **The bound (A7, round-4 finding 2; every statement of it in code and contract is listed in section 16, item 20, table A).** Between two checks the walk measures at most 1,000 files and counts at most 1,000 entries plus the subdirectory names of one directory (the one whose count makes the second check). Besides those it does work no check can interrupt, because `os.walk` does it between two of its yields or the prune does it before the check: the listing of each directory it reaches (whole, before `os.walk` yields it: CPython 3.12.13 `Lib/os.py:365-423`), the prune's junction test on each subdirectory name (`os.path.isjunction`: one `os.lstat` on Windows, `Lib/ntpath.py:284-290`), `os.walk`'s link test on each subdirectory the prune kept when it resumes after a directory (`Lib/os.py:425-432`; for the directory being walked at a check, these come after that check), and one attempt on each directory it skips because it cannot be listed (its open or its listing up to the error, `Lib/os.py:365-370`, `:375-384`, `:418-419`; then straight on to the next). That work grows with the widths of the directories reached and with the number of pending directories that cannot be listed. Rounds 3 and 4 stated "1,000 entries plus at most one directory's listing, however many files the directory holds": it left out the junction tests (the reviewer's R4-2 probe: 2,501 metadata reads after a listing, before the next check), the link tests and the skipped directories. **The claim is corrected and the walk is unchanged** (the orchestrator's docstring-stripped AST comparison of `scripts/select_tests.py`, M5 against M6: equal, 193 top-level statements; M4 against M5, the negative control: different; repeated by the round-5 review), because the link tests run inside `os.walk` between yields, where no caller can check: making them checkable means writing the walk by hand again, the source of all three round-3 findings (test 62 pins the order the bound relies on: one listing, the check, then `os.walk`'s link tests). **The walk itself (round 3, P-25a; round-3 findings 1 and 2 and the junction clarification).** Round 2's hand-written `os.scandir` walk with the listing's cached sizes is replaced, because it lost three things the stdlib walk had: a file removed after its directory was listed was still counted on Windows (finding 1: 123 bytes reported for a deleted file, which can stop a valid capture), and an error while a listing advances escaped (finding 2: `PermissionError` from `directory_bytes` where `os.walk` returned `[]`). `directory_bytes` is `os.walk` again (top down, `followlinks=False`), so a directory whose listing fails, at its start or part-way, is skipped as the stdlib skips it (CPython 3.12.13 `Lib/os.py:365-384`); each file's size is read fresh with `os.lstat`, so a removed file is skipped; and junctions are pruned in place with `os.path.isjunction`, because `os.walk` on 3.12 descends a junction (its no-follow test is `os.path.islink`, `Lib/os.py:431`, which a junction fails; measured by the orchestrator on 3.12.13 with a real junction). **The brief's "old-total parity" holds for ordinary files and directories only:** a link or a junction to a directory is neither followed nor counted, as P-21a decided (following one counts bytes outside the scratch directory, a false stop, and can loop); a link to a file is counted as itself. **File links (A7, the round-4 review's R4-3):** a link to a file is measured with `os.lstat`, as itself: a deliberate change from M3, whose `Path.stat()` followed it to its target. The brief's parity requirement is this paragraph's and no more. Native file-link behaviour is unverified, because this host refuses to create symlinks without a privilege it does not grant (Windows error 1314): a retained assumption. The check stays: every file name and directory name is counted, and `check` runs once whenever the count has reached the next multiple of `SCRATCH_WALK_CHECK_ENTRIES` (one call, however many multiples the count passed), after a directory's subdirectory names are counted and before each file is measured. **Cost** (the orchestrator's `probe-walk-cost-r4.py`, 2026-12-02, 30,000 files, three repeats, identical totals): 1.76 to 1.86 s per walk, against 0.02 to 0.03 s for cached `os.scandir` sizes and 2.2 to 3.0 s for M3's `os.walk` plus `Path.stat`; in that probe's tree (one directory of 30,000 files, `probe-walk-cost-r4.py:12-13`) the checks fall about 60 ms apart, after one uninterrupted listing of the 30,000 entries (about 0.03 s). **Rejected:** keeping the cached sizes and correcting the removal claim (a removed file then stops a valid capture); a hand-written walk with its own iterator guard (it replaces what the stdlib already does, the source of all three round-3 findings). **What the scratch holds:** the hook directory, one record file per hooked Python process, the plugin's collected-node files, the coverage data files and the pass logs; the tests' own temporary files are not in it (`capture_environment` sets no `TMP` or `TEMP`). Its file count at the end of a real pass is unmeasured (F9's `record_files` gives the record part); no bound here depends on it. **Rejected:** a walk-time budget (a new stop reason and a new constant for the freeze to set, where the in-walk check bounds the delay without either); a second thread that judges the deadline and the charge while the first walks (two threads that may each end the pass, for a delay the in-walk check already bounds). `run_capture_pass` reads the rules before it starts a pass (pass 2 is not started past the deadline), at every poll, and once more after the pass exits, so a pass that ends between two polls is judged and its end-of-pass scratch size is sampled (F4). `capture_map` reads them once more after its in-process analysis, inside the scratch directory's context and before its deletion (round 2, P-21c: round 1 read them after the context had ended, so the scratch rule walked a deleted directory and the charge was sampled during the teardown, which could discard a finished capture; the checkout recheck, which needs no scratch, follows the context): that analysis cannot be interrupted, so the bound there is "no map past a limit", not a kill. A pass judged after its exit is stopped even if it was green: the outcome is "a limit was seen crossed", whenever it was seen.

**D17. Every pass is contained from its start (round-1 finding 2, P-18c, P-18e).** A pass runs under the gate's own process supervisor (`scripts/_gate_process_supervisor.py`), which blocks on its stdin until `run_test_gate._ProcessTreeGuard` has put it in a Windows Job object with kill-on-close (POSIX: its own session), and only then starts the pass's command. Every return of `run_capture_pass`, green, red, stopped or raising, closes the guard (`end_pass_tree`): on Windows that kills every process still in the job, descendants of a root that has already exited included; on POSIX the supervisor ends its child's session when the child exits and when it is signalled. The supervisor runs on the base interpreter (`sys._base_executable`, as `multiprocessing` does: `Lib/multiprocessing/popen_spawn_win32.py:26`, `:63-64`), because the venv's `python.exe` on Windows is a launcher that starts the real interpreter as a child, which could exist before the job does; and with `-I`, so the capture's hook does not load in it: it writes no record and its child inherits the capture's environment unchanged, so the records keep their shape (the pass's root is still pytest; a hooked parent of a supervisor sees its one hooked child through the inherited token or, for a nested capture, the D6 chain). **Reused, not copied:** the guard and the supervisor are the gate's, reached through `_load_sibling("_select_tests_run_test_gate", "run_test_gate.py")`, which the CLI capture already uses for `GateLock` (`scripts/select_tests.py:3985` at `bbb5db30`); `run_test_gate.py` never loads `select_tests.py`, so there is no cycle and no new import. `_ProcessTreeGuard` is a private name of a sibling script, used as this file already uses `_PYTEST_CONFIG_OVERRIDES` (test 5 pins it): test 48 executes it, so a rename fails a test, never silently. **Ranked and rejected:** (b) a snapshot of descendants before the kill plus a liveness check after it: on Windows the orphans of an exited root are found only by a recorded parent PID (reusable), and a process started between the snapshot and the kill escapes; it can report a survivor, never prevent one; (c) a recorded limitation: a test that leaks a process would outlive the capture and the gate lock it released; (a2) a copy of `_WindowsJob` (about 90 lines of `ctypes`) in this file: duplication with no gain over loading the gate's; (a3) a public alias in `run_test_gate.py`: it would add the release-authority file to this batch for a name change.

**D18. The checkout is rechecked after the passes (round-1 finding 4, P-18f, P-18g).** The map declares the HEAD read at the capture's start (inside the gate lock on both paths: the CLI takes it before `capture_map`; the hook takes it before calling the capture). After the analysis, `checkout_change` reads HEAD, its tree and `git status --porcelain=v1 --untracked-files=no` again; a moved HEAD or a tracked file that differs writes no map (an error, not a refusal: the hook reports `error`). A change made and undone during the capture is not seen: **S2b-R4** (section 16).

**D19. A hook that cannot be installed ends its process (round-1 finding 5, P-19a to P-19c).** `site` catches an `Exception` from `sitecustomize`, writes one line and runs the program on (CPython 3.12.13 `Lib/site.py:564-581`). So `install()` wraps everything after its variables check: on any `Exception` it writes an `error` record when its descriptor is open (which voids `data_readers` and `data_doubt`), writes one line on stderr, and calls `os._exit(INSTALL_FAILED_EXIT)` (86) before any code of the process's own runs. A process that could not install therefore opens nothing unrecorded and runs nothing a test could rely on: a test that started it fails (the capture is red) or it was a child whose failure the test tolerates, in which case it did nothing. Writing `start` last instead was rejected: an empty record file already means "died before its first write" (`read_audit_records` accepts it), so a failed install would read as a death while the process ran on unhooked. **Round 2 (P-23a to P-23d; round-2 finding 3):** no exception is no proof that the hook was added. `sys.addaudithook` first raises the `sys.addaudithook` audit event; when an earlier hook raises there, CPython suppresses the exception and returns without adding the new hook ([the 3.12 docs](https://docs.python.org/3.12/library/sys.html#sys.addaudithook): "the new hook will not be added and the exception suppressed. As a result, callers cannot assume that their hook has been added unless they control all existing hooks"; [the source at v3.12.13](https://raw.githubusercontent.com/python/cpython/v3.12.13/Python/sysmodule.c), `sys_addaudithook_impl`: "We do not report errors derived from Exception"; the docs name `RuntimeError`, the source clears any `Exception`; the repair holds for either; the orchestrator measured the suppression on 3.12.13, venv and base interpreter). So `install` raises `INSTALLED_EVENT` with an empty list right after the registration; only this hook appends its token; anything but `[token]` raises `RuntimeError` inside the `try`, which takes the existing `error`-record and exit-86 path. `start` stays the first record: an `error` after it already voids the evidence (test 49's shape), and moving it after the acknowledgement would give a refused install a file whose first record is `error`, a second shape for the same outcome. An earlier hook that raises on `INSTALLED_EVENT` itself takes the same path (the exception propagates from `sys.audit`). Reach: a process with an audit hook installed before `sitecustomize` (a `.pth` file in a site directory, an embedding host); none is in this repository (`addaudithook` occurs once under `scripts/`, in `install`). **Swept, holds:** a failed `import _probos_capture_audit` in the generated `sitecustomize.py` is caught by `site` and the process runs on, but it then wrote no `start`, so D5 counts it as an unhooked child (the flag goes false), the existing accounting.

**D20. One store writer at a time, by the caller (round-1 finding 3, P-20a).** `publish` and `revouch` take no lock of their own; their only caller is `CaptureHook`, called by the nightly's run stage under `nightly.lock` (`scripts/nightly_gate.py:733-754`), and `publish` also runs under the gate lock (`scripts/testmap_store.py:213-245`: the lock entered at `:215`, `publish` called at `:236`). A second writer at the same moment needs a second nightly (another `--state-root`, or another clone's nightly on the same host, which shares `%LOCALAPPDATA%`); its worst case (corrected in round 2, P-24a: round 1 claimed the restored vouch "names a map still stored", which round-2 finding 5 disproved by execution from the supported older-current store state) is a re-vouch that checked the vouch before a publish replaced it and then writes the older vouch back; when that publish pruned the map the older vouch names, the selector refuses the store (an unreadable map: `map-missing`, fail-broad) until the next publish. Two publishes of one commit in one second: the second is refused (D21). Since D21 no interleaving makes the selector use a map other than the one the vouch names, bound to its receipt. No property of section 12 is broken (the outcome is less evidence, never a usable wrong map), so no lock is added; the premise is stated in the module docstring and recorded as **S2b-R3**.

**D21. Each stored file is read once between its check and its use; a stored name is written once (round-2 finding 4, P-22a to P-22d, P-24b to P-24d).** Round 1 hashed the vouched map and then parsed it from a second read, and hashed the receipt and then judged it from a second read; `publish` validated the map and the receipt from one read each and stored and hashed them from a second; and a stored name could be overwritten with other bytes (`_write_atomic` uses `os.replace`), which a second publish of one commit in the same second does (the name is `testmap-<UTC to the second>-<commit12>.json`). Round-2 finding 4 executed the reader's window: a map parsed under another map's vouch. Now: `load_map` is `parse_map` over one read; `vouched_map_bytes` reads the map and the receipt once each and returns the map's bytes, which `load_vouched_map` parses; `receipt_problems` is `receipt_bytes_problems` over one read; `publish` reads the map and the receipt once each, validates, stores and hashes those bytes, and stores the map through `_store_new` (exclusive create, written in full before any vouch names it; the same bytes again are accepted unchanged, other bytes refused). Peak memory: one copy of the map, as `load_map` already held; `revouch` (through `vouch_problems`) now also holds one copy where it streamed. The vouch (`current.json`) stays replaceable by design and is read once (`read_vouch`). **Rejected:** a lock shared by the writers and the reader (the reader's window is in the reader: a writer-only lock does not close it, and the selector would then block on the nightly); content-addressed names (a change to `STORED_MAP_NAME`, `prune`'s order and every stored-name test, for what exclusive creation already gives).

**Provisional constants.** Section 10 lists every constant the measurement sets. The build uses the values written in P-3 and N-3; the freeze amendment replaces them.

**Heavier designs rejected (one line each):**
- *pytest-testmon instead of our capture.* It stores its own database and older releases list data files as untracked ([PyPI 0.9.x](https://pypi.org/project/pytest-testmon/0.9.16)); S1/S2a already built rule 3 on coverage contexts.
- *strace/DLL-injection file tracing (Fabricate, tup) to cover non-Python children too.* Native tracing on Windows adds an injected component to every process; S2a-C1 accepts that non-Python children are not covered, and the key's name says so.
- *Per-process coverage in children (`[run] patch = subprocess`).* The map needs which test opened what, not children's lines; process code already fails broad (`process-code`).
- *A separate `collect-only` run for the uncontexted census* (`_collect_nodes`, `:2113-2139`). The plugin writes each process's collected and deselected node ids during the passes; a third run would add minutes.
- *A per-test-file "uncovered children" list instead of one flag.* Finer, but S2a's flag is global; if the measurement reads `false`, that list is the follow-up (section 9, F11), not this slice.
- *Bumping `SELECTOR_VERSION`.* It changes the probe's header bytes and buys nothing that `MAP_VERSION = "2"` does not already enforce.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Orchestrator (oracle) | **M1** (done: `d0e13dfd`): P-1 to P-14d, N-1 to N-3, G-1 to G-3, D-1, D-2, T-1 to T-4 in document order, each SEARCH once at its turn, committed locally. |
| 2 | Builder | **The tests milestone:** on M1, in document order, apply P-15a, P-15b, P-16a to P-16c (`scripts/select_tests.py`; blob `e051fe230eb24e3673cfc3c4d17299fa6a424824` after P-15b, an intermediate value, and `dba51b2ce27f13c21837b82c4a2a1a66477b44e8` after P-16c), P-17a to P-17e (`scripts/_capture_audit.py`; blob computed by the orchestrator's oracle) and P-16d (`docs/development/nightly-gate.md`; blob `f6b8f4b0eb27f2dd1b549f93dca9cdbc56c3ef36`), and write the new test file (section 6) in the same milestone; focused command (section 6); the probe's byte check (section 8); stage explicit paths, `git diff --cached --stat`, commit locally: `#1968 S2b: the capture tests and the capture environment (Refs #1968)`. |
| 3 | Orchestrator | One focused check on the tests commit (section 6). |
| 4 | Orchestrator | **The quiet-window capture measurement** (section 9) on the tests commit. The Diff Reviewer (section 12) starts reading in parallel and runs no pytest while the capture runs; every lane's tests (this slice's campaign, P2a's campaign) wait until it ends. |
| 5 | Orchestrator's lanes | The mutation campaign of record (section 7) on the tests commit, with the sha256 of the seven code and test files recorded; never while a capture runs. |
| 6 | Orchestrator | The Diff Reviewer until READY; repairs through this contract (delta rounds), and the campaign rows a repair touches rerun. |
| 7 | Orchestrator | **The carry check** (section 9, "Carry to the reviewed candidate"): the figures stand for the reviewed candidate, or the measurement is repeated on it. |
| 8 | Architect | **The freeze amendment** (section 10): a prompt-only commit that sets the constants from the measurement. |
| 9 | Builder, then orchestrator | Apply the amendment; rerun the focused command and the rows section 10 names; delta review. Then apply R-1 (with the frozen values) and R-2, regenerate the AD ledger pair (section 11), stage explicit paths, `git diff --cached --stat`, commit locally: `#1968 S2b: frozen capture constants and the trackers (Refs #1968)`. **S2b is frozen.** |
| 10 | Orchestrator | P2a (its own prompt; its C-1 anchors on S2b's R-1 bullet as committed in step 9), then the B4a gate (section 11). |

**Round-1 repairs (2026-12-02).** The round-1 review (BLOCKED, six findings) is repaired by P-18a to P-18g, P-19a to P-19c and P-20a (section 5, "Section 5R") and tests 46 to 50 (section 6). The Builder applies them on the tests commit (`bbb5db30`) in that order, each SEARCH once at its turn, writes the five tests, runs the focused command and the probe's byte check, and commits locally: `#1968 S2b: round-1 review repairs (Refs #1968)`. That commit is the new candidate: the orchestrator's oracle confirms the blobs, the measurement (step 4) runs on it (the one on `bbb5db30` was stopped before any capture started), the campaign of record (step 5) runs on it, and the delta goes to the Diff Reviewer as round 2. If any row already ran on `bbb5db30`, rerun the rows section 7 names under "Rows and the round-1 repairs".

**Round-2 repairs (2026-12-02).** The round-2 delta review (BLOCKED, five findings, each reproduced by the orchestrator on M3 `c96c654b`) is repaired by P-21a to P-21c, P-22a to P-22d, P-23a to P-23d and P-24a to P-24d (section 5, "Section 5R2") and tests 51 to 58 plus test 47's stub (section 6). The Builder applies them on M3 in that order, each SEARCH once at its turn, writes the tests, runs the focused command and the probe's byte check (section 8: `load_map` now parses through `parse_map`, so the probe's bytes are rechecked), and commits locally: `#1968 S2b: round-2 review repairs (Refs #1968)`. That commit is the new candidate: the orchestrator's oracle confirms the blobs; the measurement of record (step 4) runs on it (P-21 and P-23 are on the capture path, section 9 clauses (a) and (b); no capture had started); the rows section 7 names under "Rows and the round-2 repairs" are rerun on it with M70 to M84, and every other row of the M3 campaign carries; the delta goes to the Diff Reviewer as round 3.

**Round-3 repairs (2026-12-02, A6).** The round-3 delta review (BLOCKED: three findings and one clarification, each reproduced by the orchestrator on M4 `40d7c803`) is repaired by P-25a and P-25b (`scripts/select_tests.py`) and P-26a to P-26j (`tests/test_ad1391_map_capture.py`) (section 5, "Section 5R3"); the brake of round three ruled **continue** with this scope. The Builder applies them on M4 in that order, each SEARCH once at its turn, runs the focused command (section 6), and commits locally: `#1968 S2b: round-3 review repairs (Refs #1968)`. The probe's byte check (section 8) is not rerun. That commit (M5) is the new candidate: the orchestrator's oracle computes the blobs; the measurement of record is taken on it (P-25a is capture-path code, section 9 clause (b), and the new markers are clause (d)); the rows section 7 names under "A6" are rerun on it and every other row carries; the delta goes to the Diff Reviewer as round 4, the last round the brake allows.

**Round-4 repairs (2026-12-02, A7).** The round-4 delta review (BLOCKED: R4-1 and R4-2, with R4-3 to record) is repaired by P-27a to P-27g (section 5, "Section 5R4"); the second brake (23:09Z, `Design: holds`) ruled **continue to round five, the last round under this brake**, with this scope. The Builder applies them on M5 in that order, each SEARCH once at its turn, runs the focused command (section 6), and commits locally: `#1968 S2b: round-4 review repairs (Refs #1968)`. The probe's byte check (section 8) is not rerun. That commit (M6) is the new candidate: the orchestrator's oracle computes the blobs; the measurement of record is taken on it (section 9, "Names after the round-4 repairs"); the rows section 7 names under "A7" are rerun on it and every other row carries; the delta goes to the Diff Reviewer as round 5. The round-5 brief takes its parity wording from D16 only (R4-3). **Stop rule (the brake's):** any ordinary-reach or regression finding in the walk's stop latency in round 5 starts the next brake from `Design: suspect`.

**Round-5 repairs (2026-12-03, A8).** The round-5 delta review (BLOCKED: R5-1 and R5-2, two contract sentences, each shown false by execution) is repaired by A8, which edits this file only; the third brake (00:13Z, `Design: holds`) ruled **continue to round six, the last round, text only**. M6 stays the candidate and the measurement of record (section 9 clause (b): text is no repeat). Round six is a read-only text check of the contract diff A7..A8. A finding in a sentence A8 adds is repaired by deleting that sentence.

**S2b-T (2026-12-03, A10).** Measurement run 1 on M6 was red in pass 1 on two timing tests that M6 leaves unmarked: `tests/test_ad1263_shapley_players_not_ballots.py::TestGameSizeIsThePlayerCount::test_the_exact_path_stays_inside_the_bf850_budget_under_ballot_multiplicity` and `tests/test_ad1246_long_run_promotion.py::test_m1_long_run_promotes_keeps_running_and_reports_once`. The fourth brake (01:50Z, `Design: holds`, #1968 comment 7364818012) ruled **split**: S2b-T marks the two nodes `process_timing` (P-28a and P-28b, section 5, "Section 5R5"); S2b-F, the freeze amendment (section 10), follows measurement run 2. The Builder applies P-28a and P-28b on M6 in that order, each SEARCH once at its turn, and commits locally: `#1968 S2b: process_timing marks on two timing tests (Refs #1968)`. That commit (M7) replaces M6 as the candidate: the orchestrator's oracle confirms the two blobs, and the measurement of record (section 9) is run 2, on M7.

**S2b-T round 3 (2026-12-03, A12).** Run 2 on M7 was red in pass 2 on one node, the BF-850 budget test of `tests/test_ad1263_shapley_players_not_ballots.py` (0.516 s against 0.5 s, serially, under coverage). The Architect's ruling of 04:06Z (`Design: holds`) adds M8 to S2b-T: P-29a to P-29d (section 5, "Section 5R6"): the test's budget is 2.0 s when a tracer is active and 0.5 s otherwise, and the provisional `CAPTURE_TIMEOUT_SECONDS` is 4500 s, because the deadline also covers the analysis after the passes (`scripts/select_tests.py:3049`, `:3128`) and run 2's F1 total was 3,510.5 s. The Builder applies them on M7 in that order, each SEARCH once at its turn, runs section 5R6's checks with row M91, and commits locally: `#1968 S2b: a tracer-aware Shapley budget and a 4500 s capture limit (Refs #1968)`. That commit (M8) replaces M7 as the candidate: the orchestrator's oracle confirms the three blobs, its delta is S2b-T's review round 3, and the measurement of record is run 3, on M8.

**S2b-F (2026-12-03, A14).** Run 3b on M8 (8 workers, exit 0, F1 total 3,628.1 s; #1968 comment 7369686062) is the measurement of record. A14 sets the constants from it (section 10) in P-30a to P-30h (section 5, "Section 5R7"), with test 23's cases, the task's 8-hour limit in `docs/development/nightly-gate.md` and its pins in `tests/test_ad1391_nightly_launcher.py`. They are applied in step 9, on M8, in that order, each SEARCH once at its turn, before R-1 and R-2. Its delta review is S2b-F's round 1, with its own count.

The commit subjects above are suggestions in the form this repository's text rules accept; the orchestrator writes the real messages. The freeze amendment (step 8) and the 2026-12-02 capture-environment amendment (section 17) are prompt-only commits; P-15a and P-15b reach the code only through step 2.

## 4. Builder: may and may not

**May:** wrap long lines; adjust comments and docstrings, keeping every string a test asserts and every fact a comment states; order tests within the new file; split a long test into helpers.

**Must:** apply P-15a, P-15b, P-16a to P-16d and P-17a to P-17e in the tests milestone (section 3 step 2), in the same commit as the new test file: tests 2, 5, 6, 8, 26, 27 and 41 to 45 assert what they add. Not in M1, not in a commit of their own. Apply P-18a to P-20a in the round-1 repair commit (section 3, "Round-1 repairs"), with tests 46 to 50, which assert what they add. Apply P-25a to P-26j together in the round-3 repair commit (section 3, "Round-3 repairs"): tests 53 and 59 to 61 assert what P-25a adds. Marker lines (P-26a to P-26d, P-26f, P-26g) are applied as written, reason text included. Apply P-27a to P-27g together in the round-4 repair commit (section 3, "Round-4 repairs"): test 62 asserts what D16's corrected bound states; P-27b to P-27f change comment and docstring text only, and **may not** change a statement of `directory_bytes` or anything else in `scripts/select_tests.py`.

**May not:**
- edit any file outside the list above (in particular `scripts/run_test_gate.py`, `scripts/nightly_status.py`, `scripts/selection_probe.py`, any probe test, `pyproject.toml`, `uv.lock`);
- change a constant marked *provisional* (section 10) before the freeze amendment, or set one from a number of your own;
- run the capture over the real suite (`--capture-map` without `--target` on this repository): that is the orchestrator's measurement (section 9). The planted captures in the tests run on synthetic repositories only;
- write to `%LOCALAPPDATA%\ProbOS-gate` from any test: every store path in a test is under `tmp_path`;
- install `sys.addaudithook` in the pytest process (an audit hook cannot be removed): hook tests run in child processes;
- change `EXPECTED`, a planted case or an expected string to make a test pass; a mismatch is a hard stop for the Architect with the actual and expected text;
- commit a census, a map, a mutant or a `.mutbak`; stage with `git add -A`.

A SEARCH that does not match exactly once is a hard stop: report it, do not improvise.

## 5. Implementation

### Section 1: imports, version, self-patterns and constants (`scripts/select_tests.py`)

**P-1** (imports)

SEARCH:
```
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Iterable, Sequence
```
REPLACE:
```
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
```

**P-2** (`MAP_VERSION`)

SEARCH:
```
#: Bumped when the capture procedure changes (coverage configuration, context
#: mode, measured roots).
MAP_VERSION = "1"
```
REPLACE:
```
#: Bumped when the capture procedure changes (coverage configuration, context
#: mode, measured roots).
#: ``2``: two passes under pytest-cov's ``--cov-context=test``, coverage read by
#: the recorded file name, and the audit hook's open tracking (AD-1391 S2b).
MAP_VERSION = "2"
```

**P-3** (`SELECTOR_SELF_PATTERNS`)

SEARCH:
```
    "scripts/selection_probe.py",
    "tests/test_ad1391_selection_probe.py",
    "docs/development/test-selection-shadow-ledger.jsonl",
    "logs/gates/testmap-*.json",
)
```
REPLACE:
```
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
```

**P-4** (capture and store constants, after `_GRAPH_LOADER_HOSTS`)

SEARCH:
```
#: AD-1391 S1c1: the modules that hold a loader, through which an assignment
#: may reach one (``module = importlib`` then ``module.import_module``).
_GRAPH_LOADER_HOSTS: frozenset[str] = frozenset({"importlib", "builtins"})
```
REPLACE:
```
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
#: above every bound, or unreadable, the capture is refused. Provisional: set
#: from the quiet-window measurement (S2b section 10).
CAPTURE_WORKERS_BY_CHARGE: tuple[tuple[float, int], ...] = ((51.0, 12), (60.0, 8))
#: AD-1391 S2b: stop rules, checked every ``CAPTURE_POLL_SECONDS`` while a pass
#: runs. Provisional: set from the measurement (S2b section 10).
CAPTURE_TIMEOUT_SECONDS = 3600.0
CAPTURE_MAX_SCRATCH_BYTES = 5_000_000_000
CAPTURE_MAX_COMMIT_PERCENT = 92.0
CAPTURE_POLL_SECONDS = 10.0
#: AD-1391 S2b: a larger map is not stored. Provisional (S2b section 10).
MAP_MAX_BYTES = 1_073_741_824
#: AD-1391 S2b: programs a captured process may start that are not Python, so
#: no child record is expected for them. A program not listed, including an
#: unknown one (``?``), must be matched by exactly one hooked child, or the map
#: does not claim child coverage. Provisional: the measurement's census of
#: spawned programs sets it (S2b section 10).
NON_PYTHON_PROGRAMS: frozenset[str] = frozenset({"git"})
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
```

### Section 2: rule 3 reads doubt and the map's base (`scripts/select_tests.py`)

**P-5** (`classify_data_path` signature)

SEARCH:
```
    data_readers: dict[str, tuple[str, ...]] | None,
    *,
    children_covered: bool = False,
) -> DataDisposition:
```
REPLACE:
```
    data_readers: dict[str, tuple[str, ...]] | None,
    *,
    children_covered: bool = False,
    doubted: bool = False,
    at_base: bool = True,
) -> DataDisposition:
```

**P-6** (docstring tail and the doubt rule)

SEARCH:
```
    4. Otherwise neutral: the evidence shows nothing opens it, and the
       detail names the first file of code that names it, if any.
    """
    if index is None:
        return DataDisposition(
            path, "data-unmapped", f"{path}: the name index could not be built"
        )
```
REPLACE:
```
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
```

**P-7** (absent at the map's base)

SEARCH:
```
    if data_readers is None:
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: no test file names it and the map has no open-tracking "
            "evidence",
        )
```
REPLACE:
```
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
```

**P-8** (`TestMap.data_doubt`)

SEARCH:
```
    #: ``data-read-by-code``. S2b's capture sets it.
    data_readers_cover_children: bool = False
```
REPLACE:
```
    #: ``data-read-by-code``. S2b's capture sets it.
    data_readers_cover_children: bool = False
    #: AD-1391 S2b: data paths the capture saw opened outside any test's setup
    #: or call (map key ``data_doubt``); rule 3 sends each to ``data-unmapped``.
    data_doubt: tuple[str, ...] = ()
```

**P-9** (`load_map` reads `data_doubt`)

SEARCH:
```
    # AD-1391 S2a: the coverage flag counts only as JSON ``true`` beside
    # readable evidence; anything else is no coverage.
    cover_children = (
```
REPLACE:
```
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
```

**P-10** (`load_map` constructor)

SEARCH:
```
            data_readers=data_readers,
            data_readers_cover_children=cover_children,
        ),
        [],
    )
```
REPLACE:
```
            data_readers=data_readers,
            data_readers_cover_children=cover_children,
            data_doubt=data_doubt,
        ),
        [],
    )
```

**P-11** (`present_at`, before `select`)

SEARCH:
```
def select(
    *,
    repo_root: Path,
    test_map: TestMap | None,
```
REPLACE:
```
def present_at(repo_root: Path, commit: str, path: str) -> bool:
    """Whether ``path`` is in ``commit`` (AD-1391 S2a-C3). Any failure reads as
    absent, so the map's open tracking cannot clear the path."""
    completed = _git(repo_root, "cat-file", "-e", f"{commit}:{path}")
    return completed is not None and completed.returncode == 0


def select(
    *,
    repo_root: Path,
    test_map: TestMap | None,
```

**P-12** (`select` passes doubt and the base)

SEARCH:
```
            disposition = classify_data_path(
                path,
                names,
                test_map.data_readers,
                children_covered=test_map.data_readers_cover_children,
            )
```
REPLACE:
```
            disposition = classify_data_path(
                path,
                names,
                test_map.data_readers,
                children_covered=test_map.data_readers_cover_children,
                doubted=path in test_map.data_doubt,
                at_base=test_map.data_readers is None
                or present_at(repo_root, test_map.base_commit, path),
            )
```

### Section 3: the capture, the evidence and the vouch reader (`scripts/select_tests.py`)

**P-13** replaces the whole capture section after its banner (`_pytest_base_command`, `_collect_nodes`, `capture_map`; base lines 2096-2269).

SEARCH:
```
def _pytest_base_command() -> list[str]:
    """Shared pytest flags. ``-o addopts=`` is mandatory: ``pyproject.toml``
    sets ``addopts = "-n 16 --dist=loadfile"``, and inheriting it spawns sixteen
    xdist workers per invocation."""
    return [
        "-q",
        "-n",
        "0",
        "-p",
        "no:randomly",
        "-p",
        "no:cacheprovider",
        "-o",
        "addopts=",
    ]


def _collect_nodes(repo_root: Path, targets: Sequence[str]) -> tuple[str, ...]:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            "-o",
            "addopts=",
            *targets,
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    nodes = [
        line.strip()
        for line in (completed.stdout or "").splitlines()
        if "::" in line and not line.startswith(" ")
    ]
    return tuple(sorted(set(nodes)))


def capture_map(
    *, repo_root: Path, targets: Sequence[str], output: Path | None
) -> tuple[Path | None, list[str]]:
    """Run the instrumented suite out of band and write a map.

    **Never invoked by ``run_test_gate.py``.** Coverage instrumentation measured
    1.74x on a 466-node subset, which extrapolates to roughly +11 minutes on
    release authority; putting an acceleration tool on the critical path of the
    frozen gate is the exact boundary AD-1270f draws.

    ``tests`` must be inside the coverage ``source``: ``dynamic_context =
    test_function`` only labels a context when the *measured* frame is a test
    function, so restricting ``source`` to ``src/probos`` yields zero contexts.
    Measured on this tree -- 0 contexts with ``source = src/probos``, 202 with
    ``source = src/probos,tests``.
    """
    try:
        import coverage
    except ImportError:
        return None, ["coverage is not installed; cannot capture a test map"]

    head = _git_text(repo_root, "rev-parse", "HEAD")
    head_tree = _git_text(repo_root, "rev-parse", "HEAD^{tree}")
    if head is None or head_tree is None:
        return None, ["git could not resolve HEAD; refusing to capture an unbound map"]
    # The map is measured against the working tree but declares HEAD as its
    # base, and every staleness rule trusts that binding. Capturing on a dirty
    # tree would produce a map that passes validation while describing content
    # no commit contains -- undetectable afterwards, so it is refused here.
    dirty = _git(repo_root, "status", "--porcelain=v1", "--untracked-files=no")
    if dirty is None or dirty.returncode != 0:
        return None, ["git could not report worktree status; refusing to capture"]
    if dirty.stdout.strip():
        return None, [
            "refusing to capture a map on a dirty tree: the map would declare "
            f"base_commit {head[:12]} while measuring uncommitted content. "
            "Capture at a known-green commit."
        ]

    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="probos-testmap-") as scratch:
        scratch_dir = Path(scratch)
        data_file = scratch_dir / "cov.data"
        rc_file = scratch_dir / "coveragerc"
        rc_file.write_text(
            "[run]\n"
            "branch = False\n"
            "source = src/probos,tests\n"
            "relative_files = True\n"
            f"data_file = {data_file.as_posix()}\n"
            "dynamic_context = test_function\n",
            encoding="utf-8",
        )
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "run",
                f"--rcfile={rc_file}",
                "-m",
                "pytest",
                *targets,
                *_pytest_base_command(),
            ],
            cwd=repo_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if completed.returncode != 0:
            errors.append(
                "instrumented run exited "
                f"{completed.returncode}; a map captured from a red tree is not usable"
            )
            return None, errors

        data = coverage.CoverageData(basename=str(data_file))
        data.read()
        measured = sorted(
            name.replace("\\", "/")
            for name in data.measured_files()
            if name.replace("\\", "/").startswith(_MEASURED_SOURCE_PREFIX)
        )
        contexts: dict[str, list[str]] = {}
        for name in measured:
            for found in data.contexts_by_lineno(name).values():
                for context in found:
                    if context:
                        contexts.setdefault(context, []).append(name)
        payload_contexts = {
            context: sorted(set(files)) for context, files in contexts.items()
        }

    collected = _collect_nodes(repo_root, targets)
    covered_contexts = set(payload_contexts)
    uncontexted = sorted(
        node
        for node in collected
        if (context_for_node(node) or "") not in covered_contexts
    )

    destination = output or (
        _DEFAULT_ARTIFACT_DIR / f"testmap-{head_tree[:12]}.json"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "selector_version": SELECTOR_VERSION,
                "map_version": MAP_VERSION,
                "base_commit": head,
                "base_tree": head_tree,
                "targets": list(targets),
                "measured_files": measured,
                "contexts": payload_contexts,
                "uncontexted_tests": uncontexted,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return destination, errors
```
REPLACE:
```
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
    """AD-1391 S2b: the stop rules of one capture, checked every ``poll_seconds``."""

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


def directory_bytes(path: Path) -> int:
    """The bytes of every file under ``path``. A file removed during the walk
    is skipped: it no longer takes space."""
    total = 0
    for root, _directories, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                continue
    return total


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
    environment["PYTHONPATH"] = str(hook_dir) + (os.pathsep + existing if existing else "")
    environment[audit.RECORDS_VARIABLE] = str(records)
    environment[audit.ROOT_VARIABLE] = str(repo_root.resolve())
    environment[audit.TOKEN_VARIABLE] = pass_name
    environment.pop(audit.CONTEXT_VARIABLE, None)
    return environment


def capture_command(
    *, targets: Sequence[str], rc_file: Path, workers: int | None, marker: str
) -> list[str]:
    """One capture pass. ``workers`` ``None`` runs it in one process (pass 2).
    ``-o addopts=`` is mandatory: ``pyproject.toml`` sets ``-n 16``."""
    command = [
        sys.executable,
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


def terminate_tree(process: subprocess.Popen[Any]) -> None:
    """Kill ``process`` and every descendant, then reap it (a stopped pass)."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            check=False,
            capture_output=True,
            timeout=30,
        )
    else:
        import signal

        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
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

    def stop_reason(self) -> str:
        charge = self.charge()
        if charge is not None:
            self.charge_peak = max(self.charge_peak or 0.0, charge)
        size = directory_bytes(self.scratch)
        self.scratch_peak = max(self.scratch_peak, size)
        if time.monotonic() >= self.deadline:
            return f"the capture ran past {self.limits.timeout_seconds:.0f} s"
        if size > self.limits.max_scratch_bytes:
            return (
                f"the scratch directory holds {size} bytes, over "
                f"{self.limits.max_scratch_bytes}"
            )
        if charge is not None and charge >= self.limits.max_commit_percent:
            return (
                f"the commit charge reached {charge:.1f}% of the limit, at or over "
                f"{self.limits.max_commit_percent:.1f}%"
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
    and the rule that stopped it (its process tree is killed)."""
    extra: dict[str, Any] = {} if os.name == "nt" else {"start_new_session": True}
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            list(command),
            cwd=cwd,
            env=dict(environment),
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            **extra,
        )
        try:
            while True:
                try:
                    return process.wait(timeout=watch.limits.poll_seconds), ""
                except subprocess.TimeoutExpired:
                    pass
                reason = watch.stop_reason()
                if reason:
                    terminate_tree(process)
                    return None, reason
        except BaseException:
            terminate_tree(process)
            raise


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
) -> dict[str, Any]:
    """Run one pass; its figures, with its coverage data file under ``data_file``."""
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
        capture_command(targets=targets, rc_file=rc_file, workers=workers, marker=marker),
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


def capture_map(
    *,
    repo_root: Path,
    targets: Sequence[str],
    output: Path | None,
    census: Path | None = None,
    workers: int | None = None,
    limits: CaptureLimits | None = None,
    charge: Callable[[], float | None] = commit_charge_percent,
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
    the capture's figures on every outcome (S2b section 9).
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
        }
        passes = [
            _capture_pass(
                CAPTURE_PASSES[0],
                targets=list(targets),
                workers=chosen,
                marker=f"not {CAPTURE_SERIAL_MARKER}",
                **shared,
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
                _capture_pass(
                    CAPTURE_PASSES[1],
                    targets=marked_files,
                    workers=None,
                    marker=CAPTURE_SERIAL_MARKER,
                    **shared,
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
        payload = json.loads(receipt.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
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


def vouch_problems(store: Path, vouch: Mapping[str, Any]) -> list[str]:
    """Whether the vouched map and receipt are still the bytes the vouch names,
    and the receipt still a green receipt of the vouched commit and tree."""
    problems: list[str] = []
    map_path = store / vouch["map"]
    try:
        if _sha256_file(map_path) != vouch["map_sha256"]:
            problems.append(f"{map_path}: the map is not the vouched one")
    except OSError as exc:
        problems.append(f"{map_path}: unreadable map: {exc}")
    receipt = Path(vouch["receipt"])
    try:
        changed = _sha256_file(receipt) != vouch["receipt_sha256"]
    except OSError as exc:
        problems.append(f"{receipt}: unreadable receipt: {exc}")
    else:
        if changed:
            problems.append(f"{receipt}: the receipt is not the vouched one")
        problems.extend(receipt_problems(receipt, commit=vouch["commit"], tree=vouch["tree"]))
    return problems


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
    problems = vouch_problems(store, vouch)
    vouched_at = datetime.fromisoformat(vouch["vouched_at"])
    age = now - vouched_at
    if age < timedelta(0):
        problems.append(f"{map_path}: vouched at {vouch['vouched_at']}, after now")
    elif age > MAP_FRESH_FOR:
        problems.append(
            f"{map_path}: last vouched at {vouch['vouched_at']}, more than "
            f"{MAP_FRESH_FOR.total_seconds() / 3600:g} h ago"
        )
    if problems:
        return None, problems, map_path
    test_map, errors = load_map(map_path)
    if test_map is None:
        return None, errors, map_path
    if (test_map.base_commit, test_map.base_tree) != (vouch["commit"], vouch["tree"]):
        return (
            None,
            [f"{map_path}: the map's base {test_map.base_commit} is not the vouched commit {vouch['commit']}"],
            map_path,
        )
    return test_map, [], map_path
```

**P-15a** (`scripts/select_tests.py`; `capture_environment`'s docstring, D13). Applied in the tests milestone (section 3 step 2), on the text P-13 wrote; no later SEARCH of this section matches the text it changes.

SEARCH:
```
    An outer capture's records directory and token, when ``base`` holds them,
    are passed on so the inner root reports itself to the outer capture too
    (S2b D6): a test that runs a capture does not read as an unhooked child.
    """
    audit = capture_audit_module()
```
REPLACE:
```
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
```

**P-15b** (`scripts/select_tests.py`; `capture_environment`'s `PYTHONPATH`, D13). Applied with P-15a. After both, the file's blob is `e051fe230eb24e3673cfc3c4d17299fa6a424824` (the orchestrator's oracle on `d0e13dfd`), an intermediate value: P-16a to P-16c follow.

SEARCH:
```
    existing = environment.get("PYTHONPATH", "")
    environment["PYTHONPATH"] = str(hook_dir) + (os.pathsep + existing if existing else "")
```
REPLACE:
```
    existing = environment.get("PYTHONPATH", "")
    entries = [str(hook_dir), str((repo_root / "src").resolve())]
    environment["PYTHONPATH"] = os.pathsep.join(entries + ([existing] if existing else []))
```

**P-16a** (`scripts/select_tests.py`; new helper `keep_pass_log` before `capture_map`, D14). Applied in the tests milestone after P-15b. None of P-16a to P-16c overlaps P-15 or the freeze amendment's docstring lines.

SEARCH:
```
            "a map captured from a red tree is not usable"
        )
    return ""


def capture_map(
```
REPLACE:
```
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


def capture_map(
```

**P-16b** (`scripts/select_tests.py`; `capture_map`'s docstring; not the freeze amendment's overhead sentence)

SEARCH:
```
    and under the stop rules of ``limits``. ``census``, when given, receives
    the capture's figures on every outcome (S2b section 9).
    """
```
REPLACE:
```
    and under the stop rules of ``limits``. ``census``, when given, receives
    the capture's figures on every outcome (S2b section 9), and each pass that
    ran leaves its log beside it as ``<census stem>-<pass>.log``, cut by
    :func:`keep_pass_log` (S2b P-16): a red or stopped pass names its nodes.
    """
```

**P-16c** (`scripts/select_tests.py`; `capture_map`, the passes). After it the file's blob is `dba51b2ce27f13c21837b82c4a2a1a66477b44e8` (the orchestrator's oracle on `d0e13dfd` with P-15a, P-15b and P-16a to P-16c).

SEARCH:
```
        passes = [
            _capture_pass(
                CAPTURE_PASSES[0],
                targets=list(targets),
                workers=chosen,
                marker=f"not {CAPTURE_SERIAL_MARKER}",
                **shared,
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
                _capture_pass(
                    CAPTURE_PASSES[1],
                    targets=marked_files,
                    workers=None,
                    marker=CAPTURE_SERIAL_MARKER,
                    **shared,
                )
            )
```
REPLACE:
```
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
```

### Section 4: the CLI (`scripts/select_tests.py`)

**P-14a** (`_resolve_inputs`: no newest-file fallback for the map)

SEARCH:
```
    map_path = (
        Path(args.map)
        if args.map
        else latest_artifact(_DEFAULT_ARTIFACT_DIR, "testmap-*.json")
    )
```
REPLACE:
```
    # AD-1391 S2b: without --map the map comes from the host store, through
    # its vouch (main); a newest file under logs/gates is no longer evidence.
    map_path = Path(args.map) if args.map else None
```

**P-14b** (new arguments, after `--output`)

SEARCH:
```
    parser.add_argument("--output", metavar="PATH", help="--capture-map destination")
```
REPLACE:
```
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
```

**P-14c** (`--capture-map` holds the gate lock)

SEARCH:
```
    if args.capture_map:
        targets = args.target or ["tests"]
        destination, errors = capture_map(
            repo_root=repo_root, targets=targets, output=Path(args.output) if args.output else None
        )
        for problem in errors:
            print(f"  - {problem}", file=sys.stderr)
        if destination is None:
            return 1
        print(f"wrote {_relative_posix(destination, repo_root)}")
        return 0
```
REPLACE:
```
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
```

**P-14d** (`--select` reads the store)

SEARCH:
```
    if map_path is None:
        map_errors = ["no test map found; run --capture-map at a known-green commit"]
    else:
        test_map, map_errors = load_map(map_path)
```
REPLACE:
```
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
```

### Section 5: `scripts/_capture_audit.py` (N-1, new file, full)

```python
"""AD-1391 S2b (#1968): the map capture's audit hook.

The capture (``scripts/select_tests.py --capture-map``) copies this file into
its scratch directory as ``_probos_capture_audit.py`` beside a generated
``sitecustomize.py`` and puts that directory first on ``PYTHONPATH``. Every
Python process of the capture that keeps that environment, and is not started
with ``-I``, ``-E`` or ``-S``, imports it at start and calls :func:`install`.

Standard library only. Each record is one JSON line written with one
``os.write`` on a descriptor opened before the hook is added: an open is
recorded before it happens, and a killed process keeps every record it wrote.
Records: ``start`` (this process's token ``t``, the token it inherited ``p``),
``open`` (a repository path that is not Python source ``f``, and the test file
reading it ``r``, or ``""``: doubt), ``spawn`` (a process-creation event ``e``
and its program ``prog``), ``error`` (the hook failed; the capture then has no
open-tracking evidence).
"""

from __future__ import annotations

import json
import ntpath
import os
import sys
import threading

RECORDS_VARIABLE = "PROBOS_CAPTURE_RECORDS"
ROOT_VARIABLE = "PROBOS_CAPTURE_ROOT"
TOKEN_VARIABLE = "PROBOS_CAPTURE_TOKEN"
CONTEXT_VARIABLE = "PROBOS_CAPTURE_CONTEXT"
#: Every enclosing capture, a JSON list of ``[records directory, token]``
#: pairs (S2b D6): the inner root writes one start record into each, naming
#: that token, then drops the variable.
OUTER_VARIABLE = "PROBOS_CAPTURE_OUTER"
#: The audit events that start a process. ``subprocess.Popen`` is not one: on
#: Windows it raises ``_winapi.CreateProcess`` as well, which is counted.
SPAWN_EVENTS: frozenset[str] = frozenset(
    {
        "_winapi.CreateProcess",
        "os.system",
        "os.spawn",
        "os.exec",
        "os.startfile",
        "os.posix_spawn",
    }
)
#: Context phases whose opens belong to the running test; every other phase,
#: and no context, is doubt.
READER_PHASES: frozenset[str] = frozenset({"setup", "run"})
UNKNOWN_PROGRAM = "?"
_SKIPPED_SUFFIXES = (".py", ".pyc", ".pyo", ".pyd", ".pth")
_SKIPPED_PARTS = frozenset({".git", "__pycache__"})
_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND | getattr(os, "O_BINARY", 0)

_state = threading.local()
_fd: int | None = None
_token = ""
_root = ""
_seen: set[tuple[str, str]] = set()


def first_word(command_line: str) -> str:
    """The program of a Windows command line: a leading quoted run, else the
    text before the first blank."""
    text = command_line.lstrip()
    if text.startswith('"'):
        end = text.find('"', 1)
        return text[1:] if end < 0 else text[1:end]
    return text.split(None, 1)[0] if text else ""


def program_name(event: str, args: tuple[object, ...]) -> str:
    """The lower-case base name, without ``.exe``, of the program a spawn event
    starts; ``?`` when the event does not say."""
    raw: object = None
    if event == "_winapi.CreateProcess":
        application = args[0] if args else None
        command_line = args[1] if len(args) > 1 else None
        raw = application or (
            first_word(command_line) if isinstance(command_line, str) else None
        )
    elif event == "os.system":
        raw = "cmd"
    elif event == "os.spawn":
        raw = args[1] if len(args) > 1 else None
    elif args:
        raw = args[0]
    try:
        text = os.fsdecode(raw) if raw is not None else ""
    except TypeError:
        text = ""
    name = ntpath.basename(text.strip()).lower()
    if name.endswith(".exe"):
        name = name[: -len(".exe")]
    return name or UNKNOWN_PROGRAM


def reader_of(context: str) -> str:
    """The test file reading during ``context`` (``<node id>|<phase>``), or
    ``""`` (doubt) outside a test's setup or call."""
    node, separator, phase = context.rpartition("|")
    if not separator or phase not in READER_PHASES:
        return ""
    path, separator, _rest = node.partition("::")
    if not separator or not path:
        return ""
    return path.replace("\\", "/")


def relative_path(path: object, root: str) -> str | None:
    """``path`` relative to ``root`` in POSIX form, when it is under ``root``
    and is not Python source, a ``.git`` or a ``__pycache__`` entry."""
    if path is None or isinstance(path, int):
        return None
    text = os.fsdecode(path)  # type: ignore[arg-type]
    if text.startswith("\\\\?\\"):
        text = text[4:]
    full = os.path.abspath(text)
    prefix = os.path.normcase(os.path.abspath(root)) + os.sep
    if not os.path.normcase(full).startswith(prefix):
        return None
    relative = full[len(prefix) :].replace("\\", "/")
    if not relative or _SKIPPED_PARTS.intersection(relative.split("/")):
        return None
    if relative.lower().endswith(_SKIPPED_SUFFIXES):
        return None
    return relative


def _line(record: dict[str, object]) -> bytes:
    return (json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n").encode("ascii")


def _write(record: dict[str, object]) -> None:
    if _fd is not None:
        os.write(_fd, _line(record))


def _hook(event: str, args: tuple[object, ...]) -> None:
    if event != "open" and event not in SPAWN_EVENTS:
        return
    if getattr(_state, "busy", False):
        return
    _state.busy = True
    try:
        if event == "open":
            relative = relative_path(args[0] if args else None, _root)
            if relative is not None:
                reader = reader_of(os.environ.get(CONTEXT_VARIABLE, ""))
                key = (reader, relative)
                if key not in _seen:
                    _seen.add(key)
                    _write({"k": "open", "t": _token, "r": reader, "f": relative})
        else:
            _write({"k": "spawn", "t": _token, "e": event, "prog": program_name(event, args)})
    except Exception as exc:
        # Log-and-degrade: the error record voids the capture's open tracking.
        # If even that write fails, the exception propagates into the audited
        # call, the test fails and the capture is red: never a silent loss.
        _write({"k": "error", "t": _token, "x": f"{type(exc).__name__}: {exc}"[:200]})
    finally:
        _state.busy = False


def install() -> None:
    """Start recording, once per process, when the capture's variables are set."""
    global _fd, _token, _root
    records = os.environ.get(RECORDS_VARIABLE, "")
    root = os.environ.get(ROOT_VARIABLE, "")
    if _fd is not None or not records or not root:
        return
    parent = os.environ.get(TOKEN_VARIABLE, "")
    token = os.urandom(16).hex()
    _fd = os.open(os.path.join(records, f"{token}.jsonl"), _FLAGS)
    _token, _root = token, os.path.abspath(root)
    os.environ[TOKEN_VARIABLE] = token
    _write({"k": "start", "t": token, "p": parent, "pid": os.getpid()})
    try:
        outers = json.loads(os.environ.pop(OUTER_VARIABLE, "") or "[]")
    except json.JSONDecodeError:
        outers = []  # every enclosing capture then sees a deficit: its flag is false
    for pair in outers if isinstance(outers, list) else []:
        if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(v, str) for v in pair)):
            continue
        outer = os.open(os.path.join(pair[0], f"{token}.jsonl"), _FLAGS)
        try:
            os.write(outer, _line({"k": "start", "t": token, "p": pair[1], "pid": os.getpid()}))
        finally:
            os.close(outer)
    sys.addaudithook(_hook)
```

**P-17a to P-17e** (`scripts/_capture_audit.py`, D15) are applied in the tests milestone (section 3 step 2) on the text N-1 wrote (the file at `d0e13dfd`), after P-16c and before P-16d in document order; each SEARCH occurs once in that file and none matches text an earlier P-17 block changed. They come here, after N-1, because the oracle applies blocks in document order and the file does not exist before N-1 (P-16d likewise comes after D-1, which writes its anchor). The expected blob after P-17e is computed by the orchestrator's oracle.

**P-17a** (`scripts/_capture_audit.py`; the `subprocess.Popen` event's name)

SEARCH:
```
READER_PHASES: frozenset[str] = frozenset({"setup", "run"})
UNKNOWN_PROGRAM = "?"
```
REPLACE:
```
READER_PHASES: frozenset[str] = frozenset({"setup", "run"})
UNKNOWN_PROGRAM = "?"
#: Not counted (not in ``SPAWN_EVENTS``) and never recorded: it names the
#: program of the ``_winapi.CreateProcess`` event that the same frame raises
#: next on the same thread (S2b D15). ``subprocess`` raises it with the final
#: executable and command line, then passes those to ``_winapi.CreateProcess``
#: (CPython 3.12.13 ``Lib/subprocess.py:1534``, ``:1538``); ``multiprocessing``
#: calls ``_winapi.CreateProcess`` directly, with the interpreter's path as the
#: application name (``Lib/multiprocessing/popen_spawn_win32.py:75-77``).
POPEN_EVENT = "subprocess.Popen"
```

**P-17b** (`scripts/_capture_audit.py`; `program_name` never reads `_winapi.CreateProcess`'s command line, names `subprocess.Popen`, and `spawn_program` pairs them)

SEARCH:
```
def program_name(event: str, args: tuple[object, ...]) -> str:
    """The lower-case base name, without ``.exe``, of the program a spawn event
    starts; ``?`` when the event does not say."""
    raw: object = None
    if event == "_winapi.CreateProcess":
        application = args[0] if args else None
        command_line = args[1] if len(args) > 1 else None
        raw = application or (
            first_word(command_line) if isinstance(command_line, str) else None
        )
    elif event == "os.system":
```
REPLACE:
```
def program_name(event: str, args: tuple[object, ...]) -> str:
    """The lower-case base name, without ``.exe``, of the program a spawn event
    or ``subprocess.Popen`` names; ``?`` when the event does not say.

    ``_winapi.CreateProcess`` is named by its application name only, never by
    its command-line argument: on CPython 3.12.13 that argument is not the
    command line (``Modules/_winapi.c:1240``, ``:1255-1256``; S2b D15)."""
    raw: object = None
    if event == "_winapi.CreateProcess":
        raw = args[0] if args and isinstance(args[0], str) else None
    elif event == POPEN_EVENT:
        executable = args[0] if args else None
        command = args[1] if len(args) > 1 else None
        if executable is not None:
            raw = executable
        elif isinstance(command, str):
            raw = first_word(command)
        elif isinstance(command, (list, tuple)) and command:
            raw = command[0]
    elif event == "os.system":
```

**P-17c** (`scripts/_capture_audit.py`; `spawn_program`, after `program_name`)

SEARCH:
```
    name = ntpath.basename(text.strip()).lower()
    if name.endswith(".exe"):
        name = name[: -len(".exe")]
    return name or UNKNOWN_PROGRAM
```
REPLACE:
```
    name = ntpath.basename(text.strip()).lower()
    if name.endswith(".exe"):
        name = name[: -len(".exe")]
    return name or UNKNOWN_PROGRAM


def spawn_program(event: str, args: tuple[object, ...], caller: object) -> str | None:
    """The program a spawn event records, or ``None`` for ``subprocess.Popen``,
    which records nothing and leaves ``(caller, name)`` on this thread.

    The next ``_winapi.CreateProcess`` of the thread always clears it, and
    takes its name only when its own caller is that same frame object: a
    ``Popen`` whose process never starts leaves a name no other caller can
    take. ``caller`` ``None`` (no Python frame) never leaves a name."""
    if event == POPEN_EVENT:
        _state.pending = None if caller is None else (caller, program_name(event, args))
        return None
    name = program_name(event, args)
    if event == "_winapi.CreateProcess":
        pending = getattr(_state, "pending", None)
        _state.pending = None
        if pending is not None and pending[0] is caller:
            name = pending[1]
    return name
```

**P-17d** (`scripts/_capture_audit.py`; `_hook` lets `subprocess.Popen` through and records through `spawn_program`)

SEARCH:
```
def _hook(event: str, args: tuple[object, ...]) -> None:
    if event != "open" and event not in SPAWN_EVENTS:
        return
```
REPLACE:
```
def _hook(event: str, args: tuple[object, ...]) -> None:
    if event != "open" and event != POPEN_EVENT and event not in SPAWN_EVENTS:
        return
```

**P-17e** (`scripts/_capture_audit.py`; the spawn branch of `_hook`)

SEARCH:
```
        else:
            _write({"k": "spawn", "t": _token, "e": event, "prog": program_name(event, args)})
```
REPLACE:
```
        else:
            # The audit machinery calls the hook directly, so frame 1 is the
            # Python code that raised the event.
            try:
                caller: object = sys._getframe(1)
            except ValueError:
                caller = None
            program = spawn_program(event, args, caller)
            if program is not None:
                _write({"k": "spawn", "t": _token, "e": event, "prog": program})
```

### Section 6: `scripts/_capture_pytest_plugin.py` (N-2, new file, full)

```python
"""AD-1391 S2b (#1968): the map capture's pytest plugin.

The capture copies this file into its scratch directory as
``_probos_capture_plugin.py`` and loads it with ``-p``. It tells the audit hook
(``scripts/_capture_audit.py``) which test is running, through the environment
so that a test's Python children inherit it, and lists each process's
collected and deselected node ids for the capture.

``PROBOS_CAPTURE_CONTEXT`` is ``<node id>|setup``, ``|run`` or ``|teardown``
while a test runs and ``""`` between tests. While a fixture wider than a
function sets up it is ``""`` too: what such a fixture opens serves every test
that uses it, so it is doubt, never one test's (S2a-C2).
"""

from __future__ import annotations

import os
from collections.abc import Generator, Iterable
from typing import Any

import pytest

#: The audit hook's names (``_capture_audit``); a test pins them equal.
CONTEXT_VARIABLE = "PROBOS_CAPTURE_CONTEXT"
RECORDS_VARIABLE = "PROBOS_CAPTURE_RECORDS"
TOKEN_VARIABLE = "PROBOS_CAPTURE_TOKEN"


def _set(value: str) -> None:
    os.environ[CONTEXT_VARIABLE] = value


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    _set(f"{item.nodeid}|setup")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_call(item: pytest.Item) -> None:
    _set(f"{item.nodeid}|run")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_teardown(item: pytest.Item, nextitem: pytest.Item | None) -> None:
    _set(f"{item.nodeid}|teardown")


@pytest.hookimpl(trylast=True)
def pytest_runtest_logfinish(nodeid: str, location: tuple[str, int | None, str]) -> None:
    _set("")


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef: Any, request: Any) -> Generator[None, Any, Any]:
    if fixturedef.scope == "function":
        return (yield)
    saved = os.environ.get(CONTEXT_VARIABLE, "")
    _set("")
    try:
        return (yield)
    finally:
        _set(saved)


def _append(prefix: str, node_ids: Iterable[str]) -> None:
    records = os.environ.get(RECORDS_VARIABLE, "")
    token = os.environ.get(TOKEN_VARIABLE, "")
    lines = [f"{prefix}{node_id}\n" for node_id in node_ids]
    if not records or not token or not lines:
        return
    with open(os.path.join(records, f"collected-{token}.txt"), "a", encoding="utf-8") as handle:
        handle.writelines(lines)


def pytest_deselected(items: list[pytest.Item]) -> None:
    _append("-", (item.nodeid for item in items))


@pytest.hookimpl(trylast=True)
def pytest_collection_finish(session: pytest.Session) -> None:
    _append("+", (item.nodeid for item in session.items))
```

### Section 7: `scripts/testmap_store.py` (N-3, new file, full)

The name avoids `test_*.py` so no collector ever takes it for a test module.

```python
"""AD-1391 S2b (#1968): the test map's host store, its vouching, and the nightly's map hook.

The store is ``%LOCALAPPDATA%\\ProbOS-gate\\maps`` (``select_tests.default_map_store``),
outside both repositories and the vessel's data. It holds immutable maps named
``testmap-<UTC capture time>-<commit12>.json`` and one vouch, ``current.json``, written last,
that binds the newest map to its commit and tree and to the green full-gate receipt of that
commit. The selector reads only through the vouch (``select_tests.load_vouched_map``).

``CaptureHook`` is the nightly's map hook (``nightly_gate.MapHook``). After a green night it
takes the gate lock, captures on the night's commit and publishes; on a re-vouch night it
renews the vouch of the map captured on that commit. A refusal or a failure is the night's
``map`` outcome and never its verdict.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

_SCRIPTS = Path(__file__).resolve().parent


def _load(name: str, path: Path) -> ModuleType:
    """A sibling script, loaded by path under a private name (``scripts/`` is not a package)."""
    loaded = sys.modules.get(name)
    if loaded is not None:
        return loaded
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


selector = _load("_testmap_store_selector", _SCRIPTS / "select_tests.py")

#: Stored maps kept (the vouched one always among them). Provisional: set from the
#: quiet-window measurement (S2b section 10).
MAPS_KEPT = 3
#: The capture's figures, written into the night's archive directory.
CENSUS_NAME = "testmap-census.json"


def default_store(environ: Mapping[str, str]) -> Path | None:
    """The host store; ``None`` when ``LOCALAPPDATA`` is unset."""
    return selector.default_map_store(environ)


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_atomic(path: Path, data: bytes) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _write_vouch(store: Path, vouch: Mapping[str, Any]) -> None:
    data = (json.dumps(dict(vouch), indent=2, sort_keys=True) + "\n").encode("utf-8")
    _write_atomic(store / selector.VOUCH_NAME, data)


def prune(store: Path, *, keep: str) -> list[str]:
    """Remove all but the newest ``MAPS_KEPT`` stored maps, never ``keep``: the removed names."""
    names = sorted(
        path.name
        for path in store.iterdir()
        if path.is_file() and selector.STORED_MAP_NAME.fullmatch(path.name)
    )
    kept = set(names[-MAPS_KEPT:]) | {keep}
    removed = [name for name in names if name not in kept]
    for name in removed:
        (store / name).unlink(missing_ok=True)
    return removed


def publish(
    store: Path, *, map_source: Path, commit: str, tree: str, receipt: Path, now: datetime
) -> tuple[Path, str]:
    """Store ``map_source`` and vouch for it: the stored path and ``vouched_at``.

    ``ValueError`` when the map is over ``select_tests.MAP_MAX_BYTES``, unreadable, not
    captured on ``commit`` and ``tree``, or ``receipt`` is not their green full receipt.
    The map is written before the vouch, so a reader sees the old vouch or the new one.
    """
    size = map_source.stat().st_size
    if size > selector.MAP_MAX_BYTES:
        raise ValueError(f"the map is {size} bytes, over {selector.MAP_MAX_BYTES}")
    test_map, errors = selector.load_map(map_source)
    if test_map is None:
        raise ValueError("; ".join(errors))
    if (test_map.base_commit, test_map.base_tree) != (commit, tree):
        raise ValueError(f"the map's base {test_map.base_commit} is not the night's commit {commit}")
    problems = selector.receipt_problems(receipt, commit=commit, tree=tree)
    if problems:
        raise ValueError("; ".join(problems))
    store.mkdir(parents=True, exist_ok=True)
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = f"testmap-{stamp}-{commit[:12]}.json"
    data = map_source.read_bytes()
    _write_atomic(store / name, data)
    moment = _iso(now)
    _write_vouch(
        store,
        {
            "schema_version": selector.VOUCH_SCHEMA_VERSION,
            "map": name,
            "map_sha256": _sha256_bytes(data),
            "commit": commit,
            "tree": tree,
            "receipt": str(receipt.resolve()),
            "receipt_sha256": _sha256_bytes(receipt.read_bytes()),
            "captured_at": moment,
            "vouched_at": moment,
        },
    )
    prune(store, keep=name)
    return store / name, moment


def revouch(
    store: Path, *, commit: str, receipt_sha256: str, now: datetime
) -> tuple[Path, str]:
    """Renew the vouch of the map captured on ``commit``: its path and the new ``vouched_at``.

    ``ValueError`` unless a valid vouch names ``commit`` and that receipt and both still match.
    Its age is not checked: main has not moved, so the commit's green receipt still stands
    (``nightly_gate.revouch_source``).
    """
    vouch, problems = selector.read_vouch(store)
    if vouch is None or problems:
        raise ValueError("; ".join(problems) or "no vouch")
    if vouch["commit"] != commit:
        raise ValueError(f"the vouched map is for {vouch['commit']}, not {commit}")
    if vouch["receipt_sha256"] != receipt_sha256:
        raise ValueError("the vouched map's receipt is not the night's receipt")
    problems = selector.vouch_problems(store, vouch)
    if problems:
        raise ValueError("; ".join(problems))
    renewed = {**vouch, "vouched_at": _iso(now)}
    _write_vouch(store, renewed)
    return store / vouch["map"], renewed["vouched_at"]


class CaptureHook:
    """The nightly's map hook (``nightly_gate.MapHook``), with its collaborators injected."""

    def __init__(
        self,
        *,
        repo_root: Path,
        store: Path | None,
        outcome: Callable[..., Any],
        lock_factory: Callable[[Path], contextlib.AbstractContextManager[Any]],
        capture: Callable[..., tuple[Path | None, list[str]]] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.repo_root = repo_root
        self.store = store
        self.outcome = outcome
        self._lock_factory = lock_factory
        self._capture = capture or selector.capture_map
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _refused(self, detail: str) -> Any:
        return self.outcome(status="refused", detail=detail)

    def capture(self, *, commit: str, tree: str | None, receipt: Path, archive_dir: Path) -> Any:
        """After a green night: capture on ``commit`` under the gate lock and publish."""
        if self.store is None:
            return self._refused("LOCALAPPDATA is not set: there is no map store")
        if tree is None:
            return self._refused("the night recorded no tree")
        head, head_tree = selector.head_identity(self.repo_root)
        if (head, head_tree) != (commit, tree):
            return self._refused(
                f"the scripts' checkout {self.repo_root} is at {head}, not the night's commit {commit}"
            )
        problems = selector.receipt_problems(receipt, commit=commit, tree=tree)
        if problems:
            return self._refused("; ".join(problems))
        lock_path = selector.gate_lock_path(self.repo_root)
        if lock_path is None:
            return self._refused("git could not name the gate lock")
        with contextlib.ExitStack() as stack:
            try:
                stack.enter_context(self._lock_factory(lock_path))
            except RuntimeError as exc:
                return self._refused(f"the gate lock is held: {exc}")
            scratch = Path(
                stack.enter_context(
                    tempfile.TemporaryDirectory(prefix="probos-nightly-map-", ignore_cleanup_errors=True)
                )
            )
            destination, errors = self._capture(
                repo_root=self.repo_root,
                targets=["tests"],
                output=scratch / "testmap.json",
                census=archive_dir / CENSUS_NAME,
            )
            if destination is None:
                refused = bool(errors) and errors[0].startswith(selector.CAPTURE_REFUSED_PREFIX)
                return self.outcome(
                    status="refused" if refused else "error",
                    detail="; ".join(errors[:3]) or "the capture wrote no map",
                )
            try:
                stored, vouched_at = publish(
                    self.store,
                    map_source=destination,
                    commit=commit,
                    tree=tree,
                    receipt=receipt,
                    now=self._clock(),
                )
            except ValueError as exc:
                return self._refused(f"the map was not stored: {exc}")
        test_map, _ = selector.load_map(stored)
        summary = (
            "captured and vouched"
            if test_map is None
            else (
                f"{len(test_map.contexts)} contexts, {len(test_map.data_readers or {})} data paths "
                f"with readers, {len(test_map.data_doubt)} in doubt, children covered: "
                f"{test_map.data_readers_cover_children}"
            )
        )
        return self.outcome(status="captured", detail=summary, path=str(stored), vouched_at=vouched_at)

    def revouch(self, *, commit: str, receipt_sha256: str, vouched_from: str) -> Any:
        """On a re-vouch night: renew the vouch of the map captured on ``commit``."""
        if self.store is None:
            return self._refused("LOCALAPPDATA is not set: there is no map store")
        try:
            path, vouched_at = revouch(
                self.store, commit=commit, receipt_sha256=receipt_sha256, now=self._clock()
            )
        except ValueError as exc:
            return self._refused(f"no map of {commit} to vouch again: {exc}")
        return self.outcome(
            status="revouched",
            detail=f"the map of {commit[:12]} is vouched again (receipt of run {vouched_from})",
            path=str(path),
            vouched_at=vouched_at,
        )
```

An `OSError` from `publish`, `revouch` or the capture propagates: `_map_outcome` records `map.status = error` with its text (`scripts/nightly_gate.py:479-483`).

### Section 8: the nightly's hook (`scripts/nightly_gate.py`)

S4's rule "S2 replaces only the body of `default_map_hook()`" (`prompts/ad-1391-s4-nightly-gate.md:100`) was about the protocol, the schema and the CLI; none of them changes. G-1 and G-2 update two docstrings that would otherwise state what is no longer true.

**G-1** (module docstring)

SEARCH:
```
* A green night archives the receipt, manifest, JUnit report and collection artefact under
  ``<state root>/<YYYY-MM-DD>/`` and calls the map hook (``NoMapHook`` until AD-1391 S2).
```
REPLACE:
```
* A green night archives the receipt, manifest, JUnit report and collection artefact under
  ``<state root>/<YYYY-MM-DD>/`` and calls the map hook (AD-1391 S2b's capture,
  ``scripts/testmap_store.py``).
```

**G-2** (`NoMapHook`)

SEARCH:
```
class NoMapHook:
    """Until AD-1391 S2 builds the capture: every night records ``not-built``."""
```
REPLACE:
```
class NoMapHook:
    """A hook that captures nothing: every night records ``not-built`` (tests)."""
```

**G-3** (`default_map_hook`)

SEARCH:
```
def default_map_hook() -> MapHook:
    """The hook the nightly calls. AD-1391 S2 replaces this body, and nothing else."""
    return NoMapHook()
```
REPLACE:
```
def default_map_hook() -> MapHook:
    """The hook the nightly calls: AD-1391 S2b's capture (``scripts/testmap_store.py``).

    It captures in this script's own checkout, which the launcher put on the night's commit,
    and refuses any other commit. Its outcomes are this module's ``MapOutcome`` class.
    """
    store = _load("_nightly_gate_map_store", _SCRIPTS / "testmap_store.py")
    return store.CaptureHook(
        repo_root=_SCRIPTS.parent,
        store=store.default_store(os.environ),
        outcome=ns.MapOutcome,
        lock_factory=_gate_module().GateLock,
    )
```

### Section 9: the Captain's page (`docs/development/nightly-gate.md`)

**D-1**

SEARCH:
```
| The gate lock | `D:\ProbOS\.git\probos-test-gate.lock`, shared by every worktree of `D:\ProbOS` |
```
REPLACE:
```
| The gate lock | `D:\ProbOS\.git\probos-test-gate.lock`, shared by every worktree of `D:\ProbOS` |
| The test map | `%LOCALAPPDATA%\ProbOS-gate\maps\` (the newest maps and `current.json`, the vouch that binds the newest one to its commit and green receipt; usable for 28 hours after its last vouch) |
| The map capture's figures | `testmap-census.json` in each green night's archive |
```

**D-2**

SEARCH:
```
`nightly: green ... trigger=scheduled ... map=not-built`
```
REPLACE:
```
`nightly: green ... trigger=scheduled ... map=captured` (after a green gate the night holds the gate lock while it captures the test map, which takes up to an hour more; `map=refused` or `map=error` with its reason leaves the night green)
```

**P-16d** (`docs/development/nightly-gate.md`; the row D-1 wrote, D14). Applied in the tests milestone; it comes here, after D-1, because D-1 writes its anchor. The file is CRLF in the working tree: match on the line text. After it the file's blob is `f6b8f4b0eb27f2dd1b549f93dca9cdbc56c3ef36` (the orchestrator's oracle).

SEARCH:
```
| The map capture's figures | `testmap-census.json` in each green night's archive |
```
REPLACE:
```
| The map capture's figures | `testmap-census.json` in each green night's archive |
| The map capture's pass logs | `testmap-census-pass-1.log` and `testmap-census-pass-2.log` beside the census (whole up to 256 KiB, else the first 16 KiB and the last 240 KiB: pytest's summary names each failed node) |
```

### Section 10: the existing capture test (`tests/test_ad1270f_impact_selector.py`)

**T-1** The synthetic repository's tests import nothing under `src/probos`, so the new capture runs and then refuses for lack of contexts; off Windows the commit charge is unreadable, so the test names a worker count.

SEARCH:
```
    repo, _ = _make_repo(tmp_path)
    destination, errors = selector.capture_map(
        repo_root=repo, targets=["tests"], output=tmp_path / "map.json"
    )
    assert not any("dirty tree" in problem for problem in errors), errors
    if destination is None:
        # The synthetic repo has no probos package, so the instrumented run
        # itself may fail -- that is a different refusal, and it is the one
        # that proves the guard let the clean tree through.
        assert any("instrumented run exited" in problem for problem in errors), errors
```
REPLACE:
```
    repo, _ = _make_repo(tmp_path)
    destination, errors = selector.capture_map(
        repo_root=repo, targets=["tests"], output=tmp_path / "map.json", workers=1
    )
    assert not any("dirty tree" in problem for problem in errors), errors
    if destination is None:
        # AD-1391 S2b: the synthetic repo's tests run no line under
        # src/probos, so the capture runs and then refuses for lack of
        # contexts (or its run fails) -- a later refusal, which proves the
        # guard let the clean tree through.
        assert any(
            "instrumented run exited" in problem or "no test context" in problem
            for problem in errors
        ), errors
```

`test_capture_map_refuses_a_dirty_tree` (`:3741-3752`) is unchanged: the dirty-tree message still contains `dirty tree`.

**T-2 to T-4: two tests that asserted a neutral path added after the map's base (S2a-C3, D7).** At the base, `test_no_changed_path_reads_as_neutral_without_evidence` (`:643`) adds `notes/plan.txt` after the map's base `head` and asserts `selected` with its `neutral:` detail (`:684-689`); `test_a_renamed_data_file_goes_through_rule_3_on_both_sides` (`:856`) renames onto `data/catalog-v2.json`, which is not in `head`, and asserts `selected` (`:869-873`). Under D7 both read `fail-broad` (the orchestrator's oracle run, 2026-12-02). Each test keeps what it tests (the neutral exception; a renamed data file goes through rule 3 on both sides, never `change-renamed`) on a path that **is** in the map's base, and gains the control: the same shape on a path absent at the map's base reads `fail-broad` with `data-unmapped` and the `absent at the map's base` detail. The map's base stays an ancestor of the diff base, so `validate_map` and `stale_map_paths` add nothing (`notes/` and `data/` match no pattern in `BLAST_RADIUS_PATTERNS` or `SELECTOR_SELF_PATTERNS`). Each SEARCH occurs once in the file after T-1.

**T-2** (the neutral test's docstring)

SEARCH:
```
    never silently, and only with that evidence: without it the same path is
    ``data-unmapped``.
    """
```
REPLACE:
```
    never silently, and only with that evidence: without it the same path is
    ``data-unmapped``. AD-1391 S2b (S2a-C3): only for a path present at the
    map's base; a path added after it is ``data-unmapped`` even with that
    evidence, because the capture could not have seen a test open it.
    """
```

**T-3** (the neutral test's second half: the path is in the map's base, then the control)

SEARCH:
```
    # The one recorded exception (AD-1391 S1b).
    _git(repo, "checkout", "--", "src/probos/movable.py")
    (repo / "notes").mkdir()
    (repo / "notes" / "plan.txt").write_text("plan\n", encoding="utf-8")
    _git(repo, "add", "notes/plan.txt")
    with_evidence = _select(
        selector, repo, _map(selector, repo, head, data_readers={})
    )
    assert with_evidence.changed_paths == ("notes/plan.txt", "src/probos/alpha.py")
    assert with_evidence.verdict == "selected"
    assert [d for d in with_evidence.details if d.startswith("neutral: ")] == [
        "neutral: notes/plan.txt: open-tracking evidence shows no test opens it "
        "and no tracked .py file names it"
    ]
    without_evidence = _select(selector, repo, _map(selector, repo, head))
    assert without_evidence.verdict == "fail-broad"
    assert without_evidence.reasons == ("data-unmapped",)
```
REPLACE:
```
    # The one recorded exception (AD-1391 S1b). AD-1391 S2b (S2a-C3): the path
    # is in the map's base (main gained it before the capture), and the change
    # edits it.
    _git(repo, "checkout", "--", "src/probos/alpha.py", "src/probos/movable.py")
    planned = _advance_main(repo, "notes/plan.txt", "plan\n")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 40\n", encoding="utf-8")
    (repo / "notes" / "plan.txt").write_text("plan, revised\n", encoding="utf-8")
    with_evidence = _select(
        selector, repo, _map(selector, repo, planned, data_readers={})
    )
    assert with_evidence.changed_paths == ("notes/plan.txt", "src/probos/alpha.py")
    assert with_evidence.verdict == "selected"
    assert [d for d in with_evidence.details if d.startswith("neutral: ")] == [
        "neutral: notes/plan.txt: open-tracking evidence shows no test opens it "
        "and no tracked .py file names it"
    ]
    without_evidence = _select(selector, repo, _map(selector, repo, planned))
    assert without_evidence.verdict == "fail-broad"
    assert without_evidence.reasons == ("data-unmapped",)

    # AD-1391 S2b (S2a-C3): a path added after the map's base is never
    # neutral, even with the evidence; the path present at the base still is.
    (repo / "notes" / "fresh.txt").write_text("fresh\n", encoding="utf-8")
    _git(repo, "add", "notes/fresh.txt")
    added = _select(selector, repo, _map(selector, repo, planned, data_readers={}))
    assert added.changed_paths == (
        "notes/fresh.txt",
        "notes/plan.txt",
        "src/probos/alpha.py",
    )
    assert added.verdict == "fail-broad"
    assert added.reasons == ("data-unmapped",)
    assert [d for d in added.details if d.startswith("data-unmapped: ")] == [
        "data-unmapped: notes/fresh.txt: absent at the map's base, so its open "
        "tracking cannot show that no test opens it"
    ]
    assert [d for d in added.details if d.startswith("neutral: ")] == [
        "neutral: notes/plan.txt: open-tracking evidence shows no test opens it "
        "and no tracked .py file names it"
    ]
```

**T-4** (the rename test: the new side is in the map's base, then the control). Main gains `data/catalog-v2.json` (the map's base `captured`), then removes it (the diff base `removed`); the change renames the catalog onto it, so the diff from `removed` is the rename (identical content, `R100`).

SEARCH:
```
    """The test names the old path and nothing names the new one: with
    open-tracking evidence the new side is neutral, never ``change-renamed``."""
    repo, head = _make_data_repo(tmp_path, test_names_it=True)
    _git(repo, "mv", "data/catalog.json", "data/catalog-v2.json")
    _commit(repo, "rename the catalog")
    result = _select(selector, repo, _map(selector, repo, head, data_readers={}))
    assert [
        (entry.status, entry.old_path, entry.path) for entry in result.changed
    ] == [("R", "data/catalog.json", "data/catalog-v2.json")]
    assert "change-renamed" not in result.reasons
    assert result.verdict == "selected"
    assert (
        "neutral: data/catalog-v2.json: open-tracking evidence shows no test "
        "opens it and no tracked .py file names it"
    ) in result.details
```
REPLACE:
```
    """The test names the old path and nothing names the new one: with
    open-tracking evidence the new side is neutral, never ``change-renamed``.

    AD-1391 S2b (S2a-C3): the new side is neutral only when it is in the
    map's base. The map is captured while main holds ``data/catalog-v2.json``;
    main then removes it, and the change renames the catalog onto it. Against
    a map captured after the removal the same rename fails broad with
    ``data-unmapped``, still never ``change-renamed``."""
    repo, _ = _make_data_repo(tmp_path, test_names_it=True)
    captured = _advance_main(repo, "data/catalog-v2.json", '{"catalog": 0}\n')
    (repo / "data" / "catalog-v2.json").unlink()
    _git(repo, "add", "-A")
    removed = _commit(repo, "main removes the old v2 catalog")
    _git(repo, "update-ref", "refs/remotes/origin/main", removed)
    _git(repo, "mv", "data/catalog.json", "data/catalog-v2.json")
    _commit(repo, "rename the catalog")
    result = _select(
        selector, repo, _map(selector, repo, captured, data_readers={})
    )
    assert [
        (entry.status, entry.old_path, entry.path) for entry in result.changed
    ] == [("R", "data/catalog.json", "data/catalog-v2.json")]
    assert "change-renamed" not in result.reasons
    assert result.verdict == "selected"
    assert (
        "neutral: data/catalog-v2.json: open-tracking evidence shows no test "
        "opens it and no tracked .py file names it"
    ) in result.details

    # AD-1391 S2b (S2a-C3): absent at the map's base, the new side is
    # data-unmapped; the rename still goes through rule 3.
    absent = _select(selector, repo, _map(selector, repo, removed, data_readers={}))
    assert [
        (entry.status, entry.old_path, entry.path) for entry in absent.changed
    ] == [("R", "data/catalog.json", "data/catalog-v2.json")]
    assert absent.verdict == "fail-broad"
    assert absent.reasons == ("data-unmapped",)
    assert (
        "data-unmapped: data/catalog-v2.json: absent at the map's base, so its "
        "open tracking cannot show that no test opens it"
    ) in absent.details
```

**Other tests searched (2026-12-02), none needs a change.** Every `select` call in `tests/` with a map carrying `data_readers` is in this file (`rg "data_readers=|neutral: |absent at the map" tests`: `:682`, `:772`, `:812`, `:833`, `:864`, `:902`, `:922`, `:930`, `:945`). Besides T-3 and T-4: `:772`, `:812`, `:902`, `:922`, `:930`, `:945` change `docs/guide.md` or `data/catalog.json`, both in their map's base (`_make_data_repo`, `:700-721`; `:900`); `:833` adds `tests/fixtures/sample.json` after the base and expects `data-unmapped` "under tests/", which rule 4 returns before the base check (P-7 sits after it). The probe calls `classify_data_path` directly without `at_base` (`scripts/selection_probe.py:406-408`), so the default `True` keeps its rows (section 8).

### Section 11: trackers

**R-1** (`PROGRESS.md`, the AD-1391 entry's own last bullet; the SEARCH is the tail of line 48, matched once)

SEARCH:
```
The hub patterns, `wide-reach` and the narrowed deletion and rename rules (S1c2) are not built; each only keeps runs fuller. Contract `prompts/ad-1391-s1c1-module-level-edits.md`.
```
REPLACE:
```
The hub patterns, `wide-reach` and the narrowed deletion and rename rules (S1c2) are not built; each only keeps runs fuller. Contract `prompts/ad-1391-s1c1-module-level-edits.md`.
- **S2b, the map capture, its audit hook, host storage and vouching, and the nightly's map hook (shadow-only).** `scripts/select_tests.py --capture-map` runs the suite in two passes under pytest-cov's `--cov-context=test` (pass 1 without the `process_timing` tests on 8 workers, refused when the commit charge is above 58%, pass 2 the marked tests in one process), holds the gate lock, and stops at 75 minutes, 400 MB of scratch space or 92% commit charge (constants set by the quiet-window measurement, #1968). Coverage is read by the file name it recorded, so Windows captures keep their contexts. An audit hook installed at interpreter start in every Python process that keeps the capture's environment records which test file opened which repository data file; an open outside a test's setup or call is doubt (`data_doubt`, always `data-unmapped`), and `data_readers_cover_children` is written true only on Windows when every process's Python children were hooked. A changed data path absent at the map's base is never neutral. `MAP_VERSION` is `"2"`. Maps live in `%LOCALAPPDATA%\ProbOS-gate\maps` behind a vouch that binds the newest map to its commit and green full receipt; `--select` reads only through it and refuses a vouch older than 28 h. The nightly's hook captures after a green night and renews the vouch on a re-vouch night; a refusal or failure never changes the night's verdict. Contract `prompts/ad-1391-s2b-capture-and-measurement.md`.
```

**R-2** (`DECISIONS.md`, AD-1391 section; the anchor occurs once: `grep -c` = 1)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S2b: an open outside a test is doubt.* What the audit hook sees opened during collection, a fixture wider than a function, a teardown or between tests is recorded as doubt and sends the path to the full suite, even when a test names it: such an open serves tests the capture cannot name.
- *S2b: child coverage is counted, not assumed.* Each hooked process records the token it inherited and the processes it started; the map claims child coverage only on Windows, with every process's started programs (outside a closed list of non-Python programs) matched one for one by hooked children. A test that runs a capture reports its inner root to the outer capture.
- *S2b: a map is evidence only through its vouch.* The store binds the newest map to its commit, tree and green full receipt; the selector re-checks every binding and refuses a vouch older than 28 h. A selected receipt can never vouch for a map.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

Then regenerate the ledger pair, never by hand: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; then `... gen_ad_ledger.py --check` (exit 0); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: the `PROGRESS.md:<line>` references after R-1, and the snapshot's `captured_at`, `head` and `subject_count`. Anything else is a hard stop. `docs/development/roadmap.md`: none.

### Section 5R: round-1 review repairs (P-18a to P-20a)

Applied on the tests commit `bbb5db30` (blobs: `scripts/select_tests.py` `dba51b2ce27f13c21837b82c4a2a1a66477b44e8`, `scripts/_capture_audit.py` `2ab50ed3...`, `scripts/testmap_store.py` unchanged since M1), in this order, each SEARCH exactly once at its turn (LF blocks; match after normalising line endings). Every SEARCH below was copied from `git show bbb5db30:<path>` and its anchor counted once (section 15, "Round-1 amendment"). The resulting blobs are the orchestrator's oracle's to compute (no hashing command was available to the Architect in this call). No block overlaps the freeze amendment's targets (the constants of section 10 and the overhead sentence "1.74x on a 466-node subset", whose lines P-18a leaves as they are).

**P-18a** (`scripts/select_tests.py`; module docstring, round-1 finding 6)

SEARCH:
```
edits source, tests, or configuration. ``--capture-map`` runs an instrumented
suite out of band and writes only its map; it is never invoked by
``run_test_gate.py`` and must never be, because coverage instrumentation
```
REPLACE:
```
edits source, tests, or configuration. ``--capture-map`` runs an instrumented
suite out of band and writes its map, and with ``--census`` its census and each
pass's kept log beside that (AD-1391 S2b); it is never invoked by
``run_test_gate.py`` and must never be, because coverage instrumentation
```

**P-18b** (`scripts/select_tests.py`; `TestMap.data_readers`'s comment, round-1 finding 6)

SEARCH:
```
    #: AD-1391 S1b (#1968): data path -> the test files that opened it during
    #: the capture. ``None`` (every v1 map) means no open-tracking evidence, so
    #: no path can be neutral. S2's audit hook fills it; ``MAP_VERSION`` stays
    #: ``"1"`` because the field is optional.
```
REPLACE:
```
    #: AD-1391 S1b (#1968): data path -> the test files that opened it during
    #: the capture. ``None`` means no open-tracking evidence, so no path can be
    #: neutral. S2b's audit hook fills it; ``MAP_VERSION`` became ``"2"`` with
    #: that capture (S2b D8), and a map of another version fires ``map-schema``.
```

**P-18c** (`scripts/select_tests.py`; `terminate_tree` becomes `end_pass_tree`, D17)

SEARCH:
```
def terminate_tree(process: subprocess.Popen[Any]) -> None:
    """Kill ``process`` and every descendant, then reap it (a stopped pass)."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            check=False,
            capture_output=True,
            timeout=30,
        )
    else:
        import signal

        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=30)
```
REPLACE:
```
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
```

**P-18d** (`scripts/select_tests.py`; `_Watch.stop_reason`, D16)

SEARCH:
```
    def stop_reason(self) -> str:
        charge = self.charge()
        if charge is not None:
            self.charge_peak = max(self.charge_peak or 0.0, charge)
        size = directory_bytes(self.scratch)
        self.scratch_peak = max(self.scratch_peak, size)
        if time.monotonic() >= self.deadline:
            return f"the capture ran past {self.limits.timeout_seconds:.0f} s"
        if size > self.limits.max_scratch_bytes:
            return (
                f"the scratch directory holds {size} bytes, over "
                f"{self.limits.max_scratch_bytes}"
            )
        if charge is not None and charge >= self.limits.max_commit_percent:
            return (
                f"the commit charge reached {charge:.1f}% of the limit, at or over "
                f"{self.limits.max_commit_percent:.1f}%"
            )
        return ""
```
REPLACE:
```
    def stop_reason(self) -> str:
        # S2b P-18d: the deadline and the commit charge are judged before the
        # scratch directory is walked (one ``stat`` per file), so the walk
        # never delays either of them.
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
        size = directory_bytes(self.scratch)
        self.scratch_peak = max(self.scratch_peak, size)
        if size > self.limits.max_scratch_bytes:
            return (
                f"the scratch directory holds {size} bytes, over "
                f"{self.limits.max_scratch_bytes}"
            )
        return ""
```

**P-18e** (`scripts/select_tests.py`; `run_capture_pass`'s body, D16 and D17; the signature lines stay)

SEARCH:
```
    """Run one pass under the stop rules: its exit code and ``""``, or ``None``
    and the rule that stopped it (its process tree is killed)."""
    extra: dict[str, Any] = {} if os.name == "nt" else {"start_new_session": True}
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            list(command),
            cwd=cwd,
            env=dict(environment),
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            **extra,
        )
        try:
            while True:
                try:
                    return process.wait(timeout=watch.limits.poll_seconds), ""
                except subprocess.TimeoutExpired:
                    pass
                reason = watch.stop_reason()
                if reason:
                    terminate_tree(process)
                    return None, reason
        except BaseException:
            terminate_tree(process)
            raise
```
REPLACE:
```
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
    included, ends the pass's whole tree (:func:`end_pass_tree`)."""
    gate = _load_sibling("_select_tests_run_test_gate", "run_test_gate.py")
    supervisor = Path(__file__).resolve().with_name("_gate_process_supervisor.py")
    interpreter = getattr(sys, "_base_executable", "") or sys.executable
    extra: dict[str, Any] = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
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
```

**P-18f** (`scripts/select_tests.py`; new helper `checkout_change` before `capture_map`, D18)

SEARCH:
```
        return None
    return kept.as_posix()


def capture_map(
```
REPLACE:
```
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
```

**P-18g** (`scripts/select_tests.py`; `capture_map`, after the analysis, D16 and D18)

SEARCH:
```
    figures["audit"] = evidence.census
    if not evidence.collected:
        return finish(None, ["the capture collected no test node"])
```
REPLACE:
```
    figures["audit"] = evidence.census
    # S2b P-18g: the stop rules hold through the analysis too (it runs in this
    # process and cannot be interrupted, so a capture past a limit here writes
    # no map), and the checkout must still be the one the passes measured.
    late = watch.stop_reason()
    if late:
        return finish(None, [f"{CAPTURE_STOPPED_PREFIX}after the analysis: {late}"])
    moved = checkout_change(repo_root, head=head, tree=head_tree)
    if moved:
        return finish(None, [moved])
    if not evidence.collected:
        return finish(None, ["the capture collected no test node"])
```

**P-19a** (`scripts/_capture_audit.py`; module docstring, D19)

SEARCH:
```
and its program ``prog``), ``error`` (the hook failed; the capture then has no
open-tracking evidence).
"""
```
REPLACE:
```
and its program ``prog``), ``error`` (the hook failed, or could not be
installed; the capture then has no open-tracking evidence). A process whose
hook cannot be installed does not run on: it exits with
``INSTALL_FAILED_EXIT`` before any code of its own (S2b P-19c).
"""
```

**P-19b** (`scripts/_capture_audit.py`; the exit status, D19)

SEARCH:
```
READER_PHASES: frozenset[str] = frozenset({"setup", "run"})
UNKNOWN_PROGRAM = "?"
```
REPLACE:
```
READER_PHASES: frozenset[str] = frozenset({"setup", "run"})
UNKNOWN_PROGRAM = "?"
#: The exit status of a process whose hook could not be installed (S2b P-19c):
#: it ends before running any code of its own, so it opens nothing unrecorded.
INSTALL_FAILED_EXIT = 86
```

**P-19c** (`scripts/_capture_audit.py`; `install()` fails closed, D19; the `global` line and the variables check above it stay)

SEARCH:
```
    parent = os.environ.get(TOKEN_VARIABLE, "")
    token = os.urandom(16).hex()
    _fd = os.open(os.path.join(records, f"{token}.jsonl"), _FLAGS)
    _token, _root = token, os.path.abspath(root)
    os.environ[TOKEN_VARIABLE] = token
    _write({"k": "start", "t": token, "p": parent, "pid": os.getpid()})
    try:
        outers = json.loads(os.environ.pop(OUTER_VARIABLE, "") or "[]")
    except json.JSONDecodeError:
        outers = []  # every enclosing capture then sees a deficit: its flag is false
    for pair in outers if isinstance(outers, list) else []:
        if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(v, str) for v in pair)):
            continue
        outer = os.open(os.path.join(pair[0], f"{token}.jsonl"), _FLAGS)
        try:
            os.write(outer, _line({"k": "start", "t": token, "p": pair[1], "pid": os.getpid()}))
        finally:
            os.close(outer)
    sys.addaudithook(_hook)
```
REPLACE:
```
    try:
        parent = os.environ.get(TOKEN_VARIABLE, "")
        token = os.urandom(16).hex()
        _fd = os.open(os.path.join(records, f"{token}.jsonl"), _FLAGS)
        _token, _root = token, os.path.abspath(root)
        os.environ[TOKEN_VARIABLE] = token
        _write({"k": "start", "t": token, "p": parent, "pid": os.getpid()})
        try:
            outers = json.loads(os.environ.pop(OUTER_VARIABLE, "") or "[]")
        except json.JSONDecodeError:
            outers = []  # every enclosing capture then sees a deficit: its flag is false
        for pair in outers if isinstance(outers, list) else []:
            if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(v, str) for v in pair)):
                continue
            outer = os.open(os.path.join(pair[0], f"{token}.jsonl"), _FLAGS)
            try:
                os.write(outer, _line({"k": "start", "t": token, "p": pair[1], "pid": os.getpid()}))
            finally:
                os.close(outer)
        sys.addaudithook(_hook)
    except Exception as exc:
        # S2b P-19c: fail closed. ``site`` catches an exception from
        # ``sitecustomize`` and runs the program on, which would leave a
        # ``start`` standing for a hook that was never added. So: an ``error``
        # record if the descriptor is open (it voids the capture's open
        # tracking), a line on stderr, and exit before any of this process's
        # own code runs. Both writes are best effort: the exit is the signal.
        detail = f"install: {type(exc).__name__}: {exc}"[:200]
        try:
            _write({"k": "error", "t": _token, "x": detail})
        except Exception:
            pass
        try:
            sys.stderr.write(f"probos capture: the audit hook was not installed ({detail})\n")
            sys.stderr.flush()
        except Exception:
            pass
        os._exit(INSTALL_FAILED_EXIT)
```

**P-20a** (`scripts/testmap_store.py`; module docstring, D20, round-1 finding 3)

SEARCH:
```
renews the vouch of the map captured on that commit. A refusal or a failure is the night's
``map`` outcome and never its verdict.
"""
```
REPLACE:
```
renews the vouch of the map captured on that commit. A refusal or a failure is the night's
``map`` outcome and never its verdict.

One writer at a time, by the caller (S2b D20): :func:`publish` and :func:`revouch` take no
lock of their own. Their only caller is ``CaptureHook``, which the nightly's run stage calls
while it holds ``nightly.lock``, and ``publish`` also runs under the gate lock. A second
writer at the same moment needs a second nightly (another ``--state-root``, or another
clone's nightly on this host, which shares the store); at worst its re-vouch writes back
the vouch it read, which names a map still stored (``prune`` keeps the newest
``MAPS_KEPT``), still bound and still green. Recorded as S2b-R3.
"""
```

### Section 5R2: round-2 review repairs (P-21a to P-24d)

Applied on M3 `c96c654bbc92b9f04e1f9e06eec9e29588853f50` (blobs: `scripts/select_tests.py` `7a7c795dbef76663c5e145052135d003b90a1848`, `scripts/_capture_audit.py` `9ef47e47354581dc07d1d390eb5f21bd3931d3db`, `scripts/testmap_store.py` `672167f2644b80d07f16b5c843260280fee8d128`), in this order, each SEARCH exactly once at its turn (LF blocks; match after normalising line endings). Every SEARCH was copied from the M3 files as checked out in the Architect's worktree at `c96c654b` (section 15, "Round-2 amendment") and its anchor counted once there; no REPLACE text matches a later SEARCH. The resulting blobs are the orchestrator's oracle's to compute (no hashing command was available to the Architect in this call). No block touches a constant of section 10, the overhead sentence, section 9's procedure or a tracker block. Decisions: D16, D19, D20 (amended) and D21 (new), section 2.

**P-21a** (`scripts/select_tests.py`; `directory_bytes` on `os.scandir`, checked during the walk; round-2 finding 1)

SEARCH:
```
def directory_bytes(path: Path) -> int:
    """The bytes of every file under ``path``. A file removed during the walk
    is skipped: it no longer takes space."""
    total = 0
    for root, _directories, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                continue
    return total
```
REPLACE:
```
#: AD-1391 S2b P-21a: the scratch walk calls its check again after every this
#: many directory entries (files and directories alike), so a limit crossed
#: during a long walk is judged within that many entries, however many files
#: the directory holds.
SCRATCH_WALK_CHECK_ENTRIES = 1_000


def directory_bytes(path: Path, check: Callable[[], str] | None = None) -> tuple[int, str]:
    """The bytes of every file under ``path`` and ``""``; or, when ``check``
    returns a reason during the walk, the bytes counted so far and that reason.

    AD-1391 S2b P-21a: one ``os.scandir`` per directory, each size taken from
    its entry (``DirEntry.stat(follow_symlinks=False)``, which on Windows needs
    no system call: the listing carries it), and ``check`` called after every
    ``SCRATCH_WALK_CHECK_ENTRIES`` entries. A link or a junction is counted as
    itself and never followed. A file or directory removed during the walk, or
    one that cannot be listed, is skipped: it no longer takes space, or cannot
    be measured."""
    every = SCRATCH_WALK_CHECK_ENTRIES
    total = 0
    entries = 0
    pending = [path]
    while pending:
        try:
            listing = os.scandir(pending.pop())
        except OSError:
            continue
        with listing:
            for entry in listing:
                entries += 1
                if check is not None and entries % every == 0:
                    reason = check()
                    if reason:
                        return total, reason
                try:
                    if entry.is_dir(follow_symlinks=False) and not entry.is_junction():
                        pending.append(Path(entry.path))
                    else:
                        total += entry.stat(follow_symlinks=False).st_size
                except OSError:
                    continue
    return total, ""
```

**P-21b** (`scripts/select_tests.py`; `_Watch.stop_reason` passes its time and charge rules to the walk; round-2 finding 1)

SEARCH:
```
    def stop_reason(self) -> str:
        # S2b P-18d: the deadline and the commit charge are judged before the
        # scratch directory is walked (one ``stat`` per file), so the walk
        # never delays either of them.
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
        size = directory_bytes(self.scratch)
        self.scratch_peak = max(self.scratch_peak, size)
        if size > self.limits.max_scratch_bytes:
            return (
                f"the scratch directory holds {size} bytes, over "
                f"{self.limits.max_scratch_bytes}"
            )
        return ""
```
REPLACE:
```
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
        # S2b P-18d, P-21b: the deadline and the commit charge are judged
        # before the scratch directory is walked and again after every
        # ``SCRATCH_WALK_CHECK_ENTRIES`` entries of the walk, so a crossing
        # during a walk is judged within that many entries, however many files
        # the directory holds. A walk stopped early still records the bytes it
        # counted, a lower bound, as the peak.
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
```

**P-21c** (`scripts/select_tests.py`; `capture_map` judges the rules after the analysis inside the scratch context; round-2 finding 2, a regression of P-18g)

SEARCH:
```
        evidence = read_audit_records(
            records,
            passes=[item["name"] for item in passes],
            tracked=tracked,
            windows=sys.platform == "win32",
        )
    figures["audit"] = evidence.census
    # S2b P-18g: the stop rules hold through the analysis too (it runs in this
    # process and cannot be interrupted, so a capture past a limit here writes
    # no map), and the checkout must still be the one the passes measured.
    late = watch.stop_reason()
    if late:
        return finish(None, [f"{CAPTURE_STOPPED_PREFIX}after the analysis: {late}"])
    moved = checkout_change(repo_root, head=head, tree=head_tree)
```
REPLACE:
```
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
```

**P-22a** (`scripts/select_tests.py`; `load_map` reads once and parses through `parse_map`; round-2 finding 4, D21)

SEARCH:
```
def load_map(path: Path) -> tuple[TestMap | None, list[str]]:
    """Parse a map file. Any failure is a ``map-missing`` input, never a crash."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"{path.as_posix()}: unreadable test map: {exc}"]
    if not isinstance(payload, dict):
```
REPLACE:
```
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
```

**P-22b** (`scripts/select_tests.py`; `receipt_problems` reads once and judges through `receipt_bytes_problems`; D21)

SEARCH:
```
def receipt_problems(receipt: Path, *, commit: str, tree: str) -> list[str]:
    """Why ``receipt`` is not a green full-gate receipt of ``commit`` and ``tree``
    (``run_test_gate._write_success_receipt``'s schema 1); ``[]`` when it is."""
    try:
        payload = json.loads(receipt.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"{receipt}: unreadable receipt: {exc}"]
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
```
REPLACE:
```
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
```

**P-22c** (`scripts/select_tests.py`; `vouch_problems` reads each file once, through `vouched_map_bytes`; round-2 finding 4, D21)

SEARCH:
```
def vouch_problems(store: Path, vouch: Mapping[str, Any]) -> list[str]:
    """Whether the vouched map and receipt are still the bytes the vouch names,
    and the receipt still a green receipt of the vouched commit and tree."""
    problems: list[str] = []
    map_path = store / vouch["map"]
    try:
        if _sha256_file(map_path) != vouch["map_sha256"]:
            problems.append(f"{map_path}: the map is not the vouched one")
    except OSError as exc:
        problems.append(f"{map_path}: unreadable map: {exc}")
    receipt = Path(vouch["receipt"])
    try:
        changed = _sha256_file(receipt) != vouch["receipt_sha256"]
    except OSError as exc:
        problems.append(f"{receipt}: unreadable receipt: {exc}")
    else:
        if changed:
            problems.append(f"{receipt}: the receipt is not the vouched one")
        problems.extend(receipt_problems(receipt, commit=vouch["commit"], tree=vouch["tree"]))
    return problems
```
REPLACE:
```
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
```

**P-22d** (`scripts/select_tests.py`; `load_vouched_map` parses the bytes it checked; round-2 finding 4, D21)

SEARCH:
```
    map_path = store / vouch["map"]
    problems = vouch_problems(store, vouch)
    vouched_at = datetime.fromisoformat(vouch["vouched_at"])
    age = now - vouched_at
    if age < timedelta(0):
        problems.append(f"{map_path}: vouched at {vouch['vouched_at']}, after now")
    elif age > MAP_FRESH_FOR:
        problems.append(
            f"{map_path}: last vouched at {vouch['vouched_at']}, more than "
            f"{MAP_FRESH_FOR.total_seconds() / 3600:g} h ago"
        )
    if problems:
        return None, problems, map_path
    test_map, errors = load_map(map_path)
```
REPLACE:
```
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
```

**P-23a** (`scripts/_capture_audit.py`; the acknowledgement event; round-2 finding 3, D19)

SEARCH:
```
#: The exit status of a process whose hook could not be installed (S2b P-19c):
#: it ends before running any code of its own, so it opens nothing unrecorded.
INSTALL_FAILED_EXIT = 86
```
REPLACE:
```
#: The exit status of a process whose hook could not be installed (S2b P-19c):
#: it ends before running any code of its own, so it opens nothing unrecorded.
INSTALL_FAILED_EXIT = 86
#: The audit event ``install`` raises right after adding the hook; only this
#: hook answers it (S2b P-23c, D19). An earlier audit hook can refuse the
#: registration without ``sys.addaudithook`` raising, so the answer, not the
#: absence of an exception, shows the hook was added.
INSTALLED_EVENT = "probos.capture.installed"
```

**P-23b** (`scripts/_capture_audit.py`; `_hook` answers the acknowledgement; D19)

SEARCH:
```
def _hook(event: str, args: tuple[object, ...]) -> None:
    if event != "open" and event != POPEN_EVENT and event not in SPAWN_EVENTS:
        return
```
REPLACE:
```
def _hook(event: str, args: tuple[object, ...]) -> None:
    if event != "open" and event != POPEN_EVENT and event not in SPAWN_EVENTS:
        if event == INSTALLED_EVENT and len(args) == 1 and isinstance(args[0], list):
            # S2b P-23b: the answer ``install`` waits for (D19).
            args[0].append(_token)
        return
```

**P-23c** (`scripts/_capture_audit.py`; `install` refuses a registration its hook does not answer; round-2 finding 3, D19; `start` stays first)

SEARCH:
```
            finally:
                os.close(outer)
        sys.addaudithook(_hook)
    except Exception as exc:
```
REPLACE:
```
            finally:
                os.close(outer)
        sys.addaudithook(_hook)
        # S2b P-23c (D19): ``sys.addaudithook`` returns without adding the hook
        # when an earlier audit hook refuses it with an exception CPython
        # suppresses, so no exception is no proof. The hook must answer this
        # event, or the process ends below like any other failed install.
        heard: list[str] = []
        sys.audit(INSTALLED_EVENT, heard)
        if heard != [token]:
            raise RuntimeError(
                "sys.addaudithook did not add the hook: an earlier audit hook refused it"
            )
    except Exception as exc:
```

**P-23d** (`scripts/_capture_audit.py`; module docstring; D19)

SEARCH:
```
installed; the capture then has no open-tracking evidence). A process whose
hook cannot be installed does not run on: it exits with
``INSTALL_FAILED_EXIT`` before any code of its own (S2b P-19c).
```
REPLACE:
```
installed; the capture then has no open-tracking evidence). A process whose
hook cannot be installed, or does not answer ``INSTALLED_EVENT`` after its
registration (S2b P-23c), does not run on: it exits with
``INSTALL_FAILED_EXIT`` before any code of its own (S2b P-19c).
```

**P-24a** (`scripts/testmap_store.py`; module docstring, the true worst case; round-2 finding 5, a regression of P-20a's text; D20)

SEARCH:
```
writer at the same moment needs a second nightly (another ``--state-root``, or another
clone's nightly on this host, which shares the store); at worst its re-vouch writes back
the vouch it read, which names a map still stored (``prune`` keeps the newest
``MAPS_KEPT``), still bound and still green. Recorded as S2b-R3.
```
REPLACE:
```
writer at the same moment needs a second nightly (another ``--state-root``, or another
clone's nightly on this host, which shares the store). Its worst case: a re-vouch that
checked the vouch before a publish replaced it writes the older vouch back, and when that
publish pruned the map the older vouch names, the selector refuses the store (an
unreadable map: fail-broad) until the next publish; and of two publishes of one commit in
one second, the second is refused (a stored name is written once, D21). No interleaving
makes the selector use a map other than the one the vouch names, bound to its receipt: it
reads each file once and parses the bytes it checked (``select_tests.load_vouched_map``).
Recorded as S2b-R3.
```

**P-24b** (`scripts/testmap_store.py`; new helper `_store_new` after `_write_atomic`; round-2 finding 4, D21)

SEARCH:
```
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
```
REPLACE:
```
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _store_new(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` once (S2b P-24b, D21): created exclusively and
    written in full before any vouch names it, never replaced. ``ValueError``
    when ``path`` already holds other bytes; nothing is written when it holds
    exactly ``data``. A file this call created and could not finish is removed."""
    try:
        handle = path.open("xb")
    except FileExistsError:
        try:
            existing = path.read_bytes()
        except OSError as exc:
            raise ValueError(f"{path.name} already exists and cannot be read: {exc}") from exc
        if existing != data:
            raise ValueError(
                f"{path.name} already holds another map; a stored name is written once"
            )
        return
    try:
        with handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
```

**P-24c** (`scripts/testmap_store.py`; `publish` reads each input once, validates those bytes, stores them once; round-2 finding 4, D21)

SEARCH:
```
    size = map_source.stat().st_size
    if size > selector.MAP_MAX_BYTES:
        raise ValueError(f"the map is {size} bytes, over {selector.MAP_MAX_BYTES}")
    test_map, errors = selector.load_map(map_source)
    if test_map is None:
        raise ValueError("; ".join(errors))
    if (test_map.base_commit, test_map.base_tree) != (commit, tree):
        raise ValueError(f"the map's base {test_map.base_commit} is not the night's commit {commit}")
    problems = selector.receipt_problems(receipt, commit=commit, tree=tree)
    if problems:
        raise ValueError("; ".join(problems))
    store.mkdir(parents=True, exist_ok=True)
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = f"testmap-{stamp}-{commit[:12]}.json"
    data = map_source.read_bytes()
    _write_atomic(store / name, data)
    moment = _iso(now)
```
REPLACE:
```
    # S2b P-24c (D21): each input is read once; the bytes validated are the
    # bytes stored and hashed into the vouch.
    try:
        data = map_source.read_bytes()
        receipt_data = receipt.read_bytes()
    except OSError as exc:
        raise ValueError(f"an input could not be read: {exc}") from exc
    size = len(data)
    if size > selector.MAP_MAX_BYTES:
        raise ValueError(f"the map is {size} bytes, over {selector.MAP_MAX_BYTES}")
    test_map, errors = selector.parse_map(data, map_source)
    if test_map is None:
        raise ValueError("; ".join(errors))
    if (test_map.base_commit, test_map.base_tree) != (commit, tree):
        raise ValueError(f"the map's base {test_map.base_commit} is not the night's commit {commit}")
    problems = selector.receipt_bytes_problems(receipt_data, receipt=receipt, commit=commit, tree=tree)
    if problems:
        raise ValueError("; ".join(problems))
    store.mkdir(parents=True, exist_ok=True)
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = f"testmap-{stamp}-{commit[:12]}.json"
    _store_new(store / name, data)
    moment = _iso(now)
```

**P-24d** (`scripts/testmap_store.py`; the vouch hashes the receipt bytes validated; D21)

SEARCH:
```
            "receipt_sha256": _sha256_bytes(receipt.read_bytes()),
```
REPLACE:
```
            "receipt_sha256": _sha256_bytes(receipt_data),
```

### Section 5R3: round-3 review repairs (A6: P-25a, P-25b, P-26a to P-26j)

Applied on M4 `40d7c80324dc3bc629e98f86c6940a12233ae937` (blobs: `scripts/select_tests.py` `fe3ba945605c492553635bc118cfd6494119f249`, `tests/test_ad1391_map_capture.py` `3ef4cb8deb5d7621d90fb095bb1b6d21dbcb4be9`), in this order, each SEARCH exactly once at its turn (LF blocks; match after normalising line endings). Every SEARCH was copied from the M4 files as checked out in the Architect's worktree at `40d7c803` (section 15, "Round-3 amendment"); P-25a's SEARCH is P-21a's REPLACE as applied. No REPLACE text matches a later SEARCH. The resulting blobs are the orchestrator's oracle's to compute. No block touches `scripts/_capture_audit.py`, `scripts/testmap_store.py`, a constant of section 10, the overhead sentence, section 9's procedure or a tracker block. Decisions: D16 (amended), section 2; the sibling sweep: section 16, item 19.

**P-25a** (`scripts/select_tests.py`; `directory_bytes` back on `os.walk`, each size read fresh, junctions pruned, the check kept; round-3 findings 1 and 2 and the junction clarification)

SEARCH:
```
def directory_bytes(path: Path, check: Callable[[], str] | None = None) -> tuple[int, str]:
    """The bytes of every file under ``path`` and ``""``; or, when ``check``
    returns a reason during the walk, the bytes counted so far and that reason.

    AD-1391 S2b P-21a: one ``os.scandir`` per directory, each size taken from
    its entry (``DirEntry.stat(follow_symlinks=False)``, which on Windows needs
    no system call: the listing carries it), and ``check`` called after every
    ``SCRATCH_WALK_CHECK_ENTRIES`` entries. A link or a junction is counted as
    itself and never followed. A file or directory removed during the walk, or
    one that cannot be listed, is skipped: it no longer takes space, or cannot
    be measured."""
    every = SCRATCH_WALK_CHECK_ENTRIES
    total = 0
    entries = 0
    pending = [path]
    while pending:
        try:
            listing = os.scandir(pending.pop())
        except OSError:
            continue
        with listing:
            for entry in listing:
                entries += 1
                if check is not None and entries % every == 0:
                    reason = check()
                    if reason:
                        return total, reason
                try:
                    if entry.is_dir(follow_symlinks=False) and not entry.is_junction():
                        pending.append(Path(entry.path))
                    else:
                        total += entry.stat(follow_symlinks=False).st_size
                except OSError:
                    continue
    return total, ""
```
REPLACE:
```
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
    directory is neither followed nor counted. ``check`` is called each time
    the count of entries (file names and directory names alike) reaches the
    next multiple of ``SCRATCH_WALK_CHECK_ENTRIES``: after a directory's
    subdirectories are counted, and in the loop over its files, before each
    file is measured.

    Two costs: the fresh ``lstat`` takes about 1.8 s per 30,000 files on this
    host (measured 2026-12-02; the listing's cached sizes took about 0.03 s
    but counted a removed file), and ``os.walk`` lists a whole directory
    before it yields it, so one directory's listing is not interrupted."""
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
```

**P-25b** (`scripts/select_tests.py`; `_Watch.stop_reason`'s comment states the listing bound; P-25a)

SEARCH:
```
        # S2b P-18d, P-21b: the deadline and the commit charge are judged
        # before the scratch directory is walked and again after every
        # ``SCRATCH_WALK_CHECK_ENTRIES`` entries of the walk, so a crossing
        # during a walk is judged within that many entries, however many files
        # the directory holds. A walk stopped early still records the bytes it
        # counted, a lower bound, as the peak.
```
REPLACE:
```
        # S2b P-18d, P-21b, P-25a: the deadline and the commit charge are
        # judged before the scratch directory is walked and again after every
        # ``SCRATCH_WALK_CHECK_ENTRIES`` entries of the walk, so a crossing
        # during a walk is judged within that many entries, plus at most one
        # directory's listing (``os.walk`` lists a directory whole before it
        # yields it), however many files the directory holds. A walk stopped
        # early still records the bytes it counted, a lower bound, as the peak.
```

**P-26a** (`tests/test_ad1391_map_capture.py`; test 6 marked: its child runs under `_run_child`'s 120 s timeout; round-3 finding 3)

SEARCH:
```
def test_an_installed_hook_records_its_start_opens_and_spawns(tmp_path: Path) -> None:
    hook_dir = tmp_path / "hook"
    select_tests.write_capture_hook(hook_dir)
```
REPLACE:
```
@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
def test_an_installed_hook_records_its_start_opens_and_spawns(tmp_path: Path) -> None:
    hook_dir = tmp_path / "hook"
    select_tests.write_capture_hook(hook_dir)
```

**P-26b** (test 7 marked; `_run_child`)

SEARCH:
```
def test_a_nested_capture_reports_its_root_to_every_outer_records(tmp_path: Path) -> None:
    audit = _capture_audit_under_test
    hook_dir, root = tmp_path / "hook", tmp_path / "repo"
```
REPLACE:
```
@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
def test_a_nested_capture_reports_its_root_to_every_outer_records(tmp_path: Path) -> None:
    audit = _capture_audit_under_test
    hook_dir, root = tmp_path / "hook", tmp_path / "repo"
```

**P-26c** (test 44 marked; `_run_hooked`, which calls `_run_child`)

SEARCH:
```
@WINDOWS_ONLY
def test_a_multiprocessing_child_is_named_by_its_application(tmp_path: Path) -> None:
    code = "\n".join(
```
REPLACE:
```
@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
@WINDOWS_ONLY
def test_a_multiprocessing_child_is_named_by_its_application(tmp_path: Path) -> None:
    code = "\n".join(
```

**P-26d** (test 45 marked; `_run_hooked`)

SEARCH:
```
@WINDOWS_ONLY
def test_os_open_os_system_and_os_spawn_are_recorded(tmp_path: Path) -> None:
    """The evidence on this host for the arguments of three events whose C sources are not pinned."""
```
REPLACE:
```
@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
@WINDOWS_ONLY
def test_os_open_os_system_and_os_spawn_are_recorded(tmp_path: Path) -> None:
    """The evidence on this host for the arguments of three events whose C sources are not pinned."""
```

**P-26e** (test 47's clock held: the verdict is about the order of the rules, not the time; the reviewer's clock gap of 61 s would read `ran past` in [charge] and [calm])

SEARCH:
```
    watch = select_tests._Watch(
        deadline=time.monotonic() + (-1.0 if expired else 60.0),
        limits=select_tests.CaptureLimits(max_scratch_bytes=10, max_commit_percent=92.0),
```
REPLACE:
```
    watch = select_tests._Watch(
        # A6: a deadline already past or never reached, so no clock gap can change the verdict.
        deadline=float("-inf") if expired else float("inf"),
        limits=select_tests.CaptureLimits(max_scratch_bytes=10, max_commit_percent=92.0),
```

**P-26f** (test 49 marked; its `subprocess.run(..., timeout=120)`)

SEARCH:
```
def test_a_hook_that_cannot_install_ends_its_process(tmp_path: Path) -> None:
    audit = _capture_audit_under_test
    hook_dir = tmp_path / "hook"
```
REPLACE:
```
@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
def test_a_hook_that_cannot_install_ends_its_process(tmp_path: Path) -> None:
    audit = _capture_audit_under_test
    hook_dir = tmp_path / "hook"
```

**P-26g** (test 52 marked; its `subprocess.run(..., timeout=120)`)

SEARCH:
```
@pytest.mark.parametrize("refused", [pytest.param(True, id="refused"), pytest.param(False, id="accepted")])
def test_a_refused_hook_registration_ends_its_process(tmp_path: Path, refused: bool) -> None:
    audit = _capture_audit_under_test
```
REPLACE:
```
@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
@pytest.mark.parametrize("refused", [pytest.param(True, id="refused"), pytest.param(False, id="accepted")])
def test_a_refused_hook_registration_ends_its_process(tmp_path: Path, refused: bool) -> None:
    audit = _capture_audit_under_test
```

**P-26h** (test 53: the counts re-derived for P-25a's walk, unchanged at 3 and 1; a new case [directories] for the check after a directory's subdirectories)

SEARCH:
```
@pytest.mark.parametrize(
    "case",
    [
        pytest.param("complete", id="complete"),
        pytest.param("stopped", id="stopped"),
        pytest.param("no-check", id="no-check"),
        pytest.param("missing", id="missing"),
    ],
)
def test_the_scratch_walk_counts_every_file_and_stops_on_its_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 2)
    scratch = _scratch_tree(tmp_path / "scratch")
    calls: list[int] = []

    def check() -> str:
        calls.append(1)
        return "stop" if case == "stopped" else ""

    if case == "complete":
        assert select_tests.directory_bytes(scratch, check) == (15, "")
        assert len(calls) == 3
    elif case == "stopped":
        size, reason = select_tests.directory_bytes(scratch, check)
        assert reason == "stop"
        assert size < 15
        assert len(calls) == 1
    elif case == "no-check":
        assert select_tests.directory_bytes(scratch) == (15, "")
    else:
        assert select_tests.directory_bytes(tmp_path / "absent", check) == (0, "")
        assert calls == []
```
REPLACE:
```
@pytest.mark.parametrize(
    "case",
    [
        pytest.param("complete", id="complete"),
        pytest.param("stopped", id="stopped"),
        pytest.param("no-check", id="no-check"),
        pytest.param("missing", id="missing"),
        pytest.param("directories", id="directories"),
    ],
)
def test_the_scratch_walk_counts_every_file_and_stops_on_its_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 2)
    scratch = _scratch_tree(tmp_path / "scratch")
    calls: list[int] = []

    def check() -> str:
        calls.append(1)
        return "stop" if case == "stopped" else ""

    # P-25a counts root's one directory name (1), its two files (2: a check, 3),
    # sub's one directory name (4: a check), sub's two files (5, 6: a check) and
    # deeper's file (7): three checks, the first before any file is measured.
    if case == "complete":
        assert select_tests.directory_bytes(scratch, check) == (15, "")
        assert len(calls) == 3
    elif case == "stopped":
        size, reason = select_tests.directory_bytes(scratch, check)
        assert reason == "stop"
        assert size < 15
        assert len(calls) == 1
    elif case == "no-check":
        assert select_tests.directory_bytes(scratch) == (15, "")
    elif case == "directories":
        # Three directory names and no file: only the check after a directory's
        # subdirectories are counted reaches entry 2.
        bare = tmp_path / "directories"
        for name in ("d1", "d2", "d3"):
            (bare / name).mkdir(parents=True)
        assert select_tests.directory_bytes(bare, check) == (0, "")
        assert len(calls) == 1
    else:
        assert select_tests.directory_bytes(tmp_path / "absent", check) == (0, "")
        assert calls == []
```

**P-26i** (test 54's clock held: the verdict is about the charge and the walk; the reviewer's clock gap `[100, 161]` read `ran past`)

SEARCH:
```
    watch = select_tests._Watch(
        deadline=time.monotonic() + 60.0,
        limits=select_tests.CaptureLimits(max_scratch_bytes=1_000_000, max_commit_percent=92.0),
```
REPLACE:
```
    watch = select_tests._Watch(
        # A6: the deadline is never reached, so no clock gap can change the verdict.
        deadline=float("inf"),
        limits=select_tests.CaptureLimits(max_scratch_bytes=1_000_000, max_commit_percent=92.0),
```

**P-26j** (tests 59 to 61 and the helper `_ListingThatFails`, after test 58)

SEARCH:
```
def test_a_map_that_is_not_utf8_is_map_missing(tmp_path: Path) -> None:
    path = tmp_path / "map.json"
    path.write_bytes(b'{"contexts": {"\xff": []}}')

    for loaded, errors in (select_tests.load_map(path), select_tests.parse_map(path.read_bytes(), path)):
        # Before P-22a, ``load_map`` raised ``UnicodeDecodeError``.
        assert loaded is None
        assert len(errors) == 1 and "unreadable test map" in errors[0]
```
REPLACE:
```
def test_a_map_that_is_not_utf8_is_map_missing(tmp_path: Path) -> None:
    path = tmp_path / "map.json"
    path.write_bytes(b'{"contexts": {"\xff": []}}')

    for loaded, errors in (select_tests.load_map(path), select_tests.parse_map(path.read_bytes(), path)):
        # Before P-22a, ``load_map`` raised ``UnicodeDecodeError``.
        assert loaded is None
        assert len(errors) == 1 and "unreadable test map" in errors[0]


def test_a_file_removed_during_the_scratch_walk_is_not_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 1)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    gone = scratch / "a-gone"
    gone.write_bytes(b"x" * 123)
    (scratch / "b-kept").write_bytes(b"xx")
    calls: list[int] = []

    def check() -> str:
        # The first call comes after the listing named both files and before either is measured.
        calls.append(1)
        gone.unlink(missing_ok=True)
        return ""

    # Before P-25a, on Windows, the listing's cached size counted the removed file (125).
    assert select_tests.directory_bytes(scratch, check) == (2, "")
    assert len(calls) == 2
    assert not gone.exists()


class _ListingThatFails:
    """An ``os.scandir`` listing whose ``fail_at``-th ``next`` raises ``PermissionError``."""

    def __init__(self, listing: Any, fail_at: int) -> None:
        self._listing = listing
        self._fail_at = fail_at
        self._count = 0

    def __enter__(self) -> _ListingThatFails:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._listing.close()

    def __iter__(self) -> _ListingThatFails:
        return self

    def __next__(self) -> Any:
        self._count += 1
        if self._count == self._fail_at:
            raise PermissionError("listing became unreadable")
        return next(self._listing)

    def close(self) -> None:
        self._listing.close()


def test_a_directory_whose_listing_fails_is_skipped_as_os_walk_skips_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scratch = _scratch_tree(tmp_path / "scratch")
    original = os.scandir

    def scandir(path: Any = ".") -> Any:
        listing = original(path)
        if os.path.basename(os.fspath(path)) == "sub":
            return _ListingThatFails(listing, fail_at=2)
        return listing

    monkeypatch.setattr(os, "scandir", scandir)

    # The premise: os.walk (which calls the module's scandir) drops the whole of sub, c, d and deeper/e.
    assert [os.path.basename(root) for root, _directories, _files in os.walk(scratch)] == ["scratch"]
    # Before P-25a the error escaped from directory_bytes; now a and b remain.
    assert select_tests.directory_bytes(scratch) == (3, "")


@WINDOWS_ONLY
def test_a_junction_in_the_scratch_is_not_followed(tmp_path: Path) -> None:
    import _winapi

    scratch = _scratch_tree(tmp_path / "scratch")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "big").write_bytes(b"x" * 100)
    link = scratch / "link"
    _winapi.CreateJunction(str(outside), str(link))
    try:
        # The premise: a junction, not a link, which os.walk(followlinks=False) descends on 3.12.
        assert os.path.isjunction(link) and not os.path.islink(link)
        assert str(link) in [root for root, _directories, _files in os.walk(scratch)]
        assert select_tests.directory_bytes(scratch) == (15, "")
    finally:
        os.rmdir(link)
    assert (outside / "big").exists()
```

### Section 5R4: round-4 review repairs (A7: P-27a to P-27g)

Applied on M5 `fa4ab8cb790057bee3d6b9ce0bafaca9e36af091` (blobs: `scripts/select_tests.py` `bd038e08e4d9344d589a63fc114f6606d2c4c957`, `tests/test_ad1391_map_capture.py` `7e52f4dd36412a03335b9e6514198d3516274173`), in this order, each SEARCH exactly once at its turn (LF blocks; match after normalising line endings). Every SEARCH was copied from the M5 files as checked out in the Architect's worktree at `fa4ab8cb` (section 15, "Round-4 amendment"). No REPLACE text matches a later SEARCH. The resulting blobs are the orchestrator's oracle's to compute. P-27b to P-27f change comments and docstrings only: **no statement of `scripts/select_tests.py` changes**, and the walk's code stays as M5 has it (the brake's ruling of 23:09Z: correct the claim, leave the loop). No block touches `scripts/_capture_audit.py`, `scripts/testmap_store.py`, a constant's value, the overhead sentence, section 9's procedure or a tracker block. Decisions: D16 (amended), section 2; the two sweeps: section 16, item 20.

**P-27a** (`tests/test_ad1391_map_capture.py`; test 43's helper waits without a deadline of its own; round-4 finding 1)

SEARCH:
```
    thread = threading.Thread(target=run)
    thread.start()
    thread.join(timeout=30)
    assert not thread.is_alive()
    return found
```
REPLACE:
```
    thread = threading.Thread(target=run)
    thread.start()
    # A7 (round-4 finding 1): no deadline of its own. A hang is stopped by the
    # repository's pytest timeout (``timeout`` in pyproject.toml), never judged here.
    thread.join()
    return found
```

**P-27b** (`scripts/select_tests.py`; the stop rules' constants: when they are judged)

SEARCH:
```
#: AD-1391 S2b: stop rules, checked every ``CAPTURE_POLL_SECONDS`` while a pass
#: runs. Provisional: set from the measurement (S2b section 10).
```
REPLACE:
```
#: AD-1391 S2b: stop rules, judged after each wait of up to
#: ``CAPTURE_POLL_SECONDS`` for a running pass to exit, and inside each
#: scratch walk (A7). Provisional: set from the measurement (S2b section 10).
```

**P-27c** (`scripts/select_tests.py`; `CaptureLimits`'s docstring)

SEARCH:
```
    """AD-1391 S2b: the stop rules of one capture, checked every ``poll_seconds``."""
```
REPLACE:
```
    """AD-1391 S2b: the stop rules of one capture. A running pass is judged
    after each wait of up to ``poll_seconds`` for it to exit, so two
    judgements are that wait plus one judgement's own time apart (A7: a
    judgement walks the scratch directory, ``directory_bytes``)."""
```

**P-27d** (`scripts/select_tests.py`; the interval's comment; round-4 finding 2)

SEARCH:
```
#: AD-1391 S2b P-21a: the scratch walk calls its check again after every this
#: many directory entries (files and directories alike), so a limit crossed
#: during a long walk is judged within that many entries, however many files
#: the directory holds.
```
REPLACE:
```
#: AD-1391 S2b P-21a, A7: the scratch walk calls its check once whenever its
#: count of directory entries (files and directories alike) has reached the
#: next multiple of this, so at most this many files are measured between two
#: calls. The work it cannot interrupt between them (each directory's listing
#: and the metadata reads on its subdirectories) is bounded in the docstring
#: of ``directory_bytes``.
```

**P-27e** (`scripts/select_tests.py`; `directory_bytes`'s docstring states the true bound; round-4 finding 2)

SEARCH:
```
    directory is neither followed nor counted. ``check`` is called each time
    the count of entries (file names and directory names alike) reaches the
    next multiple of ``SCRATCH_WALK_CHECK_ENTRIES``: after a directory's
    subdirectories are counted, and in the loop over its files, before each
    file is measured.

    Two costs: the fresh ``lstat`` takes about 1.8 s per 30,000 files on this
    host (measured 2026-12-02; the listing's cached sizes took about 0.03 s
    but counted a removed file), and ``os.walk`` lists a whole directory
    before it yields it, so one directory's listing is not interrupted."""
```
REPLACE:
```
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
```

**P-27f** (`scripts/select_tests.py`; `_Watch.stop_reason`'s comment points at the bound)

SEARCH:
```
        # S2b P-18d, P-21b, P-25a: the deadline and the commit charge are
        # judged before the scratch directory is walked and again after every
        # ``SCRATCH_WALK_CHECK_ENTRIES`` entries of the walk, so a crossing
        # during a walk is judged within that many entries, plus at most one
        # directory's listing (``os.walk`` lists a directory whole before it
        # yields it), however many files the directory holds. A walk stopped
        # early still records the bytes it counted, a lower bound, as the peak.
```
REPLACE:
```
        # S2b P-18d, P-21b, P-25a, A7: the deadline and the commit charge are
        # judged before the scratch directory is walked and again at each call
        # ``directory_bytes`` makes, so a crossing during a walk is judged
        # within at most ``SCRATCH_WALK_CHECK_ENTRIES`` file measurements plus
        # the listings and metadata reads the walk cannot interrupt (the bound
        # is stated in the docstring of ``directory_bytes``). A walk stopped
        # early still records the bytes it counted, a lower bound, as the peak.
```

**P-27g** (`tests/test_ad1391_map_capture.py`; test 62 after test 61, the file's last test; round-4 finding 2)

SEARCH:
```
    try:
        # The premise: a junction, not a link, which os.walk(followlinks=False) descends on 3.12.
        assert os.path.isjunction(link) and not os.path.islink(link)
        assert str(link) in [root for root, _directories, _files in os.walk(scratch)]
        assert select_tests.directory_bytes(scratch) == (15, "")
    finally:
        os.rmdir(link)
    assert (outside / "big").exists()
```
REPLACE:
```
    try:
        # The premise: a junction, not a link, which os.walk(followlinks=False) descends on 3.12.
        assert os.path.isjunction(link) and not os.path.islink(link)
        assert str(link) in [root for root, _directories, _files in os.walk(scratch)]
        assert select_tests.directory_bytes(scratch) == (15, "")
    finally:
        os.rmdir(link)
    assert (outside / "big").exists()


@pytest.mark.parametrize("stops", [pytest.param(True, id="stopped"), pytest.param(False, id="continued")])
def test_a_wide_directory_is_judged_before_os_walk_resumes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stops: bool
) -> None:
    # A7 (round-4 finding 2): 2,501 empty subdirectories and no file. At an
    # interval of 2,501 the count reaches the check only once every
    # subdirectory name is counted.
    monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 2_501)
    wide = tmp_path / "wide"
    for number in range(2_501):
        (wide / f"d{number:04d}").mkdir(parents=True)
    inside = os.path.normcase(str(wide))
    listings: list[str] = []
    link_tests: list[str] = []
    original_scandir, original_islink = os.scandir, os.path.islink

    def scandir(path: Any = ".") -> Any:
        if os.path.normcase(os.fspath(path)).startswith(inside):
            listings.append(os.fspath(path))
        return original_scandir(path)

    def islink(path: Any) -> bool:
        if os.path.normcase(os.fspath(path)).startswith(inside):
            link_tests.append(os.fspath(path))
        return original_islink(path)

    # os.walk calls the module's scandir and binds os.path.islink when it starts (Lib/os.py:349, :366).
    monkeypatch.setattr(os, "scandir", scandir)
    monkeypatch.setattr(os.path, "islink", islink)
    seen: list[tuple[int, int]] = []

    def check() -> str:
        seen.append((len(listings), len(link_tests)))
        return "stop" if stops else ""

    result = select_tests.directory_bytes(wide, check)

    # One call, after the one listing and before os.walk resumes: no link test, no second listing.
    assert seen == [(1, 0)]
    if stops:
        assert result == (0, "stop")
        assert (len(listings), len(link_tests)) == (1, 0)
    else:
        # The premise the stated bound rests on: once resumed, os.walk tests each
        # subdirectory for a link and lists each, with no call between (Lib/os.py:425-432).
        assert result == (0, "")
        assert (len(listings), len(link_tests)) == (2_502, 2_501)
```

### Section 5R5: S2b-T, two `process_timing` marks (A10: P-28a, P-28b)

Applied on M6 `221b5022ba89ca3d731f6a01030dc967ff952ed8`, in this order, each SEARCH exactly once in its file (`grep -c` of each block's first line in the Architect's worktree at A9 `6bfa5014`, whose code is M6: 1 and 1). Each REPLACE adds only the decorator lines above the function's unchanged signature. The form is the mark M2 already carries (`tests/test_ad1246_long_run_promotion.py:469-471`); the marker guard (`tests/test_bf1030_process_timing_marker.py:38-49`) takes one literal, non-empty `reason=` and no positional argument. Decision: the fourth brake (01:50Z, #1968 comment 7364818012), section 3, "S2b-T".

**P-28a** (`tests/test_ad1263_shapley_players_not_ballots.py`, a method of `TestGameSizeIsThePlayerCount`; its bound is `assert elapsed < 0.5` at `:255`)

SEARCH:
```
    def test_the_exact_path_stays_inside_the_bf850_budget_under_ballot_multiplicity(
        self, monkeypatch,
    ):
```
REPLACE:
```
    @pytest.mark.process_timing(
        reason="BF-850: the exact Shapley path must finish within its 0.5 s budget, 25 ballots per player"
    )
    def test_the_exact_path_stays_inside_the_bf850_budget_under_ballot_multiplicity(
        self, monkeypatch,
    ):
```

**P-28b** (`tests/test_ad1246_long_run_promotion.py`; its bounds are the promotion at 2.0 s (`:276`, `:280`), a beat counted at the acknowledgement (`:295`) and another within 0.5 s after it (`:298-299`))

SEARCH:
```
async def test_m1_long_run_promotes_keeps_running_and_reports_once(
    tmp_path: Path, conversation_stores: Any,
) -> None:
```
REPLACE:
```
@pytest.mark.process_timing(
    reason="BF-913: the long child must write a beat before the 2.0 s promotion is acknowledged, and another within 0.5 s"
)
async def test_m1_long_run_promotes_keeps_running_and_reports_once(
    tmp_path: Path, conversation_stores: Any,
) -> None:
```

**The Builder's checks** (from the worktree's root):
2. `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1263_shapley_players_not_ballots.py tests/test_ad1246_long_run_promotion.py --collect-only -q -n 0 -m process_timing`: both nodes listed.
3. The same with `-m "not process_timing"`: neither node listed.

### Section 5R6: S2b-T round 3, a tracer-aware budget and the capture limit (A12: P-29a to P-29d)

Applied on M7 `0529455a5cca4826acb726252cb9f908897c3def`, in this order, each SEARCH exactly once in its file. Decision: the Architect's ruling of 2026-12-03 04:06Z (section 3, "S2b-T round 3").

**P-29a** (`tests/test_ad1263_shapley_players_not_ballots.py`, the imports)

SEARCH:
```
import json
import time
from typing import Any
```
REPLACE:
```
import json
import sys
import time
from typing import Any
```

**P-29b** (the same file, the budget test of `TestGameSizeIsThePlayerCount`, `:233-258`: 0.5 s without a tracer, 2.0 s with one; the mark stays and its `reason=` names both budgets)

SEARCH:
```
    @pytest.mark.process_timing(
        reason="BF-850: the exact Shapley path must finish within its 0.5 s budget, 25 ballots per player"
    )
    def test_the_exact_path_stays_inside_the_bf850_budget_under_ballot_multiplicity(
        self, monkeypatch,
    ):
        """BF-850 is re-breakable by the obvious implementation.

        Flattening a player's ballots back into ``_evaluate_coalition`` is
        arithmetically identical but makes coalition evaluation O(ballots):
        measured at this shape, 3.23 s against 0.06 s for the weight-pair form.
        """
        took = self._spy_paths(monkeypatch)
        votes = [
            _vote(f"p{i}", True)
            for i in range(MAX_EXACT_SHAPLEY)
            for _ in range(25)
        ]

        start = time.monotonic()
        sv = shapley.compute_shapley_values(votes, THRESHOLD)
        elapsed = time.monotonic() - start

        assert took == ["exact"], "premise: the exact path is what is being timed"
        assert len(sv) == MAX_EXACT_SHAPLEY
        assert elapsed < 0.5, f"exact path took {elapsed:.2f}s with 25 ballots per player"
```
REPLACE:
```
    @pytest.mark.process_timing(
        reason="BF-850: the exact Shapley path must finish within its budget (0.5 s, 2.0 s under a tracer), 25 ballots per player"
    )
    def test_the_exact_path_stays_inside_the_bf850_budget_under_ballot_multiplicity(
        self, monkeypatch,
    ):
        """BF-850 is re-breakable by the obvious implementation.

        Flattening a player's ballots back into ``_evaluate_coalition`` is
        arithmetically identical but makes coalition evaluation O(ballots):
        measured at this shape, 3.23 s against 0.06 s for the weight-pair form.
        """
        took = self._spy_paths(monkeypatch)
        votes = [
            _vote(f"p{i}", True)
            for i in range(MAX_EXACT_SHAPLEY)
            for _ in range(25)
        ]
        # AD-1391 S2b: under coverage (the test-map capture) this path took
        # 0.516 s serially in S2b's measurement run 2, so a traced run gets 2.0 s.
        traced = (
            sys.gettrace() is not None
            or sys.monitoring.get_tool(sys.monitoring.COVERAGE_ID) is not None
        )
        budget = 2.0 if traced else 0.5

        start = time.monotonic()
        sv = shapley.compute_shapley_values(votes, THRESHOLD)
        elapsed = time.monotonic() - start

        assert took == ["exact"], "premise: the exact path is what is being timed"
        assert len(sv) == MAX_EXACT_SHAPLEY
        assert elapsed < budget, (
            f"exact path took {elapsed:.2f}s with 25 ballots per player"
            f" (budget {budget} s, tracer active: {traced})"
        )
```

**P-29c** (`scripts/select_tests.py:439`; still provisional, section 10)

SEARCH:
```
#: scratch walk (A7). Provisional: set from the measurement (S2b section 10).
CAPTURE_TIMEOUT_SECONDS = 3600.0
CAPTURE_MAX_SCRATCH_BYTES = 5_000_000_000
```
REPLACE:
```
#: scratch walk (A7). Provisional: set from the measurement (S2b section 10).
CAPTURE_TIMEOUT_SECONDS = 4500.0
CAPTURE_MAX_SCRATCH_BYTES = 5_000_000_000
```

**P-29d** (`docs/development/nightly-gate.md:81`, D-2's text as applied; the SEARCH is part of the line, matched once)

SEARCH:
```
captures the test map, which takes up to an hour more;
```
REPLACE:
```
captures the test map, which takes up to 75 minutes more;
```

**The hits the limit makes false.** `grep -n -E "3600|an hour|60 min|one hour|60 minutes"` at A11: `scripts/select_tests.py:439` (P-29c) and `:3330` (`MAP_FRESH_FOR` shown in hours); `docs/development/nightly-gate.md:81` (P-29d); in `scripts/_capture_audit.py`, `scripts/testmap_store.py`, `tests/test_ad1391_map_capture.py` and `tests/test_ad1270f_impact_selector.py`, no hit.

**The Builder's checks** (PowerShell, from the worktree's root; `<worktree>` is its absolute path; `<N>` is `tests/test_ad1263_shapley_players_not_ballots.py::TestGameSizeIsThePlayerCount::test_the_exact_path_stays_inside_the_bf850_budget_under_ballot_multiplicity`; each command sets `PYTHONPATH` to the worktree's `src` first (D13); one run at a time, never while a capture runs; delete the `.coverage` file the covered runs leave):
1. Without coverage: `$env:PYTHONPATH = "<worktree>\src"; d:/ProbOS/.venv/Scripts/python.exe -m pytest "<N>" -q -n 0 -p no:randomly -p no:cacheprovider --durations=1 --durations-min=0; Remove-Item Env:PYTHONPATH`: passes.
2. With the capture's flags, five runs one after another: `$env:PYTHONPATH = "<worktree>\src"; d:/ProbOS/.venv/Scripts/python.exe -m pytest "<N>" -q -n 0 -p no:randomly -p no:cacheprovider --cov=src/probos --cov-context=test --cov-report= --durations=1 --durations-min=0; Remove-Item Env:PYTHONPATH`: five of five pass.
3. Row M91 (section 7, "A12"): with the mutant in place, command 1 fails on the budget assertion with `(budget 0.5 s, tracer active: False)` and one run of command 2 fails on it with `(budget 2.0 s, tracer active: True)`; then `git checkout -- src/probos/consensus/shapley.py`, after which `git status --porcelain=v1 -- src/probos/consensus/shapley.py` prints nothing.
4. `$env:PYTHONPATH = "<worktree>\src"; d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1263_shapley_players_not_ballots.py --collect-only -q -n 0 -m process_timing; Remove-Item Env:PYTHONPATH`: `<N>` listed.

### Section 5R7: S2b-F, the frozen constants and the task's limit (A14: P-30a to P-30h)

Applied on M8 (the code at `636d5c80`) in section 3 step 9, in this order, each SEARCH exactly once in its file. Values and arithmetic: section 10.

**P-30a** (`scripts/select_tests.py:431-450`)

SEARCH:
```
#: AD-1391 S2b: workers of pass 1 by the commit charge before the capture
#: (percent of the commit limit): the first bound it is at or below decides;
#: above every bound, or unreadable, the capture is refused. Provisional: set
#: from the quiet-window measurement (S2b section 10).
CAPTURE_WORKERS_BY_CHARGE: tuple[tuple[float, int], ...] = ((51.0, 12), (60.0, 8))
#: AD-1391 S2b: stop rules, judged after each wait of up to
#: ``CAPTURE_POLL_SECONDS`` for a running pass to exit, and inside each
#: scratch walk (A7). Provisional: set from the measurement (S2b section 10).
CAPTURE_TIMEOUT_SECONDS = 4500.0
CAPTURE_MAX_SCRATCH_BYTES = 5_000_000_000
CAPTURE_MAX_COMMIT_PERCENT = 92.0
CAPTURE_POLL_SECONDS = 10.0
#: AD-1391 S2b: a larger map is not stored. Provisional (S2b section 10).
MAP_MAX_BYTES = 1_073_741_824
#: AD-1391 S2b: programs a captured process may start that are not Python, so
#: no child record is expected for them. A program not listed, including an
#: unknown one (``?``), must be matched by exactly one hooked child, or the map
#: does not claim child coverage. Provisional: the measurement's census of
#: spawned programs sets it (S2b section 10).
NON_PYTHON_PROGRAMS: frozenset[str] = frozenset({"git"})
```
REPLACE:
```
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
```

**P-30b** (`scripts/testmap_store.py:67-69`)

SEARCH:
```
#: Stored maps kept (the vouched one always among them). Provisional: set from the
#: quiet-window measurement (S2b section 10).
MAPS_KEPT = 3
```
REPLACE:
```
#: Stored maps kept (the vouched one always among them). Frozen from the
#: measurement (S2b section 10, A14): three maps of the 26,341,910-byte size of
#: record stay under 1 GiB.
MAPS_KEPT = 3
```

**P-30c** (`tests/test_ad1391_map_capture.py:956-961`, test 23's cases; six cases on the frozen table, the old bounds 51.0 and 60.0 kept as cases)

SEARCH:
```
        pytest.param(40, 12, id="low"),
        pytest.param(51.0, 12, id="first-bound"),
        pytest.param(51.01, 8, id="above-first-bound"),
        pytest.param(60.0, 8, id="second-bound"),
        pytest.param(60.01, None, id="above-second-bound"),
        pytest.param(None, None, id="unreadable"),
```
REPLACE:
```
        pytest.param(40, 8, id="low"),
        pytest.param(51.0, 8, id="old-first-bound"),
        pytest.param(58.0, 8, id="the-bound"),
        pytest.param(58.01, None, id="above-the-bound"),
        pytest.param(60.0, None, id="old-second-bound"),
        pytest.param(None, None, id="unreadable"),
```

**P-30d** (`tests/test_ad1391_nightly_launcher.py:41-42`; the capture's limit read from the script, by the file's own `_load` at `:32-38`)

SEARCH:
```
ng = _load("ad1391_nightly_launcher_gate", SCRIPT)
ns = ng.ns
```
REPLACE:
```
ng = _load("ad1391_nightly_launcher_gate", SCRIPT)
ns = ng.ns
selector = _load("ad1391_nightly_launcher_selector", REPO_ROOT / "scripts" / "select_tests.py")
```

**P-30e** (`tests/test_ad1391_nightly_launcher.py:400-406`; 4 h + 1 h 45 min + 4,500 s = 25,200 s = 7 h, under 8 h)

SEARCH:
```
        "-ExecutionTimeLimit (New-TimeSpan -Hours 6)",
        "-LogonType Interactive",
        "-RunLevel Limited",
        f"git -C {PureWindowsPath(str(ng.DEFAULT_REPO))} worktree add --detach {worktree} origin/main",
    ):
        assert setting in text, setting
    assert ng.MAX_WAIT + timedelta(hours=1, minutes=45) < timedelta(hours=6), "the time limit outlasts the longest night, at 3 workers too"
```
REPLACE:
```
        "-ExecutionTimeLimit (New-TimeSpan -Hours 8)",
        "-LogonType Interactive",
        "-RunLevel Limited",
        f"git -C {PureWindowsPath(str(ng.DEFAULT_REPO))} worktree add --detach {worktree} origin/main",
    ):
        assert setting in text, setting
    longest = ng.MAX_WAIT + timedelta(hours=1, minutes=45) + timedelta(seconds=selector.CAPTURE_TIMEOUT_SECONDS)
    assert longest < timedelta(hours=8), "the time limit outlasts the longest night: the wait, a 3-worker gate and the map's capture"
```

**P-30f** (`docs/development/nightly-gate.md:62`; the SEARCH is part of the line, matched once)

SEARCH:
```
-ExecutionTimeLimit (New-TimeSpan -Hours 6)
```
REPLACE:
```
-ExecutionTimeLimit (New-TimeSpan -Hours 8)
```

**P-30g** (`docs/development/nightly-gate.md:71`)

SEARCH:
```
- **`-ExecutionTimeLimit` of 6 hours.** The longest night is 4 hours of waiting plus one gate. A task you start by hand is not held to this limit.
```
REPLACE:
```
- **`-ExecutionTimeLimit` of 8 hours.** The longest night is 4 hours of waiting, one gate (1 h 45 min allowed, at 3 workers) and, after a green gate, the test map's capture (up to 75 minutes): 7 hours. A task you start by hand is not held to this limit.
```

**P-30h** (`docs/development/nightly-gate.md:73`; part of the line, matched once)

SEARCH:
```
still inside the 6-hour limit
```
REPLACE:
```
still inside the 8-hour limit
```

**The Builder's checks** (PowerShell, from the worktree's root; `<worktree>` is its absolute path; one run at a time, never while a capture runs):
1. The focused command with the worktree's `src` first (D13): `$env:PYTHONPATH = "<worktree>\src"; d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1391_map_capture.py tests/test_ad1270f_impact_selector.py tests/test_ad1391_nightly_gate.py tests/test_ad1391_nightly_launcher.py tests/test_ad1391_nightly_status.py tests/test_ad1391_selection_probe.py tests/test_ad1270e1_config_facade.py -q -n 0; Remove-Item Env:PYTHONPATH`: green, no skips, and `tests/test_ad1391_map_capture.py` collects 166.
2. `grep -n -E "Hours 6|6-hour|6 hours" docs/development/nightly-gate.md tests/test_ad1391_nightly_launcher.py` prints nothing; `grep -c -i provisional scripts/select_tests.py scripts/testmap_store.py` prints 0 for each.
3. The rows section 10 names, one mutant at a time, each with the command of check 1 on `tests/test_ad1391_map_capture.py` and the row's named test: each fails under its mutant and passes after it is removed.

## 6. Tests (`tests/test_ad1391_map_capture.py`, new) and the focused command

**Module setup.** Load `scripts/select_tests.py` as `select_tests` (as `tests/test_ad1270f_impact_selector.py:35-41` does), `scripts/_capture_audit.py` as `_capture_audit_under_test`, `scripts/_capture_pytest_plugin.py` as `_capture_plugin_under_test`, `scripts/testmap_store.py` as `_testmap_store_under_test`, `scripts/nightly_gate.py` as `nightly_gate` and `scripts/run_test_gate.py` as `_run_test_gate_under_test`, each by path, under `sys.modules` names of this file's own (`ad1391_s2b_*`) so another test module's registration is not overwritten. Never call `install()` in the pytest process. Every planted capture (26, 27, 40, 42) passes `limits=CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0)` (42: its own limits) and a charge stub (`lambda: 10.0`, 42: its own), and carries `@pytest.mark.timeout(600)`. Tests 24, 26, 27, 40 and 42 carry `@pytest.mark.process_timing(reason=...)` with the literal reasons given at each.

**Fixtures.**
- `hermetic_git` (function): `monkeypatch.setenv("GIT_CONFIG_GLOBAL", <empty file under tmp_path>)`, `monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")`, `monkeypatch.delenv` of every `GIT_*` name in `os.environ` other than those two. Used by every test that runs git. After the fixture body, assert `git config --list --show-origin` in a bare temp directory lists no `file:` origin (the hermetic read-back, per the S1b2 lesson).
- `planted_repo(tmp_path, hermetic_git)`: a git repository (`git init -b main`, commit with `-c user.name=... -c user.email=...`) holding: `conftest.py` that defines a **session** fixture `shared_text` that opens `docs/c.md` and does **not** put `<repo>/src` on `sys.path` (the planted tests import `probos.alpha` only through the capture's `PYTHONPATH`, D13, so test 26 crosses that seam); `src/probos/__init__.py` (empty), `src/probos/alpha.py` (`def value(): return 1`); `docs/a.md`, `docs/b.md`, `docs/c.md`, `docs/d.md`, `docs/e.md` (one line each); `tests/test_a.py` with module-level `open(<repo>/docs/b.md).close()` (collection time), `test_reads` (opens `docs/a.md`, calls `alpha.value()`), `test_uses_shared(shared_text)` (calls `alpha.value()`), and a function fixture whose teardown opens `docs/d.md` used by `test_teardown_reads`; `tests/test_t.py` with `@pytest.mark.process_timing(reason="planted")` `test_timing` (calls `alpha.value()`, opens `docs/e.md`). Paths are built from `Path(__file__).resolve().parents[1]`.

**Tests** (name: what it does, what it asserts; "W" = asserted only on win32, `pytest.mark.skipif(sys.platform != "win32")`)

*The hook's pure functions (in-process, nothing installed)*
1. `test_first_word_reads_a_windows_command_line` (params: `'"C:\\a b\\python.exe" -c pass'` -> `C:\a b\python.exe`; `'git status'` -> `git`; `'  '` -> `""`; `'"unterminated'` -> `unterminated`).
2. `test_program_name_reads_each_spawn_event` (params, ids in brackets: `_winapi.CreateProcess` `("C:\\x\\Python.EXE", "\x02", None)` -> `python` [cp-application]; `(None, '"C:\\venv\\Scripts\\python.exe" -m pytest', None)` -> `?` [cp-command-line] (D15: the command line is never read); `(None, "\x02", None)` -> `?` [cp-garbled]; `subprocess.Popen` `(None, '"C:\\a b\\python.exe" -c pass', None, None)` -> `python` [popen-quoted]; `("C:\\Windows\\System32\\cmd.exe", 'C:\\Windows\\System32\\cmd.exe /c "git status"', None, None)` -> `cmd` [popen-executable]; `(None, ["git", "status"], None, None)` -> `git` [popen-list]; `(None, None, None, None)` -> `?` [popen-empty]; `os.system` -> `cmd`; `os.spawn` `(0, "C:\\g\\git.exe", [], None)` -> `git`; `os.exec` `("/usr/bin/node", [], {})` -> `node`; `os.startfile` with no args -> `?`; a non-path object -> `?`).
3. `test_reader_is_the_test_file_only_in_setup_and_run` (params: `tests/test_a.py::test_x|setup` -> `tests/test_a.py`; `...|run` -> same; `...|teardown` -> `""`; `""` -> `""`; `tests/test_a.py|run` (no `::`) -> `""`; `tests\\test_a.py::C::t[1|2]|run` -> `tests/test_a.py`).
4. `test_relative_path_keeps_repository_data_paths_only` (root `tmp_path`): `docs/a.md` -> `docs/a.md`; `src/x.py` -> None; `pkg/__pycache__/m.txt` -> None; `.git/HEAD` -> None; a path outside (`root.parent / "elsewhere" / "docs" / "a.md"`) -> None [outside]; a sibling whose name extends the root's (`str(root) + "-sibling" + os.sep + "docs" + os.sep + "a.md"`) -> None [sibling-prefix] (A5: this case, not [outside], separates the root-prefix check: [outside] is shorter than `root + os.sep`, so even without the check its slice is empty and reads `None`); an int -> None; `bytes` of `docs/a.md` -> `docs/a.md`; a `Path` -> same; a relative path after `monkeypatch.chdir(tmp_path)` -> resolved. W: `DOCS\\A.md` keeps its own case (`DOCS/A.md`) and `\\?\<root>\docs\a.md` -> `docs/a.md`.
5. `test_the_capture_variables_agree` : the plugin's three names equal the hook's; `select_tests.CAPTURE_PYTEST_OVERRIDES == run_test_gate._PYTEST_CONFIG_OVERRIDES`; `select_tests.GATE_LOCK_NAME == nightly_gate.GATE_LOCK_NAME`; `"subprocess.Popen" not in SPAWN_EVENTS`; `POPEN_EVENT == "subprocess.Popen"`.

*The installed hook (child processes; each child's environment from `select_tests.capture_environment` over `os.environ`, so an outer capture, if any, is chained)*
6. `test_an_installed_hook_records_its_start_opens_and_spawns`: `write_capture_hook(tmp/hook)`; root `tmp/repo` with `docs/a.md`; records `tmp/rec`; pass name `pass-1`; child `[sys.executable, "-c", code]` where `code` sets `PROBOS_CAPTURE_CONTEXT=tests/test_x.py::test_y|run`, opens `docs/a.md` twice, sets the context to `""`, opens `docs/a.md` again, runs `subprocess.run([sys.executable, "-c", "pass"], check=True)` and then `subprocess.run(["git", "--version"], check=True, capture_output=True)`. Asserts: exactly two record files; the child's first record is `start` with `p == "pass-1"`; the grandchild's `start` names the child's token; exactly two `open` records (`r` `tests/test_x.py` and `r` `""`, both `f` `docs/a.md`: the duplicate is not rewritten). `read_audit_records(rec, passes=["pass-1"], tracked=["docs/a.md"], windows=sys.platform == "win32")` gives `data_readers == {"docs/a.md": ("tests/test_x.py",)}`, `data_doubt == ("docs/a.md",)`. W: exactly two `spawn` records, both `e == "_winapi.CreateProcess"`, with `prog` `"python"` and `"git"` in that order (D15: named through the `subprocess.Popen` event; the hard stop of 2026-12-02 read `"\x02"` here), `census["programs"] == {"git": 1, "python": 1}` and `cover_children is True` (`git` is in `NON_PYTHON_PROGRAMS` and needs no child). Off Windows: `cover_children is False`.
7. `test_a_nested_capture_reports_its_root_to_every_outer_records`: base environment = `dict(os.environ)` plus `PROBOS_CAPTURE_OUTER = json.dumps([[str(tmp/outer), "outer-token"]])` (never replace the base's own records variable or token: under a real capture they must stay, so the real capture is told too); inner environment from `capture_environment(base, records=tmp/inner, pass_name="pass-1", ...)`; child `-c "import os; print(os.environ.get('PROBOS_CAPTURE_OUTER', ''))"`. Asserts one file in `tmp/outer` whose only record is `start` with `p == "outer-token"` and the token of the child's file in `tmp/inner` (whose `start` has `p == "pass-1"`); the child printed an empty line (the variable was dropped); when `os.environ` holds a records variable (the test runs under a capture), the inner environment's list ends with that directory and token.
8. `test_the_capture_environment_prepends_the_hook_and_drops_hidden_options`: from a base with `PYTHONPATH=X`, `PYTEST_ADDOPTS=-k a`, `PYTEST_XDIST_WORKER=gw3`, `PYTEST_CURRENT_TEST=t`, `COV_CORE_SOURCE=s`, `PROBOS_CAPTURE_CONTEXT=c` and no capture variables: `PYTHONPATH == os.pathsep.join([hook, str((repo / "src").resolve()), "X"])` (D13: the hook, then the checkout's `src`, then the caller's entries); from the same base without `PYTHONPATH`: `PYTHONPATH == os.pathsep.join([hook, str((repo / "src").resolve())])`; none of the dropped names present; `TOKEN == pass_name`; `ROOT == str(repo.resolve())`; no `PROBOS_CAPTURE_OUTER`. From a base with `RECORDS=R`, `TOKEN=T` and `PROBOS_CAPTURE_OUTER='[["Q","U"]]'`: the list is `[["Q","U"],["R","T"]]`; with `PROBOS_CAPTURE_OUTER='not json'`: `[["R","T"]]`.

*The records analysis (synthetic record files written by the test)*
9. `test_an_open_outside_a_test_is_doubt` (S2a-C2): opens `("", "docs/a.md")` and `("tests/test_b.py", "docs/b.md")` -> doubt `("docs/a.md",)`, readers only `docs/b.md`.
10. `test_an_unreadable_record_voids_the_evidence`: a truncated last line -> `data_readers is None`, `data_doubt == ()`, `cover_children is False`, `census["problem_count"] == 1`.
11. `test_an_error_record_voids_the_evidence`.
12. `test_a_late_start_or_a_foreign_record_voids_the_evidence` (params: a second `start`; a record whose `t` is another token; a first record that is `open`).
13. `test_a_deficit_clears_the_flag` (windows=True): parent spawns `python` twice, one child start.
14. `test_a_surplus_clears_the_flag` (windows=True): parent spawns nothing, one child start names it.
15. `test_non_python_programs_need_no_child` (windows=True): `prog` `git` with no child -> flag true; `prog` `?` with no child -> false.
16. `test_each_pass_needs_exactly_one_root` (params: 0 and 2 roots for `pass-1`) -> false; an unknown parent token -> false.
17. `test_the_flag_needs_windows`: the balanced records of test 15 with `windows=False` -> false.
18. `test_opens_resolve_to_tracked_data_paths` (params): exact; untracked -> ignored (`unresolved_opens`); `.py` tracked -> ignored; `windows=True` `DOCS/A.md` -> `docs/a.md`; `windows=True` with tracked `docs/a.md` and `docs/A.md`, open `DOCS/a.MD` -> both in doubt; `windows=False` `DOCS/A.md` -> ignored.
19. `test_collected_nodes_keep_deselected_only_when_never_run`.
20. `test_the_census_counts_every_record_file`: two files and one empty file -> `record_files == 3`, `empty_record_files == 1`.

*Coverage, commands and the stop rules*
21. `test_contexts_are_read_by_the_recorded_name` (S1c1-F4): write a `coverage.CoverageData` file with `set_context("tests/test_a.py::test_x[1]|run")` and `add_lines({"src\\probos\\alpha.py": [1, 2]})`, plus `set_context("tests/test_a.py::TestK::test_y|setup")` and `add_lines({"src\\probos\\alpha.py": [3]})`, plus a line under context `""` for `src\\probos\\beta.py`, plus `tests\\test_a.py` lines. `contexts_from_coverage` gives `{"tests.test_a.test_x": {"src/probos/alpha.py"}, "tests.test_a.TestK.test_y": {"src/probos/alpha.py"}}` and measured `{"src/probos/alpha.py", "src/probos/beta.py"}`. (A5: the unparametrized `test_y|setup` context is the one that separates the node id from the recorded context name: in `test_x[1]|run` the `[` cut of `context_for_node` already removes the phase suffix, so M25 passed this test on M3.)
22. `test_the_two_pass_commands`: pass 1 (`workers=12`) holds `-m "not process_timing"` as two tokens, `-n 12 --dist=loadfile`, `--cov=src/probos`, `--cov-context=test`, `--cov-report=`, `-p _probos_capture_plugin`, every override after `-o`; pass 2 (`workers=None`) holds `-n 0` and no `--dist`.
23. `test_capture_workers_follow_the_commit_charge` (params since A14, P-30c: 40 -> 8, 51.0 -> 8, 58.0 -> 8, 58.01 -> None, 60.0 -> None, None -> None).
24. `test_a_pass_stops_at_each_limit` (params): a child `-c "import time; time.sleep(120)"` under `CaptureLimits(poll_seconds=0.2, ...)`: timeout 1 s -> reason holds `ran past`; scratch limit 10 bytes with an 11-byte file in scratch -> `scratch directory`; charge stub returning exactly `92.0` -> `commit charge`. Each returns `(None, reason)` in under 30 s, and `charge_peak`/`scratch_peak` hold the sampled values. Marked `process_timing(reason="a stopped pass's process tree must be killed and reaped within 30 s")`.
25. `test_the_capture_refuses_without_a_worker_count`: `capture_map(..., charge=lambda: 75.0)` on `planted_repo` -> `(None, [message])`, message starts with `CAPTURE_REFUSED_PREFIX`; census written with `workers is None`.

*The planted capture (the seam: plugin -> hook -> passes -> map)*
26. `test_a_planted_capture_writes_contexts_readers_and_doubt`: `capture_map(repo_root=planted_repo, targets=["tests"], output=tmp/map.json, census=tmp/census.json, workers=2)`. Asserts: no errors; `load_map` reads `MAP_VERSION` `"2"`; contexts hold `tests.test_a.test_reads`, `tests.test_a.test_uses_shared` and `tests.test_t.test_timing` (pass 2 ran), each -> `src/probos/alpha.py`; `data_readers == {"docs/a.md": ["tests/test_a.py"], "docs/e.md": ["tests/test_t.py"]}`; `data_doubt == ["docs/b.md", "docs/c.md", "docs/d.md"]` (collection, the session fixture, the teardown); census `passes` has two entries with exit 0, `counts.collected == 4`; W: `data_readers_cover_children is True`; off Windows false. (The planted `conftest.py` does not put `src` on `sys.path`, so the contexts above exist only because D13 puts the planted `src` ahead of the venv's editable install and of any caller's `src`.) P-16: `passes[0]["log"] == (tmp/"census-pass-1.log").as_posix()` and `passes[1]["log"] == (tmp/"census-pass-2.log").as_posix()`; both files exist; the pass-1 log holds `b"3 passed"` and the pass-2 log `b"1 passed"`. Marked `process_timing(reason="a planted capture's pytest processes must finish inside its 450 s limit")`.
27. `test_a_red_pass_writes_no_map`: `planted_repo` plus a committed `tests/test_red.py::test_red` (`assert False`), `census=tmp/census.json` -> `(None, [...])` with `instrumented run exited 1 in pass-1`; no file at `output`. P-16: `tmp/census-pass-1.log` holds `b"FAILED tests/test_red.py::test_red"` and `b"1 failed"`; census `passes` has one entry whose `log` is that path; no `census-pass-2.log`. Marked as test 26.
28. `test_the_cli_capture_holds_the_gate_lock`: with the planted repo's gate lock held by a `GateLock` in the test, `select_tests.main(["--capture-map", ...])` run with `repo_root` monkeypatched to the planted repo (`monkeypatch.setattr(select_tests, "_REPO_ROOT", planted_repo)`) returns `EXIT_LOCK_HELD` and writes nothing.

*Rule 3 and the map (synthetic repositories as in `tests/test_ad1270f_impact_selector.py:111-137`)*
29. `test_a_doubted_path_is_unmapped_even_when_a_test_names_it`: `classify_data_path("docs/a.md", index_naming_it_from_a_test, {"docs/a.md": ("tests/test_a.py",)}, doubted=True)` -> `data-unmapped`, detail holds `outside any test's setup or call`.
30. `test_a_path_absent_at_the_map_base_is_never_neutral` (S2a-C3; params: flag on/off, code names it or not): repository with map base B; `docs/new.md` added after B; map with `data_readers={}` -> `select` reasons hold `data-unmapped` with `absent at the map's base`, except with the flag off and code naming the path, where rule 3 returns `data-read-by-code` before it reaches the base check (`scripts/select_tests.py` `classify_data_path`: `:1075` before `:1095` at `d0e13dfd`): fail-broad either way, never neutral; the control `docs/old.md` present at B and changed -> neutral (in `details`), except with the flag off and code naming it: `data-read-by-code` (`:1075`; with the flag on, `:1102-1109` is neutral).
31. `test_load_map_reads_the_doubt_list` (params: absent -> `()` and readers kept; `["docs\\b.md","docs/a.md"]` -> `("docs/a.md","docs/b.md")`; `"docs/a.md"` (not a list) -> `data_readers is None` and flag false; `[1]` -> same).
32. `test_the_map_version_names_the_s2b_capture`: `MAP_VERSION == "2"`; a map stamped `"1"` fires `map-schema` through `validate_map`.
33. `test_the_selector_treats_the_capture_files_as_itself` (params: the four new paths).

*The store, the vouch and the hook (stores under `tmp_path`)*
34. `test_a_fresh_vouched_map_loads_and_each_broken_binding_refuses` (params, each a one-field mutation of a valid published store; each asserts `None` and a message substring): valid at age 0 and at exactly 28 h -> loads; age 28 h + 1 s -> `more than 28 h`; `vouched_at` 1 s in the future -> `after now`; no `current.json` -> `no readable vouch`; `schema_version` 2 -> `schema_version is missing or invalid`; map bytes changed -> `not the vouched one`; receipt bytes changed -> `receipt is not the vouched one`; receipt `pytest_exit_code` 1 -> `not green`; receipt `wrapper_exit_code` `false` -> `not green`; receipt `preflight_only` true -> `preflight-only`; receipt `tree.head` another commit -> `is for commit`; a selected receipt (no `schema_version`, `receipt_kind: "selected"`) -> `not a schema-1`; map whose `base_commit` differs from the vouch -> `is not the vouched commit`.
35. `test_publish_stores_then_vouches_and_keeps_the_newest`: four publishes (clock steps one hour) -> three map files remain, the oldest removed, `current.json` names the newest; a map over `MAP_MAX_BYTES` (monkeypatched to 10) -> `ValueError` and the store unchanged; a map of another commit -> `ValueError`.
36. `test_revouch_renews_only_the_same_commit_and_receipt` (params: same -> new `vouched_at`, same map; other commit -> `ValueError`; other receipt sha -> `ValueError`; no vouch -> `ValueError`).
37. `test_the_capture_hook_refuses_before_capturing` (params; the injected `capture` records calls and must not be called): store `None`; tree `None`; checkout at another commit; red receipt; lock factory raising `RuntimeError` -> each `status == "refused"`; a capture returning `(None, ["capture refused: ..."])` -> `refused`; `(None, ["instrumented run exited 1 ..."])` -> `error`. The outcome is an instance of the injected class (`nightly_status.MapOutcome` loaded as `nightly_gate.ns`).
38. `test_a_captured_map_is_what_the_selector_selects_from` (the chain): a synthetic repository at commit C with a green receipt file for C; `CaptureHook(repo_root=repo, store=tmp/store, outcome=nightly_gate.ns.MapOutcome, lock_factory=<recording context manager>, capture=<writes a valid version-2 map of C with data_readers {}>, clock=fixed)`; `hook.capture(...)` -> `captured` with `path` and `vouched_at`, and the lock was entered before and exited after the capture call; then `load_vouched_map(tmp/store, now=fixed + 1 h)` returns the map, and `select_tests.select(...)` with it on a change to `docs/old.md` (present at C, named by nothing) returns `verdict == "selected"` with the neutral detail. `hook.revouch(commit=C, receipt_sha256=<sha>, vouched_from="r")` -> `revouched` and `load_vouched_map(..., now=fixed + 50 h)` still loads (renewed at `fixed + 30 h` by the clock).
39. `test_default_map_hook_is_the_capture_hook`: `nightly_gate.default_map_hook()` is a `CaptureHook` whose `outcome is nightly_gate.ns.MapOutcome` and `repo_root == <scripts>.parent`; `run_night` with the nightly tests' fake green runner is **not** needed here (the launcher test `tests/test_ad1391_nightly_launcher.py:333-340` runs the default hook on a fake commit and must stay green: the hook refuses at the HEAD check, before any capture).
40. `test_a_capture_without_contexts_writes_no_map`: a planted repository whose only test runs no line under `src/probos`, `workers=1` -> `(None, [message])` with `no test context`, and no file at `output`. Marked as test 26.

*Pass logs (P-16, D14)*
41. `test_a_pass_log_is_kept_whole_or_cut_to_its_head_and_tail` (params): a 100-byte log and a log of exactly `PASS_LOG_KEPT_BYTES` [whole] -> the kept file is byte-equal to the source; `PASS_LOG_KEPT_BYTES + 1000` bytes of numbered lines [long] -> kept == `data[:PASS_LOG_HEAD_BYTES] + b"\n[... 1000 bytes omitted ...]\n" + data[-(PASS_LOG_KEPT_BYTES - PASS_LOG_HEAD_BYTES):]`; the return value is the kept file's posix path and a missing parent directory is created; a missing log [missing] -> `None`, no file written, and stderr names the log.
42. `test_a_stopped_pass_keeps_its_log`: `capture_map` on `planted_repo` with `census=tmp/census.json`, `workers=1`, `limits=CaptureLimits(poll_seconds=0.2)` and a charge stub returning `40.0` on its first call and `95.0` after -> `(None, [msg])`, `msg` starts with `CAPTURE_STOPPED_PREFIX` and holds `commit charge`; `tmp/census-pass-1.log` exists (it may be empty), `passes[0]["log"]` is its path; no map. Marked as test 26.

*Spawn names (P-17, D15)*
43. `test_a_popen_name_is_taken_only_by_its_own_frame` (params; each case runs in a fresh `threading.Thread`, so the thread-local state starts empty; `A`, `A2`, `B` are distinct `object()` sentinels standing for frames; `CP` = `_winapi.CreateProcess`, `P` = `subprocess.Popen`): [same-frame] `spawn_program(P, (None, "git status", None, None), A)` is `None`, then `spawn_program(CP, (None, "\x02", None), A) == "git"`; [other-frame] `P` with `A`, then `CP` with `B` -> `?`, then `CP` with `A` -> `?` (the name was cleared); [application] `CP` `("C:\\x\\python.exe", "\x02", None)` with `B` and nothing pending -> `python`; [overwritten] `P` `git` with `A`, `P` `(None, "python -c pass", None, None)` with `A2`, `CP` with `A2` -> `python`; [other-thread] `P` with `A` in one thread, `CP` with `A` in another -> `?`; [no-caller] `P` with `None`, then `CP` with `None` -> `?`.
44. `test_a_multiprocessing_child_is_named_by_its_application` (W): as test 6 (hook, root, records, environment from `capture_environment`), a child `-c` that, under `if __name__ == "__main__":`, starts and joins `multiprocessing.get_context("spawn").Process(target=os.getpid)` and exits with its exit code. Asserts: the child's one `spawn` record has `e == "_winapi.CreateProcess"` and `prog == "python"` (no `subprocess.Popen` precedes it: named by its application name, `popen_spawn_win32.py:75-77`); the grandchild's `start` names the child's token; `cover_children is True`.
45. `test_os_open_os_system_and_os_spawn_are_recorded` (W): as test 6, a child that, under the context `tests/test_x.py::test_y|run`, runs `os.close(os.open(<root>/docs/b.md, os.O_RDONLY))`, `os.system("exit 0")` and `os.spawnv(os.P_WAIT, shutil.which("git"), ["git", "--version"])`. Asserts: one `open` record `f == "docs/b.md"`, `r == "tests/test_x.py"`; `spawn` records `("os.system", "cmd")` and `("os.spawn", "git")` in that order. These three events' C sources are not in the pinned inputs (section 16, blind spot 11); this test is the evidence for their arguments on this host.

*Round-1 repairs (P-18 to P-19; D16 to D19). Tests 24 and 42 stay as written: since P-18e their `[scratch]` and `[charge]` cases, and test 42, stop at the check before launch (same reasons, same peaks; test 42's log exists and is empty), and 24's `[timeout]` case still stops a running child. Tests 46, 48 and 50 carry `@pytest.mark.process_timing(reason=...)` with the literal reasons given; 50 also `@pytest.mark.timeout(600)`.*
46. `test_a_pass_is_judged_before_launch_and_after_exit` (params): [before-launch] `CaptureLimits(timeout_seconds=0.0, poll_seconds=0.2)`, charge `CALM`, command `[sys.executable, "-c", "pass"]`, and, set immediately before the call, `monkeypatch.setattr(select_tests.subprocess, "Popen", refuse)`, where `refuse(*args, **kwargs)` appends `args` to a list `launched` and raises `AssertionError("a pass was launched after its deadline")` -> `(None, reason)` with `ran past` in `reason`, and `launched == []` (the pass never started). (A5: replaces a marker file the child had to create; on M3 the 0.2 s poll killed a launched child before it wrote the marker in 1 of 6 mutant runs. With the spy no process starts in this case under the contract or any mutant, so the case cannot race. `run_test_gate.py`, loaded inside the call by `_load_sibling`, calls nothing at module level and uses `from __future__ import annotations`, so its `subprocess.Popen[...]` annotations are not evaluated under the spy.) [after-exit] `CaptureLimits(timeout_seconds=60.0, poll_seconds=30.0)`, a charge stub returning `CALM` on its first call and `95.0` on every later one, command `[sys.executable, "-c", "pass"]` -> `(None, reason)` with `commit charge` in `reason`, `watch.charge_peak == 95.0`, and the call returns in under 25 s (the pass ended before the first poll; only the check after its exit saw the charge). `environment=dict(os.environ)`, `log=tmp_path / "pass.log"`, scratch an empty `tmp_path / "scratch"`. Marked `process_timing(reason="a pass's child must start and exit inside one poll interval")`.
47. `test_the_stop_rules_judge_time_and_charge_before_the_scratch_walk` (params, in-process): `monkeypatch.setattr(select_tests, "directory_bytes", walk)` where `walk(path, check=None)` counts its calls and returns `(0, "")` (round 2: the signature of P-21a; the stub's earlier `walk(path) -> 0` fails on P-21b's call); `_Watch(limits=CaptureLimits(max_scratch_bytes=10, max_commit_percent=92.0), scratch=tmp_path, ...)`. [deadline] `deadline=float("-inf")`, charge `CALM` -> reason holds `ran past`, 0 walks; [charge] `deadline=float("inf")`, charge `92.0` -> `commit charge`, 0 walks, `charge_peak == 92.0`; [calm] `deadline=float("inf")`, charge `CALM` -> `""`, 1 walk. (A6, P-26e: the deadlines were `time.monotonic() - 1` and 60 s ahead; a clock gap over 60 s between building the watch and judging it read `ran past` in [charge] and [calm]. The verdict is about the order of the rules, so the clock is held out of it.)
48. `test_a_pass_ends_with_its_whole_tree` (params [exited], [stopped]; both platforms). `tmp_path` holds `holder.py`: it loads `scripts/run_test_gate.py` by path under the `sys.modules` name `ad1391_s2b_holder_gate` (registered before `exec_module`: the module defines dataclasses), enters `GateLock(Path(argv[2]))`, writes `argv[3]` (ready), then sleeps in 0.1 s steps until `argv[4]` (stop) exists or 120 s pass. `root.py`: starts `[sys.executable, holder.py, <scripts>/run_test_gate.py, lock, ready, stop]` with `subprocess.Popen` (stdin, stdout and stderr `DEVNULL`), never waits for it, waits up to 60 s for `ready`, then in [exited] exits 0 and in [stopped] sleeps 120 s. `run_capture_pass([sys.executable, root.py, ...], cwd=tmp_path, environment=dict(os.environ), log=..., watch=...)` with `CaptureLimits(timeout_seconds=60.0, poll_seconds=0.2)` and charge `CALM` [exited] -> `(0, "")`; charge `lambda: 95.0 if ready.exists() else CALM` [stopped] -> `(None, reason)` with `commit charge`. Then, in both: `ready` exists, and `_run_test_gate_under_test.GateLock(lock).__enter__()` succeeds within 10 s of the return (retried every 0.1 s on `RuntimeError`), so the holder, a descendant of the pass that outlived its root in [exited], is dead. `finally`: write `stop` (a holder that survived a broken build exits by itself within 0.1 s; the test kills nothing it did not start) and exit the lock if it was entered. Marked `process_timing(reason="a pass's descendants must be dead within 10 s of its end")`.
49. `test_a_hook_that_cannot_install_ends_its_process` (both platforms): as test 6 (`write_capture_hook`, root `tmp/repo`, records `tmp/rec`, `capture_environment(os.environ, ..., pass_name="pass-1")`), then the environment's `PROBOS_CAPTURE_OUTER` list (`json.loads(env.get(OUTER, "[]"))`) gains `[str(tmp_path / "missing"), "missing-token"]` **at its end** (under a real capture, its own pair comes first and still receives this child's start, so the real capture stays balanced). The child `[sys.executable, "-c", "print('ran')"]` run with `subprocess.run(..., capture_output=True, text=True, timeout=120)` (not `_run_child`, which requires exit 0). Asserts: `returncode == _capture_audit_under_test.INSTALL_FAILED_EXIT`; `"ran"` not in stdout; stderr holds `the audit hook was not installed` and `FileNotFoundError`; `tmp/rec` holds exactly one file, whose records are `start` (`p == "pass-1"`) then `error` (`x` starts with `install: FileNotFoundError`); `read_audit_records(rec, passes=["pass-1"], tracked=[], windows=ON_WINDOWS)` has `data_readers is None`, `data_doubt == ()`, `cover_children is False` and `census["problem_count"] == 1`.
50. `test_a_capture_is_judged_again_after_its_analysis` (params; `planted_repo`; `capture_map(repo_root=planted_repo, targets=["tests"], output=tmp/map.json, census=tmp/census.json, workers=1, limits=CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0), charge=...)`; each -> `(None, [message])`, no file at `output`, the census written with its `audit` key): [charge-after-analysis] `monkeypatch.setattr(select_tests, "read_audit_records", wrapper)`, where `wrapper` calls the original and then sets a flag, and charge `lambda: 95.0 if flag else CALM` -> `message` starts with `CAPTURE_STOPPED_PREFIX` and holds `after the analysis` and `commit charge`; [head-moved] a committed `tests/test_move.py` whose `test_move` runs `subprocess.run(["git", "-c", "user.name=planted", "-c", "user.email=planted@example.invalid", "commit", "--allow-empty", "-q", "-m", "moved"], check=True)` (cwd is the planted root; `hermetic_git`'s variables reach it through the capture's environment), charge `CALM` -> `message` holds `moved during the capture`; [tracked-edited] a committed `tests/test_edit.py` whose `test_edit` writes `"edited\n"` to `<root>/docs/a.md`, charge `CALM` -> `message` holds `changed during the capture` and `docs/a.md`. Marked as test 26.

*Round-2 repairs (P-21 to P-24; D16, D19, D21). New module helpers: `_scratch_tree(root: Path) -> Path` creates `root/a` (1 byte), `root/b` (2), `root/sub/c` (3), `root/sub/d` (4), `root/sub/deeper/e` (5): 15 bytes in 7 directory entries (5 files, 2 directories), and returns `root`; `_swap_on_second_read(monkeypatch, target: Path, replacement: Path) -> Callable[[], int]` keeps `original = pathlib.Path.open` and sets `pathlib.Path.open` (`monkeypatch.setattr`) to a wrapper that, for a mode holding `"r"`, counts the open per `os.path.normcase(os.path.abspath(self))`, and on the second such open of `target` first runs `os.replace(replacement, target)`, then delegates to `original(self, mode, *args, **kwargs)`; it returns a callable giving `target`'s count. Test 51 carries `@pytest.mark.process_timing(reason=...)` and `@pytest.mark.timeout(600)` as test 26.*
51. `test_the_rules_after_the_analysis_are_read_before_the_scratch_is_deleted` (`planted_repo`): `monkeypatch.setattr(select_tests, "read_audit_records", wrapper)`, where `wrapper(*arguments, **keywords)` stores `Path(arguments[0])` (the records directory, inside the scratch) and returns the original's result; charge `lambda: 95.0 if seen and not seen[0].exists() else CALM` (it crosses only once the scratch directory is gone). `capture_map(repo_root=planted_repo, targets=["tests"], output=tmp/map.json, census=tmp/census.json, workers=1, limits=CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0), charge=charge)` -> `(output, [])`, `output` is a file, the census's `charge_peak == CALM` (no rule was read after the deletion). Marked `process_timing(reason="a planted capture's pytest processes must finish inside its 450 s limit")`.
52. `test_a_refused_hook_registration_ends_its_process` (params [refused], [accepted]; both platforms): as test 49's setup (`write_capture_hook`, root `tmp/repo`, records `tmp/rec`, `capture_environment(os.environ, ..., pass_name="pass-1")`, no outer pair added), the child `[sys.executable, "-S", "-c", code]` (`-S`: no `site`, so the generated `sitecustomize` does not run; `PYTHONPATH` still holds the hook directory) with `subprocess.run(..., capture_output=True, text=True, timeout=120)`, where `code` adds a first audit hook that raises `RuntimeError("refused by policy")` on the `sys.addaudithook` event in [refused] and returns `None` in [accepted], then `import <select_tests.CAPTURE_AUDIT_MODULE>`, calls its `install()` and prints `ran`. [refused]: `returncode == INSTALL_FAILED_EXIT`; `"ran"` not in stdout; stderr holds `the audit hook was not installed`; one record file, records `start` (`p == "pass-1"`) then `error` whose `x` starts with `install: RuntimeError` and holds `did not add the hook` (the acknowledgement fired, not the refusal itself: CPython suppressed it, D19); `read_audit_records(rec, passes=["pass-1"], tracked=[], windows=ON_WINDOWS)` has `data_readers is None` and `census["problem_count"] == 1`. [accepted]: `returncode == 0`; stdout holds `ran`; the one record file holds exactly one record, `start`. (Under a real capture the child's `install` still reports to the real capture's records through the chained `PROBOS_CAPTURE_OUTER` before the acknowledgement, so the real capture stays balanced in both cases.)
53. `test_the_scratch_walk_counts_every_file_and_stops_on_its_check` (params, in-process; `monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 2)`; `scratch = _scratch_tree(tmp_path / "scratch")`; `check` counts its calls): [complete] `check` returns `""` -> `directory_bytes(scratch, check) == (15, "")` and 3 calls (7 entries // 2); [stopped] `check` returns `"stop"` -> reason `"stop"`, bytes below 15 and 1 call; [no-check] `directory_bytes(scratch) == (15, "")`; [missing] `directory_bytes(tmp_path / "absent", check) == (0, "")` and 0 calls; [directories] (A6, P-26h) a separate root `tmp_path / "directories"` holding only the empty directories `d1`, `d2`, `d3` -> `(0, "")` and 1 call (the three directory names reach entry 2 only through the check after a directory's subdirectories are counted). **Counts under P-25a** (`os.walk`, top down: root, `sub`, `deeper`): root's one directory name is entry 1, its two files entries 2 (a check, before either file is measured) and 3; `sub`'s one directory name is entry 4 (a check); its two files 5 and 6 (a check); `deeper`'s file 7. So [complete] still makes 3 calls and [stopped] 1, with 0 bytes counted before it.
54. `test_a_limit_crossed_during_the_scratch_walk_is_judged_in_it` (params, in-process; `SCRATCH_WALK_CHECK_ENTRIES` monkeypatched to 2; `_Watch(deadline=float("inf"), limits=CaptureLimits(max_scratch_bytes=1_000_000, max_commit_percent=92.0), scratch=_scratch_tree(tmp_path / "scratch"), charge=stub)` (A6, P-26i: was `time.monotonic() + 60.0`; the reviewer's clock gap `[100, 161]` read `ran past` before the walk), where `stub` counts its calls): [during-walk] `stub` returns `CALM` on its first call and `95.0` after -> `stop_reason()` holds `commit charge`, 2 charge calls (before the walk, then at entry 2), `charge_peak == 95.0`, `scratch_peak < 15`; [calm] `stub` returns `CALM` -> `""`, 4 charge calls (1 + 3), `scratch_peak == 15`.
55. `test_the_vouched_map_is_judged_and_parsed_from_one_read` (params): `published = _Published(tmp_path)`; [map-swapped] `replacement = _write_map(tmp_path / "swap.json", commit=COMMIT, tree=TREE, contexts={"tests.test_a.test_x": ["src/probos/alpha.py"]})`, target `published.map_path`; [receipt-swapped] `replacement = _write_receipt(tmp_path / "swap.json", commit=COMMIT, tree=TREE, pytest_exit_code=1)`, target `published.receipt`. `count = _swap_on_second_read(monkeypatch, target, replacement)`; `select_tests.load_vouched_map(published.store, now=FIXED)` -> errors `[]`, the map's `contexts == {}` (the published map's, not the replacement's), and `count() == 1`. (Before P-22: the map was hashed and then parsed from a second read, the swapped map was loaded under the first map's vouch; the receipt was hashed and then judged from a second read, the store was refused.)
56. `test_a_stored_map_name_is_written_once` (params): `published = _Published(tmp_path)`, `before = _snapshot(published.store)`. [other-bytes] `publish(published.store, map_source=_write_map(tmp_path / "other.json", commit=COMMIT, tree=TREE, contexts={"tests.test_a.test_x": ["src/probos/alpha.py"]}), commit=COMMIT, tree=TREE, receipt=published.receipt, now=FIXED)` -> `ValueError` matching `already holds another map`, and `_snapshot(published.store) == before`. [same-bytes] the same call with `map_source=tmp_path / "source-map.json"` (the bytes already stored) -> returns `(published.map_path, published.vouched_at)` and `_snapshot(published.store) == before`.
57. `test_publish_validates_stores_and_hashes_the_bytes_of_one_read` (params): `receipt = _write_receipt(tmp_path / "receipt.json", commit=COMMIT, tree=TREE)`, `source = _write_map(tmp_path / "source-map.json", commit=COMMIT, tree=TREE)`; [map-source-swapped] target `source`, replacement `_write_map(tmp_path / "swap.json", commit=OTHER_COMMIT, tree=OTHER_TREE)`; [receipt-swapped] target `receipt`, replacement `_write_receipt(tmp_path / "swap.json", commit=COMMIT, tree=TREE, pytest_exit_code=1)`. Read the target's bytes first (`expected = target.read_bytes()`, before the wrapper is set), then `count = _swap_on_second_read(...)`, then `stored, _ = publish(tmp_path / "store", map_source=source, commit=COMMIT, tree=TREE, receipt=receipt, now=FIXED)`. [map-source-swapped]: `stored.read_bytes() == expected` and the vouch's `map_sha256 == sha256(expected)`; [receipt-swapped]: the vouch's `receipt_sha256 == sha256(expected)`. Both: `count() == 1`.
58. `test_a_map_that_is_not_utf8_is_map_missing`: `path.write_bytes(b'{"contexts": {"\xff": []}}')` -> `select_tests.load_map(path)` and `select_tests.parse_map(path.read_bytes(), path)` each return `None` and one message holding `unreadable test map` (before P-22a, `load_map` raised `UnicodeDecodeError`).

*Round-3 repairs (A6: P-25a; round-3 findings 1 to 3; the code is P-26j, the markers P-26a to P-26g). **Markers:** every test that starts a child process under a real time bound carries `@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")`: tests 6 and 7 (`_run_child`, `timeout=120`), 44 and 45 (`_run_hooked`, which calls `_run_child`), 49 and 52 (`subprocess.run(..., timeout=120)`); with tests 24, 26, 27, 40, 42, 46, 48, 50 and 51 already marked, no unmarked test in the file starts a child under a time bound (section 16, item 19). **Clocks held:** tests 47 and 54 judge the order of the rules and the walk's checks, not time, so their deadlines are `float("inf")` (47[deadline]: `float("-inf")`). New helper `_ListingThatFails(listing, fail_at)`: an `os.scandir` listing (context manager and iterator, as `os.walk` uses it: `Lib/os.py:373-377`) whose `fail_at`-th `next` raises `PermissionError("listing became unreadable")`, closing the real listing on exit. Test 61 is W.*
59. `test_a_file_removed_during_the_scratch_walk_is_not_counted` (in-process; `SCRATCH_WALK_CHECK_ENTRIES` monkeypatched to 1): `scratch` holds `a-gone` (123 bytes) and `b-kept` (2); `check` counts its calls, removes `a-gone` (`missing_ok`) and returns `""` -> `directory_bytes(scratch, check) == (2, "")`, 2 calls, `a-gone` absent. The first call comes after the listing named both files and before either is measured. Before P-25a, on Windows, the listing's cached size counted the removed file (125: the reviewer's R3-1 shape).
60. `test_a_directory_whose_listing_fails_is_skipped_as_os_walk_skips_it` (in-process): `scratch = _scratch_tree(...)`; `monkeypatch.setattr(os, "scandir", scandir)`, where `scandir(path=".")` returns the real listing, wrapped in `_ListingThatFails(listing, fail_at=2)` when `os.path.basename(os.fspath(path)) == "sub"`. Premise: `[os.path.basename(root) for root, _, _ in os.walk(scratch)] == ["scratch"]` (the stdlib drops the whole of `sub`). Then `directory_bytes(scratch) == (3, "")` (`a` and `b`). Before P-25a the `PermissionError` escaped (the reviewer's R3-2 shape).
61. `test_a_junction_in_the_scratch_is_not_followed` (W): `scratch = _scratch_tree(...)`; `outside = tmp_path / "outside"` holding `big` (100 bytes); `_winapi.CreateJunction(str(outside), str(scratch / "link"))` (CPython v3.12.13 `Modules/_winapi.c`: `src_path` the target, `dst_path` the new junction; no privilege needed, unlike a file symlink). Premises: `os.path.isjunction(link)` and not `os.path.islink(link)`; `str(link)` is among `os.walk(scratch)`'s roots (the stdlib descends it). Then `directory_bytes(scratch) == (15, "")`. `finally`: `os.rmdir(link)` (removes the junction, not its target); then `outside / "big"` still exists. M4 also gives 15 (P-21a did not follow junctions); this test guards P-25a's pruning (row M87).

*Round-4 repairs (A7: P-27a, P-27g; round-4 findings 1 and 2).* Test 43's helper `_spawn_programs_in_a_new_thread` now joins its thread with no deadline of its own (P-27a): the helper had a 30 s verdict (`join(timeout=30)` then `assert not thread.is_alive()`), which the reviewer's held thread failed at 30.007 s. A hang is left to the repository's `timeout = 180` (`pyproject.toml:190`). Test 43 stays unmarked (section 16, item 20, table B), and a marker would move its six cases into pass 2 (section 9, "Names after the round-4 repairs"). Test 62 carries no marker (section 15, "Absence Verified: A8").
62. `test_a_wide_directory_is_judged_before_os_walk_resumes` (params [stopped], [continued]; in-process, both platforms; `SCRATCH_WALK_CHECK_ENTRIES` monkeypatched to 2,501): `wide = tmp_path / "wide"` holds the empty directories `d0000` to `d2500` (2,501) and no file. `os.scandir` and `os.path.islink` are wrapped (`monkeypatch.setattr`) by counters that record each call whose path is under `wide` (`os.path.normcase` prefix) and delegate to the originals; `os.walk` calls the module's `scandir` (`Lib/os.py:366`) and binds `path.islink` when it starts (`:349`). `check` appends `(listings, link tests)` at each call and returns `"stop"` in [stopped], `""` in [continued]. Both: `seen == [(1, 0)]`: one call, after the one listing of `wide` and before `os.walk` resumes (no link test, no second listing); with no file in the tree and an interval of 2,501, only the count of all 2,501 subdirectory names reaches that call. [stopped]: `directory_bytes(wide, check) == (0, "stop")` and the counters end at `(1, 0)`. [continued]: `(0, "")` and the counters end at `(2_502, 2_501)`: the premise D16's bound states, that once resumed `os.walk` tests each kept subdirectory for a link and lists each with no call between (`Lib/os.py:425-432`). Kills M88, M89 and M90 (section 7).

**Focused command** (Builder after each section and at the end; orchestrator once on the candidate):
`d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_map_capture.py tests/test_ad1270f_impact_selector.py tests/test_ad1391_nightly_gate.py tests/test_ad1391_nightly_launcher.py tests/test_ad1391_nightly_status.py tests/test_ad1391_selection_probe.py tests/test_ad1270e1_config_facade.py -q -n 0`
Report the collected and passed counts and the skipped list (the W rows skip off Windows; on this host none may skip).

## 7. Mutation rows (campaign of record on the tests commit, by the orchestrator's lanes, section 3 step 5; one mutant at a time, focused command on the new file plus the named file; never while a capture runs)

| Row | Mutant | Killed by |
|---|---|---|
| M1 | `READER_PHASES` gains `teardown` | 3[teardown], 26 |
| M2 | `READER_PHASES` loses `setup` | 3[setup] |
| M3 | `relative_path` keeps `.py` | 4 |
| M4 | `relative_path` drops the root prefix check | 4[sibling-prefix] (`'sibling/docs/a.md'`; A5: [outside] passes under this mutant, its slice is empty) |
| M5 | `relative_path` compares without `normcase` | 4 (W) |
| M6 | `program_name` ignores `application_name` | 2 |
| M7 | `first_word` ignores quotes | 1 |
| M8 | `SPAWN_EVENTS` gains `subprocess.Popen` | 5 (literal; since P-17 a `Popen` event writes no record whatever the set holds, so 6 no longer separates it) |
| M9 | `install` does not set `TOKEN_VARIABLE` | 6 |
| M10 | `install` skips the outer starts | 7 |
| M11 | `install` keeps `PROBOS_CAPTURE_OUTER` | 7 |
| M11b | `capture_environment` drops the base's list instead of extending it | 8 |
| M11c | `capture_environment` leaves `<repo_root>/src` off `PYTHONPATH` (P-15b reverted) | 8; 26 (pass 1 red: `probos` resolves through the venv's editable install or a caller's `src`, neither of which has `alpha`) |
| M11d | `<repo_root>/src` after the caller's entries | 8 |
| M12 | hook dedup key drops the reader | 6 |
| M13 | analysis skips unparseable lines silently | 10 |
| M14 | analysis ignores `error` records | 11 |
| M15 | analysis accepts a late `start` | 12 |
| M16 | `surpluses` not checked | 14 |
| M17 | `NON_PYTHON_PROGRAMS` test removed (every spawn expects a child) | 15 |
| M18 | `roots` check removed | 16 |
| M19 | `orphans` check removed | 16 |
| M20 | `windows` not required for the flag | 17 |
| M21 | reader `""` counted as a reader | 9 |
| M22 | casefold resolution removed | 18 |
| M23 | ambiguous casefold takes the first | 18 |
| M24 | `contexts_from_coverage` queries the normalised name | 21 |
| M25 | the phase suffix kept in the context (`context_for_node(context)` for `context_for_node(node)`) | 21 (the `TestK::test_y|setup` context reads `tests.test_a.TestK.test_y|setup`; A5); 26 |
| M26 | `capture_command` drops `-m` | 22 |
| M27 | `capture_workers` uses `<` | 23 |
| M28 | `_Watch` charge rule uses `>` | 24[charge] |
| M29 | pass 2 skipped | 26 |
| M30 | plugin's fixture wrapper does not blank wider scopes | 26 |
| M31 | plugin's teardown hook removed | 26 |
| M32 | `classify_data_path` ignores `doubted` | 29 |
| M33 | `classify_data_path` ignores `at_base` | 30; T-3 and T-4 (their controls read `selected`) |
| M34 | `select` passes `at_base=True` | 30; T-3 and T-4 (same) |
| M35 | `load_map` keeps readers on a malformed `data_doubt` | 31 |
| M36 | `MAP_FRESH_FOR` check uses `>=` | 34[exactly-28h] |
| M37 | `vouch_problems` skips the receipt sha | 34[receipt-changed] |
| M38 | `receipt_problems` accepts `False` as 0 | 34[exit-false] |
| M39 | `load_vouched_map` skips the base binding | 34[base] |
| M40 | `prune` may remove `keep` | 35 |
| M41 | `revouch` skips the receipt sha | 36 |
| M42 | `CaptureHook.capture` skips the HEAD check | 37 |
| M43 | `CaptureHook.capture` takes no lock | 38 |
| M44 | `default_map_hook` passes another outcome class | 39 |
| M45 | the no-context guard removed | 40 |
| M46 | `kept` not applied to pass 1 | 27, 42 |
| M47 | `kept` keeps only green passes (`None` when `_pass_problem` is non-empty) | 27, 42 |
| M48 | the kept name drops the census stem | 26, 27 (exact path) |
| M49 | a long log keeps only its head | 41[long] |
| M50 | the tail is `PASS_LOG_KEPT_BYTES` long | 41[long] |
| M51 | the `except OSError` in `keep_pass_log` removed | 41[missing] |
| M52 | `kept` not applied to pass 2 | 26 |
| M53 | `program_name` reads `_winapi.CreateProcess`'s command line when the application name is absent (the M1 text) | 2[cp-command-line] |
| M54 | `spawn_program` takes a pending name whatever the caller | 43[other-frame] |
| M55 | `_winapi.CreateProcess` does not clear the pending name | 43[other-frame] (the second `CP` reads `git`) |
| M56 | `spawn_program` returns the `subprocess.Popen` name (a `Popen` writes a spawn record) | 43[same-frame] |
| M57 | `_hook` drops `POPEN_EVENT` from its filter | 6 (W: both spawns read `?`) |
| M58 | the pending name kept in a module global instead of `_state` | 43[other-thread] |
| M59 | `program_name` drops the `subprocess.Popen` branch | 2[popen-quoted], 2[popen-list] |
| M60 | `stop_reason` walks the scratch directory before judging the deadline and the charge (P-18d's order reverted) | 47[deadline], 47[charge] (one walk each) |
| M61 | `run_capture_pass` drops the check before launch | 46[before-launch] (the `Popen` spy is called: `AssertionError`, no process started; A5); 46[after-exit] |
| M62 | `run_capture_pass` returns `(code, "")` after the exit without the last check | 46[after-exit] |
| M63 | `run_capture_pass` starts `command` itself (no supervisor, no guard) and calls `end_pass_tree(process, None)` | 48[exited], 48[stopped] |
| M64 | `end_pass_tree` drops `guard.close()` (only a live root is killed) | 48[exited], 48[stopped] |
| M65 | `install` without its `except` (P-19c reverted: the exception escapes to `site`) | 49 (exit 0, `ran` printed, no `error` record) |
| M66 | `install`'s `except` writes the `error` record and returns instead of exiting | 49 (exit 0, `ran` printed) |
| M67 | `checkout_change` skips the HEAD comparison | 50[head-moved] |
| M68 | `checkout_change` skips the `git status` check | 50[tracked-edited] |
| M69 | `capture_map` drops the stop check after the analysis | 50[charge-after-analysis] |
| M70 | `directory_bytes` never calls `check` (A6: both of P-25a's call sites removed; the walk runs to its end) | 53[complete] (0 calls), 53[stopped] (reason `""`), 53[directories] (0 calls) |
| M71 | `stop_reason` walks without a check (`directory_bytes(self.scratch)`) | 54[during-walk] (one charge call, `""`), 54[calm] |
| M72 | `stop_reason` drops the walk's reason (judges only the size) | 54[during-walk] (`""`) |
| M73 | `directory_bytes` does not descend into subdirectories (A6: `directories[:] = []` after the pruning) | 53[complete] (3 bytes, not 15; 1 call) |
| M74 | `directory_bytes` lets a listing error escape (A6: `os.walk(path, followlinks=False, onerror=<a function that raises its argument>)`) | 53[missing] (`FileNotFoundError`), 60 (`PermissionError`) |
| M75 | `capture_map` reads the rules after the analysis outside the scratch context (P-21c reverted) | 51 (stopped `after the analysis`) |
| M76 | `install` skips the acknowledgement check (P-23c reverted) | 52[refused] (exit 0, `ran` printed) |
| M77 | `_hook` does not answer `INSTALLED_EVENT` (P-23b reverted) | 52[accepted] (exit 86); 6 |
| M78 | `load_vouched_map` parses `load_map(map_path)` (a second read; P-22d reverted) | 55[map-swapped] |
| M79 | `vouched_map_bytes` judges the receipt with `receipt_problems(receipt, ...)` (a second read) | 55[receipt-swapped] |
| M80 | `publish` stores `map_source.read_bytes()` read again (P-24c's single read reverted for the map) | 57[map-source-swapped] |
| M81 | `publish` hashes `receipt.read_bytes()` read again (P-24d reverted) | 57[receipt-swapped] |
| M82 | `publish` stores through `_write_atomic` (a stored name overwritten; P-24b's use reverted) | 56[other-bytes] |
| M83 | `_store_new` refuses an existing name whatever its bytes | 56[same-bytes] |
| M84 | `parse_map` catches only `json.JSONDecodeError` | 58 |
| M85 | P-25a reverted: `directory_bytes` is P-21a's text again (the hand-written `os.scandir` walk, the listing's cached sizes) | 60 (`PermissionError` escapes; both platforms); 59 (W: 125, the removed file counted) |
| M86 | `directory_bytes` measures a directory's files before its file loop's checks (`sizes = {name: os.lstat(os.path.join(root, name)).st_size for name in files}` after the subdirectory check, the loop then adds `sizes[name]`) | 59 (125 on both platforms) |
| M87 | `directory_bytes` without the junction pruning (the `directories[:] = [...]` statement removed) | 61 (W: 115, the junction's target counted) |
| M88 | `directory_bytes` without the check after a directory's subdirectories are counted (only the file loop calls `check`) | 53[directories] (0 calls); 62[stopped], 62[continued] (A7: `seen == []`) |
| M89 | `directory_bytes`'s check after a directory's subdirectories moved to the top of the loop body, before `entries += len(directories)` (A7: it then sees a directory's count only after `os.walk` has resumed, its link tests and the next listing first) | 62[stopped], 62[continued] (`seen == [(2, 2501)]`) |
| M90 | that check compares `entries > due` (A7: a count that lands exactly on the multiple is not judged) | 62[stopped], 62[continued] (`seen == []`) |
| M91 | `_exact_shapley` carries each player's ballot list and adds its ballots one by one at every step, the form `_PlayerWeight`'s docstring measured at 3.23 s (`src/probos/consensus/shapley.py:30-32`); exact lines under "A12" below | the BF-850 budget test (section 5R6, `<N>`): fails without coverage (budget 0.5 s) and with `--cov=src/probos --cov-context=test` (budget 2.0 s); passes unmutated in both |

Rows that cannot be killed are a hard stop for the Architect with the mutant and the run.

**Rows and P-15 (2026-12-02 amendment).** The campaign runs on the tests commit, which already holds P-15a and P-15b, so M11c and M11d are rows like the others. If any row was run before P-15 and the new test file's final text, rerun: M11b (test 8 changed), M1, M29, M30 and M31 (test 26's planted repository changed), and M45 if test 40 is built on `planted_repo`.

**Rows and P-16, P-17 (2026-12-02, second amendment).** The campaign runs on the tests commit, which holds P-16 and P-17: M46 to M59 are rows like the others, and the table now has 62 rows (M1 to M59, plus M11b, M11c and M11d). Every row names only literal pins. If any row was run before P-17 and the final test file, rerun M6, M7, M8, M9 and M12 (the hook's naming and filter code and tests 2, 5 and 6 changed) and M1, M29 to M31 (test 26 gained asserts).

**Rows and the round-1 repairs (2026-12-02, third amendment).** The campaign of record runs on the round-1 repair commit: M60 to M69 are rows like the others, and the table has 72 rows (M1 to M69, plus M11b, M11c and M11d). Every row names only literal pins. Two choices of D17 have no row, because no test can observe them: the supervisor's `-I` (with or without it the records balance: a hooked supervisor would be the pass's root and pytest its one child) and the base interpreter (it closes a race between the venv launcher's child and the job's assignment that a test cannot provoke). If any row already ran on `bbb5db30`, rerun M9, M10 and M11 (`install`'s body moved into a `try`), M28 (`stop_reason` reordered; test 24's `[charge]` now stops before launch) and M46, M47 (test 42 now stops before launch).

**Rows and the round-2 repairs (2026-12-02, fourth amendment).** M70 to M84 are rows like the others; the table has 87 rows (M1 to M84, plus M11b, M11c and M11d). Every row names only literal pins. They run on the round-2 repair commit (section 3, "Round-2 repairs"). Two choices have no row, because no test observes them except by timing: the `os.scandir` entry sizes in place of `os.walk` plus `Path.stat` (a speed choice; the bound on a walk's delay is the in-walk check, rows M70 to M72) and the junction test (no test creates a junction or a link: creating one needs privileges on Windows). **Rows of the running campaign (M3) to rerun on the round-2 repair commit**, because a block rewrites their anchor's text or region or their killer: M28 (the charge rule moved into `_Watch._time_or_charge`), M60 (`stop_reason` rewritten; test 47's stub changed), M69 (the after-analysis check moved into the scratch context), M36 and M37 (`load_vouched_map` and `vouch_problems` rewritten; M37's anchor is now in `vouched_map_bytes`), M57 (P-23b re-emits `_hook`'s filter line), M65 and M66 (P-23c re-emits `install`'s `except` line and adds a raise inside the `try`). Every other row of M1 to M69 carries: its anchor and its killer lie in text no round-2 block touches (M35's and M38's lines are unchanged and now sit in `parse_map` and `receipt_bytes_problems`; M39's lines follow P-22d's block; M40 to M43 are in functions no block edits). **Lane-relevant test change:** test 47's `walk` stub takes `(path, check=None)` and returns `(0, "")`; tests 51 to 58 and the helpers `_scratch_tree` and `_swap_on_second_read` are new. **Extensible:** a later test-only amendment for survivors of the running lanes appends its rows here, numbered from M85, without renumbering.

**Rows and the A5 test repairs (2026-12-02, fifth amendment; test-only).** The M3 campaign killed all 72 rows; three named killers did not separate their rows as written. M4: re-attributed to 4[sibling-prefix], the id that failed on M3 (test 4 unchanged; its spec now names both ids). M25: test 21 repaired (a second, unparametrized context `TestK::test_y|setup`). M61: test 46[before-launch] repaired (a `subprocess.Popen` spy in place of the marker file, so the case starts no process and cannot race). No row is added or removed: the table still has 87 rows, the file 58 test functions, and no production block (P-1 to P-24d) changes. **Rows to rerun on the final candidate:** the round-2 list (M28, M36, M37, M57, M60, M65, M66, M69, M70 to M84), plus M4 (its named id changed), M24 and M25 (test 21 changed), M61 and M62 (test 46 changed). Every other M3 row carries.

**Rows and the A6 repairs (2026-12-02, sixth amendment; round-3 repairs).** M70, M73 and M74 are rewritten for P-25a's walk (their mutants were stated on the hand-written `os.scandir` walk, which P-25a removes; M71 and M72 stand as written). M85 to M88 are new, each reverting one P-25a repair: the whole of it (M85), the fresh size read before each file (M86), the junction pruning (M87), the check after a directory's subdirectories (M88). The table has 91 rows (M1 to M88, plus M11b, M11c and M11d). **Corrected:** the round-2 paragraph's "no test creates a junction or a link: creating one needs privileges on Windows" was wrong for junctions: `_winapi.CreateJunction` needs none (test 61; the orchestrator made one on `G:`); it is a file symlink that needs the privilege (Windows error 1314 in the round-3 review). So the pruning has a row (M87); `os.lstat` in place of `os.stat` for a link to a file still has none (Windows error 1314, above). **Rows to rerun on M5** (the round-3 repair commit), one mutant at a time in fresh lanes, with base M5 and the sha256 of the seven files recorded: M60 (killer 47's deadlines changed), M70, M73 and M74 (anchor rewritten; killer 53 changed), M71 and M72 (killer 54's deadline changed), M85 to M88 (new). **Every other row carries.**

**Rows and the A7 repairs (2026-12-02, seventh amendment; round-4 repairs).** M89 and M90 are new; M88 gains test 62 as a second killer. The table has 93 rows (M1 to M90, plus M11b, M11c and M11d). **No row for P-27a** (test 43's helper without its 30 s deadline): restoring the deadline changes a verdict only when the helper's thread runs past 30 s, and a test reading the join's arguments would pin the text, not a behaviour. Its evidence is section 16, item 20, table B, and the reviewer's R4-1 probe (`G:\tmp\s2b-rv4\diff-review-z3oixttx\test_r4_boundaries.py`, `elapsed_seconds: 30.007`, `failed_before_result: true` on M5), which the round-5 reviewer may rerun: with P-27a the held thread is waited for, not failed. **No row for P-27b to P-27f** (comments and docstrings only: the AST comparison cited in D16). **Not a row:** the check moved after the file loop within one iteration. **Rows to rerun on M6** (the round-4 repair commit), one mutant at a time in fresh lanes, with base M6 and the sha256 of the seven files recorded: M88 (killer added), M89 and M90 (new), and M54, M55, M56 and M58 (their killer, test 43, calls the helper P-27a changes). **Every other row carries:** no A7 block changes a statement of `scripts/select_tests.py` (the AST comparison cited in D16), and the test file's A7 blocks are P-27a (the helper, whose one caller is test 43: section 15, "Absence Verified: A8") and P-27g (test 62, added).

**Rows and A12 (2026-12-03, S2b-T round 3).** M91 is new; the table has 94 rows (M1 to M91, plus M11b, M11c and M11d). The Builder runs it on M8 before the commit (section 5R6, check 3), recording the base and the sha256 of `src/probos/consensus/shapley.py` and `tests/test_ad1263_shapley_players_not_ballots.py`; its commands carry the worktree's `src` on `PYTHONPATH`, without which the node imports `D:\ProbOS\src` and the mutant is not under test (D13). The mutant, in `src/probos/consensus/shapley.py` as read at A11 (code M7): line 192 becomes

~~~
        raw_values = _exact_shapley(agent_ids, players, approval_threshold, votes)
~~~

and lines 207-228 (`_exact_shapley`) become

~~~
def _exact_shapley(
    agent_ids: list[str],
    players: dict[str, _PlayerWeight],
    approval_threshold: float,
    votes: list[Vote],
) -> dict[str, float]:
    """Exact Shapley over agents via full permutation enumeration."""
    marginal_sums: dict[str, float] = {aid: 0.0 for aid in agent_ids}
    num_perms = 0
    ballots = {aid: [v for v in votes if v.agent_id == aid] for aid in agent_ids}

    for perm in itertools.permutations(agent_ids):
        num_perms += 1
        approval = 0.0
        total = 0.0
        for aid in perm:
            v_without = _clears_threshold(approval, total, approval_threshold)
            for ballot in ballots[aid]:
                total += ballot.confidence
                if ballot.approved:
                    approval += ballot.confidence
            v_with = _clears_threshold(approval, total, approval_threshold)
            marginal_sums[aid] += float(v_with) - float(v_without)

    return {aid: marginal_sums[aid] / num_perms for aid in agent_ids}
~~~

**Rows to rerun on M8:** M91. A Grep of this section for `CAPTURE_TIMEOUT|timeout_seconds|deadline|3600|ad1263|shapley` finds `deadline` in M60 (the rules' order) and nothing else among M1 to M90.

## 8. The probe's byte check

Rule 3's new keywords default to today's behaviour and `SELECTOR_VERSION` is unchanged, so the probe's output on the pinned window must be **byte-identical** to the S2 gate reading's (comment 7334848330: stdout sha256 `769d55c6509a6b2d56b9c3de2ea2ea7ad3479973d2f9cf113f22ce321bb70348`). Run in the build worktree, read-only:

`d:/ProbOS/.venv/Scripts/python.exe -c "import hashlib,subprocess,sys,time;t=time.perf_counter();p=subprocess.run([sys.executable,'scripts/selection_probe.py','--repo','D:/ProbOS','--tip','53fb5cfd68514e87c90a8b603abb086890e17078','--since','2026-11-10','--expect-ad1270f','79/79'],capture_output=True);sys.stdout.write(p.stdout.decode('ascii'));sys.stdout.write(p.stderr.decode('utf-8','replace'));print('exit',p.returncode,'seconds',round(time.perf_counter()-t,1),'sha256',hashlib.sha256(p.stdout).hexdigest())"`

A different sha256 is a hard stop for the Architect.

## 9. The quiet-window capture measurement (orchestrator; before S2b is frozen)

Required by the design (comment 7269153503, decision 5: at most 60 min and 5 GB; A12 raised the provisional time limit to 75 minutes, section 3, "S2b-T round 3") and the closure list (comment 7293813809, "measurement"). **The orchestrator runs it, not the Builder**, on the tests commit (section 3 step 4: P-15 included, the orchestrator's focused check green), while the Diff Reviewer reads; it is the measurement of record for the reviewed candidate under "Carry to the reviewed candidate" below.

**Preconditions** (each checked and recorded with its value):
1. The tests commit is checked out and the worktree is clean (`git status --porcelain=v1 --untracked-files=no` prints nothing).
2. No other pytest on the host: `Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'pytest' } | Select-Object ProcessId, CommandLine` lists nothing. Until the capture ends, no lane runs a test (the lane briefs' host-etiquette check for a running `select_tests.py --capture-map`) and the Diff Reviewer runs no pytest (section 12); every campaign of the batch waits.
3. The gate lock is free (the command takes it and exits 4 if not).
4. Commit charge at most 60% (the Architect's ruling of 2026-12-02 replaced 51% and 12 workers with 8 workers at most 60%): `(Get-Counter '\Memory\% Committed Bytes In Use').CounterSamples[0].CookedValue`.

**When the host is not quiet:** recheck every 5 minutes for up to 60 minutes. If it never becomes quiet, do not run; post "measurement deferred: <which precondition, its value>" on #1968, continue other work that does not depend on S2b's freeze (P2a's build and review may proceed; the B4a gate may not), and retry at the next quiet window. Never raise the bar above 60% to get a figure.

**The command** (from the candidate's worktree; `<E>` = `D:\ProbOS-worktrees\.gate-evidence\ad-1391-s2b-measure`, outside every worktree so it survives):

`d:/ProbOS/.venv/Scripts/python.exe scripts/select_tests.py --capture-map --capture-workers 8 --output <E>/testmap.json --census <E>/census.json`

The capture puts `<worktree>\src` on `PYTHONPATH` itself, after its hook directory and before the caller's entries (D13); a caller's `PYTHONPATH` naming the same directory is harmless, and none is needed. Record the caller's `PYTHONPATH` (or "unset"). F6's context count above 0 confirms the worktree was measured: `contexts_from_coverage` keeps only files under the checkout.

Beside it, a commit-charge sampler for the record (the command samples too; this one has a finer clock and also covers the minutes before and after): `Get-Counter '\Memory\% Committed Bytes In Use' -SampleInterval 5 -MaxSamples 960 | ForEach-Object { $_.CounterSamples[0] | Select-Object Timestamp, CookedValue } | Export-Csv <E>/charge.csv -NoTypeInformation`, started 1 minute before the command.

**The pass-log holder (the procedure of record; the orchestrator's measurement script).** P-16 keeps each pass's log beside the census on every outcome that returns, but a run stopped by hand (Ctrl+C, `taskkill`) returns nothing and its scratch directory is deleted. So, while the capture runs, the orchestrator's script opens a read handle on each `pass-*.log` as it appears under `Join-Path ([IO.Path]::GetTempPath()) 'probos-testmap-*'` (`FileShare.ReadWrite`, without `FileShare.Delete`), so the capture's `ignore_cleanup_errors` cleanup cannot delete it, and after the command exits copies each to `<E>\live\<scratch directory name>\` (the directory name keeps stale `probos-testmap-*` directories apart) and closes the handles. The scratch directories it kept are then left under TEMP and removed by hand. Rules: it only reads (the handle blocks deletion, never a write: the capture's writer shares read and write); it is not a source of any figure (that is P-16's `<E>/census-pass-N.log` and the census); it is not a pytest, so precondition 2 holds. It cannot move a figure: it opens files that already exist, and the deletion it blocks happens after the census's figures are taken. Record in the #1968 comment that it ran, and which logs it kept.

**Stop rules** (built into the command: section 2, D12): it stops itself at 4500 s, at 400,000,000 bytes in its scratch directory (A14), or at 92% commit charge, kills the pass's process tree and exits 3. The orchestrator also stops it by hand (Ctrl+C, then `taskkill /T /F` on the root if needed) if the sampler shows 95% or the vessel reports trouble. A stopped run is a result, not a retry: record it.

**Figures to record** (from `census.json`, `charge.csv` and the map), in one #1968 comment titled "S2b capture measurement":

| # | Figure | Source |
|---|---|---|
| F1 | wall time: total, pass 1, pass 2 | `seconds_total`, `passes[].seconds` |
| F2 | workers, and exit codes of each pass, or the stop rule | `workers`, `passes[]` |
| F3 | commit charge before (precondition 4 and `charge_before`) and at peak (`charge_peak`, the sampler's max) | census, `charge.csv` |
| F4 | scratch peak bytes | `scratch_peak_bytes` |
| F5 | the map's size in bytes | `map_bytes` |
| F6 | entry counts: contexts, measured files, collected nodes, uncontexted tests, data paths with readers, reader pairs, doubt paths | `counts` |
| F7 | collected nodes against the F7 reference count of the measured commit (command below the table); the newest green full receipt's `collection.totals` and its tree are reported beside them for information only (another tree's total differs by every test added or removed since) | `counts.collected` vs the reference count |
| F8 | coverage overhead: (pass 1 + pass 2 seconds) / the plain run, where the plain run is `elapsed_seconds` of the newest green 12-worker canonical gate manifest without `--serial-process-timing` on a tree within the last two days (name its stem; say that it includes preflight and materialisation) | census, manifest |
| F9 | the audit census: record files, empty files, starts, opens, unresolved and ambiguous opens, spawns, `programs` (every name and count), roots, deficit, surplus and orphan counts, problems | `audit` |
| F10 | `deselected_never_run` (must be 0) | `audit` |
| F11 | `data_readers_cover_children` | `audit.cover_children` |

**The F7 reference count.** In the same quiet window, before the sampler starts (about 2 to 3 minutes; it is a pytest run, so precondition 2 applies to it too), from the measured worktree's root in PowerShell, with `<worktree>` that worktree's absolute path; the `-o` list is `CAPTURE_PYTEST_OVERRIDES` (`scripts/select_tests.py:418-425`) written out:

`$env:PYTHONPATH = "<worktree>\src"; d:/ProbOS/.venv/Scripts/python.exe -m pytest tests -q --collect-only -n 0 -p no:randomly -p no:cacheprovider -o "addopts=" -o "python_files=test_*.py *_test.py" -o "python_classes=Test*" -o "python_functions=test_*" -o "norecursedirs=" -o "junit_family=legacy"; Remove-Item Env:PYTHONPATH`

The reference is the number on its last line (`N tests collected in ...`); a collection error (exit other than 0) is recorded and F7 is then not compared.

**Where the result goes:** the comment on #1968 (figures, the command, the measured commit and its tree, the blob sha of each of the nine carry paths below at that commit, the caller's `PYTHONPATH`, the preconditions with values, and that the run happened before the review's READY, in review round N, with the Diff Reviewer reading in parallel and the reviewer and every lane running no pytest while it ran); the files stay in `<E>`. On READY the orchestrator adds the carry line (below) to the same issue. The Architect drafts the freeze amendment from these (section 10).

**Carry to the reviewed candidate.** The measurement is of the tests commit; the reviewed candidate may differ by review repairs. Run `git diff <measured> <reviewed> -- scripts/select_tests.py scripts/_capture_audit.py scripts/_capture_pytest_plugin.py scripts/testmap_store.py scripts/nightly_gate.py tests/test_ad1391_map_capture.py tests/test_ad1270f_impact_selector.py tests/test_ad1263_shapley_players_not_ballots.py tests/test_ad1246_long_run_promotion.py` and `git diff --name-only <measured> <reviewed>`, and classify every hunk:

| Clause | Changed file | The figures stand when | The measurement is repeated when |
|---|---|---|---|
| (a) | `scripts/_capture_audit.py`, `scripts/_capture_pytest_plugin.py` | the change is to comments or docstrings only | anything else (they run in every captured process) |
| (b) | `scripts/select_tests.py` | the change is on the selector side (`classify_data_path`, `select`, `present_at`, `load_map`, `load_vouched_map`, `--select`) or to comments only; or the change is confined to P-16 (`keep_pass_log`, `PASS_LOG_*`, the `kept` closure and its two wrappings), still runs only after `_capture_pass` returns, writes only beside the census and catches `OSError` without changing the return value or the errors (pre-ruled: F1 per pass is taken inside `_capture_pass` before `kept` runs; F1 total grows by milliseconds of file I/O; F4's samples end before it; no other figure reads a log) | the code of `write_capture_hook`, `capture_environment`, `capture_command`, `capture_workers`, `commit_charge_percent`, `run_capture_pass`, `_Watch`, `terminate_tree`, `_capture_pass`, `_pass_problem`, `capture_map`, `contexts_from_coverage`, `context_for_node`, `read_audit_records` and the functions it calls, `collected_nodes`, a `CAPTURE_*` constant, or the `--capture-map` command-line path changes |
| (c) | `scripts/testmap_store.py`, `scripts/nightly_gate.py` | the change is off the `--capture-map` path | the change is on it (the gate lock taken and released, or anything `capture_map` calls) |
| (d) | the four test files: `tests/test_ad1391_map_capture.py`, `tests/test_ad1270f_impact_selector.py`, and since A10 `tests/test_ad1263_shapley_players_not_ballots.py` and `tests/test_ad1246_long_run_promotion.py` (part of the measured suite) | tests are only added or removed: F6 and F7 are restated by arithmetic from the `--collect-only` difference of the changed files between the two commits, not remeasured; or, ruled in advance (A10), only the text of a `process_timing` mark's `reason=` changes: the passes select with `-m "not process_timing"` and `-m process_timing` (`scripts/select_tests.py:3082`, `:3100`, passed at `:2516-2517`), and pytest 9.0.3's `MarkMatcher.__call__` (`_pytest/mark/__init__.py:245-252` in `d:/ProbOS/.venv`) matches an expression without arguments by the mark's name | a child-process spawn or the environment passed to one, a `process_timing` marker (other than its `reason=` text), or a capture invocation is added or changed |
| (e) | any other path, except prompts and trackers | never | always |

The measured commit holds P-15, P-16 and P-17 (section 3 step 2), so none of them triggers clause (a) or (b) itself; only a later change does. In particular P-17's change to `scripts/_capture_audit.py` (D15), which clause (a) would otherwise make a repeat, lands before the measurement. A hunk the orchestrator cannot classify is a repeat unless the Architect rules on it with the diff in hand. **The carry line** on #1968: the reviewed candidate's sha, `git diff --stat` over the nine paths, the clause of each hunk, and either "figures stand" or "repeated: <link to the new measurement comment>". A repeat follows this section in full, on the reviewed candidate.

**Names after the round-1 repairs (2026-12-02; the procedure above is unchanged).** Clause (b)'s list reads `end_pass_tree` for `terminate_tree` (P-18c replaced it) and also covers `checkout_change` (P-18f); the passes now run under `scripts/_gate_process_supervisor.py` and `run_test_gate._ProcessTreeGuard`, which clause (e) already covers (any change to either file is a repeat). The measurement of record is taken on the round-1 repair commit (section 3, "Round-1 repairs"), so P-18 to P-20 themselves trigger nothing.

**Names after the round-2 repairs (2026-12-02; the procedure above is unchanged).** Clause (b)'s list also covers `directory_bytes`, `SCRATCH_WALK_CHECK_ENTRIES` and `_Watch._time_or_charge` (P-21a, P-21b: they run at every poll and give F3's and F4's samples); `parse_map`, `receipt_bytes_problems` and `vouched_map_bytes` are on the selector side (P-22), and `_store_new` and `publish` are off the `--capture-map` path (clause (c), P-24). P-21 and P-23 would each be a repeat, and P-21 changes samples the freeze reads (F3: the charge is now also read during long walks; F4: the check after the analysis now walks the live scratch directory, and a walk stopped early records a lower bound); no capture had started on M3, so the measurement of record is taken on the round-2 repair commit and these hunks trigger nothing there.

**Names after the round-3 repairs (2026-12-02, A6).** P-25a rewrites `directory_bytes` (clause (b): a repeat), and P-26a to P-26d, P-26f and P-26g add `process_timing` markers (clause (d): a repeat). **What the markers move:** the seven newly marked nodes (tests 6, 7, 44, 45, 49 and 52[refused], 52[accepted]) leave pass 1 (`-m "not process_timing"`) and run in pass 2.

**Names after the round-4 repairs (2026-12-02, A7).** Clause by clause, M5 to M6: P-27b to P-27f change comments and docstrings of `scripts/select_tests.py` only (`CaptureLimits`, `directory_bytes`, `_Watch.stop_reason`, the `CAPTURE_*` and `SCRATCH_WALK_CHECK_ENTRIES` comments; the AST comparison cited in D16). Clause (b) lets "comments only" stand; **ruled here:** a docstring is text-only in the same sense, as clause (a) already says for the other two files, so these hunks are **no repeat**. P-27a changes test 43's helper body (a thread's join), and P-27g adds test 62. **Run 2 was taken on M7** (A10, section 3, "S2b-T"; P-28a and P-28b are clause (d) repeats, and their two nodes leave pass 1 and run in pass 2); the measurement of record is run 3, on M8 ("Names after A12", below). **What A7 moves in the figures:** Test 43's six cases stay in pass 1 (no marker), and test 62's two cases join pass 1 (no marker): the file runs 144 nodes in pass 1 and 22 in pass 2 (M5: 142 and 22; the reviewer's count). F1 pass 1 grows by test 62's run time (2,501 empty directories made and walked twice). F4: test 62's directory trees are under pytest's `tmp_path`, outside the capture's scratch directory (section 15, "Absence Verified: A8"), but its two nodes add collection records inside the scratch: the round-5 review's component figure is 31,458 bytes without test 62 and 31,862 bytes with it (+404 bytes), a component of F4, not F4. F6 and F7: plus 2.

**Names after A12 (2026-12-03, M8).** P-29c changes a `CAPTURE_*` value (clause (b): a repeat); P-29a and P-29b change the BF-850 test's body and its `reason=` text (clause (d): the body change is in neither column, ruled a repeat); P-29d changes `docs/development/nightly-gate.md` (clause (e)). The measurement of record is run 3, on M8, so these hunks trigger nothing there. Which run each frozen figure is taken from is the freeze amendment's (S2b-F, section 10).

**Names after A14 (2026-12-03, S2b-F).** P-30a changes `CAPTURE_WORKERS_BY_CHARGE`, `CAPTURE_MAX_SCRATCH_BYTES`, `MAP_MAX_BYTES` and `NON_PYTHON_PROGRAMS` (clause (b): a repeat by the table). **Ruled here: the figures stand**, because these are the values set from them: run 3b passed `--capture-workers 8`, so the workers table chose nothing; its F1 total (3,628.1 s), F4 (186,124,566 bytes) and F5 (26,341,910 bytes) are under the frozen time, scratch and map limits; `NON_PYTHON_PROGRAMS` is read by the analysis (`scripts/select_tests.py:2730`; section 15, "Absence Verified: A14"), so F9's deficit and surplus counts and F11 are figures under `{"git"}`, while F9's `programs` counts every spawn's name (`:2727-2729`). P-30b (a comment), P-30c (test 23's cases: in-process, unmarked, six as before) and P-30f to P-30h (`docs/development/nightly-gate.md`) are ruled no repeat. P-30d and P-30e change `tests/test_ad1391_nightly_launcher.py`, a clause (e) path, ruled no repeat: they load `scripts/select_tests.py` when the test module is imported and change two assertions; they add no test, marker or process start.

**What each outcome means:**
- **exit 0:** proceed to section 10.
- **exit 3 at the time limit or the scratch limit:** S2b is not frozen. The Architect rules (scope options: fewer measured paths, a weekly instead of nightly capture, or a Captain decision if line 3 of the Done-when cannot be met); nothing is set from a partial run.
- **exit 3 at the charge limit:** one rerun in the same quiet window if at least 80 minutes remain, else at the next window; F3 for both runs is recorded.
- **exit 1, a pass red:** triage by the hard-stop rules as a test failure under coverage (the flake record first, then the failing node's text from `<E>/census-pass-N.log` (P-16), or from `<E>\live\` for a run stopped by hand). A node that fails only under the capture is an S2b finding for the Architect.
- **F11 false:** S2b still freezes (the flag is false-safe). The comment lists the deficit, surplus and orphan counts and every program name; the Architect then decides whether a per-test-file attribution of unhooked children (S2c) is needed, and reports on #1968 that the S2 projection assumed the flag true (it does not reverse the S2 gate reading, and is not a Captain decision unless week one's fall-back rate trips the stop rule).
- **F10 not 0** or F7 unequal: a finding for the Architect before the freeze (the map would leave nodes unaccounted, which fails selection broad: safe, but a defect).

## 10. The freeze amendment (Architect, after the measurement)

A prompt-only commit that changes only the constants below (SEARCH/REPLACE on their lines) and, if the measurement shows it, the overhead sentence of `capture_map`'s docstring and the module docstring (`scripts/select_tests.py:97-99`, `:112-116` at the base: "1.74x on a 466-node subset"). Each value is computed by the rule, and the amendment shows the arithmetic.

**Frozen by A14 (2026-12-03), from measurement run 3b on M8** (#1968 comment 7369686062: 8 workers, exit 0, both passes green; blocks P-30a to P-30h, section 5R7). Which run gives each figure (the Architect's rulings of 2026-12-03): F3 and F4 the largest of runs 1 (M6), 2 (M7) and 3b; F1, F5, F6 and F9 to F11 run 3b only. Run 3a (M8) sets no figure: the capture's 92% rule stopped it at 48% of pass 1, after the commit charge rose from 79.7% to 98.6% in 12 seconds while the capture's own Python memory stayed at 23.3 GB (#1968), so its `charge_peak` (98.82) measures another process, and a stopped run's census never freezes (the ruling of 2026-12-02).

| Constant | Provisional (M8) | Frozen | Arithmetic |
|---|---|---|---|
| `CAPTURE_WORKERS_BY_CHARGE` | `((51.0, 12), (60.0, 8))` | `((58.0, 8),)` | d8, the largest rise of the charge at 8 workers (census or sampler): run 1 29.23, run 2 31.013, run 3b 24.511, so 31.013. 60 + 31.013 = 91.013 is not under 90, so the bound is floor(90 - 31.013) = floor(58.987) = 58.0. The 12-worker tier was not measured and is dropped (the ruling of 2026-12-02). The 3-worker tier that ruling named is dropped too: the uncovered suite takes 75.4 min (4,524 s) at 3 workers (`.github/agents/orchestrator.agent.md:160`), over the 4,500 s limit before coverage is added, so such a capture would hold the gate lock for 75 minutes and be stopped; above 58% the capture now refuses before it starts. The check of the 2026-12-03 ruling (a run of record that starts at 58% or less and peaks at 90% or more) does not apply: run 3b started at 59.987% and peaked at 84.498% |
| `CAPTURE_TIMEOUT_SECONDS` | `4500.0` | `4500.0` (the comment's "Provisional" goes) | F1 total 3,628.1 s (pass 1 3,000.8 s, pass 2 573.1 s, the analysis about 54 s) is at most 3,900 s, so 4,500 s: 871.9 s (24.0%) above F1. The task's limit: 14,400 s of waiting + 6,300 s of gate (the 1 h 45 min `tests/test_ad1391_nightly_launcher.py:406` allows at 3 workers) + 4,500 s = 25,200 s, 7 hours exactly; the smallest whole number of hours above it is 8 (P-30e to P-30h) |
| `CAPTURE_MAX_SCRATCH_BYTES` | `5_000_000_000` | `400_000_000` | F4 = the largest of 187,328,180 (run 1), 184,520,612 (run 2) and 186,124,566 (run 3b) = 187,328,180; min(5e9, 2 x 187,328,180 = 374,656,360) = 374,656,360, rounded up to 100 MB = 400,000,000 |
| `MAP_MAX_BYTES` | `1_073_741_824` | `53_477_376` | 2 x F5 = 2 x 26,341,910 = 52,683,820; / 1,048,576 = 50.24, rounded up to 51 MiB = 53,477,376 |
| `MAPS_KEPT` (`scripts/testmap_store.py`) | `3` | `3` (the comment's "Provisional" goes) | 3 x F5 = 79,025,730, not over 1 GiB (1,073,741,824) |
| `NON_PYTHON_PROGRAMS` | `{"git"}` | `{"attrib", "git", "hostname", "rg", "taskkill"}` | F9's `programs` (run 3b). In: attrib 16, git 31,793, hostname 2, rg 10, taskkill 11. Out: `python` 1,216 and `python-xyz` 1 (the rule's `python*`); `cmd` 173, `powershell` 139, `pwsh` 90 and `node` 22, shells and a script runtime that start whatever they are told, Python included, so each of their spawns must still be matched by a hooked child (D15's safety condition); `definitely-not-a-real-cmd-xyz`, `definitely-not-an-executable`, `definitely-not-an-interpreter` and `missing-mcp-executable` (1 each), paths tests give so that a spawn fails (`tests/test_ad798_container_sandbox.py:104`, `tests/test_ad1247_execution_audit.py:178`, `tests/test_ad1280_mesh_execution_audit.py:183`, `tests/test_ad1014_stdio_mcp_transport.py:229`; `python-xyz` at `tests/test_ad993_isolation.py:110`), which are not programs and do not belong in a production list |
| docstring overhead text | "1.74x on a 466-node subset" | unchanged | F8 was not measured (run 3b) |

**Re-pins.** Test 23 (P-30c): six cases on the frozen table (40, 51.0 and 58.0 -> 8; 58.01, 60.0 and `None` -> `None`). Test 35 has no edit: it pins three stored maps after four publishes (`tests/test_ad1391_map_capture.py:1373-1384`), and `MAPS_KEPT` stays 3. Test 6 has no edit: it pins `{"git": 1, "python": 1}` and the flag true (`:603-604`), and `git` stays in the set. The launcher test (P-30d, P-30e): `-Hours 8` at `:400`; at `:406`, `MAX_WAIT` + 1 h 45 min + `CAPTURE_TIMEOUT_SECONDS`, read from `scripts/select_tests.py`, must be under 8 hours (7 hours at 4,500 s; a limit of 8,100 s or more fails it). Rows to rerun after the amendment: the focused command (section 5R7, check 1); mutation rows M15-M20, M27, M28, M36 and M40; none of section 7's rows names the launcher test (section 15, "Absence Verified: A14"). The probe's byte check (section 8) is not rerun. The delta goes to the Diff Reviewer as S2b-F's round 1.

**F11 (run 3b: `false`; deficit 12, surplus 0, orphan 0, problems 0).** S2b freezes (section 9). **Ruled (A14):** a per-test-file attribution of unhooked children (S2c) is needed before rule 3 can call a data path that code reads neutral on this suite. It is a follow-up slice on #1968, not part of B4a; its contract is drafted after the week of nights, which counts the selections that fall broad on `data-read-by-code`. Reason: the flag is one bit for the whole suite, and the suite holds spawns that start no hooked child: five tests start paths that do not exist (the four names above and `python-xyz`, one spawn each in run 3b), and the shells and `node` stay out of `NON_PYTHON_PROGRAMS`, so each of their spawns that starts no Python counts against its process. The flag under the frozen set was not computed (the record files are deleted with the scratch); the first night's census gives it.

**R-1's figures (A14).** R-1's REPLACE in section 11 now states 8 workers at most 58% and "75 minutes, 400 MB of scratch space or 92% commit charge". The nightly page's "up to 75 minutes more" (`docs/development/nightly-gate.md:81`) states the frozen 4,500 s and has no edit. R-2 names no frozen value.

## 11. Gate and completion

- **Batch B4a = S2b + P2a, one unflagged broad gate** after both are frozen and committed locally: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-b4a --receipt logs/gates/ad-1391-b4a.receipt.json`, at the default 12 workers, after merging `origin/main` into the batch branch. Run `--preflight-only` against the staged candidate first and repair every cheap failure it reports (it also runs the phantom-API precheck on this staged prompt).
- **Scope check** over S2b's commit range (M1, the tests commit, any review-repair commits, step 9's commit and the prompt-only amendment commits between them): `git diff --name-only <C0> <last S2b commit>`, where `<C0>` is the batch's prompts commit (`0e6db67b`), lists exactly `DECISIONS.md`, `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/nightly-gate.md`, `docs/development/open-ads-report.md`, `scripts/_capture_audit.py`, `scripts/_capture_pytest_plugin.py`, `scripts/nightly_gate.py`, `scripts/select_tests.py`, `scripts/testmap_store.py`, `tests/test_ad1246_long_run_promotion.py`, `tests/test_ad1263_shapley_players_not_ballots.py`, `tests/test_ad1270f_impact_selector.py`, `tests/test_ad1391_map_capture.py`, `tests/test_ad1391_nightly_launcher.py` (15 paths; the last from step 9's commit, P-30d and P-30e), plus `prompts/ad-1391-s2b-capture-and-measurement.md` from the amendment commits (16 in all); nothing else. Each non-prompt commit of the range lists only paths of those 15; step 9's commit lists exactly `DECISIONS.md`, `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/nightly-gate.md`, `docs/development/open-ads-report.md`, `scripts/select_tests.py`, `scripts/testmap_store.py`, `tests/test_ad1391_map_capture.py` and `tests/test_ad1391_nightly_launcher.py`; M7 (section 3, "S2b-T") lists exactly `tests/test_ad1246_long_run_promotion.py` and `tests/test_ad1263_shapley_players_not_ballots.py`; M8 (section 3, "S2b-T round 3") lists exactly `docs/development/nightly-gate.md`, `scripts/select_tests.py` and `tests/test_ad1263_shapley_players_not_ballots.py`.
- **Push** one PR for B4a after the green gate. **#1968, when B4a merges:** tick row 2's S2b and row 3's "the map hook in S2b"; record the measurement comment's link; record S2b-R1 to S2b-R4 (section 16) under "Recorded, not repaired", each with its reach and re-check trigger. #1968 stays open (S3b, S5, P2a if not merged, the week).
- **After merge (not a gate condition):** the next scheduled night's record must show `map=captured` (or a `refused`/`error` with a reason the orchestrator reports the same morning). A first-night `error` is triaged as a BF the same day.

## 12. Diff Reviewer: properties to verify

The consumer that must accept this change is the nightly run stage (`scripts/nightly_gate.py:_finish` and `_revouch`) and, after S3b, the selected gate reading `--select`. Verify:
1. No path through `capture_map`, `publish` or `CaptureHook` writes a map or a vouch for a commit other than the checked-out HEAD whose tree is the vouch's tree and whose green schema-1 receipt is the vouch's.
2. Every failure to read, parse or match a record, the receipt or the vouch leads to *less* evidence (no `data_readers`, flag false, `data-unmapped`, `map-missing`), never to a neutral path or a usable map.
3. `data_readers_cover_children` can be true only under the conditions of D5; a process that skipped the hook cannot be balanced out by another process's extra child except through the documented surplus check.
4. Nothing in the pytest process installs an audit hook; no test writes under `%LOCALAPPDATA%`; the launcher test's default hook refuses before capturing.
5. The capture holds the gate lock for its whole run on both paths (CLI and hook) and always releases it, including when the capture raises.
6. Every pass, green, red, stopped or raising, leaves no live process of its tree on Windows: the gate's supervisor is contained (Job object, kill-on-close) before it starts the pass's command, and every return closes the guard (D17; test 48). The stop rules cover both passes under one deadline and are read before each pass starts, at every poll, after each pass exits and after the analysis; the deadline and the charge are judged before the scratch walk and again at each of its checks, so no walk delays them by more than D16's bound (A7): between two checks at most `SCRATCH_WALK_CHECK_ENTRIES` file measurements and at most `SCRATCH_WALK_CHECK_ENTRIES` counted entries plus one directory's subdirectory names, plus the work no check can interrupt (the listing of each directory reached, the prune's junction test on each subdirectory name, `os.walk`'s link test on each kept subdirectory once it resumes, one attempt on each directory that cannot be listed); every statement of that bound in code and contract says no more than section 16, item 20, table A; and the check after the analysis runs before the scratch directory is deleted (D16; tests 24, 46, 47, 50, 51, 53, 54, 62). The walk counts no file removed during it, skips a directory whose listing fails as `os.walk` does, and follows no link or junction (D16, round 3; tests 59 to 61). No test of the file that starts a child under a time bound runs unmarked, and no test's verdict depends on elapsed wall time unless it is marked (section 16, items 19 and 20, table B; since A7 test 43's helper waits without a deadline). POSIX: the supervisor's session handling, the gate's own (a process that leaves its session escapes, as under the gate).
7. The selection probe's output is byte-identical (section 8), and `classify_data_path`'s defaults keep every existing caller's result.
8. Every sentence about coverage.py, pytest-cov, pytest, xdist or CPython in code or comments states only the conclusion this repository depends on, with the pinned citation of section 15 (the replacement rule of the Architect's C2b ruling).
9. Every capture pass imports `probos` from the checkout it measures: `capture_environment`'s `PYTHONPATH` is the hook directory, then `<repo_root>/src`, then the caller's entries, in that order (D13; tests 8 and 26). The planted repository's `conftest.py` does not put `src` on `sys.path` itself, so test 26 fails without it.
10. A spawn's program name comes only from the event's application name (a string), the `subprocess.Popen` event raised by the **same frame object** on the **same thread** just before, or the other events' own path arguments; `_winapi.CreateProcess`'s command-line argument is never read (D15). A `Popen` writes no record, the pending name is cleared by the next `_winapi.CreateProcess` of the thread whether used or not, and nothing else can take it. No path through the naming can put a spawn into `NON_PYTHON_PROGRAMS` that its own caller did not name (tests 2, 6, 43 to 45).
11. P-16: a log is kept on every outcome that returns from `_capture_pass`; a log that cannot be kept changes neither the return value nor the errors (tests 26, 27, 41, 42).
12. (Round-1, property 1 continued.) A map is written only when, after the passes and the analysis, HEAD, its tree and the tracked files are still those the capture started on (D18; test 50). The residue, a change made and undone during the run, is S2b-R4 and needs no repair to pass this property.
13. (Round-1, properties 2 and 3 continued.) A process whose hook cannot be installed never runs its own code: it exits with `INSTALL_FAILED_EXIT`, after an `error` record when its descriptor is open, so no `start` stands for a hook that was not added (D19; test 49); and a registration an earlier audit hook refused without an exception reaching `install` is detected by the hook's missing answer to `INSTALLED_EVENT` and ends the same way (D19, round 2; test 52).
14. (Round-1, corrected in round 2.) The store's single-writer premise is stated where the writers are (`scripts/testmap_store.py` module docstring, D20), with its true worst case: a re-vouch can restore a vouch naming a pruned map, and selection then refuses (fail-broad); a second publish of one stored name is refused. S2b-R3's worst case breaks none of properties 1 to 3.
15. (Round-2.) Each file is read once between its check and its use: `load_vouched_map` parses the map bytes whose digest matched the vouch and judges the receipt bytes it hashed; `publish` stores and hashes the map bytes it validated and hashes the receipt bytes it validated; a stored map's name is written once and never replaced (D21; tests 55 to 58).

**Brief requirement (host etiquette).** The review's first round runs while the quiet-window capture measures the same commit (section 3 step 4). Before running any pytest, the reviewer checks for a running capture (`Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'select_tests.py.*--capture-map' } | Select-Object ProcessId, CommandLine`); while one runs it reads and runs no pytest, and its report names each check it could not run for that reason.

## 13. What this does NOT change

The canonical gate and its receipts (`scripts/run_test_gate.py`); `--select`'s use by any gate (S3b, and only after the AD-1270f promotion); `scripts/nightly_status.py` (its schema, `MAP_STATUSES`, `NOT_BUILT`'s text: S2b-R1); the nightly's verdict rules, CLI, exit codes and launcher; `SELECTOR_VERSION`, `FAIL_BROAD_RULES` and `FIRING_TESTS` (no new rule id); the probe and its tests (S2a-R1-F1 stays carried to the next slice that edits the probe's test file); the hub patterns and S1c2; the body-only narrowing (S1c1-D1: the capture still drops import-time lines; considered, deferred); any standing order or engineering principle (S5); the vessel and its data.

## 14. Acceptance criteria

1. **S2a-C1 (named):** `data_readers_cover_children` is written `true` only when every Python child of every captured process ran the hook, by the D5 count with spawns named by D15; non-Python children are never covered (tests 2, 6, 13-17, 26, 43-45).
2. **S2a-C2 (named):** an open outside any test's setup or call is never dropped: it lands in `data_doubt` and rule 3 returns `data-unmapped` for it (tests 3, 9, 26, 29).
3. **S2a-C3 (named):** a changed data path absent at the map's base is never neutral, flag or no flag (test 30).
4. **S2a-C4 (named, accepted as is):** glob naming keeps `fnmatch` semantics (`*` crosses `/`); it only names more. Nothing here narrows it (`select_tests.py` `PathNames`/`namers` unchanged).
5. **S1c1-F4:** contexts are read by the recorded name (test 21).
6. Two passes under `--cov-context=test`; maps are `MAP_VERSION` `"2"`; the stop rules and the workers rule hold (tests 22-25, 46, 47); each pass's whole tree ends with it (D17; test 48); each pass imports the checkout it runs in (D13; tests 8 and 26); a map is written only for an unmoved, clean checkout and within the limits after the analysis (D16, D18; test 50); a hook that cannot install ends its process (D19; test 49); a limit crossed during the scratch walk is judged within D16's bound (at most `SCRATCH_WALK_CHECK_ENTRIES` file measurements between two checks, plus the listings and metadata reads no check can interrupt; A7) and the check after the analysis runs before the scratch is deleted (D16; tests 51, 53, 54, 62); the walk counts no removed file, skips a directory whose listing fails and follows no junction (D16, round 3; tests 59 to 61); a hook registration refused without an exception ends its process (D19; test 52).
7. Maps are stored at `%LOCALAPPDATA%\ProbOS-gate\maps` behind a vouch bound to a green full receipt; `--select` refuses an unvouched, changed, mismatched or older-than-28-h map (tests 34-38); every file is judged and used from one read, a stored name is written once, and a map that is not UTF-8 is `map-missing` (D21; tests 55-58).
8. `default_map_hook()` returns the capture hook; a green night captures, a re-vouch night renews, and neither ever changes a verdict (tests 37-39 and the nightly suites).
9. The quiet-window measurement is recorded on #1968, its carry line to the reviewed candidate is recorded (section 9), and the freeze amendment sets every constant of section 10 from it before the B4a gate.
10. Section 5's 42 edits applied, each SEARCH once at its turn: 29 in M1 (P-1 to P-14d, N-1 to N-3, G-1 to G-3, D-1, D-2, T-1 to T-4), 11 in the tests milestone (P-15a, P-15b, P-16a to P-16d, P-17a to P-17e), R-1 and R-2 in section 3 step 9. After the tests milestone `scripts/select_tests.py` is `dba51b2ce27f13c21837b82c4a2a1a66477b44e8` and `docs/development/nightly-gate.md` is `f6b8f4b0eb27f2dd1b549f93dca9cdbc56c3ef36` (the orchestrator's oracle), and `scripts/_capture_audit.py` is the oracle's value after P-17e. **Round-1 amendment:** 11 more edits in the round-1 repair commit (P-18a to P-18g, P-19a to P-19c, P-20a), 53 in all; after them `scripts/select_tests.py`, `scripts/_capture_audit.py` and `scripts/testmap_store.py` are the oracle's values on `bbb5db30` plus those blocks. **Round-2 amendment:** 15 more edits in the round-2 repair commit (P-21a to P-21c, P-22a to P-22d, P-23a to P-23d, P-24a to P-24d), 68 in all; after them the three files are the oracle's values on M3 `c96c654b` plus those blocks. **Round-3 amendment (A6):** 12 more edits in the round-3 repair commit (P-25a and P-25b in `scripts/select_tests.py`, P-26a to P-26j in `tests/test_ad1391_map_capture.py`), 80 in all; after them those two files are the oracle's values on M4 `40d7c803` plus those blocks. **Round-4 amendment (A7):** 7 more edits in the round-4 repair commit (P-27a and P-27g in `tests/test_ad1391_map_capture.py`; P-27b to P-27f in `scripts/select_tests.py`, comments and docstrings only), 87 in all; after them those two files are the oracle's values on M5 `fa4ab8cb` plus those blocks, and no statement of `scripts/select_tests.py` differs from M5's (the orchestrator's AST comparison with docstrings removed: equal, 193 top-level statements, with M4 against M5 different as the negative control; repeated by the round-5 review). **S2b-T (A10):** 2 more edits in M7 (P-28a, P-28b), 89 in all; after them `tests/test_ad1263_shapley_players_not_ballots.py` and `tests/test_ad1246_long_run_promotion.py` are the oracle's values on M6 `221b5022` plus those blocks. **S2b-T round 3 (A12):** 4 more edits in M8 (P-29a to P-29d), 93 in all; after them `tests/test_ad1263_shapley_players_not_ballots.py`, `scripts/select_tests.py` and `docs/development/nightly-gate.md` are the oracle's values on M7 `0529455a` plus those blocks. **S2b-F (A14):** 8 more edits in step 9's commit (P-30a to P-30h), before R-1 and R-2, 101 in all; after them `scripts/select_tests.py`, `scripts/testmap_store.py`, `tests/test_ad1391_map_capture.py`, `tests/test_ad1391_nightly_launcher.py` and `docs/development/nightly-gate.md` are the oracle's values on M8 (the code at `636d5c80`) plus those blocks. The new test file has 62 functions (166 collected); focused command green with no skips on this host; mutation campaign of record complete (all 94 rows killed, with any rows a survivor amendment appends); probe byte-identical; `gen_ad_ledger.py --check` exit 0.
11. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-02, base `6b30f771`)

```
grep -n "MAP_VERSION = \|SELECTOR_VERSION = \|^_GRAPH_LOADER_HOSTS\|\"logs/gates/testmap-\*.json\"," scripts/select_tests.py
  184: SELECTOR_VERSION = "ad-1391.2"     188: MAP_VERSION = "1"
  315:     "logs/gates/testmap-*.json",   402: _GRAPH_LOADER_HOSTS: frozenset[str] = ...
grep -n "def classify_data_path\|children_covered: bool = False\|if data_readers is None:" scripts/select_tests.py
  956, 961, 1007
grep -n "data_readers_cover_children: bool = False\|cover_children = (\|data_readers_cover_children=cover_children" scripts/select_tests.py
  1498, 1544, 1565
grep -n "children_covered=test_map.data_readers_cover_children" scripts/select_tests.py      1887
grep -n "def _pytest_base_command\|def _collect_nodes\|def capture_map\|return destination, errors" scripts/select_tests.py
  2096, 2113, 2142, 2269
grep -n "contexts_by_lineno(name)" scripts/select_tests.py                                  2230  (S1c1-F4: normalised name)
grep -n "latest_artifact(_DEFAULT_ARTIFACT_DIR, \"testmap-\*.json\")\|if args.capture_map:\|map_errors = \[\"no test map found" scripts/select_tests.py
  2947, 3085, 3114
grep -n "def _load_gate_timing\|def _sha256_file\|def _utc_now\|def data_paths\|def context_for_node" scripts/select_tests.py
  148, 422, 410, 1031, 511
grep -n "def default_map_hook\|return NoMapHook()\|class NoMapHook\|NoMapHook. until AD-1391 S2" scripts/nightly_gate.py
  166, 168, 156, 15
grep -n "def _map_outcome\|isinstance(outcome, ns.MapOutcome)\|hook.capture(\|hook.revouch(" scripts/nightly_gate.py
  477, 485, 706, 567
grep -n "GATE_LOCK_NAME = \|def gate_lock_path\|def _gate_module" scripts/nightly_gate.py   99, 313, 78
grep -n "MAP_STATUSES\|class MapOutcome\|^NOT_BUILT" scripts/nightly_status.py              43, 97, 106
grep -n "_PYTEST_CONFIG_OVERRIDES = \|DEFAULT_WORKERS = 12\|class GateLock\|def _write_success_receipt" scripts/run_test_gate.py
  92, 114, 239, 2248
grep -n "\"schema_version\": 1,\|\"head\": source_snapshot.head\|\"head_tree\": head_tree" scripts/run_test_gate.py   2273, 2284, 2285
grep -n "def test_capture_map_accepts_a_clean_tree_far_enough_to_run\|def test_capture_map_refuses_a_dirty_tree" tests/test_ad1270f_impact_selector.py   3755, 3741
grep -n "ng.main(\[\"--stage\", \"run\"" tests/test_ad1391_nightly_launcher.py             337  (default hook, fake commit)
grep -n "map=not-built\|probos-test-gate.lock., shared" docs/development/nightly-gate.md   78, 30
grep -c "^- \*Shadow-only.\* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.$" DECISIONS.md   1
grep -n -o "The hub patterns, .wide-reach. ... Contract .prompts/ad-1391-s1c1-module-level-edits.md.\.$" PROGRESS.md   48
grep -n "timeout = 180\|addopts = \"-n 16 --dist=loadfile\"" pyproject.toml                190, 196
uv.lock: coverage 7.13.5 (:694-695), pytest-cov 7.0.0 (:3516-3517), pytest-xdist 3.8.0 (:3542-3543), pytest 9.0.3 (:3487-3488), pluggy 1.6.0 (:2866-2867)
d:/ProbOS/.venv/pyvenv.cfg: version_info = 3.12.13

2026-12-02 amendment (capture environment, D13), at d0e13dfd:
d:/ProbOS/.venv/Lib/site-packages/__editable__.probos-0.1.0.pth      1: D:\ProbOS\src   (one plain path line)
grep -n "def _pytest_subprocess_env\|env\[\"PYTHONPATH\"\] = os.pathsep.join(" scripts/run_test_gate.py   874, 880  (:879-882 site_packages, repo root, src)
grep -n "existing = environment.get(\"PYTHONPATH\"\|def capture_environment\|f\"--cov={_MEASURED_SOURCE_PREFIX" scripts/select_tests.py
  2402, 2369, 2430   (P-15b's SEARCH is :2402-2403; P-15a's is :2379-2383)
grep -n "cwd=repo_root,\|except ValueError:\|no test context" scripts/select_tests.py   2741, 2702, 2917
grep -n "^CAPTURE_PYTEST_OVERRIDES" scripts/select_tests.py   418   (values :419-424, written out in section 9's F7 command)
grep -n "testpaths = \|addopts = " pyproject.toml   182, 196
grep -c "existing = environment.get(\"PYTHONPATH\"\|does not read as an unhooked child" scripts/select_tests.py   2  (one line each: each SEARCH once)
grep -n "def run_capture_pass\|class _Watch\|def commit_charge_percent\|def collected_nodes\|--target" scripts/select_tests.py   (all present; --target defaults to tests, :3840-3843)

2026-12-02 second amendment (P-16 pass logs, P-17 spawn names), at d0e13dfd:
scripts/select_tests.py:2745  log=scratch / f"{name}.log"   (opened :2507; closed when run_capture_pass returns, also after terminate_tree :2523-2526)
scripts/select_tests.py:2850-2852  TemporaryDirectory(prefix="probos-testmap-", ignore_cleanup_errors=True): scratch deleted when the with exits
scripts/select_tests.py:2882-2884, :2897-2899  a red or stopped pass returns before any copy; finish writes only the census (:2800-2810)
scripts/select_tests.py:2527-2529  BaseException: kill the tree and re-raise: no census, logs lost (section 9's holder)
scripts/select_tests.py:2421  capture_command runs -q without -r: pytest's default short summary (fE) lists FAILED/ERROR nodes at the end
scripts/testmap_store.py:227  census=archive_dir / CENSUS_NAME   (:58 CENSUS_NAME = "testmap-census.json"; :233 detail errors[:3])
scripts/nightly_gate.py:437-438  the archive directory is per night
scripts/_capture_audit.py  :35-46 SPAWN_EVENTS; :49-50 READER_PHASES, UNKNOWN_PROGRAM (P-17a); :72-82 program_name head (P-17b); :92-95 its tail (P-17c); :139-141 _hook filter (P-17d); :154-155 spawn branch (P-17e); :55 _state = threading.local()
scripts/select_tests.py:448  NON_PYTHON_PROGRAMS = frozenset({"git"});  :2596-2599 the analysis reads record["prog"]
scripts/select_tests.py:1075, :1095, :1102-1109  classify_data_path: data-read-by-code before the base check (test 30)
pyproject.toml:201  the process_timing marker's definition (a real child process that must start, or work that must finish, inside a wall-clock bound)

Pinned CPython v3.12.13 sources (logs/architect/inputs/c-source-s2b/, the orchestrator's copies at the tag):
Modules/_winapi.c:1238-1244  _winapi_CreateProcess_impl(..., const Py_UNICODE *application_name (:1239), PyObject *command_line (:1240), ..., const Py_UNICODE *current_directory (:1243), ...)
Modules/_winapi.c:1255-1256  PySys_Audit("_winapi.CreateProcess", "uuu", application_name, command_line, current_directory)
Lib/subprocess.py:1462  args = list2cmdline(args); :1465 executable = os.fsdecode(executable); :1525, :1529 shell: executable = comspec, args = '{} /c "{}"'
Lib/subprocess.py:1534  sys.audit("subprocess.Popen", executable, args, cwd, env);  :1538 _winapi.CreateProcess(executable, args, ...)
Lib/multiprocessing/popen_spawn_win32.py:59, :64  python_exe = spawn.get_executable() / sys._base_executable;  :75-77 _winapi.CreateProcess(python_exe, cmd, ...)
Modules/_io/fileio.c:366  PySys_Audit("open", "Osi", nameobj, mode, flags)

Measured on this host (the Builder's probe, 2026-12-02, CPython 3.12.13 MSC v.1944 64 bit):
_winapi.CreateProcess args: [sys.executable, "-c", "pass"] -> (None, '\x02', None); ["git", "--version"] -> (None, '\x02', None);
  shell=True -> ('C:\\WINDOWS\\system32\\cmd.exe', '\x02', None);  subprocess.Popen args[1] -> 'D:\\ProbOS\\.venv\\Scripts\\python.exe -c pass'
```

**Pinned citations (other projects; the conclusion this repository depends on, nothing more):**
- pytest-cov 7.0.0, `src/pytest_cov/plugin.py:294-295` and `:445-447` (installed copy, same lines): with `--cov-context=test` each line's context is `<node id>|setup`, `|run` or `|teardown`.
- pytest-cov 7.0.0, `src/pytest_cov/engine.py:380-390`: the controller combines the workers' data into the configured data file at the end of the run.
- coverage 7.13.5, `coverage/sqldata.py:444-451` and `:1076-1078`: a file is found by its exact recorded name; an unknown name has no contexts.
- pytest 9.0.3, `src/_pytest/fixtures.py:1030-1032`: `FixtureDef.scope` is the scope's name (`"function"` ... `"session"`); `src/_pytest/hookspec.py:293`, `:712`, `:732`, `:751`, `:767`, `:868`: the hooks the plugin implements.
- CPython 3.12.13, `Lib/site.py:564-568`, `:629`: `site` imports `sitecustomize` at start.
- CPython 3.12.13, `Lib/subprocess.py:1534`, `:1538`: on Windows, `Popen` raises `subprocess.Popen` and then calls `_winapi.CreateProcess`; `Lib/multiprocessing/popen_spawn_win32.py:75`: multiprocessing calls `_winapi.CreateProcess` directly.
- CPython tag `v3.12.13` (commit `3bb231a6a5dc02b95658877318bf61501a7209e9`), `Modules/_winapi.c:1255-1256` (the call is inside `_winapi_CreateProcess_impl`, defined at `:1238`; blob `ac3ee113ffda71283c03c440ee237de0042455e1`): the `_winapi.CreateProcess` audit event with `application_name, command_line, current_directory`; `Modules/_io/fileio.c:366` (inside `_io_FileIO___init___impl`, defined at `:229`; blob `bab68077a2144aa6fe7f66100a3f22f923abc8be`): the `open` audit event, raised before the OS open. The orchestrator read both files at the tag on 2026-12-02 and corrected the draft's line numbers (`:1250-1251` and `:365`), so the Diff Reviewer needs only to re-confirm them.
- Windows `GetPerformanceInfo` / `PERFORMANCE_INFORMATION` (psapi): `CommitTotal` and `CommitLimit` in pages ([Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-performance_information)).

## Absence Verified (2026-12-02)

```
CLAIM: no sitecustomize or usercustomize exists in the venv or the base interpreter's Lib
RUN:   Glob **/{sitecustomize,usercustomize}.py in d:/ProbOS/.venv and in
       C:\Users\seang\AppData\Roaming\uv\python\cpython-3.12.13-windows-x86_64-none\Lib
FOUND: none in either
HOLDS: yes -- the capture's generated sitecustomize shadows nothing

CLAIM: nothing in scripts/, tests/ or docs/ has data_doubt, a vouch reader, a map store, or the new module names
RUN:   rg "data_doubt|load_vouched|current\.json|ProbOS-gate.{0,3}maps|_capture_audit|_capture_pytest_plugin|test_map_store" scripts tests docs
FOUND: no match
HOLDS: yes

CLAIM: no test relies on the testmap-* newest-file fallback, --map or _resolve_inputs
RUN:   rg "testmap|_resolve_inputs|\"--map\"|--capture-map" tests
FOUND: no match
HOLDS: yes -- P-14a removes the fallback without a test change

CLAIM: no test asserts that default_map_hook returns NoMapHook; only one test reaches the default hook
RUN:   rg "default_map_hook|NoMapHook|NOT_BUILT" tests ; rg "\bmain\(" tests/test_ad1391_nightly_*.py
FOUND: NoMapHook passed explicitly (launcher :320); RecordingHook passed in every run_night/main call of
       test_ad1391_nightly_gate.py except :660, :670, :738 (usage errors, no night); launcher :337 runs a
       green night on fake COMMIT with the default hook
HOLDS: yes -- the default hook refuses at its HEAD check there; the night stays green

CLAIM: no commit-charge reader exists in scripts/
RUN:   rg "GetPerformanceInfo|GlobalMemoryStatusEx|psutil\.virtual_memory" scripts
FOUND: no match (taskkill /T /F exists at run_test_gate.py:1090 and _gate_process_supervisor.py:19, both private)
HOLDS: yes -- commit_charge_percent and terminate_tree are new; the tree kill mirrors the private helper

CLAIM: SELECTOR_VERSION is pinned literally by one test only, and the probe prints it
RUN:   rg "ad-1391\.2|SELECTOR_VERSION" tests scripts
FOUND: tests/test_ad1270f_impact_selector.py:1141; scripts/selection_probe.py:540 (header)
HOLDS: yes -- not bumping it keeps both

CLAIM: no test outside tests/test_ad1270f_impact_selector.py runs select with a map carrying data_readers,
       and inside it only T-3's and T-4's tests expect neutral or selected for a path absent at the map's base
RUN:   rg "data_readers=|neutral: |absent at the map" tests ; rg "data_readers|classify_data_path|data-unmapped" tests/test_ad1391_selection_probe.py
       ; rg "data_readers|classify_data_path|present_at" scripts --glob !select_tests.py
FOUND: only tests/test_ad1270f_impact_selector.py (:682 :686 :687 :772 :812 :833 :864 :871 :902 :922 :926 :927 :930 :945);
       the probe test asserts reason strings only (:250-275, :445); scripts/selection_probe.py:406 calls classify_data_path without at_base
HOLDS: yes -- :772/:812/:902/:922/:930/:945 change paths in their map's base; :833's path is under tests/ (rule 4 first)

CLAIM (D13): nothing but the venv's editable install puts a probos source directory on a test process's
       sys.path when pytest runs from a checkout without PYTHONPATH
RUN:   Grep "pythonpath" pyproject.toml ; Glob conftest.py at the root and under tests/ ;
       Grep "sys\.path|PYTHONPATH" tests/conftest.py tests/ablation/conftest.py
FOUND: no pythonpath key; conftest.py only at tests/ and tests/ablation/ (none at the root); neither
       touches sys.path or PYTHONPATH
HOLDS: yes -- without P-15 a worktree capture imports D:\ProbOS\src

CLAIM (D13): the working directory (sys.path[0] under python -m) holds no probos package that could
       shadow <repo_root>/src
RUN:   Glob probos/__init__.py at the repository root
FOUND: none (the only probos package is src/probos)
HOLDS: yes -- no import probos refusal is needed

CLAIM (D15): the only callers of _winapi.CreateProcess are subprocess (after its own subprocess.Popen event)
       and multiprocessing (with an application name)
RUN:   Grep "_winapi\.CreateProcess\(|CreateProcess\(" in
       C:\Users\seang\AppData\Roaming\uv\python\cpython-3.12.13-windows-x86_64-none\Lib (*.py);
       Grep "_winapi\.CreateProcess\(|from _winapi import .*CreateProcess" in d:/ProbOS/.venv/Lib/site-packages (*.py);
       Grep "_winapi\.CreateProcess|os\.spawn|os\.startfile|os\.exec[lv]|os\.posix_spawn|os\.system\(" in src, tests, scripts
FOUND: Lib/subprocess.py:1538 and Lib/multiprocessing/popen_spawn_win32.py:75 only; none in site-packages;
       in the repository only the hook's own names (scripts/_capture_audit.py, scripts/select_tests.py:342-348)
       and test text (tests/test_ad1270f_impact_selector.py:525 is a planted file's source; tests/test_bf892_* and
       tests/test_code_validator_security.py hold the calls as strings for scanners)
HOLDS: yes -- every ordinary spawn is named by the Popen pairing or by its application name; `?` remains for an
       unknown direct caller, which expects a Python child (safe)
```

### Verified Against Codebase: round-1 amendment (2026-12-02, at the tests commit `bbb5db30`)

Read with `git show bbb5db30:<path>` (M2 is not checked out in the Architect's worktree; `scripts/testmap_store.py` and `scripts/nightly_gate.py` are unchanged from M1 there: `git diff --stat d0e13dfd bbb5db30` lists neither).

```
scripts/select_tests.py:111-115  module docstring: "--capture-map runs an instrumented / suite out of band and writes only its map" (:113; P-18a)
scripts/select_tests.py:1576-1579  data_readers comment: "S2's audit hook fills it; ``MAP_VERSION`` stays / ``"1"``" (P-18b); MAP_VERSION is "2" at :193 (the orchestrator's reading)
scripts/select_tests.py:2448-2469  def terminate_tree: taskkill /PID <root> /T /F, check=False, result ignored; waits only for the root (P-18c)
scripts/select_tests.py:2471-2500  _Watch; stop_reason walks directory_bytes(self.scratch) (:2486) before the deadline (:2488) and charge (:2495) checks (P-18d)
scripts/select_tests.py:2503-2536  run_capture_pass: return process.wait(timeout=poll) with no check (:2527); terminate_tree only on a stop or an exception (P-18e)
scripts/select_tests.py:2339-2348  directory_bytes: os.walk + stat of every file
scripts/select_tests.py:2221-2240  _load_sibling(name, filename): loads a sibling by path, cached in sys.modules
scripts/select_tests.py:3985  the CLI capture already loads run_test_gate.py via _load_sibling("_select_tests_run_test_gate", ...) for GateLock
scripts/select_tests.py:2785-2806  keep_pass_log ends "return None / return kept.as_posix()" (:2805-2806; P-18f anchor, once)
scripts/select_tests.py:2857-2876  capture_map: head_identity, then status --porcelain=v1 --untracked-files=no, once, at the start
scripts/select_tests.py:2960-2971  contexts_from_coverage and read_audit_records after the last pass, unsupervised
scripts/select_tests.py:2972  figures["audit"] = evidence.census (P-18g anchor, once)
scripts/select_tests.py:510-530  _git(repo_root, *arguments) -> CompletedProcess | None; :274-279 head_identity
scripts/select_tests.py:4006-4007  a CAPTURE_STOPPED_PREFIX error exits EXIT_CAPTURE_STOPPED (3): P-18g's "after the analysis" stop keeps that exit
scripts/select_tests.py:2580-2584  an empty record file is counted as "died before its first write" and accepted (why D19 does not write start last)
scripts/_capture_audit.py:15-16  docstring "``error`` (the hook failed; the capture then has no / open-tracking evidence)." (P-19a)
scripts/_capture_audit.py:49-50  READER_PHASES; UNKNOWN_PROGRAM = "?" (P-19b anchor)
scripts/_capture_audit.py:210-235  install(): start written (:222), outer os.open per pair (:230), sys.addaudithook (:235); no except (P-19c)
scripts/run_test_gate.py:239-300  GateLock: msvcrt.locking / fcntl.flock on byte 0, RuntimeError when held (test 48's liveness probe)
scripts/run_test_gate.py:308-396  _WindowsJob: CreateJobObjectW, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE (0x2000, :311), AssignProcessToJobObject(process._handle)
scripts/run_test_gate.py:398-433  _ProcessTreeGuard(process): job on nt; release() writes "G" and closes stdin; close(): job.close() on nt, else _terminate_posix_process_group(pid)
scripts/run_test_gate.py:997-1067  _run_streaming_command: CREATE_NEW_PROCESS_GROUP on nt, start_new_session else; guard built, then release() (:1055-1057)
scripts/_gate_process_supervisor.py  main: reads one byte from stdin, refuses anything but b"G"; starts the command (stdin DEVNULL; stdout inherited);
       on nt returns the child's exit code; on POSIX kills the child's session when the child exits or on SIGTERM/SIGINT; imports stdlib only
scripts/run_test_gate.py:6-30  imports: no select_tests (no cycle)
scripts/testmap_store.py:9-13  module docstring (P-20a anchor; "renews the vouch ..." line counted once)
scripts/testmap_store.py:213-245  CaptureHook.capture: gate lock entered (:215), publish (:236) inside it
scripts/testmap_store.py:258-273  CaptureHook.revouch: no gate lock (nightly.lock only)
scripts/nightly_gate.py:733-754  _record_under_lock holds nightly.lock (state_root) around run_night; _run_stage
scripts/nightly_gate.py:898  --state-root, default %LOCALAPPDATA%/ProbOS-gate/nightly (a second state root is a second nightly.lock)
grep "publish(|revouch(|CaptureHook(" scripts/ -> testmap_store.py:236, :263 and nightly_gate.py:174, :578 only
tests/test_ad1391_map_capture.py:997-1027  test 24 calls run_capture_pass directly with dict(os.environ); no test names terminate_tree
C:\...\cpython-3.12.13-windows-x86_64-none\Lib\site.py:564-581  execsitecustomize: except Exception -> one stderr line, startup continues
C:\...\cpython-3.12.13-windows-x86_64-none\Lib\multiprocessing\popen_spawn_win32.py:26, :63-64  WINENV; cmd[0] = python_exe = sys._base_executable
d:\ProbOS\.venv\pyvenv.cfg  home = ...\cpython-3.12-windows-x86_64-none (a uv venv: Scripts\python.exe is a launcher, not the interpreter)
```

Not verified in this call: the blobs after P-18 to P-20 (no hashing command; the orchestrator's oracle); that this venv's `Scripts\python.exe` starts the interpreter as a child process (from CPython's venv design, bpo-34977, and the `multiprocessing` code above; the Builder records `sys.executable` and `sys._base_executable` from the venv as a witness). The external sources: [bpo-34977 (venv redirector)](https://www.python.org/pipermail/python-checkins/2018-December/158634.html), [the redirector starts the base python.exe as a child](https://mail.python.org/pipermail/python-list/2020-October/898982.html), [the PID and handle are the redirector's](https://mail-archive.com/python-bugs-list@python.org/msg429825.html).

### Verified Against Codebase: round-2 amendment (2026-12-02, at M3 `c96c654b`)

Read in the Architect's worktree checked out at `c96c654bbc92b9f04e1f9e06eec9e29588853f50` (`git rev-parse HEAD`); every SEARCH of Section 5R2 was copied from these reads.

```
scripts/select_tests.py:486-495  _sha256(bytes) and _sha256_file(path); _sha256_file stays used at :3593
scripts/select_tests.py:1600-1669  load_map: read_text(utf-8) caught only (OSError, json.JSONDecodeError): UnicodeDecodeError escaped (P-22a)
scripts/select_tests.py:2295-2327  commit_charge_percent: one GetPerformanceInfo call (ctypes), None off Windows
scripts/select_tests.py:2340-2350  directory_bytes: os.walk + (Path(root) / name).stat() per file (P-21a)
scripts/select_tests.py:2353-2367  write_capture_hook: sitecustomize imports the hook module and calls install() (no try)
scripts/select_tests.py:441  CAPTURE_POLL_SECONDS = 10.0
scripts/select_tests.py:2482-2503  _Watch.stop_reason: charge, deadline, then directory_bytes(self.scratch) to its end (P-21b)
scripts/select_tests.py:2537-2566  run_capture_pass: checks before launch, per poll and after exit, inside log.open; end_pass_tree in finally
scripts/select_tests.py:2946-3026  capture_map: the TemporaryDirectory context ends after read_audit_records (:3021-3026)
scripts/select_tests.py:3027-3036  figures["audit"], late = watch.stop_reason(), checkout_change: after the context (P-21c)
scripts/select_tests.py:3092-3114  receipt_problems: one read_text, then the checks (P-22b)
scripts/select_tests.py:3157-3176  vouch_problems: _sha256_file(map), _sha256_file(receipt), then receipt_problems (a second read) (P-22c)
scripts/select_tests.py:3188-3206  load_vouched_map: vouch_problems, then load_map(map_path) (a second read) (P-22d)
scripts/select_tests.py:4049-4071  CLI capture: GateLock entered, capture_map, GateLock.__exit__ in finally, then prints only
scripts/_capture_audit.py:16-18  docstring "A process whose / hook cannot be installed does not run on" (P-23d)
scripts/_capture_audit.py:53-55  INSTALL_FAILED_EXIT = 86 (P-23a)
scripts/_capture_audit.py:181-183  _hook's filter returns early for other events (P-23b)
scripts/_capture_audit.py:222-259  install: start (:228), outer starts (:233-240), sys.addaudithook(_hook) (:241), except Exception -> error record, os._exit(86)
scripts/testmap_store.py:14-20  docstring "names a map still stored" (P-24a)
scripts/testmap_store.py:82-91  _write_atomic: temporary + os.replace (overwrites)
scripts/testmap_store.py:122-137  publish: stat size; load_map (read 1); receipt_problems (read 1); map_source.read_bytes() (read 2); _write_atomic (P-24c)
scripts/testmap_store.py:148  "receipt_sha256": _sha256_bytes(receipt.read_bytes()) (read 2) (P-24d)
scripts/testmap_store.py:166-178  revouch: read_vouch once, vouch_problems, writes {**vouch, vouched_at}
scripts/testmap_store.py:221-254  CaptureHook.capture: gate lock and scratch in an ExitStack; publish inside; load_map(stored) after it (summary only)
scripts/nightly_gate.py:569-579  revouch path: the archived receipt's sha checked, then hook.revouch with that sha
scripts/run_test_gate.py:368, :380, :385  _WindowsJob raises OSError on each failed Win32 call
pyproject.toml:9  requires-python = ">=3.12" (DirEntry.is_junction exists from 3.12)
tests/test_ad1391_map_capture.py:384-411  _Published (publish at FIXED; source tmp_path/"source-map.json"), _snapshot
tests/test_ad1391_map_capture.py:1353-1417  test 35: MAP_MAX_BYTES patched on _testmap_store_under_test.selector, "over 10"; "not the night's commit"
tests/test_ad1391_map_capture.py:1953-1991  test 47: walk(path) -> 0 monkeypatched over directory_bytes
tests/test_ad1391_map_capture.py:2079-2120  test 49 (the setup test 52 reuses)
tests/test_ad1391_map_capture.py:2146-2195  test 50: [charge-after-analysis] flag set by a read_audit_records wrapper
```

External: [Python 3.12 `sys.addaudithook`](https://docs.python.org/3.12/library/sys.html#sys.addaudithook) ("the new hook will not be added and the exception suppressed. As a result, callers cannot assume that their hook has been added unless they control all existing hooks"); [CPython v3.12.13 `Python/sysmodule.c`](https://raw.githubusercontent.com/python/cpython/v3.12.13/Python/sysmodule.c), `sys_addaudithook_impl`: `_PyErr_ExceptionMatches(tstate, PyExc_Exception)` then "We do not report errors derived from Exception", `_PyErr_Clear`, `Py_RETURN_NONE` (quoted by phrase; no line number: the fetch gave none); [Python 3.12 `os.scandir`](https://docs.python.org/3.12/library/os.html#os.scandir) for `DirEntry.stat()`'s Windows behaviour. The orchestrator's measurements on M3 (`probe-addaudithook-refusal.py`, `probe-walk-cost.py`, the reviewer's `test_review_boundaries.py` and `probe_consumer_bindings.py`) are cited as reported in the request, not rerun here.

Not verified in this call: the blobs after P-21 to P-24 (the orchestrator's oracle); any test (none was run); pytest's handling of a `-p` plugin that cannot be imported (sweep (iii), stated from pytest's design, not executed).

### Absence Verified: round-2 amendment (2026-12-02, at M3)

```
CLAIM: directory_bytes has one caller
RUN:   Grep "directory_bytes" scripts/select_tests.py; Grep over tests/test_ad1{270,391}*.py
FOUND: select_tests.py:2340 (def), :2496 (stop_reason); tests: test_ad1391_map_capture.py:1976 (test 47's monkeypatch) only
HOLDS: yes

CLAIM: no test calls vouch_problems or receipt_problems, or scans these functions' source
RUN:   Grep "vouch_problems|receipt_problems|directory_bytes|load_map\(|_write_atomic|stop_reason|getsource" tests/ glob test_ad1{270,391}*.py
FOUND: load_map at test_ad1270f_impact_selector.py:1220, :1246 and test_ad1391_map_capture.py:1059, :1213 (UTF-8 files); :227 (a docstring); :1976, :1984 (test 47)
HOLDS: yes. (A first run with the malformed glob test_ad1*{1270,1391}*.py matched no file and was discarded.)

CLAIM: the capture's environment sets no TMP or TEMP (the tests' temporary files are not in the scratch)
RUN:   Grep "directory_bytes|class CaptureLimits|poll_seconds: float|TEMP|TMP" scripts/select_tests.py
FOUND: :2250, :2256, :2340, :2496 only; no TEMP or TMP
HOLDS: yes

CLAIM: install is the only audit-hook registration, and nothing under scripts/ already uses os.scandir's junction test
RUN:   Grep "addaudithook|sys\.audit\(|is_junction|os\.scandir" scripts/
FOUND: _capture_audit.py:241 (the one registration); claude_architect.py:499 (Path.is_junction), tts_audio_inventory.py:234 (os.scandir); no sys.audit
HOLDS: yes

CLAIM: the store's readers and writers are these and no other
RUN:   Grep "GateLock|capture_map\(|EXIT_CAPTURE_STOPPED|load_map\(|load_vouched_map\(|receipt_problems\(|vouch_problems\(" scripts/
FOUND: testmap_store.py:125, :130, :173, :215, :254; select_tests.py:3175, :3192, :3204, :4058, :4092, :4098 (and the GateLock users in nightly_gate.py and run_test_gate.py)
HOLDS: yes
```

### Verified Against Codebase: round-3 amendment (2026-12-02, at M4 `40d7c803`)

Read in the Architect's worktree at `40d7c80324dc3bc629e98f86c6940a12233ae937` (detached, clean, per the orchestrator's request); every SEARCH of Section 5R3 was copied from these reads.

```
scripts/select_tests.py:2353-2357  SCRATCH_WALK_CHECK_ENTRIES = 1_000
scripts/select_tests.py:2360-2394  directory_bytes: P-21a's hand-written os.scandir walk, entry.stat(follow_symlinks=False), `for entry in listing` outside any try (P-25a)
scripts/select_tests.py:2516-2524  _Watch fields: deadline: float, limits, scratch, charge, charge_peak, scratch_peak
scripts/select_tests.py:2532  `if time.monotonic() >= self.deadline:` (a float("inf") deadline is never reached; float("-inf") always)
scripts/select_tests.py:2541-2560  stop_reason: comment :2542-2547 (P-25b), directory_bytes(self.scratch, self._time_or_charge) at :2551
scripts/select_tests.py:2626-2637  collected_nodes: records.glob + read_text, no except
scripts/select_tests.py:2660-2666  read_audit_records: records.glob("*.jsonl"); (OSError, UnicodeDecodeError) -> problem
scripts/select_tests.py:2741-2765  void = bool(problems); data_readers None only when void
scripts/select_tests.py:2872-2893  keep_pass_log: seek(0, SEEK_END) on the open handle, except OSError -> None
scripts/select_tests.py:3054-3063  _, marked = collected_nodes(records); marked_files = sorted(file of each marked node); pass 2 targets them with -m process_timing
scripts/select_tests.py:3126  figures["map_bytes"] = destination.stat().st_size
scripts/testmap_store.py:99-123  _store_new: open("xb"); FileExistsError -> read_bytes and compare
scripts/testmap_store.py:131-142  prune: store.iterdir(), is_file(), unlink(missing_ok=True); no except
scripts/testmap_store.py:156-191  publish: one read each; _write_vouch at :177; prune at :191 (after the vouch)
scripts/_capture_audit.py:182-184  _write: os.write(_fd, ...); :215-219 an exception writes an error record or propagates
scripts/run_test_gate.py:1250  "scripts._gate_pytest_plugin" (the gate loads the plugin that reads process_timing)
pyproject.toml:196  addopts = "-n 16 --dist=loadfile" (no -m, no gate plugin)
pyproject.toml:201  the process_timing marker's definition ("a real child process that must start ... inside a wall-clock bound")
tests/test_ad1391_map_capture.py:30-31  ON_WINDOWS; WINDOWS_ONLY = pytest.mark.skipif(not ON_WINDOWS, ...)
tests/test_ad1391_map_capture.py:20, :24  Callable, Sequence; Any (used by _ListingThatFails)
tests/test_ad1391_map_capture.py:156-163, :172-176  hermetic_git and _git: subprocess.run without a timeout
tests/test_ad1391_map_capture.py:335-347  _run_child: subprocess.run(..., timeout=120) at :344
tests/test_ad1391_map_capture.py:550-552, :608-610  tests 6 and 7 (no marker); _run_child calls :575, :621
tests/test_ad1391_map_capture.py:1809-1827  _run_hooked: _run_child at :1826
tests/test_ad1391_map_capture.py:1830-1832, :1857-1859  tests 44 and 45 (@WINDOWS_ONLY, no marker)
tests/test_ad1391_map_capture.py:1968-2007  test 47: deadline=time.monotonic() + (-1.0 if expired else 60.0) at :1994
tests/test_ad1391_map_capture.py:2095-2097, :2120  test 49 (no marker), timeout=120
tests/test_ad1391_map_capture.py:2214-2221  _scratch_tree: 15 bytes, 7 entries
tests/test_ad1391_map_capture.py:2278-2280, :2306  test 52 (parametrize, no marker), timeout=120
tests/test_ad1391_map_capture.py:2329-2361  test 53 (four cases; SCRATCH_WALK_CHECK_ENTRIES 2; 3 calls, 1 call)
tests/test_ad1391_map_capture.py:2364-2397  test 54: deadline=time.monotonic() + 60.0 at :2382; 2 and 4 charge calls
tests/test_ad1391_map_capture.py:2493-2500  test 58, the file's last test
CPython 3.12.13 (d:/ProbOS/.venv/pyvenv.cfg home = uv cpython-3.12-windows-x86_64-none) Lib/os.py:346  sys.audit("os.walk", ...); :365-370 scandir(top) OSError -> skip; :372-384 next() OSError -> cont = True, the directory skipped; :373 `with scandir_it:`; :425-432 top-down descent unless islink(new_path)
CPython 3.12.13 Lib/ntpath.py:284, :292  isjunction (both branches defined)
```

External: [CPython v3.12.13 `Modules/_winapi.c`](https://raw.githubusercontent.com/python/cpython/v3.12.13/Modules/_winapi.c), `_winapi.CreateJunction(src_path, dst_path, /)`: `src_path` is the target (its full path becomes the substitute name), `dst_path` the new junction (`CreateDirectoryW(dst_path, NULL)`, then the reparse point); audit event `_winapi.CreateJunction` (quoted by phrase; no line number). The orchestrator's measurements (`probe-walk-cost-r4.py`; the junction on `G:`; the reviewer's R3-1 to R3-3 probes re-run) are cited as reported in the request, not rerun here.

Not verified in this call: the blobs after P-25a to P-26j (the orchestrator's oracle); any test (none was run); the NTFS listing order that makes M85 on test 59 deterministic (`a-gone` before `b-kept`; the round-3 reviewer's probe showed the cached size with the deleted entry first); `os.lstat`'s `st_size` for a junction.

### Absence Verified: round-3 amendment (2026-12-02, at M4)

```
CLAIM: directory_bytes has one production caller and two test users
RUN:   Grep "directory_bytes|isjunction|_winapi" over scripts/select_tests.py and tests/test_ad1{270f_impact_selector,391_map_capture}.py
FOUND: select_tests.py:2360 (def), :2551 (stop_reason); tests :1992 (test 47's monkeypatch), :2350-:2360 (test 53); no isjunction, no CreateJunction
HOLDS: yes

CLAIM: no other file names the map-capture test file, so no marker census or flake-record entry pins its process_timing set
RUN:   Grep "test_ad1391_map_capture" over the repository, prompts excluded
FOUND: tests/test_ad1391_map_capture.py, scripts/select_tests.py:327 (the selector's self-patterns)
HOLDS: yes (gate_flake_record.py:149's class-B check reads the flake record, which does not name the file)

CLAIM: the only in-process tests whose deadlines come from the real clock are 47 and 54, apart from marked tests
RUN:   Grep "monotonic|datetime\.now|time\.time\(|perf_counter" tests/test_ad1391_map_capture.py
FOUND: :1019, :1024, :1032 (test 24, marked); :1936, :1952, :1961 (test 46, marked); :1994 (test 47); :2023, :2024, :2040, :2041 (planted scripts of test 48); :2060, :2079, :2085 (test 48, marked); :2382 (test 54); no datetime.now, time.time or perf_counter
HOLDS: yes

CLAIM: every test that starts a child process is listed in item 19 (c)
RUN:   Grep "subprocess\.run\(|Popen\(|_run_child\(|capture_map\(|run_capture_pass\(|select_tests\.main\(" tests/test_ad1391_map_capture.py
FOUND: :156, :173 (fixtures, no timeout); :336 (_run_child); :358 (planted-capture helper, marked callers); :575, :621, :1826 (_run_child callers); :1025 (24), :1041 (25: refuses before any pass), :1119 (28: lock held, no pass), :1712 (42), :1953 (46), :2034 (planted text), :2064 (48), :2112 (49), :2144 (planted text), :2189 (50), :2262 (51), :2298 (52)
HOLDS: yes

CLAIM: the slice adds no other hand-written walk or listing in scripts/
RUN:   git diff 374c7d61 40d7c803 -- scripts | grep -n -E "^\+.*(scandir|os\.walk|iterdir|glob\(|\.stat\(|lstat|getsize|read_bytes|read_text|\.open\(|os\.open|os\.replace|exists\(|is_file|is_dir|unlink|rmtree|TemporaryDirectory|_sha256|readlines|copyfile|copy2|shutil\.)"
FOUND: diff lines 240, 251 (_capture_audit os.open), 614, 832-859 (directory_bytes), 870-871 (copyfile), 1083, 1120-1121, 1149-1152, 1232, 1374, 1562, 1718, 1750, 1794-1846, 2089-2147, 2163-2192, 2272: each a row of item 19 (a) or covered by D21
HOLDS: yes: one walk (directory_bytes), one listing of the store (prune), two record-directory globs
```

### Verified Against Codebase: round-4 amendment (2026-12-02, at M5 `fa4ab8cb`)

Read in the Architect's worktree at `fa4ab8cb790057bee3d6b9ce0bafaca9e36af091` (detached, clean: `git status --short` printed nothing; `git rev-parse HEAD:<path>` gave `bd038e08...` for `scripts/select_tests.py`, `7e52f4dd...` for the test file and `a8d4fde1...` for this contract, as the request stated); every SEARCH of Section 5R4 was copied from these reads.

```
scripts/select_tests.py:436-441  the stop rules' comment (:436-437, "checked every ``CAPTURE_POLL_SECONDS``"); CAPTURE_POLL_SECONDS = 10.0 at :441 (P-27b)
scripts/select_tests.py:2262-2269  CaptureLimits; docstring :2264 "checked every ``poll_seconds``" (P-27c)
scripts/select_tests.py:2335-2340  commit_charge_percent: one GetPerformanceInfo call
scripts/select_tests.py:2353-2357  the interval's comment (P-27d); SCRATCH_WALK_CHECK_ENTRIES = 1_000 at :2357
scripts/select_tests.py:2360-2406  directory_bytes: docstring :2361-2380 (P-27e replaces :2371-2380); os.walk(path, followlinks=False) :2385; entries += len(directories) :2386; the prune :2387-2389 (os.path.isjunction per name); the check after the count :2390-2394; the file loop's check :2395-2401 (before the measurement); os.lstat :2402-2405
scripts/select_tests.py:2421  "{CAPTURE_AUDIT_MODULE}.install()" inside the generated sitecustomize text
scripts/select_tests.py:2538-2551  _Watch._time_or_charge: self.charge(), time.monotonic() >= self.deadline
scripts/select_tests.py:2553-2573  stop_reason: comment :2554-2560 (P-27f); directory_bytes(self.scratch, self._time_or_charge) at :2564
scripts/select_tests.py:2607-2634  run_capture_pass: stop_reason before launch :2608; process.wait(timeout=watch.limits.poll_seconds) :2627; stop_reason :2629 and after exit :2633
scripts/select_tests.py:3004-3015, :3024  capture_map: the worker-count refusal returns before the _Watch is built
scripts/select_tests.py:4155-4162  --capture-map: GateLock held -> EXIT_LOCK_HELD before any capture
tests/test_ad1391_map_capture.py:1746-1760  _spawn_programs_in_a_new_thread: thread.join(timeout=30) :1758, assert not thread.is_alive() :1759 (P-27a)
tests/test_ad1391_map_capture.py:1763-1808  test 43 (six params, no marker), the helper's only caller (:1808)
tests/test_ad1391_map_capture.py:2593-2610  test 61, the file's last test (P-27g's SEARCH); the file has 2,610 lines
tests/test_ad1270f_impact_selector.py:3806-3823  T-1: capture_map(repo_root=repo, targets=["tests"], output=..., workers=1), default limits and charge
pyproject.toml:190  timeout = 180; :196 addopts = "-n 16 --dist=loadfile"; :201 the process_timing marker
CPython 3.12.13 (d:/ProbOS/.venv/pyvenv.cfg: home = uv cpython-3.12-windows-x86_64-none, version_info 3.12.13) Lib/os.py:346 sys.audit("os.walk", ...); :348-349 stack, `islink, join = path.islink, path.join`; :365-370 scandir(top), OSError -> continue; :372-384 next() under `with scandir_it`, OSError -> cont = True; :386-394 is_dir = entry.is_dir() (follows links) unless _walk_symlinks_as_files; :418-419 `if cont: continue`; :421-423 yield top, dirs, nondirs; :425-432 for dirname in reversed(dirs): if followlinks or not islink(new_path): stack.append(new_path)
CPython 3.12.13 Lib/ntpath.py:283-290  isjunction: os.lstat(path) at :287, st_reparse_tag == IO_REPARSE_TAG_MOUNT_POINT; :843-850 `from nt import _path_islink as islink` at :849 (os.path.islink is native on Windows)
CPython 3.12.13 Lib/genericpath.py:51-54  islink via os.lstat (the fallback when nt lacks _path_islink)
orchestrator files\next\ad1391\realtime-bounds-m5.txt  9 bounds; :1758 _spawn_programs_in_a_new_thread timeout=30 UNMARKED; the other eight marked
orchestrator files\next\ad1391\review-s2b-r4-report.md  R4-1 elapsed_seconds 30.007; R4-2 root_listing_yielded_at_stat 0, native_lstats_after_listing_before_next_check 2501, charge_checks_at_stats [0, 2501]; 30,000 files: 31 charge reads, 1.3006 s; R4-3 (reading only; symlink probes refused)
orchestrator files\next\ad1391\probe-walk-cost-r4.py:12-13  COUNT = 30000, root.iterdir() holds them all (one directory)
```

Not verified in this call: the blobs after P-27a to P-27g (the orchestrator's oracle); test 62's run time and its counts on this host (no test was run); `DirEntry.is_dir()`'s system calls for a link (`Modules/posixmodule.c`, not in the pinned inputs: the docstring says only that it follows a link, which `os.py:390` shows); POSIX behaviour of test 62 (reasoned from `os.walk` reading `path.islink` at its start; not run).

### Absence Verified: round-4 amendment (2026-12-02, at M5)

```
CLAIM: no wall-time pattern in the map-capture test file beyond the rows of item 20, table B
RUN:   Grep "CaptureLimits\(|timeout|sleep|\.wait\(|datetime\.now|subprocess\.(run|Popen|call|check)|_run_child\(|_run_hooked\(|_planted_capture\(|capture_map\(|run_capture_pass\(|perf_counter|time\.time|wait_for|\.get\(timeout|communicate|Event\(|Barrier|Queue|is_alive|\.join\(|GateLock\(|time\." tests/test_ad1391_map_capture.py
FOUND: :156, :173 (fixtures, no timeout); :335-344 (_run_child, timeout=120); :354-364 (_planted_capture, 450 s); :576, :623, :1828 (_run_child callers); :973-996, :1021, :1026-1028, :1034 (test 24); :1043 (25); :1063, :1091, :1631, :1710, :2169, :2252 (timeout(600)); :1065, :1097, :1644 (_planted_capture callers); :1120 (28's GateLock); :1714-1720 (42); :1758-1759 (43's helper); :1841 (process.join() inside test 44's child text); :1911-1919, :1940, :1956-1965 (46); :2000 (47); :2025-2049 (planted holder scripts); :2062-2091 (48); :2118-2126 (49); :2150 (planted test_move); :2195-2201 (50); :2268-2274 (51); :2305-2313 (52); :2403 (54); no perf_counter, time.time, datetime.now, communicate, wait_for, .get(timeout, .wait(, Event, Barrier or Queue
HOLDS: yes (each line is a row of table B)

CLAIM: every store or vouch clock in the test file is injected
RUN:   Grep "now=|now\b" and "load_vouched_map\(|publish\(|revouch\(|CaptureHook\(|datetime|clock=" tests/test_ad1391_map_capture.py
FOUND: now=FIXED... at :392, :1352, :1380, :1401, :1412, :1423, :1452, :1460, :1591, :1601, :1611, :2440, :2468, :2477, :2501; clock=lambda: FIXED :1532, clock=lambda: clock[0] :1581
HOLDS: yes

CLAIM (A8, round-5 R5-2: narrowed; the round-4 search below covered select_tests.py's own calls only): a controller started without the capture's environment has no audit hook from the capture; a controller started with it (a capture inside a capture, D6) inherits the enclosing capture's hook, and every audit event the walk raises reaches that hook's callback, which ignores it
RUN:   (round 4) Grep "\binstall\(|addaudithook" scripts/select_tests.py; (A8, at M6) Grep "addaudithook|^def install|PYTHONPATH|sitecustomize" scripts/_capture_audit.py scripts/select_tests.py; Read scripts/_capture_audit.py:40-48, :61, :69, :187-192; WebFetch docs.python.org/3.12/library/audit_events.html, its os.* rows
FOUND: (round 4) select_tests.py :2258 (docstring), :2421 (the generated sitecustomize text). The table's rows for the walk's calls: `os.walk` (raised once per walk, Lib/os.py:346) and `os.scandir` (once for each directory the walk lists); the table has no row for `os.stat`, `os.lstat` or any `os.path` function. The walk's calls at M6: `os.walk` (select_tests.py:2409), `os.path.isjunction` and `os.path.join` (:2412), `os.lstat` in the file loop; none is `open` or a spawn
HOLDS: yes for the narrowed claim; the round-5 review measured the inherited hook's callback once for `os.walk` in such a process (`real_capture_hook_calls_for_os_walk: 1`, result `[1, ""]`)

CLAIM: no test pins the comment or docstring text P-27b to P-27f replace
RUN:   Grep "checked every|within that many|one directory's listing|SCRATCH_WALK_CHECK_ENTRIES" tests/; Grep "__doc__|getsource|inspect\." tests/test_ad1{270f,391}*.py; Grep "select_tests\.py[\"')]*\)?\.read_(text|bytes)" tests/
FOUND: test_ad1137_doctor.py:823 (its own helper's docstring); test_ad1391_map_capture.py:2349, :2393, :2526 (monkeypatch of the constant); test_ad1270f_impact_selector.py:3562-3563, :3753 (the module's and gate_balance's docstrings, untouched); test_ad1270e1_config_facade.py:941 (reads the blast-radius tuple, untouched)
HOLDS: yes

CLAIM: the other S2b test file has no wall-time bound of its own
RUN:   Grep "timeout|monotonic|perf_counter|time\.time|sleep|capture_map|CaptureLimits|process_timing|\.join\(timeout|communicate|wait_for" tests/test_ad1270f_impact_selector.py
FOUND: :3094-3095 (_balance_stamp: synthetic numbers); :3798, :3811 (T-1's two capture_map calls: the first refuses a dirty tree before any pass)
HOLDS: yes (T-1 is a row of table B)
```

### Absence Verified: A8 (2026-12-03, at M6 `221b5022`)

Read in the Architect's worktree at `221b5022ba89ca3d731f6a01030dc967ff952ed8` (detached, clean; this contract's blob `0ca3a76a` before A8).

```
CLAIM: test 62 has no wall-time pattern (section 6)
RUN:   grep -n -E "CaptureLimits\(|timeout|sleep|\.wait\(|datetime|subprocess|_run_child\(|_run_hooked\(|_planted_capture\(|capture_map\(|run_capture_pass\(|perf_counter|time\.|wait_for|communicate|Event\(|Barrier|Queue|is_alive|\.join\(|GateLock\(|process_timing" tests/test_ad1391_map_capture.py | tail -6; wc -l
FOUND: last hits :2269, :2275, :2285, :2306, :2314, :2404 (test 54); the file has 2,660 lines; test 62 is :2615-2660
HOLDS: yes

CLAIM: test 43 is the one caller of the helper P-27a changes (section 7, "A7")
RUN:   Grep "_spawn_programs_in_a_new_thread" tests/
FOUND: tests/test_ad1391_map_capture.py:1746 (def), :1809 (test 43)
HOLDS: yes

CLAIM: test 62's directory trees are outside the capture's scratch directory (section 9, "Names after the round-4 repairs")
RUN:   Grep "TMP|TEMP|tempfile|basetemp" scripts/select_tests.py
FOUND: :133 `import tempfile`; :3040 `tempfile.TemporaryDirectory(prefix="probos-testmap-", ...)`, the scratch; no TMP, TEMP or basetemp in the file; pyproject.toml:196's addopts has no --basetemp (round-4 Verified)
HOLDS: yes for the directory trees (pytest's own base directory, pytest-of-<user>, is a sibling of probos-testmap-*, not inside it; the round-5 review accepted this part); the collection records test 62's nodes add are inside the scratch (R5-1)
```

### Verified Against Codebase: A12 (2026-12-03, at A11 `a38def6b`, code M7 `0529455a`)

```
tests/test_ad1263_shapley_players_not_ballots.py:18-20  import json / import time / from typing import Any (P-29a's SEARCH; the multiline Grep counts 1)
tests/test_ad1263_shapley_players_not_ballots.py:192  class TestGameSizeIsThePlayerCount:
tests/test_ad1263_shapley_players_not_ballots.py:233-258  the mark (P-28a), the test, `assert elapsed < 0.5, ...` at :258 (P-29b's SEARCH)
tests/test_ad1263_shapley_players_not_ballots.py:194-205  _spy_paths wraps shapley._exact_shapley and passes *a, **kw through
scripts/select_tests.py:436-440  the stop-rule comment, CAPTURE_TIMEOUT_SECONDS = 3600.0 at :439 (P-29c)
scripts/select_tests.py:3049  deadline=started + limits.timeout_seconds, (set before pass 1)
scripts/select_tests.py:3122-3130  the stop rules judged after the analysis: late = watch.stop_reason() at :3128
docs/development/nightly-gate.md:81  "... captures the test map, which takes up to an hour more; ..." (P-29d)
docs/development/nightly-gate.md:62, :71  -ExecutionTimeLimit (New-TimeSpan -Hours 6); "The longest night is 4 hours of waiting plus one gate."
tests/test_ad1391_nightly_launcher.py:400, :406  the pin "-ExecutionTimeLimit (New-TimeSpan -Hours 6)"; MAX_WAIT + 1 h 45 min < 6 h
src/probos/consensus/shapley.py:9-12  Vote imported under TYPE_CHECKING (with `from __future__ import annotations` at :3)
src/probos/consensus/shapley.py:30-32  "0.061 s here against 3.23 s for the equivalent form that carries the ballot lists"
src/probos/consensus/shapley.py:192  raw_values = _exact_shapley(agent_ids, players, approval_threshold)
src/probos/consensus/shapley.py:207-228  _exact_shapley (M91's target)
pyproject.toml:9  requires-python = ">=3.12"
pyproject.toml:190  timeout = 180
```

### Verified Against Codebase: A14 (2026-12-03, at A13 `636d5c80`, code M8)

```
scripts/select_tests.py:431-450  the workers comment and table (:435), the stop-rule comment, :439 4500.0, :440 5_000_000_000, :443-444 MAP_MAX_BYTES, :445-450 NON_PYTHON_PROGRAMS (P-30a's SEARCH)
scripts/select_tests.py:2264-2273  CaptureLimits' defaults are the CAPTURE_* constants
scripts/select_tests.py:2347-2354  capture_workers: the first bound the charge is at or below; None above all
scripts/select_tests.py:2727-2731  every spawn's name counted in programs; expected only outside NON_PYTHON_PROGRAMS
scripts/select_tests.py:3028-3039  without a worker count, capture_workers(charge); None refuses before the scratch
scripts/testmap_store.py:67-69  MAPS_KEPT = 3 (P-30b's SEARCH)
scripts/testmap_store.py:269-274  the nightly's capture passes no worker count
scripts/nightly_gate.py:89  MAX_WAIT = timedelta(hours=4)
tests/test_ad1391_map_capture.py:953-965  test 23 (P-30c's SEARCH)
tests/test_ad1391_map_capture.py:599-604  test 6: programs {"git": 1, "python": 1}, flag true
tests/test_ad1391_map_capture.py:785-795  test 14: git covered, ? not
tests/test_ad1391_map_capture.py:1041-1054  the refusal at a 75.0% charge
tests/test_ad1391_map_capture.py:1373-1384  test 35: four publishes, names[1:] remain
tests/test_ad1391_nightly_launcher.py:32-42  _load; ng, ns (P-30d's SEARCH)
tests/test_ad1391_nightly_launcher.py:400-406  the pins (P-30e's SEARCH)
docs/development/nightly-gate.md:62, :71, :73, :81  -Hours 6; "of 6 hours"; "still inside the 6-hour limit"; "up to 75 minutes more"
.github/agents/orchestrator.agent.md:160  "75.4 min at 3"
.github/agents/orchestrator.agent.md:162  "the lower counts to try are 8, then 3"
tests/test_ad798_container_sandbox.py:104, tests/test_ad1247_execution_audit.py:178, tests/test_ad1280_mesh_execution_audit.py:183, tests/test_ad1014_stdio_mcp_transport.py:229, tests/test_ad993_isolation.py:110  the five planted paths
PROGRESS.md  R-1's SEARCH: count 1; "S2b, the map capture": count 0
DECISIONS.md  R-2's anchor: count 1
```

### Absence Verified: A14 (2026-12-03, at A13 `636d5c80`)

```
CLAIM: only test 23 pins a value P-30a or P-30b changes (test 35 patches MAP_MAX_BYTES to 10)
RUN:   Grep "MAP_MAX_BYTES|CAPTURE_MAX_SCRATCH_BYTES|CAPTURE_TIMEOUT_SECONDS|NON_PYTHON_PROGRAMS|CAPTURE_WORKERS_BY_CHARGE|MAPS_KEPT|5_000_000_000|1_073_741_824|4500|5e9|capture_workers\(" tests/
FOUND: test_ad1391_map_capture.py:965 (test 23), :1393 (the patch); the other hits are other literals (test_ad573:60, test_ad1324:324, "45000ms" in three files, two hashes, test_ad1197:1213's -5e9)
HOLDS: yes

CLAIM: NON_PYTHON_PROGRAMS is read by the analysis only
RUN:   Grep "NON_PYTHON_PROGRAMS" scripts/
FOUND: select_tests.py:450 (definition), :2686 (docstring), :2730 (read_audit_records)
HOLDS: yes

CLAIM: none of section 7's rows names the launcher test
RUN:   Grep "nightly_launcher" prompts/ad-1391-s2b-capture-and-measurement.md (at A13)
FOUND: :4740 (test 39's note), :4778 (the focused command), :5027, :5041, :5112, :5522; section 7 spans :4781-:4933
HOLDS: yes

CLAIM: "provisional" is left in no comment of the two scripts after P-30a and P-30b
RUN:   Grep "Provisional|provisional" scripts/select_tests.py scripts/testmap_store.py
FOUND: select_tests.py:433, :438, :443, :448; testmap_store.py:67 (each in a SEARCH of P-30a or P-30b)
HOLDS: yes

CLAIM: the 6-hour limit is stated nowhere else in S2b's paths
RUN:   Grep "Hours 6|NIGHT_LIMIT|6-hour|ExecutionTimeLimit" in scripts/ and tests/; Grep "6-hour|6 hours|Hours 6" docs/development/nightly-gate.md
FOUND: tests/test_ad1391_nightly_launcher.py:400; docs/development/nightly-gate.md:62, :71, :73 (P-30e to P-30h); outside S2b's paths, prompts/ad-1391-p2a-nightly-bisect.md :40, :815, :1456, :2940 (P2a's contract)
HOLDS: yes for S2b's paths
```

## 16. Prior art and blind spots

**Internal.** The S2a contract's PEP 578 note (section 16 there) is absorbed as D3/D5. `docs/research/` holds no study of coverage-based selection or file-access tracing (searched by name for `select`, `coverage`, `testmon`: none); decision 5 and the AD-1270f contract (`prompts/ad-1270f-impact-selector-shadow.md`) are the internal design sources.
**External** (date used: 2026-12-02; `docs/research/reference-projects.md` was not examined row by row in this draft: considered, deferred, no row updated):
- pytest-testmon: coverage-based selection; its older docs list data files as not tracked and suggest declaring them by hand ([PyPI 0.9.16](https://pypi.org/project/pytest-testmon/0.9.16)). Rejected as a replacement; it confirms the gap our open tracking fills.
- Fabricate and strace-based tracers record file access per process ([fabricate wiki](https://github.com/brushtechnology/fabricate/wiki), [waf on strace](https://waf.io/blog/2015/02/using-strace-to-obtain-build.html), [TraceCode](https://github.com/aboutcode-org/tracecode-toolkit-strace)). Adopted: one record file per process. Rejected: silently ignoring what cannot be resolved (waf's critique of Fabricate); here it is doubt or void.
- tup's Windows DLL injection traces non-Python processes too (mentioned in the [NixOS thread](https://discourse.nixos.org/t/tracking-used-files-during-build/56934)). Rejected: native injection; non-Python children stay uncovered by name.

**Blind spots (each named, none silent):**
1. A Python process started with `-I`, `-E` or `-S`, or with an environment without the hook's `PYTHONPATH` entry, is unhooked: the flag goes false (measured as F9's deficit). 45 test files pass `-I`/`-E`/`-S` or set `PYTHONPATH` (`rg '"-I"|"-E"|"-S"|PYTHONPATH' tests`, 71 matches): F11 may well be false.
2. A background thread's open is attributed to whatever test is running when it happens.
3. An open through a spelling of the repository path other than its absolute path (an 8.3 short name, a junction, a `\\?\UNC` path) is not recognised as the repository's and is lost: it can make a path look unopened. Not measurable by the capture; recorded as **S2b-R2**.
4. A process killed inside `os.write` can leave a partial line: the evidence is void (safe), counted in F9.
5. The count can be balanced wrongly only if one process both starts an unhooked Python child and gets a surplus child through a program outside `NON_PYTHON_PROGRAMS`; the surplus check makes that process fail unless both happen in it. Not observable separately.
6. A broad fixture's finalizer runs inside some test's teardown: doubt (correct). A broad fixture's lazily-created resource opened later in a test's call phase is attributed to that test only.
7. **S2b-R1 (recorded, not repaired):** a red or skipped night still records `map = not-built` with the detail "AD-1391 S2 has not built the map capture" (`scripts/nightly_status.py:106`, used as the default at `scripts/nightly_gate.py:454`). Carry to the next slice that edits `scripts/nightly_status.py`, with S4b-R5.
8. Body-only narrowing (S1c1-D1) would need the import-time lines this capture drops; considered, deferred.
9. **Which checkout a capture measures** (found by the orchestrator on 2026-12-02, before the measurement; the draft missed it). The shared venv's editable install names the main checkout, so a capture run from a worktree without `PYTHONPATH` imported `D:\ProbOS\src`, measured nothing under the worktree and would have refused after a full instrumented run. The planted tests hid it, because the planted `conftest.py` put `src` on `sys.path` itself. Repaired by D13 (P-15a, P-15b); the planted `conftest.py` no longer does it, so test 26 crosses the seam. Considered, deferred: making the rest of the capture's child environment match the gate's (`PYTHONNOUSERSITE`, `PYTHONDONTWRITEBYTECODE`, `site_packages` ahead of the checkout); none of it changes which code is measured.
10. **F7 against another tree.** The newest green full receipt is of another tree, so its collection total differs from the measured commit's by every test added or removed since; F7 now compares with a `--collect-only` count of the measured commit (section 9).
11. **An audit event's arguments are not trustworthy by name** (found by the Builder's test 6 on 2026-12-02; the draft assumed `_winapi.CreateProcess`'s second argument is the command line). What is now verified, and against what:
    - `_winapi.CreateProcess`: application name and current directory correct, command line not (pinned `_winapi.c:1239-1243`, `:1255-1256`; measured). The hook reads only the application name (D15).
    - `subprocess.Popen`: executable and final command line, the same values passed to `_winapi.CreateProcess` (pinned `subprocess.py:1462-1538`; measured).
    - `multiprocessing`: a direct `_winapi.CreateProcess` with the interpreter as application name (pinned `popen_spawn_win32.py:59-77`; measured by test 44).
    - `open` from `io.open`/`FileIO`: the path object itself (`"Osi"`, pinned `fileio.c:366`).
    - **Not verified against source** (the C file, `Modules/posixmodule.c`, is not in the pinned inputs): `os.system`, `os.spawn`, `os.exec`, `os.startfile`, `os.posix_spawn`, and the `open` event of `os.open`. Test 45 measures `os.open`, `os.system` and `os.spawn` on this host; `os.exec` (replaces the process), `os.startfile` (starts a file's associated program) and `os.posix_spawn` (not on Windows) are not measured. Their failure direction: a wrong spawn name lands outside `NON_PYTHON_PROGRAMS` unless it spells a listed name exactly, so it expects a Python child (flag false: safe); a wrong `open` path is not recognised as the repository's and is lost, the S2b-R2 class (a path can look unopened). Considered, deferred: pinning `posixmodule.c` at the tag; the repository's own code reaches these only through `subprocess` (`tests/test_bf892_spawn_env_guard.py` refuses the direct launch calls under `src/`).
12. **A `Popen` whose process never starts** (a C argument conversion refuses before `_winapi.CreateProcess`'s audit) leaves its `(frame, name)` in the thread's state until that thread's next `Popen` or `_winapi.CreateProcess` event; the frame object is kept alive that long. The name cannot be taken by any other caller (D15). Accepted: the retained frame is a failed `Popen`'s, which owns no started process.
13. **`process_timing` on the planted captures** (Builder reading 12). Tests 24, 26, 27, 40 and 42 run real child processes under wall-clock bounds (30 s; 450 s) inside a suite the capture itself runs at 8 workers under coverage (A14): that is the marker's definition (`pyproject.toml:201`). They carry it. Cost: in every capture and every gate run with `--serial-process-timing` these five run in the serial pass instead of the parallel one (about 30 s of serial time; the planted captures take 3 to 5 s each when the host is quiet); a per-change gate without the flag and the focused command run them in place. Since rounds 1 to 3 tests 46, 48, 50 and 51 (round 1 and 2 repairs) and 6, 7, 44, 45, 49 and 52 (A6: each starts a child under a 120 s `subprocess.run` timeout) carry it too; A6's six add seven nodes, each one short child process, to the serial pass and to the capture's pass 2 (section 9, "Names after the round-3 repairs").
14. **The analysis is bounded by outcome, not by time** (round-1 finding 1). `contexts_from_coverage` and `read_audit_records` run in the capture's own process and cannot be killed by it; a capture past a limit after them writes no map (D16), but their run time is not cut short. The scratch walk is O(files) per poll; since round 2 it is interrupted by the deadline and charge checks inside it (D16), so its length delays no stop by more than D16's bound (A7: at most 1,000 file measurements between two checks, plus the listings and metadata reads no check can interrupt; item 20, table A); since round 3 each file costs one fresh `lstat` (about 1.8 s per 30,000 files; in one directory of 30,000 files the checks fall about 60 ms apart). Accepted.
15. **POSIX containment is the gate's** (round-1 finding 2). A pass's process that starts its own session escapes the supervisor's session kill, as under the gate; the capture runs on Windows (D5's flag is false elsewhere). Accepted. **The gate's own supervisor** is started with `sys.executable`, so under the venv a launcher's child could start before the gate's job is assigned: the race D17 closes for the capture. It is the gate's (`scripts/run_test_gate.py`, outside this slice's files): reported to the orchestrator for the follow-up checklist, not repaired here.
16. **S2b-R3 (recorded, not repaired; round-1 finding 3).** `publish` and `revouch` rely on one writer at a time (D20). Reach: a second nightly running at the same moment (another `--state-root`, or another clone's nightly on the same host); none is configured. Worst case (corrected in round 2; round 1's "naming a map still stored" was false, shown by execution in round-2 finding 5): a re-vouch that checked the vouch before a concurrent publish replaced it writes the older vouch back; if that publish pruned the map the older vouch names, selection refuses the store (fail-broad) until the next publish; a second publish of one stored name in one second is refused (D21). No interleaving yields a usable map other than the one the vouch names (D21: one read per file). Re-check when: a new caller of `publish` or `revouch` appears, a reader of the store other than `load_vouched_map` appears, `MAPS_KEPT` falls below 2, or a second scheduled nightly or a second clone's launcher is set up on the host.
18. **Round-2 sibling sweep (each defect class over `git diff 374c7d61..c96c654b -- scripts tests docs`).** (i) Blocking between two stop checks: the walk (repaired, D16); `commit_charge_percent` is one `GetPerformanceInfo` call; `collected_nodes` and `keep_pass_log` run between passes, when no pass process runs and the next pass's pre-launch check follows; `end_pass_tree` runs after the stop is decided (the guard's close, then at most two waits of 30 s on the root, `scripts/select_tests.py:2516-2524` at M5, the second raising `TimeoutExpired` if the root still lives; A7 corrected "a bounded wait, at most 60 s", which left out the guard's own close time); the in-process analysis is blind spot 14. (ii) A check after the context it depends on: the after-analysis rules (repaired, D16); `run_capture_pass`'s after-exit check and `end_pass_tree` are inside `log.open`; the CLI prints only after `GateLock.__exit__`; `CaptureHook.capture`'s binding checks run inside the gate lock (`publish`), its pre-lock checks are early refusals that `publish` repeats inside; its summary `load_map(stored)` after the lock is diagnostic text read by no check (a pruned name reads "captured and vouched"). (iii) A registration assumed not refusable: `sys.addaudithook` (repaired, D19); the `sitecustomize` import (holds through D5, see D19); `_WindowsJob` raises on each failed Win32 call (`scripts/run_test_gate.py:368`, `:380`, `:385`) and the supervisor starts nothing until released; the plugin's `-p` load fails the pass red if refused, and a plugin whose hooks never run leaves contexts empty (`no test context`, no map) and opens in doubt. (iv) A file read twice between verification and use: the reader's map and receipt, `publish`'s map and receipt (repaired, D21); a stored name rewritten (repaired, D21); `read_vouch` reads the vouch once; `revouch` writes back the dict it read; `collected_nodes` reads the private records directory twice by design (after pass 1 for the marked files, after pass 2 for the census), not a check and its use; the nightly hashes the receipt for `revouch` and `vouched_map_bytes` reads it once more, so a change between them is refused, not used.
17. **S2b-R4 (recorded, not repaired; round-1 finding 4's residue).** `checkout_change` (D18) sees a HEAD move or a tracked edit that lasts to the end of the passes, not one undone before it. Reach: a person or tool that moves the capture's checkout and restores it while the gate lock is held (the nightly's launcher prepares the checkout before the run stage, under `launch.lock`). Re-check when: anything is added that runs `git checkout`, `git switch` or `git reset` in the nightly's checkout during the run stage.
19. **Round-3 sibling sweep (A6; what A6 must sweep).** Over `git diff 374c7d61 40d7c803 -- scripts` (every added line naming a file-system operation: `scandir`, `os.walk`, `iterdir`, `glob(`, `.stat(`, `lstat`, `read_bytes`, `read_text`, `.open(`, `os.open`, `os.replace`, `exists(`, `is_file`, `is_dir`, `unlink`, `TemporaryDirectory`, `copyfile`, `_sha256`) and over every test of `tests/test_ad1391_map_capture.py` (new in S2b: `git ls-tree 374c7d61` has no entry for it). Three classes; one row per operation or test.

    **(a) Operations the slice does by hand that M3 or main left to the stdlib, or that have no predecessor.**

    | Operation, where | Stands for | Vanished entry | Listing or iterator error | Link or junction | Decoding | Partial read | Ruling |
    |---|---|---|---|---|---|---|---|
    | scratch walk, `directory_bytes` | M3's `os.walk` plus `Path.stat` | fresh `os.lstat`: skipped (test 59) | `os.walk`'s own skip (test 60) | junction pruned (test 61); a link to a directory not descended (`os.walk`'s `islink`, `Lib/os.py:431`); a link to a file counted as itself | `str` names from `os.walk`: none | n/a | **repaired** (P-25a) |
    | record files, `read_audit_records` (`records.glob("*.jsonl")`, `read_bytes().decode("ascii")`) | no predecessor | an unreadable file is a problem: evidence void (safe) | a records directory that cannot be listed yields no file: no `start`, roots 0, flag false; readers then rest on rule 3's code-naming fallback, as for any unhooked process (D5) | the directory is the capture's own, in its scratch | `UnicodeDecodeError` caught: void | a partial last line is not a record: void (test 10) | holds |
    | collected-node files, `collected_nodes` (`records.glob("collected-*.txt")`, `read_text`) | main's collect-only run (`_collect_nodes`) | an `OSError` escapes `capture_map`: no map (CLI exit nonzero after the lock's `finally`; the nightly reports `error`, verdict unchanged) | as for the record files | private | a decode error escapes: no map | the writers have exited (`end_pass_tree` runs before it) | holds (fails closed; no ordinary reach) |
    | pass-log copy, `keep_pass_log` (head and tail copy) | a whole copy (`shutil.copyfile`) | `OSError`: `None`, stderr (test 41[missing]) | n/a | the capture's own file | bytes | size from `seek(0, SEEK_END)` on the open handle; the pass's tree has ended, so nothing writes | holds |
    | hook-file copies, `write_capture_hook` | `shutil.copyfile` (stdlib, used) | n/a | n/a | n/a | n/a | n/a | holds |
    | map size, `capture_map` (`destination.stat().st_size`) | no predecessor | read just after this process wrote the file; read by F5 only | n/a | n/a | n/a | n/a | holds |
    | store listing, `prune` (`store.iterdir()`, `is_file()`, `unlink(missing_ok=True)`) | no predecessor | `is_file()` false or `missing_ok`: skipped | an `OSError` from the listing, or an `unlink` refused (Windows: a reader holding that map open), escapes `publish` after the vouch is written: the hook reports `error` while the new map is stored and vouched | `is_file()` follows a link; `unlink` removes the link, never its target | names only | n/a | holds, **recorded**: a less accurate status, never a wrong map. Reach: a reader holding the fourth-newest map open (only `--map PATH` reads an unvouched map; the vouched map and the two next newest are kept) or a store that cannot be listed |
    | stored-name write, `_store_new` | `_write_atomic`'s `os.replace` (P-24b) | exclusive create; an existing name read fresh and compared | n/a | an existing link is an existing name: compared by its bytes | bytes | `read_bytes` in full | holds |
    | vouch, map and receipt reads (`read_vouch`, `vouched_map_bytes`, `publish`) | M3's two reads (P-22, P-24) | `OSError`: a refusal (`map-missing`, `ValueError`) | n/a | the path as given; the bytes hashed are the bytes used | `parse_map` maps a decode error to `map-missing` (test 58) | one `read_bytes` each | holds (D21; cleared by the round-3 review) |
    | record writes, `_capture_audit._write` (one `os.write` per record) | no predecessor | n/a | n/a | n/a | ASCII JSON | a failed write raises into the audited call (the test fails, the capture is red); a short write leaves a partial line: void (blind spot 4) | holds |

    **(b) Cached or earlier-read metadata where the old code read fresh** (sizes, existence, hashes, identities between a check and its use). The walk's sizes: **repaired** (P-25a; round-3 finding 1). The rest hold: `_Watch` reads the clock and the charge afresh at every check; `capture_workers` reads the charge once to choose the workers, and every poll reads it again; `head`, `head_tree` and `tracked` are read before the passes and rechecked after the analysis by `checkout_change` (HEAD, tree, and `git status --untracked-files=no`, which also lists a staged addition), except a change made and undone (S2b-R4); `keep_pass_log` takes its size from the open handle it reads; `prune` lists the names it removes and tolerates one already gone; the map's and the receipt's hashes are of the bytes used (D21); the nightly's receipt hash is compared with the vouch when `revouch` runs and the receipt is read once more by the reader, so a change between them is refused, never used (item 18 (iv)).

    **(c) Tests whose verdict depends on elapsed wall time, or that start a child under a time bound.**

    | Test (line at M4) | Time bound | Ruling |
    |---|---|---|
    | 47 (`:1976`) | deadline 60 s ahead (`:1994`) for a verdict about the order of the rules | **repaired**: clock held (P-26e) |
    | 54 (`:2371`) | deadline 60 s ahead (`:2382`) for a verdict about the charge and the walk | **repaired**: clock held (P-26i; the reviewer's R3-3) |
    | 6 (`:550`), 7 (`:608`) | `_run_child`'s `timeout=120` (`:344`; calls `:575`, `:621`) | **repaired**: marked (P-26a, P-26b) |
    | 44 (`:1831`), 45 (`:1858`) | `_run_hooked` (`:1826`) calls `_run_child` (calls `:1843`, `:1873`) | **repaired**: marked (P-26c, P-26d) |
    | 49 (`:2095`), 52 (`:2279`) | `subprocess.run(..., timeout=120)` (`:2120`, `:2306`) | **repaired**: marked (P-26f, P-26g; the reviewer's R3-3 for 52) |
    | 24, 26, 27, 40, 42, 46, 48, 50, 51 | 30 s, 450 s, 25 s, 10 s bounds (`:1032`, `:1961`, `:2079`, the planted captures' limits) | holds: already marked |
    | 43 (`:1804` at M5) | its helper's `thread.join(timeout=30)` and `assert not thread.is_alive()` (`:1758-1759` at M5; until A7 this row credited the join to test 42, which never calls the helper: the round-4 review's R4-1) | **repaired in A7**: a plain `join()` (P-27a); item 20, table B |
    | `hermetic_git` (`:156`), `_git` (`:173`) and their callers | no timeout: a hang is pytest-timeout's to stop, never a verdict on time | holds: not a time bound |
    | `_HOLDER`, `_HOLDER_ROOT` (`:2023`, `:2040`), `test_move` (`:2144`) | inside planted script text, run only by marked tests 48 and 50 | holds |
    | 25, 28, 34 to 39 and every other in-process test | none: injected clocks (`FIXED`, `clock=`) or no clock | holds |

    **Considered and not repaired here:** a pass whose root wrote no `start` keeps `data_readers` (test 16 pins `data_readers == {}` with the flag false): that is D5's design, where a false flag sends every path code names to `data-read-by-code` (S2a), not a sibling of a round-3 finding.
20. **Round-4 sweeps (A7; the two tables the second brake required).** Line numbers are M5's (`fa4ab8cb`); CPython is 3.12.13 as installed (section 15, "Round-4 amendment"). A claim is pinned by a test of the file or a recorded probe output; a source reading alone is named as such.

    **Table A: every numeric or interval claim of the S2b delta about stop latency, check intervals or walk cost, with every call on its path.**

    | # | Claim (where it is stated after A7) | Calls on its path, the standard library's between yields included | Pin |
    |---|---|---|---|
    | A1 | at most `SCRATCH_WALK_CHECK_ENTRIES` files measured between two calls (P-27d, P-27e, P-27f; D16, property 6, criterion 6, blind spot 14) | the file loop `:2395-2405`: per file `entries += 1`, the `entries >= due` test (a call when reached; `:2398` then sets `due` to the next multiple above the count), then one `os.lstat` (`:2403`). The file whose count reaches `due` is measured after the call, so the files measured between two calls number at most `due` minus the count at the earlier call, which is at most the interval | test 53[complete] (3 calls on 5 files and 2 names at interval 2) and [stopped] (the first call before any file is measured); test 59 (2 calls at interval 1, the first before either file); the round-4 reviewer's probe on one directory of 30,000 files: 31 charge reads (one before the walk, 30 in it) |
    | A2 | at most the interval plus one directory's subdirectory names counted between two calls (P-27e; D16, property 6) | the count step `:2386` adds `len(directories)` at once, then `:2390` judges; a jump past several multiples gives one call (`:2391`) | test 62 (2,501 names, one call); 53[directories] (3 names at interval 2, one call); rows M88 to M90 |
    | A3 | each directory listed whole before `os.walk` yields it (P-27e; D16) | `Lib/os.py:365-423`: one `scandir(top)`; `next()` per entry inside `with scandir_it`; `entry.is_dir()` per entry (`:386-394`, which follows a link); then the yield (`:423`) | test 62 (`seen == [(1, 0)]`: one listing before the call); the R4-2 probe (`root_listing_yielded_at_stat: 0`) |
    | A4 | the prune's junction test on each subdirectory name, before the call (P-27e; D16, property 6) | `:2387-2389`: one `os.path.isjunction` per name; on Windows one `os.lstat` each (`Lib/ntpath.py:287`) | the R4-2 probe (`native_lstats_after_listing_before_next_check: 2501`, `charge_checks_at_stats: [0, 2501]`). Not asserted by a test, on purpose: the prune's place before the call is not a requirement (a call before it would only shorten the gap) |
    | A5 | after resuming, `os.walk` tests each kept subdirectory for a link before the next listing; for the directory walked at a call, after that call (P-27e; D16, property 6) | `Lib/os.py:425-432`: `islink(join(top, name))` per name left in `dirs` after the prune (`nt._path_islink` on Windows, `Lib/ntpath.py:849`), each pushed; then `stack.pop()` and the next `scandir` (`:351`, `:366`) | test 62[continued] (counters `(2_502, 2_501)` after one call at `(1, 0)`); M89 (a call after the resume sees `(2, 2501)`) |
    | A6 | a directory that cannot be listed is skipped after one attempt, with no yield and so no call before the next directory (P-27e; D16, property 6) | `Lib/os.py:365-370` (`scandir` raises: `continue`), `:375-384` and `:418-419` (`next()` raises part-way: the partial listing is dropped, `continue`) | test 60 (premise: `os.walk` yields only `scratch` when `sub`'s listing fails part-way; `directory_bytes` returns 3). The number of attempts in one gap is a source reading only: at most the pending directories that cannot be listed. Reach: injected-only (the scratch is the capture's own TEMP directory) |
    | A7 | the walk's start (A8: and its audit events) | `Lib/os.py:346`: `sys.audit("os.walk", ...)` once per walk, before the first listing; the stdlib's `os.scandir` event once for each directory the walk lists. A controller without instrumentation has no audit hook from the capture. A controller started with the capture's environment (D6) inherits the enclosing capture's hook: every audit event the walk raises reaches that hook's callback, which ignores it (`scripts/_capture_audit.py:187-188`) | Absence Verified, round 4 (the entry A8 narrowed); the round-5 review's probe (`real_capture_hook_calls_for_os_walk: 1`) |
    | A8 | the call's own cost | `_Watch._time_or_charge` `:2538-2551`: one `self.charge()` (`commit_charge_percent`: one `GetPerformanceInfo`, `:2335-2340`) and one `time.monotonic()` | test 54 (2 and 4 charge calls); the R4 probe (31 charge reads; 1.3006 s for the 30,000-file walk) |
    | A9 | a running pass judged after each wait of up to `poll_seconds`; two judgements that wait plus one judgement's own time apart (P-27b, P-27c; D12) | `run_capture_pass` `:2625-2634`: `process.wait(timeout=poll_seconds)`, then `stop_reason()` (the check before the walk `:2561`, the walk `:2564`, the size test `:2568`), again; one more `stop_reason()` after the exit (`:2633`) | test 24 (poll 0.2 s; each limit stops the pass in under 30 s); 46[after-exit] (poll 30 s; the after-exit judgement sees the charge in under 25 s) |
    | A10 | the cost figures of D16 and blind spot 14: 1.76 to 1.86 s per walk, checks about 60 ms apart, a 30,000-entry listing about 0.03 s, all on one directory of 30,000 files | as A1 and A3 | the orchestrator's `probe-walk-cost-r4.py` (three repeats; one directory, `:12-13`). "60 ms" is that walk's time over its 30 calls: a measurement of one tree shape, not a bound |
    | A11 | after a stop: the guard's close, then at most two waits of 30 s on the root (item 18 (i), corrected in A7) | `end_pass_tree` `:2516-2524`: `guard.close()` (or `process.kill()` when there is no guard), `process.wait(timeout=30)`, and on `TimeoutExpired` `process.kill()` and `process.wait(timeout=30)` again | the two 30 s waits: a source reading (`:2521`, `:2524`); the outcome: test 48 (the holder is dead within 10 s of the return) and test 24 (the whole stop in under 30 s) |
    | A12 | retired: "within that many entries, however many files the directory holds" (P-21a's comment at M5 `:2353-2356`); "within that many entries plus at most one directory's listing" (P-25b at `:2554-2560`, the docstring at `:2379-2380`, D16, property 6, criterion 6, blind spot 14); "checked every `poll_seconds`" / "every 10 s" (`:436`, `:2264`, D12); "still checked every 1,000 entries" (section 9); "at most 60 s" (item 18 (i)) | none | replaced by A1 to A11 (P-27b to P-27f; D12, D16, property 6, criterion 6, blind spot 14, section 9, item 18) |

    **Table B: every wall-time verdict in a test, widened** (the orchestrator's probe `files\next\ad1391\probe-realtime-bounds.py`, output `files\next\ad1391\realtime-bounds-m5.txt`: 9 bounds, one unmarked, `:1758`; widened here by Grep to elapsed checks (`time.monotonic() - started`, `perf_counter`, `time.time()`), `communicate(timeout`, `wait_for`, `.get(timeout`, `.wait(`, `Event`/`Barrier`/`Queue`, `datetime.now`, injected clocks, capture limits, pytest-timeout markers, the timed code inside helpers and inside the scripts the tests plant, and the other test file of the slice; the commands and their full hit lists are the round-4 Absence entries).

    | Bound | Line | Tests that reach it | Marked | Ruling |
    |---|---|---|---|---|
    | `_run_child`: `subprocess.run(..., timeout=120)` | `:335-344` | 6 (`:551`), 7 (`:610`); 44 (`:1834`), 45 (`:1862`) through `_run_hooked` (`:1811-1828`) | yes (`:550`, `:609`, `:1832`, `:1860`) | holds (A6) |
    | deadline `time.monotonic() + timeout_seconds`; elapsed `time.monotonic() - started < 30`; the child's `time.sleep(120)` | `:1021`, `:1026`, `:1034`; `:1028` | 24 | yes (`:968`) | holds |
    | `CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0)`; `timeout(600)` | `:364` (`_planted_capture`); `:1063`, `:1091`, `:1631` | 26 (`:1064`), 27 (`:1092`), 40 (`:1632`) | yes | holds |
    | `capture_map(..., limits=CaptureLimits(poll_seconds=0.2))`: the deadline is `CAPTURE_TIMEOUT_SECONDS`; `timeout(600)` | `:1714-1720`; `:1710` | 42 | yes (`:1709`) | holds |
    | `thread.join(timeout=30)` then `assert not thread.is_alive()` | `:1758-1759` (`_spawn_programs_in_a_new_thread`) | 43 (`:1804`, six cases) | no | **repaired** (P-27a): a plain `join()`. The reviewer's R4-1 probe failed it at `elapsed_seconds: 30.007` with a held worker thread |
    | deadline; elapsed `< 25`; `CaptureLimits(timeout_seconds=0.0, poll_seconds=0.2)` and `(60.0, poll_seconds=30.0)` | `:1940`; `:1956`, `:1965`; `:1911`, `:1919` | 46 | yes (`:1906`) | holds |
    | `float("-inf")` / `float("inf")` deadlines | test 47's `_Watch` (`:2000` block) | 47 | no | holds: clock held (A6) |
    | deadline; `time.monotonic() + 10`, its verdict and `sleep(0.1)`; the planted holder's 120 s loop and the planted root's 60 s wait and `sleep(120)` | `:2065`; `:2084`, `:2090`, `:2091`; `:2028-2030`; `:2045-2049` | 48 (the planted scripts run only under it) | yes (`:2053`) | holds |
    | `subprocess.run(..., timeout=120)` | `:2118-2126` | 49 | yes (`:2100`) | holds |
    | `CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0)`; the planted `test_move`'s `subprocess.run` (no timeout); `timeout(600)` | `:2201`; `:2150`; `:2169` | 50 | yes (`:2168`) | holds |
    | `CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0)`; `timeout(600)` | `:2274`; `:2252` | 51 | yes (`:2251`) | holds |
    | `subprocess.run(..., timeout=120)` | `:2305-2313` | 52 | yes (`:2284`) | holds |
    | `float("inf")` deadline | `:2403` block | 54 | no | holds: clock held (A6) |
    | `capture_map` with default limits; the CLI with the gate lock held | `:1043`; `:1120` | 25, 28 | no | holds: both return before a `_Watch` exists (`scripts/select_tests.py:3007-3015` before `:3024`; `:4155-4162`) |
    | `hermetic_git`, `_git`: `subprocess.run` without a timeout | `:156`, `:173` | every git test | n/a | holds: no bound of their own |
    | injected clocks (`now=FIXED...`, `clock=`) | Absence entry, round 4 | 34 to 39, 55 to 57 | no | holds: no real clock |
    | none | | 1 to 5, 8 to 23, 29 to 33, 41, 53, 58 to 62 and every other in-process test | no | holds: no clock and no child |
    | T-1 `test_capture_map_accepts_a_clean_tree_far_enough_to_run`: a real capture at `workers=1` with default limits and the live commit charge | `tests/test_ad1270f_impact_selector.py:3806-3823` | T-1 | no | holds: its deadline is above the hang guard, so it never decides the verdict, and it states no bound of its own. **Recorded, other class:** a host at 92% commit charge stops the capture (the capture's own safety rule), and that message is neither of the two T-1 accepts; reach: a host already in trouble. Not a wall-time verdict and not in the walk; carried to the round-5 brief as a known item, not repaired here |
    | `timeout = 180` (pytest-timeout) | `pyproject.toml:190` | every node | n/a | holds: the hang guard (a node past it fails whatever it asserts; not a bound a test states). Test 43 relies on it since A7 |
    | `timeout(600)` markers | `:1063`, `:1091`, `:1631`, `:1710`, `:2169`, `:2252` | 26, 27, 40, 42, 50, 51 | yes | holds: hang guards on marked tests |

    **Result:** after P-27a no unmarked test of the slice has a wall-time verdict. The probe's nine bounds are all rows; the widened patterns add `:1034` and `:1965` (elapsed checks, marked tests), `:2028-2030` and `:2045-2049` (planted scripts, marked test 48), the capture limits at `:364`, `:1720`, `:2201`, `:2274` (marked tests), the hang guards, and T-1; they found nothing for `perf_counter`, `time.time()`, `datetime.now`, `communicate(timeout`, `wait_for`, `.get(timeout`, `.wait(`, `Event`, `Barrier` or `Queue`.

## 17. Review history

- 2026-12-02: drafted at base `6b30f771` (claude-architect). Constants provisional; frozen after section 9 and section 10.
- 2026-12-02: the orchestrator checked every edit of sections 5 and 11 with an independent oracle (28 edits, 3 new files, every SEARCH once, every result parses; applied before P2a's 31 edits, all still once), and corrected two pinned CPython line numbers (`_winapi.c` `:1250-1251` to `:1255-1256`, `fileio.c` `:365` to `:366`; the checks of `site.py`, `subprocess.py`, `popen_spawn_win32.py` and pytest-cov `plugin.py` held).
- 2026-12-02: Revised by: claude-architect, 2026-12-02. The orchestrator found two existing tests that D7 turns red on the oracle tree (`test_no_changed_path_reads_as_neutral_without_evidence`, `test_a_renamed_data_file_goes_through_rule_3_on_both_sides`: each asserted `selected` for a data path added after the map's base). Added T-2 to T-4 in section 10: each test now puts the path in the map's base (via `_advance_main`; for the rename, main gains and then removes the target before the change renames onto it) and gains a control that reads `fail-broad` with the `absent at the map's base` detail. Updated the header blob line, the test estimate, section 3 step 1 and rows M33/M34 (T-3 and T-4 also kill them); added an Absence Verified entry for the `tests/` search. No code block of sections 5 (1 to 9) or 11 changed. Not run: the rewritten tests (no tests in this call).
- 2026-12-02: Revised by: claude-architect (capture environment, measurement carry rule), after M1 (`d0e13dfd`); prompt-only. **Decision B:** `capture_environment` puts `<repo_root>/src` after the hook directory and before the caller's entries (D13; new blocks P-15a and P-15b after P-13, applied with the tests in the tests milestone; section 5's edits are now 30). Section 6: test 8 asserts the new `PYTHONPATH` (and the case without one); the planted `conftest.py` no longer puts `src` on `sys.path`, so test 26 crosses the seam. Section 7: rows M11c and M11d, and the rows to rerun if any ran before P-15. **Order decided:** section 3 now reads as the orchestrator follows it: M1 (oracle); the tests milestone with P-15; the orchestrator's focused check; the measurement on the tests commit with the Diff Reviewer reading in parallel and no pytest elsewhere; the lanes' campaign; the review to READY; the carry check; the freeze amendment; its application with the trackers; P2a; the gate. The measurement no longer waits for READY, because the quiet window is the scarce resource; section 9's carry rule decides whether review repairs force a repeat. Section 9 also gains the `PYTHONPATH` note and a new F7 reference (a `--collect-only` count of the measured commit, command written out). Section 10: R-1's figures follow the frozen constants. Section 11: the scope check runs over the commit range. Section 12: property 9 and the reviewer's host-etiquette requirement. Section 14: criteria 6, 9 and 10. Sections 15 and 16: evidence and blind spots 9 and 10. Suggested commit subjects now use `#1968 S2b: ...`. Not verified in this call: the blob `e051fe23...` after P-15 (the orchestrator's oracle reported it; no hashing command was available here).
- 2026-12-02: Revised by: claude-architect (spawn program names, pass logs, the Builder's readings); prompt-only, after the Builder's hard stop on test 6 (W: `prog` read `"\x02"`). The section 14 count of the previous revision (30) was stale: it omitted T-2 to T-4. **Hard stop, decided (option C of three):** name `_winapi.CreateProcess` spawns from the `subprocess.Popen` event raised by the same frame object on the same thread, else from the application name, never from the command-line argument (D15; P-17a to P-17e in `scripts/_capture_audit.py`, after N-1). Ranked above (A) pairing with the thread's next `_winapi.CreateProcess` without a frame check, which can hand a failed `Popen`'s name to a later direct caller, and plausibility checks on the command line; and above (B) count-only, which keeps the flag false on any suite that runs `git` and leaves the freeze nothing to set `NON_PYTHON_PROGRAMS` from. Tests 2, 5 and 6 changed; tests 43 to 45 new; rows M53 to M59; M8's killer is now test 5 only. **Pass logs (the `consult-b4a-logs` ruling, applied as written):** D14, P-16a to P-16c after P-15b and P-16d after D-2 (it needs D-1's row), tests 26 and 27 changed, tests 41 and 42 new, rows M46 to M52, clause (b)'s pre-ruling; the section 9 log holder is the orchestrator's script (read handles without delete sharing, copied after the run), not the 5-second copier. Counts now: 42 edits (29 + 11 + 2), 45 test functions, 62 mutation rows. **The Builder's readings:** 1 (unique `sys.modules` names), 2 (hermetic read-back in a bare temp directory), 3 (planted limits 450 s, charge stub, `timeout(600)`), 4 (test 4's two extra params), 6 to 10 (tests 34, 35, 37, 39, 16 as built): accepted; 1 and 3 are now written in section 6. 5: accepted and written into test 30 (with the flag off and code naming the path, `data-read-by-code` comes before the base check at `:1075`/`:1095`; fail-broad either way, so S2a-C3 holds). 11: accepted; section 10 now re-pins tests 23 and 35 and reruns M40 too. 12: replaced: tests 24, 26, 27, 40 and 42 carry `process_timing` (blind spot 13). Not verified in this call: the blobs after P-16 and P-17 (the orchestrator's oracle), and the events of `Modules/posixmodule.c` (not in the inputs; test 45 measures three of them).
- 2026-12-02: Revised by: `claude-architect` (round-1 review repairs); prompt-only, on the tests commit `bbb5db30`, after the round-1 Diff Reviewer (gpt-6.1-sol) returned BLOCKED with six findings verified by reading only (the measurement was waiting), each re-verified by the orchestrator and again here (section 15, "Round-1 amendment"). **Rulings:** finding 1 (stop rules; P2, ordinary, regression): repaired (D16; P-18d, P-18e, P-18g; tests 46, 47, 50). Finding 2 (teardown; P2, ordinary, regression): repaired by option (a), the gate's own supervisor and `_ProcessTreeGuard` loaded through the existing `_load_sibling`, ranked above (b) a descendant snapshot plus liveness check (racy, reports without preventing) and (c) a recorded limitation (a leaked test process outlives the released gate lock) (D17; P-18c, P-18e; test 48). Finding 3 (store writers; P2 as filed): the defect as stated is rejected: it needs two writers at once, and the only supported writer runs under `nightly.lock` (`publish` also under the gate lock); its worst case with `MAPS_KEPT` at least 2 is a still-valid older vouch, and a missing map is refused (fail-broad), so no property of section 12 breaks. The unstated premise is repaired as text (D20; P-20a) and recorded as S2b-R3 with its re-check trigger. Finding 4 (no identity recheck; P2, pre-existing in the CLI, carried into vouching): repaired by the end recheck (D18; P-18f, P-18g; test 50); the make-and-undo residue is S2b-R4. Finding 5 (hook install fails open; P2, injected-only, regression): repaired, as every regression is (D19; P-19a to P-19c; test 49). Finding 6 (stale text; P3): repaired (P-18a, P-18b). Counts now: 53 edits (29 + 11 + 11 + 2), 50 test functions, 72 mutation rows. **Measurement:** P-18c to P-18g and P-19 are on the capture path (section 9 clauses (a) and (b)), so the measurement of record moves to the round-1 repair commit; the stopped run on `bbb5db30` had not begun a capture. Not verified in this call: the blobs after P-18 to P-20 (the orchestrator's oracle), the venv launcher's child process on this host (the Builder's witness), and no test was run.
- 2026-12-02: Revised by: `claude-architect` (round-2 review repairs); prompt-only, on M3 `c96c654b`, after the round-2 delta review (gpt-6.1-sol) returned BLOCKED with five findings, each verified by execution and reproduced by the orchestrator on M3 (it also measured the walk's cost and CPython's silent refusal). **Design check:** holds. The three repeated mechanisms (the stop loop, the install guard, the store binding) shared one cause, a guarantee inferred from the absence of an error (a walk assumed short, a registration assumed made because nothing was raised, a file assumed unchanged between two reads); each repair now verifies by effect (the walk runs the same checks inside it, the hook must answer an event, the bytes used are the bytes checked). No finding traces to a contract choice that another design would avoid. **Rulings:** finding 1 (P2, ordinary): repaired, in-walk checks every 1,000 entries plus `os.scandir` entry sizes (D16; P-21a, P-21b; tests 53, 54; test 47's stub); a walk-time budget and a second supervising thread rejected. Finding 2 (P2, ordinary, regression of P-18g): repaired, the after-analysis check moves inside the scratch context, the checkout recheck stays after it (D16; P-21c; test 51). Finding 3 (P2, injected-only, contradicts P-19c's guarantee): repaired by a hook-observed acknowledgement through the existing exit-86 path; `start` stays first (D19; P-23a to P-23d; test 52). Finding 4 (P2, injected-only, contradicts property 2): repaired, one read per file between check and use on both the reader and `publish`, and write-once stored names (D21; P-22a to P-22d, P-24b to P-24d; tests 55 to 57); `parse_map` also maps non-UTF-8 bytes to `map-missing`, where `load_map` raised (test 58). Finding 5 (P3, regression of P-20a's text): repaired as text, the true worst case (a restored vouch can name a pruned map: selection refuses) in the docstring, D20, property 14 and S2b-R3; retention is not a guarantee, so nothing is serialized (P-24a). **Sibling sweep** over the S2b diff, four classes: blind spot 18 (siblings repaired: `publish`'s two double reads and the stored-name overwrite; everything else holds, with the reason). Counts now: 68 edits (29 + 11 + 11 + 15 + 2), 58 test functions, 87 mutation rows. **Campaign:** rows M28, M36, M37, M57, M60, M65, M66 and M69 rerun on the round-2 repair commit with M70 to M84; every other M3 row carries (section 7). **Measurement:** P-21 and P-23 are on the capture path and P-21 changes F3's and F4's samples; no capture had started, so the measurement of record moves to the round-2 repair commit (section 9). Not verified in this call: the blobs after P-21 to P-24 (the orchestrator's oracle); no test was run.
- 2026-12-02: Revised by: `claude-architect` (A5, test-only), on M3 `c96c654b`, after the M3 campaign (72 of 72 S2b rows KILLED; P2a 17 of 17) reported three killer findings, each in a test. **Rulings:** M4 (the named `4[outside]` passes under the mutant: its path is shorter than `root + os.sep`, so the slice is empty): re-attributed to `4[sibling-prefix]`, which failed deterministically on M3 (`'sibling/docs/a.md' == None`); test 4's spec now names both ids as built. M25 (test 21 passed under the mutant: `[1]` makes the `[` cut remove the phase suffix): repaired, test 21 gains the unparametrized context `tests/test_a.py::TestK::test_y|setup` (under the mutant its key reads `...test_y|setup`); a repair rather than re-attribution to 26, because 26 is a 450 s planted capture and a cheap in-process test should own a pure function's row. M61 (`46[before-launch]` killed 5 of 6: the 0.2 s poll can kill the launched child before it writes the marker): repaired, a `subprocess.Popen` spy that must record zero calls (no process starts in the case, so it cannot race under #1967's watch); `46[after-exit]` also kills it (the charge stub's first `CALM` reaches the after-exit check) and is now listed. Sections 6 (tests 4, 21, 46) and 7 (M4, M25, M61, the A5 paragraph) changed; no production block, expected blob, test number or row count changed. Rerun: section 7, "A5". Evidence read here: `scripts/select_tests.py:579-595` (`context_for_node`, the `[` cut), `:2744-2749` (the call M25 mutates), `:2537-2541` (check before `subprocess.Popen`), `:2222-2234` (`_load_sibling`); `scripts/_capture_audit.py:152-169` (`relative_path`); `scripts/run_test_gate.py:4` (`from __future__ import annotations`; every `Popen` use is in a function or annotation); `tests/test_ad1391_map_capture.py:501-503` (both ids), `:904-919` (test 21), `:1894-1950` (test 46). No test was run.
- 2026-12-02: Revised by: `claude-architect` (A6, round-3 review repairs), on M4 `40d7c803`, after the round-3 delta review (gpt-6.1-sol) returned BLOCKED (three findings and one clarification, each re-run by the orchestrator with its premise asserted) and the round-three brake ruled **continue** (`Design: holds`; recorded on #1968, comment 7360174166). **Rulings:** finding 1 (P3, ordinary, regression: a removed file counted from the listing's cached size): repaired, each size read fresh with `os.lstat` (P-25a; test 59; rows M85, M86). Finding 2 (P3, injected-only, regression: a listing error escaped): repaired by going back to `os.walk`, whose own handling skips the directory (P-25a; test 60; rows M74, M85). Finding 3 (P3, ordinary scheduler dependence): repaired, tests 47 and 54 hold their clocks (P-26e, P-26i) and every test that starts a child under a 120 s bound is marked `process_timing` (P-26a to P-26d, P-26f, P-26g). The clarification (junction parity): the brief's old-total parity holds for ordinary files and directories; links and junctions follow P-21a (not followed), and P-25a prunes junctions because `os.walk` on 3.12 descends them (test 61; row M87). The check after each directory's subdirectories gains a case and a row (53[directories]; M88). M70, M73 and M74 rewritten for the new walk. **Sibling sweep** (section 16, item 19): three classes (hand-done operations, cached or earlier-read metadata, time-bound tests); repaired are the walk, the two clocks and the six unmarked tests; everything else holds with its reason, and `prune`'s post-vouch `OSError` is recorded (a less accurate status, never a wrong map). Text corrected: D16, property 6, blind spots 13 and 14, criteria 6 and 10, section 7's round-2 claim that a junction needs privileges. Counts now: 80 edits (68 + 12), 61 test functions (164 collected), 91 mutation rows. **Campaign:** rows M60, M70 to M74 and M85 to M88 rerun on M5; every other row carries (section 7, "A6"). **Measurement:** P-25a (clause (b)) and the markers (clause (d)) are repeats; the measurement of record is taken on M5 (section 9, "Names after the round-3 repairs"). Not verified in this call: the blobs after P-25a to P-26j; no test was run.
- 2026-12-02: Revised by: `claude-architect` (A7, round-4 review repairs), on M5 `fa4ab8cb`, after the round-4 delta review (gpt-6.1-sol, agent `1cd028fd`) returned BLOCKED on R4-1 and R4-2 with R4-3 to record, and the second brake (23:09Z, `Design: holds`) ruled **continue to round five, the last round under this brake** (recorded on #1968, comment 7361698328). **Round 4's outcome:** R3-1, R3-2 and R3-4 resolved; R3-3's named cases resolved, its sweep incomplete (R4-1). **Rulings:** R4-1 (P3, ordinary scheduler dependence; the timeout predates the delta): repaired, test 43's helper joins without a deadline and a hang is left to `timeout = 180` (P-27a); test 43 stays unmarked (table B; a marker would move six nodes into pass 2); item 19 (c)'s row credited the join to test 42 and is corrected. R4-2 (P3, injected-only, regression of the stated bound): **the claim is corrected and the walk is unchanged** (P-27b to P-27f, comments and docstrings only; D16, D12, property 6, criterion 6, blind spot 14, section 9, item 18 (i)): `os.walk`'s link test on each subdirectory runs between yields (`Lib/os.py:425-432`), where no caller can check, so "1,000 entries plus one directory's listing" could not be made true without writing the walk by hand again; the true bound is at most 1,000 file measurements and 1,000 counted entries plus one directory's subdirectory names between two checks, plus the listings, junction tests, link tests and failed attempts no check can interrupt. Test 62 pins the order the bound relies on (one listing, the check, then the link tests) and the premise that the link tests and listings follow with no call between; rows M89 (a check judged only after `os.walk` resumes) and M90 (`>` for `>=`) are killed by it. The brake's "fails if the check moves after the file loop": that move within one iteration has no row. R4-3 (P3 as filed, reading only): recorded with no code change: the brief asked for more parity than D16 requires; file links are measured with `os.lstat` as themselves, a deliberate change from M3's `Path.stat()`; native file-link behaviour is unverified because this host refuses to create symlinks, a retained assumption (D16). **Sweeps** (section 16, item 20): table A lists every stop-latency, check-interval and walk-cost claim with each call on its path and its pin, and retires five wordings; table B widens the wall-time sweep: one unmarked verdict (`:1758`, repaired), nothing for `perf_counter`, `time.time()`, `datetime.now`, `communicate(timeout`, `wait_for`, `.get(timeout`, `.wait(`, `Event`, `Barrier` or `Queue`, and T-1's host-state dependence (92% commit charge) recorded as another class. Counts now: 87 edits (80 + 7), 62 test functions (166 collected; 144 in pass 1, 22 in pass 2), 93 mutation rows. **Campaign:** rows M54, M55, M56, M58, M88, M89 and M90 rerun on M6; every other row carries (section 7, "A7"). **Measurement:** P-27b to P-27f are text-only (clause (b), docstrings ruled with comments) and P-27a and P-27g are clause (d); the measurement of record is taken on M6 in any case (section 9, "Names after the round-4 repairs"). Not verified in this call: the blobs after P-27a to P-27g; test 62's run time and counts; no test was run.
- 2026-12-03: Revised by: `claude-architect` (A8, round-5 review repairs, text only), on M6 `221b5022`, after the round-5 delta review (gpt-6.1-sol, agent `63eeb223`) returned BLOCKED on R5-1 and R5-2, two contract sentences each shown false by execution, and the third brake (00:13Z, `Design: holds`) ruled **continue to round six, the last round, text only** (recorded on #1968, comment 7363002982). **R5-1:** section 9's F4 sentence and its paragraph's lead corrected: test 62's directory trees are outside the scratch, its two nodes add collection records inside it (the reviewer's component figure, +404 bytes), and F1 and F4 are measured on M6. **R5-2:** table A's row A7 and the round-4 Absence entry narrowed to a controller without instrumentation, with the inherited hook's ignored callback and the enumeration behind it. **Sweep:** each sentence A6 and A7 added that claimed an absence, an invariance or no change was deleted, or now cites an executed figure or an enumeration (section 15, "Absence Verified: A8"). Section 5's blocks are not edited: their REPLACE text is M6's code. M6 stays the candidate and the measurement of record (section 9 clause (b)).
- 2026-12-03: Revised by: `claude-architect` (A10, S2b-T), on A9 `6bfa5014` (code M6 `221b5022`), after measurement run 1 on M6 was red in pass 1 on two unmarked timing tests and the fourth brake (01:50Z, `Design: holds`) ruled **split** into S2b-T and S2b-F (recorded on #1968, comment 7364818012). **Added:** Section 5R5 (P-28a and P-28b, one `process_timing(reason=...)` mark each); section 3's "S2b-T" paragraph (M7 replaces M6 as the candidate; the measurement of record is run 2 on M7); acceptance 10's A10 sentence. **Changed:** section 9's carry list (nine paths; clause (d) names the two files and the advance ruling on `reason=` text); the four M6 sentences of section 9's A7 paragraph, now M7; section 11's scope check (14 paths; M7's two). The freeze rules belong to S2b-F, after run 2.
- 2026-12-03: Revised by: `claude-architect` (A12, S2b-T round 3), on A11 `a38def6b` (code M7 `0529455a`), after measurement run 2 on M7 was red in pass 2 on the BF-850 budget test under coverage, and the Architect's ruling of 04:06Z (`Design: holds`). **Added:** Section 5R6 (P-29a to P-29d: the test's tracer-aware budget, `CAPTURE_TIMEOUT_SECONDS` 4500.0, the nightly page's "up to 75 minutes more"); row M91 and section 7's "A12" paragraph; section 3's "S2b-T round 3" paragraph; section 9's "Names after A12"; acceptance 10's A12 sentence; a Verified entry. **Changed:** section 9's design citation, sampler length (960 samples), stop-rule figure (4500 s), rerun window (80 minutes) and the round-4 paragraph's M7 sentences; section 10's time-limit row (the rule and the task's time limit) and R-1's figures paragraph; R-1's "75 minutes"; section 11's scope check (M8's three paths; the launcher test from step 9); acceptance 10's row count (94); two section 16 rows without "3600 s". **Deleted:** section 10's D-2 sentence. The other freeze rules belong to S2b-F, after run 3.
- 2026-12-03: Revised by: `claude-architect` (A14, S2b-F, the freeze), on A13 `636d5c80` (code M8), after measurement run 3b on M8 was green (#1968 comment 7369686062). **Added:** Section 5R7 (P-30a to P-30h: the constants, test 23's cases, the task's 8-hour limit and the launcher test's pins); section 3's "S2b-F" paragraph; section 9's "Names after A14"; section 10's frozen table with its arithmetic, re-pins, F11 ruling (S2c needed, a follow-up after the week of nights) and R-1 paragraph; acceptance 10's A14 sentence; a Verified and an Absence Verified entry. **Changed:** D12's workers sentences; section 6's test 23; section 9's precondition 4, its "never" sentence, the command's worker count and the charge-limit outcome (the ruling of 2026-12-02); R-1's workers and scratch figures; section 11's scope check (15 paths, step 9's nine). **Decided here:** the 3-worker tier of the 2026-12-02 rule is dropped (the uncovered suite takes 4,524 s at 3 workers, over the 4,500 s limit); run 3a sets no figure. **Deleted:** section 10's provisional rules and its conditional R-1 paragraph.
