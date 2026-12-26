/** BF-918 (#1626) slice M7: with AD-1071 pipelining on, a reply of several sentences is one reply. The mic gate stays
 *  closed between two of its sentences, and speaking over any of them stops it.
 *
 *  Real ProfileChatTab, conversation controller, barge-in detector, voice.ts and speech arbiter. Doubles only at the
 *  boundaries: fetch (the TTS POST is HELD until the test answers it), the media element, speechSynthesis, and the
 *  microphone / STT / VAD taps.
 *
 *  BF-1135 retired C1 to C14 and C17. They pinned how a conversation-mode reply completed its turn: a completion
 *  listener for each reply and arm, and the set of utterances in flight. Neither exists now: a spoken turn goes through
 *  the send path, and the open mic reads the speech gate. C15 covers what is heard while a reply plays, C16 and C18 the
 *  barge-in.
 */
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react';

type PcmHandler = { onFrame?: (frame: Float32Array, sampleRate: number, score: number) => void };

const hardware = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  pcm: new Set<PcmHandler>(),
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));

vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: (fn: (text: string) => void) => {
    hardware.transcripts.add(fn);
    return () => { hardware.transcripts.delete(fn); };
  },
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (handler: PcmHandler) => {
    hardware.pcm.add(handler);
    return () => { hardware.pcm.delete(handler); };
  },
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { AgentProfilePanel } from '../AgentProfilePanel';
import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import * as voice from '../../../audio/voice';
import { useMeetingVoice } from '../../../audio/useMeetingVoice';
import {
  armConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

/** About -20 dBFS: over the detector's default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);
const GAP_MS = 5000; // ProfileChatTab's PTT_SENTENCE_GAP_MS (not exported)
const TWO = 'First sentence. Second sentence.';

let audios: MediaDouble[] = [];
let held: Array<() => void> = [];
let ttsPosts: string[] = [];
let chats = 0;
let answers: string[] = [];
let events: string[] = [];
let off: () => void = () => {};
/** When true, the media double delivers 'pause' after `pause()` returns. */
let deferPause = false;

class UtteranceDouble {
  rate = 1;
  pitch = 1;
  volume = 1;
  voice: unknown = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  text: string;
  constructor(text: string) { this.text = text; }
}

class MediaDouble {
  volume = 1;
  playbackRate = 1;
  preservesPitch = true;
  played = false;
  src: string;
  private listeners: Record<string, Array<() => void>> = {};
  constructor(src: string) { this.src = src; audios.push(this); }
  addEventListener(type: string, fn: () => void): void { (this.listeners[type] ??= []).push(fn); }
  emit(type: string): void { for (const fn of this.listeners[type] ?? []) fn(); }
  play(): Promise<void> { this.played = true; this.emit('play'); return Promise.resolve(); }
  /** By default 'pause' fires inside `pause()`. `deferPause` delivers it a microtask later, after the caller has
   *  returned (a browser queues the event). C16 runs both orders, so no case depends on either. */
  pause(): void {
    if (deferPause) {
      void Promise.resolve().then(() => this.emit('pause'));
      return;
    }
    this.emit('pause');
  }
  removeAttribute(): void { this.src = ''; }
  load(): void { /* double */ }
  end(): void { this.emit('ended'); }
}

function respond(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as unknown as Response;
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

async function arm(): Promise<void> {
  render(<ProfileChatTab agentId="a1" />);
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  expect(hardware.transcripts.size).toBe(1);
}

async function captainSays(text: string): Promise<void> {
  await act(async () => { for (const cb of [...hardware.transcripts]) cb(text); await flush(); });
}

/** Eight loud frames with a speech score: what the AD-760 detector needs to fire. */
async function bargeIn(): Promise<void> {
  await act(async () => {
    for (let i = 0; i < 8; i += 1) {
      for (const handler of [...hardware.pcm]) handler.onFrame?.(LOUD, 16000, 0.95);
    }
    await flush();
  });
}

async function answerSynthesis(): Promise<void> {
  const next = held.shift();
  expect(next).toBeDefined();
  await act(async () => { next?.(); await flush(); });
}

async function endAudio(audio: MediaDouble): Promise<void> {
  await act(async () => { audio.end(); await flush(); });
}

const muted = (): boolean => screen.queryByTestId('mic-indicator-ring-muted') !== null;

async function plays(index: number): Promise<void> {
  await waitFor(() => expect(audios[index]?.played).toBe(true));
}

/** The reply's first sentence is synthesized and plays; the second's POST is made. */
async function firstSentencePlays(): Promise<void> {
  await waitFor(() => expect(ttsPosts).toEqual(['First sentence.']));
  await answerSynthesis();
  await plays(0);
  await waitFor(() => expect(ttsPosts).toEqual(['First sentence.', 'Second sentence.']));
}

beforeEach(() => {
  hardware.transcripts.clear();
  hardware.pcm.clear();
  resetMicArbiter();
  _resetConversationControllerForTests();
  voice._resetTtsStatusForTests();
  audios = [];
  held = [];
  ttsPosts = [];
  chats = 0;
  answers = [];
  events = [];
  deferPause = false;
  vi.stubGlobal('Audio', MediaDouble);
  vi.stubGlobal('SpeechSynthesisUtterance', UtteranceDouble);
  vi.stubGlobal('speechSynthesis', { cancel: vi.fn(), speak: vi.fn(), getVoices: () => [], addEventListener: vi.fn() });
  localStorage.clear();
  localStorage.setItem('hxi_chat_mic_mode_a1', 'conversation');
  localStorage.setItem('hxi_chat_tts_a1', '1');
  useStore.setState({
    voiceEnabled: true, agentConversations: new Map(), activeProfileThreadId: null, threadIdByAgent: new Map(),
  });
  Element.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL, options?: RequestInit) => {
    const path = String(url);
    if (path.endsWith('/tts/status')) {
      return respond({ enabled: true, backend: 'piper', sentence_pipelining_enabled: true });
    }
    if (path === '/api/avatars/tts') {
      ttsPosts.push(JSON.parse(String(options?.body)).text);
      return new Promise<Response>((resolve) => {
        held.push(() => resolve(respond({ backend: 'piper', audio_attachment_id: 'a'.repeat(64), visemes: [] })));
      });
    }
    if (path === '/api/agent/a1/chat') {
      chats += 1;
      return respond({ response: answers.shift() ?? 'Another answer.' });
    }
    if (path.endsWith('/chat/history')) return respond({ memories: [] });
    if (path.endsWith('/profile')) return respond({ voiceProfile: null });
    return respond({});
  }));
  off = voice.onSpeechEvent((e) => { events.push(e.type); });
});

