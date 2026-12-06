/* ProbOS HXI — the room's address, tests (AD-1308 slice 2a, 6.2)
 *
 * Pure/DI helpers, so these tests feed REAL hash strings plus recording fakes:
 * a `history` that updates a mutable `location` the way replaceState does, a
 * store with only the two fields the sync reads, and an event target (BF-287
 * discipline, as deepLinkView.test.ts — no React, no jsdom needed).
 */
import { describe, it, expect, vi } from 'vitest';

import {
  buildCrewRoomLink,
  crewHash,
  installHashNavigation,
  installRoomUrlSync,
  isLinkableCrewId,
  onCrewLinkOutcome,
  type UrlDeps,
  writeHash,
} from '../roomUrl';
import { parseCrewDeepLink } from '../destinations';
import { parseViewTarget } from '../../deepLinkView';
import { resolveEntryTarget } from '../../entryRoute';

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

type SyncDeps = Parameters<typeof installRoomUrlSync>[0];

function installSync(url: ReturnType<typeof makeUrl>, room: ReturnType<typeof makeRoomStore>): () => void {
  return installRoomUrlSync({ ...url.deps, store: room.store } as unknown as SyncDeps);
}

describe('crewHash', () => {
  it('6.2-1 adds view=crew&agent= to an empty hash', () => {
    expect(crewHash('', 'a1')).toBe('#view=crew&agent=a1');
    expect(crewHash('#', 'a1')).toBe('#view=crew&agent=a1');
  });

  it('6.2-2 keeps #desktop bare and in front: #desktop -> #desktop&view=crew&agent=a1', () => {
    expect(crewHash('#desktop', 'a1')).toBe('#desktop&view=crew&agent=a1');
    expect(crewHash('#compact&desktop', 'a1')).toBe('#compact&desktop&view=crew&agent=a1');
  });

  it('6.2-3 replaces an existing view=agents segment', () => {
    expect(crewHash('#view=agents', 'a1')).toBe('#view=crew&agent=a1');
    expect(crewHash('#x=1&view=agents&y=2', 'a1')).toBe('#x=1&y=2&view=crew&agent=a1');
    expect(crewHash('#view=crew&agent=a1', 'a2')).toBe('#view=crew&agent=a2');
    // The key is read as the reader decodes it: an escaped key is replaced (a reader decodes it); an upper-case key is another key for every reader, so it is kept.
    expect(crewHash('#%76iew=crew&%61gent=a1', 'a2')).toBe('#view=crew&agent=a2');
    expect(parseCrewDeepLink(crewHash('#%76iew=crew&%61gent=a1', 'a2'))).toEqual({ kind: 'crew', agentId: 'a2' });
    // AD-1308 S3b (F60): keyOf reads a key exactly, as every reader does.
    expect(crewHash('#VIEW=agents&desktop', 'a1')).toBe('#VIEW=agents&desktop&view=crew&agent=a1');
    expect(parseCrewDeepLink(crewHash('#VIEW=agents&desktop', 'a1'))).toEqual({ kind: 'crew', agentId: 'a1' });
    // A `?view` that is not first is another key than `view`, so it stays.
    expect(crewHash('#desktop&?view=wardroom&view=crew&agent=a1', 'a2')).toBe('#desktop&?view=wardroom&view=crew&agent=a2');
    expect(parseCrewDeepLink(crewHash('#desktop&?view=wardroom&view=crew&agent=a1', 'a2'))).toEqual({ kind: 'crew', agentId: 'a2' });
    // The first segment loses its `?` for the reader, so it IS the owned key.
    expect(crewHash('#?view=crew&agent=a1', 'a2')).toBe('#view=crew&agent=a2');
    // The guard of 6.2-4 holds when setting too: without the empty segment in front, a reader strips the `?` of the first segment and reads `view=wardroom` before `view=crew`.
    expect(crewHash('#view=agents&?view=wardroom', 'a2')).toBe('#&?view=wardroom&view=crew&agent=a2');
    expect(parseCrewDeepLink(crewHash('#view=agents&?view=wardroom', 'a2'))).toEqual({ kind: 'crew', agentId: 'a2' });
  });

  it('6.2-4 removing (null) strips view and agent when view is crew, keeps desktop', () => {
    expect(crewHash('#desktop&view=crew&agent=a1', null)).toBe('#desktop');
    expect(crewHash('#view=crew&agent=a1', null)).toBe('');
    expect(crewHash('#view=CREW&agent=a1&compact', null)).toBe('#compact');
    // An escaped key is stripped too, and a malformed escape does not throw.
    expect(crewHash('#%76iew=crew&%61gent=a1', null)).toBe('');
    expect(crewHash('#desktop&%76iew=crew&%61gent=a1', null)).toBe('#desktop');
    expect(crewHash('#view=crew&agent=a1&%zz=1', null)).toBe('#%zz=1');
    expect(crewHash('#desktop&?view=wardroom&view=crew&agent=a1', null)).toBe('#desktop&?view=wardroom');
    expect(crewHash('#?view=crew&agent=a1', null)).toBe('');
    // A `?`-led segment that is first in the input stays first and gets nothing in front.
    expect(crewHash('#?x=1&view=crew&agent=a1', null)).toBe('#?x=1');
    // Only a LEADING `?` needs the guard: a `?` inside a value does not.
    expect(crewHash('#view=crew&x=a?b', null)).toBe('#x=a?b');
    // A reader reads a `?`-led segment in FIRST position as the key `view`, so removal must not promote one to first.
    expect(parseViewTarget('#?view=wardroom')).toBe('wardroom');
    expect(crewHash('#view=crew&?view=wardroom&agent=a1', null)).toBe('#&?view=wardroom');
    expect(parseViewTarget(crewHash('#view=crew&?view=wardroom&agent=a1', null))).toBeNull();
    expect(crewHash('#&?view=wardroom&view=crew&agent=a1', null)).toBe('#&?view=wardroom');
  });

  it('6.2-5 removing leaves a hash that is neither a crew nor a room link untouched (#view=wardroom stays)', () => {
    for (const hash of ['#view=wardroom', '#view=wardroom&agent=a1', '#desktop', '', '#&desktop&']) {
      expect(crewHash(hash, null), hash).toBe(hash);
    }
  });

  it('6.2-6 encodes the id (a space becomes %20) and parseCrewDeepLink reads it back', () => {
    expect(crewHash('', 'a b')).toBe('#view=crew&agent=a%20b');
    for (const id of ['a b', 'a&b=c', 'a+b', 'é', 'x/y?z#w']) {
      const hash = crewHash('#desktop', id);
      expect(hash).toBe(`#desktop&view=crew&agent=${encodeURIComponent(id)}`);
      expect(parseCrewDeepLink(hash), id).toEqual({ kind: 'crew', agentId: id });
    }
  });
});

