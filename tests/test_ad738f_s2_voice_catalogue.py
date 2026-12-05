"""AD-738f (#1868) S2: the Kokoro voice catalogue, its route and the proposal prompt.

Real ``KokoroTTSConfig``, ``KokoroBackend``, catalogue module, ``SystemConfig``, avatars router
(mounted on a ``FastAPI`` app) and ``CognitiveAgent.propose_voice_profile`` over a stub LLM client.
The grade table of c3 is a literal typed from hexgrad/Kokoro-82M VOICES.md (read 2026-12-03), not
derived from the module it checks.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from types import SimpleNamespace
from typing import get_args
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from probos.audio.tts.kokoro_backend import (
    KOKORO_ROLE_VOICES,
    KOKORO_VOICES,
    KokoroBackend,
    kokoro_role_voices,
)
from probos.audio.tts.kokoro_catalogue import (
    KOKORO_GRADE_NOTE,
    KOKORO_LICENSE_NOTE,
    KOKORO_VOICE_CATALOGUE,
    KokoroVoiceInfo,
)
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.config import KokoroTTSConfig, SystemConfig, TTSConfig
from probos.crew_profile import VoiceProfile
from probos.routers import avatars as avatars_router_mod
from probos.routers.deps import get_runtime
from probos.types import LLMResponse
from probos.voice.proposal import voice_catalogue_prompt

#: VOICES.md (read 2026-12-03): each English voice's grade, in ``KokoroVoiceId``'s order.
VOICES_MD_GRADES = {
    "af_heart": "A", "af_alloy": "C", "af_aoede": "C+", "af_bella": "A-", "af_jessica": "D",
    "af_kore": "C+", "af_nicole": "B-", "af_nova": "C", "af_river": "D", "af_sarah": "C+",
    "af_sky": "C-",
    "am_adam": "F+", "am_echo": "D", "am_eric": "D", "am_fenrir": "C+", "am_liam": "D",
    "am_michael": "C+", "am_onyx": "D", "am_puck": "C+", "am_santa": "D-",
    "bf_alice": "D", "bf_emma": "B-", "bf_isabella": "C", "bf_lily": "D",
    "bm_daniel": "D", "bm_fable": "C", "bm_george": "C", "bm_lewis": "D+",
}


# --- the catalogue --------------------------------------------------------------------------


def test_c1_catalogue_ids_and_order_equal_the_kokoro_voice_literal() -> None:
    literal_ids = get_args(KokoroTTSConfig.model_fields["voice"].annotation)

    assert len(literal_ids) == 28  # the comparisons below prove nothing over an empty Literal
    assert tuple(KOKORO_VOICE_CATALOGUE) == literal_ids
    assert set(KOKORO_VOICE_CATALOGUE) == KOKORO_VOICES
    assert len(KOKORO_VOICE_CATALOGUE) == 28


def test_c2_each_row_agrees_with_its_id_prefix() -> None:
    assert len(KOKORO_VOICE_CATALOGUE) == 28  # the loop below proves nothing over an empty catalogue
    for key, row in KOKORO_VOICE_CATALOGUE.items():
        assert key == row.name
        assert row.lang == {"a": "en-US", "b": "en-GB"}[key[0]]
        assert row.gender == {"f": "female", "m": "male"}[key[1]]


def test_c3_grades_are_voices_md_read_2026_12_03() -> None:
    assert len(VOICES_MD_GRADES) == 28

    assert {name: row.grade for name, row in KOKORO_VOICE_CATALOGUE.items()} == VOICES_MD_GRADES
    # S1 D8 (audition first): the grades of the two role voices it names.
    assert KOKORO_VOICE_CATALOGUE["am_liam"].grade == "D"
    assert KOKORO_VOICE_CATALOGUE["bm_lewis"].grade == "D+"


def test_c4_every_english_voice_is_apache_and_the_note_says_what_is_unknown() -> None:
    assert len(KOKORO_VOICE_CATALOGUE) == 28

    assert {row.license for row in KOKORO_VOICE_CATALOGUE.values()} == {"Apache-2.0"}
    assert "does not say which audio trained which voice" in KOKORO_LICENSE_NOTE
    assert "synthetic audio from closed TTS models" in KOKORO_LICENSE_NOTE
    assert "VOICES.md" in KOKORO_GRADE_NOTE


def test_c5_catalogue_is_read_only() -> None:
    row = KOKORO_VOICE_CATALOGUE["af_heart"]
    assert isinstance(row, KokoroVoiceInfo)
    assert row.grade == "A"

    with pytest.raises(TypeError):
        KOKORO_VOICE_CATALOGUE["af_heart"] = row  # type: ignore[index]
    with pytest.raises(dataclasses.FrozenInstanceError):
        row.grade = "F"  # type: ignore[misc]

    assert KOKORO_VOICE_CATALOGUE["af_heart"] is row
    assert row.grade == "A"


# --- the role-voice table -------------------------------------------------------------------


def test_k1_role_voices_are_the_built_in_table_by_default() -> None:
    config = KokoroTTSConfig()
    assert config.agent_voices == {}
    assert len(KOKORO_ROLE_VOICES) == 15

    assert kokoro_role_voices(config) == dict(KOKORO_ROLE_VOICES)


def test_k2_an_override_replaces_one_role_and_adds_another() -> None:
    config = KokoroTTSConfig(agent_voices={"counselor": "af_sky", "ensign": "am_echo"})
    assert KOKORO_ROLE_VOICES["counselor"] == "af_bella"
    assert "ensign" not in KOKORO_ROLE_VOICES

    table = kokoro_role_voices(config)

    assert table["counselor"] == "af_sky"
    assert table["ensign"] == "am_echo"
    others = {role: voice for role, voice in table.items() if role not in ("counselor", "ensign")}
    assert len(others) == 14
    assert others == {role: voice for role, voice in KOKORO_ROLE_VOICES.items() if role != "counselor"}


def test_k3_role_voices_agree_with_resolve_voice_for_every_role() -> None:
    plain = KokoroTTSConfig(voice="bf_alice")
    custom = KokoroTTSConfig(voice="bf_alice", agent_voices={"counselor": "af_sky", "ensign": "am_echo"})

    for config, size in ((plain, 15), (custom, 16)):
        table = kokoro_role_voices(config)
        assert len(table) == size  # the loop below proves nothing over an empty table
        backend = KokoroBackend(config)
        for role, voice in table.items():
            assert backend.resolve_voice(None, role) == voice
        assert "nobody" not in table
        assert backend.resolve_voice(None, "nobody") == config.voice == "bf_alice"


# --- the route ------------------------------------------------------------------------------


async def _get_voices(tts: TTSConfig | None = None) -> Response:
    """GET the voices route on the real router, over a real ``SystemConfig`` (S1's pattern)."""
    rt = SimpleNamespace(config=SystemConfig() if tts is None else SystemConfig(tts=tts))
    app = FastAPI()
    app.include_router(avatars_router_mod.router)
    app.dependency_overrides[get_runtime] = lambda: rt
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get("/api/avatars/tts/voices")


async def test_r1_kokoro_lists_the_catalogue_with_licences(monkeypatch: pytest.MonkeyPatch) -> None:
    enumerated: list[str] = []

    def _piper_enumeration(voices_dir: str) -> Path:
        enumerated.append(voices_dir)
        raise RuntimeError("the Piper enumeration ran")

    monkeypatch.setattr(avatars_router_mod, "resolve_voices_dir", _piper_enumeration)
    # The Piper path swallows an exception (BF-291), so a raise alone proves nothing: the record does.
    # Under Piper the record must fill, or the probe never watched the path it guards.
    under_piper = await _get_voices(TTSConfig(backend="piper"))
    assert under_piper.status_code == 200
    assert under_piper.json()["voices"] == []
    assert len(enumerated) == 1
    enumerated.clear()
    tts = TTSConfig(backend="kokoro")
    literal_ids = get_args(KokoroTTSConfig.model_fields["voice"].annotation)

    response = await _get_voices(tts)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "backend", "enabled", "current", "voices", "role_voices", "license_note", "grade_note",
    }
    assert body["backend"] == "kokoro"
    assert body["enabled"] is True
    assert len(body["voices"]) == 28
    assert [voice["name"] for voice in body["voices"]] == list(literal_ids)
    for voice in body["voices"]:
        assert set(voice) == {"name", "lang", "gender", "grade", "license"}
        assert voice["license"] == "Apache-2.0"
    assert body["voices"][0] == {
        "name": "af_heart", "lang": "en-US", "gender": "female", "grade": "A", "license": "Apache-2.0",
    }
    assert body["current"] == "af_heart"
    assert len(body["role_voices"]) == 15
    assert body["role_voices"] == kokoro_role_voices(tts.kokoro)
    assert body["license_note"] == KOKORO_LICENSE_NOTE
    assert body["grade_note"] == KOKORO_GRADE_NOTE
    assert enumerated == []  # no Piper enumeration under Kokoro


