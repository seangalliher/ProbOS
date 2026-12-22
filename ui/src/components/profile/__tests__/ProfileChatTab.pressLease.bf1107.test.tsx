/** BF-1107 (#2034 F254): a profile's press-to-talk on the local speech engine holds a speech-arbiter lease while its
 *  capture runs. The main chat's hands-free capture and the wake-word loop yield to it, its grant preempts a
 *  conversation's lease, and a browser press-to-talk preempts it and ends it.
 *
 *  Real ProfileChatTab, IntentSurface (L1), conversation controller, speech arbiter, speechInput and wake-word loop.
 *  Doubles at the edges: the network, the browser's recognizer (a fake class), the speech-to-text hub (one job per
 *  armed capture, delivered to the listeners of that capture's scope, as in ProfileChatTab.pressStop.bf1025s2a.test.tsx,
 *  without its worker states), the voice-activity tap, the meeting view and the workspace rail. L1 also replaces the
 *  wake-word loop's start and stop and the intent sound with no-ops, as IntentSurface.audioRender.test.tsx does.
 */
import { act, cleanup, fireEvent, render, screen, type RenderResult } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

type CaptureScope = symbol | undefined;

/** The speech-to-text hub. `undefined` is the legacy scope (a conversation's open mic); a symbol is a scoped capture's:
 *  the main chat's is described 'main chat wake-word STT', a profile press capture's has no description. */
const stt = vi.hoisted(() => {
  const captures = new Map<CaptureScope, string[]>();
  const registrations = new Set<{ scope: CaptureScope; listener: (text: string) => void }>();
  const flags = { throwOnScopedArm: false };
  return {
    captures,
    flags,
    arm(scope?: symbol): () => void {
      if (scope !== undefined && flags.throwOnScopedArm) throw new Error('scoped arm refused');
      if (!captures.has(scope)) captures.set(scope, []);
      const jobs = captures.get(scope);
      return () => { if (captures.get(scope) === jobs) captures.delete(scope); };
    },
    disarm(): void {
      captures.delete(undefined);
    },
    listen(listener: (text: string) => void, scope?: symbol): () => void {
      const registration = { scope, listener };
      registrations.add(registration);
      return () => { registrations.delete(registration); };
    },
    heard(text: string): void {
      for (const jobs of captures.values()) jobs.push(text);
    },
    transcribe(): void {
      for (const [scope, jobs] of [...captures]) {
        for (const text of jobs.splice(0)) {
          for (const registration of [...registrations]) {
            if (registration.scope === scope && registrations.has(registration)) registration.listener(text);
          }
        }
      }
    },
    reset(): void {
      captures.clear();
      registrations.clear();
      flags.throwOnScopedArm = false;
    },
  };
});

vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: (scope?: symbol) => stt.arm(scope),
  disarmTransformersStt: () => stt.disarm(),
  onTransformersTranscript: (listener: (text: string) => void, scope?: symbol) => stt.listen(listener, scope),
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/voiceActivity')>()),
  subscribePcm: () => () => {},
}));

vi.mock('../MeetingView', () => ({
  MeetingView: () => <div data-testid="meeting-view-stub" />,
}));

vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { IntentSurface } from '../../IntentSurface';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../store/useSettingsStore';
import type { Agent } from '../../../store/types';
import * as wakeWord from '../../../audio/wakeWord';
import { soundEngine } from '../../../audio/soundEngine';
import { startListening, stopListening, type ListeningHandle } from '../../../audio/speechInput';
import {
  armConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import {
  currentHolder,
  PRIORITY_CONVERSATION,
  PRIORITY_LOCAL_PRESS_TO_TALK,
  PRIORITY_PRESS_TO_TALK,
  PRIORITY_WAKE_WORD,
  _resetForTests as resetMicArbiter,
} from '../../../audio/speechRecognitionArbiter';

const AGENT_ID = 'audio-host';
const PEER_ID = 'audio-peer';
const DM = 'dm';
const MAIN_CHAT_SCOPE = 'main chat wake-word STT';
const PAUSED_LINE = 'Hands-free listening paused: press-to-talk has the microphone.';
const LOCAL_PRESS = { holder: 'press_to_talk', priority: PRIORITY_LOCAL_PRESS_TO_TALK };
const BROWSER_PRESS = { holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK };
const WAKE = { holder: 'wake_word', priority: PRIORITY_WAKE_WORD };
const CONVERSATION = { holder: 'conversation', priority: PRIORITY_CONVERSATION };
const OFFLINE_STT_SNAPSHOT = {
  config: { cognitive: { offline_stt_enabled: true } }, secret_present: {},
  sections: [], domain_counts: {}, domain_order: [], section_count: 0,
  config_path: '', uptime_seconds: 0, csrf_token: '',
} as unknown as ConfigSnapshot;

interface FakeRecognizer {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: unknown) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  onspeechend: (() => void) | null;
  start: ReturnType<typeof vi.fn>;
  abort: ReturnType<typeof vi.fn>;
  stop: ReturnType<typeof vi.fn>;
}

