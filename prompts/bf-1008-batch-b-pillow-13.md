# BF-1008 batch B (#1881): Pillow moves 12.3.0 -> 13.0.0, a major version alone, and the core floor rises to match

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Status:** ready to build. **Owning issue:** #1881 (BF-1008), which stays open for batches C to H. No commit or PR closes it.
**Base:** main once PR #1908 (batch A) merges; its tree is `cbe04e82ac6bb3027408d180696e7309af12d10a`, verified at `d3d01d1f`. The orchestrator re-anchors P-T1 and P-T2 at the real base before the Builder starts. **Number:** BF-1008. No AD.
**Dependencies:** batch A merged (`uv.lock` and `pyproject.toml` as batch A left them).
**Estimated tests:** 0 new, 0 changed, 0 removed. Validation is the lock oracle, one scratch smoke (section 7), 21 named focused test files and the canonical gate.
**Line endings:** `pyproject.toml`, `PROGRESS.md`, `DECISIONS.md` and the ledger pair are `i/lf w/crlf`; `uv.lock` is `i/lf w/lf`. Match after normalising. Lock hashes are LF sha256. All new text is ASCII. The only exception is P-T2's SEARCH, which carries the em dash of `## Era V — Civilization`.
**Scope:** one slice (S4), three commits, one review round, one canonical gate run by the main session under a scratch interpreter.

## 1. Problem

| Item | Evidence | Defect |
|---|---|---|
| 43 Pillow alerts | `logs/d1881-evidence/alerts.tsv` (Pillow/pillow rows): 5 critical, 24 high, 14 medium, all in `uv.lock`. First patched version 13.0.0 in every row; every range ends `<= 12.3.0` or `< 13.0.0` | `uv.lock:2661-2662` pins `pillow` `12.3.0` |
| The floor allows vulnerable versions | `pyproject.toml:77` `"pillow>=10.0",`; `uv.lock:2882` `{ name = "pillow", specifier = ">=10.0" }` | `pip install -e .` (README.md:128) leaves an installed 12.x in place, and a later cap from a dependency could take the lock back below 13 without an error |

## 2. Solution

- **Floor.** `pyproject.toml:77` becomes `"pillow>=13.0.0",` (P-S4-1).
- **Lock.** Regenerate with uv 0.10.9: `uv lock --upgrade-package pillow==13.0.0`, starting from batch A's lock. Accept it only if it matches section 3 exactly. Never edit `uv.lock` by hand, and never take #1885's lock.
- **Compatibility.** `src/` uses none of 13.0.0's removed APIs (section 15). Two changed behaviours reach ProbOS code, both in `attachments/image_policy.py`: `thumbnail()` now applies its default `reducing_gap` to RGBA and LA images (`:115`), so such a thumbnail can differ from 12.3.0's in pixel values (resampling, not an error), and saving an `I` mode image as PNG now raises instead of clipping (`:119`; no ProbOS path was found that produces `I` mode). Runtime behaviour is checked by a scratch smoke under the candidate and under the vessel's 12.3.0 interpreter as the control (section 7), by 21 focused test files and by the gate.
- **Gate.** One canonical gate under a scratch venv synced `--locked` from the candidate lock, as in batch A.

Heavier designs rejected:
- Keeping `>=10.0`: the lock would clear the alerts, but pip installs and future resolutions could still sit below 13.
- A committed smoke test: it would restate "Pillow works". The authoring check (matplotlib, reportlab) belongs with AD-1219's advertised-surface guard, so it is deferred to the follow-up issue.
- Converting `I` mode before the PNG save in `image_policy.py`: no ProbOS path is shown to produce `I` mode, and the per-image Tier-2 handler already keeps the original. The smoke decides whether any later change is needed.

## 3. The lock oracle (uv 0.10.9; LF sha256)

