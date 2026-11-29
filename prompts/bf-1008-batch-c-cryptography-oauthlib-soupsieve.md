# BF-1008 batch C (#1881): cryptography 48.0.0 -> 50.0.2 (msal 1.36.0 -> 1.39.0 with it), oauthlib 3.3.1 -> 4.0.1 and soupsieve 2.9.1 -> 4.0, three majors in three lock slices

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Revised by:** the orchestrator, 2026-11-29. The five section 3 hashes are filled from a rehearsal on batch B's merged lock (re-run on main `55c83847`: identical). After review round 1 the soupsieve compatibility text of P-T1 and P-T2 is corrected against measurements through the real sandbox and the 4.0 release notes (`:has()`, `iframe`, `:checked`, `:disabled`), and the `oauthlib_client` smoke row's input is corrected (section 7).
**Status:** ready to build once section 3's five placeholders are filled by the orchestrator's rehearsal. **Owning issue:** #1881 (BF-1008), which stays open for batches D to H. No commit or PR closes it.
**Base:** main once batch B merges. Its `pyproject.toml` LF sha256 is `958393eefbe8f5509669f4ec8b0003ee27f0dd49a92d76d3b5cdcc93caaddc5b` and its `uv.lock` `e40af4aa48ac35fc951352b1e30079ff302410a14590b69f81552cc58275179f`. The orchestrator re-anchors P-T1 and P-T2 at the real base. **Number:** BF-1008. No AD.
**Estimated tests:** 0 new, 0 changed, 0 removed. Validation is the lock oracle, one scratch smoke (section 7), 17 named focused test files and the canonical gate.
**Line endings:** `pyproject.toml`, `THIRD_PARTY_LICENSES.md`, `PROGRESS.md`, `DECISIONS.md` and the ledger pair are `i/lf w/crlf`; `uv.lock` is `i/lf w/lf`. Lock hashes are LF sha256. All new text is ASCII, except P-T2's SEARCH, which carries the em dash of `## Era V — Civilization`.
**Scope:** three slices (S5, S6, S7), five commits, one review round, one canonical gate run by the main session under a scratch interpreter.

## 1. Problem

