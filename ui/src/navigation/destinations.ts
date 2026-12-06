/* ProbOS HXI — destinations (AD-1308 slice 1)
 *
 * A PURE, dependency-injected module that opens a place in the HXI BY IDENTITY
 * through the EXISTING store initializers (openAgentProfile, openGroupChatThread,
 * openWardRoom). A reference is an identity (`{kind: 'crew', agentId}`), never a
 * coordinate: no orb index, DOM node or screen position crosses this boundary.
 * It adds no store state.
 *
 * The store handle is INJECTED (never imported-and-called at module top level)
 * so tests pass trivial recording fakes — no React, no jsdom. The production
 * binding is navigate.ts.
 */
import { hostAgentId } from '../components/chats/chatFilters';
import type { ThreadPresence } from '../components/sidebar/threadApi';
import type { Agent } from '../store/types';

// Type-only reference to the real store hook, as deepLinkView.ts: erased at
// compile time, so this module's runtime graph holds no store import.
type StoreHook = typeof import('../store/useStore').useStore;

/** A destination is an identity, never a coordinate. */
export type DestinationRef =
  | { kind: 'crew'; agentId: string }
  | { kind: 'room'; hostId: string; threadId: string }
  | { kind: 'wardroom'; channelId?: string };

/** `unknown_agent`: a crew reference whose agent is not in the roster; nothing was opened.
 *  `unknown_room`: the server says the thread does not exist; nothing was opened, and a link naming it is cleared.
 *  `unavailable`: the place could not be reached now, or the link was superseded before it could open; nothing was opened, and a link naming it is kept.
 *  `invalid`: the reference was refused (an id outside the domain) or names a thread with no crew host; nothing was opened, and a link naming it is cleared. */
export type DestinationOutcome = 'opened' | 'unknown_agent' | 'unknown_room' | 'unavailable' | 'invalid';

/** AD-1308 S3b: one shell's way of presenting a destination. The full App's is navigate(); Compact and Mobile have theirs
 *  (conversationShell.ts). A string result is final at return. A promise never rejects by contract; `signal` aborts it. */
export type DestinationPresenter = (ref: DestinationRef, signal?: AbortSignal) => DestinationOutcome | Promise<DestinationOutcome>;

/** Injected store handle. Production passes the real hook (navigate.ts); tests pass fakes. */
export interface DestinationDeps { store: StoreHook }

// The bound the store puts on a message receipt's identifiers (addAgentMessage).
const MAX_AGENT_ID_LENGTH = 128;

// The widest bound any producer of a room reference already checks (the notification reader, threadApi.ts).
const MAX_ROOM_ID_LENGTH = 256;

const NO_CLEANUP = (): void => undefined;

/**
 * Open a destination through the existing store initializers, reading the store
 * once. A `crew` reference opens only an agent the roster holds (S1-D2); a
 * `room` reference opens only when both its ids pass validRoomId, else it is
 * `invalid` (S3d-D4); a `wardroom` reference opens the Ward Room, naming a
 * channel only when it holds one and that channel id passes the same rule
 * (S3d-D9). Calls no other action and sets no state itself.
 */
export function openDestination(ref: DestinationRef, deps: DestinationDeps): DestinationOutcome {
  const state = deps.store.getState();
  switch (ref.kind) {
    case 'crew':
      if (!state.agents.has(ref.agentId)) return 'unknown_agent';
      state.openAgentProfile(ref.agentId);
      return 'opened';
    case 'room':
      if (!validRoomId(ref.hostId) || !validRoomId(ref.threadId)) return 'invalid';
      state.openGroupChatThread(ref.hostId, ref.threadId);
      return 'opened';
    case 'wardroom':
      if (ref.channelId !== undefined && !validRoomId(ref.channelId)) return 'invalid';
      if (ref.channelId === undefined) {
        void state.openWardRoom();
      } else {
        void state.openWardRoom(ref.channelId);
      }
      return 'opened';
    default: {
      const unhandled: never = ref;
      throw new Error(`unknown destination: ${JSON.stringify(unhandled)}`);
    }
  }
}

/**
 * The orb's index-to-identity step (S1-D11): the one place an instance index
 * becomes an agent id. `null` unless `instanceId` is an integer inside the list.
 */
export function crewRefForInstance(
  agents: readonly Agent[],
  instanceId: number | undefined,
): DestinationRef | null {
  if (instanceId === undefined || !Number.isInteger(instanceId)
    || instanceId < 0 || instanceId >= agents.length) return null;
  return { kind: 'crew', agentId: agents[instanceId].id };
}

