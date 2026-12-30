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