| Item | Evidence | Defect |
|---|---|---|
| 4 cryptography alerts (3 high, 1 medium) | alerts.tsv (orchestrator's count); ranges `>=45.0.0,<49.0.0`, `>=42.0.0,<49.0.0`, `>=44.0.0,<50.0.0`, `>=0.5.0,<48.0.1` | `uv.lock:699-700` pins `48.0.0`; `pyproject.toml:60` `"cryptography>=42",` |
| 4 oauthlib alerts (2 high, 2 medium) | ranges include `<4.0.1` and `>=0.6.1,<=3.3.1` | `uv.lock:2336-2337` pins `3.3.1` |
| 4 soupsieve alerts (2 high, 2 medium) | ranges include `<4.0.0` | `uv.lock:4047-4048` pins `2.9.1` |

## 2. Solution

- **Targets.** cryptography 50.0.2 (DECISIONS D2 explains why not 50.0.0), oauthlib 4.0.1, soupsieve 4.0. Each is outside every alert range of its package.
- **Floor.** `pyproject.toml:60` becomes `"cryptography>=50.0.2",` (P-S5-1). `THIRD_PARTY_LICENSES.md:105,107` follows (P-S5-2). oauthlib and soupsieve are not declared dependencies, so they get no floor. msal keeps `>=1.0`.
- **Coupled move.** msal 1.36.0 requires `cryptography<49,>=2.5` and msal 1.39.0 `cryptography<51,>=2.5` (PyPI JSON), so S5 moves msal. msal has no alert.
- **Lock.** Three `uv lock --upgrade-package` slices with uv 0.10.9, each starting from the previous slice's lock. Never edit `uv.lock` by hand, and never take #1885's lock.
- **Compatibility, as far as checked.** The DECISIONS entry (D4) lists the removed APIs and changed behaviours. None of them names a call that `src/` makes. The soupsieve selector changes reach agent code in `run_python`, not `src/`.

Heavier designs rejected:
- One combined slice: a failing major would hold back the other two.
- Floors for oauthlib and soupsieve: that would declare transitive packages, which batch A did not do.
- A committed smoke or version-pin test: it would only restate the lock.

## 3. The lock oracle (uv 0.10.9; LF sha256)

| Input | Value |
|---|---|
| uv | `uv 0.10.9 (f675560f3 2026-03-06)` |
| `pyproject.toml` before P-S5-1 | `958393eefbe8f5509669f4ec8b0003ee27f0dd49a92d76d3b5cdcc93caaddc5b` |
| `pyproject.toml` after P-S5-1 | `b5df2df7b059be364c85d8fce3356bbc3a7fad20d49b649213b6c3bd4f7d130b` |
| `uv.lock` before S5 (batch B's result) | `e40af4aa48ac35fc951352b1e30079ff302410a14590b69f81552cc58275179f` |
| `uv.lock` after S5 | `d1778ec9d265b5ac3c73268653f5abac5c6dcbd8e65d3f69b55af0d4a7284d33` |
| S5's command without P-S5-1 (means the floor is missing) | `50ba95f71781bad1031a5685d394bde6f785cd0143cdb5d65bedc1eb1ab627fe` |
| `uv.lock` after S6 | `68d1befc8c23791cfca3a33bf420759bf95a26eebe0926a68049615141de19ec` |
| `uv.lock` after S7 | `fea01a7edec39b6f9daf52dadcd19df989ad7a8c76ff36d8ec97f935e4f5eddb` |

**The orchestrator fills the five placeholders from its own rehearsal** on the merged base before the Builder starts. The Builder hard-stops if any `<...>` remains. The rehearsal's earlier hashes (cryptography 50.0.0, no floor) are not this contract's oracle.

| Slice | Package | From | To |
|---|---|---|---|
| S5 | cryptography | 48.0.0 | 50.0.2 (MAJOR, expected) |
| S5 | msal | 1.36.0 | 1.39.0 (coupled) |
| S6 | oauthlib | 3.3.1 | 4.0.1 (MAJOR, expected) |
| S7 | soupsieve | 2.9.1 | 4.0 (MAJOR, expected; uv prints `v4.0`) |

- Nothing is added or removed: 198 names before and after each slice, and the top-level lock keys are equal.
- Outside the moved package blocks, the only changed line is S5's root `requires-dist` entry: `{ name = "cryptography", specifier = ">=42" }` becomes `">=50.0.2"`.
- **Yank check (standing, from batch A section 3).** The orchestrator runs `bf1008_yankcheck.py cryptography==50.0.2 msal==1.39.0 oauthlib==4.0.1 soupsieve==4.0` when it derives the oracle and again before the gate. The result must be `checked 4; yanked or unknown 0`. On 2026-11-28 the PyPI JSON for cryptography 50.0.2 showed `yanked false`, 59 files, `requires_python !=3.9.0,!=3.9.1,>=3.9`, including `cp311-abi3-win_amd64` and `cp311-abi3-manylinux_2_28_x86_64`. msal 1.39.0 showed `yanked false`.

## 4. Operation order and commits

Every commit body ends with the line `Refs #1881.` Stage explicit paths only; never `git add -A`.

1. **The orchestrator commits this contract.**
   - Subject: `Build prompt for Dependabot security updates batch C (cryptography 50, oauthlib 4, soupsieve 4)`.
   - Path: `prompts/bf-1008-batch-c-cryptography-oauthlib-soupsieve.md`.
2. **The Builder builds, in this order:**
   - preconditions (section 6.2);
   - P-S5-1 and P-S5-2;
   - LOCK-S5, LOCK-S6 and LOCK-S7, saving a copy of each slice's lock;
   - the section 7 Builder checks;
   - P-T1 and P-T2;
   - the ledger: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`, then the same command with `--check`.

   It then stages seven paths: `pyproject.toml`, `uv.lock` (S7's), `THIRD_PARTY_LICENSES.md`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`. It records `git write-tree` as `T_review` and stops without committing.
3. **The orchestrator runs one Diff Reviewer round** on `git diff --cached` (section 9). After any repair, it re-stages and records a new `T_review`.
4. **Commits, by the orchestrator.** Each uses `git commit -m ... -- <paths>`, which commits only the named paths and leaves the rest staged. After each commit, run `git show --stat HEAD` and stop on an unexpected file or on more than 200 deletions.
   - **S5:**
     1. `Copy-Item $env:TEMP\bf1008\after-S5.uv.lock uv.lock`.
     2. Check that the hash equals `d1778ec9d265b5ac3c73268653f5abac5c6dcbd8e65d3f69b55af0d4a7284d33`.
     3. Commit with subject `Lock: cryptography moves to 50.0.2 with msal 1.39.0, and the core dependency floor rises to match`. Paths: `pyproject.toml THIRD_PARTY_LICENSES.md uv.lock`.
   - **S6:**
     1. `Copy-Item $env:TEMP\bf1008\after-S6.uv.lock uv.lock`.
     2. Check that the hash equals `68d1befc8c23791cfca3a33bf420759bf95a26eebe0926a68049615141de19ec`.
     3. Commit with subject `Lock: oauthlib moves to 4.0.1`. Path: `uv.lock`.
   - **S7:**
     1. `Copy-Item $env:TEMP\bf1008\after-S7.uv.lock uv.lock`.
     2. Check that the hash equals `fea01a7edec39b6f9daf52dadcd19df989ad7a8c76ff36d8ec97f935e4f5eddb`.
     3. Commit with subject `Lock: soupsieve moves to 4.0`. Path: `uv.lock`.
   - **Trackers:** subject `Trackers: Dependabot security updates batch C`. Paths: `PROGRESS.md DECISIONS.md docs/development/ad-ledger-snapshot.json docs/development/open-ads-report.md`.
   - **Then:** `git rev-parse HEAD^{tree}` must equal `T_review`, and `git status --porcelain` must list none of the seven paths. Anything else is a hard stop.
5. **The main session gates** (section 8).
6. **The PR** (section 10).

After a merge of the base, regenerate the ledger; never resolve it by hand.

**Banned in BF-1008 text** (trackers, subjects, PR):
- the substrings fix, clos and resolv (so also "prefix", "suffix", "disclose", "resolver");
- in any letter case, the ledger status words RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED and LANDED (`scripts/gen_ad_ledger.py:126-131`).

The ledger takes the first status word by position (`:180-184`). The PROGRESS headline's only status word is therefore the "open" in "#1881 stays open"; "OpenSSL" does not match `\bOPEN\b`.

## 5. Builder: may and may not

- **May:**
  - apply P-S5-1, P-S5-2, P-T1 and P-T2;
  - run the three LOCK commands, the batch A scratch scripts (kept outside the repo), the hash command and `uv lock --check`;
  - run the section 7 Builder checks under `d:/ProbOS/.venv`;
  - run the ledger generator, `git diff --check`, `git diff --stat` and `git write-tree`.
- **May not:**
  - run `uv sync`, `uv run`, `uv add`, `uv remove`, `uv pip`, `pip`, or `uv lock` without a pin;
  - install anything;
  - edit `pyproject.toml` beyond P-S5-1 (the Pillow floor and the aiohttp cap and its comment stay);
  - edit `uv.lock` by hand, `src/`, `tests/`, `.github/`, `docker/`, `ui/` or `desktop/`;
  - take anything from #1885 or comment on it;
  - run the smoke, the focused runtime tests or the gate;
  - commit or push;
  - add an AD or BF number.
- **Hard stop (report to the Architect):**
  - a SEARCH that does not match after normalising;
  - a placeholder left in section 3;
  - `uv --version` other than `uv 0.10.9 (f675560f3 2026-03-06)`, or any `UV_*` variable set other than `UV_CACHE_DIR`;
  - a precondition hash other than section 3's, or `uv lock --check` failing on the base lock;
  - `uv lock` printing any line other than `Using CPython ...`, `Resolved 199 packages in <t>` and that slice's `Updated` lines (section 6.2). A `warning:` line is a stop even when everything else passes;
  - a diff-script output other than section 6.2's;
  - a result hash other than the oracle's (`50ba95f71781bad1031a5685d394bde6f785cd0143cdb5d65bedc1eb1ab627fe` means P-S5-1 is missing);
  - a Builder check red;
  - `gen_ad_ledger.py --check` failing.

## 6. Implementation

### Section 1: the floor

**P-S5-1** (`pyproject.toml`; unique: the only `cryptography` requirement in the file)

SEARCH:
```
    "python-pptx>=1.0",
    "cryptography>=42",
    "facenet-pytorch>=2.5",  # AD-742b: face-embedding identity (MIT)
```
REPLACE:
```
    "python-pptx>=1.0",
    "cryptography>=50.0.2",  # 50.0.2 is the security floor (#1881)
    "facenet-pytorch>=2.5",  # AD-742b: face-embedding identity (MIT)
```

**P-S5-2** (`THIRD_PARTY_LICENSES.md`)

SEARCH:
```
- License: Apache-2.0 OR BSD-3-Clause (dual-licensed; verified via `pip show cryptography` License-Expression field)
- Version pinned: `cryptography>=42` (installed: 48.0.0)
- Used by: `src/probos/tools/browser/credentials.py` (`cryptography.fernet.Fernet` for symmetric authenticated encryption of stored credentials)
- Installed via `pyproject.toml` `[project.dependencies]`: `cryptography>=42`.
```
REPLACE:
```
- License: Apache-2.0 OR BSD-3-Clause (dual-licensed; verified via `pip show cryptography` License-Expression field)
- Version pinned: `cryptography>=50.0.2` (locked: 50.0.2; the security floor, #1881)
- Used by: `src/probos/tools/browser/credentials.py` (`cryptography.fernet.Fernet` for symmetric authenticated encryption of stored credentials)
- Installed via `pyproject.toml` `[project.dependencies]`: `cryptography>=50.0.2`.
```

The License line stays as it is only if section 8 step 2 reads `Apache-2.0 OR BSD-3-Clause` for 50.0.2; anything else is a hard stop for the Architect.

### Section 2: the LOCK slices

**6.2 Tools and preconditions.**
- **Scripts:** copy `bf1008_lockdiff.py` verbatim from `prompts/bf-1008-batch-a-dependabot-and-locks.md` (section 5, the 6.3 block) into `%TEMP%\bf1008\`, and run it with `-I`. Use batch A's hash command under `d:/ProbOS/.venv/Scripts/python.exe -I`.
- **Preconditions, before P-S5-1:**
  - `uv --version` prints as section 5 requires; record `(Get-Command uv).Source`;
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

| Slice | `<pin>` | `uv lock` must print (besides `Using CPython` and `Resolved 199 packages`) | Diff script must print exactly | Hash |
|---|---|---|---|---|
| LOCK-S5 (after P-S5-1) | `cryptography==50.0.2` | `Updated cryptography v48.0.0 -> v50.0.2`, `Updated msal v1.36.0 -> v1.39.0` | `changed  cryptography 48.0.0 -> 50.0.2  MAJOR` / `changed  msal 1.36.0 -> 1.39.0` / `names: 198 -> 198; MAJOR moves 1; top-level keys equal: True` | `d1778ec9d265b5ac3c73268653f5abac5c6dcbd8e65d3f69b55af0d4a7284d33` |
| LOCK-S6 | `oauthlib==4.0.1` | `Updated oauthlib v3.3.1 -> v4.0.1` | `changed  oauthlib 3.3.1 -> 4.0.1  MAJOR` / `names: 198 -> 198; MAJOR moves 1; top-level keys equal: True` | `68d1befc8c23791cfca3a33bf420759bf95a26eebe0926a68049615141de19ec` |
| LOCK-S7 | `soupsieve==4.0` | `Updated soupsieve v2.9.1 -> v4.0` | `changed  soupsieve 2.9.1 -> 4.0  MAJOR` / `names: 198 -> 198; MAJOR moves 1; top-level keys equal: True` | `fea01a7edec39b6f9daf52dadcd19df989ad7a8c76ff36d8ec97f935e4f5eddb` |

- For each slice, `git diff -U0` between the before and after copies must show hunks only inside the moved packages' blocks. S5 may also change the root `requires-dist` line `{ name = "cryptography", specifier = ">=50.0.2" },`.
- Paste each slice's `uv lock` output, diff-script output, hunk headers and hashes into the build report verbatim.

### Section 3: trackers

**P-T1** (`PROGRESS.md`). Insert above the newest entry at build time; on the expected base that is batch B. If main has moved, use the newest entry's first line as the SEARCH's third line and repeat it in REPLACE. Replace `<build-date>` with the UTC build date (`YYYY-MM-DD`), and each `d1778ec9...4d33`, `68d1befc...19ec`, `fea01a7e...eddb` with that hash's first 8 and last 4 hex digits, joined by `...`.

SEARCH:
```
# ProbOS Progress

**BF-1008 batch B (2026-11-28), #1881 -- Pillow moves 12.3.0 -> 13.0.0, a major version on its own, and the core floor rises to `pillow>=13.0.0`; #1881 stays open for batches C to H.**
```
REPLACE:
```
# ProbOS Progress

**BF-1008 batch C (<build-date>), #1881 -- cryptography 48.0.0 -> 50.0.2 (msal 1.36.0 -> 1.39.0 with it), oauthlib 3.3.1 -> 4.0.1 and soupsieve 2.9.1 -> 4.0: three majors in three lock slices, and the core floor rises to `cryptography>=50.0.2`; #1881 stays open for batches D to H.**
- **S5, lock.** uv 0.10.9, `uv lock --upgrade-package cryptography==50.0.2` after the floor edit. cryptography (the one expected major) and msal moved: msal 1.36.0 requires `cryptography<49`, and 1.39.0 allows `<51`. Lock sha256 (LF) `d1778ec9...4d33`. 50.0.0 is the lowest release outside all four cryptography alert ranges; 50.0.2 has the same API, and its wheels are built on OpenSSL 4.0.3 (DECISIONS D2).
- **S6, lock.** `uv lock --upgrade-package oauthlib==4.0.1`: only oauthlib moved; sha256 `68d1befc...19ec`. 4.0.1 is the lowest release outside all four oauthlib alert ranges.
- **S7, lock.** `uv lock --upgrade-package soupsieve==4.0`: only soupsieve moved; sha256 `fea01a7e...eddb`. 4.0 is the lowest release outside all four soupsieve alert ranges. PyPI marks none of the four targets yanked.
- **Compatibility, as far as checked.** `src/` uses Fernet (`tools/browser/credentials.py`), Ed25519 raw keys (`substrate/device_pairing.py`) and msal's `PublicClientApplication` with the device flow and refresh-token calls (`integrations/m365_token_manager.py`, `routers/auth_m365.py`). The release notes name none of these as removed or changed. `src/` imports neither oauthlib nor soupsieve. Changed behaviours that still reach ProbOS: soupsieve 3.0 and 4.0 change CSS selector results, which agent code in `run_python` sees through beautifulsoup4 (a nested `:has()`, or a `:has()` argument that chains a combinator after a selector such as `div:has(p b)`, now raises unless `NOSTRICT` is passed; `template` contents leave the document and `iframe` contents become ordinary children; `:checked`, `:required`, `:disabled` and `:enabled` match different elements, as DECISIONS D4 lists); cryptography 49 publishes no x86_64 macOS or 32-bit Windows wheels. Before the gate, a scratch smoke runs the Fernet, Ed25519, msal, oauthlib and beautifulsoup4 paths under the candidate and under the vessel's interpreter as the control; results are in the PR.
- **Expected effect.** The 12 alerts (0 critical, 7 high, 5 medium, 0 low) should clear once main's lock changes; the orchestrator counts them after the merge. The gate runs under a scratch interpreter (CPython 3.12) synced `--locked` from this lock. The `run_python` sandbox uses the vessel's interpreter, so agents see the new versions after the Captain re-syncs `.venv`. #1885 still carries aiohttp (batch D) and filelock (E). Contract `prompts/bf-1008-batch-c-cryptography-oauthlib-soupsieve.md`.

**BF-1008 batch B (2026-11-28), #1881 -- Pillow moves 12.3.0 -> 13.0.0, a major version on its own, and the core floor rises to `pillow>=13.0.0`; #1881 stays open for batches C to H.**
```

**P-T2** (`DECISIONS.md`). Insert under the era heading, above the newest entry at build time, with the same rule for the third line.

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch B -- Pillow 13.0.0, a major version alone, with the core floor raised to match (2026-11-28, #1881)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch C -- cryptography 50.0.2, oauthlib 4.0.1 and soupsieve 4.0, three majors in three lock slices (<build-date>, #1881)

- *Scope.* One line of `pyproject.toml`, two lines of `THIRD_PARTY_LICENSES.md`, and `uv.lock` in three slices. Contract `prompts/bf-1008-batch-c-cryptography-oauthlib-soupsieve.md`.
- *D1, the targets.* Each target is outside every alert range of its package: cryptography (4 alerts; a release at or above 50.0.0 clears all four), oauthlib (4; 4.0.1) and soupsieve (4; 4.0). Each is a major version, so each is its own slice, accepted under batch A's D5 with exactly one expected major.
- *D2, cryptography 50.0.2 rather than 50.0.0.* 50.0.1 and 50.0.2 list no API change. Their wheels are built on OpenSSL 4.0.2 and 4.0.3, which address 25 OpenSSL advisories published in August and September 2026, one of them high (CVE-2026-84782). cryptography already publishes advisories for OpenSSL-only wheel rebuilds: GHSA-537c-gmf6-5ccf appeared on 2026-06-09, the date of 48.0.1. 50.0.0's older bundled OpenSSL is the same kind of exposure. This follows batch A's rule of taking the latest patch of the target's minor line when the lowest one is unsuitable.
- *D3, the floor and the coupled msal move.* `cryptography>=50.0.2` replaces `>=42`, for batch B's D2 reason: installs that skip the lock keep an installed version that meets the floor. msal 1.36.0 requires `cryptography<49` and 1.39.0 allows `<51`, so msal moves in S5. msal has no alert, and its floor stays `>=1.0`. oauthlib and soupsieve are not declared dependencies and get no floor.
- *D4, compatibility, as far as checked.*
  - cryptography 49 removes the x86_64 macOS and 32-bit Windows wheels and the `*_KEY_TYPES` aliases, changes ChaCha20's counter handling, and rejects ECDSA or DSA signature parameters that hold NULL. 50 deprecates FFDH, tightens DER, SCT, CRL and OCSP parsing, and changes PKCS7 decryption so it no longer exposes a Bleichenbacher oracle. `src/` uses Fernet and Ed25519 raw-key serialization, which none of these names.
  - msal 1.37 to 1.39 drops Python 3.8, stops validating ID tokens (1.38), hardens region validation and adds URL sanitization. ProbOS calls `PublicClientApplication`, `initiate_device_flow`, `acquire_token_by_device_flow` and `acquire_token_by_refresh_token` with the default authority, and reads no ID token claim. The notes name none of these calls.
  - oauthlib 4.0 removes JSONP from the token revocation endpoint and checks `grant_type` before client authentication; 4.0.1 adds a device-code check to `DeviceCodeGrant`. All of these are provider-side. ProbOS runs no OAuth provider and reaches oauthlib only through requests-oauthlib 2.0.0, under kubernetes 35.0.0, under chromadb.
  - soupsieve 3.0 and 4.0 change selector results. `:has()` follows CSS more strictly: a nested `:has()`, or a `:has()` argument that chains a combinator after a selector (`div:has(p b)`, `div:has(> p > b)`), now raises a selector error unless the `NOSTRICT` flag is passed; a leading combinator (`div:has(> p)`) and a comma list still work. Custom selectors must be defined in order. Since 2.10, `namespaces` and `custom` must be mappings. The contents of a `template` are no longer part of the document, and the contents of an `iframe` are ordinary children instead of a separate document, so `:root` no longer matches inside one. `:checked` matches only the last checked radio of a group and the option a browser would select, so it can match fewer or more elements than before. `:required` no longer matches inputs of types the attribute does not apply to; they match `:optional`. `:disabled` and `:enabled` treat options and option groups inside a disabled `select` as disabled, and now match hidden inputs. The changes to `:has()`, `template`, `iframe`, `:checked`, `:required`, `:disabled` and `:enabled` were measured through beautifulsoup4 on small documents under 2.9.1 and 4.0 (a scratch probe outside the repository); the rest come from the release notes, which list further corrections that were not measured (for example `:dir()`, `:lang()`, `:default`, `:indeterminate`, `:in-range` and `[attr!=value]`). `src/` imports neither soupsieve nor bs4; agent code in `run_python` uses beautifulsoup4 (`tools/code_execution_tool.py:162`) and sees these results.
- *D5, the run_python sandbox.* As batch B's D4, agents see the new versions only after the Captain re-syncs `.venv`.
- *Not claimed.* No alert counts as cleared until GitHub reports it after the merge. The crew-tools extra (pdfminer-six, markdownify, markitdown) is not in the gate; the smoke's rows for it are report-only.
- *Reversal.* Revert the batch's commits. A single slice can be reverted on its own, with the later slices' locks re-derived.

### BF-1008 batch B -- Pillow 13.0.0, a major version alone, with the core floor raised to match (2026-11-28, #1881)
```

## 7. Checks

| Who and when | Command | Discriminates |
|---|---|---|
| Builder, after P-S5-2 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1219_advertised_libraries_are_installed.py tests/test_bf1008_dependabot_config.py tests/test_ad705a_offline_stt_config.py -q -n 0` | pyproject still parses, the advertised packages are still declared, the aiohttp rule is undisturbed, and the reader of `THIRD_PARTY_LICENSES.md` still passes |
| Builder, each slice | section 6.2 | each lock equals the oracle |
| Builder, trackers | `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check` | the ledger pair is current |
| Main session, section 8 step 3 | the smoke below, control first, then candidate | each ProbOS path on the new versions; data written by cryptography 48 still read by 50 |
| Main session, section 8 step 4 | site-packages greps | requests-oauthlib does not call oauthlib 4.0's removed parameters |
| Main session, section 8 step 5 | `<scratch>\Scripts\python.exe -m pytest` + the 17 files + `-q -n 0` | the consumers' own tests |

Focused files (17):
```
tests/test_ad843b_device_pairing.py tests/test_ad706f_credential_vault.py tests/test_ad1144_jcs_jws.py tests/test_bf821_pinned_address.py
tests/test_m365_token_manager.py tests/test_auth_m365.py tests/test_m365_security_baseline.py tests/test_runtime_m365_wiring.py tests/test_m365_connectors.py
tests/test_episodic_chromadb.py tests/test_ad822_episodic_health.py tests/test_ad823_episodic_backup.py tests/test_procedure_store.py tests/test_semantic_knowledge.py
tests/test_ad1219_advertised_libraries_are_installed.py tests/test_bf726_sandbox_description_matches_reality.py tests/test_dependency_resolver.py
```

`bf1008_c_smoke.py`: put it in `%TEMP%\bf1008\`, outside the repository, and run it as `<python> -I -B <path>`.
```
import base64
import importlib
import importlib.metadata as metadata
import io
import json
import os
import sys
import warnings

STATE = os.path.join(os.environ["TEMP"], "bf1008", "c-state.json")
KEY = base64.urlsafe_b64encode(bytes(range(32)))
SEED = bytes(range(32, 64))
REPORT_ONLY = {"bs4_template_contents", "bs4_checked_radio", "bs4_has_nested", "pdfminer_aes256", "markdownify"}
OPTIONAL = {"pdfminer_aes256", "markdownify"}
rows = []


def run(name, body):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            detail, status = body(), "ok"
        except ImportError as error:
            detail, status = f"ImportError: {error}", "SKIP" if name in OPTIONAL else "FAIL"
        except Exception as error:  # every failure is printed, never hidden
            detail, status = f"{type(error).__name__}: {error}", "FAIL"
    msgs = sorted({f"{w.category.__name__}: {w.message}" for w in caught})
    if msgs and status == "ok":
        status = "WARN"
    rows.append((name, status, detail, msgs))


def fernet():
    from cryptography.fernet import Fernet, InvalidToken
    f = Fernet(KEY)  # credentials.py:162 shape: Fernet(urlsafe_b64encode(32 bytes))
    token = f.encrypt(b"secret")
    assert f.decrypt(token) == b"secret"
    bad = token[:20] + (b"B" if token[20:21] == b"A" else b"A") + token[21:]
    try:
        f.decrypt(bad)
    except InvalidToken:
        return "round trip ok; tampered token raises InvalidToken"
    raise AssertionError("tampered token decrypted")


def ed25519():
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    key = Ed25519PrivateKey.from_private_bytes(SEED)  # device_pairing.py:93-117
    raw_priv = key.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())
    raw_pub = key.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
    pub = Ed25519PublicKey.from_public_bytes(raw_pub)
    pub.verify(key.sign(b"challenge"), b"challenge")
    try:
        pub.verify(key.sign(b"challenge"), b"other")
    except InvalidSignature:
        return f"raw {len(raw_priv)}/{len(raw_pub)} bytes; wrong message raises InvalidSignature"
    raise AssertionError("verify accepted a wrong message")


def cross_version():
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.from_private_bytes(SEED)
    if not os.path.exists(STATE):
        state = {"token": Fernet(KEY).encrypt(b"vault").decode("ascii"),
                 "sig": key.sign(b"pair").hex(), "by": metadata.version("cryptography")}
        with open(STATE, "w", encoding="utf-8") as fh:
            json.dump(state, fh)
        return f"wrote {STATE} with cryptography {state['by']}"
    with open(STATE, encoding="utf-8") as fh:
        state = json.load(fh)
    assert Fernet(KEY).decrypt(state["token"].encode("ascii")) == b"vault"
    key.public_key().verify(bytes.fromhex(state["sig"]), b"pair")
    return f"read token and signature written by cryptography {state['by']}"


def encrypted_pdf():
    from pypdf import PdfWriter
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.encrypt(user_password="pw", owner_password="pw", algorithm="AES-256")
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def pypdf_aes256():
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(encrypted_pdf()))
    reader.decrypt("pw")
    provider = getattr(importlib.import_module("pypdf._crypt_providers"), "crypt_provider", "?")
    return f"{len(reader.pages)} page(s); provider {provider}"


