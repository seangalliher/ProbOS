# BF-1012 (#1899): Kokoro speaks each intent at its own speed, and the intent check reports what the voice delivered

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Status:** Ready for build (one batch: milestones M1, M2, M3; one PR; one broad gate)
**Base:** main `4b0f39426dfcccb8e9d63cbe1b075f61cb89198d` (the merge of #1903). The contract was verified at `3e2865002f383272b071da1be32d5ae9cef19d10`; nothing under `src/`, `tests/`, `scripts/`, `.github/`, `pyproject.toml` or `uv.lock` changed between the two (`git diff --name-only`: only `ui/`, `prompts/`, `PROGRESS.md` and the AD/BF ledger pair), so every Python anchor below holds at the build base. (Header lines updated by the orchestrator when the branch was cut; the Architect's text below is unchanged.)
**Issue:** #1899 (BF-1012). Lane: HXI speech (AD-738g #1662, AD-738f #1868). Groundwork for AD-1371 (#1897).
**Dependencies:** none. BF-1011 merged as #1903 and shares no file with this prompt.
**Estimated tests:** about 45 new (3 new files), 3 changed expectations in existing files, 0 deleted.
**Design of record:** the Architect's read-only consult of 2026-11-28 (session `8adc8729-1d9d-4ac9-8789-fa76bf77b0c2`). Every anchor below was re-read at `3e286500` for this prompt. Where this prompt differs from the consult, it says so (see **Changes from the consult**).

---

## Problem

1. **Six of eight intents sound the same on Kokoro.** `kokoro_speed` (`src/probos/audio/tts/kokoro_backend.py:73-76`) is `base / length_scale`, with the length scale taken from AD-738e-1's Piper table (`src/probos/audio/tts/prosody.py:22-29`). That table has entries only for `concerned` (1.05), `excited` (0.92) and `formal` (1.0). So warm, apologetic, formal, playful, reassuring and neutral are all spoken at the base speed. The live log has three speeds only (issue #1899 A; consult A8: 504 lines at 1.00, 41 at 0.95 or 1.09).
2. **The check says 1.00 on every path.** `apply_divergence_check` recomputes the modulation with the parsed intent (`src/probos/avatars/divergence_detector.py:470-477`), so `intent_<tag>` always fires and `compute_divergence` (`:305-354`) always gets the Jaccard score 1.0. The score compares rule names. It says nothing about the audio.
3. **The agent never sees the reply's figures.** The next-turn note (`src/probos/cognitive/cognitive_agent.py:7147-7181`) names the intent, the rules, the signed divergence and the "match score", and nothing else. The snapshot line `applied_modulation: rate=…, pitch=…` (`:7121-7125`) comes from a snapshot taken before the reply is composed (`src/probos/routers/agents.py:3664-3666` → `cognitive_agent.py:7095`, no intent). It looks like the reply's modulation, but it is not.
4. **A stale result stands in for an untagged reply.** `divergence_results[agent_id]` has one writer (`divergence_detector.py:496`) and nothing clears it. The early return at `:462-463` leaves the previous reply's result in place. So `step_9_emotion_resolve` (`src/probos/cognitive/dm/reply_pipeline.py:2705-2725`) sends the previous reply's emotion to TTS, and the next note calls it "your last reply".

## Solution

Three milestones, one batch.

- **M1. Per-intent Kokoro speed (mapping M1).** `kokoro_speed(base, emotion) = clamp(base × rule_rate, 0.5, 2.0)`. The rate comes from the manifest's `intent_rules` (the table the browser and the check already read), through a new public accessor `intent_rule_factors` in `avatars/telemetry.py`. With no emotion, or an unknown one, the speed is `base`. Kokoro stops using the Piper table. Neither the Piper table nor `PiperBackend` changes.
- **M2. A delivery record, read-only on trust and Hebbian (scoring option B).** The check stays byte-identical: same `compute_divergence`, same match, signed divergence and magnitude, same trust and Hebbian calls. At score time a pure planner, `plan_speech_delivery(tts_cfg, emotion)`, records what the configured server voice can deliver of the intent's rule: backend, speed, requested and delivered dimensions, and whether the speed was clamped. It goes on `DivergenceResult.delivery`, a new defaulted field that neither the trust block nor the Hebbian block reads. The next-turn note and the history note both show it, and the old "match score" is relabelled "rule match". M2 also pops the stale result on the early return, and relabels the snapshot line as the voice baseline.
- **M3. Observed synthesis.** `TTSResult` gains an optional `speed`, which Kokoro fills with the speed it sent. When the speaker's `agent_id` resolves, the TTS route records one `TtsObservation` per agent: backend, emotion, speed, sentences synthesized and sentences degraded. When that record matches the scored reply, the next-turn note says "synthesized by Kokoro at speed 0.96 over 3 sentences". Otherwise it says "planned for …; no synthesis was recorded".

**Rejected heavier designs (one line each):**
- *Feed the delivery fraction into trust and Hebbian (options A, A′, C).* It turns voice limits into trust movement, which AD-727 rule 1 and rule #8 protect against, and it would be a Captain decision.
- *Defer scoring until after the audio (option D).* It adds an async trust write and keying races, and the issue does not need it.
- *A second, reviewed Kokoro table (mapping M2).* It is a second source that would drift from what the check reports.
- *A per-reply token from the chat response to the TTS body.* AD-1371 S2 needs per-reply keying and will add it then. Here, matching on agent, emotion and time is enough.
- *Volume through `audio.volume` on server audio.* The server cannot observe it (follow-up e).

## Departures from the issue (quote this in the PR and on #1899)

> **1. Trust and Hebbian weights keep reading the rule match, which this change leaves as it was.** The issue's fix 2 says "the trust and Hebbian wiring reads the corrected score". This change does not do that. The intent check's inputs to trust and Hebbian weights are byte-identical to before for every intent, on every voice. What the voice could deliver is reported in a separate **delivery** record that trust and Hebbian weights never read. Why:
>
> (a) The rule match has never moved trust. It is 1.00 with magnitude 0 on every path, so no trust write has ever come from it, and Hebbian always strengthens.
>
> (b) If trust read the delivery figure, a voice's limits would move an agent's trust. Kokoro cannot change pitch, so every `apologetic` reply would score 0.00 and then get a trust reward or a trust penalty, decided by the agent's unrelated operational state. AD-727 rule 1 lets the divergence detector touch trust only for reasoning-versus-output divergence. Rule #8 exists so that renderer limits do not become identity failures.
>
> (c) Making the trust signal meaningful is new trust behaviour, and that needs the Captain's decision. It is filed separately (follow-up b).
>
> The issue's acceptance line "an intent whose pitch can't be expressed doesn't score 1.00" is met by the delivery figure: Kokoro `apologetic` reads "0 of 2 changes delivered". The 1.00 is now labelled "rule match", so it no longer reads as a claim about the audio.
>
> **2. The avatar snapshot's line is labelled as the voice baseline; it is not given the reply's intent.** The snapshot is taken before the reply is composed, so it cannot know the reply's intent. The reply's figures are in the check line. The issue allowed either choice.
>
> **3. The issue's out-of-scope line, "the browser speech path already applies rate and pitch", does not hold for intents.** The browser's only production call to `applyEmotionalModulation` passes no intent (`ui/src/audio/voice.ts:884`). It is not fixed here, because this change is server-side only. It is filed separately (follow-up a). On the browser path the delivery line says the server does not observe what the browser applies.
>
> **4. The note's wording differs slightly from the issue's example.** It reads "Delivery: synthesized by Kokoro at speed 0.98 over 3 sentences. The rule's pitch 1.04 was not applied. Kokoro has no pitch or volume control. 1 of 2 changes delivered."

## Changes from the consult (decided here)

| # | Consult | This prompt | Reason |
|---|---|---|---|
| C1 | S3 edits `piper_backend.py` to report `TTSResult.speed` | **Piper is not edited.** `TTSResult.speed` defaults to `None`. Piper's note figure is its planned speed, which equals what Piper uses by construction: both read `resolve_prosody_overrides` and `tts.length_scale`. | The Captain's direction keeps `PiperBackend` out of scope. |
| C2 | History note says "… changes delivered" | A **planned** line says "… can be delivered on this voice" and "cannot be applied". A **synthesized** line says "… delivered" and "were not applied". | A history entry is written at score time, before any audio exists, so "delivered" there would claim an event that has not happened. The Captain's live check is reworded to match (see **Captain's live check**). |
| C3 | Note "Degraded" and "mixed backend" cases | The record is keyed on (agent, backend, emotion) and starts again when any of them changes. A backend switch in the middle of a reply keeps the last backend. Degraded sentences are counted. | A config switch in the middle of a reply is not a supported operation, and "mixed" wording would add a branch nothing exercises. |
| C4 | Possible `SelfImageTab.tsx` type change | **No UI change.** The panel renders `entry.note` only (`ui/src/components/profile/SelfImageTab.tsx:402`). The vitest fixture's note is a literal, so it stays green. | Smallest change. The new `delivery` key is additive JSON, and the UI ignores keys it does not know. |
| C5 | `SpeechDelivery` field list | Adds `emotion`, `planned_at` (excluded from equality), and the rule factors. Drops `observed`, because observation is a separate record. | Matching needs the emotion and the time. Equality must not depend on a timestamp. |

---

## Implementation

Every milestone stays green on its own. Run only that milestone's focused gate (below). The full suite runs once, as the broad gate, in the main session.

