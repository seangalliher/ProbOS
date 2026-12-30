"""AD-1136 (#1055): Discord, end to end -- from the command to a started adapter, and from a message to its reply.

The real ``main``, ``_serve`` and ``DiscordAdapter`` run over a stub discord library, so nothing reaches the network.
The stub refuses what Discord refuses: a message that is empty or over 2,000 characters.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import sys
import textwrap
import threading
from collections.abc import Awaitable, Callable
from itertools import takewhile
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
import yaml

from probos import __main__ as cli
from probos.channels.discord_adapter import DiscordAdapter
from probos.cognitive.scout import ScoutAgent
from probos.config import DiscordConfig, SystemConfig

_ROOT = Path(__file__).resolve().parents[1]
_ADAPTER_LOGGER = "probos.channels.discord_adapter"
_USER, _STRANGER = 7, 42
_ANSWER = "all systems nominal"


# --- the stub library and ship -----------------------------------------------------------------------------------


class _Refused(Exception):
    """Stands in for ``discord.HTTPException``."""


class _Typing:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *_exc: Any) -> bool:
        return False


class _Channel:
    def __init__(self, channel_id: int = 4242, *, refuses: bool = False) -> None:
        self.id = channel_id
        self.refuses = refuses
        self.posted: list[str] = []

    def typing(self) -> _Typing:
        return _Typing()

    async def send(self, content: str) -> None:
        if self.refuses or not content.strip() or len(content) > 2000:
            raise _Refused("400 Bad Request")
        self.posted.append(content)


class _Intents:
    message_content = False

    @classmethod
    def default(cls) -> _Intents:
        return cls()


class _Client:
    """The part of ``discord.Client`` the adapter uses. ``get_channel`` knows server channels only: discord.py does
    not cache the channel of a direct message it receives."""

    def __init__(self, intents: _Intents) -> None:
        self.intents = intents
        self.user = SimpleNamespace(
            id=1, name="probos", bot=True, mentioned_in=lambda message: "<@1>" in message.content,
        )
        self.handlers: dict[str, Any] = {}
        self.servers: dict[int, _Channel] = {}
        self.token: str | None = None
        self.ended = False

    def event(self, handler: Any) -> Any:
        self.handlers[handler.__name__] = handler
        return handler

    def get_channel(self, channel_id: int) -> _Channel | None:
        return self.servers.get(channel_id)

    async def start(self, token: str) -> None:
        self.token = token
        await asyncio.Event().wait()  # connected until the adapter stops

    def is_closed(self) -> bool:
        return self.ended

    async def close(self) -> None:
        self.ended = True


def _library(monkeypatch: pytest.MonkeyPatch) -> list[_Client]:
    """Put a stub discord module in place; return the list its clients are added to."""
    made: list[_Client] = []

    def _client(*, intents: _Intents) -> _Client:
        made.append(_Client(intents))
        return made[-1]

    stub = ModuleType("discord")
    vars(stub).update(Intents=_Intents, Client=_client)
    monkeypatch.setitem(sys.modules, "discord", stub)
    return made


class _Ship:
    """The runtime members the adapter, the shell and ``_serve`` reach."""

    self_mod_pipeline = None

    def __init__(self, reply: str | Exception = _ANSWER) -> None:
        self.reply = reply
        self.pairing_service: Any = None  # the production state
        self.task_scheduler = SimpleNamespace(_channel_adapters=[])
        self.heard: list[str] = []
        self.stopped = False

    async def process_natural_language(self, text: str, **_kwargs: Any) -> dict[str, Any]:
        self.heard.append(text)
        if isinstance(self.reply, Exception):
            raise self.reply
        return {"response": self.reply}

    async def stop(self) -> None:
        self.stopped = True


def _message(channel: _Channel, content: str, author: int = _USER, *, bot: bool = False) -> SimpleNamespace:
    sender = SimpleNamespace(id=author, bot=bot, display_name=f"sender-{author}")
    return SimpleNamespace(channel=channel, content=content, author=sender)


def _connected(
    monkeypatch: pytest.MonkeyPatch, ship: _Ship, **settings: Any,
) -> tuple[DiscordAdapter, Callable[[Any], Awaitable[None]], _Channel]:
    """The adapter and its real ``on_message``, over a client that knows one server channel."""
    _library(monkeypatch)
    config = DiscordConfig(enabled=True, token="t", allowed_user_ids=[_USER], **settings)
    adapter = DiscordAdapter(ship, config)
    client, channel = _Client(_Intents()), _Channel()
    client.servers[channel.id] = channel
    adapter._bot = client
    adapter._setup_event_handlers()
    return adapter, client.handlers["on_message"], channel


# --- from the command to a started adapter -----------------------------------------------------------------------


def _run_serve(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    options: list[str],
    config: SystemConfig,
    conversation: Callable[[_Ship], Awaitable[None]] | None = None,
) -> _Ship:
    """Run the real ``main`` and ``_serve`` on ``probos serve``; ``conversation`` runs while the server serves.

    The runtime, web server, browser and ``os._exit`` are replaced.
    """
    ship, served, exits = _Ship(), [], []

    class _Server:
        def __init__(self, _config: Any) -> None:
            self.should_exit = False

        async def serve(self) -> None:
            await asyncio.sleep(0)  # the adapter's connection task begins
            served.append(True)
            if conversation is not None:
                await conversation(ship)

    async def _boot(_path: Any, _fresh: Any, _data: Any, console: Any, verbose: bool = False) -> tuple[Any, Any, Any]:
        return ship, config, console

    monkeypatch.setenv("COLUMNS", "200")
    monkeypatch.setenv("PROBOS_SKIP_EPISODIC_HEALTH_CHECK", "1")
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(asyncio, "set_event_loop_policy", lambda policy: None)  # main sets one on Windows
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)  # stop() replaces it; this puts it back
    monkeypatch.setattr(cli, "_boot_runtime", _boot)
    monkeypatch.setattr("probos.api.create_app", lambda runtime: None)
    monkeypatch.setattr("uvicorn.Config", lambda *args, **kwargs: None)
    monkeypatch.setattr("uvicorn.Server", _Server)
    monkeypatch.setattr("webbrowser.open", lambda *args, **kwargs: True)
    monkeypatch.setattr(os, "_exit", exits.append)
    monkeypatch.setattr("sys.argv", ["probos", "--data-dir", str(tmp_path / "data"), "serve", *options])
    cli.main()
    assert served == [True], "the server ran"
    assert exits == [0] and ship.stopped, "_serve ran to its end"
    return ship


def _config(**discord: Any) -> SystemConfig:
    return SystemConfig.model_validate({"channels": {"discord": {"allowed_user_ids": [_USER], **discord}}})


def test_serve_discord_starts_the_adapter_and_answers_a_listed_user(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """The documented command, with Discord off in the config: a listed user is answered, a stranger is not."""
    made = _library(monkeypatch)
    monkeypatch.setenv("PROBOS_DISCORD_TOKEN", "token-from-env")
    channel = _Channel()
    adapters: list[Any] = []

    async def _conversation(ship: _Ship) -> None:
        adapters.extend(ship.task_scheduler._channel_adapters)
        made[0].servers[channel.id] = channel
        await made[0].handlers["on_message"](_message(channel, "let me in", _STRANGER))
        await made[0].handlers["on_message"](_message(channel, "status report"))

    ship = _run_serve(
        monkeypatch, tmp_path, ["--discord"], _config(enabled=False, token="token-from-file"), _conversation,
    )
    assert "Discord bot adapter started" in capsys.readouterr().out
    assert [client.token for client in made] == ["token-from-env"]
    assert [type(adapter) for adapter in adapters] == [DiscordAdapter]
    assert ship.heard == ["status report"]
    assert channel.posted == [_ANSWER]


@pytest.mark.parametrize(
    ("options", "discord", "library", "clients", "line"),
    [
        ([], {"enabled": True, "token": "t"}, True, 1, "Discord bot adapter started"),
        ([], {"enabled": False, "token": "t"}, True, 0, None),
        (["--discord"], {"token": ""}, True, 0, "Discord enabled but no token set"),
        (["--discord"], {"token": "t"}, False, 0, "Discord adapter failed"),
    ],
    ids=["config-alone", "not-asked-for", "no-token", "no-library"],
)
def test_serve_says_whether_discord_started(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str],
    options: list[str], discord: dict[str, Any], library: bool, clients: int, line: str | None,
) -> None:
    """Whatever happens to Discord, the ship serves."""
    made = _library(monkeypatch)
    if not library:
        monkeypatch.setitem(sys.modules, "discord", None)  # `import discord` raises ImportError
    monkeypatch.delenv("PROBOS_DISCORD_TOKEN", raising=False)
    _run_serve(monkeypatch, tmp_path, options, _config(**discord))
    out = capsys.readouterr().out
    assert len(made) == clients
    if line is None:
        assert "Discord" not in out
    else:
        assert line in out


def test_the_scouts_digest_reaches_the_channel_the_config_names(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """BF-1167 (#1419): the adapter ``serve`` starts is the one the scout finds, up to the channel's own ``send``."""
    made = _library(monkeypatch)
    monkeypatch.delenv("PROBOS_DISCORD_TOKEN", raising=False)
    channel = _Channel()
    config = _config(enabled=True, token="t", scout_channel_id=channel.id)

    async def _deliver_a_digest(ship: Any) -> None:
        ship.config = config
        made[0].servers[channel.id] = channel
        await ScoutAgent(agent_id="scout-1167", runtime=ship)._deliver_discord([], "2026-12-30")

    _run_serve(monkeypatch, tmp_path, [], config, _deliver_a_digest)
    assert len(channel.posted) == 1
    assert channel.posted[0].startswith("**ProbOS Scout Report -- 2026-12-30**")


# --- from a message to its reply ---------------------------------------------------------------------------------


async def test_a_direct_message_is_answered_where_it_was_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    ship = _Ship()
    _adapter, on_message, server = _connected(monkeypatch, ship)
    direct = _Channel(9001)  # the client does not know it
    await on_message(_message(direct, "status report"))
    assert ship.heard == ["status report"]
    assert direct.posted == [_ANSWER]
    assert server.posted == []


async def test_a_bot_and_an_unlisted_channel_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    ship = _Ship()
    _adapter, on_message, channel = _connected(monkeypatch, ship, allowed_channel_ids=[4242])
    elsewhere = _Channel(5)
    await on_message(_message(channel, "status report", bot=True))
    await on_message(_message(elsewhere, "status report"))
    assert ship.heard == channel.posted == elsewhere.posted == []

    await on_message(_message(channel, "status report"))
    assert channel.posted == [_ANSWER], "control: a listed user in the listed channel is answered"


@pytest.mark.parametrize(
    ("content", "settings", "follow_up"),
    [
        ("", {}, "status report"),
        (" \n\t ", {}, "status report"),
        ("<@1> ", {"mention_required": True}, "<@1> status report"),
    ],
    ids=["no-content", "whitespace", "mention-alone"],
)
async def test_a_message_without_text_is_dropped_and_the_next_is_answered(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
    content: str, settings: dict[str, Any], follow_up: str,
) -> None:
    ship = _Ship()
    _adapter, on_message, channel = _connected(monkeypatch, ship, **settings)
    with caplog.at_level(logging.INFO, logger="probos.channels"):
        await on_message(_message(channel, content))
    assert ship.heard == channel.posted == []
    assert [record for record in caplog.records if record.name.startswith("probos.channels")] == []

    await on_message(_message(channel, follow_up))
    assert ship.heard == ["status report"]
    assert channel.posted == [_ANSWER]


async def test_the_command_mark_alone_gets_the_shells_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real slash dispatcher and shell answer it; no model turn runs."""
    ship = _Ship()
    _adapter, on_message, channel = _connected(monkeypatch, ship)
    await on_message(_message(channel, "!"))
    assert ship.heard == []
    assert len(channel.posted) == 1
    assert "Unknown command: /" in channel.posted[0]


async def test_long_text_reaches_the_ship_whole_and_a_long_answer_is_split(monkeypatch: pytest.MonkeyPatch) -> None:
    text, answer = "a" * 4000, "word " * 900
    ship = _Ship(answer)
    _adapter, on_message, channel = _connected(monkeypatch, ship)
    await on_message(_message(channel, text))
    assert ship.heard == [text]
    assert len(channel.posted) == 3
    assert "".join(channel.posted) == answer


async def test_a_blank_reply_is_answered_in_words(monkeypatch: pytest.MonkeyPatch) -> None:
    ship = _Ship(" \n")
    _adapter, on_message, channel = _connected(monkeypatch, ship)
    await on_message(_message(channel, "status report"))
    assert ship.heard == ["status report"]
    assert channel.posted == ["(Empty response)"]


async def test_a_blank_piece_of_a_long_answer_is_left_out(monkeypatch: pytest.MonkeyPatch) -> None:
    _adapter, on_message, channel = _connected(monkeypatch, _Ship("a" * 2000 + "\n"))
    await on_message(_message(channel, "status report"))
    assert channel.posted == ["a" * 2000]


async def test_nothing_follows_the_pairing_instructions(monkeypatch: pytest.MonkeyPatch) -> None:
    """``handle_message`` returns "" once the instructions are out. No boot wires a pairing service today."""

    async def _request_pairing(*, channel: str, raw_id: str) -> str:
        return "ABC123"

    ship = _Ship()
    ship.pairing_service = SimpleNamespace(resolve_did=lambda channel, raw_id: None, request_pairing=_request_pairing)
    _adapter, on_message, channel = _connected(monkeypatch, ship)
    await on_message(_message(channel, "status report"))
    assert ship.heard == []
    assert len(channel.posted) == 1, channel.posted
    assert "probos pairing approve discord ABC123" in channel.posted[0]


async def test_a_blank_scheduled_delivery_posts_nothing_and_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    adapter, _on_message, channel = _connected(monkeypatch, _Ship())
    with caplog.at_level(logging.WARNING, logger=_ADAPTER_LOGGER):
        await adapter.send_response("4242", " \n")
    assert channel.posted == []
    lines = [record.getMessage() for record in caplog.records if record.name == _ADAPTER_LOGGER]
    assert len(lines) == 1 and "channel 4242 was blank" in lines[0], lines

    await adapter.send_response("4242", "the report")
    assert channel.posted == ["the report"], "control: a delivery with text is posted"


@pytest.mark.parametrize(
    ("failure", "told", "errors"),
    [
        (RuntimeError("a detail of the ship"), "Processing error: RuntimeError", 1),
        (asyncio.TimeoutError(), "Request timed out \u2014 try a simpler query.", 0),
    ],
    ids=["failure", "timeout"],
)
async def test_a_turn_that_fails_is_reported_without_its_detail(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: Exception, told: str, errors: int,
) -> None:
    _adapter, on_message, channel = _connected(monkeypatch, _Ship(failure))
    with caplog.at_level(logging.WARNING, logger=_ADAPTER_LOGGER):
        await on_message(_message(channel, "status report"))
    assert channel.posted == [told]
    assert len([record for record in caplog.records if record.name == _ADAPTER_LOGGER]) == errors


async def test_a_channel_that_refuses_the_answer_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    ship = _Ship()
    _adapter, on_message, channel = _connected(monkeypatch, ship)
    channel.refuses = True
    with caplog.at_level(logging.ERROR, logger=_ADAPTER_LOGGER), contextlib.suppress(_Refused):
        await on_message(_message(channel, "status report"))
    assert ship.heard == ["status report"]
    assert channel.posted == []
    lines = [record.getMessage() for record in caplog.records if record.name == _ADAPTER_LOGGER]
    assert len(lines) == 1 and "Discord message processing failed" in lines[0], lines


# --- the page ----------------------------------------------------------------------------------------------------


def test_the_setup_page_shows_the_command_and_a_configuration_that_loads() -> None:
    page = (_ROOT / "docs" / "getting-started" / "channels.md").read_text(encoding="utf-8").splitlines()
    assert "    probos serve --discord" in page
    assert "getting-started/channels.md" in (_ROOT / "mkdocs.yml").read_text(encoding="utf-8")

    block = takewhile(lambda line: line.startswith("    "), page[page.index("    channels:"):])
    section = yaml.safe_load(textwrap.dedent("\n".join(block)))["channels"]["discord"]
    assert set(section) <= set(DiscordConfig.model_fields), "every field the page names exists"
    loaded = DiscordConfig(**section)
    assert len(loaded.allowed_user_ids) == 1 and loaded.allow_all_users is False
