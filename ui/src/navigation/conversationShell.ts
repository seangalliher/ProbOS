/* ProbOS HXI — the conversation shell's presenter (AD-1308 slice 3b)
 *
 * Compact and Mobile have no quarters to open: a destination is shown as the conversation their pane holds. This
 * module resolves a DestinationRef for them with the outcomes openDestination gives the full App, and reads the
 * crew and room links of the address. The shell's own selection is INJECTED (`select`), so the module never writes the
 * desktop quarters' state, and it holds no React.
 */
import type { AD791aChatThreadView } from '../store/useStore';
import { getOrCreateAgentThread, readThreadPresence } from '../components/sidebar/threadApi';
import { applyCrewDeepLink, applyRoomDeepLink, validRoomId, type DestinationOutcome, type DestinationPresenter, type DestinationRef } from './destinations';
import { installHashNavigation } from './roomUrl';

type StoreHook = typeof import('../store/useStore').useStore;

export interface ConversationShellDeps {
  store: StoreHook;
  /** The shell's own selection: Compact sets activeThreadId; Mobile sets its local selection. */
  select: (threadId: string) => void;
  /** Injected in tests; production reads the threadApi function at call time (never at render). */
  getOrCreateAgentThread?: (agentId: string, signal?: AbortSignal) => Promise<AD791aChatThreadView | null>;
}

/**
 * Present a destination in the conversation pane (S3b-D3). Never calls openAgentProfile or openGroupChatThread, never
 * writes activeProfileAgent or activeProfileThreadId.
 *
 * `crew`: an agent the roster lacks is `unknown_agent` (no request). A hydrated 1:1 thread is selected at once;
 * otherwise the server's default thread is read once and, if it answered, hydrated and selected; a failed or
 * rejected read is `unavailable` and nothing is written. `room`: a room whose ids are outside validRoomId's domain is
 * `invalid` (nothing is selected); any other has its thread selected at once. `wardroom`: `unavailable` (this shell
 * has no Ward Room). An aborted signal never selects or writes.
 */
export function presentInConversationShell(
  ref: DestinationRef,
  deps: ConversationShellDeps,
  signal?: AbortSignal,
): DestinationOutcome | Promise<DestinationOutcome> {
  if (signal?.aborted) return 'unavailable';
  const state = deps.store.getState();
  switch (ref.kind) {
    case 'room':
      if (!validRoomId(ref.hostId) || !validRoomId(ref.threadId)) return 'invalid';
      deps.select(ref.threadId);
      return 'opened';
    case 'wardroom':
      // this shell has no Ward Room
      return 'unavailable';
    case 'crew': {
      const agentId = ref.agentId;
      if (!state.agents.has(agentId)) return 'unknown_agent';
      const cached = state.threadIdByAgent.get(agentId);
      if (cached !== undefined && cached !== '' && state.chatThreads.has(cached)) {
        deps.select(cached);
        return 'opened';
      }
      const read = deps.getOrCreateAgentThread ?? getOrCreateAgentThread;
      return read(agentId, signal).then(
        (thread): DestinationOutcome => {
          if (signal?.aborted || thread === null) return 'unavailable';
          const latest = deps.store.getState();
          latest.setChatThread(thread);
          latest.setThreadForAgent(agentId, thread.id);
          deps.select(thread.id);
          return 'opened';
        },
        (): DestinationOutcome => 'unavailable',
      );
    }
    default: {
      const unhandled: never = ref;
      throw new Error(`unknown destination: ${JSON.stringify(unhandled)}`);
    }
  }
}

/** `deferred()` is the presenter for one application of a link, which may wait for the roster: it presents only while the guard of `current()` taken when it was made still holds. `current()` returns a guard that is true until the next `present` or `cancel`. */
export interface ShellPresenter { present: DestinationPresenter; cancel(): void; deferred(): DestinationPresenter; current(): () => boolean }

/** Latest wins: each `present` aborts the one in flight; an outer signal aborts this one too; `cancel` aborts any. Each `present` and each `cancel` also advances an epoch that voids every `deferred()` presenter made before it. */
export function createShellPresenter(deps: ConversationShellDeps): ShellPresenter {
  let inFlight: AbortController | null = null;
  let epoch = 0;
  const cancel = (): void => {
    epoch += 1;
    inFlight?.abort();
    inFlight = null;
  };
  const present: DestinationPresenter = (ref, outer) => {
    epoch += 1;
    inFlight?.abort();
    const controller = new AbortController();
    inFlight = controller;
    const forward = (): void => controller.abort();
    if (outer?.aborted) controller.abort();
    else outer?.addEventListener('abort', forward, { once: true });
    const finish = (): void => {
      outer?.removeEventListener('abort', forward);
      if (inFlight === controller) inFlight = null;
    };
    const outcome = presentInConversationShell(ref, deps, controller.signal);
    if (typeof outcome === 'string') {
      finish();
      return outcome;
    }
    return outcome.finally(finish);
  };
  const current = (): (() => boolean) => {
    const made = epoch;
    return () => epoch === made;
  };
  const deferred = (): DestinationPresenter => {
    const isCurrent = current();
    return (ref, outer) => (isCurrent() ? present(ref, outer) : 'unavailable');
  };
  return { present, cancel, deferred, current };
}

/**
 * S3b-D9: the boot link, crew or room, and each hashchange's, each through its own `presenter.deferred()`. Reads only:
 * no history write, no other view. A room link asks the server once (S3d); its currentness comes from the same
 * presenter, so a pick in the sidebar after the application voids the link before it hydrates a thread.
 */
export function installConversationShellReaders(deps: {
  target: Parameters<typeof installHashNavigation>[0]['target'];
  location: { hash: string };
  store: StoreHook;
  presenter: Pick<ShellPresenter, 'deferred' | 'current'>;
}): () => void {
  const apply = (hash: string): (() => void) => {
    const stopCrew = applyCrewDeepLink(hash, { store: deps.store }, undefined, deps.presenter.deferred());
    // The guard and the presenter of the room link are taken in the same step, so both name the same moment.
    const isCurrent = deps.presenter.current();
    const present = deps.presenter.deferred();
    // The wrapper reads the threadApi binding when a room link is read, not at every application.
    const stopRoom = applyRoomDeepLink(
      hash,
      { store: deps.store, readThreadPresence: (threadId, signal) => readThreadPresence(threadId, signal), isCurrent },
      undefined,
      present,
    );
    return () => {
      stopCrew();
      stopRoom();
    };
  };
  return installHashNavigation({
    target: deps.target,
    location: deps.location,
    initial: apply(deps.location.hash),
    apply,
  });
}

/** The conversation's agent: the thread's first participant (AD-792's rule), else `fallback`. */
export function conversationAgentOf(
  threadId: string | null | undefined,
  chatThreads: ReadonlyMap<string, Pick<AD791aChatThreadView, 'participants'>>,
  fallback: string | null,
): string | null {
  if (threadId) {
    const thread = chatThreads.get(threadId);
    if (thread && thread.participants.length > 0) return thread.participants[0];
  }
  return fallback;
}
