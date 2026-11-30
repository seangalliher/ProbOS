"""AD-1378 S0 (M5): the tool ``play_synth_phrase``, its offer block, its wiring and its shutdown. No hardware and no sound.

Three kinds of evidence. The offer (5b) runs the real ``WorkItemAgenticExecutor`` tool assembly with a loop that only captures what
it is offered. The tool's invoke order and its status table run against a scripted host client and the real practice record
service over a fake records writer, so a record is the text the service wrote. Where the host's own answer is the evidence (a
render below the floor, a host that is not there), the real client drives the real worker loop with the stand-in engine of
``tests/fixtures/fake_musichost_worker.py``. The only waits are held calls, which a test releases; the one bound a test measures
is checked against a patched patience and a hang guard of at least 10 s.
"""

from __future__ import annotations

import ast
import asyncio
import importlib.util
import inspect
import json
import logging
import subprocess
import sys
import tempfile
import textwrap
import threading
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from probos.audio.expressive.host_client import PLAY_STATUSES, HostDescription, HostRefusal, MusicHostClient, PlayOutcome
from probos.audio.expressive.protocol import SILENT_DBFS, decode_reply, encode_request
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agentic_dispatch import _BLOCK_ONLY_TOOL_IDS, CONFINEMENT_REFUSED, ToolCallConfinement, WorkItemAgenticExecutor
from probos.cognitive.swe_harness.agentic_loop import PARALLEL_SAFE_TOOL_IDS
from probos.config import SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import CallsignRegistry
from probos.execution.command_escalation import DISPATCHED_WORK_ITEM_RUN
from probos.execution.turn_provenance import captain_conversation
from probos.skills.violin.performer import RULES_ID
from probos.skills.violin.practice_record import PracticeRecordService
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.substrate.identity import generate_pool_ids
from probos.substrate.registry import AgentRegistry
from probos.threads import COMPUTER_THREAD_ID, MAIN_CHAT_THREAD_ID, ChatThread, ChatThreadStore, thread_includes_agent
from probos.tools import synth_phrase_tool as tool_module
from probos.tools.effect_tiers import ELEVATED_TOOL_IDS, ROUTINE_TOOL_IDS, TIER_CRITICAL, tool_tier
from probos.tools.executor import classify_tool_error
from probos.tools.registry import ToolRegistry
from probos.tools.synth_phrase_tool import (
    DESCRIPTION,
    MESSAGES,
    SYNTH_TOOL_ID,
    SYNTH_WITHHELD_CONTEXT_KEYS,
    SynthPhraseTool,
    allowlisted_agent_type,
    in_conversation_thread,
)

REPO = Path(__file__).resolve().parents[1]
FAKE_PATH = REPO / "tests" / "fixtures" / "fake_musichost_worker.py"
TOOL_LOGGER = "probos.tools.synth_phrase_tool"
HANG_GUARD_S = 30.0  # a held call that is never released fails here, long before the 180 s test timeout
BOUND_GUARD_S = 20.0  # at least 10 s, and ten times the patched 0.2 s patience the bounded close is held to

PINNED_DESCRIPTION = (
    "Play a phrase on your synthesizer voice: a software instrument the Captain chose, sounding through his audio "
    "interface. This is you playing a synthesizer voice from note events, not playing a physical instrument, so describe "
    "it that way. You do not hear the result; the Captain's spoken reply is your feedback. Give the key and tempo the "
    "Captain asked for and the notes in beats. Choose how to perform it with the intent (dynamics, shape, articulation, "
    "vibrato, bow) and optional marks on single notes; your performer rules turn that into the instrument's expression, "
    "bow and vibrato, and never change your notes or their timing. The whole phrase plays as written, one phrase at a "
    "time. Each take is recorded in Ship's Records with your note events, your intent and the version of your performer "
    "rules, and the Captain's next words become his verdict, word for word. If the result says nothing was played, tell "
    "the Captain that plainly."
)
PINNED_MESSAGES = {
    "host_unavailable": (
        "The music host is not running, so nothing was played. The Captain can run scripts/musichost_smoke.py to check it."
    ),
    "silent": (
        "The instrument rendered silence, so nothing audible was played. "
        "The Captain can run scripts/musichost_smoke.py --controls to check its controller map."
    ),
}
PLAYED_NOTE = "The phrase played through the Captain's interface. You did not hear it; ask the Captain how it sounded."
# The sentence the agent is told for a host that failed (the contract pins only the two above; this one is the tool's own wording).
HOST_FAILED_SENTENCE = "The music host failed while playing the phrase, so it did not play as written."
# What the text classifier fault observers apply (classify_tool_error) says of each fault's error text.
FAULT_CATEGORIES = {"host_unavailable": "unavailable", "host_failed": "other", "timeout": "timeout", "silent": "other"}

HELLO = HostDescription(
    engine="pedalboard",
    engine_version="0.9.26",
    instrument="SWAM Violin 3",
    controls=("bow_pressure", "expression", "vibrato_depth", "vibrato_rate"),
    control_map={"bow_pressure": "param:bow_pressure", "expression": "cc11", "vibrato_depth": "cc1", "vibrato_rate": "cc19"},
    control_rate_hz=100.0,
    legato_overlap_s=0.02,
    state_sha256="ab" * 32,
    pitch_range=(36, 96),
    sample_rate=44100,
    output="Analog (3+4)",
    exclusive=False,
    max_peak_dbfs=-6.0,
)
PLAYED = PlayOutcome("played", 12.4, -14.2, False, 3120)
REQUEST: dict[str, Any] = {
    "tempo_bpm": 120,
    "key": "D major",
    "title": "Two notes",
    "count_in_beats": 2,
    "intent": {"dynamics": "mf", "articulation": "legato"},
    "notes": [
        {"pitch": "D4", "beat": 0, "beats": 1},
        {"pitch": "A4", "beat": 1, "beats": 1, "marks": ["accent"]},
    ],
}


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fake = _load("fake_musichost_worker_for_the_synth_tool", FAKE_PATH)


def record_of(content: str) -> dict[str, Any]:
    start = content.index("\n```json\n") + len("\n```json\n")
    return json.loads(content[start : content.rindex("\n```")])


class Ontology:
    def get_agent_department(self, agent_type: str) -> str | None:
        return {"counselor": "medical", "security_officer": "security"}.get(agent_type)


class Callsigns:
    def __init__(self, names: dict[str, str]) -> None:
        self.names = dict(names)

    def get_callsign(self, agent_type: str) -> str:
        return self.names.get(agent_type, "")


async def crew() -> tuple[AgentRegistry, CallsignRegistry, dict[str, str]]:
    """Real registries over the counselor (Ezri) and the security officer (Worf); ``ids`` maps agent type to agent id."""
    agents, callsigns, ids = AgentRegistry(), CallsignRegistry(), {}
    for agent_type, callsign in (("counselor", "Ezri"), ("security_officer", "Worf")):
        agent = SimpleNamespace(
            id=generate_pool_ids(agent_type, agent_type, 1)[0], agent_type=agent_type, pool=agent_type,
            callsign=callsign, is_alive=True, capabilities=[],
        )
        await agents.register(agent)
        callsigns.set_callsign(agent_type, callsign)
        ids[agent_type] = agent.id
    callsigns.bind_registry(agents)
    return agents, callsigns, ids


def music_config(*, enabled: bool = True, allowlist: tuple[str, ...] = ("counselor",), max_seconds: float | None = None) -> SystemConfig:
    config = SystemConfig()
    config.music.enabled = enabled
    config.music.crew_allowlist = list(allowlist)
    if max_seconds is not None:
        config.music.max_phrase_seconds = max_seconds
    return config


