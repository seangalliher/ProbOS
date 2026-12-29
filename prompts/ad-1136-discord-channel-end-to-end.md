# AD-1136 -- Discord, end to end: one command starts it, and every answer reaches its sender

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Opus 5.6), 2026-12-28 (mutation table)
**Prose repaired by:** the orchestrator, 2026-12-28 (review round 1, F1 and F2: step 2 and the `probos doctor` sentence of the page; nothing else changed)

**Status:** ready to build. **Issue:** #1055; this slice ends it. **Number:** AD-1136, as the issue gives it. No number was allocated for this contract.
**Dependencies:** none.
**Base:** `G:\tmp\arch-oracle-main`, main `655eb42e4`. Line numbers are readings of that tree; the blocks go by text.
**Size:** 1 product file, 1 new test file (20 cases), 1 existing test file, 1 new page, 4 one-line doc edits, the trackers and the ledger pair. No file of AD-1333 slice 2 is touched.
**Not run.** No test, probe or mutant was run for this contract. Each "red before" and mutant result is read from the code; your run is the first measurement.

## 1. Problem

`probos serve --discord` exists (`__main__.py:4893`, `:985`) and the user allow-list fails closed (BF-914). Four things keep #1055 open:

1. **A direct message to the bot gets no answer.** `on_message` answers through `send_response`, which looks the channel up by id (`discord_adapter.py:251`). discord.py 2.7.1 builds the channel of a received direct message without caching it, so the lookup returns None. The turn runs, a "not found" line is logged, and the sender hears nothing.
2. **A blank answer becomes an error.** Discord refuses an empty message (error 50006). An answer that is only whitespace, or a long answer whose last piece is, makes `channel.send` raise, and the sender is told "Processing error: HTTPException". `handle_message` returning `""` does the same after the pairing instructions.
3. **No test goes from the flag to an answer**, and none sends the adapter a malformed message.
4. **No page tells an operator how to set it up**, and `README.md:32` advertises DM pairing and four adapters that nothing in `src/` constructs.

## 2. Decisions

**2.1 The start block stays in `_serve`; nothing is extracted.** The point of an extraction was a test from the flag to a started adapter. T-1 gets that without one: it runs the real `main` on `serve --discord`, and so the real `_serve`, with the runtime, web server, browser and `os._exit` replaced. A test of an extracted function would stop at a seam this one crosses. The refusals (no token, no library, not asked) go through the same route. *Rejected:* `_start_discord_adapter(runtime, config, console, *, requested)`: moves 15 working lines and enables no test. *Rejected:* a second gateway process: `serve` already holds the runtime.

**2.2 What a blank answer becomes.**

- `""` from `handle_message`: nothing is posted. It means nothing is owed.
- Only whitespace: `(Empty response)`, the text `extract_response_text` already gives an empty answer. Silence would look like a lost message.
- A blank piece of a split answer: left out.
- A blank `send_response` (a scheduled delivery): nothing is posted, one WARNING.

**The 2,000-character limit** is already met by `split_for_wire` (BF-802). No change; T-1 shows it from message to posts.

**2.3 The answer goes to the message's own channel.** `on_message` posts on `message.channel`. `send_response` keeps the lookup by id, which scheduled deliveries need. *Rejected:* `fetch_channel` on a miss: a network call for an object already in hand.

**2.4 The shutdown-test flake is a defect of the test, and is repaired (T-2).** `test_stop_returns_despite_hanging_close` allows 5.0 s for a nominal 2.1 s, and a busy CI runner took 6.9 s. The property is that a `close()` that never returns does not hold `stop()`. The bound becomes 60 s against a `close()` of 999 s: "a margin far from the property under test" (`engineering-principles.md:56`), so no `process_timing` mark. `stop()` does not change.

**2.5 The documented command** is `probos serve --discord`, in `docs/getting-started/channels.md`, with its nav line in `mkdocs.yml`. No config field is added, so `config-reference.md` does not move.

**2.6 Pairing is not delivered here.** The acceptance asks for "per-user/allowlist auth", and the allow-list is that. The Deliverable text also names pairing. Nothing wires a pairing service, and #1419 (F-4 of its #1132 list) keeps that. The ending comment says so.

