"""BF-1012 (#1899) M3: the TTS route records what it synthesized for the speaker, and the next-turn note reads it.

What is proven here:

* Kokoro's result carries the speed its worker request carried;
* the route counts each TTS request (one POST: a whole reply, or one sentence when pipelined) that was
  synthesized, and each that degraded, per registry-resolved speaker, and records nothing without one;
* the recording changes no part of the response (status, headers, body), whatever the store does;
* a new emotion, or a reply scored after the record began, starts a new record; a request that began before
  the reply was scored belongs to an earlier reply and is not recorded;
* the next-turn note says "synthesis recorded" only for a matching record (same backend, same emotion,
  first request started after scoring), worded as a match by agent, intent and time;
* the cross-seam: a reply through ``DmReplyPipeline`` steps 7 and 9, speech through ``POST /api/avatars/tts``
  and Kokoro's request, then the agent's next-turn note, with trust and Hebbian weights unmoved.
"""

from __future__ import annotations

import asyncio
import dataclasses
import io
import logging
import time
import wave
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.audio.tts import KokoroBackend, TTSResult
from probos.audio.tts.delivery import plan_speech_delivery, record_tts_synthesis
from probos.audio.tts.kokoro_backend import kokoro_speed
from probos.audio.tts.resident import PiperOutcome
from probos.avatars.divergence_detector import DivergenceResult, compute_divergence
from probos.cognitive.dm.reply_pipeline import DmReplyPipeline
from probos.config import AttachmentsConfig, LipSyncConfig, TTSConfig
from probos.routers import avatars as avatars_router_mod
from probos.routers import chat as chat_router_mod
from probos.routers.deps import get_runtime
from tests.test_bf1012_delivery_check import (
    _AGENT,
    _hebbian_weight_after_one_success,
    _installed_kokoro,
    _Learning,
    _observation_agent,
    _reply_ctx,
    _system_runtime,
)

_TOO_LONG = "x" * 129  # registered below, but over the route's 128-character id limit
_CREW: dict[str, str | None] = {"a": "counselor", "b": None, _TOO_LONG: "counselor"}  # "b" has no role
_NO_AGENT = object()  # a body without an ``agent_id`` key


def _wav() -> bytes:
    """A valid 24 kHz 16-bit mono WAV of 50 ms, from the stdlib; it never appears in a parametrize id."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(24000)
        handle.writeframes(b"\x00\x00" * 1200)
    return buffer.getvalue()


_WAV = _wav()


class _Voice:
    """A stand-in backend with Kokoro's name that reports the speed Kokoro would send, or degrades."""

    name = "kokoro"

    def __init__(self) -> None:
        self.degrade: set[str] = set()

    async def synthesize(
        self, text: str, emotion: str | None = None, voice_override: str | None = None,
        agent_type: str | None = None,
    ) -> TTSResult | None:
        if text in self.degrade:
            return None
        return TTSResult(audio_bytes=_WAV, mime="audio/wav", speed=kokoro_speed(1.0, emotion))


class _WavService:
    """Stands in for the resident synthesis service: it records each request's fields and returns a valid WAV."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def synthesize_outcome(
        self, key: Any, text: str, timeout: float, *, fields: dict[str, Any] | None = None,
    ) -> PiperOutcome:
        self.calls.append(dict(fields or {}))
        return PiperOutcome(_WAV, "ok")


class _BrokenStore(dict):
    """A volatile store whose write fails: the producer has to contain it."""

    def __setitem__(self, key: str, value: Any) -> None:
        raise OSError("store write failed")


def _registry(crew: dict[str, str | None] = _CREW) -> SimpleNamespace:
    """``agent_id`` to a stand-in agent carrying its role (``None``: no role), or ``None`` for an unknown id."""
    return SimpleNamespace(
        get=lambda agent_id: SimpleNamespace(agent_type=crew[agent_id]) if agent_id in crew else None,
    )


def _attachments(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AttachmentsConfig:
    """An attachment root under ``tmp_path``: nothing is written to the vessel's data directory."""
    target = tmp_path / "attachments"
    target.mkdir()
    monkeypatch.setattr("probos.attachments.store._resolve_attachments_dir", lambda configured: target)
    return AttachmentsConfig(attachments_dir=str(target))


