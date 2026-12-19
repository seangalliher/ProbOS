"""AD-1427 S2b3 (#2075): an agent is shown the id of its own recalled episodes that the retraction rule would count.

The switch against the registered tool; each episode kind against the real rule on a real EpisodicMemory; the inputs of
episode_citation and is_episode_citation; the memory section byte-equal to the base section without a citation,
through the renderer, the AD-1028 goldens of the direct message and Ward Room prompts, the proactive prompt and the
proactive chain's ANALYZE and COMPOSE steps; both own-episode recall builders off and armed; the census of the key's
writers; and the chain from a recalled episode shown with its id, through the agentic executor and the registry, to a
settlement row that counts it. No LLM runs.
"""

from __future__ import annotations

import ast
import logging
import re
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.open_conflicts import ConflictState
from probos.cognitive.retraction_rule import (
    EPISODE_CITATION_KEY,
    EPISODE_CITATION_LEGEND,
    Reason,
    citations_shown,
    episode_citation,
    is_episode_citation,
)
from probos.cognitive.source_governance import RetrievalStrategy, compute_source_framing
from probos.cognitive.sub_task import SubTaskType
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import BeliefRevisionConfig, SystemConfig
from probos.tools.belief_conflicts_tool import TOOL_ID, register_belief_conflicts_tool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from probos.types import IntentMessage, LLMResponse, RecallScore
from probos.ward_room.cut_notice import MEMORY_SOURCE_KEY
from tests.test_ad1028_context_assembler import (
    _GOLDEN_DIR,
    dm_observation,
    make_dm_agent,
    make_wr_agent,
    wr_observation,
)
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_ad1427_s2b1_settle_and_retraction_rule import (
    BONES,
    BONES_UUID,
    EPISODES,
    _bare,
    _episode,
    _settle,
    _stores,
)
from tests.test_bf1020_s3_episode_sources import _chain_agent, _Recaller
from tests.test_proactive import _make_loop, _make_mock_agent, _make_mock_runtime

BY_ID = {episode.id: episode for episode in EPISODES}
CITE = "episode:" + "0123456789abcdef" * 2  # a stored id's usual form: uuid4().hex, 32 characters (types.py:696)
MARKERS = "[verified] = corroborated by ship's log, [unverified] = not yet corroborated."
QUESTION = "Which coolant figure is right?"
_CITABLE = re.compile(r"episode:[0-9A-Za-z_-]{1,64}")
PLAIN = {"input": "Loop 4 reads 44 C.", "reflection": "", "source": "direct", "verified": True}
ANCHORED = {
    "input": "", "reflection": "Heard of a variance.", "source": "secondhand", "verified": False, "age": "2 hours",
    "anchor_channel": "engineering", "anchor_department": "engineering", "anchor_participants": "Reyes",
    "anchor_trigger": "duty_cycle", MEMORY_SOURCE_KEY: "[source: your post 1a2b3c4d.]",
}
NOT_CITATIONS: dict[str, Any] = {
    "none": None, "empty": "", "int": 7, "mock": MagicMock(), "tag-alone": "episode:", "id-65": "episode:" + "a" * 65,
    "space": "episode:ep 1", "newline": "episode:ep\n1", "trailing-newline": "episode:ep-1\n",
    "record": "record:manuals/coolant.md", "upper-tag": "EPISODE:ep-1", "lead-space": " episode:ep-1",
    "colon-in-id": "episode:ep:1", "surrogate": "episode:\U0000d800", "non-ascii": "episode:\U000000e9",
    "str-subclass": type("_Text", (str,), {})("episode:ep-1"),
}
CITATIONS = {"uuid-hex": CITE, "one": "episode:a", "id-64": "episode:" + "a" * 64, "dash-underscore": "episode:ep_1-A"}


def _armed(mode: str = "shadow", *, captain: bool = False, enabled: bool = True) -> BeliefRevisionConfig:
    return BeliefRevisionConfig(open_conflicts_enabled=enabled, retraction_rule=mode, captain_counts_as_source=captain)


