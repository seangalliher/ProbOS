"""AD-1460 (#2343): before a Captain's question in a group chat ends, at most two members who were not heard are asked once.

The real group_chat_fanout runs over a real ChatThreadStore, IntentBus, ontology and CrewAttentionShadow. A member is a
handler with a set answer, or a real CognitiveAgent where a test is about the member itself; the model is a stand-in. A
line marked "premise" asserts what a test's name takes for granted.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

import probos.cognitive.context_manifest as context_manifest
import probos.routers.thread_fanout as thread_fanout
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.counselor import CounselorAgent, CounselorProfileStore
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_WARD_ROOM, CrewAttentionShadow
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.cognitive.journal import CognitiveJournal
from probos.config import CommunicationsConfig, DreamingConfig, GroupChatConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.routing import REL_INTENT, HebbianRouter
from probos.mesh.signal import SignalManager
from probos.ontology import VesselOntologyService
from probos.routers import threads as threads_router
from probos.routers.deps import get_runtime
from probos.threads import ChatThreadStore
from probos.threads.agent_group_chat import AgentGroupChatService
from probos.types import Episode, IntentMessage, IntentResult, LLMRequest, LLMResponse
from tests.fixtures.ad1028_golden._capture_golden import _empty_sensorium

_ONTOLOGY = Path(__file__).parents[1] / "config" / "ontology"
_AGENTS = {
    "scout1": "scout", "bones1": "diagnostician", "arch1": "architect", "ops1": "operations_officer",
    "troi1": "counselor",
}
# By the ship's own post records: bones1 and troi1 share two words with it (health, cognitive), ops1 one (capacity), and
# scout1 and arch1 none.
_QUESTION = "Is the crew's cognitive health slipping, or is it a capacity problem?"
_DECLINE = "[NO_RESPONSE]"
_NOW = 1_000_000.0
# What a real member's turn sends out when it counts as work.
_TRACES = {"skill", "strategy", "procedure_fallback_learning", "task_execution_complete"}


class _Agent:
    def __init__(self, agent_type: str) -> None:
        self.agent_type = agent_type
        self.in_free_time = False


class _Callsigns:
    def get_callsign(self, agent_type: str) -> str:
        return agent_type.title()

    def all_callsigns(self) -> dict[str, str]:
        return {agent_type: agent_type.title() for agent_type in _AGENTS.values()}


class _Memory:
    """Keeps each episode as the real store gives it back: written to its metadata and read from there."""

    def __init__(self) -> None:
        self.episodes: list[Episode] = []

    @property
    def agents(self) -> list[list[str]]:
        return [list(episode.agent_ids) for episode in self.episodes]

    async def store(self, episode: Episode) -> None:
        row = EpisodicMemory._episode_to_metadata(episode)
        self.episodes.append(EpisodicMemory._metadata_to_episode(episode.id, episode.user_input, row))


class _Deliberation:
    """Stands in for the AD-1428 S1 deliberation shadow and keeps the round ends that it is given."""

    def __init__(self) -> None:
        self.round_ends: list[int] = []

    async def record(self, config: Any, **kwargs: Any) -> None:
        self.round_ends = list(kwargs["round_ends"])

    async def record_retractions(self, **kwargs: Any) -> None:
        return None


@dataclass
class _Room:
    root: Path
    store: ChatThreadStore
    runtime: SimpleNamespace
    clock: Callable[[], float]
    agents: dict[str, Any]
    answers: dict[str, str]
    sent: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def asked(self) -> list[str]:
        return [agent_id for agent_id, _ in self.sent]

    def thread(self, participants: list[str] | None = None, **kwargs: Any) -> str:
        return self.store.create_thread(title="watch room", participants=participants or list(_AGENTS), **kwargs).id

    def metadata(self, thread_id: str) -> dict[str, Any]:
        thread = self.store.get_thread(thread_id)
        assert thread is not None
        return dict(thread.metadata)

    async def ask(self, thread_id: str, body: str = _QUESTION, *, opener: str | None = None) -> list[dict[str, Any]]:
        """The Captain's turn ``body`` (or an agent's opening), fanned out."""
        message = self.store.append_message(
            thread_id, author_id=opener or "captain", role="agent" if opener else "captain", body=body,
        )
        return await thread_fanout.group_chat_fanout(
            self.runtime, thread_id, captain_body=body, captain_msg=message, opener_id=opener,
        )


async def _room(
    root: Path, *, quiet: str | None = "invite", answers: dict[str, str] | None = None,
    bones: CognitiveAgent | None = None, **group_chat: Any,
) -> _Room:
    """Five crew members, one speaker a round and no cascade, unless ``group_chat`` says otherwise. ``bones`` is a real
    agent for the place of bones1."""
    root.mkdir(parents=True, exist_ok=True)
    values: dict[str, Any] = {"max_speakers_per_turn": 1, **group_chat}
    if quiet is not None:
        values["quiet_voices"] = quiet
    ontology = VesselOntologyService(_ONTOLOGY, data_dir=root / "ontology-data")
    await ontology.initialize()
    ticks = itertools.count(1)

    def clock() -> float:
        return float(next(ticks))

    agents: dict[str, Any] = {agent_id: _Agent(agent_type) for agent_id, agent_type in _AGENTS.items()}
    if bones is not None:
        agents["bones1"] = bones
    store = ChatThreadStore(root / "threads.db", clock=clock)
    bus = IntentBus(SignalManager(reap_interval=1.0))
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=bus, registry=agents, ontology=ontology, callsign_registry=_Callsigns(),
        project_store=None, trust_network=TrustNetwork(), episodic_memory=_Memory(),
        config=SimpleNamespace(
            group_chat=GroupChatConfig(**values), communications=CommunicationsConfig(), attachments=None,
        ),
        deliberation_shadow=_Deliberation(), independent_convergence=None,
        crew_attention_shadow=CrewAttentionShadow(journal=CognitiveJournal(db_path=None), clock=lambda: _NOW),
    )
    room = _Room(root, store, runtime, clock, agents, answers or {})

    def handler(agent_id: str) -> Callable[[IntentMessage], Awaitable[IntentResult | None]]:
        async def _h(intent: IntentMessage) -> IntentResult | None:
            room.sent.append((agent_id, dict(intent.params)))
            if bones is not None and agent_id == "bones1":
                return await bones.handle_intent(intent)
            return IntentResult(
                intent_id=intent.id, agent_id=agent_id, success=True,
                result=room.answers.get(agent_id, f"finding of {agent_id}"),
            )

        return _h

    for agent_id in _AGENTS:
        bus.subscribe(agent_id, handler(agent_id), intent_names=["direct_message"])
    return room


class _Mind:
    """A model with one answer to everything."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.prompts: list[str] = []

    async def complete(self, request: LLMRequest, **_kwargs: Any) -> LLMResponse:
        self.prompts.append(request.prompt)
        return LLMResponse(content=self.text, model="stand-in", tier=request.tier)


