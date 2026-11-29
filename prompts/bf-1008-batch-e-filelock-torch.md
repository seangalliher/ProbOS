# BF-1008 batch E (#1881): filelock 3.29.0 -> 4.2.1 alone; torch 2.12.0 -> 2.13.0 (torchvision, triton, cuda-toolkit with it) and the core floor `torch>=2.13.0`; then setuptools 81.0.0 -> 84.1.0 alone

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29 (S10 taken after R6 was measured)
**Corrected by:** the orchestrator, 2026-11-29, before the build: the count of `nvidia-*` packages (15 in the lock, not 19), R10's expected failures, three phrases of D3a, D1's changelog clause and the two sentences about CI's embedding model (each re-read against its source), two substrings the contract bans in the prescribed D1 and D2 text, and the hashes filled from its rehearsals; after the build and review round 1 (two findings, both in this text): D1's account of what the probe exercised, every sentence that called the embedding model undownloadable in CI, D2's clause on stored vectors, the scope of two repository searches, and D3a's claims about torch's use of setuptools and filelock, which the orchestrator then enumerated (new report-only row R12); after review round 2 (one finding): every sentence that described the R10 import run as covering every installed distribution (it imports a selection: the top-level names the distributions list, less names that start with an underscore and a short list, plus a few ProbOS modules), the scope of R6's pattern, and S9's sentence on which ProbOS calls import filelock (the two calls R12 measured); after review round 3 (two findings) and the brake call: the count of R10's selection, the sentences that stated R12's results for ProbOS calls in general (two calls were measured), and the trackers' account of the probes' coverage, cut to conclusions with the counts left to section 7 and the PR; after review round 4 (one finding) and the second brake call: the number of ProbOS modules that R10's all-extras run added, which was stated as four and is three
**Status:** ready to build once the orchestrator fills section 3's placeholders from a rehearsal on batch D's merged files. **Owning issue:** #1881 (BF-1008), which stays open for batches F to H. No commit or PR ends it.
**Base:** main after batch D merges. Expected `pyproject.toml` LF sha256 `0a66419d53e8ede82898b23cfc03f41c44f939f4f827bce8d05dd2817f06ca37` and `uv.lock` LF sha256 `a51d2e47fb5f025d81eee3e8e0d5fe2330a2fca035f1d8c4dd3514ee0fa39bf4` (D's candidate `12244589`). If D changes, the orchestrator recomputes them. **Number:** BF-1008. No AD.
**Estimated tests:** 0 new, 0 changed, 0 removed. Validation:
- the lock oracle for three slices;
- the ML probe (outside the repository), run under the candidate and a base control, plus one mutant;
- the setuptools rows R6 and R9 to R11, and the report-only row R12, under the candidate and the control;
- 8 focused test files under both;
- the canonical gate.

**Line endings:** `pyproject.toml`, `PROGRESS.md`, `DECISIONS.md` and the ledger pair are `i/lf w/crlf`; `uv.lock` is `i/lf w/lf`. Lock hashes are LF sha256. New text is ASCII, apart from the em dash in P-T2's SEARCH and REPLACE.
**Scope:** three slices (S9, S11, S10, in that order), five commits, one review round, one canonical gate.

## 1. Problem

| Item | Evidence | Defect |
|---|---|---|
| 9 filelock alerts: 0 critical, 1 high, 6 medium, 2 low | `alerts.tsv` rows 399-408 (filelock). First patched 4.2.1 x8 and 4.0.9 x1; every range ends at `<= 4.2.0` or `<= 4.0.8` | `uv.lock:1021-1022` filelock `3.29.0` |
| 1 torch alert, low (GHSA-rrmf-rvhw-rf47, `torch.jit.script`) | `alerts.tsv` row 283: first patched 2.13.0, range `<= 2.12.1` | `uv.lock:4247-4248` torch `2.12.0`; `pyproject.toml:48` `"torch>=2.4",` |
| 2 setuptools alerts: 1 medium (GHSA-h35f-9h28-mq5c, first patched 83.0.0), 1 low (GHSA-xmj3-9gf7-h52w, 84.1.0) | `alerts.tsv` rows 284, 396 | `uv.lock:4112-4113` setuptools `81.0.0`; torch 2.12.0 requires `setuptools<82` |

## 2. Solution

- **S9:** `uv lock --upgrade-package filelock==4.2.1`. Only filelock moves (a MAJOR). filelock is not a direct ProbOS dependency, so there is no floor.
- **S11:** P-S11-1 raises the core floor to `torch>=2.13.0`, then `uv lock --upgrade-package torch==2.13.0`. torch, torchvision, triton and cuda-toolkit move; the CUDA packages are Linux-only (`sys_platform == 'linux'` markers, `uv.lock:4251-4264`).
- **S10, after S11:** `uv lock --upgrade-package setuptools==84.1.0`. Only setuptools moves (a MAJOR).
  - It must follow S11. torch 2.12.x requires `setuptools<82`; torch 2.13.0 requires `setuptools>=77.0.3` (PyPI metadata). Taken before S11, uv moved torch to 2.15.0 with the CUDA 13.2 stack (orchestrator rehearsal, 2026-11-29).
  - 84.1.0 is the lowest release outside both alert ranges.
  - setuptools is a dependency of torch only (`uv.lock:4262`), so there is no floor.
  - setuptools 82.0.0 removed `pkg_resources`. What imports it was measured before the build (DECISIONS D3a); rows R6 and R9 to R11 repeat the check in the candidate venv, and R12 records what two ProbOS calls import.
- **Compatibility:**
  - ProbOS imports filelock nowhere. The lock lists huggingface-hub (its `WeakFileLock`) and torch (its inductor and `torch.utils._filelock`) as filelock's dependants, and the two ProbOS calls R12 measured import it through huggingface-hub.
  - It reaches torch through `perception/identity.py:64-73,168-182` (facenet-pytorch) and `knowledge/embeddings.py:177-193` (sentence-transformers via chromadb).
  - torch 2.13.0 imports setuptools in one file, `torch/utils/cpp_extension.py` (scan of the candidate venv), which ProbOS does not call (search) and which the two ProbOS calls R12 measured do not import.
  - The probes check all three against the base.

Heavier designs I rejected:
- **torch 2.15.0 with setuptools:** three torch minor versions and the CUDA 13.2 stack (orchestrator rehearsal: 18 changed, 1 added, 1 removed), when torch 2.13.0 already allows setuptools 84.1.0.
- **setuptools 84.2.1, the latest release:** 84.2.x adds stable-ABI build support (setuptools changelog). 84.1.0 already lies outside both ranges.
- **setuptools in its own batch after E:** a second gate and PR for a one-package lock move whose `pkg_resources` question was measured before the build.
- **A setuptools floor in `pyproject.toml`:** setuptools is not a direct dependency. torch 2.13.0's requirement and the lock carry it.
- **filelock 4.2.12, the latest release:** it adds TypeError and PermissionError cases (changelog 4.2.5, 4.2.12). 4.2.1 is the lowest release outside all 9 ranges.
- **A permanent ML test in CI:** CI sets `PROBOS_EMBEDDINGS: local` (`ci.yml:40`), which makes ProbOS's embedding function return none (`embeddings.py:170-173`); the comment at `ci.yml:37-39` gives Chroma's default ONNX embedding function as the reason. A permanent ML test is left to the follow-up issue.

## 3. The lock oracle (uv 0.10.9; LF sha256)

| Input | Value |
|---|---|
| uv | `uv 0.10.9 (f675560f3 2026-03-06)` |
| `pyproject.toml` before (D's) | `0a66419d53e8ede82898b23cfc03f41c44f939f4f827bce8d05dd2817f06ca37` |
| `pyproject.toml` after P-S11-1 | `9b761d03a82f937cdb729582a8666b1b3381154f2a12ff54ec64bf77c21c0538` |
| `uv.lock` before S9 (D's) | `a51d2e47fb5f025d81eee3e8e0d5fe2330a2fca035f1d8c4dd3514ee0fa39bf4` |
| `uv.lock` after S9 | `5971d74847292ef35f2eecd68ea3ff17db395d6f9b153faf77ce9c47df02fd0e` |
| `uv.lock` after S11 | `3fdc5609ee6507642e689988c84e5e0ed3f2e2e6acc2b126554b45ef307b58cd` |
| `uv.lock` after S10 | `9a392c9234543e07661c5aee4fcd48f9ab5a065ee52b6512a9875dcf9aecad9e` |
| `probe_e_ml.py` | `7902b9176cc902f82a03bd971f5d4296bc7271affe1d399e88197b83f2d7ea8a` |
| `probe_pkg_resources_import.py` | `4ada38ceea94e9a1bf7872e6ec61f69c937d14e07c8adf254e7580128694ab39` |

| Slice | Package | From | To |
|---|---|---|---|
| S9 | filelock | 3.29.0 | 4.2.1 (MAJOR, named) |
| S11 | torch | 2.12.0 | 2.13.0 (minor) |
| S11 | torchvision | 0.27.0 | 0.28.0 (paired with torch) |
| S11 | triton | 3.7.0 | 3.7.1 (Linux; torch 2.13.0 requires `==3.7.1`) |
| S11 | cuda-toolkit | 13.0.2 | `13.0.3.0` (Linux; torch 2.13.0 requires `==13.0.3`, which uv writes as 13.0.3.0) |
| S10 | setuptools | 81.0.0 | 84.1.0 (MAJOR, named) |

- **The S9 and S11 values** (hashes, `probe_e_ml.py`'s sha256, the cuda-toolkit version, the package counts, LOCK-S11's `Updated` and diff-script lines) come from the orchestrator's rehearsal on D's final files on 2026-11-29. uv 0.10.9; the two slices commute: both pins in one command give `3fdc5609ee6507642e689988c84e5e0ed3f2e2e6acc2b126554b45ef307b58cd`.
- **S10's hash** (the table above) comes from the orchestrator's rehearsal of `uv lock --upgrade-package setuptools==84.1.0` on the after-S11 lock (2026-11-29, uv 0.10.9). The rehearsal showed:
  - only setuptools moved (81.0.0 to 84.1.0);
  - names 198 -> 198, MAJOR moves 1;
  - `uv lock --check` passed;
  - the same hash from all three pins in one command, run on D's lock.

  The earlier 84.2.1 rehearsal's hash does not apply. A rehearsal that moves any other name is a re-slice stop for the Architect.
- **The second probe's hash** is the sha256 (LF) of the orchestrator's `probe_pkg_resources_import.py`, the script that wrote `r6-plain.json` and `r6-block.json`.
- The Builder hard-stops if an angle-bracket placeholder remains other than `<build-date>`.
- **Re-slice stops for the Architect:**
  - a moved name outside this table, other than `cuda-bindings` or an `nvidia-*` package that torch 2.13.0 pins;
  - an added or removed name;
  - any MAJOR in S11;
  - S10 moving any name but setuptools.
- **Root lines:** outside the package blocks, S11 changes exactly one root line, to `{ name = "torch", specifier = ">=2.13.0" },` (it is `">=2.4"` at `uv.lock:3012`). S9 and S10 change no root line.
- **Yank check** (batch A, section 3): `bf1008_yankcheck.py filelock==4.2.1 torch==2.13.0 torchvision==0.28.0 triton==3.7.1 cuda-toolkit==13.0.3.0 setuptools==84.1.0`, run when the oracle is derived and again before the gate. It must print `checked 6; yanked or unknown 0`.
- PyPI JSON read on 2026-11-29:
  - filelock 4.2.1: `yanked false`, `requires_python >=3.11`, a `py3-none-any` wheel.
  - torch 2.13.0: `yanked false`; `cp312-cp312-win_amd64` is 122,057,313 bytes and `cp312-cp312-manylinux_2_28_x86_64` is 526,605,292 bytes.
  - setuptools 84.1.0: not yanked, `requires_python >=3.10`.

## 4. Operation order and commits

Every commit body ends with the line `Refs #1881.` Stage explicit paths only; never `git add -A`.

1. **The orchestrator commits this contract.** Subject: `Build prompt for Dependabot security updates batch E (filelock 4.2.1, torch 2.13.0, setuptools 84.1.0)`. Path: `prompts/bf-1008-batch-e-filelock-torch.md`.
2. **The Builder builds, in this order:**
   - the preconditions (6.2);
   - LOCK-S9;
   - P-S11-1;
   - LOCK-S11;
   - LOCK-S10;
   - the section 7 Builder rows;
   - P-T1 and P-T2;
   - the ledger: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`, then the same command with `--check`.

   It stages six paths:
   - `pyproject.toml`, `uv.lock`;
   - `PROGRESS.md`, `DECISIONS.md`;
   - `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.

   It records `git write-tree` as `T_review`, keeps `after-S9.uv.lock` and `after-S11.uv.lock`, and stops without committing.
3. **The orchestrator runs one Diff Reviewer round** (section 9). After any repair, it re-stages and records a new `T_review`.
4. **Commits, by the orchestrator.** Each is `git commit -m ... -- <paths>`, followed by `git show --stat HEAD`. Stop on an unexpected file or on more than 200 deletions.
   - **S9:**
     - First copy `%TEMP%\bf1008\after-S9.uv.lock` over `uv.lock`, then `git add uv.lock`. Its hash must be `5971d74847292ef35f2eecd68ea3ff17db395d6f9b153faf77ce9c47df02fd0e`.
     - Subject: `Lock: filelock 4.2.1, a major version alone`. Path: `uv.lock`.
   - **S11:**
     - First copy `%TEMP%\bf1008\after-S11.uv.lock` over `uv.lock`, then `git add uv.lock`. Its hash must be `3fdc5609ee6507642e689988c84e5e0ed3f2e2e6acc2b126554b45ef307b58cd`.
     - Subject: `Lock: torch 2.13.0 with torchvision, triton and cuda-toolkit; the core torch floor rises to match`. Paths: `pyproject.toml uv.lock`.
   - **S10:**
     - First copy the reviewed lock back (`git show <T_review>:uv.lock`, LF), then `git add uv.lock`. Its hash must be `9a392c9234543e07661c5aee4fcd48f9ab5a065ee52b6512a9875dcf9aecad9e`.
     - Subject: `Lock: setuptools 84.1.0 after torch 2.13.0, a major version alone`. Path: `uv.lock`.
   - **Trackers:** subject `Trackers: Dependabot security updates batch E`. Paths: the four tracker paths.
   - **Then:** `git rev-parse HEAD^{tree}` must equal `T_review`, and `git status --porcelain` must list none of the six paths.
5. **The main session gates** (section 8).
6. **The PR** (section 10).

After any merge of the base, regenerate the ledger; never edit it by hand.

**Banned in BF-1008 text** (trackers, subjects, PR body):
- the substrings fix, clos and resolv, in any case. That rules out "prefix", "suffix", "bugfix", "close", "disclose" and "closure", and also the class name containing "Resolver": write "the face-embedding identity in `perception/identity.py`";
- in any case, the ledger status words RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED and LANDED (`scripts/gen_ad_ledger.py:126-131`).

The PROGRESS headline's only status word is the "open" in "#1881 stays open".

## 5. Builder: may and may not

- **May:**
  - apply P-S11-1, P-T1 and P-T2;
  - run LOCK-S9, LOCK-S11 and LOCK-S10, batch A's scratch scripts (kept outside the repo), the hash command and `uv lock --check`;
  - run the section 7 Builder rows under `d:/ProbOS/.venv`;
  - run the ledger generator, `git diff --check`, `git diff --stat` and `git write-tree`.
- **May not:**
  - run `uv sync`, `uv run`, `uv add`, `uv remove`, `uv pip`, `pip`, or `uv lock` without a pin;
  - install anything;
  - edit `pyproject.toml` beyond P-S11-1. The floors from batches B to D (`:60` cryptography, `:77` pillow, the discord extra) and `[build-system]` stay;
  - edit `uv.lock` by hand, or touch `src/`, `tests/`, `.github/`, `docker/`, `ui/` or `desktop/`;
  - take anything from #1885 or comment on it;
  - run the probes, the focused files under the scratch venvs, or the gate;
  - commit or push;
  - add an AD or BF number.
- **Hard stop (report to the Architect):**
  - a SEARCH that does not match after normalising line endings;
  - a placeholder left in section 3;
  - a `uv --version` other than section 3's, or any `UV_*` variable other than `UV_CACHE_DIR`;
  - a precondition hash other than section 3's, or `uv lock --check` failing on the base;
  - `uv lock` printing anything besides `Using CPython ...`, `Resolved <n> packages in <t>` and 6.2's `Updated` lines, including any `warning:` line;
  - diff-script output other than 6.2's;
  - a result hash other than section 3's;
  - a Builder row red;
  - `gen_ad_ledger.py --check` failing.

## 6. Implementation

### Section 1: the torch floor

**P-S11-1** (`pyproject.toml`; unique: the file's only `"torch>=` requirement)

SEARCH:
```
    # importing nn in <2.4 path). Explicit pin so `uv sync` always
    # lands a compatible torch.
    "torch>=2.4",
    "importlib-metadata<8; python_version>='3.12'",
```
REPLACE:
```
    # importing nn in <2.4 path). Explicit pin so `uv sync` always
    # lands a compatible torch.
    "torch>=2.13.0",  # 2.13.0 is the security floor (#1881); the >=2.4 reason above still holds
    "importlib-metadata<8; python_version>='3.12'",
```

### Section 2: the LOCK slices

**6.2 Tools and preconditions.**
- **Scripts:** copy `bf1008_lockdiff.py` verbatim from `prompts/bf-1008-batch-a-dependabot-and-locks.md` (section 5, the 6.3 block) into `%TEMP%\bf1008\`, and run it with `-I`. Use batch A's hash command under `d:/ProbOS/.venv/Scripts/python.exe -I`.
- **Preconditions:**
  - `uv --version` matches section 3; record `(Get-Command uv).Source`;
  - `Get-ChildItem env:UV_*` shows nothing but `UV_CACHE_DIR`;
  - both base hashes equal section 3's;
  - `uv lock --check` passes.
- **Each slice runs:**
  ```
  Copy-Item uv.lock $env:TEMP\bf1008\before-<S>.uv.lock
  uv lock --upgrade-package <pin>
  uv lock --check
  d:/ProbOS/.venv/Scripts/python.exe -I $env:TEMP\bf1008\bf1008_lockdiff.py $env:TEMP\bf1008\before-<S>.uv.lock uv.lock
  Copy-Item uv.lock $env:TEMP\bf1008\after-<S>.uv.lock
  ```

| Slice | `<pin>` | `uv lock` must print (besides `Using CPython` and `Resolved <n> packages`) | Diff script must print exactly | Hash |
|---|---|---|---|---|
| LOCK-S9 (before P-S11-1) | `filelock==4.2.1` | `Updated filelock v3.29.0 -> v4.2.1`; `<n>` = `199` | `changed  filelock 3.29.0 -> 4.2.1  MAJOR` / `names: 198 -> 198; MAJOR moves 1; top-level keys equal: True` | `5971d74847292ef35f2eecd68ea3ff17db395d6f9b153faf77ce9c47df02fd0e` |
| LOCK-S11 (after P-S11-1) | `torch==2.13.0` | `Updated cuda-toolkit v13.0.2 -> v13.0.3.0`, `Updated torch v2.12.0 -> v2.13.0`, `Updated torchvision v0.27.0 -> v0.28.0` and `Updated triton v3.7.0 -> v3.7.1` (one line per moved name in section 3); `<n>` = `199` | `changed  cuda-toolkit 13.0.2 -> 13.0.3.0` / `changed  torch 2.12.0 -> 2.13.0` / `changed  torchvision 0.27.0 -> 0.28.0` / `changed  triton 3.7.0 -> 3.7.1` / `names: 198 -> 198; MAJOR moves 0; top-level keys equal: True` | `3fdc5609ee6507642e689988c84e5e0ed3f2e2e6acc2b126554b45ef307b58cd` |
| LOCK-S10 (after LOCK-S11, never before) | `setuptools==84.1.0` | `Updated setuptools v81.0.0 -> v84.1.0`; `<n>` = `199` | `changed  setuptools 81.0.0 -> 84.1.0  MAJOR` / `names: 198 -> 198; MAJOR moves 1; top-level keys equal: True` | `9a392c9234543e07661c5aee4fcd48f9ab5a065ee52b6512a9875dcf9aecad9e` |

- `git diff -U0` between each slice's before and after copies must show hunks only inside the moved packages' blocks. S11 may also change the root line in section 3.
- Paste each slice's `uv lock` output, diff-script output, hunk headers and hashes into the build report verbatim.

### Section 3: trackers

**P-T1** (`PROGRESS.md`). Insert above the newest entry at build time; on the expected base that is batch D's.
- If main has moved, use the newest entry's first line as the SEARCH's third line, and repeat it in REPLACE.
- Replace `<build-date>` with the UTC build date.
- The hash abbreviations (`5971d748...fd0e`, `3fdc5609...58cd` and `9a392c92...ad9e`) are already written out below.

SEARCH:
```
# ProbOS Progress

**BF-1008 batch D (2026-11-29), #1881 -- aiohttp 3.12.15 -> 3.14.4 (yarl 1.23.0 -> 1.25.1 with it): the discord extra trades its `<3.13` cap for `aiohttp>=3.14.4` and `discord.py>=2.7.1`, and Dependabot no longer ignores aiohttp; #1881 stays open for batches E to H.**
```
REPLACE:
```
# ProbOS Progress

**BF-1008 batch E (<build-date>), #1881 -- filelock 3.29.0 -> 4.2.1, a major version alone; torch 2.12.0 -> 2.13.0 (torchvision, triton and cuda-toolkit with it) with the core floor raised to `torch>=2.13.0`; then setuptools 81.0.0 -> 84.1.0, a major version alone; #1881 stays open for batches F to H.**
- **S9, lock.** uv 0.10.9, `uv lock --upgrade-package filelock==4.2.1`. Only filelock moved; lock sha256 (LF) `5971d748...fd0e`. 4.2.1 is the lowest release outside all 9 filelock alert ranges (0 critical, 1 high, 6 medium, 2 low), per the alert list. No tracked file imports filelock (`git grep` over the 6,132 files at batch D's merge); the embedding model's download takes huggingface-hub's lock (probe row R3 finds the hub's `.locks` folder afterwards), and DECISIONS D1 records what the probe did not exercise.
- **S11, lock.** uv 0.10.9, `uv lock --upgrade-package torch==2.13.0` after the floor edit. torch, torchvision, triton and cuda-toolkit moved, no major version; lock sha256 (LF) `3fdc5609...58cd`. 2.13.0 is the first patched release of the one torch alert (low), per the alert list. The CUDA and triton packages install on Linux only (lock markers).
- **S10, lock.** uv 0.10.9, `uv lock --upgrade-package setuptools==84.1.0` after S11, since torch 2.12.x requires `setuptools<82` (PyPI metadata). Only setuptools moved; lock sha256 (LF) `9a392c92...ad9e`. 84.1.0 is the lowest release outside both setuptools alert ranges (1 medium, 1 low), per the alert list. It has no `pkg_resources` (setuptools changelog, 82.0.0); DECISIONS D3a records what was checked for it before the build and in the candidate.
- **Checks.** Probes outside the repository compared the candidate with a base control; their sha256s and outputs are in the PR. The ML probe checked `FileLock` and `SoftFileLock` contention, huggingface-hub's `WeakFileLock`, a fresh download of the embedding model, and sentence-transformers vectors and facenet-pytorch embeddings of given inputs (cosine similarity at least 0.9999). With `pkg_resources` absent, the modules that the contract's row R10 selects and `torch.utils.cpp_extension` imported, and row R12 recorded which modules two ProbOS calls import (DECISIONS D3a). CI sets `PROBOS_EMBEDDINGS: local` (`ci.yml:40`), which makes ProbOS's embedding function return none (`embeddings.py:170-173`), so the probe, not CI, checks that function's encode path with the downloaded model.
- **Expected effect.** 12 alerts should clear once main's lock changes (0 critical, 1 high, 7 medium, 4 low); the orchestrator counts them after the merge. Contract `prompts/bf-1008-batch-e-filelock-torch.md`.

**BF-1008 batch D (2026-11-29), #1881 -- aiohttp 3.12.15 -> 3.14.4 (yarl 1.23.0 -> 1.25.1 with it): the discord extra trades its `<3.13` cap for `aiohttp>=3.14.4` and `discord.py>=2.7.1`, and Dependabot no longer ignores aiohttp; #1881 stays open for batches E to H.**
```

**P-T2** (`DECISIONS.md`). Insert under the era heading, above the newest entry at build time, with the same rule for the third line.

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch D -- aiohttp 3.14.4 with yarl 1.25.1; the discord extra's cap becomes a floor (2026-11-29, #1881)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch E -- filelock 4.2.1, torch 2.13.0 and setuptools 84.1.0 in three lock slices (<build-date>, #1881)

- *Scope.* One line of `pyproject.toml` (the torch floor) and `uv.lock` in three slices. Contract `prompts/bf-1008-batch-e-filelock-torch.md`.
- *D1, filelock.* 4.2.1 is the first patched version of 8 of the 9 alerts, and every range ends at or below 4.2.0 (alert list). The release notes of 4.0.0 describe one incompatible change, to the on-disk protocol of `SoftReadWriteLock`: old and new participants on one lock path do not exclude each other. No file tracked at batch D's merge names that class (`git grep` over 6,132 files), and huggingface-hub 1.13.0 imports only `BaseFileLock`, `FileLock`, `SoftFileLock` and `Timeout` from filelock (line 12 of the module that defines `WeakFileLock`). Its `WeakFileLock` calls `FileLock(lock_file, timeout=..., mode=0o664)` and switches to `SoftFileLock` only when that raises a `NotImplementedError` whose text contains `use SoftFileLock instead` (lines 90-110 of the same module). The probe checked `FileLock` and `SoftFileLock` contention directly (R1), `WeakFileLock` itself (R2; the lock it took was a `WindowsFileLock`), and the sentence-transformers model download of R3, which takes huggingface-hub's lock (R3 requires the hub's `.locks` folder afterwards). It did not exercise the fallback: R1 builds its `SoftFileLock` directly, no filesystem without flock was tried, and the report-only row R7 found the trigger text in neither filelock version's files. The notes of 4.2.5 and 4.2.12 add a `TypeError` for a `blocking` argument that is not a `bool` and a `PermissionError` for a lock file another account owns under a sticky directory, so the lowest release outside the ranges was taken. filelock is not a direct dependency (`pyproject.toml` does not name it; the lock lists huggingface-hub and torch as its dependants), so there is no floor.
- *D2, torch.* 2.13.0 is the first patched version of the one low alert, which concerns `torch.jit.script`. `src/`, `tests/` and `scripts/` call no `torch.jit` (grep). The floor rises to `torch>=2.13.0`, for batch B's D2 reason. The probe found the facenet-pytorch embedding of one given input and the sentence-transformers vectors of given sentences equal to the base's within cosine similarity 0.9999; no stored vector or enrolled face embedding was compared. The PyPI wheels are about the same size as 2.12.0's (Windows CPU 122 MB, Linux 527 MB).
- *D3, setuptools 84.1.0 after torch.* Its two alerts are GHSA-h35f-9h28-mq5c (medium, first patched 83.0.0: MANIFEST.in exclusions when an sdist is built, on macOS APFS or HFS+) and GHSA-xmj3-9gf7-h52w (low, first patched 84.1.0: reached only through the deprecated `setup_requires` when `setup()` runs outside a PEP 517 frontend), per the alert list and setuptools' changelog. In the lock, setuptools is a dependency of torch only. torch 2.12.x requires `setuptools<82` and torch 2.13.0 requires `setuptools>=77.0.3` (PyPI metadata), so this slice follows S11; tried first, uv moved torch to 2.15.0 with the CUDA 13.2 stack (rehearsal). 84.1.0 is the lowest release outside both ranges; 84.2.x adds stable-ABI build support (changelog) and was not taken. No floor is added, as setuptools is not a direct dependency; `[build-system]` `setuptools>=68.0` is unchanged.
- *D3a, `pkg_resources`.* setuptools 82.0.0 removed it (changelog). Measured on 2026-11-29, before the build:
  - No file tracked at batch D's merge names it (`git grep` over 6,132 files); the files this batch adds name it in prose.
  - In a Windows venv synced from the S11 lock with every extra, the only lines that begin `import pkg_resources` or `from pkg_resources`, outside setuptools itself, are:
    - function-level ones in three onnxruntime benchmark helpers under `onnxruntime/transformers/`, which ProbOS does not import (it imports `onnxruntime` only at `scripts/kokoro_worker.py:196`);
    - a guarded block in pytest's `monkeypatch.py` (`:350-352`), which runs only when `pkg_resources` is already loaded.

    The other mentions are comments and strings.
  - Importing the modules that the import probe selects (its rule is the contract's row R10) gave the same results with `pkg_resources` made unimportable as without it. The two failures, cairocffi and cairosvg (no native cairo library on Windows), were the same in both.
  - Eight locked packages that a Windows Python 3.12 environment does not install (their lock markers exclude Windows, or Python before 3.13) were read from their PyPI wheels: triton, uvloop, secretstorage, jeepney, audioop-lts, cuda-bindings, cuda-pathfinder and cuda-toolkit (whose wheel holds no Python file). None names it on any line.
  - In the candidate venv, where `pkg_resources` is absent (R9), the line scan found only files from the list above (R6), the selected modules gave the same results as under the control, which has `pkg_resources` (R10), and `torch.utils.cpp_extension` imported (R11).
  - A scan of the Windows wheel of torch 2.13.0 in the candidate venv finds setuptools imported in one file, `torch/utils/cpp_extension.py` (the one other textual hit, `torch/_dynamo/backends/registry.py:31`, sits in a docstring example), and filelock imported in six: `torch/utils/_filelock.py`, a function-level import in `torch/_inductor/debug.py` and four under `torch/_inductor/runtime/caching/`. Row R12 made two ProbOS calls in one process, the embedding function with one encode and then the face-embedding model loader with one forward pass. They imported none of `setuptools`, `pkg_resources` and `torch.utils.cpp_extension`, and none of `torch.utils._filelock`, `torch._inductor.runtime.caching` and `torch._inductor.debug`; they imported `filelock` once, from the huggingface-hub module that defines `WeakFileLock`, and they imported `torch._dynamo` and `torch._inductor`. The results are the same under the base.
- *D4, what CI sees.* CI installs the Linux CUDA wheels for torch (the install step of batch D's CI run downloads `nvidia-*` and `triton` packages); triton and cuda-toolkit move by patch versions, and CI's locked sync now installs setuptools 84.1.0. CI sets `PROBOS_EMBEDDINGS: local` (`ci.yml:40`), which makes ProbOS's embedding function return none (`embeddings.py:170-173`), so the probe, not CI, checks that function's encode path with the downloaded model.
- *Not claimed.* No alert counts as cleared until GitHub reports it after the merge. ProbOS calls no `torch.compile` and no `cpp_extension` (searches of `src/`, `tests/` and `scripts/`). huggingface-hub's fallback to `SoftFileLock` was not exercised (D1). The onnxruntime benchmark helpers would raise if called. The 15 `nvidia-*` wheels hold binary libraries and were not scanned. `torch.utils.cpp_extension` was imported (R11), not run, and torch's inductor path was not exercised. No Linux environment was run before the pull request's CI. The import rows imported a selection of modules (row R10's rule), not every module of every package, and R12 measured two ProbOS calls and no others.
- *Reversal.* Revert the S10 commit, the S11 commit (lock and floor together), the S9 commit, or a combination. S10 needs S11, because torch 2.12.x caps setuptools below 82, so reverting S11 means reverting S10 first.

### BF-1008 batch D -- aiohttp 3.14.4 with yarl 1.25.1; the discord extra's cap becomes a floor (2026-11-29, #1881)
```

## 7. Checks

| Who and when | Command | Discriminates |
|---|---|---|
| Builder, after LOCK-S10 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1008_dependabot_config.py tests/test_ad1219_advertised_libraries_are_installed.py -q -n 0` | pyproject still parses; the declared-library rule holds |
| Builder | 6.2 for all three slices | each lock equals the oracle |
| Builder, trackers | `gen_ad_ledger.py --check` | the ledger pair is current |
| Main session, step 3 | the ML probe under C, then G, then the mutant under G | the filelock users and the torch numerics, which no CI test exercises |
| Main session, step 3 | R9 to R11 under C, then G; R6 under G | setuptools 84.1.0 against the files R6 lists, the modules R10 imports and torch's setuptools user |
| Main session, step 3 | R12 under C, then G (report-only) | which of setuptools, `pkg_resources`, `torch.utils.cpp_extension` and filelock two ProbOS calls (one encode, one face-model forward pass) import |
| Main session, step 4 | the 8 focused files under G and C | the ML import chain and embedding tests on the candidate |

**Focused files (8):**
```
tests/test_bf313_ml_stack_smoke.py tests/test_bf139_140_probe_hardening.py tests/test_bf657_local_embedding_fallback.py
tests/test_embeddings.py tests/test_bf919_model_download_guard.py tests/test_ad742b_face_embedding_identity.py
tests/test_ad1219_advertised_libraries_are_installed.py tests/test_bf1008_dependabot_config.py
```
- A file that fails under G and passes under C is a hard stop for the Architect.
- A skip is report-only. Record it, for example bf139_140's model skips (`:229,262`).

**The probe, `probe_e_ml.py`** (written by the orchestrator, kept outside the repository, sha256 `7902b9176cc902f82a03bd971f5d4296bc7271affe1d399e88197b83f2d7ea8a`).
- `run <out.json> <scratch-dir>` sets `HF_HOME` and `TORCH_HOME` to new empty folders under `<scratch-dir>`, unsets `PROBOS_EMBEDDINGS` and `HF_HUB_OFFLINE`, and writes:
  - **R0 versions:** torch, torchvision, filelock, huggingface_hub, sentence_transformers, facenet_pytorch, setuptools, `sys.version`, and `torch.cuda.is_available()`.
  - **R1 filelock:** in a temp dir, `filelock.FileLock(p, timeout=0.2, mode=0o664)` is held by thread A. A second instance's `acquire(timeout=0.2)` in the main thread must raise `filelock.Timeout`. After A releases, the second acquires. The same for `SoftFileLock`. Record `ok` per lock type.
  - **R2 hf lock:** `with huggingface_hub.utils.WeakFileLock(p): ...` enters and exits. Record `ok`.
  - **R3 encode:** `probos.knowledge.embeddings.get_embedding_function()`. The returned object's class name must be `SentenceTransformerEmbeddingFunction` (not the fallback, `embeddings.py:194-211`), and `<HF_HOME>/hub/.locks` must exist afterwards (the download took huggingface-hub's lock). Encode three fixed ASCII sentences and record the vectors.
  - **R4 face:** `probos.perception.identity.IdentityResolver._load_models()` (ProbOS's own construction, `identity.py:64-73`). Under `torch.no_grad()`, run the resnet on a `(1,3,160,160)` float32 tensor built from `numpy.random.RandomState(0).uniform(-1, 1, ...)`, and record the 512 values. Then run the MTCNN on a PIL image from `RandomState(1)` uint8 `160x160x3`, and record `None` or the output shape.
- `compare <control.json> <candidate.json>` prints `COMPARE OK` only if:
  - R1 to R3 are `ok` in both;
  - every R3 vector and the R4 vector have cosine similarity of at least 0.9999 between the two runs;
  - R4's MTCNN outcome is equal;
  - R0 shows filelock 4.2.1, torch 2.13.0 and setuptools 84.1.0 in the candidate, and 3.29.0, 2.12.0 and 81.0.0 in the control.

  Otherwise it prints `COMPARE FAILED: <row>`. It also prints every cosine value and each pair's maximum absolute difference.
- **Mutant:** `run --mutant other-input` replaces the first sentence and makes the R4 input all zeros. `compare control <mutant>` must print `COMPARE FAILED`. A mutant that prints `COMPARE OK` voids the probe: hard stop for the Architect.
- **Report-only:**
  - **R5:** the cosine values and maximum differences.
  - **R7:** `rg --no-ignore -n "use SoftFileLock instead" <G>\Lib\site-packages\filelock`. A count of 0 means huggingface-hub's fallback on filesystems without flock (`_fixes.py:105`) would not trigger. Record it for the follow-up issue; the vessel is Windows and does not use that path.
  - **R8:** `torch.cuda.is_available()` under G (expected False on this machine).
  - **R12:** `probe_runtime_imports.py` (sha256 `42d2810e15fb5b336add7c9f4f98534dd94ac1cfb903890b3bde0fe37d624648`), run as `python -I -B <probe> <hf_home> <torch_home> <out.json>` under C and under G, with the model folders an ML probe run under that venv filled (so nothing downloads). In one process it makes two ProbOS calls, the embedding function with one encode and then the face-embedding model loader with one forward pass, and records after each stage which of `setuptools`, `pkg_resources`, `torch.utils.cpp_extension`, `filelock`, `torch.utils._filelock`, `torch._inductor.runtime.caching`, `torch._inductor.debug`, `torch._dynamo` and `torch._inductor` are imported. It stops if one is imported at the start or if the embedding function is the fallback. Record both outputs; a difference between C and G is a finding for the Architect, not a hard stop. A companion run of the same two calls under `python -I -B -X importtime` (stderr kept) names the importer of `filelock`: read the line of `filelock` and, repeatedly, the first shallower line after it; its premise is exactly one `filelock` line.

**The setuptools rows (hard).** These run under C and G, with `-I -B`, from a directory outside both checkouts.
- **R9, absence is real:** `<python> -I -B -c "import importlib.util as u, setuptools; print(setuptools.__version__, u.find_spec('pkg_resources'))"`.
  - G must print `84.1.0 None`.
  - C must print `81.0.0` followed by a spec.
  - Any other G output voids R10: hard stop for the Architect.
- **R10, the selected modules import:** run `probe_pkg_resources_import.py` (sha256 `4ada38ceea94e9a1bf7872e6ec61f69c937d14e07c8adf254e7580128694ab39`) in the mode that wrote `r6-plain.json`, under C (`c-r10.json`) and under G (`g-r10.json`). The probe imports the top-level names that the installed distributions list (`importlib.metadata.packages_distributions()`), except names that start with an underscore and a fixed list (setuptools, `pkg_resources`, pip, wheel, `distutils-precedence`, `pythonwin` and `win32com`), plus the ProbOS modules it names that the list lacks (three under each CI-recipe venv): 153 modules under each CI-recipe venv, 150 top-level names and the three ProbOS modules. It is not an import of every module of every package.
  - **Pass:** every module that imports under C imports under G, and G's failures are exactly C's failures (none are expected: neither CI-recipe venv installs cairocffi or cairosvg, the two that failed in the all-extras run for lack of a native cairo library on Windows).
- **R11, torch's setuptools user:** `<python> -I -B -c "import torch.utils.cpp_extension as c; print(c.BuildExtension.__mro__[1].__module__)"`.
  - It must exit 0 under both. Record the printed module.
- **R6, static list under G:** `rg --no-ignore -l -g "*.py" "^\s*(import|from) pkg_resources" <G>\Lib\site-packages`, minus `setuptools\`.
  - **Pass:** the list holds only files from D3a's list (onnxruntime's three `transformers` benchmark helpers and `_pytest\monkeypatch.py`), or fewer. Paste it.
- **Stop rules:**
  - **A red S10 row:** any of R6, R9, R10 or R11, or a focused-file or gate red whose output names `pkg_resources` or `setuptools`. It is a hard stop for the Architect before the gate goes further. The expected ruling drops S10 only:
    - remove its commit;
    - replace its tracker lines with text the Architect supplies;
    - re-sync G from the S11 lock;
    - rerun section 8 from step 1.
  - **Any other red** in a probe row or a focused file stops the whole candidate, as before.

## 8. Scratch venvs and the gate (main session only)

1. **Venv G, the candidate.** As batch B section 8 step 1, in a new empty directory such as `G:\probos-scratch\bf-1008-e\venv`: `uv sync --locked --python 3.12 --group dev --extra discovery --extra browser` from the candidate worktree. Record `python -VV` and R0.
2. **Venv C, the control.** The same command, from a checkout of the base commit (main after D), in a second new empty directory. It must report filelock 3.29.0, torch 2.12.0 and setuptools 81.0.0. Use C rather than the vessel's `.venv`: that venv has sentence-transformers 5.4.1 and a `+cpu` torch build the lock does not carry. Afterwards `Remove-Item env:UV_PROJECT_ENVIRONMENT`, and make sure `VIRTUAL_ENV` is unset.
3. **Probes:**
   - `<C>\Scripts\python.exe -I -B <probe> run c.json <dirC>`;
   - then the same under G (`g.json`);
   - then the mutant under G;
   - then `compare` both ways;
   - then R9, R10 and R11 under C and G, R6 under G, and R12 under C and G.

   Keep every output.
4. **Focused files** under G and C: `<python> -m pytest <8 files> -q -n 0`, from the candidate worktree for G and from the base checkout for C.
5. **Preflight.** `<G>\Scripts\python.exe scripts/run_test_gate.py --label bf-1008-e-preflight --preflight-only`. It must exit 0, and its `probos import:` line must point into the materialized gate tree.
6. **Gate.** Merge the base into the candidate first, then run `<G>\Scripts\python.exe scripts/run_test_gate.py --label bf-1008-e --receipt logs/gates/bf-1008-e.receipt.json`. Do not pass `--workers`.
   - A red in a section 7 file, or one that names `pkg_resources` or `setuptools`, is a hard stop for the Architect.
   - Any other red is triaged under the Gate workers order.

## 9. Review (one round, `git diff --cached`, after the Builder stops)

The Copilot Diff Reviewer (`gpt-6.1-sol`), briefed with these properties:
1. **The index holds exactly the six section 4 paths.**
2. **`pyproject.toml` changes only by P-S11-1.** `:2` (`[build-system]`), `:60`, `:77`, the discord extra and every other line are unchanged.
3. **`uv.lock`:**
   - its LF sha256 equals `9a392c9234543e07661c5aee4fcd48f9ab5a065ee52b6512a9875dcf9aecad9e`;
   - the diff script, run between `git show HEAD:uv.lock` and the index copy, prints the S9 `changed` line, the four S11 `changed` lines (cuda-toolkit, torch, torchvision, triton), the S10 `changed` line and `names: 198 -> 198; MAJOR moves 2; top-level keys equal: True`;
   - every hunk lies in a section 3 package block or the one root line;
   - `after-S9.uv.lock` hashes to `5971d74847292ef35f2eecd68ea3ff17db395d6f9b153faf77ce9c47df02fd0e` and `after-S11.uv.lock` to `3fdc5609ee6507642e689988c84e5e0ed3f2e2e6acc2b126554b45ef307b58cd`.
4. **Consumers that must accept the change:**
   - `huggingface_hub/utils/_fixes.py:77-120` (`WeakFileLock`) under filelock 4.2.1;
   - `identity.py:64-73,168-182` and `embeddings.py:177-193` under torch 2.13.0;
   - `torch.utils.cpp_extension` and the modules that R10 selects (section 7), under setuptools 84.1.0;
   - CI's `uv sync --locked` (`ci.yml:61,172`, unchanged).

   Check each against D1 to D3a and the probe outputs.
5. **Trackers:**
   - ASCII, apart from the era heading;
   - the counts read 9 = 0/1/6/2, 1 low, 2 = 0/0/1/1, and expected cleared 12 = 0/1/7/4;
   - the hashes match section 3;
   - each sentence names its source and claims no more than it shows;
   - each probe is stated by its conclusion and row; selections and counts stay in section 7, section 15 and the PR body;
   - no banned substring or status word (section 4);
   - `gen_ad_ledger.py --check` passes.

**Stop rule.**
- The locks are determined by the oracle. A lock finding is either "differs from section 3", which is a hard stop for the Architect rather than a repair, or it is out of scope.
- A finding that names a call broken by filelock 4.2.1, torch 2.13.0 or setuptools 84.1.0, with changelog or run evidence, is a hard stop for the Architect.
- Tracker text that claims more than was verified is a tracker repair, with a delta review of that text only.
- A request for a new test, a CI change, a `src/` change, a different setuptools version or a setuptools floor goes to the follow-up issue (D3 gives the reasons).
- Convergence and the round-three brake (`.github/agents/orchestrator.agent.md`, Review Rounds and Progress) apply unchanged. One round is expected.

## 10. PR body (one PR; #1881 stays open)

- `Refs #1881` (never a keyword that ends the issue). BF-1008 batch E of 8. #1885 is not merged; the orchestrator compares its update list with main after this merge.
- Base and head SHAs; `uv 0.10.9 (f675560f3 2026-03-06)` and the uv binary's path.
- Hashes: `pyproject.toml` and the three locks against section 3, and `T_review` equal to `HEAD^{tree}`.
- Each LOCK slice's command and `Updated` lines, with uv's package-count line given as `packages: <n>` (that line contains a banned substring), the diff-script output, and the yank check.
- G and C: paths, sync commands, `python -VV`, R0.
- The ML probe: sha256; `compare` output both ways; the mutant result; R5, R7 and R8 as report-only.
- The setuptools rows: the second probe's sha256, R9 and R11 output under C and G, R10's selection count and failure lists under C and G, R6's list, and R12's output under C and G with its sha256.
- The focused files under G and C, and the preflight's `probos import:` line.
- The gate: command, receipt path and totals (passed, failed, skipped, workers, `workers_lost`) at the head SHA.
- The review: rounds, findings with severity and reach, and `Size findings: <n>`.
- Expected alerts cleared: 12 (0 critical, 1 high, 7 medium, 4 low), per the alert list; GitHub's count after the merge is the evidence.
- **Captain action after the merge:**
  - Stop the vessel first: a running vessel holds a lock on torch's `_C.pyd` (BF-313's note, `tests/test_bf313_ml_stack_smoke.py:3-4`).
  - `git pull` in `D:\ProbOS`, then `uv sync --frozen --inexact --group dev` plus the extras he uses, then restart.
  - torch moves from `2.12.0+cpu` to the lock's PyPI 2.13.0, about 122 MB. torchvision 0.28.0 and filelock 4.2.1 move too, and sentence-transformers reaches the lock's 5.6.0.
  - setuptools moves from 81.0.0 to 84.1.0, which has no `pkg_resources`. D3a found no import of it on the paths it checked. A tool he installed in that venv outside the lock was not checked.
  - After the sync, `torch.cuda.is_available()` should still print False.
  - No re-enrollment is expected if the probe's R4 cosine is at least 0.9999.

## 11. What this does not change

- `[build-system]` `setuptools>=68.0` (`pyproject.toml:2`), which is build isolation, not the lock.
- `src/`, `tests/` (including `test_bf313`'s ">=2.4" docstring, which still describes a true minimum), `.github/`, `THIRD_PARTY_LICENSES.md` (facenet-pytorch's entry names no torch version), `docker/`, `ui/`, `desktop/`.
- Every other `pyproject.toml` line, batch D's entries, and the packages of batches F to H.
- `MODEL_ID` (`identity.py:39`), which names the weights, not torch.

## 12. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2) and the regenerated ledger pair.
- `docs/development/roadmap.md`: no row (tracked as a GitHub issue, as in batches A to D).
- GitHub (orchestrator, after the merge):
  - a #1881 comment with the results and the alert count;
  - a follow-up note covering three items: R7, an ML-path CI job, and any report-only skip. The setuptools item is taken here, so it leaves the note.

## 13. Acceptance criteria

1. `pyproject.toml` differs from the base by P-S11-1 only.
2. The three locks match section 3:
   - only the named packages move;
   - `uv lock --check` passes;
   - the hashes are `5971d74847292ef35f2eecd68ea3ff17db395d6f9b153faf77ce9c47df02fd0e`, `3fdc5609ee6507642e689988c84e5e0ed3f2e2e6acc2b126554b45ef307b58cd` and `9a392c9234543e07661c5aee4fcd48f9ab5a065ee52b6512a9875dcf9aecad9e`;
   - there is no `warning:` line;
   - the yank check reports `yanked or unknown 0`.
3. The Builder rows are green.
4. G shows filelock 4.2.1, torch 2.13.0 and setuptools 84.1.0; C shows 3.29.0, 2.12.0 and 81.0.0.
5. `compare` prints `COMPARE OK`, and the mutant prints `COMPARE FAILED`.
6. R6, R9, R10 and R11 pass.
7. No focused file fails under G where it passes under C.
8. The preflight names the materialized gate tree.
9. One review round, with findings handled under section 9.
10. One canonical gate under G is green, with its receipt.
11. `gen_ad_ledger.py --check` passes.
12. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-11-29, worktree `D:\ProbOS-worktrees\bf1008d`, D's candidate `12244589`)

```
pyproject.toml 9 requires-python ">=3.12"; 2 setuptools>=68.0 (build-system); 39 sentence-transformers>=3.0; 46-49 torch>=2.4 block;
  60 cryptography>=50.0.2; 61 facenet-pytorch>=2.5; 77 pillow>=13.0.0
uv.lock 1021-1022 filelock 3.29.0; 4112-4113 setuptools 81.0.0; 4247-4266 torch 2.12.0 deps (filelock, setuptools,
  linux-marked cuda-toolkit/triton/nvidia-*); 4262 { name = "setuptools" } (the only setuptools dependency entry);
  4270 manylinux size 532261691; 4271 win_amd64 size 122988114;
  4291 torchvision 0.27.0; 4355 triton 3.7.0; 892 cuda-toolkit 13.0.2; 1396 hf-hub -> filelock; 3012 torch ">=2.4"
D:\ProbOS\.venv torch-2.12.0 METADATA 34 filelock, 36 setuptools<82, 48 triton==3.7.0 (Linux)
  huggingface_hub-1.13.0 METADATA 26 filelock>=3.10.0; utils/_fixes.py 12, 77-120 (FileLock mode=0o664, SoftFileLock fallback :105);
  utils/__init__.py 52 exports WeakFileLock; constants.py 54 FILELOCK_LOG_EVERY_SECONDS = 10; file_download.py 1208,1215,1398,1425
  facenet_pytorch-2.5.3 METADATA requires numpy, requests, torchvision, pillow; inception_resnet_v1.py 325-336 own download, torch.load
src/probos/perception/identity.py 38-39, 53-54, 64-73, 168-182; knowledge/embeddings.py 29, 158-211, 214-257
scripts/kokoro_worker.py 196 import onnxruntime as ort (the only ProbOS onnxruntime import)
torch 2.13.0 (orchestrator scan of the candidate venv, Windows wheel): filelock imports utils/_filelock.py 4, _inductor/debug.py 444 (inside a method),
  _inductor/runtime/caching/ locks 18, interfaces 23, implementations 21, exceptions 10; setuptools imports utils/cpp_extension.py 11 (lazily 114, 128, 2848-2867);
  _dynamo/backends/registry.py 31 is a docstring example; huggingface_hub utils/_fixes.py 12 is its only filelock import
tests/test_bf313_ml_stack_smoke.py 3-4, 21-66; test_bf139_140 224-262 (skips); test_ad742b 3 (mocks _compute_embedding)
.github/workflows/ci.yml 37-40 (BF-657 comment: Chroma's default ONNX embedding function cannot download in CI; PROBOS_EMBEDDINGS: local at 40), 50, 61, 167, 172; .github: no setuptools/torch/filelock rule
PROGRESS.md 3 (batch D headline); DECISIONS.md 11 era heading, 13 batch D heading; gen_ad_ledger.py 126-131
git ls-files --eol: pyproject, PROGRESS, DECISIONS, ledger pair i/lf w/crlf; uv.lock i/lf w/lf
alerts.tsv filelock rows 399-408 (9: high 1, medium 6, low 2); setuptools 284 (medium, 83.0.0), 396 (low, 84.1.0); torch 283 (low, 2.13.0)
PyPI JSON: filelock 4.2.1 (>=3.11, not yanked); torch 2.13.0 (setuptools>=77.0.3, triton==3.7.1, cuda-toolkit[...]==13.0.3, sizes as section 3);
  torch 2.12.0/2.12.1 setuptools<82; setuptools 83.0.0 to 84.2.1 none yanked, requires_python >=3.10
Changelogs: py-filelock 4.0.0-4.2.12; setuptools 78.0.0-84.2.1 (82.0.0 pkg_resources removed; 84.1.0 Wheel.install_as_egg); PyTorch v2.13.0 release
  (BC-breaking: no cp313t wheels, Bazel removed; page read to about 80%)
```

## 15. Absence Verified (2026-11-29)

```
CLAIM: no ProbOS file imports filelock, setuptools, pkg_resources or triton
RUN:   Grep 'filelock|FileLock|import setuptools|from setuptools|pkg_resources|\btriton\b' {src,tests,scripts}/**/*.py
FOUND: src/probos/pidfile_guard.py:142 (a comment)
HOLDS: yes

CLAIM: no tracked config or code names pkg_resources or onnxruntime.transformers
RUN:   Grep 'onnxruntime|pkg_resources' *.{py,toml,yml,yaml,cfg,txt,ini} (repo root)
FOUND: onnxruntime only: ci.yml 150,180,181 (comments), scripts/kokoro_worker.py 25,196, kokoro_backend.py 9 (docstring),
       test_ad738g 352,358 (name sets), wave-plan.yaml 3791; pkg_resources: none
HOLDS: yes

CLAIM: torch is imported only by the face-embedding identity
RUN:   Grep '^\s*(import|from) (torch|torchvision|facenet_pytorch|sentence_transformers)' {src,tests,scripts}/**/*.py
FOUND: identity.py:67,179; tests bf139_140 221,254; bf313 27,62-63
HOLDS: yes (sentence-transformers is also reached through chromadb at embeddings.py:179)

CLAIM: nothing calls torch.jit or torch.compile
RUN:   Grep 'jit\.script|torch\.compile|torch\.jit' {src,tests,scripts}/**/*.py
FOUND: none
HOLDS: yes

CLAIM: no scanned locked package imports pkg_resources at import time (D3a)
RUN:   orchestrator, 2026-11-29: git grep -I pkg_resources at 12244589; rg --no-ignore over an all-extras venv from the S11 lock;
       probe_pkg_resources_import.py plain and blocked (r6-plain.json, r6-block.json); Linux-only wheel scan from PyPI
FOUND: repo 0 of 6,132 files; venv: onnxruntime 3 function-level, _pytest 1 guarded, rest comments and strings; 0 of 184 selected modules differ
HOLDS: for the scanned environments and the selected modules, not for every module of every package; R6, R9 and R10 repeat it in G

CLAIM: no tracked file at batch D's merge imports filelock, names a filelock read-write or soft lock class, or names pkg_resources
RUN:   orchestrator, 2026-11-29: git grep -I -E over all 6,132 tracked files, uv.lock excluded; controls: the lock names filelock 3 times, 'filelock' in lowercase occurs once in src
FOUND: 0 hits for each of 'import filelock|from filelock', 'SoftReadWriteLock|ReadWriteLock|SoftFileLock|StrictSoftFileLock' and 'pkg_resources'
HOLDS: yes (the files this batch adds name pkg_resources in prose)

CLAIM: torch 2.13.0's own imports of setuptools and filelock, and what the two ProbOS calls of R12 import (D3a)
RUN:   orchestrator, 2026-11-29: rg over torch in the candidate venv (control: 'import torch' is found in nn/modules/linear.py); probe_runtime_imports.py under C and G (R12)
FOUND: setuptools in 1 file (and 1 docstring), filelock in 6 files; the two calls of R12 import neither setuptools, pkg_resources nor cpp_extension under C or G
HOLDS: yes, as measured

NOT ENUMERATED: the 15 nvidia-* binary wheels; any Linux environment
```

## 16. Prior Art and Blind Spots

- **Prior art:** this is dependency maintenance, so I limited the review to vendor sources: the filelock, setuptools and PyTorch changelogs and PyPI JSON. I did not consult `docs/research/reference-projects.md`, which is for new capability work.
- **Blind spots covered:**
  - the embedding fallback hiding a broken encode (R3 asserts the class);
  - a cached model skipping the lock path (fresh `HF_HOME`; the `.locks` check);
  - numerical drift between the base's and the candidate's vectors for the same inputs (R3 and R4 cosine; no stored vector was compared);
  - the vessel holding torch's `_C.pyd` during the re-sync;
  - the setuptools `pkg_resources` cliff (D3a before the build; R6 and R9 to R11 in the candidate, where the module is really absent);
  - the slice-order trap: setuptools before torch drags in torch 2.15.0 and CUDA 13.2 (S10 after S11);
  - a later S11 revert leaving setuptools above torch 2.12.x's cap (D3's reversal order);
  - huggingface-hub's flock fallback depending on filelock's error message (R7; the fallback itself was not exercised).
- **Left to the follow-up issue:**
  - a CI job that exercises the real ML path.
