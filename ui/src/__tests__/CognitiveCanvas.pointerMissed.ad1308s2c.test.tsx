/**
 * AD-1308 S2c (6.2): the prop boundary of CognitiveCanvas. The real Canvas is replaced by a stub that records its props, so these
 * cases prove that CognitiveCanvas hands onPointerMissed to it and that the path guard is fed by the wrapper's pointerdown and by
 * the document's pointer events (OrbitControls follows the pointer on the document, so a drag over a sibling panel counts). That
 * fiber calls onPointerMissed for a real empty-canvas click is proven in a real browser (ad1308s2c-canvas-miss.spec.ts).
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const canvasProps = vi.hoisted(() => ({ current: null as null | Record<string, unknown> }));
vi.mock('@react-three/fiber', () => ({
  Canvas: (props: Record<string, unknown>) => { canvasProps.current = props; return <div data-testid="r3f" />; },
  useFrame: () => {},
}));
vi.mock('@react-three/drei', () => ({
  OrbitControls: () => null,
}));
// Stub canvas child modules that import three at top-level.
vi.mock('../canvas/agents', () => ({ AgentNodes: () => null }));
vi.mock('../canvas/connections', () => ({ Connections: () => null }));
vi.mock('../canvas/clusters', () => ({ TeamClusters: () => null }));
vi.mock('../canvas/effects', () => ({ Effects: () => null }));
vi.mock('../canvas/animations', () => ({
  HeartbeatPulse: () => null,
  ConsensusFlash: () => null,
  SelfModBloom: () => null,
  RoutingPulse: () => null,
  BackgroundParticles: () => null,
  FeedbackPulse: () => null,
}));
vi.mock('../canvas/scene', () => ({
  modeGrading: () => ({ tint: '#000', exposure: 1.0 }),
}));

import { CognitiveCanvas } from '../components/CognitiveCanvas';
import { navigate } from '../navigation/navigate';
import type { Agent } from '../store/types';
import { useStore, type AD791aChatThreadView, type HXIState } from '../store/useStore';

// The fleet telemetry hook CognitiveCanvas mounts opens a WebSocket; this one only has to exist.
class FakeFleetSocket {
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;

  constructor(readonly url: string) {}

  close = vi.fn();
}

const ALPHA = 'alpha';

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function thread(id: string, metadata?: Record<string, unknown>): AD791aChatThreadView {
  return { id, title: id, participants: [], created_at: 0, last_active_at: 0, metadata };
}

function openAlphaRoom(extra: Partial<HXIState> = {}): void {
  act(() => {
    useStore.setState({ agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')]]), ...extra });
    navigate({ kind: 'crew', agentId: ALPHA });
  });
  expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
}

const roomIsOpen = (): boolean => useStore.getState().activeProfileAgent !== null;

/** A pointer event dispatched on a test id: the Canvas stub (inside the wrapper) or a sibling panel (outside it). A finger is pointer 2. */
function pointer(
  phase: 'pointerDown' | 'pointerMove' | 'pointerUp', x: number, y: number, target = 'r3f', pointerId = 1,
): void {
  // isPrimary is explicit: a PointerEvent's own default is false, and a mouse's is true.
  fireEvent[phase](screen.getByTestId(target), { clientX: x, clientY: y, button: 0, pointerId, isPrimary: true });
}

const tap = (): void => {
  pointer('pointerDown', 100, 100);
  pointer('pointerUp', 100, 100);
};

/** What fiber calls with the click it found no object for. */
function miss(type: string, button: number): void {
  const onPointerMissed = canvasProps.current?.onPointerMissed;
  if (typeof onPointerMissed !== 'function') throw new Error('the Canvas received no onPointerMissed');
  act(() => { (onPointerMissed as (event: MouseEvent) => void)(new MouseEvent(type, { button })); });
}

let initialState: ReturnType<typeof useStore.getState>;

beforeEach(() => {
  canvasProps.current = null;
  vi.stubGlobal('WebSocket', FakeFleetSocket);
  initialState = useStore.getState();
  useStore.setState({ connected: true, avatarTelemetry: new Map() });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  useStore.setState(initialState, true);
});

