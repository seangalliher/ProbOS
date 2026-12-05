/* ProbOS HXI — the room's address, slice 3b additions (AD-1308 slice 3b, 6.2)
 *
 * The same pure/DI fakes as roomUrl.ad1308s2.test.ts: a `history` that updates a mutable `location` the way
 * replaceState does, and a store with only the two fields the sync reads.
 */
import { describe, it, expect, vi } from 'vitest';

import { buildCrewRoomLink, crewHash, installRoomUrlSync, isLinkableCrewId, type UrlDeps } from '../roomUrl';
import { parseCrewDeepLink } from '../destinations';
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

// What 2a refused to link: each holds `compact` or `desktop` in its own text or in its encoding.
const SHELL_WORD_IDS = [
  'compact', 'desktop', 'Desktop-1', 'my-COMPACT', 'xdesktopx', 'a-Compact', '\u00ACompact', '\u00CDesktop',
  'x\u00ADESKTOP', ',ompact', '=esktop', 'compact-scout', 'desktop-scout',
];

describe('slice 3b: the address and the ids it can carry', () => {
  it('6.2-1 crewHash keeps an upper-case VIEW or Agent segment verbatim, and the readers read the written link', () => {
    const written = crewHash('#VIEW=agents&Agent=x', 'a1');
    // Another key for every reader, so it is kept in place and does not shadow the new one.
    expect(written).toBe('#VIEW=agents&Agent=x&view=crew&agent=a1');
    expect(parseCrewDeepLink(written)).toEqual({ kind: 'crew', agentId: 'a1' });
    // The link is no shell hint: it routes by device.
    expect(resolveEntryTarget(written, true)).toBe('mobile');
    expect(resolveEntryTarget(written, false)).toBe('desktop');
    // Removing the crew link strips the two keys it owns and nothing else.
    expect(crewHash(written, null)).toBe('#VIEW=agents&Agent=x');
    // An escaped key is still another spelling of the same key for a reader, so it is replaced.
    expect(crewHash('#%76iew=crew&%61gent=a1', 'a2')).toBe('#view=crew&agent=a2');
  });

  it('6.2-2 ids holding compact or desktop are linkable, and the link round-trips', () => {
    const loc = { origin: 'https://probos.example:8443', pathname: '/hxi/' };
    for (const id of SHELL_WORD_IDS) {
      const label = id.slice(0, 24);
      expect(isLinkableCrewId(id), label).toBe(true);
      const link = buildCrewRoomLink(loc, id);
      expect(link, label).toBe(`https://probos.example:8443/hxi/#view=crew&agent=${encodeURIComponent(id)}`);
      const hash = (link ?? '').slice((link ?? '').indexOf('#'));
      // The reader gives the id back, and the entry reader routes by device, never by the id.
      expect(parseCrewDeepLink(hash), label).toEqual({ kind: 'crew', agentId: id });
      expect(resolveEntryTarget(hash, true), label).toBe('mobile');
      expect(resolveEntryTarget(hash, false), label).toBe('desktop');
      expect(crewHash('', id), label).toBe(hash);
    }
  });

  it('6.2-3 installRoomUrlSync writes a link for desktop-scout and keeps a leading #desktop segment that still routes desktop', () => {
    const url = makeUrl('#desktop');
    const room = makeRoomStore();
    installSync(url, room);

    room.set({ activeProfileAgent: 'desktop-scout' });
    expect(url.urls()).toEqual(['/hxi/?q=1#desktop&view=crew&agent=desktop-scout']);
    expect(url.location.hash).toBe('#desktop&view=crew&agent=desktop-scout');
    expect(resolveEntryTarget(url.location.hash, true)).toBe('desktop');
    expect(parseCrewDeepLink(url.location.hash)).toEqual({ kind: 'crew', agentId: 'desktop-scout' });

    // Another id rewrites the link in place; the shell key stays where it was.
    room.set({ activeProfileAgent: 'compact-scout' });
    expect(url.location.hash).toBe('#desktop&view=crew&agent=compact-scout');
    expect(resolveEntryTarget(url.location.hash, true)).toBe('desktop');

    // With no shell key in front, the written link routes by device: the id is not one.
    const bare = makeUrl('');
    const bareRoom = makeRoomStore();
    installSync(bare, bareRoom);
    bareRoom.set({ activeProfileAgent: 'compact-scout' });
    expect(bare.location.hash).toBe('#view=crew&agent=compact-scout');
    expect(resolveEntryTarget(bare.location.hash, true)).toBe('mobile');
    expect(resolveEntryTarget(bare.location.hash, false)).toBe('desktop');
  });
});