describe('isLinkableCrewId and buildCrewRoomLink', () => {
  it('6.2-7 rejects ids failing the link rule, and accepts ids holding compact or desktop (F61)', () => {
    for (const id of ['', ' a1', 'a1 ', 'a\u0000b', 'a\nb', 'a'.repeat(129), 'a\uD800', '\uDC00a', 'a\uD800b', 'a\uDC00', '😀\uDE00']) {
      expect(isLinkableCrewId(id), JSON.stringify(id).slice(0, 24)).toBe(false);
    }
    for (const id of ['a1', 'a b', 'a'.repeat(128), 'comp', 'desk-top', 'compa-ct', 'a😀', '\u00ACompac', '\u00CDesk', 'é',
      'compact', 'desktop', 'Desktop-1', 'my-COMPACT', 'xdesktopx', 'a-Compact', '\u00ACompact', '\u00CDesktop', 'x\u00ADESKTOP', ',ompact', '=esktop']) {
      expect(isLinkableCrewId(id), id.slice(0, 24)).toBe(true);
      expect(resolveEntryTarget(`#view=crew&agent=${encodeURIComponent(id)}`, true), id).toBe('mobile');
    }
    // AD-1308 S3b (S3-D4, F15/F61): the entry reader routes on keys, never values. These four lines pinned the substring router's fault.
    expect(resolveEntryTarget(`#view=crew&agent=${encodeURIComponent('\u00ACompact')}`, true)).toBe('mobile');
    expect(resolveEntryTarget(`#view=crew&agent=${encodeURIComponent('\u00CDesktop')}`, true)).toBe('mobile');
    expect(resolveEntryTarget(`#view=crew&agent=${encodeURIComponent(',ompact')}`, true)).toBe('mobile');
    expect(resolveEntryTarget(`#view=crew&agent=${encodeURIComponent('=esktop')}`, true)).toBe('mobile');
  });

  it('6.2-8 buildCrewRoomLink gives origin + pathname + #view=crew&agent=<id>, or null', () => {
    const loc = { origin: 'https://probos.example:8443', pathname: '/hxi/' };
    const link = buildCrewRoomLink(loc, 'a b');
    expect(link).toBe('https://probos.example:8443/hxi/#view=crew&agent=a%20b');
    // The link's own address is accepted by the reader.
    expect(parseCrewDeepLink((link ?? '').slice((link ?? '').indexOf('#'))))
      .toEqual({ kind: 'crew', agentId: 'a b' });
    expect(buildCrewRoomLink({ origin: 'http://192.168.1.5:5173', pathname: '/' }, 'a1'))
      .toBe('http://192.168.1.5:5173/#view=crew&agent=a1');
    // AD-1308 S3b (F61): every well-formed id has a link.
    expect(buildCrewRoomLink(loc, 'my-desktop-1')).toBe('https://probos.example:8443/hxi/#view=crew&agent=my-desktop-1');
    expect(buildCrewRoomLink(loc, '')).toBeNull();
    // An ill-formed id has no link, and building one does not throw.
    expect(buildCrewRoomLink(loc, 'a\uD800')).toBeNull();
  });
});