| Input | Value |
|---|---|
| uv | `uv 0.10.9 (f675560f3 2026-03-06)` |
| `pyproject.toml` before P-S4-1 | `14b72c73abb56df9ff1b186a042705e1551b8c93307e10fe0dd35d0529062cce` |
| `uv.lock` before S4 (batch A's S3 result) | `62b10914caed592e9ebf07c713cc2abc27134f5f68eace0a8eb7a94214234e7a` |
| `uv.lock` after S4 | `e40af4aa48ac35fc951352b1e30079ff302410a14590b69f81552cc58275179f` |

**S4 moves exactly one package:**

| Package | From | To |
|---|---|---|
| pillow | 12.3.0 | 13.0.0 (MAJOR, expected) |

- Nothing is added or removed: 198 names before and after.
- The top-level lock keys are equal.
- Besides the pillow block, the only changed line is the root package's `requires-dist` entry: `specifier = ">=10.0"` becomes `">=13.0.0"`.
- Without P-S4-1 the same command gives `be4d07da...00cd`. That hash means the floor edit is missing, and it is a hard stop.

**Yank check (standing, copied from batch A section 3).** Every version in a slice's "To" column, and every added package's version, must be a release that PyPI does not mark `yanked`. The orchestrator runs `bf1008_yankcheck.py` when it derives the oracle and again before the gate. The result must be `yanked or unknown 0`. Replace a yanked target before recording the oracle: take the latest non-yanked patch of the same minor line that is outside every alert's range.

Batch B's argument list is `pillow==13.0.0`. On 2026-11-28, PyPI JSON for it shows `yanked false`, 83 files with 0 yanked, `requires_python >=3.11`, uploaded 2026-10-16. The files include `cp312-cp312-win_amd64` and `cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64`.

## 4. Operation order and commits

Every commit body ends with the line `Refs #1881.` Stage explicit paths only; never `git add -A`. Before each commit, run `git diff --cached --stat` and stop on any unexpected file.

1. **The orchestrator commits this contract.**
   - Subject: `Build prompt for Dependabot security updates batch B (Pillow 13.0.0)`.
   - Path: `prompts/bf-1008-batch-b-pillow-13.md`.
2. **The Builder builds:**
   - preconditions (section 6.2);
   - P-S4-1;
   - LOCK-S4;
   - the section 7 Builder checks;
   - P-T1 and P-T2;
   - the ledger: run `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`, then the same command with `--check`.

   The Builder stages the six paths below and stops without committing.
3. **The orchestrator runs one Diff Reviewer round** on `git diff --cached` (section 9). Repairs follow section 9.
4. **Commits, made by explicit paths:**
   - S4: subject `Lock: Pillow moves to 13.0.0, and the core dependency floor rises to match`. Paths: `pyproject.toml`, `uv.lock`.
   - Trackers: subject `Trackers: Dependabot security updates batch B`. Paths:
     - `PROGRESS.md`
     - `DECISIONS.md`
     - `docs/development/ad-ledger-snapshot.json`
     - `docs/development/open-ads-report.md`
5. **The main session gates:** section 8 (scratch venv, version, smoke, focused tests, preflight, gate).
6. **The PR** (section 10).

After a merge of the base, regenerate the ledger; never resolve it by hand.

BF-1008 text (trackers, subjects, PR) must not contain these substrings: fix, clos, resolv. It must also not contain the words CLOSED, SHIPPED, LANDED or STAGED in any letter case: `scripts/gen_ad_ledger.py:130` matches them with `re.IGNORECASE`.

## 5. Builder: may and may not

- **May:**
  - apply P-S4-1, P-T1 and P-T2;
  - run LOCK-S4, the batch A scratch scripts (kept outside the repo), the hash command and `uv lock --check`;
  - run the section 7 Builder checks under `d:/ProbOS/.venv`;
  - run the ledger generator, `git diff --check` and `git diff --stat`.
- **May not:**
  - run `uv sync`, `uv run`, `uv add`, `uv remove`, `uv pip`, `pip`, or `uv lock` without the pin;
  - install anything;
  - edit `pyproject.toml` beyond P-S4-1 (the aiohttp cap and its comment stay);
  - edit `uv.lock` by hand, `src/`, `tests/`, `.github/`, `docker/`, `ui/` or `desktop/`;
  - take anything from #1885 or comment on it;
  - run the smoke, the focused runtime tests or the gate;
  - commit before the review, or push;
  - add an AD or BF number.
- **Hard stop (report to the Architect):**
  - a SEARCH that does not match after normalising;
  - `uv --version` other than `uv 0.10.9 (f675560f3 2026-03-06)`, or any `UV_*` variable set other than `UV_CACHE_DIR`;
  - a precondition hash that differs from section 3, or `uv lock --check` failing on the base lock;
  - `uv lock` printing any line other than `Using CPython ...`, `Resolved 199 packages in <t>` and `Updated pillow v12.3.0 -> v13.0.0`. A `warning:` line is a stop even when everything else passes;
  - a diff-script output other than section 6.2's expected lines;
  - a result hash other than `e40af4aa...179f` (`be4d07da...00cd` means P-S4-1 is missing);
  - `uv lock --check` failing after S4;
  - a Builder check red;
  - `gen_ad_ledger.py --check` failing.

## 6. Implementation

### Section 1: the floor (`pyproject.toml`)

**P-S4-1** (unique: the only `pillow` requirement in the file)

SEARCH:
```
    "matplotlib>=3.9",      # authors charts
    "pillow>=10.0",         # authors/edits images; was transitive-only
    # Companions an agent reaches for constantly. Kept to pure-Python or
```
REPLACE:
```
    "matplotlib>=3.9",      # authors charts
    "pillow>=13.0.0",       # authors/edits images; was transitive-only; 13.0.0 is the security floor (#1881)
    # Companions an agent reaches for constantly. Kept to pure-Python or
```

The comment column stays at 24 characters after the opening quote, as on lines 75-76. Record the LF sha256 of the edited `pyproject.toml` in the build report. The lock oracle does not depend on the comment.

### Section 2: LOCK-S4

**6.2 Tools and preconditions.**
- **Scripts:** copy `bf1008_lockdiff.py` verbatim from `prompts/bf-1008-batch-a-dependabot-and-locks.md` (section 5, the 6.3 block) into `%TEMP%\bf1008\`, outside the repository, and run it with `-I`.
- **Hash command:** the batch A one (LF-normalised sha256), under `d:/ProbOS/.venv/Scripts/python.exe -I`.
- **Preconditions, before P-S4-1:**
  - `uv --version` prints `uv 0.10.9 (f675560f3 2026-03-06)`; record `(Get-Command uv).Source`;
  - `Get-ChildItem env:UV_*` shows nothing but `UV_CACHE_DIR`;
  - the `pyproject.toml` hash is `14b72c73...2cce`;
  - the `uv.lock` hash is `62b10914...4e7a`;
  - `uv lock --check` passes.

**LOCK-S4** (after P-S4-1):
```
Copy-Item uv.lock $env:TEMP\bf1008\before-S4.uv.lock
uv lock --upgrade-package pillow==13.0.0
uv lock --check
d:/ProbOS/.venv/Scripts/python.exe -I $env:TEMP\bf1008\bf1008_lockdiff.py $env:TEMP\bf1008\before-S4.uv.lock uv.lock
```
Expected:
- `uv lock` prints `Updated pillow v12.3.0 -> v13.0.0`, `Resolved 199 packages`, and no `warning:` line;
- the diff script prints exactly:
  ```
  changed  pillow 12.3.0 -> 13.0.0  MAJOR
  names: 198 -> 198; MAJOR moves 1; top-level keys equal: True
  ```
- `git diff -U0 uv.lock` shows hunks only inside the `name = "pillow"` package block and the root `requires-dist` line `{ name = "pillow", specifier = ">=13.0.0" },`;
- the hash of `uv.lock` is `e40af4aa48ac35fc951352b1e30079ff302410a14590b69f81552cc58275179f`.

Paste the `uv lock` output, the diff-script output, the `git diff -U0 uv.lock` hunk headers and both hashes into the build report verbatim.

### Section 3: trackers

**P-T1** (`PROGRESS.md`). Insert above the newest entry at build time. On the expected base that entry is batch A. If main has moved, use the newest entry's first line as the SEARCH's third line and repeat it in REPLACE.

SEARCH:
```
# ProbOS Progress

**BF-1008 batch A (2026-11-28), #1881 -- Dependabot opens grouped security updates only, CI installs the committed lock, and two lock slices move 22 packages within their majors; #1881 stays open for batches B to H.**
```
REPLACE:
```
# ProbOS Progress

**BF-1008 batch B (2026-11-28), #1881 -- Pillow moves 12.3.0 -> 13.0.0, a major version on its own, and the core floor rises to `pillow>=13.0.0`; #1881 stays open for batches C to H.**
- **S4, lock.** uv 0.10.9, `uv lock --upgrade-package pillow==13.0.0` after the floor edit. Only pillow moved (the one expected major); lock sha256 (LF) `e40af4aa...179f`. 13.0.0 is the lowest release outside all 43 Pillow alert ranges (5 critical, 24 high, 14 medium), and PyPI does not mark it yanked.
- **Floor.** `pyproject.toml` declares `pillow>=13.0.0` (was `>=10.0`). `pip install -e .` keeps an installed Pillow that meets the floor, so the old floor left a pip-installed 12.x in place, and a dependency that later capped Pillow below 13 could have moved the lock back without an error. Now that resolution fails.
- **Compatibility.** `src/` uses none of 13.0.0's removed APIs (`attachments/image_policy.py`, `perception/supervisor.py`, `perception/identity.py`). Two changed behaviours reach `attachments/image_policy.py`: `thumbnail()` now applies its default `reducing_gap` to RGBA and LA images, so such a thumbnail can differ from 12.3.0's in pixel values (resampling, not an error), and saving an `I` mode image as PNG now raises instead of clipping (no ProbOS path was found that produces `I` mode). Before the gate, a scratch smoke runs the image_policy decode, thumbnail and save sequence for RGB, RGBA and 16-bit PNG and JPEG, the supervisor and identity conversions, torchvision, a matplotlib `savefig` and a reportlab image. It runs under the candidate and under the vessel's 12.3.0 interpreter as the control; results are in the PR.
- **Expected effect.** The 43 Pillow alerts should clear once main's lock changes; the orchestrator counts them after the merge. The gate runs under a scratch interpreter (CPython 3.12) synced `--locked` from this lock, where `importlib.metadata.version("pillow")` reads 13.0.0; path and output are in the PR. The `run_python` sandbox uses the vessel's interpreter, so agents see 13.0.0 after the Captain re-syncs `.venv`. #1885 still carries aiohttp (batch D), filelock (E), and oauthlib and soupsieve (C). Contract `prompts/bf-1008-batch-b-pillow-13.md`.

**BF-1008 batch A (2026-11-28), #1881 -- Dependabot opens grouped security updates only, CI installs the committed lock, and two lock slices move 22 packages within their majors; #1881 stays open for batches B to H.**
```

**P-T2** (`DECISIONS.md`). Insert under the era heading, above the newest entry at build time, with the same rule for the third line.

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch A -- Dependabot security updates only, the committed lock in CI, and two lock slices within their majors (2026-11-28, #1881)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch B -- Pillow 13.0.0, a major version alone, with the core floor raised to match (2026-11-28, #1881)

- *Scope.* One line of `pyproject.toml` and `uv.lock`. Contract `prompts/bf-1008-batch-b-pillow-13.md`.
- *D1, the target.* 13.0.0 is the first patched version of all 43 Pillow alerts, and every range ends at `<= 12.3.0` or `< 13.0.0`, so it is the lowest release that clears them. PyPI does not mark it yanked. It is a major version, so it is its own slice, accepted under batch A's D5 with exactly one expected major.
- *D2, the floor.* `pillow>=13.0.0` replaces `>=10.0`. Installs that skip the lock (`pip install -e .`, README and installation guide) keep an installed Pillow that meets the floor, so `>=10.0` left 12.x in place. A dependency that later capped Pillow below 13 would also have moved the lock back without an error; with the floor, that resolution fails. uv's resolution accepted 13.0.0 with every dependent in the lock (matplotlib, reportlab, python-pptx, torchvision through facenet-pytorch, and the crew-tools packages).
- *D3, compatibility.* 13.0.0 drops Python 3.10 and makes these changes:
  - removed: `Image._show`, `ImageCms.ImageCmsProfile.product_name` and `.product_info`, and `ExifTags.IFD.Makernote`;
  - `get_child_images()` moves to `ImageFile`;
  - `Image.fromarray(mode=)` is narrowed;
  - saving an `I` mode image as PNG no longer clips its values, and now raises;
  - `reducing_gap` is now applied to RGBA and LA images, including by `thumbnail()` (default 2.0), which ignored it for those modes before.

  `src/` uses none of the removed names. Two of the changed behaviours reach ProbOS code, both in `attachments/image_policy.py`. `thumbnail()` at `:115` now applies its default `reducing_gap` to an RGBA or LA image, so its thumbnail can differ from 12.3.0's in pixel values (a different resampling, not an error). The PNG save at `:119` saves the decoded image in its own mode and format; no ProbOS path was found that produces `I` mode. A per-image failure there keeps the original (`:128-133`, Tier 2), so the worst case is an image that is not downscaled, never a lost one. The smoke checks that path for 16-bit PNG, against the 12.3.0 control.
- *D4, the run_python sandbox.* It runs scripts under the vessel's interpreter (`execution/isolation.py:1016`, `python_executable or sys.executable`, which the tool never sets). Agents therefore see 13.0.0 only after the Captain re-syncs `.venv`. The smoke uses the sandbox's `-I -B` flags under the scratch interpreter.
- *Not claimed.* No alert counts as cleared until GitHub reports it after the merge. `docker/cowork-base/Dockerfile:53` pins `Pillow==10.4.0` on its own; no Dependabot entry watches it and this batch leaves it as is. It is recorded for the BF-1008 follow-up issue.
- *Reversal.* Revert the batch's commits. The vessel's `.venv` is not touched by this batch.

### BF-1008 batch A -- Dependabot security updates only, the committed lock in CI, and two lock slices within their majors (2026-11-28, #1881)
```

## 7. Checks

| Who and when | Command | Discriminates |
|---|---|---|
| Builder, after P-S4-1 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1219_advertised_libraries_are_installed.py tests/test_bf1008_dependabot_config.py -q -n 0` | pyproject still parses, Pillow is still a declared core dependency, and the aiohttp rule is undisturbed |
| Builder, S4 | section 6.2: `uv lock --check`, the diff script, the hash | the lock equals the oracle |
| Builder, trackers | `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check` | ledger pair current |
| Main session, section 8 step 3 | the smoke below, candidate and control | Pillow 13 on each ProbOS path, plus matplotlib and reportlab writing through Pillow, which no test exercises |
| Main session, section 8 step 4 | `<scratch>\Scripts\python.exe -m pytest` + the 21 files below + `-q -n 0` | the Pillow consumers' own tests on 13.0.0 |

Focused files (21):
```
tests/test_ad730_2_image_policy.py tests/test_ad730_2_1_image_budget_persistence.py tests/test_ad733a_vision_consumer.py
tests/test_ad733_frame_endpoint.py tests/test_ad733_2_screen_source.py tests/test_ad733b_proactive_observer.py
tests/test_ad733c1_force_describe.py tests/test_ad742b_face_embedding_identity.py tests/test_ad742d_pluggable_supervisor.py
tests/test_ad744_explicit_share.py tests/test_ad746_source_binding.py tests/test_ad746_vision_aggregator.py
tests/test_bf666_force_describe_cache_expiry.py tests/test_bf869_fused_frame_refs.py tests/test_bf932_s1_scene_refresh_background.py
tests/test_camera_frame_origin.py tests/test_dm_camera_hook_deadline.py tests/test_wave171_acceptance.py
tests/test_ad1219_advertised_libraries_are_installed.py tests/test_bf726_sandbox_description_matches_reality.py tests/test_bf313_ml_stack_smoke.py
```

`bf1008_pillow_smoke.py`: put it in `%TEMP%\bf1008\`, outside the repository. Run it as `<python> -I -B <path>`, the sandbox's argv form from `isolation.py:996`.
```
import importlib.metadata as metadata
import io
import sys
import warnings

import PIL
from PIL import Image

REPORT_ONLY = {"png_I_mode_over_16_bit"}
rows = []


def run(name, body):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            detail, status = body(), "ok"
        except Exception as error:  # every failure is printed, never hidden
            detail, status = f"{type(error).__name__}: {error}", "FAIL"
    pil_warnings = sorted({str(w.message) for w in caught if "PIL" in w.filename})
    if pil_warnings and status == "ok":
        status = "WARN"
    rows.append((name, status, detail, pil_warnings))


def encode(img, fmt):
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def policy(raw, max_dim=64):
    # attachments/image_policy.py:110-119, step for step
    img = Image.open(io.BytesIO(raw))
    before = (img.mode, img.size, img.format)
    img.thumbnail((max_dim, max_dim))
    buf = io.BytesIO()
    img.save(buf, format=img.format or "PNG")
    again = Image.open(io.BytesIO(buf.getvalue()))
    again.load()
    return f"{before} -> {(again.mode, again.size, again.format)}"


def torchvision_tensor():
    from torchvision.transforms import functional
    return tuple(functional.to_tensor(rgb).shape), tuple(functional.pil_to_tensor(rgb).shape)


def matplotlib_savefig():
    from matplotlib.figure import Figure
    fig = Figure()
    fig.subplots().plot([0, 1, 2], [2, 0, 1])
    formats = []
    for fmt in ("png", "jpg"):
        buf = io.BytesIO()
        fig.savefig(buf, format=fmt)
        formats.append(Image.open(io.BytesIO(buf.getvalue())).format)
    return formats


def reportlab_image():
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf)
    pdf.drawImage(ImageReader(io.BytesIO(encode(rgba, "PNG"))), 10, 10, width=100, height=50, mask="auto")
    pdf.drawImage(ImageReader(io.BytesIO(jpeg)), 10, 100, width=100, height=50)
    pdf.save()
    data = buf.getvalue()
    return f"{data[:5]!r} {len(data)} bytes"


