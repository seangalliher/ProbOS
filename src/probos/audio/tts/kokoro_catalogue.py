"""AD-738f (#1868) S2: the Kokoro voice catalogue the HXI picker and the AD-718a proposal prompt show.

One row per English voice of ``KokoroTTSConfig.voice`` (the ids ``KOKORO_VOICES`` sends), in the
``Literal``'s order; a test holds the two equal. Accent, gender and grade are hexgrad/Kokoro-82M
VOICES.md (https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md, read 2026-12-03). The grade
is the author's "estimate of the quality and quantity of its associated training data", copied
verbatim. ``license`` is the licence of the voice itself: each English voice is a file of the
Apache-2.0 Kokoro-82M release, and ``voices-v1.0.bin`` (kokoro-onnx release ``model-files-v1.0``)
packs those voices (THIRD_PARTY_LICENSES.md). The model card does not say which audio trained which
voice; ``KOKORO_LICENSE_NOTE`` says so instead of inventing a per-voice source.

Data only: standard library imports, no I/O.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

#: The licence of the Kokoro-82M weights and voices (hexgrad/Kokoro-82M, "License: apache-2.0").
KOKORO_LICENSE = "Apache-2.0"

#: What the picker shows beside the licence: what the model card says, and what it does not.
KOKORO_LICENSE_NOTE = (
    "Kokoro-82M's weights and voices are Apache-2.0 (hexgrad/Kokoro-82M). Its model card says it was "
    "trained on permissive and public-domain audio and on synthetic audio from closed TTS models; it "
    "does not say which audio trained which voice."
)

#: What a grade means (VOICES.md).
KOKORO_GRADE_NOTE = (
    "Grade: the model author's estimate of the quality and quantity of a voice's training data "
    "(VOICES.md), from A (best) to F."
)


@dataclass(frozen=True)
class KokoroVoiceInfo:
    """One catalogue row."""

    name: str
    lang: Literal["en-US", "en-GB"]
    gender: Literal["female", "male"]
    grade: str
    license: str

    def to_dict(self) -> dict[str, str]:
        """The route's wire shape for one voice."""
        return {
            "name": self.name, "lang": self.lang, "gender": self.gender,
            "grade": self.grade, "license": self.license,
        }


_US, _GB, _F, _M = "en-US", "en-GB", "female", "male"

#: The 28 English voices, in ``KokoroVoiceId``'s order.
KOKORO_VOICE_CATALOGUE: Mapping[str, KokoroVoiceInfo] = MappingProxyType({
    row.name: row for row in (
        KokoroVoiceInfo("af_heart", _US, _F, "A", KOKORO_LICENSE),
        KokoroVoiceInfo("af_alloy", _US, _F, "C", KOKORO_LICENSE),
        KokoroVoiceInfo("af_aoede", _US, _F, "C+", KOKORO_LICENSE),
        KokoroVoiceInfo("af_bella", _US, _F, "A-", KOKORO_LICENSE),
        KokoroVoiceInfo("af_jessica", _US, _F, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("af_kore", _US, _F, "C+", KOKORO_LICENSE),
        KokoroVoiceInfo("af_nicole", _US, _F, "B-", KOKORO_LICENSE),
        KokoroVoiceInfo("af_nova", _US, _F, "C", KOKORO_LICENSE),
        KokoroVoiceInfo("af_river", _US, _F, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("af_sarah", _US, _F, "C+", KOKORO_LICENSE),
        KokoroVoiceInfo("af_sky", _US, _F, "C-", KOKORO_LICENSE),
        KokoroVoiceInfo("am_adam", _US, _M, "F+", KOKORO_LICENSE),
        KokoroVoiceInfo("am_echo", _US, _M, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("am_eric", _US, _M, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("am_fenrir", _US, _M, "C+", KOKORO_LICENSE),
        KokoroVoiceInfo("am_liam", _US, _M, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("am_michael", _US, _M, "C+", KOKORO_LICENSE),
        KokoroVoiceInfo("am_onyx", _US, _M, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("am_puck", _US, _M, "C+", KOKORO_LICENSE),
        KokoroVoiceInfo("am_santa", _US, _M, "D-", KOKORO_LICENSE),
        KokoroVoiceInfo("bf_alice", _GB, _F, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("bf_emma", _GB, _F, "B-", KOKORO_LICENSE),
        KokoroVoiceInfo("bf_isabella", _GB, _F, "C", KOKORO_LICENSE),
        KokoroVoiceInfo("bf_lily", _GB, _F, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("bm_daniel", _GB, _M, "D", KOKORO_LICENSE),
        KokoroVoiceInfo("bm_fable", _GB, _M, "C", KOKORO_LICENSE),
        KokoroVoiceInfo("bm_george", _GB, _M, "C", KOKORO_LICENSE),
        KokoroVoiceInfo("bm_lewis", _GB, _M, "D+", KOKORO_LICENSE),
    )
})

__all__ = [
    "KOKORO_GRADE_NOTE",
    "KOKORO_LICENSE",
    "KOKORO_LICENSE_NOTE",
    "KOKORO_VOICE_CATALOGUE",
    "KokoroVoiceInfo",
]
