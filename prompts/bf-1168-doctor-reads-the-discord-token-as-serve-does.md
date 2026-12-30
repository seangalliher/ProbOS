# BF-1168: `probos doctor` reads the Discord token as `probos serve` does

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-30; revised after the round 1 review of the candidate
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #1419, second item of its comment `8173356378` (a register: it stays open).
**Dependencies:** none. Ships in one batch with BF-1167. The two share two files, in separate places: `src/probos/__main__.py` (here `:987-988`; there `:1029-1031`) and nothing else under `src/`; there `tests/test_ad1136_discord_end_to_end.py` gains a case, and here it is only run. **Base:** tree `3426c5ed155c7eb0a167852c34cbdf4886d5b9d4`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1168, given by the orchestrator, who claims it on #2173 when the build starts.
**Kind:** three source files, one page, one generated baseline, one new test file, two existing test files. **Size:** 4 edit blocks in `src/`, 1 in `docs/`, 4 in the tests, 2 tracker blocks, 1 generated row, 1 new file of 4 test functions (13 cases).

Design: holds: one method, `DiscordConfig.effective_token()`, holds the rule (environment first, then the configuration), and `serve` and the check both call it, so they cannot give different answers for the same settings and environment.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

`serve` takes the Discord token from `PROBOS_DISCORD_TOKEN` and, when that is empty, from the configuration (`__main__.py:988`). The doctor's check reads the configuration only (`doctor/checks/channel_discord_check.py:44`). With `enabled: true` and the token in the environment, which is what the setup page tells an operator to do, the bot starts and the doctor reports FAIL, "enabled but token is empty".

## 2. Decisions

### 2.1 Is it a defect, and how far does it reach

Yes, on reading; run R1 of section 4 is the probe.

| Question | Answer |
|---|---|
| What `serve` does with a token in the environment | It copies the token into the adapter's settings and starts it (`__main__.py:988-995`). `tests/test_ad1136_discord_end_to_end.py:211-233` pins that the environment wins over the file; no test on base has the token in the environment alone |
| Does the doctor's process see the variable | It sees what `serve` would see when both start from one installation with one ambient environment: `main` loads `.env` before every command (`__main__.py:4588-4594`). The search for `.env` normally starts at the source file's folder and goes up, not at the working folder |
| What the wrong answer costs | A FAIL line, a remedy that names a variable the operator has already set, and a nonzero exit (`doctor/runner.py:165-169`, `:202`). It also hides the two warnings behind it, about who the bot answers (`:57-77`) |
| Is it known | `docs/getting-started/channels.md:68` describes it as a limit. The page changes with the code |
| Another check with the same gap | No other check reads the Discord token. The Slack check reads its own file and not `PROBOS_SLACK_BOT_TOKEN`: section 2.3 |
| Severity | Low (P3), as the register says: a wrong report; the bot works |

### 2.2 The repair

The first version of this contract wrote `serve`'s expression a second time, inside the check. The round 1 review found that this breaks two written rules of `docs/development/engineering-principles.md`: `:25` ("If same logic exists in 2+ places, extract it") and `:107` ("Never read config from raw dicts, environment variables, or ad-hoc YAML parsing"). I had not weighed them. They change the ranking.

| # | Option | Correct and safe | Fit, reversibility, cost |
|---|---|---|---|
| 1 | **Chosen.** A method on the settings model, `DiscordConfig.effective_token()`, called by `serve` and by the check | One rule in one place. `token` keeps what the configuration holds, so no dump or `repr` of the settings gains the environment's value | Meets both rules. One method, two callers, one row in the facade baseline and the test that lists its rows. Reverts as one commit |
| 2 | The same expression in the check, with a recorded exception to the two rules, for one mirror until a third reader comes | The same answer today; nothing keeps the two lines together | The smallest change. The exception would have to be defended by the cost of option 1, and that cost is small |
| 3 | A free function outside the settings models, called by both | One rule in one place | Meets `:25`, but keeps a read of the environment outside the models; moves no baseline |
| 4 | A validator that puts the environment's value in `token` at load | The secret enters every dump of the settings, and masking alone keeps it from the configuration routes (`routers/config.py:234`, `:254`) | Rejected: a wider exposure for a doctor line |
| 5 | `CredentialStore(config).get("discord")` | Another rule: the configuration first, then the environment, values stripped and cached (`credential_store.py:341-419`) | It would change which token `serve` uses |
| 6 | Say in the message that the environment was not read | The report stays wrong | Text only |