rgb = Image.new("RGB", (200, 100), (10, 120, 200))
rgba = Image.new("RGBA", (200, 100), (10, 120, 200, 90))
gray16 = Image.new("I;16", (200, 100), 40000)
jpeg = encode(rgb, "JPEG")

run("policy_png_rgb", lambda: policy(encode(rgb, "PNG")))
run("policy_png_rgba", lambda: policy(encode(rgba, "PNG")))
run("policy_png_16_bit", lambda: policy(encode(gray16, "PNG")))
run("policy_jpeg", lambda: policy(jpeg))
run("png_I_mode_over_16_bit", lambda: Image.open(io.BytesIO(encode(Image.new("I", (8, 8), 70000), "PNG"))).getpixel((0, 0)))
run("supervisor_gray", lambda: len(Image.open(io.BytesIO(jpeg)).convert("L").resize((32, 32)).tobytes()))
run("supervisor_hsv", lambda: len(Image.open(io.BytesIO(jpeg)).convert("HSV").resize((32, 32)).tobytes()))
run("supervisor_ahash", lambda: len(list(Image.open(io.BytesIO(jpeg)).convert("L").resize((8, 8), Image.NEAREST).getdata())))
run("identity_rgb", lambda: Image.open(io.BytesIO(jpeg)).convert("RGB").mode)
run("torchvision_tensor", torchvision_tensor)
run("matplotlib_savefig", matplotlib_savefig)
run("reportlab_image", reportlab_image)

