/* ProbOS HXI — destinations (AD-1308 slice 1)
 *
 * A PURE, dependency-injected module that opens a place in the HXI BY IDENTITY
 * through the EXISTING store initializers (openAgentProfile, openGroupChatThread).
 * A reference is an identity (`{kind: 'crew', agentId}`), never a coordinate: no
 * orb index, DOM node or screen position crosses this boundary. It adds no
 * store state.
 *
 * The store handle is INJECTED (never imported-and-called at module top level)
 * so tests pass trivial recording fakes — no React, no jsdom. The production
 * binding is navigate.ts.
 */
import type { Agent } from '../store/types';

// Type-only reference to the real store hook, as deepLinkView.ts: erased at
// compile time, so this module's runtime graph holds no store import.
type StoreHook = typeof import('../store/useStore').useStore;

/** A destination is an identity, never a coordinate. */
export type DestinationRef =
  | { kind: 'crew'; agentId: string }
  | { kind: 'room'; hostId: string; threadId: string };

/** `unknown_agent`: a crew reference whose agent is not in the roster; nothing was opened. */
export type DestinationOutcome = 'opened' | 'unknown_agent';

/** Injected store handle. Production passes the real hook (navigate.ts); tests pass fakes. */
export interface DestinationDeps { store: StoreHook }

// The bound the store puts on a message receipt's identifiers (addAgentMessage).
const MAX_AGENT_ID_LENGTH = 128;

const NO_CLEANUP = (): void => undefined;

/**
 * Open a destination through the existing store initializers, reading the store
 * once. A `crew` reference opens only an agent the roster holds (S1-D2); a
 * `room` reference opens as given (S1-D2). Calls no other action and sets no
 * state itself.
 */
export function openDestination(ref: DestinationRef, deps: DestinationDeps): DestinationOutcome {
  const state = deps.store.getState();
  switch (ref.kind) {
    case 'crew':
      if (!state.agents.has(ref.agentId)) return 'unknown_agent';
      state.openAgentProfile(ref.agentId);
      return 'opened';
    case 'room':
      state.openGroupChatThread(ref.hostId, ref.threadId);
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
 * Parse the hash and open the crew room it names, once. The hash is applied at
 * boot, before the WebSocket snapshot has filled the roster, so an immediate
 * check would always refuse: with an empty roster this waits for the first
 * non-empty one and decides on it. It never opens twice, and never opens after
 * that first non-empty roster. With no crew link it subscribes to nothing.
 * Returns the cleanup for the caller's effect.
 *
 * `onOutcome`, when given, is called exactly once with openDestination's result
 * at the moment it decides: at once, or after the first non-empty roster. It is
 * never called when the hash holds no crew link, or after the cleanup ran.
 */
export function applyCrewDeepLink(
  hash: string,
  deps: DestinationDeps,
  onOutcome?: (outcome: DestinationOutcome) => void,
): () => void {
  const ref = parseCrewDeepLink(hash);
  if (ref === null) return NO_CLEANUP;
  if (deps.store.getState().agents.size > 0) {
    const outcome = openDestination(ref, deps);
    onOutcome?.(outcome);
    return NO_CLEANUP;
  }
  let phase: 'waiting' | 'decided' | 'cancelled' = 'waiting';
  const unsubscribe = deps.store.subscribe((state) => {
    if (phase !== 'waiting' || state.agents.size === 0) return;
    phase = 'decided';
    unsubscribe();
    // The snapshot handler that filled the roster is still running: open after it returns, so no other action writes inside it.
    queueMicrotask(() => {
      if (phase !== 'decided') return;
      const outcome = openDestination(ref, deps);
      onOutcome?.(outcome);
    });
  });
  return () => {
    if (phase === 'waiting') unsubscribe();
    phase = 'cancelled';
  };
}
