/* ProbOS HXI — the room's address (AD-1308 slice 2a; every room by identity, slice 3d)
 *
 * PURE and dependency-injected, like deepLinkView.ts: the helpers that keep the
 * address bar's `view=crew&agent=<id>` or `view=room&thread=<id>` segments in
 * step with the open room, and that read them back. Every other hash segment
 * (`desktop`, `compact`, ...) is kept verbatim and in order. The address is
 * written with replaceState, which fires no `hashchange` and adds no history
 * entry, so Back is unchanged.
 *
 * The location, history and store handles are INJECTED (never imported-and-
 * called at module top level), so tests pass trivial fakes.
 */
import { readThreadPresence } from '../components/sidebar/threadApi';
import { applyDeepLinkView } from '../deepLinkView';
import type { HXIState } from '../store/useStore';
import {
  applyCrewDeepLink,
  applyRoomDeepLink,
  isLinkableId,
  parseCrewDeepLink,
  parseRoomDeepLink,
  type DestinationOutcome,
} from './destinations';

type StoreHook = typeof import('../store/useStore').useStore;
type SettingsHook = typeof import('../store/useSettingsStore').useSettingsStore;

const NO_CLEANUP = (): void => undefined;

const ROOM_KEYS: ReadonlySet<string> = new Set(['view', 'agent', 'thread']);

function unhash(hash: string): string {
  return hash.startsWith('#') ? hash.slice(1) : hash;
}

/** A segment's key as a reader sees it. */
function keyOf(segment: string, first: boolean): string {
  return new URLSearchParams(first ? segment : `&${segment}`).keys().next().value ?? '';
}

function isEmptyHash(hash: string): boolean {
  return hash === '' || hash === '#';
}

/** What the address bar names (S3d-D5): a crew member's 1:1 room by its agent, any other room by its thread. */
export type RoomAddress = { kind: 'crew'; agentId: string } | { kind: 'room'; threadId: string };

/**
 * The hash with its crew segments set to `agentId`, or removed when `agentId`
 * is null: roomHash with a crew address. Setting replaces any `view`, `agent`
 * and `thread` segment and appends `view=crew&agent=<encoded id>`. Removing
 * strips them, only when the view is `crew` or `room`: any other hash is
 * returned as given. Every segment it keeps has the
 * same key and value for a reader, in the same order. Empty segments are
 * dropped, a bare segment such as `desktop` stays bare, and a kept `?`-led
 * segment which would become the first one gets an empty segment in front,
 * because a reader strips the `?` of the first segment only.
 */
export function crewHash(hash: string, agentId: string | null): string {
  return roomHash(hash, agentId === null ? null : { kind: 'crew', agentId });
}

/**
 * S3d-D5. Set: drop every `view`, `agent` and `thread` segment and append the address's pair, `view=crew&agent=<id>`
 * or `view=room&thread=<id>`, with the id encoded. Null: drop them only when `view` is `crew` or `room`. The segments
 * it keeps are kept as crewHash keeps them.
 */
export function roomHash(hash: string, address: RoomAddress | null): string {
  if (address === null && !hashHasCrewView(hash) && !hashHasRoomView(hash)) return hash;
  const kept: string[] = [];
  let lead = false;
  unhash(hash).split('&').forEach((segment, index) => {
    if (segment === '' || ROOM_KEYS.has(keyOf(segment, index === 0))) return;
    if (kept.length === 0 && index > 0 && segment.startsWith('?')) lead = true;
    kept.push(segment);
  });
  const key = address?.kind === 'crew' ? 'agent' : 'thread';
  const segments = address === null ? kept : [...kept, `view=${address.kind}`, `${key}=${encodeURIComponent(idOf(address))}`];
  return segments.length > 0 ? `#${lead ? '&' : ''}${segments.join('&')}` : '';
}

export function hashHasCrewView(hash: string): boolean {
  return new URLSearchParams(unhash(hash)).get('view')?.toLowerCase() === 'crew';
}