print(sys.executable)
print(f"Pillow {PIL.__version__} (metadata {metadata.version('pillow')})")
bad = 0
for name, status, detail, pil_warnings in rows:
    print(f"{name:26} {status:5} {detail}")
    for message in pil_warnings:
        print(f"{'':26} PIL warning: {message}")
    bad += status != "ok" and name not in REPORT_ONLY
sys.exit(1 if bad else 0)
```

How the two runs are read:
- The candidate prints `Pillow 13.0.0`; the control (`d:/ProbOS/.venv`) prints `Pillow 12.3.0`.
- A row `ok` under the control and `FAIL` under the candidate is a hard stop for the Architect.
- A `WARN` under the candidate only is recorded in the PR and #1881 for the Architect; it is not a stop.
- `png_I_mode_over_16_bit` is report-only: it shows the 13.0.0 change to `I`-mode PNG saving. Record both values.
- `policy_png_16_bit` must be `ok` under the candidate and must show the opened mode and the re-saved mode. The PR states whether it is `I;16` both times.

## 8. Scratch venv and the gate (main session only)

1. **Create the venv** as in batch A section 9 step 1:
   - a new empty directory outside every repository, for example `G:\probos-scratch\bf-1008-b\venv`;
   - `$env:UV_PROJECT_ENVIRONMENT` set to that path;
   - from the candidate worktree at the frozen head: `uv sync --locked --python 3.12 --group dev --extra discovery --extra browser`;
   - record `<scratch>\Scripts\python.exe -VV`.
2. **Version.** `<scratch>\Scripts\python.exe -I -c "import importlib.metadata as m, sys; print(sys.executable, m.version('pillow'))"` must print `13.0.0`. Then `Remove-Item env:UV_PROJECT_ENVIRONMENT` and make sure `VIRTUAL_ENV` is unset.
3. **Smoke.** Run section 7's smoke under `<scratch>\Scripts\python.exe -I -B` and under `d:/ProbOS/.venv/Scripts/python.exe -I -B`. Keep both outputs.
4. **Focused tests.** Run section 7's 21 files under the scratch interpreter from the candidate worktree.
5. **Preflight.** `<scratch>\Scripts\python.exe scripts/run_test_gate.py --label bf-1008-b-preflight --preflight-only`. It must exit 0, and its `probos import:` line must point into the wrapper's materialized gate tree. Anything else is a hard stop for the Architect.
6. **Gate.** Merge the base into the candidate first. Then run `<scratch>\Scripts\python.exe scripts/run_test_gate.py --label bf-1008-b --receipt logs/gates/bf-1008-b.receipt.json`. Do not pass `--workers`. Any red is triaged under the Gate workers order; a red in a section 7 file is a hard stop for the Architect.

## 9. Review (one round, `git diff --cached`, after the Builder stops)

The Copilot Diff Reviewer (`gpt-6.1-sol`), briefed with these properties:
1. **The index holds exactly six paths:** `pyproject.toml` (one changed line), `uv.lock`, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
2. **`pyproject.toml`:** the only change is P-S4-1. The discord extra's `aiohttp>=3.9,<3.13` line and its comment are unchanged.
3. **`uv.lock`:**
   - its LF sha256 equals section 3's oracle;
   - the batch A diff script, run between `git show HEAD:uv.lock` and the index copy, prints section 6.2's two lines;
   - every hunk lies in the pillow package block or the root `requires-dist` pillow line.
4. **Consumers that must accept 13.0.0:** `image_policy.py:110-119`, `supervisor.py:139,177,245-246,368-369`, `identity.py:173`, the `run_python` advertised Pillow (`code_execution_tool.py:145`), and CI's `uv sync --locked` under uv 0.10.9 (`ci.yml:54,61,169,172`). Check that none of them uses a name the 13.0.0 release notes remove.
5. **Trackers:**
   - ASCII, apart from the era heading;
   - the counts read 43 = 5/24/14, and the hashes match section 3;
   - no substring fix, clos or resolv, and no ledger status word in any letter case;
   - `gen_ad_ledger.py --check` passes.

**Stop rule.**
- The lock is oracle-determined. A lock finding is either "differs from section 3", which is a hard stop for the Architect and not a repair, or it is out of scope.
- A finding that asks for a new test, a guard or a `src/` change is recorded for the follow-up issue. The exception is a finding that names a `src/` call that 13.0.0 breaks, with evidence; that is a hard stop for the Architect.
- A tracker or comment repair gets a delta review of that text only.
- Convergence and the round-three brake (`.github/agents/orchestrator.agent.md`, Review Rounds and Progress) apply unchanged. One round is expected.

## 10. PR body (one PR; #1881 stays open)

- `Refs #1881` (never a closing keyword). BF-1008 batch B of 8. #1885 is not merged and is handled after the merge.
- Base and head SHAs; `uv 0.10.9 (f675560f3 2026-03-06)` and the uv binary's path.
- Hashes:
  - `pyproject.toml`, before and after;
  - `uv.lock`, before and after;
  - each compared with section 3.
