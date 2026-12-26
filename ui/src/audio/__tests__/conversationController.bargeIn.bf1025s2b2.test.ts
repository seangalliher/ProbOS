/**
 * BF-1025 slice 2b-2 (#1959): ``OpenMicCapture.agentSpeaking``. A call arm (``submitTranscript`` given) attaches the
 * AD-760 detector while the view reports the agent's reply playing, once its capture is tapped; a fire detaches it and
 * calls ``ArmOptions.onBargeIn`` without restarting the capture. Each detach logs one ``BF-1025 barge-in`` line of
 * numbers.
 *
 * BF-1025 slice 2b-4: the S10 to S12 cases report a crew reply in a group call (``agentSpeaking('group')``).
 *
 * Mocks the speech-to-text module, the voice-activity tap (it keeps its subscribers, so a case sends frames to each)
 * and ``voice.ts`` at the import boundary, as conversationController.capture.bf1025s2a.test.ts does. The detector, the
 * arbiter and the speech-model status module are real.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const _stt: { armed: boolean; arms: number; disarms: number; listener: ((text: string) => void) | null } = {
  armed: false,
  arms: 0,
  disarms: 0,
  listener: null,
};

vi.mock('../transformersStt', () => {
  const disarm = (): void => {
    _stt.disarms += 1;
    _stt.armed = false;
  };
  return {
    armTransformersStt: () => {
      if (_stt.armed) return disarm;
      _stt.arms += 1;
      _stt.armed = true;
      return disarm;
    },
    disarmTransformersStt: disarm,
    onTransformersTranscript: (listener: (text: string) => void) => {
      _stt.listener = listener;
      return () => { _stt.listener = null; };
    },
  };
});

type TapHandler = {
  onFrame?: (frame: Float32Array, sampleRate: number, score?: number) => void;
  onSpeechStart?: () => void;
};

const _taps = new Set<TapHandler>();

vi.mock('../voiceActivity', () => ({
  subscribePcm: (handler: TapHandler) => {
    _taps.add(handler);
    return () => { _taps.delete(handler); };
  },
}));

vi.mock('../voice', () => ({
  stopSpeaking: () => undefined,
}));

// Imports must come AFTER vi.mock declarations.
import {
  armConversationMode,
  disarmConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
  type ArmOptions,
  type OpenMicCapture,
} from '../conversationController';
import {
  acquire,
  PRIORITY_PRESS_TO_TALK,
  _resetForTests as _resetArbiter,
} from '../speechRecognitionArbiter';
import { _resetTransformersSttStatus } from '../transformersSttStatus';

const AGENT = 'a1';
/** About -20 dBFS: over the default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);
/** About -60 dBFS: under the floor. */
const QUIET = new Float32Array(480).fill(0.001);
const FIRED_LINE = 'BF-1025 barge-in path=call outcome=fired frames=8 frames_over_floor=8 peak_score=0.95'
  + ' peak_score_over_floor=0.95 peak_dbfs=-20.0 onsets_cancelled=0 onset=0.8 floor_db=-45 debounce_frames=8';

let logged: string[] = [];

function _resetAll(): void {
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersSttStatus();
  _stt.armed = false;
  _stt.arms = 0;
  _stt.disarms = 0;
  _stt.listener = null;
  _taps.clear();
}

/** Frames from the voice-activity loop, sent to every tap subscriber with their Silero score. */
function frames(count: number, frame: Float32Array, score: number): void {
  for (let i = 0; i < count; i += 1) {
    for (const tap of [..._taps]) tap.onFrame?.(frame, 16000, score);
  }
}

/** The ``BF-1025 barge-in`` lines logged so far. */
function bargeInLines(): string[] {
  return logged.filter((line) => line.startsWith('BF-1025 barge-in '));
}

async function flush(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

type CallExtras = Pick<ArmOptions, 'bargeInEnabled' | 'onBargeIn'>;

/** A call arm that counts its barge-ins; ``capture()`` is the capture it was handed. */
function armCall(extra: CallExtras = {}): { capture: () => OpenMicCapture; bargeIns: () => number } {
  const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);
  const counts = { bargeIns: 0 };
  armConversationMode({
    agentId: AGENT,
    submitTranscript: async () => undefined,
    onCapture,
    onBargeIn: () => { counts.bargeIns += 1; },
    ...extra,
  });
  return {
    capture: () => onCapture.mock.calls[0][0],
    bargeIns: () => counts.bargeIns,
  };
}