def _cites(memory: dict[str, Any]) -> bool:
    value = memory.get(EPISODE_CITATION_KEY)
    return type(value) is str and _CITABLE.fullmatch(value) is not None


def _section(memories: list[dict[str, Any]], framing: Any = None) -> list[str]:
    """The memory section as the base renderer builds it (cognitive_agent.py:10825-10889 at 25223f471, transcribed,
    for memories with no AD-1226 ref), with this slice's decision for a valid citation: the id in its header and the
    legend once after the marker lines. Without a citation this is the base section: T6 holds it to the AD-1028
    goldens, captured from the renderer before this slice."""
    guard = CognitiveAgent._confabulation_guard
    if framing:
        lines = [framing.header, framing.instruction, guard(framing.authority)]
    else:
        lines = [
            "=== SHIP MEMORY (your experiences aboard this vessel) ===",
            "These are YOUR experiences. Do NOT confuse with training knowledge.",
            guard(None),
        ]
    legend = [EPISODE_CITATION_LEGEND] if any(_cites(memory) for memory in memories) else []
    lines += ["Markers: [direct] = you experienced it, [secondhand] = you heard about it.", MARKERS, *legend, ""]
    forms = (("anchor_channel", "{}"), ("anchor_department", "{} dept"), ("anchor_participants", "with {}"),
             ("anchor_trigger", "re: {}"))
    for memory in memories:
        parts = [f"{memory['age']} ago"] if memory.get("age") else []
        parts += [form.format(memory[key]) for key, form in forms if memory.get(key)]
        verified = "verified" if memory.get("verified") else "unverified"
        cited = f" | {memory[EPISODE_CITATION_KEY]}" if _cites(memory) else ""
        header = f"  [{memory.get('source', 'direct')} | {verified}{cited}]"
        lines.append(header + (f" [{' | '.join(parts)}]" if parts else ""))
        lines.append(f"    {memory.get('input', '') or memory.get('reflection', '')}")
        source_line = memory.get(MEMORY_SOURCE_KEY)
        if type(source_line) is str and source_line:
            lines.append(f"    {source_line}")
    return [*lines, "", "=== END SHIP MEMORY ==="]