def pdfminer_aes256():
    from pdfminer.pdfdocument import PDFDocument
    from pdfminer.pdfparser import PDFParser
    PDFDocument(PDFParser(io.BytesIO(encrypted_pdf())), password="pw")
    return "decrypted"


class _Resp:
    def __init__(self, body):
        self.status_code, self.text, self.headers = 200, json.dumps(body), {}

    def raise_for_status(self):
        return None


class _Http:  # offline stand-in for msal's http_client
    base = "https://login.microsoftonline.com/common/oauth2/v2.0"

    def get(self, url, **kwargs):
        return _Resp({"authorization_endpoint": f"{self.base}/authorize", "token_endpoint": f"{self.base}/token",
                      "device_authorization_endpoint": f"{self.base}/devicecode",
                      "issuer": "https://login.microsoftonline.com/{tenantid}/v2.0"})

    def post(self, url, **kwargs):
        if url.endswith("/devicecode"):
            return _Resp({"device_code": "dc", "user_code": "ABCD", "verification_uri": "https://microsoft.com/devicelogin",
                          "expires_in": 900, "interval": 5, "message": "m"})
        return _Resp({"access_token": "at", "refresh_token": "rt2", "expires_in": 3600, "token_type": "Bearer", "scope": "User.Read"})

    def close(self):
        return None


