/** AD-760 — bargeInDetector tests (Schmitt-trigger hysteresis). */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

// Capture subscribed handlers so tests can pump frames synchronously.
type PcmHandler = {
  onFrame: (frame: Float32Array, sr: number, score?: number) => void;
};
const captured: { handler: PcmHandler | null; unsub: ReturnType<typeof vi.fn> } = {
  handler: null,
  unsub: vi.fn(),
};

vi.mock('../audio/voiceActivity', () => ({
  subscribePcm: (h: PcmHandler) => {
    captured.handler = h;
    captured.unsub = vi.fn(() => {
      captured.handler = null;
    });
    return captured.unsub;
  },
}));

import { attachBargeInDetector, _resetBargeInDetectorForTests, _rmsDbfs } from '../audio/bargeInDetector';

/** Build a frame at a known RMS level (linear amplitude). */
function loudFrame(amplitude = 0.5): Float32Array {
  const f = new Float32Array(480);
  for (let i = 0; i < f.length; i++) f[i] = amplitude;
  return f;
}

function silentFrame(): Float32Array {
  return new Float32Array(480);
}

beforeEach(() => {
  captured.handler = null;
  captured.unsub = vi.fn();
});

afterEach(() => {
  vi.useRealTimers();
});

describe('AD-760 bargeInDetector — Schmitt hysteresis', () => {
  it('fires onBargeIn after exactly debounceFrames sustained high-score frames', () => {
    const onBargeIn = vi.fn();
    attachBargeInDetector({
      onsetConfidence: 0.80,
      offsetConfidence: 0.40,
      debounceFrames: 8,
      releaseFrames: 3,
      amplitudeFloorDb: -45,
      cooldownMs: 500,
      onBargeIn,
    });
    expect(captured.handler).not.toBeNull();
    const h = captured.handler!;

    // 7 frames above onset — must NOT fire yet.
    for (let i = 0; i < 7; i++) {
      h.onFrame(loudFrame(), 16000, 0.95);
    }
    expect(onBargeIn).not.toHaveBeenCalled();

    // 8th frame fires.
    h.onFrame(loudFrame(), 16000, 0.95);
    expect(onBargeIn).toHaveBeenCalledTimes(1);
  });

  it('cancels onset and enters cooldown when score drops mid-buildup', () => {
    vi.useFakeTimers();
    const onBargeIn = vi.fn();
    attachBargeInDetector({
      onsetConfidence: 0.80,
      offsetConfidence: 0.40,
      debounceFrames: 8,
      releaseFrames: 3,
      amplitudeFloorDb: -45,
      cooldownMs: 500,
      onBargeIn,
    });
    const h = captured.handler!;

    // Build to 4 frames.
    for (let i = 0; i < 4; i++) h.onFrame(loudFrame(), 16000, 0.95);
    // Drop — cancels, enters cooldown.
    h.onFrame(loudFrame(), 16000, 0.10);

    // Immediately drive 8 high-score frames — cooldown suppresses.
    for (let i = 0; i < 8; i++) h.onFrame(loudFrame(), 16000, 0.95);
    expect(onBargeIn).not.toHaveBeenCalled();

    // Advance past cooldown; then 8 high-score frames should fire.
    vi.advanceTimersByTime(600);
    for (let i = 0; i < 8; i++) h.onFrame(loudFrame(), 16000, 0.95);
    expect(onBargeIn).toHaveBeenCalledTimes(1);
  });

  it('amplitude floor suppresses high-score low-RMS frames', () => {
    const onBargeIn = vi.fn();
    attachBargeInDetector({
      onsetConfidence: 0.80,
      offsetConfidence: 0.40,
      debounceFrames: 8,
      releaseFrames: 3,
      amplitudeFloorDb: -45,
      cooldownMs: 500,
      onBargeIn,
    });
    const h = captured.handler!;
    // High score but silent frame (RMS -> -120 dBFS).
    for (let i = 0; i < 20; i++) h.onFrame(silentFrame(), 16000, 0.99);
    expect(onBargeIn).not.toHaveBeenCalled();
  });

  it('release requires releaseFrames sustained sub-offset frames', () => {
    const onBargeIn = vi.fn();
    const disarm = attachBargeInDetector({
      onsetConfidence: 0.80,
      offsetConfidence: 0.40,
      debounceFrames: 2,
      releaseFrames: 3,
      amplitudeFloorDb: -45,
      cooldownMs: 500,
      onBargeIn,
    });
    const h = captured.handler!;

    // Fire onset.
    h.onFrame(loudFrame(), 16000, 0.95);
    h.onFrame(loudFrame(), 16000, 0.95);
    expect(onBargeIn).toHaveBeenCalledTimes(1);

    // Now phase=above. 2 release frames not enough.
    h.onFrame(loudFrame(), 16000, 0.10);
    h.onFrame(loudFrame(), 16000, 0.10);
    // Re-enter onset territory; should NOT re-fire (still above).
    h.onFrame(loudFrame(), 16000, 0.95);
    h.onFrame(loudFrame(), 16000, 0.95);
    h.onFrame(loudFrame(), 16000, 0.95);
    expect(onBargeIn).toHaveBeenCalledTimes(1);
    disarm();
  });

  it('cooldown is per-detector-instance (no cross-talk)', () => {
    vi.useFakeTimers();
    const onBargeInA = vi.fn();
    const onBargeInB = vi.fn();
    // Both detectors share a single captured handler slot in our mock —
    // emulate by attaching A, draining, then B.
    attachBargeInDetector({
      onsetConfidence: 0.80, offsetConfidence: 0.40,
      debounceFrames: 4, releaseFrames: 3,
      amplitudeFloorDb: -45, cooldownMs: 1000,
      onBargeIn: onBargeInA,
    });
    const hA = captured.handler!;
    // Trigger cooldown on A.
    for (let i = 0; i < 2; i++) hA.onFrame(loudFrame(), 16000, 0.95);
    hA.onFrame(loudFrame(), 16000, 0.10); // cancel -> 1s cooldown on A
    // A is suppressed for 1s.
    for (let i = 0; i < 4; i++) hA.onFrame(loudFrame(), 16000, 0.95);
    expect(onBargeInA).not.toHaveBeenCalled();

    // Attach B (independent instance, fresh state).
    attachBargeInDetector({
      onsetConfidence: 0.80, offsetConfidence: 0.40,
      debounceFrames: 4, releaseFrames: 3,
      amplitudeFloorDb: -45, cooldownMs: 1000,
      onBargeIn: onBargeInB,
    });
    const hB = captured.handler!;
    expect(hB).not.toBe(hA);
    for (let i = 0; i < 4; i++) hB.onFrame(loudFrame(), 16000, 0.95);
    // B has no cooldown — fires.
    expect(onBargeInB).toHaveBeenCalledTimes(1);
  });

  it('honest-degrades when score is undefined (no fire, no throw)', () => {
    const onBargeIn = vi.fn();
    attachBargeInDetector({
      onsetConfidence: 0.80, offsetConfidence: 0.40,
      debounceFrames: 2, releaseFrames: 3,
      amplitudeFloorDb: -45, cooldownMs: 500,
      onBargeIn,
    });
    const h = captured.handler!;
    for (let i = 0; i < 10; i++) h.onFrame(loudFrame(), 16000, undefined);
    expect(onBargeIn).not.toHaveBeenCalled();
  });

  it('disarm detaches the subscriber', () => {
    const onBargeIn = vi.fn();
    const disarm = attachBargeInDetector({
      onsetConfidence: 0.80, offsetConfidence: 0.40,
      debounceFrames: 2, releaseFrames: 3,
      amplitudeFloorDb: -45, cooldownMs: 500,
      onBargeIn,
    });
    expect(captured.unsub).not.toHaveBeenCalled();
    disarm();
    expect(captured.unsub).toHaveBeenCalledTimes(1);
  });
});

