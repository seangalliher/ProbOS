"""BF-1012 (#1899) M2: the intent check reports what the voice can deliver, and trust and Hebbian never read it.

What is proven here:

* the planner: per intent on Kokoro, on Piper's own table, on the browser path and with no TTS config;
* Property B: for every intent, on every backend and in every scoring state, the keyword arguments of
  every ``record_outcome`` and ``record_interaction`` call ``apply_divergence_check`` makes, and the
  result's score, equal the no-config run's -- delivery is read-only on trust and Hebbian (AD-727 rule 1,
  rule #8);
* an untagged reply, or one with no snapshot, no longer leaves the previous reply's result behind;
* the note strings, the history note and API, and the AD-727 phrasing rule over the new text;
* the cross-seam: a reply through ``DmReplyPipeline`` steps 7 and 9, Kokoro's request, and the agent's
  next-turn note, with trust and Hebbian weights unmoved.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.audio.tts import KokoroBackend, kokoro_backend
from probos.audio.tts.delivery import SpeechDelivery, TtsObservation, describe_delivery, plan_speech_delivery
from probos.audio.tts.kokoro_backend import kokoro_speed
from probos.audio.tts.resident import PiperOutcome
from probos.avatars.divergence_detector import (
    DivergenceHistoryEntry,
    DivergenceResult,
    EmotionalIntent,
    apply_divergence_check,
    compute_divergence,
)
from probos.avatars.telemetry import (
    AgentSignalsSnapshot,
    AvatarTelemetrySnapshot,
    ModulationSnapshot,
    apply_voice_modulation,
)
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.dm.reply_pipeline import DmReplyContext, DmReplyPipeline
from probos.cognitive.dm.reply_value import DmReply
from probos.cognitive.dm_sanity_gate import DmSanityGate
from probos.config import KokoroTTSConfig, SystemConfig, TTSConfig
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import CrewProfile, EmotionProfile
from probos.mesh.routing import HebbianRouter

_REPO = Path(__file__).resolve().parents[1]
FAKE_WORKER = _REPO / "tests" / "fixtures" / "fake_kokoro_worker.py"
_ID = "agent-007"
_AGENT = "a-ezri"

# Literal, so an edit to the manifest's rules or to Kokoro's reach fails here and is a decision.
# intent: (requested, delivered, delivered fraction) on Kokoro at the base speed 1.0.
_KOKORO = {
    "warm": (("rate", "pitch"), ("rate",), 0.5),
    "concerned": (("rate",), ("rate",), 1.0),
    "excited": (("rate", "pitch"), ("rate",), 0.5),
    "apologetic": (("pitch", "volume"), (), 0.0),
    "formal": (("rate",), ("rate",), 1.0),
    "playful": (("rate", "pitch"), ("rate",), 0.5),
    "reassuring": (("rate", "pitch"), ("rate",), 0.5),
    "neutral": ((), (), None),
}
_INTENTS = tuple(_KOKORO)
_BACKENDS = ("kokoro", "piper", "browser", "no-config")
_STATES = ("idle", "high_trust", "low_trust", "blocked", "legacy")

_FORBIDDEN_PHRASING_RE = re.compile(
    r"\byou (?:sound|sounded|came across|seem|seemed|are|were|feel|felt)\b",
    re.IGNORECASE,
)


def _kokoro(speed: float = 1.0) -> TTSConfig:
    return TTSConfig(enabled=True, backend="kokoro", kokoro=KokoroTTSConfig(speed=speed))


def _piper(length_scale: float = 1.0) -> TTSConfig:
    return TTSConfig(enabled=True, backend="piper", length_scale=length_scale)


def _tts_for(backend: str) -> TTSConfig | None:
    return {"kokoro": _kokoro(), "piper": _piper(), "browser": TTSConfig(enabled=True, backend="browser")}.get(backend)


def _plan(tts: TTSConfig, emotion: str) -> SpeechDelivery:
    plan = plan_speech_delivery(tts, emotion, planned_at=1.0)
    assert plan is not None
    return plan


def _observation(plan: SpeechDelivery, ok: int, degraded: int) -> TtsObservation:
    return TtsObservation(
        backend=plan.backend, emotion=plan.emotion, speed=plan.speed,
        requests_ok=ok, requests_degraded=degraded, first_at=2.0, last_at=3.0,
    )


def _scored(intent: str, tts: TTSConfig | None = None) -> DivergenceResult:
    """What the check stores for a reply whose rule fired: the rule match, plus the plan when TTS is configured."""
    result = compute_divergence(intent, (f"intent_{intent}",))
    return dataclasses.replace(result, delivery=_plan(tts, intent)) if tts is not None else result


# ── the planner ──────────────────────────────────────────────────────────


def test_the_expected_table_covers_every_intent_the_detector_knows() -> None:
    assert set(_INTENTS) == {e.value for e in EmotionalIntent}


@pytest.mark.parametrize("intent", _INTENTS)
def test_kokoro_delivery_per_intent(intent: str) -> None:
    requested, delivered, fraction = _KOKORO[intent]

    plan = _plan(_kokoro(), intent)

    assert plan.backend == "kokoro"
    assert plan.requested == requested
    assert plan.delivered == delivered
    assert plan.delivered_fraction == fraction
    assert plan.speed == kokoro_speed(1.0, intent)
    assert plan.clamped is False


def test_piper_delivery_follows_its_own_table() -> None:
    concerned = _plan(_piper(), "concerned")
    assert (concerned.backend, concerned.length_scale, concerned.delivered) == ("piper", 1.05, ("rate",))
    assert concerned.speed == pytest.approx(1 / 1.05)
    assert concerned.delivered_fraction == 1.0

    formal = _plan(_piper(), "formal")
    assert (formal.length_scale, formal.requested, formal.delivered) == (1.0, ("rate",), ())

    warm = _plan(_piper(), "warm")
    assert (warm.requested, warm.delivered, warm.delivered_fraction) == (("rate", "pitch"), (), 0.0)

    excited = _plan(_piper(), "excited")
    assert (excited.length_scale, excited.delivered, excited.delivered_fraction) == (0.92, ("rate",), 0.5)


def test_piper_delivery_reads_the_configured_base_length() -> None:
    plan = _plan(_piper(length_scale=1.2), "warm")

    assert plan.length_scale == 1.2
    assert plan.speed == pytest.approx(1 / 1.2)
    assert plan.delivered == ()


@pytest.mark.parametrize(
    "tts",
    [
        TTSConfig(enabled=True, backend="browser"),
        TTSConfig(enabled=False, backend="kokoro"),
        TTSConfig(enabled=False, backend="piper"),
    ],
    ids=["browser", "kokoro-disabled", "piper-disabled"],
)
def test_browser_or_disabled_tts_is_browser_delivery(tts: TTSConfig) -> None:
    plan = _plan(tts, "warm")

    assert plan.backend == "browser"
    assert plan.delivered_fraction is None
    assert (plan.speed, plan.length_scale, plan.delivered) == (None, None, ())


@pytest.mark.parametrize("tts", [None, SimpleNamespace(), MagicMock()], ids=["none", "namespace", "magicmock"])
def test_no_tts_config_gives_no_delivery(tts: Any) -> None:
    assert plan_speech_delivery(tts, "warm", planned_at=1.0) is None


@pytest.mark.parametrize(
    ("emotion", "base", "speed"), [("excited", 2.0, 2.0), ("concerned", 0.5, 0.5)], ids=["ceiling", "floor"],
)
def test_a_clamped_speed_is_flagged_and_not_counted(emotion: str, base: float, speed: float) -> None:
    plan = _plan(_kokoro(base), emotion)

    assert plan.clamped is True
    assert plan.speed == speed
    assert plan.delivered == ()
    assert "rate" in plan.requested


def test_a_partial_clamp_still_moves_the_rate_and_is_flagged() -> None:
    plan = _plan(_kokoro(1.95), "excited")

    assert (plan.speed, plan.clamped) == (2.0, True)
    assert plan.delivered == ("rate",)
    assert plan.delivered_fraction == 0.5
    text = describe_delivery(plan, _observation(plan, 1, 0), report_missing_synthesis=True)
    assert "at speed 2.00 (clamped to 0.5-2.0) over 1 request" in text
    assert "1 of 2 changes delivered." in text


# ── Property B: delivery is read-only on trust and Hebbian ───────────────


class _RecordingTrust:
    """Records the positional and keyword arguments of every ``record_outcome`` call."""

    def __init__(self) -> None:
        self.calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def record_outcome(self, *args: Any, **kwargs: Any) -> None:
        self.calls.append((args, dict(kwargs)))


class _RecordingHebbian:
    """Records the positional and keyword arguments of every ``record_interaction`` call."""

    def __init__(self) -> None:
        self.calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def record_interaction(self, *args: Any, **kwargs: Any) -> None:
        self.calls.append((args, dict(kwargs)))


def _t_cfg() -> SimpleNamespace:
    return SimpleNamespace(
        divergence_detection=True,
        divergence_negative_threshold=0.3,
        divergence_positive_threshold=0.5,
        divergence_negative_weight=0.4,
        divergence_positive_weight=0.1,
        divergence_history_size=100,
    )


def _snapshot_for(state: str) -> SimpleNamespace:
    """A cached snapshot. ``legacy`` is the fixture that bypasses the intent recompute (it is the only
    state in which the rule match is below 1.0, so it is the one that moves trust)."""
    if state == "legacy":
        legacy_render = SimpleNamespace(fired_rules=("low_trust_pitch",))
        return SimpleNamespace(applied_modulation=legacy_render, current_signals=None)
    signals = {
        "idle": AgentSignalsSnapshot(trust_delta=0.0, load=0.0, working_state="idle", tier3_alert=False),
        "high_trust": AgentSignalsSnapshot(trust_delta=0.5, load=0.0, working_state="idle", tier3_alert=False),
        "low_trust": AgentSignalsSnapshot(trust_delta=-0.5, load=0.0, working_state="idle", tier3_alert=False),
        "blocked": AgentSignalsSnapshot(trust_delta=0.0, load=0.0, working_state="blocked", tier3_alert=False),
    }[state]
    baseline = apply_voice_modulation(SimpleNamespace(pitch=1.0, rate=1.0, volume=1.0), signals)
    return SimpleNamespace(applied_modulation=baseline, current_signals=signals)


_Check = tuple[_RecordingTrust, _RecordingHebbian, DivergenceResult, str]


def _run_check(intent: str, backend: str, state: str) -> _Check:
    trust, hebbian = _RecordingTrust(), _RecordingHebbian()
    runtime = SimpleNamespace(
        trust_network=trust, hebbian_router=hebbian, divergence_results={}, divergence_history={},
    )
    if backend != "no-config":
        runtime.config = SimpleNamespace(tts=_tts_for(backend))
    agent = SimpleNamespace(id=_ID, _last_self_avatar_snap=_snapshot_for(state))

    text = apply_divergence_check(runtime, _ID, agent, f"Reply.\n<intent emotion={intent}>", _t_cfg())

    return trust, hebbian, runtime.divergence_results[_ID], text


def _score(result: DivergenceResult) -> tuple[Any, ...]:
    return (
        result.intent_emotion, result.applied_fired_rules, result.match_score,
        result.signed_divergence, result.magnitude, result.corrected,
    )


_CASES = [(b, i, s) for b in _BACKENDS for i in _INTENTS for s in _STATES]


@pytest.mark.parametrize(
    ("backend", "intent", "state"), _CASES, ids=[f"{b}-{i}-{s}" for b, i, s in _CASES],
)
def test_trust_and_hebbian_inputs_are_identical_on_every_backend(backend: str, intent: str, state: str) -> None:
    base_trust, base_hebbian, base, base_text = _run_check(intent, "no-config", state)

    trust, hebbian, result, text = _run_check(intent, backend, state)

    # The probe's own premise: the baseline has no plan, the variant has the backend's, and the
    # baseline wrote Hebbian once and, in the legacy state, moved trust.
    assert base.delivery is None
    if backend == "no-config":
        assert result.delivery is None
    else:
        assert result.delivery is not None
        assert result.delivery.backend == backend
        assert result.delivery.emotion == intent
    assert len(base_hebbian.calls) == 1
    if state == "legacy":
        assert len(base_trust.calls) >= 1, "the legacy fixture must exercise a case where trust moves"

    assert trust.calls == base_trust.calls
    assert hebbian.calls == base_hebbian.calls
    assert _score(result) == _score(base)
    assert text == base_text
    assert dataclasses.replace(result, delivery=None) == base
    if result.delivery is not None:
        shifted = dataclasses.replace(result.delivery, planned_at=result.delivery.planned_at + 1.0)
        assert shifted == result.delivery, "planned_at is a timestamp, not part of what the plan says"


def test_a_custom_emotion_plans_its_v1_parents_rule_and_moves_nothing_more() -> None:
    crew = CrewProfile(agent_id=_ID, custom_emotions={"professional_concern": EmotionProfile(inherits="concerned")})

    class _Store:
        def get(self, agent_id: str) -> CrewProfile:
            return crew

    def run(backend: str) -> tuple[_RecordingTrust, _RecordingHebbian, DivergenceResult]:
        trust, hebbian = _RecordingTrust(), _RecordingHebbian()
        runtime = SimpleNamespace(
            trust_network=trust, hebbian_router=hebbian, divergence_results={}, divergence_history={},
            profile_store=_Store(),
        )
        if backend != "no-config":
            runtime.config = SimpleNamespace(tts=_tts_for(backend))
        agent = SimpleNamespace(id=_ID, _last_self_avatar_snap=_snapshot_for("legacy"))
        apply_divergence_check(runtime, _ID, agent, "Reply.\n<intent emotion=professional_concern>", _t_cfg())
        return trust, hebbian, runtime.divergence_results[_ID]

    base_trust, base_hebbian, base = run("no-config")
    trust, hebbian, result = run("kokoro")

    assert result.intent_emotion == "professional_concern"
    assert result.delivery is not None
    assert result.delivery.emotion == "concerned"
    assert result.delivery.speed == kokoro_speed(1.0, "concerned")
    assert (trust.calls, hebbian.calls) == (base_trust.calls, base_hebbian.calls)
    assert len(base_trust.calls) >= 1
    assert _score(result) == _score(base)


class _ConfigWhoseTtsRaises:
    @property
    def tts(self) -> TTSConfig:
        raise RuntimeError("tts config unavailable")


@pytest.mark.parametrize("cause", ["planner-raises", "config-raises", "zero-length-scale"])
def test_a_planning_failure_costs_the_delivery_line_and_nothing_else(
    cause: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    base_trust, base_hebbian, base, base_text = _run_check("warm", "no-config", "legacy")
    planner_calls: list[str] = []

    def failing_planner(*args: Any, **kwargs: Any) -> SpeechDelivery:
        planner_calls.append("called")
        raise RuntimeError("planner defect")

    trust, hebbian = _RecordingTrust(), _RecordingHebbian()
    runtime = SimpleNamespace(
        trust_network=trust, hebbian_router=hebbian, divergence_results={}, divergence_history={},
        config=SimpleNamespace(tts=_kokoro()),
    )
    if cause == "planner-raises":
        monkeypatch.setattr("probos.audio.tts.delivery.plan_speech_delivery", failing_planner)
    elif cause == "config-raises":
        runtime.config = _ConfigWhoseTtsRaises()
    else:
        runtime.config = SimpleNamespace(tts=_piper(length_scale=0.0))
        with pytest.raises(ZeroDivisionError):  # the probe's premise: the real planner fails on this config
            plan_speech_delivery(runtime.config.tts, "warm", planned_at=1.0)
    agent = SimpleNamespace(id=_ID, _last_self_avatar_snap=_snapshot_for("legacy"))

    with caplog.at_level(logging.WARNING, logger="probos.avatars.divergence_detector"):
        text = apply_divergence_check(runtime, _ID, agent, "Reply.\n<intent emotion=warm>", _t_cfg())

    if cause == "planner-raises":
        assert planner_calls == ["called"], "the failure must come from the planner the check really calls"
    assert "delivery planning failed" in caplog.text
    result = runtime.divergence_results[_ID]
    assert result.delivery is None
    assert text == base_text
    assert (trust.calls, hebbian.calls) == (base_trust.calls, base_hebbian.calls)
    assert len(base_trust.calls) >= 1
    assert _score(result) == _score(base)


# ── an untagged reply no longer inherits the previous reply's result ─────


class _Learning:
    """A real trust network and Hebbian router whose writes are also recorded."""

    def __init__(self) -> None:
        self.writes: list[str] = []
        self.trust = TrustNetwork()
        self.hebbian = HebbianRouter()
        self._record_outcome = self.trust.record_outcome
        self._record_interaction = self.hebbian.record_interaction
        self.trust.record_outcome = self._outcome  # type: ignore[method-assign]
        self.hebbian.record_interaction = self._interaction  # type: ignore[method-assign]

    def _outcome(self, *args: Any, **kwargs: Any) -> Any:
        self.writes.append("trust")
        return self._record_outcome(*args, **kwargs)

    def _interaction(self, *args: Any, **kwargs: Any) -> Any:
        self.writes.append("hebbian")
        return self._record_interaction(*args, **kwargs)


def _reply_ctx(text: str, runtime: Any, agent: Any) -> DmReplyContext:
    return DmReplyContext(
        runtime=runtime, agent=agent,
        agent_id=_AGENT, callsign="Ezri", req_message="Hello.", reply=DmReply(body=text),
        has_image_attachment=False, per_attachment=[], sanity_gate=DmSanityGate(),
        params={"text": "Hello."}, message_text="Hello.", sampling_state=None,
        avatar_event_bus=None, chat_thread_id="t-1",
    )


def _observation_agent(agent_id: str, runtime: Any, *, modulation: bool = True) -> Any:
    """A ``CognitiveAgent`` stub carrying a real snapshot, so the next-turn note renders as in production."""
    signals = AgentSignalsSnapshot(trust_delta=0.0, load=0.0, working_state="idle", tier3_alert=False)
    mod = ModulationSnapshot(pitch_factor=1.0, rate_factor=1.0, volume_factor=1.0, fired_rules=())
    snap = AvatarTelemetrySnapshot(
        agent_id=agent_id,
        expression_resting="neutral",
        current_signals=signals,
        mouth_active=False,
        applied_modulation=mod if modulation else None,
        dsl_summary=None,
        last_observed_at=0.0,
        degraded_reasons=(),
        sampling_rate_ms=2000,
        sampling_tier="normal",
    )
    agent = object.__new__(CognitiveAgent)
    agent._runtime = runtime
    agent.id = agent_id
    agent._last_self_avatar_snap = snap
    return agent


def _system_runtime(learning: _Learning, tts: TTSConfig | None = None) -> SimpleNamespace:
    cfg = SystemConfig()
    cfg.avatar_telemetry.divergence_detection = True
    cfg.avatar_telemetry.inject_into_agent_context = True
    if tts is not None:
        cfg.tts = tts
    return SimpleNamespace(
        config=cfg, trust_network=learning.trust, hebbian_router=learning.hebbian,
        divergence_results={}, divergence_history={}, divergence_corrections={}, profile_store=None,
    )


async def test_an_untagged_reply_clears_the_previous_result() -> None:
    learning = _Learning()
    runtime = _system_runtime(learning, _kokoro())
    agent = _observation_agent(_AGENT, runtime)
    earlier = _scored("warm", _kokoro())
    runtime.divergence_results[_AGENT] = earlier
    stale_note = agent._build_avatar_self_observation({})
    assert "intended as `warm`" in stale_note, "the probe's premise: the stale result would be shown"
    ctx = _reply_ctx("Hello.", runtime, agent)
    pipeline = DmReplyPipeline(ctx)

    await pipeline._run_steps((pipeline.step_7_divergence_check, pipeline.step_9_emotion_resolve))

    assert ctx.response_text == "Hello."
    assert _AGENT not in runtime.divergence_results
    assert ctx.emotion is None
    assert "intent-vs-presentation" not in agent._build_avatar_self_observation({})
    assert learning.writes == []
    assert runtime.divergence_history == {}


@pytest.mark.parametrize(
    "snap",
    [None, SimpleNamespace(applied_modulation=None, current_signals=None)],
    ids=["no-snapshot", "no-modulation"],
)
def test_a_reply_without_a_snapshot_clears_the_previous_result(snap: Any) -> None:
    learning = _Learning()
    runtime = _system_runtime(learning, _kokoro())
    earlier = compute_divergence("warm", ("intent_warm",))
    other = compute_divergence("concerned", ("intent_concerned",))
    runtime.divergence_results.update({_ID: earlier, "agent-other": other})
    agent = SimpleNamespace(id=_ID, _last_self_avatar_snap=snap)

    text = apply_divergence_check(
        runtime, _ID, agent, "Reply.\n<intent emotion=warm>", runtime.config.avatar_telemetry,
    )

    assert text == "Reply."
    assert _ID not in runtime.divergence_results
    assert runtime.divergence_results["agent-other"] is other
    assert learning.writes == []
    assert runtime.divergence_history == {}


@pytest.mark.parametrize("slot", ["missing", "empty"])
def test_clearing_tolerates_a_runtime_without_the_slot_or_the_entry(slot: str) -> None:
    runtime = SimpleNamespace()
    if slot == "empty":
        runtime.divergence_results = {}
    agent = SimpleNamespace(id=_ID, _last_self_avatar_snap=None)

    text = apply_divergence_check(runtime, _ID, agent, "Reply.\n<intent emotion=warm>", _t_cfg())

    assert text == "Reply."
    if slot == "empty":
        assert runtime.divergence_results == {}


# ── the note, the history note and the history API ───────────────────────

# #1910 E: the player applies the volume; this pins the sentence that says so.
_APOLOGETIC_PLANNED = (
    "Delivery: planned for Kokoro at speed 1.00. The rule's pitch 0.96 and volume 0.94 cannot be applied. "
    "Kokoro has no pitch or volume control. "
    "The HXI player sets the rule's volume 0.94 on the audio it plays; the server does not observe it. "
    "0 of 2 changes can be delivered on this voice."
)


@pytest.mark.parametrize(
    ("tts", "emotion", "report_missing", "expected"),
    [
        pytest.param(
            _kokoro(), "apologetic", True,
            _APOLOGETIC_PLANNED + " No matching synthesis record was found.",
            id="kokoro-apologetic-next-turn",
        ),
        pytest.param(
            _kokoro(), "reassuring", True,
            "Delivery: planned for Kokoro at speed 0.96. The rule's pitch 0.98 cannot be applied. "
            "Kokoro has no pitch or volume control. 1 of 2 changes can be delivered on this voice. "
            "No matching synthesis record was found.",
            id="kokoro-reassuring-next-turn",
        ),
        pytest.param(
            _kokoro(), "neutral", False,
            "Delivery: planned for Kokoro at speed 1.00. The rule for `neutral` asks for no change.",
            id="kokoro-neutral-history",
        ),
        pytest.param(
            _kokoro(2.0), "excited", False,
            "Delivery: planned for Kokoro at speed 2.00 (clamped to 0.5-2.0). The rule's rate 1.05 and pitch 1.06 "
            "cannot be applied. Kokoro has no pitch or volume control. 0 of 2 changes can be delivered on this voice.",
            id="kokoro-excited-clamped-history",
        ),
        pytest.param(
            _piper(), "concerned", False,
            "Delivery: planned for Piper at length scale 1.05 (speed 0.95). "
            "1 of 1 change can be delivered on this voice.",
            id="piper-concerned-history",
        ),
        pytest.param(
            _piper(), "warm", False,
            "Delivery: planned for Piper at length scale 1.00 (speed 1.00). The rule's rate 0.98 and pitch 1.04 "
            "cannot be applied. Piper has no pitch or volume control. 0 of 2 changes can be delivered on this voice.",
            id="piper-warm-history",
        ),
        pytest.param(
            _piper(), "apologetic", False,
            "Delivery: planned for Piper at length scale 1.00 (speed 1.00). The rule's pitch 0.96 and volume 0.94 "
            "cannot be applied. Piper has no pitch or volume control. The HXI player sets the rule's volume 0.94 "
            "on the audio it plays; the server does not observe it. 0 of 2 changes can be delivered on this voice.",
            id="piper-apologetic-history",
        ),
        pytest.param(
            TTSConfig(enabled=True, backend="browser"), "warm", True,
            "Delivery: the browser voice is configured for this reply; the server does not observe what the browser applies.",
            id="browser-next-turn",
        ),
        pytest.param(
            TTSConfig(enabled=True, backend="browser"), "warm", False,
            "Delivery: the browser voice is configured for this reply; the server does not observe what the browser applies.",
            id="browser-history",
        ),
    ],
)
def test_note_strings(tts: TTSConfig, emotion: str, report_missing: bool, expected: str) -> None:
    plan = _plan(tts, emotion)

    assert describe_delivery(plan, None, report_missing_synthesis=report_missing) == expected


def _recorded(plan: SpeechDelivery, ok: int, degraded: int, speed: float | None) -> TtsObservation:
    return dataclasses.replace(_observation(plan, ok, degraded), speed=speed)


@pytest.mark.parametrize(
    ("ok", "degraded", "expected"),
    [
        pytest.param(
            1, 0,
            "Delivery: Kokoro synthesis recorded at speed 1.03 over 1 request (matched to this reply by agent, "
            "intent and time). The rule's pitch 1.05 was not applied. Kokoro has no pitch or volume control. "
            "1 of 2 changes delivered.",
            id="one-request",
        ),
        pytest.param(
            3, 0,
            "Delivery: Kokoro synthesis recorded at speed 1.03 over 3 requests (matched to this reply by agent, "
            "intent and time). The rule's pitch 1.05 was not applied. Kokoro has no pitch or volume control. "
            "1 of 2 changes delivered.",
            id="three-requests",
        ),
        pytest.param(
            2, 1,
            "Delivery: Kokoro synthesis recorded at speed 1.03 over 2 requests (matched to this reply by agent, "
            "intent and time). The rule's pitch 1.05 was not applied. Kokoro has no pitch or volume control. "
            "1 of 2 changes delivered. 1 of 3 synthesis requests failed on the server.",
            id="some-failed",
        ),
        pytest.param(
            0, 1,
            "Delivery: planned for Kokoro at speed 1.03. The rule's pitch 1.05 cannot be applied. "
            "Kokoro has no pitch or volume control. 1 of 2 changes can be delivered on this voice. "
            "1 of 1 synthesis request failed on the server (matched to this reply by agent, intent and time).",
            id="one-request-failed",
        ),
        pytest.param(
            0, 3,
            "Delivery: planned for Kokoro at speed 1.03. The rule's pitch 1.05 cannot be applied. "
            "Kokoro has no pitch or volume control. 1 of 2 changes can be delivered on this voice. "
            "3 of 3 synthesis requests failed on the server (matched to this reply by agent, intent and time).",
            id="every-request-failed",
        ),
    ],
)
def test_next_turn_note_counts_requests_and_reports_failures(ok: int, degraded: int, expected: str) -> None:
    plan = _plan(_kokoro(), "playful")

    text = describe_delivery(plan, _recorded(plan, ok, degraded, 1.03), report_missing_synthesis=True)

    assert text == expected
    assert "sentence" not in text
    assert "fell back" not in text
    assert "No matching synthesis record" not in text


def test_next_turn_note_reports_the_speed_the_backend_sent_and_falls_back_to_the_plan() -> None:
    plan = _plan(_kokoro(), "playful")
    assert plan.speed == pytest.approx(1.03)

    sent = describe_delivery(plan, _recorded(plan, 1, 0, 1.10), report_missing_synthesis=True)
    unreported = describe_delivery(plan, _recorded(plan, 1, 0, None), report_missing_synthesis=True)

    assert "recorded at speed 1.10 over 1 request" in sent
    assert "1.03" not in sent
    assert "recorded at speed 1.03 over 1 request" in unreported


def test_a_piper_synthesis_is_worded_with_its_length_scale() -> None:
    plan = _plan(_piper(), "concerned")

    text = describe_delivery(plan, _recorded(plan, 2, 0, None), report_missing_synthesis=True)

    assert text.startswith(
        "Delivery: Piper synthesis recorded at length scale 1.05 (speed 0.95) over 2 requests "
        "(matched to this reply by agent, intent and time)."
    )
    assert text.endswith("1 of 1 change delivered.")


def test_history_note_carries_the_planned_delivery() -> None:
    result = _scored("apologetic", _kokoro())

    note = DivergenceHistoryEntry(timestamp=1.0, result=result).to_note()

    assert note.startswith(
        "Reply intended as `apologetic`: the rule check named `intent_apologetic` "
        "(rule match 1.00, signed divergence "
    )
    assert note.endswith("0 of 2 changes can be delivered on this voice.")
    assert "No matching synthesis record" not in note
    assert "came out as" not in note


def test_history_note_without_a_delivery_is_the_rule_check_alone() -> None:
    result = compute_divergence("warm", ("low_trust_pitch",))

    note = DivergenceHistoryEntry(timestamp=1.0, result=result).to_note()

    assert note == (
        "Reply intended as `warm`: the rule check named `low_trust_pitch` "
        "(rule match 0.00, signed divergence -1.00)."
    )


def test_history_api_returns_the_delivery() -> None:
    result = _scored("apologetic", _kokoro())
    entry = DivergenceHistoryEntry(timestamp=1.0, result=result)

    payload = entry.to_dict()

    delivery = payload["result"]["delivery"]
    assert delivery["delivered_fraction"] == 0.0
    assert (delivery["backend"], delivery["requested"], delivery["delivered"]) == (
        "kokoro", ["pitch", "volume"], [],
    )
    assert delivery["rule"] == {"rate": 1.0, "pitch": 0.96, "volume": 0.94}
    assert _APOLOGETIC_PLANNED in payload["note"]
    assert json.loads(json.dumps(payload)) == payload
    assert compute_divergence("warm", ("intent_warm",)).to_dict()["delivery"] is None


@pytest.mark.parametrize("state", ["planned", "synthesized", "degraded", "all-degraded"])
@pytest.mark.parametrize("backend", ["kokoro", "piper", "browser"])
def test_delivery_lines_pass_the_ad727_phrasing_rule(backend: str, state: str) -> None:
    marker = {
        ("kokoro", "planned"): "planned for Kokoro",
        ("piper", "planned"): "planned for Piper",
        ("kokoro", "synthesized"): "Kokoro synthesis recorded",
        ("piper", "synthesized"): "Piper synthesis recorded",
        ("kokoro", "degraded"): "2 of 3 synthesis requests failed on the server",
        ("piper", "degraded"): "2 of 3 synthesis requests failed on the server",
        ("kokoro", "all-degraded"): "3 of 3 synthesis requests failed on the server",
        ("piper", "all-degraded"): "3 of 3 synthesis requests failed on the server",
    }.get((backend, state), "the browser voice is configured for this reply")
    counts = {"planned": None, "synthesized": (3, 0), "degraded": (1, 2), "all-degraded": (0, 3)}[state]

    for intent in _INTENTS:
        plan = _plan(_tts_for(backend), intent)
        observation = _observation(plan, *counts) if counts is not None else None
        for report_missing in (True, False):
            text = describe_delivery(plan, observation, report_missing_synthesis=report_missing)
            assert text.startswith("Delivery: "), text
            assert marker in text, (intent, text)
            assert _FORBIDDEN_PHRASING_RE.search(text) is None, (
                f"OUTPUT-subject rule violated for {backend}/{state}/{intent}: {text!r}"
            )


def _note_runtime(inject: bool = True) -> SimpleNamespace:
    telemetry = SimpleNamespace(inject_into_agent_context=inject, divergence_detection=True)
    return SimpleNamespace(config=SimpleNamespace(avatar_telemetry=telemetry), divergence_results={})


@pytest.mark.parametrize("modulation", [True, False], ids=["modulation", "no-modulation"])
def test_the_snapshot_line_is_labelled_the_voice_baseline(modulation: bool) -> None:
    runtime = _note_runtime()
    agent = _observation_agent(_ID, runtime, modulation=modulation)

    text = agent._build_avatar_self_observation({})

    assert "applied_modulation:" not in text
    if modulation:
        assert "voice baseline (profile and operational rules, before any reply intent): rate=1.00, pitch=1.00" in text
    else:
        assert "voice baseline: unavailable" in text


# ── the cross-seam ───────────────────────────────────────────────────────


class _RecordingService:
    """Stands in for the resident synthesis service: it records the request the backend sends."""

    def __init__(self) -> None:
        self.calls: list[tuple[Any, str, float, dict[str, Any]]] = []

    async def synthesize_outcome(
        self, key: Any, text: str, timeout: float, *, fields: dict[str, Any] | None = None,
    ) -> PiperOutcome:
        self.calls.append((key, text, timeout, dict(fields or {})))
        return PiperOutcome(b"RIFF", "ok")


def _installed_kokoro(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> KokoroTTSConfig:
    model = tmp_path / "model.onnx"
    model.write_bytes(b"\x00")
    voices = tmp_path / "voices.bin"
    voices.write_bytes(b"\x00")
    monkeypatch.setattr(kokoro_backend, "WORKER_SCRIPT", str(FAKE_WORKER))
    return KokoroTTSConfig(python_path=sys.executable, model_path=str(model), voices_path=str(voices))


def _hebbian_weight_after_one_success(intent: str) -> float:
    fresh = HebbianRouter()
    fresh.record_interaction(source=_AGENT, target=f"avatar:emotion:{intent}", success=True, rel_type="avatar_intent")
    return fresh.get_weight(_AGENT, f"avatar:emotion:{intent}", "avatar_intent")


async def _reply_through_the_voice(
    intent: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> tuple[_Learning, Any, _RecordingService, str, float]:
    learning = _Learning()
    tts = TTSConfig(enabled=True, backend="kokoro", kokoro=_installed_kokoro(tmp_path, monkeypatch))
    runtime = _system_runtime(learning, tts)
    agent = _observation_agent(_AGENT, runtime)
    trust_before = learning.trust.get_score(_AGENT)
    ctx = _reply_ctx(f"Sorry, Captain.\n<intent emotion={intent}>", runtime, agent)
    pipeline = DmReplyPipeline(ctx)

    await pipeline._run_steps((pipeline.step_7_divergence_check, pipeline.step_9_emotion_resolve))
    service = _RecordingService()
    spoken = await KokoroBackend(runtime.config.tts.kokoro, service=service).synthesize(
        ctx.response_text, emotion=ctx.emotion,
    )
    assert spoken is not None and len(service.calls) == 1, "the probe's premise: Kokoro was asked once"

    return learning, ctx, service, agent._build_avatar_self_observation({}), trust_before


async def test_cross_seam_apologetic_on_kokoro_reaches_the_note_and_moves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    learning, ctx, service, note, trust_before = await _reply_through_the_voice("apologetic", tmp_path, monkeypatch)
    fields = service.calls[0][3]

    assert ctx.response_text == "Sorry, Captain."
    assert ctx.emotion == "apologetic"
    assert f"speed {fields['speed']:.2f}" in note
    assert "0 of 2 changes" in note
    assert "rule match 1.00" in note
    assert _APOLOGETIC_PLANNED in note
    assert learning.writes == ["hebbian"], "record_outcome was never called"
    assert learning.trust.get_score(_AGENT) == trust_before
    expected = _hebbian_weight_after_one_success("apologetic")
    assert expected > 0.0
    assert learning.hebbian.get_weight(_AGENT, "avatar:emotion:apologetic", "avatar_intent") == expected


async def test_cross_seam_reassuring_on_kokoro_reaches_the_note_at_its_own_speed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    learning, ctx, service, note, trust_before = await _reply_through_the_voice("reassuring", tmp_path, monkeypatch)
    fields = service.calls[0][3]

    assert ctx.emotion == "reassuring"
    assert fields["speed"] == pytest.approx(0.96)
    assert f"speed {fields['speed']:.2f}" in note
    assert "Delivery: planned for Kokoro at speed 0.96." in note
    assert "1 of 2 changes" in note
    assert "rule match 1.00" in note
    assert learning.writes == ["hebbian"]
    assert learning.trust.get_score(_AGENT) == trust_before
    assert learning.hebbian.get_weight(_AGENT, "avatar:emotion:reassuring", "avatar_intent") == (
        _hebbian_weight_after_one_success("reassuring")
    )