### Section 0: Event Types

None. This BF adds no `EventType` value.

### M1. Section 1: `intent_rule_factors` accessor (`src/probos/avatars/telemetry.py`)

Insert after `INTENT_RULES` (ends at `:272`) and before `def _clamp` (`:275`). `dataclass` is already imported (`:46`).

SEARCH:
```python
    for name, entry in _MANIFEST["intent_rules"].items()
}


def _clamp(value: float, bounds: tuple[float, float]) -> float:
```
REPLACE:
```python
    for name, entry in _MANIFEST["intent_rules"].items()
}


@dataclass(frozen=True)
class IntentRuleFactors:
    """BF-1012 (#1899): one intent rule's multiplicative factors (``intent_rules`` in the manifest)."""

    rate: float
    pitch: float
    volume: float


def intent_rule_factors(emotion: str | None) -> IntentRuleFactors | None:
    """BF-1012 (#1899): the manifest rule for a v1 emotion name, or ``None`` for ``None``, ``""`` or an
    unknown name. Pure; the one public read of ``INTENT_RULES`` for the TTS backends and the delivery
    record, so they and the browser read one table."""
    if not emotion:
        return None
    rule = INTENT_RULES.get(emotion)
    if rule is None:
        return None
    return IntentRuleFactors(rate=rule["rate"], pitch=rule["pitch"], volume=rule["volume"])


def _clamp(value: float, bounds: tuple[float, float]) -> float:
```

### M1. Section 2: `kokoro_speed` from the rule rate (`src/probos/audio/tts/kokoro_backend.py`)

2a. Imports (`:27-31`). Remove the `prosody` import, because its only use is `:75`, and add the accessor:

SEARCH:
```python
from probos.audio.tts.backends import TTSResult
from probos.audio.tts.piper_backend import anchor_install_path, resolve_executable_path
from probos.audio.tts.prosody import resolve_prosody_overrides
from probos.audio.tts.resident import KokoroWorkerKey, PiperOutcome, VoiceSynthesisService
```
REPLACE:
```python
from probos.audio.tts.backends import TTSResult
from probos.audio.tts.piper_backend import anchor_install_path, resolve_executable_path
from probos.audio.tts.resident import KokoroWorkerKey, PiperOutcome, VoiceSynthesisService
from probos.avatars.telemetry import intent_rule_factors
```

2b. The function (`:73-76`):

SEARCH:
```python
def kokoro_speed(base: float, emotion: str | None) -> float:
    """AD-738e-1's per-emotion ``length_scale`` as a Kokoro speed: ``base / length_scale``, clamped."""
    length_scale = resolve_prosody_overrides(emotion).get("length_scale", 1.0)
    return min(SPEED_MAX, max(SPEED_MIN, base / length_scale))
```
REPLACE:
```python
def kokoro_speed(base: float, emotion: str | None) -> float:
    """BF-1012 (#1899): the base speed times the intent rule's rate, clamped to kokoro-onnx's range.

    The rate is the manifest's ``intent_rules`` entry (``intent_rule_factors``), the table the browser
    and the intent check read. No rule (``None``, empty or an unknown name): the base. Kokoro has no
    pitch or volume input, so the rule's pitch and volume are not applied (the delivery record says so).
    AD-738e-1's ``length_scale`` table is Piper's alone and is not read here.
    """
    factors = intent_rule_factors(emotion)
    rate = factors.rate if factors is not None else 1.0
    return min(SPEED_MAX, max(SPEED_MIN, base * rate))
```

Do not change `synthesize` in M1. It already sends `kokoro_speed(...)` (`:162`) and logs `speed=%.2f` (`:168-172`).

**Import check.** `probos.avatars.telemetry` imports `probos.avatars.dsl`, `probos.bridge_alerts` and `probos.types` (`telemetry.py:41-56`), not `probos.audio`, so there is no import cycle. `probos/avatars/__init__.py` is empty. Neither `audio` nor `avatars` is in `tests/test_layer_boundaries.py` `LAYER_MAP` (`:16-27`). If the M1 gate shows an `ImportError` or a cycle, hard stop and report it. Do not move the import inside the function to hide it.

### M1. Section 3: config docstring (`src/probos/config_models/experience.py:662-664`)

SEARCH:
```python
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    """Speech rate (kokoro-onnx accepts 0.5 to 2.0). The AD-738e-1 per-emotion ``length_scale``
    divides it, clamped to the same range."""
```
REPLACE:
```python
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    """The Captain's base speech rate (kokoro-onnx accepts 0.5 to 2.0). BF-1012 (#1899): a reply's
    intent multiplies it once by its rule rate (``intent_rules`` in ``modulation_manifest.json``),
    clamped to the same range."""
```

Edit the attribute docstring only. Do **not** add `Field(description=...)` and do not touch the class docstring. Do not edit `config/system.yaml`.

**Config facade and generated reference: expected no change.**
- `gen_config_reference.py` documents each field from `Field(description=...)` (`scripts/gen_config_reference.py:4-5`, `:170`) and each class from its docstring summary (`:155`). The `speed` row has an empty description today (`docs/development/config-reference.md:2076`).
- `check_config_facade.py` digests `model_json_schema()` (`scripts/check_config_facade.py:976-981`). Pydantic puts attribute docstrings into the schema only under `use_attribute_docstrings=True`, and `src/probos` sets it nowhere (grep below). So `schema_sha256` does not move.

Run both checks after Section 3. **Expected:** exit 0, and `git status` shows no change to `docs/development/config-reference.md` or `docs/development/config-facade-baseline.yaml`.
```powershell
$env:PYTHONPATH = "D:\ProbOS-worktrees\<bf-1012-worktree>\src"
D:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py --check
D:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --check
```
If either fails, that contradicts the analysis above. **Hard stop** and report the output. Do not run `--update-baseline` or regenerate the reference without the Architect's word.

### M1. Section 4: tests whose expectations change (`tests/test_ad738g_kokoro_voice.py`)

Grep the lines first. Update them, never delete them, and put the reason inline:
- `:474`: `assert kokoro_speed(1.0, "concerned") == pytest.approx(1 / 1.05)` becomes `pytest.approx(0.92)`, with `# BF-1012 (#1899): base × the manifest rule rate, no longer base / Piper length_scale`.
- `:475`, `:476` and `:483` stay as they are. `2.0 × 1.05` still clamps to 2.0, and `0.5 × 0.92` still clamps to 0.5.
- `:772` (`test_t1_post_tts_speaks_kokoro_through_the_real_worker_loop`): `pytest.approx(1 / 1.05)` becomes `pytest.approx(0.92)`, with the same comment.

### M1. Section 5: new `tests/test_bf1012_kokoro_intent_speed.py`

Copy the minimal fakes (`_RecordingService`, `_installed`) from `tests/test_ad738g_kokoro_voice.py:98-119` into this file. Do not import them from another test module.

| Test | Asserts |
|---|---|
| `test_each_intent_speaks_at_base_times_its_rule_rate[<intent>]` (8 ids, the intent names) | `kokoro_speed(1.0, e) == pytest.approx(EXPECTED[e])` with the literal table warm 0.98, concerned 0.92, excited 1.05, apologetic 1.00, formal 0.97, playful 1.03, reassuring 0.96, neutral 1.00; **and** `== pytest.approx(INTENT_RULES[e]["rate"])` |
| `test_the_backend_sends_and_logs_each_intents_speed[<intent>]` | `KokoroBackend(cfg, service=svc).synthesize("Hi.", emotion=e)`: `svc.calls[0][3]["speed"] == approx(EXPECTED[e])`, and `caplog` holds `f"speed={EXPECTED[e]:.2f}"` |
| `test_no_or_unknown_emotion_keeps_the_base` | base 1.3 with `None`, `""`, `"feisty"`, `"FORMAL"` gives 1.3 |
| `test_the_base_is_multiplied_once` | `kokoro_speed(1.5, "reassuring") == approx(1.44)` |
| `test_the_speed_is_clamped_to_kokoros_range` | `(2.0, "excited")` gives 2.0, and `(0.5, "concerned")` gives 0.5 |
| `test_intent_rule_factors_reads_the_manifest` | `apologetic` gives `(1.0, 0.96, 0.94)` as rate, pitch, volume. `None`, `""` and `"feisty"` give `None`. The result is frozen (assigning to it raises `FrozenInstanceError`). |
| `test_reassuring_and_playful_differ` | the Captain's pilot pair: 0.96 versus 1.03 |

**M1 focused gate:**
```powershell
D:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1012_kokoro_intent_speed.py tests/test_ad738g_kokoro_voice.py tests/test_ad738e_1_per_emotion_prosody.py tests/test_ad738f_per_agent_voices.py tests/test_ad738g_s2_kokoro_prewarm.py tests/test_ad722_avatar_telemetry.py tests/test_ad722a7_intent_actuator.py -n 0 -q
```
Then run the two config checks from Section 3.

---

### M2. Section 6: new module `src/probos/audio/tts/delivery.py`

Full file. Section 6 defines `TtsObservation`, `matching_observation` and `describe_delivery`. M3 adds their producer, and only M3's `record_tts_synthesis` writes observations.

