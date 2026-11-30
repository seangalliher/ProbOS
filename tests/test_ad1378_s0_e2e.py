"""AD-1378 S0 (M5), crossing the seams: a real agentic run for an allowlisted agent offers ``play_synth_phrase``, a scripted model
calls it, the real host client drives the real worker loop with the stand-in engine, a real ``RecordsStore`` holds the take, and the
Captain's next chat message, appended to a real ``ChatThreadStore``, is bound as the verdict. No hardware, no sound, no network.

Only the model and the engine are scripted. The runtime is wired by the real ``_wire_creative_expression`` and ``_wire_music``; the
executor, the loop, the registry, the tool, the host client, the worker's own request loop and its curve and note-event helpers, the
practice record service, the writer, the records store and the thread store are the shipped ones. The only clock-dependent step is
the verdict window, so the steps that decide it are separated by 0.1 s, well over the 15.6 ms tick of ``time.time`` on Windows.
"""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

from probos.api_models import ChatRequest
from probos.audio.expressive.phrase import Phrase
from probos.audio.expressive.protocol import encode_play
from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import RecordsConfig
from probos.consensus.trust import TrustNetwork
from probos.execution.command_escalation import DISPATCHED_WORK_ITEM_RUN
from probos.execution.turn_provenance import captain_conversation
from probos.cognitive.dm_sanity_gate import DmSanityGate
from probos.knowledge.records_store import RecordsStore
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.routers.agents import agent_chat
from probos.routers.chat import chat
from probos.routers.crew import crew_grant_tool
from probos.skills.violin.intent import read_take_request
from probos.skills.violin.performer import RULES_SHA256, perform
from probos.startup import finalize as finalize_module
from probos.threads import ChatThreadStore
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from probos.tools.synth_phrase_tool import SYNTH_TOOL_ID, SYNTH_WITHHELD_CONTEXT_KEYS, SynthPhraseTool
from probos.types import AgentState, IntentMessage, IntentResult
from tests.test_ad1378_s0_synth_tool import (  # noqa: F401  (``workers`` is a fixture)
    HANG_GUARD_S,
    HOST_FAILED_SENTENCE,
    PINNED_MESSAGES,
    REPO,
    Ontology,
    crew,
    fake,
    music_config,
    record_of,
    workers,
)

EXAMPLE = REPO / "tests" / "fixtures" / "ad1378_performer_golden" / "captains_example.json"
TWO_NOTES: dict[str, Any] = {
    "tempo_bpm": 120,
    "key": "G major",
    "count_in_beats": 2,
    "notes": [{"pitch": "G4", "beat": 0, "beats": 1}, {"pitch": "B4", "beat": 1, "beats": 1}],
}
STEP_S = 0.1  # between the steps that decide the verdict window: over six ticks of the 15.6 ms clock
AGENT_AUTHORED = "Work item: practise scales for twenty minutes. (A title and description an agent wrote.)"
FIRST_WORDS = "Lovely, but the second half rushed."
SECOND_WORDS = "Slow the vibrato a little."
SECOND_REQUEST = "Now play the short one."


def captains_example() -> dict[str, Any]:
    """The first Twinkle phrase with the Captain's intent: legato, a slight crescendo, vibrato on long notes."""
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))["phrase"]


class _Response:
    def __init__(self, blocks: list[Any], content: str) -> None:
        self.content_blocks = blocks
        self.content = content
        self.tokens_used = 0
        self.error = None
        self.model = "scripted"


class ScriptedLLM:
    """The model: each step is either a dict (the arguments of a ``play_synth_phrase`` call) or the text of an answer."""

    def __init__(self, *steps: dict[str, Any] | str) -> None:
        self.steps = list(steps)
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: Any) -> _Response:
        self.requests.append(request)
        step = self.steps.pop(0)
        if isinstance(step, dict):
            call = ToolCallRequest(id=f"call-{len(self.requests)}", name=SYNTH_TOOL_ID, arguments=step)
            return _Response([TextBlock(text="Playing it now."), ToolUseBlock(tool_call=call)], "Playing it now.")
        return _Response([TextBlock(text=step)], step)

    def offered(self, index: int = 0) -> list[str]:
        return sorted((d.get("function") or {}).get("name", "") for d in (self.requests[index].tools or []))

    def transcript(self, index: int) -> str:
        request = self.requests[index]
        return (request.prompt or "") + json.dumps(request.messages or [], default=str)