- LOCK-S4's command and output verbatim, the diff-script output, and the yank check for `pillow==13.0.0` (`checked 1; yanked or unknown 0`).
- The scratch venv:
  - its path and the `uv sync --locked ...` command;
  - `python -VV`, `sys.executable` and `importlib.metadata.version("pillow")` (13.0.0).
- Both smoke outputs, candidate and control, side by side, with one line on `policy_png_16_bit` and one on `png_I_mode_over_16_bit`.
- The focused-test command and its result.
- The preflight's `probos import:` line.
- The gate: the command, the receipt path, and its totals (passed, failed, skipped, workers, `workers_lost`) at the head SHA.
- The review: rounds, findings with severity and reach, and `Size findings: <n>`.
- Expected alerts cleared: 43 (5/24/14), counted after the merge.
- **Captain action after the merge:** stop the vessel, `git pull` in `D:\ProbOS`, `uv sync --frozen --inexact --group dev` plus the extras he uses, then restart. Until then, `run_python` and the vessel still load 12.3.0.

## 11. What this does not change

- `src/`, `tests/` and `.github/`:
  - the `ci.yml` uv pin and `--locked` lines;
  - the `ui-tests` job;
  - `dependabot.yml` and its aiohttp ignore;
  - `tests/test_bf1008_dependabot_config.py`.
