"""BF-1020 S3 (#1931): a recalled Ward Room memory names its source record and says when its text is cut.

The unit tests build episodes as MessageStore and ThreadManager store them. The integration tests run a real
WardRoomService and a real EpisodicMemory on tmp_path: the store makes the reply or thread episode, the memory
persists it and reads it back, the agent's real recall path recalls it (for the proactive context, the ranking call
returns the episode the real memory read back, as tests/test_proactive.py drives _gather_context), and the real memory
section renders it; the id taken from the rendered line is then looked up through the real Ward Room. No LLM runs and
no test waits on the clock.
"""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.output_grounding import cited_ids, shown_hex_runs
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import composer_world_text
from probos.config import FirewallConfig, SystemConfig
from probos.events import EventType
from probos.types import AnchorFrame, Episode, IntentDescriptor, IntentMessage, RecallScore
from probos.ward_room import WardRoomService
from probos.ward_room.content_firewall import _PHANTOM_THREAD_RE, ContentFirewall
from probos.ward_room.cut_notice import (
    EPISODE_KEPT_CHARS,
    EPISODE_TEXT_CHARS,
    MEMORY_SOURCE_KEY,
    episode_source_notice,
    episode_text_counts,
)
from probos.ward_room.lookup import (
    LOOKUP_FOUND,
    MAX_OWN_RUNS_CHECKED,
    MAX_RAW_MATCHES,
    own_record_grounding,
    render_lookup,
)
from tests.test_proactive import _make_loop, _make_mock_agent, _make_mock_runtime

AGENT = "builder_builder_0_abc"
CALLSIGN = "Forge"
REF = "1a2b3c4d-0000-4000-8000-000000000001"
MARK = "1a2b3c4d"
HEAD = "[Ward Room reply] Engineering - Forge: "
BODY = ("Coolant loop table:\n" + "".join(f"| loop {n:03d} | {40 + n % 60} C | nominal |\n" for n in range(1, 200)))[
    :4023
]
UNCOUNTED = f"[source: your post {MARK}; its length was not recorded, so part of it may not be shown here.]"
QUESTION = "Which loop runs hottest?"
LABEL = "[UNVERIFIED \u2014 "  # the firewall's label at the start of a flagged body (messages.py and threads.py hold the dash)
_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open store keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


def _cut(shown: int, total: int, record: str, mark: str) -> str:
    return f"[cut: {shown:,} of {total:,} characters of {record} {mark}; the rest is not shown here.]"


def _reply(
    body: str,
    *,
    counts: bool = True,
    origin: str = f"wr-post:{REF}",
    user_input: str | None = None,
    outcomes: list[dict[str, Any]] | None = None,
) -> Episode:
    """A reply episode as MessageStore stores it: user_input ends with the body's first 500 characters."""
    outcome: dict[str, Any] = {"intent": "ward_room_post", "success": True, "is_reply": True}
    if counts:
        outcome.update(episode_text_counts(body[:500], body))
    return Episode(
        user_input=HEAD + body[:500] if user_input is None else user_input,
        timestamp=1_765_000_000.0,
        agent_ids=[AGENT],
        outcomes=[outcome] if outcomes is None else outcomes,
        reflection=f"Forge replied in thread 'Coolant readings': {body[:300]}",
        anchors=AnchorFrame(
            channel="ward_room", trigger_type="ward_room_reply", source_origin_id=origin, thread_id="thread-1",
        ),
    )


def _thread(title: str = "Coolant table", body: str = "y" * 3402) -> Episode:
    """A thread episode as ThreadManager stores it: user_input ends with the title."""
    return Episode(
        user_input=f"[Ward Room] Engineering - Forge: {title}",
        agent_ids=[AGENT],
        outcomes=[{"intent": "ward_room_post", "is_reply": False, **episode_text_counts(title, f"{title}\n{body}")}],
        anchors=AnchorFrame(channel="ward_room", trigger_type="ward_room_post", source_origin_id=f"wr-thread:{REF}"),
    )


class _Recaller(CognitiveAgent):
    """A minimal crew agent, as tests/test_ad1226_recall_artifact.py builds one for the real recall path."""

    agent_type = "recall_test"
    _handled_intents = {"direct_message"}
    instructions = "You are a test agent."
    intent_descriptors = [
        IntentDescriptor(name="direct_message", params={"text": "input"}, description="DM", tier="domain"),
    ]


