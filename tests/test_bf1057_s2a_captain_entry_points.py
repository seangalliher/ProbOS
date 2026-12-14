"""BF-1057 (#2142) slice 2a: the Captain's @O'Brien and @Number One reach that member from the HXI, CLI and channels.

Contract: prompts/bf-1057-slice-2a-captain-entry-points-callsign-grammar.md (D1-D7). The parser cases are pure; G1
compares them with copies of main b5cfc9a7's bodies. The HXI cases post through create_app over
MagicMock(spec=ProbOSRuntime), as tests/test_callsign_routing.py builds it, with a real CallsignRegistry over the
default crew bound to a stand-in whose every pool holds one live agent "<agent_type>-0". The channel cases run the base
class's handle_message. The paired cases reuse BF-903's rig (real identity, visiting-officer and pairing registries and
a real IntentBus) with the Counselor renamed O'Brien through set_callsign. The CLI cases reuse test_session_mode's
shell. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import ast
import re
import sys
from collections.abc import AsyncIterator, Callable
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from rich.console import Console

from probos.api import create_app
from probos.channels.base import (
    _PAIRED_DM_REFUSED,
    ChannelAdapter,
    ChannelConfig,
    ChannelMessage,
)
from probos.crew_profile import (
    CallsignRegistry,
    extract_all_leading_callsign_mentions,
    extract_callsign_mention,
    is_directed_mention,
)
from probos.experience.commands.session import SessionManager
from probos.identity import AgentIdentityRegistry
from probos.runtime import ProbOSRuntime
from probos.types import IntentResult
from probos.visiting_officers import CAP_DM_RECEIVE, REFUSED_CAPABILITY
from probos.ward_room.models import extract_mentions
from tests.test_bf903_channel_and_mcp import CHANNEL, _message, _Rig
from tests.test_bf903_visitor_scope import (
    CREW_SLOT,
    INSTANCE_ID,
    VESSEL_NAME,
    _refusals,
)
from tests.test_session_mode import _make_shell

# The default crew's callsigns (config/standing_orders/crew_profiles/*.yaml), written out so the pure cases do not
# read the profiles on disk (as tests/test_bf1057_registry_aware_mentions.py does).
_CREW = (
    "Rahda", "Number One", "LaForge", "Forge", "Bones", "O'Brien", "Selar", "Troi", "Wesley", "Brahms", "Ogawa",
    "Worf", "Pulaski", "Tucker", "Dax",
)
# The callsigns a one-shot vocabulary names come first, so that a parser reading it twice loses one of them (G5).
_NAMED_FIRST = ("Number One", "O'Brien", "Tucker", "Worf")
# The empty vocabularies D3 reads as none.
_EMPTY: tuple[Callable[[], Any], ...] = (
    lambda: None, list, lambda: iter([]), lambda: (name for name in ()), lambda: ["", ""],
)


def _old_extract(text: str) -> tuple[str, str] | None:
    """extract_callsign_mention at main b5cfc9a7 (crew_profile.py:889-901): the no-vocabulary oracle."""
    match = re.search(r'@(\w+)', text)
    if match:
        callsign = match.group(1)
        remaining = text[:match.start()] + text[match.end():]
        remaining = re.sub(r'  +', ' ', remaining).strip()
        return (callsign, remaining)
    return None


def _old_directed(text: str) -> bool:
    """is_directed_mention at main b5cfc9a7 (crew_profile.py:904-918)."""
    if not text:
        return False
    stripped = text.lstrip()
    return bool(re.match(r'@\w+', stripped))


def _old_leading(text: str) -> tuple[list[str], str]:
    """extract_all_leading_callsign_mentions at main b5cfc9a7 (crew_profile.py:921-942)."""
    if not text:
        return ([], text)
    callsigns: list[str] = []
    remaining = text.lstrip()
    while True:
        m = re.match(r'@(\w+)\s*', remaining)
        if not m:
            break
        callsigns.append(m.group(1).lower())
        remaining = remaining[m.end():]
    return (callsigns, remaining.strip())


@pytest.mark.parametrize("text", [
    "@wesley hello",
    "Hello @wesley how are you?",
    "@O'Brien status of your last task?",
    "@Number One status?",
    "@Tucker @O'Brien hi",
    "@O'Brien @Tucker hi",
    "",
    "@ hello",
    "  @a @b",
    "mail a@b.example",
    "@Tucker's report",
    "no mention here",
])
def test_without_known_callsigns_each_parser_reads_as_before(text: str) -> None:
    """D3: no vocabulary, or an empty one of any form, gives exactly what main's three bodies give."""
    expected = (_old_extract(text), _old_directed(text), _old_leading(text))
    assert (extract_callsign_mention(text), is_directed_mention(text), extract_all_leading_callsign_mentions(text)) == (
        expected
    )
    for vocabulary in _EMPTY:
        got = (
            extract_callsign_mention(text, known_callsigns=vocabulary()),
            is_directed_mention(text, known_callsigns=vocabulary()),
            extract_all_leading_callsign_mentions(text, known_callsigns=vocabulary()),
        )
        assert got == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("@O'Brien status of your last task?", ("O'Brien", "status of your last task?")),  # an apostrophe
    ("@o'brien hi", ("o'brien", "hi")),  # any case, returned as written
    ("@Number One status?", ("Number One", "status?")),  # a space
    ("Hello @O'Brien how are you?", ("O'Brien", "Hello how are you?")),  # prose before; the double space collapsed
    ("@O'Brien", ("O'Brien", "")),  # no message
    ("@Tucker hello", ("Tucker", "hello")),  # a single word
    ("@Tuckerman hi", ("Tuckerman", "hi")),  # a callsign that begins a longer word: @word
    ("@picard hello", ("picard", "hello")),  # a name the registry does not know
    ("@Number Ones are rare", ("Number", "Ones are rare")),  # a word character after the multi-word name
    ("@O'Brien's report", ("O'Brien", "'s report")),  # a possessive
    ("no mention", None),
    ("@ hello", None),
])
def test_the_first_mention_is_read_whole_with_the_name_as_written(
    text: str, expected: tuple[str, str] | None,
) -> None:
    """D3: extract_callsign_mention with the crew's callsigns."""
    assert extract_callsign_mention(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("known", "text", "expected"), [
    (_CREW, "@O'Brien hi", True),
    (_CREW, "   @Number One hi", True),
    (_CREW, "Hello @O'Brien", False),  # BF #467: prose first is not directed
    (_CREW, "", False),
    (_CREW, "@ hi", False),
    ((".Q",), "@.Q report", True),  # a callsign that starts with a non-word character: read only with the vocabulary
    ((), "@.Q report", False),  # premise: without it, not a mention
])
def test_a_directed_mention_is_read_by_the_same_grammar(known: tuple[str, ...], text: str, expected: bool) -> None:
    """D3: is_directed_mention matches the grammar at the start of the left-stripped text."""
    assert is_directed_mention(text, known_callsigns=known) is expected