```python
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

    One per agent, volatile (``runtime.tts_observations``). ``speed`` is the last speed a backend
    reported (``TTSResult.speed``); ``None`` when none did (Piper reports none; every sentence degraded).
    """

    backend: str
    emotion: str | None
    speed: float | None
    sentences_ok: int
    sentences_degraded: int
    first_at: float
    last_at: float


def plan_speech_delivery(tts_cfg: Any, emotion: str, *, planned_at: float) -> SpeechDelivery | None:
    """The delivery the configured voice can give ``emotion`` (a v1 name). ``None`` when ``tts_cfg`` is
    not a ``TTSConfig`` (test runtimes, a runtime without TTS config). Pure; never raises for a
    ``TTSConfig``."""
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
    """``observation`` when it is this reply's synthesis (same backend and emotion, started after scoring)."""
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
    the next-turn note says when nothing was synthesized; a history entry (written at score time) does not.
    """
    if delivery.backend == "browser":
        return "Delivery: spoken by the browser voice; the server does not observe what the browser applies."
    name = _DISPLAY[delivery.backend]
    synthesized = observation is not None and observation.sentences_ok > 0
    speed = observation.speed if synthesized and observation.speed is not None else delivery.speed
    verb = "synthesized by" if synthesized else "planned for"
    if delivery.backend == "kokoro":
        lead = f"Delivery: {verb} Kokoro at speed {speed:.2f}"
        if delivery.clamped:
            lead += f" (clamped to {SPEED_MIN:.1f}-{SPEED_MAX:.1f})"
    else:
        lead = f"Delivery: {verb} Piper at length scale {delivery.length_scale:.2f} (speed {speed:.2f})"
    if synthesized:
        n = observation.sentences_ok
        lead += f" over {n} sentence{'s' if n != 1 else ''}"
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
        m, k = len(delivery.requested), len(delivery.delivered)
        noun = "change" if m == 1 else "changes"
        parts.append(
            f"{k} of {m} {noun} delivered." if synthesized
            else f"{k} of {m} {noun} can be delivered on this voice."
        )
    if observation is not None and observation.sentences_degraded:
        total = observation.sentences_ok + observation.sentences_degraded
        parts.append(f"{observation.sentences_degraded} of {total} sentences fell back to the browser voice.")
    if report_missing_synthesis and not synthesized:
        parts.append("No synthesis was recorded for this reply.")
    return " ".join(parts)
```

**Pinned strings** (tests assert these exactly; base speed 1.0, Piper `length_scale` 1.0):

| Case | `describe_delivery(...)` |
|---|---|
| Kokoro `apologetic`, planned, next-turn note | `Delivery: planned for Kokoro at speed 1.00. The rule's pitch 0.96 and volume 0.94 cannot be applied. Kokoro has no pitch or volume control. 0 of 2 changes can be delivered on this voice. No synthesis was recorded for this reply.` |
| Kokoro `apologetic`, 2 sentences synthesized at 1.0 | `Delivery: synthesized by Kokoro at speed 1.00 over 2 sentences. The rule's pitch 0.96 and volume 0.94 were not applied. Kokoro has no pitch or volume control. 0 of 2 changes delivered.` |
| Kokoro `warm`, 3 sentences at 0.98 | `Delivery: synthesized by Kokoro at speed 0.98 over 3 sentences. The rule's pitch 1.04 was not applied. Kokoro has no pitch or volume control. 1 of 2 changes delivered.` |
| Kokoro `neutral`, history | `Delivery: planned for Kokoro at speed 1.00. The rule for `neutral` asks for no change.` |
| Piper `concerned`, history | `Delivery: planned for Piper at length scale 1.05 (speed 0.95). 1 of 1 change can be delivered on this voice.` |
| Piper `warm`, history | `Delivery: planned for Piper at length scale 1.00 (speed 1.00). The rule's rate 0.98 and pitch 1.04 cannot be applied. Piper has no pitch or volume control. 0 of 2 changes can be delivered on this voice.` |
| Browser (any) | `Delivery: spoken by the browser voice; the server does not observe what the browser applies.` |
| Kokoro `reassuring`, 1 ok and 2 degraded | `… over 1 sentence. The rule's pitch 0.98 was not applied. Kokoro has no pitch or volume control. 1 of 2 changes delivered. 2 of 3 sentences fell back to the browser voice.` |

### M2. Section 7: `DivergenceResult.delivery` (`src/probos/avatars/divergence_detector.py`)

7a. Under `TYPE_CHECKING` (`:25-27`), add `from probos.audio.tts.delivery import SpeechDelivery  # BF-1012`.

7b. Add a field after `corrected` (`:178`). Defaulted after defaulted, so frozen-field ordering holds:
```python
    corrected: bool = False
    # BF-1012 (#1899): what the configured server voice can deliver of this intent's rule. READ-ONLY
    # on trust and Hebbian (AD-727 rule 1, rule #8): attached after scoring; never read by either block.
    delivery: "SpeechDelivery | None" = None
```
In `to_dict` (`:180-188`), add `"delivery": self.delivery.to_dict() if self.delivery is not None else None,` after `"corrected"`. Correct the docstring line "All fields required (no defaults)" (`:153-154`): it is stale since AD-722a-4. Name `corrected` and `delivery` as the defaulted fields.

7c. `DivergenceHistoryEntry.to_note` (`:213-226`). Reword the first sentence and append the planned delivery:
```python
        applied = ", ".join(self.result.applied_fired_rules) or "no_rules_fired"
        note = (
            f"Reply intended as `{self.result.intent_emotion}`: the rule check named `{applied}` "
            f"(rule match {self.result.match_score:.2f}, "
            f"signed divergence {self.result.signed_divergence:+.2f})."
        )
        if self.result.delivery is not None:
            from probos.audio.tts.delivery import describe_delivery
            note += " " + describe_delivery(self.result.delivery, report_missing_synthesis=False)
        return note
```
Update the docstring. "Came out as" claimed something about the output that the rule check does not observe.

7d. Pop the stale result on the early return (`:460-463`):

SEARCH:
```python
    snap = getattr(agent, "_last_self_avatar_snap", None)
    modulation = getattr(snap, "applied_modulation", None) if snap is not None else None
    if intent is None or modulation is None:
        return stripped
```
REPLACE:
```python
    snap = getattr(agent, "_last_self_avatar_snap", None)
    modulation = getattr(snap, "applied_modulation", None) if snap is not None else None
    if intent is None or modulation is None:
        # BF-1012 (#1899): this reply has no check, so the previous reply's result must not stand in
        # for it: step_9 would send its emotion to TTS and the next-turn note would call it "your last
        # reply". Trust, Hebbian and history are untouched on this path, as before.
        stale = getattr(runtime, "divergence_results", None)
        if stale is not None:
            stale.pop(agent_id, None)
        return stripped
```

7e. Attach the delivery after scoring, before storing (`:490-496`):

SEARCH:
```python
    if resolved_v1 != intent:
        result = dataclasses.replace(result, intent_emotion=intent)

    # Centralized per-agent store; volatile across restarts.
```
REPLACE:
```python
    if resolved_v1 != intent:
        result = dataclasses.replace(result, intent_emotion=intent)
    # BF-1012 (#1899): the delivery record rides on the result; match, signed divergence and
    # magnitude are already fixed above and the trust and Hebbian blocks below read only those.
    result = dataclasses.replace(result, delivery=_plan_delivery(runtime, agent_id, resolved_v1))

    # Centralized per-agent store; volatile across restarts.
```
Add the private helper near `_resolve_voice_profile_for_intent` (`:363`):
```python
def _plan_delivery(runtime: Any, agent_id: str, emotion_v1: str) -> "SpeechDelivery | None":
    """BF-1012: the delivery plan for this reply, or ``None``. Tier-2 log-and-degrade: a failure
    costs the note its delivery line, never the check, the trust write or the Hebbian write."""
    tts_cfg = getattr(getattr(runtime, "config", None), "tts", None)
    try:
        import time as _time
        from probos.audio.tts.delivery import plan_speech_delivery
        return plan_speech_delivery(tts_cfg, emotion_v1, planned_at=_time.time())
    except Exception:
        logger.warning("BF-1012: delivery planning failed for agent=%s; the note omits it", agent_id, exc_info=True)
        return None
```
**Do not touch** `compute_divergence`, the AD-722a-4 block, the trust block (`:589-621`) or the Hebbian block (`:623-631`). The AD-722a-4 `corrected_result` carries no delivery. That is out of scope, because its slot has no TTS reader (follow-up c).

### M2. Section 8: the next-turn note and the baseline label (`src/probos/cognitive/cognitive_agent.py`)

8a. The baseline label (`:7121-7125`):
```python
            mod_line = (
                f"  voice baseline (profile and operational rules, before any reply intent): "
                f"rate={mod.rate_factor:.2f}, pitch={mod.pitch_factor:.2f}\n"
                if mod is not None else "  voice baseline: unavailable\n"
            )
```
Do **not** rename `AvatarTelemetrySnapshot.applied_modulation`. The AD-722b WS frame and the AD-722c JSONL serialise it.

8b. The note body (`:7168-7175`). Replace the `applied = …` and `return (…)` lines with:
```python
            applied = ", ".join(result.applied_fired_rules) or "no_rules_fired"
            text = (
                "\nMost recent intent-vs-presentation check:\n"
                f"  Your last reply was intended as `{result.intent_emotion}`; the rule check named "
                f"`{applied}` (rule match {result.match_score:.2f}, "
                f"signed divergence {result.signed_divergence:+.2f}).\n"
            )
            delivery = getattr(result, "delivery", None)
            if delivery is not None:
                from probos.audio.tts.delivery import describe_delivery
                text += "  " + describe_delivery(delivery, None, report_missing_synthesis=True) + "\n"
            return text
```
Update the docstring's allowed example to the new wording. M3 replaces `None` with the matched observation.