def _client_for(runtime: Any) -> AsyncClient:
    app = FastAPI()
    app.include_router(avatars_router_mod.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.fixture(autouse=True)
def _fresh_attachment_store_cache() -> Any:
    chat_router_mod._ATTACHMENT_STORE_CACHE.clear()
    yield
    chat_router_mod._ATTACHMENT_STORE_CACHE.clear()


@pytest.fixture
async def speech(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    """The real route and attachment store over a stand-in Kokoro backend and a registry of three crew."""
    voice = _Voice()
    monkeypatch.setattr("probos.audio.tts.select_backend", lambda name, cfg, service=None: voice)
    runtime = SimpleNamespace(
        config=SimpleNamespace(
            attachments=_attachments(tmp_path, monkeypatch),
            lipsync=LipSyncConfig(),
            tts=TTSConfig(backend="kokoro"),
        ),
        voice_synthesis=None,
        registry=_registry(),
        tts_observations={},
        divergence_results={},
    )
    async with _client_for(runtime) as client:
        yield client, runtime, voice


async def _speak(
    client: AsyncClient, text: str, *, agent: Any = _NO_AGENT, emotion: str | None = None,
) -> Any:
    body: dict[str, Any] = {"text": text, "defer_visemes": True}
    if emotion is not None:
        body["emotion"] = emotion
    if agent is not _NO_AGENT:
        body["agent_id"] = agent
    return await client.post("/api/avatars/tts", json=body)


def _scored(intent: str, planned_at: float) -> DivergenceResult:
    """What the intent check stores for a reply on Kokoro whose rule fired, planned at ``planned_at``."""
    plan = plan_speech_delivery(TTSConfig(enabled=True, backend="kokoro"), intent, planned_at=planned_at)
    assert plan is not None
    return dataclasses.replace(compute_divergence(intent, (f"intent_{intent}",)), delivery=plan)


# ── Kokoro reports what it sent ──────────────────────────────────────────


async def test_kokoro_reports_the_speed_it_sent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _WavService()
    backend = KokoroBackend(_installed_kokoro(tmp_path, monkeypatch), service=service)

    result = await backend.synthesize("Hi.", emotion="reassuring")

    assert result is not None and len(service.calls) == 1, "the probe's premise: the worker was asked once"
    assert result.speed == pytest.approx(0.96)
    assert result.speed == service.calls[0]["speed"]


# ── the route counts what it synthesized, per speaker ────────────────────


async def test_the_route_counts_each_sentence_for_the_speaker(speech: Any) -> None:
    client, runtime, _voice = speech

    for sentence in ("One.", "Two."):
        response = await _speak(client, sentence, agent="a", emotion="playful")
        assert response.status_code == 200
        assert response.json()["backend"] == "kokoro"

    seen = runtime.tts_observations["a"]
    assert (seen.backend, seen.emotion, seen.requests_ok, seen.requests_degraded) == ("kokoro", "playful", 2, 0)
    assert seen.speed == pytest.approx(1.03)
    assert set(runtime.tts_observations) == {"a"}


async def test_degraded_sentences_are_counted_not_hidden(speech: Any) -> None:
    client, runtime, voice = speech
    voice.degrade = {"Two.", "Four.", "Five."}

    backends = [
        (await _speak(client, sentence, agent="a", emotion="playful")).json()["backend"]
        for sentence in ("One.", "Two.", "Three.")
    ]
    seen = runtime.tts_observations["a"]

    assert backends == ["kokoro", "disabled", "kokoro"]
    assert (seen.requests_ok, seen.requests_degraded) == (2, 1)

    # A degraded sentence reports no speed, and does not erase the one the last synthesized sentence reported.
    await _speak(client, "Four.", agent="a", emotion="playful")
    seen = runtime.tts_observations["a"]
    assert (seen.requests_ok, seen.requests_degraded) == (2, 2)
    assert seen.speed == pytest.approx(1.03)

    # A speaker whose every sentence degraded has no speed to report.
    assert (await _speak(client, "Five.", agent="b", emotion="playful")).json()["backend"] == "disabled"
    only_degraded = runtime.tts_observations["b"]
    assert (only_degraded.requests_ok, only_degraded.requests_degraded, only_degraded.speed) == (0, 1, None)


async def test_two_agents_do_not_share_a_record(speech: Any) -> None:
    client, runtime, _voice = speech

    for agent, sentence in (("a", "A1."), ("b", "B1."), ("a", "A2."), ("a", "A3."), ("b", "B2.")):
        await _speak(client, sentence, agent=agent, emotion="playful")

    # "b" has no role: it still has its own record (Section 12a).
    assert {agent: seen.requests_ok for agent, seen in runtime.tts_observations.items()} == {"a": 3, "b": 2}


async def test_a_new_emotion_starts_a_new_record_and_a_request_begun_before_scoring_is_not_recorded(
    speech: Any,
) -> None:
    client, runtime, _voice = speech

    for sentence in ("One.", "Two."):
        await _speak(client, sentence, agent="a", emotion="playful")
    assert runtime.tts_observations["a"].requests_ok == 2, "the probe's premise: one emotion accumulates"

    await _speak(client, "Three.", agent="a", emotion="reassuring")
    changed = runtime.tts_observations["a"]
    assert (changed.emotion, changed.requests_ok) == ("reassuring", 1)
    assert changed.speed == pytest.approx(0.96)

    # The scored reply is the one being spoken (scored before its audio began): the record goes on.
    runtime.divergence_results["a"] = _scored("reassuring", planned_at=1.0)
    await _speak(client, "Four.", agent="a", emotion="reassuring")
    assert runtime.tts_observations["a"].requests_ok == 2

    # A reply scored after this request began is a newer reply: the request belongs to an earlier one.
    before = runtime.tts_observations["a"]
    runtime.divergence_results["a"] = _scored("reassuring", planned_at=time.time() + 3600.0)
    await _speak(client, "Five.", agent="a", emotion="reassuring")
    after = runtime.tts_observations["a"]
    assert (after.requests_ok, after.first_at, after.last_at) == (2, before.first_at, before.last_at)


def test_a_record_keeps_its_start_and_begins_again_only_after_the_scoring_time() -> None:
    runtime = SimpleNamespace(tts_observations={}, divergence_results={"a": _scored("playful", planned_at=100.0)})

    def record(started: float, now: float) -> None:
        record_tts_synthesis(
            runtime, "a", backend="kokoro", emotion="playful", speed=1.03, ok=True, started=started, now=now,
        )

    record(100.0, 100.5)  # begun at the scoring time: this reply's audio
    record(105.0, 105.5)
    seen = runtime.tts_observations["a"]
    assert (seen.first_at, seen.last_at, seen.requests_ok) == (100.0, 105.5, 2)

    runtime.divergence_results["a"] = _scored("playful", planned_at=105.6)  # scored after the record began
    record(106.0, 106.5)
    seen = runtime.tts_observations["a"]
    assert (seen.first_at, seen.last_at, seen.requests_ok) == (106.0, 106.5, 1)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"agent_id": "nobody"},
        {"agent_id": 42},
        {"agent_id": "   "},
        {"agent_id": None},
        {"agent_id": _TOO_LONG},
    ],
    ids=["no-id", "unknown", "not-a-string", "blank", "null", "overlong"],
)
async def test_no_or_unknown_agent_id_records_nothing(speech: Any, body: dict[str, Any]) -> None:
    client, runtime, _voice = speech

    response = await client.post(
        "/api/avatars/tts", json={"text": "One.", "emotion": "playful", "defer_visemes": True, **body},
    )

    assert response.status_code == 200
    assert response.json()["backend"] == "kokoro"
    assert runtime.tts_observations == {}
    # The probe's premise: the same route records for a registry-resolved speaker.
    await _speak(client, "Two.", agent="a", emotion="playful")
    assert set(runtime.tts_observations) == {"a"}


