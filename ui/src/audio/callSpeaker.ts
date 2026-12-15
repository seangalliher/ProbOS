/** BF-1027 (#1961): one open HXI plays a live call's audio.
 *
 *  The once-only speech guard (BF-718's ledger, BF-765) and the speech queue (AD-1291) are per document
 *  on purpose, so two tabs on one call each spoke every agent message. This module elects one player per
 *  call thread across the tabs and windows of one browser profile at one address, with a Web Lock named
 *  after the thread. The browser releases a lock when its tab closes or crashes, so a waiting tab takes
 *  over without a lease or a heartbeat. A tab takes the call from another only on the Captain's action in
 *  it (start the call, send into it, or "Play here instead"): joining or reconnecting never steals.
 *
 *  Deliberately IMPORTLESS, like `speechLedgerStore`: the global vitest setup resets it, and `setupFiles`
 *  is evaluated before a test file's `vi.mock` hoisting. Where `navigator.locks` is absent (an insecure
 *  context such as plain http on a LAN address, or jsdom) every tab plays as before: role 'unsupported'. */

export type CallSpeakerRole = 'unsupported' | 'none' | 'speaker' | 'elsewhere' | 'claiming';
type SeatRole = 'none' | 'speaker' | 'elsewhere' | 'claiming';

export interface CallSpeaker {
  /** Join the election for `threadId`; ref-counted per thread in this document. `takeOverOnJoin` takes the
   *  call from another tab (the Captain started it here). Returns `leave`, which is idempotent. */
  join(threadId: string, takeOverOnJoin?: boolean): () => void;
  /** Take the call for a thread this document has joined. False when it has not joined (no seat). */
  takeOver(threadId: string): boolean;
  role(threadId: string | null | undefined): CallSpeakerRole;
  subscribe(listener: () => void): () => void;
  /** Leave every thread at once (the test reset). */
  releaseAll(): void;
}

interface Seat {
  refs: number;
  role: SeatRole;
  /** Resolves the held lock's callback promise, which releases the lock. */
  release: (() => void) | null;
  /** Drops this document's queued (not yet granted) request. */
  abort: AbortController | null;
  /** Bumped by every new request and by leave; a callback or rejection of an older request is ignored. */
  ticket: number;
}

export function callSpeakerLockName(threadId: string): string {
  return `probos-call-speaker:${threadId}`;
}

/** Only a tab that plays the call, or one that cannot know, may speak the call or listen for it. */
export function mayPlayCallAudio(role: CallSpeakerRole): boolean {
  return role !== 'elsewhere' && role !== 'claiming';
}

export function createCallSpeaker(locks: LockManager | null): CallSpeaker {
  const seats = new Map<string, Seat>();
  const listeners = new Set<() => void>();
  const notify = (): void => {
    for (const listener of [...listeners]) listener();
  };
  const setRole = (seat: Seat, role: SeatRole): void => {
    if (seat.role === role) return;
    seat.role = role;
    notify();
  };

  const request = (threadId: string, seat: Seat, mode: 'try' | 'wait' | 'steal'): void => {
    if (!locks) return;
    seat.ticket += 1;
    const ticket = seat.ticket;
    seat.abort?.abort();
    seat.abort = null;
    const live = (): boolean => seats.get(threadId) === seat && seat.ticket === ticket;
    let options: LockOptions;
    if (mode === 'wait') {
      const abort = new AbortController();
      seat.abort = abort;
      options = { signal: abort.signal };
    } else {
      options = mode === 'steal' ? { steal: true } : { ifAvailable: true };
    }
    locks.request(callSpeakerLockName(threadId), options, (lock: Lock | null) => {
      if (!live()) return undefined;
      if (lock === null) { setRole(seat, 'elsewhere'); request(threadId, seat, 'wait'); return undefined; }
      seat.abort = null;
      setRole(seat, 'speaker');
      return new Promise<void>((resolve) => { seat.release = resolve; });
    }).then(undefined, () => {
      // Another tab took the call (its steal ends this hold with AbortError), or this request was dropped.
      if (!live()) return;
      seat.release = null;
      setRole(seat, 'elsewhere');
      request(threadId, seat, 'wait'); // stolen: wait in line again
    });
  };

  const drop = (threadId: string, seat: Seat): void => {
    seats.delete(threadId);
    seat.ticket += 1;
    seat.abort?.abort(); // drop a queued request
    seat.abort = null;
    seat.release?.(); // release a held lock: the next waiting tab plays the call
    seat.release = null;
    notify();
  };

  const leave = (threadId: string, seat: Seat): void => {
    seat.refs -= 1;
    if (seat.refs > 0 || seats.get(threadId) !== seat) return;
    drop(threadId, seat);
  };

  const takeOver = (threadId: string): boolean => {
    if (!locks) return true;
    const seat = seats.get(threadId);
    if (!seat) return false;
    if (seat.role === 'speaker' || seat.role === 'claiming') return true;
    setRole(seat, 'claiming');
    request(threadId, seat, 'steal');
    return true;
  };

  return {
    join(threadId: string, takeOverOnJoin = false): () => void {
      if (!locks) return () => undefined;
      let seat = seats.get(threadId);
      if (seat) {
        seat.refs += 1;
      } else {
        seat = { refs: 1, role: 'none', release: null, abort: null, ticket: 0 };
        seats.set(threadId, seat);
        if (!takeOverOnJoin) request(threadId, seat, 'try'); // never steals: a joining or reconnecting tab waits its turn
      }
      if (takeOverOnJoin) takeOver(threadId);
      const joined = seat;
      let left = false;
      return () => {
        if (left) return;
        left = true;
        leave(threadId, joined);
      };
    },
    takeOver,
    role(threadId: string | null | undefined): CallSpeakerRole {
      if (!locks) return 'unsupported';
      if (!threadId) return 'none';
      return seats.get(threadId)?.role ?? 'none';
    },
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    releaseAll(): void {
      for (const [threadId, seat] of [...seats]) drop(threadId, seat);
    },
  };
}

/** ONE coordinator per document, like the ledger and the queue. It reads `window.navigator` (jsdom's in
 *  Vitest, which has no `locks`), not the Node global. */
let shared: CallSpeaker | null = null;

export function callSpeaker(): CallSpeaker {
  if (shared === null) {
    const nav = typeof window === 'undefined' ? undefined : window.navigator;
    shared = createCallSpeaker(nav && 'locks' in nav && nav.locks ? nav.locks : null);
  }
  return shared;
}

/** Test seam, called from the global vitest setup: releases this document's seats and forgets the
 *  coordinator, so the next `callSpeaker()` reads `navigator.locks` again. */
export function resetCallSpeakerForTests(): void {
  const previous = shared;
  shared = null;
  previous?.releaseAll();
}