def _without_age(memories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The memories without AD-502's age (a clock reading), for comparisons across two recalls."""
    return [{key: value for key, value in memory.items() if key != "age"} for memory in memories]


async def _dm_recall(memory: Any, belief: BeliefRevisionConfig | None = None) -> list[dict[str, Any]]:
    """BONES's real recall for a direct message, as tests/test_bf1020_s3_episode_sources.py drives it."""
    config = SystemConfig() if belief is None else SystemConfig(belief_revision=belief)
    runtime = SimpleNamespace(config=config, episodic_memory=memory, ontology=None, registry=None)
    agent = _Recaller.__new__(_Recaller)
    agent.id, agent.sovereign_id, agent.agent_type, agent._runtime = BONES, BONES_UUID, "recall_test", runtime
    agent._question_classifier = agent._retrieval_strategy_selector = agent._spreading_activation = None
    intent = IntentMessage(intent="direct_message", params={"text": QUESTION}, target_agent_id=BONES)
    with patch("probos.crew_utils.is_crew_agent", return_value=True):
        observation = await agent._recall_relevant_memories(intent, {"intent": "direct_message", "params": intent.params})
    return _without_age(observation.get("recent_memories") or [])


async def _gathered(episode: Any, belief: BeliefRevisionConfig | None) -> dict[str, Any]:
    """The real proactive context for BONES, the ranking call returning ``episode`` (as tests/test_proactive.py drives
    _gather_context); with ``belief`` None the runtime's config stays the MagicMock it is there."""
    agent = _make_mock_agent(agent_id=BONES)
    agent.sovereign_id = BONES_UUID
    rt = _make_mock_runtime(agents=[agent])
    if belief is not None:
        rt.config.belief_revision = belief
    rt.episodic_memory.count_for_agent = AsyncMock(return_value=1)
    rt.episodic_memory.recall_weighted = AsyncMock(return_value=[RecallScore(episode=episode, composite_score=0.5)])
    loop = _make_loop()
    loop.set_runtime(rt)
    return await loop._gather_context(agent, 0.7)


async def _read_back(tmp_path: Path, episode_id: str) -> Any:
    """The episode as a real EpisodicMemory stores it and reads it back."""
    async with _stores(tmp_path, episodes=(BY_ID[episode_id],)) as s:
        [episode] = await s.memory.get_by_ids([episode_id])
    return episode


# --- T1: the switch is the tool's ability to settle -----------------------------------------------------------------


@pytest.mark.parametrize("captain", [False, True], ids=["captain-false", "captain-true"])
@pytest.mark.parametrize("mode", ["off", "shadow", "enforce"])
@pytest.mark.parametrize("enabled", [True, False], ids=["enabled", "disabled"])
def test_citations_are_shown_exactly_while_the_registered_tool_can_settle(enabled: bool, mode: str, captain: bool) -> None:
    belief = _armed(mode, captain=captain, enabled=enabled)
    rule = _bare(mode, captain=captain)
    registered = register_belief_conflicts_tool(
        ToolRegistry(), enabled=belief.open_conflicts_enabled, agents=MagicMock(), rule=rule,
    )
    assert citations_shown(belief) is (registered and rule.mode != "off")
    assert citations_shown(SystemConfig(belief_revision=belief).belief_revision) is citations_shown(belief)


@pytest.mark.parametrize("belief", [
    None, MagicMock(), SimpleNamespace(),
    SimpleNamespace(open_conflicts_enabled=1, retraction_rule="shadow"),
    SimpleNamespace(open_conflicts_enabled="true", retraction_rule="enforce"),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule="SHADOW"),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule="shadow "),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule="armed"),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule=["shadow"]),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule=MagicMock()),
], ids=["none", "mock", "bare", "one-not-true", "str-true", "upper-mode", "spaced-mode", "unknown-mode", "list-mode",
        "mock-mode"])
def test_no_citation_is_shown_for_a_value_that_is_not_the_armed_setting(belief: Any) -> None:
    assert citations_shown(belief) is False


# --- T2: shown exactly where the real rule counts ------------------------------------------------------------------


@pytest.mark.parametrize("captain", [False, True], ids=["captain-false", "captain-true"])
async def test_an_episode_shows_its_citation_exactly_when_the_rule_counts_it(tmp_path: Path, captain: bool) -> None:
    ids = [episode.id for episode in EPISODES]
    async with _stores(tmp_path, episodes=EPISODES) as s:
        read = await s.memory.get_by_ids(ids, for_evidence=True)
        judgement = await s.rule("shadow", captain=captain).judge(BONES, (BONES, BONES_UUID), [f"episode:{i}" for i in ids])
    assert [episode.id for episode in read] == ids  # premise: each episode reads back as the rule reads it
    shown = {episode.id: episode_citation(episode, (BONES, BONES_UUID), captain_counts=captain) for episode in read}
    counted = {verdict.source_id[len("episode:"):] for verdict in judgement.verdicts if verdict.reason is Reason.COUNTED}
    expected = {"ep-direct", "ep-captain-dm", "ep-captain-feedback"} if captain else {"ep-direct"}
    assert {i for i, citation in shown.items() if citation} == counted == expected
    assert all(citation in ("", f"episode:{i}") for i, citation in shown.items())


# --- T3, T4: inputs (rule e) ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("episode_id", "shown"), [
    ("a" * 64, True), (uuid.UUID(int=1).hex, True), (str(uuid.UUID(int=1)), True), ("ep_1-A", True),
    ("reflection-0123456789abcdef", True),
    ("a" * 65, False), ("", False), (" ", False), ("ep 1", False), ("ep\n1", False), ("ep-1\n", False),
    ("ep:1", False), ("ep.1", False), ("\U000000e91", False), ("\U0000d800", False),
], ids=["id-64", "uuid-hex", "uuid-dashed", "dash-underscore", "reflection", "id-65", "empty", "blank", "space",
        "newline", "trailing-newline", "colon", "dot", "non-ascii", "surrogate"])