8c. Tests whose expectations change:
- `tests/test_ad722a_divergence_detector.py:567`: `"modulation came out as `blocked_rate_pitch`"` becomes `"the rule check named `blocked_rate_pitch`"`, with `# BF-1012 (#1899): the rule check names rules; it never observed the modulation`. Lines `:566` and `:568` stay as they are.
- `:594-620` (`test_divergence_note_phrasing_rule`): keep it as is. It still runs over the new text. The new test file adds the delivery-line sweep.
- `tests/test_ad722a_5_divergence_history.py:180-201`: no change (regex only).

### M2. Section 9: new `tests/test_bf1012_delivery_check.py`

Fakes: copy `_make_runtime_with_real_trust_hebb` and the agent helpers from `tests/test_ad722a_divergence_detector.py:54-85` and `:495-542`. For the cross-seam test, copy `_reply_ctx` and `_Learning` from `tests/test_ad1156_plan_mode_side_effects.py:574-610` (with `plan_mode_gate=None`, the default at `reply_pipeline.py:210`). Copy, do not import. Use a **real** `AgentSignalsSnapshot` for `current_signals` wherever the recompute path is meant to run.

| Test | Asserts |
|---|---|
| `test_kokoro_delivery_per_intent[<intent>]` | requested, delivered and fraction: warm (rate,pitch)/(rate,)/0.5; concerned (rate,)/(rate,)/1.0; excited 0.5; **apologetic (pitch,volume)/()/0.0**; formal (rate,)/(rate,)/1.0; playful 0.5; reassuring 0.5; neutral ()/()/None. `speed == kokoro_speed(1.0, e)`. |
| `test_piper_delivery_follows_its_own_table` | concerned: length 1.05, delivered (rate,). formal: length 1.0, delivered (). warm: delivered (), 0 of 2. excited: 1 of 2. |
| `test_browser_or_disabled_tts_is_browser_delivery` | `backend="browser"`, and `enabled=False` with backend kokoro, both give backend "browser" and fraction `None` |
| `test_no_tts_config_gives_no_delivery` | `None`, `SimpleNamespace()` and `MagicMock()` give `None` |
| `test_a_clamped_speed_is_flagged_and_not_counted` | Kokoro base 2.0 with `excited`: `clamped`, speed 2.0, rate not delivered |
| `test_trust_and_hebbian_inputs_are_identical_on_every_backend[<backend>-<intent>-<state>]` | **Property B.** For backend in {kokoro, piper, browser, no-config}, the 8 intents, and state in {idle, high_trust, low_trust, blocked, legacy-fixture (`current_signals=None`, fired `("low_trust_pitch",)`)}: run `apply_divergence_check` against recording trust and Hebbian fakes (keyword arguments of every call). The call lists, and the result's `(intent_emotion, applied_fired_rules, match_score, signed_divergence, magnitude, corrected)`, equal the no-config run's. The legacy state must show at least one `record_outcome` call, so the property covers a case where trust moves. Ids are short strings, never bytes. |
| `test_an_untagged_reply_clears_the_previous_result` | Seed `divergence_results[a]` with a `warm` result. Run step 7 and step 9 of `DmReplyPipeline` on "Hello." with no tag: the result is gone, `ctx.emotion is None`, and the note has no "intent-vs-presentation" line |
| `test_a_reply_without_a_snapshot_clears_the_previous_result` | Tagged reply, `_last_self_avatar_snap=None`: popped, and no trust or Hebbian call |
| `test_note_strings[<case>]` | The pinned strings in Section 6 that need no observation (planned next-turn, history neutral, Piper concerned and warm, browser) |
| `test_history_note_carries_the_planned_delivery` | `DivergenceHistoryEntry(...).to_note()` for Kokoro `apologetic` ends with `0 of 2 changes can be delivered on this voice.` and has no "No synthesis" |
| `test_history_api_returns_the_delivery` | `entry.to_dict()["result"]["delivery"]["delivered_fraction"] == 0.0`; `"note"` holds the delivery |
| `test_delivery_lines_pass_the_ad727_phrasing_rule` | `_FORBIDDEN_PHRASING_RE` (copied from `test_ad722a_divergence_detector.py:588-591`) finds nothing in `describe_delivery`, for 8 intents × {kokoro, piper, browser} × {planned, synthesized, degraded} |
| `test_the_snapshot_line_is_labelled_the_voice_baseline` | the text has `voice baseline (profile and operational rules, before any reply intent): rate=` and no `applied_modulation:` |
| `test_cross_seam_apologetic_on_kokoro_reaches_the_note_and_moves_nothing` | **Required cross-seam test.** Real `TrustNetwork` and `HebbianRouter` wrapped as in `_Learning`. A snapshot with real `current_signals` (idle). `runtime.config = SystemConfig()` (`config.py:3910`) with `config.tts = TTSConfig(enabled=True, backend="kokoro")`, and `config.avatar_telemetry` with `divergence_detection = True` and `inject_into_agent_context = True` (`config.py:2033`, `:2023`; both default False). Keep `divergence_history_size` at its default of 100 (`:2041`). Reply `"Sorry, Captain.\n<intent emotion=apologetic>"` goes through `DmReplyPipeline` steps 7 and 9. Then `KokoroBackend(cfg.tts.kokoro, service=recording).synthesize(text, emotion=ctx.emotion)`. Then the agent's `_build_avatar_self_observation({})`. Assert: `ctx.emotion == "apologetic"`; `f"speed {fields['speed']:.2f}"` is in the note; `"0 of 2 changes"` is in the note; `"rule match 1.00"` is in the note; `trust.get_score(a)` equals its value before; `record_outcome` was never called; `hebbian.get_weight(a, "avatar:emotion:apologetic", "avatar_intent")` equals the weight a fresh `HebbianRouter` gets from one `record_interaction(success=True)` with the same arguments. |

**M2 focused gate:**
```powershell
D:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1012_delivery_check.py tests/test_bf1012_kokoro_intent_speed.py tests/test_ad722a_divergence_detector.py tests/test_ad722a_5_divergence_history.py tests/test_ad722a4_auto_correction.py tests/test_ad722a7_intent_actuator.py tests/test_ad722a_6_cross_agent_divergence.py tests/test_ad722d_records_auto_write.py tests/test_ad737a_hygiene.py tests/test_ad737_emotion_taxonomy.py tests/test_ad740_affect_drift.py tests/test_ad1156_plan_mode_side_effects.py -n 0 -q
```

---

### M3. Section 10: `TTSResult.speed` and Kokoro's report

`src/probos/audio/tts/backends.py:22-24`: add `speed: float | None = None` after `timing`. The docstring says: "BF-1012 (#1899): the speed the backend sent, when it has one (Kokoro). `None` from a backend that does not report it (Piper, null)."

`src/probos/audio/tts/kokoro_backend.py:176`: `return TTSResult(audio_bytes=outcome.audio, mime="audio/wav", timing=outcome.timing, speed=speed)`. `piper_backend.py` and `null_backend.py` are **not edited**.

### M3. Section 11: the producer, `record_tts_synthesis` (append to `delivery.py`)

```python
def record_tts_synthesis(
    runtime: Any, agent_id: str, *, backend: str, emotion: str | None,
    speed: float | None, ok: bool, now: float,
) -> None:
    """BF-1012 M3: count one synthesized (or degraded) sentence for ``agent_id``. Volatile, one entry per
    agent. A new record starts when the backend or emotion changes, or when the agent's current
    delivery was planned after the record began (a newer reply). Tier-2: never raises into the route."""
    try:
        store = getattr(runtime, "tts_observations", None)
        if not isinstance(store, dict):
            return
        results = getattr(runtime, "divergence_results", None)
        current = results.get(agent_id) if isinstance(results, dict) else None
        planned_at = getattr(getattr(current, "delivery", None), "planned_at", None)
        prev = store.get(agent_id)
        fresh = (
            prev is None or prev.backend != backend or prev.emotion != emotion
            or (planned_at is not None and prev.first_at < planned_at)
        )
        base = TtsObservation(backend, emotion, None, 0, 0, now, now) if fresh else prev
        store[agent_id] = TtsObservation(
            backend=backend, emotion=emotion,
            speed=speed if speed is not None else base.speed,
            sentences_ok=base.sentences_ok + (1 if ok else 0),
            sentences_degraded=base.sentences_degraded + (0 if ok else 1),
            first_at=base.first_at, last_at=now,
        )
    except Exception:
        logger.warning("BF-1012: TTS synthesis record failed for agent=%s", agent_id, exc_info=True)
```

### M3. Section 12: the route (`src/probos/routers/avatars.py`)

12a. In the agent block (`:271-276`), keep the resolved id: add `speaker_id: str | None = None` before the `if`, and set `speaker_id = agent_id` when `agent is not None`. Set it whatever the `agent_type` is, so an agent with no role still records.

12b. Right after `result = await backend.synthesize(...)` (`:299`), before the `if result is None:` branch (`:301`):
```python
    if speaker_id is not None:
        # BF-1012 (#1899): what was synthesized for this speaker, for the next-turn note.
        from probos.audio.tts.delivery import record_tts_synthesis
        record_tts_synthesis(
            runtime, speaker_id, backend=backend.name, emotion=emotion,
            speed=result.speed if result is not None else None, ok=result is not None, now=time.time(),
        )
```
`time` is already imported (`routers/avatars.py:12`), so do not add the import. The early `disabled` return (`:224-232`) records nothing. On that path the delivery is "browser".

