/* ProbOS HXI — the Ward Room's consumers go through the destination model (AD-1308 slice 3d, 6.6-5 to 6.6-7)
 *
 * A sibling of wardroomDestination.ad1308s3d.test.ts, whose cases 6.6-1 to 6.6-4 and 6.6-8 call the real
 * openDestination on fakes and must not run under a replaced module. Here `navigation/navigate` and
 * `navigation/destinations` are replaced by call-through spies: the real function runs, and the spy records its calls.
 * 6.6-5 drives the Bridge's Communications station, 6.6-6 the `#view=wardroom` reader, and 6.6-7 the same reader through
 * installAddressReaders on the real stores, with the shell host installed.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { buildBridgeStations } from '../../components/bridge/stations';
import { applyDeepLinkView, type DeepLinkDeps } from '../../deepLinkView';
import { useSettingsStore } from '../../store/useSettingsStore';
import { useStore } from '../../store/useStore';
import { openDestination } from '../destinations';
import { installShellHost } from '../host';
import { navigate } from '../navigate';
import { installAddressReaders } from '../roomUrl';

vi.mock('../navigate', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../navigate')>();
  return { ...actual, navigate: vi.fn(actual.navigate) };
});
vi.mock('../destinations', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../destinations')>();
  return { ...actual, openDestination: vi.fn(actual.openDestination) };
});

const stoppers: Array<() => void> = [];

beforeEach(() => {
  vi.mocked(navigate).mockClear();
  vi.mocked(openDestination).mockClear();
});

afterEach(() => {
  for (const stop of stoppers.splice(0)) stop();
  vi.unstubAllGlobals();
  // The whole store back to its initial state: openWardRoom, the Ward Room's view and the open room included.
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
});

describe('the Ward Room opens through the destination model', () => {
  it("6.6-5 the Communications Expand sets the channel view and then calls navigate({ kind: 'wardroom' }); the Ward Room action calls it once", () => {
    // The real store, with only the Ward Room's initializer recorded: it notes the channel view it finds when it is called.
    const viewWhenOpened: string[] = [];
    const openWardRoom = vi.fn((): void => { viewWhenOpened.push(useStore.getState().wardRoomView); });
    useStore.setState({ openWardRoom, wardRoomView: 'dms' });
    const comms = buildBridgeStations({ dmChannelCount: 0, workItemCount: 0, totalUnread: 0 })
      .find((station) => station.id === 'communications');
    const action = comms?.actions.find((entry) => entry.id === 'ward-room-action');
    // The premise: the station has both entries, and nothing has been asked yet.
    expect(comms?.onExpand).toBeDefined();
    expect(action).toBeDefined();
    expect(navigate).not.toHaveBeenCalled();
    expect(openWardRoom).not.toHaveBeenCalled();

    comms!.onExpand!();
    expect(vi.mocked(navigate).mock.calls).toEqual([[{ kind: 'wardroom' }]]);
    // The channel view was set first (the Ward Room found 'channels' where it was 'dms'), and the open was the destination model's: once, with no channel.
    expect(viewWhenOpened).toEqual(['channels']);
    expect(vi.mocked(openDestination).mock.calls.map((call) => call[0])).toEqual([{ kind: 'wardroom' }]);
    expect(openWardRoom.mock.calls).toEqual([[]]);

    vi.mocked(navigate).mockClear();
    vi.mocked(openDestination).mockClear();
    openWardRoom.mockClear();
    action!.onInvoke();
    expect(vi.mocked(navigate).mock.calls).toEqual([[{ kind: 'wardroom' }]]);
    expect(vi.mocked(openDestination).mock.calls.map((call) => call[0])).toEqual([{ kind: 'wardroom' }]);
    expect(openWardRoom.mock.calls).toEqual([[]]);
  });

  it("6.6-6 #view=wardroom dispatches openDestination({ kind: 'wardroom' }, { store })", () => {
    const openWardRoom = vi.fn();
    const openCrewManifest = vi.fn();
    const store = { getState: () => ({ openWardRoom, openCrewManifest }) } as unknown as DeepLinkDeps['store'];
    const deps: DeepLinkDeps = { store, settings: {} as unknown as DeepLinkDeps['settings'] };

    // The premise: another view reaches its own action and never the destination model.
    expect(applyDeepLinkView('#view=agents', deps)).toBe('agents');
    expect(openCrewManifest).toHaveBeenCalledTimes(1);
    expect(openDestination).not.toHaveBeenCalled();

    expect(applyDeepLinkView('#view=wardroom', deps)).toBe('wardroom');
    expect(vi.mocked(openDestination).mock.calls).toEqual([[{ kind: 'wardroom' }, { store }]]);
    expect(vi.mocked(openDestination).mock.calls[0][1].store).toBe(store);
    // The store handle that was passed in opened the Ward Room, once and with no channel.
    expect(openWardRoom.mock.calls).toEqual([[]]);
  });

  it('6.6-7 with the real store, a typed #view=wardroom through installAddressReaders opens the Ward Room, and the host minimizes an open room', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ channels: [], unread: {} }), { status: 200 })));
    useStore.setState({
      activeProfileAgent: 'a1',
      activeProfileThreadId: null,
      agentConversations: new Map([['a1', { agentId: 'a1', messages: [], unreadCount: 0, minimized: false }]]),
      wardRoomOpen: false,
    });
    const location = { hash: '', pathname: '/hxi/', search: '' };
    const history = { state: null as unknown, replaceState: vi.fn() };
    const listeners = new Set<() => void>();
    const target = {
      addEventListener: (_type: 'hashchange', listener: () => void): void => { listeners.add(listener); },
      removeEventListener: (_type: 'hashchange', listener: () => void): void => { listeners.delete(listener); },
    };
    stoppers.push(installShellHost({ store: useStore, settings: useSettingsStore, viewportWidth: () => 1280 }));
    stoppers.push(installAddressReaders({ location, history, target, store: useStore, settings: useSettingsStore }));
    // The premise: a room is open, the Ward Room is closed, and the address reader is listening for the typed hash.
    expect(useStore.getState().activeProfileAgent).toBe('a1');
    expect(useStore.getState().agentConversations.get('a1')?.minimized).toBe(false);
    expect(useStore.getState().wardRoomOpen).toBe(false);
    expect(listeners.size).toBe(1);
    expect(openDestination).not.toHaveBeenCalled();

    location.hash = '#view=wardroom';
    for (const listener of [...listeners]) listener();
    // The Ward Room is open at once (the initializer's first statement), through the destination model, and the host made way for it.
    expect(vi.mocked(openDestination).mock.calls.map((call) => call[0])).toEqual([{ kind: 'wardroom' }]);
    expect(useStore.getState().wardRoomOpen).toBe(true);
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(useStore.getState().agentConversations.get('a1')?.minimized).toBe(true);
    expect(history.replaceState).not.toHaveBeenCalled();
    // Let the initializer's channel read finish while the stubs are in place.
    await new Promise<void>((resolve) => setTimeout(resolve, 0));
    expect(useStore.getState().wardRoomOpen).toBe(true);
  });
});