def _member(mind: _Mind, traces: list[str], counselor: CounselorAgent | None = None) -> CognitiveAgent:
    """A real agent for the place of bones1. Each of its turns finds a skill, a strategy and a procedure that is not near
    enough, and ``traces`` gets what the turn sends out."""

    async def nearly(*_args: Any, **_kwargs: Any) -> list[dict[str, Any]]:
        return [{"id": "p1", "name": "stow", "score": 0.1}]

    async def exercised(*_args: Any, **_kwargs: Any) -> None:
        traces.append("skill")

    async def telemetry(*_args: Any) -> dict[str, Any]:
        return {"seen": True}

    member = CognitiveAgent(agent_id="bones1", instructions="Care for the crew.")
    member.agent_type, member.callsign = "diagnostician", "Bones"
    member._llm_client = mind
    member._dispatch_sensorium_async = _empty_sensorium  # type: ignore[method-assign]
    member._runtime = SimpleNamespace(
        config=SystemConfig(), cognitive_journal=None, episodic_memory=MockEpisodicMemory(), ontology=None,
        trust_network=None, recreation_service=None, procedure_store=SimpleNamespace(find_matching=nearly),
        registry=SimpleNamespace(get_by_pool=lambda pool: [counselor] if counselor and pool == "counselor" else []),
        emit_event=lambda kind, data: traces.append(getattr(kind, "value", kind)),
        _introspective_telemetry=SimpleNamespace(
            get_full_snapshot=telemetry, render_telemetry_context=lambda snapshot: "",
        ),
    )
    member._compose_organs()
    member.set_strategy_advisor(SimpleNamespace(
        query_strategies=lambda intent, agent_type: [{"id": "s1"}], format_for_context=lambda strategies: "",
        record_outcome=lambda strategy, agent_type, success: traces.append("strategy"),
    ))
    member._cognitive_skill_catalog = SimpleNamespace(
        find_augmentation_skills=lambda intent, **_kwargs: [SimpleNamespace(name="drill")],
        get_instructions=lambda name: "Do it well.",
    )
    member._skill_bridge = SimpleNamespace(check_proficiency_gate=lambda *_args: True, record_skill_exercise=exercised)
    return member