@pytest.mark.parametrize("tts", [TTSConfig(enabled=False, backend="kokoro"), TTSConfig(backend="browser")], ids=["off", "browser"])
async def test_the_disabled_early_return_records_nothing(speech: Any, tts: TTSConfig) -> None:
    client, runtime, _voice = speech
    runtime.config.tts = tts

    response = await _speak(client, "One.", agent="a", emotion="playful")

    assert response.status_code == 200
    assert response.json()["backend"] == "disabled"
    assert runtime.tts_observations == {}


# ── the recording changes no part of the response ────────────────────────


@pytest.mark.parametrize("outcome", ["synthesized", "degraded"])
async def test_a_speaker_changes_no_part_of_the_response(speech: Any, outcome: str) -> None:
    client, runtime, voice = speech
    if outcome == "degraded":
        voice.degrade = {"Hello."}

    bare = await _speak(client, "Hello.", emotion="playful")
    spoken = await _speak(client, "Hello.", agent="a", emotion="playful")

    assert bare.json()["backend"] == ("kokoro" if outcome == "synthesized" else "disabled")
    assert bare.status_code == 200
    if outcome == "synthesized":
        assert bare.json()["duration_ms"] == 50, "the probe's premise: the stand-in's WAV is valid"
    assert set(runtime.tts_observations) == {"a"}, "the probe's premise: only the speaker's request recorded"
    assert (spoken.status_code, spoken.headers, spoken.content) == (bare.status_code, bare.headers, bare.content)


