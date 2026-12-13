/* AD-1308 S3c, 6.2: the crew member's quarters keep their size under the versioned key (S3c-D2, S3c-D3). The real panel and
 * the real store, with the heavy children stubbed and the room opened as a group surface, as the #1373 geometry cases of
 * AgentProfilePanel.threadKeyed.test.tsx do. jsdom proves the keys and the rendered size; a real reload is the browser
 * spec's L2 (M5). */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { resetPresentation } from '../../../layout/presentationState';
import type { Agent } from '../../../store/types';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { AgentProfilePanel } from '../AgentProfilePanel';

vi.mock('@react-three/fiber', () => ({
  useFrame: () => {},
  Canvas: ({ children }: { children?: ReactNode }) => <div data-testid="canvas">{children}</div>,
}));
vi.mock('@react-three/drei', () => ({ OrbitControls: () => null }));
vi.mock('../CrewVRM', () => ({
  CrewVRM: () => <div data-testid="crew-vrm" />,
  applyRestingExpressionMultiMesh: () => 0,
}));
vi.mock('../ParametricAvatar', () => ({
  ParametricAvatar: () => <div data-testid="parametric-avatar" />,
}));
vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  onSpeechEvent: () => () => {},
  speakResponse: vi.fn(),
  stripMarkdownForSpeech: (s: string) => s,
}));
vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => false,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));
vi.mock('../ProfileChatTab', () => ({
  ProfileChatTab: () => <div data-testid="profile-chat-tab" />,
}));

// A call-through: the real onPresentationReset still subscribes, and each subscribe and each unsubscribe it hands out is counted.
const resetListening = vi.hoisted(() => ({ subscribed: 0, unsubscribed: 0 }));
vi.mock('../../../layout/presentationState', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../layout/presentationState')>();
  return {
    ...actual,
    onPresentationReset: (listener: () => void): (() => void) => {
      resetListening.subscribed += 1;
      const off = actual.onPresentationReset(listener);
      return () => { resetListening.unsubscribed += 1; off(); };
    },
  };
});

const HOST = 'agent-counselor';
const PEER = 'agent-yeoman';
const VERSIONED = 'probos.room.size.v1';
const LEGACY = 'hxi_profile_panel_size';

function agent(id: string, agentType: string, callsign: string, pool: string): Agent {
  return {
    id, agentType, callsign, displayName: callsign, pool, state: 'active', tier: 'domain',
    confidence: 0.7, trust: 0.7, isCrew: true, position: [0, 0, 0],
  };
}

function groupThread(): AD791aChatThreadView {
  return { id: 'g1', title: '', participants: ['captain', HOST, PEER], metadata: {}, created_at: 0, last_active_at: 0 };
}

function stubFetch(): void {
  vi.stubGlobal('fetch', vi.fn((url: unknown) => {
    const path = String(url);
    let body: unknown = {};
    if (path === '/api/wardroom/dms') body = [];
    else if (path === '/api/config/avatars-enabled') body = { enabled: false };
    else if (path.endsWith('/profile')) {
      body = {
        id: HOST, agentType: 'counselor', callsign: 'Ezri', isCrew: true, department: 'medical', displayName: 'Ezri',
        rank: 'ensign', agencyLevel: 'reactive', state: 'active', tier: 'domain', pool: 'medical',
        trust: 0.7, confidence: 0.7, trustHistory: [], personality: {},
        specialization: [], hebbianConnections: [], memoryCount: 0, uptime: 0, proactiveCooldown: null,
      };
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
  }));
}

let originalState: ReturnType<typeof useStore.getState>;
let originalWidth: PropertyDescriptor | undefined;
let originalHeight: PropertyDescriptor | undefined;
let storageBefore: Array<[string, string]>;
let seenAtFirstRender: string | null | undefined;

function setViewport(width: number, height: number): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
  Object.defineProperty(window, 'innerHeight', { configurable: true, value: height });
}

function restoreViewport(name: 'innerWidth' | 'innerHeight', original: PropertyDescriptor | undefined): void {
  if (original) Object.defineProperty(window, name, original);
  else delete (window as unknown as Record<string, unknown>)[name];
}

/** Every entry, enumerated with `length` and `key(i)` (F70). */
function snapshotStorage(): Array<[string, string]> {
  const found: Array<[string, string]> = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key !== null) found.push([key, localStorage.getItem(key) ?? '']);
  }
  return found;
}

