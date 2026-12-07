/* ProbOS HXI — the room's address, every room by identity (AD-1308 slice 3d, 6.2)
 *
 * The same pure/DI fakes as roomUrl.ad1308s2.test.ts: a `history` that updates a mutable `location` the way
 * replaceState does, and a store with only the two fields the sync reads. The address is the open room's: a 1:1 by
 * its agent (`crew`), any room with a thread override by its thread (`room`). Every case that expects silence first
 * shows that the sync heard the change or that the same wiring writes in the next step.
 */
import { afterEach, describe, it, expect, vi } from 'vitest';

import {
  buildCrewRoomLink,
  buildRoomLink,
  crewHash,
  hashHasRoomView,
  installAddressReaders,
  installRoomUrlSync,
  onCrewLinkOutcome,
  onLinkOutcome,
  roomAddressOf,
  roomHash,
  type RoomAddress,
  type UrlDeps,
} from '../roomUrl';
import { parseCrewDeepLink, parseRoomDeepLink } from '../destinations';

/** A mutable `location` and a `history` whose replaceState records its call and then moves the hash, as a browser does. */
function makeUrl(hash = '', pathname = '/hxi/', search = '?q=1') {
  const location = { hash, pathname, search };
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

/** A store with the two fields installRoomUrlSync reads, notifying its listeners on each `set`. */
function makeRoomStore(initial: { agent: string | null; thread: string | null } = { agent: null, thread: null }) {
  let state = { activeProfileAgent: initial.agent, activeProfileThreadId: initial.thread };
  const listeners = new Set<(next: typeof state) => void>();
  const store = {
    getState: () => state,
    subscribe: (listener: (next: typeof state) => void) => {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
  };
  const set = (patch: Partial<typeof state>): void => {
    state = { ...state, ...patch };
    for (const listener of [...listeners]) listener(state);
  };
  return { store, set, listeners };
}

/** The same store, with each notification the sync hears recorded: a case that expects silence shows its premise with it. */
function heard(room: ReturnType<typeof makeRoomStore>) {
  const seen: unknown[] = [];
  const store = {
    ...room.store,
    subscribe: (listener: Parameters<typeof room.store.subscribe>[0]) => room.store.subscribe((next) => {
      seen.push(next);
      listener(next);
    }),
  };
  return { store, seen };
}

type SyncDeps = Parameters<typeof installRoomUrlSync>[0];

function installSync(url: ReturnType<typeof makeUrl>, room: Pick<ReturnType<typeof makeRoomStore>, 'store'>): () => void {
  return installRoomUrlSync({ ...url.deps, store: room.store } as unknown as SyncDeps);
}

const LOC = { origin: 'https://probos.example:8443', pathname: '/hxi/' };
const roomOf = (threadId: string): RoomAddress => ({ kind: 'room', threadId });
const crewOf = (agentId: string): RoomAddress => ({ kind: 'crew', agentId });
const hashOf = (link: string | null): string => (link ?? '').slice((link ?? '').indexOf('#'));

describe('the room address and its link', () => {
  it('6.2-1 roomAddressOf: closed is null, no override is crew, any override (a group, a task room, a 1:1 thread) is room', () => {
    expect(roomAddressOf({ activeProfileAgent: null, activeProfileThreadId: null })).toBeNull();
    expect(roomAddressOf({ activeProfileAgent: 'a1', activeProfileThreadId: null })).toEqual({ kind: 'crew', agentId: 'a1' });
    // The override names the room, whatever opened it, and the host is not in the address.
    for (const [agent, threadId] of [['a1', 'group-ab'], ['a2', 'task-room-7'], ['a1', 'a1-dm']]) {
      expect(roomAddressOf({ activeProfileAgent: agent, activeProfileThreadId: threadId }), threadId).toEqual({ kind: 'room', threadId });
    }
    // F65: an empty override is an override, not none. It is a room (whose address has no link, 6.2-3), never the host's 1:1.
    expect(roomAddressOf({ activeProfileAgent: 'a1', activeProfileThreadId: '' })).toEqual({ kind: 'room', threadId: '' });
  });

  it("6.2-2 buildRoomLink: the crew form equals buildCrewRoomLink's; the room form is origin + pathname + #view=room&thread=<encoded id>, encoding / # & and a space", () => {
    for (const id of ['a1', 'a b', 'my-desktop-1', 'é']) {
      expect(buildRoomLink(LOC, crewOf(id)), id).toBe(buildCrewRoomLink(LOC, id));
    }
    expect(buildRoomLink(LOC, crewOf('a b'))).toBe('https://probos.example:8443/hxi/#view=crew&agent=a%20b');
    expect(buildRoomLink(LOC, roomOf('g1'))).toBe('https://probos.example:8443/hxi/#view=room&thread=g1');
    expect(buildRoomLink({ origin: 'http://192.168.1.5:5173', pathname: '/' }, roomOf('g1'))).toBe('http://192.168.1.5:5173/#view=room&thread=g1');
    expect(buildRoomLink(LOC, roomOf('a/b#c&d e'))).toBe('https://probos.example:8443/hxi/#view=room&thread=a%2Fb%23c%26d%20e');
  });

  it("6.2-3 buildRoomLink is null for an id that fails the link rule ('' , 129 characters, padded, a control character, a lone surrogate) and never throws", () => {
    for (const id of ['', 'a'.repeat(129), ' a1', 'a1 ', 'a\u0000b', 'a\nb', 'a\uD800', '\uDC00a', 'a\uD800b', 'a\uDC00']) {
      const label = JSON.stringify(id).slice(0, 24);
      expect(buildRoomLink(LOC, roomOf(id)), label).toBeNull();
      expect(buildRoomLink(LOC, crewOf(id)), label).toBeNull();
    }
    // The premise: the rule's own edge is linkable, so the nulls above are the rule's.
    expect(buildRoomLink(LOC, roomOf('a'.repeat(128)))).toBe(`https://probos.example:8443/hxi/#view=room&thread=${'a'.repeat(128)}`);
    expect(buildRoomLink(LOC, roomOf('a😀'))).not.toBeNull();
  });
});

describe('parseRoomDeepLink and the room hash', () => {
  it('6.2-4 parseRoomDeepLink reads #view=room&thread=t1, a case-insensitive view, a decoded id, and links beside desktop or compact segments', () => {
    expect(parseRoomDeepLink('#view=room&thread=t1')).toEqual({ threadId: 't1' });
    expect(parseRoomDeepLink('#view=ROOM&thread=t1')).toEqual({ threadId: 't1' });
    expect(parseRoomDeepLink('#view=Room&thread=t1')).toEqual({ threadId: 't1' });
    expect(parseRoomDeepLink('#view=room&thread=a%20b%2Fc%26d')).toEqual({ threadId: 'a b/c&d' });
    for (const hash of [
      '#desktop&view=room&thread=t1', '#compact&view=room&thread=t1', '#compact&desktop&view=room&thread=t1',
      '#view=room&thread=t1&desktop', '#thread=t1&view=room',
    ]) {
      expect(parseRoomDeepLink(hash), hash).toEqual({ threadId: 't1' });
    }
  });

  it('6.2-5 parseRoomDeepLink is null without a thread, with an id that fails the link rule, with view=crew&thread=t, and with view=room&agent=a', () => {
    for (const hash of [
      '', '#', '#desktop',
      '#view=room', '#view=room&thread=', '#view=room&agent=a1',
      '#view=room&thread=%20t1', '#view=room&thread=t1%20', `#view=room&thread=${'t'.repeat(129)}`, '#view=room&thread=t%001',
      '#view=crew&thread=t1', '#view=crew&agent=a1&thread=t1', '#view=agents&thread=t1', '#view=wardroom&thread=t1', '#thread=t1',
    ]) {
      expect(parseRoomDeepLink(hash), hash).toBeNull();
    }
    // The premise: the same reader reads a room link, so the nulls above are the rule's, not an idle parser.
    expect(parseRoomDeepLink('#view=room&thread=t1')).toEqual({ threadId: 't1' });
  });

  it('6.2-6 parse(build(id)) is id for ASCII, reserved characters and non-BMP text', () => {
    for (const id of ['t1', 'a b', 'a&b=c', 'a+b', 'a%20b', '100%', 'x/y?z#w', 'é', '日本語', '😀 emoji', "it's", 'a"b<c>', 'a=b;c']) {
      const link = buildRoomLink(LOC, roomOf(id));
      expect(link, id).not.toBeNull();
      expect(parseRoomDeepLink(hashOf(link)), id).toEqual({ threadId: id });
    }
  });

  it('6.2-7 roomHash sets a room: every view, agent and thread segment goes, other segments keep their order, the pair is appended', () => {
    expect(roomHash('', roomOf('t1'))).toBe('#view=room&thread=t1');
    expect(roomHash('#', roomOf('t1'))).toBe('#view=room&thread=t1');
    expect(roomHash('#desktop', roomOf('t1'))).toBe('#desktop&view=room&thread=t1');
    expect(roomHash('#a=1&view=crew&b=2&agent=a9&c=3&thread=t0&d=4', roomOf('t1'))).toBe('#a=1&b=2&c=3&d=4&view=room&thread=t1');
    expect(roomHash('#desktop&view=room&thread=t0', roomOf('t1'))).toBe('#desktop&view=room&thread=t1');
    // A key that repeats goes every time it appears.
    expect(roomHash('#thread=x&thread=y&view=room&agent=a1&agent=a2', roomOf('t1'))).toBe('#view=room&thread=t1');
    // The other form: a crew address replaces a room's pair.
    expect(roomHash('#desktop&view=room&thread=t0', crewOf('a1'))).toBe('#desktop&view=crew&agent=a1');
    expect(roomHash('#desktop', roomOf('a b/c'))).toBe('#desktop&view=room&thread=a%20b%2Fc');
    // The written hash is read back, and a leading `?` segment is kept away from the first position.
    expect(parseRoomDeepLink(roomHash('#view=agents&desktop', roomOf('t1')))).toEqual({ threadId: 't1' });
    expect(roomHash('#view=agents&?view=wardroom', roomOf('t1'))).toBe('#&?view=wardroom&view=room&thread=t1');
    expect(parseRoomDeepLink(roomHash('#view=agents&?view=wardroom', roomOf('t1')))).toEqual({ threadId: 't1' });
  });

  it('6.2-8 roomHash(null) strips only a crew or room view; #view=wardroom and #desktop are returned as given', () => {
    for (const hash of ['#view=wardroom', '#view=wardroom&agent=a1', '#view=wardroom&thread=t1', '#view=agents&thread=t1', '#desktop', '', '#', '#&desktop&']) {
      expect(roomHash(hash, null), hash).toBe(hash);
      expect(hashHasRoomView(hash), hash).toBe(false);
    }
    expect(roomHash('#desktop&view=room&thread=t1', null)).toBe('#desktop');
    expect(roomHash('#view=room&thread=t1', null)).toBe('');
    expect(roomHash('#view=ROOM&thread=t1&compact', null)).toBe('#compact');
    expect(roomHash('#desktop&view=crew&agent=a1', null)).toBe('#desktop');
    expect(roomHash('#view=crew&agent=a1&thread=t1', null)).toBe('');
    // The view is read as the readers read it: case-insensitive, and the first one decides.
    expect(hashHasRoomView('#desktop&view=ROOM&thread=t1')).toBe(true);
    expect(hashHasRoomView('#view=crew&agent=a1')).toBe(false);
  });

  it('6.2-9 crewHash over a room link leaves no thread segment', () => {
    expect(crewHash('#desktop&view=room&thread=t1', 'a1')).toBe('#desktop&view=crew&agent=a1');
    expect(crewHash('#view=room&thread=t1', 'a1')).toBe('#view=crew&agent=a1');
    expect(crewHash('#view=room&thread=t1', null)).toBe('');
    expect(crewHash('#desktop&view=room&thread=t1', null)).toBe('#desktop');
    expect(parseRoomDeepLink(crewHash('#view=room&thread=t1', 'a1'))).toBeNull();
    expect(parseCrewDeepLink(crewHash('#view=room&thread=t1', 'a1'))).toEqual({ kind: 'crew', agentId: 'a1' });
  });
});

describe('installRoomUrlSync over rooms', () => {
  it('6.2-10 sync: a group room writes its room link once; another room rewrites it once; closing strips it', () => {
    const url = makeUrl('#desktop');
    const room = makeRoomStore();
    installSync(url, room);

    // openGroupChatThread sets the host and the thread in one write of the store.
    room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'g1' });
    expect(url.history.replaceState).toHaveBeenCalledTimes(1);
    expect(url.history.replaceState.mock.calls[0][0]).toBe(url.history.state);
    expect(url.urls()).toEqual(['/hxi/?q=1#desktop&view=room&thread=g1']);
    expect(url.location.hash).toBe('#desktop&view=room&thread=g1');

    // Nothing about the room changed, and the host is not in the address: no second write.
    room.set({});
    room.set({ activeProfileAgent: 'a2' });
    expect(url.history.replaceState).toHaveBeenCalledTimes(1);

    room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'g2' });
    expect(url.urls()).toEqual([
      '/hxi/?q=1#desktop&view=room&thread=g1',
      '/hxi/?q=1#desktop&view=room&thread=g2',
    ]);

    room.set({ activeProfileAgent: null, activeProfileThreadId: null });
    expect(url.urls()[2]).toBe('/hxi/?q=1#desktop');
    expect(url.location.hash).toBe('#desktop');
    expect(url.history.replaceState).toHaveBeenCalledTimes(3);
  });

  it("6.2-11 sync: a room and the same host's 1:1 swap forms in place, one write each way", () => {
    const url = makeUrl('#desktop');
    const room = makeRoomStore();
    installSync(url, room);

    room.set({ activeProfileAgent: 'a1' });
    expect(url.location.hash).toBe('#desktop&view=crew&agent=a1');
    // The same host's 1:1 opened from Conversations carries its thread as an override: a room, by its thread.
    room.set({ activeProfileThreadId: 'a1-dm' });
    expect(url.location.hash).toBe('#desktop&view=room&thread=a1-dm');
    room.set({ activeProfileThreadId: null });
    expect(url.location.hash).toBe('#desktop&view=crew&agent=a1');
    expect(url.urls()).toEqual([
      '/hxi/?q=1#desktop&view=crew&agent=a1',
      '/hxi/?q=1#desktop&view=room&thread=a1-dm',
      '/hxi/?q=1#desktop&view=crew&agent=a1',
    ]);
  });

  it('6.2-12 sync: a room whose thread id fails the link rule writes nothing and strips an earlier link', () => {
    const url = makeUrl('#view=room&thread=t1');
    const open = makeRoomStore({ agent: 'a1', thread: 't1' });
    const listening = heard(open);
    installSync(url, listening);

    open.set({ activeProfileThreadId: 'x'.repeat(129) });
    expect(listening.seen).toHaveLength(1);
    expect(url.urls()).toEqual(['/hxi/?q=1']);
    expect(url.location.hash).toBe('');

    // With no link to strip, an id that cannot be linked writes nothing at all: not an empty override (F65), not a lone surrogate.
    for (const id of ['', 'a\uD800', 'x'.repeat(129), ' padded', 'a\u0000b']) {
      const label = JSON.stringify(id).slice(0, 24);
      const bare = makeUrl('#desktop');
      const closed = makeRoomStore();
      const bareListening = heard(closed);
      installSync(bare, bareListening);
      closed.set({ activeProfileAgent: 'a1', activeProfileThreadId: id });
      expect(bareListening.seen, label).toHaveLength(1);
      expect(bare.history.replaceState, label).not.toHaveBeenCalled();
      // The premise: the same sync writes the next room, so the silence is the id's.
      closed.set({ activeProfileThreadId: 'ok' });
      expect(bare.urls(), label).toEqual(['/hxi/?q=1#desktop&view=room&thread=ok']);
    }
  });

  it('6.2-13 sync: nothing at install with a room link in the hash, and the room that link opens writes nothing new', () => {
    for (const [hash, next] of [
      ['#view=room&thread=t1', '/hxi/?q=1#view=room&thread=t2'],
      ['#desktop&view=room&thread=t1', '/hxi/?q=1#desktop&view=room&thread=t2'],
    ]) {
      const boot = makeUrl(hash);
      const closed = makeRoomStore();
      const listening = heard(closed);
      installSync(boot, listening);
      expect(boot.history.replaceState, hash).not.toHaveBeenCalled();
      expect(boot.location.hash).toBe(hash);

      // The deep link then opens the room it names: the hash already says so, and a change elsewhere in the store is no change of room.
      closed.set({});
      closed.set({ activeProfileAgent: 'a1', activeProfileThreadId: 't1' });
      expect(listening.seen, hash).toHaveLength(2);
      expect(boot.history.replaceState, hash).not.toHaveBeenCalled();
      expect(boot.location.hash).toBe(hash);

      // The premise: the same sync writes the next room.
      closed.set({ activeProfileThreadId: 't2' });
      expect(boot.urls(), hash).toEqual([next]);
    }

    // A room that is already open at install writes nothing either.
    const open = makeUrl('#desktop');
    installSync(open, makeRoomStore({ agent: 'a1', thread: 't1' }))();
    expect(open.history.replaceState).not.toHaveBeenCalled();
  });
});