export function hashHasRoomView(hash: string): boolean {
  return new URLSearchParams(unhash(hash)).get('view')?.toLowerCase() === 'room';
}

export { isLinkableId };

/** An id the address can carry: slice 1's link rule and well-formed UTF-16 (encodeURIComponent throws on a lone surrogate): every well-formed id; the entry reader routes on keys (S3b-D1). */
export const isLinkableCrewId = isLinkableId;

/** The id of the open 1:1 crew room. A room with a thread override has a room address instead (roomAddressOf, S3d-D5). */
export function crewRoomIdOf(state: Pick<HXIState, 'activeProfileAgent' | 'activeProfileThreadId'>): string | null {
  return state.activeProfileThreadId === null ? state.activeProfileAgent : null;
}

/** S3d-D5. Closed: null. No override: the 1:1, by its agent. Any override, an empty one included: the room, by its thread. */
export function roomAddressOf(state: Pick<HXIState, 'activeProfileAgent' | 'activeProfileThreadId'>): RoomAddress | null {
  if (state.activeProfileAgent === null) return null;
  return state.activeProfileThreadId === null
    ? { kind: 'crew', agentId: state.activeProfileAgent }
    : { kind: 'room', threadId: state.activeProfileThreadId };
}

function idOf(address: RoomAddress): string {
  return address.kind === 'crew' ? address.agentId : address.threadId;
}

/** `<origin><pathname>#view=crew&agent=<id>` or `#view=room&thread=<id>`, or null for an id the address cannot carry. */
export function buildRoomLink(loc: { origin: string; pathname: string }, address: RoomAddress): string | null {
  return isLinkableId(idOf(address)) ? `${loc.origin}${loc.pathname}${roomHash('', address)}` : null;
}

/** `<origin><pathname>#view=crew&agent=<id>`, or null for an id the address cannot carry. */
export function buildCrewRoomLink(loc: { origin: string; pathname: string }, agentId: string): string | null {
  return buildRoomLink(loc, { kind: 'crew', agentId });
}

export interface UrlDeps {
  location: { hash: string; pathname: string; search: string };
  history: { state: unknown; replaceState(data: unknown, unused: string, url?: string): void };
}

/** Replace the hash in place; writes nothing when it would not change. */
export function writeHash(deps: UrlDeps, nextHash: string): void {
  const { location, history } = deps;
  if (nextHash === location.hash || (isEmptyHash(nextHash) && isEmptyHash(location.hash))) return;
  history.replaceState(history.state, '', location.pathname + location.search + nextHash);
}

/** What the sync compares: `crew:<id>`, `room:<id>` or null. */
function addressKey(address: RoomAddress | null): string | null {
  return address === null ? null : `${address.kind}:${idOf(address)}`;
}

/**
 * Keep the hash in step with the open room. It does nothing at install: the
 * boot deep link must not be stripped before it decides. After that, a change of
 * room whose id is linkable writes its link (a 1:1 by its agent, any other room
 * by its thread); any other change (closed, an id that cannot be linked) strips
 * a crew or room link that is still there.
 */
export function installRoomUrlSync(deps: UrlDeps & { store: StoreHook }): () => void {
  let prevKey = addressKey(roomAddressOf(deps.store.getState()));
  return deps.store.subscribe((state) => {
    const address = roomAddressOf(state);
    const key = addressKey(address);
    if (key === prevKey) return;
    prevKey = key;
    if (address !== null && isLinkableId(idOf(address))) {
      writeHash(deps, roomHash(deps.location.hash, address));
    } else if (hashHasCrewView(deps.location.hash) || hashHasRoomView(deps.location.hash)) {
      writeHash(deps, roomHash(deps.location.hash, null));
    }
  });
}

