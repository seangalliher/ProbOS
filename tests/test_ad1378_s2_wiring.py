"""AD-1378 S2 (L4c2, #1935): the lesson offer notes, the wiring of the audio floor and the lesson service, the records reader of the
practice record service, and the close of the recording store (contract sections 9 and 15; D8, D10, D18, D22; A43, A48, A65, A92).

The runtime is S0's vessel (``tests/test_ad1378_s0_e2e.py``): the real chat route, intent bus, counselor agent,
``WorkItemAgenticExecutor``, tool registry, practice record service, writer and Ship's Records store. Hearing, the audio floor and the
lesson service are wired into it by the shipped ``_wire_hearing``, ``_wire_audio_floor`` and ``_wire_lessons`` over a real crew profile
store, and shut down by the shipped ``_close_*`` functions. The host client and the listener the wiring builds are replaced by the
real ones over the two stand-in workers, as S0's and S1's end-to-end tests do. The model is scripted.
"""

from __future__ import annotations

import ast
import asyncio
import dataclasses
import json
import logging
import subprocess
import threading
import time
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.audio import recordings as recordings_module
from probos.audio.floor import AudioFloor
from probos.audio.hearing.listener import HearingListener
from probos.audio.recordings import IO_THREAD_PREFIX, FilesystemRecordingStore
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock, tool_registration_to_llm_definition
from probos.cognitive.tool_manifest import definition_bytes
from probos.config import SystemConfig
from probos.crew_profile import ProfileStore
from probos.events import EventType
from probos.skills.violin import lesson as lesson_module
from probos.skills.violin.lesson import LessonService
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.tools.conversation_scope import in_conversation_thread
from probos.tools.hearing_tool import DESCRIPTION, HEARING_MUTED_NOTE, HEARING_ON_NOTE, HEARING_TOOL_ID
from probos.tools.lesson_port import LESSON_OPEN_NOTE, LESSON_PAUSED_NOTE, LessonRefusal
from probos.tools.synth_phrase_tool import SYNTH_TOOL_ID
from tests.test_ad1378_s0_e2e import RouteOntology, ScriptedLLM, Vessel, _Response
from tests.test_ad1378_s0_synth_tool import Callsigns, music_config, workers  # noqa: F401  (``workers`` is a fixture)
from tests.test_ad1378_s1_e2e import INPUT_PROFILE
from tests.test_ad1378_s1_hearing_tool import (  # noqa: F401  (``made_listeners`` is a fixture)
    _fake_listener,
    _Grants,
    _Heavy,
    _offered,
    _statement_calls,
    made_listeners,
)
from tests.test_ad1378_s2_tool_hooks import LABEL, PLAY_REQUEST, TIMELINE, _reply_file, _tree

LESSON_TOOLS = (SYNTH_TOOL_ID, HEARING_TOOL_ID)
WIRING = finalize_module.logger.name
DISPATCH = "probos.cognitive.agentic_dispatch"
ROLES = ("counselor", "security_officer", "no_such_role")  # the third matches no crew member
PROCESS = pytest.mark.process_timing(
    reason="AD-1378 S2 L4c2: the real stand-in listener and music host start as processes, and the whole turn must end inside the route's 60 s bus timeout"
)


# --------------------------------------------------------------------------- #
# The vessel: S0's runtime with hearing, the audio floor and the lesson service wired in by the shipped functions
# --------------------------------------------------------------------------- #
class Events:
    """The runtime's ``emit_event``: every event it is given, in order, with what ``runtime.lessons`` was at that moment."""

    def __init__(self, runtime: Any = None) -> None:
        self.runtime = runtime
        self.rows: list[SimpleNamespace] = []

    def __call__(self, event: Any, data: Any = None, **_kwargs: Any) -> None:
        self.rows.append(SimpleNamespace(event=event, data=data, lessons=getattr(self.runtime, "lessons", "unset")))

    def of(self, event: EventType) -> list[SimpleNamespace]:
        return [row for row in self.rows if row.event is event]


class VesselOntology(RouteOntology):
    """The route's ontology, which also answers the vessel's instance id, as the lesson service's timeline reads it."""

    def get_vessel_identity(self) -> SimpleNamespace:
        return SimpleNamespace(instance_id=TIMELINE)


class LoopLLM(ScriptedLLM):
    """The model: each step is ``(tool id, arguments)``, a call of that tool, or the text of an answer."""

    async def complete(self, request: Any, **_kwargs: Any) -> _Response:
        self.requests.append(request)
        step = self.steps.pop(0)
        if isinstance(step, tuple):
            tool_id, arguments = step
            call = ToolCallRequest(id=f"call-{len(self.requests)}", name=tool_id, arguments=arguments)
            return _Response([TextBlock(text="On it."), ToolUseBlock(tool_call=call)], "On it.")
        return _Response([TextBlock(text=step)], step)

    def offered_definition(self, index: int, tool_id: str) -> dict[str, Any]:
        [definition] = [d for d in self.requests[index].tools or [] if (d.get("function") or {}).get("name") == tool_id]
        return definition


