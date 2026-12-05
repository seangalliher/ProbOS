# AD-738f S2 (#1868): the Kokoro voice catalogue, the profile picker with licences, and the proposal prompt

**One line.** Under `tts.backend: kokoro`, `GET /api/avatars/tts/voices` lists the 28 Kokoro voices with gender, accent, grade and licence; the crew member's profile picker offers exactly those voices, says what the empty choice speaks and shows each voice's licence; and the AD-718a proposal prompt lists the same ids. Every other backend behaves as today.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 — refreshed against `70ba99d1` (`origin/main` `bad0887e` plus AD-1308 slice 2b): drift table, absence checks and inventory re-run; the mock migration is 52 files (was 44); D9's Bridge step is verify-only (1b shipped the corrected comment); F48 folded into 9.1; the browser spec follows 2b's spec shape. Changes listed in section 26.

| | |
|---|---|
| Issue | #1868 (AD-738f), open. S1 merged at `91cb8bfc` (contract `prompts/ad-738f-s1-per-agent-kokoro-voices.md`). S2a PR: `Refs #1868.` S2b PR completes the issue's Design (S1 + S2); the orchestrator closes #1868 after verifying the issue's acceptance, not by keyword. |
| Cut | **Two parts, one contract.** **Part A (S2a)**: backend only (catalogue module, role-voice table, route branch, proposal prompt, tests, licence record). Merges alone. **Part B (S2b)**: the client and the picker (`voice.ts`, `ProfileInfoTab.tsx`, test-mock migration, Vitest, an isolated browser spec). Needs Part A merged, and AD-1308 slice 2b merged (section 19). |
| Verified against | `70ba99d10a32b58ae188d816f747d4d51b0a3dc1` (2026-12-04) = `origin/main` `bad0887e7aadc40ad260f8c49207d5c8eb0dd696` (fetched 2026-12-04 20:50Z by the orchestrator) plus AD-1308 slice 2b (`a75d4172`, merge `62fe5240`, ledger `70ba99d1`), not yet on main. `git diff --stat be749176 HEAD` touches **no** Part A file and neither `voice.ts` nor the voice section of `ProfileInfoTab.tsx` (its only hunk is 2a's Escape handler at `:681-684`), so every Part A anchor and every 9.1-9.4 anchor holds byte for byte (section 14). Files "arriving with 2b" are present in this tree and not on main. |
| Numbering | No new number: AD-738f exists (roadmap row `docs/development/roadmap.md:826`). `ad_ceiling.py` not run (nothing allocated). No BF filed. Follow-ups: F44-F48 are filed in #2034 (body lines 143-159); the S2b build added F72 and F73 (section 23). |
| Line endings | Working copies are CRLF; the blocks below are LF. Match after normalising. Every SEARCH occurs once in its file. All new text is ASCII. |
| Estimated tests | Part A: 17 new Python (one new file), 0 changed. Part B: 16 new Vitest (two new files), 2 new Playwright (one new spec, one new config pair); **52** Vitest files migrated by a one-key rename (two of them also change the mocked value). 0 removed. Mutation rows: A 11, B 10 (the S2b build added X1 and X2 to 12B at M5; section 26). |
| Restart | Part A is Python: it takes effect on the vessel only after the Captain restarts it, and only where `tts.backend` is `kokoro`. Part B is UI: it takes effect when the Captain rebuilds `ui/dist`. Nothing changes for a vessel whose `tts.backend` is not `kokoro`. |

---

## 1. Problem (anchors read at `be749176`; re-read unchanged at `70ba99d1`)

| Where | What it does today | Effect |
|---|---|---|
| `routers/avatars.py:121-179` `tts_voices` | Reads `tts.backend` (`:137`), then always enumerates Piper files under `tts.voices_dir` (`:144-169`) and returns `{backend, current, voices}` | Under Kokoro the answer names `kokoro` but lists Piper files (or none) |
| `ui/src/audio/voice.ts:1266-1281` `getServerPiperVoices` | Returns `null` unless `data.backend === 'piper'` (`:1272`) | Under Kokoro the profile picker falls back to browser voices |
| `ui/src/components/profile/ProfileInfoTab.tsx:86-105` | One GET on mount (`:92`); Piper list or `getAvailableVoices()` | A Captain cannot pick a per-agent Kokoro voice from the HXI |
| `ProfileInfoTab.tsx:394` | Empty choice labelled `(global default)` | Under Kokoro the empty choice speaks the **role's** voice (`kokoro_backend.py:96-114`), so the label is false |
| `kokoro_backend.py:96-114` `resolve_voice` | A catalogue id in `voice_name` wins; else `agent_voices`, built-in table, ship voice | The per-agent path exists; nothing lists the ids |
| `cognitive_agent.py:7547-7570` (the AD-718a system prompt) | Describes `voice_name` as "exact SpeechSynthesisVoice.name ... or empty string for global default" | A crew member under Kokoro proposes a browser name, which Kokoro ignores |
| `voice/proposal.py:34` | `voice_name` is a free string | Unchanged by design (S1: every backend ignores an id it does not know) |
| Roadmap row 826 | "UI selector with license display" | No licence data exists for any Kokoro voice (section 15, A3) |

## 2. Solution

Kokoro's voices are a fixed list already in code (`KokoroVoiceId`, `experience.py:626-633`; `KOKORO_VOICES`, `kokoro_backend.py:38`). S2 adds one data module beside it with each voice's VOICES.md row and licence, lets the existing route answer from it when the backend is `kokoro`, teaches the existing client call to read that answer, and lets the existing per-agent picker show it. The proposal prompt appends the same list under Kokoro. No config field, no new route, no new request.

Heavier designs rejected:

| Rejected | What it would add | Why not needed |
|---|---|---|
| A new route (`/tts/kokoro/voices`) | A second endpoint and a second client call | The existing route is already "the server's voice list" for the picker (BF-291); one branch keeps one GET |
| 404 or empty list for non-Kokoro backends | A changed answer for Piper and browser | Off is off: the BF-291 answer stays byte for byte (D1) |
| Licence in config | A user-editable fact | A licence is a property of the release, not a preference; data + a test |
| Reading `voices-v1.0.bin` to list installed voices | File I/O and a parser for a numpy archive | The 28 ids are fixed by the `Literal`; the worker ignores nothing it was sent from that list |
| A per-option audio preview | A synthesis request per hover or focus | The existing **Test** button already auditions the chosen voice through `POST /api/avatars/tts` (D4) |
| A role-level picker (`agent_voices` in Settings) | A config-write path from the HXI | S1's gap is per agent (D6); role overrides stay in config (D5) |
| Validating `voice_name` against the catalogue in the parser | A backend-dependent parser | S1 keeps the parser free and every backend ignoring unknown ids; the picker marks them instead (D7) |
| Converting the profile's voice section to 1a/1b primitives (`Field`, `useField`) | A dependency on AD-1202 and a wider diff | The profile is not an AD-1202 converted area (the guard `convertedAreas.guard.test.ts:42-54` scans Bridge files only); its conversion belongs to a later AD-1202 slice (F36) |

## 3. Decisions (decided by the Architect; recorded on #1868; the Captain can overrule)

| # | Decision | Reason |
|---|---|---|
| D1 | **Route shape.** Same route, new branch first: when `tts.backend == "kokoro"` the answer is `{"backend": "kokoro", "enabled": bool, "current": <tts.kokoro.voice>, "voices": [{"name","lang","gender","grade","license"} x28 in Literal order], "role_voices": {role: voice}, "license_note": str, "grade_note": str}`. With `tts.enabled` false: `voices: []`, `role_voices: {}`. **Any other backend: today's answer, byte for byte** (`{backend, current, voices}` from the Piper enumeration). No 404. | The route is shared with Piper and the browser fallback; its client already reads "backend is not mine" as "no server list". A disabled server speaks nothing, so it lists nothing. |
| D2 | **Licence data.** A new data-only module `src/probos/audio/tts/kokoro_catalogue.py`: one frozen row per voice (`name`, `lang`, `gender`, `grade`, `license`), tested equal (ids and order) to `KokoroVoiceId`. Every English voice's `license` is `"Apache-2.0"`: each is a file of the Apache-2.0 hexgrad/Kokoro-82M release, and `voices-v1.0.bin` packs those voices (THIRD_PARTY_LICENSES.md:203). **What cannot be established**, stated, not invented: the model card says training used "permissive/non-copyrighted audio" (public domain, Apache/MIT-licensed audio) and "synthetic audio generated by closed TTS models from large providers", and does not say which audio trained which voice. That sentence ships as `KOKORO_LICENSE_NOTE` and the picker shows it. Grades are VOICES.md's, verbatim (read 2026-12-03); `af_heart`'s blank target-quality and duration cells are not filled in (only the grade is carried). | No invented licence, no invented grade, no invented provenance. Per-row licence keeps a future non-English voice (VOICES.md lists CC BY sources for Japanese and French) honest without a schema change. |
| D3 | **Display.** In the profile's Voice section, Kokoro only: options `af_bella (female, US English, grade A-)`, the ship's voice suffixed `, ship's voice`; the empty choice `Role voice (af_bella)` when the agent's `agentType` has a role voice, else `Ship's voice (af_heart)`; a details block under the select (its `aria-describedby`) with `Kokoro voice <id>. License: Apache-2.0. Grade <g>.`, the grade note and the licence note. A stored `voice_name` not in the catalogue appears as its own option `<name> (not a Kokoro voice)`, selected, and the details say `<name> is not a Kokoro voice: Kokoro ignores it and speaks <role or ship voice>.` A proposal preview naming a non-catalogue id shows ` (not a Kokoro voice; ignored)` beside it. Under Piper or browser: **no visible or DOM change** (no details block, no `aria-describedby`, `(global default)` as today). | The picker shows only voices the running backend speaks and says what the empty choice really speaks. The empty-choice label is the one dishonest string today under Kokoro. |
| D4 | **Preview: no new preview.** The existing **Test** button (`ProfileInfoTab.tsx:504-520`, `speakResponse('This is how I sound.', currentProfile, agent.id)` at `:506`) already sends `voice_name` and `agent_id` to `POST /api/avatars/tts` (`voice.ts:810-817`): one synthesis per click, none on `browser` (the status probe gates the POST). Part B's browser spec proves the chosen id travels. | A per-option preview multiplies synthesis cost on a CPU backend for no new capability. |
| D5 | **Per agent only.** The picker writes the agent's `voice_name` through the existing PUT. `tts.kokoro.agent_voices` stays config-only. The route exposes the resolved `role_voices` read-only so the empty choice can be labelled. | S1 D6's stated limit (two agents of one role share a voice) is per agent; a role-level HXI control is a config-write surface with its own review (F47). |
| D6 | **"No request on browser."** Today the profile already makes **one** `GET /api/avatars/tts/voices` on mount on every backend (`ProfileInfoTab.tsx:92`, unconditional). S2 keeps that one GET (it is how the picker learns the backend) and adds none; on `browser` the Test button still makes no `POST /api/avatars/tts`. The request's "no request is made on browser" is read as "no new request". | Measured from source, not assumed; the issue's acceptance 4 ("zero HTTP on browser") is about the POST. |
| D7 | **Proposal prompt.** Under `tts.enabled` and `backend == "kokoro"` only, the system prompt gains a block: "This vessel speaks through Kokoro, so voice_name is not a SpeechSynthesisVoice name here: choose one id from the list below, or an empty string to keep the voice your role already has. Any other name is ignored. The grade is the model author's estimate of the voice's training data, from A (best) to F." then 28 lines `af_bella: female, US English, grade A-`, the ship's voice marked ` (the ship's voice)`. Any other backend: the prompt is byte-identical to today. Size: under 2,000 characters (about 400 input tokens) on a Captain-triggered call with `max_tokens=512` output (`cognitive_agent.py:7600`), so cost is negligible. The parser is unchanged. | A crew member can propose a real id; the grade is shown so the choice is informed, and the Captain approves. |
| D8 | **One client call, renamed.** `getServerPiperVoices` becomes `getServerVoiceCatalogue(): Promise<ServerVoiceCatalogue | null>` (a discriminated union, piper or kokoro). Its only production caller is `ProfileInfoTab` (section 15, A1). Every test mock key `getServerPiperVoices` is renamed (**52 files** at `70ba99d1`; 44 at `be749176`); acceptance is `getServerPiperVoices` absent from `ui/src`. | Adding a second export would make every factory mock that lacks it throw when `ProfileInfoTab` renders (Vitest throws on a missing mocked export); a rename keeps each factory's key count and makes the migration checkable by one grep. It also keeps `scripts/wave-close-precheck.ps1`'s mock-parity count unchanged (`:169-205`). **New since the draft:** 7 of the 52 files spread `importOriginal()` and override the key (section 10B.3); in those a missed rename would not throw, it would silently call the real function, so the `rg` acceptance is the only check that catches it there, and it is mandatory. |
| D9 | **Not the Bridge control.** 1b's D21 select (`BridgeEnvironment.tsx:164-173`) sets the **browser** voice (`setPreferredVoiceName`, `localStorage hxi_voice_name`), read only by browser speech (`voice.ts:1182-1186`). A Kokoro id there would match no browser voice. S2 leaves that select unchanged. **Premise re-checked 2026-12-04:** 1b was amended before it built (1b section 25a) and merged with the corrected comment already in place (`BridgeEnvironment.tsx:51`: `// The browser's voice for browser speech (findPreferredVoice). Server voices (Piper, Kokoro) are chosen per crew member in the profile (AD-738f S2 D9).`); the old marker `AD-738f S2 replaces this source` is absent from `ui/src` (section 15, A9). So the decision holds and 9.6's Bridge step is verify-only: S2b edits nothing in `BridgeEnvironment.tsx`. | The per-agent server voice and the browser voice are different settings; mixing them would break browser fallback. |
| D10 | **The PUT's language reset** (issue "Not examined"): confirmed by reading: `SetVoiceProfileRequest` has no `language` (`api_models.py:335-347`) and the PUT builds `VoiceProfile` without it (`routers/agents.py:461-467`), so it resets `language` to `"en"` (`crew_profile.py:127`). S2 does not change the PUT or its body; the picker's PUT is today's `persistVoiceProfile` (`ProfileInfoTab.tsx:116-136`). Filed as F44 in #2034, not fixed here. | Separate wire-contract change with its own consumers. Kokoro is English-only, so no S2 path depends on `language`. |

Nothing here needs the Captain: no control weakened, no authority changed, no recorded Captain decision reversed (the Captain's 2026-11-27 direction "local first" holds), no new dependency.

## 3a. License posture (unchanged by this revision)

- **What S2 states.** Each English Kokoro voice is `Apache-2.0` (a file of the hexgrad/Kokoro-82M release; `THIRD_PARTY_LICENSES.md:201` "weights, Apache-2.0", `:203` `voices-v1.0.bin` from `model-files-v1.0`). What the model card does **not** say (which training audio made which voice) ships as `KOKORO_LICENSE_NOTE` and is shown, not filled in (D2). Grades are VOICES.md's, verbatim.
- **What S2 does not touch.** The GPL boundary of AD-738g (`THIRD_PARTY_LICENSES.md:204`, "License posture (policy above)": phonemizer and espeak-ng run only in the operator-installed worker's own venv, never imported into ProbOS) and `kokoro_backend.py:9-13`. `kokoro_catalogue.py` is data with standard-library imports only; it imports no Kokoro package. No new package, no new licence.
- **Record.** Part A adds one `Voices (AD-738f S2)` bullet to the Kokoro section after the License posture bullet (section 17); the License posture bullet itself is not edited.
- **Not claimed.** Whether audio synthesised by closed providers carries their terms into a model is a legal question the picker does not answer; it states the fact (section 24, blind spot f). Piper per-voice licences are F46.

---

# PART A (S2a): the backend

## 4A. Files

| File | Change |
|---|---|
| `src/probos/audio/tts/kokoro_catalogue.py` | **New**, data only (section 5A.1) |
| `src/probos/audio/tts/kokoro_backend.py` | Add `kokoro_role_voices` after `KOKORO_ROLE_VOICES` (5A.2) |
| `src/probos/routers/avatars.py` | Kokoro branch in `tts_voices` + helper `_kokoro_voices` (5A.3) |
| `src/probos/voice/proposal.py` | Add `voice_catalogue_prompt` (5A.4) |
| `src/probos/cognitive/cognitive_agent.py` | Append the block in `propose_voice_profile` (5A.5) |
| `src/probos/crew_profile.py` | Docstring only: `voice_name` is also a server voice id (5A.6) |
| `tests/test_ad738f_s2_voice_catalogue.py` | **New**, 17 tests (6A) |
| `THIRD_PARTY_LICENSES.md`, `docs/research/reference-projects.md`, `PROGRESS.md`, `DECISIONS.md` | Tracking (section 17) |

Not touched: `config/system.yaml`, any config model, `SetVoiceProfileRequest`, the PUT, `voice/proposal.py`'s parser, `resolve_voice`'s body, any UI file.

## 5A. Implementation sections

### 5A.1 (M1) `kokoro_catalogue.py` (new, full file)

```python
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
```

### 5A.2 (M1) `kokoro_backend.py`: `kokoro_role_voices`

SEARCH (`:68-73`):
```python
    "operations_officer": "bm_fable",
    "training_officer": "am_liam",
})