afterEach(() => {
  off();
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('BF-918 M7: a pipelined reply is one reply for the mic', () => {
  it('C15 (M7, BF-1135): what is heard during a pipelined reply is dropped until its last sentence ends', async () => {
    answers = [TWO];
    await arm();
    await captainSays('Question.');
    await firstSentencePlays();
    await captainSays('During the first sentence.');
    await endAudio(audios[0]);
    await captainSays('Between the sentences.');
    await answerSynthesis();
    await plays(1);
    await captainSays('During the second sentence.');
    expect(chats).toBe(1);
    await endAudio(audios[1]);
    expect(events).toEqual(['start', 'end', 'start', 'end']);
    await captainSays('After the reply.');
    expect(chats).toBe(2);
  });

  it.each([['inside pause()', false], ['after pause() returns', true]] as Array<[string, boolean]>)(
    'C16 (M7, pause %s): barge-in still stops a pipelined reply after its first sentence',
    async (_order, deferred) => {
      deferPause = deferred;
      answers = [TWO];
      await arm();
      await captainSays('Question.');
      await firstSentencePlays();
      await endAudio(audios[0]);
      await answerSynthesis();
      await plays(1);
      expect(muted()).toBe(true);
      await bargeIn();
      expect(getConversationState()).toBe('silence_pending');
      expect(muted()).toBe(false);
      // The second sentence was stopped, and its 'end' (`final: true`) delivered.
      expect(events).toEqual(['start', 'end', 'start', 'end']);
    },
  );

  it('C18 (M7): a barge-in between two sentences ends the reply, and the next turn goes and is spoken', async () => {
    answers = [TWO, 'Next answer.'];
    await arm();
    await captainSays('Question.');
    await firstSentencePlays();
    await endAudio(audios[0]);
    expect(muted()).toBe(true);
    await bargeIn(); // between the sentences: nothing plays, so no further 'end' comes
    expect(getConversationState()).toBe('silence_pending');
    expect(muted()).toBe(false);
    await answerSynthesis(); // the second sentence's synthesis answers late and is discarded
    await waitFor(() => expect(audios).toHaveLength(2));
    expect(audios[1].played).toBe(false);
    await captainSays('Next question.');
    expect(chats).toBe(2);
    await waitFor(() => expect(ttsPosts).toEqual(['First sentence.', 'Second sentence.', 'Next answer.']));
    await answerSynthesis();
    await plays(2);
    expect(muted()).toBe(true);
    await endAudio(audios[2]);
    expect(events).toEqual(['start', 'end', 'start', 'end']);
    expect(muted()).toBe(false);
  });

  it('C19 (M7, R25): the PTT gate stays closed between two sentences of one reply', async () => {
    answers = [TWO];
    await arm();
    expect(muted()).toBe(false);
    await captainSays('Question.');
    await firstSentencePlays();
    expect(muted()).toBe(true);
    await endAudio(audios[0]);
    // Before M7: false, and a mic press here started a capture that heard the next sentence.
    expect(muted()).toBe(true);
    await answerSynthesis();
    await plays(1);
    expect(muted()).toBe(true);
    await endAudio(audios[1]);
    expect(muted()).toBe(false);
  });

  it('C20 (M7, R25): a stop between two sentences reopens the PTT gate within the gap ceiling', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      answers = [TWO];
      await arm();
      await captainSays('Question.');
      await firstSentencePlays();
      await endAudio(audios[0]);
      // Before M7: false (every gap opened the gate).
      expect(muted()).toBe(true);
      // BF-1135: a stop from elsewhere. A barge-in opens the gate at once (C18), so it cannot show the ceiling.
      await act(async () => { voice.stopSpeaking(); await flush(); });
      await answerSynthesis(); // discarded: nothing more of this reply will play
      expect(muted()).toBe(true);
      await act(async () => { await vi.advanceTimersByTimeAsync(GAP_MS - 2000); });
      expect(muted()).toBe(true);
      await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
      // BF-655's 45 s ceiling alone would still hold it closed here.
      expect(muted()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it('C21 (M7, R25): the gate\'s ceiling follows the sentence that is playing', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      answers = [TWO];
      await arm();
      await captainSays('Question.');
      await firstSentencePlays(); // the first sentence's 'start' arms BF-655's 45 s ceiling
      await endAudio(audios[0]);
      expect(muted()).toBe(true);
      await act(async () => { await vi.advanceTimersByTimeAsync(4000); }); // inside the gap ceiling
      expect(muted()).toBe(true);
      await answerSynthesis();
      await plays(1); // the second sentence's 'start' re-arms the 45 s ceiling from here
      // 45.5 s after the first sentence's start, 41.5 s after the second's.
      await act(async () => { await vi.advanceTimersByTimeAsync(41500); });
      expect(muted()).toBe(true);
      await endAudio(audios[1]);
      expect(muted()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it.each([['between two sentences', true], ['while a sentence plays', false]] as Array<[string, boolean]>)(
    'C22 (M7, review round 1): opening another crew member\'s profile %s leaves the new agent\'s mic ungated',
    async (_phase, inGap) => {
      const first: Agent = {
        id: 'a1', agentType: 'scout', callsign: 'First', displayName: 'First', pool: 'scout',
        state: 'active', confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
      };
      useStore.setState({
        agents: new Map([['a1', first], ['a2', { ...first, id: 'a2', callsign: 'Second', displayName: 'Second' }]]),
        activeProfileAgent: 'a1',
        activeProfileThreadId: null,
        activeThreadId: null,
        chatThreads: new Map(),
        threadIdByAgent: new Map(),
      });
      try {
        answers = [TWO];
        render(<AgentProfilePanel />);
        await waitFor(() => expect(getConversationState()).toBe('listening'));
        const composer = screen.getByPlaceholderText('Message...');
        await captainSays('Question.');
        await firstSentencePlays();
        if (inGap) await endAudio(audios[0]);
        expect(muted()).toBe(true);
        act(() => { useStore.getState().openAgentProfile('a2'); });
        await act(async () => { await flush(); });
        // The panel re-points the same composer at a2; it does not remount it.
        expect(screen.getByPlaceholderText('Message...')).toBe(composer);
        // Before A1: still `muted`, with no timer left to open it, because a2's
        // subscription ignores a1's later events. Between two sentences that was M7's
        // regression; during a sentence the base already did it.
        expect(muted()).toBe(false);
        const info = vi.spyOn(console, 'info');
        fireEvent.click(screen.getByTestId('mic-indicator').closest('button')!);
        // BF-1025 S2a (#1959): a press during speech now stops it; a2's view must not take a1's speech for a2's.
        expect(info.mock.calls.some((args) => String(args[0]).includes('mic press for agent a2 stops speech first'))).toBe(false);
      } finally {
        useStore.setState({ activeProfileAgent: null, agents: new Map() });
      }
    },
  );

  it('C23 control (M7, review round 1): a re-render that keeps the agent keeps the gate closed between two sentences', async () => {
    answers = [TWO];
    const surface = render(<ProfileChatTab agentId="a1" />);
    await waitFor(() => expect(getConversationState()).toBe('listening'));
    await captainSays('Question.');
    await firstSentencePlays();
    await endAudio(audios[0]);
    expect(muted()).toBe(true);
    surface.rerender(<ProfileChatTab agentId="a1" threadId="another-thread" />);
    await act(async () => { await flush(); });
    // The gate's effect depends on `agentId` only, so its cleanup did not run.
    expect(muted()).toBe(true);
    await answerSynthesis();
    await plays(1);
    expect(muted()).toBe(true);
    await endAudio(audios[1]);
    expect(muted()).toBe(false);
  });

  it('C24 (M7, review round 1): in a meeting the open mic stays refused until the reply\'s last sentence ends', async () => {
    let submits = 0;
    useStore.setState({ callAudioEnabled: true }); // the meeting voice's own gate
    const meeting = renderHook(() => useMeetingVoice({ meetingActive: true, scopeKey: 'c24', owner: 'c24' }));
    // ProfileChatTab's arm passes this predicate (AD-922's echo gate), with this agent's own TTS beside it.
    const dispose = armConversationMode({
      agentId: 'a1',
      canListen: () => meeting.result.current.speakingAgentId == null,
      submitTranscript: async () => { submits += 1; },
    });
    try {
      await waitFor(() => expect(getConversationState()).toBe('listening'));
      expect(hardware.transcripts.size).toBe(1);
      act(() => { meeting.result.current.speakReplies([{ agent_id: 'a1', text: TWO }]); });
      await firstSentencePlays();
      expect(meeting.result.current.speakingAgentId).toBe('a1');
      await captainSays('Heard during the first sentence.');
      expect(submits).toBe(0);
      await endAudio(audios[0]);
      // Before A1: null (the first sentence's 'end' ended the wait), and the
      // transcript below was submitted while the second sentence played.
      expect(meeting.result.current.speakingAgentId).toBe('a1');
      await answerSynthesis();
      await plays(1);
      await captainSays('Heard during the second sentence.');
      expect(submits).toBe(0);
      await endAudio(audios[1]);
      await waitFor(() => expect(meeting.result.current.speakingAgentId).toBe(null));
      // Control: once the reply is over, the open mic submits.
      await captainSays('The Captain, after the reply.');
      expect(submits).toBe(1);
    } finally {
      dispose();
    }
  });
});