def msal_paths():
    import msal  # m365_token_manager.py:59-76,141-146 with config.py:3773's authority
    app = msal.PublicClientApplication("00000000-0000-0000-0000-000000000001",
                                       authority="https://login.microsoftonline.com/common", http_client=_Http())
    flow = app.initiate_device_flow(scopes=["User.Read"])
    assert "user_code" in flow, flow
    result = app.acquire_token_by_refresh_token("rt", scopes=["User.Read"])
    assert "access_token" in result, result
    return "device flow gives user_code; refresh gives access_token"


def oauth_client():
    from oauthlib.oauth2 import WebApplicationClient
    from requests_oauthlib import OAuth2Session
    url, state = OAuth2Session("cid", redirect_uri="https://localhost/cb", scope=["read"]).authorization_url("https://auth.example/authorize")
    assert "client_id=cid" in url and state
    body = json.dumps({"access_token": "t", "token_type": "Bearer", "expires_in": "3600", "scope": "read"})
    token = WebApplicationClient("cid").parse_request_body_response(body, scope=["read"])
    return f"authorization_url ok; expires_in {token['expires_in']!r}"


def kubernetes_import():
    import kubernetes.client
    import kubernetes.config
    return metadata.version("kubernetes")


HTML = ('<html><body><div id="main" class="a"><h1>T</h1><p class="x">one</p><p>two</p>'
        '<a href="https://e.org">e</a><a href="/rel">r</a><ul><li>1</li><li>2</li></ul>'
        '<form><input type="radio" name="g" checked><input type="radio" name="g" checked></form></div>'
        '<div id="t"><template><p>hidden</p></template></div><div data-k="v"><span>s</span></div></body></html>')