describe('AD-760 bargeInDetector — RMS dBFS helper', () => {
  it('returns floor value for empty / silent frame', () => {
    expect(_rmsDbfs(new Float32Array(0))).toBeLessThanOrEqual(-100);
    expect(_rmsDbfs(new Float32Array(480))).toBeLessThanOrEqual(-100);
  });
  it('returns ~0 dBFS for full-scale frame', () => {
    const f = new Float32Array(480);
    for (let i = 0; i < f.length; i++) f[i] = 1.0;
    expect(_rmsDbfs(f)).toBeCloseTo(0, 1);
  });
  it('returns lower value for quieter frame', () => {
    const f = new Float32Array(480);
    for (let i = 0; i < f.length; i++) f[i] = 0.01;
    const db = _rmsDbfs(f);
    expect(db).toBeLessThan(-30);
    expect(db).toBeGreaterThan(-50);
  });
});

describe('BF-1025 S2b-2 bargeInDetector -- the episode record', () => {
  const OPTS = {
    onsetConfidence: 0.80, offsetConfidence: 0.40,
    debounceFrames: 8, releaseFrames: 3,
    amplitudeFloorDb: -45, cooldownMs: 500,
  };

  afterEach(() => {
    vi.restoreAllMocks();
  });

  // D1: eight frames at about -20 dBFS and score 0.95 fire the detector; then it is disarmed twice.
  it('D1 the first disarm reports one episode with what the detector saw, and a second disarm reports nothing', () => {
    const onBargeIn = vi.fn();
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    const h = captured.handler!;
    for (let i = 0; i < 8; i++) h.onFrame(loudFrame(0.1), 16000, 0.95);
    expect(onBargeIn).toHaveBeenCalledTimes(1);
    expect(onEpisode).not.toHaveBeenCalled();

    disarm();
    disarm();
    expect(onEpisode.mock.calls).toEqual([[{
      fired: true,
      frames: 8,
      framesOverFloor: 8,
      peakScore: 0.95,
      peakScoreOverFloor: 0.95,
      peakDbfs: expect.closeTo(-20, 1),
      onsetsCancelled: 0,
    }]]);
  });

  // D2: frames under the floor, an onset cut by a falling score, two louder frames inside its cooldown, then an onset
  // cut by a frame under the floor.
  it('D2 an episode with no fire counts frames over the floor, both kinds of cancelled onset, both peaks, and the frames inside a cooldown', () => {
    vi.useFakeTimers();
    const onBargeIn = vi.fn();
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    const h = captured.handler!;
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(0.001), 16000, 0.99);
    for (let i = 0; i < 3; i++) h.onFrame(loudFrame(0.1), 16000, 0.9);
    h.onFrame(loudFrame(0.1), 16000, 0.1);
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(1), 16000, 0.995);
    vi.advanceTimersByTime(600);
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(0.1), 16000, 0.9);
    h.onFrame(loudFrame(0.001), 16000, 0.99);
    disarm();
    expect(onBargeIn).not.toHaveBeenCalled();
    expect(onEpisode.mock.calls).toEqual([[{
      fired: false,
      frames: 11,
      framesOverFloor: 8,
      peakScore: 0.995,
      peakScoreOverFloor: 0.995,
      peakDbfs: expect.closeTo(0, 1),
      onsetsCancelled: 2,
    }]]);
  });

  // D3: three detectors whose onEpisode observer throws; the once-per-page report is cleared before the third.
  it('D3 an onEpisode that throws does not stop the disarm, and the failure is warned once per page', () => {
    const WARN = '[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.';
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const onEpisode = vi.fn((): void => { throw new Error('observer'); });
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    expect(() => disarm()).not.toThrow();
    expect(onEpisode.mock.results.map((result) => result.type)).toEqual(['throw']);
    expect(captured.unsub).toHaveBeenCalledTimes(1);
    expect(warn.mock.calls).toEqual([[WARN, expect.any(Error)]]);

    attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode })();
    expect(onEpisode).toHaveBeenCalledTimes(2);
    expect(warn).toHaveBeenCalledTimes(1);

    _resetBargeInDetectorForTests();
    attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode })();
    expect(onEpisode).toHaveBeenCalledTimes(3);
    expect(warn).toHaveBeenCalledTimes(2);
  });

  // D4: one scored frame quieter than -120 dBFS (amplitude 1e-7, about -140 dBFS), then the disarm.
  it('D4 a frame quieter than -120 dBFS reads -120 in the record', () => {
    const quietest = loudFrame(1e-7);
    expect(_rmsDbfs(quietest)).toBeLessThan(-120);
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    captured.handler!.onFrame(quietest, 16000, 0.5);
    disarm();
    expect(onEpisode.mock.calls).toEqual([[{
      fired: false,
      frames: 1,
      framesOverFloor: 0,
      peakScore: 0.5,
      peakScoreOverFloor: 0,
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

  // D7 to D9 (BF-1112, #2034 F257): each failure report meets a console whose warn throws.
  it('D7 an onEpisode that throws, reported to a console that throws, does not make the disarm throw', () => {
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation((): void => { throw new Error('console refused'); });
    const onEpisode = vi.fn((): void => { throw new Error('observer'); });
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    let thrown: unknown = null;
    try { disarm(); } catch (err) { thrown = err; }
    expect(onEpisode.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: the observer threw
    expect(warn.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: its report reached the console, which threw
    expect(thrown).toBeNull();
  });

  it('D8 an onBargeIn that throws, reported to a console that throws, does not make the frame handler throw, and the episode records the fire', () => {
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation((): void => { throw new Error('console refused'); });
    const onBargeIn = vi.fn((): void => { throw new Error('stop failed'); });
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    try {
      let thrown: unknown = null;
      try { fire(); } catch (err) { thrown = err; }
      expect(onBargeIn.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: the detector fired and the callback threw
      expect(warn.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: its report reached the console, which threw
      expect(thrown).toBeNull();
    } finally {
      disarm(); // released even when an assertion above fails
    }
    expect(onEpisode.mock.calls).toEqual([[expect.objectContaining({ fired: true })]]);
  });

  it('D9 an unsubscribe that throws, reported to a console that throws, does not make the disarm throw, and the disarm still reports the episode once', () => {
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation((): void => { throw new Error('console refused'); });
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    captured.unsub.mockImplementation(() => { throw new Error('unsubscribe failed'); });
    let thrown: unknown = null;
    try { disarm(); } catch (err) { thrown = err; }
    expect(captured.unsub.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: the unsubscribe threw
    expect(warn.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: its report reached the console, which threw
    expect({ thrown, episodes: onEpisode.mock.calls.length }).toEqual({ thrown: null, episodes: 1 });
    disarm();
    expect(captured.unsub).toHaveBeenCalledTimes(1); // the first disarm let go of the tap's handle
  });
});
