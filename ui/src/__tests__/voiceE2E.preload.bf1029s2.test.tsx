/** BF-1029 slice 2 (#1964): opening a call loads the speech model, and the first mic press only listens
 * (File 4 of the build prompt, section 4).
 *
 * The chain from the view to the worker: the real ProfileChatTab, the real ``speechModelPreload`` registry and the
 * real ``transformersStt`` with the FakeWorker of voiceE2E.smoke.test.tsx (copied below). The vessel's voice
 * health is the fetch stub, read by both the view and the speech module. ``voiceActivity`` is mocked so the taps
 * are counted; the other audio modules are mocked as in ProfileChatTab.bf1027.test.tsx. The call-speaker election
 * is the real one: without Web Locks (jsdom) in C1 and C2, and in C3 with BF-1027's Web Locks fake and a second
 * coordinator standing for another tab. The first line of each case's comment names the case (§4); the second,
 * its premise.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

const pcm = vi.hoisted(() => {
  const handlers: any[] = [];
  const subscribePcmMock = vi.fn((handler: any) => {
    handlers.push(handler);
    return () => {
      const i = handlers.indexOf(handler);
      if (i >= 0) handlers.splice(i, 1);
    };
  });
  return { handlers, subscribePcmMock };
});

vi.mock('../audio/voiceActivity', () => ({
  subscribePcm: pcm.subscribePcmMock,
}));

const mocks = vi.hoisted(() => ({
  startListening: vi.fn(() => ({ cancel: () => {} })),
  stopListening: vi.fn(),
  armConversationMode: vi.fn(() => () => {}),
  disarmConversationMode: vi.fn(),
  markAgentReplyComplete: vi.fn(),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
  stopSpeakingFor: vi.fn(),
  speakMeetingReplies: vi.fn(),
}));

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  stopSpeakingFor: mocks.stopSpeakingFor,
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: mocks.onSpeechEvent,
  prewarmTts: vi.fn(),
}));
vi.mock('../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListening,
  stopListening: mocks.stopListening,
}));
vi.mock('../audio/conversationController', () => ({
  armConversationMode: mocks.armConversationMode,
  disarmConversationMode: mocks.disarmConversationMode,
  markAgentReplyComplete: mocks.markAgentReplyComplete,
}));
vi.mock('../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: mocks.speakMeetingReplies, speakingAgentId: null }),
}));
vi.mock('../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(),
  stopCameraStream: vi.fn(),
}));
vi.mock('../components/profile/MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../components/workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import {
  _isArmed,
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersWorkerOverride,
} from '../audio/transformersStt';
import { getTransformersSttStatus } from '../audio/transformersSttStatus';
import { callSpeaker, callSpeakerLockName, createCallSpeaker, type CallSpeaker } from '../audio/callSpeaker';
import { fakeLockManager } from '../audio/__tests__/fakeLockManager';
import { ProfileChatTab } from '../components/profile/ProfileChatTab';
import { useStore, type AD791aChatThreadView } from '../store/useStore';
import type { Agent } from '../store/types';

const AGENT_ID = 'bf1029s2-ezri';
const THREAD_ID = 'bf1029s2-call';
const SMALL = 'Xenova/whisper-small.en';

/** Minimal MessageChannel-free fake Worker (copied from voiceE2E.smoke.test.tsx). */
class FakeWorker {
  static instances: FakeWorker[] = [];
  posted: any[] = [];
  terminated = false;
  listeners = new Map<string, Set<(event: MessageEvent) => void>>();

  constructor() {
    FakeWorker.instances.push(this);
  }

  postMessage(message: any, _transfer?: any[]): void {
    this.posted.push(message);
  }

  addEventListener(type: string, listener: (event: MessageEvent) => void): void {
    const listeners = this.listeners.get(type) ?? new Set();
    listeners.add(listener);
    this.listeners.set(type, listeners);
  }

  removeEventListener(type: string, listener: (event: MessageEvent) => void): void {
    this.listeners.get(type)?.delete(listener);
  }

  terminate(): void {
    this.terminated = true;
  }

  /** Simulate a worker → main thread message. */
  emit(data: any, type: string = 'message'): void {
    const event = { data } as MessageEvent;
    for (const listener of [...this.listeners.get(type) ?? []]) listener(event);
  }
}

function response(body: unknown): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: true,
    status: 200,
    json: () => Promise.resolve(JSON.parse(serialised)),
    text: () => Promise.resolve(serialised),
  } as Response;
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url === '/api/voice/health') {
      return Promise.resolve(response({
        primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true, model: SMALL,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(response({ memories: [] }));
    if (url.endsWith('/profile')) return Promise.resolve(response({ voiceProfile: null }));
    const transcriptOf = /\/api\/threads\/([^/?]+)\/messages\?limit=200$/.exec(url);
    if (transcriptOf !== null) {
      return Promise.resolve(response({ thread_id: decodeURIComponent(transcriptOf[1]), messages: [] }));
    }
    return Promise.resolve(response({}));
  }));
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
    department: 'science',
  } as Agent;
}