/** Replaces the whole storage with the named items. */
function seed(items: { versioned?: string; legacy?: string }): void {
  localStorage.clear();
  if (items.versioned !== undefined) localStorage.setItem(VERSIONED, items.versioned);
  if (items.legacy !== undefined) localStorage.setItem(LEGACY, items.legacy);
}

/** Rendered after the panel: it runs once the panel's first render has finished and before any effect has. */
function FirstRenderProbe(): null {
  if (seenAtFirstRender === undefined) seenAtFirstRender = localStorage.getItem(VERSIONED);
  return null;
}

function mountQuarters(sibling: ReactNode = null): HTMLElement {
  const { container } = render(<><AgentProfilePanel />{sibling}</>);
  expect(screen.getByTestId('profile-chat-tab')).toBeVisible();
  return container.firstElementChild as HTMLElement;
}

function dimensions(panel: HTMLElement): { w: number; h: number } {
  return { w: Number.parseFloat(panel.style.width), h: Number.parseFloat(panel.style.height) };
}

/** Presses the resize handle with the pointer at `from`, then moves it to `to` and lets go. */
function dragResize(from: { x: number; y: number }, to: { x: number; y: number }): void {
  fireEvent.mouseDown(screen.getByLabelText('Resize panel'), { clientX: from.x, clientY: from.y });
  fireEvent.mouseMove(window, { clientX: to.x, clientY: to.y });
  fireEvent.mouseUp(window);
}

