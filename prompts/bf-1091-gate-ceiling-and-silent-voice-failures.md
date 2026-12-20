# BF-1091 -- BF-655's ceiling follows a server chunk's expected length, and three silent voice failures log once (#2034 F250, F251, F252)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19
**Revised by:** claude-architect (Claude Code, Opus 5.5), 2026-12-20, after a pre-build review
**Status:** ready to build after slice 2b-2 merges, in one wave with BF-1025 slice 2b-4 (`prompts/bf-1025-s2b4-group-call-barge-in.md`): one gate, one pull request. Every block is written against tree `692541d98f71651087af72e2defe92ffd613dbcb`. If main moves an anchor line, re-anchor mechanically; ask the Architect only if a design point moves.
**Dependencies:** 2b-2 merged. No code dependency on 2b-4: no SEARCH block here overlaps a 2b-4 block (§5).
**Estimated tests:** §4.
**Save as:** `prompts/bf-1091-gate-ceiling-and-silent-voice-failures.md`

## 0. Scope

**In scope (UI only):**
- F250: the tap skips a subscriber whose asked pause throws on read, and warns once per page;
- F251: BF-655's ceiling follows a server `'start'`'s `expected_ms`, floored at 45 s and capped at 5 min;
- F252: the detector's two silent catches each warn once per page.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist`;
- `voice.ts`, `ttsPlaybackSignal.ts`, `conversationController.ts`, `useMeetingVoice.ts`, `meetingVoice.ts`, `transformersStt.ts`, `whisperStt.ts`;
- every line that a 2b-4 block changes;
- BF-918 M7's gap, `openSpeechGate`, the press path, and the detector's thresholds and record.

2b-4's §0 forbids `voiceActivity.ts` and `bargeInDetector.ts` to its own milestones only. This prompt authorizes them for C1 and C2.

## 1. Problem (anchors in tree `692541d98`)

1. **F250.** `_speechEndHangoverMs` (`voiceActivity.ts:121-128`) reads `handler.speechEndHangoverMs` (`:124`) outside any try, at each silent frame of a pause after the first (`:256`).
   - A getter that throws rejects the frame before the speech-end fan-out (`:259-266`), and it does so at every later silent frame, because `tapSilenceStartAt` is not reset. While it throws, no subscriber hears the end of speech.
   - The worklet calls `void _processFrame(frame)` (`:739`), so each such frame raises an unhandled rejection.
   - Reach is injected only: the one production getter catches its own errors (`conversationController.ts:471-483`, `:512-514`).
2. **F251.** The view arms a fixed 45 s ceiling at each `'start'` (`ProfileChatTab.tsx:367`, `:764-776`).
   - A chunk that plays longer than 45 s frees BF-300's gate while it still plays. The "muted" ring (`:3538`), the press guard (`:3309`), `canListen` (`:2479`), `replyActive` (`:2481`) and the 1:1 call's report (`:1383`) all read the gate, so 2b-2's episode for that chunk logs `outcome=missed`.
   - The comment "The SpeechEvent carries no audio duration" (`:365`) is false. The server path's `'start'` carries `expected_ms` (`voice.ts:91`, `:1017`).
3. **F252.** `attachBargeInDetector` swallows a throw from `onBargeIn` (`bargeInDetector.ts:176`) and from the tap's unsubscribe (`:204`) with no trace.
   - After a failed unsubscribe, `state.unsub` is `null`, so the detector may stay in the tap and fire again.
   - A throw that escaped would be swallowed by the tap (`voiceActivity.ts:215-220`), so the report must be made in the detector.

## 2. Solution (the rule is stated here only; every other mention refers to this section)

1. **F250.**
   - `_speechEndHangoverMs` reads each subscriber's `speechEndHangoverMs` in a try.
   - On a throw, that subscriber asks nothing at that frame: the other asks, or 700 ms, decide, and every subscriber still hears `onSpeechEnd`.
   - The first such failure per page warns: `[voice] BF-1091: the asked pause of a voice-activity tap subscriber could not be read; the tap skips that ask and still ends speech.` with the thrown value as the second argument.
   - The latch is new, `_hangoverReadFailureReported`, and `_resetPcmSubscribers` clears it.
2. **F251.** The ceiling armed at a `'start'` is `ttsWatchdogCeilingMs(event.expected_ms)`:
   - **45 000 ms** when the value is missing or not a finite number (every browser-spoken chunk, and a server chunk of unknown length);
   - otherwise `min(300 000, max(45 000, round(expected_ms × 1.25) + 5 000))`. So zero, a negative value, and any value up to 32 000 ms give 45 s; 70 000 gives 92 500; the cap is 5 min.
   - **Why this margin:** `expected_ms` is the synthesizer's duration at the profile's rate (`voice.ts:852-854`). At play time only operational modulation changes the rate (`:923-929`, no intent), and its slowest factor is 0.92 (`voiceModulation.ts:104-105`), so real ≤ expected × 1.087. The `'start'` fires at `'play'`, which can come before the first sound (`:1012-1018`, `:981-991`). Hence ×1.25 + 5 s.
   - **Why the cap:** a corrupt duration must not keep the gate shut for long. The cap is a trade: above an expected 236 s it, not the margin, sets the ceiling, so a legitimate chunk that plays longer than 5 min still frees the gate before it ends; an 80 s recording at the slowest playback rate, 0.25 (`voice.ts:300-302`; profiles accept 0.1 to 10.0, `src/probos/crew_profile.py:137-138`), expects 320 s (`voice.ts:852-854`). §9 records the limit. After a missed `'end'`, a press stops speech at once (`:1792`) and frees the gate in its continuation, after an `'end'` or the 500 ms fallback (`:3309` → `stopSpeechThenPress` → `openSpeechGate`, `:1771`; `PRESS_STOP_SETTLE_MS`, `:379`, `:1780`).
   - The self-heal warning names the ceiling it used.
   - The constant's comment is corrected.
3. **F252.**
   - `catch (err) { _reportCallbackFailure('barge-in', err); }` at `:176`, and `catch (err) { _reportCallbackFailure('unsubscribe', err); }` at `:204`.
   - Each kind warns once per page, with its own fixed text:
     - barge-in: `[voice] BF-1091: a barge-in callback failed after the detector fired; the speech may not have stopped. The episode still records the fire.`
     - unsubscribe: `[voice] BF-1091: a barge-in detector could not leave the voice-activity tap; it may go on hearing frames and firing.`
   - The second argument is the thrown value.
   - The latch is one module-level `Set` of kinds, which `_resetBargeInDetectorForTests` clears.
   - The fire, the episode and the disarm's reset run as before.
4. **Privacy.** Every new text is fixed and holds no audio, no transcript and no agent id (AD-733c-7).