def test_an_episode_id_is_shown_only_in_the_citable_form(episode_id: str, shown: bool) -> None:
    episode = _episode(episode_id, channel="duty_report")
    assert episode_citation(episode, (BONES_UUID,), captain_counts=False) == (f"episode:{episode_id}" if shown else "")


class _Unreadable:
    id = "ep-1"

    @property
    def agent_ids(self) -> list[str]:
        raise RuntimeError("unreadable")


@pytest.mark.parametrize(("episode", "own_ids", "warned"), [
    (SimpleNamespace(id=None, agent_ids=[BONES_UUID], anchors=None, source="direct"), (BONES_UUID,), 0),
    (SimpleNamespace(id=7, agent_ids=[BONES_UUID], anchors=None, source="direct"), (BONES_UUID,), 0),
    (SimpleNamespace(id=MagicMock(), agent_ids=[BONES_UUID], anchors=None, source="direct"), (BONES_UUID,), 0),
    (_episode("ep-1"), (), 0),
    (_episode("ep-1"), (None, 5, ""), 0),
    (_episode("ep-1"), ("someone-else",), 0),
    (SimpleNamespace(id="ep-1", agent_ids=BONES_UUID, anchors=None, source="direct"), (BONES_UUID,), 0),
    (_episode("ep-1"), None, 1),
    (_Unreadable(), (BONES_UUID,), 1),
], ids=["id-none", "id-int", "id-mock", "no-own-ids", "own-ids-not-text", "another-agent", "agent-ids-a-str",
        "own-ids-none", "raising"])
def test_an_episode_that_is_not_the_agents_own_or_cannot_be_judged_shows_nothing(
    episode: Any, own_ids: Any, warned: int, caplog: Any,
) -> None:
    caplog.set_level(logging.WARNING, logger="probos.cognitive.retraction_rule")
    assert episode_citation(episode, own_ids, captain_counts=True) == ""
    assert len([record for record in caplog.records if record.levelno == logging.WARNING]) == warned


@pytest.mark.parametrize(("value", "expected"), [
    *((value, False) for value in NOT_CITATIONS.values()), *((value, True) for value in CITATIONS.values()),
], ids=[*NOT_CITATIONS, *CITATIONS])
def test_a_value_is_a_citation_only_in_the_citable_form(value: Any, expected: bool) -> None:
    assert is_episode_citation(value) is expected


# --- T5 to T7, T10: the renderer and its five callers (rule k) ------------------------------------------------------


@pytest.mark.parametrize("framed", [False, True], ids=["unframed", "framed"])
def test_the_memory_section_is_the_base_section_without_a_citation_and_adds_the_id_and_the_legend_with_one(
    framed: bool,
) -> None:
    """Rendered through AD-979d's holder contract: an object with ``_confabulation_guard`` and ``_runtime`` alone."""
    framing = compute_source_framing(strategy=RetrievalStrategy.NONE) if framed else None
    holder = SimpleNamespace(_confabulation_guard=CognitiveAgent._confabulation_guard, _runtime=None)

    def render(memories: list[dict[str, Any]]) -> list[str]:
        return CognitiveAgent._format_memory_section(holder, memories, source_framing=framing)

    base = render([PLAIN, ANCHORED])
    assert base == _section([PLAIN, ANCHORED], framing) and EPISODE_CITATION_LEGEND not in base
    for name, value in NOT_CITATIONS.items():
        assert render([{**PLAIN, EPISODE_CITATION_KEY: value}, ANCHORED]) == base, name
    one = [PLAIN, {**ANCHORED, EPISODE_CITATION_KEY: CITE}]
    cited = render(one)
    assert cited == _section(one, framing) and len(cited) == len(base) + 1
    at = cited.index(MARKERS)
    assert cited[at + 1 : at + 3] == [EPISODE_CITATION_LEGEND, ""] and cited.count(EPISODE_CITATION_LEGEND) == 1
    [header] = [line for line in cited if CITE in line]
    assert header == (
        f"  [secondhand | unverified | {CITE}] [2 hours ago | engineering | engineering dept | with Reyes | re: duty_cycle]"
    )
    assert len(header) - len(header.replace(f" | {CITE}", "")) == 43  # " | " and the 40-character citation
    both = [{**PLAIN, EPISODE_CITATION_KEY: "episode:ep-1"}, {**ANCHORED, EPISODE_CITATION_KEY: CITE}]
    assert render(both) == _section(both, framing) and render(both).count(EPISODE_CITATION_LEGEND) == 1
    assert EPISODE_CITATION_LEGEND.isascii() and EPISODE_CITATION_LEGEND.isprintable()
    assert len(EPISODE_CITATION_LEGEND) == 87


