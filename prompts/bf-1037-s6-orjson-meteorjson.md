# BF-1037 S6 (#2029): orjson leaves uv.lock; meteorjson's compatibility extra answers `import orjson` (Dependabot alerts 560, 561, 562)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22. After the Builder's stop at F1: T6's collection name `bf1037_s6` (chromadb 1.5.8 needs 3 to 512 characters); alerts 561 and 562 next to 560; the `.start` startup file in D3, W1, W4, W8 and review property 4; Q-K1 evidence worded without results; row C1 holds the recorded numbers; row C1's `--stat` check reads against `HEAD`. Revision 2, 2026-12-22, after review round 1: T6 keeps both chromadb clients in names and releases each in a `finally` (section 6, T6 row; Q-9); Q-K2's SEARCH and REPLACE anchor on the ASCII tail of the heading, the resulting `DECISIONS.md` byte-identical; mutant M5's expected result names the normal run (all 7 ERROR at setup) and the `--noconftest` run (D3, section 6).
**Status:** ready to build. Nothing in this contract was executed while drafting it: no uv, no pytest, no python, no git. Expected values come from reading; a value that differs is a hard stop to the Architect. **Owning issue:** #2029 (slice S6; no new BF number: S6 is a slice of BF-1037, as S4 was). Commit bodies end with `Refs #2029.`
**Base:** main `71d1065c58957579b934a09e917ffe95f850ebd0`. Line numbers and SEARCH anchors were read with the Grep and Read tools on the clean checkout `G:\tmp\main-read-b041719fe` (the orchestrator states its `pyproject.toml`, `uv.lock` and `.github` equal main's; not re-checked here, git was not available to this call). The build base is the then-current main; section 4 row P0 re-checks the anchors there.
**Decision record:** the Architect's consult `orjsoncorr2` (2026-12-22), recorded on #2029 (comment 7936000786): option (b), inside the delegation. Not reopened here.
**Shape:** C0 the contract, C1 the change and its tests, C2 the trackers; one Diff Reviewer round over C1 and C2; one receipted broad gate run in the scratch venv; one PR with `Refs #2029`.

## 1. Problem

- **Alerts 560, 561 and 562** are on `uv.lock`, orjson 3.11.8 (`uv.lock:2614-2665`, the one `name = "orjson"` entry; its only dependant is chromadb 1.5.8, `uv.lock:542-544`, dependency at `:561`). Row V0, 2026-12-22: 560 critical GHSA-x24x-6cph-g679 (`>= 3.10.6, <= 3.13.0`, the `dumps` advisory); 561 high GHSA-8w9h-qcf8-jg86 (`>= 2.0.10, <= 3.13.0`); 562 medium GHSA-xx49-6mph-j9xm (`>= 3.5.0, <= 3.13.0`). 561 and 562 are the two `loads` advisories of consult `orjsoncorr2`, which then had no alerts. No patched orjson exists for 560 (patched versions "None", per the consult); the vulnerable ranges of 561 and 562 run to 3.13.0.
- **Reach.** chromadb imports orjson at module level (`chromadb/api/base_http_client.py:4`, `import orjson as json`, read in the standing venv). discord.py imports it when present (`discord/utils.py:80-84`, `try: import orjson ... except ...: HAS_ORJSON = False`) and binds `_to_json`/`_from_json` to it (`:660-665`), else to stdlib `json` (`:669-672`). Discord is enabled on the vessel (consult `orjsoncorr2`).
- **Why not remove orjson:** chromadb fails to import without a module named orjson.

## 2. Decisions

**D1. The change.**
- `pyproject.toml` `[project] dependencies` gains `"meteorjson[orjson]>=3.13.0,<4"` directly after `"chromadb>=1.0"` (`pyproject.toml:41`), with a three-line comment (Q-1). Core list, not an extra: chromadb, the consumer, is core. Floor 3.13.0: the only meteorjson release (PyPI, 2026-12-09) and the first with the fork's security changes. Cap `<4`: the README's own pin (`meteorjson >= 3.12,<4`), meteorjson-orjson's requirement (`meteorjson<4,>=3.12`) and the README's "orjson 3.13.0 API stability guarantee".
- A new `[tool.uv]` table with `exclude-dependencies = ["orjson"]`, placed before `[tool.setuptools.packages.find]` (`pyproject.toml:180`; Q-2). uv added the setting in 0.9.8 (2025-11-07, PR 16528, `changelogs/0.9.x.md`); the pinned uv is 0.10.9 (`ci.yml:61`, `:209`, `:252`, `ml-path.yml:54`, `tests/test_bf1008_c2_ci_workflows.py:34`), so no pin moves. uv reads it only from the workspace root `pyproject.toml` (settings reference), which this is.
- **The lock is produced by a command, not a Q block:** `uv lock` after Q-1 and Q-2 (section 4, row C1). Expected movement, checked structurally by `lock_probe.py` (section 4): the orjson package entry goes; chromadb's `{ name = "orjson" }` line (`:561`) goes (the settings reference: an excluded package "will be omitted from the dependency list entirely"); a `[manifest]` table with `excludes = ["orjson"]` appears (uv writes `excludes` into `[manifest]` and `Lock::satisfies` compares it: uv's lockfile source `lock/mod.rs`, docs.rs crate version 0.0.54); new entries `meteorjson` (3.13.x, with `[package.optional-dependencies] orjson = [{ name = "meteorjson-orjson" }]`) and `meteorjson-orjson` (0.1.x, depending on meteorjson); the `probos` entry gains one `dependencies` line and one `requires-dist` line. **chromadb's entry is not unchanged:** it loses that one line; nothing else in it may move. Every other package entry and the top-level keys must be equal.
- **The standing venv is not touched.** The Builder never runs `uv sync`, `uv pip` or `pip` against `D:\ProbOS\.venv`; `uv lock` touches no environment.
- *Rejected:* a stub `orjson` package in ProbOS (shadows a native package, keeps a copy of its API here; consult `orjsoncorr2`); `override-dependencies` (forces a version, cannot replace a package); waiting for a chromadb without orjson (none verified).