**Rejected:**
- F250: sharing `_pauseObserverFailureReported` (one kind of failure would hide the other); caching the ask at subscribe (that breaks S2b-1's per-frame read, V3).
- F251: a fixed 5 min ceiling (it strands short chunks after a missed `'end'`); `audio.duration` at load time (a `voice.ts` change); a length estimate for the browser voice (no measured rate); reusing `ttsPlaybackSignal.ts`'s `expectedSeconds` (private, in seconds, a 600 s lease cap).
- F252: propagating the throws (the tap swallows them); retrying the unsubscribe.

## 3. The change

### 3.1 `ui/src/audio/voiceActivity.ts`

**VA-E1** (`:119-128`)

SEARCH:
```ts
// BF-1025 S1 (#1959): conversation mode asks a longer hangover than press-to-talk; bounded.
const SPEECH_END_HANGOVER_MAX_MS = 5000;
function _speechEndHangoverMs(): number {
  let hangover = SILENCE_HANGOVER_MS;
  for (const handler of _pcmSubscribers) {
    const asked = handler.speechEndHangoverMs;
    if (typeof asked === 'number' && Number.isFinite(asked) && asked > hangover) hangover = asked;
  }
  return Math.min(hangover, SPEECH_END_HANGOVER_MAX_MS);
}
```
REPLACE:
```ts
// BF-1025 S1 (#1959): conversation mode asks a longer hangover than press-to-talk; bounded.
const SPEECH_END_HANGOVER_MAX_MS = 5000;
/** BF-1091 (#2034 F250): set once reading a subscriber's ``speechEndHangoverMs`` has thrown, so the failure is reported
 *  once per page and not at each silent frame. */
let _hangoverReadFailureReported = false;
function _speechEndHangoverMs(): number {
  let hangover = SILENCE_HANGOVER_MS;
  for (const handler of _pcmSubscribers) {
    let asked: number | undefined;
    try {
      asked = handler.speechEndHangoverMs;
    } catch (err) {
      // Log-and-degrade, once per page: a getter that throws must not cost every subscriber the end of speech. The
      // subscriber asks nothing at this frame, so the others' asks, or 700 ms, decide.
      if (!_hangoverReadFailureReported) {
        _hangoverReadFailureReported = true;
        console.warn('[voice] BF-1091: the asked pause of a voice-activity tap subscriber could not be read; the tap skips that ask and still ends speech.', err);
      }
      continue; // BF-1091 (#2034 F250): this subscriber asks nothing at this frame
    }
    if (typeof asked === 'number' && Number.isFinite(asked) && asked > hangover) hangover = asked;
  }
  return Math.min(hangover, SPEECH_END_HANGOVER_MAX_MS);
}
```

**VA-E2** (`:911-915`)

SEARCH:
```ts
export function _resetPcmSubscribers(): void {
  _pcmSubscribers.clear();
  if (_state) _state.tapSpeaking = false;
  _pauseObserverFailureReported = false; // BF-1025 S2b-1: the once-per-page report, for test order
}
```
REPLACE:
```ts
export function _resetPcmSubscribers(): void {
  _pcmSubscribers.clear();
  if (_state) _state.tapSpeaking = false;
  _pauseObserverFailureReported = false; // BF-1025 S2b-1: the once-per-page report, for test order
  _hangoverReadFailureReported = false; // BF-1091 (#2034 F250): the once-per-page report, for test order
}
```

### 3.2 `ui/src/audio/bargeInDetector.ts`

**BD-E1** (`:96-99`)

SEARCH:
```ts
/** BF-1025 S2b-2 (#1959): clears the once-per-page report, for test order. */
export function _resetBargeInDetectorForTests(): void {
  _episodeObserverFailureReported = false;
}
```
REPLACE:
```ts
/** BF-1091 (#2034 F252): the detector's two other callback failures, each reported once per page like ``onEpisode``'s
 *  (log-and-degrade). The texts are fixed and hold no audio, no transcript and no agent id; the second argument is the
 *  thrown value, passed as it is. */
type DetectorCallbackFailure = 'barge-in' | 'unsubscribe';
const _CALLBACK_FAILURE_WARNINGS: Readonly<Record<DetectorCallbackFailure, string>> = {
  'barge-in': '[voice] BF-1091: a barge-in callback failed after the detector fired; the speech may not have stopped. The episode still records the fire.',
  unsubscribe: '[voice] BF-1091: a barge-in detector could not leave the voice-activity tap; it may go on hearing frames and firing.',
};
const _callbackFailuresReported = new Set<DetectorCallbackFailure>();
function _reportCallbackFailure(which: DetectorCallbackFailure, err: unknown): void {
  if (_callbackFailuresReported.has(which)) return;
  _callbackFailuresReported.add(which);
  console.warn(_CALLBACK_FAILURE_WARNINGS[which], err);
}

/** BF-1025 S2b-2 (#1959): clears the once-per-page reports, for test order (BF-1091: the two callback reports too). */
export function _resetBargeInDetectorForTests(): void {
  _episodeObserverFailureReported = false;
  _callbackFailuresReported.clear(); // BF-1091 (#2034 F252)
}
```

**BD-E2** (`:106-112`)

SEARCH:
```ts
 * Each detector's phase, onset, release, cooldown and episode state is
 * local to it: two simultaneously-armed detectors share none of it. They
 * do share the module's once-per-page warning flag
 * (``_episodeObserverFailureReported``): once one detector's
 * ``onEpisode`` has thrown, a later detector's failure is not warned
 * (``_resetBargeInDetectorForTests`` clears the flag, for test order).
 */
```
REPLACE:
```ts
 * Each detector's phase, onset, release, cooldown and episode state is
 * local to it: two simultaneously-armed detectors share none of it. They
 * do share the module's once-per-page warnings: the ``onEpisode`` flag
 * (``_episodeObserverFailureReported``) and BF-1091's two callback reports
 * (``_callbackFailuresReported``). Once one detector's callback of a kind
 * has thrown, a later detector's failure of that kind is not warned
 * (``_resetBargeInDetectorForTests`` clears all three, for test order).
 */
```

**BD-E3** (`:175-177`)

SEARCH:
```ts
            episode.fired = true;
            try { opts.onBargeIn(); } catch { /* Tier-2 */ }
          }
```
REPLACE:
```ts
            episode.fired = true;
            try { opts.onBargeIn(); } catch (err) { _reportCallbackFailure('barge-in', err); } // BF-1091 (#2034 F252)
          }
```

**BD-E4** (`:203-205`)

SEARCH:
```ts
    if (state.unsub) {
      try { state.unsub(); } catch { /* Tier-2 */ }
      state.unsub = null;
```
REPLACE:
```ts
    if (state.unsub) {
      try { state.unsub(); } catch (err) { _reportCallbackFailure('unsubscribe', err); } // BF-1091 (#2034 F252)
      state.unsub = null;
```

### 3.3 `ui/src/components/profile/ProfileChatTab.tsx`

**CH-W1** (`:362-367`)

SEARCH:
```ts
// BF-655: bounded ceiling for the PTT TTS-gate self-heal watchdog. This is a
// safety net, not a precise timer: it must be longer than any single legitimate
// utterance (so it never cuts a real one) but bounded (so a stranded gate
// self-heals). The SpeechEvent carries no audio duration, so a fixed ceiling
// re-armed on every fresh 'start' is the minimal robust choice.
const PTT_TTS_WATCHDOG_MS = 45000;
```
REPLACE:
```ts
// BF-655: bounded ceiling for the PTT TTS-gate self-heal watchdog. This is a
// safety net, not a precise timer: it is meant to outlast a legitimate utterance (so
// it does not cut a real one) but stay bounded (so a stranded gate
// self-heals). It is re-armed on every fresh 'start'. A 'start' without a duration
// (every browser-spoken chunk, and a server chunk of unknown length) gets this one.
const PTT_TTS_WATCHDOG_MS = 45000;

// BF-1091 (#2034 F251): a server-path 'start' carries `expected_ms` (AD-1378 S2-H, voice.ts), the synthesizer's
// duration at the profile's rate. Emotional modulation at play time can slow the rate to 0.92 of that (the blocked
// rule, modulation_manifest.json), and the first sound can lag the 'start', so such a chunk's ceiling is its expected
// time plus a quarter plus 5 s. It is never shorter than BF-655's 45 s, and never longer than 5 min, so a bad value
// cannot keep the gate closed for long. Above an expected 236 s the cap, not the margin, sets the ceiling, so a
// legitimate chunk that plays longer than 5 min (an 80 s recording at the slowest playback rate, 0.25, expects 320 s)
// frees the gate before it ends. A value that is missing or not a finite number keeps 45 s; zero or a negative one
// gets 45 s through the floor.
const PTT_TTS_WATCHDOG_MAX_MS = 300000;
function ttsWatchdogCeilingMs(expectedMs: number | undefined): number {
  if (typeof expectedMs !== 'number' || !Number.isFinite(expectedMs)) return PTT_TTS_WATCHDOG_MS;
  return Math.min(PTT_TTS_WATCHDOG_MAX_MS, Math.max(PTT_TTS_WATCHDOG_MS, Math.round(expectedMs * 1.25) + 5000));
}
```

**CH-W2** (`:764-776`; the dash in the warning is the file's own em dash, copied byte for byte)

SEARCH:
```ts
        // BF-655: (re)arm the bounded self-heal watchdog. Clear any prior timer
        // first so a fresh utterance resets the ceiling.
        if (ttsWatchdogRef.current !== null) clearTimeout(ttsWatchdogRef.current);
        ttsWatchdogRef.current = setTimeout(() => {
          ttsWatchdogRef.current = null;
          ttsActiveRef.current = false;
          setTtsActive(false);
          console.warn(
            '[ProfileChatTab] BF-655: PTT TTS gate self-healed after ' +
            `${PTT_TTS_WATCHDOG_MS}ms with no terminal 'end' — clearing the mic ` +
            'lockout so the Captain is not stranded (a producer end was missed).',
          );
        }, PTT_TTS_WATCHDOG_MS);
```
REPLACE:
```ts
        // BF-655: (re)arm the bounded self-heal watchdog. Clear any prior timer
        // first so a fresh utterance resets the ceiling. BF-1091 (#2034 F251): the
        // ceiling follows the chunk's expected length when the 'start' carries one.
        const ceilingMs = ttsWatchdogCeilingMs(event.expected_ms);
        if (ttsWatchdogRef.current !== null) clearTimeout(ttsWatchdogRef.current);
        ttsWatchdogRef.current = setTimeout(() => {
          ttsWatchdogRef.current = null;
          ttsActiveRef.current = false;
          setTtsActive(false);
          console.warn(
            '[ProfileChatTab] BF-655: PTT TTS gate self-healed after ' +
            `${ceilingMs}ms with no terminal 'end' — clearing the mic ` +
            'lockout so the Captain is not stranded (a producer end was missed).',
          );
        }, ceilingMs);
```

## 4. Tests (counts stated here and in §6 only)

| File | Cases | Red on the base, and why | Green on the base (guards) |
|---|---|---|---|
| T4 `ui/src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts` | V5, V6 | V5, V6: the frame's promise rejects at the read (`:124`), so `pump` throws | none |
| T5 `ui/src/__tests__/BargeInDetector.test.ts` | D5, D6 | D5, D6: neither catch warns | none |
| T6 `ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx` | W1–W4 | W1, W4: the gate is freed at 45 s | W2 (a start without the field), W3 (values that keep 45 s) |
| T7 `ui/src/audio/__tests__/voice.balancedEnd.test.tsx` | the `?raw` case "arms the watchdog on start…", updated | red: the source has no `ttsWatchdogCeilingMs(event.expected_ms)` | the mirror cases (comment only) |

- Totals: 8 new cases and 1 updated case, 9 runs. 7 are red on the base (V5, V6, D5, D6, W1, W4, the updated T7 case); 2 are green (W2, W3).
- The table holds whether C1 starts from the base or from the base with 2b-4's M2 applied: no 2b-4 block touches these files or lines (§5).
- Existing guards: H1–H5, V1–V4, D1–D4, the AD-760 cases, S8 (it now prints one warning and asserts none), C20, C21, R-UI1–R-UI5, and the BF-655 mirror.

**T4-E1** (`voiceActivity.hangover.bf1025.test.ts:273-276`)

SEARCH:
```ts
    expect(thrown).toBe(3);
    expect(warn.mock.calls.filter(([message]) => message === OBSERVER_FAILED)).toHaveLength(1);
  });
});
```
REPLACE:
```ts
    expect(thrown).toBe(3);
    expect(warn.mock.calls.filter(([message]) => message === OBSERVER_FAILED)).toHaveLength(1);
  });
});

describe('BF-1091 (#2034 F250): a subscriber whose asked pause cannot be read is skipped', () => {
  const READ_FAILED = '[voice] BF-1091: the asked pause of a voice-activity tap subscriber could not be read; the tap skips that ask and still ends speech.';

  // V5: a subscriber whose speechEndHangoverMs getter throws at every read, and one that asks nothing; two utterances.
  it('V5 a getter that throws costs no subscriber the end of speech at 700 ms, and is warned once', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let reads = 0;
    const thrower = subscribeRecorder();
    Object.defineProperty(thrower, 'speechEndHangoverMs', { get: () => { reads += 1; throw new Error('the pause store failed'); } });
    const plain = subscribeRecorder();
    await pump(SPEECH, 300);
    await pump(SILENCE, 720); // frames at 0..690 ms of silence: one short of 700
    expect(reads).toBeGreaterThan(0); // the premise: the tap read the getter during this pause
    for (const subscriber of [thrower, plain]) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.starts).toBe(1);
      expect(subscriber.ends).toBe(0);
    }
    await pump(SILENCE, 30); // the frame at 720 ms
    for (const subscriber of [thrower, plain]) expect(subscriber.ends).toBe(1);

    await pump(SPEECH, 300);
    await pump(SILENCE, 750);
    for (const subscriber of [thrower, plain]) {
      expect(subscriber.starts).toBe(2);
      expect(subscriber.ends).toBe(2);
    }
    expect(warn.mock.calls.filter(([message]) => message === READ_FAILED)).toHaveLength(1);
  });

  // V6: the same throwing subscriber, subscribed first, and one that asks 1500 ms.
  it('V6 skipping a getter that throws keeps the other subscribers\' asks', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const thrower = subscribeRecorder();
    Object.defineProperty(thrower, 'speechEndHangoverMs', { get: () => { throw new Error('the pause store failed'); } });
    const asker = subscribeRecorder(1500);
    await pump(SPEECH, 300);
    await pump(SILENCE, 1500); // frames at 0..1470 ms of silence: one short of the ask
    for (const subscriber of [thrower, asker]) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.ends).toBe(0);
    }
    await pump(SILENCE, 30); // the frame at 1500 ms
    for (const subscriber of [thrower, asker]) expect(subscriber.ends).toBe(1);
    expect(warn.mock.calls.filter(([message]) => message === READ_FAILED)).toHaveLength(1);
  });
});
```

**T5-E1** (`BargeInDetector.test.ts:324-328`)

SEARCH:
```ts
      peakDbfs: -120,
      onsetsCancelled: 0,
    }]]);
  });
});
```
REPLACE:
```ts
      peakDbfs: -120,
      onsetsCancelled: 0,
    }]]);
  });
});

describe('BF-1091 (#2034 F252) bargeInDetector -- the two other callback failures are reported once per page', () => {
  const OPTS = {
    onsetConfidence: 0.80, offsetConfidence: 0.40,
    debounceFrames: 2, releaseFrames: 3,
    amplitudeFloorDb: -45, cooldownMs: 500,
  };
  const BARGE_IN_FAILED = '[voice] BF-1091: a barge-in callback failed after the detector fired; the speech may not have stopped. The episode still records the fire.';
  const UNSUBSCRIBE_FAILED = '[voice] BF-1091: a barge-in detector could not leave the voice-activity tap; it may go on hearing frames and firing.';

  afterEach(() => {
    vi.restoreAllMocks();
  });

  /** Two frames at about -20 dBFS and score 0.95: the current detector fires (debounceFrames 2). */
  function fire(): void {
    for (let i = 0; i < 2; i++) captured.handler!.onFrame(loudFrame(0.1), 16000, 0.95);
  }

  // D5: three detectors whose onBargeIn throws; the once-per-page reports are cleared before the third.
  it('D5 an onBargeIn that throws is warned once per page, and the fire and its episode still happen', () => {
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const onBargeIn = vi.fn((): void => { throw new Error('stop failed'); });
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    expect(() => fire()).not.toThrow();
    expect(onBargeIn.mock.results.map((result) => result.type)).toEqual(['throw']);
    expect(warn.mock.calls).toEqual([[BARGE_IN_FAILED, expect.any(Error)]]);
    disarm();
    expect(onEpisode.mock.calls).toEqual([[expect.objectContaining({ fired: true })]]);

    attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    fire();
    expect(onBargeIn).toHaveBeenCalledTimes(2);
    expect(warn).toHaveBeenCalledTimes(1);

    _resetBargeInDetectorForTests();
    attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    fire();
    expect(onBargeIn).toHaveBeenCalledTimes(3);
    expect(warn).toHaveBeenCalledTimes(2);
  });

  // D6: an onBargeIn that throws, then an unsubscribe that throws; then a second detector whose unsubscribe throws.
  it('D6 an unsubscribe that throws is warned once per page under its own text, and the disarm still reports the episode', () => {
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn((): void => { throw new Error('stop failed'); }), onEpisode });
    fire();
    expect(warn.mock.calls).toEqual([[BARGE_IN_FAILED, expect.any(Error)]]); // the premise: the barge-in report is spent
    captured.unsub.mockImplementation(() => { throw new Error('unsubscribe failed'); });
    expect(() => disarm()).not.toThrow();
    expect(captured.unsub).toHaveBeenCalledTimes(1);
    expect(onEpisode).toHaveBeenCalledTimes(1);
    expect(warn.mock.calls).toEqual([
      [BARGE_IN_FAILED, expect.any(Error)],
      [UNSUBSCRIBE_FAILED, expect.any(Error)],
    ]);

    const second = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    captured.unsub.mockImplementation(() => { throw new Error('unsubscribe failed'); });
    expect(() => second()).not.toThrow();
    expect(onEpisode).toHaveBeenCalledTimes(2);
    expect(warn).toHaveBeenCalledTimes(2);
  });
});
```

**T6-E1** (`ProfileChatTab.audioControl.test.tsx:1073-1078`)

SEARCH:
```ts
  type SpeechListener = (event: {
    type: string;
    agent_id?: string;
    utterance_id?: number;
    final?: boolean;
  }) => void;
```
REPLACE:
```ts
  type SpeechListener = (event: {
    type: string;
    agent_id?: string;
    utterance_id?: number;
    final?: boolean;
    expected_ms?: number;
  }) => void;
```

**T6-E2** (`ProfileChatTab.audioControl.test.tsx:1261-1264`; the new block sits inside `describe('BF-1025 S1 the call open mic through the agent turn')`, so it shares `emitSpeech`)

SEARCH:
```ts
    await submit('three');
    await waitFor(() => expect(typedChatPosts()).toBe(2));
  });
});
```
REPLACE:
```ts
    await submit('three');
    await waitFor(() => expect(typedChatPosts()).toBe(2));
  });

  describe('BF-1091 (#2034 F251): BF-655\'s ceiling follows the chunk\'s expected length', () => {
    /** A 1:1 call in conversation mode, then fake timers: its call arm's ``canListen`` reads BF-300's gate. */
    async function callGate(): Promise<() => boolean> {
      const thread = mkThread('dm', ['captain', AGENT_ID], true);
      seed(thread, { tts: false, callAudio: true, conversation: true });
      await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
      await waitFor(() => expect(currentArmRecord?.opts.submitTranscript).toBeTypeOf('function'));
      expect(requireCurrentArm().opts.canListen).toBeTypeOf('function'); // the premise: the call arm reads the gate
      expect(speechListeners.size).toBeGreaterThan(0);
      const canListen = (): boolean => requireCurrentArm().opts.canListen!();
      expect(canListen()).toBe(true);
      vi.useFakeTimers();
      return canListen;
    }
    function advance(ms: number): void {
      act(() => { vi.advanceTimersByTime(ms); });
    }
    function start(expectedMs?: number): void {
      emitSpeech({
        type: 'start', agent_id: AGENT_ID, utterance_id: SPOKEN_UTTERANCE_ID,
        ...(expectedMs === undefined ? {} : { expected_ms: expectedMs }),
      });
    }

    // W1: a server chunk expected to play 70 s; no 'end' comes.
    it('W1 a start that carries expected_ms 70000 holds the gate past 45 s and frees it at 92.5 s', async () => {
      const canListen = await callGate();
      const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      try {
        start(70_000);
        expect(canListen()).toBe(false);
        advance(45_000);
        expect(canListen()).toBe(false); // before BF-1091: true (BF-655's fixed 45 s)
        advance(47_499); // 92 499 ms after the start
        expect(canListen()).toBe(false);
        advance(1); // 92 500 ms: 70 000 x 1.25 + 5 000
        expect(canListen()).toBe(true);
        expect(warn.mock.calls.filter(([message]) => String(message).includes('self-healed after 92500ms'))).toHaveLength(1);
      } finally {
        warn.mockRestore();
      }
    });

    // W2: a start without expected_ms (a browser voice, or a server chunk of unknown length); no 'end' comes.
    it('W2 a start without expected_ms keeps BF-655\'s 45 s', async () => {
      const canListen = await callGate();
      const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      try {
        start();
        advance(44_999);
        expect(canListen()).toBe(false);
        advance(1);
        expect(canListen()).toBe(true);
        expect(warn.mock.calls.filter(([message]) => String(message).includes('self-healed after 45000ms'))).toHaveLength(1);
      } finally {
        warn.mockRestore();
      }
    });

    // W3: one start after another, each freed by its ceiling: zero, negative, NaN, infinite, and a short 20 s chunk.
    it('W3 zero, negative, NaN, infinite and short expected_ms values keep 45 s', async () => {
      const canListen = await callGate();
      const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      try {
        for (const expected of [0, -5_000, Number.NaN, Number.POSITIVE_INFINITY, 20_000]) {
          start(expected);
          expect(canListen(), `shut at its start: ${expected}`).toBe(false);
          advance(44_999);
          expect(canListen(), `shut at 44 999 ms: ${expected}`).toBe(false);
          advance(1);
          expect(canListen(), `freed at 45 000 ms: ${expected}`).toBe(true);
        }
      } finally {
        warn.mockRestore();
      }
    });

    // W4: an absurd expected_ms (1e9 ms); no 'end' comes.
    it('W4 an absurd expected_ms is capped: the gate is freed at 5 min', async () => {
      const canListen = await callGate();
      const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      try {
        start(1e9);
        advance(299_999);
        expect(canListen()).toBe(false); // before BF-1091: true from 45 s
        advance(1);
        expect(canListen()).toBe(true);
      } finally {
        warn.mockRestore();
      }
    });
  });
});
```

**T7-E1** (`voice.balancedEnd.test.tsx:304-307`, the mirror's comment only)

SEARCH:
```ts
/** Faithful mirror of the ProfileChatTab BF-300 gate + BF-655 watchdog.
 *  ``selfHeals`` counts watchdog firings so tests can prove the timer was
 *  cleared on re-arm / 'end' / cleanup. If production changes, update this
 *  mirror — the source-level suite below fails loud if the wiring disappears. */
```
REPLACE:
```ts
/** Faithful mirror of the ProfileChatTab BF-300 gate + BF-655 watchdog.
 *  ``selfHeals`` counts watchdog firings so tests can prove the timer was
 *  cleared on re-arm / 'end' / cleanup. If production changes, update this
 *  mirror — the source-level suite below fails loud if the wiring disappears.
 *  BF-1091 (#2034 F251): it mirrors a 'start' without ``expected_ms`` (45 s); a
 *  'start' that carries one is tested on the real view
 *  (ProfileChatTab.audioControl.test.tsx, W1 to W4). */
```

**T7-E2** (`voice.balancedEnd.test.tsx:396-399`; the `?raw` assertion is updated, not deleted, and the reason is recorded inline)

SEARCH:
```ts
  it('arms the watchdog on start and clears it on end and on cleanup', () => {
    expect(profileChatSource).toMatch(/ttsWatchdogRef/);
    // Armed via setTimeout(..., PTT_TTS_WATCHDOG_MS).
    expect(profileChatSource).toMatch(/setTimeout\([\s\S]*?PTT_TTS_WATCHDOG_MS\)/);
```
REPLACE:
```ts
  it('arms the watchdog on start and clears it on end and on cleanup', () => {
    expect(profileChatSource).toMatch(/ttsWatchdogRef/);
    // BF-1091 (#2034 F251): armed at the chunk's ceiling, setTimeout(..., ceilingMs), where ceilingMs is
    // ttsWatchdogCeilingMs(event.expected_ms), 45 s without the field. This assertion used to pin
    // setTimeout(..., PTT_TTS_WATCHDOG_MS), the fixed ceiling F251 replaced; the ceiling's values are tested on the
    // real view (ProfileChatTab.audioControl.test.tsx, W1 to W4).
    expect(profileChatSource).toMatch(
      /const ceilingMs = ttsWatchdogCeilingMs\(event\.expected_ms\);[\s\S]*?ttsWatchdogRef\.current = setTimeout\([\s\S]*?\}, ceilingMs\);/,
    );
```

## 5. Enumeration (for the reviewer)

- **No overlap with 2b-4.**
  - 2b-4's `ProfileChatTab.tsx` blocks anchor at `:1362-1366`, `:1380-1388`, `:1754-1759` and `:1791-1793`. This prompt's blocks anchor at `:362-367` and `:764-776`.
  - 2b-4 edits neither `voiceActivity.ts` nor `bargeInDetector.ts`.
  - 2b-4's test files are T1–T3; this prompt's are T4–T7.
  - Order: either is fine. C1 and C2 run after 2b-4's M2 so that one campaign covers both (§7).
- **Production tap subscribers:** `bargeInDetector.ts:201`, `whisperStt.ts:164`, `transformersStt.ts:862`, `conversationController.ts:521` and `ProfileChatTab.tsx:503`. Only the controller's defines `speechEndHangoverMs`, as a getter with its own catch (`:512`).
- **Producers of `onBargeIn`:** `conversationController.ts:319` (call) and `:344` (chat).
- **Readers and writers of BF-300's gate:** §15.
- **`?raw` scanners:** Absence rows 5 and 6.

## 6. Mutation table (one joint campaign with 2b-4's §6, guarded runner, one worker)

**Rules:** as 2b-4's §6. Each `old` is one line, and `grep -c -F` prints 1 for it in its file. The baseline passes first. Restore the file after every row. Each row runs only the file of its named case.

**Files:** `va` = `voiceActivity.ts` (V cases in T4), `bd` = `bargeInDetector.ts` (D cases in T5), `chat` = `ProfileChatTab.tsx` (W cases in T6).

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| A1 | va | `      continue; // BF-1091 (#2034 F250): this subscriber asks nothing at this frame` | `      throw err;` | V5 |
| A2 | va | A1's `old` | `      return SILENCE_HANGOVER_MS;` | V6 |
| A3 | va | `        _hangoverReadFailureReported = true;` | (empty) | V5 |
| A4 | va | `  _hangoverReadFailureReported = false; // BF-1091 (#2034 F250): the once-per-page report, for test order` | (empty) | V6 (V5 runs first in file order and spends the report) |
| B1 | bd | `            try { opts.onBargeIn(); } catch (err) { _reportCallbackFailure('barge-in', err); } // BF-1091 (#2034 F252)` | `            try { opts.onBargeIn(); } catch { /* Tier-2 */ }` | D5 |
| B2 | bd | `      try { state.unsub(); } catch (err) { _reportCallbackFailure('unsubscribe', err); } // BF-1091 (#2034 F252)` | `      try { state.unsub(); } catch { /* Tier-2 */ }` | D6 |
| B3 | bd | B2's `old` | `      try { state.unsub(); } catch (err) { _reportCallbackFailure('barge-in', err); }` | D6 |
| B4 | bd | `  if (_callbackFailuresReported.has(which)) return;` | (empty) | D5 |
| B5 | bd | `  _callbackFailuresReported.clear(); // BF-1091 (#2034 F252)` | (empty) | D5 |
| R1 | chat | `        const ceilingMs = ttsWatchdogCeilingMs(event.expected_ms);` | `        const ceilingMs = PTT_TTS_WATCHDOG_MS;` | W1 |
| R2 | chat | `  if (typeof expectedMs !== 'number' \|\| !Number.isFinite(expectedMs)) return PTT_TTS_WATCHDOG_MS;` | `  if (typeof expectedMs !== 'number') return PTT_TTS_WATCHDOG_MS;` | W3 |
| R3 | chat | `  return Math.min(PTT_TTS_WATCHDOG_MAX_MS, Math.max(PTT_TTS_WATCHDOG_MS, Math.round(expectedMs * 1.25) + 5000));` | `  return Math.max(PTT_TTS_WATCHDOG_MS, Math.round(expectedMs * 1.25) + 5000);` | W4 |
| R4 | chat | R3's `old` | `  return Math.min(PTT_TTS_WATCHDOG_MAX_MS, Math.round(expectedMs * 1.25) + 5000);` | W3 |
| R5 | chat | R3's `old` | `  return Math.min(PTT_TTS_WATCHDOG_MAX_MS, Math.max(PTT_TTS_WATCHDOG_MS, Math.round(expectedMs * 1) + 5000));` | W1 |
| R6 | chat | R3's `old` | `  return Math.min(PTT_TTS_WATCHDOG_MAX_MS, Math.max(PTT_TTS_WATCHDOG_MS, Math.round(expectedMs * 1.25) + 0));` | W1 |
| R7 | chat | ``            `${ceilingMs}ms with no terminal 'end' — clearing the mic ` +`` | ``            `${PTT_TTS_WATCHDOG_MS}ms with no terminal 'end' — clearing the mic ` +`` | W1 |

- Totals: 16 rows (4 va, 5 bd, 7 chat).
- The `\|` in the table is markdown escaping; the `old` text has a bare `|`.
- R1 also fails the updated T7 case. R2's NaN arms a 0 ms timer and its Infinity hits the cap; both are W3's values.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB)

**Run C (audio), 8 files:** `src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts`, `src/audio/__tests__/voiceActivity.test.ts`, `src/__tests__/voiceActivity.test.ts`, `src/audio/__tests__/voiceActivity.fanout.test.tsx`, `src/audio/__tests__/voiceActivity.loopStop.bf1032.test.tsx`, `src/__tests__/BargeInDetector.test.ts`, `src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts`, `src/audio/__tests__/conversationController.hangover.bf1025.test.ts`.

**Run D (view), 5 files:** `src/audio/__tests__/voice.balancedEnd.test.tsx`, `src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx`, `src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx`, `src/__tests__/ProfileChatTab.bf300.test.tsx`, `src/__tests__/CompactApp.hearing.test.tsx`.

Neither run includes `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`. No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| C1 | Builder, after 2b-4's M2 | T4-E1, T5-E1, T6-E1, T6-E2, T7-E1, T7-E2 | Run T4, T5, T6 and T7. §4's red/green table must hold; any departure is a hard stop. | each case's result |
| C2 | Builder | VA-E1, VA-E2, BD-E1 to E4, CH-W1, CH-W2 | Run C, then Run D: all green | each run's counts; sha256 of the 3 production files |
| Campaign | orchestrator | none | 2b-4's §6 and this §6, on the tree after C2 | one campaign of record: base tree, sha256 of all five production files (2b-4's three and this slice's `voiceActivity.ts` and `bargeInDetector.ts`, with `ProfileChatTab.tsx` shared) |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; 2b-4's §11, then this §11 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- If a W case's premise (`canListen()` true before the start) fails, or a timer other than the watchdog flips the gate during an `advance`, stop and report it. Do not add waits.
- No `git stash`; stage by path.
- If 2b-4's campaign has already run before C2, rerun its `chat` rows (C2 changes `ProfileChatTab.tsx`'s sha256). Otherwise run one joint campaign. If a file's sha256 changes after the campaign, rerun only that file's rows.

## 8. What does not change

- The gate's other paths: `'end'`, BF-918 M7's 5 s gap (`:777-793`), unmount (`:804-819`), `openSpeechGate` (`:1746-1753`), the press (`:3309`).
- Every start whose expected time is 32 s or less, and every browser start: 45 s exactly.
- 2b-4's group report (it ignores `ttsActive` in a group call) and the meeting voice's own length-scaled timeout (`meetingVoice.ts:78`, `:152`).
- The tap's other catches (`voiceActivity.ts:215-220`, `:236-240`, `:261-265`); `_tellPause` and its latch; the asked-hangover floor and cap (H1–H5).
- The detector's onset, release, cooldown and episode record (D1–D4); `_reportEpisodeObserverFailure`.
- `conversationController.ts`, including its comment at `:330` ("a throw is caught by the detector") and the catch in its `_detachBargeIn` (`:278`).
- `voice.ts`, `ttsPlaybackSignal.ts`.

## 9. Follow-ups

**Settled here:** #2034 F250, F251, F252; 2b-4's §9 deferral "one playback chunk longer than BF-655's 45 s" for server chunks.

**Considered, deferred:**
- A browser-spoken chunk over 45 s still frees the gate at 45 s (no duration is sent).
- A first-sound hold longer than the margin still counts against the ceiling, as today.
- A legitimate server chunk that plays longer than 5 min still frees the gate before it ends: above an expected 236 s the cap, not the margin, sets the ceiling (§2.2).
- The silent catch in the controller's `_detachBargeIn` (`conversationController.ts:278`): after BD-E4 the disarm reports its callback failures instead of throwing them, so the catch is reached only if a report's own `console.warn` throws (BD-E1; `bargeInDetector.ts:93`, `:207`); left for the next change to that file.

## 10. Review brief (paste to the Diff Reviewer, together with 2b-4's §10)

> **Change.** BF-1091 (#2034 F250, F251, F252), UI only, in the same pull request as BF-1025 slice 2b-4. BF-655's ceiling follows a server `'start'`'s `expected_ms`. The PCM tap skips a subscriber whose asked pause throws on read. The barge-in detector's two silent catches each warn once per page. Contract: `prompts/bf-1091-gate-ceiling-and-silent-voice-failures.md`, section 2.
>
> **Verify these properties:**
> 1. The ceiling is 45 000 ms for a missing or non-finite `expected_ms`; otherwise `min(300 000, max(45 000, round(expected × 1.25) + 5 000))`. The self-heal warning names that ceiling (W1–W4).
> 2. Nothing else in BF-300's gate changes: `'end'`, BF-918 M7's gap, unmount, `openSpeechGate`, the press (C20, C21, R-UI1–R-UI5).
> 3. A subscriber whose `speechEndHangoverMs` throws is skipped for that frame. Every subscriber still hears `onSpeechEnd` at the longest remaining ask. One warning per page, cleared by `_resetPcmSubscribers` (V5, V6; H1–H5 and V1–V4 hold).
> 4. A throw from `onBargeIn` or from the unsubscribe warns once per page under its own fixed text. The fire, the episode and the disarm's reset still happen, and `_resetBargeInDetectorForTests` clears both reports (D5, D6; D1–D4 hold).
> 5. Every new text is fixed and holds no audio, transcript or agent id.
> 6. No line that a 2b-4 block changes is touched by this slice.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main` and after 2b-4's §11 steps 1–3; in this order)

**Verify first:** `grep -c -F "### BF-1091 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with C1's results, C2's counts, the joint campaign of record and any departures.
2. **`PROGRESS.md`:** a new entry directly below 2b-4's, dated with the host's local date. The heading's first 120 characters must not contain the word `open` (`gen_ad_ledger.py` reads it as a status; see BF-1090's §11): `**BF-1091 (<date>), #2034 F250, F251, F252 -- BF-655's self-heal of BF-300's speech gate follows a server chunk's expected length, from 45 s to 5 min, and three silent voice failures now log once.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; rebuild `ui/dist`, no restart);
   - **Tests:** "§4's counts; the joint mutation campaign of record";
   - **The Captain sees:** "on a server-voiced chunk whose expected length is over 32 s, the self-heal that unmutes the mic when no 'end' arrives waits up to 5 min instead of 45 s, and the chunk's final 'end' still unmutes it at once; otherwise nothing";
   - "F250, F251 and F252 of #2034 repaired; #1959 is unchanged by this entry";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above 2b-4's entry, in ASCII:

   ### BF-1091 -- BF-655's ceiling follows a server chunk's expected length, and three silent voice failures log once (<date>, #2034 F250, F251, F252)
   - **The rule.** A speech 'start' that carries `expected_ms` arms BF-655's ceiling at its expected time times 1.25 plus 5 s, never below 45 s and never above 5 min. A 'start' without it keeps 45 s. The PCM tap skips a subscriber whose asked pause throws on read and still ends speech for everyone. The barge-in detector reports a failed `onBargeIn` and a failed unsubscribe, once per page each.
   - **Why.** #2034 F251: a chunk longer than 45 s freed the gate while it played, so 2b-2's barge-in report ended early and logged `missed`. F250: one throwing getter cost every subscriber the end of speech. F252: two failures left no trace.
   - **Not covered.** A browser-spoken chunk over 45 s (no duration is sent); a first-sound hold longer than the margin; a server chunk that plays longer than 5 min (the cap).
   - **Rejected.** A fixed 5 min ceiling (it strands short chunks after a missed 'end'); reading `audio.duration` in `voice.ts`; propagating the detector's throws (the tap swallows them).
4. **`docs/development/roadmap.md`:** no row.
5. **The ledger pair:** run once, after both slices' entries: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit** for both slices, staged by path.
7. **Verify:** `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1091 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub).** In comments `7873366431` (F250), `7880667906` (F251) and `7880668781` (F252), change the item's `- [ ]` to `- [x]` in place. Under it, add one sub-bullet in the form already used on #2034 for F247:
   `  - Done: repaired by BF-1091 in pull request #<n> (merge commit `<sha>`, <date>). <one sentence from §2 for that item>. Contract: `prompts/bf-1091-gate-ceiling-and-silent-voice-failures.md`.`
   - F252's sentence also records the correction: the episode line still reads `fired` when `onBargeIn` fails.