class LessonVessel(Vessel):
    """S0's vessel, with hearing, the floor and the lessons wired by the real functions over a real profile store."""

    events: Events
    profiles: ProfileStore
    worf_id: str
    worf_thread: str

    @classmethod
    async def assemble(
        cls,
        tmp_path: Path,
        workers: Any,
        listeners: list[HearingListener],
        *,
        wire_lessons: bool = True,
    ) -> LessonVessel:
        vessel = await cls.build(tmp_path, workers, "--write-wav")  # the music host: the real client over the stand-in worker
        assert isinstance(vessel, cls)
        runtime, config = vessel.runtime, vessel.runtime.config
        vessel.events = Events(runtime)
        vessel.profiles = ProfileStore(str(tmp_path / "crew_profiles.db"))
        for agent_type, callsign in (("counselor", "Ezri"), ("security_officer", "Worf")):
            vessel.profiles.get_or_create(vessel.ids[agent_type], agent_type=agent_type, callsign=callsign)
        vessel.worf_id = vessel.ids["security_officer"]
        vessel.worf_thread = vessel.threads.get_or_create_default_for_agent(vessel.worf_id, "Worf").id
        (tmp_path / "hearing.json").write_text(json.dumps(INPUT_PROFILE), encoding="utf-8")
        runtime.profile_store, runtime.emit_event, runtime.data_dir = vessel.profiles, vessel.events, tmp_path / "data"
        runtime.ontology = VesselOntology()
        config.hearing.enabled, config.hearing.crew_allowlist = True, ["counselor"]
        config.hearing.profile_path = str(tmp_path / "hearing.json")
        config.lessons.enabled, config.lessons.crew_allowlist = True, ["counselor"]
        assert finalize_module._wire_hearing(runtime=runtime, config=config) is True
        runtime.hearing_listener.close()  # the unstarted listener the wiring built
        runtime.hearing_listener = _fake_listener(listeners, tmp_path, "--write-wav", "--frames", str(_reply_file(tmp_path, "slurred")))
        assert finalize_module._wire_audio_floor(runtime=runtime, config=config) is True
        if wire_lessons:
            assert await finalize_module._wire_lessons(runtime=runtime, config=config) is True
        return vessel

    async def connect(self, llm: Any) -> Any:
        agent = await super().connect(llm)
        self.runtime.ontology = VesselOntology()  # the route's own, with the vessel's instance id too
        return agent

    async def start_lesson(self, who: str = "counselor") -> str:
        """The Captain's start of a lesson for ``who``, in his one-to-one conversation: its id."""
        agent_id, thread_id = (self.agent_id, self.thread_id) if who == "counselor" else (self.worf_id, self.worf_thread)
        started = await self.runtime.lessons.start(
            agent_id=agent_id, agent_type=who, thread_id=thread_id, phrase_label=LABEL, retention_check=False
        )
        assert isinstance(started, dict), started  # premise: the lesson opened
        return str(started["lesson_id"])

    def elsewhere(self) -> str:
        """Another conversation of hers: a thread she is in, which is not the one her lesson is in."""
        return self.threads.create_thread(title="Elsewhere", participants=[self.agent_id, "captain"]).id

    def run_out(self, seconds: float = 360.0) -> None:
        """The open lesson, made to be ``seconds`` older and not closed: only a call that waits closes it (A92)."""
        beats = self.runtime.lessons._beats  # noqa: SLF001
        live = beats.live
        assert live is not None
        beats.live = dataclasses.replace(live, started=live.started - seconds, active=live.active - seconds)

    def without_lessons(self) -> SimpleNamespace:
        """The same runtime with no ``lessons`` attribute at all: what S0 and S1 offered."""
        return SimpleNamespace(**{name: value for name, value in vars(self.runtime).items() if name != "lessons"})

    async def offers(self, monkeypatch: pytest.MonkeyPatch, *, runtime: Any = None, thread_id: str | None = None) -> dict[str, Any]:
        """The definitions the real executor hands the model for one Captain turn, by tool name."""
        return await _offered(monkeypatch, self.runtime if runtime is None else runtime, self.agent_id, thread_id=thread_id or self.thread_id)

    async def lesson_json(self) -> dict[str, Any]:
        [record] = await self.runtime.lesson_recordings.read_lessons()
        assert isinstance(record, dict), record
        return record


@pytest.fixture
async def make_vessel(tmp_path: Path, workers: Any, made_listeners: list[HearingListener]) -> Any:  # noqa: F811
    """Builds a lesson vessel and, at teardown, closes what the vessel's shutdown closes (the workers and the listeners are the
    fixtures' own)."""
    built: list[LessonVessel] = []

    async def make(**options: Any) -> LessonVessel:
        vessel = await LessonVessel.assemble(tmp_path, workers, made_listeners, **options)
        built.append(vessel)
        return vessel

    yield make
    for vessel in built:
        shutdown_module._close_lessons(vessel.runtime)
        shutdown_module._close_hearing(vessel.runtime)
        vessel.profiles.close()
    for thread in [item for item in threading.enumerate() if item.name.startswith(IO_THREAD_PREFIX)]:
        thread.join(timeout=5)


class _Store(FilesystemRecordingStore):
    """The real store, which notes each one built, so that a test can ask whether the wiring built one and closed it."""

    built: list[_Store] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _Store.built.append(self)


@pytest.fixture
def built_stores(monkeypatch: pytest.MonkeyPatch) -> Any:
    _Store.built = []
    monkeypatch.setattr(recordings_module, "FilesystemRecordingStore", _Store)  # ``_wire_lessons`` looks the class up as it runs
    yield _Store.built
    for store in _Store.built:
        store.close()


def _text(definition: dict[str, Any]) -> str:
    return str(definition["function"]["description"])


def _described(offered: dict[str, Any], tool_id: str) -> str:
    return _text(offered[tool_id])


def _frozen(offered: dict[str, Any], *, apart: tuple[str, ...] = ()) -> dict[str, str]:
    return {name: json.dumps(definition) for name, definition in offered.items() if name not in apart}


def _lines(caplog: pytest.LogCaptureFixture, level: int, logger: str = WIRING) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == logger and r.levelno == level and "AD-1378" in r.getMessage()]


