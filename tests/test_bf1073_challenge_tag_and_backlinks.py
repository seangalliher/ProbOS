"""BF-1073 (#2143 F12, F8): the agent-written [CHALLENGE] tag and the backlink scan read a multi-word or apostrophe callsign.

Contract: prompts/bf-1073-challenge-tag-and-backlinks-read-whole-callsigns.md (section 5 names each case). The shipped
names come from the crew profiles through a real CallsignRegistry: "Number One" (architect.yaml) and "O'Brien"
(operations_officer.yaml) are the only shipped callsigns with a space or an apostrophe (N2). The Ward Room router and
the proactive loop run their real readers over a runtime stand-in whose recreation service and Ward Room record calls;
the DM sanity gate, the backlink scan and the Knowledge Browser service are real. No LLM runs and no test waits on the
clock. The tag pattern is read inside each test, so each test fails on its own where the pattern is missing.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos import callsign_grammar
from probos.callsign_grammar import address_pattern, find_mentions, mention_name, mention_pattern
from probos.cognitive.dm_sanity_gate import DmSanityGate
from probos.crew_profile import CallsignRegistry
from probos.knowledge.backlinks import KnowledgeBrowserService, extract_references
from probos.proactive import ProactiveCognitiveLoop
from probos.ward_room_router import WardRoomRouter

_SHIPPED = ("architect", "operations_officer")  # the agent types whose shipped callsign holds a space or an apostrophe
_WORF = SimpleNamespace(id="agent-worf-001", agent_type="security_officer", working_memory=None)


@pytest.fixture
def registry() -> CallsignRegistry:
    """The shipped crew's callsigns, read from config/standing_orders/crew_profiles."""
    reg = CallsignRegistry()
    reg.load_from_profiles()
    return reg


def _tag() -> re.Pattern[str]:
    return callsign_grammar.CHALLENGE_TAG_PATTERN


def _runtime(registry: CallsignRegistry) -> SimpleNamespace:
    """What the readers use of the runtime: a recreation service and a Ward Room that record calls, and the registry."""
    channel = SimpleNamespace(id="rec-ch-001", name="Recreation")
    return SimpleNamespace(
        recreation_service=SimpleNamespace(
            create_game=AsyncMock(return_value={"game_id": "game-001"}),
            get_game_by_player=MagicMock(return_value=None),
        ),
        callsign_registry=registry,
        ward_room=SimpleNamespace(
            list_channels=AsyncMock(return_value=[channel]),
            get_channel_by_name=AsyncMock(return_value=channel),
            create_thread=AsyncMock(return_value=SimpleNamespace(id="th-new-001")),
        ),
    )


def _router(rt: SimpleNamespace) -> WardRoomRouter:
    """A router built as tests/test_recreation_channels.py builds one: an Ensign's trust, recreation from ensign."""
    config = MagicMock()
    config.communications.recreation_min_rank = "ensign"
    trust_network = MagicMock()
    trust_network.get_score = MagicMock(return_value=0.5)
    proactive = MagicMock()
    proactive._runtime = rt
    return WardRoomRouter(
        ward_room=rt.ward_room, registry=MagicMock(), intent_bus=MagicMock(), trust_network=trust_network,
        ontology=None, callsign_registry=rt.callsign_registry, episodic_memory=None, event_emitter=MagicMock(),
        event_log=MagicMock(), config=config, proactive_loop=proactive,
    )


class _Records:
    """The two reads KnowledgeBrowserService makes of the records store."""

    def __init__(self, docs: dict[str, dict[str, Any]]) -> None:
        self._docs = docs

    async def list_entries(self) -> list[dict[str, Any]]:
        return [{"path": path, "frontmatter": doc["frontmatter"]} for path, doc in self._docs.items()]

    async def read_entry(self, path: str, reader_id: str = "") -> dict[str, Any]:
        return self._docs[path]