beforeEach(() => {
  _resetAll();
  logged = [];
  vi.spyOn(console, 'info').mockImplementation((...args: unknown[]) => { logged.push(String(args[0])); });
  vi.useFakeTimers();
});

afterEach(() => {
  _resetAll();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('BF-1025 S2b-2 (#1959): OpenMicCapture.agentSpeaking', () => {
  // S1: a call arm, listening; the view reports the reply playing; then frames at score 0.95 over the floor.
  it('S1 a call arm listens while the reply plays: 8 frames over the floor fire onBargeIn once, detach the detector and log the episode', () => {
    const call = armCall();
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);

    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(7, LOUD, 0.95);
    expect(call.bargeIns()).toBe(0);

    frames(1, LOUD, 0.95);
    expect({
      bargeIns: call.bargeIns(),
      taps: _taps.size,
      state: getConversationState(),
      sttArms: _stt.arms,
      sttDisarms: _stt.disarms,
      lines: bargeInLines(),
    }).toEqual({ bargeIns: 1, taps: 1, state: 'listening', sttArms: 1, sttDisarms: 0, lines: [FIRED_LINE] });
  });

  // S2: a call arm; the reply plays, frames come under the floor, then the reply ends; then frames over the floor.
  it('S2 agentSpeaking(false) detaches the detector and logs a missed episode with what it saw', () => {
    const call = armCall();
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(5, QUIET, 0.99);

    call.capture().agentSpeaking(false);
    frames(8, LOUD, 0.95);
    expect({ bargeIns: call.bargeIns(), taps: _taps.size, lines: bargeInLines() }).toEqual({
      bargeIns: 0,
      taps: 1,
      lines: ['BF-1025 barge-in path=call outcome=missed frames=5 frames_over_floor=0 peak_score=0.99'
        + ' peak_score_over_floor=0.00 peak_dbfs=-60.0 onsets_cancelled=0 onset=0.8 floor_db=-45 debounce_frames=8'],
    });
  });

  // S3: a call arm with bargeInEnabled false; the reply plays, frames over the floor, the reply ends.
  it('S3 with bargeInEnabled false a call arm attaches no detector and logs nothing', () => {
    const call = armCall({ bargeInEnabled: false });
    expect(getConversationState()).toBe('listening');
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(1);
    frames(8, LOUD, 0.95);
    call.capture().agentSpeaking(false);
    expect({ bargeIns: call.bargeIns(), lines: bargeInLines() }).toEqual({ bargeIns: 0, lines: [] });
  });

  // S4: a 1:1 chat arm (no submitTranscript) told the reply plays; then a turn whose reply enters agent_speaking.
  it('S4 a 1:1 chat arm ignores agentSpeaking, and its agent_speaking detector logs a chat episode', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ response: 'Answer.' }) })));
    const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);
    armConversationMode({ agentId: AGENT, onCapture, onAgentReply: () => undefined });
    expect(getConversationState()).toBe('listening');
    onCapture.mock.calls[0][0].agentSpeaking(true);
    expect(_taps.size).toBe(1);
    frames(8, LOUD, 0.95);
    expect(bargeInLines()).toEqual([]);

    _stt.listener?.('Hello.');
    await flush();
    expect(getConversationState()).toBe('agent_speaking');
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=chat outcome=fired frames=8 /);
  });

  // S5: a call arm told the reply plays is disarmed; a second call arm is made; the first arm's capture is told again.
  it('S5 the arm ending detaches the detector and logs the episode, and neither the next arm nor the old capture attaches one', () => {
    const first = armCall();
    first.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    disarmConversationMode();
    expect(_taps.size).toBe(0);
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=call outcome=missed frames=0 /);

    const second = armCall();
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);
    first.capture().agentSpeaking(true);
    expect(_taps.size).toBe(1);
    frames(8, LOUD, 0.95);
    expect({ first: first.bargeIns(), second: second.bargeIns(), lines: bargeInLines().length })
      .toEqual({ first: 0, second: 0, lines: 1 });
  });

  // S6: a call arm whose onCapture reports the reply playing, before the mic lease is granted and the capture tapped.
  it('S6 a reply reported while the arm is made is listened to once the capture is tapped', () => {
    const counts = { bargeIns: 0 };
    armConversationMode({
      agentId: AGENT,
      submitTranscript: async () => undefined,
      onCapture: (capture) => capture.agentSpeaking(true),
      onBargeIn: () => { counts.bargeIns += 1; },
    });
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect(counts.bargeIns).toBe(1);
  });

  // S7: a press-to-talk lease is held, so a call arm whose onCapture reports the reply playing waits for the mic.
  it('S7 a reply reported while the arm waits for the mic attaches no detector', () => {
    expect(acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK })).not.toBeNull();
    const counts = { bargeIns: 0 };
    armConversationMode({
      agentId: AGENT,
      submitTranscript: async () => undefined,
      onCapture: (capture) => capture.agentSpeaking(true),
      onBargeIn: () => { counts.bargeIns += 1; },
    });
    expect(getConversationState()).toBe('inactive');
    expect(_taps.size).toBe(0);
    frames(8, LOUD, 0.95);
    expect({ bargeIns: counts.bargeIns, lines: bargeInLines() }).toEqual({ bargeIns: 0, lines: [] });
  });

  // S8: a call arm whose onBargeIn throws; the reply plays and the Captain speaks; then the next reply plays.
  it('S8 an onBargeIn that throws leaves the arm listening and the detector detached, and the next report listens again', () => {
    const onBargeIn = vi.fn((): void => { throw new Error('observer'); });
    const call = armCall({ onBargeIn });
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect({
      observer: onBargeIn.mock.results.map((result) => result.type),
      state: getConversationState(),
      taps: _taps.size,
      lines: bargeInLines(),
    }).toEqual({ observer: ['throw'], state: 'listening', taps: 1, lines: [FIRED_LINE] });

    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect({ observer: onBargeIn.mock.results.map((result) => result.type), lines: bargeInLines() })
      .toEqual({ observer: ['throw', 'throw'], lines: [FIRED_LINE, FIRED_LINE] });
  });

  // S9: a call arm; false with nothing attached, true twice, then false.
  it('S9 repeated reports attach one detector, and false with none attached logs nothing', () => {
    const call = armCall();
    call.capture().agentSpeaking(false);
    expect({ taps: _taps.size, lines: bargeInLines() }).toEqual({ taps: 1, lines: [] });
    call.capture().agentSpeaking(true);
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    call.capture().agentSpeaking(false);
    expect(_taps.size).toBe(1);
    expect(bargeInLines()).toHaveLength(1);
  });
});

