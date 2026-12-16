# BF-1027 -- one open HXI plays a live call; the others show it and can take it (#1961)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Status:** ready to build from `origin/main` `20678b2ef`; BF-1010 slice 2 is merged (PR #2169). **Anchors** were read at `b3b611819`, which is `origin/main` `600cb2746` plus BF-1010 slice 2. BF-1010 touches no file named here: `git diff --name-only origin/main HEAD` lists only Bridge, fault, tracker and ledger files. On 2026-12-15 the orchestrator re-checked against `20678b2ef` that every SEARCH anchor of sections 3.3 and 3.4 occurs exactly once and that no file under `ui/src/components/profile`, `ui/src/audio`, `ui/src/test`, `useStore.ts`, `e2e/_helpers.ts` or `components/ui` changed since `b3b611819`. **Dependencies:** none. **Tests:** 19 new named cases (23 runtime tests) in two new files, one new test helper, and one new browser spec (verification, 2 cases). **Numbers:** BF-1027 is the issue's own number. No new AD or BF.

**License posture.** No new dependency and no copied code. The change uses the browser's Web Locks API and the repo's own `Button`, speech ledger and isolation helper.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope (UI only):**
- One player per live call across the tabs and windows of one browser profile at one address.
- The non-playing tab's visible state and its "Play here instead" control.
- No open mic for the call in a tab that does not play it.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/` and every `tests/*.py`: the main lane owns the backend.
- `ui/src/audio/voice.ts`, `speechQueueStore.ts`, `conversationController.ts`, `voiceActivity.ts`, `meetingVoice.ts`, `useMeetingVoice.ts`, `ui/src/components/profile/profileTranscript.ts`, `speechLedgerStore.ts`, `ui/src/components/ui/*`, `ui/e2e/_helpers.ts`.
- The live vessel's `D:\ProbOS\ui\dist`: never built into.
- #1959 (pause length, barge-in, the mic's release timer) and #1955 (following mic device changes).
- The desktop app plus a browser tab (F1), and doubled speech outside calls (F2).

## 1. Problem (anchors at `b3b611819`; the speech files equal `origin/main`)

1. **The once-only guard is per document.**
   - The speech ledger is "ONE ledger for the app", meaning a module variable (`speechLedgerStore.ts:41-53`).
   - The speech queue is "ONE queue for the document" (`speechQueueStore.ts:66-77`).
   - The greeting's `greetedThreadsRef` is a `useRef` (`ProfileChatTab.tsx:1189`).
   - So a second tab has its own copy of all three.
2. **Every 1:1 call path speaks through one output check, and in a call that check reads only the tab's own call-audio flag:** `if (liveMeetingActive) return state.callAudioEnabled;` (`ProfileChatTab.tsx:990-991`). The flag defaults to `true` and is per tab (`useStore.ts:1965`, `:834`). The paths:

   | Path | Claim | Check | Speak |
   |---|---|---|---|
   | greeting | `:1225` | `:1226` | `:1231` |
   | transcript arrival | `:1561` | `:1568` | `:1574` |
   | reply | `:2051` | `:2056` | `:2069` |
   | conversation-mode reply | `:2206` | `:2222` | `:2312` |

   In the Captain's case, the tab that started the call spoke the greeting from the chat response. The other tab spoke it when the server's append reached its transcript (`:1566-1581`).
3. **The group path reads the same flag directly:** `_callAudioOn` (`:1886`), branch at `:1893`.
4. **The call's open mic arms in every tab** whose mic mode is conversation (`:2109-2141`), so two tabs both send the Captain's speech.
5. **The TTS request** is `POST /api/avatars/tts` (`voice.ts:820`), one per dispatched utterance; the audio plays at `voice.ts:842` and `:953`. The server logs `id=<first 8 hex of the audio's sha256>` (`avatars.py:369`, `:413-417`). That is a content address, so the same text gives the same id twice.

## 2. Solution

**What it does:**
- A new importless module `ui/src/audio/callSpeaker.ts` elects one player per call thread with a Web Lock named `probos-call-speaker:<thread id>`.
- `ui/src/audio/useCallSpeaker.ts` joins while this view shows a live call and leaves on end, thread change and unmount.
- `ProfileChatTab` reads the tab's role at four points: the output check (E3), the group branch (E6), the call's open mic (E7), and the notice (E8).

**Roles:**

| Role | Meaning | May speak and listen |
|---|---|---|
| `unsupported` | No `navigator.locks` (an insecure context, or jsdom) | yes (today's behaviour) |
| `none` | Not joined, or the first grant is still in flight | yes |
| `speaker` | This tab holds the lock | yes |
| `elsewhere` | Another tab holds it; this tab waits in line | no |
| `claiming` | This tab asked to take it; the grant is in flight | no |

**Rules:**
1. **Joining never steals.** The first request is `ifAvailable`. If it gets `null`, the tab is `elsewhere` and queues a normal request. A reconnecting tab rejoins the same way.
2. **Taking over is the Captain's action in that tab:**
   - Start call (E4);
   - a send into the live call (E5);
   - "Play here instead" (E8).
   Each uses `steal: true`. The tab it took the call from gets `AbortError` on its held request, becomes `elsewhere` and queues again.
3. **Handoff.** The browser releases a lock when its tab closes or crashes, so the next queued tab plays the call. No lease or heartbeat is needed.
4. **No replay.** A tab that does not play the call still claims each message in its ledger, because every path claims before the check (table in §1.2). Taking the call later speaks only new messages.
5. **Mute does not hand over.** A muted playing tab keeps the call.

**Rejected:**
- A `BroadcastChannel` election (a lease, a heartbeat and a tie-break to rebuild what the lock gives, for insecure contexts the Captain does not use).
- The most recently focused tab as player (focus moves without intent, so audio would jump between tabs).
- A server-side owner in this slice (backend; F1).
- Also covering ordinary voice replies outside calls (F2).

## 3. The change (M1)

### 3.1 New: `ui/src/audio/callSpeaker.ts`

```ts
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
```

### 3.2 New: `ui/src/audio/useCallSpeaker.ts`

```ts
import { useEffect, useSyncExternalStore } from 'react';
import { callSpeaker, type CallSpeakerRole } from './callSpeaker';

/** BF-1027 (#1961): this view's part in a live call's player election. Joins while `live`, and leaves on
 *  call end, thread change and unmount. `takeOverOnJoin` holds a thread the Captain has just started a
 *  call on in this view: the join that the call going live triggers takes the call instead of waiting.
 *  It is consumed by the next join, whatever its thread. */
export function useCallSpeaker(
  threadId: string | null,
  live: boolean,
  takeOverOnJoin: { current: string | null },
): CallSpeakerRole {
  const speaker = callSpeaker();
  useEffect(() => {
    if (!threadId || !live) return undefined;
    const takeOver = takeOverOnJoin.current === threadId;
    takeOverOnJoin.current = null;
    return speaker.join(threadId, takeOver);
  }, [speaker, threadId, live, takeOverOnJoin]);
  return useSyncExternalStore(
    speaker.subscribe,
    () => (threadId && live ? speaker.role(threadId) : speaker.role(null)),
  );
}
```

### 3.3 `ui/src/test/setup.ts`

SEARCH:
```ts
// Issue #1375: the live-read fence is module-scoped and importless for the same reason.
import { resetLiveReadFenceForTests } from '../store/liveReadFence';

beforeEach(() => {
  resetSharedSpeechLedger();
  resetSpeechArbiterForTests();
  resetLiveReadFenceForTests();
});
```
REPLACE:
```ts
// Issue #1375: the live-read fence is module-scoped and importless for the same reason.
import { resetLiveReadFenceForTests } from '../store/liveReadFence';
// BF-1027: the call player election is module-scoped and importless for the same reason; a seat held in
// one case would otherwise decide who plays the call in the next.
import { resetCallSpeakerForTests } from '../audio/callSpeaker';