@pytest.mark.parametrize(("text", "expected"), [
    ("@Tucker @O'Brien hi", (["tucker", "o'brien"], "hi")),
    ("@O'Brien @Tucker hi", (["o'brien", "tucker"], "hi")),
    ("@Number One @Worf status", (["number one", "worf"], "status")),
    ("@Number One", (["number one"], "")),
    ("  @NUMBER ONE   go", (["number one"], "go")),
    ("@O'Brien's report", (["o'brien"], "'s report")),
    ("@Tucker @picard hi", (["tucker", "picard"], "hi")),
    ("Hello @O'Brien", ([], "Hello @O'Brien")),
    ("@Number Ones hi", (["number"], "Ones hi")),
    ("@O'Brien@Tucker hi", (["o'brien", "tucker"], "hi")),
])
def test_the_leading_run_takes_a_known_multi_word_name_as_one_token(
    text: str, expected: tuple[list[str], str],
) -> None:
    """D3: extract_all_leading_callsign_mentions with the crew's callsigns, lower-cased."""
    assert extract_all_leading_callsign_mentions(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("parse", "text", "expected"), [
    (extract_callsign_mention, "@Number One status?", ("Number One", "status?")),
    (is_directed_mention, "   @O'Brien hi", True),
    (
        extract_all_leading_callsign_mentions,
        "@Number One @O'Brien @Tucker hi",
        (["number one", "o'brien", "tucker"], "hi"),
    ),
], ids=["first-mention", "directed", "leading-run"])
def test_a_one_shot_vocabulary_is_read_once_by_each_parser(
    parse: Callable[..., Any], text: str, expected: Any,
) -> None:
    """D3: the vocabulary may be any iterable and is traversed once, so an iterator or a generator reads as the tuple."""
    assert parse(text, known_callsigns=_NAMED_FIRST) == expected
    assert parse(text, known_callsigns=iter(_NAMED_FIRST)) == expected
    assert parse(text, known_callsigns=(name for name in _NAMED_FIRST)) == expected