async def test_a_failing_record_never_changes_the_response(speech: Any, caplog: pytest.LogCaptureFixture) -> None:
    client, runtime, _voice = speech
    caplog.set_level(logging.WARNING, logger="probos.audio.tts.delivery")
    bare = await _speak(client, "Hello.", emotion="playful")
    runtime.tts_observations = _BrokenStore()

    spoken = await _speak(client, "Hello.", agent="a", emotion="playful")

    assert any("BF-1012: TTS synthesis record failed for agent=a" in r.getMessage() for r in caplog.records), (
        "the probe's premise: the producer ran and failed"
    )
    assert dict(runtime.tts_observations) == {}
    assert (spoken.status_code, spoken.headers, spoken.content) == (bare.status_code, bare.headers, bare.content)


# ── the note says "synthesized" only for the scored reply ────────────────


async def test_the_note_says_synthesized_only_for_the_scored_reply(speech: Any) -> None:
    client, runtime, voice = speech
    agent = _observation_agent("a", runtime)
    runtime.divergence_results["a"] = _scored("playful", planned_at=1.0)  # scored before any audio began
    for sentence in ("One.", "Two."):
        await _speak(client, sentence, agent="a", emotion="playful")

    matched = agent._build_divergence_note_suffix()

    assert (
        "  Delivery: Kokoro synthesis recorded at speed 1.03 over 2 requests (matched to this reply by agent, "
        "intent and time). The rule's pitch 1.05 was not applied. "
        "Kokoro has no pitch or volume control. 1 of 2 changes delivered.\n"
    ) in matched
    assert "No matching synthesis record" not in matched

    # The audio was spoken for another emotion than the one scored.
    runtime.divergence_results["a"] = _scored("reassuring", planned_at=1.0)
    other_emotion = agent._build_divergence_note_suffix()
    assert "Delivery: planned for Kokoro at speed 0.96." in other_emotion
    assert "No matching synthesis record was found." in other_emotion
    assert "synthesis recorded" not in other_emotion

    # The audio began before this reply was scored: it belongs to an earlier reply.
    runtime.divergence_results["a"] = _scored("playful", planned_at=time.time() + 3600.0)
    earlier_reply = agent._build_divergence_note_suffix()
    assert "Delivery: planned for Kokoro at speed 1.03." in earlier_reply
    assert "No matching synthesis record was found." in earlier_reply
    assert "synthesis recorded" not in earlier_reply

    # The audio came from another backend than the one scored.
    voice.name = "piper"
    runtime.divergence_results["a"] = _scored("playful", planned_at=1.0)
    await _speak(client, "Three.", agent="a", emotion="playful")
    other_backend = agent._build_divergence_note_suffix()
    assert runtime.tts_observations["a"].backend == "piper", "the probe's premise: the record is Piper's"
    assert "Delivery: planned for Kokoro at speed 1.03." in other_backend
    assert "synthesis recorded" not in other_backend


async def test_a_whole_reply_in_one_request_counts_one_request_and_pipelined_sentences_count_each(
    speech: Any,
) -> None:
    client, runtime, _voice = speech
    agent = _observation_agent("a", runtime)
    runtime.divergence_results["a"] = _scored("playful", planned_at=1.0)

    await _speak(client, "One. Two. Three.", agent="a", emotion="playful")  # the default whole-reply path

    whole = runtime.tts_observations["a"]
    note = agent._build_divergence_note_suffix()
    assert whole.requests_ok == 1
    assert "recorded at speed 1.03 over 1 request (matched" in note
    assert "sentence" not in note

    runtime.tts_observations.clear()
    for sentence in ("One.", "Two.", "Three."):  # sentence pipelining: one request per sentence
        await _speak(client, sentence, agent="a", emotion="playful")

    assert runtime.tts_observations["a"].requests_ok == 3
    assert "recorded at speed 1.03 over 3 requests (matched" in agent._build_divergence_note_suffix()