## 12. PR text rules and the live check

- **One pull request with 2b-4,** under 2b-4's §12 title. No `AD-` or `BF-` in the title, and none of close, fix or resolve.
- **Body:** 2b-4's sections, plus one section for this slice:
  - what it repairs (§2, one line per item);
  - the review rounds and `Size findings: <n>`.
  - The body ends with two lines, `Refs #2034` and `Refs #1959`, and no closing line. It closes no issue.
- **Commit messages** for this slice end their prose with `Refs #2034`, then `Refs #1959`, before the standard trailers.
- **Pre-push scan:** 2b-4's §12 scan, over every commit, the title and the body, prints nothing.
- **Live check:** none needed. F251's ordinary playback change acts only on a server-voiced chunk whose `expected_ms` is over 32 000 ms (§2.2); F250 and F252 act on a thrown getter or callback whatever the chunk's length. If A1 shows a `path=call outcome=missed` line about 45 s into one long sentence, that is the case this slice covers; paste it on #2034.
- **Before the merge:** `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists:
   - this slice: `ui/src/audio/voiceActivity.ts`, `ui/src/audio/bargeInDetector.ts`, `ui/src/components/profile/ProfileChatTab.tsx`, the four §4 test files and this prompt;
   - shared with 2b-4: `PROGRESS.md`, `DECISIONS.md` and the ledger pair;
   - plus 2b-4's own files.
3. C1 and C2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The joint campaign of record shows every §6 row killed by its named case.
5. §11 step 7 holds.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- These are bug fixes with no outside analogue worth a search: an external search was skipped. `docs/research/reference-projects.md` was not consulted for this slice (2b-4 judged it on 2026-12-19; no Speech and voice row is overdue).
- Internal:
  - AD-1378 S2-H added `expected_ms`, and `ttsPlaybackSignal.ts` already bounds it (600 s). **Adapted:** the same validation, with a shorter cap for a local gate.
  - BF-1025 S2b-1's and S2b-2's once-per-page reports (`voiceActivity.ts:131-148`, `bargeInDetector.ts:83-99`). **Absorbed:** same shape, own latches.
  - BF-655, BF-918 M7 and BF-1025 S2a (a press frees the gate) bound what a long ceiling costs.
- Blind spots settled:
  - the press recovers a stranded gate;
  - an infinite or NaN value (W3);
  - a corrupt duration (W4);
  - a throw escaping the detector is swallowed by the tap (the reason the report sits in the detector);
  - the order of the latches (A4's note).

## 15. Verified Against Codebase (2026-12-19, base: `692541d98f71651087af72e2defe92ffd613dbcb` = 2b-2 frozen candidate + `origin/main` `862ea38d3`)

```
rg -n "speechEndHangoverMs|_tellPause|_speechEndHangoverMs|console\.(warn|error|info)|let _|catch" ui/src/audio/voiceActivity.ts
  90, 121, 124, 131, 134, 139, 144, 181, 202, 217, 238, 248, 255, 256, 263, ... 914