function liveCall(): AD791aChatThreadView {
  return {
    id: THREAD_ID, title: THREAD_ID, participants: ['captain', AGENT_ID], created_at: 1, last_active_at: 1,
    metadata: { is_default: true, meeting_active: true },
  };
}

/** Opens the view on a live 1:1 call; returns once the view has the vessel's health and its effects ran. */
async function mountCall(): Promise<void> {
  localStorage.setItem(`hxi_chat_tts_${AGENT_ID}`, '0');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Ezri')]]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, THREAD_ID]]),
    chatThreads: new Map([[THREAD_ID, liveCall()]]),
    threadMessages: new Map(),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: true,
  });
  await act(async () => {
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await Promise.resolve();
  });
  const mic = screen.getByLabelText('Voice input');
  await waitFor(() => { expect(mic.getAttribute('title')).toMatch(/^Voice input \(transformers · /); });
  await act(async () => { await Promise.resolve(); });
}

function sttTapSubscribed(): boolean {
  return pcm.handlers.some(handler => typeof handler.onSpeechStart === 'function');
}

beforeEach(() => {
  FakeWorker.instances = [];
  pcm.handlers.length = 0;
  pcm.subscribePcmMock.mockClear();
  vi.clearAllMocks();
  localStorage.clear();
  _resetTransformersStt();
  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
  installNetwork();
  if (!(Element.prototype as any).scrollIntoView) (Element.prototype as any).scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
  _resetTransformersStt();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('BF-1029 S2 a call open loads the speech model (view to worker)', () => {
  // C1 (§4): opening a call loads the configured speech model with no mic press, and the view says so.
  // Premise: nothing is loaded before the view mounts, and the view shows the live call.
  it('a_call_open_loads_the_speech_model_and_says_so_with_no_mic_press', async () => {
    expect(FakeWorker.instances).toHaveLength(0);
    expect(getTransformersSttStatus()).toEqual({ state: 'idle' });
    await mountCall();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();

    await act(async () => { await _primeTransformersModel(); });

    expect(FakeWorker.instances).toHaveLength(1);
    expect(FakeWorker.instances[0].posted).toEqual([{ type: 'init', model: SMALL }]);
    expect(_isArmed()).toBe(false);
    expect(sttTapSubscribed()).toBe(false);
    expect(screen.getByRole('status', { name: 'Speech model status' }).textContent)
      .toBe(`Loading speech model ${SMALL}…`);
  });

  // C2 (§4): the first mic press in a call whose model is ready starts listening and loads nothing.
  // Premise: the call open loaded the model on one worker, and it reported ready.
  it('the_first_press_after_a_call_open_only_listens', async () => {
    await mountCall();
    await act(async () => { await _primeTransformersModel(); });
    expect(FakeWorker.instances).toHaveLength(1);
    const worker = FakeWorker.instances[0];
    act(() => { worker.emit({ type: 'progress', event: { status: 'ready', name: SMALL } }); });
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: SMALL });
    expect(sttTapSubscribed()).toBe(false);

    fireEvent.click(screen.getByLabelText('Voice input'));
    await act(async () => { await _primeTransformersModel(); });

    expect(FakeWorker.instances).toHaveLength(1);
    expect(worker.posted.filter(message => message.type === 'init')).toHaveLength(1);
    expect(_isArmed()).toBe(true);
    expect(sttTapSubscribed()).toBe(true);
    expect(screen.getByRole('button', { name: 'Stop listening' })).toBeTruthy();
  });

  // C3 (§4): with Web Locks, a call whose election is unanswered and then lost loads nothing until this tab takes it.
  // Premise: another tab holds the call's lock; this tab's lock answers are held while the view gets the vessel's
  // health (role 'none'); once released, the role is 'elsewhere'.
  it('a_call_another_tab_wins_loads_nothing_until_this_tab_takes_it', async () => {
    const fake = fakeLockManager();
    Object.defineProperty(window.navigator, 'locks', { configurable: true, value: fake.manager });
    const otherTab: CallSpeaker = createCallSpeaker(fake.manager);
    try {
      otherTab.join(THREAD_ID);
      await waitFor(() => { expect(otherTab.role(THREAD_ID)).toBe('speaker'); });
      expect(fake.held(callSpeakerLockName(THREAD_ID))).toBe(1);
      fake.pauseGrants();

      await mountCall();
      expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
      expect(callSpeaker().role(THREAD_ID)).toBe('none');
      expect(FakeWorker.instances).toHaveLength(0);

      await act(async () => { fake.resumeGrants(); });
      await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('elsewhere'); });
      const playHere = await screen.findByRole('button', { name: 'Play here instead' });
      expect(FakeWorker.instances).toHaveLength(0);

      await act(async () => { fireEvent.click(playHere); });
      await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('speaker'); });
      await act(async () => { await _primeTransformersModel(); });

      expect(FakeWorker.instances).toHaveLength(1);
      expect(FakeWorker.instances[0].posted).toEqual([{ type: 'init', model: SMALL }]);
      expect(_isArmed()).toBe(false);
    } finally {
      cleanup();
      otherTab.releaseAll();
      delete (window.navigator as { locks?: unknown }).locks;
    }
  });
});