beforeEach(() => {
  resetSharedSpeechLedger();
  resetSpeechArbiterForTests();
  resetLiveReadFenceForTests();
  resetCallSpeakerForTests();
});
```

### 3.4 `ui/src/components/profile/ProfileChatTab.tsx`

**E1, imports.** SEARCH:
```ts
import { useMeetingVoice } from '../../audio/useMeetingVoice';
import type { PerAgentReply } from '../../audio/meetingVoice';
```
REPLACE:
```ts
import { useMeetingVoice } from '../../audio/useMeetingVoice';
import type { PerAgentReply } from '../../audio/meetingVoice';
import { callSpeaker, mayPlayCallAudio } from '../../audio/callSpeaker';
import { useCallSpeaker } from '../../audio/useCallSpeaker';
```
SEARCH `import { CallMenu } from './CallMenu';`, and REPLACE with that line followed by `import { Button } from '../ui/Button';`.

**E2, the role, after `meetingActive` (`:956-958`).** SEARCH:
```ts
  const meetingActive = useStore((s) =>
    !!(activeThreadId && (s.chatThreads.get(activeThreadId)?.metadata as Record<string, unknown> | undefined)?.meeting_active),
  );
```
REPLACE: the same three lines, followed by:
```ts
  // BF-1027 (#1961): which open HXI plays this call. A tab that does not play it shows the transcript
  // silently, keeps no open mic for it, and says so with a control to take the call.
  const callTakeOverRef = useRef<string | null>(null);
  const playHereFocusRef = useRef(false);
  const outputAudioToggleRef = useRef<HTMLButtonElement>(null);
  const callSpeakerRole = useCallSpeaker(activeThreadId ?? null, meetingActive, callTakeOverRef);
  const callPlaysElsewhere = !mayPlayCallAudio(callSpeakerRole);
  // BF-1027: when "Play here instead" leaves because this tab now plays the call, the focus it held moves to
  // the call audio control rather than dropping to the page.
  useEffect(() => {
    if (callPlaysElsewhere || !playHereFocusRef.current) return;
    playHereFocusRef.current = false;
    const active = document.activeElement;
    if (active === null || active === document.body) outputAudioToggleRef.current?.focus();
  }, [callPlaysElsewhere]);
```

**E3, the output check (`:990-991`).** SEARCH:
```ts
    const liveMeetingActive = isCallLiveNow(resolvedThreadId);
    if (liveMeetingActive) return state.callAudioEnabled;
```
REPLACE:
```ts
    const liveMeetingActive = isCallLiveNow(resolvedThreadId);
    // BF-1027: in a live call only the tab that plays the call speaks. Every caller claims the message in
    // this tab's ledger before asking, so taking the call later does not replay it.
    if (liveMeetingActive) return state.callAudioEnabled && mayPlayCallAudio(callSpeaker().role(resolvedThreadId));
```

**E4, Start call (`:1252-1254`).** SEARCH:
```ts
      const updated = await setMeetingActive(tid, true);
      if (updated) useStore.getState().setChatThread(updated);
      if (video) void startCameraStream();
```
REPLACE:
```ts
      const updated = await setMeetingActive(tid, true);
      // BF-1027: starting the call here is the Captain choosing this tab to play it. Recorded before the store
      // update, which renders the call live and runs the join that consumes it.
      if (updated && !callSpeaker().takeOver(tid)) callTakeOverRef.current = tid;
      if (updated) useStore.getState().setChatThread(updated);
      if (video) void startCameraStream();
```

**E5, a send into a live call (`:1663-1664`).** SEARCH:
```ts
    greetTokenRef.current += 1;
    const sendGeneration = greetTokenRef.current;
```
REPLACE:
```ts
    greetTokenRef.current += 1;
    const sendGeneration = greetTokenRef.current;
    // BF-1027: a send into a live call is the Captain choosing this tab, so this tab plays the call from now on.
    if (groupThreadId && isCallLiveNow(groupThreadId)) callSpeaker().takeOver(groupThreadId);
```

**E6, the group branch (`:1886`).** SEARCH:
```ts
          const _callAudioOn = useStore.getState().callAudioEnabled;
```
REPLACE:
```ts
          // BF-1027: a tab that does not play this call reveals the replies as text, unspoken.
          const _callAudioOn = useStore.getState().callAudioEnabled
            && mayPlayCallAudio(callSpeaker().role(groupThreadId));
```

**E7, the call's open mic (`:2109-2114`, deps `:2337`).** SEARCH:
```ts
    if (meetingActive) {
      if (!callAudioEnabled) {
        disarmConversationMode();
        return;
      }
      console.info(`AD-985: meeting open-mic armed for thread of agent ${agentId}`);
```
REPLACE:
```ts
    if (meetingActive) {
      if (!callAudioEnabled) {
        disarmConversationMode();
        return;
      }
      // BF-1027 (#1961): only the tab that plays the call keeps an open mic, so two tabs never both send the
      // Captain's speech. Taking the call moves the mic with the audio.
      if (callPlaysElsewhere) {
        disarmConversationMode();
        return;
      }
      console.info(`AD-985: meeting open-mic armed for thread of agent ${agentId}`);
```
SEARCH `  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, threadId, speechOwner]);` and REPLACE with `  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner]);` (the new dep goes after `ttsKey`: the `voicewave :72-74` pin needs `agentId` to `ttsKey` together and in order; amendment A1, 2026-12-15, after the Builder's M1 run).

**E8, the notice, after the call bar (`:2451-2459`).** SEARCH:
```tsx
            onEndCall={() => { void handleEndCall(); }}
          />
        </div>
      )}
```
REPLACE: the same four lines, followed by:
```tsx
      {/* BF-1027 (#1961): one open HXI plays a live call. The region is rendered for the whole live call
          wherever Web Locks exist, so it is in place before its text changes; the control appears only
          while another tab plays the call. */}
      {meetingActive && callSpeakerRole !== 'unsupported' && (
        <div style={{
          display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0,
          padding: callPlaysElsewhere ? '6px 12px' : 0,
        }}>
          <div role="status" aria-label="Call audio status" style={{ color: '#bbb', fontSize: 11 }}>
            {callPlaysElsewhere ? 'This call is playing in another tab.' : ''}
          </div>
          {callPlaysElsewhere && activeThreadId && (
            <Button
              pending={callSpeakerRole === 'claiming'}
              onFocus={() => { playHereFocusRef.current = true; }}
              onBlur={(event) => { if (event.relatedTarget !== null) playHereFocusRef.current = false; }}
              onClick={() => { callSpeaker().takeOver(activeThreadId); }}
              style={{
                padding: '2px 8px', fontSize: 11, color: '#f0b060',
                border: '1px solid rgba(240, 176, 96, 0.4)', borderRadius: 4,
              }}
            >
              Play here instead
            </Button>
          )}
        </div>
      )}
```

**E9, the focus target (`:2790-2793`).** SEARCH:
```tsx
        <button
          type="button"
          data-testid="output-audio-toggle"
          onClick={toggleOutputAudio}
```
REPLACE:
```tsx
        <button
          ref={outputAudioToggleRef}
          type="button"
          data-testid="output-audio-toggle"
          onClick={toggleOutputAudio}
```

### 3.5 Every new string (wording table)

| Id | Text | Where |
|---|---|---|
| W1 | `This call is playing in another tab.` | E8, the status text |
| W2 | `Play here instead` | E8, the button |
| W3 | `Call audio status` | E8, the region's accessible name |

## 4. Tests (M1)

**New helper: `ui/src/audio/__tests__/fakeLockManager.ts`.**
- It is not a test file: the Vitest include pattern needs `.test.`.
- One instance stands for one browser profile at one address; coordinators that share it act as tabs.
- Grants run on a microtask.
- `pauseGrants()` and `resumeGrants()` hold grants so an in-flight takeover can be observed.
- The Builder may adapt it and must record any departure. Reference:

```ts
type Callback = (lock: Lock | null) => unknown;
interface Entry { name: string; cb: Callback; resolve: (v: unknown) => void; reject: (r: unknown) => void }
interface Held { name: string; done: boolean; reject: (r: unknown) => void }

