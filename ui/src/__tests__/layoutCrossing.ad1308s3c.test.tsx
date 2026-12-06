/* AD-1308 S3c M3a (6.11-1) and M4a (6.11-2, 6.11-3): the real navigation band, the real quarters, the real hearing block and the
 * real Bridge. A legacy size larger than the window migrates to the versioned key, the band publishes its rect, and the room
 * starts below the band (S3c-D5); a hearing block at the bottom ends the Bridge's column above it (F68), and one at the top
 * left opens the Navigate list below it (F71). The stores and the components are real; the quarters' heavy children are
 * stubbed as AgentProfilePanel.size.ad1308s3c.test.tsx stubs them, and the only geometry stub is the rects of the band, the block
 * and the Bridge's header, scoped by data-testid as HearingStatus.inset.ad1308s2b.test.tsx does. The camera is F32's. Every
 * case puts back the stub, the stores (the store, the lessons store, the hearing, camera and screen stores), the window size,
 * localStorage and every producer. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { startHearingLink } from '../audio/hearingLink';
import { BridgePanel } from '../components/BridgePanel';
import CameraLiveIndicator from '../components/perception/CameraLiveIndicator';
import HearingStatus from '../components/perception/HearingStatus';
import { AgentProfilePanel } from '../components/profile/AgentProfilePanel';
import { ShipNav } from '../components/shell/ShipNav';
import { INSET_PRODUCERS, getInsets, publishInset, type IndicatorRect } from '../components/ui/indicatorInset';
import { useCameraStore } from '../store/useCameraStore';
import { resetHearingStoreForTests } from '../store/useHearingStore';
import { resetLessonsStoreForTests } from '../store/useLessonsStore';
import { useScreenStore } from '../store/useScreenStore';
import type { Agent } from '../store/types';
import { useStore, type AD791aChatThreadView } from '../store/useStore';
import { fixtures, installRoutes } from './helpers/ad1378Routes';

vi.mock('../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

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

describe('the hearing block and what it clears (AD-1308 S3c-D9, S3c-D10)', () => {
  const STATE = 'GET /api/hearing/state';
  let stubbed: Record<string, IndicatorRect> = {};

  beforeEach(() => {
    stubbed = {};
    resetHearingStoreForTests();
    useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
    useScreenStore.setState({ active: false });
    vi.mocked(startHearingLink).mockReset().mockReturnValue(vi.fn());
    // This describe's rects, by data-testid, in place of the band-only stub of the hooks above (the fallback is jsdom's zero rect).
    rectSpy?.mockImplementation(function (this: HTMLElement) {
      const rect = stubbed[this.getAttribute('data-testid') ?? ''];
      return rect
        ? { ...rect, x: rect.left, y: rect.top, width: rect.right - rect.left, height: rect.bottom - rect.top, toJSON: () => ({}) } as DOMRect
        : Element.prototype.getBoundingClientRect.call(this);
    });
  });

  afterEach(() => {
    cleanup();
    resetHearingStoreForTests();
    useCameraStore.setState(useCameraStore.getInitialState(), true);
    useScreenStore.setState(useScreenStore.getInitialState(), true);
  });

  it('6.11-2 the real hearing block in bl and the real Bridge: the Bridge\'s column (scroll area and SHUTDOWN footer) ends above the block', async () => {
    setViewport(390, 844);
    const block: IndicatorRect = { top: 700, bottom: 836, left: 8, right: 382 };
    stubbed = { 'hearing-status': block, 'bridge-header': { top: 0, bottom: 48, left: 10, right: 390 } };
    useCameraStore.setState({ indicatorCorner: 'bl' });
    installRoutes({ [STATE]: { body: fixtures.hearingState } });

    render(<><BridgePanel open={true} onClose={() => {}} /><HearingStatus /></>);
    const scroll = screen.getByTestId('bridge-scroll');
    const panel = screen.getByTestId('bridge-panel');
    expect(getInsets().hearing).toBeUndefined();
    expect(panel.style.paddingBottom).toBe('0px');

    const region = await screen.findByTestId('hearing-status');
    expect(region).toHaveAttribute('data-corner', 'bl');
    expect(getInsets().hearing).toEqual({ edge: 'bottom', rect: block });
    expect(panel.style.paddingBottom).toBe(`${844 - (block.top - 8)}px`);
    expect(panel.style.paddingBottom).toBe('152px');
    expect(scroll.style.marginBottom).toBe('');
    expect(scroll.style.marginTop).toBe('0px');
  });

  it('6.11-3 the real hearing block in tl and the real ShipNav below 900 px: the open list starts below the block', async () => {
    setViewport(390, 844);
    const nav: IndicatorRect = { top: 12, bottom: 36, left: 12, right: 330 };
    const block: IndicatorRect = { top: 44, bottom: 166, left: 8, right: 166 };
    stubbed = { 'ship-nav': nav, 'hearing-status': block };
    useCameraStore.setState({ indicatorCorner: 'tl' });
    installRoutes({ [STATE]: { body: fixtures.hearingState } });

    render(<><ShipNav /><HearingStatus /></>);
    const region = await screen.findByTestId('hearing-status');
    expect(region).toHaveAttribute('data-corner', 'tl');
    expect(getInsets().hearing).toEqual({ edge: 'top', rect: block });

    const navigation = screen.getByTestId('ship-nav');
    fireEvent.click(within(navigation).getByRole('button', { name: 'Navigate' }));
    const list = navigation.querySelector('ul');
    expect(list).not.toBeNull();
    const shift = block.bottom + 8 - (nav.bottom + 4);
    expect(shift).toBe(134);
    expect(list?.style.top).toBe(`calc(100% + ${4 + shift}px)`);
    // In the window the list starts 8 px below the block.
    expect(nav.bottom + 4 + shift).toBe(block.bottom + 8);
  });

  it('6.11-4 F32 branch: the real CameraLiveIndicator live in tr, the real hearing block and the quarters: the room starts below the lowest of band, camera and hearing', async () => {
    const camera: IndicatorRect = { top: 44, bottom: 72, left: 1110, right: 1432 };
    const screenLive: IndicatorRect = { top: 80, bottom: 108, left: 1190, right: 1432 };
    const block: IndicatorRect = { top: 116, bottom: 238, left: 1058, right: 1432 };
    stubbed = { 'ship-nav': BAND, 'camera-live-indicator': camera, 'screen-live-indicator': screenLive, 'hearing-status': block };
    localStorage.setItem(LEGACY, '{"w":2400,"h":1600}');
    useCameraStore.setState({ active: true, indicatorCorner: 'tr' });
    useScreenStore.setState({ active: true });
    // The quarters' reads keep this file's fetch stub; only the hearing state is routed.
    const quartersFetch = globalThis.fetch;
    installRoutes({ [STATE]: { body: fixtures.hearingState } });
    const routedFetch = globalThis.fetch;
    vi.stubGlobal('fetch', (input: RequestInfo | URL, init?: RequestInit) => (
      String(input).startsWith('/api/hearing/') ? routedFetch(input, init) : quartersFetch(input, init)
    ));

    const { container } = render(<><AgentProfilePanel /><ShipNav /><CameraLiveIndicator /><HearingStatus /></>);
    const panel = container.firstElementChild as HTMLElement;
    const region = await screen.findByTestId('hearing-status');
    expect(region).toHaveAttribute('data-corner', 'tr');
    // The real stack matches the stubbed rects: CAMERA LIVE at 44, SCREEN LIVE at 80 and the block at 116.
    expect(screen.getByTestId('camera-live-indicator')).toHaveStyle({ top: '44px' });
    expect(screen.getByTestId('screen-live-indicator')).toHaveStyle({ top: '80px' });
    expect(region).toHaveStyle({ top: '116px' });
    expect(getInsets()).toEqual({
      band: { edge: 'top', rect: BAND },
      camera: { edge: 'top', rect: { top: 44, bottom: 108, left: 1110, right: 1432 } },
      hearing: { edge: 'top', rect: block },
    });
    // The block is the lowest of the three: the room starts 8 px below it.
    expect(panel.style.width).toBe('1440px');
    expect(panel.style.top).toBe(`${block.bottom + 8}px`);
    expect(panel.style.height).toBe(`${1000 - (block.bottom + 8)}px`);

    // Without the block the camera indicators are the lowest.
    act(() => resetHearingStoreForTests());
    expect(screen.queryByTestId('hearing-status')).toBeNull();
    expect(getInsets().hearing).toBeUndefined();
    expect(panel.style.top).toBe(`${screenLive.bottom + 8}px`);

    // Without them the band is.
    act(() => { useCameraStore.setState({ active: false }); useScreenStore.setState({ active: false }); });
    expect(getInsets().camera).toBeUndefined();
    expect(panel.style.top).toBe(`${BAND.bottom + 8}px`);
    expect(panel.style.height).toBe(`${1000 - (BAND.bottom + 8)}px`);
  });
});