**Authority.** No control is weakened: the allow-list, the pairing gate and the blocked commands are untouched. A live check needs the Captain's bot token and is not part of the acceptance.

## 3. Return-path table

| # | The message | The sender receives | Logged | Shown by |
|---|---|---|---|---|
| 1 | from a listed user, in a server channel | the answer | nothing added | T-1 `test_serve_discord_...` |
| 2 | from a listed user, as a direct message | the answer, in that conversation | nothing added | T-1 `test_a_direct_message_...` |
| 3 | from a user who is not listed | nothing | one WARNING per sender, without the text | T-1 `test_serve_discord_...`; `test_bf914` N1 to N3 |
| 4 | from another bot, or in a channel that is not listed | nothing | nothing | T-1 `test_a_bot_and_...` |
| 5 | no text (an attachment or sticker alone), only whitespace, or only the bot's mention | nothing | nothing | T-1 `test_a_message_without_text_...` |
| 6 | the command mark alone (`!`) | the shell's "Unknown command: /" hint | nothing added | T-1 `test_the_command_mark_...` |
| 7 | very long text | the answer; the ship gets the text whole | nothing added | T-1 `test_long_text_...` |
| 8 | its answer is over 2,000 characters | several messages that join to the answer | nothing added | T-1 `test_long_text_...` |
| 9 | its answer is only whitespace | `(Empty response)` | nothing added | T-1 `test_a_blank_reply_...` |
| 10 | its answer ends in a blank piece | the other pieces | nothing added | T-1 `test_a_blank_piece_...` |
| 11 | the ship's turn raises | "Processing error: " and the class name | one ERROR | T-1 `test_a_turn_that_fails_...` |
| 12 | the ship's turn times out | "Request timed out" and a hint | nothing | T-1 `test_a_turn_that_fails_...` |
| 13 | Discord refuses the answer and the error notice | nothing | one ERROR from the adapter | T-1 `test_a_channel_that_refuses_...` |
| 14 | from an unpaired sender, were pairing wired | the pairing instructions, once | nothing added | T-1 `test_nothing_follows_...` |
| 15 | as 14, but the instructions fail | nothing | one ERROR | `test_ad807` |

Rows 14 and 15 are not reachable in a standard boot. A blank scheduled delivery answers no message: nothing is posted and one WARNING is logged (T-1 `test_a_blank_scheduled_...`).

**Limit.** A turn still running when the ship stops was dropped in silence. It now tries to post on a stopping client, and a failure there is logged as in row 13.

## 4. Operation order and commits

1. **C0**: this contract.
2. **F0** (scratch): T-1 on the base, for the red-before readings.
3. **C1**: U-1 to U-6, T-1, T-2. Body: `Refs #1055.`
4. **C2**: U-K1 to U-K3 and the ledger pair by `scripts/gen_ad_ledger.py`.

**May not:** change `__main__.py`, `channels/base.py`, `dm_reply.py`, another adapter, the doctor check, `config/system.yaml` or a CI workflow.
**Hard stops:** a SEARCH text that does not stand exactly once; an existing test other than T-2's that needs a change; a T-1 case that passes on the base where section 5 says red, or the reverse.

## 5. Tests

| T-1 case | On the base |
|---|---|
| `test_serve_discord_starts_the_adapter_and_answers_a_listed_user` | passes: it pins the command's route |
| `test_serve_says_whether_discord_started` (4) | passes |
| `test_a_direct_message_is_answered_where_it_was_sent` | **red** at `direct.posted`: `[]` |
| `test_a_bot_and_an_unlisted_channel_are_ignored` | passes |
| `test_a_message_without_text_is_dropped_and_the_next_is_answered` (3) | passes |
| `test_the_command_mark_alone_gets_the_shells_hint` | passes |
| `test_long_text_reaches_the_ship_whole_and_a_long_answer_is_split` | passes |
| `test_a_blank_reply_is_answered_in_words` | **red** at `channel.posted`: `["Processing error: _Refused"]` |
| `test_a_blank_piece_of_a_long_answer_is_left_out` | **red** at `channel.posted`: a second post, the error |
| `test_nothing_follows_the_pairing_instructions` | **red** at the count: two posts |
| `test_a_blank_scheduled_delivery_posts_nothing_and_is_logged` | **red**: `_Refused` is raised |
| `test_a_turn_that_fails_is_reported_without_its_detail` (2) | passes |
| `test_a_channel_that_refuses_the_answer_is_logged` | passes |
| `test_the_setup_page_shows_the_command_and_a_configuration_that_loads` | **red**: no such file |