async def test_r2_kokoro_disabled_lists_nothing() -> None:
    response = await _get_voices(TTSConfig(enabled=False, backend="kokoro"))

    assert response.status_code == 200
    body = response.json()
    assert body["backend"] == "kokoro"  # the Kokoro branch answered, not the Piper one
    assert body["enabled"] is False
    assert body["current"] == "af_heart"
    assert body["voices"] == []
    assert body["role_voices"] == {}


async def test_r3_piper_answer_is_unchanged(tmp_path: Path) -> None:
    (tmp_path / "en_US-amy-medium.onnx").write_bytes(b"x" * (1024 * 1024))
    (tmp_path / "en_US-amy-medium.onnx.json").write_text("{}", encoding="utf-8")

    response = await _get_voices(
        TTSConfig(backend="piper", voice_model="en_US-amy-medium", voices_dir=str(tmp_path)),
    )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"backend", "current", "voices"}
    assert body["backend"] == "piper"
    assert body["current"] == "en_US-amy-medium"
    assert body["voices"] == [
        {"name": "en_US-amy-medium", "lang": "en_US", "voice": "amy", "quality": "medium", "size_mb": 1.0},
    ]


async def test_r4_browser_answer_is_unchanged() -> None:
    response = await _get_voices()

    assert response.status_code == 200
    body = response.json()
    assert body["backend"] == "browser"
    assert set(body) == {"backend", "current", "voices"}
    assert "license_note" not in body
    assert body["current"] == "en_US-amy-medium"
    assert isinstance(body["voices"], list)


