# BF-1008 batch D (#1881): aiohttp 3.12.15 -> 3.14.4 (yarl 1.23.0 -> 1.25.1 with it); the discord extra's `<3.13` cap becomes a floor, and the Dependabot ignore rule goes with it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Revised by:** the orchestrator, 2026-11-29. The four section 3 placeholders are filled from a rehearsal on batch C's final files, and after review round 1 the P-T2 text (D4 and D5) is corrected: the banned substring is removed from three lines, the 3.14.4 note about the WebSocket receive queue is accurately paraphrased, and D5 names the Python shard's install only.
**Status:** ready to build once the orchestrator fills section 3's placeholders. **Owning issue:** #1881 (BF-1008), which stays open for batches E to H. No commit or PR ends it.
**Base:** main after batches B and C merge. Its `pyproject.toml` LF sha256 is `b5df2df7b059be364c85d8fce3356bbc3a7fad20d49b649213b6c3bd4f7d130b` and its `uv.lock` LF sha256 is `fea01a7edec39b6f9daf52dadcd19df989ad7a8c76ff36d8ec97f935e4f5eddb` (batch C's candidate). If C changes in review, the orchestrator recomputes them. P-T1 and P-T2 are re-anchored at the real base. **Number:** BF-1008. No AD.
**Estimated tests:** 0 new, 0 changed, 0 removed. Validation:
- the lock oracle;
- two mutation rows on the existing Dependabot test;
- the gateway probe, run outside the repository, under the candidate and a control;
- 5 discord test files and 3 Builder test files;
- the canonical gate.

**Line endings:** `pyproject.toml`, `.github/dependabot.yml`, `PROGRESS.md`, `DECISIONS.md` and the ledger pair are `i/lf w/crlf`; `uv.lock` is `i/lf w/lf`. Lock hashes are LF sha256. All new text is ASCII. The only exception is P-T2's SEARCH, which carries the em dash of `## Era V — Civilization`.
**Scope:** one slice (S8), three commits, one review round, one canonical gate. The main session runs the gate under a scratch interpreter.

## 1. Problem

| Item | Evidence | Defect |
|---|---|---|
| 49 aiohttp alerts: 0 critical, 13 high, 21 medium, 15 low | `alerts.tsv`, aiohttp rows. First patched version: 3.13.3 x8, 3.13.4 x10, 3.14.0 x3, 3.14.1 x8, 3.14.2 x2, 3.14.3 x1, 3.14.4 x17. The highest ranges end at `<= 3.14.3` or `< 3.14.4`. | `uv.lock:23-24` pins aiohttp `3.12.15` |
| The cap keeps the lock vulnerable | `pyproject.toml:110` `"aiohttp>=3.9,<3.13",   # discord.py 2.x incompatible with aiohttp 3.13+ (ClientWebSocketResponse removed)` | With the cap in place, `uv lock --upgrade-package aiohttp==3.14.4` stops on unsatisfiable requirements (orchestrator rehearsal) |
| The ignore rule exists only because of the cap | `.github/dependabot.yml:21-26`; `tests/test_bf1008_dependabot_config.py:140-152,277-285` | It has to go in the same commit as the cap |

## 2. Solution

- **Floors (P-S8-1):**
  - the discord extra's aiohttp line becomes `"aiohttp>=3.14.4",`;
  - `"discord.py>=2.0",` becomes `"discord.py>=2.7.1",`.
- **The ignore rule (P-G-1):** delete the uv entry's whole `ignore:` block. An empty list would fail `key_problems` (`test_bf1008_dependabot_config.py:104-105`).
  - The test already covers the uncapped state: when nothing caps aiohttp, `aiohttp_ignore_problem` returns None if no rule is present, and a problem if one is (`:147-148`; cases `floored-without-a-rule` `:297` and `stale-rule` `:305`). The test file is not edited.
- **Lock:** uv 0.10.9, `uv lock --upgrade-package aiohttp==3.14.4`, starting from batch C's lock.
  - Exactly two packages move: aiohttp, and yarl because aiohttp 3.14.4 requires `yarl<2.0,>=1.25.1` (PyPI JSON).
  - Never edit `uv.lock` by hand, and never take #1885's lock.
- **Compatibility:** ProbOS reaches aiohttp only through discord.py (section 15). The gateway probe checks that path under the candidate and under a 3.12.15 control (section 7).

Heavier designs I rejected:
- **Keep the cap and record the 49 alerts as open.** The cap's own reason doesn't hold up (DECISIONS D2), and the probe passes on 3.14.4.
- **Move to 3.14.5.** Its only runtime change is for permessage-deflate WebSockets. The text gateway does not negotiate that (D1).
- **A permanent fake-gateway test, with `--extra discord` added in CI.**
  - It would depend on discord.py internals (`Route.BASE`, `DiscordWebSocket.DEFAULT_GATEWAY`) rather than ProbOS code.
  - It would change both `uv sync` lines in `ci.yml` (`:61`, `:172`) and the asserted line `tests/test_ci_shards.py:1594`.
  - Left to the follow-up issue, as a CI job with the discord extra that tests `DiscordAdapter` itself.
- **Keep `discord.py>=2.0`.** Installs that skip the lock would pair an unchecked older discord.py with aiohttp 3.14.4 (D2).

## 3. The lock oracle (uv 0.10.9; LF sha256)

| Input | Value |
|---|---|
| uv | `uv 0.10.9 (f675560f3 2026-03-06)` |
| `pyproject.toml` before P-S8-1 (batch C's) | `b5df2df7b059be364c85d8fce3356bbc3a7fad20d49b649213b6c3bd4f7d130b` |
| `pyproject.toml` after P-S8-1 | `0a66419d53e8ede82898b23cfc03f41c44f939f4f827bce8d05dd2817f06ca37` |
| `uv.lock` before S8 (batch C's S7) | `fea01a7edec39b6f9daf52dadcd19df989ad7a8c76ff36d8ec97f935e4f5eddb` |
| `uv.lock` after S8 | `a51d2e47fb5f025d81eee3e8e0d5fe2330a2fca035f1d8c4dd3514ee0fa39bf4` |
| S8 with only the aiohttp line edited (means the discord.py floor is missing) | `0ae4cd95c95e56467c854403875618608e2005f3ad64a1df6ff72cf6cb2c4be1` |
| The probe script, `probe_discord_gateway.py` | `acd5d0caadb658cf861760d5c72c2a67e5f987aa8f754625386f8c72fe6b095c` |

The orchestrator fills the four placeholders from its own rehearsal on C's files before the Builder starts. The Builder hard-stops if any `<...>` remains.

| Slice | Package | From | To |
|---|---|---|---|
| S8 | aiohttp | 3.12.15 | 3.14.4 (minor, within major 3) |
| S8 | yarl | 1.23.0 | 1.25.1 (coupled: aiohttp 3.14.4 requires `yarl>=1.25.1`) |

- Nothing is added or removed: 198 names before and after, and the top-level lock keys are equal.
- Outside the two package blocks, the only changed lines are two root `requires-dist` entries:
  - `{ name = "aiohttp", marker = "extra == 'discord'", specifier = ">=3.14.4" },`
  - `{ name = "discord-py", marker = "extra == 'discord'", specifier = ">=2.7.1" },`
- **Yank check** (standing order from batch A section 3): `bf1008_yankcheck.py aiohttp==3.14.4 yarl==1.25.1`, run when the oracle is derived and again before the gate. It must print `checked 2; yanked or unknown 0`.
  - On 2026-11-29, PyPI JSON for aiohttp 3.14.4 showed `yanked false`, `requires_python >=3.10`, and wheels for `cp312-cp312-win_amd64` and `cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64`.
  - yarl 1.25.1 was not read: the fetch was cut off. The yank check decides it.

## 4. Operation order and commits

Every commit body ends with the line `Refs #1881.` Stage explicit paths only; never `git add -A`.

1. **The orchestrator commits this contract.**
   - Subject: `Build prompt for Dependabot security updates batch D (aiohttp 3.14.4)`.
   - Path: `prompts/bf-1008-batch-d-aiohttp-3-14.md`.
2. **The Builder builds, in this order:**
   - the preconditions (6.2);
   - P-S8-1 and P-G-1;
   - LOCK-S8;
   - the section 7 Builder checks, including the mutation rows;
   - P-T1 and P-T2;
   - the ledger: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`, then the same command with `--check`.

   It then stages seven paths:
   - `pyproject.toml`, `uv.lock`, `.github/dependabot.yml`;
   - `PROGRESS.md`, `DECISIONS.md`;
   - `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.

   It records `git write-tree` as `T_review` and stops without committing.
3. **The orchestrator runs one Diff Reviewer round** (section 9). After any repair, it re-stages and records a new `T_review`.
4. **Commits, by the orchestrator,** each as `git commit -m ... -- <paths>`. After each commit, run `git show --stat HEAD` and stop on an unexpected file or on more than 200 deletions.
   - **S8:** subject `Lock: aiohttp 3.14.4 with yarl 1.25.1; the discord extra trades its aiohttp cap for floors, and the Dependabot ignore rule goes`. Paths: `pyproject.toml uv.lock .github/dependabot.yml`.
     - These three stay in one commit. `test_the_repository_aiohttp_cap_and_ignore_rule_agree` fails at any commit that has the cap change without the rule change, in either order.
   - **Trackers:** subject `Trackers: Dependabot security updates batch D`. Paths: `PROGRESS.md DECISIONS.md docs/development/ad-ledger-snapshot.json docs/development/open-ads-report.md`.
   - **Then:** `git rev-parse HEAD^{tree}` must equal `T_review`, and `git status --porcelain` must list none of the seven paths.
5. **The main session gates** (section 8).
6. **The PR** (section 10).

After any merge of the base, regenerate the ledger; never edit it by hand to settle a conflict.

**Banned in BF-1008 text** (trackers, subjects, PR body):
- the substrings fix, clos and resolv. That also rules out "close", "prefix", "fixture" and "disclose": write "shutdown" or "disconnect" instead;
- in any letter case, the ledger status words RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED and LANDED (`scripts/gen_ad_ledger.py:127-130`).

The PROGRESS headline's only status word is the "open" in "#1881 stays open".

## 5. Builder: may and may not

- **May:**
  - apply P-S8-1, P-G-1, P-T1 and P-T2;
  - run LOCK-S8, the batch A scratch scripts (kept outside the repo), the hash command and `uv lock --check`;
  - run the section 7 Builder checks and mutation rows under `d:/ProbOS/.venv`;
  - run `git restore --worktree` as the mutation rows say;
  - run the ledger generator, `git diff --check`, `git diff --stat` and `git write-tree`.
- **May not:**
  - run `uv sync`, `uv run`, `uv add`, `uv remove`, `uv pip`, `pip`, or `uv lock` without the pin;
  - install anything;
  - edit `pyproject.toml` beyond P-S8-1 (batch C's cryptography floor and batch B's Pillow floor stay);
  - edit `.github/` beyond P-G-1;
  - edit `uv.lock` by hand, or touch `src/`, `tests/`, `docker/`, `ui/` or `desktop/`;
  - take anything from #1885 or comment on it;
  - run the probe, the discord tests or the gate;
  - commit or push;
  - add an AD or BF number.
- **Hard stop (report to the Architect):**
  - a SEARCH that does not match after normalising line endings;
  - a placeholder left in section 3;
  - `uv --version` other than section 3's, or any `UV_*` variable other than `UV_CACHE_DIR`;
  - a precondition hash other than section 3's, or `uv lock --check` failing on the base lock;
  - `uv lock` printing anything besides `Using CPython ...`, `Resolved 199 packages in <t>` and the two `Updated` lines in 6.2, including any `warning:` line;
  - diff-script output other than 6.2's;
  - a result hash other than `a51d2e47fb5f025d81eee3e8e0d5fe2330a2fca035f1d8c4dd3514ee0fa39bf4` (`0ae4cd95c95e56467c854403875618608e2005f3ad64a1df6ff72cf6cb2c4be1` means the discord.py line is missing);
  - a Builder check red, or a mutation row that does not fail as section 7 says;
  - `gen_ad_ledger.py --check` failing.

## 6. Implementation

### Section 1: the floors

**P-S8-1** (`pyproject.toml`; unique: the file's only discord extra)

SEARCH:
```
discord = [
    "discord.py>=2.0",
    "aiohttp>=3.9,<3.13",   # discord.py 2.x incompatible with aiohttp 3.13+ (ClientWebSocketResponse removed)
]
```
REPLACE:
```
discord = [
    "discord.py>=2.7.1",    # the release checked against aiohttp 3.14.4 (#1881)
    "aiohttp>=3.14.4",      # security floor (#1881); was capped <3.13, which discord.py 2.7.1 does not need
]
```

**P-G-1** (`.github/dependabot.yml`; unique: `uv-security:` appears once)

SEARCH:
```
      uv-security:
        applies-to: security-updates
        patterns: ["*"]
        update-types: ["minor", "patch"]
    ignore:
      # pyproject.toml caps aiohttp below 3.13 (the discord extra) until #1881's aiohttp slice settles the cap.
      # This rule only stops the pull requests the cap would refuse; the aiohttp alerts stay open. The rule
      # and the cap move together (tests/test_bf1008_dependabot_config.py).
      - dependency-name: "aiohttp"
        versions: [">=3.13"]
  - package-ecosystem: "npm"
    directory: "/ui"
```
REPLACE:
```
      uv-security:
        applies-to: security-updates
        patterns: ["*"]
        update-types: ["minor", "patch"]
  - package-ecosystem: "npm"
    directory: "/ui"
```

### Section 2: LOCK-S8

**6.2 Tools and preconditions.**
- **Scripts:** copy `bf1008_lockdiff.py` verbatim from `prompts/bf-1008-batch-a-dependabot-and-locks.md` (section 5, the 6.3 block) into `%TEMP%\bf1008\`, and run it with `-I`. Use batch A's hash command under `d:/ProbOS/.venv/Scripts/python.exe -I`.
- **Preconditions, before P-S8-1:**
  - `uv --version` matches section 3; record `(Get-Command uv).Source`;
  - `Get-ChildItem env:UV_*` shows nothing but `UV_CACHE_DIR`;
  - both base hashes equal section 3's;
  - `uv lock --check` passes.

**LOCK-S8** (after P-S8-1 and P-G-1):
```
Copy-Item uv.lock $env:TEMP\bf1008\before-S8.uv.lock
uv lock --upgrade-package aiohttp==3.14.4
uv lock --check
d:/ProbOS/.venv/Scripts/python.exe -I $env:TEMP\bf1008\bf1008_lockdiff.py $env:TEMP\bf1008\before-S8.uv.lock uv.lock
```
Expected:
- `uv lock` prints `Updated aiohttp v3.12.15 -> v3.14.4` and `Updated yarl v1.23.0 -> v1.25.1`, `Resolved 199 packages`, and no `warning:` line;
- the diff script prints exactly:
  ```
  changed  aiohttp 3.12.15 -> 3.14.4
  changed  yarl 1.23.0 -> 1.25.1
  names: 198 -> 198; MAJOR moves 0; top-level keys equal: True
  ```
- `git diff -U0 uv.lock` shows hunks only inside the `aiohttp` and `yarl` package blocks and the two root `requires-dist` lines in section 3;
- the hash is `a51d2e47fb5f025d81eee3e8e0d5fe2330a2fca035f1d8c4dd3514ee0fa39bf4`.

Paste into the build report verbatim: the `uv lock` output, the diff-script output, the hunk headers and both hashes.

### Section 3: trackers

**P-T1** (`PROGRESS.md`). Insert above the newest entry at build time; on the expected base that entry is batch C's.
- If the base has moved, use the newest entry's first line as the SEARCH's third line and repeat it in REPLACE.
- Replace `<build-date>` with the UTC build date.
- Replace `a51d2e47...9bf4` with `a51d2e47fb5f025d81eee3e8e0d5fe2330a2fca035f1d8c4dd3514ee0fa39bf4`'s first 8 and last 4 hex digits, joined by `...`.
- The SEARCH's third line below is batch C's draft headline with its date placeholder. Use the merged text.

SEARCH:
```
# ProbOS Progress

**BF-1008 batch C (<build-date>), #1881 -- cryptography 48.0.0 -> 50.0.2 (msal 1.36.0 -> 1.39.0 with it), oauthlib 3.3.1 -> 4.0.1 and soupsieve 2.9.1 -> 4.0: three majors in three lock slices, and the core floor rises to `cryptography>=50.0.2`; #1881 stays open for batches D to H.**
```
REPLACE:
```
# ProbOS Progress

**BF-1008 batch D (<build-date>), #1881 -- aiohttp 3.12.15 -> 3.14.4 (yarl 1.23.0 -> 1.25.1 with it): the discord extra trades its `<3.13` cap for `aiohttp>=3.14.4` and `discord.py>=2.7.1`, and Dependabot no longer ignores aiohttp; #1881 stays open for batches E to H.**
- **S8, lock.** uv 0.10.9, `uv lock --upgrade-package aiohttp==3.14.4` after the extra's edit. aiohttp and yarl moved (aiohttp 3.14.4 requires `yarl>=1.25.1`), no major version; lock sha256 (LF) `a51d2e47...9bf4`. 3.14.4 is the lowest release outside all 49 aiohttp alert ranges (0 critical, 13 high, 21 medium, 15 low), and PyPI does not mark it or yarl 1.25.1 yanked.
- **The cap.** Its comment said aiohttp 3.13 removed `ClientWebSocketResponse`. aiohttp's 3.13.0 notes list no removal, discord.py 2.7.1 still subclasses that class and requires `aiohttp>=3.7.4,<4`, and a probe against a local fake Discord passed with discord.py 2.7.1 on aiohttp 3.14.4 and on 3.12.15. It covered login, zlib-stream gateway frames, heartbeat acks, JSON and multipart message posts, a server disconnect with code 4000 and RESUME, and client shutdown. Four probe mutants failed. The discord.py floor rises to 2.7.1 because the probe checked only that release.
- **Dependabot.** The uv entry's aiohttp ignore rule existed only while the cap did; both go in one commit. `tests/test_bf1008_dependabot_config.py` already covers the uncapped state and is unchanged.
- **Expected effect.** The 49 aiohttp alerts should clear once main's lock changes; the orchestrator counts them after the merge. CI and the gate install no discord extra, so no CI test loads aiohttp; the probe and the discord test files ran in a scratch venv synced `--locked --extra discord`, with results in the PR. #1885 still carries filelock (batch E). Contract `prompts/bf-1008-batch-d-aiohttp-3-14.md`.

**BF-1008 batch C (<build-date>), #1881 -- cryptography 48.0.0 -> 50.0.2 (msal 1.36.0 -> 1.39.0 with it), oauthlib 3.3.1 -> 4.0.1 and soupsieve 2.9.1 -> 4.0: three majors in three lock slices, and the core floor rises to `cryptography>=50.0.2`; #1881 stays open for batches D to H.**
```

**P-T2** (`DECISIONS.md`). Insert under the era heading, above the newest entry at build time, with the same rule for the third line.

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch C -- cryptography 50.0.2, oauthlib 4.0.1 and soupsieve 4.0, three majors in three lock slices (<build-date>, #1881)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch D -- aiohttp 3.14.4 with yarl 1.25.1; the discord extra's cap becomes a floor (<build-date>, #1881)

- *Scope.* Two lines of `pyproject.toml` (the discord extra), the aiohttp ignore block of `.github/dependabot.yml`, and `uv.lock` in one slice. Contract `prompts/bf-1008-batch-d-aiohttp-3-14.md`.
- *D1, the target.* 3.14.4 is the first patched version of 17 of the 49 aiohttp alerts, and every range ends at or below `<= 3.14.3` or `< 3.14.4`, so it is the lowest release that clears them all. 3.14.5 (2026-10-10) was not taken. Its one runtime change lets a WebSocket accept RSV1 on control frames after permessage-deflate is negotiated. discord.py's text gateway connects with `compress=0`; only its voice socket uses `compress=15`, and the ProbOS adapter has no voice path. yarl moves to 1.25.1 because aiohttp 3.14.4 requires it.
- *D2, the cap and the floors.* The cap's comment said aiohttp 3.13 removed `ClientWebSocketResponse`. That does not hold for what was checked: aiohttp's 3.13.0 notes list no removal, discord.py 2.7.1 subclasses the class (`DiscordClientWebSocketResponse`, `gateway.py`), and the probe passed on 3.14.4 and on the 3.12.15 control. `aiohttp>=3.14.4` replaces the cap, for batch B's D2 reason: installs that skip the lock keep an installed version that meets the floor. `discord.py>=2.7.1` replaces `>=2.0` because the probe checked 2.7.1 only, and the old floor would let such an install pair an older, unchecked discord.py with 3.14.4.
- *D3, Dependabot.* The uv entry's aiohttp ignore rule is removed in the same commit as the cap. The existing test returns a problem for a rule without a cap and for a cap without a rule, so neither order of two commits would pass it. Grouped minor and patch security updates for aiohttp now arrive in the uv-security pull request like any other package's.
- *D4, compatibility, as far as checked.*
  - `src/` imports aiohttp nowhere. ProbOS reaches it only through discord.py, from `channels/discord_adapter.py`: `Client`, `Intents`, `start`, `change_presence`, `get_channel`, message sends, and a shutdown path that falls back to the client's own aiohttp session (`_HTTPClient__session`; it reads the session's shutdown flag and calls its shutdown method). `channels/slack_client.py` names aiohttp only in its docstring and uses httpx.
  - discord.py 2.7.1 uses `ClientSession` (with `TCPConnector(limit=0)`, `DummyCookieJar` and its own `ws_response_class`), `ws_connect` with `ClientWSTimeout`, `WSMsgType`, `receive`, `send_str`, `send_bytes`, the socket's shutdown method and `hdrs.WEBSOCKET`.
  - aiohttp 3.14.0 drops Python 3.9, stops falling back to `socket.getfqdn()` for `BaseRequest.host`, rejects control characters in outbound headers, and deprecates `BasicAuth` (removal planned for 4.0). 3.14.4's WebSocket receive queue holds only a weak reference to the `WebSocketReader` while parsing is stalled (code that builds a reader itself and passes it to `set_parser()` must keep its own reference), removes the internal writer proxy (upload progress), requires yarl 1.25.1, and makes one cookie per `Set-Cookie` header. discord.py's source, as read, calls none of the changed internals. `BasicAuth` is reached only through a proxy, which the adapter does not configure.
  - Not covered: the adapter's session fallback after a timed-out shutdown of the bot, and discord.py releases other than 2.7.1.
- *D5, what CI sees.* CI and the gate install `--extra discovery --extra browser`, which carry no aiohttp, so no CI test loads it. A permanent fake-gateway test was considered. It would depend on discord.py internals and needs the discord extra in the Python shard's install (`ci.yml:61`) and in the assertion that pins it (`tests/test_ci_shards.py:1594`), so it is left to the follow-up issue, as a job with the discord extra that tests `DiscordAdapter` itself.
- *Not claimed.* No alert counts as cleared until GitHub reports it after the merge. The probe is a one-off script outside the repository; its sha256 and outputs are in the PR.
- *Reversal.* Revert the S8 commit as a whole; the cap and the ignore rule come back together.

### BF-1008 batch C -- cryptography 50.0.2, oauthlib 4.0.1 and soupsieve 4.0, three majors in three lock slices (<build-date>, #1881)
```

## 7. Checks

| Who and when | Command | Discriminates |
|---|---|---|
| Builder, after P-S8-1 and P-G-1 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1008_dependabot_config.py tests/test_ad1219_advertised_libraries_are_installed.py tests/test_code_validator_security.py -q -n 0` | the cap and the rule agree in the uncapped state; pyproject parses; the aiohttp import ban still holds |
| Builder, S8 | 6.2 | the lock equals the oracle |
| Builder, mutation rows (below) | the same Dependabot test file | the pairing check fails when only one side moves |
| Builder, trackers | `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check` | the ledger pair is current |
| Main session, section 8 step 3 | the probe: normal run and four mutants under Dv; normal run under the control | discord.py's gateway, REST and shutdown on aiohttp 3.14.4, which no test exercises |
| Main session, section 8 step 4 | the 5 discord files under Dv and under the control | the adapter's own tests with real discord.py installed |
| Main session, section 8 step 5 | the Builder's test files under G | the same checks under the CI recipe |

**Mutation rows** (Builder). Run them after `git add pyproject.toml uv.lock .github/dependabot.yml`, so that the index holds the candidate. Each row mutates the working tree only, runs `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1008_dependabot_config.py -q -n 0`, then restores from the index.

| Row | Mutate | Must fail | Restore |
|---|---|---|---|
| M1, a stale rule | `git restore --source=HEAD --worktree -- .github/dependabot.yml` | `test_the_repository_aiohttp_cap_and_ignore_rule_agree`, message `aiohttp is not capped, but the uv entry still ignores it` | `git restore --worktree -- .github/dependabot.yml` |
| M2, a cap without a rule | `git restore --source=HEAD --worktree -- pyproject.toml` | the same test, message `pyproject.toml caps aiohttp below 3.13, so the uv entry must carry exactly` | `git restore --worktree -- pyproject.toml` |

After both rows, `git diff --quiet` must exit 0, and the `pyproject.toml` hash must equal `0a66419d53e8ede82898b23cfc03f41c44f939f4f827bce8d05dd2817f06ca37`. Paste each row's failing line into the build report.

**Discord files (5):**
```
tests/test_discord_adapter.py tests/test_ad807_discord_refresh.py tests/test_ad472_channel_adapters.py
tests/test_bf914_channel_allow_lists.py tests/test_bf802_adapter_egress.py
```

**The probe:** `probe_discord_gateway.py`, which the orchestrator keeps outside the repository (sha256 `acd5d0caadb658cf861760d5c72c2a67e5f987aa8f754625386f8c72fe6b095c`). It is not copied into the repository.
- Run it as `<python> -I -B <probe>`, and for the mutants as `<python> -I -B <probe> --mutant <m>`, with `<m>` in `no-hello no-ack no-resume bad-zlib`.
- **Normal run:** exit 0 with the last line `PROBE OK`, and the first line `versions: aiohttp 3.14.4 discord.py 2.7.1 python 3.12.<n>; mutant None`.
- **Each mutant:** exit 1 with a `PROBE FAILED:` line. A mutant that prints `PROBE OK` voids the probe: hard stop for the Architect.
- **Control:** the normal run prints `aiohttp 3.12.15` and `PROBE OK`. A phase that is `ok` under the control and fails under the candidate is a hard stop for the Architect.
- **Report-only:** one extra candidate run as `<python> -I -B -W always::DeprecationWarning <probe>`. Record every warning line that names aiohttp, and do not stop on any.

**Reading the discord files:**
- A file that fails under the candidate but passes under the control is a hard stop for the Architect.
- A file that fails under both is report-only: it fails because discord.py is installed, not because of this batch. Record it for the follow-up issue.

## 8. Scratch venvs and the gate (main session only)

1. **Venv G, the gate.** As batch B section 8 step 1, in a new empty directory such as `G:\probos-scratch\bf-1008-d\venv`:
   - `uv sync --locked --python 3.12 --group dev --extra discovery --extra browser`;
   - record `python -VV`;
   - `<G>\Scripts\python.exe -I -c "import importlib.util as u; print(u.find_spec('aiohttp'))"` must print `None` (CI's recipe carries no aiohttp).
2. **Venv Dv, the discord extra.** In a second new empty directory, such as `G:\probos-scratch\bf-1008-d\venv-discord`:
   - `uv sync --locked --python 3.12 --group dev --extra discord`;
   - `<Dv>\Scripts\python.exe -I -c "import importlib.metadata as m, sys; print(sys.executable, *(m.version(d) for d in ('aiohttp','yarl','discord.py')))"` must print `3.14.4 1.25.1 2.7.1`;
   - then `Remove-Item env:UV_PROJECT_ENVIRONMENT` and make sure `VIRTUAL_ENV` is unset.
   - **Control:** `d:/ProbOS/.venv/Scripts/python.exe` if the same command prints `3.12.15 1.23.0 2.7.1` there. Otherwise, a third scratch venv synced the same way from the base commit. Record which one was used.
3. **Probe** (section 7): control first, then the candidate and its mutants. Keep every output.
4. **Discord files** under Dv and under the control, from the candidate worktree: `<python> -m pytest <5 files> -q -n 0`.
5. **Builder files** (section 7, row 1) under G.
6. **Preflight.** `<G>\Scripts\python.exe scripts/run_test_gate.py --label bf-1008-d-preflight --preflight-only`. It must exit 0, and its `probos import:` line must point into the wrapper's materialized gate tree.
7. **Gate.** Merge the base into the candidate first, then run `<G>\Scripts\python.exe scripts/run_test_gate.py --label bf-1008-d --receipt logs/gates/bf-1008-d.receipt.json`. Do not pass `--workers`.
   - A red in a section 7 file is a hard stop for the Architect.
   - Any other red is triaged under the Gate workers order.

## 9. Review (one round, `git diff --cached`, after the Builder stops)

The Copilot Diff Reviewer (`gpt-6.1-sol`), briefed with these properties:
1. **The index holds exactly the seven section 4 paths.**
2. **`pyproject.toml` changes only by P-S8-1.** The cryptography floor (`:60`), the Pillow floor (`:77`) and every other line are unchanged.
3. **`.github/dependabot.yml` changes only by P-G-1.** The uv entry has no `ignore` key; the npm entries are untouched; the header comment (`:1-8`) is unchanged.
4. **`uv.lock`:**
   - its LF sha256 equals `a51d2e47fb5f025d81eee3e8e0d5fe2330a2fca035f1d8c4dd3514ee0fa39bf4`;
   - the diff script, run between `git show HEAD:uv.lock` and the index copy, prints 6.2's three lines;
   - every hunk lies in the aiohttp or yarl block or the two root lines.
5. **Consumers that must accept the change:**
   - `tests/test_bf1008_dependabot_config.py:140-152,277-285`: the pairing check, unchanged and green;
   - `discord_adapter.py:72-125,183-217,251-279`, through discord.py 2.7.1;
   - CI's `uv sync --locked` under uv 0.10.9 (`ci.yml:54,61,169,172`), unchanged.

   Check each against D4's list.
6. **Trackers:**
   - ASCII, apart from the era heading;
   - the counts read 49 = 0/13/21/15;
   - the hashes match section 3;
   - each compatibility sentence claims no more than D4 and the probe outputs show;
   - no banned substring or status word (section 4);
   - `gen_ad_ledger.py --check` passes.

**Stop rule.**
- The lock is determined by the oracle. A lock finding is either "differs from section 3", which is a hard stop for the Architect rather than a repair, or it is out of scope.
- A finding about a changed behaviour:
  - if it names an adapter or discord.py call that aiohttp 3.14.4 breaks, with release-note or run evidence, it is a hard stop for the Architect;
  - if it shows tracker text claiming more than was verified, it is a tracker repair.
- A finding that asks for a new test, a CI extra or a `src/` change goes to the follow-up issue.
- A tracker repair gets a delta review of that text only.
- Convergence and the round-three brake (`.github/agents/orchestrator.agent.md`, Review Rounds and Progress) apply unchanged. One round is expected.

## 10. PR body (one PR; #1881 stays open)

- `Refs #1881` (never a closing keyword). BF-1008 batch D of 8. #1885 is not merged; it still carries filelock (batch E) and is handled after E.
- Base and head SHAs; `uv 0.10.9 (f675560f3 2026-03-06)` and the uv binary's path.
- Hashes: `pyproject.toml` and `uv.lock` before and after, each compared with section 3, and `T_review` equal to `HEAD^{tree}`.
- LOCK-S8's command and output verbatim, the diff-script output, and the yank check (`checked 2; yanked or unknown 0`).
- The mutation rows' failing lines.
- Both scratch venvs: paths, sync commands, `python -VV`, and the step 1 and step 2 output lines. Also which control was used.
- The probe: its sha256 (`acd5d0caadb658cf861760d5c72c2a67e5f987aa8f754625386f8c72fe6b095c`); the control and candidate outputs side by side; the four mutant results; the report-only warning lines.
- The discord files' results under Dv and the control, the Builder files under G, and the preflight's `probos import:` line.
- The gate: command, receipt path and totals (passed, failed, skipped, workers, `workers_lost`) at the head SHA.
- The review: rounds, findings with severity and reach, and `Size findings: <n>`.
- Expected alerts cleared: 49 (0 critical, 13 high, 21 medium, 15 low), counted after the merge.
- **Captain action after the merge:** stop the vessel, `git pull` in `D:\ProbOS`, and run `uv sync --frozen --inexact --group dev` plus the extras he uses, then restart.
  - `--inexact` keeps what is already installed. If `.venv` has aiohttp 3.12.15 now, a sync without `--extra discord` leaves it there, and agents' `run_python` scripts can still import it.
  - So: sync with `--extra discord` if he uses the Discord adapter; otherwise run `uv pip uninstall aiohttp discord.py` in `.venv`.
  - The choice of the discord extra is his.

## 11. What this does not change

- `ci.yml` (both `uv sync` lines and the uv pin), `tests/test_ci_shards.py`, and `tests/test_bf1008_dependabot_config.py`.
- `src/`, including `discord_adapter.py:79`'s install hint `uv add 'discord.py>=2.0'` (recorded for the follow-up issue).
- Every other `pyproject.toml` line, batch C's tracker entries and floor, and every package of batches E to H.
- `ui/` and `desktop/` and their lockfiles, `docker/`, and alert dismissal states.

## 12. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2) and the regenerated ledger pair.
- `docs/development/roadmap.md`: no row (tracked as a GitHub issue, as in batches A to C).
- GitHub (orchestrator, after the merge):
  - a #1881 comment with batch D's results and the alert count;
  - a note on the follow-up issue covering three items: the discord-extra CI job with a `DiscordAdapter` gateway test, the adapter's install hint, and any report-only discord file.

## 13. Acceptance criteria

1. `pyproject.toml` differs from the base by P-S8-1 only, and `.github/dependabot.yml` by P-G-1 only.
2. The lock matches section 3:
   - exactly aiohttp and yarl move;
   - `uv lock --check` passes;
   - the hash is `a51d2e47fb5f025d81eee3e8e0d5fe2330a2fca035f1d8c4dd3514ee0fa39bf4`;
   - there is no `warning:` line;
   - the yank check reports `yanked or unknown 0`.
3. The Builder checks are green, and both mutation rows fail as section 7 says.
4. Dv reads `3.14.4 1.25.1 2.7.1`, and G has no aiohttp.
5. The probe prints `PROBE OK` under the candidate and the control, and every mutant fails.
6. No discord file fails under the candidate where it passes under the control.
7. The preflight names the materialized gate tree.
8. One review round, with findings handled under section 9.
9. One canonical gate under G is green, with its receipt.
10. `gen_ad_ledger.py --check` passes.
11. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-11-29, worktree `D:\ProbOS-worktrees\bf1008b` at `b43071fb`; `src/`, `tests/`, `.github/` equal main `acdf6f3f`; pyproject and lock read from `G:\tmp\lockrepro-c3`)

```
Read G:\tmp\lockrepro-c3\pyproject.toml 108-111: discord = [ "discord.py>=2.0", "aiohttp>=3.9,<3.13",   # discord.py 2.x incompatible ... ]
  :60 cryptography>=50.0.2 (batch C); :77 pillow>=13.0.0 (batch B); :112-114 slack = [ "slack-sdk>=3.21,<4" ]
Grep G:\tmp\lockrepro-c3\uv.lock: 23-24 aiohttp 3.12.15 (deps incl. yarl :33); 859-865 discord-py 2.7.1 deps aiohttp, audioop-lts;
  4533-4534 yarl 1.23.0; 2867 { name = "aiohttp", marker = "extra == 'discord'", specifier = ">=3.9,<3.13" }; 2874 discord-py ">=2.0"
Read .github/dependabot.yml 16-27 (uv-security group; ignore block 21-26)
Read tests/test_bf1008_dependabot_config.py 45, 119-152 (aiohttp_cap, aiohttp_ignore_problem: cap None + no rule -> None),
  104-105 (empty ignore is a key problem), 277-285, 288-305 (floored-without-a-rule, stale-rule)
Grep .github/workflows/ci.yml 54,169 version "0.10.9"; 61,172 uv sync --locked --group dev --extra discovery --extra browser
Read tests/test_ci_shards.py 1594 (asserts the shard uv sync line)
Read src/probos/channels/discord_adapter.py 72-96 (import discord, Intents, Client), 79 uv add hint, 125 start, 183-217 teardown and
  _HTTPClient__session fallback; Grep 251-279 get_channel, send, change_presence, Activity, Message
Read src/probos/channels/slack_client.py 1-24 (aiohttp in the docstring at :5; import httpx at :24)
Grep tests/test_ad472_channel_adapters.py 172 pytest.importorskip("discord"); bf914 130,371 stub discord module
Grep scripts/gen_ad_ledger.py 126-132 (status patterns, IGNORECASE; OPEN last)
Grep PROGRESS.md 3 (batch B headline); DECISIONS.md 11 era heading, 13 batch B heading (C inserts above at its build)
git ls-files --eol: pyproject, dependabot.yml, PROGRESS, DECISIONS, the dependabot test i/lf w/crlf; uv.lock i/lf w/lf
alerts.tsv (session copy next/d1881/alerts.tsv) aiohttp rows: 49; first patched 3.13.3 x8, 3.13.4 x10, 3.14.0 x3, 3.14.1 x8,
  3.14.2 x2, 3.14.3 x1, 3.14.4 x17; high 13, low 15, medium 21; highest ranges "<= 3.14.3" and ">= 2.0.0, < 3.14.4"
  multidict row 101: first patched 6.9.1, already the locked version
Probe outputs next/d1881/probe-aiohttp-3.14.4_normal.txt (PROBE OK), -3.12.15_control.txt (PROBE OK),
  -3.14.4_mutant_{no-hello,no-ack,no-resume,bad-zlib}.txt (PROBE FAILED or failing state)
pr-1885.json: lists aiohttp 3.12.15 -> 3.14.4 among its updates; yarl not listed
PyPI JSON: discord.py 2.7.1 requires_dist "aiohttp<4,>=3.7.4", yanked false; aiohttp latest 3.14.5 (yanked false);
  aiohttp 3.14.4 yanked false, requires yarl<2.0,>=1.25.1, cp312 win_amd64 and manylinux x86_64 wheels
docs.aiohttp.org changes: 3.13.0 no removals or deprecations; 3.14.0 and 3.14.4 items as in D4; 3.14.5 RSV1 control-frame item only
discord.py v2.7.1 source (raw GitHub): http.py ws_connect(compress=0 default; ClientWSTimeout; ws_response_class=DiscordClientWebSocketResponse;
  TCPConnector(limit=0); DummyCookieJar; hdrs.WEBSOCKET); gateway.py DiscordClientWebSocketResponse(aiohttp.ClientWebSocketResponse); voice compress=15
```

## 15. Absence Verified (2026-11-29)

```
CLAIM: src/ imports aiohttp nowhere
RUN:   Grep aiohttp src/
FOUND: src/probos/channels/slack_client.py:5 (docstring only)
HOLDS: yes

CLAIM: tests/ import neither aiohttp nor ClientWebSocketResponse
RUN:   Grep aiohttp tests/; Grep ClientWebSocketResponse|_HTTPClient__session src/ tests/
FOUND: string uses only (ad1346 census :160, ad1322 banned names :328, code_validator source text :98-101, the dependabot test);
       discord_adapter.py:206 and test_discord_adapter.py:133 (_HTTPClient__session, a discord.py attribute)
HOLDS: yes

CLAIM: in the lock, only discord-py and probos's discord extra depend on aiohttp
RUN:   Grep '\{ name = "(aiohttp|yarl)"' G:\tmp\lockrepro-c3\uv.lock
FOUND: 33 (aiohttp -> yarl), 863 (discord-py), 2846 and 2867 (probos discord extra)
HOLDS: yes -- no uv tree needed

CLAIM: the slack path does not reach aiohttp
RUN:   Grep 'import slack_sdk|from slack_sdk' src/; Read uv.lock 4048-4053
FOUND: no import; slack-sdk 3.41.0 lists no dependencies
HOLDS: yes

CLAIM: discord.py 2.7.1 uses none of aiohttp 3.14.4's changed internals (set_parser, the writer proxy)
RUN:   WebFetch of http.py and gateway.py at v2.7.1 (summarised, not grepped)
FOUND: aiohttp.hdrs.WEBSOCKET is the only internal named; no _reader, set_parser or client_ws reference
HOLDS: as far as the fetched summary goes; the probe is the runtime check
```

## 16. Prior Art and Blind Spots

- **Prior art:** this is dependency maintenance, so I limited the review to vendor sources: aiohttp's changelog, PyPI JSON, and discord.py 2.7.1's source. One web search for a reported discord.py and aiohttp 3.13 incompatibility found none. I did not consult `docs/research/reference-projects.md`, which is for new capability work.
- **Blind spots covered:**
  - installs that skip the lock (D2, both floors);
  - the stale ignore rule, and splitting the commit (D3, mutation rows);
  - the voice socket's permessage-deflate (D1);
  - `BasicAuth` deprecation through proxies (D4);
  - CI never loading aiohttp (D5);
  - a vessel `.venv` that keeps 3.12.15 under `--inexact` (Captain action);
  - test files that behave differently once discord.py is installed (section 7).
- **Left to the follow-up issue:**
  - a CI job with the discord extra and a `DiscordAdapter` gateway test;
  - the adapter's teardown fallback after a `bot.close()` timeout;
  - the adapter's install hint at `discord_adapter.py:79`.