Twenty cases; six red.

**Acceptance lines of #1055**

| Line | Met by |
|---|---|
| A documented `probos gateway`-style command starts one channel adapter | the page, and T-1 `test_the_setup_page_...`, `test_serve_discord_...`, `test_serve_says_...` |
| Message in, mesh processes, reply out, with per-user/allowlist auth | T-1 `test_serve_discord_...`, `test_a_direct_message_...`; `test_bf914` N1, N2 |
| Happy-path, auth-rejection and malformed-message tests | happy: the two above. Rejection: the stranger in `test_serve_discord_...`, `test_bf914` N1. Malformed: `test_a_message_without_text_...`, `test_the_command_mark_...`, `test_long_text_...` |
| Engineering Principles | section 9 |

Nothing in the acceptance keeps the issue open.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks of section 8. Rows with the same number are one mutant, applied together. A function in Red goes red in at least one case; ids in a parenthesis name the cases. Each mutant runs T-1's file; M11 runs `tests/test_discord_adapter.py` too.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/channels/discord_adapter.py` | `await _deliver(message.channel,` | `await self.send_response(str(message.channel.id),` | `test_a_direct_message_is_answered_where_it_was_sent` |
| M2 | `src/probos/channels/discord_adapter.py` | `for piece in _chunk_message(response) if piece.strip()]` | `for piece in _chunk_message(response)]` | `test_a_blank_piece_of_a_long_answer_is_left_out`, `test_a_blank_scheduled_delivery_posts_nothing_and_is_logged` |
| M3 | `src/probos/channels/discord_adapter.py` | `if response_text:` | `if True:` | `test_nothing_follows_the_pairing_instructions` |
| M4 | `src/probos/channels/discord_adapter.py` | `response_text if response_text.strip() else _BLANK_REPLY` | `response_text` | `test_a_blank_reply_is_answered_in_words` |
| M5 | `src/probos/channels/discord_adapter.py` | `logger.warning("AD-1136: a reply for Discord channel %s was blank, so nothing was posted", channel.id)` | `pass` | `test_a_blank_scheduled_delivery_posts_nothing_and_is_logged` |
| M6 | `src/probos/channels/discord_adapter.py` | `_MAX_MESSAGE_LENGTH = 2000` | `_MAX_MESSAGE_LENGTH = 4000` | `test_long_text_reaches_the_ship_whole_and_a_long_answer_is_split`, `test_a_blank_piece_of_a_long_answer_is_left_out` |
| M7 | `src/probos/__main__.py` | `discord=args.discord,` | `discord=False,` | `test_serve_discord_starts_the_adapter_and_answers_a_listed_user`, `test_serve_says_whether_discord_started` (`no-token`, `no-library`) |
| M8 | `src/probos/__main__.py` | `if discord or config.channels.discord.enabled:` | `if config.channels.discord.enabled:` | `test_serve_discord_starts_the_adapter_and_answers_a_listed_user`, `test_serve_says_whether_discord_started` (`no-token`, `no-library`) |
| M9 | `src/probos/__main__.py` | `os.environ.get("PROBOS_DISCORD_TOKEN", "") or discord_cfg.token` | `discord_cfg.token or os.environ.get("PROBOS_DISCORD_TOKEN", "")` | `test_serve_discord_starts_the_adapter_and_answers_a_listed_user` |
| M10 | `src/probos/channels/discord_adapter.py` | `if not text:` | `if False:` | `test_a_message_without_text_is_dropped_and_the_next_is_answered` (`no-content`, `whitespace`, `mention-alone`) |
| M10 | `src/probos/channels/base.py` | `if not text:` | `if False:` | `test_a_message_without_text_is_dropped_and_the_next_is_answered` (`no-content`, `whitespace`, `mention-alone`) |
| M11 | `src/probos/channels/discord_adapter.py` | `asyncio.wait_for(bot.close(), timeout=2.0)` | `asyncio.wait_for(bot.close(), timeout=None)` | `test_stop_returns_despite_hanging_close` |
| M11 | `src/probos/channels/discord_adapter.py` | `for _ in range(30):` | `while True:` | `test_stop_returns_despite_hanging_close` |
| control | `src/probos/channels/discord_adapter.py` | `# Map command prefix to ProbOS slash commands` | `# Turn command prefix into ProbOS slash commands` | none |