describe('onLinkOutcome', () => {
  it('6.2-14 onLinkOutcome: unknown_room and invalid strip a room link; unavailable and opened keep it; unknown_agent strips a crew link as before; nothing is written when the hash no longer names that kind', () => {
    const url = makeUrl('#desktop&view=room&thread=ghost');
    const report = onLinkOutcome(url.deps);
    // The room opened, or the server could not be asked: the link stays. unknown_agent names a crew link, and this is not one.
    report('opened');
    report('unavailable');
    report('unknown_agent');
    expect(url.history.replaceState).not.toHaveBeenCalled();
    expect(url.location.hash).toBe('#desktop&view=room&thread=ghost');

    report('unknown_room');
    expect(url.urls()).toEqual(['/hxi/?q=1#desktop']);
    expect(url.location.hash).toBe('#desktop');
    // The link is already gone: nothing more to strip, whichever the outcome.
    report('unknown_room');
    report('invalid');
    expect(url.history.replaceState).toHaveBeenCalledTimes(1);

    // invalid is a room outcome too: a thread with no crew host aboard clears its link.
    const hostless = makeUrl('#view=room&thread=g1');
    onLinkOutcome(hostless.deps)('invalid');
    expect(hostless.urls()).toEqual(['/hxi/?q=1']);

    // A crew link: unknown_agent strips it as before, and no other outcome does.
    const crew = makeUrl('#desktop&view=crew&agent=ghost');
    const reportCrew = onLinkOutcome(crew.deps);
    for (const outcome of ['opened', 'unavailable', 'unknown_room', 'invalid'] as const) reportCrew(outcome);
    expect(crew.history.replaceState).not.toHaveBeenCalled();
    reportCrew('unknown_agent');
    expect(crew.urls()).toEqual(['/hxi/?q=1#desktop']);

    // A hash that is neither kind is never touched, and the old name is the same handler.
    const other = makeUrl('#view=wardroom');
    const reportOther = onLinkOutcome(other.deps);
    for (const outcome of ['opened', 'unknown_agent', 'unknown_room', 'unavailable', 'invalid'] as const) reportOther(outcome);
    expect(other.history.replaceState).not.toHaveBeenCalled();
    expect(onCrewLinkOutcome).toBe(onLinkOutcome);
  });

  it('6.2-16 a room link\'s outcome clears only its own link: with the location naming another room, unknown_room and invalid write nothing; naming that link\'s room they strip it', () => {
    const own = '#desktop&view=room&thread=T';
    const other = makeUrl('#desktop&view=room&thread=Y');
    const reportOther = onLinkOutcome(other.deps, own);
    reportOther('unknown_room');
    reportOther('invalid');
    // The premise: the hash still names Y, and the handler is the one that strips below.
    expect(other.location.hash).toBe('#desktop&view=room&thread=Y');
    expect(other.history.replaceState).not.toHaveBeenCalled();

    const same = makeUrl('#desktop&view=room&thread=T');
    const reportSame = onLinkOutcome(same.deps, own);
    reportSame('unavailable');
    reportSame('opened');
    expect(same.history.replaceState).not.toHaveBeenCalled();
    reportSame('unknown_room');
    expect(same.urls()).toEqual(['/hxi/?q=1#desktop']);
    const sameInvalid = makeUrl('#desktop&view=room&thread=T');
    onLinkOutcome(sameInvalid.deps, own)('invalid');
    expect(sameInvalid.location.hash).toBe('#desktop');
  });

  it('6.2-17 the crew form clears only its own agent, and the kinds do not cross: a crew outcome never clears a room address, a room outcome never clears a crew one', () => {
    const own = '#view=crew&agent=x1';
    const other = makeUrl('#view=crew&agent=z1');
    onLinkOutcome(other.deps, own)('unknown_agent');
    expect(other.location.hash).toBe('#view=crew&agent=z1');
    expect(other.history.replaceState).not.toHaveBeenCalled();

    const same = makeUrl('#view=crew&agent=x1');
    onLinkOutcome(same.deps, own)('unknown_agent');
    expect(same.urls()).toEqual(['/hxi/?q=1']);

    // A room link's outcome while the location holds a crew address, and the reverse, write nothing.
    const crewHeld = makeUrl('#view=crew&agent=x1');
    const reportRoom = onLinkOutcome(crewHeld.deps, '#view=room&thread=T');
    reportRoom('unknown_room');
    reportRoom('invalid');
    const roomHeld = makeUrl('#view=room&thread=T');
    onLinkOutcome(roomHeld.deps, own)('unknown_agent');
    expect(crewHeld.history.replaceState).not.toHaveBeenCalled();
    expect(roomHeld.history.replaceState).not.toHaveBeenCalled();
    // The premise: both addresses are still there, and each strips under its own link.
    expect(crewHeld.location.hash).toBe('#view=crew&agent=x1');
    expect(roomHeld.location.hash).toBe('#view=room&thread=T');
    onLinkOutcome(roomHeld.deps, '#view=room&thread=T')('unknown_room');
    expect(roomHeld.urls()).toEqual(['/hxi/?q=1']);
  });
});

