"""BF-1012 (#1899) M1: Kokoro speaks each intent at the base speed times its manifest rule's rate."""

from __future__ import annotations

import dataclasses
import logging
import sys
from pathlib import Path

import pytest

from probos.audio.tts import KokoroBackend, kokoro_backend
from probos.audio.tts.kokoro_backend import kokoro_speed
from probos.audio.tts.resident import PiperOutcome
from probos.avatars.telemetry import INTENT_RULES, IntentRuleFactors, intent_rule_factors
from probos.config import KokoroTTSConfig

_REPO = Path(__file__).resolve().parents[1]
FAKE_WORKER = _REPO / "tests" / "fixtures" / "fake_kokoro_worker.py"
# Literal, so an edit to the manifest's rates fails here and is a decision, not a silent drift.
EXPECTED = {
    "warm": 0.98,
    "concerned": 0.92,
    "excited": 1.05,
    "apologetic": 1.00,
    "formal": 0.97,
    "playful": 1.03,
    "reassuring": 0.96,
    "neutral": 1.00,
}


class _RecordingService:
    """Stands in for the service where a case asks only what the backend sends."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def synthesize_outcome(self, key, text, timeout, *, fields=None):
        self.calls.append((key, text, timeout, dict(fields or {})))
        return PiperOutcome(b"RIFF", "ok")


def _installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **overrides) -> KokoroTTSConfig:
    model = tmp_path / "model.onnx"
    model.write_bytes(b"\x00")
    voices = tmp_path / "voices.bin"
    voices.write_bytes(b"\x00")
    monkeypatch.setattr(kokoro_backend, "WORKER_SCRIPT", str(FAKE_WORKER))
    values = {"python_path": sys.executable, "model_path": str(model), "voices_path": str(voices)}
    values.update(overrides)
    return KokoroTTSConfig(**values)


@pytest.mark.parametrize("intent", list(EXPECTED))
def test_each_intent_speaks_at_base_times_its_rule_rate(intent: str) -> None:
    assert kokoro_speed(1.0, intent) == pytest.approx(EXPECTED[intent])
    assert kokoro_speed(1.0, intent) == pytest.approx(INTENT_RULES[intent]["rate"])


@pytest.mark.asyncio
@pytest.mark.parametrize("intent", list(EXPECTED))
async def test_the_backend_sends_and_logs_each_intents_speed(
    intent: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    caplog.set_level(logging.INFO, logger="probos.audio.tts")
    cfg = _installed(tmp_path, monkeypatch)
    svc = _RecordingService()

    await KokoroBackend(cfg, service=svc).synthesize("Hi.", emotion=intent)

    _key, _text, _timeout, fields = svc.calls[0]
    assert fields["speed"] == pytest.approx(EXPECTED[intent])
    assert f"speed={EXPECTED[intent]:.2f}" in caplog.text


def test_no_or_unknown_emotion_keeps_the_base() -> None:
    for emotion in (None, "", "feisty", "FORMAL"):
        assert kokoro_speed(1.3, emotion) == pytest.approx(1.3), emotion


def test_the_base_is_multiplied_once() -> None:
    assert kokoro_speed(1.5, "reassuring") == pytest.approx(1.44)


def test_the_speed_is_clamped_to_kokoros_range() -> None:
    assert kokoro_speed(2.0, "excited") == 2.0
    assert kokoro_speed(0.5, "concerned") == 0.5


def test_intent_rule_factors_reads_the_manifest() -> None:
    factors = intent_rule_factors("apologetic")

    assert factors == IntentRuleFactors(rate=1.0, pitch=0.96, volume=0.94)
    for emotion in (None, "", "feisty"):
        assert intent_rule_factors(emotion) is None, emotion
    with pytest.raises(dataclasses.FrozenInstanceError):
        factors.rate = 2.0


def test_reassuring_and_playful_differ() -> None:
    assert kokoro_speed(1.0, "reassuring") == pytest.approx(0.96)
    assert kokoro_speed(1.0, "playful") == pytest.approx(1.03)