@pytest.mark.parametrize("path", ["dm", "wr"])
async def test_the_direct_message_and_ward_room_prompts_are_their_goldens_without_a_citation_and_cite_with_one(
    path: str,
) -> None:
    make, observe = (make_dm_agent, dm_observation) if path == "dm" else (make_wr_agent, wr_observation)
    golden = (_GOLDEN_DIR / f"{path}_golden.txt").read_text(encoding="utf-8")
    observation = observe()
    base_block = "\n".join(_section(observation["recent_memories"]))
    assert golden.count(base_block) == 1  # the transcription is the base renderer
    assert await make()._build_user_message(observation) == golden
    cited = observe()
    cited["recent_memories"][0][EPISODE_CITATION_KEY] = CITE
    cited_block = "\n".join(_section(cited["recent_memories"]))
    assert f"  [direct | verified | {CITE}]" in cited_block
    assert await make()._build_user_message(cited) == golden.replace(base_block, cited_block)


async def test_the_proactive_prompt_changes_by_the_cited_section_alone() -> None:
    def think(memories: list[dict[str, Any]]) -> dict[str, Any]:
        return {"intent": "proactive_think", "params": {
            "trust_score": 0.7, "agency_level": "suggestive", "rank": "ensign",
            "context_parts": {"recent_memories": memories},
        }}

    plain_memories = [PLAIN, ANCHORED]
    cited_memories = [PLAIN, {**ANCHORED, EPISODE_CITATION_KEY: CITE}]
    plain = await make_dm_agent()._build_user_message(think(plain_memories))
    cited = await make_dm_agent()._build_user_message(think(cited_memories))
    base_block, cited_block = "\n".join(_section(plain_memories)), "\n".join(_section(cited_memories))
    assert plain.count(base_block) == 1 and CITE not in plain and EPISODE_CITATION_LEGEND not in plain
    assert cited == plain.replace(base_block, cited_block)


@pytest.mark.parametrize("armed", [False, True], ids=["off", "armed"])
async def test_the_proactive_chain_shows_analyze_and_compose_the_section_its_context_holds(
    tmp_path: Path, armed: bool,
) -> None:
    """The real _gather_context builds the memory, the real perceive and _recall_relevant_memories carry it to the top
    level, and the real _execute_chain_with_intent_routing formats it for ANALYZE (triage, cognitive_agent.py:6684) and
    again for COMPOSE (phase 2, :6457 through :6840), as tests/test_bf1020_s3_episode_sources.py drives it."""
    episode = await _read_back(tmp_path, "ep-direct")
    context = await _gathered(episode, _armed() if armed else None)
    memories, framing = context["recent_memories"], context.get("_source_framing")
    chain_agent, steps = _chain_agent()
    message = IntentMessage(
        intent="proactive_think", params={"context_parts": context, "trust_score": 0.7}, target_agent_id=BONES,
    )
    observation = await chain_agent.perceive(message)
    observation = await chain_agent._recall_relevant_memories(message, observation)
    await chain_agent._execute_chain_with_intent_routing(observation)
    [analyzed] = steps[SubTaskType.ANALYZE].memories
    [composed] = steps[SubTaskType.COMPOSE].memories
    assert analyzed == composed == "\n".join(_section(memories, framing))
    assert ("| episode:ep-direct]" in analyzed) is armed and (EPISODE_CITATION_LEGEND in analyzed) is armed