type ReaderDeps = Parameters<typeof installAddressReaders>[0];

const stoppers: Array<() => void> = [];

afterEach(() => {
  for (const stop of stoppers.splice(0)) stop();
  vi.unstubAllGlobals();
});

/** A macrotask drains every pending microtask, so a settled promise has delivered by the time it returns. */
const settle = (): Promise<void> => new Promise<void>((resolve) => setTimeout(resolve, 0));

/** The boot link's read and the address sync on one store and one location, as the full App wires them; the server answers when the case says. */
function wireApp(hash: string) {
  const url = makeUrl(hash);
  const room = makeRoomStore();
  const setChatThread = vi.fn();
  const openGroupChatThread = vi.fn((hostId: string, threadId: string): void => {
    room.set({ activeProfileAgent: hostId, activeProfileThreadId: threadId });
  });
  const store = {
    ...room.store,
    getState: () => ({
      ...room.store.getState(),
      agents: new Map([['a1', { isCrew: true }]]),
      setChatThread,
      openGroupChatThread,
    }),
  } as unknown as ReaderDeps['store'];
  const waiting: Array<{ url: string; consumed: boolean; answer(status: number, body?: unknown): void }> = [];
  const fetchStub = vi.fn((requested: string) => new Promise<unknown>((resolve) => {
    const read = {
      url: requested,
      consumed: false,
      answer: (status: number, body: unknown = {}) => resolve({
        get status() { read.consumed = true; return status; },
        json: async () => body,
      }),
    };
    waiting.push(read);
  }));
  vi.stubGlobal('fetch', fetchStub);
  const listeners = new Set<() => void>();
  const target = {
    addEventListener: (_type: 'hashchange', listener: () => void): void => { listeners.add(listener); },
    removeEventListener: (_type: 'hashchange', listener: () => void): void => { listeners.delete(listener); },
  };
  stoppers.push(installAddressReaders({
    ...url.deps, target, store, settings: {} as unknown as ReaderDeps['settings'],
  }));
  stoppers.push(installRoomUrlSync({ ...url.deps, store } as unknown as SyncDeps));
  return { url, room, waiting, fire: (): void => { for (const listener of [...listeners]) listener(); }, setChatThread, openGroupChatThread };
}

