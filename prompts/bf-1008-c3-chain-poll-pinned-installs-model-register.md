# #1905 C3 (BF-1008 residual findings F2, F3, F9, F15, the facts of F14) with the records of the F8 and F12 evidence runs: the chain test's poll, the installs outside uv.lock, soupsieve 4 in crew scripts, the model-weight register

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (amendment 1: row F12-R1, Chroma's fallback model in F14, BF-1037 builds first)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (amendment 2: re-anchored on `f87a132b`, the merge of B4a; F12-R1 recorded as outcome A; the Captain's F14 decision of 2026-12-02 built in: the three dispositions filled, face identity off by default (P-25 to P-28 and two regenerated files), F14 closes in C3; one false blind-spot claim corrected)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment 3: #1968 F1, the pytest-asyncio floors, repaired in passing per ruling s6followup, #1968 comment 7400697571: Section 5b, P-29 to P-32 and L-1, rows C3-M30 and C3-M31; the build order of 2026-12-04, after BF-1038)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment 4: F8 recorded as done, #1905 comment 7379953424; its procedure leaves the build path and its text, the rows script included, stays as the record; the #1967 flake pull request #2044 has merged)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment 5: the three contract defects c3-m1 found: P-6's lock test releases its writer at the first locked read, not after a fixed hold; G-C expects the facade baseline's three digests; P-22 and W-D1 accept uv's own header; P-20 and P-21 carry W-L's measured line numbers; the ledger test runs after the regeneration)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment 6: two consumers of the default flip that the contract did not list, found by the gate's preflight after review round 1: the AD-1185 config-profile manifest freezes `perception.identity_resolver_enabled` and its census moves (P-33, P-34); the AD-1152 default-off golden names the changed default (P-35) and its two digests are refreshed by measurement (G-D); rows C3-M32 and C3-M33; a second commit)