# --- T8, T9: the two builders, off and armed -----------------------------------------------------------------------


@pytest.mark.parametrize(("episode_id", "belief", "shown"), [
    ("ep-direct", None, False),
    ("ep-direct", {"mode": "off"}, False),
    ("ep-direct", {"enabled": False}, False),
    ("ep-direct", {}, True),
    ("ep-direct", {"mode": "enforce"}, True),
    ("ep-crew-dm", {}, False),
    ("ep-secondhand", {}, False),
    ("ep-captain-dm", {"mode": "enforce"}, False),
    ("ep-captain-dm", {"mode": "enforce", "captain": True}, True),
], ids=["direct-default", "direct-mode-off", "direct-disabled", "direct-shadow", "direct-enforce", "crew-dm",
        "secondhand", "captain-dm-not-counted", "captain-dm-counted"])
async def test_the_direct_message_recall_sets_the_citation_only_while_armed_and_on_an_episode_the_rule_counts(
    tmp_path: Path, episode_id: str, belief: dict[str, Any] | None, shown: bool,
) -> None:
    async with _stores(tmp_path, episodes=(BY_ID[episode_id],)) as s:
        base = await _dm_recall(s.memory)
        recalled = await _dm_recall(s.memory, None if belief is None else _armed(**belief))
    assert [memory["input"] for memory in base] == [f"coolant reading {episode_id}"]  # premise: the episode is recalled
    assert all(EPISODE_CITATION_KEY not in memory for memory in base)
    assert recalled == ([{**base[0], EPISODE_CITATION_KEY: f"episode:{episode_id}"}] if shown else base)


@pytest.mark.parametrize(("episode_id", "belief", "shown"), [
    ("ep-direct", None, False),
    ("ep-direct", {"mode": "off"}, False),
    ("ep-direct", {}, True),
    ("ep-crew-dm", {}, False),
    ("ep-captain-dm", {}, False),
    ("ep-captain-dm", {"captain": True}, True),
], ids=["direct-off", "direct-mode-off", "direct-armed", "crew-dm", "captain-dm-not-counted", "captain-dm-counted"])
async def test_the_proactive_recall_sets_the_citation_as_the_direct_message_recall_does(
    tmp_path: Path, episode_id: str, belief: dict[str, Any] | None, shown: bool,
) -> None:
    episode = await _read_back(tmp_path, episode_id)
    [base] = _without_age((await _gathered(episode, None))["recent_memories"])
    case = _without_age((await _gathered(episode, None if belief is None else _armed(**belief)))["recent_memories"])
    assert base["input"] == f"coolant reading {episode_id}" and EPISODE_CITATION_KEY not in base  # premise
    assert case == [{**base, EPISODE_CITATION_KEY: f"episode:{episode_id}"} if shown else base]


# --- T11: the writers of the key (rule i) --------------------------------------------------------------------------


def test_only_the_two_own_episode_recall_builders_set_the_citation_key() -> None:
    """Every assignment in src to a subscript keyed by EPISODE_CITATION_KEY, by file and function, and every file that
    spells the key's value as a literal. The two own-episode builders are the only writers, so the AD-979d peer recall
    and every other memory dict carry no citation; a new writer changes this set and is added here with its reason.
    Files that name neither are not parsed."""
    root = Path(__file__).parents[1] / "src" / "probos"
    writers: set[tuple[str, str]] = set()
    spelled: set[str] = set()
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        name = path.relative_to(root).as_posix()
        if '"episode_citation"' in text:
            spelled.add(name)
        if "EPISODE_CITATION_KEY" not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Assign) and any(
                    isinstance(target, ast.Subscript) and isinstance(target.slice, ast.Name)
                    and target.slice.id == "EPISODE_CITATION_KEY"
                    for target in inner.targets
                ):
                    writers.add((name, node.name))
    assert writers == {("cognitive/cognitive_agent.py", "_recall_relevant_memories"), ("proactive.py", "_gather_context")}
    assert spelled == {"cognitive/retraction_rule.py"}