SELECTORS = {
    "bs4_child": "div.a > p", "bs4_attr_prefix": "a[href^='https']", "bs4_nth": "li:nth-of-type(2)",
    "bs4_descendant_id": "#main p", "bs4_is": ":is(h1, h2)", "bs4_has_child": "div:has(> p.x)",
    "bs4_has": "div:has(span)", "bs4_not_equal": "div[data-k!='v']",
    "bs4_template_contents": "template p", "bs4_checked_radio": "input:checked", "bs4_has_nested": "div:has(:has(p))",
}


def soup(selector):
    from bs4 import BeautifulSoup
    return " ".join(f"{p}={len(BeautifulSoup(HTML, p).select(selector))}" for p in ("html.parser", "lxml"))


def markdownify_row():
    from markdownify import markdownify
    return repr(markdownify("<h1>T</h1><p><a href='https://e.org'>e</a></p>").strip())


run("fernet", fernet)
run("ed25519_raw", ed25519)
run("cross_version_state", cross_version)
run("pypdf_aes256", pypdf_aes256)
run("pdfminer_aes256", pdfminer_aes256)
run("msal_paths", msal_paths)
run("oauthlib_client", oauth_client)
run("kubernetes_import", kubernetes_import)
for row, selector in SELECTORS.items():
    run(row, lambda selector=selector: soup(selector))