class Writer:
    """What the practice record service publishes through (``CreativeOutputWriter.publish``): it keeps every call."""

    def __init__(self) -> None:
        self.published: list[SimpleNamespace] = []
        self.fail = False

    async def publish(self, callsign: str, slug: str, content: str, *, medium: str, skill_id: str) -> str:
        if self.fail:
            raise OSError("disk full")
        self.published.append(SimpleNamespace(callsign=callsign, slug=slug, content=content, medium=medium, skill_id=skill_id))
        return f"creative/{callsign}/{slug}.md"

    def records(self) -> list[dict[str, Any]]:
        return [record_of(call.content) for call in self.published]


class Records(PracticeRecordService):
    """The real service with every call noted. A test can hold a close, and be told when it is running and when it is done."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.fail_open: Exception | None = None
        self.hold_close: asyncio.Event | None = None
        self.close_entered = asyncio.Event()
        self.close_done = asyncio.Event()

    def names(self) -> list[str]:
        return [name for name, _args, _facts in self.calls]

    async def open_take(self, *args: Any) -> Any:
        self.calls.append(("open_take", args, {}))
        if self.fail_open is not None:
            raise self.fail_open
        return await super().open_take(*args)

    async def close_take(self, take: Any, outcome: str, **facts: Any) -> Any:
        self.calls.append(("close_take", (take, outcome), facts))
        self.close_entered.set()
        if self.hold_close is not None:
            await self.hold_close.wait()
        path = await super().close_take(take, outcome, **facts)
        self.close_done.set()
        return path

    def discard_take(self, take: Any) -> None:
        self.calls.append(("discard_take", (take,), {}))
        super().discard_take(take)


class Client:
    """The two host-client calls the tool makes, scripted. Each call is noted; ``play`` can be held until ``hold`` is set."""

    def __init__(self, hello: Any = HELLO, outcome: Any = PLAYED) -> None:
        self.hello = hello
        self.outcome = outcome
        self.calls: list[str] = []
        self.plays: list[tuple[Any, Any]] = []
        self.hold: asyncio.Event | None = None
        self.in_play = asyncio.Event()

    async def describe(self) -> Any:
        self.calls.append("describe")
        if isinstance(self.hello, BaseException):
            raise self.hello
        return self.hello

    async def play(self, phrase: Any, performance: Any) -> Any:
        self.calls.append("play")
        self.plays.append((phrase, performance))
        self.in_play.set()
        if self.hold is not None:
            await self.hold.wait()
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


class Rig:
    """The runtime the tool reads, and the tool: the counselor is allowlisted and has her one-to-one thread."""

    agents: AgentRegistry
    callsigns: CallsignRegistry
    ids: dict[str, str]
    threads: ChatThreadStore
    writer: Writer
    records: Records
    client: Any
    runtime: SimpleNamespace
    tool: SynthPhraseTool
    agent_id: str
    thread_id: str

    @classmethod
    async def build(cls, tmp_path: Path, *, config: SystemConfig | None = None, client: Any = None) -> Rig:
        rig = cls()
        rig.agents, rig.callsigns, rig.ids = await crew()
        rig.agent_id = rig.ids["counselor"]
        rig.threads = ChatThreadStore(tmp_path / "threads.db")
        rig.thread_id = rig.threads.get_or_create_default_for_agent(rig.agent_id, "Ezri").id
        rig.writer = Writer()
        rig.records = Records(rig.writer, rig.threads, Callsigns({"counselor": "Ezri"}))
        rig.client = Client() if client is None else client
        rig.runtime = SimpleNamespace(
            config=music_config() if config is None else config,
            tool_registry=ToolRegistry(),
            registry=rig.agents,
            callsign_registry=rig.callsigns,
            ontology=Ontology(),
            trust_network=TrustNetwork(),
            chat_thread_store=rig.threads,
            music_host=rig.client,
            practice_records=rig.records,
        )
        rig.tool = SynthPhraseTool(runtime=rig.runtime)
        return rig

    def context(self, **over: Any) -> dict[str, Any]:
        return {"agent_id": self.agent_id, "thread_id": self.thread_id, **over}

    async def invoke(
        self, request: dict[str, Any] | None = None, context: dict[str, Any] | None = None, *, captain: bool = True
    ) -> Any:
        ctx = self.context() if context is None else context
        # r2a: a Captain turn's tool call runs under the marker the route sets around its send.
        with captain_conversation(ctx.get("agent_id") if captain else None):
            return await self.tool.invoke(json.loads(json.dumps(REQUEST if request is None else request)), ctx)


@pytest.fixture
async def rig(tmp_path: Path) -> Rig:
    return await Rig.build(tmp_path)


def _warnings(caplog: pytest.LogCaptureFixture, level: int = logging.WARNING) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == TOOL_LOGGER and r.levelno >= level]


async def _guarded(awaitable: Any) -> Any:
    return await asyncio.wait_for(awaitable, timeout=HANG_GUARD_S)


# --------------------------------------------------------------------------- #
# What the agent is shown
# --------------------------------------------------------------------------- #
def test_description_pinned_and_honest() -> None:
    assert DESCRIPTION == PINNED_DESCRIPTION
    tool = SynthPhraseTool(runtime=SimpleNamespace())
    assert tool.description == PINNED_DESCRIPTION
    assert "synthesizer voice" in DESCRIPTION and "You do not hear the result" in DESCRIPTION
    assert "violin" not in DESCRIPTION.lower() and "playing the violin" not in DESCRIPTION.lower()
    assert (tool.tool_id, tool.name, tool.tool_type.value) == (SYNTH_TOOL_ID, "Play synthesizer phrase", "utility_agent")
    assert SYNTH_TOOL_ID == "play_synth_phrase"
    assert SYNTH_WITHHELD_CONTEXT_KEYS == {"_delegation_depth", "_crew_session_id", "_crew_work_item_id", "_dispatched_work_item_id"}


def test_model_facing_strings_never_claim_the_violin_or_hearing() -> None:
    schema = SynthPhraseTool(runtime=SimpleNamespace()).input_schema
    strings = [DESCRIPTION, tool_module._PLAYED_NOTE, tool_module._PERFORMER_FAILED, *MESSAGES.values()]

    def descriptions(node: Any) -> None:
        if isinstance(node, dict):
            strings.extend(v for k, v in node.items() if k == "description" and isinstance(v, str))
            for value in node.values():
                descriptions(value)
        elif isinstance(node, list):
            for item in node:
                descriptions(item)

    descriptions(schema)
    assert len(strings) > 20  # premise: the walk reaches the schema's own descriptions
    for text in strings:
        lowered = text.lower()
        assert "violin" not in lowered and "you heard" not in lowered and "you hear it" not in lowered, text
    assert PINNED_MESSAGES["host_unavailable"] == MESSAGES["host_unavailable"]
    assert PINNED_MESSAGES["silent"] == MESSAGES["silent"]
    assert tool_module._PLAYED_NOTE == PLAYED_NOTE


def test_schema_offers_intent_enums_and_no_controls() -> None:
    from probos.audio.expressive.phrase import NOTE_KEYS, PHRASE_KEYS
    from probos.skills.violin.intent import INTENT_CHOICES, INTENT_DEFAULTS, NOTE_MARKS

    schema = SynthPhraseTool(runtime=SimpleNamespace()).input_schema
    properties = schema["properties"]
    assert list(properties) == [*PHRASE_KEYS, "intent"]
    assert schema["required"] == ["tempo_bpm", "key", "notes"]
    assert "controls" not in properties and "curves" not in properties
    intent = properties["intent"]["properties"]
    assert list(intent) == list(INTENT_CHOICES)
    for key, choices in INTENT_CHOICES.items():
        assert intent[key]["enum"] == list(choices) and intent[key]["default"] == INTENT_DEFAULTS[key]
    note = properties["notes"]["items"]
    assert list(note["properties"]) == [*NOTE_KEYS, "marks"] and note["required"] == ["pitch", "beat", "beats"]
    marks = note["properties"]["marks"]
    assert marks["type"] == "array" and marks["items"]["enum"] == list(NOTE_MARKS) == ["accent", "tenuto", "vibrato", "no_vibrato"]
    tool = SynthPhraseTool(runtime=SimpleNamespace())
    assert tool.input_schema is not tool.input_schema  # a fresh dict each time: no caller can edit a shared one
    assert tool.output_schema == {"type": "object"}


def test_not_in_plan_mode_effect_tier_or_parallel_sets() -> None:
    for name, ids in (
        ("PLAN_MODE_TOOL_IDS", PLAN_MODE_TOOL_IDS),
        ("ROUTINE_TOOL_IDS", ROUTINE_TOOL_IDS),
        ("ELEVATED_TOOL_IDS", ELEVATED_TOOL_IDS),
        ("PARALLEL_SAFE_TOOL_IDS", PARALLEL_SAFE_TOOL_IDS),
    ):
        assert len(ids) > 3 and SYNTH_TOOL_ID not in ids, name  # premise: the set is the real one
    assert tool_tier(SYNTH_TOOL_ID, reads_confined=True) == TIER_CRITICAL
    assert tool_tier(SYNTH_TOOL_ID, reads_confined=False) == TIER_CRITICAL


# --------------------------------------------------------------------------- #
# The offer: the real executor's tool assembly
# --------------------------------------------------------------------------- #
async def _offer(monkeypatch: pytest.MonkeyPatch, runtime: Any, agent_id: str, *, captain: bool = True, **run: Any) -> list[str]:
    import probos.cognitive.swe_harness.agentic_loop as loop_mod
    from probos.cognitive.llm_client import LLMResponse

    seen: dict[str, Any] = {}

    class _CaptureLoop:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        async def run(self, **kwargs: Any) -> Any:
            seen["tools"] = list(kwargs.get("tools") or [])
            return loop_mod.AgenticResult(final_text="ok")

    class _LLM:
        async def complete(self, request: Any, **_kwargs: Any) -> Any:
            return LLMResponse(content="ok", model="m", tier="standard")

    monkeypatch.setattr(loop_mod, "AgenticLoop", _CaptureLoop)
    store = getattr(runtime, "chat_thread_store", None)
    if "thread_id" not in run and store is not None:
        run["thread_id"] = store.get_or_create_default_for_agent(agent_id, "Callsign").id  # r3: an offer needs the agent's own thread
    with captain_conversation(agent_id if captain else None):  # r2a: the marker the route sets around its send
        await WorkItemAgenticExecutor(llm_client=_LLM()).run(agent_id=agent_id, instructions="i", task_text="t", runtime=runtime, **run)
    assert "tools" in seen, "premise: the run reached the loop"
    return [(d.get("function") or {}).get("name") or d.get("name") for d in seen["tools"]]


async def test_offered_only_when_enabled_allowlisted_and_root(rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    registry: ToolRegistry = rig.runtime.tool_registry
    first = await _offer(monkeypatch, rig.runtime, rig.agent_id, thread_id=rig.thread_id)
    assert first.count(SYNTH_TOOL_ID) == 1
    registration = registry.get(SYNTH_TOOL_ID)
    assert registration is not None and isinstance(registration.tool, SynthPhraseTool)
    assert registration.provider == "AD-1378" and registration.tags == [SYNTH_TOOL_ID, "creative"]
    with caplog.at_level(logging.WARNING, logger="probos.tools.registry"):
        second = await _offer(monkeypatch, rig.runtime, rig.agent_id, thread_id=rig.thread_id)
    assert second.count(SYNTH_TOOL_ID) == 1 and registry.get(SYNTH_TOOL_ID) is registration  # registered once
    assert [r for r in caplog.records if "Replacing existing tool registration" in r.getMessage()] == []
    assert allowlisted_agent_type(rig.runtime, rig.agent_id) == "counselor"


@pytest.mark.parametrize("when", ["before_storing", "after_storing"])
async def test_an_offer_registration_failure_degrades(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, when: str
) -> None:
    class _Refusing(ToolRegistry):
        def register(self, tool: Any, **kwargs: Any) -> Any:
            if tool.tool_id == SYNTH_TOOL_ID:
                if when == "after_storing":
                    super().register(tool, **kwargs)  # the registry holds the tool when the block fails
                raise RuntimeError("registration refused for the test")
            return super().register(tool, **kwargs)

    rig.runtime.tool_registry = _Refusing()
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.agentic_dispatch"):
        offered = await _offer(monkeypatch, rig.runtime, rig.agent_id, thread_id=rig.thread_id)
    assert SYNTH_TOOL_ID not in offered  # a block that failed offers nothing, whatever the registry holds
    assert (rig.runtime.tool_registry.get(SYNTH_TOOL_ID) is None) == (when == "before_storing")
    assert any(r.getMessage().startswith("AD-1378:") and r.levelno == logging.WARNING for r in caplog.records)


async def test_absent_for_agent_not_on_allowlist(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    worf = rig.ids["security_officer"]
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, rig.agent_id)  # premise: the rig offers it to the counselor
    rig.runtime.tool_registry = ToolRegistry()
    assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, worf)
    assert rig.runtime.tool_registry.get(SYNTH_TOOL_ID) is None
    assert allowlisted_agent_type(rig.runtime, worf) is None


async def test_absent_in_plan_mode(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, rig.agent_id)  # premise
    rig.runtime.tool_registry = ToolRegistry()
    offered = await _offer(monkeypatch, rig.runtime, rig.agent_id, plan_mode_tool_ids=PLAN_MODE_TOOL_IDS)
    assert SYNTH_TOOL_ID not in offered
    assert rig.runtime.tool_registry.get(SYNTH_TOOL_ID) is None  # not even registered: the block did not arm


async def test_absent_under_confinement(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, rig.agent_id)  # premise
    rig.runtime.tool_registry = ToolRegistry()

    async def refuse(_agent: str, _tool: Any, _params: Any) -> str:
        return CONFINEMENT_REFUSED

    confinement = ToolCallConfinement(tool_ids=frozenset(), gate=refuse)
    offered = await _offer(monkeypatch, rig.runtime, rig.agent_id, confinement=confinement)
    assert SYNTH_TOOL_ID not in offered
    assert rig.runtime.tool_registry.get(SYNTH_TOOL_ID) is None


@pytest.mark.parametrize("key", sorted(SYNTH_WITHHELD_CONTEXT_KEYS))
async def test_absent_for_delegated_and_crew_children(rig: Rig, monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    value: Any = 1 if key == "_delegation_depth" else "child-1"
    offered = await _offer(monkeypatch, rig.runtime, rig.agent_id, extra_context={key: value})
    assert SYNTH_TOOL_ID not in offered
    assert rig.runtime.tool_registry.get(SYNTH_TOOL_ID) is None
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, rig.agent_id, extra_context={"department": "medical"})  # a root run is offered it


async def test_absent_when_disabled_offer_unchanged(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    baseline_runtime = SimpleNamespace(**{**vars(rig.runtime), "config": SystemConfig(), "tool_registry": ToolRegistry()})
    baseline = await _offer(monkeypatch, baseline_runtime, rig.agent_id)
    assert baseline_runtime.tool_registry.get(SYNTH_TOOL_ID) is None
    armed = await _offer(monkeypatch, SimpleNamespace(**{**vars(rig.runtime), "tool_registry": ToolRegistry()}), rig.agent_id)
    assert sorted(armed) == sorted([*baseline, SYNTH_TOOL_ID]), "premise: the rig sees the offer when it is armed"

    disabled = SimpleNamespace(**{**vars(rig.runtime), "config": music_config(enabled=False), "tool_registry": ToolRegistry()})
    assert await _offer(monkeypatch, disabled, rig.agent_id) == baseline
    assert disabled.tool_registry.get(SYNTH_TOOL_ID) is None
    truthy_config = SimpleNamespace(music=SimpleNamespace(enabled=1, crew_allowlist=["counselor"]))  # truthy, not the bool True
    truthy = SimpleNamespace(**{**vars(rig.runtime), "config": truthy_config, "tool_registry": ToolRegistry()})
    assert await _offer(monkeypatch, truthy, rig.agent_id) == baseline
    assert truthy.tool_registry.get(SYNTH_TOOL_ID) is None


@pytest.mark.parametrize("missing", ["music_host", "practice_records", "tool_registry"])
async def test_absent_until_startup_has_wired_the_host_and_the_records(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, missing: str
) -> None:
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, rig.agent_id)  # premise
    runtime = SimpleNamespace(**{**vars(rig.runtime), "tool_registry": ToolRegistry(), missing: None})
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.agentic_dispatch"):
        offered = await _offer(monkeypatch, runtime, rig.agent_id)
    assert SYNTH_TOOL_ID not in offered
    if missing != "tool_registry":
        assert runtime.tool_registry.get(SYNTH_TOOL_ID) is None
    assert [r for r in caplog.records if r.getMessage().startswith("AD-1378:")] == []  # the block never armed, so it never failed


# --------------------------------------------------------------------------- #
# invoke: the order of its steps
# --------------------------------------------------------------------------- #
async def test_invoke_rechecks_allowlist(rig: Rig) -> None:
    worf = rig.ids["security_officer"]
    result = await rig.invoke(context=rig.context(agent_id=worf))
    assert result.output == {"status": "not_played", "reason": "not_enabled", "message": MESSAGES["not_enabled"]}
    assert result.error is None
    off = await rig.invoke(context=rig.context(agent_id=""))
    assert off.output["reason"] == "not_enabled"
    rig.runtime.config.music.enabled = False  # the registry keeps a tool registered for an agent the run no longer offers it to
    disabled = await rig.invoke()
    assert disabled.output["reason"] == "not_enabled"
    for name in ("music_host", "practice_records"):
        rig.runtime.config.music.enabled = True
        setattr(rig.runtime, name, None)
        assert (await rig.invoke()).output["reason"] == "not_enabled", name
        setattr(rig.runtime, name, rig.client if name == "music_host" else rig.records)
    assert rig.client.calls == [] and rig.records.calls == []


async def test_refuses_outside_a_participating_chat_thread(rig: Rig, caplog: pytest.LogCaptureFixture) -> None:
    other = rig.threads.create_thread(title="Worf", participants=[rig.ids["security_officer"]]).id
    cases = {
        "no thread": rig.context(thread_id=""),
        "no thread key": {"agent_id": rig.agent_id},
        "not a string": rig.context(thread_id=7),
        "unknown thread": rig.context(thread_id="no-such-thread"),
        "another agent's thread": rig.context(thread_id=other),
    }
    for label, context in cases.items():
        result = await rig.invoke(context=context)
        assert result.output == {
            "status": "not_played", "reason": "not_in_conversation", "message": MESSAGES["not_in_conversation"],
        }, label
        assert result.error is None, label
    assert rig.client.calls == [] and rig.records.calls == []  # not even the host's hello: a scheduled run starts no worker

    rig.runtime.chat_thread_store = None
    assert (await rig.invoke()).output["reason"] == "not_in_conversation"

    class _Unreadable:
        def get_thread(self, _thread_id: str) -> Any:
            raise OSError("database is locked")

    rig.runtime.chat_thread_store = _Unreadable()
    with caplog.at_level(logging.WARNING, logger=TOOL_LOGGER):
        assert (await rig.invoke()).output["reason"] == "not_in_conversation"
    assert any("could not be read" in message for message in _warnings(caplog))
    assert rig.client.calls == []

    rig.runtime.chat_thread_store = rig.threads
    assert (await rig.invoke()).output["status"] == "played"  # the one-to-one thread names her
    assert rig.client.calls == ["describe", "play"]


@pytest.mark.parametrize(
    ("thread", "agent_id", "included"),
    [
        (ChatThread("t1", "one", ["ezri", "worf"], 0.0, 0.0), "ezri", True),
        (ChatThread("t1", "one", ("ezri",), 0.0, 0.0), "ezri", True),
        (ChatThread(MAIN_CHAT_THREAD_ID, "Main Chat", [], 0.0, 0.0), "ezri", True),  # the main chat's roster is empty by design
        (ChatThread("t1", "one", ["worf"], 0.0, 0.0), "ezri", False),
        (ChatThread("t1", "one", [], 0.0, 0.0), "ezri", False),
        (ChatThread(COMPUTER_THREAD_ID, "Ship's Computer", [], 0.0, 0.0), "ezri", False),
        (ChatThread("t1", "one", "ezri-the-counselor", 0.0, 0.0), "ezri", False),  # a string contains the id, and is not a roster
        (ChatThread("t1", "one", {"ezri"}, 0.0, 0.0), "ezri", False),
        (ChatThread("t1", "one", None, 0.0, 0.0), "ezri", False),
        (ChatThread("t1", "one", ["ezri"], 0.0, 0.0), "", False),
        (ChatThread("t1", "one", ["ezri"], 0.0, 0.0), None, False),
        (ChatThread("t1", "one", [7], 0.0, 0.0), 7, False),
        (ChatThread(MAIN_CHAT_THREAD_ID, "Main Chat", [], 0.0, 0.0), "", False),
        (ChatThread(MAIN_CHAT_THREAD_ID, "Main Chat", [], 0.0, 0.0), None, False),
        (ChatThread(MAIN_CHAT_THREAD_ID, "Main Chat", [], 0.0, 0.0), ["ezri"], False),
    ],
)
def test_thread_includes_agent_is_the_roster_or_the_main_chat(thread: ChatThread, agent_id: Any, included: bool) -> None:
    assert thread_includes_agent(thread, agent_id) is included


async def test_in_conversation_thread_reads_the_store_and_fails_closed(rig: Rig, caplog: pytest.LogCaptureFixture) -> None:
    runtime, ezri, worf = rig.runtime, rig.agent_id, rig.ids["security_officer"]
    main = rig.threads.get_or_create_system_thread(MAIN_CHAT_THREAD_ID, title="Main Chat").id
    computer = rig.threads.get_or_create_system_thread(COMPUTER_THREAD_ID, title="Ship's Computer").id
    empty = rig.threads.create_thread(title="nobody", participants=[]).id
    assert rig.threads.get_thread(main).participants == [], "premise: the stored main chat has an empty roster"
    assert await in_conversation_thread(runtime, ezri, rig.thread_id) is True
    assert await in_conversation_thread(runtime, ezri, main) is True
    assert await in_conversation_thread(runtime, worf, main) is True
    assert await in_conversation_thread(runtime, worf, rig.thread_id) is False
    for refused in (computer, empty, "no-such-thread", "", 7, None):
        assert await in_conversation_thread(runtime, ezri, refused) is False, refused
    for agent in ("", None, 7):
        assert await in_conversation_thread(runtime, agent, rig.thread_id) is False, agent  # type: ignore[arg-type]
        assert await in_conversation_thread(runtime, agent, main) is False, agent  # type: ignore[arg-type]
    assert await in_conversation_thread(SimpleNamespace(), ezri, rig.thread_id) is False  # no store

    class _Unreadable:
        def get_thread(self, _thread_id: str) -> Any:
            raise OSError("database is locked")

    with caplog.at_level(logging.WARNING, logger=TOOL_LOGGER):
        assert await in_conversation_thread(SimpleNamespace(chat_thread_store=_Unreadable()), ezri, main) is False
    assert any("could not be read" in message for message in _warnings(caplog))


async def test_invoke_refuses_a_dispatched_work_item_run_before_asking_the_host(rig: Rig) -> None:
    token = DISPATCHED_WORK_ITEM_RUN.set(True)
    try:
        result = await rig.invoke()
    finally:
        DISPATCHED_WORK_ITEM_RUN.reset(token)
    assert result.output["reason"] == "not_in_conversation" and result.error is None
    assert rig.client.calls == [] and rig.records.calls == []
    assert (await rig.invoke()).output["status"] == "played"  # the same call outside the run plays


def test_the_tool_is_block_only_so_a_grant_never_adds_it() -> None:
    assert SYNTH_TOOL_ID in _BLOCK_ONLY_TOOL_IDS


async def test_the_thread_store_is_read_off_the_event_loop(rig: Rig) -> None:
    seen: list[int] = []
    real = rig.threads

    class _Spy:
        def get_thread(self, thread_id: str) -> Any:
            seen.append(threading.get_ident())
            return real.get_thread(thread_id)

    rig.runtime.chat_thread_store = _Spy()
    assert (await rig.invoke()).output["status"] == "played"
    assert len(seen) == 1 and seen[0] != threading.get_ident()  # a blocking sqlite read never runs on the loop's thread


@pytest.mark.parametrize("extra", ["controls", "curves", "curve", "volume"])
async def test_undeclared_parameters_are_refused_before_anything_else(rig: Rig, extra: str) -> None:
    result = await rig.tool.invoke({**REQUEST, extra: {"expression": [[0, 1]]}}, rig.context())
    assert result.output is None
    assert result.error is not None and result.error.startswith(f"{SYNTH_TOOL_ID}: unknown parameter(s) {extra}.")
    assert rig.client.calls == [] and rig.records.calls == []
    wrong = await rig.tool.invoke({**REQUEST, extra: 1}, rig.context(agent_id=rig.ids["security_officer"]))
    assert wrong.output is None and wrong.error is not None  # the vocabulary gate comes before the allowlist check


@pytest.mark.parametrize("code", ["host_unavailable", "no_instrument", "busy", "host_failed", "timeout", "unsupported"])
async def test_describe_refusals_map_to_host_unavailable_or_no_instrument(rig: Rig, code: str, caplog: pytest.LogCaptureFixture) -> None:
    rig.client.hello = HostRefusal(code, "the host said so")
    with caplog.at_level(logging.WARNING, logger=TOOL_LOGGER):
        result = await rig.invoke()
    reason = code if code in ("host_unavailable", "no_instrument") else "host_unavailable"
    assert result.output == {"status": "not_played", "reason": reason, "message": MESSAGES[reason]}
    # D-M5-1: a fault's error is the reason and the sentence, because the loop shows the agent the error alone.
    assert result.error == (f"host_unavailable: {PINNED_MESSAGES['host_unavailable']}" if reason == "host_unavailable" else None)
    assert rig.client.calls == ["describe"] and rig.records.calls == []
    logged = _warnings(caplog)
    assert any(code in line for line in logged) == (code not in ("host_unavailable", "no_instrument"))


async def test_host_down_says_nothing_was_played(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    client = MusicHostClient(python_path=str(tmp_path / "no-such-python.exe"), host_config_path=str(tmp_path / "host.json"))
    rig = await Rig.build(tmp_path, client=client)
    try:
        with caplog.at_level(logging.WARNING):
            result = await rig.invoke()
    finally:
        client.close()
    assert result.output == {"status": "not_played", "reason": "host_unavailable", "message": PINNED_MESSAGES["host_unavailable"]}
    assert result.error == f"host_unavailable: {PINNED_MESSAGES['host_unavailable']}"  # what the agent is shown: the sentence, not a code
    assert "nothing was played" in result.output["message"] and "scripts/musichost_smoke.py" in result.output["message"]
    assert rig.records.calls == [] and rig.writer.published == []


async def test_invalid_phrase_names_the_problem_and_opens_no_take(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    performed: list[Any] = []
    real_perform = tool_module.perform
    monkeypatch.setattr(tool_module, "perform", lambda *a, **k: performed.append(a) or real_perform(*a, **k))
    for bad in ({**REQUEST, "tempo_bpm": 5}, {**REQUEST, "intent": {"dynamics": "loud"}}, {**REQUEST, "notes": []}):
        result = await rig.invoke(bad)
        assert result.output["status"] == "not_played" and result.output["reason"] == "invalid_phrase"
        assert result.error is None
        assert result.output["message"] and result.output["message"] != MESSAGES["not_enabled"]
    first = await rig.invoke({**REQUEST, "tempo_bpm": 5})
    assert first.output["message"] == "tempo_bpm must be a number from 30 to 240"
    intent = await rig.invoke({**REQUEST, "intent": {"dynamics": "loud"}})
    assert "dynamics must be one of pp, p, mp, mf, f, ff" in intent.output["message"]
    both = await rig.invoke({**REQUEST, "tempo_bpm": 5, "intent": {"dynamics": "loud"}})
    assert both.output["message"].startswith("tempo_bpm")  # the faculty judges the phrase before the skill reads the intent
    assert performed == [] and rig.records.calls == [] and rig.client.plays == []
    assert (await rig.invoke()).output["status"] == "played"
    assert len(performed) == 1  # premise: the spy sees the performer when a phrase is valid


async def test_the_phrase_is_read_against_the_hosts_range_and_the_configured_limit(rig: Rig) -> None:
    low = await rig.invoke({**REQUEST, "notes": [{"pitch": "B1", "beat": 0, "beats": 1}]})
    assert low.output["reason"] == "invalid_phrase" and "below this instrument's range (36 to 96)" in low.output["message"]
    rig.client.hello = HostDescription(**{**HELLO.__dict__, "pitch_range": (60, 61)})
    narrow = await rig.invoke()
    assert narrow.output["reason"] == "invalid_phrase" and "(60 to 61)" in narrow.output["message"]
    rig.client.hello = HELLO
    rig.runtime.config.music.max_phrase_seconds = 2.0
    long = await rig.invoke()
    assert long.output["reason"] == "invalid_phrase" and "over the 2 second limit" in long.output["message"]
    rig.runtime.config.music.max_phrase_seconds = 45.0
    assert (await rig.invoke()).output["status"] == "played"
    assert rig.records.names() == ["open_take", "close_take"]  # only the last one opened a take


async def test_performer_failure_is_invalid_phrase_logged_at_error(rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("a bug in the rules")

    monkeypatch.setattr(tool_module, "perform", broken)
    with caplog.at_level(logging.ERROR, logger=TOOL_LOGGER):
        result = await rig.invoke()
    assert result.output == {
        "status": "not_played", "reason": "invalid_phrase", "message": "The performer could not shape this phrase, so nothing was played.",
    }
    assert result.error is None
    assert any(r.levelno == logging.ERROR and r.exc_info for r in caplog.records if r.name == TOOL_LOGGER)
    assert rig.records.calls == [] and rig.client.plays == []


async def test_the_take_opens_before_the_play_with_the_performance_the_host_plays(rig: Rig) -> None:
    order: list[str] = []
    real_open = rig.records.open_take

    async def open_first(*args: Any) -> Any:
        order.append(f"open_take after {rig.client.calls}")
        return await real_open(*args)

    rig.records.open_take = open_first  # type: ignore[method-assign]
    await rig.invoke()
    assert order == ["open_take after ['describe']"] and rig.client.calls == ["describe", "play"]
    name, args, _ = rig.records.calls[0]
    agent_id, agent_type, thread_id, phrase, interpretation, performance, host = args
    assert (agent_id, agent_type, thread_id, host) == (rig.agent_id, "counselor", rig.thread_id, HELLO)
    assert (phrase, performance) == rig.client.plays[0]  # the take holds exactly what the host is asked to play
    assert [len(marks) for marks in interpretation.marks] == [0, 1] and interpretation.marks[1] == ("accent",)
    assert interpretation.intent.dynamics == "mf" and interpretation.intent.articulation == "legato"
    assert [curve.name for curve in performance.curves] == ["bow_pressure", "expression", "vibrato_depth", "vibrato_rate"]


async def test_the_performer_is_told_only_the_controls_the_host_names(rig: Rig) -> None:
    rig.client.hello = HostDescription(**{**HELLO.__dict__, "controls": ("expression", "vibrato_depth")})
    result = await rig.invoke()
    assert result.output["dropped_controls"] == ["bow_pressure", "vibrato_rate"]
    assert [curve.name for curve in rig.client.plays[0][1].curves] == ["expression", "vibrato_depth"]


# --------------------------------------------------------------------------- #
# invoke: the status table (section 8)
# --------------------------------------------------------------------------- #
TABLE = [
    # id, host outcome, tool status, reason, the fault whose error text is "<reason>: <sentence>" (None: error unset), record outcome
    # (None: the take is discarded)
    ("played", PLAYED, "played", None, None, "played"),
    ("played-no-peak", PlayOutcome("played", 3.0, None, False, 0), "played", None, None, "played"),
    ("played-scaled", PlayOutcome("played", 5.0, -6.0, True, 77), "played", None, None, "played"),
    ("played-at-the-floor", PlayOutcome("played", 3.0, SILENT_DBFS, False, 9), "played", None, None, "played"),
    ("played-below-the-floor", PlayOutcome("played", 3.0, SILENT_DBFS - 0.1, False, 9), "not_played", "silent", "silent", "silent"),
    ("played-silent", PlayOutcome("played", 3.0, -90.0, False, 9), "not_played", "silent", "silent", "silent"),
    ("cancelled", PlayOutcome("cancelled", detail="stopped"), "not_played", "cancelled", None, "cancelled"),
    ("host_failed", PlayOutcome("host_failed", detail="exited 9"), "not_played", "host_failed", "host_failed", "host_failed"),
    ("timeout", PlayOutcome("timeout", detail="too slow"), "not_played", "timeout", "timeout", "timeout"),
    ("busy", PlayOutcome("busy", detail="a phrase is playing"), "not_played", "busy", None, None),
    ("host_unavailable", PlayOutcome("host_unavailable", detail="closed"), "not_played", "host_unavailable", "host_unavailable", None),
    ("no_instrument", PlayOutcome("no_instrument", detail="none loaded"), "not_played", "no_instrument", None, None),
    ("unknown-status", PlayOutcome("exploded", detail="?"), "not_played", "host_failed", "host_failed", "host_failed"),
]


def test_every_play_status_has_a_row_in_the_table() -> None:
    assert {row[1].status for row in TABLE} - {"exploded"} == set(PLAY_STATUSES)


@pytest.mark.parametrize(("outcome", "status", "reason", "error", "recorded"), [row[1:] for row in TABLE], ids=[row[0] for row in TABLE])
async def test_play_status_maps_to_tool_code_and_record(
    rig: Rig, caplog: pytest.LogCaptureFixture, outcome: PlayOutcome, status: str, reason: str | None, error: str | None, recorded: str | None,
) -> None:
    rig.client.outcome = outcome
    with caplog.at_level(logging.ERROR, logger=TOOL_LOGGER):
        result = await rig.invoke()
    # D-M5-1: a fault's error is "<reason>: <sentence>" with the sentence the result's output carries (the agentic loop shows the
    # agent the error alone); every other reason leaves it unset. The text classifier fault observers apply keeps each category.
    expected_error = None if error is None else f"{error}: {result.output['message']}"
    assert result.output["status"] == status and result.error == expected_error
    assert classify_tool_error(result.error) == (None if error is None else FAULT_CATEGORIES[error])
    if status == "played":
        assert set(result.output) == {
            "status", "take_id", "record", "seconds", "notes", "instrument", "heard", "rules", "dropped_controls", "note",
        }
        assert (result.output["seconds"], result.output["notes"], result.output["instrument"]) == (outcome.played_s, 2, "SWAM Violin 3")
        assert result.output["heard"] is False and result.output["rules"] == RULES_ID == "violin/builtin/1"
        assert result.output["dropped_controls"] == [] and result.output["note"] == PLAYED_NOTE
        assert result.output["record"] == f"creative/Ezri/{rig.writer.published[0].slug}.md"
        assert result.output["take_id"] == rig.records.calls[1][1][0].take_id
    else:
        assert set(result.output) == {"status", "reason", "message"} and result.output["reason"] == reason
        assert result.output["message"] == MESSAGES[reason]
        pinned = {**PINNED_MESSAGES, "host_failed": HOST_FAILED_SENTENCE}  # the sentences a test fixes word for word
        assert result.output["message"] == pinned.get(reason, result.output["message"])
    if recorded is None:
        assert rig.records.names() == ["open_take", "discard_take"] and rig.writer.published == []
    else:
        assert rig.records.names() == ["open_take", "close_take"]
        _name, (take, closed_as), facts = rig.records.calls[1]
        assert closed_as == recorded
        if outcome.status == "played":
            assert facts == {
                "played_s": outcome.played_s, "peak_dbfs": outcome.peak_dbfs, "peak_scaled": outcome.peak_scaled,
                "control_events": outcome.control_events,
            }
        else:
            assert facts == {"error": outcome.detail}
        record = rig.writer.records()[0]
        assert record["outcome"] == recorded and record["take_id"] == take.take_id and len(rig.writer.published) == 1
        assert rig.writer.published[0].medium == "music" and rig.writer.published[0].skill_id == "violin_by_ear"
    assert (outcome.status == "exploded") == any(r.levelno == logging.ERROR for r in caplog.records if r.name == TOOL_LOGGER)


@pytest.mark.parametrize("status", ["busy", "host_unavailable", "no_instrument"])
async def test_unplayed_statuses_after_open_take_write_nothing(rig: Rig, status: str, caplog: pytest.LogCaptureFixture) -> None:
    rig.client.outcome = PlayOutcome(status, detail="nothing sounded")
    with caplog.at_level(logging.INFO):
        result = await rig.invoke()
    assert result.output["reason"] == status
    assert rig.records.names() == ["open_take", "discard_take"]  # opened, then dropped: never closed as anything
    assert rig.writer.published == []
    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []  # and no refused close was swallowed
    _name, (take,), _facts = rig.records.calls[1]
    assert take.settled is True
    await rig.records.open_take(rig.agent_id, "counselor", rig.thread_id, *rig.records.calls[0][1][3:])
    assert rig.writer.published == []  # nothing pending was left to bind: the next take rewrites no entry


async def test_a_silent_render_is_recorded_silent_with_its_peak(rig: Rig) -> None:
    rig.client.outcome = PlayOutcome("played", 3.0, -90.0, False, 4)
    result = await rig.invoke()
    assert result.output["reason"] == "silent" and result.output["message"] == PINNED_MESSAGES["silent"]
    assert result.error == f"silent: {PINNED_MESSAGES['silent']}"
    record = rig.writer.records()[0]
    assert (record["outcome"], record["render"]["peak_dbfs"], record["played_seconds"]) == ("silent", -90.0, 3.0)
    assert record["verdict"]["status"] == "pending"


async def test_open_take_failure_plays_the_phrase_and_says_it_was_not_recorded(rig: Rig, caplog: pytest.LogCaptureFixture) -> None:
    rig.records.fail_open = RuntimeError("a bug in the service")
    with caplog.at_level(logging.ERROR, logger=TOOL_LOGGER):
        result = await rig.invoke()
    assert result.output["status"] == "played" and result.output["record"] is None and result.output["take_id"] is None
    assert result.output["note"] == f"{PLAYED_NOTE} This take was not recorded."
    assert rig.client.calls == ["describe", "play"] and rig.records.names() == ["open_take"]
    assert any(r.levelno == logging.ERROR for r in caplog.records if r.name == TOOL_LOGGER)
    rig.client.outcome = PlayOutcome("busy")
    assert (await rig.invoke()).output["reason"] == "busy"  # no take, so nothing is discarded or closed
    assert rig.records.names() == ["open_take", "open_take"]


async def test_a_record_write_failure_is_told(rig: Rig) -> None:
    rig.writer.fail = True
    result = await rig.invoke()
    assert result.output["status"] == "played" and result.output["record"] is None
    assert result.output["take_id"] is not None and result.output["note"].endswith(" This take was not recorded.")
    assert rig.records.names() == ["open_take", "close_take"]


@pytest.mark.parametrize("site", ["describe", "play_runtime", "play_value", "close_runtime"])
async def test_the_tool_never_raises_except_for_cancellation(rig: Rig, site: str, caplog: pytest.LogCaptureFixture) -> None:
    if site == "describe":
        rig.client.hello = RuntimeError("the client is broken")
    elif site == "play_runtime":
        rig.client.outcome = RuntimeError("the client is broken")
    elif site == "play_value":
        rig.client.outcome = ValueError("a performance the wire cannot carry")
    else:
        async def broken_close(*_args: Any, **_kwargs: Any) -> Any:
            raise RuntimeError("the service is broken")

        rig.records.close_take = broken_close  # type: ignore[method-assign]
    with caplog.at_level(logging.ERROR, logger=TOOL_LOGGER):
        result = await rig.invoke()
    if site == "close_runtime":
        assert result.output["status"] == "played" and result.output["record"] is None  # the sound happened; the record did not
    else:
        assert result.output == {"status": "not_played", "reason": "host_failed", "message": HOST_FAILED_SENTENCE}
        assert result.error == f"host_failed: {HOST_FAILED_SENTENCE}"
    assert any(r.levelno == logging.ERROR for r in caplog.records if r.name == TOOL_LOGGER)
    if site in ("play_runtime", "play_value"):
        assert rig.writer.records()[0]["outcome"] == "host_failed"


# --------------------------------------------------------------------------- #
# invoke: cancellation
# --------------------------------------------------------------------------- #
async def test_caller_cancellation_records_cancelled_then_reraises(rig: Rig) -> None:
    rig.client.hold = asyncio.Event()
    task = asyncio.create_task(rig.invoke())
    await _guarded(rig.client.in_play.wait())
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await _guarded(task)
    assert task.cancelled()
    assert rig.records.names() == ["open_take", "close_take"] and rig.records.calls[1][1][1] == "cancelled"
    assert [record["outcome"] for record in rig.writer.records()] == ["cancelled"]
    assert rig.writer.records()[0]["played_seconds"] is None  # how long it sounded before the stop is not known


async def test_a_cancelled_caller_with_no_take_just_reraises(rig: Rig) -> None:
    rig.records.fail_open = RuntimeError("a bug in the service")
    rig.client.hold = asyncio.Event()
    task = asyncio.create_task(rig.invoke())
    await _guarded(rig.client.in_play.wait())
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await _guarded(task)
    assert rig.records.names() == ["open_take"] and rig.writer.published == []


async def test_the_cancelled_close_is_shielded_from_a_second_cancellation(rig: Rig) -> None:
    rig.client.hold = asyncio.Event()
    rig.records.hold_close = asyncio.Event()
    task = asyncio.create_task(rig.invoke())
    await _guarded(rig.client.in_play.wait())
    task.cancel()
    await _guarded(rig.records.close_entered.wait())  # the close is running, held inside the shield
    pending = set(rig.tool._closing)
    assert len(pending) == 1, "the pending close is held while it runs"
    task.cancel()  # a second cancellation
    done, _ = await asyncio.wait({task}, timeout=HANG_GUARD_S)
    assert task in done and task.cancelled()
    assert not rig.records.close_done.is_set() and rig.writer.published == []  # still held: the caller did not wait for it
    rig.records.hold_close.set()
    await _guarded(rig.records.close_done.wait())  # the close was not cancelled with its caller
    await _guarded(asyncio.wait(pending))
    assert rig.tool._closing == set(), "a finished close is dropped"
    assert [record["outcome"] for record in rig.writer.records()] == ["cancelled"]


async def test_the_cancelled_close_is_bounded(rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setattr(tool_module, "CANCEL_CLOSE_S", 0.2)
    rig.client.hold = asyncio.Event()
    rig.records.hold_close = asyncio.Event()
    task = asyncio.create_task(rig.invoke())
    await _guarded(rig.client.in_play.wait())
    with caplog.at_level(logging.WARNING, logger=TOOL_LOGGER):
        task.cancel()
        done, _ = await asyncio.wait({task}, timeout=BOUND_GUARD_S)
        assert task in done, "the cancelled caller was not released by the bound on the close"
    assert task.cancelled() and rig.records.close_entered.is_set() and not rig.records.close_done.is_set()
    assert any("took more than 0.2 s" in message for message in _warnings(caplog))
    rig.records.hold_close.set()  # let the close that outlived its caller finish, so nothing is left running
    await _guarded(rig.records.close_done.wait())
    assert [record["outcome"] for record in rig.writer.records()] == ["cancelled"]


# --------------------------------------------------------------------------- #
# The real client over the real worker loop with the stand-in engine
# --------------------------------------------------------------------------- #
@pytest.fixture
def workers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    root = tmp_path / "host-tmp"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))  # the clients' private directories land in the test's own tree
    made: list[MusicHostClient] = []
    config = fake.write_host_config(tmp_path)

    def make(*options: str, **overrides: Any) -> MusicHostClient:
        source = (
            "import runpy, sys\n"
            f"sys.argv[1:1] = {list(options)!r}\n"
            f"runpy.run_path({str(FAKE_PATH)!r}, run_name='__main__')\n"
        )
        script = tmp_path / f"worker-{len(made)}.py"
        script.write_text(source, encoding="utf-8")
        client = MusicHostClient(
            **{"python_path": sys.executable, "host_config_path": str(config), "worker_script": str(script), **overrides}
        )
        made.append(client)
        return client

    yield make
    for client in made:
        client.close()
    assert [t.name for t in threading.enumerate() if t.name.startswith("probos-music")] == []


async def test_silent_render_is_not_played_and_recorded_silent(tmp_path: Path, workers: Any) -> None:
    rig = await Rig.build(tmp_path, client=workers("--peak-dbfs", "-90"))
    result = await rig.invoke()
    assert result.output == {"status": "not_played", "reason": "silent", "message": PINNED_MESSAGES["silent"]}
    assert result.error == f"silent: {PINNED_MESSAGES['silent']}"  # a render the worker measured below the floor, told in words
    [record] = rig.writer.records()
    assert record["outcome"] == "silent" and record["render"]["peak_dbfs"] == -90.0 and record["audio_kept"] is False
    assert record["instrument"]["name"] == "Fake violin"
    (tmp_path / "audible").mkdir()
    audible = await Rig.build(tmp_path / "audible", client=workers("--peak-dbfs", "-12"))
    ok = await audible.invoke()  # the control: the same worker loop, an audible render
    assert ok.output["status"] == "played" and ok.output["instrument"] == "Fake violin" and ok.error is None
    assert audible.writer.records()[0]["outcome"] == "played"


async def test_played_result_names_rules_and_dropped_controls(tmp_path: Path, workers: Any) -> None:
    rig = await Rig.build(tmp_path, client=workers("--controls", "expression,vibrato_depth"))
    result = await rig.invoke()
    assert result.output["status"] == "played" and result.error is None
    assert result.output["rules"] == "violin/builtin/1" and result.output["heard"] is False
    assert result.output["dropped_controls"] == ["bow_pressure", "vibrato_rate"]
    assert result.output["notes"] == 2 and result.output["seconds"] == pytest.approx(2 * 0.5 + 2 * 0.5 + 1.0)
    [record] = rig.writer.records()
    assert record["performer"]["dropped_controls"] == ["bow_pressure", "vibrato_rate"]
    assert sorted(record["performer"]["curves"]) == ["expression", "vibrato_depth"]


async def test_a_second_phrase_while_one_plays_is_busy_and_writes_nothing(tmp_path: Path, workers: Any) -> None:
    rig = await Rig.build(tmp_path, client=workers("--hang"))
    first = asyncio.create_task(rig.invoke())
    for _ in range(int(HANG_GUARD_S * 100)):  # until the worker itself says it is playing: that is the evidence the first holds it
        request_id, line = encode_request("health")
        if rig.records.calls and decode_reply(await asyncio.to_thread(rig.client.exchange, line), request_id).get("state") == "playing":
            break
        await asyncio.sleep(0.01)
    else:
        first.cancel()
        pytest.fail("the first phrase never reached the worker")
    busy = await rig.invoke()
    assert busy.output["reason"] == "busy" and busy.error is None
    assert rig.records.names() == ["open_take", "open_take", "discard_take"]
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await _guarded(first)
    assert [r["outcome"] for r in rig.writer.records()] == ["cancelled"]  # the busy take was dropped; only the first is recorded


# --------------------------------------------------------------------------- #
# The source tree
# --------------------------------------------------------------------------- #
FORBIDDEN_PACKAGES = ("pedalboard", "dawdreamer", "juce", "sounddevice", "mido", "rtmidi")


def _forbidden_imports(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        elif (
            isinstance(node, ast.Call)
            and ast.unparse(node.func) in ("importlib.import_module", "__import__")
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            names = [node.args[0].value]
        found.update(name.split(".")[0] for name in names if name.split(".")[0] in FORBIDDEN_PACKAGES)
    return found


def test_no_module_under_src_imports_gpl_or_audio_packages() -> None:
    sample = ast.parse(
        "import pedalboard\nfrom sounddevice import play\nimport mido.ports as p\nimport importlib\n"
        "importlib.import_module('rtmidi')\n__import__('dawdreamer')\nfrom juce import x\nimport os\nfrom . import mido\n"
    )
    assert _forbidden_imports(sample) == set(FORBIDDEN_PACKAGES)  # premise: the matcher sees every form it must
    files = sorted((REPO / "src" / "probos").rglob("*.py"))
    assert len(files) > 500  # premise: the scan reads the real tree
    offenders = {str(path.relative_to(REPO)): hits for path in files if (hits := _forbidden_imports(ast.parse(path.read_bytes())))}
    assert offenders == {}


# --------------------------------------------------------------------------- #
# Wiring (5d) and shutdown (5e)
# --------------------------------------------------------------------------- #
def _wiring_runtime(tmp_path: Path, **over: Any) -> SimpleNamespace:
    attributes: dict[str, Any] = {
        "creative_output_writer": Writer(),
        "chat_thread_store": ChatThreadStore(tmp_path / "threads.db"),
        "callsign_registry": Callsigns({"counselor": "Ezri"}),
    }
    attributes.update(over)
    return SimpleNamespace(**attributes)


def test_wire_music_builds_the_client_and_the_service_and_starts_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    def spawn(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("wiring started a process")

    monkeypatch.setattr(subprocess, "Popen", spawn)
    runtime = _wiring_runtime(tmp_path)
    config = music_config(allowlist=("counselor", "no_such_role"))
    with caplog.at_level(logging.INFO, logger=finalize_module.logger.name):
        assert finalize_module._wire_music(runtime=runtime, config=config) is True
    try:
        assert isinstance(runtime.music_host, MusicHostClient) and runtime.music_host.closed is False
        assert isinstance(runtime.practice_records, PracticeRecordService)
        assert [t.name for t in threading.enumerate() if t.name.startswith("probos-music")] == []
        lines = [
            r.getMessage() for r in caplog.records
            if r.name == finalize_module.logger.name and r.levelno == logging.INFO and "AD-1378" in r.getMessage()
        ]
        assert len(lines) == 1  # one line, naming each allowlisted type and the callsign it resolves to
        assert "counselor (Ezri)" in lines[0] and "no_such_role ((no crew member))" in lines[0]
    finally:
        runtime.music_host.close()


async def test_wire_music_gives_the_client_the_configured_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    launched: list[list[str]] = []

    def spawn(argv: list[str], **_kwargs: Any) -> Any:
        launched.append(argv)
        raise OSError("no process in this test")

    monkeypatch.setattr(subprocess, "Popen", spawn)
    config = music_config()
    config.music.python_path = sys.executable
    config.music.host_config_path = str(tmp_path / "my-host.json")
    runtime = _wiring_runtime(tmp_path)
    assert finalize_module._wire_music(runtime=runtime, config=config) is True
    try:
        refusal = await runtime.music_host.describe()
    finally:
        runtime.music_host.close()
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    [argv] = launched
    assert Path(argv[0]).resolve() == Path(sys.executable).resolve()
    assert argv[1:2] == ["-I"] and Path(argv[2]).name == "musichost_worker.py"
    assert argv[3:] == ["--host-config", str(tmp_path / "my-host.json")]


@pytest.mark.parametrize("case", ["disabled", "no_music_section", "no_writer", "no_threads", "no_callsigns"])
def test_wire_music_stays_off_or_unwired_with_a_warning(tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str) -> None:
    over: dict[str, Any] = {}
    config = music_config(enabled=case != "disabled")
    if case == "no_music_section":
        config = SimpleNamespace()
    elif case == "no_writer":
        over["creative_output_writer"] = None
    elif case == "no_threads":
        over["chat_thread_store"] = None
    elif case == "no_callsigns":
        over["callsign_registry"] = None
    runtime = _wiring_runtime(tmp_path, **over)
    with caplog.at_level(logging.INFO, logger=finalize_module.logger.name):
        assert finalize_module._wire_music(runtime=runtime, config=config) is False
    assert not hasattr(runtime, "music_host") and not hasattr(runtime, "practice_records")
    warned = [r.getMessage() for r in caplog.records if r.name == finalize_module.logger.name and r.levelno == logging.WARNING]
    if case in ("disabled", "no_music_section"):
        assert warned == [] and [r for r in caplog.records if "AD-1378" in r.getMessage()] == []
    elif case == "no_writer":
        assert warned == [
            "AD-1378: music is enabled but creative_expression is off, so takes could not be recorded; the tool stays unoffered"
        ]
    else:
        assert len(warned) == 1 and "AD-1378" in warned[0] and "the tool stays unoffered" in warned[0]


def test_close_music_host_closes_once_and_never_raises(caplog: pytest.LogCaptureFixture) -> None:
    client = MusicHostClient(python_path="python", host_config_path="host.json")
    runtime = SimpleNamespace(music_host=client)
    shutdown_module._close_music_host(runtime)
    assert client.closed is True
    shutdown_module._close_music_host(runtime)  # idempotent
    with caplog.at_level(logging.WARNING, logger=shutdown_module.logger.name):
        shutdown_module._close_music_host(SimpleNamespace())  # nothing wired: nothing to stop
        shutdown_module._close_music_host(SimpleNamespace(music_host=object()))  # not a client: left alone
    assert [r for r in caplog.records if "AD-1378" in r.getMessage()] == []  # and neither is a failure to stop one

    class _Failing(MusicHostClient):
        def close(self) -> None:
            raise RuntimeError("the host would not stop")

    with caplog.at_level(logging.WARNING, logger=shutdown_module.logger.name):
        shutdown_module._close_music_host(SimpleNamespace(music_host=_Failing(python_path="python", host_config_path="host.json")))
    assert any("AD-1378" in r.getMessage() and r.exc_info for r in caplog.records if r.levelno == logging.WARNING)


def _call_lines(function: Callable[..., Any], name: str) -> list[int]:
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name]


def test_music_is_wired_right_after_creative_expression_and_closed_right_after_the_voice() -> None:
    creative = _call_lines(finalize_module.finalize_startup, "_wire_creative_expression")
    music = _call_lines(finalize_module.finalize_startup, "_wire_music")
    assert len(creative) == len(music) == 1 and creative[0] < music[0]  # the writer it records through exists first
    between = [
        line for name in ("_wire_classification_gate", "_wire_autonomy_boundaries")
        for line in _call_lines(finalize_module.finalize_startup, name)
    ]
    assert between and all(music[0] < line for line in between)  # premise: the scan sees the calls around it
    voice = _call_lines(shutdown_module.shutdown, "_close_voice_synthesis")
    host = _call_lines(shutdown_module.shutdown, "_close_music_host")
    assert len(voice) == len(host) == 1 and voice[0] < host[0]