class RecordingRegistry(ToolRegistry):
    """The shipped registry; it also keeps what each call carried to a tool and what the tool answered."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[SimpleNamespace] = []

    async def check_and_invoke(self, agent_id: str, tool_id: str, params: dict[str, Any], **kwargs: Any) -> Any:
        result = await super().check_and_invoke(agent_id, tool_id, params, **kwargs)
        self.calls.append(SimpleNamespace(tool_id=tool_id, params=params, context=kwargs.get("context"), result=result))
        return result


class RouteOntology(Ontology):
    """The ontology the route asks whether the addressed agent is crew."""

    def get_crew_agent_types(self) -> set[str]:
        return {"counselor", "security_officer"}


class Vessel:
    """A runtime wired the way startup wires it, over a worker that runs the shipped loop with the stand-in engine."""

    runtime: SimpleNamespace
    registry: RecordingRegistry
    threads: ChatThreadStore
    records_root: Path
    plays: Path
    agent_id: str
    thread_id: str
    llm: Any = None
    delivered: list[IntentMessage]
    ids: dict[str, str]
    health: dict[str, Any]
    empty_deliveries: int = 0  # the next this-many deliveries to the agent come back empty, as a degraded model's do
    @classmethod
    async def build(cls, tmp_path: Path, workers: Any, *options: str, **client: Any) -> Vessel:
        vessel = cls()
        vessel.delivered = []
        agents, callsigns, ids = await crew()
        vessel.ids = ids
        vessel.agent_id = ids["counselor"]
        vessel.threads = ChatThreadStore(tmp_path / "threads.db")
        vessel.thread_id = vessel.threads.get_or_create_default_for_agent(vessel.agent_id, "Ezri").id
        vessel.records_root = tmp_path / "ship-records"
        vessel.plays = tmp_path / "plays.jsonl"
        vessel.registry = RecordingRegistry()
        config = music_config()
        vessel.runtime = SimpleNamespace(
            config=config, tool_registry=vessel.registry, registry=agents, callsign_registry=callsigns, ontology=Ontology(),
            trust_network=TrustNetwork(), chat_thread_store=vessel.threads, emit_event=lambda *_args, **_kwargs: None,
            records_store=RecordsStore(RecordsConfig(repo_path=str(vessel.records_root), auto_commit=False)),
        )
        assert finalize_module._wire_creative_expression(runtime=vessel.runtime, config=config) is True
        assert finalize_module._wire_music(runtime=vessel.runtime, config=config) is True
        vessel.runtime.music_host.close()  # the unstarted client the wiring built; the worker loop below stands in for the host
        vessel.runtime.music_host = workers(*options, "--record", str(vessel.plays), **client)
        return vessel

    async def connect(self, llm: Any) -> CounselorAgent:
        """What the route reads from the runtime: the real bus with the agent subscribed, the real sanity gate, ``dm_agentic`` on.

        ``delivered`` keeps every intent the bus handed the agent, a spy that only records."""
        agent = counselor(self, llm)
        await self.runtime.registry.unregister(self.agent_id)
        await self.runtime.registry.register(agent)
        bus = IntentBus(SignalManager())

        async def receive(intent: IntentMessage) -> Any:
            self.delivered.append(intent)
            if self.empty_deliveries > 0:
                self.empty_deliveries -= 1
                return IntentResult(intent_id=intent.id, agent_id=self.agent_id, success=True, result="")
            return await agent.handle_intent(intent)

        bus.subscribe(self.agent_id, receive)
        self.runtime.intent_bus = bus
        self.runtime.dm_sanity_gate = DmSanityGate()
        self.runtime.ontology = RouteOntology()
        self.runtime.config.dm_agentic.enabled = True
        self.llm = llm
        return agent

    async def chat(self, llm: Any, text: str = "Play it for the Captain.", *, system_trigger: bool = False) -> dict[str, Any]:
        """The Captain's turn through the real route: ``agent_chat``, the real bus, the agent's own ``handle_intent`` and the real reply pipeline.

        ``system_trigger`` makes it the call-open greeting, which the route sends for the Captain but is not his words."""
        if self.llm is not llm:
            await self.connect(llm)
        request = SimpleNamespace(message=text, history=[], attachment_ids=[], thread_id=None, system_trigger=system_trigger)
        return await agent_chat(self.agent_id, request, self.runtime)

    async def main_chat(self, llm: Any, text: str = "@Ezri @Worf play it for the Captain.") -> dict[str, Any]:
        """The Captain's turn in the main chat through the real ``chat`` route: two mentions, so the fan-out seeds ``system-main-chat``
        and each intent carries it. Worf's own delivery is a subscriber that answers a line; Ezri's is the real agent."""
        if self.llm is not llm:
            await self.connect(llm)

        async def worf_answers(intent: IntentMessage) -> IntentResult:
            return IntentResult(intent_id=intent.id, agent_id=self.ids["security_officer"], success=True, result="At my post.")

        self.runtime.intent_bus.subscribe(self.ids["security_officer"], worf_answers)
        return await chat(
            ChatRequest(message=text), runtime=self.runtime, track_task=lambda *_args, **_kwargs: None, broadcast=None, pending_designs={}
        )

    def hold_degraded_turns(self) -> Any:
        """Wire the AD-1230 queue the way startup does, with the model reported down; ``recover()`` reports it back."""
        health: dict[str, Any] = {"tiers": {"standard": {"status": "degraded", "endpoint_cooldown_remaining_seconds": 30}}}
        self.runtime.llm_client = SimpleNamespace(get_health_status=lambda: health)
        self.runtime.config.dm_agentic.hold_degraded_turns = True
        assert finalize_module._wire_deferred_turns(runtime=self.runtime, config=self.runtime.config) is True
        self.health = health
        return self.runtime.deferred_turn_queue

    def recover(self) -> None:
        self.health["tiers"]["standard"].update(status="operational", endpoint_cooldown_remaining_seconds=0)

    async def turn(self, llm: ScriptedLLM) -> Any:
        # The dispatch, grant and restriction scenarios test restrictions, not the route, so they call the executor with the marker
        # the route would set; the Captain-turn scenarios above enter through ``chat``.
        with captain_conversation(self.agent_id):
            return await WorkItemAgenticExecutor(llm_client=llm).run(
                agent_id=self.agent_id, instructions="You are Ezri.", task_text="Play it for the Captain.", runtime=self.runtime,
                thread_id=self.thread_id, max_iterations=4,
            )

    def say(self, role: str, body: str, **metadata: Any) -> Any:
        author = {"captain": "captain", "agent": self.agent_id, "system": "system"}[role]
        return self.threads.append_message(
            self.thread_id, author_id=author, role=role, body=body, metadata=metadata or None
        )

    def entry(self, path: str) -> tuple[dict[str, Any], dict[str, Any]]:
        """The stored Ship's Records file: its frontmatter, and the take record in its json block."""
        text = (self.records_root / path).read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(text.split("---\n")[1])
        return frontmatter, record_of(text)

    def recorded_plays(self) -> list[dict[str, Any]]:
        lines = self.plays.read_text(encoding="utf-8").splitlines() if self.plays.exists() else []
        return [json.loads(line) for line in lines if line]