run("markdownify", markdownify_row)

print(sys.executable)
for dist in ("cryptography", "msal", "oauthlib", "requests-oauthlib", "soupsieve", "beautifulsoup4"):
    try:
        meta = metadata.metadata(dist)
        print(f"{dist} {meta['Version']} license {meta.get('License-Expression') or meta.get('License')}")
    except metadata.PackageNotFoundError:
        print(f"{dist} not installed")
try:
    from cryptography.hazmat.backends.openssl.backend import backend
    print(f"bundled {backend.openssl_version_text()}")
except Exception as error:
    print(f"bundled OpenSSL unknown: {error}")
bad = 0
for name, status, detail, msgs in rows:
    print(f"{name:24} {status:5} {detail}")
    for message in msgs:
        print(f"{'':24} warning: {message}")
    bad += status == "FAIL" and name not in REPORT_ONLY
sys.exit(1 if bad else 0)
```

How the runs are read:
- **Order.** Delete `%TEMP%\bf1008\c-state.json`, run the control (`d:/ProbOS/.venv`), then the candidate. The control writes the state file; the candidate must read it in `cross_version_state`.
- **Versions.** The candidate prints cryptography 50.0.2, msal 1.39.0, oauthlib 4.0.1 and soupsieve 4.0, and the license lines of both runs are equal. The control prints whatever the vessel has installed. If the vessel already has a package's new version, the control is void for that package; record it.
- **Hard stops for the Architect:**
  - a counted row that is `ok` under the control and `FAIL` under the candidate;
  - a counted `bs4_*` row whose value differs between the two runs;
  - a license line that differs between the two runs.
- **Rows `FAIL` under both:** a smoke defect. Report it to the Architect, who repairs the row; it is evidence neither way.
- **`oauthlib_client`.** Its first version sent `"expires_in": "3600.0"`, a string that `int()` rejects in oauthlib 3.3.1 and 4.0.1 alike (`oauthlib/oauth2/rfc6749/parameters.py`), so the row failed under both runs on 2026-11-29; it now sends `"3600"`, and both runs agree.
- **Report-only rows** (`bs4_template_contents`, `bs4_checked_radio`, `bs4_has_nested`, `pdfminer_aes256`, `markdownify`): record both values in the PR. `SKIP` means the crew-tools extra is absent.
- **A candidate-only `WARN`:** record it in the PR and #1881; it is not a stop.
- **Optional crew-tools run.** The main session may sync a second scratch venv `--locked --python 3.12 --extra crew-tools` and run the smoke there as well. Its two crew-tools rows stay report-only.

## 8. Scratch venv and the gate (main session only)

1. **Create the venv.** As batch B section 8 step 1, in a new empty directory such as `G:\probos-scratch\bf-1008-c\venv`: `uv sync --locked --python 3.12 --group dev --extra discovery --extra browser`. Record `python -VV`.
2. **Version.** `<scratch>\Scripts\python.exe -I -c "import importlib.metadata as m, sys; print(sys.executable, *(m.version(d) for d in ('cryptography','msal','oauthlib','soupsieve')))"` must print `50.0.2 1.39.0 4.0.1 4.0`. Then `Remove-Item env:UV_PROJECT_ENVIRONMENT` and make sure `VIRTUAL_ENV` is unset.
3. **Smoke.** Section 7, control first, then candidate. Keep both outputs.
4. **Site-packages greps** (under `<scratch>\Lib\site-packages`):
   - `Select-String -Path requests_oauthlib\*.py,requests_oauthlib\*\*.py -Pattern 'prepare_token_revocation_request|enable_jsonp|RevocationEndpoint'` must find nothing. A hit is a hard stop for the Architect.
   - `Select-String -Path bs4\css.py -Pattern 'self\.api\.|_ns\('` is report-only; record the lines.
5. **Focused tests.** Run section 7's 17 files under the scratch interpreter from the candidate worktree.
6. **Preflight.** `<scratch>\Scripts\python.exe scripts/run_test_gate.py --label bf-1008-c-preflight --preflight-only`. It must exit 0, and its `probos import:` line must point into the wrapper's materialized gate tree.
7. **Gate.** Merge the base into the candidate first, then run `<scratch>\Scripts\python.exe scripts/run_test_gate.py --label bf-1008-c --receipt logs/gates/bf-1008-c.receipt.json`. Do not pass `--workers`. A red in a section 7 file is a hard stop for the Architect; any other red is triaged under the Gate workers order.

## 9. Review (one round, `git diff --cached`, after the Builder stops)

The Copilot Diff Reviewer (`gpt-6.1-sol`), briefed with these properties:
1. **The index holds exactly the seven section 4 paths.**
2. **`pyproject.toml` changes only by P-S5-1.** The Pillow floor (`:77`) and the discord extra's aiohttp cap and comment are unchanged. **`THIRD_PARTY_LICENSES.md` changes only by P-S5-2.**
3. **`uv.lock`:**
   - its LF sha256 equals `fea01a7edec39b6f9daf52dadcd19df989ad7a8c76ff36d8ec97f935e4f5eddb`;
   - the diff script between `git show HEAD:uv.lock` and the index copy prints four `changed` lines (cryptography, msal, oauthlib, soupsieve), with `MAJOR moves 3` and 198 names;
   - every hunk lies in those four blocks or the root cryptography `requires-dist` line.
4. **Consumers that must accept the new versions:**
   - `credentials.py:156-224` and `device_pairing.py:21-117` (cryptography);
   - `m365_token_manager.py:53-154` and `auth_m365.py:36-118` (msal);
   - the `run_python` advertised bs4 (`code_execution_tool.py:162`);
   - CI's `uv sync --locked` under uv 0.10.9 (`ci.yml:54,61,169,172`).

   Check each consumer against the D4 list, both the removed APIs and the changed behaviours.
5. **Trackers:**
   - ASCII, apart from the era heading;
   - counts read 12 = 0/7/5/0 and 4/4/4 per package;
   - hashes match section 3;
   - each compatibility sentence claims no more than D4's evidence;
   - no banned substring or status word (section 4);
   - `gen_ad_ledger.py --check` passes.

**Stop rule.**
- The locks are determined by the oracle. A lock finding is either "differs from section 3", which is a hard stop for the Architect and not a repair, or it is out of scope.
- A finding about a changed behaviour:
  - if it names a `src/` or test call that a new version breaks or changes, with release-note or run evidence, it is a hard stop for the Architect, who rules to drop the slice, accept with a record, or open a separate issue;
  - if it shows tracker text claiming more than was verified, it is a tracker repair;
  - if it reaches only agent code in `run_python`, it must be named in D4 and is not a stop.
- A finding that asks for a new test, a guard or a `src/` change otherwise goes to the follow-up issue.
- A tracker repair gets a delta review of that text only.
- Convergence and the round-three brake (`.github/agents/orchestrator.agent.md`, Review Rounds and Progress) apply unchanged. One round is expected.

## 10. PR body (one PR; #1881 stays open)

- `Refs #1881` (never a closing keyword). BF-1008 batch C of 8. #1885 is not merged and is handled after the merge.
- Base and head SHAs; `uv 0.10.9 (f675560f3 2026-03-06)` and the uv binary's path.
- Hashes: `pyproject.toml` before and after, `uv.lock` before and after each slice, each compared with section 3, and `T_review` equal to `HEAD^{tree}`.
- Each LOCK command and its output verbatim, the diff-script outputs, and the yank check (`checked 4; yanked or unknown 0`).
- The scratch venv: its path, the sync command, `python -VV`, and step 2's output.
- Both smoke outputs side by side (control and candidate), including the bundled OpenSSL lines, with one line on each report-only row.
- The site-packages grep results, the focused-test command and its result, and the preflight's `probos import:` line.
- The gate: command, receipt path and totals (passed, failed, skipped, workers, `workers_lost`) at the head SHA.
- The review: rounds, findings with severity and reach, and `Size findings: <n>`.
- Expected alerts cleared: 12 (0 critical, 7 high, 5 medium, 0 low), counted after the merge.
- **Captain action after the merge:** stop the vessel, `git pull` in `D:\ProbOS`, run `uv sync --frozen --inexact --group dev` plus the extras he uses, then restart. Until then the vessel and `run_python` still load the old versions.