describe('installRoomUrlSync', () => {
  it('6.2-9 does nothing at install, even with a crew link in the hash', () => {
    const boot = makeUrl('#view=crew&agent=a1');
    const closed = makeRoomStore();
    const stop = installSync(boot, closed);
    expect(boot.history.replaceState).not.toHaveBeenCalled();
    expect(boot.location.hash).toBe('#view=crew&agent=a1');
    // The deep link then opens the room it names: the hash already says so, and a change elsewhere in the store is no change of room.
    closed.set({});
    closed.set({ activeProfileAgent: 'a1' });
    expect(boot.history.replaceState).not.toHaveBeenCalled();
    stop();

    // A room that is already open at install writes nothing either.
    const open = makeUrl('#desktop');
    installSync(open, makeRoomStore({ agent: 'a1', thread: null }))();
    expect(open.history.replaceState).not.toHaveBeenCalled();
  });

  it('6.2-10 a crew room opening writes the hash once with replaceState', () => {
    const url = makeUrl('#desktop');
    const room = makeRoomStore();
    installSync(url, room);

    room.set({ activeProfileAgent: 'a1' });
    expect(url.history.replaceState).toHaveBeenCalledTimes(1);
    expect(url.history.replaceState.mock.calls[0][0]).toBe(url.history.state);
    expect(url.urls()).toEqual(['/hxi/?q=1#desktop&view=crew&agent=a1']);
    expect(url.history.replaceState.mock.calls[0][1]).toBe('');
    expect(url.location.hash).toBe('#desktop&view=crew&agent=a1');

    // Nothing about the room changed: no second write. Another agent rewrites the link once.
    room.set({});
    expect(url.history.replaceState).toHaveBeenCalledTimes(1);
    room.set({ activeProfileAgent: 'a2' });
    expect(url.urls()).toEqual([
      '/hxi/?q=1#desktop&view=crew&agent=a1',
      '/hxi/?q=1#desktop&view=crew&agent=a2',
    ]);

    // writeHash: a bare '#' and an empty hash are the same address, so neither is written over the other.
    const empty = makeUrl('');
    writeHash(empty.deps, '#');
    expect(empty.history.replaceState).not.toHaveBeenCalled();
    const bare = makeUrl('#');
    writeHash(bare.deps, '');
    expect(bare.history.replaceState).not.toHaveBeenCalled();
  });

  it('6.2-11 closing strips the crew keys; switching to a group room writes its room link', () => {
    const url = makeUrl('#desktop');
    const room = makeRoomStore();
    installSync(url, room);

    room.set({ activeProfileAgent: 'a1' });
    room.set({ activeProfileAgent: null });
    expect(url.location.hash).toBe('#desktop');
    expect(url.urls()[1]).toBe('/hxi/?q=1#desktop');

    room.set({ activeProfileAgent: 'a1' });
    expect(url.location.hash).toBe('#desktop&view=crew&agent=a1');
    room.set({ activeProfileThreadId: 't1' });
    // AD-1308 S3d (P4, S3d-D5): a room with a thread override has a link, so the switch writes it where 2a stripped the crew link; the writes stay four.
    expect(url.location.hash).toBe('#desktop&view=room&thread=t1');
    expect(url.history.replaceState).toHaveBeenCalledTimes(4);

    // A hash that is neither a crew nor a room link is not touched.
    const other = makeUrl('#view=wardroom');
    const openRoom = makeRoomStore({ agent: 'a1', thread: null });
    installSync(other, openRoom);
    openRoom.set({ activeProfileAgent: null });
    expect(other.history.replaceState).not.toHaveBeenCalled();
    expect(other.location.hash).toBe('#view=wardroom');
  });

  it('6.2-12 an unlinkable id writes nothing and strips a previous crew link', () => {
    const url = makeUrl('#view=crew&agent=a1');
    const room = makeRoomStore({ agent: 'a1', thread: null });
    installSync(url, room);

    // AD-1308 S3b (F61): ids holding compact or desktop are linkable now; these ids fail the link rule.
    room.set({ activeProfileAgent: 'a'.repeat(129) });
    expect(url.urls()).toEqual(['/hxi/?q=1']);
    expect(url.location.hash).toBe('');

    // With no crew link to strip, an unlinkable id writes nothing at all.
    for (const id of ['a\uD800', 'a'.repeat(129), ' padded']) {
      const bare = makeUrl('#desktop');
      const bareRoom = makeRoomStore();
      installSync(bare, bareRoom);
      bareRoom.set({ activeProfileAgent: id });
      expect(bare.history.replaceState, id.slice(0, 12)).not.toHaveBeenCalled();
    }
  });
});