def note_order_violations(events: list[list[Any]]) -> list[str]:
    """D20: every note-on of a pitch that arrives while that pitch's previous note-on has no note-off yet."""
    worker = fake.load_worker()
    sounding: set[int] = set()
    found: list[str] = []
    for at, message in events:
        status, pitch, _velocity = bytes.fromhex(message)
        if status == worker.NOTE_ON:
            if pitch in sounding:
                found.append(f"pitch {pitch} struck again at {at} before its note-off")
            sounding.add(pitch)
        elif status == worker.NOTE_OFF:
            sounding.discard(pitch)
    return found


def test_the_d20_check_sees_a_struck_again_pitch() -> None:
    assert note_order_violations([[0.0, "903e50"], [1.0, "903e50"], [1.0, "803e00"], [2.0, "803e00"]]) == [
        "pitch 62 struck again at 1.0 before its note-off"
    ]
    assert note_order_violations([[0.0, "903e50"], [1.0, "803e00"], [1.0, "903e50"], [2.0, "803e00"]]) == []


@pytest.fixture(autouse=True)
def _spawns(monkeypatch: pytest.MonkeyPatch) -> list[subprocess.Popen[bytes]]:
    """Every worker the client spawns, in order."""
    spawned: list[subprocess.Popen[bytes]] = []
    real_popen = subprocess.Popen

    def spy(argv: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
        proc = real_popen(argv, **kwargs)
        spawned.append(proc)
        return proc

    monkeypatch.setattr(subprocess, "Popen", spy)
    return spawned


async def test_e2e_offer_play_record_and_bind_the_captains_verdict(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    example = captains_example()
    llm = ScriptedLLM(example, "That was the first phrase.", TWO_NOTES, "And a second.")

    # Turn 1: the real run offers the tool, the model calls it, and the take is played and recorded.
    first = await vessel.chat(llm)
    assert first["response"] == "That was the first phrase."
    assert SYNTH_TOOL_ID in llm.offered(0)
    registration = vessel.registry.get(SYNTH_TOOL_ID)
    assert registration is not None and isinstance(registration.tool, SynthPhraseTool) and registration.provider == "AD-1378"
    [call] = vessel.registry.calls
    assert call.tool_id == SYNTH_TOOL_ID and call.params == example
    assert (call.context["agent_id"], call.context["thread_id"]) == (vessel.agent_id, vessel.thread_id)
    result = call.result
    assert result.error is None and result.output["status"] == "played"
    assert result.output["heard"] is False and result.output["rules"] == "violin/builtin/1" and result.output["notes"] == 14
    assert result.output["instrument"] == "Fake violin" and result.output["dropped_controls"] == []
    path = result.output["record"]
    assert re.fullmatch(r"creative/Ezri/music-take-\d{8}T\d{6}Z-[0-9a-f]{8}\.md", path)
    assert result.output["take_id"][:8] == path.rsplit("-", 1)[1].removesuffix(".md")
    told = llm.transcript(1)  # what the model was shown after the call
    assert "'status': 'played'" in told and "'heard': False" in told and path in told

    # What the host was given: the curves the performer produced, expanded by the worker's own helpers, no struck-again pitch.
    [play] = vessel.recorded_plays()
    parsed = read_take_request(example, pitch_range=fake.HOST_CONFIG["pitch_range"], max_seconds=45.0)
    assert isinstance(parsed, tuple)
    phrase, interpretation = parsed
    assert isinstance(phrase, Phrase)
    performance = perform(phrase, interpretation, controls=tuple(sorted(fake.HOST_CONFIG["controls"])))
    expected_curves = json.loads(json.dumps(encode_play(phrase, performance)["curves"]))
    assert len(expected_curves) == 4 and play["phrase"]["curves"] == expected_curves
    worker = fake.load_worker()
    expanded = worker.expand_curves(
        expected_curves, fake.HOST_CONFIG["controls"], rate_hz=fake.HOST_CONFIG["control_rate_hz"], count_in_s=phrase.count_in_s,
    )
    assert expanded and play["control_events"] == json.loads(json.dumps([list(event) for event in expanded]))
    pairs = [index for index, (a, b) in enumerate(zip(phrase.notes, phrase.notes[1:], strict=False)) if a.pitch == b.pitch]
    assert len(pairs) >= 6 and sum(performance.joins) >= 1  # premise: the phrase has the same-pitch pairs D20 is about
    assert not any(performance.joins[index] for index in pairs)  # the skill never joins a same-pitch pair
    assert len(play["note_events"]) == 28 and note_order_violations(play["note_events"]) == []  # and the faculty never overlaps one

    # The entry in Ship's Records: pending, with the intent, the rules and no audio.
    frontmatter, record = vessel.entry(path)
    assert frontmatter["tags"] == ["creative", "music", "violin_by_ear"] and frontmatter["author"] == "Ezri"
    assert record["outcome"] == "played" and record["verdict"]["status"] == "pending" and record["verdict"]["messages"] == []
    assert record["performer"]["rules_sha256"] == RULES_SHA256 and record["performer"]["rules"] == "violin/builtin/1"
    assert record["phrase"]["intent"] == {
        "dynamics": "mf", "shape": "crescendo", "shape_amount": "slight", "articulation": "legato", "vibrato": "long_notes",
        "vibrato_width": "medium", "vibrato_speed": "medium", "bow": "normal",
    }
    assert record["audio_kept"] is False and record["recording"] is None and record["instrument"]["name"] == "Fake violin"
    assert record["thread_id"] == vessel.thread_id and record["agent_type"] == "counselor" and record["callsign"] == "Ezri"

    # The Captain answers in the chat thread. Rows that are not his words are in the same window.
    await asyncio.sleep(STEP_S)
    vessel.say("agent", "I played the first phrase.")
    await asyncio.sleep(STEP_S)
    vessel.say("system", "Ezri is playing a synthesizer voice.")
    await asyncio.sleep(STEP_S)
    vessel.say("captain", AGENT_AUTHORED, source="work_item_dispatch")  # AD-839: role captain, written by an agent
    await asyncio.sleep(STEP_S)
    said_first = vessel.say("captain", FIRST_WORDS)
    await asyncio.sleep(STEP_S)
    said_second = vessel.say("captain", SECOND_WORDS, source="inline_callsign")
    await asyncio.sleep(STEP_S)
    assert vessel.entry(path)[1]["verdict"]["status"] == "pending"  # nothing binds until the next take is requested

    # Turn 2: requesting the next take binds the Captain's words to the first, word for word. The route stores his request as a
    # message of its own, in the same window, so it is the last of the bound words.
    second = await vessel.chat(llm, SECOND_REQUEST)
    assert second["response"] == "And a second."
    assert vessel.registry.calls[1].result.output["status"] == "played"
    verdict = vessel.entry(path)[1]["verdict"]
    assert verdict["status"] == "bound" and verdict["source"] == "captain_chat"
    asked = [m for m in vessel.threads.list_messages(vessel.thread_id) if m.role == "captain" and m.body == SECOND_REQUEST]
    assert len(asked) == 1, "premise: the route wrote the Captain's request to the thread once"
    assert [(m["id"], m["text"], m["truncated"]) for m in verdict["messages"]] == [
        (said_first.id, FIRST_WORDS, False), (said_second.id, SECOND_WORDS, False), (asked[0].id, SECOND_REQUEST, False),
    ]
    stored = (vessel.records_root / path).read_text(encoding="utf-8")
    assert AGENT_AUTHORED not in stored and "I played the first phrase." not in stored
    other_path = vessel.registry.calls[1].result.output["record"]
    assert other_path != path and vessel.entry(other_path)[1]["verdict"]["status"] == "pending"
    assert len(vessel.recorded_plays()) == 2


async def test_e2e_crash_leaves_runtime_running_and_agent_told(tmp_path: Path, workers: Any, _spawns: list[subprocess.Popen[bytes]]) -> None:
    vessel = await Vessel.build(tmp_path, workers, "--crash-at-note", "2")
    llm = ScriptedLLM(captains_example(), "The host failed; nothing sounded as written.", TWO_NOTES, "Played the short one.")

    crashed = await vessel.chat(llm)  # the worker exits mid-phrase: the run still finishes
    # The reply pipeline appends its own disclosure of the failed call to the model's words.
    assert crashed["response"].startswith("The host failed; nothing sounded as written.")
    assert SYNTH_TOOL_ID in crashed["response"].removeprefix("The host failed; nothing sounded as written.")
    [call] = vessel.registry.calls
    told_error = f"host_failed: {HOST_FAILED_SENTENCE}"
    assert call.result.error == told_error
    assert call.result.output == {"status": "not_played", "reason": "host_failed", "message": HOST_FAILED_SENTENCE}
    told = llm.transcript(1)  # what the model received for that call: the loop shows it the error alone, so the sentence is in it
    assert f"[tool_result:call-1 error=True]\n{told_error}" in told
    assert "'status': 'played'" not in told and "'heard'" not in told  # told what happened, and never told it played
    [worker_one] = _spawns
    assert worker_one.wait(timeout=HANG_GUARD_S) == 9  # the stand-in engine's crash exit code
    entries = sorted((vessel.records_root / "creative" / "Ezri").glob("music-take-*.md"))
    [crash_record] = [record_of(entry.read_text(encoding="utf-8")) for entry in entries]
    assert crash_record["outcome"] == "host_failed" and crash_record["audio_kept"] is False

    await asyncio.sleep(STEP_S)  # the vessel is still running: the next call starts a new worker and plays
    after = await vessel.chat(llm)
    assert after["response"] == "Played the short one."
    assert vessel.registry.calls[1].result.error is None and vessel.registry.calls[1].result.output["status"] == "played"
    assert len(_spawns) == 2 and _spawns[1].pid != worker_one.pid
    assert await vessel.runtime.music_host.health() is True
    outcomes = sorted(record_of(entry.read_text(encoding="utf-8"))["outcome"] for entry in (vessel.records_root / "creative" / "Ezri").glob("music-take-*.md"))
    assert outcomes == ["host_failed", "played"]


@pytest.mark.parametrize("case", ["host_unavailable", "silent"])
async def test_e2e_the_model_is_shown_the_pinned_sentence_when_the_host_is_down_or_renders_silence(
    tmp_path: Path, workers: Any, case: str
) -> None:
    """The two sentences the contract pins reach the model, word for word, through the shipped loop."""
    if case == "silent":
        vessel = await Vessel.build(tmp_path, workers, "--peak-dbfs", "-90")  # a render the worker measures below the floor
    else:
        vessel = await Vessel.build(tmp_path, workers, python_path=str(tmp_path / "no-such-python.exe"))  # no worker can start
    llm = ScriptedLLM(TWO_NOTES, "It did not sound.")

    await vessel.chat(llm)
    [call] = vessel.registry.calls
    told_error = f"{case}: {PINNED_MESSAGES[case]}"
    assert call.result.error == told_error
    assert call.result.output == {"status": "not_played", "reason": case, "message": PINNED_MESSAGES[case]}
    told = llm.transcript(1)
    assert f"[tool_result:call-1 error=True]\n{told_error}" in told and "'status': 'played'" not in told
    recorded = [record_of(entry.read_text(encoding="utf-8"))["outcome"] for entry in (vessel.records_root / "creative" / "Ezri").glob("music-take-*.md")]
    assert recorded == (["silent"] if case == "silent" else [])  # a silent take is recorded as such; a host that was down has no take


# --------------------------------------------------------------------------- #
# M5 repair r1: a work item is never a conversation, and a grant never adds the tool to the offer
# --------------------------------------------------------------------------- #
class GatedLLM(ScriptedLLM):
    """A model whose first request waits until ``release`` is set, so a run can be held in flight."""

    def __init__(self, *steps: dict[str, Any] | str) -> None:
        super().__init__(*steps)
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def complete(self, request: Any, **kwargs: Any) -> _Response:
        self.entered.set()
        await self.release.wait()
        return await super().complete(request, **kwargs)


def counselor(vessel: Vessel, llm: Any) -> CounselorAgent:
    agent = CounselorAgent(agent_id=vessel.agent_id, pool="counselor", runtime=vessel.runtime, llm_client=llm, instructions="You are Ezri.")
    agent.agent_type, agent.callsign, agent.state = "counselor", "Ezri", AgentState.ACTIVE
    return agent


def work_item(agent_id: str) -> IntentMessage:
    params = {"work_item_id": "music-practice-assignment", "title": "Play a short phrase", "description": "A scheduled practice assignment."}
    return IntentMessage(intent="work_item_dispatched", params=params, target_agent_id=agent_id)


async def started_store(vessel: Vessel, tmp_path: Path) -> ToolPermissionStore:
    store = ToolPermissionStore(str(tmp_path / "permissions.db"))
    await store.start()
    vessel.registry.set_permission_store(store)
    vessel.runtime.tool_permission_store = store
    return store


@pytest.fixture
async def registered(tmp_path: Path, workers: Any) -> Any:
    """A vessel whose tool an earlier eligible Captain turn registered, with a real permission store."""
    vessel = await Vessel.build(tmp_path, workers)
    await vessel.turn(ScriptedLLM("Ready."))
    assert vessel.registry.get(SYNTH_TOOL_ID) is not None, "premise: the tool is registered"
    store = await started_store(vessel, tmp_path)
    yield vessel
    await store.stop()


async def grant(vessel: Vessel, agent_id: str, **body: Any) -> None:
    issued = await crew_grant_tool(agent_id, {"tool_id": SYNTH_TOOL_ID, "permission": "read", **body}, runtime=vessel.runtime)
    assert issued["issued_by"] == "captain" and issued["tool_id"] == SYNTH_TOOL_ID


@pytest.mark.parametrize("path", ["fallback", "fallback_thread_unwritable", "dedicated_without_escalations"])
async def test_e2e_a_dispatched_work_item_is_not_offered_the_tool_on_either_path(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.runtime.config.dm_agentic.enabled = True
    vessel.runtime.config.agentic_dispatch.enabled = path == "dedicated_without_escalations"
    store = None
    if path == "dedicated_without_escalations":
        store = await started_store(vessel, tmp_path)
        vessel.runtime.capability_gap_driver = SimpleNamespace(on_capability_gap=lambda **_kwargs: asyncio.sleep(0))
        assert getattr(vessel.runtime, "command_escalations", None) is None
    if path == "fallback_thread_unwritable":  # the marker does not depend on the synthetic message having been written
        def unwritable(*_args: Any, **_kwargs: Any) -> None:
            raise OSError("database is locked")

        monkeypatch.setattr(vessel.threads, "append_message", unwritable)
    try:
        llm = ScriptedLLM(TWO_NOTES, "The assignment is acknowledged.")
        result = await counselor(vessel, llm).handle_intent(work_item(vessel.agent_id))
    finally:
        if store is not None:
            await store.stop()
    assert result is not None and len(llm.requests) == 2, "premise: the scripted call was answered, then the run finished"
    if path == "fallback":
        assert [(m.role, m.metadata.get("source")) for m in vessel.threads.list_messages(vessel.thread_id)][:1] == [("captain", "work_item_dispatch")]
    assert SYNTH_TOOL_ID not in llm.offered()
    assert vessel.recorded_plays() == []
    assert all(call.result.error for call in vessel.registry.calls)  # the scripted call to it was refused, not run
    assert DISPATCHED_WORK_ITEM_RUN.get() is False


@pytest.mark.parametrize("how", ["returns", "raises"])
async def test_e2e_the_dispatch_marker_is_reset_so_a_captain_turn_afterwards_is_offered(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.runtime.config.dm_agentic.enabled = True
    agent = counselor(vessel, ScriptedLLM("The assignment is acknowledged."))
    if how == "raises":
        async def failing(**_kwargs: Any) -> str:
            raise RuntimeError("the dedicated path failed")

        monkeypatch.setattr(agent, "_run_agentic_dispatch", failing)
        with pytest.raises(RuntimeError):
            await agent._handle_work_item_dispatch(work_item(vessel.agent_id))
    else:
        assert await agent.handle_intent(work_item(vessel.agent_id)) is not None
    assert DISPATCHED_WORK_ITEM_RUN.get() is False
    after = ScriptedLLM("Ready.")
    await vessel.turn(after)
    assert SYNTH_TOOL_ID in after.offered()


async def test_e2e_a_captain_turn_in_another_task_is_offered_while_a_dispatched_run_is_in_flight(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.runtime.config.dm_agentic.enabled = True
    held = GatedLLM("The assignment is acknowledged.")
    dispatched = asyncio.create_task(counselor(vessel, held).handle_intent(work_item(vessel.agent_id)))
    await asyncio.wait_for(held.entered.wait(), timeout=HANG_GUARD_S)
    captain = ScriptedLLM("Ready.")
    await asyncio.wait_for(asyncio.create_task(vessel.turn(captain)), timeout=HANG_GUARD_S)
    held.release.set()
    await asyncio.wait_for(dispatched, timeout=HANG_GUARD_S)
    assert SYNTH_TOOL_ID in captain.offered()
    assert SYNTH_TOOL_ID not in held.offered()


async def test_e2e_a_grant_does_not_offer_the_tool_to_a_crew_child_or_let_it_play(registered: Vessel) -> None:
    vessel = registered
    await grant(vessel, vessel.agent_id)
    child = ScriptedLLM(TWO_NOTES, "The child run is finished.")
    await WorkItemAgenticExecutor(llm_client=child).run(
        agent_id=vessel.agent_id, instructions="Ezri", task_text="A child practice turn.", runtime=vessel.runtime,
        thread_id=vessel.thread_id, extra_context={"_crew_session_id": "practice-session", "_crew_work_item_id": "practice-child"},
        max_iterations=3,
    )
    assert child.requests and SYNTH_TOOL_ID not in child.offered()
    assert vessel.recorded_plays() == []

    class Counting:
        describes = 0

        async def describe(self) -> Any:
            self.describes += 1
            raise AssertionError("the host was asked before the provenance was checked")

    vessel.runtime.music_host = counting = Counting()
    tool = vessel.registry.get_tool(SYNTH_TOOL_ID)
    assert tool is not None
    for key in sorted(SYNTH_WITHHELD_CONTEXT_KEYS):
        context = {"agent_id": vessel.agent_id, "thread_id": vessel.thread_id, key: 1 if key == "_delegation_depth" else "child-1"}
        result = await tool.invoke(json.loads(json.dumps(TWO_NOTES)), context)
        assert result.output["reason"] == "not_in_conversation", key
    assert counting.describes == 0


async def test_e2e_a_grant_to_an_agent_off_the_allowlist_does_not_offer_the_tool(registered: Vessel) -> None:
    vessel = registered
    worf = "security_officer"
    worf_id = next(agent.id for agent in vessel.runtime.registry.all() if agent.agent_type == worf)
    await grant(vessel, worf_id)
    llm = ScriptedLLM("Ready.")
    await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id=worf_id, instructions="Worf", task_text="Play it.", runtime=vessel.runtime, thread_id=vessel.thread_id, max_iterations=3
    )
    assert llm.requests and SYNTH_TOOL_ID not in llm.offered()


async def test_e2e_a_grant_does_not_survive_music_being_switched_off(registered: Vessel) -> None:
    vessel = registered
    await grant(vessel, vessel.agent_id)
    vessel.runtime.config.music.enabled = False
    llm = ScriptedLLM("Music is off.")
    await vessel.turn(llm)
    assert llm.requests and SYNTH_TOOL_ID not in llm.offered()


async def test_e2e_a_grant_and_an_eligible_captain_turn_offer_the_tool_exactly_once(registered: Vessel) -> None:
    vessel = registered
    await grant(vessel, vessel.agent_id)
    llm = ScriptedLLM(TWO_NOTES, "Played.")
    await vessel.turn(llm)
    assert llm.offered().count(SYNTH_TOOL_ID) == 1
    assert len(vessel.recorded_plays()) == 1


async def test_e2e_a_restriction_withholds_the_offer_the_registry_would_refuse(registered: Vessel) -> None:
    vessel = registered
    await grant(vessel, vessel.agent_id, permission="none", is_restriction=True)
    llm = ScriptedLLM("Ready.")
    await vessel.turn(llm)
    assert llm.requests and SYNTH_TOOL_ID not in llm.offered()
    assert vessel.recorded_plays() == []