## 11. What this does not change

- Everything batches A and B set up:
  - `ci.yml`'s uv pin and `--locked` lines;
  - `.github/dependabot.yml` and its aiohttp ignore (`:22-25`);
  - `tests/test_bf1008_dependabot_config.py`;
  - the Pillow floor (`pyproject.toml:77`);
  - the aiohttp cap and its comment (batch D);
  - the `run_python` advertised-packages list (`code_execution_tool.py`).
- `src/`, `tests/`, `docker/`, `ui/` and `desktop/`, and every package of batches D to H.
- msal's floor (`pyproject.toml:63`), and alert dismissal states.

## 12. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), `THIRD_PARTY_LICENSES.md` (P-S5-2) and the regenerated ledger pair.
- `docs/development/roadmap.md`: no row (GitHub-issue tracking, as in batches A and B).
- GitHub (orchestrator, after the merge): a #1881 comment with the batch C results and the alert count. A note on the follow-up issue for the crew-tools extra, which is outside the gate (pdfminer-six and cryptography, markdownify and soupsieve).

## 13. Acceptance criteria

1. `pyproject.toml` and `THIRD_PARTY_LICENSES.md` differ from the base by P-S5-1 and P-S5-2 only.
2. Each slice's lock matches section 3: the listed moves only, `uv lock --check` passes, no `warning:` line, and the yank check reports 0.
3. The five commits are as section 4 lists, and `HEAD^{tree}` equals `T_review`.
4. The Builder checks are green. Under the scratch interpreter the four versions read 50.0.2, 1.39.0, 4.0.1 and 4.0.
5. The smoke shows no counted candidate `FAIL` where the control is `ok`, no differing counted `bs4_*` row, and equal license lines. The requests-oauthlib grep finds nothing.
6. The 17 focused files are green, the preflight names the materialized gate tree, and one canonical gate under the scratch interpreter is green, with its receipt.
7. One review round, with findings handled under section 9.
8. `gen_ad_ledger.py --check` passes.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-11-28, worktree `D:\ProbOS-worktrees\bf1008b` at `6fdbb1d0`, batch B's candidate; `src/` and `tests/` equal main's)

