"""AD-738 (Wave 157): Server-streamed TTS via Piper — backend + endpoint tests."""

from __future__ import annotations

import hashlib
import logging
import struct
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.audio.tts import (
    NullBackend,
    PiperBackend,
    TTSResult,
    select_backend,
)
from probos.audio.tts.piper_backend import _resolve_binary_path, _resolve_voice_model
from probos.audio.tts.resident import VoiceSynthesisService
from tests.fixtures.fake_piper import FakePiperLauncher
from probos.config import AttachmentsConfig, LipSyncConfig, TTSConfig
from probos.routers.deps import get_runtime
from probos.routers import avatars as avatars_router_mod
from probos.routers import chat as chat_router_mod


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


# BF-918 (#1626): Piper runs as a resident ``--json-input`` process; its fake is
# tests/fixtures/fake_piper.py (the one-shot communicate() stub is gone).


def _make_minimal_wav(num_samples: int = 16000, sample_rate: int = 16000) -> bytes:
    """Build a minimal canonical-format mono 16-bit PCM WAV blob."""
    bits_per_sample = 16
    num_channels = 1
    byte_rate = sample_rate * num_channels * (bits_per_sample // 8)
    block_align = num_channels * (bits_per_sample // 8)
    data_size = num_samples * block_align
    fmt_chunk = struct.pack(
        "<4sIHHIIHH",
        b"fmt ", 16, 1, num_channels, sample_rate, byte_rate, block_align, bits_per_sample,
    )
    data_chunk = struct.pack("<4sI", b"data", data_size) + b"\x00" * data_size
    riff_size = 4 + len(fmt_chunk) + len(data_chunk)
    return struct.pack("<4sI4s", b"RIFF", riff_size, b"WAVE") + fmt_chunk + data_chunk


def _setup_voice_model(voices_dir: Path, voice_model: str = "test-voice") -> None:
    voices_dir.mkdir(parents=True, exist_ok=True)
    (voices_dir / f"{voice_model}.onnx").write_bytes(b"\x00")
    (voices_dir / f"{voice_model}.onnx.json").write_bytes(b"{}")


# ---------------------------------------------------------------------------
# NullBackend + select_backend (3 tests)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_null_backend_returns_none():
    assert await NullBackend().synthesize("hi") is None
    assert await NullBackend().synthesize("") is None


def test_select_backend_browser_returns_null():
    cfg = TTSConfig()
    backend = select_backend("browser", cfg)
    assert isinstance(backend, NullBackend)


def test_select_backend_piper_returns_piper():
    cfg = TTSConfig(backend="piper")
    backend = select_backend("piper", cfg)
    assert isinstance(backend, PiperBackend)


def test_select_backend_unknown_degrades_to_null(caplog):
    caplog.set_level(logging.WARNING, logger="probos.audio.tts")
    cfg = TTSConfig()
    backend = select_backend("xyz", cfg)
    assert isinstance(backend, NullBackend)
    assert any("unknown TTS backend" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# TTSConfig.timeout_seconds (1 test)
# ---------------------------------------------------------------------------


def test_tts_timeout_seconds_refuses_a_deadline_the_timer_cannot_keep():
    import threading

    # #1869 K-TIMEOUT-PIPER, as test_c4 pins it for tts.kokoro.timeout_seconds: the resident service's threading.Timer
    # raises OverflowError past TIMEOUT_MAX (4294967.0 on Windows) inside its own thread, so such a deadline never
    # fires, and infinity is past it too. Zero, a negative value and NaN make the timer fire at once.
    assert 600.0 <= threading.TIMEOUT_MAX
    for value in (float("inf"), float("nan"), 0.0, -1.0, 600.01, 4294968.0, 1e30):
        with pytest.raises(ValueError):
            TTSConfig(timeout_seconds=value)
    assert TTSConfig(timeout_seconds=600.0).timeout_seconds == 600.0
    assert TTSConfig().timeout_seconds == 10.0


# ---------------------------------------------------------------------------
# PiperBackend (7 tests)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_piper_backend_missing_binary_returns_none(caplog):
    caplog.set_level(logging.WARNING, logger="probos.audio.tts.piper_backend")
    backend = PiperBackend(
        binary_path="/definitely/not/a/real/path/piper",
        voice_model="en_US-amy-medium",
    )
    assert await backend.synthesize("hi") is None
    assert any("piper binary not found" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_piper_backend_missing_voice_model_returns_none(
    monkeypatch, tmp_path, caplog
):
    caplog.set_level(logging.WARNING, logger="probos.audio.tts.piper_backend")
    fake_bin = tmp_path / "piper"
    fake_bin.write_bytes(b"")
    # Voice model dir empty.
    monkeypatch.chdir(tmp_path)
    backend = PiperBackend(
        binary_path=str(fake_bin),
        voice_model="missing-voice",
        voices_dir=str(tmp_path / "tools" / "piper" / "voices"),
    )
    assert await backend.synthesize("hi") is None
    assert any("piper voice model" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_piper_backend_empty_text_short_circuits(monkeypatch, tmp_path):
    spawned: list[bool] = []

    def _fail_factory(*_a, **_k):
        spawned.append(True)
        raise AssertionError("subprocess should not be spawned for empty text")

    monkeypatch.setattr("subprocess.Popen", _fail_factory)
    fake_bin = tmp_path / "piper"
    fake_bin.write_bytes(b"")
    backend = PiperBackend(binary_path=str(fake_bin), voice_model="x")
    assert await backend.synthesize("") is None
    assert await backend.synthesize("   ") is None
    assert spawned == []


@pytest.fixture
def voice_service():
    """BF-918: Piper runs in the runtime's resident processes; these tests own one."""
    service = VoiceSynthesisService()
    yield service
    service.close()


@pytest.mark.asyncio
async def test_piper_backend_subprocess_timeout_returns_none(
    monkeypatch, tmp_path, caplog, voice_service
):
    # BF-918: the resident process hangs and is killed at the timeout.
    caplog.set_level(logging.WARNING)
    fake_bin = tmp_path / "piper"
    fake_bin.write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    _setup_voice_model(tmp_path / "tools" / "piper" / "voices", "v")
    launcher = FakePiperLauncher("hang")
    monkeypatch.setattr("subprocess.Popen", launcher)
    backend = PiperBackend(
        binary_path=str(fake_bin), voice_model="v", timeout_seconds=0.2,
        voices_dir=str(tmp_path / "tools" / "piper" / "voices"),
        service=voice_service,
    )
    assert await backend.synthesize("hello") is None
    assert launcher.launched[0].killed is True
    assert any("piper timed out" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_piper_backend_nonzero_exit_returns_none(
    monkeypatch, tmp_path, caplog, voice_service
):
    caplog.set_level(logging.WARNING)
    fake_bin = tmp_path / "piper"
    fake_bin.write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    _setup_voice_model(tmp_path / "tools" / "piper" / "voices", "v")
    monkeypatch.setattr("subprocess.Popen", FakePiperLauncher("exit", stderr_bytes=b"piper: bad model"))
    backend = PiperBackend(
        binary_path=str(fake_bin), voice_model="v",
        voices_dir=str(tmp_path / "tools" / "piper" / "voices"),
        service=voice_service,
    )
    assert await backend.synthesize("hi") is None
    assert any(
        "piper exit=1" in r.message and "piper: bad model" in r.message
        for r in caplog.records
    )


@pytest.mark.asyncio
async def test_piper_backend_zero_bytes_returns_none(
    monkeypatch, tmp_path, caplog, voice_service
):
    caplog.set_level(logging.WARNING)
    fake_bin = tmp_path / "piper"
    fake_bin.write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    _setup_voice_model(tmp_path / "tools" / "piper" / "voices", "v")
    monkeypatch.setattr("subprocess.Popen", FakePiperLauncher("empty"))
    backend = PiperBackend(
        binary_path=str(fake_bin), voice_model="v",
        voices_dir=str(tmp_path / "tools" / "piper" / "voices"),
        service=voice_service,
    )
    assert await backend.synthesize("hi") is None
    assert any("0 bytes" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_piper_backend_happy_path_returns_wav(monkeypatch, tmp_path, voice_service):
    fake_bin = tmp_path / "piper"
    fake_bin.write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    _setup_voice_model(tmp_path / "tools" / "piper" / "voices", "v")
    wav = _make_minimal_wav(num_samples=8000, sample_rate=16000)
    monkeypatch.setattr("subprocess.Popen", FakePiperLauncher("ok", wav=wav))
    backend = PiperBackend(
        binary_path=str(fake_bin), voice_model="v",
        voices_dir=str(tmp_path / "tools" / "piper" / "voices"),
        service=voice_service,
    )
    result = await backend.synthesize("hello world")
    assert result is not None
    assert result.mime == "audio/wav"
    assert result.audio_bytes == wav


def test_resolve_binary_path_appends_exe_on_windows(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "win32")
    fake_exe = tmp_path / "piper.exe"
    fake_exe.write_bytes(b"")
    resolved = _resolve_binary_path(str(tmp_path / "piper"))
    assert resolved is not None
    assert resolved.name == "piper.exe"


def test_resolve_voice_model_requires_both_files(tmp_path):
    # AD-1025: _resolve_voice_model now takes an explicit (already-anchored)
    # voices base instead of resolving tools/piper/voices against the CWD.
    voices = tmp_path / "tools" / "piper" / "voices"
    voices.mkdir(parents=True)
    # Only the .onnx file — no .onnx.json → must return None.
    (voices / "x.onnx").write_bytes(b"")
    assert _resolve_voice_model("x", voices) is None
    (voices / "x.onnx.json").write_bytes(b"{}")
    resolved = _resolve_voice_model("x", voices)
    assert resolved is not None
    assert resolved.name == "x.onnx"


# ---------------------------------------------------------------------------
# WAV duration parser (2 tests)
# ---------------------------------------------------------------------------


def test_wav_duration_ms_parses_canonical_header():
    wav = _make_minimal_wav(num_samples=16000, sample_rate=16000)
    assert avatars_router_mod._wav_duration_ms(wav) == 1000


def test_wav_duration_ms_returns_zero_on_malformed():
    assert avatars_router_mod._wav_duration_ms(b"garbage") == 0
    assert avatars_router_mod._wav_duration_ms(b"") == 0
    assert avatars_router_mod._wav_duration_ms(b"RIFF" + b"\x00" * 40) == 0


# ---------------------------------------------------------------------------
# Endpoint integration (8 tests)
# ---------------------------------------------------------------------------


@pytest.fixture
async def avatar_client(monkeypatch, tmp_path):
    target = tmp_path / "attachments"
    target.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        "probos.attachments.store._resolve_attachments_dir",
        lambda configured: target,
    )

    cfg_attach = AttachmentsConfig(attachments_dir=str(target))
    cfg_lipsync = LipSyncConfig()  # heuristic default
    cfg_tts = TTSConfig()  # browser default
    rt = SimpleNamespace(
        config=SimpleNamespace(
            attachments=cfg_attach,
            lipsync=cfg_lipsync,
            tts=cfg_tts,
        ),
    )

    chat_router_mod._ATTACHMENT_STORE_CACHE.clear()

    a = FastAPI()
    a.include_router(avatars_router_mod.router)
    a.dependency_overrides[get_runtime] = lambda: rt

    transport = ASGITransport(app=a)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac, rt

    chat_router_mod._ATTACHMENT_STORE_CACHE.clear()


@pytest.mark.asyncio
async def test_status_endpoint_returns_browser_default(avatar_client):
    ac, _rt = avatar_client
    resp = await ac.get("/api/avatars/tts/status")
    assert resp.status_code == 200
    # AD-1071: status now surfaces the sentence-pipelining flag (default-OFF).
    assert resp.json() == {
        "enabled": True,
        "backend": "browser",
        "sentence_pipelining_enabled": False,
    }


@pytest.mark.asyncio
async def test_status_endpoint_returns_piper_when_configured(avatar_client):
    ac, rt = avatar_client
    rt.config.tts = TTSConfig(backend="piper")
    resp = await ac.get("/api/avatars/tts/status")
    assert resp.status_code == 200
    # AD-1071: status now surfaces the sentence-pipelining flag (default-OFF).
    assert resp.json() == {
        "enabled": True,
        "backend": "piper",
        "sentence_pipelining_enabled": False,
    }


@pytest.mark.asyncio
async def test_status_endpoint_when_tts_attr_missing(monkeypatch, tmp_path):
    target = tmp_path / "attachments"
    target.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        "probos.attachments.store._resolve_attachments_dir",
        lambda configured: target,
    )
    rt = SimpleNamespace(
        config=SimpleNamespace(
            attachments=AttachmentsConfig(attachments_dir=str(target)),
            lipsync=LipSyncConfig(),
            # Note: NO tts attr.
        ),
    )
    chat_router_mod._ATTACHMENT_STORE_CACHE.clear()
    a = FastAPI()
    a.include_router(avatars_router_mod.router)
    a.dependency_overrides[get_runtime] = lambda: rt
    transport = ASGITransport(app=a)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/avatars/tts/status")
    assert resp.status_code == 200
    # AD-1071: status now surfaces the sentence-pipelining flag (default-OFF).
    assert resp.json() == {
        "enabled": False,
        "backend": "browser",
        "sentence_pipelining_enabled": False,
    }
    chat_router_mod._ATTACHMENT_STORE_CACHE.clear()


@pytest.mark.asyncio
async def test_endpoint_tts_disabled_returns_disabled(avatar_client):
    ac, rt = avatar_client
    rt.config.tts = TTSConfig(enabled=False, backend="piper")
    resp = await ac.post("/api/avatars/tts", json={"text": "hi"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["backend"] == "disabled"
    assert body["audio_attachment_id"] is None
    assert body["visemes"] == []


@pytest.mark.asyncio
async def test_endpoint_tts_browser_backend_returns_disabled(avatar_client, monkeypatch):
    """Default config: backend=browser → endpoint is a no-op.
    Tightens Recommended #6: assert select_backend is NOT called and no
    subprocess is spawned."""
    ac, _rt = avatar_client
    select_calls: list[str] = []
    spawned: list[bool] = []

    def _fake_select(name, cfg):
        select_calls.append(name)
        return select_backend(name, cfg)

    async def _fail_factory(*_a, **_kw):
        spawned.append(True)
        raise AssertionError("subprocess should not be spawned on browser path")

    monkeypatch.setattr("probos.audio.tts.select_backend", _fake_select)
    monkeypatch.setattr("subprocess.Popen", _fail_factory)

    resp = await ac.post("/api/avatars/tts", json={"text": "hi"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["backend"] == "disabled"
    assert select_calls == []
    assert spawned == []


@pytest.mark.asyncio
async def test_endpoint_tts_invalid_text_400(avatar_client):
    ac, rt = avatar_client
    rt.config.tts = TTSConfig(backend="piper")
    for bad in ("", "   ", None, 123, []):
        resp = await ac.post("/api/avatars/tts", json={"text": bad})
        assert resp.status_code == 400
        assert resp.json()["detail"] == "invalid_text"


@pytest.mark.asyncio
async def test_endpoint_tts_text_too_long_413(avatar_client):
    ac, rt = avatar_client
    rt.config.tts = TTSConfig(backend="piper")
    resp = await ac.post("/api/avatars/tts", json={"text": "x" * 4097})
    assert resp.status_code == 413
    assert resp.json()["detail"] == "text_too_long"


@pytest.mark.asyncio
async def test_endpoint_tts_honest_degrade_when_backend_returns_none(
    avatar_client, monkeypatch
):
    ac, rt = avatar_client
    rt.config.tts = TTSConfig(backend="piper")

    class _NoneBackend:
        name = "piper"
        async def synthesize(self, text, emotion=None, voice_override=None):
            return None

    monkeypatch.setattr(
        "probos.audio.tts.select_backend",
        lambda name, cfg, service=None: _NoneBackend(),
    )
    resp = await ac.post("/api/avatars/tts", json={"text": "hello"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["backend"] == "disabled"
    assert body["audio_attachment_id"] is None


@pytest.mark.asyncio
async def test_endpoint_tts_happy_path_returns_attachment_and_visemes(
    avatar_client, monkeypatch
):
    """Stub backend returns valid WAV; rhubarb stub returns 2 frames."""
    ac, rt = avatar_client
    rt.config.tts = TTSConfig(backend="piper")
    rt.config.lipsync = LipSyncConfig(backend="rhubarb")

    wav = _make_minimal_wav(num_samples=16000, sample_rate=16000)
    expected_sha = hashlib.sha256(wav).hexdigest()

    class _StubBackend:
        name = "piper"
        async def synthesize(self, text, emotion=None, voice_override=None):
            return TTSResult(audio_bytes=wav, mime="audio/wav")

    from probos.avatars.rhubarb_backend import VisemeFrame

    async def _stub_visemes(*_a, **_kw):
        return [
            VisemeFrame(time=0.0, duration=0.1, viseme="aa"),
            VisemeFrame(time=0.1, duration=0.2, viseme="oh"),
        ]

    monkeypatch.setattr(
        "probos.audio.tts.select_backend",
        lambda name, cfg, service=None: _StubBackend(),
    )
    monkeypatch.setattr(
        "probos.avatars.rhubarb_backend.generate_visemes",
        _stub_visemes,
    )

    resp = await ac.post("/api/avatars/tts", json={"text": "hello"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["backend"] == "piper"
    # AD-731 invariant: response carries content-addressable ref, NOT bytes.
    assert body["audio_attachment_id"] == expected_sha
    assert len(body["audio_attachment_id"]) == 64
    assert all(c in "0123456789abcdef" for c in body["audio_attachment_id"])
    assert body["mime"] == "audio/wav"
    assert "audio_bytes" not in body
    assert "audio_base64" not in body
    assert len(body["visemes"]) == 2
    assert body["visemes"][0] == {"time": 0.0, "duration": 0.1, "viseme": "aa"}
    assert body["duration_ms"] == 1000


@pytest.mark.asyncio
async def test_endpoint_tts_omits_visemes_when_lipsync_heuristic(
    avatar_client, monkeypatch
):
    ac, rt = avatar_client
    rt.config.tts = TTSConfig(backend="piper")
    # lipsync is heuristic by default
    wav = _make_minimal_wav(num_samples=8000, sample_rate=16000)

    class _StubBackend:
        name = "piper"
        async def synthesize(self, text, emotion=None, voice_override=None):
            return TTSResult(audio_bytes=wav, mime="audio/wav")

    called: list[bool] = []

    async def _explode(*_a, **_kw):
        called.append(True)
        raise AssertionError("generate_visemes called on heuristic backend")

    monkeypatch.setattr(
        "probos.audio.tts.select_backend",
        lambda name, cfg, service=None: _StubBackend(),
    )
    monkeypatch.setattr(
        "probos.avatars.rhubarb_backend.generate_visemes",
        _explode,
    )
    resp = await ac.post("/api/avatars/tts", json={"text": "hi"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["backend"] == "piper"
    assert body["visemes"] == []
    assert body["audio_attachment_id"] is not None
    assert called == []


@pytest.mark.asyncio
async def test_endpoint_tts_invalid_body_400(avatar_client):
    ac, rt = avatar_client
    rt.config.tts = TTSConfig(backend="piper")
    resp = await ac.post(
        "/api/avatars/tts",
        content=b"[]",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid_body"
