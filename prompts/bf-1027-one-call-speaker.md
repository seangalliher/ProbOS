# BF-1027 -- one open HXI plays a live call; the others show it and can take it (#1961)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16 (A2, review round 1)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16 (A3, review round 2)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16 (A4, round-three brake)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16 (A5, round-three brake, second call)
**Status:** ready to build from `origin/main` `20678b2ef`; BF-1010 slice 2 is merged (PR #2169). **Anchors** were read at `b3b611819`, which is `origin/main` `600cb2746` plus BF-1010 slice 2. BF-1010 touches no file named here: `git diff --name-only origin/main HEAD` lists only Bridge, fault, tracker and ledger files. On 2026-12-15 the orchestrator re-checked against `20678b2ef` that every SEARCH anchor of sections 3.3 and 3.4 occurs exactly once and that no file under `ui/src/components/profile`, `ui/src/audio`, `ui/src/test`, `useStore.ts`, `e2e/_helpers.ts` or `components/ui` changed since `b3b611819`. **Dependencies:** none. **Tests:** 61 new named cases (82 runtime tests) in five new files, two new test helpers, and one new browser spec (verification, 4 cases). **Numbers:** BF-1027 is the issue's own number. No new AD or BF.

**License posture.** No new dependency and no copied code. The change uses the browser's Web Locks API and the repo's own `Button`, speech ledger and isolation helper.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope (UI only):**
- One player per live call across the tabs and windows of one browser profile at one address.
- The non-playing tab's visible state and its "Play here instead" control.
- No open mic for the call in a tab that does not play it.
- A tab open before the call starts learns that it started and ended (a same-browser notice; the lock still elects).
- A tab that loses the call stops the call audio it had admitted.
- Start (1:1 and group) takes the call only for the mount and view that pressed it.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/` and every `tests/*.py`: the main lane owns the backend.
- `ui/src/audio/voice.ts` except the new `stopSpeakingFor`, its `_activeOwner` and the extraction of `stopSpeaking`'s device stop into `_stopActiveUtterance` (behaviour unchanged); `speechQueueStore.ts`, `conversationController.ts`, `voiceActivity.ts`, `meetingVoice.ts`, `useMeetingVoice.ts`, `ui/src/components/profile/profileTranscript.ts`, `speechLedgerStore.ts`, `ui/src/components/ui/*`, `ui/e2e/_helpers.ts`; `useStore.ts` and `CallMenu.tsx` stay out of scope.
- The live vessel's `D:\ProbOS\ui\dist`: never built into.
- #1959 (pause length, barge-in, the mic's release timer) and #1955 (following mic device changes).
- The desktop app plus a browser tab (F1), and doubled speech outside calls (F2).
- A server event carrying `meeting_active` (F3).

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
6. **Peers learn start and end.** `setMeetingActive` (the one choke point for the 1:1 and group Start/End) posts
   `{kind, threadId, live}` from the server's answer on the `probos-call-live` BroadcastChannel before returning.
   `startCallLiveSync()` (main.tsx, once; only where Web Locks exist) merges only `metadata.meeting_active` into a
   thread this tab holds, so its `meetingActive` and the election follow. A channel, not an election.
   A thread read that left before this tab learned a start or end cannot put the older flag back: each thread
   read in `threadApi.ts` takes a mark before it leaves and, on return, has only `metadata.meeting_active`
   replaced by what the tab learned after the mark (`store/callLiveFence.ts`: notices heard, held thread or not,
   and this tab's own Start/End answers, which are not fenced themselves). A caller that holds a read across a
   further wait before writing it fences it again with a mark taken in the same tick as the read (the sidebar's
   mount hydration, the only such caller). A view this tab builds without a read (a chat reply in a thread the
   store lacks) is, where Web Locks exist, read with `getThread` before the reply's speech decision and installed
   only after that read; the view is not pointed at the thread before it, and what this tab heard fills the view if
   the read fails (§3.19). The guarantee is this browser's knowledge: an End made where no notice reaches shows at
   the next read.
7. **Losing the call retires its audio.** On role `elsewhere`, `stopSpeakingFor(speechOwner, 'call-played-elsewhere')`
   drops this surface's queued entries and stops the playing utterance if this surface queued it (read from the
   device's owner, `_activeOwner`, set with `_activeUtteranceId`, not from the queue, which lets go of an entry at
   its 45 s join timeout while its audio or synthesis may still run); a group batch stops at its next reply. Other
   surfaces' speech is untouched.
8. **Start is scoped.** `claimStartedCall` acts only while this mount is mounted and this view still shows the
   thread; the group header calls it through `onCallStarted`.
9. A Start pressed while this view's copy is not live begins a new call and greets, whatever ended the last one;
   a call that ends elsewhere while this view shows it stops the camera.

**Rejected:**
- A `BroadcastChannel` election (a lease, a heartbeat and a tie-break to rebuild what the lock gives, for insecure contexts the Captain does not use).
- The most recently focused tab as player (focus moves without intent, so audio would jump between tabs).
- A server-side owner in this slice (backend; F1).
- Also covering ordinary voice replies outside calls (F2).
- `navigator.locks.query()` at speaking time (four synchronous speaking checks would become asynchronous; no notice, button or mic guard until something is spoken).
- A document-wide stop for a lost call (it would silence another surface).
- A time window on store writes.
- Discarding a crossed read whole.
- A store subscription clearing greeting guards.
- A fence inside the store (A4, review round 3). It is not worth doing now: the store cannot know when a write's data was read.
  - To catch every writer automatically, each of about 30 writers would have to pass its mark: `setChatThread(view, mark)` would become a public store signature, and the round would need a whole-candidate review.
  - A store that applies the record without a mark is wrong in the other direction: a read taken after an End made in another browser would be overridden by an older "live" record.
  - The server event carrying `meeting_active` (F3) retires the records entirely, so building store-level machinery now would be thrown away.
- Installing a reply's metadata-free thread view before its read (A4): the thread is then held during the read, so a notice heard in that time merges into it (`callLiveSync.ts:16-20`) and a seat joins. This send's takeover then leaves the tab `claiming` at the speech decision; `mayPlayCallAudio('claiming')` is false and the ledger claim is already made, so this tab never speaks the reply, and the steal cuts the other tab's copy. No tab speaks it.
- Pointing the view at the reply's thread (`setThreadForAgent`) before the read (A5, R4-1): the view's own effects then act on a thread whose reply is not yet claimed; the transcript load seeds the speech ledger with the persisted reply (the server appends it before it answers), so the HTTP path's claim loses and the tab takes the call without speaking the reply.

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
import { resetCallSpeakerForTests } from '../audio/callSpeaker';

beforeEach(() => {
  resetSharedSpeechLedger();
  resetSpeechArbiterForTests();
  resetLiveReadFenceForTests();
  resetCallSpeakerForTests();
});
```
REPLACE:
```ts
import { resetCallSpeakerForTests } from '../audio/callSpeaker';
// BF-1027 (review round 1): the call-live notice channel is module-scoped and importless for the same reason.
import { resetCallLiveChannelForTests } from '../store/callLiveChannel';

beforeEach(() => {
  resetSharedSpeechLedger();
  resetSpeechArbiterForTests();
  resetLiveReadFenceForTests();
  resetCallSpeakerForTests();
  resetCallLiveChannelForTests();
});
```
SEARCH `delete (globalThis as any).WebSocket;` and REPLACE with that line plus:
```ts

// BF-1027 (review round 1): Node's own BroadcastChannel reaches every channel of that name in the test process
// and keeps it alive while open, so no test opens one by accident. A test that needs the channel stubs the
// fake (`store/__tests__/fakeBroadcastChannel.ts`) with `vi.stubGlobal`.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
delete (globalThis as any).BroadcastChannel;
```
(Verify step: L3 asserts `typeof globalThis.BroadcastChannel === 'undefined'`. If the delete does not take, use `vi.stubGlobal('BroadcastChannel', undefined)` in the `beforeEach` instead, and report it.)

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

**E4, Start call (`:1252-1254`).** *Superseded by the revised E4 in §3.12 (A2); the text below is what M1 built.* SEARCH:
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

§3.5 (A2): no new UI string (the reason `call-played-elsewhere` and the `console.warn` text are not UI).

### 3.6 New: `ui/src/store/callLiveChannel.ts` (importless)

```ts
/** BF-1027 (#1961, review round 1): the started/ended notice of a call, between the tabs and windows of one
 *  browser profile at one address.
 *
 *  A tab knows a thread's call is live only from its own copy of the thread (`metadata.meeting_active`), and
 *  only the tab that pressed Start or End updates its copy (the PATCH answer); no server event carries the flag.
 *  So a tab open before the call started never joined the player election (`audio/callSpeaker.ts`) and spoke
 *  the call in its ordinary voice. `setMeetingActive` posts the server's answer here; one listener per document
 *  (`callLiveSync.ts`) merges it into that tab's copy.
 *
 *  A NOTIFIER only: the Web Lock still elects the player, so there is no lease, heartbeat or tie-break here.
 *  The HTML standard never delivers a message to the object that posted it, and this module keeps ONE object per
 *  document for both directions, so a tab never hears its own notice. Without BroadcastChannel nothing is sent.
 *  Deliberately IMPORTLESS, like `callSpeaker`: the global vitest setup resets it. */

export interface CallLiveNotice {
  threadId: string;
  live: boolean;
}

/** The part of BroadcastChannel this module uses (a fake stands in for it in Vitest). */
export interface CallLiveChannelPort {
  postMessage(message: unknown): void;
  addEventListener(type: 'message', listener: (event: MessageEvent) => void): void;
  close(): void;
}

export interface CallLiveChannel {
  /** Tell the other tabs. A no-op without BroadcastChannel. */
  publish(notice: CallLiveNotice): void;
  /** Hear the other tabs' notices; returns the unsubscribe. */
  subscribe(listener: (notice: CallLiveNotice) => void): () => void;
  /** Close the channel and forget every listener (the test reset). */
  close(): void;
}

export const CALL_LIVE_CHANNEL_NAME = 'probos-call-live';
export const CALL_LIVE_KIND = 'probos-call-live/1';

/** A notice from another tab, or null for anything else: a message is input from another document. */
export function parseCallLiveNotice(data: unknown): CallLiveNotice | null {
  if (typeof data !== 'object' || data === null) return null;
  const message = data as Record<string, unknown>;
  if (message.kind !== CALL_LIVE_KIND) return null;
  if (typeof message.threadId !== 'string' || message.threadId === '') return null;
  if (typeof message.live !== 'boolean') return null;
  return { threadId: message.threadId, live: message.live };
}

export function createCallLiveChannel(open: ((name: string) => CallLiveChannelPort) | null): CallLiveChannel {
  let opener = open;
  let port: CallLiveChannelPort | null = null;
  const listeners = new Set<(notice: CallLiveNotice) => void>();
  const ensure = (): CallLiveChannelPort | null => {
    if (port !== null || opener === null) return port;
    try {
      port = opener(CALL_LIVE_CHANNEL_NAME);
    } catch (error) {
      // Log-and-degrade: without the channel every tab behaves as before.
      console.warn('BF-1027: the call-live channel could not open; other tabs will not hear a call start', error);
      opener = null;
      return null;
    }
    port.addEventListener('message', (event) => {
      const notice = parseCallLiveNotice(event.data);
      if (notice === null) return;
      for (const listener of [...listeners]) listener(notice);
    });
    return port;
  };
  return {
    publish(notice: CallLiveNotice): void {
      ensure()?.postMessage({ kind: CALL_LIVE_KIND, threadId: notice.threadId, live: notice.live });
    },
    subscribe(listener: (notice: CallLiveNotice) => void): () => void {
      ensure();
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    close(): void {
      listeners.clear();
      port?.close();
      port = null;
      opener = null;
    },
  };
}

let shared: CallLiveChannel | null = null;

/** ONE channel per document, opened on first use. */
export function callLiveChannel(): CallLiveChannel {
  if (shared === null) {
    const Channel = (globalThis as { BroadcastChannel?: new (name: string) => CallLiveChannelPort }).BroadcastChannel;
    shared = createCallLiveChannel(typeof Channel === 'function' ? (name) => new Channel(name) : null);
  }
  return shared;
}

/** Test seam, called from the global vitest setup: closes this document's channel and forgets it, so the next
 *  `callLiveChannel()` reads BroadcastChannel again. */
export function resetCallLiveChannelForTests(): void {
  const previous = shared;
  shared = null;
  previous?.close();
}
```

### 3.7 New: `ui/src/store/callLiveSync.ts`

```ts
import { useStore } from './useStore';
import { callLiveChannel, type CallLiveChannel, type CallLiveNotice } from './callLiveChannel';
import { callSpeaker } from '../audio/callSpeaker';

/** BF-1027 (#1961, review round 1): merge another tab's started/ended notice into this tab's copy of the
 *  thread, so the view's `meetingActive`, and with it the player election, follows the call. ONLY the flag
 *  changes; the rest of the thread is this tab's own (a whole-thread write is what clobbered fresh participants,
 *  AD-971 in `ChatsPanel.tsx`). A thread this tab does not hold is left alone: it reads the server's value when
 *  it loads it. A notice that matches the copy changes nothing, so nothing re-renders. */
export function applyCallLiveNotice(notice: CallLiveNotice): void {
  const state = useStore.getState();
  const current = state.chatThreads.get(notice.threadId);
  if (current === undefined) return;
  const metadata = current.metadata ?? {};
  if (Boolean(metadata.meeting_active) === notice.live) return;
  state.setChatThread({ ...current, metadata: { ...metadata, meeting_active: notice.live } });
}

/** Listen for the notices in this document (`main.tsx`, once). Without Web Locks there is no election to feed,
 *  so nothing listens and every tab behaves as before. Returns the unsubscribe (tests). */
export function startCallLiveSync(channel: CallLiveChannel = callLiveChannel()): () => void {
  if (callSpeaker().role(null) === 'unsupported') return () => undefined;
  return channel.subscribe(applyCallLiveNotice);
}
```

### 3.8 `ui/src/components/sidebar/threadApi.ts`

*Amended by A3 (review round 2): `setMeetingActive` now reads its answer through `requestThreadPatch` and records it (`recordCallLive`) before it publishes, and every thread read takes a fence mark; the `setMeetingActive` body below is superseded by §3.16.*

SEARCH `import type { AD791aChatThreadView } from '../../store/useStore';` and REPLACE with that line plus `import { callLiveChannel } from '../../store/callLiveChannel';`.

SEARCH:
```ts
): Promise<AD791aChatThreadView | null> {
  return patchThread(threadId, { meeting_active: active });
}
```
REPLACE:
```ts
): Promise<AD791aChatThreadView | null> {
  const updated = await patchThread(threadId, { meeting_active: active });
  // BF-1027 (#1961, review round 1): tell this browser's other tabs before the caller shows the change, so a tab
  // open before the call started joins the player election (and leaves it when the call ends). The server's
  // answer is sent, not the request. Every Start and End control comes through here.
  if (updated) callLiveChannel().publish({ threadId, live: Boolean(updated.metadata?.meeting_active) });
  return updated;
}
```

### 3.9 `ui/src/main.tsx`

SEARCH `import { acquireApprovalPolling } from './store/approvalPolling';` and REPLACE with that line plus `import { startCallLiveSync } from './store/callLiveSync';`.

SEARCH `void registerServiceWorker();` and REPLACE with:
```ts
void registerServiceWorker();