**How option 1 meets `:107`.** The method itself reads the environment; its callers no longer do. The settings models are where the environment already overrides configuration: `CognitiveConfig` for `PROBOS_LLM_URL` (`config.py:343`) and `NatsConfig` for `PROBOS_NATS_ENABLED` (`config.py:3715`). This read joins them, under the check that lists such reads (`scripts/check_config_facade.py`). Those two are validators; this is a plain method, because the value is a secret and must stay out of the settings themselves.

**`serve` keeps its behavior.** The expression moves unchanged: `os.environ.get("PROBOS_DISCORD_TOKEN", "") or <the field>`. Nothing is stripped, so a variable of spaces still wins, and an empty variable still gives way to the file. `serve` still copies the result into the adapter's settings.

**What the claim rests on.** `serve` and the check hold a `DiscordConfig` that pydantic validated, so `token` is a string. The doctor's `ctx.config` is what `load_config` returned, or `None` (`doctor/runner.py:65-70`). The old `getattr` with a default also accepted an object without a `token`; the method needs the real model. The existing tests of this check all pass a real `DiscordConfig`.

**The token and the doctor's output.** The results of the Discord check are built from set texts and counts, not from the token. T-1 asserts it for the OK and FAIL results and for the empty allow-list WARN; for the `allow_all_users` WARN it is by reading. This says nothing about an exception raised inside a check: section 2.3.

**What a vessel notices.** With Discord disabled, or the token in the configuration: nothing. With the token in the environment only and `enabled: true`: the FAIL goes, and the check goes on to the allow-lists. With an empty `allowed_user_ids`, as in `config/system.yaml:1128`, the line becomes the WARN "the bot refuses every sender", which was true all along. No new setting.

### 2.3 Out of scope, recorded

- **The runner's text for a check that raises (round 1, F1: P2, by an injected exception only, no regression).** `doctor/runner.py:187-198` logs the exception with `exc_info=True` and prints `f"See logs for traceback: {exc}"`. An exception whose text held a credential would reach the log and the printed output as it is. I found no path by which the Discord check raises one that carries its token, and this item does not change the runner. Smallest repair, as its own item: at that boundary print and log the exception's type and not its text (or mask the text), with a runner test whose check raises an exception that holds a marker value.
- **Slack and Webhook in `serve`.** `__main__.py:1002-1005` and `:1020-1023` have the same shape of line. Each has one reader today, so no logic stands twice; they are not moved here. A second reader of either is the time to give its settings model the same method.
- **The Slack check.** `doctor/checks/channel_slack_check.py:51` reads `channels/slack.yaml` under the home folder, while `serve` reads `PROBOS_SLACK_BOT_TOKEN` and then `channels.slack` of the configuration. The two read different sources, not only a different order, so that is its own item. The orchestrator may add one line to the register.
- `serve --discord` with `enabled: false`: the doctor says "disabled", as the page states.
- A vessel started by a service or another shell can have another environment than the doctor's. The check cannot see it.
- The check does not ask Discord whether the token is valid. As today.

### 2.4 Consumers and tests

| Who | What happens |
|---|---|
| `src/probos/__main__.py:988` (`serve`) | **changes**: it calls the method; the same value for every pair |
| `src/probos/channels/discord_adapter.py:101`, `:143` | no change: it reads `token` of the copy that `serve` filled |
| `doctor/runner.py` | no change; it prints the result and counts a FAIL |
| `routers/config.py:234`, `:254` | no change: the dump holds `token` as the configuration has it, and masks it |
| `scripts/check_config_facade.py` | no change to the script; it finds the new read, so its baseline gains one row |
| `tests/test_ad1270e1_config_facade.py:1658-1675`, `:1851` | **changes**: it lists the baseline's environment rows, and names the number of subprocesses (five become six) |
| `tests/test_ad807_discord_refresh.py:238-245` | **changes**: it expects FAIL with no token, so it must take the variable out of its environment first; its assertion stays |
| `tests/test_ad807_discord_refresh.py:225-234`, `:248-266` and `tests/test_bf914_channel_allow_lists.py:400-419` | no change: disabled, or a token in the settings |
| `docs/getting-started/channels.md:68` | **changes**: it described the defect |

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, `src/probos/config_models/experience.py`, `src/probos/__main__.py`, `src/probos/doctor/checks/channel_discord_check.py`, `docs/getting-started/channels.md`, `docs/development/config-facade-baseline.yaml`, the new test, the two existing tests. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #1419.`