async def _marks(member: CognitiveAgent, profiles: CounselorProfileStore) -> list[Any]:
    """What a turn can leave on a member, one value for each place."""
    profile = await profiles.load_profile(member.id)
    assert profile is not None
    return [
        member.confidence, (member.meta.success_count, member.meta.failure_count), member.meta.last_active,
        len(member._working_memory._recent_actions), len(member._working_memory.get_active_conclusions()),
        await member._runtime.episodic_memory.count_for_agent(member.id),  # its thoughts
        profile.confabulation_rate,
    ]


def _totals(runtime: Any) -> Any:
    app = FastAPI()
    app.include_router(threads_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return TestClient(app).get("/api/threads/invitation-totals")


async def test_two_quiet_members_are_asked_about_their_own_work(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    await room.ask(room.thread())
    assert room.asked()[0] == "scout1"  # premise: round 0 asks the first of the room
    assert sorted(room.asked()[1:]) == ["bones1", "troi1"]  # and not ops1, which shares one word
    params = dict(room.sent)
    assert params["scout1"]["text"] == _QUESTION and "invited" not in params["scout1"]
    for agent_id, post, work in (
        ("bones1", "Chief Medical Officer (Medical)", "Crew health, cognitive diagnostics, treatment"),
        ("troi1", "Ship's Counselor (Bridge)", "Assess individual agent cognitive health"),
    ):
        text = params[agent_id]["invitation"]
        assert text.startswith(_QUESTION) and post in text and work in text and _DECLINE in text
        assert params[agent_id]["text"] == f"Captain: {_QUESTION}"  # for all that recalls with it or keeps it
        assert params[agent_id]["trigger_speaker"] == ""  # not shown as the Captain's own words
        assert params[agent_id]["invited"] is True and params[agent_id]["is_group_chat"] is True


async def test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    room.thread()  # a thread without an invitation round is not counted
    thread_id = room.thread()
    replies = await room.ask(thread_id)
    assert replies[0]["agent_id"] == "scout1"
    assert sorted(reply["agent_id"] for reply in replies[1:]) == ["bones1", "troi1"]
    marks = {
        message.author_id: message.metadata.get("invited")
        for message in room.store.list_messages(thread_id) if message.role == "agent"
    }
    assert marks == {"scout1": None, "bones1": True, "troi1": True}
    assert room.runtime.deliberation_shadow.round_ends == [1, 3]
    answer = _totals(room.runtime)
    assert (answer.status_code, answer.json()) == (200, {"threads": 1, "asked": 2, "added": 2})


@pytest.mark.parametrize("state", ["empty", "unavailable"])
async def test_the_totals_of_an_empty_and_of_a_missing_store(tmp_path: Path, state: str) -> None:
    room = await _room(tmp_path)
    if state == "unavailable":
        room.runtime.chat_thread_store = None
    answer = _totals(room.runtime)
    assert (answer.status_code, answer.json()) == (
        (200, {"threads": 0, "asked": 0, "added": 0}) if state == "empty"
        else (503, {"detail": "Chat thread store not available"})
    )


async def test_a_decline_leaves_nothing_that_names_the_member(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    room = await _room(tmp_path, answers={"bones1": _DECLINE, "troi1": f"Nothing new from my side. {_DECLINE}"})
    caplog.set_level(logging.INFO, logger=thread_fanout.logger.name)
    shadow = room.runtime.crew_attention_shadow
    before = shadow.stats()
    thread_id = room.thread()
    replies = await room.ask(thread_id)
    assert sorted(room.asked()[1:]) == ["bones1", "troi1"]
    assert [reply["agent_id"] for reply in replies] == ["scout1"]
    assert [message.author_id for message in room.store.list_messages(thread_id)] == ["captain", "scout1"]
    assert room.runtime.episodic_memory.agents == [["scout1"]]
    assert shadow.stats() == before
    assert room.metadata(thread_id) == {"invitations": 2}
    assert room.store.invitation_totals() == {"threads": 1, "asked": 2, "added": 0}
    lines = [record.getMessage() for record in caplog.records if "AD-1460" in record.getMessage()]
    assert len(lines) == 1 and lines[0].endswith("invited=2 added=0")
    assert not any(name in lines[0] for name in ("bones1", "troi1", "Diagnostician", "Counselor"))


@pytest.mark.parametrize("answer", [_DECLINE, "[no_response]", ""], ids=["exact", "lowercase", "empty"])
async def test_a_decline_leaves_no_mark_on_a_real_member(tmp_path: Path, answer: str) -> None:
    """The member's whole turn runs. The ordinary turn after it, which is answered, shows that each place is connected."""
    profiles = CounselorProfileStore(tmp_path)
    await profiles.start()
    try:
        counselor = CounselorAgent(agent_id="counselor-1", profile_store=profiles)
        mind, traces = _Mind(answer), []
        member = _member(mind, traces, counselor)
        profile = counselor.get_or_create_profile(member.id)
        profile.confabulation_rate = 0.5
        await profiles.save_profile(profile)
        room = await _room(tmp_path, bones=member)
        before = await _marks(member, profiles)
        replies = await room.ask(room.thread())
        await asyncio.sleep(0.01)  # a used skill is counted in a task of its own
        assert "bones1" in room.asked()[1:]
        assert mind.prompts  # premise: its model answered
        assert "bones1" not in [reply["agent_id"] for reply in replies]
        assert await _marks(member, profiles) == before
        assert _TRACES & set(traces) == set()
        assert member._last_fallback_info is None and member._augmentation_skills_used == []  # nor for its next turn
        assert member._working_memory._last_telemetry_snapshot is None  # test_an_invited_answer_... has its premise

        mind.text = "The sleep logs are short."
        await room.ask(room.thread(["bones1", "scout1", "arch1", "ops1", "troi1"]))
        await asyncio.sleep(0.01)
        assert "invited" not in [params for agent_id, params in room.sent if agent_id == "bones1"][-1]
        assert all(new != old for new, old in zip(await _marks(member, profiles), before, strict=True))
        assert _TRACES <= set(traces)
    finally:
        await profiles.stop()


async def test_an_invited_answer_keeps_the_question_and_no_word_of_the_invitation(tmp_path: Path) -> None:
    """The member's working memory as it is persisted, its thoughts, the episodes of the room and its messages."""
    mind = _Mind("The sleep logs are short.")
    member = _member(mind, [])
    room = await _room(tmp_path, bones=member)
    thread_id = room.thread()
    await room.ask(thread_id, "Health?")  # so short that the first hundred characters of the invitation go beyond it
    assert "bones1" in room.asked()[1:]
    invitation = dict(room.sent)["bones1"]["invitation"]
    assert invitation.startswith("Health?\n") and any(invitation in prompt for prompt in mind.prompts)
    kept = json.dumps([
        member._working_memory.to_dict(),
        [repr(episode) for episode in member._runtime.episodic_memory._episodes],
        [repr(episode) for episode in room.runtime.episodic_memory.episodes],
        [[message.body, message.metadata] for message in room.store.list_messages(thread_id)],
    ], default=str)
    assert "Responded to Captain's DM: 'Captain: Health?'" in kept and "[group chat] Captain: Health?" in kept
    words = ("discussion of this question", "not spoken here", "You are asked as", "full answer")
    assert all(word in invitation for word in words)  # premise
    assert [word for word in words if word in kept] == []

    # "anything you remember" is a word of the invitation: it asks for no look at the member's own telemetry.
    assert member._working_memory._last_telemetry_snapshot is None
    await room.ask(room.thread(["bones1", "scout1", "arch1", "ops1", "troi1"]), "Do you remember the health log?")
    assert member._working_memory._last_telemetry_snapshot == {"seen": True}  # premise: in a question it does


async def test_a_declined_invitation_carries_out_nothing_it_holds(tmp_path: Path) -> None:
    note = "[NOTEBOOK watch-log]\nkept\n[/NOTEBOOK]"
    room = await _room(tmp_path, answers={"scout1": f"Noted. {note}", "bones1": f"{note}\n{_DECLINE}"})
    saved: list[str] = []

    async def _save(agent: Any, text: str) -> tuple[str, list[dict[str, Any]]]:
        saved.append(agent.agent_type)
        return text.replace(note, "").strip(), [{"type": "notebook_write"}]

    room.runtime.proactive_loop = SimpleNamespace(extract_and_execute_notebooks=_save)
    await room.ask(room.thread())
    assert sorted(room.asked()[1:]) == ["bones1", "troi1"]
    assert saved == ["scout"]  # premise and point: the note in an answer is saved, the one in a decline is not


async def test_an_invited_answer_is_remembered_and_earns_nothing_in_a_dream(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    for _ in range(2):  # a dream counts a member from two episodes on
        await room.ask(room.thread())
    memory, trust, router = room.runtime.episodic_memory, room.runtime.trust_network, HebbianRouter()
    assert Counter(agent_id for ids in memory.agents for agent_id in ids) == {"scout1": 2, "bones1": 2, "troi1": 2}
    dream = DreamingEngine(router, trust, memory, DreamingConfig(trust_boost=0.1))
    dream._consolidate_trust(memory.episodes)
    dream._replay_episodes(memory.episodes)
    assert [agent_id for agent_id in _AGENTS if trust.get_record(agent_id) is not None] == ["scout1"]
    assert [agent_id for agent_id in _AGENTS if router.get_weight("direct_message", agent_id, REL_INTENT)] == ["scout1"]


async def test_an_invited_member_recalls_with_the_question_and_not_the_scene(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    scene = "--- Current Visual Context ---\n" + "A desk and a lamp. " * 15 + "\n--- End Visual Context ---"
    queries: list[str] = []
    start = context_manifest.start_recall

    def _start(observation: Any, *, query: str, captain_words: bool) -> None:
        queries.append(query)
        start(observation, query=query, captain_words=captain_words)

    monkeypatch.setattr(thread_fanout, "_render_agent_scene_block", lambda runtime, agent_id: scene)
    monkeypatch.setattr(context_manifest, "start_recall", _start)
    room = await _room(tmp_path, bones=_member(_Mind("The sleep logs are short."), []))
    await room.ask(room.thread())
    assert "bones1" in room.asked()[1:]
    assert dict(room.sent)["bones1"]["invitation"].startswith(scene) and len(scene) > 200  # premise
    assert queries == [f"Captain: {_QUESTION}"]


async def test_the_trust_readers_do_not_see_an_invited_reply(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    room = await _room(tmp_path)
    seen: list[list[str]] = []

    def _keep(runtime: Any, thread: Any, replies: list[dict[str, Any]], agent_ids: list[str]) -> None:
        seen.append([reply["agent_id"] for reply in replies])

    monkeypatch.setattr(thread_fanout, "_record_conversation_trust", _keep)
    monkeypatch.setattr(thread_fanout, "_observe_conversation_corrections", _keep)
    replies = await room.ask(room.thread())
    assert len(replies) == 3
    assert seen == [["scout1"], ["scout1"]]


async def test_off_by_default_the_room_is_as_before(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def _refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("nobody is invited while the setting is off")

    monkeypatch.setattr(thread_fanout, "_invite_quiet_voices", _refuse, raising=False)
    room = await _room(tmp_path, quiet=None)
    thread_id = room.thread()
    replies = await room.ask(thread_id)
    assert [reply["agent_id"] for reply in replies] == ["scout1"] == room.asked()
    assert room.sent[0][1]["text"] == _QUESTION and "invited" not in room.sent[0][1]
    assert room.metadata(thread_id) == {}
    assert all("invited" not in message.metadata for message in room.store.list_messages(thread_id))
    assert room.runtime.deliberation_shadow.round_ends == [1]


async def test_the_turns_are_those_of_today_and_the_invited_ones(tmp_path: Path) -> None:
    asked: dict[str | None, list[str]] = {}
    marker = 0
    for quiet in (None, "invite"):
        room = await _room(tmp_path / str(quiet), quiet=quiet, agent_reactivity_enabled=True)
        thread_id = room.thread()
        await room.ask(thread_id)
        asked[quiet] = room.asked()
        marker = room.metadata(thread_id).get("invitations", 0)
    today, invited = asked[None], asked["invite"][len(asked[None]):]
    assert len(today) > 1  # premise: the cascade ran
    assert asked["invite"][:len(today)] == today
    assert invited and not set(invited) & set(today)
    assert len(invited) == len(set(invited)) == marker <= 2


async def test_a_thread_has_one_invitation_round_also_after_a_restart(tmp_path: Path) -> None:
    room = await _room(tmp_path, answers={"bones1": _DECLINE, "troi1": _DECLINE})
    thread_id = room.thread()
    await room.ask(thread_id)
    assert sorted(room.asked()[1:]) == ["bones1", "troi1"]
    for restart in (False, True):
        if restart:
            room.store = room.runtime.chat_thread_store = ChatThreadStore(room.root / "threads.db", clock=room.clock)
        count = len(room.sent)
        await room.ask(thread_id)
        again = room.asked()[count:]
        assert len(again) == 1  # round 0 alone
        # premise: someone could still have been invited
        assert {"bones1", "troi1", "ops1"} - room.store.agent_authors(thread_id) - set(again)
    assert room.metadata(thread_id) == {"invitations": 2}
    count = len(room.sent)
    await room.ask(room.thread())
    assert len(room.sent) == count + 3  # another thread has its own


async def test_a_member_who_has_spoken_in_the_thread_is_not_invited(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    thread_id = room.thread()
    for agent_id in ("bones1", "troi1"):
        room.store.append_message(thread_id, author_id=agent_id, role="agent", body=f"earlier words of {agent_id}")
    await room.ask(thread_id)
    assert room.asked()[0] == "scout1"  # premise
    assert room.asked()[1:] == ["ops1"]


@pytest.mark.parametrize("cascade", [False, True], ids=["round0", "cascade"])
async def test_a_member_asked_in_this_turn_who_declined_is_not_asked_again(tmp_path: Path, cascade: bool) -> None:
    room = await _room(tmp_path, answers={"bones1": _DECLINE}, agent_reactivity_enabled=cascade)
    first = ["scout1", "bones1"] if cascade else ["bones1"]
    await room.ask(room.thread([*first, *(agent_id for agent_id in _AGENTS if agent_id not in first)]))
    assert room.asked()[:len(first)] == first  # premise: bones1 was asked in the turn itself
    assert sorted(room.asked()[len(first):]) == ["ops1", "troi1"]


@pytest.mark.parametrize("state", ["free", "cannot-say"])
async def test_a_member_in_free_time_is_passed_over(tmp_path: Path, state: str) -> None:
    room = await _room(tmp_path)
    if state == "free":
        room.agents["bones1"].in_free_time = True
    else:
        del room.agents["bones1"].in_free_time
    await room.ask(room.thread())
    assert room.asked()[0] == "scout1"
    assert sorted(room.asked()[1:]) == ["ops1", "troi1"]


class _CycleAgent(CognitiveAgent):
    """A real agent whose lifecycle is replaced: it notes whether it was in free time and ends as told."""

    agent_type = "ad1460_test"
    instructions = "AD-1460 cycle test agent."
    ends = "return"
    seen: bool | None = None
    held: asyncio.Event | None = None  # a proactive think waits for it

    async def _run_cognitive_lifecycle(self, intent: IntentMessage, *args: Any, **kwargs: Any) -> IntentResult:
        self.seen = self.in_free_time
        if self.held is not None and intent.intent == "proactive_think":
            await self.held.wait()
        if self.ends == "raise":
            raise RuntimeError("ad1460")
        if self.ends == "cancel":
            raise asyncio.CancelledError
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="done")


@pytest.mark.parametrize(
    ("intent", "params", "ends", "free"),
    [
        ("proactive_think", {}, "return", True),
        ("move_required", {"thread_id": "game"}, "return", True),
        ("proactive_think", {"duty": {"duty_id": "watch"}}, "return", False),
        ("direct_message", {"text": "hello"}, "return", False),
        ("proactive_think", {}, "raise", True),
        ("proactive_think", {}, "cancel", True),
    ],
    ids=["think", "game", "duty", "message", "raise", "cancel"],
)
async def test_free_time_lasts_as_long_as_a_free_cycle(intent: str, params: dict, ends: str, free: bool) -> None:
    agent = _CycleAgent()
    agent._runtime = SimpleNamespace(ontology=None)
    agent.ends = ends
    cycle = agent._run_cycle_bound_lifecycle(IntentMessage(intent=intent, params=params))
    if ends == "return":
        await cycle
    else:
        with pytest.raises(RuntimeError if ends == "raise" else asyncio.CancelledError):
            await cycle
    assert agent.seen is free
    assert agent.in_free_time is False


async def test_a_member_whose_free_time_begins_before_it_is_asked_is_passed_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The refresh of the scene stands between the choice and the send; a real free cycle begins in it."""
    member = _CycleAgent(agent_id="bones1")
    member.agent_type, member._runtime, member.held = "diagnostician", SimpleNamespace(ontology=None), asyncio.Event()
    room = await _room(tmp_path, bones=member)
    thread_id = room.thread()
    cycles: list[asyncio.Task[IntentResult]] = []

    async def _refresh(runtime: Any) -> None:
        if "invitations" not in room.metadata(thread_id):
            return
        think = IntentMessage(intent="proactive_think", params={})
        cycles.append(asyncio.create_task(member._run_cycle_bound_lifecycle(think)))
        async with asyncio.timeout(5):
            while member.seen is None:
                await asyncio.sleep(0)

    monkeypatch.setattr(thread_fanout, "_maybe_force_describe_frame", _refresh)
    try:
        await room.ask(thread_id)
        assert room.metadata(thread_id) == {"invitations": 2} and len(cycles) == 1  # premise: two were chosen before
        assert member.in_free_time is True  # premise
        assert room.asked()[1:] == ["troi1"]
    finally:
        member.held.set()
        await asyncio.gather(*cycles)


async def test_a_member_at_the_reaction_ceiling_is_passed_over_and_asking_charges_nothing(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    shadow = room.runtime.crew_attention_shadow
    for number in range(5):  # five reactions empty the shipped bucket (260,000 at 52,000 each)
        shadow.observe(
            IntentMessage(
                intent="ward_room_notification", params={"thread_id": f"ward-{number}"}, target_agent_id="bones1",
            ),
            seam=ATTENTION_SEAM_WARD_ROOM,
        )
    before = shadow.stats()
    thread_id = room.thread()
    assert [shadow.has_room_for_reaction("troi1", thread_id=thread_id) for _ in range(10)] == [True] * 10
    assert shadow.has_room_for_reaction("bones1", thread_id=thread_id) is False
    await room.ask(thread_id)
    assert sorted(room.asked()[1:]) == ["ops1", "troi1"]
    assert shadow.stats() == before


@pytest.mark.parametrize("ledger", ["none", "another-object"])
async def test_without_the_ledger_nobody_is_invited_and_the_log_says_why(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, ledger: str,
) -> None:
    room = await _room(tmp_path)
    room.runtime.crew_attention_shadow = (
        None if ledger == "none" else SimpleNamespace(has_room_for_reaction=lambda agent_id, thread_id: True)
    )
    thread_id = room.thread()
    with caplog.at_level(logging.WARNING, logger=thread_fanout.logger.name):
        await room.ask(thread_id)
    assert room.asked() == ["scout1"] and room.metadata(thread_id) == {}
    assert any("needs cognitive_journal.crew_attention_shadow" in record.getMessage() for record in caplog.records)


@pytest.mark.parametrize(
    ("case", "asked"),
    [
        ("no-question", ["scout1"]), ("task-room", ["scout1"]), ("live-call", ["scout1"]), ("agent-opened", ["bones1"]),
        ("agent-room", ["scout1"]), ("all-asked", sorted(_AGENTS)), ("no-match", ["scout1"]),
    ],
    ids=["no-question", "task-room", "live-call", "agent-opened", "agent-room", "all-asked", "no-match"],
)
async def test_nobody_is_invited_outside_the_rule(tmp_path: Path, case: str, asked: list[str]) -> None:
    """Each case differs from test_two_quiet_members_are_asked_about_their_own_work in the one thing it names."""
    room = await _room(tmp_path, **({"max_speakers_per_turn": 0} if case == "all-asked" else {}))
    thread_id = room.thread(**({"task_id": "task-1"} if case == "task-room" else {}))
    if case == "live-call":
        room.store.set_meeting_active(thread_id, True)
    if case == "agent-room":  # an agent makes the room, and the Captain posts in it later
        made = AgentGroupChatService(
            store=room.store, registry=room.agents, callsign_registry=room.runtime.callsign_registry,
            config=room.runtime.config.group_chat, ontology_provider=lambda: room.runtime.ontology,
        ).create_group_chat(creator_id="scout1", title="watch room", participants=list(_AGENTS))
        assert made.thread is not None and len(made.participants_added) == len(_AGENTS)
        thread_id = made.thread.id
    body = {
        "no-question": "Good work on the crew's cognitive health and on capacity.",
        "no-match": "Where shall the crew eat tonight?",
    }.get(case, _QUESTION)
    await room.ask(thread_id, body, opener="scout1" if case == "agent-opened" else None)
    assert sorted(room.asked()) == asked
    assert "invitations" not in room.metadata(thread_id)


def test_the_round_is_claimed_once_keeps_other_marks_and_goes_with_the_thread(tmp_path: Path) -> None:
    store, other = (ChatThreadStore(tmp_path / "threads.db") for _ in range(2))
    thread_id = store.create_thread(title="room", participants=["a"], metadata={"created_by_agent": "a"}).id
    assert store.claim_invitations(thread_id, 2) is True
    assert other.claim_invitations(thread_id, 1) is False
    thread = store.get_thread(thread_id)
    assert thread is not None and thread.metadata == {"created_by_agent": "a", "invitations": 2}
    store.delete_thread(thread_id)
    assert store.claim_invitations(thread_id, 2) is False
    assert store.invitation_totals() == {"threads": 0, "asked": 0, "added": 0}


async def test_a_failed_invitation_round_returns_what_was_gathered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    room = await _room(tmp_path)

    def _raises(thread_id: str, asked: int) -> bool:
        raise OSError("ad1460")

    monkeypatch.setattr(room.store, "claim_invitations", _raises, raising=False)
    with caplog.at_level(logging.WARNING, logger=thread_fanout.logger.name):
        replies = await room.ask(room.thread())
    assert [reply["agent_id"] for reply in replies] == ["scout1"] == room.asked()
    assert any("AD-1460: the invitation round failed" in record.getMessage() for record in caplog.records)


@pytest.mark.parametrize(
    ("text", "asks"),
    [
        ("What changed since noon?", True), ('He said "why?" and left.', True), ("Decide on the new watch.", True),
        ("Tell me which plan you recommend", True), ("Did you see https://example.test/log?", True),
        ("See https://example.test/log?day=2 for it.", False), ("See https://example.test/log?_=173 for it.", False),
        ("See https://example.test/vote/4 for it.", False), ("Open log?day=2 for it.", False),
        ("See [crew cognitive health log](/api/log?_=173).", False), ("See /api/log?_=173 for it.", False),
        ("See /api/vote for it.", False), ("Open `/api/log?_=173` and `log?` for it.", False),
        ("See [log](/log_(health)?) for it.", False), ("Did you see [the log](/api/log?_=173)?", True),
        ("[Is the log low?](/api/log)", True), ("_Is it low?_ **Tell me.**", True),
        ("Thanks, all.", False), ("The decider was late.", False), ("", False),
        ("See https://example.test/health_vote for it.", False),  # F14 of the third review
        ("See [crew health](/log_(health_(night))?) for it.", False),  # F15 of the third review
        ("Read this:\n~~~\nIs it low?\n~~~", False), ("See [log](file:///D:/crew/log?) for it.", False),
        ("See https://example.test/log? for it.", True),  # the limit: a bare address that ends in a question mark
        ("Open `/api/`vote for it.", False), ("The next step (decide) is yours.", True),
        ("Is it low?\nTell me.", True), ("Is it low?\n\nTell me.", True),
    ],
    ids=[
        "question", "quoted", "decide", "recommend", "asked-link", "link", "cache-buster", "vote-link", "query",
        "relative-link", "path", "vote-path", "code", "brackets", "asked-relative-link", "label", "emphasis", "thanks",
        "part-of-a-word", "empty", "vote-in-a-name", "nested-brackets", "code-block", "file-link", "bare-address-end",
        "joined-to-code", "word-in-brackets", "line-end", "paragraph-end",
    ],
)
def test_what_counts_as_asking(text: str, asks: bool) -> None:
    from probos.cognitive.quiet_voices import asks_something

    assert asks_something(text) is asks


# Addresses that ask nothing in any form, and some that end in a question mark, which ask nothing in each form but bare.
_ADDRESSES = (
    "/api/log?_=173", "/api/vote", "https://example.test/health_vote", "https://example.test/(vote)", "D:\\crew\\vote",
    "log?day=2",
)
_ADDRESSES_WITH_THE_MARK = ("/log?", "https://example.test/log?", "/log_(health_(night))?")


@pytest.mark.parametrize(
    ("form", "after"),
    [
        ("{}", ""), ("`{}`", ""), ("[the log]({})", ""), ('[the log]({} "Is it on?")', ""), ("[the log](<{}>)", ""),
        ("![on?]({})", ""), ("[the log][1]", "\n\n[1]: {}"), ("<{}>", ""),
    ],
    ids=["bare", "code", "link", "titled-link", "angle-link", "image", "reference", "autolink"],
)
def test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do(form: str, after: str) -> None:
    from probos.cognitive.quiet_voices import asks_something

    addresses = _ADDRESSES if form == "{}" else _ADDRESSES + _ADDRESSES_WITH_THE_MARK
    if form == "<{}>":  # only an address with a scheme is a link there
        addresses = tuple(address for address in addresses if address.startswith("https:"))
    expected = {
        (sentence.replace("X", form) + after).replace("{}", address): asks
        for address in addresses
        for sentence, asks in (("See X for it.", False), ("Did you see X?", True), ("Is it low? See X.", True))
    }
    assert {text: asks_something(text) for text in expected} == expected


def test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question() -> None:
    from probos.cognitive.quiet_voices import MAX_QUESTION_CHARS, MemberPost, choose_quiet_voices

    def post(agent_id: str, *work: str) -> MemberPost:
        return MemberPost(agent_id=agent_id, title="Officer", department="Deck", about="", work=work)

    one, two, three = (post(name, "Keep the coolant log") for name in ("one", "two", "three"))
    best = post("best", "Paint the hull", "Keep the coolant log of the reactor")
    other = post("other", "Write the menu")
    question = "Is the coolant of the reactor low? " + "x" * 900
    chosen = choose_quiet_voices(question, [other, one, two, three, best])
    assert list(chosen) == ["best", "one"]
    assert "Your work includes: Keep the coolant log of the reactor\n" in chosen["best"]
    assert chosen["best"].startswith(question[:MAX_QUESTION_CHARS] + "\n")
    # A plural and its singular are one word; the words that many posts have are none.
    assert list(choose_quiet_voices("Which order stands?", [post("orders", "Issue orders")])) == ["orders"]
    assert choose_quiet_voices("What does the crew think of the ship?", [post("crew", "Crew of the ship")]) == {}


def test_the_setting_takes_two_words_and_is_off_by_default() -> None:
    assert GroupChatConfig().quiet_voices == "off"
    assert GroupChatConfig(quiet_voices="invite").quiet_voices == "invite"
    with pytest.raises(ValidationError):
        GroupChatConfig(quiet_voices="on")
