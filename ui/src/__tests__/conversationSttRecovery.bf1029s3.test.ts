/**
 * BF-1029 slice 3 (#1964): conversation mode hears again after a speech-worker failure once an explicit scoped arm
 * (for example a press-to-talk capture) has loaded the model again. The Conversation-mode button's own recovery is
 * BF-1025 slice 2a's case P10 (ProfileChatTab.pressStop.bf1025s2a.test.tsx). The real controller, speech module
 * and status store; doubles at the worker, the model-health source, the PCM tap and speech output, and the file
 * passes the controller its own `submitTranscript` and `canListen`.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { PcmTapHandler } from '../audio/voiceActivity';

const hoisted = vi.hoisted(() => {
  const taps: PcmTapHandler[] = [];
  const active = new Set<PcmTapHandler>();
  const subscribePcm = vi.fn((handler: PcmTapHandler) => {
    taps.push(handler);
    active.add(handler);
    return () => { active.delete(handler); };
  });
  return { taps, active, subscribePcm };
});

vi.mock('../audio/voiceActivity', () => ({ subscribePcm: hoisted.subscribePcm }));
vi.mock('../audio/voice', () => ({ stopSpeaking: () => undefined }));

import {
  armConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
} from '../audio/conversationController';
import { _resetForTests as _resetArbiter } from '../audio/speechRecognitionArbiter';
import {
  armTransformersStt,
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersHealthSource,
  _setTransformersWorkerOverride,
} from '../audio/transformersStt';
import { getTransformersSttStatus } from '../audio/transformersSttStatus';

const MEDIUM = 'Xenova/whisper-medium.en';

class FakeWorker {
  static instances: FakeWorker[] = [];
  posted: Array<Record<string, unknown>> = [];
  private listeners = new Map<string, Set<(event: MessageEvent) => void>>();
  constructor() { FakeWorker.instances.push(this); }
  postMessage(message: Record<string, unknown>): void { this.posted.push(message); }
  addEventListener(type: string, listener: (event: MessageEvent) => void): void {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type)!.add(listener);
  }
  removeEventListener(type: string, listener: (event: MessageEvent) => void): void {
    this.listeners.get(type)?.delete(listener);
  }
  terminate(): void { /* the session is fenced by the speech module */ }
  emit(data: Record<string, unknown>): void {
    for (const listener of [...this.listeners.get('message') ?? []]) listener({ data } as MessageEvent);
  }
  lastJob(): Record<string, unknown> {
    const jobs = this.posted.filter(message => message.type === 'transcribe');
    expect(jobs.length).toBeGreaterThan(0);
    return jobs[jobs.length - 1];
  }
  reply(job: Record<string, unknown>, sequence: number, event: Record<string, unknown>): void {
    this.emit({ captureId: job.captureId, jobId: job.jobId, sequence, ...event });
  }
}

function speak(tap: PcmTapHandler): void {
  tap.onSpeechStart?.(0);
  tap.onFrame(new Float32Array([1, 2]), 16000);
  tap.onSpeechEnd?.(1);
}

beforeEach(async () => {
  FakeWorker.instances = [];
  hoisted.taps.length = 0;
  hoisted.active.clear();
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersStt();
  _setTransformersHealthSource(() => Promise.resolve({ engine: 'transformers', model: MEDIUM }));
  await _primeTransformersModel();
  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
});

afterEach(() => {
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersStt();
});

describe('BF-1029 S3 conversation mode across a speech-worker failure', () => {
  it('X1 after a failure and a press that reloads the model, the conversation arm hears and submits again', async () => {
    const submitTranscript = vi.fn(async (_text: string, _history: Array<{ role: string; content: string }>) => undefined);
    armConversationMode({ agentId: 'ezri', submitTranscript, canListen: () => true });
    expect(getConversationState()).toBe('listening');
    const [first] = FakeWorker.instances;
    expect(first.posted[0]).toEqual({ type: 'init', model: MEDIUM });
    first.emit({ type: 'progress', event: { status: 'ready', name: MEDIUM } });
    const conversationTap = hoisted.taps[0];
    speak(conversationTap);
    first.reply(first.lastJob(), 1, { type: 'complete', outcome: 'error', reason: 'inference', errorClass: 'native-exception' });
    expect(getTransformersSttStatus()).toMatchObject({ state: 'error', failure: 'inference-failed' });
    expect(hoisted.active.has(conversationTap)).toBe(false);
    expect(getConversationState()).toBe('listening');

    armTransformersStt(Symbol()); // an explicit scoped arm (for example a press-to-talk capture) starts a new worker
    expect(FakeWorker.instances).toHaveLength(2);
    const second = FakeWorker.instances[1];
    second.emit({ type: 'progress', event: { status: 'ready', name: MEDIUM } });
    await vi.waitFor(() => expect(hoisted.taps).toHaveLength(4));
    const retapped = hoisted.taps[3];
    expect(hoisted.active.has(retapped)).toBe(true);
    speak(retapped);
    const job = second.lastJob();
    second.reply(job, 1, { type: 'transcript', text: 'still here', isPartial: false });
    second.reply(job, 2, { type: 'complete', outcome: 'success' });
    await vi.waitFor(() => expect(submitTranscript).toHaveBeenCalledWith('still here', []));
  });
});