beforeEach(() => {
  originalState = useStore.getState();
  originalWidth = Object.getOwnPropertyDescriptor(window, 'innerWidth');
  originalHeight = Object.getOwnPropertyDescriptor(window, 'innerHeight');
  storageBefore = snapshotStorage();
  localStorage.clear();
  seenAtFirstRender = undefined;
  setViewport(1440, 1000);
  stubFetch();
  useStore.setState({
    connected: true, liveGeneration: null, liveRepairEpoch: 0,
    activeProfileAgent: HOST, activeProfileThreadId: 'g1',
    agents: new Map([[HOST, agent(HOST, 'counselor', 'Ezri', 'medical')], [PEER, agent(PEER, 'yeoman', 'Yeo', 'bridge')]]),
    chatThreads: new Map([['g1', groupThread()]]),
    profilePanelPos: { x: 100, y: 100 }, poolToGroup: { medical: 'medical' },
    agentConversations: new Map(),
    notificationNavigation: {
      requestId: Symbol('size'), generation: null,
      destination: { hostId: HOST, threadId: 'g1', parentId: 'parent', updated: false },
    },
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useStore.setState(originalState, true);
  restoreViewport('innerWidth', originalWidth);
  restoreViewport('innerHeight', originalHeight);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe('AD-1308 S3c: the quarters keep their size under the versioned key', () => {
  it('a legacy-only size is restored and migrated on mount; the legacy key keeps its value', () => {
    seed({ legacy: '{"w":520,"h":640}' });
    expect(localStorage.getItem(VERSIONED)).toBeNull();

    const panel = mountQuarters(<FirstRenderProbe />);

    expect(dimensions(panel)).toEqual({ w: 520, h: 640 });
    // The mount's own write also stores the versioned key, so only the read can have done it before any effect ran.
    expect(seenAtFirstRender).toBe('{"w":520,"h":640}');
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":520,"h":640}');
    expect(localStorage.getItem(LEGACY)).toBe('{"w":520,"h":640}');
  });

  it('a versioned size is restored, and a different legacy value is ignored', () => {
    seed({ versioned: '{"w":620,"h":700}', legacy: '{"w":500,"h":650}' });

    const panel = mountQuarters();

    expect(dimensions(panel)).toEqual({ w: 620, h: 700 });
    // The mount writes the size in use to both keys, so a rollback to an older build reads it too.
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":620,"h":700}');
    expect(localStorage.getItem(LEGACY)).toBe('{"w":620,"h":700}');
  });

  it('resizing writes the new size under both keys', () => {
    seed({ legacy: '{"w":420,"h":580}' });
    const panel = mountQuarters();
    expect(dimensions(panel)).toEqual({ w: 420, h: 580 });

    dragResize({ x: 520, y: 680 }, { x: 660, y: 780 });

    expect(dimensions(panel)).toEqual({ w: 560, h: 680 });
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":560,"h":680}');
    expect(localStorage.getItem(LEGACY)).toBe('{"w":560,"h":680}');
  });

  it('invalid stored values give 420x580 and the quarters mount', () => {
    const invalid: Array<[string, { versioned?: string; legacy?: string }]> = [
      ['legacy unparsable', { legacy: 'not json' }],
      ['legacy null', { legacy: 'null' }],
      ['legacy string numbers', { legacy: '{"w":"520","h":"640"}' }],
      ['legacy below the range', { legacy: '{"w":100,"h":100}' }],
      ['legacy above the range', { legacy: '{"w":9000,"h":5000}' }],
      ['legacy non-finite', { legacy: '{"w":1e400,"h":640}' }],
      ['versioned unparsable', { versioned: 'not json' }],
      ['both invalid', { versioned: '{"w":100,"h":100}', legacy: '{"w":9000,"h":5000}' }],
    ];
    for (const [label, items] of invalid) {
      seed(items);

      const panel = mountQuarters();

      expect(dimensions(panel), label).toEqual({ w: 420, h: 580 });
      cleanup();
    }
  });

  it('a resize that ends below 280x200 (a 250x300 viewport) is not stored: both keys keep the previous value', () => {
    setViewport(250, 300);
    seed({ legacy: '{"w":520,"h":640}' });
    const panel = mountQuarters();
    expect(dimensions(panel)).toEqual({ w: 250, h: 300 });
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":520,"h":640}');

    dragResize({ x: 250, y: 300 }, { x: -100, y: -100 });

    expect(localStorage.getItem(VERSIONED)).toBe('{"w":520,"h":640}');
    expect(localStorage.getItem(LEGACY)).toBe('{"w":520,"h":640}');
    // The resize did end at 250x300: the size in use follows it as soon as the window has room for more.
    act(() => { setViewport(1440, 1000); window.dispatchEvent(new Event('resize')); });
    expect(dimensions(panel)).toEqual({ w: 250, h: 300 });
  });

  it('when localStorage throws on read and on write, the quarters mount at 420x580 and resizing does not throw', () => {
    // A stored size the read can never reach: only a read that really failed gives the default.
    seed({ legacy: '{"w":520,"h":640}' });
    const sizeKeys = [VERSIONED, LEGACY];
    const readItem = Storage.prototype.getItem;
    const writeItem = Storage.prototype.setItem;
    const getItem = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(function (this: Storage, key: string) {
      if (sizeKeys.includes(key)) throw new DOMException('denied', 'SecurityError');
      return readItem.call(this, key);
    });
    const setItem = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(function (this: Storage, key: string, value: string) {
      if (sizeKeys.includes(key)) throw new DOMException('full', 'QuotaExceededError');
      writeItem.call(this, key, value);
    });

    const panel = mountQuarters();

    expect(getItem.mock.results.some((result) => result.type === 'throw')).toBe(true);
    expect(dimensions(panel)).toEqual({ w: 420, h: 580 });
    expect(() => dragResize({ x: 520, y: 680 }, { x: 660, y: 780 })).not.toThrow();
    expect(setItem.mock.results.some((result) => result.type === 'throw')).toBe(true);
    expect(dimensions(panel)).toEqual({ w: 560, h: 680 });
  });

  it('a presentation reset returns the room to its default size and writes the default', () => {
    seed({ versioned: '{"w":600,"h":700}' });
    const panel = mountQuarters();
    // Premise: the room holds a size that is not the default, and its mount stored it under both keys.
    expect(dimensions(panel)).toEqual({ w: 600, h: 700 });
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":600,"h":700}');
    expect(localStorage.getItem(LEGACY)).toBe('{"w":600,"h":700}');

    act(() => { resetPresentation(); });

    expect(dimensions(panel)).toEqual({ w: 420, h: 580 });
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":420,"h":580}');
    expect(localStorage.getItem(LEGACY)).toBe('{"w":420,"h":580}');
  });

  it('the room stops listening for a presentation reset when it unmounts', () => {
    // Answers the room's reads with a fresh real Response per call, from the same data the inherited stub serves.
    const served = fetch;
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const answer = await served(input);
      return new Response(JSON.stringify(await answer.json()), { status: 200, headers: { 'Content-Type': 'application/json' } });
    }));
    const subscribedBefore = resetListening.subscribed;
    const unsubscribedBefore = resetListening.unsubscribed;

    try {
      mountQuarters();

      // Premise: the room subscribed once and has not unsubscribed, so what follows is the unmount's doing.
      expect(resetListening.subscribed).toBe(subscribedBefore + 1);
      expect(resetListening.unsubscribed).toBe(unsubscribedBefore);

      cleanup();

      expect(resetListening.unsubscribed).toBe(unsubscribedBefore + 1);
    } finally {
      // The mount started a Lessons read; reset the Lessons data and invalidate pending reads.
      resetLessonsStoreForTests();
    }
  });
});
