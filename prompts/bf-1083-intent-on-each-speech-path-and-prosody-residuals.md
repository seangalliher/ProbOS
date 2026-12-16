# BF-1083: the browser voice applies the reply's intent, server audio takes the intent's volume, and five text and test repairs (#1910 A, E, C, G, I, J, H)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16 (the #1910 option 3 decision; Revision 2 below)
**Owning issue:** #1910 (OPEN), boxes A (P2), E (P3), C (P3), G (P4), I (P4), J (P3), H (P4). Box D (P3) is **not** in this contract (section 2 says why and where it goes). B and F move to #1899 and K to #1897; the orchestrator applies those moves.
**Number:** BF-1083. Enumeration run 2026-12-15 about 18:30Z (section 12): no issue title, commit subject or body, `prompts/bf-*.md` file or roadmap row carries BF-1083; the highest tokens found are BF-1081 (#1880's title) and BF-1082 (commit bodies of the Kokoro batch). `scripts/ad_ceiling.py`: CEILING AD-1431 (GitHub issue titles); no AD is allocated.
**Base read:** detached `da7c100e6d3ab11fdffa81e5d666373aa51f499f` (origin/main). Every line number below is from this tree.
**Built after:** the Kokoro batch of #1880 and #1869 (BF-1081, BF-1082). It does not depend on either; it assumes main as its base. Before building, run `git diff --stat <this base> HEAD -- <each file in section 10>`; any file BF-1081 or BF-1082 touched (most likely `src/probos/audio/tts/delivery.py`, `tests/test_bf1012_delivery_check.py`, `tests/test_bf1012_tts_observed.py`) is re-read and each SEARCH block re-anchored on its text, not its line number.
**Gated with:** BF-1084 (#1941 UI slice). Files this slice shares with BF-1084's area (`ui/src/audio/*`, `whisperStt.ts`, `voice.ts`): `ui/src/audio/voice.ts`, `ui/src/audio/voiceModulation.ts`, `ui/src/audio/__tests__/voice.perEmotion.test.tsx`. It does not touch `whisperStt.ts`. Order the two slices by those three files.
**Status:** ready to build. **Estimated tests:** vitest 10 new tests (9 in `voice.perEmotion.test.tsx`, A1 to A5 and E1 to E4, where A4 is an `it.each` of 3 and E3 of 2; 1 `it.each` of 4 in `ui/src/__tests__/voiceModulation.test.ts`); pytest 2 new functions (8 cases), 1 new parametrize case, 1 constant updated, 1 function rewritten onto a helper.
**License posture:** no new dependency, no vendored code; nothing to add to `THIRD_PARTY_LICENSES`.

## Revision 2 (2026-12-16, `claude-architect`, the decision recorded on #1910, comment 7760184805)

Supersedes the wording below where they differ. Line numbers in this note are the staged file's before this note and the `Revised by` line were added and before the repair.

- **Retracted** (consults of 05:16Z and 06:48Z, option 3: drop, not narrow): the claim that the tag parser accepts any `[a-zA-Z_]+` name, and any sentence about what the parser accepts or about the own-key guard as defence in depth. The repair is applied in this contract by one Builder edit (made while #1880 waited for its gate and for a green night, in its own worktree); the sentences below were void as worded and now read as follows.
  - Section 1, "Blind spot" bullet (`:34`): keeps the plain-object lookup (`voiceModulation.ts:124`), the inherited member, the `NaN` consequence and "Today the lookup is unreachable from speech; A makes it reachable, so A carries the guard". The parser sentence and the `or _raw` clause that rode on it are dropped; nothing is added.
  - Section 1a, the REPLACE comment (`:62-64`), and the built comment it mirrors (`ui/src/audio/voiceModulation.ts:124-126`): two lines, `` // #1910 A: own keys only: a plain-object lookup of a name such as `constructor` or `__proto__` `` and `// returns an inherited member and would turn every factor into NaN.` The code line under it does not change. The older comment above it (`voiceModulation.ts:121-122`) also loses its last clause, "-- the server-side parser (parse_intent_self_tag) is the boundary" (comment only).
  - The PR body draft lost its parser sentence and "defense in depth"; commit message c0 holds none of the contested terms (no edit).
- **Facts** (read on this worktree, HEAD `82a8158c`; the orchestrator re-read them on main `6e55ff9f`, where only the two `crew_profile.py` anchors of the second fact moved):
  - `_TAG_RE` (`src/probos/avatars/divergence_detector.py:94-97`) matches any `[a-zA-Z_]+` name; `parse_intent_self_tag` (`:244-262`) lowercases it (`:261`) and returns it only when the name check at `:100-127` maps it: a v1 intent, or a declared custom emotion whose `inherits` is a v1 name.
  - A custom emotion name must match `^[a-z][a-z_]{0,29}$` (`src/probos/crew_profile.py:194`, checked at `:501`) and must not be a v1 name (`:511-516`); on main `6e55ff9f` the two checks sit at `:506` and `:516-521`. `constructor` passes both, so a profile can declare it; for that name the own-key guard is the real defence, not a second layer.
  - Step 9 (`src/probos/cognitive/dm/reply_pipeline.py:2752`, `... or _raw`) forwards unchanged a name its own profile read cannot map, and `build_response` puts it in the route's `emotion` field (`:2770`). Section 2 stays as written: the guard covers whatever name arrives, and Section 1's Solution already states the unknown-intent rule.
  - On the base the one production call of `applyEmotionalModulation` is `ui/src/audio/voice.ts:1127`, with no intent (enumerated by a search for `applyEmotionalModulation(` over `ui/src` with test directories excluded; the only other hit is the definition, `voiceModulation.ts:89`).
- **Box D, read narrowly.** Revision 1's decline (at the end of this file) rests on a search of `custom_emotions` by name. It says that search found no writer of the field today; it is not a guarantee, and it does not cover a writer that sets the field by pattern (generic attribute or dict construction) or a profile file written by hand and loaded through `from_dict`. Its trigger stands.
- **Unchanged:** the own-key guard and its code line (`:65`), its tests (the `it.each` in `ui/src/__tests__/voiceModulation.test.ts` and case A4 in `voice.perEmotion.test.tsx`), mutant M-A6 and its kill, and every other section.

## 0. Section list and size (one Builder delegation; split after section 1 if two)

| sec | box | files | size |
|---|---|---|---|
| 1 | A + E | `ui/src/audio/voice.ts`, `ui/src/audio/voiceModulation.ts`, `src/probos/audio/tts/delivery.py`, 3 test files | about 25 source lines, 130 test lines: M |
| 2 | D | none (left out, with the decision) | 0 |
| 3 | C | `src/probos/runtime.py`, `src/probos/cognitive/dm/reply_pipeline.py` (comments) | about 10 lines: S |
| 4 | G | `src/probos/audio/tts/prosody.py` (comment) | 2 lines: S |
| 5 | I | `src/probos/routers/avatars.py`, `tests/test_bf1012_tts_observed.py` | 3 + 6 lines: S |
| 6 | J | `tests/test_ad738g_s3a_synthesizer_lipsync.py` | about 45 lines: S |
| 7 | H | `docs/development/architect-standards.md` | 1 line: S |

If the orchestrator splits the delegation: section 1 alone, then sections 3 to 7 together. Sections 3 to 7 share no file with section 1.

## 1. Box A + E: the reply's intent on each speech path

### Problem (premise re-run on this tree: holds)

- The reply carries its intent as `emotion`: `step_9_emotion_resolve` sets `self.ctx.emotion = resolve_emotion_to_v1(_raw, _custom) or _raw` (`cognitive/dm/reply_pipeline.py:2752`), `build_response` returns it (`:2770`), `ProfileChatTab.tsx:2062-2069` passes it to `speakResponse(..., emotion)` (`voice.ts:388-395`), and the queue entry carries it to `_playNow` (`voice.ts:636`).
- Server path: `_prepareServerSpeech` posts it (`voice.ts:805-811`), and the server voice applies the rule's speed (Kokoro: `kokoro_speed`, `audio/tts/kokoro_backend.py:84-94`; Piper: its AD-738e-1 length-scale table). The play half then sets `audio.volume` and `audio.playbackRate` from `_resolveEffectiveProfile(profile, agent_id)` (`voice.ts:915-917`), which has no intent, so the rule's volume never reaches server audio (box E).
- Browser path: `_speakBrowserFallback` (`voice.ts:1144-1150`) takes no emotion; its seven callers (`:671`, `:675`, `:698`, `:906`, `:1081`, `:1091`, `:1099`) pass none; and `_resolveEffectiveProfile` calls `applyEmotionalModulation({...}, signals)` with two arguments (`voice.ts:1127-1135`), although its third parameter `intent?: string` (`voiceModulation.ts:89-93`) is where `intent_rules` apply (`:120-130`). So no intent rule applies when the browser speaks (box A).
- Rules (`ui/src/audio/modulation_manifest.json:18-27`): only `apologetic` has a volume other than 1.00 (0.94, `:22`).
- Blind spot found while verifying: `INTENT_RULES[intent]` (`voiceModulation.ts:124`) is a plain-object lookup, so a name such as `constructor`, `toString` or `__proto__` would return an inherited member and turn every factor into `NaN` once A passes the intent. Today the lookup is unreachable from speech; A makes it reachable, so A carries the guard.

### Solution (the rule)

| path | which intent | pitch | rate | volume | source |
|---|---|---|---|---|---|
| browser (`_speakBrowserFallback`, every caller) | the queue entry's `emotion` | rule's | rule's | rule's | `applyEmotionalModulation(base, signals, emotion)` |
| server audio (`_playPreparedSpeech`) | the same | not applied (as today) | **not** applied by the player: the server voice owns the speed of what it synthesizes; applying it again would double it | rule's | `audio.volume` from the intent-modulated profile; `audio.playbackRate` from the profile without intent (unchanged) |

- **Unknown intent** (a name not an own key of `intent_rules`, including `constructor` and `__proto__`): no factor applies, on either path; the result equals the no-intent result.
- **No `agent_id`**: `_resolveEffectiveProfile` modulates nothing without an agent (`voice.ts:1120`), as today; the intent is ignored with it.
- **No emotion** (the zero-config default: `avatar_telemetry.divergence_detection` defaults to `False`, `config.py:2036`, so no tag is asked for and `emotion` is `null`): every value is byte-for-byte what it is today. On the server path the second modulation is not even computed (`emotion ? ... : effective`).
- **An intent whose volume is 1.00** (seven of eight): `audio.volume` is bit-identical to today (`x * 1.0 === x` in IEEE 754).
- **Agent note (AD-727 honesty).** The server's next-turn and history note says a missing volume "was not applied" / "cannot be applied" (`audio/tts/delivery.py:193-201`). After E the HXI player applies it, so the note gains one sentence whenever volume is among the missing dimensions: `The HXI player sets the rule's volume 0.94 on the audio it plays; the server does not observe it.` The counts stay the server's. `voice.ts` is the only client of `POST /api/avatars/tts` (Absence 3), so the sentence is true of every client.

Rejected: a new `voice.ts` helper that reads `intent_rules` itself (a second reader of the manifest beside `applyEmotionalModulation`); passing the intent's rate to `playbackRate` on server audio (double application, and it would also move pitch because `preservesPitch` is false, `voice.ts:918`); a client report of the applied volume to the server (AD-1371 S2's territory, #1897).

### Section 1a: `ui/src/audio/voiceModulation.ts` (own keys only)

SEARCH:
```ts
  if (intent !== undefined && intent !== null) {
    const rule = INTENT_RULES[intent];
    if (rule !== undefined) {
```
REPLACE:
```ts
  if (intent !== undefined && intent !== null) {
    // #1910 A: own keys only: a plain-object lookup of a name such as `constructor` or `__proto__`
    // returns an inherited member and would turn every factor into NaN.
    const rule = Object.prototype.hasOwnProperty.call(INTENT_RULES, intent) ? INTENT_RULES[intent] : undefined;
    if (rule !== undefined) {
```

### Section 1b: `ui/src/audio/voice.ts`, `_resolveEffectiveProfile` takes the intent

SEARCH:
```ts
/** AD-738: factor out per-agent modulation resolution so both server and
 *  fallback paths apply AD-735 volume + AD-737 emotion modulation. */
function _resolveEffectiveProfile(
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
): VoiceProfile {
```
REPLACE:
```ts
/** AD-738: factor out per-agent modulation resolution so both server and
 *  fallback paths apply AD-735 volume + AD-737 emotion modulation. #1910 A: `intent`
 *  is the reply's intent name (the queue entry's `emotion`); each caller decides which
 *  of the modulated values its path applies. */
function _resolveEffectiveProfile(
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
  intent?: string,
): VoiceProfile {
```
SEARCH:
```ts
          volume: profile?.volume ?? 0.8,
        },
        signals,
      );
```
REPLACE:
```ts
          volume: profile?.volume ?? 0.8,
        },
        signals,
        intent,
      );
```

### Section 1c: `_speakBrowserFallback` takes a required `emotion` and applies the whole rule

The parameter is required (`string | undefined`) so `tsc -b` rejects any caller that omits it.

SEARCH:
```ts
function _speakBrowserFallback(
  text: string,
  profile?: VoiceProfile,
  agent_id?: string,
  utterance_id?: number,
  last?: boolean,
): void {
```
REPLACE:
```ts
function _speakBrowserFallback(
  text: string,
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
  emotion: string | undefined,
  utterance_id?: number,
  last?: boolean,
): void {
```
SEARCH:
```ts
  const utterance = new SpeechSynthesisUtterance(text);
  const effective = _resolveEffectiveProfile(profile, agent_id);
```
REPLACE:
```ts
  const utterance = new SpeechSynthesisUtterance(text);
  // #1910 A: the browser speaks the reply's whole intent rule (rate, pitch and volume).
  const effective = _resolveEffectiveProfile(profile, agent_id, emotion);
```
Callers. The three calls in `_playNow` (`:671`, `:675`, `:698`, where `emotion` is in scope from `:636`) are the only occurrences of this exact text; replace all three:
```ts
_speakBrowserFallback(text, profile, agent_id, utterance_id);
```
with
```ts
_speakBrowserFallback(text, profile, agent_id, emotion, utterance_id);
```
The four calls in `_playPreparedSpeech` (`:906`, `:1081`, `:1091`, `:1099`) are the only occurrences of this exact text; replace all four:
```ts
_speakBrowserFallback(text, profile, agent_id, utterance_id, last);
```
with
```ts
_speakBrowserFallback(text, profile, agent_id, emotion, utterance_id, last);
```

### Section 1d: `_playPreparedSpeech` takes `emotion`; server audio takes the rule's volume only

SEARCH:
```ts
async function _playPreparedSpeech(
  prepared: PreparedSpeech | null,
  text: string,
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
  utterance_id: number,
```
REPLACE:
```ts
async function _playPreparedSpeech(
  prepared: PreparedSpeech | null,
  text: string,
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
  emotion: string | undefined,
  utterance_id: number,
```
SEARCH:
```ts
    const effective = _resolveEffectiveProfile(profile, agent_id);
    audio.volume = Math.max(0, Math.min(1, effective.volume ?? 0.8));
    audio.playbackRate = _playbackRate(effective.rate);
```
REPLACE:
```ts
    const effective = _resolveEffectiveProfile(profile, agent_id);
    // #1910 E: the intent's volume reaches server audio here. Its rate does not: the server voice
    // owns the speed of what it synthesized (Kokoro applies the rule's rate, Piper its AD-738e-1
    // length scale), and applying it again would double it. playbackRate stays the profile's.
    const voiced = emotion ? _resolveEffectiveProfile(profile, agent_id, emotion) : effective;
    audio.volume = Math.max(0, Math.min(1, voiced.volume ?? 0.8));
    audio.playbackRate = _playbackRate(effective.rate);
```
Callers (both already have `emotion` in scope):
- `:725-726`: `prepared, sentence, profile, agent_id, utterance_id, index === last, index === 0,` becomes `prepared, sentence, profile, agent_id, emotion, utterance_id, index === last, index === 0,`
- `:783`: `return await _playPreparedSpeech(prepared, text, profile, agent_id, utterance_id, undefined, true);` becomes `return await _playPreparedSpeech(prepared, text, profile, agent_id, emotion, utterance_id, undefined, true);`

`playMs` (`:845-847`) keeps `_playbackRate(profile?.rate)`: the rate on server audio is unchanged.

### Section 1e: `src/probos/audio/tts/delivery.py`, the note names what the player applies

SEARCH:
```python
            parts.append(f"The rule's {listed} {verb_phrase}.")
            if any(d in ("pitch", "volume") for d in missing):
                parts.append(f"{name} has no pitch or volume control.")
```
REPLACE:
```python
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
```

### Tests (section 1)

**`ui/src/audio/__tests__/voice.perEmotion.test.tsx`** (sibling: AD-738e-1's emotion-forwarding tests). Add `describe('#1910 A and E: the reply intent on each speech path')`. Each new case calls `vi.resetModules()` before `await import('../voice')`, so it gets a fresh queue and a fresh store (idle signals: `voice.test.ts:51-59` shows a fresh store leaves the profile unmodulated). Every case speaks with profile `{ pitch: 1.0, rate: 1.0, volume: 1.0 }` and agent `'counselor'`, so the expected values are the rule's factors.

| id | path and set-up | emotion | asserts |
|---|---|---|---|
| A1 | browser, sync (`globalThis.fetch = undefined`, `:671`) | `excited` | utterance `rate` 1.05, `pitch` 1.06, `volume` 1.0 (toBeCloseTo 9) |
| A2 | browser, probed (status `{ enabled: false, backend: 'browser' }`, `:698`) | `apologetic` | `pitch` 0.96, `rate` 1.0, `volume` 0.94 |
| A3 | browser, cached status (`:675`): speak once with no emotion, fire that utterance's `onend`, flush, speak again | `apologetic` | the second utterance's `volume` 0.94 |
| A4 | browser, sync | none, and `constructor`, `nonexistent` (`it.each`) | `rate`, `pitch`, `volume` all `toBe(1)`; none `NaN` |
| A5 | server, POST returns `ok: false` (prepared `null`, `:906`) | `apologetic` | the browser utterance's `volume` 0.94 |
| E1 | server (`_makeFetchMock`, piper) | `apologetic` | `createdAudios[0].volume` toBeCloseTo 0.94; `playbackRate` `toBe(1)` |
| E2 | server | `excited` | `playbackRate` `toBe(1)` (not 1.05); `volume` `toBe(1)` |
| E3 | server | none, and `warm` (`it.each`) | `volume` `toBe(1)` and `playbackRate` `toBe(1)`: the default-unchanged pin |

(E4, the pipelined path: status `{ enabled: true, backend: 'piper', sentence_pipelining_enabled: true }`, text `'One. Two.'`, emotion `apologetic`: every created audio's `volume` toBeCloseTo 0.94, and every `playbackRate` `toBe(1)`.)

**`ui/src/__tests__/voiceModulation.test.ts`** (sibling: `'unknown intent name is silently dropped'`, `:220-225`). Add `it.each(['constructor', 'toString', '__proto__', 'hasOwnProperty'])('an inherited object key is not an intent (%s)', ...)`: `applyEmotionalModulation(baseline(), signals(), name)` `toEqual` `applyEmotionalModulation(baseline(), signals())`.

**`tests/test_bf1012_delivery_check.py`** (sibling: `test_note_strings`, `:525-578`).
- Update `_APOLOGETIC_PLANNED` (`:519-522`) to `"Delivery: planned for Kokoro at speed 1.00. The rule's pitch 0.96 and volume 0.94 cannot be applied. Kokoro has no pitch or volume control. The HXI player sets the rule's volume 0.94 on the audio it plays; the server does not observe it. 0 of 2 changes can be delivered on this voice."` Record inline: `# #1910 E: the player applies the volume; this pins the sentence that says so.` Its other readers (`:530`, `:697`, `:811`) need no edit.
- Add a case `pytest.param(_piper(), "apologetic", False, "Delivery: planned for Piper at length scale 1.00 (speed 1.00). The rule's pitch 0.96 and volume 0.94 cannot be applied. Piper has no pitch or volume control. The HXI player sets the rule's volume 0.94 on the audio it plays; the server does not observe it. 0 of 2 changes can be delivered on this voice.", id="piper-apologetic-history")`. The Builder confirms the Piper apologetic plan values by running the case once before asserting the text (the rule's rate is 1.00, so the length scale is the Piper default; if `_piper()` yields another length scale, keep the measured one and say so in the report).
- The existing `reassuring`, `excited` and `warm` cases pin that a note without a missing volume gains no sentence.

### Mutation table (section 1)

| id | mutant | killed by |
|---|---|---|
| M-A1 | `_speakBrowserFallback` calls `_resolveEffectiveProfile(profile, agent_id)` (drops the intent) | A1, A2 |
| M-A2 | `:671` passes `undefined` for `emotion` | A1 |
| M-A3 | `:698` passes `undefined` | A2 |
| M-A4 | `:675` passes `undefined` | A3 |
| M-A5 | `:906` passes `undefined` | A5 |
| M-A6 | own-key guard removed (`INTENT_RULES[intent]`) | `voiceModulation.test.ts` it.each; A4 (`constructor`) |
| M-E1 | server `audio.volume` from `effective` (intent dropped) | E1, E4 |
| M-E2 | server `playbackRate` from `voiced` (intent rate applied twice) | E2 |
| M-E3 | `:725-726` passes `undefined` for `emotion` | E4 |
| M-E4 | `:783` passes `undefined` | E1 |
| M-N1 | the new note sentence removed | `kokoro-apologetic-next-turn`, `piper-apologetic-history` |
| M-N2 | condition `if missing:` instead of `if "volume" in missing:` | `kokoro-reassuring-next-turn`, `kokoro-excited-clamped-history`, `piper-warm-history` |
| M-N3 | value printed from `rule_value('pitch')` | `kokoro-apologetic-next-turn` (0.96 for 0.94) |

Recorded survivors: `undefined` passed at `:1081` (needs a speech hold and a refused first `play()`), `:1091` and `:1099` (a refused or throwing play). The required parameter makes a dropped argument a type error; passing `undefined` there on purpose is the surviving mutant, accepted because each site needs a fault double the sibling files build for other properties (`voice.speechHold.test.tsx`, `voice.balancedEnd.test.tsx`). If the Builder finds a ready helper there that rejects `play()`, add `:1091` as A6.

## 2. Box D: left out of this contract (decision)

**The premise the batch was planned on does not hold.** D was planned as "the TTS rate change in `reply_pipeline.py`". On this tree the delta cannot be delivered from the reply pipeline alone:
- the TTS request carries only `emotion` (`voice.ts:805-811`); the route validates it as a v1 name (`routers/avatars.py:278-284`); Kokoro's speed reads only the v1 manifest rule (`kokoro_backend.py:84-94`, `intent_rule_factors`, `avatars/telemetry.py:284-293`), which knows no custom name;
- sending the custom name instead of the parent would lose the parent's rule on Kokoro and Piper and in the browser (A), because none of them can map a custom name.

Delivering `rate_shift` needs either a new wire field (reply, `ProfileChatTab.tsx`, `voice.ts` body, route) or a route-side association of the request with the reply's custom intent (the per-agent match the delivery record already uses, `delivery.py:231-234`, approximate until AD-1371 S2), plus a speed input on the backend seam (`KokoroBackend.synthesize`, `kokoro_backend.py:161-180`; and a Piper decision). That is 5 to 7 files and a design choice, not one line.

**Reach is opt-in, not ordinary**: no shipped profile, config or route writes `custom_emotions` (Absence 5); only a crew-profile file an operator writes reaches it.

**Decision (superseded the same day: the Architect's consult of 18:34Z, after this section was written, declined D because no shipped profile, config or route writes the field (Absence 5), with a trigger; see Revision 1):** D stays open on #1910 as its only remaining box, and is drafted as its own BF after this batch (it must follow this slice because it touches `voice.ts`). Recommended design for that contract: the route-side association (no UI change), reading the speaker's current `divergence_results` entry, applying `1 + rate_shift` only when that entry's custom name maps to the posted parent, with a `rate_factor` keyword on `KokoroBackend.synthesize` and `kokoro_speed`, Piper unchanged and recorded. This is inside the envelope (a P3 bug, no Captain condition).

## 3. Box C: the correction slot's comments say what reads it

### Problem (holds)
`runtime.py:925-930` says "TTS reads the slot AFTER the reply returns", and `reply_pipeline.py:660-664` says "TTS has had its chance to read it ... keeps the slot populated through the TTS read window". No speech path reads `divergence_corrections` (Absence 1): its reads are the per-utterance budget check in `apply_divergence_check` (`avatars/divergence_detector.py:552`, `:570`) and the clear in step 1 (`reply_pipeline.py:665-667`). `auto_correct_enabled` defaults to `False` (`config.py:2053`), so in the default configuration the slot is never written.

### Change
`src/probos/runtime.py`, SEARCH:
```python
        # Cleared at the START of the NEXT DM reply by
        # DmReplyPipeline.step_1_sanity_gate_retry (NOT at step_7;
        # TTS reads the slot AFTER the reply returns).
        self.divergence_corrections: dict[str, "DivergenceResult"] = {}
```
REPLACE:
```python
        # Cleared at the START of the NEXT DM reply by
        # DmReplyPipeline.step_1_sanity_gate_retry. No speech path reads it
        # (#1910 C): its only reads are apply_divergence_check's per-utterance
        # budget check and that clear, so a corrected modulation is computed
        # and stored but never spoken.
        self.divergence_corrections: dict[str, "DivergenceResult"] = {}
```
`src/probos/cognitive/dm/reply_pipeline.py`, SEARCH (its fourth line carries two U+2014 dashes, copied from the source so the block matches; the only non-ASCII text in this contract; the REPLACE is ASCII):
```python
        # AD-722a-4: clear the per-utterance correction slot from the
        # PRIOR reply. TTS has had its chance to read it between the
        # prior reply's return and this new reply's arrival. Clearing
        # here — not in step_7 — keeps the slot populated through the
        # TTS read window. Tier-2 guarded: missing slot is benign.
```
REPLACE:
```python
        # AD-722a-4: clear the per-utterance correction slot from the
        # PRIOR reply, so apply_divergence_check's one-correction budget
        # starts empty for this reply. No speech path reads the slot
        # (#1910 C; see runtime.divergence_corrections). Tier-2 guarded:
        # missing slot is benign.
```
### Pin
Text only; no pytest (a test asserting comment wording pins wording, the `?raw` anti-pattern). Killer of the revert mutant: acceptance grep 1 (section 9). Behaviour pins stay `tests/test_ad722a4_auto_correction.py`.

## 4. Box G: the Piper table names the renumbered marker

`src/probos/audio/tts/prosody.py`, SEARCH:
```python
    # Future tuning: ``warm`` / ``apologetic`` / ``playful`` / ``reassuring``
    # may add entries; tracked as forward marker AD-738e-2.
```
REPLACE:
```python
    # Future tuning: ``warm`` / ``apologetic`` / ``playful`` / ``reassuring``
    # may add entries; tracked as forward marker AD-738e-2-prosody (renumbered
    # in Wave 159; AD-738e-2 is the Refs-trailer rule, DECISIONS.md).
```
Evidence: `DECISIONS.md:10673` and `:10747` (the renumber), `:10754` (AD-738e-2 is the Refs-trailer rule). Pin: acceptance grep 2; no pytest (same reason as C). The table's tests (`tests/test_ad738e_1_per_emotion_prosody.py`) do not read the comment (Absence 7).

## 5. Box I: the route imports the synthesis recorder at module load

### Problem (holds)
`routers/avatars.py:342` imports `record_tts_synthesis` inside `tts`, while `:17` already imports `probos.audio.tts.piper_backend`, which loads the `probos.audio.tts` package (`audio/tts/__init__.py:8-11`, including `kokoro_backend`, which loads `avatars.telemetry`). `delivery.py`'s own imports (`:19-22`: `kokoro_backend`, `prosody`, `avatars.telemetry`, `config`) are therefore already loaded when the router loads, and none of them imports `probos.routers` (Absence 6). No cycle.

### Change
SEARCH:
```python
from probos.audio.tts.piper_backend import resolve_voices_dir
from probos.routers.deps import get_runtime
```
REPLACE:
```python
from probos.audio.tts.delivery import record_tts_synthesis
from probos.audio.tts.piper_backend import resolve_voices_dir
from probos.routers.deps import get_runtime
```
SEARCH:
```python
        # BF-1012 (#1899): what was synthesized for this speaker, for the next-turn note.
        from probos.audio.tts.delivery import record_tts_synthesis
        record_tts_synthesis(
```
REPLACE:
```python
        # BF-1012 (#1899): what was synthesized for this speaker, for the next-turn note.
        record_tts_synthesis(
```
**Keep `from probos.audio.tts import select_backend` (`:330`) inside the function.** `tests/test_bf1012_tts_observed.py:142` patches `probos.audio.tts.select_backend`, which a function-level import reads at call time; a module-level import would bind the original and break that fixture.

### Test
`tests/test_bf1012_tts_observed.py` (sibling: the route tests that use `avatars_router_mod`, `:40`, `:472`):
```python
def test_the_route_module_binds_the_synthesis_recorder_at_load() -> None:
    # #1910 I: the router binds record_tts_synthesis at import, beside its other audio.tts import.
    from probos.audio.tts import delivery
    assert avatars_router_mod.record_tts_synthesis is delivery.record_tts_synthesis
```
Mutant M-I1 (the import moved back into the function): `AttributeError`, killed. The route tests of the same file (`test_cross_seam_extended_through_the_route`, `:585`, and the `speech` fixture tests) pin that the record is still written. No test patches `delivery.record_tts_synthesis` (Absence 4), so binding at load changes no test's double.

## 6. Box J: the audio-to-avatars scan reads relative and dynamic imports

### Problem (holds)
`test_v3_audio_imports_from_avatars_only_the_manifest_rule_read` (`tests/test_ad738g_s3a_synthesizer_lipsync.py:130-143`) reads `node.module` (`:138-142`) and ignores `node.level`, so `from ...avatars.telemetry import x` (module `avatars.telemetry`, level 3) is not seen; it does not look at calls, so `importlib.import_module("probos.avatars...")` is not seen either. Its comment says so (`:121-122`). No module under `src/probos/audio` uses a relative or a dynamic import today (Absence 2), so the rewrite changes no result on this tree.

**Dynamic-import policy (decided):** any `import_module(...)` or `__import__(...)` call under `src/probos/audio` is an edge `(file, "<dynamic import>", "*")`, which the allowed set never holds, so the test fails. Its target cannot be read from source in general, and none exists; a future one must be added to the allowed set with its reason. The scan recognises the two spellings by the callee's own name (`importlib.import_module(...)`, `import_module(...)`, `__import__(...)`); an aliased spelling is not recognised (round-1 finding, recorded in Revision 1).

### Change
SEARCH (comment, `:119-123`):
```python
# rule read. What test_v3 checks: every ABSOLUTE `import probos.avatars...` / `from probos.avatars... import`
# anywhere under src/probos/audio (including inside functions and under TYPE_CHECKING) equals this set, so a new
# one fails and so does an allowed one that disappears (equality, not subset). What it does not check: relative
# imports and importlib calls are not scanned (recorded as a follow-up). test_v3b pins that probos.avatars.telemetry
# loads no audio module; test_v3c catches a cycle that breaks import (a non-zero exit), not a benign one.
```
REPLACE:
```python
# rule read. What test_v3 checks: every `import probos.avatars...` / `from probos.avatars... import` anywhere under
# src/probos/audio (including inside functions and under TYPE_CHECKING), and every relative import read against
# the module's own package, equals this set, so a new one fails and so does an allowed one that disappears
# (equality, not subset). A call spelled import_module or __import__ under audio fails it too (#1910 J): its
# target cannot be read from source, and no audio module makes one (an aliased spelling is not recognised).
# test_v3b pins that probos.avatars.telemetry loads no audio module; test_v3c catches a cycle that breaks import
# (a non-zero exit), not a benign one.
```
SEARCH (the test, `:130-143`, whole function) and REPLACE with:
```python
def _audio_to_avatars_edges(rel: str, source: bytes) -> set[tuple[str, str, str]]:
    """#1910 J: the audio -> avatars import edges of one module: absolute imports, relative imports read
    against the module's package, and a call spelled ``import_module`` or ``__import__`` as
    ``(rel, "<dynamic import>", "*")``."""
    package = rel.removeprefix("src/").removesuffix(".py").split("/")[:-1]  # an __init__.py: its own package
    found: set[tuple[str, str, str]] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {(rel, a.name, "*") for a in node.names
                      if a.name == "probos.avatars" or a.name.startswith("probos.avatars.")}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - node.level + 1]
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = node.module or ""
            if module == "probos.avatars" or module.startswith("probos.avatars."):
                found |= {(rel, module, a.name) for a in node.names}
            elif module == "probos":
                found |= {(rel, "probos.avatars", "*") for a in node.names if a.name == "avatars"}
        elif isinstance(node, ast.Call):
            func = node.func
            called = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
            if called in ("import_module", "__import__"):
                found.add((rel, "<dynamic import>", "*"))
    return found


def test_v3_audio_imports_from_avatars_only_the_manifest_rule_read() -> None:
    found: set[tuple[str, str, str]] = set()
    for path in sorted((_REPO / "src" / "probos" / "audio").rglob("*.py")):
        found |= _audio_to_avatars_edges(path.relative_to(_REPO).as_posix(), path.read_bytes())
    assert found == _AUDIO_TO_AVATARS_ALLOWED


_X = "src/probos/audio/tts/x.py"
_INIT = "src/probos/audio/__init__.py"


@pytest.mark.parametrize(
    ("rel", "source", "expected"),
    [
        pytest.param(_X, "from ...avatars.telemetry import intent_rule_factors\n",
                     {(_X, "probos.avatars.telemetry", "intent_rule_factors")}, id="relative-three-dots"),
        pytest.param(_X, "from ... import avatars\n", {(_X, "probos.avatars", "*")}, id="relative-package-name"),
        pytest.param(_INIT, "from ..avatars import telemetry\n",
                     {(_INIT, "probos.avatars", "telemetry")}, id="relative-from-a-package-init"),
        pytest.param(_X, "from .backends import TTSBackend\nfrom .. import tts\n", set(), id="relative-inside-audio"),
        pytest.param(_X, "import importlib\nimportlib.import_module('probos.audio.tts')\n",
                     {(_X, "<dynamic import>", "*")}, id="dynamic-importlib"),
        pytest.param(_X, "m = __import__('json')\n", {(_X, "<dynamic import>", "*")}, id="dynamic-builtin"),
        pytest.param(_X, "from probos.avatars.telemetry import intent_rule_factors\n",
                     {(_X, "probos.avatars.telemetry", "intent_rule_factors")}, id="absolute-as-before"),
    ],
)
def test_v3d_the_scan_reads_relative_and_dynamic_imports(
    rel: str, source: str, expected: set[tuple[str, str, str]],
) -> None:
    assert _audio_to_avatars_edges(rel, source.encode()) == expected
```
### Mutants

| id | mutant | killed by |
|---|---|---|
| M-J1 | relative resolution removed (`module = node.module or ""` always) | `relative-three-dots`, `relative-package-name`, `relative-from-a-package-init` |
| M-J2 | off by one (`package[: len(package) - node.level]`) | `relative-three-dots` |
| M-J3 | call branch removed | `dynamic-importlib`, `dynamic-builtin` |
| M-J4 | `__init__.py` taken as a module of its parent (`[:-2]` for `__init__`) | `relative-from-a-package-init` |
| M-J5 | relative imports counted whatever they name | `relative-inside-audio` |

`test_v3` itself must stay green on this tree (it reads the same two allowed edges).

## 7. Box H: a review flag for directory-wide import-ban tests

`docs/development/architect-standards.md`, after the **Circular import risk** flag (`:43`), add:
```markdown
- **Import-ban test missed**: "Before writing 'no import cycle' or telling the Builder to keep an import, search `tests/` for AST scans of the importing directory (`ast.ImportFrom` in a test that walks that directory), not only `LAYER_MAP` in `tests/test_layer_boundaries.py`, and put every hit in the focused gate. BF-1012: AD-738g S3a's `test_v3` failed at the M3 gate because the earlier focused gates left it out (#1899, #1910 H)."
```
Pin: acceptance grep 3. (This contract applied the flag to section 5: the scans of `src/probos/routers` were searched; none covers `avatars.py`, section 12.)

## 8. What the Captain hears and sees

- **Browser voice** (TTS backend `browser`, or a server voice that degraded to the browser), with divergence detection on (the shipped `config/system.yaml:1625` turns it on): each reply now sounds its intent's rule: `warm` slightly slower and higher, `concerned` 8% slower, `excited` 5% faster and higher, `apologetic` slightly lower and 6% quieter, `formal` 3% slower, `playful` faster and higher, `reassuring` slower and lower, `neutral` unchanged.
- **Server voice** (Kokoro, or Piper as shipped, `config/system.yaml:1731`): only `apologetic` replies change, 6% quieter (about 0.5 dB). Speed and pitch are as before.
- **Unchanged**: every reply without an intent (the zero-config default: divergence detection off, `config.py:2036`; TTS backend `browser`, `config_models/experience.py:1050`), every reply spoken without an agent, every server-voice reply whose intent's volume is 1.00, unknown intent names, and every utterance's start, end and timing events.
- **The agent's note** for an `apologetic` reply on a server voice gains one sentence saying the HXI player sets the rule's volume and the server does not observe it.
- Comments, the review-standards line and the import scan (C, G, H, I, J) change nothing the Captain hears or sees.

## 9. Acceptance criteria

1. `rg -n "TTS reads the slot|TTS has had its chance|TTS read window" src/` returns nothing (C).
2. `rg -n "forward marker AD-738e-2\.$" src/` returns nothing, and `rg -n "AD-738e-2-prosody" src/probos/audio/tts/prosody.py` returns one line (G).
3. `rg -n "Import-ban test missed" docs/development/architect-standards.md` returns one line (H).
4. `rg -n "from probos.audio.tts.delivery import record_tts_synthesis" src/probos/routers/avatars.py` returns exactly one line, at module level (I).
5. Every focused test in section 11 passes; every mutant in sections 1 and 6 is killed by the named test or listed as a recorded survivor.
6. `npx tsc -b` in `ui/` passes (the required `emotion` parameter).
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. What this does NOT change

- Box D (section 2), B and F (#1899), K (#1897).
- The intent rule table (`modulation_manifest.json`, the Captain-ratified M1 values) and AD-738e-1's Piper table values.
- Trust and Hebbian inputs of the intent check (AD-727 rule 1 and rule #8): `divergence_detector.py` is not edited.
- The server's speed for any intent, and the TTS request body.
- The modulation indicator (`hasMeaningfulModulation` and its callers), which stays intent-free.
- `select_backend`'s function-level import in the route (section 5).
- `whisperStt.ts` and every other `ui/src/audio` file except `voice.ts` and `voiceModulation.ts`.
- `HTMLMediaElement.volume` is not settable from script on iOS Safari; E has no effect there (recorded, not handled).

**Files changed:** `ui/src/audio/voice.ts`, `ui/src/audio/voiceModulation.ts`, `ui/src/audio/__tests__/voice.perEmotion.test.tsx`, `ui/src/__tests__/voiceModulation.test.ts`, `src/probos/audio/tts/delivery.py`, `tests/test_bf1012_delivery_check.py`, `src/probos/runtime.py`, `src/probos/cognitive/dm/reply_pipeline.py`, `src/probos/audio/tts/prosody.py`, `src/probos/routers/avatars.py`, `tests/test_bf1012_tts_observed.py`, `tests/test_ad738g_s3a_synthesizer_lipsync.py`, `docs/development/architect-standards.md`; trackers `PROGRESS.md`, `DECISIONS.md`.

## 11. Focused gate and tracking

**Python** (from the repository root; Windows paths as used here):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1012_delivery_check.py tests/test_bf1012_tts_observed.py tests/test_ad738g_s3a_synthesizer_lipsync.py tests/test_ad722a4_auto_correction.py tests/test_ad738e_1_per_emotion_prosody.py tests/test_layer_boundaries.py -q -n 0
```
Duration: `tests/fixtures/file_durations.json` records only `tests/test_ad722a4_auto_correction.py` (0.0 s, `:680`); the other five files are not in the record, so the set is not measured. `test_ad738g_s3a` spawns fresh interpreters (`test_v3b`, `test_v3c`), its slowest part.

**Vitest** (CI runs `npm run test` in `ui/`, `.github/workflows/ci.yml:273-274`; `ui/package.json:10` maps it to `vitest run`; vitest 4.1.12, `:46`). From `ui/`:
```
npx vitest run src/audio/__tests__/voice.perEmotion.test.tsx src/__tests__/voiceModulation.test.ts src/audio/__tests__/voice.test.ts src/audio/__tests__/voice.serverTts.test.tsx src/audio/__tests__/voice.pipelining.test.tsx src/audio/__tests__/voice.prefetch.bf918.test.tsx src/audio/__tests__/voice.balancedEnd.test.tsx src/audio/__tests__/voice.speechHold.test.tsx src/audio/__tests__/voice.agentVoice.test.tsx
npx tsc -b
```
(`npx tsc -b` is the first half of `npm run build`, `ui/package.json:8`, which CI runs at `ci.yml:277-278`.) Duration: not measured (no vitest timing record in the repository). Requires an installed `ui/node_modules`; this contract does not install one.

**Suggested commit subjects** (no AD or BF token):
1. `#1910: the build prompt of the intent and prosody residuals (Refs #1910)`
2. `#1910: the browser voice applies the reply intent, server audio its volume, and five text and test repairs (Refs #1910)`
3. `#1910: the tracker entries of the intent and prosody residuals (Refs #1910)`

**Trackers.** `PROGRESS.md`: at the top, above whatever entry is first at build time. `DECISIONS.md`: first entry under `## Era V -- Civilization (Phases 31-36)` (`:11`), above whatever entry is first at build time. The roadmap's Bug Tracker carries no recent BF rows (no BF-1060 to BF-1079 row) and is not edited. Exact text (ASCII):

PROGRESS.md:
```markdown
**BF-1083 (2026-12-15), #1910 A, E, C, G, I, J, H -- the browser voice speaks the reply's intent, server audio takes the intent's volume, and five text and test repairs.**
- **Cause.** The reply's intent reached the server voice but not the browser voice: the profile step of `ui/src/audio/voice.ts` called `applyEmotionalModulation` without the intent, so no intent rule applied when the browser spoke, and server audio took its volume from the profile alone. Comments in `runtime.py` and the DM reply pipeline said a speech path reads the AD-722a-4 correction slot; none does. `prosody.py` named the renumbered marker AD-738e-2. The TTS route imported `record_tts_synthesis` inside the function. The audio-to-avatars import scan read only absolute imports. The architect standards had no flag for directory-wide import-ban tests.
- **Change.** The browser voice applies the whole intent rule (rate, pitch, volume); server audio applies only the rule's volume, because the server voice already sets the speed of what it synthesized; the intent lookup takes own keys only, so a tag such as `constructor` applies nothing. When volume is among the dimensions the server voice cannot apply, the agent's delivery note adds that the HXI player sets it and the server does not observe it. The correction slot's comments now say that nothing speaks it. The Piper table names AD-738e-2-prosody. The route binds the recorder at module load (`select_backend` stays in the function, where a test double reaches it). The import scan reads relative imports against the module's package and fails on a call spelled `import_module` or `__import__` under `audio/`. `architect-standards.md` gains the flag "Import-ban test missed". Contract `prompts/bf-1083-intent-on-each-speech-path-and-prosody-residuals.md`.
- **The Captain hears.** On the browser voice, with divergence detection on, each reply sounds its intent (for example `concerned` 8% slower, `excited` 5% faster and higher, `apologetic` lower and 6% quieter). On Kokoro or Piper only `apologetic` replies change, 6% quieter. Replies without an intent, the zero-config default, sound as before.
- **Recorded, not done.** D: declined (the Architect's decision of 2026-12-15): a search for the field name finds no shipped profile, config field, route or tool that writes `custom_emotions` (only a crew-profile file an operator writes by hand, loaded through `from_dict`, reaches it), so in ordinary use a custom emotion's `rate_shift` has nothing to carry to the server voice; the first change that writes the field must carry the delta through the TTS wire and Kokoro's speed, probing first (the request body that `_prepareServerSpeech` builds in `voice.ts`, the emotion intake of the `tts` route in `routers/avatars.py`, and `kokoro_speed` in `kokoro_backend.py`). The volume has no effect on iOS Safari, where script cannot set it.
- Tests: `ui/src/audio/__tests__/voice.perEmotion.test.tsx` (9 tests, new), `ui/src/__tests__/voiceModulation.test.ts` (1 case of 4, new), `tests/test_bf1012_delivery_check.py` (1 case new, 1 constant updated), `tests/test_bf1012_tts_observed.py` (1 function, new), `tests/test_ad738g_s3a_synthesizer_lipsync.py` (1 function of 7 cases, new; `test_v3` rewritten onto a helper).
```

DECISIONS.md:
```markdown
### BF-1083 -- the reply's intent on each speech path: the browser applies the whole rule, server audio only its volume (2026-12-15, #1910 A, E)
- **The rule.** The browser voice applies the reply's intent rule in full: rate, pitch and volume. On server audio the HXI player applies only the rule's volume; the speed belongs to the server voice (Kokoro applies the rule's rate, Piper its AD-738e-1 length scale), and the player's `playbackRate` stays the profile's. A name that is not an own key of `intent_rules` applies nothing. With no intent, every value is as before; an intent whose volume is 1.00 leaves server audio exactly as before. The agent's delivery note says when the player applies a volume the server does not observe.
- **Why.** The intent tag set the server voice's speed (BF-1012) but never reached the browser voice, and the rule's volume never reached server audio. Applying the rate again on server audio would double it and, with `preservesPitch` off, move the pitch too. The note keeps the server's counts because the server cannot observe the player (AD-727 rule #8: renderer limits are reported, never scored).
- **Also recorded.** The AD-722a-4 correction slot has no speech reader: it is written by `apply_divergence_check`, read by its per-utterance budget check and cleared at the next reply, so a corrected modulation is not spoken (#1910 C). Under `src/probos/audio` a call spelled `import_module` or `__import__` fails the audio-to-avatars scan, since its target cannot be read from source; an aliased spelling is not recognised (#1910 J).
- **Rejected.** A second reader of the manifest in `voice.ts` (one table, one reader); the rule's rate on server audio (double application); a client report of the applied volume (AD-1371 S2, #1897); carrying a custom emotion's rate delta in this change (declined: a search for the field name finds no shipped writer of `custom_emotions`, and only an operator's hand-written profile reaches it, so the first change that adds a writer carries the delta through the TTS wire and Kokoro's speed, #1910 D).
```
Banned-substring check for both blocks (to run before committing): `rg -n -i "fix|close|resolve" <the two blocks>` returns nothing.

## 12. Verified Against Codebase (2026-12-15, base `da7c100e`)

```
git rev-parse HEAD                          -> da7c100e6d3ab11fdffa81e5d666373aa51f499f
gh search issues "BF-1083"                  -> no title carries BF-1083 (hits are bodies of #1910 and others)
gh issue list --state all --search "BF-1081 OR ... OR BF-1086"
                                            -> only #1880 "BF-1081: ..." carries a BF-108x title
git log --all --format=%s | grep -o BF-1(0[89]..|...)   -> BF-1081 only
git log --all --format=%B | grep -o BF-10[89][0-9] (minus BF-1080..1082) -> nothing
Glob prompts/bf-10[7-9]*.md                 -> bf-1070 .. bf-1080
git ls-tree origin/fix/issue-2143-wave5-...-20261215 prompts/ | grep bf-10[89]  -> bf-1080 only
git ls-tree origin/fix/issue-1967-...-20261215 prompts/ | grep bf-10[89]         -> bf-1080 only
Grep BF-10(8|9)x docs/development/roadmap.md -> none
scripts/ad_ceiling.py                       -> CEILING AD-1431 (GitHub issue titles)

ui/src/audio/voice.ts
  388-395  speakResponse(text, profile?, agent_id?, emotion?, speechClass, owner?)
  636      const { text, profile, agent_id, emotion } = entry;
  671, 675, 698  _speakBrowserFallback(text, profile, agent_id, utterance_id);
  723      _prepareServerSpeech(sentence, profile, emotion, agent_id)
  725-726  _playPreparedSpeech(prepared, sentence, profile, agent_id, utterance_id, index === last, index === 0,
  745      _synthesizeAndPlay(text, profile, agent_id, emotion, utterance_id)
  774-783  _synthesizeAndPlay(... emotion ...) -> _playPreparedSpeech(prepared, text, profile, agent_id, utterance_id, undefined, true)
  805-811  _body.emotion = emotion (only when a non-empty string)
  845-847  playMs = duration_ms / _playbackRate(profile?.rate)
  880-889  async function _playPreparedSpeech(prepared, text, profile, agent_id, utterance_id, last?, first = false, onUnsounded?)
  906, 1081, 1091, 1099  _speakBrowserFallback(text, profile, agent_id, utterance_id, last);
  915-918  effective = _resolveEffectiveProfile(profile, agent_id); audio.volume = ...effective.volume; audio.playbackRate = _playbackRate(effective.rate); preservesPitch = false
  1115-1141 _resolveEffectiveProfile: if (agent_id) applyEmotionalModulation({voice_name, pitch, rate, volume}, signals)  (two arguments, 1127-1135)
  1144-1150 function _speakBrowserFallback(text, profile?, agent_id?, utterance_id?, last?)
  1180-1183 effective = _resolveEffectiveProfile(profile, agent_id); utterance.rate/pitch/volume from it
  292-296  _playbackRate(rate) = clamp(rate ?? 0.95, 0.25, 4.0)
ui/src/audio/voiceModulation.ts
  89-93    applyEmotionalModulation(profile, signals, intent?: string)
  120-130  if (intent !== undefined && intent !== null) { const rule = INTENT_RULES[intent]; if (rule !== undefined) {...} }
ui/src/audio/modulation_manifest.json
  18-27    intent_rules; :22 apologetic volume 0.94; all other volumes 1.00
ui/src/components/profile/ProfileChatTab.tsx
  2062-2069 _emotion = data.emotion when a non-empty string; speakResponse(...)
src/probos/cognitive/dm/reply_pipeline.py
  660-667  step_1 comment "TTS has had its chance ... TTS read window"; _corrections.pop(agent_id)
  2752     self.ctx.emotion = resolve_emotion_to_v1(_raw, _custom) or _raw
  2770     "emotion": self.ctx.emotion
src/probos/avatars/divergence_detector.py
  94-97    _TAG_RE ... ([a-zA-Z_]+)
  100-127  _resolve_intent_name: v1 name, or a custom emotion's v1 parent, else None
  134      resolve_emotion_to_v1 = _resolve_intent_name
  552, 570 corrections = getattr(runtime, "divergence_corrections"); corrections.get(agent_id) is None (budget)
src/probos/avatars/telemetry.py
  284-293  intent_rule_factors(emotion): INTENT_RULES.get(emotion) (dict, v1 names only)
  505-509  custom delta: rate *= (1.0 + rate_shift)
src/probos/audio/tts/kokoro_backend.py
  84-94    kokoro_speed(base, emotion): base * intent_rule_factors(emotion).rate, clamped
  161-180  synthesize(text, emotion, voice_override, agent_type): speed = kokoro_speed(self._config.speed, emotion)
src/probos/audio/tts/delivery.py
  19-22    imports kokoro_backend, prosody, avatars.telemetry, config
  169-173  browser note "the server does not observe what the browser applies"
  189-201  missing dims; "The rule's {listed} {verb_phrase}."; "{name} has no pitch or volume control."
  231-234  record_tts_synthesis reads tts_observations and divergence_results
src/probos/audio/tts/__init__.py
  8-11     imports backends, kokoro_backend, null_backend, piper_backend
src/probos/audio/tts/prosody.py
  26-28    "# may add entries; tracked as forward marker AD-738e-2."
src/probos/routers/avatars.py
  17       from probos.audio.tts.piper_backend import resolve_voices_dir
  278-284  emotion: a v1 EmotionalIntent name; non-string/overlong -> None
  330      from probos.audio.tts import select_backend   (function level)
  338      backend.synthesize(text, emotion=emotion, voice_override=voice_name, **role_kwargs)
  340-347  from probos.audio.tts.delivery import record_tts_synthesis (function level, 342); record_tts_synthesis(...)
src/probos/runtime.py
  925-931  AD-722a-4 comment "TTS reads the slot AFTER the reply returns"; self.divergence_corrections = {}
src/probos/config.py
  2036     divergence_detection: bool = False
  2053     auto_correct_enabled: bool = False
src/probos/config_models/experience.py
  1050     backend: Literal["browser", "piper", "kokoro"] = "browser"
config/system.yaml
  1625     divergence_detection: true
  1731     tts backend: piper
DECISIONS.md
  11       ## Era V -- Civilization (Phases 31-36)
  10673    Forward markers. AD-738e-2-prosody (... renumbered from AD-738e-2 in Wave 159 ...)
  10747    AD-738e-2 numbering note ... renumbers to AD-738e-2-prosody
  10754    ### AD-738e-2 - Refs-trailer standing rule for orphan sub-ADs (Wave 159)
docs/development/architect-standards.md
  20       ### Common Review Flags
  43       - **Circular import risk**: ...
tests/test_ad738g_s3a_synthesizer_lipsync.py
  116-127  comment and _AUDIO_TO_AVATARS_ALLOWED (delivery.py and kokoro_backend.py -> avatars.telemetry.intent_rule_factors)
  130-143  test_v3: node.module only; node.level not read
tests/test_bf1012_delivery_check.py
  519-522  _APOLOGETIC_PLANNED; 525-578 test_note_strings; 697, 811 `_APOLOGETIC_PLANNED in ...`
tests/test_bf1012_tts_observed.py
  34       from probos.audio.tts.delivery import plan_speech_delivery, record_tts_synthesis
  40       from probos.routers import avatars as avatars_router_mod
  142      monkeypatch.setattr("probos.audio.tts.select_backend", ...)
  585      test_cross_seam_extended_through_the_route
ui/src/audio/__tests__/voice.perEmotion.test.tsx
  67-94    _makeFetchMock (status piper; TTS returns a 64-char attachment id)
  96-130   AD-738e-1 emotion-forwarding tests
ui/src/audio/__tests__/voice.test.ts
  51-68    fresh store, agent 'agent-007': utterance values equal the profile; defaults 0.9/0.95/0.8
ui/src/__tests__/voiceModulation.test.ts
  220-225  'unknown intent name is silently dropped'
.github/workflows/ci.yml 267-278 (ui: npm ci, npm run test, npm run build); ui/package.json 8, 10, 46
tests/fixtures/file_durations.json 680  "tests/test_ad722a4_auto_correction.py": 0.0
```

Existing tests per site: `voice.ts`: the 21 `ui/src/audio/__tests__/voice.*.test.ts(x)` files (siblings `voice.perEmotion.test.tsx`, `voice.test.ts`). `voiceModulation.ts`: `ui/src/__tests__/voiceModulation.test.ts`. `delivery.py`: `tests/test_bf1012_delivery_check.py`, `tests/test_bf1012_tts_observed.py`. Correction slot: `tests/test_ad722a4_auto_correction.py`, `tests/test_bf1012_delivery_check.py`, `tests/test_ad1156_plan_mode_side_effects.py`. `prosody.py`: `tests/test_ad738e_1_per_emotion_prosody.py`. Route: `tests/test_bf1012_tts_observed.py`, `tests/test_bf918_tts_latency.py`, `tests/test_bf930_voice_path_timing.py`, `tests/test_ad738g_s3a_synthesizer_lipsync.py`. Import scan: itself.

## Absence Verified (2026-12-15)

```
1. CLAIM: no speech path reads runtime.divergence_corrections
   RUN:   Grep "divergence_corrections" src/ ; Grep same ui/
   FOUND: runtime.py:931 (slot); divergence_detector.py:179 (comment), :552 (getattr), :559 (log text);
          reply_pipeline.py:665 (getattr, then pop at :667). ui/: 0.
   HOLDS: yes -- reads are the budget check (:552/:570) and the clear (:665-667)

2. CLAIM: no module under src/probos/audio uses a relative or a dynamic import
   RUN:   Grep "importlib|__import__|^from \.|^\s+from \." src/probos/audio
   FOUND: no matches
   HOLDS: yes

3. CLAIM: ui/src/audio/voice.ts is the only client that posts /api/avatars/tts
   RUN:   Grep "api/avatars/tts['\"`]" over *.ts,*.tsx,*.js,*.py ; Grep "avatars/tts" desktop/
   FOUND: product client: voice.ts; useLipSyncCapture.ts:126 is a docstring; the Python hits are the route,
          config and backend docstrings; the rest are tests and one e2e spec. desktop/: 0.
   HOLDS: yes

4. CLAIM: no test patches delivery.record_tts_synthesis
   RUN:   Grep "record_tts_synthesis" (*.py)
   FOUND: delivery.py:10, :220; runtime.py:943 (comment); routers/avatars.py:342-343;
          tests/test_bf1012_tts_observed.py:34, 273, 434, 544, 576 (import and direct calls)
   HOLDS: yes

5. CLAIM: no shipped profile, config or route writes custom_emotions (D's reach is opt-in)
   RUN:   Grep "custom_emotions" (*.yaml,*.yml,*.json, repo-wide); Grep "custom_emotions|rate_shift" config/;
          Grep "custom_emotions" src/probos/routers ; Grep -l "custom_emotions" src/probos
   FOUND: none; none; none; crew_profile.py, reply_pipeline.py, cognitive_agent.py, telemetry.py, divergence_detector.py
   HOLDS: yes

6. CLAIM: nothing delivery.py loads imports probos.routers (section 5, no cycle)
   RUN:   Grep "probos\.routers|probos\.api" in avatars/telemetry.py, avatars/dsl.py, bridge_alerts.py, audio/tts/*.py, types.py
   FOUND: no matches
   HOLDS: yes. Directory-wide scans of src/probos/routers (Grep '"routers"' in tests/): only single-file reads
          (routers/security.py, thread_fanout.py, chat.py, system.py); none of routers/avatars.py.

7. CLAIM: no test reads the comment text C or G changes
   RUN:   Grep "TTS reads|read window|had its chance" (*.py,*.md,*.ts); Grep "AD-738e-2" (*.py,*.md,*.ts)
   FOUND: src lines only (runtime.py:930, reply_pipeline.py:661, :664; prosody.py:28); the rest are
          prompts, archives, roadmap and tracker history. tests/: none.
   HOLDS: yes

8. CLAIM: only the apologetic rule asks for a volume change, and only _APOLOGETIC_PLANNED pins a note with volume missing
   RUN:   Read modulation_manifest.json 18-27; Grep "volume 0\.94|_APOLOGETIC_PLANNED" tests/
   FOUND: :22 only; test_bf1012_delivery_check.py:519-521, 530, 697, 811
   HOLDS: yes
```

## 13. Prior Art and Blind Spots

- **External prior art: skipped.** This is ProbOS plumbing between its own intent table, its two speech paths and its delivery note; the platform facts used are standard (`SpeechSynthesisUtterance` rate 0.1-10, pitch 0-2, volume 0-1, matching the manifest bounds; `HTMLMediaElement.volume` 0-1). `docs/research/reference-projects.md` was not consulted: this is a bug-fix contract, not design work.
- **Blind spots named and decided:**
  - Inherited keys (`constructor`, `__proto__`) becoming `NaN` factors once A passes the intent: guarded (section 1a), tested.
  - Double application of the rate on server audio: excluded by the rule, tested (E2).
  - The agent's delivery note understating what the player applies: one sentence added (section 1e).
  - A persisted transcript row replayed with its stored emotion (`ProfileChatTab.tsx:1570-1578`) now sounds its intent on the browser too: consistent with a live reply; accepted.
  - iOS Safari ignores script-set `volume`: recorded (section 10).
  - The fallback sites behind a speech hold or a refused `play()`: recorded survivors (section 1).
  - `select_backend`'s test double needs the function-level import: kept (section 5).
  - D's locus and reach: section 2.

## Revision 1 (2026-12-15, the orchestrator, after review rounds 1 and 2 and the mutation campaign)

- **Review round 1 was NOT READY on two findings; both are repaired.** (1) P2, ordinary reach in the CI tests, a regression: the new test file's `beforeEach(() => { vi.resetModules(); })` in the file's original describe ("AD-738e-1 speakResponse emotion forwarding") gave each of its cases a module registry that the global setup's queue reset (`ui/src/test/setup.ts:22-28`) does not reach, so a completed case kept its speech queue, listeners and a 45-second join timer through the later cases (a fake-timer probe in the next case counted 2 pending join timers where 0 is expected). Repaired: that describe gains an `afterEach` that calls `resetSpeechArbiterForTests()` on `await import('../speechQueueStore')`, the registry its case used, as the new describe already does; the `beforeEach` stays. (2) P3, injected-only, not a regression: the J scan recognises a call spelled `import_module` or `__import__`, not an aliased spelling, so "any dynamic import" overstated it. Repaired as text: the scan's comment and docstring, Section 6's code block and policy line, and the two tracker entries (Section 11) now say "a call spelled ...". The alias gap itself is recorded, not repaired: resolving the alias through the module's own import table is the repair if the scan is ever extended, and no module under `audio/` makes a dynamic import (Absence 2). Round 2 (a delta review of the teardown and the wording) was READY with no finding; it ran the two vitest files under shuffle seeds 29, 73 and 211 (threads, forks and two workers), and counted 0 pending timers after the repair against 2 with only the teardown removed.
- **The mutation table was run** (a Builder campaign in a scratch checkout of the candidate tree): all 19 mutants of Sections 1, 5 and 6 are killed by the tests named there; M-J2 is killed by all three relative-import cases, not only `relative-three-dots`. The built file has a case A6 (the plain refused `play()` at the third `_speakBrowserFallback` call site) that kills the `undefined` mutant at that site, so of the three recorded survivors two remain: the site behind a speech hold plus a refused first `play()`, and the site in the `catch`. On the base's source (the four source files restored, the new tests in place) 11 of the 17 new vitest cases fail (the other six are guards: A4 x3, E2 and E3 x2), 5 of the 251 cases of the two delivery files fail, and the 5 new import-scan cases fail with the scan's helper cut back to the base's reading.
- **Box D is declined, not left open (supersedes Section 2's decision).** The Architect's consult of 2026-12-15 18:34Z (`Design: holds`; after this contract was drafted) declined D: a search for the field name finds no writer of `custom_emotions` (37 hits in 5 source files, all reads, validation or the `to_dict`/`from_dict` round trip; none in `config/` or `ui/src/`), so no shipped profile, config field, route or tool reaches D's defect; only an operator's hand-written profile, loaded through `from_dict`, does (section 2). The trigger: the first change that writes `custom_emotions` must carry the delta through the TTS wire and Kokoro's speed, probing the vessel's `crew_profiles` first (the request body that `_prepareServerSpeech` builds in `voice.ts`, the emotion intake of the `tts` route in `routers/avatars.py`, and `kokoro_speed` in `kokoro_backend.py`). With B and F moved to #1899 and K to #1897 by the orchestrator, #1910 is completed after this change merges; the tracker entries (Section 11) record D's decline, and the completion is an issue action, not a repository fact.
- **This slice stacks after BF-1082** (the Kokoro hardening of #1869, the batch's other slice), which edits `tests/test_ad738g_s3a_synthesizer_lipsync.py` in a different region; BF-1081 is not in the batch. Tracker entries go above whatever entry is first when the stack is laid.
