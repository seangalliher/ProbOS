/* AD-1308 slice 3e (6.1): what the HXI keeps when its event stream drops and comes back, against the real hook and the real store.
 *
 * Four identities: the open room, the Ward Room, the Bridge and Conversations through a drop and a reconnect (cases 1 and 2), the
 * address of the open room (case 3), and a crew link that is still waiting for the roster (case 4). A fake socket stands in for the
 * server, so a drop is `serverClose()` and the reconnect is the client's own 1 s timer. The browser tests of the same slice (R1 to
 * R3) show the same identities on a real routed socket.
 *
 * Each "unchanged" assertion follows assertions that the scenario ran. Case 1 asserts the drop only (the socket closed): it has no second
 * socket and no reconnect snapshot. Cases 2 to 4 also assert that a second instance exists and that its snapshot was delivered. The fake
 * socket and the snapshot are copied from useWebSocket.test.ts, the snapshot with a roster
 * and a generation; the fake address from roomUrl.ad1308s2.test.ts.
 */
import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { applyCrewDeepLink, type DestinationOutcome } from '../navigation/destinations';
import { installRoomUrlSync, type UrlDeps } from '../navigation/roomUrl';
import { useStore } from '../store/useStore';
import { useWebSocket } from './useWebSocket';

const FIRST_GENERATION = 'a'.repeat(32);
// The reconnect's generation: the first with its last digit changed (32 lowercase hex digits, as the store requires).
const SECOND_GENERATION = `${FIRST_GENERATION.slice(0, -1)}7`;
// The client waits this long before its first reconnect (useWebSocket.ts).
const RECONNECT_DELAY_MS = 1000;

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  readonly url: string;
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  closed = false;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  open(): void { this.onopen?.(); }
  message(value: unknown): void {
    this.onmessage?.({ data: JSON.stringify(value) } as MessageEvent);
  }
  serverClose(): void { this.onclose?.(); }
  close(): void {
    this.closed = true;
  }
}

function snapshot(generation: string, roster: readonly string[] = [], sequence = 0) {
  return {
    type: 'state_snapshot',
    data: {
      agents: roster.map(id => ({
        id, agent_type: 'scout', callsign: id, display_name: id, pool: 'ops', state: 'active',
        confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true,
      })),
      connections: [], pools: [], system_mode: 'active',
      tc_n: 0, routing_entropy: 0,
    },
    timestamp: 1,
    stream: { generation, sequence },
  };
}

// A mutable `location` and a `history` whose replaceState records its call and then moves the hash, as a browser does.
function makeUrl(hash: string) {
  const location = { hash, pathname: '/hxi/', search: '?q=1' };
  const history = {
    state: { marker: 'kept' } as unknown,
    replaceState: vi.fn((_data: unknown, _unused: string, url?: string): void => {
      const target = url ?? '';
      const at = target.indexOf('#');
      location.hash = at === -1 ? '' : target.slice(at);
    }),
  };
  const deps: UrlDeps = { location, history };
  const urls = (): Array<string | undefined> => history.replaceState.mock.calls.map((call) => call[2]);
  return { deps, location, history, urls };
}

// The five fields a drop and a reconnect must leave alone.
interface Identities {
  activeProfileAgent: string | null;
  activeProfileThreadId: string | null;
  wardRoomOpen: boolean;
  bridgeOpen: boolean;
  chatsOpen: boolean;
}

const OPEN: Identities = {
  activeProfileAgent: 'a1', activeProfileThreadId: 't1', wardRoomOpen: true, bridgeOpen: true, chatsOpen: true,
};
function identities(): Identities {
  const { activeProfileAgent, activeProfileThreadId, wardRoomOpen, bridgeOpen, chatsOpen } = useStore.getState();
  return { activeProfileAgent, activeProfileThreadId, wardRoomOpen, bridgeOpen, chatsOpen };
}

let stopSync: (() => void) | null = null;
let stopLink: (() => void) | null = null;

// The first connection: opened, and given a snapshot whose roster holds the open room's host.
function connectFirst(): FakeWebSocket {
  renderHook(() => useWebSocket());
  const first = FakeWebSocket.instances[0];
  act(() => {
    first.open();
    first.message(snapshot(FIRST_GENERATION, ['a1']));
  });
  expect(useStore.getState().connected, 'the first socket is connected').toBe(true);
  expect(useStore.getState().liveGeneration, "the first connection's snapshot was delivered").toBe(FIRST_GENERATION);
  return first;
}

// The server closes the socket: the client is no longer connected and holds no stream generation.
function drop(first: FakeWebSocket): void {
  act(() => first.serverClose());
  expect(useStore.getState().connected, 'the drop was seen: not connected').toBe(false);
  expect(useStore.getState().liveGeneration, 'the drop was seen: no stream generation').toBeNull();
}