- Every other `pyproject.toml` line, including the aiohttp cap and its comment (batch D).
- Every package of batches C to H, and the `ui/` and `desktop/` lockfiles.
- `docker/cowork-base/Dockerfile` and its README pins: recorded, not changed.
- The root `Dockerfile` (it syncs from the lock, so it picks up 13.0.0 by itself), and `THIRD_PARTY_LICENSES.md` (it does not list Pillow; no new package is added).
- Alert dismissal states, and the gate wrapper's receipt format.

## 12. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), and the regenerated ledger pair.
- `docs/development/roadmap.md`: no row (GitHub-issue tracking, as in batch A).
- GitHub (orchestrator, after the merge):
  - a #1881 comment with the batch B results and the alert count;
  - a note on the follow-up issue for the cowork-base Pillow pin and for the deferred authoring test.

## 13. Acceptance criteria

1. `pyproject.toml` differs from the base by P-S4-1 only.
2. The lock matches section 3:
   - exactly one move, pillow 12.3.0 -> 13.0.0;
   - `uv lock --check` passes;
   - the hash is `e40af4aa...179f`;
   - no `warning:` line;
   - the yank check reports `yanked or unknown 0`.
3. The Builder checks of section 7 are green.
4. Under the scratch interpreter, Pillow reads 13.0.0.
5. The smoke shows no candidate `FAIL` where the control is `ok`.
6. The 21 focused files are green.
7. The preflight names the materialized gate tree.
8. One review round, with findings handled under section 9.
9. One canonical gate under the scratch interpreter is green, with its receipt.
10. `gen_ad_ledger.py --check` passes.
11. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-11-28, commit `d3d01d1f1efc807458392a499f7586df6006839e`, tree `cbe04e82ac6bb3027408d180696e7309af12d10a`)