```
Read pyproject.toml 56-91: 60 "cryptography>=42", / 63 "msal>=1.0",  # AD-749 ... / 77 "pillow>=13.0.0", ... / 89 "beautifulsoup4>=4.12",
Grep pyproject.toml: 136 crew-tools = [ ; 146 pdfplumber ; 151 markdownify ; 152 markitdown
Grep uv.lock: 699-700 cryptography 48.0.0; 1963-1964 msal 1.36.0 (deps 1967 cryptography, 1968 pyjwt[crypto]); 2336-2337 oauthlib 3.3.1;
  4047-4048 soupsieve 2.9.1; 258-259 beautifulsoup4 4.15.0 (262 soupsieve); 1564-1565 kubernetes 35.0.0 (1573 requests-oauthlib);
  3731-3732 requests-oauthlib 2.0.0 (3735 oauthlib); 2634-2635 pdfminer-six (2639 cryptography); 3286 pyjwt -> cryptography;
  3983 cryptography marker sys_platform != 'win32'; root 2773 cryptography, 2782 msal, 2863 specifier ">=42", 2879 msal ">=1.0"
Grep src imports: m365_token_manager.py:53,127 import msal; auth_m365.py:36 import msal; credentials.py:156 Fernet, :219 InvalidToken;
  device_pairing.py:21-25 InvalidSignature, serialization, Ed25519PrivateKey/PublicKey
Read m365_token_manager.py 50-154: PublicClientApplication(client_id, authority=) :59,:141; initiate_device_flow :65;
  acquire_token_by_device_flow :76; acquire_token_by_refresh_token :146
Grep auth_m365.py: 45 PublicClientApplication, 50 initiate_device_flow, 118 acquire_token_by_device_flow; config.py:3773 authority default .../common
Grep device_pairing.py: 44 Encoding.Raw/PublicFormat.Raw; 62 from_public_bytes; 67 sign; 84 verify; 96-98 PrivateFormat.Raw/NoEncryption; 117 from_private_bytes
Read credentials.py 150-224: 162 Fernet(base64.urlsafe_b64encode(kek)); 196 encrypt; 221 decrypt; KEK via hashlib.scrypt (:115)
Grep code_execution_tool.py:162 ("bs4", "beautifulsoup4", "HTML parsing"); :134 sandbox runs under sys.executable
Grep src chromadb.PersistentClient: semantic.py:182, episodic.py:1724, procedure_store.py:438, evolution_store.py:122, _episodic_probe.py:70
Read THIRD_PARTY_LICENSES.md 101-107 (cryptography entry: ">=42", "installed: 48.0.0"); tests/test_ad705a_offline_stt_config.py:48,59 read that file
Grep tests: test_ad843b_device_pairing.py:15, test_ad1144_jcs_jws.py:21, test_bf821_pinned_address.py:338-341 import cryptography;
  test_ad706f_credential_vault.py:3,25,37 real EncryptedFileCredentialVault; all 17 section 7 files exist (Glob)
Grep .github: ci.yml:54,169 version "0.10.9"; :61,:172 uv sync --locked --group dev --extra discovery --extra browser; dependabot.yml:22-25 aiohttp
Read PROGRESS.md:3 batch B headline; Grep DECISIONS.md:11 ## Era V — Civilization, :13 ### BF-1008 batch B ...
Grep scripts/gen_ad_ledger.py:126-131 status patterns (IGNORECASE), :180-184 first match by position wins
git ls-files --eol: pyproject, THIRD_PARTY_LICENSES, PROGRESS, DECISIONS i/lf w/crlf; uv.lock i/lf w/lf
PyPI JSON: msal 1.36.0 cryptography<49,>=2.5; msal 1.39.0 cryptography<51,>=2.5, yanked false; cryptography 50.0.2 yanked false, 59 files;
  requests-oauthlib 2.0.0 oauthlib>=3.0.0; kubernetes 35.0.0 requests-oauthlib (no bound); beautifulsoup4 4.15.0 soupsieve>=1.6.1
Release notes: cryptography changelog 48.0.1-50.0.2; msal releases 1.37.0-1.39.0; oauthlib CHANGELOG + releases 4.0.0, 4.0.1
  (CVE-2026-49272 / GHSA-3jp2-3mrg-2vxc); soupsieve changelog 2.9.2-4.0; openssl-library.org vulnerabilities (4.0.2: 11, 4.0.3: 14);
  github.com/pyca/cryptography/security/advisories (GHSA-537c-gmf6-5ccf, 2026-06-09)
NOT read by the Architect: logs/d1881-evidence/alerts.tsv and ruling-1-architect.txt (not present in this worktree or D:\ProbOS\logs);
  alert counts and ranges are the orchestrator's. No hash computed (no hashing command under the bridge).
```

## 15. Absence Verified (2026-11-28)

```
CLAIM: src/ imports neither oauthlib, requests_oauthlib, kubernetes, soupsieve, bs4, markdownify nor markitdown
RUN:   Grep ^\s*(from|import) (cryptography|msal|oauthlib|requests_oauthlib|soupsieve|bs4|markdownify|markitdown|kubernetes)\b src
FOUND: msal (3 lines) and cryptography (5 lines) only
HOLDS: yes

CLAIM: cryptography appears in src only in credentials.py and device_pairing.py (device_node.py is a docstring)
RUN:   Grep cryptography|hazmat src (files); Grep device_node.py
FOUND: credentials.py, device_pairing.py, device_node.py:18 (docstring)
HOLDS: yes

CLAIM: ProbOS reads no ID token, persists no msal token cache, and passes no azure_region
RUN:   Grep id_token|decode_id_token|id_token_claims src; Grep azure_region|SerializableTokenCache|token_cache src/probos
FOUND: crew_orchestrator.py:3332,3352 (valid_token), routers/auth.py:72 ("invalid_token"); no msal hits
HOLDS: yes

CLAIM: no test exercises bs4 parsing, soupsieve, oauthlib or requests_oauthlib
RUN:   Grep BeautifulSoup|soupsieve|\bbs4\b|markdownify|requests_oauthlib|oauthlib tests
FOUND: name strings only: test_ad815d_cowork_base.py:85, test_bf729_ad1222_chosen_limits.py:249, test_dependency_resolver.py (import-name map)
HOLDS: yes -- the smoke covers these paths for this batch

CLAIM: only pyproject.toml and THIRD_PARTY_LICENSES.md pin cryptography or msal; nothing pins oauthlib or soupsieve
RUN:   Grep (?i)(cryptography|msal|oauthlib|soupsieve)\s*(==|>=|<=|~=|<) repo, excluding logs/**, uv.lock, prompts/**
FOUND: pyproject.toml:60,63; THIRD_PARTY_LICENSES.md:105,107; history lines in PROGRESS.md, DECISIONS.md, roadmap.md
HOLDS: yes
```

## 16. Prior Art and Blind Spots

- **Prior art:** dependency maintenance, so the review is bounded to vendor sources (changelogs, PyPI JSON, the OpenSSL advisory list, the cryptography advisory list). `docs/research/reference-projects.md` was not consulted; the standing order limits it to new capability work.
- **Blind spots covered:**
  - the bundled OpenSSL in 50.0.0 (D2; the smoke prints the version);
  - the coupled msal move (D3);
  - stored data written by cryptography 48 and read by 50 (`cross_version_state`);
  - pypdf's AES path through cryptography;
  - license changes across a major (smoke license lines);
  - oauthlib 4.0's provider-side removals checked against requests-oauthlib (site-packages grep);
  - selector-result changes seen by agent code (report-only rows, D4);
  - the IGNORECASE, first-by-position ledger status words.
- **Considered, not taken here:** the crew-tools extra in the gate; Intel macOS and 32-bit Windows installs (no prebuilt cryptography wheels from 49); a committed bs4 selector test. All three are recorded for the follow-up issue.