def _recaller(runtime: Any) -> _Recaller:
    agent = _Recaller.__new__(_Recaller)
    agent.id = AGENT
    agent.sovereign_id = AGENT
    agent.agent_type = "recall_test"
    agent._runtime = runtime
    agent._question_classifier = None
    agent._retrieval_strategy_selector = None
    agent._spreading_activation = None
    return agent


async def _recall(memory: EpisodicMemory) -> list[dict[str, Any]]:
    """The agent's real recall for a direct message, driven as tests/test_ad1226_recall_artifact.py drives it."""
    runtime = SimpleNamespace(config=SystemConfig(), episodic_memory=memory, ontology=None, registry=None)
    intent = IntentMessage(intent="direct_message", params={"text": QUESTION}, target_agent_id=AGENT)
    observation = {"intent": "direct_message", "params": intent.params}
    with patch("probos.crew_utils.is_crew_agent", return_value=True):
        observation = await _recaller(runtime)._recall_relevant_memories(intent, observation)
    return observation.get("recent_memories") or []


async def _memory(tmp_path: Path) -> EpisodicMemory:
    memory = EpisodicMemory(db_path=str(tmp_path / "episodes.db"))
    await memory.start()
    _STARTED.append(memory)
    return memory


async def _vessel(tmp_path: Path) -> SimpleNamespace:
    """A real EpisodicMemory, and a real Ward Room that stores its episodes there; AGENT is subscribed to a channel."""
    memory = await _memory(tmp_path)
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"), episodic_memory=memory)
    await ward_room.start()
    _STARTED.append(ward_room)
    channel = (await ward_room.list_channels())[0]
    await ward_room.subscribe(AGENT, channel.id)
    return SimpleNamespace(memory=memory, ward_room=ward_room, channel=channel)


async def _long_reply(vessel: SimpleNamespace) -> tuple[Any, Any, Episode]:
    """The Captain opens a thread and AGENT replies with BODY; returns the thread, the post and AGENT's stored episode."""
    thread = await vessel.ward_room.create_thread(
        vessel.channel.id, "captain", "Coolant readings", "Post each loop's reading.", author_callsign="Captain",
    )
    post = await vessel.ward_room.create_post(thread.id, AGENT, BODY, author_callsign=CALLSIGN)
    [stored] = await vessel.memory.recent_for_agent(AGENT, k=5)
    assert len(BODY) == 4023 and stored.user_input.endswith(BODY[:500])  # premise: the episode keeps the first 500
    assert (stored.outcomes[0][EPISODE_TEXT_CHARS], stored.outcomes[0][EPISODE_KEPT_CHARS]) == (4023, 500)
    return thread, post, stored


def _line_after_text(rendered: list[str], memory: dict[str, Any]) -> str:
    return rendered[rendered.index(f"    {memory['input']}") + 1]


@pytest.mark.parametrize(("input_shown", "shown"), [(200, 200 - len(HEAD)), (500, 500 - len(HEAD))])
def test_a_cut_reply_memory_counts_the_characters_shown_and_names_its_post(input_shown: int, shown: int) -> None:
    assert len(BODY) == 4023 and len(HEAD) == 39  # premise
    assert episode_source_notice(_reply(BODY), input_shown) == _cut(shown, 4023, "your post", MARK)


def test_a_reply_memory_that_shows_the_whole_post_names_it_with_no_counts() -> None:
    assert episode_source_notice(_reply("Loop 4 reads 44 C."), 200) == f"[source: your post {MARK}.]"


def test_a_thread_memory_counts_the_title_a_newline_and_the_body() -> None:
    assert episode_source_notice(_thread(), 200) == _cut(13, 3416, "your thread's opening post", MARK)


@pytest.mark.parametrize("episode", [
    _reply(BODY, counts=False),
    Episode(user_input=HEAD + BODY[:500], outcomes=None, anchors=_reply(BODY).anchors),
], ids=["no_keys", "outcomes_not_a_list"])
def test_a_memory_stored_without_counts_names_its_post_and_says_its_length_was_not_recorded(episode: Any) -> None:
    assert episode_source_notice(episode, 200) == UNCOUNTED