def test_the_ward_room_and_the_entry_points_read_by_one_grammar() -> None:
    """D1, D2: extract_mentions reads by find_mentions, and the grammar module imports only the standard library."""
    from probos import callsign_grammar

    for text in ("@O'Brien and @Number One", "@Tucker's report", "@captain please", "x @ y"):
        assert extract_mentions(text, known_callsigns=_CREW) == callsign_grammar.find_mentions(text, _CREW)
    tree = ast.parse(Path(callsign_grammar.__file__).read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert imported <= set(sys.stdlib_module_names) | {"__future__"}, imported


class _OnDuty:
    """The one method CallsignRegistry.resolve calls on the agent registry: every pool holds one live agent."""

    def get_by_pool(self, agent_type: str) -> list[SimpleNamespace]:
        return [SimpleNamespace(is_alive=True, id=f"{agent_type}-0")]


def _registry() -> CallsignRegistry:
    registry = CallsignRegistry()
    registry.load_from_profiles()
    registry.bind_registry(_OnDuty())
    for name in ("Tucker", "O'Brien", "Number One"):
        assert registry.resolve(name) is not None, name  # premise: the default crew holds them
    assert registry.resolve("O") is None and registry.resolve("Number") is None  # premise: today's fragments name no one
    return registry


def _aye(*_args: Any, **_kwargs: Any) -> IntentResult:
    return IntentResult(intent_id="bf1057-s2a", agent_id="crew", success=True, result="aye", confidence=0.9)


async def _post(text: str) -> SimpleNamespace:
    """POST /api/chat through the real app and route; what was sent, what went to natural language, the body."""
    rt = MagicMock(spec=ProbOSRuntime)
    rt.callsign_registry = _registry()
    rt.intent_bus = MagicMock()
    rt.intent_bus.send = AsyncMock(side_effect=_aye)
    rt.process_natural_language = AsyncMock(return_value={"final_response": "NL handled"})
    rt.chat_thread_store = None  # read through getattr: no thread seeding or appends
    rt.episodic_memory = None  # read through getattr: no episode writes
    app = create_app(rt)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/chat", json={"message": text})
    assert response.status_code == 200, response.text
    return SimpleNamespace(
        body=response.json(),
        sent=[c.args[0] for c in rt.intent_bus.send.await_args_list],
        nl=[c.args[0] for c in rt.process_natural_language.await_args_list],
    )


@pytest.mark.parametrize(("text", "callsign", "agent_id"), [
    ("@O'Brien status of your last task?", "O'Brien", "operations_officer-0"),
    ("@Number One status of your last task?", "Number One", "architect-0"),
])
async def test_the_captain_dms_a_member_whose_callsign_has_an_apostrophe_or_a_space(
    text: str, callsign: str, agent_id: str,
) -> None:
    """The issue's acceptance at the HXI: one DM to that member's agent, carrying the message only."""
    got = await _post(text)
    assert [(i.intent, i.target_agent_id, i.params["text"]) for i in got.sent] == [
        ("direct_message", agent_id, "status of your last task?"),
    ]
    assert got.nl == []
    assert got.body["response"] == f"{callsign}: aye"


@pytest.mark.parametrize(("text", "mentions"), [
    ("@Tucker @O'Brien hi", ["tucker", "o'brien"]),
    ("@O'Brien @Tucker hi", ["o'brien", "tucker"]),
])
async def test_two_leading_names_fan_out_to_both_members(text: str, mentions: list[str]) -> None:
    """The fan-out reaches both members with "hi"; today the first order stubs O'Brien and the second drops Tucker."""
    got = await _post(text)
    assert got.body["mentions"] == mentions
    assert sorted((i.target_agent_id, i.params["text"]) for i in got.sent) == [
        ("operations_officer-0", "hi"), ("training_officer-0", "hi"),
    ]
    replies = got.body["per_agent_replies"]
    assert sorted((r["callsign"], r["status"], r["text"]) for r in replies) == [
        ("O'Brien", "", "aye"), ("Tucker", "", "aye"),
    ]
    assert got.nl == []


async def test_a_name_after_prose_is_not_a_dm() -> None:
    """BF #467 at the HXI: a mention after prose is about the member, not to them."""
    got = await _post("Hello @O'Brien, status?")
    assert got.sent == []
    assert got.nl == ["Hello @O'Brien, status?"]


@pytest.mark.parametrize(("text", "sent", "nl"), [
    ("@Tucker status?", [("training_officer-0", "status?")], []),
    ("@picard hello", [], ["@picard hello"]),
])
async def test_a_single_word_name_and_an_unknown_name_route_as_before(
    text: str, sent: list[tuple[str, str]], nl: list[str],
) -> None:
    """The control: a single-word callsign is a DM; a name the registry does not know goes to natural language."""
    got = await _post(text)
    assert [(i.target_agent_id, i.params["text"]) for i in got.sent] == sent
    assert got.nl == nl


class _Adapter(ChannelAdapter):
    """No channel_name, so the pairing gate passes (ChannelAdapter._check_pairing); handle_message is the base class's."""

    async def start(self) -> None:
        self._started = True

    async def stop(self) -> None:
        self._started = False

    async def send_response(self, channel_id: str, response: str, **kwargs: Any) -> None:
        return None


def _channel() -> tuple[_Adapter, SimpleNamespace]:
    runtime = SimpleNamespace(
        callsign_registry=_registry(),
        intent_bus=SimpleNamespace(send=AsyncMock(side_effect=_aye)),
        process_natural_language=AsyncMock(return_value={"response": "all systems nominal"}),
    )
    return _Adapter(runtime, ChannelConfig()), runtime


@pytest.mark.parametrize(("text", "callsign", "agent_id", "message"), [
    ("@O'Brien are you free?", "O'Brien", "operations_officer-0", "are you free?"),
    ("Hello @O'Brien are you free?", "O'Brien", "operations_officer-0", "Hello are you free?"),  # anywhere (D7)
    ("@Number One are you free?", "Number One", "architect-0", "are you free?"),
    ("@Tucker are you free?", "Tucker", "training_officer-0", "are you free?"),  # the control
])
async def test_a_channel_message_naming_a_member_reaches_that_member(
    text: str, callsign: str, agent_id: str, message: str,
) -> None:
    """D7: a channel reads a mention anywhere, as for a single-word callsign today, and now reads a multi-word name."""
    adapter, runtime = _channel()
    reply = await adapter.handle_message(ChannelMessage(text=text, channel_id="ch1", user_id="u1"))
    assert reply == f"{callsign}: aye"
    sent = [c.args[0] for c in runtime.intent_bus.send.await_args_list]
    assert [(i.intent, i.target_agent_id, i.params["text"]) for i in sent] == [("direct_message", agent_id, message)]
    runtime.process_natural_language.assert_not_awaited()


async def test_a_channel_message_naming_no_member_takes_the_natural_language_path() -> None:
    adapter, runtime = _channel()
    await adapter.handle_message(ChannelMessage(text="@picard hello", channel_id="ch1", user_id="u1"))
    runtime.intent_bus.send.assert_not_awaited()
    assert [c.args[0] for c in runtime.process_natural_language.await_args_list] == ["@picard hello"]


@pytest.fixture
async def paired(tmp_path: Path) -> AsyncIterator[_Rig]:
    """BF-903's rig, with the on-duty Counselor renamed O'Brien through the naming ceremony's path."""
    identities = AgentIdentityRegistry(data_dir=tmp_path / "identity")
    try:
        await identities.start()
        await identities.start(instance_id=INSTANCE_ID, vessel_name=VESSEL_NAME, version="1")
        rig = _Rig(identities, tmp_path)
        rig.runtime.callsign_registry.set_callsign("counselor", "O'Brien")
        assert rig.runtime.callsign_registry.resolve("O'Brien")["agent_id"] == CREW_SLOT  # premise
        yield rig
    finally:
        await identities.stop()


async def test_a_paired_officer_holding_dm_send_reaches_a_multi_word_name(paired: _Rig) -> None:
    """D7: with dm.send, @O'Brien is delivered once, over the real bus, with the message only."""
    await paired.pair("u-2")
    assert await paired.adapter.handle_message(_message("u-2", "@O'Brien are you free?")) == "O'Brien: aye"
    assert [(i.intent, i.target_agent_id, i.params["text"]) for i in paired.delivered] == [
        ("direct_message", CREW_SLOT, "are you free?"),
    ]
    assert paired.processed == []
    assert _refusals(paired.events) == []


async def test_a_paired_officer_without_dm_send_is_still_refused(paired: _Rig) -> None:
    """D7: the capability is checked for the multi-word name too: refused with the code, nothing delivered."""
    await paired.pair("u-3", [CAP_DM_RECEIVE])
    reply = await paired.adapter.handle_message(_message("u-3", "@O'Brien are you free?"))
    assert reply == _PAIRED_DM_REFUSED.format(reason=REFUSED_CAPABILITY)
    assert paired.delivered == []
    assert [p["surface"] for p in _refusals(paired.events)] == [f"channel.{CHANNEL}.dm"]


async def test_the_shell_enters_and_switches_sessions_by_multi_word_names() -> None:
    """Both shell branches read the registry's callsigns: outside a session and inside one."""
    shell, runtime = _make_shell()
    assert isinstance(runtime.callsign_registry, CallsignRegistry)  # premise: the real registry over the default crew
    out = StringIO()
    shell.console = Console(file=out, width=200)
    await shell.execute_command("@O'Brien report")
    assert shell._session_callsign == "O'Brien"
    assert runtime.intent_bus.send.await_args.args[0].params["text"] == "report"
    await shell.execute_command("@Number One status")
    assert shell._session_callsign == "Number One"
    assert runtime.intent_bus.send.await_args.args[0].params["text"] == "status"
    assert "Unknown crew member" not in out.getvalue()


async def test_handle_at_reads_a_multi_word_name() -> None:
    """SessionManager.handle_at reads the registry's callsigns (it has no caller today; A1)."""
    _shell, runtime = _make_shell()
    out = StringIO()
    session = SessionManager()
    await session.handle_at("@Number One", runtime, Console(file=out, width=200))
    assert session.callsign == "Number One"
    assert "1:1 with Number One" in out.getvalue()
    assert "Unknown crew member" not in out.getvalue()