describe('the address readers and the sync together', () => {
  it('6.2-15 a missing answer for a boot link read that arrives after the Captain opened another room leaves that room\'s address in place', async () => {
    const hash = '#desktop&view=room&thread=gone-room';
    const app = wireApp(hash);
    // The read is in flight; the sync writes with replaceState, which fires no hashchange, so nothing cancels the read.
    expect(app.waiting.map((read) => read.url)).toEqual(['/api/threads/gone-room']);
    app.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-ab' });
    const opened = '#desktop&view=room&thread=room-ab';
    expect(app.url.urls()).toEqual([`/hxi/?q=1${opened}`]);
    expect(app.url.location.hash).toBe(opened);

    app.waiting[0].answer(404);
    await settle();
    // The premise: the read settled, and its answer was taken. The other room's address is still there, and nothing stripped it.
    expect(app.waiting[0].consumed).toBe(true);
    expect(app.url.location.hash).toBe(opened);
    expect(app.url.urls()).toEqual([`/hxi/?q=1${opened}`]);

    // The control: with nothing opened meanwhile, the same answer strips the link.
    const control = wireApp(hash);
    expect(control.waiting.map((read) => read.url)).toEqual(['/api/threads/gone-room']);
    control.waiting[0].answer(404);
    await settle();
    expect(control.waiting[0].consumed).toBe(true);
    expect(control.url.urls()).toEqual(['/hxi/?q=1#desktop']);
    expect(control.url.location.hash).toBe('#desktop');
  });

  it('6.2-18 a typed link\'s missing answer that arrives after the Captain opened other rooms, and came back to the one that was open, leaves that room\'s address in place', async () => {
    const typed = '#desktop&view=room&thread=gone-room';
    const opened = '#desktop&view=room&thread=room-a';
    const pair = (app: ReturnType<typeof wireApp>) => {
      const { activeProfileAgent, activeProfileThreadId } = app.room.store.getState();
      return [activeProfileAgent, activeProfileThreadId];
    };
    const app = wireApp('#desktop');
    app.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-a' });
    expect(app.url.location.hash).toBe(opened);
    app.url.location.hash = typed;
    app.fire();
    // The premise: the hashchange started exactly one read, and its pair is room-a's.
    expect(app.waiting.map((read) => read.url)).toEqual(['/api/threads/gone-room']);
    const atStart = pair(app);

    app.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-b' });
    app.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-a' });
    // The premises: the pair is the read's again (the supersession check cannot tell), and the sync's last write is room-a's.
    expect(pair(app)).toEqual(atStart);
    expect(app.url.urls()).toEqual([
      `/hxi/?q=1${opened}`,
      '/hxi/?q=1#desktop&view=room&thread=room-b',
      `/hxi/?q=1${opened}`,
    ]);
    const writes = app.url.history.replaceState.mock.calls.length;

    app.waiting[0].answer(404);
    await settle();
    expect(app.waiting[0].consumed).toBe(true);
    expect(app.url.location.hash).toBe(opened);
    expect(app.url.history.replaceState).toHaveBeenCalledTimes(writes);

    // The control: the same typed link and answer with no other room opened strips the link.
    const control = wireApp('#desktop');
    control.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-a' });
    control.url.location.hash = typed;
    control.fire();
    expect(control.waiting.map((read) => read.url)).toEqual(['/api/threads/gone-room']);
    control.waiting[0].answer(404);
    await settle();
    expect(control.waiting[0].consumed).toBe(true);
    expect(control.url.location.hash).toBe('#desktop');
    expect(control.url.urls()[control.url.urls().length - 1]).toBe('/hxi/?q=1#desktop');
  });

  const typedThread = '#desktop&view=room&thread=room-t';
  const roomT = { id: 'room-t', title: 'T', participants: ['captain', 'a1'], created_at: 1, last_active_at: 2 };

  it('6.2-19 a typed link to an existing room whose answer arrives after the Captain opened other rooms, and came back to the one that was open, opens nothing and leaves that room\'s address in place', async () => {
    const opened = '#desktop&view=room&thread=room-a';
    const pair = (app: ReturnType<typeof wireApp>) => {
      const { activeProfileAgent, activeProfileThreadId } = app.room.store.getState();
      return [activeProfileAgent, activeProfileThreadId];
    };
    const app = wireApp('#desktop');
    app.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-a' });
    expect(app.url.location.hash).toBe(opened);
    app.url.location.hash = typedThread;
    app.fire();
    // The premise: the hashchange started exactly one read, and its pair is room-a's.
    expect(app.waiting.map((read) => read.url)).toEqual(['/api/threads/room-t']);
    const atStart = pair(app);

    app.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-b' });
    app.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-a' });
    // The premises: the pair is the read's again (the pair alone cannot tell), and the sync wrote room-a, room-b, room-a.
    expect(pair(app)).toEqual(atStart);
    expect(app.url.urls()).toEqual([
      `/hxi/?q=1${opened}`,
      '/hxi/?q=1#desktop&view=room&thread=room-b',
      `/hxi/?q=1${opened}`,
    ]);
    const writes = app.url.history.replaceState.mock.calls.length;

    app.waiting[0].answer(200, roomT);
    await settle();
    expect(app.waiting[0].consumed).toBe(true);
    expect(app.setChatThread).not.toHaveBeenCalled();
    expect(app.openGroupChatThread).not.toHaveBeenCalled();
    expect(pair(app)).toEqual(atStart);
    expect(app.url.location.hash).toBe(opened);
    expect(app.url.history.replaceState).toHaveBeenCalledTimes(writes);
  });

  it('6.2-20 the control: with no other room opened, the same typed link and answer open that room', async () => {
    const app = wireApp('#desktop');
    app.room.set({ activeProfileAgent: 'a1', activeProfileThreadId: 'room-a' });
    app.url.location.hash = typedThread;
    app.fire();
    expect(app.waiting.map((read) => read.url)).toEqual(['/api/threads/room-t']);

    app.waiting[0].answer(200, roomT);
    await settle();
    expect(app.waiting[0].consumed).toBe(true);
    expect(app.setChatThread).toHaveBeenCalledTimes(1);
    expect(app.setChatThread.mock.calls[0][0]).toMatchObject({ id: 'room-t' });
    expect(app.openGroupChatThread).toHaveBeenCalledTimes(1);
    expect(app.openGroupChatThread).toHaveBeenCalledWith('a1', 'room-t');
    const { activeProfileAgent, activeProfileThreadId } = app.room.store.getState();
    expect([activeProfileAgent, activeProfileThreadId]).toEqual(['a1', 'room-t']);
    expect(app.url.location.hash).toBe(typedThread);
  });
});