voiceActivity.ts (Read): 119-128 the read; 131-148 _tellPause and its latch; 215-220 onFrame catch (Tier-2, silent); 253-267 pause then end fan-out; 270-284 main VAD path; 739 `void _processFrame(frame)`; 895-903 subscribePcm/unsubscribe (Set delete); 911-915 _resetPcmSubscribers
conversationController.ts (Read): 248 _attachBargeIn; 278 _detachBargeIn silent catch; 319 call attach; 327-331 _onCallBargeIn detaches, then onBargeIn; 467-483 _askedPauseMs with own latch; 512-514 the getter
rg -n "catch \{ /\* Tier-2 \*/ \}" ui/src/audio/bargeInDetector.ts
  176, 204
bargeInDetector.ts (Read): 83-99 episode latch, report, reset; 101-112 doc; 175-177 fire; 201 subscribePcm; 202-213 disarm (unsub, null, onEpisode, reset)
rg -n "PTT_TTS_WATCHDOG_MS|ttsWatchdog|expected_ms" ui/src (production lines)
  ProfileChatTab.tsx:367, 476, 766-776, 784-786, 798-800, 807-809, 1747-1749; voice.ts:91, 1017; ttsPlaybackSignal.ts:45
rg -n "ttsActiveRef\.current|ttsActive[^R]" ui/src/components/profile/ProfileChatTab.tsx
  465, 470, 762, 769, 787, 795, 817, 1383, 1751, 2479, 2481, 3002, 3309, 3538