Only M11 takes longer than a minute: T-2's test goes red at its 60 s bound, so give that run a timeout of at least 180 s.

M7 to M10 mutate `__main__.py` and `channels/base.py` in scratch only. In M10 either check alone still drops the message, and in M11 either bound alone still ends `stop()`, so each removes both.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 adapter | `test_ad1136_discord_end_to_end`, `test_discord_adapter`, `test_ad807_discord_refresh`, `test_bf914_channel_allow_lists`, `test_ad472_channel_adapters`, `test_bf802_adapter_egress`, `test_bf804_pairing_notification`, `test_bf903_channel_and_mcp`, `test_bf1008_c1_residual_repairs`, `test_bf794_disclosure_survives_the_wire_split` |
| G2 censuses | `test_ad1248_slice_b` (the `send_response` surface), `test_bf925_guard_names` (guards in `discord_adapter.py`), `test_ad1346_admission_service` (the effect census), `test_bf1030_process_timing_marker`, `test_bf1008_c2_ci_workflows`, `test_bf1008_c3_pinned_installs` |
| G3 README pins | `test_ad1137_quickstart_chain.py::test_the_docs_claim_only_what_this_file_runs` |
| G4 ledger | your ledger group |

**Census: what moves.** Only `test_discord_adapter.py` (T-2). The effect census counts `discord.Client` calls in `start` and `_run_with_error_handling`, and neither changes. The guard list names `http` and `_HTTPClient__session`; no `getattr` or `hasattr` is added. No class or `send_response` method is added. The source readers of `_serve` (`test_bf207`, `test_ad708e`) read a file that does not change. T-1 uses a stub library, so the CI Discord job's file list does not need it.

**Repository checks:** `compileall`; `gen_ad_ledger.py --check` (C2). No config, seam or store baseline moves.

**Host time** (`file_durations.json`): `test_discord_adapter` 9.7 s, `test_bf794` 7.8 s, `test_bf802` 0.2 s. T-1 is not measured; M11 takes 60 s.

## 8. Implementation