describe('CognitiveCanvas hands the empty-canvas click to the Canvas (AD-1308 S2c)', () => {
  it('6.2-1 the Canvas receives onPointerMissed', () => {
    render(<CognitiveCanvas />);
    expect(typeof canvasProps.current?.onPointerMissed).toBe('function');
  });

  it('6.2-2 a primary click miss closes the open room', () => {
    render(<CognitiveCanvas />);
    openAlphaRoom();
    tap();
    // A store-driven re-render can fall between the press and the click: the gesture must be the one the wrapper fed.
    const rendered = canvasProps.current;
    act(() => { useStore.setState({ connected: false }); });
    expect(canvasProps.current).not.toBe(rendered);
    miss('click', 0);
    expect(roomIsOpen()).toBe(false);
  });

  it('6.2-3 a contextmenu miss leaves the room open', () => {
    render(<CognitiveCanvas />);
    openAlphaRoom();
    tap();
    // Button 2 is the right button; button 0 is a contextmenu from a ctrl-click or the menu key.
    miss('contextmenu', 2);
    miss('contextmenu', 0);
    expect(roomIsOpen()).toBe(true);
  });

  it('6.2-4 a live call leaves the room open', () => {
    render(<CognitiveCanvas />);
    openAlphaRoom({
      chatThreads: new Map([['t1', thread('t1', { meeting_active: true })]]),
      threadIdByAgent: new Map([[ALPHA, 't1']]),
    });
    tap();
    miss('click', 0);
    expect(roomIsOpen()).toBe(true);
  });

  it('6.2-5 an orbit that returns to its start leaves the room open', () => {
    render(<CognitiveCanvas />);
    openAlphaRoom();
    pointer('pointerDown', 100, 100);
    pointer('pointerMove', 130, 100);
    pointer('pointerMove', 100, 100);
    pointer('pointerUp', 100, 100);
    miss('click', 0);
    expect(roomIsOpen()).toBe(true);
  });

  it('6.2-6 an orbit that passes over a sibling panel and returns leaves the room open', () => {
    render(<><CognitiveCanvas /><div data-testid="panel" /></>);
    openAlphaRoom();
    // OrbitControls keeps orbiting over the room, the Bridge and the band, so the guard must follow the pointer there.
    pointer('pointerDown', 100, 100);
    pointer('pointerMove', 400, 100, 'panel');
    pointer('pointerMove', 420, 100, 'panel');
    pointer('pointerMove', 100, 100);
    pointer('pointerUp', 100, 100);
    miss('click', 0);
    expect(roomIsOpen()).toBe(true);
  });

  it('6.2-7 a release over a sibling panel leaves nothing down', () => {
    render(<><CognitiveCanvas /><div data-testid="panel" /></>);
    openAlphaRoom();
    // The mouse presses on the canvas and is released over the panel; a finger then taps the canvas. The mouse is no longer down, so the tap is a click.
    pointer('pointerDown', 100, 100);
    pointer('pointerMove', 400, 100, 'panel');
    pointer('pointerUp', 400, 100, 'panel');
    pointer('pointerDown', 100, 100, 'r3f', 2);
    pointer('pointerUp', 100, 100, 'r3f', 2);
    miss('click', 0);
    expect(roomIsOpen()).toBe(false);
  });

  it('6.2-8 unmounting removes what mounting added to the document', () => {
    const added = vi.spyOn(document, 'addEventListener');
    const removed = vi.spyOn(document, 'removeEventListener');
    render(<CognitiveCanvas />).unmount();
    const isCapture = (options?: boolean | AddEventListenerOptions | null): boolean =>
      options === true || (typeof options === 'object' && options !== null && options.capture === true);
    for (const type of ['pointermove', 'pointerup', 'pointercancel']) {
      const adds = added.mock.calls.filter(([name, , options]) => name === type && isCapture(options));
      expect(adds.length, `${type} is added for the capture phase`).toBeGreaterThan(0);
      for (const [, handler] of adds) {
        const gone = removed.mock.calls.some(([name, listener, options]) => name === type && listener === handler && isCapture(options));
        expect(gone, `${type} is removed with the same handler and capture flag`).toBe(true);
      }
    }
  });
});