def _no_process(monkeypatch: pytest.MonkeyPatch) -> None:
    def spawn(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("the wiring started a process")

    monkeypatch.setattr(subprocess, "Popen", spawn)


def _threads() -> set[threading.Thread]:
    return set(threading.enumerate())


def _ours_since(before: set[threading.Thread]) -> set[str]:
    """The names of the threads ProbOS's own code has started since ``before`` (the workers' and the store's, not the loop's or the pool's).
    Threads are compared as objects, not by name: two stores' threads have the same name."""
    return {item.name for item in _threads() - before if item.name.startswith("probos-")}


def _record(root: Path, lesson_id: str) -> dict[str, Any]:
    """``lesson.json`` as it is on disk, read without the store (which a clean stop has closed)."""
    return json.loads((root / lesson_id / "lesson.json").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# The whole loop, once, across every seam
# --------------------------------------------------------------------------- #
@PROCESS
async def test_the_captains_lesson_runs_through_the_real_wiring_the_offer_the_two_tools_and_the_records(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    vessel = await make_vessel()
    lesson_id = await vessel.start_lesson()
    llm = LoopLLM((HEARING_TOOL_ID, {}), (SYNTH_TOOL_ID, PLAY_REQUEST), "Your phrase, and mine.")

    reply = await vessel.chat(llm, "Ezri, listen to my phrase, then play it back.")

    assert reply["response"].startswith("Your phrase, and mine.")
    # The offer: both lesson tools, each with the lesson's note, the hearing one after S1's own.
    assert _text(llm.offered_definition(0, HEARING_TOOL_ID)) == DESCRIPTION + HEARING_ON_NOTE + LESSON_OPEN_NOTE
    assert _text(llm.offered_definition(0, SYNTH_TOOL_ID)).endswith(LESSON_OPEN_NOTE)
    assert HEARING_ON_NOTE not in _text(llm.offered_definition(0, SYNTH_TOOL_ID))  # hearing's own note is hearing's alone
    # Both calls were the lesson's beats: each result carries the ``lesson`` block.
    heard_call, played_call = vessel.registry.calls
    assert (heard_call.tool_id, played_call.tool_id) == (HEARING_TOOL_ID, SYNTH_TOOL_ID)
    heard, played = heard_call.result.output, played_call.result.output
    assert heard_call.result.error is None and played_call.result.error is None
    assert (heard["status"], played["status"]) == ("heard", "played")
    for block in (heard["lesson"], played["lesson"]):
        assert (block["records_audio"], block["recorded"], block["recording_note"]) == (True, True, LESSON_OPEN_NOTE)
    assert played["lesson"]["measured"]["against"]["beat"] == "phrase"  # her attempt was measured against the phrase she heard
    # ``lesson.json`` holds the phrase and the attempt, each with a committed recording the store lists and holds.
    record = await vessel.lesson_json()
    round_one = record["rounds"][0]
    assert (record["lesson_id"], record["state"], record["status"]) == (lesson_id, "awaiting_model", "open")
    store = vessel.runtime.lesson_recordings
    metas = {meta.beat: meta for meta in await store.list_recordings(lesson_id=lesson_id)}
    assert set(metas) == {"phrase", "attempt"}
    assert (metas["phrase"].kind, metas["attempt"].kind) == ("captain_instrument", "agent_synth")
    assert round_one["phrase"]["recording"]["recording_id"] == metas["phrase"].recording_id
    assert round_one["attempt"]["recording"]["recording_id"] == metas["attempt"].recording_id
    for meta in metas.values():
        assert (await store.audio_path(meta.recording_id)).is_file()
    # The take record, in the real Ship's Records, carries the lesson's fields.
    _frontmatter, take = vessel.entry(played["record"])
    assert take["round"] == {"lesson_id": lesson_id, "round": 1, "beat": "attempt"} and take["session"] == lesson_id
    assert take["recording"] == round_one["attempt"]["recording"] and take["measured"] == played["lesson"]["measured"]
    assert vessel.runtime.audio_floor.held is None  # both holds were released

    # Under a manifest that withholds every definition over its threshold, both noted definitions are offered whole; without the
    # lesson's note the synth definition is withheld, so it is the note that spares it.
    runtime = vessel.runtime
    runtime.config.agentic_tools.deferred_tool_schema_threshold_bytes = 300
    runtime.tool_registry.register(_Heavy(), provider="test", tags=["probe"])
    runtime.tool_permission_store = _Grants(_Heavy.tool_id)
    for tool_id in LESSON_TOOLS:
        assert definition_bytes(tool_registration_to_llm_definition(runtime.tool_registry.get(tool_id))) > 300  # premise: over it
    noted = await vessel.offers(monkeypatch)
    assert "load_tools" in noted and _Heavy.tool_id not in noted  # premise: the deferral is armed and withholds what is over it
    assert _described(noted, HEARING_TOOL_ID).endswith(HEARING_ON_NOTE + LESSON_OPEN_NOTE)
    assert _described(noted, SYNTH_TOOL_ID).endswith(LESSON_OPEN_NOTE)
    for tool_id in LESSON_TOOLS:
        assert noted[tool_id]["function"]["parameters"] == tool_registration_to_llm_definition(runtime.tool_registry.get(tool_id))["function"]["parameters"]
    assert (await runtime.lessons.end(lesson_id))["status"] == "closed"
    unnoted = await vessel.offers(monkeypatch)
    assert SYNTH_TOOL_ID not in unnoted and _described(unnoted, HEARING_TOOL_ID) == DESCRIPTION + HEARING_ON_NOTE


# --------------------------------------------------------------------------- #
# The offer notes (D22): ``agentic_dispatch.py``, S1's hearing block and S0's synth block
# --------------------------------------------------------------------------- #
async def test_with_her_lesson_open_here_each_definition_gets_the_lesson_note_after_its_own(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    vessel = await make_vessel()
    bare = await vessel.offers(monkeypatch, runtime=vessel.without_lessons())
    assert _described(bare, HEARING_TOOL_ID) == DESCRIPTION + HEARING_ON_NOTE  # premise: what S1 offers, and S0
    await vessel.start_lesson()

    offered = await vessel.offers(monkeypatch)

    assert _described(offered, HEARING_TOOL_ID) == _described(bare, HEARING_TOOL_ID) + LESSON_OPEN_NOTE
    assert _described(offered, SYNTH_TOOL_ID) == _described(bare, SYNTH_TOOL_ID) + LESSON_OPEN_NOTE
    for tool_id in LESSON_TOOLS:  # only the description moved
        assert {**offered[tool_id]["function"], "description": ""} == {**bare[tool_id]["function"], "description": ""}
    registered = {tool_id: tool_registration_to_llm_definition(vessel.runtime.tool_registry.get(tool_id)) for tool_id in LESSON_TOOLS}
    assert (_text(registered[HEARING_TOOL_ID]), _text(registered[SYNTH_TOOL_ID])) == (DESCRIPTION, _described(bare, SYNTH_TOOL_ID))  # the registry's own were not rewritten
    assert _frozen(offered, apart=LESSON_TOOLS) == _frozen(bare, apart=LESSON_TOOLS)  # no other definition moved
    assert {name for name in offered if LESSON_OPEN_NOTE in _described(offered, name)} == set(LESSON_TOOLS)


@pytest.mark.parametrize("case", ["no_lesson", "another_thread", "another_agent", "expired"])
async def test_without_a_lesson_open_for_her_here_both_definitions_are_what_they_were_without_lessons(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    vessel = await make_vessel(wire_lessons=False)
    config = vessel.runtime.config
    config.lessons.idle_minutes, config.lessons.max_minutes = 5, 10  # the shortest the config allows: six minutes is past the idle limit
    assert await finalize_module._wire_lessons(runtime=vessel.runtime, config=config) is True
    service, thread_id = vessel.runtime.lessons, vessel.thread_id
    if case == "another_thread":
        await vessel.start_lesson()
        assert service.offer_note(vessel.agent_id, vessel.thread_id) == LESSON_OPEN_NOTE  # premise: it is hers, in the other one
        thread_id = vessel.elsewhere()
    elif case == "another_agent":
        await vessel.start_lesson("security_officer")
        assert service.offer_note(vessel.worf_id, vessel.worf_thread) == LESSON_OPEN_NOTE  # premise: it is his
    elif case == "expired":
        await vessel.start_lesson()
        assert service.offer_note(vessel.agent_id, vessel.thread_id) == LESSON_OPEN_NOTE  # premise: it was offered while it ran
        vessel.run_out()  # six minutes with no beat: the configured idle limit, not the default 20, has passed
        assert service._beats.live is not None  # noqa: SLF001  (it has run out and is still open: A92)
    assert service.offer_note(vessel.agent_id, thread_id) is None
    bare = await vessel.offers(monkeypatch, runtime=vessel.without_lessons(), thread_id=thread_id)

    offered = await vessel.offers(monkeypatch, thread_id=thread_id)

    assert set(LESSON_TOOLS) <= set(offered)  # premise: both are offered
    assert _frozen(offered) == _frozen(bare)  # byte for byte, the whole offer
    assert LESSON_OPEN_NOTE not in "".join(_described(offered, name) for name in LESSON_TOOLS)


async def test_a_muted_agent_with_a_lesson_open_is_offered_the_paused_note_and_the_open_one_again_on_unmute(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    vessel = await make_vessel()
    await vessel.start_lesson()
    assert vessel.runtime.hearing_control.set_muted(vessel.agent_id, True).changed  # the Captain mutes hearing: the lesson is paused
    bare = await vessel.offers(monkeypatch, runtime=vessel.without_lessons())
    assert _described(bare, HEARING_TOOL_ID) == DESCRIPTION + HEARING_MUTED_NOTE  # premise

    offered = await vessel.offers(monkeypatch)

    assert _described(offered, HEARING_TOOL_ID) == DESCRIPTION + HEARING_MUTED_NOTE + LESSON_PAUSED_NOTE
    assert _described(offered, SYNTH_TOOL_ID) == _described(bare, SYNTH_TOOL_ID) + LESSON_PAUSED_NOTE
    assert LESSON_OPEN_NOTE not in _described(offered, HEARING_TOOL_ID) + _described(offered, SYNTH_TOOL_ID)
    assert vessel.runtime.hearing_control.set_muted(vessel.agent_id, False).changed  # the state is read on each run
    again = await vessel.offers(monkeypatch)
    assert _described(again, HEARING_TOOL_ID) == DESCRIPTION + HEARING_ON_NOTE + LESSON_OPEN_NOTE
    assert _described(again, SYNTH_TOOL_ID) == _described(bare, SYNTH_TOOL_ID) + LESSON_OPEN_NOTE


async def test_the_synth_definition_with_the_lesson_note_is_kept_out_of_manifest_deferral(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    vessel = await make_vessel()
    runtime = vessel.runtime
    runtime.config.agentic_tools.deferred_tool_schema_threshold_bytes = 300
    runtime.tool_registry.register(_Heavy(), provider="test", tags=["probe"])
    runtime.tool_permission_store = _Grants(_Heavy.tool_id)
    before = await vessel.offers(monkeypatch)
    assert "load_tools" in before and _Heavy.tool_id not in before  # premise: the deferral is armed
    assert SYNTH_TOOL_ID not in before  # premise: with no lesson open, the threshold withholds the synth definition
    registered = tool_registration_to_llm_definition(runtime.tool_registry.get(SYNTH_TOOL_ID))
    assert definition_bytes(registered) > 300

    await vessel.start_lesson()
    during = await vessel.offers(monkeypatch)

    assert SYNTH_TOOL_ID in during and _described(during, SYNTH_TOOL_ID) == _described({SYNTH_TOOL_ID: registered}, SYNTH_TOOL_ID) + LESSON_OPEN_NOTE
    assert during[SYNTH_TOOL_ID]["function"]["parameters"] == registered["function"]["parameters"]  # whole, not a manifest line


async def test_a_registry_refused_agent_is_offered_no_synth_tool_and_the_service_is_asked_for_hearing_alone(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    vessel = await make_vessel()
    await vessel.start_lesson()
    service, asked = vessel.runtime.lessons, []
    real = service.offer_note

    def spy(agent_id: str, thread_id: str) -> str | None:
        asked.append((agent_id, thread_id))
        return real(agent_id, thread_id)

    monkeypatch.setattr(service, "offer_note", spy)
    assert SYNTH_TOOL_ID in await vessel.offers(monkeypatch)  # premise: offered, and the service is asked once for each tool
    assert asked == [(vessel.agent_id, vessel.thread_id)] * 2
    asked.clear()
    allowed = vessel.registry.check_permission

    def refuse_synth(agent_id: str, tool_id: str, *args: Any, **kwargs: Any) -> bool:
        return False if tool_id == SYNTH_TOOL_ID else allowed(agent_id, tool_id, *args, **kwargs)

    monkeypatch.setattr(vessel.registry, "check_permission", refuse_synth)

    offered = await vessel.offers(monkeypatch)

    assert SYNTH_TOOL_ID not in offered and _described(offered, HEARING_TOOL_ID).endswith(HEARING_ON_NOTE + LESSON_OPEN_NOTE)
    assert asked == [(vessel.agent_id, vessel.thread_id)]  # never asked for a tool that is not offered
    assert [name for name in offered if LESSON_OPEN_NOTE in _described(offered, name)] == [HEARING_TOOL_ID]


@pytest.mark.parametrize("raises_on", [1, 2, 0], ids=["the_first_ask", "the_second_ask", "every_ask"])
async def test_an_offer_note_that_raises_withdraws_the_tool_it_was_for_with_the_blocks_warning(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, raises_on: int
) -> None:
    vessel = await make_vessel()
    await vessel.start_lesson()
    service, asked = vessel.runtime.lessons, []
    real = service.offer_note

    def flaky(agent_id: str, thread_id: str) -> str | None:
        asked.append(agent_id)
        if raises_on in (0, len(asked)):
            raise RuntimeError("the lesson service cannot say")
        return real(agent_id, thread_id)

    monkeypatch.setattr(service, "offer_note", flaky)
    with caplog.at_level(logging.WARNING, logger=DISPATCH):
        offered = await vessel.offers(monkeypatch)

    assert len(asked) == 2  # each block asks once: the one that raised does not stop the other
    withdrawn = {tool_id for tool_id in LESSON_TOOLS if tool_id not in offered}
    assert len(withdrawn) == (2 if raises_on == 0 else 1)  # the tool it was for is not offered without its disclosure
    warned = [r.getMessage() for r in caplog.records if r.name == DISPATCH and r.levelno == logging.WARNING and r.exc_info]
    assert sorted(warned) == sorted(
        f"AD-1378: failed to register/offer the {tool_id} tool for agent {vessel.agent_id}; continuing without it" for tool_id in withdrawn
    )
    for tool_id in set(LESSON_TOOLS) - withdrawn:  # the other is offered with its note
        assert _described(offered, tool_id).endswith(LESSON_OPEN_NOTE)


# --------------------------------------------------------------------------- #
# _wire_audio_floor (D10)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("music", "hearing", "lessons", "built"),
    [
        (False, False, False, False),
        (False, False, True, False),
        (True, False, False, True),
        (False, True, False, True),
        (True, True, True, True),
    ],
    ids=["both_off", "lessons_alone", "music", "hearing", "all_on"],
)
def test_the_audio_floor_is_wired_when_music_or_hearing_is_on_and_is_none_otherwise(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, music: bool, hearing: bool, lessons: bool, built: bool
) -> None:
    _no_process(monkeypatch)
    config = SystemConfig()
    config.music.enabled, config.hearing.enabled, config.lessons.enabled = music, hearing, lessons
    config.lessons.tts_wait_seconds = 7.5
    runtime = SimpleNamespace(audio_floor="stale")  # a value left by an earlier wiring is replaced, on or off
    before = _threads()
    with caplog.at_level(logging.DEBUG, logger=WIRING):
        wired = finalize_module._wire_audio_floor(runtime=runtime, config=config)

    assert wired is built and _ours_since(before) == set()  # it starts no thread, and no process (the spy would have raised)
    if built:
        assert isinstance(runtime.audio_floor, AudioFloor) and runtime.audio_floor.snapshot()["tts_wait_s"] == 7.5
        [line] = _lines(caplog, logging.INFO)
        assert "audio floor" in line and "7.5" in line
    else:
        assert runtime.audio_floor is None
        assert [r for r in caplog.records if r.name == WIRING] == []  # off says nothing


@pytest.mark.parametrize("config", [SimpleNamespace(), SimpleNamespace(music=SimpleNamespace(enabled=1), hearing=SimpleNamespace(enabled="yes"))], ids=["no_sections", "truthy_not_true"])
def test_the_audio_floor_needs_the_bool_true_of_a_real_section(config: Any) -> None:
    runtime = SimpleNamespace()
    assert finalize_module._wire_audio_floor(runtime=runtime, config=config) is False and runtime.audio_floor is None


# --------------------------------------------------------------------------- #
# _wire_lessons (D8, D18; A48)
# --------------------------------------------------------------------------- #
async def test_with_lessons_off_nothing_is_built_logged_emitted_or_started_whatever_the_runtime_lacks(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, built_stores: list[_Store]
) -> None:
    vessel = await make_vessel(wire_lessons=False)
    runtime, config = vessel.runtime, vessel.runtime.config
    config.lessons.enabled = False
    runtime.data_dir.mkdir()
    runtime.lessons = runtime.lesson_recordings = "stale"  # what an earlier wiring left
    vessel.events.rows.clear()
    _no_process(monkeypatch)
    before = _threads()
    lacking = SimpleNamespace(**{**vars(runtime), "music_host": None, "audio_floor": None})

    with caplog.at_level(logging.DEBUG, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=runtime, config=config) is False
        assert await finalize_module._wire_lessons(runtime=lacking, config=config) is False  # not even a missing part is a warning

    assert (runtime.lessons, runtime.lesson_recordings, lacking.lessons, lacking.lesson_recordings) == (None, None, None, None)
    assert [r for r in caplog.records if r.name == WIRING] == [] and vessel.events.rows == []
    assert list(runtime.data_dir.iterdir()) == [] and built_stores == [] and _ours_since(before) == set()


@pytest.mark.parametrize(
    "part",
    ["music_host", "practice_records", "hearing_control", "audio_floor", "creative_output_writer", "chat_thread_store", "callsign_registry", "data_dir"],
)
@pytest.mark.parametrize("how", ["is_none", "is_absent"])
async def test_a_part_the_runtime_lacks_is_one_warning_naming_it_and_nothing_is_built(
    make_vessel: Any, caplog: pytest.LogCaptureFixture, built_stores: list[_Store], part: str, how: str
) -> None:
    vessel = await make_vessel(wire_lessons=False)
    attributes = {name: value for name, value in vars(vessel.runtime).items() if not (how == "is_absent" and name == part)}
    runtime = SimpleNamespace(**{**attributes, **({part: None} if how == "is_none" else {})})
    before = _threads()

    with caplog.at_level(logging.INFO, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is False

    [warning] = _lines(caplog, logging.WARNING)
    assert part in warning and "lessons stay off" in warning
    assert _lines(caplog, logging.INFO) == []
    assert (runtime.lessons, runtime.lesson_recordings) == (None, None) and built_stores == [] and _ours_since(before) == set()
    assert not (vessel.runtime.data_dir / "lesson-recordings").exists()


async def test_each_part_that_is_missing_is_its_own_warning(make_vessel: Any, caplog: pytest.LogCaptureFixture) -> None:
    vessel = await make_vessel(wire_lessons=False)
    runtime = SimpleNamespace(**{**vars(vessel.runtime), "music_host": None, "audio_floor": None})
    with caplog.at_level(logging.INFO, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is False
    warnings = _lines(caplog, logging.WARNING)
    assert len(warnings) == 2 and len([w for w in warnings if "music_host" in w]) == len([w for w in warnings if "audio_floor" in w]) == 1


async def test_enabled_and_wired_the_service_and_its_store_are_set_and_each_allowlisted_type_is_one_line_with_its_callsign(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    vessel = await make_vessel(wire_lessons=False)
    runtime, config = vessel.runtime, vessel.runtime.config
    config.lessons.crew_allowlist = list(ROLES)
    config.lessons.recordings_dir = "lesson-elsewhere"
    _no_process(monkeypatch)
    before = _threads()

    with caplog.at_level(logging.INFO, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=runtime, config=config) is True

    assert isinstance(runtime.lessons, LessonService) and isinstance(runtime.lesson_recordings, FilesystemRecordingStore)
    assert _ours_since(before) == {f"{IO_THREAD_PREFIX}_0"}  # starts nothing but the store's own thread, which its reconcile used
    lines = _lines(caplog, logging.INFO)
    assert len(lines) == 3 and _lines(caplog, logging.WARNING) == []  # one line per allowlisted type
    for line, (role, callsign) in zip(lines, (("counselor", "Ezri"), ("security_officer", "Worf"), ("no_such_role", "(no crew member)")), strict=True):
        assert line.endswith(f": {role} ({callsign})")
    # The service writes into the store the runtime holds, under the data directory and the configured name, as the registry's callsign.
    lesson_id = await vessel.start_lesson()
    assert [(record["lesson_id"], record["callsign"]) for record in await runtime.lesson_recordings.read_lessons()] == [(lesson_id, "Ezri")]
    assert (runtime.data_dir / "lesson-elsewhere" / lesson_id / "lesson.json").is_file()
    assert not (runtime.data_dir / "lesson-recordings").exists()


async def test_the_boot_reconcile_deadline_is_30_seconds(make_vessel: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    vessel = await make_vessel(wire_lessons=False)
    real, bounds = asyncio.wait_for, []

    async def noting(awaitable: Any, timeout: float | None = None) -> Any:
        if getattr(awaitable, "__qualname__", "") == "LessonService.reconcile":
            bounds.append(timeout)
        return await real(awaitable, timeout)

    monkeypatch.setattr(asyncio, "wait_for", noting)

    assert await finalize_module._wire_lessons(runtime=vessel.runtime, config=vessel.runtime.config) is True

    assert bounds == [30.0]


async def test_enabled_with_no_one_allowlisted_is_still_wired_and_says_so(make_vessel: Any, caplog: pytest.LogCaptureFixture) -> None:
    vessel = await make_vessel(wire_lessons=False)
    vessel.runtime.config.lessons.crew_allowlist = []
    with caplog.at_level(logging.INFO, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=vessel.runtime, config=vessel.runtime.config) is True
    [line] = _lines(caplog, logging.INFO)
    assert "no one is allowlisted" in line and isinstance(vessel.runtime.lessons, LessonService)


async def test_an_open_lesson_a_previous_boot_left_is_closed_as_restart_before_the_service_is_set_with_one_event(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    vessel = await make_vessel()
    runtime, config = vessel.runtime, vessel.runtime.config
    first, root = runtime.lessons, runtime.data_dir / config.lessons.recordings_dir
    lesson_id = await vessel.start_lesson()  # the previous boot's lesson: open in its record when that boot stops
    shutdown_module._close_lessons(runtime)
    assert _record(root, lesson_id)["status"] == "open"  # a clean stop writes nothing (D18): the lesson stays open in its record
    vessel.events.rows.clear()
    _no_process(monkeypatch)  # closing a lesson at boot starts neither worker

    assert await finalize_module._wire_lessons(runtime=runtime, config=config) is True  # the next boot

    assert runtime.lessons is not first and await runtime.lessons.snapshot() is None  # a new service, with no lesson open
    closed = _record(root, lesson_id)
    assert (closed["status"], closed["state"], closed["ended_by"], closed["ended_at"]) == ("closed", "closed", "restart", None)
    [row] = vessel.events.of(EventType.LESSON_CHANGED)  # one event for the one lesson, and nothing else was emitted
    assert (row.data["lesson_id"], row.data["status"], row.data["ended_by"]) == (lesson_id, "closed", "restart") and len(vessel.events.rows) == 1
    assert row.lessons is None  # emitted while the runtime still had no service: nothing could start a lesson meanwhile


async def _earlier_lesson(vessel: LessonVessel) -> None:
    """A lesson of an earlier boot on the phrase, started and ended two hours ago by a service whose clock said so, in the store the
    next wiring will open."""
    runtime = vessel.runtime
    store = FilesystemRecordingStore(Path(runtime.data_dir) / runtime.config.lessons.recordings_dir)
    then = time.time() - 7200
    service = LessonService(
        recordings=store, practice_records=runtime.practice_records, writer=runtime.creative_output_writer, timeline=lambda: TIMELINE,
        emit=runtime.emit_event, floor=runtime.audio_floor, hearing=runtime.hearing_control, threads=partial(in_conversation_thread, runtime),
        callsigns=runtime.callsign_registry, config=runtime.config.lessons, stasis_s_at_boot=0.0, clock=lambda: then,
    )
    try:
        started = await service.start(agent_id=vessel.agent_id, agent_type="counselor", thread_id=vessel.thread_id, phrase_label=LABEL, retention_check=False)
        assert isinstance(started, dict), started
        assert isinstance(await service.end(started["lesson_id"]), dict)
    finally:
        store.close()


@pytest.mark.parametrize(("stasis_s", "stasis_before"), [(0.0, False), (3600.0, True)], ids=["no_stasis", "after_a_stasis"])
async def test_the_stasis_the_vessel_woke_from_reaches_the_start_check(make_vessel: Any, stasis_s: float, stasis_before: bool) -> None:
    vessel = await make_vessel(wire_lessons=False)
    await _earlier_lesson(vessel)
    vessel.runtime._stasis_duration = stasis_s  # noqa: SLF001  (what the runtime holds, and finalize reads, once startup has measured it)
    assert await finalize_module._wire_lessons(runtime=vessel.runtime, config=vessel.runtime.config) is True

    started = await vessel.runtime.lessons.start(
        agent_id=vessel.agent_id, agent_type="counselor", thread_id=vessel.thread_id, phrase_label=LABEL, retention_check=False
    )

    assert isinstance(started, dict) and started["start_check"]["stasis_before"] is stasis_before


async def test_the_service_starts_a_lesson_only_in_a_conversation_the_agent_is_in(make_vessel: Any) -> None:
    vessel = await make_vessel()
    ask = partial(vessel.runtime.lessons.start, agent_id=vessel.agent_id, agent_type="counselor", phrase_label=LABEL)

    refused = await ask(thread_id=vessel.worf_thread)  # Worf's conversation, not hers

    assert isinstance(refused, LessonRefusal) and refused.code == "thread_not_with_agent"
    assert isinstance(await ask(thread_id=vessel.thread_id), dict)  # and hers is accepted


async def test_a_reconcile_that_never_ends_leaves_lessons_off_with_a_warning_and_the_store_closed(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, built_stores: list[_Store]
) -> None:
    vessel = await make_vessel(wire_lessons=False)

    async def never(_self: LessonService) -> None:
        await asyncio.sleep(3600)

    monkeypatch.setattr(LessonService, "reconcile", never)
    monkeypatch.setattr(finalize_module, "LESSON_RECONCILE_S", 0.05)
    with caplog.at_level(logging.INFO, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=vessel.runtime, config=vessel.runtime.config) is False

    [warning] = _lines(caplog, logging.WARNING)
    assert "reconcile" in warning and "0.05" in warning and "lessons stay off" in warning and _lines(caplog, logging.INFO) == []
    assert (vessel.runtime.lessons, vessel.runtime.lesson_recordings) == (None, None)
    [store] = built_stores
    with pytest.raises(RuntimeError):  # the store's executor was shut down
        await store.total_bytes()


async def test_a_store_call_running_at_the_deadline_ends_before_lessons_stay_off(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, built_stores: list[_Store]
) -> None:
    """A recording-store call cannot be cancelled, so one that is running at the deadline runs to its end, and the wiring answers after it."""
    vessel = await make_vessel(wire_lessons=False)
    release, finished = threading.Event(), threading.Event()

    def sweeping(_self: Any) -> Any:
        """The store's sweep, in its own thread: it takes until ``release``, as a slow volume would."""
        release.wait(10)
        finished.set()
        return recordings_module.ReconcileReport()

    monkeypatch.setattr(recordings_module._RecordingRecovery, "reconcile", sweeping)  # noqa: SLF001
    monkeypatch.setattr(finalize_module, "LESSON_RECONCILE_S", 0.05)
    asyncio.get_running_loop().call_later(0.3, release.set)
    try:
        with caplog.at_level(logging.INFO, logger=WIRING):
            wired = await finalize_module._wire_lessons(runtime=vessel.runtime, config=vessel.runtime.config)
        ended = finished.is_set()  # read as the wiring answers, before anything else can release the sweep
    finally:
        release.set()  # a failed assertion must not leave the store's thread waiting

    assert wired is False and ended  # lessons are off, and the call the deadline found running had ended when the wiring answered
    [warning] = _lines(caplog, logging.WARNING)
    assert "deadline" in warning and _lines(caplog, logging.INFO) == []
    assert (vessel.runtime.lessons, vessel.runtime.lesson_recordings) == (None, None)
    [store] = built_stores
    with pytest.raises(RuntimeError):  # the store was closed
        await store.total_bytes()


async def test_a_reconcile_that_raises_leaves_lessons_off_with_a_warning_and_the_store_closed(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, built_stores: list[_Store]
) -> None:
    vessel = await make_vessel(wire_lessons=False)

    async def broken(_self: FilesystemRecordingStore) -> None:
        raise OSError("the recordings volume is gone")

    monkeypatch.setattr(_Store, "reconcile", broken)
    with caplog.at_level(logging.INFO, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=vessel.runtime, config=vessel.runtime.config) is False

    [warning] = _lines(caplog, logging.WARNING)
    assert "reconcile" in warning and "lessons stay off" in warning
    assert [r for r in caplog.records if r.name == WIRING and r.levelno == logging.WARNING][0].exc_info is not None  # the cause is in the log
    assert (vessel.runtime.lessons, vessel.runtime.lesson_recordings) == (None, None)
    [store] = built_stores
    with pytest.raises(RuntimeError):
        await store.total_bytes()


async def test_a_service_that_cannot_be_built_closes_the_store(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, built_stores: list[_Store]
) -> None:
    vessel = await make_vessel(wire_lessons=False)

    def unbuildable(**_kwargs: Any) -> None:
        raise RuntimeError("the service could not be built")

    monkeypatch.setattr(lesson_module, "LessonService", unbuildable)  # ``_wire_lessons`` looks the class up as it runs
    with pytest.raises(RuntimeError, match="could not be built"):  # the error is not swallowed
        await finalize_module._wire_lessons(runtime=vessel.runtime, config=vessel.runtime.config)

    assert (vessel.runtime.lessons, vessel.runtime.lesson_recordings) == (None, None)
    [store] = built_stores
    with pytest.raises(RuntimeError):  # the store's executor was shut down
        await store.total_bytes()


async def test_a_wiring_cancelled_in_its_reconcile_closes_the_store_and_is_cancelled(
    make_vessel: Any, monkeypatch: pytest.MonkeyPatch, built_stores: list[_Store]
) -> None:
    vessel = await make_vessel(wire_lessons=False)
    entered = asyncio.Event()

    async def parked(_self: LessonService) -> None:
        entered.set()
        await asyncio.sleep(3600)

    monkeypatch.setattr(LessonService, "reconcile", parked)
    task = asyncio.create_task(finalize_module._wire_lessons(runtime=vessel.runtime, config=vessel.runtime.config))
    await asyncio.wait_for(entered.wait(), 30)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert (vessel.runtime.lessons, vessel.runtime.lesson_recordings) == (None, None)
    [store] = built_stores
    with pytest.raises(RuntimeError):
        await store.total_bytes()


# --------------------------------------------------------------------------- #
# _wire_music: the records reader of the practice record service (A65)
# --------------------------------------------------------------------------- #
TAKE_PATH = "creative/Ezri/music-take-20261201T120000Z-0123abcd.md"


class _Reader:
    """A records store's read half, which notes each read and answers a take record whose verdict is pending."""

    def __init__(self) -> None:
        self.reads: list[tuple[str, str]] = []

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict[str, Any]:
        self.reads.append((path, reader_id))
        record = {"format": "probos.music.take", "v": 1, "verdict": {"status": "pending", "messages": []}}
        return {"frontmatter": {"classification": "ship"}, "content": f"```json\n{json.dumps(record)}\n```", "path": path}


def _music_runtime(**over: Any) -> SimpleNamespace:
    attributes: dict[str, Any] = {"creative_output_writer": object(), "chat_thread_store": object(), "callsign_registry": Callsigns({"counselor": "Ezri"})}
    return SimpleNamespace(**{**attributes, **over})


async def test_wire_music_gives_the_practice_records_the_runtimes_records_store_to_read_through() -> None:
    reader = _Reader()
    runtime = _music_runtime(records_store=reader)
    assert finalize_module._wire_music(runtime=runtime, config=music_config()) is True
    try:
        assert await runtime.practice_records.verdict_status(TAKE_PATH) == "pending"  # read through the store, which is what answered
        assert reader.reads == [(TAKE_PATH, "captain")]
    finally:
        runtime.music_host.close()


@pytest.mark.parametrize("over", [{}, {"records_store": None}], ids=["no_attribute", "none"])
async def test_wire_music_without_a_records_store_still_wires_and_the_verdict_status_is_none(over: dict[str, Any]) -> None:
    runtime = _music_runtime(**over)
    assert finalize_module._wire_music(runtime=runtime, config=music_config()) is True
    try:
        assert await runtime.practice_records.verdict_status(TAKE_PATH) is None
    finally:
        runtime.music_host.close()


# --------------------------------------------------------------------------- #
# The order of the calls in startup and in shutdown
# --------------------------------------------------------------------------- #
def test_the_floor_and_the_lessons_are_wired_on_the_two_lines_after_hearing() -> None:
    calls = _statement_calls(finalize_module.finalize_startup)
    found = {name: [(body, index) for body, index, called in calls if called == name] for name in ("_wire_hearing", "_wire_audio_floor", "_wire_lessons")}
    assert all(len(places) == 1 for places in found.values())  # premise: the scan sees each call, once
    (body, hearing), (floor_body, floor), (lessons_body, lessons) = (places[0] for places in found.values())
    assert body is floor_body is lessons_body and (floor, lessons) == (hearing + 1, hearing + 2)
    assert isinstance(body[lessons].value, ast.Await) and not isinstance(body[floor].value, ast.Await)  # the service is awaited: it reconciles


def test_the_lessons_are_closed_on_the_line_after_hearing() -> None:
    calls = _statement_calls(shutdown_module.shutdown)
    first = [(body, index) for body, index, name in calls if name == "_close_hearing"]
    second = [(body, index) for body, index, name in calls if name == "_close_lessons"]
    assert len(first) == len(second) == 1  # premise: the scan sees both calls, each once
    assert first[0][0] is second[0][0] and second[0][1] == first[0][1] + 1


# --------------------------------------------------------------------------- #
# _close_lessons (D18)
# --------------------------------------------------------------------------- #
async def test_close_lessons_closes_the_store_once_leaves_what_is_not_one_alone_and_writes_nothing(
    make_vessel: Any, caplog: pytest.LogCaptureFixture
) -> None:
    vessel = await make_vessel()
    runtime = vessel.runtime
    await vessel.start_lesson()  # a lesson is open: shutdown leaves it in its record for the next boot
    store, root = runtime.lesson_recordings, runtime.data_dir / runtime.config.lessons.recordings_dir
    assert await store.total_bytes() == 0  # premise: the store works until it is closed
    before = _tree(root)
    assert before  # premise: there is something under the root to leave alone

    with caplog.at_level(logging.WARNING, logger=shutdown_module.logger.name):
        shutdown_module._close_lessons(runtime)
        shutdown_module._close_lessons(runtime)  # idempotent
        shutdown_module._close_lessons(SimpleNamespace())  # lessons off: nothing to stop
        shutdown_module._close_lessons(SimpleNamespace(lesson_recordings=None))
        shutdown_module._close_lessons(SimpleNamespace(lesson_recordings=object()))  # not a store: left alone

    with pytest.raises(RuntimeError):  # the store's executor was shut down
        await store.total_bytes()
    assert _tree(root) == before  # nothing under the store's root changed
    assert [r for r in caplog.records if "AD-1378" in r.getMessage()] == []
    assert runtime.lesson_recordings is store  # and the runtime's attribute is not cleared: it is the wiring's to set


def test_close_lessons_never_raises_and_says_so_once(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    class _Failing(FilesystemRecordingStore):
        def close(self) -> None:
            raise RuntimeError("the store would not close")

    store = _Failing(tmp_path / "lesson-recordings")
    with caplog.at_level(logging.WARNING, logger=shutdown_module.logger.name):
        shutdown_module._close_lessons(SimpleNamespace(lesson_recordings=store))
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING and "AD-1378" in r.getMessage()]
    assert record.exc_info is not None and "lesson recording store" in record.getMessage()
    assert not (tmp_path / "lesson-recordings").exists()  # closing writes nothing, not even the root