export interface FakeLocks {
  manager: LockManager;
  held(name: string): number;
  queued(name: string): number;
  readonly aborted: number;
  pauseGrants(): void;
  resumeGrants(): void;
}

export function fakeLockManager(): FakeLocks {
  const held = new Map<string, Held>();
  const queue: Entry[] = [];
  let aborted = 0;
  let paused: (() => void)[] | null = null;
  const abortError = (): DOMException => new DOMException('The lock request is aborted', 'AbortError');
  const schedule = (run: () => void): void => { if (paused) paused.push(run); else queueMicrotask(run); };
  const pump = (name: string): void => {
    if (held.has(name)) return;
    const index = queue.findIndex(entry => entry.name === name);
    if (index >= 0) grant(queue.splice(index, 1)[0]);
  };
  const finish = (record: Held, settle: () => void): void => {
    if (record.done) return; // stolen: already rejected
    record.done = true;
    if (held.get(record.name) === record) held.delete(record.name);
    settle();
    pump(record.name);
  };
  function grant(entry: Entry): void {
    const record: Held = { name: entry.name, done: false, reject: entry.reject };
    held.set(entry.name, record);
    schedule(() => {
      let result: unknown;
      try { result = entry.cb({ name: entry.name, mode: 'exclusive' } as Lock); }
      catch (error) { finish(record, () => entry.reject(error)); return; }
      Promise.resolve(result).then(
        value => finish(record, () => entry.resolve(value)),
        error => finish(record, () => entry.reject(error)),
      );
    });
  }
  const manager = {
    request(name: string, options: LockOptions, cb: Callback): Promise<unknown> {
      return new Promise((resolve, reject) => {
        const entry: Entry = { name, cb, resolve, reject };
        if (options.steal) {
          const current = held.get(name);
          if (current) { current.done = true; held.delete(name); current.reject(abortError()); }
          grant(entry);
          return;
        }
        if (held.has(name) || queue.some(q => q.name === name)) {
          if (options.ifAvailable) {
            schedule(() => { Promise.resolve().then(() => cb(null)).then(resolve, reject); });
            return;
          }
          options.signal?.addEventListener('abort', () => {
            const index = queue.indexOf(entry);
            if (index >= 0) { queue.splice(index, 1); aborted += 1; reject(abortError()); }
          }, { once: true });
          queue.push(entry);
          return;
        }
        grant(entry);
      });
    },
    query: async () => ({
      held: [...held.keys()].map(name => ({ name, mode: 'exclusive' as const })),
      pending: queue.map(entry => ({ name: entry.name, mode: 'exclusive' as const })),
    }),
  } as unknown as LockManager;
  return {
    manager,
    held: name => (held.has(name) ? 1 : 0),
    queued: name => queue.filter(entry => entry.name === name).length,
    get aborted() { return aborted; },
    pauseGrants: () => { paused ??= []; },
    resumeGrants: () => { const runs = paused ?? []; paused = null; runs.forEach(run => queueMicrotask(run)); },
  };
}
```

**File 1: `ui/src/audio/__tests__/callSpeaker.bf1027.test.ts`.**
- Two `createCallSpeaker(fake.manager)` coordinators, `tabA` and `tabB`.
- A `settle()` helper awaits about ten microtasks.

| Case | Name | Fails without |
|---|---|---|
| U1 | the first tab to join plays the call; a second waits | the `ifAvailable` first request (A `speaker`, B `elsewhere`; held 1, queued 1) |
| U2 | closing the playing tab hands the call to the waiting one | B's queued request after a `null` grant (C-R1); leave releasing the hold (C-R6) |
| U3 | a tab that joins or rejoins never takes the call | join never stealing: A plays; B joins, leaves, joins again; A plays throughout (C-R3) |
| U4 | taking over moves the call, and the old player waits to get it back | the re-queue after a steal: B takes over, A `elsewhere`; B leaves, A `speaker` (C-R2) |
| U5 | two views of one call in one tab share one seat | the ref count: A joins twice; one leave keeps `speaker`; the second hands to B (C-R5) |
| U6 | without Web Locks every tab plays as before | `createCallSpeaker(null)`: role `unsupported`, join is a no-op, `takeOver` is true; and plain-Vitest `callSpeaker().role('t')` is `unsupported` (C-R8) |
| U7 | only a tab that plays the call, or one that cannot know, may speak or listen | `mayPlayCallAudio` over all five roles, `it.each` (C-R4) |
| U8 | taking over shows claiming until the browser grants it | with grants paused, `takeOver` sets `claiming` synchronously and notifies; after resume, `speaker` (C-R9) |
| U9 | each call has its own seat | A plays T1 and B plays T2; `callSpeakerLockName('t1')` is `probos-call-speaker:t1` |
| U10 | the test reset releases the document's seats | `navigator.locks` set to the fake; join; reset; the fake holds 0; a new `callSpeaker()` is another instance |
| U11 | leaving while waiting drops the queued request | B queued, B leaves: `aborted` 1, queued 0; A leaves: B's role `none`, held 0 (C-R7) |

**File 2: `ui/src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx`.**
- Copy the harness of `ProfileChatTab.bf718.test.tsx`: mocks `:52-106`, helpers `:132-307` (`seed`, `mount`, `serverPushes`, `spokenTexts`, `sendTyped`).
- `beforeEach`: `fake = fakeLockManager()`, then `Object.defineProperty(window.navigator, 'locks', { configurable: true, value: fake.manager })`, then `otherTab = createCallSpeaker(fake.manager)`.
- `afterEach`: `otherTab.releaseAll()`, then `delete (window.navigator as { locks?: unknown }).locks`.
- "Another tab plays the call" means `otherTab.join(THREAD_ID)` is settled before the mount.

| Case | Name | Fails without |
|---|---|---|
| M1 | a message pushed into a live 1:1 call is not spoken while another tab plays it, and is not replayed after taking over | E3: push X, not spoken; press W2; after the grant X is still unspoken; push Y, spoken once (P-R1) |
| M2 | the call says it is playing in another tab, with Play here instead | E8: the status named W3 reads W1; W2 present and not `disabled`. With no other tab: the status is present and empty, and W2 is absent |
| M3 | Play here instead stays focusable while the call is taken, then focus moves to the call audio control | grants paused, W2 focused and clicked: `aria-busy` and `aria-disabled` true, no `disabled`, still focused (P-R6); resume: W2 gone, focus on `output-audio-toggle` (P-R7) |
| M4 | only the tab that plays the call keeps an open mic | E7: mic mode `conversation` (`localStorage` `hxi_chat_mic_mode_<agent>`), call live, the other tab plays it: after settling, `disarmConversationMode`'s last call is after `armConversationMode`'s last call (`invocationCallOrder`). W2 plus grant: a new `armConversationMode` call (P-R5) |
| M5 | starting a call in this tab takes it from another tab and greets here once | E4 and the hook. Use the Start-call harness of `ProfileChatTab.ad1062.test.tsx`; the other tab holds the thread's lock. Press Audio call: the greeting is spoken once here and `otherTab.role` is `elsewhere` (P-R4, P-R9, C-R11) |
| M6 | a typed send into a live call takes the call, and its reply is spoken once here | E5: the other tab plays; `sendTyped()`; this tab becomes `speaker` and the other `elsewhere`; the reply is spoken once (the pattern at `bf718 :678`) (P-R3) |
| M7 | a live group call's replies are shown, not spoken, while another tab plays it | E6: use the group harness of `ProfileChatTab.groupReplyIdentity.test.tsx`; grants paused so this tab's takeover stays `claiming`; send: `speakMeetingReplies` not called, replies revealed (P-R2) |
| M8 | without Web Locks a live call shows no call audio status and speaks as before | E8's condition: no fake installed; no status named W3; a push is spoken (as `bf718 :664`) (P-R8) |

**Existing tests and pins: unchanged, with the reasons.**
- Every existing ProfileChatTab test runs without `navigator.locks`, so the role is `unsupported`: E3, E6 and E7 return as today, and E8 renders nothing.
- `voicewave.test.tsx:40` and `:45` still match: `if (meetingActive)` and then `if (!callAudioEnabled)` are kept.
- `voicewave.test.tsx:72-74` (the deps regex, open after `ttsKey`): E7 adds `callPlaysElsewhere` after `ttsKey`, so `agentId` to `ttsKey` stay together and in order (amendment A1).
- `voicewave :81` and `threadTranscript :541` (emoji): there are no emoji in W1 to W3.
- `audioControl.test.tsx:1063`: no `callMicEnabled` token. The new flag is `callPlaysElsewhere`.
- `audioControl :426/:439/:453`: there is still exactly one `output-audio-toggle`.
- `ad1062.test.tsx:185`, `:191` and `:210-211`: `greetedThreadsRef`, its delete, and `&& isOutputAudioEnabledNow(requestAgentId, tid)` followed by `speakResponse(` are untouched.
- `threadTranscript.test.tsx:596-605`: `<CallMenu`, `chat-call-bar`, `setMeetingActive(tid, true)` and `if (video) void startCameraStream()` all remain.

## 5. Enumeration (recorded for the reviewer)

**Producers of agent speech in `ui/src` outside tests** (`speakResponse\(|speechSynthesis\.speak\(`):

| Producer | Lines | Handling |
|---|---|---|
| ProfileChatTab paths | `:1231`, `:1574`, `:2069`, `:2312` | through E3 |
| `useMeetingVoice.ts:158` | | through E6 (group) |
| `IntentSurface.tsx` | `:483`, `:517` | the Ship's Computer answering this tab's own request; nothing to double |
| `ProfileInfoTab.tsx` and `BridgeEnvironment.tsx` | `:570`, `:688`; `:176` | click previews |
| `voice.ts:1206` | | the engine |

**Consumers of the changed code:**
- every ProfileChatTab mount (profile panel, CompactApp, popouts);
- `conversationController` (E7 only disarms);
- `CallMenu` (unchanged props);
- the e2e specs that run a live call: `audio-output-control.spec.ts` (`:59-62`, `:110`) and `meeting-avatars.spec.ts`.

Under the default config (`http://localhost:5173`, a secure context) those two specs now get the region. It is empty while the single page plays the call. Neither spec queries an unnamed `status`.

**Status regions.** E8 adds one, and it is named. The unnamed `getByRole('status')` queries in `approval-ui.spec.ts:182-287` are scoped to `canonical-chat` and start no call.

## 6. Mutation table (M3)

**Rules (BF-1064 §6):**
- Count each `old` with `grep -c -F`; each must print 1 in its file.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when the failing test's name is the row's case.
- Record the base tree and each file's sha256. This is the campaign of record: a Builder whose files match does not repeat it.

**Part:** B1027A = `npx vitest run src/audio/__tests__/callSpeaker.bf1027.test.ts src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| C-R1 | callSpeaker | `if (lock === null) { setRole(seat, 'elsewhere'); request(threadId, seat, 'wait'); return undefined; }` | `if (lock === null) { setRole(seat, 'elsewhere'); return undefined; }` | U2 |
| C-R2 | callSpeaker | `request(threadId, seat, 'wait'); // stolen: wait in line again` | (empty) | U4 |
| C-R3 | callSpeaker | `if (!takeOverOnJoin) request(threadId, seat, 'try'); // never steals: a joining or reconnecting tab waits its turn` | `request(threadId, seat, 'steal');` | U3 |
| C-R4 | callSpeaker | `return role !== 'elsewhere' && role !== 'claiming';` | `return role !== 'elsewhere';` | U7 |
| C-R5 | callSpeaker | `if (seat.refs > 0 \|\| seats.get(threadId) !== seat) return;` | `if (seats.get(threadId) !== seat) return;` | U5 |
| C-R6 | callSpeaker | `seat.release?.(); // release a held lock: the next waiting tab plays the call` | (empty) | U2 |
| C-R7 | callSpeaker | `seat.abort?.abort(); // drop a queued request` | (empty) | U11 |
| C-R8 | callSpeaker | `if (!locks) return 'unsupported';` | `if (!locks) return 'none';` | U6 |
| C-R9 | callSpeaker | `      if (!live()) return;` | (empty) | U8 |
| C-R11 | callSpeaker | `if (!seat) return false;` | `if (!seat) return true;` | M5 |
| P-R1 | chat | `if (liveMeetingActive) return state.callAudioEnabled && mayPlayCallAudio(callSpeaker().role(resolvedThreadId));` | `if (liveMeetingActive) return state.callAudioEnabled;` | M1 |
| P-R2 | chat | `&& mayPlayCallAudio(callSpeaker().role(groupThreadId));` | `&& true;` | M7 |
| P-R3 | chat | `if (groupThreadId && isCallLiveNow(groupThreadId)) callSpeaker().takeOver(groupThreadId);` | (empty) | M6 |
| P-R4 | chat | `if (updated && !callSpeaker().takeOver(tid)) callTakeOverRef.current = tid;` | (empty) | M5 |
| P-R5 | chat | `if (callPlaysElsewhere) {` | `if (false) {` | M4 |
| P-R6 | chat | `pending={callSpeakerRole === 'claiming'}` | (empty) | M3 |
| P-R7 | chat | `if (active === null \|\| active === document.body) outputAudioToggleRef.current?.focus();` | (empty) | M3 |
| P-R8 | chat | `{meetingActive && callSpeakerRole !== 'unsupported' && (` | `{meetingActive && (` | M8 |
| P-R9 | hook | `const takeOver = takeOverOnJoin.current === threadId;` | `const takeOver = false;` | M5 |

- **C-R9** matches only the rejection handler's line. Count it with the leading six spaces and a line-anchored grep: the callback's `if (!live()) return undefined;` differs.
- **Not a row:** the `onBlur` `relatedTarget` guard. jsdom does not fire blur on removal, so only Chromium can show it (§7, the C2 focus assertion).
- **Expected survivors:** none. Rerun the uniqueness count after any repair round.

## 7. The browser verification (M2): `ui/e2e/bf1027-one-call-speaker.spec.ts`

**Configs.** `ui/playwright.bf1027.config.ts` and `ui/vite.bf1027.config.ts` are copies of the bf1010s2 pair, changing:
- `PROBOS_BF1027_PORT`, default **5229** (5189 to 5227 are taken);
- `testMatch: 'bf1027-one-call-speaker.spec.ts'`;
- `outputDir: './test-results/bf1027'`;
- one project, `w1440`.

If BF-1010 is not on the base, copy the bf1064 pair.

**Setup.**
- Copy BF-1010 slice 2's harness (its §7 list: `assetPaths`, `fixtures()`, `attachJson`/`reportOnly`, the hooks, `openApp`).
- **One browser context with two pages** from `context.newPage()`. Both are at the same `127.0.0.1` origin, so they share Web Locks.
- `installIssue1369Isolation` is installed on that context (`_helpers.ts:159`), so it covers both pages.
- **Never `page.route`.** Requests are held and answered only through the isolation's fixture map.

**Fixtures:**
- The 1:1 thread with Ezri is built with `metadata.meeting_active: true`, and its messages are a module-level list reset in `beforeEach`.
- `GET /api/avatars/tts/status` answers a server backend: copy the status fixture from `ad738f-voice-picker.spec.ts:31`.
- `POST /api/avatars/tts` records `{ page: request.frame().page() === pageA ? 'A' : 'B', text: body.text }` and answers a 64-hex `audio_attachment_id`.

**Pushing a message:**
- Append it to the list.
- Send a `chat_thread_message_appended` frame on each live `/ws/events` socket kept from `onEventSocket`. Frame shape: `ui/src/store/__tests__/bf720LiveDropInstrumentation.test.ts:42`. Parser: `useStore.ts:3570`. Each socket's `stream.sequence` increases from 2.

**Expected denials.** The copied `afterEach` accepts in `deniedHttp` only `^GET /api/chat/attachments/[0-9a-f]{64}$`. The isolation sends media requests there (`_helpers.ts:232`, `:276`), and `play()` is denied (`:216`).

**One utterance per page per case.** A denied `play()` falls back to the blocked `speechSynthesis.speak`, and that page's queue then waits out its 45 s join timer (`voice.ts:1058-1072`, `:28`). The cases below are built so each page speaks at most once.

**Cases:**
- **C1 (one player, then handoff).**
  1. Open A on the thread, then B. Wait until B shows W1 and W2, and A's W3 status is empty.
  2. Hard: in A, `navigator.locks.query()` shows 1 held and 1 pending for `probos-call-speaker:<id>`.
  3. Push R1. Hard: exactly one TTS POST with R1's text, from A.
  4. Close A. Within 5 s B shows no W2 and its status is empty.
  5. Push R2. Hard: exactly one POST for R2, from B; no POST from B for R1.
- **C2 (a stale tab reconnects; the Captain takes the call).**
  1. Open A, then B (B waits).
  2. Close B's event socket. `eventSnapshot` gives connection index 2 a new generation (a vessel restart). Wait for the third snapshot.
  3. Push R3. Hard: one POST for R3, from A; B still shows W1 and W2.
  4. In B, focus W2 and press Enter. Hard: B's focus lands on `Mute call audio` (the output toggle) and is unchanged after a double animation frame; B's status is empty; A shows W1 and W2.
  5. Push R4. Hard: one POST for R4, from B; no POST from B for R3.

**Hard:**
- each count above (per text, per page);
- the lock query;
- the notices;
- the C2 focus;
- `'locks' in navigator` is true on both pages (otherwise it is a harness failure).

**Report-only:**
- `browser.version()`;
- W2's `aria-busy` during the claim;
- `blockedCapabilities`;
- the number of denied media requests;
- any TTS POST whose text matches no pushed message.

**The rule.**
- A count or focus failure is a build defect: repair it in M2.
- If one player per call cannot hold in Chromium as designed, stop and report.
- A harness failure (escaped HTTP, a refused read, a timeout before a frame landed) is fixed and rerun, never counted.

## 8. Milestones (each Builder delegation is bounded at about 150 tool calls)

Run commands from `ui/`. Before a browser run, check the port is free: `netstat -ano | findstr :5229` (and `:5173` for the default config) shows no `LISTENING`.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `src/audio/callSpeaker.ts`, `src/audio/useCallSpeaker.ts`, `src/test/setup.ts`, `src/components/profile/ProfileChatTab.tsx`, `src/audio/__tests__/fakeLockManager.ts`, the two new test files | 1. `npx tsc -b` 2. `npx vitest run src/audio/__tests__/callSpeaker.bf1027.test.ts src/components/profile/__tests__ src/audio/__tests__/meetingVoice.test.ts src/audio/__tests__/conversationController.test.ts src/audio/__tests__/voice.balancedEnd.test.tsx` | cases (19 named, 23 runtime), the baseline count before and after, any fake departure |
| M2 | `e2e/bf1027-one-call-speaker.spec.ts`, `playwright.bf1027.config.ts`, `vite.bf1027.config.ts` | `npx playwright test -c playwright.bf1027.config.ts`; `npx playwright test -c playwright.config.ts audio-output-control.spec.ts meeting-avatars.spec.ts` | Chromium version, each count, the C2 focus, the report-only values |

**M3 (documents):**
- Files: this prompt's build notes, `PROGRESS.md`, `DECISIONS.md`, the ledger pair.
- Commands: §6.
- The commit body records the campaign of record.

If a browser spec cannot boot in this work tree (BF-1010's note: `ui/node_modules` as a junction refuses `/@fs/` reads), run it in the Playwright lab and say so.

**Leftovers (AD-1359).** Remove only what this change made unused; nothing is expected. List each judgement you made where this prompt is silent.

## 9. What does not change

- Everything under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`.
- The ledger, the queue, `voice.ts`, the conversation controller and VAD, `meetingVoice.ts`, `useMeetingVoice.ts`, `components/ui/*`, `e2e/_helpers.ts`.
- Who speaks outside a live call (F2).
- The `Mute call audio` toggle's meaning. In a tab that does not play the call it still shows and changes that tab's session preference.
- `DECISIONS.md` gains only §11's entry.

## 10. Follow-ups and inheritance

1. **F1 (main lane; the orchestrator files it after the merge, after a duplicate search).** A server-side call player, for instances that cannot share a Web Lock:
   - the desktop app (Electron's own profile, default session: `desktop/src/main/index.ts:376-386`) plus a browser tab;
   - tabs at different addresses (`localhost` and `127.0.0.1` are different origins).

   Shape: a per-thread owner bound to one `/ws/events` connection and released on disconnect, a claim route, and one event to the other connections. The HXI would then read the owner instead of the lock.
2. **F2 (HXI; filed the same way).** The same per-tab cause doubles speech outside calls. With a crew member's voice on, two tabs on one DM both read each pushed message: the arrival path's check is `ttsEnabledRef` (`ProfileChatTab.tsx:992`), and that preference is shared through `localStorage` (`:993`). The fix would extend the election to any thread whose output audio is on.
3. **What #1959 and #1955 inherit:**
   - the E7 guard stays after the `callAudioEnabled` check, and `callPlaysElsewhere` stays in that effect's deps;
   - a change that keeps the mic armed through the agent's turn must not arm in a tab where `callPlaysElsewhere`;
   - a mic press or barge-in that sends goes through `sendText`, so it takes the call (E5): keep that;
   - M4 stays green.

   The device stream itself (`App.tsx:117-124`, `voiceActivity.ts:274`) stays theirs.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1027 (#1961), UI only. A Web Lock per call thread (`probos-call-speaker:<id>`) elects one open HXI to play a live call. Joining or reconnecting never steals. Start call, a send into the live call, or "Play here instead" steals. Close or crash hands the call over. A tab that does not play the call claims each message but does not speak it, reveals group replies as text, keeps no open mic for the call, and shows "This call is playing in another tab." with "Play here instead". Without `navigator.locks` everything behaves as before. Contract: `prompts/bf-1027-one-call-speaker.md`.
>
> **Properties.**
> 1. Production lines change only in `callSpeaker.ts` (new, importless), `useCallSpeaker.ts` (new), `ProfileChatTab.tsx` (E1 to E9) and `test/setup.ts`. No file under `src/` (Python), `tests/` or `desktop/` changes.
> 2. With no `navigator.locks`, every speech, mic and render decision equals the base's, and no `Call audio status` region renders.
> 3. No path steals except E4, E5 and E8's control. A join or rejoin uses `ifAvailable`, then a queued request.
> 4. In a non-playing tab every 1:1 path still claims before the check, so a later takeover speaks only messages that arrive after it.
> 5. A request's late callback or rejection after leave or a newer request changes nothing (the ticket).
> 6. W2 is never natively disabled; it is `pending` only while `claiming`. When it leaves while focused, focus lands on the output-audio toggle. One status region is added, named `Call audio status`.
> 7. The pins listed in §4 still match.
> 8. The spec holds requests only through the isolation fixture map, uses two pages in one context, and exempts only the attachment media GETs.
> 9. Each mutation `old` occurs exactly once.
>
> **Tags.** Severity (Critical/High/Medium/Low), reach (ordinary or injected-only), regression (yes/no), and size where it applies. The Builder's listed judgements are attached for your Assumptions check.
>
> **Consumers.** Every ProfileChatTab mount; the conversation controller (disarm only); `audio-output-control.spec.ts`, `meeting-avatars.spec.ts`; the ProfileChatTab Vitest suite.
>
> **Live probes.** None.

## 12. Tracking (M3, in this order)

**Verify-first on the base.**
- `grep -c -F "### BF-1010 slice 2 -- " DECISIONS.md` prints 1, and `PROGRESS.md:3` starts `**BF-1010 slice 2 (2026-12-15)`.
- If they are absent (BF-1010 slice 2 not merged), do not wait. Put the new entries at the top as below and report it; the orchestrator's merge before the gate puts them in order (newest merge first, ours above).

1. **This prompt:** append `## Build notes` with the campaign of record, M2's results and any departure, with evidence.
2. **`PROGRESS.md`:** a new top entry above BF-1010 slice 2, using the host's local date on the build day: `**BF-1027 (<date>), #1961 -- one open HXI plays a live call; the others say so and can take it, and only the playing tab keeps the call's open mic.**` Bullets:
   - Cause (§1);
   - Change (§2; rebuild `ui/dist`, no restart);
   - Tests (19 named, 23 runtime; browser C1/C2 with the Chromium version);
   - The Captain sees (one voice with two tabs; W1/W2 in the other tab);
   - Recorded, not done (F1, F2);
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V — Civilization (Phases 31-36)`, above BF-1010 slice 2. ASCII:

   ### BF-1027 -- one open HXI plays a live call, chosen by a Web Lock per thread; a tab takes the call only on the Captain's action in it (<date>, #1961)
   - **The rule.** While a call is live, the tabs and windows of one browser profile at one address elect one player per call thread with a Web Lock. The first to join plays it. A tab that joins or reconnects later waits, says "This call is playing in another tab." and offers "Play here instead". Starting the call, sending into it, or that control takes the call. Closing or crashing the playing tab hands it to a waiting one. A tab that does not play the call claims each message in its speech ledger, so a takeover never replays history, and it keeps no open mic for the call. Without Web Locks every tab plays as before.
   - **Why.** The once-only guard and the speech queue are per document by design. A lock the browser releases on close or crash needs no lease or heartbeat, and stealing only on the Captain's action keeps a stale tab from taking a call back on its own.
   - **Not covered.** The desktop app plus a browser tab, and two addresses for one vessel (F1, a server-side player); speech outside calls (F2). A reply to this tab's own send that lands after the tab has left that call's view can still be spoken here (role `none`).
   - **Rejected.** A BroadcastChannel election (rebuilds the lock's release with a lease and a heartbeat, for contexts the Captain does not use); the most recently focused tab (audio would follow focus without intent); handing the call over on mute.
4. **`docs/development/roadmap.md`:** no row (BF-1064 §11 item 4).
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` without `--online`.
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules

- **Subject:** no `AD-` or `BF-`, and none of close, fix or resolve. Example: `HXI: one open tab plays a call's audio and keeps its mic`.
- **Body:**
  - UI only; rebuild `ui/dist`, no vessel restart.
  - C1/C2 results with the Chromium version.
  - Decided by the Architect: a Web Lock, not a channel; steal only on Start call, send or "Play here instead"; the mic guard here, with #1959 and #1955 inheriting it (§10.3).
  - Review rounds and `Size findings: <n>`.
  - The broad gate's label `bf-1027`, kind `full`, and its worker count.
  - F1 and F2 to be filed.
  - The live check below.
  - The body ends `Closes #1961.` The issue's own fix list allows a Web Lock; F1 carries the case the lock cannot reach.
- **The live check (the Captain's actions, not decisions):**
  1. After the merge, rebuild `ui/dist` in `D:\ProbOS` (no restart).
  2. Open two tabs at the **same** address (both `127.0.0.1:18900` or both `localhost:18900`) on one crew member's 1:1 and start a call in one. Ezri's voice is heard once, and the other tab shows "This call is playing in another tab."
  3. Close the playing tab: the other plays. "Play here instead" moves the call and the mic.
  4. The desktop app plus a browser tab still both play (F1).
- Before the merge: `scripts/nightly_status.py --check-merge`.

## 14. Acceptance criteria

1. `grep -c -F "callSpeaker().takeOver(" ui/src/components/profile/ProfileChatTab.tsx` prints 3 (E4, E5, E8).
2. `ui/src/audio/callSpeaker.ts` has no `import` line: `grep -c "^import" ui/src/audio/callSpeaker.ts` prints 0.
3. Each §6 `old` prints 1 with `grep -c -F` in its file.
4. `git diff --name-only origin/main...HEAD` lists exactly 15 files: M1's 7, M2's 3, this prompt, `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
5. All M1 and M2 commands exit 0; the M1 baseline count rises by exactly 23.
6. The campaign of record shows 19 of 19 rows killed by their named case.
7. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1027 -- " DECISIONS.md` prints 1.
8. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1027 --receipt logs/gates/bf-1027.receipt.json`.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**External** (date used: 2026-12-15):
- **W3C Web Locks** ([link](https://w3c.github.io/web-locks/)). Absorbed as the mechanism:
  - `steal` releases the held lock and rejects its promise with `AbortError` (the re-queue in §3.1);
  - the API is `[SecureContext]` (the `unsupported` role);
  - locks are released when their agent terminates (the handoff).
- **MDN `LockManager.request`** ([link](https://developer.mozilla.org/en-US/docs/Web/API/LockManager/request)). Absorbed:
  - `ifAvailable` calls back with `null` (join never steals);
  - `signal` cannot be combined with `steal` or `ifAvailable` (`wait` alone carries it).
- **pubkey/broadcast-channel** ([link](https://fr.github.com/pubkey/broadcast-channel)) elects a leader with Web Locks where possible and falls back to messages ([README](https://cdn.jsdelivr.net/npm/broadcast-channel@7.4.0/.github/README.md)). Adapted: the lock only. The message fallback is rejected (§2).
- **tabs-broadcast** ([link](https://github.com/Rovniy/tabs-broadcast)) notes the browser releases a lock on close or crash, so no stale entries remain. Matches U2 and C1.
- **Chrome's Energy Saver freezing** ([link](https://developer.chrome.com/blog/freezing-on-energy-saver)) says a frozen page holding a lock can block waiters, which Chrome mitigates with opt-out heuristics. Considered: "Play here instead" steals, which recovers from it.

**Internal:**
- BF-765 (the ledger per document, `speechLedgerStore.ts:41-47`) and AD-1291 (the queue per document, `speechQueueStore.ts:66-69`) are the in-document half of this guarantee.
- `roadmap.md:1077` (AD-733c-7-1, a `BroadcastChannel` signal to pause `getUserMedia` while dormant) is a different purpose. Considered, not related.
- `docs/research/reference-projects.md`: no row covers browser multi-instance audio. AG-UI (`never`) is considered and deferred: it is a protocol, not tab coordination.

**Blind spots:**
1. Different addresses for one vessel do not share a lock (F1).
2. The desktop app has its own browser profile (F1).
3. Speech outside calls doubles too (F2).
4. A reply to this tab's own send, landing after the tab left that call's view, is checked as role `none` and can still be spoken here, so it could double for that one reply (recorded in DECISIONS).
5. A muted playing tab keeps the call.
6. In a non-playing tab, the output toggle reflects only that tab's preference.

## 16. Verified Against Codebase (2026-12-15, `b3b611819`; `origin/main` `600cb2746`)

```
git diff --name-only origin/main HEAD      -> only DECISIONS, PROGRESS, ledger pair, the bf-1010 prompt, bridge files, bf1010s2 spec/configs
grep claimSpeech|greetedThreadsRef|... ProfileChatTab.tsx
  829: const speechLedgerRef = useRef(sharedSpeechLedger());
  1189: const greetedThreadsRef = useRef<Set<string>>(new Set());
  1225: claimSpeech(speechLedgerRef.current, speechScopeKey(tid, requestAgentId), greetingMsg)
  1561: const arrivals = admitMessages(speechLedgerRef.current, scopeKey, messages, {
  1900: claimSpeech: (reply) => {
  2051: claimSpeech(   2206: const claimed = claimSpeech(
grep isOutputAudioEnabledNow ProfileChatTab.tsx -> 974 def; 991 `if (liveMeetingActive) return state.callAudioEnabled;`; 1226, 1568, 2056, 2222
Read ProfileChatTab.tsx:956-958 meetingActive; :963-969 isCallLiveNow; :1252-1254 setMeetingActive/startCameraStream;
  :1663-1664 greetTokenRef/sendGeneration; :1886 _callAudioOn; :1893 branch; :1917-1928 revealRepliesProgressively;
  :2109-2114 meeting open-mic; :2337 deps; :2451-2459 CallMenu; :2470/:2583/:3154 role="status"; :2790-2796 output toggle
grep getMicModeKey ProfileChatTab.tsx -> 128-129 `hxi_chat_mic_mode_${agentId}`; 132 loadMicMode
Read speechLedgerStore.ts:41-61; speechQueueStore.ts:66-94; ui/src/test/setup.ts:12,22,24,26-30
grep callAudioEnabled useStore.ts -> 830, 834 (session-scoped), 1965 `callAudioEnabled: true`, 3108
grep speakResponse\(|speechSynthesis.speak\( ui/src (non-test) -> BridgeEnvironment:176, useMeetingVoice:158, voice:388/1206,
  IntentSurface:483/517, ProfileChatTab:1231/1574/2069/2312, ProfileInfoTab:570/688
grep voice.ts -> 224 prewarmTts (status GET only); 388 speakResponse; 820 fetch('/api/avatars/tts'); 842 new Audio; 953 play; 1016 error -> _finish; 1058 onPlayRejected
grep avatars.py -> 369 attachment_id = sha256(audio); 413-417 "BF-918: tts route ... id=%s" attachment_id[:8]
grep meetingVoice.ts -> 182 claimSpeech; useMeetingVoice.ts -> 104 prewarmTts, 158 speak, 173 claimSpeech
grep useMeetingMic\( (non-test) -> only useMeetingMic.ts:68 (definition)
grep startVoiceActivity -> App.tsx:122, CompactApp.tsx:142; voiceActivity.ts:274
grep conversationController.ts -> 247 armConversationMode; 491 disarmConversationMode
Read Button.tsx:44-48 (pending prop), 66-84 (no disabled when pending; aria-disabled/aria-busy)
grep desktop/src/main -> index.ts:376-386 BrowserWindow webPreferences (no partition); runtimeConfig.ts:23 DEFAULT_RUNTIME_URL http://127.0.0.1:18900
grep api.py -> 461 app.mount("/", CacheAwareStaticFiles(directory=str(_ui_dist), html=True))
grep pins -> voicewave:21,40,45,72-74,81; audioControl:1063 callMicEnabled, 426/439/453; ad1062:185,191,199,210-211; threadTranscript:541,596-605
grep _helpers.ts -> 159 installIssue1369Isolation(context,...); 194 deny list; 211-215 speak; 216 play denied; 232 media bypass; 276 deniedHttp; 279-303 /ws/events + onEventSocket
grep playwright.*.config.ts _PORT defaults -> 5189..5227 (5229 free); playwright.config.ts:14 baseURL http://localhost:5173
grep 'chat_thread_message_appended' -> useStore.ts:3569-3570; bf720LiveDropInstrumentation.test.ts:42
grep vitest.config.ts -> environment 'jsdom', setupFiles './src/test/setup.ts'; package.json jsdom ^29, typescript ^5.7
```

### Absence Verified (2026-12-15)

```
CLAIM: no cross-tab coordination in the HXI
RUN:   Grep "BroadcastChannel|navigator\.locks|\block\.request|addEventListener\(\s*['\"]storage['\"]|SharedWorker" ui/ (no node_modules)
FOUND: only e2e capability deny lists (agent-telemetry:161, consulted-evidence:132, conversation-viewport:126, fault-visibility:33, live-tool-progress:159, _helpers:194)
HOLDS: yes, nothing in ui/src

CLAIM: no prompt or branch already covers #1961, #1959 or #1955
RUN:   Grep "#1959|BF-1025|#1955|BF-1022|#1961|BF-1027" prompts/; git branch --list -a for those numbers
FOUND: no prompt; no branch
HOLDS: yes

CLAIM: no ProfileChatTab test queries a status role
RUN:   Grep "ByRole\(['\"]status['\"]" ui/src glob *ProfileChatTab*
FOUND: no matches
HOLDS: yes

CLAIM: no useVoiceActivity hook exists
RUN:   Grep "useVoiceActivity|startVoiceActivity|createVoiceActivity" ui/src (non-test)
FOUND: startVoiceActivity only (App.tsx:122, CompactApp.tsx:142, voiceActivity.ts:274)
HOLDS: yes

CLAIM: the thread-updated event the spec might use does not exist
RUN:   Grep "'chat_thread_(updated|metadata|created|meeting)[a-z_]*'" ui/src (non-test)
FOUND: no matches
HOLDS: yes, so the spec seeds meeting_active in the thread fixture
```

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. `git log -1 --format=%H origin/main`, then the §12 BF-1010 check.
2. Re-grep each §3.4 SEARCH anchor (E1 to E9) for exactly one match. Confirm `resolveProfileThreadId`'s return type accepts `?? null`, and that `ui/src/components/ui/Button.tsx` exports `Button`.
3. Confirm the Vitest environment has no lock manager: U6's plain `callSpeaker().role('t')` is `unsupported`. If it is not, stop and report: every existing ProfileChatTab test would then run with the region.
4. Check port 5229 is free before M2.

## Build notes

**M1 (2026-12-15), commit `0bef67ab6` (tree `4b9ec7a26b3e589ef72c448a9beecc82249f02ee`).** The Builder built the seven files as the prompt wrote them: `callSpeaker.ts` and `useCallSpeaker.ts` verbatim from sections 3.1 and 3.2, the `setup.ts` reset (3.3), the `ProfileChatTab.tsx` sites E1 to E9 (64 lines added, 3 changed), the lock fake `fakeLockManager.ts` (the reference text plus a three-line header comment), and the two test files. `tsc -b` exit 0. The section 8 M1 Vitest command ran 77 files and 1029 tests, all passed (baseline 75 files and 1006 tests: +2 files and +23 tests; the 19 named cases are 23 runtime tests, because U7's `it.each` runs five). Production hashes (CRLF working files): `callSpeaker.ts` sha256 `e64c865a5fdee5a5beebc8f20778eb22d97a4eff895b1b3bc8f3ea30ebf012f3`, `useCallSpeaker.ts` `0da096e7d1620df4450d230647fde5d2f1d5a53b5403ddcdad84182cc860b34f`, `ProfileChatTab.tsx` `b6bde3128c1fc7b66ef4c040da877df89218822619a439d9d122e2d8d29953ca`.

**Amendment A1 (found by M1's run; decided by the Architect, read-only call, session `0f84dfe8-1b41-4d3a-a721-959a24700264`).** Section 3.4 E7 first put `callPlaysElsewhere` between `callAudioEnabled` and `voiceProfile` in the call-mic effect's dependencies. `ProfileChatTab.voicewave.test.tsx:72-74` source-scans `ProfileChatTab.tsx` for `[agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey[^\]]*]` (open after `ttsKey`, closed before it), so the existing test went red; the contract's pin list named `voicewave :40/:45/:81` but not this pin. The Builder built E7 as written, left the red test alone and returned it. The Architect confirmed the remedy: the new dependency goes after `ttsKey` (React does not care about the order). One line of production code, one line of section 3.4, one bullet of section 4 and the pin line of section 16 changed (commit `1d8b2d4fb`); a second Builder run changed the line in `ProfileChatTab.tsx`. A search of `ui` for `ProfileChatTab(\.tsx)?\?raw` found exactly seven source scanners (`voice.balancedEnd`, `a2ui`, `ad1062`, `ad1075`, `audioControl`, `threadTranscript`, `voicewave`); all seven are inside M1's Vitest command, and no other test or spec names the dependency array.

**Readings the Builder took where the prompt was silent** (the reviewer's Assumptions check): the bf718 harness was trimmed of unused helpers (`seed` still sets `TTS_KEY` to `'0'`); U1 also asserts the in-flight role is `none` before the first grant; U5 calls the first `leave` twice, to check it is idempotent; U6 asserts `'locks' in window.navigator` is false before the plain read; M2's "no other tab" part is a second mount after `cleanup()` and `otherTab.releaseAll()`; M3's focus assertion relies on jsdom clearing `document.activeElement` when the focused element is removed; M4's order check allows the tab's transient first arm and asserts `disarmConversationMode` was called first; M5 builds its own Start-call harness from bf718 (`ProfileChatTab.ad1062.test.tsx` has none, only a mirror and `?raw` checks), pressing `call-start` then `call-audio`, with a `PATCH /api/threads/<id>` branch added to the fetch mock, and holds the greeting POST until the grant lands (as the network round trip does in a browser); M7 uses the bf718 harness with `useMeetingVoice` mocked rather than the groupReplyIdentity fixture, with fake timers installed only after the waits (RTL's `waitFor` hangs on faked `setTimeout`); M8 sits in its own `describe` with no fake installed, and the lock hooks sit in the other `describe`, which also calls `cleanup()` before `otherTab.releaseAll()` to avoid act warnings. Departures from the prompt: none.

**M2 (2026-12-15), commit `722727ae3` (tree `4ca84af2bd18032396ce37ebb0052933bb3b6c95`).** The spec `ui/e2e/bf1027-one-call-speaker.spec.ts` (482 lines, sha256 `ab36c56b4fbb7f3bbb98f28458d8073650fc4318cd7439dc979992361c5b5c81`) and the two configs (port 5229, an empty proxy) are copies of the bf1010s2 harness with section 7's changes: two pages from one `context.newPage()` pair (created before the isolation is installed, because its init scripts read `localStorage`, which a blank page denies), the isolation's fixture map only (no `page.route`; the warm-up hook's scratch context is the one copied from bf1010s2), `afterEach` accepting only `^GET /api/chat/attachments/[0-9a-f]{64}$` in `deniedHttp`, and a 1500 ms settle before "exactly one" is read. The first run passed both bodies but `afterEach` failed on four denied `GET /api/lessons/status` reads (a harness failure, not counted); the fixture was added from bf1064. Then three runs in a row passed (the Builder's runs 2 to 4, 18 to 21 s) and the orchestrator's rerun passed (2 passed in 18.2 s). **Chromium 148.0.7778.96.** C1: the lock query after R1 read `held 1, pending 1`; R1 was synthesized once, by A; after A closed, B had no button and an empty status within 5 s (the query read `held 1, pending 0`); R2 was synthesized once, by B; B never spoke R1. C2: B's event socket dropped and returned under a new stream generation (the third snapshot) and B still waited; R3 was synthesized once, by A, and B never spoke it; focusing "Play here instead" and pressing Enter removed the button, focus landed on `Mute call audio` and was still there after a double animation frame, B's status was empty and A showed the notice and the button; the button's `aria-busy` log read `[null, "true"]`; R4 was synthesized once, by B. Report-only values: blocked capabilities were `serviceWorker.register`, `HTMLMediaElement.play` and `speechSynthesis.speak` on the page that spoke and `serviceWorker.register` alone on the one that did not; two denied media requests per case, both the allowed attachment read; no TTS POST matched no pushed message. Negative controls (spec only, each reverted and the file's hash compared): asserting A's R1 count is 2 failed C1's hard sample (`Expected length: 2, Received length: 1`) and left C2 green; asserting the focus label `Unmute call audio` failed C2's (`Received "Mute call audio"`) and left C1 green. No production repair was needed. One tooling note: the capped runner's config allow-list did not name `playwright.bf1027.config.ts`, so the Builder's first run was refused; the orchestrator added it (a tool outside the repository) and the Builder continued.

**The two neighbour specs (the orchestrator, in the Playwright lab with a real `node_modules`, synced from an export of `722727ae3` and compared by file count and SHA1).** They cannot run under the default config (it proxies `/api` and `/ws` to the live vessel) or beside another dev server on port 5173, and `meeting-avatars.spec.ts` hard-codes that port in its backend-free guard (`:16`) and in one expected URL (`:317`). The lab therefore ran them under a proxy-less config on port 5231 at `http://localhost:5231`, with `meeting-avatars.spec.ts` copied to a lab-only variant that differs from it in exactly those two port literals. `audio-output-control.spec.ts` (a live call, the one place the new region could matter): 1 passed (17.8 s and 18.8 s in two runs). `meeting-avatars` (the variant): 6 passed and 2 failed, both `bounds telemetry and recovers asset errors` (1440px and 430px), at the assertion that `bf301-progress` has the title `Loading STT model: 25%` (received `Loading STT model Xenova/whisper-tiny.en...`). The same variant on an export of `origin/main` `20678b2ef`, without this change, gave the same 6 passed and the same 2 failures with the same expected and received text, so they are not from this change (recorded as a follow-up on #2034).

**The campaign of record (section 6; each mutant applied to a copy, the file restored by its hash and compared with the blob).** Base: the M2 commit `722727ae3`, tree `4ca84af2bd18032396ce37ebb0052933bb3b6c95`; the three production files equal the hashes above. Run on 2026-12-16 UTC, 00:17Z to 00:19Z, in an export of that commit (`ui`; `node_modules` by junction). The spec was generated from section 6 and section 4 of this prompt by a script that refuses to write it unless there are 19 unique rows, every row's case has a name here that occurs in its test file at the commit, and every `old` occurs exactly once in its file. The harness's verdict `KILLED` only means "the command failed", so the named-case check was made by script over each row's full Vitest log (a suite error would not count). Baseline: `Tests 23 passed (23)`. Result: **19 of 19 rows killed by their named case, 0 restore failures.**

| Row | Mutation | Named case | Result of the 23 tests | Other cases that also failed |
|---|---|---|---|---|
| C-R1 | a join that finds the call taken no longer queues for it | U2 | 4 failed, 19 passed | 3 |
| C-R2 | a tab whose lock is stolen no longer waits in line again | U4 | 1 failed, 22 passed | 0 |
| C-R3 | a join steals the call | U3 | 12 failed, 11 passed | 11 |
| C-R4 | a `claiming` tab may play the call | U7 | 3 failed, 20 passed | 2 |
| C-R5 | a leave ignores the seat's reference count | U5 | 1 failed, 22 passed | 0 |
| C-R6 | a leave does not release the held lock | U2 | 6 failed, 17 passed | 5 |
| C-R7 | a leave does not drop the queued request | U11 | 1 failed, 22 passed | 0 |
| C-R8 | without `navigator.locks` the role is `none`, not `unsupported` | U6 | 2 failed, 21 passed | 1 |
| C-R9 | a stale request's rejection is acted on (the `live()` check is gone) | U8 | 4 failed, 19 passed | 3 |
| C-R11 | `takeOver` of a thread this document has not joined reports success | M5 | 1 failed, 22 passed | 0 |
| P-R1 | E3: the output check ignores the role | M1 | 1 failed, 22 passed | 0 |
| P-R2 | E6: the group branch ignores the role | M7 | 1 failed, 22 passed | 0 |
| P-R3 | E5: a send into a live call does not take the call | M6 | 2 failed, 21 passed | 1 |
| P-R4 | E4: Start call does not record its takeover | M5 | 1 failed, 22 passed | 0 |
| P-R5 | E7: the open-mic guard is off | M4 | 1 failed, 22 passed | 0 |
| P-R6 | E8: Play here instead is never `pending` | M3 | 1 failed, 22 passed | 0 |
| P-R7 | E8: focus is not moved to the call audio control | M3 | 1 failed, 22 passed | 0 |
| P-R8 | E8: the status region renders without Web Locks | M8 | 1 failed, 22 passed | 0 |
| P-R9 | the hook joins without taking over for a Start call | M5 | 1 failed, 22 passed | 0 |

Expected survivors: none; there were none. Leftovers (AD-1359): nothing this change made unused; the dead code of the files it touches was not touched.