const recognizers: FakeRecognizer[] = [];

let snapshotBefore: ConfigSnapshot | null;
let scrollIntoViewBefore: PropertyDescriptor | undefined;

function response(body: Record<string, unknown>): Response {
  return { ok: true, status: 200, json: () => Promise.resolve(body) } as Response;
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id,
    agentType: 'crew',
    callsign,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: true,
    position: [0, 0, 0],
    department: 'science',
  } as Agent;
}

function resetStore(): void {
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    activeThreadId: null,
    agents: new Map(),
    agentConversations: new Map(),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    threadMessages: new Map(),
    artifactsByThread: new Map(),
    selectedArtifactId: null,
    meetingChatVisible: true,
    callAudioEnabled: true,
    typingAgent: null,
    voiceEnabled: false,
    wakeWordEnabled: false,
    chatDrafts: {},
  });
}

/** The lead's 1:1 chat in press-to-talk mode, speech output off; `wakeWord` turns wake-word mode on. */
function seed(opts: { wakeWord?: boolean } = {}): void {
  localStorage.setItem(`hxi_chat_tts_${AGENT_ID}`, '0');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([
      [AGENT_ID, mkAgent(AGENT_ID, 'Host')],
      [PEER_ID, mkAgent(PEER_ID, 'Peer')],
    ]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, DM]]),
    chatThreads: new Map<string, AD791aChatThreadView>([[DM, {
      id: DM, title: DM, participants: ['captain', AGENT_ID], created_at: 1, last_active_at: 1, metadata: { is_default: true },
    }]]),
    threadMessages: new Map([[DM, []]]),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: false,
    wakeWordEnabled: opts.wakeWord === true,
  });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

async function settle(): Promise<void> {
  await act(async () => { await flush(); });
}

/** The profile's chat, with the main chat beside it when `withMainChat`; startup settled. */
async function renderView(withMainChat: boolean): Promise<RenderResult> {
  let view!: RenderResult;
  await act(async () => {
    view = render(withMainChat
      ? <><IntentSurface /><ProfileChatTab agentId={AGENT_ID} threadId={DM} /></>
      : <ProfileChatTab agentId={AGENT_ID} threadId={DM} />);
    await flush();
  });
  await settle();
  return view;
}

function micButton(): HTMLButtonElement {
  return screen.getByTestId('mic-indicator').closest('button') as HTMLButtonElement;
}

function pressMic(): void {
  fireEvent.click(micButton());
}

async function transcribe(): Promise<void> {
  await act(async () => { stt.transcribe(); await flush(); });
}

function postsTo(url: string): Array<Record<string, unknown>> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>);
}

const profileArmed = (): boolean =>
  [...stt.captures.keys()].some((scope) => typeof scope === 'symbol' && scope.description === undefined);
const mainArmed = (): boolean =>
  [...stt.captures.keys()].some((scope) => typeof scope === 'symbol' && scope.description === MAIN_CHAT_SCOPE);
const legacyArmed = (): boolean => stt.captures.has(undefined);
const pausedLine = (): string | null => screen.queryByTestId('stt-main-chat-yielded')?.textContent ?? null;
const micLabel = (): string | null => micButton().getAttribute('aria-label');

beforeEach(() => {
  stt.reset();
  recognizers.length = 0;
  wakeWord._resetForTests();
  stopListening();
  resetMicArbiter();
  _resetConversationControllerForTests();
  localStorage.clear();
  resetStore();
  snapshotBefore = useSettingsStore.getState().snapshot;
  // Every POST is answered at once. The voice health answer makes the profile's press capture a local one.
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return Promise.resolve(response({
        primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(response({ memories: [] }));
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return Promise.resolve(response({ thread_id: threadId, messages: [] }));
    }
    if (url === `/api/agent/${AGENT_ID}/chat` && method === 'POST') return Promise.resolve(response({ response: 'Answer.' }));
    if (url === '/api/chat' && method === 'POST') return Promise.resolve(response({ response: 'Acknowledged.' }));
    return Promise.resolve(response({}));
  }));
  // A regular function, so `new` works (wakeWord.park.bf1099.test.ts:45-63).
  vi.stubGlobal('SpeechRecognition', vi.fn(function () {
    const recognizer: FakeRecognizer = {
      continuous: false,
      interimResults: false,
      lang: '',
      onresult: null,
      onerror: null,
      onend: null,
      onspeechend: null,
      start: vi.fn(),
      abort: vi.fn(),
      stop: vi.fn(),
    };
    recognizers.push(recognizer);
    return recognizer;
  }));
  scrollIntoViewBefore = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollIntoView');
  Object.defineProperty(Element.prototype, 'scrollIntoView', { configurable: true, value: vi.fn() });
  vi.useFakeTimers();
});