voice.ts (Read): 284 TTS_START_BUFFER_MS; 300-302 _playbackRate clamp [0.25, 4]; 852-854 playMs = duration_ms / _playbackRate(profile?.rate); 923-929 play rate = _playbackRate(effective.rate), intent not applied; 1012-1018 'start' at 'play' with expected_ms only when > 0; 1041-1045 'pause' ends; 1129-1157 _resolveEffectiveProfile (signals, no intent); 1208 browser 'start' without expected_ms
voiceModulation.ts (Read): 102-118 responding x1.05, blocked x0.92, tier3 x1.15; modulation_manifest.json:6 blocked 0.92, :16 rate_bounds [0.1, 10.0]
ttsPlaybackSignal.ts: 8 MAX_EXPECTED_S = 600; 16-17 expectedSeconds; 45 the one reader
src/probos/routers/avatars.py:274-277  len(text) > 4096 -> 413 (the browser then speaks it)
Re-verified 2026-12-20 for the pre-build repair (Read): src/probos/crew_profile.py 137-138 rate accepted 0.1-10.0; ProfileChatTab.tsx 379 PRESS_STOP_SETTLE_MS = 500, 1780 setTimeout(press, PRESS_STOP_SETTLE_MS), 1792 stopSpeaking in the press; bargeInDetector.ts 93 the episode report's console.warn, 207 onEpisode catch; conversationController.bargeIn.bf1025s2b2.test.ts 268-287 S8 asserts results, state, taps, lines (no warning spy); arithmetic: round(236000 x 1.25) + 5000 = 300000
meetingVoice.ts: 78 UTTERANCE_TIMEOUT_FLOOR_MS = 20000; 152 computeUtteranceTimeout(reply.text)
ProfileChatTab.tsx (Read): 362-367 constant and false comment; 758-819 BF-300 subscription; 1744-1753 openSpeechGate; 1761-1793 stopSpeechThenPress (1771 openSpeechGate); 3307-3313 press while gated stops first
DECISIONS.md: 11 "## Era V"; 13 first entry "### BF-1025 slice 2b-2 -- ..."
ui/package.json: 46 "vitest": "4.1.12"
BF ceiling: git log --all subjects matching BF-109[1-9]|BF-11xx: none; prompts/**/bf-109*.md: bf-1090 only; repo text BF-109[1-9]: docs/development/open-ads-report.md:32 (next BF-1091); gh search issues "BF-1091": no title with it; git branch --list --all *1091*: none
```

### Absence Verified (2026-12-19, tree `692541d98`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | Only one production tap subscriber defines `speechEndHangoverMs`, as a getter with its own catch | `rg -n "get speechEndHangoverMs\|speechEndHangoverMs\(\)\|defineProperty\([^,]+, 'speechEndHangoverMs'" ui/src`; `rg -n "subscribePcm\(\|_subscribePcm\(" ui/src -g '!**/__tests__/**'` | `conversationController.ts:512`, `voiceActivity.ts:121`, `:256`, test `:251`; subscribers `bargeInDetector.ts:201`, `whisperStt.ts:164`, `transformersStt.ts:862`, `conversationController.ts:521`, `ProfileChatTab.tsx:503` (definition `voiceActivity.ts:895`) | yes |
| 2 | `expected_ms` has one production reader besides its producer | `rg -n "expected_ms" ui/src -g '!**/__tests__/**'` | `voice.ts:91`, `:1017`; `ttsPlaybackSignal.ts:45` | yes |
| 3 | No existing ProfileChatTab view test sends a duration, so none of their starts carries `expected_ms` | `rg -l "duration_ms" ui/src -g "*.test.*"`; `rg -n "expected_ms" ui/src -g "*.test.*"` | 17 files, none `ProfileChatTab*`; `ttsPlaybackSignal.test.ts`, `voice.expectedMs.test.tsx`, `CompactApp.hearing.test.tsx:110` (2500, under 32 000) | yes |
| 4 | The detector has exactly two silent catches; no test asserts they stay silent | `rg -n "catch \{ /\* Tier-2 \*/ \}" ui/src/audio/bargeInDetector.ts`; `rg -n "_resetBargeInDetectorForTests\|onBargeIn.*throw\|unsub.*throw" ui/src` | `:176`, `:204`; detector `:97`, `:111`; `conversationController.ts:330` (comment); S8 `conversationController.bargeIn.bf1025s2b2.test.ts:268-270` (does not inspect warnings); `BargeInDetector.test.ts:23`, `:291`, `:304` (D3, non-throwing `onBargeIn`) | yes |
| 5 | No `?raw` import or `readFileSync` names `voiceActivity.ts` or `bargeInDetector.ts`; the glob in `singleEntry.guard.ad1308.test.ts` reads both and checks them only for `openAgentProfile`, `openGroupChatThread` and `openWardRoom` (`:17-18`) | `rg -n "ProfileChatTab(\.tsx)?\?raw\|voiceActivity(\.ts)?\?raw\|bargeInDetector(\.ts)?\?raw" ui/src`; `rg -n "readFileSync\|import\.meta\.glob" ui/src -g "*.test.*"` | 7 `ProfileChatTab` scanners only; `readFileSync` in `meshProjection.test.ts`, `MobileMesh.test.tsx`; glob in `singleEntry.guard.ad1308.test.ts` | yes |
| 6 | Only `voice.balancedEnd.test.tsx` scans the watchdog's lines | `rg -n "PTT_TTS_WATCHDOG\|ttsWatchdog\|carries no audio duration\|self-healed\|BF-655" ui/src -g "*.test.*"`; `rg -n "setTimeout\|setTtsActive\|ttsActiveRef\|console\.warn\|onSpeechEvent\|45000\|self-heal\|expected_ms"` over the other six scanners; `rg -n "(indexOf\|search\|match\|split\|slice)\(.*(BF-300\|BF-655\|BF-918\|PTT\|onSpeechEvent\|ttsActive\|watchdog)" ui/src -g "*.test.*"` | `voice.balancedEnd.test.tsx:302-401` and `ProfileChatTab.bf918.test.tsx:715`, `:728` (comments); only `audioControl`'s `onSpeechEvent` mock lines (`:21`, `:37`, `:387`, `:824-869`, `:1086`), none a source scan; nothing | yes |
| 7 | The new identifiers do not exist on the base | `rg -c "ceilingMs\|ttsWatchdogCeilingMs\|PTT_TTS_WATCHDOG_MAX_MS\|_hangoverReadFailureReported\|_callbackFailuresReported\|_reportCallbackFailure\|BF-1091" ui/src` | 0 | yes |
| 8 | No console guard in the test setup, so S8's new warning fails nothing | `grep -n "console\|afterEach\|beforeEach" ui/src/test/setup.ts` | `:2` (import), `:32` (`beforeEach`) | yes |
| 9 | The T6 anchors occur once | `rg -n "type SpeechListener\|final\?: boolean;\|await submit\('three'\);\|toBe\(2\)\);" ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx` | `:1073`, `:1077`, `:1261`, `:1262` | yes |

## Build notes

Written at M3 on 2026-12-20 from the tree at `9bebf20b0` (branch `fix/bf-1025-s2b4-bf-1091-batch-20261220`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its command and tree. This change was built, reviewed and gated in one wave with BF-1025 slice 2b-4 (`prompts/bf-1025-s2b4-group-call-barge-in.md`), whose Build notes carry the other half and the wave's review accounting.

### What was built

- `b0fa3cb13` BF-1091: the build prompt (BF-655's ceiling follows a server chunk's expected length, and three silent voice failures log once)
- `538c0a3fc` BF-1091, C1: the four test files (red first on the tree with slice 2b-4's build)
- `43fb3534d` BF-1091, C2: the production blocks (the ceiling follows a server chunk's expected length, the tap skips an unreadable asked pause, the detector's two silent catches warn once)
- `422848028` BF-1025 slice 2b-4 and BF-1091: the contracts take review round 1's repairs (six pairs of text, no code)
- `9bebf20b0` Merge origin/main (56a086f07) into the branch of BF-1025 slice 2b-4 and BF-1091 before its broad gate
- the documents commit that carries these Build notes (section 11 of both contracts: the Build notes, PROGRESS, DECISIONS, the reference-projects row and the regenerated ledger pair)

The base of this change is `cc24fe4a8` (slice 2b-4's M2, on `88898e751`, the merge of slice 2b-2); the contract's blocks anchor on lines that no slice-2b-4 block touches (section 5). `git diff --numstat cc24fe4a8 43fb3534d -- ui`, at `43fb3534d` (C1 and C2; the files are unchanged by the later commits):

```
68	0	ui/src/__tests__/BargeInDetector.test.ts
11	3	ui/src/audio/__tests__/voice.balancedEnd.test.tsx
48	0	ui/src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts
24	7	ui/src/audio/bargeInDetector.ts
16	1	ui/src/audio/voiceActivity.ts
23	7	ui/src/components/profile/ProfileChatTab.tsx
94	0	ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx
```

The seven files are the contract's 14 blocks. The orchestrator's script `check_blocks_s2b4.py` (not in the repository) dry-applied both contracts' blocks to the base's files in memory (every SEARCH once at its step; every `old` line of section 6 once; both orders pass, so the two contracts' blocks are disjoint) and emitted the expected files. The sha256 of each file at the stages (working-tree line endings), which the seven files in the tree equal:

| File | Base (`88898e751`) | After slice 2b-4's M2 | After C1 (tests) | After C2 (final) |
|---|---|---|---|---|
| `voiceActivity.ts` | `76BCAC6C57778E443B64ADE6059AAF8A56BF6CF27CB99CFBE1C558D982893AB8` | same | same | `92B122013EC18E93E8934720A6D265BD8EE8A44787459A5DAB4727F5EC90EA1F` |
| `bargeInDetector.ts` | `E39BC68E6D3DF3C5F2CBE9324569339D4AC565F74A6F51129EC3885331A6C8AF` | same | same | `268AA768C2ED6EFF2A0D5546AC781FA3151415125CE2D5A188858DD89FEB12D8` |
| `ProfileChatTab.tsx` | `480231C49DF60A18305CBBEA59628B800A2C1E1B63A0601711CB3B20AEBCAC65` | `55ABB921231BC0C2D78F40DF9001C3A29B2651CED1D0E17F8D242E630E16FC73` | same | `F56DD9A8DA209563764182DEC57018C02B7BF00F369C5FC6D058FAA0EBED0F83` |
| `voiceActivity.hangover.bf1025.test.ts` | `B3E58864C6C41F8053AED2726F142504C78E83C4D22052F1D679BDB141C92CEB` | same | `34555E711C95A6BD29F6FC1E68437A09D9AFD4862CC7C11EFB78F415A6F78729` | same |
| `BargeInDetector.test.ts` | `132F6B715AB4D1DBFD316D00F6502FC81E63DD561FB165D2E0F79D929FA2D73B` | same | `ABC278C93696AC2593D265B7834E19D88495779D60297643B83859DDEFA3FA0E` | same |
| `ProfileChatTab.audioControl.test.tsx` | `91754E8DAA60EA6003E19F52D9964FB3C685E760D7CA9D4EEEE802287768303D` | same | `DD72A50DAF415E825EEA857B7D02A3DB46C3D5034C4FBAF6EC814B56BB3122AB` | same |
| `voice.balancedEnd.test.tsx` | `F8151C0A03347E8BC8A4AFC7A5840FCB1E147F13C45F5813603EA89B0A2D9E1B` | same | `2F087E43956D6A2D3AB8E05BD3B0F17A3749DF041C08685F6720977BEA9AD3A5` | same |

### Red first (C1) and the focused sets (C2)

The Builder's guarded runs (`vitest_guarded.ps1`, one worker; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`, `c1-1091-*` and `c2-1091-*`), on the tree with slice 2b-4's build:

| Run (label) | What was run | `Test Files` | `Tests` | Red cases |
|---|---|---|---|---|
| `c1-1091-baseC` | Run C (8 files of section 7) on the unedited tree | 8 passed (8) | 79 passed (79) | none |
| `c1-1091-baseD` | Run D (5 files) on the unedited tree | 5 passed (5) | 89 passed (89) | none |
| `c1-1091-red` | C1: the four test files of section 4, no production block | 4 failed (4) | 7 failed, 76 passed (83) | V5, V6, D5, D6, W1, W4 and the updated source-level case of `voice.balancedEnd.test.tsx` |
| `c2-1091-runC` | C2: Run C with the production blocks | 8 passed (8) | 83 passed (83) | none |
| `c2-1091-runD` | C2: Run D with the production blocks | 5 passed (5) | 93 passed (93) | none |

The 7 red cases are the ones section 4's table lists; W2, W3, the BF-655 mirror cases and the cases the files already had stayed green. The first failing assertion of each, from the saved red log and the Builder's report: V5 and V6 `Error: the pause store failed`, thrown by the test's getter through `voiceActivity.ts:124` (the frame's promise rejected at the read, so `pump` throws); D5 `BargeInDetector.test.ts:357`, `expect(warn.mock.calls).toEqual([[BARGE_IN_FAILED, ...]])` got `[]`; D6 `:380`, the same expectation, which is D6's premise line (on the base D6 never reaches its unsubscribe half); W1 `ProfileChatTab.audioControl.test.tsx:1298`, `expect(canListen()).toBe(false)` after `advance(45_000)` got true; W4 `:1350`, the same after `advance(299_999)`; the updated case `voice.balancedEnd.test.tsx:405`, the `toMatch` of `const ceilingMs = ttsWatchdogCeilingMs(event.expected_ms);` failed. The Builder found no blocker, no finding and no departure; the warnings of Run D equal the base's (act(...) and the three.js duplicate-instance notice), and S8 of `conversationController.bargeIn.bf1025s2b2.test.ts` now prints one BF-1091 barge-in warning and asserts none, as section 4 says.