**D2. Test strategy, given where tests run.** One new file, `tests/test_bf1037_s6_meteorjson.py` (Q-9), 7 functions:
- **Static half** (T1 to T3, every venv): `pyproject.toml` and `uv.lock` parsed with `tomllib`.
- **Installed half** (T4 to T7): marked `skipif(importlib.util.find_spec("meteorjson") is None)`. Where they run:
  | Where | Installs | T1-T3 | T4-T6 | T7 (discord) |
  |---|---|---|---|---|
  | standing venv (gate before the Captain's sync) | old lock, upstream orjson | pass | skip | skip |
  | CI shards | `uv sync --locked --group dev --extra discovery --extra browser` (`ci.yml:68`) | pass | pass | skip (`importorskip`, as `ci.yml:187-189` describes) |
  | CI `discord-adapter-tests` | `uv sync --locked --group dev --extra discord` (`ci.yml:212`) | pass | pass | pass; the job fails on any skip (`ci.yml:227-228`) |
  | scratch venv (rows V2 to W8, the gate) | section 4 row V2 | pass | pass | pass |
  So Q-3, Q-4, Q-6 add the file to the discord job and to its pin test, which is what makes T7 run durably in CI. Row W7 proves the skip in the standing venv (3 passed, 4 skipped).
- **Smallest scratch proof:** `$S\mini`, a bare venv with only `meteorjson[orjson]` (two wheels, 122,920 and 3,712 bytes on PyPI for cp312 win_amd64 and the shim), rows W1 and W2. It proves the redirect and the second-copy case without the lock.
- **Full scratch venv** `$S\venv`: S4's install set plus `--extra discord` (the standing venv holds discord.py: `D:\ProbOS\.venv\Lib\site-packages\discord\utils.py` exists). Its size is S4's `$S\venv` plus discord.py and aiohttp; not measured here. The gate runs in it, as S4's did (`prompts/bf-1037-s4-filelock.md:189`), so every chromadb test in the suite runs with the redirect.
- **The Captain's step after the merge:** section 12, runbook.

**D3. The redirect's failure modes** (read from `orjson-compat/` in the meteorjson repository: `startup/meteorjson_orjson_startup.pth` is `import _meteorjson_orjson; _meteorjson_orjson.install()`; `install()` puts `_OrjsonFinder` at `sys.meta_path[0]`, once; the finder answers only the name `orjson`, from its own directory; `_meteorjson_orjson/orjson/__init__.py` sets `sys.modules["orjson"] = meteorjson`, so `import orjson` returns the meteorjson module).
**The `.start` file.** The wheel installs two startup files in `Lib\site-packages`: the `.pth` above and `meteorjson_orjson_startup.start`, content `_meteorjson_orjson:install` (row W1, 2026-12-22; the repository's `orjson-compat/startup/` holds both, beside `orjson-stubs/`, type stubs, not a module that `import orjson` can find). A `.start` file is PEP 829's startup entry point (`pkg.mod:callable`, Python 3.15, Final): from 3.15 to 3.17 a same-named `.start` makes `site` skip the `import` lines of the `.pth` and call the entry point instead, after every `.pth` path line; from 3.18 `.pth` import lines are ignored. Both run inside `site`, so `-S` skips both. On 3.12 `site` reads only names ending in `.pth` (`site.py:245` of the uv CPython 3.12 the venvs use), so the `.start` file is inert. It changes no property below on 3.12; on 3.15 or later P1 holds through the `.start` entry, and `install()` adds the finder once either way.
| Property | Expected behaviour | chromadb | discord.py | Test |
|---|---|---|---|---|
| P1 an `import orjson` before the hook | the `.pth` runs in `site`, before any `-c`, script or `-m` code; only `-S` (or an embedder without `site`) skips it, and then, upstream being excluded, the import raises `ModuleNotFoundError` | loud: `import chromadb` paths that reach `base_http_client` fail | silent fallback to stdlib `json` (`utils.py:669-672`), which carries none of these advisories | T4 (fresh `-I` interpreter); M5 (section 6: normal run, all 7 ERROR at setup; `--noconftest`, T4 to T7 fail) |
| P2 a second, upstream copy installed | the finder at position 0 answers first: `import orjson` still returns meteorjson; the old copy is dead weight, and would load only under P1's `-S` | uses meteorjson | uses meteorjson | T5 (no `orjson` distribution, path search finds none); W2; M6 |
| P3 an API outside orjson 3.13.0 | `AttributeError` at the call | loud | loud | row W5 lists every `orjson.<name>` in site-packages and checks each on meteorjson |
| P4 the extra missing (meteorjson alone) | `ModuleNotFoundError` for `import orjson` | loud | silent fallback, caught by T7 (`HAS_ORJSON is True`) | M5 (normal run: all 7 ERROR at setup, `tests/conftest.py`'s session fixture imports chromadb; `--noconftest`: T4 to T7 fail, T1 to T3 pass) |
| P5 Windows | cp312, cp313, cp314 and cp315 `win_amd64` wheels exist (PyPI 3.13.0 file list); the `.pth` and the `.start` land in `Lib\site-packages` | | | W1, W4 print both paths |

**D4. Dependabot.** When orjson leaves the lock, alerts 560, 561 and 562 should each leave the `open` state on GitHub's next scan of `uv.lock`. I expect the state S4's acceptance expected for removed filelock versions (`prompts/bf-1037-s4-filelock.md:202`), not `auto_dismissed` (that state belongs to auto-triage rules); not verified. The acceptance checks "not `open`, not `dismissed`" and records the state. `.github/dependabot.yml` needs nothing: no ignore rule (the S4/#1994 rule: never one for a whole dependency), and `test_the_repository_aiohttp_cap_and_ignore_rule_agree` (`tests/test_bf1008_dependabot_config.py:314-323`) keeps the ignore names within `{aiohttp, chromadb}`. meteorjson becomes a watched dependency.

**D5. Tracking.** Q-K1 (`PROGRESS.md`), Q-K2 (`DECISIONS.md`, heading starting `#2029 S6`, as S4's amendment 2 requires), the ledger pair; the #2029 body paragraph, the follow-up issue and the evidence comment in section 12. No roadmap row (S4 section 8).

**D6. License posture and Captain boundary.** `meteorjson` 3.13.0: licence expression `MPL-2.0 AND (Apache-2.0 OR MIT)`, licence files `LICENSE-APACHE`, `LICENSE-MIT`, `LICENSE-MPL-2.0` (PyPI JSON; the README says it "contains source code licensed under the Mozilla Public License 2.0, Apache 2.0, and MIT licenses"). `meteorjson-orjson` 0.1.0: `MPL-2.0` (PyPI JSON; its source file carries `SPDX-License-Identifier: MPL-2.0`). The policy (`THIRD_PARTY_LICENSES.md:70`) allows weak copyleft as a normal dependency, unmodified, never copied into the repository: both are installed by uv from PyPI with locked hashes, unmodified, and no file of theirs enters the repository. A free fork of a security-critical native library maintained by Trail of Bits to 2027-05-31 (README); no key, no payment, nothing across the OSS/commercial boundary. Register entry: Q-8. Inside the delegation; nothing goes to the Captain.

## 3. Operation order and commits

Stage named paths only; `git diff --cached --stat` before each commit, stop on an unexpected file or one with more than 200 deletions (`uv.lock`'s expected deletions are 54, section 4 row C1). Subjects carry no `AD-` or `BF-` token; bodies end `Refs #2029.`; commit and tracker text hold none of the status words of `scripts/gen_ad_ledger.py:132-138`.

0. **C0, the contract.** `prompts/bf-1037-s6-orjson-meteorjson.md`. Subject: `Build prompt for slice 6 of #2029: orjson replaced by meteorjson`.
1. **C1, the change and its tests.** Rows P0 to V1, apply Q-1 to Q-9, rows C1 to W8 and M1 to M6. Subject: `#2029 S6: uv.lock drops orjson; meteorjson's compatibility extra answers import orjson`. Body: pyproject declares meteorjson[orjson] and excludes orjson for uv; the lock loses orjson and gains meteorjson and meteorjson-orjson; CI's discord job runs the new test file; licence register entry; 7 new tests. Paths (6): `pyproject.toml`, `uv.lock`, `.github/workflows/ci.yml`, `tests/test_bf1008_c2_ci_workflows.py`, `tests/test_bf1037_s6_meteorjson.py`, `THIRD_PARTY_LICENSES.md`.
2. **C2, the trackers.** Apply Q-K1 and Q-K2 (`--date` the commit date), the ledger trio of S4 (`prompts/bf-1037-s4-filelock.md:170-174`). Subject: `#2029 S6: the trackers and the ledger pair`. Paths (4): `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.

**The Builder may:** run section 4's rows; create `G:\probos-scratch\bf-1037-s6` (must not exist beforehand) and the probe files in it; change `uv.lock` only through `uv lock`; plant and revert section 6's mutants.
**The Builder may not:** run `uv sync`, `uv pip` or `pip` against `D:\ProbOS\.venv`; edit any file outside the Q blocks and `uv.lock`; touch `prompts/bf-1037-s4-filelock.md`; push, comment on GitHub or dismiss an alert; run the broad gate; commit; `git add -A`; change Defender settings or exclusions.
**Hard stops (keep the files, report):** a P0 premise fails; the locked meteorjson is not 3.13.x or meteorjson-orjson not 0.1.x; `lock_probe.py` prints anything but `lock: ok`; any hard row fails; a mutant marked killed survives; W5 finds a name meteorjson lacks that is used in code.

## 4. Builder rows (PowerShell; paste every named output line)

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell: the probes below are saved as `.py` files in `$S` and run as files. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through; Defender settings and exclusions are never changed.

Setup, once per session:
```
$S = 'G:\probos-scratch\bf-1037-s6'
New-Item -ItemType Directory "$S", "$S\venv" | Out-Null
Remove-Item Env:VIRTUAL_ENV, Env:UV_PROJECT_ENVIRONMENT -ErrorAction SilentlyContinue
$P = 'd:/ProbOS/.venv/Scripts/python.exe'   # read-only use: it runs probe files, nothing is installed into it
$G = "$S\venv\Scripts\python.exe"
$M = "$S\mini\Scripts\python.exe"
```
Save the three probes of section 4a into `$S` before row C1.

| # | Command | Expect | Kind |
|---|---|---|---|
| P0 | `Select-String -Path uv.lock -Pattern '^name = "orjson"', '^\[manifest\]', '^name = "meteorjson'`; `Select-String -Path pyproject.toml -Pattern '^\[tool\.uv', 'meteorjson'`; `uv --version`; `Get-ChildItem env:UV_*` | one `name = "orjson"` hit, no other hit; `uv 0.10.9`; no `UV_` variable | hard |
| V0 | `gh api "repos/seangalliher/ProbOS/dependabot/alerts?state=open&ecosystem=pip&package=orjson&per_page=100" --paginate --jq '.[] \| [.number, .dependency.manifest_path, .security_advisory.ghsa_id, .security_advisory.severity, .security_vulnerability.vulnerable_version_range] \| @tsv'` | 560, 561 and 562 among the rows, each manifest `uv.lock` (2026-12-22: `560 uv.lock GHSA-x24x-6cph-g679 critical >= 3.10.6, <= 3.13.0`; `561 uv.lock GHSA-8w9h-qcf8-jg86 high >= 2.0.10, <= 3.13.0`; `562 uv.lock GHSA-xx49-6mph-j9xm medium >= 3.5.0, <= 3.13.0`); every row recorded; a further row is reported | report |
| V1 | `Invoke-RestMethod https://pypi.org/pypi/meteorjson/json \| Select-Object -ExpandProperty info \| Select-Object version, license_expression, requires_dist` | version 3.13.x; `MPL-2.0 AND (Apache-2.0 OR MIT)`; `meteorjson-orjson~=0.1.0; extra == "orjson"` | hard |
| C1 | `Copy-Item uv.lock "$S\base-uv.lock"`; apply Q-1 to Q-9; `uv lock`; `uv lock --check`; `git diff --stat`; `git diff --numstat -- uv.lock`; `git diff HEAD --name-only`; `& $P -I "$S\lock_probe.py" "$S\base-uv.lock" uv.lock` | `uv lock` reports 200 packages, `Added meteorjson v3.13.0`, `Added meteorjson-orjson v0.1.0`, `Removed orjson v3.11.8`; `uv lock --check` exit 0; `--stat` (unstaged) lists `uv.lock` alone when the Q blocks were staged first; numstat `74 54 uv.lock`; `git diff HEAD --name-only` holds the six C1 paths and no other path except C2 paths applied in the same pass. The 200, 74 and 54 are the values of 2026-12-22; a later re-lock may differ (report). The probe prints `probos gains: [{'name': 'meteorjson', 'extra': ['orjson']}] [{'name': 'meteorjson', 'extras': ['orjson'], 'specifier': '>=3.13.0,<4'}]`, `meteorjson 3.13.0: 45 files match PyPI`, `meteorjson-orjson 0.1.0: 2 files match PyPI` and `lock: ok`; anything but `lock: ok` on its last line is a hard stop | hard |
| W1 | `uv venv --python 3.12 "$S\mini"`; `uv pip install --no-config --python $M "meteorjson[orjson]==<locked meteorjson>"`; `Get-Content "$S\mini\Lib\site-packages\meteorjson_orjson_startup.pth"`; `Get-Content "$S\mini\Lib\site-packages\meteorjson_orjson_startup.start"`; `& $M -I "$S\probe_redirect.py"` | the `.pth` holds exactly `import _meteorjson_orjson; _meteorjson_orjson.install()`; the `.start` holds exactly `_meteorjson_orjson:install`; the probe: `orjson is meteorjson: True`, `orjson.__name__: meteorjson`, hook finders `['_meteorjson_orjson']`, `startup file:` exactly the two files `meteorjson_orjson_startup.pth` and `meteorjson_orjson_startup.start` under `$S\mini\Lib\site-packages`, `orjson distribution: none`, `path finder orjson: None`, round trip `True` | hard |
| W2 | `uv pip install --no-config --python $M orjson==3.11.8`; `& $M -I "$S\probe_redirect.py"` | `orjson is meteorjson: True` still; `orjson distribution: 3.11.8 ...`; `path finder orjson:` a path under `$S\mini` (P2: the hook wins, the copy is visible to T5) | hard |
| V2 | `$env:UV_PROJECT_ENVIRONMENT = "$S\venv"`; `uv sync --locked --python 3.12 --group dev --extra discovery --extra browser --extra discord` | exit 0; record `& $G -VV` | hard |
| W4 | `& $G -I "$S\probe_redirect.py"`; `Get-Content` of the two startup files under `$S\venv\Lib\site-packages` | as W1 (both startup files, same content), paths under `$S\venv` | hard |
| W5 | `Get-ChildItem -Recurse -File -Filter *.py "$S\venv\Lib\site-packages" \| Select-String -Pattern '^\s*(import orjson\|from orjson)' -List \| ForEach-Object Path` (record); then `Get-ChildItem -Recurse -File -Filter *.py "$S\venv\Lib\site-packages" \| Select-String -Pattern 'orjson\.[A-Za-z_][A-Za-z_0-9]*' -AllMatches \| ForEach-Object { $_.Matches.Value } \| Sort-Object -Unique \| Set-Content -Encoding ascii "$S\orjson-names.txt"`; `& $G -I "$S\probe_api.py" "$S\orjson-names.txt"` | the importer list recorded (chromadb and discord at least); `missing: []`, or each missing name traced with `Select-String -SimpleMatch` to file:line, and none used in code | hard |
| F1 | section 7, F1 | green; summary line | hard |
| W7 | section 7, F1-S (standing venv) | `3 passed, 4 skipped`; each skip reason names meteorjson | hard |
| M1-M6 | section 6, each alone, then reverted | as section 6 | hard |
| W8 | V2 again; `& $G -I "$S\probe_redirect.py"`; `& $G -m pytest tests/test_bf1037_s6_meteorjson.py -q -n 0` | `orjson distribution: none`; `startup file:` the two files of W1 under `$S\venv\Lib\site-packages`; `7 passed` | hard |

Afterwards: `Remove-Item Env:UV_PROJECT_ENVIRONMENT`. Keep `$S` until the PR merges (the gate uses `$S\venv`).

### 4a. Probes (save each as named; ASCII)

`$S\lock_probe.py`:
```python
"""BF-1037 S6 row C1: only the expected uv.lock entries move, and every new file matches PyPI."""
import json
import sys
import tomllib
import urllib.request

base = tomllib.loads(open(sys.argv[1], encoding="utf-8").read())
new = tomllib.loads(open(sys.argv[2], encoding="utf-8").read())
problems = []
for key in ("version", "revision", "requires-python", "resolution-markers"):
    if base.get(key) != new.get(key):
        problems.append(f"top-level {key} moved")
if "manifest" in base or new.get("manifest") != {"excludes": ["orjson"]}:
    problems.append(f"manifest: base {base.get('manifest')}, new {new.get('manifest')}")
old = {p["name"]: p for p in base["package"]}
cur = {p["name"]: p for p in new["package"]}
if set(old) - set(cur) != {"orjson"} or set(cur) - set(old) != {"meteorjson", "meteorjson-orjson"}:
    problems.append(f"removed {sorted(set(old) - set(cur))}, added {sorted(set(cur) - set(old))}")
if {"name": "orjson"} not in old["chromadb"].get("dependencies", []):
    problems.append("premise: the base chromadb entry depends on orjson")
for name in sorted(set(old) & set(cur)):
    a, b = json.loads(json.dumps(old[name])), json.loads(json.dumps(cur[name]))
    if name == "chromadb":
        a["dependencies"] = [d for d in a["dependencies"] if d.get("name") != "orjson"]
    if name == "probos":
        added = [d for d in b["dependencies"] if d.get("name") == "meteorjson"]
        spec = [d for d in b["metadata"]["requires-dist"] if d.get("name") == "meteorjson"]
        print("probos gains:", added, spec)
        b["dependencies"] = [d for d in b["dependencies"] if d.get("name") != "meteorjson"]
        b["metadata"]["requires-dist"] = [d for d in b["metadata"]["requires-dist"] if d.get("name") != "meteorjson"]
    if a != b:
        problems.append(f"{name} moved")
for name in ("meteorjson", "meteorjson-orjson"):
    pkg = cur.get(name)
    if pkg is None:
        continue
    url = f"https://pypi.org/pypi/{name}/{pkg['version']}/json"
    with urllib.request.urlopen(url, timeout=60) as response:
        files = {f["url"]: f for f in json.load(response)["urls"]}
    entries = [pkg["sdist"], *pkg.get("wheels", [])]
    for entry in entries:
        f = files.get(entry["url"])
        if f is None or entry.get("hash") != "sha256:" + f["digests"]["sha256"] or entry.get("size") != f["size"]:
            problems.append(f"{name}: {entry['url']} differs from PyPI")
    print(f"{name} {pkg['version']}: {len(entries)} files match PyPI")
wheels = [w["url"] for w in cur.get("meteorjson", {}).get("wheels", [])]
for tag in ("cp312-cp312-win_amd64.whl", "cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"):
    if not any(u.endswith(tag) for u in wheels):
        problems.append(f"no meteorjson wheel {tag}")
print("\n".join(problems) if problems else "lock: ok")
sys.exit(1 if problems else 0)
```

`$S\probe_redirect.py`:
```python
"""BF-1037 S6 rows W1, W2, W4, W8: where `import orjson` goes in this interpreter."""
import importlib.machinery
import importlib.metadata
import sys
import sysconfig
from pathlib import Path

import meteorjson
import orjson

site = Path(sysconfig.get_paths()["purelib"])
print("orjson is meteorjson:", orjson is meteorjson)
print("orjson.__name__:", orjson.__name__)
print("hook finders:", [type(f).__module__ for f in sys.meta_path if type(f).__module__ == "_meteorjson_orjson"])
print("startup file:", sorted(str(p) for p in site.glob("meteorjson_orjson_startup.*")))
try:
    dist = importlib.metadata.distribution("orjson")
    print("orjson distribution:", dist.version, dist.locate_file(""))
except importlib.metadata.PackageNotFoundError:
    print("orjson distribution: none")
spec = importlib.machinery.PathFinder.find_spec("orjson", sys.path)
print("path finder orjson:", None if spec is None else spec.origin)
print("versions:", importlib.metadata.version("meteorjson"), importlib.metadata.version("meteorjson-orjson"))
data = {"a": [1, [2, 3]], "b": "x"}
text = orjson.dumps(data)
print("round trip:", text, orjson.loads(text) == data)
```

`$S\probe_api.py`:
```python
"""BF-1037 S6 row W5: names used as orjson.<name> in site-packages that the redirected module lacks."""
import sys

import orjson

names = sorted({line.strip().split(".", 1)[1] for line in open(sys.argv[1], encoding="ascii") if line.startswith("orjson.")})
missing = [name for name in names if not hasattr(orjson, name)]
print(f"names: {len(names)}; missing: {missing}")
```

## 5. Check: the consumer census (Grep tool on `G:\tmp\main-read-b041719fe`)

1. **Names orjson or meteorjson** (pattern `orjson|meteorjson`, whole checkout; ripgrep honours `.gitignore`, so `.venv` is not searched): 49 hits in 2 files: `uv.lock` 48, `src/probos/cognitive/agent_designer.py:234` (prompt text: "use json instead of orjson"; unchanged, still true advice for generated agent code). No workflow, script, test, prompt or tracker names either.
2. **Install from the lock:** `ci.yml:68` (shards), `:212` (discord job), `:255` (ui-tests, whose vitest runs a Python backend), `ml-path.yml:62`; all `uv sync --locked` under `UV_LOCKED: "1"` (`ci.yml:13-14`) with uv 0.10.9. Each now installs meteorjson and meteorjson-orjson and no orjson. `ml-path.yml` runs on the PR because `uv.lock` changed (`ml-path.yml:10-23`, read for S4); `scripts/ml_path_check.py` names no orjson (item 1). `docs.yml:28` installs `docs/requirements.txt` with hashes, not the lock: unaffected. `cowork-image.yml`: no `uv sync` or `pip install` line (Grep of the workflows); unaffected.
3. **The discord job's file list:** pinned by `tests/test_bf1008_c2_ci_workflows.py:44-50` (`DISCORD_FILES`) and `:314-329`; described at `:14-15` and `ci.yml:187-191`; `DECISIONS.md:1306` (history of F10, not edited). Grep `runs_the_five_adapter_files|five adapter|DISCORD_FILES` (prompts excluded): those hits only. Q-3 to Q-7.
4. **BF-1008 tests:** `test_bf1008_c2_ci_workflows.py` (Q-5 to Q-7; its lock guard reads parsed YAML and every setup-uv pin, unaffected); `test_bf1008_dependabot_config.py` (`locked_version` at `:167-176` parses the lock with `tomllib` per package name, chromadb still once; the aiohttp parser matches aiohttp only; unaffected); `test_bf1008_c3_pinned_installs.py` (docs and cowork requirement files and the model register headings `:251-276`; Q-8's heading is not a model heading; unaffected); `test_bf1008_c2_ml_path.py` (path list incl. `uv.lock`, read for S4; unaffected).
5. **Parse `pyproject.toml`:** `test_ad1219_advertised_libraries_are_installed.py:42-63` (name regex accepts `name[extra]`; one more core name), `test_bf1030_process_timing_marker.py:117-120` and `test_ad1391_serial_pass.py:897` (`[tool.pytest.ini_options]`, unaffected by a new `[tool.uv]`), `scripts/wave-*-precheck.ps1:252-258` (`timeout =` regex; Q-2 adds no `timeout` line). `scripts/select_tests.py:266-269` lists `pyproject.toml` and `uv.lock` as blast-radius patterns: a selected run selects everything.
6. **Read `THIRD_PARTY_LICENSES.md`:** `test_ad705a_offline_stt_config.py:47-63` (first occurrence of "whisper.cpp" and "OpenAI Whisper"; Q-8 names neither) and item 4.
7. **Python started without `site`:** Grep `"-S"` over `*.py`: `tests/test_ad1391_map_capture.py:2502` (imports select_tests' audit module only) and a curl argument. Nothing in the repository starts an interpreter without `site` that imports orjson.

## 6. Check: what each new or rewritten test proves; mutants

| Test | Proves |
|---|---|
| T1 | `pyproject.toml` core list holds one `meteorjson` requirement with extra `orjson`, no marker, admitting 3.13.0 and refusing 3.12.0 and 4.0.0; no requirement anywhere names orjson |
| T2 | `[tool.uv] exclude-dependencies == ["orjson"]` |
| T3 | `uv.lock`: `[manifest] excludes == ["orjson"]`; no orjson package; no entry depends on orjson; meteorjson 3.13 to below 4 with its `orjson` extra pointing to meteorjson-orjson; probos depends on `meteorjson` with extra `orjson` |
| T4 | in this process and in a fresh `-I` interpreter, `orjson is meteorjson` and the extra's finder is on `sys.meta_path` (P1) |
| T5 | no `orjson` distribution, and the plain path search finds no module named orjson (P2) |
| T6 | `chromadb.api.base_http_client.json is meteorjson`; a `PersistentClient` collection named `bf1037_s6` (chromadb 1.5.8 requires 3 to 512 characters from `[a-zA-Z0-9._-]`, alphanumeric at both ends) with ProbOS's network-free embedding function returns its documents and metadata through a second client and answers a query. Both clients are held in names (`writer`, `reader`) and each is closed in a `finally`, the reader inside the writer's, so they are released even when an assertion fails or `get_collection` raises. Why: chromadb 1.5.8 keeps one `System` per path in `SharedSystemClient._identifier_to_system`, counted in `_identifier_to_refcount`; each client adds 2 (itself and its admin client, `api/client.py:104`, `shared_system_client.py:24-26`, `:94-99`), so v1's two unreleased clients left count 4 and the System open, holding `data_level0.bin` for the worker's lifetime (review round 1, finding 1; WinError 32 on removal). `Client.close()` (`api/client.py:590-624`, idempotent) releases both of a client's references; the last release pops the System and calls `system.stop()` (`shared_system_client.py:114-124`). The repository releases chromadb clients by calling `close()` (`episodic.py:1831`, `semantic.py:254`, `evolution_store.py:195`, `procedure_store.py:407`; each inside a `try` body with an exception handler, review round 2). T6 calls it in `finally` so both handles are released even when an assertion or a call fails; `close()` is idempotent (`api/client.py:613-616`); chromadb's context-manager form (`__exit__` calls `close()`, `api/client.py:626-637`) is equivalent and not used. The test asserts nothing about `SharedSystemClient` (other tests in the process may hold systems: order-dependent). **Orchestrator's check (outside the repository):** the reviewer's `G:\tmp\review-bf1037s6\check_test_resource_lifetime.py` pattern run on the repaired body in `$S\venv` reports 0 entries in `_identifier_to_system` after `gc.collect()` and a successful `shutil.rmtree` of the temporary database |
| T7 | discord.py: `HAS_ORJSON is True`, `_from_json is meteorjson.loads`, `_to_json` gives compact JSON that `_from_json` reads back (P4's silent fallback caught) |
| Q-7 | the discord job runs `DISCORD_FILES`, now six files; same assertions under a name without "five" |

7 functions, 7 collected. **Campaign of record:** record the C1 tree id and the sha256 of the six C1 files with F1 and the mutant results.

Mutants (in the scratch venv on the C1 tree; each alone, then reverted; M5 and M6 are reverted by row V2):
| Label | Plant | Killed by |
|---|---|---|
| M1 | `pyproject.toml`: delete the line `exclude-dependencies = ["orjson"]` | T2 |
| M2 | `pyproject.toml`: `"meteorjson[orjson]>=3.13.0,<4",` to `"meteorjson>=3.13.0,<4",` | T1 |
| M3 | `uv.lock`: the `excludes = ["orjson"]` line to `excludes = []` | T3 |
| M4 | `uv.lock`: add `    { name = "orjson" },` back into chromadb's `dependencies` list | T3 |
| M5 | `uv pip uninstall --no-config --python $G meteorjson-orjson` | normal run (the command below): all 7 tests ERROR at setup, T1 to T3 included, because `tests/conftest.py`'s session fixture `_bf919_no_model_download` imports `tests/fixtures/model_download_guard.py`, which imports chromadb, which fails on `import orjson`; with `--noconftest` added: T4, T5, T6, T7 fail and T1 to T3 pass. Killed in both runs; record both |
| M6 | `uv pip install --no-config --python $G orjson==3.11.8` | T5 (T4, T6, T7 pass: the hook wins) |

Run each with `& $G -m pytest tests/test_bf1037_s6_meteorjson.py -q -n 0` (M5 also with `--noconftest`). 6 mutants, 6 expected killed.

**Rerun after revision 2 (T6's cleanup only):** the unmutated control (W8's file run, `7 passed`), M5 in both runs, and the orchestrator's resource-lifetime check above. M1 to M4 need no rerun (they mutate `pyproject.toml` or `uv.lock` and are killed by T1 to T3, which did not change); M6 needs none (T6 passes there through the same success path the control exercises, and T5 kills it).

## 7. Focused commands, gate

- **F1 (C1, scratch venv):** `& $G -m pytest tests/test_bf1037_s6_meteorjson.py tests/test_bf1008_c2_ci_workflows.py tests/test_bf1008_dependabot_config.py tests/test_bf1008_c3_pinned_installs.py tests/test_bf1008_c2_ml_path.py tests/test_ad1219_advertised_libraries_are_installed.py tests/test_ad705a_offline_stt_config.py tests/test_bf657_local_embedding_fallback.py tests/test_discord_adapter.py tests/test_ad807_discord_refresh.py tests/test_ad472_channel_adapters.py tests/test_bf914_channel_allow_lists.py tests/test_bf802_adapter_egress.py -q -n 0` (13 files).
- **F1-S (C1, standing venv, row W7):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1037_s6_meteorjson.py -q -n 0 -rs`.
- **F3 (C2):** S4's ledger trio (`prompts/bf-1037-s4-filelock.md:170-174`).
- `git diff --check` before each commit.

**Gate (main session).** Merge the base first. `& $G scripts/run_test_gate.py --label bf-1037-s6 --preflight-only`, then `& $G scripts/run_test_gate.py --label bf-1037-s6 --receipt logs/gates/bf-1037-s6.receipt.json` in `$S\venv`, as S4 did; workers per **Gate workers**, `--select` only if **Selected gate status** reads in effect; outside the nightly window. A red naming orjson, meteorjson, chromadb or discord is a stop for the Architect.

## 8. Builder and reviewer briefs

**Builder brief.** Implement sections 3, 4 and 9 in order. The Captain's standing rules of 2026-12-22 bind every command: never pipe long inline Python through PowerShell (save a probe as a `.py` file in `$S` and run the file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through; Defender settings and exclusions are never changed. Never run `uv sync`, `uv pip` or `pip` against `D:\ProbOS\.venv`.

**Review brief (one round, C1 and C2; supply-chain and data-integrity focus).** Same standing rules. Verify:
1. Across the batch, the changed files are the six C1 paths and the four C2 paths.
2. `uv.lock`: removed package set `{orjson}`, added `{meteorjson, meteorjson-orjson}`; `[manifest] excludes = ["orjson"]`; chromadb lost only `{ name = "orjson" }`; probos gained only the meteorjson dependency and requires-dist lines; every other entry and the top-level keys equal the base; every url, sha256 and size of the two new entries equals PyPI's JSON for the locked versions.
3. `pyproject.toml`: one new core requirement `meteorjson[orjson]>=3.13.0,<4`, one new `[tool.uv]` table holding only `exclude-dependencies = ["orjson"]`; nothing else moved.
4. The redirect: the installed startup files are exactly `meteorjson_orjson_startup.pth`, holding only `import _meteorjson_orjson; _meteorjson_orjson.install()`, and `meteorjson_orjson_startup.start`, holding only `_meteorjson_orjson:install` (inert on 3.12, D3), and the finder answers only the name `orjson` (repository `orjson-compat/`); W1, W2, W4 and W8 records match section 4.
5. T4 to T7 skip only when meteorjson is not importable; the discord job lists the new file and still fails on a skip; no test edits beyond Q-5 to Q-7 and the new file.
6. Q-8's licence statements match the PyPI JSON and repository licence files; tracker and commit text hold none of the status words and claim no alert as cleared.
**Consumers that must accept it:** `uv sync --locked` in four CI jobs with uv 0.10.9; chromadb's and discord.py's `import orjson` in every process of the vessel after the Captain's sync; the ledger test.

## 9. Implementation

### Q-1: `pyproject.toml` (base `:40-42`, the dependency; commit C1)

SEARCH:
```toml
    "jsonschema>=4.0",
    "chromadb>=1.0",
    "sentence-transformers>=3.0",
```
REPLACE:
```toml
    "jsonschema>=4.0",
    "chromadb>=1.0",
    # BF-1037 S6 (#2029): chromadb imports orjson at module level, and orjson 3.11.8 carries Dependabot alerts
    # 560 to 562 with no patched release. The extra's startup hook makes every `import orjson` load meteorjson,
    # Trail of Bits' API-compatible fork, maintained to 2027-05-31; [tool.uv] below keeps upstream orjson out.
    "meteorjson[orjson]>=3.13.0,<4",
    "sentence-transformers>=3.0",
```

### Q-2: `pyproject.toml` (base `:177-181`, the uv table; commit C1)

SEARCH:
```toml
[project.entry-points."probos.extensions"]
# (intentionally empty)

[tool.setuptools.packages.find]
where = ["src"]
```
REPLACE:
```toml
[project.entry-points."probos.extensions"]
# (intentionally empty)

[tool.uv]
# BF-1037 S6 (#2029): upstream orjson is never installed, even as chromadb's dependency; meteorjson[orjson]
# answers `import orjson` (the dependency above). uv reads this from the workspace root only. Move off meteorjson
# before its maintenance window ends on 2027-05-31.
exclude-dependencies = ["orjson"]

[tool.setuptools.packages.find]
where = ["src"]
```

### Q-3: `.github/workflows/ci.yml` (base `:189-191`, the discord job's comment; commit C1)

SEARCH:
```yaml
  # (pytest.importorskip). This job installs the discord extra from the lock and runs the five adapter test files
  # only, not a second copy of the shard; its last step fails the job when any of their tests was skipped.
  # tests/test_bf1008_c2_ci_workflows.py pins its install line and its steps.
```
REPLACE:
```yaml
  # (pytest.importorskip). This job installs the discord extra from the lock and runs the five adapter test files
  # and #2029 S6's meteorjson file (discord.py's orjson import must reach meteorjson), not a second copy of the
  # shard; its last step fails the job when any of their tests was skipped.
  # tests/test_bf1008_c2_ci_workflows.py pins its install line and its steps.
```

### Q-4: `.github/workflows/ci.yml` (base `:223-225`, the discord job's file list; commit C1)

SEARCH:
```yaml
          tests/test_bf914_channel_allow_lists.py
          tests/test_bf802_adapter_egress.py
          --junitxml "${{ runner.temp }}/discord-adapter-junit.xml"
```
REPLACE:
```yaml
          tests/test_bf914_channel_allow_lists.py
          tests/test_bf802_adapter_egress.py
          tests/test_bf1037_s6_meteorjson.py
          --junitxml "${{ runner.temp }}/discord-adapter-junit.xml"
```

### Q-5: `tests/test_bf1008_c2_ci_workflows.py` (base `:14-17`, the module docstring; commit C1)

SEARCH:
```python
F10. ``discord-adapter-tests`` installs the discord extra from the lock, runs the five adapter files, and fails
when any of their tests was skipped.

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_ci_workflows.py -q -n 0
```
REPLACE:
```python
F10. ``discord-adapter-tests`` installs the discord extra from the lock, runs the five adapter files and #2029
S6's meteorjson file, and fails when any of their tests was skipped.

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_ci_workflows.py -q -n 0
```

### Q-6: `tests/test_bf1008_c2_ci_workflows.py` (base `:48-51`, `DISCORD_FILES`; commit C1)

SEARCH:
```python
    "tests/test_bf914_channel_allow_lists.py",
    "tests/test_bf802_adapter_egress.py",
)
JUNIT = "${{ runner.temp }}/discord-adapter-junit.xml"
```
REPLACE:
```python
    "tests/test_bf914_channel_allow_lists.py",
    "tests/test_bf802_adapter_egress.py",
    "tests/test_bf1037_s6_meteorjson.py",  # #2029 S6: discord.py's orjson import reaches meteorjson
)
JUNIT = "${{ runner.temp }}/discord-adapter-junit.xml"
```

### Q-7: `tests/test_bf1008_c2_ci_workflows.py` (base `:311-315`, the test's name; commit C1)

SEARCH:
```python
    assert install["run"] == "uv sync --locked --group dev --extra discord"


def test_discord_job_runs_the_five_adapter_files_and_fails_on_a_skip() -> None:
    job = _job("ci.yml", DISCORD_JOB)
```
REPLACE:
```python
    assert install["run"] == "uv sync --locked --group dev --extra discord"


def test_discord_job_runs_its_listed_files_and_fails_on_a_skip() -> None:
    job = _job("ci.yml", DISCORD_JOB)
```

### Q-8: `THIRD_PARTY_LICENSES.md` (base `:115-118`, after markdown-it-py; commit C1)

SEARCH:
```markdown
- Used by: `src/probos/cognitive/hidden_profile_probe.py` (`_own_lines`, its `commonmark` preset parser)
- Installed via `pyproject.toml` `[project.dependencies]`: `markdown-it-py>=2.2.0` (already installed as a required dependency of `rich`).

## cryptography (AD-706f)
```
REPLACE:
```markdown
- Used by: `src/probos/cognitive/hidden_profile_probe.py` (`_own_lines`, its `commonmark` preset parser)
- Installed via `pyproject.toml` `[project.dependencies]`: `markdown-it-py>=2.2.0` (already installed as a required dependency of `rich`).

## meteorjson and meteorjson-orjson (BF-1037 S6, #2029)

- Project: <https://github.com/trailofbits/meteorjson> (PyPI `meteorjson` 3.13.0 and `meteorjson-orjson` 0.1.0, both released 2026-12-09)
- Author: Trail of Bits; a temporary fork of orjson, maintained to 2027-05-31 (its README)
- License: `meteorjson` is `MPL-2.0 AND (Apache-2.0 OR MIT)` (PyPI licence expression; licence files `LICENSE-MPL-2.0`, `LICENSE-APACHE`, `LICENSE-MIT`); `meteorjson-orjson` is `MPL-2.0`. Weak copyleft: used unmodified as a normal dependency, as the License policy above allows; no file of either is copied into this repository.
- Used by: no ProbOS module imports either. `meteorjson-orjson` installs a startup file, `meteorjson_orjson_startup.pth`, whose import hook makes `import orjson` load `meteorjson`; chromadb (`chromadb/api/base_http_client.py`) and discord.py (`discord/utils.py`, with the `discord` extra) import orjson.
- Installed via `pyproject.toml` `[project.dependencies]`: `meteorjson[orjson]>=3.13.0,<4`, with `[tool.uv] exclude-dependencies = ["orjson"]` keeping upstream orjson out of `uv.lock`.

## cryptography (AD-706f)
```

### Q-9: `tests/test_bf1037_s6_meteorjson.py` (new file; commit C1)

```python
"""BF-1037 S6 (#2029): orjson leaves the lock, and meteorjson's compatibility extra answers ``import orjson``.

Static half, run in every venv: ``pyproject.toml`` declares ``meteorjson[orjson]`` and tells uv to exclude orjson;
``uv.lock`` holds meteorjson and meteorjson-orjson, records the exclusion, and no entry in it depends on orjson.

Installed half, run only where meteorjson is installed (CI's uv jobs and any venv synced from this lock; a venv
synced from an older lock skips it): ``import orjson`` gives the meteorjson module through the extra's startup
hook, no upstream orjson is on the path, chromadb's HTTP client module and discord.py's JSON helpers are bound to
meteorjson, and an embedded chromadb collection returns what it stored. CI's discord job runs this file and fails
on any skip (``.github/workflows/ci.yml``, ``discord-adapter-tests``).

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1037_s6_meteorjson.py -q -n 0
"""

from __future__ import annotations

import importlib.machinery
import importlib.metadata
import importlib.util
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from packaging.requirements import Requirement
from packaging.version import Version

REPO_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = REPO_ROOT / "pyproject.toml"
UV_LOCK = REPO_ROOT / "uv.lock"
HOOK_MODULE = "_meteorjson_orjson"
# chromadb 1.5.8 refuses a collection name shorter than 3 characters.
COLLECTION = "bf1037_s6"

needs_meteorjson = pytest.mark.skipif(
    importlib.util.find_spec("meteorjson") is None,
    reason="meteorjson is not installed here; a venv synced from this uv.lock has it (#2029 S6)",
)


def _pyproject() -> dict[str, Any]:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


def _lock() -> dict[str, Any]:
    return tomllib.loads(UV_LOCK.read_text(encoding="utf-8"))


def _dependency_names(package: dict[str, Any]) -> set[str]:
    """Every name a lock entry depends on: its dependencies, each extra and each dev group."""
    lists = [package.get("dependencies", [])]
    lists += list(package.get("optional-dependencies", {}).values())
    lists += list(package.get("dev-dependencies", {}).values())
    return {item["name"] for items in lists for item in items}


# -- static half ------------------------------------------------------------------------------------------------


def test_pyproject_declares_meteorjson_with_its_orjson_extra() -> None:
    pyproject = _pyproject()
    project = pyproject["project"]
    found = [req for req in map(Requirement, project["dependencies"]) if req.name == "meteorjson"]

    assert len(found) == 1, found
    assert found[0].extras == {"orjson"}
    assert found[0].marker is None
    assert found[0].specifier.contains("3.13.0")
    assert not found[0].specifier.contains("3.12.0") and not found[0].specifier.contains("4.0.0")
    every = list(project["dependencies"])
    for extra in project.get("optional-dependencies", {}).values():
        every.extend(extra)
    for group in pyproject.get("dependency-groups", {}).values():
        every.extend(item for item in group if isinstance(item, str))
    assert not [text for text in every if Requirement(text).name == "orjson"]


def test_uv_excludes_upstream_orjson() -> None:
    assert _pyproject()["tool"]["uv"]["exclude-dependencies"] == ["orjson"]


def test_the_lock_records_the_exclusion_and_no_entry_depends_on_orjson() -> None:
    lock = _lock()
    packages = {package["name"]: package for package in lock["package"]}

    assert lock["manifest"]["excludes"] == ["orjson"]
    assert "orjson" not in packages
    assert not [name for name, package in packages.items() if "orjson" in _dependency_names(package)]
    assert Version("3.13.0") <= Version(packages["meteorjson"]["version"]) < Version("4")
    assert packages["meteorjson"]["optional-dependencies"]["orjson"] == [{"name": "meteorjson-orjson"}]
    assert {"name": "meteorjson"} in packages["meteorjson-orjson"]["dependencies"]
    assert {"name": "meteorjson", "extra": ["orjson"]} in packages["probos"]["dependencies"]


# -- installed half ---------------------------------------------------------------------------------------------


@needs_meteorjson
def test_import_orjson_gives_meteorjson_here_and_in_a_fresh_interpreter(tmp_path: Path) -> None:
    import meteorjson
    import orjson

    assert orjson is meteorjson
    assert any(type(finder).__module__ == HOOK_MODULE for finder in sys.meta_path)
    code = (
        "import sys, orjson, meteorjson; "
        f"print(orjson is meteorjson, any(type(f).__module__ == {HOOK_MODULE!r} for f in sys.meta_path))"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=120, check=False
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.split() == ["True", "True"]


@needs_meteorjson
def test_no_upstream_orjson_is_installed() -> None:
    with pytest.raises(importlib.metadata.PackageNotFoundError):
        importlib.metadata.distribution("orjson")
    # The path search alone, without the extra's finder, finds no module named orjson.
    assert importlib.machinery.PathFinder.find_spec("orjson", sys.path) is None
    assert importlib.metadata.version("meteorjson-orjson")


@needs_meteorjson
def test_chromadb_binds_meteorjson_and_a_collection_returns_what_it_stored(tmp_path: Path) -> None:
    import chromadb
    import meteorjson
    from chromadb.api import base_http_client

    from probos.knowledge.embeddings import LocalHashEmbeddingFunction

    assert base_http_client.json is meteorjson
    path = str(tmp_path / "chroma")
    # chromadb shares one System per path, counted per client: release both handles even when an assertion
    # fails, so the worker keeps no database file open and tmp_path can be removed on Windows.
    writer = chromadb.PersistentClient(path=path)
    try:
        collection = writer.get_or_create_collection(
            COLLECTION, embedding_function=LocalHashEmbeddingFunction()
        )
        collection.add(
            ids=["a", "b"],
            documents=["first record", "second record"],
            metadatas=[{"kind": "x", "n": 1}, {"kind": "y", "n": 2}],
        )
        reader = chromadb.PersistentClient(path=path)
        try:
            again = reader.get_collection(
                COLLECTION, embedding_function=LocalHashEmbeddingFunction()
            )
            got = again.get(ids=["a", "b"], include=["documents", "metadatas"])

            assert dict(zip(got["ids"], got["documents"])) == {"a": "first record", "b": "second record"}
            assert dict(zip(got["ids"], got["metadatas"])) == {"a": {"kind": "x", "n": 1}, "b": {"kind": "y", "n": 2}}
            assert again.query(query_texts=["first record"], n_results=1)["ids"] == [["a"]]
        finally:
            reader.close()
    finally:
        writer.close()


@needs_meteorjson
def test_discord_json_helpers_use_meteorjson() -> None:
    pytest.importorskip("discord")
    import meteorjson
    from discord import utils

    payload = {"op": 2, "d": {"content": "hello", "nested": [[1, 2], [3]]}}
    text = utils._to_json(payload)

    assert utils.HAS_ORJSON is True
    assert utils._from_json is meteorjson.loads
    assert text == '{"op":2,"d":{"content":"hello","nested":[[1,2],[3]]}}'
    assert utils._from_json(text) == payload
```

### Q-K1: `PROGRESS.md` (top insertion; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1037 S6 (YYYY-MM-DD), #2029 -- orjson leaves uv.lock: chromadb's and discord.py's `import orjson` loads meteorjson, Trail of Bits' API-compatible fork, for Dependabot alerts 560 (critical, `dumps`), 561 (high) and 562 (medium), the last two orjson's `loads` advisories, none patched upstream.**
- **The change.** `pyproject.toml` declares `meteorjson[orjson]>=3.13.0,<4` and `[tool.uv] exclude-dependencies = ["orjson"]` (uv 0.9.8 or later; the lock is written by uv 0.10.9). `uv.lock` loses the orjson 3.11.8 entry and chromadb's dependency on it, and gains meteorjson, meteorjson-orjson and a `[manifest]` exclusion. The extra's startup file puts an import hook on `sys.meta_path`, so `import orjson` returns the meteorjson module. CI's discord job runs the new test file `tests/test_bf1037_s6_meteorjson.py` (7 tests). Licence register entry added (MPL-2.0 AND (Apache-2.0 OR MIT), unmodified dependency).
- **Evidence** is recorded on #2029: the rows of a Windows scratch venv synced from the new lock (where `import orjson` goes, whether an orjson distribution is present, chromadb's and discord.py's bindings, an embedded chromadb collection round trip), the focused runs and the six mutants, each with its result. The batch's broad gate receipt and the PR's CI (shards, discord job, ML path) carry the rest.
- **Not claimed.** The three alerts count as cleared only when GitHub reports them so after the merge. The vessel's `.venv` keeps orjson until the Captain re-syncs it with its extras and restarts the vessel. meteorjson is maintained to 2027-05-31; a follow-up issue tracks the move off it. Contract `prompts/bf-1037-s6-orjson-meteorjson.md`.

```

### Q-K2: `DECISIONS.md` (top of Era V; commit C2)

SEARCH (the ASCII tail of the heading `## Era V`, an em dash, `Civilization (Phases 31-36)`; the tail occurs once in `DECISIONS.md`, at `:11`, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2029 S6 -- BF-1037: orjson replaced by meteorjson through its compatibility extra (YYYY-MM-DD, #2029)
- *Scope.* `pyproject.toml` (one dependency, one `[tool.uv]` table), `uv.lock`, the licence register, CI's discord job file list and its pin test, one new test file. Contract `prompts/bf-1037-s6-orjson-meteorjson.md`.
- *Why.* orjson 3.11.8 carries Dependabot alerts 560 (critical, `dumps`), 561 (high) and 562 (medium) (the `loads` advisories), with no patched release, and chromadb imports orjson at module level. The Architect's ruling of 2026-12-22 (#2029) chose the fork inside the delegation.
- *Mechanism.* `meteorjson-orjson` ships `meteorjson_orjson_startup.pth` (and a `.start` file, the Python 3.15 form of the same entry point, inert on 3.12), which puts a finder first on `sys.meta_path`; `import orjson` then returns the meteorjson module. `exclude-dependencies` keeps upstream orjson out of the lock, so an interpreter started without `site` fails the import instead of loading the old copy.
- *Rejected.* A ProbOS stub named `orjson`; `override-dependencies`; waiting for a chromadb release without orjson.
- *Reversal.* Revert C1 and re-sync. Before 2027-05-31, move to a patched orjson or a chromadb without it (the follow-up issue).

```

## 10. PR body paragraph

> **BF-1037 S6 (#2029): orjson replaced by meteorjson (Dependabot alerts 560, 561, 562).** orjson 3.11.8 has no patched release for alert 560 (critical, `dumps`) or alerts 561 (high) and 562 (medium), its `loads` advisories, and chromadb imports it at module level. `pyproject.toml` now declares `meteorjson[orjson]>=3.13.0,<4`, Trail of Bits' API-compatible fork (maintained to 2027-05-31; MPL-2.0 AND (Apache-2.0 OR MIT), used unmodified), and `[tool.uv] exclude-dependencies = ["orjson"]`. `uv.lock` loses orjson and chromadb's dependency on it and gains meteorjson and meteorjson-orjson; the extra's startup hook makes chromadb's and discord.py's `import orjson` load meteorjson. Seven new tests (static checks of pyproject and the lock everywhere; the redirect, chromadb and discord.py where meteorjson is installed), added to CI's discord job. Evidence on #2029: a Windows scratch venv synced from the lock, six mutants with their results, the gate in that venv. **After the merge, the Captain:** stop the vessel, re-sync `d:/ProbOS/.venv` with its extras (section 12 of the contract), check `tests/test_bf1037_s6_meteorjson.py`, restart. Refs #2029.

## 11. What this does not change

- `src/` (no ProbOS module imports orjson or meteorjson); `agent_designer.py:234`'s prompt advice.
- `.github/dependabot.yml`, `ml-path.yml`, `docs.yml`, `cowork-image.yml`, `scripts/ml_path_check.py`, `scripts/ml_path_reference.json`.
- chromadb 1.5.8 and every other locked version; the uv pin 0.10.9.
- `DECISIONS.md:1306` (F10's history says five files; the S6 entry records the sixth).
- The vessel's `.venv` until the Captain's sync; S2, S3, S5 of #2029; the chromadb alerts (#1994).
- **Shared files:** `PROGRESS.md`, `DECISIONS.md` and the ledger pair: top insertions; regenerate the pair after any merge, never hand-merge.

## 12. Tracking and GitHub text (the orchestrator posts; the Builder posts nothing)

**#2029 body, S6 paragraph** (add under "What to do"):
> **S6, orjson (uv.lock; added 2026-12-22).** Alerts 560 (critical, `dumps`), 561 (high) and 562 (medium), the last two the `loads` advisories; orjson 3.11.8, no patched release. The Architect's ruling (consult orjsoncorr2, comment 7936000786): replace orjson by `meteorjson[orjson]` with `[tool.uv] exclude-dependencies = ["orjson"]`, inside the delegation. Contract `prompts/bf-1037-s6-orjson-meteorjson.md`: lock produced by `uv lock` and checked structurally, seven tests, a Windows scratch venv, six mutants, one broad gate. Post-merge: none of the three alerts `open`, the Captain's re-sync and restart, a follow-up issue to move off meteorjson before 2027-05-31.

**Evidence comment on #2029** (before C2): V0's rows; V1; C1's numstat and `lock_probe.py` output; W1, W2, W4, W5, W7, W8 outputs; F1's summary; the mutant table with results, the C1 tree id and the six files' sha256.

**Follow-up issue** (filed with the merge; title `Move off meteorjson before its maintenance window ends on 2027-05-31`):
> #2029 S6 replaced orjson by Trail of Bits' fork meteorjson (`meteorjson[orjson]` with `[tool.uv] exclude-dependencies = ["orjson"]`, contract `prompts/bf-1037-s6-orjson-meteorjson.md`), because orjson 3.11.8 had no patched release for Dependabot alerts 560 (critical), 561 (high) and 562 (medium) and chromadb imports orjson at module level. Trail of Bits maintains meteorjson only until 2027-05-31. Before that date, check in order: (1) an upstream orjson release that carries the fork's security changes; (2) a chromadb release that no longer imports orjson; (3) another maintained fork. Then remove the meteorjson dependency and the `[tool.uv]` exclusion, or replace them, re-lock, and rewrite `tests/test_bf1037_s6_meteorjson.py` to the new state. Start by 2027-04-30. Refs #2029.

**Runbook for the Captain after the merge** (an action, not a decision): stop the vessel; `uv pip list --python d:/ProbOS/.venv/Scripts/python.exe` and note which extras the venv holds (discord-py: `--extra discord`; slack-sdk: `slack`; github-copilot-sdk: `copilot`; playwright: `browser`; zeroconf: `discovery`; xlsxwriter: `crew-tools`; pytest: `--group dev`); from `d:/ProbOS` on main, `uv sync --locked` with exactly those flags (plain sync, never `--inexact`: an inexact sync would keep the old orjson); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1037_s6_meteorjson.py -q -n 0` gives `7 passed` with the discord extra; restart the vessel.

`PROGRESS.md` (Q-K1), `DECISIONS.md` (Q-K2), the ledger pair. No roadmap row.

## 13. Acceptance criteria

- [ ] P0, V0 (alerts 560, 561, 562 on `uv.lock`), V1 recorded; uv 0.10.9; locked meteorjson 3.13.x and meteorjson-orjson 0.1.x.
- [ ] C1: `uv lock --check` exit 0; `lock_probe.py` prints `lock: ok`; the six C1 paths only.
- [ ] W1, W2, W4, W5, W7, W8 and F1 meet section 4; M1 to M6 killed as section 6 states.
- [ ] The evidence comment is on #2029 before C2; the ledger trio green; no Critical or High review finding left standing.
- [ ] One canonical receipt for the batch head; the PR's CI (shards, `discord-adapter-tests`, `ui-tests`) and `ML path` runs green.
- [ ] **After the merge:** for each of 560, 561 and 562, `gh api repos/seangalliher/ProbOS/dependabot/alerts/<number> --jq '.state'` reads neither `open` nor `dismissed` (record the three states; any orjson alert still `open` 24 hours after the merge: report on #2029 and re-consult the Architect; dismiss nothing); the follow-up issue is filed and linked on #2029; the Captain's re-sync and restart are noted on #2029 as the post-merge step.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of the ledger's status words.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** No production code; the dependency is declared where its consumer lives (core); tests are order-independent (each reads files or uses its own `tmp_path` and subprocess); boundaries: absent meteorjson (skip), extra missing (M5), second copy (M6), range edges in T1; private names `_to_json`/`_from_json` are read in a test of a third-party library because the decision names them.

**Counts for the build script:** 11 `Q-` headings (Q-1 to Q-9, Q-K1, Q-K2): 10 SEARCH/REPLACE blocks (Q-1 to Q-8, Q-K1, Q-K2) and 1 new file (Q-9). `uv.lock` comes from `uv lock` (row C1), not a Q block. Staged paths: C1 6, C2 4. Tests: 7 new functions, 7 collected cases; rewritten: 1 module docstring (Q-5), 1 constant (Q-6), 1 test name (Q-7); the collected count of `test_bf1008_c2_ci_workflows.py` is unchanged. Mutants: 6, 6 expected killed.

## 14. Verified Against Codebase (2026-12-22; read on `G:\tmp\main-read-b041719fe` unless a path says otherwise)

```
Read pyproject.toml (whole, 206 lines)       -> 9 requires-python ">=3.12"; 24-95 dependencies, 41 "chromadb>=1.0"; 103-159 extras
                                                (dev, discord 111-114, slack, copilot, browser, discovery, crew-tools); 161-168
                                                [dependency-groups]; 177-178 entry points; 180-181 [tool.setuptools.packages.find];
                                                183-205 [tool.pytest.ini_options]
Grep orjson uv.lock                           -> 561 { name = "orjson" }; 2615 name = "orjson"; 2618 sdist orjson-3.11.8; 2620-2664 wheels
Read uv.lock:542-575, 2610-2668               -> chromadb 1.5.8 dependencies incl. 561; orjson 3.11.8 entry 2614-2665, blank 2666, overrides 2667
Grep '^(version|revision|requires-python)' uv.lock -> 1 version = 1; 2 revision = 3; 3 requires-python = ">=3.12"; 4-11 resolution-markers
Read uv.lock:2874-3038                        -> probos entry: dependencies 2878-2915, optional 2917-2955, requires-dist 2967-3028
Read uv.lock:574                              -> { name = "uvicorn", extra = ["standard"] } (the dependency-with-extra form T3 expects)
Grep D:\ProbOS\.venv\...\discord\utils.py     -> 80 import orjson; 82 HAS_ORJSON = False; 84 HAS_ORJSON = True; 660 if HAS_ORJSON:;
                                                663 orjson.dumps(obj).decode('utf-8'); 665 _from_json = orjson.loads; 669-672 json fallback
Grep D:\ProbOS\.venv\...\chromadb\api\base_http_client.py -> 4 import orjson as json
Read .github/workflows/ci.yml:1-135, 176-269  -> 13-14 UV_LOCKED; 61 uv 0.10.9; 68 shard install; 89 shard run; 187-191 comment;
                                                192 discord-adapter-tests; 209 uv 0.10.9; 212 install; 217-225 file list; 227-228 junit check;
                                                252 uv 0.10.9; 255 ui-tests install
Grep workflows 'uv sync|pip install|version:' -> ci.yml 68, 212, 255; ml-path.yml 54, 62; docs.yml 28; cowork-image.yml none
Read .github/dependabot.yml (whole)           -> uv entry 14-29, one ignore rule (chromadb <=1.5.9)
Read tests/test_bf1008_c2_ci_workflows.py:1-60, 300-339 -> 14-15 F10 text; 34 UV_PIN; 44-50 DISCORD_FILES; 314 test name; 322-323
Read tests/test_bf1008_dependabot_config.py:140-230 -> 167-176 locked_version (tomllib); 192-200 project_requirements
Read tests/test_bf1008_c3_pinned_installs.py:34-63, 248-277 -> register model tests by heading
Read tests/test_ad1219_advertised_libraries_are_installed.py:36-65 -> 42 name regex; 63 core dependencies
Grep tests/test_ad705a_offline_stt_config.py THIRD_PARTY -> 47-63 whisper.cpp / OpenAI Whisper first-occurrence checks
Read THIRD_PARTY_LICENSES.md:1-126           -> 51-60 rules for a new component; 62-87 policy; 70 weak copyleft row; 110-117 markdown-it-py
Grep src/probos 'PersistentClient\('          -> _episodic_probe.py:70, episodic.py:1735, procedure_store.py:438, evolution_store.py:122, semantic.py:183
Grep src/probos/knowledge/embeddings.py       -> 120 class LocalHashEmbeddingFunction; 131 __init__(dim=...); 147 name; 150 get_config
Read tests/test_bf657_local_embedding_fallback.py:1-30 -> embedding_function=None makes Chroma substitute its downloaded default EF
Read scripts/gen_ad_ledger.py:120-147         -> status patterns 132-138 (five classes: retired, superseded, deferred, shipped, allocated-open)
Read scripts/select_tests.py:258-273          -> 268-269 pyproject.toml, uv.lock in BLAST_RADIUS_PATTERNS
Read scripts/wave-*-precheck.ps1:248-262      -> timeout regex on pyproject
Read DECISIONS.md:1-22; PROGRESS.md:1-4       -> Q-K1, Q-K2 SEARCH text
Read prompts/bf-1037-s4-filelock.md (whole)   -> model; 170-174 ledger trio; 189 gate in $S\venv; 202 post-merge alert state
Read ...\audit\apply_q_blocks.py:1-100        -> heading, fence, CRLF, ASCII and stem rules
gh issue view 2029                            -> OPEN; body has S1 to S4 text, no S6 paragraph
```

External, read 2026-12-22 (WebFetch, WebSearch):
```
pypi.org/pypi/meteorjson/json                 -> version 3.13.0 (only release, 2026-12-09); license_expression MPL-2.0 AND (Apache-2.0 OR MIT);
                                                license files LICENSE-APACHE, LICENSE-MIT, LICENSE-MPL-2.0; requires_python >=3.10;
                                                requires_dist meteorjson-orjson~=0.1.0; extra == "orjson"; 64 wheels + sdist; cp312-cp312-win_amd64
                                                sha256 afa7a165...e877 size 122920; cp312 manylinux2014_x86_64 present; cp313, cp314, cp315 win_amd64 present;
                                                README: exclude-dependencies snippet, maintenance window to May 31st 2027
pypi.org/pypi/meteorjson-orjson/json          -> 0.1.0 (2026-12-09); MPL-2.0; requires_dist meteorjson<4,>=3.12; wheel py3-none-any 3712 bytes
github.com/trailofbits/meteorjson (README, tree) -> orjson-compat/, SECURITY.md, CHANGELOG.md, three licence files; "orjson 3.13.0 API stability guarantee"
orjson-compat/startup/meteorjson_orjson_startup.pth -> import _meteorjson_orjson; _meteorjson_orjson.install()
orjson-compat/_meteorjson_orjson/__init__.py  -> _OrjsonFinder answers only "orjson"; install() inserts at sys.meta_path[0] once
orjson-compat/_meteorjson_orjson/orjson/__init__.py -> SPDX MPL-2.0; sys.modules[__name__] = meteorjson
CHANGELOG.md 3.13.0                           -> first release; opt-in orjson import compatibility through meteorjson[orjson]
SECURITY.md                                   -> boundary: untrusted data vs the Python process; attacker controls loads input and dumps values
docs.astral.sh/uv/reference/settings          -> exclude-dependencies: list[str | dict]; omitted from the dependency list; read only from the root pyproject
github.com/astral-sh/uv/pull/16528, changelogs/0.9.x.md -> "Enable first-class dependency exclusions", released in 0.9.8 (2025-11-07)
docs.rs, uv lockfile source lock/mod.rs (0.0.54) -> manifest_table.insert("excludes", ...); satisfies() compares excludes
```

Revision of 2026-12-22 (Builder's rows as reported by the orchestrator; Read and Grep on the standing venv; WebFetch):
```
Builder V0 (gh api, state=open, package=orjson) -> 560 uv.lock GHSA-x24x-6cph-g679 critical >= 3.10.6, <= 3.13.0
                                                561 uv.lock GHSA-8w9h-qcf8-jg86 high >= 2.0.10, <= 3.13.0
                                                562 uv.lock GHSA-xx49-6mph-j9xm medium >= 3.5.0, <= 3.13.0
Builder C1                                    -> 200 packages; Added meteorjson v3.13.0; Added meteorjson-orjson v0.1.0;
                                                Removed orjson v3.11.8; numstat 74 54 uv.lock; lock_probe lock: ok
Builder W1                                    -> startup file: the .pth and meteorjson_orjson_startup.start (_meteorjson_orjson:install)
Builder F1                                    -> 1 failed, 320 passed; T6 InvalidArgumentError: name ... 3-512 characters ... Got: s6
Builder probe_t6_name.py (name bf1037_s6)     -> base_http_client.json is meteorjson: True; round trip; query ids [['a']]
Grep chromadb\config.py                       -> 159 is_persistent False; 227 anonymized_telemetry True
Read chromadb\telemetry\product\posthog.py    -> 8-11 Posthog.capture is `pass`: no network with telemetry on
Grep chromadb\api\client.py                   -> 239 get_collection; 267 validate_embedding_function_conflict_on_get; 319, 355, 372
Read chromadb\api\collection_configuration.py:781-798 -> raises only when the persisted EF name differs from the new one's name()
Read src/probos/knowledge/embeddings.py:119-155 -> @register_embedding_function; __call__(input); name() static; get_config {"dim"};
                                                build_from_config: the same class both times, so no conflict on get
Read D:\ProbOS\.venv\pyvenv.cfg                 -> home ...\uv\python\cpython-3.12-windows-x86_64-none; 3.12.13
Grep that home's Lib\site.py                   -> 245 names filtered by name.endswith(".pth"); no ".start" handling
github.com/trailofbits/meteorjson/tree/main/orjson-compat/startup -> orjson-stubs/, meteorjson_orjson_startup.pth, meteorjson_orjson_startup.start
peps.python.org/pep-0829                       -> Final, 3.15; pkg.mod:callable; a matching .start disables the .pth import lines;
                                                .pth path lines before entry points; -S disables both
```

Revision 2 of 2026-12-22 (review round 1; Read and Grep on `G:\probos-scratch\bf-1037-s6\venv\Lib\site-packages\chromadb\` (1.5.8), this worktree and the candidate `G:\tmp\bld-bf1037s6b`):
```
Read chromadb\api\shared_system_client.py:15-133 -> 15-16 _identifier_to_system, _identifier_to_refcount (ClassVar); 24-26 __init__
                                                increments the refcount; 62-63 persistent identifier = persist_directory;
                                                114-124 _release_system: decrement, at <= 0 pop the System and system.stop()
Read chromadb\api\client.py:70-115, 585-637    -> 104 AdminClient.from_system (a second reference); 108-115 a failing __init__ releases
                                                its own references; 590-624 close(): idempotent, releases admin and own;
                                                626-637 __enter__/__exit__ (exit calls close())
Grep chromadb\__init__.py                      -> 3 Client as ClientCreator; 197-226 PersistentClient returns ClientCreator(...)
Grep src/probos '.close()' on chromadb clients -> episodic.py:1831, semantic.py:254 (try: client.close()), evolution_store.py:195, 210,
                                                procedure_store.py:407, 517
Read G:\tmp\bld-bf1037s6b\tests\test_bf1037_s6_meteorjson.py:127-152 -> v1 T6: two inline PersistentClient objects, never released
Read tests/conftest.py:250-264; Grep tests/fixtures/model_download_guard.py -> session autouse fixture imports the guard, whose :26
                                                imports chromadb (M5's ERROR at setup)
Grep DECISIONS.md 'Civilization \(Phases 31-36\)' -> 11 only
Read ...\audit\apply_q_blocks.py:6-7, 53-55, 61-76, 116-127 -> SEARCH is the fence body including its terminating newline (53
                                                captures without it, 55 appends "\n"; Q-K2: the tail line, then the
                                                blank line of the fence); str.count == 1;
                                                cur.replace(search, replace, 1); prose stems fail, code-line stems warn
Grep '[^\x00-\x7F]' this contract              -> 0 lines
```

**Not verified:**
- That `system.stop()` lets Windows remove the Rust bindings' files with no further step: the orchestrator's resource-lifetime check (section 6, T6 row) decides it.
- chromadb's collection-name rule itself: it lives in the Rust bindings, not read; the rule is taken from the F1 error text, and `bf1037_s6` from the Builder's probe. Ids, `int` and `str` metadata, `include=["documents", "metadatas"]` and the second `PersistentClient` on the same path were not re-read in chromadb's source; the Builder's probe ran them.
- The `.start` file's content in the repository (the tree page lists it; the content is the Builder's W1 output) and the content of `orjson-stubs/`.
- That uv 0.10.9 writes `excludes` in `[manifest]` exactly as the docs.rs source shows (which uv release that crate version ships with was not read), and that the chromadb line is dropped. `lock_probe.py` and T3 check both.
- The names meteorjson exports (its own `__init__` was not read). Row W5 checks every name site-packages uses.
- GitHub's state for an alert whose package left the lock (D4). The acceptance checks "not `open`, not `dismissed`".
- #2029 comment 7936000786 (I read the three consult answers). The live alert list comes from the Builder's V0, not from a call of mine.
- That `G:\tmp\main-read-b041719fe` equals main `71d1065c` for the files read (git was not available to this call); row P0 re-checks the anchors.
- The licence files' text (the licence comes from PyPI's expression, the licence file list and the README sentence).
- Which extras the standing venv holds besides discord; the scratch venv's disk size.
- Whether Dependabot's uv updater honours `exclude-dependencies` (a grouped PR could propose orjson again; such a PR is queue input only).

## 15. Absence Verified (2026-12-22, Grep tool on `G:\tmp\main-read-b041719fe`)

```
CLAIM: no ProbOS module, workflow, script, test, prompt or tracker names orjson or meteorjson
RUN:   Grep 'orjson|meteorjson' over the checkout, count mode (.gitignore honoured: .venv not searched)
FOUND: uv.lock 48; src/probos/cognitive/agent_designer.py 1 (:234, prompt text)
HOLDS: yes

CLAIM: pyproject.toml has no [tool.uv] table and names neither orjson nor meteorjson
RUN:   Read pyproject.toml whole (206 lines); the count above
FOUND: tables build-system, project, project.urls, project.optional-dependencies, dependency-groups, project.scripts,
       project.entry-points."probos.extensions", tool.setuptools.packages.find, tool.pytest.ini_options
HOLDS: yes

CLAIM: uv.lock has no [manifest] table
RUN:   Grep '^\[manifest\]|^\[\[manifest|excludes|overrides|constraints' uv.lock
FOUND: 562, 2668, 2671, 2673 (the package named overrides) only
HOLDS: yes

CLAIM: orjson appears in uv.lock only as chromadb's dependency and its own entry (discord-py does not list it)
RUN:   Grep orjson uv.lock
FOUND: 561 (chromadb, entry 542-575), 2615-2664 (the orjson entry); discord-py entry starts at 959, no hit near it
HOLDS: yes

CLAIM: only test_bf1008_c2_ci_workflows.py and ci.yml pin or describe the discord job's file list (plus DECISIONS history)
RUN:   Grep 'runs_the_five_adapter_files|five adapter|DISCORD_FILES', prompts/ excluded
FOUND: ci.yml:189; DECISIONS.md:1306; tests/test_bf1008_c2_ci_workflows.py:14, 44, 314, 322, 323
HOLDS: yes

CLAIM: nothing in the repository starts Python without site in a way that imports orjson
RUN:   Grep '"-S"|'-S'|"-IS"|"-sS"|no_site' over *.py
FOUND: tests/test_ad1391_map_capture.py:2502 (imports select_tests' audit module), tests/test_ad1328_s2a_run_command_tool.py:360 (curl -sS)
HOLDS: yes

CLAIM: cowork-image.yml does not install from uv.lock
RUN:   Grep 'uv sync|uv lock|pip install|version: |setup-uv|...' over .github/workflows
FOUND: hits in ci.yml, docs.yml, ml-path.yml only
HOLDS: yes
```

## 16. Prior Art and Blind Spots

A dependency replacement inside a ruled decision, not a design AD: the external review was PyPI, the meteorjson repository and uv's documentation (section 14). `docs/research/reference-projects.md` was not examined: ProbOS-specific plumbing, no design question.

- **A startup file runs code in every interpreter of the venv** (the vessel, the gate, subprocess tools, the code-execution sandbox if it uses this venv). Adopted knowingly: the code is one import plus a finder that answers one name, hash-pinned by the lock; review property 4 checks it.
- **Python 3.15 and `.pth` files:** the shim also ships a `.start` file (PEP 829); inert on 3.12, the entry point from 3.15 (D3). Considered, no action beyond the checks in W1 and review property 4.
- **An inexact sync keeps the old orjson** (P2's dead copy). The Captain's runbook says plain `uv sync`; T5 catches a leftover.
- **Dependabot's own uv** may not honour the exclusion; its pull requests are queue input only (`.github/dependabot.yml:5-6`).
- **meteorjson ends 2027-05-31:** the follow-up issue (section 12). Considered, deferred to it.