Every added line is ASCII except those that repeat a line of the file (T-2's docstring, U-K2, U-K3). Each SEARCH stands once on the base. The page uses indented code blocks, so each fence below holds one text with no fence in it.

### U-1: `src/probos/channels/discord_adapter.py` (three blocks)

**1.** SEARCH:
```python
    return split_for_wire(text, limit)
```
REPLACE:
```python
    return split_for_wire(text, limit)


#: AD-1136 (#1055): what an admitted sender gets when the ship's answer is only whitespace. It is the text
#: ``extract_response_text`` gives an empty answer.
_BLANK_REPLY = "(Empty response)"


async def _deliver(channel: Any, response: str) -> None:
    """Post ``response`` on ``channel`` in pieces within Discord's limit, leaving out a piece that is only whitespace.

    AD-1136 (#1055): Discord refuses an empty message, and the refusal reached the sender as "Processing error".
    With no piece left nothing is posted, and one WARNING says so.
    """
    pieces = [piece for piece in _chunk_message(response) if piece.strip()]
    if not pieces:
        logger.warning("AD-1136: a reply for Discord channel %s was blank, so nothing was posted", channel.id)
    for piece in pieces:
        await channel.send(piece)
```

**2.** SEARCH:
```python
        chunks = _chunk_message(response)
        for chunk in chunks:
            await channel.send(chunk)
```
REPLACE:
```python
        await _deliver(channel, response)
```

**3.** SEARCH:
```python
                    response_text = await self.handle_message(channel_msg)
                    await self.send_response(
                        str(message.channel.id),
                        response_text,
                    )
```
REPLACE:
```python
                    response_text = await self.handle_message(channel_msg)
                    # AD-1136 (#1055): "" means nothing is owed (the pairing instructions went out). The answer goes to
                    # the message's own channel: discord.py does not cache the channel of a direct message it receives,
                    # so send_response's lookup by id found none and the sender got no answer.
                    if response_text:
                        await _deliver(message.channel, response_text if response_text.strip() else _BLANK_REPLY)
```

### U-2: new file `docs/getting-started/channels.md`

```markdown
# Channels: Talk to ProbOS from Discord

One command starts ProbOS with its Discord bot:

    probos serve --discord

The bot runs inside the `serve` process, beside the HXI. A message from a user you have listed goes to the ship, and the answer comes back where the message was sent: a server channel, a thread or a direct message.

## Set It Up

**1. Install the Discord extra.**

    uv sync --extra discord

With pip: `pip install -e ".[discord]"`.

**2. Create the bot.** In the [Discord Developer Portal](https://discord.com/developers/applications), create an application and open its **Bot** page. Copy the token. Under **Privileged Gateway Intents**, turn on **Message Content Intent**; Discord refuses the connection without it. Then invite the bot to your server with the `bot` scope and the permissions **View Channels**, **Send Messages** and **Send Messages in Threads** (Discord applies Send Messages only outside threads).

**3. Give ProbOS the token.** Set it in the environment, or in the `.env` file ProbOS loads at startup:

    PROBOS_DISCORD_TOKEN=your-bot-token

This variable wins over `channels.discord.token` in the configuration file. The token controls the bot, so keep it out of version control.

**4. List who may use it.** In Discord, turn on Developer Mode (Settings, Advanced), right-click your name and copy your user ID. Add it to the [configuration file that loads](configuration.md#which-file-loads):

    channels:
      discord:
        enabled: false
        allowed_user_ids: [123456789012345678]
        allowed_channel_ids: []
        command_prefix: "!"
        mention_required: false

With `enabled: true` the bot starts on every `probos serve`, without the flag.

**5. Start it.** Run `probos serve --discord`. The console prints `Discord bot adapter started` when the adapter is up. The log says `Discord bot connected as ...` once Discord has accepted the token.

## Who Is Answered

`allowed_user_ids` is the gate. **An empty list answers no one.** A sender who is not listed gets no reply, and the log names that sender once, without the message.

A listed user can run most of the ship's slash commands, not only talk to it. List only people you would let use the console. `allow_all_users: true` gives the same access to everyone who can reach the bot.

`allowed_channel_ids` limits the bot to those channels; an empty list means every channel it can see. With `mention_required: true` it answers only when it is mentioned.

Pairing codes (`probos pairing`) do not admit anyone on Discord today. The list is the only gate.

## What You Can Send

| Message | What happens |
|---|---|
| plain text | the ship answers it as a request |
| `@callsign message` | goes to that crew member |
| `!status` | runs the slash command `/status`; `!help` lists the commands |

An answer over 2,000 characters arrives as several messages. A message with no text, such as an attachment alone, is ignored. A plain-text request that takes longer than 30 seconds is answered with "Request timed out".

## If It Does Not Answer

| You see | Do this |
|---|---|
| `Discord enabled but no token set` | set `PROBOS_DISCORD_TOKEN` (step 3) |
| `Discord adapter failed` | install the extra (step 1) |
| `Discord bot crashed` in the log | check the token and the Message Content Intent (steps 2 and 3) |
| `refused a message from sender` in the log | add that user ID to `allowed_user_ids` (step 4) |

`probos doctor` also checks the Discord settings, but it reads only the configuration file. With `enabled: true` it reports an empty token when the token is only in the environment; with `enabled: false`, as in the example above, it reports the channel as disabled.

The [Configuration Reference](../development/config-reference.md) lists every `channels.discord` field.
```

### U-3: `mkdocs.yml` (one block)

SEARCH:
```yaml
    - Configuration: getting-started/configuration.md
```
REPLACE:
```yaml
    - Configuration: getting-started/configuration.md
    - "Channels: Discord": getting-started/channels.md
```

### U-4: `README.md` (one block)

SEARCH:
```markdown
An Electron tray host wraps it on the desktop, and channel adapters connect Discord, Slack, Telegram, Matrix, Microsoft Teams, Gmail and webhooks, with DM pairing.
```
REPLACE:
```markdown
An Electron tray host wraps it on the desktop, and `probos serve` starts channel adapters for Discord ([setup guide](docs/getting-started/channels.md)), Slack and webhooks.
```

### U-5: `docs/getting-started/installation.md` (one block)

SEARCH:
```markdown
and `--discord` (also start the Discord adapter).
```
REPLACE:
```markdown
and `--discord` (also start the Discord adapter; see [Channels](channels.md)).
```

### U-6: `docs/getting-started/configuration.md` (one block)

SEARCH:
```markdown
| `channels` | Discord, Slack and webhook adapters (
```
REPLACE:
```markdown
| `channels` | Discord ([setup guide](channels.md)), Slack and webhook adapters (
```

### T-1: new file `tests/test_ad1136_discord_end_to_end.py`

```python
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
```

### T-2: `tests/test_discord_adapter.py` (two blocks)

**1.** SEARCH:
```python
        """Mock bot with a hanging close() — stop() must return within 5s."""
        import asyncio
        import time
```
REPLACE:
```python
        """Mock bot with a hanging close() — stop() must return while it still hangs."""
        import asyncio
```

**2.** SEARCH:
```python
        start = time.monotonic()
        await adapter.stop()
        elapsed = time.monotonic() - start

        assert elapsed < 5.0, f"stop() took {elapsed:.1f}s — should complete within 5s"
```
REPLACE:
```python
        # AD-1136 (#1055): the property is that a close() that never returns does not hold stop(). The bound only ends a
        # stop() that would wait for it (999 s). It was 5 s against a nominal 2.1 s, and a busy CI runner took 6.9 s.
        await asyncio.wait_for(adapter.stop(), timeout=60)
```

### U-K1: `PROGRESS.md` (C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1055 (YYYY-MM-DD), AD-1136 -- Discord works end to end. #1055 is done.**
- **Why.** `probos serve --discord` existed, but a direct message to the bot got no answer, a blank answer reached the sender as an error, no test ran the command, and no page explained it.
- **Change.** The bot answers on the channel the message came from. A blank answer becomes `(Empty response)`, and blank pieces are left out.
- **Shown by.** `tests/test_ad1136_discord_end_to_end.py` runs the real command over a stub library, from the flag to the reply.
- **Docs.** `docs/getting-started/channels.md`. The README no longer advertises DM pairing or adapters that nothing starts.
- **Open elsewhere.** Pairing is not wired: #1419. No live Discord check was made.

```

### U-K2: `DECISIONS.md` (C2; the top of Era V; the heading line is the file's own and is not ASCII)

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### #1055 -- AD-1136: the chat gateway is `probos serve --discord`, and the allow-list is its gate (YYYY-MM-DD, #1055)

**Decision.** There is no separate gateway process: `serve` already holds the runtime, and the adapter runs inside it. Who may use it is `channels.discord.allowed_user_ids`, which answers no one when empty (BF-914). Pairing stays unwired and is tracked on #1419.

**An answer goes back on the message's own channel object.** A lookup by id misses direct messages, because discord.py does not cache their channels on receipt. Only deliveries that start from an id use the lookup.

```

### U-K3: `docs/development/roadmap.md` (C2; one block)

SEARCH:
```markdown
| AD-1136 | First-class chat channel adapter — finish Discord/Slack gateway (Phase 24) |
```
REPLACE:
```markdown
| AD-1136 | First-class chat channel adapter — finish Discord/Slack gateway (Phase 24) -- shipped for Discord (`probos serve --discord`) |
```

## 9. Acceptance criteria

1. T-1 passes on C1; on the base its cases are as section 5 says.
2. G1 to G4 have the same result before and after, but for T-2.
3. Each mutant of section 6 is killed by its test.
4. `compileall` and the ledger check pass.
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
6. #1055 ends with this slice.

## 10. Verified Against Codebase (2026-12-28, `G:\tmp\arch-oracle-main`, Read and Grep)

```
src/probos/__main__.py
  4893 --discord   5060 discord=args.discord   985 if discord or config.channels.discord.enabled
  988 the environment's token first   993-997 started, or "Discord adapter failed"   999 no token
  1031 task_scheduler._channel_adapters   1149 wait_for(adapter.stop(), timeout=5)   1174 os._exit(0)   4990 loop policy
src/probos/channels/discord_adapter.py
  27 _MAX_MESSAGE_LENGTH = 2000   41 split_for_wire   193 timeout=2.0   230 for _ in range(30)   251 get_channel
  253 "not found"   256-258 chunks   281 bots   285-290 channel filter   293 user filter   305 if not text   310 prefix
  322-326 the answer   327 TimeoutError   331 PairingNotificationError   347 "Processing error"
src/probos/channels/base.py
  357-358 "" after the gate   361-362 "" for no text   392 timeout=30.0   270 getattr(self.runtime, "pairing_service", None)
src/probos/utils/response_formatter.py
  50 "(Empty response)"; a whitespace answer is truthy and passes through
src/probos/api.py                51 _BLOCKED_COMMANDS   108-109 an empty command answer gets a text
src/probos/experience/shell.py   156 self_mod_pipeline is read   356 "Unknown command: {cmd}"
src/probos/dm_reply.py           754 split_for_wire   787 a short text is one piece, "" included
src/probos/doctor/checks/channel_discord_check.py   44 reads the config's token only
tests/test_discord_adapter.py    119 the hang test   149 elapsed < 5.0
tests/test_bf916_root_options_reach_every_command.py   49-54, 74 the real main in process, the same replacements
tests/test_ad1341_s1_reset_and_erase.py                152-157 the real _serve with the same parts replaced
.github/workflows/ci.yml         221-226 the Discord job's files
```

discord.py v2.7.1, read from its repository on 2026-12-28 (it is not installed here):

- `state.py`, `_get_guild_channel`: a payload without a guild gets `DMChannel._from_message(self, channel_id)`, and that method (`channel.py`) stores nothing. `get_channel` reads the private-channel cache and the guilds.
- `client.py`, `connect`: gateway code 4014 raises `PrivilegedIntentsRequired`, which `_run_with_error_handling` logs as "Discord bot crashed".

**Not verified.** That Discord refuses whitespace as it refuses an empty string: reports of error 50006 name empty content only. If it accepted whitespace, leaving the piece out would still lose nothing a reader can see.

## 11. Absence Verified (2026-12-28, the same tree, Grep)

```
CLAIM: no test starts the adapter from the flag
RUN:   _serve\b|DiscordAdapter|discord=|--discord|PROBOS_DISCORD_TOKEN      in tests
FOUND: no "--discord" and no "discord=" for _serve; DiscordAdapter is built directly in five files

CLAIM: no malformed-message test for Discord
RUN:   on_message\(                                                       in tests
FOUND: calls only in test_ad807 (183, 218) and test_bf914 (146-206); every one carries text

CLAIM: docs/ never names `serve --discord`
RUN:   serve --discord|--discord                                          in README.md, docs/**/*.md, config, src
FOUND: README.md:142 and installation.md:43 name the flag alone; __main__.py:4893. No page has setup steps

CLAIM: nothing in src/ sets runtime.pairing_service
RUN:   pairing_service\s*=|\.pairing_service\b                            in src
FOUND: a local in base.py:270 and four comments; no assignment to a runtime

CLAIM: nothing in src/ constructs the Telegram, Matrix, Teams or Gmail adapter
RUN:   (Telegram|Matrix|Teams|Gmail|Slack|Webhook|Discord)Adapter\(       in src
FOUND: __main__.py:991 Discord, 1008 Slack, 1023 Webhook; the rest are class lines

CLAIM: the scout's Discord delivery cannot run
RUN:   channel_adapters\b                                                 in src
FOUND: scout.py:602 reads runtime.channel_adapters; only task_scheduler has a `_channel_adapters`, and no runtime attribute is set
RUN:   \brunning\b                                                        in src/probos/channels
FOUND: none (scout.py:604 needs adapter.running)

CLAIM: the README line is the only one that advertises pairing
RUN:   DM pairing|channel adapters connect                                in *.md
FOUND: README.md:32; the rest are ledger or prompt lines. docs/architecture/experience.md:58 already says it is not wired

CLAIM: the new names are free
RUN:   _BLANK_REPLY|_deliver\b                                            in src/probos
FOUND: no _BLANK_REPLY; _deliver only as methods of unrelated classes
```

## 12. Prior Art and Blind Spots

Technical references only. No dependency moves and no code is copied.

- **Internal.** BF-802 (the splitter), BF-804 and AD-802 (pairing), BF-914 (the allow-list) and AD-807 are used as they are.
- **[discord.py](https://github.com/Rapptz/discord.py/tree/v2.7.1)** hands the handler the channel object to answer on. Adopted: 2.3.
- **`docs/research/reference-projects.md`** (judged at 2026-12-28): Hermes Agent has a passing review of 2026-06-06, over its 180-day interval. Considered, deferred: this slice adds no gateway design.

| Blind spot the issue does not name | Outcome |
|---|---|
| direct messages were never answered | 2.3, tested |
| "adapter started" is printed before Discord accepts the token | on the page (step 5) |
| the scout's Discord digest is never delivered | recorded, section 13 |
| the doctor does not see a token from the environment | on the page; recorded, section 13 |

## 13. Text for GitHub

**Pull request paragraph:**

> Discord now works end to end from `probos serve --discord` (AD-1136, #1055). The bot answers on the channel a message came from, so a direct message gets its reply; before, the lookup by id missed it and the sender heard nothing. An answer that is only whitespace becomes `(Empty response)` instead of an error, and blank pieces of a long answer are left out. A new test file runs the real command over a stub library, from the flag to the reply, with refused senders and malformed messages. There is a setup page, and the README no longer advertises DM pairing or adapters that nothing starts. The shutdown test that failed once on a busy CI runner now has a bound far from what it checks. No live Discord check was made.

**Ending comment for #1055 (after the merge):**

> The acceptance lines of this issue are met on main.
>
> - **Command.** `probos serve --discord` starts the adapter. `docs/getting-started/channels.md` is the setup page.
> - **Message in, reply out.** Tests run the real command to a reply, in a server channel and in a direct message. Only users in `channels.discord.allowed_user_ids` are answered, and an empty list answers no one.
> - **Tests.** `tests/test_ad1136_discord_end_to_end.py` has the happy path, a refused sender and malformed messages. The shutdown-test flake recorded above is repaired in the test.
>
> Two things in the Deliverable text are not delivered here. Pairing: no pairing service is wired, so the allow-list is the only gate; #1419 keeps it (F-4 of its #1132 list). A separate gateway process: the adapter runs inside `serve`, which holds the runtime. The library was a stub throughout, so a check against live Discord, with a real bot token, has not been made.

**Note for #1419 (two Low items, both older than AD-1136):**

> Found while building AD-1136, anchors at `655eb42e4`.
>
> - [ ] **The scout's Discord digest is never delivered.** `cognitive/scout.py:602-605` reads `runtime.channel_adapters` and `adapter.running`. No code in `src/` sets the first, and no adapter has the second, so `scout_channel_id` has no effect.
> - [ ] **`probos doctor` does not see a Discord token from the environment.** `doctor/checks/channel_discord_check.py:44` reads the config only, so with Discord enabled it reports an empty token while `serve` starts normally.

## 14. Review brief: properties to verify

1. `on_message` posts only on `message.channel`, and every answer goes through `_deliver`, so no piece is blank or over 2,000 characters.
2. The order of the filters in `on_message` is unchanged: bots, channel, user, text. No added line runs before them.
3. `_deliver` drops whitespace-only pieces and nothing else.
4. `""` posts nothing. A whitespace answer posts `(Empty response)`.
5. T-1 reaches the real `main`, `_serve` and `DiscordAdapter`, and every process-wide replacement is undone.
6. T-2 still fails when `stop()` waits for `close()`.
7. Each statement on the page is what the code does.
