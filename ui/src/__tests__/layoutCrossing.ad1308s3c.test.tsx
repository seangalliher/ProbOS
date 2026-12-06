/* AD-1308 S3c M3a (6.11-1): the real navigation band and the real quarters. A legacy size larger than the window migrates to the
 * versioned key, the band publishes its rect, and the room starts below the band (S3c-D5). The stores and both components are
 * real; the quarters' heavy children are stubbed as AgentProfilePanel.size.ad1308s3c.test.tsx stubs them, and the only
 * geometry stub is the band's rect, scoped by data-testid as HearingStatus.inset.ad1308s2b.test.tsx does. The rest of the
 * crossing (the hearing block with the Bridge and the list, the camera) is M4's. Every case puts back the stub, the stores
 * (the store and the lessons store), the window size, localStorage and every producer. */
import { cleanup, render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { AgentProfilePanel } from '../components/profile/AgentProfilePanel';
import { ShipNav } from '../components/shell/ShipNav';
import { INSET_PRODUCERS, getInsets, publishInset, type IndicatorRect } from '../components/ui/indicatorInset';
import { resetLessonsStoreForTests } from '../store/useLessonsStore';
import type { Agent } from '../store/types';
import { useStore, type AD791aChatThreadView } from '../store/useStore';

vi.mock('@react-three/fiber', () => ({
  useFrame: () => {},
  Canvas: ({ children }: { children?: ReactNode }) => <div data-testid="canvas">{children}</div>,
}));
vi.mock('@react-three/drei', () => ({ OrbitControls: () => null }));
vi.mock('../components/profile/CrewVRM', () => ({
  CrewVRM: () => <div data-testid="crew-vrm" />,
  applyRestingExpressionMultiMesh: () => 0,
}));
vi.mock('../components/profile/ParametricAvatar', () => ({
  ParametricAvatar: () => <div data-testid="parametric-avatar" />,
}));
vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  onSpeechEvent: () => () => {},
  speakResponse: vi.fn(),
  stripMarkdownForSpeech: (s: string) => s,
}));
vi.mock('../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => false,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));
vi.mock('../components/profile/ProfileChatTab', () => ({
  ProfileChatTab: () => <div data-testid="profile-chat-tab" />,
}));

const HOST = 'agent-counselor';
const PEER = 'agent-yeoman';
const VERSIONED = 'probos.room.size.v1';
const LEGACY = 'hxi_profile_panel_size';
const BAND: IndicatorRect = { top: 12, bottom: 36, left: 12, right: 640 };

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
let rectSpy: ReturnType<typeof vi.spyOn> | undefined;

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

beforeEach(() => {
  originalState = useStore.getState();
  originalWidth = Object.getOwnPropertyDescriptor(window, 'innerWidth');
  originalHeight = Object.getOwnPropertyDescriptor(window, 'innerHeight');
  storageBefore = snapshotStorage();
  localStorage.clear();
  setViewport(1440, 1000);
  stubFetch();
  resetLessonsStoreForTests();
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
  useStore.setState({
    connected: true, liveGeneration: null, liveRepairEpoch: 0,
    activeProfileAgent: HOST, activeProfileThreadId: 'g1',
    agents: new Map([[HOST, agent(HOST, 'counselor', 'Ezri', 'medical')], [PEER, agent(PEER, 'yeoman', 'Yeo', 'bridge')]]),
    chatThreads: new Map([['g1', groupThread()]]),
    profilePanelPos: { x: 100, y: 100 }, poolToGroup: { medical: 'medical' },
    agentConversations: new Map(),
    notificationNavigation: {
      requestId: Symbol('crossing'), generation: null,
      destination: { hostId: HOST, threadId: 'g1', parentId: 'parent', updated: false },
    },
  });
  const original = HTMLElement.prototype.getBoundingClientRect;
  rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    return this.getAttribute('data-testid') === 'ship-nav'
      ? { ...BAND, x: BAND.left, y: BAND.top, width: BAND.right - BAND.left, height: BAND.bottom - BAND.top, toJSON: () => ({}) } as DOMRect
      : original.call(this);
  });
});

afterEach(() => {
  cleanup();
  rectSpy?.mockRestore();
  rectSpy = undefined;
  vi.unstubAllGlobals();
  useStore.setState(originalState, true);
  resetLessonsStoreForTests();
  restoreViewport('innerWidth', originalWidth);
  restoreViewport('innerHeight', originalHeight);
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe('the layout crossing (AD-1308 S3c)', () => {
  it('6.11-1 an oversized legacy size, the real ShipNav and the real quarters: the size migrates, the band publishes, and the room starts below the band', () => {
    localStorage.setItem(LEGACY, '{"w":2400,"h":1600}');
    expect(localStorage.getItem(VERSIONED)).toBeNull();

    const { container } = render(<><AgentProfilePanel /><ShipNav /></>);
    const panel = container.firstElementChild as HTMLElement;
    expect(panel).toContainElement(screen.getByTestId('profile-chat-tab'));

    expect(getInsets().band).toEqual({ edge: 'top', rect: BAND });
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":2400,"h":1600}');
    expect(localStorage.getItem(LEGACY)).toBe('{"w":2400,"h":1600}');
    expect(panel.style.left).toBe('0px');
    expect(panel.style.width).toBe('1440px');
    expect(panel.style.top).toBe(`${BAND.bottom + 8}px`);
    expect(panel.style.height).toBe(`${1000 - (BAND.bottom + 8)}px`);
  });
});