C1's subject: `doctor: read the Discord token as serve does (#1419)`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; any file under `src/` other than the three of Q-1, Q-3 and Q-4 (the first version allowed one file; that limit is lifted for these three only); a changed line in the facade baseline other than the one new row; the token's value in any output of a run.

### Q-1: `src/probos/doctor/checks/channel_discord_check.py` (one block, base `:44-45`)

SEARCH:
```python
        token = getattr(discord_cfg, "token", "")
        if not token:
```
REPLACE:
```python
        # BF-1168 (#1419): the token `probos serve` would use, from the same method.
        token = discord_cfg.effective_token()
        if not token:
```

### Q-2: `docs/getting-started/channels.md` (one block, base `:68`)

SEARCH:
```markdown
`probos doctor` also checks the Discord settings, but it reads only the configuration file. With `enabled: true` it reports an empty token when the token is only in the environment; with `enabled: false`, as in the example above, it reports the channel as disabled.
```
REPLACE:
```markdown
`probos doctor` also checks the Discord settings. It looks for the token where `probos serve` does: in the environment (or `.env`), then in the configuration file. Its Discord line says whether a token was found, not what it is. With `enabled: false`, as in the example above, it reports the channel as disabled.
```

### Q-3: `src/probos/config_models/experience.py` (two blocks, base `:10-12`, `:442`)

SEARCH:
```python
import re
import sys
from pathlib import PureWindowsPath
```
REPLACE:
```python
import os
import re
import sys
from pathlib import PureWindowsPath
```

SEARCH:
```python
    scout_channel_id: int = 0                # Discord channel ID for scout reports (0 = disabled)
```
REPLACE:
```python
    scout_channel_id: int = 0                # Discord channel ID for scout reports (0 = disabled)

    def effective_token(self) -> str:
        """The bot token in use: ``PROBOS_DISCORD_TOKEN`` unless it is empty, else ``token``. Neither is stripped.

        BF-1168 (#1419): a method, not a value set at load, so a dump or ``repr`` of these settings holds only
        what the configuration holds.
        """
        return os.environ.get("PROBOS_DISCORD_TOKEN", "") or self.token
```

The class docstring stays as it is: it is part of the schema digest in the baseline.

### Q-4: `src/probos/__main__.py` (one block, base `:987-988`)

SEARCH:
```python
        discord_cfg = config.channels.discord
        token = os.environ.get("PROBOS_DISCORD_TOKEN", "") or discord_cfg.token
```
REPLACE:
```python
        discord_cfg = config.channels.discord
        token = discord_cfg.effective_token()
```

`import os` stays: other lines of the file use it.

### T-1: new file `tests/test_bf1168_doctor_reads_the_discord_token_as_serve_does.py`

