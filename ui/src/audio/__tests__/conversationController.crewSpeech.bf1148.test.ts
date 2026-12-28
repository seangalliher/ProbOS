/** BF-1148 (#2034 F342): an utterance spoken wholly while the crew speaks is dropped, whenever its transcript arrives.
 *  The collaborators are replaced at the import boundary, as in conversationController.heldTurn.bf1088.test.ts. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const stt: { listener: ((text: string) => void) | null } = { listener: null };
vi.mock('../transformersStt', () => ({
  armTransformersStt: () => () => undefined,
  disarmTransformersStt: () => undefined,
  onTransformersTranscript: (listener: (text: string) => void) => {
    stt.listener = listener;
    return () => { stt.listener = null; };
  },
}));

interface Tap {
  onSpeechStart: () => void;
  onPauseChange: (pausing: boolean) => void;
  onSpeechEnd: () => void;
}
const vad: { tap: Tap | null } = { tap: null };
vi.mock('../voiceActivity', () => ({
  subscribePcm: (tap: Tap) => {
    vad.tap = tap;
    return () => { if (vad.tap === tap) vad.tap = null; };
  },
}));
vi.mock('../voice', () => ({ stopSpeaking: () => undefined }));

import {
  armConversationMode, getConversationState, _resetConversationControllerForTests, type ArmOptions,
} from '../conversationController';
import { _resetForTests as resetMicArbiter } from '../speechRecognitionArbiter';

/** What the view answers when an utterance begins and when he falls silent. */
let crew = { start: false, end: false };
const submit = vi.fn(async (_text: string): Promise<void> => undefined);
const sent = (): string[] => submit.mock.calls.map(([text]) => text);

function arm(options: Partial<ArmOptions> = {}): void {
  armConversationMode({
    agentId: 'host',
    submitTranscript: submit,
    canListen: () => true,
    replyActive: () => false,
    crewSpeaking: (at) => crew[at],
    ...options,
  });
  expect(getConversationState()).toBe('listening');
}

async function transcript(text: string): Promise<void> {
  stt.listener!(text);
  await vi.advanceTimersByTimeAsync(0);
}

/** One utterance with one pause at its end. */
async function utterance(text: string): Promise<void> {
  vad.tap!.onSpeechStart();
  vad.tap!.onPauseChange(true);
  vad.tap!.onSpeechEnd();
  await transcript(text);
}

function reset(): void {
  _resetConversationControllerForTests();
  resetMicArbiter();
  stt.listener = null;
  vad.tap = null;
}

beforeEach(() => {
  reset();
  crew = { start: false, end: false };
  submit.mockClear();
  vi.useFakeTimers();
});

afterEach(() => {
  reset();
  vi.useRealTimers();
});

describe('BF-1148 words spoken wholly while the crew speaks', () => {
  it.each([['is over', false], ['still plays', true]] as Array<[string, boolean]>)(
    'C-1 are dropped when the speech %s as the utterance closes',
    async (_name, plays) => {
      arm();
      crew = { start: true, end: true };
      vad.tap!.onSpeechStart();
      vad.tap!.onPauseChange(true);
      crew = { start: plays, end: plays };
      vad.tap!.onSpeechEnd();
      await transcript('echo');
      expect(sent()).toEqual([]);
      crew = { start: false, end: false };
      await utterance('mine');
      expect(sent(), 'the next words are taken').toEqual(['mine']);
    },
  );

  it('C-2 words begun before the speech are taken', async () => {
    arm();
    crew = { start: false, end: true };
    await utterance('begun before');
    expect(sent()).toEqual(['begun before']);
  });

  it('C-3 words that go on past the speech are taken', async () => {
    arm();
    crew = { start: true, end: false };
    await utterance('longer than she spoke');
    expect(sent()).toEqual(['longer than she spoke']);
  });

  it('C-4 a pause during the speech does not decide when he goes on past it', async () => {
    arm();
    crew = { start: true, end: true };
    vad.tap!.onSpeechStart();
    vad.tap!.onPauseChange(true);
    vad.tap!.onPauseChange(false);
    crew = { start: false, end: false };
    vad.tap!.onPauseChange(true);
    vad.tap!.onSpeechEnd();
    await transcript('and another thing');
    expect(sent()).toEqual(['and another thing']);
  });

  it.each([['no pause', false], ['after a resumed pause', true]] as Array<[string, boolean]>)(
    'C-5 an utterance closed without a last pause is judged when it closes [%s]',
    async (_name, resumed) => {
      arm();
      crew = { start: true, end: true };
      vad.tap!.onSpeechStart();
      if (resumed) {
        vad.tap!.onPauseChange(true);
        vad.tap!.onPauseChange(false);
        crew = { start: false, end: false };
      }
      vad.tap!.onSpeechEnd();
      await transcript('closed');
      expect(sent()).toEqual(resumed ? ['closed'] : []);
    },
  );

  it('C-6 held words are sent although an echo came after them', async () => {
    let pending = false;
    arm({ replyActive: () => pending });
    await utterance('one');
    pending = true;
    await utterance('two');
    expect(sent(), 'premise: the second is held').toEqual(['one']);
    crew = { start: true, end: true };
    await utterance('echo');
    pending = false;
    await vi.advanceTimersByTimeAsync(10_000);
    expect(sent()).toEqual(['one', 'two']);
  });

  it('C-7 a new arm starts clean, also after late calls of the old arm\'s handler', async () => {
    arm();
    const old = vad.tap!;
    crew = { start: true, end: true };
    old.onSpeechStart();
    old.onPauseChange(true);
    old.onSpeechEnd();
    arm();
    expect(vad.tap, 'premise: a new handler listens').not.toBe(old);
    await transcript('first');
    expect(sent()).toEqual(['first']);
    old.onSpeechStart();
    old.onPauseChange(true);
    old.onSpeechEnd();
    await transcript('second');
    expect(sent()).toEqual(['first', 'second']);
  });

  it('C-8 a dropped utterance restarts the release time', async () => {
    arm({ silenceTimeoutMs: 10_000 });
    await utterance('one');
    expect(getConversationState()).toBe('silence_pending');
    await vi.advanceTimersByTimeAsync(8_000);
    crew = { start: true, end: true };
    await utterance('echo');
    expect(sent()).toEqual(['one']);
    await vi.advanceTimersByTimeAsync(9_000);
    expect(getConversationState()).toBe('silence_pending');
    await vi.advanceTimersByTimeAsync(2_000);
    expect(getConversationState()).toBe('inactive');
  });
});
