"""AD-721b-1 — Avatar pipeline endpoints.

Currently exposes ``POST /api/avatars/lipsync``: takes a sha256
attachment_id pointing at a previously-uploaded audio blob and returns
a viseme schedule produced by rhubarb-lip-sync. Honest-degrade when the
backend is unavailable.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from probos.audio.tts.piper_backend import resolve_voices_dir
from probos.routers.deps import get_runtime

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/avatars", tags=["avatars"])


@router.post("/lipsync")
async def generate_lipsync(
    req: Request,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """Generate a viseme schedule for an audio blob already in AttachmentStore.

    Body: ``{"attachment_id": "<sha256-hex>"}``. The audio blob must have
    been uploaded via ``POST /api/chat/attachments`` or
    ``POST /api/chat/attachments/multipart`` first (AD-720 / AD-720a).

    Returns: ``{"backend": "rhubarb"|"heuristic"|"disabled", "frames": [...]}``.
    Empty ``frames`` means the backend was unavailable AND the client should
    fall back to its own heuristic path (AD-721b-2).
    """
    cfg = getattr(runtime.config, "lipsync", None)
    if cfg is None or not cfg.enabled:
        return {"backend": "disabled", "frames": []}

    payload = await req.json()
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="invalid_body")
    attachment_id = payload.get("attachment_id")
    if not (
        isinstance(attachment_id, str)
        and len(attachment_id) == 64
        and all(c in "0123456789abcdef" for c in attachment_id)
    ):
        raise HTTPException(status_code=400, detail="invalid_attachment_id")

    # AD-720: reuse the existing chat-router store accessor; never instantiate
    # a second AttachmentStore (Cloud-Ready Storage seam invariant).
    from probos.routers.chat import _get_attachment_store
    store = _get_attachment_store(runtime)
    if not await store.exists(attachment_id):
        raise HTTPException(status_code=404, detail="attachment_not_found")

    if cfg.backend == "heuristic":
        # Backend set to heuristic — caller does the work client-side. Return
        # empty frames; the AD-721b v1 buildHeuristicTrack path on the client
        # handles the rendering. This branch lets the client query the server
        # for the configured backend without reading config separately.
        return {"backend": "heuristic", "frames": []}

    # backend == "rhubarb", or "synthesizer" (AD-738g S3a: a deferred request under it is one whose
    # sentence had no usable timings, so rhubarb serves it; the client accepts backend "rhubarb").
    # BF-918: on the voice executor, inside its admission bound.
    audio_path = await store.get_path(attachment_id)
    started = time.perf_counter()
    frames = await _bounded_visemes(runtime, audio_path, cfg)
    logger.info(
        "BF-918: lipsync route visemes_ms=%.0f frames=%d",
        (time.perf_counter() - started) * 1000, len(frames),
    )
    if not frames:
        # generate_visemes already log-and-degraded; tell the client.
        return {"backend": "heuristic", "frames": []}
    return {
        "backend": "rhubarb",
        "frames": [
            {"time": f.time, "duration": f.duration, "viseme": f.viseme}
            for f in frames
        ],
    }


@router.get("/tts/status")
async def tts_status(
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-738 — One-time feature probe for the browser.

    The browser caches this response in module-level state in ``voice.ts``
    and skips ``POST /api/avatars/tts`` entirely when ``backend == "browser"``
    (AD-738g: ``piper`` and ``kokoro`` both take the server path).
    This preserves the Wave 156 zero-HTTP-per-utterance behaviour for
    operators who haven't opted in to server-side TTS (the default).
    """
    cfg = getattr(runtime.config, "tts", None)
    if cfg is None:
        return {
            "enabled": False,
            "backend": "browser",
            "sentence_pipelining_enabled": False,
        }
    return {
        "enabled": bool(cfg.enabled),
        "backend": str(cfg.backend),
        # AD-1071: surface the sentence-pipelining flag so the browser can
        # read it via its existing one-time status probe. Default-OFF.
        "sentence_pipelining_enabled": bool(
            getattr(cfg, "sentence_pipelining_enabled", False)
        ),
    }