```python
"""BF-1168 (#1419): ``probos doctor`` finds a Discord token wherever ``probos serve`` does.

The contract is ``prompts/bf-1168-doctor-reads-the-discord-token-as-serve-does.md``. Both take the token from
``DiscordConfig.effective_token``: the method alone, then the real check over a real configuration.
``tests/test_ad1136_discord_end_to_end.py`` pins ``serve``'s half.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from probos.config import DiscordConfig, SystemConfig
from probos.doctor.checks.channel_discord_check import _ChannelDiscordCheck
from probos.doctor.protocol import CheckOutcome, CheckResult, DoctorContext

_SECRET = "bf1168-secret-value"
_FILE = "bf1168-file-value "  # the space at its end shows that the value is not stripped


def _environment(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    """Set the variable, or take it out for ``None``."""
    if value is None:
        monkeypatch.delenv("PROBOS_DISCORD_TOKEN", raising=False)
    else:
        monkeypatch.setenv("PROBOS_DISCORD_TOKEN", value)


async def _check(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, in_environment: str | None, in_file: str, users: list[int],
) -> CheckResult:
    """Run the check with Discord enabled and the token where the case puts it."""
    _environment(monkeypatch, in_environment)
    discord = {"enabled": True, "token": in_file, "allowed_user_ids": users}
    config = SystemConfig.model_validate({"channels": {"discord": discord}})
    ctx = DoctorContext(config=config, home_dir=tmp_path, data_dir=tmp_path, config_path=None)
    return await _ChannelDiscordCheck().run(ctx)


@pytest.mark.parametrize(
    ("in_environment", "in_file", "used"),
    [
        (_SECRET, "", _SECRET),
        (None, _FILE, _FILE),
        ("", _FILE, _FILE),
        (_SECRET, _FILE, _SECRET),
        (" ", _FILE, " "),
        (None, "", ""),
    ],
    ids=["environment-alone", "file-alone", "empty-variable", "both", "spaces", "neither"],
)
def test_effective_token_takes_the_environment_then_the_file(
    monkeypatch: pytest.MonkeyPatch, in_environment: str | None, in_file: str, used: str,
) -> None:
    _environment(monkeypatch, in_environment)
    assert DiscordConfig(token=in_file).effective_token() == used


def test_the_environments_token_stays_out_of_the_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """The configuration routes dump these settings, so the dump holds what the configuration holds."""
    _environment(monkeypatch, _SECRET)
    config = SystemConfig.model_validate({"channels": {"discord": {"token": _FILE}}})
    assert config.channels.discord.effective_token() == _SECRET
    assert config.channels.discord.token == _FILE
    assert _SECRET not in repr(config)
    assert _SECRET not in repr(config.model_dump(mode="json"))


@pytest.mark.parametrize(
    ("in_environment", "in_file", "outcome", "phrase"),
    [
        (_SECRET, "", CheckOutcome.OK, "token present"),
        (None, _SECRET, CheckOutcome.OK, "token present"),
        ("", _SECRET, CheckOutcome.OK, "token present"),
        (_SECRET, _SECRET, CheckOutcome.OK, "token present"),
        (None, "", CheckOutcome.FAIL, "token is empty"),
    ],
    ids=["environment-alone", "file-alone", "empty-variable", "both", "neither"],
)
async def test_the_token_is_found_where_serve_finds_it_and_is_not_in_the_result(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    in_environment: str | None, in_file: str, outcome: CheckOutcome, phrase: str,
) -> None:
    result = await _check(monkeypatch, tmp_path, in_environment, in_file, [789])
    assert result.outcome is outcome
    assert phrase in result.message
    assert _SECRET not in repr(result)


async def test_with_the_token_in_the_environment_the_allow_list_is_judged(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    """The warning that the wrong FAIL hid: no user is listed, so the bot answers no one."""
    result = await _check(monkeypatch, tmp_path, _SECRET, "", [])
    assert result.outcome is CheckOutcome.WARN
    assert "refuses every sender" in result.message
    assert _SECRET not in repr(result)
```

### T-2: `tests/test_ad807_discord_refresh.py` (one block: the case with no token takes the variable out)

SEARCH:
```python
async def test_doctor_channel_discord_fail_when_enabled_but_no_token(tmp_path):
    from probos.doctor.checks.channel_discord_check import _ChannelDiscordCheck
    from probos.doctor.protocol import CheckOutcome, DoctorContext
```
REPLACE:
```python
async def test_doctor_channel_discord_fail_when_enabled_but_no_token(monkeypatch: pytest.MonkeyPatch, tmp_path):
    from probos.doctor.checks.channel_discord_check import _ChannelDiscordCheck
    from probos.doctor.protocol import CheckOutcome, DoctorContext

    monkeypatch.delenv("PROBOS_DISCORD_TOKEN", raising=False)  # BF-1168: the check reads it now
```