### M3. Section 13: the runtime slot (`src/probos/runtime.py`)

After `self.divergence_history` (`:933-934`):
```python
        # BF-1012 (#1899): per agent, what the TTS route synthesized since the agent's current reply was
        # scored (audio/tts/delivery.py::record_tts_synthesis). Volatile; one entry per agent. Read by
        # cognitive_agent._build_divergence_note_suffix. Never read by trust or Hebbian code.
        self.tts_observations: dict[str, "TtsObservation"] = {}
```
Add `from probos.audio.tts.delivery import TtsObservation  # BF-1012` to the `TYPE_CHECKING` block at `:186-187`.

### M3. Section 14: the note reads the observation (`cognitive_agent.py`, the Section 8b block)

```python
            if delivery is not None:
                from probos.audio.tts.delivery import describe_delivery, matching_observation
                observations = getattr(rt, "tts_observations", None)
                seen = observations.get(self.id) if isinstance(observations, dict) else None
                text += "  " + describe_delivery(
                    delivery, matching_observation(delivery, seen), report_missing_synthesis=True,
                ) + "\n"
```

### M3. Section 15: new `tests/test_bf1012_tts_observed.py`

Route tests: follow the `kokoro_client` fixture (`tests/test_ad738g_kokoro_voice.py:718-737`) and add `registry=SimpleNamespace(get=…)`, `tts_observations={}` and `divergence_results={}`. Monkeypatch `probos.audio.tts.select_backend` to a fake backend (`name="kokoro"`) that returns a **valid** 24 kHz WAV built with the stdlib `wave` module, or `None` for a degraded sentence. Do not put WAV bytes in a parametrize id.

| Test | Asserts |
|---|---|
| `test_kokoro_reports_the_speed_it_sent` | `KokoroBackend(...).synthesize("Hi.", emotion="reassuring")` returns `TTSResult.speed == approx(0.96) == fields["speed"]` |
| `test_the_route_counts_each_sentence_for_the_speaker` | Two POSTs with `agent_id` and `emotion="playful"`: `sentences_ok == 2`, speed 1.03, backend kokoro |
| `test_degraded_sentences_are_counted_not_hidden` | ok, degraded, ok: ok 2, degraded 1 |
| `test_two_agents_do_not_share_a_record` | interleaved POSTs for a and b give separate counts |
| `test_a_new_emotion_or_a_newer_reply_starts_a_new_record` | an emotion change resets the counts. A `divergence_results[a].delivery.planned_at` later than `first_at` resets them. |
| `test_no_or_unknown_agent_id_records_nothing` | no `agent_id`, or an unknown one: the store stays `{}` |
| `test_the_note_says_synthesized_only_for_the_scored_reply` | Matched: "synthesized by Kokoro at speed 1.03 over 2 sentences". Emotion mismatch: "planned for …" plus "No synthesis was recorded for this reply." `first_at < planned_at`: planned. |
| `test_cross_seam_extended_through_the_route` | The M2 cross-seam chain, with the TTS step made through `POST /api/avatars/tts` (`agent_id`, `emotion=ctx.emotion`) instead of a direct `synthesize`: the note reads `Delivery: synthesized by Kokoro at speed 1.00 over 1 sentence.` and `0 of 2 changes delivered.`. Trust and Hebbian are unchanged as in M2. |

**M3 focused gate:**
```powershell
D:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1012_tts_observed.py tests/test_bf1012_delivery_check.py tests/test_bf1012_kokoro_intent_speed.py tests/test_ad738g_kokoro_voice.py tests/test_ad738g_s3a_timing_sidecar.py tests/test_ad738g_s3a_synthesizer_lipsync.py tests/test_ad738f_per_agent_voices.py tests/test_ad722a_divergence_detector.py -n 0 -q
```

---

## Test-isolation facts for the Builder (Windows)

- Use the shared venv: `D:/ProbOS/.venv/Scripts/python.exe`. In a worktree, set `$env:PYTHONPATH = "<worktree>\src"` first. Otherwise the main checkout's `probos` is imported and the tests prove nothing. Check with `python -c "import probos, sys; print(probos.__file__)"`.
- Run pytest with `-n 0` for the focused gates. Never override `addopts`, and never disable xdist globally.
- Parametrize ids are short strings (intent, backend, state names). Never put bytes or long text in an id: each id travels in an environment variable, and Windows caps their size (found in AD-738g).
- Nothing touches `%LOCALAPPDATA%\ProbOS\data` or the live vessel. Every test builds its own runtime or fake, with in-memory `TrustNetwork()` and `HebbianRouter()` (no `db_path`).
- The gate wrapper refuses to start while any pytest process runs. Let the focused runs finish before you hand back.
- `config/system.yaml` is not edited, and no test reads it.

## What This Does NOT Change