describe('BF-1025 S2b-4 (#1959): agentSpeaking(\'group\')', () => {
  const GROUP_FIRED_LINE = FIRED_LINE.replace('path=call', 'path=group');

  // S10: a call arm, listening; the view reports a crew reply playing in a group call; then frames over the floor.
  it('S10 a group report attaches the detector, and a fire calls onBargeIn once and logs path=group', () => {
    const call = armCall();
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);

    call.capture().agentSpeaking('group');
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect({
      bargeIns: call.bargeIns(),
      taps: _taps.size,
      state: getConversationState(),
      sttArms: _stt.arms,
      sttDisarms: _stt.disarms,
      lines: bargeInLines(),
    }).toEqual({ bargeIns: 1, taps: 1, state: 'listening', sttArms: 1, sttDisarms: 0, lines: [GROUP_FIRED_LINE] });
  });

  // S11: a call arm with bargeInEnabled false; a group report, frames over the floor, then false.
  it('S11 with bargeInEnabled false a group report attaches no detector and logs nothing', () => {
    const call = armCall({ bargeInEnabled: false });
    expect(getConversationState()).toBe('listening');
    call.capture().agentSpeaking('group');
    expect(_taps.size).toBe(1);
    frames(8, LOUD, 0.95);
    call.capture().agentSpeaking(false);
    expect({ bargeIns: call.bargeIns(), lines: bargeInLines() }).toEqual({ bargeIns: 0, lines: [] });
  });

  // S12: a call arm; a group report attaches the detector, then a 1:1 report comes while it listens, then false.
  it('S12 a report that changes while the detector listens keeps it, and the episode keeps the path it attached with', () => {
    const call = armCall();
    call.capture().agentSpeaking('group');
    expect(_taps.size).toBe(2);
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    call.capture().agentSpeaking(false);
    expect(_taps.size).toBe(1);
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=group outcome=missed frames=0 /);
  });
});

describe('BF-1135 (#2034 F286): agentSpeaking(\'chat\')', () => {
  // S13: an arm with submitTranscript, as the 1:1 chat's is; the view reports the reply playing outside a call.
  it('S13 a chat report attaches the detector, and a fire calls onBargeIn once and logs path=chat', () => {
    const chat = armCall();
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);

    chat.capture().agentSpeaking('chat');
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect({ bargeIns: chat.bargeIns(), taps: _taps.size, lines: bargeInLines() })
      .toEqual({ bargeIns: 1, taps: 1, lines: [FIRED_LINE.replace('path=call', 'path=chat')] });
  });
});