async def test_a_request_that_started_before_the_reply_was_scored_is_not_recorded(speech: Any) -> None:
    _client, runtime, _voice = speech
    agent = _observation_agent("a", runtime)
    runtime.divergence_results["a"] = _scored("playful", planned_at=100.0)

    def record(started: float, now: float) -> None:
        record_tts_synthesis(
            runtime, "a", backend="kokoro", emotion="playful", speed=1.03, ok=True, started=started, now=now,
        )

    record(started=99.0, now=101.0)  # an earlier reply's request: began before scoring, completed after
    earlier = agent._build_divergence_note_suffix()
    assert "a" not in runtime.tts_observations
    assert "No matching synthesis record was found." in earlier
    assert "synthesis recorded" not in earlier

    record(started=102.0, now=103.0)  # this reply's own request
    own = agent._build_divergence_note_suffix()
    assert runtime.tts_observations["a"].first_at == 102.0
    assert "Delivery: Kokoro synthesis recorded at speed 1.03 over 1 request (matched" in own
    assert "No matching synthesis record" not in own


class _ScriptedClock:
    """``time()`` answers its script in order and then repeats the last answer; everything else is the real module."""

    def __init__(self, *script: float) -> None:
        self._script = list(script)
        self.calls = 0

    def time(self) -> float:
        self.calls += 1
        return self._script.pop(0) if len(self._script) > 1 else self._script[0]

    def __getattr__(self, name: str) -> Any:
        return getattr(time, name)