@pytest.mark.parametrize("episode", [
    Episode(
        user_input="[Proactive thought] Forge: loop 4 runs hot",
        anchors=AnchorFrame(channel="duty_report", trigger_type="proactive_think", source_origin_id=f"wr-post:{REF}"),
    ),
    Episode(
        user_input=HEAD + "Loop 4 reads 44 C.",
        anchors=AnchorFrame(channel="duty_report", trigger_type="ward_room_reply", source_origin_id=f"wr-post:{REF}"),
    ),
    Episode(
        user_input="[Peer echo] Your reply was similar to Reyes's recent post (similarity 91%)",
        anchors=AnchorFrame(channel="ward_room", trigger_type="peer_repetition"),
    ),
    _reply(BODY, origin=""),
    _reply(BODY, origin="wr-post:"),
    _reply(BODY, origin=f"wr-thread:{REF}"),
    Episode(user_input=HEAD + "Loop 4 reads 44 C.", anchors=None),
    _reply(BODY, user_input=""),
    _reply(BODY, counts=False, user_input=""),
    _reply(BODY, user_input="Loop 4 reads 44 C."),
    MagicMock(),
], ids=[
    "thought", "other_channel", "peer_echo", "no_id", "empty_id", "other_kind", "no_anchors", "redacted",
    "redacted_uncounted", "counts_over_the_text", "mock",
])
def test_no_line_for_a_memory_that_is_not_of_the_agents_own_record_or_holds_no_text_of_it(episode: Any) -> None:
    assert episode_source_notice(episode, 200) == ""


@pytest.mark.parametrize(("whole", "kept"), [(4023, True), ("4023", 500), (4023, -1), (400, 500)])
def test_counts_that_are_not_whole_numbers_in_order_read_as_not_recorded(whole: Any, kept: Any) -> None:
    outcomes = [{"intent": "ward_room_post", EPISODE_TEXT_CHARS: whole, EPISODE_KEPT_CHARS: kept}]
    assert episode_source_notice(_reply(BODY, outcomes=outcomes), 200) == UNCOUNTED


@pytest.mark.parametrize("input_shown", [True, -1, 200.0])
def test_a_shown_length_that_is_not_an_int_of_zero_or_more_gives_no_line(input_shown: Any) -> None:
    assert episode_source_notice(_reply(BODY), input_shown) == ""


def test_each_line_cites_only_the_record_mark_and_never_reads_thread_then_an_id() -> None:
    lines = [
        episode_source_notice(_reply(BODY), 200),
        episode_source_notice(_reply("Loop 4 reads 44 C."), 200),
        episode_source_notice(_reply(BODY, counts=False), 200),
        episode_source_notice(_thread(), 200),
    ]
    assert all(lines)  # premise: each form gives a line
    for line in lines:
        assert cited_ids(line) == (MARK,)
        assert _PHANTOM_THREAD_RE.findall(line) == []
        assert "ward_room_lookup" not in line


def test_the_memory_section_prints_the_line_under_the_memory_text_and_nothing_else() -> None:
    agent = _recaller(None)
    plain = {"input": HEAD + "Loop 4 reads 44 C.", "reflection": "", "source": "direct"}
    base = agent._format_memory_section([plain])
    assert base[-3:] == [f"    {plain['input']}", "", "=== END SHIP MEMORY ==="]  # premise: the text ends the memory
    line = f"[source: your post {MARK}.]"
    assert agent._format_memory_section([{**plain, MEMORY_SOURCE_KEY: line}]) == [*base[:-2], f"    {line}", *base[-2:]]
    for value in ("", None, MagicMock()):
        assert agent._format_memory_section([{**plain, MEMORY_SOURCE_KEY: value}]) == base


@pytest.mark.parametrize("params", [
    {"context_parts": {"recent_memories": [{"input": "Loop 4 runs hot."}], "_source_framing": "framing"}},
    {"context_parts": {}},
    {"trust_score": 0.7},
], ids=["both", "neither", "no_context_parts"])
async def test_the_proactive_recall_carries_the_contexts_memories_and_framing_to_the_top_level_and_recalls_nothing(
    params: dict[str, Any],
) -> None:
    """The proactive loop's memories travel in params.context_parts; the chain entries read the top level (BF-189)."""
    memory = MagicMock()  # any recall would be recorded here
    runtime = SimpleNamespace(config=SystemConfig(), episodic_memory=memory, ontology=None, registry=None)
    intent = IntentMessage(intent="proactive_think", params=params, target_agent_id=AGENT)
    observation = {"intent": "proactive_think", "params": params}
    with patch("probos.crew_utils.is_crew_agent", return_value=True):
        carried = await _recaller(runtime)._recall_relevant_memories(intent, observation)
    context_parts = params.get("context_parts", {})
    assert carried is observation
    for key in ("recent_memories", "_source_framing"):
        if key in context_parts:
            assert carried[key] is context_parts[key]
        else:
            assert key not in carried
    assert memory.method_calls == []