### Campaign of record

The joint campaign of both contracts' section 6 (27 rows, 16 of this slice), run by the orchestrator through the guarded wrapper with one worker on the final code (`tools/run_wave2_rows.py`, not in the repository; the wrapper's start bound was set to 84% commit charge). Each run applies the row's scratch edit to the bytes of its production file, runs the test file of the row's named case once, and restores the file by sha256; a row counts as killed only when its named case is among the failed cases. Row A4's named case V6 is killed while V5 (which runs first in file order) spends the report, as the table says. The record has 29 runs, 0 restore failures and none not as expected; this slice's part:

| Run | File | Named case | `Tests` line | Cases that failed (named case in bold) |
|---|---|---|---|---|
| BASE-B | none (baseline: the four test files of BF-1091) | none | 83 passed (83) | none |
| BF-1091 A1 | `voiceActivity.ts` | V5 | 2 failed, 9 passed (11) | **V5**, V6 |
| BF-1091 A2 | `voiceActivity.ts` | V6 | 1 failed, 10 passed (11) | **V6** |
| BF-1091 A3 | `voiceActivity.ts` | V5 | 2 failed, 9 passed (11) | **V5**, V6 |
| BF-1091 A4 | `voiceActivity.ts` | V6 | 1 failed, 10 passed (11) | **V6** |
| BF-1091 B1 | `bargeInDetector.ts` | D5 | 2 failed, 14 passed (16) | **D5**, D6 |
| BF-1091 B2 | `bargeInDetector.ts` | D6 | 1 failed, 15 passed (16) | **D6** |
| BF-1091 B3 | `bargeInDetector.ts` | D6 | 1 failed, 15 passed (16) | **D6** |
| BF-1091 B4 | `bargeInDetector.ts` | D5 | 2 failed, 14 passed (16) | **D5**, D6 |
| BF-1091 B5 | `bargeInDetector.ts` | D5 | 2 failed, 14 passed (16) | **D5**, D6 |
| BF-1091 R1 | `ProfileChatTab.tsx` | W1 | 2 failed, 44 passed (46) | **W1**, W4 |
| BF-1091 R2 | `ProfileChatTab.tsx` | W3 | 1 failed, 45 passed (46) | **W3** |
| BF-1091 R3 | `ProfileChatTab.tsx` | W4 | 1 failed, 45 passed (46) | **W4** |
| BF-1091 R4 | `ProfileChatTab.tsx` | W3 | 1 failed, 45 passed (46) | **W3** |
| BF-1091 R5 | `ProfileChatTab.tsx` | W1 | 1 failed, 45 passed (46) | **W1** |
| BF-1091 R6 | `ProfileChatTab.tsx` | W1 | 1 failed, 45 passed (46) | **W1** |
| BF-1091 R7 | `ProfileChatTab.tsx` | W1 | 1 failed, 45 passed (46) | **W1** |