@router.get("/tts/voices")
async def tts_voices(
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """BF-291 / AD-738f — Enumerate locally-installed Piper voice models.

    Returns the voice catalog under ``tools/piper/voices/`` keyed by the
    paired ``<name>.onnx`` + ``<name>.onnx.json`` files (both must exist
    for the runtime to accept the voice). The HXI voice picker reads this
    list when the TTS backend is ``piper`` and falls back to
    ``speechSynthesis.getVoices()`` when the backend is ``browser``.

    Voice names follow the Piper convention
    ``<lang_country>-<voice>-<quality>`` (e.g. ``en_US-amy-medium``).

    AD-738f S2 (#1868): with ``tts.backend: kokoro`` the answer is the Kokoro catalogue instead
    (``_kokoro_voices``); every other backend gets the answer above, unchanged.
    """
    cfg = getattr(runtime.config, "tts", None)
    backend = str(getattr(cfg, "backend", "browser")) if cfg is not None else "browser"
    if cfg is not None and backend == "kokoro":
        return _kokoro_voices(cfg)
    current = str(getattr(cfg, "voice_model", "")) if cfg is not None else ""
    voices_dir = (
        str(getattr(cfg, "voices_dir", "tools/piper/voices"))
        if cfg is not None else "tools/piper/voices"
    )

    voices: list[dict[str, Any]] = []
    try:
        # AD-1025a: anchor the voices dir to the ProbOS install root (via the
        # shared AD-1025 helper), NOT the process CWD — so the picker lists
        # the same voices the backend uses regardless of launch directory.
        base = resolve_voices_dir(voices_dir)
        if base.is_dir():
            for onnx in sorted(base.glob("*.onnx")):
                if not onnx.is_file():
                    continue
                cfg_path = onnx.with_suffix(".onnx.json")
                if not cfg_path.is_file():
                    continue
                name = onnx.stem  # strips .onnx -> "en_US-amy-medium"
                # Parse "<lang>-<voice>-<quality>" with a best-effort split.
                parts = name.split("-", 2)
                lang = parts[0] if len(parts) >= 1 else ""
                voice_id = parts[1] if len(parts) >= 2 else ""
                quality = parts[2] if len(parts) >= 3 else ""
                voices.append({
                    "name": name,
                    "lang": lang,
                    "voice": voice_id,
                    "quality": quality,
                    "size_mb": round(onnx.stat().st_size / (1024 * 1024), 1),
                })
    except Exception:
        # Tier-2 log-and-degrade — never raise here; the picker will fall
        # back to its browser-voices source.
        logger.warning("BF-291: tts_voices enumeration failed", exc_info=True)

    return {
        "backend": backend,
        "current": current,
        "voices": voices,
    }


def _kokoro_voices(cfg: Any) -> dict[str, Any]:
    """AD-738f S2 (#1868): the Kokoro catalogue for the HXI picker (``tts.backend: kokoro``).

    The voices the backend can speak (``KOKORO_VOICE_CATALOGUE``, one row per ``KOKORO_VOICES`` id)
    with gender, accent, VOICES.md grade and licence; the ship's voice (``current``); each role's
    voice (``role_voices``: the Captain's ``agent_voices`` over the built-in table); and the notes the
    picker shows. With ``tts.enabled`` false the server speaks nothing, so no voice is listed. No file
    is read: the catalogue is data.
    """
    from probos.audio.tts.kokoro_backend import kokoro_role_voices
    from probos.audio.tts.kokoro_catalogue import (
        KOKORO_GRADE_NOTE,
        KOKORO_LICENSE_NOTE,
        KOKORO_VOICE_CATALOGUE,
    )

    enabled = bool(cfg.enabled)
    return {
        "backend": "kokoro",
        "enabled": enabled,
        "current": cfg.kokoro.voice,
        "voices": [info.to_dict() for info in KOKORO_VOICE_CATALOGUE.values()] if enabled else [],
        "role_voices": kokoro_role_voices(cfg.kokoro) if enabled else {},
        "license_note": KOKORO_LICENSE_NOTE,
        "grade_note": KOKORO_GRADE_NOTE,
    }


@router.post("/tts")
async def synthesize_tts(
    req: Request,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-738 — Server-side TTS + lip-sync in a single round-trip.

    Body: ``{"text": "<utterance>"}``.

    Synthesizes ``text`` via the configured TTS backend, stores the audio
    bytes in AttachmentStore (AD-731 ref-shape invariant), runs rhubarb on
    the resulting file (reuses AD-721b-1 ``generate_visemes``), and returns
    audio + visemes together so the browser plays them in lockstep.

    BF-918: ``{"defer_visemes": true}`` in the body skips rhubarb here; the
    response then has ``"visemes": []`` and ``"visemes_deferred": true``, and the
    client asks ``POST /api/avatars/lipsync`` for them while the audio plays.

    Returns:
        - Best path: ``{"backend": "piper", "audio_attachment_id": "<sha256>",
          "mime": "audio/wav", "visemes": [...], "visemes_deferred": <bool>,
          "duration_ms": <int>}``
        - Honest-degrade: ``{"backend": "disabled", "audio_attachment_id": null,
          "mime": null, "visemes": [], "duration_ms": 0}`` — browser falls
          back to ``SpeechSynthesisUtterance``.
    """
    try:
        return await _synthesize_tts_impl(req, runtime)
    except HTTPException:
        raise
    except Exception:
        # BF-280: surface the actual error. Until the AD-738 endpoint's failure
        # modes are mapped, a bare 500 from FastAPI's default handler leaves no
        # log entry — operators only see "everything still sounds the same"
        # because the browser silently falls back to SpeechSynthesis. Logging
        # at exception level here gives diagnostic visibility without changing
        # the user-visible response shape.
        logger.exception("AD-738: /api/avatars/tts crashed")
        raise


async def _synthesize_tts_impl(req: Request, runtime: Any) -> dict[str, Any]:
    cfg = getattr(runtime.config, "tts", None)
    if cfg is None or not cfg.enabled or cfg.backend == "browser":
        return {
            "backend": "disabled",
            "audio_attachment_id": None,
            "mime": None,
            "visemes": [],
            "duration_ms": 0,
        }

    payload = await req.json()
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="invalid_body")
    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise HTTPException(status_code=400, detail="invalid_text")
    if len(text) > 4096:
        # Defense-in-depth: cap text length at the boundary. Piper handles
        # long input but a runaway prompt shouldn't tie up the subprocess.
        raise HTTPException(status_code=413, detail="text_too_long")

    # AD-738e-1: optional ``emotion`` is a v1 EmotionalIntent name.
    # Tier-1 boundary validation: non-string / overlong values are
    # silently treated as None (no override). PiperBackend itself
    # validates the name against the override table.
    emotion = payload.get("emotion")
    if not isinstance(emotion, str) or len(emotion) > 64 or not emotion.strip():
        emotion = None

    # BF-291 / AD-738f: optional per-call ``voice_name`` (Piper voice model
    # name e.g. ``en_US-ryan-medium``). Tier-1 boundary validation; bad
    # values fall back to the configured ``tts.voice_model`` silently.
    # Backend only honors this when its underlying engine supports per-call
    # voice overrides (Piper does; null does not).
    voice_name = payload.get("voice_name")
    if not isinstance(voice_name, str) or len(voice_name) > 128 or not voice_name.strip():
        voice_name = None
    elif "/" in voice_name or "\\" in voice_name or ".." in voice_name:
        # Defense-in-depth: voice_name is used to resolve a path under
        # tools/piper/voices/. Reject path-traversal characters at the
        # boundary even though _resolve_voice_model also validates.
        voice_name = None

    # AD-738f (#1868): optional ``agent_id``, the speaking crew member's registry id. The
    # registry resolves it to a role, which a backend may use for a per-role voice (Kokoro
    # does; Piper and null ignore it). Tier-1 boundary validation, as for ``voice_name``: a
    # malformed, overlong or unknown id means no role, never an error.
    agent_type: str | None = None
    speaker_id: str | None = None
    agent_id = payload.get("agent_id")
    if isinstance(agent_id, str) and agent_id.strip() and len(agent_id) <= 128:
        agent = runtime.registry.get(agent_id)
        if agent is not None:
            # BF-1012 (#1899): a resolved id is the speaker whatever its role (below), so a
            # crew member with no role still has its synthesis recorded.
            speaker_id = agent_id
            if isinstance(agent.agent_type, str) and agent.agent_type:
                agent_type = agent.agent_type

    # BF-918 (#1626): a client that asks gets its visemes from POST /api/avatars/lipsync
    # while the audio plays, so rhubarb (0.85 s for one sentence, 2.8 s for seven,
    # measured 2026-10-22) is off the first-audio path. Any other client keeps the
    # single round trip.
    defer_visemes = payload.get("defer_visemes") is True

    # BF-930 (#1668): a spoken reply is activity for the idle full dream, so the idle dream
    # does not start between replies that come less than idle_threshold_seconds apart. The
    # scheduler bounds it (SPEECH_DREAM_DEFER_CAP_SECONDS). A runtime without a scheduler
    # skips it.
    dream_scheduler = getattr(runtime, "dream_scheduler", None)
    if dream_scheduler is not None:
        dream_scheduler.record_speech_activity()

    from probos.audio.tts import select_backend
    voice_service = getattr(runtime, "voice_synthesis", None)
    started = time.perf_counter()
    backend = select_backend(cfg.backend, cfg, service=voice_service)
    # AD-738f: the role goes to the backend only when one was resolved, so a body without an
    # agent id makes the same backend call as before.
    role_kwargs: dict[str, str] = {} if agent_type is None else {"agent_type": agent_type}
    wall_started = time.time()
    result = await backend.synthesize(text, emotion=emotion, voice_override=voice_name, **role_kwargs)
    synthesized = time.perf_counter()
    if speaker_id is not None:
        # BF-1012 (#1899): what was synthesized for this speaker, for the next-turn note.
        from probos.audio.tts.delivery import record_tts_synthesis
        record_tts_synthesis(
            runtime, speaker_id, backend=backend.name, emotion=emotion,
            speed=result.speed if result is not None else None, ok=result is not None,
            started=wall_started, now=time.time(),
        )
    if result is None:
        logger.info(
            "BF-918: tts route chars=%d synth_ms=%.0f result=degraded",
            len(text), (synthesized - started) * 1000,
        )
        return {
            "backend": "disabled",
            "audio_attachment_id": None,
            "mime": None,
            "visemes": [],
            "duration_ms": 0,
        }

    # AD-731 invariant: audio bytes flow through AttachmentStore as
    # content-addressable SHA-256 refs. The response carries only the ref.
    # Canonical pattern from src/probos/routers/chat.py:665-692:
    #     actual_hash = hashlib.sha256(blob).hexdigest()
    #     await store.write(actual_hash, blob, declared_mime)
    import hashlib
    from probos.routers.chat import _get_attachment_store
    store = _get_attachment_store(runtime)
    attachment_id = hashlib.sha256(result.audio_bytes).hexdigest()
    # BF-918 (#1626): spoken audio is played once and no chat record keeps its
    # id, so it is stored under its own origin, which the reaper deletes by age.
    # Identical bytes written under a more durable origin keep that origin.
    await store.write(attachment_id, result.audio_bytes, result.mime, origin="tts_audio")
    stored = time.perf_counter()

    # Reuse AD-721b-1 rhubarb backend by direct internal call. lipsync.backend
    # may be "heuristic" (default) — in that case skip rhubarb and let the
    # browser fall back to its heuristic schedule for THIS audio.
    visemes_payload: list[dict[str, Any]] = []
    visemes_mode = "off"
    lipsync_cfg = getattr(runtime.config, "lipsync", None)
    if lipsync_cfg is not None and lipsync_cfg.enabled and lipsync_cfg.backend in ("rhubarb", "synthesizer"):
        # AD-738g S3a (#1662): under "synthesizer" a sentence whose backend sent phoneme timings gets
        # its frames from them, inline: no rhubarb run, so nothing to defer, and the client takes inline
        # frames whatever it asked (ui/src/audio/voice.ts). A sentence without timings, or with timings
        # the check refuses, takes the rhubarb path below exactly as "rhubarb" does.
        timed = None
        if lipsync_cfg.backend == "synthesizer" and result.timing is not None:
            from probos.avatars.phoneme_visemes import frames_from_timing
            timed = frames_from_timing(result.timing, result.audio_bytes)
        if timed:
            visemes_mode = "synthesizer"
            visemes_payload = [
                {"time": f.time, "duration": f.duration, "viseme": f.viseme}
                for f in timed
            ]
        elif defer_visemes:
            visemes_mode = "deferred"
        else:
            visemes_mode = "inline"
            audio_path = await store.get_path(attachment_id)
            frames = await _bounded_visemes(runtime, audio_path, lipsync_cfg)
            visemes_payload = [
                {"time": f.time, "duration": f.duration, "viseme": f.viseme}
                for f in frames
            ]
    finished = time.perf_counter()

    # Duration: parse from WAV header. Cheap and self-contained.
    duration_ms = _wav_duration_ms(result.audio_bytes)
    # BF-918: the stage timings the live acceptance reads (probos.log).
    logger.info(
        "BF-918: tts route chars=%d synth_ms=%.0f store_ms=%.0f visemes_ms=%.0f "
        "total_ms=%.0f visemes=%s audio_ms=%d id=%s",
        len(text), (synthesized - started) * 1000, (stored - synthesized) * 1000,
        (finished - stored) * 1000, (finished - started) * 1000, visemes_mode, duration_ms,
        attachment_id[:8],
    )

    return {
        "backend": backend.name,
        "audio_attachment_id": attachment_id,
        "mime": result.mime,
        "visemes": visemes_payload,
        "visemes_deferred": visemes_mode == "deferred",
        "duration_ms": duration_ms,
    }


async def _bounded_visemes(runtime: Any, audio_path: Any, lipsync_cfg: Any) -> list[Any]:
    """BF-918 (#1626): rhubarb (and ffmpeg) on the voice executor, inside its admission bound.

    A runtime that never built the voice service keeps asyncio's default pool,
    as before BF-918. Saturated or stopping: no frames, and the browser keeps
    its heuristic schedule (AD-721b).
    """
    from probos.avatars.rhubarb_backend import generate_visemes

    voice_service = getattr(runtime, "voice_synthesis", None)
    if voice_service is None:
        return await generate_visemes(
            audio_path,
            binary_path=lipsync_cfg.binary_path,
            timeout_seconds=lipsync_cfg.timeout_seconds,
            ffmpeg_binary_path=lipsync_cfg.ffmpeg_binary_path,
        )
    with voice_service.admit() as admitted:
        if not admitted:
            logger.warning(
                "BF-918: lip-sync refused (voice work is at its limit or stopping); "
                "the browser keeps its heuristic schedule"
            )
            return []
        return await generate_visemes(
            audio_path,
            binary_path=lipsync_cfg.binary_path,
            timeout_seconds=lipsync_cfg.timeout_seconds,
            ffmpeg_binary_path=lipsync_cfg.ffmpeg_binary_path,
            executor=voice_service.executor,
        )


def _wav_duration_ms(wav_bytes: bytes) -> int:
    """Parse WAV header to extract duration in milliseconds.

    Tier-2 log-and-degrade: any parse failure returns ``0``. The browser
    treats ``0`` as "unknown duration"; the ``<audio>`` element knows
    its own duration once metadata loads.
    """
    import struct

    try:
        if len(wav_bytes) < 44 or wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
            return 0
        sample_rate = struct.unpack_from("<I", wav_bytes, 24)[0]
        bits_per_sample = struct.unpack_from("<H", wav_bytes, 34)[0]
        num_channels = struct.unpack_from("<H", wav_bytes, 22)[0]
        # Find the data chunk (may not be at offset 36 if fmt has extras).
        idx = 12
        while idx < len(wav_bytes) - 8:
            chunk_id = wav_bytes[idx:idx + 4]
            chunk_size = struct.unpack_from("<I", wav_bytes, idx + 4)[0]
            if chunk_id == b"data":
                bytes_per_sample = (bits_per_sample // 8) * num_channels
                if bytes_per_sample == 0 or sample_rate == 0:
                    return 0
                num_samples = chunk_size // bytes_per_sample
                return int((num_samples / sample_rate) * 1000)
            idx += 8 + chunk_size
        return 0
    except (struct.error, IndexError, ZeroDivisionError):
        return 0


# ==============================================================================
# AD-721e (Wave 168): Skeletal animation library endpoints.
# ==============================================================================


def _build_animation_manifest(runtime: Any):
    """Construct an ``AnimationManifest`` from ``runtime.config.avatars``.

    Looks for ``<animations_dir>/manifest.json`` (operator-fetched, the
    fetch script writes this file). Honest-degrades to an empty manifest
    when the file is missing or unparseable.
    """
    from pathlib import Path
    import json
    from probos.avatars.asset_manifest import AnimationManifest, AnimationClipEntry

    manifest = AnimationManifest()
    avatars_cfg = getattr(runtime.config, "avatars", None)
    if avatars_cfg is None or not getattr(avatars_cfg, "animations_enabled", False):
        return manifest
    base = Path(getattr(avatars_cfg, "animations_dir", "data/avatars/animations"))
    manifest_path = base / "manifest.json"
    if not manifest_path.is_file():
        logger.info(
            "AD-721e: animations manifest not found at %s; serving empty "
            "list (procedural idle fallback active)",
            manifest_path,
        )
        return manifest
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning(
            "AD-721e: failed to read animations manifest at %s: %s; serving "
            "empty list",
            manifest_path, exc,
        )
        return manifest
    if not isinstance(payload, dict):
        return manifest
    for raw in payload.get("clips", []):
        if not isinstance(raw, dict):
            continue
        try:
            entry = AnimationClipEntry(
                name=str(raw["name"]),
                file_path=base / str(raw["file"]),
                sha256=str(raw["sha256"]),
                license=str(raw["license"]),
                source_url=str(raw.get("source_url", "")),
                duration_s=float(raw.get("duration_s", 0.0)),
            )
            manifest.register(entry)
        except (KeyError, ValueError) as exc:
            logger.warning(
                "AD-721e: skipping malformed/rejected clip entry %r: %s",
                raw, exc,
            )
            continue
    return manifest


@router.get("/animations")
async def list_animations(
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """List operator-installed skeletal animation clips available for VRMs.

    Honest-degrade: returns ``{"clips": []}`` when no manifest is present
    (operator has not fetched any clips) or the feature is disabled.
    """
    manifest = _build_animation_manifest(runtime)
    clips_payload: list[dict[str, Any]] = []
    for name in manifest.list_available():
        entry = manifest.get(name)
        if entry is None:
            continue
        clips_payload.append({
            "name": entry.name,
            "url": f"/api/avatars/animations/{entry.name}",
            "duration_s": entry.duration_s,
            "license": entry.license,
        })
    return {"clips": clips_payload}


@router.get("/animations/{name}")
async def get_animation_clip(
    name: str,
    runtime: Any = Depends(get_runtime),
):
    """Serve the raw .glb/.gltf bytes for a registered animation clip.

    404 when the clip is unknown OR the underlying file has gone missing
    between registration and the request.
    """
    from fastapi.responses import Response

    # Sanitize -- clip names are operator-controlled but the registration
    # path uses the manifest's ``name`` field; reject anything path-shaped.
    if "/" in name or "\\" in name or ".." in name:
        raise HTTPException(status_code=400, detail="invalid_clip_name")

    manifest = _build_animation_manifest(runtime)
    entry = manifest.get(name)
    if entry is None or not entry.file_path.is_file():
        raise HTTPException(status_code=404, detail="clip_not_found")
    blob = entry.file_path.read_bytes()
    # Clips are immutable per SHA; allow long-lived browser caching.
    return Response(
        content=blob,
        media_type="model/gltf-binary",
        headers={"Cache-Control": "public, max-age=3600, immutable"},
    )
