/** BF-1029 slice 2 (#1964): a call open in the profile chat asks for the speech model, with no mic press
 * (File 3 of the build prompt, section 4).
 *
 * The real ProfileChatTab and the real ``speechModelPreload`` registry, with a loader written here. The audio
 * modules are mocked as in ProfileChatTab.bf1027.test.tsx; ``transformersStt`` is mocked, so no other loader is
 * registered. ``useCallSpeaker`` is replaced by a small store holding this tab's role in the call's player election
 * (BF-1027), so a case can set any role and move between roles. Each case first proves that the view applied the
 * vessel's voice health (the mic's title leaves "Voice input" only then), whether it shows a live call, and, where
 * the role changes, that the view shows the change. The first line of each case's comment names the case (§4); the
 * second, its premise.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import type { CallSpeakerRole } from '../../../audio/callSpeaker';

const mocks = vi.hoisted(() => ({
  startListening: vi.fn(),
  stopListening: vi.fn(),
  armConversationMode: vi.fn(() => () => {}),
  disarmConversationMode: vi.fn(),
  markAgentReplyComplete: vi.fn(),
  armTransformersStt: vi.fn(() => () => {}),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
  stopSpeakingFor: vi.fn(),
  speakMeetingReplies: vi.fn(),
  startCameraStream: vi.fn(),
  stopCameraStream: vi.fn(),
}));

// This tab's role in the call's player election (callSpeaker.ts): 'speaker' plays the call here; 'unsupported' has
// no Web Locks, so every tab plays it; 'none' is an election not yet answered; 'elsewhere' is another tab;
// 'claiming' is a takeover in flight.
const call = vi.hoisted(() => {
  let role: CallSpeakerRole = 'none';
  const listeners = new Set<() => void>();
  return {
    role: (): CallSpeakerRole => role,
    set(next: CallSpeakerRole): void {
      role = next;
      for (const listener of [...listeners]) listener();
    },
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
  };
});

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  stopSpeakingFor: mocks.stopSpeakingFor,
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: mocks.onSpeechEvent,
  prewarmTts: vi.fn(),
}));
vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListening,
  stopListening: mocks.stopListening,
}));
vi.mock('../../../audio/conversationController', () => ({
  armConversationMode: mocks.armConversationMode,
  disarmConversationMode: mocks.disarmConversationMode,
  markAgentReplyComplete: mocks.markAgentReplyComplete,
}));
vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: mocks.armTransformersStt,
  disarmTransformersStt: vi.fn(),
  onTransformersTranscript: vi.fn(() => () => {}),
  onTransformersTranscribing: vi.fn(() => () => {}),
  onTransformersProgress: vi.fn(() => () => {}),
}));
vi.mock('../../../audio/useCallSpeaker', async () => {
  const { useSyncExternalStore } = await import('react');
  return { useCallSpeaker: () => useSyncExternalStore(call.subscribe, call.role) };
});
vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: mocks.speakMeetingReplies, speakingAgentId: null }),
}));
vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: mocks.startCameraStream,
  stopCameraStream: mocks.stopCameraStream,
}));
vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { registerSpeechModelPreloader } from '../../../audio/speechModelPreload';
import { _resetTransformersSttStatus } from '../../../audio/transformersSttStatus';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

const AGENT_ID = 'bf1029s2-ezri';
const THREAD_ID = 'bf1029s2-thread';
const SMALL = 'Xenova/whisper-small.en';
// The mic's title once the view has the vessel's health and the in-browser model is its engine (nothing loaded).
const LOCAL_TITLE = 'Voice input (transformers · model not loaded yet)';

interface Health { primary_stt: string; engine: string; backend_available: boolean; healthy: boolean; model?: string }
const LOCAL: Health = { primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true, model: SMALL };
let health: Health = LOCAL;

const preload = vi.fn();
let removePreload: () => void = () => {};

/** ``repairThreadMessages`` reads ``text()``, not ``json()`` (as ProfileChatTab.bf1027.test.tsx). */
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
    if (url === '/api/voice/health') return Promise.resolve(response(health));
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

function mkThread(meetingActive: boolean): AD791aChatThreadView {
  return {
    id: THREAD_ID, title: THREAD_ID, participants: ['captain', AGENT_ID], created_at: 1, last_active_at: 1,
    metadata: { is_default: true, ...(meetingActive ? { meeting_active: true } : {}) },
  };
}

function seed(meetingActive: boolean): void {
  localStorage.setItem(`hxi_chat_tts_${AGENT_ID}`, '0');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Ezri')]]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, THREAD_ID]]),
    chatThreads: new Map([[THREAD_ID, mkThread(meetingActive)]]),
    threadMessages: new Map(),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: true,
  });
}

async function mount(): Promise<HTMLElement> {
  await act(async () => {
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await Promise.resolve();
  });
  await waitFor(() => { expect(useStore.getState().threadMessages.has(THREAD_ID)).toBe(true); });
  return screen.getByLabelText('Voice input');
}

async function settle(): Promise<void> {
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
}

// The view has applied the vessel's health: the mic's title leaves "Voice input" only once it has.
async function healthApplied(mic: HTMLElement, title: string): Promise<void> {
  await waitFor(() => { expect(mic.getAttribute('title')).toBe(title); });
  await settle();
}

// The control a tab shows while another tab plays the call (BF-1027).
function playHere(): HTMLElement | null {
  return screen.queryByRole('button', { name: 'Play here instead' });
}