async def test_the_route_records_the_request_start_taken_before_the_backend_call(
    speech: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, runtime, voice = speech
    agent = _observation_agent("a", runtime)
    clock = _ScriptedClock(100.0, 102.0)
    monkeypatch.setattr(avatars_router_mod, "time", clock)
    reads_at_backend_entry: list[int] = []
    real_synthesize = voice.synthesize

    async def synthesize(*args: Any, **kwargs: Any) -> Any:
        reads_at_backend_entry.append(clock.calls)
        return await real_synthesize(*args, **kwargs)

    monkeypatch.setattr(voice, "synthesize", synthesize)
    runtime.divergence_results["a"] = _scored("playful", planned_at=101.0)  # scored between start and completion

    response = await _speak(client, "One.", agent="a", emotion="playful")

    assert response.status_code == 200
    assert clock.calls == 2, "the probe's premise: the route reads the wall clock once at the start, once at the end"
    assert reads_at_backend_entry == [1], "the start is read before the backend call"
    assert "a" not in runtime.tts_observations
    note = agent._build_divergence_note_suffix()
    assert "No matching synthesis record was found." in note
    assert "synthesis recorded" not in note

    # The same request, scored before it began (99.0 < start 100.0), is recorded with the start as its first time.
    clock.calls = 0
    clock._script = [100.0, 102.0]
    runtime.divergence_results["a"] = _scored("playful", planned_at=99.0)
    await _speak(client, "One.", agent="a", emotion="playful")
    observation = runtime.tts_observations["a"]
    assert (observation.first_at, observation.last_at) == (100.0, 102.0)


async def test_a_request_that_completes_after_a_newer_reply_failed_is_not_appended_to_its_record(
    speech: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, runtime, voice = speech
    entered, release = asyncio.Event(), asyncio.Event()
    real_synthesize = voice.synthesize

    async def synthesize(text: str, *args: Any, **kwargs: Any) -> Any:
        if text == "A.":
            entered.set()
            await release.wait()
        return await real_synthesize(text, *args, **kwargs)

    monkeypatch.setattr(voice, "synthesize", synthesize)
    # Reads: A start, B start, B end, A end.
    clock = _ScriptedClock(100.0, 102.0, 103.0, 104.0)
    monkeypatch.setattr(avatars_router_mod, "time", clock)

    task_a = asyncio.create_task(_speak(client, "A.", agent="a", emotion="playful"))
    await entered.wait()
    runtime.divergence_results["a"] = _scored("playful", planned_at=101.0)  # reply 2 is scored while A is in flight
    voice.degrade = {"B."}
    await _speak(client, "B.", agent="a", emotion="playful")
    release.set()
    response_a = await task_a

    assert clock.calls == 4, "the probe's premise: two requests, a start and an end read each"
    assert response_a.status_code == 200 and response_a.json()["backend"] == "kokoro"
    observation = runtime.tts_observations["a"]
    assert (observation.requests_ok, observation.requests_degraded, observation.first_at, observation.last_at) == (
        0, 1, 102.0, 103.0,
    )
    note = _observation_agent("a", runtime)._build_divergence_note_suffix()
    assert "1 of 1 synthesis request failed on the server (matched to this reply by agent, intent and time)." in note
    assert "synthesis recorded" not in note
    assert "No matching synthesis record" not in note


async def test_the_note_reports_the_speed_the_backend_sent_not_the_planned_one(speech: Any) -> None:
    _client, runtime, _voice = speech
    agent = _observation_agent("a", runtime)
    runtime.divergence_results["a"] = _scored("playful", planned_at=1.0)  # the plan: 1.03
    record_tts_synthesis(
        runtime, "a", backend="kokoro", emotion="playful", speed=1.10, ok=True, started=2.0, now=3.0,
    )

    note = agent._build_divergence_note_suffix()

    assert "Delivery: Kokoro synthesis recorded at speed 1.10 over 1 request" in note
    assert "1.03" not in note


async def test_a_reply_whose_every_request_failed_says_so_without_claiming_a_fallback(speech: Any) -> None:
    client, runtime, voice = speech
    agent = _observation_agent("a", runtime)
    runtime.divergence_results["a"] = _scored("playful", planned_at=1.0)
    voice.degrade = {"One."}

    await _speak(client, "One.", agent="a", emotion="playful")
    note = agent._build_divergence_note_suffix()

    assert "Delivery: planned for Kokoro at speed 1.03." in note
    assert "1 of 1 synthesis request failed on the server (matched to this reply by agent, intent and time)." in note
    assert "No matching synthesis record" not in note
    assert "browser" not in note


def test_the_real_runtime_allocates_the_observation_slot_the_route_writes(tmp_path: Path) -> None:
    from probos.config import SystemConfig
    from probos.runtime import ProbOSRuntime

    runtime = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path)

    assert runtime.tts_observations == {}
    record_tts_synthesis(
        runtime, "a", backend="kokoro", emotion="playful", speed=1.03, ok=True, started=1.0, now=2.0,
    )
    assert runtime.tts_observations["a"].requests_ok == 1


def test_the_route_module_binds_the_synthesis_recorder_at_load() -> None:
    # #1910 I: the router binds record_tts_synthesis at import, beside its other audio.tts import.
    from probos.audio.tts import delivery
    assert avatars_router_mod.record_tts_synthesis is delivery.record_tts_synthesis


# ── the cross-seam, through the route ────────────────────────────────────


async def test_cross_seam_extended_through_the_route(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    learning = _Learning()
    service = _WavService()
    tts = TTSConfig(enabled=True, backend="kokoro", kokoro=_installed_kokoro(tmp_path, monkeypatch))
    runtime = _system_runtime(learning, tts)
    runtime.config.attachments = _attachments(tmp_path, monkeypatch)
    runtime.voice_synthesis = service
    runtime.registry = _registry({_AGENT: "counselor"})
    runtime.tts_observations = {}
    agent = _observation_agent(_AGENT, runtime)
    trust_before = learning.trust.get_score(_AGENT)
    ctx = _reply_ctx("Sorry, Captain.\n<intent emotion=apologetic>", runtime, agent)
    pipeline = DmReplyPipeline(ctx)

    await pipeline._run_steps((pipeline.step_7_divergence_check, pipeline.step_9_emotion_resolve))
    async with _client_for(runtime) as client:
        response = await _speak(client, ctx.response_text, agent=_AGENT, emotion=ctx.emotion)

    assert ctx.response_text == "Sorry, Captain."
    assert ctx.emotion == "apologetic"
    assert response.status_code == 200 and response.json()["backend"] == "kokoro"
    assert len(service.calls) == 1, "the probe's premise: Kokoro was asked once, through the route"
    note = agent._build_avatar_self_observation({})
    assert service.calls[0]["speed"] == pytest.approx(1.0)
    assert f"Delivery: Kokoro synthesis recorded at speed {service.calls[0]['speed']:.2f} over 1 request" in note
    assert "Delivery: Kokoro synthesis recorded at speed 1.00 over 1 request (matched to this reply" in note
    assert "0 of 2 changes delivered." in note
    assert "can be delivered" not in note
    assert "No matching synthesis record" not in note
    assert "rule match 1.00" in note
    assert learning.writes == ["hebbian"], "record_outcome was never called, and speech wrote nothing"
    assert learning.trust.get_score(_AGENT) == trust_before
    expected = _hebbian_weight_after_one_success("apologetic")
    assert expected > 0.0
    assert learning.hebbian.get_weight(_AGENT, "avatar:emotion:apologetic", "avatar_intent") == expected
