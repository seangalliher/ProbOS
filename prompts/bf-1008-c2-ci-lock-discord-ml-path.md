# #1905 C2 (BF-1008 residual findings F1, F10, F13): the CI lock guard, the discord-extra job, the ML-path workflow

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (License posture section, section 15 items 1 and 4, re-verified at main `8e8a2ee8` after batch B3a)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (amendment 1 after the C2a hard stop: P-6's selection-flag scan reads pytest's own arguments only; row C2-M10a; section 16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (amendment 2 after C2a review round 1 and C2b's campaign: P-4's counter and encoding rules, P-5's cases, P-12's `another-backend` case; rows C2-M16a to C2-M16f, C2-M19a, C2-M25a; section 16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (amendment 3 after C2b review round 1: P-9 turns setup-uv's cache off, P-11 lets the guard permit that one input, P-10's row values are finite floats and `check` catches `RecursionError`, P-12's cases, P-13-3 and P-14-3; rows C2-M13a to C2-M13c, C2-M21a, C2-M29 to C2-M38; section 16)

**File in the repository:** `prompts/bf-1008-c2-ci-lock-discord-ml-path.md`. Batch **C2** of #1905, per the closure order of 2026-12-01 (F3 -> B3 -> **C2** -> B4 -> B5 -> C3 + F8). It is built after B3 of #1968 merges.
**Status:** ready to build when C2's turn comes. **Owning issue:** #1905. **Number:** none allocated (no AD, no BF; the Captain's order of 2026-11-30). Commit and PR text say `Refs #1905` and use no release word: `fix`, `close`, `resolve` never appear, even inside another word (`fixture`, `prefix`, `closed`, `closure`). This is why the reference file lives in `scripts/`, not under `tests/fix…`: never name a path holding those letters in commit or PR text.
**Slices (two Builder milestones, one PR, one gate):**
- **C2a** (F1 + F10): `.github/workflows/ci.yml`, the lock guard, the discord job, its JUnit check.
- **C2b** (F13): `.github/workflows/ml-path.yml`, `scripts/ml_path_check.py`, its reference file, its tests. C2b depends on C2a (it adds its job to C2a's guard, P-11).
They are coupled (one guard file, one tracker entry), so the orchestrator batches them: two commits, each with its own Diff Review, then **one** gate and **one** PR. If C2b stalls at a review brake, C2a may be gated and merged alone (its tracker text claims only F1 and F10).

**Base:** re-verified at `8e8a2ee8269137f27746d643148f26b2ded65a4e` (tree `c68cfa3352390a7dfd9cfa92f6b49c9098418de7`, PR #2023's merge, batch B3a); first drafted at `481c182d` (tree `b5c70e89`, the merge of #2011). The build base is `main` after batch B3b (S1c1), which is not merged yet. B3b changes `scripts/select_tests.py`, its test file, one bullet at the end of AD-1391's entry in `PROGRESS.md` (anchored on S2a's bullet inside that entry, above the `#1905 C1` heading), three lines inside AD-1391's section of `DECISIONS.md` (`:80` on, below the `#1905 C1` section at `:53`) and the ledger pair. No SEARCH below names any of those lines. The orchestrator re-runs the SEARCH oracle at the real base, and a SEARCH that no longer matches exactly once is a hard stop. Blobs at `8e8a2ee8`:
- `.github/workflows/ci.yml` `c5f07fb601419064ae3e995c27d2c4708ee7bcc2` (P-1, P-2; unchanged since `481c182d`)
- `tests/test_ci_shards.py` `996e591da0af5cc31a9a63fea60d8b7620bf3ab4` (P-3; unchanged since `481c182d`)
- `PROGRESS.md` `f32c2a437e196191313393630e72fe2499885964` (P-7, P-13), `DECISIONS.md` `3e0b3a185deaf195376cbac67a27b2704c3ee272` (P-8, P-14); both move again with B3b
- new in C2a: `scripts/junit_require_all_ran.py` (P-4), `tests/test_bf1008_c2_junit_require_all_ran.py` (P-5), `tests/test_bf1008_c2_ci_workflows.py` (P-6; edited by P-11)
- new in C2b: `.github/workflows/ml-path.yml` (P-9), `scripts/ml_path_check.py` (P-10), `tests/test_bf1008_c2_ml_path.py` (P-12), and `scripts/ml_path_reference.json`, **generated** by the script (step C2b-3), never written by hand and not a block in this contract.

**Estimated tests:** `tests/test_bf1008_c2_ci_workflows.py` **31** after C2b (28 as C2a committed it; P-11 adds one ACCEPT and two REJECT cases), `tests/test_bf1008_c2_junit_require_all_ran.py` **19** (C2a), `tests/test_bf1008_c2_ml_path.py` **42** (C2b) (amendment 3; were 28, 19 and 25 after amendment 2). `tests/test_ci_shards.py` unchanged in count (one comment).
**Line endings:** every edited file is `i/lf w/crlf` (`git ls-files --eol`). Blocks are LF; match after normalising. All block text is ASCII.

---

## 1. Problem

- **F1.** `ci.yml` pins uv in two setup-uv steps (`:50-54`, `:200-202`) and keeps `--locked` on both `uv sync` lines (`:61`, `:205`). Only the shard's install line is tested (`tests/test_ci_shards.py:1594`); `:1592` checks the setup-uv `uses` only, and `:1593` says so ("ui-tests and the uv pin have no test yet"). Nothing fails if `ui-tests` loses `--locked`, if a pin changes or goes, or if a job gains a second setup-uv. Batch A's five review rounds (#1905 body, F1 section) showed that inferring "this run syncs" from shell text is either too loose or too tight.
- **F10.** Both uv jobs install `--extra discovery --extra browser` (`ci.yml:61`, `:205`). Neither extra carries aiohttp or discord.py (`pyproject.toml:108-110` holds them in `discord`). So `tests/test_ad472_channel_adapters.py:172` (`pytest.importorskip("discord")`) skips in CI, and no CI test loads the real discord.py or aiohttp. The five adapter files gave 153 passed and 1 skipped under the CI recipe, and 154 passed with `--extra discord` (#1905 body, F10 evidence, measured 2026-11-29; not re-run here).
- **F13.** Both uv jobs set `PROBOS_EMBEDDINGS: local` (`ci.yml:40`, `:189`). That makes `get_embedding_function()` return `None` (`src/probos/knowledge/embeddings.py:170-173`), so no CI run loads the sentence-transformers model. No CI test runs the face-embedding loader (`src/probos/perception/identity.py:64-73`) or a huggingface-hub download. The local gate reads the embedding model where the host has it cached (`tests/conftest.py:47` sets `HF_HUB_OFFLINE=1`, `:250-264` keeps a cached model readable), but that is Windows only, depends on the host's cache, and checks no reference vectors. A torch, transformers, sentence-transformers, huggingface-hub, filelock or facenet-pytorch update in `uv.lock` is checked only by probes kept outside the repository.

## 2. Solution

| Finding | Change |
|---|---|
| F1 | **Enforce by construction, guard the parsed YAML.** `ci.yml` (and `ml-path.yml`) set `UV_LOCKED: "1"` in the workflow-level `env`, so every uv command in every job installs the committed lock however it is spelled; the literal `--locked` flags stay. `tests/test_bf1008_c2_ci_workflows.py::lock_problems` reads the parsed YAML of every workflow file and returns one label per breach. A workflow that holds a declared job or a setup-uv step sets `env.UV_LOCKED` true and no other `UV_` key. No job or step `env` sets a `UV_` key, and an `env` that is an expression is refused. Every setup-uv step's `with` is exactly `{version: "0.10.9"}`, alone or with `enable-cache: false` (amendment 3, for `ml-path.yml`), so neither a changed pin nor `uv-file`/`pyproject-file` can choose the uv. The jobs that run setup-uv are exactly the declared set, one step each. It reads no `run` text. Exact install-line tests pin `ui-tests` (and the new jobs) as `:1594` pins the shard. |
| F1 `uv run` | **A locked `uv run` is wanted** (batch A deferred it). With `UV_LOCKED` the shard's `uv run` (`ci.yml:82`) asserts that the lock is current before it runs. Its sync is inexact, so the extras the job installed stay. |
| F10 | A `discord-adapter-tests` job in `ci.yml`: `uv sync --locked --group dev --extra discord`, a version print, pytest over the five adapter files with `--junitxml`, then `scripts/junit_require_all_ran.py` fails the job on any skipped test or an empty run (pytest itself exits 0 on a skip). |
| F13 | `.github/workflows/ml-path.yml`, its own file. It runs on `pull_request` and `push` to main when `uv.lock`, the workflow, the script or the reference changes, weekly (Monday 06:23 UTC) and by `workflow_dispatch`. It installs the lock with setup-uv's cache off, so it neither restores nor saves the uv cache the CI jobs share (amendment 3). It runs `scripts/ml_path_check.py`. **fetch** (online) loads the embedding model through `get_embedding_function()` and refuses any fallback. It loads the face models through `IdentityResolver._load_models()` and downloads one small file of the embedding model into an empty cache through huggingface-hub, which takes its download lock. With `--cache-root` it checks a 400 MiB bound. **check** (offline, `HF_HUB_OFFLINE=1`) compares 7 rows with `scripts/ml_path_reference.json` within `max_abs_diff <= 1e-3` and `cosine >= 0.999`: three sentence embeddings, InceptionResnetV1 and the three MTCNN nets on fixed synthetic inputs. Pull requests and pushes restore the models from `actions/cache`. The weekly run skips the cache and downloads fresh, so it also sees an upstream model change and a full download. It is not a required check, and it stays out of the shard: a separate workflow, and a script outside `tests/`. |

**Heavier designs rejected:**
- A guard that reads `run` text with a shell-aware parser. That is batch A's five rounds; the env design removes the need.
- A real-Bash differential corpus in the suite. Only needed if run text is read; it is not.
- Pinning a Hugging Face revision for the embedding model. Production loads `main`; the cache and the weekly cold run cover drift.
- A committed face photograph for an MTCNN detection row. It brings image licence and privacy questions; fixed synthetic inputs exercise the same weights and kernels.
- A permanent fake-Discord probe (F10's "only if that job proves too weak").
- An expected-count check in the JUnit gate. It would break on every new adapter test; "no skip, at least one test" is the property.
- A Dependabot `github-actions` entry. That is a separate decision (section 15, item 3).

## 3. Operation order and commits

| Step | Who | What |
|---|---|---|
| C2a-1 | Builder | On the base, apply P-1 to P-6 in order. |
| C2a-2 | Builder | Run C2a's focused command (section 6); expect 28 and 19 collected, all pass. |
| C2a-3 | Builder | Mutation campaign C2-M1 to C2-M16, C2-M10a and C2-M16a to C2-M16f (section 7; after amendment 2, only the rows section 7 marks RERUN or NEW); record the sha256 of the five C2a files first. |
| C2a-4 | Builder | Apply P-7, P-8; regenerate the AD ledger pair (section 9). `git diff --cached --stat` (stop on an unexpected file or one with more than 200 deletions). Commit with explicit paths: `#1905 C2a: CI lock guard and the discord-extra job (Refs #1905)`. |
| C2a-5 | Orchestrator | Consolidated focused check on the frozen candidate; Diff Reviewer (section 10, properties a-f). |
| C2b-1 | Builder | Apply P-9 to P-12. |
| C2b-2 | Builder | Probe B1 (section 6): print the interpreter's versions. |
| C2b-3 | Builder | Generate the reference: `d:/ProbOS/.venv/Scripts/python.exe scripts/ml_path_check.py write-reference`. Expected last line `write-reference: wrote 7 rows to ...scripts\ml_path_reference.json`, exit 0. Needs network if the host lacks either model. |
| C2b-4 | Builder | Windows witnesses W1 to W4 (section 6), then the focused command; expect 42 collected in the new file and 31 in the guard file, all pass. |
| C2b-5 | Builder | Mutation campaign: after amendment 3, the rows section 7's amendment-3 list marks RERUN or NEW, in its three lanes. |
| C2b-6 | Builder | Apply P-13-1, P-13-2, P-13-3, P-14-1, P-14-2, P-14-3; regenerate the ledger pair; stat check; commit: `#1905 C2b: the ML-path workflow and its reference vectors (Refs #1905)`. Never stage `.ml-cache/` or any model file. |
| C2b-7 | Orchestrator | Focused check; Diff Reviewer (properties g-l); then section 8 (merge `main`, gate, push, CI evidence). |

## 4. Builder: may and may not

**May:** wrap long lines; adjust comment wording, keeping every fact; reorder tests within a file; choose the order of keys inside a YAML mapping.

**May not:**
- change `UV_PIN`, `UV_JOBS` (beyond P-11), a REJECT label, `ATOL`, `MIN_COSINE`, `CACHE_LIMIT_BYTES`, `SENTENCES`, the synthetic-input formula, the job timeouts or the cron line to make a test or witness pass. A mismatch is a hard stop for the Architect, with the actual and expected values.
- hand-edit `scripts/ml_path_reference.json`; only `write-reference` writes it.
- add `continue-on-error`, an `if:` on a job, or a `UV_` key anywhere but the workflow-level `UV_LOCKED`.
- edit `src/`, `pyproject.toml`, `uv.lock`, `.github/dependabot.yml`, `.github/workflows/docs.yml`, `THIRD_PARTY_LICENSES.md`, or any existing test but P-3's comment.
- commit a mutant, a `.mutbak`, a measurement file, `.ml-cache/` or a model file; stage with `git add -A`.

A SEARCH that does not match exactly once is a hard stop. So is `write-reference` failing (a fallback embedding function, a load error), W2 not printing `check: 7 of 7 rows ok`, or an ACCEPT or REJECT case failing at C2a-2.

## 5. Implementation

### Section 1: F1, the workflow-level lock (`.github/workflows/ci.yml`)

**P-1** (`.github/workflows/ci.yml`, workflow-level env)

SEARCH:
```
  pull_request:
    branches: [main]

jobs:
```
REPLACE:
```
  pull_request:
    branches: [main]

# #1905 C2a (BF-1008 F1): every uv command in every job installs the committed lock, however it is spelled:
# uv reads UV_LOCKED as --locked, and a stale lock fails the command instead of being rewritten. The literal
# --locked flags stay. tests/test_bf1008_c2_ci_workflows.py guards this value, every setup-uv pin and the set of
# jobs that run uv, from the parsed YAML; no job or step env may set a UV_ key.
env:
  UV_LOCKED: "1"

jobs:
```

### Section 2: F10, the discord-extra job (`.github/workflows/ci.yml`)

**P-2** (`.github/workflows/ci.yml`, a new job directly above `ui-tests`)

SEARCH:
```
  ui-tests:
    runs-on: ubuntu-latest
    # BF-322: bumped 10 -> 15. AD-733c-7 / AD-705a / AD-747 / AD-746
```
REPLACE:
```
  # #1905 C2a (BF-1008 F10): the discord extra's own job. The shards install --extra discovery --extra browser,
  # which carry neither aiohttp nor discord.py, so there the Discord test that needs the library skips
  # (pytest.importorskip). This job installs the discord extra from the lock and runs the five adapter test files
  # only, not a second copy of the shard; its last step fails the job when any of their tests was skipped.
  # tests/test_bf1008_c2_ci_workflows.py pins its install line and its steps.
  discord-adapter-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 15

    env:
      PROBOS_EMBEDDINGS: local

    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install uv
        uses: astral-sh/setup-uv@v5
        with:
          version: "0.10.9"  # BF-1008 (#1881): the same uv as python-tests-shard; see the comment there

      - name: Install dependencies
        run: uv sync --locked --group dev --extra discord

      - name: Show the discord.py and aiohttp versions
        run: uv run python -c "import aiohttp, discord; print('discord.py', discord.__version__, 'aiohttp', aiohttp.__version__)"

      - name: Run the Discord adapter tests
        run: >-
          uv run python -m pytest -n auto -q --tb=short
          tests/test_discord_adapter.py
          tests/test_ad807_discord_refresh.py
          tests/test_ad472_channel_adapters.py
          tests/test_bf914_channel_allow_lists.py
          tests/test_bf802_adapter_egress.py
          --junitxml "${{ runner.temp }}/discord-adapter-junit.xml"

      - name: Require that every adapter test ran
        run: uv run python scripts/junit_require_all_ran.py "${{ runner.temp }}/discord-adapter-junit.xml"

  ui-tests:
    runs-on: ubuntu-latest
    # BF-322: bumped 10 -> 15. AD-733c-7 / AD-705a / AD-747 / AD-746
```

The step name is deliberately not `Run tests`: `tests/test_ci_shards.py:1732` takes the first `      - name: Run tests` line as the shard's, and this job sits after the shard, so either name would pass. The distinct name keeps that lookup unambiguous.

### Section 3: the stale comment beside the shard's install assertion (`tests/test_ci_shards.py`)

**P-3** (`tests/test_ci_shards.py`, the comment only; `:1594` is unchanged, as F1's acceptance requires)

SEARCH:
```
    # BF-1008 (#1881): --locked, so CI installs the committed lock; ui-tests and the uv pin have no test yet.
```
REPLACE:
```
    # BF-1008 (#1881): --locked, so CI installs the committed lock. #1905 C2a: the workflow-level UV_LOCKED, every
    # setup-uv pin and ui-tests' install line are guarded in tests/test_bf1008_c2_ci_workflows.py.
```

### Section 4: F10, the JUnit check (`scripts/junit_require_all_ran.py`, `tests/test_bf1008_c2_junit_require_all_ran.py`)

**P-4** (`scripts/junit_require_all_ran.py`, new)

CREATE: scripts/junit_require_all_ran.py
```python
#!/usr/bin/env python3
"""#1905 C2a (BF-1008 F10): fail a CI step when a pytest JUnit report shows a skipped test, or no test.

pytest exits 0 when a test is skipped, so the discord-adapter job would stay green if the discord extra went
missing and ``pytest.importorskip("discord")`` skipped its test (``tests/test_ad472_channel_adapters.py``). This
reads the report pytest wrote with ``--junitxml`` and sums the counters of every ``testsuite`` element.

    python scripts/junit_require_all_ran.py REPORT.xml

Exit 0: the ``tests`` counters sum to at least one, and every ``skipped`` counter is 0.
Exit 1: a ``skipped`` counter is not 0, or the ``tests`` counters sum to 0.
Exit 2: usage; or the report is missing or unreadable (an XML encoding Python does not know included); or its
root is not ``testsuite`` or ``testsuites``; or it holds no ``testsuite``; or a ``testsuite`` lacks one of the
``tests``, ``skipped``, ``failures`` and ``errors`` attributes, or holds one that is not a run of ASCII digits
(a sign, a space, an underscore or an empty value is refused) or that has more digits than ``int()`` converts.

It reads the ``testsuite`` counters only. pytest writes them from the same totals as its ``testcase`` elements,
so a ``<skipped>`` child under a suite whose ``skipped`` counter is 0 is not seen. Nested suites are each summed.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class JunitTotals:
    tests: int
    skipped: int
    failures: int
    errors: int


def _count(path: Path, index: int, suite: ET.Element, key: str) -> int:
    """One counter of the ``index``-th testsuite (from 1); ``ValueError`` unless it is a run of ASCII digits."""
    raw = suite.get(key)
    if raw is None or not (raw.isascii() and raw.isdigit()):
        raise ValueError(f"{path}: testsuite {index} has {key}={raw!a}, not a run of ASCII digits")
    return int(raw)


def read_totals(path: Path) -> JunitTotals:
    """The summed counts of every ``testsuite`` element; ``ValueError`` when the file is not a JUnit report."""
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError, LookupError) as exc:  # LookupError: an encoding Python does not know
        raise ValueError(f"{path}: unreadable JUnit report ({type(exc).__name__}: {exc})") from exc
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError(f"{path}: the root element is {root.tag!r}, not testsuite or testsuites")
    suites = list(root.iter("testsuite"))
    if not suites:
        raise ValueError(f"{path}: no testsuite element")

    def total(key: str) -> int:
        return sum(_count(path, index, suite, key) for index, suite in enumerate(suites, start=1))

    return JunitTotals(total("tests"), total("skipped"), total("failures"), total("errors"))


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: junit_require_all_ran.py REPORT.xml", file=sys.stderr)
        return 2
    try:
        totals = read_totals(Path(args[0]))
    except ValueError as exc:
        print(f"junit: {exc}", file=sys.stderr)
        return 2
    print(
        f"junit: {totals.tests} tests, {totals.skipped} skipped, "
        f"{totals.failures} failures, {totals.errors} errors"
    )
    if totals.tests == 0:
        print("junit: the report holds no test", file=sys.stderr)
        return 1
    if totals.skipped:
        print("junit: a test was skipped; this job requires every test to run", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

**P-5** (`tests/test_bf1008_c2_junit_require_all_ran.py`, new)

CREATE: tests/test_bf1008_c2_junit_require_all_ran.py
```python
"""#1905 C2a (BF-1008 F10): scripts/junit_require_all_ran.py fails the discord job on a skip or an empty run.

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_junit_require_all_ran.py -q -n 0
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = REPO_ROOT / "scripts" / "junit_require_all_ran.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_c2a_junit_require_all_ran", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # a dataclass resolves its module through sys.modules
    spec.loader.exec_module(module)
    return module


junit = _load()


def _report(tmp_path: Path, *suites: tuple[int | str, int | str]) -> Path:
    body = "".join(
        f'<testsuite name="pytest" tests="{tests}" skipped="{skipped}" failures="0" errors="0"></testsuite>'
        for tests, skipped in suites
    )
    path = tmp_path / "report.xml"
    path.write_text(f'<?xml version="1.0" encoding="utf-8"?><testsuites>{body}</testsuites>', encoding="utf-8")
    return path


def test_junit_gate_accepts_a_run_where_every_test_ran(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert junit.main([str(_report(tmp_path, (154, 0)))]) == 0
    assert "junit: 154 tests, 0 skipped, 0 failures, 0 errors" in capsys.readouterr().out


def test_junit_gate_refuses_a_skip(tmp_path: Path) -> None:
    assert junit.main([str(_report(tmp_path, (154, 1)))]) == 1


def test_junit_gate_refuses_an_empty_run(tmp_path: Path) -> None:
    assert junit.main([str(_report(tmp_path, (0, 0)))]) == 1


def test_junit_gate_sums_every_testsuite(tmp_path: Path) -> None:
    path = _report(tmp_path, (100, 0), (54, 1))

    assert junit.read_totals(path) == junit.JunitTotals(154, 1, 0, 0)
    assert junit.main([str(path)]) == 1


_ONE_SUITE = '<testsuite name="pytest" tests="1" skipped="0" failures="0" errors="0"></testsuite>'


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(None, id="missing"),
        pytest.param("not xml <", id="malformed"),
        pytest.param(
            '<?xml version="1.0" encoding="c2a-unknown-encoding"?><testsuites></testsuites>', id="unknown-encoding"
        ),
        pytest.param(f"<report>{_ONE_SUITE}</report>", id="root-not-junit"),
        pytest.param("<testsuites></testsuites>", id="no-testsuite"),
        pytest.param(
            '<testsuites><testsuite name="pytest" tests="5" failures="0" errors="0"></testsuite></testsuites>',
            id="absent-counter",
        ),
    ],
)
def test_junit_gate_reports_an_unreadable_report(tmp_path: Path, content: str | None) -> None:
    path = tmp_path / "report.xml"
    if content is not None:
        path.write_text(content, encoding="utf-8")

    assert junit.main([str(path)]) == 2


@pytest.mark.parametrize(
    ("suites", "key"),
    [
        pytest.param([("-1", 0)], "tests", id="negative-tests"),
        pytest.param([("-5", 0), (10, 0)], "tests", id="balanced-negative-pair"),
        pytest.param([(5, "-1")], "skipped", id="negative-skipped"),
        pytest.param([("", 0)], "tests", id="empty"),
        pytest.param([(" 5 ", 0)], "tests", id="whitespace"),
        pytest.param([("+5", 0)], "tests", id="plus-sign"),
        pytest.param([("1_0", 0)], "tests", id="underscore"),
        pytest.param([("abc", 0)], "tests", id="not-an-integer"),
        pytest.param([(chr(0xFF15), 0)], "tests", id="non-ascii-digit"),  # FULLWIDTH DIGIT FIVE
    ],
)
def test_junit_gate_refuses_a_counter_that_is_not_a_count(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    suites: list[tuple[int | str, int | str]],
    key: str,
) -> None:
    # Each case breaks the digit rule in its first testsuite only; the balanced pair sums to 5, so a check on the
    # total alone would pass it.
    path = _report(tmp_path, *suites)

    assert junit.main([str(path)]) == 2
    assert f"junit: {path}: testsuite 1 has {key}=" in capsys.readouterr().err
```

### Section 5: F1 and F10, the guard over the parsed workflows (`tests/test_bf1008_c2_ci_workflows.py`)

**P-6** (`tests/test_bf1008_c2_ci_workflows.py`, new)

CREATE: tests/test_bf1008_c2_ci_workflows.py
```python
"""#1905 C2a (BF-1008 residual findings F1 and F10): the CI lock guard and the discord-extra job.

F1. A workflow that runs uv sets ``UV_LOCKED: "1"`` in its workflow-level ``env``; uv reads it as ``--locked``, so
every uv command there installs the committed lock however it is spelled. No job or step ``env`` sets a ``UV_``
key. Every ``astral-sh/setup-uv`` step's ``with`` is exactly the uv that wrote uv.lock, and the jobs that run
setup-uv are exactly ``UV_JOBS``, one step each. ``lock_problems`` reads parsed YAML only, never ``run`` text:
batch A's five review rounds (#1905, F1) showed shell-text inference to be too loose or too tight.
Given up, stated: a ``run`` line that unsets or overrides ``UV_LOCKED`` in shell; a uv the runner image provides,
in a job without setup-uv (its version only: ``UV_LOCKED`` still applies to it); a ``container.env``. The guard
defends against good-faith edits.

F10. ``discord-adapter-tests`` installs the discord extra from the lock, runs the five adapter files, and fails
when any of their tests was skipped.

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_ci_workflows.py -q -n 0
"""

from __future__ import annotations

import copy
import shlex
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
# The uv that wrote uv.lock (DECISIONS.md, BF-1008). Raise it only together with a lock regenerated by that uv.
UV_PIN = "0.10.9"
# (workflow file, job) for every job that runs uv; each has exactly one setup-uv step.
UV_JOBS = frozenset({
    ("ci.yml", "python-tests-shard"),
    ("ci.yml", "ui-tests"),
    ("ci.yml", "discord-adapter-tests"),
})
SETUP_UV = "astral-sh/setup-uv"
DISCORD_JOB = "discord-adapter-tests"
DISCORD_FILES = (
    "tests/test_discord_adapter.py",
    "tests/test_ad807_discord_refresh.py",
    "tests/test_ad472_channel_adapters.py",
    "tests/test_bf914_channel_allow_lists.py",
    "tests/test_bf802_adapter_egress.py",
)
JUNIT = "${{ runner.temp }}/discord-adapter-junit.xml"
SELECTION_FLAGS = {"-k", "-m", "--deselect", "--ignore", "--ignore-glob", "--lf", "--last-failed"}


def load_workflows(directory: Path = WORKFLOWS_DIR) -> dict[str, Any]:
    """Every workflow file in ``directory`` (``*.yml`` and ``*.yaml``), parsed, by file name."""
    paths = sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])
    return {path.name: yaml.safe_load(path.read_text(encoding="utf-8")) for path in paths}


def _is_setup_uv(step: Any) -> bool:
    # GitHub matches an action's owner and repository without regard to case.
    return isinstance(step, dict) and str(step.get("uses", "")).split("@", 1)[0].casefold() == SETUP_UV


def _env_problems(where: str, holder: dict[str, Any]) -> list[str]:
    """A job's or step's ``env`` sets no ``UV_`` key; an ``env`` that is an expression could set any."""
    if "env" not in holder:
        return []
    env = holder["env"]
    if not isinstance(env, dict):
        return [f"{where}.env is not a mapping"]
    return [f"{where}.env.{key}" for key in sorted(map(str, env)) if key.startswith("UV_")]


def lock_problems(workflows: Mapping[str, Any], uv_jobs: frozenset[tuple[str, str]], pin: str) -> list[str]:
    """Every breach of the lock rules, as ``file: where what``; [] when all hold.

    A workflow that holds a declared job or a setup-uv step sets ``env.UV_LOCKED`` to 1 (or true) and no other
    ``UV_`` key; no job or step ``env`` sets a ``UV_`` key; every declared job exists and has exactly one setup-uv
    step; no other job has one; and every setup-uv step's ``with`` is exactly ``{version: pin}``.
    """
    problems: list[str] = []
    for name, workflow in sorted(workflows.items()):
        if not isinstance(workflow, dict):
            problems.append(f"{name}: the file is not a mapping")
            continue
        jobs = workflow.get("jobs") if isinstance(workflow.get("jobs"), dict) else {}
        declared = {job for file, job in uv_jobs if file == name}
        problems += [f"{name}: jobs.{job} is declared but missing" for job in sorted(declared - set(jobs))]
        runs_uv = bool(declared)
        for job_name, job in jobs.items():
            if not isinstance(job, dict):
                continue
            steps = job.get("steps") if isinstance(job.get("steps"), list) else []
            setup = [step for step in steps if _is_setup_uv(step)]
            runs_uv = runs_uv or bool(setup)
            if job_name in declared and len(setup) != 1:
                problems.append(f"{name}: jobs.{job_name} has {len(setup)} setup-uv steps")
            if job_name not in declared and setup:
                problems.append(f"{name}: jobs.{job_name} runs setup-uv but is not declared")
            problems += [
                f"{name}: jobs.{job_name} setup-uv with is not {{version: {pin}}}"
                for step in setup
                if step.get("with") != {"version": pin}
            ]
            problems += _env_problems(f"{name}: jobs.{job_name}", job)
            for index, step in enumerate(steps):
                if isinstance(step, dict):
                    problems += _env_problems(f"{name}: jobs.{job_name}.steps[{index}]", step)
        env = workflow.get("env") if isinstance(workflow.get("env"), dict) else {}
        # GitHub hands env values to the process as strings; uv reads 1 and true as true.
        if runs_uv and str(env.get("UV_LOCKED")).strip().lower() not in {"1", "true"}:
            problems.append(f"{name}: env.UV_LOCKED is not set to 1")
        problems += [
            f"{name}: env.{key}" for key in sorted(map(str, env)) if key.startswith("UV_") and key != "UV_LOCKED"
        ]
    return problems


# -- the planted cases: each ACCEPT gives [], each REJECT exactly one label ----------------------------------

_BASE_TEXT = f"""\
on: push
env:
  UV_LOCKED: "1"
jobs:
  build:
    runs-on: ubuntu-latest
    env:
      PROBOS_EMBEDDINGS: local
    steps:
      - uses: actions/checkout@v7
      - name: Install uv
        uses: astral-sh/setup-uv@v5
        with:
          version: "{UV_PIN}"
      - name: Install dependencies
        run: uv sync --locked
  other:
    runs-on: ubuntu-latest
    steps:
      - run: echo this job runs no uv
"""
_UNQUOTED_TEXT = _BASE_TEXT.replace(f'version: "{UV_PIN}"', f"version: {UV_PIN}")
_BASE_JOBS = frozenset({("w.yml", "build")})
_SETUP = {"name": "Install uv", "uses": "astral-sh/setup-uv@v5", "with": {"version": UV_PIN}}
_ENV_LABEL = "w.yml: env.UV_LOCKED is not set to 1"
_PIN_LABEL = f"w.yml: jobs.build setup-uv with is not {{version: {UV_PIN}}}"
_UNDECLARED_LABEL = "w.yml: jobs.other runs setup-uv but is not declared"

Edit = Callable[[dict[str, Any]], Any]


def _target(workflows: dict[str, Any], path: tuple[str | int, ...]) -> Any:
    target: Any = workflows["w.yml"]
    for key in path:
        target = target[key]
    return target


def _set(*path: str | int, value: Any) -> Edit:
    def edit(workflows: dict[str, Any]) -> None:
        _target(workflows, path[:-1])[path[-1]] = copy.deepcopy(value)

    return edit


def _delete(*path: str | int) -> Edit:
    def edit(workflows: dict[str, Any]) -> None:
        del _target(workflows, path[:-1])[path[-1]]

    return edit


def _append_step(job: str, step: dict[str, Any]) -> Edit:
    def edit(workflows: dict[str, Any]) -> None:
        workflows["w.yml"]["jobs"][job]["steps"].append(copy.deepcopy(step))

    return edit


def _planted(edit: Edit | None, text: str = _BASE_TEXT) -> dict[str, Any]:
    workflows = {"w.yml": yaml.safe_load(text)}
    if edit is not None:
        edit(workflows)
    return workflows


ACCEPT = [
    pytest.param(None, _BASE_TEXT, id="base"),
    pytest.param(_set("env", "UV_LOCKED", value=1), _BASE_TEXT, id="uv-locked-int"),
    pytest.param(_set("env", "UV_LOCKED", value=True), _BASE_TEXT, id="uv-locked-true"),
    pytest.param(None, _UNQUOTED_TEXT, id="unquoted-pin"),
    pytest.param(
        lambda w: w.update({"docs.yml": {"jobs": {"deploy": {"steps": [{"run": "pip install mkdocs-material"}]}}}}),
        _BASE_TEXT,
        id="a-workflow-without-uv-needs-no-env",
    ),
    pytest.param(
        _set("jobs", "build", "steps", 2, "env", value={"ONNXRUNTIME_NODE_INSTALL_CUDA": "skip"}),
        _BASE_TEXT,
        id="step-env-without-a-uv-key",
    ),
    pytest.param(
        _set("jobs", "build", "steps", 1, "uses", value="Astral-SH/Setup-UV@v5"),
        _BASE_TEXT,
        id="action-name-in-another-case",
    ),
]

REJECT = [
    pytest.param(_delete("env"), [_ENV_LABEL], id="no-workflow-env"),
    pytest.param(_set("env", "UV_LOCKED", value="0"), [_ENV_LABEL], id="uv-locked-zero"),
    pytest.param(_set("env", "UV_LOCKED", value=False), [_ENV_LABEL], id="uv-locked-false"),
    pytest.param(_set("env", "UV_FROZEN", value="1"), ["w.yml: env.UV_FROZEN"], id="workflow-env-another-uv-key"),
    pytest.param(
        _set("jobs", "build", "env", "UV_LOCKED", value="0"), ["w.yml: jobs.build.env.UV_LOCKED"],
        id="job-env-overrides-the-lock",
    ),
    pytest.param(
        _set("jobs", "build", "env", value="${{ fromJSON(vars.BUILD_ENV) }}"),
        ["w.yml: jobs.build.env is not a mapping"],
        id="job-env-expression",
    ),
    pytest.param(
        _set("jobs", "build", "steps", 2, "env", value={"UV_NO_SYNC": "1"}),
        ["w.yml: jobs.build.steps[2].env.UV_NO_SYNC"],
        id="step-env-uv-key",
    ),
    pytest.param(_set("jobs", "build", "steps", 1, "with", "version", value="0.10.10"), [_PIN_LABEL], id="pin-changed"),
    pytest.param(_delete("jobs", "build", "steps", 1, "with"), [_PIN_LABEL], id="pin-removed"),
    pytest.param(
        _set("jobs", "build", "steps", 1, "with", "uv-file", value="uv.toml"), [_PIN_LABEL],
        id="version-chosen-by-file",
    ),
    pytest.param(
        _delete("jobs", "build", "steps", 1), ["w.yml: jobs.build has 0 setup-uv steps"],
        id="declared-job-without-setup-uv",
    ),
    pytest.param(_append_step("build", _SETUP), ["w.yml: jobs.build has 2 setup-uv steps"], id="two-setup-uv-steps"),
    pytest.param(_append_step("other", _SETUP), [_UNDECLARED_LABEL], id="undeclared-job"),
    pytest.param(
        _append_step("other", {**_SETUP, "uses": "ASTRAL-SH/SETUP-UV@v5"}), [_UNDECLARED_LABEL],
        id="undeclared-job-action-in-another-case",
    ),
    pytest.param(_delete("jobs", "build"), ["w.yml: jobs.build is declared but missing"], id="declared-job-missing"),
]


@pytest.mark.parametrize(("edit", "text"), ACCEPT)
def test_an_accepted_form_has_no_lock_problem(edit: Edit | None, text: str) -> None:
    workflows = _planted(edit, text)

    # Premise for unquoted-pin: YAML reads 0.10.9 (two dots) as a string, not a number.
    assert yaml.safe_load(text)["jobs"]["build"]["steps"][1]["with"]["version"] == UV_PIN
    assert lock_problems(workflows, _BASE_JOBS, UV_PIN) == []


@pytest.mark.parametrize(("edit", "expected"), REJECT)
def test_each_rejected_form_breaks_exactly_one_rule(edit: Edit, expected: list[str]) -> None:
    assert lock_problems(_planted(edit), _BASE_JOBS, UV_PIN) == expected


# -- the live workflows ---------------------------------------------------------------------------------------


def _job(file: str, job: str) -> dict[str, Any]:
    return load_workflows()[file]["jobs"][job]


def _step_named(job: dict[str, Any], name: str) -> dict[str, Any]:
    steps = [step for step in job["steps"] if step.get("name") == name]
    assert len(steps) == 1, [step.get("name") for step in job["steps"]]
    return steps[0]


def test_the_guard_reads_every_declared_workflow() -> None:
    workflows = load_workflows()

    assert {file for file, _ in UV_JOBS} <= set(workflows), sorted(workflows)
    assert all(isinstance(workflow, dict) and isinstance(workflow.get("jobs"), dict) for workflow in workflows.values())


def test_the_live_workflows_pass_the_lock_guard() -> None:
    assert lock_problems(load_workflows(), UV_JOBS, UV_PIN) == []


def test_ui_tests_installs_the_committed_lock() -> None:
    # The literal flag stays beside UV_LOCKED; tests/test_ci_shards.py pins the shard's line the same way.
    install = _step_named(_job("ci.yml", "ui-tests"), "Install backend test dependencies")

    assert install["run"] == "uv sync --locked --group dev --extra discovery --extra browser"


def test_discord_job_installs_the_discord_extra_from_the_lock() -> None:
    install = _step_named(_job("ci.yml", DISCORD_JOB), "Install dependencies")

    assert install["run"] == "uv sync --locked --group dev --extra discord"


def test_discord_job_runs_the_five_adapter_files_and_fails_on_a_skip() -> None:
    job = _job("ci.yml", DISCORD_JOB)
    steps = job["steps"]
    run = _step_named(job, "Run the Discord adapter tests")
    require = _step_named(job, "Require that every adapter test ran")
    tokens = shlex.split(run["run"])

    assert tokens[:5] == ["uv", "run", "python", "-m", "pytest"]
    assert [token for token in tokens if token.startswith("tests/")] == list(DISCORD_FILES)
    assert all((REPO_ROOT / path).is_file() for path in DISCORD_FILES)
    # Only pytest's own arguments: tokens[3] is python's -m (run a module), not pytest's marker flag.
    assert not [token for token in tokens[5:] if token.split("=", 1)[0] in SELECTION_FLAGS]
    assert tokens[tokens.index("--junitxml") + 1] == JUNIT
    assert shlex.split(require["run"]) == ["uv", "run", "python", "scripts/junit_require_all_ran.py", JUNIT]
    assert steps.index(run) < steps.index(require)
    assert "if" not in require  # it runs after a passing pytest; a failing one already fails the job


def test_discord_job_keeps_its_runner_timeout_and_network_free_embeddings() -> None:
    job = _job("ci.yml", DISCORD_JOB)

    assert job["runs-on"] == "ubuntu-latest"
    assert job["timeout-minutes"] == 15
    assert job["env"] == {"PROBOS_EMBEDDINGS": "local"}
    assert "continue-on-error" not in job and "if" not in job
```

### Section 6: F13, the ML-path workflow (`.github/workflows/ml-path.yml`)

**P-9** (`.github/workflows/ml-path.yml`, new)

CREATE: .github/workflows/ml-path.yml
```yaml
name: ML path

# #1905 C2b (BF-1008 F13): the ML path on the locked dependencies -- the embedding model ProbOS loads, the
# face-embedding models and huggingface-hub's download lock. The test shard cannot see it: ci.yml sets
# PROBOS_EMBEDDINGS=local, and no shard test loads a model. This runs scripts/ml_path_check.py when uv.lock or one
# of this workflow's own files changes, weekly, and by hand; it is not a required check. Pull requests and pushes
# restore the models from a cache; the weekly run downloads them fresh, so it also sees an upstream model change.
# tests/test_bf1008_c2_ml_path.py pins this file's shape; tests/test_bf1008_c2_ci_workflows.py its uv rules.
on:
  pull_request:
    branches: [main]
    paths:
      - 'uv.lock'
      - '.github/workflows/ml-path.yml'
      - 'scripts/ml_path_check.py'
      - 'scripts/ml_path_reference.json'
  push:
    branches: [main]
    paths:
      - 'uv.lock'
      - '.github/workflows/ml-path.yml'
      - 'scripts/ml_path_check.py'
      - 'scripts/ml_path_reference.json'
  schedule:
    - cron: '23 6 * * 1'
  workflow_dispatch:

permissions:
  contents: read

# The same lock rule as ci.yml (see the comment there).
env:
  UV_LOCKED: "1"

jobs:
  ml-path:
    runs-on: ubuntu-latest
    timeout-minutes: 30

    env:
      HF_HOME: ${{ github.workspace }}/.ml-cache/huggingface
      TORCH_HOME: ${{ github.workspace }}/.ml-cache/torch

    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install uv
        uses: astral-sh/setup-uv@v5
        with:
          version: "0.10.9"  # BF-1008 (#1881): the same uv as ci.yml's python-tests-shard; see the comment there
          # Off, so this job neither restores nor saves the setup-uv cache entry the CI uv jobs share; it requests
          # no extra, so its install differs from theirs. The lock guard permits this one input beside the pin.
          # setup-uv @ e58605a9b6da7c637471fab8847a5e5a6b8df081: README L454-456; src/cache/restore-cache.ts
          # L38-58; src/setup-uv.ts L57-58; src/save-cache.ts L18-19.
          enable-cache: false

      - name: Install dependencies
        run: uv sync --locked

      # Keyed on the script, which names the models; a new script version downloads them again.
      - name: Restore the model cache
        if: ${{ github.event_name != 'schedule' }}
        uses: actions/cache@v5
        with:
          path: .ml-cache
          key: ml-path-models-v1-${{ hashFiles('scripts/ml_path_check.py') }}

      - name: Fetch the models and check the download lock
        timeout-minutes: 10
        run: uv run python scripts/ml_path_check.py fetch --cache-root .ml-cache

      - name: Compare the vectors with the reference
        timeout-minutes: 10
        env:
          HF_HUB_OFFLINE: "1"
        run: uv run python scripts/ml_path_check.py check --out "${{ runner.temp }}/ml-path-vectors.json"

      - name: Upload the computed vectors
        if: ${{ !cancelled() }}
        uses: actions/upload-artifact@v7
        with:
          name: ml-path-vectors
          path: ${{ runner.temp }}/ml-path-vectors.json
          if-no-files-found: ignore
          retention-days: 7
```

**P-11** (`tests/test_bf1008_c2_ci_workflows.py`, C2a's guard learns the ML job and the cache-off input). Six pairs, applied in order. Each SEARCH matches once in the committed C2a file (`77494e40`, blob `f42242c9`, whose text equals P-6). Amendment 3 added P-11-1 and P-11-3 to P-11-6; P-11-2 is the original P-11.

**P-11-1** (`tests/test_bf1008_c2_ci_workflows.py`, the module docstring)

SEARCH:
```
key. Every ``astral-sh/setup-uv`` step's ``with`` is exactly the uv that wrote uv.lock, and the jobs that run
setup-uv are exactly ``UV_JOBS``, one step each. ``lock_problems`` reads parsed YAML only, never ``run`` text:
```
REPLACE:
```
key. Every ``astral-sh/setup-uv`` step's ``with`` is exactly the uv that wrote uv.lock, alone or with
``enable-cache: false``, which chooses neither the uv nor the lock (ml-path.yml sets it: setup-uv caches by
default, under one key for every uv job here). The jobs that run setup-uv are exactly ``UV_JOBS``, one step each.
``lock_problems`` reads parsed YAML only, never ``run`` text:
```

**P-11-2** (`tests/test_bf1008_c2_ci_workflows.py`, the declared jobs)

SEARCH:
```
    ("ci.yml", "discord-adapter-tests"),
})
```
REPLACE:
```
    ("ci.yml", "discord-adapter-tests"),
    ("ml-path.yml", "ml-path"),
})
```

**P-11-3** (`tests/test_bf1008_c2_ci_workflows.py`, `lock_problems`' docstring)

SEARCH:
```
    step; no other job has one; and every setup-uv step's ``with`` is exactly ``{version: pin}``.
    """
```
REPLACE:
```
    step; no other job has one; and every setup-uv step's ``with`` is exactly ``{version: pin}``, alone or with
    ``enable-cache: false`` (the label names only ``{version: pin}``).
    """
```

**P-11-4** (`tests/test_bf1008_c2_ci_workflows.py`, the `with` rule)

SEARCH:
```
            problems += [
                f"{name}: jobs.{job_name} setup-uv with is not {{version: {pin}}}"
                for step in setup
                if step.get("with") != {"version": pin}
            ]
```
REPLACE:
```
            # Exactly {version: pin}, or that plus enable-cache: false (ml-path.yml); the module docstring says why.
            problems += [
                f"{name}: jobs.{job_name} setup-uv with is not {{version: {pin}}}"
                for step in setup
                if step.get("with") not in ({"version": pin}, {"version": pin, "enable-cache": False})
            ]
```

**P-11-5** (`tests/test_bf1008_c2_ci_workflows.py`, the ACCEPT case)

SEARCH:
```
        id="action-name-in-another-case",
    ),
]
```
REPLACE:
```
        id="action-name-in-another-case",
    ),
    pytest.param(_set("jobs", "build", "steps", 1, "with", "enable-cache", value=False), _BASE_TEXT, id="cache-off"),
]
```

**P-11-6** (`tests/test_bf1008_c2_ci_workflows.py`, the two REJECT cases, after `version-chosen-by-file`)

SEARCH:
```
        id="version-chosen-by-file",
    ),
```
REPLACE:
```
        id="version-chosen-by-file",
    ),
    pytest.param(_set("jobs", "build", "steps", 1, "with", "enable-cache", value=True), [_PIN_LABEL], id="cache-on"),
    pytest.param(
        _set(
            "jobs", "build", "steps", 1, "with",
            value={"version": UV_PIN, "enable-cache": False, "uv-file": "uv.toml"},
        ),
        [_PIN_LABEL],
        id="cache-off-and-a-file",
    ),
```

Each new case breaks or keeps one rule: `cache-off` is the permitted pair; `cache-on` differs from it only in the cache value; `cache-off-and-a-file` is the permitted pair plus one input (the version-by-file loophole, which the allowance must not reopen). Every existing label and case is unchanged.

### Section 7: F13, the check script (`scripts/ml_path_check.py`)

**P-10** (`scripts/ml_path_check.py`, new)

CREATE: scripts/ml_path_check.py
```python
#!/usr/bin/env python3
"""#1905 C2b (BF-1008 residual finding F13): the ML path on the locked dependencies, outside the test shard.

The shard sets ``PROBOS_EMBEDDINGS=local`` (``.github/workflows/ci.yml``), so ProbOS's embedding function returns
none there and no CI test loads a model. ``.github/workflows/ml-path.yml`` runs this script instead:

    fetch [--cache-root DIR]   (online) load the embedding model through ``get_embedding_function`` and the face
        models through ``IdentityResolver``'s loader, so both land in the cache; download one small file of the
        embedding model into an empty cache through huggingface-hub, which takes its download lock (filelock); with
        ``--cache-root``, check that the cache stays within its size bound.
    check [--out FILE] [--reference FILE]   (offline in CI) compute the rows and compare each with the reference.
    write-reference [--reference FILE]   compute the rows and write the reference (once by the Builder; again only
        when a model changes on purpose).

Exit 0: every row and check holds. Exit 1: a row differs, the embedding function is a fallback, the lock check
fails or the cache is over its bound; an unexpected exception also exits 1, with its traceback. Exit 2: usage, or
the reference is missing, unreadable or malformed: not a file, not UTF-8, not JSON, nested deeper than the JSON
decoder reads, or a payload ``reference_problems`` refuses (every row value a finite float, as ``write-reference``
writes it).

Models (both are the vessel's own; this script adds none):
- ``sentence-transformers/multi-qa-MiniLM-L6-cos-v1`` (``probos.knowledge.embeddings._MODEL_NAME``): sentence-
  transformers fetches its ``model.safetensors`` (90,868,376 bytes), tokenizer and configs, about 92 MB.
- facenet-pytorch's MTCNN (``pnet.pt``, ``rnet.pt``, ``onet.pt``, inside the facenet-pytorch wheel) and
  InceptionResnetV1 ``vggface2`` (``20180402-114759-vggface2.pt``, from the facenet-pytorch v2.2.9 GitHub release,
  kept in ``$TORCH_HOME/checkpoints``).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import logging
import math
import platform
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

REFERENCE_PATH = REPO_ROOT / "scripts" / "ml_path_reference.json"
SCHEMA = 1
# The models production loads; tests/test_bf1008_c2_ml_path.py checks both names against the source.
EMBEDDING_MODEL = "multi-qa-MiniLM-L6-cos-v1"
EMBEDDING_REPO = f"sentence-transformers/{EMBEDDING_MODEL}"
EMBEDDING_BACKEND = "sentence_transformer"  # chromadb's SentenceTransformerEmbeddingFunction.name()
FACE_MODEL_ID = "facenet-pytorch-vggface2-1.0"
LOCK_PROBE_FILE = "config.json"
SENTENCES = (
    "The Captain reviews the duty roster before the watch changes.",
    "How does the ship's computer remember what the crew experienced?",
    "Engineering reports the warp core is stable at ninety percent.",
)
# NCHW synthetic inputs: MTCNN's PNet is fully convolutional, RNet takes 24x24 crops and ONet 48x48, and
# InceptionResnetV1 takes 160x160 faces.
FACE_INPUTS: dict[str, tuple[int, int, int, int]] = {
    "face:resnet": (1, 3, 160, 160),
    "face:pnet": (1, 3, 24, 24),
    "face:rnet": (1, 3, 24, 24),
    "face:onet": (1, 3, 48, 48),
}
EXPECTED_DIMS: dict[str, int] = {
    **{f"embedding:{index}": 384 for index in range(len(SENTENCES))},
    "face:resnet": 512,  # probos.perception.identity.EMBEDDING_DIM
    "face:pnet": 294,  # (4 + 2) x 7 x 7
    "face:rnet": 6,  # 4 + 2
    "face:onet": 16,  # 4 + 10 + 2
}
# A different model or a broken load moves these vectors far past both bounds; the same model on another
# platform is expected to stay well inside them (the pull request's Linux run against the Windows-made reference
# measures it). A row must satisfy both.
ATOL = 1e-3
MIN_COSINE = 0.999
CACHE_LIMIT_BYTES = 400 * 1024 * 1024
VERSION_PACKAGES = (
    "torch", "transformers", "sentence-transformers", "huggingface-hub", "filelock", "facenet-pytorch", "chromadb",
    "numpy",
)


@dataclass(frozen=True)
class RowResult:
    name: str
    expected_dim: int | None
    actual_dim: int | None
    max_abs_diff: float | None
    cosine: float | None
    problem: str | None


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def compare_rows(
    reference: Mapping[str, Sequence[float]],
    actual: Mapping[str, Sequence[float]],
    atol: float = ATOL,
    min_cosine: float = MIN_COSINE,
) -> list[RowResult]:
    """One result per row name in either mapping; ``problem`` is None when the row matches its reference."""
    results: list[RowResult] = []
    for name in sorted(set(reference) | set(actual)):
        ref, got = reference.get(name), actual.get(name)
        if got is None:
            results.append(RowResult(name, len(ref or []), None, None, None, "missing"))
            continue
        if ref is None:
            results.append(RowResult(name, None, len(got), None, None, "not in the reference"))
            continue
        if len(ref) != len(got):
            results.append(RowResult(name, len(ref), len(got), None, None, "dimension"))
            continue
        if not all(math.isfinite(value) for value in got):
            results.append(RowResult(name, len(ref), len(got), None, None, "not finite"))
            continue
        diff = max((abs(x - y) for x, y in zip(ref, got)), default=0.0)
        cosine = _cosine(ref, got)
        problem = "max_abs_diff" if diff > atol else "cosine" if cosine < min_cosine else None
        results.append(RowResult(name, len(ref), len(got), diff, cosine, problem))
    return results


def backend_problem(embedding_function: Any) -> str | None:
    """None when ``get_embedding_function()`` gave the sentence-transformers model production names, else why not.

    ``get_embedding_function`` falls back silently: to Chroma's default ONNX model, then to none (and at once to none
    under ``PROBOS_EMBEDDINGS=local``). A fallback must fail this job, not pass it with other vectors.
    """
    if embedding_function is None:
        return "get_embedding_function() returned None (PROBOS_EMBEDDINGS=local, or no model loaded)"
    name = embedding_function.name()
    if name != EMBEDDING_BACKEND:
        return f"the embedding function is {name!r}, not {EMBEDDING_BACKEND!r}"
    model = embedding_function.get_config().get("model_name")
    if model != EMBEDDING_MODEL:
        return f"the embedding model is {model!r}, not {EMBEDDING_MODEL!r}"
    return None


def cache_size(root: Path) -> int:
    """Bytes of the regular files under ``root``; symlinks (the hub cache's snapshot links) are not counted twice."""
    return sum(path.stat().st_size for path in root.rglob("*") if path.is_file() and not path.is_symlink())


def cache_size_problem(root: Path, limit: int = CACHE_LIMIT_BYTES) -> str | None:
    size = cache_size(root)
    return f"the model cache holds {size} bytes, over its {limit}-byte bound" if size > limit else None


def reference_problems(payload: Any) -> list[str]:
    """Every defect of a reference payload, as text; [] when it can be compared against.

    A row value must be a finite float: ``write-reference`` writes nothing else, and an integer can lie outside the
    float range (``math.isfinite`` raises ``OverflowError``) or overflow ``compare_rows``' sums of squares.
    """
    if not isinstance(payload, dict):
        return ["the reference is not a JSON object"]
    problems: list[str] = []
    expected = {
        "schema": SCHEMA,
        "embedding_model": EMBEDDING_MODEL,
        "face_model_id": FACE_MODEL_ID,
        "sentences": list(SENTENCES),
    }
    for key, value in expected.items():
        if payload.get(key) != value:
            problems.append(f"{key} is {payload.get(key)!r}, not {value!r}")
    generated = payload.get("generated_with")
    if not isinstance(generated, dict) or not isinstance(generated.get("packages"), dict):
        problems.append("generated_with.packages is missing")
    rows = payload.get("rows")
    if not isinstance(rows, dict):
        return [*problems, "rows is not an object"]
    problems += [f"rows.{name} is missing" for name in sorted(set(EXPECTED_DIMS) - set(rows))]
    problems += [f"rows.{name} is not expected" for name in sorted(set(rows) - set(EXPECTED_DIMS))]
    for name in sorted(set(rows) & set(EXPECTED_DIMS)):
        row = rows[name]
        if not isinstance(row, list) or len(row) != EXPECTED_DIMS[name]:
            problems.append(f"rows.{name} does not hold {EXPECTED_DIMS[name]} numbers")
        elif not all(isinstance(value, float) and math.isfinite(value) for value in row):
            problems.append(f"rows.{name} holds a value that is not a finite float")
    return problems


def synthetic_input(torch: Any, shape: tuple[int, ...]) -> Any:
    """A fixed NCHW tensor in [-1, 1], built from sin: no random generator that a torch release could change."""
    count = math.prod(shape)
    return torch.sin(torch.arange(count, dtype=torch.float32) * 0.37).reshape(shape)


def _flat(*tensors: Any) -> list[float]:
    return [float(value) for tensor in tensors for value in tensor.flatten().tolist()]


def load_models() -> tuple[Any, Any, Any]:
    """The embedding function and the face models, as the vessel loads them; ``RuntimeError`` on a fallback."""
    from probos.knowledge.embeddings import get_embedding_function
    from probos.perception.identity import IdentityResolver

    embedding_function = get_embedding_function()
    problem = backend_problem(embedding_function)
    if problem is not None:
        raise RuntimeError(problem)
    # The loader IdentityResolver itself calls (identity.py), so this job loads what the vessel loads. There is no
    # public accessor, and C2 changes no production code.
    mtcnn, resnet = IdentityResolver._load_models()
    return embedding_function, mtcnn, resnet


def compute_rows() -> dict[str, list[float]]:
    """Every reference row, computed on this machine."""
    import torch

    embedding_function, mtcnn, resnet = load_models()
    rows = {
        f"embedding:{index}": [float(value) for value in vector]
        for index, vector in enumerate(embedding_function(list(SENTENCES)))
    }
    with torch.no_grad():
        rows["face:resnet"] = _flat(resnet(synthetic_input(torch, FACE_INPUTS["face:resnet"])))
        rows["face:pnet"] = _flat(*mtcnn.pnet(synthetic_input(torch, FACE_INPUTS["face:pnet"])))
        rows["face:rnet"] = _flat(*mtcnn.rnet(synthetic_input(torch, FACE_INPUTS["face:rnet"])))
        rows["face:onet"] = _flat(*mtcnn.onet(synthetic_input(torch, FACE_INPUTS["face:onet"])))
    return rows


def package_versions() -> dict[str, str]:
    found: dict[str, str] = {}
    for name in VERSION_PACKAGES:
        try:
            found[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            found[name] = "absent"
    return found


def lock_problem() -> str | None:
    """Download one small file of the embedding model into an empty cache; None when it arrives intact.

    In an empty cache neither the blob nor its pointer exists, so ``hf_hub_download`` downloads under huggingface-hub's
    ``WeakFileLock`` (``file_download.py``), which takes filelock's ``FileLock``. The revision is the cached
    snapshot's, so the bytes must equal the cached copy.
    """
    from huggingface_hub import hf_hub_download, try_to_load_from_cache

    cached = try_to_load_from_cache(EMBEDDING_REPO, LOCK_PROBE_FILE)
    if not isinstance(cached, str):
        return f"{EMBEDDING_REPO}/{LOCK_PROBE_FILE} is not in the cache after the model load"
    revision = Path(cached).parent.name
    with tempfile.TemporaryDirectory(prefix="ml-path-lock-") as fresh:
        downloaded = Path(hf_hub_download(EMBEDDING_REPO, LOCK_PROBE_FILE, revision=revision, cache_dir=fresh))
        locks = Path(fresh) / ".locks" / f"models--{EMBEDDING_REPO.replace('/', '--')}"
        if not locks.is_dir():
            return f"no lock directory at {locks}: the download did not take huggingface-hub's lock path"
        if downloaded.read_bytes() != Path(cached).read_bytes():
            return f"the fresh {LOCK_PROBE_FILE} differs from the cached copy at revision {revision}"
    print(f"lock: downloaded {LOCK_PROBE_FILE} at {revision} into an empty cache through huggingface-hub's lock")
    return None


def _fetch(cache_root: Path | None) -> int:
    problems: list[str] = []
    try:
        load_models()
    except RuntimeError as exc:
        problems.append(str(exc))
    else:
        problem = lock_problem()
        if problem is not None:
            problems.append(problem)
    if cache_root is not None:
        print(f"cache: {cache_size(cache_root)} bytes under {cache_root} (limit {CACHE_LIMIT_BYTES})")
        problem = cache_size_problem(cache_root)
        if problem is not None:
            problems.append(problem)
    for problem in problems:
        print(f"ml-path: {problem}", file=sys.stderr)
    print(f"fetch: {'FAILED' if problems else 'ok'}")
    return 1 if problems else 0


def _number(value: float | None, spec: str) -> str:
    return "-" if value is None else format(value, spec)


def _check(reference_path: Path, out: Path | None) -> int:
    try:
        reference = json.loads(reference_path.read_text(encoding="utf-8"))
        problems = reference_problems(reference)
        if problems:
            raise ValueError("; ".join(problems))
    except (OSError, ValueError, RecursionError) as exc:  # RecursionError: JSON nested deeper than the decoder reads
        print(f"ml-path: the reference {reference_path} is unusable: {exc}", file=sys.stderr)
        return 2
    try:
        rows = compute_rows()
    except RuntimeError as exc:
        print(f"ml-path: {exc}", file=sys.stderr)
        return 1
    results = compare_rows(reference["rows"], rows)
    for result in results:
        print(
            f"{result.name:<12} dim={result.actual_dim} max_abs_diff={_number(result.max_abs_diff, '.3e')} "
            f"cosine={_number(result.cosine, '.7f')} {result.problem or 'ok'}"
        )
    made = reference["generated_with"]
    print(
        "reference made with: " + ", ".join(f"{k} {v}" for k, v in made["packages"].items())
        + f" on {made.get('platform')}"
    )
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "platform": platform.platform(),
            "packages": package_versions(),
            "results": [asdict(result) for result in results],
            "rows": rows,
        }
        out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    failed = [result.name for result in results if result.problem]
    print(f"check: {len(results) - len(failed)} of {len(results)} rows ok")
    return 1 if failed else 0


def _write_reference(path: Path) -> int:
    try:
        rows = compute_rows()
    except RuntimeError as exc:
        print(f"ml-path: {exc}", file=sys.stderr)
        return 1
    payload = {
        "schema": SCHEMA,
        "embedding_model": EMBEDDING_MODEL,
        "face_model_id": FACE_MODEL_ID,
        "sentences": list(SENTENCES),
        "generated_with": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "packages": package_versions(),
        },
        "rows": rows,
    }
    problems = reference_problems(payload)
    if problems:
        print("ml-path: the computed reference is malformed: " + "; ".join(problems), file=sys.stderr)
        return 1
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"write-reference: wrote {len(rows)} rows to {path}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the ML path on the installed dependencies (#1905 F13).")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch")
    fetch.add_argument("--cache-root", type=Path)
    check = commands.add_parser("check")
    check.add_argument("--out", type=Path)
    check.add_argument("--reference", type=Path, default=REFERENCE_PATH)
    write = commands.add_parser("write-reference")
    write.add_argument("--reference", type=Path, default=REFERENCE_PATH)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    print("packages: " + ", ".join(f"{k} {v}" for k, v in package_versions().items()))
    if args.command == "fetch":
        return _fetch(args.cache_root)
    if args.command == "check":
        return _check(args.reference, args.out)
    return _write_reference(args.reference)


if __name__ == "__main__":
    raise SystemExit(main())
```

### Section 8: F13, the tests that need no model (`tests/test_bf1008_c2_ml_path.py`)

**P-12** (`tests/test_bf1008_c2_ml_path.py`, new)

CREATE: tests/test_bf1008_c2_ml_path.py
```python
"""#1905 C2b (BF-1008 residual finding F13): the ML-path workflow and scripts/ml_path_check.py.

The workflow runs only on GitHub. These tests check its parsed shape, the committed reference and the script's
pure rules; they load no model and do not import torch.

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_ml_path.py -q -n 0
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
ML_YML = REPO_ROOT / ".github" / "workflows" / "ml-path.yml"
_SCRIPT = REPO_ROOT / "scripts" / "ml_path_check.py"
PATHS = ["uv.lock", ".github/workflows/ml-path.yml", "scripts/ml_path_check.py", "scripts/ml_path_reference.json"]


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_c2b_ml_path_check", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # a dataclass resolves its module through sys.modules
    spec.loader.exec_module(module)
    return module


ml = _load_script()


def _workflow() -> dict[str, Any]:
    return yaml.safe_load(ML_YML.read_text(encoding="utf-8"))


def _triggers(workflow: dict[str, Any]) -> dict[str, Any]:
    # PyYAML reads the bare key `on` as the boolean True (YAML 1.1); GitHub reads it as `on`.
    return workflow[True] if True in workflow else workflow["on"]


def _step_named(job: dict[str, Any], name: str) -> dict[str, Any]:
    steps = [step for step in job["steps"] if step.get("name") == name]
    assert len(steps) == 1, [step.get("name") for step in job["steps"]]
    return steps[0]


# -- the workflow ---------------------------------------------------------------------------------------------


def test_ml_path_workflow_runs_on_a_lock_change_its_own_files_weekly_and_by_hand() -> None:
    workflow = _workflow()
    on = _triggers(workflow)

    assert set(on) == {"pull_request", "push", "schedule", "workflow_dispatch"}
    for event in ("pull_request", "push"):
        assert on[event] == {"branches": ["main"], "paths": PATHS}
    assert ml.REFERENCE_PATH.relative_to(REPO_ROOT).as_posix() in PATHS
    [schedule] = on["schedule"]
    minute, hour, day, month, weekday = schedule["cron"].split()
    assert (day, month) == ("*", "*") and minute.isdigit() and hour.isdigit() and weekday.isdigit()
    assert workflow["permissions"] == {"contents": "read"}


def test_ml_path_job_loads_the_real_models_from_a_cache() -> None:
    workflow = _workflow()
    job = workflow["jobs"]["ml-path"]
    steps = job["steps"]
    cache = _step_named(job, "Restore the model cache")
    fetch = _step_named(job, "Fetch the models and check the download lock")
    check = _step_named(job, "Compare the vectors with the reference")
    upload = _step_named(job, "Upload the computed vectors")
    layers = [workflow.get("env") or {}, job.get("env") or {}, *[step.get("env") or {} for step in steps]]

    assert not [layer for layer in layers if "PROBOS_EMBEDDINGS" in layer]  # the shard's local switch stays off
    assert job["env"] == {
        "HF_HOME": "${{ github.workspace }}/.ml-cache/huggingface",
        "TORCH_HOME": "${{ github.workspace }}/.ml-cache/torch",
    }
    assert cache["uses"].split("@", 1)[0] == "actions/cache"
    assert cache["with"] == {"path": ".ml-cache", "key": "ml-path-models-v1-${{ hashFiles('scripts/ml_path_check.py') }}"}
    assert cache["if"] == "${{ github.event_name != 'schedule' }}"
    assert fetch["run"] == "uv run python scripts/ml_path_check.py fetch --cache-root .ml-cache"
    assert check["run"] == 'uv run python scripts/ml_path_check.py check --out "${{ runner.temp }}/ml-path-vectors.json"'
    assert check["env"] == {"HF_HUB_OFFLINE": "1"}
    assert steps.index(cache) < steps.index(fetch) < steps.index(check) < steps.index(upload)
    assert upload["if"] == "${{ !cancelled() }}"
    assert (job["timeout-minutes"], fetch["timeout-minutes"], check["timeout-minutes"]) == (30, 10, 10)
    assert "continue-on-error" not in job


def test_ml_path_installs_the_committed_lock() -> None:
    install = _step_named(_workflow()["jobs"]["ml-path"], "Install dependencies")

    assert install["run"] == "uv sync --locked"


def test_ml_path_keeps_out_of_the_uv_cache_the_ci_jobs_share() -> None:
    # ml-path.yml keeps out of the setup-uv cache entry the CI uv jobs share (#1905 C2b review round 1; setup-uv
    # @ e58605a9: README L454-456, src/setup-uv.ts L57-58, src/save-cache.ts L18-19).
    setup = _step_named(_workflow()["jobs"]["ml-path"], "Install uv")

    assert setup["with"]["enable-cache"] is False


# -- the reference --------------------------------------------------------------------------------------------


def test_the_reference_file_is_well_formed() -> None:
    assert ml.reference_problems(json.loads(ml.REFERENCE_PATH.read_text(encoding="utf-8"))) == []


def test_the_script_names_the_models_production_loads() -> None:
    from probos.knowledge.embeddings import get_embedding_model_name
    from probos.perception.identity import EMBEDDING_DIM, MODEL_ID

    assert ml.EMBEDDING_MODEL == get_embedding_model_name()
    assert ml.FACE_MODEL_ID == MODEL_ID
    assert ml.EXPECTED_DIMS["face:resnet"] == EMBEDDING_DIM


def _valid_reference() -> dict[str, Any]:
    return {
        "schema": ml.SCHEMA,
        "embedding_model": ml.EMBEDDING_MODEL,
        "face_model_id": ml.FACE_MODEL_ID,
        "sentences": list(ml.SENTENCES),
        "generated_with": {"packages": {}},
        "rows": {name: [0.5] * dim for name, dim in ml.EXPECTED_DIMS.items()},
    }


def _out_of_range(payload: dict[str, Any]) -> None:
    payload["rows"]["face:onet"][0] = 10**400  # an int outside the float range; 401 digits, under int()'s limit


def _reference_bytes(edit: Callable[[dict[str, Any]], Any]) -> bytes:
    payload = _valid_reference()
    edit(payload)
    return json.dumps(payload).encode("utf-8")


_TOO_DEEP = b"[" * 100_000 + b"]" * 100_000  # deeper than the JSON decoder reads


def test_a_valid_reference_has_no_problem() -> None:
    assert ml.reference_problems(_valid_reference()) == []


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        pytest.param(lambda p: p["rows"].pop("face:onet"), "rows.face:onet is missing", id="missing-row"),
        pytest.param(
            lambda p: p["rows"].__setitem__("face:resnet", [0.5] * 511),
            "rows.face:resnet does not hold 512 numbers",
            id="wrong-dimension",
        ),
        pytest.param(
            lambda p: p.__setitem__("embedding_model", "all-MiniLM-L6-v2"),
            "embedding_model is 'all-MiniLM-L6-v2', not 'multi-qa-MiniLM-L6-cos-v1'",
            id="another-model",
        ),
        # Amendment 3: one case for each rule that had none.
        pytest.param(
            lambda p: p.__setitem__("schema", ml.SCHEMA + 1), f"schema is {ml.SCHEMA + 1}, not {ml.SCHEMA!r}",
            id="another-schema",
        ),
        pytest.param(
            lambda p: p.__setitem__("face_model_id", "facenet-pytorch-casia-webface-1.0"),
            f"face_model_id is 'facenet-pytorch-casia-webface-1.0', not {ml.FACE_MODEL_ID!r}",
            id="another-face-model",
        ),
        pytest.param(
            lambda p: p.__setitem__("sentences", p["sentences"][:2]),
            f"sentences is {list(ml.SENTENCES)[:2]!r}, not {list(ml.SENTENCES)!r}",
            id="another-sentence",
        ),
        pytest.param(
            lambda p: p.__setitem__("generated_with", {}), "generated_with.packages is missing", id="no-packages"
        ),
        pytest.param(lambda p: p.__setitem__("rows", []), "rows is not an object", id="rows-not-an-object"),
        pytest.param(
            lambda p: p["rows"].__setitem__("face:extra", [0.5]), "rows.face:extra is not expected", id="unexpected-row"
        ),
        pytest.param(
            _out_of_range, "rows.face:onet holds a value that is not a finite float", id="out-of-range-integer"
        ),
        pytest.param(
            lambda p: p["rows"]["face:onet"].__setitem__(0, float("inf")),
            "rows.face:onet holds a value that is not a finite float",
            id="infinity",
        ),
    ],
)
def test_reference_problems_names_one_defect(edit: Callable[[dict[str, Any]], Any], expected: str) -> None:
    payload = _valid_reference()
    edit(payload)

    assert ml.reference_problems(payload) == [expected]


def test_reference_problems_refuses_a_payload_that_is_not_an_object() -> None:
    assert ml.reference_problems([]) == ["the reference is not a JSON object"]


def test_the_unusable_references_reach_the_exceptions_check_must_catch() -> None:
    # Premises of [too-deep] and [out-of-range-integer] below (rows C2-M31 and C2-M29): the JSON decoder raises
    # RecursionError on the first; the second comes back from JSON as an int that float() (and so math.isfinite)
    # cannot convert.
    with pytest.raises(RecursionError):
        json.loads(_TOO_DEEP)
    value = json.loads(_reference_bytes(_out_of_range))["rows"]["face:onet"][0]
    assert type(value) is int
    with pytest.raises(OverflowError):
        float(value)


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(None, id="missing"),
        pytest.param(b"\xff", id="not-utf8"),
        pytest.param(b"not json", id="not-json"),
        pytest.param(_TOO_DEEP, id="too-deep"),
        pytest.param(b"[]", id="not-an-object"),
        pytest.param(_reference_bytes(_out_of_range), id="out-of-range-integer"),
    ],
)
def test_check_exits_2_on_an_unusable_reference(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes | None
) -> None:
    reference = tmp_path / "reference.json"
    if content is not None:
        reference.write_bytes(content)

    # check reads the reference before it loads any model, so no case here imports torch.
    assert ml.main(["check", "--reference", str(reference)]) == 2
    assert f"the reference {reference} is unusable" in capsys.readouterr().err


# -- the comparison -------------------------------------------------------------------------------------------


def test_compare_accepts_identical_rows() -> None:
    rows = {"a": [0.6, 0.8], "b": [1.0]}

    assert [result.problem for result in ml.compare_rows(rows, rows)] == [None, None]


def test_compare_accepts_a_platform_sized_drift() -> None:
    [result] = ml.compare_rows({"a": [0.6, 0.8, 0.0]}, {"a": [0.6 + 1e-6, 0.8 - 1e-6, 1e-6]})

    assert result.problem is None and result.max_abs_diff < 1e-5 and result.cosine > 0.9999


@pytest.mark.parametrize(
    ("reference", "actual", "problem"),
    [
        pytest.param({"a": [1.0]}, {}, "missing", id="missing"),
        pytest.param({}, {"a": [1.0]}, "not in the reference", id="unexpected"),
        pytest.param({"a": [1.0, 0.0]}, {"a": [1.0]}, "dimension", id="dimension"),
        pytest.param({"a": [1.0, 0.0]}, {"a": [float("nan"), 0.0]}, "not finite", id="not-finite"),
        pytest.param({"a": [1.0, 0.0]}, {"a": [1.01, 0.0]}, "max_abs_diff", id="max-abs-diff"),
        pytest.param({"a": [1e-4, 0.0]}, {"a": [0.0, 1e-4]}, "cosine", id="cosine"),
    ],
)
def test_compare_refuses(
    reference: dict[str, list[float]], actual: dict[str, list[float]], problem: str
) -> None:
    assert [result.problem for result in ml.compare_rows(reference, actual)] == [problem]


# -- the backend rule and the cache bound ---------------------------------------------------------------------


class _FakeFunction:
    def __init__(self, name: str, model: str) -> None:
        self._name, self._model = name, model

    def name(self) -> str:
        return self._name

    def get_config(self) -> dict[str, Any]:
        return {"model_name": self._model}


@pytest.mark.parametrize(
    ("function", "accepted"),
    [
        pytest.param(None, False, id="none"),
        pytest.param("local-hash", False, id="local-hash"),
        pytest.param(_FakeFunction("default", "all-MiniLM-L6-v2"), False, id="chroma-default"),
        pytest.param(_FakeFunction("sentence_transformer", "all-MiniLM-L6-v2"), False, id="another-model"),
        # The production model behind another backend: only the name rule refuses it (C2-M25).
        pytest.param(_FakeFunction("default", "multi-qa-MiniLM-L6-cos-v1"), False, id="another-backend"),
        pytest.param(_FakeFunction("sentence_transformer", "multi-qa-MiniLM-L6-cos-v1"), True, id="production-model"),
    ],
)
def test_backend_rule(function: Any, accepted: bool) -> None:
    if function == "local-hash":
        from probos.knowledge.embeddings import LocalHashEmbeddingFunction

        function = LocalHashEmbeddingFunction()

    assert (ml.backend_problem(function) is None) is accepted


@pytest.mark.parametrize(("limit", "refused"), [(100, False), (5, True)], ids=["under", "over"])
def test_cache_bound(tmp_path: Path, limit: int, refused: bool) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "w.bin").write_bytes(b"0123456789")

    assert ml.cache_size(tmp_path) == 10
    assert (ml.cache_size_problem(tmp_path, limit) is not None) is refused
```

## 6. Tests (named), probes and the focused commands

| File | Tests | Count |
|---|---|---|
| `tests/test_bf1008_c2_ci_workflows.py` (C2a; P-11 in C2b) | `test_an_accepted_form_has_no_lock_problem` x8 (`cache-off` added by P-11-5), `test_each_rejected_form_breaks_exactly_one_rule` x17 (`cache-on`, `cache-off-and-a-file` added by P-11-6), `test_the_guard_reads_every_declared_workflow`, `test_the_live_workflows_pass_the_lock_guard`, `test_ui_tests_installs_the_committed_lock`, `test_discord_job_installs_the_discord_extra_from_the_lock`, `test_discord_job_runs_the_five_adapter_files_and_fails_on_a_skip`, `test_discord_job_keeps_its_runner_timeout_and_network_free_embeddings` | 31 (28 at C2a) |
| `tests/test_bf1008_c2_junit_require_all_ran.py` (C2a) | accepts, refuses a skip, refuses an empty run, sums every testsuite, unreadable x6 (`missing`, `malformed`, `unknown-encoding`, `root-not-junit`, `no-testsuite`, `absent-counter`), a counter that is not a count x9 (`negative-tests`, `balanced-negative-pair`, `negative-skipped`, `empty`, `whitespace`, `plus-sign`, `underscore`, `not-an-integer`, `non-ascii-digit`) | 19 |
| `tests/test_bf1008_c2_ml_path.py` (C2b) | workflow 4 (amendment 3: `test_ml_path_keeps_out_of_the_uv_cache_the_ci_jobs_share`); reference well-formed 1; production names 1; valid reference 1; one defect x11 (amendment 3: `another-schema`, `another-face-model`, `another-sentence`, `no-packages`, `rows-not-an-object`, `unexpected-row`, `out-of-range-integer`, `infinity`); not an object 1; the premises of the escaping exceptions 1; `test_check_exits_2_on_an_unusable_reference` x6 (`missing`, `not-utf8`, `not-json`, `too-deep`, `not-an-object`, `out-of-range-integer`); compare accepts 2; compare refuses x6; backend rule x6 (`another-backend` added); cache bound x2 | 42 |

At the base, `test_the_live_workflows_pass_the_lock_guard` would fail by reading: `ci.yml` has no workflow env (`env.UV_LOCKED is not set to 1`), and the discord job is declared but missing.

**C2a focused command** (Builder at C2a-2; orchestrator on the C2a candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_ci_workflows.py tests/test_bf1008_c2_junit_require_all_ran.py tests/test_ci_shards.py tests/test_bf1008_dependabot_config.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```
Expected: all pass. `tests/test_ci_shards.py` is `ci.yml`'s other guard, and its counts do not change. `tests/test_ad1184_ad_ledger.py` checks the regenerated ledger pair.

**C2b (frozen batch) focused command:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_ci_workflows.py tests/test_bf1008_c2_junit_require_all_ran.py tests/test_bf1008_c2_ml_path.py tests/test_ci_shards.py tests/test_bf1008_dependabot_config.py tests/test_bf657_local_embedding_fallback.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```
`tests/test_bf657_local_embedding_fallback.py` covers the embeddings module the script reads.

**Probe B1 and the Windows witnesses** (Builder, C2b; record each command's last lines in the report):
- **B1.** `d:/ProbOS/.venv/Scripts/python.exe -c "import importlib.metadata as m; print({n: m.version(n) for n in ('torch','transformers','sentence-transformers','huggingface-hub','filelock','facenet-pytorch','chromadb','numpy')})"`. The lock holds torch 2.13.0, transformers 5.10.4, sentence-transformers 5.6.0, huggingface-hub 1.13.0, filelock 4.2.1, facenet-pytorch 2.5.3, chromadb 1.5.8 and numpy 2.5.1 (section 13). A difference is recorded, not a stop: the reference is a known-good from the vessel's interpreter, and the Linux run under the lock must agree with it within tolerance.
- **W1.** `... scripts/ml_path_check.py write-reference`: exit 0, `write-reference: wrote 7 rows to ...` (step C2b-3).
- **W2.** `... scripts/ml_path_check.py check`: exit 0. Expect seven `ok` rows (on the generating machine, `max_abs_diff` should be 0.000e+00), then `check: 7 of 7 rows ok`.
- **W3.** Copy the reference to a scratch file outside the worktree, add 0.01 to the first value of `face:onet` (`rows["face:onet"][0]`: the payload's keys are `schema`, `embedding_model`, `face_model_id`, `sentences`, `generated_with` and `rows`), then run `... check --reference <copy>`: exit 1, the `face:onet` row ends `max_abs_diff`, `check: 6 of 7 rows ok`.
- **W4.** `$env:PROBOS_EMBEDDINGS='local'; ... check` (then remove the variable): exit 1, stderr `ml-path: get_embedding_function() returned None ...`.
- **W5.** `... scripts/ml_path_check.py fetch`: exit 0, a `lock: downloaded config.json at <sha> ...` line, then `fetch: ok` (needs network).

## 7. Mutation rows

The Architect did not run these (a drafting call, no pytest). Mutate one place, keeping a `.mutbak`; run the named test file(s); restore. **One campaign of record per slice:** record the sha256 of the slice's files first (C2a: `ci.yml`, `test_ci_shards.py`, the script and the two new test files; C2b: `ml-path.yml`, the script, the reference, `tests/test_bf1008_c2_ml_path.py`, `tests/test_bf1008_c2_ci_workflows.py`). If the committed files match, the orchestrator does not repeat it.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| C2-M0 | none | all pass (C2a as committed: 28, 19; after C2b and amendment 3: 31, 19, 42) |
| C2-M1 | `ci.yml` ui-tests: `uv sync --locked --group dev ...` -> `uv sync --group dev ...` | `test_ui_tests_installs_the_committed_lock` |
| C2-M2 | `ci.yml`: delete the workflow-level `env:` and `UV_LOCKED` lines | `test_the_live_workflows_pass_the_lock_guard` |
| C2-M3 | `ci.yml`: `UV_LOCKED: "1"` -> `UV_LOCKED: "0"` | live guard |
| C2-M4 | `ci.yml` ui-tests: `version: "0.10.9"` -> `version: "0.10.10"` | live guard |
| C2-M5 | `ci.yml` shard: delete the setup-uv step's `with:` block (with its comment and `version`) | live guard |
| C2-M6 | `ci.yml` ui-tests job `env`: add `UV_LOCKED: "0"` | live guard |
| C2-M7 | `ci.yml` discord job: delete its `Install uv` step | live guard (`has 0 setup-uv steps`) |
| C2-M8 | `ci.yml` discord install: drop `--extra discord` | `test_discord_job_installs_the_discord_extra_from_the_lock` |
| C2-M9 | `ci.yml` discord pytest: delete the `tests/test_ad472_channel_adapters.py` line | `test_discord_job_runs_the_five_adapter_files_and_fails_on_a_skip` |
| C2-M10 | `ci.yml`: delete the `Require that every adapter test ran` step | the same test |
| C2-M10a | `ci.yml` discord pytest: `uv run python -m pytest -n auto -q --tb=short` -> `uv run python -m pytest -n auto -q --tb=short -m "not slow"` | the same test (its selection-flag assertion over `tokens[5:]`) |
| C2-M11 | guard `_is_setup_uv`: drop `.casefold()` | ACCEPT `action-name-in-another-case`, REJECT `undeclared-job-action-in-another-case` |
| C2-M12 | guard: delete the `for index, step in enumerate(steps)` loop | REJECT `step-env-uv-key` |
| C2-M13 | guard (after P-11-4): `step.get("with") not in ({"version": pin}, {"version": pin, "enable-cache": False})` -> `(step.get("with") or {}).get("version") != pin` (amendment 3 restates it on the new line; it was the same mutant of `step.get("with") != {"version": pin}`) | REJECT `version-chosen-by-file` (also `cache-on`, `cache-off-and-a-file`) |
| C2-M13a | guard: the condition -> `step.get("with") not in ({"version": pin},)` (a one-element tuple: the allowance gone, nothing else; amendment 3 follow-up, was "delete `, {"version": pin, "enable-cache": False}`", which leaves a dict, not a tuple, and fails 23 tests) | ACCEPT `cache-off`; the live guard (`ml-path.yml`) |
| C2-M13b | guard: the condition -> `{key: value for key, value in (step.get("with") or {}).items() if key != "enable-cache"} != {"version": pin}` (any cache value accepted) | REJECT `cache-on` alone |
| C2-M13c | guard: the condition -> `step.get("with") != {"version": pin} and (step.get("with") or {}).get("enable-cache") is not False` (no pin check while the cache is off) | REJECT `cache-off-and-a-file` alone |
| C2-M14 | junit script: `if totals.skipped:` -> `if False:` | `test_junit_gate_refuses_a_skip` |
| C2-M15 | junit script: `suites = list(root.iter("testsuite"))` -> `suites = list(root.iter("testsuite"))[:1]` | `test_junit_gate_sums_every_testsuite` |
| C2-M16 | junit script: `if totals.tests == 0:` -> `if False:` | `test_junit_gate_refuses_an_empty_run` |
| C2-M16a | junit script `_count`: `if raw is None or not (raw.isascii() and raw.isdigit()):` -> `if raw is None:` | `test_junit_gate_refuses_a_counter_that_is_not_a_count[negative-tests]`, `[balanced-negative-pair]`, `[whitespace]`, `[plus-sign]`, `[underscore]` (exit 0), `[negative-skipped]` (exit 1), `[empty]`, `[not-an-integer]` (exit 2 from `int()`, whose message names no file) |
| C2-M16b | junit script `_count`: drop `raw.isascii() and ` | `test_junit_gate_refuses_a_counter_that_is_not_a_count[non-ascii-digit]` (`int(chr(0xFF15))`, FULLWIDTH DIGIT FIVE, is 5, so exit 0) |
| C2-M16c | junit script `_count`: `raw = suite.get(key)` -> `raw = suite.get(key, "0")` | `test_junit_gate_reports_an_unreadable_report[absent-counter]` (`skipped` read as 0, exit 0) |
| C2-M16d | junit script: `except (OSError, ET.ParseError, LookupError) as exc:` -> `except (OSError, ET.ParseError) as exc:` | `test_junit_gate_reports_an_unreadable_report[unknown-encoding]` (`LookupError` escapes `main`) |
| C2-M16e | junit script: delete the `if root.tag not in {"testsuite", "testsuites"}:` check and its `raise` | `test_junit_gate_reports_an_unreadable_report[root-not-junit]` (the nested suite is read, exit 0) |
| C2-M16f | junit script: delete the `if not suites:` check and its `raise` | `test_junit_gate_reports_an_unreadable_report[no-testsuite]` (the sum is 0, exit 1) |
| C2-M17 | `ml-path.yml`: delete `- 'uv.lock'` under `pull_request` | `test_ml_path_workflow_runs_on_a_lock_change_its_own_files_weekly_and_by_hand` |
| C2-M18 | `ml-path.yml`: delete the `schedule` trigger | the same test |
| C2-M19 | `ml-path.yml` job `env`: add `PROBOS_EMBEDDINGS: local` | `test_ml_path_job_loads_the_real_models_from_a_cache` |
| C2-M19a | `ml-path.yml` workflow-level `env`: add `PROBOS_EMBEDDINGS: local` beside `UV_LOCKED` | `test_ml_path_job_loads_the_real_models_from_a_cache` (its env-layer assertion alone: the job-env equality that also kills C2-M19 does not read the workflow layer) |
| C2-M20 | `ml-path.yml`: `version: "0.10.9"` -> `version: "0.11.0"` | live guard (after P-11) |
| C2-M21 | `ml-path.yml`: `uv sync --locked` -> `uv sync` | `test_ml_path_installs_the_committed_lock` |
| C2-M21a | `ml-path.yml`: delete the `enable-cache: false` line (and its comment) | `test_ml_path_keeps_out_of_the_uv_cache_the_ci_jobs_share` alone (the guard accepts `{version: pin}`) |
| C2-M22 | script: `else "cosine" if cosine < min_cosine` -> `else "cosine" if False` | `test_compare_refuses[cosine]` |
| C2-M23 | script: the `if got is None:` branch's `continue` path removed (delete the branch) | `test_compare_refuses[missing]` (TypeError, or not `missing`) |
| C2-M24 | script: `"max_abs_diff" if diff > atol` -> `"max_abs_diff" if False` | `test_compare_refuses[max-abs-diff]` |
| C2-M25 | script `backend_problem`: delete the `if name != EMBEDDING_BACKEND:` check | `test_backend_rule[another-backend]` (amendment 2; `[local-hash]` and `[chroma-default]` also carry a wrong model, so they cannot kill it) |
| C2-M25a | script `backend_problem`: delete the `if model != EMBEDDING_MODEL:` check | `test_backend_rule[another-model]` (the only case with the right name and a wrong model) |
| C2-M26 | script: `EMBEDDING_MODEL = "multi-qa-MiniLM-L6-cos-v1"` -> `"all-MiniLM-L6-v2"` | `test_the_script_names_the_models_production_loads`, `test_the_reference_file_is_well_formed`, `test_backend_rule[production-model]` |
| C2-M27 | script: `if size > limit` -> `if False` | `test_cache_bound[over]` |
| C2-M28 | reference JSON: delete the `face:onet` row | `test_the_reference_file_is_well_formed` |
| C2-M29 | script `reference_problems`: `isinstance(value, float) and math.isfinite(value)` -> `isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)` (amendment 2's rule) | `test_reference_problems_names_one_defect[out-of-range-integer]` (`OverflowError`), `test_check_exits_2_on_an_unusable_reference[out-of-range-integer]` (the traceback escapes `main`) |
| C2-M30 | script `reference_problems`: `isinstance(value, float) and math.isfinite(value)` -> `isinstance(value, float)` | `test_reference_problems_names_one_defect[infinity]` |
| C2-M31 | script `_check`: `except (OSError, ValueError, RecursionError) as exc:` -> `except (OSError, ValueError) as exc:` | `test_check_exits_2_on_an_unusable_reference[too-deep]` |
| C2-M32 | script `reference_problems`: delete `"schema": SCHEMA,` from `expected` | `test_reference_problems_names_one_defect[another-schema]` |
| C2-M33 | script `reference_problems`: delete `"face_model_id": FACE_MODEL_ID,` from `expected` | `[another-face-model]` |
| C2-M34 | script `reference_problems`: delete `"sentences": list(SENTENCES),` from `expected` | `[another-sentence]` |
| C2-M35 | script `reference_problems`: delete the `generated_with` check (its `if` and `append`) | `[no-packages]` |
| C2-M36 | script `reference_problems`: delete `if not isinstance(rows, dict):` and its `return` | `[rows-not-an-object]` (seven `is missing` labels instead) |
| C2-M37 | script `reference_problems`: delete the `is not expected` line | `[unexpected-row]` |
| C2-M38 | script `reference_problems`: delete `if not isinstance(payload, dict):` and its `return` | `test_reference_problems_refuses_a_payload_that_is_not_an_object` (`AttributeError`), `test_check_exits_2_on_an_unusable_reference[not-an-object]` |

Not a row: the vector comparison against real models (W2 and W3 are its local witnesses; the PR's Linux run is its proof). Also not a row: YAML comment edits, which the guard deliberately ignores.

**After amendment 2 (2026-12-02): what reruns and what stands.** Amendment 2 changes `scripts/junit_require_all_ran.py` (P-4), `tests/test_bf1008_c2_junit_require_all_ran.py` (P-5) and `tests/test_bf1008_c2_ml_path.py` (P-12, one added case). `ci.yml`, `test_ci_shards.py`, `tests/test_bf1008_c2_ci_workflows.py`, `ml-path.yml`, `scripts/ml_path_check.py` and the reference do not change. A row whose mutated file and named killer are both unchanged stands: tests were only added, and an added test cannot turn a killed mutant into a survivor.
- **C2a. Stand:** C2-M1 to C2-M13 and C2-M10a, if the recorded sha256 of `ci.yml`, `test_ci_shards.py` and the guard file match the amended candidate. **Rerun** on the amended script and test file: C2-M0, C2-M14, C2-M15, C2-M16. **New:** C2-M16a to C2-M16f.
- **C2b. Stand:** C2-M17 to C2-M24 and C2-M26 to C2-M28, if the recorded sha256 of `ml-path.yml`, the script, the reference and the guard file match. **Rerun:** C2-M0 and C2-M25 (with `[another-backend]`). **New:** C2-M19a, C2-M25a.

**After amendment 3 (2026-12-02): what reruns and what stands.** Amendment 3 changes `ml-path.yml` (P-9), `scripts/ml_path_check.py` (P-10), `tests/test_bf1008_c2_ml_path.py` (P-12) and the guard file through P-11 (C2b's edit of C2a's committed file). `ci.yml`, `tests/test_ci_shards.py`, `scripts/junit_require_all_ran.py`, its test and the reference JSON do not change. The rule: a row reruns when its mutated file, its killer's file or the code its killer calls changes; otherwise it stands.
- **Stand:** C2-M1 to C2-M3, C2-M6 to C2-M10 and C2-M10a (`ci.yml` is unchanged, and their killers read rules P-11 leaves alone: the install-line and discord tests, and the live guard's env, step-count and declared-job rules); C2-M14 to C2-M16 and C2-M16a to C2-M16f (the JUnit script and its test are unchanged).
- **Lane G** (the guard file; mutates `ci.yml` or the guard; runs `tests/test_bf1008_c2_ci_workflows.py`): **rerun** C2-M0 (31), C2-M4 and C2-M5 (the live guard's `with` rule changed), C2-M11 and C2-M12 (their file changed), C2-M13 (restated); **new** C2-M13a, C2-M13b, C2-M13c.
- **Lane Y** (mutates `ml-path.yml`; runs the guard file and `tests/test_bf1008_c2_ml_path.py`): **rerun** C2-M0, C2-M17 to C2-M21 and C2-M19a (their file changed); **new** C2-M21a.
- **Lane S** (mutates the script or the reference; runs `tests/test_bf1008_c2_ml_path.py`): **rerun** C2-M0 (42), C2-M22 to C2-M28 and C2-M25a (the script or the killers' file changed; C2-M28's killer calls the changed `reference_problems`); **new** C2-M29 to C2-M38.
- Lane G reads the live `ml-path.yml` (`test_the_live_workflows_pass_the_lock_guard`), so lanes G and Y never mutate in the same worktree at the same time: separate worktrees, or one after the other. Record each lane's file sha256 first; the result is the campaign of record for amendment 3's candidate.

## 8. Gate, CI evidence and completion (C2a + C2b, one batch)

The orchestrator runs every step, after both slices are reviewed and committed and `main` (with B3a and B3b) is merged in.

1. **One broad gate, without a flag:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1008-c2 --receipt logs/gates/bf-1008-c2.receipt.json`, with the worker count from the **Gate workers** rule in `.github/agents/orchestrator.agent.md`, recorded in the gate report. Accept only exit 0, a valid receipt, `failed_nodeids == []` and `tested_tree` equal to `git rev-parse HEAD^{tree}`. **Measure after it:**
   - the wall time;
   - that the three new files collected 31, 19 and 42;
   - that the skip total did not grow because of C2 (none of the 92 new tests skips).
   The Windows gate proves the guards, the YAML parse and the script's pure rules. It cannot run a workflow.
2. **Push one PR:** title `#1905 C2: CI lock guard, discord-extra job, ML-path workflow (Refs #1905)`, with no release word in the title or body, and no path containing those letters.
3. **Read the PR's CI before merging.** Linux is the proof for the jobs. Both new checks start on the PR by themselves: `ci.yml` has no path filter, and the PR adds `.github/workflows/ml-path.yml`, which matches `ml-path.yml`'s own `pull_request` paths. Do not rely on `workflow_dispatch` before the merge: GitHub dispatches only workflows already on the default branch.
   - `gh pr checks <PR>`: every check passes, including `discord-adapter-tests` and `ml-path`, and the existing `python-tests-shard (1..3)`, `python-tests`, `desktop-tests` and `ui-tests` (UV_LOCKED now applies to them).
   - `gh run list --workflow ml-path.yml --branch <head-branch> --limit 1 --json databaseId,conclusion,headSha`: `conclusion` `success`, and `headSha` equals the PR head.
   - `gh run view <ci-run-id> --log` (the `discord-adapter-tests` job): a `discord.py 2.7.1 aiohttp 3.14.4` line, then `junit: 154 tests, 0 skipped, 0 failures, 0 errors`. A different count with 0 skipped is acceptable if every test passed; record it.
   - `gh run view <ml-run-id> --log`:
     - `packages:` with the locked versions;
     - `lock: downloaded config.json at <sha> ...`;
     - `cache: <N> bytes ... (limit 419430400)`, then `fetch: ok`;
     - seven rows ending `ok`, with their `max_abs_diff` and `cosine`;
     - `check: 7 of 7 rows ok`.
   Record on #1905: both run URLs, the junit line, the seven rows' largest `max_abs_diff` and smallest `cosine` (the measured Windows-to-Linux difference), the cache size and each new job's duration.
4. **If a new job is red on Linux for a reason the Windows gate could not see**, do not merge, and do not add `continue-on-error`.
   - **Network.** A Hugging Face or GitHub-release download fails: rerun the failed job once (`gh run rerun <id> --failed`). A second network failure is reported, and the PR waits.
   - **Discord job.** A collection error or a failing test is brought to the Architect with the log. A missing module the job needs means a repair round to the install line (the install-line test changes with it). A real adapter defect under the locked discord.py or aiohttp is triaged as a repair inside C2 if it is local to the adapter and small, otherwise as its own BF.
   - **ML job, reference rows.** Bring the table to the Architect. If every failing row fails by a small margin (`max_abs_diff <= 1e-2` and `cosine >= 0.99`), it reads as a cross-platform numeric difference. The Architect decides between regenerating the reference from the run's `ml-path-vectors` artifact (the Windows rows stay recorded in the PR) and another remedy. The Builder never loosens `ATOL` or `MIN_COSINE` on its own. A gross miss (`cosine < 0.99`, or a `dimension` or `missing` row) is a real finding.
   - **Fallback or lock.** `get_embedding_function() returned None`, another backend, or a lock-check failure: a real finding, to the Architect.
   - **Any repair** is a new candidate: Diff Review of the delta, a new gate (a change after the gate invalidates it), and a new PR CI read.
5. **After the merge:**
   - `gh run list --workflow ml-path.yml --branch main --event push --limit 1 --json databaseId,conclusion,headSha`: `success` on the merge commit. This run fills the cache on `main`'s scope.
   - `gh run list --workflow CI --branch main --limit 1`: `success`.
   - Then tick F1, F10 and F13 on #1905, each with a sub-bullet in the body's style: PR, merge commit, the CI evidence above, and the section 15 notes. Do not wait for the first weekly run; record its date (the next Monday, 06:23 UTC) as the next check to read.
   - Tick nothing else. **Left open on #1905 after C2:** F2, F3, F8, F9, F12, and the two items found while drafting C2: **F14** (the model-weight entries in `THIRD_PARTY_LICENSES.md`, built in C3; see the License posture section) and **F15** (the hash-locked `docs/requirements.txt` for `docs.yml`, built with F3 in C3). Nothing in C2 changes `THIRD_PARTY_LICENSES.md` or `docs.yml`, so neither can be ticked by this merge.
6. **No vessel restart** is needed: nothing under `src/` changes.

## 9. Tracking

**P-7** (`PROGRESS.md`, C2a; a new entry directly above the `#1905 C1` heading, which neither B3a nor B3b touches: B3b's bullet ends AD-1391's entry above that heading, so it stays above this insertion)

SEARCH:
```
**#1905 C1 (2026-12-01), BF-1008 residual findings -- F4, F7 and F11: the vision hash reads pixels without Pillow's deprecated call, the M365 sign-in route reads Microsoft's documented key, and the Discord hint names the extra.**
```
REPLACE:
```
**#1905 C2 (2026-12-02), BF-1008 residual findings -- F1 and F10: every CI job that runs uv installs the committed lock, and the discord extra has its own CI job.**
- **F1.** `.github/workflows/ci.yml` sets `UV_LOCKED: "1"` for the whole workflow, so every uv command installs the committed lock however it is spelled; the literal `--locked` flags stay, and the shard's `uv run` now checks that the lock is current. `tests/test_bf1008_c2_ci_workflows.py` reads the parsed YAML of every workflow, never `run` text. A workflow that runs uv sets `UV_LOCKED`; no job or step `env` sets a `UV_` key; every setup-uv step's `with` is exactly `version: 0.10.9`; and the jobs that run setup-uv are exactly the declared ones, one step each. Seven accepted and fifteen rejected forms are named; each rejected form breaks one rule. An exact install-line test pins `ui-tests` as the shard's already was. Given up, stated in the test: a `run` line that overrides `UV_LOCKED` in shell.
- **F10.** A `discord-adapter-tests` job installs `--extra discord` from the lock and runs the five Discord adapter test files. `scripts/junit_require_all_ran.py` fails the job when its JUnit report shows a skipped test or none, so the test that skips without discord.py runs there. Contract `prompts/bf-1008-c2-ci-lock-discord-ml-path.md`.

**#1905 C1 (2026-12-01), BF-1008 residual findings -- F4, F7 and F11: the vision hash reads pixels without Pillow's deprecated call, the M365 sign-in route reads Microsoft's documented key, and the Discord hint names the extra.**
```

**P-8** (`DECISIONS.md`, C2a; a new section directly above the `#1905 C1` section)

SEARCH:
```
### #1905 C1 -- BF-1008 residual findings F4, F7 and F11: Pillow's pixel reader, the M365 verification URI and the Discord install hint (2026-12-01, #1905)
```
REPLACE:
```
### #1905 C2 -- BF-1008 residual findings F1 and F10: the CI lock guard and the discord-extra job (2026-12-02, #1905)

- *Scope.* `.github/workflows/ci.yml`, `scripts/junit_require_all_ran.py`, `tests/test_bf1008_c2_ci_workflows.py`, `tests/test_bf1008_c2_junit_require_all_ran.py`, one comment in `tests/test_ci_shards.py`. Contract `prompts/bf-1008-c2-ci-lock-discord-ml-path.md`.
- *F1, enforce by construction; guard the parsed YAML.* Batch A's five review rounds showed that inferring "this run syncs" from shell text is either too loose or too tight. `UV_LOCKED: "1"` in the workflow-level env makes every uv command locked however it is spelled (uv reads it as `--locked`). A locked `uv run` is wanted: it only checks that the lock is current. The guard reads the workflow env, every job and step env, every setup-uv step's `with` (exactly `version`, so neither a changed pin nor `uv-file` or `pyproject-file` chooses the uv), and the declared set of jobs that run setup-uv. Given up: a `run` line that overrides `UV_LOCKED` in shell; a runner-provided uv in an undeclared job without setup-uv (its version only); a `container.env`. No workflow uses `--frozen`, which uv treats as the opposite of `--locked`.
- *F10, every adapter test must run.* pytest exits 0 on a skip, so a step reads the JUnit report and fails on any skip or an empty run. The job runs the five adapter files only, not a second shard.
- *Reversal.* Revert the commit; no runtime code, config or persisted format changes.

### #1905 C1 -- BF-1008 residual findings F4, F7 and F11: Pillow's pixel reader, the M365 verification URI and the Discord install hint (2026-12-01, #1905)
```

**P-13-1** (`PROGRESS.md`, C2b; the C2 entry's heading names F13)

SEARCH:
```
**#1905 C2 (2026-12-02), BF-1008 residual findings -- F1 and F10: every CI job that runs uv installs the committed lock, and the discord extra has its own CI job.**
```
REPLACE:
```
**#1905 C2 (2026-12-02), BF-1008 residual findings -- F1, F10 and F13: every CI job that runs uv installs the committed lock, the discord extra has its own CI job, and the ML path has its own workflow.**
```

**P-13-2** (`PROGRESS.md`, C2b; the F13 bullet after the F10 bullet, which hands it the contract sentence)

SEARCH:
```
- **F10.** A `discord-adapter-tests` job installs `--extra discord` from the lock and runs the five Discord adapter test files. `scripts/junit_require_all_ran.py` fails the job when its JUnit report shows a skipped test or none, so the test that skips without discord.py runs there. Contract `prompts/bf-1008-c2-ci-lock-discord-ml-path.md`.
```
REPLACE:
```
- **F10.** A `discord-adapter-tests` job installs `--extra discord` from the lock and runs the five Discord adapter test files. `scripts/junit_require_all_ran.py` fails the job when its JUnit report shows a skipped test or none, so the test that skips without discord.py runs there.
- **F13.** `.github/workflows/ml-path.yml` runs `scripts/ml_path_check.py` on a uv.lock change, a change to its own files, weekly and by hand; it is not a required check and is not part of the shard. It loads the embedding model through `get_embedding_function` and refuses any fallback. It loads the face models through `IdentityResolver`'s loader and downloads one small file into an empty cache through huggingface-hub's lock. It then compares seven rows with `scripts/ml_path_reference.json` (three sentence embeddings, InceptionResnetV1 and the three MTCNN nets on fixed synthetic inputs) within a max difference of 1e-3 and a cosine of 0.999. Pull requests and pushes restore the models from a cache bounded at 400 MiB; the weekly run downloads them fresh. Its setup-uv step turns uv's cache off, so it neither restores nor saves the package cache the CI jobs share. No model is added: both are the vessel's own. Contract `prompts/bf-1008-c2-ci-lock-discord-ml-path.md`.
```

**P-13-3** (`PROGRESS.md`, C2b; amendment 3: the F1 bullet P-7 wrote, now that the guard permits the cache-off input and names three more forms)

SEARCH:
```
- **F1.** `.github/workflows/ci.yml` sets `UV_LOCKED: "1"` for the whole workflow, so every uv command installs the committed lock however it is spelled; the literal `--locked` flags stay, and the shard's `uv run` now checks that the lock is current. `tests/test_bf1008_c2_ci_workflows.py` reads the parsed YAML of every workflow, never `run` text. A workflow that runs uv sets `UV_LOCKED`; no job or step `env` sets a `UV_` key; every setup-uv step's `with` is exactly `version: 0.10.9`; and the jobs that run setup-uv are exactly the declared ones, one step each. Seven accepted and fifteen rejected forms are named; each rejected form breaks one rule. An exact install-line test pins `ui-tests` as the shard's already was. Given up, stated in the test: a `run` line that overrides `UV_LOCKED` in shell.
```
REPLACE:
```
- **F1.** `.github/workflows/ci.yml` sets `UV_LOCKED: "1"` for the whole workflow, so every uv command installs the committed lock however it is spelled; the literal `--locked` flags stay, and the shard's `uv run` now checks that the lock is current. `tests/test_bf1008_c2_ci_workflows.py` reads the parsed YAML of every workflow, never `run` text. A workflow that runs uv sets `UV_LOCKED`; no job or step `env` sets a `UV_` key; every setup-uv step's `with` is exactly `version: 0.10.9`, alone or with `enable-cache: false` (which `ml-path.yml` sets); and the jobs that run setup-uv are exactly the declared ones, one step each. Eight accepted and seventeen rejected forms are named; each rejected form breaks one rule. An exact install-line test pins `ui-tests` as the shard's already was. Given up, stated in the test: a `run` line that overrides `UV_LOCKED` in shell.
```

**P-14-1** (`DECISIONS.md`, C2b; the C2 section's heading names F13)

SEARCH:
```
### #1905 C2 -- BF-1008 residual findings F1 and F10: the CI lock guard and the discord-extra job (2026-12-02, #1905)
```
REPLACE:
```
### #1905 C2 -- BF-1008 residual findings F1, F10 and F13: the CI lock guard, the discord-extra job and the ML-path workflow (2026-12-02, #1905)
```

**P-14-2** (`DECISIONS.md`, C2b; the F13 bullet after the F10 bullet)

SEARCH:
```
- *F10, every adapter test must run.* pytest exits 0 on a skip, so a step reads the JUnit report and fails on any skip or an empty run. The job runs the five adapter files only, not a second shard.
```
REPLACE:
```
- *F10, every adapter test must run.* pytest exits 0 on a skip, so a step reads the JUnit report and fails on any skip or an empty run. The job runs the five adapter files only, not a second shard.
- *F13, the ML path outside the shard.* `.github/workflows/ml-path.yml` and `scripts/ml_path_check.py` (with `scripts/ml_path_reference.json` and `tests/test_bf1008_c2_ml_path.py`). It runs on a uv.lock change, a change to its own files, weekly and by hand; it is not a required check, so a pull request that touches none of those files is not held. The script loads what the vessel loads: `get_embedding_function`, where a fallback fails the job rather than passing it with other vectors, and `IdentityResolver`'s loader. The reference is seven rows; the face rows use fixed synthetic inputs, because a committed face photograph would bring licence and privacy questions. The tolerance is a max difference of 1e-3 and a cosine of 0.999: a different model misses both by far. The reference was made on Windows, and the pull request's Linux run is the cross-platform check (its numbers are recorded on #1905). Pull requests and pushes use the cache, keyed on the script; the weekly run skips it, so it also exercises a full download and sees an upstream change to the model's `main`. Its setup-uv step sets `enable-cache: false`, so it neither restores nor saves the setup-uv cache entry the CI uv jobs share (C2b review round 1; setup-uv @ `e58605a9`: README L454-456, `src/setup-uv.ts` L57-58, `src/save-cache.ts` L18-19). The lock guard permits that one input beside the pin. A reference row value must be a finite float, so a hand-edited integer outside the float range is a malformed reference (exit 2), not a traceback.
```

**P-14-3** (`DECISIONS.md`, C2b; amendment 3: the F1 bullet P-8 wrote)

SEARCH:
```
- *F1, enforce by construction; guard the parsed YAML.* Batch A's five review rounds showed that inferring "this run syncs" from shell text is either too loose or too tight. `UV_LOCKED: "1"` in the workflow-level env makes every uv command locked however it is spelled (uv reads it as `--locked`). A locked `uv run` is wanted: it only checks that the lock is current. The guard reads the workflow env, every job and step env, every setup-uv step's `with` (exactly `version`, so neither a changed pin nor `uv-file` or `pyproject-file` chooses the uv), and the declared set of jobs that run setup-uv. Given up: a `run` line that overrides `UV_LOCKED` in shell; a runner-provided uv in an undeclared job without setup-uv (its version only); a `container.env`. No workflow uses `--frozen`, which uv treats as the opposite of `--locked`.
```
REPLACE:
```
- *F1, enforce by construction; guard the parsed YAML.* Batch A's five review rounds showed that inferring "this run syncs" from shell text is either too loose or too tight. `UV_LOCKED: "1"` in the workflow-level env makes every uv command locked however it is spelled (uv reads it as `--locked`). A locked `uv run` is wanted: it only checks that the lock is current. The guard reads the workflow env, every job and step env, every setup-uv step's `with` (exactly `version`, alone or with `enable-cache: false`, so neither a changed pin nor `uv-file` or `pyproject-file` chooses the uv), and the declared set of jobs that run setup-uv. Given up: a `run` line that overrides `UV_LOCKED` in shell; a runner-provided uv in an undeclared job without setup-uv (its version only); a `container.env`. No workflow uses `--frozen`, which uv treats as the opposite of `--locked`.
```

No AD number appears in any hunk, so the ledger gains no row.

**The AD ledger pair** is regenerated after P-7/P-8 and again after P-13/P-14, never hand-edited:
1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`;
2. `... --check` (exit 0);
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`.

Only the `PROGRESS.md:<line>` and `DECISIONS.md:<line>` references below the insertion points, and the snapshot's `captured_at`, `head` and `subject_count`, are expected to move. Anything else is a hard stop. `docs/development/roadmap.md`: none.

**On #1905 after the merge:** tick F1, F10, F13 (section 8, step 5), never F14 or F15, and record:
- the CI evidence;
- section 15 items 1, 2 and 4 as notes;
- for F1, that `tests/test_ci_shards.py:1594` is unchanged.

## 10. Diff Reviewer: properties to verify

C2a:
- **(a) Parsed only.** `lock_problems` reads no `run` value. Its labels come from the workflow env, job and step envs, setup-uv `with`, the job names and step counts.
- **(b) One rule per planted case.** Each REJECT row's expected list has one label. Each ACCEPT row is a form that GitHub and uv treat as locked and pinned. `UV_PIN` equals both live pins.
- **(c) The live tree.** After P-1 and P-2, `ci.yml` parses. Its workflow env is exactly `{UV_LOCKED: "1"}`. Every job keeps its own `env` unchanged. The three uv jobs each have one setup-uv step with `with: {version: "0.10.9"}`.
- **(d) The discord job.** It installs `--locked --group dev --extra discord`. It runs exactly the five files, with no selection flag among pytest's own arguments (python's `-m` before `pytest` is the module flag). The JUnit path is the same string in the pytest step and the check step. The check step runs after pytest. Neither job nor step has `continue-on-error`.
- **(e) The JUnit script.** Its docstring's three exits are exactly what the code does. It exits 1 on a nonzero `skipped` counter or a `tests` sum of zero. It sums every `testsuite`. It exits 2, with a diagnostic and no traceback, on a missing or unreadable report (an unknown XML encoding included: `LookupError` is in the parse handler), a root that is not `testsuite`/`testsuites`, no `testsuite`, and any `testsuite` whose `tests`, `skipped`, `failures` or `errors` attribute is absent or not a run of ASCII digits: a negative counter in any one suite is refused even when the sum is positive (amendment 2). It reads the counters only, not the `testcase` elements (stated in its docstring and section 15, item 11). It reads nothing but the one file.
- **(f) Scope.** `test_ci_shards.py` changes only its comment line (`:1594` intact). No other test, `src/`, `pyproject.toml`, `uv.lock`, `dependabot.yml` or `docs.yml` changes.

C2b:
- **(g) Out of the shard.** No new file under `tests/` loads a model or imports torch at import time. The script is outside `tests/`, so the shard never collects it.
- **(h) Fallback refused.** `check`, `fetch` and `write-reference` all go through `load_models`, which raises on any embedding function but sentence-transformers with `multi-qa-MiniLM-L6-cos-v1`. `PROBOS_EMBEDDINGS` appears in no env layer of `ml-path.yml`.
- **(i) Offline compare.** The check step sets `HF_HUB_OFFLINE: "1"` and runs after fetch. The cache step is skipped only on `schedule`. The cache key names the script.
- **(j) The reference.** It was written by `write-reference` (its `generated_with` names the Builder's platform and packages). It has seven rows with the declared dimensions and is LF-terminated. Its path is in both `paths` lists.
- **(k) Lock row.** It downloads into a fresh temporary directory at the cached snapshot's revision and compares bytes with the cached copy. Nothing is written into the job's cache by it.
- **(l) No new dependency or model.** `pyproject.toml` and `uv.lock` are unchanged. The models are the two the vessel loads (`embeddings.py:29`, `identity.py:69`). The only new action is `actions/cache@v5`.
- **(m) Cache isolation (amendment 3).** `ml-path.yml` writes no state another workflow reads. Its setup-uv step sets `enable-cache: false`, so it neither restores nor saves the setup-uv cache entry the CI uv jobs share (setup-uv @ `e58605a9b6da7c637471fab8847a5e5a6b8df081`: `src/cache/restore-cache.ts` L38-58, `src/setup-uv.ts` L57-58, `src/save-cache.ts` L18-19); `test_ml_path_keeps_out_of_the_uv_cache_the_ci_jobs_share` pins it. Its other cross-job state is `actions/cache`'s `.ml-cache` under its own `ml-path-models-v1-` key (the step is skipped on `schedule`) and an artifact holding only the vectors file. The guard permits a setup-uv `with` of exactly `{version: pin}` or that plus `enable-cache: false`, nothing else.
- **(n) Reference exits (amendment 3).** `check` exits 2, with a diagnostic and no traceback, for every shape its docstring names: missing, not a file, not UTF-8, not JSON, nested too deep, or a payload `reference_problems` refuses. `reference_problems` returns text for any row value `json.loads` can give (an integer outside the float range included) and accepts only finite floats, so `compare_rows` never sums integer squares.

## 11. What this does NOT change

`src/` (any runtime code, including `embeddings.py` and `identity.py`), `pyproject.toml`, `uv.lock`, `.github/dependabot.yml`, `.github/workflows/docs.yml`, the shard's jobs and pytest command, `THIRD_PARTY_LICENSES.md`, the required checks (no branch-protection change; neither new check is required by this contract), the vessel's model cache, and any config, event or standing order.

## 12. Acceptance criteria

1. P-1 to P-14 each match exactly once at the real base (the orchestrator's oracle). The ledger regenerates with `--check` exit 0, and `tests/test_ad1184_ad_ledger.py` passes.
2. The C2a and C2b focused commands pass. `tests/test_bf1008_c2_ci_workflows.py` collects 31 after C2b (28 at C2a), `tests/test_bf1008_c2_junit_require_all_ran.py` 19, `tests/test_bf1008_c2_ml_path.py` 42.
3. C2-M1 to C2-M38, C2-M10a, C2-M13a to C2-M13c, C2-M16a to C2-M16f, C2-M19a, C2-M21a and C2-M25a are killed as section 7 says (one campaign of record per slice; after amendment 3, the rows section 7 lists as standing keep their recorded result).
4. W1 to W5 print the expected lines (section 6). `scripts/ml_path_reference.json` comes from W1.
5. `git diff --stat <base>..HEAD` names only the header's files and the ledger pair. No `.mutbak`, `.ml-cache` or model file is tracked: `git ls-files .ml-cache "*.pt" "*.safetensors"` prints nothing.
6. Section 8's gate passes. The PR's CI shows `discord-adapter-tests` and `ml-path` green with the lines section 8, step 3 names. The post-merge `ml-path` push run is green.
7. Section 10's properties hold.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-12-02, at `481c182d`; re-verified the same day at `8e8a2ee8`)

Rows not marked otherwise were read at `481c182d`. `git diff --stat 481c182d 8e8a2ee8` lists twelve files: `DECISIONS.md`, `PROGRESS.md`, the ledger pair, `docs/development/gate-flake-record.json`, two `prompts/ad-1391-*` files, `scripts/select_tests.py`, `scripts/selection_probe.py` and three `tests/test_ad1391_*`/`test_ad1270f_*` files. None is a workflow, `pyproject.toml`, `uv.lock`, `src/`, `tests/conftest.py`, `tests/test_ci_shards.py`, `scripts/ci_shards.py` or a file this contract creates, so every row on those files carries over unchanged. The rows on `PROGRESS.md` and `DECISIONS.md` were re-read at `8e8a2ee8` and are restated below.

| Claim | Command | Hit |
|---|---|---|
| base, tree, blobs (`8e8a2ee8`) | `git rev-parse HEAD HEAD^{tree} HEAD:<file>` | as in the header; `ci.yml` and `test_ci_shards.py` blobs equal to those at `481c182d` |
| B3a's tracker hunks (`8e8a2ee8`) | `git diff -U1 481c182d 8e8a2ee8 -- PROGRESS.md DECISIONS.md` | `PROGRESS.md`: one bullet (S2a) at the end of AD-1391's entry, above `:37`; `DECISIONS.md`: three lines in AD-1391's section (`### AD-1391` at `:80`), below `:53` |
| B3b's tracker anchors | grep `#1905 C1` and `^\*\*P-` in `prompts/ad-1391-s1c1-module-level-edits.md` | `:1119` P-11 anchors on S2a's bullet inside AD-1391's entry; `:1131` P-12 inside AD-1391's section; no SEARCH names a `#1905 C1` line |
| the selector does not decide C2's gate (`8e8a2ee8`) | grep `select_tests\|shadow` in `scripts/run_test_gate.py`; read `scripts/select_tests.py:254-316`; `DECISIONS.md` AD-1391 *Shadow-only* line | no hit in the gate; `BLAST_RADIUS_PATTERNS` and `SELECTOR_SELF_PATTERNS` name no `.github/` path and none of C2's files (`scripts/ci_*` does not match `scripts/junit_*` or `scripts/ml_path_*`); "No gate, receipt or standing order reads the selector" |
| B3a's tests read no workflow or tracker | `git diff 481c182d 8e8a2ee8 -- tests/ scripts/` filtered for `ls-files`, `.github`, `workflows`, `PROGRESS`, `DECISIONS`, `junit`, `ml_path`, `glob(`, `rglob` | none; the one new live-file read is `scripts/ad_ceiling.py` (`test_the_ad_ceiling_label_names_no_prompt`) |
| line endings | `git ls-files --eol` (ci.yml, docs.yml, test_ci_shards.py, PROGRESS.md, DECISIONS.md) | `i/lf w/crlf` for all |
| every workflow | Glob `.github/workflows/*` | `ci.yml`, `docs.yml` only |
| uv installs, pins, flags | grep `setup-uv\|--locked\|--extra\|version:` in `.github/workflows` | `ci.yml:50` `astral-sh/setup-uv@v5`, `:54` `version: "0.10.9"`, `:61` `uv sync --locked --group dev --extra discovery --extra browser`; `:200`, `:202`, `:205` the same in `ui-tests`; `:82` `uv run python -m pytest ...`; `docs.yml` has none (`:24` `pip install mkdocs-material`) |
| the pytest commands start `uv run python -m pytest` (amendment 1, 2026-12-02) | grep `uv run python -m pytest` in `ci.yml` at main `107b6dfa`; the orchestrator's read of the oracle's output (`ci.yml` blob `b268d9c6`) | base `:82` (the shard); after P-1 and P-2 `:89` (the shard) and `:219` (the discord job). `shlex.split` puts python's `-m` at `tokens[3]`; the orchestrator's reproduction (`logs/architect/inputs/input-c2a-hardstop-20261202-1025.src.md`) found `(3, '-m')` over all tokens and no hit over `tokens[5:]` |
| no workflow env today | read `ci.yml:1-9` | `on:` then `jobs:` |
| embeddings off in CI | grep `PROBOS_EMBEDDINGS` | `ci.yml:40`, `:189`; `embeddings.py:170-173` returns `None` |
| jobs in `ci.yml` | read `ci.yml` | `python-tests-shard` (:16), `python-tests` (:116), `desktop-tests` (:152), `ui-tests` (:180) |
| the existing guard | read `tests/test_ci_shards.py:1519-1744` | `_workflow()` `yaml.safe_load` (:1529-1530); `:1592` setup-uv `uses` only; `:1593` the stale comment; `:1594` the shard's exact install line; `:1588` shard `env == {"PROBOS_EMBEDDINGS": "local"}` (job level, unaffected by a workflow env); `:1732` first `- name: Run tests` |
| other tests that parse a workflow | grep `\.github\|ci\.yml\|workflows` in `tests/*.py` | `test_ci_shards.py` (parses `ci.yml`); `test_bf1008_dependabot_config.py` (parses `dependabot.yml`); `test_bf943`, `test_bf911`, `test_ad1344` read tracked `.github` files as text for one rule name (`test_bf943...py:254-260`), which the new files do not contain; the rest are path strings |
| Dependabot | read `.github/dependabot.yml` | entries `uv /`, `npm /ui`, `npm /desktop`; no `github-actions`; `tests/test_bf1008_dependabot_config.py:201-207` requires exactly those three |
| the five adapter files | Glob | all five exist |
| the only skip | grep `importorskip\|skipif\|pytest.skip` in the five | `test_ad472_channel_adapters.py:172: pytest.importorskip("discord")` |
| discord extra | grep in `pyproject.toml` | `:108-110` `discord = ["discord.py>=2.7.1", "aiohttp>=3.14.4"]` |
| dependency group dev | grep `pyproject.toml` | `:158 [dependency-groups]`, `:159 dev = [` |
| ML deps are core | grep `pyproject.toml` | `:38 chromadb>=1.0`, `:39 sentence-transformers>=3.0`, `:48 torch>=2.13.0`, `:61 facenet-pytorch>=2.5` |
| locked versions | grep `uv.lock` | aiohttp 3.14.4 (:23-24), chromadb 1.5.8 (:543-544), discord-py 2.7.1 (:959-960), facenet-pytorch 2.5.3 (:999-1000), filelock 4.2.1 (:1030-1031), huggingface-hub 1.13.0 (:1401-1402), numpy 2.5.1 (:2243-2244), pillow 13.0.0 (:2771-2772), sentence-transformers 5.6.0 (:4102-4103), torch 2.13.0 (:4256-4257), transformers 5.10.4 (:4335-4336); `hf-xet` (:1312) |
| the uv pin's origin | grep `0.10.9` in `DECISIONS.md` | `:247`, `:250` at `8e8a2ee8` ("generated by uv 0.10.9"; `:244`, `:247` at `481c182d`, moved by B3a's three lines); `uv.lock:1-3` records no writer version |
| embedding model | read `embeddings.py:29`, `:158-211` | `_MODEL_NAME = "multi-qa-MiniLM-L6-cos-v1"`; `SentenceTransformerEmbeddingFunction(model_name=...)`; silent fallback to `DefaultEmbeddingFunction`, then `None` |
| backend identity | grep in the vessel's `chromadb/.../sentence_transformer_embedding_function.py` | `:67-68 name() -> "sentence_transformer"`; `:96 "model_name": self.model_name` in `get_config` |
| local fallback name | `embeddings.py:33`, `:146-148` | `probos-local-hash-v1` |
| face loader | read `identity.py:38-73`, `:168-182` | `EMBEDDING_DIM = 512`, `MODEL_ID = "facenet-pytorch-vggface2-1.0"`; `_load_models` builds `MTCNN(image_size=160, margin=0, post_process=True)` and `InceptionResnetV1(pretrained="vggface2").eval()`; the only callers are `identity.py:171` (grep `_load_models` over the repository) |
| facenet weights | Glob `facenet_pytorch/data/*` in the vessel venv; read `inception_resnet_v1.py:305-340`, `mtcnn.py:9-153` | `pnet.pt`, `rnet.pt`, `onet.pt` bundled; `vggface2` from `.../releases/download/v2.2.9/20180402-114759-vggface2.pt` into `get_torch_home()/checkpoints` (honours `TORCH_HOME`), downloaded only if absent; `torch.load(cached_file)`; MTCNN nets' layer shapes give the dims in `EXPECTED_DIMS`; ONet returns `(b, c, a)` |
| hub lock path | read the vessel's `huggingface_hub/file_download.py:1180-1224` | `.locks/<repo folder>/<etag>.lock`; parent `mkdir` (:1200); pointer present returns early (:1203-1204); otherwise `with WeakFileLock(lock_path)` around the download (:1215) |
| suite offline | grep `HF_HUB_OFFLINE` | `tests/conftest.py:47` `os.environ.setdefault("HF_HUB_OFFLINE", "1")`; model guard `tests/conftest.py:250-264` |
| shard planning tolerates new files | grep `unknown` in `scripts/ci_shards.py` | `:219` an unknown file weighs its node count; `:261` |
| script import pattern | read `scripts/hearing_smoke.py:43-45` | `sys.path.insert(0, str(_REPO_ROOT / "src"))` |
| architecture checker scope | grep `scripts/check_architecture_principles.py` | `:155-156` scans `src` and `tests`; `:168` `private-access` is report-only |
| tracker anchors (`8e8a2ee8`) | grep `^\*\*#1905 C1 \(`; `^### #1905 C1` | `PROGRESS.md:37` (`:36` at `481c182d`; `:38` expected after B3b); `DECISIONS.md:53` (unchanged; B3b's lines fall below it); one hit each; no `#1905 C2` heading yet |
| pytest writes all four counters (amendment 2) | grep the vessel venv's `_pytest/junitxml.py`; grep `^name = "pytest"` in `uv.lock` | `:659-662` the `testsuite` element gets `errors`, `failures`, `skipped`, `tests` from `self.stats` and `numtests`; `:672-673` the `testsuites` root gets only `name`; `:237`, `:247` the `<skipped>` children come from the same reporter; `uv.lock:3487-3488` pytest 9.0.3 (the venv's own version not read: its dist-info Glob found nothing) |
| `actions/cache` majors (amendment 2) | WebFetch https://github.com/actions/cache/releases (2026-12-02); the orchestrator's `gh api repos/actions/cache/releases` (input file, section C) | v5.0.0 (Node 24) to v5.1.0 (26 Jun, read-only cache handling); v6.0.0 (23 Jun, "Update packages, migrate to ESM") and v6.1.0 (26 Jun, the same read-only handling); no breaking change or runner requirement named for v6 |
| setup-uv v5's cache (amendment 3) | WebFetch `raw.githubusercontent.com/astral-sh/setup-uv/v5/`: `action.yml`, `src/utils/inputs.ts`, `src/setup-uv.ts`, `src/save-cache.ts`, `README.md` (2026-12-02); the orchestrator's `gh api` read of the same tag (`e58605a9`, input file) | `enable-cache` default `"auto"`; `getEnableCache`: `"auto"` gives `RUNNER_ENVIRONMENT === "github-hosted"`, any other value `input === "true"`; `if (enableCache) { await restoreCache(); }`; post step `post-if: success()`, `if (enableCache) { await saveCache(); }`, no save on an exact hit; `prune-cache` default `"true"` runs `uv cache prune --ci` before the save (README: "removing pre-built wheels, but retaining any wheels that were built from source"); `core.exportVariable("UV_CACHE_DIR", cacheLocalPath)`, default `$RUNNER_TEMP/setup-uv-cache` |
| setup-uv v5's cache key; what `ml-path` installs (follow-up 2) | the orchestrator's read of `src/cache/restore-cache.ts` `computeKeys` at `e58605a9`; `pyproject.toml:158-164`; the orchestrator's `uv export --locked --offline --no-hashes --no-emit-project` with and without `--no-default-groups`; Glob `**/requirements*.txt` | key `setup-uv-${CACHE_VERSION}-${arch}-${platform}-${pythonVersion}` + the hash of the `cache-dependency-glob` files + the suffix (no uv version); `dev = [pytest, pytest-asyncio, pytest-cov, pytest-xdist, pytest-timeout]` is a default group, so `uv sync --locked` installs it; no `requirements*.txt` exists |
| the other actions' implicit inputs (amendment 3) | WebFetch the `action.yml` of `actions/checkout@v7`, `actions/setup-python@v5`, `actions/cache@v5`, `actions/upload-artifact@v7` (2026-12-02) | checkout `persist-credentials: true`, `token: ${{ github.token }}`, `fetch-depth: 1`; setup-python `cache` has no default (no cache); cache `lookup-only`, `fail-on-cache-miss`, `enableCrossOsArchive` all `'false'`, `post-if: "success()"`; upload-artifact `overwrite: 'false'`, `include-hidden-files: 'false'` |
| the CI extras ship Linux wheels (amendment 3) | Grep `uv.lock` for cp312 or py3 manylinux x86_64 and `py3-none-any` wheels | `aiohttp-3.14.4-cp312-cp312-manylinux...x86_64.whl` (:45), `discord_py-2.7.1-py3-none-any.whl` (:968), `playwright-1.59.0-py3-none-manylinux1_x86_64.whl` (:2858), `zeroconf-0.150.0-cp312-cp312-manylinux...x86_64.whl` (:4749) |
| C2a as committed (amendment 3) | `git ls-tree HEAD` at `77494e40`; read the guard file `:1-40`, `:72-111`, `:140-259`; Grep `ci.yml` for `uses:`/`version:`; Grep the two F1 bullets whole | guard blob `f42242c9`, text equal to P-6; P-11's SEARCH texts at `:5-6`, `:37-38`, `:78-79`, `:99-103`, `:205-207`, `:232-233`, one hit each; `ci.yml` blob `b268d9c6`, three setup-uv steps (`:57`, `:207`, `:250`), each `with` holding only `version`; `PROGRESS.md:39` and `DECISIONS.md:56` equal P-7's and P-8's F1 bullets (one hit each) |
| the escaping exceptions (amendment 3) | the reviewer's and the orchestrator's executions on script blob `441ebeff` (`logs/architect/inputs/review-c2b-r1.md`, `input-c2b-findings-20261202-1127.src.md`) | `10**400`, `-10**400`, `2**1024` raise `OverflowError` at `:185`; 100000-level JSON raises `RecursionError` from `json.loads`; `inf`, `nan`, bool, str, None, a nested list, the key and shape defects, an empty file, whitespace and a BOM are handled |
| `main`'s `logging.basicConfig` is a no-op under pytest (amendment 3) | Grep the vessel venv's `_pytest/logging.py` | `:355` `root_logger.addHandler(self.handler)` in `catching_logs`, entered around every test phase (`:816-820`, `:871-872`), so the root logger has handlers when `main` runs |

**Each SEARCH occurs exactly once at `8e8a2ee8`** (grep, this worktree):
- P-1: `  pull_request:\n    branches: [main]\n\njobs:` (`ci.yml:6-9`).
- P-2: `  ui-tests:` (`ci.yml:180`, the only hit).
- P-3: the comment (`test_ci_shards.py:1593`, one hit).
- P-7: `PROGRESS.md:37`. P-8: `DECISIONS.md:53`.

**What the oracle reruns at the build (main after B3b), and what is chain-independent:**
- *Rerun there:* P-7 and P-8, the only pairs whose files B3b edits; the header's base, tree and the `PROGRESS.md`/`DECISIONS.md` blobs; the ledger regeneration (section 9). The P-7 and P-8 texts are expected to match once, because B3b inserts inside AD-1391's entry and section and never names a `#1905 C1` line.
- *Rerun there as a check only:* P-1, P-2 and P-3. Their files are untouched by B3a, and B3b's lists name neither file, so a mismatch would be news.
- *Chain-independent:* P-11-1 to P-11-6, P-13-1 to P-13-3 and P-14-1 to P-14-3, whose SEARCH is the text an earlier pair of this contract writes, and the six new files. Each is checked against its own creating pair, not the base.
- P-11-1 to P-11-6: P-6's text, now committed (`77494e40`, blob `f42242c9`). P-13-1, P-13-2 and P-13-3: P-7's new heading, F10 bullet and F1 bullet. P-14-1, P-14-2 and P-14-3: P-8's new heading, F10 bullet and F1 bullet. Each occurs once after its own creating pair.
- P-4, P-5, P-6, P-9, P-10, P-12: new files (Glob found none of them).

## 14. Absence Verified (2026-12-02)

| Claim | Run | Found | Holds |
|---|---|---|---|
| no `UV_LOCKED`, `UV_FROZEN` or `--frozen` anywhere | grep over the repository, `logs/` and `prompts/` excluded | none | yes |
| no test checks a setup-uv `with` or `ui-tests`' install | read `test_ci_shards.py:1519-1744`; grep `setup-uv` in `tests/` | `:1592` (`uses` only) | yes |
| no existing JUnit skip check | grep `get("skipped"\|skipped` readers in `scripts/` | none | yes |
| no CI job installs `--extra discord` | grep `--extra` in `.github/workflows` | `ci.yml:61`, `:205` only (discovery, browser) | yes |
| none of the new files exists | Glob `scripts/ml_path*`, `scripts/junit*`, `tests/test_bf1008_c2*`, `.github/workflows/ml-path*` | none | yes |
| no other caller of `_load_models` | grep `_load_models` in `*.py` | `identity.py:64` (def), `:171` | yes |
| no licence entry for the embedding model | grep `MiniLM` in `THIRD_PARTY_LICENSES.md` | none | yes (section 15, item 4) |
| no P-12 test read ml-path's setup-uv step before amendment 3 | read P-12's `_step_named` calls | `Restore the model cache`, `Fetch the models ...`, `Compare the vectors ...`, `Upload the computed vectors`, `Install dependencies`; no `Install uv` | yes (amendment 3 adds one) |
| no live setup-uv step passes an input but `version` | Grep `uses:\|version:\|enable-cache` in `ci.yml` at `77494e40` | three setup-uv steps, `version` only; no `enable-cache` | yes |
| no other exception escapes `check`'s reference read (amendment 3) | read P-10's `_check`, `reference_problems`, `compare_rows`; the reviewer's and orchestrator's probes | missing and not-a-file raise `OSError`; not UTF-8 `UnicodeDecodeError` and bad JSON `JSONDecodeError` (both `ValueError`); more than 4300 digits `ValueError`; too deep `RecursionError` (now caught); an out-of-range or any other integer is refused as text before `compare_rows`; a `repr` of a nested value in a diagnostic can raise only `RecursionError`, inside the same handler | yes |

**Not verified (no command run, or denied):**
- That the tests pass and the rows die as section 7 says (no pytest in a drafting call).
- The five adapter files' 153/1 and 154 counts (the #1905 body's measurement of 2026-11-29, not re-run).
- `uv sync --help` showing `[env: UV_LOCKED=]` on uv 0.10.9 (the body's check; the PR's CI is the live proof).
- Whether `UV_LOCKED=1` with `--frozen` on a command line errors (no workflow uses `--frozen`).
- The vessel venv's installed versions: a shell listing of `site-packages` was denied, and the dist-info Globs found nothing. Probe B1 records them.
- The vggface2 file's size (the release page did not render its assets).
- ~~`actions/cache@v5`'s exact current release~~ (verified in amendment 2: section 13 and section 15, item 12). The Builder keeps v5 unless the PR's CI rejects it.
- That `ET.parse` raises `LookupError` (not `ParseError`) for the P-5 `unknown-encoding` text, whose body is an empty `testsuites`; the orchestrator reproduced it with a fuller body. P-5's case is the witness.
- The Linux numeric difference against a Windows-made reference: measured only by the PR's run.
- Amendment 3 (restated in follow-up 2): whether a transitive dependency of the `discovery`, `browser` or `discord` extras builds from source on the runner (only such wheels survive setup-uv's prune; the four direct packages ship pre-built wheels). It does not change the decision: with the cache off, `ml-path` neither reads nor writes that cache, whatever it holds.
- Amendment 3: the cold install's duration for `ml-path` (no log read; the PR's run records it, section 8, step 3). The shard's install with a cache hit is 17 to 23 s (the orchestrator's read of run `46858989578`), and the restored cache holds no pre-built wheel.
- Amendment 3: that 100,000 levels exceed the JSON decoder's limit on the gate's interpreter (the orchestrator measured Python 3.12; `test_the_unusable_references_reach_the_exceptions_check_must_catch` is the premise check).

## License posture

No component is added and no weights are committed or redistributed: `pyproject.toml` and `uv.lock` are unchanged (section 10, property l), and acceptance criterion 5 refuses any tracked model file or `.ml-cache/`. CI downloads both models from upstream (Hugging Face for `multi-qa-MiniLM-L6-cos-v1`, facenet-pytorch's GitHub release for the vggface2 weights) onto GitHub-hosted runners and keeps them only in this repository's Actions cache. `scripts/ml_path_reference.json` holds output vectors, not weights.
- Upstream states no licence for either set of weights: read first-hand on 2026-12-02 in the model's API record and raw model card, and in the facenet-pytorch README.
- MS MARCO, part of the embedding model's training data, is restricted to non-commercial research by its terms. Not read first-hand: taken from a search result for Microsoft's MS MARCO notice.
- VGGFace2's terms could not be retrieved (the dataset was withdrawn).
- The disposition (do weights with no stated licence, trained on non-commercial data, count as "non-commercial weights" under `THIRD_PARTY_LICENSES.md:81-83`?) is the Captain's decision, reported on #1905 (comment `7333365747`). It blocks neither C2 nor C3.
- The register correction (an entry for the embedding model, and the facenet entry at `THIRD_PARTY_LICENSES.md:135`, each statement with its source and date) is #1905 F14, built in C3. C2 does not edit `THIRD_PARTY_LICENSES.md` (section 4).

## 15. Prior Art and Blind Spots

Sources:
- uv's environment reference: `UV_LOCKED` is equivalent to `--locked`, and `UV_FROZEN` to `--frozen` (https://docs.astral.sh/uv/reference/environment/).
- setup-uv v5's inputs: if `version` is absent, it reads `required-version` from `uv.toml`/`pyproject.toml` (`uv-file`, `pyproject-file`), else the latest; this is why the guard requires `with` to be exactly `version`. (https://raw.githubusercontent.com/astral-sh/setup-uv/v5/README.md). `enable-cache`'s default: `action.yml` L26-28 @ `e58605a9b6da7c637471fab8847a5e5a6b8df081`.
- GitHub's dependency-caching reference: the key and restore scope, the per-repository limit and the eviction of entries unused for 7 days (https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching).
- Hugging Face's cache layout: `HF_HOME`, `models--org--name` (https://huggingface.co/docs/huggingface_hub/how-to-cache).
- The model API for `multi-qa-MiniLM-L6-cos-v1`, fetched 2026-12-02: commit `b207367332321f8e44f96e224ef15bc607f4dbf0`, `model.safetensors` 90,868,376 bytes, about 1.07 GB across every sibling, no licence field (https://huggingface.co/api/models/sentence-transformers/multi-qa-MiniLM-L6-cos-v1).
- The facenet-pytorch README: MIT repository; the weights are ported from David Sandberg's facenet; no licence or dataset terms are stated for the weights (https://github.com/timesler/facenet-pytorch).

`docs/research/reference-projects.md` (judged on 2026-12-02): no listed project is a CI or dependency-tooling analogue; the overdue rows are not relevant (considered, deferred), and no row is updated.

**Absorbed:**
- the env-var design (by construction);
- an exact `with` mapping, which closes the version-by-file loophole;
- `HF_HOME`/`TORCH_HOME` under one cache path;
- a cache key tied to the model's code, not to `uv.lock`;
- a 400 MiB bound that catches an accidental whole-repository snapshot (about 1.07 GB).

**Blind spots and recorded findings:**
1. **`docs.yml` installs an unpinned `mkdocs-material` with `contents: write`** (`docs.yml:10-11`, `:24`). This is F1's shape, an install outside any lock, on a job that can push. It is outside C2 (no uv there; the guard does not cover it). The orchestrator added it to #1905's checklist as F15, built with F3 in C3 (a hash-locked `docs/requirements.txt`); the filing policy decides this (a hardening gap, no reproducible exploit).
2. **Actions are pinned by major tag, not by commit SHA.** This is repository-wide supply-chain posture. Considered, deferred (no decision recorded here).
3. **Dependabot has no `github-actions` entry,** so no one is told when the action majors are superseded. Adding one is a deliberate change to `test_bf1008_dependabot_config.py:201-207`. Considered, deferred.
4. **Model-weight licences (Captain's licence policy, `THIRD_PARTY_LICENSES.md:81-83`).**
   - `THIRD_PARTY_LICENSES.md:135` states the facenet weights are distributed "under Apache License 2.0". The README fetched on 2026-12-02 does not say so: it says the weights are ported from Sandberg's facenet, and it names no terms for VGGFace2.
   - The embedding model has no entry, and its model card lists no licence.
   - Both models are already loaded by the vessel (the face model where `identity_resolver_enabled`). C2 only downloads them onto a GitHub-hosted runner and into this repository's Actions cache: nothing is committed or redistributed.
   - This does not block C2. The facts, the Captain's open decision and the register correction (#1905 F14, built in C3) are in the **License posture** section above.
5. **`get_embedding_function`'s silent fallback** would let a broken sentence-transformers path pass with Chroma's ONNX model. `backend_problem` makes it fail.
6. **YAML 1.1 `on`.** PyYAML reads `on:` as `True`; the tests read either key.
7. **Upstream model drift** at Hugging Face `main` is seen only by the weekly cold run (or a cache miss). A fresh-install vessel would meet it first. Covered weekly, not per change.
8. **Cross-platform numerics.** The reference is Windows-made. Section 8, step 4 defines the triage, so nobody loosens the tolerance silently.
9. **The weekly schedule runs on the default branch only.** A red weekly run is visible on the workflow's page, not on a PR (F13's acceptance allows either).
10. **The interpreter prefix in a token scan (amendment 1).** A scan over a whole `uv run python -m pytest ...` command also reads python's own `-m`; the discord test scans `tokens[5:]` only, after asserting the five-token prefix. Given up, stated: a short flag with its value attached (`-mslow`, `-kfoo`) is not recognised; the guard defends good-faith edits, which use the spaced form.
11. **The JUnit script reads counters, not test cases (amendment 2).** A `<skipped>` child under a suite whose `skipped` counter is 0, or a `tests` counter that disagrees with the number of `testcase` elements, is not seen. Given up, stated in the script's docstring: pytest writes the counters from the same reporter that writes the children (`_pytest/junitxml.py:237`, `:247`, `:659-662`), so a cross-check would defend only against a hand-made report, which can as easily drop the child. Also stated: a counter with more digits than `int()` converts (4300 by default) exits 2 through `int()`'s own `ValueError`, whose message names no file; with `PYTHONINTMAXSTRDIGITS=0` it is read as a count. No case pins it (it depends on the interpreter's setting).
12. **`actions/cache@v5`, not `@v6` (amendment 2).** Both majors are maintained: v5.1.0 and v6.1.0 shipped the same read-only cache handling on the same day (https://github.com/actions/cache/releases). v6's only listed change is an internal ESM migration, with no input or behaviour change this job uses. Kept: `@v5`, the major the other actions here mostly use (`setup-python@v5`, `setup-uv@v5`), and the version P-9 and section 10 (l) were reviewed with. A major bump across this repository's actions is item 3's decision. P-12 checks only `actions/cache` before the `@`, so a later bump needs no test change.
13. **setup-uv's default cache crosses workflows (amendment 3; C2b review round 1, F1).** Citations in this item and the next are to setup-uv at `e58605a9b6da7c637471fab8847a5e5a6b8df081` (the `v5` tag) unless they say otherwise. Every uv job here (the three shards, `ui-tests`, `discord-adapter-tests`, `ml-path`) gets one cache key (`src/cache/restore-cache.ts` L38-58), so they share one entry (README L454-456). `enable-cache` defaults to `auto` (`action.yml` L26-28), which is on for a GitHub-hosted runner (`src/utils/inputs.ts` L22-27).
    - *Decision for `ml-path`: (A) `enable-cache: false`.* `ml-path.yml` sets it, so the job neither restores nor saves that entry (`src/setup-uv.ts` L57-58, `src/save-cache.ts` L18-19) and writes no state another workflow reads. The guard permits exactly that input (P-11). The cost is a cold install in a job that runs rarely, inside its 30-minute limit. The gain is isolation: `ml-path`'s `uv sync --locked` requests no extra, so its install differs from CI's, and it no longer writes the entry CI restores. No loss was measured.
    - *Rejected: (B) `cache-suffix: ml-path`.* It adds a cache entry of its own, and the guard would have to permit a free-form input. *(C) leave it and document:* an ordinary-reach interaction, a workflow outside CI writing the entry CI restores.
    - *C2a's `discord-adapter-tests` (committed) shares the key with a different extra set* (`--extra discord` against `--extra discovery --extra browser`; both install the dev group). **Left, recorded for #1905.** It is a CI job reading and writing CI's own entry, and no effect has been measured; a change would need its own delta review and campaign rerun on a committed slice. If an effect is measured, the same one-line `enable-cache: false` is the remedy.
    - *Seen, not guarded:* the YAML guard reads parsed YAML only, so an environment variable an action exports at run time is outside it. The guard compares `with` by equality, so `enable-cache: 0` would also pass; that value is off (`src/utils/inputs.ts` L22-27).
14. **Cross-job state of `ml-path.yml` (amendment 3 sweep; cut to conclusions in follow-up 3).**

    | Action | What could cross the job | Safe as written |
    |---|---|---|
    | `actions/checkout@v7` | its persisted credential: the token is `contents: read` (`ml-path.yml` `permissions`), and the cache path `.ml-cache` (`ml-path.yml:69`) and the artifact's one file (`${{ runner.temp }}/ml-path-vectors.json`, `:87`) contain neither `.git` nor the credentials file (`src/git-auth-helper.ts` L373-379, L413-429 @ `3d3c42e5aac5ba805825da76410c181273ba90b1`, the `v7` tag) | yes (as in `ci.yml`) |
    | `astral-sh/setup-uv@v5` | the shared uv cache entry: crossed before amendment 3 (item 13) | yes after P-9 |
    | `actions/cache@v5` | `.ml-cache` under its own key prefix `ml-path-models-v1-` (`ml-path.yml`); the step is skipped on `schedule` (its `if:`) | yes |
    | `actions/upload-artifact@v7` | one file, the vectors record (platform, versions, rows) | yes |

    Not listed: `actions/setup-python@v5` (P-9 passes only `python-version`) and setup-uv's `github-token`. No pinned source was read for their behaviour, and no review found a crossing there.

15. **`check --out` equal to `--reference` (amendment 3 sweep).** The script reads the reference, then writes its record over it. No exception escapes, and the exit follows the rows. It happens only in a hand run (CI writes under `runner.temp`), and the reference is tracked, so `git status` shows the overwrite. Given up, stated here.
16. **Reference row values are floats only (amendment 3; C2b review round 1, F2).** `write-reference` writes Python floats, and `json.dumps` always gives a float a `.` or an exponent, so `json.loads` returns floats. An integer could lie outside the float range (`math.isfinite` raises `OverflowError`) or, inside it, overflow `compare_rows`' integer sums of squares. Refusing integers closes both with one rule. Bool is not a float, so the separate bool exclusion goes. The diagnostic now says "not a finite float".

## 16. Review history (append-only)

- **Draft (2026-12-02).** Drafted by `claude-architect` (headless) at `481c182d`, as batch C2 of #1905 per the closure order of 2026-12-01. Not run: pytest, the mutation rows, the witnesses, any script.
- **Revision 1 (2026-12-02, after the c2flags consult and batch B3a's merge).** Revised by `claude-architect` (headless) at `8e8a2ee8`. Added the **License posture** section before section 15 (the policy's step 4; the MS MARCO statement is labelled as not read first-hand). Section 15 item 1 records F15 on #1905 instead of a separate BF; item 4 points to the new section. Section 8 step 5 and section 9 now say C2 ticks only F1, F10 and F13 and name what stays open (F2, F3, F8, F9, F12, F14, F15). Header base, section 13 and the oracle note re-verified at `8e8a2ee8`: `ci.yml` and `test_ci_shards.py` blobs unchanged; the `#1905 C1` anchors still occur once (`PROGRESS.md:37`, was `:36`; `DECISIONS.md:53`); the uv-pin citation moved to `DECISIONS.md:247`/`:250`. B3b's tracker pairs anchor inside AD-1391's entry, so P-7 and P-8 stay valid. Nothing in C2 depends on B3a or B3b: the selector is shadow-only and names none of C2's files. No SEARCH or REPLACE pair changed; scope lines (section 4, section 11) unchanged. Not run: pytest, the oracle, any script.
- **Amendment 1 (2026-12-02, after the C2a hard stop).** Revised by `claude-architect` (headless) at main `107b6dfa` (prompt commit `458bf214`).
  - *The hard stop:* the C2a Builder applied P-1 to P-6 exactly (blobs equal to the oracle's) and C2a's focused command gave `1 failed, 324 passed`. The failure was `test_discord_job_runs_the_five_adapter_files_and_fails_on_a_skip`: `assert not ['-m']`. Both campaign lanes stopped at M0 on the same failure, so no row ran.
  - *The orchestrator's reproduction* (`logs/architect/inputs/input-c2a-hardstop-20261202-1025.src.md`): `tokens[:9]` = `uv run python -m pytest -n auto -q --tb=short`; hit `(3, '-m')` over all tokens; no hit over `tokens[5:]`.
  - *The cause:* a self-conflict in P-6. The test asserts the prefix `uv run python -m pytest`, then scans every token, prefix included, against `SELECTION_FLAGS`, which holds pytest's `-m`.
  - *Decision:* scan pytest's own arguments only (`tokens[5:]`), after the prefix assertion. Rejected: dropping `-m` from `SELECTION_FLAGS` (a real `-m "not slow"` would then pass unseen), and respelling P-2's command (it matches the shard's `uv run python -m pytest` spelling on purpose).
  - *Amended lines:* P-6, the selection-flag assertion and a comment above it (`tokens` -> `tokens[5:]`). Section 7: new row C2-M10a (adds `-m "not slow"` to the discord pytest step; it is in the C2a set), since no row exercised that assertion before. Section 3, step C2a-3, and section 12, criterion 3, name C2-M10a. Section 10 (d): "among pytest's own arguments". Section 13: a row for the `uv run python -m pytest` prefix. Section 15: item 10. Test counts unchanged (28, 6, 24).
  - *Same-class sweep:* re-read P-4, P-5, the rest of P-6, P-9, P-11, P-10 and P-12 for an assertion that holds of the intent but not of the contract's own text. Nothing else found (the orchestrator's answer for this amendment lists each one).
  - No SEARCH text changed. No `UV_PIN`, `UV_JOBS`, REJECT label, timeout or cron value changed. Not run: pytest, the oracle, any script.
- **Amendment 2 (2026-12-02, after C2a review round 1 and C2b's campaign).** Revised by `claude-architect` (headless) at the C2 branch `37288d61` (amendment 1). Inputs: `logs/architect/inputs/input-c2-findings-20261202-1049.src.md` and `review-c2a-r1.md`.
  - *The findings (C2a round 1, gpt-6.1-sol, BLOCKED, two P3, injected-only, not regressions):* (1) `tests="-1" skipped="0"` exits 0; (2) `encoding="c2a-unknown-encoding"` exits 1 with a `LookupError` traceback. Blocking class: a claim in the candidate's text (the docstring's three exits) that its code does not support.
  - *The orchestrator's reproductions (the oracle's script, Python 3.12.13):* control 154/0 exit 0; `-1` exit 0; suites `-5` and `10` exit 0 (`5 tests`), so a check on the total alone is not enough; `skipped="-1"` exit 1 with the skip message; unknown encoding exit 1 (traceback); `not xml <` exit 2; `tests="abc"` exit 2 through `int()`'s message, which names no file.
  - *The survivor (C2b campaign, lanes C and D):* C2-M25 (delete the backend-name check) survived, `24 passed`. Every wrong-name case of `test_backend_rule` also had a wrong model (`chroma-default`; `local-hash`, whose `get_config()` is `{'dim': 384}`), so the model check refused it. Section 7's claim that those two cases kill C2-M25 was false.
  - *Decision A: repair, not narrow.* Narrowing the docstring to "exit 0 when the counters sum as stated" would make a fail-open shape (a negative counter) the documented contract. The repair is one helper and one handler entry. `_count` requires each of the four counters on every suite, as a run of ASCII digits (`str.isascii() and str.isdigit()`), and names the file, the suite and the attribute (`!a`, so the message is ASCII). The handler gains `LookupError`. Rejected: a check on the total (the balanced pair passes it), and recording both as follow-ups (the claim stays false).
  - *Decision B: add one isolating case.* `test_backend_rule[another-backend]` = `_FakeFunction("default", "multi-qa-MiniLM-L6-cos-v1")`, refused by the name rule alone; C2-M25's killer becomes it. Rejected: deleting the name rule (the name is the documented backend; the overlap holds only for today's fallbacks) and marking the row equivalent (a stated rule needs a test).
  - *Sweep 1, the script's docstring against its code* (shapes, then what the amended code does):

    | Shape | Before | After |
    |---|---|---|
    | negative `tests`, one suite or a balanced pair | exit 0 | exit 2 (`negative-tests`, `balanced-negative-pair`) |
    | negative `skipped` | exit 1, the skip message | exit 2 (`negative-skipped`) |
    | negative `failures`/`errors` | printed, ignored | exit 2 (same rule; no case: the four keys share one helper) |
    | `""`, `" 5 "`, `"+5"`, `"1_0"`, U+FF15 (a fullwidth 5) | `""` exit 2; the others read as 5, 5, 10, 5 | exit 2 (`empty`, `whitespace`, `plus-sign`, `underscore`, `non-ascii-digit`) |
    | `"abc"`, `"1.5"` | exit 2, message without the file | exit 2, the file and attribute named (`not-an-integer`) |
    | an absent counter | read as 0 (an absent `skipped` gave exit 0) | exit 2 (`absent-counter`); pytest writes all four (section 13) |
    | unknown XML encoding | exit 1, traceback | exit 2 (`unknown-encoding`) |
    | root not `testsuite(s)`; no `testsuite` | exit 2, untested | exit 2 (`root-not-junit`, `no-testsuite`; rows C2-M16e, C2-M16f) |
    | more digits than `int()` converts | exit 2, message without the file | unchanged; stated in the docstring and section 15, item 11 |
    | `<skipped>` child, `skipped="0"` | exit 0 | unchanged; given up and stated (docstring, section 15, item 11) |
    | nested suites | each summed | unchanged; with non-negative counters the sum's zero tests and the skip are exactly the per-suite ones, so the exit cannot change |
    | a directory or unreadable path | `OSError`, exit 2 | unchanged |

  - *Sweep 2, cases that violate two rules at once (C2b's tests and P-5):*

    | Case | Rule it isolates |
    |---|---|
    | `test_backend_rule[none]` | `is None` (deleted, `None.name()` raises) |
    | `[local-hash]`, `[chroma-default]` | none (name and model both wrong); now isolated by `[another-backend]` (name) and `[another-model]` (model, new row C2-M25a) |
    | `test_compare_refuses` x6 | one each: `missing` and `unexpected` (deleted, `len(None)` raises), `dimension`, `not-finite` (deleted, NaN passes both bounds), `max-abs-diff` (cosine 1.0), `cosine` (diff 1e-4) |
    | `test_reference_problems_names_one_defect` x3 | one each (the expected list is exact) |
    | `test_cache_bound` x2 | `size > limit` (the equality boundary is untested; no row claims it) |
    | C2-M19 (job env gains `PROBOS_EMBEDDINGS`) | two assertions kill it (the env-layer scan and the job-env equality); the scan alone guards the workflow and step layers, so new row C2-M19a mutates the workflow layer |
    | P-5's skip, empty, sums, `missing`, `malformed` | one each |
    | P-5's new cases | one each: every counter case breaks only the digit rule, in suite 1 only; `root-not-junit` holds a valid suite, so only the root rule refuses it |

    Rules with no case at all (not this class; no row claims them): `reference_problems`' `schema`, `face_model_id`, `sentences`, `generated_with`, `rows is not an object`, `is not expected` and non-finite rules. The live reference test sees only their negatives. Considered, deferred.
  - *Folded in:* W3's path (`rows["face:onet"][0]`, section 6); `actions/cache` facts and the reason to keep `@v5` (section 13, section 14, section 15, item 12).
  - *Amended lines:* header (`Revised by`, estimated counts); section 3 (C2a-2, C2a-3, C2b-4, C2b-5); P-4 (docstring, `_count`, the handler, `total`); P-5 (`_report`'s annotation, `_ONE_SUITE`, `test_junit_gate_reports_an_unreadable_report` x6, new `test_junit_gate_refuses_a_counter_that_is_not_a_count` x9); P-12 (`[another-backend]`); section 6 (counts, W3); section 7 (C2-M0, C2-M25; new C2-M16a to C2-M16f, C2-M19a, C2-M25a; the rerun and stand lists); section 8 (28, 19, 25; 72 new tests); section 10 (e); section 12 (criteria 2, 3); sections 13 to 15.
  - No SEARCH text changed (P-4, P-5 and P-12 are CREATE blocks). No `UV_PIN`, `UV_JOBS`, REJECT label, `ATOL`, `MIN_COSINE`, `CACHE_LIMIT_BYTES`, `SENTENCES`, synthetic-input formula, timeout or cron value changed. Not run: pytest, the oracle, any script.
- **Amendment 3 (2026-12-02, after C2b review round 1).** Revised by `claude-architect` (headless) at `77494e40` (C2a committed after a READY round 2). Inputs: `logs/architect/inputs/review-c2b-r1.md` (gpt-6.1-sol, BLOCKED, candidate tree `3f8e2bb9`) and `input-c2b-findings-20261202-1127.src.md`.
  - *F1 (P2, ordinary reach, not a regression):* `ml-path.yml`'s setup-uv step passed only `version`. setup-uv v5 caches by default on GitHub-hosted runners, under the key every uv job here shares, so the ML job (no dev group, no extras) could win the save on a miss and leave CI a partial cache. The orchestrator verified it first-hand from the action at `v5` (`e58605a9`), including upstream's FAQ on the same key. I re-read `action.yml`, `inputs.ts`, `setup-uv.ts`, `save-cache.ts` and the README (section 13). Added fact: the save is preceded by `uv cache prune --ci`, which keeps only wheels built from source.
  - *F2 (P3, injected-only, not a regression):* an integer outside the float range in a row raised `OverflowError` at `math.isfinite` (script `:185`), outside `_check`'s `(OSError, ValueError)`, so the result was exit 1 with a traceback where the docstring promised exit 2. The orchestrator also found `RecursionError` from a 100000-level JSON file escaping the same handler.
  - *Decision F1: (A) `enable-cache: false` on `ml-path`'s setup-uv step;* the guard (P-11-1, P-11-3, P-11-4) permits exactly that input beside the pin. New ACCEPT `cache-off`; new REJECTs `cache-on` (another cache value) and `cache-off-and-a-file` (the allowance must not reopen version-by-file), each with `_PIN_LABEL`. Every existing label and case is unchanged, and the guard still reads parsed YAML only. P-12 gains `test_ml_path_keeps_out_of_the_uv_cache_the_ci_jobs_share`. The guard change lives in P-11 (C2b's edit of the committed file), not P-6; P-6's block stays as built. Rejected (B) `cache-suffix`: the orchestrator's stated reason, a multi-GB entry, does not hold, because the prune leaves almost nothing. The real reasons are an entry that saves this job almost nothing, and a free-form input the guard would have to admit. Rejected (C): an ordinary-reach interaction. Details: section 15, item 13.
  - *Decision F2: repair.* (1) A row value must be a finite float (`isinstance(value, float) and math.isfinite(value)`; diagnostic "not a finite float"). This closes the overflow and, with it, `compare_rows`' integer sums of squares: an integer inside the float range whose square is not, such as `2**1023`, would raise `OverflowError` there, after the handler. One rule closes both, which a range check alone would not. (2) `_check` catches `RecursionError`. (3) The docstring's exit-2 sentence names each shape. The generated reference holds floats only (section 15, item 16), so it is not regenerated, and W1 to W5 stand; `test_the_reference_file_is_well_formed` re-proves it under the narrower rule.
  - *Sweep A, every exit claim of the script:*

    | Shape | Before | After |
    |---|---|---|
    | missing reference; a directory | `OSError`, exit 2 | unchanged (`missing` case) |
    | not UTF-8; not JSON; more than 4300 digits | `ValueError`, exit 2 | unchanged (`not-utf8`, `not-json` cases) |
    | JSON nested too deep | `RecursionError`, exit 1, traceback | exit 2 (`too-deep`; C2-M31) |
    | an integer outside the float range | `OverflowError`, exit 1, traceback | exit 2 (`out-of-range-integer` in both tests; C2-M29) |
    | an integer inside the range whose square is not | `OverflowError` in `compare_rows`, exit 1, traceback (by reading, not executed) | exit 2 (the same float rule) |
    | `inf` (`1e400`), `nan`, bool, str, None, nested list | exit 2 | exit 2 (`infinity` case; C2-M30) |
    | top level not an object | exit 2, untested | exit 2 (`not-an-object` in both tests; C2-M38) |
    | `--out` equal to `--reference` | the reference is overwritten, no exception | unchanged; given up (section 15, item 15) |
    | `--out` unwritable; a model load error in `check`, `fetch` or `write-reference`; `--cache-root` unreadable | exit 1 with a traceback | unchanged: the docstring's "unexpected exception" |
    | usage | exit 2 (`SystemExit` mapped) | unchanged |

  - *Sweep B, implicit inputs that cross a workflow's boundary:* section 15, item 14 (only setup-uv's cache crossed). C2a's `discord-adapter-tests` shares the setup-uv key with a different extra set: **left, recorded for #1905** (section 15, item 13). Its effect is nil, because all four extra packages ship pre-built Linux wheels that the prune removes. Amending a committed, reviewed slice for that is not worth a round.
  - *The seven rules amendment 2 left without a case:* no longer right to leave them, now that a second defect has turned up in `reference_problems`. They close cheaply, one isolating case each (`another-schema`, `another-face-model`, `another-sentence`, `no-packages`, `rows-not-an-object`, `unexpected-row`, `infinity`), plus `test_reference_problems_refuses_a_payload_that_is_not_an_object`; rows C2-M30 and C2-M32 to C2-M38.
  - *Amended lines:* header (`Revised by`, estimated tests 31 / 19 / 42); section 2 (F1 and F13 rows); section 3 (C2b-4, C2b-5, C2b-6); P-9 (`enable-cache: false` and its comment); P-11 (now P-11-1 to P-11-6); P-10 (docstring exits, `reference_problems`' docstring and value rule, `_check`'s handler); P-12 (helpers `_out_of_range`, `_reference_bytes`, `_TOO_DEEP`; one workflow test, eight one-defect cases, the not-an-object test, the premise test, `test_check_exits_2_on_an_unusable_reference` x6); P-13-2 and P-14-2 (a cache sentence); new P-13-3 and P-14-3 (the F1 bullets C2a committed); section 6 (counts); section 7 (C2-M0, C2-M13 restated; new C2-M13a to C2-M13c, C2-M21a, C2-M29 to C2-M38; the amendment-3 rerun and stand lists and lanes); section 8 (31, 19, 42; 92 new tests); section 10 ((m), (n)); section 12 (criteria 2, 3); sections 13 to 15.
  - Nothing in C2a's committed files changes except through P-11, P-13-3 and P-14-3 (C2b's pairs, whose SEARCH texts match the committed text). No `UV_PIN`, REJECT label, `ATOL`, `MIN_COSINE`, `CACHE_LIMIT_BYTES`, `SENTENCES`, synthetic-input formula, timeout or cron value changed; `UV_JOBS` gains only P-11-2's original entry. Not run: pytest, the oracle, any script.
  - *Follow-up (2026-12-02, after the orchestrator's first-hand check of amendment 3).* Verified by the orchestrator: the five C2a files after the oracle are blob-equal to `77494e40`; the C2b focused command gave 397 passed; an exit probe over 27 unusable-reference shapes found 0 escapes (6 in round 1); the 15 new rows were each killed by exactly the named test (a pre-check, not the campaign of record). Two defects in this text, repaired:
    - *The oracle reported `FAIL P-11-n: SEARCH occurs 0 times` for P-11-1 to P-11-6.* Their labels named no file, so each inherited Section 6's heading file, `.github/workflows/ml-path.yml`. Each label now opens with `tests/test_bf1008_c2_ci_workflows.py`; no SEARCH or REPLACE byte changed. On a copy with those labels, the orchestrator found all six SEARCHes matching once and the guard file ending at 338 lines (blob `1e902942c456` after P-11-6). The other `**P-` labels in sections 5, 6 and 9 (P-1 to P-10, P-12, P-7, P-8, P-13-1 to P-13-3, P-14-1 to P-14-3) each carry their own path, read line by line; the P-11 lead-in line is not a pair.
    - *C2-M13a was not isolated.* Its text, "delete `, {"version": pin, "enable-cache": False}` from that tuple", leaves `not in ({"version": pin})`, a dict, and failed 23 tests. It now reads `step.get("with") not in ({"version": pin},)`, a one-element tuple; the orchestrator ran it and exactly `[cache-off]` and `test_the_live_workflows_pass_the_lock_guard` fail.
  - *Follow-up 2 (2026-12-02, after C2b review round 2: gpt-6.1-sol, BLOCKED, staged tree `87f4e19a` on `924fa68f`; `logs/architect/inputs/review-c2b-r2.md`).* Two text claims amendment 3 added were false (both P3, ordinary reach, regressions); the orchestrator verified both first-hand. Everything else the round checked held, and the campaign of record on that candidate killed all 33 rows (lanes G 8, Y 7, S1 8, S2 10).
    - *"installs no dev group" was false.* `pyproject.toml:158-164` makes `dev` a dependency group, and uv 0.10.9 installs default groups: `uv export` lists the five pytest packages unless `--no-default-groups` is given. `ml-path.yml`'s `uv sync --locked` installs the dev group and requests no extra. The F1 account above ("no dev group, no extras", "leave CI a partial cache") is corrected here, not rewritten. Since the extras' four direct packages ship pre-built wheels that the prune removes, the ML job's save would hold what the shard's holds today: the repair is for isolation, not a measured loss (section 15, item 13).
    - *setup-uv's key does not hold the uv version.* `computeKeys` at `e58605a9`: `setup-uv-${CACHE_VERSION}-${arch}-${platform}-${pythonVersion}`, the hash of the `cache-dependency-glob` files (`**/uv.lock`, `**/requirements*.txt`; only `uv.lock` exists) and the suffix.
    - *Corrected:* P-9's comment, P-12's test comment, P-14-2's sentence, section 10 (m), section 13 (a new row), section 15, item 13 (key, the decision's gain, option C) and section 14's not-verified item on source builds. No code line, test body, count, row or label changed.
    - *Claims audited and true as written:* section 2's F13 row and P-13-2 ("neither restores nor saves the uv cache the CI jobs share"); P-11-1's and P-11-4's text (one key for every uv job; the cache input chooses neither the uv nor the lock); section 10 (i) (the `.ml-cache` key names the script); section 15, item 13's [follow-up 3: a claim about which job wins the save, false and withdrawn; item 13 now cites setup-uv README L454-456 @ v5 (`e58605a9b6da7c637471fab8847a5e5a6b8df081`) instead] and "only wheels built from source" (README; removed from item 13 in follow-up 3); item 13's discord bullet ("installs the same dev group": `--group dev`); item 14's rows; P-10's docstrings (they speak of the model cache only).
    - *Blobs and rows:* `.github/workflows/ml-path.yml` (comment), `tests/test_bf1008_c2_ml_path.py` (comment) and `DECISIONS.md` (P-14-2) change; the guard file, the script and the reference do not. By section 7's rule, lanes Y, S1 and S2 rerun (their files changed, comments only). Lane G stands: its mutated files (`ci.yml`, the guard) are unchanged, and the one file it reads that changes, `ml-path.yml`, changes only in a YAML comment, which parses to the same mapping.
  - *Follow-up 3 (2026-12-02, after C2b review round 3, a delta review of follow-up 2: BLOCKED, three P3 text findings; `logs/architect/inputs/review-c2b-r3.md`; the orchestrator verified all three against the upstream sources).*
    - *R3-1:* section 15, item 13 said the first job to *finish* on a miss wins the save; the reviewer's execution of upstream's post action showed otherwise, and the FAQ speaks of the job that starts uploading. *R3-2:* P-11-4's comment said that "neither input" (the pin nor the cache input) "chooses the uv or the lock"; the reviewer's execution showed the pin does select the uv. *R3-3:* section 15, item 14 put the persisted credential "in `.git/config`"; checkout v7 writes it to a separate file under `$RUNNER_TEMP`, which `.git/config` references.
    - *Brake decision* (round three, `logs/architect/inputs/brake-c2b-decision.md`): `Design: holds`; **continue**. Round 4 is a delta review limited to REPLACING these sentences, not correcting them: every sentence on how another project behaves is deleted or cut to the conclusion the repo relies on, plus a pinned citation.
    - *The orchestrator's correction of the brake's R3-3 wording:* "no cache or artifact path includes `.git` or `$RUNNER_TEMP`" would be false, since the artifact's one file is under `$RUNNER_TEMP` (`ml-path.yml:87`). The sentence now says the cache path (`:69`) and the artifact's file contain neither `.git` nor the credentials file.
    - *Sentences touched* (all comments or prose; no code line, test body, count, row or label):
      - P-9's comment above `enable-cache: false` (four lines);
      - P-11-4's comment (guard file line 103), now `# Exactly {version: pin}, or that plus enable-cache: false (ml-path.yml); the module docstring says why.`;
      - P-12's two comment lines in `test_ml_path_keeps_out_of_the_uv_cache_the_ci_jobs_share`;
      - P-14-2's cache sentence;
      - section 10 (m);
      - section 15: the setup-uv source line, item 13 (lead, decision, option B, discord and "seen" bullets) and item 14 (the table, cut to four rows plus a "not listed" note);
      - the audit bullet of follow-up 2, which now marks the withdrawn claim.
    - Left as they were: P-11-1's docstring (per the brake decision), P-13-2 and section 2 (each states the conclusion only).