/**
 * Run `apply` on each `hashchange` with the new hash, after the previous run's
 * cleanup. Nothing runs at install: the boot hash is the caller's own effect,
 * and `initial` is the cleanup of that application, made before the install. It
 * is the first cleanup: the first `hashchange` runs it before the first `apply`,
 * and the returned teardown runs it when no `hashchange` happened.
 * Returns the cleanup that removes the listener and runs the last cleanup.
 */
export function installHashNavigation(deps: {
  target: {
    addEventListener(type: 'hashchange', listener: () => void): void;
    removeEventListener(type: 'hashchange', listener: () => void): void;
  };
  location: { hash: string };
  apply: (hash: string) => () => void;
  initial?: () => void;
}): () => void {
  let cleanup = deps.initial ?? NO_CLEANUP;
  const onHashChange = (): void => {
    cleanup();
    cleanup = deps.apply(deps.location.hash);
  };
  deps.target.addEventListener('hashchange', onHashChange);
  return () => {
    deps.target.removeEventListener('hashchange', onHashChange);
    cleanup();
  };
}

/**
 * The outcome handler for applyCrewDeepLink and applyRoomDeepLink: a link to an agent the roster lacks (F20), or to a
 * room the server lacks or no crew member can host (S3d-D3), clears itself while the hash still names that kind of
 * link. A room the server could not be asked about (`unavailable`) keeps its link. Given `applied`, the hash the link
 * was parsed from, an outcome clears the address only while it still names that outcome's own link (the same agent, or
 * the same thread): a stale link's answer never clears the address of the room that is open now.
 */
export function onLinkOutcome(deps: UrlDeps, applied?: string): (outcome: DestinationOutcome) => void {
  return (outcome) => {
    const { hash } = deps.location;
    let stale: boolean;
    if (outcome === 'unknown_agent') {
      if (applied === undefined) {
        stale = hashHasCrewView(hash);
      } else {
        const now = parseCrewDeepLink(hash);
        const own = parseCrewDeepLink(applied);
        stale = now?.kind === 'crew' && own?.kind === 'crew' && now.agentId === own.agentId;
      }
    } else if (outcome === 'unknown_room' || outcome === 'invalid') {
      if (applied === undefined) {
        stale = hashHasRoomView(hash);
      } else {
        const now = parseRoomDeepLink(hash)?.threadId ?? null;
        stale = now !== null && now === (parseRoomDeepLink(applied)?.threadId ?? null);
      }
    } else {
      stale = false;
    }
    if (stale) writeHash(deps, roomHash(hash, null));
  };
}

/** The name slice 2a gave onLinkOutcome. */
export const onCrewLinkOutcome = onLinkOutcome;

/** The readers of the address: the boot link, crew or room, and each hash typed into the address bar. One owner: the boot application's cleanup is the first one the hashchange reader calls. */
export function installAddressReaders(deps: UrlDeps & {
  target: Parameters<typeof installHashNavigation>[0]['target'];
  store: StoreHook;
  settings: SettingsHook;
}): () => void {
  const applyLinks = (hash: string): (() => void) => {
    const crew = applyCrewDeepLink(hash, { store: deps.store }, onLinkOutcome(deps, hash));
    // The sync rewrites the address on every room change, so the link stays current only while the address still names its thread.
    const linkThread = parseRoomDeepLink(hash)?.threadId;
    // The wrapper reads the threadApi binding when a room link is read, not at every application.
    const room = applyRoomDeepLink(
      hash,
      {
        store: deps.store,
        readThreadPresence: (threadId, signal) => readThreadPresence(threadId, signal),
        isCurrent: () => parseRoomDeepLink(deps.location.hash)?.threadId === linkThread,
      },
      onLinkOutcome(deps, hash),
    );
    return () => {
      crew();
      room();
    };
  };
  return installHashNavigation({
    target: deps.target,
    location: deps.location,
    initial: applyLinks(deps.location.hash),
    apply: (hash) => {
      applyDeepLinkView(hash, { store: deps.store, settings: deps.settings });
      return applyLinks(hash);
    },
  });
}