# --- the tag pattern ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("tag", "expected"), [
    pytest.param("[CHALLENGE @Number One tictactoe]", ("Number One", "tictactoe"), id="space"),
    pytest.param("[CHALLENGE @O'Brien tictactoe]", ("O'Brien", "tictactoe"), id="apostrophe"),
    pytest.param("[CHALLENGE @Worf chess]", ("Worf", "chess"), id="one-word"),
    pytest.param("[CHALLENGE @Ka-Ri chess]", ("Ka-Ri", "chess"), id="hyphen"),
    pytest.param("[CHALLENGE @O'Brien  chess]", ("O'Brien", "chess"), id="two-spaces"),
    pytest.param("[CHALLENGE @" + "x" * 64 + " chess]", ("x" * 64, "chess"), id="64-characters"),
    pytest.param("[CHALLENGE @Number One]", ("Number", "One"), id="no-game-word"),
])
def test_the_tag_reads_the_name_before_the_last_word(tag: str, expected: tuple[str, str]) -> None:
    """N1: the name is the bracket text before the last word, with no trailing space; the last word is the game."""
    match = _tag().search(f"Fair warning. {tag} Your move.")
    assert match is not None and match.groups() == expected


def test_the_shipped_callsigns_with_a_space_or_an_apostrophe_are_these_two(registry: CallsignRegistry) -> None:
    """N2 (premise): of the shipped crew, only these two callsigns can be cut by a one-word reading."""
    held = {agent_type: name for agent_type, name in registry.all_callsigns().items() if " " in name or "'" in name}
    assert held == {"architect": "Number One", "operations_officer": "O'Brien"}


@pytest.mark.parametrize("text", [
    pytest.param("[CHALLENGE @A]B chess]", id="bracket"),
    pytest.param("[CHALLENGE @Number\nOne chess]", id="line-break"),
    pytest.param("[CHALLENGE @" + "x" * 65 + " chess]", id="65-characters"),
    pytest.param("[CHALLENGE @Worf tic-tac-toe]", id="game-not-a-word"),
    pytest.param("[CHALLENGE Worf chess]", id="no-at-sign"),
    pytest.param("[challenge @Worf chess]", id="lower-case-tag"),
])
def test_a_bracket_a_line_break_or_a_long_name_reads_no_tag(text: str) -> None:
    """N3: a bracket or a line break ends no name, a name runs to 64 characters, and the tag stays as it is taught."""
    assert _tag().search(text) is None


def test_the_tag_pattern_is_written_once_in_src() -> None:
    """N4: every reader takes the pattern from callsign_grammar; no other module under src/probos writes the regex."""
    root = Path(callsign_grammar.__file__).resolve().parent
    needle = b"CHALLENGE" + b"\\s"
    found = sorted(path.relative_to(root).as_posix() for path in root.rglob("*.py") if needle in path.read_bytes())
    assert found == ["callsign_grammar.py"]


# --- the readers, with the shipped names ---------------------------------------------------------------------------

@pytest.mark.parametrize("agent_type", _SHIPPED)
async def test_the_ward_room_router_starts_the_game_for_a_shipped_name(registry: CallsignRegistry, agent_type: str) -> None:
    """N5: the Ward Room reader starts the game, titles the thread with the whole name and strips the tag."""
    name = registry.get_callsign(agent_type)
    rt = _runtime(registry)
    text = f"Fancy a game? [CHALLENGE @{name} tictactoe] Your move."
    result = await _router(rt).extract_recreation_commands(_WORF, text, "Worf")
    rt.recreation_service.create_game.assert_awaited_once_with(
        game_type="tictactoe", challenger="Worf", opponent=name, thread_id="th-new-001",
    )
    assert rt.ward_room.create_thread.await_args.kwargs["title"] == f"[Challenge] Worf challenges {name} to tictactoe!"
    assert result == "Fancy a game?  Your move."


@pytest.mark.parametrize("agent_type", _SHIPPED)
async def test_a_reply_body_challenge_starts_the_game_for_a_shipped_name(registry: CallsignRegistry, agent_type: str) -> None:
    """N6: the proactive loop's reply-body reader records the challenge and strips the tag."""
    name = registry.get_callsign(agent_type)
    rt = _runtime(registry)
    loop = ProactiveCognitiveLoop(interval=60)
    loop.set_runtime(rt)
    body, actions = await loop._extract_commands_from_reply(_WORF, f"Fair warning! [CHALLENGE @{name} tictactoe]", "Worf")
    assert actions == [{"action": "challenge", "target": name, "game_type": "tictactoe", "game_id": "game-001"}]
    assert body == "Fair warning!"
    rt.recreation_service.create_game.assert_awaited_once_with(
        game_type="tictactoe", challenger="Worf", opponent=name, thread_id="th-new-001",
    )