// BF-1027 (#1961, review round 1): a call started or ended in another tab of this browser reaches this tab's
// copy of the thread, so the tab joins (or leaves) the call's player election.
startCallLiveSync();
```

### 3.10 `ui/src/audio/voice.ts`

*Amended by A3 (review round 2): `stopSpeakingFor`'s body below is superseded by §3.17: it reads the device's owner (`_activeOwner`, set with `_activeUtteranceId`), not the queue.*

SEARCH:
```ts
export function stopSpeaking(): void {
  flushSpeechQueue('barge-in');
  // Also ends any AD-1071 sentence queue still feeding the device: without
```
REPLACE:
```ts
export function stopSpeaking(): void {
  flushSpeechQueue('barge-in');
  _stopActiveUtterance();
}

/** BF-1027 (#1961, review round 1): stop ONE surface's speech. Its queued entries are dropped (with `reason`),
 *  and the utterance now playing is stopped only when that surface queued it. A tab that loses a live call to
 *  another tab calls it, so the call's audio stops here at once (a long reply is one entry of many sentences)
 *  without silencing another surface (the Ship's Computer, a sibling profile) that is queued or speaking.
 *  `stopSpeaking` stays the Captain's stop of everything. */
export function stopSpeakingFor(owner: string, reason: string): void {
  const active = speechQueueState().entries.find((entry) => entry.started);
  flushSpeechQueue(reason, owner);
  if (active !== undefined && active.owner === owner) _stopActiveUtterance();
}

/** AD-1291 / BF-918: stop the utterance now playing and the sentence queue feeding it: the device half of
 *  `stopSpeaking`, shared with `stopSpeakingFor` since BF-1027. */
function _stopActiveUtterance(): void {
  // Also ends any AD-1071 sentence queue still feeding the device: without
```
The rest of the old body (from `// this, cancelling…` through the closing `}`) stays as it is and now closes `_stopActiveUtterance`.

### 3.11 `ui/src/components/profile/GroupChatHeader.tsx` (G1)

SEARCH:
```ts
interface GroupChatHeaderProps {
  threadId: string;
}

export function GroupChatHeader({ threadId }: GroupChatHeaderProps): ReactElement | null {
```
REPLACE:
```ts
interface GroupChatHeaderProps {
  threadId: string;
  /** BF-1027 (#1961, review round 1): called when this header has started the call, after the server answered
   *  and before the store shows it live, so the view can take the call for this tab, as the 1:1 Start does. */
  onCallStarted?: (threadId: string) => void;
}

export function GroupChatHeader({ threadId, onCallStarted }: GroupChatHeaderProps): ReactElement | null {
```
SEARCH:
```ts
    const updated = await setMeetingActive(threadId, !meetingActive);
    if (updated) setChatThread(updated);
```
REPLACE:
```ts
    const updated = await setMeetingActive(threadId, !meetingActive);
    // BF-1027 (#1961, review round 1): starting the call here is the Captain choosing this tab to play it.
    if (updated && !meetingActive && updated.metadata?.meeting_active) onCallStarted?.(threadId);
    if (updated) setChatThread(updated);
```

### 3.12 `ProfileChatTab.tsx`: E10 to E15, and E4 revised

**E10.** SEARCH `  speakResponse, stripMarkdownForSpeech, flushSpeechQueue, type VoiceProfile,` → REPLACE `  speakResponse, stripMarkdownForSpeech, flushSpeechQueue, stopSpeakingFor, type VoiceProfile,`.

**E11 + E12, after the E2 focus effect.** SEARCH:
```ts
    if (active === null || active === document.body) outputAudioToggleRef.current?.focus();
  }, [callPlaysElsewhere]);
```
REPLACE: the same two lines, then:
```ts
  // BF-1027 (#1961, review round 1): when another tab plays this call, the call audio this view had already
  // admitted stops here too: its queued entries, and the utterance now playing when this view queued it (a long
  // reply is one entry of many sentences). Another surface's speech is untouched. Every speaking path checks the
  // role in the same turn as it speaks, so nothing is admitted after this.
  useEffect(() => {
    if (callSpeakerRole !== 'elsewhere') return;
    stopSpeakingFor(speechOwner, 'call-played-elsewhere');
  }, [callSpeakerRole, speechOwner]);
  // BF-1027 (review round 1): a Start press takes the call only for the mount, and the view, that pressed it. Its
  // continuation runs after the server answers; by then the Captain may have moved this view to another thread,
  // or this mount may have ended and a newer one taken its seat.
  const callMountedRef = useRef(false);
  useEffect(() => {
    callMountedRef.current = true;
    return () => { callMountedRef.current = false; };
  }, []);
  const claimStartedCall = useCallback((tid: string): void => {
    if (!callMountedRef.current) return;
    const state = useStore.getState();
    const viewThread = resolveProfileThreadId(
      outputPolicyThreadIdRef.current, state.activeProfileThreadId, state.threadIdByAgent, outputPolicyAgentIdRef.current,
    );
    if (viewThread !== tid) return;
    // Recorded before the caller's store update, which renders the call live and runs the join that consumes it.
    if (!callSpeaker().takeOver(tid)) callTakeOverRef.current = tid;
  }, []);
```
(This sits above the definition of `toggleOutputAudio`, which matters for the pin `audioControl.test.tsx:1064`: that pin forbids `stopSpeaking` within 500 characters after `toggleOutputAudio`.)

**E4 (revised; replaces §3.4's E4).** SEARCH:
```ts
      // BF-1027: starting the call here is the Captain choosing this tab to play it. Recorded before the store
      // update, which renders the call live and runs the join that consumes it.
      if (updated && !callSpeaker().takeOver(tid)) callTakeOverRef.current = tid;
```
REPLACE:
```ts
      // BF-1027: starting the call here is the Captain choosing this tab to play it, while this mount still shows
      // that thread (review round 1). Before the store update, which renders the call live.
      if (updated && updated.metadata?.meeting_active) claimStartedCall(tid);
```
SEARCH `  }, [activeThreadId, agentId, callBusy, triggerCallGreeting]);` → REPLACE `  }, [activeThreadId, agentId, callBusy, triggerCallGreeting, claimStartedCall]);`.

**E13.** SEARCH `              shouldContinue: ownsSpeech,` → REPLACE:
```ts
              // BF-1027 (review round 1): the batch also stops at its next reply once another tab plays the call.
              shouldContinue: () => ownsSpeech() && mayPlayCallAudio(callSpeaker().role(groupThreadId)),
```

**E14.** *Amended by A3 (review round 2): the `greetedThreadsRef.current.delete(ended)` line below is superseded by §3.18, which deletes it and replaces E14's comment.* SEARCH:
```ts
  const greetedThreadsRef = useRef<Set<string>>(new Set());
  const greetTokenRef = useRef(0);
```
REPLACE: the same two lines, then:
```ts
  // BF-1027 (#1961, review round 1): a call can now end in another tab (the started/ended notice), so a view that
  // sees the call it shows end does what its own End does: the next call greets again, and the camera stops.
  const liveCallThreadRef = useRef<string | null>(null);
  useEffect(() => {
    const ended = !meetingActive && liveCallThreadRef.current !== null && liveCallThreadRef.current === activeThreadId
      ? liveCallThreadRef.current
      : null;
    liveCallThreadRef.current = meetingActive && activeThreadId ? activeThreadId : null;
    if (ended === null) return;
    greetedThreadsRef.current.delete(ended); // BF-1027 R1: the next Start of this call greets again
    void stopCameraStream(); // BF-1027 R1: as this view's own End stops it
  }, [meetingActive, activeThreadId]);
```

**E15.** SEARCH `      {activeThreadId && <GroupChatHeader key={activeThreadId} threadId={activeThreadId} />}` → REPLACE `      {activeThreadId && <GroupChatHeader key={activeThreadId} threadId={activeThreadId} onCallStarted={claimStartedCall} />}`.

### 3.13 New: `ui/src/store/callLiveFence.ts` (importless)

```ts
/** BF-1027 (#1961, review round 2): the freshness fence for a call's live flag in this tab.
 *
 *  A thread read (a GET, the list, a PATCH answer) that left before this tab learned that a call started or ended
 *  can come back after it with the server's older `meeting_active`; written into the store, it erased the notice
 *  and nothing corrected it (no event carries the flag). Each read takes a mark before it leaves; when it returns,
 *  a record made after that mark replaces the flag in the answer, and only the flag. A read that left after the
 *  record is newer than it and is kept as the server sent it.
 *
 *  Recorded: every notice this tab hears (`callLiveSync.applyCallLiveNotice`, held thread or not) and every answer
 *  to this tab's own Start or End (`threadApi.setMeetingActive`). One entry per thread that had a call in this
 *  document's life; nothing prunes them. Prior art: `liveReadFence.ts` (#1375), whose per-key stamps decide whether
 *  a whole read applies; here the rest of the read is fresh, so one field is replaced with the recorded value.
 *  Deliberately IMPORTLESS, like `callLiveChannel`: the global vitest setup resets it. */

interface CallLiveRecord {
  at: number;
  live: boolean;
}

let clock = 0;
const records = new Map<string, CallLiveRecord>();

/** Record that this tab learned, now, whether `threadId`'s call is live. */
export function recordCallLive(threadId: string, live: boolean): void {
  clock += 1;
  records.set(threadId, { at: clock, live });
}

/** Take before a thread read leaves; give it to `fenceCallLive` when the read returns. */
export function callLiveMark(): number {
  return clock;
}

/** The thread as read, with `metadata.meeting_active` replaced when this tab learned the call's state after `mark`.
 *  Every other field is the read's. The same object when nothing changes. */
export function fenceCallLive<T extends { id: string; metadata?: Record<string, unknown> }>(thread: T, mark: number): T {
  const record = records.get(thread.id);
  if (record === undefined || record.at <= mark) return thread;
  const metadata = thread.metadata ?? {};
  if (Boolean(metadata.meeting_active) === record.live) return thread;
  return { ...thread, metadata: { ...metadata, meeting_active: record.live } };
}

/** Test seam, called from the global vitest setup. */
export function resetCallLiveFenceForTests(): void {
  clock = 0;
  records.clear();
}
```

### 3.14 `ui/src/test/setup.ts`

- Add `import { resetCallLiveFenceForTests } from '../store/callLiveFence';` after the `callLiveChannel` import (`:29`).
- Add `resetCallLiveFenceForTests();` after `resetCallLiveChannelForTests();` (`:36`).

### 3.15 `ui/src/store/callLiveSync.ts`

- Add the import `import { recordCallLive } from './callLiveFence';`.
- The first lines of `applyCallLiveNotice`'s body become:

```ts
  // BF-1027 (review round 2): recorded first, held thread or not, so a thread read already in flight cannot put
  // the older flag back when it lands (`callLiveFence.ts`).
  recordCallLive(notice.threadId, notice.live);
  const state = useStore.getState();
```

### 3.16 `ui/src/components/sidebar/threadApi.ts`

**Rule:** every exported function whose answer carries a thread view takes `const mark = callLiveMark();` before its request, and fences the success answer. `setMeetingActive` records its answer instead and is not fenced.

- **Import.** After `import { callLiveChannel } from '../../store/callLiveChannel';` add `import { callLiveMark, fenceCallLive, recordCallLive } from '../../store/callLiveFence';`.
- **`fetchNotificationContext` (`:95`).** Put `const mark = callLiveMark();` before its `try {`, and change the success branch to:
  `      ? { kind: 'success', context: { ...context, thread: fenceCallLive(context.thread, mark) } }`
- **`listThreads` (`:117`).** Put `const mark = callLiveMark();` after `const limit = …;`, and change the return to:
  `    return Array.isArray(data?.threads) ? data.threads.map((thread) => fenceCallLive(thread, mark)) : [];`
- **`searchThreads` (`:130`).** Put the mark after the `query.trim()` guard, and change the return to:
  `data.results.map((thread) => fenceCallLive(thread, mark))`
- **`readThreadPresence` (`:598`).** Put the mark before `try`, and change the found branch to:
  `      ? { kind: 'found', thread: fenceCallLive(data as unknown as AD791aChatThreadView, mark) }`
- **`createThread`, `getThread`, `getOrCreateAgentThread`, `addParticipant`, `removeParticipant`.** Put the mark as the first statement. Change each success return `return data && typeof data.id === 'string' ? data : null;` to `return data && typeof data.id === 'string' ? fenceCallLive(data, mark) : null;`. That line is identical in all five, so give each SEARCH its function-specific lines before it: the `routers/threads.py:117` comment; `if (!res.ok) return null;` after the `signal === undefined ? await fetch(url)` line; `...(signal === undefined ? {} : { signal }),`; `JSON.stringify({ agent_id: agentId })`; `{ method: 'DELETE' },\n    );`.
- **`patchThread` (`:548-564`).** Replace with:

```ts
export async function patchThread(
  threadId: string,
  body: PatchThreadBody,
): Promise<AD791aChatThreadView | null> {
  const mark = callLiveMark();
  const updated = await requestThreadPatch(threadId, body);
  return updated === null ? null : fenceCallLive(updated, mark);
}

/** The PATCH itself, unfenced: `setMeetingActive` reads its own Start or End answer through it (BF-1027 R2). */
async function requestThreadPatch(
  threadId: string,
  body: PatchThreadBody,
): Promise<AD791aChatThreadView | null> {
  // (the old patchThread body, unchanged: try { fetch PATCH … } catch { return null; })
}
```

- **`setMeetingActive` (`:644-654`).** Its body becomes:

```ts
  const updated = await requestThreadPatch(threadId, { meeting_active: active });
  // BF-1027 (#1961, review round 1): tell this browser's other tabs before the caller shows the change, so a tab
  // open before the call started joins the player election (and leaves it when the call ends). The server's
  // answer is sent, not the request. Every Start and End control comes through here.
  if (updated) {
    const live = Boolean(updated.metadata?.meeting_active);
    // BF-1027 (review round 2): this tab's own answer is the newest it knows, so a thread read that left before it
    // cannot put the older flag back. The answer itself is not fenced: it is the server's word on this press.
    recordCallLive(threadId, live);
    callLiveChannel().publish({ threadId, live });
  }
  return updated;
```

**Notes (review round 2, finding N1).**
- **Aborted or failed request:** the helper returns null, `[]` or `unavailable`. The mark is a local number, so nothing is recorded or written.
- **`hydrateChatThreads`:** fed by `listThreads`, which is fenced element by element, but its only caller (`ThreadSidebar`'s mount effect) writes after `listProjects` also answers, so a notice heard in between would be erased. The effect takes `callLiveMark()` before the `Promise.all` and fences each thread again just before `hydrateChatThreads` (A4, R3-1). The store action is untouched.
- **The poster's own PATCH answer:** it is not fenced but is recorded. A notice that crosses it remains blind spot 8.
- **Without Web Locks:** nothing subscribes, so no peer records exist. Two speech decisions differ from the base. Own answers are still recorded, so a read that crosses this tab's own Start keeps it live. E16's greeting reset at Start (§3.18) also runs without Web Locks: a Start pressed while this view's copy is not live greets, where the base suppressed the greeting after an End this mount did not make. These two are the exceptions to property 2. §3.19's unheld-thread read is gated on Web Locks and is not one.

### 3.17 `ui/src/audio/voice.ts`: `_activeOwner`

Confirmed: there is one source. `_activeUtteranceId` is assigned only at `:240` (reset), `:660` (`_playNow`) and `:1245` (`_stopActiveUtterance`), and only `voice.ts` calls `speechSynthesis.speak` (Grep: `voice.ts:1206`). So `_activeOwner` names the owner of whatever the device plays. After a natural finish with nothing queued, a stop for that owner cancels an idle device, which is harmless.

```ts
// after `let _activeUtteranceId: number | null = null;` (:264)
/** BF-1027 (#1961, review round 2): the surface (`owner`) whose utterance holds the device, set and cleared with
 *  `_activeUtteranceId`. The queue lets go of an entry when its join timer fires while that utterance's audio or
 *  synthesis can still be running, so `stopSpeakingFor` reads the device's owner here, not the queue. */
let _activeOwner: string | null = null;
```

- **Reset (`:240`).** Add `  _activeOwner = null;` after `  _activeUtteranceId = null;`. The SEARCH includes the following `_pendingFirstSound = null;` line.
- **`_playNow` (`:660`).** It becomes `  _activeUtteranceId = utterance_id;` followed by `  _activeOwner = entry.owner ?? null;`, then `_wakeFirstSoundGates();`.
- **`_stopActiveUtterance` (`:1245`).** Add `  _activeOwner = null; // BF-1027 R2: a stopped device has no owner` after `_activeUtteranceId = null;`.
- **`stopSpeakingFor`.** Its body becomes `flushSpeechQueue(reason, owner);` followed by `if (_activeOwner === owner) _stopActiveUtterance();`. Add to its docstring: "even after the queue let go of it at its join timeout (review round 2)".

`stopSpeaking()` is unchanged; it clears the owner through `_stopActiveUtterance`. There are no other callers.

### 3.18 `ProfileChatTab.tsx`: E14 revised, and the Start rule E16

The guard is read in one place: `triggerCallGreeting`, called only from `handleStartCall` (`:1318`; Grep `triggerCallGreeting` shows `:1249/1250/1252/1318/1322`). Start is offered only while the view shows the call not live (`CallMenu.tsx:86-108`). So the Start can decide whether the call is new, with no tracking.

**Notes (review round 2, finding N3).**
- No guard is added after `setChatThread(updated)` while live, because the decision comes before the PATCH.
- A stale hydration can't clear a guard mid-call: nothing clears it except End and Start.
- A thread missing from the store reads as not live, so its Start greets. That is correct: the view offers Start.
- StrictMode: there is no new effect.
- A retry after a failed PATCH now greets. Today `:1318` adds the guard even when `updated` is null.

**E14 (revised; amends §3.12).** The comment becomes:
```ts
  // BF-1027 (#1961, review round 1): a call can now end in another tab (the started/ended notice), so a view that
  // sees the call it shows end stops the camera, as its own End does. Whether the next Start greets is decided at
  // that Start (review round 2), because this view may have shown another thread when the call ended.
```
Delete `    greetedThreadsRef.current.delete(ended); // BF-1027 R1: the next Start of this call greets again`. This retires P-R14; keeping it would mask P-R17 in M15.

**E16 (the Start rule).** In `handleStartCall`, between `tid = thread.id;\n      }` and `const updated = await setMeetingActive(tid, true);`:
```ts
      // BF-1027 (#1961, review round 2): a Start pressed while this view's copy of the thread is not live begins a
      // new call, so the greeting is owed again, whatever ended the last one: this view's End, another tab's, or an
      // End this mount never saw because it showed another thread at the time (the persistent CompactApp mount).
      if (!isCallLiveNow(tid)) greetedThreadsRef.current.delete(tid);
```
Its deps become `[activeThreadId, agentId, callBusy, triggerCallGreeting, claimStartedCall, isCallLiveNow]`. `isCallLiveNow` is a stable `useCallback([])` at `:1007`, defined before this handler.

- **Pins kept:** `ad1062:185` (`greetedThreadsRef`), `:190` (`void triggerCallGreeting(tid)`), `:191` (`greetedThreadsRef.current.delete(activeThreadId)` in `handleEndCall`, now redundant and kept for the pin, not a row).
- **Blind spot 13:** the guard now matters only for a Start pressed while the view shows the call live, which the menu doesn't offer.

### 3.19 `ThreadSidebar.tsx` and `ProfileChatTab.tsx`: the repairs of review round 3 (A4; R3-2 amended by A5)

R3-1 and R3-2 are two store writers that N1's fence census missed, not a new failure class (§5 now holds the complete census). The fence is applied when a read helper returns, but stale data gets in when the store is written. Round 2 censused the read helpers; round 3 found the two write points that sit outside them. One caller waits on another request before it writes (R3-1). One writer builds a view without any read (R3-2).

**R3-1: `ThreadSidebar.tsx` only.** `hydrateChatThreads` stays unchanged; it is a whole-map write from AD-791a.

**Import.** After `import { useStore, type AD791aChatThreadView, type ProjectView } from '../../store/useStore';` add `import { callLiveMark, fenceCallLive } from '../../store/callLiveFence';`.

**The mount effect.** SEARCH:
```ts
    void (async () => {
      // AD-793: hydrate threads + projects in parallel.
      const [threads, projectList] = await Promise.all([
        listThreads({ includeArchived: false, limit: 100 }),
        listProjects({ includeArchived: false, limit: 100 }),
      ]);
      if (cancelled) return;
      if (threads.length > 0) hydrateChatThreads(threads);
```
REPLACE:
```ts
    void (async () => {
      // BF-1027 (#1961, review round 3): the list is fenced when it answers, but it is written only after the
      // projects answer too; a call notice heard in between would be erased by the whole-map write. The mark is
      // taken in the same tick as the list's own, so fencing again here covers the wait.
      const callMark = callLiveMark();
      // AD-793: hydrate threads + projects in parallel.
      const [threads, projectList] = await Promise.all([
        listThreads({ includeArchived: false, limit: 100 }),
        listProjects({ includeArchived: false, limit: 100 }),
      ]);
      if (cancelled) return;
      if (threads.length > 0) hydrateChatThreads(threads.map((thread) => fenceCallLive(thread, callMark)));
```

- **Why the mark is equivalent to the helper's own.** `listThreads` takes its mark synchronously at `threadApi.ts:122`. No record can be made between the two marks, so they are equal.
- **No Web Locks gate is needed.** Without Web Locks, only this tab's own answers are recorded, which is the existing documented exception.
- **No other caller holds a fenced result across a wait.** Each other caller writes in a synchronous or microtask-only continuation (census in §5).
  - `ChatsPanel:231` keeps the list in local state, not the store.
  - `ChatsPanel:375` uses the list copy only when its GET fails; that fallback is already blind spot 11.
  - `requestProgressThread` (`ProfileChatTab.tsx:321-341`) is a `Promise.race`, so it adds no task boundary.

**R3-2: `ProfileChatTab.tsx`.** The repair combines a fenced `getThread` read with a mark-0 fence on the metadata-free view, which serves only if the read fails. In the election case nothing in this tab points the view at the thread, or installs it, until after the read. While the thread is not held, a notice is only recorded (`callLiveSync.ts:17`) and `getThread`'s own mark fences it into the answer. While the view does not resolve to the thread, none of its effects (the call join, the transcript load and its speech seed, the progress read) acts on it. All of it runs only where Web Locks exist.

**Step 1.** After `import { useStore, type AD791aChatThreadView } from '../../store/useStore';` add `import { fenceCallLive } from '../../store/callLiveFence';`.

**Step 2.** SEARCH `    let associationRevision = 0;` → REPLACE: the same line, then:
```ts
    // BF-1027 (review round 3): only where an election exists; without Web Locks a reply speaks as before.
    const callElectionSupported = callSpeaker().role(null) !== 'unsupported';
    let unheldThreadId: string | null = null;
    let unheldView: AD791aChatThreadView | null = null;
```

**Step 3 (A5).** The association block (`:2060-2086` on `d3d9d8b`; the SEARCH is the base's text of it, `:1985-2004`). SEARCH:
```ts
      if (associationStillCurrent && typeof data?.thread_id === 'string' && data.thread_id.length > 0) {
        useStore.getState().setThreadForAgent(requestAgentId, data.thread_id);
        // AD-794: when the response carries an updated thread title
        // (first-turn auto-name fired) or any other thread fields,
        // hydrate the local chatThreads map so the future sidebar
        // (AD-792) sees the rename without a full reload.
        const _threadView = useStore.getState().chatThreads.get(data.thread_id);
        if (typeof data?.title === 'string' && data.title.length > 0) {
          const _next = _threadView
            ? { ..._threadView, title: data.title, last_active_at: Date.now() / 1000 }
            : {
                id: data.thread_id,
                title: data.title,
                participants: [requestAgentId],
                created_at: Date.now() / 1000,
                last_active_at: Date.now() / 1000,
              };
          useStore.getState().setChatThread(_next);
        }
      }
```
REPLACE:
```ts
      if (associationStillCurrent && typeof data?.thread_id === 'string' && data.thread_id.length > 0) {
        const _threadView = useStore.getState().chatThreads.get(data.thread_id);
        // BF-1027 (review rounds 3 and 4): the server answers a send without a thread with the agent's EXISTING
        // default (`get_or_create_default_for_agent`), whose call may already be live in another tab. A thread this
        // tab does not hold is read below; until the read settles this view is not pointed at it and nothing is
        // installed for it, so no effect of the view (the call join, the transcript load and its speech seed) acts on
        // it early.
        if (_threadView === undefined && callElectionSupported) unheldThreadId = data.thread_id;
        else useStore.getState().setThreadForAgent(requestAgentId, data.thread_id);
        // AD-794: when the response carries an updated thread title
        // (first-turn auto-name fired) or any other thread fields,
        // hydrate the local chatThreads map so the future sidebar
        // (AD-792) sees the rename without a full reload.
        if (typeof data?.title === 'string' && data.title.length > 0) {
          const _next = _threadView
            ? { ..._threadView, title: data.title, last_active_at: Date.now() / 1000 }
            : {
                id: data.thread_id,
                title: data.title,
                participants: [requestAgentId],
                created_at: Date.now() / 1000,
                last_active_at: Date.now() / 1000,
              };
          const _defer = _threadView === undefined && callElectionSupported;
          if (_defer) unheldView = _next;
          else useStore.getState().setChatThread(_next);
        }
      }
```

**Step 4 (A5).** After the association block's closing `}` (`:2086` on `d3d9d8b`, `:2004` on the base), before `// AD-809`; the read block it replaces is `:2090-2105` on `d3d9d8b`. It comes before the system and refusal returns, so the view learns the call whatever kind of reply arrives. SEARCH:
```ts
      }
      // AD-809: the /personality slash command returns {system: true,
```
REPLACE:
```ts
      }
      // BF-1027 (#1961, review round 3): the reply landed in a thread this tab did not hold. Read it (bounded like the
      // send's own thread lookup) before anything decides this reply's speech; a send into a live call is the Captain
      // choosing this tab (E5), applied now that the call is known.
      const unheld = unheldThreadId;
      if (unheld !== null) {
        // Taken before the wait: a navigation that moves this agent's thread during it wins over this send.
        const mappedAtAnswer = useStore.getState().threadIdByAgent.get(requestAgentId);
        const resolved = await requestProgressThread(
          signal => getThread(unheld, signal), new AbortController().signal, 1500,
        );
        const held = useStore.getState().chatThreads.get(unheld);
        // A view built without a read carries no flag; what this tab heard of the call fills it (mark 0: every record
        // is newer). If the read fails, a copy another writer installed during it is kept as it is; an answer replaces
        // it, and its call flag is already fenced against what this tab heard.
        const fallback = held ?? (unheldView === null ? undefined : fenceCallLive(unheldView, 0));
        const view = resolved ?? fallback;
        // BF-1027 (review round 4): the view is pointed at the thread only now. Nothing awaits from here to this reply's
        // speech claim below, so that claim and the takeover are taken before any effect of this view sees the thread.
        if (useStore.getState().threadIdByAgent.get(requestAgentId) === mappedAtAnswer) {
          useStore.getState().setThreadForAgent(requestAgentId, unheld);
        }
        // Before the store update, which renders the call live and runs the join that consumes it. The thread was not
        // held, so no seat exists: the claim is recorded for that join, and the decision below sees role 'none'.
        if (view && Boolean(view.metadata?.meeting_active)) claimStartedCall(unheld);
        if (view && view !== held) useStore.getState().setChatThread(view);
      }
      // AD-809: the /personality slash command returns {system: true,
```

- The system and refusal returns stay after this block, so the view is pointed at the thread whatever kind of reply arrives, as in A4.
- The output policy and `claimSpeech` stay at `:2151-2158`, unchanged.
- Without Web Locks the `else` branch is the base's line, so nothing changes there.

**Step 5.** Add `claimStartedCall` after `isCallLiveNow` in `sendText`'s dependency list (`:2153`). SEARCH:
```ts
  }, [agentId, threadId, sending, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, speechOwner, setInput, setPendingAttachments, setAttachError, composerOwner]);
```
REPLACE:
```ts
  }, [agentId, threadId, sending, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, claimStartedCall, speechOwner, setInput, setPendingAttachments, setAttachError, composerOwner]);
```
No test pins that list: a Grep of the test folders for `isCallLiveNow` finds none.

**What the repair does:**
- **The reply's speech.** The view is pointed at the thread, the takeover claim is recorded and the thread is installed after the read. Nothing awaits from there to `claimSpeech`, so this reply's claim is taken before any effect of the view sees the thread, as in the base, where the map write and the claim share one task. The role is `'none'` at the decision, so this tab plays the reply as `'interactive'`.
  - The join then consumes the takeover intent and steals the lock. The other tab becomes `elsewhere`, and its `stopSpeakingFor` stops its copy of the reply.
  - There is a brief overlap of one render plus one lock steal. Until the steal is granted, the holder is still `speaker` and keeps playing; at the grant it becomes `elsewhere` and `stopSpeakingFor` cuts its copy. This is the election's convergence whenever a steal is in flight. Record it.
- **E5's takeover.** It runs through `claimStartedCall`, which checks that this mount is still mounted and that its view shows this thread. After the post-read `setThreadForAgent`, the view resolves to this thread.
- **The mic guard.** It applies from the next render, because `meetingActive` is then true. The takeover makes this tab the player, so its mic is allowed.
- **Latency.** One localhost GET, at most 1500 ms, only when the store lacks the reply's thread. That is a first turn on a thread this tab has not seen. Held threads see no change. Until the read settles (at most 1500 ms) the view shows the agent's conversation; the reply is rendered after the read in any case (`:2126`). Supported cold case: two thread GETs (the send read, then one progress read).
- **If the read fails.** The tab falls back to what it heard: the view it built, filled by the mark-0 fence, covers the case where this tab heard a notice. If it heard none and the reply has no title, nothing changes; that is the accepted residual.
- **Without Web Locks.** The gate makes the block inert, so property 2 is unchanged by R3-2. jsdom has no `navigator.locks`, so every existing test also sees the block inert.

**The one case this leaves open.** A view that already resolves to the reply's thread while the store lacks its copy: a known mapping with no installed thread, after a first send whose read failed and whose reply had no title. Or a navigation into that thread during §3.19's read. The view's own effects can then act during the read, and the reply can go unspoken. A navigation that moves this agent's mapping during the read wins, so the send then does not take the call. Recorded as blind spot 14 (§15); it is not a finding.

**Note.** The first R3-2 sequence of the Architect's answer (the view installed, fenced with mark 0, before the read) was replaced after a finding of the orchestrator's: a seat that joins during the read leaves the tab `claiming` at the speech decision (§2, Rejected); read this section, not that answer. A5 (round 4, R4-1): A4 published the association before the read, so the view's first transcript load could seed the reply's claim during it. A5 moves the map write after the read and closes the window both failed sequences used, not one consumer.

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

**Lock fake additions (A2, `fakeLockManager.ts`).** SEARCH:
```ts
      return new Promise((resolve, reject) => {
        const entry: Entry = { name, cb, resolve, reject };
```
REPLACE:
```ts
      return new Promise((resolve, reject) => {
        // BF-1027 R1: the option sets the browser refuses, and a signal already aborted (W3C Web Locks, request()).
        if ((options.steal && options.ifAvailable) || (options.signal && (options.steal || options.ifAvailable))) {
          reject(new DOMException('The lock request options are not supported together', 'NotSupportedError'));
          return;
        }
        if (options.signal?.aborted) { reject(abortError()); return; }
        const entry: Entry = { name, cb, resolve, reject };
```
`clientId` is not modelled; no code reads it.

**New helper `ui/src/store/__tests__/fakeBroadcastChannel.ts`:**
```ts
type Listener = (event: MessageEvent) => void;
const buses = new Map<string, Set<FakeBroadcastChannel>>();

/** One instance per document; instances that share a name are tabs of one browser profile at one address.
 *  Delivery follows the HTML standard: a structured clone, never to the posting object, after the current turn
 *  (a microtask here, so a test settles quickly). */
export class FakeBroadcastChannel {
  static reset(): void { buses.clear(); }
  static openCount(name: string): number { return buses.get(name)?.size ?? 0; }
  readonly name: string;
  onmessage: Listener | null = null;
  private readonly listeners = new Set<Listener>();
  private closed = false;
  constructor(name: string) {
    this.name = name;
    const bus = buses.get(name) ?? new Set<FakeBroadcastChannel>();
    bus.add(this);
    buses.set(name, bus);
  }
  postMessage(data: unknown): void {
    if (this.closed) throw new DOMException('The channel is closed', 'InvalidStateError');
    const copy = structuredClone(data);
    for (const other of buses.get(this.name) ?? []) {
      if (other !== this) queueMicrotask(() => other.deliver(copy));
    }
  }
  addEventListener(type: string, listener: Listener): void { if (type === 'message') this.listeners.add(listener); }
  removeEventListener(type: string, listener: Listener): void { if (type === 'message') this.listeners.delete(listener); }
  close(): void { this.closed = true; buses.get(this.name)?.delete(this); }
  private deliver(data: unknown): void {
    if (this.closed) return;
    const event = new MessageEvent('message', { data });
    this.onmessage?.(event);
    for (const listener of [...this.listeners]) listener(event);
  }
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

**File 2 additions (A2, `ProfileChatTab.bf1027.test.tsx`):**
- Add `stopSpeakingFor: vi.fn()` to its `voice` mock. Without it, M1 to M8 now crash: E11 reads the name when the role is `elsewhere`.
- In the lock `describe`, `beforeEach`: `vi.stubGlobal('BroadcastChannel', FakeBroadcastChannel); stopSync = startCallLiveSync();`.
- `afterEach`: `stopSync(); FakeBroadcastChannel.reset(); vi.unstubAllGlobals();`.
- A peer is `new FakeBroadcastChannel(CALL_LIVE_CHANNEL_NAME)` posting `{kind: CALL_LIVE_KIND, threadId, live}`.

| Case | Name | Fails without |
|---|---|---|
| M9 | a tab open before the call started learns it, says so and stays silent; when the call ends the notice goes | the chain: thread NOT live at mount; `otherTab.join`; peer posts live: W3 reads W1, W2 shown; push X not spoken; peer posts not-live: no W3 region |
| M10 | a tab that loses the call stops the call audio it had admitted | P-R10: this tab plays; push X is spoken (owner = 6th argument of `speakResponse`); `otherTab.join` and `takeOver`; `stopSpeakingFor` called once with (that owner, `'call-played-elsewhere'`) |
| M11 | a live group batch stops at the next reply when another tab takes the call | P-R11: M7's group harness without paused grants; send; take `hooks` from the `speakMeetingReplies` mock; `hooks.shouldContinue()` true; other tab takes over; false |
| M12 | a Start still pending when the view moves to another thread does not take the call later | P-R13: other tab holds T1 (this tab's copy is not live); PATCH held; press Start on T1; rerender on T2; release the PATCH (live); rerender on T1: this tab `elsewhere`, other `speaker` |
| M13 | a Start pressed in a view that has since unmounted does not take the call from a newer view | P-R12: PATCH held; press in mount 1; unmount; mark T1 live in the store; mount 2 joins (`elsewhere`); release the PATCH: mount 2 still `elsewhere` |
| M14 | a group Start takes the call from another tab | P-R16, G-R1: group thread with 2 or more crew, not live in this copy, other tab holds its lock; click `meeting-toggle`; this tab `speaker`, other `elsewhere` |
| M15 | a call ended in another tab greets again on the next Start here and stops the camera | P-R15: M5 harness; Start (greeting POST 1); peer posts not-live; `stopCameraStream` called once; Start again: greeting POST 2 |
| M16 | a call ended in another tab while this view showed another thread greets again on the next Start | P-R17, red on the base: seed T1 and T2, neither live, as in M12 (`:575-604`); mount on T1; Start (greeting POST 1); `rerender` on T2; the peer posts T1 not live; wait until the store's T1 is not live; `rerender` on T1; Start: greeting POST 2. Do not assert the camera: that would pin the existing navigation behaviour |
| M18 | a reply in a thread this tab did not hold that has a live call: the tab learns it and takes the call | Lock fake; another holder owns T's lock; the store lacks T; no thread prop or mapping. No notice. The chat answers `{thread_id: T, title: 'Ezri', response}`. Hold `GET /api/threads/T`; flush with `act`; assert `callSpeaker().role(T) === 'none'`. Release the GET with T live; settle. Assert: `speakResponse` called once, with `'interactive'`; the store's T is live; this tab ends `'speaker'`; the fake holder's lock is ended by a steal (the other tab is `'elsewhere'`) (P-R18, P-R20, P-R24). Red on `f52e4e8`; with the persisted transcript also red on `d3d9d8b`: 0 speech calls (R4-1) |
| M19 | a reply in an unheld thread whose call this tab heard of is live even when its read fails | Before the send, deliver the peer notice that T is live (T is not held). Same chat answer. Hold the GET; flush; assert the role is `'none'`. Under the old sequence (§3.19's note) it would be `'elsewhere'`. Release the GET with a 500; settle. Same as M18: spoken once, `'interactive'`, the store's T live, this tab `'speaker'`, the holder stolen (P-R19). Red on `f52e4e8`; with the persisted transcript also red on `d3d9d8b`: 0 speech calls (R4-1) |
| M20 | without Web Locks a reply in an unheld thread reads nothing and speaks as before | No lock fake; same responses as M18. Assert no fetch of `/api/threads/T`, the store's T has no `metadata`, and the class is `'narration'` (P-R21). Green on `f52e4e8`: a pin |
| M21 | a notice heard while an unheld thread is being read does not seat the tab before its reply is decided | No notice before the send. Hold the GET; flush; deliver the notice that T is live; flush; assert the role is still `'none'`. Release the GET with T live; settle. Same as M18 (no row names it since A5; it also fails P-R20, P-R23 and P-R24). Red on `f52e4e8`; with the persisted transcript also red on `d3d9d8b`: 0 speech calls (R4-1) |
| M22 | a reply in an unheld thread is spoken once though the server's transcript already holds it | M18's setup up to the hold. Assert the premise that `serverMessages` holds the reply. Answer 200; `expectCallTaken()`. Then wait until the store's `threadMessages` for T renders the reply, settle, and assert `speakResponse` was still called exactly once. Kills P-R23. Red on `d3d9d8b`: 0 calls |
| M23 | a copy of an unheld thread installed by another writer during its read does not seat the tab before its reply is decided | At the hold, `act(() => setChatThread({...mkThread(T, ['captain', AGENT_ID], true), title: 'Ezri'}))`, settle twice, assert the role is `'none'`. Answer 200; `expectCallTaken()`. Second killer of P-R23. Red on `d3d9d8b` at the role assertion (`'elsewhere'`) |
| M24 | a send whose agent's thread is changed during an unheld read keeps the change and does not take the call | At the hold, install a non-live `thread-other` and `setThreadForAgent(AGENT_ID, 'thread-other')`; settle. Answer 200. Assert the map is `thread-other`, `otherTab.role(T)` is `'speaker'` and this tab's role for T is `'none'`. Kills P-R25. Green on `d3d9d8b`: a pin for A5's new write point |

**File 2 additions (A4).** M18, M19 and M21 hold the GET, flush with `act` after the chat answer, and assert there is no seat before they release the GET.

**File 2 additions (A5).**
- **Fixture.** Add `let persistChatReply: boolean`, reset to `false` in `beforeEach`. When it is set, the chat POST handler pushes ``serverMsg(`persisted-${serverMessages.length}`, String(chatReply.response))`` at the moment the response is produced, in both the immediate branch and the held branch, as `agents.py:3946-3963` appends before it responds. `seedWithoutThread` sets it to `true`, so M18 to M24 all serve a transcript that already holds the reply. If a non-T thread's transcript GET trips validation, make the `/messages` handler echo the requested id with an empty list for non-T threads.
- **Expected on the candidate (`d3d9d8b`).**
  - M18, M19 and M21 turn red with 0 speech calls. That is R4-1 itself, through `expectCallTaken`'s first assertion.
  - M20 stays green: it is the compatibility pin.

**Comment changes (A3, `ProfileChatTab.bf1027.test.tsx`):**
- **M9 comment (`:497-499`) becomes:** "The chain of the started/ended notice as the view sees it: the tab is open before the call starts and has not joined the election; the notice alone makes it join, say so and stay silent, and leave again when the call ends. Not a mutation killer: the case injects the notices itself (Z-R1 is C3's, T-R1 is T1's; section 6)."
- **M15 comment (`:659-660`) becomes:** "Kills P-R15 (the camera left running). The guard's reset (P-R17) is decided at the second Start; M16 is its killer."

**File 3: `ui/src/store/__tests__/callLiveChannel.bf1027.test.ts`**

| Case | Name | Fails without |
|---|---|---|
| L1 | a notice posted in one tab reaches the others, never the tab that posted it | two `createCallLiveChannel(n => new FakeBroadcastChannel(n))`; A publishes; B's listener once with `{threadId, live}`; A's never |
| L2 | a message that is not a call notice is ignored | `it.each` of 7 posted by a raw fake: `null`, `'x'`, wrong kind, no kind, no threadId, threadId `''`, `live: 'yes'` (N-R1 to N-R3) |
| L3 | without BroadcastChannel nothing is sent and nothing breaks | `createCallLiveChannel(null)` publish and subscribe; plain Vitest: `typeof globalThis.BroadcastChannel` is `'undefined'` and `callLiveChannel().publish` reaches no listener |
| L4 | the test reset closes this document's channel | stub the fake globally; `callLiveChannel().subscribe(fn)`; `openCount` 1; reset; `openCount` 0 (N-R4) |

**File 4: `ui/src/store/__tests__/callLive.bf1027.test.ts`.** The lock fake is on `navigator.locks` except in S5. The thread is seeded with participants, a title and `metadata: {is_default: true}`.

| Case | Name | Fails without |
|---|---|---|
| S1 | a notice from another tab marks the held thread live and keeps the rest of it | the merge (Y-R3): participants, title and `is_default` kept; `meeting_active` true |
| S2 | a notice for a thread this tab does not hold changes nothing | Y-R2: `applyCallLiveNotice` for that thread does not throw (called directly: through the channel a throw is only an unhandled error after the case has passed); the `chatThreads` Map is the same object; no new key |
| S3 | a notice that matches this tab's copy changes nothing | Y-R4: same Map object |
| S4 | a call ended in another tab ends in this tab's copy | live false clears the flag |
| S5 | without Web Locks this tab does not listen | Y-R1: no `navigator.locks`; peer posts live; flag unchanged |
| T1 | starting or ending a call tells the other tabs the server's answer | T-R1: fetch mock answers the PATCH with `meeting_active: true`; a peer fake hears one notice `{kind, threadId, live: true}` |
| T2 | a failed start tells the other tabs nothing | PATCH 500: nothing heard |
| F1 | a read that left before a notice cannot erase it, and keeps the rest of what it read | mark; `recordCallLive(T, true)`; fence a thread with participants, title and `{is_default:true}`: `meeting_active` is true and the rest is kept. A thread with no record comes back as the same object (F-R2, F-R3) |
| F2 | a read that left after the notice keeps the server's value | record; mark (equal to the record's stamp); fence a not-live thread: same object (F-R1) |
| F3 | a notice for a thread this tab does not hold still fences a read in flight | `getThread(T)` held; T not in the store; peer posts live; resolve stale: the answer is live, and the store Map is unchanged (F-R4) |
| F4 | an older thread read cannot erase a newer call notice | T held and not live; `getThread` held; peer posts live (store live); resolve with T plus a new participant and no flag; `setChatThread((await read) ?? seeded)`: the store is live **and** has the new participant (chain, not a row) |
| F5 | a read that crossed this tab's own Start keeps the call live | GET held; `await setMeetingActive(T, true)` (answer live); resolve the stale GET: live (F-R5) |
| F6 | this tab's own Start answer is not overridden by a notice heard during it | PATCH held; peer posts live false; resolve the PATCH live: it returns live and the peer hears `live: true` (F-R6; green before the repair, a pin) |
| F7 | a failed or aborted read leaves the fence as it was | aborted `getThread` returns null; PATCH 500; `callLiveMark()` unchanged (boundary) |
| F8 | every thread read in threadApi fences a crossed answer | `it.each` over the 10 helpers: held fetch, `recordCallLive(T, true)`, resolve a valid body: the answer is live and its other fields are as sent. For `fetchNotificationContext`, copy the fixture from `threadApi.crewSession.test.ts` (H-R1 to H-R4 by row) |
| F9 | the census: every exported threadApi function answering a thread takes a mark | `threadApi.ts?raw`: the functions whose `Promise<…>` names `AD791aChatThreadView`, `ThreadPresence` or `NotificationContextOutcome` equal F8's 10 plus `setMeetingActive`. Each of the 10 slices (from its `export async function` to the next `\nexport `) contains `callLiveMark()` and `fenceCallLive(`, and `setMeetingActive`'s contains `recordCallLive(` (not a row) |
| F10 | the sidebar's hydration keeps a notice heard after the list answered | `createElement(ThreadSidebar, …)`, since the file is `.ts`. Seed the store with T not live. Hold the `/api/threads` and `/api/projects` responses. Resolve the list (T not live) and flush until `listThreads` has settled. Call `applyCallLiveNotice({ threadId: T, live: true })`. Resolve projects. Assert the store's T is live and its other fields are as listed (S-R1). Red on `f52e4e8` |

**File 5: `ui/src/audio/__tests__/voice.stopSpeakingFor.bf1027.test.ts`.** Use the owner harness of `voice.arbiter.test.ts:360-395` on the browser path.

| Case | Name | Fails without |
|---|---|---|
| V1 | stopping a surface stops its own utterance and drops its queue | V-R2: a1 (surface-a) playing, a2 queued; `speechSynthesis.cancel` called once; `dropped` for a2 with the reason |
| V2 | stopping a surface leaves another surface's utterance playing | V-R1: b1 (surface-b) playing; stop surface-a; `cancel` not called |
| V3 | stopping a surface leaves another surface's queued speech | V-R3: a1 playing, b1 queued; no `dropped` for b1; after a1's end, b1 is dispatched |
| V4 | a surface's stop still stops its utterance after the queue let go of it at the join timeout | fake timers; a1 (`surface-a`) speaking with no `onend`; advance `SPEECH_JOIN_TIMEOUT_MS + 1`; `speechQueueState().entries` is empty; stop `surface-b`: no `cancel`; stop `surface-a`: `cancel` once (V-R4) |
| V5 | a synthesis still in flight when its surface stops never plays; another surface's or no surface's does | server harness of `voice.serverTts.test.tsx`; `it.each` 3: utterance owner a / stop a → 0 plays; owner a / stop b → 1; no owner / stop a → 1. TTS POST held, advance 45 s + 1, stop, resolve (boundary) |
| V6 | after the Captain's stop, a surface's stop cancels nothing more | a1 playing; `stopSpeaking()`; clear; `stopSpeakingFor('surface-a')`: `cancel` 0 (V-R5; red on the base too) |

**Counts (A3).** F1 to F9 in File 4 (+9 named, +18 runtime), V4 to V6 in File 5 (+3, +5), and M16 in File 2 (+1, +1). That gives 53 named and 74 runtime.

**Counts (A4).** F10 in File 4 (+1 named, +1 runtime) and M18 to M21 in File 2 (+4, +4). That gives 58 named cases and 79 runtime tests in five files. The Builder must run all of File 2 and report any existing M-case that now sees the new GET (unheld thread with the lock fake present).

**Counts (A5).** M22 to M24 in File 2 (+3 named, +3 runtime). That gives 61 named cases and 82 runtime tests in five files.

**Existing tests and pins: unchanged, with the reasons.**
- Every existing ProfileChatTab test runs without `navigator.locks`, so the role is `unsupported`: E3, E6 and E7 return as today, and E8 renders nothing.
- `voicewave.test.tsx:40` and `:45` still match: `if (meetingActive)` and then `if (!callAudioEnabled)` are kept.
- `voicewave.test.tsx:72-74` (the deps regex, open after `ttsKey`): E7 adds `callPlaysElsewhere` after `ttsKey`, so `agentId` to `ttsKey` stay together and in order (amendment A1).
- `voicewave :81` and `threadTranscript :541` (emoji): there are no emoji in W1 to W3.
- `audioControl.test.tsx:1063`: no `callMicEnabled` token. The new flag is `callPlaysElsewhere`.
- `audioControl :426/:439/:453`: there is still exactly one `output-audio-toggle`.
- `ad1062.test.tsx:185`, `:191` and `:210-211`: `greetedThreadsRef`, its delete, and `&& isOutputAudioEnabledNow(requestAgentId, tid)` followed by `speakResponse(` are untouched.
- `threadTranscript.test.tsx:596-605`: `<CallMenu`, `chat-call-bar`, `setMeetingActive(tid, true)` and `if (video) void startCameraStream()` all remain.
- `audioControl.test.tsx:1064`: E11 sits above `toggleOutputAudio`.
- `ad1062 :191`, which pins `greetedThreadsRef.current.delete(activeThreadId)`, still matches `handleEndCall`; E14's own delete of `ended` was retired by A3 (§3.18: the Start decides).
- `threadTranscript :603/:605` unchanged.
- `GroupChatHeader.meeting.test.tsx:186-188` (no call-audio tokens): G1 adds none.
- Relabel M8 as a compatibility pin that passes on the base by design; its job is P-R8. Of U7's rows, `claiming` is C-R4's killer.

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

**Added by A2:**
- `setMeetingActive` callers: `ProfileChatTab` Start/End and `GroupChatHeader` toggle.
- `stopSpeakingFor` caller: only E11.
- `voice` mock factories without the new name: about 60. Every one is safe, because the name is read only in the `'elsewhere'` branch, which only `navigator.locks` reaches. Only the two bf1027 test files and `callSpeaker.ts` touch `locks` (grep below).

**Writers of server thread views to the store (A3; completed by A4, review round 3: the census closes the N1 class).** Command: Grep `setChatThread\(|hydrateChatThreads\(|chatThreads:` across non-test `ui/src`.

- **Fenced helper, written in a synchronous or microtask-only continuation:**
  - `ChatsPanel:383` (the fallback is blind spot 11)
  - `destinations:279`, `conversationShell:61`
  - `BridgeNotifications:200`
  - `NewChatModal:74`
  - `ThreadSidebar:686/723/742/919`
  - `GroupChatHeader:92/97/103/131`
  - `ProfileChatTab:1306/1318/1332/1790`
- **Store copies taken when written:**
  - `callLiveSync:20`
  - `ThreadSidebar:720/739/751/917` (the render closure is refreshed before the next task), `ThreadSidebar:774/886/895`
  - `ProfileChatTab:1165`, and `ProfileChatTab:2063`'s held branch
- **Deferred across a further request:** `ThreadSidebar:584` only, now fenced again (R3-1).
- **Built without a read:** `ProfileChatTab:2065` only, now fenced with mark 0 and read (R3-2).

**Considered, deferred to the follow-up.** `hydrateChatThreads` replaces the whole map, so it drops a thread installed after the list left. This predates BF-1027 (AD-791a) and loses whole threads, not just the call flag. R3-2's branch recovers it for sends.

## 6. Mutation table (M3)

**Rules (BF-1064 §6):**
- Count each `old` with `grep -c -F`; each must print 1 in its file.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when the failing test's name is the row's case.
- Record the base tree and each file's sha256. This is the campaign of record: a Builder whose files match does not repeat it.

**Part:** B1027A = `npx vitest run src/audio/__tests__/callSpeaker.bf1027.test.ts src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx` and the three new test files (A2).
**Part:** B1027B = `npx playwright test -c playwright.bf1027.config.ts --workers=1 --reporter=list` (the whole spec: the capped runner refuses the quote characters of `-g "C3"`, so the campaign runs C1 to C4 and reads the failing titles; the named case is C3).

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
| P-R4 | chat | `if (!callSpeaker().takeOver(tid)) callTakeOverRef.current = tid;` | (empty) | M5 |
| P-R5 | chat | `if (callPlaysElsewhere) {` | `if (false) {` | M4 |
| P-R6 | chat | `pending={callSpeakerRole === 'claiming'}` | (empty) | M3 |
| P-R7 | chat | `if (active === null \|\| active === document.body) outputAudioToggleRef.current?.focus();` | (empty) | M3 |
| P-R8 | chat | `{meetingActive && callSpeakerRole !== 'unsupported' && (` | `{meetingActive && (` | M8 |
| P-R9 | hook | `const takeOver = takeOverOnJoin.current === threadId;` | `const takeOver = false;` | M5 |
| N-R1 | callLiveChannel | `if (message.kind !== CALL_LIVE_KIND) return null;` | (empty) | L2 |
| N-R2 | callLiveChannel | `if (typeof message.threadId !== 'string' \|\| message.threadId === '') return null;` | (empty) | L2 |
| N-R3 | callLiveChannel | `if (typeof message.live !== 'boolean') return null;` | (empty) | L2 |
| N-R4 | callLiveChannel | `port?.close();` | (empty) | L4 |
| Y-R1 | callLiveSync | `if (callSpeaker().role(null) === 'unsupported') return () => undefined;` | (empty) | S5 |
| Y-R2 | callLiveSync | `if (current === undefined) return;` | (empty) | S2 |
| Y-R3 | callLiveSync | `state.setChatThread({ ...current, metadata: { ...metadata, meeting_active: notice.live } });` | `state.setChatThread({ ...current, metadata: { meeting_active: notice.live } });` | S1 |
| Y-R4 | callLiveSync | `if (Boolean(metadata.meeting_active) === notice.live) return;` | (empty) | S3 |
| T-R1 | threadApi | `    callLiveChannel().publish({ threadId, live });` | (empty) | T1 |
| Z-R1 | main | `startCallLiveSync();` | (empty) | C3 (B1027B) |
| V-R1 | voice | `if (_activeOwner === owner) _stopActiveUtterance();` | `_stopActiveUtterance();` | V2 |
| V-R2 | voice | same `old` | (empty) | V1 |
| V-R3 | voice | `flushSpeechQueue(reason, owner);` | `flushSpeechQueue(reason);` | V3 |
| P-R10 | chat | `stopSpeakingFor(speechOwner, 'call-played-elsewhere');` | (empty) | M10 |
| P-R11 | chat | `shouldContinue: () => ownsSpeech() && mayPlayCallAudio(callSpeaker().role(groupThreadId)),` | `shouldContinue: ownsSpeech,` | M11 |
| P-R12 | chat | `if (!callMountedRef.current) return;` | (empty) | M13 |
| P-R13 | chat | `if (viewThread !== tid) return;` | (empty) | M12 |
| P-R15 | chat | `void stopCameraStream(); // BF-1027 R1: as this view's own End stops it` | (empty) | M15 |
| P-R16 | chat | ` onCallStarted={claimStartedCall}` | (empty) | M14 |
| G-R1 | header | `if (updated && !meetingActive && updated.metadata?.meeting_active) onCallStarted?.(threadId);` | (empty) | M14 |
| V-R4 | voice | `_activeOwner = entry.owner ?? null;` | (empty) | V4 |
| V-R5 | voice | `_activeOwner = null; // BF-1027 R2: a stopped device has no owner` | (empty) | V6 |
| P-R17 | chat | `if (!isCallLiveNow(tid)) greetedThreadsRef.current.delete(tid);` | (empty) | M16 |
| F-R1 | fence | `if (record === undefined \|\| record.at <= mark) return thread;` | `if (record === undefined) return thread;` | F2 |
| F-R2 | fence | `return { ...thread, metadata: { ...metadata, meeting_active: record.live } };` | `return { ...thread, metadata: { meeting_active: record.live } };` | F1 |
| F-R3 | fence | same `old` | `return thread;` | F1 |
| F-R4 | sync | `recordCallLive(notice.threadId, notice.live);` | (empty) | F3 |
| F-R5 | threadApi | `    recordCallLive(threadId, live);` | (empty) | F5 |
| F-R6 | threadApi | `const updated = await requestThreadPatch(threadId, { meeting_active: active });` | `const updated = await patchThread(threadId, { meeting_active: active });` | F6 |
| H-R1 | threadApi | `data.threads.map((thread) => fenceCallLive(thread, mark))` | `data.threads` | F8 [listThreads] |
| H-R2 | threadApi | `thread: fenceCallLive(data as unknown as AD791aChatThreadView, mark) }` | `thread: data as unknown as AD791aChatThreadView }` | F8 [readThreadPresence] |
| H-R3 | threadApi | `context: { ...context, thread: fenceCallLive(context.thread, mark) } }` | `context }` | F8 [fetchNotificationContext] |
| H-R4 | threadApi | `return updated === null ? null : fenceCallLive(updated, mark);` | `return updated;` | F8 [patchThread] |
| S-R1 | sidebar | `hydrateChatThreads(threads.map((thread) => fenceCallLive(thread, callMark)))` | `hydrateChatThreads(threads)` | F10 |
| P-R18 | chat | `const view = resolved ?? fallback;` | `const view = fallback;` | M18 (no record, so the fallback is not live) |
| P-R19 | chat | `fenceCallLive(unheldView, 0)` | `unheldView` | M19 (the GET fails; only the fence supplies live) |
| P-R20 | chat | `if (view && Boolean(view.metadata?.meeting_active)) claimStartedCall(unheld);` | (empty) | M18 (the join waits, so this tab ends `'elsewhere'`) |
| P-R21 | chat | `const callElectionSupported = callSpeaker().role(null) !== 'unsupported';` | `const callElectionSupported = true;` | M20 |
| P-R22 | chat | `const _defer = _threadView === undefined && callElectionSupported;` | `const _defer = false;` | M19 (A5: an early copy no longer seats a view that is not pointed at T; the unfenced copy is not live) |
| P-R23 | chat | `        else useStore.getState().setThreadForAgent(requestAgentId, data.thread_id);` | `        useStore.getState().setThreadForAgent(requestAgentId, data.thread_id);` | M22 (the transcript seeds the claim during the read; M23, M18, M19 and M21 also fail) |
| P-R24 | chat | `          useStore.getState().setThreadForAgent(requestAgentId, unheld);` | (empty) | M18 (`claimStartedCall` refuses because the view does not show T, so the other tab keeps the call) |
| P-R25 | chat | `if (useStore.getState().threadIdByAgent.get(requestAgentId) === mappedAtAnswer) {` | `{` | M24 |

That is 61 rows (60 in B1027A, 1 in B1027B).
- P-R2's `old` ends in `;` and E13's line ends in `),`, so both stay unique.
- P-R15 must be counted with its comment: bare `void stopCameraStream();` prints 2.
- P-R14 was retired by A3 (review round 2): E14's `greetedThreadsRef.current.delete(ended)` line is deleted (§3.18), so its row is deleted.
- Not rows: the `meeting_active` condition in E4 (a 200 that refuses live is not a supported answer), and L1/L3/S4/T2/M9 (boundary and chain cases).
- **Not rows (A3):**
  - The mark lines.
  - The test reset's `_activeOwner = null;`.
  - The five identical success returns: their anchors are not unique. They are covered by F8's rows and F9. The campaign adds one recorded negative control for `getThread`, N1's path: remove its fence, F8 [getThread] fails, then restore and compare the hash.
  - `searchThreads`: its answer never reaches the store.
  - F4, F7, F9 and V5.
- The new campaign replaces the old one of record, which was run on another tree.
- **Rerun rule (A4; one campaign per candidate):** rerun all 61 rows at the new head as the single campaign of record. It takes 20 minutes, and one table is easier to check than a mixed one. Keep the `getThread` negative control. Recount uniqueness for all 61 rows.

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

**Harness additions (A2):**
- A module-level `threadLive` (reset to `true` in `beforeEach`) drives the thread fixture's `metadata.meeting_active`.
- New fixtures in the isolation map:
  - `PATCH /api/threads/<id>`: parses `meeting_active`, sets `threadLive`, records `{page, live}` in `patches`, answers the thread.
  - `POST /api/agent/<ezri>/chat`: records `{page, body}` in `chats`, answers `{response: GREETING}`.
- A per-test `allowedWrites` set (empty in `beforeEach`) widens the `afterEach` write check (`:274-277`). C3 alone adds the two keys above.
- R5, R6, R7 and GREETING are one sentence each.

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
- **C3 (a tab open before the call starts learns it).**
  1. `threadLive = false`. Open A, then B. Hard: no `Call audio status` region on either page, and A's lock query shows held 0, pending 0.
  2. In A, click `call-start` and then `call-audio`. Hard: one PATCH, from A, live true. Within 5 s, B shows W1 and W2 and A's status is present and empty. Lock query: held 1, pending 1.
  3. After `chats.length === 1` (hard: from A, `system_trigger: true`), append GREETING and frame both sockets, then settle 1500 ms. Hard: exactly one TTS POST for GREETING, from A; none from B.
  4. In B, click `call-end`. Hard: one PATCH, from B, live false. Within 5 s, neither page has a status region, and A shows `call-start`. Lock query: held 0, pending 0.
  - Report-only: the milliseconds from A's click to B showing W1.
- **C4 (losing the call silences what was admitted).** Set `test.setTimeout(150_000)`.
  1. Open A, then B (B shows W1).
  2. Push R5. Hard: one POST for R5, from A, at time t0. A's queue then waits out R5's 45 s join timer.
  3. Push R6; wait until it shows on both pages, then 1500 ms. Hard: no POST for R6.
  4. In B, press W2. Hard: within 5 s A shows W1 and W2, and B's status is empty.
  5. Wait until t0 + 50 s. Hard: no POST for R6 from either page.
  6. Push R7. Hard: one POST for R7, from B.
  - Each page dispatches once, so C2's rule holds.
- C2 stays unchanged: extending it would put a second utterance on a page and break that page's queue timing.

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

**Negative controls (A2).** Spec-only runs: each edit reverted and the file's hash compared.
- Removing `startCallLiveSync();` fails C3 at step 2.
- Removing E11's call fails C4 at step 5; record when A's R6 POST arrives (about 45 s).

**A3 (review round 2): no new case.** C1 to C4 run once on the candidate (`voice.ts` changed).

**A4 (review round 3): no new case.** The repair adds no browser API, and the lock and channel are already proven in Chromium. With the GET held and the effects flushed by `act`, jsdom runs the same `useCallSpeaker` and `callSpeaker` code in the browser's order, deterministically; what only a browser would add is the real LockManager, which C1 to C4 already exercise. A two-page case would need server state in which the agent has no thread before the first page's Start, set up through the isolation fixture: a high cost for no new evidence. C1 to C4 are rerun once as a regression check (`ProfileChatTab` changed). A denied `GET /api/threads/<id>` read is a hard stop.

## 8. Milestones (each Builder delegation is bounded at about 150 tool calls)

Run commands from `ui/`. Before a browser run, check the port is free: `netstat -ano | findstr :5229` (and `:5173` for the default config) shows no `LISTENING`.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `src/audio/callSpeaker.ts`, `src/audio/useCallSpeaker.ts`, `src/test/setup.ts`, `src/components/profile/ProfileChatTab.tsx`, `src/audio/__tests__/fakeLockManager.ts`, the two new test files | 1. `npx tsc -b` 2. `npx vitest run src/audio/__tests__/callSpeaker.bf1027.test.ts src/components/profile/__tests__ src/audio/__tests__/meetingVoice.test.ts src/audio/__tests__/conversationController.test.ts src/audio/__tests__/voice.balancedEnd.test.tsx` | cases (19 named, 23 runtime), the baseline count before and after, any fake departure |
| M2 | `e2e/bf1027-one-call-speaker.spec.ts`, `playwright.bf1027.config.ts`, `vite.bf1027.config.ts` | `npx playwright test -c playwright.bf1027.config.ts`; `npx playwright test -c playwright.config.ts audio-output-control.spec.ts meeting-avatars.spec.ts` | Chromium version, each count, the C2 focus, the report-only values |

**Repair milestones (A2; each under about 150 tool calls; tests first):**

| R | Files | Commands | Records |
|---|---|---|---|
| R1 (red) | spec (C3, C4, harness); `ProfileChatTab.bf1027.test.tsx` (M10 to M14, plus the mock name) | bf1027 Vitest file; `playwright -c playwright.bf1027.config.ts` | M10 to M14 red; C1/C2 green; C3 red at step 2; C4 red at step 5 (A's R6 time). A red commit is allowed: the gate runs only on the final candidate |
| R2 (F1) | callLiveChannel, callLiveSync, setup, threadApi, main, fakeBroadcastChannel, files 3 and 4, M9, M15, E14 | `tsc -b`; those tests; C3 | tests first (a missing module counts as red); C3 green |
| R3 (F2) | voice.ts, file 5, E10, E11, E13 | `tsc -b`; `vitest src/audio` plus the bf1027 file; C4 | C4 green plus its negative control |
| R4 (F3/F4) | E12, E4, E15, GroupChatHeader, lock fake | `tsc -b`; repair Vitest set on `origin/main` first, then on the candidate: `npx vitest run src/audio src/store src/components/profile src/components/sidebar src/components/chats src/navigation src/__tests__/ProfileChatTab src/__tests__/AgentProfilePanel src/__tests__/CompactApp src/__tests__/MobileShell src/__tests__/voiceE2E src/__tests__/wakeWord`; C1 to C4; the two neighbour specs in the lab | candidate = baseline + 5 files and + 50 tests |
| R5 (documents) | Build notes (A2 plus R1 to R4 plus corrections), PROGRESS, DECISIONS, ledger pair | the 40-row campaign; uniqueness recount | the campaign of record |

**Repair milestones (A3, review round 2; each Builder delegation about 150 tool calls or fewer; tests first):**

| R | Files | Commands | Records |
|---|---|---|---|
| R6 (red) | `store/callLiveFence.ts` (new, unwired), `test/setup.ts`, File 4 (F1–F9), File 5 (V4–V6), File 2 (M16; M9 and M15 comments) | `tsc -b`; the three files | Green: F1, F2, F7, and F6 (a pin). Red for the reason named: F3, F4, F5, F8 (each helper), F9, V4, V5 row 1, V6, M16 |
| R7 (N1) | `callLiveSync.ts`, `threadApi.ts` | `tsc -b`; `vitest src/store src/components/sidebar src/components/chats src/components/bridge src/navigation src/__tests__/WorkStateReconciliation.issue1375.test.tsx` plus the bf1027 files | F1–F9 green; report any existing identity assertion broken (don't edit it) |
| R8 (N2, N3) | `voice.ts`, `ProfileChatTab.tsx` (E14, E16) | `tsc -b`; `vitest src/audio src/components/profile/__tests__ src/__tests__/ProfileChatTab src/__tests__/CompactApp` (it must include the seven `?raw` scanners from the A1 note) | V4–V6, M15, M16 green |
| R9 (whole) | none | R4's repair Vitest set plus `src/components/bridge`; full `npx vitest run` count; Chromium C1–C4 once. The orchestrator runs both neighbour specs in the lab | counts, Chromium version |
| R10 (documents and campaign) | Build notes (A3, R6–R9, the N5 correction), PROGRESS, DECISIONS, ledger pair | the 38-row rerun, the `getThread` negative control, the 52-row uniqueness count, hashes of the 14 skipped rows' files | the campaign of record. Split R10a (campaign) and R10b (documents) if over budget |

**Repair milestones (A4, review round 3; these R9 and R10 are not the A3 table's):**

| Milestone | Files it may change | Runs | Exit |
|---|---|---|---|
| R9 (one delegation, tests first) | File 4 (F10), File 2 (M18–M21); then `ThreadSidebar.tsx`, `ProfileChatTab.tsx` | Red step: `tsc -b`, the two files (F10, M18, M19, M21 red for the named reason; M20 green). Green step: `tsc -b`; the five bf1027 files (79 pass); `vitest src/components/profile/__tests__ src/__tests__/ProfileChatTab src/__tests__/ThreadSidebar src/components/sidebar src/store src/audio` (the seven `?raw` scanners included); Chromium C1–C4 | all green; report any File 2 case that saw the new GET |
| R10 | `prompts/bf-1027-one-call-speaker.md` (Build notes only, after A4 lands), `PROGRESS.md`, ledger pair | the 61-row campaign; the whole UI suite (`npx vitest run --maxWorkers=2`); `gen_ad_ledger.py --check` | 61 of 61 killed by their named case; the DECISIONS check unchanged |

**Repair milestones (A5, the round-three brake's second call; these R10 and R11 are the A5 table's, not the A3 table's or the A4 table's):**

| Milestone | Files it may change | Runs | Exit |
|---|---|---|---|
| R10 (the Builder; one delegation, about 100 tool calls, tests first) | File 2 (the `persistChatReply` fixture, M22 to M24); then `ProfileChatTab.tsx` (§3.19, Steps 3 and 4) | First the fixture and M22 to M24: run File 2 on the candidate and record each red or green state against the File 2 table in §4. Then the code: before editing, grep the `?raw` scanners for `setThreadForAgent(requestAgentId` and `associationStillCurrent`. Then File 2 green; the whole UI suite (`npx vitest run --maxWorkers=2`); `tsc -b` | each case's red or green state recorded; File 2, the whole UI suite and `tsc -b` green |
| R11 (the orchestrator) | `prompts/bf-1027-one-call-speaker.md` (Build notes only, after A5 lands), `PROGRESS.md`, ledger pair | the 61-row campaign as the single campaign of record, with uniqueness recounted for all rows; `gen_ad_ledger.py --check` | 61 of 61 killed by their named case; the DECISIONS check unchanged |

Then the broad gate once, on the final head.

**M3 (documents):**
- Files: this prompt's build notes, `PROGRESS.md`, `DECISIONS.md`, the ledger pair.
- Commands: §6.
- The commit body records the campaign of record.

If a browser spec cannot boot in this work tree (BF-1010's note: `ui/node_modules` as a junction refuses `/@fs/` reads), run it in the Playwright lab and say so.

**Leftovers (AD-1359).** Remove only what this change made unused; nothing is expected. List each judgement you made where this prompt is silent.

## 9. What does not change

- Everything under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`.
- The ledger, the queue, `voice.ts` except `stopSpeakingFor`, its `_activeOwner` and the extraction of `_stopActiveUtterance`, the conversation controller and VAD, `meetingVoice.ts`, `useMeetingVoice.ts`, `components/ui/*`, `e2e/_helpers.ts`, `useStore.ts` and `CallMenu.tsx` unchanged.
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
4. **F3 (main lane, filed after the merge, after a duplicate search).** A thread event carrying `meeting_active` to every `/ws/events` connection. It would make the notice redundant within one browser, and would reach the desktop app plus a browser tab, and two addresses.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1027 (#1961), UI only. A Web Lock per call thread (`probos-call-speaker:<id>`) elects one open HXI to play a live call. Joining or reconnecting never steals. Start call, a send into the live call, or "Play here instead" steals. Close or crash hands the call over. A tab that does not play the call claims each message but does not speak it, reveals group replies as text, keeps no open mic for the call, and shows "This call is playing in another tab." with "Play here instead". Without `navigator.locks` everything behaves as before. Contract: `prompts/bf-1027-one-call-speaker.md`.
>
> **Properties.**
> 1. Production lines change only in `callSpeaker.ts`, `useCallSpeaker.ts`, `store/callLiveChannel.ts` (new, importless), `store/callLiveSync.ts` (new), `store/callLiveFence.ts` (new, importless), `ProfileChatTab.tsx` (E1 to E16 and §3.19), `GroupChatHeader.tsx` (G1), `ThreadSidebar.tsx` (§3.19), `threadApi.ts` (T1), `voice.ts` (V1), `main.tsx` (Z1) and `test/setup.ts`. No file under `src/` (Python), `tests/` or `desktop/` changes.
> 2. With no `navigator.locks`, every speech, mic and render decision equals the base's, and no `Call audio status` region renders, except that a thread read that crossed this tab's own Start or End keeps that answer's flag, and that a Start pressed while the view's copy is not live greets (E16, §3.18).
> 3. No path steals except E4, E5 and E8's control, and the group Start (G1, through `claimStartedCall`). A join or rejoin uses `ifAvailable`, then a queued request.
> 4. In a non-playing tab every 1:1 path still claims before the check, so a later takeover speaks only messages that arrive after it.
> 5. A request's late callback or rejection after leave or a newer request changes nothing (the ticket).
> 6. W2 is never natively disabled; it is `pending` only while `claiming`. When it leaves while focused, focus lands on the output-audio toggle. One status region is added, named `Call audio status`.
> 7. The pins listed in §4 still match.
> 8. The spec holds requests only through the isolation fixture map, uses two pages in one context, and exempts only the attachment media GETs.
> 9. Each mutation `old` occurs exactly once.
> 10. A tab open before Start learns start and end: the post comes from the server's answer, before the caller's store update. The listener runs only with Web Locks. The merge touches only `meeting_active` on a held thread. A malformed message, an unknown thread, or a value that already matches changes nothing. Vitest has no `BroadcastChannel`. A thread read that left before this tab learned a start or end cannot put the older flag back: each thread read in `threadApi.ts` takes a mark before it leaves and, on return, has only `metadata.meeting_active` replaced by what the tab learned after the mark (`store/callLiveFence.ts`: notices heard, held thread or not, and this tab's own Start/End answers, which are not fenced themselves). The census (F9): the functions whose `Promise<…>` names `AD791aChatThreadView`, `ThreadPresence` or `NotificationContextOutcome` equal F8's 10 plus `setMeetingActive`; each of the 10 takes the mark and fences (its slice contains `callLiveMark()` and `fenceCallLive(`), and `setMeetingActive`'s contains `recordCallLive(`.
> 11. Losing the call (role `elsewhere`) stops this surface's queued entries, and its playing utterance only if this surface owns the device, including after the queue's join timeout. A group batch stops at its next reply. Other surfaces are untouched, and `stopSpeaking` behaves as before.
> 12. A pending Start (1:1 or group) does nothing after the view moved or the mount ended.
> 13. A Start pressed while the view's copy is not live greets; a remote end shown in this view stops the camera.
> 14. `stopSpeakingFor` is read only in the `'elsewhere'` branch.
> 15. Every thread-answering `threadApi` export takes `callLiveMark()` before its request and fences its answer; `setMeetingActive` records, unfenced.
> 16. Between the post-read map write and `claimSpeech` nothing awaits; no effect keyed on the resolved thread can act on T during the read while the map lacks the agent.
> 17. The fixture's append order matches `agents.py:3946-3963`.
> 18. The held path and the no-Web-Locks path are unchanged.
> 19. The mapping guard handles navigation during the read.
> 20. P-R22's new killer, the counts, and that R4-2's references are gone.
> 21. Blind spot 14's new text is accurate.
>
> Properties 16 to 21 are the checks of round 5 (A5), a delta review of `d3d9d8b..<new head>`. The shared-contract check passes: no public signature, store shape, event or persisted format changes.
>
> **Ask the reviewer to.**
> - audit the record's lifetime;
> - find any writer of a server thread to the store that bypasses `threadApi` (the §5 list);
> - confirm the order record → publish;
> - confirm `_activeOwner`'s three assignment sites match `_activeUtteranceId`'s;
> - check the Start rule against the `ad1062` pins and `CallMenu.tsx:86`.
>
> **Tags.** Severity (Critical/High/Medium/Low), reach (ordinary or injected-only), regression (yes/no), and size where it applies. The Builder's listed judgements are attached for your Assumptions check.
>
> **Consumers.** Every ProfileChatTab mount; the conversation controller (disarm only); `audio-output-control.spec.ts`, `meeting-avatars.spec.ts`; the ProfileChatTab Vitest suite; `GroupChatHeader` tests; every `setMeetingActive` caller; voice.ts's consumers (`wakeWord`, the conversation controller); C3/C4.
>
> **Live probes.** None.

**Round 4 scope (A4; a delta review, pasted after the brief above):**

> **A delta review:** `git diff f52e4e8edab18de38fd72e1fb25f1caf60714c71 <new head>`. No shared contract changes:
> - no public store or `threadApi` signature, persisted shape or event;
> - no `?raw` scanner pins the changed lines: the Architect checked the seven `ProfileChatTab` scanners, and there is no `ThreadSidebar` scanner;
> - the personality and threadTitle tests only re-implement the old block, so they are unaffected;
> - nothing calls `vi.mock` on `callLiveFence`.
>
> The brief asks:
> 1. **R3-1:** the mark is taken before `Promise.all` and the fence is applied at hydration. Re-run the census of callers that await between a helper's return and the store write.
> 2. **R3-2:**
>    - the Web Locks gate;
>    - mark-0 semantics, and that only views built without a read get them;
>    - the read is bounded, and the claim comes before the store write;
>    - the view check;
>    - speech class and output decision; system and refusal replies;
>    - no extra GET for held threads.
> 3. **Property 2:** it holds with exactly the two documented exceptions.
> 4. **Ordering:** the overlap before the steal converges.
> 5. **Documents:** rule 6, §3.16, the `Departures (A3)` paragraph of the Build notes and §5 are factual, and DECISIONS still equals §12.3.
> 6. **Counts and campaign:** 61 cases, 82 tests, 61 rows, 27 files; the anchors are unique; the 58 existing rows are still killed by their named cases.
> 7. **Wording table:** no new UI strings (check).
> 8. For every finding, its severity, reach, regression flag and size tag.
> 9. **The order of R3-2:** the claim is recorded before the store write, and no seat exists for the thread at the speech decision unless another writer installed it during the read.

## 12. Tracking (M3, in this order)

**Verify-first on the base.**
- `grep -c -F "### BF-1010 slice 2 -- " DECISIONS.md` prints 1, and `PROGRESS.md:3` starts `**BF-1010 slice 2 (2026-12-15)`.
- If they are absent (BF-1010 slice 2 not merged), do not wait. Put the new entries at the top as below and report it; the orchestrator's merge before the gate puts them in order (newest merge first, ours above).

1. **This prompt:** append `## Build notes` with the campaign of record, M2's results and any departure, with evidence.
2. **`PROGRESS.md`:** a new top entry above BF-1010 slice 2, using the host's local date on the build day: `**BF-1027 (<date>), #1961 -- one open HXI plays a live call; the others say so and can take it, and only the playing tab keeps the call's open mic.**` Bullets:
   - Cause (§1);
   - Change (§2; rebuild `ui/dist`, no restart). A2 text: after "speaks nothing", add: "; a tab that loses the call stops the call audio it had queued or was playing, and its group batch stops at the next reply". Append: "A tab open before the call started learns of it, and of its end, from a same-browser notice (`probos-call-live` BroadcastChannel, posted by `setMeetingActive` from the server's answer; the lock still elects). Start, 1:1 or group, takes the call only for the view that pressed it. A call ended in another tab greets again on the next Start, and the camera stops."; A3 text: append: "A thread read that crossed a call's start or end keeps the newer flag; a tab that loses the call stops its utterance even after the speech queue let it go; a Start greets whenever the view showed the call not live."; A4 text: append: "A thread list that lands while a call starts or ends keeps the newer flag, and a reply that lands in a thread the tab did not hold reads it before it speaks, so it joins the election.";
   - Tests (A5 text, replacing A4's): "61 named cases (82 runtime tests) in five files, with a lock fake and a BroadcastChannel fake; Chromium C1 to C4; mutation 61 of 61 rows killed by their named case.";
   - The Captain sees (A2 text): "With both tabs open first, he starts the call in one and hears the voice once; the other says 'This call is playing in another tab.' 'Play here instead' silences the first tab at once and moves the mic. Ending the call in either tab ends it in both.";
   - Recorded, not done (F1, F2);
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V — Civilization (Phases 31-36)`, above BF-1010 slice 2. ASCII:

   ### BF-1027 -- one open HXI plays a live call, chosen by a Web Lock per thread; a tab takes the call only on the Captain's action in it (<date>, #1961)
   - **The rule.** While a call is live, the tabs and windows of one browser profile at one address elect one player per call thread with a Web Lock. The first to join plays it. A tab that joins or reconnects later waits, says "This call is playing in another tab." and offers "Play here instead". Starting the call, sending into it, or that control takes the call (Start only while the view that pressed it still shows the call). Closing or crashing the playing tab hands it to a waiting one. A tab that does not play the call claims each message in its speech ledger, so a takeover never replays history, and it keeps no open mic for the call; a tab that loses the call stops the call audio it had queued or was playing, even after the speech queue let go of it at its join timeout. Without Web Locks every tab plays as before. Starting and ending a call is told to the other tabs by a BroadcastChannel notice carrying only the thread and the server's flag, so a tab open before the call started joins the election and a call ended anywhere ends everywhere (the camera stops in the view that shows it, and a Start pressed while the view shows the call not live greets again). A thread read that left before a tab learned a start or end cannot put the older flag back: only that flag is replaced, by what the tab learned after the read left.
   - **Why.** The once-only guard and the speech queue are per document by design. A lock the browser releases on close or crash needs no lease or heartbeat, and stealing only on the Captain's action keeps a stale tab from taking a call back on its own. The flag has no server version, so freshness is decided by when a read left, not by a time window.
   - **Not covered.** The desktop app plus a browser tab, and two addresses for one vessel (F1, a server-side player); speech outside calls (F2); a server event carrying `meeting_active` (F3); a start and an end that cross from two tabs can leave a tab's flag wrong until it reloads the thread; a thread read that fails can fall back to the chat list's older copy until the next read. A reply to this tab's own send that lands after the tab has left that call's view can still be spoken here (role `none`).
   - **Rejected.** A BroadcastChannel election (rebuilds the lock's release with a lease and a heartbeat, for contexts the Captain does not use); the most recently focused tab (audio would follow focus without intent); handing the call over on mute; the channel carries only the notice; `locks.query()` at speaking time; a document-wide stop for a lost call; a time window on store writes, or discarding a crossed read whole.
4. **`docs/development/roadmap.md`:** no row (BF-1064 §11 item 4).
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` without `--online`.
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules

- **Subject:** no `AD-` or `BF-`, and none of close, fix or resolve. Example: `HXI: one open tab plays a call's audio and keeps its mic`.
- **Body:**
  - UI only; rebuild `ui/dist`, no vessel restart.
  - C1/C2 results with the Chromium version.
  - Decided by the Architect: a Web Lock, not a channel; steal only on Start call, send or "Play here instead"; the mic guard here, with #1959 and #1955 inheriting it (§10.3); the notice channel (not an election); an owner-scoped stop; Start scoped to its view; group Start through the same path; a remote end handled like a local End; a read fence for the call flag; the device owner kept with the device; the greeting decided at Start; an unheld thread read before its reply speaks.
  - Review rounds and `Size findings: <n>`.
  - The broad gate's label `bf-1027`, kind `full`, and its worker count.
  - F1 and F2 to be filed.
  - The live check below.
  - The body ends `Closes #1961.` The issue's own fix list allows a Web Lock; F1 carries the case the lock cannot reach.
- **The live check (the Captain's actions, not decisions):**
  1. Rebuild `ui/dist` (no restart).
  2. With BOTH tabs open first at the same address on one 1:1, start a call in one. The greeting is heard once, and the other tab shows the notice.
  3. While a long reply plays, press "Play here instead" in the other tab. The first tab falls silent at once, the rest of that reply is not repeated, and the next reply plays in the second tab.
  4. End the call in either tab: both show it ended.
  5. Close the playing tab during a call: the other plays.
  6. The desktop app plus a browser tab still both play (F1/F3).
- Before the merge: `scripts/nightly_status.py --check-merge`.

## 14. Acceptance criteria

1. `grep -c -F "callSpeaker().takeOver(" ui/src/components/profile/ProfileChatTab.tsx` prints 3 (E5, E8, and E12's `claimStartedCall`, which carries the call E4 made before R4).
2. `ui/src/audio/callSpeaker.ts` has no `import` line: `grep -c "^import" ui/src/audio/callSpeaker.ts` prints 0; the same for `ui/src/store/callLiveChannel.ts`: `grep -c "^import" ui/src/store/callLiveChannel.ts` prints 0; the same for `ui/src/store/callLiveFence.ts`: `grep -c "^import" ui/src/store/callLiveFence.ts` prints 0.
3. Each §6 `old` prints 1 with `grep -c -F` in its file.
4. `git diff --name-only origin/main...HEAD` lists exactly **27 files**. That is M1's 7, plus `callLiveChannel.ts`, `callLiveFence.ts`, `callLiveSync.ts`, `fakeBroadcastChannel.ts`, the three new test files, `threadApi.ts`, `main.tsx`, `GroupChatHeader.tsx`, `ThreadSidebar.tsx` and `voice.ts`, plus M2's 3, plus the 5 documents.
5. All M1 and M2 commands exit 0; the M1 baseline count rises by exactly 23; after the repair rounds the five bf1027 files hold 82 tests (61 named cases). The whole Vitest run (`npx vitest run`) is measured at 537 files, 6351 tests passed and 1 skipped at R10; report the measured count.
6. The campaign of record shows 61 of 61 rows killed by their named case.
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
- **HTML Standard, BroadcastChannel `postMessage`** ([link](https://html.spec.whatwg.org/multipage/web-messaging.html#broadcasting-to-other-browsing-contexts)): step 7 removes the sender, and destinations are matched by storage key, the same scope as Web Locks. Absorbed: one port per document, no echo.
- **Node `worker_threads` BroadcastChannel** ([link](https://nodejs.org/api/worker_threads.html)): reaches all same-name channels and stays referenced (`unref()`). Absorbed: the setup deletes the global.

**Internal:**
- BF-765 (the ledger per document, `speechLedgerStore.ts:41-47`) and AD-1291 (the queue per document, `speechQueueStore.ts:66-69`) are the in-document half of this guarantee.
- `roadmap.md:1077` (AD-733c-7-1, a `BroadcastChannel` signal to pause `getUserMedia` while dormant) is a different purpose. Considered, not related.
- `docs/research/reference-projects.md`: no row covers browser multi-instance audio. AG-UI (`never`) is considered and deferred: it is a protocol, not tab coordination.
- `reference-projects.md` is unchanged since §15 (same review date).

**Blind spots:**
1. Different addresses for one vessel do not share a lock (F1).
2. The desktop app has its own browser profile (F1).
3. Speech outside calls doubles too (F2).
4. A reply to this tab's own send, landing after the tab left that call's view, is checked as role `none` and can still be spoken here, so it could double for that one reply (recorded in DECISIONS).
5. A muted playing tab keeps the call.
6. In a non-playing tab, the output toggle reflects only that tab's preference.
7. A tab that hears "started" holds role `none` for a moment before converging to `elsewhere`.
8. Crossed start/end notices.
9. A remote end stops the camera even when the Perception panel started it, as a local End does.
10. A greeting that lands before the steal is granted finds the tab `claiming`; the old player speaks it.
11. The `ChatsPanel.tsx:375` fallback after a failed GET.
12. A read in flight across two changes, the second from outside this browser, shows the first until the next read (F1/F3).
13. The guard is now inert unless Start is pressed while the view shows the call live.
14. A view that already resolves to the reply's thread while the store lacks its copy: a known mapping with no installed thread, after a first send whose read failed and whose reply had no title. Or a navigation into that thread during §3.19's read. The view's own effects can then act during the read, and the reply can go unspoken. A navigation that moves this agent's mapping during the read wins, so the send then does not take the call.
15. A message admitted while a steal is in flight is claimed but not spoken by the taking tab, and is cut in the losing tab. The window is one lock grant (between the taking tab's `takeOver` and the grant, the losing tab is still `speaker`; its `stopSpeakingFor` runs at the grant; generalises 10).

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

### Verified and Absence Verified (A2, 2026-12-16, at candidate `8f0072d58`)

```
voice.ts 388 speakResponse(owner) · 421 push owner · 451-466 drain · 619 flushSpeechQueue(reason, owner?) · 1223 stopSpeaking (global)
speechQueueStore.ts 42 owner · 52 started · 72 speechQueueState()
ProfileChatTab.tsx 8 voice import · 818-820 outputPolicy refs · 967 useCallSpeaker · 976 E2 effect end · 1209-1210 greeted/greetToken
  · 1272-1280 E4 · 1284 deps · 1289-1293 handleEndCall · 1548-1550 unmount flush · 1914-1926 ownsSpeech · 2522 GroupChatHeader
GroupChatHeader.tsx 20-24 props · 111-127 toggle · 261 meeting-toggle   threadApi.ts 24 type import · 547-563 patchThread · 643-648
main.tsx 10 import · 33 createRoot (only root) · 57 registerServiceWorker   meetingVoice.ts 172/181 shouldContinue break
useMeetingVoice.ts 85-91 cleanup flush · 141-148 shouldContinue   CallMenu.tsx 90 call-end · 114 call-start · 157 call-audio
spec :151 meeting_active true · :253-277 write check
CLAIM no owner-scoped stop   RUN Grep stopSpeakingFor|_stopActiveUtterance|flushSpeechQueue\( voice.ts  FOUND 619, 1224  HOLDS
CLAIM no mounted ref in ProfileChatTab   RUN Grep mountedRef|isMounted|aliveRef  FOUND none  HOLDS
CLAIM only bf1027 tests install locks   RUN Grep 'locks'|\.locks\b ui/src  FOUND callSpeaker.ts + 2 bf1027 tests  HOLDS
CLAIM ProfileChatTab-reaching camera mocks define stopCameraStream   RUN Grep vi.mock(...useCameraStream)  FOUND all ProfileChatTab/AgentProfilePanel/CompactApp/shell factories define it  HOLDS
CLAIM no scanner pins E10-E15 lines but audioControl:1064   RUN Grep over the 7 ?raw scanners  FOUND :1064 only  HOLDS (E11 above toggleOutputAudio)
```

### Verified (A3, 2026-12-15, at `24d4342a5`)

- `useStore.ts:2407-2410` setChatThread and `:2560-2564` hydrateChatThreads;
- `threadApi.ts:43-53, 95-115, 117-140, 517-654, 672-709`;
- `voice.ts:240, 264, 447-470, 539-603, 619-628, 635-664, 1223-1266`;
- `ProfileChatTab.tsx:1007-1013, 1235-1335`;
- `CallMenu.tsx:86-108`;
- `liveReadFence.ts:1-85`;
- `threads/__init__.py:472-511` (no version field);
- the setChatThread writer grep in §5;
- `threadTranscript.test.tsx:32,541` (the `threadApi ?raw` pin is emoji-only);
- `ad1062.test.tsx:185,190,191`;
- the draft's SEARCH anchors (`architect-bf1022-1025-draft.out.txt:158-954`): none is in the lines touched here.

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. `git log -1 --format=%H origin/main`, then the §12 BF-1010 check.
2. Re-grep each §3.4 SEARCH anchor (E1 to E9) for exactly one match. Confirm `resolveProfileThreadId`'s return type accepts `?? null`, and that `ui/src/components/ui/Button.tsx` exports `Button`.
3. Confirm the Vitest environment has no lock manager: U6's plain `callSpeaker().role('t')` is `unsupported`. If it is not, stop and report: every existing ProfileChatTab test would then run with the region.
4. Check port 5229 is free before M2.

## Build notes

**M1 (2026-12-15), commit `0bef67ab6` (tree `4b9ec7a26b3e589ef72c448a9beecc82249f02ee`).** The Builder built the seven files as the prompt wrote them: `callSpeaker.ts` and `useCallSpeaker.ts` verbatim from sections 3.1 and 3.2, the `setup.ts` reset (3.3), the `ProfileChatTab.tsx` sites E1 to E9 (64 lines added, 3 changed), the lock fake `fakeLockManager.ts` (the reference text plus a three-line header comment), and the two test files. `tsc -b` exit 0. The section 8 M1 Vitest command ran 77 files and 1029 tests, all passed (baseline 75 files and 1006 tests: +2 files and +23 tests; the 19 named cases are 23 runtime tests, because U7's `it.each` runs five). Production hashes (CRLF working files): `callSpeaker.ts` sha256 `e64c865a5fdee5a5beebc8f20778eb22d97a4eff895b1b3bc8f3ea30ebf012f3`, `useCallSpeaker.ts` `0da096e7d1620df4450d230647fde5d2f1d5a53b5403ddcdad84182cc860b34f`, `ProfileChatTab.tsx` `b6bde3128c1fc7b66ef4c040da877df89218822619a439d9d122e2d8d29953ca`.

**Amendment A1 (found by M1's run; decided by the Architect, read-only call, session `0f84dfe8-1b41-4d3a-a721-959a24700264`).** Section 3.4 E7 first put `callPlaysElsewhere` between `callAudioEnabled` and `voiceProfile` in the call-mic effect's dependencies. `ProfileChatTab.voicewave.test.tsx:72-74` source-scans `ProfileChatTab.tsx` for `[agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey[^\]]*]` (open after `ttsKey`, closed before it), so the existing test went red; the contract's pin list named `voicewave :40/:45/:81` but not this pin. The Builder built E7 as written, left the red test alone and returned it. The Architect confirmed the remedy: the new dependency goes after `ttsKey` (React does not care about the order). One line of production code, one line of section 3.4, one bullet of section 4 and the pin line of section 16 changed (commit `1d8b2d4fb`); a second Builder run changed the line in `ProfileChatTab.tsx`. A search of `ui` for `ProfileChatTab(\.tsx)?\?raw` found exactly seven source scanners (`voice.balancedEnd`, `a2ui`, `ad1062`, `ad1075`, `audioControl`, `threadTranscript`, `voicewave`); all seven are inside M1's Vitest command, and no other test or spec names the dependency array.

**Readings the Builder took where the prompt was silent** (the reviewer's Assumptions check): the bf718 harness was trimmed of unused helpers (`seed` still sets `TTS_KEY` to `'0'`); U1 also asserts the in-flight role is `none` before the first grant; U5 calls the first `leave` twice, to check it is idempotent; U6 asserts `'locks' in window.navigator` is false before the plain read; M2's "no other tab" part is a second mount after `cleanup()` and `otherTab.releaseAll()`; M3's focus assertion relies on jsdom clearing `document.activeElement` when the focused element is removed; M4's order check allows the tab's transient first arm and compares the settled last calls (`invocationCallOrder`): while the other tab plays, `disarmConversationMode`'s last call comes after `armConversationMode`'s; after the takeover, `armConversationMode`'s comes after `disarmConversationMode`'s (corrected in review round 2, finding N5); M5 builds its own Start-call harness from bf718 (`ProfileChatTab.ad1062.test.tsx` has none, only a mirror and `?raw` checks), pressing `call-start` then `call-audio`, with a `PATCH /api/threads/<id>` branch added to the fetch mock, and holds the greeting POST until the grant lands, so it covers the grant-before-response order. Production does not await the grant (`ProfileChatTab.tsx:1280` starts the greeting at once); that order holds in practice, because a steal is granted at once and the greeting waits for the model, but the code does not guarantee it (corrected in review round 1, finding 5); M7 uses the bf718 harness with `useMeetingVoice` mocked rather than the groupReplyIdentity fixture, with fake timers installed only after the waits (RTL's `waitFor` hangs on faked `setTimeout`); M8 sits in its own `describe` with no fake installed, and the lock hooks sit in the other `describe`, which also calls `cleanup()` before `otherTab.releaseAll()` to avoid act warnings. Departures from the prompt: none.

**M2 (2026-12-15), commit `722727ae3` (tree `4ca84af2bd18032396ce37ebb0052933bb3b6c95`).** The spec `ui/e2e/bf1027-one-call-speaker.spec.ts` (482 lines, sha256 `ab36c56b4fbb7f3bbb98f28458d8073650fc4318cd7439dc979992361c5b5c81`) and the two configs (port 5229, an empty proxy) are copies of the bf1010s2 harness with section 7's changes: two pages from one `context.newPage()` pair (created before the isolation is installed, because its init scripts read `localStorage`, which a blank page denies), the isolation's fixture map only (no `page.route`; the warm-up hook's scratch context is the one copied from bf1010s2), `afterEach` accepting only `^GET /api/chat/attachments/[0-9a-f]{64}$` in `deniedHttp`, and a 1500 ms settle before "exactly one" is read. The first run passed both bodies but `afterEach` failed on four denied `GET /api/lessons/status` reads (a harness failure, not counted); the fixture was added from bf1064. Then three runs in a row passed (the Builder's runs 2 to 4, 18 to 21 s) and the orchestrator's rerun passed (2 passed in 18.2 s). **Chromium 148.0.7778.96.** C1: the lock query after R1 read `held 1, pending 1`; R1 was synthesized once, by A; after A closed, B had no button and an empty status within 5 s (the query read `held 1, pending 0`); R2 was synthesized once, by B; B never spoke R1. C2: B's event socket dropped and returned under a new stream generation (the third snapshot) and B still waited; R3 was synthesized once, by A, and B never spoke it; focusing "Play here instead" and pressing Enter removed the button, focus landed on `Mute call audio` and was still there after a double animation frame, B's status was empty and A showed the notice and the button; the button's `aria-busy` log read `[null, "true"]`; R4 was synthesized once, by B. Report-only values: in C1's sample, taken before the handoff, A (which had spoken) recorded `serviceWorker.register`, `HTMLMediaElement.play` and `speechSynthesis.speak`, and B recorded `serviceWorker.register` alone; in C2 both pages had spoken (A R3, B R4), so both recorded all three (`check-bf1027-c1.log:47,49`; corrected in review round 1, finding 5); two denied media requests per case, both the allowed attachment read; no TTS POST matched no pushed message. Negative controls (spec only, each reverted and the file's hash compared): asserting A's R1 count is 2 failed C1's hard sample (`Expected length: 2, Received length: 1`) and left C2 green; asserting the focus label `Unmute call audio` failed C2's (`Received "Mute call audio"`) and left C1 green. No production repair was needed. One tooling note: the capped runner's config allow-list did not name `playwright.bf1027.config.ts`, so the Builder's first run was refused; the orchestrator added it (a tool outside the repository) and the Builder continued.

**The two neighbour specs (the orchestrator, in the Playwright lab with a real `node_modules`, synced from an export of the final code commit R10 `b2b60cedd` and compared by file count and SHA1: `src` 916 files and `e2e` 50 files, identical; the commits after it change documents only, so the `ui/` tree is the same).** They cannot run under the default config (it proxies `/api` and `/ws` to the live vessel) or beside another dev server on port 5173, and `meeting-avatars.spec.ts` hard-codes that port in its backend-free guard (`:16`) and in one expected URL (`:317`). The lab therefore ran them under a proxy-less config on port 5231 at `http://localhost:5231`, with `meeting-avatars.spec.ts` copied to a lab-only variant that differs from it in exactly those two port literals. `audio-output-control.spec.ts` (a live call, the one place the new region could matter): 1 passed in each of two runs (29.8 s and 34.5 s; the earlier runs on R9 `f307b66f3` (25.6 s and 20.8 s), on `60ff71dab` (30.5 s and 29.2 s), on `9496180d0` (24.1 s and 19.7 s) and on `722727ae3`, before the repairs (17.8 s and 18.8 s), passed too). `meeting-avatars` (the variant): 6 passed and 2 failed, both `bounds telemetry and recovers asset errors` (1440px and 430px), at the assertion that `bf301-progress` has the title `Loading STT model: 25%` (received `Loading STT model Xenova/whisper-tiny.en...`). The same variant on an export of `origin/main` `20678b2ef` (its `ui/` tree is the base's `ui/` tree today), without this change, gave the same 6 passed and the same 2 failures with the same expected and received text, so they are not from this change (recorded as a follow-up on #2034).

**Review round 1 (2026-12-16, 00:36Z to 01:01Z; a Diff Reviewer on `gpt-6.1-sol`; the whole candidate `8f0072d58`, ref `refs/review/bf1027-c1`): NOT READY, five findings, `Size findings: 0`.** F1 (P1, ordinary reach): a tab open before the call started never learned it had started (`meeting_active` reaches a document's store only through its own PATCH answer, hydration or navigation), so it kept the role `none` and spoke every reply the player spoke. The orchestrator confirmed it in real Chromium with a throwaway probe: with Ezri's voice on in both tabs, the stale tab synthesized the same reply as the player; the control, a peer that opens after the call started, was correct. F2 (P1): a tab that lost the lock kept speaking what it had already admitted (its queued entries, the utterance playing, the rest of a group batch). F3 (P2, a regression): a Start press still pending when the view moved could authorize a later rejoin. F4 (P2): the group header's Start never took the call. F5 (P3): two statements of these notes overstated the evidence; both are corrected above (the greeting's grant order, and which page recorded `play()` in C1 and C2).

**Amendment A2 (the Architect, a read-only call, session `12ded7e6-deb0-4f45-a944-72b88a4e0910`; recorded on #1961 as `issuecomment-7755853057`; commit `25735f339`: sections 3.6 to 3.12, the cases L1 to L4, S1 to S5, T1, T2, V1 to V3 and M9 to M15, the 40 rows of section 6, C3 and C4, and milestones R1 to R5).** F1: a BroadcastChannel `probos-call-live` used only as a notifier, never an election: `setMeetingActive` posts `{threadId, live}` from the server's answer; one listener per document is started in `main.tsx`, only where Web Locks exist, and merges only `meeting_active` into a thread the tab holds. F2: an owner-scoped `stopSpeakingFor(owner, reason)` in `voice.ts`, run when the role becomes `elsewhere`, and a group batch that also checks the role at its next reply. F3 and F4: `claimStartedCall(tid)`, acting only while the mount lives and the view still shows the thread, called by the 1:1 Start and, through a new `onCallStarted` prop, by `GroupChatHeader`. Also: a call that ends in another tab is handled like a local End (the next Start greets again; the camera stops), and the lock fake gains the browser's option refusals. The next review covers the whole candidate, because shared contracts changed.

**R1 to R4 (2026-12-16; red tests first).**
- R1 `006997f8c` (tests only): M10 to M14 (`ProfileChatTab.bf1027.test.tsx`: 13 tests, 8 passed and 5 failed) and the Chromium cases C3 and C4, red for the reasons their names state: M10 `stopSpeakingFor` is never called; M11 a group batch's `shouldContinue` stays true; M12 and M13 a stale Start takes the call; M14 the group Start does not; C3 fails at step 2 (B never shows the notice) and C4 at step 5 (A synthesizes R6 45.004 s and 45.002 s after R5, in two runs).
- R2 `e3607e4c4` (finding 1): `callLiveChannel.ts` (importless), `callLiveSync.ts`, `fakeBroadcastChannel.ts`, the Vitest setup's reset (it also deletes Node's own `BroadcastChannel`), `threadApi.ts`, `main.tsx`, E14 (a remote End) and the cases L1 to L4, S1 to S5, T1, T2, M9, M15. C1 to C3 pass in Chromium (B showed the notice 137 ms after the press in A); C4 stays red.
- R3 `9ffdb241b` (finding 2): `stopSpeakingFor` and `_stopActiveUtterance` in `voice.ts` (the device half of `stopSpeaking`, moved unchanged), E10 to E13, V1 to V3. C4 passes; with E11's call removed it fails at step 5 ("R6 arrived 45 s after R5") while C1 to C3 pass.
- R4 `65be72fd1` (findings 3 and 4, and the lock fake): E12, the revised E4, E15, `GroupChatHeader` G1 and the lock fake's refusals; M12 to M14 pass; comment-only relabels of M8 and U7.
- The last green run (R4 `65be72fd1`): `tsc -b` exit 0 (17.7 s); the five bf1027 files: 5 files and 50 tests passed; the wide set over `src/audio src/store src/components/profile src/components/sidebar src/components/chats src/navigation` and the named `src/__tests__` files: 220 files and 2807 tests passed (before R4 the same counts, with M12 to M14 red); the seven `ProfileChatTab` source scanners: 182 tests passed; Chromium 148.0.7778.96: C1 to C4 passed twice (79 s and 78 s).

**Departure (R3).** The contract's C4 text did not mention the playback signal: `ttsPlaybackSignal.ts` posts `end` to `POST /api/audio/tts-playback` for every `dropped` event, and the drop of R6 fires one, which the isolation denied in `afterEach`. The reading that changes least: one fixture (`[TTS_PLAYBACK, answer({})]`, a plain 200, because a 404 or 503 halts the signal) and `allowedWrites.add(TTS_PLAYBACK)` in C4 alone; C1 to C3 never drop an utterance, so their write check still fails on it. One post reached the fixture in C4, from A: `{"agent_id":"ezri","utterance_id":"2","state":"end"}`. Not observed by the Builders: V1 to V3 red before `voice.ts` changed (V-R1 to V-R3 run in the campaign below); and the R3 Builder hashed the control's pre-edit file in the same call as its edit, so it checked the restore another way (removing the injected line from the restored file gives the same hash, and `git diff` shows only the intended hunks).

**Recorded and not repaired.** The vessel's audio floor keys its leases by a per-document utterance number (`src/probos/audio/floor.py:153-174`, `ui/src/audio/ttsPlaybackSignal.ts:30-33`), so an `end` posted by one tab for a dropped utterance can end a same-numbered lease of another tab. That predates this change (any `dropped` or `end` did it), and the new drop adds one more `end` of the same kind: a follow-up.

**Review round 2 (2026-12-16, 03:04Z to 03:34Z; a Diff Reviewer on `gpt-6.1-sol`; the whole candidate `9496180d0`, ref `refs/review/bf1027-c2`): NOT READY, five findings, `Size findings: 0`.** N1 (P2, ordinary reach): an older thread read can erase a newer call notice (`ChatsPanel.handleOpen` applies a GET with `setChatThread`, which replaces the thread). N2 (P2, ordinary): after the speech queue's 45 s join timeout the playing utterance is no longer in the queue, so `stopSpeakingFor` cannot find it. N3 (P2, ordinary): a call that ends in another tab while the view shows another thread leaves the greeting guard set (the persistent `CompactApp` mount), so the next Start never greets. N4 (P3, a regression of the repair round): M9's comment claimed mutation kills it does not make. N5 (P3): the M4 clause of these notes misdescribed its assertion. The reviewer read the source and ran the Chromium spec once (C1 to C4 passed, Chromium 148.0.7778.96, 79.8 s). The orchestrator confirmed N1 to N3 by reading before asking the Architect; the broad gate then running on the reviewed head (8 workers, 28 minutes in) was stopped, because any repair changes the head.

**Amendment A3 (the Architect, a read-only call, session `743170df-c854-4a24-8ad7-8d7e069024d9`; recorded on #1961 as `issuecomment-7758596056`; commit `80f74f289`: sections 3.13 to 3.18, the cases F1 to F9, V4 to V6 and M16, the 52 rows of section 6, milestones R6 to R10).** N1: an importless fence, `store/callLiveFence.ts`: every thread read in `threadApi.ts` takes a mark before it leaves and, on return, has only `metadata.meeting_active` replaced by what this tab learned after the mark (notices heard, held thread or not, and this tab's own Start and End answers, which are not fenced themselves). Rejected: a time window on store writes, discarding a crossed read whole (it loses fresh participants, AD-971), and a recorded blind spot. N2: `_activeOwner`, kept with `_activeUtteranceId` in `voice.ts`. N3: the Start decides: a Start pressed while the view's copy is not live resets the greeting guard (E14's own reset is retired; its camera stop stays); the orchestrator's first idea, a store subscription, was replaced. N4 and N5: the texts. `Design: holds`. The next review covers the whole candidate, because every `threadApi` answer is now fenced and `callLiveSync`, a store module, records.

**R5a to R8 (2026-12-16; red tests first).**
- R5a `e40835d59`: S2 calls `applyCallLiveNotice` directly (the first campaign, at `65be72fd1`, had killed Y-R2 only through an unhandled error).
- R6 `0697305f1` (tests, and one unwired module): F1 to F9, V4 to V6, M16, the new `callLiveFence.ts` with its reset in the Vitest setup, and the corrected comments of M9 and M15. The five bf1027 files gave 18 failed and 56 passed of 74, each red for the reason its name states: F3 to F5, the ten F8 rows and F9 (no helper fenced its answer), V4 (the queue let go of the entry at the join timeout, so the stop cancelled nothing), V5's first row (a synthesis in flight still played after its surface stopped), V6 (a second cancel after the Captain's stop) and M16 (the guard of a call that ended while the view showed another thread was never reset).
- R7 `2582b98ab` (N1): `recordCallLive` in `applyCallLiveNotice` and in `setMeetingActive`, `callLiveMark` and `fenceCallLive` in the ten helpers, `patchThread` as a mark plus `requestThreadPatch`; the order is record, then publish. F1 to F9 pass; the repair set (`src/store`, `src/components/sidebar`, `chats`, `bridge`, `src/navigation` and the issue-1375 test) 78 files and 1282 tests passed.
- R8 `60ff71dab` (N2 and N3): `_activeOwner` and the Start rule (and the AD-1062 comment, which now says where the guard is cleared). The five bf1027 files: 74 of 74.
- The last green run (R8 `60ff71dab`): `tsc -b` exit 0; the five bf1027 files 74 passed; the wide set, run in three disjoint parts because the runner caps a Vitest run at 300 s (`src/audio`, `src/store`, `src/components/sidebar`, `chats`, `bridge` and `src/navigation`: 123 files and 1878 tests; `src/components/profile`: 74 files and 929 tests; six `src/__tests__` filters: 37 files and 292 tests): 234 files and 3099 tests, no failure, the seven `ProfileChatTab` source scanners inside it; Chromium 148.0.7778.96: C1 to C4 passed twice (98.2 s and 91.4 s). The whole UI Vitest suite (`npx vitest run --maxWorkers=2`, the command CI runs as `npm run test`, run by the orchestrator in the work tree): 537 files passed, 6343 tests passed and 1 skipped, exit 0, 761 s.

**Departures (A3).** The R6 Builder also applied the Architect's repairs to a throwaway copy of `ui/src` outside the work tree (74 of 74; each new row killed there by its named case; the copy and its junction were removed, the install intact), which its file list did not allow. Contract section 5's writer list is incomplete by line: it omits `GroupChatHeader` (the group Start's `setMeetingActive` answer), `ProfileChatTab`'s `setMeetingActive` answers and store copies, `ThreadSidebar`'s store copies and `callLiveSync` itself; all are `setMeetingActive` answers or synchronous store copies. The one writer that is neither is `ProfileChatTab`'s minimal view of a thread the store lacks (built from a chat response, with no `metadata`). It is not reached only when the message created the thread: the server answers a send without `thread_id` with the agent's existing default (`agents.py:3066-3068`, `threads/__init__.py:1244-1246`), whose call may be live in another tab (round 3, R3-2). §3.19 (A4) reads it, where Web Locks exist, before the reply's speech decision and installs it only after that read, filled from what this tab heard if the read fails.

**Review round 3 (2026-12-16, 05:43Z to 06:14Z; a Diff Reviewer on `gpt-6.1-sol`; the whole candidate `f52e4e8ed`, ref `refs/review/bf1027-c3`): NOT READY, three findings, `Size findings: 0`.** R3-1 (P2, ordinary reach, not a regression): `ThreadSidebar`'s mount effect holds the fenced `listThreads` answer across `await Promise.all([listThreads, listProjects])`, and `hydrateChatThreads` (its one production caller; it replaces the whole map) then erases a call notice heard in between. R3-2 (P2, ordinary): a chat reply in a thread the store lacks installs a view with no `metadata` (`ProfileChatTab.tsx`, the reply's `title` branch), but the server answers a send with no thread with the agent's existing default (`agents.py:3066-3068`), whose call may be live in another tab; the tab never joins the election, so its replies play beside the player, its send misses E5's takeover, and the call mic guard is bypassed; the claim of the `Departures (A3)` paragraph that the branch is reached only when the message created the thread was false. R3-3 (P3, documents, a regression of the repair round): the contract's "one exception to property 2" omitted the greeting reset at Start, which also runs without Web Locks (the code follows A3). The reviewer read the source and ran nothing (its report lists what it did not check). The orchestrator confirmed all three by reading before asking the Architect, and noted that the pre-send thread resolution (`ProfileChatTab.tsx`, `getOrCreateAgentThread` with a 1500 ms bound) runs only with `event_correlation_enabled` (default False, `config.py:3142`), and that the conversation shell's navigation path resolves the thread through the fenced helper, so the Captain's usual case (two tabs on an existing thread) is not affected by R3-2 and R3-1 is mount-time only. The broad gate then running on the reviewed head (3 workers, 32 minutes in) was stopped, because any repair changes the head. This was the last round without the Architect's brake decision.

**The round-three brake and amendment A4 (the Architect, a read-only call, session `48e21d03-b53a-4f0e-980e-6ed36ed73b18`, and a follow-up in the same session; recorded on #1961 as `issuecomment-7761684487`; commit `f48456837`: section 3.19, the cases F10 and M18 to M21, the rows S-R1 and P-R18 to P-R22 (58 rows), the census of section 5, milestones R9 and R10, blind spots 14 and 15).** `Design: holds: the lock election, the notifier and the scoped stop have not changed since A2, and round 3 confirmed them; R3-1 and R3-2 are two store writers that N1's fence census missed, not a new failure class.` Decision: **continue**, round 4 a delta review; rescope was rejected because R3-3 is a regression, so its documents fix restarts the gate anyway, and the repairs are small. R3-1: the sidebar takes `callLiveMark()` in the same tick as `listThreads`' own mark and fences each thread again just before `hydrateChatThreads`. R3-2: a thread the tab does not hold is installed only after a bounded `getThread` read (1500 ms), filled from the fence's record (mark 0) when the read fails, and a live thread takes the call for this tab (`claimStartedCall`) before the store write and the reply's speech decision; without Web Locks nothing changes. **The orchestrator's finding on the Architect's first R3-2 sequence:** it installed the view, fenced with mark 0, before the read. The store update renders and the join effect runs during the read, so a seat is created (role `elsewhere`), and the takeover after the read makes it `claiming` at the speech decision, where `mayPlayCallAudio('claiming')` is false: this tab would not speak the reply (its ledger claim is already made) and the steal would cut the other tab's copy, so nobody would speak it. A jsdom case whose fetches resolve inside one `act` would not show that. The Architect confirmed the chain in a follow-up and went further: nothing is installed for the thread until after the read, because a notice heard during the read would merge into an early view and join a seat the same way (new case M21, new row P-R22). The cases therefore hold the read, flush the effects with `act` and assert that no seat exists before releasing it. Rejected: a fence inside the store (the store cannot know when a write's data was read; about 30 writers would each pass a mark, a public store signature; the F3 event retires the records). No Chromium case is added: jsdom runs the same join and lock code in the browser's order once the read is held and the effects are flushed. Nothing needs the Captain.

**R9 (2026-12-16; red tests first).**
- R9 `f307b66f3` (R3-1 and R3-2): `ThreadSidebar.tsx` (the mark before the two requests and the second fence before `hydrateChatThreads`: 6 lines added, 1 changed) and `ProfileChatTab.tsx` (the Web Locks gate, the deferred install, the bounded read, the claim and the store write: 33 lines added, 2 changed), with F10 (`callLive.bf1027.test.ts`) and M18 to M21 (`ProfileChatTab.bf1027.test.tsx`: a held thread read, a cold 1:1 seed, `act` flushes). **Red before the code** (the Builder's run of the two test files, `Tests 4 failed | 42 passed`): F10 `expected undefined to be true` (the whole-map write erased the notice, after its premises held: the two requests in order, the store unchanged before hydration, the notice reaching the held copy); M18 and M19 `expected "vi.fn()" to be called 1 times, but got 0 times` (the reply was not spoken as `'interactive'`); M21 `expected 'elsewhere' to be 'none'` (the old code installs the thread at once, the notice merges into it, and a seat joins and waits); M20 green, a pin. The Builder also applied each new row once and reverted it, comparing hashes: P-R18 killed by M18 only, P-R19 by M19 only, P-R20 by M18, M19 and M21, P-R21 by M20 only, P-R22 by M21 and M19, S-R1 by F10 only; the campaign below repeats it with the whole table. A comment-only follow-up (`ProfileChatTab.tsx`, above `const fallback`) corrected the Architect's text: a copy another writer installed during the read is kept only when the read fails; an answer replaces it, and its call flag is already fenced.
- The last green run (R9 `f307b66f3`): `tsc -b` exit 0 (19.1 s); the five bf1027 files 79 passed (8.1 s); the wide set, run in three disjoint parts because the runner caps a Vitest run at 300 s (`src/audio`, `src/store`, `src/components/sidebar`, `chats`, `bridge` and `src/navigation`: 123 files and 1879 tests; `src/components/profile`: 74 files and 933 tests; six `src/__tests__` filters: 37 files and 292 tests): 234 files and 3104 tests, no failure, the seven `ProfileChatTab` source scanners inside it; the `ThreadSidebar` and `shellJourney` tests under `src/__tests__` (no part includes the 13 `ThreadSidebar.*` files, and `ThreadSidebar.tsx` changed): 14 files and 47 tests; Chromium 148.0.7778.96: C1 to C4 passed (4 passed, 81.7 s, no read denied but the attachment media); no existing M-case sees the new read. The whole UI Vitest suite (`npx vitest run --maxWorkers=2`, run by the orchestrator in the work tree beside the campaign and the lab): **537 files passed, 6348 tests passed and 1 skipped, exit 0, 572.8 s**.

**Departures (A4).** (1) The A4 Builder's readings: the contract's case ids run M16, M18 (the Architect numbered the new cases from M18; there is no M17); the Architect's "F234" (the server event) is written F3; the killed-by cell of P-R22 names M19 as well as M21 (the campaign's named case is the first id, M21); the A4 milestone table repeats the labels R9 and R10 of the A3 table (its heading says they are not the same). (2) R9's Builder found that the expectation "no `GET /api/threads/T`" of M20 is false at the base: the existing progress effect sends one `GET /api/threads/T` once the reply makes T the active thread, so M20 asserts that exactly one thread read exists (the send adds none) and that the reply is spoken as `'narration'` while every read is held; with Web Locks the send path adds a second read (M18, M19 and M21 hold both; the effect's read is not written to the store). (3) F10 is modelled on `ui/src/__tests__/ThreadSidebar.hydrate.test.tsx`; the call notice has no `kind` field (`CallLiveNotice` is `{ threadId, live }`, the kind belongs to the wire message), so F10's row was corrected. (4) The Architect's comment above `const fallback` overstated the code; corrected in the code and in section 3.19.

**Review round 4 (2026-12-16, 07:31Z to 08:03Z; a Diff Reviewer on `gpt-6.1-sol`; a delta review of the candidate `d3d9d8b35`, ref `refs/review/bf1027-c4`): NOT READY, two findings, `Size findings: 0`.** R4-1 (P2, ordinary reach, a regression of R9): R9 pointed the view at the reply's thread (`setThreadForAgent`) before its new `getThread` read, so the transcript load of the newly pointed view seeded the speech ledger with the reply (the server appends the reply before it answers, `agents.py:3946-3963`); the ledger key is `role\0author\0text`, so the HTTP continuation's own claim then lost, and the tab took the call without speaking the reply (the steal could also cut the previous player). The committed M18 fixture served an empty transcript, which masked it. The reviewer reproduced it by execution (the capped M18 case with the server transcript already holding the reply: `expected "vi.fn()" to be called 1 times, but got 0 times`; the same fixture without Web Locks passed and spoke once) and the orchestrator confirmed it by reading before asking the Architect. R4-2 (P3, documents, a regression of A4): A4 cited two numbered items (the seventeenth property and the seventeenth ordering) that the contract never defines (A5 removed both references). The reviewer held properties 1 to 3, 5, 6, 10 and 11, measured three thread GETs for a supported cold send on R9's tree, where the view was pointed at the thread before the read (one from the send and two from the progress effect; one without Web Locks), and ran no fresh Chromium and no broad suite (its report lists what it did not check). The broad gate then running on the reviewed head (3 workers, 32 minutes in) was stopped, because any repair changes the head.

**The second round-three brake and amendment A5 (the Architect, a read-only call, session `9bc9190d-646b-4007-8e8a-2023796192d8`; recorded on #1961 as `issuecomment-7763864145`; commit `9a393fbc4`: section 2 rule 6, section 3.19 Steps 3 and 4, the cases M22 to M24, the rows P-R23 to P-R25 (61 rows), milestones R10 and R11, properties 16 to 21, blind spots 14 and 15).** `Design: suspect`: R9 pointed the view at the reply's thread before an await that comes before the speech decision, and everything the view does with the thread in that window (the call join, the transcript load and its speech seed, another writer's install) is a failure of the same kind: A4's first sequence, R4-1 and blind spot 14. Decision: **continue with option E**. The association (`setThreadForAgent`) is published after the read, in the same synchronous task as the takeover claim, the install and the reply's speech claim, guarded by the mapping read before the wait (`mappedAtAnswer`), so a navigation during the read wins; until then nothing the view acts on is published (in the cold case the view resolves the thread only through `threadIdByAgent`, and `setThreadForAgent` writes only that map, `useStore.ts:2402-2406`). Rejected: A (claim the reply's ledger entry first: it closes only this consumer, and a seat can still join during the read), B (resolve the thread before the POST: a redesign that adds latency to every first send), C (no await: the reply would play beside the player, the R3-2 symptom) and D (rescope R3-2 out of this change: about an hour cheaper, but it leaves the P2 open). **If round 5 finds any defect on the R3-2 path, the Architect will recommend D at the next brake** (revert R3-2's half of R9, keep R3-1, file R3-2 as a follow-up). Round 5 is a delta review. Nothing needs the Captain.

**R10 (2026-12-16; red tests first; the A5 Builder and the R10 Builder ran in parallel, the first on this contract and the second on the code and its tests).**
- R10 `b2b60cedd` (R4-1): `ProfileChatTab.tsx` (the association block looks the thread up first and, where Web Locks exist and the store lacks it, records it as `unheldThreadId` instead of calling `setThreadForAgent`; the read block captures `mappedAtAnswer` before the wait and, after it, publishes the association only if the mapping is unchanged, then `claimStartedCall`, the install and the speech claim: 15 lines added and 7 removed in four hunks) and `ProfileChatTab.bf1027.test.tsx` (the fixture `persistChatReply`, which makes the server transcript hold the reply the chat answer returns, as production does; a `/messages` handler that answers any other thread with its own id and an empty list; M22 to M24). **Red before the code** (the Builder's run of the file, `5 failed | 18 passed`): M18, M19, M21 and M22 `expected "vi.fn()" to be called 1 times, but got 0 times` (the transcript load consumed the reply's claim; M18, M19 and M21 now go red for R4-1 itself, through `expectCallTaken`'s first assertion); M23 `expected 'elsewhere' to be 'none'` (a writer's copy of the thread seats a view that is already pointed at it); M20 and M24 green, pins. The extra premises the Builder added: M22 asserts the server's message bodies equal `['Typed response.']`; M23 asserts the other writer's copy is live in the store and that held reads exist at the hold; M24 asserts held reads exist and that the read's answer was installed, so the send's continuation ran. The Builder also applied each new row once and reverted it, comparing hashes: P-R23 killed by M18, M19, M21, M22 and M23; P-R24 by the same five (`expected 'none' to be 'speaker'`); P-R25 by M24 only (`expected 'bf1027-thread' to be 'bf1027-other-thread'`); the campaign below repeats it with the whole table.
- The last green run (R10 `b2b60cedd`): `tsc -b` exit 0 (22.9 s); the five bf1027 files 82 passed (14.7 s); the wide set, in the same three disjoint parts (123 files and 1879 tests; 74 files and 936 tests; 37 files and 292 tests), no failure; the `ThreadSidebar` and `shellJourney` tests (14 files, 47 tests); Chromium 148.0.7778.96: C1 to C4 passed (4 passed, 84.6 s, no non-media read denied). `callSpeaker().takeOver(` prints 3 (`:1002`, `:1736`, `:2591`), and a scan from the post-read map write to `speakResponse(` finds no `await`. The seven `?raw` scanners of `ProfileChatTab.tsx` pin none of the lines the repair moved. The whole UI Vitest suite (`npx vitest run --maxWorkers=2`, run by the orchestrator in the work tree on the R10 tree; a first attempt at 09:10Z was stopped by the runner's 900 s wall limit while another lane's gate held the host, exit 124 with no test result, and is not counted): **537 files passed, 6351 tests passed and 1 skipped, exit 0, 622.2 s** (R9: 6348 and 1; R10 adds the three cases M22 to M24).

**Departures (A5).** (1) The A5 Builder's readings: Step 3's SEARCH starts one line earlier than the brief's (the `if (associationStillCurrent ...) {` line, which the Architect's block begins with); the section 4 rows of M22 to M24 merge the Architect's four columns into three; the Counts paragraph of A4 stays and a Counts (A5) paragraph follows it; the Architect's three bullets under the mutation table were not added, because they use a letter (E) the contract never defines, and P-R22's cell, which he worded "under E", states its own reason. The orchestrator then corrected M21's and M18's tags: P-R22's killer is M19 alone (an early copy no longer seats a view that is not pointed at the thread), so M21, which no row names any more, says which rows it also fails (P-R20, P-R23 and P-R24), and M18 gains P-R24. (2) The R10 Builder's readings: `thread-other` is the file's `OTHER_THREAD_ID`; the `/messages` handler of the fixture changed because the old handler's answer fails `threadApi.ts:822` (`data.thread_id !== threadId`) for any other thread; the Builder ran the file with `--reporter=verbose` for per-case lines (the runner allows it; the brief did not list it) and updated the stale `holdThreadReads` comment to M18 to M24; the Chromium run's Vite server wrote its dependency cache through the `node_modules` junction (a cache; no package was touched). (3) A cold supported send issues two thread GETs on R10's tree (the send's read and one progress-effect read; the round-5 reviewer's instrumented M22 counted `thread_GETs=2, transcript_GETs=1, chat_POSTs=1`) and one without Web Locks; round 4 had counted three on R9's tree, where the view was pointed at the thread before the read. The "one read" of section 3.19 is the send path's read only.

**The campaign of record (section 6; each mutant applied to a copy, the file restored by its hash and compared with the blob).** Base: the final code commit R10 `b2b60cedde70a5b795db6404ebb26db1d76ba179`, tree `0847cbbd9a550459b7701bfcc42ae16e1498b128`. Run on 2026-12-16 UTC, 09:27Z to 10:01Z, in two exports of that commit (`ui`; `node_modules` by junction): one for the Vitest rows and the control, one for Z-R1, so that the browser never runs on a file another row has mutated. The spec was generated from sections 4 and 6 of this prompt by a script that refuses to write it unless there are 61 unique rows, every row's case has a name here that occurs in its test source at the commit (a Chromium row's title word occurs in the spec, and a bracketed label such as `F8 [listThreads]` occurs in the source too), and every `old` occurs exactly once in its file (V-R2 shares V-R1's `old`, F-R3 shares F-R2's). One more row, the recorded negative control for `getThread`, was added by hand with its four-line anchor, because the success return of `getThread` is identical in five helpers. The harness's verdict `KILLED` only means "the command failed", so the named-case check was made by script over each row's full log (a run whose tests all pass with an unhandled error does not count, and for an `it.each` case the failing title must carry the row's label). Two commands: B1027A, the five bf1027 Vitest files (baseline `Tests 82 passed (82)`, 14.5 s), for 60 rows and the control, and B1027B, the whole Chromium spec (baseline exit 0, 84.3 s), for Z-R1. The generator accepts a killed-by cell that names one case and explains itself in parentheses (the cells of the new rows do). **Three invocations of the harness over the one spec**, because the capped runner refuses to start a run while the host's commit charge plus the run's memory cap would pass 92%, and another lane's gate held the host between 89% and 94% for most of the window (a refusal is waited out, never bypassed). The first ran 13 rows (C-R1 to P-R3) under the spec's 4 GB cap (an earlier start had waited at the Chromium baseline, ran no row and was stopped) and was stopped while it waited to start P-R4, whose mutation was then still in the export: the export was rebuilt with the export script and every edited file was compared with the candidate's blob before the next run, and P-R4 was rerun. The second ran the other 47 rows and the control under a copy of the spec whose B1027A cap is 1.5 GB (those rows peaked at about 0.6 GB in the campaign before; the runner kills a tree that passes its cap and reports a run killed by a limit as inconclusive, never as a kill; the same baseline passed under it, `Tests 82 passed (82)`, 16.9 s). The third ran Z-R1 with its Chromium baseline in the second export, when the runner had room for the browser (six refusals first). The three outputs were merged in the spec's order, and the table below was printed by a script that asserts its own premises: 61 rows in spec order, every row restored by hash, every row's named case among the failing titles of its full log. Result: **61 of 61 rows killed by their named case, 0 restore failures, and the negative control killed by `F8 [getThread]`** (5 failed, 77 passed). The rows A5 added or moved behave as it says: P-R22 is killed by M19 alone (an early copy no longer seats a view that is not pointed at the thread), P-R23 and P-R24 by the same five cases (M18, M19, M21, M22, M23) and P-R25 by M24 alone; M21 is the named case of no row and also fails P-R20, P-R23 and P-R24. The campaigns before it: the first of the round-1 repair, at `65be72fd1`, killed Y-R2 only through an unhandled error (`Tests 50 passed (50)`, `Errors 1 error`, exit 1) and led to R5a; the second, at R5a `e40835d59`, killed 40 of 40 by their named case; the third, at R8 `60ff71dab`, killed 52 of 52 by their named case; the fourth, at R9 `f307b66f3` (tree `80298dc60d12760b26f3fcf24cd3b8f862096d3b`), killed 58 of 58 by their named case and the control (the rerun rule: the whole table is rerun for each candidate).

| Row | Mutation | Named case | Result of its command (Z-R1: the Chromium spec's 4) | Other cases that also failed |
|---|---|---|---|---|
| C-R1 | a join that finds the call taken no longer queues for it | U2 | 4 failed, 78 passed | 3 |
| C-R2 | a tab whose lock is stolen no longer waits in line again | U4 | 1 failed, 81 passed | 0 |
| C-R3 | a join steals the call | U3 | 15 failed, 67 passed | 14 |
| C-R4 | a `claiming` tab may play the call | U7 | 3 failed, 79 passed | 2 |
| C-R5 | a leave ignores the seat's reference count | U5 | 1 failed, 81 passed | 0 |
| C-R6 | a leave does not release the held lock | U2 | 6 failed, 76 passed | 5 |
| C-R7 | a leave does not drop the queued request | U11 | 1 failed, 81 passed | 0 |
| C-R8 | without `navigator.locks` the role is `none`, not `unsupported` | U6 | 4 failed, 78 passed | 3 |
| C-R9 | a stale request's rejection is acted on (the `live()` check is gone) | U8 | 4 failed, 78 passed | 3 |
| C-R11 | `takeOver` of a thread this document has not joined reports success | M5 | 8 failed, 74 passed | 7 |
| P-R1 | E3: the output check ignores the role | M1 | 2 failed, 80 passed | 1 |
| P-R2 | E6: the group branch ignores the role | M7 | 1 failed, 81 passed | 0 |
| P-R3 | E5: a send into a live call does not take the call | M6 | 2 failed, 80 passed | 1 |
| P-R4 | Start does not record its takeover (claimStartedCall) | M5 | 8 failed, 74 passed | 7 |
| P-R5 | E7: the open-mic guard is off | M4 | 1 failed, 81 passed | 0 |
| P-R6 | E8: Play here instead is never `pending` | M3 | 1 failed, 81 passed | 0 |
| P-R7 | E8: focus is not moved to the call audio control | M3 | 1 failed, 81 passed | 0 |
| P-R8 | E8: the status region renders without Web Locks | M8 | 1 failed, 81 passed | 0 |
| P-R9 | the hook joins without taking over for a Start call | M5 | 8 failed, 74 passed | 7 |
| N-R1 | a notice of the wrong kind is accepted | L2 | 2 failed, 80 passed | 0 |
| N-R2 | a notice without a thread id is accepted | L2 | 2 failed, 80 passed | 0 |
| N-R3 | a notice whose flag is not a boolean is accepted | L2 | 1 failed, 81 passed | 0 |
| N-R4 | closing the channel leaves the port open | L4 | 1 failed, 81 passed | 0 |
| Y-R1 | the listener runs without Web Locks | S5 | 1 failed, 81 passed | 0 |
| Y-R2 | a notice for a thread this tab does not hold is applied | S2 | 1 failed, 81 passed | 0 |
| Y-R3 | the merge replaces the thread metadata instead of the flag | S1 | 1 failed, 81 passed | 0 |
| Y-R4 | a notice that matches the copy still writes the thread | S3 | 1 failed, 81 passed | 0 |
| T-R1 | setMeetingActive does not tell the other tabs | T1 | 2 failed, 80 passed | 1 |
| Z-R1 | the document does not start the listener (main.tsx) | C3 | 1 failed, 3 passed (Chromium) | 0 |
| V-R1 | stopSpeakingFor stops the playing utterance of any surface | V2 | 5 failed, 77 passed | 4 |
| V-R2 | stopSpeakingFor never stops the playing utterance | V1 | 3 failed, 79 passed | 2 |
| V-R3 | stopSpeakingFor drops every surface's queued entries | V3 | 1 failed, 81 passed | 0 |
| P-R10 | E11: losing the call does not stop this surface's speech | M10 | 1 failed, 81 passed | 0 |
| P-R11 | E13: a group batch does not stop when the call is lost | M11 | 1 failed, 81 passed | 0 |
| P-R12 | a Start continuation acts after its mount ended | M13 | 1 failed, 81 passed | 0 |
| P-R13 | a Start continuation acts after its view moved to another thread | M12 | 1 failed, 81 passed | 0 |
| P-R15 | a call ended elsewhere does not stop the camera | M15 | 1 failed, 81 passed | 0 |
| P-R16 | the group header is not given `onCallStarted` | M14 | 1 failed, 81 passed | 0 |
| G-R1 | the group Start does not call `onCallStarted` | M14 | 1 failed, 81 passed | 0 |
| V-R4 | an utterance that takes the device does not record its owner | V4 | 3 failed, 79 passed | 2 |
| V-R5 | a stopped device keeps its owner | V6 | 1 failed, 81 passed | 0 |
| P-R17 | a Start pressed while the view's copy is not live does not reset the greeting guard | M16 | 2 failed, 80 passed | 1 |
| F-R1 | a read that left after the notice is overridden by it too | F2 | 1 failed, 81 passed | 0 |
| F-R2 | the fence replaces the thread's metadata instead of the flag | F1 | 12 failed, 70 passed | 11 |
| F-R3 | the fence never replaces the flag | F1 | 16 failed, 66 passed | 15 |
| F-R4 | a notice for a thread this tab does not hold is not recorded | F3 | 4 failed, 78 passed | 3 |
| F-R5 | this tab's own Start or End answer is not recorded | F5 | 2 failed, 80 passed | 1 |
| F-R6 | Start and End read their answer through the fenced patchThread | F6 | 1 failed, 81 passed | 0 |
| H-R1 | listThreads does not fence its threads | F8 [listThreads] | 2 failed, 80 passed | 1 |
| H-R2 | readThreadPresence does not fence its thread | F8 [readThreadPresence] | 2 failed, 80 passed | 1 |
| H-R3 | fetchNotificationContext does not fence its thread | F8 [fetchNotificationContext] | 2 failed, 80 passed | 1 |
| H-R4 | patchThread does not fence its answer | F8 [patchThread] | 2 failed, 80 passed | 1 |
| S-R1 | the sidebar writes the thread list without fencing it again after the projects answer | F10 | 1 failed, 81 passed | 0 |
| P-R18 | a reply in an unheld thread ignores the thread it read | M18 | 3 failed, 79 passed | 2 |
| P-R19 | a reply in an unheld thread ignores what this tab heard of its call | M19 | 1 failed, 81 passed | 0 |
| P-R20 | a live unheld thread does not take the call for this tab | M18 | 5 failed, 77 passed | 4 |
| P-R21 | the unheld thread is read without Web Locks | M20 | 1 failed, 81 passed | 0 |
| P-R22 | an unheld thread is installed before its read | M19 | 1 failed, 81 passed | 0 |
| P-R23 | the view is pointed at an unheld thread before its read | M22 | 5 failed, 77 passed | 4 |
| P-R24 | the view is never pointed at the thread after the read | M18 | 5 failed, 77 passed | 4 |
| P-R25 | a navigation during the read does not keep this agent's thread | M24 | 1 failed, 81 passed | 0 |

The recorded negative control (not a row of section 6): with the fence of `getThread` removed, `F8 [getThread]` fails (5 failed, 77 passed), and the file was restored by its hash.

Expected survivors: none; there were none. Leftovers (AD-1359): nothing this change made unused; the dead code of the files it touches was not touched.