# --- T12, T13: shown, cited, counted (rule h) ----------------------------------------------------------------------


class _CiteLLM:
    """Settles the held conflict citing the first episode citation in the prompt it is sent, then answers."""

    def __init__(self, conflict_id: str) -> None:
        self.conflict_id, self.requests, self.cited = conflict_id, [], None

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            found = re.search(r"\| (episode:[0-9A-Za-z_-]{1,64})\]", request.prompt)
            self.cited = found.group(1) if found else None
            sources = [self.cited] if self.cited else []
            call = ToolCallRequest(name=TOOL_ID, arguments=_settle(self.conflict_id, sources=sources), id="cite-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="settled", tokens_used=1, content_blocks=[TextBlock(text="settled")])


async def test_an_agent_shown_its_episode_id_cites_it_and_the_settlement_counts_it_through_the_executor(
    tmp_path: Path,
) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path, episodes=(BY_ID["ep-direct"],)) as s:
            memories = await _dm_recall(s.memory, _armed("enforce"))
            section = "\n".join(make_dm_agent()._format_memory_section(memories))
            cid = s.hold()
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))
            llm = _CiteLLM(cid)
            outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
                agent_id=BONES, instructions="Work the task.", task_text=f"{section}\n\nSettle the held conflict.",
                runtime=_agentic_runtime(tool_registry=registry, permission_store=permissions),
                department="medical", rank="ensign", max_iterations=3, tier="standard",
            )
            entry = s.bones.working_memory.held_conflicts.get(cid)
            rows = await s.rows()
    finally:
        await permissions.stop()
    assert "| episode:ep-direct]" in section and EPISODE_CITATION_LEGEND in section
    assert llm.cited == "episode:ep-direct"
    assert outcome.stopped_reason == "complete" and outcome.denied_tools == []
    assert (entry.state, entry.kept.value) == (ConflictState.SETTLED, "other")
    assert rows[-1]["data"]["sources"] == [["episode:ep-direct", "episode", "counted"]]


@pytest.mark.parametrize(("episode_id", "captain", "reason"), [
    ("ep-direct", False, "counted"),
    ("ep-crew-dm", False, "message"),
    ("ep-ward", False, "message"),
    ("ep-secondhand", False, "secondhand"),
    ("ep-unsourced", False, "no_source_recorded"),
    ("ep-captain-dm", False, "captain_not_counted"),
    ("ep-captain-dm", True, "counted"),
    ("ep-captain-feedback", True, "counted"),
], ids=["direct", "crew-dm", "ward-room", "secondhand", "unsourced", "captain-dm-not-counted", "captain-dm-counted",
        "captain-feedback-counted"])
async def test_an_episode_is_shown_with_its_id_exactly_when_citing_it_counts(
    tmp_path: Path, episode_id: str, captain: bool, reason: str,
) -> None:
    """The agent cites the episode's real id whether or not it was shown (as an agent that had it from elsewhere
    would), so the rule's verdict is read for every kind."""
    async with _stores(tmp_path, episodes=(BY_ID[episode_id],)) as s:
        memories = await _dm_recall(s.memory, _armed("enforce", captain=captain))
        section = "\n".join(make_dm_agent()._format_memory_section(memories))
        cid = s.hold()
        registry = ToolRegistry()
        rule = s.rule("enforce", captain=captain)
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=rule)
        settled = await registry.check_and_invoke(
            BONES, TOOL_ID, _settle(cid, sources=[f"episode:{episode_id}"]), agent_department="medical",
        )
        rows = await s.rows()
    assert [memory["input"] for memory in memories] == [f"coolant reading {episode_id}"]  # premise: recalled
    shown = f" | episode:{episode_id}]" in section
    assert rows[-1]["data"]["sources"] == [[f"episode:{episode_id}", "episode", reason]]
    assert shown is (reason == "counted") and (EPISODE_CITATION_LEGEND in section) is shown
    assert (settled.error is None) is (reason == "counted")  # enforce: adopting the other claim needs a counted source