async def test_a_long_reply_is_recalled_with_its_cut_and_the_id_on_the_line_reads_it_whole(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.ward_room.messages")
    vessel = await _vessel(tmp_path)
    thread, post, stored = await _long_reply(vessel)
    assert (
        f"BF-1020 S3: reply episode for post {post.id[:8]} keeps 500 of the post's 4023 characters (store: stored)"
        in caplog.text
    )

    memories = await _recall(vessel.memory)

    [memory] = [m for m in memories if MEMORY_SOURCE_KEY in m]
    start = len(stored.user_input) - 500
    line = _cut(200 - start, 4023, "your post", post.id[:8])
    assert (memory["input"], memory[MEMORY_SOURCE_KEY]) == (stored.user_input[:200], line)
    rendered = _recaller(None)._format_memory_section(memories)
    assert _line_after_text(rendered, memory) == f"    {line}"
    quoted = re.search(r"of your post (\S+);", _line_after_text(rendered, memory))
    assert quoted is not None
    ref = quoted.group(1)
    found = await vessel.ward_room.lookup_record(AGENT, ref)
    text = render_lookup(found)
    assert found.outcome == LOOKUP_FOUND
    assert f"Post {post.id} in thread {thread.id}" in text and BODY[:4000] in text
    assert ref in shown_hex_runs(composer_world_text({"_formatted_memories": "\n".join(rendered)}, []))


async def test_a_thread_the_agent_opened_is_recalled_naming_its_opening_post(tmp_path: Path) -> None:
    vessel = await _vessel(tmp_path)
    title, body = "Coolant loop table, all loops", BODY[:3000]
    thread = await vessel.ward_room.create_thread(vessel.channel.id, AGENT, title, body, author_callsign=CALLSIGN)
    [stored] = await vessel.memory.recent_for_agent(AGENT, k=5)
    assert stored.user_input.endswith(title) and len(stored.user_input) <= 200  # premise: recall shows the whole title

    memories = await _recall(vessel.memory)

    [memory] = [m for m in memories if MEMORY_SOURCE_KEY in m]
    line = _cut(len(title), len(title) + 1 + len(body), "your thread's opening post", thread.id[:8])
    assert memory[MEMORY_SOURCE_KEY] == line
    rendered = _recaller(None)._format_memory_section(memories)
    assert _line_after_text(rendered, memory) == f"    {line}"
    found = await vessel.ward_room.lookup_record(AGENT, thread.id[:8])
    assert found.outcome == LOOKUP_FOUND and body in render_lookup(found)


async def test_the_proactive_context_carries_the_line_for_a_recalled_reply(tmp_path: Path) -> None:
    vessel = await _vessel(tmp_path)
    _, post, stored = await _long_reply(vessel)
    assert len(stored.user_input) > 500  # premise: the proactive recall trims this memory's input
    agent = _make_mock_agent(agent_id=AGENT)
    rt = _make_mock_runtime(agents=[agent])
    rt.episodic_memory.count_for_agent = AsyncMock(return_value=1)
    rt.episodic_memory.recall_weighted = AsyncMock(return_value=[RecallScore(episode=stored, composite_score=0.5)])
    loop = _make_loop()
    loop.set_runtime(rt)

    context = await loop._gather_context(agent, 0.7)

    [memory] = context["recent_memories"]
    line = _cut(1000 - len(stored.user_input), 4023, "your post", post.id[:8])
    assert (memory["input"], memory[MEMORY_SOURCE_KEY]) == (stored.user_input[:500] + " [trimmed]", line)
    rendered = _recaller(None)._format_memory_section(context["recent_memories"])
    assert _line_after_text(rendered, memory) == f"    {line}"


async def test_a_reply_memory_stored_before_the_counts_reads_back_naming_its_post(tmp_path: Path) -> None:
    memory_store = await _memory(tmp_path)
    await memory_store.store(_reply(BODY, counts=False))
    [stored] = await memory_store.recent_for_agent(AGENT, k=5)
    assert EPISODE_TEXT_CHARS not in stored.outcomes[0]  # premise: an episode as the base store built it
    assert stored.anchors is not None and stored.anchors.source_origin_id == f"wr-post:{REF}"

    memories = await _recall(memory_store)

    [memory] = [m for m in memories if MEMORY_SOURCE_KEY in m]
    assert memory[MEMORY_SOURCE_KEY] == UNCOUNTED


class _ChainStep:
    """QUERY, ANALYZE or COMPOSE with no model call. Each records the memory section its context holds (what analyze.py
    and compose.py read, ``_formatted_memories``); COMPOSE also records BF-922's world text (its user prompt without
    the ANALYZE result)."""

    def __init__(self, sub_task_type: SubTaskType, result: dict[str, Any]) -> None:
        self.sub_task_type, self.result = sub_task_type, result
        self.memories: list[str] = []
        self.prompts: list[str] = []

    async def __call__(self, spec: Any, context: dict[str, Any], prior: list[SubTaskResult]) -> SubTaskResult:
        self.memories.append(context.get("_formatted_memories", "<absent>"))
        if self.sub_task_type == SubTaskType.COMPOSE:
            self.prompts.append(composer_world_text(context, prior))
        return SubTaskResult(sub_task_type=self.sub_task_type, name=spec.name, success=True, result=dict(self.result))


def _chain_agent() -> tuple[Any, dict[SubTaskType, _ChainStep]]:
    """A CognitiveAgent whose executor runs the three stand-ins; EVALUATE and REFLECT are optional and skipped."""
    steps = {
        SubTaskType.QUERY: _ChainStep(SubTaskType.QUERY, {}),
        SubTaskType.ANALYZE: _ChainStep(
            SubTaskType.ANALYZE, {"intended_actions": ["ward_room_post"], "contribution_assessment": "RESPOND"},
        ),
        SubTaskType.COMPOSE: _ChainStep(SubTaskType.COMPOSE, {"output": "Loop 4 still runs hot."}),
    }
    executor = SubTaskExecutor(config=None)
    for sub_task_type, step in steps.items():
        executor.register_handler(sub_task_type, step)
    agent: Any = CognitiveAgent(agent_id=AGENT, instructions="Test instructions.", runtime=None)
    agent.agent_type = "engineering_officer"
    agent.callsign = CALLSIGN
    agent.set_sub_task_executor(executor)
    return agent, steps


async def test_the_proactive_chain_shows_analyze_and_compose_the_memories_and_the_line_the_proactive_context_holds(
    tmp_path: Path,
) -> None:
    """The real _gather_context builds the memory (as I3), the real perceive nests it under params.context_parts, the
    real _recall_relevant_memories carries it to the top level, and the real _execute_chain_with_intent_routing formats
    it for ANALYZE (triage) and again for COMPOSE (phase 2, the same observation). The control skips the recall: the
    chain then shows no memory, as at base."""
    vessel = await _vessel(tmp_path)
    _, post, stored = await _long_reply(vessel)
    agent = _make_mock_agent(agent_id=AGENT)
    rt = _make_mock_runtime(agents=[agent])
    rt.episodic_memory.count_for_agent = AsyncMock(return_value=1)
    rt.episodic_memory.recall_weighted = AsyncMock(return_value=[RecallScore(episode=stored, composite_score=0.5)])
    loop = _make_loop()
    loop.set_runtime(rt)
    context = await loop._gather_context(agent, 0.7)
    [memory] = context["recent_memories"]
    line = memory[MEMORY_SOURCE_KEY]
    framing = context.get("_source_framing")
    assert line == _cut(1000 - len(stored.user_input), 4023, "your post", post.id[:8])  # premise: the S3 line
    assert framing is not None and framing.header  # premise: the context holds the recall's framing

    def think() -> IntentMessage:
        return IntentMessage(
            intent="proactive_think", params={"context_parts": context, "trust_score": 0.7}, target_agent_id=AGENT,
        )

    control_agent, control = _chain_agent()
    skipped = await control_agent.perceive(think())
    assert "recent_memories" not in skipped and "_source_framing" not in skipped  # premise: perceive nests them only
    await control_agent._execute_chain_with_intent_routing(skipped)
    assert control[SubTaskType.ANALYZE].memories == [""]  # premise: without the carry the chain shows no memory
    assert control[SubTaskType.COMPOSE].memories == [""]

    chain_agent, steps = _chain_agent()
    message = think()
    observation = await chain_agent.perceive(message)
    observation = await chain_agent._recall_relevant_memories(message, observation)
    await chain_agent._execute_chain_with_intent_routing(observation)

    [analyzed] = steps[SubTaskType.ANALYZE].memories
    [composed] = steps[SubTaskType.COMPOSE].memories
    assert analyzed == composed  # phase 2 formats the same observation again; nothing empties it
    assert framing.header in analyzed and f"    {memory['input']}\n    {line}" in analyzed
    [prompt] = steps[SubTaskType.COMPOSE].prompts
    assert f"## Your Episodic Memories\n\n{composed}" in prompt
    assert post.id[:8] in shown_hex_runs(prompt)  # BF-922's world text grounds the id the line names


def _firewall_over(vessel: SimpleNamespace) -> MagicMock:
    """The default content firewall over authors at 0.5, below scan_trust_threshold (0.65), on the posts and the
    threads as startup/finalize.py wires it; returns its event sink."""
    trust = MagicMock()
    trust.get_score = MagicMock(return_value=0.5)
    emit = MagicMock()
    firewall = ContentFirewall(trust_network=trust, emit_event_fn=emit, config=FirewallConfig())
    vessel.ward_room._messages.set_content_firewall(firewall)
    vessel.ward_room._threads.set_content_firewall(firewall)
    return emit


def _flagged_authors(emit: MagicMock) -> list[str]:
    return [
        call.args[1]["agent_id"] for call in emit.call_args_list
        if call.args and call.args[0] == EventType.CONTENT_CONTAGION_FLAGGED.value
    ]


def _flag_events(emit: MagicMock, author: str) -> list[tuple[list[str], str]]:
    """The (reasons, severity) of each flag event that names ``author``."""
    return [
        (call.args[1]["reasons"], call.args[1]["severity"]) for call in emit.call_args_list
        if call.args and call.args[0] == EventType.CONTENT_CONTAGION_FLAGGED.value and call.args[1]["agent_id"] == author
    ]


def _named(line: str) -> str:
    """The 8 characters a memory line names its record by."""
    found = re.search(r"your (?:post|thread's opening post) ([0-9a-f]{8})[;.]", line)
    assert found is not None, line
    return found.group(1)


class _Rows:
    def __init__(self, rows: list[tuple[str]]) -> None:
        self._rows = rows

    async def __aenter__(self) -> _Rows:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def fetchall(self) -> list[tuple[str]]:
        return list(self._rows)


class _Db:
    """What own_record_grounding reads: each query is recorded and answered with the rows given for its table."""

    def __init__(self, *, posts: tuple[str, ...] = (), threads: tuple[str, ...] = (), fail: bool = False) -> None:
        self.queries: list[tuple[str, tuple[Any, ...]]] = []
        self._rows = {"posts": [(i,) for i in posts], "threads": [(i,) for i in threads]}
        self._fail = fail

    def execute(self, sql: str, params: tuple[Any, ...]) -> _Rows:
        if self._fail:
            raise RuntimeError("database is locked")
        self.queries.append((sql, params))
        return _Rows(self._rows["threads" if "FROM threads" in sql else "posts"])


@pytest.mark.parametrize("kind", ["reply", "thread"])
async def test_a_post_citing_its_authors_own_records_by_the_ids_its_memories_name_is_stored_with_no_label(
    tmp_path: Path, kind: str,
) -> None:
    """The ids come from the lines of the author's own episodes as the real EpisodicMemory reads them back; the author
    looks nothing up, so S2's grounding holds none of them. Each write goes to a fresh destination."""
    vessel = await _vessel(tmp_path)
    _, post, stored = await _long_reply(vessel)
    opened = await vessel.ward_room.create_thread(
        vessel.channel.id, AGENT, "Coolant loop table", "Loop 4 runs hot.", author_callsign=CALLSIGN,
    )
    [thread_episode] = [
        episode for episode in await vessel.memory.recent_for_agent(AGENT, k=5)
        if episode.anchors is not None and episode.anchors.source_origin_id == f"wr-thread:{opened.id}"
    ]
    post_mark = _named(episode_source_notice(stored, 200))
    thread_mark = _named(episode_source_notice(thread_episode, 200))
    assert (post_mark, thread_mark) == (post.id[:8], opened.id[:8])  # premise: each line names its record
    emit = _firewall_over(vessel)
    assert vessel.ward_room._lookup_grounding.grounding_text(AGENT) == ""  # premise: nothing looked up
    citing = f"My post {post_mark} and my thread {thread_mark} hold the loop table."

    async def write(author: str) -> str:
        if kind == "thread":  # a new thread's context is its title
            return (await vessel.ward_room.create_thread(vessel.channel.id, author, "Loop table again", citing)).body
        dest = await vessel.ward_room.create_thread(
            vessel.channel.id, "captain", "Current record", "Compare the table.", author_callsign="Captain",
        )
        return (await vessel.ward_room.create_post(dest.id, author, citing)).body

    other = await write("medic-1")
    assert other.startswith(LABEL) and "phantom_thread_ref" in other, "premise: the context holds neither id"
    assert await write(AGENT) == citing
    assert _flagged_authors(emit) == ["medic-1"]


@pytest.mark.parametrize(("case", "reason"), [("invented", "ungrounded_hex_ids"), ("another_author", "phantom_thread_ref")])
async def test_an_invented_id_or_another_authors_record_beside_an_own_record_is_still_labelled(
    tmp_path: Path, case: str, reason: str,
) -> None:
    vessel = await _vessel(tmp_path)
    captains, post, _ = await _long_reply(vessel)
    _firewall_over(vessel)
    body = {
        "invented": f"My post {post.id[:8]} cites e1e2e3e4 and f5f6f7f8.",
        "another_author": f"My post {post.id[:8]} answers thread {captains.id[:8]}.",
    }[case]
    dest = await vessel.ward_room.create_thread(
        vessel.channel.id, "captain", "Current record", "Compare the table.", author_callsign="Captain",
    )
    assert (await vessel.ward_room.create_post(dest.id, AGENT, body)).body == f"{LABEL}{reason}] {body}"


@pytest.mark.parametrize(("author", "body", "with_db"), [
    (AGENT, "Read the loop table.", True),
    ("", "Read aa11bb22.", True),
    (AGENT, "Read aa11bb22.", False),
], ids=["no_run", "blank_author", "no_db"])
async def test_own_record_grounding_gives_nothing_and_asks_nothing_without_a_run_an_author_or_a_store(
    author: str, body: str, with_db: bool,
) -> None:
    db = _Db(posts=(REF,), threads=(REF,))
    assert await own_record_grounding(db if with_db else None, author, body) == ""
    assert db.queries == []


async def test_own_record_grounding_gives_nothing_and_logs_when_a_query_fails(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger="probos.ward_room.lookup")
    assert await own_record_grounding(_Db(fail=True), AGENT, "Read aa11bb22.") == ""
    assert f"BF-1020 S3: own-record grounding for {AGENT[:8]} failed" in caplog.text


async def test_own_record_grounding_asks_at_most_its_bound_of_runs_ids_with_a_letter_first() -> None:
    letters = [f"a{n:05d}" for n in range(1, MAX_OWN_RUNS_CHECKED + 3)]
    db = _Db()
    assert await own_record_grounding(db, AGENT, " ".join(["20261208", *letters])) == ""
    expected = letters[:MAX_OWN_RUNS_CHECKED]
    assert [params for _, params in db.queries] == [
        (AGENT, 6, run, MAX_RAW_MATCHES) for run in expected for _ in ("posts", "threads")
    ]
    assert [sql.split(" WHERE ")[0] for sql, _ in db.queries] == (
        ["SELECT id FROM posts", "SELECT id FROM threads"] * MAX_OWN_RUNS_CHECKED
    )
    assert all(sql.endswith("WHERE author_id = ? AND substr(id, 1, ?) = ? LIMIT ?") for sql, _ in db.queries)


async def test_own_record_grounding_gives_each_own_post_id_and_each_own_thread_also_after_the_word_thread(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.ward_room.lookup")
    post_id, thread_id = "a1b2c3d4-0000-4000-8000-000000000001", "b5c6d7e8-0000-4000-8000-000000000002"
    db = _Db(posts=(post_id,), threads=(thread_id,))
    grounding = await own_record_grounding(db, AGENT, "Read a1b2c3d4 and b5c6d7e8.")
    assert grounding == f"{post_id} thread {thread_id}"
    assert f"BF-1020 S3: a post by {AGENT[:8]} names 2 of its own records" in caplog.text


@pytest.mark.parametrize("kind", ["reply", "thread"])
async def test_a_citation_after_the_word_thread_of_an_own_thread_the_context_holds_as_a_bare_id_is_stored_with_no_label(
    tmp_path: Path, kind: str,
) -> None:
    """The phantom check needs the text ``thread <id>`` in the context; a bare id there grounds the hex check only. The
    destination's context holds the bare id: a reply's in another member's earlier post, a new thread's in its title.
    Each write goes to a fresh destination."""
    vessel = await _vessel(tmp_path)
    emit = _firewall_over(vessel)
    own = await vessel.ward_room.create_thread(
        vessel.channel.id, AGENT, "Coolant loop table", "Loop 4 runs hot.", author_callsign=CALLSIGN,
    )
    mark = own.id[:8]
    body = f"As I wrote in thread {mark}, loop 4 runs hot."
    title = f"Re [{mark}] table"

    async def write(author: str) -> tuple[str, str]:
        """Writes ``body`` as ``author``; returns the destination's context text and the stored body."""
        if kind == "thread":
            return title, (await vessel.ward_room.create_thread(vessel.channel.id, author, title, body)).body
        dest = await vessel.ward_room.create_thread(
            vessel.channel.id, "captain", "Current record", "Compare the table.", author_callsign="Captain",
        )
        seed = await vessel.ward_room.create_post(dest.id, "medic-1", f"See [{mark}] for the table.", author_callsign="Doc")
        assert seed.body == f"See [{mark}] for the table."  # premise: the seed is stored plain
        return seed.body, (await vessel.ward_room.create_post(dest.id, author, body)).body

    context, other = await write("medic-2")
    assert mark in shown_hex_runs(context) and f"thread {mark}" not in context  # premise: the bare id only
    assert other == f"{LABEL}phantom_thread_ref] {body}", "premise: the first scan over that context flags it"
    assert (await write(AGENT))[1] == body
    assert AGENT not in _flagged_authors(emit)


@pytest.mark.parametrize("kind", ["reply", "thread"])
async def test_the_label_and_the_flag_event_carry_the_last_scans_reasons_and_severity(tmp_path: Path, kind: str) -> None:
    """Own-record grounding changes the scan: the citation of the author's own thread after the word thread is grounded
    and the three invented ids stay ungrounded, so the reasons drop from two (medium) to one (low). Each write goes to a
    fresh destination, so a labelled body never enters the next write's context."""
    vessel = await _vessel(tmp_path)
    emit = _firewall_over(vessel)
    own = await vessel.ward_room.create_thread(
        vessel.channel.id, AGENT, "Coolant loop table", "Loop 4 runs hot.", author_callsign=CALLSIGN,
    )
    body = f"As I wrote in thread {own.id[:8]}, loops e1e2e3e4, f5f6f7f8 and a9a8a7a6 run hot."

    async def write(author: str) -> str:
        if kind == "thread":
            return (await vessel.ward_room.create_thread(vessel.channel.id, author, "Loop table again", body)).body
        dest = await vessel.ward_room.create_thread(
            vessel.channel.id, "captain", "Current record", "Compare the table.", author_callsign="Captain",
        )
        return (await vessel.ward_room.create_post(dest.id, author, body)).body

    assert await write("medic-1") == f"{LABEL}ungrounded_hex_ids, phantom_thread_ref] {body}", "premise: first scan"
    assert _flag_events(emit, "medic-1") == [(["ungrounded_hex_ids", "phantom_thread_ref"], "medium")]  # premise
    assert await write(AGENT) == f"{LABEL}ungrounded_hex_ids] {body}"
    assert _flag_events(emit, AGENT) == [(["ungrounded_hex_ids"], "low")]