**File in the repository:** `prompts/bf-1008-c3-chain-poll-pinned-installs-model-register.md`. Batch **C3** of #1905, per the Architect's ruling of 2026-12-02 (`consult-next`, row 3): C3 (F2, F3, F9, F14 facts, F15) + F8 (done 2026-12-03 as an evidence run, section 6; amendment 4), built **after B4a** (#1968 S2b + P2a) and **after BF-1037** (#2029) merge. F12 joins as the evidence row F12-R1 (the Architect's ruling of 2026-12-02 18:21Z; route chosen in amendment 1).
**Status:** built as `c2e73ac7` (one commit on `e54b2a6c`; its mutation rows killed; review round 1 found nothing). Amendment 6 (2026-12-04): the preflight's `check_config_profiles.py --check` refused the candidate, so a repair commit (P-33 to P-35, G-D; step C3-8a) follows it before the gate. Earlier: ready to build (amendment 5, 2026-12-04: c3-m1's three contract defects repaired, section 16; amendment 4, 2026-12-04; F8 done, #1905 comment 7379953424, so the build path holds no evidence run): the build after the #1967 flake pull request (#2044, merged 2026-12-04, merge `5d6828bb`) and BF-1038 (#2040), per the Architect's order of 2026-12-04 (#1905 comment 7401539004); BF-1037 (#2029), batch B4b and S6 have merged (amendment 2: the next build after BF-1037 merges, per the order ruled at 11:12Z on 2026-12-03: #2029, then C3 alone, then B4b = S3b + S5; the later order puts B4b, S6, the flake pull request and BF-1038 first). The orchestrator re-runs the SEARCH oracle for P-25 to P-28 (new in amendment 2) and on the post-#2029 base for all blocks. **Owning issue:** #1905. **Number:** none allocated (BF-1008 follow-up batch; no new AD or BF is needed: section 2 says why for F3). Commit and PR text say `Refs #1905` and use no release word: `fix`, `close`, `resolve` never appear, even inside another word (`fixture`, `prefix`, `closed`, `closure`), and no path holding those letters is named there. Suggested commit subject (the orchestrator writes the real one): `#1905 C3: chain-test poll, pinned installs outside the lock, model register facts (Refs #1905)`.
**One slice, one gate, two commits** (amendment 6: the reviewed candidate `c2e73ac7`, then the repair commit of P-33 to P-35 and G-D). The candidate is small enough to review whole (about 18 files: three new, three generated, three under `src/`; amendment 6 adds three).
**F14** is built here **whole** (amendment 2). The Captain decided on 2026-12-02 (#1905 comment 7353462274): keep the embedding model and record its facts; make face identity opt-in (the code default of `PerceptionConfig.identity_resolver_enabled` becomes `False`; **`config/system.yaml` is not edited**: the Captain's vessel keeps face identity on); correct the false Apache-2.0 claims for the facenet weights in `THIRD_PARTY_LICENSES.md` and in `src/probos/perception/identity.py`'s docstring. "With this, F14 no longer waits on the Captain and can close in C3." Each model entry's `- Disposition:` line now carries the decision (P-20, P-21); P-25 to P-28 build the opt-in default. Chroma's fallback model, which the decision does not name, gets the embedding model's disposition (section 2, F14; overrulable, reported to the Captain). The replacement study is AD-1419 (#2030, comment 7355999802); it changes nothing here. #1905 can close once C3 has merged and its items are ticked (section 8); F8's comment is already posted and F8 is ticked (amendment 4).
**F8** was an evidence run (section 6). **Done (amendment 4): as expected**, recorded in #1905 comment 7379953424 (2026-12-03 13:31Z; run 13:27-13:29Z by the orchestrator at `origin/main` `54505c33`, uv 0.10.9, the rows script's sha256 `ECAA93A50A57AEB65401B09F6E58D3E00008B2E808D81F3D3506B212E11122A2`). F8 is ticked in #1905's body with a sub-bullet citing that comment (read 2026-12-04). No repository line changed. Nothing is re-run; section 6 keeps the procedure and the script as the record of what ran.
**F12** is the evidence row **F12-R1** (section 6): huggingface-hub's download lock on Linux with `flock` answering `ENOSYS`, run on a GitHub-hosted `ubuntu-latest` runner from a scratch branch that is never merged and is deleted after the run. It changes no file of this batch and uses no resource of the Captain's host, so it may run at any time, before C3's build included. **Done (amendment 2): outcome A**, recorded in #1905 comment 7356181416 (2026-12-02 19:26Z; Actions run 46950236267, scratch commit `be88974ffebe92a3320b6c999d454c89f1829d09`, branch deleted), and F12 is ticked in #1905's body with a sub-bullet citing that comment (read 2026-12-03). Nothing is re-run; section 6 keeps the row as the record of what ran.

**Base:** `origin/main` `f87a132bbfe59497c4650d73a7c2e75e8dde15f8` (the merge of PR #2035, batch B4a; amendment 2). Amendment 1 was drafted at `374c7d614e5efd871bc7d0e59d6b96177f03245b` (the merge of PR #2028, C2). Between the two, `git diff --stat 374c7d61 f87a132b` names 36 files (B4a's scripts, tests and docs, and AD-1378 S2b, PRs 2032 and 2033, merged into B4a); of the files C3 edits or cites, only the two trackers changed, and their `#1905 C2` heading lines moved to `PROGRESS.md:60` and `DECISIONS.md:77` (section 13). The orchestrator's SEARCH oracle at `f87a132b` (2026-12-03) applied P-1 to P-24 cumulatively, each SEARCH exactly once, and every resulting `.py`, `.yml` and `.json` parsed. Amendment 2 left every SEARCH of P-1 to P-24 as it was, changed the REPLACE text of P-20, P-21 (the disposition lines), P-22 (one assertion and one docstring line), P-23 and P-24 (the F14 and scope text), and added P-25 to P-28; the oracle runs again for those. A SEARCH that does not match exactly once is a hard stop. Amendment 3 (2026-12-04) was drafted at `1dda87fb` (the merge of S6, PR #2042): P-29 to P-32 were read there, and the orchestrator re-runs the oracle on the post-BF-1038 base for every block (the trackers' anchors P-23 and P-24 included).

**BF-1037 (#2029) builds before C3; its effect on C3 is none** (amendment 2). As staged on 2026-12-03 (the orchestrator's report; not read in this call) it changes `ui/package-lock.json`, `PROGRESS.md` (a new entry at the top, above the AD-1378 S2b entry), the AD ledger pair and its own contract, and not `desktop/`, `.github/dependabot.yml` or `tests/test_bf1008_dependabot_config.py`. No SEARCH of C3 names a line it changes (P-23 anchors on the `#1905 C2` line), and C3-7 regenerates the ledger pair. If #2029 as merged touches any file a C3 block edits, the oracle on the post-#2029 base decides; the contingency below stands. Amendment 1's text: its S1 changes only `ui/package-lock.json`; its S2, if built, changes `desktop/package-lock.json` and possibly `desktop/package.json` (an npm `overrides` entry). **C3's blocks touch none of those three paths.** C3 does touch two files next to them: `.github/dependabot.yml` (P-15, P-16; P-16's SEARCH is the four lines of the `desktop-security` group) and `tests/test_bf1008_dependabot_config.py` (P-17 to P-19; P-19 asserts that no entry but uv's has an `ignore` key). BF-1037's issue plans no edit to either. If its S2 ruling adds anything to the `/desktop` entry of `dependabot.yml` (an `ignore` rule, a group change) or edits that test, the oracle at the post-BF-1037 base is a hard stop for the Architect, who re-anchors P-16 and re-rules P-19's assertion against the new entry. A merge of BF-1037 that changes only the three npm paths needs nothing here.

**Estimated tests:** `tests/test_bf1008_c3_pinned_installs.py` **25** (new); `tests/test_bf873_event_log_chain_concurrency.py` **+3** (`TestChildRowPoll`); `tests/test_bf1008_dependabot_config.py` unchanged in count (one test renamed); `tests/test_ad815d_cowork_base.py` unchanged in count; `tests/test_ad742b_face_embedding_identity.py` unchanged in count (one test's expected default flips, P-28); `tests/test_ad1391_selected_gate.py` unchanged in count (one test gains an assertion, amendment 3).
**Line endings:** every edited file is `i/lf w/crlf` (`git ls-files --eol`; amendment 2 adds `src/probos/config.py`, `src/probos/perception/identity.py`, `src/probos/startup/finalize.py`, `tests/test_ad742b_face_embedding_identity.py` and the two generated docs, all `i/lf w/crlf`; amendment 3 adds `pyproject.toml`, `uv.lock`, `docs/development/contributing.md` and `tests/test_ad1391_selected_gate.py`, all `i/lf w/crlf`; amendment 6 adds `docs/development/config-profiles.yaml`, `tests/test_ad1152_agentic_correlation.py` and `tests/fixtures/ad1152_agentic_off_golden.json`, all `i/lf w/crlf`). Blocks are LF; match after normalising. Block text is ASCII except one SEARCH line in P-11, which carries the Dockerfile's own U+2014 (em dash), copied as it is.

---

## 1. Problem

- **F2** (reach: injected-only, CI load). `test_second_process_appending_keeps_chain_verifiable` polls for the child's rows through its own inner `_child_rows` (`tests/test_bf873_event_log_chain_concurrency.py:391-396`), on the EventLog's connection, whose busy_timeout is `_CHAIN_BUSY_TIMEOUT_MS` (`src/probos/substrate/event_log.py:75`, set at `:547`). `EventLog.start()` (`:541-550`) and `default_factory` set no journal mode, so SQLite's rollback journal applies: a reader cannot take SHARED while a writer holds PENDING or EXCLUSIVE. The child appends in a loop (`:56-59`). Once in batch A's CI (PR #1908, run 46226755232) the barrier-1 poll (`:418`) raised `sqlite3.OperationalError: database is locked`. No production path is involved: the failing read is the test's own polling query.
- **F3** (reach: only where the operator built the image). `docker/cowork-base/Dockerfile:43-67` pins sixteen Python packages inside one `RUN pip install`, `Pillow==10.4.0` among them (`:53`). The image is the default container of TaskSessions (`src/probos/security/container_sandbox.py:81`, `probos/cowork-base:latest`); nothing in `.github/` builds it, and without it the sandbox answers "image not found" (README, Honest-degrade). The pins are outside `uv.lock`, and no Dependabot entry watches the directory (`.github/dependabot.yml` lists `/`, `/ui`, `/desktop`), so no alert ever names them. Not assessed: what a TaskSession decodes with Pillow inside the container.
- **F9** (reach: ordinary for a crew script that uses the changed selectors; P3). `run_python`'s description advertises `beautifulsoup4 (HTML parsing)` (`src/probos/tools/code_execution_tool.py:162`, rendered at `:376-381` as "Also available for working with data on the way there: ...") to any agent offered the tool. Execution is off by default (`ExecutionConfig`, `src/probos/config_models/operations.py:250-256`); whether the Captain's vessel enables it was not read. The sandbox runs on the vessel's interpreter (`code_execution_tool.py:135`), whose soupsieve is 4.0: the lock (`uv.lock:4157-4158`) and the vessel's environment (`soupsieve-4.0.dist-info`) agree. What a script now sees is in section 2, F9.
- **F14** (reach: ordinary, a record gap with no runtime effect; P3). `THIRD_PARTY_LICENSES.md:135` states the facenet weights are distributed "under Apache License 2.0", which no source read supports, and the register has no entry for `multi-qa-MiniLM-L6-cos-v1` (`src/probos/knowledge/embeddings.py:29`; `embedding_model`, `src/probos/config.py:855`), nor for `all-MiniLM-L6-v2`, the model of Chroma's `DefaultEmbeddingFunction` that `get_embedding_function` loads when the first model cannot be loaded (`embeddings.py:197-203`; chromadb 1.5.8 `api/types.py:952`, `:965` call `ONNXMiniLM_L6_V2`, whose `MODEL_NAME` is `all-MiniLM-L6-v2`, `onnx_mini_lm_l6_v2.py:38`). The policy (`THIRD_PARTY_LICENSES.md:81-83`) says weights are checked on their own. Amendment 2: the same false claim is in `src/probos/perception/identity.py:10-13` ("Pretrained weights distributed by timesler/facenet-pytorch under Apache-2.0"), and face identity is on by default (`identity_resolver_enabled: bool = Field(default=True,`, `src/probos/config.py:2354`), read at startup through `getattr(_perception_cfg, "identity_resolver_enabled", True)` (`src/probos/startup/finalize.py:6959`). The tracked `config/system.yaml:1790` sets it `true`.
- **F15** (reach: injected-only, a compromised or yanked release; P3). `.github/workflows/docs.yml` runs `pip install mkdocs-material` with no version (`:24`) in a job with `permissions: contents: write` (`:10-11`), then `mkdocs gh-deploy --force` (`:27`). No pin of mkdocs-material or its dependencies exists in the repository (section 14).
- **F8** (reach: none on the vessel today). Batch C's smoke rows for the `crew-tools` extra (`pyproject.toml:136-156`: pdfminer.six `:147`, markdownify `:151`, markitdown `:152`) skipped under both interpreters because neither has the extra; the vessel's environment has no pdfminer, markdownify or markitdown distribution (section 14). Amendment 4: verified at the locked versions in scratch interpreters, with no repository change (#1905 comment 7379953424).
- **F12** (reach: injected-only, a filesystem whose `flock` is unavailable; P3). huggingface-hub 1.13.0's `WeakFileLock` (`huggingface_hub/utils/_fixes.py` L77-123) builds `FileLock(lock_file, timeout=..., mode=0o664)` (L90) and falls back to `SoftFileLock` itself only on a `NotImplementedError` whose text holds `use SoftFileLock instead` (L104-110), a text filelock 4.2.1 does not contain (batch E's row R7). Read on Windows in this amendment (the vessel's installed 4.2.1, pure Python; the non-Windows branch is `_unix.py` L28-212): filelock now falls back by itself. `_acquire_native` returns the descriptor when the flock raises `OSError` with `errno == ENOSYS` (`_unix.py` L104-106), and `_switch_to_soft_lock` (L161-179) warns `flock not supported on this filesystem, falling back to SoftFileLock` and turns the lock into a `SoftFileLock` (L195-203), unless the caller set `fallback_to_soft=False` (default `True`, `_api.py` L370; documented as "the historical fallback", L781-783), `preserve_lock_file` or `on_acquired`; huggingface-hub sets none of them. So the hub's own branch looks unreachable and harmless, but nothing has run it: on Windows `FileLock` is the Windows lock and `UnixFileLock` is a stub that raises a bare `NotImplementedError` (`_unix.py` L17-26), so the run needs Linux. The Captain's host has no Linux runtime (no WSL, no Docker; the orchestrator's check of 2026-12-02 18:55Z). The run is row F12-R1 (section 6).

## 2. Solution and decisions

| Finding | Decision and change |
|---|---|
| F2 | **Tolerate in the poll, not in EventLog** (the issue's direction). The two inner helpers become module-level `_child_rows(db, after_id)` and `_await_child_row(db, after_id, why)`. `_child_rows` returns `None` when the read raises an error `_is_database_locked` (production's own matcher, `event_log.py:119-126`) recognises, and re-raises any other error. `_await_child_row` reads again until a row lands or a 60 s deadline passes (the old poll: 600 reads 50 ms apart, about 30 s; a locked read now also spends its whole busy_timeout (on the Windows host about 1.6 to 2.7 times it, measured 2026-12-04), so the bound becomes a deadline), and returns how many reads met a lock. `TestChildRowPoll` holds `BEGIN EXCLUSIVE` from a second connection until a read has met it (a spy on `_child_rows` releases the writer at the first locked read, so the case does not depend on how long the platform's busy handler takes to give up; amendment 5) and shows the poll reaches its row with at least one locked read; a non-lock error propagates; the deadline fails the premise. `test_second_process_cannot_read_the_chain_tail_while_we_hold_reserved` uses `_await_marker`, not the poll, and is not changed. Claimed: a lock longer than one busy_timeout no longer fails the test's own poll. Not claimed: a reproduction of the CI failure (none was made), or any change to how EventLog reads under contention. |
| F15 | **Hash-locked install.** `docs/requirements.in` holds the one direct requirement, `mkdocs-material==9.8.2` (the newest release on PyPI on 2026-12-02; `requires_python >=3.11`, and the job uses 3.12). The Builder generates `docs/requirements.txt` with `uv --no-config pip compile docs/requirements.in --universal --python-version 3.12 --generate-hashes -o docs/requirements.txt` (never by hand). The job runs `pip install --require-hashes -r docs/requirements.txt`: in hash-checking mode pip requires hashes for all requirements and all dependencies, and every requirement pinned with `==` (pip at tag `25.3`, `docs/html/topics/secure-installs.md` L32, L38, L42; `--require-hashes` forces the mode, L48). `docs.yml`'s `paths` gain `.github/workflows/docs.yml`, so a change to the workflow itself, C3's merge included, runs it. The job keeps pip and adds no setup-uv, so C2's lock guard accepts it (its planted case `a-workflow-without-uv-needs-no-env`, `tests/test_bf1008_c2_ci_workflows.py:198`). Claimed: the job installs only hashed, exact pins. Not claimed: setup-python's own pip and the runner image, which stay as they are. |
| F3 | **Track it; refresh later. No AD now.** The sixteen pins move unchanged from the Dockerfile into `docker/cowork-base/requirements.txt`, which the Dockerfile copies and installs. `.github/dependabot.yml` gains a security-only `pip` entry for `/docker/cowork-base` (and one for `/docs`, F15), each with one group in the shape of the existing three. No version changes. A refresh needs a Docker build and the image's slow smoke test, which neither the gate nor CI runs, so it waits for the first Dependabot pull request there; that pull request is queue input like any other (`.github/dependabot.yml:5-6`), built and smoke-tested by hand, never merged on CI alone, and the orchestrator files the AD for it then. The README's pin table becomes a pointer to the file (one place to change a pin). Claimed: the cohort's pins are in a file Dependabot reads for this directory. Not claimed, checked after the merge (section 8): that GitHub's dependency graph lists the file and raises alerts for it. Expected visible effect after the merge: new open Dependabot alerts on `docker/cowork-base/requirements.txt` (Pillow 10.4.0 at least). They are the record, not a regression. |
| F9 | **Accept; no description change, no test.** What a crew script sees with soupsieve 4.0: a `:has()` with a combinator inside it or nested in another `:has()` raises `SelectorSyntaxError` unless the script passes `flags=soupsieve.NOSTRICT` (soupsieve changelog at tag `4.0`, `docs/src/markdown/about/changelog.md` L143-146, the 3.0 entry); the contents of `template` and `iframe`, and the matches of `:checked`, `:required`, `:disabled` and `:enabled`, change as that file's 4.0 entry lists (L9-22, L35-37, L48-50, L98-100), several of them stated there as matching a browser. Why accept: the loud case raises inside the script, and `run_python` returns the script's stderr to the agent (`code_execution_tool.py:439`, `:849`), so the agent can rewrite the selector; the description names libraries and purposes, not versions, and a version caveat would be paid on every call for a rare form. What changes this: a crew run that fails on one of these forms (a `SelectorSyntaxError` in a tool trace); then the note goes into the description, guarded by `tests/test_bf726_sandbox_description_matches_reality.py`. F8's `soupsieve_has` row recorded what a script sees: `SelectorSyntaxError` without `NOSTRICT` and one match with it under soupsieve 4.0 (#1905 comment 7379953424), so F9's premise holds. |
| F14 | **Amendment 2: the Captain's decision (2026-12-02, #1905 comment 7353462274), built whole.** **Amendment 6: the default flip's two pinned consumers.** The AD-1185 manifest (`docs/development/config-profiles.yaml`) requires every default-False boolean reachable from `SystemConfig` to be classified or frozen. The flag is frozen (P-34), not classified: a `flags:` row needs a kind and promotion evidence, which would decide what may turn face identity on in a supported profile, and the Captain's decision leaves that open. The census follows (P-33). The AD-1152 default-off golden digests the whole default config; the test names the changed default (P-35) and its two digests are refreshed by measurement (G-D), as its own rule (`_DEFAULT_CONFIG_RULE`) requires. (1) Embedding model: kept as the default; its entry records no stated licence, training partly on MS MARCO (non-commercial research data), the unsettled status of weights derived from it, no bundling or redistribution, and legal review before any commercial distribution. (2) Face identity: `PerceptionConfig.identity_resolver_enabled` defaults to `False` (P-25), its description and the facenet entry say what turning it on accepts (no stated licence, a dataset whose download is no longer offered, biometric processing of the people on camera), and finalize's fallback agrees with the default (P-27); `config/system.yaml` is not edited (the Captain's instruction), so a source checkout that loads it keeps face identity on, and the register says so. (3) The Apache-2.0 claims go: P-20 in the register, P-26 in `identity.py`'s docstring. Chroma's fallback `all-MiniLM-L6-v2`, which the decision does not name, gets the embedding model's disposition: it is the same kind of weights with the same MS MARCO question, its card states Apache-2.0, and it loads only when the default cannot (Architect's ruling, recorded as overrulable in the Captain report). `test_each_model_entry_has_one_disposition_line` now also refuses a disposition that still says "pending". The drafted text follows. **Facts now, disposition later** (amendment 1's design; its disposition clause is superseded). The facenet entry's weights line is replaced by statements that each cut to the conclusion this repository depends on (no licence is stated upstream for these weights; the training data's terms) with a pinned source (tag or commit, file, lines) and the read date, and the embedding model and Chroma's fallback model (amendment 1) each get their own entry in the same form. Each entry carries one `- Disposition:` line saying "pending", with an HTML-comment marker the amendment's SEARCH will name. A test requires an entry for each model the vessel loads by name and exactly one disposition line in each. |
| F8 | **Done (amendment 4): as expected, #1905 comment 7379953424, no repository change.** It was an evidence procedure (section 6): two scratch interpreters outside every checkout, one at the lock and one with cryptography 48.0.0 and soupsieve 2.9.1 as the control, both installed from `uv export --locked` with `--extra crew-tools`; four rows; results on #1905. |
| F12 | **An evidence row on a GitHub-hosted Linux runner** (section 6, F12-R1; amendment 1). A scratch branch, cut from `origin/main` and never merged, holds one temporary workflow and the row script; a push to that branch runs it once on `ubuntu-latest` on the locked dependencies (`uv sync --locked`, as `ml-path.yml` does). The script runs `WeakFileLock` three times with `fcntl.flock` untouched, answering `ENOSYS`, and answering `ENOLCK`, and prints one record. The run URL and its log are the evidence; the branch is deleted after. Outcomes A to D (section 6) decide what F12 gets. No ProbOS code changes in any outcome: the hub cache and the data directory are on local disks (the issue's direction). |
| #1968 F1 (amendment 3) | **Repaired in passing; not a #1905 checklist item** (ruling s6followup, #1968 comment 7400697571: C3 is the next BF-1008-kind change, and no follow-up issue is filed). Both dev floors become `pytest-asyncio>=0.23.6`, the first release that passed with pytest 8.2 in the orchestrator's scratch runs (#1968 comment 7387125143). uv 0.10.9 regenerates the lock (D3); only its two specifier lines move, and the resolved 1.3.0 stays. The documented floor follows, and `test_the_run_targets_are_tests_or_one_argument_file` in `tests/test_ad1391_selected_gate.py` pins both declarations (P-32). Claimed: an environment built from the declared ranges cannot pick 0.23.0 to 0.23.5. Not claimed: any change to a locked environment. |

**Heavier designs rejected:**
- F2: a WAL journal or a longer busy_timeout in `EventLog`. Production is not at fault; the issue says leave it.
- F2: a second polling connection with a long busy_timeout. It adds a connection to manage in every exit path for the same effect.
- F15: a bare `mkdocs-material==X` pin. The transitive set (mkdocs, pymdown-extensions, jinja2, ...) would still float in the job that holds the token.
- F15: a pull-request build job for the docs. It widens the workflow; the Builder's local witness (W-D2) and the merge's own push run cover this change.
- F3: refreshing the cohort now. It needs Docker evidence no lane here produces; recorded as the next step instead.
- F3: a hash-locked cohort. It would resolve and fix the transitive set, which is a refresh (a behaviour change for the image), not a move.
- F9: an advertised-library caveat or a canary test of soupsieve's behaviour. See the F9 row.
- F14: deciding the disposition. It is the Captain's (amendment 2: he decided on 2026-12-02; C3 records his decision and builds it).
- F14 (amendment 2): flipping `config/system.yaml:1790` too. The Captain ruled it out (his vessel keeps face identity); the register states the effect instead.
- F14 (amendment 6): classifying `perception.identity_resolver_enabled` with a `flags:` row. It needs a kind, `evidence_to_promote` and `requires`, that is, a ruling on what may arm face identity in a supported profile. Freezing is the manifest's own path for a flag nobody has classified (precedents `fab969dd`, `e54f730d`, `e7b7ee71`).
- F14 (amendment 6): keeping the AD-1152 digest by popping the key in `_off_observation`. The golden's rule allows a pop only for an added field; a changed default is named and the digest refreshed by measurement (`tests/test_ad1152_agentic_correlation.py:54-62`, `docs/development/agentic-event-correlation.md:147-153`).
- F14 (amendment 2): a test over the description's wording or the register's opt-in sentence. Prose pins break on rewording; the default's test (P-28) and the disposition test's "pending" check carry the decision.
- F12: installing WSL or Docker on the Captain's host for one P3 row. It needs an administrator, a reboot and a standing VM on a host whose commit charge already limits the gate; a free GitHub-hosted runner gives the same Linux kernel path.
- F12: a permanent workflow or a test. The row asks what two pinned upstream packages do once; a weekly job would re-ask a settled question, and C2's `ml-path.yml` already reruns the lock's ordinary path on every lock change.

## 3. Operation order and commits

| Step | Who | What |
|---|---|---|
| C3-0 | Orchestrator | F8 (section 6). **Done 2026-12-03: as expected, #1905 comment 7379953424; F8 ticked.** |
| C3-0b | Orchestrator | F12-R1 (section 6). **Done 2026-12-02: outcome A, #1905 comment 7356181416; F12 ticked.** |
| C3-1 | Builder | On the base: P-1 to P-6 (F2). Run `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf873_event_log_chain_concurrency.py -q -n 0 -p no:randomly`: all pass. |
| C3-2 | Builder | P-7, P-8, P-9 (F15). Then witness **W-D1**: generate `docs/requirements.txt` (section 6). Then **W-D2**: install and build in a scratch venv. |
| C3-3 | Builder | P-10 to P-14 (F3), P-15 to P-19 (Dependabot and its test). |
| C3-4 | Builder | P-20, P-21 (F14), then P-25 to P-28 (face identity opt-in), then **G-C** (section 6: regenerate `docs/development/config-reference.md` and `docs/development/config-facade-baseline.yaml`, each only by its script). Then witness **W-L** (section 6): confirm every cited line; correct a line number to the witness's output where it differs (record it). |
| C3-4b | Builder | P-29 to P-32 and L-1 (Section 5b). Run `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_selected_gate.py -q -n 0 -k test_the_run_targets_are_tests_or_one_argument_file`: passes. |
| C3-5 | Builder | P-22 (the new test file). Run the focused command (section 6) without `tests/test_ad1184_ad_ledger.py`, which passes only after C3-7's regeneration: all pass, 25 collected in the new file. |
| C3-6 | Builder | Mutation campaign (section 7), after recording the sha256 of every file the rows mutate. |
| C3-7 | Builder | P-23, P-24; regenerate the AD ledger pair (section 9). `git diff --cached --stat` (stop on an unexpected file or one with more than 200 deletions). Commit with explicit paths, never `git add -A`. Never stage a scratch venv, a `site/` directory or a `.mutbak`. |
| C3-8 | Orchestrator | Consolidated focused check on the frozen candidate; Diff Reviewer (section 10). |
| C3-8a | Orchestrator | Amendment 6, after round 1 and the refused preflight: the oracle emits P-33 to P-35 (and P-23, P-24, whose REPLACE text changed) on `e54b2a6c`; lay them on `c2e73ac7`; G-D (section 6); regenerate and check the ledger pair (section 9); the profile check, the preflight and the focused command (section 6); rows C3-M32 and C3-M33 (section 7); `git diff --cached --stat`, then a second commit with explicit paths; round 2 is a delta review (section 10 (i)). Then C3-9. |
| C3-9 | Orchestrator | Section 8: merge `main` (with B4a), the gate, the PR, CI, the merge, post-merge evidence, the #1905 ticks. |

## 4. Builder: may and may not

**May:** wrap long lines; adjust comment wording, keeping every fact; reorder tests within a file; correct a cited line number in P-20 or P-21 to W-L's output (recorded in the report); replace `2026-12-02` in P-23 and P-24 with the commit's UTC date.

**May not:**
- hand-edit `docs/requirements.txt`; only W-D1's command writes it. The same for `docs/development/config-reference.md` and `docs/development/config-facade-baseline.yaml`: only G-C's scripts write them. Amendment 6: `docs/development/config-profiles.yaml` changes only by P-33 and P-34, never by `scripts/check_config_profiles.py --update-baseline` (it re-renders the whole manifest and rewraps other rows, as `e54f730d`'s diff shows); `tests/fixtures/ad1152_agentic_off_golden.json` changes only at G-D's two digests, by measurement, and is never re-captured.
- edit `config/system.yaml` (amendment 2: the Captain's vessel keeps face identity on; #1905 comment 7353462274), or change a `- Disposition:` text in P-20 or P-21 beyond wrapping. If W-D1 resolves a set that W-D2 cannot install or build, that is a hard stop for the Architect, with the log.
- change `mkdocs-material==9.8.2`, any cowork pin, `_POLL_BOUND_S`, the lock test's release rule (the first locked read), a REJECT label or the planted texts to make a test or witness pass. A mismatch is a hard stop.
- edit `src/` beyond P-25 to P-27 (amendment 2), `pyproject.toml` beyond P-29 and P-30 (amendment 3), `uv.lock` other than by L-1's command (never by hand), `.github/workflows/ci.yml`, `.github/workflows/ml-path.yml`, `tests/test_bf1008_c2_ci_workflows.py`, any file B4a edits (header) except the trackers and the ledger pair, any `THIRD_PARTY_LICENSES.md` entry but facenet-pytorch's weights line and the new section, or any other existing test (amendment 2: P-28's one test in `tests/test_ad742b_face_embedding_identity.py` is an exception; amendment 3: P-32's assertion in `tests/test_ad1391_selected_gate.py` is another; amendment 6: P-35's assertion in `tests/test_ad1152_agentic_correlation.py` is the last).
- run `uv sync`, set `UV_PROJECT_ENVIRONMENT`, or install anything into `D:\ProbOS\.venv`; scratch venvs live outside every checkout.
- write a licence conclusion the cited sources do not state (amendment 2: the disposition lines are the contract's, P-20 and P-21, taken from the Captain's decision).
- commit a mutant, a `.mutbak`, a scratch venv, a `site/` build or a downloaded page.
- create, commit or push any file of row F12-R1 (`.github/workflows/f12-flock-row.yml`, `scratch-f12/`): the row is the orchestrator's, on its own scratch branch.

A SEARCH that does not match exactly once is a hard stop. So is W-L not finding a quoted phrase at its pinned URL.

## 5. Implementation

### Section 1: F2, the poll tolerates a writer's lock (`tests/test_bf873_event_log_chain_concurrency.py`)

**P-1** (imports)

SEARCH:
```
import asyncio
import logging
import sys
import time

import pytest
```
REPLACE:
```
import asyncio
import logging
import sqlite3
import sys
import time

import pytest
```

**P-2** (module-level poll helpers, before the `event_logs` fixture)

SEARCH:
```
        await proc.wait()
        return err, True


@pytest.fixture
async def event_logs(tmp_path):
```
REPLACE:
```
        await proc.wait()
        return err, True


# #1905 F2: how long the cross-process test's poll waits for a child row. The old poll's 600 reads 50 ms
# apart gave about 30 s; a read that meets a writer's lock now also spends its whole busy_timeout (on the
# Windows host about 1.6 to 2.7 times it, measured 2026-12-04), so the bound is a deadline, not a read count.
_POLL_BOUND_S = 60.0


async def _child_rows(db, after_id: int = 0) -> int | None:
    """Child rows past ``after_id``, or None when the read met another writer's lock (#1905 F2).

    events.db keeps SQLite's rollback journal (EventLog sets no journal mode), so a reader cannot take its
    SHARED lock while a writer holds PENDING or EXCLUSIVE. The child appends in a loop; under CI load one
    read on this connection waited out its whole busy_timeout (_CHAIN_BUSY_TIMEOUT_MS) and raised
    "database is locked". For this poll that means "not yet": the caller reads again. Any other error
    propagates.
    """
    try:
        async with db.execute(
            "SELECT COUNT(*) FROM events WHERE category = 'child' AND id > ?",
            (after_id,),
        ) as cursor:
            return [row async for row in cursor][0][0]
    except sqlite3.OperationalError as exc:
        if _is_database_locked(exc):
            return None
        raise


async def _await_child_row(db, after_id: int, why: str) -> int:
    """Poll until a child row lands past ``after_id``; fail the test's premise if none does in time.

    Returns how many reads met a writer's lock on the way, which TestChildRowPoll uses as its premise.
    """
    deadline = time.monotonic() + _POLL_BOUND_S
    locked = 0
    while True:
        rows = await _child_rows(db, after_id)
        if rows is None:
            locked += 1
        elif rows:
            return locked
        if time.monotonic() >= deadline:
            pytest.fail(f"premise: {why} (after {_POLL_BOUND_S:.0f} s, {locked} locked reads)")
        await asyncio.sleep(0.05)


@pytest.fixture
async def event_logs(tmp_path):
```

**P-3** (the inner helpers go)

SEARCH:
```
        vessel = await event_logs("cross_process.db")

        async def _child_rows(after_id: int = 0) -> int:
            async with vessel._db.execute(
                "SELECT COUNT(*) FROM events WHERE category = 'child' AND id > ?",
                (after_id,),
            ) as cursor:
                return [row async for row in cursor][0][0]

        async def _await_child_row(after_id: int, why: str) -> None:
            for _ in range(600):
                if await _child_rows(after_id):
                    return
                await asyncio.sleep(0.05)
            pytest.fail(f"premise: {why}")

        proc = await asyncio.create_subprocess_exec(
```
REPLACE:
```
        vessel = await event_logs("cross_process.db")

        proc = await asyncio.create_subprocess_exec(
```

**P-4** (barrier 1)

SEARCH:
```
            await _await_child_row(0, "child never wrote a row")
```
REPLACE:
```
            await _await_child_row(vessel._db, 0, "child never wrote a row")
```

**P-5** (barrier 2)

SEARCH:
```
            await _await_child_row(last_parent_id, "child stopped writing before our rows landed")
```
REPLACE:
```
            await _await_child_row(vessel._db, last_parent_id, "child stopped writing before our rows landed")
```

**P-6** (`TestChildRowPoll`, before `TestWriteBudgetIsBounded`)

SEARCH:
```
        assert await vessel.verify_chain() == (True, None)
        assert await vessel.count() == 2


class TestWriteBudgetIsBounded:
```
REPLACE:
```
        assert await vessel.verify_chain() == (True, None)
        assert await vessel.count() == 2


class TestChildRowPoll:
    """#1905 F2: the cross-process test's poll waits out a writer's lock instead of failing on it.

    The poll reads through the EventLog's own connection, whose busy_timeout is _CHAIN_BUSY_TIMEOUT_MS. A
    second connection holding EXCLUSIVE for longer than that makes a read raise "database is locked",
    which is what failed once in batch A's CI.
    """

    async def test_poll_waits_out_a_writer_holding_the_lock_past_busy_timeout(
        self, event_logs, tmp_path, monkeypatch
    ):
        vessel = await event_logs("poll.db")
        await vessel.log(category="child", event="c0")
        async with vessel._db.execute("PRAGMA journal_mode") as cursor:
            journal_mode = [row async for row in cursor][0][0]
        assert str(journal_mode).lower() != "wal", (
            "premise: in WAL mode a writer never blocks a reader, so this case would prove nothing"
        )

        holder = sqlite3.connect(str(tmp_path / "poll.db"), timeout=5.0, isolation_level=None)
        read_child_rows = _child_rows

        async def _release_at_the_first_locked_read(db, after_id: int = 0) -> int | None:
            # The writer holds EXCLUSIVE until a read has waited out its busy_timeout and met the lock, however
            # long the platform takes to give up (on the Windows host a 1,666 ms busy_timeout gave up after
            # about 2.74 s, 2026-12-04). No fixed hold time; the poll's own deadline bounds the case.
            rows = await read_child_rows(db, after_id)
            if rows is None and holder.in_transaction:
                holder.execute("ROLLBACK")
            return rows

        monkeypatch.setitem(globals(), "_child_rows", _release_at_the_first_locked_read)
        try:
            holder.execute("BEGIN EXCLUSIVE")
            started = time.monotonic()
            locked = await _await_child_row(vessel._db, 0, "the child row never became readable")
            waited = time.monotonic() - started
        finally:
            if holder.in_transaction:
                holder.execute("ROLLBACK")
            holder.close()

        assert locked >= 1, "premise: no read met the writer's lock, so the tolerance was never exercised"
        assert waited >= _CHAIN_BUSY_TIMEOUT_MS / 1000, (
            f"premise: the poll returned after {waited:.2f} s, inside one busy_timeout"
        )

    async def test_poll_raises_an_error_that_is_not_a_lock(self, tmp_path):
        raw = await default_factory.connect(str(tmp_path / "no_events.db"))
        try:
            with pytest.raises(sqlite3.OperationalError, match="no such table"):
                await _child_rows(raw, 0)
        finally:
            await raw.close()

    async def test_poll_fails_its_premise_when_no_child_row_lands(self, event_logs, monkeypatch):
        vessel = await event_logs("no_child.db")
        await vessel.log(category="parent", event="p0")
        monkeypatch.setitem(globals(), "_POLL_BOUND_S", 0.2)

        with pytest.raises(pytest.fail.Exception, match="premise: no child row"):
            await asyncio.wait_for(_await_child_row(vessel._db, 0, "no child row"), timeout=10)


class TestWriteBudgetIsBounded:
```

### Section 2: F15, the docs job installs only hash-locked requirements

**P-7** (`.github/workflows/docs.yml`, the workflow runs when it changes itself)

SEARCH:
```
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
```
REPLACE:
```
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - '.github/workflows/docs.yml'
```

**P-8** (`.github/workflows/docs.yml`, the install)

SEARCH:
```
      - name: Install MkDocs Material
        run: pip install mkdocs-material
```
REPLACE:
```
      - name: Install MkDocs Material
        # #1905 F15: this job holds a write token, so it installs only hash-locked requirements: every package,
        # transitive ones included, at an exact version with its sha256 (docs/requirements.txt, compiled from
        # docs/requirements.in by the command in its header). tests/test_bf1008_c3_pinned_installs.py guards it.
        run: pip install --require-hashes -r docs/requirements.txt
```

**P-9** (new file `docs/requirements.in`)
```
# #1905 F15: the docs site's one direct requirement (.github/workflows/docs.yml). docs/requirements.txt is
# compiled from this file with hashes; regenerate it with the command in its header, never by hand.
mkdocs-material==9.8.2
```

`docs/requirements.txt` is **generated** by W-D1 (section 6) and is not a block in this contract. Both files sit under `docs/`, so MkDocs copies them into the built site as static files; the repository is public and they hold only package names, versions and hashes (as `docs/development/gate-flake-record.json` is already published).

### Section 3: F3, the cowork cohort in a requirements file

**P-10** (`docker/cowork-base/Dockerfile`, header)

SEARCH:
```
# operator doesn't override container_image. Pinned version table is in the
# adjacent README.md; bump pins via a follow-up AD when the upstream cohort
# has a coherent set of compatible releases.
```
REPLACE:
```
# operator doesn't override container_image. The Python cohort's pins are in
# the adjacent requirements.txt (#1905 F3); a bump is its own change, built and
# smoke-tested by hand (README.md), when the cohort has a coherent set of releases.
```

**P-11** (`docker/cowork-base/Dockerfile`, the install; the SEARCH's Playwright comment line carries the file's own em dash)

SEARCH:
```
# Base Python stack. Version pins are documented in the adjacent README.md
# (AD-815d-pins). Update the README in lockstep when you bump anything here.
RUN pip install --no-cache-dir \
        # Office docs
        "python-docx==1.1.2" \
        "openpyxl==3.1.5" \
        "python-pptx==0.6.23" \
        "xlsxwriter==3.2.0" \
        # PDF
        "weasyprint==62.3" \
        "reportlab==4.2.5" \
        # Images
        "Pillow==10.4.0" \
        # Data / tabular
        "pandas==2.2.3" \
        # Markup
        "markdown==3.7" \
        "beautifulsoup4==4.12.3" \
        "lxml==5.3.0" \
        "pyyaml==6.0.2" \
        "jinja2==3.1.4" \
        # HTTP
        "httpx==0.28.1" \
        "requests==2.32.3" \
        # Playwright (AD-815f) — install browsers in a separate layer
        # so a Chromium re-pin doesn't invalidate the python deps layer.
        "playwright==1.47.0"
```
REPLACE:
```
# Base Python stack (#1905 F3). The cohort's pins live in requirements.txt beside this file, where
# Dependabot's pip entry for this directory reads them; this file names no package version. Change a pin
# there, then rebuild and run the smoke test (README.md). Playwright's Chromium is installed in the next
# layer, so a Chromium re-pin doesn't invalidate the python deps layer.
COPY requirements.txt /opt/probos-cowork/requirements.txt
RUN pip install --no-cache-dir -r /opt/probos-cowork/requirements.txt
```

**P-12** (new file `docker/cowork-base/requirements.txt`; the pins are the Dockerfile's at the base, unchanged)
```
# docker/cowork-base: the Python cohort the cowork image installs (Dockerfile). #1905 F3 moved these pins
# here unchanged from the Dockerfile, so Dependabot's pip entry for this directory can read them.
# A bump is its own change: rebuild the image and run its smoke test (README.md).
# Office docs
python-docx==1.1.2
openpyxl==3.1.5
python-pptx==0.6.23
xlsxwriter==3.2.0
# PDF
weasyprint==62.3
reportlab==4.2.5
# Images
Pillow==10.4.0
# Data / tabular
pandas==2.2.3
# Markup
markdown==3.7
beautifulsoup4==4.12.3
lxml==5.3.0
pyyaml==6.0.2
jinja2==3.1.4
# HTTP
httpx==0.28.1
requests==2.32.3
# Playwright; its Chromium is installed in a separate layer of the Dockerfile
playwright==1.47.0
```

**P-13** (`docker/cowork-base/README.md`, the pin table becomes a pointer)

SEARCH:
```
## Pinned versions (AD-815d-pins)

Update the table and the `Dockerfile` in lockstep when pin-bumping.

| Package        | Version |
|----------------|---------|
| python         | 3.12-slim |
| python-docx    | 1.1.2 |
| openpyxl       | 3.1.5 |
| python-pptx    | 0.6.23 |
| xlsxwriter     | 3.2.0 |
| weasyprint     | 62.3 |
| reportlab      | 4.2.5 |
| Pillow         | 10.4.0 |
| pandas         | 2.2.3 |
| markdown       | 3.7 |
| beautifulsoup4 | 4.12.3 |
| lxml           | 5.3.0 |
| pyyaml         | 6.0.2 |
| jinja2         | 3.1.4 |
| httpx          | 0.28.1 |
| requests       | 2.32.3 |
| playwright     | 1.47.0 |
```
REPLACE:
```
## Pinned versions (AD-815d-pins)

The Python cohort is pinned in `requirements.txt` beside the `Dockerfile`, the
one place to change it (#1905 F3): the `Dockerfile` installs that file, and
Dependabot's pip entry for this directory reads it. The base image is
`python:3.12-slim`. A pin bump is its own change: rebuild the image and run the
smoke test below (or the slow build test in `tests/test_ad815d_cowork_base.py`,
which runs where Docker is available or with `COWORK_SMOKE=1`).
```

**P-14** (`tests/test_ad815d_cowork_base.py`, the office-stack check reads where the pins now live; updated, not deleted)

SEARCH:
```
def test_dockerfile_installs_office_stack():
    text = (_DOCKERFILE_DIR / "Dockerfile").read_text(encoding="utf-8")
    for pkg in ("python-docx", "openpyxl", "python-pptx", "weasyprint", "playwright"):
```
REPLACE:
```
def test_dockerfile_installs_office_stack():
    # #1905 F3 moved the pins from the Dockerfile into requirements.txt, which the Dockerfile installs, so the
    # cohort is read where it now lives; tests/test_bf1008_c3_pinned_installs.py checks the install line.
    text = (_DOCKERFILE_DIR / "requirements.txt").read_text(encoding="utf-8")
    for pkg in ("python-docx", "openpyxl", "python-pptx", "weasyprint", "playwright"):
```

### Section 4: F3 and F15, Dependabot reads both requirement files

**P-15** (`.github/dependabot.yml`, header)

SEARCH:
```
# - Keep every ignore rule here, never in a comment command. tests/test_bf1008_dependabot_config.py guards
#   this file.
```
REPLACE:
```
# - Keep every ignore rule here, never in a comment command. tests/test_bf1008_dependabot_config.py guards
#   this file.
# - The two pip entries (#1905 F3, F15) watch requirement files outside uv.lock: the cowork image's cohort and
#   the docs site's hash-locked set. Their pull requests are queue input like the rest: a cowork bump needs a
#   Docker build and the image's smoke test, a docs bump a recompile with the command in the file's header.
```

**P-16** (`.github/dependabot.yml`, two entries after the desktop entry)

SEARCH:
```
      desktop-security:
        applies-to: security-updates
        patterns: ["*"]
        update-types: ["minor", "patch"]
```
REPLACE:
```
      desktop-security:
        applies-to: security-updates
        patterns: ["*"]
        update-types: ["minor", "patch"]
  - package-ecosystem: "pip"
    directory: "/docker/cowork-base"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 0
    groups:
      cowork-security:
        applies-to: security-updates
        patterns: ["*"]
        update-types: ["minor", "patch"]
  - package-ecosystem: "pip"
    directory: "/docs"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 0
    groups:
      docs-security:
        applies-to: security-updates
        patterns: ["*"]
        update-types: ["minor", "patch"]
```

**P-17** (`tests/test_bf1008_dependabot_config.py`, the declared entries)

SEARCH:
```
EXPECTED_ENTRIES = {
    ("uv", "/"): "uv.lock",
    ("npm", "/ui"): "ui/package-lock.json",
    ("npm", "/desktop"): "desktop/package-lock.json",
}
```
REPLACE:
```
EXPECTED_ENTRIES = {
    ("uv", "/"): "uv.lock",
    ("npm", "/ui"): "ui/package-lock.json",
    ("npm", "/desktop"): "desktop/package-lock.json",
    # #1905 F3 and F15: the requirement files outside uv.lock (the cowork image's cohort, the docs site).
    ("pip", "/docker/cowork-base"): "docker/cowork-base/requirements.txt",
    ("pip", "/docs"): "docs/requirements.txt",
}
```

**P-18** (the test name no longer counts three)

SEARCH:
```
def test_it_watches_exactly_the_three_lockfile_directories() -> None:
```
REPLACE:
```
def test_it_watches_exactly_the_declared_lockfile_directories() -> None:
```

**P-19** (the no-other-ignore rule, counted per entry)

SEARCH:
```
    assert ["ignore" in entry for entry in config["updates"] if entry is not uv_entry] == [False, False]
```
REPLACE:
```
    # #1905 C3: checked per entry, not as a fixed-length list, so a new lockfile directory needs no edit here;
    # test_it_watches_exactly_the_declared_lockfile_directories holds the count.
    assert not any("ignore" in entry for entry in config["updates"] if entry is not uv_entry)
```

### Section 5: F14, the register's model-weight facts (`THIRD_PARTY_LICENSES.md`)

Citation rule (the C2b replacement rule): a sentence about a third party's terms or behaviour states only the conclusion this repository depends on, with a pinned source (tag or commit, file, lines) and the date it was read. Line numbers below are W-L's output of 2026-12-04 (amendment 5); W-L confirms them on each build.

**P-20** (the facenet weights line)

SEARCH:
```
- Pretrained weights: VGGFace2 / CASIA-WebFace, distributed by timesler/facenet-pytorch under Apache License 2.0
```
REPLACE:
```
- Weights ProbOS loads (#1905 F14; sources read 2026-12-02):
  - Face embedding: `InceptionResnetV1(pretrained="vggface2")` (`src/probos/perception/identity.py`) downloads `20180402-114759-vggface2.pt` from the project's `v2.2.9` release (`models/inception_resnet_v1.py` L316 at tag `v2.5.3`). No licence is stated for these weights: the facenet-pytorch README at tag `v2.5.3` names none (it says they are pretrained on VGGFace2 and ported from David Sandberg's facenet, L12-14; download links L84-91). Sandberg's facenet README at commit `096ed770f163957c1e56efa7feeb194773920f6e` states no licence for its pretrained models and asks users to credit the training dataset (L25-31). Credited here: VGGFace2, as cited in the facenet-pytorch README at tag `v2.5.3` (L242).
  - VGGFace2's own terms could not be read: its page says the download links are no longer available (<https://www.robots.ox.ac.uk/~vgg/data/vgg_face2/>, a live page, not pinnable, read 2026-12-02).
  - Face detection: MTCNN's `pnet.pt`, `rnet.pt` and `onet.pt` ship inside the facenet-pytorch wheel (`facenet_pytorch/data/`), whose licence file is MIT (`LICENSE.md` L1-3 at tag `v2.5.3`). No separate terms for them were read.
- Disposition: kept, opt-in (the Captain's decision, 2026-12-02, #1905 comment 7353462274). Face identity runs only when the configuration sets `perception.identity_resolver_enabled: true`; the code default is `false` (`PerceptionConfig`, `src/probos/config.py`). Turning it on accepts weights with no stated licence, trained on VGGFace2, whose own page no longer offers it (above), and biometric processing of the people on camera. This repository's `config/system.yaml`, which a source checkout loads when there is no `~/.probos/config.yaml`, turns it on. Nothing is bundled or redistributed; the operator's install downloads the weights. <!-- F14-DISPOSITION-FACENET -->
```

**P-21** (the embedding model's entry, after the facenet entry)

SEARCH:
```
- Privacy posture: only a 512-float embedding is persisted at `data/captain_identity.json`. Reference photo bytes are discarded after enrollment. File is gitignored.
```
REPLACE:
```
- Privacy posture: only a 512-float embedding is persisted at `data/captain_identity.json`. Reference photo bytes are discarded after enrollment. File is gitignored.


## multi-qa-MiniLM-L6-cos-v1 (AD-584)

- Model: <https://huggingface.co/sentence-transformers/multi-qa-MiniLM-L6-cos-v1>, loaded by name through sentence-transformers (`_MODEL_NAME`, `src/probos/knowledge/embeddings.py`); the vessel's default embedding model (`embedding_model`, `src/probos/config.py`). The operator's install downloads it from the Hugging Face hub; nothing is in this repository.
- Licence: none stated. The model card at commit `b207367332321f8e44f96e224ef15bc607f4dbf0` (`README.md`) has no `license` key in its front matter (L1-24) and no licence text (read 2026-12-02).
- Training data: the same card lists `ms_marco` among its datasets (L12) and MS MARCO triplets among its 215M training pairs (L27, L240). MS MARCO's terms state that the MS MARCO and ORCAS datasets are intended for non-commercial research purposes only (`README.md` L4, "Terms and Conditions", microsoft/msmarco at commit `03cadba0463c59c7db578a6c74c5b359dcbc0f2f`, read 2026-12-02).
- Disposition: kept as the default (the Captain's decision, 2026-12-02, #1905 comment 7353462274). The status of weights trained partly on MS MARCO is unsettled. Nothing is bundled or redistributed (the operator's install downloads the model), and any commercial distribution needs legal review first. Replacing it, which re-embeds every store, is not planned now; #2030 studies replacements. <!-- F14-DISPOSITION-EMBEDDING -->


## all-MiniLM-L6-v2 (Chroma's fallback embedding model)

- Model: loaded only when `multi-qa-MiniLM-L6-cos-v1` cannot be (`get_embedding_function`, `src/probos/knowledge/embeddings.py`), through Chroma's `DefaultEmbeddingFunction`. chromadb 1.5.8 (`chromadb/utils/embedding_functions/onnx_mini_lm_l6_v2.py` L38-45) downloads `onnx.tar.gz` from Chroma's own storage (`chroma-onnx-models.s3.amazonaws.com`) into `~/.cache/chroma/onnx_models/all-MiniLM-L6-v2` and checks it against a pinned sha256; nothing is in this repository.
- Source: Chroma's conversion repository names the converted model as `sentence-transformers/all-MiniLM-L6-v2` (chroma-core/onnx-embedding at commit `430c933ad0fb3993d043fe96c11c6ee8d1ebaa11`, `README.md` L3, read 2026-12-02). No separate terms were read for Chroma's converted archive.
- Licence of the source model: its model card at commit `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (`README.md`) states `license: apache-2.0` (L5, read 2026-12-02).
- Training data: the same card lists `ms_marco` among its datasets (L15) and MS MARCO triplets in its training-data table (L152); MS MARCO's terms are cited under `multi-qa-MiniLM-L6-cos-v1` above.
- Disposition: kept as the default model's fallback, on the embedding model's terms above (the Captain's decision of 2026-12-02, #1905 comment 7353462274, names the default model; this entry follows it): its card states Apache-2.0, its training data also includes MS MARCO, and it loads only when the default cannot. Nothing is bundled or redistributed (the operator's install downloads it), and any commercial distribution needs legal review first. <!-- F14-DISPOSITION-CHROMA-FALLBACK -->
```

Amendment 2: the three `- Disposition:` lines above carry the Captain's decision (they replaced amendment 1's "pending" slots; the markers stay, so a later change names them in its SEARCH). No other line of the register changes; the facenet code licence line (`:134`) stays as it is.

### Section 5a (amendment 2): face identity opt-in (`src/probos/config.py`, `src/probos/perception/identity.py`, `src/probos/startup/finalize.py`, `tests/test_ad742b_face_embedding_identity.py`)

**P-25** (`src/probos/config.py`, `PerceptionConfig`, `:2350-2356`)

SEARCH:
```
        description="Cosine distance threshold for face-embedding identity match. Smaller = stricter. facenet-pytorch VGGFace2-pretrained default: 0.6. Operator-tunable.",
    )
    identity_resolver_enabled: bool = Field(default=True,
        description="AD-742b: use face-embedding identity resolution. False = fall back to AD-733b LLM-prompt path (deprecated, expensive).",
    )
```
REPLACE:
```
        description="Cosine distance threshold for face-embedding identity match. Smaller = stricter. facenet-pytorch VGGFace2-pretrained default: 0.6. Operator-tunable.",
    )
    # #1905 F14 (the Captain, 2026-12-02): face identity is opt-in; THIRD_PARTY_LICENSES.md (facenet-pytorch) says why.
    identity_resolver_enabled: bool = Field(default=False,
        description=(
            "AD-742b: use face-embedding identity resolution. Off by default (#1905 F14): turning it on accepts "
            "facenet-pytorch weights with no stated licence, trained on VGGFace2, whose download is no longer offered, "
            "and biometric processing of the people on camera (THIRD_PARTY_LICENSES.md). False = no face match; the "
            "AD-733b LLM-prompt path (deprecated, expensive) runs only when captain_avatar_ref is set."
        ),
    )
```

**P-26** (`src/probos/perception/identity.py`, the module docstring, `:10-13`)

SEARCH:
```
License posture: facenet-pytorch is MIT (verified via the MIT classifier in
the installed METADATA file per AD-742b Section 0 pre-flight). Pretrained
weights distributed by timesler/facenet-pytorch under Apache-2.0 (VGGFace2 +
CASIA-WebFace).
```
REPLACE:
```
License posture: facenet-pytorch's code is MIT (verified via the MIT classifier in
the installed METADATA file per AD-742b Section 0 pre-flight). No licence is
stated for the pretrained weights, which were trained on VGGFace2, so face
identity is opt-in (``identity_resolver_enabled``, off by default; #1905 F14).
THIRD_PARTY_LICENSES.md (facenet-pytorch) records the sources.
```

**P-27** (`src/probos/startup/finalize.py`, `:6957-6959`)

SEARCH:
```
            # AD-742b: face-embedding identity resolver. Lazy-construct;
            # MTCNN + ResNet models load on first .resolve() call.
            if getattr(_perception_cfg, "identity_resolver_enabled", True):
```
REPLACE:
```
            # AD-742b: face-embedding identity resolver. Lazy-construct;
            # MTCNN + ResNet models load on first .resolve() call.
            # #1905 F14: opt-in; a perception config without the key leaves it off, as PerceptionConfig's default does.
            if getattr(_perception_cfg, "identity_resolver_enabled", False):
```

**P-28** (`tests/test_ad742b_face_embedding_identity.py:148-150`; a test that pinned the old default, updated with the reason inline)

SEARCH:
```
def test_perception_config_identity_resolver_enabled_default() -> None:
    pc = PerceptionConfig()
    assert pc.identity_resolver_enabled is True
```
REPLACE:
```
def test_perception_config_identity_resolver_enabled_default() -> None:
    # #1905 F14 (the Captain, 2026-12-02): face identity is opt-in, so the default changed from True to False.
    pc = PerceptionConfig()
    assert pc.identity_resolver_enabled is False
```

`routers/perception.py:588`'s 503 text ("Check that perception.identity_resolver_enabled is True") stays correct and is not changed. `consumer.py:1112-1142` is unchanged: with no resolver it returns `"unknown"` unless `captain_avatar_ref` is set (default `""`), so the new default adds no LLM call.

### Section 5b (amendment 3): #1968 F1, the pytest-asyncio floors (`pyproject.toml`, `uv.lock`, `docs/development/contributing.md`, `tests/test_ad1391_selected_gate.py`)

Repaired in passing, by the Architect's ruling s6followup (#1968 comment 7400697571); not a #1905 checklist item (#1968's F1 is not #1905's F1, which C2 built). `pytest-asyncio>=0.23` (`pyproject.toml:103`, `:161`) allows 0.23.0 to 0.23.5, which fail with pytest 8.2.0 (the floor S3b set) on a package whose tests use an async setup function: in the orchestrator's scratch environments 0.23.0 gave census exit 3 (`INTERNALERROR`) and run exit 2, 0.23.5 run exit 1, and 0.23.6 and 0.23.7 passed (#1968 comment 7387125143). The lock resolves 1.3.0 (`uv.lock:3503-3512`), so no environment built from the lock is affected: reach injected-only (an environment built from the declared ranges). Both floors become `>=0.23.6`.

**P-29** (`pyproject.toml`, `[project.optional-dependencies]` `dev`)

SEARCH:
```
[project.optional-dependencies]
dev = [
    "pytest>=8.2",
    "pytest-asyncio>=0.23",
```
REPLACE:
```
[project.optional-dependencies]
dev = [
    "pytest>=8.2",
    "pytest-asyncio>=0.23.6",
```

**P-30** (`pyproject.toml`, `[dependency-groups]` `dev`)

SEARCH:
```
[dependency-groups]
dev = [
    "pytest>=8.2",
    "pytest-asyncio>=0.23",
```
REPLACE:
```
[dependency-groups]
dev = [
    "pytest>=8.2",
    "pytest-asyncio>=0.23.6",
```

**L-1** (`uv.lock`; an instruction, not a SEARCH block: the lock is written only by uv, BF-1008 D2/D3)
1. `uv --version` prints `uv 0.10.9 (f675560f3 2026-03-06)` (record `(Get-Command uv).Source`), and no `UV_*` environment variable other than `UV_CACHE_DIR` is set.
2. From the worktree root: `uv --no-config lock` (exit 0, no warning printed), then `uv --no-config lock --check` (exit 0).
3. `git diff -U0 -- uv.lock` shows exactly two changed lines: `:3004` (`marker = "extra == 'dev'"`) and `:3032` (`requires-dev`), each `specifier = ">=0.23"` -> `specifier = ">=0.23.6"`. The resolved `pytest-asyncio` 1.3.0, its URLs and hashes do not change. Any other change, another uv version, a warning or a nonzero exit is a hard stop (no hand edit).

**P-31** (`docs/development/contributing.md:190`, the documented floor)

SEARCH:
```
Optional extras: `dev`, `discord`, `slack`, `copilot`, `browser`, `discovery`, `crew-tools`. A tool may only advertise a library that is a declared dependency of the package shipping it.

Dev: pytest >=8.2, pytest-asyncio >=0.23, pytest-xdist, pytest-timeout, pytest-cov; Vitest for `ui/` and `desktop/`.
```
REPLACE:
```
Optional extras: `dev`, `discord`, `slack`, `copilot`, `browser`, `discovery`, `crew-tools`. A tool may only advertise a library that is a declared dependency of the package shipping it.

Dev: pytest >=8.2, pytest-asyncio >=0.23.6, pytest-xdist, pytest-timeout, pytest-cov; Vitest for `ui/` and `desktop/`.
```

**P-32** (`tests/test_ad1391_selected_gate.py:682-684`, in `test_the_run_targets_are_tests_or_one_argument_file`; an existing test extended, its pytest assertion unchanged)

SEARCH:
```
    declared = [*pyproject["project"]["optional-dependencies"]["dev"], *pyproject["dependency-groups"]["dev"]]
    floors = [item for item in declared if isinstance(item, str) and item.split(">=")[0].strip() == "pytest"]
    assert floors == ["pytest>=8.2", "pytest>=8.2"]
```
REPLACE:
```
    declared = [*pyproject["project"]["optional-dependencies"]["dev"], *pyproject["dependency-groups"]["dev"]]
    floors = [item for item in declared if isinstance(item, str) and item.split(">=")[0].strip() == "pytest"]
    assert floors == ["pytest>=8.2", "pytest>=8.2"]
    # #1905 C3, amendment 3 (#1968 F1): pytest-asyncio 0.23.0 to 0.23.5 fail with pytest 8.2 on a package whose
    # tests use an async setup function (0.23.6 and 0.23.7 pass; #1968 comment 7387125143), so both dev
    # declarations require 0.23.6. The lock resolves a later release; this pins the declared floor.
    asyncio_floors = [
        item for item in declared if isinstance(item, str) and item.split(">=")[0].strip() == "pytest-asyncio"
    ]
    assert asyncio_floors == ["pytest-asyncio>=0.23.6", "pytest-asyncio>=0.23.6"]
```

### Section 5c (amendment 6): the default flip's pinned consumers (`docs/development/config-profiles.yaml`, `tests/test_ad1152_agentic_correlation.py`, `tests/fixtures/ad1152_agentic_off_golden.json`)

P-25 makes `perception.identity_resolver_enabled` a default-False boolean reachable from `SystemConfig`. Two pinned consumers read that. (1) `scripts/check_config_profiles.py --check` (`check()`, `:718-725`) refuses a default-False flag that is in neither `flags:` nor `unclassified_flags:`. The preflight ran it on `c2e73ac7` and it exited 1, and nine tests of `tests/test_ad1185_config_profiles.py` failed with it. The flag is frozen in sorted place (P-34), and the census is re-measured (P-33): the orchestrator's probe of the checker's own walk reproduces the base's 450/229/221/85/144 and gives 450/230/220/86/144 on `c2e73ac7` (`config/system.yaml:1790` arms the flag, so the armed count moves and the never-armed count does not). (2) `tests/test_ad1152_agentic_correlation.py` digests the default `SystemConfig` dump (`:226-228`, `:586`), and `_off_observation` does not pop `perception`, so the flip moves `default_config_sha256` (`:17`) and `observation_sha256` (`:15`) in `tests/fixtures/ad1152_agentic_off_golden.json`. Its rule for a changed default (`:54-62`): name it in `_off_observation` (P-35) and refresh the two digests by measurement (G-D, section 6), as BF-937 did (`7aaa3abf`).

**P-33** (`docs/development/config-profiles.yaml`, the census, `:14-25`)

SEARCH:
```
census:
  measured_at_commit: AD-1378 S2 (issue 1935) L4a on feat/ad-1378-s2-l4-20261130 at aaf98b4a (main
    7fa2938d merged), every count re-measured with this instrument (L4a adds lessons.enabled,
    default-False and never armed; the base measured 449, 228, 221, 85 and 143)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 450
  default_false: 229
  default_true: 221
  default_false_armed_by_system_yaml: 85
  default_false_never_armed: 144
```
REPLACE:
```
census:
  measured_at_commit: BF-1008 C3 (issue 1905) on feat/bf-1008-c3-pinned-installs-20261204 at c2e73ac7
    (on main e54b2a6c), every count re-measured with this instrument (C3 makes
    perception.identity_resolver_enabled default-False, and config/system.yaml arms it; the base
    measured 450, 229, 221, 85 and 144)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 450
  default_false: 230
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 144
```

**P-34** (`docs/development/config-profiles.yaml`, `unclassified_flags:`, `:898-900`; sorted, as `default_false_flags()` returns `sorted(found)`)

SEARCH:
```
- perception.camera.enabled
- perception.enabled
- perception.screen.enabled
```
REPLACE:
```
- perception.camera.enabled
- perception.enabled
- perception.identity_resolver_enabled
- perception.screen.enabled
```

**P-35** (`tests/test_ad1152_agentic_correlation.py:394-396`, in `_off_observation`; the changed default named, per `_DEFAULT_CONFIG_RULE`)

SEARCH:
```
    # BF-937 (#1678) changed a default: promoted agents go to {data_dir}/promoted-agents, never the source checkout.
    assert config["self_improvement"]["persistence_root_dir"] == ""
    runtime = _local_runtime()
```
REPLACE:
```
    # BF-937 (#1678) changed a default: promoted agents go to {data_dir}/promoted-agents, never the source checkout.
    assert config["self_improvement"]["persistence_root_dir"] == ""
    # #1905 C3 (the Captain's F14 decision, 2026-12-02) changed a default: face identity is opt-in.
    assert config["perception"]["identity_resolver_enabled"] is False
    runtime = _local_runtime()
```

P-35 asserts and does not pop, so the dump keeps the key and G-D measures its new digest. No `flags:` row, rule, profile, `admission_rules`, `promotion`, `review` or `unattributable_deltas` text changes.

### Section 6 (code): the guard over the pinned installs and the register (`tests/test_bf1008_c3_pinned_installs.py`)

**P-22** (new file)
```python
"""#1905 C3 (BF-1008 F3, F14, F15): installs outside uv.lock are exact pins in files Dependabot reads, and the
licence register names the models the vessel loads.

- F15: ``.github/workflows/docs.yml`` holds a write token, so its only install is ``pip install
  --require-hashes`` over ``docs/requirements.txt``, compiled with hashes from ``docs/requirements.in``.
- F3: the cowork image's Python cohort is in ``docker/cowork-base/requirements.txt`` as exact pins; the
  Dockerfile copies and installs that file and names no package version itself.
- F14: ``THIRD_PARTY_LICENSES.md`` has an entry for each model the vessel loads by name (Chroma's fallback
  model included), each with exactly one ``- Disposition:`` line, which records the Captain's decision (#1905
  comment 7353462274) and no longer says "pending".

``requirement_problems`` reads requirement-file text and returns one label per breach; each planted REJECT
case is refused by exactly one rule. It defends good-faith edits, not a hostile file.

Run: d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1008_c3_pinned_installs.py -q -n 0
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_YML = REPO_ROOT / ".github" / "workflows" / "docs.yml"
DOCS_IN = REPO_ROOT / "docs" / "requirements.in"
DOCS_TXT = REPO_ROOT / "docs" / "requirements.txt"
COWORK_DIR = REPO_ROOT / "docker" / "cowork-base"
REGISTER = REPO_ROOT / "THIRD_PARTY_LICENSES.md"
EMBEDDINGS_PY = REPO_ROOT / "src" / "probos" / "knowledge" / "embeddings.py"
IDENTITY_PY = REPO_ROOT / "src" / "probos" / "perception" / "identity.py"

DOCS_INSTALL = "pip install --require-hashes -r docs/requirements.txt"
DOCS_DEPLOY = "mkdocs gh-deploy --force"
COWORK_COPY = "COPY requirements.txt /opt/probos-cowork/requirements.txt"
COWORK_INSTALL = "RUN pip install --no-cache-dir -r /opt/probos-cowork/requirements.txt"
# The packages the image installed at C3's base (Dockerfile lines 45-67), by canonical name.
COWORK_NAMES = frozenset({
    "python-docx", "openpyxl", "python-pptx", "xlsxwriter", "weasyprint", "reportlab", "pillow", "pandas",
    "markdown", "beautifulsoup4", "lxml", "pyyaml", "jinja2", "httpx", "requests", "playwright",
})

_CONTINUATION = re.compile(r"\\\r?\n")
_COMMENT = re.compile(r"(?:^|\s)#.*$")
_HASH = re.compile(r"--hash=sha256:[0-9a-f]{64}")


def _logical_lines(text: str) -> list[str]:
    """Requirement-file lines with backslash continuations joined and comments dropped; blanks skipped."""
    lines = []
    for raw in _CONTINUATION.sub(" ", text).splitlines():
        line = _COMMENT.sub("", raw).strip()
        if line:
            lines.append(line)
    return lines


def _split(line: str) -> tuple[str, list[str]]:
    """A logical line's requirement text and its trailing ``--`` options."""
    tokens = line.split()
    cut = next((index for index, token in enumerate(tokens) if token.startswith("--")), len(tokens))
    return " ".join(tokens[:cut]), tokens[cut:]


def _exact(requirement: Requirement) -> bool:
    specifiers = list(requirement.specifier)
    return len(specifiers) == 1 and specifiers[0].operator == "==" and "*" not in specifiers[0].version


def requirement_problems(text: str, *, hashed: bool) -> list[str]:
    """One label per entry that is not an exact pin from the default index (and, if ``hashed``, unhashed)."""
    problems: list[str] = []
    for line in _logical_lines(text):
        if line.startswith("-"):
            problems.append(f"option: {line.split()[0]}")
            continue
        spec, options = _split(line)
        try:
            requirement = Requirement(spec)
        except InvalidRequirement:
            problems.append(f"not-a-requirement: {spec}")
            continue
        name = canonicalize_name(requirement.name)
        hashes = [token for token in options if token.startswith("--hash=")]
        others = [token for token in options if not token.startswith("--hash=")]
        if others:
            problems.append(f"option: {others[0]}")
        elif requirement.url:
            problems.append(f"url: {name}")
        elif not _exact(requirement):
            problems.append(f"not-exact: {name}")
        elif any(not _HASH.fullmatch(token) for token in hashes):
            problems.append(f"bad-hash: {name}")
        elif hashed and not hashes:
            problems.append(f"unhashed: {name}")
    return problems


def _pins(text: str) -> dict[str, str]:
    """Canonical name -> pinned version; call only on text requirement_problems accepts."""
    pins: dict[str, str] = {}
    for line in _logical_lines(text):
        requirement = Requirement(_split(line)[0])
        [specifier] = list(requirement.specifier)
        pins[canonicalize_name(requirement.name)] = specifier.version
    return pins


def _load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _section(text: str, heading_prefix: str) -> list[str]:
    """The body lines of the one ``## `` section whose heading starts with ``heading_prefix``."""
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if line.startswith(heading_prefix)]
    assert len(starts) == 1, f"{heading_prefix!r}: {len(starts)} headings"
    body: list[str] = []
    for line in lines[starts[0] + 1:]:
        if line.startswith("## "):
            break
        body.append(line)
    return body


# -- the planted cases: each ACCEPT gives [], each REJECT exactly one label --------------------------------

_A = "a" * 64
_B = "b" * 64


@pytest.mark.parametrize(
    ("text", "hashed"),
    [
        pytest.param(
            f"mkdocs==1.6.1 \\\n    --hash=sha256:{_A} \\\n    --hash=sha256:{_B}\n    # via mkdocs-material\n",
            True, id="hashed-entry-with-via",
        ),
        pytest.param(f"colorama==0.4.6 ; sys_platform == 'win32' \\\n    --hash=sha256:{_A}\n", True, id="marker"),
        pytest.param(f"mkdocs==1.6.1 \\\r\n    --hash=sha256:{_A}\r\n", True, id="crlf"),
        pytest.param("# a comment\n\nPillow==10.4.0  # Images\n", False, id="unhashed-when-not-required"),
    ],
)
def test_an_accepted_requirement_file_has_no_problem(text: str, hashed: bool) -> None:
    assert requirement_problems(text, hashed=hashed) == []


@pytest.mark.parametrize(
    ("text", "hashed", "expected"),
    [
        pytest.param("mkdocs==1.6.1\n", True, ["unhashed: mkdocs"], id="unhashed"),
        pytest.param(f"mkdocs>=1.6 --hash=sha256:{_A}\n", True, ["not-exact: mkdocs"], id="range"),
        pytest.param(f"mkdocs==1.6.* --hash=sha256:{_A}\n", True, ["not-exact: mkdocs"], id="wildcard"),
        pytest.param(
            f"mkdocs @ https://example.invalid/mkdocs-1.6.1-py3-none-any.whl --hash=sha256:{_A}\n",
            True, ["url: mkdocs"], id="url",
        ),
        pytest.param(
            "--extra-index-url https://example.invalid/simple\n", True, ["option: --extra-index-url"],
            id="index-option",
        ),
        pytest.param("-e .\n", False, ["option: -e"], id="editable"),
        pytest.param(
            f"mkdocs==1.6.1 --hash=sha256:{_A} --no-binary mkdocs\n", True, ["option: --no-binary"],
            id="trailing-option",
        ),
        pytest.param("mkdocs==1.6.1 --hash=sha256:abc\n", True, ["bad-hash: mkdocs"], id="short-hash"),
        pytest.param("!!!\n", False, ["not-a-requirement: !!!"], id="not-a-requirement"),
        pytest.param("Pillow>=10.4.0\n", False, ["not-exact: pillow"], id="cowork-range"),
    ],
)
def test_each_rejected_requirement_breaks_exactly_one_rule(text: str, hashed: bool, expected: list[str]) -> None:
    assert requirement_problems(text, hashed=hashed) == expected


# -- F15: the docs job ----------------------------------------------------------------------------------------


def test_docs_job_installs_only_the_hash_locked_requirements() -> None:
    workflow = _load_yaml(DOCS_YML)
    job = workflow["jobs"]["deploy"]
    runs = [step["run"].strip() for step in job["steps"] if "run" in step]

    assert runs == [DOCS_INSTALL, DOCS_DEPLOY]
    pip_keys = []
    for layer in [workflow, job, *job["steps"]]:
        env = layer.get("env") or {}
        assert isinstance(env, dict), f"an env that is not a mapping cannot be checked: {env!r}"
        pip_keys += [key for key in env if str(key).upper().startswith("PIP_")]
    assert pip_keys == [], "a PIP_ variable could point the install at another index"


def test_docs_workflow_runs_when_its_own_files_change() -> None:
    workflow = _load_yaml(DOCS_YML)
    triggers = workflow.get("on", workflow.get(True))  # PyYAML reads the key `on` as True (YAML 1.1)

    assert {"docs/**", "mkdocs.yml", ".github/workflows/docs.yml"} <= set(triggers["push"]["paths"])


def test_docs_requirements_are_hash_locked() -> None:
    text = DOCS_TXT.read_text(encoding="utf-8")

    assert requirement_problems(text, hashed=True) == []
    assert {"mkdocs-material", "mkdocs"} <= set(_pins(text)), "premise: the compiled set holds the dependencies too"


def test_docs_requirements_pin_the_declared_mkdocs_material() -> None:
    declared = _logical_lines(DOCS_IN.read_text(encoding="utf-8"))

    assert len(declared) == 1 and requirement_problems(declared[0], hashed=False) == [], declared
    [(name, version)] = _pins(declared[0]).items()
    assert name == "mkdocs-material"
    assert _pins(DOCS_TXT.read_text(encoding="utf-8")).get(name) == version


def test_docs_requirements_record_their_compile_command() -> None:
    comments = [line for line in DOCS_TXT.read_text(encoding="utf-8").splitlines() if line.startswith("#")][:5]

    command = re.compile(r"^#\s+uv(?:\s+--\S+)*\s+pip\s+compile\s+docs/requirements\.in\s.*--generate-hashes")
    # uv echoes its whole command line, global flags included: `#    uv --no-config pip compile ...` (W-D1).
    assert any(command.search(line) for line in comments), comments


# -- F3: the cowork image -------------------------------------------------------------------------------------


def test_cowork_image_installs_its_cohort_from_the_requirements_file() -> None:
    lines = [line.strip() for line in (COWORK_DIR / "Dockerfile").read_text(encoding="utf-8").splitlines()]

    assert COWORK_COPY in lines and COWORK_INSTALL in lines
    assert lines.index(COWORK_COPY) < lines.index(COWORK_INSTALL)
    pinned = [line for line in lines if "==" in line and not line.startswith("#")]
    assert pinned == [], "a version pinned in the Dockerfile is invisible to Dependabot"


def test_cowork_requirements_are_exact_pins_of_the_cohort() -> None:
    text = (COWORK_DIR / "requirements.txt").read_text(encoding="utf-8")

    assert requirement_problems(text, hashed=False) == []
    assert set(_pins(text)) == COWORK_NAMES


# -- F14: the register ----------------------------------------------------------------------------------------


def test_the_register_has_an_entry_for_each_model_the_vessel_loads() -> None:
    # Chroma's fallback model is named in chromadb, not here; the import is local to keep collection light.
    from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2

    register = REGISTER.read_text(encoding="utf-8")
    embeddings = EMBEDDINGS_PY.read_text(encoding="utf-8")
    [model] = re.findall(r'^_MODEL_NAME = "([^"]+)"', embeddings, re.MULTILINE)
    [pretrained] = re.findall(r'InceptionResnetV1\(pretrained="([^"]+)"\)', IDENTITY_PY.read_text(encoding="utf-8"))

    assert _section(register, f"## {model} ")  # the space: a heading is the model's name, then its tag
    assert any(f'pretrained="{pretrained}"' in line for line in _section(register, "## facenet-pytorch"))
    assert "DefaultEmbeddingFunction()" in embeddings, "the fallback entry's premise: the vessel can load Chroma's model"
    assert _section(register, f"## {ONNXMiniLM_L6_V2.MODEL_NAME} ")


@pytest.mark.parametrize(
    "heading",
    ["## multi-qa-MiniLM-L6-cos-v1", "## facenet-pytorch", "## all-MiniLM-L6-v2 "],
    ids=["embedding", "facenet", "chroma-fallback"],
)
def test_each_model_entry_has_one_disposition_line(heading: str) -> None:
    body = _section(REGISTER.read_text(encoding="utf-8"), heading)
    dispositions = [line for line in body if line.startswith("- Disposition:")]

    assert len(dispositions) == 1
    assert "pending" not in dispositions[0], "the Captain decided F14 on 2026-12-02 (#1905 comment 7353462274)"
```

## 6. Tests (named), witnesses, the F8 record, row F12-R1 and the focused command

| File | Tests | Count |
|---|---|---|
| `tests/test_bf1008_c3_pinned_installs.py` (new) | `test_an_accepted_requirement_file_has_no_problem` x4 (`hashed-entry-with-via`, `marker`, `crlf`, `unhashed-when-not-required`); `test_each_rejected_requirement_breaks_exactly_one_rule` x10 (`unhashed`, `range`, `wildcard`, `url`, `index-option`, `editable`, `trailing-option`, `short-hash`, `not-a-requirement`, `cowork-range`); `test_docs_job_installs_only_the_hash_locked_requirements`; `test_docs_workflow_runs_when_its_own_files_change`; `test_docs_requirements_are_hash_locked`; `test_docs_requirements_pin_the_declared_mkdocs_material`; `test_docs_requirements_record_their_compile_command`; `test_cowork_image_installs_its_cohort_from_the_requirements_file`; `test_cowork_requirements_are_exact_pins_of_the_cohort`; `test_the_register_has_an_entry_for_each_model_the_vessel_loads`; `test_each_model_entry_has_one_disposition_line` x3 (`embedding`, `facenet`, `chroma-fallback`) | 25 |
| `tests/test_bf873_event_log_chain_concurrency.py` | `TestChildRowPoll::test_poll_waits_out_a_writer_holding_the_lock_past_busy_timeout`, `::test_poll_raises_an_error_that_is_not_a_lock`, `::test_poll_fails_its_premise_when_no_child_row_lands` | +3 |
| `tests/test_bf1008_dependabot_config.py` | `test_it_watches_exactly_the_declared_lockfile_directories` (renamed) | +0 |
| `tests/test_ad742b_face_embedding_identity.py` (amendment 2) | `test_perception_config_identity_resolver_enabled_default` (expects `False`, P-28) | +0 |
| `tests/test_ad1391_selected_gate.py` (amendment 3) | `test_the_run_targets_are_tests_or_one_argument_file` (extended; at the base its new assertion fails: `>=0.23`) | +0 |
| `tests/test_ad1185_config_profiles.py` (amendment 6) | the nine tests red on `c2e73ac7` (`scratch-c3a6/failing-tests.txt`) pass again (P-33, P-34) | +0 |
| `tests/test_ad1152_agentic_correlation.py` (amendment 6) | `test_default_off_matches_pinned_base`, `test_default_off_golden_pins_only_descriptor_owner_platform` x2 (P-35, G-D) | +0 |

At the base, the live tests of the new file fail by reading: `docs.yml` runs `pip install mkdocs-material`; `docs/requirements.*` and `docker/cowork-base/requirements.txt` do not exist; the register has no `## multi-qa-MiniLM-L6-cos-v1` or `## all-MiniLM-L6-v2 ` heading.

**Focused command** (Builder at C3-5; orchestrator on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c3_pinned_installs.py tests/test_bf873_event_log_chain_concurrency.py tests/test_bf1008_dependabot_config.py tests/test_ad815d_cowork_base.py tests/test_bf1008_c2_ci_workflows.py tests/test_ad705a_offline_stt_config.py tests/test_ad1184_ad_ledger.py tests/test_ad742b_face_embedding_identity.py tests/test_config_reference_current.py tests/test_ad1270e1_config_facade.py tests/test_ad733_perception_config.py tests/test_ad1391_selected_gate.py tests/test_ad1219_advertised_libraries_are_installed.py tests/test_ad1185_config_profiles.py tests/test_ad1198_admission_wiring.py tests/test_bf938_ad607_binding.py tests/test_ad1152_agentic_correlation.py tests/test_ad1152_crew_token_usage.py -q -n 0 -p no:randomly
```
Expected: all pass (`tests/test_ad1184_ad_ledger.py` only after section 9's regeneration). Amendment 2 adds the last four files: P-28's test, the generated config reference, the facade baseline and `PerceptionConfig`'s own tests. `tests/test_bf1008_c2_ci_workflows.py` reads every workflow (it must still accept `docs.yml`); `tests/test_ad705a_offline_stt_config.py` reads the register; `tests/test_ad1184_ad_ledger.py` checks the regenerated ledger pair. Amendment 3 adds `tests/test_ad1391_selected_gate.py` (P-32's extended assertion) and `tests/test_ad1219_advertised_libraries_are_installed.py` (it reads every extra). Amendment 6 adds the three test readers of the profile manifest (`tests/test_ad1185_config_profiles.py`, whose nine checker-premised tests failed on `c2e73ac7`; `tests/test_ad1198_admission_wiring.py`; `tests/test_bf938_ad607_binding.py`) and the two readers of the default-off golden (`tests/test_ad1152_agentic_correlation.py`, P-35 and G-D; `tests/test_ad1152_crew_token_usage.py`, which reads the golden's result field names). **Named witness (amendment 6):** `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_profiles.py --check` exits 0 and prints `config profile check passed (profiles=3, classified=58, frozen=172, default-OFF flags=230, rules=<the base's count>)`; then `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only` passes every phase.

**Witnesses** (Builder; record each command and its last lines in the report):
- **W-D1 (generate).** From the worktree root: `uv --version` (record it), then `uv --no-config pip compile docs/requirements.in --universal --python-version 3.12 --generate-hashes -o docs/requirements.txt`. Expect exit 0, a header whose second line is uv's echo of that command, global flags included (`#    uv --no-config pip compile docs/requirements.in ... --generate-hashes ...`), `mkdocs-material==9.8.2` with its hashes, and no line starting with `-` in column 0 (the `--hash=` continuation lines are indented; an index option would mean a user-level configuration leaked in: hard stop).
- **W-D2 (install and build).** `uv venv G:\c3-docs-witness --python 3.12 --seed`; `G:\c3-docs-witness\Scripts\python.exe -m pip install --require-hashes -r docs/requirements.txt` (exit 0); `G:\c3-docs-witness\Scripts\mkdocs.exe build -d G:\c3-docs-witness\site` (exit 0; record the warning count). Then delete `G:\c3-docs-witness`. Windows proves the set installs and builds; the merge's push run is the Linux proof (section 8).
- **W-L (citations).** For each pinned source, print the cited lines with line numbers, for example `curl.exe -sL <raw-url> | Select-String -Pattern '<phrase>'`:
  - `https://raw.githubusercontent.com/timesler/facenet-pytorch/v2.5.3/models/inception_resnet_v1.py`: `20180402-114759-vggface2.pt` (L316).
  - `https://raw.githubusercontent.com/timesler/facenet-pytorch/v2.5.3/README.md`: `pretrained on VGGFace2` (L12), `ported from David Sandberg` (L14), `20180402-114759-vggface2.pt` (L91, in L84-91), `VGGFace2: A dataset` (L242); and `Select-String -Pattern 'licen'` prints nothing.
  - `https://raw.githubusercontent.com/timesler/facenet-pytorch/v2.5.3/LICENSE.md`: `MIT License` (L1), `Copyright` (L3).
  - `https://raw.githubusercontent.com/davidsandberg/facenet/096ed770f163957c1e56efa7feeb194773920f6e/README.md`: `Pre-trained models` (L25; a second heading of that name is at L50), `proper credit` (L31); `Select-String -Pattern 'licen'` prints nothing.
  - `https://huggingface.co/sentence-transformers/multi-qa-MiniLM-L6-cos-v1/raw/b207367332321f8e44f96e224ef15bc607f4dbf0/README.md`: the front matter's `---` (L1, L24), `ms_marco` (L12), `215M` (L27; also L226), `MS MARCO` (L240); `Select-String -Pattern 'licen'` prints nothing.
  - `https://raw.githubusercontent.com/microsoft/msmarco/03cadba0463c59c7db578a6c74c5b359dcbc0f2f/README.md`: `non-commercial research purposes only` (L4).
  - `https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/raw/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/README.md`: `license: apache-2.0` (L5), `- ms_marco` (L15), `MS MARCO` in the training-data table (L152).
  - `https://raw.githubusercontent.com/chroma-core/onnx-embedding/430c933ad0fb3993d043fe96c11c6ee8d1ebaa11/README.md`: `sentence-transformers/all-MiniLM-L6-v2` (L3).
  - Local, the vessel's chromadb 1.5.8 (`D:\ProbOS\.venv\Lib\site-packages\chromadb\utils\embedding_functions\onnx_mini_lm_l6_v2.py`, read only): `MODEL_NAME = "all-MiniLM-L6-v2"` (L38), `chroma-onnx-models.s3.amazonaws.com` (L43), `_MODEL_SHA256` (L45).
  A line number that differs is corrected in P-20 or P-21 to the witness's output and recorded; a phrase not found, or a `licen` hit where none is expected, is a hard stop. (Amendment 5: the numbers above, and in P-20 and P-21, are W-L's output of 2026-12-04: the Builder's run, and the orchestrator's re-read of all eight sources.)
- **G-C (amendment 2; generate, after P-25).** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_config_reference.py`, then the same with `--check` (exit 0); `d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_facade.py --update-baseline`, then the same with `--check` (exit 0). Expected diffs, nothing else: `docs/development/config-reference.md` changes only the `identity_resolver_enabled` row (`:2215` at the base: default `True` -> `False`, the new description); `docs/development/config-facade-baseline.yaml` changes exactly four lines: `- {default: 'True', name: identity_resolver_enabled}` (`:2766`) to `'False'`, and three digests, each to a new value, because each covers that field's default or description: `canonical_dump_sha256` (`:56`, the digest of the default dump, `scripts/check_config_facade.py:1083`), and the `schema_sha256` of `PerceptionConfig` (`:2739`) and of `SystemConfig` (`:3472`, whose schema embeds `PerceptionConfig`'s), each the digest of `model_json_schema()` (`:976`, `:981`), which keeps every field's default and description (amendment 5, measured in c3-m1). Any other changed line, or `--update-baseline` refusing (it refuses while a computed environment name exists), is a hard stop with the output.
- **G-D (amendment 6; measure, after P-35).** The golden is never re-captured; two values are copied from the test's own output. (1) `d:/ProbOS/.venv/Scripts/pytest.exe "tests/test_ad1152_agentic_correlation.py::test_default_off_matches_pinned_base" -q -n 0 -p no:randomly` fails at the `default_config_sha256` key (`:600`, with `_DEFAULT_CONFIG_RULE`'s text); copy the actual digest into the golden's `observation.default_config_sha256` (`:17`). (2) The same command fails at `:602`, so `:599-601` passed and no other key moved; copy the actual digest into `observation_sha256` (`:15`). (3) The same command passes, and so do `tests/test_ad1152_agentic_correlation.py` and `tests/test_ad1152_crew_token_usage.py` whole. `git diff -U0 -- tests/fixtures/ad1152_agentic_off_golden.json` shows exactly those two lines. A failure at any other key or line in (1) or (2), or a third changed line, is a hard stop for the Architect with the output: the flip must move the default dump only.

### The F8 evidence run (orchestrator): the record

**Record (amendment 4; the run is done and is not re-run).** Outcome **as expected** (the outcome table below, first row): #1905 comment 7379953424, 2026-12-03 13:31Z; run 13:27-13:29Z by the orchestrator. The lock was read at `origin/main` `54505c33` (`uv.lock` unchanged since `f87a132b`); uv 0.10.9; `uv export --locked --no-dev --no-emit-project --extra crew-tools` gave 173 requirement lines; both interpreters were under `G:\f8-crew-tools`, Python 3.12.13 on Windows 11; the script below, sha256 `ECAA93A50A57AEB65401B09F6E58D3E00008B2E808D81F3D3506B212E11122A2`, ran with `python -I`. `venv-new` (`cryptography=50.0.2 soupsieve=4.0 beautifulsoup4=4.15.0 pdfminer.six=20260107 markdownify=1.2.3 markitdown=0.1.6 pypdf=6.21.4 reportlab=5.0.0 lxml=6.1.0`): `pdfminer_aes256`, `markdownify` and `markitdown` ok; `soupsieve_has` `plain` a `SelectorSyntaxError`, `nostrict` 1. `venv-control` (cryptography 48.0.0, soupsieve 2.9.1): the first three ok; `plain` 1, `nostrict` null. No repository line changed. **F8 is ticked** in #1905's body with a sub-bullet citing comment 7379953424 (read 2026-12-04). Not run: Linux, and the vessel's interpreter. Everything below in this subsection is the record of what ran and is not a step of C3. The script is kept unchanged so that the recorded sha256 still names it, since the comment cites it only by hash. The outcome table and the stop rules no longer apply.

**Where.** `G:\f8-crew-tools` (outside every checkout; the gate's scratch drive). Never `D:\ProbOS\.venv`, which other lanes use: no `uv sync`, no `UV_PROJECT_ENVIRONMENT`, no install into it. The lock is read from a clean worktree at `origin/main` (record its HEAD); `uv export` writes only the named output file.

**Commands** (PowerShell, from that worktree's root):
```
$root = 'G:\f8-crew-tools'
if (Test-Path $root) { throw "stop: $root exists" }
New-Item -ItemType Directory -Path $root | Out-Null
git rev-parse HEAD
uv --version
uv export --locked --no-dev --no-emit-project --extra crew-tools -o $root\req-new.txt
uv venv $root\venv-new --python 3.12
uv pip install --python $root\venv-new\Scripts\python.exe --require-hashes --no-deps -r $root\req-new.txt
uv venv $root\venv-control --python 3.12
uv pip install --python $root\venv-control\Scripts\python.exe --require-hashes --no-deps -r $root\req-new.txt
uv pip install --python $root\venv-control\Scripts\python.exe --no-deps "cryptography==48.0.0" "soupsieve==2.9.1"
# save the script below as $root\f8_rows.py, then:
Get-FileHash -Algorithm SHA256 $root\f8_rows.py
& $root\venv-new\Scripts\python.exe -I $root\f8_rows.py --out $root\new.json
& $root\venv-control\Scripts\python.exe -I $root\f8_rows.py --out $root\control.json
```

**The rows script** (`f8_rows.py`; kept unchanged in this contract as the record of what ran; not a repository script and not run again):
```python
"""#1905 F8: the crew-tools rows batch C of #1881 could not run, plus the soupsieve row #1905 F9 cites.

Rows: pdfminer_aes256 (pdfminer.six reads an AES-256 PDF through cryptography), markdownify, markitdown
(an HTML page and a plain PDF), soupsieve_has (what `div:has(p b)` does). Prints one line per row and
writes JSON to --out. Exit 0 when every row ran, 2 when a package is missing. It reads and writes only a
temporary directory and --out; run it with `python -I` in a scratch interpreter, never the vessel's.
"""
from __future__ import annotations

import argparse
import importlib.metadata as metadata
import json
import platform
import sys
import tempfile
import traceback
from pathlib import Path

PACKAGES = ("cryptography", "soupsieve", "beautifulsoup4", "pdfminer.six", "markdownify", "markitdown",
            "pypdf", "reportlab", "lxml")
MARKER = "F8 crew tools row"
PASSWORD = "f8-row"
HTML = ('<html><body><h1>F8 title</h1><p><b>bold</b> and <a href="https://example.invalid/x">a link</a></p>'
        "<div><p><b>nested</b></p></div></body></html>")


def _plain_pdf(path: Path) -> None:
    from reportlab.pdfgen import canvas
    page = canvas.Canvas(str(path))
    page.drawString(72, 720, MARKER)
    page.save()


def row_pdfminer_aes256(work: Path) -> dict:
    from pdfminer.high_level import extract_text
    from pypdf import PdfReader, PdfWriter
    plain = work / "plain-aes.pdf"
    _plain_pdf(plain)
    writer = PdfWriter(clone_from=PdfReader(plain))
    writer.encrypt(user_password=PASSWORD, owner_password=None, algorithm="AES-256")
    locked = work / "aes256.pdf"
    with locked.open("wb") as handle:
        writer.write(handle)
    encrypted = PdfReader(locked).is_encrypted
    text = extract_text(str(locked), password=PASSWORD)
    return {"ok": bool(encrypted and MARKER in text), "encrypted": encrypted, "text": text.strip()[:80]}


def row_markdownify(work: Path) -> dict:
    from markdownify import markdownify
    out = markdownify(HTML)
    ok = "F8 title" in out and "**bold**" in out and "[a link](https://example.invalid/x)" in out
    return {"ok": ok, "output": out.strip()[:200]}


def row_markitdown(work: Path) -> dict:
    from markitdown import MarkItDown
    page = work / "page.html"
    page.write_text(HTML, encoding="utf-8")
    plain = work / "plain-md.pdf"
    _plain_pdf(plain)
    converter = MarkItDown()
    html_text = converter.convert(str(page)).text_content
    pdf_text = converter.convert(str(plain)).text_content
    return {"ok": "**bold**" in html_text and MARKER in pdf_text,
            "html": html_text.strip()[:200], "pdf": pdf_text.strip()[:80]}


def row_soupsieve_has(work: Path) -> dict:
    import soupsieve
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(HTML, "html.parser")
    try:
        plain: object = len(soup.select("div:has(p b)"))
    except soupsieve.SelectorSyntaxError as exc:
        plain = "SelectorSyntaxError: " + str(exc).splitlines()[0]
    flag = getattr(soupsieve, "NOSTRICT", None)
    nostrict = None if flag is None else len(soup.select("div:has(p b)", flags=flag))
    return {"ok": True, "plain": plain, "nostrict": nostrict}


ROWS = (row_pdfminer_aes256, row_markdownify, row_markitdown, row_soupsieve_has)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    versions = {}
    for name in PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            print(f"premise: {name} is not installed", file=sys.stderr)
            return 2
    print("packages:", " ".join(f"{name}={version}" for name, version in versions.items()))
    results = {}
    with tempfile.TemporaryDirectory(prefix="f8-rows-") as scratch:
        for row in ROWS:
            name = row.__name__.removeprefix("row_")
            try:
                results[name] = row(Path(scratch))
            except Exception as exc:  # a row that raises is a recorded difference, not a crash
                results[name] = {"ok": False, "error": f"{type(exc).__name__}: {exc}",
                                 "where": traceback.format_exc().splitlines()[-3:]}
            print(f"row {name}: {'ok' if results[name]['ok'] else 'DIFFERS'} {json.dumps(results[name])[:300]}")
    record = {"python": sys.version, "platform": platform.platform(), "packages": versions, "rows": results}
    args.out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**What is recorded** (one comment on #1905): the worktree HEAD; `uv --version`; the script's sha256; both `packages:` lines; every row line of both runs; the verdict below. Then tick F8 with a sub-bullet in the body's style. No repository line changes when the expected outcome holds: nothing in the repository claims these rows, and the #1905 item is the record.

**Expected** under `venv-new`: `pdfminer_aes256`, `markdownify` and `markitdown` print `ok`; `soupsieve_has` prints `plain` as a `SelectorSyntaxError: ...` line and `nostrict` as `1`. Under `venv-control`: the first three `ok`; `soupsieve_has` `plain` `1`, `nostrict` `null` (2.9.1 has no `NOSTRICT`).

| Outcome | Meaning | Action |
|---|---|---|
| As expected | F8 holds under the locked versions | Record and tick F8 |
| A row DIFFERS under new, ok under control | A change in batch C's versions reaches that row | Bring both JSON records to the Architect; a repair is a new contract under #1905, not C3 |
| A row DIFFERS under both | Not caused by batch C (a script, platform or package issue) | Record it with its error; the Architect decides whether it is a finding |
| `soupsieve_has` not as expected under new | F9's premise is wrong | The Architect revisits F9's DECISIONS bullet (a prompt-only amendment to C3, or a new item if C3 has merged) |

**Stop rules.** Stop and report, changing nothing, when: `uv export --locked` fails (the lock on main is stale, itself a finding); an install fails (record its last lines; do not retry with other flags); the script exits 2; the control's extra install fails (then record the new run alone and say the control is missing); the run passes 60 minutes; free space on `G:` falls under 15 GB. After the comment is posted, delete `G:\f8-crew-tools`.

### Row F12-R1 (orchestrator): huggingface-hub's lock on Linux when flock is unavailable

**Why Linux, and why a GitHub-hosted runner.** The source was read on Windows (section 1, F12), but Windows cannot run it: there `FileLock` is the Windows lock and `UnixFileLock` a stub. The Captain's host has no Linux runtime. GitHub-hosted standard runners are free in public repositories (GitHub Docs, "GitHub Actions billing", read 2026-12-02), and `seangalliher/ProbOS` is public (`gh search repos`, 2026-12-02). The `push` and `pull_request` triggers of every workflow on `main` name only `main` (`ci.yml:4-7`, `docs.yml:4-5`, `ml-path.yml:10-18`; `ml-path.yml`'s schedule and manual triggers do not fire on a push), so a push to the scratch branch runs this row's workflow and nothing else.

**What it touches.** One branch ref on `origin`, `scratch/bf-1008-f12-flock-row`: one commit on `origin/main` that adds the two files below and nothing else, never opened as a pull request, never merged, deleted after the run. Nothing on `main` changes. The run and its log stay in the repository's Actions history until GitHub's log retention removes them; the #1905 comment carries the record verbatim, so the evidence does not depend on that retention. About 5 runner-minutes (C2's `ml-path` job, which installs the same lock the same way, took 1 min 21 s with model downloads; `timeout-minutes: 15` bounds it). No secret is read; the token is `contents: read`. The branch is not the configured work branch and carries no `src/` or `tests/` change, so the gate receipt that governs pushing work (**Gate, Batch and Push**) does not apply to it, and it cannot advance anything.

**Who and when.** The orchestrator, at any time (C3-0b); it uses no host resource and takes no gate lock. It does not need the Captain.

**Commands** (from a clean worktree; record each command's output):
```
git fetch origin
git worktree add <scratch-worktree> -b scratch/bf-1008-f12-flock-row origin/main
# in that worktree: write the two files below exactly, then
git add .github/workflows/f12-flock-row.yml scratch-f12/f12_flock_row.py
git diff --cached --stat        # exactly these two files, both new
git commit -m "#1905 F12-R1: scratch evidence row, never merged (Refs #1905)"
git rev-parse HEAD              # record it
git push origin scratch/bf-1008-f12-flock-row
gh run list --branch scratch/bf-1008-f12-flock-row --limit 5 --json databaseId,headSha,status,conclusion,url
gh run watch <databaseId> --exit-status
gh run view <databaseId> --log
git push origin --delete scratch/bf-1008-f12-flock-row
git ls-remote origin scratch/bf-1008-f12-flock-row   # prints nothing
git worktree remove <scratch-worktree>
git branch -D scratch/bf-1008-f12-flock-row
```
Pick the run whose `headSha` is the recorded commit. Never open a pull request from the branch.

**The workflow** (`.github/workflows/f12-flock-row.yml`, on the scratch branch only; its uv setup copies `ml-path.yml:51-62`, so C2's lock rules would accept it):
```yaml
name: F12 flock row (scratch, never merged)

# #1905 F12, row F12-R1 (BF-1008): runs once on a push to its scratch branch, which is never merged and is
# deleted after the run. The record is the log of the last step.
on:
  push:
    branches: ['scratch/bf-1008-f12-flock-row']

permissions:
  contents: read

env:
  UV_LOCKED: "1"

jobs:
  f12-flock-row:
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install uv
        uses: astral-sh/setup-uv@v5
        with:
          version: "0.10.9"
          enable-cache: false

      - name: Install the locked dependencies
        run: uv sync --locked

      - name: Run row F12-R1
        timeout-minutes: 5
        run: |
          git rev-parse HEAD
          sha256sum scratch-f12/f12_flock_row.py
          .venv/bin/python -I scratch-f12/f12_flock_row.py
```

**The row script** (`scratch-f12/f12_flock_row.py`, on the scratch branch only; kept in this contract):
```python
"""#1905 F12, row F12-R1: huggingface-hub's WeakFileLock when flock is unavailable, on Linux, at the lock's
versions. Report-only: it prints what happened and judges nothing.

Sub-rows, each on a fresh lock path in a temporary directory with WeakFileLock(timeout=5):
- control: fcntl.flock untouched (the native lock);
- enosys: fcntl.flock raises OSError(ENOSYS), the errno filelock's own fallback keys on;
- enolck: fcntl.flock raises OSError(ENOLCK), an errno flock(2) documents.
Each records the lock's class, the warnings, huggingface-hub's log lines, whether the lock file exists while
held and after the block, and any exception. The text huggingface-hub's fallback tests for is also counted in
filelock's installed Python files. Exit 0 when every sub-row ran, 2 on a failed premise.
"""
from __future__ import annotations

import errno
import importlib.metadata as metadata
import json
import logging
import platform
import sys
import tempfile
import traceback
import warnings
from pathlib import Path

EXPECTED = {"filelock": "4.2.1", "huggingface-hub": "1.13.0"}
HUB_TEXT = "use SoftFileLock instead"
SUB_ROWS = (("control", None), ("enosys", errno.ENOSYS), ("enolck", errno.ENOLCK))


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(f"{record.levelname} {record.name}: {record.getMessage()}")


def sub_row(fcntl, work: Path, name: str, code: int | None) -> dict:
    from huggingface_hub.utils._fixes import WeakFileLock

    def unavailable(fd: int, operation: int) -> None:
        raise OSError(code, f"F12-R1: flock answers {errno.errorcode[code]}")

    lock_path = work / f"{name}.lock"
    hub_logger = logging.getLogger("huggingface_hub")
    capture = _Capture()
    level = hub_logger.level
    hub_logger.addHandler(capture)
    hub_logger.setLevel(logging.DEBUG)
    real = fcntl.flock
    result: dict = {"lock_class": None, "held_file": None, "error": None}
    try:
        if code is not None:
            fcntl.flock = unavailable
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                with WeakFileLock(lock_path, timeout=5) as lock:
                    result["lock_class"] = type(lock).__name__
                    result["held_file"] = lock_path.exists()
            except Exception as exc:  # Timeout, OSError, NotImplementedError: each is a recorded outcome
                result["error"] = f"{type(exc).__name__}: {exc}"
                result["where"] = traceback.format_exc().splitlines()[-4:]
        result["warnings"] = [f"{item.category.__name__}: {item.message}" for item in caught]
    finally:
        fcntl.flock = real
        hub_logger.removeHandler(capture)
        hub_logger.setLevel(level)
    result["after_file"] = lock_path.exists()
    result["hub_log"] = capture.lines
    return result


def main() -> int:
    if not sys.platform.startswith("linux"):
        print(f"premise: not Linux ({sys.platform})", file=sys.stderr)
        return 2
    import fcntl

    versions = {name: metadata.version(name) for name in EXPECTED}
    print("packages:", " ".join(f"{name}={version}" for name, version in versions.items()))
    if versions != EXPECTED:
        print(f"premise: versions {versions} differ from the lock's {EXPECTED}", file=sys.stderr)
        return 2
    files = [path for path in metadata.files("filelock") or [] if str(path).endswith(".py")]
    hits = sum(HUB_TEXT in Path(path.locate()).read_text(encoding="utf-8") for path in files)
    print(f"filelock python files: {len(files)}; holding {HUB_TEXT!r}: {hits}")
    rows = {}
    with tempfile.TemporaryDirectory(prefix="f12-row-") as scratch:
        for name, code in SUB_ROWS:
            rows[name] = sub_row(fcntl, Path(scratch), name, code)
            print(f"row {name}: {json.dumps(rows[name], sort_keys=True)}")
    record = {"python": sys.version, "platform": platform.platform(), "packages": versions,
              "filelock_py_files": len(files), "hub_text_hits": hits, "rows": rows}
    print("record: " + json.dumps(record, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**Expected, from reading only** (nothing has run it): `hub_text_hits` 0; `control` a native class (`UnixFileLock`), no error, `held_file` true, `after_file` true (the native lock leaves its file, `_unix.py` L73-75), no warning; `enosys` class `SoftFileLock`, no error, `held_file` true, a `UserWarning: flock not supported on this filesystem, falling back to SoftFileLock`, and no hub log line containing `Falling back to SoftFileLock` (the hub's own branch is not reached); `enolck` an `OSError` naming errno 37 or a `Timeout`, recorded and not judged.

**Outcomes** (judge in this order; the first that matches applies):

| Outcome | When | What F12 gets |
|---|---|---|
| D | No record: the run never started within 10 minutes of the push; a step before the row failed and its one permitted rerun failed too; the script exited non-zero or printed a `premise:` line; or `control` did not get a native lock without error | Post on #1905 what happened (run URL, the failing step's last lines). F12 and #1905 stay open with that reason. No second attempt without the Architect. |
| C | `enosys` has an `error` (any exception) | The fallback does not trigger at the locked versions: the defect F12 suspected. Post the record and the prepared upstream text below on #1905, **not upstream**. Captain report (below). F12 stays open until the Captain posts it (the link is recorded) or declines (recorded with the reason); then tick F12 with a sub-bullet. No ProbOS code change. |
| B | `enosys` acquired without an error, but its class is not `SoftFileLock`, or filelock's warning is missing, or a hub log line holds `Falling back to SoftFileLock`, or `hub_text_hits` is not 0 | Post the record; F12 stays open; the Architect classifies the difference (a recorded fact, or a new finding under the filing policy). |
| A | `enosys` as expected | F12 is not a defect at the locked versions: filelock 4.2.1 falls back to `SoftFileLock` by itself on `ENOSYS`, so huggingface-hub's text test is unreachable and harmless, and no upstream report is due (the issue's direction reports only when the fallback does not trigger). Post the record and tick F12 with a sub-bullet in the body's style: run URL, the scratch commit, the `enosys` line, the `enolck` result as a recorded fact (a flock-less filesystem that answers another errno fails with filelock's own error, the reach the issue already states). |

**Stop rules.** One rerun (`gh run rerun <id>`) is allowed only for a runner-side failure whose log shows no output of the row step (a lost runner, a network error during `uv sync`); a second failure is outcome D. Never change the script, the versions or the flags to get a different result. In every outcome, delete the branch and confirm `git ls-remote` prints nothing for it before posting.

**What is recorded** (one comment on #1905): the scratch commit, the run URL, the script's sha256 as the log prints it, the `packages:` line, the `filelock python files` line, the three `row` lines, the outcome letter and the action taken, and the branch's deletion.

**Record (amendment 2; the row ran once and is not re-run).** Outcome **A** (the outcome table above, first match): #1905 comment 7356181416, 2026-12-02 19:26Z. Actions run 46950236267 on `ubuntu-latest` (one attempt; started 19:18:32Z, succeeded 19:19:51Z, after `uv sync --locked`); scratch commit `be88974ffebe92a3320b6c999d454c89f1829d09`; script sha256 `629a2812918b418c1bced5e4729d22bf86153121623cdea2d276de8363a6183c`; `packages: filelock=4.2.1 huggingface-hub=1.13.0`; `filelock python files: 23; holding 'use SoftFileLock instead': 0`; `control` `UnixFileLock`, no error; `enosys` `SoftFileLock`, no error, filelock's `UserWarning: flock not supported on this filesystem, falling back to SoftFileLock`, empty `hub_log`; `enolck` `OSError: [Errno 37]` (a recorded fact: filelock's own error, the reach the issue already states). The branch is deleted (the comment: `git ls-remote` prints nothing for it). **F12 is ticked** in #1905's body with a sub-bullet citing comment 7356181416 (read 2026-12-03). No upstream report is due; no ProbOS change follows.

**Captain report (outcome C only).** Required decision: whether the upstream report below is posted, in the Captain's name, on the project the addressee rule names. Recommendation: post it; the record is reproducible and the report is two paragraphs. Nothing in ProbOS waits on the answer (the hub cache is on a local disk), so F12 is the only item it holds open.

**Prepared upstream text (outcome C; prepared, not posted).** Addressee: `tox-dev/filelock` when `rows.enosys.error` is an `OSError` naming `ENOSYS` (filelock's own documented fallback did not engage); `huggingface/huggingface_hub` otherwise (a `Timeout` or a `NotImplementedError` from `WeakFileLock`). Fill the angle brackets from the record:
```
Title: SoftFileLock fallback does not engage when flock() fails with ENOSYS (filelock 4.2.1, huggingface_hub 1.13.0)

Environment: Linux (GitHub-hosted ubuntu-latest, <record.platform>), Python <record.python>, filelock 4.2.1,
huggingface_hub 1.13.0.

What happens: with fcntl.flock patched to raise OSError(errno.ENOSYS), the errno filelock treats as "flock is
missing", huggingface_hub.utils._fixes.WeakFileLock(path, timeout=5) ends with: <rows.enosys.error>
Last frames: <rows.enosys.where>

Expected: a SoftFileLock. filelock documents fallback_to_soft=True as keeping the fallback to SoftFileLock when
flock returns ENOSYS, and WeakFileLock's docstring says it defaults to a SoftFileLock when the filesystem does not
support flock. WeakFileLock's own fallback tests the error text for "use SoftFileLock instead", which none of
filelock 4.2.1's <record.filelock_py_files> Python files contains.

Reproduction: the script below (Linux, the two versions above); full log of our run: <run URL>.

<the row script from this contract, pasted whole in a code block>

Context: found while auditing the dependencies of an open-source project; our model cache is on a local disk,
so we are not blocked.
```

## 7. Mutation rows

The Architect did not run these (a drafting call, no pytest). Mutate one place, keeping a `.mutbak`; run the named test file(s); restore. **One campaign of record:** record the sha256 of every mutated file first (`tests/test_bf873_event_log_chain_concurrency.py`, `tests/test_bf1008_c3_pinned_installs.py`, `docs.yml`, both `docs/requirements.*`, the Dockerfile, the cowork `requirements.txt`, `dependabot.yml`, `THIRD_PARTY_LICENSES.md`, `src/probos/knowledge/embeddings.py`, and from amendment 2 `src/probos/config.py`, and from amendment 3 `pyproject.toml`, and from amendment 6 `docs/development/config-profiles.yaml`). If the committed files match, the orchestrator does not repeat it. Rows on the shared test file `tests/test_bf1008_c3_pinned_installs.py` run one after another in one worktree.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| C3-M0 | none | all pass (25 in the new file; the bf873 file +3) |
| C3-M1 | `_child_rows`: the `except` body becomes `raise` (no tolerance) | `test_poll_waits_out_a_writer_holding_the_lock_past_busy_timeout` (`OperationalError`) |
| C3-M2 | `_child_rows`: the `except` body becomes `return None` (every error tolerated) | `test_poll_raises_an_error_that_is_not_a_lock` |
| C3-M3 | `_await_child_row`: `locked += 1` -> `pass` | `test_poll_waits_out_...` (its `locked >= 1` premise) |
| C3-M4 | `_await_child_row`: delete the `if time.monotonic() >= deadline:` check and its `pytest.fail` | `test_poll_fails_its_premise_when_no_child_row_lands` (`TimeoutError` from `wait_for`, not the premise failure) |
| C3-M5 | `docs.yml`: the install -> `pip install mkdocs-material` | `test_docs_job_installs_only_the_hash_locked_requirements` |
| C3-M6 | `docs.yml`: drop `--require-hashes` | the same test |
| C3-M7 | `docs.yml`: add `env: {PIP_INDEX_URL: https://example.invalid/simple}` to the install step | the same test (its env rule alone) |
| C3-M8 | `docs.yml`: delete the `'.github/workflows/docs.yml'` path | `test_docs_workflow_runs_when_its_own_files_change` |
| C3-M9 | `docs/requirements.txt`: the `mkdocs==<v> \` line and its `--hash` lines become `mkdocs==<v>` | `test_docs_requirements_are_hash_locked` (`unhashed: mkdocs`) |
| C3-M10 | `docs/requirements.in`: `mkdocs-material==9.8.2` -> `mkdocs-material>=9.8` | `test_docs_requirements_pin_the_declared_mkdocs_material` |
| C3-M11 | checker `_exact`: drop `specifiers[0].operator == "==" and ` | REJECT `range` |
| C3-M12 | checker `_exact`: drop ` and "*" not in specifiers[0].version` | REJECT `wildcard` |
| C3-M13 | checker: delete the `elif requirement.url:` branch | REJECT `url` (gives `not-exact: mkdocs`) |
| C3-M14 | checker: delete the `if line.startswith("-"):` block | REJECT `index-option`, `editable` (each gives `not-a-requirement: ...`) |
| C3-M15 | checker: delete the `bad-hash` branch | REJECT `short-hash` |
| C3-M15a | checker: delete the `if others:` branch (`elif requirement.url:` becomes the first test) | REJECT `trailing-option` |
| C3-M16 | Dockerfile: the install line -> `RUN pip install --no-cache-dir "Pillow==10.4.0" -r /opt/probos-cowork/requirements.txt` | `test_cowork_image_installs_its_cohort_from_the_requirements_file` |
| C3-M17 | Dockerfile: delete the `COPY requirements.txt ...` line | the same test |
| C3-M18 | cowork `requirements.txt`: delete `lxml==5.3.0` | `test_cowork_requirements_are_exact_pins_of_the_cohort` |
| C3-M19 | cowork `requirements.txt`: `Pillow==10.4.0` -> `Pillow>=10.4.0` | the same test (`not-exact: pillow`) |
| C3-M20 | `dependabot.yml`: delete the `/docker/cowork-base` entry | `test_it_watches_exactly_the_declared_lockfile_directories` |
| C3-M21 | `dependabot.yml`: the `/docs` entry's group `update-types` -> `["patch"]` | `test_each_directory_has_one_security_group_for_minor_and_patch` |
| C3-M22 | register: delete the `## multi-qa-MiniLM-L6-cos-v1 (AD-584)` heading line | `test_the_register_has_an_entry_for_each_model_the_vessel_loads`, `test_each_model_entry_has_one_disposition_line[embedding]` |
| C3-M23 | register: delete the facenet entry's `- Disposition:` line | `test_each_model_entry_has_one_disposition_line[facenet]` |
| C3-M24 | register: in P-20's face-embedding line, `pretrained="vggface2"` -> `pretrained=vggface2` | `test_the_register_has_an_entry_for_each_model_the_vessel_loads` |
| C3-M25 | `src/probos/knowledge/embeddings.py:29`: `"multi-qa-MiniLM-L6-cos-v1"` -> `"all-mpnet-base-v2"` (restore at once; amendment 1: not `all-MiniLM-L6-v2`, which now has an entry, so that swap would rightly pass) | `test_the_register_has_an_entry_for_each_model_the_vessel_loads` (a model swap needs a register entry) |
| C3-M26 | register: delete the `## all-MiniLM-L6-v2 (Chroma's fallback embedding model)` heading line | `test_the_register_has_an_entry_for_each_model_the_vessel_loads`, `test_each_model_entry_has_one_disposition_line[chroma-fallback]` |
| C3-M27 | register: delete the Chroma fallback entry's `- Disposition:` line | `test_each_model_entry_has_one_disposition_line[chroma-fallback]` |
| C3-M28 (amendment 2) | register: the embedding entry's disposition text up to the marker -> `- Disposition: pending the Captain's decision on #1905 (F14). ` (the marker kept) | `test_each_model_entry_has_one_disposition_line[embedding]` (its "pending" assertion; the count assertion passes) |
| C3-M29 (amendment 2) | `src/probos/config.py`: `identity_resolver_enabled: bool = Field(default=False,` -> `default=True,` | `tests/test_ad742b_face_embedding_identity.py::test_perception_config_identity_resolver_enabled_default` (expected, not claimed: `tests/test_config_reference_current.py` too, since the committed reference then says `False`) |
| C3-M30 (amendment 3) | `pyproject.toml:103` only (the `[project.optional-dependencies]` entry): `"pytest-asyncio>=0.23.6",` -> `"pytest-asyncio>=0.23",` (the lock is not regenerated) | `tests/test_ad1391_selected_gate.py::test_the_run_targets_are_tests_or_one_argument_file` |
| C3-M31 (amendment 3) | `pyproject.toml:161` only (the `[dependency-groups]` entry): the same | the same test |
| C3-M32 (amendment 6) | `docs/development/config-profiles.yaml`: delete P-34's `- perception.identity_resolver_enabled` line | `tests/test_ad1185_config_profiles.py::test_the_checker_passes_on_the_committed_tree`, `::test_the_checker_cli_exits_zero`, `::test_the_census_covers_every_default_off_flag` (the checker's "in neither flags: nor unclassified_flags:" error) |
| C3-M33 (amendment 6) | `docs/development/config-profiles.yaml`: the census's `default_false: 230` -> `229` | `tests/test_ad1185_config_profiles.py::test_the_measured_census_matches_the_manifest_header` |

Not rows: comment and wording edits (P-26's docstring included); P-27's fallback literal (unreachable while `_perception_cfg` is a `PerceptionConfig`, which always has the field; no test reaches it: section 14); the witnesses W-D1, W-D2, W-L and G-C (their outputs are recorded instead); the Dockerfile's build (no Docker lane: section 14); row F12-R1 (an evidence run on a scratch branch, no repository file); amendment 3: P-31's documentation line, and `uv.lock` (generated: CI's `--locked` sync and `uv lock --check` refuse a lock that disagrees with `pyproject.toml`). Amendment 6: P-33's other four counts and its `measured_at_commit` text (no test or check reads them; they are the manifest's record, measured by the orchestrator's probe); P-35's assertion (by reading, C3-M29's mutant fails it, and G-D's first run is the red witness for the digests); G-D (its output is recorded instead).

## 8. Gate, CI evidence and completion

The orchestrator runs every step, after C3 is reviewed and committed and `main` (with B4a) is merged in.

1. **One broad gate, without a flag:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1008-c3 --receipt logs/gates/bf-1008-c3.receipt.json`, with the worker count from the **Gate workers** rule in `.github/agents/orchestrator.agent.md`. Accept only exit 0, a valid receipt, `failed_nodeids == []` and `tested_tree` equal to `git rev-parse HEAD^{tree}`. Measure after it: the new file collected 25; the skip total did not grow because of C3.
2. **Push one PR:** title `#1905 C3: chain-test poll, pinned installs outside the lock, model register facts (Refs #1905)`, no release word in the title or body. The body says that after the merge GitHub is expected to open Dependabot alerts on `docker/cowork-base/requirements.txt` (the cohort is visible for the first time), and that face identity is now off by default (`perception.identity_resolver_enabled`, the Captain's F14 decision; `config/system.yaml` still turns it on). It also says: "Also repairs #1968 F1 in passing: both pytest-asyncio floors move from `>=0.23` to `>=0.23.6`, with the lock's two specifier lines regenerated by uv 0.10.9. It is recorded on #1968 (comment 7400697571) and is not a #1905 checklist item."
3. **Read the PR's CI before merging:** `gh pr checks <PR>`, every check green. `docs.yml` does not run on a pull request (push to `main` only); W-D2 is its pre-merge evidence. `ml-path.yml` runs on this pull request because `uv.lock` changes (`ml-path.yml:12-13`); it must be green.
4. **After the merge:**
   - `gh run list --workflow docs.yml --branch main --event push --limit 1 --json databaseId,conclusion,headSha`: `success` on the merge commit (the merge changes `docs/**` and the workflow, so it runs). If it fails on the install, the docs site is not redeployed but stays as it was: bring the log to the Architect; the remedy is a recompile or a pin change in a new candidate, never `continue-on-error` or a return to an unpinned install.
   - `gh api "repos/seangalliher/ProbOS/dependabot/alerts?state=open&ecosystem=pip&per_page=100" --jq "[.[].dependency.manifest_path] | group_by(.) | map({(.[0]): length}) | add"`: record the count per manifest. If none appear for `docker/cowork-base/requirements.txt` within 24 h, record `gh api repos/seangalliher/ProbOS/dependency-graph/sbom --jq "[.sbom.packages[].name] | map(select(test(\"pillow|mkdocs\"; \"i\")))"` instead and bring it to the Architect (not a stop: the Dependabot entry is still in place).
   - Tick on #1905, each with a sub-bullet in the body's style (PR, merge commit, evidence): **F2**, **F3** (the decision: tracked, refresh on the first security pull request), **F9** (the decision and its reason), **F15** (the docs push run). **F8** is already ticked (comment 7379953424); nothing to do. **F14** (amendment 2): tick it, with a sub-bullet: the three models' facts and the Captain's dispositions are in the register, face identity is off by default (`config/system.yaml` keeps it on, by the Captain's instruction), and the Apache-2.0 claims are gone from the register and `identity.py`; cite comment 7353462274 and name AD-1419 (#2030) as the replacement study. **F12** is already ticked (outcome A, comment 7356181416); nothing to do. When every item is ticked, #1905 can close (the orchestrator's closure step; no release word in the PR).
   - **#1968 F1** (amendment 3): no #1905 tick. Post one line on #1968: the pull request and the merge commit, for its closing comment.
5. **No vessel restart is needed for behaviour** (amendment 2): the default change applies only where the key is absent, and the tracked `config/system.yaml:1790` sets it `true`; P-26 is a docstring; P-27's fallback is unreachable on a `PerceptionConfig`. Restart at the Captain's convenience.

## 9. Tracking

**P-23** (`PROGRESS.md`; a new entry directly above the `#1905 C2` heading line, `:60` at `f87a132b`; `:50` at `374c7d61`)

SEARCH:
```
**#1905 C2 (2026-12-02), BF-1008 residual findings -- F1, F10 and F13: every CI job that runs uv installs the committed lock, the discord extra has its own CI job, and the ML path has its own workflow.**
```
REPLACE:
```
**#1905 C3 (2026-12-02), BF-1008 residual findings -- F2, F3, F9 and F15, and the facts of F14: the chain test's poll waits out a writer's lock, the installs outside uv.lock are exact pins in files Dependabot reads, the licence register records what upstream states for the three models and the Captain's disposition of each, and face identity is opt-in.**
- **F2.** The cross-process chain test's poll (`tests/test_bf873_event_log_chain_concurrency.py`) reads "database is locked" as "not yet" and reads again, within a 60 s deadline; any other error propagates. `TestChildRowPoll` holds EXCLUSIVE from a second connection for longer than the EventLog's busy_timeout and shows the poll still reaches its row. `EventLog` is unchanged.
- **F15.** `.github/workflows/docs.yml`, which holds a write token, installs only `docs/requirements.txt` with `pip install --require-hashes`: mkdocs-material 9.8.2 and every package it needs at an exact version with its sha256, compiled from `docs/requirements.in` by the command in the file's header. The workflow also runs when it changes itself.
- **F3.** The cowork image's Python cohort moves unchanged from its Dockerfile into `docker/cowork-base/requirements.txt`, which the Dockerfile installs. Dependabot gains two security-only pip entries, `/docker/cowork-base` and `/docs`, one group each. No version changes; a refresh waits for the first security pull request there.
- **F9.** Accepted and recorded in DECISIONS; the advertised-library line is unchanged.
- **F14 (facts).** `THIRD_PARTY_LICENSES.md` gains entries for `multi-qa-MiniLM-L6-cos-v1` and for Chroma's fallback model `all-MiniLM-L6-v2`, and corrects the facenet weights line: no licence is stated upstream for the facenet weights or for `multi-qa-MiniLM-L6-cos-v1`, the fallback model's card states Apache-2.0, and both MiniLM models were trained partly on MS MARCO; each statement names a pinned source and its read date.
- **F14 (the Captain's decision, 2026-12-02).** Both MiniLM models are kept, with no bundling and legal review before any commercial distribution. Face identity is opt-in: `PerceptionConfig.identity_resolver_enabled` defaults to false, and its description and the register say what turning it on accepts (weights with no stated licence, a dataset whose download is no longer offered, biometric processing of the people on camera). `config/system.yaml` still turns it on, by the Captain's instruction. The Apache-2.0 claim for the facenet weights is gone from the register and from `src/probos/perception/identity.py`. The generated config reference and facade baseline follow the new default; the config-profile manifest freezes the new default-off flag (census 230), and the default-off agentic golden names the changed default, its two digests refreshed by measurement.
- **#1968 F1 (repaired in passing, not a #1905 item).** Both dev declarations of pytest-asyncio in `pyproject.toml` require `>=0.23.6`: 0.23.0 to 0.23.5 fail with pytest 8.2 on a package whose tests use an async setup function. uv 0.10.9 rewrote only the lock's two specifier lines (the resolved 1.3.0 is unchanged), `contributing.md` states the floor, and the selected-gate test pins both declarations.
- `tests/test_bf1008_c3_pinned_installs.py` guards the docs install, both requirement files, the Dockerfile's install and the register's model entries, each with one decided disposition. F8 and F12's row F12-R1 are evidence runs whose records are on #1905, not in this commit: F8 ran in scratch interpreters outside every checkout (as expected, #1905 comment 7379953424), and F12-R1 ran from a scratch branch that was never merged (outcome A, #1905 comment 7356181416). Contract `prompts/bf-1008-c3-chain-poll-pinned-installs-model-register.md`.

**#1905 C2 (2026-12-02), BF-1008 residual findings -- F1, F10 and F13: every CI job that runs uv installs the committed lock, the discord extra has its own CI job, and the ML path has its own workflow.**
```

**P-24** (`DECISIONS.md`; a new section directly above the `#1905 C2` section, `:77` at `f87a132b`; `:68` at `374c7d61`)

SEARCH:
```
### #1905 C2 -- BF-1008 residual findings F1, F10 and F13: the CI lock guard, the discord-extra job and the ML-path workflow (2026-12-02, #1905)
```
REPLACE:
```
### #1905 C3 -- BF-1008 residual findings F2, F3, F9, F15 and the facts of F14: the chain test's poll, the installs outside uv.lock, soupsieve 4 in crew scripts, the model-weight register (2026-12-02, #1905)

- *Scope.* `tests/test_bf873_event_log_chain_concurrency.py`, `.github/workflows/docs.yml`, `docs/requirements.in`, `docs/requirements.txt` (generated), `docker/cowork-base/` (Dockerfile, `requirements.txt`, README), `.github/dependabot.yml`, `THIRD_PARTY_LICENSES.md`, `tests/test_bf1008_c3_pinned_installs.py`, one test each in `tests/test_ad815d_cowork_base.py`, `tests/test_bf1008_dependabot_config.py` and `tests/test_ad742b_face_embedding_identity.py`, `src/probos/config.py` (one default), `src/probos/perception/identity.py` (its docstring), `src/probos/startup/finalize.py` (one fallback), and the generated `docs/development/config-reference.md` and `docs/development/config-facade-baseline.yaml`, and, from amendment 3 (#1968 F1), `pyproject.toml` (two floors), `uv.lock` (regenerated), `docs/development/contributing.md` (one line) and one assertion in `tests/test_ad1391_selected_gate.py`, and, from amendment 6, `docs/development/config-profiles.yaml` (one frozen flag and its census), one assertion in `tests/test_ad1152_agentic_correlation.py` and the two digests of that test's default-off golden. Contract `prompts/bf-1008-c3-chain-poll-pinned-installs-model-register.md`.
- *F2, the poll's tolerance, not EventLog's.* The failing read was the test's own polling query: events.db keeps SQLite's rollback journal, so a reader waits out a committing writer and can exhaust the 1,666 ms busy_timeout under CI load. The poll treats that as "not yet" inside a 60 s deadline; production is unchanged. Not reproduced from CI; a constructed EXCLUSIVE lock is the test.
- *F15, hash-locked.* A bare `==` pin would leave the transitive set floating in the job that holds the write token. In hash-checking mode pip requires an exact pin and a hash for every requirement and dependency (pip at tag `25.3`, `docs/html/topics/secure-installs.md` L32, L38, L42, L48). The file is generated by `uv --no-config pip compile --universal --generate-hashes`, never by hand. The job keeps pip, so C2's lock guard does not apply to it.
- *F3, tracked; refreshed later.* The cohort moves unchanged into `docker/cowork-base/requirements.txt`, and a security-only Dependabot pip entry watches that directory. A refresh needs a Docker build and the image's smoke test, which neither the gate nor CI runs, so it waits for the first Dependabot pull request there, built and smoke-tested by hand and never merged on CI alone. Reach: only where the operator built the image and runs TaskSessions in it. Not assessed: what a TaskSession decodes with Pillow inside the container.
- *F9, accepted.* With soupsieve 4.0 a crew script's `:has()` that holds a combinator or another `:has()` raises `SelectorSyntaxError` unless it passes `flags=soupsieve.NOSTRICT` (soupsieve changelog at tag `4.0`, L143-146), and `template`, `iframe`, `:checked`, `:required`, `:disabled` and `:enabled` match as that file's 4.0 entry lists (L9-22, L35-37, L48-50, L98-100). The raise reaches the agent through the script's stderr, and the description names libraries, not versions, so `run_python`'s description stays as it is. Revisit if a crew run fails on one of these forms; the note would then go into the description, guarded by `tests/test_bf726_sandbox_description_matches_reality.py`.
- *F14, the facts and the Captain's disposition.* The register states, with pinned sources, that no licence is stated upstream for the facenet weights or for `multi-qa-MiniLM-L6-cos-v1`, that the embedding model's training data includes MS MARCO, whose terms limit it to non-commercial research, and that Chroma's fallback model `all-MiniLM-L6-v2` (loaded only when the first model cannot be) is a conversion of a model whose card states Apache-2.0 and whose training data also includes MS MARCO. The Captain decided on 2026-12-02 (#1905 comment 7353462274): keep the embedding model as the default, record the facts, no bundling, legal review before any commercial distribution; replacing it, which re-embeds every store, is not planned now (#2030 studies replacements). Chroma's fallback follows the same disposition: the same MS MARCO question, a card that states Apache-2.0, and it loads only when the default cannot.
- *F14, face identity opt-in.* The face weights add no stated licence, a dataset whose download is no longer offered, and biometric processing of the people on camera, which is more than a default feature should carry (the Captain's reasoning). `PerceptionConfig.identity_resolver_enabled` defaults to false, and startup's fallback agrees. `config/system.yaml` is not changed: the Captain's vessel keeps face identity, so a source checkout that loads that file still runs it; the register says so. With face identity off the consumer answers "unknown" and makes no LLM call unless a Captain reference photo is configured. The config-profile manifest freezes the new default-off flag in its unclassified list rather than classifying it: a classification would decide what may turn face identity on in a supported profile, which the Captain's decision leaves open. The default-off agentic golden names the changed default, and its two digests are refreshed by measurement, as its own rule requires.
- *F8, evidence, not code.* Its four rows (an AES-256 PDF through pdfminer.six, markdownify, markitdown, soupsieve's `:has()`) ran on 2026-12-03 in scratch interpreters outside every checkout, at the locked versions and against a control with cryptography 48.0.0 and soupsieve 2.9.1, as expected (#1905 comment 7379953424); no repository line changed. The `:has()` row is F9's premise.
- *F12, evidence, not code.* Read in source, filelock 4.2.1 falls back to SoftFileLock by itself when flock answers ENOSYS, which would leave huggingface-hub's own text-keyed fallback unreachable and harmless. Row F12-R1 confirmed it on Linux on 2026-12-02 (outcome A, #1905 comment 7356181416), from a scratch branch that was never merged. No ProbOS code changes: the model cache is on a local disk.
- *#1968 F1, repaired in passing.* The dev floors allowed pytest-asyncio 0.23.0 to 0.23.5, which fail with pytest 8.2 on a package whose tests use an async setup function. Both now require 0.23.6, the first release that passed in the orchestrator's scratch runs (#1968 comment 7387125143). The lock already resolved 1.3.0, so no locked environment changes. It is placed here by the Architect's ruling of 2026-12-04 (#1968 comment 7400697571) and is not a #1905 checklist item.
- *Reversal.* Revert C3's two commits together (reverting only the first leaves the config-profile manifest freezing a flag that is no longer default-off, which its check refuses); face identity's default returns to on, and no persisted format changes; the pytest-asyncio floors return to 0.23. After a revert, the Dependabot alerts for the two requirement files close as the files disappear.

### #1905 C2 -- BF-1008 residual findings F1, F10 and F13: the CI lock guard, the discord-extra job and the ML-path workflow (2026-12-02, #1905)
```

No `AD-` token appears in either tracker hunk, so the ledger gains no row.

**The AD ledger pair** is regenerated after P-23/P-24, never hand-edited:
1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`;
2. `... scripts/gen_ad_ledger.py --check` (exit 0);
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`.

Amendment 2: the hunks name `#2030`, never its AD number, so the rule above still holds. Only the `PROGRESS.md:<line>` and `DECISIONS.md:<line>` references below the insertion points, and the snapshot's `captured_at`, `head` and `subject_count`, are expected to move. Anything else is a hard stop. `docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

- **(a) F2, the poll only.** Only `_child_rows` tolerates a lock, and only an error `_is_database_locked` recognises; every other read of `vessel._db` (the category read, `verify_chain`, `count`) and `test_second_process_cannot_read_the_chain_tail_while_we_hold_reserved` are unchanged. The new lock test's premises (not WAL, at least one locked read, a wait of at least one busy_timeout) make a vacuous pass fail. The writer is released by a spy on `_child_rows` at the first locked read (or by the `finally`), never after a fixed time, so the case does not depend on the platform's busy handler (amendment 5). Every exit path releases and closes the holding connection.
- **(b) F15, the docs job.** Its only two `run` values are the hash-locked install and `mkdocs gh-deploy --force`; no env layer sets a `PIP_` key; `docs/requirements.txt` was written by W-D1's command (its header says so) and every entry has an exact pin and at least one sha256; `docs/requirements.in` pins `mkdocs-material==9.8.2` alone; the workflow's `paths` include the workflow file. C2's guard still accepts every workflow.
- **(c) F3, a move, not a bump.** `docker/cowork-base/requirements.txt` pins exactly the sixteen versions `git show <base>:docker/cowork-base/Dockerfile` pins (versions included, not only names); the Dockerfile's `COPY` source is inside its build context and comes before the install; no package version remains in the Dockerfile; the README's table is replaced by the pointer, with nothing else removed; `tests/test_ad815d_cowork_base.py` changes only the file its office-stack test reads, with the reason inline.
- **(d) Dependabot.** Both new entries have the same keys and shape as the existing three (security group, `open-pull-requests-limit: 0`, weekly, no `ignore`), with unique group names; the test file changes only `EXPECTED_ENTRIES`, one test name and the per-entry ignore assertion.
- **(e) F14, the register.** Every sentence about a third party's terms states only a conclusion its cited source supports, with a tag or commit, a file, lines and a read date (the live VGGFace2 page is marked as not pinnable and is used only for "could not be read"); no licence is asserted that the sources do not state; each `- Disposition:` line carries the Captain's decision as P-20 and P-21 state it (none says "pending") and its marker (three markers: facenet, embedding, Chroma fallback); no other entry changes. The guard's fallback check reads the model name from chromadb (`ONNXMiniLM_L6_V2.MODEL_NAME`) and requires `DefaultEmbeddingFunction()` in `embeddings.py`, so it fails if either side moves.
- **(e2) F14, face identity opt-in (amendment 2).** `PerceptionConfig.identity_resolver_enabled` defaults to `False` and nothing else in `PerceptionConfig` changes; finalize's fallback literal is `False` and the `if` is otherwise unchanged; `identity.py` changes only its docstring and no longer claims a licence for the weights; `config/system.yaml` is untouched; the two generated docs differ from the base only in the `identity_resolver_enabled` row and entry and, in the facade baseline, the three digests G-C names (`:56`, `:2739`, `:3472`), and their `--check` runs pass; P-28 records why the expected default changed.
- **(f) Scope.** No change under `src/` beyond P-25 to P-27, to `pyproject.toml` or `uv.lock` beyond Section 5b, to `ci.yml`, `ml-path.yml`, `tests/test_bf1008_c2_ci_workflows.py`, or any file B4a edits except the trackers and the ledger pair. No change to `ui/package-lock.json`, `desktop/package-lock.json` or `desktop/package.json` (BF-1037's paths). `docs.yml` is the only workflow changed: no file of row F12-R1 (`.github/workflows/f12-flock-row.yml`, `scratch-f12/`) is in the diff.
- **(g) Text rules.** No release word in commit or PR text; no `AD-` token in the tracker hunks; block text is ASCII except the Dockerfile's own em dash in P-11's SEARCH.
- **(h) #1968 F1 (amendment 3).** `pyproject.toml` differs from the base only at :103 and :161 (`>=0.23` -> `>=0.23.6`). `uv.lock` differs only at its two pytest-asyncio specifier lines (:3004, :3032); the resolved 1.3.0, its URLs and hashes are unchanged. `contributing.md` changes only line 190's floor. In the selected-gate test, the pytest assertion is byte-identical, and the new assertion fails if either floor reverts. The build report shows uv 0.10.9 and `uv lock --check` exit 0. "#1968 F1" is not #1905's F1.
- **(i) Amendment 6, the default flip's consumers (round 2, a delta review).** `docs/development/config-profiles.yaml` differs from the base only in P-33's census (three changed counts and `measured_at_commit`) and P-34's one line, in sorted place; no `flags:` row, rule, profile, `admission_rules`, `promotion`, `review` or `unattributable_deltas` text changes. `scripts/check_config_profiles.py --check` exits 0 with `frozen=172, default-OFF flags=230`, and the counts agree with each other (230 + 220 = 450; 86 + 144 = 230). `tests/test_ad1152_agentic_correlation.py` gains only P-35's comment and assertion; the golden differs only at `:15` and `:17`, each the value the test itself reported (G-D), and both golden readers pass. The flip's consumer census is complete: the `SystemConfig()` dumps, the manifest and its readers, the generated docs, the profile and node configs, the ablation lists, the workflows' scripts and the preflight's phases are listed as searched in sections 13 and 14, and nothing else changes.

## 11. What this does NOT change

`src/` beyond P-25 to P-27 (EventLog included), `config/system.yaml` (face identity stays on there), the face-identity consumer and routes (`consumer.py`, `routers/perception.py`), `pyproject.toml` and `uv.lock` beyond the two pytest-asyncio floors (Section 5b; no resolved version changes), the CI workflows (`ci.yml`, `ml-path.yml`) and their guard, the cowork image's package versions, its base image and its entrypoint, `run_python`'s description, the vessel's environment, the licence register's other entries and its policy section, and any other config default, event or standing order; the AD-1185 manifest beyond one frozen line and its census (amendment 6: no flag is classified, and no admission, promotion or review text changes); the AD-1152 golden beyond its two digests. F12 changes no repository file: its row runs from a scratch branch that is never merged. BF-1037's npm paths (`ui/package-lock.json`, `desktop/package-lock.json`, `desktop/package.json`).

## 12. Acceptance criteria

1. P-1 to P-35 each match exactly once at the real base (the orchestrator's oracle). The ledger regenerates with `--check` exit 0, and `tests/test_ad1184_ad_ledger.py` passes.
2. The focused command passes; `tests/test_bf1008_c3_pinned_installs.py` collects 25, and `TestChildRowPoll` 3, and `test_the_run_targets_are_tests_or_one_argument_file` passes.
3. C3-M1 to C3-M33 and C3-M15a are killed as section 7 says (one campaign of record).
4. W-D1, W-D2, W-L and G-C print what section 6 expects; `docs/requirements.txt` comes from W-D1, and the two config docs from G-C.
4a. L-1: uv 0.10.9; `uv lock` and `uv lock --check` exit 0; `uv.lock` differs from the base at exactly its two pytest-asyncio specifier lines.
5. `git diff --stat <base>..HEAD` names only the files of P-24's *Scope* line, the two trackers and the ledger pair. No scratch venv, `site/` or `.mutbak` is tracked.
6. Section 8's gate passes; after the merge the `docs.yml` push run is green on the merge commit and the Dependabot alert counts are recorded.
7. **Met (2026-12-03; checked 2026-12-04): as expected, #1905 comment 7379953424, F8 ticked.** F8's comment is on #1905 with the items section 6 lists. Not a condition of C3's merge: F8 is independent of C3's code.
7a. **Met (2026-12-02; checked 2026-12-03): outcome A, #1905 comment 7356181416, F12 ticked, branch deleted.** F12-R1's comment is on #1905 with the items section 6 lists and its outcome letter; F12's checkbox matches that outcome (section 8, step 4); `git ls-remote origin scratch/bf-1008-f12-flock-row` prints nothing. Not a condition of C3's merge: F12-R1 is independent of C3's code.
8. Section 10's properties hold.
8a. Amendment 6: `scripts/check_config_profiles.py --check` exits 0 (`frozen=172, default-OFF flags=230`), `run_test_gate.py --preflight-only` passes every phase, and G-D's three runs went as section 6 says, with exactly two golden lines changed.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-12-02, at `374c7d61`; amendment 2: 2026-12-03, at `f87a132b`)

| Claim | Command | Hit |
|---|---|---|
| base | `git log --oneline -3` | `374c7d61 Merge pull request #2028 from seangalliher/feat/bf-1008-c2-20261202` |
| F2 helpers and calls | Grep `def _child_rows\|def _await_child_row\|...` in the bf873 test; Read `:360-529` | inner defs `:391-396`, `:398-403`; calls `:418`, `:424`; class `:367`; the other cross-process test `:447-514` uses `_await_marker`; `TestWriteBudgetIsBounded` `:517` |
| F2 imports | Read `:1-27` | `import asyncio`, `logging`, `sys`, `time` `:12-15`; `default_factory` `:19`; `_CHAIN_BUSY_TIMEOUT_MS`, `_is_database_locked` `:21-27`; no `sqlite3` |
| F2 P-2 anchor | Read `:133-176` | `await proc.wait()` / `return err, True` `:153-154`; `@pytest.fixture` / `async def event_logs(tmp_path):` `:157-158` |
| busy_timeout, no journal mode | Grep in `event_log.py` | `:75` `_CHAIN_BUSY_TIMEOUT_MS = ...`; `:541-550` `start()` sets `foreign_keys`, `busy_timeout`, schema; `:119-126` `_is_database_locked` matches "database is locked" |
| raw connection pattern | Grep `raw.close` | bf873 test `:535` `await default_factory.connect(str(...))`, `:540` `await raw.close()`; `sqlite_factory.py:18` `async def connect(self, db_path: str, *, read_only: bool = False)`, `:42` `default_factory = SQLiteConnectionFactory()` |
| async tests, timeout | Grep `pyproject.toml` | `:181` `asyncio_mode = "auto"`; `:190` `timeout = 180` |
| F3 Dockerfile | Read `docker/cowork-base/Dockerfile` | header `:4-6`; pins `:41-67` (`Pillow==10.4.0` `:53`, em dash `:65`); `COPY cowork-entrypoint.sh` `:76` (build context is the directory) |
| F3 README | Read `docker/cowork-base/README.md` | table `:21-43`; smoke `:45-54`; Honest-degrade `:89-96` |
| F3 consumer | Grep `cowork-base` | `container_sandbox.py:81` `image: str = "probos/cowork-base:latest"`; `tests/test_ad815d_cowork_base.py:52-55` reads the Dockerfile for five package names; build test `:70-93` (`slow`, Docker or `COWORK_SMOKE=1`) |
| Dependabot | Read `.github/dependabot.yml`; Grep the test | entries `/`, `/ui`, `/desktop` with groups; test `EXPECTED_ENTRIES` `:27-31`, `:201` the "three" test, `:285` `== [False, False]`, `SECURITY_GROUP` `:36`, `GROUP_ID` `:35` |
| F9 advertised line | Read `code_execution_tool.py:135-164`, `:352-382`; Grep `stderr` | `:162` `("bs4", "beautifulsoup4", "HTML parsing")`; `:376-381` "Also available for working with data on the way there"; `:342` `run_python`; `:439` "Returns stdout, stderr, the exit code"; `:849` `"stderr": res.stderr` |
| F9 versions | Grep `uv.lock`; Glob the vessel's `site-packages` | `soupsieve` 4.0 `:4157-4158`; `beautifulsoup4` 4.15.0 `:349-350`; `soupsieve-4.0.dist-info`, `beautifulsoup4-4.15.0.dist-info` |
| F9 execution default | Grep `class ExecutionConfig` | `config_models/operations.py:250-256` "Default OFF" |
| F15 workflow | Read `docs.yml` | `paths` `:6-8`; `permissions: contents: write` `:10-11`; `setup-python@v5` `3.12` `:19-21`; install `:23-24`; deploy `:26-27` |
| F15 mkdocs config | Grep `mkdocs.yml` | no `plugins` or `docs_dir` key; `markdown_extensions` `:38-56` |
| C2 guard accepts a uv-free workflow | Grep the guard | `load_workflows` `:55-58` reads every `*.yml`; planted ACCEPT `a-workflow-without-uv-needs-no-env` `:198` |
| F14 register | Read `THIRD_PARTY_LICENSES.md:55-145`; Grep | policy `:81-83`; facenet section `:130-138`, weights line `:135`, privacy line `:138`; next section `## Silero VAD (AD-733c-7)` `:141` |
| F14 models | Grep `MiniLM\|vggface2` in `src/probos` | `embeddings.py:29` `_MODEL_NAME = "multi-qa-MiniLM-L6-cos-v1"`; `config.py:855`; `identity.py:69` `InceptionResnetV1(pretrained="vggface2")` |
| F14 MTCNN weights | Glob `facenet_pytorch/data/*` in the vessel's `site-packages` | `onet.pt`, `pnet.pt`, `rnet.pt` |
| other readers of the register | Grep `THIRD_PARTY_LICENSES` in `tests/` | `test_ad705a_offline_stt_config.py:48`, `:59`: each finds the first `whisper.cpp` / `OpenAI Whisper` and reads 500 characters forward; neither string is in P-20 or P-21, and both entries (`:151`, `:160`) stay below the new section |
| F8 extra and versions | Read `pyproject.toml:125-156`; Grep `uv.lock` | crew-tools `:136-156`; cryptography 50.0.2, pdfminer-six 20260107, markdownify 1.2.3, markitdown 0.1.6, lxml 6.1.0 |
| F8 vessel interpreter | Read `D:\ProbOS\.venv\pyvenv.cfg` | `version_info = 3.12.13`, `uv = 0.10.9` |
| trackers | Grep `#1905 C2\|#1905 C1` | `PROGRESS.md:50` (C2 heading), `:55` (C1); `DECISIONS.md:68` (C2), `:76` (C1) |
| ledger | Grep `gen_ad_ledger.py` | `:28` `--check`; `tests/test_ad1184_ad_ledger.py` exists |
| line endings | `git ls-files --eol` (ten edited files) | `i/lf w/crlf` for all |
| **Amendment 1 (2026-12-02, base `374c7d61` unchanged per the orchestrator's `git ls-remote` at 18:56Z)** | | |
| F12 locked versions | Grep `^name = "(filelock\|huggingface-hub)"` in `uv.lock` | `:1030-1031` filelock 4.2.1; `:1401-1402` huggingface-hub 1.13.0; the vessel's `filelock-4.2.1.dist-info`, `huggingface_hub-1.13.0.dist-info` |
| F12 hub fallback | Read the vessel's `huggingface_hub/utils/_fixes.py:76-123` | `:77` `def WeakFileLock`; `:82` docstring point 2; `:90` `FileLock(lock_file, timeout=log_interval, mode=0o664)`; `:104-110` `except NotImplementedError` with `"use SoftFileLock instead" in str(e)`; `:119` `except OSError` on release |
| F12 filelock fallback | Read the vessel's `filelock/_unix.py` (whole); Grep `fallback_to_soft` in `filelock/_api.py` | `_unix.py:17-26` Windows stub raises `NotImplementedError`; `:62-67` `_flock_is_missing`; `:104-106` ENOSYS returns the descriptor; `:161-179` `_switch_to_soft_lock`; `:195-203` warning text and class swap; `:73-75` the native lock leaves its file; `_api.py:370` `fallback_to_soft: bool = True`; `:781-783` "keeps the historical fallback" |
| F12 workflow triggers | Grep `^on:\|push:\|branches:` in `.github/workflows` | `ci.yml:4-7`, `docs.yml:4-5`, `ml-path.yml:10-18`: every `branches` is `[main]` |
| F12 uv setup to copy | Read `ml-path.yml` | `:32-33` `UV_LOCKED: "1"`; `:45` `actions/checkout@v7`; `:47-49` setup-python 3.12; `:51-59` setup-uv `0.10.9`, `enable-cache: false`; `:61-62` `uv sync --locked` |
| F12 runners free, repository public | WebFetch GitHub Docs "GitHub Actions billing"; `gh search repos ProbOS --owner seangalliher --json fullName,visibility` | "The use of standard GitHub-hosted runners is free: ... In public repositories"; `seangalliher/ProbOS` `public` |
| F14 fallback model | Read `embeddings.py:155-212`; Grep the vessel's chromadb (`api/types.py`, `utils/embedding_functions/onnx_mini_lm_l6_v2.py`); Grep `uv.lock` | `embeddings.py:197-203` `DefaultEmbeddingFunction()` and its warning; `types.py:952` `class DefaultEmbeddingFunction`, `:965` `ONNXMiniLM_L6_V2()(input)`; `onnx_mini_lm_l6_v2.py:38` `MODEL_NAME = "all-MiniLM-L6-v2"`, `:39` `DOWNLOAD_PATH`, `:43` the S3 URL, `:45` `_MODEL_SHA256`; `uv.lock:543-544` chromadb 1.5.8 |
| F14 register headings | Grep `^## \|MiniLM` in `THIRD_PARTY_LICENSES.md` | 19 headings; none starts `## all-MiniLM` or `## multi-qa`; no `MiniLM` anywhere |
| BF-1037 paths (amendment 1) | `gh issue view 2029`; Grep `package-lock\|package\.json` in this contract | S1 `ui/package-lock.json`, S2 `desktop/package-lock.json` (and an `overrides` option in `desktop/package.json`); in this contract only as strings inside P-17's `EXPECTED_ENTRIES` (`:562-571`), the header and sections 10-11 |
| **Amendment 2 (2026-12-03, at `f87a132b`)** | | |
| base | `git log --oneline -3` | `f87a132b Merge pull request #2035 from seangalliher/feat/ad-1391-b4a-20261202` |
| what moved since `374c7d61` | `git diff --stat 374c7d61 f87a132b` | 36 files; among C3's: `PROGRESS.md`, `DECISIONS.md` only |
| every line number above, outside the trackers | `git diff --stat 374c7d61 f87a132b -- <the 20 paths C3 edits or cites (amendment 1's scope): the bf873 test, .github, docs/requirements.in, docker, THIRD_PARTY_LICENSES.md, the ad815d, dependabot and C2 tests, src/probos/substrate, code_execution_tool.py, config_models, config.py, knowledge, security, pyproject.toml, uv.lock, mkdocs.yml, reference-projects.md, gen_ad_ledger.py, the ledger test>` | empty output: those blobs are unchanged, so their cited lines hold |
| trackers | Grep `#1905 C2\|#1905 C1` | `PROGRESS.md:60` (C2), `:65` (C1); `DECISIONS.md:77` (C2), `:85` (C1) |
| line endings | `git ls-files --eol` (the ten files above; then the six amendment 2 adds) | `i/lf w/crlf` for all sixteen |
| vessel packages | Glob `{filelock-*,huggingface_hub-*,soupsieve-*,chromadb-*,beautifulsoup4-*,pdfminer*,markdownify*,markitdown*}/METADATA` in the vessel's `site-packages` | `filelock-4.2.1`, `huggingface_hub-1.13.0`, `soupsieve-4.0`, `chromadb-1.5.8`, `beautifulsoup4-4.15.0`; no pdfminer, markdownify or markitdown |
| F12-R1 record | `gh issue view 1905 --json comments` (comment 7356181416); `gh issue view 1905 --json body` | outcome A, run 46950236267, scratch commit `be88974f`, rows as section 6 records; body: `- [x] **F12.**` with the sub-bullet citing 7356181416 |
| the Captain's F14 decision | `gh issue view 1905 --json comments` (7353462274, 7355999802) | items 1-3 as section 2 states; AD-1419 (#2030) changes nothing in C3 |
| F14 default | Read `src/probos/config.py:2343-2364` | `:2354` `identity_resolver_enabled: bool = Field(default=True,`, `:2355` its description; `:2352` the threshold description (P-25's first SEARCH line) |
| F14 docstring | Read `src/probos/perception/identity.py:1-30` | `:10-13` the License posture lines; `:24` `identity_resolver_enabled=False` disables resolution; `:69` `InceptionResnetV1(pretrained="vggface2")` |
| F14 startup reader | Read `finalize.py:6945-6984`; Grep `_perception_cfg\s*=` | `:6867` `_perception_cfg = getattr(getattr(runtime, "config", None), "perception", None)`, guarded non-None at `:6869`; `:6957-6959` P-27's SEARCH (one hit for its first line) |
| F14 off-path cost | Read `consumer.py:1112-1158`, `:1190-1200` | no resolver -> `_lookup_captain_avatar_ref()`; `""` -> `"unknown"` (`:1141-1142`), no LLM call |
| F14 tracked config | Read `config/system.yaml:1759-1762`, `:1783-1792`; Grep `system\.yaml` in `__main__.py` | `perception: enabled: true`; `:1790` `identity_resolver_enabled: true`; `:4361` "default: ~/.probos/config.yaml or config/system.yaml" |
| F14 generated files | Grep `identity_resolver_enabled` in `docs/development/`; Grep `--check\|--update-baseline` in the two scripts | `config-reference.md:2215` (`True`); `config-facade-baseline.yaml:2766` `{default: 'True', ...}`; `gen_config_reference.py:9-10` write / `--check`; `check_config_facade.py:1711` `--check`, `:1716` `--update-baseline`, `:1313-1316` a default change is drift |
| F14 tests that read the default or the docstring | Grep `identity_resolver_enabled` and `Apache-2\.0\|identity\.py` in `tests/` | `test_ad742b_face_embedding_identity.py:150` only (P-28); no test reads `identity.py`'s docstring |
| selector pattern (blind spot 3) | Read `scripts/select_tests.py:243-279`, Grep `def matches_any` | `:264` `"requirements*"`; `:279` `"src/probos/config.py"`; `:686` `fnmatch.fnmatchcase(path, pattern)` over the whole repo-relative path |
| **Amendment 3, at `1dda87fb` (2026-12-04)** | | |
| #1968 F1 floors | Read `pyproject.toml:100-104`, `:158-162` | each section header once (`:100`, `:158`); `:103` and `:161` hold `"pytest-asyncio>=0.23",` |
| #1968 F1 lock lines | Read `uv.lock:3004`, `:3032`, `:3503-3512` | the two specifier lines; the resolved 1.3.0 |
| #1968 F1 documented floor | Read `docs/development/contributing.md:190` | `Dev: pytest >=8.2, pytest-asyncio >=0.23, ...` |
| #1968 F1 test | Read `tests/test_ad1391_selected_gate.py:682-684` | the declared list and the pytest assertion, each found once |
| #1968 F1 CI and the lock rule | Read `ml-path.yml:12-13`, `ci.yml:61`, `DECISIONS.md:344`; `git ls-files --eol` on the four files; `uv --version` | `uv.lock` is a path of `ml-path.yml`; uv 0.10.9; D3; `i/lf w/crlf` for all four; `uv 0.10.9 (f675560f3 2026-03-06)` on PATH, no `UV_*` variable |
| **Amendment 4, at `5d6828bb` (2026-12-04)** | | |
| F8 record | `gh issue view 1905 --json comments` (comment 7379953424); `gh issue view 1905 --json body` | created 2026-12-03T13:31:47Z; verdict as expected, no repository change; HEAD `54505c33`, uv 0.10.9, sha256 `ECAA93A5...`; body line 19 `- [x] **F8.**`, line 20 the sub-bullet citing 7379953424 |
| what moved since `1dda87fb` | `git diff --stat 1dda87fb 5d6828bb` | 4 files (#2044): `docs/development/gate-flake-record.json`, `tests/test_ad1246_long_run_promotion.py`, `tests/test_bf1030_flake_record.py`, `tests/test_bf893_process_tree.py`; C3 edits none of them |
| tracker anchors | Grep `^\*\*#1905 C2 \|^### #1905 C2 ` | `PROGRESS.md:94`, `DECISIONS.md:114` at `5d6828bb` (P-23 and P-24 SEARCH text unchanged) |
| **Amendment 5, at `e54b2a6c` (2026-12-04)** | | |
| F2 wait on the Windows host | the orchestrator's probe (`scratch-c3a5/probe-busy-wait.txt`, uncommitted); the Builder's replay with `_await_child_row` | busy_timeout 1666 ms gave up after 2.737-2.740 s, 300 ms after 0.808 s; a hold of 2.666 s gave 0 locked reads, 4.5 s gave 1 |
| the `waited` premise | <https://sqlite.org/c3ref/busy_timeout.html> (live, read 2026-12-04) | "The handler will sleep multiple times until at least "ms" milliseconds of sleeping have accumulated." |
| G-C's digests | Read `scripts/check_config_facade.py:334-335`, `:972-981`, `:1083`; the c3-m1 diff (`scratch-c3a5/g-c.diff`) | `schema_sha256` is `digest(model.model_json_schema(schema_generator=_NormalisedJsonSchema))`, whose `encode_default` keeps defaults; `canonical_dump_sha256` is `digest(flat)`; changed: `:56`, `:2739`, `:2766`, `:3472` |
| uv's header | the Builder's W-D1 (`docs/requirements.txt` lines 1-2) | `#    uv --no-config pip compile docs/requirements.in --universal --python-version 3.12 --generate-hashes -o docs/requirements.txt` |
| W-L numbers | the Builder's W-L; the orchestrator's re-read (`scratch-c3a5/wl-verify.txt`) | as P-20, P-21 and section 6 now cite |
| **Amendment 6, at `e54b2a6c` and `c2e73ac7` (2026-12-04)** | | |
| the preflight's refusal | `scratch-c3a6/preflight-wrapper-c3.txt`, `preflight-by-hand-c3.txt`, `failing-tests.txt` (the orchestrator's, first-hand, 10:57-11:08Z) | `check_config_profiles` exit 1, "perception.identity_resolver_enabled is a default-False flag in neither flags: nor unclassified_flags:"; the other phases pass; nine `test_ad1185` tests fail, 125 pass |
| the checker's rule and output | Read `scripts/check_config_profiles.py:677-762`, `:765-767`, `:845-858` | `missing = sorted(live - classified - frozen)` (`:719`) and its message (`:721-725`); `stale` (`:726-731`); `render_manifest` writes a re-dumped document; the pass line `profiles=..., classified=..., frozen=..., default-OFF flags=..., rules=...` |
| the census tests | Read `tests/test_ad1185_config_profiles.py:840-866` | `:840` the CLI test; `:857` the coverage test; `:866` `document["census"]["default_false"] == len(checker.default_false_flags())`; no test reads the other four counts |
| census and frozen anchors | Read `docs/development/config-profiles.yaml:1-100`; Grep `perception\.` in it | census `:14-25`; header `:5-9`; `perception.` only at `:898-901`, so P-34's SEARCH is unique |
| the census numbers | `scratch-c3a6/census_probe.py`, `census-base.txt`, `census-candidate.txt` (the orchestrator's) | base 450/229/221/85/144 (equal to the manifest, the probe's premise); `c2e73ac7` 450/230/220/86/144, the flag armed by `config/system.yaml` |
| precedents | `git show 3dd1059a --stat`; `git show e54f730d -- docs/development/config-profiles.yaml`; Read `scratch-c3a6/precedent-freeze-fab969dd.diff` | a classification with its census (lessons, 450/229/221/85/144); a one-line freeze (`e54f730d`, whose re-render also rewrapped two rows); a freeze with its census (`fab969dd`) |
| the golden's rule | Read `tests/test_ad1152_agentic_correlation.py:50-62`, `:226-234`, `:372-396`, `:585-602`, `:605-657`; Grep `perception` in it | `_DEFAULT_CONFIG_RULE`; the dump is `SystemConfig()`'s (`:226-228`), hashed at `:586`; no `perception` hit; `:394-396` P-35's SEARCH; `:600-602` the three asserts; `:655-656` the platform test reads the same golden |
| the golden's lines and history | Read `tests/fixtures/ad1152_agentic_off_golden.json:1-25`; `git log --oneline -- tests/fixtures/ad1152_agentic_off_golden.json`; `git show 7aaa3abf -- tests/fixtures/ad1152_agentic_off_golden.json` | `:15` `observation_sha256`, `:17` `default_config_sha256`; 19 commits, the last `e9772f4e`; BF-937's changed default moved exactly those two lines |
| the golden's documented rule | Read `docs/development/agentic-event-correlation.md:131-170` | "A deleted field, or a changed default, leaves a line in `_off_observation` that names it ... and the digest is refreshed by measurement" (`:147-153`) |
| line endings | `git ls-files --eol` on the manifest, the test, the golden and the doc | `i/lf w/crlf` for all four |

Pinned external sources (fetched 2026-12-02): facenet-pytorch at tag `v2.5.3` (`README.md`, `LICENSE.md`, `models/inception_resnet_v1.py`); davidsandberg/facenet at `096ed770f163957c1e56efa7feeb194773920f6e` (the `master` head, dated 2018-04-16; `README.md`, `LICENSE.md`: MIT); the model card at `b207367332321f8e44f96e224ef15bc607f4dbf0`; microsoft/msmarco at `03cadba0463c59c7db578a6c74c5b359dcbc0f2f` (its latest commit, dated 2026-11-18); soupsieve at tag `4.0` (`docs/src/markdown/about/changelog.md`); pip at tag `25.3` (`docs/html/topics/secure-installs.md`); PyPI's JSON for mkdocs-material (`info.version` 9.8.2, `requires_python >=3.11`). Amendment 1: the Hugging Face API record of `sentence-transformers/all-MiniLM-L6-v2` (`sha` `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, `cardData.license` `apache-2.0`, `ms_marco` among `datasets`) and its card at that commit; chroma-core/onnx-embedding's `main` head `430c933ad0fb3993d043fe96c11c6ee8d1ebaa11` (dated 2023-05-19) and its `README.md`; GitHub Docs, "GitHub Actions billing" (live, unpinned).

## 14. Absence Verified (2026-12-02; amendment 2: 2026-12-03, at `f87a132b`)

| Claim | Run | Found | Holds |
|---|---|---|---|
| EventLog and the factory set no journal mode | Grep `journal_mode` in `event_log.py`; Grep `journal_mode\|busy_timeout\|WAL` in `sqlite_factory.py` | none in `event_log.py`; `sqlite_factory.py:28-29` a docstring on opening a WAL-mode database, no pragma | yes |
| no requirements file exists yet | Glob `**/requirements*.{txt,in}` | none | yes |
| no pin of mkdocs anywhere | Grep `mkdocs` in `pyproject.toml`; Grep `^name = "mkdocs` in `uv.lock` | none, none | yes |
| nothing in `.github/` builds the cowork image | Grep `cowork-base` over the repository (`logs/`, `prompts/` excluded) | `DECISIONS.md:250`, the image's own files, `src/` and `tests/` hits; none under `.github/` | yes |
| no test reads `docs.yml`'s install | Grep `docs\.yml` in `tests/` | the C2 guard's planted case `:198` only | yes |
| no other test reads the Dockerfile's pins or the cowork README | Grep `cowork-base` in `tests/` | `test_ad815d_cowork_base.py` (P-14), `test_ad815a_task_sessions.py:135` (an image name) | yes |
| no register entry for the embedding model | Grep `MiniLM\|sentence-transformers` in `THIRD_PARTY_LICENSES.md` | none | yes |
| the vessel lacks the crew-tools rows' packages | Glob `{pdfminer*,markdownify*,markitdown*,...}/METADATA` in the vessel's `site-packages` | `reportlab-5.0.0`, `beautifulsoup4-4.15.0`, `pypdf-6.21.4`, `soupsieve-4.0`; no pdfminer, markdownify or markitdown | yes |
| no `[tool.uv]` config that `uv pip compile` would read | Grep `^\[tool\.uv\|index` in `pyproject.toml` | none (W-D1 still passes `--no-config` against a user-level file) | yes |
| no existing workflow runs on a push to a branch other than `main` | Grep `^on:\|push:\|pull_request\|branches:\|branches-ignore` in `.github/workflows` | three workflows (`ci.yml`, `docs.yml`, `ml-path.yml`); every `branches` is `[main]`; no `branches-ignore` | yes |
| no block of C3 edits a BF-1037 path | Grep `package-lock\|package\.json` in this contract | only strings inside P-17's test text and prose; no block targets those files | yes |
| no register entry for either MiniLM model | Grep `^## \|MiniLM` in `THIRD_PARTY_LICENSES.md` | no `MiniLM` hit | yes |
| no listed reference project bears on this batch | Read `docs/research/reference-projects.md:1-30`; Grep `pip\|dependabot\|supply\|mkdocs\|soupsieve\|sqlite` | two hits, both harness rows (`:84`, `:88`) | yes |
| **Amendment 2, re-run at `f87a132b` (2026-12-03)** | | | |
| no requirements file exists yet | Glob `**/requirements*.{txt,in}` | none | yes |
| no test reads `docs.yml`'s install | Grep `docs\.yml\|cowork-base\|dependabot\.yml` in `tests/` | `test_bf1008_c2_ci_workflows.py:198` (`docs.yml`); `test_ad815a_task_sessions.py:135`, `test_ad815d_cowork_base.py` (cowork); `test_bf1008_dependabot_config.py` (dependabot) | yes |
| `.github/`, the register, the Dockerfile, `uv.lock`, `pyproject.toml` unchanged since amendment 1 (so the workflow-trigger, Dependabot-entry, cowork-build, mkdocs-pin and register-heading absences stand) | the `git diff --stat` row of section 13 | empty | yes |
| B4a and AD-1378 S2b add no install, model load, pin or Dependabot-relevant path | Grep `pip install\|uv pip\|uv sync\|uv run --with\|requirements[\w.-]*\.(txt\|in)\|from_pretrained\|SentenceTransformer\|hf_hub\|huggingface\|snapshot_download\|pretrained=\|urlretrieve\|MiniLM\|vggface\|onnx\|dependabot\|mkdocs` in the 16 changed `scripts/`, `src/` and `docs/development/nightly-gate.md` files (the `violin/*.py` glob also covered unchanged siblings); the same, narrower, in 11 of the 12 changed test files, and `git diff` of the twelfth (`tests/fixtures/ad1346_file_write_census.py`: one census line for `skills/nature.py`'s ledger); `git diff 374c7d61 f87a132b -- __main__.py runtime.py finalize.py` | `__main__.py:900`, `:917`, two `uv sync --extra` hints, both older than this range (not in that diff); `test_ad1270f_impact_selector.py:3620`, `:3676-3679`, the selector's own `requirements.txt` cases; nothing else | yes |
| no test pins the face-identity default other than P-28's | Grep `identity_resolver_enabled` in `tests/` | `test_ad742b_face_embedding_identity.py:150` | yes |
| no other reader of the flag | Grep `identity_resolver_enabled` in `src/` | `config.py:2354` (the field), `finalize.py:6959` (the one reader); `identity.py:24`, `consumer.py:1116` (docstrings), `routers/perception.py:588` (a message) | yes |
| no test reaches finalize's fallback literal | Grep `_perception_cfg\|AD-742b: face-embedding identity resolver` in `tests/`, `scripts/` | none (hits only in `src/`) | yes |
| no other claim that the facenet weights are Apache-2.0 | Grep `Apache\|facenet\|vggface` (case-insensitive) in `src/`; Grep `facenet.{0,80}Apache` in `docs/` | `identity.py:12` only (P-26); docs none | yes |
| **Amendment 3, at `1dda87fb` (2026-12-04)** | | | |
| no other floor of pytest-asyncio is stated | Grep `pytest[-_]asyncio` followed by a comparison or a version, outside `prompts/` | `pyproject.toml:103,161`; `docs/development/contributing.md:190`; `uv.lock` `:3004`, `:3032` (the lock's copies of the specifier); the resolved 1.3.0 named as installed in `progress-era-5-unification.md:468` and `docs/development/test-suite-optimization-plan.md:57` (historical); no workflow names it | yes |
| no other test reads the dev declarations | Grep `dependency-groups\|optional-dependencies` in `tests/` | `test_ad1391_selected_gate.py:682`; `test_bf1008_dependabot_config.py:159-161` (the aiohttp cap only); `test_ad1219_advertised_libraries_are_installed.py:145` (extras) | yes |
| **Amendment 4, at `5d6828bb` (2026-12-04)** | | | |
| nothing in C3 reads what #2044 changed | Grep `bf893\|ad1246\|bf913\|BF-913\|BF-893\|AD-1246\|bf1030\|flake\|process_tree\|long_run` in this contract | the Status line (the flake pull request) and the F15 note naming `gate-flake-record.json` as already published (`:361` before amendment 4), both still true; no block, citation or count | yes |
| **Amendment 6, at `e54b2a6c` (2026-12-04)** | | | |
| no other test pins a digest of the default config | Grep `default_config_sha256\|(SystemConfig\|PerceptionConfig)\(\)\.model_dump\|config\.model_dump\(` in `tests/` | the AD-1152 golden (`test_ad1152_agentic_correlation.py:586`); `test_ad1185_config_profiles.py:96-107` compares a pair computed in one process; the `test_ad1270e2*` dumps compare moved sections, whose only `perception` ones are `camera` and `screen` (`test_ad1270e2c_experience_models.py:67`, `:74`); the rest compare a model to itself or synthetic models | yes |
| no other test or fixture names the flag | Grep `identity_resolver_enabled` outside `prompts/` | `test_ad742b_face_embedding_identity.py:150` (P-28); the source, `config/system.yaml:1790`, the two generated docs, the trackers, `roadmap.md` | yes |
| no profile, node config, conftest default or ablation list names a perception flag | Grep `perception\|identity` in `config/profiles/*.yaml`, `config/node-*.yaml`; Grep `perception` in `tests/conftest.py` and `tests/ablation/` | none in each | yes |
| the golden's readers | Grep `ad1152_agentic_off_golden\|GOLDEN_PATH,` in `tests/`, `scripts/` | `test_ad1152_agentic_correlation.py:52`; `test_ad1152_crew_token_usage.py:53` (reads `SubtaskResult`'s field names, `:1229-1230`, not a digest) | yes |
| the manifest's readers | Grep `config-profiles\.yaml\|check_config_profiles` in `tests/`, `scripts/`, `src/`, `.github/` | the checker; `src/probos/config_profiles.py` (rules at profile load; a frozen line adds none); `run_test_gate.py:1209` (the preflight); `test_ad1185`, `test_ad1198_admission_wiring.py`, `test_bf938_ad607_binding.py`, `test_run_test_gate.py`; the `test_ad1270e*` hits load the checker for its env scan (for example `test_ad1270e2c_experience_models.py:556-569`), not the manifest; `gen_config_reference.py` and `check_config_facade.py` name the checker in comments and a module-path check | yes |
| no workflow script reads the flag | Grep `scripts/[a-z_0-9]+\.py` in `.github/workflows`; Read `ml-path.yml:1-26`, `scripts/ml_path_check.py:205-217` | `ci_shards.py`, `run_test_gate.py`, `_ci_shard_pytest_plugin.py`, `junit_require_all_ran.py` (the suite and its accounting); `ml_path_check.py` loads the face models through `IdentityResolver._load_models()`, not the config (it runs on this pull request because `uv.lock` changes) | yes |
| the preflight's other phases | Read `scripts/run_test_gate.py:1205-1228`; the orchestrator's by-hand run | config reference, config profiles, config facade, ad ledger, seam contracts, architecture principles, store registry, and compile; only config profiles failed on `c2e73ac7` | yes |

**Not verified (no command run, or out of reach):**
- That the tests pass and the rows die as section 7 says (no pytest in a drafting call).
- The cited upstream line numbers were first measured through a fetch tool that renders text. Amendment 5 replaced them with W-L's output of 2026-12-04 (the Builder's run; the orchestrator re-read all eight sources), the MS MARCO line (L4) included, so this item no longer applies.
- That GitHub's dependency graph reads a `requirements.txt` in a subdirectory and raises alerts for it: its supported-ecosystems page lists `requirements.txt` for pip but does not say which directories are scanned. Section 8 step 4 checks it after the merge.
- How Dependabot rewrites a uv-compiled, hashed `requirements.txt` (and whether it reads `requirements.in`). Its pull request is queue input, recompiled with the header's command, never merged as is.
- That every package W-D1 resolves has a wheel; W-D2 and the merge's push run show it.
- The cowork image's build after the move (no Docker in a drafting call). The move changes no specifier; the `COPY` source is inside the build context.
- Whether the Captain's vessel enables `execution` (the live config was not read).
- The F2 failure itself: not reproduced; the constructed lock is the evidence.
- Amendment 1: F12-R1's expected results (read, not run; the run is the evidence); the exact class name the control sub-row prints; whether `SoftFileLock`'s release removes its file (the row records `after_file`, and outcome A does not depend on it).
- Amendment 1: whether a repository ruleset restricts pushing a `scratch/*` branch, and this repository's Actions log retention (no `gh api` under the bridge). A refused push is outcome D; the #1905 comment makes the retention moot.
- Amendment 1: the all-MiniLM-L6-v2 card's line numbers and the onnx-embedding README's line came from a fetch tool that renders text; amendment 5 replaced them with W-L's (L5, L15, L152; L3).
- Amendment 5: the rebuilt P-6 case and P-22's new header assertion were not run in this drafting call, and neither has run on Linux (CI runs them). The release rule does not depend on how long the busy handler waits; the `waited` premise rests on SQLite's documented minimum (section 13).
- Amendment 2: the SEARCH oracle for P-25 to P-28 (no oracle in this call; each block's text was read from the live file at `f87a132b`, and P-25's and P-27's distinctive lines grep once). G-C's output (no script run). The contents of #2029 as staged (the orchestrator's report; not read). Which configuration file the Captain's vessel loads: either way it sets face identity on (the Captain's comment), which is all section 8 step 5 relies on. Whether any HXI view assumes face identity is on (not searched; the enrollment route answers with its existing 503 text when the resolver is not wired).
- Amendment 3: no pytest, no `uv lock` and no oracle ran in the drafting call; that the extended assertion and rows C3-M30 and C3-M31 fail comes from reading the code; the 0.23.6 threshold is the orchestrator's reproduction (#1968 comment 7387125143), and the upstream changelog was not checked. The orchestrator re-verified the cited lines, uv 0.10.9 and the two absence rows first-hand at `1dda87fb` on 2026-12-04.
- Amendment 6: no pytest and no oracle ran in this call. That the three golden tests of `tests/test_ad1152_agentic_correlation.py` fail on `c2e73ac7` comes from reading (`perception` is not popped and the whole dump is digested); the orchestrator confirms it by running the file on `c2e73ac7` before G-D. Rows C3-M32 and C3-M33 are expected by reading `check()` and the census test. The full suite and the CI-only checks have not run on the candidate; the broad gate and CI are that evidence.

## 15. Prior Art and Blind Spots

Internal: C2's contract (`prompts/bf-1008-c2-ci-lock-discord-ml-path.md`) for the parsed-YAML guard, the planted-case form and the License posture facts this batch records; #1905's F2, F3, F9, F14 and F15 sections for the evidence and directions; BF-873's own file for the lock semantics.

External (bounded): pip's hash-checking mode (pip at tag `25.3`, `docs/html/topics/secure-installs.md`), absorbed as the F15 mechanism; uv's `pip compile --generate-hashes`, the generator the issue names; soupsieve's changelog at tag `4.0`, the source of F9's facts; GitHub's dependency-graph supported-ecosystems page (live, unpinned), which lists `requirements.txt` for pip and is the reason section 8 checks the result instead of assuming it. `docs/research/reference-projects.md` (judged on 2026-12-02): no listed project bears on dependency pinning or SQLite tests; the overdue rows are considered, deferred, and no row is updated. Amendment 1: filelock's own `fallback_to_soft` (read in the installed 4.2.1 source) is the mechanism F12-R1 tests, absorbed as the row's expectation; GitHub Docs' Actions billing page (live, unpinned), the reason the row runs on a hosted runner at no cost; no further search (the question is two pinned packages' behaviour, with no outside analogue to weigh).

**Blind spots and recorded decisions:**
1. **Chroma's fallback embedding model.** `get_embedding_function` falls back to Chroma's `DefaultEmbeddingFunction` (`all-MiniLM-L6-v2`, `embeddings.py:197-203`), another set of weights the vessel can load. Draft: considered, deferred. Amendment 1: absorbed into F14 (the orchestrator's earlier answer), as facts in the same form with its own pending disposition; the guard reads its name from chromadb, so a chromadb change of default model fails the test.
7. **F12: which errno a flock-less filesystem returns.** filelock falls back only on `ENOSYS`; `flock(2)` documents other errors (`ENOLCK` among them). The `enolck` sub-row records one such case; it is a fact for the record, not a finding (the reach F12 already states). Considered, deferred: any other errno.
8. **F12: a patched `fcntl.flock` is not a filesystem.** The row patches the call filelock makes (`_unix.py:52`, `:60` call `fcntl.flock` through the module, so the patch reaches them); it does not mount a filesystem without flock. The issue's direction allows exactly this ("with `FileLock` patched to raise the exception the locked filelock raises there").
9. **F12: a temporary workflow on a public repository.** The run, its name and its log are public until GitHub's retention removes them. Accepted: they hold only two public packages' behaviour; no secret is read and the token is read-only.
2. **Docs files published as static files.** MkDocs copies `docs/requirements.*` into the site (no `exclude_docs`). Accepted: the repository is public and the files hold only names, versions and hashes.
3. **The selector's blast radius.** Amendment 2 corrects the draft, which said the `requirements*` pattern makes the shadow selector read C3's diff as full: `matches_any` applies `fnmatch.fnmatchcase` to the whole repo-relative path (`scripts/select_tests.py:686`), so `requirements*` (`:264`) matches neither `docs/requirements.txt` nor `docker/cowork-base/requirements.txt`. From amendment 2 the diff touches `src/probos/config.py`, which is in `BLAST_RADIUS_PATTERNS` (`:279`). The selector was not run on C3's diff. Shadow-only: `run_test_gate.py` and the nightly scripts do not import the selector (Grep `select_tests` in them: none), and the gate is the full suite.
4. **The cowork image's Chromium.** Dependabot can alert on the `playwright` package, not on the browser build it installs. A refresh AD should cover the browser too. Recorded.
5. **setup-python's pip.** The hash-locked install still runs the pip setup-python provides. Accepted (the issue's scope is the packages the job installs).
6. **Actions pinned by tag.** As C2 recorded (its section 15, items 2 and 3): repository-wide, considered, deferred.
10. **Amendment 2: the tracked config still turns face identity on.** `config/system.yaml:1790` sets `identity_resolver_enabled: true`, and a source checkout loads that file when there is no `~/.probos/config.yaml` (`__main__.py:4361`). So "opt-in" changes the code default (wheel installs, configs without the key) and not a checkout that runs on the tracked file. The Captain ruled the file out; the register and the description state the effect. Reported to the Captain (one decision, below in the review history).
11. **Amendment 2: Chroma's fallback disposition.** The decision names the default embedding model; the fallback gets the same disposition (section 2). A Captain who wants the fallback off instead would need a code change in `get_embedding_function` (no fallback, a loud failure), which this batch does not make.
12. **Amendment 2: no new prior-art search.** The disposition is the Captain's, from the sources his comment cites; the default flip is plumbing with no outside analogue.
13. **Amendment 3: no prior-art search.** The evidence is the orchestrator's first-hand version reproduction (#1968 comment 7387125143), and a floor bump has no outside analogue.
14. **Amendment 6: the readers of a default, not of a field.** Sections 13 and 14 listed the flag's readers and the two generated docs. A default flip in this repository has two more pinned consumers: the AD-1185 manifest (any default-False boolean) and the AD-1152 golden (any default). No prior-art search: this is repository plumbing. Considered, deferred: `docs/development/agentic-event-correlation.md:155-162` ("refreshed 17 times ... six are named") is already one refresh behind (`e9772f4e`) and no test reads it; C3 does not edit it.

## 16. Review history (append-only)

- **Draft (2026-12-02).** Drafted by `claude-architect` (headless) at `374c7d61`, as batch C3 of #1905 per the ruling of 2026-12-02 (`consult-next`, row 3). Not run: pytest, the oracle, the mutation rows, the witnesses, the F8 procedure, any script. Upstream sources fetched first-hand: facenet-pytorch `v2.5.3`, davidsandberg/facenet `096ed770`, the model card `b2073673`, microsoft/msmarco `03cadba0`, soupsieve `4.0`, pip `25.3`, the VGGFace2 page, PyPI's mkdocs-material record.
- **Amendment 1 (2026-12-02).** Revised by `claude-architect` (headless, writable, contract file only) at the unchanged base `374c7d61`. Carries the 18:21Z ruling (F12 joins C3 as row F12-R1) with the route ruled in this call: a one-off GitHub-hosted `ubuntu-latest` run from a scratch branch, ranked over a Captain-installed WSL and over parking F12 (the host has no Linux runtime, orchestrator's check 18:55Z). Changes: F12 in sections 1-3, 6 (the row, its workflow and script, outcomes A-D, stop rules, the Captain report and the prepared upstream text), 8-12; Chroma's fallback model `all-MiniLM-L6-v2` joins F14 (P-21 gains its entry, P-22's register test reads its name from chromadb and gains a `chroma-fallback` parameter, 24 -> 25 tests, rows C3-M26 and C3-M27; C3-M25's mutant becomes `all-mpnet-base-v2`, since `all-MiniLM-L6-v2` now has an entry; the primary model's heading is matched with its trailing space); BF-1037 (#2029) builds first, and C3 touches none of its paths. Block count unchanged (P-1 to P-24); files unchanged. Read first-hand: the vessel's filelock 4.2.1 and huggingface-hub 1.13.0 sources, chromadb 1.5.8's `api/types.py` and `onnx_mini_lm_l6_v2.py`, `ml-path.yml`, the three workflows' triggers, `uv.lock`, #1905's F12 section, #2029; fetched: the all-MiniLM-L6-v2 API record and card, onnx-embedding's head and README, GitHub's Actions billing page. Not run: pytest, the oracle, the row.
- **Amendment 2 (2026-12-03).** Revised by `claude-architect` (headless, writable, contract file only) at `f87a132b` (the merge of B4a, PR #2035). Inputs: the orchestrator's SEARCH oracle at `f87a132b` (P-1 to P-24 each exactly once, outputs parse). Decisions and changes:
  - *Re-anchor.* Base, Status, the BF-1037 paragraph (effect on C3: none), the tracker anchors (`PROGRESS.md:60`, `DECISIONS.md:77`); section 13 and 14 rows re-run at `f87a132b` (above). No fact cited at `374c7d61` moved except the tracker lines: every other cited file is byte-identical between the bases (`git diff --stat`, empty).
  - *F12.* Row F12-R1's outcome A recorded (section 6, header, C3-0b, section 8 step 4, acceptance 7a), read first-hand from comment 7356181416 and the issue body (F12 already ticked). The row text is kept; nothing re-runs.
  - *F14.* The request said the Captain's decision (comment 7353462274) was already in amendment 1; it was not: the contract still had "pending" dispositions and "no change under `src/`", and Grep `7353462274\|AD-1419` in it found nothing. The decision says "for C3" and "can close in C3", so it is built here: P-20's and P-21's disposition lines (REPLACE text only), one assertion and one docstring line in P-22 (test count unchanged, 25), new P-25 to P-28 (`config.py` default, `identity.py` docstring, finalize's fallback, the default's test), witness G-C for the two generated config docs, rows C3-M28 and C3-M29, sections 8 to 12 and the tracker hunks. Chroma's fallback gets the embedding model's disposition (Architect's ruling). F14 is ticked at merge.
  - *Correction.* Blind spot 3 claimed `requirements*` makes the selector read C3's diff as full; `fnmatchcase` over the whole path matches neither new file (`select_tests.py:686`). Narrowed to what was read.
  - *Unchanged byte for byte:* P-1 to P-19 and every SEARCH of P-20 to P-24.
  - *Estimates.* Build: about 4 Builder hours (F2 and its three tests about 45 min; W-D1 and W-D2 about 45 min; F3 and Dependabot about 30 min; the register and W-L about 45 min; P-25 to P-28 and G-C about 20 min; the campaign, now 31 rows, about 60 min; trackers and ledger about 15 min). Review: two rounds expected, three at worst (the register's citations and the new default are the likeliest round-1 findings). One commit, one broad gate, one PR still hold: the `src/` delta is one default, one fallback literal and one docstring, coupled to the register text. F8: not during #2029's gate and not during the soak (both are gates; C3-0 runs F8 only when no gate or measurement runs). Its slot is C3's Builder phase, after #2029's gate ends and before C3's gate: up to 60 min on `G:`, no gate lock.
  - *Not run:* pytest, the oracle (P-25 to P-28 are new), G-C, any script. Captain report: two items in the orchestrator's answer (the tracked `config/system.yaml` keeps face identity on; the fallback's disposition).
- **Amendment 3 (2026-12-04).** Revised by `claude-architect` (headless, read-only consult s6order; the orchestrator pasted it) at `1dda87fb`. #1968 F1 is repaired in passing (ruling s6followup, #1968 comment 7400697571): Section 5b (P-29 to P-32, L-1), rows C3-M30 and C3-M31, the scope exceptions in section 4, section 10 (f) and (h), section 11 and P-23 and P-24. It is not a #1905 item. *Unchanged byte for byte:* every SEARCH of P-1 to P-28. *Oracle (the orchestrator, 2026-12-04):* at `1dda87fb` it applied P-1 to P-32 (30 code and doc blocks, 3 new files) and the two tracker blocks P-23 and P-24, each SEARCH exactly once, and every resulting `.py`, `.yml`, `.json` and `.toml` parsed. *Not run:* pytest, `uv lock`. The build order is BF-1038 (#2040) first, then C3.
- **Amendment 4 (2026-12-04).** Revised by `claude-architect` (headless, read-only consult c3amend4; the orchestrator pastes it) at `5d6828bb` (the merge of #2044). F8 is recorded as done, in the form amendment 2 used for F12-R1. The edits cover: the title; the header (revision line, lines 8, 9, 11 and 12); section 1's F8 bullet; section 2's F8 and F9 rows; C3-0; section 6's title; a Record paragraph in place of "Who and when"; the rows script's label; section 8 step 4; the F8 text of P-23 and P-24 (REPLACE only); acceptance 7; and new rows in sections 13 and 14. Read first-hand: #1905 comment 7379953424 and body lines 19-20. The procedure, the script (unchanged, so its recorded sha256 still names it), the outcome table and the stop rules stay as the record; none is a step of C3. On 2026-12-04 07:32-07:33Z the orchestrator repeated the run at `1dda87fb` with this contract's script and got identical versions and rows. That repeat was not posted and adds nothing to the record. #2044 changes no file C3 edits or cites (sections 13 and 14). *Unchanged byte for byte:* every SEARCH of P-1 to P-32. *Estimates:* the build is unchanged; amendment 2's F8 slot no longer applies. *Not run:* pytest, the oracle (the orchestrator re-runs it on the post-BF-1038 base).
- **Amendment 5 (2026-12-04).** Revised by `claude-architect` (headless, read-only consult c3amend5; the orchestrator pastes it) at `e54b2a6c` (the merge of #2045, BF-1038). Input: the Builder's milestone c3-m1 on the Windows vessel host and the orchestrator's first-hand checks (`scratch-c3a5/`, uncommitted). Three contract defects were repaired. (1) P-6 held the writer for a fixed `_CHAIN_BUSY_TIMEOUT_MS + 1 s`, but on that host a read with a 1,666 ms busy_timeout gave up only after about 2.74 s. The writer released first, so no read met the lock (`0 >= 1`). A spy on `_child_rows` now releases the writer at the first locked read, with no fixed hold, and P-2's comment and section 2 state the measured wait. (2) G-C also moves three facade digests (`:56`, `:2739`, `:3472`) that cover the default and description P-25 changes. Section 6 and 10 (e2) now expect them, and any other changed line stays a hard stop. (3) uv echoes its global flags in the header (`uv --no-config pip compile ...`). P-22's test and W-D1 accept that, and the test now also requires `--generate-hashes`. Also: P-20 and P-21 carry W-L's measured line numbers (the Builder's correction, re-read by the orchestrator), and sections 3 to 6 and 14 follow. The ledger test runs after section 9's regeneration (C3-5, section 6). *Unchanged byte for byte:* every SEARCH of P-1 to P-32; the REPLACE text of P-1, P-3 to P-5, P-7 to P-19 and P-23 to P-32; rows C3-M0 to C3-M31. *Not run:* pytest, the oracle.
- **Amendment 6 (2026-12-04).** Revised by `claude-architect` (headless, read-only consult c3amend6; the orchestrator applies it by script) at `e54b2a6c`, with the candidate `c2e73ac7` read through git. Input: the orchestrator's first-hand facts F-1 to F-6 (`scratch-c3a6/`, uncommitted). After the mutation rows and review round 1 (no findings), the gate's preflight refused the candidate at `check_config_profiles.py --check`, because P-25's flip left `perception.identity_resolver_enabled` in neither list, and nine `test_ad1185` tests were red. Cause in the contract: sections 13 and 14 enumerated readers of the flag and of the two generated docs, not readers of a default. This call's consumer census found a second pinned consumer, the AD-1152 default-off golden (`_off_observation` digests the whole default dump; its rule at `:54-62`), red by reading. Decisions: freeze, not classify (section 2; precedents `fab969dd`, `e54f730d`, `e7b7ee71`), with the census re-measured (P-33, P-34); the golden names the changed default (P-35) and its two digests are refreshed by measurement (G-D), as BF-937 did (`7aaa3abf`); rows C3-M32 and C3-M33; the focused command gains five files, and the profile check is a named witness; section 10 (i); a second commit (C3-8a). Round 2 is a delta review with the flip's consumer census as a property: the repair changes no public signature, schema, config field, event or script, only data in two existing pinned files and one test line. *Unchanged byte for byte:* every SEARCH of P-1 to P-32; the REPLACE text of P-1 to P-22 and P-25 to P-32; rows C3-M0 to C3-M31. The campaign of record stands, since no file it mutated changes. *Not run:* pytest, the oracle.
