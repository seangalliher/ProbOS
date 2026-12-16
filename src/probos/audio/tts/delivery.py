"""BF-1012 (#1899): what the configured server voice can deliver of a reply's intent rule, and what it did.

The intent check (AD-722a) scores the rule *names* for trust and Hebbian weights; that score is
unchanged. This module reports the *delivery* beside it: which of the rule's changes (rate, pitch,
volume) the voice can express, the speed it uses, and what the TTS route then synthesized.

AD-727 rule 1 and rule #8: delivery is a fact about the instrument, never about the agent. It is
READ-ONLY with respect to trust and Hebbian weights: ``apply_divergence_check`` attaches it after
scoring, and neither its trust nor its Hebbian block reads it. Pure functions except
``record_tts_synthesis`` (M3), which writes only the runtime's volatile ``tts_observations``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from probos.audio.tts.kokoro_backend import SPEED_MAX, SPEED_MIN, kokoro_speed
from probos.audio.tts.prosody import resolve_prosody_overrides
from probos.avatars.telemetry import intent_rule_factors
from probos.config import TTSConfig

logger = logging.getLogger(__name__)

#: The rule dimensions, in note order.
DIMENSIONS: tuple[str, ...] = ("rate", "pitch", "volume")
_DISPLAY = {"kokoro": "Kokoro", "piper": "Piper"}


@dataclass(frozen=True)
class SpeechDelivery:
    """What the configured server voice can deliver of one reply's intent rule (planned at score time).

    ``speed``: Kokoro, the speed ``kokoro_speed`` gives (what the backend sends, by construction);
    Piper, ``1 / length_scale``; browser, ``None``. ``requested``: the rule's dimensions whose factor
    is not 1.0. ``delivered``: those the voice changes for this emotion. ``planned_at`` is
    ``time.time()`` at scoring and is excluded from equality.
    """

    backend: str  # "kokoro" | "piper" | "browser"
    emotion: str
    speed: float | None
    length_scale: float | None
    rule_rate: float | None
    rule_pitch: float | None
    rule_volume: float | None
    requested: tuple[str, ...]
    delivered: tuple[str, ...]
    clamped: bool
    planned_at: float = field(compare=False)

    @property
    def delivered_fraction(self) -> float | None:
        """``None`` on the browser path or when the rule asks for no change."""
        if self.backend == "browser" or not self.requested:
            return None
        return len(self.delivered) / len(self.requested)

    def rule_value(self, dimension: str) -> float | None:
        return {"rate": self.rule_rate, "pitch": self.rule_pitch, "volume": self.rule_volume}[dimension]

    def to_dict(self) -> dict[str, object]:
        return {
            "backend": self.backend,
            "emotion": self.emotion,
            "speed": self.speed,
            "length_scale": self.length_scale,
            "rule": {"rate": self.rule_rate, "pitch": self.rule_pitch, "volume": self.rule_volume},
            "requested": list(self.requested),
            "delivered": list(self.delivered),
            "delivered_fraction": self.delivered_fraction,
            "clamped": self.clamped,
            "planned_at": self.planned_at,
        }


@dataclass(frozen=True)
class TtsObservation:
    """BF-1012 M3: what the TTS route synthesized for one agent since its current reply was scored.

    One per agent, volatile (``runtime.tts_observations``). A request is one TTS POST: the default
    whole-reply path sends one per reply, a pipelined reply one per sentence. ``speed`` is the last speed
    a backend reported (``TTSResult.speed``); ``None`` when none did (Piper reports none; every request
    degraded). ``first_at`` is the wall-clock start of the first recorded request, ``last_at`` the
    completion of the last.
    """

    backend: str
    emotion: str | None
    speed: float | None
    requests_ok: int
    requests_degraded: int
    first_at: float
    last_at: float


def plan_speech_delivery(tts_cfg: Any, emotion: str, *, planned_at: float) -> SpeechDelivery | None:
    """The delivery the configured voice can give ``emotion`` (a v1 name). ``None`` when ``tts_cfg`` is
    not a ``TTSConfig`` (test runtimes, a runtime without TTS config). Pure. A Piper ``length_scale`` of 0,
    which ``TTSConfig`` accepts, raises ``ZeroDivisionError``; the caller (``_plan_delivery``) degrades
    any failure to ``None``."""
    if not isinstance(tts_cfg, TTSConfig):
        return None
    factors = intent_rule_factors(emotion)
    rule = {"rate": None, "pitch": None, "volume": None}
    requested: tuple[str, ...] = ()
    if factors is not None:
        rule = {"rate": factors.rate, "pitch": factors.pitch, "volume": factors.volume}
        requested = tuple(d for d in DIMENSIONS if rule[d] != 1.0)
    common = dict(
        emotion=emotion, rule_rate=rule["rate"], rule_pitch=rule["pitch"], rule_volume=rule["volume"],
        requested=requested, planned_at=planned_at,
    )
    if not tts_cfg.enabled or tts_cfg.backend not in _DISPLAY:
        # The route returns "disabled" here (routers/avatars.py) and the browser voice speaks.
        return SpeechDelivery(backend="browser", speed=None, length_scale=None, delivered=(),
                              clamped=False, **common)
    if tts_cfg.backend == "kokoro":
        base = tts_cfg.kokoro.speed
        speed = kokoro_speed(base, emotion)
        unclamped = base * (factors.rate if factors is not None else 1.0)
        rate_moved = speed != kokoro_speed(base, None)
        return SpeechDelivery(
            backend="kokoro", speed=speed, length_scale=None,
            delivered=("rate",) if "rate" in requested and rate_moved else (),
            clamped=speed != unclamped, **common,
        )
    # Piper: the same lookup PiperBackend makes (piper_backend.py:241-243; audio/tts/__init__.py:39).
    base_length = tts_cfg.length_scale
    length = resolve_prosody_overrides(emotion).get("length_scale", base_length)
    return SpeechDelivery(
        backend="piper", speed=1.0 / length, length_scale=length,
        delivered=("rate",) if "rate" in requested and length != base_length else (),
        clamped=False, **common,
    )


def matching_observation(
    delivery: SpeechDelivery, observation: TtsObservation | None,
) -> TtsObservation | None:
    """``observation`` when it plausibly is this reply's synthesis: same backend and emotion, and its first
    recorded request started after scoring. The association is approximate (agent, intent and time; a
    request is not keyed to a reply), so a caller words the result as a matching record, not as proof."""
    if observation is None:
        return None
    if observation.backend != delivery.backend or observation.emotion != delivery.emotion:
        return None
    if observation.first_at < delivery.planned_at:
        return None
    return observation


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def describe_delivery(
    delivery: SpeechDelivery,
    observation: TtsObservation | None = None,
    *,
    report_missing_synthesis: bool,
) -> str:
    """One OUTPUT-subject sentence group about the voice (AD-727 #8: never about the agent).

    ``observation`` must already be matched (``matching_observation``). ``report_missing_synthesis``:
    the next-turn note says when no matching record exists; a history entry (written at score time) does not.
    """
    if delivery.backend == "browser":
        return (
            "Delivery: the browser voice is configured for this reply; "
            "the server does not observe what the browser applies."
        )
    name = _DISPLAY[delivery.backend]
    synthesized = observation is not None and observation.requests_ok > 0
    speed = observation.speed if synthesized and observation.speed is not None else delivery.speed
    if delivery.backend == "kokoro":
        lead = f"Delivery: {'Kokoro synthesis recorded' if synthesized else 'planned for Kokoro'} at speed {speed:.2f}"
        if delivery.clamped:
            lead += f" (clamped to {SPEED_MIN:.1f}-{SPEED_MAX:.1f})"
    elif synthesized:
        lead = f"Delivery: Piper synthesis recorded at length scale {delivery.length_scale:.2f} (speed {speed:.2f})"
    else:
        lead = f"Delivery: planned for Piper at length scale {delivery.length_scale:.2f} (speed {speed:.2f})"
    if synthesized:
        n = observation.requests_ok
        lead += f" over {n} request{'s' if n != 1 else ''} (matched to this reply by agent, intent and time)"
    parts = [lead + "."]
    missing = [d for d in delivery.requested if d not in delivery.delivered]
    if not delivery.requested:
        parts.append(f"The rule for `{delivery.emotion}` asks for no change.")
    else:
        if missing:
            listed = _join([f"{d} {delivery.rule_value(d):.2f}" for d in missing])
            if synthesized:
                verb_phrase = "was not applied" if len(missing) == 1 else "were not applied"
            else:
                verb_phrase = "cannot be applied"
            parts.append(f"The rule's {listed} {verb_phrase}.")
            if any(d in ("pitch", "volume") for d in missing):
                parts.append(f"{name} has no pitch or volume control.")
            if "volume" in missing:
                # #1910 E: ui/src/audio/voice.ts (the route's only client) sets the rule's volume on the
                # server audio it plays; the server does not see it, so the counts stay the server's.
                parts.append(
                    f"The HXI player sets the rule's volume {delivery.rule_value('volume'):.2f} "
                    "on the audio it plays; the server does not observe it."
                )
        m, k = len(delivery.requested), len(delivery.delivered)
        noun = "change" if m == 1 else "changes"
        parts.append(
            f"{k} of {m} {noun} delivered." if synthesized
            else f"{k} of {m} {noun} can be delivered on this voice."
        )
    if observation is not None and observation.requests_degraded:
        total = observation.requests_ok + observation.requests_degraded
        qualifier = "" if synthesized else " (matched to this reply by agent, intent and time)"
        parts.append(
            f"{observation.requests_degraded} of {total} synthesis request{'s' if total != 1 else ''} "
            f"failed on the server{qualifier}."
        )
    if report_missing_synthesis and observation is None:
        parts.append("No matching synthesis record was found.")
    return " ".join(parts)


def record_tts_synthesis(
    runtime: Any, agent_id: str, *, backend: str, emotion: str | None,
    speed: float | None, ok: bool, started: float, now: float,
) -> None:
    """BF-1012 M3: count one TTS request (one POST; the whole reply or one sentence) for ``agent_id``,
    synthesized or degraded. ``started`` is ``time.time()`` just before the backend call, ``now`` its
    completion. Volatile, one entry per agent. A new record starts, with ``first_at = started``, when the
    backend or emotion changes, or when the agent's current delivery was planned after the record began
    (a newer reply). A request that began before the agent's current delivery was planned belongs to an
    earlier reply and is not recorded. Tier-2: never raises into the route."""
    try:
        store = getattr(runtime, "tts_observations", None)
        if not isinstance(store, dict):
            return
        results = getattr(runtime, "divergence_results", None)
        current = results.get(agent_id) if isinstance(results, dict) else None
        planned_at = getattr(getattr(current, "delivery", None), "planned_at", None)
        if planned_at is not None and started < planned_at:
            return
        prev = store.get(agent_id)
        fresh = (
            prev is None or prev.backend != backend or prev.emotion != emotion
            or (planned_at is not None and prev.first_at < planned_at)
        )
        base = TtsObservation(backend, emotion, None, 0, 0, started, now) if fresh else prev
        store[agent_id] = TtsObservation(
            backend=backend, emotion=emotion,
            speed=speed if speed is not None else base.speed,
            requests_ok=base.requests_ok + (1 if ok else 0),
            requests_degraded=base.requests_degraded + (0 if ok else 1),
            first_at=base.first_at, last_at=now,
        )
    except Exception:
        logger.warning("BF-1012: TTS synthesis record failed for agent=%s", agent_id, exc_info=True)