@pytest.mark.parametrize("agent_type", _SHIPPED)
def test_the_dm_gate_reads_and_withholds_a_challenge_to_a_shipped_name(registry: CallsignRegistry, agent_type: str) -> None:
    """N7: the DM sanity gate reads the whole name and strips the tag from the text the Captain sees."""
    name = registry.get_callsign(agent_type)
    text = f"Fancy a game? [CHALLENGE @{name} tictactoe] Your move."
    gate = DmSanityGate()
    assert gate.extract_challenge(text) == (name, "tictactoe")
    assert gate.strip_challenge(text) == "Fancy a game?  Your move."


# --- the backlink scan -----------------------------------------------------------------------------------------------

async def test_the_knowledge_browser_links_a_note_to_number_one_and_obrien(registry: CallsignRegistry) -> None:
    """N8: a note that mentions both names references both, and each of their notes is referenced by it."""
    number_one, obrien = (registry.get_callsign(agent_type) for agent_type in _SHIPPED)
    docs = {
        "notebooks/architect/plan.md": {"frontmatter": {"author": number_one}, "content": "Route plan."},
        "notebooks/operations_officer/coolant.md": {"frontmatter": {"author": obrien}, "content": "Coolant loop B."},
        "notebooks/security_officer/audit.md": {
            "frontmatter": {"author": "Worf"}, "content": f"Checked with @{number_one} and @{obrien} first.",
        },
    }
    service = KnowledgeBrowserService(_Records(docs))
    audit = await service.get_backlinks("notebooks/security_officer/audit.md", include_suggested=False)
    assert [(r["kind"], r["target"], r["raw_match"]) for r in audit["references"]] == [
        ("callsign", "number one", "@Number One"), ("callsign", "o'brien", "@O'Brien"),
    ]
    for path in ("notebooks/architect/plan.md", "notebooks/operations_officer/coolant.md"):
        backlinks = await service.get_backlinks(path, include_suggested=False)
        assert backlinks["referenced_by"] == ["notebooks/security_officer/audit.md"]


def test_a_mention_inside_a_word_is_none_and_a_name_in_another_case_reads_whole() -> None:
    """N9: AD-562's lead rule holds (x@O'Brien is no mention), and a known name reads whole in any case, once."""
    out = extract_references(
        "Mail x@O'Brien; ask @number one, then @NUMBER ONE.", {},
        valid_callsigns={"number one", "o'brien"}, valid_topic_slugs=set(),
    )
    assert [(r.target, r.raw_match) for r in out if r.kind == "callsign"] == [("number one", "@number one")]


def test_the_backlink_lead_stays_ascii_under_the_grammars_ignorecase() -> None:
    """N12: U+212A (KELVIN SIGN) is no ASCII letter, so a mention right after it reads."""
    out = extract_references("\u212a@O'Brien", {}, valid_callsigns={"o'brien"}, valid_topic_slugs=set())
    assert [r.target for r in out if r.kind == "callsign"] == ["o'brien"]


# --- the grammar: one name order (F8) and the lead ------------------------------------------------------------------

def test_both_patterns_try_the_longer_of_two_overlapping_names_first() -> None:
    """N10 (F8 control): both patterns read the longer name first, each from a one-shot vocabulary."""
    known = ("Number", "Number One")
    assert find_mentions("@Number One, then @Number.", iter(known)) == ["Number One", "Number"]
    match = address_pattern(iter(known)).match("Number One is on the bridge")
    assert match is not None and mention_name(match) == "Number One"


def test_mention_pattern_puts_the_lead_before_the_at_sign() -> None:
    """N11: the lead stands before the @ in both readings, and no lead leaves the pattern as it was."""
    assert mention_pattern(lead=r"(?<!x)").pattern == r"(?<!x)@(\w+)"
    assert mention_pattern(["", ""], lead=r"(?<!x)", suffix=r"\s*").pattern == r"(?<!x)@(\w+)\s*"
    assert [m.start() for m in mention_pattern(["Worf"], lead=r"(?<!x)").finditer("x@Worf y@Worf")] == [8]
    assert mention_pattern(["Worf"]).pattern == r"@(?:(Worf)(?!\w)|(\w+))"