- `compute_divergence`, the trust block, the Hebbian block, AD-722a's thresholds, `_HEBBIAN_MATCH_THRESHOLD`, and any trust or Hebbian store (`consensus/trust.py`, `mesh/routing.py`).
- The Piper table (`prosody.py`), `PiperBackend` (`piper_backend.py`), `null_backend.py`, and `select_backend`.
- `apply_voice_modulation`, the manifest (`ui/src/audio/modulation_manifest.json`), and the browser (`ui/src/**`, no UI edit).
- `config/system.yaml`, `KokoroTTSConfig`'s schema, the config facade baseline, and the generated config reference.
- AD-722a-4 auto-correction (its corrected result has no delivery), AD-740 drift, AD-722d records, and peer perception: they read match or magnitude, which do not change.
- The `AvatarTelemetrySnapshot` field names, the AD-722b WS frame, the AD-722c JSONL, and the thread row (`routers/agents.py:2873-2877`).
- WAV audio analysis (AD-1371 S2), new intents and per-agent palettes (AD-722a-3, #612).

## Follow-ups (the orchestrator files these; evidence re-read at `3e286500`)

| # | Finding | Evidence |
|---|---|---|
| a | The browser speech path never applies an intent rule (the issue's out-of-scope premise is false) | `ui/src/audio/voice.ts:884`: `applyEmotionalModulation({…profile})` with no intent argument. `_speakBrowserFallback` (`:901`) takes no emotion, and neither do its callers (`:580`, `:584`, `:597`, `:778`, `:851`, `:857`). The fix must not apply the intent rate on server audio, which already carries it (double-application). |
| b | The AD-722a trust input has been constant in production since AD-722a-7, and the trust tests pin a path production never takes | `divergence_detector.py:470-477` recomputes with the intent, so match is always 1.0 and magnitude always 0. `tests/test_ad722a_divergence_detector.py:74-81` sets `current_signals = None` to bypass it. Making the signal meaningful is the Captain's decision (trust behaviour). |
| c | The AD-722a-4 correction slot has no TTS reader | `runtime.py:922-924` says "TTS reads the slot", but `divergence_corrections` is read only at `reply_pipeline.py:660` (the clear) |
| d | AD-737 custom-emotion rate deltas are lost at the TTS route | `apply_voice_modulation` applies `rate_shift` (`telemetry.py:485-488`). `step_9` sends only the v1 parent (`reply_pipeline.py:2725`). The delivery record reports the parent's speed. |
| e | Volume could reach server audio through `audio.volume` | `voice.ts:789-790` sets `playbackRate` from the profile, not the intent, with `preservesPitch=false`. It is client-side, so the server cannot observe it without a client report. |
| f | Rule magnitudes may be too small to hear on Kokoro (2-7% steps) | the M1 table. Amplifying them changes a Captain-ratified table, so it is the Captain's decision, after the pilot. |
| g | `prosody.py:27-28` names "forward marker AD-738e-2" | `DECISIONS.md:9461` renumbered it to `AD-738e-2-prosody`. AD-738e-2 is now the Refs-trailer rule (`:9533`). A comment fix in the Piper table file, which is kept out of this BF. |

## Tracking

- **`PROGRESS.md`**: one entry at the top, in the file's existing style (bold lead line, then prose):
  > **BF-1012 (2026-11-28), #1899 -- Kokoro speaks each voice intent at its own speed, and the intent check reports what the voice delivered.** Kokoro's speed is now the base `tts.kokoro.speed` × the intent rule's rate from `modulation_manifest.json`, clamped to 0.5-2.0 (warm 0.98, concerned 0.92, excited 1.05, apologetic 1.00, formal 0.97, playful 1.03, reassuring 0.96, neutral 1.00), instead of AD-738e-1's Piper table, which gave six of eight intents the same speed. Piper is unchanged. A new delivery record (`audio/tts/delivery.py`) on each intent-check result says which of the rule's rate, pitch and volume the server voice can deliver, and the TTS route counts what it synthesized per speaker. The next-turn note and the divergence-history note show it ("0 of 2 changes delivered" for Kokoro `apologetic`), and the old match score is relabelled "rule match". Trust and Hebbian inputs are byte-identical to before; delivery is read-only on both (DECISIONS). An untagged reply no longer inherits the previous reply's result, so it no longer sends that reply's emotion to TTS. The snapshot's rate and pitch line is labelled as the voice baseline. New tests `tests/test_bf1012_kokoro_intent_speed.py`, `tests/test_bf1012_delivery_check.py`, `tests/test_bf1012_tts_observed.py`. Follow-ups a-g on #1899. Contract `prompts/bf-1012-kokoro-intent-speed-and-delivery.md`.
- **`DECISIONS.md`**: one entry at the top of Era V (above `:13`), in the file's `### … -- … (date, #issue)` style:
  > ### BF-1012 -- the intent check's trust input stays as it was; what the voice delivered is a separate record, read-only on trust and Hebbian (2026-11-28, #1899)
  > - *Scope.* `audio/tts/delivery.py` (new), `audio/tts/kokoro_backend.py` (`kokoro_speed`), `avatars/telemetry.py` (`intent_rule_factors`), `avatars/divergence_detector.py` (`DivergenceResult.delivery`, the early-return pop), `cognitive/cognitive_agent.py` (the note), `routers/avatars.py`, `audio/tts/backends.py`, `runtime.py`. Contract `prompts/bf-1012-kokoro-intent-speed-and-delivery.md`.
  > - *D1.* Kokoro speed = base × the manifest rule rate, clamped. One table for the browser, the check and Kokoro. Piper keeps AD-738e-1's table, because its `noise_scale` has no Kokoro analogue.
  > - *D2.* Trust and Hebbian weights keep reading the rule match, which is unchanged. The issue asked that they read a corrected score. They do not: a voice's limits are renderer facts, and AD-727 rule 1 and rule #8 keep renderer facts off trust. The match has never moved trust (magnitude is always 0). Making it meaningful is a separate Captain decision (#1899 follow-up b).
  > - *D3.* Delivery is planned at score time and observed at the TTS route. Matching is by agent, backend, emotion and time, not by a per-reply token: AD-1371 S2 adds per-reply keying.
  > - *Reversal.* Revert the commits. No persisted format changes: `divergence_*` and `tts_observations` are volatile.
- **`docs/development/roadmap.md`**: **no row.** Its Bug Tracker (`:1131-1142`) lists only BFs that were filed and deliberately not fixed, and BF-1012 is fixed. The follow-ups become GitHub issues, not roadmap rows.

## PR text rules (the orchestrator applies them)

- The subject has no `BF-` or `AD-` token and none of the words close, fix or resolve. For example: *Kokoro speaks each voice intent at its own speed, and the intent check reports what the voice delivered*.
- The body carries the **Departures from the issue** block verbatim, and the line: **"The Captain restarts the vessel after the merge: the change is in Python, and the running vessel keeps the old speeds and notes until it restarts."**
- The body ends `Refs #1899.`

## Captain's live check (after the restart)

1. Ezri, on Kokoro, speaks one sample sentence tagged `reassuring` and one tagged `playful`. `probos.log` shows `AD-738g: kokoro voice=af_bella speed=0.96` and `… speed=1.03`. With `tts.kokoro.speed` other than 1.0, the figures scale by it.
2. Ezri's next turn shows the note `Delivery: synthesized by Kokoro at speed 1.03 over N sentence(s).` after a `playful` reply.
3. After a Kokoro `apologetic` reply, `GET /api/agent/<ezri-id>/avatar-telemetry/divergence-history` returns the newest entry with a note that ends `0 of 2 changes can be delivered on this voice.` and `result.delivery.delivered_fraction == 0.0`. The next-turn note after that reply's audio reads `0 of 2 changes delivered.`
4. The Captain listens for reassuring against playful. If he cannot hear a difference, that is follow-up f, not a defect of this BF.

## Review brief (paste to the Diff Reviewer)

**Claim.** Kokoro's speed becomes base × the manifest intent rule's rate. A new delivery record reports what the server voice can deliver, and what it synthesized. The intent check's trust and Hebbian inputs do not change. An untagged reply clears the previous result.

**Properties to verify:**
1. For every intent, on every backend (kokoro, piper, browser, no config), the arguments of every `trust.record_outcome` and `hebbian.record_interaction` call made by `apply_divergence_check` are identical to the no-config run's, and so are the result's match, signed divergence, magnitude, fired rules and `corrected`.
2. No consumer in the table below reads `delivery`, `delivered_fraction` or `tts_observations`, except the two note renderers and `record_tts_synthesis`.
3. The speed in the next-turn note equals the `speed` the Kokoro worker request carried (`fields["speed"]`), and both come from one `kokoro_speed` call path.
4. The Piper table, `PiperBackend`, `compute_divergence` and `config/system.yaml` are byte-identical to base.
5. The note and the history note describe the output, never the agent (`_FORBIDDEN_PHRASING_RE`).
6. An untagged or snapshot-less reply leaves no `divergence_results` entry, and makes no trust, Hebbian or history write.
7. A failure in delivery planning or recording degrades to "no delivery line", never to a lost reply, a lost trust or Hebbian write, or a raised route.
8. `config-facade-baseline.yaml` and `config-reference.md` are unchanged.

**Consumers, and what changes for each:**

| Consumer | Reads | Change |
|---|---|---|
| `divergence_detector.py:589-621` trust | magnitude, signed | none |
| `divergence_detector.py:623-631` Hebbian | match | none |
| `divergence_detector.py:498-564` AD-722a-4 | magnitude | none (no delivery on the corrected result) |
| `reply_pipeline.py:2695-2730` step 9 → TTS emotion | `intent_emotion` | an untagged reply now gives `None` (was the previous reply's) |
| `cognitive_agent.py:7147-7181` note | result + delivery | new wording, plus the delivery line |
| `cognitive_agent.py:7121-7125` snapshot line | snapshot | label only |
| `divergence_detector.py:213-226` `to_note` → `routers/agents.py:2574` API → `SelfImageTab.tsx:402` | result | new note text; additive `result.delivery` |
| `routers/agents.py:2584` aggregate | magnitude | none |
| `affect_drift.py:76` (AD-740) | match | none |
| `records_writer.py:91-102` (AD-722d) | latest magnitude | an untagged reply now leaves no entry, so no event (magnitude is 0 anyway; off live) |
| `peer_perception.py` | magnitude | none |
| `cognitive_agent.py:6992-7074` chain divergence | own `compute_divergence` | none |
| `kokoro_backend.py:73-76,162,176` | `kokoro_speed`; `TTSResult.speed` | rule rate; reports speed |
| `routers/avatars.py:271-312` | result | records an observation when `agent_id` resolves |

**Tests that must not change:** `tests/test_ad738e_1_per_emotion_prosody.py`, `tests/test_ad722a7_intent_actuator.py`, `tests/test_ad737*.py`, `tests/test_ad722a_5_divergence_history.py`, `tests/test_ad1156_plan_mode_side_effects.py`, `tests/test_ad740_affect_drift.py`. **Changed with an inline reason:** `test_ad738g_kokoro_voice.py:474,772`, `test_ad722a_divergence_detector.py:567`.

**Live files you may probe, read-only:** `%LOCALAPPDATA%\ProbOS\data\logs\probos.log` (count `AD-738g: kokoro voice=` speeds). Nothing else under the data directory.

**The consumer that must accept each contract:**
- `DivergenceResult.to_dict` → the history API and the UI panel (additive key).
- `describe_delivery` → the agent's next prompt (AD-727 regex).
- `TTSResult.speed` → the route (defaulted field; Piper and null unchanged).
- `kokoro_speed` → the Kokoro worker request (0.5-2.0).

## Section audit (the Builder fills the right-hand column)

| Section | Milestone | Spec | Done (file:line) |
|---|---|---|---|
| 1 | M1 | `intent_rule_factors` + `IntentRuleFactors` | |
| 2 | M1 | `kokoro_speed` = base × rate; prosody import removed | |
| 3 | M1 | docstring only; both config checks exit 0 with no diff | |
| 4 | M1 | `test_ad738g_kokoro_voice.py:474,772` updated with a reason | |
| 5 | M1 | new speed tests | |
| 6 | M2 | `delivery.py`: planner, dataclasses, `describe_delivery`, pinned strings | |
| 7a-e | M2 | `delivery` field, `to_dict`, `to_note`, pop, attach + `_plan_delivery` | |
| 8a-c | M2 | baseline label, note body, `:567` updated | |
| 9 | M2 | new delivery tests, cross-seam included | |
| 10 | M3 | `TTSResult.speed`; Kokoro reports it | |
| 11 | M3 | `record_tts_synthesis` | |
| 12 | M3 | route `speaker_id` + record | |
| 13 | M3 | `runtime.tts_observations` | |
| 14 | M3 | note reads the matched observation | |
| 15 | M3 | new observed tests, cross-seam extended | |
| T | all | PROGRESS and DECISIONS entries; no roadmap row | |

## Mutation rows (one campaign of record per candidate)

| MS | Mutant | Must fail |
|---|---|---|
| M1 | `kokoro_speed` back to `base / resolve_prosody_overrides(...)["length_scale"]` | `test_each_intent_speaks_at_base_times_its_rule_rate[formal]` (0.97) |
| M1 | `base / rate` | `[concerned]` (0.92 vs 1.087) |
| M1 | drop the clamp | `test_the_speed_is_clamped_to_kokoros_range` |
| M1 | no rule → `rate = 0.9` instead of 1.0 | `test_no_or_unknown_emotion_keeps_the_base` |
| M1 | edit a Piper table value | `test_ad738e_1_per_emotion_prosody.py` |
| M2 | Hebbian `success` reads `delivery.delivered_fraction >= 0.7` when present | `test_trust_and_hebbian_inputs_are_identical_on_every_backend[kokoro-apologetic-idle]` |
| M2 | trust weight multiplied by the delivered fraction | the same property, `[kokoro-warm-legacy]` |
| M2 | Kokoro delivers pitch (`delivered` includes `"pitch"`) | `test_kokoro_delivery_per_intent[apologetic]`, cross-seam |
| M2 | remove the early-return pop | `test_an_untagged_reply_clears_the_previous_result` |
| M2 | the note says "You were …" | `test_delivery_lines_pass_the_ad727_phrasing_rule` |
| M2 | the note's speed computed as `tts_cfg.kokoro.speed` (no intent) | cross-seam (reassuring variant) and `test_note_strings` |
| M2 | `planned_at` included in equality | `test_trust_and_hebbian_inputs…` (result comparison) |
| M3 | the record keyed by text, not agent | `test_two_agents_do_not_share_a_record` |
| M3 | degraded sentences counted as ok | `test_degraded_sentences_are_counted_not_hidden` |
| M3 | `matching_observation` ignores emotion | `test_the_note_says_synthesized_only_for_the_scored_reply` |
| M3 | the route records with no `agent_id` | `test_no_or_unknown_agent_id_records_nothing` |

## Acceptance Criteria (each one is something a Builder can run)

1. M1, M2 and M3 focused gates are green at `-n 0`, with `PYTHONPATH` set to the worktree's `src`.
2. `gen_config_reference.py --check` and `check_config_facade.py --check` exit 0. `git diff --stat` shows no `docs/development/config-*` file.
3. `git diff <base> -- src/probos/audio/tts/prosody.py src/probos/audio/tts/piper_backend.py src/probos/audio/tts/null_backend.py config/system.yaml` is empty.
4. `git diff <base> -- src/probos/avatars/divergence_detector.py` shows no change inside `compute_divergence` or between the `# Trust update` and `return stripped` lines at the end of `apply_divergence_check`.
5. The cross-seam tests (M2, M3) pass and assert unchanged trust and Hebbian weights, `0 of 2 changes`, and the note speed equal to `fields["speed"]`.
6. Every mutation row fails its named test. Record the campaign of record: base tree, each changed file's sha256, and which rows to rerun if a file differs.
7. The section audit table is filled with file:line.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Risks

- **Perceptibility.** 2-3% steps (warm, formal) are probably below what a listener notices. Reassuring against playful is a 7.3% gap, plausibly audible but marginal. Amplifying the rule magnitudes is not in this BF (follow-up f).
- **Approximate matching.** For one agent with overlapping replies (a group round), the match is approximate: the last record wins, and the note falls back to "planned" when it cannot match. AD-1371 S2 adds per-reply keying.
- **Result equality.** `DivergenceResult` equality now includes `delivery`, with `planned_at` excluded. A test that compares two results computed under different TTS configs would now see them differ. None was found (grep below), and the M2 gate covers the AD-722a suites.
- **Not run by the Architect.** Focused pytest and the two config checks were not run while drafting. The bridge allows no `PYTHONPATH=` prefix and no `python -P scripts/...` call. The no-change claims for the config files rest on the code reading in Section 3.

## Prior Art and Blind Spots

- **Internal:** AD-727 rules 1 and 8 (`DECISIONS.md:8701`, `:8730`) decide D2. AD-738e-1's table is a Captain decision (`prosody.py:20`, `DECISIONS.md:9455`) and is kept. AD-722-1's single-manifest rule (`telemetry.py:61-67`) decides mapping M1.
- **External:** skipped. This is a bug fix in ProbOS-specific plumbing (an intent table mapped onto one engine's single speed input), with no outside analogue worth a search. `docs/research/reference-projects.md` was not consulted for the same reason. No row updates.
- **Blind spots named:**
  - double application, if the browser later applies intent rates to server audio (follow-up a);
  - custom-emotion deltas (follow-up d);
  - an agent with no role still records (Section 12a);
  - a clamped speed counts as not delivered;
  - a backend switch in the middle of a reply (C3).

## Verified Against Codebase (2026-11-28, `3e286500`)

```
git rev-parse HEAD
  3e2865002f383272b071da1be32d5ae9cef19d10
Read src/probos/audio/tts/kokoro_backend.py (whole)
  29: from probos.audio.tts.prosody import resolve_prosody_overrides
  40-41: SPEED_MIN = 0.5 / SPEED_MAX = 2.0
  73-76: def kokoro_speed(...): length_scale = resolve_prosody_overrides(emotion).get("length_scale", 1.0) ... base / length_scale
  162: speed = kokoro_speed(self._config.speed, emotion if isinstance(emotion, str) else None)
  168-172: "AD-738g: kokoro voice=%s speed=%.2f chars=%d synth_ms=%.0f result=%s role=%s"
  176: return TTSResult(audio_bytes=outcome.audio, mime="audio/wav", timing=outcome.timing)
  215-217: fields={"voice": voice, "speed": speed}
Read src/probos/audio/tts/prosody.py (whole)
  20: # Captain Decision (2026-05-13) ...   22-29: _EMOTION_PROSODY_OVERRIDES (concerned 1.05, excited 0.92, formal 1.0)
  27-28: "... tracked as forward marker AD-738e-2."
Read src/probos/avatars/telemetry.py 60-120, 225-294, 300-519; Grep imports
  41-56 imports (dsl, bridge_alerts, types; no probos.audio)   46: from dataclasses import dataclass
  264-272: INTENT_RULES = {name: {"pitch","rate","volume","rule_name"} ...}   275: def _clamp
  368: current_signals: AgentSignalsSnapshot   370: applied_modulation: ModulationSnapshot | None
  471-496: intent layering; 485-488 AD-737 rate_shift
Grep "from probos\.(avatars|cognitive)" src/probos/audio  -> no matches;  avatars/__init__.py -> no imports
Read tests/test_layer_boundaries.py 14-53: LAYER_MAP has no "audio"/"avatars"
Read src/probos/avatars/divergence_detector.py 1-240, 290-634
  25-27 TYPE_CHECKING   149-188 DivergenceResult (178 corrected: bool = False; 180-188 to_dict)
  213-226 to_note ("came out as", "match score")   305-354 compute_divergence   360 _HEBBIAN_MATCH_THRESHOLD = 0.7
  363 _resolve_voice_profile_for_intent   460-463 early return   470-477 recompute with intent
  485-491 resolved_v1 / replace   494-496 div_results[agent_id] = result   566-587 history   589-621 trust   623-631 Hebbian
Read src/probos/cognitive/dm/reply_pipeline.py 2645-2750
  2651 step_7_divergence_check   2695 step_9_emotion_resolve   2705-2725 reads divergence_results   2743 "emotion": self.ctx.emotion
Grep reply_pipeline.py: 210: plan_mode_gate: PlanModeReplyGate | None = None   660: divergence_corrections (clear)
Read src/probos/cognitive/cognitive_agent.py 7040-7069, 7080-7185
  7086-7097 observe_self_avatar   7121-7125 "applied_modulation: rate=..."   7147-7181 _build_divergence_note_suffix
Read src/probos/routers/avatars.py 200-389
  224-232 disabled early return   249-251 emotion validation   271-276 agent_id -> agent_type   294 time.perf_counter()
  295 select_backend   299 backend.synthesize(...)   301-312 degraded   373-380 return
Read src/probos/audio/tts/backends.py (whole): 22-24 audio_bytes, mime, timing: bytes | None = None
Read src/probos/audio/tts/__init__.py (whole): 32-43 PiperBackend(... length_scale=config.length_scale ...); 44-46 kokoro; 47-48 browser
Grep piper_backend.py: 241-243 _ov = resolve_prosody_overrides(emotion); _length_scale = _ov.get("length_scale", self._length_scale); 265 TTSResult(...)
Read src/probos/runtime.py 910-937: 917 divergence_results; 922-925 corrections ("TTS reads the slot"); 933-934 divergence_history
Grep runtime.py 186-187: TYPE_CHECKING imports of DivergenceResult / DivergenceHistoryEntry
Read src/probos/config_models/experience.py 639-668: 662-664 speed Field + attribute docstring
Grep experience.py: 842 enabled: bool = True; 847 backend: Literal["browser","piper","kokoro"]; 896 length_scale: float = 1.0; 932 kokoro
Grep scripts/check_config_facade.py: 976-981 schema = model.model_json_schema(...); schema_digest = digest(schema)
Grep "use_attribute_docstrings" src/probos -> no matches
Grep scripts/gen_config_reference.py: 4-5 "Every field's documentation is the Field(description=...)"; 155 model.__doc__; 170 field.description
Read docs/development/config-reference.md 2064-2079: 2076 | `speed` | `float` | `1.0` | ≥ 0.5, ≤ 2.0 |  |
Grep scripts/run_test_gate.py: 1114 gen_config_reference.py --check; 1122 check_config_facade.py --check
Grep tests for kokoro_speed/speed: test_ad738g_kokoro_voice.py:474 (1 / 1.05), :475, :476, :483, :772 (1 / 1.05); test_ad738f_per_agent_voices.py:204,224 (no emotion)
Read tests/test_ad738g_kokoro_voice.py 98-119 (_RecordingService, _installed), 466-484, 716-772
Read tests/test_ad722a_divergence_detector.py 30-119, 500-629: 74-81 current_signals=None bypass; 567 "modulation came out as"; 588-620 regex
Read tests/test_ad722a_5_divergence_history.py 170-219: 180-201 regex only; endpoint runtime is MagicMock
Grep ui/src/__tests__/SelfImageTab*: fixture notes are literals (:43, :54)
Read tests/test_ad1156_plan_mode_side_effects.py 574-659: 650-657 plan mode keeps `earlier` (step 7 not run)
Grep tests "divergence_results" assertions: all "not in"/"is None" cases are for agents with no prior result
Read src/probos/avatars/records_writer.py 86-153: 91-102 latest magnitude   Grep affect_drift.py: 49, 76 (history match_score)
Read src/probos/routers/agents.py 2560-2596: 2574 to_dict; 2584 magnitude > 0.0   Grep: 3664-3666 observe_self_avatar; 2873-2877 emotion
Grep src: mesh/routing.py:177 record_interaction, :251 get_weight; consensus/trust.py:372 record_outcome, :1017 get_score
Grep ui/src/audio/voice.ts: 580,584,597,778,851,857 _speakBrowserFallback(...no emotion); 789-790 playbackRate/preservesPitch; 884 applyEmotionalModulation(
Grep DECISIONS.md: 8701 AD-727 rule 1; 8730 rule #8; 9455 Piper table Captain Decision; 9461 AD-738e-2-prosody renumber; 9533 AD-738e-2 Refs-trailer
Read docs/development/roadmap.md 1131-1144: Bug Tracker = "Open, filed but deliberately not fixed"
```

## Absence Verified (2026-11-28)

```
CLAIM: BF-1012 is free apart from #1899; BF-1013 is taken
RUN:   gh issue list --state all --search "BF-1012 OR BF-1013 OR BF-1014 in:title"; git log --all --format=%s --grep=BF-101 -i; Glob prompts/bf-101*.md
FOUND: #1899 (BF-1012), #1900 (BF-1013); git subjects only BF-101/102/103; no prompts/bf-101*.md
HOLDS: yes. Current highest BF in issue titles: BF-1013 (#1900). This prompt uses the issue's BF-1012.

CLAIM: nothing outside the detector writes divergence_results; nothing clears it
RUN:   Grep "divergence_results|divergence_corrections|apply_divergence_check" src/probos
FOUND: writer divergence_detector.py:496 only; readers reply_pipeline.py:2705, cognitive_agent.py:7162, records_writer.py:93,145; runtime.py:917 alloc
HOLDS: yes

CLAIM: only the detector constructs or serialises DivergenceResult / DivergenceHistoryEntry in src
RUN:   Grep "DivergenceResult|DivergenceHistoryEntry" src/probos
FOUND: divergence_detector.py (definition, 348, 576), runtime.py:186-187,917,925,932 (types), cognitive_agent.py:7053 (comment)
HOLDS: yes. Adding a defaulted field affects no other constructor.

CLAIM: no test pins the snapshot line "applied_modulation:" or a golden prompt containing it
RUN:   Grep "applied_modulation: " tests; Grep "applied_modulation|intent-vs-presentation" tests/fixtures
FOUND: none; 0
HOLDS: yes

CLAIM: no test asserts an exact DivergenceResult.to_dict() key set
RUN:   Grep '"corrected":|to_dict\(\) ==' tests/test_ad72*; Grep 'set\(.*keys\(\)\)' tests/test_ad722*
FOUND: none for DivergenceResult (only manifest/snapshot key sets)
HOLDS: yes
```

## Amendments (build)

Added during the build. The text above is the Architect's and is not edited; where an amendment disagrees with it, the amendment governs.

### A1. The audio-to-avatars layering decision (Architect, #1899 comment 7250704375, 2026-11-28)

`tests/test_ad738g_s3a_synthesizer_lipsync.py::test_v3_*` no longer bans every `audio -> avatars` import. `audio` may import exactly one name from `avatars`: `probos.avatars.telemetry.intent_rule_factors`, in `audio/tts/kokoro_backend.py` and `audio/tts/delivery.py`. The test compares the found set to that allowlist (equality). v3b pins that `probos.avatars.telemetry` loads no `probos.audio` module; v3c imports each end of the seam first in a fresh interpreter and catches a cycle that breaks import (a non-zero exit), not a benign one. The scan covers absolute imports anywhere under `audio/` (inside functions and under `TYPE_CHECKING` included); relative imports and `importlib` calls are not scanned (a recorded follow-up). Recorded as DECISIONS BF-1012 D4. Correction to the Architect's side-effect paragraph: at base, `runtime.py:3741` (3747 on this branch, in `start()` after finalization) already imported `avatars.telemetry`, so the manifest was read at startup; BF-1012 makes it read earlier, at runtime construction (`runtime.py:859` imports `probos.audio.tts.resident`, whose package `__init__` imports `kokoro_backend`) and at app creation (`routers/avatars.py:17`).

### A2. Review round 1 repairs (Diff Reviewer, `gpt-6.1-sol`)

1. **Requests, not sentences.** The count unit is a request: one TTS POST. The default whole-reply path sends one per reply; a pipelined reply sends one per sentence. `TtsObservation.sentences_ok` and `sentences_degraded` are `requests_ok` and `requests_degraded`.
2. **Start time, approximate wording.** `record_tts_synthesis(runtime, agent_id, *, backend, emotion, speed, ok, started, now)`: `started` is `time.time()` just before `backend.synthesize` in the route, `now` its completion. A fresh record's `first_at` is `started` (the start of the first recorded request); `last_at` is the completion. A request that began before the reply was scored but completed after it is not matched. The association stays approximate (agent, intent and time; AD-1371 S2 adds keying), so the notes say "matching record" and never claim the reply's identity.
3. **Strings (these supersede Section 6's pinned strings and Departures 4).**
   - Browser: `Delivery: the browser voice is configured for this reply; the server does not observe what the browser applies.`
   - Planned (no matching record): unchanged (`Delivery: planned for Kokoro at speed 1.03.`; the Piper form).
   - Synthesized (a matching record with `requests_ok > 0`), Kokoro: `Delivery: Kokoro synthesis recorded at speed {speed:.2f}` + ` (clamped to 0.5-2.0)` when clamped + ` over {n} request{s} (matched to this reply by agent, intent and time).`; Piper: `Delivery: Piper synthesis recorded at length scale {ls:.2f} (speed {speed:.2f}) over {n} request{s} (matched to this reply by agent, intent and time).` The speed is the one the backend reported, else the plan's.
   - Failed requests (a matching record with `requests_degraded > 0`): `{d} of {total} synthesis request{s} failed on the server.` No claim of a fallback to the browser voice.
   - Next-turn note, nothing matched: `No matching synthesis record was found.` only when there is no matching record at all; a record whose requests all failed gets the failed-requests sentence alone.
   - The rule/dimension sentences, `k of m changes delivered.` (after a matching synthesis) and `can be delivered on this voice.` (planned) are as in Section 6.
4. **Qualified claims (these supersede the statements named).**
   - Departures 1(a) "1.00 with magnitude 0 on every path" and follow-up b: on every snapshot the runtime builds (both producers in `avatars/telemetry.py`, the `return AvatarTelemetrySnapshot(` at lines 637 and 830, set `current_signals`) the check recomputes the modulation with the parsed intent, so the match is 1.0 and the magnitude 0, and it has not moved trust in production. The branch for a snapshot without `current_signals` (test doubles) is unchanged by this change and can still move trust.
   - "An untagged reply no longer inherits the previous reply's result" holds on the one-to-one reply pipeline (steps 7 and 9). Group escalation does not run them and is unchanged.
   - "Changes delivered" belongs only to the next-turn note after a matching synthesis; the history note says "can be delivered".
   - Blind spots, "a clamped speed counts as not delivered": a speed the clamp leaves equal to the unmodulated speed is not a delivery; a partial clamp (base 1.95 with `excited`: speed 2.0, `clamped=True`, rate delivered, fraction 0.5) counts as delivered and is flagged.
   - DECISIONS D2 "the match has never moved trust (magnitude is always 0)" reads as in the first bullet; D3 and D4 are amended to match.
5. **The Captain's live check (supersedes "Captain's live check" step 2).** After a `playful` reply, Ezri's next turn shows `Delivery: Kokoro synthesis recorded at speed 1.03 over N requests (matched to this reply by agent, intent and time).` (`N` is 1 on the default whole-reply path; `request` when N is 1).

### A3. Review round 2 repairs (Diff Reviewer, `gpt-6.1-sol`)

1. **A request that began before the reply was scored is not recorded for it.** This supersedes the last sentence of A2 item 2. `record_tts_synthesis` returns without recording when the request's `started` is earlier than the agent's current delivery's `planned_at`: it is neither appended to the agent's record nor does it start one. Without this, a request from an earlier reply that completed after a newer reply's request had failed was appended to the newer reply's record.
2. **The failed-requests qualifier.** This supersedes A2 item 3's failed-requests string for the case where no request synthesized: `{d} of {total} synthesis request{s} failed on the server (matched to this reply by agent, intent and time).` When some request synthesized, the sentence is as in A2 (the lead carries the qualifier).
3. **Clock-independent tests.** `tests/test_bf1012_tts_observed.py` no longer asserts that two real `time.time()` readings are equal, and no assertion depends on a request taking measurable or no time. A scripted clock, now module-level, drives the route tests; one new route test pins the completion-order case above, and the start-before-the-backend-call test also pins that the start is read before `synthesize` is entered.