describe('installHashNavigation and onCrewLinkOutcome', () => {
  it('6.2-13 hashchange calls apply with the new hash, and the previous cleanup first', () => {
    const listeners = new Set<() => void>();
    const target = {
      addEventListener: vi.fn((_type: 'hashchange', listener: () => void): void => { listeners.add(listener); }),
      removeEventListener: vi.fn((_type: 'hashchange', listener: () => void): void => { listeners.delete(listener); }),
    };
    const fire = (): void => { for (const listener of [...listeners]) listener(); };
    const location = { hash: '' };
    const order: string[] = [];
    let runs = 0;
    const apply = vi.fn((hash: string) => {
      runs += 1;
      const run = runs;
      order.push(`apply${run} ${hash}`);
      return () => { order.push(`cleanup${run}`); };
    });
    const initial = vi.fn((): void => { order.push('initial'); });

    const stop = installHashNavigation({ target, location, apply, initial });
    expect(target.addEventListener).toHaveBeenCalledWith('hashchange', expect.any(Function));
    // Nothing runs at install: the boot hash is the caller's own effect.
    expect(apply).not.toHaveBeenCalled();
    expect(initial).not.toHaveBeenCalled();

    location.hash = '#view=crew&agent=a1';
    fire();
    location.hash = '#view=crew&agent=a2';
    fire();
    expect(order).toEqual(['initial', 'apply1 #view=crew&agent=a1', 'cleanup1', 'apply2 #view=crew&agent=a2']);

    stop();
    expect(order).toEqual(
      ['initial', 'apply1 #view=crew&agent=a1', 'cleanup1', 'apply2 #view=crew&agent=a2', 'cleanup2'],
    );
    expect(initial).toHaveBeenCalledTimes(1);
    expect(listeners.size).toBe(0);
    fire();
    expect(apply).toHaveBeenCalledTimes(2);

    // With no hashchange, the teardown runs the boot application's cleanup once.
    const lone = vi.fn((): void => undefined);
    installHashNavigation({ target, location, apply, initial: lone })();
    expect(lone).toHaveBeenCalledTimes(1);
    expect(apply).toHaveBeenCalledTimes(2);
  });

  it('6.2-14 unknown_agent strips the crew keys; opened and unavailable change nothing', () => {
    const url = makeUrl('#desktop&view=crew&agent=ghost');
    const report = onCrewLinkOutcome(url.deps);

    report('opened');
    expect(url.history.replaceState).not.toHaveBeenCalled();

    // AD-1308 S3b-D4: an unavailable read keeps the link, so a later hashchange or reload can retry.
    report('unavailable');
    expect(url.history.replaceState).not.toHaveBeenCalled();
    expect(url.location.hash).toBe('#desktop&view=crew&agent=ghost');

    report('unknown_agent');
    expect(url.urls()).toEqual(['/hxi/?q=1#desktop']);
    expect(url.location.hash).toBe('#desktop');

    // The link is already gone: nothing more to strip.
    report('unknown_agent');
    expect(url.history.replaceState).toHaveBeenCalledTimes(1);

    // A hash that is not a crew link is never touched.
    const other = makeUrl('#view=wardroom');
    onCrewLinkOutcome(other.deps)('unknown_agent');
    expect(other.history.replaceState).not.toHaveBeenCalled();
  });
});