async def test_x1_every_listed_voice_is_spoken_and_an_unlisted_name_is_ignored() -> None:
    tts = TTSConfig(backend="kokoro")

    response = await _get_voices(tts)

    assert response.status_code == 200
    listed = [voice["name"] for voice in response.json()["voices"]]
    assert len(listed) == 28
    backend = KokoroBackend(tts.kokoro)
    for name in listed:
        assert backend.resolve_voice(name, "counselor") == name
    for foreign in ("Microsoft Aria Online (Natural)", "en_US-amy-medium"):
        assert foreign not in listed
        assert backend.resolve_voice(foreign, "counselor") == "af_bella"


# --- the proposal prompt --------------------------------------------------------------------


class _MinimalAgent(CognitiveAgent):
    """Skips the heavy constructor and exercises the voice proposal only (as test_ad718a_propose_voice.py)."""

    def __init__(self, *, llm_client: object, runtime: object = None) -> None:
        self._llm_client = llm_client
        self._runtime = runtime
        self.instructions = "test agent"
        self.agent_type = "test"
        self.id = "agent-test"

    def _resolve_tier(self) -> str:
        return "standard"


async def _propose(runtime: object, voice_name: str = "Aria") -> tuple[str, VoiceProfile]:
    """Run ``propose_voice_profile`` over a stub LLM; return the system prompt it sent and the profile."""
    payload = {"voice_name": voice_name, "pitch": 1.05, "rate": 0.92, "volume": 0.85, "rationale": "warm"}
    client = MagicMock()
    client.complete = AsyncMock(return_value=LLMResponse(content=json.dumps(payload)))

    profile, _rationale = await _MinimalAgent(llm_client=client, runtime=runtime).propose_voice_profile()

    client.complete.assert_awaited_once()
    return client.complete.call_args.args[0].system_prompt, profile


def test_p1_no_catalogue_unless_kokoro_is_on() -> None:
    assert voice_catalogue_prompt(TTSConfig(backend="kokoro")) != ""  # the block exists to be withheld

    for tts in (None, TTSConfig(), TTSConfig(backend="piper"), TTSConfig(enabled=False, backend="kokoro")):
        assert voice_catalogue_prompt(tts) == ""


def test_p2_block_lists_every_id_once_and_marks_the_ship_voice() -> None:
    literal_ids = get_args(KokoroTTSConfig.model_fields["voice"].annotation)
    block = voice_catalogue_prompt(TTSConfig(backend="kokoro"))
    assert block != ""

    id_lines = [line for line in block.splitlines() if line.partition(": ")[0] in literal_ids]
    assert len(id_lines) == 28
    assert [line.partition(": ")[0] for line in id_lines] == list(literal_ids)  # each id once, in order
    assert "af_bella: female, US English, grade A-" in id_lines
    assert "bf_emma: female, British English, grade B-" in id_lines
    assert [line for line in id_lines if line.endswith("(the ship's voice)")] == [
        "af_heart: female, US English, grade A (the ship's voice)",
    ]
    assert len(block) < 2000

    custom = voice_catalogue_prompt(TTSConfig(backend="kokoro", kokoro=KokoroTTSConfig(voice="af_sky")))
    custom_lines = custom.splitlines()
    assert [line for line in custom_lines if line.endswith("(the ship's voice)")] == [
        "af_sky: female, US English, grade C- (the ship's voice)",
    ]
    assert "af_heart: female, US English, grade A" in custom_lines  # no longer marked


async def test_p3_proposal_prompt_appends_the_block_only_under_kokoro() -> None:
    piper = SimpleNamespace(config=SystemConfig(tts=TTSConfig(backend="piper")))
    kokoro = SimpleNamespace(config=SystemConfig(tts=TTSConfig(backend="kokoro")))

    without_runtime, _ = await _propose(None)
    under_piper, _ = await _propose(piper)
    under_kokoro, _ = await _propose(kokoro)

    assert without_runtime.startswith("You are designing your own voice.")  # the AD-718a prompt
    assert "Kokoro" not in without_runtime
    assert under_piper == without_runtime
    block = voice_catalogue_prompt(kokoro.config.tts)
    assert block != ""
    assert under_kokoro == without_runtime + block


async def test_p4_a_proposed_id_outside_the_catalogue_still_parses_under_kokoro() -> None:
    kokoro = SimpleNamespace(config=SystemConfig(tts=TTSConfig(backend="kokoro")))
    assert "Aria" not in KOKORO_VOICE_CATALOGUE

    prompt, profile = await _propose(kokoro, voice_name="Aria")

    assert "Kokoro" in prompt  # the catalogue block was in force
    assert profile.voice_name == "Aria"