### T-3: `tests/test_ad1270e1_config_facade.py` (three blocks: the baseline has a fourth environment read; base `:1658`, `:1669-1671`, `:1851`)

SEARCH:
```python
def test_committed_baseline_records_three_env_reads_plus_a_control(
```
REPLACE:
```python
def test_committed_baseline_records_four_env_reads_plus_a_control(
```

SEARCH:
```python
        "XDG_DATA_HOME",
    }
    assert rows["PROBOS_NATS_ENABLED"]["moves"] == ["nats.enabled"]
```
REPLACE:
```python
        "PROBOS_DISCORD_TOKEN",
        "XDG_DATA_HOME",
    }
    # BF-1168 (#1419): DiscordConfig.effective_token is a plain method, so the token reaches no default and no dump.
    assert rows["PROBOS_DISCORD_TOKEN"]["mechanism"] == "module-function"
    assert rows["PROBOS_DISCORD_TOKEN"]["moves"] == []
    assert rows["PROBOS_NATS_ENABLED"]["moves"] == ["nats.enabled"]
```

SEARCH:
```python
    """The one expensive test: the real five-subprocess contract, end to end."""
```
REPLACE:
```python
    """The one expensive test: the real six-subprocess contract, end to end."""
```

**Generated file (C1, after the blocks; not an edit by hand):** `PY -P scripts/check_config_facade.py --update-baseline`, then `PY -P scripts/check_config_facade.py --check`. In `docs/development/config-facade-baseline.yaml` exactly one line is added, between the control's row and `PROBOS_LLM_URL`'s (base `:73-74`), and no other line changes:

```yaml
  - {name: PROBOS_DISCORD_TOKEN, mechanism: module-function, reaches_defaults: false, moves: []}
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1168 (YYYY-MM-DD), #1419 -- `probos doctor` reads the Discord token as `probos serve` does.**
- **Why.** The check read the configuration only, so with the token in the environment it reported FAIL while the bot ran.
- **Change.** `DiscordConfig.effective_token()` holds the rule, `PROBOS_DISCORD_TOKEN` first and then the configuration; `serve` and the check both call it. `serve` behaves as before. The check's result does not hold the token.
- **Reach.** Only with Discord enabled. An empty user allow-list now shows as its own warning, which the FAIL had hidden.
- **Shown by.** `tests/test_bf1168_doctor_reads_the_discord_token_as_serve_does.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1168 -- one method says which Discord token is in use (YYYY-MM-DD, #1419)

**Decision.** `DiscordConfig.effective_token()`: `PROBOS_DISCORD_TOKEN`, then `channels.discord.token`, neither stripped. `probos serve` and the doctor's Discord check both call it.

**Why.** The first version wrote `serve`'s expression a second time in the check. The review held it against two written principles: logic that stands in two places is extracted, and configuration is not read from the environment outside the settings models. The extraction is small, so no exception was recorded.

**A method, not a value set at load.** The settings are dumped by the configuration routes; the environment's token must not enter them.

**Rejected.** The credential store: it reads the configuration before the environment and strips the value, so `serve` could start with another token. **Not moved.** The Slack and Webhook lines of `serve`, which have the same shape and one reader each.

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1168_doctor_reads_the_discord_token_as_serve_does.py -n 0 -q -rf` | 9 failed, 4 passed (section 5) |
| R2 | C1 | the same | 13 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

In R1 the two red cases of the check (`[environment-alone]` and the allow-list case) must fail because the outcome is `FAIL`: they are the probe. If they pass on F0, the item is not a defect: stop, and bring the output to the Architect. The other seven fail because `DiscordConfig` has no `effective_token` there (`AttributeError`); they show the new method, not the defect.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_effective_token_takes_the_environment_then_the_file`, its six cases: `[environment-alone]`, `[file-alone]`, `[empty-variable]`, `[both]`, `[spaces]`, `[neither]` | **red** (6), no method |
| `test_the_environments_token_stays_out_of_the_settings` | **red**, no method |
| `test_the_token_is_found_where_serve_finds_it_and_is_not_in_the_result[environment-alone]` | **red** |
| the same, `[file-alone]` | passes: it pins what stays |
| the same, `[empty-variable]` | passes: it pins what stays |
| the same, `[both]` | passes: it pins what stays |
| the same, `[neither]` | passes: it pins what stays |
| `test_with_the_token_in_the_environment_the_allow_list_is_judged` | **red** |

Four functions, 13 cases: 9 red, 4 green. T-2 and T-3 add no case.

**The seam.** `serve`'s call is held by the existing `tests/test_ad1136_discord_end_to_end.py:211-233`, which runs the real `serve` with a token in both places and reads the one the client got (mutant M7).

**The environment.** Every case sets or removes the variable itself, so a token on the host changes no reading. On a host without the variable T-2's case passes with or without its block; on a host with it, it needs the block.

**Traced by reading:** the check needs only `ctx.config` (`channel_discord_check.py:24-50`); `CheckResult` is a dataclass, so its `repr` holds every field (`doctor/protocol.py:23-37`); a plain method of a pydantic model is in no dump, `repr` or schema; `asyncio_mode` is `auto`.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks. Every mutant runs T-1's file, except M7, which runs `tests/test_ad1136_discord_end_to_end.py`. Files: **X** is `src/probos/config_models/experience.py`, **C** is `src/probos/doctor/checks/channel_discord_check.py`, **S** is `src/probos/__main__.py`. In the Red column "method" is `test_effective_token_takes_the_environment_then_the_file`, "check" is `test_the_token_is_found_where_serve_finds_it_and_is_not_in_the_result`, "the settings case" is `test_the_environments_token_stays_out_of_the_settings`, and "the allow-list case" is `test_with_the_token_in_the_environment_the_allow_list_is_judged`.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | X | `return os.environ.get("PROBOS_DISCORD_TOKEN", "") or self.token` | `return os.environ.get("PROBOS_DISCORD_TOKEN", "")` | method `file-alone`, `empty-variable`; check `file-alone`, `empty-variable` |
| M2 | X | the same line | `return os.environ.get("PROBOS_DISCORD_TOKEN", self.token)` | method `empty-variable`; check `empty-variable` |
| M3 | X | the same line | `return self.token or os.environ.get("PROBOS_DISCORD_TOKEN", "")` | method `both`, `spaces`; the settings case |
| M4 | X | the same line | `return os.environ.get("PROBOS_DISCORD_TOKEN", "").strip() or self.token` | method `spaces` |
| M5 | X | the same line | `self.token = os.environ.get("PROBOS_DISCORD_TOKEN", "") or self.token; return self.token` | the settings case |
| M6 | C | `token = discord_cfg.effective_token()` | `token = discord_cfg.token` | check `environment-alone`; the allow-list case |
| M7 | S | `token = discord_cfg.effective_token()` | `token = discord_cfg.token` | `test_serve_discord_starts_the_adapter_and_answers_a_listed_user` |
| M8 | C | `Channel discord: enabled (token present, ` | `Channel discord: enabled (token present {token}, ` | check `environment-alone`, `file-alone`, `empty-variable`, `both` |
| control | X | `The bot token in use` | `The bot token to use` | none |

Eight mutants and the control; none is slow.

**Campaign of record:** one run, with C1's tree id and the sha256 of X, C, S, T-1's file and `tests/test_ad1136_discord_end_to_end.py`.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the doctor and Discord | `test_bf1168_doctor_reads_the_discord_token_as_serve_does`, `test_ad807_discord_refresh`, `test_bf914_channel_allow_lists`, `test_ad1136_discord_end_to_end` (the real `serve`; it also reads the page), `test_discord_adapter`, `test_ad801_doctor`, `test_ad484_ux_adoption`, `test_ad1137_doctor` |
| G2 settings and censuses | `test_ad1270e1_config_facade`, `test_ad1270e2c_experience_models`, `test_ad1185_config_profiles`, `test_ad1152_agentic_correlation`, `test_ad741_secret_redaction`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_file_write_census`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries`, `test_bf925_guard_names` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

**Census.** The page is named by one test (`tests/test_ad1136_discord_end_to_end.py:412-421`), which reads the command and the example, not the changed line. Tests that read every file under `src/probos` were not opened one by one: recorded, not verified. The broad gate runs them. A change under `src/probos/config_models/` selects the whole suite, by the selector's own list.

**Repository checks:** `compileall`, and with `--check`: `check_config_facade.py`, `check_config_profiles.py`, `gen_config_reference.py`, `check_seam_contracts.py`, `check_architecture_principles.py`, `check_store_registry.py`, and `gen_ad_ledger.py` (C2).

| Generated or declared file | Moves | Why |
|---|---|---|
| `docs/development/config-facade-baseline.yaml` | yes, one row | a new read of the environment under `config_models/` |
| `docs/development/config-reference.md` | no | it is written from fields; no field changes |
| `docs/development/config-profiles.yaml` | no | it declares reads that change a default, in a validator; this one is in a plain method |
| the digest in `tests/test_ad1152_agentic_correlation.py` | no | the default dump does not change |

**Reviewer's checklist (properties to verify).** (a) For a validated `DiscordConfig`, `serve` hands the adapter the same value as before for every pair (unset, empty, spaces or set in the environment; empty or set in the file). (b) No result of the Discord check holds the token, and no dump or `repr` of the settings gains the environment's value. (c) With neither set, the check still fails and names both places. (d) The page says what the code does. (e) Only one line of code under `src/` decides between the variable and the field, apart from the credential store, which has its own rule.

## 8. Pull request paragraph

> **`probos doctor` now finds a Discord token in the environment (#1419).**
>
> BF-1168. `probos serve` reads `PROBOS_DISCORD_TOKEN` first and then the configuration. The doctor read the configuration only, so an operator who followed the setup page and turned Discord on in the configuration saw "token is empty" while the bot ran. The rule now stands in one method of the Discord settings, and both commands call it; `serve` behaves as before. The doctor's Discord line says whether a token was found and does not show it. An empty user allow-list, which that message used to hide, now shows as its own warning. The setup page is updated. Refs #1419.

## 9. Comment for #1419 (after the merge; fill the brackets from the runs)

> The doctor's Discord check (second item of the comment of 2026-12-29) is done.
>
> BF-1168, pull request [number], merge commit [commit]. **Changed:** `serve` and the check now take the token from one method of the Discord settings, `PROBOS_DISCORD_TOKEN` first and then the configuration; `serve` uses the same token as before; the setup page no longer describes the gap. **Proven:** the check finds the token in the environment alone, in the file alone and with an empty variable, still fails with neither, and its result does not hold the value in the cases tested. [2] of the check's [6] cases failed before the change, and each of [8] mutants turned the named test red. **Seen beside it, not changed:** the Slack check reads its own file and not the sources `serve` reads; and when any check raises, the doctor's runner prints and logs the exception's text as it is, which would show a credential if the text held one (no ordinary path in the Discord check does that). This register stays open for its other items.

**The edit of the checklist line.** The line stands in comment `8173356378` of #1419, **not** in the issue body (I searched the body: neither line is there). Edit that comment, this line only, in one edit with BF-1167's:

- `- [ ] **`probos doctor` does not see a Discord token from the environment.**` becomes `- [x] **`probos doctor` does not see a Discord token from the environment.**`.
- After its last sentence (`while `serve` starts normally.`) append: ` **Repaired YYYY-MM-DD by BF-1168, a slice of this issue (pull request #[number], merge commit [commit]).** The check and `serve` take the token from one method.`

## 10. Acceptance criteria

- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows nine paths, and three under `src/`; the facade baseline gains one line and loses none.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from sections 8 and 9, and no tracker block of 3.1, holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request.
- [ ] The line of section 9 is ticked in the comment; #1419 is still open.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`; for `:25` and `:107` of `docs/development/engineering-principles.md`, section 2.2 says how.

**Counts for the build script:** 11 SEARCH/REPLACE blocks (Q-1 one, Q-2 one, Q-3 two, Q-4 one, T-2 one, T-3 three, Q-GK1 one, Q-GK2 one); one new file beside this contract; one generated file (the facade baseline, one line added); date placeholders 2 in the tracker blocks (and 1 in section 9's edit); T-1 4 functions, 13 cases (9 red, 4 green); mutants 8 (M1 to M8), control 1, slow 0.

## 11. What this does not change

Which token `serve` uses and how it starts Discord, the Slack and Webhook lines of `serve`, the Discord adapter, the credential store, the doctor's runner and its other checks, the settings' fields and their defaults, the check's messages, and every other item of #1419.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `3426c5ed155c7eb0a167852c34cbdf4886d5b9d4`; the revision read the same files at `G:\tmp\bld-bf1168`)

| Claim | Evidence |
|---|---|
| The check reads the configuration only, and its remedy names the variable | `doctor/checks/channel_discord_check.py:44-50` |
| `serve`: the variable, then the configuration | `__main__.py:985-999` |
| `.env` is loaded before any command is chosen, from the source folder upward | `__main__.py:4588-4594`; python-dotenv `main.py:356-375` |
| A FAIL makes the exit nonzero; a WARN does not | `doctor/runner.py:165-169`, `:202` |
| A check that raises has its exception's text logged and printed | `doctor/runner.py:187-198` |
| The page describes the gap | `docs/getting-started/channels.md:19-23`, `:68` |
| The existing case that expects FAIL leaves the environment as it is | `tests/test_ad807_discord_refresh.py:237-245` |
| The credential store reads the configuration first, then the environment, and strips both | `credential_store.py:371-389`, `:411-420`; its Discord entry is at `:124-129` |
| The two principles | `docs/development/engineering-principles.md:25`, `:107` |
| Two settings models already read the environment | `config.py:343`, `:3715` |
| The facade check scans `config.py` and `config_models/`, and calls a read in an undecorated function `module-function`, which reaches no default | `scripts/check_config_facade.py:398-404`, `:416-442`, `:1400` |
| The baseline has three reads and a control today | `docs/development/config-facade-baseline.yaml:72-76` |
| A test lists those rows by name | `tests/test_ad1270e1_config_facade.py:1658-1675` |
| The profiles check counts only reads inside validators | `scripts/check_config_profiles.py:447-514` |
| The configuration routes dump the settings and mask secrets | `routers/config.py:234-240`, `:254-256` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No doctor check reads the environment for a token | Grep `os\.environ\|getenv\|credential_store\|CredentialStore` in `src/probos/doctor` | two lines of `runner.py`, for the data directory | yes |
| No other reader of the Discord token decides on the configuration alone | Grep `PROBOS_DISCORD_TOKEN` over the tree | `serve`, the adapter's message, the field's comment, the credential store's entry, this check's remedy, tests, documents | yes, for readers that name the variable; the adapter reads the settings `serve` filled |
| No test clears the variable for every case | Grep `delenv\|setenv\|DISCORD` in `tests/conftest.py` | one `setenv`, of the NATS switch | yes |
| No file of `config_models/` reads the environment or imports `os` on base | Grep `os\.environ\|import os\|\bos\.` in `src/probos/config_models` | nothing | yes |
| The new name is free | Grep `effective_token` in `__main__.py` and `config_models/experience.py`; `effective_[a-z_]+\(self` over `src/probos` | nothing; four other names | yes |
| No test hands this check or `serve` a stand-in for `DiscordConfig` | Grep `_ChannelDiscordCheck`, and `discord=(SimpleNamespace\|MagicMock)` with `channels.*(SimpleNamespace\|MagicMock)`, over `tests/` | the check's tests pass a real `DiscordConfig`; the stand-ins are in the secret masking, Microsoft 365 and channel-list tests, which use neither | yes, for those spellings |

## 15. Prior Art and Blind Spots

No outside search: the question is one expression of this repository and where it stands. AD-807 wrote the check, BF-914 (#1621) added the allow-list warnings, and AD-1136 (#1055) recorded this item and wrote the page's sentence. The pattern for the method is the repository's own: a settings model that knows its environment override (section 2.2).

- **A blind spot of the first version, named.** It compared the options by reach and size, and not against the written principles, although section 10 asked the Builder to verify them.
- **A blind spot of the tests, named.** The check's tests put the token only in the settings, so none could show that the environment was not read. One of them would have changed its result on a host with the variable set.
- **Considered, deferred.** The Slack check's sources, the runner's exception text, and the same method for the Slack and Webhook settings (section 2.3).
