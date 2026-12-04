/* ProbOS HXI — the room's address (AD-1308 slice 2a)
 *
 * PURE and dependency-injected, like deepLinkView.ts: the helpers that keep the
 * address bar's `view=crew&agent=<id>` segments in step with the crew room, and
 * that read them back. Every other hash segment (`desktop`, `compact`, ...) is
 * kept verbatim and in order. The address is written with replaceState, which
 * fires no `hashchange` and adds no history entry, so Back is unchanged.
 *
 * The location, history and store handles are INJECTED (never imported-and-
 * called at module top level), so tests pass trivial fakes.
 */
import { applyDeepLinkView } from '../deepLinkView';
import type { HXIState } from '../store/useStore';
import { applyCrewDeepLink, validCrewLinkId, type DestinationOutcome } from './destinations';

type StoreHook = typeof import('../store/useStore').useStore;
type SettingsHook = typeof import('../store/useSettingsStore').useSettingsStore;

const NO_CLEANUP = (): void => undefined;

const CREW_KEYS: ReadonlySet<string> = new Set(['view', 'agent']);

function unhash(hash: string): string {
  return hash.startsWith('#') ? hash.slice(1) : hash;
}

/** A segment's key as a reader sees it, lowercased. */
function keyOf(segment: string, first: boolean): string {
  return (new URLSearchParams(first ? segment : `&${segment}`).keys().next().value ?? '').toLowerCase();
}

function isEmptyHash(hash: string): boolean {
  return hash === '' || hash === '#';
}

/**
 * The hash with its crew segments set to `agentId`, or removed when `agentId`
 * is null. Setting replaces any `view` and `agent` segment and appends
 * `view=crew&agent=<encoded id>`. Removing strips both, only when the view is
 * `crew`: any other hash is returned as given. Every segment it keeps has the
 * same key and value for a reader, in the same order. Empty segments are
 * dropped, a bare segment such as `desktop` stays bare, and a kept `?`-led
 * segment which would become the first one gets an empty segment in front,
 * because a reader strips the `?` of the first segment only.
 */
export function crewHash(hash: string, agentId: string | null): string {
  if (agentId === null && !hashHasCrewView(hash)) return hash;
  const kept: string[] = [];
  let lead = false;
  unhash(hash).split('&').forEach((segment, index) => {
    if (segment === '' || CREW_KEYS.has(keyOf(segment, index === 0))) return;
    if (kept.length === 0 && index > 0 && segment.startsWith('?')) lead = true;
    kept.push(segment);
  });
  const segments = agentId === null ? kept : [...kept, 'view=crew', `agent=${encodeURIComponent(agentId)}`];
  return segments.length > 0 ? `#${lead ? '&' : ''}${segments.join('&')}` : '';
}

export function hashHasCrewView(hash: string): boolean {
  return new URLSearchParams(unhash(hash)).get('view')?.toLowerCase() === 'crew';
}

const LONE_SURROGATE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?:^|[^\uD800-\uDBFF])[\uDC00-\uDFFF]/;

/** An id the address can carry: slice 1's link rule, well-formed UTF-16 (encodeURIComponent throws on a lone surrogate), and no `compact` or `desktop` that entryRoute.ts would read as a shell hint (F15).
 * The word is looked for in the ENCODED id, because that is what the hash holds and what entryRoute.ts lowercases; an encoded byte can start the word (`%C2%ACompact`). */
export function isLinkableCrewId(id: string): boolean {
  return validCrewLinkId(id) && !LONE_SURROGATE.test(id) && !/compact|desktop/i.test(encodeURIComponent(id));
}

/** The id of the open 1:1 crew room. A group room (a thread override) has no link in 2a (S2-D10). */
export function crewRoomIdOf(state: Pick<HXIState, 'activeProfileAgent' | 'activeProfileThreadId'>): string | null {
  return state.activeProfileThreadId === null ? state.activeProfileAgent : null;
}

/** `<origin><pathname>#view=crew&agent=<id>`, or null for an id the address cannot carry. */
export function buildCrewRoomLink(loc: { origin: string; pathname: string }, agentId: string): string | null {
  return isLinkableCrewId(agentId)
    ? `${loc.origin}${loc.pathname}#view=crew&agent=${encodeURIComponent(agentId)}`
    : null;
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

/**
 * Keep the hash in step with the crew room. It does nothing at install: the
 * boot deep link must not be stripped before it decides. After that, a room
 * with a linkable id writes its link; any other change of room (closed, a group
 * room, an id that cannot be linked) strips a crew link that is still there.
 */
export function installRoomUrlSync(deps: UrlDeps & { store: StoreHook }): () => void {
  let prevId = crewRoomIdOf(deps.store.getState());
  return deps.store.subscribe((state) => {
    const id = crewRoomIdOf(state);
    if (id === prevId) return;
    prevId = id;
    if (id !== null && isLinkableCrewId(id)) {
      writeHash(deps, crewHash(deps.location.hash, id));
    } else if (hashHasCrewView(deps.location.hash)) {
      writeHash(deps, crewHash(deps.location.hash, null));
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

/** The outcome handler for applyCrewDeepLink: a link to an agent the roster lacks clears itself (F20). */
export function onCrewLinkOutcome(deps: UrlDeps): (outcome: DestinationOutcome) => void {
  return (outcome) => {
    if (outcome === 'unknown_agent' && hashHasCrewView(deps.location.hash)) {
      writeHash(deps, crewHash(deps.location.hash, null));
    }
  };
}

/** The readers of the address: the boot crew link and each hash typed into the address bar. One owner: the boot application's cleanup is the first one the hashchange reader calls. */
export function installAddressReaders(deps: UrlDeps & {
  target: Parameters<typeof installHashNavigation>[0]['target'];
  store: StoreHook;
  settings: SettingsHook;
}): () => void {
  return installHashNavigation({
    target: deps.target,
    location: deps.location,
    initial: applyCrewDeepLink(deps.location.hash, { store: deps.store }, onCrewLinkOutcome(deps)),
    apply: (hash) => {
      applyDeepLinkView(hash, { store: deps.store, settings: deps.settings });
      return applyCrewDeepLink(hash, { store: deps.store }, onCrewLinkOutcome(deps));
    },
  });
}