def kokoro_speed(base: float, emotion: str | None) -> float:
```
REPLACE:
```python
    "operations_officer": "bm_fable",
    "training_officer": "am_liam",
})


def kokoro_role_voices(config: KokoroTTSConfig) -> dict[str, str]:
    """AD-738f S2 (#1868): each role's voice when no per-call ``voice_name`` applies.

    ``resolve_voice``'s steps 2 and 3 as a table: the Captain's ``agent_voices`` over the built-in
    ``KOKORO_ROLE_VOICES`` (a role only the Captain names is included). A role in neither speaks
    ``config.voice`` (step 4), which callers report separately. A test holds this equal to
    ``resolve_voice(None, role)`` for every role.
    """
    return {**KOKORO_ROLE_VOICES, **config.agent_voices}


def kokoro_speed(base: float, emotion: str | None) -> float:
```

### 5A.3 (M2) `routers/avatars.py`: the Kokoro branch

SEARCH (`:133-138`):
```python
    Voice names follow the Piper convention
    ``<lang_country>-<voice>-<quality>`` (e.g. ``en_US-amy-medium``).
    """
    cfg = getattr(runtime.config, "tts", None)
    backend = str(getattr(cfg, "backend", "browser")) if cfg is not None else "browser"
    current = str(getattr(cfg, "voice_model", "")) if cfg is not None else ""
```
REPLACE:
```python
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
```

SEARCH (`:175-182`):
```python
    return {
        "backend": backend,
        "current": current,
        "voices": voices,
    }


@router.post("/tts")
```
REPLACE:
```python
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
```

### 5A.4 (M3) `voice/proposal.py`: `voice_catalogue_prompt`

SEARCH (`:17-25`):
```python
from __future__ import annotations

import re
from typing import Any

import yaml

from probos.crew_profile import VoiceProfile
```
REPLACE:
```python
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

import yaml

from probos.crew_profile import VoiceProfile

if TYPE_CHECKING:
    from probos.config import TTSConfig
```

SEARCH (`:146-152`):
```python
    return profile, rationale


__all__ = [
    "VoiceProposalError",
    "parse_voice_proposal",
]
```
REPLACE:
```python
    return profile, rationale


def voice_catalogue_prompt(tts: TTSConfig | None) -> str:
    """AD-738f S2 (#1868): the lines the proposal prompt appends under Kokoro, or ``""``.

    Only when ``tts.enabled`` and ``tts.backend == "kokoro"``; any other backend keeps today's prompt
    byte for byte. The parser above still accepts any string: a backend ignores an id it does not know
    (S1), and the HXI marks one (S2b).
    """
    if tts is None or not tts.enabled or tts.backend != "kokoro":
        return ""
    from probos.audio.tts.kokoro_catalogue import KOKORO_VOICE_CATALOGUE

    ship = tts.kokoro.voice
    lines = [
        "",
        "This vessel speaks through Kokoro, so voice_name is not a SpeechSynthesisVoice name here: "
        "choose one id from the list below, or an empty string to keep the voice your role already "
        "has. Any other name is ignored. The grade is the model author's estimate of the voice's "
        "training data, from A (best) to F.",
    ]
    for info in KOKORO_VOICE_CATALOGUE.values():
        accent = "British" if info.lang == "en-GB" else "US"
        mark = " (the ship's voice)" if info.name == ship else ""
        lines.append(f"{info.name}: {info.gender}, {accent} English, grade {info.grade}{mark}")
    return "\n".join(lines) + "\n"


__all__ = [
    "VoiceProposalError",
    "parse_voice_proposal",
    "voice_catalogue_prompt",
]
```
Also extend the module docstring's first line: `"""AD-718a: hardened parser for agent-authored voice proposals (and, AD-738f S2, the Kokoro catalogue block for the proposal prompt).`

### 5A.5 (M3) `cognitive_agent.py`: append the block

SEARCH (`:7491-7495`):
```python
        from probos.crew_profile import VoiceProfile
        from probos.voice.proposal import (
            VoiceProposalError,
            parse_voice_proposal,
        )
```
REPLACE:
```python
        from probos.config import TTSConfig
        from probos.crew_profile import VoiceProfile
        from probos.voice.proposal import (
            VoiceProposalError,
            parse_voice_proposal,
            voice_catalogue_prompt,
        )
```

SEARCH (`:7567-7572`):
```python
            "Example: {\"voice_name\": \"\", \"pitch\": 0.95, \"rate\": 0.9, "
            "\"volume\": 0.8, \"wake_phrase\": \"Ezri\", "
            "\"rationale\": \"warm and measured\"}\n"
        )

        user_message_parts = [
```
REPLACE:
```python
            "Example: {\"voice_name\": \"\", \"pitch\": 0.95, \"rate\": 0.9, "
            "\"volume\": 0.8, \"wake_phrase\": \"Ezri\", "
            "\"rationale\": \"warm and measured\"}\n"
        )
        # AD-738f S2 (#1868): under Kokoro, list the voices this vessel can speak.
        tts_config = getattr(getattr(runtime, "config", None), "tts", None)
        system_prompt += voice_catalogue_prompt(
            tts_config if isinstance(tts_config, TTSConfig) else None,
        )

        user_message_parts = [
```
`runtime` is the local bound at `:7520`. The `isinstance` is the trust boundary (a `MagicMock` runtime in a test yields no block), not a guard on an API this prompt defines. `VoiceProfile` stays imported as before (unused-import status unchanged).

### 5A.6 (M3) `crew_profile.py`: docstring only

SEARCH (`:106-111`):
```python
    `voice_name` is the exact `SpeechSynthesisVoice.name` to prefer. The browser
    voice catalogue is OS- and browser-specific, so `voice_name` is best-effort:
    if it is empty or not present on the user's machine, the HXI falls back to
    the global default voice (``localStorage("hxi_voice_name")``) and applies
    the pitch/rate/volume below to that voice.
    """
```
REPLACE:
```python
    `voice_name` is the exact `SpeechSynthesisVoice.name` to prefer. The browser
    voice catalogue is OS- and browser-specific, so `voice_name` is best-effort:
    if it is empty or not present on the user's machine, the HXI falls back to
    the global default voice (``localStorage("hxi_voice_name")``) and applies
    the pitch/rate/volume below to that voice. Under a server backend it is that
    backend's voice id (a Piper model name, BF-291; a Kokoro id, AD-738f), and a
    backend ignores a name it does not know.
    """
```

## 6A. Python tests: `tests/test_ad738f_s2_voice_catalogue.py` (new, 17)

Route cases use S1's pattern (`test_ad738f_per_agent_voices.py:274-281`): `app = FastAPI(); app.include_router(avatars_router_mod.router); app.dependency_overrides[get_runtime] = lambda: rt`, `rt = SimpleNamespace(config=SystemConfig(tts=TTSConfig(...)))`, `httpx.AsyncClient(transport=ASGITransport(app))`. The grade table in c3 is a literal dict typed from VOICES.md, not derived from the module.

| ID | Name | Asserts |
|---|---|---|
| c1 | `test_c1_catalogue_ids_and_order_equal_the_kokoro_voice_literal` | `tuple(KOKORO_VOICE_CATALOGUE) == get_args(KokoroTTSConfig.model_fields["voice"].annotation)`; `set(...) == KOKORO_VOICES`; 28 |
| c2 | `test_c2_each_row_agrees_with_its_id_prefix` | `a`->`en-US`, `b`->`en-GB`; second letter `f`->`female`, `m`->`male`; key == `row.name` |
| c3 | `test_c3_grades_are_voices_md_read_2026_12_03` | Equality with the 28-entry literal dict; `am_liam` `D`, `bm_lewis` `D+` (S1 D8) |
| c4 | `test_c4_every_english_voice_is_apache_and_the_note_says_what_is_unknown` | All `license == "Apache-2.0"`; `KOKORO_LICENSE_NOTE` contains `"does not say which audio trained which voice"` and `"synthetic audio from closed TTS models"`; `KOKORO_GRADE_NOTE` contains `"VOICES.md"` |
| c5 | `test_c5_catalogue_is_read_only` | Item assignment raises `TypeError`; setting a row field raises `dataclasses.FrozenInstanceError` |
| k1 | `test_k1_role_voices_are_the_built_in_table_by_default` | `kokoro_role_voices(KokoroTTSConfig()) == dict(KOKORO_ROLE_VOICES)` |
| k2 | `test_k2_an_override_replaces_one_role_and_adds_another` | `agent_voices={"counselor": "af_sky", "ensign": "am_echo"}`: counselor `af_sky`, ensign `am_echo`, the other 14 unchanged |
| k3 | `test_k3_role_voices_agree_with_resolve_voice_for_every_role` | With and without k2's overrides: for every key, `KokoroBackend(cfg).resolve_voice(None, role) == table[role]`; an unknown role is absent and resolves to `cfg.voice` |
| r1 | `test_r1_kokoro_lists_the_catalogue_with_licences` | Backend `kokoro`, enabled: status 200; keys exactly `{backend, enabled, current, voices, role_voices, license_note, grade_note}`; 28 voices in c1's order, each keys exactly `{name, lang, gender, grade, license}`; `current == "af_heart"`; `role_voices == kokoro_role_voices(cfg)`; with `avatars_router_mod.resolve_voices_dir` monkeypatched to raise, still 200 (no Piper enumeration under Kokoro) |
| r2 | `test_r2_kokoro_disabled_lists_nothing` | `TTSConfig(enabled=False, backend="kokoro")`: `enabled is False`, `voices == []`, `role_voices == {}` |
| r3 | `test_r3_piper_answer_is_unchanged` | Backend `piper`, a temp `voices_dir` with one pair: keys exactly `{backend, current, voices}`; entry as BF-291 parses it |
| r4 | `test_r4_browser_answer_is_unchanged` | Default `SystemConfig()`: keys exactly `{backend, current, voices}`, `backend == "browser"`, no `license_note` |
| x1 | `test_x1_every_listed_voice_is_spoken_and_an_unlisted_name_is_ignored` | The seam: GET the route (kokoro), then for each listed name `KokoroBackend(cfg.tts.kokoro).resolve_voice(name, "counselor") == name`; `"Microsoft Aria Online (Natural)"` and `"en_US-amy-medium"` resolve to `"af_bella"` |
| p1 | `test_p1_no_catalogue_unless_kokoro_is_on` | `voice_catalogue_prompt(None)`, browser, piper, kokoro disabled: all `""` |
| p2 | `test_p2_block_lists_every_id_once_and_marks_the_ship_voice` | 28 lines starting `<id>: `, each id once, in order; `af_heart` line ends `(the ship's voice)`; with `KokoroTTSConfig(voice="af_sky")` that line is marked instead and `af_heart`'s is not; `len(block) < 2000` |
| p3 | `test_p3_proposal_prompt_appends_the_block_only_under_kokoro` | `_MinimalAgent` as in `test_ad718a_propose_voice.py:29-54`, capturing `LLMRequest.system_prompt` from `client.complete`'s call: runtime `None` and a piper `SystemConfig` runtime give equal prompts without `"Kokoro"`; a kokoro runtime gives exactly that prompt plus `voice_catalogue_prompt(cfg.tts)` |
| p4 | `test_p4_a_proposed_id_outside_the_catalogue_still_parses_under_kokoro` | Kokoro runtime, LLM returns `voice_name: "Aria"`: `propose_voice_profile` returns it (parser unchanged) |

## 7A. Milestones and focused gates

All Python runs: `d:/ProbOS/.venv/Scripts/pytest.exe <files> -n 0 -q` from the build worktree, and only when the orchestrator says the host is free for tests (the 2b gate held it on 2026-12-04).

| M | Content | Focused gate |
|---|---|---|
| M0 | Drift check (section 13A). No edits. | none |
| M1 | 5A.1, 5A.2; tests c1-c5, k1-k3 | the new file `-k "c or k"` + `tests/test_ad738f_per_agent_voices.py tests/test_ad738g_kokoro_voice.py` |
| M2 | 5A.3; tests r1-r4, x1 | the new file + `tests/test_bf291_piper_voice_catalog.py tests/test_ad738f_per_agent_voices.py` |
| M3 | 5A.4-5A.6; tests p1-p4 | the new file + `tests/test_ad718a_propose_voice.py tests/test_ad718a_voice_proposal_parser.py tests/test_ad718c_wake_phrase.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py` |
| M4 | Tracking (section 17) | `git diff --stat` shows only section 4A's files |

Commit per milestone (`Refs #1868.`), explicit paths, never `git add -A`.

## 8A. Mutation table (Part A; run once on the M3 tree; campaign of record)

| ID | Mutant | Must fail |
|---|---|---|
| A1 | Drop the `am_santa` row | c1 |
| A2 | `am_liam` grade `D` -> `C` | c3 |
| A3 | One row's license `"Apache-2.0"` -> `"MIT"` | c4 |
| A4 | Delete the `if cfg is not None and backend == "kokoro"` branch | r1, x1 |
| A5 | `_kokoro_voices` ignores `enabled` (always lists) | r2 |
| A6 | Branch on `backend in ("kokoro", "piper")` | r3 |
| A7 | `kokoro_role_voices` returns `{**config.agent_voices, **KOKORO_ROLE_VOICES}` | k2, k3 |
| A8 | `voice_catalogue_prompt` drops the `tts.enabled` check | p1 |
| A9 | The ship mark compares to `"af_heart"` instead of `tts.kokoro.voice` | p2 |
| A10 | `cognitive_agent` does not append the block | p3 |
| A11 | `cognitive_agent` appends the block for every backend (no `isinstance`/backend gate in the helper) | p3 |

Record base tree and each mutated file's sha256; a Builder whose files match does not repeat it.

**Campaign of record (2026-12-04, S2a).** Run on a detached worktree of the code commit `805d7b0c53bb2e25957467e2064f5acc5f923ec7`, tree `ef68cde1f7f6eae8ea8a9040ea5ff7fef61730ba`, the tree the code review found READY (the commits after it change only documents and the generated ledger). Each row is one mutant made of one exact-string edit (each `old` text occurs once in the committed blob), applied to that tree, run once with `pytest tests/test_ad738f_s2_voice_catalogue.py -n 0 -q -p no:randomly` (the unmutated baseline passed all 17 tests), and then restored and hash-verified against the committed blob: 0 restore failures, and the worktree was clean afterwards. The harness first checked that `probos` imports from that worktree. A row counts as killed only when the run fails and every test the table names is among the failures. All 11 rows were killed. The table below lists every test that failed in each row; the extra ones are the same defect seen by a neighbouring case (for A6, r1's Piper control now gets the Kokoro answer and r3 sees the Kokoro keys in the Piper answer). Three mutants are built as follows: A3 replaces the licence argument of the `af_alloy` row (every row passes the `KOKORO_LICENSE` constant); A4 deletes the branch's two lines; A11 removes `or tts.backend != "kokoro"` from the guard of `voice_catalogue_prompt`, because the block's backend gate is in that helper and `cognitive_agent` appends what it returns.

| ID | Failed in the run |
|---|---|
| A1 | c1, c2, c3, c4, p2, r1, x1 |
| A2 | c3 |
| A3 | c4, r1 |
| A4 | r1, r2, x1 |
| A5 | r2 |
| A6 | r1, r3 |
| A7 | k2, k3 |
| A8 | p1 |
| A9 | p2 |
| A10 | p3, p4 |
| A11 | p1, p3 |

**The mutated files**, at `805d7b0c` (the git blob id and the SHA-256 of the committed content, `git cat-file blob 805d7b0c:<path>`).

| File | git blob | sha256 | Rows |
|---|---|---|---|
| `src/probos/audio/tts/kokoro_backend.py` | `8075e8523a6f88ef5ea363b779c420a4762d5f50` | `0ea1205afe38b2b2680d81745f198558e9c782effd639c5b0d2df330fa9f3e1b` | A7 |
| `src/probos/audio/tts/kokoro_catalogue.py` | `f8e927b4701403476465a34daabe4b335d306b14` | `42addaba5371d84106999e60cf01e6744b0919e26015b907e03b77654b09a213` | A1, A2, A3 |
| `src/probos/cognitive/cognitive_agent.py` | `953e71c5167e9d55a02026470c5bcb1026f3e04e` | `03260aee052b595307e341c0d0c58680d43afb16698c02a8eaeecaa7573428cd` | A10 |
| `src/probos/routers/avatars.py` | `df2bbc6889ebafd81e20111676e388d8dfe1fca7` | `9c6f3ba3d0a0bb4cefb85adcd232332ad799c2acd87e61b58dd41d6af857a85f` | A4, A5, A6 |
| `src/probos/voice/proposal.py` | `392fac64b14bc778e9aeadcf47a663737738f7bf` | `4e6da38338187584979bc1fd79dcdf8dab2e660c3ab6c75863085085ef53a199` | A8, A9, A11 |

The row logs, the harness, the spec and its result are on the lane's host, not in the repository; #1868 comment 7427444694 lists them with their size and SHA-256.

---

# PART B (S2b): the client and the picker

Requires Part A merged and AD-1308 slice 2b merged (M0 checks both). Uses no AD-1202 primitive; touches no 1b file except the 52-file mock rename (9.6 is verify-only).

## 4B. Files

| File | Change |
|---|---|
| `ui/src/audio/voice.ts` | `getServerPiperVoices` -> `getServerVoiceCatalogue` + types (9.1); the `:798-800` comment (9.1b, closes F48) |
| `ui/src/components/profile/ProfileInfoTab.tsx` | The Kokoro picker (9.2-9.4) |
| 52 test files (section 10B.3) | Mock key rename; two value changes |
| `ui/src/audio/__tests__/voice.catalogue.ad738f.test.ts` | **New**, 7 tests |
| `ui/src/components/profile/__tests__/ProfileInfoTab.kokoroCatalogue.ad738f.test.tsx` | **New**, 9 tests |
| `ui/e2e/ad738f-voice-picker.spec.ts`, `ui/playwright.ad738f.config.ts`, `ui/vite.ad738f.config.ts` | **New**, isolated browser pair, port **5201** |
| `src/probos/audio/tts/kokoro_backend.py` | Docstring only in `resolve_voice` (9.6) |
| `PROGRESS.md`, `DECISIONS.md` | Tracking |

`ui/src/components/bridge/BridgeEnvironment.tsx` is **not** edited (9.6 verifies its comment only).

## 9B. Implementation sections

### 9.1 (M1) `voice.ts`

Replace `:1254-1281` (the `/** BF-291 / AD-738f: enumerate ...` comment through the end of `getServerPiperVoices`) with:

```ts
/** BF-291 / AD-738f: one installed Piper voice from GET /api/avatars/tts/voices. */
export interface PiperVoiceEntry {
  name: string;
  lang: string;
  voice: string;
  quality: string;
  size_mb: number;
}

/** AD-738f S2 (#1868): one Kokoro voice the server can speak, with its licence. */
export interface KokoroVoiceEntry {
  name: string;
  lang: string;
  gender: 'female' | 'male';
  grade: string;
  license: string;
}

/** AD-738f S2 (#1868): the server's voice list for the profile picker. `null` when the server
 *  offers none the picker can use: a backend other than `piper` or `kokoro`, Kokoro with server
 *  TTS off or with no valid voice, a Piper answer that lists no voice, a failed request, or an
 *  answer that cannot be read as an object; the picker then lists browser voices. A Piper answer
 *  is BF-291's, as before: it does not depend on `enabled`, and a list of only nameless entries
 *  is an empty list, not `null`. */
export type ServerVoiceCatalogue =
  | { backend: 'piper'; voices: PiperVoiceEntry[] }
  | {
      backend: 'kokoro';
      voices: KokoroVoiceEntry[];
      current: string;
      roleVoices: Record<string, string>;
      licenseNote: string;
      gradeNote: string;
    };

const KOKORO_VOICE_ID = /^[ab][fm]_[a-z]+$/;

function _isKokoroEntry(v: unknown): v is KokoroVoiceEntry {
  if (typeof v !== 'object' || v === null) return false;
  const e = v as Record<string, unknown>;
  return typeof e.name === 'string' && KOKORO_VOICE_ID.test(e.name)
    && (e.lang === 'en-US' || e.lang === 'en-GB')
    && (e.gender === 'female' || e.gender === 'male')
    && typeof e.grade === 'string' && /^[A-F][+-]?$/.test(e.grade)
    && typeof e.license === 'string' && e.license.length > 0 && e.license.length <= 64;
}

function _catalogueNote(v: unknown): string {
  return typeof v === 'string' && v.length <= 600 ? v : '';
}

/** BF-291 / AD-738f S2: one GET of the server's voice list (as before S2). Tier-2
 *  log-and-degrade: never throws. Piper's branch is BF-291's unchanged. */
export async function getServerVoiceCatalogue(): Promise<ServerVoiceCatalogue | null> {
  if (typeof fetch !== 'function') return null;
  try {
    const resp = await fetch('/api/avatars/tts/voices', { method: 'GET' });
    if (!resp.ok) return null;
    const data = await resp.json();
    if (!data || typeof data !== 'object') return null;
    const voices: unknown[] = Array.isArray(data.voices) ? data.voices : [];
    if (data.backend === 'piper') {
      if (voices.length === 0) return null;
      return {
        backend: 'piper',
        voices: voices.filter((v: unknown): v is PiperVoiceEntry =>
          typeof v === 'object' && v !== null && typeof (v as PiperVoiceEntry).name === 'string'),
      };
    }
    if (data.backend !== 'kokoro' || data.enabled !== true) return null;
    const kokoro = voices.filter(_isKokoroEntry).map(v => ({
      name: v.name, lang: v.lang, gender: v.gender, grade: v.grade, license: v.license,
    }));
    if (kokoro.length === 0) return null;
    const roleVoices: Record<string, string> = {};
    const roles = data.role_voices;
    if (roles && typeof roles === 'object' && !Array.isArray(roles)) {
      for (const [role, voice] of Object.entries(roles as Record<string, unknown>)) {
        if (typeof voice === 'string' && KOKORO_VOICE_ID.test(voice)) roleVoices[role] = voice;
      }
    }
    const current = typeof data.current === 'string' && KOKORO_VOICE_ID.test(data.current) ? data.current : '';
    return {
      backend: 'kokoro', voices: kokoro, current, roleVoices,
      licenseNote: _catalogueNote(data.license_note), gradeNote: _catalogueNote(data.grade_note),
    };
  } catch {
    return null;
  }
}
```
Piper parity: the length check before the filter and the `name` filter are BF-291's (`:1273-1277`), so a Piper answer gives the same list as before.

### 9.1b (M1) `voice.ts`: the request comment (closes F48)

SEARCH (`:798-800`):
```ts
    // falls back to defaults. BF-291 / AD-738f: pass per-agent voice_name
    // when set; server resolves against tools/piper/voices/ and falls back
    // to the configured tts.voice_model on miss. BF-918: ask for the visemes
```
REPLACE:
```ts
    // falls back to defaults. BF-291 / AD-738f: pass per-agent voice_name
    // when set; the server backend resolves it (Piper: a model under
    // tts.voices_dir, default tools/piper/voices/, else tts.voice_model;
    // Kokoro: a catalogue id, else the role's or the ship's voice, AD-738f S2).
    // BF-918: ask for the visemes
```
Comment only. After the merge the orchestrator ticks F48 in #2034. (Revised 2026-12-05 after M1 review round 1: the Piper clause names `tts.voices_dir`, which the route and the Piper backend read, with the default; the base text and the first revision said `tools/piper/voices/` only.)

### 9.2 (M2) `ProfileInfoTab.tsx`: data

SEARCH (`:1-14`):
```tsx
import type { Agent, AgentProfileData } from '../../store/types';
import { useStore } from '../../store/useStore';
import { useEffect, useState } from 'react';
import {
  getAvailableVoices,
  getServerPiperVoices,
  speakResponse,
  type VoiceProfile,
} from '../../audio/voice';

/** BF-291: union of browser and Piper voice sources. Both share `.name`
 *  which is all the picker needs; quality/lang are surfaced when the
 *  server source is available. */
type PickerVoice = { name: string; quality?: string; lang?: string };
```
REPLACE:
```tsx
import type { Agent, AgentProfileData } from '../../store/types';
import { useStore } from '../../store/useStore';
import { useEffect, useId, useState } from 'react';
import {
  getAvailableVoices,
  getServerVoiceCatalogue,
  speakResponse,
  type ServerVoiceCatalogue,
  type VoiceProfile,
} from '../../audio/voice';

/** BF-291: union of browser and server voice sources. All share `.name`
 *  which is all the picker needs; quality/lang are surfaced when the
 *  server source is available, and gender/grade for Kokoro (AD-738f S2). */
type PickerVoice = {
  name: string; quality?: string; lang?: string;
  gender?: string; grade?: string;
};
type KokoroCatalogue = Extract<ServerVoiceCatalogue, { backend: 'kokoro' }>;

/** AD-738f S2: `af_bella (female, US English, grade A-)`, the ship's voice marked. */
function kokoroOptionLabel(v: PickerVoice, ship: string): string {
  const accent = v.lang === 'en-GB' ? 'British' : 'US';
  return `${v.name} (${v.gender}, ${accent} English, grade ${v.grade}${v.name === ship ? ", ship's voice" : ''})`;
}
```

SEARCH (`:76`):
```tsx
  const [availableVoices, setAvailableVoices] = useState<PickerVoice[]>([]);
```
REPLACE:
```tsx
  const [availableVoices, setAvailableVoices] = useState<PickerVoice[]>([]);
  // AD-738f S2: the Kokoro catalogue when the server speaks Kokoro; null otherwise.
  const [kokoro, setKokoro] = useState<KokoroCatalogue | null>(null);
  const voiceDetailsId = useId();
```

SEARCH (`:88-103`):
```tsx
    // BF-291: prefer server-side Piper catalog when the runtime backend is
    // piper; fall back to the browser SpeechSynthesisVoice list (Edge TTS
    // on Windows) when the backend is browser or unreachable.
    (async () => {
      const piper = await getServerPiperVoices();
      if (cancelled) return;
      if (piper !== null) {
        setAvailableVoices(piper.map(v => ({
          name: v.name,
          quality: v.quality,
          lang: v.lang,
        })));
      } else {
        setAvailableVoices(getAvailableVoices().map(v => ({ name: v.name })));
      }
    })();
```
REPLACE:
```tsx
    // BF-291 / AD-738f S2: the server's list when it speaks Piper or Kokoro;
    // otherwise the browser SpeechSynthesisVoice list (Edge TTS on Windows).
    (async () => {
      const catalogue = await getServerVoiceCatalogue();
      if (cancelled) return;
      if (catalogue?.backend === 'kokoro') {
        setKokoro(catalogue);
        setAvailableVoices(catalogue.voices.map(v => ({
          name: v.name, lang: v.lang, gender: v.gender, grade: v.grade,
        })));
      } else if (catalogue?.backend === 'piper') {
        setAvailableVoices(catalogue.voices.map(v => ({
          name: v.name,
          quality: v.quality,
          lang: v.lang,
        })));
      } else {
        setAvailableVoices(getAvailableVoices().map(v => ({ name: v.name })));
      }
    })();
```

After the `persistVoiceProfile` definition's closing `};` (`:136`), add the derived values (plain consts, not hooks):
```tsx
  // AD-738f S2: what the empty choice speaks under Kokoro, and whether the stored name is a Kokoro id.
  const roleVoice = kokoro !== null && Object.prototype.hasOwnProperty.call(kokoro.roleVoices, agent.agentType)
    ? kokoro.roleVoices[agent.agentType] : undefined;
  const kokoroFallback = roleVoice ?? (kokoro?.current || '');
  const storedVoiceName = currentProfile.voice_name ?? '';
  const storedNotKokoro = kokoro !== null && storedVoiceName !== ''
    && !kokoro.voices.some(v => v.name === storedVoiceName);
  const shownKokoroVoice = kokoro === null || storedNotKokoro ? undefined
    : kokoro.voices.find(v => v.name === (storedVoiceName || kokoroFallback));
```
(Revised 2026-12-05, at M2: the picker row type and the effect's Kokoro mapping carry no `license`. The details block reads the licence from the catalogue's own voice (`shownKokoroVoice`, 9.3), so a `license` on the picker row was never read; it is dropped as a leftover of this change. The parser's `KokoroVoiceEntry` keeps `license`.)

### 9.3 (M2) `ProfileInfoTab.tsx`: the select and its details

SEARCH (`:383`; then the options block at `:394-410`):
```tsx
                aria-label="Voice selector"
```
REPLACE:
```tsx
                aria-label="Voice selector"
                aria-describedby={kokoro !== null ? voiceDetailsId : undefined}
```

SEARCH:
```tsx
                <option value="" style={{ background: '#1a1a24', color: '#e0dcd4' }}>(global default)</option>
                {availableVoices
```
REPLACE:
```tsx
                <option value="" style={{ background: '#1a1a24', color: '#e0dcd4' }}>
                  {kokoro === null ? '(global default)'
                    : roleVoice !== undefined ? `Role voice (${roleVoice})`
                    : kokoro.current ? `Ship's voice (${kokoro.current})` : "Ship's voice"}
                </option>
                {storedNotKokoro && (
                  <option value={storedVoiceName} style={{ background: '#1a1a24', color: '#e0dcd4' }}>
                    {`${storedVoiceName} (not a Kokoro voice)`}
                  </option>
                )}
                {availableVoices
```

SEARCH:
```tsx
                    {v.quality ? `${v.name} (${v.quality})` : v.name}
                  </option>
                ))}
              </select>
            </label>
```
REPLACE:
```tsx
                    {kokoro !== null ? kokoroOptionLabel(v, kokoro.current)
                      : v.quality ? `${v.name} (${v.quality})` : v.name}
                  </option>
                ))}
              </select>
            </label>
            {kokoro !== null && (
              <div
                id={voiceDetailsId}
                data-testid="ad738f-voice-details"
                style={{ color: '#8888a0', fontSize: 10, lineHeight: 1.4 }}
              >
                {storedNotKokoro ? (
                  <div>{`${storedVoiceName} is not a Kokoro voice: Kokoro ignores it and speaks ${kokoroFallback || "the ship's voice"}.`}</div>
                ) : shownKokoroVoice ? (
                  <div>{`Kokoro voice ${shownKokoroVoice.name}. License: ${shownKokoroVoice.license}. Grade ${shownKokoroVoice.grade}.`}</div>
                ) : null}
                {kokoro.gradeNote && <div>{kokoro.gradeNote}</div>}
                {kokoro.licenseNote && <div>{kokoro.licenseNote}</div>}
              </div>
            )}