afterEach(() => {
  // Runs after a failed assertion too: the views, the loop, the live recognition, the arm and every lease go here.
  cleanup();
  if (scrollIntoViewBefore) Object.defineProperty(Element.prototype, 'scrollIntoView', scrollIntoViewBefore);
  else Reflect.deleteProperty(Element.prototype, 'scrollIntoView');
  wakeWord._resetForTests();
  stopListening();
  _resetConversationControllerForTests();
  resetMicArbiter();
  vi.restoreAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  resetStore();
  useSettingsStore.setState({ snapshot: snapshotBefore });
});

describe('BF-1107 a profile press-to-talk on the local engine holds a speech-arbiter lease', () => {
  it('L1 while a profile press-to-talk listens the main chat pauses its hands-free capture, and only the profile hears', async () => {
    useSettingsStore.setState({ snapshot: OFFLINE_STT_SNAPSHOT });
    vi.spyOn(wakeWord, 'startWakeWordLoop').mockResolvedValue(undefined);
    vi.spyOn(wakeWord, 'stopWakeWordLoop').mockImplementation(() => {});
    vi.spyOn(soundEngine, 'playIntentRouting').mockImplementation(() => {});
    seed({ wakeWord: true });
    await renderView(true);
    // Premise: the main chat's hands-free capture is armed, no holder has the microphone, no pause line.
    expect({ main: mainArmed(), profile: profileArmed(), holder: currentHolder(), paused: pausedLine() })
      .toEqual({ main: true, profile: false, holder: null, paused: null });

    pressMic();
    await settle();
    // Premise: the press armed the profile's local capture.
    expect(profileArmed()).toBe(true);
    // On the base: no holder.
    expect(currentHolder()).toEqual(LOCAL_PRESS);
    expect({ main: mainArmed(), paused: pausedLine() }).toEqual({ main: false, paused: PAUSED_LINE });

    stt.heard('Status report.');
    await transcribe();
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(postsTo(`/api/agent/${AGENT_ID}/chat`)
      .filter((body) => body.system_trigger !== true)
      .map((body) => body.message)).toEqual(['Status report.']);
    expect(postsTo('/api/chat')).toEqual([]);
    // The capture ended: no holder, the main chat listens again, the line is gone.
    expect({ main: mainArmed(), holder: currentHolder(), paused: pausedLine() })
      .toEqual({ main: true, holder: null, paused: null });
  });

  it('L2 a profile press-to-talk parks the wake-word loop, and the loop listens again after the capture', async () => {
    seed();
    await renderView(false);
    await wakeWord.startWakeWordLoop(() => undefined);
    // Premise: the loop listens through one recognizer and holds the wake-word lease.
    expect({ state: wakeWord.getWakeWordState(), recognizers: recognizers.length, holder: currentHolder() })
      .toEqual({ state: 'fallback-armed', recognizers: 1, holder: WAKE });

    pressMic();
    await settle();
    expect(profileArmed()).toBe(true);
    // On the base: still fallback-armed.
    expect(wakeWord.getWakeWordState()).toBe('fallback-parked');
    expect(wakeWord._getStateDetail()).toMatchObject({ heldBy: 'press_to_talk' });
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);

    stt.heard('Status report.');
    await transcribe();
    // After the capture: the loop re-armed on a new recognizer and holds the wake-word lease again.
    expect({
      state: wakeWord.getWakeWordState(),
      recognizers: recognizers.length,
      started: recognizers[1]?.start.mock.calls.length ?? 0,
      holder: currentHolder(),
    }).toEqual({ state: 'fallback-armed', recognizers: 2, started: 1, holder: WAKE });
  });

  it('L3 a profile press-to-talk preempts a conversation that holds the microphone', async () => {
    seed();
    await renderView(false);
    let dispose: () => void = () => undefined;
    act(() => { dispose = armConversationMode({ agentId: PEER_ID }); });
    try {
      // Premise: the conversation listens on the legacy capture and holds its lease.
      expect({ state: getConversationState(), holder: currentHolder(), legacy: legacyArmed() })
        .toEqual({ state: 'listening', holder: CONVERSATION, legacy: true });

      pressMic();
      await settle();
      expect(profileArmed()).toBe(true);
      // On the base: the conversation still listens and holds its lease.
      expect({ state: getConversationState(), holder: currentHolder(), legacy: legacyArmed() })
        .toEqual({ state: 'inactive', holder: LOCAL_PRESS, legacy: false });
    } finally {
      dispose();
    }
  });

  it('L4 a browser press-to-talk ends a profile press-to-talk that holds the microphone, visibly', async () => {
    seed();
    await renderView(false);
    pressMic();
    await settle();
    // Premise: the local capture is armed and its button shows it.
    expect({ profile: profileArmed(), label: micLabel() }).toEqual({ profile: true, label: 'Stop listening' });
    const info = vi.spyOn(console, 'info').mockImplementation(() => undefined);
    const handles: ListeningHandle[] = [];
    try {
      // The main chat's microphone button (IntentSurface.tsx) calls this with press-to-talk priority.
      act(() => { handles.push(startListening(() => undefined)); });
      // Premise: the browser press-to-talk holds the microphone and its recognizer started.
      expect(currentHolder()).toEqual(BROWSER_PRESS);
      expect(recognizers).toHaveLength(1);
      expect(recognizers[0].start).toHaveBeenCalledTimes(1);
      await settle();
      // On the base: the local capture is still armed and its button still says Stop listening.
      expect({ profile: profileArmed(), label: micLabel() }).toEqual({ profile: false, label: 'Voice input' });
      expect(info.mock.calls.some((args) => String(args[0])
        === `BF-1107: profile press-to-talk for agent ${AGENT_ID} ended: press_to_talk took the microphone`)).toBe(true);
    } finally {
      for (const handle of handles) handle.cancel();
    }
  });

  it.each(['second press', 'unmount'] as const)('L5 a profile press-to-talk releases its lease on a %s', async (how) => {
    seed();
    const view = await renderView(false);
    pressMic();
    await settle();
    // Premise: the capture is armed. On the base no lease is ever held: this case is a guard.
    expect(profileArmed()).toBe(true);
    if (how === 'second press') pressMic();
    else view.unmount();
    await settle();
    expect({ profile: profileArmed(), holder: currentHolder() }).toEqual({ profile: false, holder: null });
  });

  it('L6 a profile press-to-talk whose capture cannot start holds no lease and says so', async () => {
    seed();
    await renderView(false);
    stt.flags.throwOnScopedArm = true;
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    pressMic();
    await settle();
    expect(warn).toHaveBeenCalledWith(
      'Profile local speech capture could not start; capture stopped and press-to-talk remains available.',
    );
    expect({ profile: profileArmed(), holder: currentHolder(), label: micLabel() })
      .toEqual({ profile: false, holder: null, label: 'Voice input' });
  });

  it.each(['still capturing', 'ended first'] as const)(
    'L7 a profile press-to-talk made while a browser press-to-talk holds the microphone queues its lease [%s]',
    async (order) => {
      seed();
      await renderView(false);
      const handles: ListeningHandle[] = [];
      try {
        act(() => { handles.push(startListening(() => undefined)); });
        // Premise: the browser press-to-talk holds the microphone.
        expect(currentHolder()).toEqual(BROWSER_PRESS);
        pressMic();
        await settle();
        // The capture starts at once; its lease waits behind the browser press-to-talk.
        expect({ profile: profileArmed(), holder: currentHolder() }).toEqual({ profile: true, holder: BROWSER_PRESS });
        if (order === 'ended first') {
          pressMic();
          await settle();
          expect(profileArmed()).toBe(false);
        }
        act(() => { handles[0].cancel(); });
        await settle();
        // On the base ('still capturing'): no holder.
        expect(currentHolder()).toEqual(order === 'still capturing' ? LOCAL_PRESS : null);
        if (order === 'still capturing') {
          stt.heard('Status report.');
          await transcribe();
          expect(currentHolder()).toBeNull();
        }
      } finally {
        for (const handle of handles) handle.cancel();
      }
    },
  );

  it('L8 a console whose info throws during the preemption report does not stop the browser press-to-talk', async () => {
    seed();
    await renderView(false);
    pressMic();
    await settle();
    // Premise: the local capture is armed and its button shows it.
    expect({ profile: profileArmed(), label: micLabel() }).toEqual({ profile: true, label: 'Stop listening' });
    // Only the preemption report throws, so no other line this case reaches can fail because of it.
    const info = vi.spyOn(console, 'info').mockImplementation((...args: unknown[]) => {
      if (String(args[0]).startsWith('BF-1107: ')) throw new Error('console refused');
    });
    let thrown: unknown = null;
    try {
      // The main chat's microphone button (IntentSurface.tsx) calls this with press-to-talk priority.
      act(() => {
        try { startListening(() => undefined); } catch (err) { thrown = err; }
      });
      // On the base: no lease, so nothing is preempted and no report runs (reported 0).
      expect({
        thrown,
        holder: currentHolder(),
        started: recognizers[0]?.start.mock.calls.length ?? 0,
        reported: info.mock.calls.filter((args) => String(args[0]).startsWith('BF-1107: ')).length,
      }).toEqual({ thrown: null, holder: BROWSER_PRESS, started: 1, reported: 1 });
    } finally {
      stopListening();
    }
  });
});