// The client's own timer opens a second socket, which opens and delivers a snapshot of a new generation.
function reconnect(roster: readonly string[]): void {
  act(() => vi.advanceTimersByTime(RECONNECT_DELAY_MS));
  expect(FakeWebSocket.instances, 'the client opened a second socket').toHaveLength(2);
  const second = FakeWebSocket.instances[1];
  act(() => {
    second.open();
    second.message(snapshot(SECOND_GENERATION, roster));
  });
  expect(useStore.getState().connected, 'the second socket is connected').toBe(true);
  expect(useStore.getState().liveGeneration, "the second connection's snapshot was delivered").toBe(SECOND_GENERATION);
}

beforeEach(() => {
  FakeWebSocket.instances = [];
  vi.stubGlobal('WebSocket', FakeWebSocket);
  // A snapshot makes the store read the active game: that read is answered, every other one is refused.
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request) => (
    String(url) === '/api/recreation/active'
      ? new Response(JSON.stringify({ game: null }))
      : new Response('{}', { status: 404 })
  )));
  useStore.setState(useStore.getInitialState(), true);
});

afterEach(async () => {
  stopSync?.();
  stopSync = null;
  stopLink?.();
  stopLink = null;
  cleanup();
  // A snapshot starts the store's active-game read: settle it on real timers, so a late write cannot land in the next case.
  vi.useRealTimers();
  for (let turn = 0; turn < 5; turn += 1) await Promise.resolve();
  await new Promise<void>(resolve => setTimeout(resolve, 0));
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
});

describe('AD-1308 S3e useWebSocket identities', () => {
  it('a drop leaves the open room, the Ward Room, the Bridge and Conversations as they were', () => {
    vi.useFakeTimers();
    const first = connectFirst();
    useStore.setState({ ...OPEN });
    expect(identities(), 'the room, the Ward Room, the Bridge and Conversations are open before the drop').toEqual(OPEN);

    drop(first);

    expect(identities()).toEqual(OPEN);
  });

  it("the reconnect's snapshot of a new generation leaves them as they were and bumps liveRepairEpoch", () => {
    vi.useFakeTimers();
    const first = connectFirst();
    useStore.setState({ ...OPEN });
    drop(first);
    const epochAtDrop = useStore.getState().liveRepairEpoch;
    expect(epochAtDrop, "the first connection's snapshot bumped the epoch").toBe(1);

    reconnect(['a1']);

    expect(useStore.getState().liveRepairEpoch).toBe(epochAtDrop + 1);
    expect(identities()).toEqual(OPEN);
  });

  it('the address sync writes nothing across a drop and a reconnect', () => {
    vi.useFakeTimers();
    const url = makeUrl('#desktop');
    stopSync = installRoomUrlSync({ ...url.deps, store: useStore });
    const first = connectFirst();
    useStore.setState({ ...OPEN });
    expect(url.urls(), "the room's own write is the only one so far").toEqual(['/hxi/?q=1#desktop&view=room&thread=t1']);
    expect(url.location.hash, "the room's address is in the address bar").toBe('#desktop&view=room&thread=t1');

    drop(first);
    expect(url.history.replaceState, 'nothing was written when the stream dropped').toHaveBeenCalledTimes(1);
    reconnect(['a1']);

    expect(url.history.replaceState, 'nothing was written when the stream came back').toHaveBeenCalledTimes(1);
    expect(url.location.hash).toBe('#desktop&view=room&thread=t1');
  });

  it("a crew link waiting for the roster opens after the reconnect's snapshot fills it", async () => {
    vi.useFakeTimers();
    expect(useStore.getState().agents.size, 'the roster is empty').toBe(0);
    const onOutcome = vi.fn<(outcome: DestinationOutcome) => void>();
    stopLink = applyCrewDeepLink('#desktop&view=crew&agent=a1', { store: useStore }, onOutcome);

    renderHook(() => useWebSocket());
    const first = FakeWebSocket.instances[0];
    act(() => first.open());
    expect(useStore.getState().connected, 'the first socket opened, with no snapshot').toBe(true);
    drop(first);
    await Promise.resolve();
    expect(useStore.getState().agents.size, 'the roster is still empty').toBe(0);
    expect(onOutcome, 'the link waits while the roster is empty').not.toHaveBeenCalled();

    act(() => vi.advanceTimersByTime(RECONNECT_DELAY_MS));
    expect(FakeWebSocket.instances, 'the client opened a second socket').toHaveLength(2);
    const second = FakeWebSocket.instances[1];
    act(() => second.open());
    expect(useStore.getState().connected, 'the second socket is connected').toBe(true);
    expect(onOutcome, 'the link still waits before the second snapshot').not.toHaveBeenCalled();
    expect(useStore.getState().activeProfileAgent, 'no room is open before the second snapshot').toBeNull();

    act(() => second.message(snapshot(SECOND_GENERATION, ['a1'])));
    expect(useStore.getState().liveGeneration, "the second connection's snapshot was delivered").toBe(SECOND_GENERATION);
    expect(useStore.getState().agents.has('a1'), "the snapshot's roster holds crew a1").toBe(true);
    await Promise.resolve();

    expect(onOutcome).toHaveBeenCalledTimes(1);
    expect(onOutcome).toHaveBeenCalledWith('opened');
    expect(useStore.getState().activeProfileAgent).toBe('a1');
  });
});