```
The `{v.quality ? ...}` SEARCH occurs once (`:407`; the proposal preview has no such line). The Lang filter is unchanged: Kokoro's `en-US`/`en-GB` split to `en`.

### 9.4 (M2) `ProfileInfoTab.tsx`: the proposal preview

SEARCH (`:589`):
```tsx
                  <span style={{ color: '#f0b060' }}>{proposal.voice_name || '(default)'}</span>
```
REPLACE:
```tsx
                  <span style={{ color: '#f0b060' }}>{proposal.voice_name || '(default)'}</span>
                  {kokoro !== null && !!proposal.voice_name
                    && !kokoro.voices.some(v => v.name === proposal.voice_name) && (
                    <span data-testid="ad738f-proposal-not-kokoro" style={{ color: '#8888a0' }}>
                      {' (not a Kokoro voice; ignored)'}
                    </span>
                  )}
```
2a's revision-note Escape handler (`:681-684`, arriving on main with 2a) is below every S2 hunk and is not touched.

### 9.5 (M3) the browser spec and its config pair

Template: 2b's isolated pair and spec, the newest of the lane's shape (present in this tree and arriving with 2b).
- `ui/vite.ad738f.config.ts`: a copy of `vite.ad1308s2b.config.ts` (18 lines) with env `PROBOS_AD738F_PORT`, default `'5201'`, the same range check and error text naming the new variable; `host: '127.0.0.1'`, `strictPort: true`, `proxy: {}`, `hmr: { host: '127.0.0.1', clientPort: port }`.
- `ui/playwright.ad738f.config.ts`: a copy of `playwright.ad1308s2b.config.ts` with the same env and default, `testMatch: 'ad738f-voice-picker.spec.ts'`, `outputDir: './test-results/ad738f'`, `webServer.command: 'npm run dev -- --config vite.ad738f.config.ts'`, `reuseExistingServer: false`, and **one** project `{ name: 'w1440', use: { viewport: { width: 1440, height: 1000 }, isMobile: false, hasTouch: false } }`.
- `ui/e2e/ad738f-voice-picker.spec.ts`, shaped as `ad1308s2b-band.spec.ts`: its `assetPaths` (`:65`), an exact-key `fixtures()` map (`:159-193`), `installIssue1369Isolation` in `beforeEach` with the welcome card dismissed by `localStorage.setItem('hxi_seen_intro', 'true')` (`:213-221`), and the `afterEach` that attaches `deniedHttp`/`deliveries` and asserts `escapedHttp`, `escapedSockets`, `browserErrors` are `[]` (`:223-232`). One crew agent `kira = { ...mkAgent('kira', 'Kira', 'medical'), agentType: 'counselor' }` (`mkAgent` sets `agentType: 'crew'`, `_helpers.ts:34-47`). Fixtures keyed `"<METHOD> <path>"`: 2b's `GET /api/config/avatars-enabled` (`{enabled: false}`), `GET /api/agent/kira/profile` (a profile with `isCrew: true` and `voiceProfile {voice_name: '', pitch: 0.9, rate: 0.95, volume: 0.8, wake_phrase: ''}`), `GET /api/agent/kira/chat/history` (`{memories: []}`), `GET /api/hearing/state` (`{agents: [], input: null}`), `GET /api/recreation/active` (`{game: null}`), `GET /api/avatars/tts/voices`, `GET /api/avatars/tts/status`, `PUT /api/agent/kira/voice-profile` (echo), `POST /api/avatars/tts` (`{backend: 'disabled', audio_attachment_id: null, mime: null, visemes: [], duration_ms: 0}`); add any further key the first run lists in `deniedHttp`, with a one-line reason, as 2b did (`:153-158`). Open the profile with `openEmptyOneToOne(page, 'kira')` (`_helpers.ts:478-485`; e2e is outside the single-entry guard's scan, `singleEntry.guard.ad1308.test.ts:9-12`), then click `getByRole('button', { name: 'Profile', exact: true })` (the tab is a shared `Button` since 2b, `AgentProfilePanel.tsx:824-850`; `agent-telemetry.spec.ts:695` clicks it the same way).
  - **B1** `kokoro: the picker lists the catalogue with licences and the chosen id travels`: voices fixture = the r1 answer (28 voices, `role_voices.counselor = 'af_bella'`), status `{enabled: true, backend: 'kokoro', sentence_pipelining_enabled: false}`. The combobox `Voice selector` has 29 options, the first `Role voice (af_bella)`; `ad738f-voice-details` contains `License: Apache-2.0`; select `bf_emma`; the recorded PUT body has `voice_name: 'bf_emma'` and today's other keys; click **Test**; the recorded `POST /api/avatars/tts` body has `voice_name: 'bf_emma'` and `agent_id: 'kira'`.
  - **B2** `browser: the picker is as before and Test sends no synthesis request`: voices fixture `{backend: 'browser', current: '', voices: []}`, status `{enabled: true, backend: 'browser', sentence_pipelining_enabled: false}`. The first option reads `(global default)`; no `ad738f-voice-details`; the select has no `aria-describedby`; click **Test**; no delivery and no `deniedHttp` entry keyed `POST /api/avatars/tts`. (Revised 2026-12-05, at M3: the title said "no server request", but Test makes one status probe `GET /api/avatars/tts/status` before it speaks, which the test asserts; the title now says what is asserted.)
  - Both: `escapedHttp`, `escapedSockets` and `browserErrors` are `[]` (the `afterEach`).

### 9.6 (M4) comments

- `BridgeEnvironment.tsx`: **verify only, no edit.** M0 records `// The browser's voice for browser speech (findPreferredVoice). Server voices (Piper, Kokoro) are chosen per crew member in the profile (AD-738f S2 D9).` once (`:51` at `70ba99d1`) and `AD-738f S2 replaces this source` zero times in `ui/src`. Any other count is a hard stop to the Architect.
- `kokoro_backend.py` `resolve_voice` docstring (`:99-102`): `proposal or a profile edit; under Kokoro the HXI picker lists browser voices); any other` (`:101`) becomes `proposal or a profile edit; under Kokoro the HXI profile picker lists this catalogue, AD-738f S2); any other`. Comment only; no restart needed for it.