beforeEach(() => {
  vi.clearAllMocks();
  preload.mockClear();
  call.set('none');
  health = LOCAL;
  installNetwork();
  removePreload = registerSpeechModelPreloader(preload);
  _resetTransformersSttStatus();
  localStorage.clear();
  if (!(Element.prototype as any).scrollIntoView) (Element.prototype as any).scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
  removePreload();
  vi.unstubAllGlobals();
  _resetTransformersSttStatus();
  localStorage.clear();
});

describe('BF-1029 S2 a call open asks for the speech model', () => {
  // P1 (§4): a call open in this view with the in-browser engine asks for the speech model, with no mic press.
  // Premise: this tab plays the call ('speaker'), and the view shows the live call and has local, healthy voice health.
  it('a_call_open_requests_the_speech_model_with_no_mic_press', async () => {
    call.set('speaker');
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);

    expect(preload).toHaveBeenCalledTimes(1);
    expect(mocks.armTransformersStt).not.toHaveBeenCalled();
    expect(mocks.startListening).not.toHaveBeenCalled();
  });

  // P2 (§4): a call that opens while the view is open asks for the speech model then, where Web Locks are absent.
  // Premise: the role is 'unsupported' before and after the call goes live (the real hook's value without
  // navigator.locks); with no call the view has the local health and has asked for nothing.
  it('a_call_that_opens_after_the_view_requests_the_model_then', async () => {
    call.set('unsupported');
    seed(false);
    const mic = await mount();
    await healthApplied(mic, LOCAL_TITLE);
    expect(screen.queryByTestId('meeting-view-stub')).toBeNull();
    expect(preload).not.toHaveBeenCalled();

    act(() => { useStore.getState().setChatThread(mkThread(true)); });
    await screen.findByTestId('meeting-view-stub');
    await settle();
    expect(call.role()).toBe('unsupported');

    expect(preload).toHaveBeenCalledTimes(1);
    expect(mocks.armTransformersStt).not.toHaveBeenCalled();
  });

  // P3 (§4): a call whose election is unanswered and then lost asks for nothing until this tab takes the call.
  // Premise: the view shows the live call and has the local health while the role is 'none', then 'elsewhere'.
  it('a_call_another_tab_wins_requests_nothing_until_this_tab_takes_it', async () => {
    call.set('none');
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);
    expect(call.role()).toBe('none');
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('elsewhere'); });
    await settle();
    expect(playHere()).toBeTruthy();
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('speaker'); });
    await settle();
    expect(playHere()).toBeNull();

    expect(preload).toHaveBeenCalledTimes(1);
  });

  // P4 (§4): a chat with no call asks for nothing before a mic press.
  // Premise: the view has the local health and shows no call, with role 'unsupported' (a role that lets a live call ask).
  it('a_chat_with_no_call_requests_nothing', async () => {
    call.set('unsupported');
    seed(false);
    const mic = await mount();
    await healthApplied(mic, LOCAL_TITLE);
    expect(screen.queryByTestId('meeting-view-stub')).toBeNull();

    expect(preload).not.toHaveBeenCalled();
  });

  // P5 (§4): a browser speech engine asks for nothing in a call.
  // Premise: this tab plays the call ('speaker'); the view shows it and has browser-engine health, healthy and available.
  it('a_browser_speech_engine_requests_nothing', async () => {
    call.set('speaker');
    health = { primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true };
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, 'Voice input (browser)');

    expect(preload).not.toHaveBeenCalled();
  });

  // P6 (§4): an unhealthy in-browser engine asks for nothing in a call.
  // Premise: this tab plays the call ('speaker'); the view shows it and has in-browser-engine health with healthy false.
  it('an_unhealthy_local_engine_requests_nothing', async () => {
    call.set('speaker');
    health = { ...LOCAL, healthy: false };
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);

    expect(preload).not.toHaveBeenCalled();
  });

  // P7 (§4): an in-browser engine without its backend asks for nothing in a call.
  // Premise: this tab plays the call ('speaker'); the view shows it and has in-browser-engine health with backend_available false.
  it('a_local_engine_without_its_backend_requests_nothing', async () => {
    call.set('speaker');
    health = { ...LOCAL, backend_available: false };
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);

    expect(preload).not.toHaveBeenCalled();
  });

  // P8 (§4): a call whose election is unanswered asks for nothing, then asks once when this tab wins it.
  // Premise: the view shows the live call and has the local health while the role is 'none'.
  it('an_unanswered_election_requests_nothing_until_this_tab_wins_it', async () => {
    call.set('none');
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);
    expect(call.role()).toBe('none');
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('speaker'); });
    await settle();

    expect(preload).toHaveBeenCalledTimes(1);
  });

  // P9 (§4): a takeover in flight asks for nothing; the call asks once when the takeover lands.
  // Premise: the view shows the live call and has the local health while another tab plays it ('elsewhere').
  it('a_takeover_in_flight_requests_nothing_until_it_lands', async () => {
    call.set('elsewhere');
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);
    expect(playHere()).toBeTruthy();
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('claiming'); });
    await settle();
    expect(playHere()?.getAttribute('aria-busy')).toBe('true');
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('speaker'); });
    await settle();
    expect(playHere()).toBeNull();

    expect(preload).toHaveBeenCalledTimes(1);
  });
});