### Type check and the whole UI suite

`npx tsc -b` exited 0 in 22.2 s (peak 1,353 MB) through the guarded wrapper (`tsc_guarded.ps1`, milestone `wave2-final`, no gate running) on the tree at `8500efaed`. The whole UI suite: `npx vitest run --maxWorkers=2 --cache=false` through the capped runner (`run_suite_bf1089.ps1`: 2 workers, a 2,560 MB tree cap, 900 s wall) on the same tree, whose `ui` tree (`dfd9974baa488182b12eff9bb5d5fad0f574d88c`) is the code candidate's: `Test Files` 561 passed (561), `Tests` 6717 passed | 1 skipped (6718), exit 0 in 540.9 s with a peak tree memory of 2,523 MB (37 MB under the cap), and the operator's archive file unchanged by the run (BF-1089's check). The count is slice 2b-2's whole-suite count (6698 passed | 1 skipped) plus this wave's 19 new cases (11 and 8). The merge of `origin/main` (`56a086f07`: pull requests #2206 and #2208, nothing under `ui/`) left the `ui` tree of the head unchanged (`git rev-parse 9bebf20b0:ui` prints `dfd9974baa488182b12eff9bb5d5fad0f574d88c`), so both results stand for the merged head.

### Review

The review of this change is part of the wave's: the accounting by finding id and disposition is in slice 2b-4's Build notes (`prompts/bf-1025-s2b4-group-call-barge-in.md`, section "Review"), where each of the pre-build reviews, the three code-review rounds and the Architect's rulings is listed once. The findings that changed this contract's text: pre-build F4 (the cap's universal claim), F6 (the press reopens the gate in its continuation), F9 (S8 does not inspect warnings), S1 to S3 (the warning texts' continuation, the narrowed claim about `_detachBargeIn`'s catch, F251's scope in section 12), R2-4 (the closing sentence of the unsubscribe text) and R2-5 (the ceiling is only a self-heal allowance); code-review round 1's F3 (Absence row 5 names the single-entry guard's glob) and F5 (commit messages end with `Refs #2034`, then `Refs #1959`), and one self-audit pair in section 12 (the live-check sentence names A1 only).

### Departures

None from the contract's blocks or its tests: every SEARCH occurred once and was applied as written, and the seven files equal the oracle's stages. The Builder's one reading: vitest does not type-check, so whether `event.expected_ms` type-checks was left to `tsc -b`, which passed (above).

### Findings recorded

- Section 9's deferrals stay where they are: a browser-spoken chunk over 45 s, a first-sound hold longer than the margin, a server chunk that plays longer than 5 min (the cap) and the silent catch in the controller's `_detachBargeIn`; they are recorded in section 9 and in DECISIONS. F253 of #2034 (a browser-spoken piece of a pipelined reply is not awaited) stays open there.
- Review round 1's F4 and F6 are in slice 2b-4's Build notes (section "Review").