/** The id rule of a crew link (S1-D2): non-empty, at most 128 characters, unpadded, free of control characters. The reader below and the address (roomUrl.ts) share it. */
export function validCrewLinkId(id: string): boolean {
  return id.length > 0 && id.length <= MAX_AGENT_ID_LENGTH
    && id.trim() === id && !/[\u0000-\u001f\u007f]/.test(id);
}

const LONE_SURROGATE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?:^|[^\uD800-\uDBFF])[\uDC00-\uDFFF]/;

/** An id a link can carry: slice 1's link rule and well-formed UTF-16 (encodeURIComponent throws on a lone surrogate): every well-formed id; the entry reader routes on keys (S3b-D1). The room link reader below and the address (roomUrl.ts) share it. */
export function isLinkableId(id: string): boolean {
  return validCrewLinkId(id) && !LONE_SURROGATE.test(id);
}

/** S3d-D4: 1 to 256 characters, no control character (U+0000 to U+001F, U+007F). The domain a room or Ward Room reference's ids must be in. */
export function validRoomId(id: unknown): id is string {
  return typeof id === 'string' && id.length > 0 && id.length <= MAX_ROOM_ID_LENGTH
    && !/[\u0000-\u001f\u007f]/.test(id);
}

/**
 * Parse a URL hash into a crew reference. PURE — no store access.
 *
 * Strips a single leading `#`, reads `view` and `agent` via `URLSearchParams`.
 * `view` is case-insensitive and the id is exact. Returns `null` unless `view`
 * is `crew` and `agent` is a well-formed id (non-empty, at most 128 characters,
 * unpadded, no control character). `'#view=crew&agent=a1'` and
 * `'#desktop&view=crew&agent=a1'` both resolve; `'#view=crew'` does not.
 */
export function parseCrewDeepLink(hash: string): DestinationRef | null {
  const stripped = hash.startsWith('#') ? hash.slice(1) : hash;
  const params = new URLSearchParams(stripped);
  if (params.get('view')?.toLowerCase() !== 'crew') return null;
  const agentId = params.get('agent');
  return agentId !== null && validCrewLinkId(agentId) ? { kind: 'crew', agentId } : null;
}

/**
 * Parse a URL hash into the thread of a room link, `#view=room&thread=<id>`
 * (AD-1308 S3d-D7). PURE — no store access. `view` is case-insensitive and the
 * id is exact: it must pass isLinkableId. `'#desktop&view=room&thread=t1'`
 * resolves; a `thread` under any other `view`, or `'#view=room'`, does not. The
 * host is not in the link: it is derived from the thread when it is read.
 */
export function parseRoomDeepLink(hash: string): { threadId: string } | null {
  const stripped = hash.startsWith('#') ? hash.slice(1) : hash;
  const params = new URLSearchParams(stripped);
  if (params.get('view')?.toLowerCase() !== 'room') return null;
  const threadId = params.get('thread');
  return threadId !== null && isLinkableId(threadId) ? { threadId } : null;
}

/**
 * Parse the hash and open the crew room it names, once. The hash is applied at
 * boot, before the WebSocket snapshot has filled the roster, so an immediate
 * check would always refuse: with an empty roster this waits for the first
 * non-empty one and decides on it. It never opens twice, and never opens after
 * that first non-empty roster. With no crew link it subscribes to nothing.
 * Returns the cleanup for the caller's effect.
 *
 * `onOutcome`, when given, is called exactly once with the decision's result
 * at the moment it decides: at once, or after the first non-empty roster. It is
 * never called when the hash holds no crew link, or after the cleanup ran.
 *
 * `present`, when given, decides in place of openDestination (AD-1308 S3b): it
 * is called once, with the parsed reference and a fresh AbortSignal. A string
 * result is delivered at once, as above. A promise result is delivered when it
 * settles, unless the cleanup ran first; a rejection is delivered as
 * `unavailable`. The cleanup, on every path, unsubscribes while still waiting,
 * marks the link cancelled and aborts the signal.
 */
export function applyCrewDeepLink(
  hash: string,
  deps: DestinationDeps,
  onOutcome?: (outcome: DestinationOutcome) => void,
  present?: DestinationPresenter,
): () => void {
  const ref = parseCrewDeepLink(hash);
  if (ref === null) return NO_CLEANUP;
  return decideOnceOnRoster(deps, onOutcome, (signal) => (present ? present(ref, signal) : openDestination(ref, deps)));
}

/**
 * The mechanism both link appliers share. `decide` runs once, with the link's
 * AbortSignal: at once when the roster holds an agent, else after the first
 * non-empty roster. A string result is delivered to `onOutcome` at once; a
 * promise result when it settles, unless the cleanup ran first; a rejection is
 * delivered as `unavailable`. The cleanup, on every path, unsubscribes while
 * still waiting, marks the link cancelled and aborts the signal.
 */
