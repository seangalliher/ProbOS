# #1905 C4 (BF-1008 residual finding F16): the cowork image's CI build and smoke script, and its cohort refresh (markdown, jinja2, requests, Pillow 13, WeasyPrint 70, lxml 6), one major per slice

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment c4amend1: the R0 ruling of consult c4r0; section 19)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment c4r1: R1 red at C4c; `libharfbuzz-subset0` joins C4c; section 19)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment c4r2: review round 1 of C4c; the register entry P-16 joins C4c; section 19)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment c4r3: review rounds on C4a-2 and C4b; P-11 names the register entry and F18; section 19)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (amendment c4r5, with its follow-ups c4r6 to c4r11: review of batch 1's tail; P-10 and P-11 wording repaired against the files and the run record; section 19)

**File in the repository:** `prompts/bf-1008-c4-cowork-image-smoke-and-refresh.md`. Item **F16** of #1905, as ruled in consult `c4alerts` (#1905 comment 7413074307; F3 ticked, F16 open in the issue body).
**Owning issue:** #1905. **Number:** none (an item of BF-1008's follow-up; no AD or BF is allocated). Commit and pull-request text say `Refs #1905` and use no release word: `fix`, `close`, `resolve` never appear, even inside another word (`fixture`, `prefix`, `closed`, `closure`), and no path holding those letters is named there.
**Base:** `main` `94c11fc540538f7ee6a39c725f42d9dd2ee9fe74` (the merge of #2046, C3). Every SEARCH below was read there. The orchestrator's oracle applies each block at the real base; a SEARCH that does not match exactly once is a hard stop.
**Status:** Batch 1's four slices are built, run and reviewed, in this order: C4a-1 (`bd42eb90`), C4c (with P-15 and P-16; R1b is R1 of record), C4a-2 (R2) and C4b (`ee6325b3`, R3); R0, R0x, A0 and W-A are recorded (section 7), the reviews in section 19 (c4r1 to c4r3). Next: the batch-1 evidence comment on #1905, then T1 (P-10, P-11, the ledger pair), the broad gate and one pull request. Batch 2 (C4e and C4d) follows after batch 1 merges. Two batches:

| Batch | Slice | Commit(s) | What |
|---|---|---|---|
| 1 | **C4a-1** | one (done) | The workflow, the smoke script, the slow test calling it, the guard tests, the docs pointers, the chromadb ignore rule and its guard; pins unchanged (the control). |
| 1 | **C4c** | one | WeasyPrint 70.0 (a major), and `libharfbuzz-subset0` in the Dockerfile's WeasyPrint apt group (P-15: 70.0 logs a warning without it, R1-pin), and its entry in `THIRD_PARTY_LICENSES.md` (P-16, c4r2). First pin slice: the old pins cannot render a PDF (R0, D7). |
| 1 | **C4a-2** | one | The minor and patch group: markdown 3.8.1, jinja2 3.1.6, requests 2.33.0. |
| 1 | **C4b** | one | Pillow 13.0.0 (a major). |
| 1 | tracking | one | `PROGRESS.md`, `DECISIONS.md`, the ledger pair. One broad gate, one pull request. |
| 2 | **C4d** | one, plus tracking | lxml 6.1.0 (a major), after batch 1 merges. Its own gate and pull request. |

**Estimated tests** (collected, on the Windows host where Docker is absent):
- `tests/test_bf1008_c4_cowork_image.py` (new): **25** after C4a-1, **27** after C4c (F1 and H1), **30** after C4a-2, **31** after C4b, **32** after C4d.
- `tests/test_bf1008_dependabot_config.py`: **+9** (C4a-1); one assertion changed in place.
- `tests/test_ad815d_cowork_base.py`: **+5** (C4a-1); the slow test is renamed and still skips here.

**Line endings:** every edited file is `i/lf w/crlf` (`git ls-files --eol`, section 16). Blocks are LF; match after normalising. Block text is ASCII except where a SEARCH quotes a file's own non-ASCII character (P-11's and P-14's `—`).

---

## 1. Problem

- **The refresh C3 scheduled is due.** `DECISIONS.md:119` (C3, F3): the cohort's refresh "waits for the first Dependabot pull request there, built and smoke-tested by hand and never merged on CI alone". Those pull requests exist: #2047 (markdown 3.7 to 3.8.1, jinja2 3.1.4 to 3.1.6, requests 2.32.3 to 2.33.0), #2048 (Pillow 10.4.0 to 13.0.0), #2050 (lxml 5.3.0 to 6.1.0), #2051 (weasyprint 62.3 to 70.0); each changes only `docker/cowork-base/requirements.txt` (`gh pr view`, 2026-12-04). GitHub reports 65 open alerts on that file (read at 13:18Z by the orchestrator): Pillow 54, WeasyPrint 4 (one with no patched release), jinja2 3, requests 2, lxml 1, Markdown 1. The highest first-patched version per package is Pillow 13.0.0, WeasyPrint 70.0, jinja2 3.1.6, requests 2.33.0, lxml 6.1.0, Markdown 3.8.1.
- **Nothing here can build the image.** The Captain's host has no Docker, WSL or podman. No workflow builds `docker/cowork-base` (`ci.yml`, `docs.yml`, `ml-path.yml`: section 16). The only smoke is one import line (`tests/test_ad815d_cowork_base.py:84-88`; README `:35-36`), which proves nothing about documents with images, where Pillow and lxml meet the office and PDF packages.
- **C3's claim about CI is probably wrong** (`DECISIONS.md:119`, "which neither the gate nor CI runs"). The slow test skips only when `docker info` fails (`tests/test_ad815d_cowork_base.py:22-37`); the shards run on `ubuntu-latest` (`ci.yml:24`) with no `-m` (`ci.yml:89`), so it may have run. Unverified: the shards print `-q` and their evidence records execution counts, not outcomes. A new fact: the suite's per-test limit is 180 s (`pyproject.toml:190`), shorter than a build is allowed to take (`:79`, `timeout=900`), so wherever it did run, a slow build fails the test rather than the build.
- **The image is the production container.** `DockerContainerSandbox._build_args` runs `docker run --rm` with the network flag, the workspace mount, the limits and the env, then the image and the command (`src/probos/security/container_sandbox.py:226-249`), through the image's entrypoint (no `--entrypoint`); the default image is `probos/cowork-base:latest` (`:81`), the default egress `bridge` (`:80`).
- **The chromadb grouped pull request recurs** (#1920, #1943, #2049: chromadb 1.5.8 to 1.5.9, `uv.lock` only; #2049 is CLOSED). Its four alerts have no patched release and every range ends at 1.5.9 (`DECISIONS.md:371-374`, D6), so 1.5.9 clears nothing.

## 2. Solution and decisions

| # | Decision |
|---|---|
| D1 | **A permanent workflow, `.github/workflows/cowork-image.yml`** (consult Q2 (a)). It builds the image on a GitHub-hosted `ubuntu-latest` runner and runs `docker/cowork-base/smoke/cowork_smoke.py` inside it the way production runs a command: `docker run --rm --network none`, through tini and `cowork-entrypoint` (which installs nothing when `/workspace/requirements.txt`, `/workspace/scratch/requirements.txt` and `PROBOS_PIP_EXTRAS` are absent, `cowork-entrypoint.sh:34-53`, then `exec "$@"`, `:65`), with only the script's directory mounted read-only. The script is mounted, never `COPY`ed, so the image under test is the image a TaskSession gets. Triggers: `pull_request` to main and `push` to `main` or `scratch/cowork-image/**`, both path-filtered to `docker/cowork-base/**`, the workflow file and `tests/test_ad815d_cowork_base.py`; and `workflow_dispatch`. Token `contents: read`; no secret; no uv; one action (`actions/checkout@v7`, the tag every workflow here uses) with `persist-credentials: false`; no `${{ }}` expression in any `run`. Job limit 30 min, build step 20, smoke 5. |
| D2 | **One smoke script, two callers.** The workflow and the slow test both run it, so the check is defined once. Module level imports only the standard library (the host's tests import it); each check imports what it uses. **N = 17 checks**, fixed by the contract: `pip_check`, `pins_installed`, `imports`, `pillow_roundtrip`, `docx_picture`, `pptx_picture`, `openpyxl_image`, `pandas_excel`, `weasyprint_pdf`, `reportlab_image`, `lxml_xpath`, `bs4_lxml`, `jinja2_render`, `markdown_convert`, `yaml_roundtrip`, `requests_prepare`, `httpx_request`. **N is pinned in three places that must agree:** the script's `CHECKS` registry, the test file's `EXPECTED_CHECKS` (which asserts the names, their order and `len == 17`), and the workflow's last step (`test "$last" = "cowork-smoke: 17/17 checks passed"`); a test asserts the workflow's number equals `len(CHECKS)`. Changing N changes all three in one commit. |
| D3 | **What "green" means.** The job succeeded **and** its last step saw `cowork-smoke: 17/17 checks passed` as the smoke's last line. A green aggregate alone is not a pass. A warning is printed (`WARN`) and is not a failure; a WeasyPrint log record at WARNING or above *is* a failure of `weasyprint_pdf` ("failed to load image" is such a record). |
| D4 | **One probe, never counted: `chromium_launch`.** It launches Playwright's Chromium headless, sets a page's content and reads it back, and prints `PROBE chromium_launch: ok` or `failed: ...`. Blind spot found while drafting (section 18): `python -m playwright install chromium` runs as root (`Dockerfile:50`, before `USER probos` at `:52`). **Confirmed by R0** (section 7): `PROBE chromium_launch: failed: Error: BrowserType.launch: Executable doesn't exist at /home/probos/.cache/ms-playwright/chromium-1134/chrome-linux/chrome`. Production reaches it: `src/probos/task_sessions/browser.py:93` calls `p.chromium.launch(headless=True)` in this container, so a headless TaskSession browser task fails in a rebuilt image. Filed as **F17 on #1905** (consult c4r0 Q3, made a checklist item because the discovery budget is spent; section 19). It is **not repaired in C4**: C4 keeps the image layers fixed so each slice's run is comparable. The probe stays a probe here. **One exception, ruled at R1 (c4r1):** C4c adds `libharfbuzz-subset0` to the WeasyPrint apt group (P-15), because WeasyPrint 70.0 logs a WARNING without it (R1-pin, section 7). It lands in the first pin slice, so R1, R2, R3 and R4 all run on the same layers and stay comparable with each other; only R0, the recorded red control on the old pins, ran without it. No other layer changes in C4. |
| D5 | **The slow test runs the script, and skips on GitHub Actions** unless `COWORK_SMOKE=1`. Reason: `cowork-image.yml` is the CI lane for the image, and a shard's 180 s per-test limit (`pyproject.toml:190`) is shorter than a build. Locally (Docker present) it runs, with `@pytest.mark.timeout(1260)` (its own 900 s build and 300 s smoke). The skip predicate becomes a function with five planted cases. This narrows consult Q3's "the slow test calling the script" only in where it runs, not in what it runs. |
| D6 | **Evidence before each pin moves: scratch runs** (section 7, the F12 shape). For each slice the orchestrator pushes a `scratch/cowork-image/c4-<run>` branch: one commit on `origin/main` that copies **only** the workflow file and `docker/cowork-base/` from the slice's commit (no `tests/`, `src/` or tracker change, so the gate receipt that governs pushing work does not apply to it, as for F12-R1). The run reads the image built from exactly the slice's `docker/cowork-base` tree (the build context) and its workflow; the record proves the tree equality with `git rev-parse`. **R0, the control, comes first: C4a-1 on the current pins.** Then **R0x**, a red witness (one planted failing import), then one run per pin slice. A ci.yml, docs.yml or ml-path.yml run cannot start from these pushes (their push triggers name only `main`: section 17). |
| D7 | **One major per slice** (`orchestrator.agent.md:95`); work in progress three slices (`:93`), so lxml is batch 2. Each slice is tested by its run on the cohort as merged so far; a slice whose run is red is dropped from its batch (the next slice is rebased and re-run) and its log goes to the Architect, except C4c (section 7, R1). **C4c is the first pin slice because the old pins cannot render a PDF (R0).** #1905 stays open until every slice has merged. |
| D8 | **The chromadb ignore rule** (consult Q4): `{dependency-name: "chromadb", versions: ["<=1.5.9"]}` on the uv entry. Guard, in the aiohttp rule's shape (`tests/test_bf1008_dependabot_config.py:143-155`): the rule exists exactly while `uv.lock`'s chromadb is at or below 1.5.9, so the test fails once the lock leaves the ranges and forces the rule's removal. The alerts are untouched and stay open as the watch; a fix would be above 1.5.9, which the rule does not cover. The one-rule assertion (`:286-287`) admits `chromadb` beside `aiohttp`, each with its own guard. |
| D9 | **Pin floors.** `FIRST_PATCHED` in the new test file holds each refreshed package's first patched version, read at 13:18Z on 2026-12-04; a parametrized test requires the pin at or above it. The first pin slice, C4c, introduces the table and the test; each pin slice adds its row, so each slice has a test change and a mutation row, and a later downgrade that would reopen alerts fails here. |
| D10 | **The WeasyPrint advisory with no patched release** (consult Q1, Q6 F-3). GitLab's record of GHSA-jhhc-3hcp-qhm5 (CVE-2026-49452, CSS injection through presentational hints) says "all versions up to 68.1.0" and "no solution available yet" (read 2026-12-04, section 18). If GitHub's range is the same, 70.0 is outside it and GitHub may close the alert after the merge; if GitHub's range is open-ended, it stays open as the watch. The orchestrator reads which before C4c (step W-A, section 7), and the DECISIONS entry takes the matching variant. **Read 2026-12-04 14:12Z: GitHub's range is `<= 68.1`, first patched null: variant W1** (alert 470 is expected to be reported fixed after C4c merges). Either way it records the reach (D6's form): ProbOS's own code never imports WeasyPrint (section 17); a crew script in a TaskSession container reaches the advisory only by passing `presentational_hints=True` with untrusted HTML; the effect is CSS injected into that script's own document. Dismissing an alert remains the Captain's decision. |

**Heavier designs rejected:**
- A Docker install on the Captain's host (consult Q2 (c)): it needs the Captain, an administrator and a standing VM; a free hosted runner gives the same build.
- Copying the smoke into the image: the image under test would no longer be the image a TaskSession gets.
- A hash-locked cohort (all transitive packages pinned): a separate decision C3 already declined; each run prints `pip freeze --all` as the record of what resolved.
- One combined image run for the whole batch: it cannot attribute a red result to one major.
- `container-structure-test` or a similar image-test tool: it adds a binary and a config language for checks that need Python logic anyway.
- Pinning actions by commit: every workflow here pins by tag (`ci.yml:50`, `docs.yml:18`, `ml-path.yml`); a repository-wide change, considered and deferred.
- Repairing the Chromium path inside C4 (D4, confirmed by R0): it changes a layer under every slice's evidence; F17 on #1905.
- Keeping the old order and judging R0 to R2 at 16/17 (consult c4r0, option B): no run before Pillow 13 and WeasyPrint 70 were stacked could test the Pillow-to-WeasyPrint image path (`document.write_pdf()` raises first), and a second fault in `weasyprint_pdf` would hide behind the first exception.
- Pinning `pydyf==0.11.0` to turn R0 green: it changes the control's tree, so R0 would no longer test the current pins, and adds a pin the next slice removes.
- Letting `weasyprint_pdf` tolerate the `Using fontTools instead of HarfBuzz-Subset` record (consult c4r1, option B): it changes an assertion to make a run pass (section 4), narrows D3's "no WARNING from weasyprint" to "no WARNING but one", and leaves the image on the subsetting path WeasyPrint says it will stop supporting.
- The HarfBuzz-Subset library as its own slice before C4c (c4r1, option C): its run alone is red (62.3 still fails with the `AttributeError`), so the first green run is still the pin and the library together; a smaller diff per commit is the only gain.

## 3. Operation order and commits

Batch 1 runs C4a-1, C4c, C4a-2, C4b, tracking (T1) in that order on one branch from the base; batch 2 (C4d) starts from `main` after batch 1 merges. The runs are numbered in the order they happen: **R1 = C4c, R2 = C4a-2, R3 = C4b, R4 = C4d**.

**The order used for C4a-1** (the orchestrator's, recorded): Builder; the consolidated focused check (section 6); local commit (explicit paths; `git diff --cached --stat` first, stop on an unexpected file or one with more than 200 deletions); the mutation campaign (section 8); R0 and R0x (section 7); then the Diff Reviewer (section 12), which reads the real run log. **A review repair that touches `docker/cowork-base/` or the workflow re-runs R0 and R0x** against the amended expectations (16/17 and 15/17, section 7); any other repair does not. Each later slice follows the same order: Builder, focused check, local commit, its rows, its run, then the delta review with the run record; a repair that changes `docker/cowork-base/` or the workflow after a run invalidates that run: run it again.

| Step | Who | What |
|---|---|---|
| A0 | Orchestrator | **Done** 2026-12-04 14:12Z: 65 open alerts on the file (section 7). |
| C4a-1 | Builder | **Done** (`bd42eb90`): N-1, N-2, N-3 (sections 5.1-5.3); P-1 to P-6 (5.4.1). 25 in the new file. Mutation rows M0-M27a, all killed (section 19). |
| R0, R0x | Orchestrator | **Done** (section 7). R0, the control, is **recorded red by one named defect** (16/17, `weasyprint_pdf`); R0x failed 15/17 as the red witness should. No re-run unless a C4a-1 review repair touches `docker/cowork-base/` or the workflow. |
| W-A | Orchestrator | **Done** 2026-12-04 14:12Z: variant **W1** (section 7). |
| C4c | Builder | P-9, P-15 and P-16 (5.4.2); introduces `from packaging.version import Version`, `FIRST_PATCHED = {"weasyprint": "70.0"}`, test F1, `HARFBUZZ_SUBSET`, `APT_INSTALL`, `APT_END` and test H1 (5.3). **27** in the new file. Rows M32, M34. Then **R1**: the tree-equality check against R1b first (section 7); a run only if it fails. |
| C4a-2 | Builder | P-7 (5.4.3) and the `markdown`, `jinja2`, `requests` rows. **30**. Rows M28-M30. Then **R2**. |
| C4b | Builder | P-8 (5.4.4) and the `pillow` row. **31**. Row M31. Then **R3**. |
| T1 | Builder | P-10, P-11 (trackers, variant W1, the evidence comment's id left as `<id>` for the orchestrator); regenerate the ledger pair (section 11). |
| G1 | Orchestrator | Merge `origin/main`, preflight, the broad gate, the pull request, its CI (section 10). |
| C4d | Builder | Batch 2, on `main` after batch 1 merges: P-12 (5.4.5) and the `lxml` row (**32**); row M33; then **R4**; then P-13, P-14, the ledger pair; gate G2; pull request. |

## 4. Builder: may and may not

**May:** wrap long lines; adjust comment wording keeping every fact; reorder tests within a file; replace `<date>` in P-10, P-11, P-13, P-14 with the commit's UTC date.

**May not:**
- push anything, create a `scratch/` branch, or run a workflow (the evidence runs are the orchestrator's);
- change the Dockerfile beyond P-1 and P-15 (no other layer, package, base image, user or Chromium change; P-15's line is byte-for-byte R1b's, with no comment added, so the slice's `docker/cowork-base` tree can equal R1b's), `cowork-entrypoint.sh`, any cohort pin beyond its slice's line, `ci.yml`, `docs.yml`, `ml-path.yml`, `tests/test_bf1008_c2_ci_workflows.py`, `tests/test_bf1008_c3_pinned_installs.py`, `uv.lock`, `pyproject.toml` or anything under `src/`;
- change `EXPECTED_CHECKS`, N, a check's assertion, a `FIRST_PATCHED` value or a planted case to make a test or a run pass; a mismatch is a hard stop;
- change `THIRD_PARTY_LICENSES.md` beyond P-16 (C4c), which is applied as written: no other entry, no edit to the policy text;
- edit `docs/development/open-ads-report.md` or `ad-ledger-snapshot.json` by hand;
- commit a mutant, a `.mutbak`, or any file outside the slice's list.

## 5. Implementation

### 5.1 N-1: `.github/workflows/cowork-image.yml` (new, C4a-1)

```yaml
name: Cowork image

# #1905 F16 (BF-1008): builds docker/cowork-base and runs its smoke script inside the built image, as a TaskSession
# command runs: offline (--network none), through the image's own entrypoint, with only the script's directory
# mounted read-only. It runs on a pull request or a push to main that changes the image, the script, this file or
# the image's test; on a push to a scratch/cowork-image/** branch (the orchestrator's evidence runs, never merged);
# and by hand. A pass is this job's success AND its last step seeing the total line. It is not a required check.
# tests/test_bf1008_c4_cowork_image.py pins this file and the smoke's check count.
on:
  pull_request:
    branches: [main]
    paths:
      - 'docker/cowork-base/**'
      - '.github/workflows/cowork-image.yml'
      - 'tests/test_ad815d_cowork_base.py'
  push:
    branches: [main, 'scratch/cowork-image/**']
    paths:
      - 'docker/cowork-base/**'
      - '.github/workflows/cowork-image.yml'
      - 'tests/test_ad815d_cowork_base.py'
  workflow_dispatch:

permissions:
  contents: read

jobs:
  cowork-image:
    runs-on: ubuntu-latest
    # The build fetches the apt stack, the cohort and Playwright's Chromium in their own layers (README: about
    # 3-5 min on broadband); the smoke takes well under a minute.
    timeout-minutes: 30

    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Build the image
        timeout-minutes: 20
        run: docker build --pull --progress=plain -t probos/cowork-base:ci docker/cowork-base

      # The cohort is pinned; what pip resolved under it is not. This is the record of both.
      - name: Record the installed distributions
        timeout-minutes: 2
        run: docker run --rm --pull never --network none probos/cowork-base:ci python -m pip freeze --all

      - name: Run the smoke script in the image, offline
        timeout-minutes: 5
        shell: bash
        run: >-
          docker run --rm --pull never --network none
          -v "$GITHUB_WORKSPACE/docker/cowork-base/smoke:/smoke:ro"
          probos/cowork-base:ci python /smoke/cowork_smoke.py
          | tee "$RUNNER_TEMP/cowork-smoke.log"

      - name: Require every check to have passed
        shell: bash
        run: |
          last="$(tail -n 1 "$RUNNER_TEMP/cowork-smoke.log")"
          echo "last line: $last"
          test "$last" = "cowork-smoke: 17/17 checks passed"
```

`shell: bash` runs `bash --noprofile --norc -eo pipefail`, so the smoke's exit status fails the step through the pipe.

### 5.2 N-2: `docker/cowork-base/smoke/cowork_smoke.py` (new, C4a-1)

```python
"""#1905 F16 (BF-1008): the cowork image's smoke test. It runs inside the built image, never on the host.

.github/workflows/cowork-image.yml and the slow test in tests/test_ad815d_cowork_base.py mount this directory
read-only at /smoke and run ``python /smoke/cowork_smoke.py`` with no network, through the image's own entrypoint,
as DockerContainerSandbox runs a TaskSession's command. Each check uses the cohort the way a crew script would,
across the packages that share Pillow and lxml. Nothing here reaches the network or writes a file.

Every output line starts with "cowork-smoke: ":
    PASS <check> | FAIL <check>: <error> | WARN <check>: <warning> | PROBE <name>: ok | PROBE <name>: failed: <error>
and the last line is "cowork-smoke: <passed>/<total> checks passed". The exit status is 0 only when every check
passed. A warning is reported, not a failure. A probe is reported and never counted: it records something the
image is not yet required to do. tests/test_bf1008_c4_cowork_image.py pins the check names and their count.

Only the standard library is imported at module level, so the host's tests can import this file.
"""

from __future__ import annotations

import base64
import importlib
import io
import json
import logging
import re
import subprocess
import sys
import warnings
import zipfile
from collections.abc import Callable, Sequence
from importlib import metadata
from pathlib import Path
from typing import TextIO

PREFIX = "cowork-smoke: "
# Where the Dockerfile copies the cohort (its COPY line): the image's own copy, so the check reads what was built.
REQUIREMENTS = Path("/opt/probos-cowork/requirements.txt")
# One module per pin in requirements.txt, in its order.
IMPORTS = (
    "docx", "openpyxl", "pptx", "xlsxwriter", "weasyprint", "reportlab", "PIL", "pandas",
    "markdown", "bs4", "lxml", "yaml", "jinja2", "httpx", "requests", "playwright",
)

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_VERSION = re.compile(r"[0-9][0-9A-Za-z.+-]*")

Check = Callable[[], None]


def read_pins(text: str) -> dict[str, str]:
    """Name -> version for each ``name==version`` line, names as written; comments and blank lines are skipped.

    Any other line raises ValueError, so a pin this reader cannot read fails the check instead of being skipped.
    """
    pins: dict[str, str] = {}
    seen: set[str] = set()
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        name, separator, version = (part.strip() for part in line.partition("=="))
        if not separator or not _NAME.fullmatch(name) or not _VERSION.fullmatch(version):
            raise ValueError(f"not an exact name==version pin: {raw.strip()!r}")
        canonical = re.sub(r"[-_.]+", "-", name).lower()
        if canonical in seen:
            raise ValueError(f"pinned twice: {name}")
        seen.add(canonical)
        pins[name] = version
    return pins


def _one_line(text: str) -> str:
    return " | ".join(part.strip() for part in text.splitlines() if part.strip()) or "(no message)"


def _png(size: tuple[int, int] = (16, 12)) -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 30, 60)).save(buffer, format="PNG")
    return buffer.getvalue()


def _installed(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


class _Records(logging.Handler):
    """Keeps every record at WARNING or above."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


# -- the checks -------------------------------------------------------------------------------------------------


def check_pip_check() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pip", "check"], capture_output=True, text=True, timeout=120, check=False
    )
    if result.returncode != 0:
        raise AssertionError(f"pip check exited {result.returncode}: {result.stdout}{result.stderr}")


def check_pins_installed() -> None:
    pins = read_pins(REQUIREMENTS.read_text(encoding="utf-8"))
    if not pins:
        raise AssertionError(f"{REQUIREMENTS} pins nothing")
    wrong = {name: (version, _installed(name)) for name, version in pins.items() if _installed(name) != version}
    if wrong:
        raise AssertionError(f"pinned != installed: {wrong}")


def check_imports() -> None:
    for module in IMPORTS:
        importlib.import_module(module)


def check_pillow_roundtrip() -> None:
    from PIL import Image

    for fmt, mode in (("PNG", "RGBA"), ("JPEG", "RGB")):
        buffer = io.BytesIO()
        Image.new(mode, (17, 9), "teal").save(buffer, format=fmt)
        buffer.seek(0)
        with Image.open(buffer) as image:
            image.load()
            found = (image.format, image.size, image.mode)
        if found != (fmt, (17, 9), mode):
            raise AssertionError(f"{fmt}: {found}")


def check_docx_picture() -> None:
    import docx
    from docx.shared import Inches

    document = docx.Document()
    document.add_paragraph("cowork smoke")
    document.add_picture(io.BytesIO(_png()), width=Inches(1))
    buffer = io.BytesIO()
    document.save(buffer)
    buffer.seek(0)
    reopened = docx.Document(buffer)
    texts = [paragraph.text for paragraph in reopened.paragraphs]
    if "cowork smoke" not in texts or len(reopened.inline_shapes) != 1:
        raise AssertionError(f"texts={texts} inline_shapes={len(reopened.inline_shapes)}")


def check_pptx_picture() -> None:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    from pptx.util import Inches

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.shapes.add_picture(io.BytesIO(_png()), Inches(1), Inches(1))
    buffer = io.BytesIO()
    presentation.save(buffer)
    buffer.seek(0)
    shapes = list(Presentation(buffer).slides[0].shapes)
    pictures = [shape for shape in shapes if shape.shape_type == MSO_SHAPE_TYPE.PICTURE]
    if len(pictures) != 1:
        raise AssertionError(f"{len(pictures)} pictures among {len(shapes)} shapes")


def check_openpyxl_image() -> None:
    import openpyxl
    from openpyxl.drawing.image import Image as SheetImage

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet["A1"] = "cowork smoke"
    sheet.add_image(SheetImage(io.BytesIO(_png())), "B2")
    first = io.BytesIO()
    workbook.save(first)
    first.seek(0)
    reopened = openpyxl.load_workbook(first)
    if reopened.active["A1"].value != "cowork smoke":
        raise AssertionError(f"A1={reopened.active['A1'].value!r}")
    # Saved again after loading: the image survives only if the reader loaded it (through Pillow).
    second = io.BytesIO()
    reopened.save(second)
    with zipfile.ZipFile(second) as archive:
        media = [name for name in archive.namelist() if name.startswith("xl/media/")]
    if len(media) != 1:
        raise AssertionError(f"media after a reload: {media}")


def check_pandas_excel() -> None:
    import pandas as pd

    frame = pd.DataFrame({"name": ["a", "b"], "value": [1, 2]})
    for engine in ("openpyxl", "xlsxwriter"):
        buffer = io.BytesIO()
        frame.to_excel(buffer, index=False, engine=engine)
        buffer.seek(0)
        back = pd.read_excel(buffer, engine="openpyxl")
        if not back.equals(frame):
            raise AssertionError(f"{engine}: {back.to_dict()}")


def check_weasyprint_pdf() -> None:
    from weasyprint import HTML

    png = base64.b64encode(_png((8, 8))).decode("ascii")
    html = (
        "<html><head><style>body{font-family:sans-serif} td{border:1px solid #000;padding:2px}</style></head>"
        f'<body><h1>cowork smoke</h1><img src="data:image/png;base64,{png}" width="8" height="8">'
        "<table><tr><td>a</td><td>1</td></tr><tr><td>b</td><td>2</td></tr></table></body></html>"
    )
    records = _Records()
    logger = logging.getLogger("weasyprint")
    logger.addHandler(records)
    try:
        document = HTML(string=html).render()
        pdf = document.write_pdf()
    finally:
        logger.removeHandler(records)
    if len(document.pages) != 1 or not pdf.startswith(b"%PDF-"):
        raise AssertionError(f"pages={len(document.pages)} head={pdf[:8]!r}")
    if records.records:
        raise AssertionError("weasyprint logged: " + "; ".join(record.getMessage() for record in records.records))


def check_reportlab_image() -> None:
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, "cowork smoke")
    pdf.drawImage(ImageReader(io.BytesIO(_png())), 72, 600, width=32, height=24)
    pdf.showPage()
    pdf.save()
    if not buffer.getvalue().startswith(b"%PDF-"):
        raise AssertionError(f"head={buffer.getvalue()[:8]!r}")


def check_lxml_xpath() -> None:
    from lxml import etree

    root = etree.fromstring(b"<r><i n='1'>a</i><i n='2'>b</i></r>")
    found = root.xpath("//i[@n='2']/text()")
    if found != ["b"]:
        raise AssertionError(f"xpath={found}")


def check_bs4_lxml() -> None:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup("<html><body><p class='x'>cowork</p><p>smoke</p></body></html>", "lxml")
    texts = [paragraph.get_text() for paragraph in soup.select("p")]
    marked = soup.select_one("p.x")
    if texts != ["cowork", "smoke"] or marked is None or marked.get_text() != "cowork":
        raise AssertionError(f"texts={texts} marked={marked}")


def check_jinja2_render() -> None:
    from jinja2 import Environment

    out = Environment(autoescape=True).from_string("{% for n in names %}<b>{{ n }}</b>{% endfor %}").render(
        names=["a", "<x>"]
    )
    if out != "<b>a</b><b>&lt;x&gt;</b>":
        raise AssertionError(f"render={out!r}")


def check_markdown_convert() -> None:
    import markdown

    html = markdown.markdown("# Title\n\n| a | b |\n|---|---|\n| 1 | 2 |\n", extensions=["tables"])
    if "<h1>Title</h1>" not in html or "<table>" not in html:
        raise AssertionError(f"html={html!r}")


def check_yaml_roundtrip() -> None:
    import yaml

    data = {"a": [1, 2], "b": {"c": "d"}}
    back = yaml.safe_load(yaml.safe_dump(data))
    if back != data:
        raise AssertionError(f"back={back}")


def check_requests_prepare() -> None:
    import requests

    prepared = requests.Request(
        "POST", "https://example.invalid/api", params={"q": "a b"}, json={"k": 1}
    ).prepare()
    if prepared.url != "https://example.invalid/api?q=a+b" or prepared.headers.get("Content-Type") != "application/json":
        raise AssertionError(f"url={prepared.url} headers={dict(prepared.headers)}")
    if json.loads(prepared.body) != {"k": 1}:
        raise AssertionError(f"body={prepared.body!r}")


def check_httpx_request() -> None:
    import httpx

    request = httpx.Request("GET", "https://example.invalid/path", params={"q": "a b"})
    if request.url.host != "example.invalid" or request.url.params.get("q") != "a b":
        raise AssertionError(f"url={request.url}")


def probe_chromium_launch() -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, timeout=30_000)
        try:
            page = browser.new_page()
            page.set_content("<p id='x'>cowork smoke</p>")
            text = page.inner_text("#x")
        finally:
            browser.close()
    if text != "cowork smoke":
        raise AssertionError(f"text={text!r}")


CHECKS: tuple[tuple[str, Check], ...] = (
    ("pip_check", check_pip_check),
    ("pins_installed", check_pins_installed),
    ("imports", check_imports),
    ("pillow_roundtrip", check_pillow_roundtrip),
    ("docx_picture", check_docx_picture),
    ("pptx_picture", check_pptx_picture),
    ("openpyxl_image", check_openpyxl_image),
    ("pandas_excel", check_pandas_excel),
    ("weasyprint_pdf", check_weasyprint_pdf),
    ("reportlab_image", check_reportlab_image),
    ("lxml_xpath", check_lxml_xpath),
    ("bs4_lxml", check_bs4_lxml),
    ("jinja2_render", check_jinja2_render),
    ("markdown_convert", check_markdown_convert),
    ("yaml_roundtrip", check_yaml_roundtrip),
    ("requests_prepare", check_requests_prepare),
    ("httpx_request", check_httpx_request),
)
PROBES: tuple[tuple[str, Check], ...] = (("chromium_launch", probe_chromium_launch),)


def run(checks: Sequence[tuple[str, Check]], probes: Sequence[tuple[str, Check]], out: TextIO) -> int:
    """Run every check, then every probe; print one line each and the total last. 0 only when every check passed."""
    if not checks:
        raise ValueError("no checks to run")
    passed = 0
    for name, check in checks:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                check()
            except Exception as exc:  # a failed check is reported and the next one runs
                print(f"{PREFIX}FAIL {name}: {type(exc).__name__}: {_one_line(str(exc))}", file=out)
            else:
                passed += 1
                print(f"{PREFIX}PASS {name}", file=out)
        for warning in caught:
            print(f"{PREFIX}WARN {name}: {warning.category.__name__}: {_one_line(str(warning.message))}", file=out)
    for name, probe in probes:
        try:
            probe()
        except Exception as exc:  # a probe is reported, never counted
            print(f"{PREFIX}PROBE {name}: failed: {type(exc).__name__}: {_one_line(str(exc))}", file=out)
        else:
            print(f"{PREFIX}PROBE {name}: ok", file=out)
    print(f"{PREFIX}{passed}/{len(checks)} checks passed", file=out)
    out.flush()
    return 0 if passed == len(checks) else 1


def main() -> int:
    return run(CHECKS, PROBES, sys.stdout)


if __name__ == "__main__":
    raise SystemExit(main())
```

### 5.3 N-3: `tests/test_bf1008_c4_cowork_image.py` (new, C4a-1; F1 and its rows added in C4c, C4a-2, C4b, C4d)

Module docstring: what it guards (the workflow's shape and security, the smoke's registry and runner, the docs pointers, the pin floors; from C4c also the image's HarfBuzz-Subset package), that nothing here needs Docker, and the run line `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c4_cowork_image.py -q -n 0`. Constants:

```python
REPO_ROOT = Path(__file__).resolve().parents[1]
COWORK_DIR = REPO_ROOT / "docker" / "cowork-base"
SMOKE_PY = COWORK_DIR / "smoke" / "cowork_smoke.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "cowork-image.yml"
PATHS = ["docker/cowork-base/**", ".github/workflows/cowork-image.yml", "tests/test_ad815d_cowork_base.py"]
EXPECTED_CHECKS = (
    "pip_check", "pins_installed", "imports", "pillow_roundtrip", "docx_picture", "pptx_picture",
    "openpyxl_image", "pandas_excel", "weasyprint_pdf", "reportlab_image", "lxml_xpath", "bs4_lxml",
    "jinja2_render", "markdown_convert", "yaml_roundtrip", "requests_prepare", "httpx_request",
)
SMOKE_RUN = [
    "docker", "run", "--rm", "--pull", "never", "--network", "none",
    "-v", "$GITHUB_WORKSPACE/docker/cowork-base/smoke:/smoke:ro",
    "probos/cowork-base:ci", "python", "/smoke/cowork_smoke.py",
    "|", "tee", "$RUNNER_TEMP/cowork-smoke.log",
]
# The first patched version of the open alerts on docker/cowork-base/requirements.txt, read 2026-12-04 13:18Z
# (#1905 C4). Each pin slice adds its package; a pin below its floor reopens alerts.
FIRST_PATCHED = {"weasyprint": "70.0"}
# WeasyPrint 70.0 logs a WARNING and subsets fonts with fontTools when this library is absent (#1905 C4, R1).
HARFBUZZ_SUBSET = "libharfbuzz-subset0"
APT_INSTALL = "RUN apt-get update && apt-get install -y --no-install-recommends \\"
APT_END = "&& rm -rf /var/lib/apt/lists/*"
```

(`HARFBUZZ_SUBSET`, `APT_INSTALL`, `APT_END` and test H1 are added by **C4c** with P-15, placed after `FIRST_PATCHED`. `APT_INSTALL` and `APT_END` are the Dockerfile's lines 23 and 33, stripped.)

(`FIRST_PATCHED` and its test F1 are added by the first pin slice, **C4c**, not C4a-1: C4a-1 is the control on the old pins, and a parametrized test over an empty table would collect a placeholder. C4c also adds `from packaging.version import Version` after the file's `from packaging.utils import canonicalize_name`, and places `FIRST_PATCHED` after `SMOKE_RUN`. Keys are canonical lower-case names. C4a-2 adds `"markdown": "3.8.1"`, `"jinja2": "3.1.6"`, `"requests": "2.33.0"`; C4b `"pillow": "13.0.0"`; C4d `"lxml": "6.1.0"`. After C4d: `{"weasyprint": "70.0", "markdown": "3.8.1", "jinja2": "3.1.6", "requests": "2.33.0", "pillow": "13.0.0", "lxml": "6.1.0"}`.)

The smoke module is loaded once per module (`importlib.util.spec_from_file_location("cowork_smoke_under_test", SMOKE_PY)`, `module_from_spec`, `exec_module`), never by name from `sys.path`. Workflow triggers are read as `workflow.get("on", workflow.get(True))` (PyYAML reads `on` as `True`; `tests/test_bf1008_c3_pinned_installs.py:200`). Requirement names are compared with `packaging.utils.canonicalize_name`, versions with `packaging.version.Version`.

| # | Test | Asserts | Count |
|---|---|---|---|
| S1 | `test_the_smoke_declares_the_contracts_checks_and_probe` | `tuple(n for n, _ in CHECKS) == EXPECTED_CHECKS`, `len == 17`, every entry callable; `PROBES` names are exactly `("chromium_launch",)`. | 1 |
| S2 | `test_the_smoke_imports_only_the_standard_library_at_module_level` | `ast.parse(SMOKE_PY)`: every top-level `Import`/`ImportFrom` (except `__future__`) has a root in `sys.stdlib_module_names`. | 1 |
| S3 | `test_the_smoke_reads_the_cohort_where_the_dockerfile_copies_it` | The Dockerfile's one line starting `COPY requirements.txt ` names a destination equal to `smoke.REQUIREMENTS.as_posix()`. | 1 |
| S4 | `test_the_smoke_imports_one_module_per_pin` | `len(smoke.IMPORTS) == len(smoke.read_pins(<requirements.txt>)) == 16`. | 1 |
| S5 | `test_read_pins_accepts[plain, comments-and-blanks, inline-comment, crlf]` | e.g. `"# c\n\nPillow==10.4.0  # Images\r\nlxml==5.3.0\n"` gives `{"Pillow": "10.4.0", "lxml": "5.3.0"}`; each case states its dict. | 4 |
| S6 | `test_read_pins_refuses[range, no-version, duplicate, marker, option]` | `Pillow>=10.4.0`; `Pillow==`; `Pillow==1.0\npillow==1.0` (the message names `pinned twice`); `lxml==5.3.0 ; python_version < "4"`; `-r other.txt`: each raises `ValueError`. | 5 |
| S7 | `test_read_pins_agrees_with_packaging_on_the_cohort_file` | On the live `requirements.txt`, `{canonicalize_name(k): v}` of `read_pins` equals the map built with `packaging.requirements.Requirement` from each non-comment line. | 1 |
| S8 | `test_run_reports_each_check_warning_probe_and_the_total` | Planted checks `ok` (returns), `fails` (raises `ValueError("first\nsecond")`), `warns` (calls `warnings.warn("careful", UserWarning)`, returns); probes `probe_ok`, `probe_bad` (raises `RuntimeError("no browser")`); `out = io.StringIO()`. Return value 1; `out.getvalue().splitlines()` is exactly: `cowork-smoke: PASS ok`, `cowork-smoke: FAIL fails: ValueError: first \| second`, `cowork-smoke: PASS warns`, `cowork-smoke: WARN warns: UserWarning: careful`, `cowork-smoke: PROBE probe_ok: ok`, `cowork-smoke: PROBE probe_bad: failed: RuntimeError: no browser`, `cowork-smoke: 2/3 checks passed`. (The `\|` is the table's escape; the line holds `first | second`.) | 1 |
| S9 | `test_run_exits_zero_only_when_every_check_passed` | Three passing checks: returns 0, last line `cowork-smoke: 3/3 checks passed`. | 1 |
| S10 | `test_a_probe_failure_changes_neither_the_count_nor_the_exit` | Two passing checks, one failing probe: returns 0, last line `cowork-smoke: 2/2 checks passed`. | 1 |
| S11 | `test_run_refuses_an_empty_registry` | `run((), (), out)` raises `ValueError`; nothing printed. | 1 |
| W1 | `test_cowork_image_triggers` | `on` keys are exactly `{pull_request, push, workflow_dispatch}`; `workflow_dispatch` is `None`; `pull_request == {"branches": ["main"], "paths": PATHS}`; `push == {"branches": ["main", "scratch/cowork-image/**"], "paths": PATHS}`. | 1 |
| W2 | `test_cowork_image_token_is_read_only_and_names_no_secret` | Top-level `permissions == {"contents": "read"}`; no job has `permissions`; the raw text contains none of `secrets.`, `pull_request_target`, `workflow_run`, `GITHUB_TOKEN`. | 1 |
| W3 | `test_no_run_step_interpolates_an_expression` | No step's `run` contains `${{`. | 1 |
| W4 | `test_cowork_image_job_shape` | `jobs` keys exactly `{"cowork-image"}`; `runs-on == "ubuntu-latest"`; `timeout-minutes == 30`; step 0 is exactly `{"uses": "actions/checkout@v7", "with": {"persist-credentials": False}}`; no other step has `uses`; step names in order: `Build the image`, `Record the installed distributions`, `Run the smoke script in the image, offline`, `Require every check to have passed`; build `run` is exactly `docker build --pull --progress=plain -t probos/cowork-base:ci docker/cowork-base` with `timeout-minutes == 20`; record `run` exactly `docker run --rm --pull never --network none probos/cowork-base:ci python -m pip freeze --all` with 2. | 1 |
| W5 | `test_cowork_image_runs_the_smoke_offline_through_the_image_entrypoint` | The smoke step's `shell == "bash"`, `timeout-minutes == 5`, and `shlex.split(run) == SMOKE_RUN` (exact: so no `--entrypoint`, `--privileged`, `--user`, `-e`, `--cap-add` or second `-v` can appear). | 1 |
| W6 | `test_cowork_image_requires_the_contracts_total_line` | The last step's `shell == "bash"`; its `run` holds exactly one line `test "$last" = "cowork-smoke: N/N checks passed"`, and `N == len(smoke.CHECKS) == len(EXPECTED_CHECKS)`. | 1 |
| D1 | `test_the_readme_dockerfile_and_requirements_point_to_the_smoke` | `smoke/cowork_smoke.py` appears in the Dockerfile, the README and `requirements.txt`; the README holds the line `docker run --rm --network none -v "$PWD/docker/cowork-base/smoke:/smoke:ro" \`. | 1 |
| F1 | `test_the_cohort_is_at_or_above_the_first_patched_version[<package>]` (C4c on) | Parametrized over `list(FIRST_PATCHED)`, so the ids are the canonical names (`[weasyprint]`, `[markdown]`, `[jinja2]`, `[requests]`, `[pillow]`, `[lxml]`). With `pins = {canonicalize_name(k): v for k, v in smoke.read_pins((COWORK_DIR / "requirements.txt").read_text(encoding="utf-8")).items()}` (the form of S4 and S7): the package is in `pins`, and `Version(pins[package]) >= Version(FIRST_PATCHED[package])`. | 1 (C4c), 4 (C4a-2), 5 (C4b), 6 (C4d) |
| H1 | `test_the_image_installs_harfbuzz_subset_for_weasyprint` (C4c on) | With `lines = [line.strip() for line in (COWORK_DIR / "Dockerfile").read_text(encoding="utf-8").splitlines()]`, `start = lines.index(APT_INSTALL)`, `end = lines.index(APT_END)` and `holders = [i for i, line in enumerate(lines) if HARFBUZZ_SUBSET in line.split()]`: `len(holders) == 1`, `start < holders[0] < end`, and `not lines[holders[0]].startswith("#")` (a comment line inside the `RUN` continuation installs nothing). Each assertion's message names the package and says WeasyPrint 70.0 logs a WARNING without it. | 1 |

C4a-1 total: 1+1+1+1+4+5+1+1+1+1+1 + 6 + 1 = **25**. Then C4c **27** (F1 1, H1 1), C4a-2 **30**, C4b **31**, C4d **32**.

### 5.4 Blocks applied by the orchestrator's oracle

One `###` heading per slice, so `--range "<heading>|<next heading>"` addresses one slice's blocks. The pin blocks (5.4.2 to 5.4.5) all edit `docker/cowork-base/requirements.txt`; each SEARCH is a single line that occurs exactly once in that file (lines 10, 13, 17, 19, 21, 24 at the base), so they apply in any order. Each pin slice's diff of `requirements.txt` equals its bot pull request's diff (#2051, #2047, #2048, #2050) and nothing else. Each pin slice's test change (5.3) is the Builder's, not the oracle's. 5.4.2 also holds **P-15**, C4c's one Dockerfile block (c4r1), and **P-16**, its one `THIRD_PARTY_LICENSES.md` block (c4r2); its heading is `### 5.4.2 Blocks of C4c (P-9, P-15, P-16)`, so C4c's range is `"### 5.4.2 Blocks of C4c (P-9, P-15, P-16)|### 5.4.3 Blocks of C4a-2 (P-7)"`.

### 5.4.1 Blocks of C4a-1 (P-1 to P-6)

**P-1** (`docker/cowork-base/Dockerfile`, C4a-1; comments only, no layer changes)

SEARCH:
```
# the adjacent requirements.txt (#1905 F3); a bump is its own change, built and
# smoke-tested by hand (README.md), when the cohort has a coherent set of releases.
```
REPLACE:
```
# the adjacent requirements.txt (#1905 F3); a bump is its own change. #1905 F16:
# .github/workflows/cowork-image.yml builds this image and runs smoke/cowork_smoke.py in it (README.md).
```

**P-2** (`docker/cowork-base/README.md`, C4a-1)

SEARCH:
~~~
## Smoke test

After building locally:

```bash
docker run --rm probos/cowork-base:latest \
  python -c "import docx, openpyxl, pptx, weasyprint, pandas, playwright; print('OK')"
```

Expected output: `OK`.
~~~
REPLACE:
~~~
## Smoke test

`smoke/cowork_smoke.py` is the image's smoke test (#1905 F16). It runs inside the image, offline, through the
image's own entrypoint, with only its directory mounted read-only. From the repository root, after building:

```bash
docker run --rm --network none -v "$PWD/docker/cowork-base/smoke:/smoke:ro" \
  probos/cowork-base:latest python /smoke/cowork_smoke.py
```

It prints one `cowork-smoke:` line per check and ends with `cowork-smoke: N/N checks passed`; it exits non-zero if
any check failed. `.github/workflows/cowork-image.yml` builds the image and runs it on every pull request and push
to main that changes this directory; the slow test in `tests/test_ad815d_cowork_base.py` runs it where Docker is
available (not on GitHub Actions, where the workflow does).
~~~

**P-3** (`docker/cowork-base/requirements.txt`, C4a-1; header line 3)

SEARCH:
```
# A bump is its own change: rebuild the image and run its smoke test (README.md).
```
REPLACE:
```
# A bump is its own change: .github/workflows/cowork-image.yml builds the image and runs smoke/cowork_smoke.py in it.
```

**P-4** (`.github/dependabot.yml`, C4a-1; the uv entry's ignore rule)

SEARCH:
```
      uv-security:
        applies-to: security-updates
        patterns: ["*"]
        update-types: ["minor", "patch"]
  - package-ecosystem: "npm"
    directory: "/ui"
```
REPLACE:
```
      uv-security:
        applies-to: security-updates
        patterns: ["*"]
        update-types: ["minor", "patch"]
    ignore:
      # #1905 C4 (F16): chromadb's open alerts (DECISIONS.md, BF-1008 batch A, D6) have no patched release and every
      # range ends at 1.5.9, so the grouped pull request that proposes 1.5.9 clears nothing (#1920, #1943, #2049).
      # The alerts stay open as the watch. tests/test_bf1008_dependabot_config.py fails once uv.lock leaves 1.5.9.
      - dependency-name: "chromadb"
        versions: ["<=1.5.9"]
  - package-ecosystem: "npm"
    directory: "/ui"
```

**P-5** (`tests/test_bf1008_dependabot_config.py`, C4a-1). Six pairs, in order.

P-5a (module docstring)

SEARCH:
```
arrives as its own pull request. Its aiohttp ignore rule exists exactly while ``pyproject.toml`` caps
aiohttp. GitHub parses the configuration only after the merge, where no check of ours sees an error, so
these checks run first.
```
REPLACE:
```
arrives as its own pull request. Its aiohttp ignore rule exists exactly while ``pyproject.toml`` caps
aiohttp, and its chromadb rule exactly while ``uv.lock`` holds a chromadb inside the advisories that have no
patched release (#1905 C4). GitHub parses the configuration only after the merge, where no check of ours sees
an error, so these checks run first.
```

P-5b (imports and the lock path)

SEARCH:
```
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPENDABOT_YML = REPO_ROOT / ".github" / "dependabot.yml"
PYPROJECT = REPO_ROOT / "pyproject.toml"
```
REPLACE:
```
import pytest
import yaml
from packaging.version import Version

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPENDABOT_YML = REPO_ROOT / ".github" / "dependabot.yml"
PYPROJECT = REPO_ROOT / "pyproject.toml"
UV_LOCK = REPO_ROOT / "uv.lock"
```

P-5c (the rule's constants)

SEARCH:
```
_UPPER_BOUND = re.compile(r"^<(?P<version>\d+(?:\.\d+)*)$")
```
REPLACE:
```
_UPPER_BOUND = re.compile(r"^<(?P<version>\d+(?:\.\d+)*)$")

# #1905 C4 (F16): chromadb's four open alerts (DECISIONS.md, BF-1008 batch A, D6) have no patched release and every
# range ends at 1.5.9, so a grouped pull request that proposes 1.5.9 clears nothing (#1920, #1943, #2049). The rule
# exists exactly while the locked chromadb is at or below 1.5.9; past it, the rule must go.
CHROMADB_LAST_AFFECTED = "1.5.9"
CHROMADB_RULE = {"dependency-name": "chromadb", "versions": [f"<={CHROMADB_LAST_AFFECTED}"]}
```

P-5d (two helpers, before `project_requirements`)

SEARCH:
```
    return None


def project_requirements(pyproject: dict[str, Any]) -> list[str]:
```
REPLACE:
```
    return None


def locked_version(lock_text: str, name: str) -> str | None:
    """The version ``uv.lock`` resolves for ``name``, or None; two entries (a fork by marker) raise."""
    found = [
        package.get("version")
        for package in tomllib.loads(lock_text).get("package", [])
        if package.get("name") == name
    ]
    if len(found) > 1:
        raise ValueError(f"uv.lock resolves {name} more than once: {found}")
    return found[0] if found else None


def chromadb_ignore_problem(locked: str | None, uv_entry: dict[str, Any]) -> str | None:
    """None when the uv entry ignores chromadb up to 1.5.9 exactly while the lock is inside that range."""
    rules = [
        rule for rule in uv_entry.get("ignore") or []
        if isinstance(rule, dict) and rule.get("dependency-name") == "chromadb"
    ]
    if locked is None or Version(locked) > Version(CHROMADB_LAST_AFFECTED):
        return f"uv.lock holds chromadb {locked}, past {CHROMADB_LAST_AFFECTED}: remove {rules}" if rules else None
    if rules != [CHROMADB_RULE]:
        return f"uv.lock holds chromadb {locked}, so the uv entry must carry exactly {[CHROMADB_RULE]}; found {rules}"
    return None


def project_requirements(pyproject: dict[str, Any]) -> list[str]:
```

P-5e (the one-rule assertion admits chromadb beside aiohttp)

SEARCH:
```
    # The aiohttp rule is the only ignore rule: another one is a new decision and needs its own guard here.
    assert [rule.get("dependency-name") for rule in uv_entry.get("ignore") or []] in ([], ["aiohttp"])
```
REPLACE:
```
    # Each ignore rule is a decision with its own guard here: aiohttp's above, chromadb's in
    # test_the_locked_chromadb_and_its_ignore_rule_agree (#1905 C4). A third rule needs its own.
    names = [rule.get("dependency-name") for rule in uv_entry.get("ignore") or []]
    assert len(names) == len(set(names)) and set(names) <= {"aiohttp", "chromadb"}, names
```

P-5f (the new tests, at the end of the file)

SEARCH:
```
    with pytest.raises(ValueError, match="write the aiohttp cap as <V"):
        aiohttp_cap([requirement])
```
REPLACE:
```
    with pytest.raises(ValueError, match="write the aiohttp cap as <V"):
        aiohttp_cap([requirement])


# -- 7: the chromadb rule and the lock move together (#1905 C4) ----------------------------------------------


def test_the_locked_chromadb_and_its_ignore_rule_agree() -> None:
    locked = locked_version(UV_LOCK.read_text(encoding="utf-8"), "chromadb")

    assert locked is not None, "premise: uv.lock holds chromadb"
    assert chromadb_ignore_problem(locked, _entry(_config(), "uv", "/")) is None


@pytest.mark.parametrize(
    ("locked", "ignore", "fails"),
    [
        pytest.param("1.5.8", [CHROMADB_RULE], False, id="affected-with-the-rule"),
        pytest.param("1.5.9", [CHROMADB_RULE], False, id="last-affected-with-the-rule"),
        pytest.param("1.5.10", None, False, id="past-without-a-rule"),
        pytest.param(None, None, False, id="absent-without-a-rule"),
        pytest.param("1.5.8", None, True, id="affected-without-a-rule"),
        pytest.param(
            "1.5.8", [{"dependency-name": "chromadb", "versions": ["<1.5.9"]}], True, id="affected-with-another-range"
        ),
        pytest.param("1.5.10", [CHROMADB_RULE], True, id="stale-rule"),
        pytest.param(None, [CHROMADB_RULE], True, id="absent-with-a-rule"),
    ],
)
def test_the_chromadb_checker(locked: str | None, ignore: list[dict[str, Any]] | None, fails: bool) -> None:
    uv_entry: dict[str, Any] = {"package-ecosystem": "uv", "directory": "/"}
    if ignore is not None:
        uv_entry["ignore"] = ignore

    assert (chromadb_ignore_problem(locked, uv_entry) is not None) is fails
```

**P-6** (`tests/test_ad815d_cowork_base.py`, C4a-1). Five pairs, a to e, in order.

P-6a (docstring)

SEARCH:
```
File-layout + entrypoint-content checks always run. The build/smoke
pair that actually exercises Docker is skipped when docker is missing
(CI lanes can force-run via COWORK_SMOKE=1).
```
REPLACE:
```
File-layout + entrypoint-content checks always run. The build/smoke
pair that actually exercises Docker is skipped when docker is missing,
and on GitHub Actions, where .github/workflows/cowork-image.yml builds
the image and runs the same smoke script (#1905 F16); COWORK_SMOKE=1
forces it anywhere.
```

P-6b (imports)

SEARCH:
```
import os
import shutil
import subprocess
from pathlib import Path
```
REPLACE:
```
import os
import re
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path
```

P-6c (the skip rule becomes a function, with its planted cases)

SEARCH:
```
_NEED_DOCKER = pytest.mark.skipif(
    not _docker_available() and os.environ.get("COWORK_SMOKE") != "1",
    reason="docker not available; set COWORK_SMOKE=1 to force",
)
```
REPLACE:
```
def _docker_smoke_skipped(environ: Mapping[str, str], docker_available: bool) -> bool:
    """#1905 F16: skip where Docker is missing, and on GitHub Actions, where cowork-image.yml builds the image (a
    shard's 180 s per-test limit is shorter than a build); COWORK_SMOKE=1 forces the run anywhere."""
    if environ.get("COWORK_SMOKE") == "1":
        return False
    return not docker_available or environ.get("GITHUB_ACTIONS") == "true"


_NEED_DOCKER = pytest.mark.skipif(
    _docker_smoke_skipped(os.environ, _docker_available()),
    reason="docker not available, or on GitHub Actions (cowork-image.yml builds the image); COWORK_SMOKE=1 forces it",
)


@pytest.mark.parametrize(
    ("environ", "docker_available", "skipped"),
    [
        pytest.param({}, True, False, id="docker"),
        pytest.param({}, False, True, id="no-docker"),
        pytest.param({"GITHUB_ACTIONS": "true"}, True, True, id="github-actions"),
        pytest.param({"GITHUB_ACTIONS": "true", "COWORK_SMOKE": "1"}, True, False, id="forced-on-github-actions"),
        pytest.param({"COWORK_SMOKE": "1"}, False, False, id="forced-without-docker"),
    ],
)
def test_the_docker_smoke_runs_only_where_it_should(
    environ: dict[str, str], docker_available: bool, skipped: bool
) -> None:
    assert _docker_smoke_skipped(environ, docker_available) is skipped
```

P-6d (the slow test runs the smoke script)

SEARCH:
```
@_NEED_DOCKER
@pytest.mark.slow
def test_cowork_base_imports_all_pinned_libs():
    build = subprocess.run(
```
REPLACE:
```
_PASSED = re.compile(r"cowork-smoke: ([1-9][0-9]*)/\1 checks passed")


@_NEED_DOCKER
@pytest.mark.slow
@pytest.mark.timeout(1260)  # the build's 900 s and the smoke's 300 s below, not the suite's 180 s per test
def test_cowork_base_builds_and_passes_its_smoke():
    # #1905 F16: the smoke is smoke/cowork_smoke.py, run as .github/workflows/cowork-image.yml runs it: offline,
    # through the image's entrypoint, with only the script's directory mounted read-only. Its last line is the total.
    build = subprocess.run(
```

P-6e (the run itself)

SEARCH:
```
    run = subprocess.run(
        [
            _DOCKER, "run", "--rm", "probos/cowork-base:test",
            "python", "-c",
            "import docx, openpyxl, pptx, weasyprint, pandas, "
            "playwright, jinja2, bs4, lxml, PIL, reportlab, xlsxwriter; "
            "print('OK')",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert run.returncode == 0, f"smoke run failed:\n{run.stderr}"
    assert "OK" in run.stdout
```
REPLACE:
```
    run = subprocess.run(
        [
            _DOCKER, "run", "--rm", "--network", "none",
            "-v", f"{_DOCKERFILE_DIR / 'smoke'}:/smoke:ro",
            "probos/cowork-base:test", "python", "/smoke/cowork_smoke.py",
        ],
        capture_output=True,
        text=True,
        timeout=300,
    )
    lines = run.stdout.splitlines()
    assert run.returncode == 0 and lines and _PASSED.fullmatch(lines[-1]), (
        f"smoke failed:\n{run.stdout}\n{run.stderr}"
    )
```

### 5.4.2 Blocks of C4c (P-9, P-15, P-16)

**P-9** (`docker/cowork-base/requirements.txt`, C4c: WeasyPrint, #2051's diff)

SEARCH:
```
weasyprint==62.3
```
REPLACE:
```
weasyprint==70.0
```

**P-15** (`docker/cowork-base/Dockerfile`, C4c: one package in the WeasyPrint apt group; consult c4r1. The SEARCH is the Dockerfile's lines 29-31 at C4a-1 and at the base, unchanged by P-1. The REPLACE's middle line is byte-for-byte the line R1b ran, `3af24341` being the resulting Dockerfile blob; no comment is added.)

SEARCH:
```
        # WeasyPrint / cairo / fontconfig
        libpangocairo-1.0-0 libpangoft2-1.0-0 fonts-liberation \
        # build/runtime convenience
```
REPLACE:
```
        # WeasyPrint / cairo / fontconfig
        libpangocairo-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-liberation \
        # build/runtime convenience
```
Plus, in the new test file (5.3): `from packaging.version import Version`, `FIRST_PATCHED = {"weasyprint": "70.0"}`, test F1, `HARFBUZZ_SUBSET`, `APT_INSTALL`, `APT_END` and test H1. After the commit: `git rev-parse <C4c>:docker/cowork-base/Dockerfile` prints `3af24341e5f9fba0d107555e0f339083e395218e` and `git rev-parse <C4c>:docker/cowork-base` prints `ad34b12cadfba48fc4172f0c500ca7649ce5da34`; a different value is not a stop, it means R1 is run (section 7).

**P-16** (`THIRD_PARTY_LICENSES.md`, C4c: the register entry for the package P-15 adds; consult c4r2, review round 1 of C4c, F-1. The register's procedure, lines 51-60, asks for an entry for each new third-party component; P-15 adds one. The entry goes between the Music host entry and the Hearing worker entry, not at the end, because the file has no final newline and the SEARCH must be whole lines. The SEARCH is lines 212-214 at the base and at C4a-1, `i/lf w/crlf`; no section 5.4 block of any other slice touches this file.)

SEARCH:
```
- Plug-ins: the Captain's plug-ins are his, installed by him and never bundled.

## Hearing worker: librosa and its dependencies, sounddevice, PortAudio, numpy (AD-1378 S1)
```
REPLACE:
```
- Plug-ins: the Captain's plug-ins are his, installed by him and never bundled.

## HarfBuzz-Subset in the cowork image: libharfbuzz-subset0 (#1905 C4)

- Project: <https://github.com/harfbuzz/harfbuzz>
- Authors: the HarfBuzz contributors; its `COPYING` lists the copyright holders.
- License: the "Old MIT" licence, permissive: HarfBuzz's `COPYING` at tag `10.2.0` begins "HarfBuzz is licensed under the so-called "Old MIT" license". Debian's `debian/copyright` for `harfbuzz` 10.2.0-1+deb13u1 gives `Files: *` MIT, `src/hb-unicode-emoji-table.hh` Unicode and `src/hb-ucd.cc` ISC; its GPL and LGPL stanzas name build scripts (autotools files, `m4/`, `gtk-doc`) and test fonts, not the library's sources. Both read 2026-12-04.
- Used by: WeasyPrint 70.0 inside the cowork image, which loads `libharfbuzz-subset.so.0` at run time to subset fonts (without it, WeasyPrint subsets with fontTools and logs a warning). No module under `src/probos` loads it; ProbOS reaches the image only by running it as a container (`src/probos/security/container_sandbox.py`).
- Installation: the operator's `docker build` of `docker/cowork-base` installs the Debian package with apt (`docker/cowork-base/Dockerfile`, the WeasyPrint group). The base image is `python:3.12-slim`; the image's CI run of 2026-12-04 resolved 10.2.0-1+deb13u1 (Debian 13, trixie). Nothing is bundled in this repository.
- License posture (policy above): permissive; a shared library in an image the operator builds, never imported into the ProbOS process, vendored or committed.
- Not registered yet: the image's other components, its 23 other apt packages and the pip cohort in `docker/cowork-base/requirements.txt` (`python-docx` and `openpyxl` have entries above, for ProbOS's own use). Item F18 of #1905.

## Hearing worker: librosa and its dependencies, sounddevice, PortAudio, numpy (AD-1378 S1)
```
P-16 changes no file under `docker/cowork-base` and not the workflow, so the tree check above and R1b as R1 of record are unaffected. It has no test and no mutation row (section 8, "Not rows"); the Diff Reviewer checks it (section 12 (j)).

### 5.4.3 Blocks of C4a-2 (P-7)

**P-7** (`docker/cowork-base/requirements.txt`, C4a-2: the minor and patch group, #2047's diff)

SEARCH:
```
markdown==3.7
```
REPLACE:
```
markdown==3.8.1
```
SEARCH:
```
jinja2==3.1.4
```
REPLACE:
```
jinja2==3.1.6
```
SEARCH:
```
requests==2.32.3
```
REPLACE:
```
requests==2.33.0
```
Plus, in the new test file (5.3): `FIRST_PATCHED` gains `"markdown": "3.8.1"`, `"jinja2": "3.1.6"`, `"requests": "2.33.0"`.

### 5.4.4 Blocks of C4b (P-8)

**P-8** (`docker/cowork-base/requirements.txt`, C4b: Pillow, #2048's diff)

SEARCH:
```
Pillow==10.4.0
```
REPLACE:
```
Pillow==13.0.0
```
Plus, in the new test file (5.3): `FIRST_PATCHED` gains `"pillow": "13.0.0"`.

### 5.4.5 Blocks of C4d (P-12)

**P-12** (`docker/cowork-base/requirements.txt`, C4d, batch 2: lxml, #2050's diff)

SEARCH:
```
lxml==5.3.0
```
REPLACE:
```
lxml==6.1.0
```
Plus, in the new test file (5.3): `FIRST_PATCHED` gains `"lxml": "6.1.0"`.

## 6. Tests and the focused command

Section 5.3 names the new tests; P-5 and P-6 name theirs. The consolidated focused command for every slice (the orchestrator's, on each frozen candidate):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c4_cowork_image.py tests/test_bf1008_dependabot_config.py tests/test_ad815d_cowork_base.py tests/test_bf1008_c3_pinned_installs.py tests/test_bf1008_c2_ci_workflows.py tests/test_bf1008_c2_ml_path.py tests/test_ci_shards.py tests/test_ad705a_offline_stt_config.py tests/test_standing_orders_layout.py::test_retired_supervised_worker_profiles_are_gone -q -n 0
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf943_captain_document_write_refusal.py tests/test_bf911_protected_config_write_refusal.py tests/test_ad1344_constitution_write_refusal.py -q -n 0 -k channels
```

Expected: all pass; the new file collects the slice's count (C4a-1 25, C4c 27, C4a-2 30, C4b 31, C4d 32); `test_ad815d_cowork_base.py` shows the slow test skipped (no Docker). The second command's three tests scan every tracked `.github/` file with suffix `.yml`, so the new workflow is read there (it names neither rule). The first command's last node, `test_retired_supervised_worker_profiles_are_gone`, walks every file on disk under `.github`, `scripts`, `src` and `tests` (`test_standing_orders_layout.py:161,260`) and fails on a retired profile name, so it reads the new workflow, `dependabot.yml` and the three changed test files (not `docker/`). `tests/test_ad705a_offline_stt_config.py` (added c4r2) and `tests/test_bf1008_c3_pinned_installs.py` are the register's two readers (section 9), so P-16 is read in C4c. Before the broad gate the orchestrator runs `scripts/run_test_gate.py --preflight-only --label bf-1008-c4-b1` on the staged candidate.

## 7. The evidence runs (orchestrator)

**Where they run.** GitHub-hosted `ubuntu-latest`, free in this public repository (the F12-R1 precedent, C3 section 6). About 10 runner-minutes each. They use no host resource and take no gate lock.

**The scratch commit for run `<run>` of slice commit `S`** (from a clean worktree; record each command's output):
```
git fetch origin
git worktree add <scratch-worktree> -b scratch/cowork-image/c4-<run> origin/main
# in that worktree:
git checkout S -- .github/workflows/cowork-image.yml docker/cowork-base
git diff --cached --stat                       # only paths under docker/cowork-base/ and the workflow
git commit -m "#1905 F16 <run>: scratch evidence run, never merged (Refs #1905)"
git rev-parse HEAD                             # record: the scratch commit
git rev-parse HEAD:docker/cowork-base S:docker/cowork-base                                   # equal
git rev-parse HEAD:.github/workflows/cowork-image.yml S:.github/workflows/cowork-image.yml   # equal
git push origin scratch/cowork-image/c4-<run>
gh run list --branch scratch/cowork-image/c4-<run> --workflow cowork-image.yml --limit 5 --json databaseId,headSha,status,conclusion,url
gh run watch <databaseId> --exit-status
gh run view <databaseId> --log                 # keep; extract below
git push origin --delete scratch/cowork-image/c4-<run>
git ls-remote origin scratch/cowork-image/c4-<run>   # prints nothing
git worktree remove <scratch-worktree>
git branch -D scratch/cowork-image/c4-<run>
```
Pick the run whose `headSha` is the recorded scratch commit. Never open a pull request from the branch. The branch carries no `src/`, `tests/` or tracker change, so the gate receipt that governs pushing work does not apply to it, and it advances nothing.

**What is read from each run (the record):** run id and URL; the scratch commit and `S`; the two `rev-parse` equalities; the job's conclusion; every log line containing `cowork-smoke: ` in order (the 17 PASS/FAIL lines, any WARN lines, the PROBE line, the final line); the `pip freeze --all` step's output verbatim. **Pass** = conclusion `success` **and** the final line is `cowork-smoke: 17/17 checks passed`.

| Run | `S` | Expected | Otherwise |
|---|---|---|---|
| **R0** (control) | C4a-1 (old pins) | **Done, recorded red by one named defect** (record below). On a re-run (only if a C4a-1 review repair touches `docker/cowork-base/` or the workflow): conclusion `failure` at the smoke step; 16 PASS lines; exactly one FAIL line, `cowork-smoke: FAIL weasyprint_pdf: AttributeError: 'super' object has no attribute 'transform'`; total `cowork-smoke: 16/17 checks passed`; the freeze shows `weasyprint==62.3` and `pydyf` at 0.12.0 or later. Record the PROBE line. | Any other FAIL line or count: hard stop to the Architect with the log; no pin moves. A build failure in the apt or Chromium layer (the floating `python:3.12-slim` base, section 18): hard stop; C4 changes no layer beyond P-15. R0 is not re-run for P-15: it is the recorded red control on the old pins, and every later run (R1 to R4) carries P-15, so they are comparable with each other. |
| **R0x** (red witness) | C4a-1, with one change in the scratch commit only: `"playwright",` -> `"playwright", "probos_cowork_absent",` in `IMPORTS` (record `git diff S HEAD`: that one line) | **Done** (record below). On a re-run (same condition as R0): conclusion `failure` at the smoke step; lines include `cowork-smoke: FAIL imports: ModuleNotFoundError: No module named 'probos_cowork_absent'` and R0's `weasyprint_pdf` FAIL line, and the final `cowork-smoke: 15/17 checks passed`; the last step is skipped. Its tree-equality check is replaced by that one-line diff. R0x does not need a re-run once the control would be green: it tests whether a failed check fails the job, which does not depend on how many fail. | Any other outcome: hard stop (the red path is broken). |
| **R1** | C4c (P-9 and P-15) | pass 17/17. **First the tree check:** if `git rev-parse <C4c>:docker/cowork-base` is `ad34b12cadfba48fc4172f0c500ca7649ce5da34` (R1b's) and `git rev-parse <C4c>:.github/workflows/cowork-image.yml` is `35ef7f3d2f07a9ba53d8bb23317806b07605e893`, **R1b is R1 of record** and no run is made: the record is R1b's below plus those two outputs. Otherwise run R1 as above. | **Hard stop to the Architect**, with the log. C4c does **not** leave the batch: no later slice can be green without it. (R1-pin, below, was this stop.) |
| **R2** | C4a-2 | pass 17/17 | C4a-2 leaves the batch: C4b is rebased onto C4c and re-run as R3; the log goes to the Architect, who rules a follow-up slice. The group is not split without a ruling. |
| **R3** | C4b | pass 17/17 | C4b leaves the batch; the log goes to the Architect, who rules a follow-up slice. |
| **R4** (batch 2) | C4d | pass 17/17 | C4d does not merge; Architect. |

**Record of R0 (done 2026-12-04).** Run 47352482502 (https://github.com/seangalliher/ProbOS/actions/runs/47352482502), branch `scratch/cowork-image/c4-r0`, scratch commit `8dafe2453f44d0a86d05570d15dfcd36bf4b8f3d` (tree `b5c0927d664402d2a3d634ef870d90964999e039`); its `docker/cowork-base` blob `6ecffdb40209ba63bd5bd71077ee42fd750adf63` and workflow blob `35ef7f3d2f07a9ba53d8bb23317806b07605e893` are EQUAL to C4a-1's (`bd42eb90`). Job 14:18:11Z to 14:19:36Z (85 s); build and freeze `success`, smoke step `failure`, last step `skipped`, conclusion `failure`. Smoke lines: 16 PASS; one FAIL, `cowork-smoke: FAIL weasyprint_pdf: AttributeError: 'super' object has no attribute 'transform'`; three WARN lines, verbatim:
```
cowork-smoke: WARN imports: RequestsDependencyWarning: urllib3 (2.8.0) or chardet (7.7.0)/charset_normalizer (3.5.3) doesn't match a supported version!
cowork-smoke: WARN reportlab_image: DeprecationWarning: ast.NameConstant is deprecated and will be removed in Python 3.14; use ast.Constant instead
cowork-smoke: WARN bs4_lxml: DeprecationWarning: The 'strip_cdata' option of HTMLParser() has never done anything and will eventually be removed.
```
the PROBE line `cowork-smoke: PROBE chromium_launch: failed: Error: BrowserType.launch: Executable doesn't exist at /home/probos/.cache/ms-playwright/chromium-1134/chrome-linux/chrome | ...` (D4; F17 on #1905); and the total `cowork-smoke: 16/17 checks passed`. Freeze: 47 lines, including `pydyf==0.13.0`, `weasyprint==62.3`, `pillow==10.4.0`, `lxml==5.3.0`, `Markdown==3.7`, `Jinja2==3.1.4`, `requests==2.32.3`. **The cause** (read from the wheels by the orchestrator): WeasyPrint 62.3's `Stream.transform` calls `super().transform(...)` (`weasyprint/pdf/stream.py:245-246`); pydyf removed `Stream.transform` in 0.12.0 (2025-12-02), and 62.3's unbounded `pydyf>=0.10.0` installed 0.13.0. WeasyPrint 70.0 declares `pydyf>=0.11.0`. The WARN lines are not failures (D3); a WARN that appears or disappears after a bump is recorded, not ruled on.

**Record of R0x (done 2026-12-04).** Run 47352675576 (https://github.com/seangalliher/ProbOS/actions/runs/47352675576), branch `scratch/cowork-image/c4-r0x`, scratch commit `0b3c8a7f9b01432c46ef5c4e6792df07583ebbd9`: R0's tree plus the one planted `IMPORTS` line (verified by `git diff`). Smoke step `failure`, last step `skipped`, conclusion `failure`. Lines: `cowork-smoke: FAIL imports: ModuleNotFoundError: No module named 'probos_cowork_absent'`, R0's `weasyprint_pdf` FAIL line, R0's three WARN lines and PROBE line, total `cowork-smoke: 15/17 checks passed`. The original expectation (16/17) assumed a green control; 15/17 is the planted import plus the named fault.

Logs for both: the orchestrator's session files `scratch-c4-r0\` and `scratch-c4-r0x\` (`summary.txt`, `freeze.txt`, `job-*.log`). Both scratch branches are deleted.

**Record of R1-pin (done 2026-12-04; the pin alone, before P-15; the c4r1 hard stop).** Run 47368083180, scratch commit `be0272bb89cb1d48e4a2d789e67352ae844a12fa` (tree `624d750e`) from the first C4c commit `530e1f8a81a41417e6a565fc569059e6835d0c27` (P-9, F1; no P-15); `docker/cowork-base` tree `e63553948453c0e60e92b5bc6a0e68c8798d6e00` and workflow blob `35ef7f3d` EQUAL to that commit's. Build and freeze `success`, smoke step `failure`, last step `skipped`, conclusion `failure`; `cowork-smoke: 16/17 checks passed`. The one FAIL: `cowork-smoke: FAIL weasyprint_pdf: AssertionError: weasyprint logged: Using fontTools instead of HarfBuzz-Subset for font "Liberation Mono". This will be unsupported in future versions of WeasyPrint. Please install HarfBuzz-Subset >= 4.1.0 with your package manager.;` (the same record twice). A new WARN: `cowork-smoke: WARN imports: DeprecationWarning: HarfBuzz-Subset will be required by future versions of WeasyPrint. Please install this library with your package manager.` R0's three WARN lines and failed PROBE unchanged. Freeze: 46 lines (R0's 47 less `html5lib` and `six`, plus `tinyhtml5==2.1.0`; `weasyprint==70.0`; `pydyf==0.13.0`). **The cause** (read from the 70.0 wheel by the orchestrator): `weasyprint/text/ffi.py:512-515` loads `libharfbuzz-subset.so.0` with `allow_fail=True` and `:527-531` warns at import when it is absent; `weasyprint/pdf/fonts.py:209-217` subsets with HarfBuzz-Subset when present and at least 4.1.0, and otherwise logs the WARNING above and subsets with fontTools (70.0 changelog: "Add deprecation warnings when using fontTools for subsetting", #2886). The image installed no HarfBuzz-Subset library (`Dockerfile:29-30`). The AttributeError of R0 is gone: 70.0 renders the PDF. `weasyprint_pdf` behaved as designed (D3).

**Record of R1b (done 2026-12-04; the pin plus P-15's line; R1 of record when the tree check holds).** Run 47368728681, scratch commit `90dbf89d163a1d5c4dd52c4e3d636d5d75ce68f4` (tree `dd1ef0b0`): `530e1f8a`'s `docker/cowork-base` and workflow with one planted Dockerfile line, verified by `git diff 530e1f8a 90dbf89d -- docker/cowork-base/Dockerfile` (that one line: `libpangocairo-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-liberation \`). Its `docker/cowork-base` tree is `ad34b12cadfba48fc4172f0c500ca7649ce5da34`, its Dockerfile blob `3af24341e5f9fba0d107555e0f339083e395218e`, its workflow blob `35ef7f3d2f07a9ba53d8bb23317806b07605e893` (read by `git rev-parse`, c4r1). Conclusion `success`; `cowork-smoke: 17/17 checks passed` as the last line; the last step passed; `weasyprint_pdf` PASS; the import-time HarfBuzz-Subset WARN gone; R0's three WARN lines and failed PROBE unchanged; the freeze byte-identical to R1-pin's. Apt installed `libharfbuzz-subset0 10.2.0-1+deb13u1` (Debian trixie, 560 kB; `libharfbuzz0b` of the same version was already pulled in by Pango). **The finding:** the pin alone is red by a new WeasyPrint warning; the pin plus the library is green.

Logs for both: `scratch-c4-r1\` and `scratch-c4-r1b\` (`summary.txt`, `freeze.txt`, `job-*.log`). Both scratch branches are deleted.

**A0, the alerts before** (before C4a-1). **Done 2026-12-04 14:12Z:** 65 open alerts on the file, numbers 457 to 521: Pillow 54, WeasyPrint 4, Jinja2 3, requests 2, lxml 1, Markdown 1. The WeasyPrint row with no patched version is alert 470, GHSA-jhhc-3hcp-qhm5, CVE-2026-49452, severity medium. The command:
```
gh api "repos/seangalliher/ProbOS/dependabot/alerts?state=open&per_page=100" --paginate --jq '.[] | select(.dependency.manifest_path=="docker/cowork-base/requirements.txt") | [.number, .dependency.package.name, .security_advisory.ghsa_id, .security_vulnerability.vulnerable_version_range, (.security_vulnerability.first_patched_version.identifier // "none")] | @tsv'
```
Expected 65 rows: Pillow 54, WeasyPrint 4, jinja2 3, requests 2, lxml 1, Markdown 1 (13:18Z). A different set: record it and bring it to the Architect before C4a-2 (a new alert may raise a floor).

**W-A, the WeasyPrint advisory with no patched version** (before C4c): from A0, the WeasyPrint row whose last field is `none`; then `gh api /advisories/<ghsa> --jq '[.vulnerabilities[] | select(.package.name=="weasyprint") | {range: .vulnerable_version_range, patched: .first_patched_version}]'`. **W1:** the range excludes 70.0 (expected from GitLab's "up to 68.1.0"): GitHub is expected to report the alert fixed after the merge. **W2:** the range includes 70.0: it stays open as the watch. The tracker text takes the matching variant (P-11). **Done 2026-12-04 14:12Z:** GitHub's range for GHSA-jhhc-3hcp-qhm5 is `<= 68.1` and its first patched version is null, so 70.0 is outside the range: **variant W1** (expect GitHub to report alert 470 fixed after C4c merges). P-11 carries W1.

**Alerts each slice should clear** (reported by GitHub after the merge, never before): C4c, WeasyPrint 4 (W1); C4a-2, Markdown 1 + jinja2 3 + requests 2 = 6; C4b, Pillow 54; C4d, lxml 1. After the merge of each batch:
```
gh api "repos/seangalliher/ProbOS/dependabot/alerts?state=fixed&per_page=100" --paginate --jq '.[] | select(.dependency.manifest_path=="docker/cowork-base/requirements.txt") | [.number, .dependency.package.name, .fixed_at] | @tsv'
```
plus A0's command again for what remains open. Expected open after batch 1: lxml 1; after batch 2: none (W1). If GitHub has not updated within 24 h, record that and bring it to the Architect (not a stop).

**Where the record goes:** one #1905 comment per batch, posted after the batch's last run and before its tracker commit (T1 or T2), with A0, every run's record (R0's and R0x's, R0's PROBE line and its finding with the pydyf cause included; R1-pin's and R1b's, with the HarfBuzz-Subset finding and the tree check that made R1b R1 of record, or R1's own run) and W-A; its id replaces `<id>` in the trackers. After the merge, a reply to it carries the merge-commit run and the fixed and open alert lists.

## 8. Mutation rows

The Architect did not run these (a drafting call). Mutate one place, keeping a `.mutbak`; run the named test; restore. **One campaign of record** per slice: record the sha256 of every mutated file first; if the committed files match, the orchestrator does not repeat it. Rows on one file run one after another in one worktree. The Builder runs the host rows; R0x is the image-level row.

| Row | Slice | Mutant | Killed by (at least) |
|---|---|---|---|
| M0 | C4a-1 | none | all pass (25 new; +9; +5) |
| M1 | C4a-1 | smoke `run`: `return 0 if passed == len(checks) else 1` -> `return 0` | S8 |
| M2 | C4a-1 | `run`: the probe `except` body -> `raise` | S8, S10 |
| M3 | C4a-1 | `run`: the total line `{passed}/{len(checks)}` -> `{passed}/{passed}` | S8 |
| M4 | C4a-1 | `run`: delete the empty-registry guard | S11 |
| M5 | C4a-1 | `run`: delete the `for warning in caught:` loop | S8 |
| M6 | C4a-1 | `_one_line`: `" \| ".join(...)` -> `"\n".join(...)` | S8 |
| M7 | C4a-1 | `run`: `passed += 1` moved into the `except` branch | S8, S9 |
| M8 | C4a-1 | `read_pins`: `_VERSION.fullmatch(version)` -> `version` | S6[marker] |
| M9 | C4a-1 | `read_pins`: delete the `pinned twice` check | S6[duplicate] |
| M10 | C4a-1 | `read_pins`: `line.partition("==")` -> `line.partition("=")` (deleting `not separator or ` would be equivalent: the name rule still refuses `Pillow>=10.4.0`) | S5 (every case) |
| M11 | C4a-1 | `CHECKS`: delete the `weasyprint_pdf` entry | S1, W6 |
| M12 | C4a-1 | smoke: add top-level `from PIL import Image` | S2 |
| M13 | C4a-1 | smoke: `REQUIREMENTS` -> `Path("/opt/probos-cowork/requirements.in")` | S3 |
| M14 | C4a-1 | smoke: delete `"playwright",` from `IMPORTS` | S4 |
| M15 | C4a-1 | workflow: add `pull_request_target:` under `on` | W1, W2 |
| M16 | C4a-1 | workflow: `contents: read` -> `contents: write` | W2 |
| M17 | C4a-1 | workflow: delete `--network none` from the smoke step | W5 |
| M18 | C4a-1 | workflow: `:/smoke:ro` -> `:/smoke` | W5 |
| M19 | C4a-1 | workflow: insert `--entrypoint python` after `--rm` in the smoke step | W5 |
| M20 | C4a-1 | workflow: `17/17` -> `16/17` | W6 |
| M21 | C4a-1 | workflow: the build `run` gains ` --build-arg X=${{ github.head_ref }}` | W3 (and W4) |
| M22 | C4a-1 | workflow: delete `'scratch/cowork-image/**'` | W1 |
| M23 | C4a-1 | workflow: delete checkout's `with:` block | W4 |
| M24 | C4a-1 | `dependabot.yml`: delete the chromadb rule (and the now-empty `ignore:`) | `test_the_locked_chromadb_and_its_ignore_rule_agree` |
| M25 | C4a-1 | `dependabot.yml`: `"<=1.5.9"` -> `"<1.5.10"` | the same test |
| M26 | C4a-1 | `chromadb_ignore_problem`: `Version(locked) > Version(...)` -> `locked > CHROMADB_LAST_AFFECTED` (string compare) | `test_the_chromadb_checker[past-without-a-rule]`, `[stale-rule]` |
| M27 | C4a-1 | `_docker_smoke_skipped`: delete ` or environ.get("GITHUB_ACTIONS") == "true"` | `test_the_docker_smoke_runs_only_where_it_should[github-actions]` |
| M27a | C4a-1 | README: delete the `docker run --rm --network none -v ...` line | D1 |
| M28 | C4a-2 | `markdown==3.8.1` -> `markdown==3.8` | F1[markdown] |
| M29 | C4a-2 | `jinja2==3.1.6` -> `jinja2==3.1.5` | F1[jinja2] |
| M30 | C4a-2 | `requests==2.33.0` -> `requests==2.32.5` | F1[requests] |
| M31 | C4b | `Pillow==13.0.0` -> `Pillow==12.0.0` | F1[pillow] |
| M32 | C4c | `weasyprint==70.0` -> `weasyprint==68.1` | F1[weasyprint] |
| M33 | C4d | `lxml==6.1.0` -> `lxml==6.0.2` | F1[lxml] |
| M34 | C4c | Dockerfile: delete ` libharfbuzz-subset0` from P-15's line | H1 (host). Its image-level witness is R1-pin (section 7): the same tree without the package fails `weasyprint_pdf` 16/17; no run is made for the row. |
| R0x | C4a-1 | the image-level red witness (section 7) | the run's conclusion and lines |

C4a-1's campaign of record is done (M0 to M27a, all killed: section 19). The pin slices run in the order C4c (M32, M34), C4a-2 (M28-M30), C4b (M31), C4d (M33); each row keeps its id and its package.

Not rows: the bodies of the seventeen checks (they run only in the image; R0 shows sixteen checks pass on the old pins; R1 shows `weasyprint_pdf` passes on 70.0 with P-15, and R1-pin that it fails without it; R0x that a failure reaches the job's result, and the Diff Reviewer checks each asserts on a value, section 12 (e)); the slow test's body (it skips on the host); comments and tracker text; P-16, the register entry (text no test reads for content; the Diff Reviewer checks it, section 12 (j)).

## 9. Consumers: what reads the files C4 adds or changes

Searched at `94c11fc5` (section 16 has the hits):

| Searched | Readers found | Effect |
|---|---|---|
| `tests/*.py` for `\.github/workflows\|\.github" ?/ ?"workflows\|"workflows"\|cowork-base\|cowork_base\|docker/cowork\|"docker"` | `test_bf1008_c2_ci_workflows.py:32,55-58` (globs every `*.yml`); `test_bf1008_c2_ml_path.py:23` (ml-path.yml only); `test_bf1008_c3_pinned_installs.py:30,33` (docs.yml; the cohort's names `:43-46`, not versions; Dockerfile `==` rule `:237-238`); `test_ci_shards.py:31` (ci.yml only); `test_ad815d_cowork_base.py`; `test_bf1008_dependabot_config.py:32`; the census tests `test_bf943…:256-260`, `test_bf911…:1017`, `test_ad1344…:902-908` (every tracked `.github/` `*.yml`); `test_ad815a_task_sessions.py:135` (a literal image name) | C2's lock guard: no setup-uv, no `UV_` key, so `lock_problems` is `[]` (`:76-120`). C3's guard: names unchanged, versions not read, P-1 adds no `==` outside a comment. Census tests: the workflow names neither rule. Others: untouched. |
| Whole-tree walkers the first row's pattern does not match (added in review round 1): `tests/*.py` for `rglob` over `.github` or `tests` | `test_standing_orders_layout.py:161,260` (every file under `.github`, `scripts`, `src`, `tests`; retired profile names, `:154`); `test_ad1270f_shutdown_grace.py:902` (`fast_teardown`); `test_ad1270e2g_crew_models.py:718` (moved `probos` names, then imports); `test_bf1030_process_timing_marker.py:88-96` (`process_timing`); added c4r2 (C4c's review round 1): `test_ad1248_slice_c_one_shape.py:251` (every `tests/*.py`; copies of the crew-execution record's field literal) and `test_bf987_drain_prunes_finished_tasks.py:254-255` (every `*.py` under `src` and `tests`; loops awaiting an unpruned gather) | None: no C4a-1 file names a retired profile, `fast_teardown`, `process_timing` or a `probos` import (Grep over the five changed `.github` and `tests` files, no match); the C4c reviewer ran the last two on the changed test file, both pass. The first is in section 6's focused command. |
| `THIRD_PARTY_LICENSES.md` readers (added c4r2, for P-16): `tests/`, `scripts/`, `.github/` for `THIRD_PARTY_LICENSES` | `test_ad705a_offline_stt_config.py:47-65` (the first `whisper.cpp` and the first `OpenAI Whisper`, each with `MIT` in the next 500 characters); `test_bf1008_c3_pinned_installs.py:34,251-276` (`_section` by heading for the three model entries, one `- Disposition:` line each); scripts and `.github/copilot-instructions.md:114,126` name the file in prose only | None: P-16 sits after both Whisper entries (lines 172-188) and names neither, and its heading is none of the three model headings; it ends the Music host section where the Hearing heading ended it before. Both test files are in section 6's first command. |
| `scripts/` for `\.github\|"workflows"\|cowork-base\|cowork_base\|dependabot\|docker/` | `ci_shards.py:9` and `_ci_shard_pytest_plugin.py:1` (docstrings, ci.yml); `ml_path_check.py:4-5`; `run_test_gate.py:34` (untracked `.github/` blocks a gate); `select_tests.py:32` (a docstring) | None: every new file is committed before the gate; a new test file without a recorded duration is weighed by node count (`ci_shards.py:219,261`). |
| The preflight's phases (`run_test_gate.py:1192-1258`): `gen_config_reference.py`, `check_config_profiles.py`, `check_config_facade.py`, `gen_ad_ledger.py`, `check_seam_contracts.py`, `check_architecture_principles.py`, `check_store_registry.py`, `compileall src tests`, and `phantom-api-precheck.ps1` for staged prompts | Scan roots: `src/` (`check_seam_contracts.py:180` with `cwd=src_root`; `check_store_registry.py:178`; config scripts read `src/probos`); `check_architecture_principles.py` lists tracked `*.py` under `src/` and `tests/` (`:307`, `:1031-1036`); its test scan flags `read_text` tests as `source-text-tests`, a report-only category (`:168`); `gen_ad_ledger.py` reads `DECISIONS.md` and `PROGRESS.md` (`:260`, `:269`) | The smoke script is under `docker/`, outside every scan; the new test file is report-only material for the fitness check; the ledger must be regenerated after T1 (section 11); `compileall` compiles the new test file. This prompt, when staged, goes through `phantom-api-precheck.ps1`: the names it introduces (`read_pins`, `run`, `CHECKS`, `locked_version`, `chromadb_ignore_problem`, `_docker_smoke_skipped`) are introduced by its own blocks. |
| `.github/dependabot.yml` readers | `tests/test_bf1008_dependabot_config.py` only (`:23`); `ENTRY_KEYS` already allows `ignore` (`:41-43`), `IGNORE_KEYS` allows both keys (`:46`); `:290` refuses `ignore` on any entry but uv's | P-5. |
| `uv.lock` readers added | `locked_version` (P-5d) | `chromadb` resolves once (`uv.lock:543-544`, 1.5.8). |
| The Dockerfile's text (added c4r1, for P-15) | `test_ad815d_cowork_base.py:68-77` (the file exists; `useradd`, `probos`, `USER probos`); `test_bf1008_c3_pinned_installs.py:232-238` (the COPY and install lines, no `==` outside a comment); this file's S3 (the one `COPY requirements.txt` line), D1 (`smoke/cowork_smoke.py` named) and H1 | None but H1: P-15 adds one token without `==` inside the apt `RUN` and touches no COPY, user or comment line. |
| `docker/cowork-base/` at runtime | `container_sandbox.py:81` (image name only; the image is the operator's build) | None until an operator rebuilds. |

## 10. Gate, pull request, CI evidence and completion

**Batch 1** (after C4a-1, C4c, C4a-2, C4b and T1 are committed and every run is recorded):
1. Merge `origin/main`; regenerate and `--check` the ledger pair; preflight (section 6); then **one broad gate**: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1008-c4-b1 --receipt logs/gates/bf-1008-c4-b1.receipt.json`, workers per **Gate workers**. Accept only exit 0, a valid receipt, `failed_nodeids == []`, `tested_tree == git rev-parse HEAD^{tree}`.
2. **One pull request.** Title `#1905 C4 batch 1: cowork image CI build and smoke, cohort refresh (Refs #1905)`. The body lists the slices in their order (C4a-1, C4c, C4a-2, C4b, T1) and their runs (the #1905 comment); states R0's finding (the old pins cannot render a PDF: WeasyPrint 62.3 with pydyf 0.13.0, so WeasyPrint went first), R1-pin's (70.0 alone logs a HarfBuzz-Subset WARNING, so C4c adds `libharfbuzz-subset0` to the image's apt layer, R1b) and that the Chromium probe failed (F17 on #1905, not repaired here); says the PR's own `Cowork image` check must be green with the total line, says the alerts are expected to update only after the merge, and names #2047, #2048 and #2051 as superseded.
3. **Its CI:** every `ci.yml` check green; the `Cowork image` run on the pull request green, and its log's last smoke line `cowork-smoke: 17/17 checks passed` (read it with `gh run view --log`). `ml-path.yml` and `docs.yml` do not run (no path of theirs changes). Before merging: `scripts/nightly_status.py --check-merge`.
4. **After the merge:** the `Cowork image` push run on the merge commit: `success` and the total line (the head whose tree equals the merge tree, consult Q1); the alert reads (section 7). Then #2047, #2048, #2051: if still open, close each with a comment naming the batch pull request and the slice; if Dependabot closed it, post the same comment. The comment on #2051 also names the PDF repair (the old pins could not render a PDF; 70.0 passed `weasyprint_pdf` in R1) and that the bump alone was not enough: the image also needed `libharfbuzz-subset0` (R1-pin, R1b). #2049 is already closed (`gh pr view 2049`: `CLOSED`); if it has no comment citing `DECISIONS.md` D6 and #1994, post one. No #1905 tick yet: F16 waits for batch 2.

**Batch 2:** C4d, R4, T2 (P-13, P-14, ledger), gate `--label bf-1008-c4-b2`, pull request `#1905 C4 batch 2: lxml 6.1.0 in the cowork image (Refs #1905)`, the same CI and post-merge reads; #2050 retired the same way. Then **tick F16** on #1905 with a sub-bullet: both pull requests and merge commits, the evidence comments, the fixed-alert counts, W-A's outcome. F16 is complete only when every condition of the consult holds (pins at or above each first-patched version; a merge-tree run with the total line; GitHub reporting the alerts fixed; the WeasyPrint risk record; the four bot pull requests retired; the line-119 correction recorded). Then the orchestrator's closure step for #1905, which waits while F17 (the Chromium path, D4) is open on #1905.

**No vessel restart:** no ProbOS process uses the image until an operator rebuilds it.

## 11. Tracking

**P-10** (`PROGRESS.md`, T1; a new entry at the top)

SEARCH:
```
# ProbOS Progress

```
REPLACE:
```
# ProbOS Progress

**#1905 C4 batch 1 (<date>), BF-1008 residual finding F16 -- the cowork image is built and smoke-tested on CI, and its cohort moves to markdown 3.8.1, jinja2 3.1.6, requests 2.33.0, Pillow 13.0.0 and WeasyPrint 70.0, one major per slice.**
- **C4a.** `.github/workflows/cowork-image.yml` builds `docker/cowork-base` and runs `docker/cowork-base/smoke/cowork_smoke.py` inside it, offline and through the image's own entrypoint, with only the script's directory mounted read-only. It runs on a pull request to main, or a push to main or to one of the orchestrator's `scratch/cowork-image/**` evidence branches, that changes the image, the workflow or `tests/test_ad815d_cowork_base.py`, and by hand. A pass is the job's success and the line `cowork-smoke: 17/17 checks passed`. The seventeen checks cover pip's dependency check, every pin installed at its version, the imports, Pillow's PNG and JPEG round trip, documents with an image through python-docx, python-pptx, openpyxl, WeasyPrint and reportlab, a pandas DataFrame through Excel with the openpyxl and xlsxwriter engines, and lxml, bs4, jinja2, markdown, PyYAML, requests and httpx with no network; one probe records whether Playwright's Chromium launches, without counting. The slow test in `tests/test_ad815d_cowork_base.py` runs the same script where Docker is available and skips on GitHub Actions. The minor and patch group moves markdown 3.7 to 3.8.1, jinja2 3.1.4 to 3.1.6 and requests 2.32.3 to 2.33.0. The uv entry of `.github/dependabot.yml` ignores chromadb up to 1.5.9, whose alerts have no patched release; its guard fails once `uv.lock` leaves 1.5.9.
- **C4b.** Pillow 10.4.0 to 13.0.0.
- **C4c.** WeasyPrint 62.3 to 70.0. The control run on the old pins failed `weasyprint_pdf` (`AttributeError: 'super' object has no attribute 'transform'`). WeasyPrint 62.3 calls `Stream.transform` on pydyf's class, which pydyf removed in 0.12.0, and 62.3's unbounded `pydyf>=0.10.0` installed 0.13.0. WeasyPrint 70.0 alone failed the check by a new warning (`Using fontTools instead of HarfBuzz-Subset`), so the Dockerfile's WeasyPrint apt group gains `libharfbuzz-subset0`; with it, 70.0 passed all seventeen checks (R1). `tests/test_bf1008_c4_cowork_image.py` requires the package in the apt install.
- Evidence: a control run on the old pins (sixteen of seventeen: the WeasyPrint failure; the Chromium probe failed, F17 on #1905), a red witness, then a green run per pin slice, WeasyPrint first (its first run, without `libharfbuzz-subset0`, failed), on GitHub-hosted runners from scratch branches never merged (#1905 comment <id>). `tests/test_bf1008_c4_cowork_image.py` guards the workflow, the script's checks and the pin floors. lxml 6.1.0 is batch 2. Contract `prompts/bf-1008-c4-cowork-image-smoke-and-refresh.md`.

```

**P-11** (`DECISIONS.md`, T1; a new section first under the era heading, whose SEARCH quotes the file's own `—`)

SEARCH:
```
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### #1905 C4 batch 1 -- BF-1008 residual finding F16: the cowork image's CI build and smoke, the minor and patch group, Pillow 13.0.0 and WeasyPrint 70.0 (<date>, #1905)

- *Scope.* `.github/workflows/cowork-image.yml` and `docker/cowork-base/smoke/cowork_smoke.py` (new), `docker/cowork-base/requirements.txt` (five pin lines and its header), the Dockerfile (comments, and one apt package, `libharfbuzz-subset0`), the README's smoke section, `.github/dependabot.yml` (one ignore rule), `THIRD_PARTY_LICENSES.md` (one entry, `libharfbuzz-subset0`), `tests/test_bf1008_c4_cowork_image.py` (new), and tests in `tests/test_bf1008_dependabot_config.py` and `tests/test_ad815d_cowork_base.py`. Contract `prompts/bf-1008-c4-cowork-image-smoke-and-refresh.md`.
- *Why a workflow.* The refresh C3 deferred needs an image build, and the Captain's host has no Docker. A GitHub-hosted runner builds the image on every pull request to main that changes the image, the workflow or the image's test, so a later bump's pull request is built and smoke-tested with no hand step. The smoke runs inside the image as `DockerContainerSandbox` runs a TaskSession's command: `docker run --rm`, the image's entrypoint, the command appended, here with `--network none` and only the script's directory mounted read-only. The token is read-only and the workflow names no secret.
- *What passes.* The job's success and the line `cowork-smoke: 17/17 checks passed`; the count is fixed in the script's registry, the guard test and the workflow's last step together. Warnings are printed, not failures, except a WeasyPrint log record at WARNING or above.
- *One major per slice, evidence first.* A control run on the old pins came first, then a red witness that proved a failed check fails the job, then a green run per pin slice on the cohort as committed so far. Each scratch commit was the base tree with a slice's workflow and `docker/cowork-base/` (for the red witness, plus one planted line), and a run counted for a slice only when both matched (#1905 comment <id>). The control failed one check, so WeasyPrint went first; its first run, without `libharfbuzz-subset0`, failed (below).
- *What the control found.* The control run on the old pins failed `weasyprint_pdf` (`AttributeError: 'super' object has no attribute 'transform'`). WeasyPrint 62.3 calls `Stream.transform` on pydyf's class, which pydyf removed in 0.12.0, and 62.3's unbounded `pydyf>=0.10.0` installed 0.13.0; WeasyPrint 70.0 renders the PDF with pydyf 0.13.0. An image built from the old pins since 2025-12-02, when pydyf 0.12.0 was released, resolves it or a later release unless something else bounds it; an image built before that date is unaffected until it is rebuilt. The cause is an unlocked transitive release. The cohort's own packages are pinned; the packages pip adds to them (pydyf among them) are not. C3 moved the pins unchanged and C4 adds no lock. The workflow catches such drift only when it runs (for example on a pull request that changes the image, or by hand); it has no schedule. The slow test in `tests/test_ad815d_cowork_base.py` runs the same script where Docker is available, outside GitHub Actions.
- *HarfBuzz-Subset.* WeasyPrint 70.0 on its own failed the same check by a warning it logs while subsetting a font when the system library HarfBuzz-Subset (4.1.0 or later) is absent: it falls back to fontTools, which it says future versions will not support. The image installed no such library, so the Dockerfile's WeasyPrint apt group gains `libharfbuzz-subset0` (Debian trixie gave 10.2.0; the same apt layer already installed the shaping library `libharfbuzz0b` as a dependency of Pango), and 70.0 then passed all seventeen checks. The smoke's rule is unchanged: a WeasyPrint record at WARNING or above still fails it. A guard test requires the package inside the apt install. HarfBuzz is under the Old MIT licence; ProbOS does not ship the image. The package has its entry in `THIRD_PARTY_LICENSES.md`. The image's other components, such as its other apt packages and its pip cohort, have no entry for the image yet: F18 on #1905 (`python-docx` and `openpyxl` have entries for ProbOS's own use).
- *Correction to C3's F3 bullet.* "Neither the gate nor CI runs" the image's smoke was probably false for CI: the slow test skipped only where Docker was unavailable (no `docker` binary, or a failing `docker info`), and the shards run on ubuntu-latest with no marker filter, so it may have built the image there; the shards' records cannot show it. From C4 the shards skip it on GitHub Actions and `cowork-image.yml` is the image's CI lane.
- *chromadb ignore rule.* Its open alerts have no patched release and every range ends at 1.5.9, so the grouped pull request that proposed 1.5.9 (the third, #2049, closed unmerged) would have cleared nothing. The rule ignores only versions up to 1.5.9, so it cannot hide a fix, and the alerts stay open as the watch. The guard fails once `uv.lock` leaves 1.5.9.
- *WeasyPrint's advisory with no patched release (a risk record, not a dismissal).* GitHub's range for GHSA-jhhc-3hcp-qhm5 (CSS injection through presentational hints) ends below 70.0 (`<= 68.1`) and names no patched version, so the alert is expected to close with this merge. ProbOS's own code never imports WeasyPrint. A crew script in a TaskSession container reaches it only by passing `presentational_hints=True` with untrusted HTML. The effect is CSS injected into that script's own document, whose `url()` values can make WeasyPrint send requests over whatever network the session's egress policy gives the container (none, the bridge or the operator's allowlist network). Dismissing the alert is the Captain's decision.
- *Not claimed.* No alert counts as cleared until GitHub reports it after the merge. What pip adds to the pins resolves at build time and is not locked; each run's `pip freeze` is the record. Playwright's Chromium did not launch for the `probos` user in R0: it was installed by root and looked for under `/home/probos/.cache`. That is F17 on #1905, not repaired here. lxml is batch 2.
- *Reversal.* Revert the batch's commits: the workflow and the script disappear, the pins return, and the alerts reopen.

```
(W-A read variant W1 on 2026-12-04, so P-11 carries only the W1 sentence.)

**P-13** (`PROGRESS.md`, T2, batch 2; the same SEARCH as P-10)

REPLACE adds above batch 1's entry:
```
**#1905 C4 batch 2 (<date>), BF-1008 residual finding F16 -- lxml 6.1.0 in the cowork image.**
- **C4d.** lxml 5.3.0 to 6.1.0, a major alone, smoke-tested in the image on the cohort of batch 1 (#1905 comment <id>). F16 is complete. Contract `prompts/bf-1008-c4-cowork-image-smoke-and-refresh.md`.
```

**P-14** (`DECISIONS.md`, T2; the same SEARCH as P-11)

REPLACE adds above batch 1's section:
```
### #1905 C4 batch 2 -- BF-1008 residual finding F16: lxml 6.1.0 in the cowork image (<date>, #1905)

- *Scope.* One pin line of `docker/cowork-base/requirements.txt` and one row of `tests/test_bf1008_c4_cowork_image.py`. Contract `prompts/bf-1008-c4-cowork-image-smoke-and-refresh.md`.
- *Evidence.* The image built with lxml 6.1.0 on batch 1's cohort passed all seventeen checks, including the documents python-docx, python-pptx and bs4 build on lxml (#1905 comment <id>).
- *Reversal.* Revert the commit; the lxml alert reopens.
```

No `AD-` token appears in any tracker hunk, so the ledger gains no row. **The ledger pair** is regenerated after each tracker commit, never hand-edited: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; then `--check` (exit 0); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Only line references below the insertion points and the snapshot's `captured_at`, `head` and `subject_count` are expected to move. `docs/development/roadmap.md`: none.

## 12. Diff Reviewer: properties to verify

Run the Diff Reviewer on a GPT model (security-relevant: a new workflow, its triggers and token, a container run). C4a-1 is reviewed whole, after R0 and R0x, reading their real log (section 3); C4c, C4a-2 and C4b (in that order) and C4d are delta reviews (one pin line or three, the `FIRST_PATCHED` rows (C4c also the table, test F1 and the `Version` import), and the run record).

- **(a) Triggers.** Only `pull_request` (to `main`), `push` (to `main` and `scratch/cowork-image/**`), both with exactly the three paths, and `workflow_dispatch` with no inputs. No `pull_request_target`, `workflow_run`, `schedule`, `issue_comment` or `repository_dispatch`.
- **(b) Token and secrets.** Top-level `permissions: contents: read`, no job-level `permissions`; no `secrets.` reference; no `${{ }}` in any `run` (no branch name, title or path reaches a shell); the only action is `actions/checkout@v7`, with `persist-credentials: false`.
- **(c) What a scratch push can run.** Only this workflow (ci.yml, docs.yml and ml-path.yml push triggers name `main` only: section 17); pushing requires write access, which can already add any workflow; the run holds no secret and a read-only token. A fork's pull request runs with a read-only token and no secrets (GitHub's documented behaviour for `pull_request`), and builds only its own `docker/cowork-base`.
- **(d) The container.** The smoke and the freeze run with `--rm --pull never --network none`; the smoke mounts only `docker/cowork-base/smoke` and read-only (never the workspace root or `.git`); no `--privileged`, `--user`, `--entrypoint`, `-e` or `--cap-add`; the image's entrypoint runs and, with no `/workspace/requirements.txt` and no `PROBOS_PIP_EXTRAS`, installs nothing before `exec "$@"`.
- **(e) The smoke script.** Module level imports only the standard library; no check makes an outbound connection (requests and httpx only build requests to `example.invalid`; urllib3's import-time IPv6 probe, `urllib3/util/connection.py` `_has_ipv6`, creates a socket and binds it to `('::1', 0)`, which `--network none` allows and which is not a connection: an audit hook records `socket.__new__` and `socket.bind`, no `socket.connect`, review round 1); every check raises on a wrong value it read back (none passes vacuously); the total line is printed last, after the probe, and the exit status is 0 only when `passed == len(checks)`; a probe never changes the count or the exit; `pins_installed` reads the image's copy of the requirements, not the mount. **In light of R0 (C4a-1's review):**
  1. **`weasyprint_pdf` is not weakened.** It is unchanged by R0: no `except` for `AttributeError`, no skip, no special case for pydyf (section 4 forbids changing an assertion to make a run pass). It still asserts `len(document.pages) == 1`, the `%PDF-` header, and no `weasyprint` logger record at WARNING or above. The `_Records` handler is at `logging.WARNING` (smoke script line 94) and is attached to `logging.getLogger("weasyprint")` (line 219).
  2. **The FAIL path matches R0's evidence.** An exception prints `FAIL <name>: <Type>: <one line>`, counts as not passed, the total reads 16/17 and the exit status is 1; R0's own lines show all of this. The contract agrees: sections 7 and 14 no longer say R0 "passes 17/17", and R0x expects 15/17.
  3. **The three WARN lines are not failures (D3).** They are `RequestsDependencyWarning` (requests 2.32.3) and DeprecationWarnings from reportlab 4.2.5 and lxml 5.3.0 (through bs4). They do not change the count and are recorded verbatim in the evidence comment. A WARN that appears or disappears after a bump is recorded, not ruled on.
  4. **The PROBE line is one line.** `_one_line` joins with ` | `, which R0 shows. It prints before the total, which stays the last line.
  5. **R0/R0x re-run rule.** Any repair from the review that touches `docker/cowork-base/` or the workflow re-runs R0 and R0x against the amended expectations (16/17 and 15/17).
  6. **In light of R1-pin (C4c's delta review, c4r1).** `weasyprint_pdf` and the smoke script are unchanged by C4c (no record filter, no logger-level change, no message match). P-15 adds exactly the token `libharfbuzz-subset0` to the one line after `# WeasyPrint / cairo / fontconfig`, inside the apt `RUN`, and nothing else in the Dockerfile; the commit's `docker/cowork-base` tree is either `ad34b12c` (R1b is R1 of record, with the two `rev-parse` outputs shown) or R1 was run on it and passed 17/17. H1 fails when the token is deleted (M34), moved to a comment line, or moved outside the apt `RUN`.
- **(f) Dependabot.** Exactly one new rule, `{dependency-name: "chromadb", versions: ["<=1.5.9"]}`, on the uv entry only; groups, limits and schedules unchanged; the guard fails when the lock passes 1.5.9 and when the rule is missing while the lock is inside the range.
- **(g) The slow test.** Its skip predicate keeps the old cases (no Docker skips; `COWORK_SMOKE=1` forces) and adds GitHub Actions; its run matches the workflow's (network none, read-only mount, entrypoint not overridden).
- **(h) Pins.** Each slice changes only its lines, equal to its bot pull request's diff; the Dockerfile still pins no version outside a comment; `FIRST_PATCHED` values equal section 1's first-patched versions.
- **(i) Scope and text.** Nothing under `src/`; no change to `ci.yml`, `docs.yml`, `ml-path.yml`, `cowork-entrypoint.sh`, the Dockerfile's instructions (except P-15's one package in C4c), `THIRD_PARTY_LICENSES.md` (except P-16 in C4c), `uv.lock`, `pyproject.toml`, or the C2 and C3 guard tests; no release word in commit or PR text; no `AD-` token in the tracker hunks.
- **(j) The register entry (C4c, P-16, c4r2).** The file's diff is P-16's REPLACE and nothing else: one new `##` entry between the Music host and Hearing worker entries, no line of the policy text or of another entry changed, the file still without a final newline. The entry carries the fields the register's procedure asks for (project URL, authors, licence, use, installation; lines 51-60), its licence statement matches what it cites (`COPYING` at tag `10.2.0`; Debian's `debian/copyright` for 10.2.0-1+deb13u1), its version matches R1b's apt log, it claims no ProbOS code loads the library, and it names the unregistered rest of the image as #1905 F18 rather than as exempt.

## 13. What this does NOT change

ProbOS's runtime (`src/`), the sandbox (`container_sandbox.py`), the Dockerfile's layers (except one package, `libharfbuzz-subset0`, in the existing apt layer: P-15, C4c), its base image, its user and its Chromium install, the entrypoint, the cohort's other ten pins, the CI suite's workflows and their guards, the uv lock and its other Dependabot entries, the vessel's environment. The Chromium path defect (D4), confirmed by R0, is recorded as F17 on #1905, not repaired here. The register entries for the image's other components (its 23 other apt packages and its pip cohort, none of them added by C4) are F18 on #1905, not written here; P-16 registers only the package C4 adds. No alert is dismissed.

## 14. Acceptance criteria

1. Every block matches exactly once at the real base (the orchestrator's oracle); every new `.py` and `.yml` parses.
2. The focused commands pass with the counts in section 6 and the mutation rows killed as section 8 says.
3. R0 records 16/17 with exactly the named FAIL line and a failed PROBE; R0x fails 15/17 as recorded; R1-pin is recorded red 16/17 by the HarfBuzz-Subset record and R1b green 17/17; R1 (C4c with P-15: R1b by tree equality, or its own run), R2 (C4a-2), R3 (C4b) and R4 (C4d) pass 17/17, each with its tree equality recorded.
4. The gate of each batch is green with a valid receipt; the pull request's `Cowork image` run and the merge commit's push run pass with the total line.
5. GitHub reports the slices' alerts fixed after the merges (section 7), or the delay is recorded and brought to the Architect.
6. `THIRD_PARTY_LICENSES.md` carries P-16 (C4c). The trackers carry P-10 and P-11 (batch 1, variant W1) and P-13 and P-14 (batch 2), and the ledger pair regenerates with `--check` exit 0.
7. #2047, #2048, #2050 and #2051 are retired with comments naming the slice pull requests; F16 is ticked after batch 2.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. License posture

No component is added to ProbOS. The six packages are already in the cowork image's cohort, which ProbOS does not ship: the operator builds the image. The new versions' declared licences, read on PyPI on 2026-12-04: Pillow 13.0.0 `license_expression` `MIT-CMU` (permissive; `requires_python >=3.11`, the image runs 3.12; not yanked); WeasyPrint 70.0 classifier `License :: OSI Approved :: BSD License` (not yanked); lxml 6.1.0 `license` `BSD-3-Clause` (not yanked). markdown 3.8.1, jinja2 3.1.6 and requests 2.33.0 were not re-read: minor or patch releases of BSD-3-Clause, BSD-3-Clause and Apache-2.0 packages. All are in the permissive class (`THIRD_PARTY_LICENSES.md:69`). They are version changes of packages already in the image, not new components, so the register's procedure for adding a component (`THIRD_PARTY_LICENSES.md:51-60`) does not apply to them; the cohort has no entries today (only `python-docx` and `openpyxl` have entries, for ProbOS's own use), a gap that predates C4 and is F18 on #1905 (c4r2). WeasyPrint 70.0 requires `tinyhtml5>=2.0.0b1`, a pre-release specifier, so pip may install a beta; the run's `pip freeze` records which (R1-pin and R1b: `tinyhtml5==2.1.0`, a final release). **P-15 (c4r1)** adds one Debian system package to the operator-built image, `libharfbuzz-subset0` (R1b: 10.2.0-1+deb13u1); HarfBuzz is under the "Old MIT" licence (`COPYING` at tag `10.2.0`; Debian's `debian/copyright` for 10.2.0-1+deb13u1: `Files: *` MIT, two source files Unicode and ISC, its GPL and LGPL stanzas only build scripts and test fonts; read 2026-12-04), permissive; it is a shared library loaded by WeasyPrint at run time inside the image, never imported, vendored or bundled by ProbOS. It is a new component, so **P-16 registers it** (`THIRD_PARTY_LICENSES.md:51-60`, steps 1, 2 and 4; step 3 holds, nothing is bundled). (c4r1 said no entry was needed, "as for the image's other apt packages"; review round 1 of C4c found that the written procedure has no such exemption, and c4r2 agreed: an omission elsewhere is a gap, not a rule.)

## 16. Verified Against Codebase (2026-12-04, at `94c11fc5`)

```
git rev-parse HEAD
  94c11fc540538f7ee6a39c725f42d9dd2ee9fe74
git ls-files --eol docker/cowork-base .github/dependabot.yml .github/workflows tests/test_bf1008_dependabot_config.py tests/test_ad815d_cowork_base.py PROGRESS.md DECISIONS.md
  i/lf w/crlf for all twelve files
Glob docker/cowork-base/**
  Dockerfile, README.md, cowork-entrypoint.sh, requirements.txt  (no .dockerignore, no smoke/)
Glob .github/workflows/*
  ci.yml, docs.yml, ml-path.yml
docker/cowork-base/Dockerfile
  5-6: the two comment lines P-1 replaces; 45: COPY requirements.txt /opt/probos-cowork/requirements.txt;
  50: RUN python -m playwright install chromium; 52: USER probos; 60: ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/cowork-entrypoint"]
docker/cowork-base/cowork-entrypoint.sh
  34-44: installs /workspace/requirements.txt or /workspace/scratch/requirements.txt if present; 47-53: PROBOS_PIP_EXTRAS; 65: exec "$@"
docker/cowork-base/requirements.txt
  3: the header P-3 replaces; 10: weasyprint==62.3; 13: Pillow==10.4.0; 17: markdown==3.7; 19: lxml==5.3.0; 21: jinja2==3.1.4; 24: requests==2.32.3 (16 pins)
docker/cowork-base/README.md
  30-39: the Smoke test section P-2 replaces
tests/test_ad815d_cowork_base.py
  3-5: docstring (P-6a); 10-13: imports (P-6b); 22-37: _docker_available and _NEED_DOCKER (P-6c); 72-95: the slow test (P-6d, P-6e)
tests/test_bf1008_dependabot_config.py
  5-7: docstring (P-5a); 19-24: imports and paths (P-5b); 41-46: ENTRY_KEYS has "ignore", IGNORE_KEYS; 49: _UPPER_BOUND (P-5c);
  143-155: aiohttp_ignore_problem; 158: def project_requirements (P-5d); 286-287 (P-5e); 290: no ignore outside uv; 322-324: last test (P-5f)
.github/dependabot.yml
  14-23: the uv entry and its group (P-4 anchors on 20-25); no ignore key today
uv.lock
  543-544: name = "chromadb" / version = "1.5.8"
tests/test_bf1008_c2_ci_workflows.py
  32: WORKFLOWS_DIR; 55-58: load_workflows globs *.yml and *.yaml; 76-120: lock_problems
tests/test_bf1008_c3_pinned_installs.py
  40-46: COWORK_COPY, COWORK_INSTALL, COWORK_NAMES (names only); 200: workflow.get("on", workflow.get(True)); 232-245: the cowork tests
tests/test_bf1008_c2_ml_path.py
  46: workflow[True] if True in workflow else workflow["on"]
.github/workflows/ci.yml
  4-7: push and pull_request to main only; 24: runs-on ubuntu-latest; 50: actions/checkout@v7; 89: pytest tests/ -n auto --maxfail=10 -q (no -m)
.github/workflows/docs.yml
  4-5: push to main only; 18: actions/checkout@v7
.github/workflows/ml-path.yml
  11, 18: branches [main]; 24: schedule; 26: workflow_dispatch; 28-29: permissions contents: read
pyproject.toml
  190: timeout = 180; 199: the slow marker (declared only)
src/probos/security/container_sandbox.py
  80: egress_policy default "bridge"; 81: image "probos/cowork-base:latest"; 226-249: _build_args (docker run --rm, network, -v, limits, -e, image, command)
scripts/run_test_gate.py
  33-41: _BLOCKING_UNTRACKED_PREFIXES has ".github/"; 1192-1258: _preflight_specs (nine phases plus phantom-api for staged prompts)
scripts/check_architecture_principles.py
  168: REPORT_ONLY_CATEGORIES ("private-access", "source-text-tests"); 249: SOURCE_TEXT_MARKERS; 307: git ls-files -- *.py (cwd = the root given); 1031-1036
scripts/check_seam_contracts.py
  180: git ls-files -- *.py with cwd=src_root
scripts/ci_shards.py
  219, 261: an unknown file weighs its node count
tests/fixtures/file_durations.json
  795: "tests/test_ad815d_cowork_base.py": 0.0
tests/test_bf943_captain_document_write_refusal.py:254-260; tests/test_bf911_protected_config_write_refusal.py:1017; tests/test_ad1344_constitution_write_refusal.py:793, 902-908
  the three channel censuses (suffixes include .yml)
DECISIONS.md
  11: "## Era V — Civilization (Phases 31-36)"; 119: C3's F3 bullet; 323-327: batch B, Pillow 13.0.0 (uv accepted it with reportlab and python-pptx in the core lock); 371-374: D6, chromadb
PROGRESS.md
  1: "# ProbOS Progress"
gh pr view 2047/2048/2050/2051 (titles, files); gh pr list --author app/dependabot --state open
  #2047 cowork-security group (3 updates), #2048 pillow 13.0.0, #2050 lxml 6.1.0, #2051 weasyprint 70.0; each file list: docker/cowork-base/requirements.txt
gh pr view 2049 --json title,state,files
  "Bump chromadb from 1.5.8 to 1.5.9 in the uv-security group across 1 directory", CLOSED, uv.lock
gh pr view 2048 --json statusCheckRollup
  every check SUCCESS (an early signal only: whether the slow test ran there is unknown)
```

**Added for c4r1 (2026-12-04, at C4c `530e1f8a`):**
```
docker/cowork-base/Dockerfile (Read)
  23: RUN apt-get update && apt-get install -y --no-install-recommends \     (APT_INSTALL, stripped)
  29: # WeasyPrint / cairo / fontconfig
  30: libpangocairo-1.0-0 libpangoft2-1.0-0 fonts-liberation \               (P-15's SEARCH, lines 29-31)
  31: # build/runtime convenience
  33: && rm -rf /var/lib/apt/lists/*                                           (APT_END, stripped)
git rev-parse 90dbf89d:docker/cowork-base 530e1f8a:docker/cowork-base be0272bb:docker/cowork-base
  ad34b12cadfba48fc4172f0c500ca7649ce5da34 / e63553948453c0e60e92b5bc6a0e68c8798d6e00 / e63553948453c0e60e92b5bc6a0e68c8798d6e00
git rev-parse 90dbf89d:docker/cowork-base/Dockerfile 90dbf89d:.github/workflows/cowork-image.yml 530e1f8a:.github/workflows/cowork-image.yml
  3af24341e5f9fba0d107555e0f339083e395218e / 35ef7f3d2f07a9ba53d8bb23317806b07605e893 / 35ef7f3d2f07a9ba53d8bb23317806b07605e893
git diff 530e1f8a 90dbf89d -- docker/cowork-base/Dockerfile
  one line: -libpangocairo-1.0-0 libpangoft2-1.0-0 fonts-liberation \  +libpangocairo-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-liberation \
tests/test_bf1008_c4_cowork_image.py (at 530e1f8a)
  41: from packaging.version import Version; 61: FIRST_PATCHED = {"weasyprint": "70.0"}; 275-276: F1; 371: D1 (last test)
tests/test_ad815d_cowork_base.py:68-77; tests/test_bf1008_c3_pinned_installs.py:232-238
  the Dockerfile's other text readers (section 9); none reads the apt line
Grep "P-15|M34|\bH1\b|R1b" in this contract before the amendment
  no match (the ids are free)

c4r2 (2026-12-04, at e11da776, for P-16)
THIRD_PARTY_LICENSES.md (Read; git ls-files --eol: i/lf w/crlf; tail -c 1 | wc -l: 0, no final newline)
  4-6: "referenced or optionally used at runtime. None of them is shipped as a bundled binary"
  51-60: "When adding a new third-party component: 1. Classify ... 2. Add an entry above ... 4. Surface the disposition"
  69: Permissive (MIT, Apache-2.0, BSD, CC0, ISC) | As a normal dependency.
  101, 108: python-docx, openpyxl entries (AD-720a-1, src/probos/cognitive/text_extractor.py)
  212-214: "- Plug-ins: the Captain's plug-ins are his, ..." / blank / "## Hearing worker: ..." (P-16's SEARCH; Grep: one match)
  172-188: the whisper.cpp and OpenAI Whisper entries (before P-16's place)
.github/copilot-instructions.md:114  "The full policy and the per-component register are in `THIRD_PARTY_LICENSES.md`"
docker/cowork-base/Dockerfile:12  FROM python:3.12-slim;  :25-32 the apt list, 24 packages with P-15 (17 + 4 + 3)
tests/test_ad705a_offline_stt_config.py:47-65; tests/test_bf1008_c3_pinned_installs.py:34,251-276   (the register's test readers)
tests/test_ad1248_slice_c_one_shape.py:251  for path in sorted(TESTS.rglob("*.py")):
tests/test_bf987_drain_prunes_finished_tasks.py:254-255  for top in ("src", "tests"): ... rglob("*.py")
https://raw.githubusercontent.com/harfbuzz/harfbuzz/10.2.0/COPYING  (WebFetch)
  L1: HarfBuzz is licensed under the so-called "Old MIT" license.  Details follow.
https://sources.debian.org/data/main/h/harfbuzz/10.2.0-1+deb13u1/debian/copyright  (WebFetch)
  Files: * MIT; src/hb-unicode-emoji-table.hh Unicode; src/hb-ucd.cc ISC; GPL/LGPL stanzas: autotools scripts, m4/, gtk-doc, two test fonts
gh issue view 1905 (body) | grep "F1[6-9]|F2[0-9]"
  F16 and F17 only (F18 is free)
```

## 17. Absence Verified (2026-12-04, at `94c11fc5`)

```
CLAIM: ProbOS's own code never imports WeasyPrint
RUN:   Grep -i "weasyprint|presentational_hints" in src/
FOUND: no matches (repository-wide outside prompts/: the cowork files and two tests only)
HOLDS: yes

CLAIM: no workflow but cowork-image.yml can start from a scratch/cowork-image/** push
RUN:   read the triggers of every file in .github/workflows/ (Glob: ci.yml, docs.yml, ml-path.yml)
FOUND: ci.yml:4-7 push/pull_request [main]; docs.yml:4-5 push [main]; ml-path.yml:11,18 [main], plus schedule and workflow_dispatch
HOLDS: yes

CLAIM: no workflow builds docker/cowork-base today, and nothing else names the smoke script or the new workflow
RUN:   Grep "test_cowork_base_imports_all_pinned_libs|cowork_smoke|cowork-image" repository-wide, prompts/ excluded
FOUND: tests/test_ad815d_cowork_base.py:74 only
HOLDS: yes (no other reader of the slow test's old name; no durations entry by node)

CLAIM: the cohort file has no other reader that pins versions
RUN:   Grep for cowork-base|cowork_base|docker/cowork in tests/ and scripts/
FOUND: test_ad815d (names), test_bf1008_c3_pinned_installs (names and the Dockerfile's == rule), test_bf1008_dependabot_config (the path), test_ad815a (an image literal)
HOLDS: yes

CLAIM: no preflight checker scans docker/
RUN:   Grep rglob|glob|ls-files|"src"|"tests"|"docker" in scripts/check_*.py, gen_ad_ledger.py, gen_config_reference.py, gen_file_durations.py
FOUND: roots are src/ and tests/ (and the trackers for the ledger); no "docker"
HOLDS: yes

CLAIM (c4r2, at e11da776): the register has no entry for HarfBuzz or the cowork image
RUN:   Grep -i "harfbuzz|cowork" THIRD_PARTY_LICENSES.md
FOUND: 0 matches
HOLDS: yes
```

## 18. Prior Art and Blind Spots

**Internal.** C3's row F12-R1 (scratch branch on a hosted runner, record in a #1905 comment) is the evidence shape, adopted; C2's `ml-path.yml` and its guard are the workflow-and-test precedent (parsed YAML, `on` read as `True`), adopted; BF-1008 batch B's D3 (`DECISIONS.md:328-333`) lists Pillow 13's removals, none of which the cohort's call sites in the smoke use, and its uv resolution accepted reportlab and python-pptx with Pillow 13 in the core lock (other versions than the cohort's: a hint, not evidence); D6 (`:371-374`) is the risk-record form, adopted for WeasyPrint. `docs/research/reference-projects.md` (date used: 2026-12-04) lists no project on container-image testing or Dependabot; its gh-aw row (2026-10-30) concerns agentic workflows and was not reopened.

**External** (two searches, three fetches):
- GitHub's guidance on script injection and `pull_request` from forks (docs.github.com, "Script injections" and "Secure use reference"; read through search results 2026-12-04): untrusted values belong in environment variables, not inline `${{ }}`; fork pull requests get a read-only token and no secrets; `pull_request_target` must not build untrusted code. **Adopted** as W2, W3 and the trigger set.
- GitHub's workflow syntax, "Git diff comparisons" (read 2026-12-04): a push that creates a branch is diffed against the parent of the deepest pushed commit's ancestor, so a scratch commit on main that changes the workflow or `docker/cowork-base/` meets the path filter. **Adopted** (one trigger with branches and paths, no special case).
- GitLab advisory records for WeasyPrint (advisories.gitlab.com, read 2026-12-04): GHSA-jhhc-3hcp-qhm5 "all versions up to 68.1.0", "no solution available yet"; GHSA-983w-rhvv-gwmv fixed in 68.0.0; the 70.0 release notes name CVE-2026-55073 and GHSA-r543-q48m-4c9j (EPS images through Ghostscript; the image installs no Ghostscript: `Dockerfile:23-33`). **Adapted** into D10's W-A step, which the consult did not have.
- PyPI JSON for Pillow 13.0.0, WeasyPrint 70.0, lxml 6.1.0: section 15.
- `container-structure-test` (GoogleContainerTools; not re-read in this call): **rejected**, see section 2.

**Blind spots named here:**
1. **The shard's 180 s per-test limit** (`pyproject.toml:190`) under a test that allows 900 s for a build: the slow test could only ever pass on CI with a fast build. D5 moves the image's CI lane to the workflow.
2. **Chromium installed for root only** (`Dockerfile:50`, `:52`): D4's probe. Confirmed by R0 (2026-12-04): the `probos` user looks under `/home/probos/.cache` and finds no executable. F17 on #1905.
3. **The base image floats** (`FROM python:3.12-slim`): its Debian release may have moved since the cohort was chosen, and package renames there (for example time64 library names) can break the apt layer independent of any pin. R0 detects it; it is a hard stop, not a C4 change.
4. **Transitive packages float**: the control is the same pins, not the same image the Captain may once have built. Each run's `pip freeze --all` is the record. R0 found exactly this: pydyf 0.13.0 breaks WeasyPrint 62.3 (section 7).
5. **The WeasyPrint advisory's range may end below 70.0** (GitLab), so the "watch" the consult planned may close with the merge: W-A decides the record's wording. W-A read `<= 68.1`: W1.
6. **The bot pull requests' green checks are early signals only**: whether their shards ran the slow test is unknowable from `-q` logs.
7. **Dependabot may close its own pull requests** once main's pins pass theirs; section 10 handles either state.
8. **The path filter runs the workflow on a push to main only when its paths change**: a later change to the base image upstream is not seen until the next change here (no schedule, by choice: a weekly build would re-check a settled question at runner cost; considered, deferred).
9. **A major WeasyPrint release can need a system library the image lacks** (found by R1-pin, c4r1). 70.0 dlopens `libharfbuzz-subset.so.0` optionally and only warns without it; the smoke's strict WARNING rule (D3) is what turned that into a red run. P-15 adds the package; H1 keeps it. The package name joins blind spot 3's exposure: a Debian rename under the floating base breaks the apt layer, which every run would show as a build failure. External: WeasyPrint's own warning names the requirement (HarfBuzz-Subset >= 4.1.0); a third-party install guide for WeasyPrint on Debian 12 and 13 and Ubuntu 24.04 also installs `libharfbuzz-subset0` (computingforgeeks.com, "install weasyprint html to pdf", read through search results 2026-12-04). **Adopted.** `uharfbuzz` (a pip package) was considered and **rejected**: 70.0 loads the system library through its FFI, not a Python binding.

## 19. Review history (append-only)

### 2026-12-04: amendment c4amend1 (R0 red; consult c4r0)

- **What R0 and R0x showed.** R0 (run 47352482502, scratch commit `8dafe245`, `docker/cowork-base` and workflow blobs equal to C4a-1's `bd42eb90`) built the image and failed one check: `weasyprint_pdf`, `AttributeError: 'super' object has no attribute 'transform'` (WeasyPrint 62.3 with pydyf 0.13.0, which removed `Stream.transform` in 0.12.0); 16/17; three WARN lines; the Chromium PROBE failed (`/home/probos/.cache/...` has no executable). The contract had expected R0 to pass 17/17, a premise that was false: the old pins cannot render a PDF. R0x (run 47352675576, scratch commit `0b3c8a7f`) failed 15/17 at the smoke step, the last step skipped: the red path reaches the job's result. The checks behaved as designed; C4a-1's code is unchanged.
- **The ruling (c4r0).** Design holds. Q1, option A reordered: C4c (WeasyPrint 70.0) becomes the first pin slice, then C4a-2, then C4b; R1 = C4c, R2 = C4a-2, R3 = C4b, R4 = C4d, each 17/17; R1 red is a hard stop and C4c does not leave the batch. R0 is recorded red by one named defect; R0x needs no re-run unless a review repair touches `docker/cowork-base/` or the workflow (then both, at 16/17 and 15/17). Option B (judging R0 to R2 at 16/17) and a `pydyf==0.11.0` pin were rejected (section 2). Q2: the WeasyPrint finding is part of F16 and recorded in the evidence comment, P-10's C4c bullet and P-11's *What the control found*; no new issue. Q4: batch composition stands. Q5: the C4a-1 reviewer's items in section 12 (e).
- **Q3 changed by the discovery budget.** c4r0 ruled a new BF issue for the Chromium fault, with a fallback to a checklist item on the wave's follow-up issue if the budget was spent. It is spent (since 2026-11-30: seven issues closed, at least nine BF issues opened; the Captain's direction of 2026-11-30 is to bring the open count down). The follow-up issue for BF-1008 is #1905 itself, so the finding is **F17 on #1905**. Its repair (an `ENV PLAYWRIGHT_BROWSERS_PATH` layer and the probe becoming check 18) is not drafted here.
- **C4a-1's mutation campaign of record.** 29 rows, M0 to M27a, all killed; M7 was also killed by S10 and W6, M10 also by S4, S6[duplicate] and S7; no survivor. The orchestrator re-ran M1, M5, M9, M18 and M25 in place: all killed.
- **A0 and W-A** read at 14:12Z: 65 alerts (457 to 521); alert 470 (GHSA-jhhc-3hcp-qhm5, CVE-2026-49452, medium) has GitHub range `<= 68.1`, first patched null: W1.
- **What the amendment changed.** Header status and test counts; D4, D7, D9, D10 and the rejected designs (section 2); section 3 (order, run numbers, the order used for C4a-1, the re-run rule); section 5.3 (`FIRST_PATCHED` introduced by C4c, F1's row, counts 25, 26, 29, 30, 31); section 5.4 (one `###` heading per slice; P-8, P-9, P-12 as SEARCH/REPLACE pairs; P-9 moved first); section 6 counts; section 7 (run table, R0, R0x, A0 and W-A records, alerts per slice); section 8 (campaign done, the "Not rows" sentence); section 10 (order, PR body, #2051 comment, #1905's closure waits on F17); P-10 and P-11 (W1, *What the control found*, the Chromium sentence, five pin lines); section 12 (review order, (e) items); sections 13, 14 and 18 (statements made false by R0). The C4a-1 blocks (N-1 to N-3, P-1 to P-6) are unchanged.

### 2026-12-04: review round 1 of C4a-1 (c4amend2)

- **Reviewed.** C4a-1 whole (candidate `bd42eb90` plus amendment c4amend1), GPT-6.1 Sol. Two P3 findings, no code defect. Size findings: 0.
- **F-1 (contract wording).** Section 12 (e) said no check opens a socket. A fresh-process audit hook around `import requests`, `requests.Request(...).prepare()` and `httpx.Request(...)` (urllib3 2.8.0, requests 2.33.1, httpx 0.28.1) records `socket.__new__` and `socket.bind` to `('::1', 0)` from urllib3's import-time `_has_ipv6` probe, and no `socket.connect`. Repair: (e) now states the meant property, no outbound connection, and names the probe. The smoke script's docstring is unchanged.
- **F-2 (commit message).** The c4amend1 commit message said R0x "failed 15 of 17"; R0x passed 15 of 17 and failed two. The orchestrator re-creates that unpushed commit with the corrected wording; the c4amend1 entry above reads "failed 15/17 at the smoke step", meaning the run failed with 15 of 17 checks passed; it is left as written (append-only).
- **Mutation evidence.** The reviewer applied M2, M7, M10, M14, M17, M21 and M26 in memory only; each was killed by a test its row names.
- **Unlisted reader.** `tests/test_standing_orders_layout.py` (`_scan_for_retired_references`, `:249-276`) walks `.github` and `tests` and reads the changed files; its test passed. Added to section 6's first command and to section 9 with three other `tests/` walkers that match nothing in C4a-1.

### 2026-12-04: R1 red at C4c (c4r1)

- **What R1 showed.** The first C4c commit (`530e1f8a`, P-9 and F1; 402 passed and 1 skipped, 3 passed with `-k channels`; M32 killed by `F1[weasyprint]`) ran as R1-pin (run 47368083180): 16/17, one FAIL, `weasyprint_pdf: AssertionError: weasyprint logged: Using fontTools instead of HarfBuzz-Subset ...`, plus an import-time DeprecationWarning asking for HarfBuzz-Subset. R0's `AttributeError` is gone: 70.0 renders the PDF. The cause is in the 70.0 wheel (section 7): without the system library `libharfbuzz-subset.so.0` (>= 4.1.0), WeasyPrint subsets fonts with fontTools and logs a WARNING it says future versions will turn into an unsupported path. The image installed no such library. The orchestrator's evidence run R1b (run 47368728681) added only `libharfbuzz-subset0` to the WeasyPrint apt group: 17/17, last step passed, freeze byte-identical to R1-pin's.
- **The ruling (c4r1).** Design holds: D3's strict WARNING rule caught a real configuration gap, which is its job; one apt token turned it green and changed no other line of the run. **Option A**: C4c carries P-15 (`libharfbuzz-subset0`, byte-for-byte R1b's line, no comment added) and a host guard H1 (row M34). Rejected: B (tolerating the record) changes an assertion to make a run pass and keeps the image on a path WeasyPrint is retiring; C (a library-only slice first) cannot be green alone and gains only a smaller diff; a different WeasyPrint release (alerts 483 and 484 need 70.0). D4's fixed-layer rule gains this one exception: it lands in the first pin slice, so R1 to R4 share one set of layers.
- **R1 of record by tree equality.** R1b's `docker/cowork-base` tree is `ad34b12c` and its workflow blob `35ef7f3d`. If the re-created C4c commit has those two ids, R1b is R1 of record and no further run is made; otherwise R1 runs. The same rule as every run here: the build reads exactly the context tree.
- **Commit structure.** (1) This amendment, its own commit, on `21922f18` (the parent of `530e1f8a`). (2) C4c re-created on that commit as one commit: P-9, P-15, the test-file additions (F1 and H1), 27 tests. `530e1f8a` is discarded (unpushed). Then the tree check, M32 and M34, the delta review.
- **What the amendment changed.** Header (provenance, status, C4c row, counts); D4; the rejected designs; section 3 (C4c, C4a-2, C4b, C4d rows); section 4 (the Dockerfile rule); 5.3 (docstring, constants, H1, counts); 5.4 intro and 5.4.2 (heading and P-15); section 6 counts; section 7 (R0 row, R1 row, the R1-pin and R1b records, the evidence comment); section 8 (M34; the "Not rows" sentence); section 9 (the Dockerfile's text readers); section 10 (PR body, #2051 comment); P-10's C4c bullet; P-11's *Scope* and a new *HarfBuzz-Subset* bullet; section 12 (e)6 and (i); sections 13, 14, 15, 16 (c4r1 block), 18 (item 9). Counts move to C4c 27, C4a-2 30, C4b 31, C4d 32. Nothing else in C4a-1's blocks changes.
- **Captain.** Not needed: one Debian package under a permissive licence in an image the operator builds, no secret, no spend, no control weakened, reversible by Git.

### 2026-12-04: review round 1 of C4c (c4r2)

- **Reviewed.** C4c's delta `3f64a03d..e11da776`, GPT-6.1 Sol, 16:04Z. Two P3 findings, no runtime blocker. Size findings: 0. The reviewer recorded: the pin and P-15 are one line each, P-15 byte for byte this contract's; the commit's `docker/cowork-base` tree is `ad34b12c` and its workflow blob `35ef7f3d` (R1b is R1 of record); R1b's log, 17 PASS and no FAIL; apt went from 94 to 95 packages, the one added being `libharfbuzz-subset0`; identical freezes; M32 and M34 killed; F1 and H1 behave.
- **F-1 (the register).** Section 15 (c4r1) said P-15's package needed no register entry, "as for the image's other apt packages". The register's procedure (`THIRD_PARTY_LICENSES.md:51-60`) asks for an entry for each new third-party component, and `.github/copilot-instructions.md:114` calls the file the per-component register; it states no exemption for a permissive or operator-installed component. The precedent cited, 37 image components without entries (AD-815d), is a gap in following that procedure, not a rule; the register's own entries for operator-installed environments (Kokoro, the Music host, the Hearing worker's 27 packages) go the other way. **Ruling: (a).** C4c gains P-16, an entry for `libharfbuzz-subset0` (section 5.4.2), checked by section 12 (j); section 15 is corrected. Rejected (b), no entry with a stated reason: any reason would be an exemption the written policy does not contain, and the policy's reading is the Captain's (its heading, "License policy (Captain, 2026-10-25)"), so (b) would need him to rule for a gain of one short entry. The pre-existing gap (the image's 23 other apt packages and its pip cohort) is **F18 on #1905**: a documentation gap found in review, without an exploit, so a checklist item of the wave's follow-up issue, not a new issue; it is not repaired in C4 (scope) and is best written with F17, which edits the same Dockerfile.
- **F-2 (the commit message).** The C4c commit message said 70.0 was the first patched version of three of the four WeasyPrint alerts; per A0, 70.0 meets the first-patched floor of all three alerts that have one (461 at 68.0, 483 and 484 at 70.0) and 470 has none. The orchestrator re-creates the commit with the corrected text. The contract does not carry the claim: Grep for `three of the four|four open|all four` matches only a chromadb comment in section 5.4.1 ("chromadb's four open alerts"), and section 2's "alerts 483 and 484 need 70.0" is correct.
- **No test for P-16.** A test pairing the Dockerfile's apt tokens with register headings would be a text pin on prose, and it would move every later slice's count (C4a-2 is already built at 30). Counts stand: C4c 27, C4a-2 30, C4b 31, C4d 32. No mutation row; P-16 is in section 8's "Not rows". The register's two test readers join section 6's first command (`test_ad705a_offline_stt_config.py` added).
- **Reviewer's record-only items.** Kept as review record, not contract text: an empty `FIRST_PATCHED` would collect one skipped placeholder case (C4c introduces it with one row, and no slice removes rows); H1 does not match a version- or architecture-qualified token, and a reformatted first or last `RUN` line raises `ValueError` (fail-closed in both cases, since P-15 is byte-fixed); `packaging` reaches the venv through pytest, not as a direct dependency (as for every test using it); the package's availability on bookworm was not checked (the base image resolved trixie, `+deb13u1`). Section 9's whole-tree-walkers row now lists the two scanners the reviewer found, and a new row lists the register's readers.
- **Commit structure.** (1) This amendment, its own commit, on `3f64a03d`. (2) C4c re-created on it as one commit: P-9, P-15, P-16 and the test-file additions (F1, H1), with the corrected message; `e11da776` is discarded (unpushed). (3) The tree check (section 5.4.2's two `rev-parse` values; `docker/cowork-base` and the workflow are unchanged, so R1b stays R1 of record). M32 and M34 are not re-run when the re-created commit's `tests/test_bf1008_c4_cowork_image.py` and `docker/cowork-base/Dockerfile` blobs equal `e11da776`'s (`git rev-parse` both; the campaign of record stands); otherwise re-run both. (4) A delta review of P-16 and this amendment's section 15 and 12 (j) only; F-2 is checked on the new message.
- **What the amendment changed.** Header (provenance, status, C4c row); section 3 (C4c row); section 4 (P-16 bullet); 5.4 intro (range); 5.4.2 (heading, P-16); section 6 (the register reader, its sentence); section 8 ("Not rows"); section 9 (walkers row, register row); section 12 (i), new (j); sections 13, 14 (item 6), 15, 16 (c4r2 block), 17 (one absence).
- **Captain.** Not needed: (a) follows the written procedure as written, adds documentation, weakens no control, and is reversible by Git. The orchestrator adds F18 to #1905 (a checklist line; F18 is free).

### 2026-12-04: review rounds on C4a-2 and C4b (c4r3)

- **C4a-2, round 1, with the confirmation of C4c's F-1 and F-2** (GPT-6.1 Sol). No finding; Size findings: 0. It confirmed the register delta is exactly P-16's ten lines, that HarfBuzz's `COPYING` at tag 10.2.0 and Debian's copyright file for 10.2.0-1+deb13u1 support the entry, and that C4c's new message agrees with A0. It checked M28 to M30 by read-only pytest hooks at the requirements read seam (each failed only its named floor case: 3 passed, 1 failed); the in-place kills of M28 to M30 are the orchestrator's, logged in its record.
- **C4b, round 1** (GPT-6.1 Sol). One P3, audit text only: the commit message says R3 "is recorded on #1905", and #1905 held no comment with R3's run id at review time (C4a-2's message says the same of R2). **Resolution:** the orchestrator posts the batch-1 evidence comment (section 10, section 3's order: R0, R0x, R1-pin, R1b and its tree check, R2, R3, the rulings) now, before T1 and before any push, so the pointer holds when the commits are pushed; no commit, tree or message changes. The review otherwise confirmed: Pillow's floor 13.0.0 is the maximum over its 54 alert rows (37 at 13.0.0, 12 at 12.3.0, 4 at 12.2.0, 1 at 12.1.1, none without a patched version); the line is exactly 120 columns; no removed Pillow API is used under `docker/cowork-base/` or `src/probos/task_sessions/`; R3's tree check holds (`docker/cowork-base` `f5d42234`, workflow `35ef7f3d`); M31 killed. Size findings: 0.
- **Trackers (P-10, P-11) against the branch at `ee6325b3`.** `git diff --stat 94c11fc5 ee6325b3` lists eleven files; P-11's `Scope` named all but `THIRD_PARTY_LICENSES.md`. **Ruling: amend two places in P-11.** The `Scope` bullet gains `THIRD_PARTY_LICENSES.md` (one entry, `libharfbuzz-subset0`), since a scope that omits a changed file is false; the `HarfBuzz-Subset` bullet gains one sentence naming the entry and F18, since its licence sentence otherwise reads as the whole licence record. P-10 is unchanged: it is a summary, not a file inventory, and states nothing false. Checked unchanged and true: the five pin lines (`weasyprint==70.0`, `markdown==3.8.1`, `jinja2==3.1.6`, `requests==2.33.0`, `Pillow==13.0.0`) and the header's one line in `requirements.txt`; the Dockerfile's diff is two comment lines and `libharfbuzz-subset0` in the WeasyPrint group; the README's smoke section; one `ignore` rule (chromadb `<=1.5.9`) in `dependabot.yml`; the three test files; the warning rule (`cowork_smoke.py:91-94` keeps WeasyPrint records at WARNING or above; `:355-356` records Python warnings); the 17/17 line (R2, R3). Sections 3, 5.4 and 14 need no edit (the C4c row and item 6 already carry P-16).
- **What the amendment changed.** Header (provenance, status); P-11 (`Scope`, `HarfBuzz-Subset`); this entry.
- **Captain.** Not needed: tracker wording within the contract's own scope, no control touched.

### 2026-12-04: review round on the tail of batch 1 (c4r5)

- **The review** (GPT-6.1 Sol, 17:05Z to 17:20Z): the merge of main (`0a8c177d`), T1 as laid (`<date>` 2026-12-04, `<id>` 7418285648) and the regenerated ledger pair. Confirmed: the merge, T1's exactness against P-10 and P-11, the ledger pair, the scope (15 paths against main's tip `8f306eff`; the 28 more against `94c11fc5` arrive from main). Four P3 findings, ordinary reach, no executable defect (line references at `0a8c177d`). F-1: P-10 put pandas among the image documents; `check_pandas_excel` (`cowork_smoke.py:196-206`) round-trips a DataFrame through Excel and makes no image. F-2: P-11 said the smoke catches drift only when a change to the image runs the workflow; the workflow also runs by hand (`cowork-image.yml:22`) and the slow test runs the script where Docker is available. F-3: P-11 said the image's other components have no register entry; `THIRD_PARTY_LICENSES.md:96` and `THIRD_PARTY_LICENSES.md:103` hold `python-docx` and `openpyxl` (for ProbOS's own use, as P-16 says at `THIRD_PARTY_LICENSES.md:222`). F-4: the ledger commit's message omitted the report's two diagnostic references that moved (orchestrator's message; section 11 already allows line references below the insertion points to move, so the paragraph is kept). Scope notes, not findings: 12 (i) governs commit and PR text, not tracker text.
- **Repair.** P-10 and P-11 were repaired against the files at `0a8c177d` and the run record (#1905 comment 7418285648); the change is the diff under "What the amendment changed".
- **Record-only, not repaired in batch 1** (frozen code): `test_ad815d_cowork_base.py:39-40` skips on GitHub Actions for a shard's 180 s limit, but R0, R0x, R1-pin, R1b, R2 and R3 each finished the whole job, build included, in 77 s to 91 s (`gh run view`). The skip stays right on its other ground (`cowork-image.yml` is the lane); the docstring's reason goes to the issue's completion record, or batch 2 may reword it.
- **Follow-ups.** The follow-ups c4r6 onward are folded into this amendment; the reviews of the repair found F-5, F-6 and F-7, all in this entry's own record, and F-7 was removed with the bullet that held it.
- **The delta review of the repair** (GPT-6.1 Sol, 17:55Z to 18:07Z, on the second tail, its commits since discarded and laid again: this amendment, the tracker entries and the ledger pair). Confirmed: F-1 to F-4 repaired; the tracker entries equal P-10 and P-11 except the two placeholders (`<date>` 2026-12-04, `<id>` 7418285648), +6 and +14 lines, first under their headings, ASCII, no AD number; every added sentence true against the files, the six runs' logs and freezes (jobs 85 s, 91 s, 77 s, 78 s, 89 s, 87 s), GHSA-jhhc-3hcp-qhm5, Debian, PyPI and upstream source; the amendment touches only the contract; the ledger pair (`gen_ad_ledger.py --check` exit 0; `captured_at`, `head`, `subject_count`, the report's quoting line and the two moved `PROGRESS.md` diagnostic references); the three commit messages; the scope (15 paths against main's tip, nothing under `src/`, `docker/cowork-base` and the workflow unchanged). One P3, ordinary reach, a regression, no size tag: F-5, "What the amendment changed" left out *Not claimed*. Repaired by c4r9 and c4r10. Size findings: 0. The candidate is then re-created on this version: the tracker blocks are the same, the commits are laid again and the ledger pair is regenerated.
- **Commit structure.** (1) This amendment, its own contract-only commit, on the merge commit `0a8c177d`. (2) T1 re-laid on it from the repaired P-10 and P-11 (`<date>` 2026-12-04, `<id>` 7418285648). (3) The ledger pair regenerated on that (section 11). The old T1 and ledger commits are unpushed and are discarded. No slice changes; no image run is needed (no file under `docker/cowork-base/` or the workflow changes).
- **What the amendment changed.** `git diff 0a8c177d C -- prompts/bf-1008-c4-cowork-image-smoke-and-refresh.md`, where C is the commit with the subject `#1905 C4: contract amendment after the reviews of the batch's tail (Refs #1905)` (its id changes with each rebuild). Section 11's ledger paragraph is kept.
- **Captain.** Not needed: tracker wording within the contract's scope; the advisory bullet now records more reach, not less, and dismissal stays the Captain's.