```
git log --oneline -3 -- uv.lock pyproject.toml   -> 69611647 (batch A S3), fab52a55 (S2), f0df6561
git diff --stat 69611647 d3d01d1f -- uv.lock pyproject.toml   -> empty (both equal batch A's S3 output: lock 62b10914..., pyproject 14b72c73...)
git ls-tree HEAD -> pyproject.toml 334f0529..., uv.lock c9150e66..., PROGRESS.md a9f84c78..., DECISIONS.md 68c0f59c...
Read pyproject.toml 75-77: reportlab>=4.0 / matplotlib>=3.9 / "pillow>=10.0",         # authors/edits images; was transitive-only
Grep uv.lock: 2661-2662 name = "pillow" / version = "12.3.0"; 2882 { name = "pillow", specifier = ">=10.0" }
  dependents listing pillow: 304, 894, 1810, 2626, 2652, 2782, 3364, 3488, 3703, 4190 (facenet-pytorch, with torch)
Grep alerts.tsv (?i)\tpillow\t -> 43 rows, all uv.lock, first patched 13.0.0, ranges end "<= 12.3.0" or "< 13.0.0";
  critical rows 37, 54, 59, 76, 90 (5); high 24; medium 14
Read src/probos/attachments/image_policy.py 85 from PIL import Image; 110-119 open/size/thumbnail/format/save; 128-133 except -> warning, keep original
Grep src/probos/perception: supervisor.py 138-139 Image.open(BytesIO); 177 convert("L").resize().tobytes(); 245-246 convert("HSV");
  366-369 convert("L").resize((8, 8), Image.NEAREST), getdata(); identity.py 170-173 Image.open().convert("RGB")
Grep src: tools/code_execution_tool.py 145 ("PIL", "Pillow", "an image"); 133-135 sandbox runs under sys.executable; 342 "run_python"
  execution/isolation.py 996 argv[:3] == [python_executable or sys.executable, "-I", "-B"]; 1016 py = request.python_executable or sys.executable
  config_models/integrations.py 213 comment; cognitive/dependency_resolver.py 28 "PIL": "Pillow" (a name map)
Glob tests: all 21 section 7 files exist; Grep "from PIL|import PIL" tests -> 16 files (17 lines)
Grep tests/test_ad1219_advertised_libraries_are_installed.py 42 _REQ_NAME (name only; the specifier is not read)
Grep .github/workflows/ci.yml 54/169 version: "0.10.9"; 61/172 uv sync --locked --group dev --extra discovery --extra browser
Read Dockerfile 10-16: COPY pyproject.toml, uv.lock; RUN uv sync --no-dev --no-editable
Read docker/cowork-base/Dockerfile 43, 53: pip install ... "Pillow==10.4.0"
Grep pip install -e: README.md:128, docs/quickstart.md:25, docs/getting-started/installation.md:24
Read PROGRESS.md 1-3 (batch A headline); Grep DECISIONS.md 11 ## Era V — Civilization, 13 ### BF-1008 batch A ...
Grep scripts/gen_ad_ledger.py 130 ("shipped", re.compile(r"\b(?:CLOSED|SHIPPED|STAGED|LANDED)\b", re.IGNORECASE))
git ls-files --eol: pyproject/PROGRESS/DECISIONS/ledger pair i/lf w/crlf; uv.lock i/lf w/lf
gh pr view 1885 -> OPEN, pyproject.toml + uv.lock, 12 updates incl. pillow 12.3.0 -> 13.0.0; its pyproject hunk changes only the aiohttp cap
PyPI https://pypi.org/pypi/pillow/13.0.0/json -> yanked false, 83 files, 0 yanked, requires_python >=3.11, cp312 win_amd64 and manylinux_2_27/2_28 x86_64
Pillow 13.0.0 release notes (pillow.readthedocs.io) -> the D3 list (review round 1 added its "Resizing images with alpha" section: reducing_gap now applies to RGBA and LA, thumbnail's default is 2.0); getdata, Image.NEAREST and convert("HSV") not mentioned
Orchestrator rehearsal (uv 0.10.9, start lock 62b10914...): variant 2 -> e40af4aa..., only pillow moves; variant 1 -> be4d07da... (not recomputed by the Architect: no hashing command under the bridge)
```