## 10B. Vitest

### 10B.1 `voice.catalogue.ad738f.test.ts` (new, 7; `fetch` stubbed per case)

| ID | Name | Asserts |
|---|---|---|
| V1 | `piper with voices gives the piper list as before` | Non-`name` entries dropped; `{backend: 'piper', voices}`; a list of only nameless entries gives `{backend: 'piper', voices: []}` (BF-291's order: length checked before the filter) |
| V2 | `piper with no voice gives null` | `null` |
| V3 | `kokoro enabled gives the validated catalogue` | Valid entries kept in order; one bad id, one bad gender, one bad grade, one empty licence dropped; `roleVoices` keeps only id-shaped values; notes over 600 chars become `''` |
| V4 | `kokoro disabled gives null` | `enabled: false` -> `null` |
| V5 | `kokoro with no valid entry gives null` | `null` |
| V6 | `browser, a failed response, a throw and a non-object give null` | Four cases, each `null`, none throws |
| V7 | `one GET to the voices route` | Exactly one call: `('/api/avatars/tts/voices', { method: 'GET' })` |

### 10B.2 `ProfileInfoTab.kokoroCatalogue.ad738f.test.tsx` (new, 9)

Mock `../../../audio/voice` with `getServerVoiceCatalogue: vi.fn()`, `getAvailableVoices: vi.fn(() => [{ name: 'Browser Voice' }])`, `speakResponse: vi.fn()`, `flushSpeechQueue: vi.fn()`; mock the store as `ProfileInfoTab.langFilter.test.tsx:20-31`; `fetch` stubbed to record PUTs. Fixture: a 4-voice kokoro catalogue (`af_heart` A, `af_bella` A-, `bf_emma` B-, `am_liam` D), `current: 'af_heart'`, `roleVoices: { counselor: 'af_bella' }`.

| ID | Name | Asserts |
|---|---|---|
| P1 | `kokoro lists only catalogue voices with gender, accent and grade` | Options: the default + 4; `bf_emma (female, British English, grade B-)`; `af_heart (female, US English, grade A, ship's voice)`; no `Browser Voice` |
| P2 | `the empty choice names the role voice, or the ship's voice` | `agentType 'counselor'`: `Role voice (af_bella)`; `agentType 'unknown_role'`: `Ship's voice (af_heart)`; `agentType 'constructor'`: `Ship's voice (af_heart)` |
| P3 | `the details show the licence and are the select's description` | `aria-describedby` equals the details `id`; text `Kokoro voice af_bella. License: Apache-2.0. Grade A-.` for an empty stored name and role counselor; grade and licence notes present |
| P4 | `a stored non-Kokoro name shows as what it is` | Stored `Microsoft Aria Online (Natural)`: an option `... (not a Kokoro voice)` is selected; details say `... is not a Kokoro voice: Kokoro ignores it and speaks af_bella.` The same for a stored `af_unknown` (the shape of a Kokoro id, not in the catalogue; added at M5) |
| P5 | `choosing a Kokoro voice PUTs it and keeps the other fields` | Change to `bf_emma`: one PUT to `/api/agent/a1/voice-profile`, body `voice_name: 'bf_emma'`, pitch/rate/volume/wake_phrase as stored, `proposal_rationale: ''` |
| P6 | `without a server catalogue nothing new renders` | Mock returns `null`: `(global default)`, `Browser Voice` listed, no `ad738f-voice-details`, select has no `aria-describedby` |
| P7 | `piper keeps its quality labels` | Piper catalogue: `en_US-amy-medium (medium)`; no details |
| P8 | `a proposal naming a non-Kokoro id is marked` | Proposal `voice_name: 'Aria'` or `'af_unknown'` (the shape of a Kokoro id, not in the catalogue; added at M5) -> `ad738f-proposal-not-kokoro`; `'bf_emma'` -> absent |
| P9 | `Test auditions the chosen voice through speakResponse` | After choosing `bf_emma`, click **Test**: `speakResponse` called with `('This is how I sound.', expect.objectContaining({ voice_name: 'bf_emma' }), 'a1')` |

(Revised 2026-12-05, at M5: P4 and P8 also use a name with the shape of a Kokoro id that the catalogue does not list (`af_unknown`; the model can invent one and the server ignores it, `kokoro_backend.py:118`). D3 says "not a catalogue id", and two mutants that tested a name's shape instead of catalogue membership (rows X1 and X2 of 12B) survived the nine cases as first built. No case was added: P4 gains a row and P8 a step.)

### 10B.3 Migration (one key, no assertion changes)

In every file of `ui/src` that contains `getServerPiperVoices`, rename the mock key to `getServerVoiceCatalogue`, keeping the value. **52 test files at `70ba99d1`** (44 at `be749176`; 8 new, none removed; list in section 15, A1). Each contains exactly one occurrence except `ProfileInfoTab.langFilter.test.tsx` (three: `:10` comment, `:12` key, `:75` comment). No file asserts on the function (every hit is a mock key or a comment).

Two shapes of mock, both renamed the same way:
- **Factory mocks** (45 files): `vi.mock('.../audio/voice', () => ({ ..., getServerPiperVoices: ..., ... }))`. A missed rename would throw when `ProfileInfoTab` imports the missing export.
- **`importOriginal` spreads** (7 files, all new since the draft: `navigation/__tests__/navigationPaths.ad1308.test.tsx:51`, `navigation/__tests__/hostPaths.ad1308s2.test.tsx:32`, `components/shell/__tests__/ShipNav.ad1308s2b.test.tsx:22`, `components/profile/__tests__/AgentProfilePanel.{escape.ad1308s2:25,escapeTabs.ad1308s2:23,copyLink.ad1308s2:21,chrome.ad1308s2b:26}.test.tsx`). A missed rename would **not** throw: the real `getServerVoiceCatalogue` would run and call `fetch`. The `rg` acceptance is the only check that catches it here.

Two value changes:
- `ui/src/__tests__/ProfileInfoTab.langFilter.test.tsx:10-17`: the value becomes `vi.fn(async () => ({ backend: 'piper', voices: [ ...the same four entries... ] }))`; comments at `:10` and `:75` say `getServerVoiceCatalogue`. Its two assertions are unchanged and pass because the Piper branch is unchanged.
- `ui/src/__tests__/GamePanel.test.tsx:11`: `getServerPiperVoices: async () => []` becomes `getServerVoiceCatalogue: async () => null`. Before: `[]` is non-null, so the picker listed nothing. After: `null` calls the mocked `getAvailableVoices: () => []` (`:10`), which lists nothing. Same render; its `fetchMock` call counts are unaffected because the module is mocked.

`tests/test_wave_close_precheck.py:46,71,206` builds its own synthetic `voice.ts`; not touched.

## 11B. Milestones and focused gates (from `ui/`)

Vitest filters are path substrings (as in 2b's gates), not shell globs. Run only when the orchestrator says the host is free for tests.

| M | Content | Focused gate |
|---|---|---|
| M0 | Drift check (13B). No edits. | none |
| M1 | 9.1, 9.1b + 10B.1 + 10B.3 | `npx vitest run src/audio/__tests__/voice.catalogue.ad738f.test.ts <the 52 paths of A1> --maxWorkers=2`; `rg -n getServerPiperVoices src` -> no output; `npx tsc -b` |
| M2 | 9.2-9.4 + 10B.2 | `npx vitest run src/components/profile src/__tests__/ProfileInfoTab src/__tests__/AgentProfilePanel src/__tests__/GamePanel src/__tests__/AgentTelemetry.issue1370 src/__tests__/liveToolProgress.shells src/navigation --maxWorkers=2` (the new P file, every test that renders the real `ProfileInfoTab`, including `escapeTabs.ad1308s2` and `ProfileChatTab.bf918`, and the 2a/2b profile tests); `npx tsc -b` |
| M3 | 9.5 | `npx playwright test -c playwright.ad738f.config.ts` |
| M4 | 9.6 + tracking | `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad738f_per_agent_voices.py -n 0 -q` (docstring touch); `git diff --stat` shows only 4B's files |

Never `npm run build`, never `--outDir`, never `playwright.config.ts` or a bare `npm run dev`, never touch `D:\ProbOS\ui\dist`, never restart the vessel.

## 12B. Mutation table (Part B; run once on the M3 tree)

| ID | Mutant | Must fail |
|---|---|---|
| B1 | Parser drops `data.enabled !== true` | V4 |
| B2 | Parser stops checking `KOKORO_VOICE_ID` on names | V3 |
| B3 | Piper branch checks length after the filter | V1 (the nameless-only case) |
| B4 | Under Kokoro, browser voices are appended to the list | P1 |
| B5 | The empty choice always reads `(global default)` | P2, B1 (browser spec) |
| B6 | `roleVoices[agent.agentType]` read without `hasOwnProperty` | P2 (`constructor`) |
| B7 | `aria-describedby` set when `kokoro` is null | P6, B2 |
| B8 | The stored non-Kokoro option omitted | P4 |
| B9 | Kokoro option labels drop the grade | P1 |
| B10 | `persistVoiceProfile` not called on change | P5, B1 |
| X1 | The proposal mark tests a name's shape (`/^[a-z]{2}_[a-z]+$/`) instead of catalogue membership (added at M5, from M3+M4's review) | P8 |
| X2 | The stored-name check tests a name's shape instead of catalogue membership (added at M5) | P4 |

**Campaign of record (2026-12-05, S2b).** Run on a detached worktree of the code commit `e0de96e2891fe92b1df50a3336d86c7159f9854f`, tree `82aa060fb43c84783e4deebc8eb528554245f44d`, the tree the M5 review found READY (the commits after it change only documents and the generated ledger; the two mutated files are as M1 and M2 left them, byte for byte). The worktree has its own copy of `ui/node_modules`, not a junction: the browser rows need it. Each row is one exact-string edit (each `old` text occurs once in the committed blob), applied to that tree and run once through the capped runner: rows B1 to B3 with `src/audio/__tests__/voice.catalogue.ad738f.test.ts` (the unmutated baseline passed 7 tests), rows B4 to B10, X1 and X2 with `src/components/profile/__tests__/ProfileInfoTab.kokoroCatalogue.ad738f.test.tsx` (baseline 9 passed), and the browser rows with `npx playwright test -c playwright.ad738f.config.ts --workers=1` (baseline 2 passed, run with no gate running on the host); then the bytes were restored and checked by hash against the committed blob: 0 restore failures, and the worktree was clean afterwards. A row counts as killed only when the run fails and every test the table names is among the failures. All 13 rows were killed, and the same 13 were killed on the M3+M4 tree before M5. X1 and X2, added at M5 from M3+M4's review, survived the first nine cases and are killed by P8 and P4 now. Two more mutants, from M5's review, survive: **X3** (the stored-name check compares names case-insensitively, `v.name.toLowerCase() === storedVoiceName.toLowerCase()`) and **X4** (the proposal mark treats a prefix of a catalogue id as a member, `v.name.startsWith(proposal.voice_name)`). Both are P3, reachable only through a different implementation of the check, and not regressions; they are F72 and F73 (section 23), not repaired here. The table lists every test that failed in each row (a browser row names the spec's test by its title: "B1" and "B2" in the table above are the spec's first and second test).

| ID | Failed in the run |
|---|---|
| B1 | V4 |
| B2 | V3, V5 |
| B3 | V1 |
| B4 | P1, P4 |
| B5 | P2 |
| B6 | P2 |
| B7 | P6, P7 |
| B8 | P4 |
| B9 | P1 |
| B10 | P5 |
| B5 (browser) | the spec's `kokoro: the picker lists the catalogue with licences and the chosen id travels` |
| B7 (browser) | the spec's `browser: the picker is as before and Test sends no synthesis request` |
| B10 (browser) | the spec's `kokoro: the picker lists the catalogue with licences and the chosen id travels` |
| X1 | P8 |
| X2 | P4 |
| X3, X4 | none: the run passed (survived) |

**The mutated files**, at `e0de96e2` (the git blob id and the SHA-256 of the committed content, `git cat-file blob e0de96e2:<path>`).

| File | git blob | sha256 | Rows |
|---|---|---|---|
| `ui/src/audio/voice.ts` | `90be70aeff8780f8b953f5503161c700ae76f204` | `efeb7b747d733157386f964aac3abc2f7c2f45efeb4efa77925563c690a92397` | B1, B2, B3 |
| `ui/src/components/profile/ProfileInfoTab.tsx` | `55078909d2ed30839bf8cffde1438511080135c1` | `db564b0a1c6515ebd2393fc5a22f4a2035c69434a930b963c49f8e9f3c934295` | B4 to B10, X1 to X4 |

The row logs, the harness, the specs and their results are on the lane's host, not in the repository; #1868's S2b evidence comment (7433499944) lists them with their size and SHA-256.

---

## 12. Section audit (the Builder fills the evidence column)

| Section | Built as written? | Evidence (file:line, test id) |
|---|---|---|
| 5A.1 catalogue | Yes (S2a, 2026-12-04): the module equals the section's block | `kokoro_catalogue.py:23-33` (licence and notes), `:40` (`KokoroVoiceInfo`), `:60` (the 28 rows), `:93` (`__all__`); c1-c5 (r1 and p2 read it) |
| 5A.2 role voices | Yes | `kokoro_backend.py:73-81`; k1, k2, k3 (r1 compares `role_voices`) |
| 5A.3 route | Yes | `routers/avatars.py:136-142` (the docstring and the branch at `:141`), `_kokoro_voices` at `:187-212`; r1, r2, r3, r4, x1 |
| 5A.4 prompt block | Yes, with the module docstring's first line | `voice/proposal.py:1` (docstring), `:20` and `:26-27` (`TYPE_CHECKING`), `voice_catalogue_prompt` at `:152-175`, `__all__` at `:181`; p1, p2 (p3 and p4 use it) |
| 5A.5 cognitive_agent | Yes | `cognitive_agent.py:7491` and `:7496` (imports), `:7573-7577` (the block); p3, p4 |
| 5A.6 docstring | Yes | `crew_profile.py:110-112`; none (a docstring) |
| 9.1 voice.ts | Yes (S2b M1, 2026-12-05): the block equals the section's text (`check_s2b.py verify`: byte-equal); the type comment was amended after review round 1 (section 26) | `voice.ts:1256-1345` (`PiperVoiceEntry` `:1257`, `KokoroVoiceEntry` `:1266`, `ServerVoiceCatalogue` `:1280`, `KOKORO_VOICE_ID` `:1291`, `getServerVoiceCatalogue` `:1309`); V1-V7 |
| 9.1b voice.ts comment (F48) | Yes, with the `tts.voices_dir` wording of the amendment (section 26) | `voice.ts:798-802`; none (a comment) |
| 9.2-9.4 ProfileInfoTab | Yes, with 9.2's `license` field dropped from the picker row (section 26) | `ProfileInfoTab.tsx:15-24` (`PickerVoice`, `kokoroOptionLabel`), `:89-90` (state, `voiceDetailsId`), `:105-121` (the effect), `:157-164` (`roleVoice`, `kokoroFallback`, `storedNotKokoro`, `shownKokoroVoice`), `:412` (`aria-describedby`), `:423-446` (the options), `:450-465` (the details block), `:644-649` (the proposal mark); P1-P9 |
| 9.5 browser pair | Yes, with a `beforeAll` warm-up, three fixture keys added after the first run and five reads left denied (section 26) | `ui/e2e/ad738f-voice-picker.spec.ts` (322 lines; the tests at `:268` and `:297`), `ui/playwright.ad738f.config.ts` (40 lines), `ui/vite.ad738f.config.ts` (18 lines); B1, B2 |
| 9.6 comments (Bridge verify-only) | Yes | `kokoro_backend.py:112`; `BridgeEnvironment.tsx:51` (the D9 comment once, `AD-738f S2 replaces this source` 0 times; the file is not in the diff); none |
| 10B.3 migration | Yes: 52 files | `git grep -l getServerVoiceCatalogue -- ui/src` lists 56 files (`voice.ts`, `ProfileInfoTab.tsx`, the two new test files and the 52 migrated); `git grep -n getServerPiperVoices -- ui/src` prints nothing |

## 13. M0 drift checks (fail closed: any miss is a hard stop to the Architect)

### 13A (Part A)

Each must be found **exactly once** (Grep, fixed string), re-verified at `70ba99d1` with the lines shown:
- `src/probos/routers/avatars.py`: `@router.get("/tts/voices")` (`:121`); `    backend = str(getattr(cfg, "backend", "browser")) if cfg is not None else "browser"` (`:137`); `        "voices": voices,` (`:178`); `@router.post("/tts")` (`:182`).
- `src/probos/audio/tts/kokoro_backend.py`: `KOKORO_ROLE_VOICES: Mapping[str, str] = MappingProxyType({` (`:54`); `    "training_officer": "am_liam",` (`:69`); `def kokoro_speed(base: float, emotion: str | None) -> float:` (`:73`).
- `src/probos/config_models/experience.py`: `KokoroVoiceId = Literal[` (`:626`) and the 28 ids of 5A.1 in that order.
- `src/probos/cognitive/cognitive_agent.py`: `            "\"rationale\": \"warm and measured\"}\n"` (`:7569`); `            parse_voice_proposal,` inside `propose_voice_profile` (`:7494`); `        runtime = getattr(self, "_runtime", None)` within `propose_voice_profile`'s body (`:7520`; one of several in the file; check it is the one before `ps = getattr(runtime, "profile_store", None)` at `:7522`).
- `src/probos/voice/proposal.py`: `__all__ = [` (`:149`) and `from typing import Any` (`:20`).
- `src/probos/crew_profile.py`: `    the pitch/rate/volume below to that voice.` (`:110`).
- Absent: `src/probos/audio/tts/kokoro_catalogue.py`, `tests/test_ad738f_s2_voice_catalogue.py`, `def kokoro_role_voices`, `def voice_catalogue_prompt`.
- `git diff --stat 70ba99d1 HEAD -- src/probos/routers/avatars.py src/probos/audio/tts src/probos/voice src/probos/crew_profile.py src/probos/cognitive/cognitive_agent.py src/probos/config_models/experience.py` is empty, or every hunk is re-anchored by content before M1.

### 13B (Part B)

- Part A merged: `src/probos/audio/tts/kokoro_catalogue.py` exists; `avatars.py` contains `"license_note": KOKORO_LICENSE_NOTE,`.
- AD-1308 slice 2b merged: `ui/src/components/shell/ShipNav.tsx` and `ui/playwright.ad1308s2b.config.ts` exist on the base. If `git diff 70ba99d1 <base> -- ui/src/components/profile/AgentProfilePanel.tsx ui/e2e/_helpers.ts ui/e2e/ad1308s2b-band.spec.ts ui/playwright.ad1308s2b.config.ts ui/vite.ad1308s2b.config.ts` is non-empty, re-check that `ProfileInfoTab` is still rendered for `effectiveTab === 'profile'` (`AgentProfilePanel.tsx:886`), the tabs are still `Button`s labelled by `label` (`:824-850`), and 9.5's cited spec lines still hold; otherwise stop. (2b's merge should change none of them.)
- `ui/src/audio/voice.ts`: `export async function getServerPiperVoices(): Promise<PiperVoiceEntry[] | null> {` once (`:1266`); `    // when set; server resolves against tools/piper/voices/ and falls back` once (`:799`).
- `ProfileInfoTab.tsx`: each SEARCH of 9.2-9.4 once (lines may have moved; match by content).
- `rg -l getServerPiperVoices ui/src`: compare with A1's list. The test files must be exactly A1's 52 (plus `voice.ts` and `ProfileInfoTab.tsx`). A file added since: migrate it in M1 and record it; a file in A1 that is gone: record it. Either way list both in the report.
- `BridgeEnvironment.tsx`: the D9 comment once, the old marker `AD-738f S2 replaces this source` zero times in `ui/src` (9.6).
- Port 5201: `rg -n "\b520[0-9]\b" ui/*.ts ui/e2e` empty; `ui/playwright.ad738f.config.ts` absent. Fixed ports in use at `70ba99d1`: 5173 (default dev), 5187 (issue1370), 5189 (issue1369), 5191 (ad1308s2), 5193 (ad1202), 5195 (ad1308), 5197 (ad1207), 5199 (ad1308s2b); ad1174, ad1192, approval-ui and consulted-evidence pick an OS-assigned port.

## 14. Drift table (draft anchors, `be749176` -> `70ba99d1`)

`git diff --stat be749176 HEAD` over every file this contract edits or cites for an anchor lists only `THIRD_PARTY_LICENSES.md`, `BridgeEnvironment.tsx`, `ProfileInfoTab.tsx` (5 lines, 2a) and other profile files (`AgentProfilePanel.tsx` and new tests). Every Python file, `voice.ts`, the two value-change test files, `_helpers.ts`, `agent-telemetry.spec.ts`, the issue1369 config pair, `wave-close-precheck.ps1` and every Python consumer test are byte-identical.

| Draft anchor | At `be749176` | At `70ba99d1` | Verdict |
|---|---|---|---|
| `tts_voices` | `avatars.py:121-179`, backend `:137` | same (file unchanged) | holds |
| `KOKORO_VOICES`, `KOKORO_ROLE_VOICES`, `kokoro_speed`, `resolve_voice` | `kokoro_backend.py:38`, `:54-70`, `:73`, `:96-114` (docstring `:99-102`) | same (unchanged) | holds |
| `KokoroVoiceId` | `experience.py:626-633` | same (unchanged) | holds |
| AD-718a prompt, imports, `runtime`, `max_tokens` | `cognitive_agent.py:7547-7570`, `:7491-7495`, `:7520`, `:7600` | same (unchanged) | holds |
| `proposal.py` | `:17-25`, `:34`, `:146-152` | same (unchanged) | holds |
| `crew_profile.py` docstring, `language` | `:106-111`, `:127` | same (unchanged) | holds |
| `SetVoiceProfileRequest`; PUT | `api_models.py:335`; `routers/agents.py:443-537` | same (unchanged) | holds (D10) |
| `getServerPiperVoices`; request body; F48 comment | `voice.ts:1254-1281`; `:810-817`; `:798-800` | same (unchanged) | holds; F48 now folded into 9.1b |
| `ProfileInfoTab.tsx` anchors | `:1-14`, `:76`, `:88-103`, `:116-136`, `:383`, `:394`, `:407`, `:504-520`, `:589` | same; only change is 2a's Escape handler at `:681-684` | holds |
| `AgentProfilePanel.tsx` | `ProfileInfoTab` `:767`; default tab `:106`; fallback `:395` | `:886`; `:115`; `:467`; tabs are shared `Button`s `:824-850` (2b) | moved; cited only for context and the spec's tab click, which still matches by role and name |
| 1b D21 select and marker | 1b unbuilt; marker "S2 replaces this source" expected | 1b merged with the D9 comment at `BridgeEnvironment.tsx:51`; select `:164-173`; old marker absent | **D9 holds; 9.6 Bridge step becomes verify-only**; `BridgeEnvironment.tsx` leaves 4B's file list |
| 1b M0 "S2 Part B exception" | 1b contract `:505` | moot: 1b merged before S2b | none |
| THIRD_PARTY Kokoro | section `:178-183`, `voices-v1.0.bin` `:182` | section `:199-204`; `voices-v1.0.bin` `:203`; License posture `:204` | moved; D2 cites `:203`; section 17 inserts after `:204` |
| PROGRESS S1 entry | `PROGRESS.md:170` | `:250`; new work goes on top (2b's entry `:3`) | moved; section 17 writes a new top entry |
| DECISIONS S1 entry | `DECISIONS.md:358` | `:491`; new entries on top (2b's `:13`) | moved; section 17 writes a new top entry |
| `reference-projects.md` Kokoro row | `:83`, reviewed 2026-11-28 | same | holds |
| Mock inventory | 44 test files | 52 (8 new, 0 removed) | **changed**; 10B.3 and A1 updated |
| Open-profile cite | `conversation-viewport.spec.ts:1275-1282` | that range is a canvas test with no `openAgentProfile`; the opener is `_helpers.ts:478-485` `openEmptyOneToOne` | **draft cite was wrong**; 9.5 uses the helper |
| Spec template | issue1369 pair, `conversation-viewport.spec.ts:44` | 2b's pair and `ad1308s2b-band.spec.ts` (fixtures, welcome card, `afterEach`) | updated to the lane's newest shape |
| `_helpers.ts` isolation | `:122`, `escapedHttp :261`, `escapedSockets :266` | same; `browserErrors` from `pageerror` only (`:269`); unrouted requests go to `deniedHttp` (`:226-227`) | holds |
| Ports | 5201 free | 5201 free; 2b adds 5199 | holds |
| Follow-ups | draft F44-F48, "numbered from F44" | F44-F48 **already filed** in #2034 (body `:143-159`); highest filed F65 (2a reserved F59-F65); 2b's F66-F71 unfiled | keep F44-F48 (renumbering filed items would break their references); new ones from F72 |
| Tests that render the profile | listed by glob | 7 of 2a/2b's profile tests mock `ProfileInfoTab` (`vi.mock('../ProfileInfoTab')`); `escapeTabs.ad1308s2` and `ProfileChatTab.bf918` render it for real | M2 gate covers both |

## 15. Absence verified (2026-12-04, `70ba99d1`)

```
A1 CLAIM: ProfileInfoTab is the only production caller of getServerPiperVoices; the mock inventory is 52 files
   RUN:   Grep -c "getServerPiperVoices" {ui/**,scripts/**,tests/**,src/**,docs/**}
   FOUND: 60 occurrences in 55 files:
          ui/src/audio/voice.ts:1 (definition :1266); ui/src/components/profile/ProfileInfoTab.tsx:2 (:6, :92);
          tests/test_wave_close_precheck.py:3 (synthetic fixture, not ui/src);
          52 test files, one each except langFilter (3):
          ui/src/__tests__/: AgentProfilePanel.{avatarPlacement,designAvatar,groupSurface,threadKeyed,uploadVRM,
            visionToggle}.test.tsx, AgentProfilePanel.test.tsx, AgentTelemetry.issue1370.test.tsx,
            BridgeEnvironment.test.tsx, CompactApp.{hearing,sidebar-integration}.test.tsx, GamePanel.test.tsx,
            liveToolProgress.shells.test.tsx, ParametricAvatar.test.tsx, ProfileChatTab.{ad826,bf290,bf292,bf293,bf294,
            bf300,bf301,conversationWiring,screenShare}.test.tsx, ProfileChatTab.test.tsx, ProfileChatTabVoice.test.tsx,
            ProfileInfoTab.{langFilter,proposeVoice,wakePhrase}.test.tsx, voiceE2E.smoke.test.tsx,
            wakeWord.{bargeIn,escape,fallback,perAgent,stateMachine}.test.ts, WakeWordIndicator.test.tsx   (35)
          ui/src/audio/__tests__/wakeWord.micPermission.test.ts                                              (1)
          ui/src/components/profile/__tests__/: ProfileChatTab.{ad984b,audioControl,bf664,bf718,bf720,bf767,
            crewSession}.test.tsx, ProfileInfoTab.volumeSlider.test.tsx                                        (8)
          NEW since be749176 (8):
            ui/src/navigation/__tests__/navigationPaths.ad1308.test.tsx        (AD-1308 s1, on main)
            ui/src/navigation/__tests__/hostPaths.ad1308s2.test.tsx            (AD-1308 s2a, on main)
            ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx (AD-1202 1a/1b, on main)
            ui/src/components/profile/__tests__/AgentProfilePanel.escape.ad1308s2.test.tsx     (s2a, on main)
            ui/src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2.test.tsx (s2a, on main)
            ui/src/components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s2.test.tsx   (s2a, on main)
            ui/src/components/profile/__tests__/AgentProfilePanel.chrome.ad1308s2b.test.tsx    (arriving with 2b)
            ui/src/components/shell/__tests__/ShipNav.ad1308s2b.test.tsx                       (arriving with 2b)
          REMOVED since be749176: none (all 44 draft files present)
   HOLDS: yes (52 + 2 extra in langFilter = 54 test occurrences + 1 + 2 + 3 = 60)
A2 CLAIM: no browser spec routes the TTS endpoints
   RUN:   Grep "tts/voices|tts/status|avatars/tts" ui/e2e
   FOUND: nothing                                                                  HOLDS: yes
A3 CLAIM: no Kokoro grade or licence data exists in code
   RUN:   Grep "(?i)grade|licen[cs]e" src/probos/audio/tts
   FOUND: "degrade" hits only, plus piper_backend.py:3-4 (piper-tts MIT posture), kokoro_backend.py:9,13
          (posture), :52 (two grades in a comment); no table                       HOLDS: yes
A4 CLAIM: no test pins the AD-718a system prompt text
   RUN:   Grep "designing your own voice|Web Speech API knobs|SpeechSynthesisVoice.name to prefer" tests
   FOUND: nothing                                                                  HOLDS: yes
A5 CLAIM: port 5201 and the ad738f files are unused
   RUN:   Grep "\b520[0-9]\b" {ui/*.ts,ui/e2e/**,scripts/**,.github/**}; Grep "\b5201\b|PROBOS_AD738F_PORT" prompts;
          Glob ui/**/*ad738f*
   FOUND: nothing in ui, scripts, .github; in prompts only this contract; no ad738f file   HOLDS: yes
A6 CLAIM: no existing kokoro_catalogue module or S2 test
   RUN:   Glob {src/probos/audio/tts/kokoro_catalogue.py,tests/test_ad738f_s2*}; Grep "def kokoro_role_voices|
          def voice_catalogue_prompt" src/probos
   FOUND: nothing                                                                  HOLDS: yes
A7 CLAIM: the language reset has no issue of its own beyond F44
   RUN:   gh issue list --state all --search "voice-profile language"
   FOUND: #1868, #1874, #1941, #1828, #1662, #2034 (F44 itself), #1523, #1881, #1754, #1905 (titles; none about the PUT)
   HOLDS: yes; F44 stays in #2034
A8 CLAIM: the new name is not yet used anywhere
   RUN:   Grep "getServerVoiceCatalogue" {ui/src/**,ui/e2e/**,scripts/**,tests/**}
   FOUND: nothing                                                                  HOLDS: yes
A9 CLAIM: 1b's old marker comment is gone; the D9 comment is present once
   RUN:   Grep -c "AD-738f S2 replaces this source" ui/src; Grep "AD-738f S2" (repo, excluding this contract)
   FOUND: 0; the D9 text at BridgeEnvironment.tsx:51 only in ui/src (plus DECISIONS.md:66, PROGRESS.md:34 and the
          1b contract)                                                             HOLDS: yes
A10 CLAIM: the profile is outside the HXI raw-control guard
   RUN:   Grep "profile|Profile|\.tsx'" ui/src/components/ui/__tests__/convertedAreas.guard.test.ts
   FOUND: bridge files and BridgePanel.tsx only (:32-59)                           HOLDS: yes
```

## 16. Verified Against Codebase (2026-12-04, `70ba99d1`)

```
git rev-parse HEAD                      70ba99d10a32b58ae188d816f747d4d51b0a3dc1
git log --oneline be749176..HEAD        AD-1202 1a/1b, AD-1308 s1/s2a, BF-1008 C3/C4, AD-1391 B4a/B4b/S6, #1967, #2040,
                                        2b (a75d4172, merge 62fe5240 of bad0887e, ledger 70ba99d1)
git diff --stat be749176 HEAD -- <Part A files, voice.ts, profile, BridgeEnvironment, _helpers, THIRD_PARTY,
                                 reference-projects, S1/718a tests>
                                        THIRD_PARTY_LICENSES.md, BridgeEnvironment.tsx, AgentProfilePanel.tsx,
                                        CallMenu, CrewAvatarEditor, CrewAvatarPopout, ProfileChatTab, ProfileInfoTab (5),
                                        ProfileWorkTab, roomPlacement.ts, 7 new profile tests; no Python, no voice.ts
git diff be749176 HEAD -- ProfileInfoTab.tsx   one hunk @@ -678 (2a Escape on the revision note)
git diff --stat bad0887e HEAD -- ui     2b: 27 files (ShipNav.tsx, 8 new tests, ad1308s2b spec and config pair, ...)
git diff --stat be749176 HEAD -- wave-close-precheck.ps1, test_wave_close_precheck.py, test_bf291_*, test_ad738g_*,
                                 test_ad718a_voice_proposal_parser.py, test_ad718c_*, test_ad1343_*, langFilter,
                                 GamePanel, issue1369 pair, agent-telemetry.spec.ts      (empty)
Grep avatars.py                         :121 @router.get("/tts/voices"); :137 backend; :178 "voices": voices,; :182 POST
Grep kokoro_backend.py                  :38 KOKORO_VOICES; :54 KOKORO_ROLE_VOICES; :69 training_officer; :73 kokoro_speed;
                                        :96 resolve_voice; :101 "HXI picker lists browser voices"
Grep cognitive_agent.py                 :7466 propose_voice_profile; :7494 parse_voice_proposal,; :7569 rationale;
                                        :7600 max_tokens=512
Read cognitive_agent.py:7488-7523       imports :7491-7495; runtime :7520; ps :7522
Grep experience.py / proposal.py / crew_profile.py / api_models.py
                                        KokoroVoiceId :626; from typing import Any :20; _ALLOWED_KEYS :34; __all__ :149;
                                        docstring :110; language "en" :127; SetVoiceProfileRequest :335
Grep voice.ts                           voice_name :35; body :803-817; comment :798-800; browser by name :1182;
                                        :1254 BF-291 comment; :1266 getServerPiperVoices; :1272 piper check;
                                        :1283 setPreferredVoiceName
Grep ProfileInfoTab.tsx                 :3 useEffect; :6 import; :14 PickerVoice; :76 state; :88 comment; :92 GET;
                                        :116 persistVoiceProfile; :383 aria-label; :394 (global default); :407 quality;
                                        :506 Test; :589 proposal preview
Grep/Read AgentProfilePanel.tsx         :9 import; :38 Profile tab; :115 default 'chat'; :467 fallback; :824-850 Button tabs;
                                        :886 ProfileInfoTab
Grep BridgeEnvironment.tsx              :13 imports; :51 D9 comment; :52 voiceOptions useMemo; :164-173 Field + select
Read prompts/ad-1202-s1b-the-bridge-stations.md:505,878   1b M0 S2 exception; section 25a amendment
Grep -c getServerPiperVoices            55 files, 60 occurrences (A1)
Grep getServerPiperVoices __tests__     every hit a mock key or a comment; values vi.fn(async () => null) except
                                        GamePanel :11 async () => [] and langFilter :12 array
Grep importOriginal audio/voice         9 files; 7 carry the key (10B.3), IntentSurface.{bf812,refusalNotAgentTurn} do not
Grep vi.mock ProfileInfoTab             9 files mock it (navigationPaths, hostPaths, ProfileLessonsTab, lessonsNav, escape,
                                        focus, copyLink, chrome, AgentProfilePanel.test)
Grep import ProfileInfoTab|AgentProfilePanel in __tests__   24 files (M2 gate built from these)
Grep ports ui/{playwright,vite}*.config.ts   5173, 5187, 5189, 5191, 5193, 5195, 5197, 5199; 4 dynamic
Read ui/playwright.ad1308s2b.config.ts, ui/vite.ad1308s2b.config.ts     template for 9.5
Read ui/e2e/ad1308s2b-band.spec.ts:140-240   fixtures :159-193; beforeEach :213-221; afterEach :223-232
Read ui/e2e/_helpers.ts:96-135,188-229,470-489   options; route handler (deniedHttp :226); openEmptyOneToOne :478
Grep ui/e2e openAgentProfile            agent-telemetry :354, audio-output-control :91, consulted-evidence :268/:291,
                                        live-tool-progress :261, _helpers :483 (none in conversation-viewport)
Read ui/e2e/conversation-viewport.spec.ts:1270-1289   canvas test (draft cite was stale)
Grep useStore.ts                        :740/:1906 openAgentProfile; :3311 agentType: a.agent_type
Read singleEntry.guard.ad1308.test.ts:1-45   scans /src only, excludes tests (:9-12)
Grep convertedAreas.guard.test.ts       Bridge files only (A10)
Read ui/tsconfig.json                   include ["src"], noEmit; 2b's gates use npx tsc -b
Read THIRD_PARTY_LICENSES.md:198-205    Kokoro section :199; weights Apache-2.0 :201; voices-v1.0.bin :203;
                                        License posture :204
Grep reference-projects.md              :83 Kokoro row, last reviewed 2026-11-28
Grep PROGRESS.md / DECISIONS.md         2b top entries :3 / :13; AD-738f S1 :250 / :491
gh issue view 2034                      OPEN, 66 items; F44-F48 at body :143-159; highest F65
gh issue list --search "voice-profile language"   (A7)
```
No test, build, install or type-check was run for this revision (host reserved for the 2b gate).

---

## 17. Tracking

Part A (M4):
- `THIRD_PARTY_LICENSES.md`, Kokoro section, a new bullet after the License posture bullet (`:204` at `70ba99d1`; match by content, the section heading is `## Kokoro speech: kokoro-onnx, Kokoro-82M, and its phonemizer (AD-738g)`): `- Voices (AD-738f S2): the 28 English voices in voices-v1.0.bin are voices of the Apache-2.0 Kokoro-82M release; the model card does not say which training audio made which voice, and the HXI profile picker says so (src/probos/audio/tts/kokoro_catalogue.py). No new package or licence.` The License posture bullet is not edited.
- `docs/research/reference-projects.md:83`: Last reviewed `<S2a date>`, depth `checked`; append `AD-738f S2 contract prompts/ad-738f-s2-the-voice-catalogue-and-picker.md: VOICES.md grades of the 28 English voices and the model card's training-data statement (licence per voice).`
- `PROGRESS.md`: a new top entry (above the newest, in the shape of the AD-1308 2b entry at `:3`): `**AD-738f S2a (<date>), #1868 -- the Kokoro catalogue route and the proposal prompt.**` with one paragraph: what the Captain sees after a restart under `tts.backend: kokoro`, that nothing changes on other backends, and the contract path.
- `DECISIONS.md`: a new top entry `### AD-738f S2 -- the Kokoro catalogue, the profile picker with licences, the proposal prompt (<date>, #1868)` above the newest entry, with D1-D10 in one line each.

Part B (M4): `PROGRESS.md` a new top entry `**AD-738f S2b (<date>), #1868 -- the profile voice picker with licences; UI only.**` (rebuild `ui/dist`, no restart); roadmap row 826 unchanged until the orchestrator closes #1868; the `DECISIONS.md` S2 entry gains `S2b built (<date>).`; the orchestrator ticks F48 in #2034.

## 18. Acceptance criteria (a Builder can run every line)

Part A:
1. `pytest tests/test_ad738f_s2_voice_catalogue.py -n 0 -q`: 17 passed.
2. 7A's M3 consumer set passes unchanged (`test_bf291_piper_voice_catalog.py`, `test_ad738f_per_agent_voices.py`, `test_ad738g_kokoro_voice.py`, `test_ad718a_*`, `test_ad718c_wake_phrase.py`, `test_ad1343_*`).
3. `git diff origin/main -- config/` is empty; no config model changed.
4. Mutation table 8A: every mutant fails its named test.
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

Part B:
1. `rg -n getServerPiperVoices ui/src` prints nothing; `rg -l getServerVoiceCatalogue ui/src` lists `voice.ts`, `ProfileInfoTab.tsx`, the two new test files and the 52 migrated files (56 + any file M0 added).
2. The two new Vitest files: 16 passed; M1's and M2's gates pass; `npx tsc -b` clean.
3. `npx playwright test -c playwright.ad738f.config.ts`: 2 passed; `escapedHttp`, `escapedSockets`, `browserErrors` empty.
4. With a null catalogue the profile's Voice section renders no element or attribute it did not render on S2b's base (P6, B2).
5. Mutation table 12B: every mutant fails.
6. `git diff <base> -- ui/src/components/bridge/BridgeEnvironment.tsx` is empty.
7. No file under `D:\ProbOS\ui\dist` changed; `config/system.yaml` untouched.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 19. Order and readiness

- **Part A (S2a) can start now.** It touches no UI file and nothing 2b changes; its anchors are identical on `bad0887e` and `70ba99d1`. Branch from `origin/main` after 2b merges (expected about 22:15Z 2026-12-04) so the `PROGRESS.md`/`DECISIONS.md` top entries do not conflict, or merge main before its gate. Its M1-M3 pytest runs wait for the orchestrator's "host free for tests" (2b's gate held the host at drafting).
- **Part B (S2b) waits for** Part A merged **and** 2b merged (two of its 52 migrated files, `AgentProfilePanel.chrome.ad1308s2b.test.tsx` and `ShipNav.ad1308s2b.test.tsx`, and 9.5's template arrive with 2b). M0 (13B) re-checks both. It needs no further AD-1202 slice.
- Merge conflicts to expect: none in code. A later AD-1308 or AD-1202 slice that adds a test mocking `audio/voice` before S2b merges adds a file to the migration; M0's `rg -l` comparison names it.

## 20. Review brief (paste to the Diff Reviewer)

Claim: under `tts.backend: kokoro` the voices route lists the 28-voice catalogue with licences, the profile picker shows only those voices, and the proposal prompt lists them; every other backend is unchanged. Consumers that must accept it: the BF-291 Piper picker and its tests; `KokoroBackend.resolve_voice`; the AD-718a parser and endpoint; every Vitest file that mocks `audio/voice` (factory and `importOriginal` shapes). Properties to verify:
1. For `piper` and `browser`, the route's JSON and the picker's DOM are what they were on the base.
2. Every id the route lists is one `resolve_voice` returns unchanged; no id outside `KokoroVoiceId` can be listed.
3. No licence, grade or provenance string is stated that VOICES.md or the model card does not support.
4. `kokoro_role_voices` and `resolve_voice` cannot disagree.
5. The proposal prompt is byte-identical unless Kokoro is enabled.
6. No new request on mount; no `POST /api/avatars/tts` on `browser`.
7. The rename is complete (`rg`), including the 7 `importOriginal` files, and no test assertion changed except the two mocked values in 10B.3.
8. `BridgeEnvironment.tsx` is unchanged.

## 21. The Captain's live check

**After Part A** (only when he chooses to restart; his vessel must have `tts.backend: kokoro`, `tts.enabled: true`; about three minutes):
1. Restart the vessel. Open `/api/avatars/tts/voices` on the vessel's HXI address: `backend` is `kokoro`, 28 voices, each with `license: "Apache-2.0"` and a grade; `role_voices.counselor` is `af_bella` (or his override).
2. Open a crew member's room, Profile tab, **Propose voice**: the proposal names a Kokoro id such as `bf_emma` (the prompt now lists them). Approve it and press **Test**: that voice speaks.

**After Part B** (after he rebuilds `ui/dist`; no restart; about two minutes):
1. Open Ezri's room, Profile tab, Voice: the list shows Kokoro voices with gender, accent and grade; the first entry reads `Role voice (af_bella)`; the text below says `License: Apache-2.0` and what the model card does not say.
2. Pick `bf_emma`, press **Test**: Ezri speaks in that voice; another counselor still speaks `af_bella`.
3. A crew member whose stored voice is a browser name shows it as `(not a Kokoro voice)`.

With `tts.backend` other than `kokoro`, he sees nothing different. The Bridge's Environment voice select is unchanged: it still lists browser voices.

## 22. What this does NOT change

The PUT and `SetVoiceProfileRequest` (D10, F44); `tts.kokoro.agent_voices` (config-only, D5); the Bridge voice select and its comment (D9); Piper's per-voice licences (F46); Kokoro installation checks (F45); the parser; `POST /api/avatars/tts`; the client's pitch and rate handling (S1 blind spot b); the settings registry; `config/system.yaml`; non-English Kokoro voices; the AD-738g License posture.

## 23. Follow-ups (F44-F48 filed in #2034; new ones from F72)

| # | Finding | Evidence (re-checked 2026-12-04) | Owner | Status |
|---|---|---|---|---|
| F44 | The voice-profile PUT resets a stored `language` to `"en"` | `api_models.py:335-347`; `routers/agents.py:461-467`; `crew_profile.py:127` (unchanged) | BF after duplicate search | holds; filed (#2034 `:145`); A7 found no other issue |
| F45 | The Kokoro catalogue is listed when Kokoro is not installed; every sentence then degrades with a WARNING | `kokoro_backend.py:207-213` (unchanged); route has no install check | AD-738g follow-up | holds; filed (`:148`) |
| F46 | Piper voices show no licence; the config docstring still promises "a license display in the per-agent voice selector" | `experience.py:1066-1069` (unchanged) | AD-738 Piper follow-up | holds; filed (`:151`) |
| F47 | No HXI control for `tts.kokoro.agent_voices` | D5 | Only if the Captain asks | holds; filed (`:154`) |
| F48 | The `voice.ts` comment at `:798-800` describes `voice_name` as a Piper name only | `voice.ts:798-800` (unchanged) | "fold into the next `voice.ts` change" | **closed by S2b 9.1b**; the orchestrator ticks it after merge (`:157`) |
| F72 | A stored-name check that compared names case-insensitively would pass P4: the picker is case-sensitive like the server (`resolve_voice`: `voice_override in KOKORO_VOICES`), and no case stores `AF_BELLA` | M5 review, hypothesis 1; mutant X3 at `ProfileInfoTab.tsx:162` survives the nine cases (12B campaign record); P3, injected-only | S2b follow-up: an `AF_BELLA` row in P4 | built; to be filed in #2034 at S2b's merge |
| F73 | A proposal mark that treated a prefix of a catalogue id as a member would pass P8: a proposal `bf_em` would carry no mark although the server ignores it | M5 review, hypothesis 2; mutant X4 at `ProfileInfoTab.tsx:645` survives the nine cases; P3, injected-only | S2b follow-up: a marked `bf_em` step in P8 | built; to be filed in #2034 at S2b's merge |

The S2b build adds F72 and F73 (above), both from M5's review; the orchestrator files them in #2034 at S2b's merge, where it also ticks F48. #2034's highest filed item before them is F71.

## 24. Prior Art and Blind Spots

| Source | Decision | Why |
|---|---|---|
| hexgrad/Kokoro-82M VOICES.md (https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md, fetched 2026-12-03) | **Absorb** | Grades and traits for all 28 English voices; "grades are intended to be estimates of the quality and quantity of its associated training data" |
| hexgrad/Kokoro-82M model card (https://huggingface.co/hexgrad/Kokoro-82M, fetched 2026-12-03) | **Absorb** | `license: apache-2.0`; training data "permissive/non-copyrighted", including synthetic audio from closed TTS models; CC BY datasets named only for Japanese and French. Basis of D2's note |
| Kokoro-FastAPI `GET /v1/audio/voices` (https://github.com/remsky/Kokoro-FastAPI) | **Adapt** | Lists voices as objects with an id; ProbOS keeps its existing route and adds metadata per object |
| rhasspy/piper voice licensing (https://github.com/rhasspy/piper/discussions/271; https://huggingface.co/rhasspy/piper-voices) | **Considered, deferred** (F46) | Per-voice licences follow each dataset's MODEL_CARD; a Piper licence column needs per-file parsing, out of scope |
| Internal: AD-738f S1 (D6, D8, blind spot a), BF-291, AD-718a/718e, AD-738g; AD-1308 2b's spec shape | **Absorb** | Precedence, the per-call `voice_name` path, the Lang filter, the licence posture; the isolated-spec template |
| `docs/research/reference-projects.md` (date used 2026-12-04) | Kokoro row last reviewed 2026-11-28, interval 180: not overdue. This revision is a drift refresh; no new external search was made (the 2026-12-03 sources stand). S2a updates the row (section 17). | |

Blind spots: (a) an agent whose `agentType` the client does not know (empty) gets the ship's-voice label, which is what the server speaks; (b) the Lang filter shows only `en` under Kokoro, by design; (c) a proposal approved under Piper and later shown under Kokoro is marked, not rewritten; (d) two tabs open on one profile can PUT out of order, as today; (e) VOICES.md may change grades in a later release; c3 pins the 2026-12-03 reading, and a change is a deliberate edit with a new date; (f) "Apache-2.0" covers the weights; whether audio synthesised by closed providers carries their terms into a model is a legal question the picker does not answer; it states the fact; (g) new 2026-12-04: `importOriginal` mocks make a missed rename silent (10B.3), so the `rg` line is load-bearing, not a formality.

## 25. Risks not closed

1. Vitest's behaviour on a missing mocked export is relied on only through the rename; the `rg` acceptance closes the gap mechanically, and it is the **only** guard for the 7 `importOriginal` files.
2. jsdom renders `<select>` without layout; P1-P9 check options and attributes, and only the browser spec proves the real dropdown.
3. The browser spec's fixture table is a first guess (2b needed 16 keys beyond 2a's 8 after its first run); the Builder adds keys from `deniedHttp` with reasons. An unfixtured read is denied, not escaped, so it cannot fail the isolation assertions, but it can put an error state on the page.
4. A dynamic-port config (ad1174, ad1192, approval-ui, consulted-evidence) could draw 5201 while the ad738f spec runs; `strictPort` makes that a loud start failure, not a collision. Run the specs one at a time.
5. 2b is not merged at drafting; if its merge changes `AgentProfilePanel.tsx`, `_helpers.ts` or its spec pair, 13B's 2b check stops S2b's M0.
6. No test, type-check or build was run for this revision; every claim is from Read, Grep and `git`.

## 26. Revision log

**2026-12-04 (`claude-architect`), against `70ba99d1`:** header (Revised by, verified SHA, counts, numbering); D2 (`THIRD_PARTY_LICENSES.md:203`); D8 (52 files, `importOriginal`); D9 (premise re-checked: 1b shipped the corrected comment; 9.6 Bridge verify-only); D10 (F44 filed); new section 3a (License posture, consolidating D2 and THIRD_PARTY `:204`; the draft had no section of that name); 4B (BridgeEnvironment out, 9.1b in); 9.1b new (F48); 9.3/9.4 notes; 9.5 rebuilt on 2b's pair and spec (the draft's open-profile cite was stale); 9.6; 10B.3 (52 files, two mock shapes); 11B (substring filters, `tsc -b`, M2 consumer set); 12 (two audit rows); 13A (line numbers, a diff check); 13B (2b merged, inventory compare, ports); 14-16 rewritten; 17 (moved anchors, top entries); 18 (Part B 1, 4, 6); 19 (S2a now, S2b after S2a and 2b); 20 (properties 7, 8); 21 (rooms); 22; 23 (F44-F48 kept as filed, F48 closed by S2b, F72+); 24 (date, blind spot g); 25 (risks 1, 3-6). No decision reversed; no test case, mutation row or estimated test count changed except the migration count.

**2026-12-04 (orchestrator), S2a build (`805d7b0c`):** section 12's Part A cells filled with the built `file:line` ranges and test ids; section 8A's campaign record added (all 11 mutants killed). No decision, test case, mutation row or estimated count changed.

**2026-12-05 (orchestrator), S2b build (`e0de96e2`):** section 12's Part B cells filled with the built `file:line` ranges and test ids, and 12B's campaign record added (the 13 rows killed; X1 and X2 added and killed; X3 and X4 survive and are F72 and F73). Amendments made during the build, each after a review finding or a Builder note, none reversing a decision: 9.1's type comment (M1 review, round 1: "server TTS off" gives a null catalogue under Kokoro only, while Piper lists its files whatever `enabled` says); 9.1b (M1 review, round 1: Piper resolves a model under `tts.voices_dir`, default `tools/piper/voices/`, not a fixed directory); 9.2 (M2: the picker row has no `license` field, nothing read it); 9.5's B2 title (M3: "Test sends no synthesis request", because Test makes one status read before it speaks); 10B.2's P4 and P8 (M5: a name with a Kokoro id's shape that the catalogue does not list); 12B's rows X1 and X2 (M5). Beyond the contract's text the Builders added: the browser spec's `beforeAll` warm-up (without it a cold Vite cache fails the first test; measured), three fixture keys after the spec's first run (`GET /api/capability-requests/actionable`, `GET /api/skill-requests?status=pending`, `GET /api/wardroom/dms`), five reads left denied (`GET /api/config`, `/api/lessons/status`, `/api/perception/budget`, `/api/system/extensions`, `/api/voice/health`) as 2b does; and in the picker's tests a fourth P2 row, three P4 rows (a fourth at M5), a second P3 step, a no-mark check at the end of P6 and P7, and a third P8 case (a fourth at M5). The Vitest cases are the contract's: V1 to V7 and P1 to P9 (16), and the browser spec has its two tests. The header's numbering and estimated-tests lines follow (F72 and F73; X1 and X2). The record of the reviews, the files and the logs is #1868's S2b evidence comment (7433499944).