function decideOnceOnRoster(
  deps: DestinationDeps,
  onOutcome: ((outcome: DestinationOutcome) => void) | undefined,
  decide: (signal: AbortSignal) => DestinationOutcome | Promise<DestinationOutcome>,
): () => void {
  const controller = new AbortController();
  let phase: 'waiting' | 'decided' | 'cancelled' = 'decided';
  let unsubscribe = NO_CLEANUP;
  const run = (): void => {
    const result = decide(controller.signal);
    if (typeof result === 'string') {
      onOutcome?.(result);
      return;
    }
    void result.then(
      (outcome) => { if (phase !== 'cancelled') onOutcome?.(outcome); },
      () => { if (phase !== 'cancelled') onOutcome?.('unavailable'); },
    );
  };
  const cleanup = (): void => {
    if (phase === 'waiting') unsubscribe();
    phase = 'cancelled';
    controller.abort();
  };
  if (deps.store.getState().agents.size > 0) {
    run();
    return cleanup;
  }
  phase = 'waiting';
  unsubscribe = deps.store.subscribe((state) => {
    if (phase !== 'waiting' || state.agents.size === 0) return;
    phase = 'decided';
    unsubscribe();
    // The snapshot handler that filled the roster is still running: open after it returns, so no other action writes inside it.
    queueMicrotask(() => {
      if (phase !== 'decided') return;
      run();
    });
  });
  return cleanup;
}

/** AD-1308 S3d: the deps of a room link: the store, and the server's answer for one thread, injected so tests and the shells choose it. */
export interface RoomLinkDeps extends DestinationDeps {
  readThreadPresence: (threadId: string, signal?: AbortSignal) => Promise<ThreadPresence>;
  /** Optional: the full App passes one bound to the address (a room link is current while the address still names its thread), a shell passes the epoch it captured at this application; the open-room pair is a further check, never the only one. */
  isCurrent?: () => boolean;
}

/**
 * Parse the hash and open the room it names, once (AD-1308 S3d-D3, S3d-D8). The
 * twin of applyCrewDeepLink: the same waiting for the roster, the same
 * once-only decision and the same cleanup and outcome delivery, with its
 * `onOutcome` and `present` (which gets `{ kind: 'room', hostId, threadId }`
 * and the signal). With no room link it subscribes to nothing and reads nothing.
 * The link is superseded when its signal is aborted, when the optional
 * `deps.isCurrent()` returns false, or when the open room differs from the one
 * recorded at the read's start.
 *
 * Once the roster is there it records which room is open (`activeProfileAgent`,
 * `activeProfileThreadId`) and asks the server for the thread, once. A link that
 * has been superseded by the time the answer arrives is `unavailable`, whatever
 * the answer, and nothing is written. Otherwise `missing` is `unknown_room`;
 * `unavailable`, or a read that rejects, is `unavailable`; both write nothing.
 * `found`: if the thread has no crew host in the roster (hostAgentId) it is `invalid`;
 * otherwise the thread is hydrated with `setChatThread`, the link is checked
 * once more (a store observer may have superseded it during that write), and
 * then it is presented and the presenter's outcome is delivered. Once the
 * cleanup has run, a late answer writes and opens nothing.
 */
export function applyRoomDeepLink(
  hash: string,
  deps: RoomLinkDeps,
  onOutcome?: (outcome: DestinationOutcome) => void,
  present?: DestinationPresenter,
): () => void {
  const link = parseRoomDeepLink(hash);
  if (link === null) return NO_CLEANUP;
  return decideOnceOnRoster(deps, onOutcome, (signal) => {
    const { activeProfileAgent, activeProfileThreadId } = deps.store.getState();
    const superseded = (): boolean => {
      const current = deps.store.getState();
      return signal.aborted
        || deps.isCurrent?.() === false
        || current.activeProfileAgent !== activeProfileAgent
        || current.activeProfileThreadId !== activeProfileThreadId;
    };
    return deps.readThreadPresence(link.threadId, signal).then(
      (presence): DestinationOutcome | Promise<DestinationOutcome> => {
        if (superseded()) return 'unavailable';
        if (presence.kind === 'missing') return 'unknown_room';
        if (presence.kind === 'unavailable') return 'unavailable';
        const state = deps.store.getState();
        const hostId = hostAgentId(presence.thread, state.agents);
        if (hostId === null) return 'invalid';
        state.setChatThread(presence.thread);
        if (superseded()) return 'unavailable';
        const ref: DestinationRef = { kind: 'room', hostId, threadId: link.threadId };
        return present ? present(ref, signal) : openDestination(ref, deps);
      },
      (): DestinationOutcome => 'unavailable',
    );
  });
}