## 15. Absence Verified (2026-11-28)

```
CLAIM: src/ uses none of 13.0.0's removed APIs; the changed behaviours that reach it are thumbnail() of RGBA and LA images (image_policy.py:115) and the I mode PNG save (:119)
RUN:   Grep "fromarray|get_child_images|_show\b|ImageCms|ExifTags|Makernote|ImageColor|getcolor|ImageQt|align8to32|load_djpeg|product_name|product_info|I;16|\.ico\b|TIFF|tiff" src
FOUND: experience/commands/commands_config.py:25,42,45 (_show, a local function of that module, unrelated to PIL)
HOLDS: yes -- the grep confirms the absence of the removed names; the thumbnail behaviour came from review round 1 (release notes, "Resizing images with alpha")

CLAIM: only two manifests pin Pillow
RUN:   Grep (?i)pillow\s*(==|>=|<=|<|~=|!=) over the repo, !logs/**
FOUND: pyproject.toml:77, docker/cowork-base/Dockerfile:53
HOLDS: yes -- the cowork pin is recorded, not changed

CLAIM: no test pins the pillow specifier, and no Dependabot, CI or guard file names pillow
RUN:   Grep (?i)pillow in .github/**, tests/test_bf1008_dependabot_config.py, tests/test_ci_shards.py, THIRD_PARTY_LICENSES.md; Grep pillow tests/test_ad1219*
FOUND: none in the first set; test_ad1219 reads names only (:42)
HOLDS: yes

CLAIM: no test exercises matplotlib or reportlab writing through Pillow
RUN:   Grep "matplotlib|reportlab|savefig|drawImage" tests (files)
FOUND: 13 files: description, disposition, dependency and import tests; none calls savefig or drawImage
HOLDS: yes -- the smoke covers it for this batch; a permanent test is deferred

CLAIM: pytest does not turn warnings into errors
RUN:   Grep filterwarnings in pyproject.toml, pytest.ini, setup.cfg, tox.ini, tests/conftest.py
FOUND: no matches
HOLDS: yes -- a Pillow deprecation shows as a smoke WARN, not a gate red

CLAIM: pillow==13.0.0 is not yanked
RUN:   PyPI JSON (above); bf1008_yankcheck.py pillow==13.0.0 at oracle time and before the gate
FOUND: yanked false
HOLDS: yes
```

## 16. Prior Art and Blind Spots

- **Prior art:** dependency maintenance, so the review was bounded to vendor sources: the Pillow 13.0.0 release notes and PyPI JSON. `docs/research/reference-projects.md` was not consulted; the standing order limits it to new capability work.
- **Blind spots covered:**
  - pip and editable installs that never read the lock (D2);
  - a future dependency cap that would move the lock back below 13 (D2);
  - `I`-mode PNG save and the 16-bit round trip in `image_policy` (smoke, against a 12.3.0 control);
  - the RGBA thumbnail `reducing_gap` change (smoke row `policy_png_rgba`);
  - Pillow deprecation warnings on our calls (smoke `WARN`);
  - the `run_python` sandbox running on the vessel's interpreter (D4, Captain action);
  - torchvision through facenet-pytorch (smoke, `test_bf313`, `test_ad742b`);
  - batch C's oracle, which must start from this batch's `pyproject.toml` and lock;
  - the IGNORECASE status words in the ledger.
- **Considered, deferred:**
  - the cowork-base image's `Pillow==10.4.0`, with a Dependabot `docker` or `pip` watch for it;
  - a committed authoring test for the AD-1219 surface (matplotlib, reportlab, Pillow);
  - crew-tools consumers (pdfplumber, pdf2image, pytesseract, cairosvg) beyond uv's resolution, since the gate's selection does not install that extra;
  - updating `image_policy.py:85`'s "Pillow 12+" comment, which stays true.
